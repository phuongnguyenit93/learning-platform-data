# Tìm cực trị theo thứ tự ngẫu nhiên và số lần cập nhật kỷ lục

Khi quét một dãy để tìm giá trị lớn nhất, ta chỉ cần thay đổi biến **best** khi gặp một phần tử lớn hơn mọi phần tử đã thấy trước đó. Phần tử như vậy được gọi là **kỷ lục cao mới** (record maximum). Nếu thứ tự các phần tử là một hoán vị ngẫu nhiên đều của các khóa phân biệt, xác suất vị trí thứ \(i\) tạo kỷ lục cao mới bằng:

\[
P(\text{vị trí }i\text{ là kỷ lục})=\frac{1}{i}.
\]

Vì vậy, số lần cập nhật giá trị lớn nhất có kỳ vọng là tổng điều hòa:

\[
H_n=1+\frac12+\frac13+\cdots+\frac1n
=\Theta(\log n).
\]

Kết quả tương tự đúng với việc tìm giá trị nhỏ nhất. Nếu theo dõi cả cực tiểu lẫn cực đại, mỗi vị trí sau vị trí đầu có xác suất \(2/i\) làm thay đổi một trong hai cực trị; số lần cập nhật kỳ vọng của cả hai biến là \(2(H_n-1)\), chưa tính hai phép khởi tạo ở phần tử đầu tiên.

Điểm quan trọng là phải phân biệt **số lần so sánh** với **số lần cập nhật kỷ lục**. Thuật toán vẫn phải đọc toàn bộ dãy và thực hiện \(\Theta(n)\) phép so sánh. Thứ tự ngẫu nhiên làm số lần ghi lại giá trị cực trị giảm xuống \(O(\log n)\) trong kỳ vọng; nó không biến việc tìm cực trị chính xác thành thuật toán chỉ đọc \(O(\log n)\) phần tử.

Bài học thuộc chương **Thuật toán ngẫu nhiên** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Nội dung dưới đây dùng thứ hạng trong hoán vị ngẫu nhiên để mô hình hóa các lần cập nhật kỷ lục, tính kỳ vọng và phương sai, rồi giải thích giới hạn của kết quả khi thứ tự đầu vào không ngẫu nhiên.

## 1. Bài toán và mô hình ngẫu nhiên

Cho dãy gồm \(n\) khóa phân biệt:

\[
A=(a_1,a_2,\ldots,a_n).
\]

Ta quét dãy từ trái sang phải và muốn tìm giá trị lớn nhất. Sau khi đọc \(i\) phần tử đầu, đặt:

\[
M_i=\max(a_1,a_2,\ldots,a_i).
\]

Vị trí \(i\) là một **kỷ lục cao mới** nếu:

\[
a_i>M_{i-1},
\]

với quy ước vị trí đầu tiên luôn là một kỷ lục vì chưa có phần tử trước đó.

Tương tự, vị trí \(i\) là **kỷ lục thấp mới** nếu:

\[
a_i<\min(a_1,\ldots,a_{i-1}).
\]

Ta phân tích số kỷ lục khi thứ tự các phần tử là một hoán vị ngẫu nhiên đều của \(n\) khóa. Điều này có thể xuất hiện theo hai cách:

- Đầu vào vốn được tạo theo thứ tự ngẫu nhiên đều.
- Thuật toán chủ động xáo trộn đầu vào bằng một phép xáo trộn đều trước khi quét.

Trong cả hai trường hợp, mỗi hoán vị trong \(n!\) hoán vị có xác suất \(1/n!\).

### 1.1. Vì sao giả định khóa phân biệt?

Khi các khóa phân biệt, trong \(i\) phần tử đầu luôn có đúng một phần tử lớn nhất và một phần tử nhỏ nhất. Nếu thứ tự ngẫu nhiên đều, mỗi phần tử có xác suất như nhau chiếm vị trí lớn nhất hoặc nhỏ nhất trong tiền tố.

Nếu có khóa trùng, kết quả phụ thuộc cách định nghĩa kỷ lục:

- Dùng phép so sánh nghiêm ngặt \(>\) thì phần tử bằng cực đại hiện tại không tạo kỷ lục mới.
- Dùng \(\ge\) thì một giá trị lặp lại có thể được tính là kỷ lục mới.
- Có thể phá hòa bằng một chỉ số duy nhất để tạo thứ tự toàn phần, nhưng khi đó cần nói rõ thứ tự phá hòa.

Để có các công thức đơn giản trong bài học, ta giả sử các khóa phân biệt. Với dữ liệu có trùng lặp, phải điều chỉnh mô hình hoặc dùng thứ tự phá hòa phù hợp.

### 1.2. Ba đại lượng cần tách biệt

Khi phân tích thuật toán quét tìm cực trị, hãy phân biệt:

1. **Số phần tử được đọc:** luôn là \(n\).
2. **Số phép so sánh:** với cách tìm cực đại đơn giản, chính xác là \(n-1\).
3. **Số lần cập nhật kỷ lục:** phụ thuộc thứ tự; có thể từ 1 đến \(n\), và có kỳ vọng \(H_n\) với hoán vị ngẫu nhiên.

Đại lượng thứ ba là biến ngẫu nhiên mà ta tập trung nghiên cứu.

## 2. Thuật toán quét tìm cực đại

Mã giả tìm giá trị lớn nhất:

~~~text
FIND_MAX(A):
    best = A[1]
    record_count = 1

    for i = 2 to n:
        if A[i] > best:
            best = A[i]
            record_count = record_count + 1

    return best, record_count
~~~

