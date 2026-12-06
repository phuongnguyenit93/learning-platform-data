# Công thức xác suất toàn phần

Trong một thí nghiệm ngẫu nhiên, xác suất của một biến cố đôi khi khó tính trực tiếp nhưng dễ tính hơn khi ta biết thí nghiệm rơi vào trường hợp nào. Chẳng hạn, xác suất một sản phẩm bị lỗi phụ thuộc vào dây chuyền đã sản xuất nó; xác suất một người đi xe buýt đúng giờ phụ thuộc vào tình trạng giao thông; xác suất một kết quả kiểm tra dương tính phụ thuộc vào việc người được kiểm tra có mang đặc điểm đang xét hay không.

**Công thức xác suất toàn phần** cho phép chia không gian mẫu thành các trường hợp loại trừ lẫn nhau và bao phủ mọi khả năng, rồi cộng xác suất của biến cố cần xét trong từng trường hợp sau khi đã nhân với xác suất xảy ra trường hợp đó.

Bài học xây dựng công thức từ phép phân hoạch, chứng minh bằng tính cộng của xác suất, trình bày cách đọc sơ đồ cây và giải các ví dụ về lựa chọn hộp, sản xuất và kiểm tra chẩn đoán. Ta cũng phân biệt công thức xác suất toàn phần với công thức Bayes và nhận diện những điều kiện cần kiểm tra trước khi áp dụng.

## 1. Ôn tập xác suất có điều kiện

Cho hai biến cố \(A,B\) trong không gian mẫu \(\Omega\). Nếu \(P(A)>0\), xác suất có điều kiện của \(B\) khi biết \(A\) đã xảy ra được định nghĩa:

\[
P(B\mid A)=\frac{P(A\cap B)}{P(A)}
\]

Từ định nghĩa, suy ra:

\[
\boxed{P(A\cap B)=P(B\mid A)P(A)}
\]

Đẳng thức này diễn giải rằng xác suất đồng thời xảy ra \(A\) và \(B\) bằng xác suất \(A\) nhân với xác suất \(B\) trong điều kiện \(A\).

Nếu \(P(A)=0\), biểu thức \(P(B\mid A)\) theo định nghĩa trên không xác định. Khi sử dụng công thức xác suất toàn phần, ta sẽ chỉ tính xác suất có điều kiện trên những trường hợp có xác suất dương.

## 2. Phân hoạch không gian mẫu

Một tập các biến cố \(A_1,A_2,\ldots,A_n\) tạo thành **phân hoạch** của không gian mẫu \(\Omega\) nếu thỏa mãn:

1. Mỗi \(A_i\) là biến cố trong \(\Omega\).
2. Các biến cố đôi một xung khắc:

\[
A_i\cap A_j=\varnothing\quad\text{khi }i\ne j
\]

3. Hợp của chúng là toàn bộ không gian mẫu:

\[
\bigcup_{i=1}^{n}A_i=\Omega
\]

Nói cách khác, trong mỗi lần thực hiện thí nghiệm, có đúng một biến cố \(A_i\) xảy ra.

Ví dụ, khi chọn ngẫu nhiên một ngày trong tuần, ba biến cố:

- \(A_1\): ngày được chọn là thứ Hai đến thứ Tư.
- \(A_2\): ngày được chọn là thứ Năm hoặc thứ Sáu.
- \(A_3\): ngày được chọn là thứ Bảy hoặc Chủ nhật.

là một phân hoạch vì chúng không giao nhau và bao phủ cả bảy ngày.

### Xác suất của các phần trong phân hoạch

Do các \(A_i\) đôi một xung khắc và hợp bằng \(\Omega\), tính cộng của xác suất cho:

\[
P(A_1)+P(A_2)+\cdots+P(A_n)=1
\]

Nếu một \(A_i\) có xác suất bằng 0, nó vẫn có thể là một phần của phân hoạch, nhưng không thể dùng \(P(B\mid A_i)\) theo định nghĩa thông thường. Trong công thức bên dưới, ta cộng trên các phần có xác suất dương.

