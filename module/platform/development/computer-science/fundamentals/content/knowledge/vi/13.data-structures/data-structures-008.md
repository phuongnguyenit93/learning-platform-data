# Cây, cây tìm kiếm và ý nghĩa của việc giữ cây cân bằng

> **Chương:** Cấu trúc dữ liệu  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và những bài toán thực tế.

Một danh sách cho phép đọc phần tử bằng chỉ số, còn một bảng băm hỗ trợ tra cứu theo khóa. Nhưng nếu muốn **vừa tìm, vừa chèn/xóa, vừa truy vấn các khóa theo thứ tự**, một **cây tìm kiếm** là lựa chọn rất đáng tìm hiểu. Điều quan trọng là: chỉ dùng cây chưa bảo đảm tìm kiếm nhanh. Một cây có thể gần như một **đường thẳng**, khiến mỗi lần tìm tốn gần bằng duyệt toàn bộ danh sách.

Vì vậy, bài học không dừng ở cách biểu diễn nút cha–con. Ta sẽ phân biệt **cây**, **cây nhị phân**, **cây tìm kiếm nhị phân** (*binary search tree*, BST) và **cây tìm kiếm tự cân bằng**; sau đó thấy được vì sao **độ cao cây** là đại lượng quyết định thời gian tìm, chèn, xóa, cùng vai trò của **phép quay** trong việc giữ độ cao không tăng quá lớn.

Sau bài này, bạn có thể:

1. Mô tả nút, cạnh, gốc, lá, nút cha–con, anh em, tổ tiên, hậu duệ, độ sâu và độ cao.
2. Phân biệt cây tổng quát, cây nhị phân, cây tìm kiếm nhị phân và những khái niệm cân bằng thường gặp.
3. Phát biểu **bất biến thứ tự trên toàn bộ cây con**, không chỉ so sánh với hai nút con trực tiếp.
4. Truy vết và giải thích thuật toán tìm, chèn, xóa trong BST, kể cả ba trường hợp xóa.
5. Phân tích độ phức tạp theo **độ cao \(h\)**; chứng minh vì sao cây lệch có thể làm thao tác tốn \(\Theta(n)\).
6. Giải thích cách **quay trái/quay phải** giữ nguyên thứ tự khóa, và ý tưởng cơ bản của AVL, Red–Black.
7. So sánh BST với mảng đã sắp xếp, bảng băm, heap và B-tree theo từng yêu cầu thực tế.
8. Liên hệ với chỉ mục cơ sở dữ liệu, truy vấn khoảng, cấu trúc dữ liệu trong bộ nhớ và hạn chế khi chạy đồng thời.

## 1. Cây là mô hình dữ liệu phân cấp

**Cây** (*tree*) là cấu trúc gồm các **nút** (*node*) nối với nhau bằng **cạnh** (*edge*) và không có chu trình. Với cây có **gốc** (*rooted tree*), mỗi nút khác gốc có đúng **một cha**, và từ gốc có đúng một đường đi đến mỗi nút.

Ví dụ cây thư mục:

~~~text
project/                       ← gốc
├── src/                       ← nút trong
│   ├── main.py                ← lá
│   └── utils.py               ← lá
├── tests/                     ← nút trong
│   └── test_main.py           ← lá
└── README.md                  ← lá
~~~

Trong ví dụ, `src/` và `tests/` là **con** của `project/`; `main.py` có **cha** là `src/`; `README.md` không có con nên là **lá**. Phân cấp thư mục minh họa quan hệ cha–con, dù một hệ thống tệp thực tế còn có symbolic link và những cơ chế khác không nhất thiết tạo một cây thuần túy.

### 1.1. Thuật ngữ

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Nút** (*node*) | Một đơn vị dữ liệu trong cây |
| **Cạnh** (*edge*) | Liên kết giữa hai nút cha–con |
| **Gốc** (*root*) | Nút không có cha trong cây có gốc |
| **Cha/con** (*parent/child*) | Quan hệ trực tiếp giữa hai nút |
| **Anh em** (*siblings*) | Các nút có cùng cha |
| **Lá** (*leaf*) | Nút không có con |
| **Nút trong** (*internal node*) | Nút có ít nhất một con |
| **Tổ tiên/hậu duệ** | Quan hệ trên đường đi hướng gốc–lá |
| **Cây con** (*subtree*) | Một nút cùng mọi hậu duệ của nó |
| **Rừng** (*forest*) | Tập hợp các cây rời nhau |

Một cây không rỗng có \(n\) nút thì có đúng **\(n-1\) cạnh**. Lý do: trừ nút gốc, mỗi nút có đúng một cạnh nối với cha; không đếm trùng những cạnh này.

### 1.2. Độ sâu và độ cao: phải nêu quy ước

Trong bài này, ta **đếm theo số cạnh**:

- **Độ sâu** (*depth*) của nút \(u\): số cạnh từ gốc tới \(u\). Gốc có độ sâu **0**.
- **Độ cao** (*height*) của nút \(u\): số cạnh trên đường dài nhất từ \(u\) xuống một lá. Lá có độ cao **0**.
- **Độ cao của cây**: độ cao nút gốc; quy ước cây rỗng có độ cao **−1**.

~~~text
             8             ← độ sâu 0, độ cao 2
            / \
           4  12           ← độ sâu 1
          / \   \
         2   6  14         ← độ sâu 2, các nút lá
~~~

Theo quy ước này, cây trên có **6 nút**, **5 cạnh**, **độ cao 2**. Nếu tài liệu khác định nghĩa độ cao là **số nút** trên đường dài nhất thì cây này có “độ cao 3”. Hai quy ước khác nhau một đơn vị; khi chứng minh hoặc viết code cần dùng nhất quán.

### 1.3. Nút chứa dữ liệu gì?

Một nút có thể chứa **khóa**, **giá trị đi kèm**, thông tin cha/con và metadata:

~~~text
Node:
    key
    value
    children
    metadata
~~~

Khóa được dùng để so sánh; giá trị có thể là số lượng hàng, hồ sơ, tham chiếu bản ghi hay tài nguyên khác. Metadata có thể lưu **độ cao**, **màu nút**, **kích thước cây con** hoặc chỉ dẫn phục vụ thuật toán. Cấu trúc dữ liệu là sự kết hợp giữa **thông tin lưu trong nút** và **bất biến về cách các nút liên hệ**.

## 2. Cây tổng quát và cây nhị phân

**Cây tổng quát** cho phép một nút có số con tùy ý. **Cây nhị phân** (*binary tree*) giới hạn mỗi nút có tối đa **hai con**, được phân biệt rõ **con trái** và **con phải**.

~~~text
Cây tổng quát:                   Cây nhị phân:

      A                                8
   /  |  \                           /   \
  B   C   D                         4     12
 / \     / \                       / \      \
E   F   G   H                     2   6      14
~~~

Điều kiện “mỗi nút có nhiều nhất hai con” **chưa nói gì về thứ tự các khóa**. Một cây nhị phân có thể chứa khóa bất kỳ mà vẫn đúng định nghĩa cây nhị phân. Chỉ khi thêm **quy tắc tìm kiếm** ta mới có BST.

### 2.1. Một số kiểu hình dạng cây nhị phân

| Khái niệm | Đặc điểm | Không nên nhầm với |
|---|---|---|
| **Full/strict binary tree** | Mỗi nút có **0 hoặc 2 con** | Không bắt buộc các lá cùng độ sâu |
| **Perfect binary tree** | Mọi nút trong có 2 con; mọi lá cùng độ sâu | Mạnh hơn điều kiện full |
| **Complete binary tree** | Mọi tầng trừ có thể tầng cuối đều đầy; tầng cuối lấp từ trái sang phải | Cách bố trí điển hình của binary heap |
| **Cây lệch** (*skewed*) | Các nút tạo gần như một chuỗi chỉ có một nhánh tiếp tục | Có độ cao gần \(n-1\) |
| **Cây cân bằng** (*balanced tree*) | Độ cao được kiểm soát theo một quy tắc cân bằng | Không có một định nghĩa duy nhất cho mọi loại cây |

**Lưu ý:** một **binary heap** thường là cây nhị phân **complete** và tuân thủ quy tắc cha–con theo giá trị lớn nhất/nhỏ nhất. Nhưng heap **không phải BST**: con trái và con phải của heap không bắt buộc phân chia thành toàn bộ khóa nhỏ hơn và lớn hơn cha.

### 2.2. Một cây đầy đủ hoàn hảo có bao nhiêu nút?

Nếu cây nhị phân **perfect** có độ cao \(h\ge0\), mỗi tầng \(d\) chứa \(2^d\) nút:

\[
n=1+2+4+\cdots+2^h=2^{h+1}-1.
\]

Suy ra:

\[
h=\log_2(n+1)-1.
\]

Đây là trường hợp **hình dạng lý tưởng**. Cây nhị phân tùy ý không có nghĩa luôn có số nút như vậy ở mọi tầng.

## 3. BST là cây nhị phân có bất biến thứ tự

**Cây tìm kiếm nhị phân** (*binary search tree*, BST) sử dụng một thứ tự so sánh trên khóa. Trong bài này ta chọn **các khóa nguyên phân biệt**, với bất biến:

\[
\boxed{
\begin{aligned}
&\forall x\in Left(u):\ key(x)<key(u),\\
&\forall y\in Right(u):\ key(y)>key(u),
\end{aligned}
}
\]

và **hai cây con** cũng phải là BST theo chính quy tắc ấy. `Left(u)` và `Right(u)` ở đây là **toàn bộ các nút thuộc cây con trái/phải** của u, không chỉ con trực tiếp.

~~~text
               8
             /   \
            4     12
           / \    / \
          2   6  10 14
~~~

Đây là BST hợp lệ. Tại nút 8, mọi khóa bên trái thuộc \(\{2,4,6\}\) đều nhỏ hơn 8; mọi khóa bên phải thuộc \(\{10,12,14\}\) đều lớn hơn 8. Tương tự ở nút 4, 12 và các nút còn lại.

### 3.1. Bất biến cần đúng **trên toàn bộ cây con**

~~~text
               8
              / \
             4  12
              \
              10     ← SAI: 10 nằm trong cây con trái của 8
~~~

Nút 10 lớn hơn cha trực tiếp 4, nhưng nó vẫn thuộc **cây con trái của 8**, nên vi phạm điều kiện phải nhỏ hơn 8. Chỉ kiểm tra `node.left.key < node.key < node.right.key` ở từng nút là **không đủ** để xác nhận một BST hợp lệ.

Ta có thể nhìn bất biến bằng **khoảng khóa**:

- Gốc 8 có miền \((-\infty,+\infty)\).
- Cây con trái của 8 có miền \((-\infty,8)\); cây con phải \((8,+\infty)\).
- Trong cây con trái, con phải của 4 phải nằm trong **\((4,8)\)**, nên 10 không hợp lệ.

Lập luận này sẽ giúp thiết kế hàm kiểm tra BST chính xác hơn.

### 3.2. Khóa trùng xử lý thế nào?

Có nhiều chính sách hợp lệ:

1. **Không cho khóa trùng:** nếu chèn khóa đã có, bỏ qua hoặc cập nhật giá trị.
2. **Lưu một bộ đếm/danh sách giá trị** tại nút có khóa tương ứng.
3. **Cho khóa trùng vào một phía cố định** theo một quy tắc rõ ràng, đồng thời bảo đảm các thao tác và phép quay không phá quy tắc đó.
4. **Dùng khóa ghép duy nhất**, ví dụ `(price, product_id)`.

Trong các ví dụ BST và AVL dưới đây, ta chọn **khóa nguyên phân biệt, chèn trùng thì bỏ qua**. Điều này giúp dùng bất đẳng thức nghiêm ngặt `<` và `>` ở mọi nút. Nếu cần lưu nhiều bản ghi cùng một giá, nên dùng **khóa ghép** hoặc **tập giá trị tại một khóa**, không lặng lẽ thay đổi định nghĩa BST.

### 3.3. Quy tắc thứ tự phải nhất quán

BST yêu cầu phép so sánh cho một thứ tự phù hợp trên các khóa được chấp nhận. Ví dụ với số thực chứa giá trị **NaN**, so sánh `<`, `>` và `==` không hoạt động như thứ tự toàn phần thông thường. Nếu đưa NaN vào một BST dùng ba phép so sánh ấy mà không có chính sách riêng, nhánh tìm/chèn có thể sai.

Khóa cũng cần **ổn định** khi nằm trong cây. Nếu sửa trực tiếp khóa 4 thành 40 mà không tháo/chèn lại nút, bất biến thứ tự có thể bị phá.

## 4. Duyệt cây: preorder, inorder, postorder và theo tầng

Đối với cây:

~~~text
           8
         /   \
        4    12
       / \   / \
      2   6 10 14
~~~

Ta có các thứ tự duyệt phổ biến:

| Cách duyệt | Quy tắc | Kết quả |
|---|---|---|
| **Preorder** | Nút → trái → phải | 8, 4, 2, 6, 12, 10, 14 |
| **Inorder** | Trái → nút → phải | 2, 4, 6, 8, 10, 12, 14 |
| **Postorder** | Trái → phải → nút | 2, 6, 4, 10, 14, 12, 8 |
| **Level-order** (BFS) | Theo tầng, từ trái sang phải | 8, 4, 12, 2, 6, 10, 14 |

**Tính chất đặc biệt của BST:** duyệt **inorder** trả các khóa theo thứ tự **tăng dần** nếu các khóa phân biệt và bất biến nghiêm ngặt được giữ. Với cây nhị phân bất kỳ, inorder **không nhất thiết** tạo dãy tăng.

### 4.1. Khi nào dùng cách duyệt nào?

- **Inorder:** lấy các khóa đã sắp xếp, quét các phần tử theo khoảng.
- **Preorder:** ghi lại cấu trúc khi dùng biểu diễn thích hợp, xử lý nút cha trước các nút con.
- **Postorder:** giải phóng/đánh giá cây từ con lên cha, tính độ cao cây con, phân tích biểu thức.
- **Level-order:** xử lý theo khoảng cách tới gốc, dùng hàng đợi để đi từng tầng.

Không có một thứ tự duyệt tốt nhất cho mọi bài toán. Cần chọn theo yêu cầu kết quả.

### 4.2. Độ phức tạp của duyệt cây

Nếu duyệt mọi nút một lần và công việc tại mỗi nút là \(O(1)\), thời gian là **\(\Theta(n)\)**, bất kể cây cân bằng hay lệch. Độ cao ảnh hưởng **bộ nhớ ngăn xếp** khi duyệt đệ quy: có thể là \(O(h+1)\). Duyệt theo tầng dùng hàng đợi, có thể giữ tới **độ rộng lớn nhất của một tầng** là \(O(w)\), với \(w\le n\).

Việc làm cây cân bằng **không biến thao tác phải thăm đủ n nút thành \(O(\log n)\)**. Nó chỉ giảm số nút cần đi qua đối với những thao tác **không phải duyệt toàn bộ**.

## 5. Tìm kiếm trong BST: chọn một nhánh ở mỗi bước

Muốn tìm khóa 10 trong cây:

~~~text
           8
         /   \
        4    12
            /  \
          10    14
~~~

Ta so sánh:

1. \(10>8\): bỏ qua **toàn bộ cây con trái** của 8, đi phải.
2. \(10<12\): bỏ qua **toàn bộ cây con phải** của 12, đi trái.
3. \(10=10\): tìm thấy.

Chỉ phải ghé ba nút 8, 12, 10. Nếu không tìm thấy, cuối cùng ta gặp một liên kết con rỗng và kết luận khóa không có trong cây, **với giả định BST vẫn đúng**.

### 5.1. Một cài đặt BST tối giản bằng Python 3

~~~python
from __future__ import annotations
from dataclasses import dataclass


@dataclass
class Node:
    key: int
    left: Node | None = None
    right: Node | None = None


def search(root: Node | None, key: int) -> Node | None:
    current = root
    while current is not None:
        if key == current.key:
            return current
        if key < current.key:
            current = current.left
        else:
            current = current.right
    return None
~~~

**Tiền điều kiện:** cây không có chu trình, tuân thủ bất biến BST với các khóa `int` phân biệt, khóa không bị sửa bên ngoài trong lúc tìm và `key` có kiểu so sánh phù hợp. Đoạn mã chỉ minh họa thuật toán, chưa kiểm tra đầu vào hay thao tác đồng thời.

### 5.2. Tại sao tìm kiếm đúng?

Giả sử nút hiện tại có khóa \(r\).

- Nếu \(key=r\), nút chính là kết quả.
- Nếu \(key<r\), mọi khóa bên phải đều lớn hơn r, nên không thể bằng key; chỉ cần xét cây con trái.
- Nếu \(key>r\), mọi khóa bên trái đều nhỏ hơn r; chỉ cần xét cây con phải.

Mỗi lần chọn một nhánh, ta **loại đúng vùng không thể có đáp án**. Khi gặp `None`, không còn ứng viên. Thuật toán không bao giờ cần quay lên để duyệt nhánh đã bị loại.

### 5.3. Chi phí tìm kiếm phụ thuộc độ cao

Với cây cao \(h\), một đường từ gốc đến lá có nhiều nhất \(h+1\) nút. Tìm kiếm chỉ đi theo **một đường**:

\[
\boxed{T_{\text{search}}(n)=O(h+1)}
\]

trong mô hình mỗi phép so sánh và truy cập liên kết là hằng số.

- Cây có độ cao \(O(\log n)\): tìm kiếm trường hợp xấu nhất \(O(\log n)\).
- Cây lệch có độ cao \(n-1\): tìm kiếm có thể tốn **\(\Theta(n)\)**.

Đây là lý do câu “BST có tìm kiếm \(O(\log n)\)” **chỉ đúng khi có giả định bổ sung về hình dạng/độ cao**, không đúng với mọi BST.

## 6. Chèn trong BST và sự phụ thuộc vào thứ tự đầu vào

Để chèn khóa mới, ta đi từ gốc theo quy tắc so sánh của BST đến một vị trí con rỗng, rồi gắn nút mới ở đó. Nếu khóa đã tồn tại, theo quy ước bài này **không tạo nút trùng**.

~~~python
def insert(root: Node | None, key: int) -> Node:
    if root is None:
        return Node(key)

    current = root
    while True:
        if key == current.key:
            return root  # Bỏ qua khóa trùng.
        if key < current.key:
            if current.left is None:
                current.left = Node(key)
                return root
            current = current.left
        else:
            if current.right is None:
                current.right = Node(key)
                return root
            current = current.right


root = None
for key in [8, 4, 12, 2, 6, 10, 14]:
    root = insert(root, key)

assert search(root, 10).key == 10
assert search(root, 99) is None
~~~

Các hàm ở đây dùng định nghĩa `Node` và `search` trong mục 5. Mục đích là thể hiện bất biến và bước xử lý; không phải một API sản phẩm đã hoàn thiện xác thực kiểu, khóa trùng hoặc thread-safety.

### 6.1. Bất biến được duy trì thế nào?

Tại mỗi nút được duyệt, phép so sánh chọn đúng cây con có thể chứa `key`. Khi gặp liên kết rỗng, mọi ràng buộc từ các tổ tiên đã giới hạn vị trí phù hợp cho khóa mới. Gắn khóa vào đó không phá thứ tự ở các cây con khác.

Vì chỉ đi một đường và thêm một nút ở cuối, chèn dùng **\(O(h+1)\)** thời gian, không tính các công việc bổ sung của cây tự cân bằng.

### 6.2. Cùng tập khóa, thứ tự chèn khác nhau

**Chèn theo thứ tự tăng dần:** `1, 2, 3, 4, 5, 6, 7`.

~~~text
1
 \
  2
   \
    3
     \
      4
       \
        5
         \
          6
           \
            7
~~~

Cây vẫn là **BST hợp lệ**, nhưng có độ cao **6** với 7 nút, gần như danh sách liên kết. Nếu tiếp tục chèn n khóa tăng dần, độ cao đạt **\(n-1\)**.

**Chèn theo thứ tự:** `4, 2, 6, 1, 3, 5, 7`.

~~~text
        4
      /   \
     2     6
    / \   / \
   1   3 5   7
~~~

Cây cũng chứa đúng 7 khóa nhưng chỉ có độ cao **2**.

**Bài học:** `insert` vào BST thông thường không tự bảo đảm cân bằng. Hình dạng cây phụ thuộc **lịch sử chèn, xóa và quy tắc xử lý khóa**.

### 6.3. Không dựa vào may mắn của thứ tự đầu vào

Nếu đầu vào thường được sắp xếp sẵn, dùng BST không cân bằng có thể liên tục tạo cây lệch. Chèn theo thứ tự ngẫu nhiên đôi khi cho **độ cao kỳ vọng** thấp hơn trong mô hình đầu vào ngẫu nhiên thích hợp, nhưng đó **không phải bảo đảm worst-case**. Đối với hệ thống cần độ trễ ổn định, ta có thể cần cấu trúc **tự cân bằng**.

## 7. Xóa trong BST: ba trường hợp và phần tử thế mạng

Xóa phải vừa loại khóa cần xóa, vừa **giữ bất biến thứ tự** của cây. Có ba trường hợp:

| Trường hợp | Xử lý | Lý do đúng |
|---|---|---|
| **Nút lá** | Bỏ nút, thay liên kết từ cha bằng rỗng | Không có cây con cần giữ |
| **Nút có một con** | Cho cha trỏ trực tiếp đến con duy nhất | Cây con ấy đã nằm đúng miền khóa |
| **Nút có hai con** | Thay khóa bằng **kế tiếp inorder** (nhỏ nhất ở cây con phải), rồi xóa nút kế tiếp khỏi cây con phải | Khóa thế mạng nằm giữa toàn bộ khóa còn lại của cây con trái/phải |

Ví dụ:

~~~text
Trước khi xóa khóa 8:

           8
         /   \
        4    12
       / \   / \
      2   6 10 14

Sau khi dùng successor = 10 thế mạng:

          10
         /   \
        4    12
       / \     \
      2   6    14
~~~

