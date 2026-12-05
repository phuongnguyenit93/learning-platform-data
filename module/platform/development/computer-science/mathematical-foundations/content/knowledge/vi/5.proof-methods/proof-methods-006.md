# Chứng minh bằng chia trường hợp

Nhiều mệnh đề toán học đúng vì mọi đối tượng trong miền xét đều rơi vào một trong vài tình huống có thể phân tích riêng. Một số nguyên là chẵn hoặc lẻ; một số thực không âm hoặc âm; hai giá trị có quan hệ lớn hơn, nhỏ hơn hoặc bằng nhau. Khi mỗi tình huống đủ đơn giản để lập luận, ta có thể chứng minh kết luận trong từng tình huống rồi kết hợp các kết quả.

Phương pháp đó được gọi là **chứng minh bằng chia trường hợp** (proof by cases). Ta bắt đầu bằng cách xác định các trường hợp có thể xảy ra, chứng minh kết luận trong từng trường hợp và chỉ ra rằng các trường hợp đã bao phủ toàn bộ miền cần xét. Phương pháp này đặc biệt hữu ích khi một bài toán có cấu trúc rẽ nhánh tự nhiên, chẳng hạn tính chẵn lẻ, dấu của số, số dư khi chia hoặc các nhánh điều kiện trong chương trình.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, phương pháp chia trường hợp giúp rèn khả năng lập luận về tính đúng đắn. Nó cung cấp cách chứng minh một thuật toán hoặc biểu thức xử lý đúng mọi nhóm đầu vào, kể cả các giá trị biên.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích nguyên lý logic đứng sau chứng minh bằng chia trường hợp.
- Chọn các trường hợp phù hợp với miền và giả thiết của một mệnh đề.
- Kiểm tra tính đầy đủ của các trường hợp và phân biệt tính đầy đủ với tính rời nhau.
- Viết một chứng minh có cấu trúc: nêu trường hợp, chứng minh từng trường hợp và kết hợp kết quả.
- Áp dụng chia trường hợp cho tính chẵn lẻ, dấu của số, số dư và quan hệ thứ tự.
- Dùng chia trường hợp để chứng minh tính đúng đắn của chương trình có nhánh điều kiện.
- Nhận diện những lỗi thường gặp như bỏ sót trường hợp, dùng giả thiết chưa được chứng minh hoặc kết luận vượt quá phạm vi đã xét.

## 1. Nguyên lý của phương pháp chia trường hợp

Giả sử cần chứng minh mệnh đề Q. Ta biết rằng ít nhất một trong các mệnh đề \(C_1,C_2,\ldots,C_k\) phải đúng. Nếu chứng minh được Q đúng trong từng trường hợp, tức là:

\[
C_1\rightarrow Q,\quad
C_2\rightarrow Q,\quad\ldots,\quad
C_k\rightarrow Q
\]

thì Q đúng. Lý do là mọi khả năng đều dẫn đến cùng một kết luận.

Có thể biểu diễn lập luận bằng công thức:

\[
(C_1\lor C_2\lor\cdots\lor C_k)
\land
\bigwedge_{i=1}^{k}(C_i\rightarrow Q)
\;\rightarrow\; Q
\]

Điều kiện quan trọng là \(C_1\lor C_2\lor\cdots\lor C_k\) phải bao phủ mọi tình huống mà bài toán cho phép. Nếu có một trường hợp không thuộc bất kỳ \(C_i\) nào, lập luận chưa chứng minh được Q cho trường hợp đó.

### 1.1. Chia miền thành các trường hợp

Với mệnh đề có dạng \(\forall x\in D,\;P(x)\), ta có thể chia miền D thành các nhóm \(D_1,D_2,\ldots,D_k\). Nếu:

\[
D=D_1\cup D_2\cup\cdots\cup D_k
\]

và chứng minh được P(x) đúng với mọi x trong từng nhóm \(D_i\), thì P(x) đúng trên toàn bộ D.

Ví dụ, tập số nguyên có thể được chia thành hai nhóm:

\[
D_{\text{chẵn}}=\{2k\mid k\in\mathbb Z\}
\]

\[
D_{\text{lẻ}}=\{2k+1\mid k\in\mathbb Z\}
\]

Mọi số nguyên đều thuộc một trong hai nhóm. Vì vậy, khi chứng minh một tính chất đúng với mọi số nguyên, ta có thể chứng minh riêng cho số chẵn và số lẻ.

