# Xác suất có điều kiện và công thức kỳ vọng toàn phần

*Chương: Xác suất trong phân tích*

Trong phân tích thuật toán, chi phí của một lần chạy có thể phụ thuộc vào loại đầu vào, trạng thái cấu trúc dữ liệu, kết quả của một phép chọn ngẫu nhiên hoặc những sự kiện đã xảy ra trước đó. Khi đã biết một thông tin như vậy, phân phối xác suất của phần còn lại có thể thay đổi. **Xác suất có điều kiện** mô tả sự thay đổi đó; **kỳ vọng có điều kiện** mô tả chi phí trung bình trong bối cảnh đã biết.

Công thức kỳ vọng toàn phần cho phép ghép các trường hợp có điều kiện thành kỳ vọng chung. Nếu \(A_1,\ldots,A_r\) là một phân hoạch của không gian mẫu, thì:

\[
\boxed{
\mathbb E[X]=\sum_{i=1}^{r}\Pr(A_i)\mathbb E[X\mid A_i].
}
\]

Ta có thể chia một lần chạy thành các trường hợp loại đầu vào, hạng của pivot, trạng thái bộ nhớ hoặc nhánh thuật toán; tính chi phí kỳ vọng trong từng trường hợp; rồi lấy trung bình có trọng số theo xác suất xảy ra trường hợp đó. Đây là kỹ thuật cốt lõi khi lập truy hồi kỳ vọng cho thuật toán ngẫu nhiên.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Xác suất có điều kiện và kỳ vọng toàn phần giúp mô hình hóa chi phí theo từng trường hợp thay vì gộp mọi tình huống thành một giả định trung bình không rõ nguồn gốc.

## 1. Xác suất có điều kiện

Cho hai biến cố \(A\) và \(B\). Nếu \(\Pr(B)>0\), xác suất của \(A\) khi biết \(B\) đã xảy ra được định nghĩa:

\[
\boxed{
\Pr(A\mid B)=\frac{\Pr(A\cap B)}{\Pr(B)}.
}
\]

Ta chỉ xét những kết quả thuộc \(B\), rồi đo tỷ lệ trong số đó cũng thuộc \(A\).

Ví dụ, tung một con xúc xắc công bằng. Gọi:

- \(A\): kết quả là số chẵn.
- \(B\): kết quả lớn hơn 3.

Ta có:

\[
B=\{4,5,6\},\qquad A\cap B=\{4,6\}.
\]

Do đó:

\[
\Pr(A\mid B)=\frac{2/6}{3/6}=\frac23.
\]

Xác suất có điều kiện không phải là phép nhân hai xác suất bất kỳ. Nó thay đổi mẫu kết quả đang xét dựa trên thông tin \(B\).

## 2. Quy tắc nhân và công thức Bayes

Từ định nghĩa xác suất có điều kiện:

\[
\boxed{\Pr(A\cap B)=\Pr(A\mid B)\Pr(B).}
\]

Nếu \(\Pr(A)>0\), ta cũng có:

\[
\Pr(A\cap B)=\Pr(B\mid A)\Pr(A).
\]

Đồng nhất hai biểu thức và chia cho \(\Pr(B)>0\), ta được công thức Bayes:

\[
\boxed{
\Pr(A\mid B)=
\frac{\Pr(B\mid A)\Pr(A)}{\Pr(B)}.
}
\]

Bayes cho phép đảo chiều điều kiện: từ xác suất quan sát \(B\) nếu \(A\) đúng, ta suy ra xác suất \(A\) sau khi đã quan sát \(B\).

Trong phân tích thuật toán, Bayes có thể hữu ích khi ta quan sát một dấu hiệu về chi phí rồi muốn suy ra khả năng thuật toán đang ở một trạng thái cụ thể. Ví dụ, ta có thể quan tâm xác suất một lần chạy dùng pivot xấu khi đã biết thời gian đo vượt một ngưỡng. Để tính được xác suất đó, cần có mô hình xác suất cho trạng thái pivot và chi phí tương ứng.

## 3. Phân biệt xác suất đồng thời và xác suất có điều kiện

Ba đại lượng sau có ý nghĩa khác nhau:

| Đại lượng | Ý nghĩa |
|---|---|
| \(\Pr(A)\) | Xác suất biến cố \(A\) |
| \(\Pr(A\cap B)\) | Xác suất cả \(A\) và \(B\) cùng xảy ra |
| \(\Pr(A\mid B)\) | Xác suất \(A\) trong các trường hợp đã biết \(B\) xảy ra |

Ví dụ, nếu một pivot được chọn đều và biến cố \(B\) là “pivot thuộc nửa đầu mảng”, còn \(A\) là “pivot nằm trong một vùng giá trị nhỏ hơn ngưỡng”, thì \(\Pr(A\mid B)\) chỉ xét các vị trí pivot thuộc nửa đầu. Không thể thay nó bằng \(\Pr(A)\) trừ khi có điều kiện độc lập phù hợp.

Một cách kiểm tra nhanh là viết lại định nghĩa:

\[
\Pr(A\mid B)\Pr(B)=\Pr(A\cap B).
\]

Nếu các đại lượng đang dùng không thỏa quan hệ này, có thể đã nhầm giữa xác suất đồng thời và xác suất có điều kiện.

## 4. Độc lập và điều kiện

Hai biến cố \(A\) và \(B\) độc lập nếu:

\[
\Pr(A\cap B)=\Pr(A)\Pr(B).
\]

Khi \(\Pr(B)>0\), điều này tương đương:

\[
\Pr(A\mid B)=\Pr(A).
\]

Nói cách khác, biết \(B\) xảy ra không làm thay đổi xác suất của \(A\).

Trong thuật toán, không nên tự giả định các sự kiện độc lập. Ví dụ:

- Hai lần chọn mẫu có thể phụ thuộc nếu chọn không hoàn lại.
- Các biến chỉ báo va chạm giữa các cặp khóa có thể phụ thuộc vì dùng chung khóa.
- Kích thước hai bài toán con của Quicksort có quan hệ với hạng của cùng một pivot.
- Trạng thái cấu trúc dữ liệu sau một thao tác phụ thuộc các thao tác trước đó.

Nếu cần độc lập để áp dụng một công thức, phải nêu và chứng minh giả thiết đó từ mô hình thuật toán hoặc mô hình đầu vào.

## 5. Biến ngẫu nhiên có điều kiện

Cho biến ngẫu nhiên rời rạc \(X\) và biến cố \(B\) có xác suất dương. Phân phối của \(X\) khi biết \(B\) được mô tả bởi:

\[
\boxed{
\Pr(X=x\mid B)=
\frac{\Pr(\{X=x\}\cap B)}{\Pr(B)}.
}
\]

Đây là PMF có điều kiện. Tổng xác suất trên mọi giá trị có thể của \(X\) vẫn bằng 1:

\[
\sum_x\Pr(X=x\mid B)=1.
\]

Ví dụ, tung xúc xắc công bằng và biết kết quả lớn hơn 3. Khi đó biến \(X\) là kết quả xúc xắc có phân phối có điều kiện đều trên \(\{4,5,6\}\), không còn đều trên \(\{1,2,3,4,5,6\}\).

Trong phân tích thuật toán, \(X\) có thể là số phép so sánh, số lần ghi, số vòng lặp hoặc tổng chi phí. Điều kiện \(B\) có thể là đầu vào thuộc một lớp nhất định, pivot có hạng trong một khoảng, hoặc một nhánh xử lý được chọn.

## 6. Kỳ vọng có điều kiện

Với biến ngẫu nhiên rời rạc \(X\), kỳ vọng có điều kiện theo biến cố \(B\), khi \(\Pr(B)>0\), là:

\[
\boxed{
\mathbb E[X\mid B]
=\sum_x x\Pr(X=x\mid B).
}
\]

Đây là trung bình của \(X\) trong những trường hợp mà \(B\) xảy ra.

Ví dụ, tung xúc xắc công bằng và biết kết quả lớn hơn 3. Kỳ vọng của kết quả khi đó là:

\[
\begin{aligned}
\mathbb E[X\mid X>3]
&=4\cdot\frac13+5\cdot\frac13+6\cdot\frac13\\
&=5.
\end{aligned}
\]

Kỳ vọng không điều kiện là:

\[
\mathbb E[X]=\frac{1+2+3+4+5+6}{6}=3.5.
\]

