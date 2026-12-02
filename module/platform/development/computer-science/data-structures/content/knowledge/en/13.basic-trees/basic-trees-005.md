# Cây nhị phân và giới hạn tối đa hai nút con

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Cây cơ bản

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa **cây nhị phân (binary tree)** và giải thích chính xác vì sao **mỗi nút có tối đa hai nút con**, phân biệt con trái, con phải và trường hợp không có con.
2. Nhận biết **gốc, cha, con, lá, nút trong, cạnh, độ sâu, mức, chiều cao và cây con**; xác định một hình vẽ có thỏa các bất biến của cây hay không.
3. Áp dụng các giới hạn về số nút ở độ sâu d, số nút theo chiều cao h và quan hệ giữa số lá với số nút có hai con.
4. Phân biệt **cây nhị phân bất kỳ** với cây nhị phân **full/proper, perfect, complete, cân bằng**, cây tìm kiếm nhị phân (BST) và heap.
5. Biểu diễn cây bằng **các nút chứa left/right** hoặc **mảng có chỉ số con**, nhận ra đánh đổi về bộ nhớ và hình dạng cây.
6. Cài các phép duyệt **preorder, inorder, postorder, level-order**, tính số nút/chiều cao và phân tích chi phí thời gian, bộ nhớ.

## 1. Từ cấu trúc tuyến tính sang cấu trúc phân nhánh

Mảng, danh sách liên kết, stack và queue thường biểu diễn một **dãy** phần tử theo một thứ tự tuyến tính. Cây biểu diễn **quan hệ phân cấp**, trong đó một nút có thể nối tới nhiều nút con ở tầng tiếp theo.

Ví dụ một cây danh mục tài liệu:

~~~text
                     Tài liệu
                     /      \
                Học tập      Công việc
                /    \            \
              Toán   Tin          Báo cáo
~~~

Trong ví dụ này, mỗi mục có **không quá hai nhánh con trực tiếp**. Cấu trúc ấy có thể được biểu diễn thành **cây nhị phân**.

Điểm quan trọng không phải là tên gọi “nhị phân” hay sự xuất hiện của hai nhánh trong một hình vẽ; điều quan trọng là **mỗi nút chỉ có hai vị trí con phân biệt: trái và phải**. Mỗi vị trí có thể chứa một cây con hoặc rỗng.

Một cây nhị phân hoàn toàn hợp lệ có nút chỉ có một con hoặc không có con nào. Chẳng hạn:

~~~text
       A              A             A
      /                \           / \
     B                  B         B   C

  Một con trái     Một con phải    Hai con
~~~

Hai cây đầu tiên **khác nhau về cấu trúc**, dù đều chứa hai giá trị A và B: B ở bên trái hay bên phải là một phần của biểu diễn.

## 2. Định nghĩa chính xác cây nhị phân

Một **cây nhị phân có gốc** được định nghĩa đệ quy:

1. **Cây rỗng** là cây nhị phân.
2. Một **nút gốc**, cùng **một cây nhị phân bên trái** và **một cây nhị phân bên phải**, tạo thành một cây nhị phân. Hai cây con có thể rỗng.

~~~text
BinaryTree :=
    EMPTY
    hoặc
    Node(value, left: BinaryTree, right: BinaryTree)
~~~

Vì mỗi nút có đúng hai **vị trí liên kết** left/right nhưng vị trí có thể trống, số **nút con thực tế** chỉ có thể là **0, 1 hoặc 2**.

| Số con thực | Biểu diễn | Ý nghĩa |
| ---: | --- | --- |
| **0** | left = None, right = None | Nút lá |
| **1** | Chỉ một trong left/right khác None | Nút có một con trái **hoặc** một con phải |
| **2** | Cả left và right khác None | Nút có hai con |
| **3 trở lên** | Không biểu diễn được bằng hai vị trí left/right trực tiếp | **Không phải** cây nhị phân theo đặc tả |

**Tối đa hai con không có nghĩa tối đa hai hậu duệ.** Một nút có hai con trực tiếp, và mỗi con lại có thể có hai con nữa. Vì vậy, toàn bộ cây vẫn có thể gồm hàng triệu nút.

### Cây có một nhánh dài vẫn là cây nhị phân

~~~text
    A
     \
      B
       \
        C
         \
          D
~~~

Mỗi nút có tối đa một con, nên cấu trúc này là **cây nhị phân**, dù nó trông gần giống một danh sách liên kết.

### Một nút có ba con trực tiếp thì sao?

~~~text
          A
        / | \
       B  C  D
~~~

Nếu B, C và D đều là **con trực tiếp của A**, đây **không phải** cây nhị phân. Nó có thể là cây tổng quát (general tree) hoặc một dạng cây có bậc cho phép ít nhất ba con.

Không thể “gán D thành cháu” mà vẫn tuyên bố giữ nguyên quan hệ cha–con ban đầu: đó là **thay đổi cấu trúc logic**. Trong một số ứng dụng có thể **mã hóa** cây tổng quát bằng biểu diễn con đầu–anh em kế tiếp (*left-child/right-sibling*), nhưng các con trỏ khi đó mang ý nghĩa khác với hai con trái/phải của cây nhị phân thông thường.

## 3. Các thuật ngữ cấu trúc cần nắm

Xét cây xuyên suốt bài:

~~~text
                 A
               /   \
              B     C
             / \     \
            D   E     F
~~~

Ta quy ước:

- **A** là **gốc (root)**; gốc không có cha.
- **B và C** là **con trực tiếp** của A, A là **cha (parent)** của B và C.
- **B** là con **trái** của A; **C** là con **phải** của A.
- **D và E** là con của B; **F** là con phải của C.
- **D, E, F** là **lá (leaf)** vì không có con.
- **A, B, C** là các **nút trong (internal nodes)** vì có ít nhất một con.
- Đường đi **A → B → E** gồm hai **cạnh (edges)**.
- **Cây con gốc B** gồm B, D, E; cây con gốc C gồm C, F.

| Khái niệm | Định nghĩa trong bài | Ví dụ |
| --- | --- | --- |
| **Gốc** | Nút bắt đầu của cây không rỗng | A |
| **Cha** | Nút có liên kết trực tiếp tới một nút con | Cha của E là B |
| **Lá** | Nút không có con | D, E, F |
| **Anh chị em (siblings)** | Các nút có cùng cha | B và C; D và E |
| **Tổ tiên** | Nút trên đường từ gốc tới một nút, không tính nút ấy | A và B là tổ tiên của D |
| **Hậu duệ** | Nút nằm dưới một nút theo một hay nhiều cạnh | D, E là hậu duệ của B |
| **Độ sâu (depth)** | Số cạnh từ gốc đến nút | depth(A)=0, depth(F)=2 |
| **Mức (level)** | Trong bài dùng bằng depth, mức gốc = 0 | D, E, F ở mức 2 |
| **Chiều cao (height)** | Số cạnh trên đường dài nhất từ một nút đến một lá | height(A)=2, height(B)=1 |

