# Chuyển nhu cầu mua hàng thành tiêu chí tìm kiếm theo ngành hàng

> **Trọng tâm:** Chuyển lời nói của khách thành tiêu chí theo ngành hàng, có cấp áp dụng, đơn vị, biên so sánh và mức ràng buộc rõ ràng. **Nguyên tắc cốt lõi:** Chỉ xác nhận phù hợp khi đúng sản phẩm hoặc cùng một biến thể thỏa các điều kiện bắt buộc đã kiểm chứng; ưu tiên không được vượt điều kiện cứng, còn kết quả tìm không thay cho quyền giữ tồn hay cam kết giá và giao hàng.

## Mục tiêu học tập

- Phân loại nhu cầu thành điều kiện bắt buộc, ưu tiên, loại trừ và phần cần làm rõ theo từng ngành hàng.
- Biểu diễn tiêu chí bằng thuộc tính, cấp sản phẩm/biến thể/giỏ, đơn vị và phép so sánh có biên rõ ràng.
- Kiểm chứng đồng thời cỡ, màu, thông số, giá và khả dụng trên đúng biến thể thay vì ghép bằng chứng từ các dòng khác nhau.
- Thiết kế kết quả tìm có lý do loại, nhãn dữ liệu chưa xác minh và đề xuất nới điều kiện do khách lựa chọn.
- Xác định các điểm kiểm tra lại giá, quyền ưu đãi, số lượng và hạn nhận khi tìm kiếm chuyển sang giao dịch.

Một yêu cầu như “giày chạy bộ nữ, chân bè, dưới một triệu rưỡi, nhận trước cuối tuần” chứa nhiều quyết định khác nhau. Có điều kiện xác định loại hàng, có điều kiện chọn biến thể, có ngân sách và có mong muốn giao hàng. Nếu biến toàn bộ câu này thành các từ khóa ngang nhau, cửa hàng có thể trả về đôi giày đúng màu nhưng sai cỡ, đôi giày có giá từ thấp nhưng biến thể cần mua vượt ngân sách, hoặc hàng còn trong danh mục nhưng không giao được tới khách.

Bài học này trình bày cách chuyển nhu cầu mua thành một bộ tiêu chí có nghĩa rõ ràng, phù hợp từng ngành hàng và có thể kiểm chứng trên kết quả tìm kiếm. Mục tiêu không phải suy đoán thay khách mà giúp khách thu hẹp lựa chọn đúng, hiểu lý do loại sản phẩm và biết điều gì còn cần xác nhận trước khi đặt hàng.

## 1. Đầu ra cần có: một bộ tiêu chí, không chỉ một chuỗi từ khóa

Trong thương mại điện tử, cùng một câu nói có thể tạo ra bốn nhóm đầu ra:

1. **Phạm vi tìm:** ngành hàng, loại sản phẩm, mục đích sử dụng và đối tượng phù hợp.
2. **Điều kiện bắt buộc:** sản phẩm hoặc biến thể phải đáp ứng để xuất hiện trong tập kết quả phù hợp.
3. **Ưu tiên xếp hạng:** đặc điểm làm kết quả được đưa lên trước nhưng không loại toàn bộ kết quả khác.
4. **Thông tin cần làm rõ hoặc kiểm tra muộn:** dữ kiện chưa đủ để diễn giải, hoặc chỉ có thể xác nhận khi biết địa chỉ, giỏ hàng và trạng thái đặt hàng thực tế.

Một bộ tiêu chí dùng được cần trả lời thêm: kiểm tra trên sản phẩm hay biến thể, dữ liệu lấy từ đâu, thiếu dữ liệu thì làm gì, và điều kiện có còn đúng ở thời điểm thanh toán hay không.

### 1.1. Phân biệt nhu cầu, cách diễn đạt và tiêu chí

| Tầng | Ví dụ | Ý nghĩa khi phân tích |
|---|---|---|
| Nhu cầu | Khách cần giày chạy đường nhựa, không ép ngang bàn chân | Kết quả sử dụng khách muốn đạt được |
| Cách diễn đạt | “Giày nữ chạy đường nhựa chân bè” | Câu nói có thể chứa từ địa phương, từ gần nghĩa hoặc thiếu số đo |
| Tiêu chí có thể kiểm tra | Ngành hàng giày chạy; bề mặt sử dụng đường nhựa; cỡ EU 38; bề rộng theo bảng cỡ của hãng được khách chọn | Điều kiện gắn với thuộc tính, biến thể và quy tắc đối chiếu cụ thể |
| Điều chưa được phép tự suy | Mọi đôi gắn nhãn “thoải mái” đều phù hợp chân bè | Không có cơ sở để biến lời quảng cáo thành điều kiện kỹ thuật |

Không phải mọi mong muốn đều đã có một thuộc tính đáng tin trong danh mục. “Đẹp”, “bền”, “pin trâu”, “mặc mát” cần được giữ như ưu tiên hoặc được hỏi rõ theo cách cửa hàng có thể hỗ trợ. Không tự quy đổi “pin trâu” thành một thời lượng cố định nếu thời lượng còn phụ thuộc điều kiện sử dụng và dữ liệu cửa hàng không có phép đo tương ứng.

### 1.2. Mẫu biểu diễn nghiệp vụ tối thiểu

Với mỗi tiêu chí, lưu được các trường sau ở mức yêu cầu nghiệp vụ:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Nguồn | Khách nói, khách bấm bộ lọc, hồ sơ đã được phép dùng, hay hệ thống đề xuất? |
| Thuộc tính | Giá, cỡ, dung tích, vật liệu, thương hiệu, tương thích hay khả năng giao? |
| Phép so sánh và giá trị | Bằng, thuộc tập, ít nhất, không vượt quá, trong khoảng hay loại trừ? |
| Đơn vị và hệ quy chiếu | VND, kg, ml, EU, cm; giá mỗi sản phẩm hay mỗi đơn vị đo? |
| Mức ràng buộc | Bắt buộc, ưu tiên, loại trừ hoặc chưa rõ? |
| Cấp áp dụng | Sản phẩm, biến thể, gói bán, dòng giỏ hay toàn giỏ? |
| Cách xử lý thiếu dữ liệu | Loại khỏi nhóm “đã xác nhận phù hợp”, giữ trong nhóm cần kiểm tra hay hỏi khách? |
| Điểm kiểm tra | Khi tìm kiếm, mở chi tiết, thêm giỏ, chốt giá hoặc chấp nhận đơn? |
| Diễn giải cho khách | Nhãn nào cho biết điều kiện đang được áp dụng và có thể sửa? |

Ví dụ “không quá 1.500.000đ cho một đôi, chưa tính vận chuyển” là tiêu chí ngân sách khác với “tổng thanh toán không quá 1.500.000đ”. Cả hai đều chứa cùng con số nhưng kiểm tra ở cấp khác nhau và có thể cho hai tập kết quả khác nhau.

## 2. Chọn đúng hệ thuộc tính cho từng ngành hàng

Một bộ lọc chung “màu, kích thước, thương hiệu, giá” không đủ cho mọi loại hàng. Trước khi trích tiêu chí, phải xác định nhánh ngành hàng có khả năng đáp ứng mục đích mua. Nếu câu nói phù hợp nhiều nhánh, cho khách chọn nhánh hoặc hiển thị các cách hiểu, không âm thầm chọn nhánh có nhiều hàng nhất.

### 2.1. Ma trận nhu cầu theo ngành hàng

Các giá trị trong bảng dưới đây là ví dụ thiết kế cho một cửa hàng giả định, không phải tiêu chuẩn dùng chung cho mọi hãng.

