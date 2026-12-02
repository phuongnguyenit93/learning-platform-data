# Cây như quan hệ phân cấp và cây như đồ thị liên thông không chu trình

Một sơ đồ tổ chức, cây thư mục hay cấu trúc phân tích cú pháp thường được vẽ theo kiểu **một nút ở trên, các nút con ở dưới**. Đó là góc nhìn **cây như một quan hệ phân cấp có gốc** (*rooted tree*). Trong lý thuyết đồ thị, cây lại được định nghĩa rất gọn: **một đồ thị vô hướng, liên thông và không có chu trình**. Hai cách nhìn không mâu thuẫn: từ một cây vô hướng, ta có thể **chọn bất kỳ đỉnh nào làm gốc** để tạo quan hệ cha–con; từ một phân cấp hợp lệ, ta có thể **bỏ hướng các liên kết cha–con** để thu được một cây vô hướng.

Bài thuộc chương **Cây cơ bản** trong học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Vì vậy, bài không chỉ giới thiệu thuật ngữ mà còn làm rõ **điều kiện để một cấu trúc thực sự là cây**, những tính chất suy ra từ đó, cách biểu diễn và kiểm tra tính đúng đắn khi lập trình.

## 1. Hai góc nhìn của cùng một cấu trúc

### 1.1. Góc nhìn phân cấp: ai là cha, ai là con?

Một cây có gốc tổ chức các nút theo quan hệ **cha–con**:

```text
                 A (gốc)
                / \
               B   C
              / \   \
             D   E   F
                /
               G
```

Ta đọc sơ đồ từ gốc `A`:

- `A` là **gốc** (*root*), không có cha.
- `B` và `C` là **con** của `A`.
- `B` là **cha** của `D` và `E`.
- `G` là **con** của `E`.
- Mỗi nút khác `A` có **đúng một cha**.
- Mỗi nút được đi tới từ gốc bằng **một chuỗi quan hệ cha–con duy nhất**.

Cách nhìn này hữu ích cho thư mục, DOM, cây biểu thức, phần phân chia công việc hoặc một tổ chức chỉ có một quản lý trực tiếp cho mỗi thành viên. **Thứ tự trái–phải giữa các con** không tự động là một phần của khái niệm cây: chỉ khi bài toán quy định **cây có thứ tự** (*ordered tree*) thì danh sách các con mới có thứ tự mang ý nghĩa.

### 1.2. Góc nhìn đồ thị: liên thông và không chu trình

Thay vì nói “cha” và “con”, ta xem mỗi nút là một **đỉnh** và mỗi liên kết là một **cạnh vô hướng**:

```text
    Đỉnh: V = {A, B, C, D, E, F, G}
    Cạnh: E = {AB, AC, BD, BE, CF, EG}
```

Đồ thị này:

1. **Liên thông** (*connected*): với hai đỉnh bất kỳ, luôn có đường đi giữa chúng.
2. **Không chu trình** (*acyclic*): không có chu trình vô hướng đơn, tức không thể đi theo các cạnh phân biệt qua một vòng rồi trở lại đỉnh xuất phát mà không chỉ quay ngược ngay trên cạnh vừa đi.

Đây là định nghĩa **cây vô hướng** trên một đồ thị đơn hữu hạn không rỗng:

\[
T=(V,E)\text{ là cây}\iff T\text{ liên thông và không có chu trình}.
\]

Không cần chỉ định một gốc để xác định cấu trúc này có phải cây về mặt đồ thị hay không. **Gốc là lựa chọn thêm vào để diễn giải cây như phân cấp.**

### 1.3. Phạm vi giả định

Trong bài, khi nói **cây vô hướng**, ta xét **đồ thị đơn hữu hạn**: không có cạnh khuyên `(v,v)`, không có nhiều cạnh song song cùng nối một cặp đỉnh và có ít nhất một đỉnh. Một số giáo trình cho phép “cây rỗng” như một trường hợp quy ước trong lập trình; khi đó cần nêu riêng vì các định lý `|E|=|V|-1` ở đây áp dụng trực tiếp cho **`|V| >= 1`**.

Khi nói **cây có gốc**, ta định hướng mỗi cạnh **từ cha tới con**. Với hướng này, gốc đi tới được mọi nút; mỗi nút khác gốc có đúng một cạnh đi vào từ cha. Một đồ thị có hướng tùy ý **không** trở thành cây chỉ nhờ việc có một đỉnh gọi là “root”.

## 2. Thuật ngữ: gốc, cha, con, anh chị em và lá

Quay lại sơ đồ `A, B, C, D, E, F, G`.

| Thuật ngữ | Định nghĩa trong cây có gốc | Ví dụ |
| --- | --- | --- |
| Gốc (*root*) | Nút không có cha | `A` |
| Cha (*parent*) | Nút đứng ngay trước trên đường từ gốc tới nút đó | Cha của `G` là `E` |
| Con (*child*) | Nút có cha là nút đang xét | `D`, `E` là con của `B` |
| Anh chị em (*siblings*) | Các nút có chung cha | `D` và `E` |
| Tổ tiên (*ancestor*) | Nút nằm trên đường từ gốc đến nút đang xét | `A`, `B`, `E` là tổ tiên của `G` |
| Hậu duệ (*descendant*) | Nút nằm bên dưới một nút theo quan hệ cha–con | `G` là hậu duệ của `B` |
| Lá (*leaf*) | Nút không có con | `D`, `F`, `G` |
| Nút trong (*internal node*) | Nút có ít nhất một con | `A`, `B`, `C`, `E` |
| Cây con (*subtree*) | Một nút cùng mọi hậu duệ của nó | Cây con tại `B`: `B,D,E,G` |

**Lưu ý về quy ước:** đôi khi “ancestor” bao gồm cả chính nút đang xét, đôi khi không; thuật ngữ **strict ancestor** luôn loại trừ chính nó. Trong bài này, khi liệt kê tổ tiên của `G`, ta **không** tính `G` là tổ tiên của chính nó.

### 2.1. Hai loại “bậc” dễ nhầm

Trong **đồ thị vô hướng**, bậc `degree(v)` là **số cạnh kề** với đỉnh `v`. Trong **cây có gốc**, người ta còn dùng “bậc nút” để chỉ **số con**.

Với cách định hướng cha–con:

\[
\deg_{\text{vô hướng}}(v)=
\begin{cases}
\#\text{con}(v), & v=\text{root},\\
\#\text{con}(v)+1, & v\ne\text{root}.
\end{cases}
\]

Ví dụ `B` có hai con `D`, `E`, nên **số con bằng 2**, nhưng trong đồ thị vô hướng `B` có ba hàng xóm `A,D,E`, nên **bậc vô hướng bằng 3**. Một **lá của cây có gốc** là nút có **0 con**, thường có bậc vô hướng bằng 1 nếu nó không phải gốc.

Riêng cây **chỉ có một đỉnh**, gốc vừa là lá (không có con) vừa có bậc vô hướng **0**. Vì vậy không nên định nghĩa mọi lá là “đỉnh có bậc vô hướng 1” mà không nói rõ trường hợp `n=1` và cách chọn gốc.

## 3. Độ sâu, mức, chiều cao và đường đi

Để đo “xa gốc bao nhiêu”, bài dùng đơn vị **số cạnh**, không phải số đỉnh:

- **Độ sâu** (*depth*) của nút `v`: số cạnh từ gốc tới `v`.
- **Mức** (*level*): trong bài chọn `level(v) = depth(v)`, nên gốc ở mức 0. Một số tài liệu đánh số mức từ 1; phải kiểm tra quy ước.
- **Chiều cao** (*height*) của nút `v`: số cạnh trên đường đi dài nhất từ `v` xuống một lá trong cây con của nó.
- **Chiều cao của cây**: `height(root)`, bằng độ sâu lớn nhất của các nút.

Với cây ví dụ:

```text
                 A           depth=0
                / \
               B   C         depth=1
              / \   \
             D   E   F       depth=2
                /
               G             depth=3
```

| Nút | Depth | Height | Lý do |
| --- | ---: | ---: | --- |
| `A` | 0 | 3 | Đường dài nhất xuống `G` có 3 cạnh |
| `B` | 1 | 2 | `B → E → G` dài 2 cạnh |
| `C` | 1 | 1 | `C → F` dài 1 cạnh |
| `D` | 2 | 0 | Lá |
| `E` | 2 | 1 | `E → G` |
| `F` | 2 | 0 | Lá |
| `G` | 3 | 0 | Lá |

Với nút lá, chiều cao bằng **0** theo đơn vị cạnh. Nếu tài liệu khác tính số **nút** trên đường đi, giá trị chiều cao sẽ lớn hơn 1. Không trộn hai quy ước trong cùng thuật toán hoặc bảng so sánh.

### 3.1. Công thức truy hồi chiều cao

\[
height(v)=
\begin{cases}
0, & v\text{ không có con},\\
1+\max_{c\text{ là con của }v} height(c), & \text{ngược lại}.
\end{cases}
\]

Trong cây có `n` nút, chiều cao theo số cạnh nằm giữa **0** và **`n-1`**. **Cây nhị phân** không tự bảo đảm chiều cao `O(log n)`: nếu mọi nút chỉ có một con, chiều cao có thể `n-1`. Cần tính cân bằng hoặc ràng buộc hình dạng để đạt chiều cao logarit.

### 3.2. Đường đi giữa hai nút

Trong cây vô hướng, giữa `u` và `v` có **chính xác một đường đi đơn**. Ví dụ giữa `D` và `F` là:

```text
D → B → A → C → F
```

Đường đi này dài **4 cạnh**. Với cây có gốc, có thể mô tả nó bằng **tổ tiên chung gần nhất** (*Lowest Common Ancestor – LCA*): từ `u` đi lên `LCA(u,v)`, rồi đi xuống `v`.

Nếu `w=LCA(u,v)`, số cạnh của đường đi là:

\[
dist(u,v)=depth(u)+depth(v)-2\,depth(w).
\]

Ví dụ `LCA(D,F)=A`, nên `dist(D,F)=2+2-2(0)=4`.

## 4. Biến một cây vô hướng thành phân cấp bằng cách chọn gốc

Xét đồ thị vô hướng có cạnh `AB, AC, BD, BE, CF, EG`. **Không có cạnh nào vốn mang nhãn “cha” hay “con”**. Ta tự chọn gốc.

### 4.1. Chọn `A` làm gốc

```text
A
├── B
│   ├── D
│   └── E
│       └── G
└── C
    └── F
```

Các liên kết được hiểu theo chiều đi **xa gốc `A`**. Đường từ `A` đến `G` là `A→B→E→G`, nên cha của `G` là `E`.

### 4.2. Chọn `B` làm gốc

```text
B
├── A
│   └── C
│       └── F
├── D
└── E
    └── G
```

Lúc này `A` là **con** của `B`; `C` là **cháu** của `B`; `D` là **lá**. Dù quan hệ cha–con, độ sâu và chiều cao thay đổi, **tập đỉnh và tập cạnh vô hướng vẫn giữ nguyên**.

**Kết luận:** một cây vô hướng có thể được “root” theo nhiều cách. Việc chọn gốc không thêm/xóa cạnh mà tạo **hướng diễn giải** và các thuộc tính phụ thuộc gốc.

### 4.3. Vì sao mỗi nút có cha duy nhất sau khi chọn gốc?

Với một nút `v ≠ root`, tính liên thông bảo đảm có **ít nhất một đường đi** từ gốc đến `v`. Tính không chu trình bảo đảm chỉ có **một đường đi đơn**. Nút đứng ngay trước `v` trên đường ấy vì thế xác định duy nhất: đó là `parent(v)`. Nếu `v` có hai cha khác nhau, sẽ tồn tại hai đường đi đơn khác nhau từ gốc đến `v`, mâu thuẫn tính chất cây.

Định hướng các cạnh ra xa gốc tạo một **cây có hướng ra từ gốc** (*out-arborescence*). Đây là một trường hợp đặc biệt của đồ thị có hướng không chu trình (*DAG*) có thêm ràng buộc **mỗi nút khác gốc chỉ có một cha và mọi nút tới được từ gốc**.

## 5. Định lý đặc trưng của cây vô hướng

Với đồ thị vô hướng đơn hữu hạn có **`n≥1` đỉnh** và **`m` cạnh**, các phát biểu sau là tương đương:

1. Đồ thị **liên thông và không có chu trình**.
2. Giữa **mọi cặp đỉnh phân biệt** có **chính xác một đường đi đơn**.
3. Đồ thị **liên thông** và **`m=n-1`**.
4. Đồ thị **không có chu trình** và **`m=n-1`**.
5. Đồ thị là liên thông và nếu **bỏ bất kỳ một cạnh**, nó trở thành **không liên thông** (*minimal connected*).
6. Đồ thị là không chu trình và nếu **thêm một cạnh mới nối hai đỉnh chưa kề**, nó sẽ tạo **một chu trình** (*maximal acyclic*, đối với một tập đỉnh cố định). Với `n=1` hoặc cây có hai đỉnh, điều kiện “cạnh chưa có” có thể không có trường hợp thử, nhưng các đặc trưng chính vẫn đúng.

Điểm cần ghi nhớ:

\[
\boxed{\text{Cây với }n\ge1\text{ đỉnh có đúng }n-1\text{ cạnh.}}
\]

Tuy nhiên, **chỉ thấy `m=n-1` chưa đủ để kết luận đó là cây**. Cần thêm kiểm tra **liên thông** hoặc **không chu trình**.

### 5.1. Phác chứng minh liên thông + không chu trình ⇒ đường đi duy nhất

Tính liên thông bảo đảm có ít nhất một đường đi từ `u` đến `v`. Nếu có **hai đường đi đơn khác nhau**, chúng phải tách nhau ở một đỉnh rồi gặp lại ở một đỉnh sau đó; ghép hai đoạn khác nhau tạo ra **một chu trình**. Điều này mâu thuẫn giả thiết không chu trình. Vậy đường đi là duy nhất.

### 5.2. Phác chứng minh cây có `n-1` cạnh

Một cây hữu hạn có ít nhất hai đỉnh luôn có **ít nhất hai đỉnh lá theo nghĩa đồ thị vô hướng** (bậc 1). Lấy một đường đi đơn dài nhất, hai đầu mút của nó không thể có thêm hàng xóm ngoài đường đi, nếu không đường đi chưa dài nhất hoặc tạo chu trình. Vì vậy hai đầu có bậc 1.

Xóa một lá và cạnh duy nhất kề với nó không làm mất kết nối giữa các đỉnh còn lại và không tạo chu trình. Lặp lại đến khi còn một đỉnh:

```text
n đỉnh → n-1 đỉnh → ... → 2 đỉnh → 1 đỉnh
  xóa 1 cạnh mỗi bước, tổng cộng n-1 cạnh
```

