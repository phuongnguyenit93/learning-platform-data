# Ký hiệu thuộc, bao hàm, bằng nhau và tương đương

Bốn câu “phần tử này thuộc tập đó”, “tập này nằm trong tập kia”, “hai đối tượng bằng nhau” và “hai phát biểu tương đương” diễn đạt bốn loại quan hệ khác nhau. Nhầm chúng có thể làm một công thức sai kiểu đối tượng hoặc làm một điều kiện trong chương trình mạnh hơn hay yếu hơn yêu cầu.

Trong chương **Ngôn ngữ toán học**, bài học này giúp bạn đọc đúng các ký hiệu `∈`, `⊆`, `=` và `⇔`, đồng thời hiểu những ký hiệu tương đương như `∼` hoặc `≡` khi chúng được định nghĩa theo một tiêu chí cụ thể.

Thói quen xuyên suốt là xác định **hai vế là loại đối tượng nào** trước khi chọn ký hiệu. Đây là bước quan trọng khi mô hình hóa tập dữ liệu, quyền truy cập, quan hệ, hàm và điều kiện đúng sai của thuật toán.

## 1. Bản đồ nhanh các ký hiệu

| Ký hiệu | Đọc | Hai vế thường là gì? | Ví dụ |
|---|---|---|---|
| `x ∈ A` | `x` thuộc `A` | Một đối tượng và một tập chứa đối tượng đó | `2 ∈ {1,2,3}` |
| `x ∉ A` | `x` không thuộc `A` | Một đối tượng và một tập | `4 ∉ {1,2,3}` |
| `A ⊆ B` | `A` là tập con của `B` | Hai tập hợp | `{1,2} ⊆ {1,2,3}` |
| `A ⊊ B` | `A` là tập con thực sự của `B` | Hai tập hợp, có bao hàm nhưng không bằng nhau | `{1,2} ⊊ {1,2,3}` |
| `a = b` | `a` bằng `b` | Hai đối tượng đang được so sánh như cùng một đối tượng toán học | `2+3 = 5` |
| `a ≠ b` | `a` khác `b` | Hai đối tượng | `2 ≠ 3` |
| `P ⇔ Q` | `P` khi và chỉ khi `Q` | Hai phát biểu đúng sai | `n` chẵn khi và chỉ khi `n=2k` với một số nguyên `k` |
| `a ∼ b` | `a` tương đương `b` theo quan hệ đã chọn | Hai đối tượng cùng miền được xét | Hai chuỗi có cùng độ dài |

Một tập hợp cũng có thể là phần tử của một tập khác. Vì vậy, ở dòng đầu, “một đối tượng” có thể chính là một tập hợp. Điều quyết định là tập ở vế phải chứa những phần tử nào.

Ký hiệu `∼` và `≡` không có một ý nghĩa duy nhất cho mọi tài liệu. Chúng cần được đọc cùng định nghĩa trong ngữ cảnh.

## 2. Quan hệ thuộc: một đối tượng có nằm trong tập không?

Cho:

\[
A=\{1,2,3\}.
\]

Ta có:

\[
1\in A,\qquad 2\in A,\qquad 4\notin A.
\]

Quan hệ thuộc trả lời một câu hỏi về **tư cách phần tử**. Nó không nói rằng vế trái là một tập con của vế phải.

### 2.1. Một phần tử khác tập chỉ chứa phần tử đó

Với tập `A` trên:

\[
1\in A
\]

là đúng, nhưng:

\[
\{1\}\in A
\]

là sai theo cách hiểu các phần tử được ghi trong `A`: tập này chứa các số `1,2,3`, không chứa tập `{1}`.

Trong khi đó:

\[
\{1\}\subseteq A
\]

lại đúng. Tập `{1}` có đúng một phần tử là `1`, và phần tử đó thuộc `A`.

Ba biểu thức gần nhau về hình thức nhưng hỏi ba điều khác nhau:

| Biểu thức | Câu hỏi |
|---|---|
| `1 ∈ A` | Số `1` có phải một phần tử của `A` không? |
| `{1} ∈ A` | Chính tập `{1}` có phải một phần tử của `A` không? |
| `{1} ⊆ A` | Mọi phần tử của tập `{1}` có thuộc `A` không? |

Không nên thêm hoặc bỏ dấu ngoặc nhọn mà xem như ý nghĩa không thay đổi.

