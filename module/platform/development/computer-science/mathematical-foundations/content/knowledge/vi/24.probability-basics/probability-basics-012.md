# Cận hợp và đánh giá xác suất của nhiều sự kiện

Trong một hệ thống có nhiều điều kiện có thể gây lỗi, ta thường quan tâm xác suất **ít nhất một sự kiện xảy ra**. Ví dụ, một gói dữ liệu có thể bị mất trên một trong nhiều liên kết, một thuật toán ngẫu nhiên có thể mắc lỗi ở một trong nhiều phép thử, hoặc ít nhất hai người trong nhóm có cùng ngày sinh. Việc tính chính xác xác suất hợp của nhiều sự kiện đôi khi đòi hỏi biết rất rõ các phần giao giữa chúng.

**Cận hợp** (union bound) cho phép đánh giá xác suất ít nhất một sự kiện xảy ra chỉ từ xác suất của từng sự kiện. Điểm mạnh của cận này là không cần giả sử các sự kiện độc lập. Khi có thêm thông tin về phần giao hoặc tính độc lập, ta có thể dùng các công thức chặt hơn.

Bài học thuộc chương **Xác suất cơ sở** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Biểu diễn sự kiện “ít nhất một điều xảy ra” bằng hợp các sự kiện.
- Dùng công thức cộng cho hai sự kiện và xác định phần giao bị đếm lặp.
- Phát biểu, chứng minh và áp dụng cận hợp cho hữu hạn hoặc đếm được nhiều sự kiện.
- Tìm cận dưới đơn giản từ xác suất của từng sự kiện.
- Dùng các số hạng giao để cải thiện cận bằng bất đẳng thức Bonferroni.
- Tính xác suất hợp chính xác khi các sự kiện độc lập.
- Phân biệt độc lập từng cặp với độc lập đồng thời.
- Đánh giá xác suất lỗi trong thuật toán, mạng và các hệ thống có nhiều điều kiện rủi ro.

## 1. Hợp của nhiều sự kiện

Trong một không gian xác suất \((\Omega,\mathcal{F},P)\), một **sự kiện** là một tập con của không gian mẫu \(\Omega\). Với các sự kiện \(A_1,A_2,\ldots,A_n\), hợp của chúng là:

\[
A_1\cup A_2\cup\cdots\cup A_n.
\]

Hợp xảy ra khi **ít nhất một** trong các sự kiện xảy ra. Vì vậy:

\[
P(A_1\cup\cdots\cup A_n)
\]

là xác suất có ít nhất một sự kiện trong danh sách xảy ra.

Các cách diễn đạt tương đương:

- Ít nhất một yêu cầu thất bại.
- Có một hoặc nhiều liên kết bị gián đoạn.
- Có ít nhất một phép thử cho kết quả lỗi.
- Một trong các điều kiện cảnh báo được kích hoạt.

Sự kiện đối của hợp là không sự kiện nào xảy ra:

\[
(A_1\cup\cdots\cup A_n)^c
=A_1^c\cap\cdots\cap A_n^c.
\]

Do đó:

\[
P(A_1\cup\cdots\cup A_n)
=1-P(A_1^c\cap\cdots\cap A_n^c).
\]

Công thức phần bù đặc biệt hữu ích khi các sự kiện “không xảy ra” dễ phân tích hơn.

### 1.1. Phân biệt “ít nhất một” và “tất cả”

- “Ít nhất một sự kiện xảy ra” tương ứng với **hợp**.
- “Tất cả sự kiện đều xảy ra” tương ứng với **giao**.
- “Không sự kiện nào xảy ra” tương ứng với **giao các phần bù**.

Ví dụ, nếu \(A_i\) là sự kiện liên kết thứ \(i\) bị lỗi, thì:

\[
A_1\cup A_2\cup A_3
\]

mô tả có ít nhất một liên kết lỗi, còn:

\[
A_1\cap A_2\cap A_3
\]

mô tả cả ba liên kết đều lỗi.

Không được nhầm hợp với giao khi chuyển một câu mô tả bằng lời thành ký hiệu.

## 2. Công thức cộng cho hai sự kiện

Với hai sự kiện \(A,B\), công thức cộng xác suất là:

\[
\boxed{
P(A\cup B)=P(A)+P(B)-P(A\cap B).
}
\]