Do đó cây có `n-1` cạnh. Trường hợp `n=1` có `0` cạnh, cũng khớp công thức.

### 5.3. Vì sao liên thông + `n-1` cạnh ⇒ không chu trình?

Một đồ thị liên thông luôn chứa một **cây khung** (*spanning tree*) gồm tất cả `n` đỉnh và đúng `n-1` cạnh, có thể dựng bằng BFS hoặc DFS. Nếu đồ thị ban đầu đã có đúng `n-1` cạnh thì **mọi cạnh của nó** phải là cạnh của cây khung ấy. Vậy đồ thị ban đầu chính là cây khung và không có chu trình.

Ngược lại, một đồ thị **không chu trình** nhưng có `n-1` cạnh cũng phải liên thông: nếu có `c` thành phần liên thông thì nó là một **rừng** (*forest*) với:

\[
m=n-c.
\]

Từ `m=n-1` suy ra `c=1`, tức liên thông.

### 5.4. Cạnh nào của cây cũng là cầu

Trong cây, xóa một cạnh `(u,v)` sẽ tách cây thành **hai thành phần liên thông**. Nếu sau xóa vẫn còn đường đi từ `u` đến `v`, thêm cạnh đã xóa trở lại sẽ tạo một chu trình trong cây ban đầu, điều không thể xảy ra.

Theo ngôn ngữ đồ thị, mọi cạnh của cây là **cầu** (*bridge*). Điều này giải thích vì sao đường đi giữa mọi cặp đỉnh là duy nhất và vì sao việc thay đổi quan hệ cha–con có thể làm phân cấp bị tách rời.

### 5.5. Thêm một cạnh mới sẽ tạo chu trình duy nhất

Giả sử hai đỉnh `u` và `v` trong cây **chưa có cạnh nối trực tiếp**. Chúng đã có đúng một đường đi đơn `P(u,v)`. Khi thêm cạnh `(u,v)`, đường `P(u,v)` và cạnh mới ghép thành một chu trình. Vì trước đó cây không có chu trình và chỉ thêm một cạnh, đó là **chu trình mới duy nhất**.

Ví dụ thêm `D—F` vào cây ở mục 1 tạo chu trình:

```text
D — B — A — C — F — D
```

Đây là cơ sở của nhiều thuật toán trên đồ thị, gồm xây dựng cây khung và phát hiện chu trình khi thêm cạnh.

## 6. Đếm cạnh, tổng số con và tổng bậc

Với cây `n` đỉnh, `n-1` cạnh vô hướng, định lý bắt tay trong đồ thị cho:

\[
\sum_{v\in V} \deg(v)=2|E|=2(n-1).
\]

Trong cây có gốc, mỗi cạnh nối **một cha với một con**; mỗi nút trừ gốc có đúng một cha. Do đó:

\[
\sum_{v\in V} \#children(v)=n-1.
\]

Ví dụ cây `A,B,C,D,E,F,G` có 7 nút và 6 cạnh. Số con lần lượt là:

```text
A:2, B:2, C:1, D:0, E:1, F:0, G:0
Tổng số con = 2+2+1+0+1+0+0 = 6 = n-1
```

Số bậc vô hướng của các đỉnh:

```text
deg(A)=2, deg(B)=3, deg(C)=2,
deg(D)=1, deg(E)=2, deg(F)=1, deg(G)=1
Tổng bậc = 12 = 2*6
```

**Hai phép kiểm tra này hữu ích để phát hiện dữ liệu sai**, nhưng riêng tổng cạnh đúng vẫn không chứng minh rằng cấu trúc liên thông. Cần kiểm tra cả điều kiện kết nối hoặc không chu trình.

### 6.1. Rừng và số thành phần

Một **rừng** là đồ thị vô hướng không có chu trình, có thể gồm nhiều cây rời nhau. Nếu có `c` thành phần liên thông và tổng cộng `n` đỉnh:

\[
|E|=n-c.
\]

Với rừng gồm ba thành phần có lần lượt `4, 2, 1` đỉnh, tổng `n=7`, số cạnh là `(4-1)+(2-1)+(1-1)=4=7-3`.

Một tập nhiều cây gốc độc lập, ví dụ một danh sách các thư mục cấp cao nhất, thường được gọi là **rừng có gốc**. Có thể thêm một **gốc ảo** nối với tất cả gốc hiện có nếu bài toán muốn biểu diễn bằng một cây duy nhất, nhưng việc này **thay đổi tập đỉnh và tập cạnh** nên cần nói rõ.

## 7. Những cấu trúc trông giống cây nhưng không phải cây

Không phải sơ đồ phân cấp nào vẽ bằng các hộp và mũi tên cũng thỏa định nghĩa cây.

### 7.1. Có chu trình

```text
A ── B
 \  /
  C
```

Ba cạnh `AB, BC, CA` tạo tam giác. Ta có thể đi `A→B→C→A` rồi trở lại điểm xuất phát, nên **không phải cây**.

### 7.2. Không liên thông

```text
A ── B      C ── D
```

Có hai thành phần liên thông, mỗi thành phần là một cây; toàn bộ cấu trúc là **rừng**, không phải một cây.

### 7.3. Có đúng `n-1` cạnh nhưng vẫn không phải cây

```text
A ── B        D (cô lập)
 \  /
  C
```

Có `n=4` đỉnh và `m=3=n-1` cạnh, nhưng tam giác `A,B,C` có chu trình và `D` không kết nối với chúng. **Đếm cạnh không đủ**: cần kiểm tra liên thông hoặc không chu trình.

### 7.4. Một nút có hai cha: DAG nhưng không phải cây phân cấp thông thường

```text
        A
       / \
      B   C
       \ /
        D
```

Nếu mũi tên hướng từ trên xuống, `D` có **hai cha** là `B` và `C`. Đồ thị có hướng này có thể **không có chu trình có hướng**, tức là một **DAG**, nhưng **không phải cây có gốc** với quy tắc mỗi nút khác gốc chỉ có một cha. Bỏ hướng các cạnh cho ta chu trình vô hướng `A—B—D—C—A`.

Điều này xuất hiện trong công việc có **nhiều người quản lý**, khóa học có **nhiều điều kiện tiên quyết**, hệ thống phụ thuộc gói phần mềm và taxonomy cho phép **nhiều danh mục cha**. Khi đó nên dùng **DAG hoặc đồ thị**, không ép dữ liệu vào cây nếu điều đó làm mất thông tin.

### 7.5. Chỉ có “mỗi nút một cha” vẫn chưa đủ

Xét 4 nút với thông tin `parent(A)=null`, `parent(B)=C`, `parent(C)=B`, `parent(D)=A`. Mỗi nút khác `A` đều có đúng một cha, nhưng `B` và `C` tạo **chu trình cha**, không đi tới được `A`. Đây **không phải** cây có gốc hợp lệ.

Để kiểm tra phân cấp đúng, cần bảo đảm **một gốc duy nhất**, **mọi nút tới được từ gốc** và **không có chu trình** (hoặc một bộ điều kiện tương đương).

## 8. Biểu diễn cây trong bộ nhớ

Một cây có thể được biểu diễn bằng nhiều cách. Mỗi cách làm một loại thao tác thuận tiện hơn.

### 8.1. Nút có danh sách con

```python
class Node:
    def __init__(self, value):
        self.value = value
        self.children = []


a = Node("A")
b = Node("B")
c = Node("C")
a.children = [b, c]
```

