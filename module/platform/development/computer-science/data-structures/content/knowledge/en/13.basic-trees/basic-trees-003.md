# Độ sâu, chiều cao, bậc của nút và quy ước tính chiều cao

## 1. Vì sao ba đại lượng này quan trọng?

Trong một hệ thống thư mục, tệp nằm sâu bao nhiêu cấp tính từ thư mục gốc? Trong cây biểu thức, cần đi qua tối đa bao nhiêu lớp lời gọi để tính kết quả? Trong một cây tìm kiếm, một nút có bao nhiêu nhánh con, và thao tác tìm khóa có thể đi qua bao nhiêu cạnh?

Đó là ba loại câu hỏi khác nhau:

- **Độ sâu** (*depth*) đo khoảng cách **từ gốc xuống một nút**.
- **Chiều cao** (*height*) đo đường đi dài nhất **từ một nút xuống một nút lá**.
- **Bậc của nút** (*degree* trong cây có gốc) là **số con trực tiếp** của nút.

Trong chương **Cây cơ bản** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, việc phân biệt các đại lượng này là nền tảng để học cây tìm kiếm nhị phân, heap, các phép duyệt DFS/BFS và các cấu trúc phân cấp. Giống như khi chọn mảng, danh sách liên kết, stack, queue, bảng băm hay cách biểu diễn đồ thị, ta cần nắm **bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ** thay vì suy luận chỉ dựa vào hình vẽ.

Đặc biệt, tài liệu và thư viện có thể dùng **hai quy ước chiều cao**: đếm **số cạnh** hoặc đếm **số nút** trên đường dài nhất. Nếu không ghi rõ quy ước, hai đáp án khác nhau một đơn vị có thể đều đúng trong ngữ cảnh của chúng.

**Sau bài học, bạn có thể:**

1. Xác định gốc, cha, con, nút lá, đường đi và các tầng của cây có gốc.
2. Tính đúng `depth(v)`, `height(v)` và `degree(v)` trên một ví dụ cụ thể.
3. Chuyển đổi giữa quy ước đếm cạnh và đếm nút, kể cả cây rỗng.
4. Giải thích quan hệ giữa chiều cao, độ sâu lớn nhất, độ phân nhánh và chi phí duyệt/tìm kiếm.
5. Cài thuật toán BFS và xử lý từ con lên cha để tính các đại lượng, kèm kiểm tra tính hợp lệ của cây.

## 2. Đặc tả cây có gốc trước khi tính toán

Một **cây có gốc** (*rooted tree*) hữu hạn gồm các nút và liên kết cha–con, thỏa các điều kiện:

1. Có đúng một nút **gốc** (*root*) nếu cây không rỗng.
2. Mỗi nút khác gốc có **đúng một cha**; gốc không có cha.
3. Từ gốc đến mỗi nút có **đúng một đường đi** theo liên kết cha–con.
4. Không có chu trình và không có nút nằm ngoài thành phần của gốc.

Trong biểu diễn bằng danh sách con, mỗi nút `u` có danh sách `children(u)`. Các con có thể được lưu theo thứ tự trái–phải để phục vụ thuật toán, nhưng **độ sâu, chiều cao và bậc** không phụ thuộc vào việc các anh chị em được xếp theo thứ tự nào.

**Thuật ngữ cơ bản:**

| Thuật ngữ | Nghĩa |
| --- | --- |
| Gốc (*root*) | Nút không có cha |
| Cha (*parent*) | Nút đứng ngay trước trên đường từ gốc |
| Con (*child*) | Nút nằm ngay sau một liên kết từ cha |
| Anh chị em (*siblings*) | Các nút có cùng cha |
| Tổ tiên (*ancestor*) | Nút nằm trên đường từ gốc tới nút đang xét |
| Hậu duệ (*descendant*) | Nút nằm trong cây con phía dưới nút đang xét |
| Nút lá (*leaf*) | Nút **không có con** |
| Nút trong (*internal node*) | Nút **có ít nhất một con** |
| Cây con gốc `v` (*subtree*) | Nút `v` cùng toàn bộ hậu duệ của nó |
| Đường đi (*path*) | Dãy các nút nối tiếp qua các cạnh |

Một **cây rỗng** (*empty tree*) có `0` nút và không có gốc. Đây là trường hợp hữu ích khi định nghĩa hàm đệ quy, nhưng các đại lượng của **một nút** không có ý nghĩa nếu nút đó không tồn tại.

### 2.1. Số cạnh và số nút trên một đường đi

Ví dụ đường đi:

```text
A ──► B ──► F ──► H
```

Đường này có **4 nút** nhưng **3 cạnh**. Mọi đường đi đơn chứa `q≥1` nút có đúng `q-1` cạnh. Chính quan hệ này tạo ra hai quy ước chiều cao khác nhau đúng **1** với cây không rỗng.

## 3. Một cây ví dụ dùng xuyên suốt bài

Xét cây có gốc `A`:

```text
                 A
               / | \
              B  C  D
             / \     \
            E   F     G
                 \
                  H
```

Các quan hệ con:

```text
A: [B, C, D]
B: [E, F]
C: []
D: [G]
E: []
F: [H]
G: []
H: []
```

Có **8 nút** và **7 cạnh**. `A` là gốc; `E`, `C`, `G` và `H` là nút lá. Ví dụ `F` là cha của `H`; `B` là tổ tiên của `H` nhưng **không** là cha trực tiếp của `H`.

Đường dài nhất bắt đầu từ gốc là `A → B → F → H`, gồm **3 cạnh** và **4 nút**.

Ta sẽ dùng quy ước mặc định sau, trừ khi ghi rõ khác:

> **Độ sâu gốc bằng 0; chiều cao tính bằng số cạnh; nút lá có chiều cao 0; cây rỗng có chiều cao -1.**

Đây là **quy ước của bài học**, không phải quy tắc bắt buộc của mọi tài liệu hoặc API.

## 4. Độ sâu của nút: khoảng cách từ gốc

### 4.1. Định nghĩa theo số cạnh

Với gốc `r`:

\[
\operatorname{depth}(r)=0.
\]

Với mọi nút `v` khác gốc, có cha `p`:

\[
\operatorname{depth}(v)=\operatorname{depth}(p)+1.
\]

