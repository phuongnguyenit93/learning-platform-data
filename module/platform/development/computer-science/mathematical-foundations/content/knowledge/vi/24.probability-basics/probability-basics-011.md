# Phân biệt độc lập với xung khắc

Hai biến cố **xung khắc** không thể cùng xảy ra. Hai biến cố **độc lập** có xác suất đồng thời bằng tích các xác suất riêng. Hai phát biểu này mô tả những quan hệ khác nhau, dù trong ngôn ngữ thường ngày chúng dễ bị trộn lẫn.

Nếu hai biến cố xung khắc đều có xác suất dương, việc biết một biến cố xảy ra sẽ loại trừ biến cố kia. Vì thế chúng phụ thuộc, thay vì độc lập.

Bài học làm rõ định nghĩa, điều kiện biên, cách kiểm tra bằng số và những tình huống dễ nhầm trong mô hình phần mềm. Mục tiêu là chọn đúng quy tắc cộng hoặc nhân xác suất và diễn đạt quan hệ giữa các biến cố một cách có căn cứ.

## 1. Hai câu hỏi khác nhau

Cho hai biến cố \(A,B\) trong cùng một không gian xác suất \((\Omega,P)\).

Câu hỏi về xung khắc là:

> Có kết quả nào làm cả \(A\) và \(B\) cùng xảy ra không?

Câu hỏi về độc lập là:

> Xác suất đồng thời có bằng tích hai xác suất riêng không?

Câu hỏi đầu liên quan trực tiếp đến quan hệ tập hợp. Câu hỏi sau phụ thuộc vào cách gán xác suất.

| Khái niệm | Định nghĩa | Loại quan hệ |
|---|---|---|
| Xung khắc, rời nhau | \(A\cap B=\varnothing\) | Không có kết quả chung |
| Độc lập | \(P(A\cap B)=P(A)P(B)\) | Xác suất đồng thời phân tích thành tích |

Hai tập không thay đổi có thể độc lập dưới một cách gán xác suất và phụ thuộc dưới một cách gán khác. Tính rời nhau của chính các tập thì không thay đổi khi chỉ thay xác suất.

## 2. Xung khắc: một biến cố xảy ra sẽ loại trừ biến cố kia

Hai biến cố \(A,B\) xung khắc khi

\[
\boxed{A\cap B=\varnothing.}
\]

Ví dụ, một lần gieo xúc xắc có kết quả

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Đặt:

\[
A=\{1\},\qquad B=\{6\}.
\]

Một lần gieo không thể đồng thời ra 1 và ra 6, nên hai biến cố xung khắc. Ta luôn có

\[
P(A\cap B)=0.
\]

Nếu xúc xắc công bằng, \(P(A)=P(B)=1/6\). Biết đã ra 1 thì xác suất ra 6 trong chính lần gieo đó bằng \(0\).

### 2.1. Công thức cộng khi xung khắc

Công thức hợp tổng quát là

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B).
\]

Với hai biến cố xung khắc, phần giao rỗng, nên

\[
\boxed{P(A\cup B)=P(A)+P(B).}
\]

Xác suất ra 1 hoặc ra 6 trong ví dụ là \(1/3\).

### 2.2. Xung khắc không đồng nghĩa với đối nhau

Hai biến cố đối nhau \(A,A^c\) luôn xung khắc và còn thỏa

\[
A\cup A^c=\Omega.
\]

Hai biến cố xung khắc bất kỳ không nhất thiết phủ hết không gian mẫu. “Ra 1” và “ra 6” còn bỏ lại các kết quả \(2,3,4,5\).

Để kết luận \(B=A^c\), cần cả hai điều kiện:

\[
A\cap B=\varnothing,
\qquad
A\cup B=\Omega.
\]

## 3. Độc lập: xác suất có thể tách thành tích

Hai biến cố độc lập khi

\[
\boxed{P(A\cap B)=P(A)P(B).}
\]