**Kế tiếp inorder** (*inorder successor*) là khóa nhỏ nhất **lớn hơn khóa cần xóa** trong cấu trúc BST với khóa phân biệt. Khi xóa nút có hai con, nó có thể lấy từ **nút nhỏ nhất của cây con phải**. Nút nhỏ nhất trong cây con phải **không có con trái**, nên việc gỡ nó trở về trường hợp nút có không quá một con.

### 7.1. Cài đặt đệ quy cho cây chỉ lưu khóa

~~~python
def delete(root: Node | None, key: int) -> Node | None:
    if root is None:
        return None

    if key < root.key:
        root.left = delete(root.left, key)
    elif key > root.key:
        root.right = delete(root.right, key)
    else:
        # Đã tìm thấy nút cần xóa.
        if root.left is None:
            return root.right
        if root.right is None:
            return root.left

        # Có hai con: lấy khóa nhỏ nhất của cây con phải.
        successor = root.right
        while successor.left is not None:
            successor = successor.left
        root.key = successor.key
        root.right = delete(root.right, successor.key)

    return root


root = delete(root, 8)
assert search(root, 8) is None
assert search(root, 10) is not None
~~~

Phải **gán lại gốc** bằng kết quả của `delete`, vì gốc có thể thay đổi khi xóa nút gốc chỉ có một con hoặc cây trở thành rỗng.

**Giới hạn:** ví dụ chỉ lưu khóa. Nếu nút lưu `(key,value)`, khi dùng successor phải chuyển **cả bản ghi hoặc cả khóa và giá trị** theo quy ước, không được đổi mỗi khóa rồi giữ giá trị cũ. Nếu phần mềm khác giữ tham chiếu trực tiếp đến một đối tượng nút, việc đổi `root.key` cũng có thể gây vấn đề về định danh và quyền sở hữu; API cần quy định rõ.

### 7.2. Chi phí xóa và độ sâu đệ quy

Tìm nút cần xóa, đi đến successor nếu cần, rồi cập nhật liên kết đều thực hiện trên **một vài đường** có chiều dài không vượt quá tỷ lệ với độ cao cây. Vì vậy xóa có thời gian **\(O(h+1)\)**.

Bản đệ quy dùng ngăn xếp lời gọi **\(O(h+1)\)**. Trên cây lệch rất sâu, Python có thể đạt giới hạn đệ quy; điều này khác với độ phức tạp toán học của thao tác. Một cài đặt lặp hoặc cây tự cân bằng có thể phù hợp hơn cho dữ liệu lớn.

## 8. Độ cao quyết định chi phí truy cập của cây tìm kiếm

Với **n nút** và độ cao **h cạnh**, ta có hai tình huống đối lập:

~~~text
Cân đối về độ cao:              Lệch thành chuỗi:

         4                          1
       /   \                         \
      2     6                         2
     / \   / \                         \
    1   3 5   7                         3
                                         \
                                          4
                                           \
                                            ...
~~~

Trong cây nhị phân, một đường tìm kiếm theo BST dài tối đa \(h+1\) nút. So sánh công việc:

| Thao tác | BST bất kỳ | Nếu \(h=O(\log n)\) | Nếu \(h=n-1\) |
|---|---|---|---|
| Tìm khóa | \(O(h+1)\) | \(O(\log(n+1))\) | Có thể \(\Theta(n)\) |
| Chèn một khóa | \(O(h+1)\) | \(O(\log(n+1))\) | Có thể \(\Theta(n)\) |
| Xóa một khóa | \(O(h+1)\) | \(O(\log(n+1))\) | Có thể \(\Theta(n)\) |
| Lấy min/max | \(O(h+1)\) | \(O(\log(n+1))\) | Có thể \(\Theta(n)\) |
| Duyệt hết n nút | \(\Theta(n)\) | \(\Theta(n)\) | \(\Theta(n)\) |

Với \(n\ge1\), chặn \(O(\log(n+1))\) thường được viết gọn thành \(O(\log n)\) khi xét tiệm cận. Nếu muốn chặn **toàn bộ chi phí, kể cả khởi tạo và xử lý cây rỗng \(n=0\)**, có thể viết \(O(1+\log(n+1))\) để không vô tình dùng \(\log1=0\) làm cận cho công việc hằng số. Với tìm kiếm trên cây rỗng, ta trả ngay mà không so sánh nút nào.

### 8.1. Vì sao muốn độ cao logarit?

Một cây nhị phân có độ cao h chứa **không quá**

\[
1+2+\cdots+2^h=2^{h+1}-1
\]

nút. Từ \(n\le2^{h+1}-1\) suy ra:

\[
\boxed{h\ge\lceil\log_2(n+1)\rceil-1.}
\]

Đây là **cận dưới** cho độ cao: không cây nhị phân nào chứa n nút lại có thể thấp hơn mức này. Để tìm kiếm luôn nhanh, ta muốn độ cao **gần cận dưới logarit**, thay vì cao tuyến tính.

**Chú ý chiều bất đẳng thức:** giới hạn tối đa số nút theo h **không chứng minh mọi BST có \(h=O(\log n)\)**. Nó chỉ chứng minh cây thấp nhất cần tối thiểu khoảng logarit tầng. Muốn có cận trên cho h phải thêm **quy tắc cân bằng**.

### 8.2. Không phải mọi nút đều mất đúng h+1 bước

Nếu khóa nằm ở gốc, tìm chỉ cần một phép so sánh ngay cả trên cây cao. Công thức \(O(h+1)\) là **chặn trên**, và trường hợp xấu có thể phải đi tới đáy. Khi nói “tra cứu \(O(\log n)\) bảo đảm” cần dựa trên **cận trên độ cao** của cấu trúc, không khẳng định mọi lần tìm đều dùng đúng logarit lần so sánh.

## 9. “Cân bằng” nghĩa là bảo đảm gì?

Trong ngôn ngữ thường ngày, “cây cân bằng” có thể hiểu là hai bên nhìn tương đối đều. Trong thuật toán cần **định nghĩa có thể kiểm tra**.

Một khái niệm thường dùng:

> Một họ cây tìm kiếm có bảo đảm **chiều cao \(h=O(\log n)\)** cho mọi trạng thái hợp lệ có thể cung cấp các thao tác đi theo đường gốc–lá với cận xấu nhất \(O(\log n)\).

Nhưng có nhiều cách duy trì tính chất ấy, và **không nhất thiết cây nào cũng phải có đúng bằng nhau số nút ở trái và phải**.

### 9.1. Hai loại cân bằng phổ biến

- **AVL tree:** tại **mỗi nút**, độ cao cây con trái và phải chỉ chênh nhau tối đa **1**. Cân bằng khá chặt.
- **Red–Black tree:** dùng **màu đỏ/đen** và những ràng buộc dọc đường gốc–lá; độ cao được chặn bởi một hằng số nhân logarit số nút, nhưng không yêu cầu hai độ cao con chênh nhau tối đa 1 tại mọi nút.

Từ đây ta sẽ tìm hiểu **phép quay** — thao tác sắp xếp lại liên kết giữa các nút mà không làm sai thứ tự BST.

## 10. Phép quay trái và quay phải: đổi hình dạng, giữ thứ tự

**Quay cây** (*tree rotation*) thay đổi một số liên kết cha–con cục bộ để tái cấu trúc cây. Khi thực hiện đúng, nó **không làm thay đổi tập khóa** và **không phá thứ tự của BST**.

### 10.1. Quay trái tại nút x

Giả sử `y` là con phải của `x`, các chữ `A`, `B`, `C` ký hiệu **cây con**, không phải từng nút:

~~~text
TRƯỚC:                           SAU quay trái tại x:

       x                                   y
      / \                                 / \
     A   y                               x   C
        / \                             / \
       B   C                           A   B
~~~

Theo bất biến BST, tất cả khóa thỏa:

\[
key(A)<key(x)<key(B)<key(y)<key(C),
\]

trong đó ký hiệu so sánh giữa một cây con và khóa có nghĩa là **mọi** khóa thuộc cây con ấy đều thỏa quan hệ tương ứng; cây con có thể rỗng. Sau phép quay, trật tự từ trái qua phải vẫn là:

~~~text
A, x, B, y, C
~~~

Vì vậy **duyệt inorder trước và sau quay cho cùng dãy khóa**, dù độ cao của các nhánh có thể thay đổi.

Quay trái cần thực hiện các bước:

1. Cho x giữ lại cây con B làm con phải.
2. Cho y nhận x làm con trái.
3. Gắn y thay x ở vị trí gốc của cây con đang quay.

### 10.2. Quay phải tại nút y

Quay phải là phép đối xứng:

~~~text
TRƯỚC:                           SAU quay phải tại y:

       y                                   x
      / \                                 / \
     x   C                               A   y
    / \                                     / \
   A   B                                   B   C
~~~

Điều kiện cần: y có **con trái x**. Sau quay phải, tất cả cây con vẫn ở miền khóa hợp lệ. Nếu cây chỉ lưu `key`, phép quay không cần đổi khóa giữa các đối tượng nút; nó **đổi liên kết**, qua đó có thể giữ được định danh nút.

### 10.3. Quay trái/quay phải chỉ cần số thao tác hằng số

Trong mô hình liên kết con và con trỏ, một phép quay đơn chỉ sửa một số hữu hạn liên kết nên tốn **\(O(1)\)** thời gian. Nếu mỗi nút lưu **độ cao** hoặc **số nút của cây con**, phải cập nhật metadata của các nút bị ảnh hưởng để giữ bất biến bổ sung; việc cập nhật cục bộ ấy cũng là \(O(1)\) khi đã biết metadata của các cây con.

**Không nên nhầm:** phép quay **giữ bất biến thứ tự BST**, nhưng một phép quay riêng lẻ **không tự bảo đảm toàn cây cân bằng**. Thuật toán AVL hoặc Red–Black còn phải quyết định **khi nào** quay, **quay ở đâu** và có cần **cập nhật màu/độ cao** không.

### 10.4. Ví dụ quay phải để sửa cây lệch về trái

Chèn lần lượt 30, 20, 10 vào một BST:

~~~text
    30                20
   /      quay phải  /  \
  20        ───────→ 10   30
 /
10
~~~

Ba khóa vẫn là **10, 20, 30** theo inorder. Độ cao của cây giảm từ **2** xuống **1**, giúp giảm số so sánh ở nhánh sâu nhất.

## 11. AVL: cân bằng bằng chênh lệch độ cao

**AVL tree** là một loại BST tự cân bằng. Với mỗi nút \(u\), đặt:

\[
BF(u)=height(left(u))-height(right(u)),
\]

gọi là **hệ số cân bằng** (*balance factor*).

Trong AVL:

\[
\boxed{BF(u)\in\{-1,0,1\}\quad\text{với mọi nút }u.}
\]

Ta dùng quy ước cây con rỗng cao −1, nút lá cao 0. Ví dụ:

~~~text
        20               h(trái)=1, h(phải)=1 → BF=0
       /  \
     10    30
    /        \
   5          40
~~~

Tại gốc 20, hai cây con cao bằng nhau. Ở nút 10, cây con trái có một lá cao 0, cây con phải rỗng cao −1 nên BF=1. Ở nút 30, BF=−1. Toàn cây thỏa quy tắc AVL.

### 11.1. Khi chèn làm một nút mất cân bằng

