# Chuẩn vectơ, khoảng cách và các chuẩn thường gặp

Khi làm việc với vectơ, ta thường cần trả lời hai câu hỏi: một vectơ có độ lớn bao nhiêu và hai vectơ hoặc hai điểm cách nhau bao xa. Trong mặt phẳng, ta quen dùng độ dài Euclid; nhưng trong khoa học máy tính, nhiều bài toán cần những cách đo khác. Chẳng hạn, khoảng cách theo số bước đi trên lưới, độ lệch lớn nhất ở một tọa độ, hoặc tổng độ lệch tuyệt đối giữa các đặc trưng có thể phù hợp hơn.

**Chuẩn vectơ** là một hàm đo độ lớn của vectơ theo các tiên đề nhất quán. Từ một chuẩn, ta xây dựng được **khoảng cách** giữa hai vectơ bằng cách lấy chuẩn của hiệu. Các chuẩn \(L_1\), \(L_2\), \(L_p\) và \(L_\infty\) là những lựa chọn phổ biến; mỗi chuẩn nhấn mạnh một khía cạnh khác nhau của độ lớn và sai khác.

## 1. Độ lớn của vectơ và khái niệm chuẩn

Xét vectơ \(\mathbf{x}\in\mathbb{R}^n\):

\[
\mathbf{x}=(x_1,x_2,\ldots,x_n)^T.
\]

Một **chuẩn** (norm) là hàm:

\[
\|\cdot\|:\mathbb{R}^n\to\mathbb{R}
\]

gán cho mỗi vectơ một số thực không âm, thỏa mãn ba tiên đề:

1. **Không âm và xác định:**

\[
\|\mathbf{x}\|\geq0,\qquad
\|\mathbf{x}\|=0\iff\mathbf{x}=\mathbf{0}.
\]

2. **Đồng nhất theo trị tuyệt đối của vô hướng:**

\[
\|\alpha\mathbf{x}\|=|\alpha|\,\|\mathbf{x}\|
\]

với mọi vô hướng \(\alpha\in\mathbb{R}\).

3. **Bất đẳng thức tam giác:**

\[
\|\mathbf{x}+\mathbf{y}\|
\leq\|\mathbf{x}\|+\|\mathbf{y}\|.
\]

Tiên đề thứ nhất bảo đảm độ lớn không âm và chỉ vectơ không có độ lớn bằng 0. Tiên đề thứ hai cho biết phóng đại vectơ lên \(|\alpha|\) lần thì độ lớn cũng tăng lên \(|\alpha|\) lần. Bất đẳng thức tam giác nói rằng độ lớn của tổng không vượt quá tổng độ lớn của từng thành phần.

Chuẩn tổng quát hóa khái niệm độ dài của vectơ trong hình học. Không phải mọi hàm trả về một số không âm đều là chuẩn; hàm đó phải thỏa cả ba tiên đề.

## 2. Chuẩn \(L_1\): tổng trị tuyệt đối

Chuẩn \(L_1\), còn gọi là chuẩn Manhattan hoặc chuẩn taxicab, được định nghĩa:

\[
\boxed{\|\mathbf{x}\|_1=\sum_{i=1}^{n}|x_i|}.
\]

Nó cộng độ lớn của tất cả các thành phần, không để dấu âm triệt tiêu dấu dương.

Ví dụ, với \(\mathbf{x}=(3,-4,2)^T\):

\[
\|\mathbf{x}\|_1=|3|+|-4|+|2|=9.
\]

Trong hai chiều, tập điểm có cùng chuẩn \(L_1\) với tâm là gốc tạo thành hình thoi. Chuẩn này thường phù hợp khi tổng sai khác ở từng chiều có ý nghĩa, hoặc khi chuyển động chỉ được phép theo các trục tọa độ.

## 3. Chuẩn \(L_2\): độ dài Euclid

Chuẩn \(L_2\) là độ dài quen thuộc theo định lý Pythagoras:

