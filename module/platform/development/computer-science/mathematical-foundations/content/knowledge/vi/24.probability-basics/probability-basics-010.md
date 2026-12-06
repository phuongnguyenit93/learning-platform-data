# Độc lập giữa hai biến cố và độc lập đồng thời

Trong một hệ thống máy tính, nhiều sự kiện có thể xảy ra trong cùng một lần vận hành: hai máy chủ có thể gặp lỗi, hai gói tin có thể bị mất, hoặc hai lần chọn ngẫu nhiên có thể tạo ra các kết quả cụ thể. Muốn tính xác suất nhiều sự kiện cùng xảy ra, ta cần biết chúng có ảnh hưởng xác suất lẫn nhau hay không. Khái niệm **độc lập giữa các biến cố** cho phép mô tả chính xác trường hợp một biến cố xảy ra không làm thay đổi xác suất của biến cố kia.

Với hai biến cố, ta kiểm tra một đẳng thức tích xác suất. Với ba biến cố trở lên, cần phân biệt **độc lập từng cặp** và **độc lập đồng thời**: kiểm tra từng cặp riêng lẻ chưa đủ để kết luận cả nhóm độc lập. Sự phân biệt này quan trọng trong mô hình xác suất, phân tích thuật toán ngẫu nhiên, hệ thống tin cậy và xử lý dữ liệu.

## 1. Độc lập giữa hai biến cố

Cho hai biến cố \(A\) và \(B\) trong cùng một không gian xác suất. Hai biến cố được gọi là **độc lập** nếu:

\[
\boxed{P(A\cap B)=P(A)P(B)}.
\]

Ý nghĩa: xác suất để cả \(A\) và \(B\) cùng xảy ra bằng tích xác suất riêng của từng biến cố.

Đây là định nghĩa toán học của tính độc lập. Không nên chỉ dựa vào trực giác rằng hai sự kiện “có vẻ không liên quan”; cần kiểm tra mô hình và đẳng thức xác suất.

### 1.1. Độc lập và phụ thuộc

- Nếu \(P(A\cap B)=P(A)P(B)\), hai biến cố độc lập.
- Nếu \(P(A\cap B)\ne P(A)P(B)\), hai biến cố phụ thuộc.

Độc lập là quan hệ đối xứng:

\[
A\text{ độc lập với }B
\iff
B\text{ độc lập với }A.
\]

### 1.2. Ví dụ: hai lần tung đồng xu

Tung hai đồng xu cân đối và ghi nhận theo thứ tự:

\[
\Omega=\{NN,NS,SN,SS\}.
\]

Giả sử bốn kết quả đồng khả năng. Đặt:

- \(A\): lần tung thứ nhất ra ngửa, \(A=\{NN,NS\}\).
- \(B\): lần tung thứ hai ra ngửa, \(B=\{NN,SN\}\).

Ta có:

\[
P(A)=\frac24=\frac12,\qquad
P(B)=\frac24=\frac12.
\]

Giao của hai biến cố:

\[
A\cap B=\{NN\},
\qquad P(A\cap B)=\frac14.
\]

Mặt khác:

\[
P(A)P(B)=\frac12\cdot\frac12=\frac14.
\]

Vì hai giá trị bằng nhau, \(A\) và \(B\) độc lập.

Trực giác ở đây là kết quả của lần tung thứ nhất không làm thay đổi xác suất ngửa của lần tung thứ hai, theo mô hình hai lần tung độc lập.

## 2. Liên hệ với xác suất có điều kiện

Với \(P(B)>0\), xác suất có điều kiện của \(A\) khi biết \(B\) đã xảy ra được định nghĩa:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}.
\]

Nếu \(A\) và \(B\) độc lập:

\[
\begin{aligned}
P(A\mid B)
&=\frac{P(A)P(B)}{P(B)}\\
&=P(A).
\end{aligned}
\]

Vì vậy, khi \(P(B)>0\), hai biến cố độc lập khi và chỉ khi:

\[
\boxed{P(A\mid B)=P(A)}.
\]