Sau khi chèn một khóa, độ cao của vài tổ tiên có thể tăng. Nếu một nút xuất hiện \(|BF|=2\), ta cần sửa bằng **một hoặc hai phép quay**:

| Trường hợp | Dấu hiệu mất cân bằng do chèn | Cách sửa cơ bản |
|---|---|---|
| **LL** (*left-left*) | Cây con trái cao; khóa mới thuộc nhánh trái của con trái | Quay phải tại nút mất cân bằng |
| **RR** (*right-right*) | Cây con phải cao; khóa mới thuộc nhánh phải của con phải | Quay trái tại nút mất cân bằng |
| **LR** (*left-right*) | Cây con trái cao; khóa mới thuộc nhánh phải của con trái | Quay trái tại con trái, rồi quay phải |
| **RL** (*right-left*) | Cây con phải cao; khóa mới thuộc nhánh trái của con phải | Quay phải tại con phải, rồi quay trái |

Tên LL, RR, LR, RL mô tả đường đi theo **các con** từ nút mất cân bằng đến vị trí chèn, không phải thứ tự của các phép quay.

### 11.2. Trường hợp LR

Chèn 30, 10, 20:

~~~text
Trước:                Quay trái tại 10:       Quay phải tại 30:

    30                     30                      20
   /                      /                        /  \
  10                     20                       10  30
    \                   /
     20                10
~~~

Chỉ quay phải tại 30 ngay từ đầu sẽ chưa tạo cấu trúc phù hợp; cần **quay kép**. Trường hợp RL là hình đối xứng.

### 11.3. Tại sao AVL có độ cao O(log n)?

Gọi \(N(h)\) là **số nút ít nhất** của một cây AVL có độ cao h, theo quy ước số cạnh. Để đạt độ cao h mà có ít nút nhất, một cây con có độ cao \(h-1\) và cây còn lại thấp nhất được phép là \(h-2\). Vì thế:

\[
\begin{aligned}
N(-1)&=0,\qquad N(0)=1,\\
N(h)&=1+N(h-1)+N(h-2)\quad(h\ge1).
\end{aligned}
\]

Đây là một dạng truy hồi kiểu Fibonacci. Dãy bắt đầu:

| h | −1 | 0 | 1 | 2 | 3 | 4 |
|---:|---:|---:|---:|---:|---:|---:|
| \(N(h)\) | 0 | 1 | 2 | 4 | 7 | 12 |

Số nút tối thiểu tăng **theo hàm mũ của h**, nên khi một AVL thực tế có n nút, độ cao h không thể lớn hơn một hằng số nhân \(\log(n+1)\). Tóm lại:

\[
\boxed{h_{\text{AVL}}=O(\log(n+1)).}
\]

Do vậy, tìm kiếm, chèn và xóa trên AVL có độ phức tạp thời gian **\(O(\log(n+1))\)** trong mô hình so sánh khóa chi phí hằng số. Phép quay là phần nhỏ của tổng chi phí: ta vẫn phải đi theo đường tìm kiếm và cập nhật metadata trên các nút bị ảnh hưởng.

### 11.4. Bất biến kép của AVL

Một cây AVL phải thỏa **đồng thời**:

1. **Bất biến BST:** mọi khóa cây con trái nhỏ hơn nút, mọi khóa cây con phải lớn hơn nút.
2. **Bất biến độ cao:** tại mọi nút, \(|BF|\le1\), và trường `height` nếu được lưu phải bằng độ cao thật của cây con.

Một cây đã cân đối nhưng đặt sai khóa không phải AVL hợp lệ. Ngược lại, cây BST giữ đúng thứ tự nhưng \(|BF|=4\) ở một nút cũng không phải AVL.

## 12. Cài đặt minh họa chèn AVL bằng Python

Đoạn dưới là **một ví dụ độc lập** cho thao tác chèn AVL, tách khỏi lớp `Node` ở mục 5. Mỗi nút ghi độ cao để có thể tính hệ số cân bằng trong \(O(1)\).

~~~python
from __future__ import annotations
from dataclasses import dataclass


@dataclass
class AVLNode:
    key: int
    left: AVLNode | None = None
    right: AVLNode | None = None
    height: int = 0


def height(node: AVLNode | None) -> int:
    return -1 if node is None else node.height


def refresh_height(node: AVLNode) -> None:
    node.height = 1 + max(height(node.left), height(node.right))


def balance_factor(node: AVLNode) -> int:
    return height(node.left) - height(node.right)


def rotate_right(y: AVLNode) -> AVLNode:
    x = y.left
    if x is None:
        raise ValueError("right rotation requires a left child")
    middle = x.right

    x.right = y
    y.left = middle

    refresh_height(y)  # Cập nhật nút xuống thấp trước.
    refresh_height(x)
    return x


def rotate_left(x: AVLNode) -> AVLNode:
    y = x.right
    if y is None:
        raise ValueError("left rotation requires a right child")
    middle = y.left

    y.left = x
    x.right = middle

    refresh_height(x)
    refresh_height(y)
    return y


def avl_insert(root: AVLNode | None, key: int) -> AVLNode:
    if root is None:
        return AVLNode(key)

    if key < root.key:
        root.left = avl_insert(root.left, key)
    elif key > root.key:
        root.right = avl_insert(root.right, key)
    else:
        return root  # Theo hợp đồng: bỏ qua khóa trùng.

    refresh_height(root)
    bf = balance_factor(root)

    if bf > 1:
        # Chèn vào vùng trái; root.left chắc chắn tồn tại.
        if root.left is not None and key > root.left.key:
            root.left = rotate_left(root.left)  # LR
        return rotate_right(root)               # LL hoặc bước 2 của LR

    if bf < -1:
        # Chèn vào vùng phải; root.right chắc chắn tồn tại.
        if root.right is not None and key < root.right.key:
            root.right = rotate_right(root.right)  # RL
        return rotate_left(root)                   # RR hoặc bước 2 của RL

    return root


root = None
for value in [30, 10, 20]:
    root = avl_insert(root, value)

assert root is not None
assert root.key == 20
assert root.left is not None and root.left.key == 10
assert root.right is not None and root.right.key == 30
assert root.height == 1
~~~

Mã minh họa dùng **số nguyên phân biệt** và giả định không có luồng khác sửa cấu trúc trong lúc chèn. Nó không có lớp bao gói xác thực đầu vào, không hiện thực xóa AVL, không phải một thư viện có khả năng chịu lỗi đầy đủ. Theo quy định biên soạn bài này, các lệnh `assert` là **ví dụ kiểm tra dự kiến**, không phải báo cáo đã chạy chương trình.

### 12.1. Đường đi khi chèn AVL

Đầu tiên, hàm `avl_insert` chèn như BST. Khi lời gọi đệ quy quay lui, nó:

1. Cập nhật độ cao từ hai con.
2. Tính hệ số `bf`.
3. Nếu `bf` nằm trong \(\{-1,0,1\}\), trả cây con hiện tại.
4. Nếu lệch trái quá mức, quyết định **LL hay LR** rồi quay.
5. Nếu lệch phải quá mức, quyết định **RR hay RL** rồi quay.
6. Trả **gốc mới của cây con**, để cha gắn lại vào đúng liên kết.

Ví dụ `30,10,20` là trường hợp LR và tạo gốc 20. Việc `return root` đúng ở từng mức là thiết yếu, vì quay có thể đổi **nút gốc của cây con**, kể cả **gốc toàn cây**.

### 12.2. Chứng minh bất biến của phép chèn AVL

Lập luận theo quy nạp trên đường quay lui:

- **Cơ sở:** tạo một nút mới có hai con rỗng, độ cao 0 và BF=0, nên là một AVL hợp lệ.
- **Duy trì thứ tự:** nhánh đệ quy chọn trái/phải theo so sánh khóa; các phép quay bảo toàn trật tự inorder.
- **Duy trì độ cao:** sau mỗi thay đổi liên kết, cập nhật `height` từ độ cao hai con; sau phép quay cập nhật nút **xuống dưới** trước.
- **Sửa lệch:** các trường hợp LL/RR/LR/RL phát sinh do **chèn một khóa** được sửa bằng phép quay tương ứng.
- **Kết thúc:** đệ quy đi vào một cây con nhỏ hơn ở mỗi bước, nên chạm liên kết rỗng trong số bước hữu hạn.

Với tiền điều kiện cây AVL hợp lệ, các bước này giữ cả bất biến BST và AVL trong hoạt động chèn. **Xóa AVL** cũng cần phục hồi cân bằng nhưng có thể yêu cầu xem xét nhiều tổ tiên trên đường quay lui; không thể chỉ sao chép tùy tiện xử lý chèn rồi xem như đã có xóa đúng.

## 13. Red–Black tree: cân bằng bằng màu và độ cao đen

**Red–Black tree** là một họ BST tự cân bằng khác. Mỗi nút được gán **đỏ** hoặc **đen**. Với cách phát biểu chuẩn, các liên kết con rỗng được xem như **lá NIL đen** trong mô hình để nêu các bất biến:

1. Mỗi nút có màu **đỏ hoặc đen**.
2. **Gốc đen** khi cây không rỗng.
3. Mọi lá NIL được xem là **đen**.
4. Nút đỏ không có con đỏ (không có **hai nút đỏ liền nhau** trên một đường).
5. Mọi đường từ một nút đến các lá NIL hậu duệ của nó có **cùng số nút đen** khi đếm theo cùng quy ước.

Những bất biến này hạn chế độ cao ngay cả khi hai cây con không có độ cao sát nhau như AVL.

### 13.1. Vì sao Red–Black vẫn có độ cao logarit?

Do không có hai nút đỏ liên tiếp, giữa các nút đen trên đường gốc–lá chỉ có thể chen tối đa một nút đỏ. Đồng thời, ràng buộc số nút đen trên các đường khiến một cây con có chiều cao đen lớn phải chứa đủ nhiều nút.

Kết quả chuẩn với n nút dữ liệu (không tính NIL) là:

\[
\boxed{h\le2\log_2(n+1)}
\]

theo quy ước độ cao tính bằng **số cạnh** (có thể làm tròn về số nguyên khi dùng). Do đó tìm/chèn/xóa đều có chặn trường hợp xấu nhất **\(O(\log(n+1))\)** trong mô hình thao tác cơ bản hằng số.

### 13.2. Phục hồi bất biến sau cập nhật

Chèn Red–Black trước hết đặt nút vào vị trí phù hợp theo BST, rồi sửa **màu và liên kết** nếu cần. Tùy màu nút cha và nút “chú” (*uncle*), thuật toán có thể:

- **Đổi màu** một số nút.
- **Quay trái hoặc quay phải** một vài nút.
- Tiếp tục xử lý lên tổ tiên khi sự thay đổi màu lan lên.

Xóa Red–Black có cơ chế khôi phục bất biến phức tạp hơn, đặc biệt khi xóa một nút đen. Vì vậy một cài đặt sản xuất nên dùng thư viện được kiểm thử kỹ hoặc triển khai theo một thuật toán chuẩn có đầy đủ trường hợp, không nên ghép vài phép quay tự phát rồi coi là đã cân bằng.

### 13.3. AVL so với Red–Black

