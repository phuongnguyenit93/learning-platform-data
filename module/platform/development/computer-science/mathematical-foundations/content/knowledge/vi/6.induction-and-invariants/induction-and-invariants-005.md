# Quy nạp theo cấu trúc đệ quy

Một danh sách được tạo từ danh sách rỗng bằng cách thêm phần tử ở đầu. Một cây được tạo từ các cây con. Một biểu thức được tạo từ hằng số và các phép toán áp dụng lên những biểu thức nhỏ hơn.

Khi đối tượng được định nghĩa theo cách đệ quy như vậy, ta có thể chứng minh tính chất bằng cách đi theo chính các quy tắc tạo đối tượng. Phương pháp đó gọi là **quy nạp theo cấu trúc**.

Thay vì chỉ chuyển từ số $n$ sang $n+1$, ta chứng minh:

1. Tính chất đúng với các đối tượng cơ sở.
2. Nếu tính chất đúng với những phần con đệ quy, nó cũng đúng với đối tượng ghép từ các phần con đó.

Phương pháp này là nền tảng tự nhiên cho lập luận về danh sách, cây, cú pháp biểu thức và các hàm đệ quy xử lý chúng.

## 1. Định nghĩa đệ quy cho biết phải chứng minh những trường hợp nào

Xét kiểu danh sách hữu hạn:

```text
List ::= Nil
       | Cons(value, List)
```

Ý nghĩa:

- `Nil` là danh sách rỗng.
- `Cons(a, xs)` là danh sách có phần tử đầu $a$ và phần đuôi `xs`.
- Chỉ những đối tượng tạo được qua hữu hạn lần áp dụng các quy tắc trên mới thuộc kiểu danh sách đang xét.

Ví dụ:

```text
Nil
Cons(5, Nil)
Cons(2, Cons(5, Nil))
```

Muốn chứng minh tính chất $P(xs)$ với mọi danh sách hữu hạn, cần:

### Trường hợp cơ sở

$$
P(Nil).
$$

### Trường hợp tạo danh sách mới

Với mọi giá trị $a$ và mọi danh sách `xs`, chứng minh:

$$
P(xs)\rightarrow P(Cons(a,xs)).
$$

Giả thiết quy nạp là $P(xs)$ vì `xs` là phần con đệ quy của đối tượng mới. Giá trị $a$ không phải một danh sách con, nên không có giả thiết quy nạp $P(a)$.

Các trường hợp chứng minh đến từ định nghĩa kiểu dữ liệu, không phải từ việc chọn một vài ví dụ đại diện.

## 2. Nguyên lý tổng quát

Giả sử các đối tượng hữu hạn được tạo bởi những dạng như:

```text
Base(parameter)
Unary(parameter, child)
Binary(parameter, left, right)
```

Để chứng minh $P(t)$ đúng với mọi đối tượng, cần chứng minh cho từng dạng:

| Dạng tạo đối tượng | Giả thiết quy nạp | Mục tiêu |
|---|---|---|
| `Base(a)` | Không có phần con đệ quy | $P(Base(a))$ với mọi $a$ hợp lệ |
| `Unary(a, t)` | $P(t)$ | $P(Unary(a,t))$ |
| `Binary(a, l, r)` | $P(l)$ và $P(r)$ | $P(Binary(a,l,r))$ |

Nếu có nhiều dạng cơ sở hoặc nhiều dạng ghép, phải xử lý đủ tất cả.

Với một dạng ghép có $k$ phần con đệ quy $t_1,\ldots,t_k$, bước chứng minh có mẫu:

$$
P(t_1)\land\cdots\land P(t_k)
\rightarrow
P(C(t_1,\ldots,t_k)),
$$

trong đó các tham số không đệ quy của dạng $C$ cũng được lấy tùy ý trong miền thích hợp.

Kết luận hợp lệ vì mọi đối tượng đang xét có một quá trình tạo hữu hạn: bắt đầu từ các trường hợp cơ sở rồi áp dụng các dạng ghép.

## 3. Liên hệ với quy nạp trên số tự nhiên

