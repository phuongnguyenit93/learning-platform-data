# Tính đầy đủ hàm của tập phép toán

Trong đại số Boolean, một tập phép toán được gọi là **đầy đủ hàm** (*functionally complete*) nếu có thể kết hợp các phép toán trong tập đó để biểu diễn mọi hàm Boolean có số đầu vào hữu hạn. Tính chất này trả lời câu hỏi: một bộ cổng logic hoặc một bộ phép toán có đủ sức biểu đạt mọi phép tính logic hay không?

Ví dụ, bộ `AND`, `OR`, `NOT` đầy đủ hàm. Đặc biệt, chỉ một phép `NAND` hoặc chỉ một phép `NOR` cũng đủ để xây dựng mọi hàm Boolean. Ngược lại, chỉ có `AND` và `OR` thì chưa đủ, vì mọi biểu thức tạo ra đều đơn điệu và không thể biểu diễn phép phủ định. Khái niệm này là nền tảng để thiết kế mạch số, tối giản bộ cổng, xây dựng ngôn ngữ biểu thức và phân tích khả năng biểu diễn của hệ thống tính toán.

## 1. Hàm Boolean và phép toán Boolean

Miền Boolean gồm hai giá trị:

\[
\mathbb{B}=\{0,1\},
\]

trong đó `0` biểu thị sai và `1` biểu thị đúng. Một hàm Boolean `n` biến là ánh xạ:

\[
f:\mathbb{B}^n\rightarrow\mathbb{B}.
\]

Ví dụ với hai biến:

- `AND`: `f(x,y)=x∧y` chỉ bằng 1 khi cả hai đầu vào bằng 1.
- `OR`: `f(x,y)=x∨y` bằng 1 khi ít nhất một đầu vào bằng 1.
- `NOT`: `f(x)=¬x` đảo giá trị đầu vào.
- `XOR`: `f(x,y)=x⊕y` bằng 1 khi hai đầu vào khác nhau.
- `NAND`: `f(x,y)=¬(x∧y)`.
- `NOR`: `f(x,y)=¬(x∨y)`.

Một hàm `n` biến có `2^n` tổ hợp đầu vào. Với mỗi tổ hợp, hàm chọn một trong hai giá trị đầu ra, nên số hàm Boolean `n` biến là:

\[
2^{2^n}.
\]

Chẳng hạn, có `2^(2²)=16` hàm Boolean hai biến. Một bộ phép toán đầy đủ hàm phải có khả năng biểu diễn tất cả các hàm đó, không chỉ một số hàm phổ biến.

## 2. Tập phép toán đầy đủ hàm

Cho `F` là một tập các phép toán Boolean. Ta có thể tạo biểu thức bằng cách:

1. Dùng các biến đầu vào.
2. Áp dụng một phép toán thuộc `F` lên các biểu thức đã có.
3. Lặp lại hữu hạn lần để tạo biểu thức lớn hơn.

Tập `F` là **đầy đủ hàm** nếu với mọi hàm Boolean `f` có số biến hữu hạn, tồn tại một biểu thức chỉ dùng các phép toán trong `F` (và các biến đầu vào) biểu diễn đúng `f`.

Nói cách khác, mọi bảng chân trị Boolean hữu hạn đều có thể được hiện thực hóa bằng một công thức hoặc mạch chỉ sử dụng các phép toán trong `F`.

Ví dụ:

- `{AND, OR, NOT}` là đầy đủ hàm.
- `{NAND}` là đầy đủ hàm.
- `{NOR}` là đầy đủ hàm.
- `{AND, NOT}` là đầy đủ hàm vì có thể suy ra `OR` bằng định luật De Morgan.
- `{OR, NOT}` là đầy đủ hàm vì có thể suy ra `AND`.
- `{AND, OR}` không đầy đủ hàm vì không biểu diễn được mọi hàm Boolean, chẳng hạn `NOT`.

Tính đầy đủ phụ thuộc vào các phép toán được phép dùng và quy ước về hằng `0`, `1`. Trong phần này, khi không nói khác, ta xét các công thức có biến đầu vào và các phép toán có thể được lặp lại tùy ý; các bộ cơ bản như NAND và NOR tự tạo được hằng Boolean khi cần.

## 3. Vì sao `AND`, `OR`, `NOT` biểu diễn được mọi hàm Boolean?

