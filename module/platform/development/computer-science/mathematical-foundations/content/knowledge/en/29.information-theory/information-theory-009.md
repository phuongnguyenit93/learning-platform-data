# Giới hạn nén không mất dữ liệu và độ dài mã trung bình

Một ký hiệu xuất hiện thường xuyên có thể được gán một từ mã ngắn, còn ký hiệu hiếm nhận từ mã dài hơn. Cách phân bổ đó làm giảm số bit trung bình mà vẫn khôi phục được dữ liệu chính xác. Nhưng có thể tiếp tục giảm đến mức nào?

**Entropy** đặt ra một giới hạn cho độ dài mã trung bình trong những mô hình mã hóa không mất dữ liệu phù hợp. Giới hạn này nói về một nguồn xác suất và quy tắc giải mã cụ thể, không nói mọi tệp đều phải có kích thước ít nhất bằng cùng một công thức, cũng không bảo đảm một bộ nén làm mọi đầu vào nhỏ hơn.

Trong chương **Lý thuyết thông tin**, bài học này xây dựng độ dài mã trung bình, giải thích vai trò của tính giải mã duy nhất và dùng bất đẳng thức Kraft để chứng minh cận entropy. Các ví dụ nối giới hạn toán học với mã tiền tố, mã hóa khối và chi phí của tệp nén thực tế.

## 1. Mô hình nguồn và mã nhị phân

Cho nguồn rời rạc hữu hạn \(X\), nhận một trong \(m\) ký hiệu:

\[
\mathcal X=\{x_1,\ldots,x_m\},
\qquad p_i=P(X=x_i)>0,
\qquad \sum_i p_i=1.
\]

Ta chỉ giữ những ký hiệu thực sự có xác suất dương trong mô hình. Phần chính xét \(m\ge2\); nguồn chỉ có một ký hiệu sẽ được xét riêng.

Một mã nhị phân gán cho mỗi ký hiệu một chuỗi bit:

\[
c(x_i)\in\{0,1\}^*.
\]

Độ dài từ mã là:

\[
\ell_i=|c(x_i)|.
\]

Nén **không mất dữ liệu** yêu cầu bộ giải mã khôi phục đúng chuỗi ký hiệu gốc từ biểu diễn được truyền hoặc lưu, theo quy tắc đã thỏa thuận.

Cần nêu rõ bộ giải mã biết gì: bảng mã, số ký hiệu, ranh giới khối hay dấu kết thúc. Những thông tin bổ sung đó có thể ảnh hưởng việc một biểu diễn được giải mã hợp lệ hay không.

## 2. Mã khác nhau chưa đủ để ghép chuỗi an toàn

Nếu các từ mã khác nhau, ta có thể phân biệt từng ký hiệu khi đã biết chính xác ranh giới từ mã. Nhưng khi nối nhiều từ mã không có dấu phân cách, điều đó chưa bảo đảm giải mã duy nhất.

Ví dụ:

\[
c(A)=0,\qquad c(B)=01,\qquad c(C)=1.
\]

Chuỗi bit `01` có thể là:

- Một ký hiệu B.
- Hai ký hiệu A rồi C.

Bảng mã một-một cho từng ký hiệu nhưng không giải mã duy nhất đối với mọi chuỗi ký hiệu được nối.

### 2.1. Mã giải mã duy nhất

Một mã là **giải mã duy nhất** nếu không có hai chuỗi ký hiệu hữu hạn khác nhau tạo cùng một chuỗi bit sau khi ghép từ mã.

Đây là yêu cầu về mọi chuỗi, không chỉ từng ký hiệu đơn.

### 2.2. Mã tiền tố

Một mã là **mã tiền tố** nếu không từ mã nào là tiền tố của một từ mã khác.

Ví dụ:

\[
c(A)=0,\quad c(B)=10,\quad c(C)=110,\quad c(D)=111.
\]

Khi đọc `0`, bộ giải mã biết ngay đã kết thúc A vì không từ mã khác bắt đầu bằng `0`. Các nhánh `10`, `110`, `111` cũng kết thúc không gây nhập nhằng.

Mã tiền tố là một lớp mã giải mã duy nhất, cho phép nhận ra kết thúc từ mã ngay khi đọc đủ bit của nó. Không phải mọi mã giải mã duy nhất đều phải là mã tiền tố.

