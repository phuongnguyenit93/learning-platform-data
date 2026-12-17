# Xác định công thức tiền hàng cho từng dòng giỏ hàng

> **Trọng tâm:** Đặc tả tiền hàng của đúng dòng mua từ lượng, giá áp dụng và các khoản giảm đến thuế, làm tròn và phần được hoàn. **Nguyên tắc cốt lõi:** Mỗi tầng tiền phải có tên và căn cứ riêng; trước cam kết tính lại theo ngữ cảnh được xác nhận, sau cam kết bảo toàn phân bổ lịch sử thay vì lấy giỏ hiện tại viết lại giao dịch cũ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định khóa dòng, đơn vị bán, miền số lượng và hợp đồng giá để chọn đúng phép tính tiền nền.
2. Tính và đối chiếu các tầng tiền `A`, `L`, `B`, `C`, `N`, `T`, `H`, phân biệt tiền hàng với phí và nguồn thanh toán.
3. Thiết kế phân bổ ưu đãi và phần dư làm tròn sao cho tổng tiền dòng bằng tổng tiền hàng đã xác nhận.
4. Phân xử đổi giỏ trước cam kết với trả một phần sau mua, tính nghĩa vụ hoàn từ đúng lượng và tiền lịch sử.
5. Kiểm chứng công thức trong các ca tranh lượng cuối, gửi lại yêu cầu và phản hồi muộn mà không tạo cam kết hoặc khoản tiền trùng.

## 1. Một dòng giỏ hàng phải giải thích được một khoản tiền

Giỏ có ba chiếc áo và hai bình nước không chỉ cần một tổng thanh toán đúng. Cửa hàng còn phải giải thích được tiền của từng dòng khi khách tăng số lượng, bỏ một chiếc, đổi biến thể, mất quyền dùng mã giảm giá hoặc trả một phần sau mua. Nếu hệ thống chỉ lưu tổng đơn, các phép tính ban đầu có thể trông hợp lý nhưng không còn đủ căn cứ để xác định số phải thu hoặc được hoàn cho một chiếc áo.

Bài học tập trung vào **công thức tiền hàng của một dòng giỏ**, từ số lượng và giá áp dụng đến giảm giá trực tiếp, ưu đãi giỏ phân bổ và thuế của dòng. Phí giao hàng, phí dịch vụ và nguồn thanh toán chỉ được đưa vào khi cần xác định ranh giới: khoản nào thực sự thuộc tiền hàng, khoản nào chỉ ảnh hưởng tổng cần thanh toán. Các thuế suất, ngưỡng ưu đãi và chính sách hoàn trong ví dụ đều là **giả định học tập**, không phải quy định pháp luật hay mặc định của một nền tảng.

Sau bài học, người phân tích cần bàn giao được ba thứ:

1. Một hợp đồng tính tiền cho mỗi loại dòng: đầu vào, công thức, thứ tự, cơ sở làm tròn và kết quả có tên rõ ràng.
2. Bộ số liệu đối chiếu từ giá một đơn vị bán đến tiền hàng cả dòng, cả giỏ và phần được hoàn.
3. Các ca kiểm thử chứng minh cùng ý định mua không bị tính tiền hoặc giữ tồn hai lần khi có cạnh tranh và yêu cầu gửi lại.

Điểm xuất phát không phải là “giá nhân số lượng” bằng mọi giá. Trước hết phải biết **giá nào, cho đơn vị nào, của lựa chọn bán nào và ở thời điểm nào**. Chỉ sau khi những câu hỏi này được trả lời, phép nhân mới mang đúng nghĩa nghiệp vụ.

## 2. Xác định đúng dòng trước khi chọn công thức

### 2.1. Dòng giao diện, dòng tính tiền và dòng giao dịch

Một thẻ áo có màu đen và trắng không phải là một đơn vị tính tiền duy nhất. Áo đen cỡ M của nhà bán S1 có thể khác áo đen cỡ L, hoặc cùng biến thể ở nhà bán S2, về giá, tồn, lịch giao và quyền ưu đãi. Một khối giao diện có thể gộp chúng để dễ nhìn, nhưng không được vì thế mà làm mất ranh giới tiền.

| Cấp thông tin | Câu hỏi cần trả lời | Điều không được suy diễn |
|---|---|---|
| Sản phẩm cha | Khách đang xem mẫu hàng nào? | Giá thấp nhất của mẫu áp cho mọi biến thể |
| Biến thể | Màu, cỡ, dung lượng hoặc quy cách nào? | Cùng biến thể là cùng nhà bán và cùng giá |
| Chào bán | Ai bán, theo điều kiện và đơn vị bán nào? | Có thể lấy giá S1 rồi lấy tồn hoặc giao của S2 |
| Dòng giỏ | Khách đang yêu cầu lượng nào của lựa chọn bán đó? | Thêm vào giỏ đã giữ giá hoặc giữ tồn |
| Dòng đơn đã nhận | Cửa hàng đã chấp nhận lượng và tiền nào? | Có thể dùng giá giỏ hiện tại để viết lại quá khứ |

Dòng tính tiền cần tối thiểu định danh được biến thể, chào bán, đơn vị bán, số lượng và ngữ cảnh giá. Nếu khách chọn thêm dịch vụ khắc tên, hệ thống phải chốt dịch vụ là thành phần giá của cùng dòng hay một dòng phụ có liên kết. Không vừa cộng phụ phí vào đơn giá áo vừa thêm một dòng dịch vụ thu tiền lần nữa.

### 2.2. Khi nào có thể gộp hai dòng?

Hai dòng cùng SKU chỉ được gộp nếu chính sách cho phép và việc gộp không làm mất thông tin ảnh hưởng đến tiền hoặc thực hiện. Những điều cần xét gồm nhà bán, đơn vị bán, cấu hình tùy chọn, nguồn giá, thuế, lịch giao và điều kiện khuyến mãi. Ngược lại, hai dòng được giữ riêng trên giao diện vẫn có thể được **gộp lượng để xét một bậc giá** nếu quy tắc nêu rõ phạm vi đó.

Ví dụ, hai dòng cùng bình B500, cùng nhà bán và đơn vị chiếc, có lượng hai và ba. Chính sách có thể gộp thành năm chiếc để xét bậc giá rồi phân bổ lại kết quả. Nếu một dòng thuộc nhà bán khác hoặc một dòng là thùng sáu chiếc, không được cộng thẳng `2 + 3` rồi áp bậc như thể cùng một đơn vị. Cần quy tắc quy đổi và quyền gộp được xác nhận trước.

**Gộp để hiển thị, gộp lượng để xét giá và gộp thành dòng đơn là ba quyết định khác nhau.** Công thức phải ghi rõ quyết định nào đang được dùng.

## 3. Từ số lượng và đơn giá đến tiền hàng nền

### 3.1. Hợp đồng đầu vào của số lượng

Số lượng phải có đơn vị và miền giá trị hợp lệ. Với hàng bán theo chiếc, ba là ba chiếc; với lốc sáu chai, ba có thể là ba lốc chứ không phải ba chai. Hàng cân có thể cho số thập phân theo bước lượng đã công bố. Không mặc định mọi hàng đều dùng số nguyên, nhưng cũng không tự cho phép `1,5 chiếc` chỉ vì hệ thống lưu được số thập phân.

| Đầu vào | Quy tắc mẫu cần đặc tả | Kết quả không hợp lệ |
|---|---|---|
| Số lượng | Dương, đúng kiểu và đúng bước của đơn vị bán | Chặn xác nhận lượng sai, không âm thầm làm tròn |
| Đơn vị bán | Chiếc, bộ, lốc hoặc kg gắn với chào bán | Yêu cầu chọn lại nếu không xác định được |
| Hệ số quy đổi | Chỉ dùng bản quy đổi phù hợp với quy cách đã chọn | Không lấy hệ số của quy cách khác |
| Lượng tối thiểu/tối đa | Có phạm vi theo dòng, SKU hoặc khách | Báo giới hạn và lượng được đề nghị, không tự đặt hộ |
| Số lượng được báo giá | Phải tương ứng với lượng khách chuẩn bị xác nhận | Báo giá cũ không bảo đảm tổng của lượng mới |

Số lượng bằng không không tạo thành một dòng miễn phí. Theo hợp đồng mẫu, thao tác giảm lượng về 0 được hiểu là yêu cầu xóa dòng có chủ đích; bản tính tiếp theo không còn dòng đó. Lượng âm bị từ chối, không biến thành tiền âm để bù vào dòng khác. Quà tặng có giá phải thu bằng không là một loại quyền lợi riêng, cần căn cứ chương trình, không phải cách xử lý lỗi thiếu giá.

### 3.2. Công thức một giá cho toàn bộ lượng

Với dòng có giá cố định trên mỗi đơn vị bán:

```text
A_i = q_i × p_i

q_i: số lượng hợp lệ của dòng i, theo đơn vị bán đã chọn
p_i: đơn giá áp dụng cho một đơn vị bán, cùng tiền tệ và cơ sở thuế
A_i: tiền hàng nền của dòng, trước các khoản giảm chưa nằm trong p_i
```

Nếu áo có giá bán áp dụng 300.000đ/chiếc, ba chiếc có tiền nền 900.000đ. Giá niêm yết để so sánh 350.000đ không tham gia phép nhân để thu tiền. Chênh lệch giữa giá niêm yết và giá bán không được tự cộng thành một khoản giảm mới nếu giá 300.000đ đã là đầu ra sau điều chỉnh đó.

