# Thiết kế thông tin cần có cho từng dòng giỏ hàng

> **Trọng tâm bài học:** Thiết kế thông tin của từng dòng để nhận diện đúng hàng, giải thích từng lớp tiền và thể hiện chính xác phần được chọn cùng mức cam kết. **Nguyên tắc cốt lõi:** Một SKU có thể xuất hiện ở nhiều vai trò và điều kiện khác nhau; chỉ bản tiền, lượng và quyền đã được chấp nhận mới là căn cứ thực hiện hay hoàn từng đơn vị, không phải giỏ hiện tại.

## Mục tiêu học tập

- Phân biệt định danh dòng với SKU, chào bán, cấu hình và vai trò để xác định đúng điều kiện gộp hoặc tách.
- Thiết kế nhóm thông tin cần có, nguồn dữ liệu và mốc kiểm tra cho lượng yêu cầu, tập chọn mua, khả dụng và chỗ giữ.
- Tính các lớp giảm, tổng ròng theo dòng và phần phân bổ từng đơn vị đến đồng mà không làm lệch tổng.
- Đặc tả chuyển từ bản giỏ khách đồng ý sang dòng đơn, giữ nguyên cấu hình, phần dư và nguồn quyền phục vụ hủy/trả.
- Kiểm chứng đầu ra khi món cuối bị tranh, thao tác được gửi lại, phản hồi cũ đến sau hoặc khoản thu đến sau hết giữ.

## 1. Một dòng giỏ hàng là một ý định mua có thể kiểm chứng

Một dòng hiển thị “Bình giữ nhiệt × 2” chưa đủ để khách xác nhận mua, cửa hàng kiểm tra khả năng đáp ứng hoặc hai bên giải thích tiền phải trả. Cần biết bình màu nào, dung tích nào, do ai bán, một đơn vị là một chiếc hay một hộp, giá đang có căn cứ gì và hai chiếc có cùng được hưởng mã giảm hay không. Dòng cũng phải phân biệt được với một bình cùng mã đang nằm trong combo hoặc được tặng miễn phí.

Trong thương mại điện tử, dòng giỏ là một **ý định mua hiện tại**, không mặc nhiên là một cam kết bán hay một đơn vị tồn đã được giữ. Thiết kế thông tin của dòng phải trả lời được ba nhóm câu hỏi:

- **Khách đang chọn gì?** Đúng sản phẩm có thể bán, tùy chọn, người bán, đơn vị, số lượng và phần được chọn thanh toán.
- **Khách dự kiến trả gì, nhận gì?** Giá theo từng lớp, phần ưu đãi của dòng, quà liên quan và các hạn chế cần biết.
- **Hệ thống đã xác nhận đến đâu?** Dữ liệu thuộc phiên bản giỏ/báo giá nào, đã kiểm tra khả năng mua chưa, có chỗ giữ thật không và còn hành động nào cần khách quyết định.

Tên trường trong bài là ký hiệu mô tả nghiệp vụ, không phải một lược đồ bắt buộc hay yêu cầu đưa mọi dữ liệu lên màn hình. Mỗi thông tin cần có nghĩa, nguồn và thời điểm sử dụng rõ ràng. Một thuộc tính có thể nằm ở cấp giỏ hoặc được tham chiếu từ dòng, miễn việc tính tiền và giải thích kết quả không bị mất căn cứ.

## 2. Định danh dòng: giống hình ảnh chưa chắc là cùng thứ đang bán

### 2.1. Tách bốn định danh thường bị trộn

| Đối tượng | Câu hỏi nó trả lời | Ví dụ | Nếu dùng thay cho định danh dòng |
|---|---|---|---|
| Sản phẩm trưng bày | Đây là dòng sản phẩm nào? | Bình giữ nhiệt Travel | Không phân biệt màu, dung tích và chào bán |
| Biến thể có thể bán | Chính xác mặt hàng vật lý nào? | Travel xanh, 500 ml, SKU T-X500 | Vẫn có thể có nhiều người bán hoặc nhiều vai trò thương mại |
| Chào bán | Mua SKU này từ người bán nào, theo điều kiện nào? | OFFER-T1 của cửa hàng S1 | Chưa phân biệt mua lẻ, thành phần bộ, quà hoặc cấu hình cá nhân hóa |
| Dòng giỏ | Ý định mua cụ thể nào trong giỏ này? | CART-31/L01 | Là điểm bám cho sửa lượng, chọn mua, lỗi và phần phân bổ của chính dòng |

Định danh dòng cần ổn định trong vòng đời của ý định mua còn tồn tại. Đổi thứ tự hiển thị không được biến L01 thành L02; tải lại trang không được tạo một ý định mới. Khi dòng bị thay thế bằng SKU khác, phải chỉ ra đó là thay thế có chủ ý hay thao tác thêm dòng mới, thay vì âm thầm giữ một nhãn cũ cho hàng khác.

### 2.2. Điều kiện gộp dòng phải là một quy tắc nghiệp vụ

Một chính sách đơn giản có thể cho gộp hai lần thêm nếu đồng thời giống: SKU, người bán/chào bán, đơn vị bán, cấu hình đã chọn và vai trò mua. Nếu có cá nhân hóa, đăng ký định kỳ, điều kiện đặt trước hoặc nhóm combo, các thuộc tính làm thay đổi hàng phải giao hay cam kết tiền cũng phải tham gia quyết định.

| Hai lần thêm | Có gộp không theo chính sách mẫu? | Lý do |
|---|---|---|
| Cùng bình xanh 500 ml, cùng chào bán, mua lẻ, không cá nhân hóa | Có, tăng số lượng của dòng hiện hữu | Cùng một ý định mua các đơn vị tương đương |
| Cùng tên bình nhưng một xanh, một trắng | Không | Khác biến thể phải giao |
| Cùng SKU, một của S1 và một của S2 | Không | Khác bên thực hiện, giá và điều kiện có thể khác |
| Cùng SKU, một mua lẻ và một thuộc combo K1 | Không | Khác quan hệ bộ và căn cứ phân bổ |
| Cùng SKU, một mua và một là quà quyền QG1 | Không | Khác nghĩa vụ trả tiền và nguồn quyền nhận |
| Cùng SKU nhưng khắc tên “An” và “Bình” | Không | Khác cấu hình giao thực tế |
| Cùng SKU nhưng hộp 6 chiếc và bán từng chiếc | Không tự gộp | Đơn vị bán, giá và lượng tiêu hao chưa tương đương |

Không dùng tên, ảnh hoặc vị trí trên màn hình làm căn cứ gộp. Cũng không tự gộp lại các dòng đang có lỗi hoặc báo giá khác phiên bản để “làm sạch” giao diện. Phải xác định chính sách gộp và tính lại giỏ trước khi coi kết quả mới là một báo giá nhất quán.

## 3. Thông tin hàng phải giao: đủ để nhận diện, không chỉ đủ để quảng cáo

### 3.1. Các nhóm thông tin của dòng

| Nhóm | Thông tin nghiệp vụ cần có hoặc tham chiếu được | Mục đích |
|---|---|---|
| Định danh | Mã giỏ, mã dòng ổn định, SKU/biến thể, chào bán/người bán khi có | Sửa đúng ý định, truy đúng hàng và bên thực hiện |
| Nhận diện cho khách | Tên ngắn, lựa chọn biến thể, ảnh phù hợp, liên kết xem hàng | Khách đối chiếu thứ mình thực sự chọn |
| Đơn vị bán | Chiếc/hộp/kg; quy cách của một đơn vị; đơn vị giá nếu khác | Không nhầm “2” là 2 chiếc hay 2 hộp |
| Cấu hình | Kích cỡ, màu, bộ phận tùy chọn, nội dung cá nhân hóa cần thiết | Kho và khách hiểu cùng một hàng phải giao |
| Ý định số lượng | Lượng yêu cầu, lượng được chọn mua, bước lượng, giới hạn và lý do | Tách mong muốn của khách khỏi lượng có thể chấp nhận |
| Vai trò thương mại | Mua lẻ, bộ, thành phần bộ, quà, hàng thay thế đã được đồng ý | Áp đúng tiền và quan hệ quyền lợi |
| Giá và ưu đãi | Tiền tệ, giá đơn vị có định nghĩa, tổng trước giảm, giảm theo lớp, tổng ròng | Giải thích số phải trả của dòng |
| Khả năng mua | Trạng thái kiểm tra, phạm vi tồn/địa chỉ nếu liên quan, lỗi và hành động | Không biến dữ liệu tham khảo thành lời hứa sai |
| Bản chốt | Phiên bản giỏ, báo giá, căn cứ chính sách, thời điểm/hạn hiệu lực | Ngăn dùng tổng tiền hoặc quyền của bản cũ |
| Chuyển sang đơn | Liên kết dòng giỏ với dòng đơn, lượng đã chấp nhận và phân bổ đã chốt | Đối chiếu đặt hàng, hủy và trả theo đúng giao dịch |

Các nhóm này không đồng nghĩa mọi trường đều bắt buộc cho mọi hàng. Một cửa hàng đơn lẻ có thể không cần khách thấy người bán trên từng dòng. Hàng không có tùy chọn không cần tạo thuộc tính màu giả. Điều bắt buộc là không bỏ mất sự khác biệt làm thay đổi giá, hàng phải giao hoặc quyền của khách.

### 3.2. Ảnh, tên và danh mục là dữ liệu mô tả, không phải toàn bộ cam kết

Tên và ảnh cần phù hợp biến thể, nhưng mã biến thể và lựa chọn mới là căn cứ xác định chính xác. Nếu tên danh mục được sửa từ “Bình Travel” thành “Bình Travel Plus”, không được vì thế tự đổi dung tích của dòng đã chọn. Nếu SKU cũ ngừng bán, dòng phải báo không còn mua được hoặc đề nghị thay thế, không tự chuyển sang SKU đang phổ biến.

Với cá nhân hóa, cần thể hiện nội dung khách đã nhập ở mức đủ xác nhận và lưu đúng bản được đồng ý. Không đưa bí mật tài khoản, thông tin thẻ hay toàn bộ hồ sơ khách vào dòng giỏ. Địa chỉ có thể được tham chiếu bằng ngữ cảnh giao của giỏ; khi địa chỉ đổi, kết quả khả năng giao và phí cần được xét lại, không cần nhân bản đầy đủ địa chỉ vào mọi dòng.