Nếu chỉ cộng \(P(A)+P(B)\), phần giao \(A\cap B\) bị tính hai lần: một lần trong \(P(A)\), một lần trong \(P(B)\). Vì vậy phải trừ phần giao đúng một lần.

### 2.1. Ví dụ

Giả sử:

\[
P(A)=0.30,\qquad P(B)=0.40,
\]

và:

\[
P(A\cap B)=0.10.
\]

Khi đó:

\[
P(A\cup B)=0.30+0.40-0.10=0.60.
\]

Xác suất ít nhất một trong hai sự kiện xảy ra là 0.60.

Nếu bỏ qua phần giao, ta nhận 0.70, lớn hơn giá trị chính xác vì phần giao đã bị đếm hai lần.

### 2.2. Trường hợp hai sự kiện rời nhau

Hai sự kiện rời nhau nếu:

\[
A\cap B=\varnothing.
\]

Khi đó \(P(A\cap B)=0\), nên:

\[
P(A\cup B)=P(A)+P(B).
\]

Chỉ trong trường hợp rời nhau mới có thể cộng trực tiếp mà không cần trừ phần giao.

### 2.3. Cận hợp cho hai sự kiện

Vì \(P(A\cap B)\geq0\), công thức cộng suy ra:

\[
\boxed{P(A\cup B)\leq P(A)+P(B).}
\]

Mặt khác, hợp chứa cả \(A\) lẫn \(B\), nên:

\[
P(A\cup B)\geq P(A),\qquad
P(A\cup B)\geq P(B).
\]

Kết hợp:

\[
\boxed{
\max(P(A),P(B))
\leq P(A\cup B)
\leq \min(1,P(A)+P(B)).
}
\]

Đây là dạng cận đơn giản nhất của xác suất hợp.

## 3. Cận hợp (Union Bound)

Với hữu hạn sự kiện \(A_1,\ldots,A_n\), **cận hợp** phát biểu:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\leq\sum_{i=1}^{n}P(A_i).
}
\]

Vì xác suất không vượt quá 1, ta cũng có thể viết:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\leq
\min\left(1,\sum_{i=1}^{n}P(A_i)\right).
}
\]

Cận hợp không yêu cầu các sự kiện độc lập, đôi một rời nhau hay có cùng xác suất. Chỉ cần chúng là các sự kiện trong cùng không gian xác suất.

### 3.1. Chứng minh bằng cách chia thành các phần rời nhau

Đặt:

\[
B_1=A_1,
\]

và với \(i\geq2\):

\[
B_i=A_i\setminus\bigcup_{j=1}^{i-1}A_j.
\]

Mỗi \(B_i\) là phần của \(A_i\) chưa xuất hiện trong các sự kiện trước đó.

Các sự kiện \(B_1,\ldots,B_n\) đôi một rời nhau và:

\[
\bigcup_{i=1}^{n}B_i
=
\bigcup_{i=1}^{n}A_i.
\]

Do các \(B_i\) rời nhau:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
=\sum_{i=1}^{n}P(B_i).
\]

Mặt khác, \(B_i\subseteq A_i\), nên:

\[
P(B_i)\leq P(A_i).
\]

Cộng các bất đẳng thức:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
=\sum_{i=1}^{n}P(B_i)
\leq\sum_{i=1}^{n}P(A_i).
\]

Đó là điều cần chứng minh.

### 3.2. Chứng minh bằng biến chỉ báo

Với mỗi sự kiện \(A_i\), định nghĩa biến chỉ báo:

\[
\mathbf{1}_{A_i}=
\begin{cases}
1,&\text{nếu }A_i\text{ xảy ra},\\
0,&\text{nếu }A_i\text{ không xảy ra}.
\end{cases}
\]

Nếu ít nhất một sự kiện xảy ra, tổng các biến chỉ báo ít nhất bằng 1. Nếu không sự kiện nào xảy ra, tổng bằng 0. Vì vậy, với mọi kết quả trong không gian mẫu:

\[
\mathbf{1}_{\cup_i A_i}
\leq
\sum_{i=1}^{n}\mathbf{1}_{A_i}.
\]