| Ngành hàng | Nhu cầu thường gặp | Thuộc tính cần có để tìm đúng | Điểm dễ hiểu sai |
|---|---|---|---|
| Thời trang, giày dép | Vừa người, đúng hoàn cảnh, màu và chất liệu mong muốn | Loại hàng, đối tượng sử dụng, hệ cỡ, số đo theo bảng hãng, màu, chất liệu, dáng, biến thể | Một cỡ giống nhau về nhãn chưa chắc cùng số đo giữa các hãng; cỡ và màu phải cùng tồn tại trên một biến thể |
| Điện tử | Đáp ứng công việc, dung lượng, kết nối, tương thích | Loại thiết bị, cấu hình, dung lượng, chuẩn kết nối, mã thiết bị tương thích, phiên bản, biến thể | Dung lượng lưu trữ khác bộ nhớ; “cắm vừa” chưa đủ để chứng minh mọi chức năng tương thích |
| Gia dụng | Phù hợp không gian và điều kiện lắp đặt | Kích thước bên ngoài, dung tích, công suất theo dữ liệu hãng, nguồn điện, điều kiện lắp đặt, phụ kiện kèm | Dung tích không thay cho kích thước hộc lắp; tổng kích thước kiện khác kích thước khi sử dụng |
| Thực phẩm đóng gói | Đúng thành phần, khẩu phần, khối lượng và hạn dùng | Thành phần công bố, nhãn chế độ ăn, chất gây dị ứng nếu có dữ liệu, khối lượng tịnh, quy cách bán, hạn dùng theo lô | “Không có dữ liệu” không đồng nghĩa “không chứa”; một gói và một thùng có thể có giá niêm yết khác bản chất |
| Nội thất | Vừa vị trí đặt, đúng vật liệu và hình thức giao | Dài/rộng/cao theo hướng xác định, vật liệu, màu, kiểu lắp, điều kiện vận chuyển | Đúng chiều dài nhưng không qua được lối vào; màu ảnh không đủ thay mã màu được đặt |
| Mỹ phẩm chăm sóc | Đúng loại sản phẩm, thành phần mong muốn và cách đóng gói | Nhóm sản phẩm, thành phần công bố, dung tích, sắc độ, quy cách | Từ khóa tiếp thị không chứng minh kết quả trên từng người; không suy từ việc thiếu thành phần trong bản ghi sang khẳng định không có |

Bộ tiêu chí được cấu hình theo loại hàng, không suy theo ý nghĩa của một từ đơn lẻ. “Size lớn” ở áo, tủ lạnh và thức ăn thú cưng không thể dùng chung một trường dữ liệu. Nếu khách tìm “loại 500”, cần ngành hàng và đơn vị trước khi áp dụng con số.

### 2.2. Thuộc tính phân loại, thông số và quyền mua

Cần tách ba lớp:

- **Phân loại và công dụng:** đây có phải loại hàng giải quyết nhu cầu không?
- **Đặc tính và biến thể:** phiên bản nào đáp ứng kích thước, cấu hình, màu hoặc quy cách?
- **Điều kiện thương mại:** khách này có được mua phiên bản đó, với số lượng và giá đang thấy, tại nơi nhận này không?

Một chiếc áo đúng chất liệu nhưng hết cỡ không nằm trong tập “có thể mua ngay” cho cỡ đã chọn. Tuy nhiên, nó có thể vẫn xuất hiện trong chế độ xem toàn danh mục, với nhãn hết cỡ rõ ràng. Quy tắc phải xác định chế độ tìm, không để hai cách hiểu trộn vào một danh sách gắn cùng nhãn “phù hợp”.

### 2.3. Hỏi làm rõ bằng lựa chọn có ích

Không hỏi lại mọi thông tin. Chỉ hỏi nếu thiếu dữ kiện làm thay đổi đáng kể kết quả hoặc gây khẳng định sai.

| Cách nói | Có thể xử lý ngay | Cần làm rõ nếu muốn dùng làm điều kiện bắt buộc |
|---|---|---|
| “Áo sơ mi trắng” | Ngành hàng và màu trắng | Hệ cỡ/số đo nếu khách cần vừa người; không đoán theo lịch sử của người khác |
| “Laptop dưới 20 triệu” | Ngân sách cho một máy theo giá đang được dùng trong tìm kiếm | Có bao gồm phụ kiện, dịch vụ hay không nếu khách nói ngân sách cho cả bộ |
| “Tủ vừa hộc 60cm” | Ghi nhận có ràng buộc lắp đặt | 60cm là chiều nào, kích thước sử dụng hay kích thước hộc; khoảng hở theo hướng dẫn sản phẩm |
| “Sữa không có thành phần X” | Điều kiện loại trừ X theo thành phần có dữ liệu | Chính xác thành phần nào; nếu liên quan dị ứng thì không hứa an toàn từ bộ lọc không đầy đủ |
| “Giao trước cuối tuần” | Giữ nhu cầu về hạn nhận | Địa chỉ, ngày cụ thể, giờ chốt nếu cửa hàng có; chưa đủ dữ liệu thì không gắn nhãn đã bảo đảm |

Nếu khách chưa muốn trả lời, vẫn cho họ tìm theo các tiêu chí đã rõ. Hiển thị phần chưa xác định để khách không hiểu nhầm rằng hệ thống đã kiểm tra toàn bộ nhu cầu.

## 3. Chuẩn hóa lời nói thành điều kiện mà không làm đổi ý khách

Chuẩn hóa giúp các cách viết gần nghĩa đi tới cùng tiêu chí, nhưng không được biến một mong muốn thành cam kết mạnh hơn.

### 3.1. Chuẩn hóa từ vựng và phạm vi

Ví dụ quy ước của cửa hàng:

- “Một triệu rưỡi”, “1,5 triệu” và “1.500.000đ” cùng được hiển thị lại thành 1.500.000đ.
- “Giày chạy road” và “giày chạy đường nhựa” dẫn tới cùng loại sử dụng nếu từ điển ngành hàng đã xác nhận cách dùng.
- “Không màu đỏ” là loại trừ đỏ, không phải tìm thêm các sản phẩm có chữ “đỏ”.
- “Áo khoác hoặc áo gió” là lựa chọn giữa hai nhánh có thể liên quan; không tự biến thành yêu cầu sản phẩm thuộc đồng thời cả hai nhánh.

Đối với từ chưa có ánh xạ chắc chắn, giữ lại trong phần tìm văn bản hoặc đề xuất cách hiểu. Một mã sản phẩm có dấu gạch, chữ và số không được sửa như lỗi chính tả thông thường nếu có khả năng là mã định danh.

### 3.2. Chuẩn hóa số, đơn vị và biên khoảng

Quy tắc biên phải rõ ngay từ đặc tả. Trong ví dụ của bài:

- “Không quá 1.500.000đ” nghĩa là giá nhỏ hơn hoặc bằng 1.500.000đ.
- “Dưới 1.500.000đ” nghĩa là nhỏ hơn 1.500.000đ.
- “Từ 500g trở lên” bao gồm 500g.
- “Khoảng một triệu” chưa có dung sai mặc định; cần quy ước hiển thị khoảng hoặc hỏi khách, không tự biến thành trần giá tuyệt đối.

Không so sánh hai trường chỉ vì cùng là số. 500ml không chuyển thành 500g nếu không có dữ liệu thích hợp. Với giá theo kg, dữ liệu phải cho biết khối lượng tịnh của đúng gói bán. Ví dụ 120.000đ cho gói 500g tương đương 240.000đ/kg về phép so sánh đơn giá, nhưng khách vẫn phải trả 120.000đ cho một gói, không thể mua một lượng bất kỳ chỉ vì đã hiển thị giá theo kg.

Khi làm tròn đơn giá để trình bày, quy tắc chọn kết quả vẫn cần dùng giá trị tính theo quy định chính xác, tránh một sản phẩm vượt trần lại lọt vào do làm tròn xuống. Nhãn giá phải nói rõ đang so sánh giá gói hay giá chuẩn hóa.

### 3.3. Tách yêu cầu, ưu tiên và điều cấm

Câu “ưu tiên xanh, bắt buộc cỡ 38, không da thật” được biểu diễn như sau:

| Tiêu chí | Loại | Hành vi |
|---|---|---|
| Cỡ EU 38 | Bắt buộc | Chỉ xác nhận phù hợp nếu có biến thể tương ứng |
| Không da thật | Loại trừ | Không đưa sản phẩm có chất liệu da thật vào tập phù hợp; dữ liệu thiếu cần được nêu là chưa xác minh |
| Màu xanh | Ưu tiên | Xếp màu xanh trước trong tập đã đạt các điều kiện bắt buộc |

