# Tính điều kiện đạt ngưỡng ưu đãi theo đúng cơ sở tiền được chọn

> **Trọng tâm:** Xác định đúng dòng, lượng và lớp tiền được góp vào ngưỡng ưu đãi, tách khỏi phần hưởng giảm và tổng phải trả. **Nguyên tắc cốt lõi:** Mỗi kết quả đạt ngưỡng phải có căn cứ cùng phiên bản; thay giỏ trước cam kết cần xét lại, còn hoàn sau mua phải theo chính sách và phân bổ lịch sử đã chấp nhận.

## Mục tiêu học tập

1. Chuyển mô tả “đơn từ…” thành phạm vi, cơ sở tiền, phép so sánh và thứ tự đánh giá rõ ràng.
2. Tách quyền dùng chương trình, điều kiện đạt ngưỡng và số tiền được giảm thành ba quyết định liên quan nhưng không thay thế nhau.
3. Tính nhất quán khi giỏ có dòng bị loại trừ, nhiều nhà bán, giảm từng dòng, thuế, phí và nhiều nguồn thanh toán.
4. Xác định lúc phải tính lại trước cam kết và lúc phải bảo toàn căn cứ lịch sử sau khi nhận đơn.
5. Viết tiêu chí nghiệm thu cho biên tiền, tranh lượng cuối, yêu cầu gửi lại và hoàn một phần.

## 1. Đạt ngưỡng là một quyết định có căn cứ, không phải nhìn tổng lớn nhất

Một giỏ có thể đồng thời hiện tổng giá niêm yết, tiền hàng sau giảm từng dòng, tiền hàng sau mã giảm, thuế, phí giao và số còn phải trả bằng thẻ. Khi chương trình nói “giảm 100.000đ cho đơn từ 900.000đ”, chưa có đủ thông tin để lập trình phép so sánh. Dùng nhầm một trong các số trên có thể khiến cùng một giỏ vừa được báo đủ điều kiện ở trang sản phẩm, vừa bị từ chối khi thanh toán.

Trong bài này, người phân tích nghiệp vụ cần đi từ câu quảng bá đến một hợp đồng tính được, giải thích được và nghiệm thu được. Trọng tâm không phải cú pháp công thức mà là xác định đúng **dòng nào, lượng nào, khoản tiền nào và thời điểm nào** góp vào ngưỡng. Các chính sách, mức giá và thuế suất trong ví dụ đều là giả định học tập của cửa hàng, không phải quy định pháp luật hay mặc định của một nền tảng.

Đầu ra cần có gồm một phiếu quy tắc ngưỡng, bảng đóng góp của từng dòng, bảng quyết định, ví dụ tính đủ tiền và bộ ca chứng minh kết quả. Một nhãn “đã đạt” không kèm căn cứ không phải đầu ra đầy đủ.

## 2. Tách ba câu hỏi thường bị gộp vào chữ “hợp lệ”

### 2.1. Ai được dùng, giỏ có đạt, rồi mới giảm bao nhiêu

Một chương trình có thể còn thời gian, khách đã đăng nhập, mã đúng nhưng giỏ chưa đạt ngưỡng. Ngược lại, một giỏ đủ tiền không làm khách có quyền dùng mã dành cho nhóm khác. Cũng có trường hợp khách và giỏ đều đạt nhưng chương trình không được kết hợp với ưu đãi đã chọn.

| Quyết định | Câu hỏi cần trả lời | Ví dụ kết quả |
|---|---|---|
| Quyền dùng | Khách, kênh, thị trường, thời gian và lượt dùng có cho phép không? | Khách thuộc nhóm được dùng, chương trình còn hiệu lực |
| Đạt ngưỡng | Tổng đóng góp theo cơ sở đã chọn có thỏa điều kiện không? | 940.000đ ≥ 900.000đ, đạt |
| Giá trị ưu đãi | Giảm loại gì, cho phần nào, có trần hoặc giới hạn nào? | Giảm 100.000đ cho các dòng A/B, phân bổ theo giá trị đủ điều kiện |
| Cam kết thực thi | Có nhận được lượng hàng và giữ được quyền ưu đãi theo chính sách không? | Đơn được chấp nhận với một lượt ưu đãi, không vượt lượng còn bán |

Không dùng một trường `eligible=true` để che cả bốn kết luận. Khi thất bại, hệ thống phải biết là **không có quyền**, **chưa đủ ngưỡng**, **xung đột kết hợp**, **chưa xác định được tiền** hay **không còn khả năng chấp nhận giao dịch**. Sự phân biệt này quyết định thông điệp và hành động tiếp theo của khách.

### 2.2. Phạm vi xét ngưỡng khác phạm vi hưởng giảm

Chương trình có thể cho mọi hàng thường góp ngưỡng nhưng chỉ giảm phụ kiện. Chương trình khác chỉ cho hàng của nhà bán S1 góp ngưỡng và chỉ giảm hàng S1. Hai trường hợp không thể dùng chung một tập dòng chỉ vì đều mang tên “ưu đãi đơn hàng”.

Cần khai báo riêng:

- **Tập đóng góp:** dòng/lượng nào được cộng để xét ngưỡng.
- **Tập được hưởng:** dòng/lượng hoặc khoản phí nào được nhận giá trị giảm.
- **Tập dùng để phân bổ:** giá trị nào làm trọng số chia tiền giảm khi cần lưu xuống dòng.

Nếu tập đóng góp có hàng nhưng tập được hưởng rỗng, không được tạo số giảm âm trên tổng giỏ hoặc chia cho không. Chính sách phải chỉ rõ kết quả: không áp dụng do không có dòng hưởng, hoặc dùng một cơ chế khác được định nghĩa trước. Ví dụ trong bài chọn không áp dụng khi không có phần hưởng hợp lệ.

### 2.3. Bảng bậc phải nói rõ “chọn một” hay “cộng dồn”

Giả sử các bậc là từ 500.000đ giảm 30.000đ, từ 900.000đ giảm 100.000đ và từ 1.500.000đ giảm 180.000đ. Với cơ sở 1.600.000đ, ba điều kiện đều đúng. Chưa thể kết luận giảm 310.000đ nếu chính sách là chọn bậc cao nhất. Cũng không được mặc nhiên giảm 180.000đ nếu chương trình thật sự cho cộng các lợi ích.

Đặc tả cần nêu chọn bậc cao nhất đạt được, chọn theo bảng ưu tiên hay cộng dồn có giới hạn. Mỗi bậc còn phải dùng cùng cơ sở so sánh, trừ khi khác biệt đã được khai báo và giải thích riêng.

## 3. Định nghĩa cơ sở tiền bằng từng thành phần

### 3.1. Một từ “subtotal” không thay thế được định nghĩa

Không giao cho phát triển yêu cầu “lấy subtotal so với min spend” mà không chỉ rõ subtotal của bước nào. Một tên trường có thể mang nghĩa khác nhau giữa giao diện, máy tính giá và báo cáo. Tên nghiệp vụ nên đủ để đọc mà không cần đoán: **tiền hàng đủ điều kiện sau giảm từng dòng, trước giảm cấp đơn, đã gồm thuế và không gồm phí giao**.

Với dòng i trong tập đóng góp E, có thể biểu diễn một cơ sở cụ thể như sau:

```text
đóng_góp_i = tiền_hàng_i_sau_giảm_từng_dòng_được_phép_tính
cơ_sở_B = tổng đóng_góp_i của các dòng/lượng thuộc E
đạt_ngưỡng = B >= ngưỡng_T
```

Đây chỉ là công thức của chính sách đã chọn, không phải định nghĩa duy nhất của mọi chương trình. Nếu cửa hàng muốn xét trước giảm từng dòng hoặc chưa gồm thuế, phải chọn và lưu đúng cơ sở khác, không đổi nghĩa công thức trong từng màn hình.

### 3.2. Ma trận lựa chọn cơ sở