## 3. Phát biểu công thức xác suất toàn phần

Cho \(A_1,A_2,\ldots,A_n\) là một phân hoạch của \(\Omega\), với \(P(A_i)>0\) cho các phần được xét. Với mọi biến cố \(B\):

\[
\boxed{
P(B)=\sum_{i=1}^{n}P(B\mid A_i)P(A_i)
}
\]

Viết đầy đủ:

\[
\begin{aligned}
P(B)={}&P(B\mid A_1)P(A_1)\\
&+P(B\mid A_2)P(A_2)\\
&+\cdots\\
&+P(B\mid A_n)P(A_n)
\end{aligned}
\]

Nếu một số phần \(A_i\) có xác suất 0, công thức được viết chính xác là:

\[
P(B)=\sum_{i:P(A_i)>0}P(B\mid A_i)P(A_i)
\]

Các phần có xác suất 0 đóng góp 0 vào \(P(B)\).

### Ý nghĩa trực quan

Ta chia khả năng xảy ra thành các trường hợp \(A_1,\ldots,A_n\). Trong trường hợp \(A_i\):

- \(P(A_i)\) là xác suất rơi vào trường hợp đó.
- \(P(B\mid A_i)\) là xác suất \(B\) xảy ra khi đã biết đang ở trường hợp đó.
- \(P(B\mid A_i)P(A_i)\) là xác suất vừa thuộc trường hợp \(A_i\), vừa xảy ra \(B\).

Vì các trường hợp không giao nhau và bao phủ toàn bộ không gian mẫu, ta cộng các đóng góp để nhận được xác suất tổng thể của \(B\).

## 4. Chứng minh công thức

Vì \(A_1,\ldots,A_n\) tạo thành phân hoạch nên:

\[
B=B\cap\Omega
=B\cap\left(\bigcup_{i=1}^{n}A_i\right)
\]

Phân phối phép giao qua phép hợp:

\[
B=\bigcup_{i=1}^{n}(B\cap A_i)
\]

Các biến cố \(B\cap A_i\) đôi một xung khắc vì các \(A_i\) đôi một xung khắc. Do tính cộng hữu hạn:

\[
P(B)=\sum_{i=1}^{n}P(B\cap A_i)
\]

Với mỗi \(i\) có \(P(A_i)>0\), theo định nghĩa xác suất có điều kiện:

\[
P(B\cap A_i)=P(B\mid A_i)P(A_i)
\]

Thay vào tổng:

\[
\boxed{P(B)=\sum_{i=1}^{n}P(B\mid A_i)P(A_i)}
\]

Đó là công thức xác suất toàn phần.

Với một phân hoạch đếm được vô hạn \(A_1,A_2,\ldots\), kết quả tương tự được suy ra từ tính cộng đếm được của xác suất:

\[
P(B)=\sum_{i=1}^{\infty}P(B\mid A_i)P(A_i)
\]

trong đó các số hạng có \(P(A_i)=0\) được bỏ qua.

## 5. Ví dụ 1: chọn một hộp rồi lấy một viên bi

Có hai hộp:

- Hộp \(H_1\) được chọn với xác suất \(P(H_1)=0.4\), chứa 3 bi đỏ và 2 bi xanh.
- Hộp \(H_2\) được chọn với xác suất \(P(H_2)=0.6\), chứa 1 bi đỏ và 4 bi xanh.

Sau khi chọn hộp, lấy ngẫu nhiên một viên bi từ hộp đó. Tính xác suất lấy được bi đỏ, ký hiệu \(R\).

Hai biến cố \(H_1,H_2\) tạo thành phân hoạch vì chắc chắn chọn đúng một trong hai hộp.

Xác suất lấy bi đỏ trong mỗi trường hợp:

\[
P(R\mid H_1)=\frac35=0.6
\]

\[
P(R\mid H_2)=\frac15=0.2
\]

Áp dụng công thức xác suất toàn phần:

\[
\begin{aligned}
P(R)
&=P(R\mid H_1)P(H_1)
+P(R\mid H_2)P(H_2)\\
&=0.6\cdot0.4+0.2\cdot0.6\\
&=0.24+0.12\\
&=\boxed{0.36}
\end{aligned}
\]

