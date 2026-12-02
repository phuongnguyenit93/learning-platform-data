# Gốc, nút cha, nút con, anh em, lá và nút trong

## 1. Vì sao cần hiểu chính xác quan hệ giữa các nút cây?

Một hệ thống quản lý thư mục hiển thị thư mục gốc, các thư mục con và những tệp nằm trong từng thư mục. Một ứng dụng quản trị doanh nghiệp biểu diễn phòng ban, nhóm và nhân viên theo cấp. Trong trình phân tích cú pháp, một biểu thức lớn có thể chứa nhiều biểu thức con. Các cấu trúc này có chung một ý tưởng: **một đối tượng ở cấp trên liên kết tới các đối tượng ở cấp dưới**, và ta thường muốn xử lý toàn bộ nhánh bắt đầu từ một đối tượng.

**Cây (tree)** là cấu trúc dữ liệu phù hợp để mô hình hóa quan hệ phân cấp ấy. Tuy nhiên, muốn viết thuật toán đúng, trước hết phải phân biệt các vai trò **gốc (root)**, **cha (parent)**, **con (child)**, **anh em (siblings)**, **lá (leaf)** và **nút trong (internal node)**.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, đồng thời học bất biến, thao tác và độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với bài toán. Bài thuộc chương **Cây cơ bản** này là nền móng để tiếp tục hiểu cây nhị phân, cây tìm kiếm, heap, cây cú pháp và các thuật toán duyệt cây.

Sau bài này, bạn có thể:

1. Chỉ ra đúng **root, parent, child, sibling, leaf và internal node** trên một sơ đồ cây.
2. Nêu các **bất biến** của một cây có gốc: gốc không có cha, nút khác gốc có đúng một cha, không có chu trình.
3. Phân biệt **anh em** với **tổ tiên/hậu duệ**, **lá** với **nút trong**, **cây** với **đồ thị có chu trình**.
4. Giải thích **bậc nút, độ sâu, chiều cao, mức**, các quy ước đếm cạnh/đếm nút.
5. Xây dựng cây đơn giản bằng Python, tìm quan hệ và duyệt DFS/BFS.
6. Phân tích thời gian và bộ nhớ cho thao tác dựa trên **n**, **h** và **w**.
7. Lựa chọn cách biểu diễn cây phù hợp với yêu cầu tra cứu cha, liệt kê con hoặc duyệt toàn cây.

## 2. Một sơ đồ cây dùng xuyên suốt bài

Xét cây có tám nút, được đặt tên từ A đến H:

~~~text
                       A
                    /  |  \
                   B   C   D
                  / \      |
                 E   F     G
                     |
                     H
~~~

Ở sơ đồ này, các đường nối biểu diễn **cạnh (edge)** giữa một nút và nút con của nó. Ta chọn A làm gốc và hiểu hướng phân cấp **từ trên xuống dưới**.

| Nút | Cha trực tiếp | Các con trực tiếp | Vai trò |
| --- | --- | --- | --- |
| A | Không có | B, C, D | Gốc, nút trong |
| B | A | E, F | Nút trong |
| C | A | Không có | Lá |
| D | A | G | Nút trong |
| E | B | Không có | Lá |
| F | B | H | Nút trong |
| G | D | Không có | Lá |
| H | F | Không có | Lá |

Những phát biểu đúng:

- A là **gốc**.
- A là **cha** của B, C, D; B, C, D là **các con** của A.
- B, C, D là **anh em** với nhau vì cùng cha A.
- E và F là **anh em** vì cùng cha B.
- C, E, G, H là **lá** vì không có con.
- A, B, D, F là **nút trong** vì có ít nhất một con.
- F là cha của H; B là **ông/bà theo nghĩa cấp bậc** của H, không phải cha trực tiếp.
- G chỉ có cha D và không có anh em khác; **không có anh em** không đồng nghĩa với là lá, dù trong ví dụ này G cũng là lá.

**Quy ước:** Các thuật ngữ parent/child trong bài chỉ **quan hệ trực tiếp qua một cạnh**. Khi nói đến quan hệ qua nhiều cạnh, ta dùng **tổ tiên (ancestor)** và **hậu duệ (descendant)**.

## 3. Cây có gốc: định nghĩa và các bất biến

Về mặt lý thuyết đồ thị, một **cây không hướng** là một đồ thị **liên thông, không có chu trình**. Nếu chọn một nút bất kỳ làm gốc, ta định hướng quan hệ cha–con theo **đường đi từ gốc**. Trong cấu trúc dữ liệu cây có gốc (*rooted tree*), chính định hướng này cho phép ta nói nút nào là cha, nút nào là con.

Với cây có n nút và n lớn hơn 0:

1. Có **đúng một gốc**.
2. Gốc **không có cha**.
3. Mỗi nút **khác gốc có đúng một cha**.
4. Không có chu trình khi đi theo các liên kết cha–con hợp lệ.
5. Mọi nút đều có thể tới được từ gốc bằng cách đi qua các con.
6. Mỗi nút có đúng **một đường đi đơn** từ gốc tới nó.
7. Cây có đúng **n − 1 cạnh**.

Một cây có thể cho phép **không có nút nào**, gọi là *cây rỗng*, tùy định nghĩa và API. Trong quy ước này, cây rỗng không có gốc, lá hay nút trong. Không nên phát biểu “mọi cây đều có đúng một gốc” mà bỏ qua trường hợp cây rỗng nếu API chấp nhận nó.

### 3.1. Tại sao nút khác gốc chỉ có một cha?

Nếu một nút X có hai cha khác nhau P và Q trong cùng một cây có gốc, thông thường tồn tại hai đường từ gốc tới X: một đường đi qua P, một đường qua Q. Điều đó phá tính **đường đi duy nhất** của cây.

~~~text
Không phải cây có gốc hợp lệ:

        A
       / \
      B   C
       \ /
        X

X có hai cha B và C.
~~~

Hình này có thể là một **đồ thị có hướng không chu trình (DAG)** nếu các cạnh được hướng xuống. DAG rất hữu ích cho quan hệ phụ thuộc, nhưng **không phải cây có gốc** theo bất biến mỗi nút khác gốc có đúng một cha.

### 3.2. Tại sao không được có chu trình?

~~~text
Không hợp lệ:
A -> B -> C
     ^    |
     |____|

B -> C -> B tạo chu trình.
~~~

Nếu duyệt đệ quy mà liên tục đi theo con, thuật toán có thể chạy lặp lại B, C rồi B mãi. Trong một cây hợp lệ, **đi xuống theo các con luôn tiến về một nhánh hữu hạn** và kết thúc ở nút lá. Nếu dữ liệu có thể chứa liên kết tùy ý hoặc được nhận từ nguồn chưa tin cậy, cần xác thực cấu trúc và có thể dùng tập visited để phát hiện việc gặp lại nút.

### 3.3. Cạnh, nút và tổng số con

Với n nút trong một cây không rỗng, có đúng n − 1 nút khác gốc. Mỗi nút khác gốc có **đúng một cạnh nối từ cha**, nên:

\[
|E|=n-1.
\]

Mặt khác, mỗi cạnh được đếm **một lần** trong danh sách con của đúng một cha:

\[
\sum_{v\in V} \operatorname{childCount}(v)=n-1.
\]

Với cây A–H, số con của từng nút lần lượt là:

~~~text
A:3, B:2, C:0, D:1, E:0, F:1, G:0, H:0
Tổng = 3+2+0+1+0+1+0+0 = 7 = 8-1.
~~~

Đây là **phép kiểm tra bất biến hữu ích** khi dữ liệu đã được xây dựng. Tuy nhiên chỉ đếm đúng n − 1 cạnh **chưa đủ** để khẳng định cấu trúc là cây: vẫn cần kiểm tra liên thông và không có chu trình.

## 4. Gốc (root): điểm bắt đầu duy nhất

**Gốc** là nút được chọn làm điểm xuất phát của hệ phân cấp. Nó có:

- **Không có cha**.
- Có thể có **0, 1 hoặc nhiều con** tùy loại cây và số nút.
- Có **độ sâu bằng 0** theo quy ước phổ biến.
- Có thể là **lá** nếu cây có đúng một nút.

Trong sơ đồ A–H, **A là gốc**. Nếu thay cách chọn gốc trên cùng đồ thị cây không hướng, các quan hệ cha/con có thể đổi, mặc dù tập nút và tập cạnh không đổi.

### 4.1. Cây một nút

~~~text
    R
~~~

Nút R đồng thời là **gốc** và **lá**:

- R không có cha.
- R không có con.
- R có bậc theo số con bằng 0.
- R có độ sâu 0, chiều cao 0 nếu đếm theo cạnh.

R **không phải nút trong** theo định nghĩa nút trong là nút có ít nhất một con.

### 4.2. Cây rỗng

~~~text
(không có nút nào)
root = None
~~~

Với cây rỗng, thao tác xem gốc hoặc lấy nút đầu phải trả trạng thái rỗng, giá trị sentinel hoặc báo lỗi theo API. Đừng nhầm cây rỗng với cây chỉ có một nút chứa giá trị None: **giá trị nút** và **sự tồn tại của nút** là hai khái niệm khác nhau.

## 5. Nút cha (parent) và nút con (child)

Nếu cạnh phân cấp nối P với X và P nằm một cấp gần gốc hơn X, **P là cha trực tiếp của X**, còn **X là con trực tiếp của P**.

Với cây mẫu:

~~~text
parent(B) = A
parent(C) = A
parent(D) = A
parent(E) = B
parent(F) = B
parent(G) = D
parent(H) = F
parent(A) = None
~~~

