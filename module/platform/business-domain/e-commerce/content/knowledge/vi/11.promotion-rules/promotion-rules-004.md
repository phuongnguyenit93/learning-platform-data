# Phân tích mua đủ số lượng, mua đủ giá trị và mua theo tổ hợp

> **Trọng tâm:** Phân tích điều kiện mua đủ lượng, đủ giá trị và đủ tổ hợp trên đúng dòng, phần lượng và ngữ cảnh mua. **Nguyên tắc cốt lõi:** Tách bằng chứng đạt điều kiện khỏi khả năng giữ quyền, không đếm trùng vai trò và bảo toàn thực trả lịch sử khi xử lý một phần đơn.

## Mục tiêu học tập

- Phân biệt phép đếm đơn vị, số mã, số bộ trọn vẹn và lượng không được dùng lại trong một tổ hợp.
- Thiết kế tập đóng góp, tập hưởng và cơ sở tiền có thời điểm rõ cho điều kiện lượng, giá trị và tổ hợp.
- Tính số lần hưởng, khoản giảm và lượng quà của kế hoạch kết hợp, kèm phân bổ xuống dòng và phần lượng.
- Viết tiêu chí kiểm chứng cho vai trò giao nhau, dấu bằng của ngưỡng, tranh quà cuối và yêu cầu gửi lại.
- Đối chiếu giỏ đổi trước chấp nhận với khoản hoàn từng phần của giao dịch lịch sử, không tự truy thu ưu đãi hoặc quà.

## 1. Một câu quảng bá chưa phải một quyết định khuyến mãi

“Mua ba được giảm”, “đơn từ 1,2 triệu” và “mua áo kèm quần được tặng quà” đều là cách diễn đạt dễ hiểu trên trang bán hàng. Tuy nhiên, từng câu còn để ngỏ những điều quyết định tiền và quyền lợi của khách: ba sản phẩm nào, số lượng nào được cộng, giá trị được đo trước hay sau giảm, một chiếc có thể tham gia mấy tổ hợp, quà có đủ tồn và quyền đã được xác nhận được giữ thế nào khi khách trả một phần đơn.

Bài này đi từ ba loại điều kiện đến một hợp đồng tính trên **dòng giỏ và phần số lượng cụ thể**. Đầu ra không phải một màn hình cấu hình hoặc một danh sách tiêu chí chung. Đầu ra là bộ quy tắc mà nhóm triển khai và kiểm thử có thể dùng để trả lời thống nhất:

- Giỏ này có đạt điều kiện không, và dữ kiện nào chứng minh kết luận đó?
- Phần hàng nào đóng góp vào điều kiện, phần nào nhận lợi ích?
- Có bao nhiêu lần hưởng, giá trị hưởng bao nhiêu, bị giới hạn bởi điều gì?
- Nếu nhiều chương trình cùng phù hợp thì kế hoạch nào được chọn?
- Khi nào quyền chỉ là dự kiến, khi nào đã được giữ và khi nào trở thành căn cứ của đơn?
- Khi đổi giỏ, hủy hoặc trả một phần, phải tính mới hay sử dụng phân bổ đã chấp nhận?

Các tên cửa hàng, giá, chương trình và chính sách sau mua trong bài đều là **giả định học tập**. Không suy từ ví dụ thành mặc định của một nền tảng hoặc quy định pháp lý. Bài không tính thuế, phí giao hay ngoại tệ trong ca chính để tập trung vào quyền áp dụng khuyến mãi; nếu thực tế có những thành phần đó, hợp đồng phải bổ sung cơ sở tính tương ứng.

## 2. Tách điều kiện, phần hưởng và giới hạn

### 2.1. Ba tập không nhất thiết giống nhau

Một chương trình cần chỉ rõ ít nhất ba tập:

| Tập | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Tập đóng góp điều kiện | Những dòng và lượng nào được dùng để chứng minh đạt? | Áo và quần của nhà bán S1 |
| Tập hưởng lợi | Giảm hoặc quà được gắn cho phần nào? | Chỉ dòng áo, hoặc một dòng quà riêng |
| Tập phân bổ tiền | Khi lợi ích là tiền, khoản giảm được ghi xuống đâu? | Những lượng áo thực sự được giảm; không phân bổ sang quà 0đ |

“Giỏ từ 1.200.000đ giảm 10% cho áo” có thể cho phép tiền quần góp vào ngưỡng nhưng chỉ giảm tiền áo. Nó khác với “áo từ 1.200.000đ giảm 10%” và khác với “đơn từ 1.200.000đ giảm 10% tiền hàng đủ điều kiện”. Nếu không tách các tập, đội tính tiền có thể giảm cho một dòng chỉ được phép đóng góp ngưỡng hoặc cộng tiền của dòng không liên quan để mở quyền giảm.

Một dòng bị hủy khỏi giỏ trước chấp nhận không tiếp tục đóng góp. Một dòng quà tặng được thêm vào vì khách đã đạt điều kiện không nên tự trở thành đầu vào mở thêm quyền, trừ khi chương trình thật sự định nghĩa chuỗi kích hoạt đó và kiểm soát được vòng lặp.

### 2.2. Bốn lớp kết luận cần giữ riêng

| Lớp | Câu hỏi | Kết luận mẫu |
|---|---|---|
| Quyền tham gia | Đúng kênh, khách, nhà bán và thời gian chưa? | Khách đủ quyền của chương trình |
| Điều kiện giỏ | Lượng, tiền hoặc tổ hợp đã đạt chưa? | Đạt một tổ hợp áo–quần |
| Khả năng cấp quyền | Còn suất, ngân sách hoặc quà không? | Hết quà, chưa thể giữ lợi ích |
| Lợi ích giao dịch | Kế hoạch nào đã được khách xác nhận và hệ thống nhận? | Một quà G và 216.000đ tổng giảm được ghi trên đơn |

Một giỏ có thể đạt điều kiện nhưng chương trình hết suất. Một khách có thể nhìn thấy chương trình nhưng chưa xác minh được quyền nhóm. Một bản tính có thể dự kiến quà nhưng chưa giữ được quà. Không dùng cùng một trạng thái “áp dụng thành công” cho cả bốn lớp.

### 2.3. Đơn vị quyết định phải đủ ngữ cảnh

Tối thiểu cần nhận diện được sản phẩm, biến thể, chào bán/nhà bán, đơn vị bán và lượng. Cùng mã áo nhưng khác nhà bán có thể không cộng chung. Một lốc sáu hộp không đương nhiên bằng sáu đơn vị để xét chương trình “mua ba”; cần xác định chương trình đếm lốc hay hộp.

Khi một điều kiện yêu cầu áo đen cỡ M, bằng chứng phải nằm trên đúng biến thể có cả màu đen và cỡ M. Không lấy màu của một biến thể ghép với cỡ của biến thể khác rồi coi sản phẩm cha là đạt. Tập đủ điều kiện phải dùng cùng phiên bản giỏ và cùng ngữ cảnh người mua, nơi nhận, kênh và thời điểm đánh giá.

## 3. Điều kiện mua đủ số lượng

### 3.1. Chốt phép đếm trước khi chốt con số

Cụm “mua ba sản phẩm” có thể có những nghĩa không tương đương:

| Cách đếm | Giỏ hai áo A và một áo B | Dữ liệu phải có |
|---|---|---|
| Ba đơn vị bất kỳ thuộc tập áo | Đạt nếu A và B đều đủ điều kiện | Lượng chuẩn hóa của từng biến thể |
| Ba đơn vị cùng một biến thể | Không đạt | Khóa biến thể và tổng lượng theo khóa |
| Ba mã hàng khác nhau | Không đạt vì chỉ có hai mã | Định nghĩa mã được phân biệt |
| Ba sản phẩm cha khác nhau | Phụ thuộc A và B thuộc mấy sản phẩm cha | Khóa sản phẩm cha, không thay bằng mã biến thể |
| Ba gói bán | Phụ thuộc khách mua bao nhiêu gói | Đơn vị gói và quy tắc quy đổi nếu có |

Phép đếm phải chống việc tách dòng làm thay đổi quyền. Nếu cùng một chào bán được tách thành hai dòng có lượng một và hai nhưng chương trình xét tổng lượng cùng biến thể, kết quả phải giống một dòng lượng ba. Ngược lại, không gộp hai dòng chỉ vì tên hiển thị giống nhau khi nhà bán, đơn vị hoặc quyền áp dụng khác nhau.

### 3.2. Phân biệt ngưỡng với số bộ trọn vẹn

Giả sử chương trình SL3 quy định: mỗi **ba chiếc áo A mua có trả tiền**, khách được giảm tổng 90.000đ cho đúng ba chiếc đó, tối đa hai bộ trên một đơn. Mọi chiếc có giá trước chương trình là 300.000đ. Không có ưu đãi khác trong bảng này.

| Lượng A | Số bộ đủ về lượng | Số bộ được hưởng sau trần hai bộ | Tổng giảm | Lượng không thuộc bộ hưởng |
|---:|---:|---:|---:|---:|
| 2 | 0 | 0 | 0đ | 2 |
| 3 | 1 | 1 | 90.000đ | 0 |
| 4 | 1 | 1 | 90.000đ | 1 |
| 5 | 1 | 1 | 90.000đ | 2 |
| 6 | 2 | 2 | 180.000đ | 0 |
| 7 | 2 | 2 | 180.000đ | 1 |
| 9 | 3 | 2 | 180.000đ | 3 |