Vậy xác suất lấy được bi đỏ là \(0.36\), tức 36%.

Điểm quan trọng là xác suất đỏ của từng hộp được nhân với xác suất hộp đó được chọn. Không thể chỉ lấy trung bình cộng \(0.6\) và \(0.2\), vì hai hộp không có xác suất được chọn bằng nhau.

## 6. Sơ đồ cây xác suất

Sơ đồ cây giúp biểu diễn các trường hợp theo từng giai đoạn. Nhánh đầu tiên biểu diễn việc chọn trường hợp \(A_i\); nhánh tiếp theo biểu diễn kết quả cần xét trong điều kiện \(A_i\).

Với ví dụ hai hộp:

~~~text
                         Chọn hộp
                       /          \
                 H1 (0.4)          H2 (0.6)
                  /   \             /   \
             Đỏ .6  Xanh .4     Đỏ .2  Xanh .8
~~~

Xác suất của một đường đi từ gốc đến lá bằng tích các xác suất trên nhánh:

- Chọn \(H_1\) rồi lấy đỏ: \(0.4\cdot0.6=0.24\).
- Chọn \(H_2\) rồi lấy đỏ: \(0.6\cdot0.2=0.12\).

Hai đường đi này rời nhau và cùng tạo ra biến cố lấy được bi đỏ. Vì thế:

\[
P(R)=0.24+0.12=0.36
\]

Quy tắc đọc sơ đồ cây:

1. Nhân xác suất dọc theo một đường đi.
2. Cộng xác suất của các đường đi rời nhau dẫn đến biến cố cần xét.

Đây là cách trực quan để áp dụng công thức xác suất toàn phần trong thí nghiệm nhiều giai đoạn.

## 7. Ví dụ 2: sản phẩm từ nhiều dây chuyền

Một nhà máy có ba dây chuyền sản xuất:

| Dây chuyền | Tỷ lệ sản lượng | Tỷ lệ lỗi |
|---|---:|---:|
| \(D_1\) | 50% | 1% |
| \(D_2\) | 30% | 2% |
| \(D_3\) | 20% | 5% |

Chọn ngẫu nhiên một sản phẩm trong toàn bộ sản lượng. Tính xác suất sản phẩm bị lỗi \(L\).

Ba biến cố \(D_1,D_2,D_3\) tạo thành phân hoạch theo dây chuyền sản xuất. Ta có:

\[
P(L\mid D_1)=0.01,\quad
P(L\mid D_2)=0.02,\quad
P(L\mid D_3)=0.05
\]

Theo công thức xác suất toàn phần:

\[
\begin{aligned}
P(L)
&=0.01\cdot0.50
+0.02\cdot0.30
+0.05\cdot0.20\\
&=0.005+0.006+0.010\\
&=\boxed{0.021}
\end{aligned}
\]

Xác suất một sản phẩm bất kỳ bị lỗi là 2.1%.

Không thể lấy trung bình cộng \((1\%+2\%+5\%)/3\), vì ba dây chuyền đóng góp sản lượng khác nhau. Công thức toàn phần tự động gán trọng số theo tỷ lệ sản lượng.

## 8. Ví dụ 3: kiểm tra chẩn đoán

Giả sử một tình trạng có tỷ lệ xuất hiện trong quần thể là 1%. Một phép kiểm tra có:

- Độ nhạy 99%: nếu một người có tình trạng, xác suất kết quả dương tính là 99%.
- Tỷ lệ dương tính giả 5%: nếu một người không có tình trạng, xác suất kết quả dương tính là 5%.

Chọn ngẫu nhiên một người. Ký hiệu:

- \(D\): người đó có tình trạng.
- \(\overline D\): người đó không có tình trạng.
- \(+\): kết quả kiểm tra dương tính.

Ta có:

\[
P(D)=0.01,\qquad P(\overline D)=0.99
\]

\[
P(+\mid D)=0.99,\qquad
P(+\mid\overline D)=0.05
\]