Các trường hợp dễ nhầm:

- B là cha của E và F, **không phải cha trực tiếp của H**.
- A là tổ tiên của H, nhưng **không phải cha trực tiếp của H**.
- C không có con, nhưng **vẫn có cha** là A.
- D có đúng một con là G: D vẫn là **nút trong**, dù số con chỉ bằng 1.

### 5.1. Một nút có thể vừa là con vừa là cha

B là **con của A** và đồng thời là **cha của E, F**. Hai vai trò không mâu thuẫn: parent/child mô tả mối quan hệ **tương đối với nút khác**, không phải nhãn cố định chỉ có một loại.

### 5.2. Số con và bậc của nút

Trong một cây có gốc, **bậc nút** (*degree of a node*) thường được dùng để chỉ **số con trực tiếp**. Theo quy ước này:

\[
\operatorname{degree}(v)=|\operatorname{children}(v)|.
\]

Ở cây mẫu:

- degree(A) = 3.
- degree(B) = 2.
- degree(D) = degree(F) = 1.
- degree(C) = degree(E) = degree(G) = degree(H) = 0.

**Lưu ý về thuật ngữ:** Trong đồ thị **không hướng**, bậc của đỉnh là số cạnh kề, bao gồm cả cạnh tới cha. Vì vậy một nút B của cây có gốc có thể có **2 con**, nhưng **bậc đồ thị không hướng bằng 3** (cạnh tới A, E và F). Khi đọc đề bài, phải xác định đang dùng **số con** hay **số cạnh kề**.

## 6. Anh em (siblings): những nút có cùng cha

Hai nút phân biệt X và Y là **anh em** nếu:

\[
X\ne Y,\qquad parent(X)=parent(Y)\ne None.
\]

Trong cây mẫu:

~~~text
Anh em của B: {C, D}
Anh em của C: {B, D}
Anh em của D: {B, C}
Anh em của E: {F}
Anh em của F: {E}
Anh em của G: {}
Anh em của H: {}
Anh em của A: {}
~~~

Điều kiện **X khác Y** là cần thiết: không gọi một nút là **anh em của chính nó** chỉ vì nó có cùng cha với chính nó.

### 6.1. Có cùng ông/bà không đủ để là anh em

E là con của B; C là con của A. E và C không có cùng cha nên **không phải anh em**. E và G cũng không phải anh em, dù B và D là anh em và cả hai nhánh thuộc cùng gốc A.

### 6.2. Gốc có anh em không?

Trong một cây có gốc đúng nghĩa, chỉ có **một gốc**. Gốc không có cha, nên không có anh em theo định nghĩa **cùng một cha trong cây ấy**. Nếu một sơ đồ có nhiều gốc ở mức cao nhất, ta đang xem một **rừng cây (forest)** hoặc một cấu trúc giả định có gốc ảo, chứ chưa phải một cây có một gốc duy nhất.

### 6.3. Số anh em của một nút

Với nút v không phải gốc:

\[
\operatorname{siblingCount}(v)
=\operatorname{childCount}(parent(v))-1.
\]

Nếu cha có 4 con thì mỗi người con có **3 anh em khác**. Nếu cha chỉ có một con, nút đó có **0 anh em**. Lá có thể có nhiều anh em hoặc không có ai; hai khái niệm này độc lập nhau.

## 7. Lá (leaf) và nút trong (internal node)

Theo định nghĩa thông dụng cho cây có gốc:

- **Lá (leaf, terminal node):** nút **không có con**.
- **Nút trong (internal/non-leaf node):** nút **có ít nhất một con**.

Trong cây A–H:

~~~text
Lá:       C, E, G, H
Nút trong: A, B, D, F
~~~

Hai nhóm này **không giao nhau** và hợp lại thành toàn bộ tập nút:

\[
V=L\cup I,\quad L\cap I=\varnothing,
\quad |L|+|I|=n.
\]

Trong cây mẫu, có 4 lá và 4 nút trong, tổng 8 nút.

### 7.1. Những ngộ nhận thường gặp

**Ngộ nhận 1 — Chỉ các nút ở hàng cuối cùng mới là lá.** Sai: C nằm ở độ sâu 1 nhưng là lá, trong khi H nằm ở độ sâu 3. Lá được xác định bằng **không có con**, không phải phải nằm ở độ sâu lớn nhất của toàn cây.

**Ngộ nhận 2 — Gốc không bao giờ là lá.** Sai: cây một nút có gốc đồng thời là lá.

**Ngộ nhận 3 — Nút có một con là lá vì chỉ có một nhánh.** Sai: D và F đều là nút trong dù mỗi nút chỉ có một con.

**Ngộ nhận 4 — Nút không có anh em thì là lá.** Sai: một nút có thể là con duy nhất của cha nhưng vẫn có rất nhiều con của chính nó.

### 7.2. Quan hệ giữa số lá và số nút trong

Với một cây bất kỳ, không có công thức **số lá = số nút trong**. Ví dụ cây một chuỗi A→B→C→D có **1 lá** và **3 nút trong**. Cây hình sao với gốc A và 10 con đều là lá có **10 lá** và **1 nút trong**.

Tuy nhiên, công thức tổng quát về số cạnh vẫn đúng:

\[
\sum_{v\in I}\operatorname{childCount}(v)=n-1,
\]

vì các lá đóng góp số con bằng 0.

## 8. Tổ tiên, hậu duệ và cây con

Các quan hệ cha/con là **quan hệ trực tiếp**. Khi đi qua nhiều cạnh, ta có:

- **Tổ tiên (ancestor)** của nút X: các nút trên đường từ gốc tới **trước X**.
- **Hậu duệ (descendant)** của nút X: các nút ở dưới X, có đường đi xuống từ X.
- **Cây con gốc X (subtree rooted at X):** toàn bộ X **và tất cả hậu duệ** của X.

~~~text
                       A
                    /  |  \
                   B   C   D
                  / \      |
                 E   F     G
                     |
                     H

Cây con gốc B:
                   B
                  / \
                 E   F
                     |
                     H
~~~

Đối với H:

- **Cha trực tiếp:** F.
- **Tổ tiên theo thứ tự từ gần đến xa:** F, B, A.
- **Anh em:** không có, vì F chỉ có một con H.
- **Hậu duệ:** không có, nên H là lá.

Đối với B:

- **Cha:** A.
- **Hậu duệ:** E, F, H.
- **Cây con gốc B:** B, E, F, H.

### 8.1. Tổ tiên nghiêm ngặt và tổ tiên bao gồm chính nó

Một số tài liệu định nghĩa “ancestor” **không gồm chính nút đó**, trong khi một số văn cảnh dùng “ancestor-or-self” để gồm cả nút. Bài này quy ước **tổ tiên/hậu duệ nghiêm ngặt không gồm chính nó**; nếu muốn gồm chính nút, ta nói **tổ tiên hoặc chính nó**, **hậu duệ hoặc chính nó**.

Quy tắc ấy giúp phát biểu:

\[
\operatorname{subtree}(X)=\{X\}\cup\operatorname{descendants}(X).
\]

### 8.2. Một nút là gốc của cây con riêng

B không phải gốc của **toàn cây A–H**, nhưng là **gốc của cây con B**. Vai trò “gốc” vì thế luôn phải gắn với **cây đang xét**.

Khi tách một cây con để xử lý độc lập, liên kết parent của nút gốc cây con có thể vẫn trỏ tới cây gốc ban đầu hoặc được xóa tùy API. Nếu còn giữ liên kết lên trên, phải phân biệt **ranh giới cây con đang duyệt** để không vô tình đi ra ngoài.

## 9. Độ sâu, mức và chiều cao: đừng nhầm định nghĩa

Ba thuật ngữ này mô tả vị trí hoặc hình dạng cây nhưng **không đồng nghĩa**.

### 9.1. Độ sâu (depth)

**Độ sâu của một nút X** là số **cạnh** từ gốc toàn cây tới X:

\[
\operatorname{depth}(root)=0,
\]

\[
\operatorname{depth}(child)
=\operatorname{depth}(parent)+1.
\]

Với cây mẫu:

| Độ sâu | Những nút ở độ sâu đó |
| ---: | --- |
| 0 | A |
| 1 | B, C, D |
| 2 | E, F, G |
| 3 | H |

Đường từ A tới H là A–B–F–H, có **3 cạnh**, nên depth(H) = 3.

### 9.2. Mức (level)

Có **hai quy ước thường gặp**:

1. Đánh số mức từ 0: level(X) = depth(X).
2. Đánh số mức từ 1: level(X) = depth(X) + 1.

Khi đọc đề hoặc giao diện, cần xác định quy ước. Một bài toán gọi gốc ở **mức 1** sẽ đặt H ở mức 4, nhưng nếu gọi gốc ở **mức 0**, H ở mức 3. **Số cạnh thật không thay đổi**.

### 9.3. Chiều cao (height)

Theo quy ước **đếm cạnh** trong bài:

- Lá có **chiều cao 0**.
- Chiều cao của nút X là số cạnh trên **đường dài nhất đi xuống từ X tới một lá**.
- Chiều cao toàn cây là chiều cao của gốc.

Viết truy hồi:

\[
height(X)=
\begin{cases}
0 & \text{nếu X là lá},\\
1+\max_{Y\in children(X)}height(Y)&\text{nếu X có con}.
\end{cases}
\]

Ở cây mẫu:

| Nút | Chiều cao tính theo cạnh |
| --- | ---: |
| C, E, G, H | 0 |
| D, F | 1 |
| B | 2 |
| A | 3 |

Như vậy **depth(H) = 3 nhưng height(H) = 0**. Độ sâu hỏi “từ gốc xuống nút này bao xa?”, còn chiều cao hỏi “từ nút này xuống lá sâu nhất bao xa?”.

### 9.4. Chiều cao tính theo số nút

Một quy ước khác đếm **số nút trên đường dài nhất**: lá có chiều cao 1, cây A–H cao 4. Nếu bài toán đếm cạnh mà lập trình lại tính theo số nút, kết quả thường lệch **1**.

Với **cây rỗng**, chiều cao có thể được quy ước là −1 nếu đếm cạnh, hoặc 0 nếu đếm số nút. Bài này sẽ dùng **−1 cho cây rỗng** trong hàm thực hành để công thức nhất quán với lá cao 0. Đây là một **quy ước cài đặt**, không phải định nghĩa duy nhất trên mọi sách.

### 9.5. Độ sâu, chiều cao và chi phí thuật toán

Ký hiệu **h** là chiều cao toàn cây theo cạnh. Một lời gọi DFS đệ quy từ gốc tới lá đi qua tối đa **h+1 nút hiện hữu**. Vì thế với mỗi frame có O(1) trạng thái phụ, bộ nhớ call stack là **O(h+1)**, thường viết O(h) cho cây không quá nhỏ.

Một cây **lệch thành chuỗi** có h = n−1; một cây cân bằng với số con mỗi nút được giới hạn bởi một hằng số có thể có chiều cao cỡ log n, nếu cấu trúc đủ cân bằng. Nhưng **cây bất kỳ không tự động cân bằng**; chỉ vì có nhiều nút không được suy ra h = O(log n).

## 10. Cây tổng quát, cây nhị phân, cây có thứ tự

### 10.1. Cây tổng quát (general rooted tree)

Trong **cây tổng quát**, mỗi nút có thể có **0, 1, 2 hoặc nhiều con**. Cây mẫu A–H là cây tổng quát vì A có **3 con**.

### 10.2. Cây nhị phân (binary tree)

Trong **cây nhị phân**, một nút có tối đa **hai vị trí con có nhãn phân biệt**: **left** và **right**. Không chỉ là “tối đa 2 con”, hai vị trí đó có ý nghĩa riêng.

~~~text
           R
          / \
         L   T
              \
               Z
~~~

Với R, L là **con trái**, T là **con phải**; với T, **con trái rỗng** và Z là **con phải**. Hai cây đổi trái/phải thường được xem là **hai cây nhị phân khác nhau** trong định nghĩa có thứ tự.

Một cây nhị phân cũng có gốc, cha, con, anh em, lá và nút trong như cây tổng quát. Nhưng bậc theo số con của mỗi nút không vượt quá 2.

### 10.3. Cây có thứ tự và không có thứ tự

Trong **cây có thứ tự (ordered tree)**, thứ tự các con của cùng cha là dữ liệu có ý nghĩa. Ví dụ A có các con theo thứ tự **B, C, D**. Hoán đổi C và D làm thay đổi biểu diễn có thứ tự.

Trong **cây không có thứ tự**, tập con **{B, C, D}** được xét không có trật tự nội tại. Duyệt bằng một cách cài đặt cụ thể có thể vẫn hiện ra một thứ tự do lưu trữ, nhưng thứ tự đó **không phải bất biến ngữ nghĩa** nếu đặc tả nói cây không có thứ tự.

Ví dụ:

- Cây cú pháp thường cần phân biệt **toán hạng trái/phải**.
- Danh mục thư mục có thể không áp đặt thứ tự con, hoặc sắp theo tên ở tầng hiển thị.
- Cấu trúc menu có thể quan tâm chính xác thứ tự mục con.

### 10.4. Một số tính chất riêng của cây nhị phân đầy đủ

Nếu một cây nhị phân **không rỗng** có tính chất **mọi nút trong đều có đúng hai con** (*full/proper binary tree*), gọi I là số nút trong và L là số lá. Đếm cạnh theo hai cách:

\[
|E|=2I
\]

vì mỗi nút trong có đúng 2 cạnh tới con; mặt khác:

\[
|E|=I+L-1.
\]

Do đó:

\[
\boxed{L=I+1.}
\]

**Không áp dụng** công thức trên cho một cây nhị phân bất kỳ có thể chứa nút trong chỉ có một con. Cũng đừng nhầm *full* (mọi nút trong có 2 con) với *complete* (lấp theo mức từ trái sang phải) hoặc *perfect* (mọi lá cùng độ sâu và mọi nút trong có 2 con).

## 11. Ba cách biểu diễn quan hệ cha–con

Để một chương trình thao tác với cây, cần chọn cách lưu liên kết. Lựa chọn ảnh hưởng rõ tới chi phí tìm cha, liệt kê con và thêm/xóa cây con.

### 11.1. Mỗi nút lưu danh sách các con

~~~text
Node:
    value
    children = [con1, con2, ...]
~~~

Ưu điểm:

- Duyệt xuống qua các con tự nhiên.
- Dễ cài DFS đệ quy.
- Mỗi cạnh cha→con được lưu trong danh sách của đúng một nút cha.

Nhược điểm: nếu không lưu **parent**, tìm cha của một nút từ gốc có thể cần **duyệt toàn cây O(n)**. Nếu cần thao tác “đi lên” thường xuyên, nên lưu thêm liên kết cha.

### 11.2. Mỗi nút lưu cả parent và children

~~~text
Node:
    value
    parent
    children = [con1, con2, ...]
~~~

Ưu điểm:

- Đi từ nút lên cha trong O(1) khi đã có nút.
- Tìm anh em bằng cách xem danh sách con của cha.
- Dễ lấy đường từ một nút về gốc.

Nhược điểm: phải giữ **hai chiều liên kết đồng bộ**. Nếu thêm con vào danh sách nhưng quên gán parent, hoặc gán parent mới mà không bỏ con khỏi cha cũ, cây sẽ bị sai bất biến.

### 11.3. Mảng cha (parent array)

Khi mỗi nút có ID nguyên liên tiếp từ 0 đến n−1, có thể lưu mảng:

\[
parent[i]=\text{chỉ số cha của nút }i
\]

và dùng **−1** cho gốc theo quy ước minh họa.

Với cây A–H ánh xạ A=0, B=1, ..., H=7:

~~~text
ID:       0  1  2  3  4  5  6  7
Tên:      A  B  C  D  E  F  G  H
parent:  -1  0  0  0  1  1  3  5
~~~

Mảng cha có các đặc điểm:

- Tra cứu cha của ID i trong **O(1)**.
- Đi từ nút lên gốc mất O(depth(i)).
- Muốn tìm **tất cả con của i** bằng cách quét mảng cha đơn thuần mất O(n).
- Có thể xây thêm danh sách con cho từng nút trong O(n), dùng O(n) bộ nhớ phụ.
- Cần xác thực đúng một gốc, ID cha hợp lệ, không có chu trình và mọi nút kết nối tới gốc.

Mảng cha rất hữu ích khi cấu trúc chủ yếu cần truy vấn **đường tổ tiên**, và tên/ID nút đã được quy chuẩn.

### 11.4. Biểu diễn con đầu – anh em kế tiếp

Một biểu diễn khác của cây tổng quát lưu **first_child** và **next_sibling** ở mỗi nút. Ví dụ, với A có ba con B, C, D:

~~~text
A.first_child -> B
B.next_sibling -> C
C.next_sibling -> D
D.next_sibling -> None
~~~

Đây là kỹ thuật **first-child/next-sibling**, giúp lưu số lượng trường liên kết cố định ở mỗi nút mà vẫn biểu diễn được số con tùy ý. Tuy nhiên, muốn truy cập con thứ k có thể phải lần theo k liên kết anh em. Nó thường xuất hiện khi mô phỏng cây tổng quát bằng liên kết giống cây nhị phân.

**Quan trọng:** next_sibling mô tả hai nút có **cùng cha** trong cây tổng quát; không được tự hiểu nó là quan hệ con phải của một cây nhị phân với cùng ngữ nghĩa nếu không quy định phép biến đổi.

## 12. Python: biểu diễn nút có cha và danh sách con

Để hiện thực cây mẫu, dùng một đối tượng Node chứa **label**, **parent** và danh sách **children**. Khi nối con, ta sẽ kiểm tra nút con chưa thuộc một cha khác và không tạo chu trình.

~~~python
from dataclasses import dataclass, field


@dataclass(eq=False)
class TreeNode:
    label: str
    children: list["TreeNode"] = field(default_factory=list)
    parent: "TreeNode | None" = field(default=None, repr=False)

    def add_child(self, child: "TreeNode") -> None:
        if not isinstance(child, TreeNode):
            raise TypeError("con phải là TreeNode")
        if child.parent is not None:
            raise ValueError("nút đã có cha")

        # Không được nối một tổ tiên thành con của chính hậu duệ.
        cursor = self
        while cursor is not None:
            if cursor is child:
                raise ValueError("thao tác sẽ tạo chu trình")
            cursor = cursor.parent

        self.children.append(child)
        child.parent = self


# Xây cây A-H như sơ đồ ở mục 2.
nodes = {label: TreeNode(label) for label in "ABCDEFGH"}
A, B, C, D, E, F, G, H = (
    nodes[label] for label in "ABCDEFGH"
)

A.add_child(B)
A.add_child(C)
A.add_child(D)
B.add_child(E)
B.add_child(F)
D.add_child(G)
F.add_child(H)

