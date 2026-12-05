# Biến ngẫu nhiên rời rạc và hàm chi phí ngẫu nhiên

*Chương: Xác suất trong phân tích*

Khi một thuật toán có lựa chọn ngẫu nhiên hoặc đầu vào được lấy từ một phân phối xác suất, số phép toán mà thuật toán thực hiện có thể thay đổi giữa các lần chạy. Thay vì gán cho thuật toán một con số chi phí duy nhất, ta mô hình hóa chi phí bằng **biến ngẫu nhiên**.

Với kích thước đầu vào \(n\), gọi \(C_n\) là biến ngẫu nhiên biểu diễn chi phí của thuật toán. Mỗi kết quả ngẫu nhiên \(\omega\) tạo ra một giá trị \(C_n(\omega)\), chẳng hạn số phép so sánh, số lần truy cập bộ nhớ hoặc thời gian thực thi theo một mô hình đã chọn. Phân phối của \(C_n\) cho biết các mức chi phí có thể xuất hiện và xác suất tương ứng.

Kỳ vọng:

\[
\mathbb E[C_n]=\sum_c c\,\Pr(C_n=c)
\]

là chi phí trung bình theo mô hình xác suất. Nhưng chỉ biết kỳ vọng chưa mô tả đầy đủ độ biến động hay xác suất xuất hiện một lần chạy rất đắt. Vì vậy, phân tích xác suất thường xem thêm phương sai, độ lệch chuẩn và xác suất đuôi.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Biến ngẫu nhiên rời rạc là công cụ cơ bản để biểu diễn chi phí thay đổi theo đầu vào hoặc theo lựa chọn ngẫu nhiên bên trong thuật toán.

## 1. Từ một lần chạy đến không gian mẫu

Một phép thử ngẫu nhiên có thể tạo ra nhiều kết quả. Tập tất cả kết quả có thể xảy ra được gọi là **không gian mẫu**, ký hiệu \(\Omega\).

Ví dụ:

- Tung một đồng xu: \(\Omega=\{H,T\}\).
- Chọn đều một số nguyên từ 1 đến 6: \(\Omega=\{1,2,3,4,5,6\}\).
- Chọn ngẫu nhiên một pivot trong mảng có \(n\) phần tử: kết quả có thể là một trong \(n\) vị trí.
- Chạy thuật toán ngẫu nhiên: kết quả có thể bao gồm toàn bộ chuỗi bit ngẫu nhiên mà thuật toán sử dụng.

Một sự kiện \(A\) là tập con của \(\Omega\). Xác suất \(\Pr(A)\) đo khả năng kết quả rơi vào tập con đó, với:

\[
0\le \Pr(A)\le1.
\]

Nếu các kết quả có thể liệt kê hữu hạn và đồng xác suất, xác suất của một sự kiện bằng số kết quả thuận lợi chia cho tổng số kết quả. Trong trường hợp tổng quát, mỗi kết quả có thể có xác suất khác nhau.

## 2. Biến ngẫu nhiên rời rạc

**Biến ngẫu nhiên rời rạc** là một hàm gán một giá trị số cho mỗi kết quả trong không gian mẫu:

\[
X:\Omega\to\mathbb R.
\]

Biến \(X\) là rời rạc nếu tập giá trị mà nó có thể nhận là hữu hạn hoặc đếm được.

Ví dụ khi tung hai đồng xu, đặt \(X\) là số mặt ngửa:

| Kết quả | Giá trị \(X\) |
|---|---:|
| HH | 2 |
| HT | 1 |
| TH | 1 |
| TT | 0 |

Nếu đồng xu công bằng và hai lần tung độc lập:

\[
\Pr(X=0)=\frac14,\quad
\Pr(X=1)=\frac12,\quad
\Pr(X=2)=\frac14.
\]