Nếu khách sau đó bấm bộ lọc “chỉ màu xanh”, tiêu chí màu đổi thành bắt buộc. Hệ thống phải phản ánh thay đổi này trên nhãn đang lọc. Không dùng lịch sử ưu tiên để bỏ qua lựa chọn mới nhất của khách.

## 4. Kết hợp tiêu chí ở đúng cấp sản phẩm và biến thể

Đây là lỗi đặc biệt quan trọng đối với thương mại điện tử: một sản phẩm có nhiều biến thể nhưng không phải mọi tổ hợp thuộc tính đều có thật.

### 4.1. Cùng một biến thể phải thỏa các điều kiện liên quan

Giả sử sản phẩm Giày A có các biến thể:

| Biến thể | Màu | Cỡ EU | Bề rộng được công bố | Giá | Khả dụng để bán |
|---|---|---:|---|---:|---:|
| A-Đ-38 | Đen | 38 | Rộng | 1.400.000đ | 0 |
| A-X-38 | Xanh | 38 | Tiêu chuẩn | 1.350.000đ | 3 |
| A-Đ-39 | Đen | 39 | Rộng | 1.300.000đ | 2 |

Khách chọn “đen, EU 38, bề rộng Rộng, có thể mua ngay”. Sản phẩm A không có biến thể đáp ứng toàn bộ. Không được ghép màu đen từ dòng thứ ba, cỡ 38 từ dòng thứ hai và tồn dương từ bất kỳ dòng nào để kết luận phù hợp.

Một thẻ sản phẩm có thể đại diện nhiều biến thể, nhưng khi nó được đưa vào kết quả đã lọc thì cần chỉ ra ít nhất một biến thể làm bằng chứng. Khi khách mở chi tiết, nên chọn hoặc làm nổi bật đúng biến thể đáp ứng; không mặc định sang biến thể rẻ nhất nhưng sai yêu cầu.

### 4.2. AND, OR và loại trừ

Một quy ước dễ giải thích cho người dùng là:

- Các nhóm khác nhau kết hợp bằng **AND**: cỡ 38 **và** đường nhựa **và** không quá trần giá.
- Các giá trị chọn trong cùng một nhóm thường kết hợp bằng **OR**: đen **hoặc** xanh.
- Điều kiện loại trừ được áp dụng riêng: không có chất liệu bị loại trừ theo dữ liệu đủ tin cậy.

Đây là quy ước cần công bố cho đúng bộ lọc, không phải luật bất biến. Với “phải có cả kết nối A và B”, hai tính năng trên cùng thiết bị là AND dù thuộc cùng nhóm kết nối. Với combo gồm áo và quần, yêu cầu cần được đánh giá trên từng thành phần của gói chứ không áp dụng phép ghép biến thể của một chiếc áo.

### 4.3. Tiêu chí đối với số lượng

“Có hàng” không đủ nếu khách muốn ba chiếc. Bộ tiêu chí cần biết số lượng yêu cầu khi khách đã nêu. Một biến thể có một đơn vị khả dụng không thể được gắn nhãn “đáp ứng đơn ba chiếc” nếu cửa hàng không cho giao thiếu hoặc đặt trước.

Nếu cho phép đặt trước, phân biệt:

- Số lượng có thể giao theo tồn hiện có.
- Số lượng đặt trước và mốc dự kiến riêng.
- Khách có chấp nhận tách giao hay không.

Không cộng tồn của các kho không thể phục vụ địa chỉ nhận để tạo lời hứa giao ngay. Việc tìm kiếm có thể dựa trên ảnh chụp khả dụng gần nhất, nhưng quyền giữ số lượng chỉ được xác lập tại điểm nhận giữ tồn được quy định, không phát sinh khi khách nhìn thấy kết quả.

## 5. Giá nào được dùng để kiểm tra ngân sách?

Ngân sách là tiêu chí thường được khách coi là tuyệt đối nhưng dễ bị cửa hàng diễn giải sai nhất. Cần xác định rõ căn cứ giá.

### 5.1. Phân biệt bốn mức giá

| Mức giá | Dùng khi nào | Không nên suy ra |
|---|---|---|
| Giá niêm yết hoặc giá bán công khai hiện hành | Khách chưa đủ ngữ cảnh để tính quyền lợi riêng | Mọi khách đều nhận được giá hội viên hoặc mã giảm |
| Giá của đúng biến thể | Tìm theo cỡ, màu, cấu hình cụ thể | Giá “từ” của sản phẩm là giá của biến thể đã chọn |
| Giá đủ điều kiện ưu đãi | Đã xác nhận khách, mã, điều kiện và thời hạn thích hợp | Mã còn lượt hoặc còn hiệu lực mãi đến lúc đặt hàng |
| Tổng phải thanh toán của giỏ | Đã biết dòng hàng, số lượng, ưu đãi, phí và các khoản áp dụng | Giá một món luôn bao gồm vận chuyển và mọi chi phí của đơn |

Nếu khách hỏi “máy dưới 20 triệu” và cửa hàng quy định bộ lọc là giá hàng cho một máy, nhãn bộ lọc cần nói điều đó. Nếu khách hỏi “cả đơn không quá 20 triệu”, tìm kiếm có thể sàng lọc sơ bộ theo giá hàng nhưng phải nêu cần tính lại toàn giỏ; không khẳng định đáp ứng ngân sách tổng khi chưa biết phí giao và những món còn lại.

### 5.2. Giá khuyến mãi không được tính bằng quyền lợi giả định

Ví dụ biến thể B có giá 1.600.000đ. Mã giảm 100.000đ chỉ áp dụng với đơn đủ 2.000.000đ và còn lượt sử dụng. Với khách đang tìm một đôi giày duy nhất, không hiển thị B là “trong ngân sách 1.500.000đ” chỉ vì mã tồn tại. Thêm món để đạt ngưỡng có thể làm tổng chi cao hơn nhu cầu gốc; đó phải là một lựa chọn riêng, không phải cách âm thầm vượt tiêu chí.

Nếu có giá riêng cho hội viên nhưng khách chưa được xác minh quyền hưởng, giá đó có thể được ghi là điều kiện tham khảo kèm nhãn. Không sử dụng nó làm bằng chứng đã đạt điều kiện giá bắt buộc.

### 5.3. Giá tìm kiếm và cam kết thanh toán

Tại thời điểm tìm, giá có thể được chụp theo dữ liệu gần nhất. Khi khách thêm giỏ hoặc chốt đơn, cần kiểm tra lại giá và quyền ưu đãi theo chính sách cửa hàng. Nếu giá đổi từ 1.450.000đ thành 1.520.000đ, hệ thống phải làm rõ việc vượt ngân sách đã đặt, yêu cầu khách quyết định tiếp tục hay bỏ dòng; không tự thu theo giá mới vì khách đã bấm kết quả trước đó.

Nếu hoàn một phần về sau, khoản hoàn cần dựa trên số tiền đã xác nhận và cách phân bổ ở dòng đơn, không tính lại từ giá tìm kiếm hiện tại. Tiêu chí tìm kiếm giúp chọn hàng, không thay thế hồ sơ giá và quyền lợi tại lúc giao dịch được chấp nhận.

## 6. Địa chỉ, thời hạn và khả năng mua là tiêu chí có ngữ cảnh

“Nhận trước thứ Sáu” không chỉ là thuộc tính của sản phẩm. Nó phụ thuộc nơi nhận, thời điểm đặt, kho phục vụ, phương thức vận chuyển và điều kiện xử lý của cửa hàng.

### 6.1. Tách khả năng đánh giá khỏi lời hứa

Trước khi có địa chỉ đủ mức cần thiết, có thể hiển thị “cần nhập nơi nhận để kiểm tra”. Khi có dữ liệu, cần phân biệt:

- **Ước tính giao:** mốc dự kiến theo dữ liệu hiện có, có điều kiện.
- **Lựa chọn giao đáp ứng hạn:** phương án được phép chọn nếu đặt trong điều kiện hiển thị.
- **Cam kết đã xác nhận:** chỉ hình thành theo quy định sau khi đơn và dịch vụ được chấp nhận.