Ta chứng minh bằng cách biểu diễn một hàm bất kỳ dưới dạng tổng các tích (*disjunctive normal form*, DNF).

Cho hàm Boolean `f(x₁,...,xₙ)`. Xét mỗi hàng của bảng chân trị mà đầu ra bằng 1. Với một hàng cụ thể, tạo một **minterm** bằng cách:

- Dùng `xᵢ` nếu giá trị đầu vào ở vị trí `i` là 1.
- Dùng `¬xᵢ` nếu giá trị đầu vào ở vị trí `i` là 0.
- Nối tất cả các literal bằng `AND`.

Minterm đó chỉ bằng 1 đúng tại hàng đầu vào đang xét. Lấy `OR` tất cả minterm ứng với các hàng có đầu ra 1, ta nhận được biểu thức bằng `f` trên mọi đầu vào.

Ví dụ, hàm XOR có đầu ra 1 tại hai hàng `(0,1)` và `(1,0)`. DNF của nó là:

\[
x\oplus y=(\neg x\land y)\lor(x\land\neg y).
\]

Biểu thức chỉ dùng `AND`, `OR`, `NOT`, nên ba phép toán này có thể biểu diễn XOR. Lập luận trên áp dụng cho mọi hàm Boolean có số biến hữu hạn; do đó `{AND, OR, NOT}` đầy đủ hàm.

Nếu hàm luôn bằng 0, ta dùng hằng 0; nếu hàm luôn bằng 1, ta dùng hằng 1. Có thể xem các hằng là phép toán 0 ngôi, hoặc tạo chúng từ biến `x`:

\[
0=x\land\neg x,\qquad 1=x\lor\neg x.
\]

Vì vậy, với ít nhất một biến đầu vào, các hằng cũng có thể biểu diễn bằng bộ `AND`, `OR`, `NOT`.

## 4. Dạng chuẩn hội và dạng chuẩn tuyển

DNF không phải cách biểu diễn duy nhất. Ta cũng có thể dùng **dạng chuẩn hội** (*conjunctive normal form*, CNF), là `AND` của các maxterm.

Để tạo maxterm ứng với một hàng đầu vào mà `f` bằng 0:

- Dùng `xᵢ` nếu giá trị đầu vào ở vị trí `i` là 0.
- Dùng `¬xᵢ` nếu giá trị đầu vào ở vị trí `i` là 1.
- Nối các literal bằng `OR`.

Maxterm đó bằng 0 đúng tại hàng đang xét. Lấy `AND` tất cả maxterm ứng với các hàng có đầu ra 0, ta nhận được `f`.

Ví dụ XOR có đầu ra 0 tại `(0,0)` và `(1,1)`, nên một dạng CNF là:

\[
x\oplus y=(x\lor y)\land(\neg x\lor\neg y).
\]

DNF thuận tiện khi số hàng đầu ra 1 ít; CNF thuận tiện khi số hàng đầu ra 0 ít. Cả hai chứng minh rằng `AND`, `OR`, `NOT` đủ để biểu diễn mọi hàm Boolean.

## 5. Chỉ dùng NAND vẫn đầy đủ hàm

Định nghĩa NAND:

\[
x\uparrow y=\neg(x\land y).
\]

Ta có thể xây dựng ba phép toán cơ bản chỉ từ NAND.

**Phủ định:** nối hai đầu vào NAND với cùng một biến:

\[
\boxed{\neg x=x\uparrow x.}
\]

**AND:** NAND kết quả NAND một lần nữa với chính nó:

\[
\boxed{x\land y=(x\uparrow y)\uparrow(x\uparrow y).}
\]

**OR:** dùng định luật De Morgan:

\[
\boxed{x\lor y=(x\uparrow x)\uparrow(y\uparrow y).}
\]

Như vậy, chỉ với NAND ta tạo được `NOT`, `AND`, `OR`. Vì `{AND, OR, NOT}` đã đầy đủ hàm, `{NAND}` cũng đầy đủ hàm.

### Kiểm tra qua bảng chân trị

| `x` | `y` | `x NAND y` | `x OR y` được tạo từ NAND |
|---:|---:|---:|---:|
| 0 | 0 | 1 | 0 |
| 0 | 1 | 1 | 1 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 1 |

NAND thường được gọi là cổng logic phổ dụng (*universal gate*) vì có thể dùng riêng nó để xây dựng mọi mạch logic Boolean hữu hạn.