Tương tự, nếu \(P(A)>0\):

\[
P(B\mid A)=P(B).
\]

Nói cách khác, biết \(B\) xảy ra không làm thay đổi xác suất của \(A\), và ngược lại.

**Lưu ý:** định nghĩa bằng tích \(P(A\cap B)=P(A)P(B)\) vẫn có nghĩa khi một biến cố có xác suất 0. Trong trường hợp \(P(B)=0\), biểu thức \(P(A\mid B)\) theo công thức trên không được xác định, nên không dùng đẳng thức xác suất có điều kiện để định nghĩa độc lập.

## 3. Ví dụ: hai phép thử độc lập trên hai xúc xắc

Tung hai xúc xắc cân đối độc lập. Mỗi kết quả là một cặp có thứ tự:

\[
\Omega=\{(i,j)\mid i,j\in\{1,2,3,4,5,6\}\}.
\]

Có 36 kết quả đồng khả năng.

Đặt:

- \(A\): xúc xắc thứ nhất ra số chẵn.
- \(B\): xúc xắc thứ hai ra số lớn hơn 4.

Ta có:

\[
P(A)=\frac36=\frac12,
\qquad
P(B)=\frac26=\frac13.
\]

Để cả hai biến cố xảy ra, xúc xắc thứ nhất có 3 lựa chọn chẵn và xúc xắc thứ hai có 2 lựa chọn là 5 hoặc 6. Có \(3\cdot2=6\) kết quả thuận lợi:

\[
P(A\cap B)=\frac6{36}=\frac16.
\]

Tích xác suất riêng:

\[
P(A)P(B)=\frac12\cdot\frac13=\frac16.
\]

Vậy \(A\) và \(B\) độc lập.

## 4. Ví dụ: hai biến cố phụ thuộc

Chỉ tung một xúc xắc cân đối. Đặt:

- \(A\): ra số chẵn, \(A=\{2,4,6\}\).
- \(B\): ra số lớn hơn 3, \(B=\{4,5,6\}\).

Khi đó:

\[
P(A)=\frac12,\qquad P(B)=\frac12.
\]

Giao:

\[
A\cap B=\{4,6\}
\Rightarrow P(A\cap B)=\frac26=\frac13.
\]

Trong khi:

\[
P(A)P(B)=\frac12\cdot\frac12=\frac14.
\]

Vì:

\[
\frac13\ne\frac14,
\]

hai biến cố phụ thuộc. Biết kết quả là số lớn hơn 3 làm thay đổi xác suất kết quả là số chẵn.

## 5. Độc lập và biến cố đối

Nếu \(A\) và \(B\) độc lập, các biến cố đối của chúng cũng có những quan hệ độc lập tương ứng.

Trước hết:

\[
P(A^c)=1-P(A),\qquad P(B^c)=1-P(B).
\]

Ta có:

\[
\begin{aligned}
P(A^c\cap B)
&=P(B)-P(A\cap B)\\
&=P(B)-P(A)P(B)\\
&=(1-P(A))P(B)\\
&=P(A^c)P(B).
\end{aligned}
\]

Vậy \(A^c\) độc lập với \(B\). Tương tự, \(A\) độc lập với \(B^c\).

Cuối cùng:

\[
\begin{aligned}
P(A^c\cap B^c)
&=1-P(A\cup B)\\
&=1-P(A)-P(B)+P(A)P(B)\\
&=(1-P(A))(1-P(B))\\
&=P(A^c)P(B^c).
\end{aligned}
\]

Do đó:

\[
\boxed{
A\perp B
\Rightarrow
A^c\perp B,\quad
A\perp B^c,\quad
A^c\perp B^c.
}
\]

Ký hiệu \(A\perp B\) ở đây có nghĩa \(A\) và \(B\) độc lập.

## 6. Độc lập đồng thời của nhiều biến cố

Với ba biến cố \(A,B,C\), độc lập đồng thời yêu cầu:

\[
P(A\cap B)=P(A)P(B),
\]

\[
P(A\cap C)=P(A)P(C),
\]