Tương tự, nếu giá của bình là 480.000đ/lốc sáu chiếc và khách mua hai lốc, tiền nền là 960.000đ. Có thể trình bày đơn giá quy đổi 80.000đ/chiếc để so sánh, nhưng dòng mua vẫn là hai lốc. Không lấy 480.000đ nhân mười hai chiếc, cũng không lấy 80.000đ nhân hai lốc.

### 3.3. Giá theo lượng không chỉ có một cách hiểu

Giá theo bậc phải chọn rõ mô hình. Giả sử chính sách có bậc từ một đến bốn chiếc giá 100.000đ, từ năm chiếc giá 90.000đ:

| Mô hình | Cách tính năm chiếc | Tiền nền |
|---|---|---:|
| Một đơn giá cho toàn bộ lượng đạt bậc | Cả năm chiếc dùng 90.000đ | 450.000đ |
| Lũy tiến theo từng phần lượng | Bốn chiếc đầu dùng 100.000đ, chiếc thứ năm dùng 90.000đ | 490.000đ |

Cả hai kết quả đều có thể đúng với một hợp đồng khác nhau. Không thể dùng nhãn “giảm theo số lượng” để lựa chọn thay chủ nghiệp vụ. Với mô hình lũy tiến, nên giữ chi tiết các phần lượng và giá thay vì tạo một đơn giá trung bình bị làm tròn rồi nhân trở lại.

Cần kiểm thử trước và tại biên bậc, cũng như thay lượng làm mất bậc. Với mô hình một giá cho toàn bộ lượng, bốn chiếc là 400.000đ, năm chiếc là 450.000đ. Với mô hình lũy tiến, bốn chiếc là 400.000đ, năm chiếc là 490.000đ. Khi có giới hạn mua tối đa ba, không được dùng lượng khách yêu cầu là năm để lấy giá bậc rồi chỉ giao ba chiếc ở mức giá đó, trừ khi chính sách cho phép rõ ràng và khách chấp nhận giao dịch mới.

## 4. Đặt tên các tầng tiền và chốt thứ tự tính

### 4.1. Mô hình chính của bài học: giá chưa gồm thuế

Để có một phép tính kiểm chứng được, mô hình chính chọn **giá chưa gồm thuế**. Ưu đãi dòng được xử lý trước; ưu đãi giỏ được phân bổ sau; thuế mẫu được tính trên tiền hàng sau các giảm giá hợp lệ. Đây là hợp đồng của ví dụ, không phải thứ tự bắt buộc cho mọi thị trường.

| Ký hiệu | Tên thành phần | Ý nghĩa |
|---|---|---|
| `A_i` | Tiền hàng nền | Kết quả từ lượng và hợp đồng giá, chưa trừ các giảm chưa nằm trong giá |
| `L_i` | Giảm trực tiếp của dòng | Tổng giảm hợp lệ ở cấp dòng theo thứ tự đã chọn |
| `B_i` | Tiền hàng sau giảm trực tiếp | `A_i − L_i` |
| `C_i` | Giảm từ giỏ phân bổ về dòng | Phần tiền của chương trình cấp giỏ thuộc dòng này |
| `N_i` | Tiền hàng sau giảm, chưa thuế | `B_i − C_i` |
| `T_i` | Thuế của dòng | Tính theo hợp đồng thuế, phân bổ và làm tròn đã chọn |
| `H_i` | Tiền hàng của dòng đã gồm thuế | `N_i + T_i` |

Công thức tổng hợp trong phạm vi mô hình:

```text
B_i = A_i − L_i
N_i = B_i − C_i
T_i = RoundCurrency(N_i × r_i)
H_i = N_i + T_i
```

`r_i` là thuế suất giả định áp cho đúng thành phần của dòng. Công thức thuế đơn giản ở đây chỉ dùng khi chính sách mẫu xác nhận một mức thuế cho dòng và giảm giá làm giảm đúng cơ sở đó. Nếu dòng có nhiều thành phần chịu thuế khác nhau hoặc thị trường có quy tắc khác, cần tách thành phần và hợp đồng tương ứng. Không giấu trường hợp chưa rõ thuế bằng giá trị không.

### 4.2. Dùng đúng tên khi hiển thị và cộng tổng

Nhãn “thành tiền” cần được định nghĩa. Trong giỏ giá chưa thuế, nó có thể là `N_i`; trong giỏ giá đã thuế, khách có thể kỳ vọng thấy `H_i`. API, màn hình và ca nghiệm thu phải thống nhất. Nếu một màn hình hiển thị `N_i` mà người dùng tưởng là `H_i`, tổng tăng ở bước sau sẽ giống một khoản phí bất ngờ dù phép tính phía sau không sai số học.

Nên đối chiếu hai tổng tiền hàng riêng:

```text
Tiền hàng sau giảm, chưa thuế của giỏ = tổng N_i
Thuế tiền hàng của giỏ                = tổng T_i
Tiền hàng đã thuế của giỏ             = tổng H_i
```

Không cộng `H_i` rồi cộng `T_i` lần nữa. Không cộng giá niêm yết với giá bán. Không lấy tổng ở một phiên bản giỏ và thuế của phiên bản khác.

### 4.3. Giới hạn không âm phải được giải quyết ở đúng tầng

Một mã giảm 120.000đ cho dòng có tiền nền 100.000đ không tự tạo dòng âm 20.000đ. Hợp đồng phải quyết định giảm bị chặn, giới hạn ở mức tiền đủ điều kiện, hay được chuyển phần dư theo quy tắc chương trình. Không mặc định phần dư giảm vào phí giao hoặc dòng không thuộc phạm vi.

Với hợp đồng mẫu không tạo tiền âm, mỗi tầng giảm thỏa `0 ≤ L_i ≤ A_i` và `0 ≤ C_i ≤ B_i`. Nếu ưu đãi nhiều nguồn vượt trần, cần kết quả loại trừ hoặc giới hạn rõ; chỉ dùng phép `max(0, ...)` ở cuối sẽ che mất nguồn giảm nào đã thực sự được tiêu dùng và làm sai việc trả lại quyền ưu đãi khi hủy.

## 5. Giảm trực tiếp ở dòng và ưu đãi giỏ phân bổ

### 5.1. Tránh giảm hai lần cùng một quyền lợi

Một giá “còn 270.000đ” có thể đã chứa giảm sản phẩm 10% từ 300.000đ. Nếu `p_i = 270.000đ`, phép tính không được tiếp tục trừ 10% đó như một khoản `L_i` độc lập. Ngược lại, nếu `p_i = 300.000đ` và đầu ra cần trình bày khoản giảm, giảm 10% có thể xuất hiện ở `L_i`. Hai cách biểu diễn đều cần mô tả nguồn giá và liên kết với quyền lợi để không nhân đôi.

Với nhiều ưu đãi, phải chốt quyền kết hợp và thứ tự. Ví dụ một chiếc giá nền 300.000đ có giảm 10% và giảm cố định 30.000đ:

- Giảm 10% trước, rồi trừ 30.000đ: `300.000 − 30.000 − 30.000 = 240.000đ`.
- Trừ 30.000đ trước, rồi giảm 10% trên phần còn lại: `(300.000 − 30.000) × 90% = 243.000đ`.
- Không được kết hợp: chỉ một quyền lợi thắng theo chính sách, không lấy một trong hai tổng trên.

Ngoài thứ tự, cần biết giảm cố định là trên mỗi chiếc hay cả dòng. Ba chiếc, giảm 30.000đ mỗi chiếc, khác ba chiếc được giảm 30.000đ cho cả dòng. Cần tên trường và ví dụ phân biệt, không chỉ một ô `discount = 30000`.

### 5.2. Vì sao ưu đãi giỏ cần quay về từng dòng?

Giả sử mã giỏ giảm 121.000đ được áp cho hai dòng. Chỉ lưu “giỏ giảm 121.000đ” chưa trả lời được dòng nào được giảm bao nhiêu, dòng nào không đủ điều kiện và khi trả một chiếc phải hoàn bao nhiêu. Vì vậy, tổng ưu đãi cấp giỏ cần được phân bổ về các dòng hoặc thành phần được hưởng trước khi xác lập tiền của giao dịch.

Hợp đồng phân bổ cần nêu:

1. Tập dòng đủ điều kiện, kể cả trường hợp chỉ một số lượng trong dòng được hưởng.
2. Cơ sở tỷ trọng: tiền sau giảm trực tiếp, giá trước giảm hay một đại lượng khác.
3. Trần tiền phân bổ cho từng dòng và cách xử lý dòng có cơ sở bằng không.
4. Đơn vị làm tròn và quy tắc chia phần dư.
5. Khi nào thay giỏ làm tính lại; khi nào phải giữ kết quả lịch sử.

Trong mô hình mẫu, mã giỏ phân bổ theo `B_i` của các dòng đủ điều kiện:

```text
W = tổng B_j của các dòng đủ điều kiện
Phần phân bổ chưa làm tròn của dòng i = D_cart × B_i / W
C_i = phần phân bổ đã làm tròn theo hợp đồng
Tổng C_i = D_cart thực sự được áp dụng
```

Nếu `W = 0`, không được chia cho không hoặc tự phân bổ sang một dòng khác. Cần trả kết quả chương trình không có cơ sở phân bổ và xử lý đúng theo chính sách. `D_cart` ở đây là **mức giảm thực tế được chấp nhận**, sau kiểm tra ngưỡng, quyền dùng, trần và kết hợp; không phải cứ khách nhập một mã là có quyền phân bổ số tiền của mã.

