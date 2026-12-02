# Phép toán hai ngôi, tính đóng và các tính chất cơ bản

Cộng hai số, nối hai chuỗi hoặc hợp hai tập hợp đều là những cách kết hợp hai đối tượng thành một đối tượng mới. Khi kết quả vẫn thuộc cùng một miền dữ liệu, ta có thể tiếp tục áp dụng phép toán nhiều lần. Các quy tắc như kết hợp, giao hoán và có phần tử đơn vị quyết định những phép biến đổi nào được phép thực hiện.

Trong khoa học máy tính, các quy tắc đó xuất hiện khi gộp dữ liệu, chia nhỏ phép tính, xử lý dãy rỗng và chứng minh một thuật toán giữ nguyên ý nghĩa sau khi đổi cách thực hiện. Điểm bắt đầu là mô tả chính xác phép toán như một hàm, thay vì chỉ dựa vào ký hiệu quen thuộc.

## 1. Định nghĩa phép toán hai ngôi

Cho một tập không rỗng \(S\). Một **phép toán hai ngôi trên \(S\)** là một hàm:

\[
\boxed{\star:S\times S\longrightarrow S}.
\]

Với mỗi cặp có thứ tự \((a,b)\in S\times S\), hàm trả về đúng một phần tử \(a\star b\in S\).

Định nghĩa chứa ba yêu cầu:

1. **Xác định với mọi cặp:** không có cặp đầu vào nào trong \(S\times S\) bị bỏ trống.
2. **Đơn trị:** mỗi cặp có đúng một kết quả.
3. **Đóng trên \(S\):** kết quả luôn thuộc \(S\).

Việc viết miền đích là \(S\) đã bao hàm tính đóng. Tuy nhiên, khi bắt đầu từ một công thức hoặc một phép toán quen thuộc, ta vẫn phải kiểm tra xem công thức đó có thực sự tạo ra một hàm như vậy hay không.

Ký hiệu \(\star\) chỉ là tên tổng quát. Phép toán có thể được viết bằng \(+\), \(\cdot\), \(\cup\), phép nối chuỗi hoặc một công thức do ta định nghĩa.

### Cặp có thứ tự và vị trí toán hạng

Hai cặp \((a,b)\) và \((b,a)\) có thể khác nhau. Định nghĩa phép toán hai ngôi không yêu cầu:

\[
a\star b=b\star a.
\]

Đó là một tính chất bổ sung, gọi là giao hoán.

## 2. Tính đóng phụ thuộc vào tập đang xét

Một công thức không tự xác định đầy đủ cấu trúc. Cần biết cả tập \(S\) và quy tắc tính.

Trong bài này, \(\mathbb N_0=\{0,1,2,\ldots\}\).

| Tập \(S\) | Quy tắc | Có là phép toán hai ngôi trên \(S\)? | Lý do |
|---|---|---|---|
| \(\mathbb N_0\) | Cộng | Có | Tổng hai số không âm vẫn không âm |
| \(\mathbb N_0\) | Trừ | Không | \(1-2=-1\notin\mathbb N_0\) |
| \(\mathbb Z\) | Trừ | Có | Hiệu hai số nguyên luôn là số nguyên |
| \(\mathbb Z\) | Chia thông thường | Không | Có số chia 0 và có thương không nguyên |
| \(\mathbb Q\setminus\{0\}\) | Chia | Có | Luôn xác định, thương là hữu tỉ khác 0 |
| \(\mathbb Z\) | \(a\star b=(a+b)/2\) | Không | \(0\star1=1/2\notin\mathbb Z\) |
| \(\mathbb Q\) | \(a\star b=(a+b)/2\) | Có | Trung bình của hai số hữu tỉ vẫn hữu tỉ |

Một phản ví dụ đủ bác bỏ tính đóng. Ngược lại, thử một vài đầu vào hợp lệ không chứng minh được tính đóng trên một tập vô hạn; cần lập luận cho hai phần tử tùy ý.

### Phép toán bộ phận và phép toán ngoài

Phép chia trên \(\mathbb Q\), nếu chỉ xác định khi số chia khác 0, là một **phép toán bộ phận**. Nó không phải hàm toàn phần \(\mathbb Q\times\mathbb Q\to\mathbb Q\).

Phép nhân vô hướng giữa một số và một vectơ có dạng:

\[
\mathbb R\times\mathbb R^n\longrightarrow\mathbb R^n.
\]