\[
\boxed{
\|\mathbf{x}\|_2
=\sqrt{\sum_{i=1}^{n}x_i^2}
}.
\]

Ví dụ với \(\mathbf{x}=(3,-4,2)^T\):

\[
\|\mathbf{x}\|_2
=\sqrt{3^2+(-4)^2+2^2}
=\sqrt{29}.
\]

Trong hai chiều, tập điểm có cùng chuẩn \(L_2\) với tâm là gốc tạo thành đường tròn. Trong ba chiều, tập điểm đó tạo thành mặt cầu.

Chuẩn \(L_2\) phù hợp khi độ dài đường thẳng trong không gian Euclid là cách đo tự nhiên, ví dụ độ dịch chuyển hình học hoặc sai số Euclid giữa hai vectơ đặc trưng đã được chuẩn hóa phù hợp.

## 4. Chuẩn \(L_\infty\): thành phần lớn nhất

Chuẩn \(L_\infty\), còn gọi là chuẩn cực đại hoặc chuẩn Chebyshev, lấy trị tuyệt đối lớn nhất trong các thành phần:

\[
\boxed{
\|\mathbf{x}\|_\infty=\max_{1\leq i\leq n}|x_i|
}.
\]

Với \(\mathbf{x}=(3,-4,2)^T\):

\[
\|\mathbf{x}\|_\infty=\max(3,4,2)=4.
\]

Trong hai chiều, tập điểm có cùng chuẩn \(L_\infty\) với tâm là gốc tạo thành hình vuông có cạnh song song với các trục tọa độ.

Chuẩn này hữu ích khi ta quan tâm đến sai lệch lớn nhất ở một thành phần, chẳng hạn giới hạn sai số tối đa của từng tọa độ hoặc mức chênh lệch lớn nhất giữa hai cấu hình.

## 5. Chuẩn \(L_p\) tổng quát

Với \(p\geq1\), chuẩn \(L_p\) được định nghĩa:

\[
\boxed{
\|\mathbf{x}\|_p
=\left(\sum_{i=1}^{n}|x_i|^p\right)^{1/p}
}.
\]

Các trường hợp đặc biệt:

- \(p=1\): chuẩn \(L_1\).
- \(p=2\): chuẩn \(L_2\).
- Khi \(p\to\infty\): chuẩn tiến tới \(L_\infty\).

Tham số \(p\) điều chỉnh cách các thành phần lớn đóng góp vào độ lớn. Khi \(p\) tăng, các thành phần có trị tuyệt đối lớn thường chi phối kết quả nhiều hơn.

Ví dụ với \(\mathbf{x}=(3,4)\):

\[
\|\mathbf{x}\|_1=7,\qquad
\|\mathbf{x}\|_2=5,
\]

và:

\[
\|\mathbf{x}\|_3
=\sqrt[3]{3^3+4^3}
=\sqrt[3]{91}.
\]

### Vì sao yêu cầu \(p\geq1\)?

Điều kiện \(p\geq1\) bảo đảm công thức \(L_p\) thỏa bất đẳng thức tam giác. Nếu \(0<p<1\), biểu thức vẫn có thể đo một đại lượng không âm nhưng nói chung không phải chuẩn.

Chẳng hạn, với \(p=1/2\), đặt \(\mathbf{x}=(1,0)\), \(\mathbf{y}=(0,1)\). Khi đó:

\[
\|\mathbf{x}\|_{1/2}=1,\qquad
\|\mathbf{y}\|_{1/2}=1,
\]

nhưng:

\[
\|\mathbf{x}+\mathbf{y}\|_{1/2}
=(1+1)^2=4>2.
\]

Bất đẳng thức tam giác bị vi phạm. Trong học máy, một số hàm với \(0<p<1\) vẫn được dùng như đại lượng phạt gần thưa, nhưng phải gọi đúng là quasi-norm hoặc hàm phạt, không phải chuẩn theo định nghĩa trên.