### 3.3. Nguồn dữ liệu phải phù hợp từng mục đích

- Tên và thuộc tính hiện hành đến từ danh mục, nhưng lựa chọn khách đã xác nhận phải có căn cứ phiên bản.
- Giá phải đến từ kết quả định giá hợp lệ cho chào bán, lượng, nhóm khách và ngữ cảnh áp dụng, không phải giá gửi lên từ giao diện được coi là đúng mặc định.
- Quyền ưu đãi đến từ quyết định xét quyền, không suy từ nhãn “Gold” hoặc từ việc khách đã nhập mã.
- Khả năng giữ hàng đến từ kết quả giữ được xác nhận, không suy từ nhãn “còn hàng”.
- Quyền hoàn sau mua đến từ dòng đơn và lịch sử thanh toán/hoàn, không lấy lại dòng giỏ hiện tại để tính.

## 4. Số lượng và trạng thái chọn mua: những con số không được nhập làm một

### 4.1. Tách lượng yêu cầu, giới hạn và lượng được chấp nhận

Khách có thể yêu cầu 3 chiếc khi cửa hàng hiện chỉ đáp ứng được 2. Ba thông tin khác nhau là: yêu cầu 3; giới hạn đang kiểm tra là 2; kết quả chấp nhận mua là bao nhiêu. Không tự sửa yêu cầu thành 2 rồi hiển thị một thông báo thoáng qua khiến khách tưởng cả 3 chiếc đã được đặt.

Một chính sách có thể:

1. Giữ yêu cầu 3 và đánh dấu dòng chưa hợp lệ, yêu cầu khách sửa.
2. Đề xuất 2, chỉ cập nhật sau khi khách đồng ý.
3. Chấp nhận một phần nếu khách đã chọn trước một cơ chế cho phép rõ ràng; kết quả phải thể hiện phần được nhận và phần không được nhận.

Không có chính sách chung áp dụng mọi cửa hàng. Bản đặc tả phải chọn rõ và gắn với kết quả tiền, ưu đãi và hàng còn lại.

### 4.2. Quy tắc lượng cần ghi theo đúng đơn vị

| Loại ràng buộc | Ví dụ | Thông tin dòng cần giải thích |
|---|---|---|
| Tối thiểu | Ít nhất 2 chiếc | Yêu cầu 1 không hợp lệ, không âm thầm thu tiền cho 2 |
| Bước tăng | Bán theo bội 3 | 3 và 6 hợp lệ; 4 không hợp lệ |
| Tối đa mỗi dòng | Không quá 10 chiếc | Phạm vi chỉ dòng hay cộng các dòng cùng SKU? |
| Tối đa theo khách/chương trình | Mỗi khách tối đa 2 đơn vị ưu đãi | Phải cộng đúng các dòng liên quan, không né bằng cách tách dòng |
| Khả dụng hiện tại | Chỉ còn 1 tại phạm vi phục vụ | Kết quả tại thời điểm kiểm tra, chưa chắc đã giữ |
| Quy cách | Một hộp 6 chiếc, mua 2 hộp | Hiển thị 2 hộp; nghĩa vụ hàng tương ứng 12 chiếc |

Nếu hàng được bán theo trọng lượng hoặc lượng thực giao có thể lệch lượng dự kiến, cần tách lượng ước tính và lượng quyết toán theo chính sách riêng. Không dùng ví dụ bán chiếc để mặc nhiên cho phép số lẻ ở mọi dòng.

### 4.3. Được chọn thanh toán không đồng nghĩa tồn tại trong giỏ

Một giỏ có thể giữ nhiều dòng nhưng khách chỉ thanh toán vài dòng. Cần xác định:

- Dòng nào được chọn; dòng nào bị loại khỏi lần tính hiện tại.
- Giảm cấp giỏ, ngưỡng quà và phí được tính trên tập được chọn nào.
- Hàng không được chọn có bị giữ không. Trong chính sách mẫu của bài, **không giữ hàng chỉ vì còn trong giỏ**.
- Khi dòng lỗi bị bỏ chọn, thông báo có còn cần khách xử lý trước checkout hay không.

Số dòng, số lượng hàng mua và số lượng quà là các chỉ số khác nhau. Giỏ có ba dòng mua, tổng lượng mua 4 và một dòng quà lượng 1 không nên được diễn giải mơ hồ là “4 sản phẩm” ở nơi khách có thể hiểu là cả quà. Nhãn đếm phải nói rõ đang đếm loại nào.

## 5. Thiết kế sổ tiền trên dòng: tính được và giải thích được

### 5.1. Chọn nghĩa của mỗi giá trước khi đặt tên trường

“Đơn giá” có thể là giá niêm yết, giá sau giảm sản phẩm, giá chưa thuế hoặc giá trung bình sau mã giỏ. Nếu chỉ có một cột `price`, người đọc dễ trừ ưu đãi hai lần hoặc hoàn theo giá chưa thực trả.

Trong ví dụ của bài, tiền tệ là VND, số tiền làm việc đến đồng, giá hàng đã bao gồm thuế theo giả định của cửa hàng. Không có lớp thuế tính thêm. Phí giao nằm ở cấp giỏ/đơn; không cộng vào từng dòng hàng nếu chưa có quy tắc phân bổ phí riêng.

```text
Tổng hàng theo giá gốc của dòng = lượng được tính × giá gốc một đơn vị
Tổng sau giảm sản phẩm         = tổng giá gốc − giảm sản phẩm của dòng
Tiền hàng ròng của dòng        = tổng sau giảm sản phẩm − giảm cấp giỏ phân bổ
Tổng tiền hàng ròng của giỏ    = tổng tiền hàng ròng các dòng được chọn
Tổng dự kiến phải trả          = tổng tiền hàng ròng + phí khách phải trả
```

Nếu màn hình chọn hiển thị đơn giá sau giảm sản phẩm, tổng sau giảm sản phẩm đã bằng lượng nhân giá đó; không được lại trừ giảm sản phẩm lần nữa. Giá gốc và số giảm vẫn có thể lưu để giải thích, nhưng công thức phải sử dụng đúng một đường đi.

### 5.2. Mỗi ưu đãi có danh tính và phạm vi riêng

Thông tin cần truy được cho một khoản giảm gồm:

- Chương trình/mã hoặc nguồn quyền, phiên bản quy tắc và kết quả đủ/không đủ điều kiện.
- Dòng có đóng góp xét ngưỡng hay không; dòng có nhận giảm hay không. Hai tập này có thể khác nhau.
- Nền tiền, thứ tự tính, trần giảm và phần giảm thực sự thuộc dòng.
- Căn cứ phân bổ xuống đơn vị nếu việc hủy/trả hoặc làm tròn cần dùng đến.
- Lý do khoản giảm không còn áp dụng sau khi sửa giỏ.

Một dòng được nhận giảm sản phẩm không tự động được nhận mã giỏ. Một dòng quà giá 0 không tự động đóng góp giá tham khảo của nó vào ngưỡng. Không nên chỉ lưu tổng “tiết kiệm 160.000đ” vì tổng đó không giải thích được khoản nào sẽ đổi khi khách bỏ một món.

### 5.3. Phân bổ cấp giỏ phải khớp tổng và ổn định theo đơn vị

Khi một mã giảm 100.000đ chỉ áp dụng một số dòng, cần phân bổ đúng vào tập nhận giảm. Các dòng khác nhận 0đ. Nếu tỷ trọng tạo phần lẻ đồng, chọn cách làm tròn và cấp phần dư có thứ tự ổn định, không theo thứ tự hiển thị thay đổi được.

Dòng tổng ròng 467.027đ cho 2 đơn vị không thể luôn được biểu diễn bằng một đơn giá ròng nguyên đồng nhân 2. Có thể một đơn vị mang 233.513đ và đơn vị còn lại 233.514đ. Giao diện có thể hiển thị giá đơn vị sau giảm sản phẩm và phần mã theo dòng; sổ chi tiết giữ căn cứ phân bổ khi cần. Không làm tròn giá trung bình rồi lấy kết quả nhân lượng để thay tổng đã chốt.

Thông tin phân bổ không phải một khoản tiền mới cộng thêm. Nó là cách xác định phần của từng dòng/đơn vị trong tổng đã có, giúp chuyển sang đơn và xác định quyền hoàn mà không vượt số thực trả.

## 6. Ví dụ hoàn chỉnh: thông tin dòng từ giỏ bốn dòng đến hoàn một bình

### 6.1. Dữ kiện và chính sách mẫu

Giỏ CART-31 ở phiên bản r17 có các dòng mua đều được chọn. Người mua hiện đủ quyền Gold, địa chỉ trong vùng phục vụ V1. Các giá trị dưới đây là giả định riêng của bài, không phải chính sách mặc định của một nền tảng.

| Dòng | Hàng và lựa chọn | Vai trò | Lượng | Giá gốc/đơn vị | Giảm sản phẩm |
|---|---|---|---:|---:|---:|
| L01 | Bình Travel xanh 500 ml, SKU T-X500, S1 | Mua lẻ | 2 chiếc | 300.000đ | 30.000đ mỗi chiếc |
| L02 | Chổi đen, SKU B-D, S1 | Mua lẻ | 1 chiếc | 200.000đ | 0đ |
| L03 | Cốc trắng, SKU C-T, S1 | Mua lẻ | 1 chiếc | 250.000đ | 0đ |
| G01 | Túi vải, SKU G-TUI, quyền quà QG1 | Quà | 1 chiếc dự kiến | 0đ thu từ khách | Không nhận giảm |

Quy tắc được dùng:

1. Mã M100 giảm 100.000đ khi tổng **sau giảm sản phẩm** của các dòng L01/L02 được chọn đạt ít nhất 700.000đ. Chỉ L01/L02 nhận giảm; L03 và G01 không xét ngưỡng, không nhận mã.
2. Phân bổ M100 theo tỷ trọng tổng sau giảm sản phẩm; lấy phần nguyên rồi cấp phần dư cho số lẻ lớn hơn, hòa thì theo định danh ổn định. Trong L01, cấp phần dư cho đơn vị U1 trước U2.
3. Được một túi G01 nếu tổng tiền hàng ròng được chọn đạt ít nhất 800.000đ. Giá tham khảo của túi không tính ngưỡng hay tổng phải trả. Khách không tự tăng lượng G01.
4. Phí tiêu chuẩn đến V1 là 30.000đ. Gold được hỗ trợ 20.000đ nếu tổng tiền hàng ròng đạt ít nhất 850.000đ, nên khách trả 10.000đ. Nếu không đủ ngưỡng, khách trả 30.000đ.
5. Lúc báo giá, khả dụng được báo là T-X500:2, B-D:1, C-T:5, G-TUI:1 trong phạm vi đáp ứng. **Chưa có giữ hàng**. Khi gửi đặt mua, cửa hàng phải kiểm tra và giữ đầy đủ theo chính sách chấp nhận; thiếu quà trước chấp nhận phải thông báo để khách chọn tiếp tục không quà hoặc dừng, không tự đổi cam kết.

### 6.2. Lập sổ giá theo dòng

Tổng hàng gốc là 600.000 + 200.000 + 250.000 = 1.050.000đ. Giảm sản phẩm 60.000đ chỉ thuộc L01. Tổng sau giảm sản phẩm là 990.000đ; nền xét mã L01/L02 là 540.000 + 200.000 = 740.000đ, đủ ngưỡng 700.000đ.

```text
M100 cho L01 lý tưởng = 100.000 × 540.000 / 740.000 = 72.972,972...đ
M100 cho L02 lý tưởng = 100.000 × 200.000 / 740.000 = 27.027,027...đ
Phần nguyên hai dòng = 72.972 + 27.027 = 99.999đ
Một đồng dư vào L01  → L01:72.973đ; L02:27.027đ
```

| Dòng | Tổng giá gốc | Giảm sản phẩm | Sau giảm sản phẩm | M100 phân bổ | Tiền hàng ròng |
|---|---:|---:|---:|---:|---:|
| L01 | 600.000đ | 60.000đ | 540.000đ | 72.973đ | 467.027đ |
| L02 | 200.000đ | 0đ | 200.000đ | 27.027đ | 172.973đ |
| L03 | 250.000đ | 0đ | 250.000đ | 0đ | 250.000đ |
| G01 | 0đ | 0đ | 0đ | 0đ | 0đ |
| **Cộng** | **1.050.000đ** | **60.000đ** | **990.000đ** | **100.000đ** | **890.000đ** |

890.000đ đủ cả ngưỡng quà và hỗ trợ giao. Phí khách trả 10.000đ; tổng dự kiến 900.000đ. Trên giao diện, L01 có thể hiện “2 × 270.000đ sau giảm sản phẩm”, “mã M100: −72.973đ”, “thành tiền hàng: 467.027đ”. Không hiện “2 × 233.514đ = 467.027đ”.

Phân bổ L01 xuống đơn vị được lưu khi cần chốt:

| Đơn vị | Giá sau giảm sản phẩm | M100 | Tiền hàng ròng |
|---|---:|---:|---:|
| L01-U1 | 270.000đ | 36.487đ | 233.513đ |
| L01-U2 | 270.000đ | 36.486đ | 233.514đ |
| Cộng L01 | 540.000đ | 72.973đ | 467.027đ |

### 6.3. Một cách biểu diễn đầu ra nghiệp vụ

Ví dụ rút gọn dưới đây thể hiện số tiền ở dạng số nguyên đồng và phân biệt giá đơn vị với phần giảm cấp giỏ. Đây không phải hợp đồng API hoàn chỉnh. Không thể lấy đoạn dòng này tách khỏi Q17 rồi coi là giá độc lập luôn còn hiệu lực.

```json
{
  "cart_id": "CART-31",
  "cart_revision": 17,
  "quote_id": "Q17",
  "currency": "VND",
  "line": {
    "line_id": "L01",
    "sku": "T-X500",
    "offer_id": "OFFER-T1",
    "seller_id": "S1",
    "role": "PURCHASE",
    "options": {"color": "xanh", "capacity_ml": 500},
    "sales_unit": "chiec",
    "requested_quantity": 2,
    "selected_for_purchase": true,
    "list_unit_amount": 300000,
    "product_discount_total": 60000,
    "after_product_discount_total": 540000,
    "cart_discount_allocations": [{"source": "M100", "amount": 72973}],
    "net_merchandise_total": 467027,
    "availability_result": "AVAILABLE_AT_CHECK",
    "reservation_state": "NOT_RESERVED"
  }
}
```

Thông tin hiển thị tên/ảnh, các mốc kiểm tra, bản chính sách và giải thích khác vẫn cần có hoặc tham chiếu được theo thiết kế đã chọn. Không vì JSON rút gọn chưa liệt kê mà bỏ chúng khỏi yêu cầu. Ngược lại, không bắt buộc nhân các dữ kiện chung của giỏ thành bản sao trên từng dòng nếu tham chiếu có thể bảo toàn chính xác ngữ cảnh.

### 6.4. Khi chỉ một lượng thay đổi, nhiều phần của giỏ phải được tính lại

Khách đổi L01 từ 2 xuống 1 chiếc. Giữ các giả định khác; đây là **giỏ mới r18**, không ghi đè lịch sử Q17 như thể Q17 vẫn được khách xác nhận.

- L01 sau giảm sản phẩm còn 270.000đ; L02 200.000đ; L03 250.000đ.
- Nền mã chỉ còn 470.000đ, dưới 700.000đ; M100 không áp dụng, mọi phần phân bổ M100 bằng 0đ.
- Tổng tiền hàng ròng 720.000đ; không còn quyền G01 dự kiến, không đủ hỗ trợ giao.
- Phí khách trả 30.000đ; tổng mới 750.000đ.
- Dòng quà không được giữ lại dưới dạng quà đã được hứa. Giao diện cần chỉ ra mất điều kiện và quan hệ với thay đổi lượng.

Nếu chỉ cập nhật L01 mà giữ giảm cũ 27.027đ ở L02 hoặc giữ 10.000đ phí giao cũ, toàn bộ báo giá không nhất quán. Dù tổng mới thấp hơn tổng cũ, khách vẫn cần biết lượng hàng và quyền quà đã thay đổi, không chỉ nhìn một con số tổng.

Một nhánh **độc lập**: giữ lượng gốc nhưng bỏ chọn L03. Nền M100 vẫn là 740.000đ, mã vẫn giảm 100.000đ; tiền hàng được chọn là 640.000đ. Không có quà và không có hỗ trợ giao; tổng 670.000đ. L03 vẫn tồn tại trong giỏ nhưng không đóng góp cho lần thanh toán này. Không cộng nhánh bỏ chọn vào diễn biến r18 ở trên.

### 6.5. Sản phẩm bàn giao: hồ sơ dòng xuyên suốt CART-31

Chọn **nhánh giữ nguyên Q17**, khách đồng ý tất cả hàng, quà và tổng 900.000đ. Nhánh r18 và nhánh bỏ chọn ở mục 6.4 là các phương án thay thế, không cộng vào lịch sử này. Giả định ban đầu trong phạm vi phục vụ có đúng T-X500:2, B-D:1, C-T:5 và G-TUI:1 khả dụng; ở ca chính không có giao dịch khác tranh giữ. Cửa hàng chỉ chấp nhận khi giữ đủ cả hàng mua và quà. Thu đủ trong hạn thì chỗ giữ chuyển sang nghĩa vụ thực hiện có hiệu lực đến khi xuất hoặc hủy hợp lệ, không bị giải phóng bởi đồng hồ chờ thanh toán cũ.

Bộ bàn giao gồm sổ giá mục 6.2, mẫu dòng mục 6.3, bảng nguồn/căn cứ sau và lịch sự kiện ở dưới. Không đòi hỏi mọi thông tin nằm chung một bảng vật lý; mỗi liên kết phải truy ngược được về cùng giao dịch.

| Nhóm đầu ra | Giá trị hoặc liên kết được chốt cho ca chính | Kiểm tra khi bàn giao |
|---|---|---|
| Ý định và bản đồng ý | I31; CART-31/r17; Q17; ngữ cảnh Gold/V1 và quyết định khách đồng ý | Gửi lại I31 không tạo bản mua mới; mọi dòng thuộc cùng Q17 |
| Dòng hàng mua | L01:OFFER-T1/S1/T-X500/2 chiếc, L02:B-D/1 chiếc, L03:C-T/1 chiếc; đều được chọn | Lượng yêu cầu và lượng chấp nhận trùng nhau trong ca này; không suy số lượng từ ảnh |
| Các lớp tiền | L01 sau giảm sản phẩm 540.000đ, mã 72.973đ, ròng 467.027đ; L02 ròng 172.973đ; L03 ròng 250.000đ | Chỉ các giá trị ròng được cộng vào tiền hàng 890.000đ; phân bổ không phải tiền cộng thêm |
| Đơn vị cần dùng khi trả | L01-U1:233.513đ; L01-U2:233.514đ; mã tương ứng 36.487/36.486đ | Hai đơn vị cộng đúng L01; thứ tự hiển thị không đổi chủ sở hữu đồng phần dư |
| Quyền và phí | QG1 cấp một G01/G-TUI giá thu 0đ; hỗ trợ phí 20.000đ trên phí gốc 30.000đ, khách trả 10.000đ | G01 là hàng phải giao nhưng không đóng góp tiền hàng hay nhận M100 |
| Kết quả giữ | RES31 giữ T-X500:2, B-D:1, C-T:1, G-TUI:1 cho I31/O31 | Mỗi đơn vị chỉ được cam kết một lần; “khả dụng lúc xem” vẫn không thay thế RES31 |
| Liên kết lịch sử | O31 với OL01/OL02/OL03/OG01 lần lượt tham chiếu các dòng L01/L02/L03/G01 cùng Q17 | Dòng đơn giữ cấu hình, đơn vị, lớp tiền và quyền cũ dù giỏ đổi hoặc bị xóa |
| Theo dõi trả/hoàn | R31-U1 → OL01/U1 → nghĩa vụ HT31-U1 → giao dịch hoàn kết quả | Chỉ U1 đủ điều kiện được hoàn 233.513đ; trạng thái tiền tách khỏi nhận hàng vào khu kiểm tra |

