# Tập không đếm được và lập luận đường chéo

Lực lượng của một tập hợp mô tả số lượng phần tử của tập đó. Với tập hữu hạn, ta có thể đếm trực tiếp; với tập vô hạn, cần so sánh kích thước bằng cách ghép cặp các phần tử. Một điều bất ngờ của toán học là không phải mọi tập vô hạn đều có cùng lực lượng: tập số tự nhiên là vô hạn đếm được, trong khi tập số thực là không đếm được.

**Lập luận đường chéo Cantor** chứng minh rằng không thể liệt kê hết một số tập vô hạn, chẳng hạn tất cả các dãy nhị phân vô hạn hoặc tất cả số thực trong một khoảng. Ý tưởng là giả sử đã có một danh sách đầy đủ, rồi xây dựng một phần tử mới khác phần tử thứ nhất ở vị trí thứ nhất, khác phần tử thứ hai ở vị trí thứ hai, và cứ tiếp tục như vậy. Phần tử được tạo ra không thể xuất hiện ở bất kỳ vị trí nào trong danh sách.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, việc phân biệt tập đếm được và không đếm được giúp hiểu kích thước của không gian dữ liệu, tập chương trình, tập hàm và giới hạn của các cách liệt kê. Bài học trình bày khái niệm lực lượng, ví dụ về các tập đếm được, chứng minh đường chéo và các hệ quả đối với khoa học máy tính.

## 1. So sánh lực lượng bằng song ánh

Hai tập hợp \(A\) và \(B\) được xem là có cùng lực lượng nếu tồn tại một **song ánh** giữa chúng. Song ánh là hàm vừa đơn ánh (các đầu vào khác nhau có đầu ra khác nhau), vừa toàn ánh (mọi phần tử của tập đích đều được đạt tới).

Ta viết:

\[
|A|=|B|
\]

hoặc nói \(A\) và \(B\) tương đương về lực lượng.

Với tập hữu hạn, định nghĩa này khớp với cách đếm thông thường. Chẳng hạn, \(A=\{a,b,c\}\) và \(B=\{1,2,3\}\) có cùng lực lượng vì có thể ghép \(a\) với 1, \(b\) với 2 và \(c\) với 3.

Với tập vô hạn, ta vẫn dùng cách ghép cặp này. Hai tập vô hạn có cùng lực lượng nếu có thể ghép mỗi phần tử của tập này với đúng một phần tử của tập kia và không bỏ sót phần tử nào.

Ví dụ, tập số tự nhiên dương:

\[
\mathbb{N}^{+}=\{1,2,3,\ldots\}
\]

và tập số tự nhiên không âm:

\[
\mathbb{N}_0=\{0,1,2,3,\ldots\}
\]

có cùng lực lượng. Hàm:

\[
f:\mathbb{N}_0\to\mathbb{N}^{+},\qquad f(n)=n+1
\]

là song ánh. Việc thêm một phần tử 0 vào một tập vô hạn ở ví dụ này không làm thay đổi lực lượng.

Điều đó khác với trực giác đếm tập hữu hạn: nếu thêm một phần tử mới vào tập hữu hạn, lực lượng tăng đúng 1. Với tập vô hạn, cần xét khả năng ghép cặp thay vì chỉ dựa vào phép đếm tuần tự.

## 2. Tập hữu hạn, đếm được và không đếm được

Trong toán rời rạc, thuật ngữ **đếm được** (countable) thường được dùng theo quy ước bao gồm cả tập hữu hạn và tập vô hạn đếm được. Một số tài liệu dùng “đếm được” chỉ cho trường hợp vô hạn; vì vậy cần đọc quy ước của tài liệu. Trong bài này, ta dùng quy ước phổ biến: đếm được nghĩa là hữu hạn hoặc có thể thiết lập song ánh với \(\mathbb{N}_0\).