Số bộ về lượng là phần nguyên của lượng hợp lệ chia ba. Trần sau đó giới hạn số bộ được hưởng. Chương trình này **không phải** “từ ba áo giảm 10% cho tất cả áo”: với năm áo, hai cách cho mức giảm lần lượt 90.000đ và 150.000đ.

Nếu các chiếc cùng vai trò có giá khác nhau, cần chỉ rõ chọn chiếc nào vào bộ, cách phân bổ giảm và cách xử lý đồng hạng. “Hệ thống tự chọn” không đủ để kiểm chứng. Có thể chọn một chính sách tối ưu quyền lợi hoặc thứ tự cố định, nhưng phải xác định mục tiêu và bảo đảm một lượng không bị dùng trùng trong cùng kế hoạch.

### 3.3. Lượng đóng góp và lượng được tặng

Với “mua hai tặng một”, phải làm rõ khách mua hai chiếc trả tiền rồi nhận thêm một chiếc, hay khách chọn tổng ba chiếc và một chiếc được giảm về không. Hai cách đều có thể thiết kế, nhưng số lượng giữ tồn và cách hiển thị khác nhau.

Trong cách thứ nhất, hai chiếc mua là đầu vào, một chiếc tặng là đầu ra. Không lấy chiếc tặng vừa sinh ra cộng vào đầu vào để tạo tiếp một bộ khác. Nếu khách mua bốn chiếc trả tiền và chương trình cho lặp không có trần, đầu ra là hai chiếc tặng; tồn phải đáp ứng sáu chiếc, không chỉ bốn.

Cũng phải chốt quà có cùng SKU hay khác SKU, có cho đổi màu/cỡ không, không còn quà thì chờ, bỏ quà theo lựa chọn hay không nhận giao dịch. Không âm thầm thay quà bằng tiền hoặc thu tiền theo giá tham chiếu của quà.

### 3.4. Lượng hợp lệ không chỉ là lượng nhìn thấy

Trước khi xét ngưỡng, xác thực lượng là giá trị được mô hình bán cho phép: đúng kiểu, dương, đúng bước mua và trong giới hạn. Dòng chưa chọn biến thể, chưa xác định nhà bán hoặc không được phép mua không được mặc nhiên đóng góp như một dòng hợp lệ.

Giỏ hiện tại chỉ mô tả nhu cầu. Khi chấp nhận giao dịch còn phải kiểm soát tồn và quyền giữ. Hai khách cùng có giỏ đủ ba áo không có nghĩa cả hai đều có thể nhận bộ giảm nếu chỉ còn ba áo hoặc một suất SL3.

## 4. Điều kiện mua đủ giá trị

### 4.1. Gắn tên cho cơ sở tiền

Một điều kiện giá trị cần công bố **phạm vi dòng, thành phần tiền và thời điểm tính**. Các cơ sở thường gặp gồm tiền hàng trước giảm, sau giảm trực tiếp, sau một nhóm ưu đãi được phép áp trước, hoặc tổng có/không gồm thuế theo một quy ước đã chốt.

| Phát biểu mơ hồ | Điều phải bổ sung |
|---|---|
| Đơn từ 1.200.000đ | Đơn của nhà bán nào, những loại hàng nào được góp? |
| Sau giảm giá | Sau những chương trình nào; có loại trừ chính chương trình đang xét không? |
| Tổng thanh toán | Có gồm phí giao, thuế, phụ phí không; đây có thật là cơ sở mong muốn? |
| Khách trả đủ một triệu | Là nghĩa vụ tiền hay khoản thu qua một phương thức cụ thể? |
| Mua hàng trị giá một triệu | Là giá tham chiếu hay giá thực dùng của lựa chọn bán? |

Không lấy số tiền còn thu bằng thẻ làm cơ sở nếu số dư/thẻ quà tặng chỉ là nguồn thanh toán. Một nghĩa vụ 1.260.000đ được trả bằng 300.000đ số dư và 960.000đ thẻ vẫn là 1.260.000đ tiền hàng theo cơ sở đã chọn, không phải tự mất ngưỡng vì thẻ thu ít hơn.

### 4.2. Ví dụ hai cơ sở cho hai kết quả

Giỏ có 900.000đ áo và 450.000đ quần. SL3 giảm 90.000đ cho áo. Nếu ngưỡng 1.300.000đ được xét **trước** SL3, cơ sở là 1.350.000đ và đạt. Nếu xét **sau** SL3, cơ sở là 1.260.000đ và không đạt.

Không có kết quả nào “tự nhiên đúng hơn” chỉ dựa trên phép cộng. Cần lựa chọn hợp đồng của chương trình rồi dùng thống nhất ở trang chi tiết, giỏ, điểm nhận đơn và bằng chứng kiểm thử. Trong ca chính ở mục 8, chương trình GT1200 được định nghĩa rõ là xét sau SL3, với ngưỡng 1.200.000đ.

### 4.3. Tránh điều kiện tự phụ thuộc

Một chương trình “giảm 10% nếu tiền sau chính khoản giảm đó vẫn từ 1.200.000đ” không thể được triển khai như quy tắc ngưỡng trước giảm thông thường. Nó tạo quan hệ phụ thuộc khác và có thể khiến người dùng liên tục thấy đạt rồi mất quyền khi bản tính thay đổi.

Cách xử lý không phải tùy đội phát triển tự bỏ qua một vế. Người phân tích phải xác nhận chương trình muốn xét cơ sở nào. Nếu mục tiêu là ngưỡng sau các giảm dòng nhưng trước giảm cấp giỏ, ghi đúng như vậy. Nếu thật sự cần một cơ chế khác, phải có định nghĩa toán học và ca biên riêng, không lẫn với điều kiện phổ thông.

### 4.4. Dấu bằng, tiền tệ và dữ kiện chưa biết

“Từ 1.200.000đ” trong ví dụ dùng phép so sánh lớn hơn hoặc bằng. “Trên 1.200.000đ” dùng lớn hơn. Kiểm riêng các giá trị sát dưới, đúng bằng và sát trên theo đơn vị tiền được tính.

Nếu cần quy đổi tiền, hợp đồng phải chỉ rõ đồng xét ngưỡng, nguồn tỷ giá và điểm chốt; không cộng trực tiếp các đồng tiền khác nhau. Nếu một thành phần bắt buộc chưa biết, kết luận phải là chưa đủ dữ kiện, không gán bằng không để làm ngưỡng đạt hoặc không đạt giả. Với ngưỡng chỉ xét tiền hàng đã xác định, thiếu phí giao không nhất thiết cản việc dự kiến ngưỡng đó, nhưng vẫn có thể cản chốt tổng phải trả của toàn giỏ.

## 5. Điều kiện mua theo tổ hợp

### 5.1. Diễn đạt thành các vai trò có số lượng

Một tổ hợp có thể là “một áo thuộc nhóm A và một quần thuộc nhóm B”, “hai sản phẩm trong ba nhóm lựa chọn”, hoặc “một máy và một phụ kiện tương thích”. Không thay tất cả bằng tổng số đơn vị.

| Thành phần hợp đồng | Ví dụ TH |
|---|---|
| Vai trò 1 | Một chiếc áo A mua có trả tiền |
| Vai trò 2 | Một chiếc quần B mua có trả tiền |
| Điều kiện chung | Cùng nhà bán S1, cùng lần chấp nhận đơn |
| Tính tương thích | Không có ràng buộc cỡ chéo trong ví dụ; thực tế có thì phải mô tả |
| Lợi ích | Một quà G có thực trả 0đ |
| Số lần | Tối đa một tổ hợp được hưởng trên đơn |
| Chia sẻ lượng | Một chiếc không lấp hai vai trò trong cùng tổ hợp |
| Kết hợp chương trình khác | Cho phép cùng lượng đóng góp SL3 và GT1200 theo mục 8 |

Với ba A và một B, số tổ hợp về lượng của mẫu một A + một B là một. Với ba A và ba B là ba trước khi áp trần một. Nếu phải dùng cùng nhà bán, ba A của S1 và một B của S2 không tạo tổ hợp của S1.

### 5.2. AND giữa vai trò, OR trong một vai trò

Điều kiện “một áo đỏ **hoặc** xanh, **và** một quần đen” chứa hai phép khác nhau. Khách chỉ cần một lựa chọn hợp lệ trong vai trò áo, nhưng vẫn cần vai trò quần. Một giỏ có hai áo nhưng không có quần không đạt dù tổng lượng bằng hai.

Nếu vai trò áo yêu cầu màu đỏ và cỡ M, hai thuộc tính phải cùng đúng trên biến thể được chọn. Nếu vai trò phụ kiện yêu cầu tương thích với máy trong giỏ, không chỉ xét nhãn ngành hàng. Cần lưu liên kết cặp tương thích đã dùng để giải thích vì sao tổ hợp được chấp nhận.

### 5.3. Khi tập vai trò giao nhau

Giả sử tổ hợp cần:

- Vai trò R1: một món bất kỳ trong tập {áo A, quần B}.
- Vai trò R2: một quần B.

Giỏ có một A và một B thì có một tổ hợp hợp lệ: A cho R1, B cho R2. Nếu cách chọn tham lam lấy B vào R1 trước, sau đó kết luận thiếu B cho R2, hệ thống từ chối sai một giỏ có phương án hợp lệ.

Ngược lại, giỏ chỉ có một B không đạt dù B thuộc cả hai tập. Cùng một đơn vị vật lý không thể vừa là món thứ nhất vừa là món thứ hai khi chính sách yêu cầu hai món riêng. Ghi rõ lượng sử dụng theo vai trò và phần lượng còn lại sau mỗi tổ hợp; không chỉ lưu hai cờ “có R1” và “có R2”.