Trong bảng tiếp theo, tồn khả dụng chỉ xét phạm vi đáp ứng đã nêu, không phải toàn bộ tồn doanh nghiệp. Sau chấp nhận, khả dụng còn T-X500:0/B-D:0/C-T:4/G-TUI:0; giữ bốn dòng đủ lượng. Khi xuất đủ, giữ cho lượng đã xuất bằng 0 và vật lý giảm tương ứng; khả dụng chưa tự tăng. Hàng trả nhận vào khu kiểm tra chưa được tự cộng trở lại khả dụng bán.

| Mốc | Thông tin dòng và mức cam kết | Hàng/quyền thực sự | Thu, hoàn và kết quả khách thấy |
|---|---|---|---|
| CS00 — xem r17 | Q17 đầy đủ, L01/U1/U2 có tổng và phân bổ như trên | Chưa giữ; G01 mới là dự kiến | Dự kiến 900.000đ; thực thu 0đ |
| CS01 — chấp nhận I31 | O31 được tạo đúng Q17 và ánh xạ từng dòng/đơn vị | RES31 giữ đủ; cam kết một quà, không còn chỉ dự kiến | Nghĩa vụ thu 900.000đ; chưa được gọi là đã trả |
| CS02 — gửi lại I31 | Trả O31 và trạng thái hiện tại của cùng ý định | Không thêm giữ, dòng hay suất QG1 | Nghĩa vụ vẫn 900.000đ; không tạo lần thu mới chỉ vì yêu cầu lặp |
| CS03 — thu và xuất/giao đủ | Thu đủ trong hạn, bản chốt tiền không đổi; kho xử lý đúng cấu hình và đơn vị | Chuyển giữ sang thực hiện, rồi kết thúc giữ khi xuất; một G01 được giao | Một giao dịch thu 900.000đ; chưa có hoàn |
| CS04 — nhận trả U1 | R31-U1 chấp nhận đúng U1; dùng chính sách bảo lưu ở mục 10.2 | U1 vào khu kiểm tra; U2/B-D/C-T và quà vẫn ở khách | Duyệt 233.513đ; HT31-U1 đang xử lý, chưa nói đã hoàn |
| CS05 — gửi lại hồ sơ khi đang chờ | Vẫn một R31-U1 và một HT31-U1 | Không nhận trả lại U1 lần hai, không cấp thêm quà | Khoản chờ 233.513đ chiếm đúng hạn mức; không lập thêm khoản cho cùng U1 |
| CS06 — hoàn thành công, kết quả tới lại | Ghi đúng kết quả HT31-U1 một lần | Bản phân bổ U2 và các hàng giữ không bị định giá lại | Hoàn thành công 233.513đ; tiền ròng 666.487đ, khớp U2 + L02 + L03 + phí |

**Bốn lý do chọn thiết kế này:**

1. **Giữ định danh nghiệp vụ và ánh xạ xuyên giai đoạn:** SKU không đủ tách mua/quà, còn vị trí màn hình không bền. Liên kết CART-31/L01 → O31/OL01 → U1 giúp sửa và hoàn đúng phần mà không bắt dữ liệu hiện tại giả làm lịch sử.
2. **Tách tổng dòng với số tiền đơn vị:** L01 có tổng lẻ 467.027đ. Lưu U1/U2 khác nhau một đồng tránh hoàn hai lần 233.514đ; giao diện vẫn có thể hiển thị đơn giá sau giảm sản phẩm để dễ hiểu.
3. **Tách kiểm tra, giữ và giao:** khách thấy còn B-D không đồng nghĩa đã sở hữu chiếc cuối. Chỉ RES31 mới cho phép chuyển sang cam kết, rồi lượng đã xuất không còn chịu hạn chờ thu của giỏ.
4. **Tách nhận trả, khoản hoàn chờ và tiền thành công:** nhận U1 về chưa chứng minh ngân hàng đã hoàn. Một nghĩa vụ có định danh, hạn mức và trạng thái ngăn nhân tiền khi khách hay kết nối gửi lại.

**Nhánh biên độc lập:** thay CS01 bằng tình huống giỏ khác đã giữ B-D cuối trước lúc chấp nhận. Chính sách không chấp nhận nửa giỏ và không thu tiền trước khi giữ đủ. Trả kết quả thiếu L02; không tạo O31 có vẻ đủ hàng. Nếu quá trình đã giữ tạm dòng khác, phải kết thúc các chỗ giữ tạm của lần thử không thành công, không làm chúng thành cam kết mồ côi. Chỉ khi khách đồng ý phương án bỏ L02 theo một bản mới mới được tiếp tục với tổng 820.000đ như mục 7.2. Không dùng Q17 hay I31 cũ để ngầm hiểu khách chấp nhận bớt hàng, mất quà và đổi phí.

Nhánh biên khác thay CS03: hết hạn hợp lệ trước khi thu, RES31 đã giải phóng và B-D thuộc giao dịch khác. Nếu thực nhận muộn 900.000đ, dùng chính sách không thực hiện đã nêu ở mục 10.4: một nghĩa vụ hoàn toàn bộ 900.000đ, không khôi phục dòng hay chiếm lại B-D. Hai nhánh này không cộng tiền/tồn vào lịch sử đã giao và trả U1 của ca chính.

### 6.6. Tiêu chí Given–When–Then cho bộ đầu ra

| Mã | Given — dữ kiện đã có | When — sự kiện | Then — kết quả phải thấy |
|---|---|---|---|
| CS-G1 | CART-31/r17 chỉ có Q17, chưa RES31 | Khách mở chi tiết L01 | Thấy 2 chiếc, đúng xanh/500 ml/S1, ròng 467.027đ và chưa giữ; không gắn nhãn đã dành riêng |
| CS-G2 | Q17 đủ quyền và đủ bốn dòng trong phạm vi | Khách đồng ý và I31 được chấp nhận | Một O31, đúng ánh xạ bốn dòng, giữ 2/1/1/1; tổng phải thu 900.000đ |
| CS-G3 | CS01 đã thành công nhưng mất phản hồi | Gửi lại I31 cùng nội dung | Trả đúng O31; số dòng/giữ/quà/nghĩa vụ không tăng |
| CS-G4 | CS01 còn hiệu lực, chưa thu; khoản tiền đến trong hạn giữ | Nhận cùng kết quả thu 900.000đ hai lần, sau đó xuất/giao đủ | Chỉ ghi một khoản thu; kết thúc giữ đúng lượng xuất, không xuất hai lần do sự kiện thu lặp |
| CS-G5 | CS03 đã giao và thu đủ, U1 đủ điều kiện trả | Chấp nhận R31-U1 rồi yêu cầu được gửi lại khi HT31-U1 còn chờ | Một khoản duyệt 233.513đ; U1 không còn hạn mức cho khoản hoàn mới, U2 giữ 233.514đ |
| CS-G6 | HT31-U1 đang xử lý | Kết quả thành công tới hai lần | Tổng hoàn 233.513đ, ròng 666.487đ; không hoàn thêm, không dùng giá giỏ mới |
| CS-G7 | Nhánh độc lập: B-D cuối đã được giữ bởi giao dịch khác | I31 cố chấp nhận Q17 | Không tạo cam kết đủ hàng; nêu thiếu và lựa chọn mới; không tự thu 820.000đ hay 900.000đ |
| CS-G8 | Nhánh độc lập: hết giữ hợp lệ, đã giải phóng, B-D không còn | Thực thu muộn 900.000đ và thông báo lặp | Một thực thu và một nghĩa vụ hoàn toàn bộ; chỉ báo đã hoàn khi có kết quả thành công, không phục hồi giữ |

## 7. Khả năng mua, tồn kho và giữ chỗ phải được thể hiện trung thực

### 7.1. Một trường `in_stock` không đủ cho mọi quyết định

“Có hàng” có thể nghĩa là còn vật lý ở đâu đó, còn trong vùng phục vụ, còn sau các chỗ giữ khác hoặc đã giữ riêng cho giao dịch này. Nếu không nói rõ, khách có thể hiểu một bản xem giỏ là lời cam kết giao.

| Thông tin | Ý nghĩa cần định nghĩa | Không được suy ra |
|---|---|---|
| Kết quả kiểm tra khả dụng | Đủ/thiếu cho lượng và phạm vi đang xét, tại mốc kiểm tra | Đã giữ riêng cho khách |
| Giới hạn được đề xuất | Lượng tối đa có thể đề nghị lúc đó | Khách đã đồng ý giảm lượng |
| Kết quả giữ | Giữ thành công lượng cụ thể cho đúng ý định đặt mua | Mọi giỏ khác cùng khách đều sở hữu chỗ giữ |
| Hạn giữ | Mốc hết hiệu lực và điều kiện gia hạn/chuyển nghĩa vụ | Mỗi lần tải trang được kéo dài vô hạn |
| Địa điểm/phạm vi | Kho, vùng hoặc tập nguồn dùng để xét đáp ứng | Mọi nguồn còn hàng đều giao được đến địa chỉ khách |

Nếu việc lộ số tồn chính xác không phù hợp, giao diện có thể dùng thông báo đủ/thiếu hoặc mức giới hạn theo chính sách; dữ liệu cần thiết để quyết định vẫn phải truy được. Không bắt buộc công khai toàn bộ tồn kho.

### 7.2. Tranh đơn vị cuối

Trong Q17, B-D còn 1. Hai giỏ có thể cùng được báo “đủ” trước khi giữ. Khi nhận yêu cầu chấp nhận, chỉ một giao dịch được cam kết đơn vị đó. Giao dịch còn lại phải có kết quả thiếu rõ ràng; không được tạo đơn đủ hàng chỉ vì dòng còn nhãn `AVAILABLE_AT_CHECK`.

Dòng thiếu cần chỉ ra lượng yêu cầu, kết quả không được chấp nhận và hành động hợp lệ: sửa lượng, bỏ dòng, chọn hàng thay bằng quyết định mới hoặc dừng. Nếu bỏ B-D làm M100 mất ngưỡng, phải tính lại và trình kết quả trước khi chấp nhận bản mới. Với dữ kiện gốc, L01 + L03 còn 790.000đ, mã không đủ ngưỡng, không quà/hỗ trợ giao, tổng 820.000đ. Không tự chốt bản này sau khi khách vừa đồng ý Q17 có B-D và quà.

### 7.3. Đừng chỉ giữ được hàng mua rồi vẫn hứa quà chưa giữ