Hai biến cố \(D,\overline D\) tạo thành phân hoạch. Xác suất có kết quả dương tính là:

\[
\begin{aligned}
P(+)
&=P(+\mid D)P(D)
+P(+\mid\overline D)P(\overline D)\\
&=0.99\cdot0.01+0.05\cdot0.99\\
&=0.0099+0.0495\\
&=\boxed{0.0594}
\end{aligned}
\]

Vậy tỷ lệ dương tính trong toàn bộ quần thể là 5.94%.

Ví dụ này cho thấy xác suất dương tính tổng thể chịu ảnh hưởng đồng thời của tỷ lệ nền và đặc tính kiểm tra. Một phép kiểm tra có độ nhạy cao vẫn có thể tạo ra nhiều kết quả dương tính giả khi tình trạng đang xét hiếm gặp.

## 9. Phân biệt xác suất toàn phần và công thức Bayes

Hai công thức thường xuất hiện cùng nhau nhưng trả lời hai câu hỏi khác nhau.

### Xác suất toàn phần: đi từ nguyên nhân đến kết quả

Khi biết xác suất các trường hợp \(A_i\) và xác suất \(B\) trong từng trường hợp, ta tính xác suất tổng thể của \(B\):

\[
P(B)=\sum_iP(B\mid A_i)P(A_i)
\]

### Bayes: đi từ kết quả về trường hợp

Khi đã quan sát \(B\), ta muốn biết xác suất trường hợp \(A_j\) thực sự xảy ra:

\[
\boxed{
P(A_j\mid B)=
\frac{P(B\mid A_j)P(A_j)}{P(B)}
}
\]

Thay công thức xác suất toàn phần vào mẫu số:

\[
P(A_j\mid B)=
\frac{P(B\mid A_j)P(A_j)}
{\sum_iP(B\mid A_i)P(A_i)}
\]

Trong ví dụ kiểm tra chẩn đoán, xác suất dương tính tổng thể là \(P(+)=0.0594\). Nếu muốn tính xác suất một người thực sự có tình trạng khi kết quả dương tính, ta dùng Bayes:

\[
\begin{aligned}
P(D\mid +)
&=\frac{P(+\mid D)P(D)}{P(+)}\\
&=\frac{0.99\cdot0.01}{0.0594}\\
&\approx0.1667
\end{aligned}
\]

Kết quả khoảng 16.67%. Đây là câu hỏi khác với câu hỏi “bao nhiêu phần trăm người được kiểm tra có kết quả dương tính?” vốn có đáp án 5.94%.

## 10. Phân hoạch theo nhiều giai đoạn

Trong một thí nghiệm có nhiều bước, ta có thể xây dựng phân hoạch theo kết quả của bước đầu tiên, bước thứ hai hoặc một đặc điểm nền.

Ví dụ, một đơn hàng có thể được phân loại theo:

- Khu vực giao hàng.
- Đơn vị vận chuyển.
- Khung thời gian gửi.

Nếu chọn đúng một thuộc tính phân hoạch đầy đủ, ta có thể tính xác suất giao trễ bằng cách cộng xác suất giao trễ trong từng nhóm nhân với tỷ lệ đơn hàng thuộc nhóm đó.

Nếu phân hoạch theo khu vực \(A_1,\ldots,A_k\), với \(T\) là biến cố giao trễ:

\[
P(T)=\sum_{i=1}^{k}P(T\mid A_i)P(A_i)
\]

Nếu muốn phân tích đồng thời khu vực và đơn vị vận chuyển, ta có thể dùng các biến cố giao nhau \(A_i\cap C_j\) làm các phần của một phân hoạch mới, miễn là các tổ hợp đó đôi một xung khắc và bao phủ toàn bộ trường hợp có thể.

Không nên cộng trực tiếp các nhóm có thể giao nhau. Nếu một đơn hàng vừa thuộc nhóm “khu vực phía Bắc” vừa thuộc nhóm “giao bằng đối tác X”, hai nhóm này không phải các phần xung khắc của cùng một phân hoạch.

