# Cận trên, cận dưới, cận trên đúng và cận dưới đúng

Khi so sánh các phần tử trong một tập có quan hệ thứ tự, ta thường muốn tìm những phần tử nằm phía trên hoặc phía dưới một nhóm phần tử đã cho. Một **cận trên** là phần tử lớn hơn hoặc bằng mọi phần tử trong nhóm; một **cận dưới** là phần tử nhỏ hơn hoặc bằng mọi phần tử trong nhóm. Trong các cận đó, **cận trên đúng** (*supremum*, hay cận trên bé nhất) là cận trên nhỏ nhất, còn **cận dưới đúng** (*infimum*, hay cận dưới lớn nhất) là cận dưới lớn nhất.

Các khái niệm này mở rộng cách tìm giá trị lớn nhất và nhỏ nhất. Cận trên đúng có thể không thuộc tập đang xét, và một tập có thể có cận trên nhưng không có cận trên đúng trong tập nền. Chúng xuất hiện trong phân tích giới hạn, quan hệ bao hàm, phép hợp/giao, hệ kiểu, phân tích luồng dữ liệu và các cấu trúc lattice trong khoa học máy tính.

## 1. Quan hệ thứ tự và tập con đang xét

Một tập có thứ tự bộ phận là cặp `(P, ≤)`, trong đó `P` là tập phần tử và `≤` là quan hệ thứ tự bộ phận. Quan hệ này có ba tính chất:

- **Phản xạ:** `a ≤ a` với mọi `a ∈ P`.
- **Phản đối xứng:** nếu `a ≤ b` và `b ≤ a` thì `a = b`.
- **Bắc cầu:** nếu `a ≤ b` và `b ≤ c` thì `a ≤ c`.

Ký hiệu `≤` chỉ là tên chung cho quan hệ thứ tự; nó không nhất thiết là thứ tự số học thông thường. Ví dụ:

- Trên các số nguyên, `≤` là thứ tự theo giá trị.
- Trên tập các tập con của `U`, quan hệ `⊆` là thứ tự theo bao hàm.
- Trên số nguyên dương, quan hệ “chia hết” là một thứ tự bộ phận nếu định nghĩa `a ⪯ b` khi `a | b`.

Ta xét một tập con `S ⊆ P`. Các cận của `S` luôn được hiểu tương đối với tập nền và quan hệ thứ tự đang dùng. Cùng một tập phần tử có thể có cận khác nhau khi đặt trong các tập nền khác nhau.

## 2. Cận trên (upper bound)

Phần tử `u ∈ P` là **cận trên** của `S` nếu mọi phần tử của `S` đều nhỏ hơn hoặc bằng `u`:

\[
\boxed{\forall s\in S,\quad s\le u.}
\]

Tập tất cả cận trên của `S` có thể ký hiệu:

\[
UB(S)=\{u\in P\mid \forall s\in S,\ s\le u\}.
\]

Một tập có thể có nhiều cận trên. Ví dụ, với `S={1,2,3}` trong thứ tự thông thường trên `ℤ`, các số `3,4,5,...` đều là cận trên. Cận trên không nhất thiết phải thuộc `S`.

Trong một thứ tự bộ phận, “nằm phía trên” có thể không so sánh được với mọi phần tử khác. Điều kiện cận trên vẫn yêu cầu `s ≤ u` cho từng `s`; không chỉ cần `u` có vẻ lớn theo một cách diễn giải trực quan.

## 3. Cận dưới (lower bound)

Phần tử `l ∈ P` là **cận dưới** của `S` nếu nó nhỏ hơn hoặc bằng mọi phần tử của `S`:

\[
\boxed{\forall s\in S,\quad l\le s.}
\]

Tập tất cả cận dưới là:

\[
LB(S)=\{l\in P\mid \forall s\in S,\ l\le s\}.
\]

Ví dụ, với `S={1,2,3}` trong `ℤ`, mọi số nguyên không lớn hơn 1 đều là cận dưới. Số `1` cũng là cận dưới dù nó thuộc `S`.

Một tập có thể có nhiều cận dưới. Cũng như cận trên, cận dưới không nhất thiết thuộc tập đang xét.

## 4. Cận trên đúng: supremum

Cận trên đúng của `S`, ký hiệu `sup S`, là cận trên nhỏ nhất theo quan hệ thứ tự. Cụ thể, `u*` là cận trên đúng nếu:

1. `u*` là cận trên của `S`.
2. `u*` nhỏ hơn hoặc bằng mọi cận trên khác của `S`.

Viết bằng ký hiệu:

\[
\boxed{
u^*=\sup S
\iff
u^*\in UB(S)\ \land\ \forall u\in UB(S),\ u^*\le u.
}
\]

Trong thứ tự thông thường của số thực, đây chính là cận trên bé nhất. Nếu `S={1,2,3}`, tập cận trên là `{3,4,5,...}` trong `ℤ`, và:

\[
\sup S=3.
\]

Điểm quan trọng: `sup S` không bắt buộc thuộc `S`. Với `S=(0,1)` trong `ℝ`, mọi số `u≥1` là cận trên và cận trên nhỏ nhất là 1:

\[
\sup(0,1)=1,
\]

nhưng `1∉(0,1)`.

## 5. Cận dưới đúng: infimum

Cận dưới đúng của `S`, ký hiệu `inf S`, là cận dưới lớn nhất. Một phần tử `l*` là cận dưới đúng nếu:

1. `l*` là cận dưới của `S`.
2. Mọi cận dưới khác của `S` đều nhỏ hơn hoặc bằng `l*`.

Viết bằng ký hiệu:

\[
\boxed{
l^*=\inf S
\iff
l^*\in LB(S)\ \land\ \forall l\in LB(S),\ l\le l^*.
}
\]

Với `S={1,2,3}` trong `ℤ`, cận dưới lớn nhất là 1, nên `inf S=1`.

Với khoảng mở `S=(0,1)` trong `ℝ`, mọi số `l≤0` là cận dưới. Cận dưới lớn nhất là 0:

\[
\inf(0,1)=0,
\]

nhưng `0∉(0,1)`.

## 6. Bảng phân biệt bốn khái niệm

| Khái niệm | Điều kiện | Cách chọn trong các ứng viên |
|---|---|---|
| Cận trên | `s ≤ u` với mọi `s ∈ S` | Bất kỳ phần tử nào thỏa điều kiện |
| Cận dưới | `l ≤ s` với mọi `s ∈ S` | Bất kỳ phần tử nào thỏa điều kiện |
| Cận trên đúng `sup S` | Là cận trên và `sup S ≤ u` với mọi cận trên `u` | Cận trên nhỏ nhất |
| Cận dưới đúng `inf S` | Là cận dưới và `l ≤ inf S` với mọi cận dưới `l` | Cận dưới lớn nhất |

Hãy nhớ thứ tự so sánh:

- Trong các cận trên, ta tìm phần tử **nhỏ nhất**.
- Trong các cận dưới, ta tìm phần tử **lớn nhất**.

“Cận trên đúng” không có nghĩa là một cận trên chính xác theo số học hoặc một cận trên duy nhất được chọn tùy ý. Nó là cận trên nhỏ nhất theo quan hệ thứ tự. Tương tự, cận dưới đúng là cận dưới lớn nhất.

## 7. Quan hệ giữa supremum, infimum, maximum và minimum

**Giá trị lớn nhất** (*maximum*) của `S` là phần tử `m ∈ S` sao cho `s ≤ m` với mọi `s ∈ S`. **Giá trị nhỏ nhất** (*minimum*) là phần tử `n ∈ S` sao cho `n ≤ s` với mọi `s ∈ S`.

Nếu maximum tồn tại, nó cũng là supremum:

\[
\max S\text{ tồn tại}\quad\Rightarrow\quad\sup S=\max S.
\]

Nếu minimum tồn tại, nó cũng là infimum:

\[
\min S\text{ tồn tại}\quad\Rightarrow\quad\inf S=\min S.
\]

Chiều ngược lại không nhất thiết đúng vì supremum hoặc infimum có thể không thuộc `S`.

Ví dụ với `S=(0,1)`:

- `sup S=1`, nhưng không có maximum vì `1∉S`.
- `inf S=0`, nhưng không có minimum vì `0∉S`.

Với `T=[0,1]`:

- `sup T=max T=1`.
- `inf T=min T=0`.

Vì vậy, không được đồng nhất “cận trên đúng” với “phần tử lớn nhất”, hoặc “cận dưới đúng” với “phần tử nhỏ nhất”.

## 8. Ví dụ trên tập số thực

Xét một số tập con của `ℝ` theo thứ tự thông thường:

| Tập `S` | `UB(S)` | `LB(S)` | `sup S` | `inf S` | Có max/min? |
|---|---|---|---:|---:|---|
| `{1,2,3}` | `[3,+∞)` | `(-∞,1]` | 3 | 1 | Có max 3, min 1 |
| `(0,1)` | `[1,+∞)` | `(-∞,0]` | 1 | 0 | Không có max/min |
| `[0,1)` | `[1,+∞)` | `(-∞,0]` | 1 | 0 | Có min 0, không max |
| `(0,1]` | `[1,+∞)` | `(-∞,0]` | 1 | 0 | Có max 1, không min |
| `{x∈ℝ | x<5}` | `[5,+∞)` | Không có cận dưới trong `ℝ` | 5 | Không tồn tại trong `ℝ` | Không có max/min |

Ví dụ `S=(0,1)` minh họa trường hợp supremum và infimum tồn tại nhưng không đạt được. Ví dụ tập `{x∈ℝ | x<5}` có cận trên đúng là 5, nhưng không bị chặn dưới trong `ℝ`, nên không có infimum hữu hạn trong `ℝ`.

Với tập không rỗng và bị chặn trên trong `ℝ`, tính đầy đủ của hệ số thực bảo đảm supremum tồn tại trong `ℝ`. Tương tự, tập không rỗng và bị chặn dưới có infimum trong `ℝ`. Tính chất này không đúng với mọi tập có thứ tự.

## 9. Một tập bị chặn trong `ℚ` nhưng không có supremum trong `ℚ`

Xét tập số hữu tỉ:

\[
S=\{q\in\mathbb{Q}\mid q>0,\ q^2<2\}.
\]

Tập `S` không rỗng và bị chặn trên trong `ℚ`, chẳng hạn 2 là một cận trên. Trong `ℝ`, cận trên đúng của `S` là `√2`.

Tuy nhiên, `√2` không thuộc `ℚ`. Không có số hữu tỉ nào là cận trên nhỏ nhất của `S`: nếu một số hữu tỉ `r` lớn hơn `√2`, ta có thể tìm một số hữu tỉ nhỏ hơn `r` nhưng vẫn lớn hơn `√2`; nếu `r` nhỏ hơn `√2`, nó không phải cận trên. Do đó `S` không có supremum trong tập nền `ℚ`.

Ví dụ này cho thấy sự tồn tại của cận trên đúng phụ thuộc vào tập nền. Cùng một tập số hữu tỉ có supremum khi xem nó như tập con của `ℝ`, nhưng không có supremum khi chỉ cho phép cận nằm trong `ℚ`.

## 10. Cận trên và cận dưới trong thứ tự bao hàm

Cho tập nền `U` và xét tập tất cả tập con `P(U)`, với quan hệ thứ tự là bao hàm `⊆`. Lấy một họ không rỗng `F ⊆ P(U)`.

Một tập `C ⊆ U` là cận trên của `F` nếu:

\[
\forall X\in F,\quad X\subseteq C.
\]

Nghĩa là `C` chứa tất cả các tập trong họ `F`. Cận trên nhỏ nhất chính là hợp:

\[
\boxed{\sup F=\bigcup_{X\in F}X.}
\]

Tương tự, `D ⊆ U` là cận dưới nếu:

\[
\forall X\in F,\quad D\subseteq X.
\]

Nó phải nằm trong mọi tập của họ. Cận dưới lớn nhất chính là giao:

\[
\boxed{\inf F=\bigcap_{X\in F}X.}
\]

Ví dụ, cho `U={1,2,3,4}` và:

\[
F=\{\{1,2\},\{2,3\}\}.
\]

Khi đó:

\[
\sup F=\{1,2,3\},\qquad \inf F=\{2\}.
\]

Mọi cận trên phải chứa `{1,2,3}`; hợp là tập nhỏ nhất làm được điều đó. Mọi cận dưới phải là tập con của `{2}`; giao là tập lớn nhất có thể nằm trong cả hai tập.

## 11. Cận trong quan hệ chia hết

Trên tập số nguyên dương, định nghĩa thứ tự bộ phận `a ⪯ b` khi `a` chia hết `b`, tức `a | b`.

Với `S={2,3}`:

- Cận trên là các bội chung dương của 2 và 3: `6,12,18,...`.
- Cận trên đúng là bội chung nhỏ nhất: `lcm(2,3)=6`.
- Cận dưới là các ước chung dương: chỉ có `1`.
- Cận dưới đúng là ước chung lớn nhất: `gcd(2,3)=1`.