Tương đương, `depth(v)` là **số cạnh** trên đường đi duy nhất từ gốc đến `v`.

Áp dụng cho cây ví dụ:

| Nút | Đường từ gốc | Độ sâu tính theo cạnh |
| --- | --- | ---: |
| `A` | `A` | 0 |
| `B` | `A → B` | 1 |
| `C` | `A → C` | 1 |
| `D` | `A → D` | 1 |
| `E` | `A → B → E` | 2 |
| `F` | `A → B → F` | 2 |
| `G` | `A → D → G` | 2 |
| `H` | `A → B → F → H` | 3 |

**Nút sâu nhất** ở đây là `H` với độ sâu `3`. Độ sâu không đo “cây con phía dưới còn bao nhiêu tầng”; nó chỉ đo vị trí **so với gốc**.

### 4.2. Tầng (*level*) không phải lúc nào cũng đánh số giống nhau

Có hai cách thường gặp:

- **Đánh số tầng từ 0:** `level(v)=depth(v)`. Gốc thuộc tầng `0`.
- **Đánh số tầng từ 1:** `level(v)=depth(v)+1`. Gốc thuộc tầng `1`.

Ví dụ `F` có độ sâu `2`, thuộc tầng `2` nếu đếm từ `0` và thuộc tầng `3` nếu đếm từ `1`.

| Vị trí | Depth (gốc 0) | Level bắt đầu 0 | Level bắt đầu 1 |
| --- | ---: | ---: | ---: |
| Gốc `A` | 0 | 0 | 1 |
| `B`, `C`, `D` | 1 | 1 | 2 |
| `E`, `F`, `G` | 2 | 2 | 3 |
| `H` | 3 | 3 | 4 |

Nếu đề yêu cầu “số tầng của cây”, phải hỏi rõ là **số lượng tầng** hay **chỉ số tầng lớn nhất**. Cây trên có **4 tầng** theo số lượng, nhưng tầng sâu nhất có chỉ số **3** khi bắt đầu từ 0.

### 4.3. Độ sâu khi thay đổi gốc

Độ sâu phụ thuộc nút nào được chọn làm gốc. Nếu giữ cùng các cạnh nhưng chọn gốc khác và định hướng lại quan hệ cha–con, độ sâu các nút có thể thay đổi.

Ví dụ đường `A–B–F–H`: với gốc `A`, `depth(H)=3`; nếu chọn `H` làm gốc, `depth(A)=3` và các nhánh khác cũng phải định hướng lại.

Không được tính độ sâu theo một “gốc mặc định” chưa được xác định khi dữ liệu chỉ là đồ thị vô hướng.

## 5. Chiều cao của một nút: đường đi xuống lá xa nhất

### 5.1. Quy ước đếm cạnh

Chiều cao tính bằng cạnh của nút `v` là **số cạnh lớn nhất trên một đường đi từ `v` xuống bất kỳ nút lá nào thuộc cây con gốc `v`**:

\[
h_e(v)=
\begin{cases}
0, & \text{nếu }v\text{ là lá},\\
1+\max\limits_{c\in children(v)}h_e(c), & \text{nếu }v\text{ có con}.
\end{cases}
\]

Hậu tố `e` viết tắt cho *edges*. Trong một cây có gốc hợp lệ, mọi nút đều nằm trên ít nhất một đường đi đến lá nên công thức trên xác định được chiều cao cho mọi nút tồn tại.

Ví dụ:

- `H` là lá ⇒ `h_e(H)=0`.
- `F` có con `H` ⇒ `h_e(F)=1+0=1`.
- `B` có `E` cao `0` và `F` cao `1` ⇒ `h_e(B)=1+max(0,1)=2`.
- `D` có `G` cao `0` ⇒ `h_e(D)=1`.
- `A` có `B` cao `2`, `C` cao `0` và `D` cao `1` ⇒ `h_e(A)=1+max(2,0,1)=3`.

Chiều cao tính từ **nút đi xuống**, còn độ sâu tính **từ gốc đi xuống nút**.

### 5.2. Chiều cao của cây

Trong cây không rỗng có gốc `r`:

\[
H_e(T)=h_e(r).
\]

Vì đường đi dài nhất từ gốc sẽ kết thúc ở một lá, ta có:

\[
\boxed{H_e(T)=\max_{v\in T}\operatorname{depth}(v)}.
\]

Với cây ví dụ: `H_e(T)=3` và độ sâu lớn nhất cũng bằng `3`.

**Không phải chiều cao của mọi nút đều bằng độ sâu lớn nhất của cây trừ độ sâu nút đó.** Chẳng hạn `C` có `depth(C)=1` và `height(C)=0`, trong khi `H_e(T)-depth(C)=3-1=2`. Sự khác nhau xuất hiện vì nhánh dưới `C` không dài như nhánh đi qua `B`.

### 5.3. Bảng chiều cao và độ sâu đầy đủ

| Nút | Depth (cạnh) | Height (cạnh) | Nhận xét |
| --- | ---: | ---: | --- |
| `A` | 0 | 3 | Gốc, đường sâu nhất xuống `H` |
| `B` | 1 | 2 | Nhánh `B → F → H` |
| `C` | 1 | 0 | Nút lá |
| `D` | 1 | 1 | Nhánh `D → G` |
| `E` | 2 | 0 | Nút lá |
| `F` | 2 | 1 | Nhánh `F → H` |
| `G` | 2 | 0 | Nút lá |
| `H` | 3 | 0 | Nút lá sâu nhất |

Chú ý `B`, `C` và `D` **cùng độ sâu 1** nhưng có chiều cao lần lượt **2, 0, 1**. Ngược lại, `E`, `C`, `G`, `H` đều cao `0` dù độ sâu khác nhau.

## 6. Hai quy ước tính chiều cao: đếm cạnh và đếm nút

Đây là phần cần thống nhất ngay khi đọc đề bài hoặc thiết kế API.

### 6.1. Quy ước A — Chiều cao theo số cạnh

Quy ước được dùng ở các phần trước:

- **Nút lá:** chiều cao `0`.
- **Cây một nút:** chiều cao `0`.
- **Cây không rỗng:** chiều cao là số cạnh dài nhất từ gốc đến lá.
- **Cây rỗng:** thường quy ước chiều cao `-1` để giữ công thức đệ quy.

