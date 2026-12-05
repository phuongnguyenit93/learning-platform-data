# Lực lượng của tập lũy thừa và định lý Cantor

Khi đếm một tập hữu hạn, ta thường chỉ cần xác định tập có bao nhiêu phần tử. Nhưng với tập vô hạn, câu hỏi “hai tập có cùng số phần tử hay không?” cần một cách hiểu khác: ta so sánh chúng bằng cách ghép từng phần tử của tập này với đúng một phần tử của tập kia. Nếu có một phép ghép một-một và phủ hết cả hai tập, hai tập có cùng **lực lượng** (cardinality).

Một cấu trúc quan trọng khi nghiên cứu lực lượng là **tập lũy thừa**. Với tập A, tập lũy thừa \(\mathcal P(A)\) gồm tất cả tập con của A. Nếu A có n phần tử thì \(\mathcal P(A)\) có \(2^n\) phần tử. Điều đáng chú ý hơn là kết quả của Cantor: với mọi tập A, kể cả tập vô hạn, tập lũy thừa của A luôn có lực lượng lớn hơn A.

Định lý Cantor cho thấy không tồn tại một cách liệt kê toàn bộ các tập con của A bằng chính các phần tử của A. Nó là một kết quả nền tảng của lý thuyết tập hợp, đồng thời giải thích vì sao các cấu trúc tổ hợp và không gian trạng thái có thể lớn hơn rất nhiều so với tập phần tử ban đầu.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, giúp người học dùng lực lượng tập hợp để phân tích số cấu hình, không gian tìm kiếm và tăng trưởng của các bài toán trong khoa học máy tính.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa tập lũy thừa \(\mathcal P(A)\) và phân biệt phần tử của A với phần tử của \(\mathcal P(A)\).
- Tính tập lũy thừa và lực lượng của nó với một tập hữu hạn.
- Giải thích vì sao tập có n phần tử có đúng \(2^n\) tập con.
- Dùng song ánh để so sánh lực lượng của hai tập.
- Diễn giải tập con bằng hàm đặc trưng hoặc chuỗi bit.
- Trình bày và chứng minh định lý Cantor bằng lập luận đường chéo.
- Giải thích vì sao tập lũy thừa của một tập vô hạn vẫn có lực lượng lớn hơn tập ban đầu.
- Liên hệ số lượng tập con với không gian trạng thái, bitmask và độ phức tạp thuật toán.

## 1. Lực lượng của tập hợp

**Lực lượng** của một tập A, ký hiệu \(|A|\), là số phần tử của A nếu A hữu hạn. Ví dụ:

\[
A=\{red,green,blue\}\quad\Longrightarrow\quad |A|=3
\]

Với tập vô hạn, không thể xác định lực lượng bằng cách đếm đến phần tử cuối cùng. Thay vào đó, ta dùng khái niệm song ánh.

### 1.1. Hai tập có cùng lực lượng

Một hàm \(f:A\rightarrow B\) là **song ánh** (bijection) nếu đồng thời:

- Đơn ánh: hai phần tử khác nhau của A không bị ánh xạ đến cùng một phần tử của B.
- Toàn ánh: mọi phần tử của B đều là ảnh của ít nhất một phần tử trong A.

Nếu tồn tại song ánh từ A đến B, ta nói A và B có cùng lực lượng, ký hiệu:

\[
|A|=|B|
\]

Ví dụ, tập các số tự nhiên dương \(\mathbb N^+=\{1,2,3,\ldots\}\) và tập các số chẵn dương \(E=\{2,4,6,\ldots\}\) có cùng lực lượng. Hàm:

\[
f(n)=2n
\]

là song ánh từ \(\mathbb N^+\) đến E. Mỗi số tự nhiên dương được ghép với đúng một số chẵn dương và mọi số chẵn dương đều xuất hiện.

Kết quả này có thể gây bất ngờ: tập E là tập con thực sự của \(\mathbb N^+\), nhưng hai tập vẫn có cùng lực lượng. Đây là một đặc điểm của tập vô hạn; với tập hữu hạn, một tập con thực sự luôn có ít phần tử hơn tập ban đầu.

