# Xác định thông tin cần để giải thích lại tổng tiền của đơn cũ

> **Trọng tâm bài học:** Xác định bản chụp, cấu phần giá và phân bổ cần giữ để giải thích đúng tổng tiền của một phiên bản đơn cũ. **Nguyên tắc cốt lõi:** Dùng kết quả cùng căn cứ đã chốt, tách tổng gốc khỏi thanh toán và hoàn tiền, không thay bằng giá hoặc chính sách hiện tại.

## Mục tiêu học tập

- Phân biệt tổng phải trả khi chốt, số đã thu, số hoàn được chấp nhận và số đã hoàn thành công.
- Xác định dữ liệu lịch sử tối thiểu của dòng hàng, ưu đãi, thuế, phí và phiên bản giá.
- Tính toán và đối chiếu phân bổ giảm giá, phần dư làm tròn và giá trị hoàn một phần từ căn cứ đã lưu.
- Thiết kế bản bàn giao giải thích tổng tiền có đường truy vết từ cấu phần đến phiên bản và giao dịch liên quan.
- Kiểm chứng các nhánh gửi lại yêu cầu, thanh toán đến muộn, thiếu bằng chứng và thay đổi nghĩa vụ thanh toán mà không ghi đè lịch sử.

## 1. Một tổng tiền đúng nhưng không giải thích được vẫn là dữ liệu thiếu

Khách hàng mở lại một đơn mua cách đây ba tháng và hỏi: “Vì sao lúc đó tôi phải trả 704.000 đồng, trong khi hôm nay cộng giá các sản phẩm lại ra số khác?”. Đọc giá hiện tại rồi chạy lại giỏ hàng không trả lời được câu hỏi này. Giá đã đổi, mã ưu đãi có thể hết hạn, biểu phí giao hàng có thể thay đổi và một phần đơn có thể đã được hoàn tiền.

Trong nghiệp vụ thương mại điện tử, **giải thích lại tổng tiền của đơn cũ** là dựng được đường đi từ những điều kiện đã chốt của đúng phiên bản đơn hàng đến số tiền đã thông báo cho khách. Sau đó, nếu được hỏi, phải nối được số đó với các lần thanh toán, điều chỉnh và hoàn tiền phát sinh. Đây không phải việc tính một báo giá mới cho các sản phẩm tương tự.

Một lời giải thích có giá trị cần trả lời được ít nhất năm câu hỏi:

1. Khách đã mua những dòng hàng nào, với số lượng và đơn giá nào tại lúc chốt?
2. Mỗi khoản giảm, thuế và phí được tính trên cơ sở nào, có cộng vào tổng hay đã nằm trong giá?
3. Ưu đãi cấp giỏ hàng được chia về từng dòng như thế nào?
4. Số phải trả của đơn khác số tiền trừ từ thẻ hoặc ví ở điểm nào?
5. Nếu có hủy, trả hàng hay hoàn tiền, số ban đầu và số còn lại liên hệ với nhau ra sao?

Bài học tập trung vào dữ liệu nghiệp vụ cần có để trả lời các câu hỏi này. Không cần lặp lại quy trình thu thập yêu cầu BA cơ bản; trọng tâm là những quyết định dữ liệu ảnh hưởng trực tiếp đến giá phải trả, quyền dùng ưu đãi và quyền hoàn tiền của khách.

> **Nguyên tắc trung tâm:** Giữ đủ kết quả đã chốt và căn cứ giải thích tại thời điểm chốt. Không dùng trạng thái hiện tại của danh mục, chương trình khuyến mãi hoặc hồ sơ khách để thay thế bằng chứng lịch sử.

## 2. Phải nói rõ đang giải thích “tổng tiền” nào

### 2.1. Các con số có tên gần nhau nhưng khác ý nghĩa

| Đại lượng | Ý nghĩa trong đơn hàng | Không được nhầm với |
|---|---|---|
| Tiền hàng trước giảm | Tổng số lượng nhân đơn giá chốt của các dòng thuộc phiên bản đang xét | Giá niêm yết hiện tại hoặc tổng của giỏ hàng hiện tại |
| Tiền hàng sau giảm | Tiền hàng sau các giảm giá làm giảm giá bán, có phân bổ rõ về dòng | Số tiền đã thanh toán bằng thẻ |
| Tổng phải trả khi chốt | Tiền hàng sau giảm cộng các khoản thuế, phí phải cộng thêm và trừ các khoản giảm thuộc tổng đơn | Tổng tiền của tất cả giao dịch thanh toán thử lại |
| Số tiền đã thu thành công | Các giao dịch thu đã được xác nhận theo quy ước nghiệp vụ, phân biệt với giữ hạn mức | Tổng phải trả hoặc số tiền đang chờ thu |
| Số còn phải thanh toán | Phần nghĩa vụ thanh toán chưa được đáp ứng của phiên bản và các điều chỉnh hợp lệ | Số tiền khách có thể được hoàn |
| Số hoàn được chấp nhận | Khoản doanh nghiệp đã xác nhận phải hoàn theo một yêu cầu cụ thể | Khoản đã thực sự về phương thức thanh toán |
| Số đã hoàn thành công | Tổng các giao dịch hoàn thành công, không tính các lần thử bị lỗi hoặc còn chờ | Mọi yêu cầu hoàn đã tạo |
| Giá trị ròng sau hoàn | Số đã thu thành công trừ số đã hoàn thành công, trong cùng phạm vi phương thức và tiền tệ | Tổng phải trả ban đầu bị sửa lại |

“Đã thu” trong bài phải được gắn với trạng thái giao dịch cụ thể của hệ thống. Ví dụ, giao dịch thẻ mới được cấp phép giữ hạn mức chưa đồng nghĩa đã thu tiền. Với thu hộ, việc khách trả cho đơn vị vận chuyển và việc đơn vị vận chuyển chuyển tiền về người bán cũng có thể là hai mốc khác nhau. Không lấy một nhãn thanh toán mơ hồ để giải thích con số lịch sử.

### 2.2. Công thức cần có quy ước dấu và phạm vi

Với một phiên bản đơn đã chốt, có thể dùng công thức nghiệp vụ sau nếu phù hợp mô hình bán hàng:

```text
Tiền hàng trước giảm = Σ(số lượng chốt × đơn giá chốt)
Tiền hàng sau giảm = Tiền hàng trước giảm
                     − giảm trực tiếp ở dòng
                     − giảm cấp đơn phân bổ về dòng

Tổng phải trả khi chốt = Tiền hàng sau giảm
                        + phí giao hàng gốc
                        − giảm phí giao hàng
                        + thuế phải cộng thêm
                        + phụ phí phải thu khác
                        − điều chỉnh giảm giá khác thuộc phiên bản
```

Công thức này chỉ đúng khi từng thành phần được định nghĩa không trùng nhau. Nếu đơn giá đã gồm thuế, phần thuế bóc tách để trình bày không được cộng thêm lần nữa. Nếu phí giao hàng đã lưu ở dạng thuần sau giảm, không được trừ giảm vận chuyển lần thứ hai.

Một thiết kế có thể lưu mọi cấu phần theo số dương kèm loại `CHARGE` hoặc `DISCOUNT`; thiết kế khác lưu số có dấu. Cả hai đều được, nhưng hợp đồng dữ liệu phải chọn một quy ước. Không để `discount_amount = -76.000` ở nơi này và `76.000` ở nơi khác rồi cùng đưa vào phép trừ.

**Phương thức trả tiền không tự động là giảm giá.** Nếu khách dùng 50.000 đồng số dư đã nạp và trả phần còn lại qua ngân hàng, tổng phải trả của hàng hóa không giảm 50.000 đồng. Ngược lại, một mã giảm giá thực sự làm giảm giá bán thì cần xuất hiện trong cấu phần giá. Nhãn “voucher”, “điểm” hay “ví” chưa đủ để kết luận; phải xác định bản chất của từng loại quyền lợi trong mô hình cụ thể.

## 3. Chốt thời điểm và phiên bản trước khi chốt danh sách trường

### 3.1. Ba thời điểm không nên gộp thành một

- **Báo giá giỏ hàng:** kết quả tạm tính, có thể hết hiệu lực trước khi đặt đơn.
- **Chấp nhận đơn hoặc chốt giá:** mốc hệ thống xác nhận phiên bản giá được áp dụng, theo chính sách đặt hàng của doanh nghiệp.
- **Thu tiền:** mốc giao dịch thanh toán được xác nhận. Mốc này có thể sớm hơn hoặc muộn hơn việc chấp nhận đơn tùy mô hình.

Phải quy định sự kiện nào tạo ra bản chụp giá có hiệu lực. Không mặc định rằng cứ có `order_id` là mọi khoản đã được chốt. Một yêu cầu đặt hàng có thể tạo bản nháp, sau đó thất bại vì không giữ được đơn vị tồn kho cuối cùng. Bản nháp đó không phải bằng chứng khách đã có quyền mua theo giá được chấp nhận.

Khi khách gửi lại cùng một yêu cầu vì mạng chậm, hệ thống cần nhận diện lần xử lý nghiệp vụ đã có. Việc gửi lại không tạo thêm một lần tiêu thụ ưu đãi, một bộ phân bổ giảm giá hoặc một đơn thanh toán độc lập. Vì vậy, bản chụp giá cần liên hệ được với định danh yêu cầu và kết quả chấp nhận đơn, không chỉ với phiên truy cập trình duyệt.