Nếu G01 là một quyền lợi phải thực hiện khi chấp nhận, chỗ giữ quà cũng cần được xác nhận theo chính sách. Khi quà hết trước chấp nhận, chọn nhánh đã công bố: yêu cầu khách đồng ý không quà, lựa chọn quà thay hợp lệ hoặc dừng. Nếu sau chấp nhận mới phát hiện thiếu, đó là vấn đề thực hiện cam kết, không phải tự xóa G01 khỏi giỏ rồi coi nghĩa vụ đã biến mất.

Nếu cửa hàng dùng cơ chế quà không bảo đảm từ đầu, phải nói rõ mức cam kết ở đúng nơi khách quyết định. Không đổi nghĩa từ “quà đã xác nhận” sang “quà chỉ tham khảo” sau khi khách đặt.

## 8. Quan hệ giữa các dòng: bộ, quà và điều kiện chéo

Một dòng có thể không tự mua được độc lập. Thông tin dòng cần giữ được quan hệ thương mại thay vì chỉ có SKU và tiền.

### 8.1. Bộ và thành phần

Với một combo K1 gồm 1 bình và 2 chổi, cần phân biệt dòng thương mại khách mua và nghĩa vụ thành phần phải giao. Nếu hiển thị cả dòng cha K1 giá 500.000đ lẫn các dòng con, phải xác định dòng nào được cộng tiền. Không cộng cha 500.000đ rồi lại cộng giá phân bổ của con như khoản thu mới.

Các thông tin cần có khi áp dụng gồm: mã nhóm/bộ, vai trò cha/con, thành phần và tỷ lệ số lượng, cấu hình đã chọn, phần giá/giảm phân bổ và việc có được sửa riêng thành phần không. Đổi lượng cha từ 1 lên 2 phải tạo đúng nghĩa vụ 2 bình và 4 chổi, không tăng cha nhưng để con giữ lượng cũ.

### 8.2. Quà là dòng hàng thật, nhưng không phải tiền hàng đã trả

G01 cần có SKU, lượng, nguồn quyền QG1 và trạng thái lựa chọn/giữ/giao phù hợp. Tuy nhiên:

- Giá thu từ khách là 0đ, không lấy giá tham khảo để cộng tổng.
- Khách không tự sửa thành quà lượng 5 nếu chỉ có quyền một suất.
- Mất điều kiện dự kiến trước chấp nhận có thể làm quà bị rút khỏi báo giá mới; phải giải thích.
- Sau mua, quà đã giao cần được xử lý theo chính sách khi khách trả hàng mua. Không tự trừ giá tham khảo quà khỏi tiền hoàn.
- Cùng một SKU vừa mua thêm vừa được tặng phải tồn tại ở hai vai trò riêng; không gộp thành lượng 2 ở một dòng với một đơn giá gây hiểu lầm.

### 8.3. Thông tin phụ thuộc nên được truy vết có chọn lọc

Không cần sao chép mọi dòng đóng góp vào từng dòng quà. Có thể giữ mã quyết định và tập dòng/đơn vị làm căn cứ ở cấp xét quyền, rồi để quà tham chiếu. Điều quan trọng là khi khách hỏi “vì sao quà biến mất khi bỏ cốc?”, hệ thống giải thích được ngưỡng tiền hàng và phiên bản giỏ tương ứng, không chỉ trả “không hợp lệ”.

Trong Q17, L03 không xét ngưỡng M100 nhưng có đóng góp vào tổng tiền hàng ròng để xét quà và hỗ trợ giao. Chính sự khác nhau này cho thấy một cờ `eligible=true` duy nhất trên dòng không diễn tả đủ mọi chương trình.

## 9. Phiên bản, hành động sửa và phản hồi muộn

### 9.1. Dòng cần nằm trong một bản giỏ/báo giá nhất quán

Một kết quả giá nên gắn được với:

- Phiên bản giỏ và tập dòng/đơn vị được chọn.
- Báo giá hoặc quyết định định giá, thời điểm và hạn dùng nếu có.
- Ngữ cảnh liên quan: khách/quyền đang xét, địa chỉ/vùng, chào bán, tiền tệ, chương trình.
- Những thay đổi cần khách xác nhận trước khi chuyển thành cam kết.

Không ghép giá L01 của r17, trạng thái L02 của r18 và tổng giỏ r16 rồi trình như một bản hoàn chỉnh. Nếu tính lại chưa xong, phải thể hiện đang cập nhật/chưa đủ căn cứ checkout, thay vì để nút đặt mua sử dụng các con số khác nhau.

### 9.2. Phân biệt lặp thao tác và ý định mới

Ví dụ khách bấm tăng L01 từ 1 lên 2 một lần nhưng mạng gửi lại cùng thao tác. Kết quả phải vẫn là 2, không thành 3. Nếu khách chủ động bấm tăng hai lần, đó có thể là hai thao tác mới và kết quả là 3 nếu hợp lệ. Thiết kế yêu cầu cần xác định được ý định thao tác và phiên bản đang sửa; chỉ nói “chống trùng” là chưa đủ.

Đổi lượng thành một giá trị mong muốn cũng cần ngữ cảnh: tab A đang r17 đặt lượng 3; tab B đã r18 đặt lượng 1. Không mặc nhiên cho phản hồi chậm của tab A ghi đè lựa chọn mới mà không chính sách giải quyết xung đột. Đầu ra phải nói thao tác nào đã áp dụng, bản hiện tại là gì và khách cần đọc lại gì.

### 9.3. Dòng lỗi phải có hành động, không chỉ có màu đỏ

| Tình huống | Dữ kiện dòng nên giải thích | Hành động có thể phù hợp |
|---|---|---|
| Biến thể ngừng bán | Chính SKU đã chọn không còn mua được | Xóa dòng hoặc khách chọn biến thể mới |
| Lượng vượt giới hạn | Yêu cầu 3, hiện đề xuất tối đa 2, phạm vi giới hạn | Sửa lượng có xác nhận |
| Địa chỉ ngoài vùng | Hàng không giao đến ngữ cảnh mới | Đổi địa chỉ hoặc bỏ dòng |
| Giá thay đổi | Giá cũ/mới và tác động tổng | Khách đọc và xác nhận báo giá mới |
| Mã mất điều kiện | Chương trình nào, ngưỡng nào thiếu | Sửa giỏ/đổi mã hoặc tiếp tục không mã |
| Dòng quà chưa chọn | Có quyền một suất nhưng chưa chọn SKU bắt buộc | Chọn quà hoặc từ chối theo chính sách |
| Xung đột phiên bản | Dòng đã được sửa ở bản mới hơn | Đọc lại bản hiện tại rồi quyết định |

Trạng thái “không hợp lệ” không đồng nghĩa phải xóa mất lựa chọn của khách. Có thể giữ dòng làm thông tin để khách sửa, nhưng không được tính là đã chấp nhận mua hoặc tiếp tục giữ tiền/quyền không có căn cứ.

### 9.4. Luồng quyết định theo góc nhìn nghiệp vụ

```mermaid
flowchart TD
    A["Khách thêm hoặc sửa một dòng"] --> B["Nhận diện ý định, dòng và phiên bản"]
    B --> C{"Cùng thao tác đã xử lý?"}
    C -->|"Có"| D["Trả kết quả hiện tại của thao tác, không cộng lượng lần nữa"]
    C -->|"Không"| E{"Bản sửa còn áp dụng được?"}
    E -->|"Không"| F["Trả xung đột và bản hiện tại để khách xem lại"]
    E -->|"Có"| G["Kiểm tra hàng, lượng, vai trò và tập chọn mua"]
    G --> H["Tính lại giá, phân bổ, quà và phí có liên quan"]
    H --> I{"Có kết quả nhất quán và có thể mua?"}
    I -->|"Chưa"| J["Giữ lựa chọn cần sửa, nêu lỗi và hành động"]
    I -->|"Có"| K["Trình bản giỏ mới và thay đổi quyền lợi"]
    K --> L["Khi đặt: kiểm tra và giữ theo mốc chấp nhận"]
    L --> M{"Đủ nguồn lực và đúng bản khách đồng ý?"}
    M -->|"Không"| J
    M -->|"Có"| N["Tạo liên kết sang dòng đơn và bản chốt tiền, lượng, quyền"]
```

Sơ đồ không có nghĩa thao tác xem hoặc sửa giỏ tự giữ hàng. Bước giữ xuất hiện ở mốc đặt theo chính sách mẫu. Nếu cửa hàng có giữ ngay từ giỏ, phải bổ sung lượng/hạn/giải phóng thực sự, không chỉ đổi tên trạng thái trên màn hình.

## 10. Từ dòng giỏ sang dòng đơn và quyền hoàn

### 10.1. Chuyển cam kết, không sao chép tùy tiện một giao diện

Khi đơn được chấp nhận, cần liên kết chính xác dòng giỏ, bản giỏ/báo giá đã đồng ý và dòng đơn được tạo. Đơn có thể tách một dòng giỏ thành nhiều dòng thực hiện hoặc gom giao theo kho, nhưng phải bảo toàn:

- Hàng/cấu hình đã chấp nhận, đơn vị và lượng.
- Tổng tiền và các lớp ưu đãi của phần được chấp nhận.
- Căn cứ phân bổ theo dòng/đơn vị, kể cả đồng phần dư.
- Quyền quà, hỗ trợ phí và những nghĩa vụ còn phải thực hiện.
- Kết quả giữ hàng và liên kết điều phối phù hợp.

Tách kiện không được nhân tiền của dòng hay tạo thêm lượt ưu đãi. Một dòng giỏ bỏ chọn không tự nhiên biến thành dòng đặt mua chỉ vì nó vẫn tồn tại trên trang.

### 10.2. Ví dụ quyền hoàn từ bản đã chốt

Giả sử Q17 được chấp nhận nguyên vẹn, đủ hàng/quà được giữ; cửa hàng thu 900.000đ và giao đủ. Chính sách của nhánh này bảo lưu phần giá hàng còn giữ, không thu hồi ưu đãi đã phân bổ, không hoàn phí giao cho lần trả một phần và miễn thu hồi quà trong trường hợp được nêu. Khách trả **một bình U1** đủ điều kiện.