### 5.3. Lượt ưu đãi và tiền phân bổ không phải cùng một bộ đếm

Tính được `C_i` ở màn hình xem trước chưa đồng nghĩa chương trình đã tiêu một lượt dùng. Nếu chương trình có quota, cần điểm giữ hoặc tiêu quyền riêng và quy tắc giải phóng. Tương tự, số lượng hàng được giữ và mức giảm được tính là hai tài nguyên khác nhau. Tại điểm nhận đơn phải bảo vệ cả lượng bán và quyền ưu đãi cần thiết; thành công một phần không được để lại giữ treo vô thời hạn.

Trong trường hợp chương trình hết lượt giữa lúc khách xem và chốt, hệ thống không thu tổng mới cao hơn mà không cho khách biết. Nó phải trả kết quả theo hợp đồng nhận đơn: từ chối lần chốt cũ hoặc cấp báo giá mới, và chỉ tiếp tục với sự xác nhận phù hợp của khách.

## 6. Giá đã gồm thuế là một nhánh công thức khác

Một số bảng giá bắt đầu từ giá đã gồm thuế. Khi đó, áp công thức của mục 4 một cách máy móc sẽ cộng thuế hai lần. Cần lưu cơ sở giá như một phần của đầu vào, không đoán từ độ lớn con số hoặc từ nơi khách truy cập.

Ví dụ độc lập: một dòng có hai chiếc giá đã thuế 330.000đ/chiếc. Theo chính sách giả định, giảm 10% trên giá đã thuế và thuế suất là 10%:

| Thành phần | Phép tính | Kết quả |
|---|---|---:|
| Tiền nền đã thuế | `2 × 330.000` | 660.000đ |
| Giảm đã thuế | `660.000 × 10%` | 66.000đ |
| Tiền hàng phải trả đã thuế | `660.000 − 66.000` | 594.000đ |
| Thuế chứa trong kết quả | `594.000 × 10 / 110` | 54.000đ |
| Phần chưa thuế | `594.000 − 54.000` | 540.000đ |

Khách phải trả tiền hàng 594.000đ, không phải 653.400đ do cộng thêm 10%. Nếu có phân bổ mã giỏ, phải chốt nó là số tiền đã thuế hay chưa thuế và thực hiện trên cơ sở phù hợp. Không phân bổ một khoản giảm chưa thuế vào giá đã thuế rồi lấy đó làm tiền cuối mà không chuyển đổi.

Khi cùng giỏ có nhiều cơ sở giá hoặc thuế suất, giữ được nguồn và thành phần của từng dòng. Có thể chuẩn hóa về một mô hình tính nội bộ, nhưng chuyển đổi phải tái hiện được tiền khách thấy, tiền khách xác nhận và phần thuế theo chính sách áp dụng. Một nhãn chung “giá đã gồm thuế” trên giỏ không sửa được dữ liệu dòng bị trộn cơ sở.

## 7. Làm tròn và chia phần dư là một phần của công thức

### 7.1. Chọn điểm làm tròn có chủ đích

Hợp đồng cần ghi tiền tệ, đơn vị nhỏ nhất được dùng, phương pháp làm tròn và điểm làm tròn. Ví dụ trong bài dùng VND nguyên đồng và quy tắc nửa lên khi cần, nhưng không áp quy tắc đó cho mọi đồng tiền hay nhà cung cấp thanh toán.

Xét ví dụ độc lập không thuế: giá 10.005đ/chiếc, mua ba chiếc, giảm 10%.

| Hợp đồng | Phép tính | Sau giảm |
|---|---|---:|
| Tính và làm tròn giảm ở cấp dòng | Nền 30.015đ; giảm `Round(3.001,5) = 3.002đ` | 27.013đ |
| Tính và làm tròn giảm cho từng chiếc | Mỗi chiếc giảm `Round(1.000,5) = 1.001đ`; còn 9.004đ/chiếc | 27.012đ |

Chênh một đồng không phải lý do để bỏ qua đặc tả. Nếu giao diện dùng cách thứ hai và đơn dùng cách thứ nhất, khách không biết tổng nào là khoản đã xác nhận. Bài mẫu chính chọn làm tròn ở cấp dòng; các số trong tình huống xuyên suốt chia hết nên không phát sinh chênh lệch.

### 7.2. Bảo toàn tổng khi phân bổ

Giảm một đồng cho ba dòng có cơ sở bằng nhau không thể làm tròn độc lập từng phần `1/3` về không rồi kết luận tổng giảm bằng không. Một cách phân bổ mẫu là lấy phần nguyên cho từng dòng, sau đó chia số đồng còn dư theo phần lẻ lớn nhất; khi phần lẻ bằng nhau, dùng thứ tự định danh dòng ổn định.

| Dòng | Cơ sở | Phần lý thuyết | Sau chia dư mẫu |
|---|---:|---:|---:|
| L01 | 100đ | 1/3đ | 1đ |
| L02 | 100đ | 1/3đ | 0đ |
| L03 | 100đ | 1/3đ | 0đ |
| Tổng | 300đ | 1đ | 1đ |

Đổi thứ tự hiển thị không được làm một báo giá đã xác nhận chuyển đồng giảm từ L01 sang L03. Nếu giỏ thay đổi thật sự trước cam kết, hệ thống có thể tính một phiên bản mới; đó là quyết định báo giá mới, không phải lỗi do sắp xếp giao diện.

### 7.3. Phần lượng trả cuối phải khép đúng số tiền dòng

Một dòng ba đơn vị có tiền hàng thực trả 10.000đ không thể hoàn ba lần 3.333đ rồi bỏ lại một đồng không có chủ. Theo một hợp đồng phân bổ mẫu, ba phần tiền được định danh ổn định là 3.334đ, 3.333đ và 3.333đ. Khi trả, hệ thống phải biết phần lượng nào đã nhận và số còn được hoàn; tổng ba lần không vượt hoặc hụt 10.000đ.

Không nhất thiết phải có ba dòng giao diện cho ba chiếc. Nhưng dữ liệu hoặc quy tắc phân bổ lịch sử phải đủ để tính số tiền phần tiếp theo một cách nhất quán. Với thuế, phí có thể hoàn hoặc nhiều nguồn thanh toán, cần giữ riêng thành phần tương ứng, không suy tất cả bằng cách chia một tổng đơn.

## 8. Sản phẩm mẫu: tính tiền hai dòng và đối chiếu một chiếc trả lại

### 8.1. Dữ kiện và chính sách mẫu

Cửa hàng Mộc bán bằng VND. Khách K1 chọn đúng nhà bán S1, địa chỉ đã xác định và hai dòng sau. Giá là **chưa gồm thuế**; thuế giả định 10% tính sau giảm ở mỗi dòng. Không có phí thanh toán hoặc nguồn điểm/thẻ quà tặng. Phí giao hàng là 33.000đ đã gồm phần thuế của chính phí theo chính sách mẫu; phí này **không nằm trong tiền hàng dòng** và không được hoàn trong tình huống trả tự nguyện đang xét.

| Dòng | Lựa chọn bán | Lượng | Giá nền một đơn vị | Giảm trực tiếp |
|---|---|---:|---:|---|
| L-A | Áo đen M, SKU A-D-M, chào bán S1-A | 3 chiếc | 300.000đ | 10% tiền nền của dòng |
| L-B | Bình 500 ml, SKU B500, chào bán S1-B | 2 chiếc | 200.000đ | Không có |

Mã GIOMOC giảm cố định 121.000đ khi tổng `B_i` đủ điều kiện từ 1.000.000đ trở lên. Cả hai dòng đủ điều kiện; được kết hợp với giảm trực tiếp áo. Mã được phân bổ theo tiền sau giảm trực tiếp, chưa thuế; không giảm phí giao. Các bước làm tròn theo mục 7. Tồn và lượt ưu đãi ban đầu đủ cho giỏ. Khi đơn đã nhận, chính sách trả mẫu bảo lưu phân bổ của phần giữ lại, không truy thu mã vì lượng hàng trả khiến tổng còn giữ dưới ngưỡng.

### 8.2. Tính từ lượng đến tiền hàng từng dòng

| Thành phần | L-A: ba áo | L-B: hai bình | Tổng |
|---|---:|---:|---:|
| `A_i` — nền | 900.000đ | 400.000đ | 1.300.000đ |
| `L_i` — giảm trực tiếp | 90.000đ | 0đ | 90.000đ |
| `B_i` — sau giảm trực tiếp | 810.000đ | 400.000đ | 1.210.000đ |
| `C_i` — mã giỏ phân bổ | 81.000đ | 40.000đ | 121.000đ |
| `N_i` — sau giảm, chưa thuế | 729.000đ | 360.000đ | 1.089.000đ |
| `T_i` — thuế giả định | 72.900đ | 36.000đ | 108.900đ |
| `H_i` — tiền hàng đã thuế | 801.900đ | 396.000đ | 1.197.900đ |

Các bước kiểm chứng quan trọng:

- Ngưỡng mã xét trên 1.210.000đ, không phải tổng nền 1.300.000đ hoặc tổng sau mã 1.089.000đ.
- Tỷ trọng áo là `810.000 / 1.210.000`; vì mã 121.000đ, áo nhận 81.000đ, bình nhận 40.000đ. Tổng phân bổ đúng 121.000đ.
- Thuế áo là `729.000 × 10% = 72.900đ`; không tính lại trên 900.000đ rồi tiếp tục giảm thuế một lần nữa.
- Tổng cần thanh toán bằng `1.197.900 + 33.000 = 1.230.900đ`. Không cộng 108.900đ lần hai và không ép phí giao vào hai dòng hàng chỉ để khớp tổng.