### 1.2. Đầy đủ và rời nhau

Hai đặc tính thường được xem xét khi chia trường hợp:

- **Đầy đủ (exhaustive):** mọi đối tượng hoặc tình huống trong phạm vi cần chứng minh đều thuộc ít nhất một trường hợp.
- **Rời nhau (mutually exclusive):** không có đối tượng nào đồng thời thuộc hai trường hợp khác nhau.

Tập các trường hợp vừa đầy đủ vừa đôi một rời nhau tạo thành một **phân hoạch** của miền. Đây là cách chia dễ kiểm tra và thường được ưu tiên.

Tuy nhiên, tính rời nhau không phải lúc nào cũng bắt buộc. Nếu các trường hợp có giao nhau nhưng vẫn bao phủ toàn bộ miền, và ta chứng minh kết luận trong từng trường hợp, kết luận vẫn hợp lệ. Khi các trường hợp chồng lấn, cần tránh đếm trùng nếu đang tính số lượng, nhưng việc chồng lấn tự nó không làm sai một chứng minh logic.

Ví dụ, để chứng minh một số thực x thỏa \(x^2\geq 0\), ta có thể dùng hai trường hợp \(x\geq 0\) và \(x\leq 0\). Hai trường hợp cùng chứa x = 0, nên không rời nhau; chúng vẫn đầy đủ và kết luận được chứng minh trong cả hai trường hợp.

### 1.3. Cấu trúc chứng minh

Một chứng minh bằng chia trường hợp thường có cấu trúc:

1. Nêu miền và giả thiết của mệnh đề.
2. Chỉ ra các trường hợp có thể xảy ra và vì sao chúng bao phủ miền.
3. Ghi rõ giả thiết bổ sung của từng trường hợp.
4. Chứng minh kết luận trong từng trường hợp bằng định nghĩa hoặc kết quả đã biết.
5. Kết hợp các trường hợp để kết luận mệnh đề đúng trên toàn miền.

Sơ đồ lập luận:

~~~mermaid
flowchart TD
    A["Mệnh đề cần chứng minh"] --> B["Chọn các trường hợp"]
    B --> C{"Các trường hợp đã bao phủ miền?"}
    C -- "Chưa" --> D["Bổ sung hoặc điều chỉnh trường hợp"]
    D --> B
    C -- "Rồi" --> E["Chứng minh trường hợp 1"]
    C -- "Rồi" --> F["Chứng minh trường hợp 2"]
    C -- "Rồi" --> G["Chứng minh các trường hợp còn lại"]
    E --> H["Mỗi trường hợp đều dẫn đến kết luận"]
    F --> H
    G --> H
    H --> I["Kết luận mệnh đề đúng"]
~~~

Không nhất thiết phải có nhiều trang cho mỗi trường hợp. Với một bài toán đơn giản, mỗi trường hợp có thể chỉ cần một hoặc hai phép biến đổi. Điều quan trọng là người đọc nhận ra giả thiết của trường hợp đang xét và thấy được kết luận được suy ra như thế nào.

## 2. Chọn cách chia trường hợp

Không có một cách chia duy nhất cho mọi bài toán. Ta chọn tiêu chí chia sao cho:

- Các trường hợp bao phủ chính xác miền cần xét.
- Trong mỗi trường hợp, giả thiết bổ sung giúp đơn giản hóa biểu thức hoặc quan hệ.
- Số trường hợp đủ ít để lập luận rõ ràng.
- Mỗi trường hợp có thể được chứng minh bằng định nghĩa hoặc các kết quả đã biết.

Một số tiêu chí phổ biến:

| Tiêu chí | Các trường hợp thường dùng | Ví dụ ứng dụng |
|---|---|---|
| Tính chẵn lẻ | n chẵn, n lẻ | Chứng minh chia hết cho 2 |
| Dấu của số | x âm, x bằng 0, x dương | Giá trị tuyệt đối, bất đẳng thức |
| Quan hệ thứ tự | a lớn hơn b, bằng b, nhỏ hơn b | Hàm min/max, sắp xếp |
| Số dư modulo m | 0, 1, ..., m−1 | Chứng minh tính chia hết |
| Giá trị biên | rỗng, một phần tử, nhiều phần tử | Cấu trúc dữ liệu và thuật toán |
| Nhánh điều kiện | điều kiện đúng, điều kiện sai | Chứng minh chương trình có if/else |

