# Quan hệ giữa chiều cao với số nút và số lá

Hai cây có cùng **15 nút** nhưng có thể có hình dạng rất khác nhau: một cây nhị phân hoàn hảo chỉ cao **3 cạnh**, trong khi một cây nhị phân suy biến thành đường thẳng có chiều cao **14 cạnh**. Số nút không đổi, nhưng số bước đi từ gốc đến nút sâu nhất khác nhau đáng kể. Điều này ảnh hưởng trực tiếp tới độ dài đường tìm kiếm, độ sâu lời gọi đệ quy và chi phí thao tác trên cây.

Trong chương **Cây cơ bản** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, chúng ta học cách mô tả cây bằng bất biến, quan hệ cha–con và chi phí thời gian/bộ nhớ. Học phần đặt nền tảng cho mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, nhằm lựa chọn cấu trúc phù hợp với bài toán. Bài này tập trung vào **quan hệ giữa chiều cao (`h`), số nút (`n`) và số lá (`L`)**, trước hết ở cây có gốc, sau đó chuyên biệt cho cây nhị phân.

Sau bài học, bạn có thể:

- Phân biệt **độ sâu**, **chiều cao**, **số mức**, **số nút** và **số lá**, thống nhất quy ước đếm cạnh hay đếm nút.
- Chứng minh các cận dưới/cận trên về `n` và `L` khi cây có chiều cao `h` và giới hạn số con `b`.
- Phân biệt cây nhị phân bất kỳ, **cây nhị phân đầy đủ** (*full/proper*), **hoàn hảo** (*perfect*) và **hoàn chỉnh** (*complete*).
- Áp dụng công thức `n=2L-1` đúng trong điều kiện cây nhị phân **đầy đủ**, không áp dụng tùy tiện cho mọi cây.
- Suy ra chiều cao tối thiểu và tối đa theo `n`; giải thích tác động tới chi phí tìm kiếm `O(h)`.
- Viết thuật toán Python/C++ tính chiều cao, số nút, số lá và kiểm tra các ví dụ biên.

## 1. Khái niệm và quy ước cần thống nhất

**Cây có gốc** (*rooted tree*) là cấu trúc gồm những nút và liên kết cha–con, có đúng một nút gốc nếu không rỗng. Mỗi nút khác gốc có đúng một cha; không tồn tại chu trình; từ gốc có đúng một đường đi tới mỗi nút.

- **Gốc** (*root*): nút không có cha.
- **Nút trong** (*internal node*): nút có ít nhất một con.
- **Lá** (*leaf*): nút không có con.
- **Độ sâu** (*depth*) của nút `v`: số **cạnh** trên đường từ gốc đến `v`.
- **Chiều cao** (*height*) của cây không rỗng: độ sâu lớn nhất của một nút, tức số cạnh trên đường dài nhất từ gốc đến lá.
- **Số nút `n`**: đếm mọi nút, gồm cả gốc, nút trong và lá.
- **Số lá `L`**: đếm những nút không có con.

Ví dụ:

```text
                 A                  độ sâu 0
               /   \
              B     C               độ sâu 1
             / \     \
            D   E     F             độ sâu 2
                     /
                    G               độ sâu 3
```

Với cây này:

- `n=7` nút: `A,B,C,D,E,F,G`.
- `L=3` lá: `D,E,G`.
- Nút `A` có độ sâu `0`, nút `G` có độ sâu `3`.
- Chiều cao toàn cây là `h=3` **cạnh**, tương ứng **4 mức** từ `0` đến `3`.

### 1.1. Hai quy ước chiều cao dễ gây lệch một đơn vị

Tài liệu và thư viện có thể định nghĩa chiều cao theo **cạnh** hoặc theo **số nút** của đường dài nhất.

| Trường hợp | Chiều cao tính theo **cạnh** | Chiều cao tính theo **nút** |
| --- | ---: | ---: |
| Cây rỗng | `-1` theo quy ước bài này | `0` |
| Cây chỉ có gốc | `0` | `1` |
| Gốc và một con | `1` | `2` |
| Đường gốc → con → cháu | `2` | `3` |

**Từ đây tới cuối bài, `h` luôn tính bằng số cạnh**, trừ khi nói rõ khác đi. Với cây không rỗng, chiều cao theo số nút bằng `h+1`. Cây rỗng có `n=0`, `L=0` và quy ước `h=-1` để công thức đệ quy hoạt động thuận tiện.

Khi gặp công thức “chiều cao cây chỉ có gốc bằng 1”, đó thường là **quy ước theo số nút**, không phải một kết quả toán học đối lập.

### 1.2. Chiều cao của nút khác độ sâu của nút

**Độ sâu** đo từ **gốc đi xuống nút**. **Chiều cao của một nút** đo đường dài nhất từ **nút ấy đi xuống một lá**.

Trong cây ví dụ:

- `depth(C)=1`, trong khi `height(C)=2` do đường `C→F→G`.
- `depth(G)=3` nhưng `height(G)=0` vì `G` là lá.
- `height(A)=3`, đúng bằng chiều cao của cây.

Nếu sử dụng công thức đệ quy tính chiều cao theo cạnh:

\[
h(v)=1+\max(h(v.left),h(v.right)),
\]

và đặt chiều cao cây con rỗng bằng `-1`, lá có `h(v)=1+max(-1,-1)=0`. Với cây nhiều hơn hai con, lấy `max` trên **mọi cây con**.

## 2. Quan hệ tổng quát giữa nút, cạnh, chiều cao và lá

Với mọi cây **không rỗng** gồm `n` nút:

\[
\boxed{\text{số cạnh}=n-1.}
\]

Đây là tính chất nền tảng của cây. Mỗi nút khác gốc có đúng một cạnh nối từ cha, nên có đúng `n-1` cạnh.

### 2.1. Đường dài nhất bắt buộc có `h+1` nút