- **Tập hữu hạn:** có một số nguyên không âm \(n\) sao cho tập có đúng \(n\) phần tử.
- **Tập vô hạn đếm được:** có thể liệt kê thành một dãy \(a_0,a_1,a_2,\ldots\) sao cho mỗi phần tử xuất hiện đúng một lần và không có phần tử nào bị bỏ sót.
- **Tập không đếm được:** không hữu hạn và không thể ghép song ánh với tập số tự nhiên.

Một cách mô tả tương đương: tập vô hạn \(A\) là đếm được nếu tồn tại một song ánh \(f:\mathbb{N}_0\to A\). Dãy liệt kê chính là danh sách các giá trị \(f(0),f(1),f(2),\ldots\).

Nếu một tập vô hạn chỉ có thể được liệt kê bằng một danh sách vô hạn như vậy thì ta gọi nó là đếm được vô hạn. Nếu không tồn tại danh sách đầy đủ, tập đó là không đếm được.

### 2.1. Ví dụ về tập đếm được

Tập số tự nhiên \(\mathbb{N}_0\) hiển nhiên đếm được vì chính các phần tử đã được sắp theo thứ tự:

\[
0,1,2,3,\ldots
\]

Tập số nguyên \(\mathbb{Z}\) cũng đếm được. Có thể liệt kê:

\[
0,1,-1,2,-2,3,-3,\ldots
\]

Mỗi số nguyên xuất hiện đúng một lần. Một song ánh từ \(\mathbb{N}_0\) sang \(\mathbb{Z}\) có thể được định nghĩa:

\[
f(n)=
\begin{cases}
n/2,&n\text{ chẵn}\\
-(n+1)/2,&n\text{ lẻ}
\end{cases}
\]

Với \(n=0,1,2,3,\ldots\), dãy giá trị lần lượt là \(0,-1,1,-2,2,-3,\ldots\). Thứ tự liệt kê khác ví dụ trước nhưng vẫn bao phủ mọi số nguyên đúng một lần.

Điều đáng chú ý là \(\mathbb{Z}\) chứa cả số âm, số 0 và số dương, nhưng vẫn có thể liệt kê bằng số tự nhiên. Không cần danh sách kết thúc; chỉ cần mọi phần tử có một vị trí hữu hạn trong danh sách.

## 3. Tập số hữu tỉ là đếm được

Tập số hữu tỉ:

\[
\mathbb{Q}=\left\{\frac{p}{q}\mid p\in\mathbb{Z},\ q\in\mathbb{Z},\ q\ne0\right\}
\]

cũng là đếm được, dù giữa hai số hữu tỉ bất kỳ luôn có vô số số hữu tỉ khác.

Ta có thể giải thích bằng cách trước tiên xét các phân số dương \(\frac{p}{q}\) với \(p,q\in\mathbb{N}^{+}\). Mỗi phân số được biểu diễn bởi một cặp số nguyên dương \((p,q)\). Các cặp này có thể được liệt kê theo tổng \(p+q\):

- Tổng bằng 2: \((1,1)\).
- Tổng bằng 3: \((1,2),(2,1)\).
- Tổng bằng 4: \((1,3),(2,2),(3,1)\).
- Tổng bằng 5: \((1,4),(2,3),(3,2),(4,1)\).
- Tiếp tục với các tổng lớn hơn.

Mỗi cặp số nguyên dương xuất hiện ở một đường chéo hữu hạn vì \(p+q\) có một giá trị nguyên dương xác định. Ta có thể bỏ các phân số trùng giá trị, chẳng hạn \(\frac{1}{2}\) và \(\frac{2}{4}\), để mỗi số hữu tỉ dương chỉ xuất hiện một lần.

Sau đó thêm số 0 và các số hữu tỉ âm bằng cách đổi dấu. Ta vẫn có một danh sách vô hạn bao phủ toàn bộ \(\mathbb{Q}\). Vì thế \(\mathbb{Q}\) là đếm được.

