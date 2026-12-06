# Biến chỉ báo và kỹ thuật đếm bằng tổng chỉ báo

Biến chỉ báo là một biến ngẫu nhiên chỉ nhận hai giá trị: 1 khi một sự kiện xảy ra và 0 khi sự kiện không xảy ra. Nhờ cách mã hóa nhị phân này, ta có thể biểu diễn số lần một hiện tượng xuất hiện thành tổng các biến chỉ báo. Sau đó, tính kỳ vọng của tổng bằng cách cộng xác suất của từng sự kiện.

Kỹ thuật này đặc biệt hữu ích trong phân tích thuật toán ngẫu nhiên. Thay vì mô phỏng toàn bộ quá trình hoặc cố gắng mô tả trực tiếp phân phối của một đại lượng phức tạp, ta chia đại lượng cần đếm thành những sự kiện nhỏ, tính xác suất cho từng sự kiện rồi cộng lại. Điểm quan trọng là tính tuyến tính của kỳ vọng không đòi hỏi các biến chỉ báo phải độc lập.

Bài học này trình bày định nghĩa, công thức kỳ vọng, cách chọn tập sự kiện, các ví dụ về điểm cố định của hoán vị, số thùng được sử dụng, va chạm băm và số phép so sánh của Quicksort ngẫu nhiên. Bài học cũng phân biệt kỳ vọng với phương sai, xác suất đuôi và cận thời gian chạy trong các mô hình ngẫu nhiên khác nhau.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa biến chỉ báo của một sự kiện.
- Tính kỳ vọng của một biến chỉ báo từ xác suất sự kiện.
- Biểu diễn số lượng sự kiện xảy ra bằng tổng các biến chỉ báo.
- Dùng tính tuyến tính của kỳ vọng để tính kỳ vọng của một số đếm.
- Giải thích vì sao không cần giả định độc lập khi tính kỳ vọng của tổng.
- Chọn đơn vị đếm phù hợp cho một bài toán xác suất trong thuật toán.
- Tính kỳ vọng số điểm cố định trong một hoán vị ngẫu nhiên.
- Tính kỳ vọng số thùng có ít nhất một vật và số cặp va chạm.
- Phân tích số phép so sánh kỳ vọng của Quicksort ngẫu nhiên.
- Phân biệt kỳ vọng, phương sai và xác suất xảy ra sự kiện hiếm.
- Xác định rõ ngẫu nhiên đến từ đầu vào, thuật toán hay cả hai.

## 2. Biến chỉ báo là gì?

Cho một không gian xác suất và một sự kiện \(A\). Biến chỉ báo của \(A\), ký hiệu:

\[
I_A=\mathbf{1}[A],
\]

được định nghĩa bởi:

\[
I_A=
\begin{cases}
1 & \text{nếu sự kiện }A\text{ xảy ra},\\
0 & \text{nếu sự kiện }A\text{ không xảy ra.}
\end{cases}
\]

Biến chỉ báo trả lời một câu hỏi đơn giản: sự kiện có xảy ra hay không?

Ví dụ, tung một đồng xu và gọi \(A\) là sự kiện “xuất hiện mặt ngửa”. Khi đó:

- Nếu kết quả là mặt ngửa, \(I_A=1\).
- Nếu kết quả là mặt sấp, \(I_A=0\).

Nếu đồng xu cân bằng:

\[
P(A)=\frac12.
\]

Do biến chỉ báo chỉ nhận giá trị 0 hoặc 1, kỳ vọng của nó bằng xác suất sự kiện:

\[
\begin{aligned}
E[I_A]
&=1\cdot P(A)+0\cdot P(\overline A)\\
&=P(A).
\end{aligned}
\]

Vì vậy:

\[
\boxed{E[I_A]=P(A).}
\]

Đây là công thức nền tảng của kỹ thuật tổng chỉ báo.

### 2.1. Vì sao kỳ vọng bằng xác suất?

Kỳ vọng của một biến ngẫu nhiên rời rạc là tổng các giá trị có thể nhận nhân với xác suất tương ứng.

Biến chỉ báo chỉ có hai giá trị:

- Giá trị 1 xuất hiện với xác suất \(P(A)\).
- Giá trị 0 xuất hiện với xác suất \(1-P(A)\).

Giá trị 0 không đóng góp vào tổng kỳ vọng, nên chỉ còn \(P(A)\).

### 2.2. Ví dụ: đếm số lần thành công

Thực hiện \(m\) phép thử. Gọi \(A_i\) là sự kiện phép thử thứ \(i\) thành công. Đặt:

\[
I_i=\mathbf{1}[A_i].
\]

Số phép thử thành công là:

\[
X=\sum_{i=1}^{m}I_i.
\]

Mỗi phép thử thành công đóng góp đúng 1 vào tổng; phép thử thất bại đóng góp 0. Do đó đẳng thức này đúng với mọi kết quả thực nghiệm, không chỉ đúng khi lấy kỳ vọng.

Nếu xác suất thành công của phép thử thứ \(i\) là \(p_i\), ta có:

\[
E[X]=\sum_{i=1}^{m}E[I_i]
=\sum_{i=1}^{m}p_i.
\]