root = A
assert root.parent is None
assert [child.label for child in A.children] == ["B", "C", "D"]
assert E.parent is B
assert H.parent is F
assert C.children == []
~~~

### 12.1. Vì sao sử dụng eq=False?

Trong ví dụ, hai đối tượng TreeNode có cùng **label** vẫn có thể là **hai nút khác nhau**. Ta muốn tính **đồng nhất đối tượng** khi kiểm tra một nút có thuộc đường tổ tiên hay khi ghi nhận nút đã thăm. Tùy chọn **eq=False** của dataclass để lại equality theo identity thay vì sinh so sánh đệ quy các trường.

Điều này có lợi:

- Hai nút cùng nhãn không mặc nhiên là một nút.
- Không cần duyệt sâu các danh sách children để so sánh hai đối tượng.
- Có thể dùng nút làm phần tử set theo identity trong ví dụ kiểm tra bất biến.

**Nhãn là dữ liệu hiển thị**, không nhất thiết là định danh duy nhất. Nếu bài toán muốn tìm theo ID, nên có một ID ổn định và bảng ánh xạ ID → nút; khi đó phải đặt rõ quy tắc khóa và tính nhất quán với hash như ở phần bảng băm của module.

### 12.2. Bất biến add_child đang bảo vệ

Trước thao tác, nút con phải **chưa có cha**. Hàm duyệt từ self lên gốc; nếu gặp chính child, nghĩa là child đang là tổ tiên của self hoặc là self. Nối child xuống dưới self khi ấy sẽ tạo **chu trình**.

Ví dụ:

~~~python
try:
    H.add_child(A)      # A là tổ tiên của H.
except ValueError:
    pass
else:
    raise AssertionError("không được tạo chu trình")

try:
    D.add_child(E)      # E đã có cha B.
except ValueError:
    pass
else:
    raise AssertionError("không được gán hai cha")
~~~

Nếu nút child là **gốc của một cây độc lập**, chưa có cha, nó có thể được gắn vào self như **cả một cây con** miễn không tạo chu trình. Trong ứng dụng sản xuất cần xử lý thêm quyền sở hữu, nhiều luồng, ngoại lệ và thao tác chuyển cây con.

### 12.3. Giới hạn của cài đặt minh họa

**children và parent đang là thuộc tính có thể chỉnh sửa từ ngoài**. Lập trình viên vẫn có thể trực tiếp viết **node.children.append(x)** mà quên gán **x.parent**, làm vỡ bất biến. Lớp ở trên phù hợp để **học cơ chế**, chưa phải container được đóng gói an toàn trước mọi cách sửa.

Một thư viện thực tế thường:

1. Che giấu cách sửa trực tiếp các liên kết.
2. Chỉ công bố các API **add, detach, move, remove_subtree** có kiểm tra.
3. Quy định quyền sở hữu và trạng thái nút sau khi tách.
4. Bảo vệ cập nhật nhiều liên kết nếu có đồng thời hoặc lỗi giữa chừng.

## 13. Cài đặt các truy vấn quan hệ gốc, cha, con, anh em, lá

Với nút đã có tham chiếu, có thể định nghĩa các hàm đơn giản:

~~~python
def is_root(node: TreeNode) -> bool:
    return node.parent is None


def is_leaf(node: TreeNode) -> bool:
    return len(node.children) == 0


def is_internal(node: TreeNode) -> bool:
    return len(node.children) > 0


def child_count(node: TreeNode) -> int:
    return len(node.children)


def siblings(node: TreeNode) -> list[TreeNode]:
    if node.parent is None:
        return []
    return [
        candidate for candidate in node.parent.children
        if candidate is not node
    ]


assert is_root(A)
assert not is_root(B)
assert is_leaf(C) and is_leaf(E) and is_leaf(G) and is_leaf(H)
assert is_internal(A) and is_internal(B)
assert is_internal(D) and is_internal(F)
assert child_count(A) == 3
assert [x.label for x in siblings(B)] == ["C", "D"]
assert [x.label for x in siblings(E)] == ["F"]
assert siblings(G) == []
assert siblings(A) == []
~~~

### 13.1. Thời gian các phép hỏi cục bộ

Nếu mỗi nút lưu parent và children dưới dạng một danh sách có phép lấy độ dài O(1):

- **is_root:** O(1), vì chỉ kiểm parent.
- **is_leaf/is_internal:** O(1), nếu số con có sẵn từ danh sách.
- **child_count:** O(1).
- **Lấy parent:** O(1).
- **Lấy toàn bộ children:** cần O(d) để xuất hết d con, dù truy cập tham chiếu tới danh sách có thể O(1).
- **Liệt kê siblings:** O(d) nếu d là số con của cha, vì phải duyệt d mục để loại chính nút đang hỏi.

Không nên nói “tìm tất cả anh em O(1)” chỉ vì có parent. Việc **tìm được danh sách** khác với **xuất toàn bộ phần tử trong danh sách**.

### 13.2. Chi phí nếu chỉ có mảng cha

Với parent[i] và không lưu danh sách con, lấy parent vẫn O(1), nhưng tìm anh em của i có thể phải **quét n phần tử** để chọn các j sao cho parent[j] = parent[i]. Đây là lý do cách biểu diễn ảnh hưởng độ phức tạp truy vấn dù cây toán học vẫn là một.

## 14. Tổ tiên, độ sâu và chiều cao bằng Python

### 14.1. Đi ngược từ nút lên gốc

~~~python
def ancestor_chain(node: TreeNode) -> list[TreeNode]:
    """Tổ tiên từ gần đến xa, không bao gồm node."""
    chain = []
    current = node.parent
    while current is not None:
        chain.append(current)
        current = current.parent
    return chain


def depth(node: TreeNode) -> int:
    return len(ancestor_chain(node))


def is_strict_ancestor(candidate: TreeNode,
                       node: TreeNode) -> bool:
    current = node.parent
    while current is not None:
        if current is candidate:
            return True
        current = current.parent
    return False


assert [x.label for x in ancestor_chain(H)] == ["F", "B", "A"]
assert depth(A) == 0
assert depth(H) == 3
assert is_strict_ancestor(B, H)
assert is_strict_ancestor(A, G)
assert not is_strict_ancestor(H, H)
assert not is_strict_ancestor(C, H)
~~~

Nếu độ sâu của nút là d, đi qua d liên kết parent nên chi phí là **O(d)**. Với cây dạng chuỗi, d có thể tới n−1.

**Chú ý:** Hàm này giả định cấu trúc không có chu trình parent. Nếu dữ liệu bị sửa sai và vòng parent xuất hiện, vòng lặp có thể không kết thúc. Cấu trúc cây phải duy trì bất biến hoặc được xác thực trước khi truy vấn dữ liệu không tin cậy.

### 14.2. Tính chiều cao từ dưới lên

~~~python
def height(node: "TreeNode | None") -> int:
    """Chiều cao theo số cạnh; cây rỗng có chiều cao -1."""
    if node is None:
        return -1
    if not node.children:
        return 0
    return 1 + max(height(child) for child in node.children)


assert height(H) == 0
assert height(F) == 1
assert height(B) == 2
assert height(A) == 3
assert height(None) == -1
~~~

Để tính chiều cao toàn cây **lần đầu**, hàm phải xem mọi nút ở dưới gốc, nên **O(n) thời gian**. Với mỗi frame chỉ dùng O(1) trạng thái ngoài trình duyệt con, call stack sâu theo đường dài nhất, có độ lớn **O(h+1)**.

**Phân biệt:** Nếu đã duy trì trường **cached_height** đúng sau mỗi lần cập nhật, đọc height có thể O(1), nhưng chèn/xóa cây con có thể phải **cập nhật cache trên đường tổ tiên**. Không được cộng lợi ích đọc nhanh mà bỏ chi phí bảo trì bất biến.

### 14.3. Số nút trong một cây con

~~~python
def subtree_size(node: "TreeNode | None") -> int:
    if node is None:
        return 0
    return 1 + sum(subtree_size(child) for child in node.children)


assert subtree_size(A) == 8
assert subtree_size(B) == 4   # B, E, F, H.
assert subtree_size(D) == 2   # D, G.
assert subtree_size(H) == 1
~~~

Số nút trong cây con B là 4, vì cây con **bao gồm chính B**. Phép tính duyệt mọi nút của cây con, nên mất **O(k)** thời gian nếu cây con có k nút; tính cho toàn cây là O(n).

## 15. Kiểm tra các bất biến khi đã xây cây

Một hàm kiểm tra có thể duyệt từ root, bảo đảm:

1. Root không có cha.
2. Mỗi cạnh cha→con có liên kết child.parent trỏ ngược lại đúng cha.
3. Không nút nào bị thăm hai lần theo các đường children.
4. Tổng số cạnh tới con bằng số nút đã đến được trừ 1.

~~~python
def validate_rooted_tree(root: "TreeNode | None") -> int:
    """Trả số nút đến được; báo lỗi nếu liên kết nội bộ sai."""
    if root is None:
        return 0
    if root.parent is not None:
        raise ValueError("root có parent")

    seen = set()             # Nút có equality/hash theo identity.
    pending = [root]
    edge_count = 0

    while pending:
        node = pending.pop()
        if node in seen:
            raise ValueError("chu trình hoặc nút được dùng nhiều lần")
        seen.add(node)

        for child in node.children:
            if not isinstance(child, TreeNode):
                raise ValueError("con không phải TreeNode")
            if child.parent is not node:
                raise ValueError("liên kết parent/children lệch")
            edge_count += 1
            pending.append(child)

    if edge_count != len(seen) - 1:
        raise ValueError("số cạnh không phù hợp")
    return len(seen)