**Chú ý quy ước:** Có tài liệu đánh số mức gốc là **1** hoặc định nghĩa chiều cao bằng **số nút** thay vì **số cạnh**. Bài này cố định **depth(root)=0**, **height(leaf)=0**, **height(empty tree)=-1**. Khi dùng công thức phải ghi rõ quy ước.

## 4. Bất biến: không phải mọi đồ thị có tối đa hai cạnh đi xuống đều là cây

Điều kiện “mỗi nút có tối đa hai con” là **cần**, nhưng chưa đủ nếu dữ liệu con trỏ bị nối tùy tiện. Một cây nhị phân hợp lệ còn có các bất biến cấu trúc:

1. Nếu cây không rỗng, có **đúng một gốc**.
2. Mỗi nút ngoài gốc có **đúng một cha** trong cây; gốc không có cha.
3. **Không có chu trình**: lần theo liên kết con không bao giờ quay về một nút tổ tiên.
4. Mỗi nút thuộc cây **đến được từ gốc** qua một đường đi duy nhất.
5. Mỗi nút có tối đa **một con trái** và **một con phải**; nếu có hai con thì đó phải là **hai nút khác nhau**.
6. Hai cây con trái/phải của một nút không chia sẻ cùng nút theo cách tạo **nhiều cha**.

### Lỗi 1 — Chu trình

~~~text
A.left = B
B.right = A

A -> B
^    |
|____|
~~~

Mỗi nút vẫn có không quá hai tham chiếu con, nhưng cấu trúc chứa **chu trình** nên không phải cây hợp lệ. Một phép duyệt đệ quy ngây thơ có thể chạy đến khi tràn ngăn xếp.

### Lỗi 2 — Hai đường dẫn tới cùng một nút

~~~text
       A
      / \
     B   C
      \ /
       D       (D là cùng MỘT đối tượng)
~~~

Nếu B.right và C.left cùng trỏ đến **cùng nút D**, thì D có **hai cha**. Đây là một **đồ thị có hướng** dùng chung nút, không phải cây theo định nghĩa trên.

### Lỗi 3 — Một đối tượng làm cả con trái và con phải

~~~text
A.left  = X
A.right = X
~~~

A có hai **liên kết**, nhưng cả hai cùng trỏ tới **một đối tượng X**. X nhận hai đường đi từ A, nên đây không phải cây nhị phân hợp lệ theo bất biến **đường đi duy nhất**.

**Điều cần kiểm tra trong code:** Không chỉ đếm số con trỏ khác None, mà còn phải đảm bảo **danh tính nút** và cấu trúc kết nối không vi phạm tính chất của cây.

## 5. Giới hạn số nút theo độ sâu

Một nút chỉ sinh tối đa hai con. Do đó:

~~~text
Mức 0: tối đa 1 nút   = 2^0
Mức 1: tối đa 2 nút   = 2^1
Mức 2: tối đa 4 nút   = 2^2
Mức 3: tối đa 8 nút   = 2^3
...
Mức d: tối đa 2^d nút
~~~

### Chứng minh bằng quy nạp

- **Cơ sở:** Mức 0 có nhiều nhất một gốc, bằng 2^0.
- **Bước quy nạp:** Nếu mức d có tối đa 2^d nút, mỗi nút có tối đa 2 con, thì mức d+1 có tối đa **2·2^d = 2^(d+1)** nút.

Suy ra với mọi d ≥ 0:

\[
N_{\text{mức }d} \le 2^d.
\]

**“Tối đa” không có nghĩa thực tế luôn đầy.** Với cây mẫu A–F, mức 2 chỉ có **D, E, F = 3 nút**, nhỏ hơn giới hạn **4**.

### Bảng kiểm tra

| Độ sâu d | Số nút tối đa tại mức d |
| ---: | ---: |
| 0 | 1 |
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |

Giới hạn này xuất phát trực tiếp từ **tối đa hai con**, không cần giả định cây được sắp theo giá trị như BST.

## 6. Quan hệ giữa số nút n và chiều cao h

Với chiều cao **h được tính bằng số cạnh**, một cây không rỗng có các mức từ 0 đến h. Tổng số nút tối đa là tổng của cấp số nhân:

\[
n \le 1+2+4+\cdots+2^h = 2^{h+1}-1.
\]

Khi **mọi mức đều đầy**, dấu bằng xảy ra; đó là trường hợp một **cây nhị phân hoàn hảo (perfect binary tree)**.

Ví dụ:

~~~text
           A                     h = 2
         /   \
        B     C
       / \   / \
      D   E F   G

n = 7 = 2^(2+1) - 1
~~~

### Giới hạn dưới của n theo h

Nếu cây không rỗng có chiều cao h, phải tồn tại ít nhất **một đường đi từ gốc đến lá gồm h cạnh**, tức ít nhất h+1 nút:

\[
h+1 \le n \le 2^{h+1}-1.
\]

Giới hạn dưới đạt được khi toàn bộ cây là **một chuỗi một con**:

~~~text
A -> B -> C -> D

n = 4, h = 3 = n - 1
~~~

### Suy ra giới hạn chiều cao khi biết n

Với n ≥ 1:

\[
\lceil\log_2(n+1)\rceil - 1 \le h \le n-1.
\]

Trong đó:

- **Chiều cao nhỏ nhất** về mặt hình dạng nằm khoảng **O(log n)**.
- **Chiều cao lớn nhất** là **n−1**, tức **O(n)** nếu cây rất lệch.
- Điều kiện **tối đa hai con không tự đảm bảo h = O(log n)**.

| Số nút n | Chiều cao nhỏ nhất có thể | Chiều cao lớn nhất có thể |
| ---: | ---: | ---: |
| 1 | 0 | 0 |
| 3 | 1 | 2 |
| 7 | 2 | 6 |
| 15 | 3 | 14 |

**Trường hợp cây rỗng:** Theo quy ước trong bài, n=0 thì h=-1; công thức biên theo n phía trên chỉ phát biểu cho n≥1.

## 7. Số lá liên hệ thế nào với số nút có hai con?

Với **một cây nhị phân không rỗng**, đặt:

- **n0:** Số nút có **0 con** — số lá.
- **n1:** Số nút có **1 con**.
- **n2:** Số nút có **2 con**.

Ta có tổng nút:

\[
n=n_0+n_1+n_2.
\]

Mỗi nút một con đóng góp một liên kết cha–con; mỗi nút hai con đóng góp hai liên kết. Tổng cạnh là:

\[
E=n_1+2n_2.
\]

Vì một cây liên thông không chu trình có **E=n−1**, suy ra:

\[
n_0+n_1+n_2-1=n_1+2n_2
\quad\Rightarrow\quad
\boxed{n_0=n_2+1}.
\]