Lấy kỳ vọng hai vế và dùng tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
P\left(\bigcup_{i=1}^{n}A_i\right)
&=E[\mathbf{1}_{\cup_i A_i}]\\
&\leq E\left[\sum_{i=1}^{n}\mathbf{1}_{A_i}\right]\\
&=\sum_{i=1}^{n}E[\mathbf{1}_{A_i}]\\
&=\sum_{i=1}^{n}P(A_i).
\end{aligned}
\]

Cách chứng minh này liên hệ trực tiếp cận hợp với phương pháp biến chỉ báo thường dùng trong phân tích thuật toán xác suất.

### 3.3. Cận hợp cho vô hạn sự kiện đếm được

Với dãy sự kiện \(A_1,A_2,\ldots\), tính dưới cộng của xác suất cho:

\[
\boxed{
P\left(\bigcup_{i=1}^{\infty}A_i\right)
\leq
\sum_{i=1}^{\infty}P(A_i).
}
\]

Nếu tổng bên phải hữu hạn, đây là một cận có thể cung cấp thông tin. Nếu tổng lớn hơn hoặc bằng 1, cận vẫn đúng nhưng có thể không hữu ích hơn giới hạn cơ bản \(P(\cdot)\leq1\).

Cận hợp hữu hạn và đếm được đều không đòi hỏi độc lập.

## 4. Cận dưới đơn giản của xác suất hợp

Vì:

\[
A_i\subseteq\bigcup_{j=1}^{n}A_j,
\]

nên:

\[
P(A_i)\leq P\left(\bigcup_{j=1}^{n}A_j\right)
\]

với mọi \(i\). Suy ra:

\[
\boxed{
\max_{1\leq i\leq n}P(A_i)
\leq
P\left(\bigcup_{i=1}^{n}A_i\right).
}
\]

Kết hợp cận dưới này với cận hợp:

\[
\boxed{
\max_i P(A_i)
\leq
P\left(\bigcup_i A_i\right)
\leq
\min\left(1,\sum_iP(A_i)\right).
}
\]

Đây là khoảng đánh giá chỉ cần xác suất của từng sự kiện.

### 4.1. Ví dụ

Cho ba sự kiện có xác suất:

\[
P(A_1)=0.10,\quad
P(A_2)=0.25,\quad
P(A_3)=0.15.
\]

Không biết các phần giao, ta vẫn kết luận:

\[
0.25
\leq
P(A_1\cup A_2\cup A_3)
\leq0.50.
\]

Nếu cần một cận trên an toàn, 0.50 là kết quả hợp lệ. Nếu cần một cận dưới, 0.25 là kết quả hợp lệ.

Không thể suy ra xác suất hợp chính xác chỉ từ ba xác suất riêng lẻ, bởi các sự kiện có thể chồng lấn theo nhiều cách khác nhau.

## 5. Khi nào cận hợp chặt?

Cận hợp trở thành đẳng thức nếu các sự kiện đôi một rời nhau:

\[
A_i\cap A_j=\varnothing
\quad\text{với mọi }i\ne j.
\]

Khi đó:

\[
P\left(\bigcup_iA_i\right)=\sum_iP(A_i).
\]

Nếu các sự kiện chồng lấn, tổng xác suất riêng có thể đếm một kết quả nhiều lần và cận thường rộng hơn xác suất hợp thực tế.

### 5.1. Ví dụ sự kiện chồng lấn

Giả sử:

\[
P(A)=0.30,\quad P(B)=0.40,\quad P(A\cap B)=0.25.
\]

Khi đó:

\[
P(A\cup B)=0.30+0.40-0.25=0.45.
\]

Cận hợp chỉ cho:

\[
P(A\cup B)\leq0.70.
\]

Cận 0.70 vẫn đúng, nhưng khá lỏng vì hai sự kiện có phần giao lớn.

### 5.2. Cận có thể vượt 1

Nếu tổng các xác suất riêng là 1.4, cận hợp viết trực tiếp cho kết quả:

\[
P(\cup_iA_i)\leq1.4.
\]

Điều này đúng nhưng không hữu ích, vì xác suất vốn không vượt 1. Ta nên dùng:

\[
P(\cup_iA_i)\leq\min(1,1.4)=1.
\]

Một cận lớn hơn 1 không phải là xác suất; đó chỉ là một bất đẳng thức đúng nhưng yếu.