Các định lý độ dài trong bài dùng mã tiền tố để xây dựng và giải thích. Cận dưới cũng áp dụng cho mã giải mã duy nhất nhờ định lý McMillan.

## 3. Độ dài mã trung bình và entropy nguồn

Nếu nguồn phát ra \(x_i\), mã dùng \(\ell_i\) bit. Độ dài trung bình là:

\[
\boxed{L=\mathbb E[\ell(X)]=\sum_{i=1}^{m}p_i\ell_i.}
\]

Dù mỗi \(\ell_i\) là số nguyên, \(L\) không nhất thiết nguyên vì là trung bình có trọng số.

Entropy của nguồn, dùng logarit cơ số 2, là:

\[
\boxed{H(X)=-\sum_i p_i\log_2p_i.}
\]

Cả \(L\) và \(H(X)\) có thể được đọc theo đơn vị bit trên mỗi ký hiệu nguồn trong mô hình này.

### 3.1. Mã độ dài cố định

Để có \(m\) từ mã khác nhau cùng độ dài \(b\), cần:

\[
2^b\ge m.
\]

Do đó có thể dùng:

\[
b=\lceil\log_2m\rceil.
\]

Mã cố định dùng cùng số bit cho ký hiệu phổ biến và ký hiệu hiếm. Mã độ dài thay đổi có thể tận dụng sự không đều của xác suất để giảm trung bình.

### 3.2. Không nhầm mục tiêu trung bình với mục tiêu xấu nhất

Một mã có \(L=1{,}75\) bit trên ký hiệu vẫn có thể chứa từ mã dài 3 bit. Một chuỗi gồm nhiều ký hiệu hiếm có thể dài hơn nhiều so với \(nL\).

Giới hạn trung bình không là một cận cho mọi kết quả riêng lẻ của nguồn.

## 4. Bất đẳng thức Kraft: ràng buộc của các độ dài tiền tố

Với một mã tiền tố nhị phân có các độ dài \(\ell_1,\ldots,\ell_m\):

\[
\boxed{\sum_{i=1}^{m}2^{-\ell_i}\le1.}
\]

Đây là **bất đẳng thức Kraft**.

### 4.1. Chứng minh bằng cây nhị phân

Xem mỗi từ mã là một nút trên cây nhị phân, với độ sâu bằng độ dài từ mã. Đặt:

\[
d=\max_i\ell_i.
\]

Một từ mã ở độ sâu \(\ell_i\) có \(2^{d-\ell_i}\) nút hậu duệ ở độ sâu \(d\), tính cả chính nó nếu \(\ell_i=d\).

Vì không từ mã nào là tiền tố của từ khác, những tập hậu duệ đó không giao nhau. Toàn cây có \(2^d\) nút ở độ sâu \(d\), nên:

\[
\sum_i2^{d-\ell_i}\le2^d.
\]

Chia cho \(2^d\) cho bất đẳng thức cần chứng minh.

### 4.2. Chiều tồn tại

Ngược lại, nếu một danh sách độ dài nguyên không âm thỏa bất đẳng thức Kraft, tồn tại một mã tiền tố nhị phân có những độ dài đó, với trường hợp từ mã rỗng chỉ phù hợp khi nó là từ mã duy nhất.

Ý tưởng là cấp phát các nhánh của cây sao cho những vùng đã dành cho từ mã không chồng nhau. Bất đẳng thức bảo đảm tổng phần cây cần dùng không vượt toàn bộ cây.

Với mã giải mã duy nhất, các độ dài cũng thỏa cùng bất đẳng thức theo định lý Kraft–McMillan. Do đó, một danh sách độ dài vi phạm bất đẳng thức không thể được dùng làm mã giải mã duy nhất cho mọi chuỗi bằng cách nối từ mã thông thường.

Ví dụ, ba từ mã đều dài 1 sẽ cho tổng \(3/2>1\), nên không thể. Chỉ có hai chuỗi bit độ dài 1 là `0` và `1`.

## 5. Chứng minh cận dưới \(L\ge H(X)\)

Xét một mã tiền tố hoặc giải mã duy nhất. Đặt:

\[
K=\sum_i2^{-\ell_i}\le1,
\qquad
q_i=\frac{2^{-\ell_i}}K.
\]

Các \(q_i\) dương và cộng lại bằng 1, nên tạo một phân bố xác suất.

Độ phân kỳ KL theo bit là:

\[
D_{\mathrm{KL}}(P\Vert Q)
=\sum_ip_i\log_2\frac{p_i}{q_i}\ge0.
\]

Vì:

\[
\log_2q_i=-\ell_i-\log_2K,
\]

ta có:

\[
\begin{aligned}
D_{\mathrm{KL}}(P\Vert Q)
&=\sum_ip_i\log_2p_i+\sum_ip_i\ell_i+\log_2K\\
&=-H(X)+L+\log_2K.
\end{aligned}
\]

Sắp xếp lại:

\[
\boxed{L=H(X)+D_{\mathrm{KL}}(P\Vert Q)-\log_2K.}
\]

Cả \(D_{\mathrm{KL}}(P\Vert Q)\ge0\) và \(-\log_2K\ge0\), nên:

\[
\boxed{L\ge H(X).}
\]

Đây là giới hạn trung bình trong mô hình mã hóa đã nêu. Không thể chọn các từ mã giải mã duy nhất rồi làm độ dài trung bình nhỏ hơn entropy nguồn.

### 5.1. Khi nào đạt đúng entropy?

Đẳng thức cần:

\[
K=1,
\qquad p_i=q_i=2^{-\ell_i}.
\]

Tức xác suất nguồn khớp chính xác các lũy thừa âm của 2 ứng với độ dài nguyên.

Nếu các xác suất không có dạng đó, một mã tiền tố cho từng ký hiệu thường có phần dư do độ dài phải nguyên. Mã hóa theo khối giúp giảm phần dư trên mỗi ký hiệu.

## 6. Mã Shannon: tồn tại mã gần entropy

Với mỗi ký hiệu, chọn:

\[
\boxed{\ell_i=\lceil-\log_2p_i\rceil.}
\]

Ta có:

\[
2^{-\ell_i}\le p_i,
\]

nên:

\[
\sum_i2^{-\ell_i}\le\sum_ip_i=1.
\]

Theo chiều tồn tại của Kraft, có mã tiền tố với các độ dài này.

Mặt khác:

\[
-\log_2p_i\le\ell_i<-\log_2p_i+1.
\]

Nhân với \(p_i\) và cộng:

\[
\boxed{H(X)\le L_{\mathrm{Shannon}}<H(X)+1.}
\]

Như vậy, tồn tại mã tiền tố có độ dài trung bình chỉ dư dưới một bit trên mỗi ký hiệu so với entropy.

### 6.1. Đây là cận tồn tại, không phải mọi mã đều tốt

Một bảng mã tùy ý có thể có độ dài rất lớn. Không được viết \(L<H+1\) cho mọi mã giải mã duy nhất.

Cận dưới \(L\ge H\) áp dụng cho mọi mã trong lớp đang xét. Cận trên \(L<H+1\) khẳng định có một cách xây mã đáp ứng, và vì vậy mã tối ưu cũng không kém hơn cách xây đó.

## 7. Ví dụ đạt giới hạn và ví dụ có phần dư

### 7.1. Xác suất khớp độ dài nguyên

Cho:

\[
P(A)=\frac12,
\quad P(B)=\frac14,
\quad P(C)=P(D)=\frac18.
\]

Dùng mã:

| Ký hiệu | Xác suất | Từ mã | Độ dài |
|---|---:|---|---:|
| A | \(1/2\) | `0` | 1 |
| B | \(1/4\) | `10` | 2 |
| C | \(1/8\) | `110` | 3 |
| D | \(1/8\) | `111` | 3 |

Kraft cho:

\[
\frac12+\frac14+\frac18+\frac18=1.
\]

Độ dài trung bình:

\[
L=\frac12\cdot1+\frac14\cdot2+2\cdot\frac18\cdot3
=1{,}75.
\]

Entropy cũng bằng 1,75 bit. Mã đạt cận dưới nên tối ưu theo độ dài trung bình trong lớp mã giải mã duy nhất này.

