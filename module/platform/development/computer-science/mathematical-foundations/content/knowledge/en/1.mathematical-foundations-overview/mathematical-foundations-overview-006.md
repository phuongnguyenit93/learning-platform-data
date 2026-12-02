# Vai trò của xác suất, đại số tuyến tính, giải tích và tối ưu hóa

Logic, tập hợp, quan hệ, hàm và toán rời rạc cung cấp ngôn ngữ để mô tả cấu trúc và lập luận về chương trình. Bên cạnh đó, nhiều bài toán khoa học máy tính cần xử lý sự không chắc chắn, dữ liệu nhiều chiều, sự thay đổi liên tục và việc lựa chọn một phương án tốt. Bốn lĩnh vực thường đảm nhiệm những vai trò này là **xác suất**, **đại số tuyến tính**, **giải tích** và **tối ưu hóa**.

Chúng không tạo thành bốn nhóm bài toán hoàn toàn tách biệt. Một mô hình học máy có thể dùng xác suất để mô tả nhiễu, đại số tuyến tính để biểu diễn dữ liệu, giải tích để tính hướng thay đổi và tối ưu hóa để tìm tham số. Một hệ thống phần mềm thông thường cũng có thể cần một vài thành phần tương tự khi phân tích độ trễ, phân bổ tài nguyên hoặc đánh giá kết quả thực nghiệm.

Bài học này đặt bốn lĩnh vực vào **Bản đồ nền tảng toán**. Mục tiêu là nhận ra mỗi lĩnh vực trả lời loại câu hỏi nào, đọc được những công thức cơ bản và hiểu các điều kiện giới hạn kết luận. Đây là phần định hướng; mỗi lĩnh vực còn có nhiều chủ đề chuyên sâu cần học riêng.

## 1. Bốn câu hỏi dẫn đường

| Câu hỏi của bài toán | Công cụ thường phù hợp | Một ví dụ |
|---|---|---|
| Điều gì có thể xảy ra và mức độ không chắc chắn là bao nhiêu? | Xác suất | Ước lượng tỷ lệ yêu cầu bị chậm |
| Làm sao biểu diễn và biến đổi nhiều đại lượng cùng lúc? | Đại số tuyến tính | Tính dự đoán cho nhiều mẫu dữ liệu |
| Khi đầu vào thay đổi một chút, đầu ra thay đổi thế nào? | Giải tích | Đo mức thay đổi của sai số theo tham số |
| Chọn phương án nào để mục tiêu tốt nhất trong các ràng buộc? | Tối ưu hóa | Chọn tham số làm sai số nhỏ nhất |

Để thấy sự khác nhau, xét một dịch vụ xử lý yêu cầu:

- Xác suất giúp mô tả độ trễ khác nhau giữa các lần xử lý và xác suất vượt một ngưỡng.
- Đại số tuyến tính có thể biểu diễn đồng thời các đặc trưng như kích thước dữ liệu, số truy vấn và mức sử dụng bộ nhớ.
- Giải tích có thể phân tích một mô hình liên tục của độ trễ thay đổi ra sao khi tải tăng.
- Tối ưu hóa có thể chọn cấu hình hoặc phân bổ tài nguyên theo mục tiêu và giới hạn chi phí.

Không phải cứ có dữ liệu là phải dùng cả bốn. Trước tiên cần xác định loại câu hỏi, sau đó mới chọn công cụ và kiểm tra giả thiết của công cụ đó.

## 2. Xác suất: mô tả sự không chắc chắn

### 2.1. Kết quả, biến cố và xác suất

Một phép thử có những kết quả có thể xảy ra. Tập các kết quả được gọi là **không gian mẫu**, thường ký hiệu `Ω`. Một **biến cố** là tập các kết quả mà ta đang quan tâm.

Ví dụ đơn giản, tung một đồng xu:

```text
Ω = {ngửa, sấp}
A = {ngửa}
```

Nếu mô hình đồng xu cân bằng, ta đặt `P(A) = 1/2`. Ký hiệu `P(A)` là xác suất của biến cố A. Nó thuộc đoạn từ 0 đến 1; xác suất của toàn bộ không gian mẫu là 1.

Với một không gian mẫu hữu hạn có các kết quả đồng khả năng, xác suất một biến cố bằng số kết quả trong biến cố chia cho số kết quả của không gian mẫu. Điều kiện đồng khả năng rất quan trọng. Không thể chỉ đếm số trường hợp nếu các trường hợp có xác suất khác nhau.

Trong hệ thống máy tính, các biến cố có thể là:

- Yêu cầu có độ trễ lớn hơn 200 mili giây.
- Một khóa được ánh xạ vào một vị trí cụ thể trong bảng băm theo mô hình đang xét.
- Một phép kiểm tra đưa ra cảnh báo.
- Một thuật toán chọn một phần tử cụ thể khi dùng lựa chọn ngẫu nhiên.

Sự không chắc chắn có thể đến từ cơ chế ngẫu nhiên do ta chủ động tạo ra hoặc từ việc không biết đầy đủ đầu vào, tải hệ thống và các điều kiện xung quanh. Hai nguồn này cần được phân biệt khi diễn giải mô hình.

### 2.2. Biến ngẫu nhiên và kỳ vọng

Một **biến ngẫu nhiên** gán một giá trị số cho mỗi kết quả. Chẳng hạn T là thời gian xử lý một yêu cầu, đo bằng mili giây.

Giả sử một mô hình đơn giản chỉ có hai mức:

| Giá trị của T | Xác suất |
|---|---:|
| 10 ms | 0,8 |
| 100 ms | 0,2 |

**Kỳ vọng** của T là trung bình có trọng số theo xác suất:

```text
E[T] = 10 × 0,8 + 100 × 0,2 = 28 ms
```

Kỳ vọng 28 ms không nói rằng một yêu cầu điển hình nhất thiết mất đúng 28 ms. Trong mô hình này thậm chí không có yêu cầu nào nhận giá trị đó. Nó cũng không nói rằng mọi yêu cầu đều nhanh hơn 28 ms.

Nếu cần đánh giá rủi ro chậm, phải xem câu hỏi tương ứng. Chẳng hạn, trong mô hình trên:

```text
P(T > 50 ms) = 0,2
```

Giá trị trung bình và xác suất vượt ngưỡng cung cấp hai thông tin khác nhau. Chỉ tối ưu trung bình có thể bỏ qua những trường hợp chậm gây ảnh hưởng lớn cho người dùng.

Với biến ngẫu nhiên rời rạc nhận các giá trị `t₁, t₂, ...` với xác suất tương ứng `p₁, p₂, ...`, kỳ vọng được tính bằng tổng `tᵢpᵢ` khi tổng đó được xác định phù hợp. Ở các ví dụ hữu hạn trong bài, chỉ cần cộng từng giá trị nhân với xác suất của nó.

### 2.3. Xác suất có điều kiện và việc dùng thông tin mới

Xác suất của A khi đã biết B xảy ra được ký hiệu `P(A | B)`. Nếu `P(B) > 0`:

```text
P(A | B) = P(A ∩ B) / P(B)
```

Trong đó `A ∩ B` là biến cố cả A và B cùng xảy ra.

Ví dụ, một bộ lọc cảnh báo thông điệp đáng ngờ có mô hình giả định:

- 1% thông điệp thật sự thuộc nhóm cần phát hiện.
- Trong nhóm đó, 90% được cảnh báo.
- Trong nhóm còn lại, 5% cũng bị cảnh báo nhầm.

Các con số chỉ phục vụ ví dụ toán học. Với một quần thể giả định 10.000 thông điệp có đúng các tỷ lệ này:

| Nhóm | Tổng số | Số bị cảnh báo |
|---|---:|---:|
| Cần phát hiện | 100 | 90 |
| Không cần phát hiện | 9.900 | 495 |
| Tổng | 10.000 | 585 |

Trong 585 cảnh báo có 90 thông điệp thật sự thuộc nhóm cần phát hiện. Vì vậy:

```text
P(cần phát hiện | có cảnh báo) = 90 / 585 ≈ 15,4%
```

Con số này khác 90%. Tỷ lệ “cảnh báo khi đúng là đối tượng cần phát hiện” và tỷ lệ “đúng là đối tượng cần phát hiện khi có cảnh báo” đảo chiều điều kiện nên không thể hoán đổi.

Ví dụ cho thấy xác suất giúp phân biệt các đại lượng mà ngôn ngữ tự nhiên dễ gọi chung là “độ chính xác”. Khi đọc một tỷ lệ, cần hỏi mẫu số đang gồm những trường hợp nào.

### 2.4. Độc lập là giả thiết cần kiểm tra

Hai biến cố A và B độc lập khi:

```text
P(A ∩ B) = P(A)P(B)
```

Nếu hai lần tung đồng xu được mô hình hóa độc lập và cân bằng, xác suất cả hai cùng ngửa là `1/2 × 1/2 = 1/4`.