Hai giá trị khác nhau vì ta đang lấy trung bình trên hai tập kết quả khác nhau.

## 7. Công thức kỳ vọng toàn phần

Giả sử các biến cố \(A_1,\ldots,A_r\) tạo thành một phân hoạch của không gian mẫu:

- Chúng đôi một rời nhau: \(A_i\cap A_j=\varnothing\) khi \(i\ne j\).
- Hợp của chúng là toàn bộ không gian mẫu:

\[
\bigcup_{i=1}^{r}A_i=\Omega.
\]

Khi đó, với biến ngẫu nhiên \(X\) có kỳ vọng hữu hạn:

\[
\boxed{
\mathbb E[X]=
\sum_{i=1}^{r}\Pr(A_i)\mathbb E[X\mid A_i].
}
\]

Đây là **công thức kỳ vọng toàn phần** (law of total expectation).

Ta chia không gian mẫu thành các trường hợp không chồng lấn và không bỏ sót. Trong mỗi trường hợp, tính kỳ vọng riêng. Kỳ vọng chung là trung bình có trọng số, trong đó trọng số của trường hợp \(A_i\) là xác suất \(\Pr(A_i)\).

## 8. Chứng minh công thức kỳ vọng toàn phần

Với mỗi giá trị \(x\) của \(X\), các biến cố:

\[
\{X=x\}\cap A_1,\ldots,\{X=x\}\cap A_r
\]

đôi một rời nhau và hợp của chúng là \(\{X=x\}\). Vì vậy:

\[
\Pr(X=x)=
\sum_{i=1}^{r}\Pr(X=x,A_i).
\]

Theo quy tắc nhân:

\[
\Pr(X=x,A_i)=\Pr(A_i)\Pr(X=x\mid A_i).
\]

Thay vào:

\[
\Pr(X=x)=
\sum_{i=1}^{r}\Pr(A_i)\Pr(X=x\mid A_i).
\]

Nhân hai vế với \(x\), rồi cộng trên mọi giá trị \(x\):

\[
\begin{aligned}
\mathbb E[X]
&=\sum_x x\Pr(X=x)\\
&=\sum_x x\sum_{i=1}^{r}
\Pr(A_i)\Pr(X=x\mid A_i)\\
&=\sum_{i=1}^{r}\Pr(A_i)
\sum_x x\Pr(X=x\mid A_i)\\
&=\sum_{i=1}^{r}\Pr(A_i)\mathbb E[X\mid A_i].
\end{aligned}
\]

Ta đổi thứ tự hai tổng vì các kỳ vọng tồn tại và tổng có thể được xử lý hợp lệ. Kết quả chính là công thức kỳ vọng toàn phần.

## 9. Ví dụ đơn giản: kỳ vọng theo hai loại trường hợp

Một chương trình xử lý yêu cầu. Với xác suất \(0.7\), yêu cầu thuộc loại nhanh và tốn trung bình 2 ms. Với xác suất \(0.3\), yêu cầu thuộc loại chậm và tốn trung bình 8 ms.

Gọi:

- \(F\): yêu cầu thuộc loại nhanh.
- \(S\): yêu cầu thuộc loại chậm.
- \(C\): thời gian xử lý.

Hai biến cố \(F,S\) tạo thành một phân hoạch. Kỳ vọng toàn phần:

\[
\begin{aligned}
\mathbb E[C]
&=\Pr(F)\mathbb E[C\mid F]
+\Pr(S)\mathbb E[C\mid S]\\
&=0.7\cdot2+0.3\cdot8\\
&=3.8\text{ ms}.
\end{aligned}
\]

Không được lấy trung bình đơn giản \((2+8)/2=5\) ms vì hai loại yêu cầu không có xác suất bằng nhau.

## 10. Phân hoạch theo loại đầu vào

Trong phân tích thuật toán, một phân phối đầu vào có thể được chia thành các lớp:

- Đầu vào đã có thứ tự.
- Đầu vào gần có thứ tự.
- Đầu vào ngẫu nhiên đều.
- Đầu vào có nhiều phần tử trùng.
- Đầu vào đối kháng hoặc có cấu trúc đặc biệt.

