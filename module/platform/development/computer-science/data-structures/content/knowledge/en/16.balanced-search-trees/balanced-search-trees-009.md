# Quan hệ giữa cây đỏ–đen và cây 2–3–4

**Cây đỏ–đen** (*Red–Black Tree*) là một cây tìm kiếm nhị phân tự cân bằng. Nó dùng màu đỏ/đen và các quy tắc về đường đi để khống chế chiều cao, nhờ đó tìm kiếm, chèn và xóa có cận O(log n) trong trường hợp xấu nhất.

Một cách hiểu hữu ích là xem cây đỏ–đen như **cách mã hóa một cây 2–3–4** bằng các nút nhị phân. Trong cây 2–3–4, một nút có thể chứa một, hai hoặc ba khóa và có tương ứng hai, ba hoặc bốn cây con. Trong cây đỏ–đen, một nút đen có thể “hấp thụ” một hoặc hai nút đỏ con để biểu diễn cùng một nút nhiều khóa.

Quan hệ này giải thích vì sao:
- Một nút đen không có con đỏ biểu diễn **2-node**.
- Một nút đen có một con đỏ biểu diễn **3-node**.
- Một nút đen có hai con đỏ biểu diễn **4-node**.
- Quy tắc **black-height** tương ứng với việc mọi lá của cây 2–3–4 nằm ở cùng độ sâu.
- Đổi màu và xoay trong cây đỏ–đen tương ứng về mặt cấu trúc với **tách, mượn hoặc gộp** khóa trong cây 2–3–4.

Bài thuộc chương **Cây tìm kiếm cân bằng** của học phần cấu trúc dữ liệu. Ta sẽ xây dựng phép ánh xạ hai chiều, giải thích ý nghĩa của black-height, mô phỏng cập nhật và so sánh độ phức tạp. Mục tiêu là hiểu các bất biến, không học thuộc các ca xoay rời rạc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả cấu trúc 2-node, 3-node và 4-node của cây 2–3–4.
- Giải thích cách gộp nút đỏ vào nút đen cha để tạo một nút nhiều khóa.
- Chuyển một nhóm liên kết đỏ–đen thành các khóa và cây con của nút 2–3–4 tương ứng.
- Giải thích vì sao black-height bằng nhau bảo đảm các lá của cây 2–3–4 ở cùng độ sâu.
- Liên hệ color flip, rotation với split, borrow và merge khi chèn/xóa.
- Phân biệt cây đỏ–đen chuẩn với các biến thể Left-Leaning Red–Black Tree.
- Phân tích chiều cao và thời gian O(log n) của cả hai cách biểu diễn.

## 1. Cây 2–3–4 là gì?

Cây 2–3–4 (*2–3–4 tree*) là cây tìm kiếm nhiều nhánh. Tên gọi mô tả số con của một nút trong:

| Loại nút | Số khóa | Số cây con nếu là nút trong | Ví dụ khóa |
|---|---:|---:|---|
| **2-node** | 1 | 2 | [30] |
| **3-node** | 2 | 3 | [20, 40] |
| **4-node** | 3 | 4 | [10, 20, 30] |

Các khóa trong một nút được sắp tăng dần. Với 3-node [a, b], ba cây con có miền khóa:

\[
T_0<a<T_1<b<T_2.
\]

Với 4-node [a,b,c]:

\[
T_0<a<T_1<b<T_2<c<T_3.
\]

Một nút lá không có cây con; quy tắc về số cây con áp dụng cho nút trong.

**Bất biến tìm kiếm:** mọi khóa trong cây con nằm giữa hai khóa phân cách phải thuộc đúng khoảng tương ứng. Khi tìm khóa k, ta so sánh với các khóa trong nút rồi chọn một trong 2, 3 hoặc 4 nhánh.

**Bất biến cân bằng:** tất cả lá nằm cùng độ sâu. Vì vậy cây không thể phát triển thành một chuỗi dài như BST thường.

### Ví dụ một cây 2–3–4

~~~text
                    [30 | 60]
                  /     |      \
             [10 | 20] [40]   [70 | 80 | 90]
~~~

Gốc là 3-node chứa 30 và 60 nên có ba cây con. Mỗi nút lá có thể chứa một, hai hoặc ba khóa; tất cả đều ở cùng một mức.

### Vì sao chiều cao logarithmic?

Mỗi nút trong có ít nhất hai con và mọi lá cùng ở độ sâu h. Ở mỗi mức i từ 0 tới h có ít nhất 2^i nút; mỗi nút chứa ít nhất một khóa. Vì vậy:

\[
n\ge 1+2+4+\cdots+2^h=2^{h+1}-1.
\]

Suy ra \(h\le \log_2(n+1)-1\), nên chiều cao là O(log n). Đây là cận trên cần thiết để chứng minh tìm kiếm không suy biến thành đường đi tuyến tính.

