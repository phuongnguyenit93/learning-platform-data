# Các phép toán trên biến cố và quan hệ với tập hợp

Trong xác suất, một biến cố là tập hợp các kết quả có thể xảy ra của phép thử ngẫu nhiên. Vì vậy, các phép toán trên biến cố chính là những phép toán trên tập hợp: hợp biểu diễn “A hoặc B”, giao biểu diễn “A và B”, phần bù biểu diễn “không A”, còn hiệu biểu diễn “A xảy ra nhưng B không xảy ra”.

Việc chuyển câu mô tả bằng lời thành phép toán tập hợp giúp tính xác suất chính xác, tránh đếm trùng và nhận ra quan hệ giữa các biến cố. Bài học thuộc chương **Xác suất cơ sở** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, nơi logic, tập hợp và cấu trúc toán học được dùng để mô hình hóa vấn đề. Ta sẽ bắt đầu từ không gian mẫu, xây dựng các phép toán biến cố, liên hệ chúng với xác suất và thực hành qua ví dụ.

## 1. Không gian mẫu và biến cố

Một **phép thử ngẫu nhiên** là quá trình có kết quả chưa biết trước, nhưng tập hợp các kết quả có thể xảy ra được mô tả rõ. **Không gian mẫu** ký hiệu `Ω` (đọc là Omega) là tập tất cả kết quả có thể của phép thử.

Ví dụ khi gieo một con xúc xắc:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Một **biến cố** `A` là một tập con của không gian mẫu:

\[
A\subseteq\Omega.
\]

Biến cố xảy ra khi và chỉ khi kết quả thực tế thuộc tập `A`.

Ví dụ:

- `A`: xuất hiện số chẵn, `A={2,4,6}`.
- `B`: xuất hiện số lớn hơn 3, `B={4,5,6}`.
- `C`: xuất hiện số nguyên tố, `C={2,3,5}`.

Nếu kết quả là 4 thì `A`, `B` xảy ra; `C` không xảy ra. Ta viết `4∈A`, `4∈B`, `4∉C`.

Hai biến cố đặc biệt:

- `∅`: biến cố không thể xảy ra, không chứa kết quả nào.
- `Ω`: biến cố chắc chắn xảy ra, chứa mọi kết quả có thể.

Mọi biến cố đều là tập con của `Ω`, kể cả `∅` và `Ω`.

## 2. Biến cố là tập hợp các kết quả

Mối liên hệ giữa xác suất và tập hợp có thể tóm tắt như sau:

| Khái niệm xác suất | Ngôn ngữ tập hợp | Ý nghĩa |
|---|---|---|
| Không gian mẫu | `Ω` | Tất cả kết quả có thể |
| Biến cố | `A⊆Ω` | Các kết quả làm biến cố xảy ra |
| Biến cố không thể | `∅` | Không có kết quả phù hợp |
| Biến cố chắc chắn | `Ω` | Mọi kết quả đều phù hợp |
| Kết quả thuộc biến cố | `ω∈A` | Kết quả `ω` làm `A` xảy ra |
| Hai biến cố bằng nhau | `A=B` | Chúng chứa đúng cùng các kết quả |

Hai biến cố bằng nhau nếu chúng gồm cùng các kết quả, ngay cả khi được mô tả bằng những câu khác nhau. Chẳng hạn, khi gieo xúc xắc, “ra số chẵn” và “ra số chia hết cho 2” mô tả cùng một tập `{2,4,6}`.

Trong mô hình hữu hạn, việc liệt kê tập hợp giúp nhìn thấy rõ kết quả nào làm biến cố xảy ra. Với không gian mẫu lớn hoặc liên tục, ta thường mô tả biến cố bằng điều kiện, chẳng hạn `A={x∈R: 0≤x≤1}`.

## 3. Phép hợp: biến cố “A hoặc B”

**Hợp** của hai biến cố `A` và `B`, ký hiệu `A∪B`, là tập các kết quả thuộc `A`, thuộc `B`, hoặc thuộc cả hai:

\[
\boxed{A\cup B=\{\omega\in\Omega:\omega\in A\text{ hoặc }\omega\in B\}.}
\]

Trong xác suất, `A∪B` xảy ra nếu ít nhất một trong hai biến cố xảy ra. Từ “hoặc” ở đây là **hoặc bao hàm**: cả A và B cùng xảy ra vẫn được tính.

Ví dụ với xúc xắc:

\[
A=\{2,4,6\},\qquad B=\{4,5,6\}.
\]

Khi đó:

\[
A\cup B=\{2,4,5,6\}.
\]

Kết quả 4 và 6 thuộc cả hai biến cố nhưng chỉ xuất hiện một lần trong tập hợp hợp.

### Hợp của nhiều biến cố

Với các biến cố `A₁,...,Aₙ`:

\[
\bigcup_{i=1}^{n}A_i
\]

là biến cố có ít nhất một trong các biến cố `Aᵢ` xảy ra. Hợp của một họ biến cố có thể mở rộng đến vô hạn, nhưng ở phần này ta chủ yếu xét họ hữu hạn.

## 4. Phép giao: biến cố “A và B”

**Giao** của hai biến cố `A` và `B`, ký hiệu `A∩B`, là tập các kết quả đồng thời thuộc cả `A` lẫn `B`:

\[
\boxed{A\cap B=\{\omega\in\Omega:\omega\in A\text{ và }\omega\in B\}.}
\]

Trong xác suất, `A∩B` xảy ra khi cả hai biến cố đều xảy ra.

Với hai biến cố ở ví dụ xúc xắc:

\[
A=\{2,4,6\},\qquad B=\{4,5,6\},
\]

ta có:

\[
A\cap B=\{4,6\}.
\]

### Giao của nhiều biến cố

\[
\bigcap_{i=1}^{n}A_i
\]

là biến cố mà tất cả `A₁,...,Aₙ` cùng xảy ra. Ví dụ, nếu `A` là “số chẵn”, `B` là “lớn hơn 3” và `C` là “nguyên tố”, thì:

\[
A\cap B\cap C=\{\omega\in\Omega:\omega\text{ thỏa cả ba điều kiện}\}.
\]

Với xúc xắc sáu mặt, giao này bằng `∅` vì không có số nào vừa chẵn, vừa lớn hơn 3, vừa là số nguyên tố.

## 5. Phần bù: biến cố “không A”

**Phần bù** của biến cố `A`, ký hiệu `Aᶜ` hoặc `\overline A`, là tập tất cả kết quả trong không gian mẫu không thuộc `A`:

\[
\boxed{A^c=\Omega\setminus A.}
\]

Trong xác suất, `Aᶜ` xảy ra khi `A` không xảy ra.

Ví dụ, nếu `A={2,4,6}` là biến cố ra số chẵn khi gieo xúc xắc, thì:

\[
A^c=\{1,3,5\}.
\]

Hai đẳng thức quan trọng:

\[
\boxed{A\cup A^c=\Omega,\qquad A\cap A^c=\varnothing.}
\]

Mỗi kết quả trong `Ω` hoặc thuộc `A`, hoặc không thuộc `A`; không thể đồng thời thuộc cả hai.

## 6. Hiệu hai biến cố: “A nhưng không B”

**Hiệu** của `A` và `B`, ký hiệu `A\setminus B` hoặc `A-B`, là tập kết quả thuộc `A` nhưng không thuộc `B`:

\[
\boxed{A\setminus B=A\cap B^c.}
\]

Ví dụ:

\[
A=\{2,4,6\},\qquad B=\{4,5,6\},
\]

thì:

\[
A\setminus B=\{2\}.
\]

Đây là biến cố “ra số chẵn nhưng không lớn hơn 3”.

Thứ tự trong phép hiệu có ý nghĩa:

\[
A\setminus B\ne B\setminus A
\]