## 6. Cải thiện cận bằng phần giao: Bonferroni

Khi biết xác suất giao của các cặp sự kiện, có thể cải thiện cận hợp.

Với hữu hạn sự kiện \(A_1,\ldots,A_n\), bất đẳng thức Bonferroni bậc đầu cho:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\geq
\sum_{i=1}^{n}P(A_i)
-
\sum_{1\leq i<j\leq n}P(A_i\cap A_j).
}
\]

Kết hợp với cận hợp:

\[
\sum_iP(A_i)-\sum_{i<j}P(A_i\cap A_j)
\leq P(\cup_iA_i)
\leq\sum_iP(A_i).
\]

Có thể lấy cận dưới tối đa với 0 vì xác suất không âm.

### 6.1. Vì sao có cận dưới này?

Với mỗi kết quả \(\omega\), gọi \(r\) là số sự kiện \(A_i\) xảy ra tại kết quả đó.

- Nếu \(r=0\), cả hai vế chỉ báo đều bằng 0.
- Nếu \(r\geq1\), tổng chỉ báo của các sự kiện đơn là \(r\).
- Tổng chỉ báo của các giao đôi là \(\binom r2\).

Ta có:

\[
\mathbf{1}_{\cup_iA_i}
\geq
\sum_i\mathbf{1}_{A_i}
-
\sum_{i<j}\mathbf{1}_{A_i\cap A_j},
\]

vì với \(r\geq1\):

\[
1\geq r-\binom r2.
\]

Lấy kỳ vọng hai vế, ta thu được bất đẳng thức Bonferroni.

### 6.2. Ví dụ với ba sự kiện

Giả sử:

\[
\begin{aligned}
P(A_1)&=0.30,\\
P(A_2)&=0.40,\\
P(A_3)&=0.20,
\end{aligned}
\]

và:

\[
\begin{aligned}
P(A_1\cap A_2)&=0.10,\\
P(A_1\cap A_3)&=0.05,\\
P(A_2\cap A_3)&=0.08.
\end{aligned}
\]

Cận hợp:

\[
P(A_1\cup A_2\cup A_3)\leq0.90.
\]

Cận Bonferroni:

\[
\begin{aligned}
P(A_1\cup A_2\cup A_3)
&\geq0.30+0.40+0.20\\
&\quad-0.10-0.05-0.08\\
&=0.67.
\end{aligned}
\]

Vì vậy:

\[
0.67\leq P(A_1\cup A_2\cup A_3)\leq0.90.
\]

Khoảng này có thể hẹp hơn khoảng thu được khi chỉ biết xác suất riêng.

### 6.3. Công thức bao hàm – loại trừ đầy đủ

Với ba sự kiện:

\[
\begin{aligned}
P(A\cup B\cup C)
&=P(A)+P(B)+P(C)\\
&\quad-P(A\cap B)-P(A\cap C)-P(B\cap C)\\
&\quad+P(A\cap B\cap C).
\end{aligned}
\]

Với \(n\) sự kiện, công thức tổng quát cộng xác suất các sự kiện đơn, trừ tổng các giao đôi, cộng tổng các giao ba, rồi tiếp tục đổi dấu luân phiên cho đến giao của cả \(n\) sự kiện.

Công thức đầy đủ cho giá trị chính xác nhưng cần nhiều thông tin về giao của các nhóm sự kiện. Bonferroni dùng một số tầng đầu để tạo cận khi chưa biết tất cả các giao.

## 7. Trường hợp các sự kiện độc lập

Cận hợp không yêu cầu độc lập. Tuy nhiên, nếu các sự kiện **độc lập đồng thời**, ta có thể tính chính xác xác suất hợp thông qua phần bù.

Nếu \(A_1,\ldots,A_n\) độc lập đồng thời, các phần bù \(A_1^c,\ldots,A_n^c\) cũng độc lập đồng thời. Do đó:

\[
P\left(\bigcap_{i=1}^{n}A_i^c\right)
=
\prod_{i=1}^{n}P(A_i^c)
=
\prod_{i=1}^{n}(1-P(A_i)).
\]

Suy ra:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
=
1-\prod_{i=1}^{n}(1-P(A_i)).
}
\]

### 7.1. Ví dụ