### 2.1. Chia theo định nghĩa

Khi một khái niệm có định nghĩa gồm một số khả năng, hãy sử dụng chính định nghĩa đó để chia trường hợp.

Ví dụ, một số nguyên n được gọi là chẵn nếu tồn tại \(k\in\mathbb Z\) sao cho \(n=2k\); được gọi là lẻ nếu tồn tại \(k\in\mathbb Z\) sao cho \(n=2k+1\). Tính chất chẵn hoặc lẻ cho ta một cách chia tự nhiên của tập số nguyên.

Tương tự, với một số thực x, định nghĩa dấu cho ba trường hợp:

\[
x<0,\qquad x=0,\qquad x>0
\]

Ba trường hợp này đôi một rời nhau và bao phủ toàn bộ số thực.

### 2.2. Chia theo số dư

Với số nguyên n và số nguyên dương m, phép chia Euclid cho biết tồn tại duy nhất các số nguyên q và r sao cho:

\[
n=mq+r,\qquad 0\leq r<m
\]

Do đó, mọi số nguyên có đúng một số dư thuộc tập:

\[
\{0,1,2,\ldots,m-1\}
\]

Ta có thể chia chứng minh thành m trường hợp theo số dư. Chẳng hạn, khi m = 3, một số nguyên có dạng \(3k\), \(3k+1\) hoặc \(3k+2\). Cách chia này hữu ích khi mệnh đề liên quan đến tính chia hết cho 3 hoặc phần dư của biểu thức.

### 2.3. Chia theo điều kiện của chương trình

Một câu lệnh if/else tạo ra hai nhánh:

- Điều kiện kiểm tra đúng.
- Điều kiện kiểm tra sai.

Nếu điều kiện là A, hai trường hợp \(A\) và \(\neg A\) luôn đầy đủ và rời nhau theo logic cổ điển. Vì vậy, để chứng minh một chương trình có hai nhánh, ta thường chứng minh mỗi nhánh riêng dưới giả thiết tương ứng.

Nếu chương trình có nhiều nhánh else if, cần xem xét thứ tự kiểm tra. Các nhánh thực tế không chỉ là điều kiện được viết riêng lẻ; nhánh thứ hai còn ngầm giả định các điều kiện trước đó đều sai. Phần sau sẽ minh họa điều này trong chứng minh tính đúng đắn.

## 3. Ví dụ 1: Tích của hai số nguyên liên tiếp luôn chẵn

**Mệnh đề.** Với mọi số nguyên n, tích \(n(n+1)\) là số chẵn.

**Chứng minh.** Vì n là số nguyên, n chẵn hoặc n lẻ. Ta xét hai trường hợp.

**Trường hợp 1: n chẵn.**

Theo định nghĩa số chẵn, tồn tại \(k\in\mathbb Z\) sao cho \(n=2k\). Khi đó:

\[
n(n+1)=2k(2k+1)=2\bigl(k(2k+1)\bigr)
\]

Vì \(k(2k+1)\) là số nguyên, tích n(n+1) có dạng 2 lần một số nguyên, nên là số chẵn.

**Trường hợp 2: n lẻ.**

Theo định nghĩa số lẻ, tồn tại \(k\in\mathbb Z\) sao cho \(n=2k+1\). Khi đó:

\[
\begin{aligned}
n(n+1)
&=(2k+1)(2k+2)\\
&=2(2k+1)(k+1)
\end{aligned}
\]

Vì \((2k+1)(k+1)\) là số nguyên, tích n(n+1) là số chẵn.

Hai trường hợp chẵn và lẻ bao phủ toàn bộ số nguyên. Trong cả hai trường hợp, kết luận đều đúng. Do đó, với mọi số nguyên n, \(n(n+1)\) là số chẵn. \(\square\)

**Điểm cần chú ý:** ta không cần kiểm tra từng số nguyên. Việc chia theo tính chẵn lẻ gom vô hạn số nguyên thành hai nhóm, và một lập luận tổng quát xử lý được toàn bộ từng nhóm.

## 4. Ví dụ 2: Bình phương của số nguyên có số dư 0 hoặc 1 khi chia cho 4

**Mệnh đề.** Với mọi số nguyên n:

\[
n^2\equiv 0\pmod 4
\quad\text{hoặc}\quad
n^2\equiv 1\pmod 4
\]