\[
P(B\cap C)=P(B)P(C),
\]

và thêm điều kiện:

\[
\boxed{
P(A\cap B\cap C)=P(A)P(B)P(C).
}
\]

Điều kiện cuối là thiết yếu. Ba biến cố độc lập đồng thời khi mọi giao của một tập con các biến cố đều có xác suất bằng tích xác suất riêng tương ứng.

Với \(n\) biến cố \(A_1,\ldots,A_n\), chúng **độc lập đồng thời** (mutually independent) nếu với mọi tập chỉ số không rỗng \(I\subseteq\{1,\ldots,n\}\):

\[
\boxed{
P\left(\bigcap_{i\in I}A_i\right)
=\prod_{i\in I}P(A_i).
}
\]

Vì vậy, để kiểm tra độc lập đồng thời của \(n\) biến cố, cần xét các giao của mọi tập con không rỗng, không chỉ các giao từng cặp.

### 6.1. Độc lập từng cặp

Một họ biến cố \(A_1,\ldots,A_n\) được gọi là **độc lập từng cặp** (pairwise independent) nếu mọi cặp khác nhau đều độc lập:

\[
P(A_i\cap A_j)=P(A_i)P(A_j)
\qquad(i\ne j).
\]

Độc lập đồng thời kéo theo độc lập từng cặp, vì các tập chỉ số có hai phần tử là một phần trong các tập con cần kiểm tra.

Chiều ngược lại nói chung không đúng: một nhóm biến cố có thể độc lập từng cặp nhưng không độc lập đồng thời.

## 7. Ví dụ ba biến cố độc lập từng cặp nhưng không độc lập đồng thời

Xét không gian mẫu gồm bốn cặp bit:

\[
\Omega=\{00,01,10,11\},
\]

với mỗi kết quả có xác suất \(1/4\). Có thể hiểu hai bit là kết quả của hai lần tung đồng xu cân đối độc lập.

Định nghĩa ba biến cố:

- \(A\): bit thứ nhất bằng 1, \(A=\{10,11\}\).
- \(B\): bit thứ hai bằng 1, \(B=\{01,11\}\).
- \(C\): hai bit bằng nhau, \(C=\{00,11\}\).

Mỗi biến cố có xác suất:

\[
P(A)=P(B)=P(C)=\frac12.
\]

### 7.1. Kiểm tra từng cặp

Ta có:

\[
A\cap B=\{11\}
\Rightarrow P(A\cap B)=\frac14
=P(A)P(B).
\]

Tương tự:

\[
A\cap C=\{11\}
\Rightarrow P(A\cap C)=\frac14
=P(A)P(C),
\]

và:

\[
B\cap C=\{11\}
\Rightarrow P(B\cap C)=\frac14
=P(B)P(C).
\]

Vậy ba cặp đều độc lập. Ba biến cố độc lập từng cặp.

### 7.2. Kiểm tra giao của cả ba

Giao của cả ba là:

\[
A\cap B\cap C=\{11\}.
\]

Do đó:

\[
P(A\cap B\cap C)=\frac14.
\]

Nhưng tích xác suất riêng là:

\[
P(A)P(B)P(C)
=\frac12\cdot\frac12\cdot\frac12
=\frac18.
\]

Ta có:

\[
\frac14\ne\frac18.
\]

Vậy ba biến cố không độc lập đồng thời, dù độc lập từng cặp.

Ví dụ này chứng minh rằng kiểm tra mọi cặp chỉ đủ để kết luận độc lập từng cặp. Muốn kết luận độc lập đồng thời, phải kiểm tra thêm các giao của ba biến cố trở lên.

## 8. Độc lập đồng thời và các biến cố đối

Nếu \(A_1,\ldots,A_n\) độc lập đồng thời, ta có thể thay bất kỳ một số biến cố bằng biến cố đối của chúng mà vẫn thu được một họ độc lập đồng thời.

Chẳng hạn với ba biến cố độc lập đồng thời:

\[
A_1^c,\ A_2,\ A_3^c
\]

cũng độc lập đồng thời.