- Tiền hàng thực trả gán cho U1 là 233.513đ, nên quyền hoàn của đơn vị đó là 233.513đ.
- Không lấy giá niêm yết 300.000đ hoặc giá sau giảm sản phẩm 270.000đ làm tiền hoàn.
- Không chia 467.027đ thành hai khoản 233.514đ vì sẽ vượt tổng L01 một đồng.
- Sau khi hoàn thành công, tiền ròng cửa hàng còn giữ là 900.000 − 233.513 = 666.487đ. Số này khớp U2:233.514 + L02:172.973 + L03:250.000 + phí:10.000.
- Gửi lại cùng hồ sơ trả hoặc nhận hai thông báo thành công không được hoàn thêm. Trong khi khoản hoàn đang chờ, hạn mức đã dành cho nó phải được nhận diện để tránh lập khoản khác cho cùng đơn vị.

Nếu trả tiếp U2 theo cùng chính sách, hoàn 233.514đ; tổng hoàn L01 đúng 467.027đ. Quà và phí không tự thay đổi theo một quy tắc khác chưa được chấp nhận. Nếu chính sách thực tế có thu hồi quà/ưu đãi, phải mô tả nhánh khác cùng căn cứ và chấp thuận cần thiết, không trộn vào nhánh này.

### 10.3. Giỏ sau mua không phải sổ tiền lịch sử

Sau khi mua, giỏ có thể rỗng, có hàng mới hoặc đã được định giá theo chương trình mới. Dòng đơn vẫn phải giữ bản giá/cấu hình/quyền đã chốt. Không mở giỏ hiện tại để xác định lại giá U1 hoặc lấy hạng khách hiện tại làm lý do đổi phần hoàn của đơn cũ.

### 10.4. Tiền đến muộn không tự hồi sinh dòng đã hết quyền giữ

Nhánh độc lập: Q17 từng tạo ý định đặt nhưng chỗ giữ hết hiệu lực hợp lệ trước khi thu được tiền; toàn bộ lượng đã giải phóng, B-D đã được giao dịch khác giữ. Sau đó mới nhận một khoản thu thực sự 900.000đ của ý định cũ. Dòng từng được hiển thị đủ hàng không phải căn cứ giành lại B-D hoặc tự thay nó bằng hàng khác.

Chính sách mẫu chọn không thực hiện ý định cũ khi không còn đủ nguồn lực; ghi nhận khoản tiền đến muộn, lập một nghĩa vụ hoàn toàn bộ 900.000đ và theo dõi đến kết quả. Khi chưa có xác nhận hoàn thành công, chỉ được nói “đang hoàn”, không nói “đã hoàn”. Thông báo thu đến hai lần cho cùng giao dịch không nhân số thực thu, thông báo hoàn lặp không nhân số hoàn. Nếu khách muốn mua phương án khác, đó là bản đề nghị mới cần quyết định riêng.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả quan sát được

Các ca dưới đây dùng dữ kiện mẫu, trừ khi ca nêu rõ là nhánh riêng. Không cộng dồn tồn hay tiền giữa các ca độc lập.

| Mã | Điều kiện hoặc thao tác | Kết quả phải quan sát được |
|---|---|---|
| AC01 | Thêm cùng SKU/chào bán/vai trò/cấu hình hợp lệ hai lần có chủ ý | Gộp theo chính sách, lượng tăng đúng; một dòng ổn định, giá tính lại |
| AC02 | Hai SKU khác màu nhưng tên/ảnh gần giống | Hai dòng riêng, lựa chọn biến thể không bị ghi đè |
| AC03 | Cùng SKU khác người bán, hoặc một mua và một quà | Không gộp sai; tiền và nguồn quyền truy được riêng |
| AC04 | Đổi thứ tự hiển thị L01/L02 | Mã dòng, phần dư của U1 và tổng tiền không đổi chỉ vì thứ tự |
| AC05 | Mua 2 hộp, mỗi hộp 6 chiếc | Khách thấy đúng đơn vị; giá theo 2 hộp và nghĩa vụ 12 chiếc nhất quán |
| AC06 | Yêu cầu vượt giới hạn hoặc sai bước lượng | Giữ rõ yêu cầu/lỗi/đề xuất; chưa tự chấp nhận lượng khác |
| AC07 | L03 bỏ chọn ở lượng gốc | Chỉ L01/L02 tính tiền; M100 vẫn hợp lệ; không quà/hỗ trợ; tổng 670.000đ |
| AC08 | Tính Q17 đầy đủ | Giảm sản phẩm 60.000đ, M100 100.000đ; hàng ròng 890.000đ; tổng 900.000đ |
| AC09 | Hiển thị L01 sau hai lớp giảm | Có căn cứ 467.027đ, không trình phép nhân đơn giá ròng nguyên đồng sai |
| AC10 | Kiểm tra M100 | L03/G01 nhận 0đ; L01/L02 nhận 72.973/27.027đ, tổng đúng 100.000đ |
| AC11 | Đổi L01 còn 1 ở nhánh r18 | M100 mất ngưỡng, quà/hỗ trợ mất, tiền hàng 720.000đ, tổng 750.000đ |
| AC12 | B-D bị giao dịch khác giữ sau báo giá | Không tạo đơn đủ hàng dựa trên kiểm tra cũ; nêu thiếu và yêu cầu quyết định mới |
| AC13 | Khách đồng ý bỏ L02 sau AC12 theo bản mới | Tính lại ra 820.000đ, không còn quà/hỗ trợ; không lấy tổng cũ để thu |
| AC14 | G01 hết trước chấp nhận | Không tự hứa quà hoặc thay quà; khách có lựa chọn theo chính sách |
| AC15 | Bấm tăng một lần nhưng gửi lại cùng thao tác | Lượng chỉ tăng một lần, kết quả và phiên bản được trả rõ |
| AC16 | Hai thao tác tăng thực sự khác nhau | Không nhầm thao tác mới với gửi lại; tăng hai lần nếu lượng hợp lệ |
| AC17 | Phản hồi r17 đến sau r18 | Không thay tổng/ưu đãi hiện tại bằng dữ liệu cũ hoặc ngầm xác nhận Q17 |
| AC18 | Đổi địa chỉ sang vùng không phục vụ một dòng | Dòng chỉ rõ vấn đề; phí và khả năng giao được xét lại trước chấp nhận |
| AC19 | Khách sửa lượng cha combo K1 | Con thay theo tỷ lệ, không cộng tiền cha và tiền phân bổ con hai lần |
| AC20 | Gửi đặt cùng ý định sau khi đã có đơn | Trả đúng đơn/bản chốt liên quan, không thêm đơn, giữ hàng hoặc lượt quà |
| AC21 | Q17 đã thu/giao, trả U1 theo chính sách mục 10.2 | Quyền hoàn 233.513đ; sau thành công tiền ròng còn 666.487đ |
| AC22 | Cùng hồ sơ U1 gửi lại khi hoàn đang chờ/thành công | Một nghĩa vụ và một kết quả tiền; không hoàn trùng hay cấp thêm quà |
| AC23 | Trả U2 tiếp sau U1 theo cùng chính sách | Hoàn thêm 233.514đ; tổng L01 đúng 467.027đ, không lệch một đồng |
| AC24 | Tiền thực thu cũ đến sau giải phóng như mục 10.4 | Không hồi sinh giữ hàng; một nghĩa vụ hoàn 900.000đ, trạng thái chờ/thành công tách rõ |

Bên cạnh kết quả số, người kiểm thử cần đối chiếu thông tin khách thấy với sổ quyết định và trạng thái thực sự. Một màn hình tổng đúng nhưng nhãn quà sai, một đơn đúng tiền nhưng giữ hàng hai lần hoặc một hồ sơ “đã hoàn” chưa có kết quả thực đều chưa đạt.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong e-commerce | Cách sửa |
|---|---|---|
| Dùng SKU hoặc tên làm toàn bộ định danh dòng | Gộp người bán, cá nhân hóa hoặc vai trò quà/mua không tương đương | Dòng ổn định và quy tắc gộp dựa trên các khác biệt thương mại |
| Chỉ có một trường `price` không định nghĩa | Trừ giảm hai lần hoặc hiển thị giá không khớp tổng | Tách lớp giá, nói rõ giá đơn vị thuộc mốc nào |
| Lưu tổng tiết kiệm mà mất nguồn giảm | Không biết dòng nhận mã nào, mất điều kiện vì sao | Giữ mã quyết định/nguồn và phân bổ từng lớp |
| Cho mọi chương trình dùng một cờ đủ điều kiện | L03 bị loại khỏi cả quà dù chỉ không thuộc M100 | Mỗi chương trình có tập xét ngưỡng và tập nhận riêng |
| Nhân đơn giá ròng đã làm tròn với lượng | L01 lệch đồng, hoàn hai đơn vị vượt thực trả | Giữ tổng và phân bổ đơn vị ổn định |
| Coi hiện diện trong giỏ là được chọn mua | Đơn có thêm hàng khách không định thanh toán | Tách tập tồn tại và tập được chọn, tính lại trên đúng tập |
| Âm thầm hạ lượng khi thiếu tồn | Khách nghĩ đặt đủ nhưng thực nhận thiếu | Giải thích đề xuất và xin quyết định theo chính sách |
| Coi nhãn có hàng là chỗ giữ | Hai giỏ cùng được hứa món cuối | Tách kiểm tra với kết quả giữ và hạn giữ thực sự |
| Sửa một dòng nhưng giữ ưu đãi/phí cũ ở dòng khác | Tổng mới không có căn cứ và quà sai ngưỡng | Tính lại toàn bộ các phụ thuộc trong cùng bản báo giá |
| Gộp quà và hàng mua cùng SKU | Lẫn phần đã trả tiền với quyền nhận miễn phí | Vai trò, nguồn quyền và dòng liên kết riêng |
| Cộng cả dòng cha và giá phân bổ con | Thu tiền combo hai lần | Xác định tầng cộng tổng và tầng trình bày/đối chiếu |
| Cho phản hồi cũ ghi đè bản mới | Khách đồng ý một bản nhưng cửa hàng xử lý bản khác | Gắn phiên bản, xử lý xung đột và phản hồi muộn rõ ràng |
| Dùng giỏ hiện tại để tính hoàn đơn cũ | Giá/ưu đãi mới viết lại quyền lịch sử | Chuyển và bảo toàn bản chốt sang dòng đơn |
| Gọi mọi sự kiện gửi lại là giao dịch mới | Tăng lượng, tạo đơn/giữ/hoàn trùng | Phân biệt ý định mới với lần gửi lại, giữ liên kết xuyên vòng đời |