Không biến mốc ước tính thành bảo đảm chỉ vì khách đang dùng bộ lọc “nhận trước ngày X”. Nhãn và tiêu chí nghiệm thu phải dùng cùng mức chắc chắn.

### 6.2. Không gắn tiêu chí ngầm không được xác nhận

Nếu vị trí được suy từ một địa chỉ cũ, hiển thị nơi nhận đang dùng và cho sửa. Địa chỉ mới có thể làm đổi tập kho, phí và thời hạn. Không tiếp tục dùng kết quả được tính cho địa chỉ trước rồi ghi “giao được” cho địa chỉ mới.

Thời gian tương đối cần được chuyển sang ngày cụ thể trong giao diện. “Cuối tuần này” không giống nhau nếu khách quay lại giỏ vào tuần sau. Lưu ý định dạng ngày và múi giờ của cửa hàng khi thời điểm chốt giao có tác động tới kết quả; chỉ nêu điều kiện giờ chốt thực sự có trong chính sách, không tự bịa một giờ áp dụng cho mọi ngành hàng.

### 6.3. Kiểm tra lại tại các điểm làm thay đổi quyền lợi

| Điểm | Điều cần kiểm tra lại | Hành vi nếu không còn đạt |
|---|---|---|
| Thay địa chỉ khi tìm | Phạm vi giao, khả dụng theo nơi nhận, ước tính | Tính lại và chỉ rõ tiêu chí nào thay đổi |
| Đổi biến thể hoặc số lượng | Cỡ/màu, giá và khả dụng của đúng dòng | Không giữ nhãn phù hợp từ biến thể cũ |
| Thêm vào giỏ | Quyền mua và điều kiện thương mại hiện hành | Báo thiếu điều kiện hoặc thay đổi; không giữ tồn nếu nghiệp vụ chưa tới điểm giữ |
| Chấp nhận đơn | Giá, ưu đãi, số lượng giữ và phương thức giao | Chỉ xác nhận sau khi các kiểm tra bắt buộc đạt |
| Gửi lại yêu cầu đặt | Kết quả giao dịch cũ và nội dung tương ứng | Không tạo thêm giữ tồn hoặc thu tiền cho cùng yêu cầu đã chấp nhận |

Khi hai khách cùng nhìn thấy chiếc cuối, cả hai có thể có kết quả tìm hợp lệ tại thời điểm xem. Điều kiện nghiệm thu không phải bắt công cụ tìm kiếm giữ hàng cho người xem đầu tiên. Điều kiện đúng là tại điểm chấp nhận giữ tồn, không cấp cùng một đơn vị cho hai đơn; khách mất quyền mua phải nhận thông báo rõ, không bị thu tiền cho một đơn chưa được chấp nhận theo luồng thiết kế.

## 7. Luồng chuyển nhu cầu thành tiêu chí

```mermaid
flowchart TD
    A["Nhận nhu cầu mua và ngữ cảnh được phép dùng"] --> B["Xác định ngành hàng và cách hiểu"]
    B --> C{"Có mơ hồ làm thay đổi điều kiện bắt buộc?"}
    C -->|"Có"| D["Đưa lựa chọn làm rõ; giữ phần đã biết"]
    D --> E["Khách xác nhận hoặc tiếp tục với tiêu chí chưa đủ"]
    C -->|"Không"| F["Chuẩn hóa thuộc tính, đơn vị và biên so sánh"]
    E --> F
    F --> G["Tách bắt buộc, ưu tiên và loại trừ"]
    G --> H["Gắn tiêu chí với sản phẩm, biến thể hoặc giỏ"]
    H --> I["Lọc theo dữ liệu và ngữ cảnh hiện có"]
    I --> J{"Có kết quả đáp ứng phần bắt buộc đã xác minh?"}
    J -->|"Có"| K["Xếp hạng theo ưu tiên; hiển thị lý do và điều chưa kiểm tra"]
    J -->|"Không"| L["Giải thích điểm nghẽn; đề xuất thay đổi có sự chọn của khách"]
    K --> M["Kiểm tra lại giá, tồn và giao tại điểm giao dịch"]
    L --> N["Khách chọn sửa tiêu chí hoặc dừng"]
    N --> F
```

Luồng này không đòi hỏi khách phải trả lời mọi câu hỏi mới được tìm. Nếu ngữ cảnh giao hàng còn thiếu, hệ thống vẫn có thể trả nhóm sản phẩm đúng thuộc tính, nhưng không gắn nhãn đã đáp ứng hạn nhận. Việc tách “đạt phần đã xác minh” và “đạt toàn bộ nhu cầu” phải rõ ở thông điệp kết quả.

## 8. Sản phẩm mẫu: tìm giày với ngân sách và hạn nhận

### 8.1. Dữ kiện đầu vào

Một cửa hàng giả định cho phép tìm giày theo loại sử dụng, hệ cỡ EU, bề rộng do hãng công bố, màu và giá từng biến thể. Cửa hàng không tự quy đổi “chân bè” sang bề rộng nếu khách chưa chọn bảng cỡ thích hợp. Tồn trong bảng là khả dụng để bán cho nơi nhận đang chọn, không phải tổng tồn vật lý.

Khách nói: “Tìm giày chạy đường nhựa cho nữ, cỡ 38, chân bè, ưu tiên đen, một đôi không quá 1.500.000đ tiền hàng. Nhận ở địa chỉ D trước hoặc trong ngày 20/08/2027.” Sau một câu hỏi làm rõ, khách xác nhận cỡ **EU 38** và chọn bề rộng **Rộng** theo bảng cỡ của hãng. Khách chưa yêu cầu phí giao nằm trong trần 1.500.000đ. Ngày đánh giá là 17/08/2027 theo giờ cửa hàng; các mốc giao dưới đây là ước tính được trả về cho địa chỉ D, không phải bảo đảm đã nhận đơn.

| Biến thể | Phù hợp đường nhựa và nhóm nữ | Cỡ | Bề rộng | Màu | Giá công khai | Tồn khả dụng | Giao dự kiến tới D |
|---|---|---|---|---|---:|---:|---|
| P1 | Có | EU 38 | Rộng | Đen | 1.450.000đ | 1 | 19/08/2027 |
| P2 | Có | EU 38 | Rộng | Xanh | 1.400.000đ | 4 | 20/08/2027 |
| P3 | Có | EU 38 | Tiêu chuẩn | Đen | 1.350.000đ | 3 | 19/08/2027 |
| P4 | Có | EU 39 | Rộng | Đen | 1.300.000đ | 2 | 19/08/2027 |
| P5 | Có | EU 38 | Rộng | Đen | 1.550.000đ | 5 | 19/08/2027 |
| P6 | Có | EU 38 | Rộng | Đen | 1.420.000đ | 2 | 22/08/2027 |
| P7 | Có | EU 38 | Chưa có dữ liệu | Đen | 1.390.000đ | 2 | 19/08/2027 |

Mã M100 giảm 100.000đ chỉ dùng cho giỏ tiền hàng ít nhất 2.000.000đ; khách đang mua đúng một đôi và chưa chọn thêm hàng. Không có giá riêng đã được xác minh khác. Cửa hàng cho phép lọc theo ước tính giao nhưng phải hiển thị điều kiện của ước tính và kiểm tra lại khi chốt đơn.

### 8.2. Bộ tiêu chí sau khi xác nhận

| Mã | Nội dung | Mức | Cấp và căn cứ |
|---|---|---|---|
| C1 | Giày chạy đường nhựa, nhóm sử dụng nữ | Bắt buộc | Phân loại và công dụng của sản phẩm |
| C2 | EU 38 | Bắt buộc | Biến thể; không đổi sang cỡ của hệ khác |
| C3 | Bề rộng Rộng | Bắt buộc | Biến thể và bảng cỡ hãng khách đã chọn |
| C4 | Giá hàng cho một đôi ≤ 1.500.000đ | Bắt buộc | Giá của đúng biến thể; chưa tính phí giao |
| C5 | Có ít nhất một đôi khả dụng cho D | Bắt buộc cho chế độ mua ngay | Khả dụng theo biến thể và nơi nhận |
| C6 | Ước tính nhận không muộn hơn 20/08/2027 | Bắt buộc trong tập đang lọc theo ước tính | Kết quả tính giao cho D; không chuyển thành bảo đảm |
| C7 | Đen | Ưu tiên | Xếp hạng sau khi thỏa C1–C6 |