**Chứng minh.** Mọi số nguyên n là chẵn hoặc lẻ.

**Trường hợp 1: n chẵn.**

Viết \(n=2k\), với \(k\in\mathbb Z\). Khi đó:

\[
n^2=(2k)^2=4k^2
\]

Vì vậy, \(n^2\) chia hết cho 4 và có số dư 0.

**Trường hợp 2: n lẻ.**

Viết \(n=2k+1\), với \(k\in\mathbb Z\). Khi đó:

\[
\begin{aligned}
n^2&=(2k+1)^2\\
&=4k^2+4k+1\\
&=4(k^2+k)+1
\end{aligned}
\]

Do đó, \(n^2\) có số dư 1 khi chia cho 4.

Hai trường hợp bao phủ toàn bộ số nguyên, nên mệnh đề được chứng minh. \(\square\)

Ví dụ này minh họa cách chọn trường hợp theo modulo. Nếu bài toán hỏi số dư khi chia cho m, hãy cân nhắc biểu diễn n theo \(mq+r\) với từng giá trị r hợp lệ. Cách làm có thể tạo ra nhiều trường hợp hơn so với chia chẵn lẻ, nhưng mỗi trường hợp vẫn có cấu trúc đại số rõ ràng.

## 5. Ví dụ 3: Giá trị tuyệt đối luôn không âm

**Mệnh đề.** Với mọi số thực x:

\[
|x|\geq 0
\]

Theo định nghĩa:

\[
|x|=
\begin{cases}
x & \text{nếu } x\geq 0,\\
-x & \text{nếu } x<0.
\end{cases}
\]

**Chứng minh bằng chia trường hợp.**

**Trường hợp 1: \(x\geq 0\).**

Theo định nghĩa giá trị tuyệt đối, \(|x|=x\). Do giả thiết của trường hợp này là \(x\geq 0\), suy ra \(|x|\geq 0\).

**Trường hợp 2: \(x<0\).**

Theo định nghĩa, \(|x|=-x\). Từ \(x<0\), nhân hai vế với -1 và đổi chiều bất đẳng thức, ta được \(-x>0\). Do đó \(|x|>0\), suy ra \(|x|\geq 0\).

Hai trường hợp \(x\geq0\) và \(x<0\) đầy đủ, không giao nhau và bao phủ tập số thực. Vậy giá trị tuyệt đối của mọi số thực đều không âm. \(\square\)

Ở ví dụ này, trường hợp đầu gồm cả x = 0. Nếu tách thành x dương, x bằng 0 và x âm, ta vẫn có một chứng minh đúng, nhưng có thêm một trường hợp. Hãy chọn cách chia vừa đủ để làm rõ lập luận.

## 6. Ví dụ 4: Chứng minh hàm tìm giá trị lớn hơn đúng theo đặc tả

Phương pháp chia trường hợp không chỉ dùng cho chứng minh số học. Nó còn là cách tự nhiên để chứng minh tính đúng đắn của chương trình có nhánh điều kiện.

Xét hàm trả về số lớn hơn trong hai giá trị a và b:

~~~text
function max(a, b):
    if a >= b:
        return a
    else:
        return b
~~~

Ta muốn chứng minh kết quả r thỏa đặc tả:

\[
r\geq a\quad\land\quad r\geq b
\]

và:

\[
r=a\quad\lor\quad r=b
\]

Nói cách khác, kết quả không nhỏ hơn giá trị nào trong hai đầu vào và phải bằng một trong hai giá trị đó.

**Chứng minh.** Vì hai giá trị a và b có thể so sánh trong tập số đang xét, một trong hai điều kiện \(a\geq b\) hoặc \(a<b\) phải đúng. Hai trường hợp này rời nhau và bao phủ mọi cặp a, b.

**Trường hợp 1: \(a\geq b\).**

Điều kiện if đúng, chương trình trả về \(r=a\). Từ \(a\geq b\), ta có:

\[
r=a\geq b,\qquad r=a\geq a
\]

Kết quả bằng một trong hai đầu vào và không nhỏ hơn đầu vào còn lại. Đặc tả được thỏa mãn.

**Trường hợp 2: \(a<b\).**

Điều kiện if sai, chương trình đi vào nhánh else và trả về \(r=b\). Từ \(a<b\), ta có:

\[
r=b>a,\qquad r=b\geq b
\]

Kết quả bằng một trong hai đầu vào và không nhỏ hơn đầu vào còn lại. Đặc tả cũng được thỏa mãn.

