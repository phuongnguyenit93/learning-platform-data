# Quy nạp theo độ dài chuỗi và kích thước cây

Trong chương **Quy nạp và bất biến**, bài học này trình bày cách dùng quy nạp toán học để chứng minh tính chất của chuỗi hữu hạn và cây hữu hạn. Với chuỗi, đại lượng đo tự nhiên là độ dài ký tự; với cây, ta thường dùng số nút hoặc cấu trúc các cây con. Khi xây dựng chứng minh, cần xác định trường hợp cơ sở, cách tạo ra đối tượng lớn hơn và giả thiết quy nạp áp dụng cho những đối tượng nhỏ hơn.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Quy nạp trên chuỗi và cây là nền tảng để chứng minh thuật toán đệ quy, xử lý cấu trúc dữ liệu, phân tích cú pháp và xác minh tính đúng đắn của các phép biến đổi cấu trúc.

Sau bài học, người học có thể:

- Mô tả chuỗi hữu hạn bằng bảng chữ cái, ký hiệu rỗng, phép nối và độ dài.
- Chọn cơ sở quy nạp và bước quy nạp phù hợp với cách xây dựng chuỗi.
- Chứng minh tính chất về độ dài, phép nối và phép đảo chuỗi.
- Mô tả cây hữu hạn bằng cấu trúc nút và cây con, đồng thời xác định kích thước của cây.
- Dùng quy nạp cấu trúc hoặc quy nạp mạnh theo kích thước cây để chứng minh tính chất.
- Chứng minh một số đẳng thức đếm trên cây, chẳng hạn quan hệ giữa số lá và số nút trong cây nhị phân đầy đủ.
- Liên hệ giả thiết quy nạp với tính đúng đắn của hàm đệ quy và thuật toán xử lý cấu trúc dữ liệu.

## 1. Quy nạp toán học và lựa chọn đại lượng quy nạp

Quy nạp toán học là phương pháp chứng minh một mệnh đề đúng cho mọi đối tượng được sắp theo một thứ tự hoặc được xây dựng từ những đối tượng nhỏ hơn. Một chứng minh quy nạp cơ bản có hai phần:

1. **Cơ sở quy nạp:** chứng minh mệnh đề đúng với đối tượng nhỏ nhất hoặc trường hợp khởi đầu.
2. **Bước quy nạp:** giả sử mệnh đề đúng cho một đối tượng đang xét, rồi chứng minh nó đúng cho đối tượng kế tiếp được tạo ra theo quy tắc xây dựng.

Với số tự nhiên, ta thường dùng `P(0)` và `P(n) → P(n+1)`. Với chuỗi và cây, đối tượng không chỉ là một số; ta cần mô tả cách cấu trúc được tạo ra. Có hai cách nhìn liên quan:

- **Quy nạp theo độ đo:** dùng độ dài chuỗi hoặc kích thước cây làm số đo tự nhiên. Khi mở rộng đối tượng, độ đo tăng.
- **Quy nạp cấu trúc:** chứng minh tính chất cho các cấu trúc cơ sở, rồi chứng minh phép dựng cấu trúc bảo toàn tính chất.

Quy nạp cấu trúc thường tự nhiên hơn khi định nghĩa dữ liệu mang tính đệ quy. Quy nạp mạnh theo kích thước hữu ích khi một đối tượng được tạo từ nhiều thành phần nhỏ hơn với kích thước không nhất thiết chỉ giảm đúng một đơn vị.

## 2. Chuỗi hữu hạn và độ dài

Cho `Σ` là một **bảng chữ cái**, tức một tập các ký hiệu. Một **chuỗi hữu hạn** trên `Σ` là một dãy hữu hạn các ký hiệu thuộc `Σ`.

Các khái niệm cơ bản:

- `ε` là chuỗi rỗng, không chứa ký hiệu nào.
- Nếu `w` là một chuỗi và `a ∈ Σ`, thì `wa` là chuỗi nhận được bằng cách nối ký hiệu `a` vào cuối `w`.
- `Σ*` là tập tất cả chuỗi hữu hạn trên `Σ`, bao gồm cả `ε`.
- `|w|` là độ dài của chuỗi `w`, tức số ký hiệu trong chuỗi.