Trong phân tích thuật toán, biến ngẫu nhiên thường biểu diễn số phép so sánh, số lần hoán đổi, số lần truy cập một vùng nhớ, số va chạm trong bảng băm hoặc tổng thời gian theo mô hình chi phí.

## 3. Hàm khối xác suất (PMF)

Với biến ngẫu nhiên rời rạc \(X\), **hàm khối xác suất** (probability mass function — PMF) được định nghĩa:

\[
p_X(x)=\Pr(X=x).
\]

PMF phải thỏa hai điều kiện:

\[
p_X(x)\ge0
\]

và:

\[
\sum_{x\in\mathcal X}p_X(x)=1,
\]

trong đó \(\mathcal X\) là tập giá trị có thể nhận của \(X\).

Ví dụ với số mặt ngửa khi tung hai đồng xu công bằng:

| \(x\) | \(p_X(x)\) |
|---:|---:|
| 0 | \(1/4\) |
| 1 | \(1/2\) |
| 2 | \(1/4\) |

Tổng xác suất:

\[
\frac14+\frac12+\frac14=1.
\]

PMF cho biết xác suất của từng mức chi phí. Nếu \(C_n\) là số phép so sánh, PMF có thể cho biết xác suất thuật toán thực hiện đúng \(c\) phép so sánh.

## 4. Hàm phân phối tích lũy (CDF)

**Hàm phân phối tích lũy** (cumulative distribution function — CDF) của \(X\) là:

\[
F_X(x)=\Pr(X\le x).
\]

Với biến rời rạc:

\[
F_X(x)=\sum_{t\le x}p_X(t).
\]

CDF không giảm theo \(x\), nằm trong đoạn \([0,1]\), và tiến đến 1 khi \(x\) vượt mọi giá trị có thể nhận.

Ví dụ số mặt ngửa khi tung hai đồng xu:

| \(x\) | \(F_X(x)=\Pr(X\le x)\) |
|---:|---:|
| \(x<0\) | 0 |
| \(0\le x<1\) | \(1/4\) |
| \(1\le x<2\) | \(3/4\) |
| \(x\ge2\) | 1 |

Trong phân tích chi phí, CDF trả lời câu hỏi như: xác suất số phép so sánh không vượt quá \(c\) là bao nhiêu? Từ đó ta có thể mô tả một ngưỡng chi phí thay vì chỉ một giá trị trung bình.

## 5. Biến ngẫu nhiên chi phí của thuật toán

Giả sử thuật toán nhận đầu vào kích thước \(n\). Kết quả chạy phụ thuộc vào một yếu tố ngẫu nhiên \(\omega\), chẳng hạn:

- Đầu vào được lấy từ một phân phối.
- Thuật toán chọn pivot ngẫu nhiên.
- Thuật toán dùng hàm băm ngẫu nhiên.
- Thuật toán lấy mẫu hoặc tung đồng xu để quyết định nhánh xử lý.

Ta định nghĩa:

\[
C_n(\omega)=\text{chi phí của lần chạy ứng với }\omega.
\]

Để định nghĩa biến ngẫu nhiên chi phí chính xác, cần nêu:

1. **Đại lượng được đếm:** phép so sánh, phép ghi, số bước, byte truy cập hay thời gian.
2. **Nguồn ngẫu nhiên:** đầu vào, bit ngẫu nhiên của thuật toán hay cả hai.
3. **Mô hình xác suất:** các kết quả có xác suất như thế nào, có độc lập hay không.
4. **Kích thước đầu vào:** \(n\) hoặc các tham số khác ảnh hưởng chi phí.

Một thuật toán có thể có nhiều biến ngẫu nhiên chi phí khác nhau. Ví dụ, số phép so sánh và số lần cấp phát bộ nhớ là hai đại lượng khác nhau; không nên gộp chúng nếu chưa định nghĩa cách quy đổi.

## 6. Kỳ vọng của biến ngẫu nhiên rời rạc

Kỳ vọng (expected value) là trung bình có trọng số xác suất:

\[
\boxed{
\mathbb E[X]=\sum_{x\in\mathcal X}x\Pr(X=x).
}
\]

Nếu \(X\) chỉ nhận các giá trị \(x_1,\ldots,x_r\), công thức trở thành:

\[
\mathbb E[X]=\sum_{i=1}^{r}x_i p_X(x_i).
\]

Ví dụ, với số mặt ngửa \(X\) khi tung hai đồng xu:

\[
\begin{aligned}
\mathbb E[X]
&=0\cdot\frac14+1\cdot\frac12+2\cdot\frac14\\
&=1.
\end{aligned}
\]

Kỳ vọng không nhất thiết là một giá trị mà biến ngẫu nhiên có thể nhận. Nó là trung bình dài hạn theo phân phối xác suất.

## 7. Hàm chi phí kỳ vọng theo kích thước đầu vào

Với biến chi phí \(C_n\), ta định nghĩa hàm chi phí kỳ vọng:

\[
\boxed{T_{\mathrm{exp}}(n)=\mathbb E[C_n].}
\]

Đây là một hàm theo kích thước đầu vào \(n\). Ta có thể phân tích tốc độ tăng của nó bằng ký pháp tiệm cận:

- \(T_{\mathrm{exp}}(n)=O(n)\): chi phí kỳ vọng tăng không nhanh hơn tuyến tính.
- \(T_{\mathrm{exp}}(n)=O(n\log n)\): chi phí kỳ vọng có cận trên dạng \(n\log n\).
- \(T_{\mathrm{exp}}(n)=\Theta(n^2)\): chi phí kỳ vọng tăng theo bậc hai.

Khi viết \(O(n)\) cho một thuật toán ngẫu nhiên, cần nêu rõ đó là cận của kỳ vọng, cận xác suất cao hay cận worst-case. Ba cách phát biểu này không tương đương.

## 8. Ví dụ: tìm kiếm tuyến tính với vị trí cần tìm ngẫu nhiên

Cho mảng gồm \(n\) phần tử phân biệt. Một khóa cần tìm chắc chắn có trong mảng, và vị trí của khóa được chọn đều trong \(n\) vị trí. Thuật toán tìm kiếm tuyến tính kiểm tra từ trái sang phải và dừng khi gặp khóa.

Gọi \(X\) là số phép so sánh. Nếu khóa ở vị trí thứ \(i\), với \(1\le i\le n\), thuật toán thực hiện đúng \(i\) phép so sánh.

Vì vị trí được chọn đều:

\[
\Pr(X=i)=\frac1n.
\]

Kỳ vọng:

\[
\begin{aligned}
\mathbb E[X]
&=\sum_{i=1}^{n}i\cdot\frac1n\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\boxed{\frac{n+1}{2}}.
\end{aligned}
\]

Do đó chi phí kỳ vọng là \(\Theta(n)\). Worst-case vẫn là \(n\) phép so sánh. Trong ví dụ này, phân phối vị trí giúp tính chính xác kỳ vọng nhưng không thay đổi bậc tiệm cận.

Nếu khóa không có trong mảng, thuật toán thực hiện \(n\) phép so sánh. Khi đó \(X=n\) với xác suất 1 nếu truy vấn luôn là khóa vắng mặt.

## 9. Phương sai và độ lệch chuẩn

Kỳ vọng chỉ cho biết tâm của phân phối. Để mô tả mức độ dao động quanh kỳ vọng, ta dùng **phương sai**:

\[
\boxed{
\operatorname{Var}(X)=
\mathbb E[(X-\mathbb E[X])^2].
}
\]

Một công thức tương đương:

\[
\operatorname{Var}(X)=\mathbb E[X^2]-(\mathbb E[X])^2.
\]

Độ lệch chuẩn là căn bậc hai của phương sai:

\[
\sigma_X=\sqrt{\operatorname{Var}(X)}.
\]