| Thành phần cần chốt | Các lựa chọn có thể tồn tại | Hậu quả nếu bỏ trống |
|---|---|---|
| Cấp đối tượng | Toàn giỏ, từng nhà bán, nhóm giao, một ngành hàng, nhóm SKU | Dùng tiền của phần không liên quan để mở quyền giảm |
| Giá ban đầu | Giá bán áp dụng, không phải giá tham chiếu dùng quảng bá | Khách đạt nhờ giá gạch ngang dù không trả khoản đó |
| Giảm từng dòng | Trước giảm hoặc sau các giảm dòng xác định | Hai mặt hàng giống nhau có đóng góp sai khi đang khuyến mãi |
| Giảm cấp đơn khác | Trước tất cả, sau một nhóm hoặc theo chuỗi cố định | Chương trình sau nhìn tổng khác chương trình trước mà không có chính sách |
| Chính ưu đãi đang xét | Thường xét trước chính nó; nếu khác phải có quy tắc giải xác định | Tự bật/tắt vô hạn vì giảm xong lại rớt ngưỡng |
| Thuế | Đã gồm hay chưa gồm theo ngữ cảnh giá được chọn | Cùng giá danh nghĩa nhưng được cộng thuế hai lần hoặc không thống nhất |
| Phí giao và phụ phí | Có tính hay không, tính loại nào | Khách phải trả phí cao lại vô tình đủ ngưỡng hàng |
| Thẻ quà tặng/điểm | Là hàng bị loại, khoản giảm hay nguồn trả tiền theo mô hình | Dùng phương thức trả tiền làm mất quyền ưu đãi hàng |
| Tiền tệ và làm tròn | Nguyên tệ nào, đơn vị nhỏ nhất, thời điểm làm tròn | So 899.999,6 chưa chốt với nhãn 900.000 đã làm tròn |
| Lượng được tính | Lượng chọn mua, lượng hợp lệ hay lượng đã chấp nhận của đúng lần tính | Hàng bị bỏ vẫn giúp các dòng còn lại đạt ngưỡng |

Không phải mọi dự án cần tất cả lựa chọn này, nhưng mọi dự án đều cần biết cái nào có và cái nào bị loại. “Không áp dụng” là một quyết định rõ, khác với không được hỏi tới.

### 3.3. Dòng bị loại khỏi ngưỡng vẫn có thể phải trả tiền

Nếu giỏ có thẻ quà tặng mua mới hoặc sản phẩm thuộc danh mục loại trừ, tiền khách trả cho dòng đó vẫn thuộc tổng đơn. Tuy nhiên, nó không góp vào ngưỡng nếu thể lệ không cho phép. Cần giữ hai phép cộng khác nhau, không trừ dòng khỏi giao dịch chỉ để dễ tính chương trình.

Tương tự, phí giao có thể phải trả nhưng không góp ngưỡng; khoản giảm phí giao có thể có giá trị nhưng không làm tăng cơ sở hàng. Một khoản chưa biết không được tự gán bằng không để cho ra tổng “chắc chắn”. Nếu ngưỡng phụ thuộc phí hoặc thuế còn thiếu dữ kiện, kết quả ngưỡng phải là chưa xác định cho đến khi có đủ thông tin theo hợp đồng.

## 4. Chọn tập đóng góp ở đúng cấp dòng, lượng và chủ thể bán

### 4.1. Đúng biến thể và đúng chào bán

Một sản phẩm cha có biến thể đủ điều kiện và biến thể bị loại. Khách chọn SKU bị loại thì không được lấy điều kiện của SKU khác. Khi cùng SKU được hai nhà bán chào bán, giá và quyền chương trình có thể thuộc từng chào bán, không chỉ thuộc mã SKU.

Dòng tham gia quyết định nên có ít nhất: mã dòng giỏ ổn định, SKU, chào bán/nhà bán, lượng, đơn vị bán, tiền tệ, giá áp dụng, giảm dòng và lý do có/không góp ngưỡng. Nếu giỏ gộp các dòng cùng SKU, việc gộp không được xóa nhà bán, nguồn giá hoặc quyền ưu đãi khác nhau.

### 4.2. Toàn giỏ hay từng nhà bán là hai chính sách khác nhau

Giỏ có 600.000đ hàng S1 và 500.000đ hàng S2. Với chương trình của S1 yêu cầu hàng S1 từ 900.000đ, cơ sở là 600.000đ nên chưa đạt, dù tổng hàng là 1.100.000đ. Với chương trình toàn sàn cho phép cả S1 và S2 góp, cơ sở có thể là 1.100.000đ.

Một ưu đãi theo nhóm giao cũng cần danh tính nhóm ổn định hoặc quy tắc tái lập nhóm. Khi đổi địa chỉ hoặc kho làm một nhóm tách đôi, không được giữ kết quả của nhóm cũ để cấp hai lần lợi ích. Cửa hàng phải nói chương trình theo đơn, nhà bán hay kiện giao trước khi kiểm thử hành vi tách nhóm.

### 4.3. Lượng không hợp lệ không được “mượn” để đạt

Giả sử khách chọn ba A nhưng chỉ hai A có thể được chấp nhận. Nếu chính sách là từ chối toàn bộ yêu cầu khi thiếu một phần, không nhận đơn và không cấp ưu đãi chỉ vì tổng ban đầu đủ. Nếu chính sách cho khách chọn mua hai A, phải dựng lại giỏ hai A, tính lại ngưỡng và trình tổng mới để xác nhận.

Không được tự giảm lượng, tự bỏ dòng lỗi rồi giữ nguyên voucher của giỏ lớn hơn. Cũng không được coi lượng đang hiển thị trong giỏ là đã được giữ tồn. Đối với nhiều khách cùng mua chiếc cuối, cơ sở tiền dự kiến có thể giống nhau nhưng chỉ giao dịch thật sự được chấp nhận mới có quyền sử dụng lợi ích theo kết quả đó.

### 4.4. Một mặt hàng có nhiều giá chỉ đóng góp một lần

Một dòng có giá cơ sở 300.000đ, giá thành viên 280.000đ và giá đợt bán 270.000đ không đóng góp tổng 850.000đ. Chọn một giá bán hợp lệ theo hợp đồng giá, sau đó áp đúng các giảm dòng và cơ sở ngưỡng. Quyền dùng nhiều giá là bài toán chọn nguồn, không phải phép cộng để đạt chương trình.

## 5. Chốt thứ tự tính để ngưỡng không tự mâu thuẫn

### 5.1. Xét trước chính ưu đãi đang cấp

Chương trình P yêu cầu B từ 900.000đ và giảm 100.000đ; giỏ có B bằng 940.000đ trước P. Nếu xét trước P, giỏ đạt rồi còn 840.000đ hàng trong tập sau giảm. Điều này không mâu thuẫn: thể lệ đã chọn trước P làm cơ sở.

Nếu vừa áp P vừa yêu cầu tổng sau P vẫn từ 900.000đ mà không nêu đây là điều kiện khác, hệ thống có thể lặp: áp thì rớt còn 840.000đ, bỏ thì lại đạt 940.000đ. Không chữa lỗi này bằng cách chạy nhiều lần rồi lấy lần cuối hoặc lấy kết quả ngẫu nhiên của thứ tự xử lý.

Nếu doanh nghiệp thật sự yêu cầu “số tiền sau giảm vẫn từ 900.000đ”, có thể định nghĩa cơ sở thử nghiệm, công thức dự kiến và quy tắc chọn một kết quả duy nhất. Với giảm cố định 100.000đ không có yếu tố khác, điều kiện tương đương tiền trước giảm từ 1.000.000đ. Phải đặc tả nó thành một quy tắc khác, có ca biên riêng; không gắn cùng câu quảng bá của P trong ví dụ này.

### 5.2. Hai chương trình phải có quan hệ rõ

Ví dụ chương trình P1 giảm 50.000đ cho giỏ từ 500.000đ, P2 giảm 100.000đ cho giỏ từ 900.000đ. Giỏ 940.000đ có ít nhất ba chính sách có thể lựa chọn:

| Chính sách giả định | Cách xét | Kết quả với 940.000đ |
|---|---|---|
| Không kết hợp | Chọn một ưu đãi theo thứ tự đã công bố | Nếu ưu tiên lợi ích lớn nhất trong tập hợp lệ, chọn P2 giảm 100.000đ |
| Cùng cơ sở trước giảm cấp đơn | Cả hai xét trên 940.000đ, được phép cộng | Cả hai đạt, giảm tổng 150.000đ nếu không vướng trần khác |
| Theo chuỗi P1 rồi P2 | P2 xét sau P1 | P1 đạt, còn 890.000đ nên P2 chưa đạt |

Ba kết quả đều có thể được xây dựng thành chính sách nhất quán. Sai nằm ở việc các thành phần dùng ba cách khác nhau cho cùng chương trình. Cần lưu thứ tự, nhóm kết hợp, cơ sở của mỗi chương trình và phiên bản quy tắc.

### 5.3. Đạt ngưỡng không tự quyết định giá trị giảm

Một mã giảm 10% tối đa 100.000đ với ngưỡng 900.000đ không đồng nghĩa “đạt là giảm ngay 100.000đ”. Nếu tập hưởng có 940.000đ và chính sách tính 10% trên tập ấy, tiền giảm là 94.000đ. Nếu tập hưởng chỉ có phụ kiện 200.000đ, tiền giảm có thể là 20.000đ dù tập đóng góp lớn hơn nhiều.

Ngoài trần, còn phải xét giá trị không âm, giới hạn lợi ích theo số lượng, quyền kết hợp và phần tiền thực sự được hưởng. Một phép kiểm tra đạt ngưỡng trả về `true` không phải giấy phép ghi một con số giảm bất kỳ.

## 6. Thuế, phí, tiền tệ và làm tròn phải cùng một hợp đồng