Ví dụ với gốc `A` và đường sâu nhất `A → B → F → H`:

```text
4 nút và 3 cạnh:
A ─── B ─── F ─── H

height_edges(A) = 3
height_edges(H) = 0
height_edges(empty_tree) = -1    (theo quy ước đã chọn)
```

### 6.2. Quy ước B — Chiều cao theo số nút

Một tài liệu khác có thể định nghĩa chiều cao là **số nút lớn nhất** trên đường đi từ nút đang xét đến một lá:

- **Nút lá:** chiều cao `1`.
- **Cây một nút:** chiều cao `1`.
- **Cây rỗng:** thường quy ước chiều cao `0`.

Với nút không rỗng:

\[
h_n(v)=
\begin{cases}
1, & \text{nếu }v\text{ là lá},\\
1+\max\limits_{c\in children(v)}h_n(c), & \text{nếu }v\text{ có con}.
\end{cases}
\]

Với nút thực sự tồn tại:

\[
\boxed{h_n(v)=h_e(v)+1}.
\]

Ví dụ `h_n(A)=4` và `h_n(H)=1`.

### 6.3. Quy ước cây rỗng phải được ghi riêng

Cho `T=∅` không có gốc:

| Trường hợp | Quy ước đếm cạnh | Quy ước đếm nút |
| --- | ---: | ---: |
| Cây rỗng | Thường `-1` | Thường `0` |
| Cây có đúng một nút | `0` | `1` |
| Cây sâu nhất 3 cạnh | `3` | `4` |
| Nút lá tồn tại | `0` | `1` |

Có tài liệu chọn **chiều cao cây rỗng bằng `0` ngay cả khi dùng số cạnh cho cây không rỗng**. Đây là quy ước API hợp lệ nếu được nêu rõ, nhưng công thức đệ quy cần xử lý cây rỗng riêng. Một số tài liệu dùng “chiều cao của nút rỗng/null” bằng `-1` để làm **giá trị nền**; nút `null` không phải nút dữ liệu thực.

Không thể mặc nhiên trả `0` cho cả **cây rỗng** và **cây một nút** rồi suy ra mọi phép tính bằng cùng công thức mà không kiểm tra trường hợp biên.

### 6.4. Cách đọc đề không bị lệch một đơn vị

Khi gặp bài toán về chiều cao, hãy xác nhận lần lượt:

1. Đề nói **số cạnh**, **số nút** hay **số tầng**?
2. Gốc được quy định depth bằng `0` hay level bằng `1`?
3. Chiều cao **nút lá** bằng `0` hay `1`?
4. Chiều cao **cây rỗng** bằng `-1`, `0` hay không xác định?
5. Kết quả cần là chiều cao **của cây**, **của nút cụ thể** hay độ sâu lớn nhất của toàn cây?

Chỉ cần kiểm tra **cây rỗng**, **cây một nút** và **một cạnh nối hai nút** là có thể nhận diện hầu hết sai khác quy ước.

## 7. Bậc của nút: số con trực tiếp

### 7.1. Định nghĩa trong cây có gốc

Với nút `v`:

\[
\boxed{\operatorname{degree}(v)=|children(v)|}.
\]

Trong cây ví dụ:

| Nút | Các con trực tiếp | Bậc |
| --- | --- | ---: |
| `A` | `B, C, D` | 3 |
| `B` | `E, F` | 2 |
| `C` | Không có | 0 |
| `D` | `G` | 1 |
| `E` | Không có | 0 |
| `F` | `H` | 1 |
| `G` | Không có | 0 |
| `H` | Không có | 0 |

**Lá có bậc 0**. Nút chỉ có **một con** là nút trong với bậc `1`, không phải nút lá. Gốc `A` có bậc `3` nhưng độ sâu `0`; đây là hai khái niệm độc lập.

### 7.2. Bậc của cây là gì?

Một quy ước phổ biến định nghĩa **bậc của cây có gốc** là **bậc lớn nhất trong các nút**:

\[
\operatorname{degree}(T)=\max_{v\in T}\operatorname{degree}(v).
\]

Trong ví dụ, `degree(T)=3` vì gốc `A` có ba con. Với cây rỗng, phép lấy `max` không có tập nút để xét; thư viện có thể trả `0` theo quy ước hoặc coi đại lượng không xác định.

**Không nhầm:** “cây bậc tối đa 3” chỉ nói mỗi nút có **không quá 3 con**, không nói mọi nút đều có đúng 3 con.

### 7.3. Cây nhị phân và cây `b`-phân

**Cây nhị phân** (*binary tree*) có tối đa **hai vị trí con** cho mỗi nút: con trái và con phải. Một nút có thể có:

- Không con (bậc 0).
- Chỉ một con (bậc 1).
- Cả hai con (bậc 2).

“Cây nhị phân” **không đồng nghĩa** với “mọi nút trong đều có hai con”. Một **cây nhị phân đầy đủ theo nghĩa *full/strict*** thường yêu cầu mỗi nút có `0` hoặc `2` con; một **cây hoàn hảo** (*perfect*) còn yêu cầu tất cả lá nằm cùng độ sâu.

Trong cây nhị phân, **con trái và con phải có vai trò khác nhau** khi cài BST, heap hoặc biểu thức toán học. Khi tính **bậc**, ta chỉ đếm có bao nhiêu con thực sự tồn tại, không đếm ô con `null` như nút dữ liệu.

### 7.4. Phân biệt bậc trong cây có gốc và bậc đồ thị vô hướng

Trong lý thuyết đồ thị, **bậc của một đỉnh** trên đồ thị **vô hướng** là số cạnh kề đỉnh đó. Nếu chuyển cây có gốc sang đồ thị vô hướng:

- **Gốc:** bậc đồ thị bằng số con.
- **Nút khác gốc:** bậc đồ thị bằng số con **cộng 1 cạnh nối tới cha**.

Ví dụ `F` có **một con** là `H`, nên bậc trong cây có gốc là `1`; nhưng xét như đỉnh của đồ thị vô hướng, `F` kề cả `B` và `H` nên bậc đồ thị là `2`.

Nếu biểu diễn các cạnh có hướng **cha → con**:

- Gốc có `in-degree = 0`.
- Mỗi nút khác gốc có `in-degree = 1`.
- `out-degree(v) = số con(v)`.