Phương sai nhỏ nghĩa là các giá trị thường tập trung gần kỳ vọng. Phương sai lớn cho thấy chi phí có thể dao động mạnh hơn.

Với tìm kiếm tuyến tính có vị trí thành công phân bố đều từ 1 đến \(n\), \(X\) là biến đều rời rạc trên \(\{1,\ldots,n\}\). Ta có:

\[
\mathbb E[X]=\frac{n+1}{2}
\]

và:

\[
\operatorname{Var}(X)=\frac{n^2-1}{12}.
\]

Độ lệch chuẩn tăng theo \(\Theta(n)\). Vì thế dù kỳ vọng là khoảng \(n/2\), số phép so sánh của từng truy vấn vẫn có thể trải rộng từ 1 đến \(n\).

## 10. Biến chỉ báo

Một biến ngẫu nhiên đặc biệt hữu ích là **biến chỉ báo** (indicator variable) của sự kiện \(A\):

\[
I_A=
\begin{cases}
1,&\text{nếu }A\text{ xảy ra},\\
0,&\text{nếu }A\text{ không xảy ra}.
\end{cases}
\]

Kỳ vọng của biến chỉ báo rất đơn giản:

\[
\boxed{\mathbb E[I_A]=\Pr(A).}
\]

Biến chỉ báo biến một bài toán đếm phức tạp thành tổng các biến 0/1.

Ví dụ, để đếm số lần va chạm giữa các cặp khóa trong bảng băm, với mỗi cặp khóa ta định nghĩa một biến chỉ báo bằng 1 nếu hai khóa ánh xạ vào cùng bucket, bằng 0 nếu không.

## 11. Tuyến tính của kỳ vọng

Với các biến ngẫu nhiên \(X_1,\ldots,X_m\), tính tuyến tính của kỳ vọng cho biết:

\[
\boxed{
\mathbb E\left[\sum_{i=1}^{m}X_i\right]
=\sum_{i=1}^{m}\mathbb E[X_i].
}
\]

Tính chất này đúng ngay cả khi các biến không độc lập.

Đây là công cụ rất mạnh trong phân tích thuật toán. Nếu tổng chi phí được biểu diễn thành tổng các biến chỉ báo, ta có thể tính kỳ vọng từng biến rồi cộng lại, không cần tìm toàn bộ phân phối của tổng.

### 11.1. Ví dụ: số cặp va chạm trong bảng băm

Giả sử có \(n\) khóa được băm độc lập và đều vào \(M\) bucket. Với mỗi cặp khóa \(i<j\), đặt:

\[
I_{ij}=
\begin{cases}
1,&h(k_i)=h(k_j),\\
0,&h(k_i)\ne h(k_j).
\end{cases}
\]

Vì hai giá trị băm độc lập và đều trên \(M\) bucket:

\[
\Pr(I_{ij}=1)=\frac1M.
\]

Gọi \(X\) là tổng số cặp va chạm:

\[
X=\sum_{1\le i<j\le n}I_{ij}.
\]

Dùng tuyến tính của kỳ vọng:

\[
\begin{aligned}
\mathbb E[X]
&=\sum_{i<j}\mathbb E[I_{ij}]\\
&=\binom n2\frac1M\\
&=\boxed{\frac{n(n-1)}{2M}}.
\end{aligned}
\]

Ta không cần giả sử các biến chỉ báo va chạm theo từng cặp độc lập. Chúng có thể phụ thuộc nhau; tuyến tính của kỳ vọng vẫn đúng.

Kết quả này đếm số **cặp** khóa va chạm. Nó không trực tiếp bằng số bucket bị chiếm, số bucket có va chạm hay độ dài lớn nhất của chuỗi bucket.

## 12. Tổng các chi phí thành phần

Một lần chạy có thể thực hiện nhiều loại công việc. Gọi:

- \(C_{\mathrm{cmp}}\): số phép so sánh.
- \(C_{\mathrm{write}}\): số lần ghi.
- \(C_{\mathrm{alloc}}\): số lần cấp phát.

Nếu mô hình tổng chi phí quy định trọng số tương ứng \(a,b,d\), ta có:

\[
C=aC_{\mathrm{cmp}}+
bC_{\mathrm{write}}+
dC_{\mathrm{alloc}}.
\]

Dùng tính tuyến tính:

\[
\mathbb E[C]
=a\mathbb E[C_{\mathrm{cmp}}]
+b\mathbb E[C_{\mathrm{write}}]
+d\mathbb E[C_{\mathrm{alloc}}].
\]

Các trọng số cần phản ánh mô hình chi phí đang dùng. Nếu chỉ đếm số phép so sánh, không thể tự động kết luận thời gian thực tế khi chi phí cấp phát hoặc I/O chi phối.

## 13. Ngẫu nhiên từ đầu vào và ngẫu nhiên nội bộ

Có hai nguồn ngẫu nhiên thường gặp:

**Ngẫu nhiên từ đầu vào:** thuật toán là xác định, nhưng đầu vào được lấy theo một phân phối. Ví dụ, QuickSort chọn pivot đầu tiên nhưng đầu vào là một hoán vị ngẫu nhiên.

**Ngẫu nhiên nội bộ:** thuật toán tự dùng bit ngẫu nhiên. Ví dụ, QuickSort chọn pivot đều trong đoạn đang xử lý, bất kể thứ tự đầu vào ban đầu.

Ta có thể ký hiệu:

- \(X\): biến đầu vào ngẫu nhiên.
- \(R\): các lựa chọn ngẫu nhiên nội bộ.
- \(C(X,R)\): chi phí khi nhận đầu vào \(X\) và dùng lựa chọn \(R\).

Nếu chỉ đầu vào ngẫu nhiên:

\[
\mathbb E_X[C(X)].
\]

Nếu thuật toán ngẫu nhiên trên một đầu vào cố định \(x\):

\[
\mathbb E_R[C(x,R)].
\]

Nếu cả hai cùng ngẫu nhiên:

\[
\mathbb E_{X,R}[C(X,R)].
\]

Phải nêu rõ kỳ vọng được lấy theo nguồn ngẫu nhiên nào. Một thuật toán có kỳ vọng tốt trên phân phối đầu vào không nhất thiết có kỳ vọng tốt cho mọi đầu vào cố định.

## 14. Kỳ vọng trên từng đầu vào và kỳ vọng trung bình theo phân phối

Với thuật toán ngẫu nhiên, có hai bảo đảm khác nhau:

1. **Kỳ vọng theo lựa chọn nội bộ cho từng đầu vào:** tồn tại cận \(g(n)\) sao cho với mọi đầu vào \(x\) kích thước \(n\),

\[
\mathbb E_R[C(x,R)]\le g(n).
\]

2. **Kỳ vọng trên phân phối đầu vào:** nếu \(X\) có phân phối đã cho,

\[
\mathbb E_X[C(X)]\le g(n).
\]

Trường hợp thứ nhất mạnh hơn vì nó chặn kỳ vọng của thuật toán trên mọi đầu vào cố định. Trường hợp thứ hai có thể che khuất một số đầu vào rất bất lợi nhưng có xác suất nhỏ.

Ví dụ, QuickSort dùng pivot ngẫu nhiên có kỳ vọng \(O(n\log n)\) trên mọi đầu vào cố định. QuickSort dùng pivot cố định đầu tiên có thể có thời gian \(O(n\log n)\) kỳ vọng trên một hoán vị ngẫu nhiên, nhưng có thời gian \(\Theta(n^2)\) trên đầu vào đã sắp xếp.

## 15. Ví dụ: chi phí kỳ vọng của QuickSort ngẫu nhiên