**Bất biến thú vị:** Số lá bằng **số nút có hai con cộng một**, dù cây có bao nhiêu nút một con.

Với cây A–F ở phần 3:

~~~text
Lá:         D, E, F  -> n0 = 3
Một con:    C        -> n1 = 1
Hai con:    A, B     -> n2 = 2

Kiểm tra: n0 = n2 + 1 = 3
Tổng nút: n = 3 + 1 + 2 = 6
Tổng cạnh: E = 1 + 2*2 = 5 = n-1
~~~

Không áp dụng công thức **n0=n2+1** cho **cây rỗng** nếu n0=n2=0 theo quy ước; công thức yêu cầu cây **không rỗng**.

## 8. Bốn khái niệm hình dạng thường bị nhầm

Một **cây nhị phân bất kỳ** chỉ yêu cầu tối đa hai con và bất biến cấu trúc. Một số kiểu cây bổ sung điều kiện về **số con** hoặc **vị trí các nút**.

### 8.1. Cây nhị phân đầy đủ theo nghĩa full/proper/strict

**Full binary tree** trong cách dùng phổ biến của môn cấu trúc dữ liệu: **mỗi nút có hoặc 0 con, hoặc đúng 2 con**; không có nút một con.

~~~text
       A
      / \
     B   C
        / \
       D   E

Full: A và C có 2 con; B, D, E có 0 con.
~~~

Full **không có nghĩa** các lá bắt buộc ở cùng độ sâu. Một cây full có thể không complete và không perfect. Để tránh khác biệt thuật ngữ giữa tài liệu, nên nêu nguyên văn điều kiện **0 hoặc 2 con**.

### 8.2. Cây nhị phân hoàn hảo (perfect)

Một **perfect binary tree** có:

1. Mọi nút trong có **đúng hai con**.
2. **Mọi lá ở cùng một độ sâu**.

~~~text
       A
      / \
     B   C
    / \ / \
   D  E F  G

Perfect; n = 7, h = 2.
~~~

Perfect là trường hợp đạt **số nút tối đa 2^(h+1)-1** theo chiều cao h. Perfect cũng là full.

### 8.3. Cây nhị phân gần hoàn chỉnh (complete)

Trong thuật ngữ **complete binary tree** của heap, các mức **trừ mức cuối đều đầy**, và nút ở mức cuối được lấp **từ trái sang phải, không để lỗ**.

~~~text
        A
      /   \
     B     C
    / \   /
   D   E F

Complete: mức cuối gồm D, E, F theo thứ tự trái sang phải.
Nhưng KHÔNG full: C chỉ có một con.
~~~

Ví dụ không complete:

~~~text
        A
      /   \
     B     C
            \
             F

Không complete: thiếu các vị trí trước F ở mức 2.
~~~

Complete **không bắt buộc** perfect; một cây perfect luôn complete.

### 8.4. Cây cân bằng (balanced)

**Balanced** thường nói về việc chiều cao các cây con được kiểm soát để tránh đường đi quá dài. Tuy nhiên, **mỗi họ cây cân bằng có bất biến riêng**:

- AVL quy định chênh lệch chiều cao cây con trái/phải tại mỗi nút không quá 1.
- Red–Black tree sử dụng các quy tắc màu và black-height khác.
- Một cây nhị phân **không được gọi là AVL** chỉ vì nó trông khá đều ở một hình vẽ.

Với những họ cây tìm kiếm tự cân bằng thích hợp, chiều cao được kiểm soát ở **O(log n)**. Điều đó là **bảo đảm bổ sung** của biến thể, **không** tự suy ra từ điều kiện tối đa hai con.

### Bảng so sánh hình dạng

| Loại cây | Điều kiện nhận diện | Có thể có nút một con? | Mọi lá cùng độ sâu? |
| --- | --- | --- | --- |
| Binary tree bất kỳ | Mỗi nút tối đa hai con | Có | Không bắt buộc |
| Full/proper | Nút có 0 hoặc 2 con | Không | Không bắt buộc |
| Perfect | Full và tất cả lá cùng độ sâu | Không | **Có** |
| Complete | Đầy các mức trước mức cuối; mức cuối dồn trái | Có, theo hình dạng cho phép | Không bắt buộc |
| Balanced | Theo bất biến cân bằng cụ thể | Có thể | Không bắt buộc |

**Lưu ý:** Cách dịch tiếng Việt của “full” và “complete” không hoàn toàn thống nhất giữa giáo trình. Khi giải bài tập, hãy dựa vào **định nghĩa bằng điều kiện**, tránh chỉ dựa vào một từ “đầy đủ/hoàn chỉnh”.

## 9. Hai cách biểu diễn phổ biến: nút liên kết và mảng

### 9.1. Mỗi nút có left và right

Cách trực tiếp nhất là tạo một đối tượng chứa:

~~~text
Node:
    value
    left  -> Node hoặc None
    right -> Node hoặc None
~~~

Ví dụ Python:

~~~python
class Node:
    __slots__ = ("value", "left", "right")

    def __init__(self, value, left=None, right=None):
        self.value = value
        self.left = left
        self.right = right


# Cây mẫu:
#
#           A
#          / \
#         B   C
#        / \   \
#       D   E   F
root = Node(
    "A",
    left=Node("B", Node("D"), Node("E")),
    right=Node("C", right=Node("F")),
)
~~~

**Ưu điểm:**

- Tự nhiên cho cây thưa, lệch, chiều cao bất kỳ.
- Không cần dự trữ ô mảng cho các vị trí con không tồn tại.
- Có thể gắn thêm trường ở nút như parent, size của cây con hoặc chiều cao, nếu bài toán cần.

**Đánh đổi:**

- Mỗi nút giữ hai tham chiếu left/right dù chỉ có 0 hoặc 1 con.
- Đối tượng và allocator có thể thêm metadata, căn chỉnh và padding.
- Các nút có thể phân tán trong bộ nhớ, giảm tính cục bộ so với một mảng liên tiếp.

Với n nút, bộ nhớ cho các đối tượng nút và liên kết thường là **O(n)**, chưa tính kích thước dữ liệu value. Nhưng O(n) không cho biết chính xác bao nhiêu byte cho từng ngôn ngữ/runtime.

### 9.2. Biểu diễn bằng mảng theo vị trí cây nhị phân

Nếu cây **complete** hoặc gần complete, ta có thể đặt các nút theo thứ tự **mức từ trái sang phải** vào mảng.

Với **chỉ số bắt đầu từ 0**:

~~~text
Nút tại index i:
    left child  = 2*i + 1
    right child = 2*i + 2
    parent      = (i - 1) // 2, khi i > 0
~~~

Ví dụ cây perfect:

~~~text
              A(0)
             /    \
          B(1)    C(2)
          /  \    /  \
        D(3) E(4) F(5) G(6)

Mảng: [A, B, C, D, E, F, G]
~~~