## 6. Chỉ dùng NOR vẫn đầy đủ hàm

Định nghĩa NOR:

\[
x\downarrow y=\neg(x\lor y).
\]

Tương tự NAND, ta tạo được các phép toán cơ bản:

**Phủ định:**

\[
\boxed{\neg x=x\downarrow x.}
\]

**OR:**

\[
\boxed{x\lor y=(x\downarrow y)\downarrow(x\downarrow y).}
\]

**AND:**

\[
\boxed{x\land y=(x\downarrow x)\downarrow(y\downarrow y).}
\]

Vì NOR cũng tạo được `NOT`, `OR`, `AND`, chỉ riêng NOR là một tập phép toán đầy đủ hàm.

NAND và NOR đều là phép toán hai ngôi nhưng tự chúng đủ để biểu diễn mọi hàm Boolean. Trong thiết kế mạch, điều này cho phép xây dựng hệ thống từ một loại cổng cơ bản, dù số cổng và độ sâu mạch có thể khác với cách dùng nhiều loại cổng.

## 7. Các bộ phép toán đầy đủ hàm khác

### `{AND, NOT}`

Theo De Morgan:

\[
x\lor y=\neg(\neg x\land\neg y).
\]

Do đó, `OR` được tạo từ `AND` và `NOT`. Bộ `{AND, NOT}` suy ra được `{AND, OR, NOT}`, nên đầy đủ hàm.

### `{OR, NOT}`

Tương tự:

\[
x\land y=\neg(\neg x\lor\neg y).
\]

Vậy `{OR, NOT}` cũng đầy đủ hàm.

### `{IMPLIES, FALSE}`

Phép kéo theo được định nghĩa:

\[
x\rightarrow y=\neg x\lor y.
\]

Nếu có hằng `0` (FALSE), ta tạo được phủ định:

\[
\neg x=x\rightarrow0.
\]

Khi đã có `NOT` và `IMPLIES`, ta tạo được `OR`:

\[
x\lor y=(\neg x)\rightarrow y.
\]

Vì có thể suy ra `AND` bằng De Morgan, bộ `{IMPLIES, FALSE}` đầy đủ hàm. Hằng `FALSE` là thiết yếu trong bộ này; chỉ dùng `IMPLIES` thì mọi công thức thu được đều có giá trị 1 khi tất cả biến đầu vào đều bằng 1, nên không thể biểu diễn hàm phủ định.

## 8. Những bộ phép toán không đầy đủ hàm

Không phải bộ phép toán có nhiều phép logic quen thuộc là đầy đủ hàm. Ta cần tìm một tính chất mà mọi biểu thức tạo được đều giữ, trong khi có hàm Boolean không giữ tính chất đó.

### Chỉ có AND và OR

Hai phép `AND`, `OR` đều đơn điệu: nếu tăng một hoặc nhiều đầu vào từ 0 lên 1, đầu ra không thể giảm từ 1 xuống 0. Ghép các hàm đơn điệu bằng `AND` hoặc `OR` vẫn tạo hàm đơn điệu.

Phủ định `NOT` không đơn điệu vì `0≤1` nhưng `¬0=1` lớn hơn `¬1=0`. Vì vậy `{AND, OR}` không thể biểu diễn `NOT`, nên không đầy đủ hàm.

### Chỉ có XOR và hằng

Các biểu thức tạo từ XOR, biến và hằng đều có dạng affine:

\[
f(x_1,\ldots,x_n)=c\oplus a_1x_1\oplus\cdots\oplus a_nx_n,
\]

trong đó `c,aᵢ∈{0,1}`. Chúng không biểu diễn được `AND` hai biến, vì `x∧y` không có dạng affine. Do đó bộ này không đầy đủ hàm.

### Chỉ có AND

AND bảo toàn giá trị 0: nếu mọi đầu vào bằng 0 thì đầu ra bằng 0. Mọi biểu thức chỉ dùng AND cũng bảo toàn 0, trong khi hằng 1 và hàm `NOT` không có tính chất này. Vì thế chỉ AND không đầy đủ hàm.

## 9. Tiêu chuẩn Post để kiểm tra tính đầy đủ hàm

Với một tập bất kỳ các hàm Boolean, định lý Post cho một tiêu chuẩn tổng quát: tập phép toán `F` đầy đủ hàm khi và chỉ khi `F` không nằm trọn trong bất kỳ một trong năm lớp hàm đóng dưới phép hợp thành sau đây.