Ba cảm biến hoạt động độc lập. Xác suất mỗi cảm biến báo lỗi lần lượt là:

\[
0.02,\quad0.03,\quad0.04.
\]

Xác suất ít nhất một cảm biến báo lỗi là:

\[
\begin{aligned}
P(A_1\cup A_2\cup A_3)
&=1-(1-0.02)(1-0.03)(1-0.04)\\
&=1-(0.98)(0.97)(0.96)\\
&=1-0.912576\\
&=0.087424.
\end{aligned}
\]

Cận hợp cho:

\[
P(A_1\cup A_2\cup A_3)
\leq0.02+0.03+0.04=0.09.
\]

Cận hợp hơi lớn hơn giá trị chính xác nhưng không cần dùng giả định độc lập.

### 7.2. Khi xác suất các sự kiện bằng nhau

Nếu \(n\) sự kiện độc lập đồng thời và mỗi sự kiện có xác suất \(p\), thì:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
=1-(1-p)^n.
\]

Cận hợp cho:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)\leq\min(1,np).
\]

Khi \(p\) nhỏ và \(np\) cũng nhỏ, biểu thức \(1-(1-p)^n\) thường gần \(np\). Đây là lý do cận hợp thường cho ước lượng tốt khi xác suất từng sự kiện nhỏ.

### 7.3. Không được suy ra độc lập từ độc lập từng cặp

Với ba sự kiện trở lên, độc lập từng cặp không nhất thiết kéo theo độc lập đồng thời.

Ví dụ, xét hai bit công bằng độc lập \(X,Y\). Đặt:

- \(A\): bit \(X=0\).
- \(B\): bit \(Y=0\).
- \(C\): hai bit bằng nhau.

Mỗi sự kiện có xác suất \(1/2\). Mỗi giao đôi có xác suất \(1/4\), nên các sự kiện độc lập từng cặp. Nhưng:

\[
P(A\cap B\cap C)=\frac14
\]

khác:

\[
P(A)P(B)P(C)=\frac18.
\]

Vì vậy ba sự kiện không độc lập đồng thời. Không thể dùng công thức tích phần bù cho nhiều sự kiện chỉ vì đã kiểm tra độc lập từng cặp.

## 8. Ví dụ ứng dụng: xác suất trùng ngày sinh

Giả sử có \(n\) người, ngày sinh của mỗi người độc lập và phân bố đều trên 365 ngày, bỏ qua năm nhuận. Ta muốn đánh giá xác suất có ít nhất hai người trùng ngày sinh.

Với mỗi cặp người \(i,j\), định nghĩa sự kiện:

\[
A_{ij}=\{\text{người }i\text{ và }j\text{ có cùng ngày sinh}\}.
\]

Vì hai ngày sinh độc lập và đều:

\[
P(A_{ij})=\frac1{365}.
\]

Có:

\[
\binom n2=\frac{n(n-1)}2
\]

cặp người. Sự kiện có ít nhất một cặp trùng ngày sinh là hợp của tất cả các \(A_{ij}\). Áp dụng cận hợp:

\[
\boxed{
P(\text{có ít nhất một cặp trùng})
\leq
\min\left(1,\frac{\binom n2}{365}\right).
}
\]

### 8.1. Ví dụ với 20 người

Có:

\[
\binom{20}{2}=190
\]

cặp người. Vì vậy:

\[
P(\text{có trùng ngày sinh})
\leq\frac{190}{365}\approx0.5205.
\]

Cận này cho biết xác suất không vượt khoảng 52.05%. Nó không phải xác suất chính xác, vì nhiều cặp có thể cùng thuộc một nhóm người trùng ngày sinh và các sự kiện \(A_{ij}\) chồng lấn.

### 8.2. Ý nghĩa khi số người tăng

Số cặp tăng theo \(n(n-1)/2\), nên cận hợp tăng xấp xỉ bậc hai theo số người:

\[
P(\text{có trùng})\leq O\left(\frac{n^2}{365}\right).
\]

Khi cận vượt 1, ta chỉ còn cận tầm thường bằng 1. Điều này không có nghĩa xác suất thật vượt 1; nó cho thấy cận hợp không còn đủ chặt để đưa ra thông tin hữu ích.