Với tổ hợp phức tạp, trước hết cần một định nghĩa kết quả có thể kiểm thử: có cho tìm phương án tốt nhất không, “tốt nhất” theo số bộ hay số tiền khách được giảm, các bộ cạnh tranh được phân xử thế nào và đồng hạng chọn ra sao. Không cần biến bài đặc tả nghiệp vụ thành mã thuật toán, nhưng phải có những giỏ đối chứng chứng minh không đếm trùng hoặc bỏ sót phương án.

### 5.4. Tổ hợp không đồng nghĩa tự thay hàng

Nếu quần B không còn nhưng quần C tương tự còn, hệ thống có thể đề xuất C theo một chính sách thay thế. Nó không được âm thầm coi C là B trong dòng đơn, lấy giá của B cho C, hoặc chuyển nhà bán để giữ hình thức “đủ bộ”. Khách cần biết món nào và tổng nào đang được xác nhận.

Nếu tổ hợp được đóng gói thành một sản phẩm bundle riêng, cần chốt quyền mua, giữ tồn và phân bổ tiền ở cấp bundle hay thành phần. Không suy mặc định rằng một SKU bundle đếm bằng số thành phần để tham gia thêm chương trình mua đủ lượng.

## 6. Xác định lợi ích và phối hợp ba loại điều kiện

### 6.1. Điều kiện đạt không tự quyết định khoản giảm

Một chương trình có thể dùng số lượng để mở quyền nhưng giảm theo phần trăm giá trị; dùng giá trị để mở quyền quà; hoặc dùng tổ hợp để áp giá bộ. Hồ sơ cần tách:

1. Phép xác định đạt và bằng chứng của tập đóng góp.
2. Số lần hưởng sau giới hạn theo khách/đơn/chương trình.
3. Loại lợi ích: giảm cố định, phần trăm, giá bộ hoặc quà.
4. Tập hưởng và cách phân bổ xuống dòng/lượng.
5. Trần từng dòng, trần tổng và phần ưu đãi không dùng.

Khoản giảm không được làm tiền của một lượng âm nếu mô hình chỉ cho giảm tối đa giá trị hàng. Phần mã không dùng không tự biến thành số dư hoặc khoản hoàn. Quà có giá tham chiếu 80.000đ và thực trả 0đ không tạo quyền hoàn 80.000đ.

### 6.2. Cho phép chia sẻ điều kiện khác với giảm hai lần

Cùng ba áo A có thể vừa chứng minh đủ một bộ SL3, vừa góp tiền vào ngưỡng GT1200, vừa cung cấp một áo cho tổ hợp TH nếu điều khoản cho phép. Đây là **chia sẻ bằng chứng giữa các chương trình**. Nó khác với dùng một chiếc hai lần trong cùng bộ hoặc trừ cùng một khoản giảm hai lần.

Cần lập ma trận kết hợp cho các chương trình có thể cùng xuất hiện:

| Cặp hoặc quan hệ | Chính sách phải chốt |
|---|---|
| SL3 và GT1200 | Có cho dùng cùng không; ngưỡng GT xét trước hay sau SL3? |
| SL3 và TH | Áo đã hưởng SL3 còn được đóng góp tổ hợp không? |
| Hai mã cùng giảm áo | Được cộng, loại trừ hay chọn một kế hoạch? |
| Quà G và một chương trình mua đủ lượng khác | Quà có đóng góp không; mặc định ví dụ là không |
| Chương trình người mua và hợp đồng nhà bán | Có cùng phạm vi/nguồn tài trợ để cộng không? |

Nếu chính sách chọn kế hoạch có lợi nhất cho khách, phải so tổng phải trả và quyền lợi liên quan theo mục tiêu đã công bố. Không so riêng phần trăm giảm hoặc số dòng báo “áp mã”. Nếu hệ thống không được tự chọn thay lựa chọn của khách, cần trình bày phương án và yêu cầu xác nhận phù hợp.

### 6.3. Phân bổ phải phục vụ trả một phần

Sau khi chọn kế hoạch, lưu giảm của từng chương trình theo dòng và lượng. Với giảm cấp giỏ, chỉ phân bổ vào tập hưởng đã xác định và có quy tắc phần dư ổn định. Tổng phân bổ phải bằng khoản giảm nguồn; đổi thứ tự dòng không được tự thay tiền của cùng lượng đã được chấp nhận.

Căn cứ hoàn sau mua phải truy được từ dòng và phần lượng gốc, không từ giá niêm yết hoặc tổng giỏ còn lại hôm nay. Nếu chính sách có điều chỉnh quyền lợi vì không trả quà hoặc phá vỡ bộ, cần được xác định và truyền đạt riêng; không tự suy một khoản truy thu bằng giá tham chiếu. Ca chính ở mục 8 dùng chính sách bảo lưu ưu đãi của phần giữ và không truy thu quà để làm rõ ranh giới tính mới với xử lý lịch sử.

## 7. Hồ sơ quyết định và vòng đời quyền

### 7.1. Thông tin tối thiểu để tái hiện một lần đánh giá

| Nhóm dữ liệu | Nội dung cần giữ |
|---|---|
| Nhận diện bản tính | Mã giỏ, phiên bản giỏ, ngữ cảnh khách/kênh, thời điểm hoặc thứ tự quyết định |
| Nhận diện dòng | Biến thể, chào bán, nhà bán, đơn vị, lượng chuẩn hóa và giá nguồn |
| Quy tắc | Mã chương trình, phiên bản điều kiện, khoảng hiệu lực, tập đóng góp và tập hưởng |
| Bằng chứng lượng/tổ hợp | Lượng từng dòng, số bộ, ánh xạ lượng vào vai trò, trần đã áp |
| Bằng chứng giá trị | Từng thành phần góp tiền, cơ sở trước/sau chương trình nào, tổng xét và phép so sánh |
| Kết quả lợi ích | Số lần hưởng, tiền giảm, lượng quà, phân bổ theo dòng/lượng và phần dư |
| Khả năng cấp quyền | Tồn, suất, ngân sách cần giữ; hạn giữ và trạng thái thực tế |
| Chấp nhận và sau mua | Tổng xác nhận, liên kết đơn, lượng hủy/trả, nghĩa vụ hoàn, tham chiếu và kết quả tiền |

Không cần lưu dư dữ liệu cá nhân chỉ để giải thích ngưỡng. Cần lưu đủ căn cứ có thể đối chiếu, đồng thời tách thông tin hiển thị cho khách khỏi thông tin kiểm soát nội bộ.

### 7.2. Từ dự kiến đến cam kết

```mermaid
flowchart TD
    A["Nhận đúng phiên bản giỏ và ngữ cảnh"] --> B{"Đủ dữ kiện và quyền tham gia?"}
    B -- "Chưa đủ" --> C["Nêu dữ kiện cần bổ sung, chưa cam kết"]
    B -- "Đủ" --> D["Lập tập đóng góp lượng, giá trị và tổ hợp"]
    D --> E["Chọn kế hoạch kết hợp, lợi ích và phân bổ"]
    E --> F["Trình bày dòng mua, quà và tổng để xác nhận"]
    F --> G{"Yêu cầu nhận đơn có trùng ý định cũ?"}
    G -- "Có, cùng nội dung" --> H["Trả kết quả đã có, không giữ hoặc thu thêm"]
    G -- "Không" --> I{"Điều kiện hiện hành, tồn và quyền còn hợp lệ?"}
    I -- "Không" --> J["Không nhận kế hoạch cũ; giải thích phương án mới"]
    I -- "Có" --> K["Nhận giao dịch và giữ đúng lượng, suất, quà"]
    K --> L["Theo dõi tiền và thực hiện từng dòng"]
    L --> M["Hủy hoặc trả: xử lý theo căn cứ lịch sử"]
```

Sơ đồ dùng mô hình chấp nhận đơn có giữ tạm trong ví dụ, không khẳng định mọi nền tảng phải giữ ngay ở cùng một bước. Nếu cửa hàng giữ suất trước đơn, phải bổ sung mã giữ, hạn và quy tắc tiêu thụ quyền giữ tại điểm nhận đơn. Dù chọn mô hình nào, không được thông báo quyền chắc chắn khi mới có phép tính dự kiến.

### 7.3. Khi đầu vào thay đổi

Tăng/giảm lượng, đổi biến thể, đổi nhà bán, bỏ dòng, đổi kênh hoặc quyền nhóm có thể làm đổi cả ba loại điều kiện. Cần đánh giá lại đúng phần phụ thuộc và cho ra một bản tính nhất quán. Không lấy ngưỡng của phiên bản giỏ cũ ghép với số quà của phiên bản mới.

Nếu hai phản hồi tính giỏ về ngược thứ tự, giao diện phải giữ kết quả của ngữ cảnh hiện hành. Một phản hồi cũ “được quà” không được ghi đè kết quả mới sau khi khách đã bỏ quần B. Khi số tiền không đổi nhưng quà hoặc thành phần được hưởng đổi, vẫn phải trình bày thay đổi quyền lợi, không chỉ so tổng cuối.

## 8. Sản phẩm mẫu: ba điều kiện, một kế hoạch từ giỏ tới hoàn

### 8.1. Dữ kiện và chính sách giả định

Cửa hàng S1 bán bốn biến thể sau. Đơn vị bán của tất cả là một chiếc; giá bằng VND, không có thuế/phí tách riêng hoặc nguồn thanh toán khác trong ca này.