Không cần các phép thử có cùng xác suất thành công.

## 3. Đếm bằng tổng các biến chỉ báo

Giả sử cần đếm số sự kiện trong một tập hữu hạn:

\[
A_1,A_2,\ldots,A_m.
\]

Đặt biến chỉ báo:

\[
I_i=\mathbf{1}[A_i].
\]

Số sự kiện xảy ra là biến ngẫu nhiên:

\[
\boxed{X=\sum_{i=1}^{m}I_i.}
\]

Đẳng thức này đúng theo từng kết quả của thí nghiệm. Nếu có đúng \(r\) sự kiện xảy ra, đúng \(r\) biến chỉ báo nhận giá trị 1, các biến còn lại nhận 0, và tổng bằng \(r\).

Lấy kỳ vọng hai vế:

\[
E[X]=E\left[\sum_{i=1}^{m}I_i\right].
\]

Theo tính tuyến tính của kỳ vọng:

\[
E[X]=\sum_{i=1}^{m}E[I_i].
\]

Vì \(E[I_i]=P(A_i)\), ta thu được:

\[
\boxed{
E[X]=\sum_{i=1}^{m}P(A_i).
}
\]

Công thức này cho phép tính kỳ vọng của một số đếm bằng tổng xác suất của từng sự kiện thành phần.

### 3.1. Tính tuyến tính không cần độc lập

Đây là điểm quan trọng nhất của phương pháp.

Các sự kiện \(A_i\) có thể phụ thuộc lẫn nhau. Một sự kiện xảy ra có thể làm thay đổi xác suất của sự kiện khác. Dù vậy, đẳng thức:

\[
E[I_1+\cdots+I_m]
=
E[I_1]+\cdots+E[I_m]
\]

vẫn luôn đúng với các biến có kỳ vọng hữu hạn.

Tính độc lập không phải điều kiện của tính tuyến tính kỳ vọng. Ta chỉ cần xác định đúng xác suất biên \(P(A_i)\) của từng sự kiện.

Ví dụ, trong một hoán vị ngẫu nhiên, các sự kiện “vị trí 1 là điểm cố định” và “vị trí 2 là điểm cố định” phụ thuộc nhau. Ta vẫn tính được kỳ vọng tổng số điểm cố định bằng cách cộng xác suất từng vị trí.

### 3.2. Khi nào cần độc lập?

Độc lập thường quan trọng khi tính phương sai, xác suất đồng thời hoặc cận tập trung, chứ không phải khi tính kỳ vọng của tổng.

Với hai biến ngẫu nhiên \(X,Y\):

\[
E[X+Y]=E[X]+E[Y]
\]

không cần độc lập.

Trong khi đó:

\[
Var(X+Y)=Var(X)+Var(Y)+2Cov(X,Y).
\]

Muốn bỏ số hạng hiệp phương sai, ta cần điều kiện phù hợp, chẳng hạn \(X,Y\) độc lập hoặc ít nhất có hiệp phương sai bằng 0.

## 4. Quy trình áp dụng kỹ thuật tổng chỉ báo

Một bài toán đếm xác suất thường có thể giải theo quy trình:

1. **Xác định đại lượng cần đếm.** Ví dụ số phần tử thỏa điều kiện, số va chạm, số phép so sánh hoặc số vị trí đặc biệt.
2. **Chọn các đơn vị đếm.** Mỗi đơn vị có thể là một vị trí, một phần tử, một cặp phần tử hoặc một cặp khóa.
3. **Định nghĩa sự kiện cho từng đơn vị.** Sự kiện phải tương ứng chính xác với việc đơn vị đó được tính vào kết quả.
4. **Tạo biến chỉ báo.** Gán 1 nếu sự kiện xảy ra, 0 nếu không.
5. **Viết đẳng thức đếm theo từng kết quả.** Đại lượng cần đếm phải bằng tổng các biến chỉ báo.
6. **Tính xác suất từng sự kiện.** Dùng mô hình ngẫu nhiên đã cho, chú ý xác suất có thể khác nhau giữa các đơn vị.
7. **Cộng các xác suất.** Áp dụng tính tuyến tính của kỳ vọng.
8. **Rút gọn biểu thức.** Tìm dạng đóng hoặc bậc tiệm cận theo kích thước đầu vào.
9. **Diễn giải kết quả.** Nêu rõ đây là kỳ vọng theo phân phối nào và đại lượng nào đang được đếm.

Bước chọn đơn vị đếm thường quyết định độ khó. Nếu chọn một sự kiện cho mỗi đối tượng, bài toán có thể đơn giản hơn nhiều so với việc mô tả trực tiếp toàn bộ phân phối của số lượng.

## 5. Ví dụ 1: Số điểm cố định trong hoán vị ngẫu nhiên

Một hoán vị của \(n\) phần tử là một cách sắp xếp các phần tử vào \(n\) vị trí. Một điểm cố định là vị trí \(i\) chứa đúng phần tử \(i\).

Ta chọn ngẫu nhiên đều một hoán vị trong \(n!\) hoán vị. Gọi \(X\) là số điểm cố định.

### 5.1. Định nghĩa biến chỉ báo

Với mỗi vị trí \(i\), định nghĩa sự kiện:

\[
A_i=\{\pi(i)=i\}.
\]

Đặt:

\[
I_i=\mathbf{1}[\pi(i)=i].
\]

Số điểm cố định chính là:

\[
X=\sum_{i=1}^{n}I_i.
\]

### 5.2. Tính xác suất từng vị trí là điểm cố định

Trong một hoán vị ngẫu nhiên đều, phần tử ở vị trí \(i\) có xác suất bằng nhau để là bất kỳ một trong \(n\) phần tử.

Chỉ có một phần tử phù hợp, đó là phần tử \(i\). Do đó:

\[
P(A_i)=\frac1n.
\]

Suy ra:

\[
E[I_i]=\frac1n.
\]

### 5.3. Tính kỳ vọng số điểm cố định

Áp dụng tính tuyến tính:

\[
\begin{aligned}
E[X]
&=E\left[\sum_{i=1}^{n}I_i\right]\\
&=\sum_{i=1}^{n}E[I_i]\\
&=\sum_{i=1}^{n}\frac1n\\
&=1.
\end{aligned}
\]

Vậy:

\[
\boxed{E[X]=1.}
\]

Kết quả không phụ thuộc vào \(n\), miễn là \(n\ge1\).

### 5.4. Vì sao không cần xét các sự kiện có độc lập không?

Các sự kiện \(A_i\) không độc lập. Nếu một vị trí đã nhận một phần tử, số phần tử còn lại để đặt vào các vị trí khác giảm đi. Tuy nhiên, ta chỉ cần xác suất riêng lẻ \(P(A_i)=1/n\), rồi cộng các xác suất.

Kỳ vọng bằng 1 không có nghĩa mọi hoán vị đều có đúng một điểm cố định. Một hoán vị có thể không có điểm cố định, một hoán vị khác có thể có nhiều điểm cố định. Giá trị 1 là trung bình theo phân phối đều trên tất cả hoán vị.

## 6. Ví dụ 2: Kỳ vọng số thùng được sử dụng

Có \(m\) vật được phân phối độc lập và đều vào \(n\) thùng. Mỗi vật chọn một trong \(n\) thùng với xác suất \(1/n\).

Gọi \(X\) là số thùng có ít nhất một vật.

### 6.1. Biến chỉ báo cho từng thùng

Với thùng \(j\), định nghĩa:

\[
A_j=\{\text{thùng }j\text{ có ít nhất một vật}\}.
\]

Đặt:

\[
I_j=\mathbf{1}[A_j].
\]

Khi đó:

\[
X=\sum_{j=1}^{n}I_j.
\]

### 6.2. Xác suất một thùng không được sử dụng

Một vật không rơi vào thùng \(j\) với xác suất:

\[
1-\frac1n.
\]

Vì các vật được phân phối độc lập, xác suất cả \(m\) vật đều tránh thùng \(j\) là:

\[
P(\overline{A_j})=
\left(1-\frac1n\right)^m.
\]

Do đó:

\[
P(A_j)=1-\left(1-\frac1n\right)^m.
\]

### 6.3. Tính kỳ vọng

Mọi thùng có vai trò đối xứng, nên:

\[
E[I_j]=1-\left(1-\frac1n\right)^m.
\]

Cộng cho \(n\) thùng:

\[
\boxed{
E[X]=n\left(1-\left(1-\frac1n\right)^m\right).
}
\]

Đây là kỳ vọng số thùng được sử dụng sau khi phân phối \(m\) vật.

### 6.4. Kiểm tra các trường hợp biên

- Nếu \(m=0\), không có vật nào được phân phối và \(E[X]=0\).
- Nếu \(n=1\) và \(m>0\), thùng duy nhất chắc chắn được sử dụng, nên \(E[X]=1\).
- Nếu \(m=1\), đúng một thùng được sử dụng, và công thức cho \(E[X]=1\).
- Khi \(m\) lớn hơn nhiều so với \(n\), xác suất một thùng bị bỏ trống giảm, nên kỳ vọng số thùng được sử dụng tiến gần \(n\).

### 6.5. Ứng dụng trong cấu trúc dữ liệu

Mô hình này xuất hiện khi phân tích:

- Số ô băm có ít nhất một khóa.
- Số máy chủ nhận ít nhất một yêu cầu.
- Số phân vùng được truy cập trong một lô truy vấn.
- Số nhóm dữ liệu không rỗng sau khi phân phối ngẫu nhiên.

Điều cần xác định rõ là phép gán vật vào thùng có thật sự độc lập và đều hay không. Nếu các lựa chọn có phân phối khác, xác suất thùng \(j\) không được sử dụng phải được tính theo mô hình tương ứng.

## 7. Ví dụ 3: Số cặp va chạm trong bảng băm

Có \(m\) khóa được băm độc lập và đều vào \(N\) ô. Một va chạm theo cặp xảy ra khi hai khóa khác nhau được ánh xạ vào cùng một ô.

Gọi \(X\) là số cặp khóa va chạm.

### 7.1. Định nghĩa biến chỉ báo theo cặp

Với mỗi cặp khóa \(a,b\), \(a<b\), định nghĩa:

\[
A_{a,b}=\{h(a)=h(b)\}.
\]

Đặt:

\[
I_{a,b}=\mathbf{1}[h(a)=h(b)].
\]

Mỗi cặp va chạm đóng góp đúng 1, nên:

\[
X=\sum_{1\le a<b\le m}I_{a,b}.
\]

Số cặp khóa là:

\[
\binom m2=\frac{m(m-1)}2.
\]

### 7.2. Xác suất một cặp va chạm

Với hai khóa được băm độc lập và đều vào \(N\) ô, sau khi biết vị trí của khóa thứ nhất, khóa thứ hai có xác suất \(1/N\) rơi đúng vào ô đó.

Vì vậy:

\[
P(A_{a,b})=\frac1N.
\]

Suy ra:

\[
E[I_{a,b}]=\frac1N.
\]

### 7.3. Kỳ vọng số cặp va chạm

Áp dụng tính tuyến tính:

\[
\begin{aligned}
E[X]
&=\sum_{1\le a<b\le m}E[I_{a,b}]\\
&=\binom m2\frac1N.
\end{aligned}
\]

Do đó:

\[
\boxed{
E[X]=\frac{m(m-1)}{2N}.
}
\]

Kết quả này cho biết số cặp va chạm kỳ vọng trong mô hình băm độc lập, đều.

### 7.4. Số cặp va chạm khác số ô bị va chạm

Giả sử ba khóa cùng rơi vào một ô. Khi đó:

- Số ô có va chạm là 1.
- Số cặp khóa va chạm là \(\binom32=3\).

Hai đại lượng này khác nhau. Biến chỉ báo theo cặp tính số cặp, nên một ô chứa nhiều khóa có thể đóng góp nhiều hơn 1.

Nếu cần đếm số ô có ít nhất hai khóa, phải định nghĩa một biến chỉ báo cho từng ô:

\[
J_j=\mathbf{1}[\text{ô }j\text{ chứa ít nhất hai khóa}].
\]

Khi đó số ô bị va chạm là:

\[
Y=\sum_{j=1}^{N}J_j.
\]

Đây là một bài toán đếm khác, dù dùng cùng kỹ thuật tổng chỉ báo.

### 7.5. Từ kỳ vọng đến xác suất có va chạm

Vì \(X\) là số nguyên không âm, sự kiện có ít nhất một cặp va chạm là \(\{X\ge1\}\).

Theo bất đẳng thức Markov:

\[
P(X\ge1)\le E[X].
\]

Do đó:

\[
P(\text{có va chạm})
\le
\min\left(1,\frac{m(m-1)}{2N}\right).
\]

Đây là một cận trên. Nó không nhất thiết là xác suất chính xác, vì nhiều cặp va chạm có thể cùng xảy ra trong một kết quả.

## 8. Ví dụ 4: Số phép so sánh kỳ vọng của Quicksort ngẫu nhiên

Quicksort ngẫu nhiên chọn pivot ngẫu nhiên trong đoạn đang xét, phân hoạch các phần tử nhỏ hơn và lớn hơn pivot, rồi đệ quy trên hai phía.

Giả sử các khóa phân biệt và đánh số theo thứ tự tăng dần:

\[
z_1<z_2<\cdots<z_n.
\]

Ta phân tích số phép so sánh giữa các cặp khóa. Mỗi cặp khóa có thể được so sánh tối đa một lần trong Quicksort chuẩn.

### 8.1. Biến chỉ báo theo cặp khóa

Với mỗi cặp \(i<j\), định nghĩa:

\[
A_{i,j}=\{\text{Quicksort so sánh }z_i\text{ với }z_j\}.
\]

Đặt:

\[
I_{i,j}=\mathbf{1}[A_{i,j}].
\]

Tổng số phép so sánh là:

\[
C=\sum_{1\le i<j\le n}I_{i,j}.
\]

Ta chỉ cần tính xác suất hai khóa \(z_i,z_j\) được so sánh.

### 8.2. Khi nào một cặp khóa được so sánh?

Xét đoạn khóa theo thứ tự:

\[
z_i,z_{i+1},\ldots,z_j.
\]

Hai khóa \(z_i\) và \(z_j\) được so sánh khi một trong hai khóa đó trở thành pivot đầu tiên được chọn trong đoạn này.

- Nếu \(z_i\) được chọn trước mọi khóa nằm giữa, nó so sánh với tất cả khóa còn lại trong đoạn chưa phân hoạch, bao gồm \(z_j\).
- Nếu \(z_j\) được chọn trước mọi khóa nằm giữa, nó cũng so sánh với \(z_i\).
- Nếu một khóa \(z_k\), với \(i<k<j\), được chọn trước, pivot này tách \(z_i\) và \(z_j\) vào hai nhánh khác nhau. Sau đó chúng không thể được so sánh với nhau.

Trong một thứ tự ưu tiên ngẫu nhiên tương đương với cách chọn pivot ngẫu nhiên, mỗi khóa trong đoạn \(z_i,\ldots,z_j\) có xác suất như nhau trở thành pivot đầu tiên của đoạn.

Đoạn có \(j-i+1\) khóa, và có hai lựa chọn thuận lợi là \(z_i\) hoặc \(z_j\). Vì vậy:

\[
\boxed{
P(A_{i,j})=\frac{2}{j-i+1}.
}
\]

### 8.3. Tính kỳ vọng số phép so sánh

Do:

\[
E[I_{i,j}]=P(A_{i,j}),
\]

ta có:

\[
\begin{aligned}
E[C]
&=\sum_{1\le i<j\le n}E[I_{i,j}]\\
&=\sum_{1\le i<j\le n}\frac{2}{j-i+1}.
\end{aligned}
\]

Gom các cặp theo khoảng cách \(d=j-i\). Với mỗi \(d\), có \(n-d\) cặp. Do đó:

\[
E[C]
=2\sum_{d=1}^{n-1}\frac{n-d}{d+1}.
\]

Đặt \(k=d+1\), ta được:

\[
\begin{aligned}
E[C]
&=2\sum_{k=2}^{n}\frac{n+1-k}{k}\\
&=2\left((n+1)\sum_{k=2}^{n}\frac1k-(n-1)\right).
\end{aligned}
\]

Với số điều hòa:

\[
H_n=\sum_{k=1}^{n}\frac1k,
\]

suy ra:

\[
\boxed{E[C]=2(n+1)H_n-4n.}
\]

Vì:

\[
H_n=\ln n+O(1),
\]

nên:

\[
\boxed{E[C]=\Theta(n\log n).}
\]

Kỹ thuật tổng chỉ báo giúp tính kỳ vọng số phép so sánh mà không cần tìm toàn bộ phân phối của \(C\), cũng không cần giả định các biến chỉ báo theo cặp độc lập.

### 8.4. Ý nghĩa đối với phân tích thuật toán

Kết quả cho thấy số phép so sánh kỳ vọng của Quicksort ngẫu nhiên là \(O(n\log n)\) trên mọi đầu vào cố định có các khóa phân biệt, khi ngẫu nhiên đến từ lựa chọn pivot.

Đây là kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán. Nó không khẳng định mọi lần chạy đều dùng \(O(n\log n)\) phép so sánh. Một lần chạy cụ thể vẫn có thể tốn \(\Theta(n^2)\).

## 9. Chọn đơn vị đếm: đối tượng, cặp hay vị trí?

Kỹ thuật tổng chỉ báo thường trở nên đơn giản khi chọn đúng đơn vị.

| Đại lượng cần đếm | Đơn vị chỉ báo phù hợp | Sự kiện được kiểm tra |
|---|---|---|
| Số vị trí cố định | Mỗi vị trí | Vị trí giữ đúng phần tử tương ứng |
| Số thùng được sử dụng | Mỗi thùng | Thùng có ít nhất một vật |
| Số cặp va chạm | Mỗi cặp khóa | Hai khóa vào cùng ô |
| Số phép so sánh | Mỗi cặp khóa | Hai khóa được so sánh |
| Số yêu cầu được xử lý thành công | Mỗi yêu cầu | Yêu cầu hoàn tất |
| Số đỉnh được thăm | Mỗi đỉnh | Thuật toán thăm đỉnh đó |

Một sự kiện chỉ báo phải tương ứng đúng với đơn vị mà đại lượng cần đếm. Nếu cần đếm số cặp va chạm, dùng chỉ báo theo cặp. Nếu cần đếm số ô có va chạm, dùng chỉ báo theo ô.

### 9.1. Đếm theo cặp thường tạo ra nhiều đóng góp

Một phần tử có thể tham gia nhiều cặp. Vì vậy số cặp thỏa điều kiện không bằng số phần tử thỏa điều kiện.

Ví dụ, nếu một ô chứa \(r\) khóa, số cặp va chạm trong ô là:

\[
\binom r2.
\]

Đếm theo cặp phản ánh đúng số lượng quan hệ va chạm.

### 9.2. Có thể dùng trọng số

Đôi khi cần tính tổng trọng số của các sự kiện xảy ra. Nếu mỗi sự kiện \(A_i\) có trọng số không âm hoặc bất kỳ trọng số cố định \(w_i\), đặt:

\[
X=\sum_{i=1}^{m}w_iI_i.
\]

Khi đó:

\[
\boxed{E[X]=\sum_{i=1}^{m}w_iP(A_i).}
\]

Ví dụ, nếu mỗi phép so sánh giữa hai khóa có chi phí khác nhau \(w_{i,j}\), ta có thể gán trọng số cho chỉ báo so sánh và cộng kỳ vọng chi phí của từng cặp.

## 10. Kỳ vọng không mô tả toàn bộ phân phối

Biết \(E[X]\) cho biết giá trị trung bình có trọng số xác suất, nhưng không cho biết đầy đủ mức độ dao động của \(X\).

Hai biến ngẫu nhiên có thể có cùng kỳ vọng nhưng phân phối rất khác nhau.

Ví dụ:

- Biến thứ nhất luôn bằng 5.
- Biến thứ hai bằng 0 với xác suất \(1/2\) và bằng 10 với xác suất \(1/2\).

Cả hai có kỳ vọng bằng 5, nhưng biến thứ nhất không dao động, còn biến thứ hai dao động mạnh.

Vì vậy, khi phân tích thuật toán, cần phân biệt câu hỏi:

- Chi phí trung bình là bao nhiêu?
- Chi phí có dao động nhiều không?
- Xác suất chi phí vượt một ngưỡng là bao nhiêu?
- Có bảo đảm xác suất cao cho một cận thời gian cụ thể không?

Tổng chỉ báo giải quyết trực tiếp câu hỏi kỳ vọng. Những câu hỏi về dao động cần thêm công cụ xác suất.

## 11. Phương sai và hiệp phương sai của tổng chỉ báo

Cho:

\[
X=\sum_{i=1}^{m}I_i.
\]

Phương sai của tổng là:

\[
Var(X)
=
\sum_{i=1}^{m}Var(I_i)
+
2\sum_{1\le i<j\le m}Cov(I_i,I_j).
\]

Với biến chỉ báo:

\[
Var(I_i)=P(A_i)(1-P(A_i)).
\]

Hiệp phương sai của hai biến chỉ báo là:

\[
Cov(I_i,I_j)
=
P(A_i\cap A_j)-P(A_i)P(A_j).
\]

Nếu hai sự kiện độc lập, hiệp phương sai bằng 0. Nếu chúng có xu hướng cùng xảy ra, hiệp phương sai có thể dương; nếu sự kiện này làm sự kiện kia ít có khả năng xảy ra, hiệp phương sai có thể âm.

### 11.1. Vì sao kỳ vọng dễ hơn phương sai?

Kỳ vọng của tổng chỉ cần xác suất riêng lẻ:

\[
E[X]=\sum_iP(A_i).
\]

Phương sai còn cần xác suất đồng thời:

\[
P(A_i\cap A_j)
\]

cho các cặp sự kiện, hoặc một cách kiểm soát các hiệp phương sai.

Do đó, một bài toán có thể có kỳ vọng rất dễ tính bằng tổng chỉ báo, trong khi phương sai khó hơn đáng kể.

### 11.2. Khi nào có thể dùng giả định độc lập?

Nếu các biến chỉ báo độc lập từng đôi, mọi hiệp phương sai giữa hai biến khác nhau bằng 0. Khi đó:

\[
Var(X)=\sum_iVar(I_i).
\]

Tuy nhiên, tính độc lập từng đôi không tự động kéo theo độc lập toàn bộ. Khi dùng các bất đẳng thức tập trung mạnh hơn, cần kiểm tra đúng điều kiện của bất đẳng thức đó.

## 12. Kỳ vọng và cận xác suất

Từ kỳ vọng, ta đôi khi có thể suy ra một cận xác suất đơn giản.

Nếu \(X\ge0\), bất đẳng thức Markov cho:

\[
P(X\ge a)\le\frac{E[X]}a
\]

với \(a>0\).

Ví dụ, nếu số cặp va chạm \(X\) có kỳ vọng \(\lambda\), thì:

\[
P(X\ge1)\le\lambda.
\]

Cận này hữu ích khi \(\lambda\) nhỏ. Nếu \(\lambda\) lớn hơn 1, ta có thể thay cận bằng 1 vì xác suất không vượt 1.

Khi có phương sai, bất đẳng thức Chebyshev cho:

\[
P(|X-E[X]|\ge a)
\le
\frac{Var(X)}{a^2}.
\]

Những cận này không thay thế cho phân phối đầy đủ, nhưng có thể đủ để chứng minh một thuật toán đạt giới hạn chi phí với xác suất cao hoặc để đánh giá nguy cơ một hiện tượng xảy ra nhiều lần.

## 13. Ngẫu nhiên đến từ đâu trong phân tích thuật toán?

Khi dùng biến chỉ báo, phải xác định rõ nguồn ngẫu nhiên. Có ba mô hình thường gặp.

### 13.1. Đầu vào ngẫu nhiên

Thuật toán là cố định, nhưng đầu vào được chọn theo một phân phối xác suất.

Ví dụ, ta phân tích số lần một thuật toán tìm kiếm phải kiểm tra phần tử khi đầu vào là một hoán vị ngẫu nhiên. Kỳ vọng được tính theo phân phối của đầu vào.

### 13.2. Thuật toán ngẫu nhiên

Đầu vào được cố định, nhưng thuật toán sử dụng các lựa chọn ngẫu nhiên.

Ví dụ, Quicksort ngẫu nhiên chọn pivot bằng ngẫu nhiên. Kỳ vọng số phép so sánh được tính theo các lựa chọn pivot, với đầu vào cố định.

### 13.3. Cả đầu vào và thuật toán đều ngẫu nhiên

Nếu đầu vào và lựa chọn ngẫu nhiên của thuật toán đều có phân phối, kỳ vọng được tính trên không gian xác suất kết hợp. Cần mô tả cách hai nguồn ngẫu nhiên liên hệ với nhau, chẳng hạn độc lập hay có điều kiện phụ thuộc.

Không nêu rõ nguồn ngẫu nhiên có thể làm một kết quả kỳ vọng trở nên mơ hồ. Cùng một thuật toán có thể có kỳ vọng khác nhau dưới các phân phối đầu vào khác nhau.

## 14. Cách dùng tổng chỉ báo trong đánh giá chi phí thuật toán