Hai trường hợp bao phủ tất cả khả năng so sánh giữa a và b. Vì mỗi nhánh đều trả về giá trị thỏa đặc tả, hàm trả về giá trị lớn nhất trong hai đầu vào. \(\square\)

**Trường hợp bằng nhau được xử lý ở đâu?** Nếu \(a=b\), điều kiện \(a\geq b\) đúng, nên chương trình trả về a. Vì a bằng b, kết quả vẫn là giá trị lớn nhất. Không cần thêm một nhánh riêng cho trường hợp bằng nhau.

Ví dụ này cho thấy một chứng minh chương trình cần liên kết ba thành phần: điều kiện nhánh, hành động trong nhánh và đặc tả đầu ra. Chỉ nói “điều kiện đúng thì trả về a” là chưa đủ; ta phải dùng giả thiết của nhánh để chứng minh kết quả thỏa đặc tả.

## 7. Chứng minh với nhiều trường hợp

Khi một biến có nhiều khả năng, ta có thể tạo ba hoặc nhiều trường hợp. Chẳng hạn, để phân tích dấu của một số thực x, dùng:

\[
x<0,\qquad x=0,\qquad x>0
\]

Để phân tích phần dư khi chia cho 5, dùng:

\[
n=5q+r,\qquad r\in\{0,1,2,3,4\}
\]

Trong đó q là số nguyên. Năm trường hợp này đầy đủ và đôi một rời nhau theo định lý chia Euclid.

### 7.1. Ví dụ về ba trường hợp

**Mệnh đề.** Với mọi số thực x, ta có:

\[
x^2+1>0
\]

Ta chia thành ba trường hợp theo dấu của x.

- Nếu \(x<0\), thì \(x^2\geq0\), nên \(x^2+1\geq1>0\).
- Nếu \(x=0\), thì \(x^2+1=1>0\).
- Nếu \(x>0\), thì \(x^2\geq0\), nên \(x^2+1\geq1>0\).

Ba trường hợp bao phủ toàn bộ số thực. Trong mỗi trường hợp, biểu thức đều dương, nên mệnh đề đúng với mọi x. \(\square\)

Trong ví dụ này, ta cũng có thể chứng minh ngắn hơn bằng cách dùng tính chất \(x^2\geq0\). Chia trường hợp vẫn là một phương pháp hợp lệ, nhưng không phải lúc nào cũng là cách ngắn nhất. Hãy dùng nó khi việc chia giúp làm rõ giả thiết hoặc xử lý các nhánh khác nhau.

### 7.2. Không cần mỗi trường hợp có cùng kiểu lập luận

Một trường hợp có thể dùng biến đổi đại số, trường hợp khác dùng định nghĩa, và trường hợp còn lại dùng một kết quả đã chứng minh. Điều cần thống nhất là kết luận cuối cùng phải giống nhau.

Ví dụ, khi chứng minh một điều kiện về cấu trúc dữ liệu, trường hợp danh sách rỗng có thể được xử lý từ định nghĩa; trường hợp danh sách có một phần tử có thể suy ra trực tiếp; trường hợp có nhiều phần tử có thể dùng quy nạp hoặc tính chất của thao tác. Việc chia trường hợp giúp tổ chức chứng minh, còn kỹ thuật bên trong từng trường hợp có thể khác nhau.

## 8. Chia trường hợp trong chứng minh thuật toán

Một thuật toán thường có các nhánh xử lý dựa trên giá trị đầu vào hoặc trạng thái hiện tại. Để chứng minh thuật toán đúng, ta có thể chia miền đầu vào theo các điều kiện mà chương trình kiểm tra.

### 8.1. Điều kiện if/else

Với đoạn chương trình:

~~~text
if condition:
    branch_A
else:
    branch_B
~~~

Ta chứng minh:

- Nếu condition đúng, branch_A tạo ra trạng thái hoặc kết quả thỏa yêu cầu.
- Nếu condition sai, branch_B tạo ra trạng thái hoặc kết quả thỏa yêu cầu.

Hai trường hợp đúng/sai của một điều kiện Boolean bao phủ mọi khả năng. Đây là cấu trúc tương ứng trực tiếp với chứng minh bằng chia trường hợp.

### 8.2. Chuỗi if/else if

Xét:

~~~text
if x < 0:
    result = "negative"
else if x == 0:
    result = "zero"