Giả sử các khóa phân biệt. QuickSort chọn pivot đều trong đoạn hiện tại, phân hoạch rồi đệ quy trên hai phía.

Gọi \(C_n\) là số phép so sánh. Nếu pivot có hạng \(k+1\), hai bài toán con có kích thước \(k\) và \(n-1-k\), còn phân hoạch dùng \(n-1\) phép so sánh. Vì pivot được chọn đều:

\[
\mathbb E[C_n]
=n-1+\frac1n\sum_{k=0}^{n-1}
\left(\mathbb E[C_k]+\mathbb E[C_{n-1-k}]\right).
\]

Đặt \(T(n)=\mathbb E[C_n]\), ta được:

\[
T(n)=n-1+\frac2n\sum_{k=0}^{n-1}T(k),
\qquad T(0)=T(1)=0.
\]

Giải truy hồi này cho kết quả:

\[
T(n)=2(n+1)H_n-4n,
\]

trong đó:

\[
H_n=\sum_{i=1}^{n}\frac1i
=\Theta(\log n)
\]

là số điều hòa thứ \(n\). Do đó:

\[
\boxed{\mathbb E[C_n]=\Theta(n\log n).}
\]

Kết quả là kỳ vọng theo lựa chọn pivot ngẫu nhiên, với đầu vào cố định có các khóa phân biệt. Worst-case của một chuỗi pivot vẫn có thể tạo thời gian \(\Theta(n^2)\).

## 16. Xác suất đuôi và giới hạn của kỳ vọng

Kỳ vọng không cho biết trực tiếp xác suất chi phí vượt một ngưỡng. Với biến ngẫu nhiên không âm \(X\), bất đẳng thức Markov cho:

\[
\boxed{
\Pr(X\ge a)\le\frac{\mathbb E[X]}a
}
\qquad(a>0).
\]

Ví dụ, nếu chi phí kỳ vọng không vượt \(10n\), thì:

\[
\Pr(C_n\ge100n)\le\frac{10n}{100n}=0.1.
\]

Đây là cận tổng quát và có thể khá lỏng. Nó không khẳng định xác suất thực tế bằng 10%.

Nếu biết thêm phương sai, bất đẳng thức Chebyshev cho:

\[
\Pr(|X-\mathbb E[X]|\ge t)
\le\frac{\operatorname{Var}(X)}{t^2}.
\]

Các cận đuôi giúp trả lời câu hỏi về khả năng xuất hiện lần chạy đắt, điều mà chỉ kỳ vọng không thể mô tả đầy đủ.

## 17. Độc lập và những gì không cần độc lập

Một lỗi phổ biến là cho rằng muốn cộng kỳ vọng của các biến chỉ báo thì chúng phải độc lập. Điều đó không đúng:

\[
\mathbb E[X+Y]=\mathbb E[X]+\mathbb E[Y]
\]

luôn đúng khi các kỳ vọng tồn tại, kể cả khi \(X\) và \(Y\) phụ thuộc.

Tuy nhiên, khi tính phương sai của tổng:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
\]

Chỉ khi hiệp phương sai bằng 0, chẳng hạn hai biến độc lập với phương sai hữu hạn, ta mới có thể bỏ thành phần hiệp phương sai.

Trong ví dụ số cặp va chạm của bảng băm, các biến chỉ báo theo cặp không cần độc lập để tính kỳ vọng tổng, nhưng việc tính phương sai của số cặp va chạm cần xem xét sự phụ thuộc giữa các cặp.

## 18. Ước lượng kỳ vọng bằng thực nghiệm

Khi không có công thức phân tích, ta có thể chạy thuật toán nhiều lần với các lựa chọn ngẫu nhiên độc lập và ghi nhận chi phí:

\[
C_1,C_2,\ldots,C_s.
\]

Trung bình mẫu:

\[
\overline C=\frac1s\sum_{i=1}^{s}C_i
\]

