# Biến ngẫu nhiên rời rạc và hàm chi phí ngẫu nhiên

Khi phân tích một thuật toán ngẫu nhiên, cùng một đầu vào có thể dẫn đến những đường thực thi khác nhau. Thuật toán có thể chọn pivot, thứ tự thử, vị trí lấy mẫu hoặc một nhánh xử lý bằng các bit ngẫu nhiên. Vì vậy, số phép toán mà thuật toán thực hiện không còn là một con số cố định; nó trở thành **biến ngẫu nhiên**.

Để phân tích, ta mô hình hóa các kết quả ngẫu nhiên bằng một không gian mẫu, mô tả xác suất của từng giá trị chi phí, rồi tính kỳ vọng hoặc xác suất vượt một ngưỡng. Hàm chi phí ngẫu nhiên liên kết đầu vào và các lựa chọn ngẫu nhiên của thuật toán với lượng tài nguyên mà một lần chạy sử dụng.

Bài học này xây dựng các khái niệm cần thiết: biến ngẫu nhiên rời rạc, hàm khối xác suất, hàm phân phối, kỳ vọng, phương sai, biến chỉ báo và hàm chi phí ngẫu nhiên. Các ví dụ về tìm kiếm tuyến tính, số lần thử cho đến khi thành công và Quicksort ngẫu nhiên cho thấy cách dùng mô hình xác suất để tính chi phí thuật toán.

## 1. Không gian mẫu và biến ngẫu nhiên

Một thí nghiệm ngẫu nhiên có thể tạo ra nhiều kết quả. Tập hợp tất cả kết quả có thể xảy ra được gọi là **không gian mẫu**, ký hiệu \(\Omega\). Mỗi kết quả \(\omega\in\Omega\) có một xác suất theo mô hình đã chọn.

Một **biến ngẫu nhiên** là hàm ánh xạ mỗi kết quả của không gian mẫu sang một giá trị số:

\[
X:\Omega\rightarrow\mathbb{R}.
\]

Tên gọi “biến” không có nghĩa giá trị được chọn tùy ý sau khi chạy. Nó là một hàm xác định trên kết quả ngẫu nhiên; trước khi biết kết quả, ta chưa biết giá trị cụ thể của \(X\).

Ví dụ tung một đồng xu hai lần. Không gian mẫu:

\[
\Omega=\{HH,HT,TH,TT\},
\]

trong đó \(H\) là mặt ngửa, \(T\) là mặt sấp. Gọi \(X\) là số lần xuất hiện mặt ngửa. Khi đó:

| Kết quả \(\omega\) | \(X(\omega)\) |
|---|---:|
| HH | 2 |
| HT | 1 |
| TH | 1 |
| TT | 0 |

Nếu đồng xu cân bằng và hai lần tung độc lập, xác suất của bốn kết quả đều bằng \(1/4\). Biến \(X\) có thể nhận các giá trị 0, 1 và 2, với xác suất lần lượt là \(1/4\), \(1/2\) và \(1/4\).

Trong phân tích thuật toán, biến ngẫu nhiên thường biểu diễn số phép so sánh, số lần thử, số lần truy cập, số phép ghi hoặc một đại lượng chi phí khác.

## 2. Biến ngẫu nhiên rời rạc

Biến ngẫu nhiên \(X\) được gọi là **rời rạc** nếu tập giá trị có thể nhận là hữu hạn hoặc đếm được. Ví dụ:

- Số phép so sánh của một lần chạy.
- Số lần một vòng lặp được thực hiện.
- Số phần tử bị di chuyển.
- Số lần thử trước khi thuật toán thành công.
- Số va chạm trong một bảng băm.

Trong mô hình đếm phép toán, chi phí thường là số nguyên không âm:

\[
X\in\{0,1,2,\ldots\}.
\]

Một biến ngẫu nhiên có thể nhận vô hạn giá trị nhưng vẫn rời rạc. Chẳng hạn số lần thử cho đến khi thành công có thể là 1, 2, 3, ... mà không có một giới hạn trên cố định.