else:
    result = "positive"
~~~

Các nhánh thực tế tương ứng với:

1. \(x<0\).
2. \(x\geq0\land x=0\), tương đương \(x=0\).
3. \(x\geq0\land x\ne0\), tương đương \(x>0\).

Nhánh thứ hai được kiểm tra sau khi nhánh đầu thất bại. Nhánh cuối chỉ được chạy nếu cả hai điều kiện trước đều sai. Vì vậy, khi chứng minh, cần dùng điều kiện hiệu lực thực tế của từng nhánh, không chỉ nhìn riêng biểu thức điều kiện được viết sau từ khóa else if.

Ba nhánh cuối cùng là rời nhau và bao phủ tập số thực. Nếu bỏ mất điều kiện \(x\geq0\) trong cách diễn giải nhánh thứ hai hoặc không suy ra \(x>0\) ở nhánh cuối, ta có thể bỏ qua một phần quan trọng của lập luận.

### 8.3. Trường hợp biên trong thuật toán

Một số thuật toán có cách xử lý khác nhau cho:

- Dữ liệu rỗng và dữ liệu không rỗng.
- Mảng có một phần tử và mảng có nhiều phần tử.
- Giá trị nằm trong miền hợp lệ và ngoài miền hợp lệ.
- Con trỏ hoặc chỉ số ở đầu, ở giữa và ở cuối cấu trúc.
- Đồ thị không có cạnh, có một cạnh hoặc có nhiều cạnh.

Không phải lúc nào cũng cần tạo một trường hợp riêng cho từng giá trị. Hãy chia theo những điều kiện làm thay đổi hành vi hoặc lập luận. Ví dụ, với thuật toán tìm phần tử lớn nhất trong mảng không rỗng, trường hợp mảng có một phần tử là cơ sở đơn giản; trường hợp nhiều phần tử có thể dựa vào bất biến khi duyệt.

### 8.4. Bao phủ trường hợp và kiểm thử

Kiểm thử có thể dùng các nhóm đầu vào tương tự như các trường hợp trong chứng minh: số âm, số 0, số dương; mảng rỗng, mảng một phần tử, mảng nhiều phần tử; giá trị biên và giá trị nằm giữa.

Tuy nhiên, kiểm thử một số ví dụ trong từng nhóm không thay thế được chứng minh tổng quát. Một chương trình có thể chạy đúng trên các ca đã chọn nhưng vẫn sai ở một đầu vào chưa được kiểm thử. Chứng minh bằng chia trường hợp lập luận cho mọi phần tử trong từng nhóm, dựa trên định nghĩa và giả thiết, thay vì chỉ quan sát một vài kết quả chạy.

## 9. Cách kiểm tra tính đầy đủ của các trường hợp

Một chứng minh có thể lập luận rất đúng trong từng trường hợp nhưng vẫn không đủ nếu bỏ sót một phần miền. Vì vậy, việc xác minh tính đầy đủ phải được xem như một bước riêng.

Một số cách kiểm tra:

**Dùng định nghĩa phân hoạch.** Nếu chia theo chẵn/lẻ, chứng minh hoặc viện dẫn rằng mọi số nguyên đều chẵn hoặc lẻ và không thể vừa chẵn vừa lẻ.

**Dùng quan hệ thứ tự.** Với hai số thực a, b, đúng một trong ba khả năng \(a<b\), \(a=b\), \(a>b\) xảy ra. Nếu chỉ cần chọn giá trị lớn hơn, có thể gộp hai khả năng đầu thành \(a\leq b\) và trường hợp còn lại \(a>b\).

**Dùng định lý chia Euclid.** Với số nguyên n và m dương, số dư r luôn thuộc \(\{0,\ldots,m-1\}\). Đây là cơ sở để chia theo modulo.

**Dùng phép phủ định.** Để kiểm tra các trường hợp có bỏ sót hay không, hãy thử giả sử tồn tại một đối tượng không thuộc trường hợp nào. Nếu điều đó mâu thuẫn với giả thiết hoặc định nghĩa của miền, việc chia đã đầy đủ.

**Kiểm tra các giá trị biên.** Nếu dùng điều kiện \(x<0\) và \(x>0\), hãy hỏi x = 0 được xử lý ở đâu. Nếu dùng \(i< n-1\) và \(i>n-1\), hãy hỏi \(i=n-1\) được xử lý ở đâu. Giá trị biên thường làm lộ ra khoảng trống trong phân hoạch.