### 8.3. Kết quả và lý do

P1 và P2 thuộc tập kết quả đạt các điều kiện đã kiểm tra. P1 xếp trước P2 vì màu đen là ưu tiên. P2 không bị loại chỉ vì xanh; khách chưa chọn “chỉ đen”.

- P3 bị loại do bề rộng không đúng.
- P4 bị loại do sai cỡ.
- P5 vượt ngân sách. M100 không làm P5 thành 1.450.000đ trong ca này vì giỏ một đôi 1.550.000đ chưa đạt ngưỡng mã.
- P6 không đạt ước tính thời hạn đang lọc.
- P7 không đủ dữ liệu để xác nhận C3. Có thể đặt trong nhóm “cần kiểm tra bề rộng” nếu thiết kế có nhóm đó, nhưng không trộn vào danh sách đã khẳng định phù hợp.

Thông điệp hữu ích trên kết quả là: “2 biến thể phù hợp với tiêu chí đã kiểm tra. Ưu tiên màu đen. Giá chưa gồm phí giao; mốc giao là ước tính tới D và sẽ được kiểm tra lại khi đặt.” Thông điệp “2 đôi chắc chắn vừa chân và chắc chắn nhận trước ngày 20” là quá mức dữ liệu cho phép.

### 8.4. Diễn biến khi điều kiện thay đổi

Khách A và khách B cùng xem P1 khi còn một đôi. Tìm kiếm không giữ tồn cho ai. Yêu cầu đặt hàng của A được chấp nhận trước yêu cầu của B và giữ được một đôi theo luồng đặt hàng. Khi B gửi yêu cầu, kiểm tra cuối xác định P1 không còn đủ khả dụng; B được đề xuất P2 vì vẫn đúng cỡ, bề rộng, ngân sách và hạn ước tính. B phải chọn P2, không tự thay dòng đen bằng dòng xanh chỉ vì màu là ưu tiên.

Nếu A gửi lại đúng yêu cầu đã được chấp nhận do mạng chậm, hệ thống trả lại kết quả của yêu cầu đó; không giữ đôi thứ hai hoặc thu thêm tiền. Nếu khách thay sang hai đôi, đó là thay đổi nội dung cần kiểm tra lại, không thể dùng kết quả một đôi làm bằng chứng đã đủ tồn.

Nếu P1 tăng giá trước khi đơn được xác nhận, cửa hàng cần báo giá mới và việc có vượt C4 hay không. Sau khi đã có đơn xác nhận theo chính sách, nghĩa vụ tiền được xử lý theo hồ sơ đơn, không âm thầm đổi số tiền vì bộ tìm kiếm đã cập nhật.

### 8.5. Vì sao thiết kế như vậy?

1. **Tách màu ưu tiên khỏi cỡ bắt buộc** giữ được P2 là lựa chọn hợp lệ, nhưng không làm khách hiểu nhầm hệ thống được phép thay hàng trong giỏ.
2. **Giá theo biến thể và quyền mã thực tế** ngăn việc dùng giá “từ” hoặc ưu đãi chưa đạt điều kiện để lọt ngân sách.
3. **Dữ liệu thiếu là trạng thái riêng** tránh biến P7 thành lời khẳng định vừa chân mà cửa hàng chưa kiểm tra được.
4. **Khả dụng tại tìm và quyền giữ tại đặt tách nhau** giải thích được cuộc đua mua chiếc cuối mà không tạo kỳ vọng mọi lượt xem đều đã giữ hàng.

### 8.6. Gói đầu ra và các chuyển tiếp nghiệm thu

Bộ bàn giao của ca này gồm bảng C1–C7, tập kết quả có bằng chứng **P1 rồi P2**, lý do loại P3–P7 và thông điệp ở mục 8.3. Khi mở P1, thẻ chi tiết phải chỉ đúng EU 38, bề rộng Rộng, giá tiền hàng 1.450.000đ, nơi nhận D và ước tính 19/08/2027; không chỉ mở sản phẩm cha ở một biến thể rẻ hơn. Bộ quy tắc này đi cùng bảng chuyển tiếp dưới đây để nhóm phát triển và kiểm thử không suy rằng một kết quả tìm đã là đơn hàng.

| Mã | Cho trước | Khi | Đầu ra và bất biến cần quan sát |
|---|---|---|---|
| T1 | C1–C7 đã xác nhận, dữ liệu đúng bảng 8.1 | Khách tìm một đôi | Trả P1 rồi P2; P5 không được hưởng M100; không phát sinh đơn, khoản thu hoặc giữ tồn |
| T2 | P1 còn một đôi; Q1 của A yêu cầu đúng một P1 | Q1 được chấp nhận tại điểm giữ tồn trước yêu cầu của B | Một dòng D1–P1 và một đơn vị được giữ cho A; giá tiền hàng xác nhận 1.450.000đ, M100 không áp dụng; chưa gọi là đã thu nếu chưa có kết quả thanh toán |
| T3 | D1 đã được chấp nhận cho Q1 | Q1 cùng nội dung được gửi lại | Trả D1 và trạng thái thực; không tạo dòng, giữ tồn hay khoản thu mới. Nếu dùng Q1 với hai đôi, trả xung đột nội dung thay vì tăng giữ |
| T4 | P1 đã dành cho D1; B vẫn thấy dữ liệu tìm cũ | B đặt P1 | Không chấp nhận thêm một P1; giải thích hết khả dụng, đề xuất P2 nhưng không thay giỏ hay thu tiền cho P2 khi B chưa chọn |
| T5 | P1 hiển thị 1.450.000đ nhưng giá hiện hành là 1.520.000đ trước khi chấp nhận giá | Khách tiếp tục với C4 cũ | Báo vượt trần, để khách sửa ngân sách hoặc bỏ dòng; không dùng lượt xem cũ làm chấp thuận thu giá mới |
| T6 | B chuyển nơi nhận từ D sang E, chưa có ước tính cho E | Tính lại kết quả | Bỏ nhãn đã kiểm tra hạn giao cho D; giữ phần thuộc tính còn đúng, ghi chưa xác minh hạn nhận tại E, chỉ khẳng định lại sau khi đủ dữ liệu |

T2–T4 dùng thứ tự quyết định ở điểm giữ tồn làm bằng chứng; thời điểm trình duyệt hiển thị kết quả không phân xử quyền mua. Đây là nhánh ngoại lệ của tìm kiếm sang đặt hàng, không yêu cầu công cụ tìm kiếm tự khóa hàng cho mọi lượt xem.

## 9. Khi không có kết quả: giải thích thay vì âm thầm nới điều kiện

Nếu tập kết quả rỗng, cần xác định tiêu chí nào đang làm hẹp tập và điều gì có thể thay đổi với sự lựa chọn của khách. Không đổi từ “không quá 1.500.000đ” thành 1.700.000đ rồi vẫn ghi đang lọc theo ngân sách cũ.

### 9.1. Phân loại nguyên nhân

| Nguyên nhân | Cách giải thích | Hành động có thể đề xuất |
|---|---|---|
| Không có thuộc tính phù hợp | Không có biến thể EU 38 bề rộng Rộng trong danh mục hiện có | Xem nhóm gần kề hoặc thay tiêu chí do khách chọn; không gợi cỡ khác là tương đương |
| Có hàng phù hợp nhưng hết khả dụng | Đúng biến thể hiện chưa mua ngay được | Xem chế độ báo hàng/đặt trước nếu cửa hàng hỗ trợ, kèm điều kiện riêng |
| Giá vượt ngân sách | Các biến thể còn lại đều cao hơn trần | Đề xuất khách sửa trần; không tự áp dụng mã chưa đủ quyền |
| Không đạt hạn giao | Có hàng nhưng ước tính sau ngày yêu cầu | Khách chọn ngày khác hoặc nơi nhận khác; không tự đổi địa chỉ |
| Không đủ dữ liệu | Chưa xác minh bề rộng/thành phần/tương thích | Cho kiểm tra thông tin hoặc giữ tiêu chí chưa xác định, không gắn nhãn đã đạt |
| Tiêu chí mâu thuẫn | Khách chọn đồng thời “chỉ đen” và “không đen” | Nêu mâu thuẫn và để khách sửa trước khi kết luận cửa hàng hết hàng |