## 9. Ví dụ ứng dụng: nhiều điểm có thể gây lỗi trong thuật toán

Giả sử một chương trình thực hiện \(n\) phép kiểm tra. Gọi \(A_i\) là sự kiện phép kiểm tra thứ \(i\) phát hiện một lỗi ngẫu nhiên. Ta quan tâm xác suất chương trình có ít nhất một lần phát hiện sai.

Nếu biết:

\[
P(A_i)\leq\varepsilon_i,
\]

thì không cần giả sử các phép kiểm tra độc lập, cận hợp cho:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
\leq\sum_{i=1}^{n}\varepsilon_i.
\]

Nếu mỗi phép kiểm tra có xác suất lỗi không quá \(\varepsilon\):

\[
P(\text{ít nhất một lỗi})\leq n\varepsilon.
\]

Đây là một cách phân bổ ngân sách lỗi: muốn xác suất lỗi toàn bộ không vượt \(\delta\), có thể chọn các giới hạn \(\varepsilon_i\) sao cho:

\[
\sum_{i=1}^{n}\varepsilon_i\leq\delta.
\]

Ví dụ, có 100 phép kiểm tra và muốn xác suất ít nhất một phép kiểm tra lỗi không vượt 0.01. Nếu mỗi phép kiểm tra có xác suất lỗi không quá \(0.0001\), thì:

\[
P(\text{ít nhất một lỗi})
\leq100\cdot0.0001=0.01.
\]

Kết luận này vẫn đúng khi các lỗi có phụ thuộc, miễn các cận riêng lẻ đúng.

## 10. Đếm số sự kiện xảy ra và liên hệ với kỳ vọng

Đặt biến ngẫu nhiên:

\[
N=\sum_{i=1}^{n}\mathbf{1}_{A_i},
\]

là số sự kiện trong danh sách thực sự xảy ra.

Khi đó:

\[
N\geq1
\]

tương đương với việc ít nhất một sự kiện xảy ra. Do đó:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)=P(N\geq1).
\]

Vì \(N\) là số nguyên không âm:

\[
\mathbf{1}_{\{N\geq1\}}\leq N.
\]

Lấy kỳ vọng:

\[
P(N\geq1)\leq E[N].
\]

Theo tính tuyến tính của kỳ vọng:

\[
E[N]
=E\left[\sum_{i=1}^{n}\mathbf{1}_{A_i}\right]
=\sum_{i=1}^{n}P(A_i).
\]

Suy ra lại cận hợp:

\[
\boxed{
P(N\geq1)\leq E[N]=\sum_{i=1}^{n}P(A_i).
}
\]

Cách nhìn này hữu ích khi bài toán dễ tính số lần lỗi kỳ vọng hơn xác suất có ít nhất một lỗi.

### 10.1. Ví dụ

Một hệ thống có 5 loại cảnh báo. Số cảnh báo kỳ vọng được kích hoạt trong một phiên là:

\[
E[N]=0.12.
\]

Khi đó:

\[
P(\text{ít nhất một cảnh báo})\leq0.12.
\]

Ta không cần biết các cảnh báo độc lập hay phụ thuộc. Tuy nhiên, \(E[N]=0.12\) không có nghĩa xác suất có cảnh báo bằng đúng 12%; nó chỉ cho một cận trên.

## 11. Đánh giá xác suất có điều kiện

Đôi khi ta biết một điều kiện \(B\) đã xảy ra và muốn đánh giá xác suất có ít nhất một sự kiện \(A_i\) xảy ra trong tình huống đó.

Nếu \(P(B)>0\), ta có:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\mid B\right)
\leq
\sum_{i=1}^{n}P(A_i\mid B).
}
\]

Đây chính là cận hợp áp dụng trong không gian xác suất có điều kiện theo \(B\).

Ví dụ, sau khi biết một máy chủ đang chịu tải cao, ta muốn đánh giá xác suất ít nhất một dịch vụ bị trễ. Nếu đã ước lượng được từng xác suất trễ có điều kiện theo trạng thái tải cao, ta cộng các cận đó để có cận cho toàn bộ sự kiện.

Không được thay \(P(A_i\mid B)\) bằng \(P(A_i)\) nếu chưa có lý do cho thấy điều kiện \(B\) không làm thay đổi xác suất.