## 6. So sánh các chuẩn qua một vectơ

Với \(\mathbf{x}=(3,-4,2)^T\), ta có:

| Chuẩn | Cách tính | Giá trị |
|---|---|---:|
| \(L_1\) | \(3+4+2\) | \(9\) |
| \(L_2\) | \(\sqrt{3^2+4^2+2^2}\) | \(\sqrt{29}\approx5.385\) |
| \(L_3\) | \(\sqrt[3]{3^3+4^3+2^3}\) | \(\sqrt[3]{99}\approx4.626\) |
| \(L_\infty\) | \(\max(3,4,2)\) | \(4\) |

Các giá trị khác nhau vì mỗi chuẩn dùng một quy tắc đo khác nhau. Không nên so sánh trực tiếp các con số chuẩn mà bỏ qua định nghĩa và mục đích đo.

Với mọi \(\mathbf{x}\in\mathbb{R}^n\), có các quan hệ:

\[
\|\mathbf{x}\|_\infty
\leq\|\mathbf{x}\|_2
\leq\|\mathbf{x}\|_1,
\]

\[
\|\mathbf{x}\|_1
\leq\sqrt{n}\,\|\mathbf{x}\|_2,
\qquad
\|\mathbf{x}\|_2
\leq\sqrt{n}\,\|\mathbf{x}\|_\infty.
\]

Các bất đẳng thức cho thấy những chuẩn khác nhau có thể có giá trị khác nhau nhưng vẫn kiểm soát lẫn nhau trong không gian hữu hạn chiều. Với một \(n\) cố định, mọi chuẩn trên \(\mathbb{R}^n\) tương đương theo nghĩa tồn tại các hằng số dương để chặn chuẩn này bằng bội của chuẩn kia. Điều đó không có nghĩa chúng cho cùng khoảng cách số hoặc cùng thứ tự gần–xa trong mọi ứng dụng.

## 7. Từ chuẩn đến khoảng cách

Chuẩn đo độ lớn của một vectơ tính từ vectơ không. Để đo khoảng cách giữa hai vectơ \(\mathbf{x}\) và \(\mathbf{y}\), ta lấy chuẩn của hiệu:

\[
\boxed{
d(\mathbf{x},\mathbf{y})=\|\mathbf{x}-\mathbf{y}\|
}.
\]

Đây là **khoảng cách do chuẩn sinh ra**. Hai vectơ giống nhau có khoảng cách 0; nếu chúng khác nhau, khoảng cách dương.

Với hai điểm có tọa độ \(\mathbf{x}\) và \(\mathbf{y}\), cùng công thức cũng biểu diễn khoảng cách giữa hai điểm khi ta dùng cấu trúc vectơ của không gian tọa độ.

### Ví dụ so sánh ba khoảng cách

Cho \(\mathbf{x}=(1,2)\), \(\mathbf{y}=(4,6)\). Hiệu hai vectơ là:

\[
\mathbf{x}-\mathbf{y}=(-3,-4).
\]

Khoảng cách \(L_1\):

\[
d_1(\mathbf{x},\mathbf{y})=|-3|+|-4|=7.
\]

Khoảng cách Euclid:

\[
d_2(\mathbf{x},\mathbf{y})
=\sqrt{(-3)^2+(-4)^2}=5.
\]

Khoảng cách \(L_\infty\):

\[
d_\infty(\mathbf{x},\mathbf{y})=\max(3,4)=4.
\]

Cùng hai điểm nhưng ba cách đo cho ba giá trị khác nhau. Lựa chọn nào phù hợp phụ thuộc vào ý nghĩa của khoảng cách trong bài toán.

## 8. Khoảng cách là một metric

Một hàm \(d:X\times X\to\mathbb{R}\) được gọi là **metric** (hàm khoảng cách) nếu với mọi \(x,y,z\in X\), nó thỏa:

1. **Không âm:** \(d(x,y)\geq0\).
2. **Đồng nhất:** \(d(x,y)=0\iff x=y\).
3. **Đối xứng:** \(d(x,y)=d(y,x)\).
4. **Bất đẳng thức tam giác:** \(d(x,z)\leq d(x,y)+d(y,z)\).

Khoảng cách sinh bởi một chuẩn thỏa cả bốn tính chất. Ta kiểm tra:

- Không âm và đồng nhất theo tiên đề chuẩn:

\[
d(\mathbf{x},\mathbf{y})
=\|\mathbf{x}-\mathbf{y}\|\geq0,
\]

và bằng 0 khi và chỉ khi \(\mathbf{x}-\mathbf{y}=\mathbf{0}\), tức \(\mathbf{x}=\mathbf{y}\).

- Đối xứng:

\[
d(\mathbf{x},\mathbf{y})
=\|\mathbf{x}-\mathbf{y}\|
=\|-(\mathbf{y}-\mathbf{x})\|
=\|\mathbf{y}-\mathbf{x}\|.
\]

- Bất đẳng thức tam giác:

\[
\begin{aligned}
d(\mathbf{x},\mathbf{z})
&=\|\mathbf{x}-\mathbf{z}\|\\
&=\|(\mathbf{x}-\mathbf{y})+(\mathbf{y}-\mathbf{z})\|\\
&\leq\|\mathbf{x}-\mathbf{y}\|
+\|\mathbf{y}-\mathbf{z}\|\\
&=d(\mathbf{x},\mathbf{y})+d(\mathbf{y},\mathbf{z}).
\end{aligned}
\]

Vì vậy mỗi chuẩn xác định một metric trên không gian vectơ tương ứng.

Chiều ngược lại không luôn đúng: một metric bất kỳ không nhất thiết được tạo ra từ chuẩn. Chẳng hạn, metric rời rạc đặt khoảng cách giữa hai phần tử khác nhau bằng 1 có thể được định nghĩa trên một tập bất kỳ, kể cả tập không có cấu trúc vectơ.

## 9. Các cách hiểu hình học của khoảng cách

### Khoảng cách Manhattan

Trong lưới đường phố chỉ cho phép đi ngang và dọc, khoảng cách giữa hai giao điểm là tổng số đơn vị phải đi theo từng trục. Đây chính là khoảng cách \(L_1\):

\[
d_1(\mathbf{x},\mathbf{y})
=\sum_i|x_i-y_i|.
\]

### Khoảng cách Euclid

Nếu có thể di chuyển theo đường thẳng trong mặt phẳng hoặc không gian, khoảng cách tự nhiên là:

\[
d_2(\mathbf{x},\mathbf{y})
=\sqrt{\sum_i(x_i-y_i)^2}.
\]

### Khoảng cách Chebyshev

Nếu mỗi bước cho phép thay đổi đồng thời nhiều tọa độ và chi phí được quyết định bởi số bước lớn nhất theo một trục, ta dùng:

\[
d_\infty(\mathbf{x},\mathbf{y})
=\max_i|x_i-y_i|.
\]

Ví dụ trên bàn cờ vua, nếu một quân vua được đi theo tám hướng và mỗi ô đi có chi phí bằng nhau, số bước ít nhất giữa hai ô là khoảng cách Chebyshev giữa tọa độ hai ô.

## 10. Chuẩn có trọng số

Trong dữ liệu thực tế, các thành phần có thể có mức độ quan trọng hoặc đơn vị khác nhau. Ta có thể gán trọng số dương để điều chỉnh đóng góp của từng chiều.

### Chuẩn Euclid có trọng số

Với \(w_i>0\):

\[
\boxed{
\|\mathbf{x}\|_{2,w}
=\sqrt{\sum_{i=1}^{n}w_i x_i^2}
}.
\]

Khoảng cách tương ứng:

\[
d_{2,w}(\mathbf{x},\mathbf{y})
=\sqrt{\sum_iw_i(x_i-y_i)^2}.
\]