Kết quả này được suy ra bằng cách khai triển các giao có biến cố đối thành hiệu hoặc hợp của các giao ban đầu, rồi dùng các đẳng thức xác suất. Tính chất hữu ích khi một bài toán mô tả “không xảy ra” một số sự kiện, ví dụ không có máy chủ nào bị lỗi hoặc không có gói tin nào bị mất.

Đặc biệt, nếu \(A_1,\ldots,A_n\) độc lập đồng thời thì:

\[
P\left(\bigcap_{i=1}^{n}A_i^c\right)
=\prod_{i=1}^{n}(1-P(A_i)).
\]

Đây là xác suất không biến cố nào trong nhóm xảy ra.

## 9. Tính xác suất nhiều biến cố độc lập cùng xảy ra

Nếu \(A_1,\ldots,A_n\) độc lập đồng thời:

\[
\boxed{
P(A_1\cap A_2\cap\cdots\cap A_n)
=\prod_{i=1}^{n}P(A_i).
}
\]

Ví dụ, giả sử ba lần gửi gói tin độc lập và xác suất một gói bị mất là \(p=0.02\). Xác suất cả ba gói đều bị mất:

\[
P(L_1\cap L_2\cap L_3)
=0.02^3=0.000008.
\]

Xác suất cả ba gói đều được nhận là:

\[
(1-0.02)^3=0.98^3=0.941192.
\]

Các phép nhân này chỉ đúng khi giả thiết độc lập giữa các lần gửi phù hợp với mô hình. Nếu các lần gửi chịu chung một nguyên nhân gây lỗi, chẳng hạn cùng mất kết nối, chúng có thể phụ thuộc.

## 10. Độc lập của các phép thử lặp lại

Trong mô hình các phép thử Bernoulli độc lập, mỗi lần thử có hai kết quả: thành công hoặc thất bại. Nếu xác suất thành công ở mỗi lần là \(p\), xác suất thất bại là \(1-p\).

Với \(n\) phép thử độc lập:

- Xác suất một chuỗi cụ thể gồm \(k\) lần thành công và \(n-k\) lần thất bại là:
  \[
  p^k(1-p)^{n-k}.
  \]
- Có \(\binom nk\) cách chọn vị trí của \(k\) lần thành công.
- Xác suất có đúng \(k\) lần thành công là:
  \[
  \boxed{
  P(X=k)=\binom nkp^k(1-p)^{n-k}.
  }
  \]

Đây là phân phối nhị thức. Công thức dựa trên hai giả thiết: các lần thử độc lập và xác suất thành công \(p\) không đổi qua các lần thử.

## 11. Phân biệt độc lập và xung khắc

Hai khái niệm này thường bị nhầm:

- **Xung khắc:** hai biến cố không thể cùng xảy ra, \(A\cap B=\varnothing\).
- **Độc lập:** xác suất giao bằng tích xác suất riêng, \(P(A\cap B)=P(A)P(B)\).

Nếu hai biến cố xung khắc và đều có xác suất dương, chúng không thể độc lập, vì:

\[
P(A\cap B)=0
\]

nhưng:

\[
P(A)P(B)>0.
\]

Nếu một trong hai biến cố có xác suất 0, chúng có thể vừa xung khắc vừa độc lập theo định nghĩa tích.

Ví dụ khi tung một xúc xắc:

- \(A\): ra số chẵn.
- \(B\): ra số lẻ.

Hai biến cố xung khắc vì không có kết quả nào vừa chẵn vừa lẻ. Chúng không độc lập vì mỗi biến cố có xác suất \(1/2\), nhưng xác suất giao bằng 0 chứ không phải \(1/4\).

## 12. Ứng dụng trong khoa học máy tính

### 12.1. Độ tin cậy của hệ thống

Giả sử một hệ thống gồm ba thành phần mắc nối tiếp và hệ thống chỉ hoạt động nếu cả ba thành phần đều hoạt động. Gọi \(A_i\) là biến cố thành phần \(i\) hoạt động. Nếu các thành phần độc lập:

\[
P(\text{hệ thống hoạt động})
=P(A_1)P(A_2)P(A_3).
\]

Nếu mỗi thành phần có xác suất hoạt động \(0.99\), độ tin cậy của hệ thống là:

\[
0.99^3=0.970299.
\]

Nếu các thành phần có lỗi chung do cùng nguồn điện hoặc cùng môi trường, giả thiết độc lập có thể không đúng; khi đó phải mô hình hóa nguyên nhân chung.

### 12.2. Thuật toán ngẫu nhiên

Một thuật toán có thể thực hiện nhiều lần chọn ngẫu nhiên. Nếu các lựa chọn độc lập theo thiết kế, ta có thể nhân xác suất để tính khả năng một chuỗi lựa chọn cụ thể xuất hiện hoặc tính xác suất một biến cố kết hợp.

Ví dụ, nếu mỗi lần thử độc lập có xác suất thành công \(p\), xác suất cả \(r\) lần đều thành công là \(p^r\). Nếu thuật toán tái sử dụng trạng thái hoặc bộ sinh số ngẫu nhiên có phụ thuộc, cần kiểm tra mô hình trước khi áp dụng phép nhân.

### 12.3. Lấy mẫu và dữ liệu

Khi lấy mẫu có hoàn lại từ một phân phối cố định, các lần lấy mẫu thường được mô hình hóa là độc lập. Nếu lấy mẫu không hoàn lại từ một tập hữu hạn, các kết quả thường phụ thuộc vì mỗi lần lấy làm thay đổi tập còn lại.

Ví dụ, chọn hai phần tử từ tập 4 phần tử khác nhau:

- Có hoàn lại: lần chọn thứ hai vẫn có cùng tập lựa chọn và có thể độc lập nếu cơ chế chọn độc lập.
- Không hoàn lại: phần tử đã chọn ở lần đầu không còn trong tập, nên kết quả lần hai phụ thuộc lần đầu.

### 12.4. Kiểm thử xác suất

Nếu mỗi lần chạy kiểm thử độc lập có xác suất phát hiện một lỗi là \(p\), xác suất không phát hiện lỗi sau \(n\) lần là:

\[
(1-p)^n.
\]

Vì vậy xác suất phát hiện lỗi ít nhất một lần là:

\[
\boxed{1-(1-p)^n}.
\]

Kết luận này dựa trên giả thiết mỗi lần chạy có cùng xác suất phát hiện và độc lập. Nếu tất cả lần chạy dùng cùng một dữ liệu hoặc cùng trạng thái lỗi, chúng có thể không độc lập.

## 13. Quy trình kiểm tra tính độc lập

Khi cần xác định hai hay nhiều biến cố độc lập, hãy:

1. Xác định rõ không gian mẫu và mô hình xác suất.
2. Viết từng biến cố dưới dạng tập kết quả hoặc điều kiện.
3. Tính xác suất riêng của từng biến cố.
4. Tính xác suất giao cần xét.
5. So sánh xác suất giao với tích xác suất riêng.
6. Với nhiều biến cố, phân biệt mục tiêu là độc lập từng cặp hay độc lập đồng thời.
7. Kiểm tra giả thiết mô hình, đặc biệt khi dùng độc lập của các lần thử lặp lại.

Với \(n\) biến cố, nếu chỉ kiểm tra các cặp thì kết luận tối đa là độc lập từng cặp. Không được bỏ qua các giao của ba biến cố trở lên khi bài toán yêu cầu độc lập đồng thời.