assert validate_rooted_tree(root) == 8
assert validate_rooted_tree(None) == 0
~~~

**Giới hạn kiểm tra:** Hàm chỉ thấy các nút **đến được từ root**. Nếu một chương trình lưu một danh mục 10 nút nhưng có 2 nút **rời rạc không nối vào root**, hàm trả 8 chứ không thể tự biết còn 2 nút ngoài phạm vi. Muốn bảo đảm một tập ID đầu vào có đúng một cây, phải so số nút đến được với **tập nút dự kiến** và xác thực cả danh sách đầu vào.

Với n nút hợp lệ, kiểm tra duyệt mỗi nút/cạnh một số lần cố định, có **O(n) thời gian** và **O(n) bộ nhớ phụ** cho seen và stack trong trường hợp xấu nhất. Một số ứng dụng có thể tận dụng bất biến thiết kế để bỏ việc xác thực toàn bộ mỗi lần, chỉ chạy kiểm tra này trong test hoặc khi nạp dữ liệu.

## 16. Duyệt cây: thứ tự khác nhau, quan hệ không đổi

Sau khi hiểu root/parent/children, ta có thể liệt kê các nút của cây theo nhiều thứ tự.

- **DFS (Depth-First Search):** đi sâu vào một nhánh trước khi quay lại nhánh khác.
- **BFS (Breadth-First Search):** đi theo từng mức, từ gần gốc tới xa gốc.
- **Preorder:** xử lý nút hiện tại **trước** các cây con.
- **Postorder:** xử lý nút hiện tại **sau** các cây con.

Các cách này không làm thay đổi gốc, cha, con, anh em hay lá; chúng chỉ quyết định **thứ tự thăm**. Với cây **có thứ tự**, thứ tự con trong danh sách ảnh hưởng kết quả duyệt.

### 16.1. DFS preorder bằng đệ quy

~~~python
def preorder(node: "TreeNode | None") -> list[str]:
    if node is None:
        return []

    result = [node.label]
    for child in node.children:
        result.extend(preorder(child))
    return result


assert preorder(A) == ["A", "B", "E", "F", "H", "C", "D", "G"]
~~~

**Giải thích:** Bắt đầu tại A, đi vào cây con B, thăm E, F và H rồi mới quay về xử lý C, cuối cùng là D và G. Với cây có thứ tự, duyệt các con theo đúng thứ tự **B, C, D** và **E, F**.

**Lưu ý về độ phức tạp của phiên bản trả list:** Nó dùng **result.extend** nhiều lần; việc ghép danh sách có thể sao chép nhãn đã tạo và chi phí thực tế có thể cao hơn O(n) nếu các danh sách trung gian liên tục được tạo. Để có phân tích O(n) rõ ràng, nên xử lý trực tiếp từng nút hoặc viết vào **một danh sách kết quả dùng chung**.

### 16.2. DFS preorder với một danh sách kết quả

~~~python
def preorder_linear(root: "TreeNode | None") -> list[str]:
    order = []

    def visit(node):
        if node is None:
            return
        order.append(node.label)
        for child in node.children:
            visit(child)

    visit(root)
    return order


assert preorder_linear(A) == ["A", "B", "E", "F", "H", "C", "D", "G"]
~~~

Với giả định xử lý một nút là O(1), hàm thăm đúng n nút và n−1 cạnh nên **O(n) thời gian**. Bộ nhớ phụ cho **call stack O(h+1)**, và danh sách kết quả có n nhãn **O(n)**. Nếu chỉ in hoặc xử lý tại chỗ, không cần giữ toàn bộ kết quả, nhưng in có chi phí I/O riêng.

### 16.3. DFS postorder: con trước, cha sau

~~~python
def postorder_linear(root: "TreeNode | None") -> list[str]:
    order = []

    def visit(node):
        if node is None:
            return
        for child in node.children:
            visit(child)
        order.append(node.label)

    visit(root)
    return order


assert postorder_linear(A) == ["E", "H", "F", "B", "C", "G", "D", "A"]
~~~

**Postorder** đặc biệt hữu ích khi cha cần kết quả đã xử lý của tất cả con, chẳng hạn:

- Tính kích thước/chiều cao cây con.
- Xóa một thư mục sau khi đã xử lý hết tệp và thư mục con.
- Tính giá trị biểu thức từ các toán hạng con.

### 16.4. BFS level-order bằng queue

~~~python
from collections import deque


def level_order(root: "TreeNode | None") -> list[str]:
    if root is None:
        return []

    order = []
    pending = deque([root])

    while pending:
        current = pending.popleft()
        order.append(current.label)
        pending.extend(current.children)

    return order


assert level_order(A) == ["A", "B", "C", "D", "E", "F", "G", "H"]
~~~

BFS dùng **queue FIFO**, trái với DFS đệ quy dùng **call stack** hoặc DFS tường minh dùng **stack LIFO**. Nút H được thăm sau E, F, G vì H nằm ở độ sâu 3, còn ba nút kia ở độ sâu 2.

Nếu w là **số nút lớn nhất tại một mức**, bộ nhớ queue của BFS là O(w) trong mô hình cây hữu hạn: tại một thời điểm queue chủ yếu chứa phần còn lại của mức hiện hành và phần đầu của mức kế tiếp. Danh sách kết quả nếu giữ đủ vẫn cần O(n).

### 16.5. DFS không đệ quy

Nếu cây rất sâu, một phiên bản đệ quy có thể chạm giới hạn call stack. Ta có thể dùng **stack tường minh**:

~~~python
def preorder_iterative(root: "TreeNode | None") -> list[str]:
    if root is None:
        return []

    stack = [root]
    order = []
    while stack:
        node = stack.pop()
        order.append(node.label)
        # Đẩy theo thứ tự ngược để con đầu được pop trước.
        stack.extend(reversed(node.children))
    return order


assert preorder_iterative(A) == preorder_linear(A)
~~~

**Điểm tinh tế:** Phiên bản stack tường minh này có thể lưu **nhiều con chưa xử lý cùng lúc**. Với một cây hình sao có gốc và n−1 con, stack sau khi mở rộng gốc có thể chứa O(n) nút; không thể tự động tuyên bố bộ nhớ của nó luôn O(h). Nếu muốn mô phỏng đúng mỗi frame DFS chỉ lưu nút và **vị trí con tiếp theo**, có thể dùng stack các **(node, iterator)** để có bộ nhớ phụ O(h+1) frame với mỗi iterator có chi phí hằng số.

### 16.6. Độ phức tạp duyệt cây

Với n nút, chiều cao h và độ rộng cực đại w:

| Thuật toán | Thời gian | Bộ nhớ phụ ngoài kết quả | Thứ tự trên cây A–H |
| --- | --- | --- | --- |
| DFS preorder đệ quy, một danh sách kết quả | O(n) | O(h+1) frame | A B E F H C D G |
| DFS postorder đệ quy, một danh sách kết quả | O(n) | O(h+1) frame | E H F B C G D A |
| BFS với deque | O(n) | O(w) queue | A B C D E F G H |
| DFS preorder stack, đẩy tất cả con | O(n) | O(n) xấu nhất | A B E F H C D G |

**Giả định:** Mỗi nút xuất hiện đúng một lần trong cây, mỗi lần duyệt một liên kết con mất O(1). Nếu dữ liệu là **đồ thị có chu trình hoặc chia sẻ nút**, cần một cơ chế visited và không thể dùng nguyên lập luận “mỗi nút có đúng một đường từ gốc”.

## 17. Câu hỏi định lượng về nút và các quan hệ

### 17.1. Đếm lá và nút trong

~~~python
def count_node_roles(root: "TreeNode | None"):
    if root is None:
        return {"nodes": 0, "leaves": 0, "internal": 0}

    total = 0
    leaves = 0
    internal = 0
    pending = [root]

    while pending:
        node = pending.pop()
        total += 1
        if not node.children:
            leaves += 1
        else:
            internal += 1
        pending.extend(node.children)

    return {"nodes": total, "leaves": leaves,
            "internal": internal}


assert count_node_roles(A) == {
    "nodes": 8, "leaves": 4, "internal": 4
}
~~~

Với một cây hợp lệ, **nodes = leaves + internal** theo hai nhóm định nghĩa. Một cây không rỗng có ít nhất **một lá**: chọn một nút sâu nhất; nó không thể có con, nếu không con đó sâu hơn, mâu thuẫn với chọn lựa.

### 17.2. Đếm số cạnh

Với cây không rỗng:

\[
E=n-1.
\]

Ví dụ nếu cây có 101 nút thì phải có 100 cạnh. Nếu dữ liệu đầu vào có 101 nút nhưng chỉ 98 cạnh thì không thể là **một cây liên thông**, dù có thể là **rừng** nhiều cây.

### 17.3. Cây dạng chuỗi và cây hình sao

**Cây dạng chuỗi**

~~~text
R
|
A
|
B
|
C
~~~

Nó có n = 4, h = 3, **1 lá C**, **3 nút trong R, A, B**. Truy vấn đi lên từ C về gốc mất 3 bước.

**Cây hình sao**

~~~text
    R
  / | \
 A  B  C
~~~

Nó có n = 4, h = 1, **3 lá**, **1 nút trong R**. BFS cần có thể giữ 3 con cùng lúc; DFS đệ quy chỉ có tối đa hai frame nút hiện hữu.