Có thể định nghĩa số tự nhiên bằng:

```text
Nat ::= Zero
      | Succ(Nat)
```

Khi đó quy nạp theo cấu trúc yêu cầu:

- Chứng minh $P(Zero)$.
- Từ $P(n)$ chứng minh $P(Succ(n))$.

Đây chính là hình thức quen thuộc của quy nạp từ 0 sang số kế tiếp.

Với danh sách, mỗi dạng `Cons` có một phần con là đuôi. Với cây nhị phân, một nút có thể có hai phần con và cần hai giả thiết quy nạp. Vì vậy cấu trúc của bước chuyển phải phù hợp với cấu trúc dữ liệu.

Ta cũng có thể chứng minh nhiều tính chất bằng quy nạp theo kích thước. Tuy nhiên, quy nạp theo cấu trúc thường làm rõ hơn:

- Đối tượng có những dạng nào.
- Hàm đệ quy gọi trên phần con nào.
- Giả thiết quy nạp nào được dùng trong từng lời gọi.

## 4. Ví dụ danh sách: độ dài của phép nối

### 4.1. Định nghĩa độ dài và phép nối

Độ dài danh sách được định nghĩa:

$$
len(Nil)=0,
$$

$$
len(Cons(a,xs))=1+len(xs).
$$

Phép nối `append(xs, ys)` đặt các phần tử của `ys` sau `xs`:

```text
append(Nil, ys) = ys

append(Cons(a, xs), ys) =
    Cons(a, append(xs, ys))
```

Cần chứng minh:

$$
\forall xs\;\forall ys:\quad
len(append(xs,ys))=len(xs)+len(ys).
$$

### 4.2. Chọn cấu trúc để quy nạp

Định nghĩa `append` đệ quy theo danh sách thứ nhất, nên ta quy nạp theo `xs`.

Đặt:

$$
P(xs):\quad
\forall ys,\;
len(append(xs,ys))=len(xs)+len(ys).
$$

Việc giữ lượng từ “với mọi `ys`” trong $P(xs)$ cho phép giả thiết quy nạp dùng với bất kỳ danh sách thứ hai nào cần xét.

### 4.3. Cơ sở: xs là Nil

Lấy `ys` tùy ý. Theo định nghĩa:

$$
len(append(Nil,ys))=len(ys).
$$

Mặt khác:

$$
len(Nil)+len(ys)=0+len(ys)=len(ys).
$$

Vậy $P(Nil)$ đúng.

### 4.4. Bước ghép: xs là Cons(a, tail)

Giả sử với phần đuôi `tail`, ta có giả thiết quy nạp:

$$
\forall ys,\quad
len(append(tail,ys))=len(tail)+len(ys).
$$

Lấy một giá trị $a$ và một danh sách `ys` tùy ý. Khi đó:

$$
\begin{aligned}
len(append(Cons(a,tail),ys))
&=len(Cons(a,append(tail,ys)))\\
&=1+len(append(tail,ys))\\
&=1+len(tail)+len(ys)\\
&=len(Cons(a,tail))+len(ys).
\end{aligned}
$$

Dòng thứ ba sử dụng giả thiết quy nạp cho phần đuôi.

Vậy $P(Cons(a,tail))$ đúng. Theo quy nạp cấu trúc, công thức độ dài đúng với mọi cặp danh sách hữu hạn.

### 4.5. Chỗ quan trọng của chứng minh

Ta không giả sử công thức đúng cho cả `Cons(a, tail)` rồi dùng lại chính nó. Giả thiết chỉ áp dụng cho `tail`, là phần con nhỏ hơn. Định nghĩa `append` tạo ra lời gọi trên đúng phần con đó.

Sự khớp nhau giữa định nghĩa đệ quy và giả thiết quy nạp là lý do chứng minh ngắn và rõ.

## 5. Ví dụ cây: số lá bằng số nút trong cộng một

### 5.1. Xác định đúng loại cây

Xét cây nhị phân đầy đủ hữu hạn theo định nghĩa:

```text
Tree ::= Leaf(value)
       | Node(Tree, Tree)
```