## 10. Những lỗi thường gặp

**Bỏ sót trường hợp biên.** Chia số thực thành x âm và x dương sẽ bỏ sót x = 0. Phải thêm trường hợp bằng 0 hoặc dùng một trong hai điều kiện bao gồm dấu bằng.

**Dùng các trường hợp không bao phủ giả thiết.** Nếu chỉ xét n chẵn và n chia hết cho 3, ta chưa bao phủ mọi số nguyên. Hai điều kiện này không phải hai khả năng loại trừ lẫn nhau và còn bỏ qua nhiều giá trị khác.

**Cho rằng các trường hợp bắt buộc phải rời nhau.** Đối với chứng minh kết luận, tính đầy đủ là điều kiện cốt yếu. Các trường hợp chồng lấn vẫn có thể dùng được nếu kết luận được chứng minh trong mọi trường hợp.

**Chứng minh một trường hợp rồi suy ra tất cả.** Ví dụ, kiểm tra n = 2 và thấy \(n(n+1)\) chẵn không chứng minh mệnh đề đúng với mọi n. Mỗi trường hợp phải được chứng minh tổng quát bằng biến và định nghĩa.

**Dùng giả thiết của trường hợp khác.** Khi đang xét \(x<0\), không thể dùng \(x\geq0\). Hãy ghi rõ giả thiết hiện tại trước khi biến đổi.

**Không giải thích vì sao các trường hợp bao phủ miền.** Một danh sách các trường hợp có vẻ hợp lý chưa phải là chứng minh đầy đủ. Cần nêu căn cứ từ định nghĩa, thứ tự hoặc định lý.

**Nhầm chứng minh bằng chia trường hợp với liệt kê thử nghiệm.** Liệt kê một số giá trị chỉ kiểm tra ví dụ. Chứng minh cần xử lý mọi giá trị thuộc từng trường hợp.

**Chia quá nhiều trường hợp không cần thiết.** Nếu một tính chất có thể chứng minh trực tiếp, việc chia thành nhiều nhóm có thể làm lập luận dài hơn và tăng nguy cơ sai sót. Hãy chọn tiêu chí chia giúp đơn giản hóa chứng minh.

**Không xét đúng ngữ nghĩa của else if.** Nhánh sau chỉ được thực hiện khi các nhánh trước không được chọn. Bỏ qua các điều kiện phủ định tích lũy có thể khiến lập luận về nhánh không chính xác.

## 11. Quy trình thực hành

Khi gặp một mệnh đề có thể chứng minh bằng chia trường hợp, hãy thực hiện:

1. **Viết rõ điều cần chứng minh.** Xác định biến, miền và kết luận chính xác.
2. **Tìm thuộc tính làm thay đổi lập luận.** Cân nhắc chẵn/lẻ, dấu, số dư, quan hệ thứ tự, trạng thái rỗng hoặc điều kiện nhánh.
3. **Định nghĩa từng trường hợp.** Viết bằng bất đẳng thức, đẳng thức, điều kiện logic hoặc dạng biểu diễn đại số.
4. **Kiểm tra tính đầy đủ.** Chứng minh mọi đối tượng hợp lệ thuộc ít nhất một trường hợp.
5. **Kiểm tra tính rời nhau nếu cần.** Nếu muốn tạo phân hoạch, xác minh không có đối tượng nào nằm trong hai trường hợp. Nếu có chồng lấn, bảo đảm lập luận vẫn xử lý được.
6. **Chứng minh từng trường hợp.** Chỉ sử dụng giả thiết chung và giả thiết của trường hợp hiện tại.
7. **Kết hợp kết quả.** Nêu rõ vì các trường hợp bao phủ miền và kết luận đúng trong mỗi trường hợp nên mệnh đề đúng trên toàn miền.
8. **Thử phản ví dụ và giá trị biên.** Việc này giúp phát hiện cách chia thiếu hoặc giả thiết bị dùng sai.

Một bản chứng minh hoàn chỉnh không chỉ có các phép biến đổi đại số. Nó còn phải cho người đọc biết vì sao ta được phép chia như vậy và tại sao không còn tình huống nào chưa được xét.

## 12. Bài tập tự kiểm tra

### Bài 1: Chia theo tính chẵn lẻ

Chứng minh rằng với mọi số nguyên n, \(n^2+n\) là số chẵn.