trong trường hợp tổng quát. Với ví dụ trên, `B\setminus A={5}`.

## 7. Hiệu đối xứng: đúng một trong hai biến cố

**Hiệu đối xứng** của hai tập, ký hiệu `A△B`, gồm các kết quả thuộc đúng một trong hai tập:

\[
\boxed{A\triangle B=(A\setminus B)\cup(B\setminus A).}
\]

Tương đương:

\[
A\triangle B=(A\cup B)\setminus(A\cap B).
\]

Trong xác suất, đây là biến cố “chỉ A xảy ra hoặc chỉ B xảy ra”, nhưng không phải cả hai cùng xảy ra.

Với ví dụ xúc xắc:

\[
A\triangle B=\{2,5\}.
\]

Kết quả 2 chỉ thuộc A; kết quả 5 chỉ thuộc B; kết quả 4 và 6 thuộc cả hai nên bị loại.

## 8. Quan hệ bao hàm giữa các biến cố

Ta nói `A` là tập con của `B`, viết `A⊆B`, nếu mọi kết quả thuộc `A` cũng thuộc `B`:

\[
\boxed{A\subseteq B\iff
\forall\omega\in\Omega,\;\omega\in A\Rightarrow\omega\in B.}
\]

Trong xác suất, `A⊆B` có nghĩa là **nếu A xảy ra thì B chắc chắn xảy ra**. Ta cũng nói A kéo theo B.

Ví dụ khi gieo xúc xắc:

\[
A=\{6\},\qquad B=\{2,4,6\}.
\]

Ta có `A⊆B`: nếu kết quả là 6 thì chắc chắn kết quả là số chẵn.

Hai tập bằng nhau khi và chỉ khi chúng bao hàm lẫn nhau:

\[
\boxed{A=B\iff(A\subseteq B\text{ và }B\subseteq A).}
\]

Nếu `A⊆B`, thì:

\[
A\cap B=A,\qquad A\cup B=B.
\]

Đây là các phép kiểm tra hữu ích khi chứng minh quan hệ giữa biến cố.

## 9. Hai biến cố xung khắc

Hai biến cố `A` và `B` **xung khắc** (*mutually exclusive* hoặc *disjoint*) nếu chúng không thể cùng xảy ra:

\[
\boxed{A\cap B=\varnothing.}
\]

Ví dụ trong một lần gieo xúc xắc:

- `A`: ra số chẵn, `{2,4,6}`.
- `B`: ra số lẻ, `{1,3,5}`.

Hai biến cố này xung khắc vì không có kết quả nào vừa chẵn vừa lẻ.

Xung khắc không có nghĩa là hai biến cố là phần bù của nhau. Hai biến cố là phần bù khi:

\[
B=A^c,
\]

tức là vừa xung khắc vừa có hợp bằng toàn bộ không gian mẫu. Chẳng hạn, “ra số 1” và “ra số 2” xung khắc nhưng không phải hai biến cố phần bù, vì các kết quả 3, 4, 5, 6 không thuộc biến cố nào.

## 10. Các phép toán và logic mệnh đề

Mỗi kết quả `ω` xác định một giá trị đúng/sai cho biến cố `A`: đúng nếu `ω∈A`, sai nếu `ω∉A`. Vì vậy, các phép toán biến cố tương ứng với các phép toán logic.

| Phép toán tập hợp | Phép toán logic | Cách đọc |
|---|---|---|
| `A∪B` | `A OR B` | A hoặc B |
| `A∩B` | `A AND B` | A và B |
| `Aᶜ` | `NOT A` | Không A |
| `A\B` | `A AND NOT B` | A nhưng không B |
| `A△B` | XOR | Đúng một trong A, B |
| `A⊆B` | `A ⇒ B` | A kéo theo B |
| `A∩B=∅` | `NOT(A AND B)` | A và B không thể cùng xảy ra |

### Bảng chân trị cho hợp, giao và hiệu đối xứng