Nhưng hai yêu cầu liên tiếp đến cùng một máy chủ có thể cùng bị ảnh hưởng bởi một đợt tải cao. Hai lỗi trên các thành phần khác nhau cũng có thể cùng do một nguồn điện. Không thể tự động nhân các xác suất chỉ vì ta đang nói đến hai sự kiện khác nhau.

Trong khoa học máy tính, xác suất được dùng trong thuật toán ngẫu nhiên, phân tích dữ liệu, mô phỏng, suy luận thống kê và đánh giá độ tin cậy. Kết luận luôn phụ thuộc vào mô hình phân phối, cách lấy dữ liệu và các giả thiết liên quan.

## 3. Đại số tuyến tính: làm việc với dữ liệu nhiều chiều

### 3.1. Từ một số đến một vector

Một **đại lượng vô hướng** là một giá trị số, chẳng hạn kích thước tệp. Một **vector** có thể được biểu diễn bằng một bộ các tọa độ. Ví dụ:

```text
x = (kích thước tệp, số truy vấn, số bản ghi)
```

Nếu một mẫu có các giá trị `(20, 3, 500)`, ta có thể lưu nó dưới dạng vector ba chiều. Mỗi vị trí phải mang ý nghĩa nhất quán giữa các mẫu.

Vector giúp gom nhiều đại lượng vào một đối tượng để thực hiện các phép toán đồng loạt. Tuy nhiên, biểu diễn thành vector không khiến các đơn vị trở nên tương đương. Kích thước tính bằng MB và số bản ghi không tự nhiên có cùng thang đo. Việc đổi đơn vị hoặc chuẩn hóa có thể ảnh hưởng mạnh đến những phép so sánh dựa trên tọa độ.

### 3.2. Tích vô hướng tạo ra một tổng có trọng số

Với hai vector số thực cùng số chiều:

```text
x = (x₁, x₂, ..., x_d)
w = (w₁, w₂, ..., w_d)

w · x = w₁x₁ + w₂x₂ + ... + w_dx_d
```

Biểu thức `w · x` là **tích vô hướng**. Trong một mô hình dự đoán tuyến tính, các thành phần của w đóng vai trò trọng số.

Ví dụ:

```text
x = (2, 3)
w = (4, 1)
w · x = 4 × 2 + 1 × 3 = 11
```

Nếu thêm một hằng số b:

```text
prediction = w · x + b
```

thì b đóng vai trò độ lệch. Khi dùng thuật ngữ chính xác về ánh xạ, phép cộng thêm hằng số khác 0 thường tạo một ánh xạ affine, không còn là ánh xạ tuyến tính thuần túy. Trong thực hành, tên “mô hình tuyến tính” vẫn thường được dùng cho dạng dự đoán này vì sự phụ thuộc vào các đặc trưng có dạng tổng có trọng số.

### 3.3. Ma trận biểu diễn nhiều phương trình hoặc nhiều mẫu

Một **ma trận** là một bảng số với số hàng và số cột xác định. Nếu có n mẫu, mỗi mẫu gồm d đặc trưng, ta có thể xếp các mẫu theo hàng thành ma trận X có kích thước `n × d`.

```text
X: n × d
w: d × 1
y_hat = Xw: n × 1
```

Mỗi hàng của X nhân với vector w tạo dự đoán cho một mẫu. Kiểm tra kích thước giúp phát hiện nhiều lỗi trước khi tính giá trị.

Ví dụ:

```text
    [1  2]       [3]          [1×3 + 2×4]    [11]
X = [3  4],  w = [4],  Xw =  [3×3 + 4×4] = [25]
    [5  6]                    [5×3 + 6×4]    [39]
```

Ở đây X có ba hàng, hai cột; w có hai hàng, một cột; kết quả có ba hàng, một cột.

Phép nhân ma trận không phải phép nhân từng phần tử tương ứng. Nó được định nghĩa qua tổng các tích của hàng và cột. Ngoài ra, không thể đổi chỗ hai ma trận một cách tùy ý: hai chiều nhân có thể khác kết quả hoặc một chiều còn không được xác định về kích thước.

### 3.4. Biến đổi tuyến tính và hình học

Một ma trận còn có thể mô tả một phép biến đổi tọa độ. Chẳng hạn:

```text
    [2  0]
M = [0  1]

M × (x, y) = (2x, y)
```

Phép này kéo giãn tọa độ theo phương ngang gấp hai lần và giữ nguyên tọa độ dọc. Đây là ví dụ của biến đổi tuyến tính.

Ở mức khái niệm, ánh xạ T là tuyến tính khi bảo toàn phép cộng và phép nhân với số:

```text
T(u + v) = T(u) + T(v)
T(cu) = cT(u)
```