### 3.2. Một đơn có thể có nhiều phiên bản giá hợp lệ

Sau khi chốt, doanh nghiệp có thể cho phép đổi địa chỉ làm phát sinh phí giao hàng, thêm dịch vụ hoặc bỏ một dòng trước khi xuất kho. Khi đó cần một trong các mô hình rõ ràng:

1. Tạo phiên bản giá mới, giữ phiên bản cũ và quan hệ thay thế.
2. Giữ bản chụp gốc, ghi các điều chỉnh có dấu cùng căn cứ và thời điểm hiệu lực.

Không nhất thiết triển khai cả hai mô hình. Điều bắt buộc là truy ra được số nào đã được báo cho khách tại mỗi mốc, ai hoặc sự kiện nào thay đổi nghĩa vụ thanh toán, và thay đổi đó được chấp nhận khi nào. Chỉ ghi đè `grand_total` làm mất khả năng giải thích hóa đơn, màn hình xác nhận hay email cũ.

Nếu cùng lưu phiên bản và sổ điều chỉnh, phải chỉ rõ điều chỉnh đã được phản ánh vào phiên bản nào. Nếu không, màn hình có thể lấy tổng phiên bản mới rồi cộng lại chính điều chỉnh đã nằm trong đó.

### 3.3. Thời gian cần đủ nghĩa

Nên phân biệt thời điểm phát sinh nghiệp vụ, thời điểm hiệu lực của điều kiện giá và thời điểm hệ thống nhận bản ghi. Lưu múi giờ hoặc quy ước thời gian thống nhất. Trường hợp giao dịch đến muộn, thứ tự nhận thông báo không nhất thiết là thứ tự nghiệp vụ.

Một quy tắc giảm giá “trước 23:59” không thể được giải thích đáng tin nếu chỉ giữ ngày, không giữ thời điểm chốt và múi giờ áp dụng. Tuy nhiên, không nên giữ toàn bộ dữ liệu theo dõi phiên truy cập chỉ để giải thích một tổng tiền; chỉ giữ những căn cứ thực sự được dùng.

## 4. Bộ dữ liệu tối thiểu để giải thích tổng tiền lịch sử

“Mức tối thiểu” là đủ tái lập phép cộng và giải thích quyền áp dụng. Không có nghĩa là một cấu trúc dùng chung cho mọi mô hình marketplace, xuyên biên giới hay bán theo trọng lượng. Với mỗi trường, cần biết nó là **giá trị đã chốt**, **tham chiếu lịch sử** hay **trạng thái hiện tại**.

### 4.1. Ngữ cảnh đơn và bản chụp giá

| Nhóm thông tin | Nội dung cần giữ | Vì sao cần |
|---|---|---|
| Định danh | Mã đơn ổn định, mã bản chụp hoặc phiên bản giá, định danh yêu cầu đặt hàng khi có | Chọn đúng đơn, đúng phiên bản, tránh lấy bản nháp hoặc lần gửi lại |
| Mốc chốt | Trạng thái chấp nhận giá, thời điểm chốt, múi giờ, phạm vi kênh bán | Chứng minh điều kiện nào có hiệu lực |
| Tiền tệ và đơn vị | Mã tiền tệ, đơn vị lưu số tiền, số chữ số thập phân áp dụng | Không diễn giải nhầm số nguyên lưu trong hệ thống |
| Ngữ cảnh đủ điều kiện | Kênh bán, nhóm khách hoặc quyền lợi đã xác minh, vùng tính phí nếu ảnh hưởng giá | Giải thích vì sao khách được hưởng hoặc phải trả một khoản |
| Phiên bản quy tắc | Tham chiếu đến điều kiện giá, khuyến mãi, thuế, phí, làm tròn đã áp dụng | Không để tham chiếu trỏ vào một quy tắc đã bị sửa nội dung |
| Kết quả tổng hợp | Tiền hàng trước giảm, từng loại giảm, thuế cộng thêm, phí và tổng phải trả | Có đường đối chiếu từ cấu phần đến tổng |
| Quan hệ thay đổi | Phiên bản trước, sự kiện tạo phiên bản, điều chỉnh đã bao gồm | Không cộng trùng thay đổi sau mua |

Một `rule_id` không đủ nếu bản ghi quy tắc bị sửa tại chỗ. Có thể dùng `rule_id + version`, tham chiếu bản bất biến hoặc lưu điều kiện tính đã áp dụng ngay trong bản chụp. Phải bảo đảm người đọc được thông tin cần giải thích, không chỉ nhìn thấy một mã nội bộ không còn tra được.

### 4.2. Dữ liệu từng dòng hàng

| Trường hoặc cấu phần | Yêu cầu nghiệp vụ |
|---|---|
| `order_line_id` | Ổn định trong suốt vòng đời dòng, kể cả khi sản phẩm bị ẩn hoặc đổi mã |
| Định danh biến thể và mô tả tại lúc chốt | Đủ phân biệt loại, kích cỡ, màu, gói bán và đơn vị tính đã được mua |
| Số lượng tính giá | Là số lượng thuộc phiên bản giá đang giải thích, không tùy tiện lấy số còn đang giữ chỗ |
| Đơn giá chốt và nguồn giá | Phân biệt giá bán áp dụng, giá tham chiếu và mức giá theo bậc hoặc nhóm khách |
| Thành tiền trước giảm | Kết quả nhân theo quy tắc đơn vị và làm tròn của dòng |
| Giảm trực tiếp của dòng | Từng khoản, căn cứ, thứ tự áp dụng và kết quả |
| Giảm cấp đơn phân bổ | Số tiền nhận từ từng ưu đãi cấp đơn, không chỉ tổng giảm gộp |
| Cơ sở thuế và kết quả thuế | Thuế đã nằm trong giá hay cộng ngoài, phạm vi làm tròn nếu có |
| Giá trị dòng sau giảm | Số được đưa vào tổng hàng, với định nghĩa có hoặc chưa gồm thuế rõ ràng |
| Phân bổ theo đơn vị hoặc phần có thể trả | Đủ xác định quyền lợi khi trả một phần dòng; không bắt buộc luôn tạo một bản ghi cho từng chiếc |
| Quan hệ với bộ sản phẩm, hàng tặng | Giữ được nguồn phát sinh giá và ưu đãi nếu một dòng không bán độc lập |

Không lấy “số lượng đang giao” nhân với đơn giá để giải thích tổng gốc. Một dòng đã mua hai sản phẩm có thể mới giao một, nhưng tổng giá chốt vẫn tính hai. Số lượng giữ chỗ, giao, hủy và trả cần có quan hệ với dòng để giải thích thay đổi sau mua, chứ không thay thế số lượng tính giá lịch sử.

### 4.3. Cấu phần không thuộc một sản phẩm duy nhất

| Cấu phần | Thông tin cần giữ |
|---|---|
| Ưu đãi cấp giỏ hàng | Mã và phiên bản, điều kiện đủ quyền, tập dòng đủ điều kiện, cơ sở tính, tỷ lệ hoặc giá trị cố định, trần giảm, thứ tự kết hợp, kết quả và phân bổ |
| Phí giao hàng | Phạm vi tính theo đơn, kiện, chặng hay người bán; dịch vụ, vùng tính phí đã dùng, phí gốc và phần giảm |
| Thuế | Cơ sở tính, nhóm hoặc mức áp dụng, chế độ trong giá/cộng ngoài, cấp tính và làm tròn, kết quả đã chốt |
| Phụ phí | Loại phí, căn cứ thu, đối tượng chịu phí, số tiền, có nằm trong tổng phải trả hay không |
| Điều chỉnh có lý do | Loại tăng hoặc giảm, giá trị, phạm vi, sự kiện cho phép, người hoặc hệ thống phê duyệt theo quyền |
| Tỷ giá nếu có | Cặp tiền, chiều chuyển đổi, tỷ giá áp dụng, thời điểm hoặc phiên bản, quy tắc làm tròn, số tiền ở từng tiền tệ |
| Các phương thức thanh toán | Khoản dùng số dư, thẻ, chuyển khoản, thu hộ và trạng thái thực tế; tách khỏi cấu phần giảm giá |

Bảng trên là yêu cầu thông tin, không bắt buộc gom mọi dữ liệu vào một bảng vật lý. Một phần có thể nằm trong bản chụp, một phần trong sổ giao dịch hoặc kho quy tắc bất biến. Đường dẫn truy xuất phải còn dùng được trong thời gian cần giải thích đơn.

## 5. Phân bổ và làm tròn là phần của dữ liệu nghiệp vụ

### 5.1. Vì sao không chỉ lưu tổng giảm cấp đơn?

Giả sử khách dùng mã giảm 76.000 đồng cho giỏ hàng gồm hai dòng. Lưu duy nhất con số 76.000 vẫn đủ cộng ra tổng lúc bán nhưng chưa đủ giải thích tiền được hoàn khi trả một phần đơn.

Phải biết:

- Dòng nào được tham gia ưu đãi và dòng nào bị loại.
- Cơ sở chia là giá trước giảm, sau giảm sản phẩm hay một cơ sở khác.
- Số giảm thực tế phân bổ vào từng dòng.
- Nếu một dòng có nhiều đơn vị, quyền lợi được chia cho phần trả như thế nào.
- Khi trả hàng, có giữ nguyên phân bổ đã chốt hay có quy tắc điều chỉnh ưu đãi; nếu có, đó là quy tắc nào đã được khách chấp nhận.

Không suy ra cơ sở phân bổ bằng cách nhìn thấy tỷ lệ cuối cùng “có vẻ hợp lý”. Có chương trình chỉ giảm cho một nhóm sản phẩm, có trần giảm, có thứ tự kết hợp với giảm trực tiếp và có thể loại trừ sản phẩm đã được giảm sâu.

### 5.2. Ví dụ độc lập về một đồng chênh lệch

Ba dòng đủ điều kiện có cơ sở phân bổ lần lượt 12.345, 23.456 và 34.567 đồng. Tổng cơ sở là 70.368 đồng. Cần chia khoản giảm cố định 10.000 đồng theo tỷ lệ cơ sở, làm tròn xuống trước rồi phân phần dư cho phần lẻ lớn nhất.

| Dòng | Phần tính chưa làm tròn, xấp xỉ | Làm tròn xuống | Phân bổ cuối |
|---|---:|---:|---:|
| A | 1.754,349 | 1.754 | 1.755 |
| B | 3.333,333 | 3.333 | 3.333 |
| C | 4.912,318 | 4.912 | 4.912 |
| Tổng | 10.000 | 9.999 | 10.000 |

Đồng còn thiếu được giao cho A vì phần lẻ của A lớn nhất. Nếu có hai phần lẻ bằng nhau thì cần quy tắc phá hòa ổn định, ví dụ theo thứ tự dòng đã chốt hoặc định danh dòng. Không dựa vào thứ tự kết quả trả về ngẫu nhiên của kho dữ liệu.

Dữ liệu nên lưu cả phân bổ cuối. Lưu thuật toán giúp giải thích, nhưng không nên buộc mọi lần mở đơn phải chạy lại một phiên bản chương trình cũ để biết A được giảm 1.755 hay 1.754 đồng.

Tương tự, một dòng ba sản phẩm nhận giảm 10.000 đồng cần quy tắc chia phần lẻ khi trả từng sản phẩm. Nếu quy ước đơn vị thứ nhất nhận 3.334 đồng, hai đơn vị còn lại mỗi đơn vị 3.333 đồng, phải có cách giữ ổn định kết quả đó qua nhiều lần trả. Không hoàn ba lần mỗi lần một phần ba rồi làm tròn độc lập khiến tổng vượt hoặc thiếu so với quyền lợi của cả dòng.

### 5.3. Thuế, phí và tiền tệ phải có quy ước riêng

- Chế độ giá đã gồm thuế và chế độ thuế cộng ngoài cần được nhận diện rõ; không đoán từ tên `subtotal`.
- Tính thuế theo từng dòng rồi cộng có thể khác tính trên tổng đơn rồi làm tròn. Bản chụp phải phản ánh cấp tính thực tế.
- Phí giao hàng có thể là phí của một kiện hoặc phí chung của đơn. Tách kiện vận hành không tự động cho phép thu thêm phí từ khách.
- Nếu đơn bán bằng một tiền tệ và thanh toán hoặc hoàn bằng tiền tệ khác, không cộng trực tiếp hai loại tiền. Phải tách số tiền của đơn, số tiền giao dịch, quy tắc chuyển đổi và phí của bên thanh toán nếu có.
- Số tiền nên được biểu diễn chính xác theo đơn vị đã định nghĩa. Tránh sai số nhị phân khiến tổng các dòng lệch vài đơn vị tiền. Không mặc định mọi đồng tiền đều có hai chữ số thập phân.

Bài học không xác định nghĩa vụ thuế hay quyền thu phí theo pháp luật cho một thị trường cụ thể. Mục tiêu là dữ liệu phải chứng minh đúng chính sách và chế độ đã được đơn hàng áp dụng, thay vì tự suy ra một mức thuế hiện hành cho giao dịch cũ.

## 6. Ví dụ hoàn chỉnh: giải thích đơn EC-1042

### 6.1. Dữ kiện đã chốt

Tình huống học tập giả định bán hàng trong cùng một tiền tệ VND. Mọi số tiền được lưu bằng số đồng nguyên. Giá sản phẩm và phí được trình bày đã gồm phần thuế nếu có; ví dụ không bóc tách nghĩa vụ thuế và **không có khoản thuế cộng thêm**. Không được lấy ví dụ này làm quy tắc thuế cho một ngành hay địa phương.

Đơn EC-1042 có bản chụp giá `PRICE-EC1042-v1`, được chấp nhận lúc 10:00 ngày 10/08/2026 theo múi giờ `+07:00`:

| Dòng | Sản phẩm/biến thể tại lúc chốt | Số lượng | Đơn giá chốt | Thành tiền trước giảm | Giảm trực tiếp |
|---|---|---:|---:|---:|---:|
| L1 | Áo cơ bản, xanh, M | 2 | 300.000 | 600.000 | 40.000 |
| L2 | Túi vải, đen | 1 | 200.000 | 200.000 | 0 |
| Tổng | | 3 | | 800.000 | 40.000 |

Giảm trực tiếp của L1 là 20.000 đồng trên mỗi áo. Sau giảm trực tiếp, cơ sở đủ điều kiện của chương trình `GIAM10-v3` là:

```text
L1: 600.000 − 40.000 = 560.000
L2: 200.000 − 0      = 200.000
Tổng cơ sở          = 760.000
```

Chương trình giảm 10% trên tổng cơ sở đủ điều kiện; hai dòng đều đủ điều kiện, không vướng trần trong tình huống này. Kết quả là 76.000 đồng. Phân bổ theo cơ sở sau giảm trực tiếp:

```text
L1 nhận: 76.000 × 560.000 / 760.000 = 56.000
L2 nhận: 76.000 × 200.000 / 760.000 = 20.000
```

Kết quả các dòng sau mọi giảm giá sản phẩm:

| Dòng | Sau giảm trực tiếp | Giảm cấp đơn phân bổ | Giá trị hàng sau giảm |
|---|---:|---:|---:|
| L1 | 560.000 | 56.000 | 504.000 |
| L2 | 200.000 | 20.000 | 180.000 |
| Tổng | 760.000 | 76.000 | 684.000 |

Phí giao hàng gốc là 30.000 đồng, giảm phí giao hàng 10.000 đồng theo quyền lợi đã chốt. Không có phụ phí khác và không có thuế cộng thêm:

```text
Tổng phải trả = 800.000 − 40.000 − 76.000 + 30.000 − 10.000
              = 704.000 đồng
```

Đây là chuỗi giải thích đầy đủ: giá gốc của các dòng, giảm trực tiếp, giảm cấp đơn, phí giao hàng và giảm phí giao hàng. Chỉ đưa cho khách ba nhãn “tạm tính”, “ưu đãi”, “tổng” có thể đủ cho màn hình ngắn, nhưng dữ liệu phía sau vẫn cần chi tiết nêu trên.

### 6.2. Vì sao ngân hàng chỉ ghi nợ 654.000 đồng?

Khách dùng 50.000 đồng số dư đã nạp, không phải ưu đãi giảm giá, và trả 654.000 đồng qua ngân hàng. Cả hai khoản đều đã được xác nhận thu theo giả định tình huống.

```text
Số dư đã nạp dùng để trả:  50.000
Khoản ngân hàng đã thu:   654.000
Tổng đáp ứng thanh toán:  704.000
```

Không sửa tổng phải trả thành 654.000 đồng để “khớp ngân hàng”. Cũng không ghi 50.000 đồng vào giảm giá lần thứ hai. Có thể trình bày cho khách: “Tổng đơn 704.000 đồng; đã dùng số dư 50.000 đồng; thanh toán qua ngân hàng 654.000 đồng”.

### 6.3. Giá hiện tại không làm thay đổi bằng chứng cũ

Một tháng sau, đơn giá áo thành 330.000 đồng, túi thành 180.000 đồng, chương trình giảm hết hạn và phí giao hàng hiện tại là 45.000 đồng. Một giỏ hàng mới với cùng số lượng có thể ra:

```text
2 × 330.000 + 180.000 + 45.000 = 885.000 đồng
```

Con số 885.000 đồng là báo giá mới theo các giả định mới. Không dùng nó để kết luận đơn cũ tính sai 181.000 đồng. Phải đọc `PRICE-EC1042-v1`, không đọc giá bán mới để giải thích 704.000 đồng đã chốt.

### 6.4. Sản phẩm bàn giao và các lựa chọn thiết kế

Bộ đầu ra của ca này gồm bản chụp dữ liệu ở mục 7, bảng giải thích dưới đây và các tiêu chí kiểm chứng ở mục 11. Giả định sau mua: khách được chấp nhận trả một áo L1, giữ nguyên phân bổ ưu đãi, không hoàn phí giao hàng; một khoản hoàn 252.000 đồng về ngân hàng đã thành công đúng một lần. Các bước tính chi tiết và liên kết hoàn được trình bày ở mục 9.