### 2.2. Tập chứa các tập

Cho:

\[
B=\{\{1\},\{2\}\}.
\]

Các phần tử của `B` là hai tập đơn `{1}` và `{2}`. Vì vậy:

\[
\{1\}\in B,\qquad 1\notin B.
\]

Ngoài ra:

\[
\{\{1\}\}\subseteq B.
\]

Vế trái là tập chỉ chứa một phần tử: tập `{1}`. Phần tử đó thuộc `B`, nên quan hệ tập con đúng.

Ví dụ này thường xuất hiện trong khoa học máy tính khi dữ liệu là một bộ sưu tập các nhóm, các tập quyền hoặc các tập trạng thái.

### 2.3. Quan hệ thuộc không tự có tính bắc cầu

Từ:

\[
1\in\{1\}
\quad\text{và}\quad
\{1\}\in\{\{1\}\}
\]

không thể suy ra:

\[
1\in\{\{1\}\}.
\]

Tập ở vế phải chỉ chứa phần tử `{1}`, không chứa trực tiếp số `1`.

Khi các bộ sưu tập lồng nhau, cần phân biệt “là phần tử trực tiếp” với “xuất hiện ở một tầng bên trong”. Một thao tác kiểm tra thuộc ở một tầng không tự động tìm xuyên qua mọi tầng.

## 3. Bao hàm tập hợp: mọi phần tử có nằm trong tập lớn hơn không?

Định nghĩa:

\[
A\subseteq B
\Leftrightarrow
\forall x,\quad x\in A\Rightarrow x\in B.
\]

Nghĩa là mọi phần tử của `A` đều là phần tử của `B`.

Để chứng minh `A ⊆ B`, cách làm cơ bản là chọn một phần tử tùy ý của `A` rồi chứng minh nó thuộc `B`.

Để bác bỏ `A ⊆ B`, chỉ cần tìm một phần tử thuộc `A` nhưng không thuộc `B`:

\[
A\nsubseteq B
\Leftrightarrow
\exists x:\quad x\in A\land x\notin B.
\]

### 3.1. Bao hàm có cho phép bằng nhau

Ta luôn có:

\[
A\subseteq A.
\]

Vì vậy, dấu `⊆` không yêu cầu tập bên phải có thêm phần tử.

Nếu muốn nói `A` nằm trong `B` và hai tập khác nhau, dùng:

\[
A\subsetneq B
\Leftrightarrow
(A\subseteq B)\land(A\ne B).
\]

Có thể viết ký hiệu này là `⊊`.

Một số tài liệu dùng `⊂` để chỉ tập con thực sự, trong khi tài liệu khác dùng nó với nghĩa tập con nói chung. Trong bài học này:

- `⊆`: tập con, cho phép bằng nhau.
- `⊊`: tập con thực sự, không cho phép bằng nhau.

Khi đọc nguồn khác, hãy kiểm tra quy ước thay vì suy đoán từ hình dạng ký hiệu.

### 3.2. Hướng của bao hàm

Nếu:

\[
A=\{1,2\},\qquad B=\{1,2,3\},
\]

thì `A ⊆ B` đúng, còn `B ⊆ A` sai vì `3 ∈ B` nhưng `3 ∉ A`.

Câu “`B` bao hàm `A`” có thể viết:

\[
B\supseteq A.
\]

Nó diễn đạt cùng quan hệ với `A ⊆ B`, chỉ đổi vị trí hai vế và chiều ký hiệu.

### 3.3. Tính bắc cầu của tập con

Nếu:

\[
A\subseteq B\quad\text{và}\quad B\subseteq C,
\]

thì:

\[
A\subseteq C.
\]

Lý do: chọn một phần tử tùy ý `x ∈ A`. Từ bao hàm thứ nhất, `x ∈ B`; từ bao hàm thứ hai, `x ∈ C`.

Đây là một khác biệt quan trọng với quan hệ thuộc. Không nên chuyển một quy tắc suy luận của `⊆` sang `∈` chỉ vì cả hai đều gợi hình ảnh “nằm trong”.

## 4. Tập rỗng: phân biệt không có phần tử và chứa một phần tử rỗng

Tập rỗng `∅` không có phần tử. Với mọi tập `A`:

\[
\varnothing\subseteq A.
\]

Điều này đúng vì không có phần tử nào của tập rỗng có thể vi phạm yêu cầu “mọi phần tử của nó thuộc `A`”.