| Mã | Mặt hàng | Giá trước ba chương trình | Lượng khách mua |
|---|---|---:|---:|
| A-X-M | Áo A xanh cỡ M | 300.000đ | 3 |
| B-D-M | Quần B đen cỡ M | 450.000đ | 1 |
| C | Khăn C | 200.000đ | 1 |
| G | Túi quà G | Giá tham chiếu 80.000đ; thực trả nếu được tặng là 0đ | Chỉ sinh từ quyền quà |

Ba chương trình cùng còn hiệu lực, khách đủ quyền, còn đủ tồn và suất tại lần chấp nhận đầu tiên:

- **SL3:** mỗi ba A-X-M mua có trả tiền được giảm tổng 90.000đ trên đúng bộ đó; tối đa hai bộ trên một đơn. Mỗi chiếc trong bộ của ca này nhận giảm 30.000đ.
- **GT1200:** tiền hàng A và B **sau SL3, trước chính GT1200**, không gồm C hoặc G, đạt từ 1.200.000đ thì giảm 10% trên chính A và B sau SL3, tối đa 150.000đ trên đơn. Chỉ hưởng một lần.
- **TH:** một A-X-M và một B-D-M mua có trả tiền, cùng S1, mở quyền một G; tối đa một G trên đơn. Cùng lượng A/B được phép đóng góp cả SL3, GT1200 và TH. Trong mỗi bộ TH, hai vai trò dùng hai đơn vị riêng.

Thứ tự tính tiền: giá trước chương trình → SL3 → xét và tính GT1200 → tổng cùng C; TH sinh dòng G thực trả 0đ, không làm tăng lượng hoặc tiền đóng góp của các chương trình khác.

Chính sách sau mua của ca: sau khi đơn đã nhận, đã thu đủ và giao đủ, phần trả được chấp thuận hoàn theo thực trả phân bổ lịch sử; bảo lưu giảm của phần giữ, không chạy lại ngưỡng/bộ và không truy thu giá quà. C không được trả trong các nhánh dưới. Đây là chính sách mẫu đã cho, không phải kết luận áp cho mọi cửa hàng.

### 8.2. Xét điều kiện và tính từng dòng

Tổng trước chương trình: 3 × 300.000 + 450.000 + 200.000 = **1.550.000đ**.

SL3 có một bộ trọn vẹn. Áo được giảm 90.000đ, còn 810.000đ; mỗi áo còn 270.000đ ở mốc sau SL3. B và C không nhận giảm SL3.

Cơ sở GT1200 = 810.000 + 450.000 = **1.260.000đ**, đạt ngưỡng. Mức giảm 10% là 126.000đ, dưới trần 150.000đ. A nhận 81.000đ, B nhận 45.000đ vì cùng tỷ lệ 10% trên tiền sau SL3; không có phần dư trong ca này.

TH có một cặp A–B và mở một G. G có thực trả 0đ, không được cộng 80.000đ tham chiếu vào ngưỡng hoặc tổng khách phải trả.

| Dòng | Trước chương trình | Giảm SL3 | Sau SL3 | Giảm GT1200 | Thực trả tiền hàng |
|---|---:|---:|---:|---:|---:|
| A-X-M × 3 | 900.000đ | 90.000đ | 810.000đ | 81.000đ | 729.000đ |
| B-D-M × 1 | 450.000đ | 0đ | 450.000đ | 45.000đ | 405.000đ |
| C × 1 | 200.000đ | 0đ | 200.000đ | 0đ | 200.000đ |
| G × 1 | 0đ theo quyền quà | 0đ | 0đ | 0đ | 0đ |
| **Tổng** | **1.550.000đ** | **90.000đ** | **1.460.000đ** | **126.000đ** | **1.334.000đ** |

Tổng giảm tiền hàng mua là 216.000đ. Có thể trình bày thêm quà tham chiếu 80.000đ như một lợi ích phi tiền riêng với căn cứ của nó, nhưng không cộng thành 296.000đ giảm trực tiếp rồi trừ thêm khỏi nghĩa vụ 1.334.000đ.

Đơn được nhận phải lưu A có ba phần lượng thực trả **243.000đ/chiếc**, B thực trả 405.000đ và C 200.000đ. Giữ hàng là ba A, một B, một C và một G; giữ quyền chương trình theo mô hình đã chốt. Tiền thu thành công của đơn O1 trong ca là 1.334.000đ, không phải trạng thái “đã thu” chỉ vì vừa gửi yêu cầu thu.

### 8.3. Bỏ một áo trước chấp nhận: tính giỏ mới

Nhánh độc lập này bắt đầu từ giỏ ban đầu nhưng chưa có O1. Khách giảm A từ ba xuống hai rồi xác nhận mua theo bản tính mới.

- A hai chiếc có tiền 600.000đ, không còn bộ SL3.
- Cơ sở GT1200 = 600.000 + 450.000 = 1.050.000đ, không đạt; không có giảm GT1200.
- TH vẫn có một A và một B nên vẫn một G nếu giữ được quyền.
- Tổng mới = 600.000 + 450.000 + 200.000 = **1.250.000đ**.

Khách bỏ hàng trị giá trước giảm 300.000đ nhưng tổng chỉ giảm 84.000đ so với 1.334.000đ vì mất 216.000đ giảm. Cần giải thích theo từng chương trình, không thông báo chung “giá thay đổi”. Chỉ nhận và thu tổng mới sau xác nhận phù hợp; không tạo O1 từ xác nhận cho giỏ cũ.

### 8.4. Trả một áo sau mua: dùng tiền lịch sử

Nhánh này dùng O1 đã thu và giao đủ theo mục 8.2. Một A được chấp thuận trả, chưa có hoàn trước đó.

Quyền hoàn tiền hàng của một A = 300.000 − 30.000 − 27.000 = **243.000đ**. Không hoàn 300.000đ giá gốc và không tính lại SL3/GT1200 như giỏ hai áo. Sau khi khoản hoàn RF1 được bên thanh toán xác nhận thành công:

| Đối chiếu | Giá trị |
|---|---:|
| Đã thu ban đầu | 1.334.000đ |
| Đã hoàn RF1 | 243.000đ |
| Thu ròng còn lại | 1.091.000đ |
| Hai A giữ lại theo phân bổ gốc | 486.000đ |
| B giữ lại | 405.000đ |
| C giữ lại | 200.000đ |
| G giữ lại theo chính sách mẫu | 0đ |

486.000 + 405.000 + 200.000 = 1.091.000đ, khớp thu ròng. Trước xác nhận tiền, chỉ ghi nghĩa vụ hoặc đang hoàn; không báo “đã hoàn”. Callback thành công gửi lại không tạo thêm khoản 243.000đ.

Nếu sau RF1, khách tiếp tục được chấp thuận trả B, khoản bổ sung theo cùng chính sách là 405.000đ. Tổng hoàn thành công khi cả hai khoản xong là 648.000đ, còn giữ 686.000đ = hai A 486.000đ + C 200.000đ. Không cộng nhánh bỏ áo trước mua vào chuỗi sau mua này.

### 8.5. Các nhánh tổ hợp cần có đối chứng

| Nhánh độc lập trước chấp nhận | Kết quả cần giải thích |
|---|---|
| Ba A, không B, một C | SL3 một bộ; GT không đạt vì chỉ 810.000đ góp; TH không đạt; không có G; tổng 1.010.000đ |
| Ba A của S1, B của S2, một C của S1 | Không dùng B của S2 để chứng minh GT/TH của S1; xác định riêng tổng và điều kiện chào bán S2 thay vì mượn quyền S1 |
| Hai A, một B và một G từ giỏ cũ | G cũ không làm SL3 đạt ba; phải đánh giá lại quyền G, không đếm quà làm hàng mua |
| Ba A, một B nhưng G cuối vừa bị người khác giữ | Đạt điều kiện TH chưa đủ để hứa G; xử lý theo chính sách hết quà và xác nhận thay đổi |
| Tổng vẫn 1.334.000đ nhưng mất G | Không coi là cùng kế hoạch chỉ vì tổng không đổi; quyền quà đã thay đổi |

### 8.6. Sản phẩm bàn giao và bằng chứng chuyển trạng thái

Gói đầu ra của ca không dừng ở bảng tổng. Nhóm triển khai nhận hợp đồng SL3/GT1200/TH ở mục 8.1, bảng dòng mục 8.2 và các quy tắc dưới đây; nhóm kiểm thử dùng cùng dữ kiện để kiểm cả tiền lẫn quyền. Nhánh đổi giỏ và nhánh đã có O1 độc lập, không nối 1.250.000đ vào lịch sử của đơn 1.334.000đ.