### 6.1. Cơ sở đã gồm thuế không được cộng thuế thêm

Trong một thị trường giả định, dòng có giá trước thuế 500.000đ và thuế 10% nên giá gồm thuế là 550.000đ. Với ngưỡng 530.000đ:

- Chọn cơ sở trước thuế: B = 500.000đ, chưa đạt.
- Chọn cơ sở đã gồm thuế: B = 550.000đ, đạt.
- Không được lấy 550.000đ rồi cộng thêm 55.000đ để xét một lần nữa.

Khi đổi địa chỉ làm thay đổi ngữ cảnh thuế trước nhận đơn, kết quả ngưỡng có thể cần tính lại nếu cơ sở phụ thuộc thuế. Nếu chương trình dùng trước thuế và không phụ thuộc địa chỉ ở điều kiện khác, không cần bịa ảnh hưởng của địa chỉ vào cơ sở. Mỗi thành phần chỉ làm mới theo đúng dữ kiện mà nó phụ thuộc.

### 6.2. Tiền trả bằng thẻ không phải mặc nhiên là cơ sở ưu đãi

Đơn có tiền phải trả 1.070.000đ, khách dùng số dư quà tặng 200.000đ và trả thẻ 870.000đ. Nếu quà tặng là **nguồn thanh toán**, cơ sở hàng không giảm 200.000đ. Quyền ngưỡng không mất chỉ vì khách đổi cách trả tiền.

Phân biệt với trường hợp “điểm thưởng” được cửa hàng mô hình là **ưu đãi giảm tiền hàng trước chương trình đang xét**. Khi đó điểm có thể làm giảm cơ sở, nhưng phải đúng thể lệ và thứ tự. Không được vừa ghi điểm là nguồn trả tiền vừa trừ nó như giảm giá để hạ tổng hai lần.

Một chương trình riêng yêu cầu số thu bằng phương thức cụ thể là một điều kiện thanh toán bổ sung. Hãy đặt tên đúng điều kiện đó, không âm thầm đổi cơ sở của ưu đãi tiền hàng thành số còn trả bằng thẻ.

### 6.3. Không cộng trực tiếp các đồng tiền

Không cộng 500.000 VND với 20 USD thành 500.020 để xét ngưỡng. Nếu cửa hàng cho giỏ hỗn hợp nguyên tệ, phải có hợp đồng quy đổi hợp lệ và phiên bản báo giá rõ; hoặc xét từng tập theo nguyên tệ. Chương trình cần chỉ rõ ngưỡng định danh bằng đồng nào, cách lấy tỷ giá, thời hạn và thời điểm làm tròn.

Ngay cả khi mọi giá được hiển thị quy đổi sang một đồng, số hiển thị tham khảo không tự trở thành cơ sở thu tiền. Bài này dùng VND duy nhất cho ca chính để tập trung vào phạm vi và thứ tự tính.

### 6.4. So biên trên giá trị đã chuẩn hóa đúng quy tắc

Giả sử giả định tiền tệ có đơn vị nhỏ nhất là 1đ, cơ sở được tính từ những khoản dòng đã làm tròn và lưu hợp lệ. Với ngưỡng “từ 900.000đ”, ba ca biên là 899.999đ chưa đạt, 900.000đ đạt, 900.001đ đạt. Không cần và không nên thêm “epsilon” tùy ý để làm 899.999đ được xem như đủ.

Nếu hệ thống có giá trị trung gian 899.999,6đ, phải nói rõ nó chưa phải cơ sở đã chốt. Quy tắc làm tròn quyết định B cuối; cùng một hợp đồng phải được dùng ở giao diện, nhận đơn và bằng chứng kiểm thử. Không so giá trị trung gian nhưng lại giải thích bằng giá trị đã làm tròn theo cách khác.

## 7. Mô hình dữ liệu và luồng quyết định có thể giải thích

### 7.1. Phiếu quy tắc ngưỡng

| Trường nghiệp vụ | Nội dung cần lưu trong đặc tả |
|---|---|
| Chương trình và phiên bản | Mã, hiệu lực, nguồn quy tắc có thẩm quyền |
| Quyền sử dụng | Khách/kênh/thị trường/lượt dùng, quan hệ kết hợp |
| Phạm vi đóng góp | Dòng/lượng, ngành hàng, SKU, nhà bán và các loại trừ |
| Cơ sở tiền | Trước/sau giảm nào, gồm/chưa gồm thuế, có/không phí |
| Điều kiện so sánh | Giá trị, tiền tệ, ≥ hay >, cận trên nếu có |
| Bậc và chọn lợi ích | Chọn một bậc, cộng dồn hay ưu tiên xác định |
| Phạm vi hưởng và phân bổ | Dòng hưởng, trọng số, làm tròn và phần dư |
| Dữ kiện chưa đủ | Kết quả chưa xác định, dữ kiện cần khách bổ sung |
| Điểm xác nhận | Khi nào chỉ là dự kiến, khi nào được chấp nhận |
| Chính sách sau mua | Hủy/trả tác động thế nào đến ưu đãi và căn cứ hoàn |

Ngoài cấu hình, mỗi lần quyết định nên có bằng chứng: phiên bản giỏ, mã dòng/lượng đã xét, đóng góp từng dòng, tổng B, ngưỡng T, kết quả, số thiếu, lý do loại và phiên bản tiền. Thông tin giải thích cho khách chỉ cần đủ dùng, không phải lộ điều kiện nội bộ hạn chế hoặc dữ liệu người khác.

### 7.2. Luồng từ xem trước đến nhận đơn

```mermaid
flowchart TD
    A["Nhận phiên bản giỏ và ngữ cảnh mua"] --> B["Xác minh quyền dùng và chính sách kết hợp"]
    B --> C{"Đủ dữ kiện xác định?"}
    C -->|"Chưa"| D["Báo phần chưa xác định; yêu cầu dữ kiện cần thiết"]
    C -->|"Đủ"| P{"Có quyền dùng và được kết hợp?"}
    P -->|"Không"| Q["Không cấp ưu đãi; nêu lý do được phép công bố"]
    P -->|"Có"| E["Chọn đúng dòng, lượng và giá hợp lệ"]
    E --> F["Tính giảm dòng, thuế và cơ sở theo hợp đồng"]
    F --> G{"Cơ sở thỏa ngưỡng?"}
    G -->|"Không"| H["Không cấp ưu đãi; giải thích số còn thiếu"]
    G -->|"Có"| I["Tính lợi ích, trần và phân bổ từng dòng"]
    I --> J["Hiển thị tổng có phiên bản cho khách xác nhận"]
    J --> K{"Nhận được lượng hàng và quyền ưu đãi?"}
    K -->|"Không"| L["Không nhận tổng cũ; tính phương án mới để khách chọn"]
    K -->|"Có"| M["Lưu đơn, tiền và căn cứ ngưỡng đã chấp nhận"]
    M --> N["Trả cùng kết quả khi gửi lại đúng ý định"]
    M --> O["Hủy hoặc trả theo dòng và chính sách lịch sử"]
```

Sơ đồ biểu diễn các quyết định nghiệp vụ, không bắt buộc một chuỗi gọi dịch vụ cụ thể. Điểm nhận lượng và quyền ưu đãi phải bảo đảm không vượt nguồn lực và không dùng một tổng khách chưa xác nhận. Nếu thực thi cần bước giữ tạm, thất bại phải giải phóng đúng quyền tạm đã tạo, không để các tác vụ nửa chừng làm sai lần thử sau.

## 8. Sản phẩm mẫu: ngưỡng sau giảm dòng, trước giảm đơn

### 8.1. Dữ kiện và chính sách giả định

Cửa hàng bán bằng VND, mọi giá dưới đây đã gồm thuế, không tách thêm thuế. A và B được góp ngưỡng và hưởng mã P100. C phải thanh toán bình thường nhưng bị loại khỏi cả tập góp và tập hưởng. Phí giao 30.000đ không góp ngưỡng và không được giảm. Không có phụ phí khác.

P100 giảm cố định 100.000đ khi tiền hàng đủ điều kiện **sau giảm từng dòng, trước P100** đạt từ 900.000đ. Khách có quyền dùng, chương trình còn hiệu lực, không có ưu đãi cấp đơn khác. Tiền giảm được phân bổ theo đóng góp của A/B; lấy phần nguyên theo đồng rồi cấp đồng dư cho phần có phần lẻ lớn hơn, đồng hạng dùng mã dòng ổn định. Sau khi đơn được chấp nhận, cửa hàng bảo lưu ưu đãi của phần khách giữ khi một lượng được chấp thuận trả. Ca trả hàng không hoàn phí giao theo giả định.

