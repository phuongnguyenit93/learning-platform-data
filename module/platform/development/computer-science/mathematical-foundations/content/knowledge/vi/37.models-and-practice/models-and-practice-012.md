# Kiểm tra trường hợp biên, đơn vị đo và mức độ nhạy

Một mô hình toán học có thể đúng với các giá trị thông thường nhưng vẫn cho kết quả sai khi đầu vào ở sát giới hạn, khi đơn vị bị dùng lẫn lộn hoặc khi một thay đổi rất nhỏ trong dữ liệu làm đầu ra biến động lớn. Vì vậy, kiểm tra một mô hình không chỉ là thay vài giá trị vào công thức. Ta cần chủ động tìm **trường hợp biên**, xác nhận **đơn vị đo**, và đánh giá **mức độ nhạy** của kết quả đối với đầu vào.

Ba việc này liên kết chặt chẽ với nhau. Trường hợp biên cho biết mô hình hoạt động ở đâu và có thể hỏng ở đâu; phân tích đơn vị giúp phát hiện công thức sai về mặt thứ nguyên; phân tích độ nhạy cho biết kết quả đáng tin đến mức nào khi dữ liệu có sai số hoặc thay đổi. Chúng đặc biệt quan trọng khi mô hình được chuyển thành thuật toán trong khoa học máy tính.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Các kỹ thuật kiểm tra này rèn khả năng lập luận về tính đúng đắn, mô hình hóa vấn đề bằng ký hiệu và đánh giá giới hạn của kết quả tính toán.

## 1. Từ mô hình đến các câu hỏi cần kiểm tra

Một mô hình thường có dạng:

\[
y=f(x_1,x_2,\ldots,x_n;\boldsymbol\theta),
\]

trong đó:

- \(x_i\) là dữ liệu đầu vào.
- \(\boldsymbol\theta\) là các tham số của mô hình.
- \(y\) là đầu ra cần dự đoán hoặc tính toán.
- Miền xác định quy định những bộ đầu vào mà mô hình chấp nhận.

Khi đánh giá mô hình, cần trả lời ít nhất bốn câu hỏi:

1. **Miền hợp lệ:** những giá trị nào được phép? Có giá trị nào làm biểu thức không xác định hoặc gây tràn số không?
2. **Trường hợp biên:** mô hình có xử lý đúng giá trị nhỏ nhất, lớn nhất, bằng 0, rỗng, đơn vị hoặc cấu trúc suy biến không?
3. **Tính nhất quán đơn vị:** hai vế của một phương trình có cùng thứ nguyên không? Các phép cộng có đang kết hợp cùng loại đại lượng không?
4. **Độ nhạy:** một nhiễu nhỏ trong đầu vào hoặc tham số gây ra thay đổi bao nhiêu ở đầu ra?

Một mô hình có thể vượt qua ví dụ thông thường nhưng thất bại ở một trong các câu hỏi trên. Kiểm tra có hệ thống giúp phát hiện những lỗi khó thấy bằng cách thử ngẫu nhiên.

## 2. Trường hợp biên là gì?

**Trường hợp biên** (edge case hoặc boundary case) là đầu vào nằm tại, gần hoặc ngay bên ngoài một ranh giới quan trọng của miền hợp lệ hay cấu trúc dữ liệu.

Các ranh giới thường gặp:

- Giá trị nhỏ nhất và lớn nhất được phép.
- Số 0, số âm nhỏ nhất, số dương rất nhỏ.
- Tập rỗng, danh sách có một phần tử, danh sách có kích thước tối đa.
- Ma trận không, ma trận suy biến, ma trận có hạng thấp.
- Hai giá trị bằng nhau hoặc gần bằng nhau.
- Điểm nằm đúng trên biên hình học.
- Thời điểm đầu hoặc cuối của một khoảng.
- Số nguyên sát giới hạn biểu diễn.
- Giá trị làm mẫu số bằng 0, logarit có đối số không dương hoặc căn bậc hai có biểu thức âm.

Trường hợp biên không nhất thiết là đầu vào sai. Ví dụ \(n=0\) có thể là kích thước hợp lệ của một tập dữ liệu rỗng; \(x=0\) có thể là giá trị vật lý có ý nghĩa. Mô hình phải định nghĩa rõ giá trị nào hợp lệ, giá trị nào bị từ chối và kết quả cần trả về trong từng trường hợp.

### Phân biệt biên hợp lệ và ngoài miền

Giả sử một hàm nhận tỷ lệ \(p\) với:

\[
0\leq p\leq1.
\]

Các điểm:

- \(p=0\): biên dưới, vẫn hợp lệ.
- \(p=1\): biên trên, vẫn hợp lệ.
- \(p=-0,01\): ngoài miền.
- \(p=1,01\): ngoài miền.

Nếu chỉ kiểm tra một giá trị nằm giữa khoảng, chẳng hạn \(p=0,5\), ta chưa biết chương trình xử lý đúng các biên hay không.

## 3. Phân hoạch miền đầu vào để thiết kế kiểm thử