Đây không phải phép toán hai ngôi nội tại trên \(\mathbb R^n\), vì hai đầu vào không cùng lấy từ tập đó.

Tương tự, phép so sánh hai số nguyên trả về đúng/sai có miền đích là tập giá trị Boolean, không phải \(\mathbb Z\). Nó là một hàm hai đối số nhưng không phải phép toán hai ngôi trên tập số nguyên theo định nghĩa trên.

## 3. Tính giao hoán: có được đổi chỗ hai toán hạng không?

Phép toán \(\star\) **giao hoán** nếu:

\[
\boxed{\forall a,b\in S,\quad a\star b=b\star a}.
\]

Ví dụ:

- Cộng và nhân số nguyên giao hoán.
- Hợp và giao tập hợp giao hoán.
- Phép lấy maximum của hai số trong một thứ tự toàn phần giao hoán.

Phép trừ trên \(\mathbb Z\) không giao hoán:

\[
5-2=3,\qquad2-5=-3.
\]

Phép nối chuỗi trên bảng chữ cái \(\{a,b\}\) cũng không giao hoán:

```text
"ab" nối "ba" = "abba"
"ba" nối "ab" = "baab"
```

Một cặp cho kết quả khác nhau đủ bác bỏ giao hoán. Để chứng minh giao hoán, phải xét mọi cặp hoặc dùng tính chất đã được chứng minh của phép toán.

Nếu đang mô hình hóa trình tự lệnh hoặc chuỗi thông điệp, đổi thứ tự thường làm thay đổi kết quả. Không nên giả định giao hoán chỉ vì phép toán được gọi là “gộp”.

## 4. Tính kết hợp: có được đổi cách đặt ngoặc không?

Phép toán \(\star\) **kết hợp** nếu:

\[
\boxed{\forall a,b,c\in S,\quad(a\star b)\star c=a\star(b\star c)}.
\]

Tính kết hợp cho phép thay đổi cách nhóm các phép tính mà vẫn giữ nguyên thứ tự các phần tử.

Ví dụ:

\[
(a+b)+c=a+(b+c)
\]

trên \(\mathbb Z\). Với chuỗi:

```text
("a" nối "b") nối "ab" = "abab"
"a" nối ("b" nối "ab") = "abab"
```

Phép trừ không kết hợp:

\[
(8-3)-2=3,
\]

\[
8-(3-2)=7.
\]

Vì vậy ký hiệu \(a-b-c\) cần một quy tắc đặt ngoặc, thường được hiểu là \((a-b)-c\).

### Kết hợp khác giao hoán

Hai tính chất trả lời hai câu hỏi khác nhau:

- Giao hoán: có được đổi vị trí các phần tử không?
- Kết hợp: giữ thứ tự, có được đổi nhóm tính trước không?

Phép nối chuỗi là ví dụ kết hợp nhưng không giao hoán.

Ngược lại, trên \(\mathbb Q\), xét:

\[
a\star b=\frac{a+b}{2}.
\]

Phép toán giao hoán nhưng không kết hợp:

\[
(0\star0)\star2=0\star2=1,
\]

\[
0\star(0\star2)=0\star1=\frac12.
\]

Không thể suy tính kết hợp từ giao hoán hoặc ngược lại.

## 5. Phần tử đơn vị

Một phần tử \(e\in S\) là **phần tử đơn vị hai phía** nếu:

\[
\boxed{\forall a\in S,\quad e\star a=a\star e=a}.
\]

Nó không làm thay đổi phần tử khi kết hợp ở bên nào.

| Phép toán | Tập đang xét | Đơn vị |
|---|---|---|
| Cộng | \(\mathbb Z\) | 0 |
| Nhân | \(\mathbb Z\) | 1 |
| Nối chuỗi | Mọi chuỗi hữu hạn trên \(\{a,b\}\) | Chuỗi rỗng \(\varepsilon\) |
| Hợp | \(\mathcal P(X)\) | \(\varnothing\) |
| Giao | \(\mathcal P(X)\) | \(X\) |

Phần tử đơn vị luôn gắn với **phép toán cụ thể**. Trên cùng một tập số nguyên, 0 là đơn vị của cộng, còn 1 là đơn vị của nhân.

### 5.1. Đơn vị hai phía là duy nhất

Giả sử \(e,f\) đều là đơn vị hai phía. Khi đó:

\[
e\star f=f
\]

vì \(e\) là đơn vị bên trái, đồng thời:

\[
e\star f=e
\]

vì \(f\) là đơn vị bên phải. Suy ra \(e=f\).

Chứng minh này không cần tính kết hợp hoặc giao hoán.

### 5.2. Đơn vị một phía chưa đủ

Một đơn vị trái chỉ yêu cầu \(e\star a=a\); một đơn vị phải chỉ yêu cầu \(a\star e=a\).

Với phép trừ trên \(\mathbb Z\):

\[
a-0=a,
\]

nhưng \(0-a\) không luôn bằng \(a\). Vì vậy 0 là đơn vị phải của phép trừ, không phải đơn vị hai phía.

Một ví dụ khác: trên tập \(S\) có ít nhất hai phần tử, định nghĩa:

\[
a\star b=a.
\]

Mọi phần tử \(e\in S\) đều là đơn vị phải, vì \(a\star e=a\). Nhưng không có đơn vị trái: \(e\star a=e\) không thể bằng mọi \(a\). Do đó tính duy nhất đã chứng minh chỉ dành cho đơn vị hai phía.

### 5.3. Miền dữ liệu có thể làm xuất hiện đơn vị

Phép maximum trên \(\mathbb Z\) không có đơn vị vì không có số nguyên nhỏ nhất. Trên một tập hữu hạn các số nguyên máy, giá trị nhỏ nhất của tập đó lại là đơn vị của maximum.

Một lần nữa, phải biết cả tập và phép toán trước khi kết luận về cấu trúc.

## 6. Phần tử nghịch đảo

Giả sử phép toán có đơn vị hai phía \(e\). Một phần tử \(b\in S\) là **nghịch đảo hai phía** của \(a\in S\) nếu:

\[
\boxed{a\star b=b\star a=e}.
\]

Ví dụ:

- Trong \((\mathbb Z,+)\), nghịch đảo của \(a\) là \(-a\), thường gọi là số đối.
- Trong \((\mathbb Q\setminus\{0\},\cdot)\), nghịch đảo của \(a\) là \(1/a\).
- Trong \((\mathbb Z,\cdot)\), chỉ 1 và \(-1\) có nghịch đảo thuộc \(\mathbb Z\).

Sự tồn tại đơn vị không có nghĩa mọi phần tử đều có nghịch đảo. Chẳng hạn 2 không có nghịch đảo trong số nguyên theo phép nhân, dù có nghịch đảo \(1/2\) trong số hữu tỉ khác 0.

### 6.1. Nghịch đảo phụ thuộc miền

Cùng một phép nhân nhưng:

- Trên \(\mathbb Z\), \(2\) không khả nghịch.
- Trên \(\mathbb Q\setminus\{0\}\), \(2\) khả nghịch.
- Theo môđun 5, lớp dư 2 khả nghịch vì \(2\cdot3\equiv1\pmod5\).
- Theo môđun 6, lớp dư 2 không khả nghịch.

Không được lấy một phần tử bên ngoài \(S\) làm nghịch đảo cho cấu trúc trên \(S\).

### 6.2. Tính duy nhất cần một giả thiết bổ sung

Nếu phép toán kết hợp và có đơn vị \(e\), nghịch đảo hai phía của một phần tử là duy nhất.

Giả sử \(b,c\) đều là nghịch đảo của \(a\). Khi đó:

\[
b=b\star e=b\star(a\star c)
=(b\star a)\star c=e\star c=c.
\]

Bước đổi ngoặc dùng tính kết hợp. Vì thế không nên dùng chứng minh này cho một phép toán bất kỳ khi chưa biết nó kết hợp.

## 7. Phần tử hấp thụ và tính lũy đẳng

### 7.1. Phần tử hấp thụ

Một phần tử \(z\in S\) là **phần tử hấp thụ hai phía** nếu:

\[
\boxed{\forall a\in S,\quad z\star a=a\star z=z}.
\]

Ví dụ:

- Số 0 hấp thụ đối với phép nhân số nguyên.
- \(\varnothing\) hấp thụ đối với giao trên \(\mathcal P(X)\).
- \(X\) hấp thụ đối với hợp trên \(\mathcal P(X)\).

Đơn vị trả lại **phần tử còn lại**, còn hấp thụ trả lại **chính nó**. Với phép nhân, 1 là đơn vị và 0 là hấp thụ; hai vai trò không được nhầm lẫn.