| Dòng | Lượng × giá bán | Giảm từng dòng | Tiền sau giảm dòng | Góp ngưỡng? |
|---|---:|---:|---:|---|
| A | 2 × 300.000đ | 10% = 60.000đ | 540.000đ | Có |
| B | 1 × 400.000đ | 0đ | 400.000đ | Có |
| C | 1 × 200.000đ | 0đ | 200.000đ | Không |
| Phí giao | 30.000đ | 0đ | 30.000đ | Không |

Tổng giá bán hàng trước giảm dòng là 1.200.000đ; tổng hàng sau giảm dòng là 1.140.000đ. Cả hai đều khác cơ sở P100: B = 540.000 + 400.000 = **940.000đ**. Vì 940.000 ≥ 900.000 nên đạt. Phần vượt ngưỡng là 40.000đ, không phải tiền giảm và không phải số cần thu.

### 8.2. Tính lợi ích và phân bổ để hoàn được từng phần

Trọng số của A là 540/940; B là 400/940. Tiền giảm lý thuyết lần lượt là 57.446,8085…đ và 42.553,1914…đ. Sau chia phần nguyên được 57.446đ và 42.553đ, còn 1đ. A có phần lẻ lớn hơn nên nhận đồng dư.

| Dòng | Sau giảm dòng | P100 phân bổ | Tiền hàng thực trả |
|---|---:|---:|---:|
| A, hai chiếc | 540.000đ | 57.447đ | 482.553đ |
| B, một chiếc | 400.000đ | 42.553đ | 357.447đ |
| C, một chiếc | 200.000đ | 0đ | 200.000đ |
| Tổng hàng | 1.140.000đ | 100.000đ | 1.040.000đ |
| Phí giao | 30.000đ | 0đ | 30.000đ |
| **Tổng phải trả** | | | **1.070.000đ** |

Tổng A/B sau P100 bằng 840.000đ, thấp hơn 900.000đ. Không vì vậy mà thu hồi P100: cơ sở đã chọn là trước P100. C cũng không được hưởng 17.543đ hay một phần bất kỳ của mã chỉ vì có trong tổng đơn.

Để trả một trong hai A, cửa hàng lưu phân bổ theo lượng ổn định: A-1 thực trả 241.277đ, A-2 thực trả 241.276đ. Tổng vẫn là 482.553đ. Đây là cách chia phần dư của ví dụ; dự án có thể chọn quy tắc khác nhưng phải nhất quán và biết phần nào đã dùng khi có nhiều lần trả.

### 8.3. Khách bỏ một A trước khi chấp nhận đơn

Đây là nhánh **độc lập**, chưa có đơn hoặc tiền thu của ca 8.2. Giỏ mới còn một A, một B và một C. A sau giảm dòng là 270.000đ; cơ sở P100 chỉ còn 270.000 + 400.000 = **670.000đ**. Không đạt 900.000đ, còn thiếu 230.000đ.

Tổng mới là 270.000 + 400.000 + 200.000 + 30.000 = **900.000đ**, không áp P100. Dù tổng phải trả đúng 900.000đ, giỏ vẫn chưa đạt vì số này chứa C và phí giao. Hệ thống cần giải thích căn cứ thay vì nói chung chung “đơn chưa đủ 900.000đ”. Khách phải được thấy tổng mới và xác nhận, không tự đặt phần còn lại bằng tổng của giỏ cũ.

Nếu khách chọn thêm hàng, số “còn thiếu 230.000đ” nói về **đóng góp đủ điều kiện sau giảm dòng**, không hứa rằng thêm bất kỳ món niêm yết 230.000đ nào cũng được. Một món bị loại hoặc đang giảm 10% có thể góp khác con số niêm yết.

### 8.4. Trả một A sau khi đã mua

Trở về ca 8.2: đơn D1 đã chấp nhận, thu đủ 1.070.000đ, giao đủ hàng; chưa có hoàn trước đó. Khách được chấp thuận trả A-2. Theo chính sách bảo lưu, khoản tiền hàng phải hoàn là **241.276đ**, bám thực trả lịch sử của đúng lượng ấy. Không hoàn giá bán 300.000đ, không hoàn 270.000đ trước P100 và không tính lại mã theo giỏ hiện tại.

Phần giữ gồm A-1 241.277đ, B 357.447đ, C 200.000đ và phí giao 30.000đ, tổng **828.724đ**. Đối chiếu: 241.276 + 828.724 = 1.070.000đ. Cơ sở của hàng giữ nếu đem xét như giỏ mới sẽ dưới ngưỡng, nhưng đó không phải lý do tự truy thu mã của đơn D1 đã nhận.

Cửa hàng tạo một nghĩa vụ hoàn RF1 cho A-2. Trước khi bên thanh toán xác nhận, trạng thái là phải hoàn/đang xử lý theo sự thật. Chỉ khi có kết quả thành công mới ghi đã hoàn 241.276đ. Nhận lại cùng yêu cầu trả hoặc cùng kết quả RF1 không tăng lượng trả, không hoàn thêm và không khôi phục một lượt mã mới nếu chính sách không cho.

Nếu thể lệ khác yêu cầu điều chỉnh lợi ích khi trả hàng, phải thiết kế riêng cách tính, căn cứ chấp thuận và giới hạn đối trừ. Không được tự suy diễn truy thu chỉ từ phép so ngưỡng của một giỏ mua mới. Bài này chỉ áp chính sách bảo lưu đã nêu.

### 8.5. Bộ quy tắc đầu-cuối có thể bàn giao

Bộ sau dùng đúng dữ liệu mục 8.1–8.4. Trước chấp nhận, kết quả chỉ là báo giá có phiên bản; sau chấp nhận, bằng chứng được gắn vào D1. Các hàng nêu nhánh độc lập không phải sự kiện tiếp nối của D1.

| Quy tắc | Given — dữ kiện đã có | When — sự kiện cần xét | Then — kết quả và bằng chứng phải quan sát được |
|---|---|---|---|
| NG-01 — Tính đúng tập | Giỏ v8 có hai A, một B, một C; khách đủ quyền P100 | Tính báo giá theo phiên bản P100 được công bố | Lưu đóng góp A 540.000đ, B 400.000đ, loại C và phí; B = 940.000đ, đạt; giảm A/B 57.447đ/42.553đ; tổng 1.070.000đ |
| NG-02 — Chấp nhận | Khách xác nhận đúng v8 và 1.070.000đ; mọi lượng và lượt mã cần thiết còn nhận được | R1 được chấp nhận | Tạo đúng một D1 cùng căn cứ ngưỡng, nguồn giá, lượng, phân bổ A-1/A-2 và số tiền được chấp thuận; quyền giữ/lượt mã không vượt nguồn lực. Nếu giữ tạm thất bại, không chấp nhận tổng cũ và giải phóng đúng phần tạm |
| NG-03 — Gửi lại | R1 đã tạo D1; chương trình sau đó có thể hết hiệu lực | Nhận R1 cùng nội dung; hoặc nhận R1 với lượng khác | Cùng nội dung trả D1 theo trạng thái thực tế, không thu/giữ/tiêu lượt thêm; khác nội dung trả xung đột, không dùng kết quả D1 để nhận lượng thêm |
| NG-04 — Thay giỏ trước nhận | Nhánh độc lập: v8 chưa được nhận, khách bỏ một A thành v9 | Tính lại v9 rồi phản hồi v8 đến muộn | v9 có B 670.000đ, thiếu 230.000đ, không P100, tổng 900.000đ; giữ kết quả v9 trên màn hình. Chưa có xác nhận v9 thì chưa tạo đơn của phương án mới |
| NG-05 — Trả sau mua | D1 đã thu 1.070.000đ, giao đủ; A-2 được chấp thuận trả, chưa có hoàn | Lập nghĩa vụ RF1 của A-2 | Chỉ phải hoàn 241.276đ; giữ 828.724đ gồm phí giao không hoàn; không chạy lại ngưỡng như giỏ mới, không ghi đã hoàn khi mới gửi yêu cầu |
| NG-06 — Kết quả tiền | RF1 có cùng tham chiếu và cùng nghĩa vụ | Nhận xác nhận hoàn thành công rồi nhận lại cùng kết quả | Ghi một khoản hoàn thành công 241.276đ, không tăng lượng trả hay lượt mã; phần giữ cộng tổng hoàn đúng 1.070.000đ. Kết quả chưa rõ được đối soát theo cùng tham chiếu, không sinh nghĩa vụ thay thế trùng |

Gói bàn giao kèm bảng trên gồm phiếu ngưỡng P100, bảng đóng góp, phân bổ theo dòng/lượng, phiên bản giỏ được khách xác nhận và dấu vết các quyết định. Không chỉ giao ảnh tổng cuối vì ảnh không giải thích được hàng bị loại, dấu bằng hoặc đồng dư.

### 8.6. Vì sao chọn các quyết định này?