Các trọng số phải dương để chuẩn chỉ bằng 0 khi mọi thành phần đều bằng 0. Nếu một trọng số bằng 0, một vectơ khác vectơ không vẫn có thể có độ đo bằng 0, nên biểu thức chỉ còn là bán chuẩn (seminorm).

### Chuẩn \(L_1\) có trọng số

Với \(w_i>0\):

\[
\|\mathbf{x}\|_{1,w}=\sum_iw_i|x_i|.
\]

Trọng số lớn làm sai khác ở chiều tương ứng đóng góp nhiều hơn vào độ lớn hoặc khoảng cách.

### Ví dụ về chuẩn hóa đặc trưng

Giả sử một bản ghi có hai đặc trưng:

- Thời gian phản hồi tính bằng mili giây, thường nằm trong khoảng 0–1000.
- Tỷ lệ lỗi, nằm trong khoảng 0–1.

Nếu dùng khoảng cách Euclid trực tiếp, sai khác vài trăm mili giây có thể lấn át hoàn toàn sai khác tỷ lệ lỗi. Ta có thể chuẩn hóa đặc trưng về thang đo phù hợp hoặc chọn trọng số dựa trên ý nghĩa của bài toán. Việc chọn trọng số phải được giải thích; không có một bộ trọng số đúng cho mọi mục tiêu.

## 11. Chuẩn và khoảng cách trong không gian nhiều chiều

Trong học máy, mỗi đối tượng thường được biểu diễn bởi vectơ đặc trưng:

\[
\mathbf{x}=(x_1,x_2,\ldots,x_n).
\]

Khoảng cách giữa hai đối tượng có thể được dùng để:

- Tìm các điểm dữ liệu gần nhau.
- Phân cụm đối tượng.
- Tìm láng giềng gần nhất.
- Phát hiện điểm bất thường.
- Đánh giá sai số giữa vectơ dự đoán và vectơ mục tiêu.

Việc chọn chuẩn ảnh hưởng đến kết quả:

- \(L_1\) cộng sai khác tuyệt đối và thường ít bị một sai khác rất lớn chi phối hơn \(L_2\).
- \(L_2\) bình phương các sai khác trước khi cộng, nên sai khác lớn có ảnh hưởng mạnh.
- \(L_\infty\) chỉ quan tâm thành phần có sai khác lớn nhất.

Ở số chiều lớn, khoảng cách có thể trở nên kém phân biệt: khoảng cách gần nhất và xa nhất giữa các điểm có thể tương đối gần nhau trong một số phân phối dữ liệu. Đây là một khía cạnh của **lời nguyền số chiều**. Chuẩn hóa đặc trưng, chọn đặc trưng và hiểu phân phối dữ liệu quan trọng không kém việc chọn công thức khoảng cách.

Tích vô hướng và độ tương đồng cosine đôi khi được dùng để so sánh hướng của hai vectơ. Tuy nhiên, độ tương đồng cosine không phải là một chuẩn; biểu thức \(1-\text{cosine similarity}\) cũng không phải lúc nào là metric. Cần phân biệt độ đo tương đồng với chuẩn và metric.

## 12. Tính chuẩn và khoảng cách bằng Python

Đoạn mã sau cài đặt một số chuẩn và khoảng cách cơ bản mà không cần thư viện ngoài:

~~~python
from math import sqrt


def validate_same_dimension(x, y):
    if len(x) != len(y):
        raise ValueError("Vectors must have the same dimension")


def norm_l1(x):
    return sum(abs(value) for value in x)


def norm_l2(x):
    return sqrt(sum(value * value for value in x))


def norm_linf(x):
    return max((abs(value) for value in x), default=0)


def norm_lp(x, p):
    if p < 1:
        raise ValueError("A p-norm requires p >= 1")
    if p == float("inf"):
        return norm_linf(x)
    return sum(abs(value) ** p for value in x) ** (1 / p)