Tiền hàng thực trả đã thuế cho mỗi áo trong trường hợp chia hết này là 267.300đ; mỗi bình là 198.000đ. Đây là kết quả phân bổ của giao dịch, không phải giá niêm yết mới hoặc đơn giá bán nền cần cập nhật lên trang sản phẩm.

### 8.3. Bỏ một áo trước khi chấp nhận đơn

K1 giảm L-A từ ba xuống hai khi giỏ chưa được nhận. Đây là báo giá mới, không phải hoàn tiền. Hệ thống tính lại điều kiện mã và cho kết quả:

| Thành phần | Hai áo | Hai bình | Tổng |
|---|---:|---:|---:|
| Tiền nền | 600.000đ | 400.000đ | 1.000.000đ |
| Giảm trực tiếp | 60.000đ | 0đ | 60.000đ |
| Sau giảm trực tiếp | 540.000đ | 400.000đ | 940.000đ |
| Mã giỏ | 0đ | 0đ | 0đ |
| Tiền hàng chưa thuế | 540.000đ | 400.000đ | 940.000đ |
| Thuế giả định | 54.000đ | 40.000đ | 94.000đ |
| Tiền hàng đã thuế | 594.000đ | 440.000đ | 1.034.000đ |

Tổng mới cùng phí giao 33.000đ là **1.067.000đ**. Hệ thống thông báo không còn đạt ngưỡng mã, thay đổi tiền của cả hai dòng và yêu cầu khách xác nhận theo hợp đồng chốt mới. Không được đơn giản lấy tổng cũ trừ 267.300đ; con số đó thuộc một phần của giao dịch cũ đã được chấp nhận, trong khi tình huống này chưa có giao dịch như vậy.

Nếu báo giá mới đến sau khi khách lại tăng về ba áo, chỉ phản hồi phù hợp với phiên bản giỏ hiện hành được hiển thị làm kết quả hiện tại. Không ghi đè tổng của giỏ ba áo bằng phản hồi muộn cho giỏ hai áo.

### 8.4. Trả một áo sau khi đơn đã nhận, thu tiền và giao đủ

Nhánh này **độc lập với mục 8.3**. K1 giữ nguyên giỏ ba áo, hai bình. Cửa hàng chấp nhận đơn O1 với phân bổ mục 8.2, thu thành công 1.230.900đ và giao đủ. K1 sau đó được chấp thuận trả một áo; chưa có khoản hoàn hoặc bồi hoàn nào trước đó. Phí giao không hoàn theo dữ kiện mẫu.

| Thành phần của một áo trả | Giá trị lịch sử |
|---|---:|
| Tiền nền của một áo | 300.000đ |
| Giảm trực tiếp thuộc một áo | 30.000đ |
| Mã giỏ phân bổ thuộc một áo | 27.000đ |
| Tiền hàng sau giảm, chưa thuế | 243.000đ |
| Thuế thuộc phần trả | 24.300đ |
| Nghĩa vụ hoàn tiền hàng đã thuế | 267.300đ |

Sau khi bên thanh toán xác nhận khoản hoàn RF1 thành công:

- Hai áo giữ lại còn tiền hàng đã thuế 534.600đ.
- Hai bình giữ lại còn 396.000đ; không chạy lại ngưỡng để lấy mất phần giảm 40.000đ của bình.
- Phí giao giữ lại 33.000đ.
- Tổng giá trị giữ lại là `534.600 + 396.000 + 33.000 = 963.600đ`.
- Đối chiếu tiền thu ròng: `1.230.900 − 267.300 = 963.600đ`.

Lập yêu cầu RF1 chưa phải đã hoàn thành công. Nếu nhận thông báo thành công hai lần cho cùng RF1, lũy kế hoàn vẫn 267.300đ, lượng trả vẫn một áo. Không có một khoản hoàn mới chỉ vì khách gửi lại nút “kiểm tra hoàn tiền”. Hàng trả cũng không tự trở thành tồn được phép bán; cần kết quả kiểm tra hàng theo quy trình riêng.

### 8.5. Gói quy tắc bàn giao từ xem giỏ đến kết quả hoàn

Bảng dưới là sản phẩm nghiệm thu cho đúng dữ kiện Mộc ở mục 8.1–8.4. Mỗi dòng nêu trạng thái đầu, sự kiện và bằng chứng kết quả. NT-02 là nhánh trước nhận đơn độc lập; không giảm lượng của O1 ở các dòng NT-03 đến NT-06.

| Mã | Cho trước | Khi | Thì — kết quả và bằng chứng cần lưu |
|---|---|---|---|
| NT-01 | Giỏ V1 có ba áo, hai bình; đủ tồn và quyền GIOMOC | Tính báo giá Q1 | Lưu cùng V1: `H_A = 801.900đ`, `H_B = 396.000đ`, phí 33.000đ, tổng 1.230.900đ; phân bổ mã lần lượt 81.000đ và 40.000đ, có nguồn giá và cơ sở thuế |
| NT-02 | V1 chưa thành đơn | Khách giảm áo còn hai, tạo V2 | Q2 gắn V2 có tổng 1.067.000đ; quyền mã bằng không; báo rõ ảnh hưởng ở cả hai dòng. Q1 không được dùng để âm thầm nhận V2 |
| NT-03 | Nhánh gốc V1 còn quyền; khách xác nhận Q1 | R1 được chấp nhận cùng kiểm soát tồn và quyền mã | Tạo một O1, giữ lượng ba áo và hai bình đúng hợp đồng; lưu toàn bộ phân bổ Q1. Không gọi tính giá thành công là nhận đơn trước khi quyền cần thiết được bảo vệ |
| NT-04 | R1 đã tạo O1 nhưng phản hồi mạng bị mất | Gửi lại R1 cùng nội dung | Trả O1 và trạng thái thực tế; không giữ thêm, tiêu thêm lượt mã hoặc tạo nghĩa vụ thu mới. R1 khác nội dung trả xung đột, không sửa O1 |
| NT-05 | O1 đã thu 1.230.900đ và giao đủ; một áo được chấp thuận trả | Lập RF1 cho đúng dòng và lượng một | Nghĩa vụ hoàn 267.300đ, gồm tiền hàng chưa thuế 243.000đ và thuế 24.300đ; phí giao không hoàn; giữ nguyên quyền mã của hai bình và hai áo giữ lại |
| NT-06 | RF1 đang xử lý | Bên thanh toán xác nhận thành công 267.300đ, kể cả kết quả gửi lại | Chỉ một khoản hoàn thành công, lượng trả một; thu ròng 963.600đ. Tham chiếu lặp không tăng hoàn lũy kế hoặc phục hồi tồn bán |

Gói kiểm thử đi kèm gồm dữ liệu V1/V2 tách biệt, bảng tính ở mục 8.2–8.4 và bằng chứng chốt quyền của NT-03. Mỗi kết quả tiền phải gắn cùng phiên bản, không ghép `C_A` của Q1 với tổng Q2. Khi so sánh, tổng tiền hàng của đơn là tổng `H_i`; phí có dòng đối chiếu riêng, không được nhét vào công thức áo hoặc bình.

### 8.6. Vì sao chọn các ranh giới thiết kế này?

1. **Giữ cả tầng tiền thay vì chỉ giữ đơn giá cuối:** ba áo cùng giá cuối chia hết trong ví dụ nhưng trường hợp lũy tiến hoặc phần dư không có một đơn giá làm tròn đủ để tái tạo mọi kết quả. Giữ các tầng và căn cứ phân bổ giúp giải thích đúng nguồn chênh.
2. **Phân bổ mã sau khi xác định quyền và cơ sở:** nếu chia 121.000đ theo giá nền thay vì 1.210.000đ sau giảm trực tiếp, tổng giỏ vẫn có thể trông đúng nhưng tiền hoàn từng dòng sai. Vì vậy quyền mã, cơ sở và tỷ trọng là một phần của hợp đồng, không phải chi tiết trang trí báo cáo.
3. **Tách Q2 khỏi tiền lịch sử O1:** bỏ hàng trước nhận làm mất ngưỡng nên cần tính lại; trả hàng sau mua tuân chính sách bảo lưu đã cam kết. Cùng hành động giảm một áo không đồng nghĩa cùng một phép trừ tiền.
4. **Tách nghĩa vụ khỏi kết quả tiền và tồn:** phép tính RF1 đúng chưa chứng minh hoàn thành công; tương tự, báo giá đúng chưa chứng minh giữ được hàng. Các bằng chứng tách biệt ngăn thông báo sai và giúp chống trùng khi sự kiện tới muộn.

### 8.7. Nhánh ngoại lệ: thiếu quyền mã tại điểm nhận

Nhánh độc lập này bắt đầu ở Q1 chưa thành O1. Khách đã thấy tổng 1.230.900đ nhưng lượt cuối của GIOMOC vừa được một giao dịch khác sử dụng. Hợp đồng của nhánh yêu cầu nhận nguyên giỏ và không bảo lưu lượt mã ở bước xem trước. Lần chấp nhận R-FAIL phải thất bại có lý do; các giữ tạm hàng hoặc quyền khác của chính lần thử được kết thúc đúng một lần. Không giữ nguyên phần giảm 121.000đ khi không có quyền, cũng không tự nhận đơn và thu tổng cao hơn.