Đại số tuyến tính cung cấp ngôn ngữ cho đồ họa máy tính, xử lý ảnh, giải hệ phương trình, biểu diễn dữ liệu, mô hình học máy và nhiều phương pháp số. Việc học vector và ma trận không chỉ để viết công thức ngắn; nó giúp nhận diện cấu trúc chung giữa những bài toán có vẻ khác nhau.

## 4. Giải tích: phân tích sự thay đổi và tích lũy

### 4.1. Đạo hàm đo tốc độ thay đổi cục bộ

Với một hàm số thực f, đạo hàm tại x, khi tồn tại, được định nghĩa bằng giới hạn:

```text
f'(x) = lim khi h → 0 của [f(x + h) − f(x)] / h
```

Nó đo tốc độ thay đổi cục bộ của đầu ra theo đầu vào. Với `f(x) = x²`:

```text
f'(x) = 2x
```

Tại `x = 3`, đạo hàm bằng 6. Với thay đổi h đủ nhỏ, ta có xấp xỉ:

```text
f(3 + h) ≈ f(3) + 6h
```

Chẳng hạn, `h = 0,01` cho xấp xỉ `9,06`; giá trị thật là `3,01² = 9,0601`. Xấp xỉ bỏ qua phần `h²` trong ví dụ này.

Đạo hàm thường giúp ta trả lời: tăng một tham số một chút thì sai số tăng hay giảm, mức độ nhạy của đầu ra ra sao và tại đâu một mô hình thay đổi nhanh. Nó mô tả hành vi cục bộ; không tự cho một kết luận đúng trên toàn bộ miền.

### 4.2. Nhiều tham số dẫn đến đạo hàm riêng và gradient

Một hàm có thể phụ thuộc vào nhiều biến. Ví dụ:

```text
L(a, b) = (a − 2)² + (b + 1)²
```

Đạo hàm riêng theo a xem b như cố định; đạo hàm riêng theo b xem a như cố định:

```text
∂L/∂a = 2(a − 2)
∂L/∂b = 2(b + 1)
```

Vector gom các đạo hàm riêng là **gradient**:

```text
∇L(a, b) = (2(a − 2), 2(b + 1))
```

Với hàm khả vi, gradient liên hệ với mức thay đổi cục bộ theo các hướng trong không gian tham số. Theo hình học Euclid, hướng âm của gradient là hướng giảm nhanh nhất tại điểm đang xét khi so sánh các hướng có cùng độ dài. Nhận xét này là cơ sở cho một họ phương pháp tối ưu hóa, nhưng không bảo đảm rằng mọi bước đi hữu hạn theo hướng đó đều làm giá trị hàm giảm.

### 4.3. Tích phân mô tả sự tích lũy

Đạo hàm nhìn vào tốc độ thay đổi. Tích phân có thể mô tả lượng tích lũy từ một tốc độ theo thời gian hoặc diện tích dưới một đường cong, với các điều kiện phù hợp.

Ví dụ, nếu r(t) là mô hình tốc độ truyền dữ liệu tính bằng MB mỗi giây, thì lượng dữ liệu truyền trong khoảng từ thời điểm a đến b được mô hình bằng:

```text
D = ∫ từ a đến b r(t) dt
```

Nếu r(t) luôn bằng 2 MB/s trong 5 giây, lượng dữ liệu theo mô hình là `2 × 5 = 10 MB`.

Đơn vị giúp kiểm tra ý nghĩa: tốc độ có đơn vị MB/s, nhân với khoảng thời gian theo giây tạo lượng dữ liệu theo MB. Với dữ liệu đo rời rạc, việc xấp xỉ tích phân còn phụ thuộc cách lấy mẫu và phương pháp tính.

### 4.4. Giải tích không thay thế mọi suy luận rời rạc

Số phần tử của mảng, số máy chủ và số lần lặp là các đại lượng rời rạc. Không thể mặc nhiên coi đạo hàm là câu trả lời trực tiếp cho mọi thay đổi của chúng.

Đôi khi ta dùng một hàm liên tục để xấp xỉ hoặc thư giãn một bài toán rời rạc. Kết quả khi đó cần được đối chiếu lại với miền gốc. Một nghiệm “2,6 máy chủ” có thể hữu ích trong mô hình trung gian nhưng không phải cấu hình triển khai hợp lệ nếu mỗi máy chủ là một đơn vị không thể chia nhỏ.

Giải tích có thể hỗ trợ phân tích tăng trưởng và các xấp xỉ liên tục. Tính đúng đắn của một thuật toán trên cấu trúc rời rạc vẫn thường cần logic, bất biến, quy nạp và các công cụ rời rạc tương ứng.