Một đường từ gốc tới lá sâu nhất chứa `h` cạnh và `h+1` nút phân biệt. Do đó:

\[
\boxed{n\ge h+1,\qquad h\le n-1.}
\]

Cận trên `h=n-1` đạt được khi **mọi nút trừ lá cuối có đúng một con**, tức cây trở thành một đường thẳng:

```text
A
|
B
|
C
|
D

n = 4, L = 1, h = 3 = n-1
```

Đây là cận đúng cho cả cây nhị phân và cây có số con bất kỳ. Nó là **chiều cao lớn nhất**, không phải chiều cao của mọi cây có `n` nút.

### 2.2. Quan hệ giữa số lá và bậc của nút trong

Gọi `I` là số nút trong, `L` là số lá. Khi cây không rỗng:

\[
n=I+L.
\]

Gọi `d(v)` là số con của nút `v`. Tổng số con của mọi nút bằng tổng số cạnh:

\[
\sum_{v\ \text{là nút trong}} d(v)=n-1.
\]

Thay `n=I+L`:

\[
\boxed{L=1+\sum_{v\ \text{là nút trong}}(d(v)-1).}
\]

Công thức này rất hữu ích: mỗi nút trong có một con đóng góp `0` vào số lá “tăng thêm”; một nút có hai con đóng góp `1`; một nút có ba con đóng góp `2`.

**Ví dụ:** nếu một cây có 2 nút trong mang lần lượt 3 và 2 con, và mọi con của chúng không có thêm con, trừ liên kết cần thiết để cấu thành một cây, ta có `L=1+(3-1)+(2-1)=4`. Khi đó tổng số nút `n=I+L=6`.

### 2.3. Chỉ biết chiều cao chưa đủ để chặn số lá trong mọi cây

Giả sử **không giới hạn số con mỗi nút**. Với `h=1`, gốc có thể có:

```text
          Root
       /   |   \     ...   \
      a    b    c           z
```

Ta có thể thêm bao nhiêu lá trực tiếp dưới gốc tùy ý. Chiều cao vẫn là `1`, nhưng cả `n` và `L` đều có thể lớn tùy ý. Vì vậy muốn có cận trên về số nút/số lá chỉ từ `h`, phải bổ sung một giả định như **mỗi nút có tối đa `b` con**.

## 3. Cây có tối đa `b` con mỗi nút

Xét cây có gốc không rỗng, mỗi nút có **không quá `b` con**, với `b>=2`. Gọi `w_d` là số nút ở độ sâu `d`. Khi đó:

\[
w_0=1,\qquad w_{d+1}\le b\,w_d.
\]

Suy ra bằng quy nạp:

\[
\boxed{w_d\le b^d.}
\]

Vì cây cao `h` nên chỉ có các mức `0,1,...,h`:

\[
n=\sum_{d=0}^{h}w_d
\le \sum_{d=0}^{h}b^d
=\frac{b^{h+1}-1}{b-1}.
\]

Vậy:

\[
\boxed{h+1\ \le\ n\ \le\ \frac{b^{h+1}-1}{b-1}.}
\]

Cận dưới là cây dạng đường thẳng; cận trên đạt được khi **mỗi nút ở mọi mức trước mức `h` đều có đúng `b` con**.

### 3.1. Cận số lá theo chiều cao

Trong cây có tối đa `b` con, số lá nhiều nhất khi mọi nhánh được phát triển đầy đủ tới mức `h`:

\[
\boxed{1\le L\le b^h.}
\]

**Cần hiểu đúng:** không phải mọi lá đều phải nằm ở mức `h`. Cây bất kỳ có thể có lá ở các độ sâu khác nhau. Bất đẳng thức `L<= b^h` vẫn đúng; ta có thể chứng minh bằng quy nạp theo chiều cao hoặc gắn mỗi lá với một vị trí hậu duệ khả dĩ ở mức `h` trong cây `b`-phân đầy đủ.

Nếu biết `L` và giới hạn `b`, suy ra:

\[
h\ge\left\lceil\log_b L\right\rceil.
\]

Đây chỉ là **cận dưới**: một cây rất cao nhưng chỉ có một lá vẫn hợp lệ nếu cho phép các nút có một con.

### 3.2. Suy chiều cao tối thiểu từ `n`

Từ cận trên của `n`:

\[
(b-1)n+1\le b^{h+1}.
\]

Do đó:

\[
\boxed{
h\ge
\left\lceil\log_b\big((b-1)n+1\big)\right\rceil-1.
}
\]

Kết hợp với `h<= n-1` cho khoảng có thể có của chiều cao khi `n>=1`. Công thức logarit là một **cận toán học**, không khẳng định mọi cấu trúc cây đạt gần mức thấp nhất.

### 3.3. Trường hợp `b=1` và cây rỗng

- Nếu mỗi nút có **tối đa một con**, cây không rỗng là đường thẳng: `n=h+1`, `L=1`. Công thức cấp số nhân có mẫu `b-1` không được áp dụng trực tiếp cho `b=1`.
- Nếu cây rỗng, `n=L=0`, `h=-1` theo quy ước đã chọn; các công thức dùng logarit chỉ xét `n>=1` và cần xử lý cây rỗng riêng.

## 4. Chuyên biệt cho cây nhị phân bất kỳ

**Cây nhị phân** (*binary tree*) là cây có gốc mà mỗi nút có **tối đa hai con**, thường phân biệt con trái `left` và con phải `right`. Có thể có nút không con, một con hoặc hai con.

Đặt `b=2` vào các cận ở mục trước:

\[
\boxed{h+1\le n\le 2^{h+1}-1,}
\]

\[
\boxed{1\le L\le2^h.}
\]

Với `n>=1`, từ cận số nút suy ra:

\[
\boxed{\lfloor\log_2 n\rfloor\le h\le n-1.}
\]