| Quy tắc | Given — Dữ kiện đã biết | When — Sự kiện | Then — Kết quả và bằng chứng phải có |
|---|---|---|---|
| KT-01 — Xem trước | Giỏ ba A, một B, một C; chưa tạo đơn | Tính kế hoạch cho phiên bản giỏ hiện hành | SL3 một bộ, giảm 90.000đ; cơ sở GT 1.260.000đ, giảm 126.000đ; TH dự kiến một G; tổng 1.334.000đ. Lưu ánh xạ một A và B vào hai vai trò TH, chưa gọi là đã giữ quà |
| KT-02 — Đổi giỏ trước nhận | Chưa có O1; khách giảm A còn hai | Yêu cầu bản tính mới | SL3/GT không đạt, TH còn một bộ; tổng 1.250.000đ. Bản xác nhận cũ không được dùng để nhận giao dịch mới; phản hồi cũ không phục hồi khoản giảm |
| KT-03 — Nhận kế hoạch gốc | Phiên bản gốc đã được xác nhận, tồn/suất/quà đều đủ | Xử lý R1 tại điểm chấp nhận có thẩm quyền | Tạo một O1; giữ ba A, một B, một C, một G và đúng các quyền cần thiết. Chuyển trạng thái giữ không trừ suất lần hai; lưu giá, phân bổ và phiên bản luật đã dùng |
| KT-04 — Gửi lại hoặc đổi ý định | R1 đã liên kết O1 | Nhận lại R1 cùng nội dung, hoặc R1 với A còn hai | Cùng nội dung trả O1/trạng thái hiện tại, không giữ hay thu thêm; khác nội dung là xung đột, không sửa O1 bằng kế hoạch mới |
| KT-05 — Trả một A | O1 đã thu/giao đủ; chính sách mẫu cho trả một A; chưa có hoàn | Chấp thuận trả và lập RF1 | Một nghĩa vụ 243.000đ gắn đúng lượng A lịch sử; phần giữ có căn cứ 1.091.000đ. Trước xác nhận tiền chỉ hiển thị phải hoàn/đang hoàn, không viết đã hoàn |
| KT-06 — Kết quả tiền | RF1 đang xử lý cùng tham chiếu | Nhận thành công rồi nhận lại cùng kết quả | Tổng hoàn thành công 243.000đ một lần; đối chiếu với thu 1.334.000đ và phần giữ 1.091.000đ. Quà G vẫn 0đ theo chính sách, không sinh nghĩa vụ tiền từ giá tham chiếu |

**Vì sao chọn thiết kế này?**

1. **Tách ba loại bằng chứng** giúp kiểm trực tiếp vì sao SL3 đạt một bộ, GT đạt ngưỡng sau SL3 và TH có đủ hai vai trò. Một cờ “đủ điều kiện” chung không giải thích được dòng nào góp hoặc hưởng.
2. **Ánh xạ lượng vào vai trò** bảo vệ tổ hợp trước tập giao nhau: có một B không thể tạo hai món, còn giỏ A+B không bị bỏ sót chỉ vì cách chọn B trước.
3. **Lưu giảm theo chương trình rồi xuống lượng** bảo toàn tổng 216.000đ và thực trả 243.000đ mỗi A. Khi trả một chiếc có thể giải thích khoản hoàn mà không chạy lại cả giỏ.
4. **Điểm nhận kế hoạch gắn với quyền có thật** ngăn lời hứa quà/giá vượt tồn hoặc suất. Phiên bản giỏ, luật và mã yêu cầu cùng nhau phân biệt phản hồi cũ với giao dịch đã nhận.

**Ngoại lệ phải có đường đi:** hai khách cùng đạt TH nhưng chỉ còn một G. Người được nhận trước có một mã giữ G hợp lệ; người còn lại không được nhận/thu cho kế hoạch đã hứa G khi không giữ được. Với chính sách nguyên kế hoạch, kết thúc lần nhận thất bại và giải phóng các giữ tạm liên quan đúng một lần. Nếu cửa hàng đề xuất mua không quà, hiển thị rõ quyền quà mất dù tổng tiền có thể vẫn 1.334.000đ; chỉ thử nhận một kế hoạch mới sau lựa chọn phù hợp của khách. Không dùng ngoại lệ này để tước G của O1 đã được nhận đủ quyền từ trước.

## 9. Tranh chiếc cuối, tranh suất và yêu cầu gửi lại

### 9.1. Nhiều tài nguyên phải cùng khớp một kế hoạch

Một lần nhận đơn có thể cần tồn hàng mua, tồn quà, suất chương trình, hạn mức khách và ngân sách giảm. Không được giữ được quà rồi nhận đơn thiếu áo; cũng không được nhận tiền có giảm khi phần ngân sách cần thiết đã hết.

Ví dụ chỉ còn một G và hai khách đều có giỏ đạt TH. Tối đa một giao dịch nhận quyền giữ G tương ứng. Người còn lại cần được biết chương trình không còn khả năng cấp quà ở thời điểm chấp nhận. Nếu chính sách cho tiếp tục không quà, phải có phương án được khách xác nhận; không âm thầm bỏ dòng quà khỏi đơn đã nhận đủ quyền trước đó.

Khi kế hoạch thất bại một phần ở điểm chấp nhận, cần quy tắc rõ về giải phóng lượng/suất tạm đã giữ và kết quả trả khách. Mô hình “nguyên kế hoạch hoặc không nhận” dễ đối chiếu trong ca chính; nếu cho mua phần còn lại, đó là bản tính và lựa chọn mới, không phải lỗi được che bằng tổng gần giống.

### 9.2. Giữ quyền có hạn và có điểm tiêu thụ

Cần phân biệt suất đang giữ, đã gắn vào đơn hợp lệ, đã tiêu thụ và đã giải phóng. Chuyển từ giữ tạm sang đã nhận không được trừ suất hai lần. Hết hạn giữ của đơn chưa trả không được hủy quyền của đơn đã trả hợp lệ chỉ vì tác vụ hết hạn đến muộn.

Chính sách phải nêu hủy trước thu, trả sau giao, thanh toán thất bại hoặc hoàn một phần có khôi phục suất, ngân sách và hạn mức không. Việc hoàn tiền không tự khẳng định hàng đã quay lại bán được hoặc suất đợt giới hạn phải mở lại. Các vòng đời có bằng chứng khác nhau.

### 9.3. Gửi lại cùng yêu cầu không phải một lượt hưởng mới

Sau khi yêu cầu R1 đã tạo O1 với kế hoạch mục 8.2, gửi lại R1 cùng nội dung phải trả lại giao dịch đã có hoặc trạng thái hiện tại của giao dịch đó. Không thêm một G, giữ ba A nữa, trừ thêm suất hoặc thu thêm 1.334.000đ.

Nếu gửi R1 nhưng đổi A từ ba xuống hai, hệ thống phải nhận ra xung đột nội dung. Không được vừa gọi đó là yêu cầu cũ vừa tính lại quyền mới và sửa tiền của O1. Muốn mua giỏ khác cần một ý định hợp lệ khác và xác nhận tương ứng.

Tương tự, một nghĩa vụ hoàn cần liên kết với dòng/lượng và căn cứ lịch sử. Timeout chưa chứng minh hoàn thất bại; trước khi tạo thao tác tiền khác cần đối chiếu trạng thái theo cùng nghĩa vụ/tham chiếu để không chiếm cùng quyền hoàn hai lần.

### 9.4. Tiền đến muộn không phục hồi quyền đã kết thúc

Nếu một đơn chưa thu đã hết hạn và được kết thúc hợp lệ, hàng/suất được giải phóng theo chính sách, sau đó tiền mới đến, phải ghi nhận tiền thực đến và xử lý đối soát/hoàn thích hợp. Không tự sống lại đơn với suất đã cấp cho người khác, không tạo thêm quà và không coi callback tiền là xác nhận mua một bản giá/chương trình mới.

Thông điệp cho khách phải phản ánh đúng tiến trình: đang kiểm tra khoản thu, có nghĩa vụ hoàn hoặc hoàn đang xử lý, rồi mới đã hoàn khi có bằng chứng. Quyết định khôi phục ngoại lệ, nếu thực tế cho phép, phải là luồng riêng có kiểm tra đủ hàng/quyền và sự chấp thuận phù hợp, không là hệ quả tự động của tiền đến.

## 10. Bảng quyết định và tiêu chí nghiệm thu

### 10.1. Bảng quyết định rút gọn

| Mã | Điều kiện đầu vào | Kết quả nghiệp vụ |
|---|---|---|
| D01 | Chưa xác định biến thể hoặc lượng không hợp lệ | Chưa xét đạt; yêu cầu sửa dữ kiện, không giữ quyền mới |
| D02 | Tổng lượng đạt nhưng không đúng cách gộp của chương trình | Không đạt SL theo hợp đồng, nêu phần lượng liên quan |
| D03 | Đủ lượng cho ba bộ, trần hai bộ | Chỉ cấp hai bộ, không giảm cho lượng dư |
| D04 | Tiền trước SL đạt nhưng cơ sở sau SL không đạt | Không cấp GT nếu GT dùng cơ sở sau SL |
| D05 | Tiền hàng đạt, phần thu thẻ thấp do dùng số dư | Không mất ngưỡng chỉ vì đổi nguồn thanh toán |
| D06 | Có từng vai trò nhưng chỉ một đơn vị bị đếm cho hai vai trò riêng | Không tạo tổ hợp giả; cần ánh xạ lượng không trùng |
| D07 | Có phương án gán vai trò hợp lệ nhưng cách chọn đầu tiên thất bại | Không từ chối sai chỉ do thứ tự chọn; xử lý theo hợp đồng ghép |
| D08 | Đạt điều kiện nhưng hết quà hoặc suất tại nhận đơn | Không hứa quyền chưa giữ được; trình bày lựa chọn thay thế hợp lệ |
| D09 | R1 cùng nội dung đã được nhận | Trả kết quả cũ/trạng thái hiện tại, không tạo tác động mới |
| D10 | R1 khác nội dung | Báo xung đột, không sửa giao dịch cũ bằng giỏ mới |
| D11 | Đổi giỏ trước nhận | Tính mới lượng, cơ sở, tổ hợp và tổng; xác nhận thay đổi |
| D12 | Trả một phần O1 theo chính sách mẫu | Dùng phân bổ lịch sử và giới hạn hoàn; không chạy lại giỏ |