Ưu điểm: biểu diễn trực tiếp phân cấp; đi từ cha xuống con dễ dàng. Nhược điểm: muốn tìm **cha** của một nút cần thêm con trỏ `parent` hoặc phải tìm từ gốc. Nếu muốn cây **không có thứ tự**, bản thân thứ tự phần tử trong `children` chỉ là chi tiết lưu trữ, không nhất thiết là ngữ nghĩa.

### 8.2. Mảng cha (*parent array*)

Đánh số đỉnh từ `0` đến `n-1`, giữ `parent[v]`:

```text
Đỉnh:    0    1    2    3    4    5    6
Tên:     A    B    C    D    E    F    G
Cha:    None  0    0    1    1    2    4
```

**Ưu điểm:** tìm cha **`O(1)`**, thuận tiện đi ngược lên gốc và mô tả mỗi nút đúng một cha. **Nhược điểm:** nếu chỉ có mảng cha, muốn liệt kê mọi con của một nút có thể phải quét tất cả `n` entry, tức **`O(n)`**. Có thể dựng kèm **danh sách con** để liệt kê con trực tiếp nhanh hơn.

Một mảng cha **không tự bảo đảm hợp lệ**: có thể có chỉ số ngoài miền, nhiều gốc, vòng cha hoặc thành phần không đi tới gốc.

### 8.3. Danh sách kề của đồ thị vô hướng

```python
adjacency = [
    [1, 2],       # A = 0, kề B và C
    [0, 3, 4],    # B = 1, kề A, D, E
    [0, 5],       # C = 2, kề A, F
    [1],          # D = 3
    [1, 6],       # E = 4, kề B, G
    [2],          # F = 5
    [4],          # G = 6
]
```

Mỗi cạnh vô hướng `u—v` xuất hiện **hai lần** trong danh sách kề: `v` trong `adjacency[u]` và `u` trong `adjacency[v]`. Vì cây có `n-1` cạnh, tổng số phần tử của các danh sách kề là **`2(n-1)`**.

**Ưu điểm:** biểu diễn trung lập với gốc, duyệt BFS/DFS dễ, chọn gốc khác chỉ cần chạy lại phép duyệt. **Nhược điểm:** nếu chưa có metadata `parent`, chưa biết cạnh nào là cha–con.

### 8.4. So sánh các cách biểu diễn

| Biểu diễn | Tìm cha | Liệt kê con | Đổi gốc | Bộ nhớ cơ bản |
| --- | --- | --- | --- | --- |
| Nút + `children` | Không trực tiếp nếu thiếu `parent` | Trực tiếp, theo số con | Cần xây lại hướng liên kết | `O(n)` tham chiếu/nút |
| Mảng `parent` | `O(1)` | `O(n)` nếu không có chỉ mục con | Phải tính lại `parent` | `O(n)` |
| Mảng `parent` + danh sách con | `O(1)` | `O(k)` với `k` con | Phải cập nhật cả hai cấu trúc | `O(n)` |
| Danh sách kề vô hướng | Cần chọn gốc/chạy duyệt | Cần định hướng theo gốc | Dễ chọn gốc rồi duyệt lại | `O(n+m)=O(n)` với cây |
| Ma trận kề `n×n` | Không trực tiếp | Quét một hàng `O(n)` | Không đổi ma trận, nhưng phải định hướng lại | `O(n^2)` |

Với cây thưa (`m=n-1`), **danh sách kề thường tiết kiệm hơn ma trận kề**. Tuy nhiên, ma trận kề vẫn hữu ích khi bài toán cần kiểm tra một cạnh bất kỳ theo ô `[u][v]` trong **`O(1)`** và `n` nhỏ.

## 9. Từ danh sách kề tới cây có gốc bằng BFS

Từ một cây vô hướng, ta chọn gốc `r`, rồi dùng **BFS** (*Breadth-First Search*) để tính cha và độ sâu:

```text
root_tree(G, r):
    parent[r] = None
    depth[r] = 0
    queue = [r]
    đánh dấu r đã thăm

    while queue không rỗng:
        u = lấy đầu queue
        for v kề u:
            if v chưa thăm:
                đánh dấu v đã thăm
                parent[v] = u
                depth[v] = depth[u] + 1
                thêm v vào cuối queue
```

Vì cây không có chu trình, mỗi nút khác gốc được phát hiện qua **cạnh duy nhất trên đường từ gốc**. Do đó `parent[v]` là cha đúng. BFS duyệt theo khoảng cách từ gốc, nên `depth[v]` cũng đúng theo số cạnh.

Trong **đồ thị vô hướng bất kỳ** có chu trình, BFS vẫn có thể tạo ra **một cây BFS** gồm các cạnh dùng để phát hiện đỉnh, nhưng **không phải mọi cạnh của đồ thị gốc đều thuộc cây BFS**. Điều này rất quan trọng: **cây duyệt sinh từ đồ thị không chứng minh đồ thị ban đầu là cây**.

### 9.1. DFS cũng có thể chọn cha, nhưng phải kiểm tra giả thiết

**DFS** (*Depth-First Search*) cũng xây được cha và chiều sâu. Trên **cây thật**, đường từ gốc tới mỗi đỉnh là duy nhất nên BFS và DFS xác định **cùng quan hệ cha–con** (bỏ qua thứ tự duyệt các anh chị em). Trên đồ thị có nhiều đường đi, các cây duyệt BFS và DFS có thể **khác nhau**, còn độ sâu trong cây DFS không nhất thiết bằng khoảng cách ngắn nhất của đồ thị gốc.

Với danh sách kề, cả BFS và DFS duyệt mọi đỉnh và cạnh trong **`O(n+m)`**, tức **`O(n)`** khi đầu vào đã được xác nhận là một cây. BFS cần hàng đợi; DFS có thể dùng stack hoặc đệ quy. Đệ quy trên một cây dạng chuỗi rất sâu có thể **vượt giới hạn call stack**; dùng stack/hàng đợi tường minh sẽ giúp kiểm soát tài nguyên hơn.

## 10. Cài đặt Python: xác minh đồ thị là cây và dựng phân cấp

Đoạn mã dưới đây nhận **đồ thị vô hướng đơn** biểu diễn bằng danh sách kề, với đỉnh `0..n-1`. Nó kiểm tra:

1. Đồ thị không rỗng, gốc hợp lệ.
2. Các hàng xóm có chỉ số hợp lệ; không có **self-loop** và cạnh lặp.
3. Danh sách kề **đối xứng**: `v` kề `u` thì `u` phải kề `v`.
4. Số cạnh **`n-1`**.
5. Tất cả đỉnh **tới được từ gốc**.

Nhờ định lý ở mục 5, điều kiện **liên thông + `n-1` cạnh** đủ chứng minh không có chu trình. Sau khi xác nhận, mã dựng `parent`, `depth`, `children` và `height`.