Do đó, trong thứ tự chia hết:

\[
\sup\{2,3\}=\operatorname{lcm}(2,3)=6,
\]

\[
\inf\{2,3\}=\operatorname{gcd}(2,3)=1.
\]

Ví dụ này cho thấy supremum không nhất thiết là số nhỏ nhất theo thứ tự số học trong mọi cách so sánh. Ở đây thứ tự là quan hệ chia hết; cận trên đúng là bội chung nhỏ nhất theo giá trị số, còn cận dưới đúng là ước chung lớn nhất.

## 12. Tính duy nhất của cận trên đúng và cận dưới đúng

Nếu supremum tồn tại trong một tập có thứ tự bộ phận, nó là duy nhất. Giả sử `u` và `v` đều là cận trên đúng của `S`.

- Vì `u` là cận trên đúng và `v` cũng là cận trên, `u ≤ v`.
- Vì `v` là cận trên đúng và `u` cũng là cận trên, `v ≤ u`.
- Do quan hệ thứ tự có tính phản đối xứng, `u = v`.

Lập luận tương tự chứng minh infimum nếu tồn tại cũng là duy nhất.

Lưu ý rằng tập cận trên hoặc tập cận dưới có thể chứa nhiều phần tử, nhưng phần tử nhỏ nhất của tập cận trên hoặc phần tử lớn nhất của tập cận dưới chỉ có thể có một.

## 13. Cận trong tập có thứ tự bộ phận

Trong thứ tự toàn phần, mọi cặp phần tử đều so sánh được. Trong thứ tự bộ phận, có thể có hai phần tử không so sánh được. Vì vậy, không thể chỉ sắp các phần tử thành một dãy tăng dần rồi chọn phần tử đứng đầu/cuối.

Ví dụ, xét `P({a,b})` với quan hệ bao hàm. Hai tập `{a}` và `{b}` không so sánh được:

\[
\{a\}\nsubseteq\{b\},\qquad
\{b\}\nsubseteq\{a\}.
\]

Tuy vậy, chúng vẫn có cận trên đúng là `{a,b}` và cận dưới đúng là `∅`:

\[
\sup\{\{a\},\{b\}\}=\{a,b\},
\]

\[
\inf\{\{a\},\{b\}\}=\emptyset.
\]

Điều này minh họa vì sao định nghĩa supremum/infimum phải dùng quan hệ thứ tự, không chỉ dựa vào trực giác “số lớn nhất” hoặc “số nhỏ nhất”.

## 14. Liên hệ với lattice

Một **lattice** là tập có thứ tự bộ phận trong đó mọi cặp phần tử đều có cận trên đúng và cận dưới đúng. Với hai phần tử `a,b`, thường ký hiệu:

\[
a\vee b=\sup\{a,b\},\qquad
a\wedge b=\inf\{a,b\}.
\]

`a ∨ b` được gọi là join, còn `a ∧ b` là meet.

Ví dụ:

- Trong lattice các tập con `P(U)`, join là hợp `A ∪ B`, meet là giao `A ∩ B`.
- Trong thứ tự chia hết trên số nguyên dương, join là `lcm(a,b)`, meet là `gcd(a,b)`.
- Trong thứ tự số thông thường trên `ℝ`, với mọi cặp `a,b`, join là `max(a,b)` và meet là `min(a,b)`.

Một lattice không nhất thiết có supremum và infimum cho mọi tập con tùy ý, mà định nghĩa cơ bản chỉ yêu cầu chúng tồn tại cho mọi cặp phần tử. **Complete lattice** là lattice mà mọi tập con đều có supremum và infimum, kể cả tập rỗng và các tập con vô hạn. Với tập rỗng, supremum là phần tử nhỏ nhất `⊥` (nếu có) và infimum là phần tử lớn nhất `⊤` (nếu có). Trong `P(U)`, hai phần tử này lần lượt là `∅` và `U`.

Sự phân biệt này quan trọng: từ việc mọi cặp có join/meet không thể tự động kết luận mọi tập con vô hạn cũng có cận trên đúng và cận dưới đúng.

## 15. Ứng dụng trong khoa học máy tính

### Hệ kiểu và kiểu chung