Không được lấy nhầm **bậc đồ thị** để tính độ phân nhánh của cây có gốc.

## 8. Những quan hệ quan trọng giữa depth, height và degree

### 8.1. Số cạnh bằng tổng số con

Với một cây không rỗng có `n` nút:

\[
|E|=n-1.
\]

Vì mỗi nút trừ gốc có đúng **một cạnh nối từ cha tới**, mọi cạnh được đếm đúng một lần trong tổng bậc cha–con:

\[
\boxed{\sum_{v\in T}\operatorname{degree}(v)=n-1}.
\]

Kiểm tra cây ví dụ:

\[
3+2+0+1+0+1+0+0=7=8-1.
\]

Đây là phép kiểm tra bất biến rất hữu ích khi tự cài cây. Tuy nhiên, **chỉ tổng bậc bằng `n-1` không đủ chứng minh cấu trúc là cây**: một đồ thị có chu trình ở một phần và phần khác rời gốc vẫn có thể trùng số cạnh. Cần kiểm tra thêm **không chu trình** và **mọi nút đều đến được từ gốc**.

### 8.2. Số lá và số nút trong

Với một cây không rỗng:

\[
n=n_{\text{leaf}}+n_{\text{internal}}.
\]

Trong ví dụ, lá là `C, E, G, H` nên `n_leaf=4`; nút trong là `A, B, D, F` nên `n_internal=4`.

**Cẩn thận cây một nút:** nút gốc đồng thời là **lá**, vì nó không có con. Không phải cứ là gốc thì bắt buộc là nút trong.

### 8.3. Quan hệ depth và height trên một nút

Với quy ước cả hai đo bằng **cạnh**:

\[
\operatorname{depth}(v)+h_e(v)\le H_e(T).
\]

**Vì sao đúng?** Ghép đường từ gốc đến `v` (có `depth(v)` cạnh) với đường dài nhất từ `v` tới lá của cây con `v` (có `h_e(v)` cạnh), ta nhận một đường từ gốc xuống lá. Nó không thể dài hơn đường sâu nhất của toàn cây.

Với `F`: `depth(F)=2`, `h_e(F)=1`, tổng bằng `3=H_e(T)`. Với `C`: `depth(C)=1`, `h_e(C)=0`, tổng chỉ bằng `1<3`.

Đẳng thức đúng khi cây con của `v` chứa **một lá sâu nhất toàn cây**.

### 8.4. Chiều cao và đường kính khác nhau

**Chiều cao cây có gốc** là độ dài lớn nhất từ **gốc tới lá**. **Đường kính** (*diameter*) của cây vô hướng tương ứng là số cạnh trên **đường ngắn nhất dài nhất giữa hai nút bất kỳ**.

Nếu `H=H_e(T)`:

\[
H\le\operatorname{diameter}(T)\le 2H
\]

với cây không rỗng và chiều cao tính bằng cạnh. Đường dài nhất giữa hai nút có thể đi **từ lá nhánh trái qua tổ tiên chung rồi tới lá nhánh phải**, chứ không bắt buộc bắt đầu ở gốc.

Trong cây ví dụ, đường `H → F → B → A → D → G` có **5 cạnh**. Vậy đường kính bằng **5**, trong khi chiều cao gốc `A` chỉ bằng **3**. Không được thay một đại lượng bằng đại lượng kia.

## 9. Bậc tối đa và chiều cao giới hạn số nút như thế nào?

Giả sử **mỗi nút có tối đa `b` con** và gốc có độ sâu `0`. Số nút tối đa tại độ sâu `i` là `b^i`; tổng số nút tối đa của cây cao `h` cạnh:

\[
n\le\sum_{i=0}^{h}b^i.
\]

Nếu `b\ge2`:

\[
\boxed{n\le\frac{b^{h+1}-1}{b-1}}.
\]

Nếu `b=1`, cấu trúc chỉ là một chuỗi và `n\le h+1`. Với một cây thực sự có chiều cao đúng `h`, đường đi sâu nhất đã gồm `h+1` nút nên `n\ge h+1`.

### 9.1. Cây nhị phân

Với `b=2`:

\[
n\le2^{h+1}-1.
\]

Một cây nhị phân **hoàn hảo** cao `h` cạnh đạt dấu bằng, vì mọi vị trí ở từng tầng đều có nút:

| Chiều cao theo cạnh `h` | Tối đa số nút `2^(h+1)-1` |
| ---: | ---: |
| 0 | 1 |
| 1 | 3 |
| 2 | 7 |
| 3 | 15 |
| 4 | 31 |

Do đó với `n` nút trong cây nhị phân bất kỳ, chiều cao `h` phải thỏa:

\[
h\ge\left\lceil\log_2(n+1)\right\rceil-1.
\]

**Đây là cận dưới, không phải cận trên.** Chỉ biết “mỗi nút tối đa hai con” **không đủ** để kết luận `h=O(\log n)`.

### 9.2. Cây dây và cây cân đối

Hai cây đều có 7 nút:

```text
Cây suy biến dạng chuỗi:      Cây nhị phân hoàn hảo:

A                                      A
 \                                   /   \
  B                                 B     C
   \                               / \   / \
    C                             D   E F   G
     \
      D
       \
        E
         \
          F
           \
            G

height_edges = 6                  height_edges = 2
max_degree = 1                    max_degree = 2
```

Với `n` nút trong cây dây, `h=n-1`. Với những họ cây được giữ cân đối đủ tốt, `h` có thể ở bậc `O(\log n)`. Hình dạng cây và **bất biến cân bằng** mới tạo ra bảo đảm về chiều cao, không phải chỉ con số bậc tối đa.

### 9.3. Đánh đổi khi bậc lớn

Một gốc có nhiều con có thể làm **chiều cao nhỏ** nhưng **độ rộng tầng lớn**. Với cây sao gồm 1 gốc và `n-1` lá:

- `height_edges(root)=1` khi `n>1`.
- `degree(root)=n-1`.
- BFS có thể phải giữ `n-1` nút trong queue.

Vì vậy chiều cao thấp **không bảo đảm** mọi thuật toán chỉ cần ít bộ nhớ: DFS phụ thuộc độ sâu đường xử lý, còn BFS thường phụ thuộc số nút chờ ở các tầng rộng.