```python
from collections import deque


def describe_tree(adjacency: list[list[int]], root: int = 0) -> dict:
    n = len(adjacency)
    if n == 0:
        raise ValueError("Ví dụ này yêu cầu cây có ít nhất một đỉnh")
    if type(root) is not int or not (0 <= root < n):
        raise ValueError("root không hợp lệ")

    # 1. Xây tập hàng xóm; kiểm tra self-loop và cạnh lặp.
    neighbor_sets = []
    for u, neighbors in enumerate(adjacency):
        seen = set()
        for v in neighbors:
            if type(v) is not int or not (0 <= v < n):
                raise ValueError("Đỉnh kề nằm ngoài 0..n-1")
            if u == v:
                raise ValueError("Không cho phép self-loop")
            if v in seen:
                raise ValueError("Cạnh lặp trong danh sách kề")
            seen.add(v)
        neighbor_sets.append(seen)

    # 2. Mỗi cạnh vô hướng phải xuất hiện ở cả hai phía.
    for u, neighbors in enumerate(neighbor_sets):
        for v in neighbors:
            if u not in neighbor_sets[v]:
                raise ValueError("Danh sách kề không đối xứng")

    twice_edges = sum(len(neighbors) for neighbors in neighbor_sets)
    if twice_edges != 2 * (n - 1):
        raise ValueError("Số cạnh không bằng n-1")

    # 3. BFS kiểm tra liên thông và dựng parent/depth.
    parent = [None] * n
    depth = [-1] * n
    depth[root] = 0
    order = []
    queue = deque([root])

    while queue:
        u = queue.popleft()
        order.append(u)
        for v in adjacency[u]:
            if depth[v] != -1:
                continue
            depth[v] = depth[u] + 1
            parent[v] = u
            queue.append(v)

    if len(order) != n:
        raise ValueError("Đồ thị không liên thông")

    # 4. Biểu diễn cây có gốc bằng danh sách con.
    children = [[] for _ in range(n)]
    for v in range(n):
        if v != root:
            children[parent[v]].append(v)

    # 5. Duyệt ngược thứ tự BFS: con luôn được tính trước cha.
    height = [0] * n
    for u in reversed(order):
        if children[u]:
            height[u] = 1 + max(height[c] for c in children[u])

    return {
        "root": root,
        "parent": parent,
        "depth": depth,
        "children": children,
        "height": height,
        "tree_height": height[root],
        "edges": n - 1,
    }
```

### 10.1. Ví dụ thành công

```python
adj = [
    [1, 2],
    [0, 3, 4],
    [0, 5],
    [1],
    [1, 6],
    [2],
    [4],
]

t = describe_tree(adj, root=0)

assert t["edges"] == 6
assert t["parent"] == [None, 0, 0, 1, 1, 2, 4]
assert t["depth"] == [0, 1, 1, 2, 2, 2, 3]
assert t["height"] == [3, 2, 1, 0, 1, 0, 0]
assert t["tree_height"] == 3
assert t["children"][1] == [3, 4]
```

### 10.2. Phản ví dụ: đủ `n-1` cạnh nhưng không liên thông

```python
bad = [
    [1, 2],  # 0 nối 1 và 2
    [0, 2],  # tam giác 0-1-2
    [0, 1],
    [],      # đỉnh 3 cô lập
]

try:
    describe_tree(bad)
except ValueError as error:
    print(error)  # "Đồ thị không liên thông"
```

Đồ thị `bad` có `n=4`, đúng `3=n-1` cạnh, nhưng không phải cây. Phép kiểm tra BFS là bước quyết định để phát hiện lỗi này.

### 10.3. Trường hợp chỉ một nút

```python
single = describe_tree([[]], root=0)
assert single["edges"] == 0
assert single["parent"] == [None]
assert single["depth"] == [0]
assert single["height"] == [0]
assert single["children"] == [[]]
```

Đây là cây hợp lệ với một đỉnh, không cạnh và một gốc đồng thời là lá.

### 10.4. Độ phức tạp của mã minh họa

Gọi `n` là số đỉnh và `m` là số cạnh:

- Xây tập hàng xóm và kiểm tra đối xứng: **`O(n+m)` kỳ vọng** với phép tra cứu set hash cho số nguyên.
- Đếm số cạnh, BFS, tạo danh sách con và tính chiều cao: **`O(n+m)`**.
- Tổng thời gian: **`O(n+m)` kỳ vọng**; riêng khi đầu vào là cây, `m=n-1`, nên **`O(n)`**.
- Bộ nhớ phụ cho `neighbor_sets`, `parent`, `depth`, `queue`, `order`, `children`, `height`: **`O(n+m)`**, bằng **`O(n)`** với cây.

Phần `height` được tính bằng **thứ tự BFS đảo ngược**: mỗi cha luôn xuất hiện trước con khi BFS bắt đầu từ gốc, nên trong danh sách đảo ngược, chiều cao của các con đã có trước khi tính cha. Đây là ví dụ một **thứ tự xử lý phụ thuộc** giúp tính một thuộc tính phân cấp mà không cần đệ quy.

**Lưu ý:** mã phục vụ học thuật với dữ liệu đọc tuần tự, không có sửa cạnh đồng thời. Nó không thực hiện kiểm thử bằng cách chạy script trong tài liệu này.

## 11. Kiểm tra cây khi chỉ có mảng cha

Nhiều hệ thống lưu phân cấp bằng `parent[v]` mà không có danh sách cạnh vô hướng. Ví dụ:

```text
parent = [None, 0, 0, 1, 1, 2, 4]
root = 0
```

Để kiểm tra cây có gốc:

1. Đúng **một** nút có `parent=None` (gốc); các nút khác có đúng một cha hợp lệ.
2. Không có `parent[v]=v` với nút khác gốc.
3. Đi theo quan hệ cha từ **mọi** nút cuối cùng đều tới **cùng gốc**, không rơi vào vòng.
4. Nếu biểu diễn có thêm danh sách con, các liên kết cha–con ở hai phía phải **nhất quán**.

Một cách kiểm tra là dựng danh sách `children` từ `parent`, rồi BFS/DFS từ gốc. Nếu **tất cả `n` đỉnh đều tới được**, và mỗi nút khác gốc có đúng một cha, cấu trúc có đúng `n-1` cạnh định hướng cha–con; nó là cây có gốc hợp lệ.

**Sai lầm phổ biến:** chỉ kiểm tra “mọi nút khác root đều có một parent” mà bỏ qua việc tới được root. Một chu trình tách riêng `B↔C` vẫn có thể vượt qua phép kiểm tra đó.

### 11.1. Cây có gốc không bắt buộc là cây nhị phân

Trong ví dụ, `A` có hai con; nhưng cây tổng quát có thể cho phép **0, 1, 2 hoặc nhiều con**. Một **cây nhị phân** giới hạn mỗi nút có tối đa hai vị trí con thường được phân biệt **trái/phải**. Một **cây tìm kiếm nhị phân (BST)** còn thêm bất biến **thứ tự khóa**; **heap** thêm bất biến ưu tiên cha–con cùng ràng buộc hình dạng.

Vì vậy, chỉ nghe từ “tree” không đủ để suy ra:

- Mỗi nút có tối đa hai con.
- Các khóa đã được sắp xếp.
- Chiều cao `O(log n)`.
- Phần tử nhỏ nhất hoặc lớn nhất nằm ở gốc.

Mọi tính chất bổ sung phải xuất phát từ **loại cây cụ thể và bất biến của nó**.

## 12. Duyệt cây: từ quan hệ phân cấp tới thuật toán

Biết cây có gốc giúp tổ chức các phép duyệt theo ý nghĩa cha–con.

### 12.1. Duyệt trước (*preorder DFS*)

Xử lý nút **trước** các cây con. Với thứ tự con trong sơ đồ `B` trước `C`, `D` trước `E`, kết quả:

```text
A, B, D, E, G, C, F
```

Thích hợp khi muốn **tạo cha trước con**, in cấu trúc phân cấp có thụt dòng hoặc xây dựng biểu diễn sao chép.

### 12.2. Duyệt sau (*postorder DFS*)

Xử lý các cây con **trước** rồi mới xử lý cha:

```text
D, G, E, B, F, C, A
```

Thích hợp tính **chiều cao**, kích thước cây con hoặc giải phóng/xóa toàn bộ một cây con khi quyền sở hữu cho phép.