Kết quả này cho thấy “nằm dày đặc trên trục số” không đồng nghĩa với “không đếm được”. Tập số hữu tỉ có phần tử nằm giữa hai số thực phân biệt bất kỳ, nhưng vẫn có thể liệt kê bằng một dãy.

## 4. Tích của hai tập đếm được vẫn đếm được

Một kết quả hữu ích là tích Descartes của hai tập đếm được cũng đếm được. Ta minh họa với:

\[
\mathbb{N}_0\times\mathbb{N}_0
\]

Các cặp số tự nhiên có thể được liệt kê theo đường chéo \(i+j=k\):

\[
\begin{aligned}
&(0,0),\\
&(0,1),(1,0),\\
&(0,2),(1,1),(2,0),\\
&(0,3),(1,2),(2,1),(3,0),\ldots
\end{aligned}
\]

Mỗi đường chéo chứa hữu hạn cặp, và mọi cặp \((i,j)\) thuộc đúng một đường chéo có tổng \(i+j\). Do đó, danh sách này bao phủ mọi cặp số tự nhiên.

Nếu \(A\) và \(B\) đều vô hạn đếm được, ta có thể liệt kê chúng lần lượt:

\[
A=\{a_0,a_1,\ldots\},\qquad
B=\{b_0,b_1,\ldots\}
\]

Rồi dùng cách liệt kê đường chéo cho các chỉ số \((i,j)\) để liệt kê các cặp \((a_i,b_j)\). Nếu một trong hai tập hữu hạn, ta liệt kê lần lượt các bản sao hữu hạn của tập còn lại; nếu cả hai hữu hạn thì tích cũng hữu hạn. Vì vậy tích của hai tập đếm được luôn đếm được. Bằng quy nạp theo số tập, tích hữu hạn của các tập đếm được cũng đếm được.

Kết quả này là cơ sở cho nhiều chứng minh về tập đếm được, bao gồm tính đếm được của tập các chuỗi hữu hạn trên một bảng chữ cái hữu hạn.

## 5. Lập luận đường chéo Cantor trên các dãy nhị phân

Xét tập tất cả các dãy nhị phân vô hạn:

\[
S=\{(a_1,a_2,a_3,\ldots)\mid a_i\in\{0,1\}\}
\]

Mỗi phần tử của \(S\) là một dãy vô hạn chỉ gồm các bit 0 và 1. Ta sẽ chứng minh \(S\) không đếm được.

**Giả sử ngược lại** rằng \(S\) đếm được. Khi đó có thể liệt kê tất cả các dãy thành:

\[
s^{(1)},s^{(2)},s^{(3)},\ldots
\]

Viết các dãy thành bảng, trong đó hàng thứ \(i\) là dãy thứ \(i\), cột thứ \(j\) là bit thứ \(j\):

| Dãy | Bit 1 | Bit 2 | Bit 3 | Bit 4 | ... |
|---|---:|---:|---:|---:|---|
| \(s^{(1)}\) | \(a_{11}\) | \(a_{12}\) | \(a_{13}\) | \(a_{14}\) | ... |
| \(s^{(2)}\) | \(a_{21}\) | \(a_{22}\) | \(a_{23}\) | \(a_{24}\) | ... |
| \(s^{(3)}\) | \(a_{31}\) | \(a_{32}\) | \(a_{33}\) | \(a_{34}\) | ... |
| \(s^{(4)}\) | \(a_{41}\) | \(a_{42}\) | \(a_{43}\) | \(a_{44}\) | ... |
| ... | ... | ... | ... | ... | ... |

Các phần tử trên đường chéo chính là:

\[
a_{11},a_{22},a_{33},a_{44},\ldots
\]

Ta xây dựng một dãy mới \(t=(t_1,t_2,\ldots)\) bằng cách đảo bit trên đường chéo:

\[
t_i=1-a_{ii}
\]