là một ước lượng của kỳ vọng. Phương sai mẫu cho biết độ biến động giữa các lần chạy.

Để phép đo có ý nghĩa:

- Giữ kích thước và phân phối đầu vào được xác định.
- Ghi rõ nguồn ngẫu nhiên và seed nếu cần tái lập.
- Chạy đủ số lần để quan sát biến động.
- Tách thời gian khởi tạo khỏi thời gian thuật toán nếu mô hình yêu cầu.
- Đo thêm phân vị và giá trị lớn nhất quan sát được, không chỉ trung bình.
- Không xem trung bình mẫu hữu hạn là chứng minh worst-case hoặc cận xác suất cao.

Nếu các lần chạy không độc lập hoặc môi trường thay đổi theo thời gian, trung bình mẫu có thể bị lệch so với kỳ vọng mà ta muốn ước lượng.

## 19. Quy trình xây dựng biến chi phí ngẫu nhiên

Khi phân tích một thuật toán có yếu tố xác suất:

1. **Xác định phép thử.** Điều gì được chọn ngẫu nhiên: đầu vào, pivot, bucket hay bit ngẫu nhiên?
2. **Mô tả không gian mẫu.** Liệt kê kết quả có thể xảy ra và xác suất của chúng.
3. **Định nghĩa biến chi phí.** Chọn rõ số phép so sánh, số lần ghi hoặc một đại lượng khác.
4. **Xây PMF hoặc CDF.** Nếu không cần toàn bộ phân phối, có thể dùng biến chỉ báo để tính kỳ vọng.
5. **Tính kỳ vọng.** Dùng tổng có trọng số hoặc tính tuyến tính của kỳ vọng.
6. **Xem phương sai.** Đánh giá độ biến động nếu câu hỏi yêu cầu.
7. **Xét xác suất đuôi.** Dùng Markov, Chebyshev hoặc một cận mạnh hơn khi đủ giả thiết.
8. **Tách nguồn ngẫu nhiên.** Phân biệt đầu vào ngẫu nhiên và lựa chọn ngẫu nhiên nội bộ.
9. **Nêu lượng hóa.** Kỳ vọng đúng cho từng đầu vào hay chỉ trung bình theo phân phối?
10. **Suy ra độ phức tạp.** Ghi rõ đó là expected \(O\), worst-case hay high-probability bound.
11. **Đối chiếu mô hình chi phí.** Phép so sánh có đại diện cho thời gian thực tế không?
12. **Đo kiểm khi cần.** So sánh lý thuyết với trung bình, phương sai và phân vị từ thực nghiệm.

## 20. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Gọi số phép toán là biến ngẫu nhiên mà không nêu nguồn ngẫu nhiên | Không xác định được phân phối | Nêu rõ đầu vào hay lựa chọn nội bộ tạo ra ngẫu nhiên |
| Chỉ tính kỳ vọng rồi kết luận mọi lần chạy đều gần kỳ vọng | Kỳ vọng không giới hạn đuôi | Xét phương sai hoặc xác suất vượt ngưỡng |
| Coi expected time là worst-case time | Hai đại lượng khác nhau | Ghi rõ loại bảo đảm |
| Cho rằng các biến phải độc lập để cộng kỳ vọng | Tuyến tính của kỳ vọng không cần độc lập | Chỉ dùng giả thiết độc lập khi tính phương sai hoặc xác suất cần nó |
| Nhầm PMF với CDF | PMF cho xác suất tại một giá trị; CDF cho xác suất không vượt ngưỡng | Viết đúng định nghĩa |
| Không chuẩn hóa tổng xác suất | PMF không hợp lệ nếu tổng khác 1 | Kiểm tra \(\sum_xp_X(x)=1\) |
| Trộn ngẫu nhiên đầu vào và ngẫu nhiên nội bộ | Kỳ vọng có thể đang lấy theo hai không gian mẫu khác nhau | Viết riêng \(E_X\), \(E_R\) hoặc \(E_{X,R}\) |
| Từ số cặp va chạm suy ra trực tiếp độ dài bucket lớn nhất | Hai đại lượng không tương đương | Định nghĩa đúng biến cần phân tích |
| Xem trung bình mẫu là chứng minh | Mẫu hữu hạn có sai số và có thể bỏ sót sự kiện hiếm | Nêu giới hạn thực nghiệm và dùng chứng minh xác suất khi cần |