### 12.3. Duyệt theo mức (*BFS/level order*)

Xử lý gốc rồi tới các nút độ sâu 1, 2, 3, ...:

```text
A, B, C, D, E, F, G
```

Thích hợp tính depth hoặc tìm nút gần gốc nhất thỏa một điều kiện. Kết quả ở **cùng một mức** có thể phụ thuộc thứ tự con trong biểu diễn. Nếu cây không có thứ tự, đừng coi thứ tự giữa anh chị em là bất biến.

### 12.4. Bảng chi phí

| Thao tác | Chi phí điển hình | Ghi chú |
| --- | --- | --- |
| Duyệt toàn bộ cây `n` nút | `O(n)` | Mỗi nút/cạnh được xét số lần hằng số |
| Tính depth của mọi nút | `O(n)` | BFS/DFS từ gốc |
| Tính height của mọi nút | `O(n)` | Duyệt từ con về cha |
| Đi từ một nút lên gốc | `O(depth)` | Nếu có con trỏ cha |
| Liệt kê `k` con trực tiếp | `O(k)` | Nếu có danh sách con |
| Duyệt cây con có `s` nút | `O(s)` | Nếu biểu diễn cho phép đi xuống |
| Kiểm tra khóa/giá trị tùy ý | Có thể `O(n)` | Cây tổng quát không tự là BST/hash map |

**Bộ nhớ duyệt:** BFS có thể phải giữ **một mức rất rộng** trong queue; DFS đệ quy dùng call stack theo **chiều cao `h`**. Với DFS lặp bằng stack tường minh, số mục chờ cũng phụ thuộc cách xếp các con và có thể tới `O(n)` ở cây phân nhánh rất rộng. Vì thế không nên tự động coi mọi cách cài DFS chỉ tốn `O(h)` bộ nhớ.

## 13. Thao tác cấu trúc: thêm con, cắt cây con và đổi cha

Với một cây có gốc, thao tác cần bảo toàn **không chu trình**, **đường từ gốc tới mọi nút**, và **mỗi nút khác gốc đúng một cha**.

### 13.1. Thêm một nút mới làm con

Nếu `x` là một nút **mới, chưa thuộc cây** và `p` là nút đang có, ta có thể thêm cạnh `p→x`:

```text
Trước:  p             Sau:  p
                          /
                         x
```

Thao tác tăng số đỉnh `n` thêm 1, tăng số cạnh `m` thêm 1, nên vẫn có `m=n-1`. Nút mới chỉ nối vào cây qua một cạnh và không thể tạo chu trình vì trước đó chưa thuộc cây. Nếu `x` đã thuộc cây, thao tác thêm cạnh có thể tạo **chu trình**, cần xử lý như **di chuyển cây con** thay vì thêm nút mới.

### 13.2. Cắt một cạnh cha–con

Nếu cắt cạnh `p→x`, toàn bộ cây con tại `x` tách thành một thành phần riêng. Kết quả là **rừng hai cây**:

```text
Cây gốc còn lại        Cây con tách ra
        ...                   x
        p                    / \
                             ... ...
```

Không thể giữ một cây liên thông duy nhất nếu chỉ xóa cạnh mà không xóa cả cây con hoặc gắn nó trở lại nơi khác. Việc “xóa một nút” vì vậy phải quy định rõ: **xóa cả cây con**, **chỉ xóa nút và nối lại con**, hay **tách cây con khỏi hệ thống**; mỗi lựa chọn có ngữ nghĩa khác nhau.

### 13.3. Chuyển cây con sang cha mới

Muốn chuyển cây con tại `x` sang dưới nút `q`:

1. `x` không được là gốc nếu vẫn muốn giữ gốc cũ.
2. `q` phải là nút đang thuộc cây.
3. **`q` không được nằm trong cây con tại `x`**, kể cả `q=x`.
4. Tháo cạnh từ cha cũ của `x`, rồi nối `q→x`; cập nhật metadata, độ sâu/chiều cao và các chỉ mục phụ liên quan.

Nếu `q` là hậu duệ của `x`, nối `q→x` sẽ tạo vòng cha–con. Đây là một lỗi rất nguy hiểm trong trình quản lý thư mục, UI cây danh mục hoặc hệ thống công việc. Cần **kiểm tra khả năng tới được/cây con** trước khi đổi cha, và nếu dữ liệu có thể bị sửa đồng thời thì thao tác kiểm tra–chuyển phải được đồng bộ.

## 14. Các ứng dụng: lúc nào mô hình cây là đúng?

### 14.1. Cây thư mục

Mỗi thư mục hoặc mục có thể có một **thư mục chứa trực tiếp** trong mô hình phân cấp đơn giản. Đi từ thư mục gốc tới một mục tạo đường đi duy nhất, nên `parent`, `children`, depth và cây con đều có ý nghĩa.

**Giới hạn:** hệ thống tệp thực có thể hỗ trợ **hard link, symbolic link, mount point** hoặc cơ chế tham chiếu khác. Nếu tính cả các liên kết tham chiếu này như cạnh cấu trúc, toàn bộ mạng quan hệ **không còn nhất thiết là một cây**. Khi xây cây thư mục, phải nêu rõ đang xét **quan hệ chứa thư mục chính** hay mọi loại liên kết.

### 14.2. Sơ đồ tổ chức

Một tổ chức **mỗi người có một cấp quản lý trực tiếp**, tất cả báo cáo lên một lãnh đạo cao nhất, có thể mô hình hóa bằng cây có gốc. Nếu một thành viên có hai quản lý trong mô hình **matrix organization**, quan hệ quản lý có thể là **DAG** và không còn phù hợp với cây đơn nhất.

### 14.3. Cây cú pháp và DOM

Một cây phân tích biểu thức mô tả các toán tử và toán hạng dưới quan hệ cha–con. Ví dụ:

```text
      (+)
     /   \
    (*)   5
   /   \
  2     3
```

Ở đây mỗi toán hạng có vị trí trong cấu trúc biểu thức; **thứ tự con trái/phải có ý nghĩa** cho nhiều phép toán (đặc biệt `-` hoặc `/`). DOM của tài liệu cũng được tổ chức theo cây nút cha–con trong mô hình cấu trúc, dù các liên kết tham chiếu, sự kiện và quan hệ ngoài DOM có thể không phải cạnh của chính cây ấy.

### 14.4. Cây khung trong đồ thị

Một mạng đường đi có chu trình không phải cây, nhưng ta có thể chọn **một tập cạnh nối được tất cả đỉnh mà không tạo chu trình**. Tập cạnh đó là **cây khung** (*spanning tree*) nếu đồ thị liên thông.

```text
Đồ thị gốc có nhiều tuyến thay thế
      ↓ chọn n-1 cạnh bảo đảm kết nối
Cây khung: đường đi giữa hai đỉnh là duy nhất
```

Thuật toán **BFS** tạo cây khung theo thứ tự mức từ gốc; trên đồ thị vô hướng không trọng số, đường từ gốc tới mỗi đỉnh trong cây BFS là **đường ngắn nhất theo số cạnh của đồ thị gốc**. **DFS** cũng tạo cây khung, nhưng không bảo đảm đường trong cây DFS là ngắn nhất. Nếu đồ thị có trọng số và cần tổng trọng số nhỏ nhất, bài toán là **minimum spanning tree (MST)** với thuật toán phù hợp.