Trong bài, “đầy đủ” nghĩa là mỗi nút trong có đúng hai cây con. Cây không có dạng rỗng hoặc nút chỉ có một con.

Gọi:

- $L(t)$: số lá của cây $t$.
- $I(t)$: số nút trong của cây $t$.

Các định nghĩa đệ quy:

$$
L(Leaf(v))=1,\qquad I(Leaf(v))=0,
$$

$$
L(Node(l,r))=L(l)+L(r),
$$

$$
I(Node(l,r))=1+I(l)+I(r).
$$

Cần chứng minh:

$$
\forall t:\quad L(t)=I(t)+1.
$$

### 5.2. Cơ sở: một lá

Với mọi giá trị $v$:

$$
L(Leaf(v))=1=0+1=I(Leaf(v))+1.
$$

Tính chất đúng với mọi lá, không chỉ với một giá trị cụ thể lưu trong lá.

### 5.3. Bước ghép: một nút với hai cây con

Cho hai cây con $l,r$ tùy ý. Giả sử:

$$
L(l)=I(l)+1,
\qquad
L(r)=I(r)+1.
$$

Đây là hai giả thiết quy nạp, một cho mỗi phần con đệ quy.

Ta có:

$$
\begin{aligned}
L(Node(l,r))
&=L(l)+L(r)\\
&=(I(l)+1)+(I(r)+1)\\
&=I(l)+I(r)+2\\
&=\bigl(1+I(l)+I(r)\bigr)+1\\
&=I(Node(l,r))+1.
\end{aligned}
$$

Vậy tính chất đúng với nút ghép. Theo quy nạp cấu trúc, nó đúng với mọi cây thuộc định nghĩa.

### 5.4. Vì sao không áp dụng cho cây có một con?

Nếu cho phép một nút gốc có đúng một con là lá, cây đó có một lá và một nút trong:

$$
L=1,\qquad I=1.
$$

Khi đó $L\ne I+1$.

Không có lỗi trong chứng minh trước đó. Định lý chỉ nói về các cây được tạo bởi hai dạng đã nêu. Thêm một dạng tạo đối tượng mới làm thay đổi miền và tạo thêm nghĩa vụ chứng minh.

## 6. Ví dụ biểu thức: chứng minh một phép đơn giản hóa bảo toàn giá trị

Quy nạp cấu trúc đặc biệt phù hợp với cú pháp chương trình và biểu thức.

### 6.1. Ngôn ngữ biểu thức

Xét các biểu thức số nguyên hữu hạn:

```text
Expr ::= Const(integer)
       | Add(Expr, Expr)
       | Neg(Expr)
```

Ngữ nghĩa dùng số nguyên toán học:

$$
eval(Const(n))=n,
$$

$$
eval(Add(l,r))=eval(l)+eval(r),
$$

$$
eval(Neg(e))=-eval(e).
$$

Có một dạng cơ sở và hai dạng ghép: `Add` có hai phần con đệ quy, `Neg` có một phần con.

### 6.2. Hàm đơn giản hóa

Ta muốn bỏ các phép cộng với hằng số 0:

```text
simplify(Const(n)):
    return Const(n)

simplify(Neg(e)):
    return Neg(simplify(e))

simplify(Add(l, r)):
    a = simplify(l)
    b = simplify(r)

    if a is Const(0):
        return b
    if b is Const(0):
        return a
    return Add(a, b)
```

Ví dụ:

```text
Add(Const(0), Add(Const(4), Const(0)))
```

được đơn giản hóa thành:

```text
Const(4)
```

Mục tiêu không phải giữ nguyên cú pháp. Mục tiêu là giữ nguyên giá trị:

$$
\forall e:\quad eval(simplify(e))=eval(e).
$$

### 6.3. Trường hợp Const

Với mọi số nguyên $n$:

$$
eval(simplify(Const(n)))
=eval(Const(n))
=n.
$$

Tính chất đúng ở dạng cơ sở.

### 6.4. Trường hợp Neg

Giả sử với phần con $e$:

$$
eval(simplify(e))=eval(e).
$$

