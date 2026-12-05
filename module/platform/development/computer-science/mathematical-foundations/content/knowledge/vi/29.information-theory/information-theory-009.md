# Giới hạn nén không mất dữ liệu và độ dài mã trung bình

Nén không mất dữ liệu biến một nguồn thông tin thành chuỗi bit ngắn hơn trong khi vẫn cho phép khôi phục chính xác dữ liệu ban đầu. Một thuật toán nén tốt cần gán chuỗi bit ngắn cho những ký hiệu hoặc mẫu thường xuất hiện và chuỗi dài hơn cho những trường hợp hiếm. Tuy nhiên, việc chọn mã phải bảo đảm bộ giải mã có thể phân biệt ranh giới các mã và khôi phục duy nhất thông điệp.

Lý thuyết thông tin cho biết có giới hạn cơ bản đối với độ dài mã trung bình. Nếu nguồn có entropy \(H(X)\) bit trên mỗi ký hiệu, mọi mã giải mã duy nhất đều có độ dài trung bình ít nhất bằng entropy. Mặt khác, có thể xây dựng mã tiền tố với độ dài trung bình nhỏ hơn \(H(X)+1\) bit trên mỗi ký hiệu. Mã Huffman đạt độ dài trung bình nhỏ nhất trong lớp mã tiền tố nhị phân cho một phân phối ký hiệu đã biết. Khi mã hóa theo khối dài hơn, độ dài trung bình trên mỗi ký hiệu có thể tiến gần entropy hơn.

## 1. Nén không mất dữ liệu và mã hóa nguồn

### 1.1. Mục tiêu của nén không mất dữ liệu

Nén không mất dữ liệu (lossless compression) biểu diễn dữ liệu bằng ít bit hơn mà vẫn khôi phục chính xác chuỗi ban đầu. Nếu bộ mã hóa là \(E\) và bộ giải mã là \(D\), yêu cầu đúng đắn là:

\[
D(E(x))=x
\]

với mọi thông điệp x thuộc miền dữ liệu được hỗ trợ.

Ví dụ:

- Tệp văn bản có thể chứa nhiều ký tự khoảng trắng hoặc ký hiệu phổ biến.
- Ảnh không mất dữ liệu có thể tận dụng vùng màu lặp lại.
- Nhật ký máy chủ có thể chứa các trường và mẫu thông điệp lặp lại.
- Dữ liệu giao thức có thể có nhiều giá trị xuất hiện thường xuyên hơn những giá trị khác.

Nén không mất dữ liệu khác nén mất dữ liệu (lossy compression), trong đó bộ giải mã chỉ cần tạo ra bản gần giống theo một tiêu chí sai số. Với nén không mất dữ liệu, mọi bit thông tin cần thiết để khôi phục bản gốc đều phải được bảo toàn.

### 1.2. Mã hóa ký hiệu

Giả sử nguồn phát ra các ký hiệu từ bảng chữ cái hữu hạn:

\[
\mathcal{X}=\{x_1,x_2,\ldots,x_m\}.
\]

Một mã nhị phân gán cho mỗi ký hiệu \(x_i\) một từ mã \(c_i\) gồm các bit 0 và 1. Độ dài từ mã:

\[
l_i=|c_i|.
\]

Ví dụ:

| Ký hiệu | Từ mã | Độ dài |
|---|---|---:|
| A | 0 | 1 |
| B | 10 | 2 |
| C | 110 | 3 |
| D | 111 | 3 |

Chuỗi ký hiệu ABCD được mã hóa thành:

~~~text
0 10 110 111
~~~

hay chuỗi bit 010110111.

### 1.3. Xác suất xuất hiện

Gọi:

\[
p_i=P(X=x_i),\qquad
\sum_{i=1}^{m}p_i=1.
\]

Nếu ký hiệu \(x_i\) xuất hiện thường xuyên, ta thường muốn gán cho nó từ mã ngắn. Nếu ký hiệu hiếm, ta có thể gán từ mã dài hơn.

Độ dài mã trung bình:

\[
\boxed{
L=\sum_{i=1}^{m}p_i l_i.
}
\]

Đại lượng L có đơn vị bit trên mỗi ký hiệu nguồn. Đây là số bit trung bình cần để mã hóa một ký hiệu khi các xác suất \(p_i\) mô tả đúng nguồn.

### 1.4. Mã cố định và mã độ dài biến đổi

Với m ký hiệu, mã cố định cần ít nhất:

\[
\lceil\log_2m\rceil
\]

bit cho mỗi ký hiệu.

Mã độ dài biến đổi cho phép các ký hiệu có độ dài khác nhau. Nếu phân phối không đều, cách này có thể giảm độ dài trung bình.

Ví dụ, nếu A xuất hiện với xác suất 0,9 và B với xác suất 0,1, mã cố định một bit cho mỗi ký hiệu có độ dài trung bình 1 bit. Với nhiều ký hiệu hơn và phân phối lệch, mã biến độ dài có thể tiết kiệm rõ rệt.

## 2. Khi nào chuỗi mã giải mã được duy nhất?

### 2.1. Mã giải mã duy nhất

Một mã là giải mã duy nhất (uniquely decodable) nếu mọi chuỗi ký hiệu nguồn được mã hóa thành các chuỗi bit khác nhau. Nói cách khác, từ chuỗi bit đã nhận, bộ giải mã xác định được duy nhất dãy từ mã ban đầu.

Nếu hai cách phân đoạn chuỗi bit có thể tạo ra hai thông điệp nguồn khác nhau, mã không giải mã duy nhất.

### 2.2. Ví dụ về mã không giải mã duy nhất