Thuật toán đúng với mọi thứ tự đầu vào. Sau khi xử lý vị trí \(i\), biến **best** bằng giá trị lớn nhất trong tiền tố \(A[1..i]\).

### 2.1. Bất biến vòng lặp

Trước khi bắt đầu lần lặp tại vị trí \(i\), bất biến là:

\[
best=\max(a_1,\ldots,a_{i-1}).
\]

Khi xử lý \(a_i\):

- Nếu \(a_i>best\), phần tử mới lớn hơn mọi phần tử trước đó; cập nhật **best = A[i]**.
- Nếu \(a_i<best\), cực đại của tiền tố không thay đổi.

Sau lần lặp, ta có:

\[
best=\max(a_1,\ldots,a_i).
\]

Bất biến đúng ở bước đầu vì **best = A[1]**. Theo quy nạp, sau vòng lặp cuối cùng, **best** là cực đại của toàn bộ dãy.

### 2.2. Chi phí trong mô hình thao tác

Với \(n\ge1\):

- Đọc phần tử đầu và khởi tạo **best**: một lần.
- Thực hiện đúng \(n-1\) phép so sánh giữa phần tử mới và cực đại hiện tại.
- Ghi đè **best** đúng \(R_n-1\) lần, trong đó \(R_n\) là số kỷ lục cao bao gồm phần tử đầu.
- Dùng \(O(1)\) bộ nhớ phụ nếu chỉ lưu cực đại và bộ đếm.

Do đó, tổng thời gian vẫn là \(\Theta(n)\). Kết quả xác suất sẽ cho biết số lần ghi đè **best** kỳ vọng là \(\Theta(\log n)\).

## 3. Xác suất một vị trí là kỷ lục cao

Xét \(i\) phần tử đầu:

\[
a_1,a_2,\ldots,a_i.
\]

Do thứ tự là hoán vị ngẫu nhiên đều và các khóa phân biệt, phần tử lớn nhất trong \(i\) phần tử có khả năng như nhau nằm ở bất kỳ vị trí nào trong \(1,\ldots,i\).

Vì chỉ có một phần tử lớn nhất, xác suất nó nằm đúng tại vị trí \(i\) là:

\[
\boxed{
P(a_i=\max(a_1,\ldots,a_i))=\frac1i.
}
\]

Đây chính là xác suất vị trí \(i\) tạo một kỷ lục cao mới:

\[
P(I_i=1)=\frac1i,
\]

trong đó \(I_i\) là biến chỉ báo:

\[
I_i=
\begin{cases}
1,&\text{nếu vị trí }i\text{ là kỷ lục cao},\\
0,&\text{nếu không.}
\end{cases}
\]

Với \(i=1\), ta có \(P(I_1=1)=1\), phù hợp với \(1/i=1\).

### 3.1. Ví dụ với bốn phần tử

Giả sử bốn khóa là \(2,5,8,11\), nhưng thứ tự được xáo trộn ngẫu nhiên. Ở vị trí thứ ba, ba phần tử đầu có ba thứ hạng có thể chiếm vị trí cuối một cách đối xứng. Phần tử thứ ba là lớn nhất trong ba phần tử đầu với xác suất:

\[
P(I_3=1)=\frac13.
\]

Không cần biết giá trị cụ thể của phần tử nào xuất hiện; điều quan trọng là thứ hạng của nó trong tiền tố có phân bố đều.

### 3.2. Xác suất vị trí i không tạo kỷ lục

Lấy biến cố đối:

\[
P(I_i=0)=1-\frac1i=\frac{i-1}{i}.
\]

Vị trí càng về sau thì xác suất tạo kỷ lục mới càng nhỏ. Một phần tử ở vị trí muộn phải vượt qua nhiều phần tử trước đó, nên cơ hội trở thành cực đại mới giảm theo \(1/i\).

## 4. Kỳ vọng số kỷ lục cao

Gọi tổng số kỷ lục cao trong dãy là:

\[
R_n=\sum_{i=1}^{n}I_i.
\]

Dùng tính tuyến tính của kỳ vọng:

\[
E[R_n]
=
E\left[\sum_{i=1}^{n}I_i\right]
=
\sum_{i=1}^{n}E[I_i].
\]

Vì \(I_i\) là biến chỉ báo, \(E[I_i]=P(I_i=1)=1/i\). Do đó:

\[
\boxed{
E[R_n]
=
\sum_{i=1}^{n}\frac1i
=
H_n.
}
\]

Đây là số điều hòa thứ \(n\).

### 4.1. Xấp xỉ tiệm cận

Số điều hòa có khai triển:

\[
H_n
=
\ln n+\gamma+\frac{1}{2n}
-\frac{1}{12n^2}
+O\left(\frac1{n^4}\right),
\]

trong đó \(\gamma\) là hằng số Euler–Mascheroni, xấp xỉ \(0.57721\).

Vì vậy:

\[
\boxed{E[R_n]=\Theta(\log n).}
\]

Nếu không cần hằng số chính xác, có thể dùng tích phân để thấy:

\[
\ln(n+1)\le H_n\le1+\ln n.
\]

Như vậy, số lần cập nhật cực đại kỳ vọng tăng rất chậm theo kích thước đầu vào.

### 4.2. Số lần ghi đè cực đại

Phần tử đầu tiên khởi tạo **best**, không phải ghi đè một giá trị đã có. Nếu chỉ đếm số lần cập nhật sau khởi tạo, gọi \(U_n\), thì:

\[
U_n=R_n-1.
\]

Do đó:

\[
\boxed{
E[U_n]=H_n-1=\Theta(\log n).
}
\]

Cần nêu rõ đang đếm số kỷ lục gồm phần tử đầu hay chỉ số lần thay đổi giá trị cực đại sau khởi tạo. Hai đại lượng lệch nhau đúng một đơn vị.

## 5. Kỳ vọng số kỷ lục thấp

Lập luận tương tự áp dụng cho cực tiểu.

Gọi \(J_i=1\) nếu phần tử ở vị trí \(i\) nhỏ hơn mọi phần tử đứng trước, và \(J_i=0\) nếu không. Trong \(i\) phần tử đầu, phần tử nhỏ nhất có xác suất \(1/i\) nằm ở vị trí cuối:

\[
P(J_i=1)=\frac1i.
\]

Gọi \(L_n\) là số kỷ lục thấp, bao gồm phần tử đầu tiên. Khi đó:

\[
\boxed{
E[L_n]=H_n.
}
\]

Nếu chỉ đếm số lần cập nhật biến cực tiểu sau khi khởi tạo:

\[
E[\text{số lần cập nhật min}]=H_n-1.
\]

Cực đại và cực tiểu có cùng kỳ vọng số kỷ lục, do tính đối xứng của thứ hạng trong hoán vị ngẫu nhiên.

## 6. Theo dõi cả cực đại lẫn cực tiểu

Ta có thể tìm đồng thời:

\[
M_i=\max(a_1,\ldots,a_i),
\qquad
m_i=\min(a_1,\ldots,a_i).
\]

Khởi tạo cả hai bằng phần tử đầu tiên. Với mỗi phần tử tiếp theo:

- Nếu nó lớn hơn \(M_{i-1}\), cập nhật cực đại.
- Nếu nó nhỏ hơn \(m_{i-1}\), cập nhật cực tiểu.

Vì các khóa phân biệt, ở một vị trí \(i\ge2\), phần tử mới không thể đồng thời lớn hơn cực đại cũ và nhỏ hơn cực tiểu cũ. Hai biến cố cập nhật loại trừ nhau.

Xác suất cập nhật cực đại là \(1/i\), xác suất cập nhật cực tiểu cũng là \(1/i\). Do đó xác suất cập nhật ít nhất một trong hai cực trị là:

\[
P(\text{có cập nhật tại }i)=\frac2i,
\qquad i\ge2.
\]

Gọi \(U_i^{\text{both}}\) là biến chỉ báo có cập nhật cực đại hoặc cực tiểu tại vị trí \(i\). Tổng số lần cập nhật sau khởi tạo là:

\[
U_n^{\text{both}}=\sum_{i=2}^{n}U_i^{\text{both}}.
\]

Suy ra:

\[
\begin{aligned}
E[U_n^{\text{both}}]
&=\sum_{i=2}^{n}\frac2i\\
&=2(H_n-1).
\end{aligned}
\]

Vậy:

\[
\boxed{
E[U_n^{\text{both}}]=2(H_n-1)=\Theta(\log n).
}
\]

Nếu đếm hai phép gán ban đầu **min = A[1]** và **max = A[1]** như hai lần khởi tạo, tổng số lần gán vào hai biến có kỳ vọng:

\[
2+2(H_n-1)=2H_n.
\]

Nếu đếm số vị trí tạo ra một kỷ lục cực trị, trong đó vị trí đầu chỉ tính một lần dù nó khởi tạo cả hai biến, kỳ vọng là:

\[
1+2(H_n-1)=2H_n-1.
\]

Ba cách đếm này khác nhau ở quy ước, nên cần xác định đại lượng trước khi báo cáo kết quả.

## 7. Phương sai và tính độc lập của các kỷ lục cao

Kỳ vọng mô tả số kỷ lục trung bình. Ta có thể mô tả độ dao động bằng phương sai.

Với hoán vị ngẫu nhiên đều của các khóa phân biệt, các biến chỉ báo kỷ lục cao:

\[
I_1,I_2,\ldots,I_n
\]

là các biến Bernoulli độc lập, với:

\[
P(I_i=1)=\frac1i.
\]

Một cách hiểu là xem thứ hạng tương đối của phần tử thứ \(i\) trong tiền tố \(1,\ldots,i\). Thứ hạng này phân bố đều trên \(1,\ldots,i\), và dãy thứ hạng tương đối của các vị trí có thể được xem như các lựa chọn độc lập trong các tập kích thước tương ứng. Kỷ lục cao xảy ra đúng khi thứ hạng tương đối là lớn nhất.

### 7.1. Phương sai số kỷ lục cao

Vì:

\[
R_n=\sum_{i=1}^{n}I_i
\]

và các \(I_i\) độc lập:

\[
\operatorname{Var}(R_n)
=
\sum_{i=1}^{n}\operatorname{Var}(I_i).
\]

Một biến Bernoulli có phương sai \(p(1-p)\). Do đó:

\[
\begin{aligned}
\operatorname{Var}(R_n)
&=\sum_{i=1}^{n}
\frac1i\left(1-\frac1i\right)\\
&=\sum_{i=1}^{n}\left(\frac1i-\frac1{i^2}\right).
\end{aligned}
\]

Suy ra:

\[
\boxed{
\operatorname{Var}(R_n)
=
H_n-H_n^{(2)},
}
\]

trong đó:

\[
H_n^{(2)}=\sum_{i=1}^{n}\frac1{i^2}.
\]

Khi \(n\) lớn, \(H_n\sim\ln n+\gamma\) và \(H_n^{(2)}\) tiến đến \(\pi^2/6\). Vì vậy:

\[
\operatorname{Var}(R_n)=\ln n+O(1).
\]

Độ lệch chuẩn có bậc:

\[
\sigma(R_n)=\Theta(\sqrt{\log n}).
\]

### 7.2. Vì sao tính độc lập hữu ích?

Tính tuyến tính của kỳ vọng không cần độc lập. Chỉ cần biết xác suất từng vị trí tạo kỷ lục là đủ để suy ra \(E[R_n]=H_n\).

Nhưng khi tính phương sai bằng tổng phương sai riêng lẻ, ta cần kiểm soát hiệp phương sai. Tính độc lập của các chỉ báo kỷ lục cao làm các hiệp phương sai bằng 0, giúp công thức phương sai rút gọn thành tổng:

\[
\sum_i\frac1i\left(1-\frac1i\right).
\]

Không nên suy luận rằng mọi biến cố liên quan đến kỷ lục cao và thấp đều độc lập với nhau. Tính độc lập nêu trên áp dụng cho dãy chỉ báo kỷ lục cao; các chỉ báo cao và thấp tại cùng một vị trí loại trừ nhau.

## 8. Phân bố của số kỷ lục cao

Vì các chỉ báo độc lập và \(I_i\sim\operatorname{Bernoulli}(1/i)\), hàm sinh xác suất của \(R_n\) là:

\[
\begin{aligned}
E[z^{R_n}]
&=E\left[z^{\sum_i I_i}\right]\\
&=\prod_{i=1}^{n}E[z^{I_i}]\\
&=\prod_{i=1}^{n}
\left(1-\frac1i+\frac zi\right)\\
&=\prod_{i=1}^{n}\left(1+\frac{z-1}{i}\right).
\end{aligned}
\]

Do đó:

\[
\boxed{
E[z^{R_n}]
=
\frac{z(z+1)(z+2)\cdots(z+n-1)}{n!}.
}
\]

Các hệ số của đa thức này liên hệ với số Stirling không dấu loại một. Cụ thể:

\[
P(R_n=r)=\frac{c(n,r)}{n!},
\]

trong đó \(c(n,r)\) là số hoán vị của \(n\) phần tử có đúng \(r\) chu trình, cũng bằng số hoán vị có đúng \(r\) kỷ lục trái sang phải.

Không cần dùng công thức Stirling để chứng minh kỳ vọng, nhưng nó cho biết phân bố đầy đủ của số kỷ lục, không chỉ trung bình.

### 8.1. Xác suất có đúng một kỷ lục cao

Có đúng một kỷ lục cao khi phần tử đầu tiên là phần tử lớn nhất toàn dãy. Trong hoán vị đều, mỗi phần tử có xác suất \(1/n\) là lớn nhất và vị trí của nó đều nhau. Vì thế:

\[
P(R_n=1)=\frac1n.
\]

Điều này cũng có thể suy ra từ tính độc lập:

\[
\begin{aligned}
P(R_n=1)
&=\prod_{i=2}^{n}\left(1-\frac1i\right)\\
&=\prod_{i=2}^{n}\frac{i-1}{i}\\
&=\frac1n.
\end{aligned}
\]

### 8.2. Xác suất có nhiều kỷ lục

Hàm sinh cho phép tính các xác suất \(P(R_n=r)\) bằng cách khai triển đa thức. Trong thực hành, ta thường chỉ cần kỳ vọng và phương sai; phân bố đầy đủ hữu ích khi muốn đánh giá xác suất một lần chạy có số lần cập nhật vượt ngưỡng cụ thể.

## 9. Ví dụ cụ thể: quét một hoán vị

Xét dãy:

\[
(4,1,7,3,9,2,8,6,10,5).
\]

Các kỷ lục cao lần lượt là:

- Vị trí 1: giá trị 4, kỷ lục đầu tiên.
- Vị trí 3: giá trị 7, lớn hơn cực đại trước đó là 4.
- Vị trí 5: giá trị 9, lớn hơn cực đại trước đó là 7.
- Vị trí 9: giá trị 10, lớn hơn cực đại trước đó là 9.

Vậy số kỷ lục cao bao gồm phần tử đầu là:

\[
R_{10}=4.
\]

Số lần ghi đè biến cực đại sau khởi tạo là 3.

Các kỷ lục thấp là:

- Vị trí 1: giá trị 4.
- Vị trí 2: giá trị 1.

Do đó \(L_{10}=2\), và chỉ có một lần cập nhật cực tiểu sau khởi tạo.

Ví dụ này chỉ minh họa cách đếm. Không phải mọi hoán vị 10 phần tử đều có đúng 4 kỷ lục cao; giá trị kỳ vọng là:

\[
E[R_{10}]=H_{10}\approx2.929.
\]

Số kỷ lục của một lần chạy có thể lớn hơn hoặc nhỏ hơn kỳ vọng.

## 10. Ví dụ tính kỳ vọng với n cụ thể

Với \(n=5\):

\[
H_5=1+\frac12+\frac13+\frac14+\frac15
=\frac{137}{60}
\approx2.2833.
\]

Vì vậy:

- Số kỷ lục cao kỳ vọng, tính cả phần tử đầu: khoảng 2.2833.
- Số lần cập nhật cực đại sau khởi tạo kỳ vọng: khoảng 1.2833.
- Số kỷ lục thấp kỳ vọng: khoảng 2.2833.
- Số lần cập nhật cực tiểu sau khởi tạo kỳ vọng: khoảng 1.2833.
- Tổng số lần cập nhật min và max sau khởi tạo kỳ vọng: khoảng 2.5667.