def distance(x, y, norm=norm_l2):
    validate_same_dimension(x, y)
    difference = [a - b for a, b in zip(x, y)]
    return norm(difference)


x = (1, 2)
y = (4, 6)

print(distance(x, y, norm_l1))   # 7
print(distance(x, y, norm_l2))   # 5.0
print(distance(x, y, norm_linf)) # 4
print(norm_lp((3, 4), 3))        # 91 ** (1/3)
~~~

Hàm distance nhận một hàm chuẩn làm tham số, nhờ đó cùng một cặp vectơ có thể được đo theo nhiều cách. Trong mã dùng cho sản phẩm, cần xử lý riêng vectơ rỗng, dữ liệu không phải số, giá trị vô hạn hoặc NaN theo hợp đồng đầu vào của ứng dụng.

Ví dụ chuẩn Euclid có trọng số:

~~~python
def weighted_l2(x, weights):
    if len(x) != len(weights):
        raise ValueError("Weights and vector must have the same dimension")
    if any(weight <= 0 for weight in weights):
        raise ValueError("All weights must be positive")
    return sqrt(sum(
        weight * value * value
        for value, weight in zip(x, weights)
    ))


print(weighted_l2((3, 4), (4, 1)))  # sqrt(52)
~~~

## 13. Quy trình chọn chuẩn phù hợp

Khi lựa chọn một chuẩn hoặc metric cho bài toán, hãy xem xét:

1. **Ý nghĩa của sai khác:** tổng sai khác, độ dài đường thẳng hay sai khác lớn nhất là điều cần đo?
2. **Cấu trúc di chuyển:** có thể đi theo mọi hướng hay chỉ theo các trục?
3. **Đơn vị và thang đo:** các thành phần có cùng đơn vị và độ lớn tương đương không?
4. **Độ nhạy với ngoại lệ:** một sai khác rất lớn có nên chi phối toàn bộ độ đo không?
5. **Số chiều:** dữ liệu có nhiều chiều đến mức khoảng cách mất khả năng phân biệt không?
6. **Mục tiêu sử dụng:** cần một chuẩn toán học, một metric thỏa bất đẳng thức tam giác hay chỉ một hàm điểm tương đồng?

Không có chuẩn tốt nhất trong mọi trường hợp. Cần chọn theo cấu trúc dữ liệu và câu hỏi cần trả lời, sau đó kiểm tra xem kết quả có ổn định và dễ diễn giải hay không.

## 14. Lỗi thường gặp

- **Coi mọi hàm đo độ lớn là chuẩn:** phải kiểm tra không âm và xác định, đồng nhất vô hướng, và bất đẳng thức tam giác.
- **Quên trị tuyệt đối trong \(L_1\) hoặc \(L_p\):** thành phần âm không được phép triệt tiêu thành phần dương.
- **Nhầm \(L_2\) với tổng bình phương:** chuẩn \(L_2\) là căn bậc hai của tổng bình phương.
- **Dùng công thức \(L_p\) với \(0<p<1\) rồi gọi là chuẩn:** bất đẳng thức tam giác có thể bị vi phạm.
- **Đo khoảng cách bằng chuẩn của một điểm:** khoảng cách giữa hai điểm phải dùng hiệu \(\mathbf{x}-\mathbf{y}\).
- **Cho rằng chuẩn và metric là cùng một khái niệm:** chuẩn đo độ lớn vectơ; metric đo khoảng cách giữa hai phần tử.
- **Bỏ qua thang đo đặc trưng:** một chiều có trị số lớn có thể chi phối khoảng cách dù không quan trọng hơn về mặt nghiệp vụ.
- **Cho rằng khoảng cách Euclid luôn phù hợp:** hình học của bài toán có thể phù hợp với Manhattan, Chebyshev hoặc một metric khác.
- **Coi cosine distance luôn là metric:** độ đo tương đồng không tự động thỏa mọi tiên đề của metric.