Định nghĩa này áp dụng cả khi một xác suất riêng bằng \(0\) hoặc \(1\), vì nó không cần chia cho một xác suất.

Nếu \(P(A)>0\), định nghĩa tương đương với

\[
P(B\mid A)=\frac{P(A\cap B)}{P(A)}=P(B).
\]

Nghĩa là biết \(A\) đã xảy ra không làm thay đổi xác suất của \(B\). Nếu \(P(B)>0\), ta cũng có tương đương đối xứng:

\[
P(A\mid B)=P(A).
\]

Độc lập là quan hệ đối xứng; không có chuyện \(A\) độc lập với \(B\) nhưng \(B\) lại phụ thuộc vào \(A\) trong cùng một mô hình.

### 3.1. Ví dụ hai đồng xu

Gieo hai đồng xu công bằng, độc lập. Không gian mẫu gồm bốn kết quả đồng khả năng:

\[
\Omega=\{NN,NS,SN,SS\},
\]

trong đó \(N\) là ngửa và \(S\) là sấp; vị trí đầu thuộc đồng thứ nhất.

Đặt:

\[
A=\{NN,NS\}:\text{ đồng thứ nhất ngửa},
\]

\[
B=\{NN,SN\}:\text{ đồng thứ hai ngửa}.
\]

Ta có:

\[
P(A)=\frac12,\quad P(B)=\frac12,
\quad P(A\cap B)=P(\{NN\})=\frac14.
\]

Do đó \(A,B\) độc lập. Chúng không xung khắc: kết quả \(NN\) làm cả hai cùng xảy ra.

### 3.2. Công thức hợp khi độc lập

Thay công thức tích vào công thức hợp:

\[
\boxed{P(A\cup B)=P(A)+P(B)-P(A)P(B).}
\]

Với hai đồng xu, xác suất ít nhất một đồng ngửa là

\[
\frac12+\frac12-\frac14=\frac34.
\]

Không thể cộng thành \(1\), vì hai biến cố có phần chồng lấn.

## 4. Vì sao xung khắc thường có nghĩa là phụ thuộc?

Giả sử \(A,B\) xung khắc và

\[
P(A)>0,\qquad P(B)>0.
\]

Vì xung khắc:

\[
P(A\cap B)=0.
\]

Nhưng do hai xác suất đều dương:

\[
P(A)P(B)>0.
\]

Hai đại lượng không bằng nhau, nên \(A,B\) không độc lập.

Có thể thấy cùng kết luận bằng xác suất có điều kiện:

\[
P(B\mid A)=\frac{0}{P(A)}=0\ne P(B).
\]

Ví dụ, “yêu cầu có trạng thái cuối cùng thành công” và “yêu cầu có trạng thái cuối cùng thất bại” là xung khắc nếu mỗi yêu cầu có đúng một trạng thái cuối cùng trong hai loại. Nếu cả hai loại đều có xác suất dương, chúng phụ thuộc.

Việc loại trừ nhau là một quan hệ rất mạnh: thông tin về một biến cố quyết định rằng biến cố kia không xảy ra.

## 5. Ngoại lệ: một biến cố có xác suất bằng không

Phát biểu “xung khắc thì không độc lập” cần điều kiện hai xác suất đều dương.

Nếu \(A,B\) xung khắc, điều kiện độc lập trở thành

\[
0=P(A)P(B).
\]

Vì thế:

\[
\boxed{
A,B\text{ xung khắc và độc lập}
\quad\Longleftrightarrow\quad
P(A)=0\text{ hoặc }P(B)=0,
}
\]

với giả thiết xung khắc được giữ trong cả hai chiều.

Ví dụ, \(A=\varnothing\), \(B\) là biến cố bất kỳ. Khi đó:

\[
A\cap B=\varnothing,
\qquad
P(A\cap B)=0=P(A)P(B).
\]

Chúng vừa xung khắc vừa độc lập theo định nghĩa xác suất.