## 11. Phân hoạch đếm được vô hạn

Phân hoạch không nhất thiết phải có hữu hạn phần. Nếu \(A_1,A_2,\ldots\) đôi một xung khắc và:

\[
\bigcup_{i=1}^{\infty}A_i=\Omega
\]

thì với mọi biến cố \(B\):

\[
P(B)=\sum_{i=1}^{\infty}P(B\cap A_i)
\]

Và nếu \(P(A_i)>0\):

\[
P(B)=\sum_{i=1}^{\infty}P(B\mid A_i)P(A_i)
\]

Ví dụ, thời điểm một sự kiện xảy ra có thể được chia theo các khoảng:

\[
[0,1),[1,2),[2,3),\ldots
\]

Nếu các khoảng được xác định sao cho bao phủ miền thời gian đang xét và không giao nhau, chúng tạo thành một phân hoạch đếm được.

Trong thực hành cơ bản, phân hoạch hữu hạn thường dễ dùng hơn; với phân hoạch vô hạn, cần bảo đảm tổng chuỗi xác suất được xác định và tính cộng đếm được được áp dụng đúng.

## 12. Các giả thiết cần kiểm tra

Trước khi áp dụng công thức xác suất toàn phần, hãy kiểm tra:

1. **Bao phủ:** các biến cố \(A_i\) phải bao phủ mọi kết quả có thể.
2. **Xung khắc:** không có kết quả nào đồng thời thuộc hai phần khác nhau.
3. **Điều kiện có xác suất dương:** chỉ dùng \(P(B\mid A_i)\) theo định nghĩa khi \(P(A_i)>0\).
4. **Đúng biến cố điều kiện:** \(P(B\mid A_i)\) phải là xác suất của biến cố cần tính trong trường hợp \(A_i\), không phải \(P(A_i\mid B)\).
5. **Đúng trọng số:** mỗi xác suất có điều kiện phải được nhân với \(P(A_i)\).
6. **Đúng đơn vị và tổng:** các \(P(A_i)\) phải có tổng bằng 1; các xác suất có điều kiện nằm trong đoạn \([0,1]\).

Nếu các biến cố \(A_i\) không xung khắc, tổng:

\[
\sum_iP(B\cap A_i)
\]

có thể đếm một phần kết quả nhiều lần. Khi đó công thức toàn phần không áp dụng trực tiếp với các nhóm đó; cần xây dựng phân hoạch hoặc dùng bao hàm–loại trừ thích hợp.

## 13. Những lỗi thường gặp

- **Quên kiểm tra phân hoạch:** các trường hợp phải vừa bao phủ toàn bộ không gian mẫu vừa đôi một xung khắc.
- **Cộng các xác suất có điều kiện mà không nhân trọng số:** nói chung \(P(B)\ne\sum_iP(B\mid A_i)\).
- **Dùng trung bình cộng không trọng số:** chỉ hợp lệ trong trường hợp các phần có xác suất bằng nhau.
- **Đảo điều kiện:** \(P(B\mid A_i)\) không giống \(P(A_i\mid B)\).
- **Nhầm công thức toàn phần với Bayes:** công thức toàn phần tính \(P(B)\); Bayes tính xác suất của một trường hợp sau khi quan sát \(B\).
- **Dùng xác suất có điều kiện khi điều kiện có xác suất 0:** cần bỏ qua phần đó trong tổng hoặc dùng mô hình điều kiện phù hợp hơn.
- **Cộng nhóm giao nhau:** có thể làm một kết quả được tính nhiều lần.
- **Bỏ sót trường hợp còn lại:** ví dụ chỉ xét “có tình trạng” mà quên “không có tình trạng”.
- **Nhầm tỷ lệ phần trăm với số thập phân:** 5% phải được thay bằng \(0.05\), không phải \(5\), trong phép nhân xác suất.
- **Đọc sai sơ đồ cây:** xác suất trên một đường đi được nhân; các đường đi rời nhau dẫn đến biến cố cần xét được cộng.

## 14. Quy trình giải bài toán

Một cách làm có hệ thống:

1. Xác định biến cố \(B\) cần tính.
2. Chọn một cách chia trường hợp \(A_1,\ldots,A_n\) sao cho chúng loại trừ lẫn nhau và bao phủ mọi khả năng.
3. Kiểm tra \(P(A_i)\) và tính tổng để xác nhận bằng 1.
4. Tính hoặc đọc \(P(B\mid A_i)\) trong từng trường hợp.
5. Nhân từng xác suất có điều kiện với xác suất của trường hợp tương ứng.
6. Cộng các tích để thu được \(P(B)\).
7. Kiểm tra kết quả nằm trong \([0,1]\), có đúng đơn vị và hợp lý với dữ kiện.
8. Nếu câu hỏi yêu cầu xác suất trường hợp \(A_j\) sau khi đã quan sát \(B\), tiếp tục dùng công thức Bayes.

Sơ đồ cây thường giúp kiểm tra bước 2 đến bước 6, nhất là khi thí nghiệm có nhiều giai đoạn.

## 15. Tự kiểm tra

**Bài 1.** Ba biến cố \(A_1,A_2,A_3\) có đôi một xung khắc và hợp bằng \(\Omega\). Chúng có tính chất gì?

Chúng tạo thành một phân hoạch của không gian mẫu. Do đó:

\[
P(A_1)+P(A_2)+P(A_3)=1
\]

**Bài 2.** Một sự kiện có thể xảy ra trong hai trường hợp \(A_1,A_2\), với:

\[
P(A_1)=0.7,\quad P(A_2)=0.3
\]

\[
P(B\mid A_1)=0.2,\quad P(B\mid A_2)=0.5
\]

Tính \(P(B)\).

\[
\begin{aligned}
P(B)&=0.2\cdot0.7+0.5\cdot0.3\\
&=0.14+0.15\\
&=\boxed{0.29}
\end{aligned}
\]

**Bài 3.** Vì sao không thể lấy trung bình cộng \(0.2\) và \(0.5\) trong bài 2?

Vì hai trường hợp có xác suất xảy ra khác nhau. Cần dùng trung bình có trọng số theo \(P(A_1)=0.7\) và \(P(A_2)=0.3\).

**Bài 4.** Một sản phẩm được tạo bởi hai dây chuyền với tỷ lệ lần lượt 80% và 20%. Tỷ lệ lỗi tương ứng là 1% và 4%. Xác suất sản phẩm bất kỳ bị lỗi là bao nhiêu?

\[
P(L)=0.01\cdot0.8+0.04\cdot0.2
=0.008+0.008=\boxed{0.016}
\]

Tỷ lệ lỗi chung là 1.6%.

**Bài 5.** Công thức nào dùng để tính xác suất một trường hợp \(A_j\) khi đã quan sát \(B\)?

Đó là công thức Bayes:

\[
P(A_j\mid B)=
\frac{P(B\mid A_j)P(A_j)}{P(B)}
\]

Mẫu số \(P(B)\) có thể được tính bằng công thức xác suất toàn phần.

**Bài 6.** Nếu hai biến cố \(A_1,A_2\) giao nhau, có thể dùng trực tiếp:

\[
P(B)=P(B\mid A_1)P(A_1)+P(B\mid A_2)P(A_2)
\]

không?

Không, vì các phần không xung khắc nên một số kết quả thuộc cả hai phần có thể bị tính hai lần. Cần xây dựng phân hoạch hoặc xử lý phần giao bằng công cụ phù hợp.

Công thức xác suất toàn phần là cách tổng hợp xác suất của một biến cố qua các trường hợp loại trừ lẫn nhau và bao phủ mọi khả năng. Mỗi xác suất có điều kiện phải được nhân với xác suất của trường hợp tương ứng, rồi cộng các đóng góp. Khi phân hoạch được chọn đúng, công thức giúp phân tích các thí nghiệm nhiều giai đoạn, chất lượng sản xuất và kết quả kiểm tra; kết hợp với Bayes, nó còn cho phép suy ngược từ kết quả quan sát về trường hợp đã tạo ra kết quả đó.