### 1.2. Đơn ánh và so sánh lực lượng

Nếu có một hàm đơn ánh từ A vào B, ta có thể xem A được nhúng vào B mà không làm hai phần tử khác nhau nhập làm một. Ký hiệu:

\[
|A|\leq|B|
\]

Trong lý thuyết lực lượng quen thuộc, nếu có đơn ánh A vào B nhưng không có song ánh giữa hai tập thì B có lực lượng lớn hơn A:

\[
|A|<|B|
\]

Định lý Cantor sẽ cho ta một trường hợp đặc biệt: luôn có đơn ánh từ A vào \(\mathcal P(A)\), nhưng không thể có song ánh từ A đến \(\mathcal P(A)\).

## 2. Tập lũy thừa

Với một tập A, **tập lũy thừa** của A là tập gồm tất cả các tập con của A:

\[
\mathcal P(A)=\{S\mid S\subseteq A\}
\]

Mỗi phần tử của \(\mathcal P(A)\) là một tập con của A. Vì vậy, cần phân biệt:

- \(a\in A\): a là một phần tử của tập A.
- \(S\subseteq A\): S là một tập con của A.
- \(S\in\mathcal P(A)\): S là một phần tử của tập lũy thừa, tức S là một tập con của A.

### 2.1. Ví dụ với tập rỗng

Tập rỗng không có phần tử nào:

\[
A=\varnothing
\]

Tập con duy nhất của tập rỗng là chính tập rỗng. Do đó:

\[
\mathcal P(\varnothing)=\{\varnothing\}
\]

Suy ra:

\[
|\mathcal P(\varnothing)|=1=2^0
\]

Lưu ý \(\varnothing\) là một phần tử của \(\mathcal P(\varnothing)\), dù bản thân nó không chứa phần tử nào.

### 2.2. Ví dụ với một tập có hai phần tử

Cho:

\[
A=\{a,b\}
\]

Các tập con của A là:

\[
\mathcal P(A)=
\{\varnothing,\{a\},\{b\},\{a,b\}\}
\]

Có bốn tập con, nên:

\[
|\mathcal P(A)|=4=2^2
\]

### 2.3. Ví dụ với ba phần tử

Cho:

\[
A=\{a,b,c\}
\]

Tập lũy thừa gồm:

\[
\begin{aligned}
\mathcal P(A)=\{&
\varnothing,\\
&\{a\},\{b\},\{c\},\\
&\{a,b\},\{a,c\},\{b,c\},\\
&\{a,b,c\}\}
\end{aligned}
\]

Có 8 tập con, đúng bằng:

\[
|\mathcal P(A)|=2^3=8
\]

Các tập con được chia theo số phần tử: có một tập rỗng, ba tập có một phần tử, ba tập có hai phần tử và một tập có ba phần tử. Tổng số là \(1+3+3+1=8\).

## 3. Vì sao tập có n phần tử có \(2^n\) tập con?

Giả sử A có n phần tử phân biệt:

\[
A=\{a_1,a_2,\ldots,a_n\}
\]

Để tạo một tập con S của A, với mỗi phần tử \(a_i\), ta có đúng hai lựa chọn:

1. Chọn \(a_i\) để đưa vào S.
2. Không chọn \(a_i\), tức \(a_i\) không thuộc S.

Các quyết định này độc lập với nhau. Theo quy tắc nhân, số cách chọn là:

\[
\underbrace{2\times2\times\cdots\times2}_{n\text{ lần}}=2^n
\]

Vì mỗi cách chọn xác định duy nhất một tập con và mỗi tập con tương ứng với đúng một cách chọn, suy ra:

\[
\boxed{|\mathcal P(A)|=2^n\quad\text{khi }|A|=n}
\]

### 3.1. Chứng minh bằng quy nạp

Ta cũng có thể chứng minh công thức bằng quy nạp theo n.

**Cơ sở.** Khi n = 0, A là tập rỗng. Ta đã biết:

\[
|\mathcal P(A)|=1=2^0
\]