**Gợi ý:** Xét hai trường hợp n chẵn và n lẻ. Trong mỗi trường hợp, viết n theo dạng \(2k\) hoặc \(2k+1\).

**Đáp án tóm tắt:** Nếu \(n=2k\), thì \(n^2+n=2k(2k+1)\), là số chẵn. Nếu \(n=2k+1\), thì \(n^2+n=(2k+1)(2k+2)=2(2k+1)(k+1)\), cũng là số chẵn. Hai trường hợp bao phủ mọi số nguyên.

### Bài 2: Chia theo dấu

Chứng minh rằng với mọi số thực x, \(|x|=0\) khi và chỉ khi \(x=0\).

**Gợi ý:** Xét x âm, x bằng 0 và x dương theo định nghĩa giá trị tuyệt đối.

**Đáp án tóm tắt:** Nếu x = 0 thì \(|x|=0\). Ngược lại, nếu x < 0 thì \(|x|=-x>0\); nếu x > 0 thì \(|x|=x>0\). Do đó chỉ trường hợp x = 0 cho giá trị tuyệt đối bằng 0.

### Bài 3: Chia theo số dư

Chứng minh rằng bình phương của mọi số nguyên khi chia cho 3 chỉ có thể có số dư 0 hoặc 1.

**Gợi ý:** Viết \(n=3k\), \(n=3k+1\) hoặc \(n=3k+2\).

**Đáp án tóm tắt:** Nếu n = 3k thì \(n^2=9k^2\), dư 0. Nếu n = 3k+1 thì \(n^2=9k^2+6k+1=3(3k^2+2k)+1\), dư 1. Nếu n = 3k+2 thì \(n^2=9k^2+12k+4=3(3k^2+4k+1)+1\), dư 1. Ba trường hợp bao phủ toàn bộ số nguyên theo định lý chia Euclid.

### Bài 4: Kiểm tra tính đầy đủ

Một người muốn chứng minh mọi số thực x đều thỏa \(x^2\geq x\), rồi chia thành hai trường hợp x âm và x dương. Hãy chỉ ra những vấn đề trong lập luận và xác định mệnh đề có đúng với mọi số thực hay không.

**Đáp án:** Cách chia x âm và x dương chưa đầy đủ vì bỏ sót x = 0. Có thể dùng hai trường hợp \(x\leq0\) và \(x>0\), hoặc ba trường hợp \(x<0\), x = 0 và \(x>0\). Tuy nhiên, bổ sung trường hợp bị thiếu vẫn chưa đủ để chứng minh mệnh đề, vì bản thân mệnh đề không đúng với mọi số thực. Chẳng hạn, với \(x=\frac12\), ta có \(x^2=\frac14<\frac12=x\). Thực tế, \(x^2\geq x\) đúng khi \(x\leq0\) hoặc \(x\geq1\), vì \(x^2-x=x(x-1)\geq0\) trong hai miền đó; nó sai khi \(0<x<1\). Ví dụ này cho thấy phải kiểm tra cả tính đầy đủ của các trường hợp lẫn tính đúng của kết luận trong từng trường hợp.

### Bài 5: Chứng minh nhánh chương trình

Xét hàm:

~~~text
function absoluteValue(x):
    if x >= 0:
        return x
    else:
        return -x
~~~

Hãy chứng minh hàm trả về \(|x|\) với mọi số thực x.

**Đáp án tóm tắt:** Nếu \(x\geq0\), hàm trả về x, đúng theo định nghĩa giá trị tuyệt đối. Nếu \(x<0\), hàm trả về -x, cũng đúng theo định nghĩa. Hai trường hợp đúng/sai của điều kiện bao phủ mọi số thực, nên hàm trả về \(|x|\).

## Kết luận

Chứng minh bằng chia trường hợp dựa trên một nguyên lý đơn giản: nếu mọi khả năng đều được bao phủ và kết luận đúng trong từng khả năng, kết luận đúng trên toàn bộ miền. Để sử dụng phương pháp này chính xác, cần chọn tiêu chí chia phù hợp, xác minh tính đầy đủ, nêu giả thiết của từng trường hợp và kết hợp các kết quả một cách rõ ràng. Từ chứng minh tính chẵn lẻ và số dư đến kiểm chứng các nhánh if/else, phương pháp này giúp biến một lập luận tổng quát thành những phần nhỏ có thể kiểm tra và giải thích được.