Gọi \(A_i\) là biến cố đầu vào thuộc lớp \(i\), và \(C_n\) là chi phí của thuật toán trên đầu vào kích thước \(n\). Khi các lớp tạo thành phân hoạch:

\[
\mathbb E[C_n]
=\sum_i\Pr(A_i)\mathbb E[C_n\mid A_i].
\]

Ví dụ, nếu một thuật toán sắp xếp có thời gian tuyến tính trên đầu vào đã có thứ tự nhưng bậc hai trên đầu vào đảo ngược, kỳ vọng theo phân phối đầu vào phụ thuộc xác suất của từng lớp. Không thể kết luận expected time chỉ từ best-case và worst-case nếu chưa biết trọng số xác suất.

## 11. Ví dụ: tìm kiếm tuyến tính khi biết khóa thuộc một nửa mảng

Cho mảng gồm \(n\) phần tử phân biệt. Khóa chắc chắn có trong mảng và vị trí của nó được chọn đều từ \(1\) đến \(n\). Gọi \(X\) là số phép so sánh của tìm kiếm tuyến tính từ trái sang phải. Khi khóa ở vị trí \(i\), \(X=i\).

Kỳ vọng không điều kiện:

\[
\mathbb E[X]=\frac1n\sum_{i=1}^{n}i=\frac{n+1}{2}.
\]

Giả sử \(n=2r\) và ta biết thêm biến cố \(A\): khóa nằm trong nửa đầu, tức vị trí từ 1 đến \(r\). Khi đó:

\[
\Pr(A)=\frac12.
\]

Phân phối có điều kiện của vị trí đều trên \(\{1,\ldots,r\}\), nên:

\[
\mathbb E[X\mid A]=\frac{r+1}{2}.
\]

Với biến cố \(A^c\), khóa nằm trong nửa sau, vị trí đều trên \(\{r+1,\ldots,2r\}\):

\[
\mathbb E[X\mid A^c]=\frac{3r+1}{2}.
\]

Áp dụng công thức kỳ vọng toàn phần:

\[
\begin{aligned}
\mathbb E[X]
&=\frac12\cdot\frac{r+1}{2}
+\frac12\cdot\frac{3r+1}{2}\\
&=\frac{4r+2}{4}\\
&=r+\frac12\\
&=\frac{n+1}{2}.
\end{aligned}
\]

Kết quả khớp với phép tính trực tiếp. Cách phân hoạch cho phép tính kỳ vọng bằng các lớp vị trí có điều kiện.

## 12. Luật tháp của kỳ vọng

Nếu \(Y\) là một biến ngẫu nhiên rời rạc, ta có thể phân hoạch không gian mẫu theo các giá trị của \(Y\). Công thức kỳ vọng toàn phần trở thành:

\[
\boxed{
\mathbb E[X]=
\sum_y\Pr(Y=y)\mathbb E[X\mid Y=y].
}
\]

Vế phải thường được viết gọn:

\[
\boxed{\mathbb E[X]=\mathbb E[\mathbb E[X\mid Y]].}
\]

Đây là **luật tháp** (tower property) hay tính chất kỳ vọng lặp. Ta có thể điều kiện hóa theo một biến trung gian, tính kỳ vọng bên trong khi đã biết biến đó, rồi lấy kỳ vọng lần nữa để quay về kỳ vọng ban đầu.

Trong thuật toán ngẫu nhiên, \(Y\) có thể là hạng của pivot, kích thước bài toán con, loại nhánh được chọn hoặc trạng thái cấu trúc dữ liệu sau một bước.

## 13. Ví dụ trọng tâm: truy hồi kỳ vọng của Quicksort ngẫu nhiên

Xét Quicksort trên \(n\) khóa phân biệt. Thuật toán chọn pivot đều trong \(n\) khóa, phân hoạch và đệ quy sắp xếp hai phía.

Gọi \(C_n\) là số phép so sánh của Quicksort. Gọi \(K\) là số phần tử nhỏ hơn pivot. Vì pivot được chọn đều, \(K\) phân bố đều trên:

\[
0,1,\ldots,n-1.
\]

Khi biết \(K=k\):