Số lượng là biến nguyên trong mỗi lần chạy; kỳ vọng có thể là số thập phân vì nó là trung bình có trọng số trên nhiều hoán vị.

## 11. Chi phí so sánh và chi phí cập nhật

Đây là điểm dễ nhầm nhất của bài toán.

### 11.1. Tìm cực đại

Thuật toán tìm max thực hiện một phép so sánh ở mỗi vị trí từ 2 đến \(n\). Vì vậy:

\[
C_{\text{compare}}=n-1.
\]

Số lần cập nhật sau khởi tạo là \(R_n-1\), nên:

\[
E[C_{\text{update}}]=H_n-1.
\]

Nếu một phép so sánh và một phép ghi có chi phí khác nhau, có thể mô hình hóa:

\[
C_{\text{total}}
=
c_{\text{cmp}}(n-1)
+
c_{\text{write}}(R_n-1)
+
c_{\text{read}}n.
\]

Lấy kỳ vọng:

\[
E[C_{\text{total}}]
=
c_{\text{cmp}}(n-1)
+
c_{\text{write}}(H_n-1)
+
c_{\text{read}}n.
\]

Nếu đọc và so sánh đều có chi phí hằng số dương, số hạng tuyến tính chi phối và tổng thời gian vẫn là \(\Theta(n)\).

### 11.2. Tìm cả min và max bằng hai phép kiểm tra

Mã giả:

~~~text
FIND_MIN_MAX(A):
    min_value = A[1]
    max_value = A[1]

    min_updates = 0
    max_updates = 0

    for i = 2 to n:
        if A[i] > max_value:
            max_value = A[i]
            max_updates = max_updates + 1

        if A[i] < min_value:
            min_value = A[i]
            min_updates = min_updates + 1

    return min_value, max_value, min_updates, max_updates
~~~

Cách viết này luôn thực hiện hai phép so sánh ở mỗi vị trí sau phần tử đầu, nên có \(2(n-1)\) phép so sánh. Số lần cập nhật kỳ vọng của hai biến là:

\[
2(H_n-1).
\]

### 11.3. Tìm cả min và max bằng nhánh if/else

Với các khóa phân biệt, nếu phần tử mới lớn hơn cực đại thì nó chắc chắn không nhỏ hơn cực tiểu. Có thể viết:

~~~text
for i = 2 to n:
    if A[i] > max_value:
        max_value = A[i]
    else if A[i] < min_value:
        min_value = A[i]
~~~

Tại vị trí \(i\):

- Nếu là kỷ lục cao, chỉ cần một phép so sánh.
- Nếu không là kỷ lục cao, thực hiện thêm phép so sánh với cực tiểu.

Xác suất là kỷ lục cao bằng \(1/i\). Vì vậy, số phép so sánh kỳ vọng ở vị trí \(i\) là:

\[
1\cdot\frac1i+2\cdot\left(1-\frac1i\right)
=2-\frac1i.
\]

Tổng số phép so sánh kỳ vọng:

\[
\begin{aligned}
E[C_{\text{compare}}]
&=\sum_{i=2}^{n}\left(2-\frac1i\right)\\
&=2(n-1)-(H_n-1)\\
&=2n-1-H_n.
\end{aligned}
\]

Đây là phân tích cho đúng đoạn mã if/else trên, không phải cận tối ưu cho mọi thuật toán tìm đồng thời min và max. Có thể dùng chiến lược ghép cặp phần tử để giảm số phép so sánh trong trường hợp tổng quát.

### 11.4. Tóm tắt các đại lượng

| Thuật toán và đại lượng | Giá trị hoặc kỳ vọng |
|---|---:|
| Tìm max: số phép so sánh | \(n-1\) |
| Tìm max: số kỷ lục gồm phần tử đầu | \(H_n\) |
| Tìm max: số lần cập nhật sau khởi tạo | \(H_n-1\) |
| Tìm min: số kỷ lục gồm phần tử đầu | \(H_n\) |
| Tìm min: số lần cập nhật sau khởi tạo | \(H_n-1\) |
| Tìm cả min và max: cập nhật sau khởi tạo | \(2(H_n-1)\) |
| Min/max với hai phép if riêng: số so sánh | \(2(n-1)\) |
| Min/max với if/else đã nêu: số so sánh kỳ vọng | \(2n-1-H_n\) |

## 12. Vì sao thứ tự ngẫu nhiên làm giảm số lần cập nhật?

Một phần tử ở vị trí \(i\) chỉ tạo kỷ lục cao nếu nó là lớn nhất trong toàn bộ tiền tố dài \(i\). Trong hoán vị ngẫu nhiên đều, mỗi phần tử trong tiền tố có cơ hội ngang nhau là cực đại. Vì vậy xác suất vị trí cuối cùng là cực đại giảm như \(1/i\).

Các xác suất này tạo thành chuỗi:

\[
1,\frac12,\frac13,\ldots,\frac1n.
\]

Cộng chúng lại cho tổng điều hòa, tăng theo \(\log n\). Do đó, càng về cuối dãy, khả năng phải ghi lại cực đại càng nhỏ.

Điều này là một kết quả về **thứ hạng tương đối**, không phụ thuộc khoảng cách số học giữa các giá trị. Dãy có giá trị rất lớn hoặc rất nhỏ vẫn có cùng phân bố số kỷ lục nếu thứ tự thứ hạng là hoán vị đều.

## 13. Điều gì xảy ra nếu thứ tự không ngẫu nhiên?