**Bước quy nạp.** Giả sử mọi tập có n phần tử có \(2^n\) tập con. Thêm vào A một phần tử mới x chưa thuộc A, ta được:

\[
A'=A\cup\{x\}
\]

Các tập con của A' được chia thành hai nhóm:

- Nhóm không chứa x: chính là các tập con của A, có \(2^n\) phần tử.
- Nhóm có chứa x: mỗi tập có dạng \(S\cup\{x\}\), với S là một tập con của A; nhóm này cũng có \(2^n\) phần tử.

Hai nhóm rời nhau và bao phủ toàn bộ \(\mathcal P(A')\). Vì vậy:

\[
|\mathcal P(A')|=2^n+2^n=2^{n+1}
\]

Theo nguyên lý quy nạp, công thức đúng với mọi số nguyên n không âm.

### 3.2. Biểu diễn bằng chuỗi bit

Nếu cố định thứ tự các phần tử của A, mỗi tập con có thể được mã hóa bằng một chuỗi n bit:

- Bit thứ i bằng 1 nếu \(a_i\) thuộc tập con.
- Bit thứ i bằng 0 nếu \(a_i\) không thuộc tập con.

Ví dụ, với \(A=\{a,b,c\}\), chọn thứ tự a, b, c:

| Chuỗi bit | Tập con |
|---|---|
| 000 | \(\varnothing\) |
| 001 | \(\{c\}\) |
| 010 | \(\{b\}\) |
| 011 | \(\{b,c\}\) |
| 100 | \(\{a\}\) |
| 101 | \(\{a,c\}\) |
| 110 | \(\{a,b\}\) |
| 111 | \(\{a,b,c\}\) |

Mỗi chuỗi bit xác định đúng một tập con và ngược lại. Vì có n vị trí, mỗi vị trí có hai giá trị, số chuỗi bit là \(2^n\).

### 3.3. Biểu diễn bằng hàm đặc trưng

Một tập con S của A cũng có thể được biểu diễn bằng **hàm đặc trưng**:

\[
\chi_S:A\rightarrow\{0,1\}
\]

được định nghĩa:

\[
\chi_S(x)=
\begin{cases}
1 & \text{nếu }x\in S,\\
0 & \text{nếu }x\notin S.
\end{cases}
\]

Mỗi tập con S tạo ra một hàm đặc trưng duy nhất. Ngược lại, mỗi hàm từ A đến \(\{0,1\}\) xác định một tập con gồm những phần tử được gán giá trị 1. Do đó có một song ánh:

\[
\mathcal P(A)\longleftrightarrow\{0,1\}^{A}
\]

Ký hiệu \(\{0,1\}^{A}\) là tập tất cả các hàm từ A đến \(\{0,1\}\). Với A hữu hạn có n phần tử, có \(2^n\) hàm như vậy.

## 4. Từ tập hữu hạn đến tập vô hạn

Với tập hữu hạn, công thức \(2^n\) cho số tập con. Với tập vô hạn, không thể thay n bằng một số nguyên hữu hạn. Ta cần ký hiệu lực lượng và dùng lập luận về hàm.

Nếu \(|A|=\kappa\), lực lượng của tập lũy thừa được ký hiệu:

\[
|\mathcal P(A)|=2^\kappa
\]

Ở đây \(2^\kappa\) là lũy thừa lực lượng, có thể hiểu là lực lượng của tập tất cả hàm từ A đến \(\{0,1\}\). Khi \(\kappa\) hữu hạn, ký hiệu này trùng với số mũ thông thường.

Ví dụ, tập số tự nhiên \(\mathbb N\) là vô hạn đếm được. Tập \(\mathcal P(\mathbb N)\) gồm mọi tập con của số tự nhiên: các tập hữu hạn, tập vô hạn và cả những tập như tập số chẵn hoặc tập số nguyên tố (nếu xét miền tương ứng).

Định lý Cantor khẳng định \(\mathcal P(\mathbb N)\) không thể có cùng lực lượng với \(\mathbb N\). Vì vậy, không thể liệt kê tất cả tập con của số tự nhiên thành một danh sách \(S_0,S_1,S_2,\ldots\) sao cho mọi tập con đều xuất hiện.

## 5. Định lý Cantor

**Định lý Cantor.** Với mọi tập A, tập lũy thừa của A có lực lượng lớn hơn A:

\[
\boxed{|A|<|\mathcal P(A)|}
\]

Định lý đúng cho cả tập hữu hạn lẫn tập vô hạn. Phần hữu hạn phù hợp với công thức \(2^n>n\) khi n là số nguyên không âm. Phần quan trọng của định lý là chứng minh tổng quát không dựa vào việc A hữu hạn.

Ta sẽ chứng minh hai điều:

1. Có một đơn ánh từ A vào \(\mathcal P(A)\).
2. Không có hàm toàn ánh từ A đến \(\mathcal P(A)\).

### 5.1. Có đơn ánh từ A vào \(\mathcal P(A)\)

Xét hàm:

\[
g:A\rightarrow\mathcal P(A),\qquad g(a)=\{a\}
\]

Hàm g ánh xạ mỗi phần tử a vào tập đơn \(\{a\}\).

Nếu \(g(a)=g(b)\), thì:

\[
\{a\}=\{b\}
\]

Suy ra a = b. Vì vậy, g là đơn ánh.

Do đó:

\[
|A|\leq|\mathcal P(A)|
\]

Điều này cho thấy A có thể được nhúng vào tập lũy thừa. Để chứng minh bất đẳng thức là nghiêm ngặt, ta cần chứng minh không có song ánh.

### 5.2. Không có hàm toàn ánh từ A đến \(\mathcal P(A)\)

Giả sử ngược lại tồn tại một hàm toàn ánh:

\[
f:A\rightarrow\mathcal P(A)
\]

Vì giá trị f(a) luôn là một tập con của A, ta có thể hỏi một câu cho mỗi a:

“a có thuộc tập f(a) hay không?”

Dựa trên câu hỏi này, xây dựng tập:

\[
D=\{a\in A\mid a\notin f(a)\}
\]

Vì D là tập con của A, theo định nghĩa:

\[
D\in\mathcal P(A)
\]

Do f được giả sử là toàn ánh, phải tồn tại một phần tử \(d\in A\) sao cho:

\[
f(d)=D
\]

Xét xem d có thuộc D hay không. Theo định nghĩa của D:

\[
d\in D\quad\Longleftrightarrow\quad d\notin f(d)
\]

Nhưng \(f(d)=D\), nên:

\[
d\in D\quad\Longleftrightarrow\quad d\notin D
\]

Ta nhận được mâu thuẫn: d vừa thuộc D khi và chỉ khi d không thuộc D. Vì vậy, giả sử f toàn ánh là sai.

Suy ra không tồn tại hàm toàn ánh từ A đến \(\mathcal P(A)\).

### 5.3. Kết luận định lý

Ta đã chứng minh:

- Có đơn ánh \(g:A\rightarrow\mathcal P(A)\).
- Không có toàn ánh \(f:A\rightarrow\mathcal P(A)\), nên không thể có song ánh từ A đến \(\mathcal P(A)\).

Vì vậy, \(\mathcal P(A)\) có lực lượng lớn hơn A:

\[
|A|<|\mathcal P(A)|
\]

Đây là định lý Cantor. \(\square\)

## 6. Trực giác về lập luận đường chéo

Chứng minh Cantor còn được gọi là **lập luận đường chéo** (diagonal argument). Ý tưởng là giả sử đã liệt kê được mọi tập con, rồi tạo ra một tập mới khác từng tập trong danh sách ít nhất tại một phần tử.

Trong ví dụ này, quy ước \(\mathbb N=\{0,1,2,\ldots\}\). Giả sử A là tập số tự nhiên và ta cố liệt kê mọi tập con:

\[
S_0,S_1,S_2,\ldots
\]

Ta tạo tập D bằng cách:

\[
n\in D\quad\Longleftrightarrow\quad n\notin S_n
\]

So sánh D với từng tập trong danh sách:

- D khác \(S_0\) ít nhất ở phần tử 0.
- D khác \(S_1\) ít nhất ở phần tử 1.
- D khác \(S_2\) ít nhất ở phần tử 2.
- Tổng quát, D khác \(S_n\) ở phần tử n.

Vì vậy, D không thể trùng với bất kỳ tập nào trong danh sách. Mọi danh sách được đề xuất đều bỏ sót ít nhất một tập con.

| Chỉ số n | Tập được liệt kê | Quy tắc tạo D | D và \(S_n\) |
|---:|---|---|---|
| 0 | \(S_0\) | 0 thuộc D khi 0 không thuộc \(S_0\) | Khác nhau tại 0 |
| 1 | \(S_1\) | 1 thuộc D khi 1 không thuộc \(S_1\) | Khác nhau tại 1 |
| 2 | \(S_2\) | 2 thuộc D khi 2 không thuộc \(S_2\) | Khác nhau tại 2 |
| n | \(S_n\) | n thuộc D khi n không thuộc \(S_n\) | Khác nhau tại n |

Lập luận không cần biết danh sách cụ thể gồm những tập nào. Nó chỉ cần giả sử mỗi tập con được gán một vị trí và sau đó tạo D bằng cách đảo quyết định ở vị trí tương ứng.

## 7. Vì sao \(\mathcal P(\mathbb N)\) không đếm được?

Một tập được gọi là **đếm được** nếu nó hữu hạn hoặc có thể thiết lập song ánh với tập số tự nhiên \(\mathbb N\). Một tập vô hạn đếm được có thể được liệt kê thành dãy:

\[
x_0,x_1,x_2,\ldots
\]

Giả sử \(\mathcal P(\mathbb N)\) đếm được. Khi đó, có thể liệt kê mọi tập con của \(\mathbb N\):

\[
S_0,S_1,S_2,\ldots
\]

Áp dụng lập luận đường chéo, tạo:

\[
D=\{n\in\mathbb N\mid n\notin S_n\}
\]

D là một tập con của \(\mathbb N\), nhưng khác \(S_n\) tại phần tử n với mọi n. Do đó D không xuất hiện trong danh sách, mâu thuẫn với giả sử danh sách chứa mọi tập con.

Vậy:

\[
\mathcal P(\mathbb N)\text{ là tập không đếm được}
\]

Điều này cho thấy có nhiều tập con của số tự nhiên hơn số tự nhiên, dù bản thân \(\mathbb N\) đã là vô hạn.

### 7.1. Liên hệ với chuỗi nhị phân vô hạn

Mỗi tập con S của \(\mathbb N\) tương ứng với một chuỗi bit vô hạn:

\[
b_0b_1b_2\ldots
\]

trong đó \(b_n=1\) nếu n thuộc S và \(b_n=0\) nếu n không thuộc S.

Vì vậy, tập tất cả chuỗi bit vô hạn có cùng lực lượng với \(\mathcal P(\mathbb N)\). Định lý Cantor nói rằng không thể liệt kê tất cả chuỗi bit vô hạn thành một danh sách đếm được.

Đây là một kết quả có ý nghĩa trong tin học lý thuyết: các đối tượng được mô tả bằng vô hạn quyết định nhị phân có thể tạo thành một không gian lớn hơn tập các chỉ số hữu hạn dùng để liệt kê chúng.

## 8. Hệ quả và ý nghĩa của định lý Cantor

### 8.1. Không có tập vô hạn lớn nhất

Với bất kỳ tập A nào, ta có thể tạo tập lũy thừa \(\mathcal P(A)\) có lực lượng lớn hơn A. Sau đó lại có:

\[
|\mathcal P(\mathcal P(A))|>|\mathcal P(A)|
\]

Và quá trình này có thể tiếp tục. Vì thế, không có một lực lượng tập hợp lớn nhất trong hệ thống các tập hợp thông thường.

### 8.2. Dãy lực lượng tăng nghiêm ngặt

Bắt đầu từ một tập A, ta có chuỗi:

\[
A,\quad\mathcal P(A),\quad
\mathcal P(\mathcal P(A)),\quad\ldots
\]

Lực lượng tăng nghiêm ngặt sau mỗi lần lấy tập lũy thừa. Điều này đúng dù A ban đầu hữu hạn hay vô hạn.

Với A hữu hạn có n phần tử, bước đầu cho \(2^n\) tập con. Với A vô hạn, định lý Cantor vẫn bảo đảm tập lũy thừa lớn hơn, dù không thể mô tả kết quả chỉ bằng một số đếm hữu hạn.

### 8.3. Phân biệt vô hạn đếm được và không đếm được

Các ví dụ thường gặp:

- \(\mathbb N\): vô hạn đếm được.
- \(\mathbb Z\): vô hạn đếm được.
- \(\mathbb Q\): vô hạn đếm được.
- \(\mathcal P(\mathbb N)\): không đếm được theo định lý Cantor.

Các tập vô hạn không nhất thiết có cùng lực lượng. Việc một tập vô hạn là tập con của tập khác cũng không bảo đảm chúng có cùng lực lượng hoặc lực lượng khác nhau; cần dùng song ánh, đơn ánh và các định lý phù hợp để so sánh.

## 9. Ứng dụng trong khoa học máy tính

Lực lượng tập lũy thừa xuất hiện bất cứ khi nào một hệ thống cần biểu diễn mọi cách chọn, mọi cấu hình bật/tắt hoặc mọi tập con của một nhóm đối tượng.

### 9.1. Không gian trạng thái dạng bitmask

Giả sử một ứng dụng có n tính năng, mỗi tính năng có thể bật hoặc tắt. Một cấu hình được biểu diễn bằng tập các tính năng đang bật. Vì mỗi tính năng có hai lựa chọn độc lập, số cấu hình là:

\[
2^n
\]

Với 10 tính năng có \(2^{10}=1024\) cấu hình. Với 30 tính năng có hơn một tỷ cấu hình. Số cấu hình tăng theo hàm mũ, nên việc liệt kê toàn bộ có thể nhanh chóng trở nên tốn kém.

Một bitmask n bit biểu diễn một tập con bằng cách dùng bit 1 cho phần tử được chọn và bit 0 cho phần tử không được chọn. Các phép toán trên tập có thể được thực hiện bằng phép OR, AND, XOR và NOT trên bitmask, tùy theo miền bit được quy định.

### 9.2. Liệt kê mọi tập con

Một thuật toán liệt kê tất cả tập con của mảng n phần tử có thể dùng các mặt nạ từ 0 đến \(2^n-1\):

~~~text
for mask from 0 to (1 << n) - 1:
    subset = []
    for i from 0 to n - 1:
        if bit i of mask is 1:
            add A[i] to subset
    output subset
~~~

Có \(2^n\) mặt nạ. Nếu chỉ cần sinh biểu diễn bitmask, số trạng thái cần duyệt là \(2^n\). Nếu phải xuất toàn bộ phần tử của từng tập con, tổng thời gian còn phụ thuộc vào số phần tử được xuất; tổng số lần xuất phần tử qua mọi tập con là \(n2^{n-1}\) với n dương.

### 9.3. Bài toán chọn hoặc không chọn

Các bài toán như chọn dự án, chọn vật phẩm, chọn tính năng hoặc chọn tập đỉnh thường có một quyết định nhị phân cho mỗi phần tử. Nếu không có ràng buộc, n phần tử tạo ra \(2^n\) tập lựa chọn.

Một thuật toán vét cạn có thể thử tất cả tập con. Đây là cách đơn giản và hữu ích khi n nhỏ, nhưng không phù hợp khi n lớn. Nhiều thuật toán quy hoạch động, quay lui có cắt tỉa hoặc heuristic được phát triển để tránh duyệt toàn bộ không gian này trong các trường hợp có cấu trúc.

### 9.4. Không gian các hàm Boolean

Hàm Boolean trên n biến nhận đầu vào là một trong \(2^n\) bộ bit. Mỗi bộ có hai lựa chọn cho đầu ra, 0 hoặc 1. Vì vậy, số hàm Boolean khác nhau trên n biến là:

\[
2^{2^n}
\]

Có thể hiểu mỗi hàm Boolean là một bảng chân trị gồm \(2^n\) dòng; mỗi dòng có hai lựa chọn đầu ra. Do đó, số bảng chân trị có thể có là \(2^{2^n}\).

Kết quả này là một ví dụ khác về việc lấy tập lũy thừa: các hàm Boolean tương ứng với các tập con của tập tất cả bộ đầu vào.

### 9.5. Giới hạn của việc liệt kê

Định lý Cantor là một kết quả về lực lượng tập hợp, không trực tiếp khẳng định mọi bài toán trên tập vô hạn đều không thể tính được. Nó cho biết không thể liệt kê mọi tập con của A bằng một ánh xạ toàn ánh từ A đến \(\mathcal P(A)\). Các câu hỏi về khả năng tính toán, thuật toán và độ phức tạp cần thêm mô hình tính toán và định nghĩa về cách biểu diễn đầu vào.

Trong thực tế, một chương trình hữu hạn chỉ xử lý được dữ liệu và biểu diễn hữu hạn theo tài nguyên cho phép. Phân biệt lực lượng toán học với khả năng tính toán giúp tránh kết luận quá mức từ định lý Cantor.

## 10. Những lỗi thường gặp

**Nhầm phần tử của A với phần tử của tập lũy thừa.** Phần tử của \(\mathcal P(A)\) là một tập con của A. Ví dụ, nếu \(A=\{a,b\}\), thì \(\{a\}\in\mathcal P(A)\), còn a là phần tử của A.

**Quên tập rỗng.** Tập rỗng luôn là tập con của mọi tập A, kể cả chính tập rỗng.

**Đếm tập con có lặp.** Hai cách liệt kê khác nhau không tạo ra hai tập con nếu chúng có cùng các phần tử. Tập hợp không quan tâm thứ tự hoặc số lần lặp.

**Cho rằng tập con thực sự luôn có lực lượng nhỏ hơn.** Điều này đúng với tập hữu hạn nhưng không đúng với tập vô hạn. Tập số chẵn dương là tập con thực sự của số tự nhiên dương nhưng có cùng lực lượng.

**Cho rằng mọi tập vô hạn đều có cùng lực lượng.** Có tập vô hạn đếm được và tập vô hạn không đếm được. Định lý Cantor cung cấp một ví dụ không đếm được là \(\mathcal P(\mathbb N)\).

**Nhầm không có toàn ánh với không có đơn ánh.** Cantor chứng minh không có toàn ánh từ A đến \(\mathcal P(A)\), nhưng vẫn có đơn ánh \(a\mapsto\{a\}\). Chính sự kết hợp hai kết quả cho thấy lực lượng tập lũy thừa lớn hơn.

**Cho rằng lập luận đường chéo chỉ là một phép liệt kê.** Nó không cố liệt kê tất cả tập con; nó chứng minh rằng bất kỳ danh sách nào được giả sử là đầy đủ đều bỏ sót một tập được xây dựng từ chính danh sách đó.

**Dùng \(2^n\) cho tập vô hạn như số mũ thông thường.** Với tập vô hạn, \(2^{|A|}\) là ký hiệu lũy thừa lực lượng, không phải phép tính số nguyên hữu hạn.

**Suy luận khả năng tính toán chỉ từ lực lượng.** Không đếm được không đồng nghĩa với mọi phần tử đều không thể mô tả hoặc mọi bài toán liên quan đều không thể giải. Cần xác định mô hình tính toán và cách biểu diễn cụ thể.

## 11. Quy trình giải bài toán về tập lũy thừa và lực lượng

Khi gặp bài toán, hãy tiến hành:

1. **Xác định tập nền A.** Ghi rõ các phần tử hoặc miền đang xét.
2. **Viết đúng định nghĩa tập lũy thừa.** \(\mathcal P(A)\) gồm mọi tập con, kể cả tập rỗng và chính A.
3. **Nếu A hữu hạn, xác định n.** Dùng \(2^n\) để tính số tập con; nếu cần, liệt kê hoặc dùng bitmask để kiểm tra.
4. **Nếu A vô hạn, tránh đếm theo kiểu hữu hạn.** So sánh lực lượng bằng đơn ánh, toàn ánh và song ánh.
5. **Muốn chứng minh hai tập cùng lực lượng, xây dựng song ánh.** Kiểm tra cả đơn ánh lẫn toàn ánh.
6. **Muốn áp dụng Cantor, kiểm tra hai hướng.** Dùng \(a\mapsto\{a\}\) để có đơn ánh; dùng tập đường chéo để chứng minh không có toàn ánh.
7. **Diễn giải hệ quả đúng phạm vi.** Kết luận về lực lượng tập hợp không tự động là kết luận về khả năng tính toán của mọi phần tử.

## 12. Bài tập tự kiểm tra

### Bài 1: Liệt kê tập lũy thừa

Cho \(A=\{1,2\}\). Hãy viết \(\mathcal P(A)\) và xác định lực lượng.

**Đáp án:** \(\mathcal P(A)=\{\varnothing,\{1\},\{2\},\{1,2\}\}\), nên có 4 phần tử.

### Bài 2: Đếm cấu hình

Một hệ thống có 8 cờ Boolean độc lập. Có bao nhiêu cấu hình bật/tắt?

**Đáp án:** Mỗi cờ có 2 trạng thái, nên số cấu hình là \(2^8=256\).

### Bài 3: Hàm đặc trưng

Với \(A=\{a,b,c\}\), tập con \(S=\{a,c\}\) tương ứng với chuỗi bit nào nếu thứ tự phần tử là a, b, c?

**Đáp án:** Chuỗi 101, vì a và c thuộc S còn b không thuộc S.

### Bài 4: So sánh hai tập vô hạn

Giải thích vì sao tập số tự nhiên dương và tập số chẵn dương có cùng lực lượng.

**Đáp án:** Hàm \(f(n)=2n\) là song ánh từ \(\mathbb N^+\) đến tập số chẵn dương.

### Bài 5: Ý tưởng đường chéo

Giả sử đã liệt kê các tập con của \(\mathbb N\) thành \(S_0,S_1,\ldots\). Định nghĩa tập D nào để chứng minh danh sách bỏ sót một tập con?

**Đáp án:** Đặt \(D=\{n\in\mathbb N\mid n\notin S_n\}\). Với mỗi n, D khác \(S_n\) tại phần tử n, nên D không trùng bất kỳ tập nào trong danh sách.

### Bài 6: Phân biệt đơn ánh và toàn ánh

Trong chứng minh Cantor, hàm \(g(a)=\{a\}\) có vai trò gì? Nó có mâu thuẫn với định lý không?

**Đáp án:** g là đơn ánh từ A vào \(\mathcal P(A)\), chứng minh \(|A|\leq|\mathcal P(A)|\). Nó không phải toàn ánh vì định lý Cantor chứng minh không có hàm toàn ánh từ A đến \(\mathcal P(A)\). Hai kết quả bổ sung nhau.

### Bài 7: Số hàm Boolean

Có bao nhiêu hàm Boolean khác nhau trên 3 biến?

**Đáp án:** Có \(2^3=8\) bộ đầu vào. Mỗi bộ có hai lựa chọn đầu ra, nên có \(2^8=256\) hàm Boolean.

## Kết luận

Tập lũy thừa \(\mathcal P(A)\) gồm tất cả tập con của A. Nếu A có n phần tử thì mỗi phần tử có hai lựa chọn độc lập là được chọn hoặc không được chọn, nên \(|\mathcal P(A)|=2^n\). Với tập vô hạn, định lý Cantor cho kết quả mạnh hơn: luôn có đơn ánh từ A vào \(\mathcal P(A)\), nhưng không có toàn ánh từ A đến tập lũy thừa. Lập luận đường chéo xây dựng một tập con khác mọi tập trong bất kỳ danh sách được đề xuất nào. Kết quả này giải thích sự tồn tại của nhiều mức vô hạn và giúp nhận diện sự tăng trưởng theo hàm mũ trong không gian cấu hình, tập con và các bài toán tổ hợp của khoa học máy tính.