- Phân hoạch dùng \(n-1\) phép so sánh theo mô hình chuẩn.
- Bài toán con trái có \(k\) phần tử.
- Bài toán con phải có \(n-1-k\) phần tử.

Do đó:

\[
\mathbb E[C_n\mid K=k]
=n-1+\mathbb E[C_k]+\mathbb E[C_{n-1-k}].
\]

Đặt \(T(n)=\mathbb E[C_n]\), áp dụng kỳ vọng toàn phần theo các giá trị của \(K\):

\[
\begin{aligned}
T(n)
&=\sum_{k=0}^{n-1}\Pr(K=k)\mathbb E[C_n\mid K=k]\\
&=\frac1n\sum_{k=0}^{n-1}
\left(n-1+T(k)+T(n-1-k)\right).
\end{aligned}
\]

Rút gọn:

\[
T(n)=n-1+\frac1n
\sum_{k=0}^{n-1}\left(T(k)+T(n-1-k)\right).
\]

Hai tổng có cùng các chỉ số sau khi đổi biến, nên:

\[
\boxed{
T(n)=n-1+\frac2n\sum_{k=0}^{n-1}T(k).
}
\]

Điều kiện đầu:

\[
T(0)=T(1)=0.
\]

Kết quả truy hồi này được xây dựng trực tiếp bằng cách điều kiện hóa theo hạng pivot. Không cần giả định hai chi phí bài toán con độc lập để cộng kỳ vọng; tính tuyến tính của kỳ vọng đã đủ.

## 14. Vì sao phải điều kiện hóa theo hạng pivot?

Nếu chỉ viết:

\[
T(n)=T(n/2)+O(n),
\]

ta đã ngầm giả định pivot luôn chia mảng gần giữa. QuickSort ngẫu nhiên không bảo đảm điều đó ở từng lần chạy. Hạng pivot có thể là bất kỳ giá trị nào từ 0 đến \(n-1\).

Điều kiện hóa theo \(K=k\) giúp ghi nhận mọi khả năng:

- Pivot ở đầu: một bài toán con rỗng, bài toán còn lại có \(n-1\) phần tử.
- Pivot gần giữa: hai bài toán con có kích thước gần nhau.
- Pivot ở cuối: tình huống đối xứng với pivot ở đầu.

Sau đó, xác suất \(1/n\) của mỗi hạng được dùng làm trọng số trong công thức kỳ vọng toàn phần. Đây là cách lập truy hồi chính xác thay vì thay một kích thước bài toán con bằng giá trị trung bình rồi giả định truy hồi giữ nguyên.

## 15. Kỳ vọng có điều kiện khi biết đầu vào

Với thuật toán ngẫu nhiên, gọi \(X\) là đầu vào và \(R\) là các bit ngẫu nhiên nội bộ. Chi phí có dạng:

\[
C=C(X,R).
\]

Khi cố định đầu vào \(X=x\), kỳ vọng theo lựa chọn nội bộ là:

\[
\mathbb E_R[C(x,R)].
\]

Nếu đầu vào cũng được lấy theo một phân phối, ta có:

\[
\mathbb E_{X,R}[C(X,R)]
=\mathbb E_X\left[\mathbb E_R[C(X,R)\mid X]\right].
\]

Đây là luật tháp. Ta có thể:

1. Cố định một đầu vào \(x\).
2. Phân tích kỳ vọng theo các lựa chọn ngẫu nhiên nội bộ.
3. Lấy trung bình kết quả theo phân phối đầu vào.

Phải phân biệt:

- Cận \(\mathbb E_R[C(x,R)]\le g(n)\) đúng với mọi đầu vào \(x\) kích thước \(n\).
- Cận \(\mathbb E_{X,R}[C(X,R)]\le g(n)\) chỉ nói về trung bình trên phân phối đầu vào đã chọn.

Cận thứ nhất mạnh hơn vì nó đúng cho từng đầu vào cố định. Cận thứ hai có thể bị chi phối bởi những đầu vào phổ biến và che khuất đầu vào hiếm nhưng đắt.

## 16. Công thức phương sai toàn phần

Ngoài kỳ vọng, ta có thể phân rã phương sai theo một biến trung gian \(Y\):

\[
\boxed{
\operatorname{Var}(X)
=\mathbb E[\operatorname{Var}(X\mid Y)]
+\operatorname{Var}(\mathbb E[X\mid Y]).
}
\]