1. **Tách ba tập góp, hưởng và phân bổ:** C phải trả 200.000đ nhưng không đóng góp và không được giảm. Cách tách này kiểm được cả quyền mã lẫn việc không phân bổ nhầm 100.000đ sang C.
2. **Giữ cơ sở trước P100:** 940.000đ là đầu vào xét quyền, 840.000đ là kết quả sau lợi ích. Hai vai trò khác nhau tránh vòng tự bật/tắt và cho phép giải thích dấu bằng bằng dữ liệu cố định.
3. **Lưu phân bổ tới lượng ổn định:** 482.553đ của hai A không chia đều theo đồng được. Lưu A-1/A-2 giúp một người xử lý trả hàng khác tái hiện đúng 241.276đ mà không làm tròn lại hoặc hoàn trùng.
4. **Tách báo giá và giao dịch được nhận:** Một kết quả tính đạt không chứng minh còn chiếc cuối hoặc còn lượt mã. Điểm chấp nhận cần đồng thời bảo vệ lượng, quyền ưu đãi và tổng khách đã xác nhận, còn gửi lại chỉ nối về quyết định đã có.

### 8.7. Nhánh ngoại lệ: tiền đến sau khi quyền giữ đã kết thúc

Ca độc lập với D1: đơn chờ thanh toán D-LATE có cùng tổng 1.070.000đ nhưng quyền giữ đã kết thúc theo chính sách, chưa giao và chưa có khoản thu được ghi nhận. Sau đó bên thanh toán xác nhận tiền thực đến 1.070.000đ. Không phục hồi P100, không tự giữ lại hàng và không coi một phép xét ngưỡng mới là khách đã đồng ý mua lại. Theo giả định nhánh này, vận hành xác nhận không tiếp tục đơn và chấp thuận hoàn toàn bộ khoản thu muộn: một nghĩa vụ 1.070.000đ gắn đúng khoản thu, theo dõi đến kết quả thành công, sự kiện lặp không tạo hoàn thứ hai. Phí giao chưa được thực hiện trong nhánh này nên không giữ lại 30.000đ; điều đó khác chính sách không hoàn phí của D1 đã giao đủ ở mục 8.4. Một giao dịch mua mới, nếu khách muốn, phải có giá và quyền hiện hành cùng xác nhận mới.

## 9. Vòng đời thay đổi: tính lại đúng lúc, không ghi đè giao dịch cũ

### 9.1. Những sự kiện cần đánh giá lại trước cam kết

Đổi lượng, bỏ dòng, đổi SKU/chào bán, đăng nhập nhóm khách khác, đổi địa chỉ, đổi kênh, hết thời gian chương trình hoặc thay một ưu đãi kết hợp đều có thể thay đổi cơ sở/quyền. Mỗi lần tính cần gắn với phiên bản giỏ và ngữ cảnh. Một phản hồi cho giỏ v7 đến sau phản hồi v8 không được thay tổng v8 bằng kết quả cũ.

Không phải thay đổi nào cũng tác động cùng một khoản. Đổi phương thức thanh toán không làm đổi cơ sở hàng nếu phương thức chỉ là nguồn trả tiền; đổi địa chỉ có thể chỉ đổi phí giao, nhưng có thể đổi cả thuế hoặc quyền chương trình trong một thị trường khác. Hãy xác định quan hệ phụ thuộc thay vì chọn “tính lại tất cả và hy vọng giống nhau”.

### 9.2. Tranh chiếc cuối có thể làm giỏ đề xuất rớt ngưỡng

Ca độc lập: A 600.000đ và B 400.000đ đều góp ngưỡng 900.000đ; B chỉ còn một chiếc. Hai khách cùng nhìn tổng 1.000.000đ và mã giảm 100.000đ. Cả hai màn hình có thể hiện dự kiến đạt, nhưng chỉ tối đa một yêu cầu nhận được B.

Nếu chính sách yêu cầu nhận nguyên giỏ, yêu cầu thua không được tạo đơn hoặc thu tổng 900.000đ. Nếu cho mua A riêng theo lựa chọn khách, phương án A có cơ sở 600.000đ, không đạt mã, phải hiển thị tổng A mới để khách xác nhận. Không tự thu 500.000đ cho A bằng cách giữ mã của giỏ A/B.

Việc giảm giá đúng không cho phép giữ vượt tồn; việc giữ được A cũng không cho phép bỏ qua xác nhận tổng mới. Hai ràng buộc hàng và tiền phải cùng đúng tại lần chấp nhận giao dịch.

### 9.3. Yêu cầu gửi lại không được dùng để “ăn” ngưỡng lần nữa

Một yêu cầu đã chấp nhận D1 với phiên bản giỏ v8 và mã ý định R1. Khi khách gửi lại R1 cùng nội dung do mạng chậm, trả về cùng kết quả D1 theo trạng thái hiện tại, không tạo thêm đơn, giữ tồn, tiêu thụ lượt ưu đãi hoặc thu tiền. Không chạy như một giỏ mới chỉ vì chương trình đã hết hiệu lực sau lần nhận đầu.

Nếu dùng R1 nhưng thay lượng hoặc nội dung giỏ, cần nhận ra xung đột và hướng sang một ý định mới theo hợp đồng. Không âm thầm dùng ngưỡng/kết quả cũ cho một giỏ đã đổi. Ngược lại, một phản hồi chưa xác định do mất kết nối không đủ để kết luận lần trước chưa có đơn; cần đối chiếu kết quả của đúng ý định.

### 9.4. Hết hạn giữ và tiền đến muộn

Nếu đơn chờ thanh toán đã kết thúc hợp lệ và giải phóng quyền giữ, một khoản tiền đến sau đó phải được ghi nhận đúng. Nó không tự tái tạo quyền mã, giữ lại hàng hoặc mở lại đơn bằng một cơ sở ngưỡng mới. Cửa hàng cần theo dõi xử lý khoản thu không còn gắn với đơn được tiếp tục, thường bằng đối soát và nghĩa vụ hoàn theo quyết định của tình huống.

Trường hợp đơn đã được nhận và thanh toán còn trong quyền hợp lệ khác với giỏ chưa nhận. Không dùng thời điểm callback đến giao diện để thay thế toàn bộ thứ tự nghiệp vụ; cần phân xử theo mốc và bằng chứng có thẩm quyền đã được chọn.

## 10. Bảng quyết định và tiêu chí nghiệm thu

### 10.1. Những tổ hợp tối thiểu phải giải thích được

| Trường hợp | Cơ sở hoặc dữ kiện | Quyết định đúng theo chính sách mẫu |
|---|---|---|
| Đủ quyền, đúng tập, B = 899.999đ | Ngưỡng ≥ 900.000đ | Chưa đạt, thiếu 1đ |
| Đủ quyền, B = 900.000đ | Cùng hợp đồng tiền | Đạt tại dấu bằng |
| Giá tham chiếu 1.100.000đ, tiền góp thực 800.000đ | Không dùng giá tham chiếu làm cơ sở | Chưa đạt, thiếu 100.000đ |
| Hàng sau giảm 1.140.000đ nhưng C bị loại 200.000đ | B = 940.000đ | Đạt; không dùng 1.140.000đ để phân bổ P100 |
| Giỏ nhánh 8.3 phải trả 900.000đ | B = 670.000đ | Chưa đạt, dù tổng phải trả bằng ngưỡng |
| Ngưỡng dùng gồm thuế nhưng thiếu dữ kiện thuế cần thiết | Chưa tính được B đáng tin cậy | Chưa xác định, không báo đủ hoặc thiếu một số bịa |
| Đổi thẻ sang số dư quà tặng, chỉ đổi nguồn thanh toán | B không đổi | Không tự mất mã tiền hàng |
| Hàng S1 600.000đ, S2 500.000đ | Chương trình chỉ cho S1 góp | Chưa đạt ngưỡng S1 900.000đ |
| P100 làm tập A/B còn 840.000đ | Cơ sở xét trước P100 | Không thu hồi P100 của chính lần tính |
| D1 trả A-2 sau mua | Bằng chứng lịch sử mục 8.4 | Nghĩa vụ hoàn 241.276đ một lần |
| Giỏ mới v8, phản hồi v7 đến sau | Khác phiên bản | Không ghi đè kết quả v8 |
| R1 gửi lại cùng nội dung sau thành công | D1 đã tồn tại | Không phát sinh thêm cam kết hàng hoặc tiền |

### 10.2. Tiêu chí nghiệm thu theo kết quả quan sát