Một cách tổ chức kiểm thử là chia miền đầu vào thành các lớp tương đương (equivalence classes). Các giá trị trong cùng một lớp được kỳ vọng đi qua cùng nhánh xử lý hoặc có cùng tính chất liên quan.

Ví dụ, hàm kiểm tra tuổi hợp lệ trong khoảng từ 0 đến 120 có thể chia miền:

| Lớp đầu vào | Ví dụ | Kết quả mong đợi |
|---|---:|---|
| Nhỏ hơn biên dưới | \(-1\) | Từ chối |
| Đúng biên dưới | \(0\) | Chấp nhận |
| Bên trong | \(35\) | Chấp nhận |
| Đúng biên trên | \(120\) | Chấp nhận |
| Lớn hơn biên trên | \(121\) | Từ chối |
| Không phải số nguyên theo đặc tả | \(35,5\) | Từ chối hoặc xử lý theo quy định |

Từ mỗi lớp, chọn một hoặc nhiều giá trị đại diện. Với các ranh giới, nên kiểm tra ít nhất:

\[
b-\varepsilon,\qquad b,\qquad b+\varepsilon,
\]

trong đó \(b\) là ranh giới và \(\varepsilon\) là bước nhỏ phù hợp với kiểu dữ liệu, đơn vị và độ chính xác của hệ thống.

Với số nguyên, thay vì dùng \(\varepsilon\) tùy ý, thường kiểm tra \(b-1,b,b+1\). Với số dấu phẩy động, phải chú ý giá trị biểu diễn gần nhất ở hai phía của biên.

## 4. Các nhóm trường hợp biên nên xem xét

Không có danh sách cố định áp dụng cho mọi mô hình, nhưng các nhóm sau là điểm khởi đầu hữu ích.

### Giá trị rỗng và kích thước nhỏ

- Tập dữ liệu rỗng.
- Danh sách có một phần tử.
- Ma trận có một hàng hoặc một cột.
- Chuỗi rỗng và chuỗi chỉ có một ký tự.
- Đồ thị không có cạnh hoặc chỉ có một đỉnh.

Những trường hợp này thường làm lộ lỗi giả định rằng luôn có ít nhất hai phần tử, luôn tồn tại phần tử đầu tiên hoặc phép chia cho số lượng phần tử luôn hợp lệ.

### Giá trị bằng 0 và dấu

- Đầu vào bằng 0.
- Số dương rất nhỏ.
- Số âm rất nhỏ.
- Đổi dấu đầu vào.
- Số âm 0 trong số học dấu phẩy động khi có liên quan.

Ví dụ, công thức tỷ lệ:

\[
r=\frac{a-b}{b}
\]

không xác định khi \(b=0\). Nếu \(b\) có thể gần 0, kết quả cũng có thể rất lớn và nhạy với sai số.

### Giá trị cực lớn và cực nhỏ

Kiểm tra giá trị sát giới hạn kiểu dữ liệu, chẳng hạn số nguyên 32 bit có dấu:

\[
-2^{31}\leq n\leq2^{31}-1.
\]

Phép cộng hoặc nhân có thể tràn số nguyên nếu kết quả vượt giới hạn. Với số dấu phẩy động, cần xem xét overflow, underflow, vô cực và NaN.

### Giá trị trùng nhau và gần trùng nhau

Các thuật toán sắp xếp, phân loại, tìm giao điểm và giải phương trình có thể có nhánh đặc biệt khi hai giá trị bằng nhau hoặc gần bằng nhau. Ví dụ, hai điểm trùng nhau có thể làm vectơ hướng bằng 0; hai đường gần song song có thể khiến giao điểm tính được rất xa.

### Cấu trúc suy biến

Trong đại số tuyến tính và hình học, cần thử:

- Ma trận có hàng hoặc cột bằng 0.
- Ma trận có các hàng phụ thuộc tuyến tính.
- Tam giác có diện tích bằng 0 vì ba điểm thẳng hàng.
- Đa giác có cạnh dài 0.
- Vectơ có chuẩn bằng 0.

Các trường hợp này thường làm công thức chứa phép chia, chuẩn hóa hoặc phép nghịch đảo mất hiệu lực.

## 5. Giá trị sát ngưỡng và sai khác giữa dấu phẩy động

Trong tính toán số, kiểm tra đúng tại ngưỡng chưa đủ. Cần kiểm tra các giá trị biểu diễn gần nhất ở hai phía của ngưỡng.

Ví dụ, một chương trình chấp nhận điểm nếu:

\[
f(x)\leq\tau.
\]

Nếu kết quả tính toán là \(\tau\) cộng một sai số làm tròn rất nhỏ, phép so sánh có thể đưa điểm sang nhánh từ chối dù giá trị toán học chính xác nằm đúng trên biên.

Không nên tự ý thay mọi phép so sánh bằng bằng điều kiện gần đúng. Cách so sánh phải phù hợp ý nghĩa của đại lượng:

- Với số nguyên đếm chính xác, so sánh bằng thường là phù hợp.
- Với số đo thực nghiệm, nên dùng dung sai theo độ chính xác thiết bị.
- Với số dấu phẩy động, nên dùng dung sai tuyệt đối, tương đối hoặc kết hợp.

Một quy tắc kiểm tra gần bằng thường có dạng:

\[
|a-b|\leq \text{atol}+\text{rtol}\cdot\max(|a|,|b|),
\]

trong đó atol là dung sai tuyệt đối và rtol là dung sai tương đối. Hai dung sai cần được chọn theo đơn vị và thang đo của đại lượng.

## 6. Kiểm tra đơn vị đo

Một phương trình có thể đúng về hình thức đại số nhưng sai về mặt vật lý nếu các đơn vị không tương thích.

**Phân tích thứ nguyên** (dimensional analysis) kiểm tra loại đại lượng vật lý của từng số hạng, độc lập với giá trị số cụ thể.

Ví dụ:

\[
\text{quãng đường}=\text{vận tốc}\times\text{thời gian}.
\]

Nếu vận tốc đo bằng km/h và thời gian đo bằng giờ, kết quả có đơn vị km. Nhưng nếu thời gian được cung cấp bằng giây mà không chuyển đổi, phép nhân sẽ sai về đơn vị.

### Các thứ nguyên cơ bản

Trong hệ SI, các thứ nguyên cơ bản thường gặp:

| Đại lượng | Ký hiệu thứ nguyên | Đơn vị SI |
|---|---|---|
| Độ dài | \(L\) | mét (m) |
| Khối lượng | \(M\) | kilôgam (kg) |
| Thời gian | \(T\) | giây (s) |
| Dòng điện | \(I\) | ampe (A) |
| Nhiệt độ nhiệt động | \(\Theta\) | kelvin (K) |
| Lượng chất | \(N\) | mol (mol) |
| Cường độ sáng | \(J\) | candela (cd) |

Một đại lượng dẫn xuất được biểu diễn bằng tổ hợp lũy thừa của các thứ nguyên cơ bản. Ví dụ vận tốc có thứ nguyên:

\[
[v]=LT^{-1}.
\]

Gia tốc:

\[
[a]=LT^{-2}.
\]

Lực:

\[
[F]=MLT^{-2}.
\]

## 7. Quy tắc đồng nhất thứ nguyên

Trong một phương trình vật lý có ý nghĩa, các số hạng được cộng hoặc trừ phải có cùng thứ nguyên. Hai vế của phương trình cũng phải cùng thứ nguyên.

Ví dụ công thức:

\[
s=v_0t+\frac12at^2
\]

có các số hạng:

\[
[s]=L,
\]

\[
[v_0t]=(LT^{-1})T=L,
\]

\[
[at^2]=(LT^{-2})T^2=L.
\]

Do đó phương trình đồng nhất thứ nguyên.

Ngược lại, biểu thức:

\[
s=v_0+t
\]

không hợp lệ về thứ nguyên nếu \(v_0\) là vận tốc và \(t\) là thời gian, vì \(LT^{-1}\) không thể cộng với \(T\).

Phân tích thứ nguyên là một phép kiểm tra cần thiết nhưng không đủ để chứng minh công thức đúng. Hai công thức khác nhau vẫn có thể cùng thứ nguyên; ta còn phải kiểm tra giả thiết, điều kiện ban đầu và dữ liệu thực nghiệm.

## 8. Đổi đơn vị một cách có kiểm soát

Đổi đơn vị nên được thực hiện bằng hệ số chuyển đổi có thứ nguyên. Ví dụ:

\[
1\text{ km}=1000\text{ m},
\qquad
1\text{ h}=3600\text{ s}.
\]

Vận tốc \(72\text{ km/h}\) đổi sang m/s:

\[
72\frac{\text{km}}{\text{h}}
\times
\frac{1000\text{ m}}{1\text{ km}}
\times
\frac{1\text{ h}}{3600\text{ s}}
=20\text{ m/s}.
\]

Các đơn vị km và h triệt tiêu, còn lại m/s.

### Đổi đơn vị diện tích và thể tích

Phải lũy thừa cả hệ số chuyển đổi:

\[
1\text{ cm}=10^{-2}\text{ m}
\]

nên:

\[
1\text{ cm}^2=10^{-4}\text{ m}^2,
\qquad
1\text{ cm}^3=10^{-6}\text{ m}^3.
\]

Lỗi thường gặp là dùng hệ số đổi chiều dài cho diện tích hoặc thể tích mà quên bình phương hay lập phương.

### Nhiệt độ là trường hợp cần chú ý

Đổi từ độ C sang kelvin là phép cộng độ lệch:

\[
T_K=T_{^\circ C}+273,15.
\]

Đổi chênh lệch nhiệt độ thì:

\[
\Delta T_K=\Delta T_{^\circ C}.
\]

Vì vậy không được áp dụng công thức đổi nhiệt độ tuyệt đối như một phép nhân đơn giản cho mọi đại lượng nhiệt độ.

## 9. Đại lượng không thứ nguyên và chuẩn hóa