Hai thành phần có ý nghĩa:

- \(\mathbb E[\operatorname{Var}(X\mid Y)]\): mức biến động trung bình bên trong từng nhóm khi đã biết \(Y\).
- \(\operatorname{Var}(\mathbb E[X\mid Y])\): mức biến động giữa các kỳ vọng của các nhóm khác nhau.

Ví dụ, nếu \(Y\) là loại đầu vào nhanh/chậm và \(X\) là thời gian chạy, phương sai tổng gồm biến động thời gian trong từng loại và biến động giữa thời gian trung bình của hai loại.

Công thức này hữu ích khi kỳ vọng không đủ để mô tả độ ổn định của chi phí. Hai thuật toán có cùng expected time nhưng phương sai khác nhau có thể tạo ra trải nghiệm độ trễ rất khác.

## 17. Các điều kiện cần kiểm tra khi dùng kỳ vọng toàn phần

Trước khi áp dụng công thức, hãy kiểm tra:

1. Các trường hợp có bao phủ toàn bộ không gian mẫu không?
2. Các trường hợp có đôi một rời nhau không?
3. Xác suất của mỗi trường hợp đã được xác định đúng chưa?
4. Kỳ vọng có điều kiện có tồn tại và hữu hạn không?
5. Biến chi phí trong mọi trường hợp có cùng đơn vị đo không?
6. Việc điều kiện hóa có làm thay đổi kích thước hoặc trạng thái bài toán con như dự kiến không?

Một phân hoạch không được bỏ sót trường hợp. Nếu các biến cố chồng lấn, cùng một kết quả có thể bị tính nhiều lần. Nếu có trường hợp bị bỏ sót, tổng trọng số xác suất có thể nhỏ hơn 1 và công thức không còn áp dụng theo cách đã viết.

Nếu \(\Pr(A_i)=0\), biểu thức điều kiện theo \(A_i\) không được định nghĩa bằng công thức cơ bản. Trong phân hoạch hữu hạn, ta có thể bỏ các trường hợp xác suất 0 khỏi tổng.

## 18. Không được thay kỳ vọng của hàm bằng hàm của kỳ vọng

Nói chung:

\[
\mathbb E[f(X)]\ne f(\mathbb E[X]).
\]

Ví dụ, nếu \(X\) nhận 0 và 2 với xác suất bằng nhau:

\[
\mathbb E[X]=1.
\]

Với \(f(x)=x^2\):

\[
\mathbb E[X^2]=\frac12\cdot0^2+\frac12\cdot2^2=2,
\]

trong khi:

\[
(\mathbb E[X])^2=1.
\]

Trong phân tích thuật toán, nếu chi phí phụ thuộc phi tuyến vào kích thước bài toán con, không thể luôn thay kích thước ngẫu nhiên bằng kích thước kỳ vọng rồi tính chi phí. Cần tính kỳ vọng của chi phí theo từng kích thước có thể xảy ra:

\[
\mathbb E[f(K)]=\sum_k\Pr(K=k)f(k).
\]

Đây chính là lý do truy hồi Quicksort cần tổng theo mọi hạng pivot.

## 19. Phân biệt công thức kỳ vọng toàn phần và tuyến tính của kỳ vọng

Hai tính chất thường được dùng cùng nhau nhưng không giống nhau:

**Tuyến tính của kỳ vọng:**

\[
\mathbb E[X+Y]=\mathbb E[X]+\mathbb E[Y].
\]

Tính chất này không cần \(X,Y\) độc lập.

**Công thức kỳ vọng toàn phần:**

\[
\mathbb E[X]=\sum_i\Pr(A_i)\mathbb E[X\mid A_i].
\]

Công thức này phân chia không gian mẫu thành các trường hợp có điều kiện.

Trong Quicksort, ta dùng kỳ vọng toàn phần để chia theo hạng pivot, rồi dùng tuyến tính của kỳ vọng để cộng chi phí phân hoạch và hai bài toán con. Không cần chứng minh chi phí hai bài toán con độc lập để thực hiện phép cộng đó.

## 20. Ví dụ phân tích theo trạng thái của cấu trúc dữ liệu

