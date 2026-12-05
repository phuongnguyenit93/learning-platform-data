# Quy nạp theo cấu trúc đệ quy

Nhiều đối tượng trong khoa học máy tính được tạo ra từ những thành phần nhỏ hơn theo một quy tắc đệ quy. Một danh sách được tạo từ danh sách rỗng và thao tác thêm phần tử vào đầu; cây nhị phân được tạo từ nút lá và nút ghép hai cây con; biểu thức số học được tạo từ hằng số, biến và các toán tử kết hợp biểu thức con. Khi cần chứng minh một tính chất đúng với mọi đối tượng thuộc những kiểu dữ liệu này, quy nạp thông thường trên số nguyên có thể không diễn đạt trực tiếp cấu trúc của đối tượng. **Quy nạp theo cấu trúc đệ quy** giải quyết việc đó bằng cách chứng minh tính chất cho từng cách tạo đối tượng.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Phương pháp quy nạp cấu trúc giúp lập luận về danh sách, cây, biểu thức, cấu trúc dữ liệu và thuật toán đệ quy một cách có hệ thống.

## 1. Đối tượng được định nghĩa đệ quy

Một định nghĩa đệ quy mô tả một tập hợp hoặc kiểu dữ liệu bằng cách chỉ ra:

1. **Các trường hợp cơ sở:** những đối tượng được chấp nhận trực tiếp, không cần xây dựng từ đối tượng nhỏ hơn.
2. **Các quy tắc xây dựng:** cách tạo đối tượng mới từ những đối tượng đã có.

Ví dụ, danh sách hữu hạn chứa phần tử thuộc tập \(A\) có thể được định nghĩa bằng hai quy tắc:

- Danh sách rỗng, ký hiệu \([]\), là một danh sách.
- Nếu \(a\in A\) và \(L\) là một danh sách, thì \(cons(a,L)\) cũng là một danh sách. Ký hiệu này biểu diễn danh sách có phần tử đầu \(a\), theo sau là danh sách \(L\).

Ta có thể viết ngắn gọn:

\[
List(A)::=[]\mid cons(a,L),\quad a\in A,\ L\in List(A).
\]

Một số danh sách được tạo theo định nghĩa:

\[
[],\quad [a],\quad [a,b],\quad [a,b,c].
\]

Danh sách \([a,b,c]\) có thể được nhìn như \(cons(a,cons(b,cons(c,[])))\). Mỗi lần áp dụng quy tắc \(cons\), ta thêm một phần tử và một lớp cấu trúc bao quanh phần còn lại.

Tương tự, cây nhị phân đầy đủ có thể được định nghĩa:

- \(Leaf\) là một cây.
- Nếu \(L\) và \(R\) là hai cây, thì \(Node(L,R)\) là một cây có hai cây con \(L\) và \(R\).

Ví dụ:

~~~text
        Node
       /    \
    Leaf    Node
           /    \
         Leaf   Leaf
~~~

Nút \(Node\) được tạo từ hai cây con. Cây hữu hạn được tạo bằng cách áp dụng hữu hạn lần các quy tắc trên, bắt đầu từ những trường hợp cơ sở.

## 2. Nguyên lý quy nạp cấu trúc

Giả sử một kiểu dữ liệu được tạo từ các constructor. Mỗi constructor có thể nhận không có đối số hoặc nhận một hay nhiều đối tượng nhỏ hơn cùng kiểu. Để chứng minh mệnh đề \(P(x)\) đúng với mọi đối tượng \(x\) được tạo theo định nghĩa, ta làm như sau:

1. **Chứng minh các trường hợp cơ sở:** với mỗi constructor không có đối số, chứng minh đối tượng do constructor đó tạo ra thỏa \(P\).
2. **Chứng minh các bước xây dựng:** với mỗi constructor có các đối số đệ quy \(x_1,\ldots,x_k\), giả sử \(P(x_1),\ldots,P(x_k)\) đúng và chứng minh đối tượng mới \(C(x_1,\ldots,x_k)\) cũng thỏa \(P\).
3. **Kết luận:** \(P(x)\) đúng với mọi đối tượng hữu hạn được tạo bằng các constructor đã nêu.

Điểm quan trọng là phải xét **mọi cách tạo đối tượng** trong định nghĩa. Nếu kiểu dữ liệu có hai trường hợp cơ sở hoặc ba constructor khác nhau, chứng minh phải bao phủ tất cả các trường hợp đó.