1. **Định nghĩa tập góp:** Cho giỏ A/B/C của mục 8.1, khi đánh giá P100, bằng chứng liệt kê A 540.000đ, B 400.000đ và loại C/phí giao với đúng lý do; B bằng 940.000đ.
2. **Không dùng giá gạch ngang:** Cho một dòng có giá tham chiếu cao hơn giá bán, khi chỉ thay giá tham chiếu, B và quyền mã không đổi nếu các dữ kiện tính tiền khác giữ nguyên.
3. **Biên ngưỡng:** Với dữ liệu hợp lệ cho ra B 899.999đ, 900.000đ và 900.001đ, kết quả lần lượt chưa đạt, đạt, đạt theo toán tử ≥.
4. **Giảm dòng đúng thứ tự:** Cho dòng A trước giảm 600.000đ và giảm dòng 60.000đ, khi cơ sở chọn sau giảm dòng, đóng góp A là 540.000đ, không phải 600.000đ.
5. **Không tự rớt sau chính ưu đãi:** Khi P100 được cấp trên B 940.000đ, phần A/B sau giảm 840.000đ không làm mã tự tắt hoặc chuỗi tính lặp lại vô hạn.
6. **Phân bổ bảo toàn:** Sau P100, giảm A/B là 57.447đ và 42.553đ; tổng giảm đúng 100.000đ, C không nhận phần giảm và tổng phải trả đúng 1.070.000đ.
7. **Bỏ hàng trước cam kết:** Khi khách bỏ một A của giỏ mẫu, B mới là 670.000đ, thiếu 230.000đ; tổng đề xuất mới là 900.000đ không có P100 và chưa tạo đơn nếu khách chưa xác nhận.
8. **Phạm vi nhà bán:** Với chương trình chỉ áp S1, thêm hàng S2 không làm tăng B của S1 dù tổng giỏ tăng.
9. **Thuế đúng cơ sở:** Trong ca 500.000đ trước thuế và thuế giả định 10%, hai chương trình chọn trước/gồm thuế cho ra B 500.000đ/550.000đ; không cộng thuế hai lần.
10. **Nguồn trả tiền:** Khi chuyển 200.000đ từ trả thẻ sang số dư quà tặng là nguồn thanh toán, B và phân bổ P100 giữ nguyên; chỉ kế hoạch thu thay đổi.
11. **Thiếu dữ kiện:** Nếu dữ kiện bắt buộc để xác định cơ sở chưa có, hệ thống không khẳng định đạt hoặc đưa số còn thiếu chính xác giả; có hành động bổ sung đúng dữ kiện cần thiết.
12. **Kết hợp chương trình:** Với cùng giỏ 940.000đ, cấu hình không kết hợp/cùng cơ sở/chuỗi cho đúng ba kết quả đã đặc tả ở mục 5.2; thứ tự phản hồi không tự chọn chính sách khác.
13. **Dữ liệu đến muộn:** Khi tính v7 rồi v8, phản hồi v7 đến sau không thay giá, số thiếu hoặc nhãn quyền của v8.
14. **Chiếc cuối:** Trong ca A/B mục 9.2, tổng lượng SKU B được chấp nhận không vượt một chiếc; yêu cầu thua không thu tổng cũ hoặc tự giữ mã cho A riêng.
15. **Gửi lại:** Sau R1 thành công, gửi lại cùng nội dung trả cùng đơn, không giữ/thu/tiêu lượt mã thêm; R1 khác nội dung được phát hiện là xung đột.
16. **Hoàn một phần:** Với D1 đã thu đủ và A-2 được chấp thuận trả, nghĩa vụ hoàn là 241.276đ; phần giữ 828.724đ và tổng đối chiếu đúng tiền gốc.
17. **Kết quả hoàn lặp:** RF1 thành công nhận hai lần chỉ ghi một khoản hoàn; tiền hoàn lũy kế, lượng trả và quyền ưu đãi không tăng lại.
18. **Giá/quy tắc mới sau mua:** Khi cấu hình chương trình hoặc giá bán hiện hành đổi sau D1, xem lại đơn và xử lý RF1 vẫn dùng căn cứ lịch sử đã nhận, không thay bằng giỏ mua mới.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả nghiệp vụ | Cách đặc tả lại |
|---|---|---|
| Lấy tổng phải trả lớn nhất trên màn hình | Phí và hàng bị loại giúp giỏ được mã ngoài thể lệ | Gọi đúng cơ sở và liệt kê từng đóng góp |
| Chỉ ghi “sau giảm” | Không biết sau giảm dòng, mã khác hay chính mã đang xét | Định danh từng lớp giảm và thứ tự |
| Dùng giá tham chiếu/niêm yết thay giá bán hợp lệ | Đạt nhờ khoản khách không thật sự mua | Chọn nguồn giá rồi tính cơ sở |
| Một danh sách dòng cho cả góp ngưỡng và hưởng giảm | Hàng chỉ góp ngưỡng bị giảm sai, hoặc không chia được lợi ích | Tách ba tập góp, hưởng và phân bổ |
| Cộng mọi nhà bán vì cùng một giỏ | Quyền chương trình S1 bị mở bằng hàng S2 | Định danh phạm vi trước phép cộng |
| Dùng tiền còn trả bằng thẻ | Đổi nguồn thanh toán làm mất mã tiền hàng | Tách nghĩa vụ đơn và kế hoạch thanh toán |
| Gán khoản chưa biết thành 0 | Báo đủ/thiếu không có bằng chứng, tổng đổi bất ngờ | Dùng trạng thái chưa xác định và ngữ cảnh tối thiểu |
| Tính lại chính mã đến khi “ổn” | Kết quả phụ thuộc số vòng lặp hoặc thứ tự xử lý | Chọn cơ sở không tự mâu thuẫn và thứ tự xác định |
| Bỏ dòng thiếu tồn nhưng giữ voucher cũ | Khách nhận lợi ích không còn đúng với giỏ mới | Tính lại phương án và lấy xác nhận trước nhận đơn |
| Mỗi lần gửi lại lại trừ một lượt mã | Khách mất quyền dù chỉ có một ý định mua | Gắn kết quả với mã ý định và nội dung |
| Trả hàng thì chạy lại ngưỡng như giỏ mới | Tự thu hồi ưu đãi hoặc hoàn sai tiền thực trả | Áp chính sách sau mua riêng, dùng phân bổ lịch sử |
| Chia tiền giảm độc lập ở mỗi lần hoàn | Sai phần dư hoặc hoàn vượt tiền của lượng gốc | Lưu phân bổ và trừ quyền còn lại theo dòng/lượng |

Một phép cộng có thể đúng tuyệt đối nhưng vẫn cộng sai tập hoặc sai phiên bản. Vì vậy, nghiệm thu phải đối chiếu được nguồn tiền chứ không chỉ thấy tổng cuối giống một ví dụ.

## Bài thực hành

### Bài 1. Tổng đơn đủ nhưng cơ sở có đủ không?

Một chương trình giảm 80.000đ khi tiền hàng đủ điều kiện sau giảm dòng, trước mã, đã gồm thuế đạt từ 800.000đ. Phí giao không góp ngưỡng. A mua hai chiếc giá 250.000đ/chiếc, giảm dòng 10%; B một chiếc 300.000đ không giảm; C một chiếc 200.000đ bị loại khỏi tập góp và hưởng. Phí giao 40.000đ. Quyền dùng và thời hạn hợp lệ. Không có tiền thu, mã khác hoặc phụ phí.

1. Tính tổng hàng trước giảm dòng, tổng hàng sau giảm dòng và B của chương trình.
2. Xác định có đạt không; số còn thiếu tính trên cơ sở nào?
3. Khách thêm D thuộc tập góp/hưởng, giá bán 60.000đ và giảm dòng 10%. Giỏ có đạt không, và tổng phải trả sau mã là bao nhiêu?
4. Nếu D bị hết hàng trước chấp nhận, hệ thống có được tự bỏ D rồi giữ mã không?

<details>
<summary>Hướng tự đối chiếu Bài 1</summary>

1. Hàng trước giảm dòng: 500.000 + 300.000 + 200.000 = 1.000.000đ. A sau giảm 450.000đ; tổng hàng sau giảm là 950.000đ. C không góp, nên B = 450.000 + 300.000 = 750.000đ.
2. Chưa đạt 800.000đ, thiếu 50.000đ đóng góp sau giảm dòng. Tổng hàng cộng phí 990.000đ không thay quyết định này.
3. D góp 54.000đ, B mới 804.000đ nên đạt. Tổng phải trả = 950.000 + 54.000 − 80.000 + 40.000 = 964.000đ. Việc phân bổ mã xuống A/B/D cần quy tắc bảo toàn nếu lưu để hoàn sau này; C không hưởng.
4. Không. Nếu không nhận nguyên giỏ, phải trả kết quả không nhận; nếu cho mua phần còn lại, dựng lại cơ sở 750.000đ, bỏ mã và trình tổng 990.000đ cho khách chọn trước khi có cam kết mới.

</details>

### Bài 2. Hai chương trình và một lần đổi phương thức trả

Giỏ có 940.000đ tiền hàng đủ điều kiện sau giảm dòng, đã gồm thuế; không có hàng loại trừ hay phí. P1 giảm cố định 50.000đ khi từ 500.000đ; P2 giảm cố định 100.000đ khi từ 900.000đ. Các quyền sử dụng đều hợp lệ. Xét ba cấu hình độc lập: (a) không kết hợp, chọn lợi ích lớn nhất trong tập hợp lệ; (b) cùng xét trên cơ sở trước giảm cấp đơn và được cộng; (c) bắt buộc P1 trước, P2 xét sau P1. Sau chọn ưu đãi, khách dùng 200.000đ số dư quà tặng là nguồn thanh toán, phần còn lại trả thẻ.