Nhưng:

\[
\varnothing\in A
\]

chỉ đúng khi chính tập rỗng được chứa như một phần tử trong `A`.

Ví dụ:

\[
A=\{1,2\},\qquad C=\{1,2,\varnothing\}.
\]

Ta có:

\[
\varnothing\subseteq A,\qquad
\varnothing\notin A,
\]

và:

\[
\varnothing\subseteq C,\qquad
\varnothing\in C.
\]

Ngoài ra:

\[
\varnothing\ne\{\varnothing\}.
\]

Tập thứ nhất có `0` phần tử. Tập thứ hai có `1` phần tử, là tập rỗng.

Trong mô hình dữ liệu, “không có nhóm nào” và “có một nhóm nhưng nhóm đó không có thành viên” là hai trạng thái khác nhau.

## 5. Bằng nhau: hai biểu thức chỉ cùng một đối tượng toán học

Dấu `=` nói rằng hai vế bằng nhau trong miền đang xét. Hai vế có thể là số, tập hợp, cặp có thứ tự hoặc những đối tượng khác đã được định nghĩa.

### 5.1. Bằng nhau của tập hợp

Hai tập hợp bằng nhau khi có đúng cùng các phần tử:

\[
A=B
\Leftrightarrow
\forall x,\quad x\in A\Leftrightarrow x\in B.
\]

Do đó:

\[
\{1,2,3\}=\{3,2,1\}=\{1,1,2,3\}.
\]

Tập hợp không giữ thứ tự và không đếm lặp một phần tử.

Một tiêu chuẩn tương đương để chứng minh hai tập bằng nhau là:

\[
A=B
\Leftrightarrow
(A\subseteq B)\land(B\subseteq A).
\]

Đây là phương pháp **chứng minh hai chiều bao hàm**.

Chỉ chứng minh `A ⊆ B` chưa đủ để kết luận `A=B`; `B` có thể còn phần tử khác.

### 5.2. Cùng số phần tử chưa chắc bằng nhau

Cho:

\[
A=\{1,2\},\qquad B=\{3,4\}.
\]

Ta có:

\[
|A|=|B|=2,
\]

nhưng:

\[
A\ne B.
\]

Bằng nhau của kích thước là một tiêu chí yếu hơn bằng nhau của tập. Khi đếm, hai tập có thể có cùng kích thước; khi kiểm tra quyền hoặc dữ liệu, cần biết các phần tử cụ thể.

### 5.3. Dấu bằng phụ thuộc loại đối tượng

Với cặp có thứ tự:

\[
(a,b)=(c,d)
\Leftrightarrow
(a=c)\land(b=d).
\]

Vì vậy, `(1,2) ≠ (2,1)`, dù `{1,2}={2,1}`.

Với dãy, thứ tự và số lần xuất hiện có ý nghĩa. Dãy `[1,2]` khác `[2,1]`, và khác `[1,1,2]`.

Dấu bằng không tự quyết định thông tin nào được giữ. Loại đối tượng và định nghĩa của nó quyết định cách so sánh.

### 5.4. Không nhầm bằng nhau toán học với thao tác trong ngôn ngữ lập trình

Trong ký hiệu toán, `x=y` là một khẳng định về hai vế. Trong mã nguồn, ký tự `=` có thể là phép gán, còn một toán tử khác được dùng để so sánh.

Một chương trình còn có thể phân biệt:

- Hai biến tham chiếu đến cùng một đối tượng trong bộ nhớ.
- Hai đối tượng có cùng nội dung theo một quy tắc so sánh.
- Hai giá trị được xem là tương đương sau chuẩn hóa.

Khi chuyển từ mô hình toán sang mã, cần xác định thao tác nào thể hiện đúng quan hệ đang muốn kiểm tra.

## 6. Tương đương logic: hai phát biểu có cùng điều kiện đúng sai

Với các phát biểu `P` và `Q`:

\[
P\Leftrightarrow Q
\]

đúng khi `P` và `Q` có cùng giá trị đúng sai trong trường hợp đang xét.

Bảng chân trị:

| `P` | `Q` | `P ⇔ Q` |
|---|---|---|
| Đúng | Đúng | Đúng |
| Đúng | Sai | Sai |
| Sai | Đúng | Sai |
| Sai | Sai | Đúng |

Đọc là “`P` khi và chỉ khi `Q`”. Phát biểu này gồm hai chiều:

\[
(P\Rightarrow Q)\land(Q\Rightarrow P).
\]

### 6.1. Kéo theo một chiều chưa phải tương đương

Gọi:

- `P`: số nguyên `n` chia hết cho `4`.
- `Q`: `n` là số chẵn.

Ta có `P ⇒ Q` với mọi số nguyên `n`. Nhưng `Q ⇒ P` không đúng với `n=2`.

Vì vậy, không thể thay quy tắc “chia hết cho `4` thì chẵn” bằng “chia hết cho `4` khi và chỉ khi chẵn”.

Một ví dụ tương đương đúng là:

\[
n\text{ chẵn}
\Leftrightarrow
\exists k\in\mathbb{Z}:n=2k,
\qquad n\in\mathbb{Z}.
\]

Hai vế là hai cách phát biểu cùng một điều kiện.

### 6.2. Cùng đúng trong một ví dụ chưa chứng minh tương đương tổng quát

Với `n=4`, cả “`n` chia hết cho `4`” và “`n` chẵn” đều đúng. Điều đó chỉ cho thấy hai vế cùng đúng ở trường hợp ấy.

Muốn nói hai điều kiện tương đương trên toàn bộ miền số nguyên, cần kiểm tra:

\[
\forall n\in\mathbb{Z},\quad P(n)\Leftrightarrow Q(n).
\]

Với hai điều kiện trên, phát biểu tổng quát này sai.

Khi nói hai công thức logic tương đương, thông thường ta muốn nói chúng có cùng giá trị chân trị với mọi cách gán giá trị liên quan, hoặc với mọi cách gán thỏa những giả định đã nêu. Phạm vi đó cần được làm rõ.

### 6.3. Ví dụ dùng để biến đổi điều kiện

Quy tắc De Morgan cho:

\[
\neg(P\lor Q)
\Leftrightarrow
(\neg P\land\neg Q).
\]

Trong ngữ cảnh tập hợp:

\[
x\notin A\cup B
\Leftrightarrow
(x\notin A)\land(x\notin B).
\]

Nghĩa là muốn `x` không nằm trong hợp, nó phải không nằm trong cả hai tập.

Dạng phủ định của hội là:

\[
\neg(P\land Q)
\Leftrightarrow
(\neg P\lor\neg Q).
\]

Những tương đương này giúp viết lại điều kiện kiểm tra mà giữ nguyên ý nghĩa. Khi chuyển sang chương trình, còn cần chú ý các biểu thức có tác dụng phụ hoặc lỗi đánh giá; tương đương về giá trị đúng sai không tự mô tả toàn bộ hành vi thực thi.

## 7. Tương đương theo một tiêu chí không có nghĩa là bằng nhau

Một quan hệ `∼` trên tập `D` có thể được dùng để nhóm các đối tượng mà ta muốn xem là giống nhau theo một tiêu chí.

Ví dụ, với các chuỗi `s,t`, định nghĩa:

\[
s\sim t
\Leftrightarrow
\operatorname{length}(s)=\operatorname{length}(t).
\]

Khi đó:

\[
\text{"ab"}\sim\text{"xy"},
\]

nhưng:

\[
\text{"ab"}\ne\text{"xy"}.
\]

Hai chuỗi tương đương về độ dài nhưng không phải cùng chuỗi.

### 7.1. Quan hệ tương đương có ba tính chất

Để một quan hệ trên `D` là quan hệ tương đương, nó phải thỏa:

1. **Phản xạ:** với mọi `a ∈ D`, có `a ∼ a`.
2. **Đối xứng:** nếu `a ∼ b` thì `b ∼ a`.
3. **Bắc cầu:** nếu `a ∼ b` và `b ∼ c` thì `a ∼ c`.

Quan hệ “cùng độ dài” thỏa cả ba vì phép bằng nhau của các độ dài có các tính chất tương ứng.

Không phải quan hệ nào diễn đạt “gần giống” cũng là tương đương. Chẳng hạn, trên số thực, quan hệ:

\[
a\sim b\Leftrightarrow|a-b|<1
\]

không bắc cầu. Ta có `0 ∼ 0.75` và `0.75 ∼ 1.5`, nhưng không có `0 ∼ 1.5`.

Vì vậy, khi so sánh số gần đúng, không nên tự áp dụng mọi quy tắc suy luận của dấu bằng cho tiêu chí “sai khác nhỏ”.