| Đặc điểm | AVL | Red–Black |
|---|---|---|
| Bất biến cân bằng | Chênh lệch độ cao hai con tối đa 1 tại mọi nút | Ràng buộc màu và số nút đen trên đường |
| Mức kiểm soát hình dạng | Chặt hơn về chiều cao | Linh hoạt hơn |
| Độ cao trường hợp xấu nhất | \(O(\log n)\) | \(O(\log n)\) |
| Metadata | Thường lưu độ cao hoặc balance factor | Thường lưu màu |
| Chèn/xóa | Phải cập nhật độ cao và cân bằng; xóa có thể phục hồi tại nhiều nút | Phải xử lý màu và quay theo quy tắc |
| Lựa chọn thực tế | Có thể phù hợp khi ưu tiên độ sâu tìm kiếm thấp | Có thể phù hợp khi cân bằng giữa truy cập và cập nhật |

Không thể kết luận AVL **luôn nhanh hơn** Red–Black hoặc ngược lại trong mọi chương trình. Chi phí thực tế còn chịu ảnh hưởng cấu trúc nút, bộ nhớ đệm, đặc điểm tải đọc/ghi và chất lượng triển khai.

## 14. Cây cân bằng và cây complete không phải một

Trong lập trình, nhiều cấu trúc đều được gọi là “cây cân bằng” nhưng có những bất biến rất khác:

| Cấu trúc | Bất biến chính | Tìm khóa bất kỳ | Tác vụ nổi bật |
|---|---|---|---|
| **BST thường** | Thứ tự trái nhỏ hơn, phải lớn hơn | \(O(h+1)\), có thể \(O(n)\) | Tập khóa có thứ tự khi cấu trúc phù hợp |
| **AVL/Red–Black** | Bất biến BST + kiểm soát chiều cao | Worst-case \(O(\log n)\) | Tra cứu và cập nhật có thứ tự |
| **Binary heap** | Cây complete + quan hệ cha–con theo min/max | Không có bảo đảm tra cứu khóa tùy ý \(O(\log n)\) | Xem/lấy min hoặc max ưu tiên |
| **B-tree/B+ tree** | Nút đa nhánh + ràng buộc khóa + cân bằng mức lá | \(O(\log_B n)\) mức nút theo mô hình đơn giản | Chỉ mục trên trang lưu trữ, quét khoảng |
| **Trie** | Khóa được phân nhánh theo ký hiệu/prefix | Phụ thuộc độ dài khóa | Tra cứu tiền tố/chữ cái/bit |

**Ví dụ heap:** trong min-heap, cha không lớn hơn các con. Nhưng con phải có thể chứa khóa nhỏ hơn rất nhiều khóa trong cây con trái. Vì vậy không được áp dụng thuật toán tìm BST “nếu nhỏ hơn thì đi trái, lớn hơn thì đi phải” trên heap.

**Ví dụ trie:** một trie có thể có nhiều nhánh ký tự tại mỗi nút, không dùng quy tắc so sánh toàn bộ khóa của BST. Độ sâu của trie thường liên hệ với **độ dài khóa**, không trực tiếp với \(\log n\).

## 15. B-tree và B+ tree: giảm số lần truy cập trang dữ liệu

Cây nhị phân có nhiều nút và mỗi nút chỉ chứa một khóa, nên đường tìm có thể cần nhiều lần đi qua nút. Trong bộ nhớ ngoài, một lần đọc trang đĩa hoặc trang CSDL thường đắt hơn việc so sánh thêm vài khóa đã nằm trong RAM.

**B-tree** tổ chức các nút có thể chứa **nhiều khóa đã sắp xếp** và nhiều con. Một nút có k khóa thường phân chia miền khóa thành **k+1 khoảng** cho các cây con; quy tắc cụ thể còn phụ thuộc bậc của B-tree. Các nút được quản lý để mọi lá nằm **cùng độ sâu**, và cây có số nhánh lớn.

~~~text
          [20 | 50]               ← một nút chứa hai khóa
        /     |      \
   <20      20..50     >50
  [4|9]    [27|38]   [60|75|90]
~~~

Sơ đồ chỉ minh họa **phân khoảng**, không biểu diễn trọn mọi ràng buộc tối thiểu/tối đa số khóa trong một cấu hình B-tree cụ thể.

### 15.1. Vì sao số nhánh lớn hữu ích?

Nếu một nút có thể phân nhánh tới cỡ \(B\) cây con, đường từ gốc đến lá có số **mức nút** tăng cỡ \(O(\log_B(n+1))\), với giả định các nút được sử dụng theo quy tắc B-tree phù hợp.

Chọn kích thước nút gần với **kích thước trang** có thể giúp một lần đọc I/O mang về nhiều khóa; vì thế số lần truy cập trang có thể thấp hơn so với cây mỗi nút chỉ lưu một khóa.

Tuy nhiên:

- Trong mỗi nút còn cần tìm khoảng khóa phù hợp, có thể bằng tìm tuyến tính hoặc nhị phân.
- Khi chèn/xóa, nút có thể **tách**, **mượn** hoặc **gộp** khóa để duy trì ràng buộc.
- Chi phí thật phụ thuộc cache, hệ lưu trữ và thiết kế chỉ mục.

### 15.2. B+ tree và truy vấn khoảng

Trong biến thể **B+ tree** thường gặp, các bản ghi hoặc tham chiếu dữ liệu được tổ chức ở **các nút lá**, còn các nút trong chủ yếu chứa khóa dẫn đường; các lá thường được nối để thuận tiện **quét tuần tự theo thứ tự khóa**.

Đây là lý do những cơ sở dữ liệu dùng họ B-tree/B+ tree cho **chỉ mục có thứ tự** và truy vấn:

~~~sql
SELECT *
FROM products
WHERE price_cents BETWEEN 10000 AND 20000
ORDER BY price_cents;
~~~

Nhưng không nên khẳng định mọi hệ quản trị dùng một dạng B+ tree giống hệt nhau, hoặc rằng cứ có index thì câu truy vấn trên luôn nhanh: bộ tối ưu truy vấn còn xét **độ chọn lọc**, phân bố dữ liệu, khóa ghép, chi phí đọc bảng và những ràng buộc thực thi khác.

## 16. Xây dựng cây cân đối từ danh sách đã sắp xếp

Nếu có **dãy khóa đã sắp xếp tăng nghiêm ngặt** và chỉ cần xây một BST ban đầu, ta có thể chọn **phần tử giữa làm gốc**, rồi xây cây con trái/phải đệ quy.

Ví dụ dãy `[1,2,3,4,5,6,7]`:

~~~text
Dãy: [1, 2, 3, 4, 5, 6, 7]
                |
           lấy giữa: 4
                |
                v
             4
           /   \
      [1,2,3]  [5,6,7]
         |         |
         v         v
         2         6
        / \       / \
       1   3     5   7
~~~

### 16.1. Mã Python minh họa

~~~python
def balanced_from_sorted(keys: list[int]) -> Node | None:
    """Tiền điều kiện: keys tăng nghiêm ngặt, không bị sửa lúc xây."""
    def build(lo: int, hi: int) -> Node | None:
        if lo >= hi:
            return None
        mid = lo + (hi - lo) // 2
        node = Node(keys[mid])
        node.left = build(lo, mid)
        node.right = build(mid + 1, hi)
        return node

    return build(0, len(keys))


root = balanced_from_sorted([1, 2, 3, 4, 5, 6, 7])
assert root is not None and root.key == 4
~~~

Hàm dùng lại lớp `Node` ở mục 5; nó không kiểm tra xem `keys` đã sắp xếp tăng nghiêm ngặt hay chưa. Nếu đầu vào không thỏa tiền điều kiện, hàm vẫn có thể tạo ra một **cây nhị phân**, nhưng không có bảo đảm BST đúng.

### 16.2. Chi phí và giới hạn

Mỗi khóa tạo đúng **một nút**, nên số nút được tạo là n; chi phí thời gian **\(\Theta(n)\)** trong mô hình tạo nút hằng số, bộ nhớ cho nút **\(\Theta(n)\)**, thêm ngăn xếp đệ quy **\(O(\log(n+1))\)** vì chia đôi gần đều.

Khi có thêm thao tác **chèn/xóa động**, cây xây cân đối ban đầu có thể dần lệch. Vì vậy “xây một lần từ dãy đã sắp xếp” **không thay thế** cơ chế tự cân bằng nếu trạng thái thường xuyên cập nhật.

Nếu cây hiện hữu có nút chứa giá trị, con trỏ từ thành phần khác, metadata hoặc khóa ghép, dựng lại các nút mới có thể làm thay đổi **định danh nút và tham chiếu**; cần thiết kế quá trình thay thế cấu trúc một cách an toàn.

## 17. Kiểm tra bất biến BST và bất biến AVL

Một cấu trúc cây có thể trông hợp lý trong hình vẽ nhưng chứa nút nằm sai miền khóa hoặc metadata độ cao sai. Ta có thể viết hàm kiểm tra **bằng ranh giới khóa truyền từ tổ tiên**.

### 17.1. Kiểm tra BST bằng khoảng cho phép

~~~python
def is_bst(root: Node | None) -> bool:
    def valid(node: Node | None, low: int | None, high: int | None):
        if node is None:
            return True
        if low is not None and node.key <= low:
            return False
        if high is not None and node.key >= high:
            return False
        return (
            valid(node.left, low, node.key)
            and valid(node.right, node.key, high)
        )

    return valid(root, None, None)
~~~

Với khóa nguyên phân biệt, `low` và `high` là **cận nghiêm ngặt**. Mỗi nút được kiểm tra xem có nằm **trong miền do toàn bộ tổ tiên áp đặt** hay không. Vì vậy, hàm bắt được lỗi đặt 10 vào cây con trái của 8 trong ví dụ ở mục 3.

Nếu cấu trúc được bảo đảm không có chu trình và không có nút dùng chung trái quy ước, hàm đi qua tối đa n nút: thời gian **\(O(n)\)**, ngăn xếp \(O(h+1)\). Nó **không phải bộ kiểm tra tổng quát cho đồ thị nút tùy ý**; nếu có chu trình, hàm đệ quy có thể lặp hoặc tràn ngăn xếp.

### 17.2. Kiểm tra độ cao trong AVL

Để kiểm tra AVL, cần đồng thời xác nhận:

1. Cây thỏa BST.
2. Ở mỗi nút, độ cao hai con chênh nhau không quá 1.
3. Metadata `node.height` đúng với độ cao tính từ các con.

~~~python
def verify_avl(root: AVLNode | None) -> bool:
    def check(node, low, high):
        if node is None:
            return True, -1
        if (low is not None and node.key <= low) or (
            high is not None and node.key >= high
        ):
            return False, -1

        left_ok, left_height = check(node.left, low, node.key)
        right_ok, right_height = check(node.right, node.key, high)
        expected_height = 1 + max(left_height, right_height)
        ok = (
            left_ok
            and right_ok
            and abs(left_height - right_height) <= 1
            and node.height == expected_height
        )
        return ok, expected_height

    return check(root, None, None)[0]


root = None
for value in [30, 10, 20, 5, 15, 25, 35]:
    root = avl_insert(root, value)
assert verify_avl(root)
~~~