## 10. Tính độ sâu bằng BFS và chiều cao bằng duyệt từ dưới lên

Để tính **depth**, ta bắt đầu từ gốc và lan xuống theo quan hệ cha–con. **Queue BFS** rất trực tiếp: khi biết độ sâu `u`, đặt `depth(child)=depth(u)+1`.

Để tính **height**, phải biết chiều cao các con **trước khi** tính chiều cao cha. Có thể dùng **postorder DFS** hoặc lấy thứ tự BFS rồi xử lý **ngược lại**; trong một cây, con luôn được BFS ghi sau cha, vì vậy quét ngược bảo đảm con được xử lý trước.

### 10.1. Giả mã

```text
ANALYZE_TREE(children, root):
    yêu cầu: dữ liệu mô tả một cây có gốc hữu hạn, hợp lệ

    depth[root] = 0
    queue = [root]
    order = []

    while queue còn phần tử:
        u = lấy từ đầu queue
        đưa u vào cuối order
        for mỗi v trong children[u]:
            depth[v] = depth[u] + 1
            đưa v vào cuối queue

    for u trong order theo thứ tự đảo ngược:
        degree[u] = số con của u
        if degree[u] == 0:
            height[u] = 0
        else:
            height[u] = 1 + max(height[v] cho v thuộc children[u])

    return depth, degree, height
```

**Bất biến BFS:** trước khi xử lý một nút `u`, độ sâu của `u` đã được xác định đúng từ gốc. **Bất biến quét ngược:** khi tính `height[u]`, mọi `height[v]` của các con `v` đã có sẵn.

## 11. Cài đặt Python có kiểm tra cây hợp lệ

Ví dụ dùng map `node → danh sách con`. Mọi nút phải là **khóa** của map, kể cả nút lá có danh sách con rỗng. Nhãn nút cần hashable; ví dụ dùng chuỗi.

```python
from collections import deque


def analyze_rooted_tree(children, root):
    """
    Tính depth, height (đếm cạnh) và degree (số con).
    Mọi nút phải có khóa trong children.
    Chỉ chấp nhận một cây có gốc, không có chu trình và
    không có nút dùng chung giữa hai cha.
    """
    if root not in children:
        raise ValueError("Không tìm thấy nút gốc")

    depth = {root: 0}
    parent = {root: None}
    order = []
    queue = deque([root])

    # Duyệt từ trên xuống, đồng thời xác thực liên kết cha-con.
    while queue:
        u = queue.popleft()
        order.append(u)

        for v in children[u]:
            if v not in children:
                raise ValueError(f"Nút con {v!r} chưa được khai báo")
            if v in parent:
                raise ValueError(
                    f"Nút {v!r} bị lặp, nhiều cha hoặc tạo chu trình"
                )
            parent[v] = u
            depth[v] = depth[u] + 1
            queue.append(v)

    if len(parent) != len(children):
        raise ValueError("Có nút không đến được từ gốc")

    degree = {u: len(children[u]) for u in order}
    height = {}

    # Con luôn xuất hiện sau cha trong thứ tự BFS.
    for u in reversed(order):
        if degree[u] == 0:
            height[u] = 0
        else:
            height[u] = 1 + max(height[v] for v in children[u])

    return {
        "parent": parent,
        "order_bfs": order,
        "depth": depth,
        "height_edges": height,
        "degree": degree,
        "tree_height_edges": height[root],
        "tree_height_nodes": height[root] + 1,
        "max_degree": max(degree.values()),
        "leaves": [u for u in order if degree[u] == 0],
    }


children = {
    "A": ["B", "C", "D"],
    "B": ["E", "F"],
    "C": [],
    "D": ["G"],
    "E": [],
    "F": ["H"],
    "G": [],
    "H": [],
}

info = analyze_rooted_tree(children, "A")
print(info["order_bfs"])
# ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']

for u in info["order_bfs"]:
    print(
        u,
        "depth =", info["depth"][u],
        "height =", info["height_edges"][u],
        "degree =", info["degree"][u],
    )

print(info["tree_height_edges"])  # 3
print(info["tree_height_nodes"])  # 4
print(info["max_degree"])         # 3
print(info["leaves"])             # ['C', 'E', 'G', 'H']
```

### 11.1. Kết quả của chương trình

| Nút | Depth | Height theo cạnh | Degree |
| --- | ---: | ---: | ---: |
| `A` | 0 | 3 | 3 |
| `B` | 1 | 2 | 2 |
| `C` | 1 | 0 | 0 |
| `D` | 1 | 1 | 1 |
| `E` | 2 | 0 | 0 |
| `F` | 2 | 1 | 1 |
| `G` | 2 | 0 | 0 |
| `H` | 3 | 0 | 0 |

**Vì sao cần kiểm tra dữ liệu?** Một map chứa quan hệ cha–con tùy ý có thể mô tả **đồ thị có chu trình**, **nút có nhiều cha** hoặc **nhiều thành phần rời nhau**, không phải cây. Thuật toán tính chiều cao giả định mọi đường đi xuống sẽ kết thúc ở lá; nếu có chu trình, khái niệm chiều cao cây như trên không còn phù hợp.

Hàm minh họa từ chối:

```python
# Nút A quay lại chính nó: có chu trình.
try:
    analyze_rooted_tree({"A": ["A"]}, "A")
except ValueError as error:
    print("Dữ liệu không hợp lệ:", error)

# Hai nút B, C đều có con D: D có hai cha.
try:
    analyze_rooted_tree(
        {"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []},
        "A",
    )
except ValueError as error:
    print("Dữ liệu không hợp lệ:", error)
```

Đây là phép kiểm tra **cấu trúc của dữ liệu đầu vào**, không phải kiểm thử độ phức tạp hay xác nhận kiểu dữ liệu nghiệp vụ của các nhãn.

### 11.2. Phân tích thời gian và bộ nhớ

Gọi `n` là số nút và `e` là số liên kết cha–con được khai báo:

- BFS duyệt mỗi nút và mỗi liên kết một lần: `O(n+e)`.
- Quét ngược để tính chiều cao cũng xét mỗi nút và các con của nó: `O(n+e)`.
- Đối với **cây hợp lệ**, `e=n-1`, nên **tổng thời gian `O(n)`**.
- Các map `depth`, `parent`, `height`, `degree` và danh sách `order` dùng `O(n)` bộ nhớ phụ; queue có thể giữ tới `O(n)` nút trong trường hợp xấu nhất.