## 21. Bài tập tự kiểm tra

### Bài 1

Một biến ngẫu nhiên \(X\) nhận giá trị 0, 1, 2 với xác suất lần lượt \(1/4,1/2,1/4\). Tính kỳ vọng.

**Đáp án:**

\[
\mathbb E[X]=0\cdot\frac14+1\cdot\frac12+2\cdot\frac14=1.
\]

### Bài 2

Một PMF có ba giá trị xác suất \(0.2,0.3,p\). Tìm \(p\).

**Đáp án:** Tổng xác suất bằng 1, nên \(p=1-0.2-0.3=0.5\).

### Bài 3

Khóa cần tìm trong mảng \(n\) phần tử phân biệt nằm đều ở một trong \(n\) vị trí. Số phép so sánh kỳ vọng của tìm kiếm tuyến tính là bao nhiêu?

**Đáp án:**

\[
\mathbb E[X]=\frac1n\sum_{i=1}^{n}i=\frac{n+1}{2}.
\]

### Bài 4

Có \(n\) khóa được băm độc lập, đều vào \(M\) bucket. Kỳ vọng số cặp va chạm là bao nhiêu?

**Đáp án:**

\[
\mathbb E[X]=\binom n2\frac1M=\frac{n(n-1)}{2M}.
\]

### Bài 5

Muốn tính kỳ vọng tổng \(X_1+\cdots+X_m\), có cần các biến độc lập không?

**Đáp án:** Không. Tuyến tính của kỳ vọng đúng dù các biến phụ thuộc, miễn các kỳ vọng tồn tại.

### Bài 6

Nếu \(\mathbb E[X]=20\) và \(X\ge0\), dùng Markov để chặn \(\Pr(X\ge100)\).

**Đáp án:**

\[
\Pr(X\ge100)\le\frac{20}{100}=0.2.
\]

### Bài 7

QuickSort chọn pivot ngẫu nhiên có kỳ vọng \(O(n\log n)\) trên một đầu vào cố định. Điều đó có nghĩa mọi lần chạy đều \(O(n\log n)\) không?

**Đáp án:** Không. Một chuỗi lựa chọn pivot bất lợi vẫn có thể dẫn đến \(\Theta(n^2)\). Cận kỳ vọng lấy trung bình theo lựa chọn pivot ngẫu nhiên.

## 22. Kết luận

Biến ngẫu nhiên rời rạc ánh xạ kết quả của một phép thử ngẫu nhiên thành giá trị số. PMF mô tả xác suất tại từng giá trị, CDF mô tả xác suất không vượt một ngưỡng, kỳ vọng cho chi phí trung bình theo phân phối, còn phương sai và xác suất đuôi mô tả mức độ biến động.

Trong phân tích thuật toán, ta định nghĩa \(C_n\) là biến ngẫu nhiên chi phí của lần chạy kích thước \(n\), rồi tính \(\mathbb E[C_n]\) bằng PMF hoặc bằng các biến chỉ báo và tính tuyến tính của kỳ vọng. Cần phân biệt ngẫu nhiên từ đầu vào với ngẫu nhiên nội bộ, kỳ vọng theo từng đầu vào với trung bình theo phân phối, và expected cost với worst-case. Kỳ vọng là một công cụ quan trọng nhưng không tự mô tả xác suất của những lần chạy rất đắt; khi cần, hãy phân tích thêm phương sai, xác suất đuôi và dữ liệu thực nghiệm.