| A | B | `A∪B` | `A∩B` | `A△B` |
|---:|---:|---:|---:|---:|
| Sai | Sai | Sai | Sai | Sai |
| Sai | Đúng | Đúng | Sai | Đúng |
| Đúng | Sai | Đúng | Sai | Đúng |
| Đúng | Đúng | Đúng | Đúng | Sai |

Bảng này xét trạng thái của hai mệnh đề tại một kết quả cụ thể. Các phép toán trên biến cố áp dụng đồng thời cho mọi kết quả trong `Ω`.

## 11. Các đẳng thức đại số tập hợp

Các phép toán trên biến cố tuân theo những quy luật đại số của tập hợp. Ta có thể dùng chúng để biến đổi biểu thức mà không cần liệt kê từng kết quả.

### Giao hoán

\[
A\cup B=B\cup A,
\qquad
A\cap B=B\cap A.
\]

### Kết hợp

\[
(A\cup B)\cup C=A\cup(B\cup C),
\]

\[
(A\cap B)\cap C=A\cap(B\cap C).
\]

### Phân phối

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C),
\]

\[
A\cup(B\cap C)=(A\cup B)\cap(A\cup C).
\]

### Lũy đẳng

\[
A\cup A=A,\qquad A\cap A=A.
\]

### Đồng nhất và hấp thụ

\[
A\cup\varnothing=A,\qquad A\cap\Omega=A,
\]

\[
A\cup\Omega=\Omega,\qquad A\cap\varnothing=\varnothing.
\]

### Bù kép và luật bù

\[
(A^c)^c=A,
\]

\[
A\cup A^c=\Omega,\qquad A\cap A^c=\varnothing.
\]

### Luật hấp thụ

\[
A\cup(A\cap B)=A,
\]

\[
A\cap(A\cup B)=A.
\]

Các đẳng thức trên cũng đúng với biến cố vì biến cố là tập hợp con của không gian mẫu.

## 12. Định luật De Morgan

Định luật De Morgan mô tả quan hệ giữa phép bù với hợp và giao:

\[
\boxed{(A\cup B)^c=A^c\cap B^c,}
\]

\[
\boxed{(A\cap B)^c=A^c\cup B^c.}
\]

Diễn giải:

- “Không xảy ra A hoặc B” theo nghĩa phủ định của hợp, tức là cả A lẫn B đều không xảy ra.
- “Không xảy ra đồng thời A và B” nghĩa là ít nhất một trong hai biến cố không xảy ra.

Với nhiều biến cố:

\[
\left(\bigcup_{i=1}^{n}A_i\right)^c
=\bigcap_{i=1}^{n}A_i^c,
\]

\[
\left(\bigcap_{i=1}^{n}A_i\right)^c
=\bigcup_{i=1}^{n}A_i^c.
\]

Ví dụ, nếu `A` là “hệ thống nhận được gói tin” và `B` là “hệ thống ghi log”, thì biến cố “không có cả hai sự kiện cùng xảy ra” là `Aᶜ∪Bᶜ`: ít nhất một sự kiện không xảy ra. Cần phân biệt với biến cố “cả hai đều không xảy ra” là `Aᶜ∩Bᶜ`.

## 13. Từ phép toán tập hợp đến công thức xác suất

Một xác suất `P` gán cho mỗi biến cố một số trong đoạn `[0,1]`. Các tiên đề cơ bản gồm:

1. **Không âm:** `P(A)≥0`.
2. **Chuẩn hóa:** `P(Ω)=1`.
3. **Cộng tính:** với các biến cố đôi một xung khắc, xác suất hợp bằng tổng xác suất của chúng; với họ đếm được, áp dụng tính cộng tính đếm được.

Từ các tiên đề, ta có:

\[
P(\varnothing)=0.
\]

Với biến cố `A`, vì `A` và `Aᶜ` xung khắc và hợp bằng `Ω`:

\[
P(A)+P(A^c)=P(\Omega)=1.
\]

Do đó:

\[
\boxed{P(A^c)=1-P(A).}
\]

Phép bù thường là cách tính nhanh xác suất của biến cố “không có”, “không xảy ra lần nào” hoặc “không thuộc trường hợp nào”.

## 14. Công thức xác suất của hợp hai biến cố

Với hai biến cố bất kỳ:

\[
\boxed{P(A\cup B)=P(A)+P(B)-P(A\cap B).}
\]

Ta trừ giao vì các kết quả thuộc cả A và B đã được cộng hai lần trong `P(A)+P(B)`.

Nếu A và B xung khắc, `A∩B=∅`, nên:

\[
\boxed{P(A\cup B)=P(A)+P(B).}
\]

Với ba biến cố:

\[
\begin{aligned}
P(A\cup B\cup C)
={}&P(A)+P(B)+P(C)\\
&-P(A\cap B)-P(A\cap C)-P(B\cap C)\\
&+P(A\cap B\cap C).
\end{aligned}
\]

Đây là phiên bản xác suất của nguyên lý bù trừ. Nó áp dụng dù các biến cố có phụ thuộc nhau hay không.

## 15. Tính đơn điệu của xác suất

Nếu `A⊆B`, mọi kết quả làm A xảy ra cũng làm B xảy ra. Do đó:

\[
\boxed{P(A)\le P(B).}
\]

Từ quan hệ bao hàm, ta còn có:

\[
P(A\cap B)\le P(A),\qquad
P(A\cap B)\le P(B),
\]

và:

\[
P(A)\le P(A\cup B),\qquad
P(B)\le P(A\cup B).
\]

Các cận tổng quát:

\[
\boxed{\max(P(A),P(B))\le P(A\cup B)
\le\min(1,P(A)+P(B)).}
\]

Với giao:

\[
\boxed{\max(0,P(A)+P(B)-1)
\le P(A\cap B)\le\min(P(A),P(B)).}
\]

Những cận này hữu ích khi không biết chính xác xác suất giao nhưng biết xác suất từng biến cố.

## 16. Phân biệt xung khắc và độc lập

Hai biến cố xung khắc nếu:

\[
P(A\cap B)=0
\]

(trong không gian hữu hạn với các kết quả có xác suất dương, điều này tương ứng `A∩B=∅`). Hai biến cố độc lập nếu:

\[
\boxed{P(A\cap B)=P(A)P(B).}
\]

Đây là hai khái niệm khác nhau:

- **Xung khắc:** không thể cùng xảy ra.
- **Độc lập:** việc biết một biến cố xảy ra không làm thay đổi xác suất của biến cố kia.

Nếu hai biến cố xung khắc và cả hai đều có xác suất dương, chúng không độc lập. Thật vậy, xung khắc cho `P(A∩B)=0`, trong khi độc lập sẽ đòi `P(A∩B)=P(A)P(B)>0`.

Ví dụ khi gieo một xúc xắc:

- `A`: ra số chẵn.
- `B`: ra số lẻ.

Hai biến cố xung khắc và đều có xác suất `1/2`, nên không độc lập.

Ngược lại, khi gieo hai xúc xắc độc lập, biến cố “xúc xắc thứ nhất ra số chẵn” và “xúc xắc thứ hai ra số chẵn” độc lập; giao có xác suất `1/4`, bằng tích `1/2·1/2`.

## 17. Xác suất có điều kiện và phép giao

Khi `P(B)>0`, xác suất có điều kiện của A khi biết B đã xảy ra là:

\[
\boxed{P(A\mid B)=\frac{P(A\cap B)}{P(B)}.}
\]

Suy ra quy tắc nhân:

\[
\boxed{P(A\cap B)=P(A\mid B)P(B).}
\]

Nếu `P(B)=0`, biểu thức trên không được định nghĩa theo công thức cơ bản này; không được chia cho 0.