Khi đó:

$$
\begin{aligned}
eval(simplify(Neg(e)))
&=eval(Neg(simplify(e)))\\
&=-eval(simplify(e))\\
&=-eval(e)\\
&=eval(Neg(e)).
\end{aligned}
$$

Vậy tính chất được bảo toàn qua dạng `Neg`.

### 6.5. Trường hợp Add

Giả sử:

$$
eval(simplify(l))=eval(l),
$$

$$
eval(simplify(r))=eval(r).
$$

Đặt $a=simplify(l)$ và $b=simplify(r)$. Theo giả thiết quy nạp:

$$
eval(a)+eval(b)=eval(l)+eval(r)=eval(Add(l,r)).
$$

Xét các nhánh trong hàm:

- Nếu $a=Const(0)$, kết quả là $b$. Vì $eval(a)=0$, ta có $eval(b)=eval(a)+eval(b)$, bằng giá trị biểu thức ban đầu.
- Nếu nhánh đầu không xảy ra và $b=Const(0)$, kết quả là $a$. Ta có $eval(a)=eval(a)+0$, cũng bằng giá trị ban đầu.
- Nếu cả hai nhánh trên không xảy ra, kết quả là $Add(a,b)$, có giá trị $eval(a)+eval(b)$.

Cả ba nhánh đều bảo toàn giá trị. Vậy tính chất đúng ở dạng `Add`.

Đã xử lý đủ mọi dạng tạo biểu thức, nên hàm bảo toàn giá trị với mọi biểu thức hữu hạn.

### 6.6. Hai cấp độ phân chia trường hợp

Chứng minh trên có:

1. Các trường hợp theo cấu trúc: `Const`, `Neg`, `Add`.
2. Các nhánh điều khiển bên trong trường hợp `Add`.

Xử lý đủ các dạng cú pháp chưa tự thay thế việc kiểm tra đủ các nhánh của thuật toán. Mỗi nhánh phải cho đầu ra đáp ứng cùng mục tiêu ngữ nghĩa.

## 7. Tính hữu hạn và sự giảm của lời gọi đệ quy

Quy nạp cấu trúc thông thường xét các đối tượng được tạo hữu hạn, không có chu trình trong quan hệ phần con.

Với biểu thức ở trên, có thể định nghĩa kích thước:

$$
size(Const(n))=1,
$$

$$
size(Neg(e))=1+size(e),
$$

$$
size(Add(l,r))=1+size(l)+size(r).
$$

Mỗi phần con đệ quy có kích thước nhỏ hơn đối tượng chứa nó. Hàm `simplify` chỉ gọi lại trên các phần con đó. Vì không có chuỗi giảm vô hạn của các số tự nhiên, các lời gọi đi đến các dạng cơ sở sau hữu hạn bước.

Đây là cơ sở để lập luận rằng quá trình tính kết thúc trên mọi biểu thức thuộc miền đã định nghĩa.

### Không phải cứ có lời gọi đệ quy là áp dụng được ngay

Một hàm gọi lại chính nó trên cùng đối tượng chưa tạo ra sự giảm cấu trúc. Một hàm gọi theo con trỏ cũng có thể quay về nút đã gặp nếu dữ liệu có chu trình.

Ví dụ, một nút danh sách có `next` trỏ về chính nó không phải danh sách hữu hạn được tạo từ `Nil` qua hữu hạn lần `Cons`. Không thể giả sử duyệt phần đuôi sẽ đến `Nil` trong cấu trúc đó.

Nếu bài toán là đồ thị có chu trình, cần một mô hình và lập luận khác, chẳng hạn dùng tập đỉnh đã thăm cùng một đại lượng hữu hạn phù hợp.

## 8. Cây toán học và cách lưu trong bộ nhớ

Trong các công thức đếm cây, ta đếm các vị trí của đối tượng cây theo định nghĩa đệ quy.

Nếu hai nhánh cùng trỏ đến một nút vật lý trong bộ nhớ, việc đếm mỗi nút bộ nhớ đúng một lần có thể khác với đếm các vị trí trong cây được khai triển.