Đoạn này dùng `AVLNode` và `avl_insert` ở mục 12, giả định dữ liệu là cây hợp lệ về liên kết (không có chu trình hay chia sẻ nút trái quy ước). Chi phí kiểm tra là **\(O(n)\)** thời gian và **\(O(h+1)\)** ngăn xếp; một bộ kiểm tra mạnh hơn còn phải kiểm tra tính duy nhất của **định danh nút** và tính hợp lệ kiểu dữ liệu nếu đầu vào không tin cậy.

### 17.3. Vì sao không kiểm tra độ cao chỉ ở gốc?

Hai cây con của gốc có thể cao gần bằng nhau trong khi một nút **sâu hơn** có hai nhánh lệch nghiêm trọng. Bất biến AVL là **điều kiện tại mọi nút**, nên chỉ nhìn hiệu số ở gốc là không đủ.

Tương tự, chỉ duyệt inorder rồi kiểm tra khóa tăng có thể cho thấy tính thứ tự của BST trong một cây nhị phân hữu hạn hợp lệ, nhưng **không chứng minh** metadata độ cao hoặc cân bằng AVL đúng.

## 18. So sánh các lựa chọn lưu tập khóa

Một cấu trúc dữ liệu nên được chọn dựa trên **thao tác được dùng thường xuyên**, **yêu cầu có thứ tự hay không** và **ràng buộc môi trường**.

| Cấu trúc | Tìm khóa | Chèn/xóa | Duyệt theo thứ tự | Lưu ý |
|---|---|---|---|---|
| **Mảng chưa sắp xếp** | \(O(n)\) tìm tuyến tính | Thêm cuối có thể \(O(1)\) trung bình dàn trải nếu đủ dung lượng; xóa vị trí bất kỳ thường \(O(n)\) để dồn | Cần sắp xếp trước | Truy cập chỉ số thuận tiện, bộ nhớ liên tiếp |
| **Mảng đã sắp xếp** | \(O(\log n)\) bằng tìm nhị phân | \(O(n)\) worst-case do dời phần tử | Thuận tiện, liên tiếp | Cache-friendly, hiệu quả cho dữ liệu ít đổi |
| **Bảng băm** | Kỳ vọng \(O(1)\) trong điều kiện hàm băm/phân phối phù hợp | Kỳ vọng \(O(1)\) | Không mặc nhiên theo thứ tự khóa | Không tối ưu cho truy vấn khoảng/sorted order |
| **BST không cân bằng** | \(O(h+1)\), worst-case \(O(n)\) | \(O(h+1)\) | Inorder có thứ tự | Nhạy với lịch sử thao tác |
| **AVL/Red–Black** | Worst-case \(O(\log(n+1))\) | Worst-case \(O(\log(n+1))\) | Inorder có thứ tự | Cần metadata và tái cân bằng |
| **Binary heap** | Không bảo đảm tốt cho khóa tùy ý | Chèn và lấy min/max \(O(\log n)\) | Không có inorder sắp xếp theo khóa | Phù hợp hàng đợi ưu tiên |
| **B-tree/B+ tree** | Chiều cao theo số mức nút logarit với nhánh lớn | Có cơ chế tách/gộp | Quét theo thứ tự hiệu quả trong thiết kế phù hợp | Hữu ích với dữ liệu theo trang/đĩa |

Các con số trong bảng giả định thao tác so sánh, gán và truy cập phù hợp với mô hình cơ bản. Với phần tử là chuỗi dài hoặc so sánh khóa phức tạp, chi phí của từng phép so sánh phải được nhân thêm vào tổng.

### 18.1. Khi nào cây tìm kiếm cân bằng thật sự có lợi?

Giả sử ứng dụng quản lý hàng chục nghìn mã sản phẩm và thường xuyên:

- Tra cứu một mã cụ thể.
- Chèn mã mới, xóa mã ngừng kinh doanh.
- Lấy các mã trong khoảng `A100` đến `A900`.
- Duyệt theo thứ tự tăng dần.

Cây tìm kiếm cân bằng có thể hỗ trợ cả bốn nhóm thao tác trong một cấu trúc, vì nó **duy trì thứ tự khi cập nhật**.

Nếu ứng dụng chỉ cần tra cứu khóa chính theo giá trị, không yêu cầu thứ tự và có thể sử dụng hàm băm phù hợp, **bảng băm** có thể đơn giản và nhanh hơn trong thực tế.

Nếu dữ liệu gần như **không đổi**, **mảng đã sắp xếp** kết hợp tìm nhị phân có thể rất hiệu quả nhờ bộ nhớ liên tiếp và chi phí vận hành thấp, dù cập nhật giữa mảng tốn công.

### 18.2. Truy vấn khoảng trên BST cân bằng

Muốn liệt kê mọi khóa trong khoảng \([L,R]\), không cần duyệt các cây con chắc chắn nằm ngoài khoảng:

~~~python
def range_query(root: Node | None, low: int, high: int) -> list[int]:
    result = []

    def visit(node: Node | None):
        if node is None:
            return
        if node.key > low:
            visit(node.left)
        if low <= node.key <= high:
            result.append(node.key)
        if node.key < high:
            visit(node.right)

    visit(root)
    return result


root = balanced_from_sorted([1, 2, 3, 4, 5, 6, 7])
assert range_query(root, 3, 5) == [3, 4, 5]
~~~

Hàm minh họa giả định **BST có khóa nguyên phân biệt**. Khi cây cao h và có k khóa được trả về, trên BST cân bằng, một cách thực hiện duyệt có cắt tỉa có thể đạt **\(O(h+k)\)** thời gian, không tính chi phí lưu từng giá trị ngoài hằng số; do \(h=O(\log(n+1))\), ta được \(O(\log(n+1)+k)\).

**Đừng hứa \(O(\log n)\) cho việc trả k kết quả:** riêng thao tác ghi k phần tử vào đầu ra đã cần \(\Omega(k)\) công việc.

## 19. Bất biến và chứng minh tính đúng của các thao tác trên cây

Khi thiết kế cấu trúc dữ liệu, ta không chỉ hỏi “đoạn mã chạy được không”, mà hỏi **mọi thao tác có duy trì tính chất làm cho cấu trúc có ý nghĩa không?**

Với BST khóa phân biệt, bất biến:

\[
I(T):\quad
\forall u\in T,\
\bigl(\forall x\in Left(u):key(x)<key(u)\bigr)
\land
\bigl(\forall y\in Right(u):key(y)>key(u)\bigr).
\]

Kèm theo đó là bất biến **cấu trúc cây**: có một gốc, mỗi nút khác gốc có một cha và không có chu trình.

### 19.1. Chứng minh tìm kiếm bằng tập ứng viên

Ở đầu mỗi bước tìm, giả sử **nếu khóa cần tìm còn tồn tại trong vùng chưa loại thì nó phải nằm trong cây con của nút hiện tại**.

- Nếu bằng khóa nút: tìm thấy.
- Nếu nhỏ hơn: mọi khóa của cây con phải và chính nút hiện tại không thể là đáp án. Ta thu hẹp còn cây con trái.
- Nếu lớn hơn: làm đối xứng, thu hẹp còn cây con phải.

Bất biến “đáp án, nếu có, còn ở vùng chưa loại” được duy trì. Mỗi bước đi xuống một tầng, nên cuối cùng tìm thấy khóa hoặc gặp cây rỗng và kết luận không có.

### 19.2. Chứng minh chèn bảo toàn thứ tự

Một phép chèn vào BST thông thường:

1. Bắt đầu với cây thỏa bất biến.
2. Đi trái/phải dựa vào so sánh, qua đó giữ các **giới hạn khóa từ tổ tiên**.
3. Chỉ tạo nút ở một **liên kết con rỗng** nằm trong miền khóa đúng.
4. Không thay đổi liên kết của các cây con khác.

Do đó các quan hệ thứ tự cũ vẫn đúng; khóa mới đúng với mọi giới hạn trên đường từ gốc xuống. Phần này chứng minh **đúng BST**, chưa chứng minh **đúng AVL** vì chiều cao có thể tăng làm phá điều kiện cân bằng.

### 19.3. Chứng minh xóa bảo toàn thứ tự

- Xóa lá không đưa khóa mới vào bất kỳ cây con nào.
- Xóa nút một con chỉ **nối cây con hợp lệ** vào đúng miền khóa của tổ tiên.
- Xóa nút hai con bằng **successor** giữ các khóa nhỏ hơn successor ở bên trái, các khóa lớn hơn successor ở bên phải; sau đó phải **gỡ bản sao nút successor** khỏi vị trí cũ để không để khóa trùng.

Điều kiện quan trọng là phải xem **khóa và dữ liệu đi kèm** như một đơn vị nhất quán nếu một nút lưu cả `key` lẫn `value`.

### 19.4. Bất biến phép quay và cân bằng

Phép quay được chứng minh đúng BST bằng thứ tự:

\[
A < x < B < y < C.
\]

Cấu trúc sau quay vẫn đặt các cây con trong cùng miền khóa. Nhưng AVL còn phải kiểm tra chênh lệch độ cao, Red–Black còn phải kiểm tra màu và độ cao đen. **Giữ thứ tự không đủ để kết luận đã giữ cân bằng.**

### 19.5. Tính dừng của thuật toán đệ quy trên cây

Trong các phép duyệt, kiểm tra BST và thao tác đệ quy, mỗi lời gọi con đi vào **một cây con thật sự nhỏ hơn**, với giả định cấu trúc hữu hạn và không có chu trình. Số nút hoặc chiều cao cây con có thể dùng làm **đại lượng tiến triển**, nên cuối cùng gặp `None` hoặc trường hợp cơ sở.

Nếu do lỗi liên kết một nút trỏ ngược về tổ tiên, giả định “cấu trúc là cây” không còn đúng; lập luận về tính dừng và độ phức tạp có thể không áp dụng.

## 20. Duyệt inorder bằng vòng lặp và ngăn xếp

Các ví dụ `delete`, `balanced_from_sorted` và `is_bst` ở trên dùng đệ quy. Đệ quy giúp mã gần định nghĩa cây nhưng tiêu thụ **ngăn xếp lời gọi**. Có thể duyệt inorder bằng **ngăn xếp tự quản lý**:

~~~python
def inorder_iterative(root: Node | None) -> list[int]:
    result = []
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        result.append(current.key)
        current = current.right

    return result


root = balanced_from_sorted([1, 2, 3, 4, 5, 6, 7])
assert inorder_iterative(root) == [1, 2, 3, 4, 5, 6, 7]
~~~

Giải thích:

1. Đi dọc nhánh trái và **đẩy các nút lên stack**.
2. Khi không còn con trái, lấy nút gần nhất khỏi stack, ghi khóa của nó.
3. Chuyển sang cây con phải, rồi lặp lại việc đi hết nhánh trái.

Mỗi nút được **đẩy và lấy khỏi stack đúng một lần**, nên thời gian **\(\Theta(n)\)**. Ngăn xếp tự quản lý có kích thước **\(O(h+1)\)**, với h là độ cao cây. Một cây lệch vẫn có thể khiến stack lớn, nhưng vòng lặp này không phụ thuộc giới hạn **độ sâu đệ quy Python**.

### 20.1. Duyệt theo tầng bằng hàng đợi