Vế trái là **chiều cao nhỏ nhất có thể**, đạt được khi cây đủ rộng ở các mức trên; vế phải đạt ở cây suy biến.

### 4.1. Bảng so sánh cùng `n` nhưng hình dạng khác

Với `n=7`:

```text
Cây 1 — gần tối đa bề rộng        Cây 2 — một đường thẳng

           A                               A
         /   \                             |
        B     C                            B
       / \   / \                           |
      D   E F   G                          C
                                          |
                                          D
                                          |
                                          E
                                          |
                                          F
                                          |
                                          G

n=7, L=4, h=2                     n=7, L=1, h=6
```

Tổng số nút giống nhau, nhưng đường đi dài nhất chênh lệch gấp ba lần về số cạnh. **Đó là lý do chiều cao quan trọng khi phân tích cấu trúc cây**.

### 4.2. Đếm nút theo số con: `n_0`, `n_1`, `n_2`

Gọi:

- `n_0`: số nút có **0 con**; chính là số lá `L`.
- `n_1`: số nút có **đúng 1 con**.
- `n_2`: số nút có **đúng 2 con**.

Hiển nhiên:

\[
n=n_0+n_1+n_2.
\]

Mặt khác, số cạnh bằng tổng số con của mọi nút:

\[
n-1=n_1+2n_2.
\]

Lấy hai đẳng thức trừ nhau:

\[
\boxed{n_0=n_2+1,\quad\text{hay}\quad L=n_2+1.}
\]

**Đây là công thức đúng với mọi cây nhị phân không rỗng**, kể cả khi có nút một con. Nó nói rằng số lá bằng số nút hai con cộng một.

Ví dụ: nếu một cây có 6 nút hai con và 3 nút một con, thì `L=7` và tổng số nút `n=7+3+6=16`.

### 4.3. Cận số lá theo tổng số nút

Vì `n_1>=0`:

\[
n=2L+n_1-1\ge2L-1.
\]

Suy ra:

\[
\boxed{1\le L\le\left\lfloor\frac{n+1}{2}\right\rfloor.}
\]

Cận dưới `L=1` có thể đạt bằng cây đường thẳng. Cận trên đạt khi số nút một con là ít nhất có thể: bằng `0` nếu `n` lẻ, hoặc bằng `1` nếu `n` chẵn.

**Cẩn thận:** `L=(n+1)/2` **không đúng với mọi cây nhị phân**. Nó chỉ đúng khi `n_1=0`, tức không có nút một con.

### 4.4. Kết hợp cả chiều cao và tổng số nút

Với cây nhị phân không rỗng có `n` nút, cao `h` và `L` lá:

\[
\boxed{
1\le L\le \min\left(2^h,\left\lfloor\frac{n+1}{2}\right\rfloor\right).
}
\]

Đây là cận tổng quát cần thiết, nhưng **không phải mọi bộ ba `(n,h,L)` nằm trong các cận riêng lẻ đều tạo được một cây**. Các ràng buộc về hình dạng và số nút một con còn phải được thỏa mãn.

## 5. Cây nhị phân đầy đủ: mỗi nút trong có đúng hai con

**Cây nhị phân đầy đủ** (*full binary tree*, đôi khi gọi *proper* hoặc *strict binary tree*) yêu cầu:

> Mỗi nút hoặc có **0 con**, hoặc có **đúng 2 con**; không có nút chỉ có một con.

Ký hiệu `I` là số nút trong. Vì mọi nút trong đều có 2 con:

\[
n=I+L,\qquad n-1=2I.
\]

Suy ra:

\[
\boxed{L=I+1,\qquad n=2L-1,\qquad L=\frac{n+1}{2}.}
\]

Đặc biệt, số nút `n` của một cây nhị phân đầy đủ không rỗng luôn là **số lẻ**.

### 5.1. Ví dụ đầy đủ nhưng không hoàn hảo

```text
          A
         / \
        B   C
           / \
          D   E
```

Cây có `n=5`, `I=2` (A, C), `L=3` (B, D, E), `h=2`.

- Mỗi nút trong đều có hai con ⇒ **đầy đủ**.
- Lá `B` ở mức 1, còn `D` và `E` ở mức 2 ⇒ **không hoàn hảo**.
- Nút cuối mức 2 xuất hiện về phía phải, trong khi các vị trí về phía trái còn thiếu ⇒ **không hoàn chỉnh** theo quy ước cây nhị phân complete.

Tên gọi “đầy đủ” dễ gây nhầm với “mọi mức đều được lấp đầy”. Trong bài này, **full** chỉ nghĩa là *0 hoặc 2 con*; **perfect** mới có tất cả các mức đầy.

### 5.2. Cận về chiều cao và số nút của cây full

Muốn có chiều cao `h`, tồn tại một đường gốc–lá chứa `h` nút trong. Vì mỗi nút trong trên đường đó phải có thêm một con **ở phía bên cạnh**, cây cần ít nhất:

\[
L\ge h+1,\qquad n\ge2h+1.
\]

Tối đa vẫn là cây hoàn hảo:

\[
n\le2^{h+1}-1,\qquad L\le2^h.
\]

Vậy với cây nhị phân đầy đủ:

\[
\boxed{2h+1\le n\le2^{h+1}-1,}
\]

\[
\boxed{h+1\le L\le2^h.}
\]

Từ `n=2L-1` còn suy ra:

\[
\boxed{\lceil\log_2L\rceil\le h\le L-1.}
\]

Những cận này mạnh hơn cây nhị phân bất kỳ vì đã loại bỏ cấu trúc có nút một con.

### 5.3. Cây full có cùng số nút nhưng chiều cao vẫn khác

Với `n=7` ⇒ `L=4`:

- Cây **hoàn hảo** có `h=2`.
- Một cây full kéo dài bằng cách để mỗi nút trên một nhánh có một lá bên cạnh có thể có `h=3`.