Nếu giá và giảm trực tiếp giữ nguyên, báo giá mới không mã có `N_A = 810.000đ`, `T_A = 81.000đ`, `H_A = 891.000đ`; `N_B = 400.000đ`, `T_B = 40.000đ`, `H_B = 440.000đ`. Tổng mới có phí là **1.364.000đ**, cao hơn Q1 **133.100đ** vì mã trong ví dụ là khoản giảm chưa thuế. Khách cần xác nhận báo giá mới bằng ý định hợp lệ mới; gửi lại R-FAIL không được biến lần từ chối cũ thành giao dịch với nội dung khác. Đây là nhánh thiếu quyền ưu đãi, không cộng dồn vào nhánh O1 đã mua và RF1 đã hoàn.

## 9. Từ công thức ở giỏ đến điểm chấp nhận giao dịch

### 9.1. Báo giá cần có phiên bản và phạm vi

Một kết quả tính tiền nên gắn với phiên bản giỏ, lượng, các lựa chọn bán, ngữ cảnh khách và địa chỉ cần thiết, nguồn giá và các quy tắc đã áp dụng. Nếu có hạn báo giá, lưu rõ giới hạn và điều kiện bảo lưu. Báo giá không tự tạo quyền mua nếu tồn hoặc điều kiện bán đã không còn phù hợp.

Khi khách đổi lượng, biến thể, nhà bán, địa chỉ hoặc mã giảm, hệ thống phải xác định lại phần bị ảnh hưởng. Có thể tối ưu cách tính nhưng kết quả cuối phải tương đương với hợp đồng mới; không giữ ưu đãi cũ bằng cách cập nhật riêng một ô số lượng rồi nhân với đơn giá thực trả lịch sử.

Trường hợp giá thay đổi trước điểm cam kết, phải xử lý theo chính sách đã công bố: bảo lưu báo giá còn quyền hoặc trả tổng mới để khách xác nhận. Sau điểm cam kết, giá và phân bổ lịch sử của O1 không bị bảng giá hiện tại sửa lại. Những điều chỉnh sau mua phải là quyết định riêng có dấu vết và quyền áp dụng.

### 9.2. Chiếc cuối không được bán hai lần vì hai giỏ đều tính đúng

Giả sử nhánh kiểm thử độc lập có đúng một áo A-D-M khả dụng và hai khách đều đang thấy giỏ một áo. Tại thời điểm xem trước, cả hai công thức có thể hợp lệ. Tại điểm nhận đơn, tổng lượng được chấp nhận và giữ có hiệu lực không được vượt một.

- Một yêu cầu được nhận đúng giá và phân bổ đã được chấp nhận, có một quyền giữ hợp lệ theo hợp đồng.
- Yêu cầu còn lại nhận kết quả không thể chấp nhận lượng cũ; không tạo khoản thu cho chiếc không có quyền cung ứng.
- Nếu giỏ thua có dòng bình độc lập và khách được phép mua phần còn lại, tính lại tiền, ngưỡng mã và phí theo giỏ mới rồi để khách xác nhận. Không tự thu tổng bình mới thay cho tổng cả giỏ trước đó.
- Nếu hợp đồng nhận nguyên giỏ, thất bại một dòng làm lần nhận đó thất bại; mọi giữ tạm khác của lần thử phải được kết thúc đúng cách, không để giữ hoặc quota treo.

Nếu chính sách cho phép nhận đơn đặt trước khi hết tồn, đó là một loại quyền cung ứng khác cần dữ kiện và cam kết riêng. Không dùng nó như lối thoát ngầm cho lỗi tranh chiếc cuối.

### 9.3. Gửi lại cùng ý định không được tính thành một giao dịch mới

Lần đặt hàng có mã ý định R1 và nội dung giỏ đã xác nhận. Nếu phản hồi mạng mất nhưng O1 đã được nhận, gửi lại R1 với cùng nội dung phải nối về đúng O1 và trạng thái hiện tại của giao dịch đó. Không tính giá mới rồi tạo O2, không giữ thêm lượng, tiêu thêm mã hoặc thu tiền lần hai.

Nếu khách đổi ba áo thành bốn áo nhưng vẫn dùng R1 cũ, hệ thống phải nhận biết xung đột nội dung. Không trả O1 như thể đã nhận bốn áo và cũng không tạo thêm chiếc thứ tư bằng cách coi phần chênh là một lần gửi lại hợp lệ. Sau xử lý xung đột, lần mua mới đi qua báo giá và xác nhận đúng phạm vi.

Các sự kiện thanh toán gửi lại cũng không phải lý do chạy lại công thức tiền hàng. Kết quả thu gắn với nghĩa vụ và tham chiếu đã có. Nếu quyền chờ thanh toán hết hạn và tiền đến muộn, ghi nhận sự thật tiền đến nhưng không tự phục hồi dòng hoặc giữ tồn đã kết thúc; xử lý đối soát và nghĩa vụ hoàn theo nhánh đã được đặc tả.

```mermaid
flowchart TD
    A["Nhận mã ý định và nội dung yêu cầu"] --> R{"Ý định đã có kết quả?"}
    R -- "Có, cùng nội dung" --> I["Trả giao dịch cũ; không giữ hay thu thêm"]
    R -- "Mã cũ, khác nội dung" --> J["Báo xung đột; không nhận thay đổi ngầm"]
    R -- "Chưa có" --> B{"Lượng và lựa chọn bán hợp lệ?"}
    B -- "Không" --> X["Báo lỗi đúng dòng; không chốt tổng cũ"]
    B -- "Có" --> C["Chọn hợp đồng giá; tính tiền nền"]
    C --> D["Áp giảm dòng; xét mã giỏ và phân bổ"]
    D --> E["Tính thuế và làm tròn theo hợp đồng"]
    E --> F["Trình bày tiền dòng, khoản ngoài hàng và tổng"]
    F --> G["Khách xác nhận đúng phiên bản"]
    G --> K{"Đủ quyền giá, tồn và ưu đãi lúc nhận?"}
    K -- "Không" --> L["Kết thúc giữ tạm; trả lý do hoặc báo giá mới"]
    K -- "Có" --> M["Nhận đơn một lần; lưu phân bổ lịch sử"]
    M --> N["Thu, giao và xử lý phần trả theo dòng gốc"]
```

## 10. Dữ liệu và bảng quyết định để bàn giao

### 10.1. Những dữ kiện phải giải thích được sau khi tính

Không cần chọn kiến trúc lưu trữ trong bài này, nhưng phải yêu cầu được bằng chứng nghiệp vụ. Một dòng và kết quả tính cần cho phép truy ra:

| Nhóm dữ kiện | Nội dung tối thiểu có ý nghĩa |
|---|---|
| Định danh | Mã dòng, biến thể, chào bán, người bán, cấu hình hoặc dòng cha liên quan |
| Lượng | Số lượng, đơn vị bán, bước lượng, hệ số quy đổi nếu thật sự dùng |
| Giá | Đơn giá hoặc chi tiết bậc, cơ sở thuế, tiền tệ, nguồn và phiên bản giá |
| Giảm trực tiếp | Mã quyền lợi, cơ sở, phạm vi lượng, thứ tự và số tiền thực áp |
| Giảm giỏ phân bổ | Chương trình, tập đủ điều kiện, tỷ trọng và phần dư thuộc dòng |
| Thuế và kết quả | Cơ sở tính, thành phần cần thiết, quy tắc làm tròn và từng tầng tiền |
| Phạm vi báo giá | Phiên bản giỏ, ngữ cảnh, hạn quyền giá và kết quả xác nhận |
| Sau nhận đơn | Phân bổ lịch sử, lượng đã giao/hủy/trả, số đã hoàn và nghĩa vụ đang xử lý |

Không ghi dữ liệu cá nhân không cần thiết chỉ để “đủ log”. Cần lưu định danh và bằng chứng phù hợp để giải thích tại sao được giá, không nhất thiết chép toàn bộ hồ sơ khách vào từng dòng.

### 10.2. Bảng quyết định mẫu

| Trường hợp | Quyết định về tiền hàng | Tác động cần kiểm |
|---|---|---|
| Hợp đồng một giá, lượng hợp lệ | Nhân đúng lượng theo đơn vị bán với giá áp dụng | Không dùng giá niêm yết hoặc giá biến thể khác |
| Giá theo bậc lũy tiến | Cộng tiền từng phần lượng | Không nhân toàn lượng với giá bậc cuối |
| Giá đã chứa giảm sản phẩm | Không trừ lại cùng nguồn giảm | Tiền giảm không bị tiêu hai lần |
| Dòng không thuộc mã giỏ | `C_i = 0` cho chương trình đó | Không bị dùng làm cơ sở hoặc nhận phần dư trái quyền |
| Thiếu giá hoặc xung đột nguồn chưa giải quyết | Không tạo kết quả phải thu cuối có giá trị bằng không giả | Chặn nhận hoặc yêu cầu làm rõ đúng phạm vi |
| Đổi lượng trước nhận làm mất ngưỡng | Tính báo giá mới và phân bổ mới | Khách thấy thay đổi ở tất cả dòng bị ảnh hưởng |
| Giá đã thuế | Tách thuế từ tiền đúng cơ sở theo hợp đồng | Không cộng thuế lần hai |
| Dữ liệu thuế chưa đủ | Ghi rõ chưa xác định, không gọi là tổng cuối | Không mặc định miễn thuế |
| Giỏ tranh lượng cuối thất bại | Không nhận và thu lượng thiếu quyền | Giữ tạm, quota và báo giá mới có kết thúc rõ |
| Gửi lại ý định đã nhận | Dùng giao dịch cũ, không chạy như mua mới | Không trùng đơn, giữ, thu hoặc tiêu mã |
| Trả một phần đơn đã mua | Dùng phần tiền lịch sử và lượng còn được trả | Không tính lại giá hoặc mã giỏ hiện tại |
| Kết quả hoàn chưa rõ | Theo dõi cùng nghĩa vụ và tham chiếu | Không thông báo đã hoàn hoặc lập lần hoàn mới tùy tiện |