| Thành phần bản giải thích | Giá trị hoặc bằng chứng phải bàn giao |
|---|---|
| Phạm vi câu hỏi | Tổng đã xác nhận của `EC-1042`, bản `PRICE-EC1042-v1`, tiền VND; không phải báo giá mới 885.000 đồng |
| Đường tính tổng gốc | `800.000 − 40.000 − 76.000 + 30.000 − 10.000 = 704.000` đồng |
| Phân bổ chứng minh quyền lợi | Giảm cấp đơn L1/L2 là 56.000/20.000; giá trị thuần mỗi áo L1 là 252.000 đồng |
| Đối chiếu thanh toán gốc | Số dư đã nạp 50.000 + ngân hàng đã thu 654.000 = 704.000 đồng |
| Biến động sau mua | Một áo L1 được hoàn 252.000 về khoản ngân hàng gốc; định danh yêu cầu và giao dịch hoàn nối về đúng đơn, phiên bản, dòng và số lượng |
| Kết quả sau hoàn thành công | Tổng chốt v1 vẫn 704.000; đã hoàn 252.000; thu ròng 452.000 gồm ngân hàng 402.000 và số dư đã dùng 50.000 đồng |

Ba quyết định thiết kế cần giải thích trong bàn giao:

1. **Giữ kết quả đã chốt cùng tham chiếu quy tắc bất biến:** kết quả cho biết đã tính bao nhiêu, còn căn cứ giải thích vì sao; chỉ giữ một trong hai không đủ khi danh mục hoặc chương trình thay đổi.
2. **Giữ phân bổ đến phạm vi có thể trả:** tổng giảm 76.000 đồng không tự cho biết một áo được hoàn bao nhiêu. Lưu phần phân bổ của L1 và cách chia cho hai áo mới chứng minh được 252.000 đồng.
3. **Tách phiên bản giá khỏi sổ thu/hoàn:** cùng một tổng chốt có thể đi qua nhiều trạng thái giao dịch. Tách hai loại dữ liệu giúp giải thích đúng cả xác nhận ban đầu lẫn dòng tiền sau mua mà không đếm trùng.

**Nhánh ngoại lệ:** Nếu khoản hoàn 252.000 đồng mới được tiếp nhận nhưng chưa thành công, giữ tổng gốc 704.000, ghi đã hoàn thành công bằng 0 và thu ròng thực tế bằng 704.000 đồng; 452.000 chỉ là giá trị dự kiến có điều kiện. Nếu mất bằng chứng phân bổ L1/L2, không tự suy ngược 252.000 từ quy tắc hôm nay: đánh dấu giới hạn giải thích, nối hồ sơ xử lý thiếu dữ liệu và chỉ xác nhận phần còn đủ căn cứ.

## 7. Một cấu trúc bản chụp để thảo luận yêu cầu dữ liệu

Cấu trúc sau minh họa dữ liệu giá của tình huống, không quy định API hay mô hình lưu trữ bắt buộc. Tên trường dùng hậu tố `_vnd` để không mơ hồ về đơn vị. Tham chiếu phiên bản quy tắc phải dẫn đến nội dung bất biến hoặc bản lưu tương đương.

```json
{
  "order_id": "EC-1042",
  "price_snapshot_id": "PRICE-EC1042-v1",
  "price_revision": 1,
  "pricing_state": "ACCEPTED",
  "accepted_at": "2026-08-10T10:00:00+07:00",
  "currency": "VND",
  "amount_unit": "ONE_VND",
  "tax_presentation": "INCLUDED_IN_DISPLAYED_AMOUNTS",
  "tax_added_vnd": 0,
  "rounding_policy_ref": "ROUND-VND-v2",
  "order_request_ref": "REQ-EC1042-01",
  "lines": [
    {
      "order_line_id": "L1",
      "variant_ref": "SHIRT-BLUE-M",
      "name_snapshot": "Áo cơ bản, xanh, M",
      "quantity_priced": 2,
      "unit": "cái",
      "unit_price_vnd": 300000,
      "gross_vnd": 600000,
      "line_discount_vnd": 40000,
      "line_discount_rule_ref": "SHIRT20K-v1",
      "order_discount_basis_vnd": 560000,
      "order_discount_allocations": [
        {"promotion_ref": "GIAM10-v3", "amount_vnd": 56000}
      ],
      "net_goods_vnd": 504000,
      "partial_return_basis": {
        "quantity": 2,
        "equal_net_per_unit_vnd": 252000,
        "policy_ref": "RETURN-KEEP-ALLOCATION-v1"
      }
    },
    {
      "order_line_id": "L2",
      "variant_ref": "BAG-BLACK",
      "name_snapshot": "Túi vải, đen",
      "quantity_priced": 1,
      "unit": "cái",
      "unit_price_vnd": 200000,
      "gross_vnd": 200000,
      "line_discount_vnd": 0,
      "order_discount_basis_vnd": 200000,
      "order_discount_allocations": [
        {"promotion_ref": "GIAM10-v3", "amount_vnd": 20000}
      ],
      "net_goods_vnd": 180000,
      "partial_return_basis": {
        "quantity": 1,
        "equal_net_per_unit_vnd": 180000,
        "policy_ref": "RETURN-KEEP-ALLOCATION-v1"
      }
    }
  ],
  "order_promotions": [
    {
      "promotion_ref": "GIAM10-v3",
      "eligibility_ref": "ELIG-EC1042-01",
      "eligible_line_ids": ["L1", "L2"],
      "basis_after_line_discount_vnd": 760000,
      "rate_percent": 10,
      "discount_vnd": 76000,
      "allocation_policy_ref": "PROPORTIONAL-BASIS-v1"
    }
  ],
  "shipping": {
    "scope": "ORDER",
    "service_ref": "STANDARD-v2",
    "zone_ref": "ZONE-01-v4",
    "gross_fee_vnd": 30000,
    "discount_vnd": 10000,
    "discount_rule_ref": "SHIP10K-v2",
    "net_fee_vnd": 20000
  },
  "totals": {
    "gross_goods_vnd": 800000,
    "line_discount_vnd": 40000,
    "order_discount_vnd": 76000,
    "net_goods_vnd": 684000,
    "shipping_net_vnd": 20000,
    "other_fees_vnd": 0,
    "grand_total_vnd": 704000
  }
}
```

Bản chụp không chứa số thẻ, thông tin đăng nhập ví hay toàn bộ địa chỉ. Đối với giải thích phí, vùng tính phí và dịch vụ đã chốt có thể là bằng chứng cần thiết; dữ liệu cá nhân chi tiết chỉ được giữ và hiển thị theo nhu cầu được phép. Nhân viên chăm sóc khách hàng thường cần hiểu “vùng tính phí nào”, không cần được xem mọi dữ liệu thanh toán nhạy cảm.

Tình trạng thu tiền nên được dẫn từ sổ giao dịch có định danh riêng. Tách nó khỏi bản chụp giá giúp tránh việc một thông báo thanh toán đến muộn làm thay đổi câu trả lời cho câu hỏi “lúc chốt đơn, khách phải trả bao nhiêu?”.

`partial_return_basis` trong ví dụ chỉ áp dụng vì hai áo nhận phân bổ bằng nhau và chính sách đã chốt giữ nguyên phân bổ. Với combo, nhiều mức giá trong một dòng hoặc phần lẻ không chia đều, không thể dùng trường “giá thuần bằng nhau trên mỗi đơn vị” như một quy tắc tổng quát.

## 8. Luồng giải thích lại đơn cũ

```mermaid
flowchart TD
    A[Chọn mã đơn và câu hỏi tiền cần giải thích] --> B[Chọn bản chụp giá đã chốt đúng thời điểm]
    B --> C[Đọc dòng hàng và cấu phần giá lịch sử]
    C --> D[Đối chiếu giảm giá, thuế, phí và phân bổ]
    D --> E{Các cấu phần có khớp tổng đã chốt?}
    E -- Có --> F[Trình bày tổng gốc và căn cứ]
    E -- Không --> G[Đánh dấu thiếu hoặc lệch bằng chứng]
    F --> H{Có hỏi về thanh toán hoặc hoàn?}
    H -- Có --> I[Ghép giao dịch và điều chỉnh bằng định danh]
    I --> J[Trình bày số đã thu, đã hoàn và còn chờ riêng]
    H -- Không --> K[Kết thúc giải thích tổng gốc]
    G --> L[Chuyển xử lý sai lệch, không tính bù bằng giá hiện tại]
```

### 8.1. Chọn phạm vi câu hỏi

Nếu khách hỏi vì sao xác nhận đơn là 704.000 đồng, giải thích phiên bản giá đã xuất hiện trong xác nhận đó. Nếu khách hỏi vì sao ngân hàng ghi nợ ít hơn, đọc thêm phương thức thanh toán. Nếu hỏi vì sao trả một áo chỉ được hoàn 252.000 đồng, phải đọc thêm phân bổ ưu đãi và chính sách trả hàng đã áp dụng.

Không mặc định lấy phiên bản mới nhất cho mọi câu hỏi. Một thay đổi phí sau khi khách xác nhận có thể tạo ra tổng hiện tại khác tổng đã xuất hiện trong email ban đầu. Cần nói rõ đang giải thích mốc nào.