### 7.2. Đồng dư là một ví dụ quan trọng

Với số nguyên `a,b` và số nguyên `m>0`:

\[
a\equiv b\pmod m
\]

nghĩa là `m` chia hết `a-b`.

Ví dụ:

\[
7\equiv2\pmod5,
\]

vì `7−2=5` chia hết cho `5`.

Nhưng `7 ≠ 2` trong tập số nguyên. Hai số chỉ tương đương theo tiêu chí phần dư modulo `5`.

Ký hiệu `≡` ở đây là đồng dư. Ở tài liệu khác, cùng ký hiệu có thể biểu thị đồng nhất thức hoặc tương đương logic. Phần ghi chú hoặc định nghĩa xung quanh ký hiệu quyết định cách đọc.

### 7.3. Biểu diễn khác nhau và giá trị bằng nhau

Hai cặp số nguyên `(1,2)` và `(2,4)` khác nhau như các cặp có thứ tự. Nhưng chúng có thể được xem là hai biểu diễn tương đương của cùng một số hữu tỉ:

\[
\frac12=\frac24.
\]

Ở tầng biểu diễn, ta có các cặp khác nhau và một quan hệ tương đương giữa chúng. Ở tầng giá trị số hữu tỉ, hai biểu thức chỉ cùng một số.

Đây là ý tưởng hữu ích khi làm việc với chuẩn hóa dữ liệu, biểu diễn biểu thức và các đối tượng có nhiều cách ghi.

## 8. Mối liên hệ giữa bằng nhau, bao hàm và tương đương logic

Các loại quan hệ không được đánh đồng, nhưng có thể liên kết bằng những phát biểu chính xác.

### 8.1. Từ bằng nhau của tập đến tương đương của điều kiện thuộc

Công thức:

\[
A=B
\Leftrightarrow
\forall x,\quad(x\in A\Leftrightarrow x\in B)
\]

có hai tầng:

- `A=B` là phát biểu về hai tập hợp.
- `x ∈ A ⇔ x ∈ B` là tương đương giữa hai phát biểu về một phần tử.

Hai tập bằng nhau chính vì điều kiện thuộc của chúng giống nhau với mọi phần tử.

### 8.2. Từ bao hàm đến kéo theo

Tương tự:

\[
A\subseteq B
\Leftrightarrow
\forall x,\quad(x\in A\Rightarrow x\in B).
\]

Tập con tương ứng với một chiều kéo theo. Bằng nhau của tập tương ứng với cả hai chiều.

Sơ đồ suy luận:

```text
A ⊆ B        ↔ mọi x: nếu x ∈ A thì x ∈ B
A = B        ↔ mọi x: x ∈ A khi và chỉ khi x ∈ B
A = B        ↔ A ⊆ B và B ⊆ A
```

### 8.3. Ví dụ chứng minh bằng định nghĩa

Đặt:

\[
A=\{n\in\mathbb{Z}\mid n\text{ chẵn}\},
\]

và:

\[
B=\{2k\mid k\in\mathbb{Z}\}.
\]

Để chứng minh `A=B`:

- Nếu `n ∈ A`, `n` chẵn nên tồn tại số nguyên `k` với `n=2k`. Do đó `n ∈ B`.
- Nếu `n ∈ B`, tồn tại số nguyên `k` với `n=2k`. Theo định nghĩa, `n` chẵn, nên `n ∈ A`.

Hai chiều cho `A ⊆ B` và `B ⊆ A`; vì vậy `A=B`.

Chứng minh này không dựa vào việc liệt kê vài số chẵn đầu tiên. Nó dùng một phần tử tùy ý và định nghĩa của số chẵn.

## 9. Ví dụ trong phần mềm: kiểm tra quyền được yêu cầu

Giả sử:

- `G` là tập quyền đã cấp cho một người dùng.
- `R` là tập quyền mà thao tác yêu cầu.

Ví dụ:

\[
G=\{\text{read},\text{write},\text{export}\},
\qquad
R=\{\text{read},\text{write}\}.
\]

Để cho phép thao tác khi mọi quyền được yêu cầu đều đã cấp, dùng:

\[
R\subseteq G.
\]

Không dùng `R ∈ G`, vì phần tử của `G` là từng quyền, còn `R` là một tập quyền. Cũng không cần yêu cầu `R=G`, vì người dùng có thể có thêm quyền ngoài những quyền thao tác này cần.