Xét mã:

| Ký hiệu | Từ mã |
|---|---|
| A | 0 |
| B | 01 |
| C | 1 |

Chuỗi bit 01 có thể được phân đoạn thành:

- 01 → B.
- 0 rồi 1 → AC.

Vì vậy mã không giải mã duy nhất.

### 2.3. Mã tiền tố

Một mã là **mã tiền tố** (prefix-free code) nếu không có từ mã nào là tiền tố thực sự của một từ mã khác.

Ví dụ:

| Ký hiệu | Từ mã |
|---|---|
| A | 0 |
| B | 10 |
| C | 110 |
| D | 111 |

Không từ mã nào là tiền tố của từ mã khác. Vì vậy bộ giải mã có thể đọc bit từ trái sang phải và dừng ngay khi gặp một từ mã hoàn chỉnh.

### 2.4. Mã tiền tố luôn giải mã được duy nhất

Giả sử chuỗi bit bắt đầu bằng một từ mã. Do không có từ mã nào là tiền tố của từ mã khác, từ mã đầu tiên phải được xác định duy nhất. Bỏ phần đầu đó đi, lập luận tương tự áp dụng cho phần còn lại. Lặp lại cho đến hết chuỗi, ta nhận được duy nhất một dãy ký hiệu.

Do đó:

\[
\boxed{\text{Mã tiền tố}\Longrightarrow\text{mã giải mã duy nhất}.}
\]

Chiều ngược lại không đúng với từng cách gán từ mã cụ thể: có mã giải mã duy nhất nhưng không phải mã tiền tố. Tuy nhiên, với một tập độ dài thỏa điều kiện Kraft, có thể xây dựng một mã tiền tố có cùng các độ dài đó.

### 2.5. Mã tức thời

Mã tiền tố còn được gọi là mã tức thời (instantaneous code), vì khi đọc xong một từ mã, bộ giải mã biết ngay ký hiệu tương ứng mà không cần chờ các bit tiếp theo.

Thuộc tính này thuận lợi cho truyền dữ liệu theo luồng và giải mã tuần tự.

## 3. Cây mã nhị phân

### 3.1. Biểu diễn từ mã bằng cây

Một mã tiền tố nhị phân có thể được biểu diễn bằng cây nhị phân:

- Mỗi cạnh trái mang nhãn 0.
- Mỗi cạnh phải mang nhãn 1.
- Từ gốc đến một nút tạo thành chuỗi bit.
- Các lá là từ mã của ký hiệu.

Ví dụ:

~~~text
             (root)
             /    \
          0 /      \ 1
           A        *
                   / \
                0 /   \ 1
                 B     *
                      / \
                   0 /   \ 1
                    C     D
~~~

Các đường từ gốc đến lá lần lượt tạo mã 0, 10, 110 và 111.

### 3.2. Vì sao lá không thể nằm trên đường đến lá khác?

Nếu một ký hiệu được gán cho nút trong, đường đến nút đó sẽ là tiền tố của đường đến một lá hậu duệ. Khi đó từ mã của ký hiệu thứ nhất là tiền tố của từ mã thứ hai, vi phạm tính tiền tố.

Vì vậy, trong cây mã tiền tố, mọi từ mã phải nằm tại lá.

### 3.3. Độ dài từ mã và độ sâu

Độ dài từ mã \(l_i\) chính là độ sâu của lá tương ứng trong cây. Một từ mã càng dài thì lá càng sâu.

Bài toán thiết kế mã trở thành bài toán chọn vị trí các lá sao cho:

- Mỗi ký hiệu có đúng một lá.
- Cây không có lá là tổ tiên của lá khác.
- Tổng có trọng số các độ sâu là nhỏ nhất:

\[
L=\sum_i p_i l_i.
\]

## 4. Bất đẳng thức Kraft

### 4.1. Phát biểu cho mã nhị phân tiền tố

Nếu một mã nhị phân tiền tố có các độ dài từ mã:

\[
l_1,l_2,\ldots,l_m,
\]

thì:

\[
\boxed{
\sum_{i=1}^{m}2^{-l_i}\leq1.
}
\]

Đây là bất đẳng thức Kraft.

### 4.2. Trực giác từ cây nhị phân

Ở độ sâu l, cây nhị phân đầy đủ có \(2^l\) vị trí. Một lá ở độ sâu \(l_i\) chiếm toàn bộ phần cây con bắt đầu tại lá đó. Khi quy tất cả lá về một độ sâu chung đủ lớn, mỗi lá chiếm một số vị trí tương ứng với \(2^{-l_i}\) phần của toàn cây.

Các lá của mã tiền tố không nằm trên đường tổ tiên–hậu duệ của nhau, nên các phần cây con chúng chiếm không chồng lấn. Tổng phần đã chiếm không thể vượt quá toàn bộ cây. Vì vậy tổng các đại lượng \(2^{-l_i}\) không vượt 1.

### 4.3. Điều kiện đủ

Với các số nguyên dương \(l_1,\ldots,l_m\), nếu:

\[
\sum_i2^{-l_i}\leq1,
\]

thì tồn tại một mã nhị phân tiền tố có đúng các độ dài đó.

Do đó, với độ dài nguyên dương, điều kiện Kraft vừa cần vừa đủ cho sự tồn tại của mã tiền tố.

### 4.4. Ví dụ kiểm tra

Với độ dài:

\[
(1,2,3,3),
\]

ta có:

\[
2^{-1}+2^{-2}+2^{-3}+2^{-3}
=\frac12+\frac14+\frac18+\frac18=1.
\]