### 8.2. Dựng phép tính từ dữ liệu đã lưu

Trình tự đối chiếu hữu ích:

1. Kiểm tra đơn vị tiền, trạng thái chốt và phạm vi phiên bản.
2. Cộng thành tiền trước giảm của các dòng; phân biệt giá bán với giá gạch ngang tham chiếu.
3. Đối chiếu giảm trực tiếp từng dòng.
4. Kiểm tra tổng phân bổ của mỗi chương trình bằng kết quả giảm của chính chương trình đó.
5. Cộng giá trị hàng sau giảm.
6. Thêm phí và thuế phải cộng ngoài, trừ các khoản giảm chưa được phản ánh.
7. Đối chiếu với tổng đã chốt, trình bày chênh lệch nếu có.
8. Chỉ khi câu hỏi cần, ghép các giao dịch thanh toán hoặc hoàn tiền theo định danh và trạng thái.

Việc tính lại các phép cộng để đối chiếu không phải chạy lại cơ chế xét điều kiện bằng dữ liệu hiện tại. Có thể xác minh `560.000 × 10% = 56.000` từ căn cứ đã lưu. Không được hỏi hồ sơ thành viên hiện tại để quyết định khách cũ “còn đủ điều kiện” nhận khoản giảm đã chốt hay không.

### 8.3. Khi dữ liệu không đủ

Nếu đơn cũ chỉ còn tổng 704.000 đồng nhưng mất phân bổ 76.000 đồng, có thể xác nhận tổng đã ghi nhận nếu bằng chứng đủ; không được khẳng định chắc từng dòng nhận giảm bao nhiêu. Cần phân biệt:

- **Đã biết:** tổng đã chốt và các khoản còn bằng chứng.
- **Chưa biết:** cấu phần hoặc căn cứ đã thất lạc.
- **Ước tính phục vụ điều tra:** phép tính giả định, chưa được dùng như chứng từ lịch sử hay quyền hoàn tiền chính thức.

Không âm thầm tạo một dòng “điều chỉnh khác” để ép tổng khớp. Nếu có khôi phục dữ liệu từ nguồn hợp lệ, phải lưu nguồn và việc bổ sung, không giả làm bản chụp nguyên thủy.

## 9. Hủy, trả và hoàn không được xóa lịch sử giá ban đầu

### 9.1. Trả một áo trong tình huống EC-1042

Giả định chính sách của tình huống cho phép trả một áo, giữ nguyên ưu đãi đã phân bổ, không thu hồi giảm giao hàng và không hoàn phí giao hàng. Mỗi áo đã nhận:

```text
Đơn giá chốt:                         300.000
Giảm trực tiếp trên một áo:           20.000
Giảm cấp đơn phân bổ trên một áo:     28.000
Giá trị hàng được hoàn trên một áo:  252.000
```

Khoản hoàn 252.000 đồng được chấp nhận cho đúng một đơn vị L1. Theo giả định phương thức của tình huống, toàn bộ khoản này được hoàn về khoản ngân hàng đã thu 654.000 đồng; số dư đã nạp 50.000 đồng không bị hoàn ở lần này. Đây là chính sách hoàn phương thức của ví dụ, không phải quy tắc áp dụng cho mọi doanh nghiệp.

Sau khi hoàn thành công:

| Góc nhìn | Số tiền |
|---|---:|
| Tổng phải trả khi chốt v1 | 704.000 |
| Tổng đã thu ban đầu từ hai nguồn | 704.000 |
| Hoàn đã chấp nhận cho một áo | 252.000 |
| Hoàn đã thành công | 252.000 |
| Giá trị thu ròng sau hoàn | 452.000 |
| Phần ngân hàng thu ròng | 402.000 |
| Phần số dư đã nạp đã dùng còn lại | 50.000 |

Giá trị hàng còn lại và phí trong tình huống cũng bằng `252.000 + 180.000 + 20.000 = 452.000` đồng. Hai phép đối chiếu bằng nhau vì giả định không có khoản điều chỉnh khác, không phải vì cứ mọi hoàn tiền đều làm giá trị hàng còn lại thay đổi tương ứng. Một khoản bồi hoàn dịch vụ, chẳng hạn, cần được phân loại riêng.

Nếu giao dịch hoàn mới được chấp nhận nhưng còn chờ, số đã hoàn thành công vẫn là 0 đồng. Phải hiển thị “dự kiến hoàn 252.000 đồng” hoặc “đang xử lý hoàn”, không khẳng định khách đã nhận tiền và không tính giá trị thu ròng thực tế thành 452.000 đồng trước khi có kết quả tương ứng.

### 9.2. Bản ghi điều chỉnh cần liên kết đủ sâu

Một bản ghi hoàn hoặc điều chỉnh nên có:

- Định danh yêu cầu và sự kiện nghiệp vụ duy nhất.
- Mã đơn, bản chụp giá tham chiếu, dòng và số lượng liên quan nếu có.
- Loại khoản: tiền hàng, phí giao hàng, thuế, bồi hoàn hoặc loại khác đã định nghĩa.
- Căn cứ chính sách và số tiền được chấp nhận theo từng cấu phần.
- Liên hệ với khoản thu gốc và phương thức hoàn nếu đã chọn.
- Trạng thái, thời điểm và định danh giao dịch hoàn thực tế.
- Quan hệ với lần thử trước hoặc giao dịch thay thế, để không cộng trùng.

Không buộc “một yêu cầu trả” luôn tương ứng “một giao dịch hoàn”. Có thể một yêu cầu được hoàn qua nhiều phương thức hoặc một giao dịch hoàn tổng hợp nhiều dòng; quan hệ phải giải thích được tổng mà không làm mất phạm vi quyền lợi.

### 9.3. Chính sách tính lại ưu đãi phải là một quyết định minh bạch

Một số doanh nghiệp giữ nguyên phân bổ cũ khi trả một phần; doanh nghiệp khác có điều kiện thu hồi một phần ưu đãi khi đơn không còn đáp ứng ngưỡng. Dữ liệu phải thể hiện chính sách áp dụng cho đơn và kết quả tính cụ thể. Không tự dùng chương trình đang chạy để tái xét đơn cũ.

Nếu có điều chỉnh thu hồi ưu đãi, phải tách được giá trị hàng trả, phần ưu đãi bị điều chỉnh và các phí được hoặc không được hoàn. Không gộp tất cả thành một số âm vô danh. Những chính sách ảnh hưởng quyền lợi khách cần được xác định và kiểm tra tính phù hợp trước khi dùng; bài học không coi bất kỳ cách thu hồi nào là mặc nhiên hợp lệ.

## 10. Các tình huống làm lộ yêu cầu dữ liệu còn thiếu

### 10.1. Nhiều người cùng mua sản phẩm cuối

Hai giỏ hàng có thể cùng nhìn thấy giá và ưu đãi. Chỉ yêu cầu đặt hàng nào được hệ thống chấp nhận sau kiểm tra tồn kho theo quy tắc mới tạo nghĩa vụ giá tương ứng. Bản chụp báo giá không được tự biến thành đơn hợp lệ chỉ vì một giao dịch đến muộn.

Dữ liệu cần nối được yêu cầu đặt hàng, kết quả giữ chỗ hoặc xác nhận số lượng, bản chụp giá và trạng thái chấp nhận đơn. Nếu thanh toán thành công cho một yêu cầu không thể chấp nhận, phải đi vào xử lý ngoại lệ hoặc hoàn theo quy trình, không giả tạo dòng hàng để ép số đã thu bằng một tổng đơn không tồn tại.

### 10.2. Khách gửi lại yêu cầu đặt hàng hoặc hệ thống nhận trùng thông báo

Một yêu cầu đã chấp nhận khi được gửi lại phải tham chiếu kết quả nghiệp vụ đã có theo quy tắc chống trùng. Nếu trả về đơn cũ, phải trả đúng bản chụp đã chốt, không tính lại theo giá vừa thay đổi.

Tương tự, hai thông báo thành công của cùng một giao dịch không phải hai lần thu. Hai thông báo của cùng một giao dịch hoàn không phải hai lần hoàn. Giải thích tổng tiền phải dựa trên giao dịch nghiệp vụ duy nhất, không đếm số thông báo nhận được.

### 10.3. Tách kiện và thay đổi vận hành

Kho tách một đơn thành hai kiện không mặc nhiên làm tăng tổng phí khách phải trả. Nếu phí giao hàng đã chốt là 20.000 đồng thuần, phí mà người bán thực trả cho hai kiện là dữ liệu chi phí khác. Muốn thu thêm từ khách phải có căn cứ nghiệp vụ, sự chấp nhận khi cần và bản ghi điều chỉnh riêng.

Ngược lại, nếu mô hình đã tính phí theo từng người bán hoặc từng kiện ngay lúc chốt, bản chụp phải giữ các phạm vi đó. Chỉ lưu một nhãn “phí giao hàng” dễ làm mất khả năng giải thích khi khách hủy một phần.

### 10.4. Hàng tặng, combo và sản phẩm đã xóa

Dòng giá bằng 0 vẫn có thể cần lưu để giải thích quyền lợi khuyến mãi. Combo có giá gói khác tổng giá từng món cần giữ quan hệ gói và cách phân bổ giá dùng khi hủy hoặc trả. Không giả sử mọi dòng giá 0 là lỗi và không dùng giá bán lẻ hiện tại của quà tặng để tính số hoàn.