1. Tính ưu đãi và tổng phải trả cho từng cấu hình.
2. Tính phần trả thẻ, và cho biết nguồn quà tặng có làm xét lại ngưỡng hàng không.
3. Nêu lỗi nếu hệ thống vừa trừ quà tặng khỏi B vừa trừ nó một lần nữa khi tính số trả thẻ.
4. Với cấu hình (c), P2 không đạt có cho phép quay lại bỏ P1 để tự lấy P2 không?

<details>
<summary>Hướng tự đối chiếu Bài 2</summary>

1. (a) Cả hai đạt trên 940.000đ nhưng chỉ chọn P2: giảm 100.000đ, phải trả 840.000đ. (b) Cả hai dùng cơ sở 940.000đ: giảm 150.000đ, phải trả 790.000đ. (c) P1 đạt, còn cơ sở cho P2 là 890.000đ nên P2 không đạt: tổng 890.000đ.
2. Trả thẻ lần lượt 640.000đ, 590.000đ và 690.000đ. Quà tặng chỉ là nguồn trả tiền trong đề nên không làm thay ngưỡng hoặc tiền hàng của chương trình.
3. Lỗi gộp giảm giá với nguồn thanh toán: có thể làm mất quyền ưu đãi hoặc hạ nghĩa vụ phải trả hai lần. Cần giữ riêng tổng nghĩa vụ, số được trả bằng quà tặng và số thu bằng thẻ để đối chiếu.
4. Không tự đổi. Cấu hình (c) đã chọn chuỗi bắt buộc, không phải thuật toán tối ưu tổ hợp. Nếu muốn cho khách chọn phương án có lợi hơn, phải định nghĩa quyền lựa chọn khác và hiển thị đúng trước xác nhận, không để thành phần thực thi tùy tiện hoán đổi.

</details>

### Bài 3. Đạt ở thời điểm nào và hoàn bao nhiêu?

Giỏ độc lập gồm A hai chiếc 300.000đ/chiếc và B một chiếc 400.000đ, không giảm dòng; tất cả góp/hưởng mã giảm 100.000đ khi cơ sở tiền hàng trước mã từ 900.000đ. Giá đã gồm thuế, không phí. Chia mã theo tiền hàng: A nhận 60.000đ, B nhận 40.000đ; mỗi A thực trả 270.000đ, B thực trả 360.000đ. Chính sách nhận nguyên giỏ; sau mua bảo lưu ưu đãi của phần giữ. Chưa có khoản thu hoặc trả hàng trừ khi từng nhánh nói rõ.

1. Nhánh trước cam kết: khách bỏ một A. Tính B và tổng mới; có còn mã không?
2. Nhánh chiếc cuối: B chỉ còn một chiếc, hai khách cùng gửi giỏ gốc. Nêu kết quả được phép về hàng, mã và tiền đối với yêu cầu không nhận được B.
3. Nhánh sau mua độc lập: D2 đã thu đủ 900.000đ và giao đủ. Một A được chấp thuận trả, kết quả hoàn được thông báo hai lần. Khoản hoàn và phần giữ là bao nhiêu?
4. Yêu cầu đặt gốc R2 đã tạo D2, khách gửi lại R2 cùng nội dung sau khi chương trình hết hạn. Có tạo đơn mới hoặc tính lại quyền mã như giỏ mới không?
5. R2 được gửi lại nhưng lượng A đổi từ hai sang ba. Có dùng kết quả cũ để nhận lượng thêm không?

<details>
<summary>Hướng tự đối chiếu Bài 3</summary>

1. Cơ sở mới 300.000 + 400.000 = 700.000đ, chưa đạt; tổng mới 700.000đ không có mã. Cần xác nhận tổng mới trước khi nhận giao dịch.
2. Chỉ tối đa một giỏ nhận được chiếc B. Chính sách nguyên giỏ nên yêu cầu thua không có đơn được chấp nhận, không giữ A treo, không thu tổng 900.000đ và không tiêu thêm lượt mã như một đơn thành công. Không tự đổi thành đơn A giá 500.000đ.
3. Một nghĩa vụ và một khoản hoàn thành công 270.000đ cho đúng một A; phần giữ 630.000đ gồm A còn lại 270.000đ và B 360.000đ. Hai thông báo cùng kết quả không làm hoàn thành 540.000đ. Bảo lưu ưu đãi sau mua là chính sách khác với xét một giỏ mới 700.000đ ở câu 1.
4. Trả cùng kết quả D2 theo trạng thái thực tế, không nhân đôi đơn, giữ tồn, thu tiền hoặc lượt mã. Thời gian hết hạn hiện tại không sửa quyết định hợp lệ đã nhận trước đó.
5. Không. Cùng mã khác nội dung cần xử lý xung đột. Phần tăng là yêu cầu khác, phải qua giá, lượng, ngưỡng và xác nhận hiện hành theo hợp đồng, không mượn căn cứ của D2.

</details>

### Bài 4. Thiết kế hai ngưỡng khác phạm vi và kiểm phản hồi cũ

Ca độc lập, VND, giá đã gồm thuế, không phụ phí hoặc giảm khác ngoài mô tả. A của S1 mua hai chiếc 200.000đ/chiếc, giảm dòng 10%; B của S1 mua một chiếc 260.000đ không giảm dòng; D của S2 mua một chiếc 200.000đ; C là thẻ quà tặng **mua mới** giá 150.000đ. Phí giao ban đầu 30.000đ. Khách có quyền dùng cả P và Q, các nguồn lực đều đủ để chấp nhận giỏ đầu.

- P yêu cầu hàng vật lý S1 sau giảm dòng, trước P, đạt từ 600.000đ; chỉ giảm 10% tiền B, tối đa 40.000đ. A góp nhưng không hưởng P; D/C không góp hoặc hưởng P.
- Q miễn đúng phí giao 30.000đ nếu hàng vật lý mọi nhà bán sau giảm dòng, **trước giảm cấp đơn P**, đạt từ 800.000đ. C không góp Q. P/Q được kết hợp; không xét lại Q bằng số sau P.
- Khách dùng 100.000đ số dư quà tặng sẵn có như nguồn thanh toán; phần còn lại trả thẻ. Không nhầm nguồn này với dòng C mua mới.
- Sau mua, hàng giữ được bảo lưu lợi ích; trả B không hoàn phí giao, không có hoàn trước đó. Giá/lợi ích hiện hành không thay căn cứ lịch sử.

1. Lập bảng đóng góp P/Q cho từng dòng; tính quyền, tiền giảm và tổng phải trả của giỏ v1. Tính số thu bằng thẻ và giải thích vì sao số dư thanh toán không làm rớt ngưỡng.
2. Trước khi nhận đơn, khách bỏ một A thành v2. Tính P, Q, tổng mới và phần trả thẻ nếu vẫn dùng 100.000đ số dư. Phản hồi v1 đến muộn phải xử lý ra sao?
3. Một chào bán B-S2 có cùng SKU, giá 260.000đ đã gồm thuế, không giảm dòng, nhưng thuộc S2 được đề xuất thay B-S1; mọi điều kiện Q khác giữ nguyên. Viết một tiêu chí nghiệm thu để không mượn quyền P của S1; có được thay âm thầm rồi giữ kết quả v1 không?
4. Nhánh sau mua độc lập: v1 đã thành D4, thu đủ và giao đủ; trả B được chấp thuận. Tính nghĩa vụ hoàn tiền hàng và giá trị giữ lại. Nêu bằng chứng tối thiểu khi kết quả hoàn chưa rõ hoặc được gửi lại.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