Trong **complete binary tree**, các nút chiếm một tiền tố **0..n−1** nếu đánh số theo quy tắc trên, vì không có lỗ trước vị trí cuối. Đây là lý do **binary heap** thường được lưu bằng mảng.

### Cây thưa có thể làm mảng vị trí lãng phí

~~~text
       A(0)
         \
          B(2)
            \
             C(6)
               \
                D(14)
~~~

Chỉ có **4 nút**, nhưng muốn đặt D ở index 14 theo công thức trực tiếp phải có khả năng biểu diễn ít nhất **15 vị trí**, phần lớn rỗng. Nếu chuỗi con phải kéo dài h mức, chỉ số cuối có thể tăng gần **2^(h+1)** dù tổng nút chỉ là h+1.

Vì vậy, mảng với công thức **2i+1, 2i+2** hợp lý nhất cho hình dạng complete/gần complete; không nên áp dụng máy móc để lưu mọi cây nhị phân thưa.

### 9.3. Không lẫn “mảng duyệt mức” với “mảng index cây”

Một mảng chứa **các nút có thật theo BFS** chưa đủ để dùng công thức con ở 2i+1, 2i+2 nếu cây có lỗ. Ví dụ cây A, B, C, D, E, F ban đầu có C chỉ có con phải F:

~~~text
Danh sách BFS nút có thật: [A, B, C, D, E, F]

Nếu coi đây là mảng complete, index 5 sẽ bị hiểu
là con TRÁI của C, nhưng trong cây gốc F là con PHẢI.
~~~

Để giữ đúng cấu trúc khi dùng mảng vị trí, phải **lưu vị trí rỗng hoặc metadata liên kết**, hoặc chọn cách biểu diễn khác.

## 10. Duyệt cây: thứ tự nào được định nghĩa?

Trong mảng ta thường duyệt từ trái sang phải theo chỉ số. Trong cây nhị phân, **vị trí trái/phải** và **hình dạng phân nhánh** tạo nhiều thứ tự duyệt hữu ích.

Với cây mẫu:

~~~text
                 A
               /   \
              B     C
             / \     \
            D   E     F
~~~

### 10.1. Preorder — gốc, trái, phải

Quy tắc đệ quy:

~~~text
preorder(node):
    nếu node rỗng: return
    xử lý node
    preorder(node.left)
    preorder(node.right)
~~~

Kết quả:

~~~text
A, B, D, E, C, F
~~~

Thích hợp khi muốn xử lý **một nút trước các hậu duệ**, ví dụ ghi cấu trúc theo tiền tố hoặc xây lại một biểu diễn có dấu cho nút rỗng.

### 10.2. Inorder — trái, gốc, phải

~~~text
inorder(node):
    nếu node rỗng: return
    inorder(node.left)
    xử lý node
    inorder(node.right)
~~~

Kết quả:

~~~text
D, B, E, A, C, F
~~~

Trong **BST với bất biến thứ tự phù hợp**, inorder có thể xuất khóa theo thứ tự tăng dần. Nhưng **inorder của cây nhị phân bất kỳ không tự được sắp xếp**.

### 10.3. Postorder — trái, phải, gốc

~~~text
postorder(node):
    nếu node rỗng: return
    postorder(node.left)
    postorder(node.right)
    xử lý node
~~~

Kết quả:

~~~text
D, E, B, F, C, A
~~~

Hữu ích khi cần xử lý **cây con trước nút cha**, ví dụ tính kích thước cây con hoặc hủy một cấu trúc có tài nguyên phụ thuộc theo hướng từ lá lên gốc.

### 10.4. Level-order — theo từng mức bằng queue

Với **Breadth-First Search (BFS)** trên cây:

1. Đưa gốc vào queue.
2. Lấy nút ở đầu queue ra và xử lý.
3. Đưa con trái, rồi con phải vào cuối queue nếu tồn tại.
4. Lặp cho đến khi queue rỗng.

Kết quả:

~~~text
A, B, C, D, E, F
~~~

Thứ tự trái rồi phải khi enqueue giúp level-order có thứ tự xác định nếu cấu trúc cây đã cố định.

### Bảng đối chiếu

| Kiểu duyệt | Quy tắc | Kết quả trên cây mẫu |
| --- | --- | --- |
| **Preorder** | Gốc → trái → phải | A, B, D, E, C, F |
| **Inorder** | Trái → gốc → phải | D, B, E, A, C, F |
| **Postorder** | Trái → phải → gốc | D, E, B, F, C, A |
| **Level-order** | Mức trên → dưới, trái → phải | A, B, C, D, E, F |

**Tất cả đều có thể thăm đủ n nút trong O(n) thời gian** trên một cây hợp lệ, vì mỗi nút được xử lý một lần. Điều khác nhau là **thứ tự kết quả và vùng nhớ tạm**.

## 11. Cài đặt Python: duyệt, đếm và tính chiều cao

Ta sử dụng **Node** và **root** đã tạo ở phần 9. Các hàm sau có cùng quy ước **None là cây rỗng**.

### 11.1. Duyệt sâu đệ quy

~~~python
def preorder(node):
    if node is None:
        return []
    return ([node.value]
            + preorder(node.left)
            + preorder(node.right))


def inorder(node):
    if node is None:
        return []
    return (inorder(node.left)
            + [node.value]
            + inorder(node.right))


def postorder(node):
    if node is None:
        return []
    return (postorder(node.left)
            + postorder(node.right)
            + [node.value])


assert preorder(root) == ["A", "B", "D", "E", "C", "F"]
assert inorder(root) == ["D", "B", "E", "A", "C", "F"]
assert postorder(root) == ["D", "E", "B", "F", "C", "A"]
~~~

**Chú ý độ phức tạp của mã minh họa:** Cách viết **nối list bằng dấu +** tạo các bản sao danh sách trung gian, nên tổng thời gian có thể **lớn hơn O(n)** ở cây lớn. Để đạt O(n) trong một lần duyệt, hãy **append vào một danh sách kết quả dùng chung**:

~~~python
def preorder_linear(root):
    output = []

    def walk(node):
        if node is None:
            return
        output.append(node.value)
        walk(node.left)
        walk(node.right)

    walk(root)
    return output


assert preorder_linear(root) == ["A", "B", "D", "E", "C", "F"]
~~~

Với cách append, thời gian là **O(n)** trung bình phân bổ trên list kết quả, cần **O(n)** cho đầu ra và **O(h+1)** cho call stack đệ quy của cây cao h. Với cây lệch rất sâu, Python có thể gặp **RecursionError**; lúc đó cân nhắc duyệt lặp bằng stack tường minh.

### 11.2. Duyệt mức bằng queue

~~~python
from collections import deque


def level_order(root):
    if root is None:
        return []

    pending = deque([root])
    output = []

    while pending:
        node = pending.popleft()
        output.append(node.value)
        if node.left is not None:
            pending.append(node.left)
        if node.right is not None:
            pending.append(node.right)

    return output