Khi mô hình hóa chi phí, cần chọn đúng đại lượng. Nếu ta đếm số phép so sánh, biến chi phí là số nguyên. Nếu đo thời gian chạy thực tế bằng đồng hồ, kết quả có thể được xem như đại lượng liên tục do độ phân giải đo và nhiễu hệ thống. Phân tích thuật toán lý thuyết thường dùng số phép toán cơ bản để có mô hình rời rạc rõ ràng.

## 3. Hàm khối xác suất (PMF)

Với biến ngẫu nhiên rời rạc \(X\), **hàm khối xác suất** (probability mass function — PMF) được định nghĩa:

\[
p_X(x)=\Pr[X=x].
\]

PMF cho biết xác suất biến \(X\) nhận đúng giá trị \(x\). Nó thỏa hai điều kiện:

\[
p_X(x)\ge0
\]

và

\[
\sum_{x\in\mathcal{S}_X}p_X(x)=1,
\]

trong đó \(\mathcal{S}_X\) là tập giá trị có thể xảy ra của \(X\).

Ví dụ với số lần xuất hiện mặt ngửa khi tung đồng xu hai lần:

| \(x\) | \(p_X(x)=\Pr[X=x]\) |
|---:|---:|
| 0 | \(1/4\) |
| 1 | \(1/2\) |
| 2 | \(1/4\) |

Tổng xác suất:

\[
\frac14+\frac12+\frac14=1.
\]

Trong phân tích thuật toán, PMF có thể mô tả số phép so sánh có thể xảy ra và xác suất của từng số phép so sánh. Từ đó, ta tính được kỳ vọng, phương sai hoặc xác suất chi phí vượt một mức nhất định.

## 4. Hàm phân phối tích lũy (CDF)

**Hàm phân phối tích lũy** (cumulative distribution function — CDF) của \(X\) là:

\[
F_X(t)=\Pr[X\le t].
\]

Với biến rời rạc:

\[
F_X(t)=\sum_{x\le t}p_X(x).
\]

PMF trả lời “xác suất nhận đúng giá trị này là bao nhiêu?”, còn CDF trả lời “xác suất không vượt quá ngưỡng này là bao nhiêu?”.

Với ví dụ hai lần tung đồng xu:

\[
F_X(0)=\frac14,\qquad
F_X(1)=\frac34,\qquad
F_X(2)=1.
\]

Nếu muốn biết xác suất số phép so sánh không vượt quá 10, ta dùng CDF của biến chi phí \(C\):

\[
\Pr[C\le10]=F_C(10).
\]

Tương tự, xác suất chi phí vượt ngưỡng \(t\) là:

\[
\Pr[C>t]=1-F_C(t).
\]

Đây là xác suất đuôi của phân phối. Nó hữu ích khi cần biết một lần chạy có nguy cơ tốn quá nhiều tài nguyên hay không.

## 5. Kỳ vọng của biến ngẫu nhiên rời rạc

**Kỳ vọng** (expected value) là giá trị trung bình có trọng số theo xác suất. Với biến ngẫu nhiên rời rạc:

\[
\boxed{
\mathbb{E}[X]
=
\sum_{x\in\mathcal{S}_X}x\,p_X(x).
}
\]

Nếu tập giá trị vô hạn, tổng phải hội tụ để kỳ vọng hữu hạn.

Với số lần xuất hiện mặt ngửa trong hai lần tung đồng xu:

\[
\begin{aligned}
\mathbb{E}[X]
&=0\cdot\frac14
+1\cdot\frac12
+2\cdot\frac14\\
&=1.
\end{aligned}
\]

Kỳ vọng không nhất thiết là giá trị mà biến thường nhận trong một lần thực hiện. Nó là trung bình dài hạn theo mô hình xác suất. Trong ví dụ trên, \(X\) chỉ nhận 0, 1 hoặc 2; không có lần tung nào tạo ra đúng 1,5 mặt ngửa, dù kỳ vọng bằng 1.

Đối với thuật toán, kỳ vọng chi phí cho biết số phép toán trung bình theo nguồn ngẫu nhiên đã mô hình hóa. Nó không tự động là cận cho mọi lần chạy riêng lẻ.

## 6. Phương sai và độ phân tán