Ý nghĩa tập hợp vẫn giữ nguyên: giao `A∩B` là phần các kết quả vừa thuộc A vừa thuộc B. Xác suất có điều kiện chỉ thay đổi cách chuẩn hóa không gian quan sát: ta xem B là miền đang xét và đo tỷ lệ kết quả trong B cũng thuộc A.

Hai biến cố A, B độc lập khi (với xác suất điều kiện được định nghĩa) `P(A|B)=P(A)`, tương đương `P(A∩B)=P(A)P(B)`.

## 18. Ví dụ tổng hợp: gieo một con xúc xắc

Không gian mẫu:

\[
\Omega=\{1,2,3,4,5,6\},
\]

giả sử xúc xắc cân đối nên mỗi kết quả có xác suất `1/6`.

Đặt:

\[
A=\{2,4,6\}\quad\text{(ra số chẵn)},
\]

\[
B=\{4,5,6\}\quad\text{(ra số lớn hơn 3)}.
\]

Ta có:

| Biến cố | Tập kết quả | Xác suất |
|---|---|---:|
| `A` | `{2,4,6}` | `3/6=1/2` |
| `B` | `{4,5,6}` | `3/6=1/2` |
| `A∩B` | `{4,6}` | `2/6=1/3` |
| `A∪B` | `{2,4,5,6}` | `4/6=2/3` |
| `Aᶜ` | `{1,3,5}` | `3/6=1/2` |
| `A\B` | `{2}` | `1/6` |
| `A△B` | `{2,5}` | `2/6=1/3` |

Kiểm tra công thức hợp:

\[
P(A\cup B)=\frac12+\frac12-\frac13=\frac23.
\]

Kiểm tra phần bù:

\[
P(A^c)=1-P(A)=1-\frac12=\frac12.
\]

Trong ví dụ này A và B không xung khắc vì `A∩B={4,6}` khác rỗng.

## 19. Ví dụ: ít nhất một sự kiện xảy ra

Giả sử một hệ thống có hai cảm biến. Trong một khoảng thời gian:

- `A`: cảm biến 1 phát hiện lỗi, `P(A)=0.08`.
- `B`: cảm biến 2 phát hiện lỗi, `P(B)=0.05`.
- Cả hai cùng phát hiện lỗi, `P(A∩B)=0.02`.

Xác suất ít nhất một cảm biến phát hiện lỗi là:

\[
\begin{aligned}
P(A\cup B)
&=P(A)+P(B)-P(A\cap B)\\
&=0.08+0.05-0.02\\
&=0.11.
\end{aligned}
\]

Vậy xác suất có ít nhất một cảm biến phát hiện lỗi là 11%. Nếu bỏ qua phần giao, ta sẽ tính thành 13% và đếm trùng trường hợp cả hai cùng phát hiện.

Xác suất không cảm biến nào phát hiện lỗi là:

\[
P((A\cup B)^c)=1-0.11=0.89.
\]

Theo De Morgan, biến cố này cũng là `Aᶜ∩Bᶜ`: cả hai cảm biến đều không phát hiện lỗi.

## 20. Mô hình hữu hạn có kết quả đồng khả năng

Nếu không gian mẫu hữu hạn và mọi kết quả có khả năng như nhau, xác suất của biến cố A được tính bằng:

\[
\boxed{P(A)=\frac{|A|}{|\Omega|}.}
\]

Khi đó, các phép toán tập hợp có thể giải bài toán xác suất bằng cách đếm số phần tử:

\[
P(A\cup B)
=\frac{|A|+|B|-|A\cap B|}{|\Omega|}.
\]

Ví dụ, rút ngẫu nhiên một lá từ bộ bài 52 lá chuẩn, đặt A là “rút lá cơ” và B là “rút lá hình J, Q hoặc K”. Khi đó `|A|=13`, `|B|=12`, `|A∩B|=3`, nên:

\[
P(A\cup B)=\frac{13+12-3}{52}=\frac{22}{52}=\frac{11}{26}.
\]