Một đề xuất nới điều kiện phải cho thấy điều gì sẽ đổi và kết quả mới thuộc nhóm nào. Ví dụ “Nếu bỏ điều kiện nhận trước 20/08, có thêm P6 dự kiến 22/08” là rõ; “Có sản phẩm phù hợp khác” rồi đưa P6 vào mà không nêu trễ hạn là không rõ.

### 9.2. Không dùng độ phổ biến để vượt ràng buộc

Điểm bán chạy, đánh giá cao hoặc biên lợi nhuận không được đẩy một sản phẩm sai cỡ, thiếu dữ liệu loại trừ hoặc vượt ngân sách vào tập đã xác nhận phù hợp. Chúng chỉ có thể tác động xếp hạng trong tập hợp lệ, hoặc xuất hiện ở khu gợi ý riêng ghi đúng tiêu chí đang không đáp ứng.

Đối với loại trừ liên quan sức khỏe, bộ lọc sản phẩm không thay cho kiểm tra nhãn và lời khuyên phù hợp. Nếu dữ liệu thành phần không đầy đủ, câu trả lời nghiệp vụ phải thể hiện chưa xác minh thay vì khẳng định “an toàn”. Đây là giới hạn của dữ liệu, không phải lý do để tự bỏ điều kiện của khách.

## 10. Tiêu chí nghiệm thu có thể quan sát

Các trường hợp dưới đây kiểm tra ý nghĩa nghiệp vụ, không quy định công nghệ tìm kiếm cụ thể.

| Mã | Cho trước | Khi | Kết quả mong đợi |
|---|---|---|---|
| AC01 | Câu có “không quá 1.500.000đ” và giá đúng biến thể bằng 1.500.000đ | Lọc giá tiền hàng | Biến thể không bị loại bởi biên giá; nhãn hiển thị ≤ 1.500.000đ |
| AC02 | Câu có “dưới 1.500.000đ” và giá bằng 1.500.000đ | Lọc theo phép so sánh đã xác định | Biến thể bị loại; không đổi “dưới” thành “không quá” |
| AC03 | Một sản phẩm có cỡ 38 màu xanh, cỡ 39 màu đen; không có cỡ 38 màu đen | Khách chọn cỡ 38 và chỉ đen | Không kết luận sản phẩm có biến thể phù hợp bằng cách ghép hai dòng |
| AC04 | Cỡ 38 là bắt buộc, đen là ưu tiên; biến thể xanh đạt mọi điều kiện bắt buộc | Xếp kết quả | Biến thể xanh vẫn nằm trong tập hợp lệ và xếp sau đen theo quy tắc ưu tiên |
| AC05 | Giá 1.550.000đ, mã giảm 100.000đ cần giỏ 2.000.000đ; khách mua một đôi | Kiểm tra trần 1.500.000đ | Không tính giá sau mã chưa đủ điều kiện làm căn cứ lọt trần |
| AC06 | Tiêu chí bắt buộc bề rộng Rộng; bản ghi không có bề rộng | Lọc kết quả đã xác minh | Không khẳng định bản ghi đạt; nếu hiển thị ở nhóm cần kiểm tra phải có nhãn tách biệt |
| AC07 | Khách muốn ba chiếc, nơi nhận chỉ có một chiếc khả dụng | Tìm trong chế độ mua ngay đủ số lượng | Không gắn nhãn đủ ba; không cộng hàng ở kho không phục vụ nơi nhận |
| AC08 | Ngày giao đang tính cho D; khách đổi sang E | Cập nhật nơi nhận | Tính lại khả dụng, phí và ước tính liên quan; không giữ lời giải thích của D cho E |
| AC09 | Không đủ địa chỉ để tính giao | Khách yêu cầu nhận trước một ngày | Vẫn cho tìm phần đã rõ nhưng ghi chưa kiểm tra hạn nhận; không gắn nhãn giao bảo đảm |
| AC10 | P1 chỉ còn một đôi và hai khách cùng thấy kết quả | Hai yêu cầu cùng tranh giữ tồn | Tối đa một yêu cầu được cấp đôi đó; kết quả tìm không được coi là cam kết giữ |
| AC11 | Một yêu cầu đặt đã được chấp nhận | Nhận lại cùng yêu cầu và cùng nội dung | Trả kết quả cũ, không tăng số lượng giữ hoặc thu tiền lần nữa |
| AC12 | Tập rỗng do trần giá và ngày nhận | Hiển thị phương án nới điều kiện | Nêu điều kiện được đề xuất thay đổi; chỉ áp dụng sau lựa chọn của khách |
| AC13 | Khách thay từ ưu tiên đen sang chỉ đen | Tính lại tiêu chí | Màu đen chuyển thành bắt buộc và kết quả được lọc lại, nhãn cũ không còn gây hiểu sai |
| AC14 | Giá tìm kiếm 1.450.000đ tăng thành 1.520.000đ trước điểm xác nhận giá | Khách tiếp tục đặt với trần 1.500.000đ | Báo giá và việc vượt trần, yêu cầu quyết định phù hợp; không tự thu giá mới |

## Lỗi thường gặp và cách sửa

- **Dùng mọi từ như từ khóa ngang hàng.** Hậu quả là mã, cỡ và phủ định không có sức ràng buộc. Cách sửa là trích các tiêu chí có loại và giữ phần chưa hiểu rõ thay vì tự bỏ đi.
- **Dùng một hệ thuộc tính cho mọi ngành hàng.** “Kích thước lớn” trở thành nhãn mơ hồ. Cách sửa là chọn sơ đồ thuộc tính theo ngành hàng và nêu đơn vị, hướng đo, cấp áp dụng.
- **Ghép thuộc tính từ nhiều biến thể.** Khách thấy kết quả nhưng không chọn mua được phiên bản đã tìm. Cách sửa là yêu cầu một biến thể cụ thể làm bằng chứng đồng thời cho các điều kiện liên quan.
- **Lọc bằng giá thấp nhất toàn sản phẩm.** Cỡ hoặc cấu hình cần mua có thể đắt hơn. Cách sửa là lấy giá của biến thể đáp ứng và chỉ rõ phí nào chưa tính.
- **Lấy mã giảm giả định làm giá chắc chắn.** Khách vào giỏ mới phát hiện vượt ngân sách. Cách sửa là xác minh quyền dùng, ngưỡng và phạm vi, không cộng lợi ích mà khách chưa có.
- **Coi thiếu dữ liệu là đã đạt điều kiện loại trừ.** Khách nhận lời khẳng định sai về thành phần, vật liệu hoặc tương thích dù cửa hàng chưa có bằng chứng; khoảng trống nhập liệu bị hiểu thành không chứa yếu tố bị loại. Cách sửa là trạng thái chưa xác minh với cách hiển thị riêng.
- **Đồng nhất kết quả tìm với quyền giữ hàng.** Cửa hàng hứa chiếc cuối cho nhiều người. Cách sửa là xác định điểm giữ tồn và kiểm tra lại trước khi chấp nhận đơn.
- **Tự nới tiêu chí để tránh danh sách rỗng.** Sản phẩm nhìn có vẻ hợp nhưng sai hạn nhận hoặc ngân sách. Cách sửa là giải thích điểm nghẽn và để khách chọn thay đổi.

## Bài thực hành

### Bài 1. Tách tiêu chí cho đồ gia dụng

Khách nói: “Tìm lò vi sóng không quá 3.000.000đ tiền hàng, đặt trên kệ rộng 55cm, ưu tiên trắng, giao tới địa chỉ H trong ba ngày.” Cửa hàng có trường kích thước thiết bị và hướng dẫn khoảng hở theo từng sản phẩm, nhưng chưa biết chiều sâu và chiều cao kệ. Khách chưa chọn sản phẩm cụ thể, chưa cung cấp ngày bắt đầu tính ba ngày.