## 11. Tiêu chí nghiệm thu có thể quan sát

Các ca dưới đây dùng chính sách đã nêu; khi đổi hợp đồng giá hoặc thuế, phải đổi dữ kiện và kỳ vọng tương ứng.

1. **Đúng đơn vị bán:** Cho giá 480.000đ/lốc sáu chai và lượng hai lốc. Khi tính nền, kết quả 960.000đ; không phải 5.760.000đ hoặc 160.000đ.
2. **Đúng chào bán:** Cho cùng SKU ở S1 và S2 có giá khác nhau. Khi khách chọn S1, dòng không lấy giá S2 hoặc quyền giao của S2 để hoàn thành báo giá S1.
3. **Lượng sai:** Cho hàng theo chiếc chỉ nhận lượng nguyên dương. Khi gửi lượng âm hoặc 1,5 chiếc, phản hồi chỉ rõ dòng không hợp lệ; không tạo tiền âm và không tự sửa thành một hoặc hai chiếc.
4. **Hai mô hình bậc:** Cho dữ kiện mục 3.3. Khi lượng năm, mô hình toàn lượng trả 450.000đ, mô hình lũy tiến trả 490.000đ và kết quả nêu đúng loại hợp đồng.
5. **Không giảm trùng:** Cho giá áp dụng đã là 270.000đ sau giảm sản phẩm. Khi giỏ tính dòng, cùng quyền giảm 10% không tiếp tục làm giá còn 243.000đ.
6. **Đủ quyền mã:** Cho giỏ mẫu mục 8.1. Khi xét GIOMOC, cơ sở là 1.210.000đ; mã hợp lệ và tổng phân bổ 121.000đ, gồm áo 81.000đ và bình 40.000đ.
7. **Đúng tầng thuế:** Cho giỏ mẫu. Khi tính tiền hàng, `N` tổng 1.089.000đ, thuế 108.900đ, `H` tổng 1.197.900đ; tổng thanh toán cùng phí giao là 1.230.900đ.
8. **Giá đã thuế:** Cho nhánh độc lập mục 6. Khi tính hai chiếc và giảm 10%, tiền hàng đã thuế 594.000đ, thuế chứa trong đó 54.000đ; không thu thêm thuế lần hai.
9. **Làm tròn đúng cấp:** Cho nhánh 10.005đ, lượng ba, giảm 10% và chọn làm tròn giảm ở cấp dòng. Khi tính, tiền sau giảm là 27.013đ; giao diện và đơn dùng cùng kết quả.
10. **Bảo toàn phần dư:** Cho ba dòng đồng cơ sở và mã một đồng. Khi phân bổ theo quy tắc mục 7.2, tổng đúng một đồng; đổi thứ tự thẻ không đổi phân bổ của cùng báo giá.
11. **Đổi lượng trước nhận:** Cho giỏ mẫu chưa nhận. Khi giảm áo xuống hai, mã hết quyền, tổng mới 1.067.000đ có phí giao; lần chốt tổng cũ không được lặng lẽ nhận với số mới.
12. **Phản hồi muộn:** Cho yêu cầu tính giỏ hai áo được gửi trước yêu cầu ba áo nhưng trả sau. Khi nhận hai phản hồi, kết quả hiện hành thuộc đúng phiên bản ba áo; không hiển thị tiền dòng từ phiên bản này với tổng từ phiên bản kia.
13. **Tranh chiếc cuối:** Cho một áo khả dụng và hai lần nhận độc lập. Khi xử lý đồng thời, tổng lượng nhận/giữ có hiệu lực tối đa một; lần thua không bị thu cho lượng không có quyền cung ứng.
14. **Gửi lại cùng nội dung:** Cho R1 đã tạo O1. Khi nhận lại R1 đúng nội dung, trả đúng O1 và trạng thái hiện tại; không tạo đơn, giữ lượng, tiêu mã hoặc thu lần hai.
15. **Mã cũ khác nội dung:** Cho R1 nhận ba áo. Khi dùng R1 cho bốn áo, phát hiện xung đột; không trả thành công cho lượng bốn và không tự thêm một chiếc.
16. **Hoàn lịch sử:** Cho O1 ở mục 8.4 đã thu và giao đủ. Khi chấp thuận trả một áo rồi xác nhận hoàn, số hoàn 267.300đ, tổng giữ 963.600đ và hai phần cộng về 1.230.900đ.
17. **Không hoàn lặp:** Cho RF1 thành công. Khi nhận lại thông báo hoặc yêu cầu cùng nghĩa vụ, số đã hoàn và lượng trả không tăng lần hai; trạng thái chưa rõ trước đó không bị giải quyết bằng một khoản hoàn mới không đối soát.
18. **Phần cuối khép tổng:** Cho dòng ba đơn vị thực trả 10.000đ và phân bổ mẫu. Khi hoàn hết ba phần, tổng đúng 10.000đ; không thiếu một đồng hoặc vượt tiền hàng lịch sử.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa ở mức yêu cầu |
|---|---|---|
| Chỉ ghi “thành tiền = giá × lượng” | Không rõ giá, đơn vị, thuế và giảm ở đâu | Đặt tên đầu vào và các tầng tiền; kèm một phép tính đủ bước |
| Dùng giá sản phẩm cha cho biến thể đã chọn | Thu giá của màu/cỡ khác | Tính trên lựa chọn bán cụ thể, giá tổng hợp chỉ phục vụ trình bày |
| Gộp lượng khác nhà bán hoặc quy cách | Áp sai bậc và sai quyền ưu đãi | Chốt khóa gộp lượng, đơn vị và quy đổi được phép |
| Lưu một số giảm nhưng không lưu phạm vi | Giảm cả dòng bị hiểu thành giảm mỗi chiếc | Có loại giảm, cơ sở, phạm vi lượng và trần |
| Trừ lại giảm đã nằm trong đơn giá | Khách nhận ưu đãi hai lần | Liên kết nguồn giá với quyền giảm, chọn một cách biểu diễn nhất quán |
| Phân bổ mã vào mọi dòng | Dòng bị loại vẫn được hưởng hoặc chịu hoàn sai | Xác định tập đủ điều kiện trước tính tỷ trọng |
| Làm tròn riêng rồi bỏ phần dư | Tổng dòng lệch tổng giỏ, hoàn hết vẫn dư tiền | Có quy tắc chia dư và đối chiếu tổng bắt buộc |
| Thuế đã nằm trong giá nhưng vẫn cộng thêm | Tăng số phải thu không đúng hợp đồng | Lưu cơ sở thuế và dùng đúng nhánh công thức |
| Coi điểm hoặc thẻ quà tặng luôn là giảm giá | Tiền hàng và số tiền qua từng nguồn bị lẫn | Tách quyền giảm làm đổi giá với nguồn chi trả; xác định loại chương trình thật |
| Đổi lượng chỉ nhân lại đơn giá sau giảm cũ | Giữ sai bậc hoặc mã không còn đủ điều kiện | Tính lại ngữ cảnh trước cam kết, phát hành kết quả mới để xác nhận |
| Dùng giỏ hiện tại để hoàn đơn lịch sử | Thu hồi ưu đãi hoặc hoàn sai phần thực trả | Dùng dòng đơn gốc, phân bổ và lượng đã xử lý |
| Tính tiền đúng nên coi đặt hàng chắc chắn thành công | Bán vượt lượng cuối hoặc tiêu vượt quota | Kiểm riêng quyền tại điểm nhận và bảo vệ không trùng |
| Gửi yêu cầu tiền được gọi là đã thu/đã hoàn | Khách nhận thông báo sai và dễ phát sinh xử lý lặp | Phân biệt nghĩa vụ, yêu cầu, kết quả và đối soát |

## Bài thực hành

### Bài 1. Tính đúng từng tầng của hai dòng

Một giỏ bán bằng VND, dùng giá chưa thuế. Dòng X gồm hai hộp giá 250.000đ/hộp, giảm trực tiếp 20.000đ cho **cả dòng**. Dòng Y gồm một món giá 320.000đ, không giảm trực tiếp. Mã giỏ giảm 80.000đ, cả hai dòng đủ điều kiện và phân bổ theo tiền sau giảm trực tiếp. Thuế giả định 10% tính trên tiền sau các giảm; số liệu chia hết. Phí giao 22.000đ đã gồm thuế của phí, nằm ngoài tiền hàng. Không có nguồn thanh toán khác.