assert level_order(root) == ["A", "B", "C", "D", "E", "F"]
~~~

**Queue giữ FIFO**, nên các nút ở mức hiện tại được lấy trước các nút vừa được đưa vào ở mức sau. Đây là ứng dụng trực tiếp của ADT queue trong việc duyệt cấu trúc cây.

### 11.3. Đếm nút

Định nghĩa đệ quy:

~~~text
size(EMPTY) = 0
size(Node)  = 1 + size(left) + size(right)
~~~

~~~python
def count_nodes(node):
    if node is None:
        return 0
    return 1 + count_nodes(node.left) + count_nodes(node.right)


assert count_nodes(root) == 6
assert count_nodes(None) == 0
~~~

Độ phức tạp **O(n)** vì phải tính từng nút nếu không lưu metadata kích thước cây con.

### 11.4. Tính chiều cao theo số cạnh

Theo quy ước của bài:

~~~text
height(EMPTY) = -1
height(leaf)  = 0
height(node)  = 1 + max(height(left), height(right))
~~~

~~~python
def height_edges(node):
    if node is None:
        return -1
    return 1 + max(height_edges(node.left),
                   height_edges(node.right))


assert height_edges(root) == 2
assert height_edges(root.left) == 1
assert height_edges(root.left.left) == 0
assert height_edges(None) == -1
~~~

Thời gian tính chiều cao bằng DFS là **O(n)**, bộ nhớ call stack **O(h+1)**. Nếu phần mềm nhiều lần cần chiều cao với yêu cầu nhanh, có thể duy trì metadata ở nút, nhưng khi cập nhật cây phải bảo đảm metadata được cập nhật nhất quán.

### 11.5. Tính số nút theo từng mức

~~~python
def level_values(root):
    if root is None:
        return []

    result = []
    pending = deque([root])

    while pending:
        level_size = len(pending)
        values = []

        for _ in range(level_size):
            node = pending.popleft()
            values.append(node.value)
            if node.left is not None:
                pending.append(node.left)
            if node.right is not None:
                pending.append(node.right)

        result.append(values)

    return result


assert level_values(root) == [
    ["A"],
    ["B", "C"],
    ["D", "E", "F"],
]
~~~

**Bất biến của vòng lặp ngoài:** Đầu mỗi vòng, **pending chỉ chứa các nút của một mức chưa xử lý**. Chụp **level_size** trước khi thêm các con bảo đảm ta không lẫn các con mới vào mức đang xét.

## 12. Kiểm tra cây hợp lệ bằng danh tính đối tượng

Khi các nút được lắp ghép thủ công, một người viết mã có thể vô tình trỏ hai cạnh tới cùng nút hoặc tạo chu trình. Ta có thể kiểm tra bằng cách duyệt từ gốc và ghi nhận **danh tính nút** đã gặp.

~~~python
def is_valid_binary_tree(root):
    if root is None:
        return True

    seen_ids = set()
    pending = [root]

    while pending:
        node = pending.pop()
        identity = id(node)

        if identity in seen_ids:
            return False
        seen_ids.add(identity)

        if node.left is not None:
            pending.append(node.left)
        if node.right is not None:
            pending.append(node.right)

    return True


assert is_valid_binary_tree(root)

# Một đối tượng làm cả con trái và con phải:
shared = Node("X")
bad_shared = Node("A", shared, shared)
assert not is_valid_binary_tree(bad_shared)

# Chu trình: A -> B -> A.
bad_cycle = Node("A")
bad_child = Node("B")
bad_cycle.left = bad_child
bad_child.right = bad_cycle
assert not is_valid_binary_tree(bad_cycle)
~~~

**Vì sao dùng id(node) thay vì node.value?** Hai nút khác nhau có thể cùng chứa giá trị “A” mà vẫn là hai nút hợp lệ. Kiểm tra cấu trúc cần phân biệt **đối tượng nút**, không phân biệt chỉ bằng giá trị.

Hàm trên kiểm tra rằng **đồ thị các liên kết left/right đến được từ root không lặp một đối tượng nào**. Điều đó loại chu trình và đường đi chung trong phần đến được; nó không tự kiểm tra các nút “ở ngoài” không nối với root, vì đầu vào của hàm chính là **cây được xác định bởi root**. Mỗi phần tử trong pending được duyệt hữu hạn, thời gian và bộ nhớ **O(n)** khi cây hợp lệ.

Nếu hệ thống còn duy trì **parent pointer** hoặc danh sách đăng ký tất cả nút, cần thêm bất biến phù hợp giữa parent và các liên kết con.

## 13. Thay đổi cây: gắn nút con không đơn thuần là một phép gán

Với mô hình Node(left, right), có thể gắn:

~~~python
parent = Node("P")
parent.left = Node("L")
parent.right = Node("R")
~~~

Nhưng nếu chỉ xem đây là các phép gán mà không kiểm tra cấu trúc, ta có thể:

- **Ghi đè cây con cũ** làm mất đường đi từ root tới nó.
- **Nối một nút đã thuộc nhánh khác** tạo nhiều cha.
- **Nối một tổ tiên làm con của hậu duệ** tạo chu trình.
- **Nhầm left với right**, thay đổi thứ tự duyệt.
- **Không cập nhật parent/size/height** nếu một biến thể cây có thêm metadata.

### Một ví dụ lỗi ghi đè

~~~python
p = Node("P", left=Node("Old"))
p.left = Node("New")  # Cây con Old không còn đến được từ p.
~~~

Nếu mục đích là **thay cây con**, đây có thể là hành vi hợp lệ; nếu mục đích là “thêm một con thứ hai”, nó sai vì vị trí con trái đã có dữ liệu. Một API cài đặt đầy đủ cần định nghĩa **chèn ở đâu**, **có được thay thế không** và **trả/xử lý cây con bị tách ra như thế nào**.

### Cây nhị phân cơ bản không có quy tắc chèn theo giá trị

Khi có một khóa mới X, điều kiện “mỗi nút tối đa hai con” **không tự chỉ ra phải đi trái hay phải**. Một cây nhị phân chung không có thuật toán tìm vị trí chèn được xác định duy nhất chỉ bằng giá trị.

Chẳng hạn:

- **BST:** Dùng bất biến thứ tự khóa để quyết định đi trái/phải.
- **Heap:** Duy trì hình dạng complete và bất biến ưu tiên cha–con.
- **Cây biểu thức:** Hình dạng phụ thuộc cú pháp biểu thức toán học.
- **Cây quyết định:** Mỗi nhánh mang ý nghĩa kết quả của một điều kiện.

**Độ phức tạp O(1) của phép gán một liên kết** không đồng nghĩa **toàn bộ thao tác tìm vị trí, kiểm tra hợp lệ và cập nhật metadata cũng O(1)**.