### Bảo toàn 0 (`T₀`)

Hàm `n` biến bảo toàn 0 nếu:

\[
f(0,0,\ldots,0)=0.
\]

Ví dụ `AND` và `OR` bảo toàn 0; `NAND` không bảo toàn 0 vì `NAND(0,0)=1`.

### Bảo toàn 1 (`T₁`)

Hàm bảo toàn 1 nếu:

\[
f(1,1,\ldots,1)=1.
\]

Ví dụ `AND` và `OR` bảo toàn 1; `NAND` không bảo toàn 1 vì `NAND(1,1)=0`.

### Đơn điệu (`M`)

Hàm `f` đơn điệu nếu với mọi hai vector đầu vào `u,v` thỏa `uᵢ≤vᵢ` ở mọi vị trí, ta có:

\[
f(u)\le f(v).
\]

`AND` và `OR` đơn điệu. `NOT` và `NAND` không đơn điệu.

### Tự đối ngẫu (`S`)

Hàm tự đối ngẫu nếu đảo tất cả đầu vào thì đầu ra cũng bị đảo:

\[
f(\neg x_1,\ldots,\neg x_n)=\neg f(x_1,\ldots,x_n).
\]

### Affine (`L`)

Hàm affine nếu có thể viết dưới dạng XOR tuyến tính có thể kèm hằng:

\[
f(x_1,\ldots,x_n)=c\oplus a_1x_1\oplus\cdots\oplus a_nx_n.
\]

Ví dụ `XOR`, `NOT` và hằng đều affine; `AND` hai biến không affine.

### Cách áp dụng tiêu chuẩn

Định lý Post nói rằng `F` đầy đủ hàm khi và chỉ khi:

- Có ít nhất một hàm trong `F` không bảo toàn 0.
- Có ít nhất một hàm trong `F` không bảo toàn 1.
- Có ít nhất một hàm trong `F` không đơn điệu.
- Có ít nhất một hàm trong `F` không tự đối ngẫu.
- Có ít nhất một hàm trong `F` không affine.

Các hàm chứng minh năm điều kiện có thể là những phần tử khác nhau của `F`. Không yêu cầu một hàm duy nhất phải vi phạm cả năm lớp.

Ví dụ, tập `{NAND}` thỏa cả năm điều kiện: NAND không bảo toàn 0, không bảo toàn 1, không đơn điệu, không tự đối ngẫu và không affine. Do đó tiêu chuẩn Post kết luận `{NAND}` đầy đủ hàm.

Tiêu chuẩn này hữu ích khi tập phép toán có nhiều thành phần hoặc không dễ biến đổi trực tiếp về `AND`, `OR`, `NOT`. Với các bộ nhỏ, việc xây dựng trực tiếp ba phép toán cơ bản thường dễ hiểu hơn.

## 10. So sánh một số bộ phép toán

| Tập phép toán | Đầy đủ hàm? | Lý do hoặc phép suy ra |
|---|---:|---|
| `{AND, OR, NOT}` | Có | Biểu diễn mọi hàm bằng DNF hoặc CNF |
| `{NAND}` | Có | Tạo được NOT, AND, OR |
| `{NOR}` | Có | Tạo được NOT, OR, AND |
| `{AND, NOT}` | Có | Tạo OR bằng De Morgan |
| `{OR, NOT}` | Có | Tạo AND bằng De Morgan |
| `{IMPLIES, FALSE}` | Có | Tạo NOT, OR rồi AND |
| `{AND, OR}` | Không | Mọi hàm tạo được đều đơn điệu |
| `{XOR, NOT}` | Không | Mọi hàm tạo được đều affine |
| `{AND}` | Không | Bảo toàn 0 và đơn điệu |
| `{OR}` | Không | Bảo toàn 1 và đơn điệu |

## 11. Từ tính đầy đủ hàm đến mạch logic

Một biểu thức Boolean có thể được xem như một mạch tổ hợp. Mỗi phép toán là một cổng, dây dẫn chuyển giá trị Boolean và các đầu vào có thể được dùng nhiều lần.

Ví dụ XOR có thể được xây từ NAND:

\[
t=x\uparrow y,
\]

\[
x\oplus y=(x\uparrow t)\uparrow(y\uparrow t).
\]