Mã cố định bốn ký hiệu cần 2 bit trên mỗi ký hiệu. Bảng mã trên giảm trung bình 0,25 bit, tức 12,5% phần dữ liệu ký hiệu so với mã cố định, chưa tính chi phí bổ sung.

### 7.2. Xác suất không khớp hoàn toàn

Cho:

\[
P=(0{,}4;0{,}3;0{,}2;0{,}1).
\]

Entropy:

\[
H(X)\approx1{,}8464\text{ bit}.
\]

Một mã Huffman có độ dài \((1,2,3,3)\), cho:

\[
L=0{,}4\cdot1+0{,}3\cdot2+0{,}2\cdot3+0{,}1\cdot3
=1{,}9.
\]

Phần dư là khoảng 0,0536 bit trên mỗi ký hiệu.

Mã Shannon theo độ dài làm tròn cho \((2,2,3,4)\), có trung bình 2,4 bit. Nó vẫn thỏa cận \(H\le L<H+1\), nhưng không tối ưu bằng Huffman trong ví dụ này.

### 7.3. Vai trò của Huffman

Thuật toán Huffman xây mã tiền tố tối ưu về độ dài trung bình cho một bảng xác suất hữu hạn khi mã hóa từng ký hiệu bằng từ mã nhị phân.

Ý tưởng ghép lặp hai xác suất nhỏ nhất tạo một cây mã. Tính tối ưu này có phạm vi rõ ràng: nó không nói Huffman là bộ nén tối ưu cho mọi chuỗi, mọi nguồn có phụ thuộc, mọi giới hạn độ dài mã hoặc mọi chi phí lưu trữ thực tế.

Nếu nguồn có cấu trúc giữa các ký hiệu, mô hình hóa từng ký hiệu riêng lẻ có thể chưa tận dụng hết khả năng nén.

## 8. Mã hóa khối: giảm phần làm tròn trên mỗi ký hiệu

Gom \(n\) ký hiệu thành một khối:

\[
\mathbf X=(X_1,\ldots,X_n).
\]

Coi mỗi khối có thể xảy ra là một ký hiệu lớn và áp dụng cận mã Shannon:

\[
H(X_1,\ldots,X_n)\le L_n<H(X_1,\ldots,X_n)+1,
\]

trong đó \(L_n\) là số bit trung bình trên **mỗi khối**.

Chia cho \(n\):

\[
\boxed{
\frac{H(X_1,\ldots,X_n)}n
\le\frac{L_n}{n}
<\frac{H(X_1,\ldots,X_n)}n+\frac1n.
}
\]

Nếu các ký hiệu i.i.d. cùng phân bố như \(X\):

\[
H(X_1,\ldots,X_n)=nH(X),
\]

nên:

\[
\boxed{H(X)\le\frac{L_n}{n}<H(X)+\frac1n.}
\]

Đây là một dạng của định lý mã hóa nguồn không mất dữ liệu: bằng cách mã hóa những khối đủ lớn, độ dài trung bình trên mỗi ký hiệu có thể tiến sát entropy đối với nguồn i.i.d. hữu hạn.

### 8.1. Giới hạn toán học đi kèm đánh đổi tính toán

Một khối độ dài \(n\) trên bảng chữ cái \(m\) ký hiệu có tới \(m^n\) khả năng. Xây bảng mã trực tiếp cho toàn bộ khối có thể tốn bộ nhớ và thời gian lớn.

Ngoài ra còn có độ trễ chờ đủ khối, chi phí kết thúc và cách xử lý độ dài chuỗi không chia hết cho kích thước khối.

Kết quả tồn tại không tự cung cấp một cài đặt hiệu quả cho mọi kích thước. Các phương pháp mã hóa khác có thể tiếp cận độ dài lý tưởng mà không lưu trực tiếp toàn bộ bảng khối, nhưng vẫn phải xét mô hình nguồn và chi phí thực hiện.

## 9. Nguồn có phụ thuộc: giới hạn liên quan entropy chung

Nếu các ký hiệu phụ thuộc nhau, không thay entropy chung bằng \(nH(X_1)\) một cách máy móc. Quy tắc chuỗi cho:

\[
H(X_1,\ldots,X_n)
=H(X_1)+\sum_{i=2}^{n}H(X_i\mid X_1,\ldots,X_{i-1}).
\]