Yêu cầu: phân loại các tiêu chí đã rõ; nêu những điều phải hỏi trước khi khẳng định vừa vị trí đặt và đạt hạn nhận; cho biết điều kiện nào chưa được dùng để xác nhận kết quả phù hợp hoàn toàn.

<details>
<summary>Hướng tự đối chiếu bài 1</summary>

- Loại hàng lò vi sóng và giá tiền hàng ≤ 3.000.000đ là phần đã rõ; trắng mới là ưu tiên.
- Chiều rộng kệ 55cm không đủ kết luận máy đặt vừa: cần kích thước theo các hướng có liên quan và yêu cầu khoảng hở của sản phẩm đang xét. Không chỉ chọn máy rộng dưới 55cm rồi khẳng định phù hợp lắp đặt.
- Cần làm rõ thời điểm bắt đầu và hạn ngày cụ thể, cùng dữ liệu địa chỉ đủ để tính giao. Có thể tìm sản phẩm sơ bộ nhưng phải ghi chưa xác nhận bố trí và hạn nhận.
- Không tự biến “giao trong ba ngày” thành cam kết khi chỉ có ước tính; không đưa phí giao vào trần tiền hàng trừ khi khách thay yêu cầu.

</details>

### Bài 2. Kiểm tra gói bán và ngân sách

Khách muốn mua đúng hai gói ngũ cốc, mỗi gói ít nhất 400g, tổng tiền hàng không quá 180.000đ, ưu tiên đơn giá mỗi kg thấp. Không có mã giảm, phí hay thuế tách riêng trong bài. A là gói 500g giá 85.000đ; B là gói 350g giá 60.000đ; C là gói 400g giá 92.000đ. Mọi mặt hàng còn đủ hai gói và không có tiêu chí thành phần khác.

Yêu cầu: xác định mặt hàng đạt; tính đơn giá chuẩn hóa từng mặt hàng và giải thích vì sao không thể chỉ xếp theo đơn giá rồi chọn bất kỳ kết quả đầu tiên nào.

<details>
<summary>Hướng tự đối chiếu bài 2</summary>

- A: 500g/gói đạt khối lượng; hai gói là 170.000đ, đạt ngân sách; đơn giá 170.000đ/kg.
- B: đơn giá khoảng 171.428,57đ/kg và hai gói 120.000đ, nhưng mỗi gói chỉ 350g nên không đạt điều kiện khối lượng. Không cộng hai gói để nói mỗi gói đã đủ 400g.
- C: đơn giá 230.000đ/kg; mỗi gói 400g đạt, nhưng hai gói 184.000đ vượt ngân sách.
- Chỉ A đạt tất cả điều kiện bắt buộc. Ưu tiên đơn giá được áp dụng sau bước kiểm tra khối lượng và tổng tiền hàng, không thay chúng. Khi hiển thị đơn giá làm tròn, vẫn giữ kết quả tính ngân sách theo giá gói thực trả.

</details>

### Bài 3. Biến thể, ưu đãi và cuộc đua tồn cuối

Khách chọn một chiếc áo màu đen cỡ M, ngân sách tiền hàng ≤ 600.000đ. Cửa hàng có X-đen-M giá 620.000đ còn một chiếc; X-xanh-M giá 550.000đ còn năm chiếc; X-đen-L giá 580.000đ còn bốn chiếc. Mã giảm 50.000đ chỉ áp dụng khi giỏ đạt 800.000đ; khách không có món khác. Màu đen và cỡ M đều là bắt buộc.

Yêu cầu: xác định có kết quả đạt hay không; viết thông điệp gợi ý hợp lệ. Sau đó giả sử khách chủ động nâng trần lên 650.000đ và hai người cùng đặt chiếc X-đen-M cuối, nêu kết quả nghiệp vụ phải được bảo vệ và cách xử lý yêu cầu gửi lại.

<details>
<summary>Hướng tự đối chiếu bài 3</summary>

- Ban đầu không có biến thể đạt tất cả: đen-M vượt trần, xanh-M sai màu, đen-L sai cỡ. Không ghép màu đen với M từ hai dòng khác nhau; mã giảm chưa đủ ngưỡng không làm đen-M thành 570.000đ.
- Có thể nói: “Chưa có áo đen cỡ M trong trần 600.000đ. Có một biến thể đen M giá 620.000đ; bạn có muốn nâng trần lên mức này không?” Hoặc đề xuất khách xem màu khác bằng một thay đổi riêng. Không tự thay trong giỏ.
- Sau khi khách nâng trần, X-đen-M là kết quả có thể xem xét. Hai lượt xem không tạo hai quyền giữ chiếc cuối. Tối đa một yêu cầu được chấp nhận giữ tồn; người còn lại nhận kết quả không còn đủ hàng và có thể tự chọn phương án khác.
- Cùng yêu cầu đã chấp nhận được gửi lại phải trả cùng kết quả, không tạo thêm đơn hoặc giữ thêm chiếc. Nếu số lượng đổi, cần phát hiện nội dung khác thay vì coi đó là lần gửi lại không đổi.

</details>

### Bài 4. Thiết kế tiêu chí và giữ đúng quyền lợi khi giao dịch đổi trạng thái

Khách cần đúng **hai ghế trắng**, mỗi ghế rộng không quá **50cm**, giá tiền hàng mỗi ghế không quá **900.000đ**, nhận tại E không muộn hơn **25/09/2027**. Trắng là bắt buộc, không phải ưu tiên. Dữ liệu sau đã được kiểm tra cho E: W trắng, rộng 48cm, giá 900.000đ, khả dụng hai ghế, giao 24/09; V trắng, rộng 52cm, giá 880.000đ, còn bốn, giao 24/09; B đen, rộng 48cm, giá 850.000đ, còn ba, giao 24/09. Mọi ghế đều cùng loại mà khách đã chọn, không có điều kiện lắp đặt chưa rõ. Hạn giao ở bước tìm là ước tính, cần kiểm tra lại khi đặt.

Khách sau đó tự chọn thêm một đèn L giá 300.000đ, đủ tồn và giao cùng điều kiện. Chính sách giả định: giỏ từ 2.000.000đ được giảm 210.000đ trên tiền hàng, mã còn lượt và khách đủ quyền; phân bổ theo giá trị trước giảm. Không có phí giao, thuế tách riêng, phí trả hàng hay khoản tiền khác. Đơn hai W và một L đã thu đủ tiền sau giảm. Khi khách trả một W được chấp nhận, cửa hàng bảo lưu ưu đãi phần giữ lại và hoàn đúng tiền hàng thực trả của ghế đó. Giá W hiện tại đã tăng lên 1.000.000đ; không có hoàn trước đó.

Yêu cầu đầu ra: (a) bảng kết luận cho W/V/B với lý do; (b) tổng tiền giỏ, ưu đãi phân bổ theo dòng và tiền thực trả mỗi W; (c) hai tiêu chí nghiệm thu khi hai khách đồng thời đặt đủ hai W cuối và khi một yêu cầu được gửi lại; (d) số hoàn một W và giá trị tiền hàng thực trả của phần còn giữ. Không cộng kết quả của hai khách thành một giỏ.

<details>
<summary>Hướng tự đối chiếu bài 4</summary>