Một đại lượng không có thứ nguyên (dimensionless) là đại lượng mà các thứ nguyên cơ bản triệt tiêu hết. Ví dụ tỷ số:

\[
\frac{\text{chiều dài thứ nhất}}{\text{chiều dài thứ hai}}
\]

không có thứ nguyên nếu cả hai cùng đơn vị.

Các tỷ số không thứ nguyên hữu ích khi so sánh hệ thống ở những quy mô khác nhau. Trong tính toán, chuẩn hóa biến cũng giúp đưa các đại lượng có thang đo rất khác nhau về khoảng giá trị dễ xử lý.

Ví dụ, nếu \(x\) có miền từ \(10^6\) đến \(10^7\), còn \(y\) có miền từ \(10^{-4}\) đến \(10^{-3}\), một thuật toán tối ưu có thể gặp khó khăn do chênh lệch thang đo. Ta có thể đặt biến không thứ nguyên:

\[
\widetilde x=\frac{x}{10^6},
\qquad
\widetilde y=\frac{y}{10^{-4}}.
\]

Việc chuẩn hóa phải được đảo lại đúng cách khi diễn giải nghiệm theo đơn vị ban đầu.

## 10. Độ nhạy của một hàm

Độ nhạy mô tả mức đầu ra thay đổi khi đầu vào thay đổi. Với hàm một biến:

\[
y=f(x),
\]

đạo hàm:

\[
f'(x)=\frac{dy}{dx}
\]

đo tốc độ thay đổi cục bộ của \(y\) theo \(x\).

Với nhiễu nhỏ \(\Delta x\), nếu hàm khả vi:

\[
\boxed{
\Delta y\approx f'(x)\Delta x.
}
\]

Do đó:

\[
|\Delta y|\approx|f'(x)|\,|\Delta x|.
\]

Đạo hàm có độ lớn lớn cho thấy đầu ra nhạy với thay đổi tuyệt đối của đầu vào tại điểm đang xét.

### Ví dụ

Cho:

\[
f(x)=x^2.
\]

Đạo hàm:

\[
f'(x)=2x.
\]

Tại \(x=1\), độ nhạy cục bộ là 2. Tại \(x=100\), độ nhạy là 200. Cùng một thay đổi nhỏ tuyệt đối của \(x\) tạo ra thay đổi tuyệt đối của \(f\) lớn hơn ở vùng \(x=100\).

Tuy nhiên, so sánh độ nhạy chỉ bằng đạo hàm tuyệt đối có thể gây hiểu nhầm nếu đơn vị hoặc thang đo đầu vào khác nhau.

## 11. Độ nhạy tương đối và số điều kiện

Để so sánh độ nhạy không phụ thuộc đơn vị, ta xét thay đổi tương đối:

\[
\frac{|\Delta y|}{|y|}
\quad\text{và}\quad
\frac{|\Delta x|}{|x|}.
\]

Với \(x\neq0\), \(f(x)\neq0\), số điều kiện tương đối cục bộ của hàm một biến là:

\[
\boxed{
\kappa_f(x)=
\left|\frac{x f'(x)}{f(x)}\right|.
}
\]

Trong giới hạn nhiễu nhỏ:

\[
\frac{|\Delta f|}{|f(x)|}
\approx
\kappa_f(x)\frac{|\Delta x|}{|x|}.
\]

Nếu \(\kappa_f(x)\) lớn, sai số tương đối nhỏ ở đầu vào có thể tạo sai số tương đối lớn ở đầu ra.

### Ví dụ: bình phương

Với \(f(x)=x^2\):

\[
\kappa_f(x)=
\left|\frac{x\cdot2x}{x^2}\right|=2
\]

khi \(x\neq0\). Nghĩa là với nhiễu nhỏ, sai số tương đối của bình phương xấp xỉ gấp đôi sai số tương đối của đầu vào.

### Ví dụ: nghịch đảo

Với \(f(x)=1/x\):

\[
f'(x)=-\frac1{x^2},
\qquad
\kappa_f(x)=
\left|\frac{x(-1/x^2)}{1/x}\right|=1.
\]

Hàm nghịch đảo có số điều kiện tương đối cục bộ bằng 1 tại mọi \(x\neq0\), dù độ nhạy tuyệt đối tăng mạnh khi \(x\) gần 0. Điều này cho thấy phải phân biệt sai số tuyệt đối và tương đối.

## 12. Độ nhạy của hàm nhiều biến

Với:

\[
y=f(x_1,\ldots,x_n),
\]

gradient:

\[
\nabla f=
\left(
\frac{\partial f}{\partial x_1},
\ldots,
\frac{\partial f}{\partial x_n}
\right)
\]

cho biết mức thay đổi cục bộ theo từng biến.

Với nhiễu nhỏ \(\Delta\mathbf x\), nếu hàm khả vi:

\[
\boxed{
\Delta f\approx
\nabla f(\mathbf x)^T\Delta\mathbf x.
}
\]

Theo bất đẳng thức Cauchy–Schwarz:

\[
|\Delta f|
\lesssim
\|\nabla f(\mathbf x)\|_2
\|\Delta\mathbf x\|_2.
\]

Đây là cận cục bộ bậc nhất theo chuẩn 2. Nó cho thấy gradient lớn có thể làm đầu ra nhạy với nhiễu đầu vào, nhưng độ nhạy còn phụ thuộc hướng nhiễu.

### Đạo hàm theo hướng

Nếu \(\mathbf u\) là vectơ đơn vị, đạo hàm theo hướng:

\[
D_{\mathbf u}f(\mathbf x)
=\nabla f(\mathbf x)^T\mathbf u.
\]

Hướng gradient là hướng tăng nhanh nhất cục bộ; hướng ngược gradient là hướng giảm nhanh nhất.

### Ví dụ

Cho:

\[
f(x,y)=x^2+3y^2.
\]

Gradient:

\[
\nabla f=(2x,6y).
\]

Tại \((1,2)\):

\[
\nabla f(1,2)=(2,12).
\]

Vì thành phần theo \(y\) lớn hơn, trong các thay đổi có cùng độ lớn theo từng trục tọa độ, đầu ra nhạy hơn theo hướng \(y\) tại điểm này.

## 13. Lan truyền sai số đầu vào

Trong thực tế, đầu vào thường không chính xác tuyệt đối. Nếu các biến đầu vào có sai số nhỏ, ta có thể ước lượng sai số đầu ra bằng tuyến tính hóa.

Với hàm nhiều biến:

\[
y=f(\mathbf x),
\]

ta có:

\[
\Delta y\approx
\sum_{i=1}^{n}
\frac{\partial f}{\partial x_i}\Delta x_i.
\]

Nếu chỉ biết cận sai số:

\[
|\Delta x_i|\leq\varepsilon_i,
\]

thì cận bậc nhất:

\[
\boxed{
|\Delta y|
\lesssim
\sum_{i=1}^{n}
\left|\frac{\partial f}{\partial x_i}\right|
\varepsilon_i.
}
\]

Cận này giả sử các nhiễu có thể cùng hướng làm tăng độ lớn sai số. Nếu biết phân bố xác suất và tương quan của nhiễu, có thể dùng mô hình thống kê để ước lượng độ không chắc chắn khác.

### Ví dụ: diện tích hình chữ nhật

Diện tích:

\[
A=lw,
\]

với chiều dài \(l\), chiều rộng \(w\). Vi phân:

\[
dA=w\,dl+l\,dw.
\]

Nếu:

\[
|\Delta l|\leq0,1\text{ cm},\qquad
|\Delta w|\leq0,05\text{ cm},
\]

và \(l=20\text{ cm},w=10\text{ cm}\), cận sai số bậc nhất:

\[
|\Delta A|
\lesssim10(0,1)+20(0,05)
=2\text{ cm}^2.
\]

Diện tích danh định là \(200\text{ cm}^2\), nên sai số tương đối ước lượng không vượt quá khoảng 1% theo cận bậc nhất này.

## 14. Lan truyền độ không chắc chắn bằng ma trận Jacobian

Với đầu ra nhiều chiều:

\[
\mathbf y=F(\mathbf x),
\]

ma trận Jacobian:

\[
J_F(\mathbf x)=
\begin{bmatrix}
\frac{\partial F_1}{\partial x_1}&\cdots&
\frac{\partial F_1}{\partial x_n}\\
\vdots&\ddots&\vdots\\
\frac{\partial F_m}{\partial x_1}&\cdots&
\frac{\partial F_m}{\partial x_n}
\end{bmatrix}
\]

là phép tuyến tính hóa đầu vào thành thay đổi đầu ra:

\[
\Delta\mathbf y\approx J_F(\mathbf x)\Delta\mathbf x.
\]

Nếu đầu vào ngẫu nhiên có ma trận hiệp phương sai \(\Sigma_x\), xấp xỉ bậc nhất cho hiệp phương sai đầu ra là:

\[
\boxed{
\Sigma_y\approx
J_F\Sigma_xJ_F^T.
}
\]

Công thức này giả sử nhiễu đủ nhỏ để tuyến tính hóa quanh điểm danh định là hợp lý. Nếu hàm phi tuyến mạnh hoặc phân bố đầu vào rộng, cần phương pháp mô phỏng như Monte Carlo hoặc phân tích bậc cao.

## 15. Độ nhạy, độ điều kiện và độ ổn định

Ba khái niệm thường được dùng gần nhau nhưng mô tả các vấn đề khác nhau:

- **Độ nhạy:** đầu ra thay đổi bao nhiêu khi đầu vào thay đổi.
- **Số điều kiện:** thước đo định lượng độ nhạy của một bài toán theo chuẩn và mô hình nhiễu cụ thể.
- **Độ ổn định thuật toán:** thuật toán có kiểm soát sai số phát sinh trong quá trình tính toán hay không.

Một mô hình có thể vốn nhạy với đầu vào. Khi đó, dù thuật toán tính rất ổn định, dữ liệu đo không đủ chính xác vẫn có thể khiến đầu ra thiếu tin cậy.

Ngược lại, mô hình có điều kiện tốt nhưng thuật toán tính toán không ổn định vẫn có thể cho kết quả sai.

Khi đánh giá một kết quả số, cần tách riêng:

1. Sai số do dữ liệu đầu vào.
2. Sai số do mô hình hóa và giả thiết.
3. Sai số do thuật toán và số học hữu hạn.
4. Sai số do đo lường hoặc làm tròn đầu ra.

## 16. Kiểm thử theo tính chất và bất biến

Không phải lúc nào ta cũng biết đáp án chính xác cho mọi đầu vào. Khi đó, có thể kiểm tra các tính chất toán học mà mô hình phải thỏa.

### Bất biến (invariant)

Bất biến là một điều kiện phải đúng với mọi trạng thái hoặc kết quả hợp lệ.

Ví dụ:

- Xác suất luôn thuộc đoạn \([0,1]\).
- Tổng các tỷ lệ phân bổ bằng 1 nếu mô hình quy định phân bổ toàn bộ nguồn lực.
- Độ dài hoặc khoảng cách không âm.
- Ma trận hiệp phương sai đối xứng và bán xác định dương trong mô hình lý thuyết.
- Một phép sắp xếp phải giữ nguyên số phần tử và đa tập giá trị.

### Kiểm thử theo thuộc tính

Thay vì kiểm tra một đầu ra cụ thể, ta sinh nhiều đầu vào và kiểm tra thuộc tính tổng quát.

Ví dụ với hàm khoảng cách Euclid:

\[
d(\mathbf x,\mathbf y)=\|\mathbf x-\mathbf y\|_2,
\]

các tính chất cần có:

\[
d(\mathbf x,\mathbf y)\geq0,
\]

\[
d(\mathbf x,\mathbf y)=d(\mathbf y,\mathbf x),
\]

\[
d(\mathbf x,\mathbf x)=0.
\]

Nếu kiểm tra tam giác:

\[
d(\mathbf x,\mathbf z)
\leq d(\mathbf x,\mathbf y)+d(\mathbf y,\mathbf z).
\]

Trong tính toán dấu phẩy động, bất đẳng thức nên được kiểm tra với dung sai phù hợp.

### Kiểm thử biến hình (metamorphic testing)

Khi không có đáp án chuẩn dễ tính, ta biến đổi đầu vào theo một quan hệ mà đầu ra phải biến đổi theo quy luật đã biết.

Ví dụ, nếu mọi tọa độ được tịnh tiến cùng một vectơ \(\mathbf c\), khoảng cách không đổi:

\[
d(\mathbf x+\mathbf c,\mathbf y+\mathbf c)
=d(\mathbf x,\mathbf y).
\]

Nếu một chương trình tính khoảng cách thay đổi đáng kể sau phép tịnh tiến chung, có thể có lỗi trong công thức hoặc trong xử lý số.

## 17. Ví dụ tổng hợp: kiểm tra mô hình thời gian xử lý

Giả sử thời gian xử lý một lô dữ liệu được mô hình hóa:

\[
T(n,p)=\alpha n+\frac{\beta n}{p}+\gamma,
\]

trong đó:

- \(n\) là số bản ghi.
- \(p\) là số luồng xử lý.
- \(\alpha,\beta,\gamma\) là tham số được hiệu chỉnh từ dữ liệu.
- \(T\) đo bằng giây.

### Kiểm tra miền và trường hợp biên

Số bản ghi là số nguyên không âm:

\[
n\in\{0,1,2,\ldots\}.
\]

Số luồng phải là số nguyên dương:

\[
p\in\{1,2,\ldots,p_{\max}\}.
\]

Các ca cần thử:

- \(n=0,p=1\).
- \(n=1,p=1\).
- \(n\) lớn nhất theo giới hạn hệ thống.
- \(p=1\).
- \(p=p_{\max}\).
- \(p=0\), phải bị từ chối vì có phép chia cho 0.
- \(p<0\), phải bị từ chối.

### Kiểm tra đơn vị

Nếu \(\alpha\) và \(\beta\) có đơn vị giây trên bản ghi, thì:

\[
[\alpha n]=[\beta n/p]=T.
\]

Vì \(n,p\) là số đếm nên không có thứ nguyên vật lý. Do đó \(\gamma\) cũng phải có đơn vị giây để có thể cộng với hai số hạng còn lại.

### Kiểm tra độ nhạy

Đạo hàm riêng:

\[
\frac{\partial T}{\partial n}
=\alpha+\frac{\beta}{p},
\]

\[
\frac{\partial T}{\partial p}
=-\frac{\beta n}{p^2}.
\]

Mô hình dự đoán tăng số luồng làm giảm thời gian theo số hạng thứ hai, nhưng mức cải thiện giảm dần theo \(p^2\). Khi \(p\) lớn, tăng thêm một luồng có thể chỉ đem lại cải thiện nhỏ.

Đây là kết luận của mô hình. Hệ thống thật có thể có chi phí đồng bộ, tranh chấp CPU và giới hạn băng thông, nên cần kiểm chứng bằng đo đạc.

## 18. Ví dụ tổng hợp: công thức nghiệm phương trình bậc hai

Xét:

\[
ax^2+bx+c=0,\qquad a\neq0.
\]

Biệt thức:

\[
\Delta=b^2-4ac.
\]

Các trường hợp:

- \(\Delta>0\): có hai nghiệm thực phân biệt.
- \(\Delta=0\): có nghiệm kép.
- \(\Delta<0\): không có nghiệm thực.

### Trường hợp biên

Phải kiểm tra:

- \(a=0\): phương trình không còn là bậc hai.
- \(\Delta=0\): ranh giới giữa hai nghiệm thực và không có nghiệm thực.
- \(\Delta\) rất gần 0: dấu của biệt thức có thể nhạy với sai số làm tròn.
- \(b^2\) và \(4ac\) gần bằng nhau: phép trừ có thể gây triệt tiêu số có nghĩa.

### Kiểm tra đơn vị

Nếu \(x\) là thời gian, các số hạng \(ax^2\), \(bx\), \(c\) phải có cùng đơn vị. Do đó:

\[
[b]=[a]T,\qquad[c]=[a]T^2.
\]

### Ổn định công thức nghiệm

Công thức trực tiếp:

\[
x_{1,2}=\frac{-b\pm\sqrt{\Delta}}{2a}
\]

có thể mất độ chính xác khi \(|b|\) lớn và \(\sqrt{\Delta}\) gần \(|b|\), vì một tử số có thể là hiệu của hai số gần bằng nhau.

Một cách tính ổn định hơn trong nhiều trường hợp là đặt:

\[
q=-\frac12\left(b+\operatorname{sign}(b)\sqrt{\Delta}\right),
\]

với quy ước \(\operatorname{sign}(0)=1\), rồi tính:

\[
x_1=\frac qa,\qquad x_2=\frac cq.
\]

Nếu \(q=0\), cần xử lý riêng thay vì chia cho 0. Chẳng hạn khi \(b=0\) và \(\Delta\geq0\), có thể tính hai nghiệm bằng:

\[
x_{1,2}=\pm\sqrt{-\frac ca}.
\]

Cũng phải xử lý riêng \(a=0\), biệt thức âm khi chỉ tìm nghiệm thực, và các trường hợp số học tràn hoặc dưới chuẩn. Công thức thay thế không loại bỏ mọi vấn đề; nó chỉ giảm triệt tiêu trong những tình huống thích hợp.

## 19. Lập kế hoạch kiểm tra cho một mô hình

Một kế hoạch thực hành có thể theo thứ tự:

1. **Viết đặc tả miền:** xác định kiểu dữ liệu, đơn vị, miền hợp lệ và các giá trị bị cấm.
2. **Chia lớp đầu vào:** nhóm các giá trị có cùng hành vi dự kiến.
3. **Liệt kê ranh giới:** kiểm tra ngay dưới, tại và ngay trên từng biên.
4. **Kiểm tra cấu trúc suy biến:** rỗng, một phần tử, bằng nhau, phụ thuộc tuyến tính, mẫu số bằng 0.
5. **Phân tích thứ nguyên:** kiểm tra từng số hạng, hai vế và hệ số chuyển đổi.
6. **Chọn thước đo độ nhạy:** tuyệt đối, tương đối, đạo hàm, số điều kiện hoặc Jacobian.
7. **Lập ngân sách sai số:** phân biệt nhiễu dữ liệu, sai số mô hình và sai số số học.
8. **Kiểm tra bất biến:** xác nhận kết quả luôn nằm trong miền hoặc thỏa các tính chất toán học.
9. **Thử biến hình:** thay đổi đầu vào theo phép biến đổi có kết quả dự đoán được.
10. **Ghi lại giới hạn:** nêu rõ vùng mô hình đã được kiểm tra và các giả thiết chưa được xác minh.

## 20. Những lỗi thường gặp

- **Chỉ kiểm tra giá trị thông thường:** bỏ qua biên, giá trị rỗng và cấu trúc suy biến.
- **Coi biên là ngoài miền:** giá trị đúng tại giới hạn có thể vẫn hợp lệ theo đặc tả.
- **Chỉ thử đúng tại biên:** nên kiểm tra cả hai phía của biên để xác định nhánh xử lý.
- **Dùng epsilon tùy tiện:** bước kiểm tra phải phù hợp kiểu dữ liệu và đơn vị.
- **Cộng các đại lượng khác đơn vị:** cần đổi đơn vị và kiểm tra đồng nhất thứ nguyên trước khi cộng.
- **Quên lũy thừa khi đổi diện tích hoặc thể tích:** hệ số chuyển đổi phải được bình phương hoặc lập phương.
- **Nhầm nhiệt độ tuyệt đối với chênh lệch nhiệt độ:** phép đổi giữa Celsius và Kelvin có độ lệch.
- **Chỉ dùng đạo hàm tuyệt đối để so sánh độ nhạy:** cần cân nhắc đơn vị và dùng số điều kiện tương đối khi phù hợp.
- **Đồng nhất độ nhạy với độ ổn định thuật toán:** một mô hình nhạy có thể được tính bằng thuật toán ổn định nhưng vẫn nhạy với dữ liệu.
- **Bỏ qua tương quan giữa sai số đầu vào:** công thức cận đơn giản có thể quá bảo thủ hoặc không phản ánh cấu trúc thống kê.
- **Dùng kết quả tuyến tính hóa cho nhiễu lớn:** đạo hàm chỉ mô tả gần đúng cục bộ; cần mô phỏng hoặc phân tích phi tuyến khi thay đổi lớn.
- **Cho rằng kiểm thử chứng minh mô hình đúng trên mọi đầu vào:** kiểm thử cung cấp bằng chứng trong phạm vi đã thử; chứng minh toán học và xác thực thực nghiệm vẫn có vai trò riêng.

## 21. Bài tập tự kiểm tra

**Bài 1.** Một hàm nhận \(n\) là số phần tử của danh sách. Hãy nêu ít nhất năm trường hợp biên cần kiểm tra.

**Bài 2.** Một API nhận tỷ lệ \(p\) trong đoạn \([0,1]\). Nêu các giá trị nên thử quanh hai biên và kết quả mong đợi.

**Bài 3.** Kiểm tra tính đồng nhất thứ nguyên của:

\[
s=v_0t+\frac12at^2.
\]

**Bài 4.** Đổi \(90\text{ km/h}\) sang m/s.

**Bài 5.** Vì sao \(1\text{ cm}^2\) bằng \(10^{-4}\text{ m}^2\), không phải \(10^{-2}\text{ m}^2\)?

**Bài 6.** Tính số điều kiện tương đối cục bộ của \(f(x)=x^3\) tại \(x\neq0\).

**Bài 7.** Với \(A=lw\), viết công thức vi phân và ước lượng sai số đầu ra bậc nhất theo \(\Delta l,\Delta w\).

**Bài 8.** Nêu sự khác nhau giữa độ nhạy, số điều kiện và độ ổn định thuật toán.

**Bài 9.** Một chương trình tính khoảng cách Euclid. Nêu hai bất biến và một phép kiểm thử biến hình.

**Bài 10.** Vì sao công thức nghiệm bậc hai có thể mất độ chính xác khi \(-b\) và \(\sqrt{\Delta}\) gần bằng nhau?

### Đáp án gợi ý

1. Danh sách rỗng, một phần tử, hai phần tử, kích thước tối đa, kích thước vượt giới hạn, phần tử trùng nhau và phần tử không hợp lệ.
2. Thử \(p=-\varepsilon,0,\varepsilon,1-\varepsilon,1,1+\varepsilon\). Hai giá trị ngoài đoạn bị từ chối; hai biên 0 và 1 được chấp nhận; các giá trị bên trong được xử lý theo đặc tả.
3. \([v_0t]=LT^{-1}T=L\), \([at^2]=LT^{-2}T^2=L\), cùng thứ nguyên với \(s\).
4. \(90\times1000/3600=25\text{ m/s}\).
5. Vì hệ số đổi chiều dài phải được bình phương: \((10^{-2})^2=10^{-4}\).
6. \(\kappa_f=|xf'(x)/f(x)|=|x(3x^2)/x^3|=3\).
7. \(dA=w\,dl+l\,dw\), nên \(|\Delta A|\lesssim|w||\Delta l|+|l||\Delta w|\).
8. Độ nhạy đo thay đổi đầu ra; số điều kiện lượng hóa độ nhạy theo chuẩn và mô hình nhiễu; độ ổn định mô tả việc thuật toán kiểm soát sai số tính toán.
9. \(d(\mathbf x,\mathbf y)\geq0\), \(d(\mathbf x,\mathbf y)=d(\mathbf y,\mathbf x)\); tịnh tiến cả hai điểm cùng vectơ không làm thay đổi khoảng cách.
10. Phép trừ hai số gần bằng nhau gây triệt tiêu chữ số có nghĩa, khiến sai số làm tròn tương đối của tử số tăng mạnh.

## Kết luận

Kiểm tra trường hợp biên giúp xác định mô hình có hoạt động đúng tại giới hạn, với dữ liệu rỗng, giá trị cực trị và cấu trúc suy biến hay không. Phân tích đơn vị phát hiện các phép cộng, nhân hoặc chuyển đổi không nhất quán về thứ nguyên. Phân tích độ nhạy dùng đạo hàm, gradient, số điều kiện và lan truyền sai số để đánh giá mức tin cậy của đầu ra khi dữ liệu thay đổi. Kết hợp các kỹ thuật này với bất biến, kiểm thử theo thuộc tính và kiểm thử biến hình giúp xây dựng mô hình toán học rõ giả thiết, dễ kiểm chứng và an toàn hơn khi triển khai thành thuật toán.