### 10.2. Bộ tiêu chí kiểm chứng được

1. **Gộp lượng:** Cho cùng A của S1 được tách thành dòng lượng một và hai, khi SL3 xét theo cùng biến thể/chào bán, kết quả có một bộ như dòng lượng ba; không có bộ thứ hai do tách dòng.
2. **Đơn vị bán:** Cho một lốc sáu hộp trong chương trình đếm lốc, một lốc không được hiểu là sáu đơn vị xét ngưỡng ba. Ca khác có quy đổi phải dùng đúng quy tắc đã khai báo.
3. **Biên bộ:** Cho A có lượng hai, ba, năm, sáu và chín theo mục 3.2, khoản giảm lần lượt là 0, 90.000, 90.000, 180.000 và 180.000đ.
4. **Quà không tự kích hoạt:** Cho hai A mua và một A được tặng bởi chương trình khác, khi SL3 chỉ đếm hàng mua có trả tiền, SL3 vẫn không đạt ba.
5. **Cơ sở giá trị:** Cho A/B tổng 1.350.000đ trước SL3, SL3 giảm 90.000đ, khi ngưỡng giả định 1.300.000đ dùng sau SL3, kết quả không đạt trên cơ sở 1.260.000đ.
6. **Dấu bằng:** Cho cơ sở đúng 1.200.000đ của GT1200 và còn quyền, ngưỡng “từ” đạt; ca sát dưới một đồng không đạt theo đơn vị VND nguyên của ví dụ.
7. **Phạm vi góp tiền:** Cho C hoặc G tăng giá tham chiếu nhưng A/B không đổi, kết quả ngưỡng GT1200 không đổi vì C/G không thuộc tập đóng góp.
8. **Nguồn thanh toán:** Cho cùng nghĩa vụ tiền hàng được chia số dư và thẻ, đổi tỷ trọng nguồn không thay tổng cơ sở GT đã định nghĩa theo tiền hàng.
9. **Cùng biến thể:** Cho sản phẩm cha có một biến thể đỏ cỡ S và một xanh cỡ M, không biến thể nào thỏa đỏ M; yêu cầu vai trò đỏ M không được đánh dấu có.
10. **Không đếm trùng vai trò:** Cho giỏ chỉ một B thuộc cả R1 và R2 của mục 5.3, không có bộ hai món; với một A và một B phải nhận ra phương án hợp lệ.
11. **Kết hợp đúng thứ tự:** Cho giỏ mục 8.1, kết quả SL3 90.000đ, cơ sở GT 1.260.000đ, GT 126.000đ, một G và tổng 1.334.000đ; tổng phân bổ từng chương trình khớp nguồn.
12. **Thay giỏ:** Cho khách giảm A còn hai trước nhận, bản tính mới là 1.250.000đ và vẫn một G nếu còn quyền; yêu cầu xác nhận cho bản cũ không tạo giao dịch bằng tiền mới mà chưa được chấp thuận.
13. **Chiếc/quà cuối:** Cho hai yêu cầu cùng tranh một G, tổng quyền G được nhận không vượt một; kế hoạch thua không được thu tiền dựa trên lời hứa G chưa được đáp ứng.
14. **Gửi lại:** Cho R1 đã tạo O1, nhận lại R1 cùng nội dung không tăng đơn, lượng giữ, suất, quà hay tiền thu. R1 đổi lượng bị nhận diện xung đột.
15. **Phản hồi cũ:** Cho giỏ mới đã bỏ B, phản hồi cũ có G đến muộn không làm G xuất hiện lại như quyền chắc chắn của bản hiện hành.
16. **Hoàn lịch sử:** Cho O1 đã thu/giao đủ, trả một A được chấp thuận theo chính sách mẫu, nghĩa vụ RF1 là 243.000đ; khi thành công, còn 1.091.000đ được đối chiếu theo dòng giữ.
17. **Kết quả hoàn lặp:** Cho RF1 đã thành công rồi nhận lại kết quả cùng tham chiếu, hoàn lũy kế không tăng; nếu chưa rõ kết quả, không tự cấp cùng quyền hoàn cho nghĩa vụ khác.
18. **Tiền muộn và hết hạn:** Cho đơn chưa thu đã hết hạn và giải phóng đúng, tiền đến sau không tự phục hồi hàng/suất/quà; có đối soát và theo dõi nghĩa vụ tiền tới kết quả.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Cách sửa trong đặc tả |
|---|---|---|
| Đếm số dòng thay cho lượng hoặc số mã | Tách/gộp giỏ làm đổi quyền | Chốt phép đếm và khóa gộp; có ca dòng tách |
| Cộng mọi nhà bán, đơn vị và biến thể | Một chương trình hưởng từ hàng ngoài phạm vi | Gắn phạm vi và chuẩn hóa lượng trước đánh giá |
| “Từ ba” đồng nghĩa giảm cho mọi chiếc | Giảm thừa lượng ngoài bộ | Tách ngưỡng, số bộ và tập hưởng |
| Quà được tính lại vào lượng hoặc ngưỡng | Tự sinh thêm bộ/quà, tăng quyền không giới hạn | Tách hàng đóng góp khỏi hàng sinh do lợi ích |
| Ngưỡng dùng tổng lớn nhất đang hiển thị | Đạt sai vì phí, thuế hoặc giá tham chiếu | Định nghĩa từng thành phần cơ sở và thời điểm |
| Dùng tiền thu thẻ sau số dư để xét ngưỡng tiền hàng | Khách đổi phương thức bị mất quyền vô cớ | Tách nghĩa vụ khỏi nguồn trả tiền |
| Đủ từng nhãn vai trò là đủ tổ hợp | Một chiếc lấp hai món hoặc ghép biến thể giả | Lưu ánh xạ lượng vào vai trò cùng bằng chứng |
| Chọn tham lam rồi báo không đạt | Bỏ sót giỏ có phương án hợp lệ | Có hợp đồng tìm/chọn bộ và giỏ phản chứng |
| Cho dùng cùng nhiều ưu đãi nhưng không nêu thứ tự | Cơ sở và tổng thay đổi giữa các màn hình | Ma trận kết hợp, phụ thuộc và bản tính nhất quán |
| Đạt điều kiện nghĩa là chắc chắn có quà/suất | Hứa vượt tồn hoặc ngân sách | Tách dự kiến, giữ quyền và nhận giao dịch |
| Trả hàng thì chạy lại bộ/ngưỡng như giỏ mới | Hoàn sai thực trả, tự truy thu quà | Dùng chính sách sau mua và phân bổ lịch sử |
| Gửi lại nghĩa là hưởng/giữ/hoàn thêm lần nữa | Nhân đôi đơn, quà hoặc tiền | Nối cùng ý định/nội dung và nghĩa vụ; đối soát trước tác động mới |

Không sửa những lỗi trên chỉ bằng lời giải thích ở giao diện. Nếu máy tính ngưỡng vẫn lấy sai tập dòng hoặc nhận đơn vẫn giữ trùng, đổi câu thông báo không làm giao dịch đúng hơn.

## Bài thực hành

### Bài 1. Số lượng, số bộ và hai vai trò giao nhau

**Dữ kiện độc lập:** Chương trình N4 cho mỗi bốn chiếc áo thuộc tập hợp lệ được giảm 80.000đ trên đúng bốn chiếc, tối đa hai bộ trên đơn. Tất cả áo giá 200.000đ, cùng nhà bán, cùng quyền và không có giảm khác. Quà không góp lượng. Một chương trình tổ hợp khác yêu cầu hai món riêng: R1 nhận {áo X, quần Y}, R2 chỉ nhận quần Y; mỗi bộ tặng một G, chưa xét trần/tồn quà ở phần tổ hợp.

1. Với mười áo mua có trả tiền, có bao nhiêu bộ N4 được hưởng, bao nhiêu áo không nhận giảm và tổng phải trả?
2. Với ba áo mua và một áo quà, N4 có đạt không? Giải thích số lượng giữ tồn khác lượng đóng góp thế nào.
3. Giỏ chỉ một Y có đạt tổ hợp hai vai trò không? Giỏ một X và một Y có đạt không, gán vai trò ra sao?
4. Nêu hai ca cho thấy không thể dùng số dòng giỏ để xét điều kiện N4.

<details>
<summary>Đáp án tự đối chiếu bài 1</summary>

1. Mười chia bốn có hai bộ trọn vẹn, bằng trần hai bộ. Tám áo nhận tổng giảm 160.000đ, hai áo không nhận giảm. Tiền trước giảm 2.000.000đ, phải trả 1.840.000đ. Không giảm 20.000đ cho cả mười áo vì hợp đồng chỉ giảm trên bộ trọn vẹn.
2. Chỉ ba áo đóng góp nên không đạt. Nếu giao cả áo quà, tồn có thể cần bốn áo theo quyền quà tương ứng, nhưng lượng đóng góp N4 vẫn ba. Việc phải giữ hàng không tự làm hàng đó đủ tư cách xét điều kiện.
3. Một Y không đạt vì thiếu hai đơn vị riêng. Một X và một Y đạt một bộ: X cho R1, Y cho R2. Nếu lấy Y cho R1 trước rồi báo thiếu R2 là bỏ sót phương án hợp lệ.
4. Một dòng lượng bốn phải có một bộ dù chỉ một dòng. Bốn dòng mỗi dòng lượng một của cùng tập đủ quyền cũng có một bộ, không phải bốn bộ. Có thể thêm ca hai dòng thuộc hai nhà bán khác nhau để kiểm phạm vi nếu chương trình chỉ cho một nhà bán.