Điều kiện Kraft được thỏa với dấu bằng. Một mã tương ứng là:

\[
0,\quad10,\quad110,\quad111.
\]

### 4.5. Ví dụ không thể là mã tiền tố

Xét ba độ dài:

\[
(1,1,2).
\]

Tổng Kraft:

\[
2^{-1}+2^{-1}+2^{-2}
=\frac54>1.
\]

Không tồn tại mã tiền tố nhị phân có cả ba độ dài này. Theo bất đẳng thức McMillan, cũng không tồn tại mã giải mã duy nhất với chính tập độ dài đó.

## 5. Bất đẳng thức Kraft–McMillan

### 5.1. Phát biểu

Bất đẳng thức Kraft được mở rộng cho mọi mã giải mã duy nhất. Với mã nhị phân giải mã duy nhất có độ dài \(l_1,\ldots,l_m\):

\[
\boxed{
\sum_i2^{-l_i}\leq1.
}
\]

Kết quả này được gọi là bất đẳng thức McMillan hoặc bất đẳng thức Kraft–McMillan.

### 5.2. Ý nghĩa

Mã tiền tố là một lớp con của mã giải mã duy nhất. Bất đẳng thức McMillan cho biết dù cho phép mã không tiền tố, các độ dài vẫn phải thỏa cùng một ràng buộc tổng.

Ngược lại, nếu một tập độ dài nguyên thỏa bất đẳng thức Kraft, ta có thể xây dựng mã tiền tố với những độ dài đó. Vì vậy, khi chỉ tối ưu độ dài trung bình, không cần tìm một mã giải mã duy nhất phức tạp hơn mã tiền tố.

### 5.3. Cơ số tổng quát

Với bảng chữ cái mã gồm D ký hiệu (D-ary code), bất đẳng thức tương ứng là:

\[
\boxed{
\sum_iD^{-l_i}\leq1.
}
\]

Ví dụ, mã tam phân dùng các ký hiệu 0, 1, 2 và có điều kiện:

\[
\sum_i3^{-l_i}\leq1.
\]

Trong bài học này, các ví dụ chính dùng mã nhị phân.

## 6. Entropy của nguồn

### 6.1. Định nghĩa

Với biến ngẫu nhiên rời rạc X có xác suất \(p_i=P(X=x_i)\), entropy Shannon:

\[
\boxed{
H(X)=-\sum_{i=1}^{m}p_i\log_2p_i.
}
\]

Quy ước \(0\log_2 0=0\).

Entropy đo lượng thông tin trung bình hoặc mức bất định trung bình của một ký hiệu nguồn, với đơn vị bit trên mỗi ký hiệu.

### 6.2. Trường hợp đều

Nếu nguồn có m ký hiệu đồng xác suất:

\[
p_i=\frac1m,
\]

thì:

\[
\begin{aligned}
H(X)
&=-\sum_{i=1}^{m}\frac1m\log_2\frac1m\\
&=\log_2m.
\end{aligned}
\]

Entropy lớn nhất khi các ký hiệu đồng xác suất.

### 6.3. Trường hợp lệch

Nếu một ký hiệu xuất hiện với xác suất gần 1, nguồn dễ dự đoán hơn và entropy nhỏ. Nếu nhiều ký hiệu có xác suất gần bằng nhau, nguồn khó dự đoán hơn và entropy lớn hơn.

Ví dụ:

\[
P(A)=0.9,\qquad P(B)=0.1.
\]

Entropy:

\[
H(X)=-0.9\log_2 0.9-0.1\log_2 0.1
\approx0.469.
\]

Nguồn chỉ có hai ký hiệu nhưng entropy thấp hơn 1 bit vì A xuất hiện áp đảo.

### 6.4. Entropy không phải độ dài mã

Entropy được xác định bởi phân phối xác suất của nguồn. Độ dài mã trung bình phụ thuộc cách ta gán từ mã. Entropy là giới hạn lý thuyết mà độ dài mã trung bình của mã giải mã duy nhất không thể thấp hơn trong mô hình nguồn đã cho.

## 7. Giới hạn dưới: độ dài mã trung bình không nhỏ hơn entropy

### 7.1. Phát biểu

Với một nguồn rời rạc có xác suất \(p_i\) và một mã nhị phân giải mã duy nhất có độ dài \(l_i\), độ dài mã trung bình:

\[
L=\sum_i p_i l_i
\]

thỏa:

\[
\boxed{L\geq H(X).}
\]

Đây là giới hạn dưới cơ bản cho mã hóa nguồn không mất dữ liệu theo độ dài trung bình.

### 7.2. Chứng minh bằng bất đẳng thức Kraft–McMillan

Đặt:

\[
K=\sum_i2^{-l_i}.
\]

Theo bất đẳng thức Kraft–McMillan:

\[
0<K\leq1.
\]

Định nghĩa một phân phối xác suất phụ:

\[
q_i=\frac{2^{-l_i}}{K}.
\]

Khi đó \(\sum_iq_i=1\). Tính không âm của độ phân kỳ Kullback–Leibler:

\[
D(p\|q)=\sum_i p_i\log_2\frac{p_i}{q_i}\geq0.
\]

Thay \(q_i\):

\[
\begin{aligned}
D(p\|q)
&=\sum_i p_i\log_2p_i
-\sum_i p_i\log_2q_i\\
&=-H(X)
+\sum_i p_i(l_i+\log_2K)\\
&=-H(X)+L+\log_2K.
\end{aligned}
\]

Vì \(K\leq1\), nên \(\log_2K\leq0\). Từ \(D(p\|q)\geq0\):