## 14. Cây nhị phân, BST và heap: cùng hai con nhưng khác bất biến

Một nút có tối đa hai con chỉ là **giới hạn hình dạng**. Cấu trúc tìm kiếm hoặc ưu tiên cần bất biến bổ sung để trả lời truy vấn hiệu quả.

### 14.1. Binary tree bất kỳ

~~~text
           20
          /  \
         50   3
           \   \
            1   80
~~~

Đây vẫn là cây nhị phân hợp lệ: mỗi nút tối đa hai con và không có chu trình. Nhưng giá trị lớn/nhỏ không theo quy luật trái/phải.

Muốn tìm **80** khi không có chỉ mục phụ, ta có thể phải duyệt gần như **toàn bộ n nút**, chi phí **O(n)** trong trường hợp xấu nhất. Biết một nút có tối đa hai con **không** đủ để loại bỏ một nửa cây khi so khóa.

### 14.2. Binary Search Tree (BST)

Nếu lưu **khóa phân biệt**, một BST áp dụng bất biến:

~~~text
Mọi khóa trong cây con trái  < khóa tại nút
Mọi khóa trong cây con phải  > khóa tại nút

Quy tắc áp dụng cho TOÀN BỘ cây con, không chỉ con trực tiếp.
~~~

Ví dụ:

~~~text
          20
         /  \
        10   30
       / \   / \
      5  15 25 40
~~~

Muốn tìm **25**:

~~~text
25 > 20 -> sang phải (30)
25 < 30 -> sang trái (25)
Tìm thấy.
~~~

Mỗi bước chọn một cây con, nên tìm kiếm mất **O(h+1)** với h là chiều cao. Nếu BST cân bằng và h=O(log n), tìm kiếm đạt **O(log n)**. Nếu chèn các khóa theo thứ tự làm BST lệch thành chuỗi, h có thể là n−1 và tìm kiếm mất **O(n)**.

**Chính sách khóa trùng** cần được định nghĩa riêng: ví dụ đếm số lần xuất hiện trong nút hoặc đặt bằng một phía theo hợp đồng cụ thể. Bất biến trên dùng trường hợp **khóa phân biệt** để tránh sự mơ hồ.

### 14.3. Binary heap

Một **binary min-heap** thường có hai bất biến khác:

1. **Hình dạng complete** để biểu diễn gọn bằng mảng.
2. **Khóa cha ≤ khóa các con**, nên gốc là khóa nhỏ nhất.

~~~text
          2
         / \
        5   3
       / \
      8  10
~~~

Heap này không nhất thiết là BST: khóa trong cây con trái có thể lớn hơn nhiều khóa ở cây con phải. Min-heap hỗ trợ xem phần tử nhỏ nhất ở gốc **O(1)**; insert và extract-min thường **O(log n)** nếu có cấu trúc mảng complete, nhưng **tìm một khóa tùy ý** không tự đạt O(log n).

| Tính chất | Binary tree bất kỳ | BST | Binary min-heap |
| --- | --- | --- | --- |
| Tối đa hai con | Có | Có | Có |
| Quy luật so sánh khóa trái/phải | Không | **Có, toàn bộ cây con** | Không |
| Gốc có khóa nhỏ nhất | Không | Không nhất thiết | **Có** |
| Hình dạng bắt buộc complete | Không | Không | **Có** trong binary heap thông thường |
| Tìm khóa tùy ý | O(n) xấu nhất | O(h), cân bằng thì O(log n) | O(n) xấu nhất |
| Truy vấn tối ưu đặc trưng | Tùy ứng dụng | Tìm theo khóa, khoảng khóa | Lấy min/max theo ưu tiên |

**Kết luận:** BST và binary heap là **các cấu trúc có thêm bất biến** trên nền hình dạng cây nhị phân; không được coi mọi cây nhị phân tự có tính chất tìm kiếm hoặc ưu tiên của chúng.

## 15. Phân tích chi phí thời gian và bộ nhớ

Với cây nhị phân có n nút, chiều cao h (số cạnh) và chiều rộng lớn nhất w là số nút nhiều nhất ở một mức:

| Công việc | Thời gian | Bộ nhớ phụ | Lý do |
| --- | --- | --- | --- |
| Đọc **root.value** nếu cây không rỗng | O(1) | O(1) | Có tham chiếu gốc |
| Đọc **node.left/node.right** khi đã có node | O(1) | O(1) | Truy cập liên kết trực tiếp |
| Gắn một liên kết con sau khi đã biết đúng vị trí | O(1) cho phép gán | O(1) | Chưa tính xác minh/metadata |
| Đếm toàn bộ nút bằng DFS | O(n) | O(h+1) call stack | Mỗi nút được xử lý một lần |
| Tính chiều cao bằng DFS | O(n) | O(h+1) | Duyệt các cây con |
| Duyệt preorder/inorder/postorder tối ưu | O(n) | O(h+1) + O(n) đầu ra | Mỗi nút được thăm một lần |
| Duyệt level-order bằng queue | O(n) | O(w) queue + O(n) đầu ra | Queue lưu biên của các mức |
| Tìm theo giá trị trong cây bất kỳ | O(n) trường hợp xấu nhất | O(h+1) khi DFS | Không có invariant khóa để loại nhánh |
| Kiểm tra cấu trúc bằng seen IDs | O(n) trên cây hợp lệ | O(n) | Phát hiện dùng chung nút/chu trình |

### 15.1. Chiều cao quyết định độ sâu đệ quy

Với một cây **perfect** n nút, h khoảng log2(n), nên chiều sâu đệ quy nhỏ tương đối. Nhưng cây một nhánh n nút có h=n−1; một DFS đệ quy có thể cần **O(n)** bộ nhớ call stack và gặp giới hạn đệ quy của ngôn ngữ.

**Giải pháp khi cây có thể rất sâu:** dùng stack tường minh hoặc thuật toán lặp, và xem xét giới hạn bộ nhớ tương ứng. Stack tường minh không loại bỏ nhu cầu lưu đường đi; nó chỉ cho phép kiểm soát thay vì phụ thuộc vào call stack runtime.

### 15.2. Chiều rộng ảnh hưởng queue của BFS

Một cây nhiều nhánh ở các mức gần đáy có thể có số nút trên một mức rất lớn. Queue level-order có thể giữ tới **O(w)** nút, với w ≤ n. Trong cây dạng một đường thẳng, queue có thể chỉ giữ một nút tại một thời điểm.

### 15.3. Đầu ra của phép duyệt là một chi phí riêng

Nếu hàm trả về **list gồm n giá trị**, bản thân list đầu ra cần **O(n)** không gian, dù thuật toán dùng O(h) stack hay O(w) queue để duyệt. Nếu chỉ phát từng giá trị qua callback/generator, có thể giảm nhu cầu **giữ toàn bộ đầu ra** trong bộ nhớ.

### 15.4. Giới hạn độ phức tạp không tự quyết định lựa chọn