Thông tin từ quá khứ có thể làm giảm bất định của ký hiệu tiếp theo, tạo khả năng nén thêm so với cách dùng một phân bố biên duy nhất.

### 9.1. Mỗi bit cân bằng nhưng cả dãy chỉ có một bit bất định

Cho \(B\) cân bằng và:

\[
X_1=X_2=\cdots=X_n=B.
\]

Mỗi \(X_i\) có entropy 1 bit, nhưng cả khối chỉ có hai khả năng: toàn 0 hoặc toàn 1. Do đó:

\[
H(X_1,\ldots,X_n)=1.
\]

Nếu bộ giải mã biết trước độ dài \(n\) và cơ chế lặp, một bit đủ mô tả toàn khối. Không có mâu thuẫn với entropy: giới hạn đúng là entropy **chung** 1 bit, không phải tổng các entropy biên.

Nếu chưa biết \(n\), việc mô tả độ dài cũng cần được tính vào toàn bộ thông điệp.

### 9.2. Ví dụ bit có xác suất đổi trạng thái nhỏ

Xét nguồn Markov nhị phân dừng: bit đầu cân bằng, mỗi bước đổi bit trước với xác suất \(\varepsilon\), độc lập với quá khứ khi biết trạng thái hiện tại.

Mỗi bit vẫn cân bằng, có entropy biên 1. Nhưng:

\[
H(X_i\mid X_{i-1})=h_2(\varepsilon),
\]

với entropy nhị phân:

\[
h_2(u)=-u\log_2u-(1-u)\log_2(1-u).
\]

Do tính Markov:

\[
\boxed{H(X_1,\ldots,X_n)=1+(n-1)h_2(\varepsilon).}
\]

Với \(\varepsilon=0{,}1\), \(h_2(\varepsilon)\approx0{,}4690\). Bất định trung bình trên mỗi bit nguồn tiến tới khoảng 0,4690 bit, dù các giá trị riêng lẻ vẫn cân bằng.

Giới hạn \(\lim_nH(X_1,\ldots,X_n)/n\), khi tồn tại, gọi là tốc độ entropy. Với nguồn dừng trên bảng chữ cái hữu hạn, giới hạn này tồn tại. Muốn nói về giới hạn nén của một quá trình, cần xem cấu trúc toàn nguồn và những giả thiết của định lý mã hóa tương ứng.

## 10. Sai mô hình nguồn làm độ dài trung bình tăng

Giả sử chọn độ dài lý tưởng theo một mô hình \(Q\):

\[
\ell_Q(x)=-\log_2q(x).
\]

Nếu nguồn thật là \(P\), độ dài lý tưởng trung bình là entropy chéo:

\[
H(P,Q)=-\sum_xp(x)\log_2q(x).
\]

Đẳng thức:

\[
\boxed{H(P,Q)=H(P)+D_{\mathrm{KL}}(P\Vert Q)}
\]

cho thấy phần dư do dùng sai xác suất.

Nếu chọn độ dài nguyên kiểu Shannon theo \(Q\), với \(q(x)>0\) trên mọi ký hiệu nguồn có thể phát ra, ta có:

\[
H(P,Q)\le L_Q<H(P,Q)+1.
\]

Cận này dành cho cách chọn độ dài làm tròn từ \(Q\); không khẳng định mọi mã được thiết kế bằng bất kỳ cách nào từ \(Q\) đều có cùng độ dài.

Một bộ nén có thể kém không chỉ vì cách cấp bit mà còn vì chưa học đúng cấu trúc nguồn. Mô hình bỏ qua phụ thuộc hoặc đánh giá quá thấp ký hiệu phổ biến sẽ trả phần dư trong số bit trung bình.

Nếu mô hình gán xác suất 0 cho ký hiệu có thể xuất hiện, mã lý tưởng đó không có cách mô tả hữu hạn cho ký hiệu ấy. Hệ thống cần cơ chế xử lý ký hiệu ngoài mô hình, và chi phí cơ chế đó phải được tính.

## 11. Không có bộ nén không mất dữ liệu làm mọi chuỗi ngắn hơn

Có đúng \(2^n\) chuỗi bit độ dài \(n\). Tổng số chuỗi bit có độ dài nhỏ hơn \(n\), gồm cả chuỗi rỗng, là:

\[
1+2+\cdots+2^{n-1}=2^n-1.
\]

Một bộ nén không mất dữ liệu phải là một-một trên các đầu vào cần phân biệt. Không thể ánh xạ \(2^n\) đầu vào vào chỉ \(2^n-1\) đầu ra ngắn hơn mà vẫn khôi phục duy nhất.

Theo nguyên lý Dirichlet, ít nhất một chuỗi không thể được nén thành ít hơn \(n\) bit trong mô hình đầu ra đó.

Thậm chí, với \(0\le k\le n\), chỉ có:

\[
2^{n-k+1}-1
\]

chuỗi đầu ra dài không quá \(n-k\). Vì vậy, một bộ nén một-một không thể làm quá số lượng đó trong \(2^n\) đầu vào tiết kiệm ít nhất \(k\) bit.

Nếu đầu vào đều trên mọi chuỗi \(n\) bit, tỷ lệ những đầu vào được tiết kiệm nhiều bị giới hạn bằng phép đếm này. Những chuỗi có cấu trúc có thể nén mạnh, nhưng không thể biến mọi chuỗi thành những mô tả ngắn đồng thời.

### 11.1. Thông tin phụ cũng là một phần của bài toán

Một biểu diễn có vẻ rất ngắn có thể chuyển thông tin sang tên tệp, bảng tra, độ dài, vị trí lưu hoặc một kênh bên ngoài. Muốn đánh giá tổng kích thước tự đủ để giải mã, phải xác định và tính những phần cần truyền hoặc lưu.

Nếu bộ giải mã đã có sẵn một từ điển dùng chung, đó là một giả thiết hợp lệ, nhưng kết luận phải nói rõ đang đo phần dữ liệu còn cần sau khi từ điển đã có.

## 12. Tệp thực tế có nhiều phần ngoài từ mã

Một mô hình đơn giản cho kích thước tổng là:

\[
B_{\mathrm{total}}=B_{\mathrm{header}}+B_{\mathrm{model}}+B_{\mathrm{payload}}+B_{\mathrm{ending}}.
\]

Các phần có thể gồm thông tin định dạng, bảng mã hoặc mô hình, dữ liệu mã hóa và thông tin kết thúc.

Nếu nguồn i.i.d., mã từng ký hiệu có độ dài trung bình \(L\), và các chi phí bổ sung cố định đã biết, thì với \(n\) ký hiệu:

\[
\mathbb E[B_{\mathrm{payload}}]=nL.
\]

Đây là kỳ vọng, không phải độ dài đúng của mọi tệp.

Ví dụ, một bảng mã giúp giảm trung bình 0,25 bit trên mỗi ký hiệu so với mã cố định, nhưng cần 200 bit chi phí bổ sung. Mức tiết kiệm kỳ vọng của phần dữ liệu chỉ vượt 200 bit khi:

\[
0{,}25n>200\implies n>800.
\]

Đây là phép tính trong mô hình overhead đã nêu. Một định dạng thực tế có thể có nhiều chi phí khác, và kích thước từng tệp còn phụ thuộc tần suất thực hiện.

### 12.1. Tệp ngắn có thể lớn hơn sau nén

Nếu phần mô tả mô hình hoặc tiêu đề lớn so với dữ liệu, tổng kích thước sau nén có thể tăng dù phần payload được mã hóa gần entropy.

Không có mâu thuẫn với giới hạn nén trung bình. Định lý không hứa một tỷ lệ tiết kiệm dương cho mọi tệp ngắn cùng mọi chi phí đóng gói.

### 12.2. Dữ liệu đầu vào đã là một biểu diễn

Một chuỗi ký hiệu nguồn, cách mã hóa ký tự, cấu trúc bản ghi và dãy byte lưu trên đĩa là những tầng khác nhau. Muốn báo tỷ lệ nén, phải xác định mẫu số đang là kích thước của tầng nào.

Entropy theo bit trên ký hiệu không tự chuyển thành byte trên tệp nếu chưa biết số ký hiệu, phân bố và phần biểu diễn đi kèm.

## 13. Nguồn một ký hiệu và vai trò của độ dài thông điệp

Nếu nguồn chỉ có một ký hiệu chắc chắn, entropy bằng 0.