Phần tử hấp thụ hai phía, nếu tồn tại, cũng duy nhất: nếu \(z,w\) đều hấp thụ thì \(z\star w=z\), đồng thời \(z\star w=w\).

### 7.2. Phép toán lũy đẳng

Phép toán \(\star\) là **lũy đẳng** nếu:

\[
\boxed{\forall a\in S,\quad a\star a=a}.
\]

Ví dụ:

\[
A\cup A=A,\qquad A\cap A=A,
\]

\[
\max(a,a)=a.
\]

Cộng số nguyên không lũy đẳng vì \(1+1\ne1\). Việc một phần tử riêng lẻ như 0 thỏa \(0+0=0\) không khiến cả phép toán có tính lũy đẳng.

Trong xử lý dữ liệu, tính lũy đẳng giúp diễn tả rằng gộp lại cùng một thông tin không thay đổi kết quả, chẳng hạn hợp một tập với chính nó. Điều đó là tính chất của phép gộp đang dùng; không tự áp dụng cho mọi thao tác xử lý thông điệp.

## 8. Luật phân phối liên quan đến hai phép toán

Giả sử trên cùng tập \(S\) có hai phép toán \(\star\) và \(\circ\). Ta nói \(\star\) phân phối trái đối với \(\circ\) nếu:

\[
a\star(b\circ c)=(a\star b)\circ(a\star c).
\]

Nó phân phối phải nếu:

\[
(a\circ b)\star c=(a\star c)\circ(b\star c).
\]

Nếu cả hai cùng đúng, ta nói phân phối hai phía.

Ví dụ phép nhân phân phối đối với phép cộng số nguyên:

\[
a(b+c)=ab+ac,
\qquad
(a+b)c=ac+bc.
\]

Với tập hợp, giao phân phối đối với hợp:

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C).
\]

Phân phối không phải cách nói khác của kết hợp. Kết hợp liên quan đến một phép toán và cách đặt ngoặc; phân phối liên quan đến tương tác giữa hai phép toán.

Nếu không biết phép toán ngoài giao hoán, cũng không được tự bỏ qua việc phân biệt phân phối trái với phân phối phải.

## 9. Bảng phép toán trên một tập hữu hạn

Với tập hữu hạn \(S=\{s_1,\ldots,s_n\}\), có thể biểu diễn phép toán bằng bảng. Hàng chỉ toán hạng bên trái, cột chỉ toán hạng bên phải.

Ví dụ cộng theo môđun 3 trên \(S=\{0,1,2\}\):

| \(\oplus\) | 0 | 1 | 2 |
|---|---:|---:|---:|
| 0 | 0 | 1 | 2 |
| 1 | 1 | 2 | 0 |
| 2 | 2 | 0 | 1 |

Từ bảng:

- Mỗi ô có đúng một phần tử của \(S\), nên quy tắc xác định một phép toán hai ngôi.
- Bảng đối xứng qua đường chéo chính, nên phép toán giao hoán.
- Hàng 0 và cột 0 trả lại nhãn tương ứng, nên 0 là đơn vị.
- Nghịch đảo của 1 là 2, của 2 là 1, của 0 là 0.
- Phép toán không lũy đẳng, vì \(1\oplus1=2\ne1\).

### Kết hợp không đọc được chỉ từ một hàng hoặc cột

Để kiểm tra trực tiếp kết hợp, phải so sánh:

\[
(a\oplus b)\oplus c
\quad\text{và}\quad
a\oplus(b\oplus c)
\]

cho mọi bộ ba. Trong ví dụ cộng modulo, có thể chứng minh tổng quát bằng tính kết hợp của cộng số nguyên và quy tắc rút gọn phần dư.

Với một bảng tùy ý, không được suy kết hợp chỉ vì bảng đối xứng hoặc có phần tử đơn vị.

## 10. Quy trình kiểm tra tính chất và tìm phản ví dụ

Một cách kiểm tra có hệ thống:

1. Xác định rõ tập \(S\), không chỉ nêu tên công thức.
2. Kiểm tra mọi cặp có kết quả duy nhất và kết quả nằm trong \(S\).
3. Xét riêng từng tính chất, viết đúng lượng từ và đẳng thức cần kiểm tra.
4. Nếu tính chất sai, đưa một phản ví dụ cụ thể.
5. Nếu tính chất đúng trên tập vô hạn, lập luận cho phần tử tùy ý hoặc dựa vào định lý phù hợp.