## 12. Quy trình chọn cách đánh giá xác suất hợp

Khi gặp bài toán có nhiều sự kiện, có thể thực hiện theo thứ tự:

1. **Xác định câu hỏi.** “Ít nhất một” là hợp; “tất cả” là giao; “không có sự kiện nào” là giao các phần bù.
2. **Đặt tên sự kiện.** Mỗi khả năng gây lỗi hoặc điều kiện cần xét phải có ký hiệu riêng.
3. **Thu thập xác suất riêng.** Xác định \(P(A_i)\) hoặc cận trên \(\varepsilon_i\).
4. **Dùng cận hợp trước.** Tính \(\min(1,\sum_iP(A_i))\); không cần giả định độc lập.
5. **Tìm thông tin về phần giao.** Nếu biết \(P(A_i\cap A_j)\), dùng Bonferroni để có cận dưới hoặc công thức bao hàm – loại trừ khi đủ dữ liệu.
6. **Kiểm tra độc lập đồng thời.** Nếu các sự kiện thực sự độc lập đồng thời, có thể dùng công thức tích phần bù để tính chính xác.
7. **Dùng kỳ vọng nếu thuận tiện.** Đếm số sự kiện xảy ra và tính \(E[N]\) có thể cho lại cận hợp.
8. **Diễn giải độ chặt.** Nêu rõ đây là giá trị chính xác, cận trên hay cận dưới.
9. **Kiểm tra miền giá trị.** Xác suất phải nằm trong \([0,1]\); cận trên lớn hơn 1 nên được chặn tại 1.

## 13. Những lỗi thường gặp

**Nhầm hợp với giao.** Hợp biểu diễn ít nhất một sự kiện; giao biểu diễn tất cả sự kiện đồng thời xảy ra.

**Cộng xác suất và gọi đó là giá trị chính xác.** Tổng \(\sum_iP(A_i)\) nói chung chỉ là cận trên. Muốn có giá trị chính xác cần biết phần giao hoặc có giả định phù hợp.

**Cho rằng cận hợp cần độc lập.** Cận hợp đúng ngay cả khi các sự kiện phụ thuộc hoàn toàn.

**Trừ phần giao hai lần.** Với hai sự kiện, công thức đúng là \(P(A)+P(B)-P(A\cap B)\). Phần giao bị cộng hai lần nên chỉ trừ một lần.

**Cho rằng các sự kiện đôi một rời nhau chỉ vì chúng mô tả các nguyên nhân khác nhau.** Hai nguyên nhân khác tên vẫn có thể xảy ra cùng lúc. Cần kiểm tra giao thực tế.

**Dùng công thức tích phần bù khi chỉ biết độc lập từng cặp.** Với từ ba sự kiện trở lên, độc lập từng cặp không bảo đảm độc lập đồng thời.

**Không chặn cận trên tại 1.** Xác suất không thể vượt 1. Dùng \(\min(1,\sum_iP(A_i))\) để có cận gọn hơn.

**Coi cận trên là dự báo chính xác.** Cận hợp có thể khá lỏng khi nhiều sự kiện chồng lấn. Cần nói rõ mức độ thông tin mà cận cung cấp.

**Quên điều kiện trong xác suất có điều kiện.** Khi đã biết \(B\) xảy ra, phải dùng các xác suất \(P(A_i\mid B)\), không tự động dùng xác suất không điều kiện.

**Cộng các xác suất không cùng mô hình.** Các xác suất phải được định nghĩa trên cùng một không gian xác suất và cùng điều kiện quan sát.

**Nhầm số sự kiện kỳ vọng với xác suất có ít nhất một sự kiện.** \(E[N]\) có thể lớn hơn 1 và là số lần xảy ra trung bình; \(P(N\geq1)\) luôn không vượt 1. Cận hợp chỉ cho \(P(N\geq1)\leq E[N]\).

## 14. Bài tập tự kiểm tra

**Bài 1 — Diễn giải hợp.** Gọi \(A_i\) là sự kiện máy chủ thứ \(i\) bị lỗi. Viết sự kiện “ít nhất một trong bốn máy chủ bị lỗi”.

**Bài 2 — Công thức cộng.** Cho \(P(A)=0.35\), \(P(B)=0.25\), \(P(A\cap B)=0.10\). Tính \(P(A\cup B)\).