Cận kỳ vọng \(H_n\) phụ thuộc giả định hoán vị đều. Với một thứ tự tùy ý, số kỷ lục có thể khác nhiều.

### 13.1. Dãy tăng dần

Nếu:

\[
a_1<a_2<\cdots<a_n,
\]

mọi phần tử đều là kỷ lục cao. Khi đó:

\[
R_n=n.
\]

Thuật toán cập nhật cực đại \(n-1\) lần sau khởi tạo.

### 13.2. Dãy giảm dần

Nếu:

\[
a_1>a_2>\cdots>a_n,
\]

chỉ phần tử đầu là kỷ lục cao:

\[
R_n=1.
\]

Thuật toán không cần cập nhật cực đại sau khởi tạo.

Ngược lại, mọi phần tử là kỷ lục thấp.

### 13.3. Đầu vào do đối thủ chọn

Nếu đầu vào được chọn có chủ đích để tạo nhiều cập nhật, đối thủ có thể cung cấp dãy tăng dần và buộc thuật toán cập nhật cực đại ở mọi vị trí.

Do đó:

- Cận xấu nhất số lần cập nhật max là \(n-1\).
- Kỳ vọng \(H_n-1\) chỉ đúng khi thứ tự ngẫu nhiên đều theo mô hình.
- Không được báo cáo cận kỳ vọng như một bảo đảm cho mọi đầu vào.

## 14. Xáo trộn đầu vào để tạo thứ tự ngẫu nhiên

Nếu dãy đầu vào cố định và có thể được chọn theo cách bất lợi, thuật toán có thể xáo trộn dãy trước khi quét.

Một phép xáo trộn Fisher–Yates tạo hoán vị đều:

~~~text
FISHER_YATES(A):
    for i = n downto 2:
        j = random_integer(1, i)
        swap A[i], A[j]
~~~

Ở mỗi bước, chọn đều một vị trí trong phần chưa cố định. Với bộ sinh số ngẫu nhiên đều, mỗi hoán vị có xác suất như nhau.

Sau khi xáo trộn, kỳ vọng số kỷ lục cao là \(H_n\), bất kể thứ tự ban đầu của các khóa phân biệt.

### 14.1. Chi phí xáo trộn

Fisher–Yates thực hiện \(n-1\) lần chọn chỉ số và tối đa \(n-1\) lần đổi chỗ, nên có thời gian \(\Theta(n)\) và bộ nhớ phụ \(O(1)\) nếu xáo trộn tại chỗ.

Nếu mục tiêu chỉ là tìm max chính xác, xáo trộn rồi quét vẫn tốn \(\Theta(n)\) thời gian. Số lần cập nhật kỳ vọng giảm, nhưng chi phí xáo trộn và đọc toàn bộ phần tử vẫn tồn tại.

Xáo trộn hữu ích khi:

- Cần giảm số lần ghi hoặc cập nhật trạng thái đắt hơn phép đọc.
- Thuật toán tiếp theo cũng hưởng lợi từ thứ tự ngẫu nhiên.
- Muốn phân tích hành vi kỳ vọng độc lập với thứ tự đầu vào ban đầu.
- Cần tránh các trường hợp thứ tự đặc biệt gây nhiều cập nhật.

Không nên xáo trộn chỉ để tuyên bố tìm cực trị nhanh hơn về bậc tiệm cận nếu chi phí đọc và so sánh vẫn chi phối.

### 14.2. Tránh phép xáo trộn có thiên lệch

Không nên chọn một vị trí ngẫu nhiên độc lập từ toàn bộ dãy rồi đổi với từng vị trí theo cách tùy tiện; một số hoán vị có thể có nhiều cách sinh hơn những hoán vị khác.

Fisher–Yates yêu cầu ở bước \(i\), chọn đều trong đúng đoạn chưa cố định. Nếu bộ sinh số ngẫu nhiên có thiên lệch modulo, phép chọn chỉ số cũng có thể làm phân bố hoán vị lệch. Khi cần chứng minh xác suất, giả định bộ sinh tạo số nguyên đều trong miền yêu cầu phải được nêu rõ.

## 15. Phân bố kỷ lục và giới hạn xác suất

Kỳ vọng \(H_n\) không cho biết mọi lần chạy đều có gần \(H_n\) kỷ lục. Ta có thể dùng phương sai:

\[
\operatorname{Var}(R_n)=H_n-H_n^{(2)}=O(\log n).
\]

Theo bất đẳng thức Chebyshev, với \(t>0\):

\[
P(|R_n-H_n|\ge t)
\le
\frac{\operatorname{Var}(R_n)}{t^2}.
\]

Do đó:

\[
P(|R_n-H_n|\ge t)
\le
\frac{H_n-H_n^{(2)}}{t^2}.
\]

Ví dụ, chọn \(t=\sqrt{c\log n}\) với \(c>0\), ta thu được một cận xác suất có dạng hằng số chia cho \(c\), vì phương sai có bậc \(\log n\).

Cận Chebyshev thường khá lỏng. Vì \(R_n\) là tổng các biến Bernoulli độc lập với các xác suất khác nhau, có thể dùng các bất đẳng thức tập trung cho tổng biến Bernoulli để thu cận đuôi mũ quanh kỳ vọng. Chẳng hạn, với \(0<\varepsilon\le1\), dạng Chernoff cho tổng biến Bernoulli cho:

\[
P(R_n\ge(1+\varepsilon)H_n)
\le
\exp\left(-\frac{\varepsilon^2H_n}{3}\right).
\]

Tương tự:

\[
P(R_n\le(1-\varepsilon)H_n)
\le
\exp\left(-\frac{\varepsilon^2H_n}{2}\right).
\]