Nếu biến thể sản phẩm bị xóa hoặc đổi tên, bản chụp mô tả và đơn vị tính phải còn đủ để nhận diện nội dung đơn. Tham chiếu danh mục chỉ hỗ trợ truy vết, không phải điều kiện duy nhất để đọc được đơn cũ.

### 10.5. Đơn nhập từ hệ thống cũ

Dữ liệu chuyển đổi có thể chỉ giữ tổng hàng, tổng giảm và tổng phải trả, không giữ từng cơ sở tính. Cần đánh dấu chất lượng bằng chứng, nguồn nhập và giới hạn giải thích. Không lấy thuật toán hiện tại tự phân bổ ngược rồi trình bày đó là phân bổ lịch sử chắc chắn.

Có thể xác lập chính sách nghiệp vụ xử lý hoàn cho các đơn thiếu dữ liệu sau khi được phê duyệt, nhưng đó là một quyết định mới có căn cứ riêng. Không nên che nó bên trong thao tác “đọc lại tổng tiền”.

## 11. Tiêu chí nghiệm thu cho khả năng giải thích đơn cũ

Các tiêu chí dưới đây mô tả hành vi và bằng chứng quan sát được. Giá trị tiền dùng tình huống EC-1042 nếu không nêu ví dụ độc lập.

| Mã | Điều kiện hoặc sự kiện | Kết quả cần quan sát |
|---|---|---|
| AC01 | Mở bản chụp `PRICE-EC1042-v1` | Nhận diện đúng trạng thái đã chấp nhận, thời điểm và tiền tệ VND |
| AC02 | Cộng giá trị trước giảm của L1 và L2 | Kết quả 800.000 đồng, không lấy giá hiện tại |
| AC03 | Kiểm tra giảm trực tiếp | L1 là 40.000, L2 là 0; cơ sở sau giảm là 760.000 đồng |
| AC04 | Kiểm tra chương trình `GIAM10-v3` | Có căn cứ hai dòng đủ điều kiện, mức giảm 76.000 và tham chiếu điều kiện lịch sử |
| AC05 | Cộng phân bổ chương trình | 56.000 + 20.000 = 76.000 đồng, không có phần giảm vô chủ |
| AC06 | Cộng giá trị hàng sau giảm | L1 là 504.000, L2 là 180.000, tổng 684.000 đồng |
| AC07 | Đối chiếu vận chuyển | Phí gốc 30.000, giảm phí 10.000, phần cộng thuần 20.000 đồng |
| AC08 | Tổng hợp các cấu phần | Tổng phải trả 704.000 đồng; thuế đã nằm trong giá không bị cộng lần nữa |
| AC09 | Khách dùng số dư đã nạp 50.000 và ngân hàng thu 654.000 | Tổng thanh toán 704.000; số dư không bị coi là giảm giá |
| AC10 | Giá danh mục và phí hiện tại thay đổi | Phần giải thích v1 vẫn giữ nguyên số liệu lịch sử |
| AC11 | Chương trình khuyến mãi đã hết hạn hoặc được sửa | Vẫn đọc được điều kiện phiên bản đã áp dụng, không tái xét quyền bằng chương trình hiện tại |
| AC12 | Sản phẩm bị ẩn hoặc đổi tên | Vẫn đọc được tên, biến thể và đơn vị tính của dòng lúc chốt |
| AC13 | Khách gửi lại đúng yêu cầu đặt hàng đã chấp nhận | Không tạo thêm đơn nghiệp vụ, giảm giá hay tổng thanh toán độc lập; kết quả nối đúng bản chụp cũ |
| AC14 | Hai người cùng mua đơn vị tồn cuối, một yêu cầu không được chấp nhận | Không trình bày báo giá của yêu cầu thất bại như nghĩa vụ giá của một đơn đã chốt |
| AC15 | Tách đơn thành hai kiện vì vận hành, không có thay đổi giá được chấp thuận | Tổng phí khách phải trả của v1 không tự tăng |
| AC16 | Chấp nhận trả một áo theo giả định tình huống | Có căn cứ 300.000 − 20.000 − 28.000 = 252.000 đồng; không dùng giá áo mới |
| AC17 | Hoàn 252.000 mới ở trạng thái chờ | Tách số hoàn đã chấp nhận khỏi số hoàn thành công, không báo khách đã nhận tiền |
| AC18 | Hoàn ngân hàng 252.000 thành công một lần | Thu ròng hai nguồn 452.000, trong đó ngân hàng 402.000 và số dư đã dùng 50.000 đồng |
| AC19 | Nhận trùng thông báo của cùng giao dịch hoàn | Số đã hoàn vẫn là 252.000, không tăng thành 504.000 đồng |
| AC20 | Xem lại xác nhận đơn ban đầu sau khi đã hoàn | Tổng chốt v1 vẫn là 704.000; hoàn nằm ở phần biến động sau mua |
| AC21 | Phân bổ 10.000 đồng cho ba cơ sở 12.345, 23.456, 34.567 | Phân bổ lần lượt 1.755, 3.333, 4.912 theo quy tắc đã nêu và tổng chính xác 10.000 |
| AC22 | Có phiên bản mới đã bao gồm một điều chỉnh | Không cộng lại điều chỉnh đó khi trình bày tổng phiên bản mới; vẫn truy được phiên bản cũ |
| AC23 | Thiếu căn cứ phân bổ lịch sử | Hiển thị giới hạn bằng chứng hoặc chuyển xử lý sai lệch; không âm thầm dùng giá hay quy tắc hiện tại để bù |
| AC24 | Nhân viên chỉ có quyền xem giải thích giá | Có đủ cấu phần và căn cứ phù hợp quyền; không lộ số thẻ, thông tin xác thực hoặc dữ liệu cá nhân không cần thiết |

Bên cạnh kết quả giao diện, cần đối chiếu dữ liệu nguồn mà giao diện dùng. Một màn hình chỉ hiển thị đúng vì các số bị gõ cố định không chứng minh được khả năng giải thích những đơn thực tế khác.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả cụ thể | Hướng xác định yêu cầu đúng |
|---|---|---|
| Chỉ giữ `grand_total` | Biết số cuối nhưng không biết khoản nào tạo thành | Giữ cấu phần và đường đối chiếu về tổng |
| Lấy giá danh mục hiện tại | Đơn cũ đổi giá mỗi lần mở lại | Dùng đơn giá và tên biến thể tại lúc chốt |
| Chỉ giữ mã ưu đãi | Không biết phiên bản, trần, tập dòng hay thứ tự kết hợp | Giữ điều kiện bất biến hoặc tham chiếu phiên bản cùng kết quả |
| Lưu tổng giảm nhưng không có phân bổ | Không giải thích được trả một phần dòng hoặc đơn | Giữ phân bổ theo phạm vi quyền hoàn cần dùng |
| Dùng số lượng đang giữ chỗ thay số lượng tính giá | Hết hạn giữ chỗ làm tổng lịch sử biến mất | Tách số lượng giá đã chốt khỏi trạng thái tồn kho |
| Gộp số dư thanh toán vào giảm giá | Giảm tổng hai lần hoặc hoàn sai nguồn | Phân biệt cấu phần giá và phương thức đáp ứng thanh toán |
| Không chỉ rõ giá đã gồm thuế | Có nguy cơ cộng thuế hai lần | Lưu chế độ thuế, cơ sở và kết quả áp dụng |
| Không lưu chính sách làm tròn | Lệch tổng hoặc các lần trả một phần không cộng khớp | Lưu đơn vị, cấp làm tròn, cách chia phần dư và kết quả |
| Ghi đè tổng sau khi hoàn | Không giải thích được xác nhận ban đầu | Giữ tổng gốc và biến động sau mua riêng |
| Đếm thông báo thay vì giao dịch duy nhất | Thu hoặc hoàn bị nhân đôi trên báo cáo | Dùng định danh giao dịch, trạng thái và quan hệ lần thử |
| Cộng tổng từ nhiều tiền tệ | Tạo một tổng không có ý nghĩa | Tách tiền tệ, tỷ giá và phạm vi quy đổi |
| Tách kiện là tự tăng phí khách | Nhầm chi phí vận hành với nghĩa vụ thanh toán | Giữ phạm vi phí chốt và điều chỉnh được phép |
| Tạo khoản “khác” để cân tổng | Che sai lệch và khó giải quyết khiếu nại | Báo thiếu hoặc lệch bằng chứng, xử lý có nguồn và lý do |
| Giữ mọi dữ liệu cá nhân để “phòng khi cần” | Tăng rủi ro nhưng chưa chắc giúp giải thích giá | Giữ căn cứ tối thiểu cần dùng, phân quyền và chính sách lưu giữ phù hợp |

Không phải lưu càng nhiều trường càng tốt. Dữ liệu hữu ích là dữ liệu giữ được ý nghĩa khi danh mục, chương trình, trạng thái thanh toán và quy trình vận hành đã đổi.

## Bài thực hành

Các bài tập dưới đây độc lập. Không cộng dồn số tiền giữa các bài và không tự bổ sung ưu đãi, thuế hay phí chưa được đề cho.