Độ dài được xác định đệ quy:

\[
|\varepsilon|=0,
\qquad
|wa|=|w|+1.
\]

Ví dụ, với `Σ = {a,b}`, chuỗi `abba` có độ dài 4; chuỗi rỗng `ε` có độ dài 0.

Phép nối hai chuỗi `u` và `v`, ký hiệu `uv`, là chuỗi thu được bằng cách đặt `v` ngay sau `u`. Phép nối có thể được định nghĩa đệ quy theo chuỗi thứ hai:

\[
u\varepsilon=u,
\qquad
u(va)=(uv)a.
\]

Định nghĩa này cho phép chứng minh các tính chất của phép nối bằng quy nạp theo độ dài `v`.

## 3. Nguyên lý quy nạp theo độ dài chuỗi

Muốn chứng minh một tính chất `P(w)` đúng với mọi chuỗi hữu hạn `w ∈ Σ*`, ta dùng nguyên lý:

1. **Cơ sở:** chứng minh `P(ε)` đúng.
2. **Bước quy nạp:** lấy một chuỗi `w` tùy ý và một ký hiệu `a ∈ Σ`; giả sử `P(w)` đúng, rồi chứng minh `P(wa)` đúng.

Khi hoàn thành hai phần, `P(w)` đúng với mọi chuỗi hữu hạn trên `Σ`.

Lý do là mọi chuỗi hữu hạn đều có thể được tạo từ `ε` bằng cách nối lần lượt từng ký hiệu ở cuối. Cơ sở xác lập tính chất cho chuỗi rỗng; bước quy nạp bảo đảm mỗi lần thêm một ký hiệu, tính chất vẫn được duy trì.

**Lưu ý về chuỗi rỗng:** không được bỏ cơ sở `ε` chỉ vì thuật toán hoặc ví dụ thường xử lý chuỗi có ít nhất một ký tự. Nếu đề bài chỉ xét chuỗi không rỗng, có thể bắt đầu từ chuỗi độ dài 1, nhưng phải chứng minh trường hợp độ dài 1 và bước mở rộng phù hợp.

## 4. Ví dụ 1: độ dài phép nối bằng tổng độ dài

Ta chứng minh với mọi chuỗi `u,v ∈ Σ*`:

\[
|uv|=|u|+|v|.
\]

Chọn `u` cố định tùy ý và quy nạp theo `v`.

**Cơ sở:** nếu `v=ε`, theo định nghĩa phép nối và độ dài:

\[
|u\varepsilon|=|u|=|u|+0=|u|+|\varepsilon|.
\]

Vậy mệnh đề đúng khi `v` rỗng.

**Bước quy nạp:** giả sử với một chuỗi `v` bất kỳ ta đã có:

\[
|uv|=|u|+|v|.
\]

Lấy một ký hiệu `a ∈ Σ`. Theo định nghĩa nối chuỗi:

\[
\begin{aligned}
|u(va)|
  &= |(uv)a| \\
  &= |uv|+1 \\
  &= |u|+|v|+1 \\
  &= |u|+|va|.
\end{aligned}
\]

Vậy mệnh đề đúng cho `va`. Theo quy nạp theo độ dài chuỗi thứ hai, ta có:

\[
\boxed{\forall u,v\in\Sigma^*,\quad |uv|=|u|+|v|.}
\]

Trong chứng minh, `u` được giữ cố định nhưng tùy ý. Vì không dùng tính chất đặc biệt nào của `u`, kết quả đúng với mọi `u`.

## 5. Ví dụ 2: phép đảo chuỗi bảo toàn độ dài

Định nghĩa phép đảo `rev(w)` như sau:

\[
rev(\varepsilon)=\varepsilon,
\qquad
rev(wa)=a\,rev(w).
\]

Nói cách khác, đảo chuỗi bằng cách đưa ký hiệu cuối lên đầu rồi đảo phần còn lại.

Ta chứng minh:

\[
|rev(w)|=|w|
\]

với mọi `w ∈ Σ*`.

**Cơ sở:** với `w=ε`:

\[
|rev(\varepsilon)|=|\varepsilon|=0.
\]