Do đó, điều kiện “full” tự nó **không** bảo đảm chiều cao nhỏ nhất hoặc độ cân bằng theo nghĩa thuật toán.

## 6. Cây nhị phân hoàn hảo: mọi mức đều kín

**Cây nhị phân hoàn hảo** (*perfect binary tree*) có mọi nút trong đều có đúng hai con, và **mọi lá cùng ở độ sâu `h`**. Vì vậy mức `d` có đúng `2^d` nút.

Ví dụ với `h=3`:

```text
Mức 0:                  o                   1 nút
                      /   \
Mức 1:               o       o              2 nút
                    / \     / \
Mức 2:             o   o   o   o            4 nút
                  /\  /\  /\  /\
Mức 3:           oo  oo  oo  oo            8 lá
```

Số lá nằm hoàn toàn ở mức cuối:

\[
\boxed{L=2^h.}
\]

Tổng số nút là tổng cấp số nhân:

\[
\begin{aligned}
n&=1+2+4+\cdots+2^h\\
 &=2^{h+1}-1.
\end{aligned}
\]

Do đó:

\[
\boxed{n=2L-1,\qquad
h=\log_2(n+1)-1=\log_2 L.}
\]

Các đẳng thức logarit ở đây là **chính xác** vì `n` và `L` có dạng đặc biệt của cây hoàn hảo. Không thể thay `n` tùy ý vào rồi kết luận cây với số nút đó là hoàn hảo.

### 6.1. Bảng giá trị mẫu

| Chiều cao `h` (cạnh) | Số mức | Số lá `L=2^h` | Số nút `n=2^{h+1}-1` |
| ---: | ---: | ---: | ---: |
| 0 | 1 | 1 | 1 |
| 1 | 2 | 2 | 3 |
| 2 | 3 | 4 | 7 |
| 3 | 4 | 8 | 15 |
| 4 | 5 | 16 | 31 |
| 5 | 6 | 32 | 63 |

Cứ tăng chiều cao thêm một cạnh, **số lá tăng gấp đôi** và tổng số nút gần gấp đôi. Đó là lý do chiều cao của một cây phân nhánh đều chỉ cần tăng theo logarit khi số nút tăng rất lớn.

## 7. Cây nhị phân hoàn chỉnh: lấp mức cuối từ trái sang phải

**Cây nhị phân hoàn chỉnh** (*complete binary tree*) có:

1. Tất cả các mức **trước mức cuối** đều đầy.
2. Các nút ở mức cuối được lấp **liên tục từ trái sang phải**, không có khoảng trống trước một nút hiện hữu.

Cây hoàn chỉnh không nhất thiết hoàn hảo.

Ví dụ với `n=6`:

```text
           A
         /   \
        B     C
       / \   /
      D   E F

n=6, L=3 (D,E,F), h=2
```

Mức 0 và mức 1 đầy; mức 2 có ba nút ở ba vị trí trái nhất ⇒ cây **hoàn chỉnh**. Nhưng `C` có đúng một con, nên cây **không đầy đủ** theo định nghĩa full.

### 7.1. Khoảng số nút theo chiều cao

Với cây hoàn chỉnh cao `h>=0`, tất cả các mức `0..h-1` đều đầy, mức cuối có từ một đến `2^h` nút.

Số nút của các mức trên:

\[
1+2+\cdots+2^{h-1}=2^h-1.
\]

Thêm từ 1 đến `2^h` nút ở mức cuối:

\[
\boxed{2^h\le n\le2^{h+1}-1.}
\]

Do đó, đối với mọi cây hoàn chỉnh không rỗng:

\[
\boxed{h=\lfloor\log_2n\rfloor.}
\]

Đây là **đẳng thức**, không chỉ là cận, vì dạng hoàn chỉnh ép hình dạng gần như đầy từ trên xuống.

### 7.2. Số lá của cây hoàn chỉnh

Nếu đánh số các nút từ `1` đến `n` theo thứ tự mức (*level order*):

- Gốc có chỉ số `1`.
- Nút chỉ số `i` có con trái `2i` và con phải `2i+1` nếu chỉ số ấy không vượt `n`.
- Một nút có ít nhất một con khi `2i<= n`, tức `i<=floor(n/2)`.
- Những nút mang chỉ số `floor(n/2)+1` đến `n` chính là **các lá**.

Vì vậy:

\[
\boxed{L=n-\lfloor n/2\rfloor=\lceil n/2\rceil.}
\]

Ví dụ `n=6` ⇒ `L=3`; `n=7` ⇒ `L=4`; `n=8` ⇒ `L=4`.

Lưu ý `L=ceil(n/2)` là tính chất của cây hoàn chỉnh; không phải công thức chung của mọi cây nhị phân.

### 7.3. Vì sao heap dựa trên cây hoàn chỉnh?

Một **binary heap** dùng cấu trúc cây nhị phân hoàn chỉnh để giữ chiều cao `Θ(log n)` và hỗ trợ lưu trong mảng theo chỉ số `i,2i,2i+1`. Các thao tác đưa phần tử lên hoặc xuống theo đường gốc–lá đi qua tối đa `h` cạnh nên thường có chi phí `O(log n)`.

Tuy nhiên, tính **hoàn chỉnh** chỉ quyết định hình dạng và chiều cao; tính chất **heap-order** (cha có ưu tiên cao hơn/thấp hơn con) là một **bất biến khác**.

## 8. Không nhầm full, perfect, complete và balanced

Các tên cây thường bị dịch hoặc sử dụng lẫn nhau. Hãy xem **định nghĩa hình dạng**, không dựa vào từ “đầy đủ” trong tiếng Việt.