### Dạng tổng quát

Nếu kiểu dữ liệu \(T\) được sinh bởi các constructor:

\[
C_1,\ C_2(x),\ C_3(x,y),\ldots,
\]

thì chứng minh cấu trúc có dạng:

\[
\begin{aligned}
&P(C_1),\\
&P(x)\Rightarrow P(C_2(x)),\\
&P(x)\land P(y)\Rightarrow P(C_3(x,y)),\\
&\ \vdots
\end{aligned}
\]

Kết luận \(P(t)\) đúng với mọi \(t\in T\) được tạo hữu hạn từ các constructor. Với constructor có nhiều thành phần đệ quy, giả thiết quy nạp phải bao gồm tính chất của từng thành phần đó.

## 3. Ví dụ: chứng minh tính chất của danh sách bằng quy nạp cấu trúc

Định nghĩa độ dài danh sách:

\[
\begin{aligned}
length([])&=0,\\
length(cons(a,L))&=1+length(L).
\end{aligned}
\]

Định nghĩa phép nối hai danh sách:

\[
\begin{aligned}
append([],M)&=M,\\
append(cons(a,L),M)&=cons(a,append(L,M)).
\end{aligned}
\]

Ta chứng minh với mọi danh sách \(L,M\):

\[
length(append(L,M))=length(L)+length(M).
\]

Ta quy nạp theo cấu trúc của \(L\), còn \(M\) được giữ cố định nhưng tùy ý.

**Trường hợp cơ sở:** \(L=[]\).

\[
\begin{aligned}
length(append([],M))
&=length(M)\\
&=0+length(M)\\
&=length([])+length(M).
\end{aligned}
\]

Mệnh đề đúng khi \(L\) rỗng.

**Bước quy nạp:** giả sử mệnh đề đúng với danh sách \(L\), tức:

\[
length(append(L,M))=length(L)+length(M).
\]

Xét danh sách mới \(cons(a,L)\). Theo định nghĩa của phép nối và độ dài:

\[
\begin{aligned}
&length(append(cons(a,L),M))\\
&=length(cons(a,append(L,M)))\\
&=1+length(append(L,M))\\
&=1+length(L)+length(M)\\
&=length(cons(a,L))+length(M).
\end{aligned}
\]

Ở dòng thứ tư, ta dùng giả thiết quy nạp. Do đó mệnh đề đúng với \(cons(a,L)\).

Hai trường hợp đã bao phủ định nghĩa danh sách. Theo nguyên lý quy nạp cấu trúc:

\[
\boxed{\forall L,M:\ length(append(L,M))=length(L)+length(M).}
\]

Ví dụ này minh họa cách chọn biến quy nạp. Ta quy nạp trên danh sách đầu tiên vì định nghĩa đệ quy của \(append\) phân tích đối số thứ nhất thành hai trường hợp \([]\) và \(cons(a,L)\). Danh sách thứ hai được giữ cố định để giả thiết quy nạp có đúng dạng cần dùng.

## 4. Ví dụ: chứng minh tính chất của cây nhị phân

Xét kiểu cây nhị phân đầy đủ được định nghĩa bởi:

- \(Leaf\) là cây lá.
- \(Node(L,R)\) là cây có hai cây con \(L,R\).

Định nghĩa số lá \(leaves(T)\) và số nút trong \(internal(T)\):

\[
\begin{aligned}
leaves(Leaf)&=1,\\
internal(Leaf)&=0,\\
leaves(Node(L,R))&=leaves(L)+leaves(R),\\
internal(Node(L,R))&=1+internal(L)+internal(R).
\end{aligned}
\]

Ta chứng minh mọi cây \(T\) thuộc kiểu này thỏa:

\[
leaves(T)=internal(T)+1.
\]

**Trường hợp cơ sở:** với \(T=Leaf\):

\[
leaves(Leaf)=1=0+1=internal(Leaf)+1.
\]

**Bước quy nạp:** xét \(T=Node(L,R)\). Giả sử tính chất đúng với cả hai cây con:

\[
leaves(L)=internal(L)+1,
\]

\[
leaves(R)=internal(R)+1.
\]

Khi đó:

\[
\begin{aligned}
leaves(Node(L,R))
&=leaves(L)+leaves(R)\\
&=internal(L)+1+internal(R)+1\\
&=1+internal(L)+internal(R)+1\\
&=internal(Node(L,R))+1.
\end{aligned}
\]