Vì \(a_{ii}\) chỉ có thể là 0 hoặc 1, nên \(t_i\) cũng là một bit. Do đó \(t\in S\).

Bây giờ so sánh \(t\) với từng dãy trong danh sách:

- \(t\) khác \(s^{(1)}\) tại bit thứ nhất.
- \(t\) khác \(s^{(2)}\) tại bit thứ hai.
- \(t\) khác \(s^{(3)}\) tại bit thứ ba.
- Tổng quát, \(t\) khác \(s^{(i)}\) tại bit thứ \(i\).

Vì thế \(t\) không trùng với bất kỳ dãy nào trong danh sách. Điều này mâu thuẫn với giả thiết danh sách chứa mọi phần tử của \(S\).

Vậy tập tất cả các dãy nhị phân vô hạn là **không đếm được**.

### 5.1. Vì sao lập luận này không phụ thuộc vào thứ tự liệt kê?

Ta không cần biết danh sách được tạo ra theo quy tắc nào. Danh sách có thể sắp xếp theo độ phức tạp, theo thời điểm tạo, hoặc theo một thứ tự bất kỳ. Chỉ cần mỗi dãy được gán một vị trí hữu hạn trong danh sách.

Phần tử đường chéo được tạo ra dựa trực tiếp trên danh sách giả định. Nó được thiết kế để khác phần tử ở hàng thứ \(i\) tại cột thứ \(i\), nên không thể xuất hiện ở bất kỳ hàng nào. Đây là điểm cốt lõi của lập luận đường chéo: tạo ra một đối tượng nằm ngoài mọi danh sách được giả sử là đầy đủ.

## 6. Chứng minh tập số thực trong một khoảng là không đếm được

Tập các dãy nhị phân vô hạn đã không đếm được. Ta có thể dùng ý tưởng này để suy ra có rất nhiều số thực, và cụ thể khoảng \((0,1)\) không đếm được.

Một cách chứng minh trực tiếp dùng biểu diễn thập phân.

**Giả sử ngược lại** mọi số thực trong \((0,1)\) có thể được liệt kê:

\[
r_1,r_2,r_3,\ldots
\]

Với mỗi số \(r_i\), chọn biểu diễn thập phân chuẩn:

\[
r_i=0.a_{i1}a_{i2}a_{i3}\ldots
\]

Trong đó ta chọn biểu diễn không kết thúc bằng một dãy vô hạn chữ số 9; số thập phân hữu hạn được viết với các chữ số 0 ở cuối. Quy ước này loại bỏ nhập nhằng kiểu \(0.5000\ldots=0.4999\ldots\).

Tạo số mới:

\[
x=0.b_1b_2b_3\ldots
\]

với:

\[
b_i=
\begin{cases}
1,&a_{ii}\ne1\\
2,&a_{ii}=1
\end{cases}
\]

Số \(x\) thuộc \((0,1)\), vì nó có biểu diễn thập phân bắt đầu bằng 0 và các chữ số sau dấu phẩy chỉ là 1 hoặc 2. Biểu diễn này không kết thúc bằng một dãy 9 và cũng không phải số thập phân hữu hạn, nên không gặp nhập nhằng với dạng biểu diễn khác.

Với mỗi \(i\), chữ số thứ \(i\) của \(x\) khác chữ số thứ \(i\) của \(r_i\). Vì vậy \(x\ne r_i\) với mọi \(i\). Ta đã tạo được một số thực trong \((0,1)\) không có trong danh sách giả định, mâu thuẫn.

Do đó:

\[
(0,1)\text{ là tập không đếm được}
\]

Vì \((0,1)\subset\mathbb{R}\), tập số thực \(\mathbb{R}\) cũng không đếm được.

### 6.1. Cách nhìn qua biểu diễn tam phân

Có thể liên hệ các dãy nhị phân với một tập con của đoạn \([0,1]\). Với mỗi dãy bit \(a_1,a_2,\ldots\), tạo số:

\[
x=\sum_{n=1}^{\infty}\frac{2a_n}{3^n}
\]

Đây là số có biểu diễn tam phân chỉ dùng các chữ số 0 và 2. Ánh xạ từ dãy bit sang số thực này là đơn ánh: nếu hai dãy khác nhau lần đầu tại vị trí \(k\), chênh lệch ở chữ số thứ \(k\) lớn hơn tổng chênh lệch tối đa có thể bù từ tất cả chữ số phía sau. Vì vậy hai dãy tạo ra hai số khác nhau.

Tập các số có biểu diễn tam phân chỉ gồm 0 và 2 là tập Cantor. Vì nó chứa một bản sao đơn ánh của tập tất cả dãy nhị phân vô hạn, tập Cantor không đếm được. Đây là một cách khác để thấy đoạn số thực chứa một tập không đếm được.

## 7. Định lý Cantor về tập lũy thừa

Với một tập \(A\), **tập lũy thừa** của \(A\), ký hiệu \(\mathcal{P}(A)\), là tập tất cả các tập con của \(A\):

\[
\mathcal{P}(A)=\{X\mid X\subseteq A\}
\]

Nếu \(A\) có \(n\) phần tử thì tập lũy thừa có \(2^n\) phần tử, vì mỗi phần tử của \(A\) có hai lựa chọn độc lập: được chọn vào tập con hoặc không được chọn.

Ví dụ, nếu \(A=\{a,b\}\), thì:

\[
\mathcal{P}(A)=\{\varnothing,\{a\},\{b\},\{a,b\}\}
\]

có bốn phần tử.

Định lý Cantor khẳng định rằng với mọi tập \(A\), không có song ánh từ \(A\) đến \(\mathcal{P}(A)\). Nói cách khác, tập lũy thừa có lực lượng lớn hơn tập ban đầu theo nghĩa so sánh lực lượng thông thường.

### 7.1. Chứng minh bằng đường chéo

Giả sử tồn tại một hàm toàn ánh:

\[
f:A\to\mathcal{P}(A)
\]

Điều này có nghĩa là mọi tập con \(X\subseteq A\) đều bằng \(f(a)\) với ít nhất một \(a\in A\).

Ta xây dựng tập con:

\[
D=\{a\in A\mid a\notin f(a)\}
\]

Theo định nghĩa, \(D\subseteq A\), nên \(D\in\mathcal{P}(A)\).

Vì \(f\) được giả sử là toàn ánh, phải tồn tại \(d\in A\) sao cho:

\[
f(d)=D
\]

Xét câu hỏi \(d\) có thuộc \(D\) hay không:

\[
d\in D\iff d\notin f(d)
\]

Nhưng \(f(d)=D\), nên:

\[
d\in D\iff d\notin D
\]

Đây là mâu thuẫn. Vì vậy không tồn tại hàm toàn ánh từ \(A\) đến \(\mathcal{P}(A)\), và đặc biệt không tồn tại song ánh giữa hai tập.

Mặt khác, ánh xạ \(a\mapsto\{a\}\) là đơn ánh từ \(A\) vào \(\mathcal{P}(A)\). Do đó tập lũy thừa có lực lượng lớn hơn tập ban đầu theo định lý Cantor.

### 7.2. Hệ quả với tập số tự nhiên

Đặt \(A=\mathbb{N}_0\). Ta có:

\[
\mathcal{P}(\mathbb{N}_0)
\]

là tập tất cả các tập con của số tự nhiên. Theo định lý Cantor, tập này không thể được liệt kê bằng một dãy đánh số bởi các số tự nhiên.

Mỗi tập con của \(\mathbb{N}_0\) có thể được biểu diễn bằng một dãy bit vô hạn: bit thứ \(n\) bằng 1 nếu \(n\) thuộc tập con, và bằng 0 nếu không thuộc. Vì vậy, tập lũy thừa của \(\mathbb{N}_0\) tương ứng với tập tất cả các dãy nhị phân vô hạn.