Ví dụ, một nút gốc có hai con cùng trỏ đến một nút lá dùng chung:

- Theo hai vị trí con của cây, có hai lần xuất hiện của lá.
- Theo các nút vật lý phân biệt, chỉ có một nút lá.

Công thức $L=I+1$ của cây nhị phân đầy đủ dùng cách đếm theo cây đã định nghĩa. Nếu chuyển sang đồ thị chia sẻ nút và đếm nút vật lý, phải kiểm tra lại công thức và cách chứng minh.

Ngược lại, chia sẻ cấu trúc không nhất thiết làm mất mọi khả năng dùng quy nạp. Điều cần thiết là xác định đúng miền, quan hệ phần con và ý nghĩa của tính chất đang xét.

## 9. Chọn một giả thiết đủ mạnh

Một số chứng minh thất bại vì tính chất được chọn quá hẹp để dùng trong bước ghép.

Trong ví dụ nối danh sách, ta chọn:

$$
P(xs):\quad\forall ys,\;
len(append(xs,ys))=len(xs)+len(ys).
$$

Nhờ vậy, giả thiết cho phần đuôi áp dụng được với danh sách `ys` đang xét.

Trong các bài toán phức tạp hơn, lời gọi đệ quy có thể thay đổi một tham số phụ. Khi đó nên xem tham số ấy có cần được lượng từ hóa trong mệnh đề quy nạp hay không.

Tăng cường phát biểu có nghĩa là chọn một tính chất tổng quát hơn rồi chứng minh nó từ các dạng cơ sở. Không được tự thêm một giả thiết mạnh hơn vào bước ghép mà chưa chứng minh tính chất mạnh đó cho toàn bộ cấu trúc.

Một cách thực hành là viết hẳn mục tiêu của dạng ghép, khai triển một bước định nghĩa hàm, rồi xem lời gọi trên phần con cần thông tin gì. Thông tin đó giúp chọn đúng mệnh đề quy nạp.

## 10. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Chỉ xét một đối tượng cơ sở cụ thể | Có thể bỏ sót các tham số của dạng cơ sở | Chứng minh cho mọi tham số hợp lệ, như mọi `Const(n)` |
| Bỏ quên một dạng tạo đối tượng | Chưa bao phủ toàn bộ miền | Liệt kê các dạng từ định nghĩa đệ quy trước khi chứng minh |
| Nút có hai con nhưng chỉ có một giả thiết | Chưa có thông tin cho phần con còn lại | Đặt giả thiết quy nạp riêng cho từng phần con |
| Giả sử tính chất cho toàn đối tượng hiện tại | Có nguy cơ lập luận vòng quanh | Chỉ dùng giả thiết cho các phần con theo nguyên lý đang áp dụng |
| Dùng giả thiết cho một đối tượng không phải phần con mà chưa giải thích | Không được nguyên lý cấu trúc trực tiếp bảo đảm | Chứng minh bổ sung hoặc chọn một nguyên lý quy nạp phù hợp hơn |
| Thêm một dạng dữ liệu mới mà giữ nguyên chứng minh cũ | Thiếu trường hợp mới | Cập nhật định nghĩa, định lý và mọi nhánh chứng minh liên quan |
| Nhầm bảo toàn giá trị với giữ nguyên cú pháp | Đặt sai mục tiêu cho phép biến đổi | Phát biểu rõ quan hệ tương đương cần bảo toàn |
| Dùng cây hữu hạn để lập luận cho đồ thị có chu trình | Quan hệ phần con có thể không kết thúc | Xác định mô hình và đại lượng tiến triển phù hợp |
| Bỏ các nhánh điều kiện trong một dạng ghép | Một nhánh thuật toán có thể chưa được kiểm tra | Chứng minh đầu ra đúng trong từng nhánh có thể xảy ra |

## 11. Bài tập tự kiểm tra

### Bài 1: Đếm số lần xuất hiện trong danh sách nối

Cho $count(a,xs)$ là số lần giá trị $a$ xuất hiện trong danh sách hữu hạn `xs`. Chứng minh:

$$
count(a,append(xs,ys))
=count(a,xs)+count(a,ys).
$$

**Gợi ý đáp án:** quy nạp theo `xs`. Cơ sở `Nil` cho $0+count(a,ys)$. Ở dạng `Cons(b,tail)`, số lần xuất hiện bằng số đếm trong phần đuôi cộng thêm 1 nếu $a=b$, ngược lại cộng 0. Dùng giả thiết cho `tail` và cùng số cộng thêm ở hai vế.

### Bài 2: Tổng số nút của cây nhị phân đầy đủ

Với loại cây `Leaf | Node(Tree, Tree)` trong bài, chứng minh tổng số nút bằng $2L-1$, trong đó $L$ là số lá.

**Gợi ý đáp án:** từ kết quả $L=I+1$, suy ra $I=L-1$. Tổng số nút là $L+I=2L-1$. Cũng có thể chứng minh trực tiếp theo hai dạng tạo cây.

### Bài 3: Đảo hai nhánh hai lần

Định nghĩa:

```text
mirror(Leaf(v)) = Leaf(v)

mirror(Node(l, r)) =
    Node(mirror(r), mirror(l))
```

Chứng minh $mirror(mirror(t))=t$ với mọi cây hữu hạn của kiểu này.

**Gợi ý đáp án:** cơ sở lá giữ nguyên. Với nút, giả sử đảo hai lần trả lại mỗi cây con. Hai lần đổi chỗ đưa chúng về đúng vị trí, rồi dùng hai giả thiết quy nạp:

$$
mirror(mirror(Node(l,r)))
=Node(mirror(mirror(l)),mirror(mirror(r)))
=Node(l,r).
$$

### Bài 4: Một trường hợp bị bỏ quên

Một chứng minh về `Expr` chỉ xét `Const` và `Add`, rồi kết luận cho mọi biểu thức của ngôn ngữ trong bài. Còn thiếu gì?

**Gợi ý đáp án:** thiếu dạng `Neg`. Cần giả sử tính chất cho phần con của `Neg` và chứng minh tính chất cho biểu thức có dấu âm bên ngoài.

### Bài 5: Dữ liệu có chu trình

Một nút liên kết có trường `next` trỏ lại chính nó. Có thể coi đây là `Cons(a, xs)` với đuôi nhỏ hơn để áp dụng ngay chứng minh theo danh sách hữu hạn không?

**Gợi ý đáp án:** không. Lần theo đuôi không làm tiến gần đến `Nil`, và đối tượng không được tạo bởi hữu hạn lần thêm đầu vào một danh sách hữu hạn. Cần nêu lại mô hình dữ liệu và cách xử lý chu trình.

## 12. Quy trình viết một chứng minh quy nạp cấu trúc

Có thể thực hiện theo thứ tự:

1. Ghi chính xác định nghĩa đệ quy của miền đối tượng.
2. Liệt kê mọi dạng cơ sở và mọi dạng ghép.
3. Viết tính chất $P(t)$, gồm cả các tham số cần lượng từ hóa.
4. Chứng minh các dạng cơ sở với mọi tham số hợp lệ.
5. Với mỗi dạng ghép, đặt giả thiết cho từng phần con đệ quy.
6. Khai triển định nghĩa của tính chất hoặc hàm tại dạng ghép đó.
7. Dùng các giả thiết để hoàn thành mục tiêu và xử lý đủ các nhánh.
8. Kiểm tra tính hữu hạn hoặc sự giảm cần thiết nếu có thuật toán đệ quy.
9. Kết luận tính chất đúng cho mọi đối tượng được tạo bởi định nghĩa.

Quy nạp theo cấu trúc bám sát cách đối tượng được hình thành. Mỗi dạng cơ sở cung cấp điểm bắt đầu, mỗi dạng ghép cho một quy tắc nâng tính chất từ các phần con lên toàn thể. Khi định nghĩa dữ liệu, hàm đệ quy và mệnh đề quy nạp khớp nhau, chứng minh tính đúng đắn trở thành một quá trình có cấu trúc rõ ràng.