### Bài tập 1 — Đủ số tổng nhưng đã đủ căn cứ chưa?

Một đơn cũ lưu được:

- L1: hai sản phẩm, đơn giá chốt 250.000 đồng, giảm trực tiếp tổng dòng 50.000 đồng.
- L2: một sản phẩm, đơn giá chốt 150.000 đồng, không giảm trực tiếp.
- Giảm cấp đơn 60.000 đồng; hai dòng đều đủ điều kiện.
- Phí giao hàng gốc 30.000 đồng, giảm phí giao hàng 10.000 đồng.
- Tổng phải trả đã chốt 560.000 đồng.
- Giá đã gồm phần thuế nếu có, không có thuế cộng ngoài và không có khoản khác.
- Chỉ còn mã ưu đãi, không còn phiên bản quy tắc hay phân bổ về dòng. Không có thông tin xác nhận cách chia 60.000 đồng.

Hãy trả lời:

1. Có giải thích được phép cộng ra 560.000 đồng không?
2. Có khẳng định được số tiền hoàn khi trả một sản phẩm L1 không?
3. Còn thiếu những dữ liệu nào và phải trình bày giới hạn bằng chứng ra sao?

<details>
<summary>Phần tự đối chiếu bài tập 1</summary>

Tổng hàng trước giảm là `2 × 250.000 + 150.000 = 650.000`. Sau giảm trực tiếp còn 600.000 đồng. Trừ giảm cấp đơn 60.000 còn 540.000 đồng. Phí giao hàng thuần là 20.000 đồng. Tổng phải trả bằng 560.000 đồng, khớp số đã chốt.

Tuy nhiên, chưa đủ căn cứ kết luận hoàn một sản phẩm L1 là bao nhiêu. Chỉ biết tổng giảm và tập dòng đủ điều kiện chưa chứng minh cách phân bổ. Còn thiếu cơ sở chia, thuật toán và kết quả phân bổ, cách chia về từng đơn vị, chính sách trả một phần, các khoản phí có thể hoàn và các lần hoàn trước nếu có.

Nếu giả định chia tỷ lệ sau giảm trực tiếp, L1 có cơ sở 450.000 và L2 là 150.000; khi đó L1 nhận 45.000, L2 nhận 15.000 đồng. Nhưng đây chỉ là một phép tính giả định, không được trình bày thành sự thật lịch sử vì đề không xác nhận chính sách đó.

Có thể nói đã đối chiếu được tổng chốt 560.000 đồng từ các cấu phần còn lưu; phần phân bổ ưu đãi và quyền hoàn theo từng đơn vị cần thêm bằng chứng hoặc chính sách xử lý đơn thiếu dữ liệu được phê duyệt. Không dùng ưu đãi hiện tại để tự lấp khoảng trống.

</details>

### Bài tập 2 — Chia giảm cấp đơn và trả một phần

Ba dòng đủ điều kiện có cơ sở sau giảm trực tiếp:

| Dòng | Số lượng | Tổng cơ sở của dòng |
|---|---:|---:|
| A | 1 | 12.345 |
| B | 1 | 23.456 |
| C | 1 | 34.567 |

Khoản giảm cấp đơn là 10.000 đồng, chia theo tỷ lệ cơ sở. Quy tắc làm tròn: lấy phần nguyên trước, phần còn lại giao lần lượt cho phần lẻ lớn nhất; nếu bằng nhau thì theo thứ tự A, B, C. Không có phí, thuế cộng ngoài hay khoản khác. Chính sách tình huống giữ nguyên phân bổ khi trả hàng; không có lần hoàn trước. Khách trả toàn bộ dòng A và yêu cầu trả được chấp nhận.

Hãy tính tổng phải trả ban đầu, số giảm từng dòng, giá trị hàng được hoàn cho A và tổng giá trị hàng giữ lại. Chỉ ra các dữ liệu phải giữ để giải thích lại kết quả sau khi giá sản phẩm đã đổi.

<details>
<summary>Phần tự đối chiếu bài tập 2</summary>

Tổng cơ sở là `12.345 + 23.456 + 34.567 = 70.368` đồng. Tổng phải trả là `70.368 − 10.000 = 60.368` đồng.

Phân bổ theo quy tắc đề bài: A nhận 1.755, B nhận 3.333, C nhận 4.912 đồng. Tổng phân bổ bằng 10.000 đồng.

Giá trị dòng A sau giảm là `12.345 − 1.755 = 10.590` đồng, cũng là giá trị hàng được hoàn theo giả định. Giá trị giữ lại là `60.368 − 10.590 = 49.778` đồng. Đối chiếu theo hai dòng còn lại: `(23.456 − 3.333) + (34.567 − 4.912) = 20.123 + 29.655 = 49.778` đồng.

Cần giữ bản chụp dòng và số lượng, cơ sở từng dòng, khoản giảm, điều kiện đủ quyền, phiên bản quy tắc phân bổ và làm tròn, kết quả phân bổ cuối, chính sách trả giữ nguyên phân bổ, yêu cầu trả cùng số tiền được chấp nhận. Khi có thanh toán hoặc hoàn thực tế, cần các giao dịch liên quan để không đồng nhất “được hoàn” với “đã nhận tiền”. Giá mới không được thay vào bất kỳ số nào của phép tính lịch sử này.

</details>

### Bài tập 3 — Tổng gốc, số đã thu và khoản hoàn đang chờ

Một hồ sơ riêng cần giải thích cả tổng gốc lẫn tiền hoàn có các dữ kiện đầy đủ sau:

- Tổng chốt v1 là 704.000 đồng.
- Số dư đã nạp đã được dùng 50.000 đồng; ngân hàng đã thu thành công 654.000 đồng.
- Trả một áo L1 được chấp nhận hoàn 252.000 đồng về ngân hàng.
- Một yêu cầu hoàn duy nhất có mã `REF-01` đang chờ xử lý. Hệ thống nhận hai thông báo trùng về việc tiếp nhận yêu cầu này, chưa có thông báo hoàn thành công.
- Giá hiện tại không còn giống giá chốt: áo 330.000 đồng, túi 180.000 đồng, chương trình giảm cũ đã hết hạn. Không có điều chỉnh nghĩa vụ thanh toán nào được chấp nhận sau v1.

Một nhân viên đề xuất: “Sửa tổng đơn thành 452.000 đồng, ghi đã hoàn 504.000 đồng vì có hai thông báo, rồi chạy lại giá để xác nhận”. Hãy chỉ ra các sai sót, mô tả phần giải thích đúng ở thời điểm này và nêu thay đổi sau khi `REF-01` hoàn thành công đúng một lần.

<details>
<summary>Phần tự đối chiếu bài tập 3</summary>

Có ba sai sót độc lập: ghi đè tổng chốt bằng giá trị sau hoàn; đếm thông báo tiếp nhận trùng như hai giao dịch hoàn thành công; và dùng giá hiện tại để xác minh giá đã chốt. Cả ba đều làm sai lịch sử hoặc trạng thái quyền lợi.

Ở thời điểm đang chờ:

- Tổng phải trả khi chốt v1 vẫn là 704.000 đồng.
- Đã thu hoặc đáp ứng thanh toán theo giả định là 704.000 đồng từ hai nguồn.
- Đã chấp nhận hoàn 252.000 đồng cho một áo; khoản này đang chờ xử lý.
- Đã hoàn thành công là 0 đồng; số thu ròng sau các hoàn thành công vẫn là 704.000 đồng.
- Có thể trình bày giá trị dự kiến sau hoàn là 452.000 đồng nhưng phải gắn rõ điều kiện “khi khoản hoàn hoàn tất”.

Khi `REF-01` hoàn thành công đúng một lần, số đã hoàn là 252.000 đồng. Thu ròng hai nguồn là 452.000 đồng; riêng ngân hàng thu ròng 402.000 đồng và số dư đã dùng còn 50.000 đồng. Tổng chốt v1 vẫn là 704.000 đồng. Hai thông báo tiếp nhận không tạo hai quyền hoàn, và thông báo thành công trùng về sau cũng không làm tăng số đã hoàn.

</details>

### Bài tập 4 — Bàn giao hai phiên bản mà không cộng trùng điều chỉnh

Đơn độc lập `BT-04`, tiền VND, giá đã gồm thuế nếu có, không có thuế cộng ngoài, chỉ một dòng hàng và không có ưu đãi:

- Bản `v1` được chấp nhận lúc 09:00: tiền hàng 480.000 đồng, phí giao hàng 20.000 đồng, tổng 500.000 đồng. Một giao dịch ngân hàng đã thu thành công 500.000 đồng.
- Lúc 09:30, khách đồng ý đổi dịch vụ giao; điều chỉnh duy nhất `ADJ-01` tăng phí 15.000 đồng.
- Bản `v2` được chấp nhận lúc 09:31: tiền hàng 480.000 đồng, phí giao hàng 35.000 đồng, tổng 515.000 đồng; `included_adjustment_ids` chứa `ADJ-01`.
- Một lần thu bổ sung 15.000 đồng có giao dịch `PAY-02` đã thành công; hệ thống nhận hai thông báo thành công cho cùng `PAY-02`.
- Lúc 10:00, dịch vụ giao hiện tại niêm yết 45.000 đồng. Không có thay đổi nào khác; chưa hủy, trả hoặc hoàn.