Nếu bộ giải mã đã biết có đúng \(n\) ký hiệu và biết ký hiệu duy nhất đó, không cần truyền bit payload nào để xác định nội dung. Mã từ rỗng cho ký hiệu duy nhất phù hợp với tình huống số lượng đã được cung cấp riêng.

Nhưng nếu chỉ nhận chuỗi bit ghép từ những từ rỗng và không biết số ký hiệu, bộ giải mã không phân biệt được độ dài 1, 10 hay 100. Cần truyền độ dài hoặc dùng một quy ước khác.

Nếu một định dạng bắt buộc mỗi ký hiệu phải có từ mã không rỗng, độ dài trung bình tối thiểu trong lớp bị ràng buộc đó là ít nhất 1, dù entropy nguồn bằng 0.

Điều này cho thấy phải giữ chính xác giả thiết về lớp mã, ranh giới và thông tin phụ. Một giới hạn chỉ có ý nghĩa khi biết đại lượng nào đang được tính.

## 14. Một quy trình đánh giá khả năng nén

Có thể phân tích theo trình tự:

1. Xác định đơn vị nguồn: ký hiệu, byte, bản ghi hay khối.
2. Nêu phân bố hoặc mô hình phụ thuộc đang dùng.
3. Xác định lớp mã và thông tin bộ giải mã đã biết.
4. Tính entropy của đúng đối tượng: entropy biên, entropy khối hoặc tốc độ entropy phù hợp.
5. Tính độ dài trung bình của mã đang xét và kiểm tra Kraft khi áp dụng.
6. Tách phần dư do độ dài nguyên, sai mô hình và overhead.
7. Phân biệt kỳ vọng với độ dài của từng dữ liệu cụ thể.
8. Khi báo tỷ lệ nén, nêu cả cách tính kích thước gốc và kích thước sau nén.

Các phép kiểm tra nhanh:

- Với mã tiền tố, không từ mã nào được chứa ở đầu một từ mã khác.
- Tổng \(\sum_i2^{-\ell_i}\) không vượt 1.
- Độ dài trung bình không nhỏ hơn entropy trong mô hình giải mã duy nhất đã nêu.
- Mã Shannon đúng phân bố có phần dư dưới 1 bit trên ký hiệu.
- Với khối i.i.d. dài \(n\), phần dư làm tròn có thể được khống chế dưới \(1/n\) bit trên ký hiệu.

Nếu một tính toán có \(L<H\), trước tiên kiểm tra có bỏ sót dấu phân cách, độ dài, bảng mã hoặc ràng buộc giải mã không. Không vội kết luận đã vượt giới hạn thông tin của một mô hình mà thực tế phép tính không còn tuân theo.

## 15. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Mọi từ mã khác nhau thì mọi chuỗi đều giải mã duy nhất | Ghép nhiều từ mã có thể nhập nhằng nếu cấu trúc không phù hợp. |
| Entropy là độ dài đúng của mỗi từ mã | Entropy là giới hạn trung bình; độ dài thực có ràng buộc và có thể khác giữa các ký hiệu. |
| Mọi mã đều có \(L<H+1\) | Đây là bảo đảm tồn tại cho mã phù hợp, không cho mọi bảng mã tùy ý. |
| Huffman tối ưu cho mọi vấn đề nén | Tính tối ưu nêu ở đây dành cho mã tiền tố từng ký hiệu với xác suất cho trước. |
| Các bit riêng cân bằng thì chuỗi không thể nén | Phụ thuộc giữa các bit có thể làm entropy khối thấp. |
| Mã hóa khối luôn dễ cài đặt dù khối lớn | Số khả năng có thể tăng theo hàm mũ, cùng các chi phí bộ nhớ và độ trễ. |
| Một bộ nén tốt phải làm mọi tệp nhỏ đi | Phép đếm cho thấy không thể rút ngắn mọi chuỗi trong một mã không mất dữ liệu một-một. |
| Chỉ cần đo payload là biết kích thước tự đủ của tệp | Cần tính thông tin mô hình, tiêu đề, kết thúc và các thông tin phụ cần cho giải mã. |
| Entropy mẫu bằng giới hạn chính xác của mọi dữ liệu tương lai | Ước lượng nguồn và giả thiết ổn định cần được xét riêng. |
| Nguồn entropy 0 không cần bất kỳ thông tin nào trong mọi giao thức | Có thể vẫn cần mô tả độ dài hoặc tuân thủ ràng buộc định dạng. |