Điều này nối hai cách chứng minh đường chéo: một cách làm việc trực tiếp với dãy bit, cách còn lại làm việc với các tập con.

## 8. Vì sao tập đếm được vẫn có thể rất lớn?

Một tập đếm được không nhất thiết nhỏ theo nghĩa hữu hạn. Tập số nguyên và tập số hữu tỉ đều vô hạn, nhưng vẫn đếm được. Một tập có thể chứa vô hạn phần tử và vẫn có thể liệt kê bằng các chỉ số tự nhiên.

Tập số hữu tỉ còn dày đặc trong \(\mathbb{R}\): giữa hai số thực \(a<b\), luôn có một số hữu tỉ. Thậm chí có vô hạn số hữu tỉ trong khoảng đó. Tuy nhiên, toàn bộ \(\mathbb{Q}\) vẫn đếm được.

Ngược lại, khoảng \((0,1)\) chứa không đếm được số thực. Vì vậy, không thể có một danh sách \(r_1,r_2,\ldots\) bao phủ toàn bộ các số thực trong khoảng này.

Không nên suy luận rằng một tập không đếm được chỉ vì nó “có rất nhiều phần tử”, hoặc một tập đếm được vì các phần tử của nó có thể viết bằng ký hiệu ngắn. Khái niệm quyết định là có tồn tại một phép liệt kê đầy đủ bằng các chỉ số tự nhiên hay không.

## 9. Tập hợp chuỗi hữu hạn và chuỗi vô hạn trong khoa học máy tính

Giả sử \(\Sigma\) là một bảng chữ cái hữu hạn, chẳng hạn:

\[
\Sigma=\{0,1\}
\]

Tập \(\Sigma^*\) gồm tất cả các chuỗi hữu hạn tạo từ các ký hiệu trong \(\Sigma\), bao gồm cả chuỗi rỗng. Tập này là đếm được vì có thể liệt kê theo độ dài:

- Độ dài 0: chuỗi rỗng.
- Độ dài 1: 0, 1.
- Độ dài 2: 00, 01, 10, 11.
- Độ dài 3: 000, 001, 010, 011, 100, 101, 110, 111.
- Tiếp tục với độ dài tăng dần.

Với mỗi độ dài hữu hạn \(n\), chỉ có hữu hạn chuỗi độ dài \(n\). Hợp của các tập chuỗi theo từng độ dài, được đánh chỉ số bởi số tự nhiên, là đếm được.

Trong khi đó, tập \(\Sigma^\omega\) gồm tất cả các chuỗi vô hạn trên bảng chữ cái \(\Sigma=\{0,1\}\) không đếm được, như đã chứng minh bằng lập luận đường chéo.

Sự khác biệt này có ý nghĩa trong khoa học máy tính:

- Một dữ liệu đầu vào hữu hạn được mã hóa thành một chuỗi hữu hạn.
- Một luồng vô hạn hoặc một dãy bit vô hạn là đối tượng toán học thuộc một không gian lớn hơn.
- Không thể liệt kê mọi luồng nhị phân vô hạn bằng một danh sách đếm được.

## 10. Có nhiều hàm hơn chương trình

Một chương trình hữu hạn có thể được mã hóa thành một chuỗi hữu hạn trên một bảng chữ cái hữu hạn. Vì tập các chuỗi hữu hạn là đếm được, tập tất cả chương trình cũng đếm được.

Mỗi chương trình xác định nhiều nhất một hàm đầu ra theo mô hình tính toán đang xét. Do đó, tập các hàm có thể tính được bằng chương trình hữu hạn là đếm được.

Tuy nhiên, tập tất cả các hàm Boolean trên số tự nhiên:

\[
f:\mathbb{N}_0\to\{0,1\}
\]

là không đếm được. Mỗi hàm như vậy tương ứng với một dãy bit vô hạn:

\[
(f(0),f(1),f(2),\ldots)
\]

Mà tập tất cả dãy bit vô hạn đã được chứng minh là không đếm được.

Suy ra có nhiều hàm Boolean trên \(\mathbb{N}_0\) hơn số chương trình hữu hạn. Vì vậy, tồn tại các hàm không thể được tính bởi bất kỳ chương trình nào trong mô hình chương trình hữu hạn đã xét. Nói cách khác, **không phải mọi hàm toán học đều tính được**.

Lập luận này không cần chỉ ra cụ thể một hàm không tính được. Nó chứng minh sự tồn tại bằng cách so sánh lực lượng: tập hàm là không đếm được, còn tập chương trình là đếm được.

Đây là một kết quả nền tảng để hiểu giới hạn của tính toán. Việc có thể mô tả một hàm bằng định nghĩa toán học không bảo đảm tồn tại thuật toán hữu hạn tính được giá trị của nó trên mọi đầu vào.

## 11. Lực lượng và giới hạn của việc liệt kê

Lập luận đường chéo không chỉ nói rằng một danh sách cụ thể bị thiếu phần tử. Nó cho thấy mọi danh sách có thể được đề xuất đều thiếu ít nhất một phần tử được tạo ra từ chính danh sách đó.

Quy trình tổng quát:

1. Giả sử tập cần xét có thể liệt kê thành \(x_1,x_2,x_3,\ldots\).
2. Xác định một đặc trưng ở vị trí thứ \(i\) của phần tử thứ \(i\).
3. Tạo đối tượng mới bằng cách thay đổi đặc trưng đó ở từng vị trí.
4. Chứng minh đối tượng mới thuộc tập đang xét.
5. Chứng minh đối tượng mới khác phần tử thứ \(i\) tại vị trí \(i\), với mọi \(i\).
6. Kết luận danh sách giả định không đầy đủ.

Điều quan trọng là đối tượng mới phải vẫn nằm trong tập đang xét. Với dãy nhị phân, đổi 0 thành 1 và 1 thành 0 luôn tạo ra một dãy nhị phân hợp lệ. Với số thập phân, ta chọn chữ số 1 hoặc 2 để số mới vẫn nằm trong khoảng \((0,1)\).

Nếu chỉ tạo ra một chuỗi ký hiệu không thuộc miền đối tượng, ta chưa chứng minh được tập ban đầu không đếm được.

## 12. Phân biệt lập luận đường chéo với liệt kê thông thường

Liệt kê thông thường có thể chứng minh một tập là đếm được khi ta đưa ra một danh sách bao phủ mọi phần tử và có thể xác định vị trí của từng phần tử.

Lập luận đường chéo dùng chiều ngược lại: giả sử một danh sách như vậy tồn tại, rồi xây dựng một phần tử chắc chắn bị bỏ sót.

Hai cách lập luận có vai trò khác nhau:

| Mục tiêu | Cách tiếp cận |
|---|---|
| Chứng minh tập đếm được | Xây dựng một phép liệt kê hoặc song ánh với \(\mathbb{N}_0\) |
| Chứng minh tập không đếm được | Giả sử có liệt kê rồi tạo phần tử ngoài danh sách, hoặc dùng định lý Cantor |
| Chứng minh hai tập cùng lực lượng | Xây dựng song ánh giữa chúng |
| Chứng minh tập này không thể được liệt kê bởi tập kia | Chỉ ra không tồn tại song ánh hoặc không tồn tại toàn ánh thích hợp |

Không thể chứng minh một tập không đếm được chỉ bằng cách thử liệt kê vài phần tử rồi nhận thấy danh sách chưa kết thúc. Một danh sách vô hạn có thể tiếp tục mãi và vẫn bao phủ toàn bộ tập. Cần một lập luận tổng quát loại trừ mọi danh sách.

## 13. Những lỗi thường gặp