~~~python
from collections import deque


def level_order(root: Node | None) -> list[int]:
    if root is None:
        return []

    result = []
    queue = deque([root])
    while queue:
        node = queue.popleft()
        result.append(node.key)
        if node.left is not None:
            queue.append(node.left)
        if node.right is not None:
            queue.append(node.right)
    return result


root = balanced_from_sorted([1, 2, 3, 4, 5, 6, 7])
assert level_order(root) == [4, 2, 6, 1, 3, 5, 7]
~~~

Mỗi nút vào và ra hàng đợi một lần, cho thời gian \(\Theta(n)\). Dung lượng hàng đợi liên hệ với **độ rộng các tầng**, worst-case \(O(n)\), ví dụ một cây gần hoàn hảo có rất nhiều lá ở tầng cuối.

## 21. Tình huống thực tế: chỉ mục giá sản phẩm có thứ tự

Giả sử một ứng dụng bán hàng phải hỗ trợ:

- Thêm sản phẩm mới với `product_id` duy nhất.
- Tra cứu sản phẩm theo ID.
- Lọc sản phẩm có giá trong khoảng \([L,R]\).
- Hiển thị sản phẩm tăng dần theo giá.

Nếu chỉ lưu sản phẩm trong một bảng băm theo ID, tra ID rất thuận tiện nhưng **truy vấn khoảng giá** không tự nhiên. Có thể bổ sung một chỉ mục có thứ tự theo **khóa ghép**:

~~~text
(price_cents, product_id) → product record
~~~

**Tại sao cần khóa ghép?** Nhiều sản phẩm có thể có cùng giá. Nếu dùng quy ước BST “khóa phân biệt” mà khóa chỉ là giá, một sản phẩm mới cùng giá có thể bị coi là trùng và bỏ qua. Ghép ID vào khóa tạo thứ tự rõ ràng:

~~~text
(10000, 11) < (10000, 25) < (15000, 7)
~~~

### 21.1. Cập nhật giá sản phẩm

Nếu giá của sản phẩm 25 thay đổi từ 10000 thành 20000:

1. **Gỡ chỉ mục cũ** có khóa `(10000,25)`.
2. **Chèn chỉ mục mới** `(20000,25)`.
3. Bảo đảm phần dữ liệu chính và chỉ mục không bị lệch sau giao dịch hoặc thao tác cập nhật hợp lệ.

Chỉ sửa `price_cents` trong một nút **tại vị trí cũ** có thể phá bất biến tìm kiếm. Ngay cả khi nút vẫn chứa đúng dữ liệu sản phẩm, đường đi theo so sánh giá sẽ dẫn tới chỗ không còn phù hợp.

### 21.2. Cấu trúc dữ liệu không tự giải quyết đồng thời

Hai luồng cùng chèn hoặc xóa nút có thể sửa các liên kết cha–con xen kẽ, làm mất cập nhật hoặc tạo cấu trúc không còn là cây. Thuật toán AVL một luồng **không tự trở thành thread-safe** chỉ vì có bất biến cân bằng.

Để dùng trong hệ đa luồng, cần chính sách khóa, cấu trúc dữ liệu đồng thời hoặc phiên bản dữ liệu phù hợp. Trong CSDL, các cơ chế quản lý index và giao dịch còn xử lý nhiều vấn đề về khóa, trang, ghi log và phục hồi.

### 21.3. Cây là cấu trúc dữ liệu; chỉ mục là một hợp đồng toàn hệ thống

Một **chỉ mục** phải giữ quan hệ giữa khóa và bản ghi:

\[
\text{index}[key]\longrightarrow\text{bản ghi đúng của key}.
\]

Một BST được chứng minh đúng về **thứ tự** vẫn có thể là chỉ mục **sai** nếu giá trị gắn với khóa đã cũ, bản ghi bị xóa nhưng chỉ mục chưa cập nhật hoặc khóa ghép không phản ánh quy tắc nghiệp vụ.

Vì vậy, khi chọn cấu trúc cây trong sản phẩm cần xem cả **tính đúng đắn cục bộ của cấu trúc** và **tính nhất quán của dữ liệu mà nó lập chỉ mục**.

## 22. Những sai lầm thường gặp khi học cây tìm kiếm

| Nhầm lẫn | Phân tích đúng | Cách khắc phục |
|---|---|---|
| “Mọi cây nhị phân đều tìm kiếm nhị phân được.” | Cây nhị phân chỉ giới hạn số con, chưa có bất biến thứ tự | Kiểm tra toàn bộ cây con theo khóa |
| “Chỉ cần con trái nhỏ hơn cha, con phải lớn hơn cha.” | Một hậu duệ có thể vi phạm miền từ tổ tiên | Dùng các cận `low/high` |
| “BST luôn tìm kiếm \(O(\log n)\).” | BST lệch có thể cao \(n-1\) | Dùng AVL/Red–Black hoặc bảo đảm hình dạng |
| “Cây có hai nhánh ở gốc là cân bằng.” | Nút sâu hơn vẫn có thể lệch nghiêm trọng | Kiểm tra bất biến tại **mọi nút** |
| “Quay cây là đổi chỗ các khóa.” | Phép quay chuẩn đổi **liên kết cây**, giữ inorder | Vẽ các cây con A, B, C khi quay |
| “Một phép quay luôn đủ.” | LR/RL cần quay kép; các cấu trúc còn yêu cầu cập nhật metadata | Phân biệt bốn trường hợp AVL |
| “Quay đúng BST thì đã đúng AVL.” | Cần giữ thêm chênh lệch độ cao và metadata | Kiểm tra cả hai bất biến |
| “BST có thể lấy mọi khóa trùng mà không cần quy ước.” | Quan hệ so sánh và cách lưu trùng phải nhất quán | Dùng bộ đếm, danh sách giá trị hoặc khóa ghép |
| “Xóa nút hai con chỉ cần gán khóa successor.” | Phải xóa **nút successor cũ**, xử lý cả giá trị đi kèm | Theo dõi khóa và bản ghi |
| “Không cần nhận lại gốc sau chèn/xóa/quay.” | Gốc cây con có thể đổi | Gán `root = ...` |
| “Duyệt inorder luôn \(O(\log n)\) với cây cân bằng.” | Duyệt toàn bộ n nút phải tốn \(\Theta(n)\) | Phân biệt thao tác điểm và thao tác toàn bộ |
| “Heap là BST vì cũng là cây nhị phân.” | Heap dùng quan hệ cha–con khác với quy tắc phân khoảng | Chọn đúng cấu trúc theo thao tác |
| “Sắp xếp rồi chèn lần lượt sẽ cho cây cân bằng.” | Chèn tăng dần vào BST thường tạo chuỗi | Xây từ trung vị hoặc dùng self-balancing |
| “Cache và ngôn ngữ không ảnh hưởng thời gian.” | Độ phức tạp mô hình không bằng thời gian đồng hồ | Đo thực nghiệm và xem chi phí bộ nhớ |
| “Cây đúng trong một luồng thì đúng với mọi cập nhật đồng thời.” | Race condition có thể phá liên kết và metadata | Thiết kế đồng bộ/giao dịch |

### 22.1. Những trường hợp biên nên thử

**Cây rỗng:** tìm trả không thấy; duyệt trả danh sách rỗng; chèn tạo gốc.

**Một nút:** độ cao bằng 0; xóa khóa duy nhất đưa cây về rỗng.

**Khóa trùng:** không tạo thêm nút theo hợp đồng bài này.

**Thứ tự chèn tăng/giảm:** dễ làm BST thường lệch hoàn toàn.

**Xóa gốc:** có thể đổi nút gốc, nhất là khi gốc có một con.

**Xóa nút hai con:** cần successor và xóa vị trí cũ.

**Khóa ngoài khoảng:** tìm kiếm phải dừng ở `None` mà không duyệt toàn bộ cây.

**Cây rất sâu:** cài đặt đệ quy có thể chạm giới hạn stack.

**Metadata sai:** cây BST vẫn có thể trả đúng khóa nhưng AVL mất bảo đảm nếu độ cao lưu không khớp với cây thật.

## 23. Bài tập vận dụng

Hãy tự trả lời trước khi xem phần đáp án. Khi tính độ cao, dùng quy ước **số cạnh**, cây rỗng cao −1.

**Bài 1 — Thuật ngữ và cấu trúc.** Cây có gốc A, hai con B/C; B có một con D; C có hai con E/F. Có bao nhiêu nút, bao nhiêu cạnh, lá nào, độ sâu D là bao nhiêu và độ cao toàn cây là bao nhiêu?

**Bài 2 — Cây nhị phân và BST.** Mỗi nút có không quá hai con. Điều này đã đủ để gọi cấu trúc là BST chưa? Viết điều kiện bổ sung cho cây dùng các khóa phân biệt.

**Bài 3 — Bất biến toàn cây con.** Xét cây có gốc 10, con trái 5 và con phải của 5 là 12. Hai nút 5, 12 có quan hệ đúng với cha trực tiếp chưa? Toàn cây có là BST không?

**Bài 4 — Duyệt cây.** Với BST có gốc 8, con trái 4, con phải 12; 4 có con 2/6, 12 có con 10/14. Viết kết quả preorder, inorder, postorder, level-order.

**Bài 5 — Tìm kiếm.** Tìm khóa 10 trong BST của Bài 4. Ghi các nút được so sánh theo thứ tự. Nếu tìm 11, thuật toán đi tới đâu rồi kết luận không thấy?

**Bài 6 — Chèn tăng dần.** Chèn các khóa 1,2,3,4,5,6 vào BST rỗng thông thường. Vẽ hình dạng và tính độ cao. Trong trường hợp xấu, tìm một khóa có thể cần bao nhiêu lần so sánh?

**Bài 7 — Chèn cân đối ban đầu.** Chèn thứ tự 4,2,6,1,3,5,7 vào BST rỗng. Tính độ cao. Cùng tập khóa như thứ tự 1,2,3,4,5,6,7 có tạo cùng hình dạng không?

**Bài 8 — Xóa nút hai con.** Trong BST của Bài 4, xóa khóa 8 bằng successor. Khóa nào thay 8, và cần làm gì ở vị trí cũ của successor?

**Bài 9 — Cận chiều cao.** Vì sao một cây nhị phân có độ cao h chứa tối đa \(2^{h+1}-1\) nút? Một cây có n=15 nút có thể có độ cao nhỏ nhất là bao nhiêu?

**Bài 10 — Vì sao cần cân bằng?** So sánh độ cao và worst-case tìm kiếm giữa BST lệch n nút và AVL n nút (n lớn) theo Big-O.

**Bài 11 — Quay đơn.** Với x có con phải y và ba cây con A,B,C như hình ở mục 10, hãy vẽ kết quả quay trái tại x. Vì sao thứ tự inorder không đổi?

**Bài 12 — Trường hợp LL.** Chèn 30,20,10 vào AVL rỗng. Cần quay tại nút nào, quay hướng nào và gốc cuối là gì?

**Bài 13 — Trường hợp LR.** Chèn 30,10,20 vào AVL rỗng. Cần thực hiện những phép quay theo thứ tự nào?