Giả sử tổng chi phí là số lần một thao tác nguyên thủy xảy ra. Ta có thể định nghĩa một biến chỉ báo cho từng cơ hội xảy ra thao tác đó.

Ví dụ:

- Với mỗi cặp phần tử, chỉ báo cặp đó được so sánh.
- Với mỗi ô băm, chỉ báo ô đó nhận ít nhất một khóa.
- Với mỗi lần thử, chỉ báo lần thử thành công.
- Với mỗi cạnh, chỉ báo cạnh đó được thuật toán duyệt.
- Với mỗi phần tử, chỉ báo phần tử đó được di chuyển hoặc sao chép.

Sau khi viết được:

\[
C=\sum_i I_i
\]

hoặc dạng có trọng số:

\[
C=\sum_i w_iI_i,
\]

ta có:

\[
E[C]=\sum_iP(A_i)
\]

hoặc:

\[
E[C]=\sum_iw_iP(A_i).
\]

Đây là cách biến một câu hỏi về chi phí toàn thuật toán thành nhiều câu hỏi xác suất nhỏ hơn.

### 14.1. Khi chi phí của một sự kiện không cố định

Nếu chi phí của sự kiện phụ thuộc vào kết quả ngẫu nhiên, ta cần biểu diễn chi phí chính xác hơn.

Một cách là phân rã theo các trường hợp hoặc dùng biến ngẫu nhiên \(Y_i\) biểu diễn phần chi phí do đơn vị \(i\) đóng góp:

\[
C=\sum_iY_i.
\]

Khi đó tính tuyến tính vẫn cho:

\[
E[C]=\sum_iE[Y_i].
\]

Biến chỉ báo là trường hợp đặc biệt khi \(Y_i=w_iI_i\).

### 14.2. Không đếm trùng hoặc bỏ sót

Trước khi lấy kỳ vọng, cần kiểm tra đẳng thức đếm:

- Mỗi đơn vị chi phí có được tính đúng một lần không?
- Một kết quả có thể làm cùng thao tác bị tính hai lần không?
- Có thao tác nào không thuộc bất kỳ biến chỉ báo nào không?
- Nếu một sự kiện đóng góp nhiều đơn vị chi phí, trọng số đã phản ánh đúng chưa?

Nếu đẳng thức \(C=\sum_iI_i\) sai, phép tính kỳ vọng sau đó dù đúng đại số cũng không trả lời đúng câu hỏi ban đầu.

## 15. Ví dụ tổng hợp: số yêu cầu được phục vụ bởi một máy chủ ngẫu nhiên

Có \(m\) yêu cầu độc lập. Mỗi yêu cầu được chuyển đến máy chủ A với xác suất \(p\), và đến máy chủ khác với xác suất \(1-p\).

Gọi \(X\) là số yêu cầu được gửi đến máy chủ A.

Với mỗi yêu cầu \(i\), đặt:

\[
I_i=
\begin{cases}
1 & \text{nếu yêu cầu }i\text{ được gửi đến A},\\
0 & \text{nếu không.}
\end{cases}
\]

Khi đó:

\[
X=\sum_{i=1}^{m}I_i.
\]

Vì \(P(I_i=1)=p\):

\[
E[I_i]=p.
\]

Do đó:

\[
\boxed{E[X]=mp.}
\]

Kết quả này vẫn đúng ngay cả khi các yêu cầu không độc lập, miễn là mỗi yêu cầu có xác suất biên đến A bằng \(p\). Độc lập chỉ cần thiết cho một số phân tích sâu hơn về phương sai hoặc xác suất tải vượt ngưỡng.

Nếu mỗi yêu cầu đến A có chi phí xử lý \(w_i\), tổng chi phí là:

\[
C=\sum_{i=1}^{m}w_iI_i,
\]

và:

\[
E[C]=p\sum_{i=1}^{m}w_i.
\]

## 16. Những lỗi thường gặp

- **Cho rằng các biến chỉ báo phải độc lập mới được cộng kỳ vọng.** Tính tuyến tính của kỳ vọng không cần độc lập.
- **Không định nghĩa chính xác sự kiện.** Cần xác định điều kiện nào khiến biến chỉ báo bằng 1.
- **Chọn sai đơn vị đếm.** Đếm theo cặp khác với đếm theo phần tử hoặc theo thùng.
- **Nhầm số cặp va chạm với số ô có va chạm.** Một ô có nhiều khóa có thể tạo ra nhiều cặp.
- **Tính xác suất biên sai.** Cần dùng đúng phân phối của đầu vào hoặc lựa chọn ngẫu nhiên.
- **Suy ra kỳ vọng là giá trị chắc chắn.** Kỳ vọng là trung bình theo phân phối, không phải kết quả của mọi lần chạy.
- **Dùng kỳ vọng để khẳng định cận cho mọi lần chạy.** Muốn có bảo đảm xác suất cao cần thêm công cụ xác suất.
- **Bỏ qua nguồn ngẫu nhiên.** Phải nói rõ ngẫu nhiên đến từ đầu vào, thuật toán hay cả hai.
- **Dùng công thức phương sai như công thức kỳ vọng.** Phương sai có các số hạng hiệp phương sai.
- **Giả định các sự kiện độc lập chỉ vì chúng được đánh chỉ số riêng.** Chỉ số khác nhau không hàm ý độc lập.
- **Không kiểm tra đẳng thức tổng chỉ báo.** Phải bảo đảm tổng thật sự bằng đại lượng cần đếm trong từng kết quả.
- **Bỏ qua trọng số.** Nếu các sự kiện đóng góp chi phí khác nhau, phải dùng tổng chỉ báo có trọng số.