### 9.1. Ba yêu cầu khác nhau

| Yêu cầu | Công thức |
|---|---|
| Người dùng có quyền đọc | `read ∈ G` |
| Người dùng có đầy đủ các quyền thao tác yêu cầu | `R ⊆ G` |
| Người dùng có đúng tập quyền được yêu cầu, không thêm quyền khác | `G = R` |
| Không có quyền đã cấp nào vượt ngoài danh sách cho phép `L` | `G ⊆ L` |

Hướng của bao hàm phải xuất phát từ ý nghĩa yêu cầu. Đảo chiều có thể làm hệ thống kiểm tra sai chính sách.

### 9.2. Hai vai trò tương đương quyền vẫn có thể khác tên

Gọi `permissions(r)` là tập quyền của vai trò `r`. Có thể định nghĩa:

\[
r_1\sim r_2
\Leftrightarrow
\operatorname{permissions}(r_1)
=
\operatorname{permissions}(r_2).
\]

Hai vai trò có tên khác nhau có thể tương đương theo tập quyền hiện tại. Điều đó chưa nói chúng giống nhau về tên, lịch sử, cách quản lý hoặc các thuộc tính khác.

Tiêu chí tương đương phải đi cùng mục tiêu đang xét.

### 9.3. Trường hợp không yêu cầu quyền nào

Nếu `R=∅`, điều kiện `R ⊆ G` luôn đúng. Điều này có nghĩa thao tác không yêu cầu quyền nào theo mô hình này.

Nếu hệ thống vẫn bắt buộc đăng nhập hoặc kiểm tra trạng thái tài khoản, cần thêm những điều kiện đó. Bao hàm tập quyền không tự bao trùm mọi quy tắc bảo mật của ứng dụng.

## 10. Cách chọn ký hiệu trước khi viết công thức

Thực hiện theo thứ tự:

1. **Xác định loại đối tượng.** Đang so sánh phần tử, tập, dãy, số hay phát biểu?
2. **Viết câu bằng lời.** “Thuộc”, “mọi phần tử”, “chính là cùng đối tượng” hay “cùng điều kiện đúng sai”?
3. **Chọn quan hệ.** Dùng `∈`, `⊆`, `=`, `⇔` hoặc một quan hệ đã định nghĩa.
4. **Kiểm tra chiều.** Nếu là bao hàm hoặc kéo theo, đảo hai vế có làm đổi nghĩa không?
5. **Thử trường hợp biên.** Tập rỗng, hai tập bằng nhau, tập chứa tập và hai phát biểu cùng sai.
6. **Nêu tiêu chí nếu dùng tương đương.** Cùng độ dài, cùng phần dư, cùng tập quyền hay tương đương logic?

Ví dụ, câu “mọi phần tử của `A` đều thuộc `B`” dẫn đến `A ⊆ B`. Câu “`A` là một trong các nhóm được lưu trong `C`” dẫn đến `A ∈ C`, nếu các phần tử của `C` chính là các nhóm.

Hình ảnh “nằm trong” bằng lời chưa đủ để chọn ký hiệu; cần xác định tầng đối tượng.

## 11. Những suy luận đúng và sai thường gặp

| Giả định | Kết luận | Đánh giá |
|---|---|---|
| `x ∈ A` và `A ⊆ B` | `x ∈ B` | Đúng |
| `A ⊆ B` và `B ⊆ C` | `A ⊆ C` | Đúng |
| `A ⊆ B` và `B ⊆ A` | `A = B` | Đúng |
| `A ⊆ B` | `B ⊆ A` | Không đúng nói chung |
| `x ∈ A` và `A ∈ B` | `x ∈ B` | Không đúng nói chung |
| `|A| = |B|` | `A = B` | Không đúng nói chung |
| `P ⇔ Q` | `P ⇒ Q` | Đúng |
| `P ⇒ Q` | `P ⇔ Q` | Không đúng nói chung |
| `a ∼ b` theo một tiêu chí | `a = b` | Không đúng nói chung |
| `a ∼ b`, `b ∼ c` và `∼` là quan hệ tương đương | `a ∼ c` | Đúng |

Bảng không thay thế định nghĩa. Nó là cách tự kiểm tra nhanh xem mình có đang dùng nhầm tính chất của một quan hệ cho quan hệ khác hay không.