Các cận này cho thấy số kỷ lục tập trung quanh giá trị kỳ vọng theo thang \(\log n\). Khi dùng cận tập trung, cần giữ đúng giả định các chỉ báo kỷ lục cao độc lập trong hoán vị ngẫu nhiên đều.

## 16. Biến thể: tìm cực trị trong một tiền tố hoặc đoạn

Không nhất thiết phải quét từ vị trí đầu tiên. Xét các vị trí từ \(a\) đến \(b\), và hỏi có bao nhiêu lần phần tử tại vị trí \(i\) vượt mọi phần tử trước nó trong toàn dãy.

Nếu xét kỷ lục tương đối trong riêng đoạn \(A[a..b]\), ta có:

\[
P(\text{vị trí }i\text{ là kỷ lục của đoạn})
=\frac{1}{i-a+1}.
\]

Do đó, số kỷ lục cao kỳ vọng trong đoạn dài \(m=b-a+1\) là:

\[
H_m.
\]

Nếu vẫn so sánh với toàn bộ tiền tố từ vị trí 1, xác suất ở vị trí \(i\) là \(1/i\), không phải \(1/(i-a+1)\). Cần xác định tập phần tử dùng làm mốc so sánh.

## 17. Biến thể: thứ hạng ngẫu nhiên và phá hòa

Với các khóa trùng, có thể gắn thêm một chỉ số ngẫu nhiên hoặc một mã duy nhất để tạo thứ tự toàn phần. Khi thứ tự toàn phần của \(n\) phần tử là hoán vị đều, các công thức kỷ lục áp dụng cho thứ tự đã phá hòa.

Tuy nhiên, nếu bài toán chỉ quan tâm giá trị cực đại và dùng phép so sánh nghiêm ngặt, phần tử trùng giá trị cực đại không tạo cập nhật. Khi đó số lần cập nhật có thể thấp hơn mô hình khóa phân biệt. Không nên áp dụng \(1/i\) nếu không có giả định đối xứng phù hợp cho thứ hạng.

Một cách phân tích là nhóm các giá trị bằng nhau và xét xác suất giá trị lớn nhất trong tiền tố xuất hiện lần đầu tại vị trí hiện tại. Xác suất này phụ thuộc số lần lặp của từng giá trị, nên không còn đơn giản là \(1/i\).

## 18. Mô phỏng kiểm tra số lần kỷ lục

Có thể dùng mô phỏng để quan sát số lần cập nhật trên các hoán vị ngẫu nhiên.

~~~text
COUNT_RECORDS(A):
    best = A[1]
    records = 1

    for i = 2 to n:
        if A[i] > best:
            best = A[i]
            records = records + 1

    return records

EXPERIMENT(n, repetitions):
    total = 0

    repeat repetitions times:
        A = [1, 2, ..., n]
        shuffle_uniformly(A)
        total = total + COUNT_RECORDS(A)

    return total / repetitions
~~~

Trung bình mô phỏng nên tiến gần:

\[
H_n.
\]

Có thể kiểm tra riêng từng vị trí \(i\): tỷ lệ thí nghiệm mà vị trí đó là kỷ lục cao nên gần \(1/i\).

Mô phỏng không thay thế chứng minh xác suất. Với số lần lặp hữu hạn, trung bình mẫu có sai số; kết quả thực nghiệm chỉ là kiểm tra độc lập cho công thức lý thuyết và cài đặt.

## 19. Cách trình bày một phân tích kỷ lục hoàn chỉnh

Khi giải bài toán tương tự, có thể theo quy trình:

1. **Xác định thứ tự ngẫu nhiên:** đầu vào có hoán vị đều hay thuật toán tự xáo trộn?
2. **Xác định khóa:** các khóa có phân biệt không? Nếu trùng, quy tắc phá hòa là gì?
3. **Định nghĩa kỷ lục:** kỷ lục cao, kỷ lục thấp hay cả hai?
4. **Định nghĩa biến chỉ báo:** \(I_i=1\) khi vị trí \(i\) tạo kỷ lục.
5. **Tính xác suất từng vị trí:** dùng đối xứng thứ hạng để suy ra \(P(I_i=1)=1/i\).
6. **Cộng kỳ vọng:** dùng tính tuyến tính để được \(H_n\).
7. **Tách khởi tạo và cập nhật:** quyết định phần tử đầu có được tính là kỷ lục hay không.
8. **Nếu cần phương sai:** kiểm tra tính độc lập của các chỉ báo hoặc tính hiệp phương sai.
9. **Tách chi phí:** so sánh, đọc, ghi, xáo trộn và bộ nhớ.
10. **Nêu giới hạn:** cận kỳ vọng không phải cận xấu nhất cho mọi thứ tự.

## 20. Những lỗi thường gặp