Giả thiết đồng khả năng rất quan trọng. Nếu kết quả không đồng khả năng, không thể chỉ lấy số phần tử của biến cố chia cho số phần tử không gian mẫu; phải cộng xác suất của từng kết quả hoặc dùng mô hình xác suất phù hợp.

## 21. Biểu diễn phép toán biến cố trong chương trình

Với một không gian mẫu hữu hạn, có thể biểu diễn mỗi biến cố bằng một tập hợp các kết quả. Trong Python, `set` hỗ trợ trực tiếp các phép toán tương ứng:

```python
omega = {1, 2, 3, 4, 5, 6}
A = {2, 4, 6}  # even
B = {4, 5, 6}  # greater than 3

union = A | B
intersection = A & B
complement_A = omega - A
difference = A - B
symmetric_difference = A ^ B

print(union)                 # {2, 4, 5, 6}
print(intersection)          # {4, 6}
print(complement_A)          # {1, 3, 5}
print(difference)            # {2}
print(symmetric_difference)  # {2, 5}
```

Nếu các kết quả đồng khả năng, xác suất có thể tính bằng tỷ lệ kích thước tập:

```python
def probability(event, sample_space):
    if not sample_space:
        raise ValueError("Sample space must be non-empty")
    return len(event) / len(sample_space)

print(probability(union, omega))  # 2/3
```

Đoạn mã giả định `omega` là không gian mẫu hữu hạn, khác rỗng và các kết quả đồng khả năng. Với kết quả không đồng khả năng, cần lưu trọng số hoặc xác suất riêng cho từng kết quả; phép đếm phần tử đơn thuần sẽ không còn đúng.

## 22. Những lỗi thường gặp

**Hiểu “A hoặc B” là chỉ một trong hai.** Trong phép hợp, “hoặc” bao hàm cả trường hợp A và B cùng xảy ra. Nếu muốn đúng một biến cố xảy ra, dùng hiệu đối xứng `A△B`.

**Cộng `P(A)+P(B)` mà không trừ giao.** Công thức cộng trực tiếp chỉ đúng khi A và B xung khắc. Trường hợp tổng quát phải trừ `P(A∩B)`.

**Nhầm xung khắc với độc lập.** Xung khắc nói hai biến cố không thể cùng xảy ra; độc lập nói xác suất giao bằng tích xác suất riêng. Hai biến cố xung khắc có xác suất dương không độc lập.

**Quên không gian mẫu khi lấy phần bù.** Phần bù luôn được hiểu tương đối với một `Ω` cụ thể. Thay đổi không gian mẫu có thể làm phần bù thay đổi.

**Đảo thứ tự phép hiệu.** `A\B` là A xảy ra nhưng B không xảy ra; nói chung khác `B\A`.

**Cho rằng A không rỗng thì xác suất A dương.** Trong không gian vô hạn hoặc mô hình liên tục, một tập khác rỗng vẫn có thể có xác suất 0. Với không gian hữu hạn đồng khả năng và mọi kết quả có xác suất dương, mọi biến cố khác rỗng mới có xác suất dương.

**Dùng công thức đồng khả năng khi kết quả có trọng số khác nhau.** `P(A)=|A|/|Ω|` chỉ dùng khi mọi kết quả trong không gian mẫu có xác suất bằng nhau.

**Dùng De Morgan sai dấu.** Phần bù của hợp là giao các phần bù; phần bù của giao là hợp các phần bù.

## 23. Quy trình chuyển mô tả thành phép toán biến cố

Khi gặp một câu hỏi xác suất bằng lời, hãy làm theo các bước:

1. **Xác định phép thử và không gian mẫu `Ω`:** liệt kê hoặc mô tả tất cả kết quả có thể.
2. **Định nghĩa từng biến cố:** viết rõ điều kiện để một kết quả thuộc A, B, C,...
3. **Tìm từ khóa logic:** “hoặc” tương ứng hợp; “và” tương ứng giao; “không” tương ứng phần bù; “nhưng không” tương ứng hiệu.
4. **Xác định quan hệ:** kiểm tra bao hàm, bằng nhau, xung khắc hoặc độc lập.
5. **Rút gọn bằng đại số tập hợp:** dùng phân phối, De Morgan, hấp thụ và các đẳng thức phù hợp.
6. **Chọn công thức xác suất:** phần bù, cộng xác suất hợp, cộng tính cho các biến cố xung khắc hoặc xác suất có điều kiện.
7. **Kiểm tra giả thiết:** kết quả có đồng khả năng không, xác suất giao đã biết chưa, mẫu có khác rỗng không?
8. **Kiểm tra miền giá trị:** xác suất phải nằm trong `[0,1]` và phù hợp với quan hệ bao hàm đã biết.

## 24. Tự kiểm tra

1. Một phép thử có không gian mẫu `Ω={1,2,3,4,5,6}`. Viết biến cố “ra số nhỏ hơn 4”.
2. Với `A={1,2,3}` và `B={3,4,5}`, hãy tính `A∪B` và `A∩B`.
3. Với cùng A, B, hãy tính `A\B`, `B\A` và `A△B`.
4. Nếu `A={2,4,6}` trong không gian mẫu xúc xắc, hãy tìm `Aᶜ`.
5. Phát biểu bằng lời quan hệ `A⊆B`.
6. Hai biến cố xung khắc có thể cùng xảy ra không? Viết điều kiện bằng tập hợp.
7. Viết hai định luật De Morgan cho A và B.
8. Nếu `P(A)=0.4`, `P(B)=0.5`, `P(A∩B)=0.2`, hãy tính `P(A∪B)`.
9. Nếu `P(A)=0.3`, hãy tính `P(Aᶜ)`.
10. Hai biến cố xung khắc, mỗi biến cố có xác suất dương, có độc lập không? Giải thích.
11. Một không gian mẫu hữu hạn có 20 kết quả đồng khả năng; biến cố A chứa 7 kết quả. Tính `P(A)`.
12. Nếu `P(B)>0`, viết công thức `P(A|B)` theo xác suất giao.

**Gợi ý trả lời:**

1. `{1,2,3}`.
2. `A∪B={1,2,3,4,5}` và `A∩B={3}`.
3. `A\B={1,2}`, `B\A={4,5}`, `A△B={1,2,4,5}`.
4. `{1,3,5}`.
5. Nếu A xảy ra thì B chắc chắn xảy ra; mọi kết quả thuộc A cũng thuộc B.
6. Không; điều kiện là `A∩B=∅`.
7. `(A∪B)ᶜ=Aᶜ∩Bᶜ` và `(A∩B)ᶜ=Aᶜ∪Bᶜ`.
8. `0.4+0.5-0.2=0.7`.
9. `1-0.3=0.7`.
10. Không. Giao có xác suất 0 nhưng tích hai xác suất dương, trái với điều kiện độc lập.
11. `7/20=0.35`.
12. `P(A|B)=P(A∩B)/P(B)`.

## Kết luận

Biến cố là tập con của không gian mẫu, vì vậy các phép toán hợp, giao, phần bù, hiệu và hiệu đối xứng có thể dùng trực tiếp để diễn đạt các điều kiện xác suất. Quan hệ bao hàm tương ứng với kéo theo; giao rỗng tương ứng với xung khắc; phần bù phụ thuộc vào không gian mẫu đã chọn. Các đẳng thức đại số tập hợp, đặc biệt là định luật De Morgan, giúp biến đổi biểu thức biến cố. Ở cấp xác suất, chúng dẫn đến công thức phần bù, công thức hợp có hiệu chỉnh giao và các cận xác suất. Cần phân biệt rõ xung khắc với độc lập, đồng thời kiểm tra giả thiết đồng khả năng trước khi dùng tỷ lệ số phần tử. Những công cụ này tạo nền tảng để mô hình hóa và giải các bài toán xác suất một cách có hệ thống.