## 14. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Cho rằng hai sự kiện không liên quan về lời nói thì chắc chắn độc lập | Độc lập là điều kiện xác suất, không chỉ là nhận xét ngữ nghĩa | Kiểm tra \(P(A\cap B)=P(A)P(B)\) |
| Nhầm độc lập với xung khắc | Xung khắc có giao rỗng; độc lập có giao theo tích xác suất | Viết rõ hai định nghĩa |
| Chỉ kiểm tra từng cặp rồi kết luận độc lập đồng thời | Độc lập từng cặp không kéo theo độc lập đồng thời | Kiểm tra mọi giao của tập con |
| Nhân xác suất các biến cố phụ thuộc | Công thức tích chỉ đúng khi có độc lập tương ứng | Tính giao hoặc dùng xác suất có điều kiện |
| Dùng xác suất có điều kiện khi điều kiện có xác suất 0 | Phép chia cho \(P(B)\) không xác định | Dùng định nghĩa tích cho độc lập |
| Cho rằng các lần lấy mẫu luôn độc lập | Lấy mẫu không hoàn lại thường tạo phụ thuộc | Xác định cơ chế lấy mẫu |
| Bỏ qua nguyên nhân lỗi chung trong hệ thống | Các thành phần có thể cùng chịu một yếu tố | Mô hình hóa sự phụ thuộc hoặc biến cố chung |
| Dùng công thức nhị thức mà không kiểm tra giả thiết | Cần các phép thử độc lập và xác suất thành công không đổi | Kiểm tra cả hai điều kiện |

## 15. Bài tập tự kiểm tra

**Câu 1.** Phát biểu định nghĩa độc lập của hai biến cố \(A,B\).

**Câu 2.** Hai biến cố có \(P(A)=0.4\), \(P(B)=0.5\) và \(P(A\cap B)=0.2\). Chúng có độc lập không?

**Câu 3.** Tung hai xúc xắc độc lập. Biến cố \(A\) là xúc xắc thứ nhất ra số chẵn; \(B\) là xúc xắc thứ hai ra số lớn hơn 4. Tính \(P(A\cap B)\) và kiểm tra độc lập.

**Câu 4.** Nếu \(A,B\) độc lập, chứng minh \(A^c\) và \(B\) độc lập.

**Câu 5.** Nêu khác biệt giữa độc lập từng cặp và độc lập đồng thời.

**Câu 6.** Trong ví dụ ba bit ở bài học, vì sao \(A,B,C\) độc lập từng cặp nhưng không độc lập đồng thời?

**Câu 7.** Hai biến cố xung khắc có xác suất dương có thể độc lập không? Giải thích.

**Câu 8.** Nếu mỗi lần kiểm thử độc lập có xác suất phát hiện lỗi \(p=0.1\), xác suất phát hiện ít nhất một lần sau 3 lần kiểm thử là bao nhiêu?

### Gợi ý đáp án

1. \(A,B\) độc lập khi \(P(A\cap B)=P(A)P(B)\).
2. Có, vì \(0.2=0.4\cdot0.5\).
3. \(P(A)=1/2\), \(P(B)=1/3\), \(P(A\cap B)=1/6=(1/2)(1/3)\), nên độc lập.
4. \(P(A^c\cap B)=P(B)-P(A\cap B)=P(B)(1-P(A))=P(A^c)P(B)\).
5. Độc lập từng cặp chỉ kiểm tra mọi cặp; độc lập đồng thời kiểm tra giao của mọi tập con không rỗng.
6. Mỗi cặp có xác suất giao \(1/4\), bằng tích \(1/2\cdot1/2\); nhưng giao cả ba có xác suất \(1/4\), khác tích riêng \(1/8\).
7. Không. Giao bằng 0 nhưng tích xác suất riêng dương, nên đẳng thức độc lập không thỏa.
8. \(1-(1-0.1)^3=1-0.9^3=0.271\).

## Kết luận

Hai biến cố độc lập khi xác suất giao bằng tích xác suất riêng. Với nhiều biến cố, độc lập đồng thời yêu cầu đẳng thức tích đúng cho giao của mọi tập con không rỗng; độc lập từng cặp chỉ kiểm tra các cặp và không đủ để suy ra độc lập đồng thời. Độc lập cho phép nhân xác suất trong các mô hình phù hợp, nhưng cần kiểm tra giả thiết, đặc biệt với lấy mẫu không hoàn lại, lỗi chung và các lần thử dùng chung trạng thái. Phân biệt đúng độc lập, độc lập từng cặp và xung khắc giúp xây dựng mô hình xác suất chính xác trong khoa học máy tính.