| Loại cây nhị phân | Điều kiện chính | Hệ quả về `n,h,L` |
| --- | --- | --- |
| **Bất kỳ** (*arbitrary*) | Mỗi nút tối đa 2 con | `h+1<= n<=2^{h+1}-1`; `L=n_2+1` |
| **Full / proper** | Mỗi nút 0 hoặc 2 con | `n=2L-1`; số nút lẻ |
| **Perfect** | Full và mọi lá ở cùng mức | `L=2^h`; `n=2^{h+1}-1` |
| **Complete** | Các mức trên đầy, mức cuối lấp trái sang phải | `h=floor(log₂ n)`; `L=ceil(n/2)` |
| **Balanced** | Thỏa một **tiêu chuẩn cân bằng cụ thể** | Chiều cao phụ thuộc tiêu chuẩn; nhiều loại bảo đảm `O(log n)` |

Quan hệ đáng nhớ:

- Mọi cây **perfect** đều **full** và **complete**.
- Một cây **full** chưa chắc **complete**.
- Một cây **complete** chưa chắc **full**.
- “**Balanced**” không phải một điều kiện duy nhất: AVL, red-black và các cấu trúc khác có bất biến riêng. Không thể suy chiều cao chính xác nếu chưa nêu tiêu chuẩn.

### 8.1. Ví dụ phản chứng ngắn

**Full nhưng không complete:**

```text
      A
     / \
    B   C
       / \
      D   E
```

**Complete nhưng không full:**

```text
      A
     / \
    B   C
   / \ /
  D  E F
```

**Bất kỳ nhưng không full:**

```text
      A
       \
        B
         \
          C
```

Nếu một lời giải nói “cây có `n` nút nên chiều cao là `log₂ n`”, phải hỏi lại: **cây thuộc loại nào?** Với cây bất kỳ, điều này chỉ là mức thấp nhất có thể, không phải chiều cao được bảo đảm.

## 9. Các ví dụ tính tay: từ hình dạng đến công thức

### 9.1. Ví dụ A — cây nhị phân một nhánh

```text
P
|
Q
|
R
|
S
```

- `n=4`, `L=1`, `h=3`.
- Cận tổng quát `h<= n-1` đạt dấu bằng.
- `n_2=0` nên `L=n_2+1=1`.
- `h` lớn dù chỉ có 4 nút; tìm kiếm bằng cách lần theo đường có thể cần tới 3 cạnh.

### 9.2. Ví dụ B — cây hoàn hảo ba mức

```text
        8
       / \
      4  12
     / \ / \
    2  6 10 14
```

- `h=2` cạnh, `n=7`, `L=4`.
- `2^{h+1}-1=2^3-1=7`.
- `2^h=4` lá.
- Nếu các giá trị còn tuân thủ quy tắc BST, tìm kiếm theo khóa có đường dài tối đa `h` cạnh.

### 9.3. Ví dụ C — cùng số lá, chiều cao khác

```text
Cây P:                Cây Q:

      A                    A
     / \                  / \
    B   C                B   C
   / \ / \                  / \
  D  E F  G                D   E
                              / \
                             F   G
```

Ở cả hai, `n=7` và `L=4`, đều là cây **full**.

- Cây P: `h=2`, là perfect.
- Cây Q: `h=3`, không perfect.

Kết luận: **biết `n` và `L`, thậm chí biết cây full, vẫn chưa đủ để quyết định chiều cao chính xác**.

### 9.4. Ví dụ D — 10 nút hoàn chỉnh

Với cây hoàn chỉnh có `n=10`:

\[
h=\lfloor\log_2 10\rfloor=3,\qquad
L=\lceil10/2\rceil=5.
\]

Vì `2^3=8<=10<=15=2^4-1`, cây cao 3 cạnh. Theo cách đánh số mức, các nút chỉ số `6,7,8,9,10` là lá. Không cần vẽ toàn bộ cây để tính kết quả.

## 10. Python: đo chiều cao, đếm nút, đếm lá

Hãy triển khai thuật toán đo **trực tiếp từ liên kết** thay vì suy chiều cao từ `n` theo một công thức không phù hợp. Một cách an toàn với cây có thể rất sâu là **duyệt theo chiều rộng** (*BFS*) bằng `deque`.

### 10.1. Cài đặt cho cây nhị phân

```python
from __future__ import annotations

from collections import deque
from dataclasses import dataclass


@dataclass
class Node:
    value: int
    left: Node | None = None
    right: Node | None = None


def tree_stats(root: Node | None) -> tuple[int, int, int]:
    """Trả về (height_edges, nodes, leaves).

    Quy ước cây rỗng: (-1, 0, 0).
    Tiền điều kiện: các liên kết thực sự tạo thành một cây,
    không chu trình và không chia sẻ cùng một nút qua nhiều nhánh.
    """
    if root is None:
        return -1, 0, 0

    queue = deque([(root, 0)])  # (nút, độ sâu theo số cạnh)
    height = 0
    nodes = 0
    leaves = 0

    while queue:
        node, depth = queue.popleft()
        nodes += 1
        height = max(height, depth)

        if node.left is None and node.right is None:
            leaves += 1

        if node.left is not None:
            queue.append((node.left, depth + 1))
        if node.right is not None:
            queue.append((node.right, depth + 1))

    return height, nodes, leaves


# Cây hoàn hảo 7 nút.
perfect = Node(
    8,
    Node(4, Node(2), Node(6)),
    Node(12, Node(10), Node(14)),
)
assert tree_stats(perfect) == (2, 7, 4)

# Cây hoàn chỉnh nhưng không full: 6 nút.
complete = Node(
    8,
    Node(4, Node(2), Node(6)),
    Node(12, Node(10)),
)
assert tree_stats(complete) == (2, 6, 3)

# Cây đường thẳng: 4 nút, 1 lá.
chain = Node(1, Node(2, Node(3, Node(4))))
assert tree_stats(chain) == (3, 4, 1)

# Cây rỗng và cây một nút.
assert tree_stats(None) == (-1, 0, 0)
assert tree_stats(Node(99)) == (0, 1, 1)
```