Điều quan trọng là **fanout ít nhất 2 và mọi lá cùng độ sâu**. Không cần mỗi nút đều có bốn con.

## 2. Bất biến của cây đỏ–đen

Cây đỏ–đen là BST nhị phân có thêm trường màu cho mỗi nút. Một dạng định nghĩa chuẩn gồm:

1. Mỗi nút là **đỏ** hoặc **đen**.
2. Gốc là **đen**.
3. Các lá NIL/sentinel được xem là **đen**.
4. Một nút đỏ không được có con đỏ; tương đương, không có hai nút đỏ liên tiếp trên đường từ gốc.
5. Mọi đường từ một nút tới các lá NIL phía dưới có cùng số nút đen, gọi là **black-height**.

Một cách định nghĩa black-height phổ biến là số nút đen trên đường từ một nút tới lá NIL, không tính chính nút bắt đầu nhưng tính NIL theo quy ước. Một số tài liệu chọn quy ước khác một đơn vị; điều quan trọng là dùng cùng quy ước cho mọi đường.

Trong ví dụ, màu đỏ được ký hiệu (R), màu đen (B):

~~~text
                  50(B)
                 /     \
              30(R)   70(R)
              /  \     /  \
           20(B) 40(B) 60(B) 80(B)
~~~

Mọi đường từ gốc xuống NIL đều đi qua 50(B), một nút đỏ, một nút đen rồi NIL đen. Không có hai nút đỏ liên tiếp và số nút đen trên các đường bằng nhau.

### Tại sao hai bất biến màu này quan trọng?

- Quy tắc **không đỏ–đỏ** giới hạn số nút đỏ có thể xuất hiện liên tiếp.
- Quy tắc **black-height bằng nhau** bảo đảm mọi đường đi có cùng số tầng đen.
- Gốc đen giúp định nghĩa chiều cao và phép ánh xạ từ gốc nhất quán.
- NIL đen làm cho lá thiếu con vẫn tham gia cùng một quy tắc.

Hai điều kiện này kết hợp tạo ra cận chiều cao O(log n).

## 3. Ánh xạ từ nút đỏ–đen sang nút 2–3–4

Ý tưởng: **mỗi nút đen là đại diện của một nút 2–3–4**. Các nút đỏ con của nó được gộp vào cùng nút nhiều khóa, không tạo thêm một mức trong cây 2–3–4.

Do không có hai nút đỏ liên tiếp, con đỏ của một nút đen không thể có con đỏ. Vì vậy khi gộp, ta thu được tối đa ba khóa và tối đa bốn cây con.

Có ba trường hợp.

### Trường hợp A: nút đen không có con đỏ — 2-node

~~~text
       50(B)                  [50]
       /   \                 /    \
      A     B               A      B
~~~

Nút đen 50 biểu diễn một 2-node [50] với hai cây con A và B. A, B là các cây con có gốc đen hoặc NIL theo cấu trúc hợp lệ.

### Trường hợp B: nút đen có đúng một con đỏ — 3-node

Nếu con đỏ ở bên trái:

~~~text
          50(B)                    [30 | 50]
         /     \                  /    |    \
      30(R)     C                A     B     C
      /   \
     A     B
~~~

Nút đỏ 30 được gộp với nút đen 50, tạo nút 3-node [30, 50]. Ba cây con theo thứ tự là A, B, C.

Nếu con đỏ ở bên phải:

~~~text
          50(B)                    [50 | 70]
         /     \                  /    |    \
        A      70(R)              A     B     C
              /   \
             B     C
~~~

Ta thu được [50, 70] với ba cây con A, B, C.

Hai hình có hướng liên kết đỏ khác nhau nhưng biểu diễn cùng loại nút 3-node. Thứ tự khóa trong nút nhiều khóa luôn tăng dần.

### Trường hợp C: nút đen có hai con đỏ — 4-node

~~~text
                 50(B)                       [30 | 50 | 70]
                /     \                     /    |    |    \
             30(R)   70(R)                 A     B    C     D
             /  \     /  \
            A    B   C    D
~~~

Ba khóa 30, 50, 70 được gộp thành một 4-node. Bốn cây con theo thứ tự là A, B, C, D.

### Bảng ghi nhớ ánh xạ

| Hình dạng cục bộ trong RB | Nút 2–3–4 | Các cây con theo thứ tự |
|---|---|---|
| x(B) | [x] — 2-node | x.left, x.right |
| x(B) có a(R) bên trái | [a, x] — 3-node | a.left, a.right, x.right |
| x(B) có b(R) bên phải | [x, b] — 3-node | x.left, b.left, b.right |
| x(B) có a(R) trái và b(R) phải | [a, x, b] — 4-node | a.left, a.right, b.left, b.right |