Biểu thức này dùng bốn cổng NAND. Có thể kiểm tra từng trường hợp:

| `x` | `y` | `t=NAND(x,y)` | `NAND(x,t)` | `NAND(y,t)` | Kết quả XOR |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 | 1 | 0 |
| 0 | 1 | 1 | 1 | 0 | 1 |
| 1 | 0 | 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 1 | 1 | 0 |

Tính đầy đủ hàm bảo đảm có thể xây dựng mạch cho hàm mong muốn, nhưng không bảo đảm mạch có số cổng nhỏ nhất, độ trễ thấp nhất hoặc mức tiêu thụ năng lượng thấp nhất. Tối ưu mạch là một bài toán riêng, phụ thuộc vào tập cổng, fan-in, cách dùng chung biểu thức và công nghệ phần cứng.

## 12. Ứng dụng trong khoa học máy tính

### Thiết kế mạch số

Nếu thư viện phần cứng chỉ có cổng NAND, nhà thiết kế vẫn có thể xây dựng mọi mạch tổ hợp Boolean. Điều này hữu ích khi một loại cổng có sẵn, dễ chế tạo hoặc có đặc tính điện tốt hơn trong một công nghệ cụ thể.

### Chuẩn hóa biểu thức trong compiler

Compiler hoặc bộ tối ưu biểu thức có thể biến đổi một biểu thức logic sang DNF, CNF hoặc một tập phép toán mục tiêu. Ví dụ, biểu thức dùng `OR` có thể được viết lại bằng `NAND` theo De Morgan. Việc biến đổi phải bảo toàn bảng chân trị.

### Thiết kế ngôn ngữ và DSL

Một ngôn ngữ mô tả điều kiện có thể cung cấp một tập phép toán tối thiểu nhưng vẫn đầy đủ hàm. Bộ biên dịch sau đó triển khai các phép toán còn lại bằng phép toán nền. Tuy nhiên, bộ phép toán tối thiểu về số lượng chưa chắc tối ưu về độ dễ đọc hoặc chi phí thực thi.

### Kiểm chứng tương đương

Hai biểu thức Boolean tương đương nếu chúng cho cùng đầu ra với mọi tổ hợp đầu vào. Có thể kiểm tra bằng bảng chân trị với số biến nhỏ, hoặc dùng SAT/BDD và các kỹ thuật kiểm chứng cho mạch lớn. Tính đầy đủ hàm bảo đảm một bộ phép toán có thể biểu diễn các biểu thức cần kiểm tra, còn bài toán tương đương là xác định hai biểu diễn có cùng ngữ nghĩa hay không.

## 13. Quy trình đánh giá một bộ phép toán

Khi được hỏi một tập phép toán có đầy đủ hàm hay không, hãy làm theo trình tự:

1. **Liệt kê các phép toán và hằng được phép:** xác định arity, có cho dùng `0`, `1` hay không.
2. **Thử dựng bộ cơ bản:** tìm cách biểu diễn `NOT`, `AND`, `OR` từ các phép toán đã cho.
3. **Dùng DNF/CNF:** nếu có đủ ba phép toán cơ bản, tính đầy đủ được chứng minh.
4. **Nếu chưa dựng được:** tìm một tính chất đóng mà mọi phép toán trong tập đều giữ, nhưng có hàm Boolean không giữ tính chất đó.
5. **Áp dụng tiêu chuẩn Post:** kiểm tra năm lớp `T₀`, `T₁`, `M`, `S`, `L` nếu cần một tiêu chuẩn tổng quát.
6. **Tách khả năng biểu diễn khỏi chi phí:** kết luận đầy đủ hàm không có nghĩa cách hiện thực là tối ưu.

Một cách chứng minh không đầy đủ hàm thường ngắn hơn: chỉ cần chỉ ra mọi biểu thức trong tập bị giới hạn bởi một tính chất và nêu một hàm không có tính chất đó.

## 14. Những lỗi thường gặp

**Cho rằng có nhiều phép toán thì chắc chắn đầy đủ hàm.** Số lượng phép toán không quyết định tính đầy đủ; điều quan trọng là khả năng biểu diễn các hàm khác nhau.

**Nhầm đầy đủ hàm với có thể tính một vài phép phổ biến.** Một bộ phép toán phải biểu diễn được mọi hàm Boolean hữu hạn, không chỉ AND, OR hoặc XOR.