Giả sử một thao tác truy vấn có chi phí \(C\) phụ thuộc trạng thái của bảng băm:

- \(A_1\): bucket được truy vấn có độ dài 1.
- \(A_2\): bucket có độ dài từ 2 đến 4.
- \(A_3\): bucket có độ dài lớn hơn 4.

Nếu các lớp tạo thành phân hoạch và ta biết:

\[
\Pr(A_1)=0.6,\quad
\Pr(A_2)=0.3,\quad
\Pr(A_3)=0.1,
\]

với chi phí kỳ vọng có điều kiện lần lượt là 1, 3 và 8 phép so sánh, thì:

\[
\begin{aligned}
\mathbb E[C]
&=0.6\cdot1+0.3\cdot3+0.1\cdot8\\
&=2.3.
\end{aligned}
\]

Đây là mô hình minh họa. Trong một bảng băm thực tế, xác suất độ dài bucket phụ thuộc hàm băm, số khóa, số bucket và cách xử lý va chạm. Cần suy ra hoặc đo các xác suất đó từ mô hình cụ thể thay vì tự giả định chúng.

## 21. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Nhầm \(\Pr(A\cap B)\) với \(\Pr(A\mid B)\) | Một xác suất xét toàn bộ mẫu, một xác suất xét mẫu đã điều kiện hóa | Dùng định nghĩa và quy tắc nhân |
| Dùng công thức Bayes thiếu mẫu số | Xác suất sau quan sát phải được chuẩn hóa | Tính \(\Pr(B)\) hoặc tổng xác suất toàn phần |
| Các trường hợp không tạo phân hoạch | Có thể đếm trùng hoặc bỏ sót kết quả | Kiểm tra rời nhau và hợp bằng \(\Omega\) |
| Lấy trung bình không trọng số | Các trường hợp có thể có xác suất khác nhau | Nhân kỳ vọng có điều kiện với xác suất trường hợp |
| Giả định các biến độc lập để cộng kỳ vọng | Tuyến tính kỳ vọng không cần độc lập | Phân biệt cộng kỳ vọng với tính phương sai |
| Thay kích thước ngẫu nhiên bằng kích thước kỳ vọng | Hàm chi phí có thể phi tuyến | Tính \(\mathbb E[f(K)]\) theo từng giá trị |
| Không nêu nguồn ngẫu nhiên | Không rõ kỳ vọng lấy theo đầu vào hay bit ngẫu nhiên | Ghi rõ biến cố và không gian mẫu |
| Dùng một truy hồi cân bằng cho pivot ngẫu nhiên | Pivot có thể có mọi hạng | Điều kiện hóa theo hạng pivot rồi cộng xác suất |
| Nhầm kỳ vọng theo đầu vào với kỳ vọng theo thuật toán | Hai cách lượng hóa có bảo đảm khác nhau | Viết riêng \(\mathbb E_X\) và \(\mathbb E_R\) |
| Bỏ qua trường hợp xác suất 0 | Kỳ vọng có điều kiện có thể không xác định theo định nghĩa cơ bản | Loại trường hợp xác suất 0 khỏi phân hoạch hữu hạn |

## 22. Quy trình lập phân tích kỳ vọng có điều kiện

Khi phân tích một thuật toán ngẫu nhiên, hãy thực hiện:

1. **Định nghĩa biến chi phí.** Nêu rõ đếm phép so sánh, phép ghi, bước xử lý hay thời gian.
2. **Xác định nguồn ngẫu nhiên.** Đầu vào, pivot, lấy mẫu hay lựa chọn nội bộ khác.
3. **Chọn biến điều kiện.** Chọn đại lượng giải thích cấu trúc chi phí, như hạng pivot hoặc loại đầu vào.
4. **Liệt kê các giá trị/trường hợp.** Bảo đảm chúng tạo phân hoạch hoặc phân phối đầy đủ.
5. **Tính xác suất trường hợp.** Không tự giả định đồng đều nếu mô hình không cho phép.
6. **Tính kỳ vọng có điều kiện.** Xác định kích thước bài toán con và chi phí trong từng trường hợp.
7. **Áp dụng kỳ vọng toàn phần.** Lấy tổng có trọng số xác suất.
8. **Dùng tuyến tính của kỳ vọng.** Cộng các thành phần chi phí mà không đòi hỏi độc lập khi không cần.
9. **Giải truy hồi hoặc rút gọn tổng.** Nêu điều kiện đầu và tham số.
10. **Nêu rõ bảo đảm.** Expected theo lựa chọn nội bộ, theo phân phối đầu vào hay worst-case.
11. **Kiểm tra mô hình.** Đơn vị chi phí và giả thiết phân phối phải phù hợp với thuật toán.
12. **Đối chiếu bằng ví dụ nhỏ.** Tính trực tiếp một số trường hợp để kiểm tra trọng số và chỉ số.