## 12. Bài tập tự kiểm tra

### Bài 1 — Phần tử và tập con

Cho:

\[
A=\{1,2,\{1\}\}.
\]

Hãy đánh giá:

1. `1 ∈ A`.
2. `{1} ∈ A`.
3. `{1} ⊆ A`.
4. `{{1}} ⊆ A`.

**Gợi ý trả lời:** cả bốn đều đúng. Ở câu thứ hai, tập `{1}` được ghi trực tiếp như một phần tử của `A`. Ở câu thứ tư, phần tử duy nhất của vế trái là `{1}`, và phần tử đó thuộc `A`.

### Bài 2 — Tập rỗng

Cho `B={∅}`. Có đúng là `B=∅` không? Các phát biểu `∅ ∈ B` và `∅ ⊆ B` thế nào?

**Gợi ý trả lời:** `B≠∅` vì `B` có một phần tử. Cả `∅ ∈ B` và `∅ ⊆ B` đều đúng, nhưng vì hai lý do khác nhau: một bên theo danh sách phần tử, một bên theo tính chất tập rỗng là tập con của mọi tập.

### Bài 3 — Bao hàm và bằng nhau

Cho `A ⊆ B`. Cần thêm điều kiện bao hàm nào để kết luận `A=B`?

**Gợi ý trả lời:** cần `B ⊆ A`. Một chiều bao hàm chỉ bảo đảm không có phần tử của `A` nằm ngoài `B`.

### Bài 4 — Phản ví dụ cho cùng kích thước

Hãy cho hai tập hữu hạn có cùng số phần tử nhưng khác nhau.

**Gợi ý trả lời:** `{a,b}` và `{a,c}` với `b≠c`, `a,b,c` phân biệt. Mỗi tập có hai phần tử nhưng thành phần khác nhau.

### Bài 5 — Kéo theo hay tương đương?

Với `n ∈ ℤ`, phát biểu “`n` chia hết cho `6` khi và chỉ khi `n` chia hết cho `3`” có đúng không?

**Gợi ý trả lời:** sai. Chia hết cho `6` kéo theo chia hết cho `3`, nhưng chiều ngược sai với `n=3`.

### Bài 6 — Hai phát biểu cùng sai

Nếu `P` và `Q` đều sai trong một trường hợp cụ thể, `P ⇔ Q` đúng hay sai ở trường hợp đó? Có đủ để kết luận hai công thức tương đương với mọi cách gán không?

**Gợi ý trả lời:** `P ⇔ Q` đúng ở trường hợp đó. Chưa đủ để kết luận tương đương tổng quát; còn phải xét các trường hợp khác trong phạm vi cần chứng minh.

### Bài 7 — Đồng dư khác bằng nhau

Vì sao `12 ≡ 2 (mod 5)` đúng nhưng `12=2` sai?

**Gợi ý trả lời:** `12−2=10` chia hết cho `5`, nên hai số đồng dư modulo `5`. Chúng vẫn là hai số nguyên khác nhau.

### Bài 8 — Chọn đúng điều kiện quyền

Một thao tác cần tập quyền `R={read}`. Người dùng có `G={read,write}`. Nếu chính sách yêu cầu có đủ quyền cần thiết, có nên dùng `R=G` không?

**Gợi ý trả lời:** dùng `R ⊆ G`. Dấu bằng sẽ từ chối người dùng chỉ vì họ có thêm quyền `write`, làm thay đổi chính sách đã nêu.

## 13. Gắn ký hiệu với cách lập luận

Quan hệ thuộc làm việc với tư cách phần tử. Bao hàm tập hợp nói về mọi phần tử theo một chiều. Bằng nhau của tập hợp cần cả hai chiều. Tương đương logic yêu cầu hai điều kiện có cùng giá trị đúng sai trong phạm vi đang xét. Tương đương giữa các đối tượng cần một tiêu chí được định nghĩa rõ.

Khi học chứng minh, những phân biệt này cho bạn điểm bắt đầu cụ thể: lấy phần tử tùy ý để chứng minh tập con, chứng minh hai chiều để có bằng nhau hoặc tương đương, và tìm đúng loại phản ví dụ để bác bỏ. Khi mô hình hóa phần mềm, chúng giúp giữ đúng ý nghĩa của yêu cầu trước khi chuyển sang cấu trúc dữ liệu và thuật toán.