Hai thuật toán có cùng chi phí kỳ vọng nhưng mức dao động khác nhau. **Phương sai** đo độ phân tán quanh kỳ vọng:

\[
\operatorname{Var}(X)
=
\mathbb{E}\left[(X-\mathbb{E}[X])^2\right].
\]

Một dạng tương đương:

\[
\boxed{
\operatorname{Var}(X)
=
\mathbb{E}[X^2]-(\mathbb{E}[X])^2.
}
\]

Độ lệch chuẩn là:

\[
\sigma_X=\sqrt{\operatorname{Var}(X)}.
\]

Phương sai nhỏ thường cho thấy các giá trị tập trung gần kỳ vọng hơn; phương sai lớn cho thấy chi phí có thể biến động mạnh. Tuy nhiên, phương sai không mô tả toàn bộ phân phối và không thay thế việc kiểm tra xác suất đuôi.

Ví dụ hai lần tung đồng xu có \(X\) là số mặt ngửa:

\[
\mathbb{E}[X^2]
=0^2\cdot\frac14+1^2\cdot\frac12+2^2\cdot\frac14
=\frac32.
\]

Vì \(\mathbb{E}[X]=1\):

\[
\operatorname{Var}(X)=\frac32-1^2=\frac12.
\]

Trong phân tích thuật toán, phương sai có thể giúp so sánh mức ổn định của số phép toán qua các lần chạy, nhưng cần ghi rõ mô hình đầu vào và nguồn ngẫu nhiên.

## 7. Hàm chi phí ngẫu nhiên của thuật toán

Xét thuật toán \(A\), đầu vào \(x\) và các lựa chọn ngẫu nhiên bên trong thuật toán. Gọi \(R\) là kết quả của nguồn ngẫu nhiên, chẳng hạn chuỗi bit ngẫu nhiên hoặc các lựa chọn pivot.

Ta định nghĩa hàm chi phí:

\[
\boxed{C_A(x,R)}
\]

là lượng tài nguyên mà thuật toán sử dụng khi chạy trên đầu vào \(x\) với kết quả ngẫu nhiên \(R\).

Nếu cố định đầu vào \(x\) nhưng thay đổi \(R\), các đường thực thi có thể khác nhau. Khi đó:

\[
C_A(x,R)
\]

là một biến ngẫu nhiên theo \(R\).

Ví dụ, Quicksort ngẫu nhiên chọn pivot bằng cách lấy ngẫu nhiên một phần tử trong đoạn đang xử lý. Với cùng một mảng đầu vào, các pivot khác nhau có thể tạo số phép so sánh khác nhau. Vì vậy số phép so sánh là biến ngẫu nhiên.

Có thể định nghĩa nhiều hàm chi phí khác nhau cho cùng thuật toán:

- \(C_{\mathrm{cmp}}(x,R)\): số phép so sánh.
- \(C_{\mathrm{swap}}(x,R)\): số lần hoán đổi.
- \(C_{\mathrm{mem}}(x,R)\): lượng bộ nhớ phụ.
- \(C_{\mathrm{time}}(x,R)\): số bước thời gian theo mô hình máy.

Không nên trộn nhiều đại lượng vào một biến nếu chưa định nghĩa cách quy đổi. Một thuật toán có thể dùng ít phép so sánh nhưng nhiều lần truy cập bộ nhớ; kết luận hiệu năng cần dựa trên mô hình chi phí phù hợp với mục tiêu.

## 8. Kỳ vọng chi phí khi cố định đầu vào

Nếu đầu vào \(x\) được cố định và chỉ lựa chọn ngẫu nhiên của thuật toán thay đổi, chi phí kỳ vọng là:

\[
T_A(x)=\mathbb{E}_R[C_A(x,R)].
\]

Đây là **chi phí kỳ vọng theo ngẫu nhiên nội bộ**. Ta lấy trung bình trên các lần chạy có thể xảy ra của thuật toán trên cùng một đầu vào.

Nếu muốn bảo đảm cho mọi đầu vào có kích thước \(n\), có thể xét chi phí kỳ vọng xấu nhất:

\[
T_A^{\mathrm{worst}}(n)
=
\max_{|x|=n}
\mathbb{E}_R[C_A(x,R)].
\]

Thứ tự lấy toán tử rất quan trọng: trước hết tính kỳ vọng theo lựa chọn ngẫu nhiên cho từng đầu vào, sau đó lấy đầu vào có kỳ vọng lớn nhất.

Một phát biểu như “thuật toán có thời gian kỳ vọng \(O(n\log n)\)” thường cần nêu rõ nó áp dụng cho mọi đầu vào cố định hay chỉ theo một phân phối đầu vào.

## 9. Ngẫu nhiên nội bộ khác với đầu vào ngẫu nhiên

Có hai nguồn ngẫu nhiên thường xuất hiện trong phân tích:

**Ngẫu nhiên nội bộ của thuật toán:** đầu vào được cố định, thuật toán tự chọn ngẫu nhiên pivot, thứ tự thử, mẫu hoặc nhánh xử lý. Kỳ vọng được lấy theo \(R\).

**Phân phối đầu vào:** thuật toán có thể xác định, nhưng đầu vào \(X\) được lấy theo một phân phối \(D_n\). Chi phí là biến ngẫu nhiên theo đầu vào.

Ví dụ tìm kiếm tuyến tính trong một mảng có thứ tự cố định là thuật toán xác định. Nếu vị trí mục tiêu được chọn đều trong \(n\) vị trí, số phép so sánh là biến ngẫu nhiên theo phân phối đầu vào. Không có bit ngẫu nhiên nào được thuật toán sử dụng.

Ngược lại, nếu thuật toán chọn ngẫu nhiên thứ tự kiểm tra các phần tử trong khi đầu vào cố định, chi phí là ngẫu nhiên nội bộ.

Khi cả đầu vào lẫn thuật toán đều ngẫu nhiên, có thể viết:

\[
C_A(X,R).
\]

Theo quy tắc kỳ vọng có điều kiện:

\[
\mathbb{E}[C_A(X,R)]
=
\mathbb{E}_X\left[
\mathbb{E}_R[C_A(X,R)\mid X]
\right].
\]

Nếu nguồn bit ngẫu nhiên \(R\) độc lập với cách sinh đầu vào, biểu thức bên trong chính là kỳ vọng theo thuật toán trên đầu vào đã cố định. Cần nêu rõ phân phối đầu vào khi báo cáo kết quả trung bình.

## 10. Ví dụ: tìm kiếm tuyến tính với vị trí mục tiêu phân bố đều

Một mảng có \(n\) phần tử và mục tiêu chắc chắn xuất hiện đúng một lần. Thuật toán tìm kiếm tuyến tính kiểm tra từ trái sang phải và dừng khi tìm thấy mục tiêu.

Gọi \(X\) là số phép so sánh. Nếu vị trí mục tiêu được chọn đồng đều trong các vị trí \(1,2,\ldots,n\), thì:

\[
\Pr[X=k]=\frac1n,\qquad k=1,2,\ldots,n.
\]

Kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[X]
&=\sum_{k=1}^{n}k\cdot\frac1n\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\frac{n+1}{2}.
\end{aligned}
\]

Do đó:

\[
\mathbb{E}[X]=\Theta(n).
\]

Phương sai của phân phối đều rời rạc trên \(1,\ldots,n\) là:

\[
\operatorname{Var}(X)=\frac{n^2-1}{12}.
\]

Trường hợp xấu nhất vẫn là \(n\) phép so sánh, khi mục tiêu ở cuối mảng. Nếu mục tiêu không xuất hiện, thuật toán cũng kiểm tra đủ \(n\) phần tử. Ví dụ này minh họa rằng kỳ vọng phụ thuộc vào giả định mục tiêu phân bố đều; nếu mục tiêu thường nằm gần đầu, kỳ vọng sẽ khác.

## 11. Ví dụ: số lần thử cho đến khi thành công

Giả sử một thuật toán thử một phương án trong mỗi vòng. Mỗi lần thử thành công với xác suất \(p\), các lần thử độc lập và xác suất thành công giống nhau. Thuật toán dừng ở lần đầu tiên thành công.