## 16. Bài tập tự kiểm tra

### Bài 1: Kiểm tra Kraft

Một danh sách độ dài là \((1,2,2)\). Có thể có mã tiền tố nhị phân với các độ dài đó không? Cho một ví dụ.

**Gợi ý đối chiếu:** Tổng Kraft bằng \(1/2+1/4+1/4=1\). Có thể dùng `0`, `10`, `11`.

### Bài 2: Không đủ nhánh

Bốn ký hiệu có độ dài đề xuất \((1,1,2,2)\). Danh sách có thỏa điều kiện cho mã tiền tố không?

**Gợi ý đối chiếu:** Tổng Kraft bằng \(1/2+1/2+1/4+1/4=1{,}5>1\), nên không thể.

### Bài 3: Cận entropy

Nguồn có xác suất \((1/2,1/4,1/4)\). Tính entropy và độ dài trung bình của mã `0`, `10`, `11`.

**Gợi ý đối chiếu:** Cả hai bằng 1,5 bit trên ký hiệu. Mã đạt cận dưới và tối ưu trong lớp đang xét.

### Bài 4: Mã hóa khối

Một nguồn i.i.d. có entropy 1,7 bit trên ký hiệu. Dùng khối dài 20. Theo cận Shannon, có thể bảo đảm độ dài trung bình trên ký hiệu nhỏ hơn mức nào?

**Gợi ý đối chiếu:** Có mã khối với độ dài trung bình trên ký hiệu nhỏ hơn \(1{,}7+1/20=1{,}75\) bit, đồng thời không thấp hơn 1,7 trong mô hình đó.

### Bài 5: Bit phụ thuộc

Một bit cân bằng được lặp 100 lần. Bộ giải mã biết trước độ dài là 100 và biết cơ chế lặp. Entropy khối là 100 hay 1 bit?

**Gợi ý đối chiếu:** Là 1 bit. Chỉ có hai khối khả thi, toàn 0 hoặc toàn 1. Tổng entropy biên không bằng entropy chung vì phụ thuộc hoàn toàn.

### Bài 6: Overhead

Một phương án giảm payload trung bình 0,5 bit trên ký hiệu nhưng cần thêm 100 bit mô tả. Trong mô hình chi phí này, cần hơn bao nhiêu ký hiệu để có tiết kiệm kỳ vọng dương?

**Gợi ý đối chiếu:** Cần \(0{,}5n>100\), tức \(n>200\).

### Bài 7: Không thể nén mọi chuỗi

Vì sao không thể gán cho mọi chuỗi 8 bit một chuỗi khác nhau có độ dài dưới 8 bit?

**Gợi ý đối chiếu:** Có 256 đầu vào, nhưng chỉ \(1+2+\cdots+2^7=255\) đầu ra ngắn hơn, kể cả chuỗi rỗng. Không thể tạo ánh xạ một-một.

## 17. Những điều cần nắm vững

Độ dài mã trung bình là kỳ vọng số bit theo phân bố nguồn. Với mã tiền tố hoặc giải mã duy nhất, bất đẳng thức Kraft–McMillan dẫn tới cận dưới \(L\ge H(X)\). Mã Shannon chứng minh tồn tại mã với \(L<H(X)+1\), còn Huffman tối ưu trung bình trong lớp mã tiền tố từng ký hiệu đã nêu.

Mã hóa khối làm phần dư do độ dài nguyên trên mỗi ký hiệu giảm đi. Với nguồn i.i.d., độ dài trung bình có thể tiến sát entropy; với nguồn phụ thuộc, đại lượng đúng là entropy chung hoặc tốc độ entropy theo mô hình tương ứng.

Giới hạn này nói về một nguồn và một quy tắc giải mã, không hứa mọi tệp đều ngắn hơn sau nén. Overhead, thông tin phụ, sai mô hình và chi phí tính toán quyết định cách giới hạn lý tưởng chuyển thành một định dạng thực tế. Giữ rõ các tầng đó giúp đánh giá đúng khả năng nén và tránh những kết luận mâu thuẫn giả tạo với entropy.