**Bài 3 — Cận hợp.** Ba sự kiện có xác suất lần lượt là 0.08, 0.12 và 0.15. Tìm cận trên của xác suất ít nhất một sự kiện xảy ra.

**Bài 4 — Cận dưới.** Với dữ liệu bài 3, tìm cận dưới đơn giản của xác suất hợp.

**Bài 5 — Không cần độc lập.** Vì sao cận hợp vẫn đúng khi các sự kiện phụ thuộc?

**Bài 6 — Sự kiện rời nhau.** Ba sự kiện đôi một rời nhau có xác suất 0.1, 0.2 và 0.3. Tính xác suất hợp.

**Bài 7 — Bonferroni.** Cho ba sự kiện có tổng xác suất riêng là 0.8 và tổng xác suất các giao đôi là 0.17. Tìm cận dưới Bonferroni bậc đầu.

**Bài 8 — Độc lập đồng thời.** Ba sự kiện độc lập đồng thời có xác suất 0.1, 0.2 và 0.3. Tính xác suất ít nhất một sự kiện xảy ra.

**Bài 9 — Ngày sinh.** Có 10 người, giả sử ngày sinh độc lập và đều trên 365 ngày. Dùng cận hợp để đánh giá xác suất có ít nhất một cặp trùng ngày sinh.

**Bài 10 — Ngân sách lỗi.** Một hệ thống có 50 phép kiểm tra. Mỗi phép có xác suất lỗi không quá 0.0002. Tìm cận trên xác suất ít nhất một phép kiểm tra lỗi.

**Bài 11 — Kỳ vọng số lỗi.** Số sự kiện lỗi kỳ vọng trong một phiên là 0.04. Đánh giá xác suất có ít nhất một lỗi mà không cần giả định độc lập.

**Bài 12 — Xác suất có điều kiện.** Biết \(P(B)>0\), các xác suất \(P(A_1\mid B),P(A_2\mid B)\) lần lượt không vượt 0.05 và 0.08. Tìm cận trên của xác suất ít nhất một trong hai sự kiện xảy ra khi biết \(B\).

**Đáp án gợi ý:**

1. \(A_1\cup A_2\cup A_3\cup A_4\).
2. \(0.35+0.25-0.10=0.50\).
3. \(P(A_1\cup A_2\cup A_3)\leq0.08+0.12+0.15=0.35\).
4. Cận dưới là \(\max(0.08,0.12,0.15)=0.15\).
5. Chứng minh cận hợp chỉ dùng tính cộng xác suất trên các phần rời nhau hoặc bất đẳng thức biến chỉ báo; không dùng tính độc lập.
6. \(0.1+0.2+0.3=0.6\).
7. Cận dưới là \(0.8-0.17=0.63\).
8. \(1-(0.9)(0.8)(0.7)=1-0.504=0.496\).
9. Có \(\binom{10}{2}=45\) cặp, nên xác suất không vượt \(45/365\approx0.1233\).
10. Không vượt \(50\cdot0.0002=0.01\).
11. \(P(N\geq1)\leq E[N]=0.04\).
12. \(P(A_1\cup A_2\mid B)\leq0.05+0.08=0.13\).

## 15. Kết luận học tập

Cận hợp đánh giá xác suất có ít nhất một trong nhiều sự kiện xảy ra:

\[
P\left(\bigcup_iA_i\right)\leq\min\left(1,\sum_iP(A_i)\right).
\]

Đây là một công cụ tổng quát vì không cần giả định độc lập. Cận dưới đơn giản là xác suất lớn nhất trong các sự kiện riêng. Nếu biết phần giao, công thức cộng và bất đẳng thức Bonferroni có thể cải thiện đánh giá; nếu các sự kiện độc lập đồng thời, công thức phần bù cho xác suất hợp chính xác.

Trong khoa học máy tính, cận hợp giúp giới hạn xác suất có ít nhất một lỗi trong nhiều phép thử, sự cố trong mạng hoặc điều kiện cảnh báo trong hệ thống. Khi trình bày kết quả, hãy phân biệt rõ giá trị chính xác với cận trên/cận dưới, nêu các giả định về độc lập và kiểm tra xem các sự kiện có thể chồng lấn hay không.