Với một tập hữu hạn có \(n\) phần tử và phép truy cập bảng tốn thời gian hằng số:

| Kiểm tra bằng vét cạn | Số trường hợp có thể cần xét |
|---|---:|
| Đầu ra của mọi cặp và tính đóng | \(n^2\) |
| Giao hoán | \(n^2\) |
| Lũy đẳng | \(n\) |
| Kết hợp | \(n^3\) |
| Tìm đơn vị bằng thử từng ứng viên | \(O(n^2)\) |

Mã giả cho kết hợp:

```text
function isAssociative(S, operation):
    require operation is a total binary operation on S

    for a in S:
        for b in S:
            for c in S:
                left = operation(operation(a, b), c)
                right = operation(a, operation(b, c))
                if left != right:
                    return FALSE_WITH_COUNTEREXAMPLE(a, b, c)
    return TRUE
```

Đối với bảng hữu hạn, duyệt hết thật sự chứng minh tính chất cho bảng đó. Đối với miền vô hạn, lấy mẫu chỉ giúp phát hiện lỗi; không chứng minh mệnh đề có lượng từ “với mọi”.

## 11. Ví dụ tổng hợp: tập hợp và phép nối chuỗi

### 11.1. Hợp và giao trên tập lũy thừa

Với \(\mathcal P(X)\), ta có:

| Tính chất | Phép hợp \(\cup\) | Phép giao \(\cap\) |
|---|---|---|
| Đóng | Có | Có |
| Kết hợp | Có | Có |
| Giao hoán | Có | Có |
| Lũy đẳng | Có | Có |
| Đơn vị | \(\varnothing\) | \(X\) |
| Hấp thụ | \(X\) | \(\varnothing\) |

Nếu \(X\ne\varnothing\), không phải mọi phần tử có nghịch đảo đối với hai phép toán này. Ví dụ \(A\cup B=\varnothing\) buộc \(A=B=\varnothing\), nên chỉ \(\varnothing\) có nghịch đảo đối với hợp.

### 11.2. Nối chuỗi

Gọi \(\Sigma^*\) là tập mọi chuỗi hữu hạn trên bảng chữ cái \(\Sigma=\{a,b\}\), có cả chuỗi rỗng.

Phép nối chuỗi:

\[
\operatorname{concat}:\Sigma^*\times\Sigma^*\to\Sigma^*
\]

đóng và kết hợp. Chuỗi rỗng \(\varepsilon\) là đơn vị hai phía. Nó không giao hoán và không lũy đẳng nói chung.

Chỉ chuỗi rỗng có nghịch đảo theo phép nối. Thật vậy, độ dài của chuỗi nối bằng tổng độ dài; để kết quả là chuỗi rỗng, cả hai chuỗi phải có độ dài 0.

Ví dụ này cho thấy một phép toán có thể rất phù hợp để gộp dữ liệu dù không có giao hoán hoặc nghịch đảo.

## 12. Ví dụ phép hợp thành hàm

Cho \(S\) là tập mọi hàm từ \(\mathbb Z\) vào \(\mathbb Z\). Định nghĩa phép toán hợp thành:

\[
f\star g=f\circ g,
\qquad
(f\circ g)(x)=f(g(x)).
\]

Kết quả vẫn là một hàm \(\mathbb Z\to\mathbb Z\), nên tính đóng được thỏa mãn.

Phép hợp thành kết hợp:

\[
((f\circ g)\circ h)(x)=f(g(h(x)))
=(f\circ(g\circ h))(x)
\]

với mọi \(x\). Hai hàm bằng nhau vì cho cùng giá trị trên mọi đầu vào.

Hàm đồng nhất \(\operatorname{id}(x)=x\) là đơn vị. Phép toán không giao hoán nói chung. Với:

\[
f(x)=x+1,\qquad g(x)=2x,
\]

ta có:

\[
(f\circ g)(x)=2x+1,
\]

\[
(g\circ f)(x)=2x+2.
\]

Trong lập trình, đây là mô hình tự nhiên cho việc ghép các bước biến đổi. Đổi cách nhóm các bước có thể hợp lệ, nhưng đổi thứ tự của chúng có thể làm đổi kết quả.

## 13. Tính chất đại số quyết định cách gộp dữ liệu

### 13.1. Kết hợp cho phép chia nhóm

Nếu \(\star\) kết hợp, một dãy có thể chia thành các đoạn, gộp từng đoạn, rồi gộp các kết quả theo đúng thứ tự đoạn:

\[
(a\star b)\star(c\star d)
=a\star(b\star(c\star d)).
\]

Đây là cơ sở toán học của nhiều phép rút gọn dữ liệu và xử lý theo khối.

### 13.2. Giao hoán cho phép đổi thứ tự

Nếu còn có giao hoán, ta có thể đổi thứ tự các phần tử mà không thay đổi kết quả. Nếu chỉ có kết hợp, phải giữ thứ tự.

Nối các mảnh chuỗi có thể được nhóm khác nhau, nhưng đổi thứ tự các mảnh sẽ tạo văn bản khác.

### 13.3. Đơn vị xử lý đoạn rỗng

Khi một đoạn không có phần tử, kết quả tự nhiên để gộp tiếp là đơn vị:

- Tổng đoạn rỗng: 0.
- Tích đoạn rỗng: 1.
- Nối đoạn rỗng: chuỗi rỗng.
- Hợp họ rỗng các tập con của \(X\): \(\varnothing\).

Có đơn vị giúp cùng một quy tắc áp dụng cho đoạn rỗng, một phần tử và nhiều phần tử. Nếu phép toán không có đơn vị trong miền, một hàm rút gọn cần chọn hợp đồng khác, chẳng hạn yêu cầu đầu vào không rỗng.

### 13.4. Lũy đẳng cho phép gộp lặp một phần tử

Nếu \(a\star a=a\), gộp trùng cùng một giá trị có thể không thay đổi kết quả. Hợp tập hợp có đặc tính này; cộng số lượng thì không.

Cần gắn phát biểu với mô hình cụ thể: hai thông điệp có nội dung giống nhau nhưng biểu diễn hai sự kiện riêng có thể vẫn phải được đếm hai lần.

## 14. Phép toán trong máy có thể khác phép toán toán học

### 14.1. Cộng số thực dấu phẩy động không kết hợp chính xác