</details>

### Bài 2. Ngưỡng đúng cơ sở và tiền lịch sử

**Dữ kiện độc lập:** Giỏ có A hai chiếc giá 300.000đ/chiếc và B một chiếc giá 400.000đ. A được giảm trực tiếp 10%, B không giảm trực tiếp. Mã V900 xét tiền A+B **sau giảm trực tiếp, trước V900**, từ 900.000đ thì giảm cố định 94.000đ một lần trên A+B. Phân bổ theo tỷ trọng tiền sau giảm trực tiếp. Không có thuế/phí, quà, nguồn thanh toán khác hoặc giảm khác. Sau mua, chính sách bảo lưu ưu đãi phần giữ và hoàn theo phân bổ gốc. Đơn được thu đủ và giao đủ trước khi trả hàng.

1. Tính cơ sở V900, tổng giảm trực tiếp, phân bổ V900 từng dòng và tổng phải trả.
2. Trước chấp nhận, khách bỏ một A. Tính tổng giỏ mới và quyền V900, không dùng nhánh sau mua.
3. Từ đơn gốc đã thu/giao đủ, một A được chấp thuận trả. Tính nghĩa vụ hoàn và thực trả phần giữ. Vì sao khác nhánh bỏ A trước mua?
4. Nếu khách trả đủ bằng số dư thay vì thẻ, ngưỡng V900 theo hợp đồng trên có thay đổi không? Nêu căn cứ.

<details>
<summary>Đáp án tự đối chiếu bài 2</summary>

1. A trước giảm 600.000đ, giảm trực tiếp 60.000đ, còn 540.000đ. B 400.000đ; cơ sở V900 là 940.000đ, đạt. Phân bổ 94.000đ theo tỷ trọng là A 54.000đ, B 40.000đ. A thực trả 486.000đ, tương đương 243.000đ/chiếc; B thực trả 360.000đ. Tổng phải trả 846.000đ; tổng giảm tiền hàng 154.000đ = 60.000 + 94.000.
2. Một A còn 270.000đ sau giảm trực tiếp; cộng B 400.000đ được 670.000đ, không đạt ngưỡng. Tổng mới 670.000đ. Chỉ tạo giao dịch sau khi khách xác nhận kết quả mới theo luồng áp dụng.
3. Quyền hoàn một A là 243.000đ. Sau xác nhận hoàn thành công, giữ 603.000đ = A còn lại 243.000đ + B 360.000đ. Không chạy lại ngưỡng để coi B mất phần giảm. Nhánh trước mua là một lựa chọn chưa cam kết với cơ sở hiện tại; nhánh sau mua dùng quyền lịch sử và chính sách bảo lưu đã cho.
4. Không đổi chỉ vì nguồn trả tiền. Ngưỡng xét tiền hàng sau giảm trực tiếp, không xét số tiền phải thu qua thẻ. Nguồn trả tiền có thể tạo cách hoàn nguồn riêng nhưng không tự sửa cơ sở V900.

</details>

### Bài 3. Kế hoạch kết hợp, quà cuối và yêu cầu gửi lại

**Dữ kiện độc lập:** Khách mua A ba chiếc giá 200.000đ/chiếc và B một chiếc giá 300.000đ, cùng nhà bán. Q3 giảm 60.000đ cho đúng bộ ba A, một lần. V800 xét tiền A+B sau Q3, từ 800.000đ giảm 10% trên A+B sau Q3, một lần, không có trần thấp hơn số tính được. Tổ hợp T cần một A và một B mua có trả tiền để tặng một G thực trả 0đ, một lần. Cho phép kết hợp Q3, V800 và T, chia sẻ lượng đóng góp giữa chương trình nhưng không đếm G làm đầu vào. Không có thuế/phí/nguồn tiền khác. Chỉ còn một G. Hai khách K1, K2 cùng gửi giỏ này; chính sách yêu cầu nhận đủ kế hoạch đã xác nhận hoặc không nhận, không tự bỏ quà. Khi một giao dịch được nhận, giữ đủ hàng, suất và quà. Sau thu/giao đủ, trả một phần theo phân bổ gốc và bảo lưu ưu đãi của phần giữ, không truy thu quà.

1. Tính kế hoạch và tiền của từng dòng nếu giữ được đủ quyền.
2. K1 được nhận thành O9, giữ G cuối; K2 được xử lý sau. Nêu kết quả của K2 và những tác động không được xảy ra.
3. K1 gửi lại cùng mã yêu cầu và cùng nội dung, rồi gửi mã đó với A còn hai. Hai trường hợp phải khác nhau thế nào?
4. O9 đã thu/giao đủ. Một A được chấp thuận trả, bên thanh toán chưa cho biết kết quả hoàn; sau đó kết quả thành công đến hai lần. Tính nghĩa vụ, trạng thái cần truyền đạt và số hoàn lũy kế cuối.
5. Đề xuất bốn bằng chứng để kiểm lại việc T không tự cấp quà lần hai khi gửi lại hoặc nhận phản hồi cũ.

<details>
<summary>Đáp án tự đối chiếu bài 3</summary>

1. A 600.000đ, Q3 giảm 60.000đ còn 540.000đ. B 300.000đ, cơ sở V800 là 840.000đ, đạt; V800 giảm 84.000đ, gồm A 54.000đ và B 30.000đ. A thực trả 486.000đ, mỗi chiếc 162.000đ; B 270.000đ. Một G thực trả 0đ. Tổng nhận/thu là 756.000đ; giảm tiền hàng 144.000đ. Hàng giữ là ba A, một B, một G.
2. K2 không được nhận kế hoạch có G vì quyền G không còn. Không thu 756.000đ hoặc tạo đơn như đã có quà; không giữ thêm G âm và không để các giữ tạm khác treo vô hạn sau thất bại. Nếu cửa hàng đề xuất phương án khác, đó phải là lựa chọn mới, không tự thay kế hoạch được xác nhận.
3. Cùng mã/cùng nội dung nối về O9 hoặc trạng thái hiện tại của O9, không thêm đơn, giữ, suất, quà hay thu tiền. Cùng mã/khác lượng phải bị phát hiện xung đột; không tính lại O9 thành giỏ hai A. Ý định mua khác cần mã và xác nhận phù hợp theo hợp đồng.
4. Nghĩa vụ hoàn một A là 162.000đ. Khi chưa có kết quả, nói đang hoàn hoặc đang đối soát đúng trạng thái, chưa nói đã hoàn. Hai thông báo thành công cùng nghĩa vụ/tham chiếu chỉ tạo một khoản hoàn 162.000đ. Thu ròng cuối 594.000đ = hai A 324.000đ + B 270.000đ; G 0đ theo chính sách giữ.
5. Có thể thu: cùng mã yêu cầu và dấu nội dung liên kết một O9; cùng mã giữ G chuyển trạng thái đúng một lần; lượng G được nhận/giải phóng đối chiếu với tồn ban đầu một; phản hồi có phiên bản giỏ và kế hoạch để kết quả cũ không ghi đè bản hiện hành. Bổ sung nhật ký suất T và số dòng quà trên O9 sẽ kiểm trực tiếp việc không tăng quyền khi nhận lại sự kiện.

</details>

### Bài 4. Thiết kế kế hoạch khi tổ hợp và ngưỡng khác phạm vi

**Dữ kiện độc lập:** S1 bán P 200.000đ/chiếc, Q 300.000đ/chiếc và R 100.000đ/chiếc. S2 cũng bán Q 300.000đ/chiếc nhưng hàng S2 không góp hoặc hưởng các chương trình S1. Giỏ gồm hai P của S1, một Q của S1, một R của S1 và một Q của S2; không có thuế, phí hoặc nguồn trả tiền khác. N2 giảm 40.000đ cho đúng bộ hai P S1, tối đa một bộ. V600 xét P+Q S1 sau N2, từ 600.000đ giảm 10% trên cùng tập, tối đa 80.000đ; phân bổ theo tỷ trọng sau N2. T có hai vai trò riêng: R1 nhận {P S1, Q S1}, R2 chỉ nhận Q S1; mỗi bộ cần hai đơn vị không trùng, tối đa một G thực trả 0đ. Cho chia sẻ bằng chứng giữa N2/V600/T; G không góp điều kiện. Các chương trình cùng hiệu lực, còn đủ quyền cho ca tính. Nếu không giữ đủ hàng, quà và quyền tại điểm chấp nhận, chính sách ca là nguyên kế hoạch hoặc không nhận; không tự bỏ G. Sau thu/giao đủ, bảo lưu ưu đãi phần giữ và không truy thu G khi trả một phần.

1. Lập bảng số bộ N2, cơ sở V600, ánh xạ vai trò T, phân bổ giảm và tổng tiền toàn giỏ. Nêu vì sao Q của S2 không lấp vai trò R2.
2. Ở nhánh chưa có đơn, bỏ một P S1. Tính lại tổng, xác định quyền G và những thay đổi cần xác nhận. So sánh với giỏ chỉ còn một Q S1 và một Q S2 khi xét riêng T.
3. Ở nhánh đơn gốc đã thu/giao đủ, trả một P được chấp thuận. Tính nghĩa vụ hoàn, phần giữ và phản hồi khi kết quả hoàn bị gửi hai lần. Không dùng tổng nhánh 2 làm căn cứ.
4. Viết ba kiểm tra nghiệm thu thiết kế: đổi thứ tự dòng, phản hồi cũ sau khi bỏ Q S1, và tranh G cuối. Chỉ rõ bằng chứng không đủ để khẳng định quyền đã được nhận.