## 5. Tối ưu hóa: chọn phương án theo mục tiêu và ràng buộc

### 5.1. Một bài toán tối ưu cần ba thành phần

Một mô hình tối ưu hóa phải xác định:

1. **Biến quyết định:** những giá trị ta được phép chọn.
2. **Hàm mục tiêu:** cách đo phương án tốt đến mức nào.
3. **Miền khả thi:** các phương án thỏa ràng buộc.

Ví dụ, chia 100 đơn vị công việc cho hai máy giống nhau. Đặt x là lượng giao cho máy thứ nhất, máy thứ hai nhận `100 − x`. Một mô hình chi phí giả định là:

```text
Minimize C(x) = x² + (100 − x)²
Subject to 0 ≤ x ≤ 100
```

Đây là mô hình toán được chọn để minh họa, không phải quy luật chi phí của mọi hệ thống thật.

Ta biến đổi:

```text
C(x) = 2(x − 50)² + 5000
```

Vì bình phương không âm, C nhỏ nhất tại `x = 50`. Hai máy nhận 50 đơn vị mỗi máy. Nghiệm này vẫn hợp lệ nếu yêu cầu x là số nguyên.

Nếu hai máy có năng lực khác nhau hoặc công việc không thể chia tùy ý, cần thay hàm mục tiêu hay ràng buộc. Tối ưu chính xác một mô hình sai vẫn có thể đưa ra quyết định kém cho hệ thống thực.

### 5.2. Tối ưu hóa có thể là rời rạc hoặc liên tục

| Loại bài toán | Biến quyết định | Ví dụ |
|---|---|---|
| Liên tục | Các giá trị thực trong một miền | Chọn trọng số của một mô hình dự đoán |
| Rời rạc | Các lựa chọn hữu hạn hoặc đếm được | Chọn đường đi, chọn tập công việc, xếp thứ tự tác vụ |
| Hỗn hợp | Kết hợp biến rời rạc và liên tục | Chọn máy nào được bật và mức tải cho từng máy |

Không phải tối ưu hóa nào cũng dùng đạo hàm. Một thuật toán tìm đường ngắn nhất cũng giải một bài toán tối ưu, dù đối tượng chính là đồ thị và các đường đi rời rạc. Ngược lại, bài toán có biến liên tục cũng có thể thiếu đạo hàm tại một số điểm hoặc phải dùng công cụ khác.

### 5.3. Cực tiểu cục bộ, toàn cục và biên của miền

Một điểm là cực tiểu cục bộ nếu nó tốt ít nhất bằng các điểm khả thi đủ gần. Một nghiệm tối ưu toàn cục phải tốt ít nhất bằng mọi điểm khả thi trong miền.

Trong nhiều bài toán khả vi, giải phương trình đạo hàm bằng 0 giúp tìm các điểm cần xem xét ở bên trong miền. Nhưng:

- Đạo hàm bằng 0 có thể xuất hiện tại cực đại hoặc điểm không phải cực trị.
- Nghiệm tối ưu có thể nằm ở biên, nơi đạo hàm không bằng 0.
- Hàm có thể không khả vi ở nghiệm tối ưu.
- Miền không bị chặn hoặc không có tính chất phù hợp có thể khiến không tồn tại nghiệm đạt giá trị nhỏ nhất.

Ví dụ:

```text
Minimize f(x) = (x − 3)²
Subject to 0 ≤ x ≤ 2
```

Nghiệm là `x = 2`, dù `f'(2) = −2`. Điểm có đạo hàm bằng 0 là `x = 3`, nhưng nằm ngoài miền khả thi.

Với các bài toán lồi, ta có những tính chất hữu ích để liên hệ tối ưu cục bộ với toàn cục. Tuy nhiên, phải kiểm tra cả dạng hàm và miền ràng buộc trước khi áp dụng kết luận đó; không thể suy ra chỉ vì thuật toán đang làm giá trị mục tiêu giảm.

## 6. Một ví dụ liên kết cả bốn lĩnh vực

Ta muốn dự đoán y từ một đặc trưng x bằng mô hình:

```text
y_hat = wx
```

w là tham số cần chọn. Để phép tính dễ theo dõi, chưa thêm độ lệch và dùng hai mẫu:

| Mẫu | x | y |
|---|---:|---:|
| 1 | 1 | 2 |
| 2 | 2 | 4 |

### 6.1. Góc nhìn xác suất: dữ liệu đến từ đâu?

Trong bài toán thực, đầu ra quan sát có thể được mô hình hóa:

```text
Y = w_* X + ε
```