Trong mô hình hữu hạn mà mọi kết quả có xác suất dương, biến cố xác suất bằng không phải là tập rỗng. Trong mô hình tổng quát, một biến cố không rỗng vẫn có thể có xác suất bằng không. Vì vậy cần phân biệt:

- \(A\cap B=\varnothing\): giao thực sự không có phần tử.
- \(P(A\cap B)=0\): giao có xác suất bằng không, chưa nhất thiết rỗng.

Định nghĩa xung khắc trong bài là điều kiện tập hợp thứ nhất. Những công thức xác suất chỉ nhìn thấy giá trị xác suất, nên có thể không phân biệt được các tập chỉ khác nhau trên phần xác suất bằng không.

## 6. Độc lập không đòi hỏi hai phép thử khác nhau

Hai biến cố có thể được xác định trên cùng một lần gieo xúc xắc và vẫn độc lập.

Với xúc xắc công bằng, đặt:

\[
A=\{2,4,6\}:\text{ kết quả chẵn},
\]

\[
B=\{3,6\}:\text{ kết quả chia hết cho 3}.
\]

Khi đó:

\[
P(A)=\frac36=\frac12,
\qquad
P(B)=\frac26=\frac13,
\]

\[
A\cap B=\{6\},
\qquad
P(A\cap B)=\frac16=\frac12\cdot\frac13.
\]

Hai biến cố độc lập dù được mô tả bằng cùng một kết quả xúc xắc. Tính độc lập được xác định bởi phân phối xác suất, không phải số thiết bị hoặc số câu điều kiện trong chương trình.

Ngược lại, hai thiết bị vật lý khác nhau có thể cho các biến cố phụ thuộc nếu dùng chung nguồn điện hoặc cùng chịu một điều kiện môi trường.

### 6.1. Thay phân phối có thể làm mất độc lập

Giữ nguyên hai tập \(A=\{2,4,6\}\), \(B=\{3,6\}\), nhưng xét xúc xắc lệch với:

\[
P(6)=\frac12,
\qquad
P(k)=\frac1{10}\text{ với }k\in\{1,2,3,4,5\}.
\]

Ta có:

\[
P(A)=0{,}7,\qquad P(B)=0{,}6,
\qquad P(A\cap B)=0{,}5.
\]

Tích hai xác suất riêng là \(0{,}42\), khác \(0{,}5\), nên hai biến cố không còn độc lập.

Các tập và phần giao không đổi. Chỉ cách gán xác suất thay đổi, nhưng kết luận độc lập đã thay đổi theo.

## 7. Chồng lấn cũng không đủ để kết luận độc lập

Nếu \(A\cap B\ne\varnothing\), ta chỉ biết hai biến cố có thể cùng xảy ra trong mô hình tập hợp. Chưa biết xác suất giao có bằng tích hay không.

Với xúc xắc công bằng, đặt:

\[
A=\{2,4,6\},
\qquad
C=\{4,5,6\}.
\]

Ta có:

\[
P(A\cap C)=\frac26=\frac13,
\]

trong khi

\[
P(A)P(C)=\frac12\cdot\frac12=\frac14.
\]

Vì \(1/3\ne1/4\), chúng phụ thuộc, dù có phần giao.

Ba trường hợp phổ biến có thể phân biệt như sau:

| Trường hợp | Có phần giao? | Có độc lập? |
|---|---|---|
| Hai đồng xu độc lập đều ngửa | Có | Có |
| Một lần xúc xắc ra 1 và ra 6 | Không | Không, khi cả hai xác suất dương |
| Một lần xúc xắc chẵn và ít nhất bằng 4 | Có | Không |

Không thể dùng một hình vẽ hai vùng chồng nhau để chứng minh độc lập. Phải xét thêm số đo xác suất của các vùng.

## 8. Kiểm tra độc lập bằng bảng hai chiều

Giả sử:

\[
p=P(A),\qquad q=P(B),\qquad r=P(A\cap B).
\]

Bảng phân chia không gian mẫu:

| | \(B\) | \(B^c\) | Tổng |
|---|---:|---:|---:|
| \(A\) | \(r\) | \(p-r\) | \(p\) |
| \(A^c\) | \(q-r\) | \(1-p-q+r\) | \(1-p\) |
| Tổng | \(q\) | \(1-q\) | 1 |

Hai phép kiểm tra khác nhau:

- Xung khắc yêu cầu giao rỗng; trong mô hình hữu hạn có mọi kết quả xác suất dương, điều này tương đương ô \(r\) bằng \(0\).
- Độc lập yêu cầu \(r=pq\).

Nếu độc lập, cả bốn ô có dạng tích trọng số hàng và cột:

\[
pq,\quad p(1-q),\quad(1-p)q,\quad(1-p)(1-q).
\]

### Ví dụ bằng một mô hình hữu hạn

Chọn đều một bản ghi trong 1.000 bản ghi. Có 200 bản ghi thỏa \(A\), 300 bản ghi thỏa \(B\), và 60 bản ghi thỏa cả hai.

Khi đó:

\[
P(A)=0{,}2,\quad P(B)=0{,}3,\quad
P(A\cap B)=0{,}06.
\]

Vì \(0{,}06=0{,}2\times0{,}3\), hai biến cố độc lập trong mô hình chọn đều tập bản ghi này. Chúng không xung khắc vì có 60 bản ghi chung.

Nếu số bản ghi chung là \(0\), chúng xung khắc nhưng phụ thuộc. Nếu số chung là \(100\), chúng chồng lấn và cũng phụ thuộc.

Việc độc lập trong một tập dữ liệu hữu hạn không tự động chứng minh độc lập của quá trình sinh dữ liệu hoặc lưu lượng trong tương lai. Đó là hai phạm vi kết luận khác nhau.

## 9. Độc lập được giữ khi lấy biến cố đối

Nếu \(A,B\) độc lập, thì \(A,B^c\) cũng độc lập. Thật vậy:

\[
\begin{aligned}
P(A\cap B^c)
&=P(A)-P(A\cap B)\\
&=P(A)-P(A)P(B)\\
&=P(A)(1-P(B))\\
&=P(A)P(B^c).
\end{aligned}
\]

Tương tự, các cặp sau đều độc lập:

\[
(A^c,B),\qquad(A,B^c),\qquad(A^c,B^c).
\]

Kết quả này giải thích vì sao nếu hai phép thử độc lập thì có thể nhân xác suất “không xảy ra” của chúng.

Ví dụ, nếu hai thành phần hỏng độc lập với xác suất \(0{,}1\) và \(0{,}2\), xác suất cả hai không hỏng là

\[
(1-0{,}1)(1-0{,}2)=0{,}72.
\]

Xác suất ít nhất một thành phần hỏng là \(1-0{,}72=0{,}28\).

### 9.1. Một biến cố và biến cố đối của chính nó

\(A\) và \(A^c\) luôn xung khắc. Chúng độc lập khi và chỉ khi

\[
0=P(A)P(A^c)=P(A)(1-P(A)),
\]

tức là

\[
P(A)=0\quad\text{hoặc}\quad P(A)=1.
\]

Nếu \(0<P(A)<1\), một biến cố không độc lập với biến cố đối của chính nó. Biết \(A\) xảy ra sẽ quyết định hoàn toàn rằng \(A^c\) không xảy ra.

## 10. Khi một biến cố nằm trong biến cố kia

Giả sử

\[
A\subseteq B.
\]

Khi đó \(A\cap B=A\), nên độc lập đòi hỏi

\[
P(A)=P(A)P(B).
\]

Tương đương:

\[
P(A)(1-P(B))=0.
\]

Vì vậy, hai biến cố có quan hệ bao hàm độc lập khi và chỉ khi

\[
P(A)=0\quad\text{hoặc}\quad P(B)=1.
\]