Trong một hệ thống kiểu có quan hệ thứ tự biểu thị quan hệ subtype, một kiểu có thể là cận trên của nhiều kiểu nếu nó là kiểu cha hoặc kiểu tổng quát có thể chứa giá trị của các kiểu đó. Cận trên đúng có thể được dùng để tìm kiểu chung ít tổng quát nhất. Tùy hệ kiểu, join có thể không tồn tại hoặc có nhiều cách biểu diễn tương đương; khi đó ngôn ngữ phải quy định cách chọn hoặc cách biểu diễn kiểu hợp.

### Phân tích luồng dữ liệu

Trong phân tích tĩnh, trạng thái dữ liệu tại một điểm chương trình có thể được mô hình hóa bằng một phần tử của lattice. Khi nhiều nhánh điều khiển nhập lại, phép join kết hợp thông tin từ các nhánh thành một trạng thái bao quát. Chẳng hạn, nếu miền trừu tượng là tập các thuộc tính đã biết, join có thể là hợp hoặc giao tùy cách định nghĩa thứ tự và ý nghĩa của thông tin.

Việc dùng lattice giúp xác định phép kết hợp có tính chất cần thiết như giao hoán, kết hợp và lũy đẳng, từ đó hỗ trợ thuật toán phân tích lặp đến điểm cố định.

### Quyền và tập tính năng

Nếu các trạng thái quyền được sắp theo quan hệ bao hàm, cận trên đúng của hai tập quyền là hợp của chúng, tức tập quyền chứa mọi quyền có ở một trong hai trạng thái. Cận dưới đúng là giao, tức những quyền chung của cả hai trạng thái. Đây là cách mô hình hóa toán học; chính sách hệ thống phải quyết định dùng phép hợp hay giao trong từng tình huống để tránh cấp quyền ngoài ý muốn.

## 16. Tìm cận trong một poset hữu hạn

Với tập nền hữu hạn `P`, quan hệ thứ tự có thể được lưu bằng ma trận hoặc hàm kiểm tra `leq(a,b)`. Để tìm supremum của tập con `S`:

1. Liệt kê mọi `u ∈ P` và giữ lại các phần tử thỏa `s ≤ u` với mọi `s ∈ S`. Đây là danh sách cận trên.
2. Trong các cận trên, tìm phần tử `u*` thỏa `u* ≤ v` với mọi cận trên `v`.
3. Nếu không có phần tử như vậy, supremum không tồn tại trong `P`.

Để tìm infimum, làm đối xứng:

1. Giữ lại `l ∈ P` thỏa `l ≤ s` với mọi `s ∈ S`.
2. Trong các cận dưới, tìm `l*` thỏa `v ≤ l*` với mọi cận dưới `v`.
3. Nếu không có phần tử như vậy, infimum không tồn tại trong `P`.

Mã giả tìm supremum:

```text
upperBounds = []
for u in P:
    if every s in S satisfies leq(s, u):
        upperBounds.add(u)

for u in upperBounds:
    if every v in upperBounds satisfies leq(u, v):
        return u

return NO_SUPREMUM
```

Nếu có `|P|=N` phần tử, `|S|=m`, và mỗi phép kiểm tra thứ tự tốn `O(1)`, bước tìm cận trên tốn `O(Nm)`. Bước tìm phần tử nhỏ nhất trong tập cận trên tốn tối đa `O(N²)`. Đây là cách vét cạn đơn giản; các biểu diễn chuyên biệt như lattice, cây hoặc thứ tự chia hết có thể cho phép tính join/meet hiệu quả hơn.

## 17. Những lỗi thường gặp

**Nhầm cận trên với cận trên đúng.** Một tập có thể có nhiều cận trên; supremum là cận trên nhỏ nhất trong số đó.

**Nhầm supremum với maximum.** Supremum không cần thuộc tập. Với `(0,1)`, supremum là 1 nhưng tập không có phần tử lớn nhất.

**Nhầm infimum với minimum.** Infimum có thể nằm ngoài tập. Với `(0,1)`, infimum là 0 nhưng tập không có phần tử nhỏ nhất.

**Không nêu tập nền.** Một tập con của `ℚ` có thể có supremum trong `ℝ` nhưng không có trong `ℚ`. Cận chỉ được phép thuộc tập nền đã chọn.

**Dùng trực giác số học trong thứ tự bộ phận.** Trong thứ tự bao hàm hoặc chia hết, “lớn hơn” có nghĩa theo quan hệ đang xét, không nhất thiết theo giá trị số hoặc kích thước thông thường.

**Cho rằng mọi tập con đều có supremum và infimum.** Điều đó đúng trong complete lattice và với tập con không rỗng, bị chặn phù hợp trong `ℝ`, nhưng không đúng trong mọi poset.