Một cây nhị phân bằng nút có thể tốn hai tham chiếu trên mỗi nút cùng metadata đối tượng. Mảng complete có thể tận dụng truy cập liên tiếp và bớt các tham chiếu, nhưng không phù hợp nếu cấu trúc quá thưa.

Hãy đánh giá đồng thời:

- Số nút, chiều cao và độ thưa của cây.
- Tần suất duyệt, tìm kiếm và thay đổi liên kết.
- Kích thước payload, căn chỉnh và chi phí allocator.
- Nhu cầu có thứ tự theo khóa hay ưu tiên, nếu có.

## 16. Ví dụ thực tế: cây biểu thức và cây quyết định

### 16.1. Cây biểu thức số học

Biểu thức:

~~~text
(3 + 4) * (8 - 2)
~~~

Có thể lưu thành:

~~~text
           *
         /   \
        +     -
       / \   / \
      3   4 8   2
~~~

Nút toán tử nhị phân có **hai con** là hai toán hạng; nút số có **không có con**.

**Vì sao đây là cây nhị phân?** Mỗi phép toán trong ví dụ có tối đa hai toán hạng trực tiếp, nên cấu trúc con trái/con phải phản ánh đúng cú pháp.

### Đánh giá đệ quy theo postorder

~~~python
def evaluate_expression(node):
    if node is None:
        raise ValueError("empty expression")

    if node.left is None and node.right is None:
        return node.value

    if node.left is None or node.right is None:
        raise ValueError("binary operator needs two operands")

    a = evaluate_expression(node.left)
    b = evaluate_expression(node.right)

    if node.value == "+":
        return a + b
    if node.value == "-":
        return a - b
    if node.value == "*":
        return a * b
    if node.value == "/":
        return a / b
    raise ValueError("unknown operator")


expression = Node(
    "*",
    Node("+", Node(3), Node(4)),
    Node("-", Node(8), Node(2)),
)

assert evaluate_expression(expression) == 42
~~~

Tại sao dùng **postorder về mặt phụ thuộc**? Muốn nhân hai kết quả con, trước hết phải tính giá trị của hai cây con. Thuật toán được viết đệ quy từ gốc nhưng **hoàn thành phép tính của hai con trước phép tính ở nút cha**.

**Giới hạn:** Hàm minh họa giả định lá là số và nút trong là toán tử nhị phân; cây biểu thức thực tế còn có toán tử một ngôi, hàm nhiều tham số, biến và lỗi chia 0. Không phải mọi biểu thức tổng quát đều là cây nhị phân theo cùng hợp đồng.

### 16.2. Cây quyết định có câu hỏi Có/Không

~~~text
           Trời mưa?
          /         \
        Có           Không
        |              |
     Mang ô        Đi dạo
~~~

Một nút kiểm tra điều kiện nhị phân có tối đa hai nhánh con tương ứng **đúng/sai**. Nhưng nếu một bài toán có lựa chọn A/B/C/D trực tiếp, phải dùng cây nhiều nhánh hoặc mã hóa lại quyết định thành nhiều câu hỏi nhị phân.

**Không nhầm con phải với “giá trị lớn hơn” trong trường hợp này:** Trái/phải có thể mang nghĩa **Có/Không**, không phải quy tắc của BST.

## 17. Lỗi phổ biến và cách tự kiểm tra

### Lỗi 1 — Hiểu nhầm “binary” là mỗi nút phải có đúng hai con

Nút lá có **0 con**; nút C trong cây mẫu chỉ có **1 con phải**. Cả hai vẫn hợp lệ. Điều kiện đúng là **không quá hai con trực tiếp**.

### Lỗi 2 — Coi cây chỉ có một con trái và một con phải là giống nhau

~~~text
   A          A
  /            \
 B              B
~~~

Vị trí trái/phải khác nhau, nên cấu trúc khác nhau; nhiều phép duyệt và thuật toán có thể quan sát sự khác biệt ấy.

### Lỗi 3 — Đếm hậu duệ thành số con trực tiếp

Một nút có thể có hai con trực tiếp nhưng hàng nghìn hậu duệ qua nhiều mức. Giới hạn 2 **chỉ áp dụng cho các cạnh từ nút tới con trực tiếp**.

### Lỗi 4 — Bỏ qua chu trình hoặc nút có nhiều cha

Hai tham chiếu left/right không tự bảo đảm cấu trúc là cây. Cần kiểm tra **một gốc, đường đi duy nhất, không chu trình**, nhất là khi nối nút thủ công.

### Lỗi 5 — Nhầm chiều cao với số mức

Với cây gồm một nút, **height=0 cạnh** nhưng có **1 mức** (mức 0). Với cây rỗng, bài quy ước height=-1. Nếu dùng h tính bằng số cạnh, công thức tối đa là **2^(h+1)-1**, không phải 2^h−1.

### Lỗi 6 — Tưởng cây nhị phân bất kỳ luôn tìm kiếm O(log n)

Không có bất biến sắp thứ tự, có thể phải duyệt n nút. Ngay cả BST có thể lệch cao n−1, trừ khi có cơ chế cân bằng thích hợp.

### Lỗi 7 — Tưởng inorder luôn cho thứ tự tăng dần

Điều này chỉ được bảo đảm khi cây thỏa bất biến BST phù hợp với quy tắc khóa trùng/comparator. Inorder của cây biểu thức hoặc cây quyết định không có ý nghĩa sorted theo giá trị.

### Lỗi 8 — Dùng mảng complete cho cây rất thưa

Chuỗi chỉ có con phải có chỉ số 0, 2, 6, 14, ...; số vị trí cần biểu diễn tăng nhanh. Nút liên kết có thể hợp lý hơn.

### Lỗi 9 — Duyệt bằng nối list rồi tuyên bố chắc chắn O(n)

Ví dụ đệ quy **left_list + [value] + right_list** có thể tạo nhiều bản sao trung gian. Nếu cần O(n), tích lũy đầu ra bằng append hoặc ghi qua callback.

### Lỗi 10 — Ghi đè con cũ mà không xử lý cây con bị tách

Gán **node.left = new_child** không “thêm một ô con thứ ba”; nó **thay đổi liên kết left hiện có**. Nếu subtree cũ còn được dùng ở nơi khác, cần quản lý quyền sở hữu và tính đúng của các liên kết.

### Lỗi 11 — Quên giới hạn đệ quy ở cây lệch

Một cây 100.000 nút trên một đường đi có h=99.999. Một hàm DFS đệ quy có thể gặp giới hạn stack runtime; dùng duyệt lặp nếu đầu vào có thể sâu bất thường.

### Lỗi 12 — Xem cây perfect, complete, full là các từ đồng nghĩa

Chúng có điều kiện khác nhau: **full** nói về 0/2 con, **complete** nói về lấp mức từ trái, **perfect** nói về tất cả mức đầy.