Trong đó `w_*` biểu thị tham số của mô hình sinh dữ liệu giả định, còn ε là nhiễu. Muốn suy ra kết luận thống kê phải nói rõ các giả thiết, chẳng hạn về phân phối của dữ liệu, cách lấy mẫu và tính chất của nhiễu.

Hai mẫu trên chỉ là bộ dữ liệu minh họa không có sai lệch so với quy tắc `y = 2x`. Chúng không đủ để khẳng định mọi dữ liệu tương lai đều tuân theo quy tắc đó. Phần xác suất giúp ta diễn đạt sự khác nhau giữa khớp dữ liệu đã thấy và dự đoán đáng tin trên dữ liệu chưa thấy.

### 6.2. Góc nhìn đại số tuyến tính: viết dự đoán cho nhiều mẫu

Xếp dữ liệu thành ma trận và vector:

```text
    [1]       [2]
X = [2],  y = [4]

y_hat = Xw
```

Ở đây X có kích thước `2 × 1`, w có thể được xem như vector một chiều, và `y_hat` là vector hai dự đoán. Với nhiều đặc trưng, cách viết `Xw` vẫn giữ nguyên, chỉ kích thước thay đổi.

### 6.3. Góc nhìn tối ưu hóa: quyết định điều gì là tốt

Chọn sai số bình phương trung bình trên hai mẫu:

```text
L(w) = [(w − 2)² + (2w − 4)²] / 2
     = (5/2)(w − 2)²
```

Bài toán là chọn w thực để L(w) nhỏ nhất. Vì `(w − 2)² ≥ 0`, nghiệm tối ưu là `w = 2`, với giá trị L bằng 0.

Hàm mục tiêu là một lựa chọn của người xây dựng mô hình. Nếu dùng sai số tuyệt đối, thêm phạt tham số hoặc đặt ràng buộc, bài toán có thể đổi. Trước khi tìm thuật toán nhanh, cần chắc rằng mục tiêu đo đúng điều quan tâm.

### 6.4. Góc nhìn giải tích: tính hướng thay đổi

Đạo hàm của L là:

```text
L'(w) = 5(w − 2)
```

- Nếu `w < 2`, đạo hàm âm; tăng w một chút làm L giảm.
- Nếu `w > 2`, đạo hàm dương; giảm w một chút làm L giảm.
- Nếu `w = 2`, đạo hàm bằng 0 và phép biến đổi bình phương ở trên xác nhận đó là nghiệm nhỏ nhất toàn cục.

Ở đây ta có thể giải trực tiếp. Với nhiều tham số và dạng hàm phức tạp hơn, đạo hàm hoặc gradient thường được dùng trong một thuật toán lặp.

### 6.5. Gradient descent: một cách tìm bằng các bước lặp

Quy tắc cập nhật một chiều:

```text
w_next = w_current − ηL'(w_current)
```

η là độ lớn bước đi, thường gọi là tốc độ học trong ngữ cảnh huấn luyện mô hình. Với `η = 0,1` và bắt đầu tại `w = 0`:

| Bước | w hiện tại | L'(w) | L(w) |
|---|---:|---:|---:|
| 0 | 0 | −10 | 10 |
| 1 | 1 | −5 | 2,5 |
| 2 | 1,5 | −2,5 | 0,625 |
| 3 | 1,75 | −1,25 | 0,15625 |

Mỗi bước làm khoảng cách tới 2 giảm một nửa. Có thể thấy trực tiếp từ quy tắc:

```text
w_next − 2 = (1 − 5η)(w_current − 2)
```

Với η bằng 0,1, hệ số là 0,5. Nhưng nếu η bằng 0,5, hệ số là −1,5: trừ trường hợp đã bắt đầu đúng tại 2, sai lệch đổi dấu và độ lớn tăng qua các bước. Vì vậy, “đi ngược gradient” chưa đủ để bảo đảm hội tụ; độ lớn bước và tính chất bài toán cũng quan trọng.

Mã giả tương ứng:

```text
w = 0
eta = 0.1

repeat 3 times:
    gradient = 5 * (w - 2)
    w = w - eta * gradient
```

Ví dụ này cho thấy vai trò của từng lĩnh vực mà không đồng nhất chúng:

- Xác suất đặt câu hỏi về dữ liệu và mức không chắc chắn của dự đoán.
- Đại số tuyến tính tổ chức các mẫu và phép tính dự đoán.
- Giải tích cung cấp đạo hàm của hàm mất mát.
- Tối ưu hóa xác định mục tiêu và sử dụng một quy trình để tìm tham số.