Hai cây có **cùng n** nhưng h, số lá, số nút trong và nhu cầu bộ nhớ của thuật toán có thể rất khác nhau.

## 18. Thêm, tách và chuyển cây con

Khi xây một cây phân cấp, ta thường cần **thêm một nhóm vào phòng ban**, **chuyển một thư mục sang nơi khác** hoặc **tách hẳn một nhánh để xử lý riêng**. Những phép này phải duy trì:

1. Mỗi nút khác gốc có đúng một cha.
2. Liên kết parent/children khớp hai chiều.
3. Không tạo chu trình.
4. Không làm một nút xuất hiện hai lần trong cây.
5. Giữ đúng thứ tự con nếu cấu trúc là cây có thứ tự.

### 18.1. Gắn một nút hoặc cây con

Phương thức **add_child** ở mục 12 đã xử lý trường hợp gắn một nút **chưa có cha** dưới một nút hiện hữu. Nếu nút ấy là gốc của một cây con độc lập, toàn bộ hậu duệ của nó cũng đi theo.

~~~python
X = TreeNode("X")
Y = TreeNode("Y")
X.add_child(Y)

# Gắn cả cây X -> Y dưới nút C.
C.add_child(X)
assert X.parent is C
assert Y.parent is X
assert subtree_size(C) == 3
~~~

**Điểm đáng chú ý:** C từng là **lá**, nhưng sau khi gắn X, C trở thành **nút trong**. X từng là gốc của cây độc lập, nhưng sau khi gắn vào C, X là **con của C** trong cây lớn.

### 18.2. Tách một cây con

Với biểu diễn parent và list children, có thể tách nút X khỏi cha cũ. Sau thao tác, X trở thành **gốc của một cây độc lập** (và các con của X vẫn giữ nguyên):

~~~python
def detach_subtree(node: TreeNode) -> TreeNode:
    old_parent = node.parent
    if old_parent is None:
        raise ValueError("nút đã là gốc, không có cha để tách")

    old_parent.children.remove(node)
    node.parent = None
    return node


detached = detach_subtree(X)
assert detached is X
assert X.parent is None
assert Y.parent is X
assert is_leaf(C)
assert subtree_size(A) == 8  # Trở về cây mẫu A-H.
~~~

**Không đồng nghĩa hủy dữ liệu:** Trong Python, tách nút khỏi cây chỉ sửa các liên kết. Nếu biến **X** còn tham chiếu tới cây con, đối tượng X và Y vẫn tồn tại. “Xóa khỏi cây” và “giải phóng mọi đối tượng” không phải một thao tác có cùng ý nghĩa trong mọi ngôn ngữ hoặc môi trường.

### 18.3. Tính chi phí thực tế

Với **children là list Python**, việc gọi **old_parent.children.remove(node)** phải tìm phần tử trong danh sách con, mất O(d) trong trường hợp xấu nhất nếu cha có d con. **add_child** đang kiểm tra chu trình bằng cách đi ngược chuỗi parent, mất O(depth(parent)+1) trước khi append.

Do đó không thể nói “mọi thao tác chuyển cây con trong lớp minh họa luôn O(1)” chỉ vì cuối cùng chỉ đổi vài liên kết. Nếu dùng **danh sách liên kết đôi** cho tập con và đã có đúng nút liên kết, có thể tách/nối cục bộ O(1), nhưng vẫn phải tính chi phí **xác minh không tạo chu trình** hoặc duy trì metadata giúp kiểm tra.

### 18.4. Chuyển một nhánh mà không tạo chu trình

Giả sử muốn chuyển cây con gốc B sang dưới D. Phải kiểm tra D không nằm trong cây con B. Nếu cố chuyển B xuống dưới H (hậu duệ của B), ta sẽ tạo vòng B→F→H→B.

~~~text
Hợp lệ:
A
├─ C
└─ D
   ├─ G
   └─ B
      ├─ E
      └─ F
         └─ H

Không hợp lệ:
Đưa B xuống dưới H khi H vẫn là hậu duệ của B.
~~~

Một quy trình an toàn về mặt ý tưởng:

1. **Kiểm tra trước**: nút mới không phải chính nút cần chuyển và không nằm trong cây con của nó.
2. Kiểm tra quyền sở hữu, hợp đồng phân quyền hoặc điều kiện dữ liệu khác.
3. Tách khỏi cha cũ.
4. Nối vào cha mới, cập nhật parent cùng children.
5. Cập nhật những trường phụ như size, depth, cached_height hoặc đường dẫn nếu ứng dụng đang lưu chúng.

Trong hệ thống thực, bước 3–5 có thể cần một **giao dịch nguyên tử** hoặc cơ chế rollback để tránh để cấu trúc sai khi xảy ra lỗi giữa chừng.

## 19. Chi phí các truy vấn quan hệ: tùy biểu diễn

Ký hiệu:

- n: số nút của cây đang xét.
- h: chiều cao toàn cây theo số cạnh.
- d: số con của một cha cụ thể.
- k: số nút của cây con đang được duyệt.
- w: số nút tối đa ở cùng một mức.

Trong mô hình **Node lưu parent và list children**, các phép đọc tham chiếu, lấy độ dài list và so identity có O(1):

| Thao tác | Thời gian | Ghi chú |
| --- | --- | --- |
| Lấy gốc khi đã lưu root | O(1) | Không phải tìm từ một nút bất kỳ |
| Kiểm tra một nút có cha không | O(1) | Đọc parent |
| Lấy cha của nút đã biết | O(1) | Truy cập trực tiếp |
| Kiểm tra nút có phải lá không | O(1) | Dựa vào len(children) |
| Đếm số con trực tiếp | O(1) | Nếu container lưu chiều dài |
| Liệt kê toàn bộ d con | O(d) để duyệt/xuất | Không thể bỏ qua chi phí đầu ra |
| Liệt kê các anh em | O(d) với d con của cha | Lọc chính nút đang hỏi |
| Tìm mọi tổ tiên | O(depth(v)) | Đi theo parent |
| Kiểm tra u là tổ tiên v? | O(depth(v)) | Không có chỉ mục phụ |
| Tính chiều cao cây con k nút | O(k) | Phải xem các nhánh để tìm đường dài nhất |
| Đếm lá hoặc nút trong toàn cây | O(n) | Duyệt từng nút |
| Tìm nút theo nhãn không có chỉ mục | O(n) xấu nhất | Nhãn có thể trùng |
| Duyệt DFS/BFS toàn cây | O(n) | Mỗi cạnh được thăm O(1) lần |
| Thêm con với kiểm tra tổ tiên ở ví dụ | O(depth(parent)+1) | Chưa tính chi phí cấp phát đối tượng |
| Tách nút qua list.remove | O(d) | Dùng list để lưu con |

### 19.1. Có sẵn tham chiếu hay phải tìm trước?

Hai yêu cầu sau khác nhau:

1. “Kiểm tra **nút H mà chương trình đang giữ tham chiếu** có phải lá không?” — O(1).
2. “Trong cây n nút, tìm **nút có tên H** rồi kiểm tra nó có phải lá không?” — có thể cần O(n) để tìm, sau đó O(1) để kiểm tra.

Giống với danh sách liên kết, việc **đã có tham chiếu đúng vị trí** thường quyết định chi phí của một thao tác. Nếu truy vấn ID xảy ra thường xuyên, có thể phối hợp **hash map ID → Node**, đổi lại phải cập nhật chỉ mục khi chèn/xóa hoặc đổi ID.

### 19.2. Các cấu trúc bổ trợ có thể thay đổi chi phí

Một số hệ thống duy trì:

- **subtree_size** để lấy số nút cây con trong O(1) sau khi được cập nhật đúng.
- **cached_height** để đọc chiều cao nhanh, nhưng việc cập nhật có thể lan ngược lên các tổ tiên.
- **Euler tour + khoảng thời gian vào/ra** để kiểm tra tổ tiên hiệu quả trên cây tĩnh đã tiền xử lý.
- **Binary lifting** để tìm tổ tiên thứ k và tổ tiên chung gần nhất ở mức chi phí đặc thù sau tiền xử lý.
- **Hash map** để tìm nút nhanh theo ID.

Những kỹ thuật này đòi thêm bộ nhớ, thời gian tiền xử lý và quy tắc cập nhật khi cây thay đổi. Trong bài này, mục tiêu là **hiểu chính xác quan hệ gốc–cha–con–anh em–lá–nút trong** trước khi đi vào tối ưu truy vấn chuyên sâu.

## 20. Ứng dụng: chọn đúng ý nghĩa phân cấp

### 20.1. Hệ thống tệp

Một **thư mục** có thể chứa tệp và thư mục con; một thư mục rỗng có thể là **lá** trong cây thư mục. Thư mục hiện tại là **cha** của các mục trực tiếp trong nó; hai tệp thuộc cùng thư mục là **anh em** ở mô hình phân cấp đó.

**Giới hạn mô hình:** Liên kết mềm, hard link, mount point và alias có thể làm quan hệ thực tế phức tạp hơn một cây đơn. Một trình duyệt tệp có thể trình bày dạng cây cho người dùng, nhưng mô hình lưu trữ đầy đủ có thể không thỏa “mỗi đối tượng chỉ có đúng một cha” nếu tính các cơ chế liên kết.

### 20.2. Sơ đồ tổ chức

CEO có thể là gốc của một sơ đồ tổ chức; các trưởng bộ phận là con; nhân viên trong cùng nhóm là anh em theo cây **quản lý trực tiếp**. Một trưởng nhóm vừa là con của cấp quản lý vừa là cha của các nhân viên trực thuộc.