## 15. Bài tập tự kiểm tra

**Bài 1.** Cho \(\mathbf{x}=(2,-3,1)\). Tính các chuẩn \(L_1\), \(L_2\) và \(L_\infty\).

**Đáp án:**

\[
\|\mathbf{x}\|_1=2+3+1=6,
\]

\[
\|\mathbf{x}\|_2=\sqrt{2^2+(-3)^2+1^2}
=\sqrt{14},
\]

\[
\|\mathbf{x}\|_\infty=\max(2,3,1)=3.
\]

**Bài 2.** Cho hai điểm \(\mathbf{x}=(1,2)\), \(\mathbf{y}=(4,6)\). Tính khoảng cách Manhattan, Euclid và Chebyshev.

**Đáp án:**

\[
d_1=|1-4|+|2-6|=7,
\]

\[
d_2=\sqrt{(-3)^2+(-4)^2}=5,
\]

\[
d_\infty=\max(3,4)=4.
\]

**Bài 3.** Vì sao biểu thức \(L_{1/2}\) không phải chuẩn? Hãy chỉ ra tiên đề bị vi phạm.

**Đáp án:** Với \(\mathbf{x}=(1,0)\), \(\mathbf{y}=(0,1)\), ta có:

\[
\|\mathbf{x}+\mathbf{y}\|_{1/2}=4
>1+1
=\|\mathbf{x}\|_{1/2}+\|\mathbf{y}\|_{1/2}.
\]

Nó vi phạm bất đẳng thức tam giác.

**Bài 4.** Cho \(d(\mathbf{x},\mathbf{y})=\|\mathbf{x}-\mathbf{y}\|_2\). Giải thích vì sao \(d\) đối xứng.

**Đáp án:** Vì \(\mathbf{x}-\mathbf{y}=-(\mathbf{y}-\mathbf{x})\) và chuẩn thỏa \(\|-\mathbf{v}\|_2=|-1|\|\mathbf{v}\|_2=\|\mathbf{v}\|_2\), nên \(d(\mathbf{x},\mathbf{y})=d(\mathbf{y},\mathbf{x})\).

**Bài 5.** Một hệ thống có sai khác ở ba thành phần là \((2,-5,3)\). Nếu mục tiêu là giới hạn sai khác lớn nhất trên bất kỳ thành phần nào, nên dùng chuẩn nào và giá trị là bao nhiêu?

**Đáp án:** Dùng chuẩn \(L_\infty\):

\[
\|(2,-5,3)\|_\infty=\max(2,5,3)=5.
\]

**Bài 6.** Cho \(\mathbf{x}=(3,4)\) và trọng số \(w=(4,1)\). Tính chuẩn Euclid có trọng số.

**Đáp án:**

\[
\|\mathbf{x}\|_{2,w}
=\sqrt{4\cdot3^2+1\cdot4^2}
=\sqrt{52}.
\]

**Bài 7.** Vì sao cần cân nhắc chuẩn hóa trước khi tính khoảng cách giữa hai bản ghi có đặc trưng là thời gian tính bằng mili giây và tỷ lệ lỗi từ 0 đến 1?

**Đáp án:** Hai đặc trưng có thang đo rất khác nhau. Nếu không chuẩn hóa hoặc đặt trọng số, sai khác thời gian có thể chi phối khoảng cách và làm tỷ lệ lỗi gần như không ảnh hưởng. Cần chọn cách biến đổi dựa trên ý nghĩa và mục tiêu phân tích.

Chuẩn cung cấp cách đo độ lớn của vectơ, còn metric cung cấp cách đo khoảng cách giữa hai đối tượng. Các chuẩn \(L_1\), \(L_2\), \(L_p\) và \(L_\infty\) có những đặc tính và cách diễn giải riêng. Khi chọn độ đo cho một bài toán, cần xét hình học, đơn vị, thang đo và mục tiêu sử dụng để kết quả có ý nghĩa.