Với BST hợp lệ, các miền khóa tự bảo đảm thứ tự trong bảng. Khi chuyển đổi, ta **không** coi nút đỏ là một mức cây 2–3–4 riêng.

## 4. Mã Python minh họa phép gộp nút

Ta định nghĩa hai kiểu nút để biểu diễn cùng dữ liệu theo hai hình thức:

~~~python
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(eq=False)
class RBNode:
    key: int
    color: str                 # "R" hoặc "B"
    left: RBNode | None = None
    right: RBNode | None = None


@dataclass
class Node234:
    keys: list[int]
    children: list[Node234 | None] = field(default_factory=list)


def rb_to_234(node: RBNode | None) -> Node234 | None:
    """Gộp các con đỏ vào cha đen.

    Tiền điều kiện: đầu vào là cây đỏ–đen hợp lệ, gốc đen.
    """
    if node is None:
        return None

    if node.color != "B":
        raise ValueError("Mỗi nút 2–3–4 phải bắt đầu từ nút đen")

    left_red = node.left is not None and node.left.color == "R"
    right_red = node.right is not None and node.right.color == "R"

    if left_red and right_red:
        left_red_node = node.left
        right_red_node = node.right
        assert left_red_node is not None and right_red_node is not None

        keys = [left_red_node.key, node.key, right_red_node.key]
        child_roots = [
            left_red_node.left,
            left_red_node.right,
            right_red_node.left,
            right_red_node.right,
        ]

    elif left_red:
        left_red_node = node.left
        assert left_red_node is not None

        keys = [left_red_node.key, node.key]
        child_roots = [
            left_red_node.left,
            left_red_node.right,
            node.right,
        ]

    elif right_red:
        right_red_node = node.right
        assert right_red_node is not None

        keys = [node.key, right_red_node.key]
        child_roots = [
            node.left,
            right_red_node.left,
            right_red_node.right,
        ]

    else:
        keys = [node.key]
        child_roots = [node.left, node.right]

    children = [rb_to_234(child) for child in child_roots]
    return Node234(keys=keys, children=children)


rb_root = RBNode(
    50, "B",
    left=RBNode(30, "R", RBNode(20, "B"), RBNode(40, "B")),
    right=RBNode(70, "R", RBNode(60, "B"), RBNode(80, "B")),
)

multi_root = rb_to_234(rb_root)

assert multi_root is not None
assert multi_root.keys == [30, 50, 70]
assert [child.keys for child in multi_root.children if child is not None] == [
    [20], [40], [60], [80]
]
~~~

Hàm trên minh họa việc gộp một cây đỏ–đen hợp lệ thành cấu trúc 2–3–4. Nó dựa trên tiền điều kiện BST và màu hợp lệ; đây không phải validator đầy đủ hoặc cài đặt chèn/xóa sản phẩm. Cây rỗng được biểu diễn bằng None; trong nút lá 2–3–4, danh sách children có thể gồm các giá trị None tương ứng các nhánh NIL.

## 5. Black-height chính là số tầng nhiều nhánh

Khi gộp mỗi nút đỏ vào nút đen cha:

- Một nút đen tạo ra **một nút 2–3–4**.
- Nút đỏ không tạo thêm tầng; nó chỉ thêm một khóa vào nút nhiều khóa.
- Một đường từ gốc RB tới NIL đi qua cùng số nút đen, theo quy tắc black-height.
- Vì vậy mọi đường từ gốc 2–3–4 tới lá có cùng số tầng.

Đó chính là bất biến **mọi lá của cây 2–3–4 ở cùng độ sâu**.

### Ví dụ đếm tầng

~~~text
RB path:        50(B) -> 30(R) -> 20(B) -> NIL(B)
2–3–4 path:     [30 | 50] -> [20] -> NIL
Tầng nhiều nhánh:      1          2
~~~

Trong đường RB trên, 30 đỏ được gộp vào 50 đen. Cây 2–3–4 chỉ có hai tầng nút, không phải ba.

### Quan hệ giữa hai chiều cao

Gọi h_RB là chiều cao cây đỏ–đen tính bằng cạnh, h_234 là chiều cao cây 2–3–4 sau khi gộp các nút đỏ. Mỗi tầng 2–3–4 tương ứng với một nút đen; giữa hai nút đen liên tiếp có thể có tối đa một nút đỏ. Vì thế, với cách đếm cạnh và cây không rỗng:

\[
h_{234}\le h_{RB}\le 2h_{234}+1.
\]

Hằng số ở biên phụ thuộc quy ước tính NIL, nhưng quan hệ tuyến tính này là điều quan trọng.

Mặt khác, mỗi nút 2–3–4 có ít nhất hai con nên chiều cao của nó là O(log n). Từ bất đẳng thức trên, cây đỏ–đen cũng có:

\[
h_{RB}=O(\log n).
\]

Đây là lý do màu đỏ/đen không chỉ là nhãn trang trí: chúng mã hóa số tầng nhiều nhánh và giữ đường đi không quá dài.

## 6. Ánh xạ ngược: từ cây 2–3–4 sang cây đỏ–đen

Mỗi nút 2–3–4 có một biểu diễn RB:

- 2-node [x]: một nút đen x, hai cây con.
- 3-node [a, b]: chọn b làm nút đen và a làm con đỏ trái; hoặc chọn a làm nút đen và b làm con đỏ phải.
- 4-node [a, b, c]: b làm nút đen, a làm con đỏ trái, c làm con đỏ phải.

Ví dụ:

~~~text
2-node [50]:

       50(B)


3-node [30 | 50]:

          50(B)
          /
        30(R)


4-node [30 | 50 | 70]:

          50(B)
         /     \
       30(R)  70(R)
~~~

Khi chuyển các cây con, mỗi nút 2–3–4 con trở thành một cây RB gắn vào đúng vị trí. Gốc của biểu diễn RB là đen. Vì các lá 2–3–4 có cùng độ sâu, số nút đen trên mọi đường RB cũng bằng nhau; các nút đỏ chỉ nằm ngang trong cùng nút nhiều khóa, không tạo thêm tầng đen.

### Vì sao biểu diễn 3-node có thể có hai hướng?

Nút [30, 50] có thể được mã hóa bằng 50 đen với 30 đỏ trái, hoặc 30 đen với 50 đỏ phải. Cả hai đều giữ thứ tự inorder 30, 50 và cùng ba cây con. Các thuật toán có thể chọn một hướng chuẩn để đơn giản hóa việc cập nhật.

**Một số biến thể Left-Leaning Red–Black Tree (LLRB)** bắt buộc liên kết đỏ nghiêng trái. Khi đó 3-node thường được mã hóa bằng con đỏ trái. Đây là ràng buộc bổ sung của biến thể; không nên nhầm nó với toàn bộ cây đỏ–đen chuẩn, vốn cho phép liên kết đỏ ở cả hai phía.

## 7. Search trong hai biểu diễn đi qua cùng các miền khóa

Trong cây 2–3–4, một nút có tối đa ba khóa. Tìm kiếm so khóa cần tìm với các khóa trong nút rồi chọn một trong tối đa bốn nhánh. Trong RB, cùng một nút nhiều khóa được biểu diễn thành một hoặc ba nút nhị phân; phép tìm kiếm có thể dừng ở một nút đỏ hoặc đen tùy khóa.

Ví dụ 4-node [30, 50, 70] được biểu diễn:

~~~text
             50(B)
            /     \
         30(R)   70(R)
         /  \     /  \
        A    B   C    D
~~~

Tìm khóa 60:

- Trong cây 2–3–4: tại [30, 50, 70], ta có 50 < 60 < 70, nên đi cây con C.
- Trong RB: tại 50, đi phải đến 70; tại 70, đi trái đến cây con C.

Cả hai chọn **cùng một khoảng khóa**, dù số phép so sánh trong cách mã hóa nhị phân có thể khác.

### Thứ tự inorder được giữ

Duyệt inorder cây RB cho ra toàn bộ khóa tăng dần. Khi gộp nút đỏ vào nút đen, danh sách khóa trong mỗi nút 2–3–4 cũng tăng dần; duyệt các cây con theo thứ tự giữa các khóa giữ nguyên toàn bộ thứ tự.

Điều này có nghĩa hai cấu trúc không chỉ có cùng tập khóa mà còn biểu diễn **cùng quan hệ thứ tự tìm kiếm**.

## 8. Chèn: split 4-node và đổi màu/xoay

Trong cây 2–3–4, khi đi xuống một nút 4-node [a, b, c], một chiến lược chèn top-down có thể **tách nút đầy**:

- Đẩy khóa giữa b lên cha.
- Tạo hai nút con [a] và [c].
- Phân phối bốn cây con về hai nút mới.

~~~text
Trước:                 Sau split:

       [a | b | c]            b được đẩy lên cha
       /   |   \   \          /             \
      T0  T1   T2  T3       [a]             [c]
                            / \             / \
                           T0 T1           T2 T3
~~~

Nếu nút đầy là gốc, ta tạo gốc mới chứa b. Điều này tăng chiều cao cây 2–3–4 thêm một mức nhưng vẫn giữ mọi lá cùng độ sâu.

### Split được thể hiện ra sao trong RB?

Một 4-node có dạng RB:

~~~text
             b(B)
            /    \
          a(R)  c(R)
~~~

Đổi màu:

~~~text
             b(R)
            /    \
          a(B)  c(B)
~~~