1. A sau giảm dòng 360.000đ góp cả P/Q, B 260.000đ góp cả P/Q, D 200.000đ chỉ góp Q, C 150.000đ không góp ngưỡng nào. P có cơ sở 620.000đ nên đạt và chỉ giảm B 26.000đ; Q có cơ sở 820.000đ nên đạt, giảm phí giao 30.000đ. Tổng = 360.000 + 260.000 + 200.000 + 150.000 − 26.000 + 30.000 − 30.000 = **944.000đ**; thẻ thu 844.000đ sau 100.000đ nguồn số dư. Tiền hàng vật lý sau P chỉ 794.000đ không làm mất Q vì Q xét trước P. C vẫn thuộc nghĩa vụ đơn nhưng không phải tập góp, còn số dư là nguồn trả tiền, không phải khoản giảm.
2. A còn 180.000đ, B 260.000đ, D 200.000đ, C 150.000đ. Cơ sở P 440.000đ chưa đạt; cơ sở Q 640.000đ chưa đạt. Tổng mới = 180.000 + 260.000 + 200.000 + 150.000 + 30.000 = **820.000đ**, thẻ 720.000đ. Kết quả v1 không được thay v2; cần lưu/hướng phản hồi theo phiên bản và xác nhận tổng v2 trước nhận đơn. Giỏ trước đó chưa được nhận nên không có quyền giữ ưu đãi cũ.
3. Given giỏ đổi B-S1 sang B-S2 cùng SKU, When đánh giá P, Then B-S2 không góp/không hưởng P; căn cứ S1 còn hai A 360.000đ nên P chưa đạt. Q vẫn có cơ sở vật lý 820.000đ theo giá B-S2 260.000đ và các điều kiện khác của đề; nhưng đó là phép tính của phương án mới, không là quyền tự thay nhà bán. Cần báo chào bán, điều kiện, tổng mới và lấy xác nhận; không dùng kết quả S1 của v1.
4. B thực trả 234.000đ nên nghĩa vụ hoàn tiền hàng **234.000đ**, phần giữ **710.000đ** gồm A 360.000đ, D 200.000đ và C 150.000đ. 234.000 + 710.000 = 944.000đ. Không tự thu lại phí giao hoặc tính lại Q sau mua vì chính sách bảo lưu. Nguồn nào nhận hoàn cần hợp đồng phân bổ nguồn riêng; đề chưa chọn nên không suy ra toàn bộ 234.000đ về thẻ. Lưu dòng B, lượng một, phân bổ P 26.000đ, mã nghĩa vụ và tham chiếu xử lý. Chưa có kết quả xác nhận thì chỉ ghi phải hoàn/đang đối soát; gửi lại cùng tham chiếu không tạo thêm nghĩa vụ hoặc khoản hoàn. Sau xác nhận, tổng hoàn thành công cho B chỉ 234.000đ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chương trình cho hàng A góp ngưỡng nhưng chỉ giảm B cần nhiều hơn một danh sách dòng hợp lệ?
2. “Sau giảm” còn thiếu những thông tin nào để hai nhóm phát triển tính cùng kết quả?
3. Nếu khách đủ tiền nhưng chưa xác minh được nhóm khách, có thể kết luận toàn bộ quyền dùng mã đã đạt không?
4. Vì sao tổng sau chính ưu đãi thấp hơn ngưỡng không nhất thiết là lỗi?
5. Một con số “còn thiếu” cần đi kèm lời giải thích gì để không hứa sai khi khách thêm hàng đang giảm giá?
6. Vì sao trả một phần và sửa giỏ trước chấp nhận không được dùng chung một phép chạy lại ngưỡng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra</summary>

1. Cần tách tập góp, tập hưởng và tập phân bổ: tiền A có thể mở quyền nhưng không nhận giảm; trọng số phân bổ phải theo phần thực sự được hưởng. Dùng chung một tập dễ cấp lợi ích sai hoặc chia tiền không có căn cứ.
2. Phải nêu sau giảm dòng nào, trước/sau giảm cấp đơn nào, gồm/chưa gồm thuế, có/không phí, phạm vi dòng/lượng và phiên bản ngữ cảnh. Một tên chung không xác định được cơ sở so sánh.
3. Không. Có thể biết riêng kết quả cơ sở tiền nhưng quyền nhóm vẫn chưa xác định; không coi thiếu bằng chứng là đạt hoặc không đạt. Phản hồi cần nêu dữ kiện cần bổ sung phù hợp, không tiết lộ thông tin hạn chế.
4. Nếu hợp đồng chọn cơ sở trước chính ưu đãi, quyết định đạt và tổng sau giảm là hai bước khác nhau. Chạy lại bằng tổng sau giảm sẽ đổi thể lệ và có thể tạo vòng tự bật/tắt.
5. Số thiếu là đóng góp theo cơ sở đã chọn, không phải mệnh giá bất kỳ của hàng mới. Hàng bị loại, giảm dòng hoặc sai nhà bán có thể góp ít hơn, thậm chí bằng không; cần tính lại lựa chọn thực tế trước cam kết.
6. Sửa giỏ trước nhận tạo một phương án mua mới cần quyền và tổng hiện hành; trả sau mua xử lý lượng và thực trả lịch sử theo chính sách đã chấp thuận. Trộn hai việc sẽ tự truy thu hoặc hoàn sai khi phần giữ không còn đạt ngưỡng của giỏ mới.

</details>

## Checklist nghiệm thu

- [ ] Phiếu quy tắc nêu rõ tiền tệ, toán tử, ngưỡng và phiên bản có hiệu lực; có ca dưới/bằng/trên biên bằng một đơn vị tiền.
- [ ] Tập góp, tập hưởng và tập phân bổ được phân biệt; dữ liệu chứng minh hàng góp mà không hưởng và hàng bị loại vẫn phải trả.
- [ ] Mỗi đóng góp truy được đúng SKU, chào bán/nhà bán, lượng và nguồn giá của cùng phiên bản giỏ.
- [ ] Cơ sở ghi rõ trước/sau từng giảm, gồm/chưa gồm thuế và phí; đổi giá tham chiếu không làm tăng quyền sai.
- [ ] Ngưỡng của chính ưu đãi không bị chạy lại bằng kết quả sau nó ngoài thể lệ; các ưu đãi kết hợp có thứ tự/quan hệ xác định.
- [ ] Thiếu dữ kiện được ghi chưa xác định, không gán bằng không hoặc công bố số còn thiếu không có căn cứ.
- [ ] Phân bổ và phần dư bảo toàn tổng giảm, không cấp tiền cho dòng ngoài tập hưởng; trả từng lượng không hoàn vượt thực trả gốc.
- [ ] Nguồn thanh toán không bị tính thành giảm hàng; thẻ quà tặng mua mới được phân loại riêng với số dư dùng trả.
- [ ] Đổi lượng, nhà bán, địa chỉ hoặc quyền nhóm làm mới đúng phụ thuộc; phản hồi phiên bản cũ không thay tổng khách đang xác nhận.
- [ ] Ca tranh chiếc cuối chứng minh không nhận/thu tổng cũ cho yêu cầu thua, không giữ voucher sai khi tự bỏ hàng.
- [ ] Gửi lại cùng ý định không tạo đơn, giữ, lượt mã hoặc khoản thu thêm; cùng mã khác nội dung bị phát hiện.
- [ ] Hoàn sau mua dùng phân bổ và chính sách lịch sử, theo dõi cùng nghĩa vụ đến kết quả thực; callback lặp và tiền đến muộn không phục hồi quyền hoặc hoàn trùng.

## 11. Kết luận và gói bàn giao

Ngưỡng ưu đãi chỉ có nghĩa khi đi cùng một cơ sở tiền đầy đủ. Người phân tích phải định nghĩa tập đóng góp, nguồn giá, lớp giảm, thuế, phí, tiền tệ, lượng và điểm quyết định trước khi so một con số. Sau đó mới xác định lợi ích, phân bổ xuống dòng và bảo toàn tổng.

Gói bàn giao tốt cho phép một người khác tự trả lời: vì sao dòng này góp 540.000đ, vì sao dòng kia bị loại, tại sao tổng phải trả 900.000đ vẫn chưa đạt, vì sao đơn đã mua không bị chạy lại ngưỡng khi trả một phần, và sự kiện gửi lại được ngăn tạo tiền trùng ở đâu. Khi các câu hỏi ấy có cùng câu trả lời ở giỏ, nhận đơn và hoàn tiền, điều kiện “đơn từ…” mới trở thành một quy tắc nghiệp vụ có thể tin cậy.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu mô hình trên một nền tảng thực tế, không biến chính sách học tập của bài thành mặc định bắt buộc của Shopify. Khi triển khai cần đọc đúng loại ưu đãi và khả năng của hệ thống đích.

1. [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount). Tra điều kiện tối thiểu và phạm vi sản phẩm/bộ sưu tập đóng góp cho loại giảm tương ứng; giúp kiểm chứng yêu cầu tách tập thay vì chỉ lấy tổng giỏ.
2. [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations). Tra quyền kết hợp và thứ tự tính các lớp giảm; dùng khi lập hợp đồng cơ sở của từng chương trình, không suy mọi chính sách chuỗi trong ví dụ là hành vi mặc định.
3. [Shopify Admin GraphQL — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountAllocation). Tra đối tượng lưu số giảm cuối đã phân bổ ở dòng và liên hệ với chương trình; dùng để phân biệt ý định cấp giảm với bằng chứng tiền thực tế.
4. [Shopify Help Center — Discount codes](https://help.shopify.com/en/manual/discounts/discount-methods/discount-codes). Tra các chiều cấu hình như ngưỡng, sản phẩm/biến thể và giới hạn sử dụng; hỗ trợ lập phiếu quyền dùng tách biệt khỏi phép so ngưỡng tiền.