\[
L-H(X)+\log_2K\geq0.
\]

Suy ra:

\[
L\geq H(X)-\log_2K\geq H(X).
\]

Vậy:

\[
\boxed{L\geq H(X).}
\]

### 7.3. Ý nghĩa

Nếu entropy nguồn là 1,8 bit trên mỗi ký hiệu, không có mã giải mã duy nhất nào có độ dài trung bình nhỏ hơn 1,8 bit trên mỗi ký hiệu khi mã hóa từng ký hiệu theo đúng mô hình phân phối đó.

Không có thuật toán nén không mất dữ liệu nào có thể vượt qua giới hạn thông tin này trên trung bình nếu không sử dụng thêm giả định, cấu trúc, dữ liệu phụ hoặc thay đổi cách tính nguồn.

### 7.4. Vì sao một tệp cụ thể vẫn có thể ngắn hơn entropy dự kiến?

Giới hạn \(L\geq H(X)\) nói về kỳ vọng theo phân phối nguồn và mô hình mã hóa. Một chuỗi cụ thể có thể ngắn hơn hoặc dài hơn độ dài trung bình. Một số tệp có cấu trúc đặc biệt có thể nén rất tốt; một số tệp gần ngẫu nhiên có thể không nén được hoặc còn dài hơn do phần tiêu đề và mô hình.

Giới hạn không khẳng định mọi thông điệp riêng lẻ đều cần ít nhất \(nH\) bit.

## 8. Giới hạn trên: mã Shannon

### 8.1. Chọn độ dài từ xác suất

Với mỗi ký hiệu có xác suất \(p_i>0\), chọn độ dài:

\[
\boxed{
l_i=\left\lceil-\log_2p_i\right\rceil.
}
\]

Độ dài càng ngắn khi xác suất càng lớn.

### 8.2. Kiểm tra điều kiện Kraft

Do:

\[
l_i\geq-\log_2p_i,
\]

ta có:

\[
2^{-l_i}\leq p_i.
\]

Cộng theo i:

\[
\sum_i2^{-l_i}\leq\sum_ip_i=1.
\]

Theo điều kiện đủ của Kraft, tồn tại mã tiền tố với các độ dài này. Đây là cơ sở của mã Shannon.

### 8.3. Cận độ dài trung bình

Vì:

\[
\left\lceil x\right\rceil<x+1,
\]

nên:

\[
l_i<-\log_2p_i+1.
\]

Nhân với \(p_i\), rồi cộng:

\[
\begin{aligned}
L
&=\sum_ip_il_i\\
&<-\sum_ip_i\log_2p_i+\sum_ip_i\\
&=H(X)+1.
\end{aligned}
\]

Do đó có thể xây dựng mã tiền tố thỏa:

\[
\boxed{
H(X)\leq L<H(X)+1.
}
\]

Đây là một kết quả quan trọng: mã độ dài biến đổi có thể tiến đến giới hạn entropy với sai khác nhỏ hơn một bit trên mỗi ký hiệu trong trường hợp mã Shannon theo từng ký hiệu.

### 8.4. Ví dụ phân phối hai ký hiệu

Với:

\[
P(A)=0.9,\qquad P(B)=0.1,
\]

độ dài Shannon:

\[
l_A=\lceil-\log_2 0.9\rceil=1,
\]

\[
l_B=\lceil-\log_2 0.1\rceil=4.
\]

Một mã tiền tố có thể là A = 0, B = 1000. Độ dài trung bình:

\[
L=0.9\cdot1+0.1\cdot4=1.3.
\]

Entropy khoảng 0,469 bit. Mã Shannon thỏa cận \(H\leq L<H+1\), nhưng khoảng cách còn khá lớn; mã Huffman cho mã A = 0, B = 1 với L = 1 bit.

Điều này cho thấy cận Shannon bảo đảm tồn tại mã tốt, nhưng không nhất thiết tạo ra mã tối ưu.

## 9. Mã Huffman và tối ưu độ dài trung bình

### 9.1. Bài toán tối ưu

Cho các ký hiệu có xác suất \(p_i\). Ta muốn chọn từ mã nhị phân tiền tố để tối thiểu hóa:

\[
\boxed{
L=\sum_i p_i l_i.
}
\]

Vì độ dài từ mã phải là số nguyên và thỏa điều kiện Kraft, việc chọn độ dài là một bài toán tối ưu rời rạc.

### 9.2. Thuật toán Huffman

Thuật toán Huffman xây dựng cây mã bằng cách lặp:

1. Tạo một nút lá cho mỗi ký hiệu, gắn trọng số bằng xác suất của ký hiệu.
2. Chọn hai nút có trọng số nhỏ nhất.
3. Ghép chúng thành một nút cha có trọng số bằng tổng hai trọng số.
4. Đưa nút cha trở lại tập đang xét.
5. Lặp đến khi chỉ còn một nút gốc.
6. Gán 0 và 1 cho hai nhánh mỗi nút; đường từ gốc đến lá là từ mã.

Hai ký hiệu có xác suất nhỏ nhất được đặt sâu hơn trong một cây mã tối ưu. Việc ghép chúng thành hai con của cùng một cha cho phép quy bài toán về một bài toán nhỏ hơn.

### 9.3. Ví dụ

Cho phân phối:

| Ký hiệu | Xác suất |
|---|---:|
| A | 0.40 |
| B | 0.30 |
| C | 0.20 |
| D | 0.10 |

Ghép D và C:

\[
0.10+0.20=0.30.
\]

Sau đó ghép nút trọng số 0,30 với B có trọng số 0,30:

\[
0.30+0.30=0.60.
\]