## 7. Công cụ toán liên hệ thế nào với tính đúng đắn của phần mềm?

Những công cụ trên bổ sung cho logic và toán rời rạc, vì mỗi tầng có một loại câu hỏi riêng.

| Tầng xem xét | Câu hỏi ví dụ | Công cụ liên quan |
|---|---|---|
| Đặc tả và cấu trúc | Kích thước X và w có tương thích không? | Tập hợp, hàm, kiểu dữ liệu, đại số tuyến tính |
| Hành vi thuật toán | Sau mỗi bước, giá trị có còn thuộc miền cho phép không? | Logic, bất biến, chứng minh |
| Chất lượng nghiệm | Thuật toán tiến đến nghiệm nào, với điều kiện gì? | Tối ưu hóa, giải tích, đại số tuyến tính |
| Chất lượng dự đoán | Mô hình hoạt động thế nào với dữ liệu mới? | Xác suất, thống kê và thiết kế đánh giá |
| Chi phí thực thi | Số phép tính tăng thế nào khi số mẫu hoặc số chiều tăng? | Phân tích thuật toán, toán rời rạc |

Một chương trình có thể tính đúng giá trị `Xw` nhưng dự đoán kém vì dữ liệu không đại diện. Một phương pháp có cơ sở hội tụ trên số thực có thể gặp sai số khi cài đặt bằng số dấu phẩy động. Một mô hình có sai số huấn luyện nhỏ vẫn có thể hoạt động kém trên dữ liệu khác.

Do đó cần phân biệt các khẳng định: “công thức đúng”, “cài đặt đúng công thức”, “thuật toán tìm được nghiệm phù hợp” và “mô hình giải quyết tốt bài toán thực”. Chứng cứ cho một khẳng định không tự động chứng minh các khẳng định còn lại.

## 8. Học đến đâu để phục vụ đúng loại bài toán?

Không có một thứ tự duy nhất cho mọi mục tiêu. Có thể dùng bảng dưới để xác định nền tảng cần bổ sung khi gặp bài toán cụ thể.

| Hướng bài toán | Kiến thức nên nắm trước | Phần cần mở rộng khi bài toán yêu cầu |
|---|---|---|
| Độ trễ, lỗi, lấy mẫu, thuật toán ngẫu nhiên | Biến cố, xác suất có điều kiện, kỳ vọng | Phân phối, độ biến động, suy luận thống kê |
| Dữ liệu nhiều đặc trưng, đồ họa, hệ phương trình | Vector, ma trận, kích thước, tích vô hướng | Không gian vector, hạng, cơ sở, phân rã ma trận |
| Mô hình thay đổi liên tục, độ nhạy | Hàm, giới hạn, đạo hàm | Đạo hàm nhiều biến, tích phân, quy tắc dây chuyền |
| Tìm cấu hình, tham số hoặc phương án tốt | Biến quyết định, mục tiêu, ràng buộc | Tính lồi, điều kiện tối ưu, thuật toán phù hợp miền |

Một số phụ thuộc thường gặp:

```text
Tập hợp, hàm, logic, ký hiệu tổng
        ├── Xác suất cơ bản
        ├── Vector và ma trận
        └── Hàm số và giới hạn → Đạo hàm

Vector, ma trận + đạo hàm nhiều biến
        → Nhiều phương pháp tối ưu hóa liên tục

Đồ thị, tổ hợp, lập luận rời rạc
        → Nhiều bài toán tối ưu hóa rời rạc
```

Sơ đồ chỉ biểu diễn một số mối liên hệ, không yêu cầu hoàn tất toàn bộ một nhánh mới được học nhánh khác. Khi gặp một công thức, hãy bắt đầu từ ý nghĩa của đầu vào, đầu ra, miền và giả thiết; sau đó mới đi vào kỹ thuật tính.

## 9. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu chính xác hơn |
|---|---|
| Kỳ vọng là giá trị chắc chắn xảy ra | Kỳ vọng là trung bình theo phân phối; có thể không trùng một giá trị quan sát nào |
| Hai sự kiện khác nhau thì độc lập | Độc lập là một tính chất xác suất cần giả thiết hoặc chứng minh |
| Xác suất có điều kiện đổi chiều vẫn giữ nguyên | `P(A | B)` và `P(B | A)` thường khác nhau |
| Ma trận chỉ là bảng số nên nhân từng ô là được | Tích ma trận và tích từng phần tử là các phép toán khác nhau |
| Mọi biến đổi viết bằng vector đều tuyến tính | Tính tuyến tính phải thỏa quy tắc bảo toàn cộng và nhân với số |
| Đạo hàm bằng 0 là đã tìm xong nghiệm tối ưu | Cần kiểm tra loại điểm, biên, miền và tính toàn cục |
| Tối ưu hóa luôn cần giải tích | Có nhiều bài toán và thuật toán tối ưu rời rạc |
| Sai số huấn luyện nhỏ nghĩa là dự đoán tương lai tốt | Cần đánh giá trên dữ liệu phù hợp và xem các giả thiết về dữ liệu |
| Mô hình toán tốt tự bảo đảm cài đặt đúng | Còn phải xét biểu diễn số, điều kiện đầu vào và hành vi chương trình |