Nếu b là gốc, ta tô lại b thành đen để gốc luôn đen. Nếu b có cha đen, b có thể trở thành liên kết đỏ với cha và tương ứng khóa giữa được **đẩy lên nút 2–3–4 cha**. Nếu cha của b cũng đỏ, xuất hiện vi phạm đỏ–đỏ và cần tiếp tục xử lý bằng xoay/đổi màu.

Đó là lý do **color flip** thường được liên hệ với split 4-node. Chi tiết thời điểm split (top-down hay bottom-up) tùy thuật toán chèn cụ thể.

### Trường hợp chèn tạo đỏ–đỏ và uncle đen

Giả sử một nút mới đỏ được thêm dưới một nút cha đỏ, trong khi chú của nó đen. Hai liên kết đỏ liên tiếp không thể được gộp trực tiếp theo dạng 2–3–4 chuẩn. Một hoặc hai phép xoay cùng đổi màu đưa ba khóa về dạng một 4-node hợp lệ hoặc một cấu hình tương đương mà không đổi thứ tự inorder.

~~~text
LL trước sửa:            Sau xoay phải + đổi màu:

       30(B)                       20(B)
       /                           /   \
     20(R)                       10(R) 30(R)
     /
   10(R)
~~~

Sau sửa, 10, 20, 30 nằm trong cùng một nút 4-node được mã hóa bằng 20 đen và hai con đỏ. Trường hợp RR là đối xứng; LR/RL cần xoay kép.

**Không phải mọi lần chèn đều split ngay tại chỗ.** Tùy thuật toán RB, một số trường hợp dùng color flip, một số dùng rotation/recolor. Mối liên hệ 2–3–4 giúp hiểu ý nghĩa của chúng, nhưng khi triển khai phải theo đúng quy tắc của biến thể đã chọn.

## 9. Xóa: thiếu một khóa tương ứng underflow hoặc double-black

Xóa trong cây 2–3–4 có trực giác:

- Nếu nút chứa nhiều hơn một khóa, có thể xóa một khóa mà nút vẫn hợp lệ.
- Nếu phải xóa khóa duy nhất khỏi một 2-node lá, nút sẽ thiếu khóa (*underflow*).
- Có thể **mượn/redistribute** một khóa từ anh em có dư khóa, qua khóa phân cách ở cha.
- Nếu anh em cũng chỉ là 2-node, có thể **gộp** khóa phân cách của cha với hai nút thành một nút lớn hơn; việc thiếu khóa có thể lan lên cha.

Trong cây đỏ–đen, xóa một nút đen có thể làm một đường đi mất một nút đen so với đường khác. Ta mô tả trực giác đó bằng **double-black/black-height deficit** trong một số cách trình bày thuật toán.

### Liên hệ khái niệm

| Cây 2–3–4 | Cây đỏ–đen | Ý nghĩa |
|---|---|---|
| Xóa khỏi 3-node/4-node nhưng nút còn khóa | Xóa và tái cấu trúc cục bộ | Có thể không gây thiếu tầng đen |
| Mượn khóa từ anh em | Xoay và đổi màu | Chuyển khóa qua cha để khôi phục phân bố |
| Gộp hai nút cùng khóa phân cách ở cha | Đổi màu/điều chỉnh black-height | Hấp thụ thiếu hụt vào một nút lớn hơn |
| Underflow lan lên cha | Double-black lan lên tổ tiên | Cần tiếp tục sửa ở mức trên |

Bảng này mô tả **tương ứng về cấu trúc**, không phải ánh xạ một-một giữa từng dòng code của mọi thuật toán xóa. Các biến thể Red–Black có quy trình fix-up khác nhau; một số không dùng tên double-black nhưng xử lý cùng loại thiếu hụt black-height.

### Ví dụ trực giác mượn khóa

Giả sử nút cha phân cách hai nút anh em; nút bên trái có 1 khóa, nút bên phải có 2 khóa. Khi nút trái bị thiếu, nó có thể nhận khóa phân cách từ cha, còn khóa nhỏ nhất/lớn nhất thích hợp của anh em chuyển lên cha. Cấu trúc sau đó vẫn thỏa thứ tự và mỗi nút có số khóa hợp lệ.

Trong RB, một phép xoay thay đổi ai là cha và con; đổi màu bảo toàn số đen trên các đường. Nhìn theo cây 2–3–4, đó là **mượn/redistribute**.

## 10. Một cây 2–3–4 và RB tương ứng

Xét cây 2–3–4:

~~~text
                    [40 | 70]
                  /     |      \
               [20]   [50 | 60] [80]
~~~

Một mã hóa RB hợp lệ có thể là:

~~~text
                       70(B)
                      /     \
                   40(R)    80(B)
                  /    \
               20(B)  60(B)
                      /
                    50(R)