**Không nhầm cây khung với đồ thị gốc:** những cạnh không chọn vẫn tồn tại trong đồ thị gốc; cây khung chỉ là một **cấu trúc con**.

## 15. Tính chất đường đi duy nhất và bài toán tổ tiên chung

Một lợi thế đặc biệt của cây là đường đi giữa hai nút duy nhất, không cần lựa chọn giữa nhiều tuyến.

Giả sử đã có `parent` và `depth`, muốn tìm `LCA(u,v)`:

1. Nếu `u` sâu hơn `v`, đi từ `u` lên cha cho đến khi hai nút có cùng độ sâu; làm tương tự cho `v` nếu cần.
2. Khi cùng độ sâu, đi **cả hai lên một bước** đến khi chúng trùng nhau.
3. Nút gặp nhau đầu tiên là LCA.

```python
def lca_with_parents(u, v, parent, depth):
    while depth[u] > depth[v]:
        u = parent[u]
    while depth[v] > depth[u]:
        v = parent[v]
    while u != v:
        u = parent[u]
        v = parent[v]
    return u


parents = [None, 0, 0, 1, 1, 2, 4]
depths = [0, 1, 1, 2, 2, 2, 3]

assert lca_with_parents(3, 5, parents, depths) == 0  # D, F
assert lca_with_parents(3, 6, parents, depths) == 1  # D, G
```

Thuật toán dùng **`O(h)` thời gian** trong cây cao `h` và **`O(1)` bộ nhớ phụ** khi đã có mảng cha/độ sâu. Với nhiều truy vấn LCA, có thể tiền xử lý **binary lifting** trong `O(n log n)` thời gian/bộ nhớ rồi trả lời khoảng **`O(log n)`** mỗi truy vấn. Những kỹ thuật này dựa trên bất biến **cha duy nhất và đường đi duy nhất**; chúng không áp dụng trực tiếp như thế cho một đồ thị có nhiều đường đi.

## 16. Kiểm thử các bất biến của cây

Một bộ kiểm thử tốt phải phân biệt **cây hợp lệ** với cấu trúc vi phạm một điều kiện, kể cả khi phép đếm cạnh vẫn đúng.

| Trường hợp | Liên thông? | Có chu trình? | Có phải cây? |
| --- | --- | --- | --- |
| Một đỉnh, không cạnh | Có (quy ước chuẩn cho 1 đỉnh) | Không | **Có** |
| Hai đỉnh nối một cạnh | Có | Không | **Có** |
| Một đường thẳng `A—B—C—D` | Có | Không | **Có** |
| Một ngôi sao, một tâm nối mọi lá | Có | Không | **Có** |
| Tam giác `A—B—C—A` | Có | **Có** | Không |
| Hai thành phần `A—B`, `C—D` | **Không** | Không | Không (rừng) |
| Tam giác cộng một đỉnh cô lập | **Không** | **Có** | Không, dù `m=n-1` |
| Hai nút có hai cạnh song song | Không hợp lệ theo mô hình đơn | Không xét | Không thuộc phạm vi cây đơn |
| Một nút có cạnh `A—A` | Không hợp lệ theo mô hình đơn | Cạnh khuyên | Không |

### 16.1. Các ca biên nên thử trong code

```python
# Một đỉnh
assert describe_tree([[]])["tree_height"] == 0

# Chuỗi 4 đỉnh: chiều cao 3 nếu gốc là một đầu
path = [[1], [0, 2], [1, 3], [2]]
assert describe_tree(path, root=0)["tree_height"] == 3

# Ngôi sao: chiều cao 1 nếu gốc là tâm
star = [[1, 2, 3], [0], [0], [0]]
assert describe_tree(star, root=0)["tree_height"] == 1

# Chọn gốc tại lá làm chiều cao thay đổi
assert describe_tree(star, root=1)["tree_height"] == 2

# Tam giác: n=3, m=3, không phải cây
triangle = [[1, 2], [0, 2], [0, 1]]
try:
    describe_tree(triangle)
    assert False, "Phải từ chối tam giác"
except ValueError:
    pass

# Danh sách kề không đối xứng: từ chối đầu vào sai
try:
    describe_tree([[1], []])
    assert False, "Phải từ chối cạnh một chiều"
except ValueError:
    pass
```

Ngoài các ví dụ cố định, có thể tạo ngẫu nhiên cây bằng cách **thêm một đỉnh mới với một cạnh nối tới một đỉnh đang có**, rồi xác minh `n-1` cạnh, tính liên thông và quan hệ cha–con sau khi root. Để kiểm thử phản ví dụ, thử thêm một cạnh **giữa hai đỉnh đã có** nhằm tạo chu trình hoặc xóa một cạnh nhằm làm đồ thị không liên thông.

**Kiểm thử không thay thế chứng minh**: lý do công thức `n-1` đủ khi đi cùng tính liên thông phải được dựa vào định lý; chạy nhiều trường hợp chỉ hỗ trợ phát hiện lỗi cài đặt.

## 17. Những nhầm lẫn thường gặp

1. **“Cây bắt buộc có gốc.”** Cây vô hướng được định nghĩa không cần gốc; gốc chỉ cần cho diễn giải phân cấp.
2. **“Cây là đồ thị có `n-1` cạnh.”** Chỉ đếm cạnh chưa đủ; tam giác cộng đỉnh cô lập là phản ví dụ.
3. **“Đồ thị liên thông là cây.”** Một tam giác liên thông nhưng có chu trình.
4. **“Đồ thị không chu trình là cây.”** Một rừng nhiều thành phần không chu trình nhưng không phải một cây.
5. **“Mỗi nút ngoài gốc có một cha là đủ.”** Một vòng cha nằm ngoài thành phần gốc vẫn vi phạm cây.
6. **“Đỉnh có bậc vô hướng 1 luôn là lá của cây có gốc.”** Gốc có một con có thể bậc 1 nhưng không phải lá theo nghĩa không có con.
7. **“Depth và height là cùng đại lượng.”** Depth đo từ gốc xuống nút; height đo từ nút xuống lá xa nhất.
8. **“Mọi cây có chiều cao `O(log n)`.”** Cây chuỗi có chiều cao `n-1`; kể cả cây nhị phân cũng có thể lệch.
9. **“Cây tổng quát là cây nhị phân.”** Cây tổng quát không giới hạn mỗi nút hai con.
10. **“Mọi DAG là cây.”** DAG có thể cho một nút nhiều cha; underlying undirected graph có thể có chu trình.
11. **“Tìm thấy một cây BFS nghĩa là đồ thị ban đầu không có chu trình.”** BFS/DFS tạo cây duyệt trên cả đồ thị có chu trình.
12. **“Một cạnh xuất hiện hai lần trong danh sách kề là hai cạnh khác nhau.”** Với đồ thị vô hướng, hai entry đối xứng thường biểu diễn **một** cạnh.
13. **“Thay gốc làm thay đổi đồ thị vô hướng.”** Thay gốc đổi parent/depth/height chứ không đổi tập cạnh vô hướng.
14. **“Cắt một cạnh không ảnh hưởng các nút khác.”** Trong cây, mọi cạnh là cầu; cắt sẽ tách thành hai thành phần.
15. **“Có thể gắn một cây con vào bất kỳ hậu duệ nào của nó.”** Làm vậy tạo chu trình cha–con.
16. **“Đi từ một giá trị tới nút trong cây luôn `O(log n)`.”** Một cây tổng quát không tự duy trì thứ tự tìm kiếm; tìm giá trị có thể phải duyệt `O(n)`.
17. **“DFS dùng đệ quy không có rủi ro.”** Cây cao lớn có thể vượt giới hạn call stack.
18. **“Thứ tự các con luôn có ý nghĩa.”** Chỉ cây có thứ tự hoặc bài toán cụ thể mới yêu cầu điều ấy.