Cộng số thực trong toán học kết hợp, nhưng số dấu phẩy động có làm tròn. Ví dụ Java:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
```

Ở biểu thức thứ hai, cộng 1 vào số có độ lớn \(10^{16}\) có thể làm mất phần tăng đó trong biểu diễn đang dùng. Vì vậy đổi cây gộp của tổng dấu phẩy động có thể đổi kết quả, dù phép cộng số thực lý tưởng kết hợp.

### 14.2. Cần xác định rõ miền giá trị và ngữ nghĩa

Nếu miền chỉ gồm các giá trị dấu phẩy động hữu hạn, một phép cộng có thể sinh vô cực khi tràn, nên tính đóng trên chính miền hữu hạn đó cũng cần được xem xét.

Với số nguyên máy, cũng phải phân biệt phép cộng có kiểm tra tràn, phép cộng cuộn theo số bit, và phép cộng số nguyên toán học. Các quy tắc này không có cùng miền hoặc cùng hành vi lỗi.

### 14.3. Hàm có trạng thái và tác dụng phụ

Một hàm nhận hai đối số trong chương trình chưa chắc biểu diễn một hàm toán học chỉ phụ thuộc hai giá trị đó. Nếu nó dùng trạng thái bên ngoài, thay đổi dữ liệu đầu vào hoặc phụ thuộc thời điểm gọi, cần đưa các yếu tố liên quan vào mô hình trước khi phát biểu tính kết hợp.

Chẳng hạn, việc sửa trực tiếp một danh sách dùng chung có thể tạo ra tương tác giữa các lần gộp. Một chứng minh cho phép nối các chuỗi bất biến không tự chứng minh một hàm sửa bộ đệm dùng chung có cùng tính chất thực thi.

## 15. Từ tính chất đến cấu trúc đại số

Các cấu trúc đại số được xây dựng bằng cách yêu cầu những nhóm tính chất nhất định. Chẳng hạn, trên một tập không rỗng:

- Phép toán hai ngôi kết hợp tạo thành một nửa nhóm.
- Có thêm đơn vị hai phía tạo thành một monoid.
- Trong monoid, nếu mọi phần tử có nghịch đảo, ta được một nhóm.

Giao hoán là một điều kiện có thể thêm vào, không tự xuất hiện trong các định nghĩa đó.

Ví dụ phép nối chuỗi tạo một monoid nhưng không tạo một nhóm, vì các chuỗi khác rỗng không có nghịch đảo. Cộng số nguyên tạo một nhóm giao hoán.

Mục đích của các tên gọi là gom những giả thiết thường đi cùng nhau. Trước khi áp dụng một tính chất hoặc một kết quả về cấu trúc, vẫn cần biết chính xác các giả thiết mà miền dữ liệu thỏa mãn.

## 16. Bài tập tự luyện có hướng dẫn

### Bài 1: Cùng công thức, khác miền

Xét \(a\star b=a+b+1\). Đây có phải phép toán hai ngôi trên \(\mathbb Z\) không? Trên \(\{0,1\}\) thì sao?

**Hướng dẫn:** Trên \(\mathbb Z\), kết quả luôn là số nguyên nên có. Trên \(\{0,1\}\), \(1\star1=3\) nằm ngoài tập nên không.

### Bài 2: Tìm đơn vị

Với \(a\star b=a+b+1\) trên \(\mathbb Z\), tìm đơn vị và nghịch đảo của một phần tử \(a\).

**Hướng dẫn:** Đơn vị là \(-1\), vì \(a\star(-1)=a\). Muốn \(a\star b=-1\), cần \(b=-a-2\). Phép toán giao hoán nên đẳng thức ở cả hai phía đều đúng.

### Bài 3: Kiểm tra kết hợp

Chứng minh phép toán ở bài 1 kết hợp trên \(\mathbb Z\).

**Hướng dẫn:**

\[
(a\star b)\star c=a+b+c+2
=a\star(b\star c).
\]

Việc có đơn vị ở bài 2 không tự chứng minh kết hợp; cần bước kiểm tra này riêng.

### Bài 4: Phép lấy toán hạng bên trái

Trên \(S=\{a,b\}\) với \(a\ne b\), định nghĩa \(x\star y=x\). Kiểm tra kết hợp, giao hoán và lũy đẳng.

**Hướng dẫn:** Kết hợp vì cả \((x\star y)\star z\) và \(x\star(y\star z)\) đều bằng \(x\). Lũy đẳng vì \(x\star x=x\). Không giao hoán vì \(a\star b=a\ne b=b\star a\).

### Bài 5: Đơn vị và hấp thụ

Trên \(\{\texttt{false},\texttt{true}\}\), phép AND có đơn vị và phần tử hấp thụ nào? Phép OR thì sao?

**Hướng dẫn:** AND có đơn vị `true`, hấp thụ `false`. OR có đơn vị `false`, hấp thụ `true`. Cả hai đều kết hợp, giao hoán và lũy đẳng.

### Bài 6: Gộp song song

Một chương trình chia danh sách chuỗi thành nhiều đoạn, nối từng đoạn rồi nối các kết quả. Tính chất nào cho phép đổi cách chia đoạn? Có được nối kết quả các đoạn theo thứ tự tùy ý không?

**Hướng dẫn:** Tính kết hợp cho phép đổi cách nhóm khi giữ thứ tự. Không được tùy ý đổi thứ tự đoạn vì nối chuỗi không giao hoán trên bảng chữ cái có ít nhất hai ký hiệu.

### Bài 7: Một khẳng định sai về nghịch đảo

Vì phép nhân trên \(\mathbb Z\) có đơn vị 1 và kết hợp, có phải mọi số nguyên đều có nghịch đảo không?

**Hướng dẫn:** Không. Chẳng hạn \(2b=1\) không có nghiệm nguyên. Đơn vị và kết hợp không suy ra sự tồn tại nghịch đảo cho mọi phần tử.

### Bài 8: Phân biệt ví dụ và chứng minh

Một phép toán trên số nguyên đã được kiểm tra kết hợp với 100 bộ ba đầu vào và đều đúng. Đã đủ kết luận kết hợp chưa?

**Hướng dẫn:** Chưa. Miền số nguyên là vô hạn. Cần chứng minh cho ba số nguyên tùy ý hoặc tìm một định lý đã bảo đảm tính chất đó. Kiểm tra hữu hạn mẫu có thể phát hiện sai nhưng không bao phủ lượng từ “với mọi”.

Nắm vững phép toán hai ngôi bắt đầu từ việc viết đúng miền và tính đóng, rồi tách riêng từng tính chất. Khi mỗi phép đổi chỗ, đổi ngoặc, thêm đơn vị hay khử nghịch đảo đều có một lý do rõ ràng, ta có thể dùng đại số để giải thích và kiểm chứng các thao tác gộp dữ liệu trong chương trình.