Ví dụ, “một số nguyên được chọn chia hết cho 4” kéo theo “số đó chẵn”. Nếu biến cố đầu có xác suất dương và biến cố chẵn không chắc chắn, hai biến cố không độc lập.

Đây là một cách phát hiện phụ thuộc mà không cần biết giá trị số chính xác: quan hệ kéo theo giữa các điều kiện có thể đã đủ để loại trừ độc lập, khi các xác suất không suy biến.

## 11. Nhiều biến cố: rời nhau từng đôi khác với giao chung rỗng

Các biến cố \(A_1,\ldots,A_n\) **xung khắc từng đôi** khi

\[
A_i\cap A_j=\varnothing
\qquad\forall i\ne j.
\]

Trong một lần thử, nhiều nhất một biến cố trong họ có thể xảy ra. Vì thế:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
=\sum_{i=1}^{n}P(A_i).
\]

Chỉ biết

\[
A_1\cap\cdots\cap A_n=\varnothing
\]

chưa đủ để cộng xác suất riêng. Giao chung rỗng chỉ nói không có kết quả làm tất cả cùng xảy ra; hai hoặc ba biến cố trong họ vẫn có thể đồng thời xảy ra.

Ví dụ, trong \(\Omega=\{1,2,3\}\), các tập

\[
A=\{1,2\},\quad B=\{2,3\},\quad C=\{1,3\}
\]

có giao ba rỗng, nhưng từng giao đôi đều không rỗng.

## 12. Nhiều biến cố: độc lập từng đôi khác với độc lập đồng thời

Các biến cố \(A_1,\ldots,A_n\) **độc lập từng đôi** nếu mọi cặp đều độc lập:

\[
P(A_i\cap A_j)=P(A_i)P(A_j)
\qquad\forall i\ne j.
\]

Chúng **độc lập đồng thời** nếu với mọi tập chỉ số không rỗng \(I\subseteq\{1,\ldots,n\}\):

\[
P\left(\bigcap_{i\in I}A_i\right)
=\prod_{i\in I}P(A_i).
\]

Với ba biến cố, phải kiểm tra ba cặp và cả giao ba. Độc lập từng đôi không tự bảo đảm điều kiện giao ba.

### Ví dụ hai bit và tính chẵn lẻ

Chọn đều một chuỗi hai bit:

\[
\Omega=\{00,01,10,11\}.
\]

Đặt:

- \(A\): bit thứ nhất bằng 1.
- \(B\): bit thứ hai bằng 1.
- \(C\): hai bit khác nhau.

Các tập tương ứng:

\[
A=\{10,11\},\quad
B=\{01,11\},\quad
C=\{01,10\}.
\]

Mỗi biến cố có xác suất \(1/2\). Các giao đôi là:

\[
A\cap B=\{11\},\quad
A\cap C=\{10\},\quad
B\cap C=\{01\}.
\]

Mỗi giao đôi có xác suất \(1/4=(1/2)(1/2)\), nên các biến cố độc lập từng đôi.

Nhưng:

\[
A\cap B\cap C=\varnothing,
\]

vì nếu cả hai bit đều bằng 1 thì chúng không khác nhau. Do đó:

\[
P(A\cap B\cap C)=0
\ne\frac18=P(A)P(B)P(C).
\]

Ba biến cố không độc lập đồng thời.

Ví dụ này cũng cho thấy một điều kiện được xác định hoàn toàn từ hai điều kiện khác vẫn có thể độc lập riêng với từng điều kiện đó. Kiểm tra từng cặp chưa nhìn thấy toàn bộ cấu trúc phụ thuộc.

## 13. Nhận diện trong mô hình phần mềm

### 13.1. Trạng thái cuối cùng của một yêu cầu

Nếu một yêu cầu nhận đúng một mã trạng thái cuối cùng, biến cố “mã 200” và “mã 500” xung khắc. Khi cả hai xác suất dương, chúng phụ thuộc.