Việc tính **chiều cao cây** có thể làm bằng DFS dùng stack theo độ cao `h`, nhưng ví dụ này tính **thông tin cho mọi nút**, nên vẫn cần `O(n)` bộ nhớ để lưu các kết quả. Đừng nhầm bộ nhớ của queue BFS với bộ nhớ của bản thân cây đầu vào.

## 12. Cách khác: tính chiều cao bằng đệ quy hậu tự

Nếu đầu vào đã được chứng minh là cây và chỉ cần **chiều cao của một nút**, có thể định nghĩa một hàm đệ quy rất ngắn:

```python
def height_edges(node, children):
    # Tiền điều kiện: cây hữu hạn, không chu trình,
    # mọi con xuất hiện trong children.
    if not children[node]:
        return 0

    return 1 + max(
        height_edges(child, children)
        for child in children[node]
    )


print(height_edges("A", children))  # 3
print(height_edges("B", children))  # 2
print(height_edges("H", children))  # 0
```

**Vì sao gọi là xử lý hậu tự (*postorder*)?** Muốn tính chiều cao cha, phải xử lý **các con trước**, rồi mới cộng thêm một cạnh. Thuật toán tuân theo công thức:

\[
h_e(v)=1+\max_{c\in children(v)}h_e(c)
\]

cho nút có con. Trong mô hình cây hợp lệ, duyệt toàn bộ một cây con có `s` nút tốn `O(s)` thời gian, với stack lời gọi đệ quy sâu tối đa `O(h+1)` khung theo quy ước chiều cao cạnh.

**Lưu ý Python:** cây quá sâu có thể vượt giới hạn đệ quy của runtime. Với cây suy biến hàng nghìn nút hoặc dữ liệu không được tin cậy, nên cân nhắc DFS/BFS lặp bằng **stack/queue tường minh** và kiểm tra chu trình trước khi tính.

### 12.1. Phiên bản xử lý từ dưới lên mà không gọi đệ quy

Khi cần giữ tiến độ giữa các con hoặc kiểm soát độ sâu đệ quy, có thể dùng **stack khung** chứa `(node, next_child_index)`:

```text
Đẩy khung (root, 0)

Trong khi stack không rỗng:
    lấy khung u ở đỉnh
    nếu u còn con chưa duyệt:
        tăng chỉ số con tiếp theo của u
        đẩy khung của con đó
    ngược lại:
        tính height[u] từ các height[child] đã có
        pop khung u
```

Đây là postorder lặp, hữu ích khi muốn lưu một đường xử lý sâu nhất bằng `O(h)` khung (nếu mỗi khung lưu tiến độ của chính nút). Với đồ thị tùy ý, cần thêm trạng thái đã thăm và phát hiện chu trình; không thể dùng nguyên thuật toán cây như thể mọi nút chỉ có một cha.

## 13. Liên hệ với các cấu trúc dữ liệu khác

### 13.1. Cây tìm kiếm nhị phân (BST)

Với BST không cân bằng, tìm khóa phải đi theo một đường từ gốc xuống; số lần so sánh thường ở bậc `O(h+1)`, với `h` là chiều cao **theo số cạnh**.

- BST suy biến dạng chuỗi với `n` nút: `h=n-1`, nên tìm kiếm có thể `O(n)`.
- BST được giữ cân bằng phù hợp: `h=O(\log n)`, nên tìm kiếm có thể `O(\log n)`.

**Cây là “nhị phân” không tự đồng nghĩa với “cân bằng”**. Điều quyết định chi phí ở đây là chiều cao.

### 13.2. Heap nhị phân

Heap nhị phân thường được biểu diễn bằng **mảng** vì hình dạng cây là **cây nhị phân hoàn chỉnh** (*complete binary tree*): các tầng trước tầng cuối đầy đủ, tầng cuối được điền từ trái sang phải.

Với `n` phần tử, chiều cao theo cạnh của hình dạng này là `⌊log₂ n⌋` khi `n≥1`, tức `O(log n)`. Bằng cách lưu theo thứ tự tầng trong mảng đánh chỉ số từ `0`:

```text
left_child(i)  = 2*i + 1
right_child(i) = 2*i + 2
parent(i)      = floor((i - 1)/2), khi i > 0
```

Số con của một nút có thể là `0`, `1` hoặc `2` tùy vị trí và số phần tử thực tế; không được đếm ô con ngoài phạm vi mảng như một nút.

### 13.3. Duyệt DFS và BFS

- **DFS** ưu tiên đi sâu theo một nhánh; khi cài đệ quy, độ sâu lời gọi có liên hệ trực tiếp với **chiều cao đường đang duyệt**. Dùng stack tường minh có thể tránh giới hạn call stack.
- **BFS** thăm theo tầng, nên rất thuận tiện để tính **depth** và số nút ở mỗi độ sâu; dùng queue lưu các nút chờ.
- Thuật toán tính **height** thường xử lý theo hậu tự (con trước cha), không chỉ dựa vào việc thăm theo tầng từ trên xuống.

### 13.4. Cây thư mục, cây phân tích cú pháp và trie

Trong một cây thư mục có gốc là thư mục chính, depth đo số cạnh từ thư mục gốc tới mục hiện tại; degree của thư mục là số mục con trực tiếp; height đo độ sâu lớn nhất của một mục hậu duệ.

Trong cây phân tích cú pháp, height liên hệ số lớp cấu trúc lồng nhau cần xử lý. Với trie, degree mô tả số nhánh ký tự tiếp theo, còn height của một nút biểu diễn độ dài nhánh sâu nhất từ tiền tố đó tới nút lá theo cấu trúc đang lưu.

**Thực tế có ngoại lệ:** thư mục có symbolic link, hệ thống phân cấp có nhiều cha hoặc cấu trúc DAG không còn là cây đơn thuần. Muốn áp dụng công thức của cây, phải xác định rõ các liên kết nào cấu thành **cây có gốc** và có cấm chu trình hay không.

## 14. Các lỗi thường gặp

### Lỗi 1 — Dùng chiều cao thay cho độ sâu