## 23. Bài tập tự kiểm tra

### Bài 1

Cho \(\Pr(A)=0.4\), \(\Pr(B)=0.5\), \(\Pr(A\cap B)=0.2\). Tính \(\Pr(A\mid B)\).

**Đáp án:**

\[
\Pr(A\mid B)=\frac{0.2}{0.5}=0.4.
\]

### Bài 2

Một biến cố \(A\) có xác suất 0.25. Chi phí kỳ vọng khi \(A\) xảy ra là 12; khi \(A^c\) xảy ra là 4. Tính chi phí kỳ vọng chung.

**Đáp án:**

\[
\mathbb E[C]=0.25\cdot12+0.75\cdot4=6.
\]

### Bài 3

Một xúc xắc công bằng cho kết quả \(X\). Tính \(\mathbb E[X\mid X>3]\).

**Đáp án:**

\[
\frac{4+5+6}{3}=5.
\]

### Bài 4

Trong Quicksort ngẫu nhiên với \(n\) khóa phân biệt, biến \(K\) là số khóa nhỏ hơn pivot. \(\Pr(K=k)\) bằng bao nhiêu?

**Đáp án:** Pivot có thể là bất kỳ hạng nào với xác suất \(1/n\), nên \(\Pr(K=k)=1/n\) cho \(k=0,\ldots,n-1\).

### Bài 5

Vì sao khi tính expected cost của Quicksort, ta phải cộng theo mọi hạng pivot?

**Đáp án:** Kích thước hai bài toán con phụ thuộc hạng pivot. Kỳ vọng toàn phần yêu cầu lấy trung bình chi phí có điều kiện theo từng hạng với trọng số xác suất của hạng đó.

### Bài 6

Có cần hai chi phí bài toán con của Quicksort độc lập để viết kỳ vọng tổng bằng tổng kỳ vọng không?

**Đáp án:** Không. Tuyến tính của kỳ vọng đúng ngay cả khi các biến phụ thuộc.

### Bài 7

Nếu \(K\) là biến ngẫu nhiên và chi phí bài toán con là \(K^2\), có thể thay \(\mathbb E[K^2]\) bằng \((\mathbb E[K])^2\) không?

**Đáp án:** Không nói chung. Ví dụ tổng quát là \(\mathbb E[K^2]=\operatorname{Var}(K)+(\mathbb E[K])^2\), nên hai giá trị chỉ bằng nhau khi phương sai bằng 0.

## 24. Kết luận

Xác suất có điều kiện mô tả phân phối sau khi đã biết một biến cố xảy ra. Kỳ vọng có điều kiện là chi phí trung bình trong trường hợp đó. Khi các biến cố tạo thành một phân hoạch, công thức kỳ vọng toàn phần ghép các trường hợp thành kỳ vọng chung:

\[
\mathbb E[X]=\sum_i\Pr(A_i)\mathbb E[X\mid A_i].
\]

Trong phân tích thuật toán, ta thường điều kiện hóa theo loại đầu vào, trạng thái hoặc hạng của một lựa chọn ngẫu nhiên. Ví dụ Quicksort cho thấy cách lấy hạng pivot làm biến điều kiện để lập truy hồi kỳ vọng chính xác. Hãy xác định rõ không gian mẫu, bảo đảm các trường hợp tạo phân hoạch, dùng đúng trọng số xác suất và phân biệt kỳ vọng theo đầu vào với kỳ vọng theo ngẫu nhiên nội bộ. Các bước này giúp biến một lập luận xác suất thành một phân tích chi phí có thể kiểm tra và chứng minh.