Nhưng “trong quá trình có một lần lỗi 500” và “cuối cùng thành công sau thử lại” có thể cùng xảy ra. Hai câu dùng phạm vi thời gian khác nhau, nên không thể suy ra xung khắc chỉ từ tên mã trạng thái.

### 13.2. Hai lần thử lại

Biến cố “lần thử thứ nhất thất bại” và “lần thử thứ hai thất bại” không tự động độc lập. Chúng có thể cùng bị ảnh hưởng bởi một dịch vụ đang ngừng hoạt động, cùng một đầu vào lỗi hoặc một giới hạn tài nguyên chung.

Nếu mô hình thật sự bảo đảm mỗi lần thất bại độc lập với xác suất \(p\), xác suất cả \(k\) lần thất bại là \(p^k\). Nếu chỉ biết xác suất thất bại từng lần, chưa đủ để nhân như vậy.

### 13.3. Hai loại cảnh báo

“Có lỗi mạng” và “thời gian phản hồi vượt ngưỡng” thường có thể cùng xuất hiện. Điều đó loại trừ xung khắc nếu có kết quả chung, nhưng không chứng minh độc lập. Một cảnh báo có thể làm cảnh báo kia dễ xảy ra hơn trong phân phối đang xét.

### 13.4. Hai nguồn ngẫu nhiên trong thuật toán

Một thuật toán sử dụng hai lựa chọn ngẫu nhiên không có nghĩa hai lựa chọn độc lập chỉ vì code gọi hàm sinh số hai lần. Phân tích toán học cần mô tả phân phối chung hoặc giả thiết nguồn ngẫu nhiên đủ rõ.

Ở mức mô hình cơ sở, nếu đề bài nói hai lựa chọn độc lập thì có thể dùng giả thiết đó. Nếu không, phải kiểm tra cấu trúc chọn mẫu thay vì suy ra từ cách viết chương trình.

## 14. Quy trình phân loại một cặp biến cố

### Bước 1: cố định phép thử

Hai biến cố phải được xét trên cùng một kết quả của mô hình. “Yêu cầu này thành công” và “yêu cầu khác thành công” khác với hai trạng thái của cùng một yêu cầu.

### Bước 2: viết giao của hai biến cố

Nếu \(A\cap B=\varnothing\), chúng xung khắc. Nếu tìm được một kết quả chung hợp lệ, chúng không xung khắc theo định nghĩa tập hợp.

### Bước 3: xác định ba xác suất

Cần \(P(A)\), \(P(B)\), \(P(A\cap B)\), hoặc dữ kiện tương đương như xác suất có điều kiện. Chỉ có hai xác suất riêng thường chưa đủ để kiểm tra độc lập.

### Bước 4: so sánh giao với tích

\[
P(A\cap B)\stackrel{?}{=}P(A)P(B).
\]

Bằng nhau thì độc lập; khác nhau thì phụ thuộc. Khi một xác suất bằng không, dùng trực tiếp phép so sánh này thay vì chia để tính xác suất có điều kiện.

### Bước 5: chọn phép tính phù hợp

- Xung khắc: cộng xác suất khi lấy hợp.
- Độc lập: nhân xác suất khi lấy giao.
- Chưa biết quan hệ: giữ công thức tổng quát, chẳng hạn \(P(A\cup B)=P(A)+P(B)-P(A\cap B)\).

Một phát biểu như “hai biến cố khác nhau” hoặc “đến từ hai bộ phận khác nhau” chưa đủ để chọn một trong hai quy tắc rút gọn.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Không cùng xảy ra nghĩa là độc lập | Nếu hai xác suất dương, không cùng xảy ra chính là một quan hệ loại trừ và gây phụ thuộc |
| Có thể cùng xảy ra nghĩa là độc lập | Phải kiểm tra xác suất giao bằng tích |
| Độc lập chỉ xảy ra giữa hai phép thử khác nhau | Hai biến cố trên cùng một lần thử vẫn có thể độc lập |
| Hai thiết bị khác nhau luôn độc lập | Cần xem nguồn ảnh hưởng chung trong mô hình |
| Hai biến cố đối nhau độc lập | Chỉ đúng khi xác suất một biến cố bằng 0 hoặc 1 |
| Kiểm tra mọi cặp là đủ cho cả họ độc lập | Với từ ba biến cố, còn phải kiểm tra các giao nhiều biến cố |
| Giao chung của cả họ rỗng nghĩa là xung khắc từng đôi | Phải kiểm tra từng cặp rời nhau |
| Thấy tần số gần bằng tích là đã chứng minh độc lập lý thuyết | Phân biệt quan sát hữu hạn với khẳng định về phân phối sinh dữ liệu |