Cuối cùng ghép nút 0,60 với A có trọng số 0,40.

Một cây mã tương ứng có độ dài:

| Ký hiệu | Độ dài |
|---|---:|
| A | 1 |
| B | 2 |
| C | 3 |
| D | 3 |

Độ dài trung bình:

\[
\begin{aligned}
L
&=0.40\cdot1+0.30\cdot2\\
&\quad+0.20\cdot3+0.10\cdot3\\
&=1.90\text{ bit/ký hiệu}.
\end{aligned}
\]

Entropy nguồn:

\[
\begin{aligned}
H(X)
={}&-0.4\log_2 0.4-0.3\log_2 0.3\\
&-0.2\log_2 0.2-0.1\log_2 0.1\\
\approx{}&1.8464\text{ bit/ký hiệu}.
\end{aligned}
\]

Mã Huffman có độ dài trung bình 1,90 bit, lớn hơn entropy nhưng gần giới hạn dưới.

### 9.4. Tính tối ưu của Huffman

Với xác suất ký hiệu đã biết và mã nhị phân tiền tố, thuật toán Huffman tạo mã có độ dài trung bình nhỏ nhất trong lớp mã đó.

Do bất đẳng thức McMillan và điều kiện Kraft, tối ưu theo độ dài cũng không thể được cải thiện bằng một mã giải mã duy nhất có cùng mô hình nguồn. Vì vậy Huffman là lựa chọn tối ưu cho mã tiền tố nhị phân theo từng ký hiệu.

### 9.5. Giới hạn của Huffman

- Độ dài từ mã là số nguyên, nên thường không thể đạt đúng entropy.
- Mã Huffman cổ điển dùng xác suất ký hiệu riêng lẻ và không tự khai thác phụ thuộc giữa các ký hiệu.
- Cần biết hoặc ước lượng phân phối nguồn.
- Nếu xác suất thay đổi theo thời gian, mã tĩnh có thể kém hiệu quả.
- Với nguồn có entropy thấp nhưng phụ thuộc mạnh theo chuỗi, mã hóa theo khối hoặc mã số học có thể tiến gần giới hạn hơn.

## 10. Mã theo khối và tiến gần entropy

### 10.1. Mã hóa từng ký hiệu

Mã Huffman từng ký hiệu gán một từ mã cho mỗi ký hiệu nguồn. Sai khác giữa độ dài nguyên và giá trị lý tưởng \(-\log_2p_i\) có thể làm độ dài trung bình lớn hơn entropy.

### 10.2. Gom nhiều ký hiệu thành một khối

Thay vì mã hóa từng ký hiệu, ta có thể mã hóa các khối dài n:

\[
(X_1,X_2,\ldots,X_n).
\]

Nếu nguồn độc lập và cùng phân phối (i.i.d.), xác suất một khối:

\[
P(x_1,\ldots,x_n)=\prod_{j=1}^{n}P(X_j=x_j).
\]

Entropy của khối:

\[
H(X_1,\ldots,X_n)=nH(X).
\]

### 10.3. Dùng mã Shannon cho khối

Áp dụng cận mã Shannon cho biến khối:

\[
L_n<nH(X)+1,
\]

trong đó \(L_n\) là số bit trung bình để mã hóa một khối n ký hiệu.

Chia cho n:

\[
\boxed{
H(X)\leq\frac{L_n}{n}<H(X)+\frac1n.
}
\]

Khi \(n\to\infty\):

\[
\frac{L_n}{n}\to H(X)
\]

theo cận trên này. Vì vậy mã theo khối có thể làm chi phí phần làm tròn độ dài trên mỗi ký hiệu nhỏ dần.

### 10.4. Ví dụ nguồn nhị phân lệch

Giả sử:

\[
P(0)=0.9,\qquad P(1)=0.1.
\]

Entropy mỗi bit nguồn khoảng:

\[
H(X)\approx0.469.
\]

Nếu mã hóa từng ký hiệu bằng mã tiền tố, mỗi ký hiệu trong bảng hai phần tử cần ít nhất một bit, nên độ dài trung bình tối thiểu theo mã ký hiệu là 1 bit. Nếu mã hóa các khối dài n, ta có thể gán từ mã cho các mẫu có xác suất khác nhau và làm độ dài trung bình trên mỗi ký hiệu tiến gần 0,469 bit.

## 11. Mã Shannon–Fano và so sánh với Huffman

### 11.1. Ý tưởng Shannon–Fano

Một cách xây dựng mã tiền tố khác là Shannon–Fano:

1. Sắp xếp ký hiệu theo xác suất giảm dần.
2. Chia danh sách thành hai nhóm có tổng xác suất gần bằng nhau.
3. Gán bit 0 cho một nhóm và bit 1 cho nhóm còn lại.
4. Đệ quy chia mỗi nhóm cho đến khi mỗi nhóm chỉ còn một ký hiệu.

Mã thu được là mã tiền tố vì các nhóm được tách theo cây nhị phân.

### 11.2. So sánh

| Đặc điểm | Shannon–Fano | Huffman |
|---|---|---|
| Cách xây dựng | Chia nhóm xác suất gần cân bằng | Ghép hai trọng số nhỏ nhất |
| Mã tiền tố | Có | Có |
| Tối ưu độ dài trung bình | Không bảo đảm | Có |
| Độ dài mã | Phụ thuộc cách chia | Tối ưu trong lớp mã tiền tố nhị phân |

Shannon–Fano có ý nghĩa lịch sử và giúp hiểu cấu trúc cây mã. Trong bài toán cần tối thiểu hóa độ dài trung bình với phân phối đã biết, Huffman là lựa chọn tối ưu hơn.