`depth(v)` đo đường từ **gốc tới v**, còn `height(v)` đo đường dài nhất từ **v tới lá**. `C` và `B` cùng depth 1 nhưng height lần lượt 0 và 2.

### Lỗi 2 — Nhầm đếm cạnh với đếm nút

Đường `A → B → F → H` có 3 cạnh, 4 nút. Cần ghi rõ `height_edges(A)=3` hay `height_nodes(A)=4`, không gọi chung rồi bỏ quy ước.

### Lỗi 3 — Nút lá cao 1 trong khi thuật toán dùng quy ước cạnh

Theo quy ước **đếm cạnh**, lá phải có chiều cao 0. Nếu đặt lá cao 1 nhưng vẫn so với bài dùng cạnh, mọi kết quả ở cây không rỗng sẽ lệch +1.

### Lỗi 4 — Cây rỗng và cây một nút cùng được xử lý không phân biệt

Theo quy ước đếm cạnh của bài, `height(empty)=-1` và `height(singleton)=0`. Nếu API chọn chiều cao rỗng 0, phải mô tả đây là **ngoại lệ**, không được tự suy ra nút lá cao 0 từ trường hợp rỗng.

### Lỗi 5 — Nhầm bậc nút với tổng số hậu duệ

`degree(B)=2` vì chỉ có `E` và `F` là con **trực tiếp**, dù `B` còn có hậu duệ `H`. Bậc không đếm cháu, chắt.

### Lỗi 6 — Nhầm bậc cây có gốc với bậc đỉnh vô hướng

Nút khác gốc có thêm **cạnh tới cha** trong bậc đồ thị vô hướng. Nếu không ghi rõ phạm vi, kết quả `degree(F)=1` hoặc `2` có thể đang nói hai khái niệm khác nhau.

### Lỗi 7 — Suy ra cây có tối đa hai con là cây cân bằng

Cây dây có `n` nút vẫn là cây nhị phân theo nghĩa bậc tối đa 2, nhưng chiều cao `n-1`. Muốn kết luận các thao tác theo đường đi là `O(log n)`, phải có **bất biến cân bằng/hình dạng** đủ mạnh.

### Lỗi 8 — Tính chiều cao cha trước chiều cao con

Công thức `height(parent)=1+max(height(child))` phụ thuộc dữ liệu con. Phải dùng postorder, quét ngược thứ tự mà cha đứng trước con, hoặc cơ chế tính giá trị từ dưới lên khác.

### Lỗi 9 — Không phát hiện chu trình hoặc nút nhiều cha

Một map `children` có thể vô tình mô tả đồ thị có chu trình hoặc DAG. Khi đó phép tính chiều cao cây theo lá có thể không kết thúc hoặc đếm lặp. Cần kiểm tra cấu trúc trước.

### Lỗi 10 — Đo chiều cao cây nhưng chọn sai gốc

Thay đổi gốc có thể thay đổi độ sâu và chiều cao của cây có gốc. Nếu đề cho một đồ thị cây **vô hướng** nhưng chưa chỉ định gốc, phải ghi rõ nút được chọn để định hướng.

### Lỗi 11 — Cho rằng chiều cao nhỏ nên BFS dùng ít RAM

Trong cây hình sao, height chỉ 1 nhưng queue BFS có thể chứa gần toàn bộ các lá cùng lúc. Bộ nhớ BFS phụ thuộc **bề rộng các tầng**, không chỉ chiều cao.

## 15. Kiểm tra tính đúng bằng những bất biến nhỏ

Sau khi tính các đại lượng, có thể kiểm tra:

1. Với cây không rỗng, `depth(root)=0`.
2. Với mỗi cạnh cha `u` → con `v`, `depth(v)=depth(u)+1`.
3. Nút lá có `degree(v)=0` và `height_edges(v)=0`.
4. Nút trong có `height_edges(v)=1+max(height_edges(child))`.
5. `height_edges(root)=max(depth(v))`.
6. Tổng bậc trong cây bằng `n-1`.
7. `0≤degree(v)≤max_degree` với mọi nút.
8. `depth(v)+height_edges(v)≤height_edges(root)`.
9. Với cây không rỗng, `height_nodes(v)=height_edges(v)+1`.
10. Nếu mỗi nút có tối đa `b≥2` con, số nút không vượt `(b^(h+1)-1)/(b-1)`.

### Kiểm chứng trong Python

Mã sau giả định `children` và `info` từ phần cài đặt trước:

```python
def check_tree_metrics(children, root, info):
    depth = info["depth"]
    height = info["height_edges"]
    degree = info["degree"]
    n = len(children)

    assert n >= 1
    assert depth[root] == 0
    assert sum(degree.values()) == n - 1
    assert height[root] == max(depth.values())
    assert info["max_degree"] == max(degree.values())

    for u, child_list in children.items():
        assert degree[u] == len(child_list)
        assert depth[u] + height[u] <= height[root]

        if not child_list:
            assert height[u] == 0
        else:
            assert height[u] == 1 + max(height[v] for v in child_list)

        for v in child_list:
            assert depth[v] == depth[u] + 1


check_tree_metrics(children, "A", info)
```

**Lưu ý:** các phép `assert` kiểm tra **kết quả** trong mô hình đã xác định, nhưng không thay thế toàn bộ bước xác thực dữ liệu đầu vào. Cũng không nên chạy quét mọi nút sau từng thao tác cập nhật cây trong đường thực thi yêu cầu hiệu năng cao, vì một lần kiểm tra đầy đủ tốn `O(n)`.

### 15.1. Bộ trường hợp biên phải thử

| Cấu trúc | Depth gốc | Height gốc theo cạnh | Height gốc theo nút | Max degree |
| --- | ---: | ---: | ---: | ---: |
| Cây rỗng | Không xác định | Theo quy ước: `-1` | Theo quy ước: `0` | Không xác định hoặc theo quy ước API |
| Một nút `A` | 0 | 0 | 1 | 0 |
| Hai nút `A → B` | 0 | 1 | 2 | 1 |
| Chuỗi `n` nút | 0 | `n-1` | `n` | 1 nếu `n>1` |
| Gốc có `k` con đều là lá, `k≥1` | 0 | 1 | 2 | `k` |

Trong hàng “cây rỗng”, không có **depth gốc** vì gốc không tồn tại. Đó không phải lỗi tính toán; nó là điều kiện phải được quy định ở API.