## 18. Bài tập tự luyện và gợi ý

**Bài 1.** Đồ thị vô hướng có `n=9` đỉnh và được khẳng định là cây. Nó phải có bao nhiêu cạnh? Nếu số cạnh là 9, kết luận gì?

*Gợi ý:* Cây phải có `8` cạnh. Với 9 cạnh, đồ thị **không thể là cây** theo mô hình đơn; nếu liên thông thì chứa ít nhất một chu trình.

**Bài 2.** Một đồ thị có `n=5` đỉnh, `m=4` cạnh. Có chắc là cây không? Hãy xây một phản ví dụ.

*Gợi ý:* Không. Một tam giác (`3` cạnh) cộng một đoạn nối hai đỉnh còn lại (`1` cạnh) tạo `2` thành phần, tổng `5` đỉnh, `4` cạnh.

**Bài 3.** Dùng cây `A,B,C,D,E,F,G` ở đầu bài. Khi chọn gốc `A`, hãy ghi cha, depth, height của `E` và `G`. Sau đó chọn `B` làm gốc và so sánh depth của `A`, `F`.

*Gợi ý:* Với gốc `A`, `parent(E)=B`, `depth(E)=2`, `height(E)=1`; `parent(G)=E`, `depth(G)=3`, `height(G)=0`. Với gốc `B`, `depth(A)=1`, `depth(F)=3`.

**Bài 4.** Vì sao trong một cây vô hướng có đúng một đường đi đơn giữa hai đỉnh? Điều gì xảy ra khi thêm một cạnh nối hai đỉnh trước đó không kề nhau?

*Gợi ý:* Hai đường khác nhau sẽ tạo chu trình. Cạnh mới ghép với đường cũ duy nhất để tạo đúng một chu trình.

**Bài 5.** Mảng cha `[None, 2, 1, 0]` có đúng một gốc `0`; ba nút khác gốc đều có cha. Nó có biểu diễn cây hợp lệ không?

*Gợi ý:* Không. Nút `1` và `2` tạo vòng `1↔2`, không đi tới gốc `0`; tính “một cha” chưa đủ.

**Bài 6.** Một rừng có `n=12` đỉnh, `c=3` thành phần liên thông. Rừng có bao nhiêu cạnh? Nếu muốn nối thành một cây bằng cách thêm cạnh giữa các thành phần, cần thêm tối thiểu bao nhiêu cạnh?

*Gợi ý:* `m=n-c=9`; cần thêm `c-1=2` cạnh, mỗi cạnh nối hai thành phần trước đó khác nhau.

**Bài 7.** Một cây có `n=6` đỉnh. Tổng bậc vô hướng là bao nhiêu? Tổng số con trên tất cả nút sau khi chọn gốc là bao nhiêu?

*Gợi ý:* Tổng bậc là `2(n-1)=10`; tổng số con bằng `n-1=5`.

**Bài 8.** Với danh sách kề `[[1,2],[0,3],[0],[1]]`, chọn gốc `0`. Hãy tính `parent`, `depth` và `height`.

*Gợi ý:* `parent=[None,0,0,1]`, `depth=[0,1,1,2]`, `height=[2,1,0,0]`.

**Bài 9.** Một cây thư mục cho phép tạo **symlink** tới thư mục tổ tiên. Nếu đưa symlink vào quan hệ cạnh cấu trúc như cạnh cha–con, còn bảo đảm cây không chu trình không?

*Gợi ý:* Không. Phải tách quan hệ **chứa trực tiếp** khỏi quan hệ **tham chiếu**, hoặc xử lý bằng mô hình đồ thị.

**Bài 10.** Trong một ứng dụng quản lý danh mục, muốn chuyển cây con tại `x` sang cha mới `q`. Những điều kiện tối thiểu phải kiểm tra để không tạo chu trình hoặc tách hệ thống?

*Gợi ý:* `x` và `q` phải là nút hợp lệ; `q` không nằm trong cây con của `x`; thao tác tháo–nối cần nhất quán và được đồng bộ nếu có sửa đồng thời.

**Bài 11.** Cho cây gốc `A` ở đầu bài. Tìm `LCA(D,G)`, `LCA(E,F)` và tính khoảng cách giữa `D` với `G` theo số cạnh.

*Gợi ý:* `LCA(D,G)=B`, `LCA(E,F)=A`; `dist(D,G)=depth(D)+depth(G)-2depth(B)=2+3-2=3`.

**Bài 12.** Giải thích vì sao một **BFS tree** của đồ thị có chu trình vẫn là cây, nhưng đồ thị gốc không phải cây.

*Gợi ý:* BFS chọn **một cạnh phát hiện** cho mỗi đỉnh khác gốc, nên có `n-1` cạnh nếu đồ thị liên thông và không tạo vòng trong cây duyệt. Các cạnh không chọn vẫn thuộc đồ thị gốc và có thể tạo chu trình.

## 19. Ghi nhớ trọng tâm

- **Cây vô hướng** là đồ thị đơn hữu hạn **liên thông, không chu trình**; không cần định nghĩa gốc từ đầu.
- **Chọn gốc** biến cây vô hướng thành **cây phân cấp**: mỗi nút khác gốc có **một cha duy nhất**, mọi nút tới được từ gốc, hướng cha–con không chứa chu trình.
- Với `n≥1` đỉnh, cây có **`n-1` cạnh**, tổng bậc vô hướng **`2(n-1)`**, tổng số con sau khi chọn gốc **`n-1`**.
- Giữa **hai đỉnh bất kỳ có đúng một đường đi đơn**. Xóa bất kỳ cạnh nào sẽ làm mất liên thông; thêm cạnh mới giữa hai đỉnh chưa kề sẽ tạo chu trình.
- **`n-1` cạnh một mình không đủ** để chứng minh một đồ thị là cây: phải kiểm tra thêm liên thông hoặc không chu trình.
- **Depth** đo từ gốc xuống nút; **height** đo từ nút xuống lá xa nhất; cả hai phụ thuộc cách chọn gốc, trong khi tập cạnh vô hướng không đổi.
- **Mảng cha, danh sách con và danh sách kề** là ba cách biểu diễn khác nhau; chọn theo thao tác cần làm. BFS/DFS từ gốc tính quan hệ cha–con trong **`O(n)`** với một cây.
- **Rừng** là tập các cây rời nhau; **DAG** có thể có nhiều cha; **BST, heap, cây nhị phân** bổ sung những bất biến riêng chứ không đồng nghĩa với mọi cây.
- Khi **thêm, xóa hoặc chuyển cây con**, cần bảo toàn đường tới gốc, cha duy nhất và không chu trình; nếu nhiều cấu trúc chỉ mục cùng mô tả cây, chúng phải được cập nhật nhất quán.

Điểm mấu chốt là hai góc nhìn bổ sung lẫn nhau: **“phân cấp”** giải thích ý nghĩa của gốc, cha, con và cây con; **“đồ thị liên thông không chu trình”** giải thích vì sao đường đi là duy nhất, vì sao có đúng `n-1` cạnh và điều gì xảy ra khi thêm hoặc cắt cạnh. Khi nắm vững cả hai, bạn có thể lựa chọn và cài đặt cây một cách chính xác, thay vì chỉ nhận ra chúng qua hình vẽ giống sơ đồ tổ chức.