Hãy lập sản phẩm bàn giao gồm: bảng số tiền cho câu hỏi “xác nhận lúc 09:00 là bao nhiêu?” và “hiện còn phải trả bao nhiêu?”; các quan hệ dữ liệu tối thiểu giữa phiên bản, điều chỉnh và khoản thu; ít nhất ba tiêu chí Given–When–Then. Nêu xử lý ngoại lệ nếu chỉ còn mã `ADJ-01` nhưng mất bằng chứng khách đã chấp nhận thay đổi.

<details>
<summary>Đáp án gợi ý bài tập 4</summary>

| Câu hỏi | Phiên bản và phép đối chiếu | Kết quả |
|---|---|---:|
| Xác nhận lúc 09:00 | v1: 480.000 + 20.000 | 500.000 đồng |
| Nghĩa vụ hiện tại đã được chấp nhận | v2: 480.000 + 35.000; không cộng thêm `ADJ-01` lần nữa | 515.000 đồng |
| Tổng đã thu thành công | Giao dịch gốc 500.000 + một `PAY-02` 15.000 | 515.000 đồng |
| Số còn phải trả | Nghĩa vụ hiện tại 515.000 − đã thu 515.000 | 0 đồng |

Giữ `order_id`, định danh v1/v2, mốc hiệu lực, quan hệ v2 thay v1, cấu phần từng bản, `ADJ-01` nối v1 sang v2 với căn cứ chấp nhận; danh sách điều chỉnh đã phản ánh trong v2; định danh duy nhất, số tiền, tiền tệ và trạng thái của từng giao dịch. Các thông báo nhận về phải tham chiếu `PAY-02`, không biến thành hai khoản thu. Giá dịch vụ mới 45.000 không có vai trò trong phép giải thích này.

- **Given** xác nhận được phát hành lúc 09:00 theo v1, **When** mở lại sau khi có v2, **Then** vẫn giải thích 500.000 đồng từ 480.000 + 20.000, vì câu hỏi gắn với phiên bản cũ.
- **Given** v2 đã gồm `ADJ-01`, **When** tính nghĩa vụ hiện tại, **Then** kết quả là 515.000, không phải 530.000 đồng, vì điều chỉnh không được cộng hai lần.
- **Given** `PAY-02` thành công 15.000 đồng, **When** nhận lại thông báo thành công cùng giao dịch, **Then** tổng thu vẫn 515.000 và còn phải trả 0, vì số thông báo không phải số khoản thu.

Nếu mất căn cứ chấp nhận `ADJ-01`, đánh dấu phần tăng phí và v2 cần đối soát; không coi một mã nội bộ là bằng chứng khách đã đồng ý, cũng không âm thầm dùng phí 45.000 đồng để thay thế. Giữ nguyên các bản ghi và giao dịch thực tế đã biết, chuyển xác minh nguồn hợp lệ, phân biệt “đã thu 515.000” với “đã chứng minh đủ nghĩa vụ 515.000”. Không tự động thu thêm hoặc hoàn trước khi có quyết định xử lý được phép.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lưu cả tổng phải trả và mã chương trình vẫn có thể chưa đủ để giải thích một lần trả một phần?
2. Phép cộng lại cấu phần đã lưu khác việc chạy lại máy tính giá hiện tại ở điểm nào?
3. Tại sao dùng số dư đã nạp để trả tiền không mặc nhiên làm giảm giá trị đơn?
4. Nếu kho chia đơn thành hai kiện sau khi chốt, có được tự tăng phí khách phải trả không? Cần bằng chứng gì để thay đổi khoản phí?
5. Một khoản hoàn được chấp nhận và một khoản hoàn thành công có cùng ý nghĩa đối với thu ròng thực tế không?
6. Khi một điều chỉnh xuất hiện cả trong sổ điều chỉnh lẫn tổng của phiên bản mới, cần quan hệ dữ liệu nào để tránh cộng trùng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Chưa đủ nếu thiếu phiên bản điều kiện, tập dòng đủ quyền, cơ sở và kết quả phân bổ, cách chia về phần trả cùng chính sách trả đã chốt. Mã chương trình chỉ nhận diện tên, không chứng minh phần quyền lợi của một đơn vị hàng.
2. Cộng lại dùng các giá trị và căn cứ lịch sử để kiểm chứng tổng trong cùng phạm vi. Chạy máy tính giá hiện tại có thể xét lại giá, nhóm khách và chính sách đã thay đổi, nên tạo báo giá mới chứ không giải thích cam kết cũ.
3. Số dư đã nạp trong giả định là nguồn đáp ứng nghĩa vụ thanh toán, không phải cấu phần giảm giá bán. Trừ nó khỏi giá rồi lại dùng nó thanh toán sẽ làm giảm hai lần; loại điểm hay phiếu khác phải được phân loại theo bản chất thực tế.
4. Không tự tăng. Chi phí vận hành của hai kiện không đồng nhất phí đã cam kết với khách; thay đổi nghĩa vụ cần căn cứ chính sách, sự chấp nhận khi cần, số tiền và bản ghi phiên bản hoặc điều chỉnh có hiệu lực.
5. Không. Khoản được chấp nhận thể hiện quyền hoàn đã xác lập; khoản thành công mới tham gia số đã hoàn thực tế theo quy ước trạng thái. Gộp hai trạng thái có thể báo khách đã nhận tiền trong khi giao dịch vẫn chờ hoặc thất bại.
6. Phải giữ quan hệ điều chỉnh nào đã được phản ánh vào phiên bản nào, cùng phiên bản nguồn/đích và thời điểm hiệu lực. Khi lấy tổng phiên bản mới, không cộng lại điều chỉnh đã bao gồm; quan hệ này cũng cho phép giải thích bản cũ mà không ghi đè.

</details>

## Checklist nghiệm thu

- [ ] Xác định được câu hỏi đang hỏi tổng của phiên bản nào và mốc nào, không mặc định luôn lấy bản mới nhất.
- [ ] Đọc được trạng thái chấp nhận, thời điểm, tiền tệ và đơn vị lưu tiền của bản chụp giá được chọn.
- [ ] Dựng lại đúng tổng tiền hàng từ số lượng và đơn giá đã chốt, kể cả khi danh mục đổi tên hoặc giá.
- [ ] Đối chiếu từng khoản giảm và tổng phân bổ về các dòng hoặc phần có thể trả, không còn khoản giảm vô chủ.
- [ ] Truy được phiên bản hoặc nội dung bất biến của điều kiện đủ quyền, thứ tự tính và chính sách làm tròn.
- [ ] Chứng minh không cộng thuế đã nằm trong giá hoặc trừ giảm vận chuyển hai lần.
- [ ] Tách được tổng phải trả khỏi nguồn thanh toán, giữ hạn mức, số đã thu, hoàn chờ và hoàn thành công.
- [ ] Liên kết được mỗi khoản hoàn với khoản thu, phiên bản giá, dòng và số lượng liên quan khi áp dụng.
- [ ] Kiểm tra lại cùng yêu cầu đặt hàng hoặc cùng thông báo giao dịch không tạo thêm đơn, khoản thu hay khoản hoàn nghiệp vụ.
- [ ] Phiên bản mới chỉ rõ các điều chỉnh đã bao gồm; xem tổng mới không cộng lại cùng điều chỉnh.
- [ ] Có kết quả xử lý rõ cho thiếu phân bổ hoặc sai lệch bằng chứng, không đoán giá hiện tại hay tạo khoản “khác” để ép cân.
- [ ] Bản giải thích chỉ hiện dữ liệu cần thiết theo quyền, không chứa số thẻ, thông tin đăng nhập hoặc dữ liệu cá nhân thừa.

## Ghi nhớ

Khả năng giải thích lại đơn cũ đạt mục tiêu khi người đọc đi được từ **đúng phiên bản giá đã chốt**, qua **từng cấu phần và phân bổ có căn cứ**, tới **đúng tổng tiền ở mốc được hỏi**, rồi tách rõ các biến động thanh toán và quyền lợi sau mua. Nếu phải dựa vào giá hôm nay hoặc một phép phân bổ đoán lại để trả lời, dữ liệu lịch sử vẫn chưa đủ.

## Tài liệu tham khảo

1. [commercetools — Orders API](https://docs.commercetools.com/api/projects/orders): Tra cứu cấu trúc đơn, dòng hàng, các thành phần tổng giá và vận chuyển để đối chiếu với danh mục dữ liệu cần lưu. Đây là một mô hình tham khảo, không phải công thức bắt buộc cho mọi doanh nghiệp.
2. [Shopify — Order, GraphQL Admin API](https://shopify.dev/docs/api/admin-graphql/latest/objects/Order): Tra cứu sự phân biệt giữa tổng đơn ban đầu và tổng hiện tại sau các thay đổi; đọc ý nghĩa từng trường trước khi ánh xạ vào báo cáo giải thích lịch sử.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn toàn phần/một phần và trạng thái khoản hoàn để tách nghĩa vụ hoàn khỏi kết quả giao dịch; không dùng tài liệu này thay chính sách trả hàng và phân bổ ưu đãi của người bán.