## 16. Bài tập tự kiểm tra

**Bài 1 — Tính trên hình vẽ.** Với cây ở phần 3, hãy ghi `depth`, `height_edges` và `degree` của `A, B, C, D, E, F, G, H`. Có những nút nào là lá?

**Bài 2 — Đổi quy ước.** Một đề cho cây có đường sâu nhất gồm 6 nút. Chiều cao theo số cạnh là bao nhiêu? Chiều cao theo số nút là bao nhiêu? Gốc có level bao nhiêu nếu đếm từ 0 và từ 1?

**Bài 3 — Cây rỗng.** Nếu thuật toán dùng `height(null)=-1` và `height(node)=1+max(height(left),height(right))`, chiều cao lá và cây một nút là bao nhiêu? Nếu dùng `height(null)=0` thì kết quả thay đổi thế nào?

**Bài 4 — Bậc và hậu duệ.** Nút `B` có hai con `E`, `F`; `F` có thêm con `H`. Bậc của `B` là mấy? Số hậu duệ **không kể chính `B`** là mấy? Hai kết quả có cần bằng nhau không?

**Bài 5 — Kiểm tra tổng bậc.** Một cây có 12 nút. Tổng số con trực tiếp của tất cả các nút là bao nhiêu? Nếu từ dữ liệu bạn thu được 13 cạnh cha–con, cần nghi ngờ những lỗi gì?

**Bài 6 — Phân biệt depth và height.** Hai nút khác nhau ở cùng độ sâu có bắt buộc cùng chiều cao không? Tìm phản ví dụ trong cây phần 3. Hai nút có cùng chiều cao có bắt buộc cùng độ sâu không?

**Bài 7 — Chiều cao và cân bằng.** So sánh cây dây 15 nút với cây nhị phân hoàn hảo 15 nút. Hai chiều cao theo cạnh lần lượt là bao nhiêu? Cả hai có thỏa điều kiện “mỗi nút không quá hai con” không?

**Bài 8 — Giới hạn số nút.** Một cây có tối đa 3 con mỗi nút và chiều cao theo cạnh bằng 2. Số nút tối đa là bao nhiêu? Số nút ít nhất là bao nhiêu để chiều cao **đúng 2**?

**Bài 9 — Lập trình.** Viết hàm `tree_height_edges(children, root)` và `tree_height_nodes(children, root)`, tái sử dụng `analyze_rooted_tree`. Giải thích vì sao cả hai cần một quy ước riêng cho cây rỗng.

**Bài 10 — Kiểm thử lỗi dữ liệu.** Vì sao `{"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []}` không phải cây có gốc `A`, dù không có chu trình? Phân tích lỗi xảy ra khi tính depth của `D`.

**Bài 11 — Cây nhị phân trong mảng.** Với heap chứa `n=10` phần tử ở chỉ số `0..9`, chỉ số con của nút tại `i=4` là bao nhiêu? Có bao nhiêu con **thực**? Chiều cao cây theo cạnh là bao nhiêu?

**Bài 12 — Ứng dụng BFS/DFS.** Cây hình sao có một gốc và 1.000 lá. Chiều cao theo cạnh bằng bao nhiêu, bậc lớn nhất là bao nhiêu? Giải thích vì sao BFS có thể dùng nhiều bộ nhớ chờ dù chiều cao rất nhỏ.

### Gợi ý đáp án chọn lọc

- **Bài 1:** `A=(0,3,3)`, `B=(1,2,2)`, `C=(1,0,0)`, `D=(1,1,1)`, `E=(2,0,0)`, `F=(2,1,1)`, `G=(2,0,0)`, `H=(3,0,0)`; mỗi bộ theo thứ tự `(depth,height_edges,degree)`. Lá: `C, E, G, H`.
- **Bài 2:** chiều cao theo cạnh `5`, theo nút `6`; level gốc `0` hoặc `1`.
- **Bài 3:** nếu `height(null)=-1` thì lá cao `0`; nếu đặt `height(null)=0` cùng công thức nhị phân, lá cao `1`.
- **Bài 4:** bậc `B=2`, số hậu duệ của `B` là `3` (E, F, H); chúng không cần bằng nhau.
- **Bài 5:** tổng số con `=11`; 13 cạnh có thể do liên kết lặp, nút có nhiều cha, chu trình hoặc dữ liệu không mô tả một cây có gốc hợp lệ.
- **Bài 7:** cây dây cao `14` cạnh; cây hoàn hảo 15 nút cao `3` cạnh. Cả hai đều có bậc tối đa không vượt 2.
- **Bài 8:** tối đa `1+3+9=13` nút; ít nhất `3` nút trên một đường gốc–con–cháu.
- **Bài 10:** `D` có hai cha trực tiếp `B` và `C`; đường từ gốc đến `D` không còn duy nhất, nên vi phạm cấu trúc cây.
- **Bài 11:** chỉ số con ứng viên `9` và `10`, nhưng `10≥n` nên chỉ có một con thực tại ô `9`; cây heap cao `⌊log₂10⌋=3` cạnh.
- **Bài 12:** chiều cao `1`, bậc lớn nhất `1.000`; queue BFS có thể lưu gần 1.000 lá sau khi mở rộng gốc.

## 17. Ghi nhớ

Trong cây có gốc, **độ sâu** `depth(v)` là số cạnh từ **gốc tới `v`**; **chiều cao** `height(v)` là độ dài đường đi dài nhất từ **`v` tới một lá**; **bậc** `degree(v)` là số **con trực tiếp**. Theo quy ước **đếm cạnh**, gốc có độ sâu `0`, lá có chiều cao `0`, cây rỗng thường có chiều cao `-1`; theo quy ước **đếm nút**, lá cao `1` và cây rỗng thường cao `0`. Với cây không rỗng, chiều cao theo nút bằng chiều cao theo cạnh cộng `1`, còn chiều cao cây theo cạnh bằng **độ sâu lớn nhất**. Sự khác biệt giữa **bậc tối đa** và **bất biến cân bằng** quyết định liệu chiều cao có thể tuyến tính hay bị giới hạn theo logarit; vì vậy hãy ghi rõ quy ước trước khi tính toán hoặc phân tích độ phức tạp.