**Bước quy nạp:** giả sử `|rev(w)|=|w|`. Với `a ∈ Σ`, theo định nghĩa phép đảo và độ dài phép nối:

\[
\begin{aligned}
|rev(wa)|
  &= |a\,rev(w)| \\
  &= 1+|rev(w)| \\
  &= 1+|w| \\
  &= |wa|.
\end{aligned}
\]

Vậy tính chất được bảo toàn khi nối thêm một ký hiệu. Suy ra độ dài chuỗi không đổi qua phép đảo.

Ví dụ, `rev(abcde)=edcba`; cả hai chuỗi có độ dài 5. Chứng minh cho thấy kết quả đúng với mọi chuỗi, không chỉ ví dụ cụ thể này.

## 6. Ví dụ 3: tính kết hợp của phép nối chuỗi

Phép nối chuỗi có tính kết hợp:

\[
(uv)w=u(vw)
\]

với mọi chuỗi `u,v,w`. Để chứng minh, cố định `u` và `v`, rồi quy nạp theo `w`.

**Cơ sở:** với `w=ε`:

\[
(uv)\varepsilon=uv=u(v\varepsilon).
\]

**Bước quy nạp:** giả sử `(uv)w=u(vw)`. Với ký hiệu `a ∈ Σ`:

\[
\begin{aligned}
(uv)(wa)
  &= ((uv)w)a \\
  &= (u(vw))a \\
  &= u((vw)a) \\
  &= u(v(wa)).
\end{aligned}
\]

Các đẳng thức dùng định nghĩa phép nối đệ quy và giả thiết quy nạp. Vậy phép nối có tính kết hợp.

Tính kết hợp cho phép viết `uvw` mà không cần chỉ rõ đặt ngoặc ở đâu. Tuy nhiên, không nên nhầm tính kết hợp với tính giao hoán: nói chung `uv` khác `vu`. Ví dụ `ab` khác `ba`.

## 7. Cây hữu hạn và kích thước cây

Một **cây có gốc** là cấu trúc gồm một nút gốc và các cây con gắn với nút đó. Trong bài học này, ta xét cây hữu hạn, có thứ tự và các nút con được xác định rõ.

Để minh họa quy nạp trên cây nhị phân đầy đủ, dùng định nghĩa đệ quy:

- `Leaf` là một cây chỉ có một nút lá.
- Nếu `L` và `R` là hai cây nhị phân đầy đủ, thì `Branch(L,R)` là cây có một nút gốc với hai cây con trái `L` và phải `R`.

Mỗi cây được tạo ra bằng một số hữu hạn lần áp dụng hai quy tắc này. Kích thước `size(T)` là số nút trong cây:

\[
size(Leaf)=1,
\]

\[
size(Branch(L,R))=1+size(L)+size(R).
\]

Với một cây `T`, các cây con của nó nhỏ hơn `T` theo kích thước vì:

\[
size(L)<size(T),\qquad size(R)<size(T).
\]

Điều kiện giảm nghiêm ngặt này là cơ sở để áp dụng quy nạp mạnh theo kích thước cây.

## 8. Quy nạp cấu trúc trên cây

Với cây nhị phân đầy đủ được định nghĩa ở trên, để chứng minh tính chất `P(T)` đúng cho mọi cây, ta thực hiện:

1. **Cơ sở:** chứng minh `P(Leaf)` đúng.
2. **Bước cấu trúc:** giả sử `P(L)` và `P(R)` đúng cho hai cây bất kỳ; chứng minh `P(Branch(L,R))` đúng.

Khi hai phần hoàn tất, `P(T)` đúng với mọi cây nhị phân đầy đủ hữu hạn.

Đây là quy nạp cấu trúc vì bước quy nạp dựa trực tiếp vào các quy tắc tạo cây. Giả thiết quy nạp được áp dụng cho cả hai cây con, không chỉ một cây con.

### 8.1. Quy nạp mạnh theo kích thước cây

Có thể phát biểu cùng ý tưởng theo kích thước `n`. Đặt `P(n)` là mệnh đề “mọi cây nhị phân đầy đủ có đúng `n` nút đều thỏa tính chất cần chứng minh”. Ta dùng quy nạp mạnh:

- Cơ sở: kiểm tra mọi cây có kích thước nhỏ nhất, ở đây là `n=1`.
- Bước quy nạp: giả sử `P(k)` đúng với mọi `k<n`; xét cây `T` có `n` nút. Nếu `T` là lá, xử lý bằng cơ sở. Nếu `T=Branch(L,R)`, cả hai cây con đều có kích thước nhỏ hơn `n`, nên dùng giả thiết quy nạp để suy ra tính chất cho `L` và `R`, rồi chứng minh cho `T`.

Quy nạp mạnh phù hợp vì kích thước hai cây con có thể khác nhau và không nhất thiết bằng `n-1`. Chỉ giả sử tính chất đúng cho kích thước `n-1` thường không đủ để xử lý cả hai cây con.

## 9. Ví dụ 4: số lá và số nút trong cây nhị phân đầy đủ

Với cây nhị phân đầy đủ `T`, gọi:

- `L(T)` là số nút lá.
- `I(T)` là số nút trong (nút có đúng hai cây con).

Ta chứng minh:

\[
\boxed{L(T)=I(T)+1.}
\]

**Cơ sở:** nếu `T=Leaf`, cây có một lá và không có nút trong:

\[
L(T)=1,\qquad I(T)=0.
\]

Do đó `L(T)=I(T)+1`.

**Bước cấu trúc:** giả sử tính chất đúng cho hai cây con `A` và `B`:

\[
L(A)=I(A)+1,
\qquad
L(B)=I(B)+1.
\]

Xét cây `T=Branch(A,B)`. Gốc là một nút trong, nên:

\[
L(T)=L(A)+L(B),
\]

\[
I(T)=1+I(A)+I(B).
\]

Thay giả thiết quy nạp:

\[
\begin{aligned}
L(T)
  &= L(A)+L(B) \\
  &= (I(A)+1)+(I(B)+1) \\
  &= I(A)+I(B)+2 \\
  &= I(T)+1.
\end{aligned}
\]

Vậy tính chất được bảo toàn khi ghép hai cây con thành cây mới. Theo quy nạp cấu trúc, mọi cây nhị phân đầy đủ hữu hạn đều có số lá nhiều hơn số nút trong đúng một nút.

Ví dụ, cây chỉ có một gốc là lá có `L=1`, `I=0`. Cây có gốc trong và hai lá con có `L=2`, `I=1`. Cây có gốc trong, cây con trái là lá, cây con phải có một nút trong và hai lá có `L=3`, `I=2`. Các trường hợp đều thỏa công thức.

## 10. Ví dụ 5: số cạnh của cây hữu hạn bằng số nút trừ một

Ta có thể mở rộng ý tưởng sang cây có gốc hữu hạn với số lượng con bất kỳ. Định nghĩa cây gồm một nút gốc và một danh sách hữu hạn các cây con `T₁,...,Tₖ`. Trường hợp `k=0` là lá.

Gọi `V(T)` là số nút và `E(T)` là số cạnh. Khi gắn các cây con vào gốc:

\[
V(T)=1+\sum_{i=1}^{k}V(T_i),
\]

\[
E(T)=k+\sum_{i=1}^{k}E(T_i).
\]

Số `k` trong công thức cạnh là các cạnh nối gốc với gốc của từng cây con.

Ta chứng minh `E(T)=V(T)-1` bằng quy nạp cấu trúc.

**Cơ sở:** cây chỉ có gốc, `k=0`. Khi đó `V(T)=1`, `E(T)=0`, nên `E(T)=V(T)-1`.

**Bước quy nạp:** giả sử với mọi cây con `Tᵢ` ta có `E(Tᵢ)=V(Tᵢ)-1`. Khi đó:

\[
\begin{aligned}
E(T)
  &= k+\sum_{i=1}^{k}E(T_i) \\
  &= k+\sum_{i=1}^{k}(V(T_i)-1) \\
  &= k+\sum_{i=1}^{k}V(T_i)-k \\
  &= \sum_{i=1}^{k}V(T_i) \\
  &= V(T)-1.
\end{aligned}
\]

Vậy mọi cây hữu hạn có gốc theo định nghĩa này đều có số cạnh bằng số nút trừ một. Trường hợp `k=0` cũng được bao phủ vì tổng rỗng bằng 0.