## Bài thực hành

Mỗi bài độc lập, không sử dụng tồn, tiền hay trạng thái đã thay đổi ở bài trước. Tự ghi các nhóm thông tin cần có trước khi mở phần gợi ý.

### Bài 1. Nhận diện đúng dòng và đơn vị

Một giỏ có năm lần thêm:

1. Một hộp khẩu trang SKU K-X, 10 chiếc/hộp, chào bán S1, mua lẻ.
2. Hai hộp K-X cùng S1, cùng cấu hình và vai trò như lần 1.
3. Một chiếc K-X bán lẻ theo chào bán khác của S1; cửa hàng có mô hình SKU dùng chung nhưng đơn vị/chào bán khác.
4. Một hộp K-X của S2.
5. Một hộp K-X được tặng theo quyền Q9; không thu tiền.

Chính sách gộp cho phép gộp khi giống SKU, chào bán/người bán, đơn vị và vai trò; quà không gộp hàng mua. Yêu cầu:

1. Xác định số dòng sau gộp và lượng/đơn vị từng dòng.
2. Chỉ ra thông tin nào không thể dùng tên/ảnh thay thế.
3. Nếu lần thêm thứ 2 bị gửi lại cùng ý định sau khi đã thành công, lượng phải là bao nhiêu? Nếu khách chủ động thêm mới 2 hộp lần nữa thì sao?

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

1. Có bốn dòng. Lần 1/2 gộp thành 3 hộp mua từ S1, tương ứng 30 chiếc phải giao; lần 3 là 1 chiếc theo chào bán khác; lần 4 là 1 hộp từ S2; lần 5 là 1 hộp quà Q9.
2. Quy cách, chào bán/người bán và vai trò không thể suy từ ảnh hoặc tên.

3. Gửi lại đúng lần thêm thứ 2 không làm 3 hộp thành 5 hộp. Một ý định thêm mới 2 hộp thực sự khác có thể làm dòng S1 thành 5 hộp nếu hợp lệ, sau khi xét lại giới hạn và giá. Cần nhận diện được ý định/thao tác và kết quả áp dụng, không chỉ lưu lượng cuối rồi đoán.

</details>

### Bài 2. Tự lập sổ giá và phát hiện phụ thuộc

Giỏ mới có A:2 chiếc, giá gốc 180.000đ/chiếc, giảm sản phẩm 10.000đ/chiếc; B:1 chiếc giá 160.000đ, không giảm sản phẩm; C:1 chiếc giá 100.000đ, không giảm sản phẩm. Tất cả được chọn.

Mã V50 giảm 50.000đ trên A/B nếu nền sau giảm sản phẩm A/B ít nhất 500.000đ; phân bổ tỷ lệ, phần nguyên rồi đồng dư theo số lẻ lớn hơn, hòa theo định danh A trước B. Quà Q nhận một suất khi hàng ròng ít nhất 540.000đ. Phí 25.000đ, được hỗ trợ 15.000đ nếu hàng ròng ít nhất 550.000đ. C không xét/nhận mã nhưng có tính ngưỡng quà và giao. Không thuế hay phí khác.

1. Tính giá dòng, phân bổ V50 và tổng khách dự kiến trả.
2. Xác định quà và phí hỗ trợ.
3. Khách bỏ chọn C: những thông tin nào thay đổi? Tính tổng mới.
4. Nêu cách thể hiện A nếu hai đơn vị mang phần giảm lệch nhau một đồng.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

1. A sau giảm sản phẩm là 340.000đ, B 160.000đ, nền mã đúng 500.000đ. V50 chia A 34.000đ và B 16.000đ; không có đồng dư ở dữ kiện này. A ròng 306.000đ, B 144.000đ, C 100.000đ; hàng ròng 550.000đ.
2. Đủ quà và hỗ trợ giao, phí khách trả 10.000đ, tổng 560.000đ.

3. Bỏ chọn C không làm mất V50 vì nền A/B vẫn 500.000đ. Hàng ròng được chọn còn 450.000đ; mất quà, mất hỗ trợ, phí 25.000đ, tổng 475.000đ. C vẫn có thể còn trong giỏ nhưng không nằm trong lần đặt này. Cần cập nhật tập chọn, quyết định quà/phí, báo giá và giải thích, không chỉ trừ 100.000đ khỏi tổng cũ.

4. Ở dữ kiện gốc, mỗi A ròng 153.000đ. Nếu một bộ dữ kiện khác phát sinh đồng dư, phải giữ tổng và phần gán từng đơn vị; có thể hiển thị đơn giá sau giảm sản phẩm và giảm mã theo dòng, không ép một đơn giá ròng nguyên đồng nhân 2 sai tổng. Không tự thêm đồng dư vào bài vốn không có phần lẻ.

</details>

### Bài 3. Món cuối, yêu cầu lặp và quyền hoàn

Một giỏ độc lập có L-A:2 chiếc A, 210.000đ/chiếc sau mọi giảm cấp sản phẩm; L-B:1 chiếc B, 180.000đ. Mã X60 giảm 60.000đ cho A/B trên nền 600.000đ, phân bổ tỷ lệ chính xác không có phần lẻ. Quà G giá thu 0đ, một suất nếu hàng ròng ít nhất 500.000đ. Phí khách trả cố định 20.000đ. Tất cả được chọn; không nguồn tiền hay ưu đãi khác. B chỉ còn một chiếc.

1. Lập sổ tiền của từng dòng, phân bổ mỗi A và tổng.
2. Giỏ khác giữ được B trước mốc chấp nhận. Đặc tả dòng và quyết định cần có; có được tự tạo đơn thiếu B theo tổng cũ không?
3. Nhánh độc lập: giỏ này giữ đủ và được chấp nhận, khách thanh toán/giao đủ. Chính sách bảo lưu phân bổ hàng giữ, không hoàn phí cho trả một phần và miễn thu hồi quà ở nhánh này. Khách trả một A đủ điều kiện; lệnh hoàn đang chờ rồi có hai thông báo thành công. Tính quyền hoàn và tiền ròng sau hoàn; nêu dữ liệu tránh lặp.
4. Nhánh độc lập khác: chỗ giữ cũ hết hạn hợp lệ trước thu, toàn bộ hàng đã giải phóng, B thuộc giao dịch khác; một khoản tiền thực thu toàn bộ tổng cũ đến muộn. Chính sách không thực hiện bản cũ khi thiếu hàng. Dòng cũ có được tự phục hồi không? Theo dõi tiền thế nào?

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

1. Nền A là 420.000đ, B là 180.000đ. X60 chia A 42.000đ, B 18.000đ. A ròng 378.000đ, mỗi đơn vị 189.000đ; B ròng 162.000đ. Hàng ròng 540.000đ, đủ quà; tổng 560.000đ.

2. B bị giữ trước chấp nhận phải làm kết quả kiểm tra cũ không còn đủ căn cứ. Hiển thị thiếu B và các lựa chọn hợp lệ, tính lại báo giá nếu khách đổi tập hàng, đồng thời xét lại mã/quà. Không tự tạo đơn thiếu B bằng tổng 560.000đ hoặc tự thay SKU. Giỏ khác có thể cùng được báo đủ trước đó nhưng chỉ một giao dịch được cam kết chiếc cuối.

3. Nhánh đã thu/giao đủ: trả một A có quyền hoàn 189.000đ. Khi đang chờ, nhận diện khoản đã dành cho đúng đơn vị/hồ sơ; sau hai thông báo cùng giao dịch, chỉ một khoản hoàn thành công 189.000đ. Tiền ròng 371.000đ = A còn giữ 189.000 + B 162.000 + phí 20.000. Giữ liên kết bản chốt, dòng/đơn vị, hồ sơ trả, nghĩa vụ hoàn và giao dịch kết quả; không tính từ giá giỏ hiện tại.

4. Nhánh tiền muộn: không tự phục hồi lượng giữ hay quyền thực hiện cũ. Ghi một khoản thu 560.000đ của ý định cũ và một nghĩa vụ hoàn toàn bộ 560.000đ theo chính sách đã cho; phân biệt đang hoàn và thành công. Lặp thông báo không nhân tiền. Nếu khách muốn phương án mua mới, trình và chấp nhận một bản mới riêng, không lấy tiền muộn làm sự đồng ý thay hàng.

</details>

### Bài 4. Thiết kế hồ sơ dòng có phần dư, nhiều vai trò và hoàn đang chờ

Tình huống độc lập: giỏ D4/r8 có A của S1:2 chiếc, 199.999đ/chiếc; B của S1:1 chiếc, 200.001đ; C của S2:1 chiếc, 150.000đ **không được chọn**. Không có giảm sản phẩm. Các chào bán khác nhau được giữ riêng. Dòng G là quà 0đ, cùng SKU vật lý với A nhưng nguồn quyền Q4 và vai trò khác; G không gộp vào dòng A và không đóng góp ngưỡng.

V50 giảm 50.000đ trên A/B nếu nền A/B được chọn ít nhất 599.999đ. Phân bổ theo tỷ trọng, lấy phần nguyên rồi cấp đồng dư theo số lẻ lớn hơn. Trong dòng A, phần giảm chia đều; đồng dư giảm của dòng thuộc A-U1 trước A-U2. Quà Q4 có một suất khi hàng ròng được chọn ít nhất 540.000đ. Phí gốc 30.000đ, hỗ trợ 20.000đ chỉ nếu hàng ròng ít nhất 550.000đ. Không thuế hay nguồn tiền khác.

Ca chính giữ đủ, được chấp nhận, thu và giao đủ cả hàng mua lẫn quà. Chính sách bảo lưu giá các món giữ, miễn thu hồi quà và không hoàn phí khi trả một phần. A-U1 được chấp nhận trả; khoản hoàn cho U1 đang chờ. Đồng nghiệp mở hồ sơ khác cũng yêu cầu hoàn U1; sau đó có hai thông báo thành công cùng khoản hoàn đầu tiên.