Vậy tính chất được duy trì khi tạo nút mới từ hai cây con. Theo quy nạp cấu trúc, công thức đúng với mọi cây nhị phân đầy đủ hữu hạn.

Trong bước quy nạp này có hai giả thiết quy nạp vì constructor \(Node\) nhận hai cây con. Chỉ giả sử tính chất đúng với một cây con sẽ không đủ để biến đổi biểu thức tổng số lá của cả hai cây.

## 5. Quy nạp trên cây cú pháp biểu thức

Trình biên dịch và bộ phân tích cú pháp thường biểu diễn chương trình hoặc biểu thức bằng cây cú pháp trừu tượng (AST). Cấu trúc của AST cũng có thể được định nghĩa đệ quy.

Xét một ngôn ngữ biểu thức số học đơn giản:

\[
Expr ::= Num(n)\mid Add(Expr,Expr)\mid Mul(Expr,Expr).
\]

Nghĩa là một biểu thức là một số, tổng của hai biểu thức, hoặc tích của hai biểu thức. Ví dụ \(2+(3\times 4)\) có cấu trúc:

~~~text
        Add
       /   \
    Num(2)  Mul
           /   \
        Num(3) Num(4)
~~~

Định nghĩa số nút của biểu thức:

\[
\begin{aligned}
nodes(Num(n))&=1,\\
nodes(Add(e_1,e_2))&=1+nodes(e_1)+nodes(e_2),\\
nodes(Mul(e_1,e_2))&=1+nodes(e_1)+nodes(e_2).
\end{aligned}
\]

Ta muốn chứng minh mọi biểu thức có số nút dương:

\[
\forall e\in Expr:\ nodes(e)\geq 1.
\]

**Cơ sở:** nếu \(e=Num(n)\), thì \(nodes(e)=1\), nên tính chất đúng.

**Bước quy nạp:** giả sử \(nodes(e_1)\geq 1\) và \(nodes(e_2)\geq 1\).

- Với \(Add(e_1,e_2)\), số nút là \(1+nodes(e_1)+nodes(e_2)\geq 3\), do đó lớn hơn hoặc bằng \(1\).
- Với \(Mul(e_1,e_2)\), lập luận tương tự cho kết quả \(nodes(Mul(e_1,e_2))\geq 3\).

Ta đã xét constructor số và cả hai constructor toán tử. Do đó tính chất đúng với mọi biểu thức được tạo theo ngữ pháp.

Trong thực tế, cùng cách lập luận này có thể dùng để chứng minh các tính chất như bộ đánh giá AST luôn trả về một giá trị có kiểu xác định, bộ duyệt cây xử lý mọi nút con, hoặc phép tuần tự hóa rồi phân tích lại giữ nguyên cấu trúc theo một định nghĩa phù hợp.

## 6. Quy nạp cấu trúc và thuật toán đệ quy

Một thuật toán đệ quy thường xử lý các trường hợp cơ sở và gọi lại chính nó trên những thành phần nhỏ hơn. Cấu trúc của chứng minh quy nạp thường phản chiếu cấu trúc của thuật toán:

| Định nghĩa/thuật toán | Chứng minh |
|---|---|
| Xử lý trường hợp cơ sở | Chứng minh tính chất ở trường hợp cơ sở |
| Gọi đệ quy trên thành phần con | Giả sử tính chất đúng với thành phần con |
| Kết hợp kết quả con | Chứng minh kết quả ghép vẫn thỏa tính chất |

Ví dụ hàm tính số nút của cây:

~~~text
size(Leaf):
    return 1

size(Node(left, right)):
    return 1 + size(left) + size(right)
~~~

Nếu cần chứng minh hàm trả về số nút thật sự của cây, ta định nghĩa số nút toán học theo đúng hai quy tắc tương ứng. Trường hợp \(Leaf\) là cơ sở. Với \(Node(left,right)\), giả thiết quy nạp cho biết hai lời gọi đệ quy trả về đúng số nút của từng cây con; cộng thêm nút gốc sẽ cho đúng số nút của cây hiện tại.

Quy nạp cấu trúc chứng minh tính đúng đắn của kết quả trên mọi cây hữu hạn được tạo theo định nghĩa. Để chứng minh thuật toán kết thúc, còn cần chỉ ra mỗi lời gọi đệ quy xử lý cấu trúc nhỏ hơn, chẳng hạn cây con có ít nút hơn cây cha. Với cây hữu hạn, kích thước giảm nghiêm ngặt qua mỗi lời gọi nên không thể có chuỗi gọi đệ quy vô hạn.