Gọi \(K\) là số lần thử. Để \(K=k\), \(k-1\) lần đầu phải thất bại và lần thứ \(k\) phải thành công:

\[
\boxed{
\Pr[K=k]=(1-p)^{k-1}p,\quad k=1,2,\ldots
}
\]

Đây là phân phối hình học (geometric distribution). Kỳ vọng:

\[
\mathbb{E}[K]=\frac1p.
\]

Phương sai:

\[
\operatorname{Var}(K)=\frac{1-p}{p^2}.
\]

Nếu mỗi lần thử tốn \(c\) đơn vị chi phí và chi phí khởi tạo là \(b\), thì:

\[
C=b+cK.
\]

Do đó:

\[
\mathbb{E}[C]=b+\frac{c}{p},
\qquad
\operatorname{Var}(C)=c^2\frac{1-p}{p^2}.
\]

Ví dụ này mô tả ngẫu nhiên nội bộ: đầu vào có thể cố định, nhưng các lần thử sử dụng kết quả ngẫu nhiên. Giả định độc lập và xác suất thành công không đổi là thiết yếu; nếu xác suất thay đổi theo trạng thái hoặc các lần thử phụ thuộc nhau, phân phối và kỳ vọng phải được tính lại.

## 12. Biến chỉ báo: cách đếm sự kiện ngẫu nhiên

Một **biến chỉ báo** (indicator random variable) biểu diễn việc một sự kiện có xảy ra hay không:

\[
I_A=
\begin{cases}
1,&\text{nếu sự kiện }A\text{ xảy ra},\\
0,&\text{nếu sự kiện }A\text{ không xảy ra}.
\end{cases}
\]

Kỳ vọng của biến chỉ báo bằng xác suất sự kiện:

\[
\boxed{\mathbb{E}[I_A]=\Pr[A].}
\]

Nếu một đại lượng đếm số sự kiện xảy ra trong nhiều sự kiện \(A_1,\ldots,A_m\), ta viết:

\[
X=\sum_{i=1}^{m}I_{A_i}.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\boxed{
\mathbb{E}[X]
=
\sum_{i=1}^{m}\mathbb{E}[I_{A_i}]
=
\sum_{i=1}^{m}\Pr[A_i].
}
\]

Kết quả này không yêu cầu các sự kiện độc lập. Đây là một công cụ rất hữu ích trong phân tích thuật toán, vì ta có thể đếm tổng chi phí bằng cách chia thành các sự kiện đơn giản rồi cộng xác suất.

## 13. Ví dụ: kỳ vọng số phép so sánh của Quicksort ngẫu nhiên

Xét các khóa phân biệt được sắp theo thứ tự:

\[
z_1<z_2<\cdots<z_n.
\]

Quicksort ngẫu nhiên chọn pivot đều trong đoạn hiện tại. Với mỗi cặp \(i<j\), định nghĩa biến chỉ báo:

\[
I_{ij}=
\begin{cases}
1,&\text{nếu }z_i\text{ và }z_j\text{ được so sánh},\\
0,&\text{nếu không}.
\end{cases}
\]

Tổng số phép so sánh là:

\[
C=\sum_{1\le i<j\le n}I_{ij}.
\]

Hai khóa \(z_i,z_j\) được so sánh khi một trong hai trở thành pivot đầu tiên được chọn trong đoạn khóa từ \(z_i\) đến \(z_j\). Nếu một khóa nằm giữa chúng được chọn làm pivot trước, hai khóa sẽ đi vào hai nhánh khác nhau và không còn được so sánh với nhau.

Vì pivot đầu tiên trong đoạn gồm \(j-i+1\) khóa được chọn đều, ta có:

\[
\Pr[I_{ij}=1]=\frac{2}{j-i+1}.
\]

Do đó:

\[
\mathbb{E}[I_{ij}]
=\frac{2}{j-i+1}.
\]

Dùng tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[C]
&=\sum_{1\le i<j\le n}\mathbb{E}[I_{ij}]\\
&=\sum_{1\le i<j\le n}\frac{2}{j-i+1}\\
&=2(n+1)H_n-4n,
\end{aligned}
\]