1. **Tiêu chí:** W đạt trắng, 48 ≤ 50cm, 900.000 ≤ 900.000đ, đủ hai ghế và ước tính đúng hạn. V bị loại do 52cm vượt biên, dù rẻ hơn; B bị loại do đen, dù đủ số lượng. Không dùng giá sau mã để sửa thuộc tính sai. Ước tính giao không phải bảo đảm đã xác nhận.
2. **Tiền giỏ:** hai W là 1.800.000đ, L là 300.000đ, tổng 2.100.000đ; đủ ngưỡng mã. Giảm dòng W = 210.000 × 1.800.000 / 2.100.000 = 180.000đ, tức 90.000đ mỗi W; giảm L = 30.000đ. W thực trả 1.620.000đ, mỗi chiếc 810.000đ; L thực trả 270.000đ; thu cả đơn 1.890.000đ. Tổng phân bổ bằng 210.000đ, không giảm nguyên mã cho từng dòng.
3. **Tranh tồn:** Cho khả dụng hai W và hai yêu cầu độc lập đều cần đủ hai W, khi chấp nhận giữ thì tối đa một yêu cầu được giữ đủ hai; yêu cầu kia nhận thiếu hàng, không được tự tách thành một ghế nếu khách không cho phép. **Gửi lại:** Cho yêu cầu Q đã được chấp nhận, khi Q cùng nội dung quay lại thì trả cùng đơn, không tạo thêm hai ghế giữ hoặc khoản thu; dùng Q với nội dung đổi phải phát hiện xung đột.
4. **Hoàn:** một W được hoàn 810.000đ theo phân bổ lịch sử. Phần giữ lại gồm một W 810.000đ và L 270.000đ, tổng 1.080.000đ. 810.000 + 1.080.000 = 1.890.000đ bằng số đã thu; không dùng giá hiện tại 1.000.000đ hay thu hồi ưu đãi của phần giữ lại vì chính sách đã nêu không cho làm vậy. Trạng thái chỉ là đã hoàn sau khi nhận kết quả hoàn thành thực, không phải lúc mới lập yêu cầu hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một tiêu chí phải ghi cấp áp dụng thay vì chỉ ghi tên thuộc tính và giá trị?
2. Khi “ưu tiên đen” đổi thành “chỉ đen”, điều gì phải thay đổi trong tập kết quả và nhãn đang lọc?
3. Vì sao không thể suy rằng sản phẩm đạt điều kiện loại trừ chỉ vì bản ghi không chứa giá trị bị cấm?
4. Hai gói có cùng đơn giá mỗi kg có nhất thiết đòi hỏi khách trả cùng số tiền không? Vì sao?
5. Có địa chỉ và ngày giao dự kiến rồi thì còn lý do nào phải kiểm tra lại ở điểm chấp nhận đơn?
6. Nếu danh sách rỗng chỉ vì hai điều kiện khách tự chọn mâu thuẫn nhau, có nên thông báo “cửa hàng hết hàng” không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Cấp áp dụng xác định đối tượng chứng minh điều kiện.** Màu và cỡ liên quan có thể phải cùng đúng trên một biến thể; ngân sách cả giỏ lại cần số lượng, phí và các dòng khác. Bỏ cấp làm phép kiểm đúng về câu chữ nhưng sai đơn vị quyết định.
2. **Màu chuyển từ xếp hạng sang loại trừ kết quả không đạt.** Trước đó xanh vẫn hợp lệ nếu đạt các điều kiện cứng; sau đó xanh ra khỏi tập đang xác nhận phù hợp. Nhãn phải phản ánh lựa chọn mới, không tiếp tục nói chỉ đang ưu tiên.
3. **Thiếu dữ liệu khác với có bằng chứng không chứa.** Bản ghi có thể chưa được nhập đủ. Cần trạng thái chưa xác minh và cách hiển thị riêng, không biến khoảng trống thành lời bảo đảm, nhất là với thành phần hay tương thích.
4. **Không.** Đơn giá chuẩn hóa là thước so sánh; lượng bán tối thiểu và quy cách gói quyết định số tiền thực phải trả. Một gói lớn hơn vẫn có thể vượt ngân sách dù đơn giá/kg bằng hoặc thấp hơn.
5. **Giá, quyền mã, khả dụng, kho và phương án giao có thể thay đổi.** Kết quả tìm phản ánh dữ liệu và ngữ cảnh tại lúc xem; điểm giao dịch phải xác nhận lại đúng dòng và tổng tiền. Ngày ước tính không tự trở thành cam kết đã được chấp nhận.
6. **Không.** “Chỉ đen” và “không đen” làm tập rỗng vì tiêu chí tự mâu thuẫn, chưa chứng minh hết hàng. Cần chỉ ra xung đột và để khách sửa, không tự bỏ một tiêu chí hoặc nói sai nguyên nhân.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhu cầu được gắn đúng ngành hàng; từ mơ hồ được làm rõ hoặc giữ trạng thái chưa xác định.
- [ ] Mỗi tiêu chí nêu thuộc tính, cấp áp dụng, nguồn dữ liệu, đơn vị và phép so sánh; kiểm thử riêng giá trị đúng tại biên.
- [ ] Phân biệt điều kiện bắt buộc, ưu tiên và loại trừ; thao tác đổi ưu tiên thành bắt buộc cập nhật cả tập kết quả lẫn nhãn.
- [ ] Các điều kiện cỡ, màu, cấu hình và giá liên quan có bằng chứng trên cùng một biến thể thật, không ghép nhiều dòng.
- [ ] Lọc giá dùng đúng biến thể và số lượng; nhãn phân biệt tiền hàng, đơn giá chuẩn hóa và tổng thanh toán.
- [ ] Chỉ dùng ưu đãi đã đủ quyền và ngưỡng làm căn cứ giá; có ca mã tồn tại nhưng khách chưa đủ điều kiện.
- [ ] Dữ liệu thiếu không được coi là đã đạt; nhóm cần kiểm tra tách khỏi nhóm xác nhận phù hợp.
- [ ] Khả dụng và ngày giao được tính cho đúng nơi nhận; đổi địa chỉ hay quay lại sau làm mới phần ngữ cảnh liên quan.
- [ ] Danh sách rỗng có lý do đúng; đề xuất nới điều kiện nêu rõ điều thay đổi và chỉ áp dụng sau lựa chọn của khách.
- [ ] Luồng chiếc cuối và yêu cầu gửi lại không tạo giữ tồn hoặc khoản thu trùng; thay nội dung với mã cũ bị phát hiện.
- [ ] Ca giá đổi trước xác nhận báo việc vượt trần; sau xác nhận, hoàn một phần bám tiền phân bổ lịch sử thay vì giá tìm hiện tại.
- [ ] Bộ dữ liệu, bảng quyết định, thông điệp và Given–When–Then cho cùng đầu vào cho kết quả nhất quán; ước tính giao không bị gọi là bảo đảm.

## Kết luận

Chuyển nhu cầu mua thành tiêu chí tìm kiếm là việc xác định điều gì phải đúng, đúng trên đối tượng nào và được kiểm tra tới mức nào ở thời điểm hiện tại. Bộ tiêu chí tốt không chỉ thu hẹp danh sách mà còn giải thích được vì sao một sản phẩm phù hợp, vì sao một biến thể bị loại và phần nào vẫn cần khách xác nhận. Trong thương mại điện tử, giá của đúng dòng, quyền hưởng ưu đãi, lượng khả dụng và nơi nhận phải được nối với tiêu chí thuộc tính, nhưng kết quả tìm vẫn không thay cho việc chấp nhận giá, giữ tồn và xác nhận đơn.

## Tài liệu tham khảo

Các tài liệu dưới đây cung cấp ví dụ chính thức về mô hình dữ liệu và cơ chế tìm kiếm. Quy tắc tiền, giao nhận và hoàn của những ca giả định trong bài là chính sách bài tập, không phải chính sách mặc định của các dịch vụ này.

1. [Shopify Help Center — Adding filters with Shopify Search & Discovery](https://help.shopify.com/en/manual/online-store/storefront-search/search-and-discovery-filters). Tra cứu cấu hình bộ lọc theo dữ liệu sản phẩm, biến thể và thuộc tính ngành hàng; dùng để đối chiếu cách thu hẹp tập kết quả.
2. [Google Merchant Center — Product data specification](https://support.google.com/merchants/answer/7052112). Tra cứu các trường phân loại, cỡ và hệ cỡ, màu, giá và biến thể khi xây dựng dữ liệu đầu vào có nghĩa rõ ràng.
3. [Google Merchant Center — Unit pricing measure](https://support.google.com/merchants/answer/6324455). Tra cứu lượng bán và đơn vị dùng để trình bày giá theo đơn vị đo, tránh đồng nhất đơn giá chuẩn hóa với số tiền phải mua cả gói.
4. [Algolia Support — Can refinement lists operate as optionalFilters?](https://support.algolia.com/hc/en-us/articles/13213054434193-Can-refinement-lists-operate-as-optionalFilters). Tra cứu sự khác nhau giữa điều kiện lọc bắt buộc và ưu tiên không loại bỏ toàn bộ bản ghi không khớp.