Đối với cây hợp lệ có `n` nút, mỗi nút được lấy từ hàng đợi đúng một lần và mỗi liên kết con được xét hằng số lần. Do đó:

- **Thời gian:** `O(n)`.
- **Bộ nhớ phụ của BFS:** `O(w)`, trong đó `w` là độ rộng lớn nhất của một mức (cận trên tổng quát `O(n)`).
- **Giá trị trả về:** `(h,n,L)` với chiều cao đo theo **cạnh**.

Nếu input chứa **chu trình** hoặc cùng một đối tượng nút xuất hiện ở hai nhánh, đây không còn là cây đúng nghĩa; hàm trên có thể đếm sai hoặc không kết thúc. Kiểm tra cấu trúc đầu vào là bài toán riêng, không thuộc chứng minh BFS trên cây hợp lệ.

### 10.2. Đếm số nút theo từng mức

Có thể dùng BFS để quan sát trực tiếp `w_d`:

```python
def level_widths(root: Node | None) -> list[int]:
    if root is None:
        return []

    queue = deque([root])
    widths = []

    while queue:
        width = len(queue)
        widths.append(width)

        for _ in range(width):
            node = queue.popleft()
            if node.left is not None:
                queue.append(node.left)
            if node.right is not None:
                queue.append(node.right)

    return widths


assert level_widths(perfect) == [1, 2, 4]
assert level_widths(complete) == [1, 2, 3]
assert level_widths(chain) == [1, 1, 1, 1]
assert level_widths(None) == []
```

Với mọi cây không rỗng:

- `sum(level_widths(root)) == n`.
- `len(level_widths(root)) == h+1`.
- Với cây nhị phân, `widths[d] <= 2**d`.
- Nếu các mức có đúng `1,2,4,...,2^h` nút, cây là **perfect**.

### 10.3. Tính chiều cao bằng DFS đệ quy

Một công thức khác trực tiếp hơn:

```python
def height_edges(root: Node | None) -> int:
    if root is None:
        return -1
    return 1 + max(height_edges(root.left),
                   height_edges(root.right))


assert height_edges(perfect) == 2
assert height_edges(chain) == 3
assert height_edges(None) == -1
```

Thuật toán thăm mỗi nút đúng một lần, nên thời gian `O(n)`; bộ nhớ ngăn xếp lời gọi `O(h+1)` với cây không rỗng. Trên cây suy biến quá sâu, Python có thể gặp giới hạn độ sâu đệ quy; khi đó BFS hoặc DFS lặp tường minh thích hợp hơn.

## 11. C++: đo trực tiếp và tránh lệch quy ước

Đo chiều cao theo cạnh bằng BFS cũng được dùng trong C++. Ví dụ này tạo các nút trên stack để minh họa; không dùng `new` hoặc quản lý cấp phát động.

```cpp
#include <algorithm>
#include <cassert>
#include <cstddef>
#include <queue>
#include <utility>

struct Node {
    int value;
    const Node* left;
    const Node* right;
};

struct Stats {
    int height;             // Số cạnh; cây rỗng = -1.
    std::size_t nodes;
    std::size_t leaves;
};

Stats measure(const Node* root) {
    if (root == nullptr) {
        return {-1, 0, 0};
    }

    std::queue<std::pair<const Node*, int>> pending;
    pending.push({root, 0});

    Stats result{0, 0, 0};
    while (!pending.empty()) {
        auto [node, depth] = pending.front();
        pending.pop();

        ++result.nodes;
        result.height = std::max(result.height, depth);
        if (node->left == nullptr && node->right == nullptr) {
            ++result.leaves;
        }

        if (node->left != nullptr) {
            pending.push({node->left, depth + 1});
        }
        if (node->right != nullptr) {
            pending.push({node->right, depth + 1});
        }
    }
    return result;
}

int main() {
    const Node d{4, nullptr, nullptr};
    const Node e{5, nullptr, nullptr};
    const Node f{6, nullptr, nullptr};
    const Node b{2, &d, &e};
    const Node c{3, &f, nullptr};
    const Node root{1, &b, &c};

    const Stats s = measure(&root);
    assert(s.height == 2);
    assert(s.nodes == 6);
    assert(s.leaves == 3);

    const Stats empty = measure(nullptr);
    assert(empty.height == -1);
    assert(empty.nodes == 0);
    assert(empty.leaves == 0);
}
```

**Tiền điều kiện:** các con trỏ chỉ đến nút còn tồn tại trong suốt phép đo, không có chu trình và không dùng chung một nút qua nhiều nhánh. Trong ứng dụng thực tế, cấu trúc sở hữu nút có thể dùng `std::unique_ptr`, bộ cấp phát vùng hoặc các cơ chế khác để quản lý vòng đời.

## 12. Tại sao chiều cao quan trọng đối với độ phức tạp?

Số nút `n` phản ánh **quy mô dữ liệu**, còn chiều cao `h` phản ánh **số liên kết lớn nhất phải đi qua trên một đường gốc–lá**.

### 12.1. Tìm kiếm trên BST

Trong một cây tìm kiếm nhị phân (*binary search tree*, BST), tìm một khóa bắt đầu ở gốc, mỗi bước chọn con trái hoặc con phải theo so sánh khóa.

- **Thời gian tìm kiếm:** thường mô tả là `O(h+1)` lần so sánh, hoặc `O(h)` khi `h>=1`.
- Cây cao `h=Θ(log n)` ⇒ tìm kiếm `O(log n)`.
- Cây suy biến cao `h=n-1` ⇒ tìm kiếm `O(n)`.