## 7. Chọn tính chất và giả thiết quy nạp phù hợp

Một chứng minh quy nạp có thể thất bại vì mệnh đề được chọn quá yếu hoặc không phù hợp với cách constructor sử dụng các thành phần con.

Một số hướng kiểm tra:

- **Theo đúng constructor:** liệt kê mọi trường hợp cơ sở và mọi cách tạo cấu trúc mới. Không bỏ sót constructor.
- **Đưa đủ giả thiết:** nếu constructor kết hợp hai cây con, cần giả thiết tính chất cho cả hai cây.
- **Chọn biến quy nạp hợp lý:** nếu định nghĩa đệ quy phân tích danh sách đầu tiên, quy nạp theo danh sách đầu tiên thường thuận lợi hơn.
- **Giữ rõ các tham số khác:** khi quy nạp theo một đối số, các đối số còn lại phải được giữ tùy ý nếu định lý khẳng định đúng với mọi giá trị của chúng.
- **Kiểm tra trường hợp rỗng:** danh sách rỗng, cây lá hoặc biểu thức nguyên tử thường là nơi dễ thiếu cơ sở.

Nếu bước quy nạp cần một kết quả mạnh hơn giả thiết hiện tại, hãy xem xét phát biểu một bất biến hoặc bổ đề mạnh hơn. Ví dụ, muốn chứng minh phép nối giữ nguyên độ dài, có thể cần bổ đề về độ dài phép nối trước khi chứng minh một tính chất khác của danh sách.

## 8. Quy nạp cấu trúc khác gì quy nạp toán học?

Quy nạp toán học thường chứng minh \(P(n)\) với \(n\in\mathbb{N}_0\) bằng cơ sở \(P(0)\) và bước \(P(n)\Rightarrow P(n+1)\). Đối tượng được mở rộng theo một trục chỉ số là số tự nhiên.

Quy nạp cấu trúc áp dụng cho đối tượng được tạo bởi nhiều constructor. Mỗi constructor tạo ra một trường hợp trong chứng minh. Với danh sách, ta xét danh sách rỗng và danh sách có phần tử đầu cùng phần đuôi. Với cây nhị phân, ta xét cây lá và nút có hai cây con. Với AST, ta xét số, phép cộng và phép nhân.

Hai phương pháp liên hệ chặt chẽ: quy nạp toán học là trường hợp đặc biệt của quy nạp cấu trúc trên kiểu số tự nhiên được sinh bởi:

\[
Nat ::= Zero\mid Succ(Nat).
\]

Trường hợp \(Zero\) là cơ sở; \(Succ(n)\) là bước xây dựng từ số tự nhiên nhỏ hơn. Quy nạp cấu trúc mở rộng cùng ý tưởng này sang các cấu trúc dữ liệu phong phú hơn.

## 9. Những lỗi thường gặp

- **Chỉ chứng minh trường hợp cơ sở:** điều này mới xác nhận tính chất đúng với các đối tượng được tạo trực tiếp, chưa chứng minh nó được giữ khi áp dụng constructor.
- **Bỏ sót constructor:** một kiểu dữ liệu có nhiều cách tạo, nhưng chứng minh chỉ xét một số trường hợp.
- **Thiếu giả thiết cho cây con thứ hai:** với \(Node(L,R)\), phải có giả thiết quy nạp cho cả \(L\) và \(R\).
- **Dùng sai định nghĩa đệ quy:** chứng minh tính chất của hàm nhưng lại triển khai một trường hợp đệ quy khác với định nghĩa được nêu.
- **Không chứng minh kết thúc:** chứng minh kết quả đúng nếu thuật toán trả về chưa đủ để khẳng định thuật toán luôn trả về.
- **Nhầm quy nạp cấu trúc với quy nạp theo độ sâu:** độ sâu có thể là một số đo hữu ích, nhưng quy nạp cấu trúc trực tiếp xét cách đối tượng được tạo và các thành phần đệ quy của nó.

## 10. Quy trình thực hiện chứng minh

Khi cần chứng minh tính chất của một kiểu dữ liệu đệ quy, hãy làm theo trình tự:

1. Viết lại định nghĩa cấu trúc và liệt kê tất cả constructor.
2. Phát biểu tính chất \(P(x)\) cần chứng minh, xác định rõ miền của \(x\).
3. Với mỗi trường hợp cơ sở, tính trực tiếp và chứng minh \(P\) đúng.
4. Với mỗi constructor đệ quy, giả sử \(P\) đúng cho tất cả đối số đệ quy.
5. Dùng định nghĩa của constructor và định nghĩa liên quan để suy ra \(P\) đúng cho đối tượng mới.
6. Kết luận theo nguyên lý quy nạp cấu trúc.
7. Nếu đang chứng minh thuật toán đệ quy, bổ sung lập luận về việc kích thước cấu trúc giảm và thuật toán kết thúc.

Một chứng minh tốt làm rõ chỗ nào là định nghĩa, chỗ nào là giả thiết quy nạp và chỗ nào là kết luận vừa suy ra. Việc ghi rõ ba phần này giúp người đọc kiểm tra từng bước mà không phải đoán ý.

## 11. Bài tập tự kiểm tra

**Bài 1.** Danh sách được định nghĩa bởi \(List(A)::=[]\mid cons(a,L)\). Định nghĩa hàm \(count\) đếm số phần tử và chứng minh \(count(L)\geq 0\) với mọi danh sách \(L\).

**Bài 2.** Với phép nối danh sách \(append\), chứng minh \(append([],M)=M\) và \(length(append(L,M))=length(L)+length(M)\) bằng quy nạp theo cấu trúc của \(L\).

**Bài 3.** Cây nhị phân đầy đủ được định nghĩa bởi \(Leaf\) và \(Node(L,R)\). Với các hàm \(leaves\) và \(internal\) trong bài, chứng minh \(leaves(T)=internal(T)+1\).

**Bài 4.** Biểu thức được tạo từ \(Num(n)\), \(Add(e_1,e_2)\), \(Mul(e_1,e_2)\). Hãy chứng minh số nút của mọi biểu thức ít nhất bằng \(1\).

**Bài 5.** Giải thích vì sao chứng minh hàm đệ quy tính kích thước cây trả về kết quả đúng cần hai giả thiết quy nạp ở trường hợp \(Node(left,right)\), và vì sao vẫn cần một lập luận riêng về kết thúc.

### Đáp án gợi ý

1. Định nghĩa \(count([])=0\), \(count(cons(a,L))=1+count(L)\). Cơ sở: \(count([])=0\geq 0\). Bước quy nạp: nếu \(count(L)\geq 0\), thì \(count(cons(a,L))=1+count(L)\geq 1\geq 0\).
2. Trường hợp \(L=[]\) dùng định nghĩa \(append([],M)=M\) và \(length([])=0\). Bước \(L=cons(a,L')\) dùng giả thiết quy nạp cho \(L'\), sau đó áp dụng định nghĩa của \(append\) và \(length\) để thu được \(1+length(L')+length(M)\).
3. Cơ sở \(Leaf\): \(1=0+1\). Bước \(Node(L,R)\): giả sử đẳng thức đúng với cả \(L\) và \(R\), thay vào \(leaves(Node(L,R))=leaves(L)+leaves(R)\) và định nghĩa \(internal\) để suy ra kết quả.
4. Cơ sở \(Num(n)\) có đúng một nút. Với \(Add\) và \(Mul\), giả sử mỗi biểu thức con có ít nhất một nút; biểu thức mới có \(1\) cộng số nút của hai biểu thức con nên lớn hơn hoặc bằng \(1\).
5. Nút có hai cây con độc lập, nên kết quả đệ quy trên cả hai cây cần được bảo đảm đúng để kết luận tổng kích thước đúng. Tính đúng đắn có điều kiện không bảo đảm lời gọi sẽ dừng; cần chứng minh mỗi lời gọi chuyển sang cây con nhỏ hơn và không thể tiếp tục vô hạn.

## Kết luận

Quy nạp theo cấu trúc đệ quy chứng minh một tính chất đúng với mọi đối tượng được tạo từ các trường hợp cơ sở và quy tắc xây dựng. Ta chứng minh tính chất ở từng trường hợp cơ sở, sau đó giả sử tính chất đúng với các thành phần con và suy ra nó đúng với đối tượng ghép. Phương pháp này đặc biệt phù hợp với danh sách, cây, biểu thức cú pháp và thuật toán đệ quy; khi phân tích thuật toán, cần kết hợp chứng minh tính đúng đắn với lập luận riêng về sự kết thúc.