## 17. Bài tập tự kiểm tra

### Bài 1: Kỳ vọng của biến chỉ báo

Nếu sự kiện \(A\) xảy ra với xác suất \(0{,}3\), kỳ vọng của biến chỉ báo \(I_A\) là bao nhiêu?

**Lời giải.**

\[
E[I_A]=P(A)=0{,}3.
\]

### Bài 2: Đếm số thành công

Có 10 phép thử, mỗi phép thử có xác suất thành công \(0{,}2\). Không cần giả định các phép thử độc lập, kỳ vọng tổng số thành công là bao nhiêu?

**Lời giải.**

Đặt \(I_i\) là chỉ báo phép thử \(i\) thành công. Khi đó:

\[
E[X]=\sum_{i=1}^{10}E[I_i]=10\cdot0{,}2=2.
\]

### Bài 3: Điểm cố định

Một hoán vị ngẫu nhiên đều của \(n\) phần tử có kỳ vọng bao nhiêu điểm cố định?

**Lời giải.**

Mỗi vị trí có xác suất \(1/n\) là điểm cố định. Cộng \(n\) xác suất:

\[
E[X]=n\cdot\frac1n=1.
\]

### Bài 4: Thùng được sử dụng

Có 2 vật độc lập được phân phối đều vào 4 thùng. Kỳ vọng số thùng được sử dụng là bao nhiêu?

**Lời giải.**

\[
E[X]=4\left(1-\left(1-\frac14\right)^2\right)
=4\left(1-\frac9{16}\right)
=\frac74.
\]

### Bài 5: Va chạm băm

Có 5 khóa được băm độc lập và đều vào 10 ô. Kỳ vọng số cặp khóa va chạm là bao nhiêu?

**Lời giải.**

\[
E[X]=\binom52\frac1{10}
=\frac{10}{10}=1.
\]

### Bài 6: Cặp được so sánh trong Quicksort

Trong Quicksort ngẫu nhiên, xác suất cặp khóa có thứ hạng \(i<j\) được so sánh là bao nhiêu?

**Lời giải.**

\[
P(A_{i,j})=\frac{2}{j-i+1},
\]

vì cặp được so sánh khi một trong hai đầu mút là pivot đầu tiên được chọn trong đoạn gồm \(j-i+1\) khóa.

### Bài 7: Kỳ vọng và độc lập

Hai biến chỉ báo \(I_1,I_2\) phụ thuộc nhau. Đẳng thức nào vẫn đúng?

**Lời giải.**

\[
E[I_1+I_2]=E[I_1]+E[I_2].
\]

Tính tuyến tính của kỳ vọng không cần độc lập.

### Bài 8: Phương sai

Với \(X=I_1+I_2\), công thức phương sai có thêm thành phần nào ngoài tổng hai phương sai?

**Lời giải.**

\[
Var(X)=Var(I_1)+Var(I_2)+2Cov(I_1,I_2).
\]

Hiệp phương sai chỉ bằng 0 khi có điều kiện phù hợp, chẳng hạn hai biến độc lập.

### Bài 9: Diễn giải kỳ vọng

Một thuật toán có số phép so sánh kỳ vọng là \(O(n\log n)\). Có thể kết luận mọi lần chạy đều có tối đa \(O(n\log n)\) phép so sánh không?

**Lời giải.** Không. Kỳ vọng là trung bình theo nguồn ngẫu nhiên đã xác định. Một số lần chạy có thể tốn nhiều hơn. Muốn giới hạn xác suất vượt ngưỡng, cần thêm phân tích xác suất đuôi.

## 18. Kết luận

Biến chỉ báo biến một sự kiện thành đại lượng nhị phân: 1 nếu sự kiện xảy ra, 0 nếu không. Nếu số lượng cần đếm là tổng các biến chỉ báo, tính tuyến tính của kỳ vọng cho phép cộng xác suất của từng sự kiện:

\[
X=\sum_iI_i
\quad\Longrightarrow\quad
E[X]=\sum_iP(A_i).
\]

Phương pháp này không yêu cầu các sự kiện độc lập. Nó được dùng để tính kỳ vọng số điểm cố định, số thùng được sử dụng, số cặp va chạm và số phép so sánh của Quicksort ngẫu nhiên.

Để áp dụng đúng, hãy xác định rõ đại lượng cần đếm, chọn đơn vị sự kiện, chứng minh đẳng thức tổng chỉ báo và tính xác suất theo đúng mô hình ngẫu nhiên. Kỳ vọng không mô tả toàn bộ phân phối; khi cần phương sai hoặc xác suất vượt ngưỡng, phải xem xét hiệp phương sai và dùng thêm các công cụ xác suất thích hợp.