## 11. Độ đo quy nạp, cây con và hàm đệ quy

Một chứng minh quy nạp cho thuật toán đệ quy thường phản chiếu cấu trúc của chương trình:

| Thành phần trong chứng minh | Thành phần trong hàm đệ quy |
|---|---|
| Cơ sở quy nạp | Trường hợp dừng |
| Đối tượng nhỏ hơn | Đầu vào con hoặc cây con |
| Giả thiết quy nạp | Kết quả đệ quy đúng với đầu vào nhỏ hơn |
| Bước quy nạp | Kết hợp kết quả con để tạo kết quả cho đầu vào hiện tại |
| Độ đo giảm nghiêm ngặt | Bảo đảm đệ quy tiến về trường hợp dừng |

Ví dụ, hàm đếm số nút của cây nhị phân đầy đủ có thể viết:

```text
size(Leaf) = 1
size(Branch(left, right)) =
    1 + size(left) + size(right)
```

Để chứng minh hàm trả về đúng số nút, ta dùng quy nạp cấu trúc: trường hợp lá trả về 1; trường hợp nút trong cộng 1 với kết quả đúng của hai cây con. Cấu trúc chứng minh khớp với cấu trúc định nghĩa và cách triển khai hàm.

Với thuật toán đệ quy trên chuỗi, độ dài chuỗi thường là độ đo giảm. Ví dụ, một hàm xử lý `w` bằng cách xử lý `w` bỏ ký tự cuối cần bảo đảm chuỗi con có độ dài `|w|-1`, và trường hợp `ε` phải được xử lý riêng.

## 12. Chọn quy nạp theo độ dài, kích thước hay chiều cao?

Đại lượng quy nạp cần phù hợp với cách đối tượng được thu nhỏ hoặc mở rộng.

| Đối tượng hoặc thuật toán | Độ đo thường dùng | Lý do |
|---|---|---|
| Chuỗi hữu hạn | Độ dài `|w|` | Bỏ hoặc thêm một ký hiệu làm độ dài giảm hoặc tăng một |
| Danh sách liên kết | Số nút | Phần đuôi có ít nút hơn danh sách ban đầu |
| Cây đệ quy | Số nút hoặc chiều cao | Cây con có kích thước và chiều cao nhỏ hơn cây cha |
| Cấu trúc biểu thức | Số nút cú pháp | Biểu thức con nhỏ hơn biểu thức chứa nó |
| Thuật toán chia để trị | Kích thước đầu vào | Các bài toán con có kích thước nhỏ hơn đầu vào hiện tại |

Không phải mọi phép đệ quy đều giảm đúng một đơn vị. Nếu kích thước con có thể giảm nhiều mức khác nhau, quy nạp mạnh thường là lựa chọn tự nhiên. Nếu cấu trúc được tạo từ các constructor, quy nạp cấu trúc giúp bám sát định nghĩa dữ liệu.

Chiều cao cây cũng có thể dùng làm độ đo, nhưng phải xác định rõ quy ước chiều cao của cây lá, chẳng hạn chiều cao bằng 0 nếu đo số cạnh trên đường đi dài nhất từ gốc đến lá, hoặc bằng 1 nếu đo số nút trên đường đi đó. Không được trộn hai quy ước trong cùng một chứng minh.

## 13. Những lỗi thường gặp khi quy nạp trên chuỗi và cây