~~~

Giải thích:

- Gốc [40 | 70] là 70 đen và 40 đỏ trái.
- Cây con giữa [50 | 60] là 60 đen với 50 đỏ trái.
- Cây con trái [20] là nút đen 20.
- Cây con phải [80] là nút đen 80.

Kiểm tra black-height:

- Đường qua 20: 70(B), 40(R), 20(B), NIL(B).
- Đường qua 50: 70(B), 40(R), 60(B), 50(R), NIL(B).
- Đường qua 80: 70(B), 80(B), NIL(B).

Các đường có vẻ khác số nút, nhưng đều có 2 nút đen nội bộ (không tính NIL), hoặc 3 nút đen nếu tính NIL. Hợp lệ.

### Sơ đồ gộp

~~~text
RB:                              2–3–4:

       70(B)                      [40 | 70]
      /     \                    /    |    \
   40(R)    80(B)              [20] [50 | 60] [80]
   /   \
20(B) 60(B)
       /
     50(R)
~~~

Nút đỏ 40 được gộp với 70 thành [40,70]; nút đỏ 50 được gộp với 60 thành [50,60]. Số tầng đen tương ứng với số tầng của cây 2–3–4.

## 11. Chiều cao và độ phức tạp của hai cấu trúc

Cả cây 2–3–4 và cây đỏ–đen đều có chiều cao O(log n):

- Cây 2–3–4: mỗi nút trong có ít nhất 2 con và các lá cùng độ sâu.
- Cây đỏ–đen: black-height bằng nhau, không có hai nút đỏ liên tiếp; đường đi dài nhất không quá khoảng hai lần số tầng đen.

Vì một nút 2–3–4 có tối đa 3 khóa và 4 con, tìm trong một nút tốn số phép so sánh bị chặn bởi hằng số (nếu dùng tuyến tính trên tối đa ba khóa). Số nút nhiều nhánh trên đường đi là O(log n).

Trong RB, mỗi nút có tối đa hai con; tìm kiếm đi qua O(log n) nút nhị phân. Một đường có thể có thêm nút đỏ nằm trong cùng nút nhiều khóa, nhưng tổng chiều cao vẫn O(log n).

| Thao tác | Cây 2–3–4 | Cây đỏ–đen |
|---|---:|---:|
| Search | O(log n) | O(log n) |
| Insert | O(log n) | O(log n) |
| Delete | O(log n) | O(log n) |
| Duyệt inorder | Θ(n) | Θ(n) |
| Metadata chính | Số khóa trong nút, số con | Màu đỏ/đen, liên kết nhị phân |
| Tái cấu trúc | Split, borrow, merge | Rotation, recolor, fix-up |

Các cận trên giả định phép so sánh khóa O(1), các thao tác trong nút nhiều khóa có số lượng khóa bị chặn (tối đa 3 trong 2–3–4), và cập nhật cấu trúc tuân thủ thuật toán chuẩn.

### Khi nào dùng cách biểu diễn nào?

- **Cây đỏ–đen:** tiện cho cài đặt ordered map/set trong bộ nhớ, vì nút nhị phân có cấu trúc đơn giản và thao tác xoay/đổi màu cục bộ.
- **Cây 2–3–4:** hữu ích để giải thích cách một cây nhiều khóa giữ tất cả lá cùng mức; cũng là cầu nối tư duy tới B-tree.
- **B-tree/B+ tree:** thường phù hợp hơn khi dữ liệu được lưu theo trang/block vì fanout lớn làm giảm số lần truy cập I/O.

Không nên kết luận RB và 2–3–4 có layout bộ nhớ hoặc hiệu năng giống nhau. Chúng có **cùng thứ tự và quan hệ tầng tương ứng**, nhưng số đối tượng nút, con trỏ, metadata và chi phí cache khác nhau.

## 12. Red–Black chuẩn và Left-Leaning Red–Black Tree

Cây đỏ–đen chuẩn cho phép liên kết đỏ bên trái hoặc bên phải, miễn mọi bất biến màu và black-height được giữ.

**Left-Leaning Red–Black Tree (LLRB)** thêm quy tắc định hướng: liên kết đỏ thường phải nghiêng trái. Biến thể này giúp biểu diễn 3-node theo một hình dạng chuẩn và có mã chèn/xóa gọn hơn.

- Một LLRB kiểu **2–3 tree** thường không cho một nút đen có hai con đỏ đồng thời; nó không biểu diễn 4-node theo cách trực tiếp đó.
- Một biến thể LLRB kiểu **2–3–4 tree** có thể cho phép hai liên kết đỏ để biểu diễn 4-node.
- Không phải mọi implementation LLRB đều có cùng hợp đồng; phải biết biến thể cụ thể.