<details>
<summary>Đáp án tự đối chiếu bài 4</summary>

1. N2 có một bộ, P giảm từ 400.000đ còn 360.000đ. Cơ sở V600 là 360.000 + 300.000 = 660.000đ, đạt; giảm 66.000đ dưới trần, phân bổ P 36.000đ và Q S1 30.000đ. P thực trả 324.000đ, mỗi chiếc 162.000đ; Q S1 270.000đ, R S1 100.000đ, Q S2 300.000đ. Tổng 994.000đ, từ tiền trước giảm 1.100.000đ trừ 106.000đ. T có một bộ: một P cho R1, Q S1 cho R2; G 0đ. Q S2 khác phạm vi nhà bán nên không có bằng chứng hợp lệ cho R2 dù cùng mã hoặc giá.
2. P còn một nên N2 không đạt. P+Q S1 là 500.000đ, V600 không đạt; cộng R và Q S2, tổng mới 900.000đ. T vẫn đạt một bộ nếu còn quyền G; cần trình bày mất hai khoản giảm và tổng mới để khách xác nhận. Giỏ chỉ một Q S1 và một Q S2 không đạt T: Q S1 không được dùng cho hai vai trò, Q S2 không hợp lệ cho vai trò nào. Hai dòng Q không chứng minh hai món hợp lệ của S1.
3. Hoàn một P theo lịch sử là 162.000đ. Khi hoàn thành công, phần giữ 832.000đ = P còn lại 162.000 + Q S1 270.000 + R 100.000 + Q S2 300.000. Kết quả cùng nghĩa vụ/tham chiếu gửi lại không tăng lũy kế trên 162.000đ. Khi kết quả chưa rõ thì giữ trạng thái đang xử lý/đối soát, không tự lập nghĩa vụ mới cho cùng lượng. Tổng 900.000đ ở nhánh trước mua không sửa lịch sử 994.000đ của đơn gốc.
4. Đổi thứ tự dòng phải giữ số bộ, ánh xạ hợp lệ và cùng tổng/phân bổ cho ca này. Sau bỏ Q S1, phản hồi cũ cho T đạt không được ghi đè phiên bản mới; giữ dấu phiên bản giỏ và tập vai trò để chứng minh. Khi hai yêu cầu cùng tranh G cuối, chỉ tối đa một kế hoạch được nhận quyền G; lần thua theo chính sách nguyên kế hoạch không thu dựa trên lời hứa thiếu quà. Nhãn dự kiến, tổng khớp hoặc kết quả xem trước không thay thế mã giữ và kết quả chấp nhận có thẩm quyền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “mua ba” chưa cho biết chương trình đếm gì hoặc giảm cho bao nhiêu chiếc?
2. Khi nào cùng lượng hàng được dùng cho hai chương trình mà vẫn không phải đếm trùng trong một tổ hợp?
3. Tại sao ngưỡng tiền hàng không nhất thiết giảm khi khách chuyển một phần trả thẻ sang số dư?
4. Với vai trò R1 nhận {A, B} và R2 nhận B, vì sao một B không đủ nhưng A+B có thể đủ?
5. Tại sao số tiền không đổi vẫn có thể cần xác nhận thay đổi quyền quà trước nhận đơn?
6. Vì sao trả một món sau giao không tự biến thành thao tác bỏ món khỏi giỏ hiện tại?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Cần định nghĩa đơn vị, khóa gộp, hàng được góp, số bộ trọn vẹn và tập hưởng. Ba dòng khác ba chiếc; ngưỡng ba khác mỗi ba chiếc hưởng một lần.
2. Khi ma trận kết hợp cho chia sẻ bằng chứng giữa các chương trình. Trong từng tổ hợp yêu cầu hai món riêng vẫn phải ánh xạ hai đơn vị không trùng; cho kết hợp không xóa ràng buộc này.
3. Nguồn trả tiền không sửa giá trị hàng theo cơ sở ngưỡng đã chọn. Chỉ khi chính chương trình định nghĩa điều kiện theo phương thức/khoản thu thì mới xét riêng bằng chứng đó, không tự đổi nghĩa ngưỡng tiền hàng.
4. Một B chỉ là một đơn vị vật lý nên không lấp hai vai trò đòi hai món. A+B có phương án A cho R1, B cho R2; cách chọn B trước không chứng minh giỏ không có phương án.
5. Tổng là một thành phần của kế hoạch, không đại diện cho toàn bộ quyền lợi. Mất G 0đ không đổi tiền nhưng đổi thứ khách chấp nhận; phải thông báo và thực hiện lựa chọn phù hợp thay vì bỏ quà ngầm.
6. Giao dịch đã nhận có giá, ưu đãi, phân bổ và chính sách sau mua lịch sử. Bỏ món trước nhận dùng giỏ mới; trả sau giao phải xác định lượng được chấp thuận và nghĩa vụ hoàn từ căn cứ đã trả, không tự truy thu hoặc cấp lại quyền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi điều kiện nêu đúng biến thể/chào bán/nhà bán, đơn vị và khóa cộng lượng; có ca tách/gộp dòng không đổi quyền ngoài chính sách.
- [ ] Tách tập đóng góp, tập hưởng và tập phân bổ; quà sinh ra không tự mở thêm bộ hoặc ngưỡng ngoài hợp đồng.
- [ ] Phân biệt ngưỡng lượng với số bộ trọn vẹn; kiểm lượng dư, trần số lần và lượng không được hưởng.
- [ ] Ngưỡng giá trị có tên cơ sở, thành phần, thời điểm, tiền tệ và phép so sánh; có ca sát dưới, bằng và sát trên.
- [ ] Tổ hợp có ánh xạ lượng vào từng vai trò; kiểm tập giao nhau, tương thích và trường hợp không được dùng một món hai lần.
- [ ] Ma trận kết hợp chốt thứ tự, chia sẻ bằng chứng, loại trừ và mục tiêu lựa chọn; không phụ thuộc thứ tự phản hồi hoặc dòng hiển thị.
- [ ] Tổng giảm mỗi chương trình khớp phân bổ dòng/lượng; trần không tạo dòng âm, giá tham chiếu quà không thành khoản phải hoàn.
- [ ] Phiên bản giỏ và ngữ cảnh được giữ nhất quán; phản hồi cũ không phục hồi quà/giảm của bản đã hết phù hợp.
- [ ] Điểm nhận bảo vệ đồng thời hàng mua, quà, suất và ngân sách; lần thua giải phóng đúng các giữ tạm theo chính sách.
- [ ] Cùng mã/cùng nội dung không tăng đơn, lượng giữ, suất hay thu; cùng mã/khác nội dung bị phát hiện xung đột.
- [ ] Trả từng phần bám dòng/lượng và phân bổ lịch sử; kiểm tổng hoàn cộng phần giữ, nghĩa vụ đang chờ và kết quả lặp.
- [ ] Hết hạn/tiền muộn không tự phục hồi quyền đã kết thúc; theo dõi thu/hoàn theo bằng chứng thực tế, không coi gửi yêu cầu là thành công.

## 11. Gói bàn giao và kết luận

Một đặc tả đủ dùng cho ba loại điều kiện nên có: từ điển dòng/lượng/tiền; hợp đồng mỗi chương trình; tập đóng góp và tập hưởng; ánh xạ vai trò của tổ hợp; số bộ và trần; ma trận kết hợp cùng thứ tự tính; bộ giỏ độc lập có kết quả kỳ vọng; phân bổ theo dòng/lượng; điểm giữ và chấp nhận quyền; ca tranh tài nguyên, gửi lại, hết hạn và xử lý sau mua.

Với mua đủ số lượng, điều quan trọng là **đếm đúng thứ và dùng lượng đúng số lần**. Với mua đủ giá trị, điều quan trọng là **xét đúng cơ sở ở đúng thời điểm**. Với mua theo tổ hợp, điều quan trọng là **chứng minh các vai trò bằng những lượng thật, tương thích và không trùng**. Cả ba chỉ tạo một quyền lợi đáng tin khi được nối với cùng kế hoạch tiền, tồn và quà đã được nhận; khi khách trả một phần, căn cứ đó phải còn đủ để hoàn đúng mà không viết lại giao dịch cũ.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu các khái niệm và khả năng của nền tảng, không biến chính sách giả định SL3/GT1200/TH thành mặc định của Shopify. Cách ghép vai trò, giữ quyền và bảo lưu ưu đãi sau mua trong bài là hợp đồng nghiệp vụ của từng ca đã nêu.

- [Shopify Help Center — Buy X get Y discounts](https://help.shopify.com/en/manual/discounts/discount-types/buy-x-get-y) — Tra cứu điều kiện mua theo lượng/giá trị, hàng mua và phần được hưởng trong loại ưu đãi mua X nhận Y.
- [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount) — Đối chiếu mức giảm số tiền/phần trăm, phạm vi sản phẩm và yêu cầu mua tối thiểu.
- [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations) — Tra cứu cấu hình kết hợp các lớp giảm và giới hạn áp dụng cùng lúc, làm căn cứ đặt câu hỏi cho ma trận kết hợp.
- [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders) — Tra cứu hoàn toàn bộ/một phần và thông tin cần đối chiếu khi xử lý tiền của giao dịch đã có.