**Quan trọng:** một BST **không tự động cân bằng**. Nếu chèn các khóa tăng dần vào BST thông thường mà không có phép cân bằng, cây có thể thành đường thẳng. AVL và red-black tree bổ sung bất biến để kiểm soát chiều cao theo `O(log n)`, nhưng không phải mọi cây nhị phân đều được hưởng cận này.

### 12.2. Heap trên cây hoàn chỉnh

Binary heap có hình dạng complete, nên `h=floor(log₂ n)`. Các thao tác đi lên/đi xuống theo một đường (sift-up/sift-down) tốn `O(log n)`.

Thuộc tính heap-order quyết định **chỗ cần hoán đổi**, còn thuộc tính complete quyết định **độ dài tối đa của đường di chuyển**. Hai bất biến phục vụ hai mục đích khác nhau.

### 12.3. Duyệt toàn cây không chỉ tốn `O(h)`

Nếu mục tiêu là đếm tất cả nút, đếm lá hay duyệt mọi giá trị, không thể chỉ đi theo một đường gốc–lá. Với `n` nút, thông thường phải thăm tất cả `n` nút:

- **DFS/BFS duyệt toàn cây:** `O(n)` thời gian.
- **DFS đệ quy:** `O(h+1)` bộ nhớ stack trong trường hợp cây không rỗng.
- **BFS:** `O(w)` bộ nhớ hàng đợi, với `w` là độ rộng mức lớn nhất.

Cây đường thẳng có `h=n-1` nhưng `w=1`; cây hoàn hảo có `h=Θ(log n)` và độ rộng mức cuối `w=Θ(n)`. Do đó, hình dạng cây ảnh hưởng **cả độ sâu lời gọi lẫn bộ nhớ duyệt theo chiều rộng**.

### 12.4. So sánh với mảng và danh sách liên kết

- Mảng động hỗ trợ truy cập theo chỉ số `O(1)`, không cần lần theo đường từ gốc như cây.
- Danh sách liên kết đơn dạng đường thẳng giống một cây mỗi nút có tối đa một con; chiều cao với `n` nút là `n-1`.
- Cây nhị phân cân bằng khai thác phân nhánh để giữ đường gốc–lá ngắn, đổi lại cần con trỏ và bất biến về hình dạng/thứ tự.

Chọn cấu trúc dựa vào thao tác chính: truy cập theo chỉ số, tìm khóa có thứ tự, duyệt tất cả phần tử hay cập nhật theo nhánh.

## 13. Lỗi thường gặp và cách tự kiểm tra

| Sai lầm | Vì sao sai? | Cách tránh |
| --- | --- | --- |
| Tính gốc là chiều cao 1 nhưng dùng công thức theo cạnh | Lệch một đơn vị trong mọi đáp án | Nêu rõ `h` theo cạnh; cây một nút `h=0` |
| Áp `n=2^{h+1}-1` cho mọi cây nhị phân | Công thức chỉ đúng với cây **perfect** | Với cây bất kỳ, dùng cận `n<=2^{h+1}-1` |
| Áp `L=(n+1)/2` cho mọi cây | Cần giả định **full** hoặc ràng buộc tương ứng | Dùng `L=n_2+1` cho cây bất kỳ |
| Xem full và complete là một | Một bên cấm nút một con, bên kia lấp mức cuối từ trái | Kiểm tra từng định nghĩa |
| Nghĩ full luôn cân bằng | Cây full có thể rất lệch | Phân tích chiều cao riêng |
| Nghĩ complete luôn perfect | Mức cuối có thể chưa kín | Perfect yêu cầu mọi mức đều kín |
| Viết `h=log₂ n` với cây bất kỳ | Cây suy biến có `h=n-1` | Chỉ dùng `Θ(log n)` nếu có bất biến bảo đảm |
| Quên xét cây rỗng | Hàm chiều cao có thể lỗi hoặc trả sai | Quy ước `(-1,0,0)` rõ ràng |
| Gọi nút một con là lá | Lá phải có **0 con** | Kiểm tra cả left và right đều rỗng |
| Dùng số mức bằng `h` | Với quy ước theo cạnh, số mức là `h+1` | Phân biệt cạnh và số nút trên đường |
| Cho rằng biết `n` và `L` đủ xác định `h` | Có nhiều hình dạng cùng `n,L` | Dùng ví dụ hai cây full 7 nút |
| Cây có con trỏ tạo chu trình nhưng vẫn gọi là cây | Các chứng minh và thuật toán đếm không còn đúng | Duy trì tính không chu trình và duy nhất cha |
| Quên giới hạn số con khi suy cận trên số lá | Với bậc không giới hạn, `h=1` có thể có vô số lá theo kích thước tùy ý | Nêu giả định `b` con tối đa |
| Nhầm chi phí tìm một đường với duyệt toàn bộ | `O(h)` không thay `O(n)` | Đếm số nút phải thăm theo bài toán |

### 13.1. Checklist trước khi áp dụng công thức

1. Cây rỗng hay không rỗng?
2. Chiều cao đang tính **cạnh** hay **nút**?
3. Mỗi nút tối đa bao nhiêu con, có phân biệt trái/phải không?
4. Cây **arbitrary, full, perfect, complete** hay có bất biến cân bằng cụ thể?
5. Bài toán cho `n`, `L`, `h`, hay yêu cầu tìm cận?
6. Muốn **giá trị chính xác** hay chỉ cần **cận trên/cận dưới**?
7. Kết luận về thời gian đang tính **đường đi** hay **toàn cây**?

## 14. Bài tập vận dụng

**Bài 1 — Quy ước.** Một cây có đường gốc–lá dài nhất gồm 6 nút. Chiều cao theo số cạnh là bao nhiêu? Nếu cây chỉ có gốc thì chiều cao theo hai quy ước lần lượt bằng bao nhiêu?

**Bài 2 — Cận số nút.** Một cây nhị phân cao `h=4`. Số nút tối thiểu và tối đa có thể là bao nhiêu? Mô tả hình dạng đạt hai cực trị.