Nếu một nhân viên báo cáo cho **hai quản lý trực tiếp** và cả hai mối quan hệ cần được biểu diễn ngang hàng, cấu trúc có thể là **đồ thị có hướng**, không phải cây thông thường. Muốn ép thành cây, phải chọn một quan hệ cha chính hoặc sao chép nút hiển thị với cách xử lý định danh rõ ràng.

### 20.3. Cây cú pháp biểu thức

Biểu thức \(2+(3\times4)\) có thể được diễn tả:

~~~text
             +
            / \
           2   *
              / \
             3   4
~~~

- **+** là gốc và nút trong.
- **2**, **3**, **4** là các lá.
- **\*** là con phải của + và là nút trong.
- **3** và **4** là anh em.
- Cây con gốc **\*** biểu diễn phép nhân cần tính trước khi nút + kết hợp kết quả.

Ở cây biểu thức, thứ tự con **có ý nghĩa**, đặc biệt với phép trừ hoặc phép chia không giao hoán. Không được đổi tùy tiện trái/phải như trong một cây không có thứ tự.

### 20.4. Cây HTML/DOM và menu

Một phần tử giao diện có thể là cha của các phần tử con; nút văn bản và thành phần không có con đóng vai trò lá trong cách biểu diễn tương ứng. Duyệt preorder phù hợp khi muốn tạo cấu trúc từ cha xuống con; postorder phù hợp với công việc cần con hoàn tất trước khi xử lý cha.

Ở ứng dụng menu, **thứ tự các con** thường quyết định thứ tự hiển thị, nên lựa chọn cây **có thứ tự** là quan trọng.

### 20.5. Cây trong trò chơi hoặc AI

Một nút trạng thái có các nút con là những trạng thái đạt được sau một hành động. Lá có thể là **trạng thái kết thúc** hoặc **điểm dừng tìm kiếm theo độ sâu**. Nhưng nếu các trạng thái có thể xuất hiện ở nhiều đường đi, cây tìm kiếm có thể **lặp lại cùng trạng thái logic** ở nhiều nút; khi gộp trạng thái bằng định danh, cấu trúc sẽ trở thành **đồ thị trạng thái**.

Điều đó minh họa sự khác nhau giữa “nút của cây tìm kiếm” và “trạng thái nghiệp vụ”. Hai nút cây khác nhau không nhất thiết đại diện cho hai trạng thái khác nhau.

## 21. Mini project: quản lý sơ đồ phòng ban

**Bối cảnh:** Một công ty có một phòng ban gốc và nhiều bộ phận con. Mỗi bộ phận có **department_id** duy nhất, tên hiển thị và **một bộ phận cha trực tiếp**, trừ bộ phận gốc. Hệ thống cần hiển thị quan hệ phân cấp, tìm các đơn vị ngang cấp và hỗ trợ chuyển một nhánh sang đơn vị quản lý khác.

### 21.1. Mô hình dữ liệu

~~~text
DepartmentNode:
    department_id: ID bất biến
    display_name: tên hiển thị có thể sửa
    parent: DepartmentNode | None
    children: danh sách DepartmentNode

OrganizationTree:
    root: DepartmentNode
    by_id: HashMap[department_id, DepartmentNode]
~~~

Ở đây **department_id** là định danh độc lập với tên. Hai bộ phận có thể trùng tên, nhưng không được trùng ID trong cùng sơ đồ. Một nút vẫn có thể là **cha** của một số bộ phận con và đồng thời là **con** của đơn vị cấp trên.

### 21.2. Những chức năng cần có

1. **add_department(parent_id, id, name):** tìm cha theo ID, tạo nút mới, nối vào danh sách con của cha.
2. **get_parent(id):** trả ID của cha hoặc thông tin không có cha nếu là gốc.
3. **list_children(id):** liệt kê các con trực tiếp theo thứ tự hiển thị.
4. **list_siblings(id):** liệt kê những bộ phận cùng cha, loại trừ chính nó.
5. **is_leaf(id):** bộ phận hiện không có bộ phận con?
6. **list_ancestors(id):** trả đường từ cha trực tiếp tới gốc.
7. **move_department(id, new_parent_id):** chuyển cả cây con sang cha mới, từ chối chu trình.
8. **list_leaves():** liệt kê các bộ phận không quản lý đơn vị con.
9. **validate():** kiểm tra parent/children khớp, một gốc, không chu trình, số nút tới được bằng số khóa by_id.

### 21.3. Bất biến bắt buộc

- Có đúng **một** bộ phận gốc khi cây không rỗng.
- Chỉ gốc không có cha; mọi bộ phận khác có đúng **một cha**.
- Thêm bộ phận mới không làm trùng **department_id**.
- Mỗi mục trong parent.children có **child.parent** đúng bằng parent.
- Chuyển bộ phận không tạo chu trình và không làm mất nút nào.
- **by_id** ánh xạ tất cả và chỉ các nút thuộc cây.
- Nếu có n bộ phận thì tổng số quan hệ cha→con bằng **n−1**.

### 21.4. Thử chuyển nhánh

Giả sử cây ban đầu:

~~~text
Company
├── Engineering
│   ├── Platform
│   └── Mobile
└── Operations
    └── Support
~~~

Yêu cầu chuyển **Mobile** từ Engineering sang Operations:

~~~text
Company
├── Engineering
│   └── Platform
└── Operations
    ├── Support
    └── Mobile
~~~

Sau thao tác:

- Mobile có cha mới là Operations.
- Platform không còn anh em Mobile.
- Support và Mobile trở thành anh em.
- Engineering vẫn là nút trong vì còn Platform.
- Tổng số nút/cạnh không đổi.

Nếu cố chuyển **Engineering** xuống dưới **Platform**, phải **từ chối** vì Platform là hậu duệ của Engineering, việc nối ngược tạo chu trình.

### 21.5. Phân tích độ phức tạp dự kiến

Với hash map ID → Node có tra cứu O(1) kỳ vọng, việc tìm ID có thể nhanh hơn duyệt toàn cây. Tuy nhiên, di chuyển một nhánh vẫn cần:

- Kiểm tra cha mới có thuộc cây con sắp di chuyển hay không.
- Tách nút khỏi children của cha cũ.
- Gắn nút vào cha mới.
- Cập nhật những metadata liên quan nếu ứng dụng có lưu độ sâu, đường dẫn hoặc số nút cây con.

Vì thế không được khẳng định cả thao tác chuyển luôn O(1) chỉ vì hash lookup có kỳ vọng O(1). Với **list children** ở ví dụ, tìm vị trí cần xóa trong danh sách có thể tốn O(d); kiểm tra tổ tiên qua parent mất O(h).

### 21.6. Điều kiện hoàn thành

Một lời giải đạt yêu cầu khi:

- Kết quả truy vấn root/parent/children/siblings/leaf/internal đúng trên các cây rỗng, một nút và nhiều nhánh.
- Chuyển nhánh hợp lệ giữ được toàn bộ cây và cập nhật liên kết hai chiều.
- Chuyển nhánh gây chu trình hoặc trùng ID được từ chối trước khi sửa trạng thái.
- Có phép kiểm tra bất biến và bảng thử nghiệm sau mỗi thao tác.
- Phân tích tách rõ **chi phí tra cứu ID**, **chi phí sửa liên kết**, **chi phí cập nhật thông tin bổ sung**.

## 22. Bài tập tự luyện và gợi ý

### Bài 1 — Nhận diện sáu quan hệ cơ bản

Trên cây A–H ở mục 2, hãy xác định gốc, cha của H, các con của A, anh em của C, tất cả lá và tất cả nút trong.

**Gợi ý:** Gốc A; cha của H là F; con A là B,C,D; anh em của C là B,D; lá C,E,G,H; nút trong A,B,D,F.

### Bài 2 — Hai vai trò cùng lúc

B có phải vừa là nút con vừa là nút cha không? Nó có là gốc không? Nếu chỉ xét cây con gốc B, câu trả lời phần gốc thay đổi thế nào?

**Gợi ý:** B là con của A và cha của E,F. B không là gốc toàn cây, nhưng là gốc của cây con B.

### Bài 3 — Lá ở mức nông

Một bạn nói “C không phải lá vì H còn ở mức sâu hơn”. Hãy giải thích sai ở đâu.

**Gợi ý:** Lá là nút **không có con**; không yêu cầu nằm tại độ sâu lớn nhất. C là lá dù depth(C)=1.

### Bài 4 — Anh em và tổ tiên

E và H có phải anh em không? B có phải cha trực tiếp của H không? A có phải tổ tiên của H không?

**Gợi ý:** E và H không cùng cha; B là ông/bà theo cấp bậc của H, còn F mới là cha H; A là tổ tiên của H.

### Bài 5 — Số cạnh và số con

Một cây có 45 nút, tất cả đều đến được từ một gốc và không chu trình. Nó có bao nhiêu cạnh? Tổng số con trực tiếp của tất cả nút là bao nhiêu?

**Gợi ý:** 44 cạnh, tổng số con bằng 44, vì mỗi nút khác gốc được tính một lần dưới cha.

### Bài 6 — Đếm lá và nút trong ở hai hình

Cây thứ nhất là chuỗi 5 nút. Cây thứ hai có một gốc và 4 con đều là lá. Hãy nêu số lá, số nút trong và chiều cao theo cạnh.

**Gợi ý:** Chuỗi 5 nút: 1 lá, 4 nút trong, cao 4. Hình sao: 4 lá, 1 nút trong, cao 1.