## 18. Tự kiểm tra và thực hành

**Câu 1.** Một cây nhị phân có bắt buộc mỗi nút đúng hai con không? Nêu số con có thể có của một nút.

**Câu 2.** Hai cấu trúc A.left = B và A.right = B có giống nhau không nếu chỉ xét giá trị nút? Vì sao vẫn phải phân biệt?

**Câu 3.** Một nút có ba con trực tiếp X, Y, Z. Cấu trúc có còn là cây nhị phân theo định nghĩa của bài không?

**Câu 4.** Tại sao có tối đa hai con trực tiếp chưa đủ chứng minh một cấu trúc con trỏ là cây nhị phân hợp lệ?

**Câu 5.** Với cây A–F trong phần 3, các nút lá là gì? Nút nào chỉ có một con?

**Câu 6.** Với quy ước độ sâu gốc là 0, mức d=4 có tối đa bao nhiêu nút?

**Câu 7.** Một cây có chiều cao h=3 cạnh thì số nút tối đa là bao nhiêu? Số nút tối thiểu là bao nhiêu?

**Câu 8.** Với n=7 nút, chiều cao có thể nhỏ nhất và lớn nhất bao nhiêu theo số cạnh?

**Câu 9.** Một cây không rỗng có n2=8 nút chứa hai con. Theo bất biến đếm cạnh, có bao nhiêu nút lá?

**Câu 10.** Cây có gốc A, hai con B và C; B có hai con D và E; C có đúng một con trái F. Cây này complete không, perfect không, full không?

**Câu 11.** Viết bốn thứ tự duyệt preorder, inorder, postorder, level-order của cây A–F trong phần 3.

**Câu 12.** Tại sao inorder không mặc nhiên cho khóa tăng dần trên cây nhị phân bất kỳ?

**Câu 13.** Trong mảng biểu diễn cây complete, nút tại index 5 có chỉ số cha và hai con theo công thức là gì?

**Câu 14.** Một chuỗi chỉ có con phải dài bốn nút có các chỉ số vị trí nào nếu dùng công thức mảng từ root=0?

**Câu 15.** Phép tính chiều cao bằng DFS tốn bao nhiêu thời gian theo n và bao nhiêu bộ nhớ stack theo h?

**Câu 16.** Vì sao BFS dùng queue, còn DFS có thể dùng stack/call stack? Hai cách duyệt có cùng thứ tự thăm không?

**Câu 17.** Một node.left và node.right cùng tham chiếu đến một đối tượng X. Vì sao cấu trúc không hợp lệ theo định nghĩa cây trong bài?

**Câu 18.** So sánh tìm kiếm một khóa tùy ý trong cây nhị phân bất kỳ, BST cân bằng và binary heap.

**Câu 19.** Với cây biểu thức có gốc "*", cây trái là +(3,4), cây phải là −(8,2), giá trị kết quả là bao nhiêu? Vì sao cần tính cây con trước nút cha?

**Câu 20.** Nêu hai tiêu chí để lựa chọn **nút liên kết** thay vì **mảng vị trí** khi biểu diễn cây nhị phân.

<details>
<summary>Gợi ý đáp án</summary>

1. **Không**. Mỗi nút có thể có **0, 1 hoặc 2** con trực tiếp.
2. **Không giống về cấu trúc**: B là con trái trong cây thứ nhất, con phải trong cây thứ hai; thứ tự trái/phải là một phần của mô hình.
3. **Không**; ba con trực tiếp vượt quá giới hạn hai vị trí left/right.
4. Vì vẫn có thể xuất hiện **chu trình**, **nhiều cha**, hoặc **hai đường đi tới cùng một nút**.
5. Lá: **D, E, F**. Nút **C** có đúng một con phải F.
6. **2^4 = 16** nút.
7. Tối đa **2^(3+1)-1 = 15**; tối thiểu **3+1 = 4**.
8. Nhỏ nhất **2**, lớn nhất **6** cạnh.
9. **n0 = n2+1 = 9 lá**.
10. **Complete** vì các vị trí ở mức cuối D, E, F được lấp từ trái. **Không perfect** vì còn thiếu con phải của C; **không full** vì C chỉ có một con.
11. Preorder: **A B D E C F**; inorder: **D B E A C F**; postorder: **D E B F C A**; level-order: **A B C D E F**.
12. Chỉ có bất biến BST mới quy định **mọi khóa trái nhỏ hơn nút và mọi khóa phải lớn hơn**, do đó inorder mới phản ánh thứ tự khóa.
13. Cha: **(5−1)//2 = 2**; con trái **11**, con phải **12** nếu các vị trí đó tồn tại.
14. **0, 2, 6, 14**.
15. **O(n)** thời gian và **O(h+1)** bộ nhớ call stack với cây không rỗng cao h.
16. BFS dùng FIFO để xử lý từng mức; DFS đi sâu theo một nhánh trước bằng LIFO hoặc đệ quy. Thứ tự thăm **thường khác**.
17. X có **hai đường đi từ gốc**, phá bất biến **mỗi nút chỉ có một đường đi và một cha** trong cây.
18. Cây nhị phân bất kỳ: **O(n)** xấu nhất; BST cân bằng: **O(log n)** khi so khóa; binary heap: tìm khóa tùy ý vẫn có thể **O(n)**.
19. **(3+4)*(8−2)=7*6=42**. Nút nhân phụ thuộc kết quả của hai cây con, nên phải tính chúng trước khi áp dụng phép nhân.
20. Khi cây **rất thưa/lệch** gây nhiều ô trống nếu dùng công thức chỉ số mảng; hoặc khi cần **tái liên kết cây con** và quản lý nút độc lập.

</details>

## Ghi nhớ

**Cây nhị phân có gốc** là cây mà **mỗi nút có tối đa hai con trực tiếp**, nằm ở hai vị trí phân biệt **left** và **right**. Điều kiện ấy cho phép nút có **0, 1 hoặc 2 con**, không bắt buộc hai con. Một cấu trúc hợp lệ còn phải có **một gốc, không chu trình và đường đi duy nhất** tới mỗi nút.

Với độ sâu gốc 0 và chiều cao tính bằng cạnh, mức d có tối đa **2^d nút**; cây cao h có tối đa **2^(h+1)−1 nút**. Nhưng chiều cao vẫn có thể lên tới **n−1** khi cây lệch; **tối đa hai con không tự bảo đảm cân bằng hoặc tìm kiếm O(log n)**.

Cây nhị phân là nền tảng cho cây biểu thức, cây quyết định, BST và binary heap. Mỗi biến thể có **bất biến riêng**. Khi thiết kế và phân tích, hãy phân biệt **hình dạng cây**, **quy tắc khóa/ưu tiên**, **cách biểu diễn nút/mảng** và **chi phí thao tác, bộ nhớ** thay vì suy hiệu năng chỉ từ chữ “nhị phân”.