## 12. Độ dư thừa và hiệu suất mã

### 12.1. Độ dư thừa tuyệt đối

Độ dư thừa mã (redundancy) theo mỗi ký hiệu được định nghĩa:

\[
\boxed{R=L-H(X).}
\]

Theo giới hạn dưới, \(R\geq0\) đối với mã giải mã duy nhất trong mô hình nguồn.

R đo số bit trung bình vượt quá entropy.

### 12.2. Hiệu suất mã

Khi \(H(X)>0\), hiệu suất mã có thể định nghĩa:

\[
\boxed{\eta=\frac{H(X)}{L}.}
\]

Ta có \(0<\eta\leq1\). Hiệu suất càng gần 1 thì mã càng sử dụng gần hết khả năng nén lý thuyết của nguồn.

### 12.3. Ví dụ

Với mã Huffman ở ví dụ trước:

\[
H(X)\approx1.8464,\qquad L=1.90.
\]

Độ dư thừa:

\[
R\approx1.90-1.8464=0.0536.
\]

Hiệu suất:

\[
\eta\approx\frac{1.8464}{1.90}\approx0.972.
\]

Tức mã dùng khoảng 97,2% hiệu suất theo định nghĩa entropy trên độ dài trung bình.

### 12.4. Hệ số nén trong tệp thực tế

Với tệp có kích thước ban đầu \(B_{\text{in}}\) bit và kích thước sau nén \(B_{\text{out}}\) bit, có thể định nghĩa:

\[
\text{Compression ratio}
=\frac{B_{\text{in}}}{B_{\text{out}}}.
\]

Hoặc tỷ lệ tiết kiệm:

\[
\text{Saving}
=1-\frac{B_{\text{out}}}{B_{\text{in}}}.
\]

Các chỉ số này đo kích thước tệp thực tế, khác với hiệu suất mã \(H/L\) dựa trên mô hình xác suất ký hiệu. Kích thước thực tế còn có tiêu đề, bảng mã, thông tin mô hình và phần đệm.

## 13. Mã số học và mã hóa gần giới hạn

### 13.1. Ý tưởng

Mã số học (arithmetic coding) không nhất thiết gán một từ mã nguyên riêng cho từng ký hiệu. Thay vào đó, nó biểu diễn toàn bộ chuỗi bằng một khoảng con trong đoạn \([0,1)\). Mỗi ký hiệu làm khoảng hiện tại hẹp lại theo xác suất có điều kiện của ký hiệu đó.

Khi chuỗi càng dài, khoảng càng nhỏ; bộ mã hóa xuất đủ bit để xác định một số nằm trong khoảng cuối. Bộ giải mã dùng cùng mô hình xác suất để khôi phục lần lượt các ký hiệu.

### 13.2. Ví dụ trực giác

Giả sử nguồn có hai ký hiệu:

\[
P(A)=0.75,\qquad P(B)=0.25.
\]

Chia đoạn \([0,1)\) thành:

- A ứng với \([0,0.75)\).
- B ứng với \([0.75,1)\).

Mỗi ký hiệu tiếp theo tiếp tục chia khoảng hiện tại theo tỷ lệ xác suất. Chuỗi thường gặp tạo khoảng có thể được mô tả bằng ít bit hơn so với chuỗi hiếm.

### 13.3. Lợi thế so với mã ký hiệu

Mã số học có thể đạt độ dài trung bình gần entropy hơn vì nó mã hóa cả chuỗi, không bị buộc mỗi ký hiệu phải có độ dài nguyên riêng. Chi phí làm tròn được phân bổ trên toàn thông điệp.

Trong triển khai thực tế, cần xử lý số học hữu hạn, chuẩn hóa khoảng, kết thúc luồng, lỗi truyền và mô hình xác suất. Một số hệ thống dùng biến thể range coding có đặc điểm triển khai tương tự.

## 14. Nguồn có phụ thuộc và entropy theo khối

### 14.1. Entropy của một chuỗi

Với chuỗi biến ngẫu nhiên \(X_1,\ldots,X_n\), entropy chung:

\[
H(X_1,\ldots,X_n)
\]

đo lượng bất định của toàn bộ khối.

Theo quy tắc chuỗi entropy:

\[
\boxed{
H(X_1,\ldots,X_n)
=\sum_{i=1}^{n}H(X_i\mid X_1,\ldots,X_{i-1}).
}
\]

Nếu các ký hiệu độc lập:

\[
H(X_1,\ldots,X_n)=\sum_iH(X_i).
\]

Nếu nguồn phụ thuộc, entropy chung có thể nhỏ hơn tổng entropy biên vì các ký hiệu trước cung cấp thông tin về ký hiệu sau.

### 14.2. Khai thác phụ thuộc

Ví dụ, trong văn bản tiếng Việt, một ký tự hoặc từ có thể làm một số ký tự tiếp theo có khả năng xuất hiện cao hơn. Nếu mã hóa từng ký hiệu theo phân phối biên, ta bỏ qua thông tin ngữ cảnh.

Một mô hình dự đoán có thể dùng:

\[
P(X_i\mid X_1,\ldots,X_{i-1})
\]

để ước lượng xác suất ký hiệu tiếp theo. Mã hóa theo xác suất có điều kiện có thể giảm độ dài trung bình.

### 14.3. Entropy rate

Với nguồn dừng có các giới hạn thích hợp, entropy rate được định nghĩa:

\[
\boxed{
H_\infty
=\lim_{n\to\infty}
\frac1nH(X_1,\ldots,X_n).
}
\]