## 16. Bài tập tự kiểm tra

### Bài 1: hai kết quả của một xúc xắc

Gieo xúc xắc công bằng. Cho \(A\) là “ra số lẻ”, \(B\) là “ra số chẵn”. Chúng xung khắc hay độc lập?

**Gợi ý lời giải:** Chúng đối nhau và xung khắc. Hai xác suất đều bằng \(1/2\), giao có xác suất \(0\), khác tích \(1/4\), nên không độc lập.

### Bài 2: cùng một phép thử nhưng độc lập

Chọn đều một số trong \(\{1,2,3,4\}\). Cho \(A=\{1,2\}\), \(B=\{1,3\}\). Kiểm tra hai quan hệ.

**Gợi ý lời giải:** Giao là \(\{1\}\), nên không xung khắc. Xác suất giao bằng \(1/4=(1/2)(1/2)\), nên độc lập.

### Bài 3: chồng lấn và phụ thuộc

Chọn đều một số trong \(\{1,2,3,4\}\). Cho \(A=\{1,2\}\), \(B=\{1,2,3\}\). Hai biến cố có độc lập không?

**Gợi ý lời giải:** \(A\subseteq B\), xác suất giao bằng \(1/2\), còn tích bằng \((1/2)(3/4)=3/8\). Chúng phụ thuộc và không xung khắc.

### Bài 4: điều kiện biên

Cho \(A=\varnothing\), còn \(P(B)=0{,}4\). Chúng có thể vừa xung khắc vừa độc lập không?

**Gợi ý lời giải:** Có. Giao rỗng và \(P(A\cap B)=0=P(A)P(B)\).

### Bài 5: kiểm tra bằng số

Cho \(P(A)=0{,}3\), \(P(B)=0{,}4\), \(P(A\cap B)=0{,}12\). Tính xác suất hợp và xác định có độc lập không.

**Gợi ý lời giải:** Hai biến cố độc lập vì \(0{,}12=0{,}3\times0{,}4\). Hợp có xác suất \(0{,}3+0{,}4-0{,}12=0{,}58\). Chúng không xung khắc vì giao có xác suất dương.

### Bài 6: phân biệt từng đôi và toàn bộ

Trong ví dụ hai bit, \(A\), \(B\), \(C\) độc lập từng đôi. Có thể tính xác suất cả ba không xảy ra bằng \((1/2)^3\) không?

**Gợi ý lời giải:** Không. Cả ba không xảy ra chỉ tại kết quả \(00\), có xác suất \(1/4\), không phải \(1/8\). Cần độc lập đồng thời để dùng tích cho cả ba.

## 17. Những điều cần nắm vững

Xung khắc là không có kết quả chung. Độc lập là xác suất giao bằng tích xác suất riêng. Khi hai biến cố đều có xác suất dương, xung khắc loại trừ độc lập; còn có phần giao thì vẫn phải tính mới biết độc lập hay phụ thuộc.

Cách phân biệt đáng tin cậy là viết giao, xác định mô hình xác suất và kiểm tra đúng đẳng thức. Với nhiều biến cố, cần nói rõ đang xét từng cặp hay toàn bộ họ. Những điều kiện này quyết định khi nào được cộng xác suất cho hợp, khi nào được nhân xác suất cho giao và khi nào phải giữ công thức tổng quát.