**Bài 14 — Kiểm tra AVL.** Một nút có cây con trái cao 3, cây con phải cao 1. Nút đó có thỏa bất biến AVL không? Hệ số cân bằng là bao nhiêu?

**Bài 15 — Red–Black.** Nêu hai ràng buộc màu cần thiết của Red–Black và giải thích vì sao Red–Black không bắt buộc chênh lệch độ cao con trái/phải tối đa 1.

**Bài 16 — Range query.** Trong BST cân bằng chứa khóa `[1,2,3,4,5,6,7]`, truy vấn các khóa từ 3 đến 5 trả gì? Tại sao thời gian không thể ít hơn \(\Omega(k)\) nếu trả k khóa?

**Bài 17 — Chọn cấu trúc dữ liệu.** Với (a) chỉ lấy phần tử ưu tiên nhỏ nhất, (b) tìm theo khóa và duyệt tăng dần, (c) tìm theo ID không cần thứ tự, (d) chỉ mục trên dữ liệu theo trang, hãy đề xuất cấu trúc phù hợp cho từng trường hợp.

**Bài 18 — Khóa trùng.** Một cửa hàng có hai sản phẩm cùng giá 12000. Nếu BST không cho khóa trùng và chỉ dùng giá làm khóa, rủi ro gì xảy ra? Nêu một cách thiết kế khóa khác.

**Bài 19 — Sửa khóa tại chỗ.** Trong cây chỉ mục theo giá, một sản phẩm đổi giá từ 12000 thành 20000. Vì sao chỉ gán lại khóa trong nút hiện có có thể làm tìm kiếm sai? Nêu cách cập nhật.

**Bài 20 — Cây từ dãy đã sắp xếp.** Cho `[1,2,3,4,5,6,7,8,9]`. Dùng phần tử giữa làm gốc, chia đệ quy theo đoạn nửa mở. Gốc là gì theo quy tắc `mid=(lo+hi)//2`? Nêu bậc thời gian xây và độ cao.

**Bài 21 — Kết hợp tính đúng và bộ nhớ.** Một bản duyệt inorder đệ quy chạy trên BST lệch một triệu nút. Về lý thuyết số nút được xử lý là bao nhiêu? Rủi ro thực thi nào có thể xuất hiện trong Python?

**Bài 22 — Đồng thời.** Hai luồng cùng chèn vào một cây AVL đang dùng chung mà không đồng bộ. Chứng minh chèn đúng trong môi trường đơn luồng có đủ để bảo đảm BST và độ cao luôn đúng không? Vì sao?

### Đáp án và lời giải

1. Có **6 nút**, **5 cạnh**. Các lá là **D, E, F**. Đường A→B→D dài 2 cạnh nên độ sâu D là **2**; đường dài nhất từ A tới lá dài 2 cạnh, do đó độ cao cây là **2**.
2. **Chưa.** Cây nhị phân chỉ quy định tối đa hai con. BST cần mọi khóa ở **toàn bộ cây con trái** nhỏ hơn khóa nút, mọi khóa ở **toàn bộ cây con phải** lớn hơn khóa nút, và cả hai cây con cũng là BST.
3. Nút 12 lớn hơn cha trực tiếp 5 nên quan hệ cục bộ ở 5 có vẻ hợp lệ. Nhưng 12 nằm trong **cây con trái của gốc 10**, nên phải nhỏ hơn 10. Cây **không phải BST**.
4. Preorder: **8,4,2,6,12,10,14**. Inorder: **2,4,6,8,10,12,14**. Postorder: **2,6,4,10,14,12,8**. Level-order: **8,4,12,2,6,10,14**.
5. Tìm 10: so sánh **8 → 12 → 10**. Tìm 11: **8 → 12 → 10**, rồi đi sang **con phải rỗng của 10** và trả không tìm thấy.
6. Cây thành chuỗi nghiêng phải `1→2→3→4→5→6`, độ cao **5**. Tìm khóa ở đáy có thể cần **6 lần so sánh nút**, tức \(\Theta(n)\) khi mở rộng ra n khóa.
7. Cây có gốc **4**, con 2/6 và lá 1/3/5/7, độ cao **2**. Cùng tập khóa nhưng chèn tăng dần tạo cây lệch, nên **không có cùng hình dạng**.
8. Successor của 8 là **10**, khóa nhỏ nhất của cây con phải. Thế khóa 10 vào vị trí gốc, đồng thời **xóa nút 10 cũ** khỏi cây con của 12 và nối lại con của nút bị xóa nếu có.
9. Tầng 0 chứa tối đa 1 nút, tầng 1 tối đa 2, tầng h tối đa \(2^h\); tổng cấp số nhân là \(2^{h+1}-1\). Với n=15, độ cao thấp nhất là **3** vì \(2^4-1=15\).
10. BST lệch có \(h=n-1\), tìm worst-case \(\Theta(n)\). AVL duy trì \(h=O(\log n)\), tìm worst-case **\(O(\log n)\)** trong mô hình so sánh hằng số. Cân bằng không làm duyệt hết n nút nhanh hơn tuyến tính.
11. Sau quay trái, y là gốc cây con, x là con trái y; x nhận A ở trái và B ở phải; C vẫn là con phải y. Inorder trước/sau đều là **A, x, B, y, C**.
12. Đây là trường hợp **LL**: quay **phải tại 30**. Gốc cuối là **20**, hai con **10** và **30**.
13. Đây là **LR**: quay **trái tại 10**, sau đó quay **phải tại 30**; gốc cuối là **20**.
14. Hệ số cân bằng \(BF=3-1=\mathbf{2}\). Vì \(|BF|>1\), nút **không thỏa AVL**.
15. Ví dụ: **nút đỏ không có con đỏ** và **mọi đường tới lá NIL có cùng số nút đen**. Ràng buộc màu kiểm soát **độ dài đường đi tổng thể**, không áp đặt hiệu độ cao hai con bằng 0 hoặc 1 ở mỗi nút.
16. Trả **[3,4,5]**, k=3. Dù tìm tới vùng chứa đáp án bằng \(O(\log n)\) trên cây cân bằng, vẫn phải **xuất ra k khóa**, nên có chặn dưới \(\Omega(k)\) theo mô hình ghi một khóa mất công việc hằng số.
17. (a) **Min-heap** hoặc cấu trúc hàng đợi ưu tiên. (b) **AVL/Red–Black** hoặc cấu trúc tập khóa có thứ tự tương tự. (c) **Bảng băm** với giả định phân phối hàm băm phù hợp. (d) **B-tree/B+ tree** hoặc họ chỉ mục thích hợp với trang lưu trữ.
18. Chèn sản phẩm thứ hai có thể bị coi là **khóa trùng** và không lưu được. Dùng khóa ghép **`(price_cents, product_id)`** hoặc lưu danh sách các sản phẩm ở mỗi nút giá.
19. Vị trí nút đang tuân thủ các giới hạn khóa từ tổ tiên. Đổi khóa tại chỗ có thể khiến nút rơi sai miền, tìm kiếm đi nhầm nhánh. Hãy **xóa khóa cũ rồi chèn khóa mới** theo hợp đồng cập nhật chỉ mục, đồng thời bảo đảm dữ liệu gốc và chỉ mục nhất quán.
20. Với `lo=0,hi=9`, `mid=4`, khóa ở chỉ số 4 là **5**, nên gốc **5**. Mỗi khóa tạo một nút: **\(\Theta(n)\)** thời gian, **\(\Theta(n)\)** bộ nhớ nút, độ cao **\(O(\log n)\)** khi chia gần đều.
21. Duyệt hết cây vẫn xử lý **n = một triệu nút**, nên số lượt có bậc **\(\Theta(n)\)**. Nhưng đệ quy trên đường sâu gần n có thể vượt **giới hạn đệ quy/stack của Python**. Dùng duyệt lặp hoặc cấu trúc cân bằng có thể tránh rủi ro tương ứng.
22. **Không.** Hai thao tác có thể đọc metadata cũ, sửa cùng liên kết hoặc thực hiện các phép quay xen kẽ; cây có thể mất nút, sai thứ tự hoặc sai độ cao. Cần thiết kế **đồng bộ hoặc cấu trúc dữ liệu đồng thời** bảo vệ bất biến dưới các lịch thực thi được cho phép.

## 24. Checklist tự đánh giá

- [ ] Tôi biết cây có gốc, cạnh, nút lá, cây con, độ sâu và độ cao là gì.
- [ ] Tôi phân biệt được cây nhị phân, BST, heap và các loại cây cân bằng.
- [ ] Tôi biết quy ước độ cao theo **số cạnh**, cây rỗng cao −1.
- [ ] Tôi có thể giải thích bất biến BST trên **mọi hậu duệ**, không chỉ nút con trực tiếp.
- [ ] Tôi hiểu và truy vết được tìm, chèn, xóa khóa trên BST.
- [ ] Tôi biết xử lý **ba trường hợp xóa** và vai trò của successor.
- [ ] Tôi đọc được thứ tự preorder, inorder, postorder và level-order.
- [ ] Tôi giải thích được vì sao inorder của BST khóa phân biệt tạo dãy tăng.
- [ ] Tôi phân tích thao tác theo độ cao \(h\) thay vì mặc định mọi BST đều có \(O(\log n)\).
- [ ] Tôi vẽ được cây lệch khi chèn khóa theo thứ tự và so sánh với cây cân đối.
- [ ] Tôi chứng minh được phép quay trái/phải giữ nguyên inorder.
- [ ] Tôi nhận ra LL, RR, LR, RL và công thức balance factor của AVL.
- [ ] Tôi hiểu vì sao bất biến AVL và Red–Black dẫn tới độ cao logarit.
- [ ] Tôi biết cân bằng phải được bảo vệ **sau mỗi cập nhật**, không chỉ lúc xây cây ban đầu.
- [ ] Tôi hiểu B-tree/B+ tree dùng nút đa nhánh để giảm số mức truy cập trang.
- [ ] Tôi biết khi nào bảng băm, mảng đã sắp xếp, heap hay BST cân bằng phù hợp hơn.
- [ ] Tôi nhận diện rủi ro khóa trùng, khóa bị sửa, metadata sai và đệ quy quá sâu.
- [ ] Tôi nhớ rằng truy vấn khoảng có chi phí phụ thuộc **số phần tử được trả về**.
- [ ] Tôi xem xét **tính nhất quán và đồng thời** khi dùng cây làm chỉ mục trong hệ thống thực.

**Điểm cốt lõi:** cây giúp biểu diễn dữ liệu phân cấp; **BST** thêm bất biến thứ tự để loại bỏ cả cây con khi tìm. Nhưng tốc độ các thao tác đi theo đường gốc–lá phụ thuộc vào **độ cao \(h\)**: cây lệch có thể làm chi phí tăng đến **\(\Theta(n)\)**. Các cây tự cân bằng như **AVL** và **Red–Black** dùng phép quay cùng những bất biến bổ sung để giữ **\(h=O(\log n)\)**, nhờ đó cung cấp tra cứu và cập nhật có thứ tự với chặn xấu nhất tốt hơn. Chọn đúng cấu trúc còn phải xét truy vấn khoảng, dữ liệu trùng, bộ nhớ, I/O, đồng thời và nhu cầu hệ thống thực tế.