**Nhầm lattice với complete lattice.** Lattice yêu cầu join và meet cho mọi cặp; complete lattice yêu cầu supremum và infimum cho mọi tập con.

## 18. Quy trình giải bài toán về cận

Khi cần tìm cận trên, cận dưới, supremum hoặc infimum, hãy làm theo trình tự:

1. **Nêu tập nền và thứ tự:** xác định phần tử được phép làm cận và quan hệ `≤` đang dùng.
2. **Viết điều kiện cận:** cận trên phải thỏa `s ≤ u` với mọi `s`; cận dưới phải thỏa `l ≤ s` với mọi `s`.
3. **Liệt kê các cận:** tìm tất cả hoặc mô tả tập cận trên/cận dưới.
4. **Chọn cận đúng:** tìm cận trên nhỏ nhất hoặc cận dưới lớn nhất theo chính quan hệ thứ tự.
5. **Kiểm tra có thuộc tập không:** nếu supremum thuộc `S`, nó là maximum; nếu infimum thuộc `S`, nó là minimum.
6. **Kiểm tra tồn tại:** nếu không có ứng viên thỏa định nghĩa trong tập nền, hãy kết luận không tồn tại trong tập nền đó.
7. **Đối chiếu cấu trúc:** nếu thứ tự là bao hàm, thử hợp/giao; nếu là chia hết, thử lcm/gcd; nếu là thứ tự số, xét giới hạn và tính đầy đủ của miền.

## 19. Tự kiểm tra

1. Với `S={2,4,6}` trong `ℤ` theo thứ tự thông thường, hãy nêu một số cận trên, một số cận dưới, supremum và infimum.
2. Với `S=(2,5)` trong `ℝ`, supremum và infimum là gì? Tập có maximum hoặc minimum không?
3. Nếu `sup S` tồn tại, nó có bắt buộc thuộc `S` không? Cho ví dụ.
4. Trong `P(U)` với thứ tự bao hàm, join và meet của hai tập `A,B` là gì?
5. Trong thứ tự chia hết trên số nguyên dương, supremum và infimum của `{4,6}` là gì?
6. Vì sao một tập con của `ℚ` có thể bị chặn trên nhưng không có supremum trong `ℚ`?
7. Lattice khác complete lattice ở yêu cầu tồn tại nào?
8. Với poset hữu hạn, mô tả cách kiểm tra một phần tử có phải supremum của `S` không.

**Gợi ý trả lời:**

1. Cận trên: 6, 7, 8, ...; cận dưới: ..., 0, 1, 2; `sup S=6`, `inf S=2`.
2. `sup S=5`, `inf S=2`; không có maximum hoặc minimum vì hai đầu mút không thuộc khoảng mở.
3. Không. Với `S=(0,1)`, `sup S=1` nhưng `1∉S`.
4. Join là `A∪B`; meet là `A∩B`.
5. Cận trên là bội chung; supremum là `lcm(4,6)=12`. Cận dưới là ước chung; infimum là `gcd(4,6)=2`.
6. Ví dụ `S={q∈ℚ | q>0, q²<2}` có cận trên đúng trong `ℝ` là `√2`, nhưng `√2∉ℚ`; không có số hữu tỉ nào là supremum của tập này.
7. Lattice yêu cầu join và meet cho mọi cặp phần tử; complete lattice yêu cầu supremum và infimum cho mọi tập con.
8. Kiểm tra phần tử đó là cận trên của mọi phần tử `S`, rồi kiểm tra nó nhỏ hơn hoặc bằng mọi cận trên khác trong poset.

## Kết luận

Cận trên và cận dưới mô tả các phần tử nằm phía trên hoặc phía dưới toàn bộ một tập con theo quan hệ thứ tự. Cận trên đúng là cận trên nhỏ nhất; cận dưới đúng là cận dưới lớn nhất. Chúng không nhất thiết thuộc tập đang xét, nên cần phân biệt supremum/infimum với maximum/minimum. Trong thứ tự bao hàm, hai phép toán tương ứng là hợp và giao; trong thứ tự chia hết, chúng tương ứng với bội chung nhỏ nhất và ước chung lớn nhất. Các khái niệm này là nền tảng của lattice và hỗ trợ mô hình hóa, phân tích luồng dữ liệu, hệ kiểu cùng nhiều cấu trúc trong khoa học máy tính.