1. **Nhầm vô hạn với không đếm được:** \(\mathbb{N}_0\), \(\mathbb{Z}\) và \(\mathbb{Q}\) đều vô hạn nhưng đếm được.
2. **Cho rằng tập dày đặc là không đếm được:** \(\mathbb{Q}\) dày đặc trong \(\mathbb{R}\) nhưng vẫn đếm được.
3. **Nhầm liệt kê vô hạn với liệt kê không đầy đủ:** danh sách có thể vô hạn và vẫn bao phủ toàn bộ tập.
4. **Quên giả thiết phản chứng:** cần nói rõ ta giả sử có một danh sách chứa mọi phần tử trước khi xây dựng phần tử đường chéo.
5. **Tạo đối tượng ngoài miền:** đối tượng mới phải thuộc chính tập đang được chứng minh là không đếm được.
6. **Không chứng minh khác từng hàng:** phải chỉ ra phần tử mới khác hàng thứ \(i\) tại vị trí thứ \(i\), với mọi \(i\).
7. **Bỏ qua nhập nhằng biểu diễn thập phân:** các biểu diễn như \(0.5000\ldots\) và \(0.4999\ldots\) là cùng một số; cần chọn biểu diễn chuẩn hoặc dùng dãy nhị phân và ánh xạ đơn ánh.
8. **Nhầm tập chương trình với tập hàm:** một chương trình có thể mô tả một hàm, nhưng có nhiều hàm toán học không được chương trình hữu hạn nào tính được.
9. **Dùng ví dụ hữu hạn để kết luận về tập vô hạn:** một danh sách hữu hạn không cho biết tập vô hạn có đếm được hay không.

## 14. Quy trình giải bài tập về tập không đếm được

Khi gặp một bài toán về lực lượng, có thể làm theo trình tự:

1. **Xác định đối tượng:** tập đang xét gồm số, dãy, chuỗi, hàm hay tập con?
2. **Xác định mục tiêu:** cần chứng minh hữu hạn, đếm được, cùng lực lượng hay không đếm được?
3. **Nếu muốn chứng minh đếm được:** tìm cách liệt kê theo độ dài, theo tổng chỉ số hoặc bằng một song ánh.
4. **Nếu muốn chứng minh không đếm được:** cân nhắc lập luận đường chéo hoặc định lý Cantor về tập lũy thừa.
5. **Nêu rõ giả thiết phản chứng:** viết dạng danh sách hoặc hàm toàn ánh giả định.
6. **Xây dựng phần tử đường chéo:** thay đổi thành phần thứ \(i\) ở vị trí \(i\).
7. **Kiểm tra phần tử mới thuộc tập:** bảo đảm đối tượng tạo ra hợp lệ.
8. **Chỉ ra mâu thuẫn:** chứng minh phần tử mới khác mọi phần tử trong danh sách.
9. **Kết luận đúng phạm vi:** nêu chính xác tập nào không đếm được và hệ quả nào được suy ra.

## Kết luận

Tập đếm được là tập hữu hạn hoặc có thể liệt kê đầy đủ bằng các chỉ số tự nhiên. Tập số nguyên và tập số hữu tỉ là những ví dụ vô hạn đếm được, trong khi tập các dãy nhị phân vô hạn và tập số thực trong một khoảng là không đếm được.

Lập luận đường chéo Cantor chứng minh tính không đếm được bằng cách tạo một phần tử khác phần tử thứ \(i\) tại vị trí thứ \(i\) trong mọi danh sách giả định. Định lý Cantor mở rộng ý tưởng này cho tập lũy thừa của bất kỳ tập nào. Trong khoa học máy tính, các kết quả đó giải thích vì sao tập chuỗi hữu hạn và tập chương trình là đếm được, nhưng tập các dãy vô hạn và tập hàm Boolean trên số tự nhiên là không đếm được; do đó có những hàm toán học không thể được tính bằng chương trình hữu hạn.