1. Lập bảng theo dòng và A-U1/U2: tập chọn, nền mã, phần V50, tiền ròng, quyền quà, phí và tổng phải thu. Chỉ ra kiểm tra biên một đồng.
2. Đề xuất tối thiểu sáu nhóm thông tin hoặc liên kết của hồ sơ dòng để xác nhận D4/r8 và chuyển sang đơn; phân biệt A mua, G tặng và C bỏ chọn.
3. Tính quyền hoàn U1, hạn mức khi đang chờ và tiền ròng sau hai thông báo. Nêu cách giải quyết hồ sơ thứ hai cùng U1, không chỉ dựa vào hai mã hồ sơ khác nhau.
4. Viết hai Given–When–Then: một cho thứ tự hiển thị đổi nhưng phân bổ không đổi; một cho lần đặt gửi lại sau khi đơn đã tạo.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

1. Nền A = 399.998đ, B = 200.001đ; tổng 599.999đ, vừa đủ V50. Phần lý tưởng của A là 33.333 + 133.333/599.999đ; của B là 16.666 + 466.666/599.999đ. Lấy phần nguyên còn thiếu một đồng, cấp cho B vì phần lẻ lớn hơn: A nhận 33.333đ, B 16.667đ. A ròng 366.665đ, B 183.334đ; hàng ròng 549.999đ. Đủ quà Q4 nhưng **thiếu một đồng** so với ngưỡng hỗ trợ giao, nên phí khách trả 30.000đ, tổng 579.999đ. A-U1 nhận 16.667đ giảm nên ròng 183.332đ; A-U2 nhận 16.666đ giảm nên ròng 183.333đ. C không xét ngưỡng, không nhận giảm và không cộng tổng; G được giao một chiếc giá thu 0đ. Không cộng giá C để làm giỏ vượt ngưỡng hoặc lấy SKU G để gộp vào A.
2. Cần: định danh giỏ/dòng ổn định và chào bán/người bán; SKU/đơn vị/cấu hình; vai trò cùng nguồn Q4 và liên kết quà; lượng yêu cầu/chấp nhận và cờ chọn; bản r8/báo giá/ngữ cảnh quyết định; các lớp tiền và phần dư U1/U2; kết quả giữ/hạn/điều kiện chuyển thực hiện; ánh xạ dòng đơn và căn cứ thanh toán/trả. Tối thiểu sáu nhóm nhưng nhóm thiếu phải được giải thích theo thiết kế, không thể bỏ giá đơn vị và phần dư rồi vẫn khẳng định đủ tính hoàn. Nếu dùng một nguồn tồn chung cho A và G, lượng giữ vật lý tương ứng phải gồm hai A mua và một G tặng, không chỉ hai chiếc vì cùng SKU.
3. U1 được hoàn 183.332đ. Khi khoản này đang xử lý, quyền của chính U1 đã dành hết cho nghĩa vụ đó; hồ sơ thứ hai không có thêm 183.332đ chỉ vì mang mã khác. Phải trả kết quả đã có hoặc đưa hồ sơ trùng về liên kết nghĩa vụ hiện hữu theo quy trình, không phát lệnh mới. Hai thông báo cùng giao dịch chỉ làm tổng hoàn thành công 183.332đ. Tiền ròng 579.999 − 183.332 = 396.667đ, khớp U2 183.333 + B 183.334 + phí 30.000. C không biến thành hàng còn giữ của đơn, G không sinh tiền hoàn riêng; miễn thu hồi quà là giả định đã cho, không suy từ giá tham khảo.
4. Ca thứ nhất: **Given** r8 đã chốt A-U1/U2 183.332/183.333đ, **When** khách đổi thứ tự hiển thị B/A, **Then** các mã dòng/đơn vị và phần dư không đổi, tổng vẫn 579.999đ. Ca thứ hai: **Given** ý định I4 đã tạo đơn O4 với đúng r8 và giữ đủ, **When** cùng I4/nội dung được gửi lại, **Then** trả O4/trạng thái hiện tại; không thêm dòng, lượng giữ, suất Q4 hay lần thu. Đây là tiêu chí quyết định nghiệp vụ, không phải tuyên bố một nền tảng cụ thể tự cung cấp toàn bộ bảo đảm này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao SKU và vị trí dòng trên màn hình đều không đủ thay thế định danh ý định mua?
2. Lượng yêu cầu, lượng được chọn thanh toán và lượng đã giữ có thể khác nhau không? Cần nói gì với khách khi chúng khác nhau?
3. Một dòng không nhận mã M100 có nhất thiết không đóng góp xét quà hoặc hỗ trợ giao không?
4. Vì sao tổng ròng của dòng có thể đúng dù không có một đơn giá ròng nguyên đồng nhân lượng bằng đúng tổng?
5. Nếu tổng giỏ không đổi nhưng phần mã chuyển từ dòng A sang B, có thể coi hai bản là tương đương để hoàn tiền không?
6. Một khoản thu thành công đến sau hết giữ có tự chứng minh dòng cũ còn được giao không? Cần tách những quyết định nào?

<details>
<summary>Gợi ý tự đối chiếu câu hỏi tự kiểm tra</summary>

1. SKU nhận diện mặt hàng nhưng chưa tách người bán, cấu hình hoặc vai trò mua/quà; vị trí có thể đổi khi sắp xếp. Cần định danh nghiệp vụ cùng quy tắc gộp, và ánh xạ sang khóa thực tế của nền tảng khi triển khai.
2. Có. Giỏ có thể giữ yêu cầu 3 nhưng chỉ chọn mua 2, còn chưa có giữ nào. Phải nêu rõ đề xuất/giới hạn và mức cam kết; không âm thầm coi sửa lượng hay kiểm tra khả dụng là khách đã đồng ý hoặc đã được dành hàng.
3. Không. Mỗi chương trình có tập xét ngưỡng và tập nhận riêng. L03 trong Q17 nhận 0đ M100 nhưng vẫn đóng góp hàng ròng để xét quà/giao; một cờ đủ điều kiện chung sẽ làm mất khác biệt này.
4. Phân bổ đến đồng có thể tạo hai đơn vị lệch một đồng, như 233.513/233.514đ của L01. Tổng và phân bổ ổn định mới bảo toàn tiền; giá trung bình làm tròn chỉ dùng khi không đánh tráo tổng hoặc quyền hoàn.
5. Không mặc nhiên tương đương. Khi chỉ trả A, quyền hoàn có thể thay đổi dù tổng hai dòng không đổi. Cần nhận diện phiên bản/phân bổ cùng nội dung khách chấp nhận và giữ bản đó ở đơn; không so sánh chỉ một con số tổng.
6. Không. Thu tiền, quyền thực hiện, kết quả giữ và nghĩa vụ hoàn là các quyết định riêng. Ca đã giải phóng và thiếu B-D chọn không thực hiện: ghi tiền thực thu, theo dõi hoàn toàn bộ, không giành lại tồn hay tự đổi hàng; nếu có phương án mới thì cần quyết định mới.

</details>

## Checklist nghiệm thu

- [ ] Kiểm tra cùng SKU nhưng khác người bán, cấu hình, đơn vị hoặc vai trò không bị gộp trái chính sách.
- [ ] Đổi thứ tự hiển thị và đọc lại giỏ vẫn sửa đúng mã dòng/đơn vị, không chuyển đồng phần dư sang hàng khác.
- [ ] Mỗi dòng giải thích được hàng phải giao, lượng yêu cầu, tập được chọn và mức được chấp nhận.
- [ ] Đối chiếu lớp giá, nguồn giảm, tập xét ngưỡng và tập nhận cho từng chương trình; không trừ giảm hai lần.
- [ ] Cộng các phần giảm bằng tổng mã, các đơn vị bằng tổng dòng và các dòng được chọn cộng đúng tiền hàng.
- [ ] Kiểm thử ngay dưới/bằng/trên ngưỡng quà và hỗ trợ giao, kể cả biên một đồng và dòng bỏ chọn.
- [ ] Quà có SKU/lượng/nguồn quyền riêng, không gộp vào hàng mua cùng SKU hay tạo tiền hoàn từ giá tham khảo.
- [ ] Đổi lượng, tập chọn hoặc địa chỉ tính lại đầy đủ các phụ thuộc trong cùng bản báo giá; phản hồi cũ không ghi đè bản mới.
- [ ] Hai giỏ cùng báo đủ cho món cuối chỉ có một giao dịch được cam kết; chấp nhận thiếu phải theo một quyết định mới rõ ràng.
- [ ] Gửi lại sửa lượng hoặc đặt cùng ý định không nhân lượng, đơn, giữ, suất quà hay lần thu.
- [ ] Từ dòng giỏ truy được dòng đơn, phân bổ lịch sử, hồ sơ trả và nghĩa vụ hoàn; khoản chờ chiếm hạn mức đúng đơn vị.
- [ ] Kiểm chứng thu muộn sau giải phóng không phục hồi cam kết giả; nhãn đang hoàn và đã hoàn khớp kết quả tiền thực sự.

## Ghi nhớ

Một dòng giỏ được thiết kế tốt phải giúp khách nhận ra đúng hàng, hiểu đúng phần tiền và biết đúng mức cam kết. Khi thông tin dòng nối được với bản giỏ, quyết định quyền, kết quả giữ và dòng đơn, những tình huống khó như tranh món cuối, gửi lại hay trả một đơn vị mới có thể giải thích bằng cùng một bộ dữ kiện, thay vì sửa tổng tiền bằng phỏng đoán.

## Tài liệu tham khảo

Các nguồn sau giúp đối chiếu mô hình của nền tảng, không biến chính sách giả định trong bài thành chính sách chung. Khi triển khai, phải kiểm tra phiên bản tài liệu và ánh xạ định danh nghiệp vụ sang khóa của hệ thống thực tế; không mặc nhiên mọi khóa dòng đều bất biến qua thay đổi.

1. [Shopify Storefront API — CartLine](https://shopify.dev/docs/api/storefront/latest/objects/CartLine). Tra cứu cách tách hàng, số lượng, chi phí, thuộc tính và phân bổ giảm trên dòng; chi phí giỏ còn có thể thay đổi ở checkout.
2. [Shopify Ajax API — Cart API reference](https://shopify.dev/docs/api/ajax/reference/cart). Tra cứu thao tác thêm/sửa dòng, thuộc tính và nhận diện dòng trong giỏ; đối chiếu trước khi giả định một SKU luôn ứng với một dòng.
3. [commercetools — Carts](https://docs.commercetools.com/api/projects/carts). Tra cứu cấu trúc giỏ, dòng hàng, giá, bản phiên bản và thao tác tính lại; dùng để so sánh lựa chọn mô hình, không suy giỏ có hàng là đã giữ tồn.