- **Nhầm xác suất kỷ lục với xác suất một giá trị cố định là lớn nhất.** Ở vị trí \(i\), xác suất phần tử cuối là lớn nhất trong tiền tố bằng \(1/i\) do đối xứng thứ hạng.
- **Quên điều kiện hoán vị ngẫu nhiên đều.** Nếu thứ tự có thiên lệch hoặc do đối thủ chọn, kỳ vọng \(H_n\) có thể không đúng.
- **Tính \(H_n\) nhưng không nói rõ có tính phần tử đầu hay không.** Số kỷ lục gồm phần tử đầu là \(H_n\); số cập nhật sau khởi tạo là \(H_n-1\).
- **Kết luận tổng thời gian là \(O(\log n)\).** Thuật toán vẫn phải đọc và so sánh \(\Theta(n)\) phần tử.
- **Cho rằng kỷ lục cao và thấp độc lập tại cùng vị trí.** Với khóa phân biệt và \(i\ge2\), hai biến cố loại trừ nhau.
- **Dùng tính độc lập mà không chứng minh hoặc nêu phạm vi.** Các chỉ báo kỷ lục cao độc lập trong hoán vị ngẫu nhiên; không thể tùy tiện mở rộng sang mọi biến cố cực trị.
- **Nhầm kỳ vọng với số lần cập nhật trong mọi lần chạy.** Một hoán vị cụ thể có thể có từ 1 đến \(n\) kỷ lục cao.
- **Bỏ qua chi phí xáo trộn.** Randomize đầu vào cũng tốn \(\Theta(n)\) thời gian.
- **Dùng phép xáo trộn thiên lệch.** Nếu hoán vị không đều, xác suất \(1/i\) có thể không còn đúng.
- **Bỏ qua khóa trùng.** Quy tắc so sánh nghiêm ngặt và cách phá hòa ảnh hưởng số lần cập nhật.
- **Đếm hai lần phần tử đầu khi tìm cả min và max.** Cần phân biệt số vị trí tạo kỷ lục với số phép gán vào hai biến.
- **Dùng phương sai mà quên hiệp phương sai.** Công thức tổng phương sai chỉ rút gọn như trên khi các chỉ báo kỷ lục cao độc lập.

## 21. Bài tập tự kiểm tra

1. Với hoán vị ngẫu nhiên của \(n\) khóa phân biệt, xác suất vị trí \(i\) là kỷ lục cao bằng bao nhiêu?
2. Vì sao phần tử lớn nhất trong \(i\) phần tử đầu có xác suất \(1/i\) nằm ở vị trí cuối?
3. Số kỷ lục cao kỳ vọng, tính cả phần tử đầu, là bao nhiêu?
4. Số lần cập nhật cực đại sau khi khởi tạo có kỳ vọng bao nhiêu?
5. Số kỷ lục thấp kỳ vọng là bao nhiêu?
6. Nếu theo dõi cả min và max, số lần cập nhật sau khởi tạo có kỳ vọng bao nhiêu?
7. Tìm max có bao nhiêu phép so sánh bất kể thứ tự đầu vào?
8. Vì sao kỳ vọng số lần cập nhật \(O(\log n)\) không làm tổng thời gian tìm max thành \(O(\log n)\)?
9. Viết công thức phương sai của số kỷ lục cao.
10. Xác suất có đúng một kỷ lục cao là bao nhiêu?
11. Nếu dãy tăng dần, số kỷ lục cao là bao nhiêu?
12. Nếu dãy giảm dần, số kỷ lục cao là bao nhiêu?
13. Fisher–Yates cần chọn chỉ số trong miền nào ở bước \(i\)?
14. Với một đoạn dài \(m\), số kỷ lục cao kỳ vọng khi chỉ xét bên trong đoạn là bao nhiêu?
15. Vì sao không thể tự động dùng xác suất \(1/i\) khi có nhiều khóa trùng?

**Đáp án gợi ý**

1. \(1/i\).
2. Do hoán vị đều, mỗi một trong \(i\) phần tử có xác suất như nhau là phần tử lớn nhất; chỉ có một phần tử lớn nhất.
3. \(H_n=\sum_{i=1}^n1/i\).
4. \(H_n-1\).
5. \(H_n\).
6. \(2(H_n-1)\), nếu đếm cập nhật sau hai phép khởi tạo.
7. Chính xác \(n-1\) phép so sánh với cách quét tuần tự.
8. Vì thuật toán vẫn đọc \(n\) phần tử và thực hiện \(n-1\) phép so sánh; chỉ số lần ghi đè cực trị có kỳ vọng logarithmic.
9. \(H_n-H_n^{(2)}\), với \(H_n^{(2)}=\sum_{i=1}^n1/i^2\).
10. \(1/n\), vì phần tử đầu phải là lớn nhất toàn dãy.
11. \(n\).
12. \(1\).
13. Chọn đều \(j\) trong \(1,\ldots,i\) khi đang xử lý vị trí \(i\) theo biến thể lặp từ cuối về đầu.
14. \(H_m\).
15. Vì xác suất phần tử cuối là giá trị cực đại phụ thuộc số lần lặp và quy tắc xử lý bằng nhau; các thứ hạng không còn đối xứng theo cách của khóa phân biệt.

## 22. Ghi nhớ

Trong một hoán vị ngẫu nhiên đều của \(n\) khóa phân biệt, phần tử ở vị trí \(i\) là kỷ lục cao với xác suất \(1/i\). Vì thế, số kỷ lục cao kỳ vọng là:

\[
E[R_n]=H_n=\Theta(\log n).
\]

Số lần cập nhật cực đại sau khởi tạo có kỳ vọng \(H_n-1\). Với cực tiểu, kết quả tương tự; nếu theo dõi cả hai cực trị, số lần cập nhật sau khởi tạo có kỳ vọng \(2(H_n-1)\).

Các kết quả này mô tả số lần thay đổi giá trị kỷ lục. Thuật toán quét vẫn cần \(\Theta(n)\) phép đọc và so sánh để bảo đảm tìm đúng cực trị. Khi áp dụng, hãy nêu rõ giả định hoán vị đều, cách xử lý khóa trùng, quy ước đếm phần tử đầu và chi phí xáo trộn nếu thuật toán tự tạo thứ tự ngẫu nhiên.