**Bài 3 — Cây có tối đa 3 con.** Với `b=3` và `h=3`, có tối đa bao nhiêu nút và tối đa bao nhiêu lá? Điều gì thay đổi nếu cho phép gốc có số con không giới hạn?

**Bài 4 — Đếm bậc.** Một cây nhị phân không rỗng có `n_2=8` nút hai con và `n_1=5` nút một con. Tính số lá `L` và tổng số nút `n`.

**Bài 5 — Cây đầy đủ.** Một cây nhị phân full có `L=9` lá. Tính `n` và `I`. Chiều cao có thể nằm trong khoảng nào?

**Bài 6 — Cây hoàn hảo.** Một cây nhị phân perfect có `h=5`. Tính `n`, `L`, số nút ở độ sâu 3 và số mức.

**Bài 7 — Cây hoàn chỉnh.** Một cây nhị phân complete có `n=10` nút. Tính `h` và `L`; theo chỉ số level-order 1-based, các lá có chỉ số nào?

**Bài 8 — Phản chứng.** Vẽ một cây nhị phân **full nhưng không complete**, và một cây **complete nhưng không full**. Với mỗi cây, nêu `n,L,h`.

**Bài 9 — Cùng số nút.** Vẽ hoặc mô tả hai cây nhị phân có `n=7` nhưng chiều cao khác nhau. Chỉ ra vì sao `n` không quyết định `h` nếu chưa có điều kiện hình dạng.

**Bài 10 — Kiểm tra công thức.** Với cây nhị phân có `n=12`, số lá lớn nhất có thể là bao nhiêu? Nếu có `L=4` lá thì số nút một con bằng bao nhiêu?

**Bài 11 — Chi phí.** So sánh chi phí tìm kiếm theo đường gốc–lá trên BST cân bằng `h=Θ(log n)` và BST suy biến `h=n-1`. Khi đếm tất cả nút, có thể chỉ mất `O(h)` thời gian không?

**Bài 12 — Viết chương trình.** Viết hàm nhận gốc cây nhị phân, trả `(h,n,L)` theo quy ước cạnh. Cho biết kết quả với cây rỗng, một nút, đường thẳng bốn nút và cây hoàn hảo 7 nút. Nêu thời gian và bộ nhớ.

<details>
<summary>Gợi ý đáp án</summary>

1. Đường gồm 6 nút có 5 cạnh ⇒ `h=5`. Cây một nút cao 0 theo cạnh, cao 1 theo nút.
2. Tối thiểu `h+1=5` nút (đường thẳng); tối đa `2^{h+1}-1=31` nút (perfect).
3. Số nút tối đa `1+3+9+27=40`, số lá tối đa `3^3=27`. Nếu không giới hạn số con, với `h>=1` không tồn tại cận trên hữu hạn chỉ theo `h`.
4. `L=n_2+1=9`; `n=n_0+n_1+n_2=9+5+8=22`.
5. Vì full, `n=2L-1=17`; `I=L-1=8`. Cận `ceil(log₂ 9)=4<= h<= L-1=8`.
6. `L=2^5=32`, `n=2^6-1=63`, mức sâu 3 có `2^3=8` nút, tổng 6 mức.
7. `h=floor(log₂ 10)=3`, `L=ceil(10/2)=5`; các lá là chỉ số `6,7,8,9,10`.
8. Full không complete: gốc có một lá trái, một nút trong bên phải với hai lá ⇒ `n=5,L=3,h=2`. Complete không full: gốc có hai con; con trái có hai lá, con phải có một lá trái ⇒ `n=6,L=3,h=2`.
9. Một cây perfect 7 nút có `h=2,L=4`; một cây đường thẳng 7 nút có `h=6,L=1`. Cùng `n` không suy được `h`.
10. `L_{max}=floor((12+1)/2)=6`. Nếu `L=4` thì từ `n=2L+n_1-1` suy ra `n_1=12-8+1=5`.
11. BST cân bằng có đường tìm `O(log n)`; BST suy biến có thể cần `O(n)`. Đếm toàn bộ nút cần xét `n` nút nên mất `Θ(n)` trong mô hình duyệt đầy đủ.
12. Kết quả tương ứng: cây rỗng `(-1,0,0)`; cây một nút `(0,1,1)`; đường thẳng bốn nút `(3,4,1)`; cây perfect bảy nút `(2,7,4)`. BFS/DFS thăm toàn cây mất `O(n)` thời gian; BFS dùng `O(w)` bộ nhớ, DFS đệ quy dùng `O(h+1)` stack.

</details>

## 15. Ghi nhớ

**Chiều cao `h` đo độ sâu tối đa; số nút `n` đo quy mô; số lá `L` đo số điểm kết thúc nhánh.** Với mọi cây không rỗng, `n>= h+1`. Nếu mỗi nút có tối đa `b>=2` con, thì `n<=(b^{h+1}-1)/(b-1)` và `L<= b^h`.

Riêng cây nhị phân, luôn có **`L=n_2+1`** (số lá bằng số nút có hai con cộng một). Với cây **full**, `n=2L-1`; với cây **perfect**, `L=2^h` và `n=2^{h+1}-1`; với cây **complete**, `h=floor(log₂ n)` và `L=ceil(n/2)`. Các công thức mạnh hơn chỉ đúng khi **đã xác nhận điều kiện hình dạng tương ứng**.

Khi phân tích thuật toán, một thao tác **đi theo một đường** thường tốn chi phí theo `h`, trong khi **duyệt toàn bộ cây** tốn chi phí theo `n`. Vì vậy, để biết cây có phù hợp với bài toán hay không, hãy luôn kiểm tra **bất biến hình dạng, quy ước chiều cao và trường hợp xấu**, thay vì suy hiệu năng chỉ từ tên “cây”.