1. Tính `A`, `L`, `B`, `C`, `N`, `T`, `H` của mỗi dòng.
2. Tính tổng thanh toán và chỉ ra hai cách cộng thuế sai cần chặn.
3. Nếu 20.000đ là giảm cho mỗi hộp thay vì cả dòng, có được giữ nguyên phép phân bổ mã ở câu 1 không? Nêu lý do, chưa cần tính nhánh mới.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. X có nền 500.000đ, giảm trực tiếp 20.000đ, còn 480.000đ; Y có nền và tiền sau giảm trực tiếp 320.000đ. Cơ sở phân bổ là 800.000đ. X nhận mã 48.000đ, Y nhận 32.000đ. X còn chưa thuế 432.000đ, thuế 43.200đ, tiền hàng đã thuế 475.200đ. Y còn chưa thuế 288.000đ, thuế 28.800đ, tiền hàng đã thuế 316.800đ. Tổng giảm trực tiếp 20.000đ, tổng mã 80.000đ, tiền hàng chưa thuế 720.000đ, thuế 72.000đ, tiền hàng đã thuế 792.000đ.
2. Tổng thanh toán 814.000đ, gồm 792.000đ hàng và 22.000đ phí. Sai thứ nhất là cộng 72.000đ vào 792.000đ lần nữa. Sai thứ hai là cộng thêm 10% vào 22.000đ phí đã gồm thuế theo đề. Không suy thuế phí phải cùng cách làm tròn hoặc cơ sở với tiền hàng nếu hợp đồng chưa nói vậy.
3. Không. Giảm trực tiếp X sẽ thành 40.000đ, làm đổi cơ sở và tỷ trọng phân bổ. Phải xét lại quyền mã nếu có ngưỡng, tính lại phân bổ và các tầng tiền. Không thay riêng ô giảm X rồi giữ `C` của một báo giá khác.

</details>

### Bài 2. Bậc lượng, đơn vị bán và làm tròn

Ba tình huống dưới đây độc lập, không cộng tiền với nhau:

- A: hàng bán theo chiếc, một đến bốn chiếc giá 100.000đ; từ chiếc thứ năm dùng mức 90.000đ. Không thuế hoặc ưu đãi khác trong bài này. Cần so hai hợp đồng toàn lượng và lũy tiến.
- B: hàng bán nguyên lốc sáu chai, giá 480.000đ/lốc. Khách yêu cầu hai lốc; giao diện có thể hiện thêm giá quy đổi mỗi chai.
- C: giá 10.005đ/chiếc, lượng ba, giảm 10% cấp dòng. Dùng VND nguyên đồng, làm tròn nửa lên ở khoản giảm của cả dòng, không thuế.

1. Tính tiền năm chiếc của A theo hai hợp đồng.
2. Tính B và chỉ ra phép nhân sai do trộn đơn vị.
3. Tính C; giải thích vì sao lấy giá mỗi chiếc sau giảm đã làm tròn rồi nhân ba có thể khác hợp đồng.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Toàn lượng: năm chiếc dùng 90.000đ, tiền 450.000đ. Lũy tiến: bốn chiếc đầu 400.000đ và chiếc thứ năm 90.000đ, tổng 490.000đ. Cần câu chữ rõ đây là hai hợp đồng thay thế, không phải chọn giá thấp hơn của chúng cho cùng một lần mua.
2. B bằng 960.000đ. Giá quy đổi là 80.000đ/chai. Nếu dùng lượng mười hai chai thì chỉ được nhân với giá đúng theo chai khi quy đổi không làm đổi hợp đồng và làm tròn; không nhân mười hai với 480.000đ/lốc. Không nhân hai lốc với 80.000đ/chai.
3. C có nền 30.015đ, giảm làm tròn 3.002đ, sau giảm 27.013đ. Làm tròn giảm mỗi chiếc thành 1.001đ cho giá sau giảm 9.004đ, nhân ba thành 27.012đ; đây là hợp đồng khác. Phải thống nhất điểm làm tròn thay vì sửa một đồng ở màn hình cuối mà không giải thích được nguồn.

</details>

### Bài 3. Phân biệt đổi giỏ, trả hàng và yêu cầu gửi lại

Dữ kiện độc lập: giá chưa thuế bằng VND; ba áo giá 300.000đ/chiếc, giảm trực tiếp 10% cả dòng; hai bình giá 200.000đ/chiếc, không giảm trực tiếp. Mã giảm 121.000đ khi tổng sau giảm trực tiếp từ 1.000.000đ, phân bổ theo đúng tổng đó cho cả hai dòng. Thuế giả định 10% sau giảm, phí giao đã thuế 33.000đ không hoàn; không có nguồn tiền khác. Khi đã mua, bảo lưu ưu đãi phần giữ lại. Với giỏ đủ ban đầu, mã phân bổ áo 81.000đ, bình 40.000đ, tiền hàng đã thuế của áo 801.900đ, bình 396.000đ. Nhánh I bắt đầu với giỏ đó **chưa được chấp nhận**. Nhánh II bắt đầu độc lập với O1 đã thu 1.230.900đ và giao đủ, chưa có hoàn trước đó. Nhánh III độc lập, chỉ có một áo khả dụng; hai khách cùng đặt một áo, điều kiện giá của từng người đã hợp lệ, không có chương trình yêu cầu phải mua nhiều áo. Các nhánh không cộng dồn lượng hoặc tiền.

1. Trong nhánh I, khách bỏ một áo. Tổng mới là bao nhiêu, vì sao không lấy tổng cũ trừ 267.300đ?
2. Trong nhánh II, một áo được chấp thuận trả. Tính tiền hoàn, giá trị giữ lại và trạng thái trước khi bên thanh toán xác nhận hoàn.
3. Trong nhánh III, nêu bằng chứng tối thiểu để chứng minh không bán vượt. Nếu R1 của bên thắng được gửi lại cùng nội dung thì kết quả nào không được phát sinh?
4. Nếu R1 cũ được dùng với số lượng hai, cần xử lý ra sao? Viết một tiêu chí nghiệm thu ngắn cho trường hợp này.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Tổng mới 1.067.000đ gồm phí giao. Tiền sau giảm trực tiếp chỉ còn 940.000đ nên không đạt ngưỡng mã 1.000.000đ; cả hai dòng mất phân bổ mã và thuế được tính theo báo giá mới. 267.300đ là phần tiền lịch sử của một áo trong O1, không phải giá trừ cố định cho một giỏ chưa được nhận.
2. Nghĩa vụ hoàn tiền hàng 267.300đ, gồm 243.000đ chưa thuế và 24.300đ thuế lịch sử. Sau xác nhận hoàn thành công, giá trị giữ 963.600đ. Trước bằng chứng đó chỉ ghi nghĩa vụ hoặc đang xử lý/đang đối soát theo sự thật, không báo đã hoàn. Phần bình không bị truy thu mã trong chính sách đề bài.
3. Quan sát hai kết quả nhận, mã đơn tương ứng và lượng giữ/phân bổ có hiệu lực: chỉ một áo được cam kết trong nhánh. Bên thua không bị thu cho áo đó. Gửi lại R1 cùng nội dung nối về đúng đơn thắng, không tạo đơn mới, giữ thêm tồn, thu thêm tiền hoặc làm mới hạn giữ theo ý muốn của một lần thử mạng.
4. Phát hiện khác nội dung và yêu cầu quy trình xác nhận mới phù hợp, không tự thêm một chiếc. Tiêu chí mẫu: “Cho R1 đã nhận một áo; khi R1 được gửi lại với lượng hai, hệ thống trả xung đột nội dung, giữ nguyên lượng và tiền của đơn cũ, không phát sinh đơn hay quyền giữ mới.”

</details>

### Bài 4. Thiết kế hợp đồng dòng theo lốc và phạm vi mã khác nhau

Cửa hàng bán bằng VND, giá chưa thuế. Dòng P là hai lốc sáu chai của nhà bán S1, giá 480.000đ/lốc, giảm trực tiếp 20.000đ **mỗi lốc**. Dòng Q là một phụ kiện của S2, giá 230.000đ, không giảm trực tiếp. Mã giảm 101.000đ chỉ cho hàng S1 khi tiền S1 sau giảm trực tiếp từ 900.000đ; Q không tham gia xét ngưỡng hoặc nhận mã. Thuế giả định 10% sau giảm cho mỗi dòng; phí giao toàn giỏ 33.000đ đã thuế, ngoài tiền hàng. Số liệu chia hết, không có thuế/phí hoặc nguồn tiền khác. Chính sách mẫu bảo lưu phân bổ lịch sử khi trả và không hoàn phí giao. Ba tình huống dưới đây độc lập: tính giỏ ban đầu, giảm P còn một lốc trước nhận, và đơn D4 đã mua đủ giỏ ban đầu rồi được chấp thuận trả một lốc P. D4 đã thu đủ, giao đủ, chưa có hoàn trước đó.