**Quên hằng Boolean trong một bộ cơ sở.** `{IMPLIES, FALSE}` đầy đủ hàm, nhưng kết luận đó dùng hằng FALSE. Nếu ngữ cảnh không cho phép hằng, phải kiểm tra lại.

**Cho rằng AND và OR đủ vì có thể kết hợp tùy ý.** Mọi biểu thức chỉ dùng AND/OR vẫn đơn điệu; chúng không thể biểu diễn NOT.

**Nhầm NAND với AND.** NAND là phủ định của AND. Chính lớp phủ định làm NAND có khả năng biểu diễn rộng hơn AND.

**Hiểu tính đầy đủ hàm là hiệu quả phần cứng.** Đầy đủ hàm chỉ nói về khả năng biểu diễn; số cổng, độ sâu, độ trễ và năng lượng là các tiêu chí tối ưu khác.

**Áp dụng Post thiếu một trong năm lớp.** Muốn kết luận đầy đủ hàm, phải chứng minh tập không nằm trọn trong từng lớp `T₀`, `T₁`, `M`, `S`, `L`.

## 15. Tự kiểm tra

1. Tập phép toán đầy đủ hàm có nghĩa là gì?
2. Vì sao `{AND, OR, NOT}` biểu diễn được mọi hàm Boolean?
3. Hãy biểu diễn `NOT x`, `x AND y` và `x OR y` chỉ bằng NAND.
4. Hãy biểu diễn `AND` chỉ bằng NOR.
5. Vì sao `{AND, OR}` không đầy đủ hàm?
6. Tập `{XOR, NOT}` bị giới hạn bởi lớp hàm nào trong tiêu chuẩn Post?
7. Liệt kê năm lớp trong tiêu chuẩn Post.
8. Vì sao `{IMPLIES, FALSE}` đầy đủ hàm?
9. Một tập đầy đủ hàm có đảm bảo mạch tạo ra là tối ưu không?
10. Vì sao NAND được gọi là cổng logic phổ dụng?

**Gợi ý trả lời:**

1. Có thể tạo mọi hàm Boolean hữu hạn bằng cách kết hợp các phép toán trong tập.
2. Mọi hàm có thể biểu diễn bằng DNF hoặc CNF, chỉ dùng AND, OR, NOT và hằng.
3. `NOT x = NAND(x,x)`; `AND(x,y)=NAND(NAND(x,y),NAND(x,y))`; `OR(x,y)=NAND(NAND(x,x),NAND(y,y))`.
4. `AND(x,y)=NOR(NOR(x,x),NOR(y,y))`.
5. AND và OR đều đơn điệu, nên mọi biểu thức tạo được đều đơn điệu; NOT không đơn điệu.
6. Lớp affine `L`; XOR và NOT đều có dạng affine.
7. Bảo toàn 0 (`T₀`), bảo toàn 1 (`T₁`), đơn điệu (`M`), tự đối ngẫu (`S`) và affine (`L`).
8. `NOT x = x → FALSE`; sau đó dùng kéo theo và phủ định để tạo OR, rồi tạo AND bằng De Morgan.
9. Không. Tính đầy đủ chỉ bảo đảm khả năng biểu diễn; tối ưu cổng, độ sâu và năng lượng là vấn đề riêng.
10. Vì chỉ dùng NAND vẫn có thể dựng NOT, AND, OR và từ đó biểu diễn mọi hàm Boolean.

## Kết luận

Một tập phép toán Boolean đầy đủ hàm có thể biểu diễn mọi hàm Boolean có số đầu vào hữu hạn. DNF và CNF chứng minh rằng `AND`, `OR`, `NOT` là một bộ cơ sở đầy đủ; các đẳng thức De Morgan cho thấy NAND hoặc NOR riêng lẻ cũng đủ. Ngược lại, những bộ chỉ tạo ra hàm đơn điệu hoặc affine sẽ không đầy đủ hàm. Tiêu chuẩn Post phân loại giới hạn biểu diễn qua năm lớp bảo toàn 0, bảo toàn 1, đơn điệu, tự đối ngẫu và affine. Trong khoa học máy tính, tính đầy đủ hàm hỗ trợ thiết kế mạch, chuẩn hóa biểu thức và xây dựng ngôn ngữ logic, nhưng cần được phân biệt với hiệu quả của cách hiện thực.