Khi học quan hệ Red–Black ↔ 2–3–4, ta đang nói về **cây đỏ–đen chuẩn với các bất biến cơ bản**. Nếu một implementation thêm điều kiện đỏ luôn nghiêng trái, tập hình dạng RB được phép đã bị giới hạn.

## 13. Kiểm tra bất biến: nên kiểm tra gì?

Một validator cho cây đỏ–đen cần ít nhất:

1. BST ordering trên toàn bộ cây.
2. Gốc đen.
3. Không có hai nút đỏ liên tiếp.
4. Black-height hai nhánh bằng nhau tại mọi nút.
5. NIL được tính đen theo quy ước.
6. Không có chu trình hoặc nút được chia sẻ sai trong cấu trúc liên kết.

Một validator cho cây 2–3–4 cần:

1. Mỗi nút có 1–3 khóa tăng dần.
2. Nút trong có số cây con bằng số khóa + 1.
3. Miền khóa của các cây con nằm đúng giữa các khóa phân cách.
4. Tất cả lá cùng độ sâu.

Khi hai validator cùng kiểm tra các cây tương ứng, có thể xác nhận phép ánh xạ giữ thứ tự và số tầng. **Chỉ kiểm tra màu đỏ–đen mà không kiểm tra BST ordering chưa đủ**: cây có thể thỏa màu nhưng khóa nằm sai miền.

## 14. Những ngộ nhận thường gặp

1. **Nút đỏ là một tầng riêng trong cây 2–3–4.** Sai: nút đỏ được gộp vào nút đen cha.
2. **Mỗi nút đen luôn là 2-node.** Sai: có thể là 2-, 3- hoặc 4-node tùy số con đỏ.
3. **Một nút đen chỉ có thể có một con đỏ.** Sai: hai con đỏ biểu diễn 4-node.
4. **Black-height là chiều cao nhị phân thông thường.** Không: nó đếm nút đen theo quy ước, bỏ qua nút đỏ.
5. **Red–Black yêu cầu hai nhánh ở mỗi nút cao bằng nhau.** Sai: chỉ yêu cầu black-height bằng nhau; chiều cao tổng có thể khác.
6. **Color flip chỉ là đổi màu tùy ý.** Sai: nó tương ứng split một 4-node trong diễn giải 2–3–4.
7. **Rotation làm đổi thứ tự khóa.** Xoay đúng giữ inorder và bất biến BST.
8. **Xóa chỉ cần xóa nút rồi nối con.** Có thể gây thiếu black-height; cần fix-up tương ứng.
9. **Double-black là một màu nút chuẩn.** Đây là cách mô tả trạng thái thiếu hụt trong một số thuật toán xóa, không phải màu hợp lệ lâu dài.
10. **Mọi Red–Black tree đều là LLRB.** Sai: LLRB thêm điều kiện hướng liên kết đỏ.
11. **Một LLRB luôn biểu diễn 2–3–4 theo cùng cách.** Phụ thuộc biến thể 2–3 hay 2–3–4.
12. **2–3–4 và RB có bộ nhớ giống nhau.** Sai: một bên lưu nhiều khóa trong nút, bên kia mã hóa bằng nhiều nút nhị phân.
13. **Cây đỏ–đen có chiều cao logarithmic chỉ nhờ gốc đen.** Sai: cần cả quy tắc không đỏ–đỏ và black-height.
14. **Mọi đường từ gốc tới NIL có cùng số nút.** Không; chúng có cùng số nút đen, có thể khác số nút đỏ.
15. **B-tree chính là cây đỏ–đen nhiều khóa.** Chúng có quan hệ về ý tưởng nhiều nhánh và cân bằng, nhưng B-tree có quy tắc occupancy/fanout riêng và không phải mã hóa RB một-một trong triển khai.

## 15. Bài tập tự kiểm tra

**Câu 1.** Một nút đen có hai con đỏ. Nó tương ứng với loại nút nào trong cây 2–3–4? Có bao nhiêu khóa và bao nhiêu cây con?

**Câu 2.** Nút 50 đen có con trái 30 đỏ, con phải không đỏ. Hãy viết khóa và ba cây con của nút 2–3–4 tương ứng.

**Câu 3.** Nếu nút đỏ nằm bên phải nút đen 50 và có khóa 70, tại sao nút nhiều khóa phải là [50, 70], không phải [70, 50]?

**Câu 4.** Tại sao một nút đỏ không được có con đỏ khi muốn gộp red child vào black parent để tạo nút tối đa ba khóa?

**Câu 5.** Giải thích vì sao black-height bằng nhau tương ứng với mọi lá của cây 2–3–4 ở cùng độ sâu.

**Câu 6.** Một đường RB đi qua 4 nút đen và 3 nút đỏ trước NIL. Đường tương ứng trong cây 2–3–4 có bao nhiêu nút nhiều nhánh?