## 10. Bài tập tự kiểm tra

### Bài 1: Nhận diện vai trò

Với mỗi yêu cầu sau, nêu lĩnh vực đóng vai trò trực tiếp nhất và giải thích một câu:

1. Tính xác suất một yêu cầu vượt ngưỡng thời gian.
2. Biểu diễn 1.000 mẫu, mỗi mẫu có 8 đặc trưng, và tính một dự đoán cho mỗi mẫu bằng cùng vector trọng số.
3. Tính tốc độ thay đổi của hàm sai số theo một tham số.
4. Tìm đường đi có tổng chi phí nhỏ nhất trên một đồ thị.

### Bài 2: Kỳ vọng và ngưỡng

Một mô hình thời gian T nhận giá trị 5 ms với xác suất 0,9 và 55 ms với xác suất 0,1. Tính `E[T]` và `P(T > 20 ms)`. Có thể kết luận mọi yêu cầu đều mất không quá `E[T]` không?

### Bài 3: Kiểm tra kích thước

X có kích thước `4 × 3`; w có kích thước `3 × 1`. Kích thước Xw là gì? Nếu đổi w thành ma trận `4 × 1`, tích Xw còn được xác định không?

### Bài 4: Tối ưu ở biên

Tìm giá trị x làm `f(x) = (x − 3)²` nhỏ nhất khi `0 ≤ x ≤ 2`. Vì sao giải riêng phương trình `f'(x) = 0` chưa đủ?

### Bài 5: Một bước cập nhật

Với `L(w) = (5/2)(w − 2)²`, bắt đầu tại `w = 2,9` và dùng `η = 0,1`. Tính đạo hàm tại điểm hiện tại và giá trị w sau một bước gradient descent. Khoảng cách tới nghiệm 2 thay đổi thế nào?

## 11. Gợi ý lời giải

**Bài 1.** Yêu cầu 1 dùng xác suất. Yêu cầu 2 dùng đại số tuyến tính, với X có kích thước `1000 × 8`, w có kích thước `8 × 1` và dự đoán có kích thước `1000 × 1`. Yêu cầu 3 dùng giải tích. Yêu cầu 4 là tối ưu hóa rời rạc, thường kết hợp với lý thuyết đồ thị và thiết kế thuật toán.

**Bài 2.** `E[T] = 5 × 0,9 + 55 × 0,1 = 10 ms`. Xác suất vượt 20 ms bằng 0,1. Không thể kết luận mọi yêu cầu mất không quá 10 ms, vì mô hình cho phép giá trị 55 ms với xác suất dương.

**Bài 3.** Xw có kích thước `4 × 1`. Khi w có kích thước `4 × 1`, hai kích thước bên trong là 3 và 4 không bằng nhau, nên phép nhân ma trận này không được xác định.

**Bài 4.** Nghiệm là `x = 2`, giá trị hàm bằng 1. Điểm `x = 3` giải phương trình đạo hàm bằng 0 nhưng không thuộc miền cho phép. Tối ưu có ràng buộc phải xét cả miền khả thi và các điểm biên liên quan.

**Bài 5.** `L'(2,9) = 5 × 0,9 = 4,5`. Cập nhật cho `w_next = 2,9 − 0,1 × 4,5 = 2,45`. Khoảng cách tới 2 giảm từ 0,9 xuống 0,45. Đây là hệ quả của hàm và bước đi cụ thể trong bài, không phải quy tắc giảm một nửa cho mọi bài toán gradient descent.

Khi xác định được mình đang hỏi về sự không chắc chắn, cấu trúc nhiều chiều, tốc độ thay đổi hay lựa chọn tối ưu, ta có thể đặt đúng công cụ vào bài toán. Các công cụ đó phát huy tác dụng khi được gắn với miền rõ ràng, giả thiết rõ ràng và cách kiểm tra kết luận; nền tảng logic và toán rời rạc tiếp tục cung cấp cơ sở để lập luận về chương trình và thuật toán sử dụng chúng.