1. Thiết kế bảng đầu vào đủ để không lẫn chai với lốc hoặc lấy hàng S2 xét ngưỡng S1; nêu ít nhất sáu dữ kiện có ý nghĩa.
2. Lập kết quả `A`, `L`, `B`, `C`, `N`, `T`, `H` của hai dòng và tổng giỏ ban đầu.
3. Viết bảng quyết định phân biệt giỏ giảm lượng trước nhận với D4 trả một lốc sau mua; tính tiền từng nhánh và nêu căn cứ xác nhận.
4. Thiết kế ba ca nghiệm thu: yêu cầu nhận cũ có lượng khác, hai khách tranh lốc cuối và kết quả hoàn D4 bị gửi lại. Mỗi ca cần có điều kiện đầu và bằng chứng không phát sinh trùng.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Bảng đầu vào cần mã dòng, SKU/quy cách lốc sáu chai, chào bán/người bán, lượng theo lốc, đơn giá theo lốc, phạm vi giảm 20.000đ/lốc, cơ sở thuế, nguồn/phiên bản giá, quyền mã và tập xét ngưỡng. Hệ số sáu phục vụ đối chiếu đơn vị, không làm giá 480.000đ/lốc trở thành giá mỗi chai. S1 và S2 phải có ranh giới nên không dùng 230.000đ của Q để giúp P đạt ngưỡng.
2. P: `A = 960.000đ`, `L = 40.000đ`, `B = 920.000đ`, `C = 101.000đ`, `N = 819.000đ`, `T = 81.900đ`, `H = 900.900đ`. Q: `A = B = N = 230.000đ`, `L = C = 0đ`, `T = 23.000đ`, `H = 253.000đ`. Tổng tiền hàng đã thuế 1.153.900đ, cộng phí giao ra **1.186.900đ**. Chỉ P có cơ sở nhận mã; phân bổ cho Q sẽ trái phạm vi dù tổng giảm vẫn bằng 101.000đ.
3. Bảng quyết định phải có hai hàng độc lập. **Trước nhận:** P một lốc có nền 480.000đ, giảm 20.000đ, còn 460.000đ, không đạt ngưỡng mã. Tiền P đã thuế 506.000đ; tổng mới `506.000 + 253.000 + 33.000 = 792.000đ`, cần khách xác nhận phiên bản mới, không lấy tổng cũ trừ phần lịch sử. **Sau mua D4:** một lốc mang `N = 409.500đ`, `T = 40.950đ`, nên nghĩa vụ hoàn **450.450đ**. Khi hoàn thành công, giữ `450.450 + 253.000 + 33.000 = 736.450đ`; cộng khoản hoàn trở lại 1.186.900đ. Không chạy lại ngưỡng S1 hoặc thu hồi giảm của lốc còn giữ.
4. **Mã cũ đổi lượng:** cho mã R4 đã nhận hai lốc; khi gửi lại cùng mã với một lốc, trả xung đột, giữ lượng và tiền D4, không coi đó là yêu cầu trả hàng hoặc đơn mới. **Lốc cuối:** nhánh riêng có đúng một lốc khả dụng và hai yêu cầu hợp lệ; tổng lượng được nhận/giữ có hiệu lực tối đa một lốc, bên thua không bị thu, giữ tạm được kết thúc theo hợp đồng. **Hoàn lặp:** cho RF4 cho một lốc D4 đang xử lý; hai thông báo cùng kết quả thành công chỉ ghi tổng hoàn 450.450đ và lượng trả một, không sinh RF khác để xử lý lại cùng nghĩa vụ. Trước xác nhận, chưa báo đã hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “thành tiền = đơn giá × số lượng” chưa đủ thành hợp đồng tính tiền một dòng?
2. Một quyền giảm đã nằm trong `p_i` có nên tiếp tục xuất hiện trong `L_i` không? Làm sao phát hiện việc giảm trùng?
3. Vì sao `tổng C_i = D_cart` chưa đủ chứng minh phân bổ mã đúng?
4. Khi dòng có giá đã thuế, dấu hiệu nào cho thấy hệ thống đã cộng thuế lần hai?
5. Đổi thứ tự thẻ sản phẩm có được làm thay đổi phần dư của báo giá đã xác nhận không? Vì sao?
6. Nếu tiền dòng đúng nhưng giao dịch không giữ được chiếc cuối, hoặc kết quả hoàn chưa rõ, hệ thống được phép khẳng định điều gì và chưa được khẳng định điều gì?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Chưa biết đơn giá thuộc biến thể/chào bán, đơn vị, cơ sở thuế, phiên bản và loại bậc nào; chưa xác định giảm và làm tròn. Phép nhân đúng số học vẫn có thể thu tiền cho sai lựa chọn hoặc sai lượng.
2. Không trừ lại cùng quyền đó. Đối chiếu định danh quyền giảm với nguồn tạo giá và các tầng tiền; chọn biểu diễn giảm trong giá hoặc thành khoản riêng, không dùng cả hai cho cùng lợi ích.
3. Còn phải đúng tập đủ điều kiện, cơ sở tỷ trọng, trần từng dòng và quy tắc chia dư. Chia đúng tổng cho dòng bị loại vẫn sai quyền lợi và làm sai phần được hoàn khi trả dòng khác.
4. Hệ thống tính một số đã gồm thuế rồi cộng tiếp thuế chứa trong số đó vào tiền phải trả. Với nhánh hai chiếc ở mục 6, tiền hàng cuối là 594.000đ; 54.000đ là phần bên trong, không phải khoản cộng thêm.
5. Không. Thứ tự trình bày không làm đổi đầu vào nghiệp vụ của cùng báo giá. Quy tắc chia dư cần định danh ổn định và kết quả được bảo toàn; chỉ thay giỏ thật sự trước cam kết mới tạo tính toán phiên bản khác.
6. Có thể khẳng định kết quả tính theo dữ kiện đã nêu, nhưng chưa được báo nhận đơn nếu chưa bảo vệ quyền cung ứng. Với hoàn, có thể báo nghĩa vụ hoặc trạng thái đang xử lý theo bằng chứng, chưa báo thành công khi chưa có kết quả tiền. Tách các lớp này giúp không biến một lần thử hay phản hồi muộn thành cam kết trùng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng xác định được biến thể, chào bán/người bán, cấu hình, đơn vị bán và lượng; có ca cố ý trộn chiếc với lốc để bắt lỗi.
- [ ] Miền số lượng, bước lượng, giới hạn và ý nghĩa xóa dòng khi về không có kết quả kiểm thử rõ ràng.
- [ ] Nguồn giá, cơ sở thuế, tiền tệ, hiệu lực và mô hình toàn lượng/lũy tiến đủ để tái tạo tiền nền.
- [ ] Các tầng `A`, `L`, `B`, `C`, `N`, `T`, `H` có tên và đối chiếu; phí và nguồn thanh toán không bị tính nhầm thành tiền hàng.
- [ ] Cùng quyền giảm không được trừ vừa trong giá áp dụng vừa ở khoản giảm trực tiếp; kiểm được phạm vi mỗi chiếc và cả dòng.
- [ ] Quyền mã, tập xét ngưỡng và tập nhận phân bổ được chốt trước tính tỷ trọng; có ca dòng bị loại và cơ sở bằng không.
- [ ] Tổng phân bổ bằng mức giảm thực áp, đúng trần; chia dư ổn định khi đổi thứ tự hiển thị và khi trả hết từng phần.
- [ ] Giá đã thuế và chưa thuế dùng đúng nhánh; dữ liệu thuế thiếu không biến thành miễn thuế hoặc tổng cuối chắc chắn.
- [ ] Thay lượng/ngữ cảnh trước cam kết tính lại các dòng liên quan, trình bày tổng mới và không dùng phản hồi của phiên bản cũ để chốt.
- [ ] Ca tranh tồn và quota chứng minh không vượt quyền; lần nhận thất bại không thu tiền trái phép hoặc để giữ tạm treo.
- [ ] Gửi lại cùng mã/nội dung nối giao dịch cũ; khác nội dung được phát hiện, không nhân đôi đơn, lượng giữ, quyền mã hoặc nghĩa vụ tiền.
- [ ] Ca trả một phần dùng dòng/lượng và phân bổ lịch sử; đối chiếu thu, hoàn thành công và phần giữ, đồng thời không gọi yêu cầu đang xử lý là đã hoàn.

## Kết luận

Tiền hàng dòng là kết quả của một hợp đồng có phạm vi, không chỉ một phép nhân. Lượng đúng đơn vị tạo tiền nền; quyền giảm và thứ tự tạo phần sau giảm; ưu đãi giỏ cần phân bổ bảo toàn tổng; thuế và làm tròn cần đúng cơ sở. Mỗi tầng phải có tên để giao diện, đơn hàng và người kiểm thử cùng nói về một con số.

Trước cam kết, đổi dữ kiện có thể làm đổi cả giá và quyền mã nên cần báo giá mới rõ ràng. Sau cam kết, khoản trả một phần phải bám dòng và phân bổ lịch sử. Tính đúng vẫn chưa đủ nếu tranh chiếc cuối hoặc gửi lại tạo hai cam kết cho cùng ý định; các ca đó phải chứng minh đồng thời tiền đúng, lượng đúng và xử lý chỉ một lần.

## Tài liệu tham khảo

Các nguồn dưới đây giúp tra khái niệm và bằng chứng triển khai thực tế. Công thức, ngưỡng GIOMOC, thứ tự giảm, cách chia dư và thuế suất trong bài là hợp đồng giả định riêng, không phải tuyên bố rằng mọi nền tảng đều dùng cùng chính sách.

1. [Shopify — LineItem, GraphQL Admin API](https://shopify.dev/docs/api/admin-graphql/latest/objects/LineItem): tra quan hệ giữa dòng đã mua, biến thể, số lượng, các thành phần giá và trạng thái thực hiện.
2. [Shopify — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountAllocation): tra khoản giảm thực sự phân bổ cho dòng và liên kết tới nguồn áp dụng giảm, phân biệt quy tắc với số tiền kết quả.
3. [Stripe Tax — Calculate tax](https://docs.stripe.com/tax/calculating): tra các dữ kiện ngữ cảnh ảnh hưởng việc tính thuế; dùng để rà đầu vào thay vì coi một tỷ lệ mẫu là quy định chung.
4. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): tra hoàn một phần và vòng đời kết quả hoàn; hỗ trợ phân biệt nghĩa vụ, yêu cầu đang xử lý và kết quả thực tế.