**Câu 7.** Khi tách 4-node [a,b,c] trong cây 2–3–4, khóa nào được đẩy lên cha? Hình thức đổi màu RB tương ứng là gì?

**Câu 8.** Khi chèn tạo chuỗi đỏ–đỏ nhưng uncle đen, tại sao phải dùng rotation/recolor thay vì chỉ đổi màu hai nút đỏ thành đen?

**Câu 9.** Trong diễn giải 2–3–4, double-black khi xóa thể hiện vấn đề gì? Những thao tác nào có thể khôi phục bất biến?

**Câu 10.** Tại sao một cây đỏ–đen có thể có các đường từ gốc tới NIL khác số nút nhưng vẫn hợp lệ?

**Câu 11.** Phân biệt Red–Black chuẩn và LLRB. Điều kiện bổ sung của LLRB ảnh hưởng cách biểu diễn 3-node ra sao?

**Câu 12.** Vì sao search, insert và delete của cả RB và 2–3–4 có cận O(log n), còn inorder traversal vẫn là Θ(n)?

### Gợi ý đáp án

1. **4-node**, có 3 khóa (khóa của hai con đỏ và khóa nút đen) và 4 cây con.
2. Nút [30, 50]; ba cây con theo thứ tự là 30.left, 30.right, 50.right.
3. Các khóa trong nút nhiều khóa luôn được sắp tăng dần; 50 < 70 nên thứ tự là [50,70].
4. Nếu con đỏ lại có con đỏ, gộp một tầng có thể tạo nhiều hơn ba khóa hoặc phá cấu trúc nút nhiều nhánh; quy tắc không đỏ–đỏ bảo đảm mỗi nút đen hấp thụ tối đa hai con đỏ.
5. Mỗi nút đen tương ứng một tầng 2–3–4, nút đỏ bị hấp thụ ngang vào cha; mọi đường có cùng số nút đen nên có cùng số tầng nhiều nhánh.
6. **4 nút 2–3–4** tương ứng với 4 nút đen; 3 nút đỏ được gộp vào các nút đen cha.
7. Đẩy khóa giữa **b** lên cha, hai nút còn lại [a] và [c]. Trong RB, đổi màu nút đen giữa thành đỏ và hai con đỏ thành đen; nếu là gốc thì giữ/tô gốc đen.
8. Rotation đưa ba khóa về thứ tự cấu trúc phù hợp của một 4-node, recolor khôi phục không đỏ–đỏ; chỉ đổi màu có thể không sửa được quan hệ cấu trúc/đường đi.
9. Nó là thiếu hụt một nút đen trên một nhánh (underflow/black-height deficit). Có thể mượn khóa qua cha (rotation/recolor) hoặc gộp với anh em và khóa phân cách, rồi truyền thiếu hụt lên nếu cần.
10. Vì red nodes có thể xuất hiện xen giữa các black nodes; bất biến yêu cầu cùng **số nút đen**, không phải cùng tổng số nút.
11. Red–Black chuẩn cho liên kết đỏ hai phía. LLRB yêu cầu đỏ nghiêng trái, nên 3-node thường có dạng nút đen khóa lớn với con đỏ trái khóa nhỏ; các biến thể LLRB có quy tắc 2–3 hoặc 2–3–4 riêng.
12. Mỗi thao tác điểm đi theo số tầng O(log n); inorder phải thăm tất cả n khóa nên Θ(n).

## Ghi nhớ

Một cây đỏ–đen có thể được hiểu như **cây 2–3–4 được mã hóa nhị phân**: nút đen là khóa trung tâm, một hoặc hai con đỏ được gộp vào nó. Không có con đỏ là **2-node**, một con đỏ là **3-node**, hai con đỏ là **4-node**. Các nút đỏ không tạo thêm tầng nhiều nhánh.

Bất biến **black-height bằng nhau** bảo đảm các đường từ gốc tới NIL có cùng số nút đen; sau khi gộp nút đỏ, điều đó trở thành bất biến **mọi lá 2–3–4 ở cùng độ sâu**. Quy tắc không có hai nút đỏ liên tiếp giới hạn mỗi nút đen chỉ hấp thụ tối đa hai khóa đỏ, nên mỗi nút nhiều nhánh có tối đa ba khóa.

Trong diễn giải cập nhật, **color flip** gắn với split 4-node; **rotation và recolor** khôi phục cấu trúc sau chèn hoặc mượn khóa; thiếu black-height khi xóa tương ứng underflow cần borrow/merge. Hai biểu diễn có cùng thứ tự tìm kiếm và chiều cao O(log n), nhưng khác cách lưu khóa, liên kết và metadata. Hãy luôn phân biệt Red–Black chuẩn với các biến thể LLRB khi áp dụng quy tắc cụ thể.