### Bài 7 — Gốc cũng có thể là lá

Với cây chỉ có một nút R, hãy nêu các vai trò root, leaf, internal, parent, siblings, độ sâu và chiều cao.

**Gợi ý:** R vừa là gốc vừa là lá, không là nút trong, không có cha và anh em; depth=0, height=0 theo cạnh.

### Bài 8 — Độ sâu và chiều cao

Với cây A–H, tính depth(E), depth(H), height(B), height(D) và height(A) theo số cạnh.

**Gợi ý:** depth(E)=2, depth(H)=3, height(B)=2, height(D)=1, height(A)=3.

### Bài 9 — Level bắt đầu từ 1

Một đề bài quy định gốc ở level 1. H ở level mấy? Giữa level của H và depth(H) có quan hệ gì?

**Gợi ý:** H ở level 4, depth(H)=3; level=depth+1 theo quy ước đề bài.

### Bài 10 — Cây hay DAG?

Một nút X có hai cha B và C; mọi cạnh đều hướng xuống, không có chu trình. Cấu trúc có phải cây có gốc không?

**Gợi ý:** Không, vì mỗi nút khác gốc phải có đúng một cha. Cấu trúc có thể là DAG.

### Bài 11 — Biểu diễn mảng cha

Cho mảng **parent = [-1, 0, 0, 1, 1, 4]** với sáu nút ID 0..5. Tìm gốc, các con của 1, anh em của 3, tổ tiên của 5 và các lá.

**Gợi ý:** Gốc 0; con 1 là 3,4; anh em 3 là 4; tổ tiên 5 theo thứ tự gần tới xa là 4,1,0; lá 2,3,5.

### Bài 12 — Đường duyệt

Hãy viết thứ tự **preorder**, **postorder** và **level-order** của cây A–H, giả định các con được xét từ trái sang phải.

**Gợi ý:** Preorder A B E F H C D G; postorder E H F B C G D A; level-order A B C D E F G H.

### Bài 13 — Chọn cấu trúc hỗ trợ truy vấn

Ứng dụng thường xuyên hỏi **cha của một nút theo ID** nhưng hiếm khi liệt kê con. Nên ưu tiên mảng cha hay mỗi nút chỉ lưu children? Nếu lại cần liệt kê con của hàng triệu nút liên tục, giải pháp nào hợp lý hơn?

**Gợi ý:** Mảng cha + ánh xạ ID thích hợp cho đi lên. Khi cần duyệt con thường xuyên, thêm danh sách con hoặc xây chỉ mục con; đừng liên tục quét cả mảng cha.

### Bài 14 — Kiểm tra chu trình khi chuyển nhánh

Trên cây mẫu, có thể chuyển B xuống dưới G không? Có thể chuyển B xuống dưới H không? Vì sao?

**Gợi ý:** G không nằm trong cây con B nên có thể nếu nghiệp vụ cho phép; H là hậu duệ của B, chuyển B dưới H sẽ tạo chu trình.

### Bài 15 — Chi phí khi đã có nút

Trong cài đặt lưu parent và list children, nếu đã có tham chiếu tới F, lấy cha và kiểm tra F có phải lá có thời gian bao nhiêu? Liệt kê anh em của F có cùng chi phí không?

**Gợi ý:** Lấy parent và kiểm tra leaf đều O(1); liệt kê anh em phải xét danh sách con của B, chi phí O(degree(B)).

### Bài 16 — Xây hàm tìm lá

Viết hàm Python trả về danh sách **label của các lá** theo thứ tự DFS preorder, bằng cách duyệt từ gốc. Phân tích thời gian và bộ nhớ nếu cây có n nút, chiều cao h.

**Gợi ý:** Duyệt mỗi nút một lần; kiểm tra **not node.children** rồi thêm nhãn vào kết quả. Thời gian O(n), stack O(h+1), kết quả có thể giữ O(L) nhãn.

### Bài 17 — Full binary tree

Một cây nhị phân không rỗng có đúng 12 nút trong và mọi nút trong đều có đúng hai con. Có bao nhiêu lá? Có bao nhiêu nút tất cả?

**Gợi ý:** L=I+1=13; n=I+L=25. Không áp dụng nếu nút trong được phép chỉ có một con.

### Bài 18 — Kiểm tra dữ liệu nạp vào

Một tập có 7 nút, tất cả parent ID trừ một nút đều hợp lệ, nhưng có hai nhánh tạo thành một chu trình rời gốc. Chỉ kiểm **số cạnh bằng n−1** có đủ để chấp nhận không?

**Gợi ý:** Không. Phải kiểm không chu trình, tính kết nối từ root và bảo đảm mỗi nút có đúng một cha.

### Bài 19 — Duyệt cây rất rộng

Cây có một gốc và một triệu con đều là lá. So sánh bộ nhớ phụ của DFS **đệ quy xử lý từng con**, DFS **stack tường minh đẩy tất cả con**, và BFS bằng queue.

**Gợi ý:** DFS đệ quy có chiều sâu rất nhỏ (gốc và một con); nếu không lưu kết quả, stack frame O(1). Hai cách còn lại có thể giữ O(n) tham chiếu cùng lúc. Cần phân biệt **chiều cao** với **độ rộng**.

### Bài 20 — Thực hiện mini project

Triển khai OrganizationTree ở mục 21, thêm kiểm thử: thêm 5 bộ phận, chuyển một nhánh hợp lệ, chuyển nhánh gây chu trình, xóa một cây con, tra cứu một ID không tồn tại và xác nhận liên kết trong by_id vẫn nhất quán.

**Gợi ý:** Kiểm **số nút tới được từ root** khớp số ID trong by_id sau mọi thao tác; chú ý xóa cây con phải loại **mọi ID của các hậu duệ**, không chỉ ID gốc của nhánh.

## 23. Checklist thực hiện và lựa chọn biểu diễn

Khi gặp một bài toán có cấu trúc phân cấp, hãy kiểm:

1. **Cấu trúc có thực sự là cây?** Mỗi nút khác gốc có đúng một cha, có một gốc duy nhất, không chu trình và mọi nút đến được từ gốc?
2. **Cây rỗng có được phép?** Nếu có, biểu diễn và API xem root thế nào?
3. **Con có thứ tự không?** Nếu thứ tự quan trọng, lưu và duyệt theo thứ tự rõ ràng.
4. **Giới hạn số con?** Cây tổng quát hay cây nhị phân với hai vị trí left/right?
5. **Định nghĩa lá:** Nút không có con, không phải “nút ở hàng dưới cùng” theo hình vẽ.
6. **Định nghĩa nút trong:** Có ít nhất một con, kể cả đúng một con.
7. **Anh em:** Chỉ các nút phân biệt có cùng cha trực tiếp.
8. **Gốc:** Không có cha; có thể là lá khi cây chỉ có một nút.
9. **Chiều cao và độ sâu:** Đếm cạnh hay số nút? Level bắt đầu 0 hay 1?
10. **Quan hệ tổ tiên:** Có tính chính nút đang xét hay không?
11. **Biểu diễn:** Có cần liên kết parent, danh sách children, mảng cha hoặc first-child/next-sibling?
12. **Chi phí:** Đã phân biệt có sẵn tham chiếu với phải tìm theo tên/ID?
13. **Cập nhật:** Thêm, tách hoặc chuyển cây con có duy trì hai chiều liên kết và ngăn chu trình?
14. **Duyệt:** DFS hay BFS? Độ sâu h và độ rộng w gây nhu cầu bộ nhớ gì?
15. **Định danh:** Hai nút cùng tên có phải cùng đối tượng không? Có cần hash map ID → nút?
16. **Bất biến và kiểm thử:** Đã thử cây rỗng, một nút, cây chuỗi, cây hình sao, gắn sai cha và tạo chu trình?

## 24. Tổng kết

Trong **cây có gốc**, các vai trò nền tảng được xác định từ liên kết phân cấp:

- **Gốc (root)** là nút không có cha của cây không rỗng.
- **Cha (parent)** và **con (child)** là quan hệ trực tiếp qua một cạnh.
- **Anh em (siblings)** là các nút **phân biệt** có cùng cha trực tiếp.
- **Lá (leaf)** là nút **không có con**, kể cả gốc của cây một nút.
- **Nút trong (internal node)** là nút **có ít nhất một con**.
- **Tổ tiên/hậu duệ** là quan hệ qua nhiều cạnh; **cây con** gồm một nút và tất cả hậu duệ của nó.

Những bất biến **một gốc, đúng một cha cho mỗi nút khác gốc, liên thông và không chu trình** giúp phân biệt cây với các dạng đồ thị khác. Với n nút, một cây không rỗng có **n−1 cạnh**. Độ sâu của nút đếm số cạnh từ gốc xuống nút, còn chiều cao đếm đường dài nhất từ nút xuống lá theo quy ước đã nêu.

Khi cài đặt, chọn cách lưu **parent, children, mảng cha hoặc liên kết con đầu–anh em kế tiếp** dựa trên truy vấn và thao tác cần hỗ trợ. DFS, BFS, đệ quy, queue và stack đều có thể duyệt cây, nhưng **thời gian và bộ nhớ** còn phụ thuộc số nút, chiều cao, độ rộng và cách tạo kết quả. Hiểu vững sáu vai trò cơ bản sẽ giúp bạn tiếp cận **cây nhị phân, cây tìm kiếm, heap và đồ thị** mà không nhầm lẫn về cấu trúc hay độ phức tạp.