Entropy rate đo lượng thông tin mới trung bình trên mỗi ký hiệu khi xét các khối dài. Đây là giới hạn lý thuyết phù hợp hơn entropy biên khi nguồn có phụ thuộc.

### 14.4. Định lý mã hóa nguồn

Định lý mã hóa nguồn không mất dữ liệu cho biết, với nguồn rời rạc không mất trí nhớ hoặc các nguồn dừng thỏa điều kiện thích hợp, có thể mã hóa theo khối sao cho độ dài trung bình trên mỗi ký hiệu tiến gần entropy hoặc entropy rate tùy mô hình.

Không thể nén dài hạn với tốc độ trung bình thấp hơn entropy rate mà vẫn bảo đảm giải mã duy nhất với xác suất sai bằng 0 trong mô hình lý tưởng.

## 15. Mô hình nguồn và chi phí truyền mô hình

### 15.1. Biết phân phối là một giả định

Các mã Shannon và Huffman cần xác suất ký hiệu. Trong thực tế, bộ mã hóa có thể:

- Biết trước phân phối từ đặc tả.
- Ước lượng xác suất từ dữ liệu huấn luyện.
- Cập nhật mô hình trong lúc nén.
- Gửi bảng tần suất hoặc mô hình cho bộ giải mã.

Nếu bộ giải mã không có cùng mô hình, nó không thể diễn giải chính xác chuỗi mã.

### 15.2. Chi phí tiêu đề

Một mã Huffman có thể rất hiệu quả trên từng ký hiệu nhưng cần gửi cây mã hoặc bảng mã. Với tệp ngắn, phần tiêu đề có thể lớn hơn số bit tiết kiệm được.

Kích thước tổng:

\[
B_{\text{total}}
=B_{\text{payload}}+B_{\text{model}}+B_{\text{header}}.
\]

Khi đánh giá bộ nén thực tế, cần tính toàn bộ các phần này.

### 15.3. Mô hình thích nghi

Mã thích nghi cập nhật xác suất hoặc cây mã khi đọc dữ liệu. Cách này giảm nhu cầu gửi toàn bộ bảng tần suất ban đầu, nhưng bộ mã hóa và giải mã phải cập nhật mô hình theo cùng một quy tắc và cùng thứ tự.

Mô hình thích nghi có thể thích ứng khi thống kê nguồn thay đổi, nhưng chi phí cập nhật và độ trễ cũng cần được tính đến.

## 16. Ví dụ tổng hợp: xây dựng và đánh giá một mã

### 16.1. Phân phối nguồn

Cho bốn ký hiệu:

| Ký hiệu | Xác suất |
|---|---:|
| A | 0.5 |
| B | 0.25 |
| C | 0.125 |
| D | 0.125 |

Entropy:

\[
\begin{aligned}
H(X)
&=-0.5\log_2 0.5
-0.25\log_2 0.25\\
&\quad-2(0.125\log_2 0.125)\\
&=0.5+0.5+0.75\\
&=1.75\text{ bit/ký hiệu}.
\end{aligned}
\]

### 16.2. Mã tiền tố

Chọn:

| Ký hiệu | Từ mã | Độ dài |
|---|---|---:|
| A | 0 | 1 |
| B | 10 | 2 |
| C | 110 | 3 |
| D | 111 | 3 |

Kiểm tra Kraft:

\[
2^{-1}+2^{-2}+2^{-3}+2^{-3}=1.
\]

Mã là tiền tố và giải mã được duy nhất.

### 16.3. Độ dài trung bình

\[
\begin{aligned}
L
&=0.5\cdot1+0.25\cdot2\\
&\quad+0.125\cdot3+0.125\cdot3\\
&=1.75\text{ bit/ký hiệu}.
\end{aligned}
\]

Ở ví dụ này:

\[
L=H(X).
\]

Mã đạt đúng giới hạn dưới entropy.

### 16.4. Vì sao có thể đạt đúng entropy?

Các xác suất đều là lũy thừa âm của 2:

\[
p_i=2^{-l_i}.
\]

Vì vậy độ dài lý tưởng \(-\log_2p_i\) đã là số nguyên cho mọi ký hiệu. Không có chi phí làm tròn độ dài, nên mã tiền tố đạt đúng entropy.

## 17. Quy trình chọn phương pháp nén

Khi thiết kế mã không mất dữ liệu:

1. **Xác định đơn vị nguồn:** ký tự, byte, từ, mẫu dữ liệu hay khối.
2. **Ước lượng phân phối:** xác suất ký hiệu có đều hay lệch; nguồn có phụ thuộc không?
3. **Xác định yêu cầu giải mã:** cần giải mã tức thời, giải mã duy nhất hay có thể dùng khung độ dài bên ngoài?
4. **Chọn lớp mã:** mã cố định, mã tiền tố, mã theo khối hoặc mã số học.
5. **Tính entropy:** xác định giới hạn lý thuyết theo mô hình nguồn.
6. **Tạo mã:** dùng Shannon để có cận đơn giản, Huffman để tối ưu độ dài ký hiệu, hoặc mã số học để tiến gần giới hạn trên chuỗi.
7. **Kiểm tra Kraft:** xác minh các độ dài có thể tạo thành mã tiền tố.
8. **Tính độ dài trung bình:** \(L=\sum_i p_il_i\).
9. **Tính độ dư thừa và hiệu suất:** so sánh L với H.
10. **Tính chi phí thực tế:** thêm tiêu đề, mô hình, bộ đệm, kết thúc luồng và yêu cầu đồng bộ.
11. **Kiểm tra giải mã:** xác nhận \(D(E(x))=x\) trên dữ liệu và các trường hợp biên.