trong đó:

\[
H_n=\sum_{k=1}^{n}\frac1k
\]

là số điều hòa thứ \(n\). Vì \(H_n=\Theta(\log n)\), suy ra:

\[
\boxed{\mathbb{E}[C]=\Theta(n\log n).}
\]

Điểm quan trọng là không cần giả định các biến chỉ báo \(I_{ij}\) độc lập. Tính tuyến tính của kỳ vọng vẫn áp dụng, dù các sự kiện so sánh có phụ thuộc lẫn nhau.

## 14. Kỳ vọng của tổng chi phí và tính tuyến tính

Với các biến ngẫu nhiên \(X_1,\ldots,X_m\) có kỳ vọng hữu hạn:

\[
\boxed{
\mathbb{E}\left[\sum_{i=1}^{m}X_i\right]
=
\sum_{i=1}^{m}\mathbb{E}[X_i].
}
\]

Tính chất này đúng ngay cả khi các biến phụ thuộc nhau. Nó giúp phân tích chi phí gồm nhiều thành phần.

Ví dụ, nếu tổng chi phí thuật toán là:

\[
C=C_1+C_2+C_3,
\]

trong đó các thành phần lần lượt là số phép so sánh, số lần hoán đổi và số lần truy cập cấu trúc phụ, thì:

\[
\mathbb{E}[C]
=
\mathbb{E}[C_1]
+\mathbb{E}[C_2]
+\mathbb{E}[C_3].
\]

Nếu mỗi thành phần có thể biểu diễn bằng tổng các biến chỉ báo, ta có thể tính kỳ vọng từng sự kiện riêng rồi cộng lại. Không cần tìm toàn bộ phân phối của tổng \(C\) nếu câu hỏi chỉ yêu cầu kỳ vọng.

Tuy nhiên, tính tuyến tính của kỳ vọng không có nghĩa phương sai cũng cộng đơn giản. Với hai biến:

\[
\operatorname{Var}(X+Y)
=
\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
\]

Chỉ khi hai biến không tương quan, số hạng hiệp phương sai mới bằng 0. Độc lập là điều kiện đủ để không tương quan khi phương sai hữu hạn, nhưng không phải điều kiện cần.

## 15. Xác suất đuôi và giới hạn của kỳ vọng

Biết kỳ vọng chi phí không cho biết đầy đủ xác suất một lần chạy vượt ngưỡng. Hai thuật toán có cùng kỳ vọng có thể có phân phối rất khác nhau: một thuật toán có chi phí ổn định, thuật toán kia thường rẻ nhưng đôi khi rất đắt.

Với biến chi phí không âm \(C\), ta có thể quan tâm:

\[
\Pr[C>t].
\]

Đây là xác suất chi phí vượt ngân sách \(t\). PMF và CDF mô tả phân phối; hàm đuôi mô tả rủi ro vượt ngưỡng.

Một công cụ cơ bản là bất đẳng thức Markov. Với \(C\ge0\) và \(t>0\):

\[
\Pr[C\ge t]\le\frac{\mathbb{E}[C]}{t}.
\]

Ví dụ, nếu \(\mathbb{E}[C]\le100\), thì:

\[
\Pr[C\ge1000]\le0.1.
\]

Cận này có thể lỏng, nhưng cho thấy kỳ vọng tạo ra một giới hạn xác suất đuôi. Nếu cần cận mạnh hơn, có thể dùng thêm phương sai, tính độc lập hoặc cấu trúc riêng của thuật toán.

Khi báo cáo kết quả, hãy phân biệt ba phát biểu:

- \(\mathbb{E}[C]=O(f(n))\): cận kỳ vọng.
- \(\Pr[C\le g(n)]\ge1-\delta(n)\): cận với xác suất cao.
- \(C\le h(n)\) với mọi kết quả ngẫu nhiên: cận chắc chắn.

Chúng trả lời các câu hỏi khác nhau và không thể thay thế lẫn nhau.

## 16. Cách xây dựng hàm chi phí ngẫu nhiên trong một bài toán

Khi phân tích thuật toán ngẫu nhiên, có thể làm theo quy trình:

1. **Xác định đầu vào:** đầu vào được cố định hay được lấy theo một phân phối?
2. **Xác định nguồn ngẫu nhiên:** thuật toán có chọn pivot, mẫu, thứ tự hoặc nhánh ngẫu nhiên không?
3. **Chọn đại lượng chi phí:** số phép so sánh, số lần ghi, số bước hoặc bộ nhớ.
4. **Định nghĩa biến chi phí:** viết \(C_A(x,R)\) hoặc \(C_A(X,R)\) để nêu rõ các tham số.
5. **Mô tả tập giá trị:** chi phí có thể nhận những giá trị nào?
6. **Xây dựng PMF hoặc các biến chỉ báo:** chọn cách mô tả thuận tiện cho câu hỏi cần trả lời.
7. **Tính đại lượng cần thiết:** kỳ vọng, phương sai, xác suất vượt ngưỡng hoặc cận xấu nhất.
8. **Nêu giả định:** độc lập, phân phối đều, xác suất thành công cố định hoặc các điều kiện khác.
9. **Kết luận đúng phạm vi:** nói rõ kết quả là theo ngẫu nhiên nội bộ, theo phân phối đầu vào hay theo cả hai.

Không phải lúc nào cũng cần viết đầy đủ PMF. Với nhiều thuật toán, biến chỉ báo và tính tuyến tính của kỳ vọng cho phép tính trực tiếp kỳ vọng mà không cần biết toàn bộ phân phối chi phí.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Biến ngẫu nhiên là một giá trị được chọn tùy ý. | Nó là hàm xác định trên kết quả của không gian mẫu; giá trị chưa biết trước khi quan sát kết quả. |
| Biến rời rạc phải có tập giá trị hữu hạn. | Tập giá trị có thể vô hạn nhưng đếm được, như số lần thử cho đến khi thành công. |
| PMF và CDF là cùng một thứ. | PMF cho xác suất nhận đúng giá trị; CDF cho xác suất không vượt ngưỡng. |
| Kỳ vọng là chi phí của một lần chạy cụ thể. | Kỳ vọng là trung bình có trọng số theo xác suất, không nhất thiết là giá trị có thể xuất hiện. |
| Thuật toán xác định không thể có chi phí ngẫu nhiên. | Nếu đầu vào được lấy theo phân phối, chi phí vẫn là biến ngẫu nhiên theo đầu vào. |
| Mọi chi phí ngẫu nhiên đều do thuật toán tung đồng xu. | Ngẫu nhiên có thể đến từ đầu vào, thuật toán hoặc cả hai. |
| Muốn cộng kỳ vọng phải có các biến độc lập. | Tính tuyến tính của kỳ vọng không cần giả định độc lập. |
| Phương sai của tổng luôn bằng tổng phương sai. | Cần tính thêm hiệp phương sai; chỉ được bỏ số hạng này khi các biến không tương quan. |
| Kỳ vọng nhỏ bảo đảm mọi lần chạy đều rẻ. | Một số lần chạy hiếm vẫn có thể rất đắt; cần phân tích xác suất đuôi hoặc cận chắc chắn. |
| Phân tích theo phân phối đầu vào là bảo đảm cho mọi đầu vào. | Kết quả trung bình chỉ áp dụng theo phân phối đã nêu, trừ khi có chứng minh mạnh hơn. |

Biến ngẫu nhiên rời rạc giúp mô tả một đại lượng chi phí có nhiều giá trị có thể xảy ra và xác suất tương ứng. Hàm chi phí \(C_A(x,R)\) biến đường thực thi của thuật toán thành một biến ngẫu nhiên, từ đó ta có thể tính kỳ vọng, phương sai và xác suất vượt ngưỡng. Khi phân tích, cần chỉ rõ nguồn ngẫu nhiên là đầu vào hay lựa chọn nội bộ, xác định mô hình chi phí và nêu các giả định xác suất. Biến chỉ báo cùng tính tuyến tính của kỳ vọng là công cụ đặc biệt hữu ích để tính chi phí của những thuật toán có nhiều quyết định ngẫu nhiên.