| Lỗi | Vì sao không hợp lệ? | Cách khắc phục |
|---|---|---|
| Bỏ qua chuỗi rỗng | Chưa xử lý đối tượng cơ sở của `Σ*` | Chứng minh `P(ε)` hoặc nêu rõ miền chỉ gồm chuỗi không rỗng |
| Bước quy nạp không áp dụng cho mọi ký hiệu | Chỉ chứng minh được một kiểu mở rộng | Lấy `a ∈ Σ` tùy ý |
| Dùng giả thiết quy nạp cho chính đối tượng đang chứng minh | Lập luận vòng tròn | Chỉ dùng giả thiết cho chuỗi ngắn hơn hoặc cây con nhỏ hơn |
| Với cây, chỉ xét một cây con | Bỏ sót cấu trúc còn lại | Dùng giả thiết quy nạp cho tất cả cây con |
| Dùng quy nạp yếu theo `n-1` khi cây con có kích thước bất kỳ nhỏ hơn `n` | Không có giả thiết cho một số kích thước con | Dùng quy nạp mạnh hoặc quy nạp cấu trúc |
| Nhầm cây nhị phân với cây nhị phân đầy đủ | Có thể áp dụng sai công thức đếm lá và nút trong | Nêu rõ mỗi nút trong có đúng hai con hay có thể thiếu con |
| Không chứng minh độ đo giảm | Không bảo đảm đệ quy kết thúc hoặc giả thiết quy nạp áp dụng được | Chỉ ra kích thước mỗi thành phần con nhỏ hơn đối tượng cha |
| Chỉ kiểm tra vài cấu trúc mẫu | Ví dụ không chứng minh cho mọi chuỗi hoặc cây | Hoàn thành cơ sở và bước quy nạp tổng quát |

Một chứng minh quy nạp tốt phải cho thấy mọi đối tượng trong phạm vi đã nêu đều được tạo từ các trường hợp cơ sở bằng những quy tắc đã xét. Nếu định nghĩa cấu trúc còn một constructor khác, bước quy nạp phải bao phủ constructor đó.

## 14. Quy trình xây dựng chứng minh quy nạp

Khi cần chứng minh một tính chất của chuỗi hoặc cây, có thể làm theo các bước:

1. **Viết rõ miền đối tượng:** mọi chuỗi trên bảng chữ cái nào, hay mọi cây theo định nghĩa nào.
2. **Phát biểu tính chất:** viết `P(w)` hoặc `P(T)` với các biến và đại lượng được giải thích.
3. **Chọn độ đo hoặc cấu trúc:** độ dài chuỗi, kích thước cây, chiều cao hoặc các constructor.
4. **Xác định trường hợp cơ sở:** chuỗi rỗng, cây lá hoặc cấu trúc nhỏ nhất theo định nghĩa.
5. **Viết giả thiết quy nạp:** nêu chính xác tính chất được giả sử đúng cho chuỗi/cây nào.
6. **Chứng minh bước mở rộng:** dùng định nghĩa đệ quy và giả thiết quy nạp để suy ra tính chất cho đối tượng mới.
7. **Kết luận đúng phạm vi:** chỉ kết luận cho loại chuỗi/cây và miền đã được bao phủ bởi chứng minh.

Trước khi hoàn tất, hãy kiểm tra:

- Cơ sở có bao phủ mọi dạng cấu trúc nhỏ nhất không?
- Mỗi constructor có bước quy nạp tương ứng không?
- Các thành phần con có thực sự nhỏ hơn đối tượng hiện tại không?
- Giả thiết quy nạp có đủ mạnh cho tất cả thành phần con không?
- Các đẳng thức đếm có tính cả nút gốc và các cạnh nối cây con không?
- Kết luận có dựa trên định nghĩa chính xác của cây (nhị phân, nhị phân đầy đủ hay cây nhiều nhánh) không?

## 15. Ghi nhớ

- Chuỗi hữu hạn được tạo từ chuỗi rỗng bằng cách nối thêm từng ký hiệu; quy nạp theo độ dài dùng `ε` làm cơ sở.
- Khi chứng minh trên chuỗi, bước quy nạp phải xét ký hiệu mới tùy ý trong bảng chữ cái.
- Cây hữu hạn được xây từ các trường hợp cơ sở và constructor; quy nạp cấu trúc bám sát cách xây dựng này.
- Với cây có nhiều cây con, cần giả thiết quy nạp cho tất cả cây con; quy nạp mạnh theo kích thước xử lý trường hợp kích thước con giảm không đều.
- Công thức `L=I+1` chỉ áp dụng cho cây nhị phân đầy đủ hữu hạn theo định nghĩa mỗi nút trong có đúng hai con.
- Chứng minh tính đúng đắn của hàm đệ quy thường phản chiếu cơ sở và bước quy nạp của cấu trúc dữ liệu.
- Luôn xác định rõ miền, độ đo, trường hợp cơ sở và quy tắc mở rộng trước khi bắt đầu chứng minh.