## 18. Những lỗi thường gặp

- **Nhầm entropy với độ dài mã thực tế:** entropy là giới hạn theo mô hình nguồn, còn mã cụ thể có thể dài hơn.
- **Bỏ qua tính giải mã duy nhất:** mã ngắn nhưng mơ hồ không thể khôi phục thông điệp.
- **Cho rằng mọi mã giải mã duy nhất đều là mã tiền tố:** mã tiền tố là điều kiện đủ, không phải điều kiện cần.
- **Kiểm tra Kraft sai chiều:** tổng \(\sum_i2^{-l_i}\) phải không vượt 1.
- **Quên độ dài phải là số nguyên:** công thức lý tưởng \(-\log_2p_i\) thường không nguyên.
- **Dùng xác suất sai:** độ dài trung bình chỉ có ý nghĩa theo phân phối nguồn phù hợp.
- **Khẳng định mã Shannon luôn tối ưu:** nó bảo đảm \(L<H+1\), nhưng Huffman có thể ngắn hơn.
- **Nhầm Huffman tối ưu mọi kiểu nén:** Huffman tối ưu mã tiền tố nhị phân theo ký hiệu với phân phối đã biết; nó không tự khai thác mọi phụ thuộc chuỗi.
- **Bỏ qua chi phí bảng mã:** mô hình và tiêu đề có thể làm tệp ngắn trở nên lớn hơn sau nén.
- **So sánh số bit trên ký hiệu với số bit trên byte:** cần thống nhất đơn vị.
- **Xem một tệp riêng lẻ phải đạt cận entropy:** giới hạn là kết quả trung bình theo mô hình, không phải bảo đảm cho từng thông điệp.
- **Bỏ qua entropy có điều kiện:** nguồn phụ thuộc cần mô hình theo ngữ cảnh hoặc theo khối để khai thác thông tin dư thừa.

## 19. Tự kiểm tra

1. Nén không mất dữ liệu yêu cầu điều gì giữa bộ mã hóa và bộ giải mã?
2. Độ dài mã trung bình \(L\) được tính như thế nào?
3. Mã giải mã duy nhất khác mã tiền tố ra sao?
4. Phát biểu bất đẳng thức Kraft cho mã nhị phân.
5. Điều kiện Kraft là cần hay đủ cho sự tồn tại của mã tiền tố?
6. Bất đẳng thức McMillan mở rộng điều gì?
7. Entropy của nguồn rời rạc được định nghĩa như thế nào?
8. Vì sao độ dài trung bình của mã giải mã duy nhất không thể nhỏ hơn entropy?
9. Mã Shannon chọn độ dài từ xác suất bằng công thức nào?
10. Cận trên của độ dài trung bình mã Shannon là gì?
11. Thuật toán Huffman thực hiện thao tác nào lặp đi lặp lại?
12. Vì sao mã theo khối có thể tiến gần entropy hơn mã từng ký hiệu?
13. Phân biệt độ dư thừa và hiệu suất mã.
14. Vì sao kích thước tệp sau nén còn phụ thuộc chi phí mô hình?

**Gợi ý trả lời:**

1. Với mọi thông điệp hợp lệ x, phải có \(D(E(x))=x\).
2. \(L=\sum_i p_i l_i\).
3. Mã tiền tố không có từ mã là tiền tố của từ mã khác và luôn giải mã duy nhất; mã giải mã duy nhất không nhất thiết có tính tiền tố.
4. \(\sum_i2^{-l_i}\leq1\).
5. Với độ dài nguyên, đây là điều kiện cần và đủ cho sự tồn tại của mã tiền tố.
6. Nó chứng minh cùng điều kiện Kraft là cần cho mọi mã giải mã duy nhất.
7. \(H(X)=-\sum_i p_i\log_2p_i\).
8. Từ Kraft–McMillan và tính không âm của độ phân kỳ KL, suy ra \(L\geq H(X)\).
9. \(l_i=\lceil-\log_2p_i\rceil\).
10. \(H(X)\leq L<H(X)+1\).
11. Chọn hai nút có trọng số nhỏ nhất và ghép thành một nút có trọng số bằng tổng.
12. Chi phí làm tròn độ dài được chia trên một khối dài hơn; cận trên phần dư trên mỗi ký hiệu giảm theo \(1/n\).
13. \(R=L-H\) là số bit dư trung bình; \(\eta=H/L\) là tỷ lệ hiệu suất.
14. Bộ giải mã cần nhận hoặc biết mô hình; bảng mã, tiêu đề và phần kết thúc cũng chiếm bit.

## 20. Kết nối với các chủ đề tiếp theo

Giới hạn nén không mất dữ liệu bắt đầu từ yêu cầu giải mã duy nhất. Điều kiện Kraft–McMillan ràng buộc các độ dài từ mã; entropy đặt giới hạn dưới \(H(X)\leq L\); mã Shannon bảo đảm có mã tiền tố với \(L<H(X)+1\); Huffman tối ưu độ dài trung bình trong lớp mã tiền tố nhị phân theo ký hiệu.

Mã hóa theo khối và mã số học khai thác cấu trúc của cả chuỗi để giảm chi phí làm tròn, tiến gần entropy hoặc entropy rate. Khi đánh giá một bộ nén thực tế, cần xem cả phân phối nguồn, phụ thuộc giữa ký hiệu, chi phí mô hình và khả năng khôi phục chính xác. Mục tiêu là đạt độ dài trung bình thấp mà vẫn giữ tính giải mã duy nhất cho mọi thông điệp hợp lệ.
