# Phân biệt cây biểu diễn dữ liệu với cây tìm kiếm và heap

Một cây thư mục, cây biểu thức, cây tìm kiếm nhị phân và heap đều có thể được vẽ bằng các nút nối với nhau. Nhưng **cùng có hình dạng cây không có nghĩa chúng hỗ trợ cùng thao tác hoặc có cùng bất biến**. Cây thư mục chủ yếu biểu diễn quan hệ cha–con; cây tìm kiếm nhị phân (*binary search tree – BST*) sắp xếp khóa theo vị trí trái/phải để tìm kiếm; heap tổ chức phần tử theo **ưu tiên giữa cha và con** để lấy phần tử nhỏ nhất hoặc lớn nhất nhanh.

Bài thuộc chương **Cây cơ bản** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, chú trọng **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Mục tiêu của bài là nhìn ra ba lớp khác nhau: **cấu trúc phân cấp để biểu diễn dữ liệu**, **cấu trúc thứ tự để tìm kiếm theo khóa**, và **cấu trúc ưu tiên để truy xuất cực trị**; từ đó chọn đúng cấu trúc cho từng bài toán.

## 1. “Cây” là hình thức tổ chức, chưa phải lời hứa về thao tác

Trong mô hình cây có gốc, ta có:

- **Nút** (*node*) chứa dữ liệu hoặc tham chiếu tới dữ liệu.
- **Gốc** (*root*) không có cha.
- **Con** (*child*) là nút nối trực tiếp bên dưới một nút.
- **Lá** (*leaf*) là nút không có con.
- **Cây con** (*subtree*) gồm một nút và toàn bộ hậu duệ của nó.

Ví dụ cây biểu diễn các thư mục:

~~~text
/
├── home
│   ├── learner
│   │   ├── notes.txt
│   │   └── projects
│   └── guest
└── system
    ├── bin
    └── config
~~~

Để biểu diễn quan hệ này, cấu trúc dữ liệu cần biết **nút nào là cha của nút nào**, và mỗi nút nằm trong nhánh nào. Ta có thể cần:

- Lấy cha trực tiếp hoặc liệt kê các con.
- Duyệt toàn bộ cây theo thứ tự trước/sau/theo mức.
- Tính độ sâu, chiều cao, kích thước cây con.
- Thêm, chuyển hoặc xóa một cây con theo quy tắc nghiệp vụ.

Không có yêu cầu nào ở đây bắt buộc các giá trị ở nhánh trái phải nhỏ hơn giá trị ở nhánh phải. **Vị trí con là quan hệ cấu trúc**, không tự mang nghĩa so sánh khóa.

### 1.1. Cây tổng quát, cây có thứ tự và cây nhị phân

Các loại cây biểu diễn dữ liệu có thể có hình dạng khác nhau:

- **Cây tổng quát** (*general tree*): một nút có thể có số con tùy ý.
- **Cây có thứ tự** (*ordered tree*): thứ tự các con có ý nghĩa; đổi vị trí hai con có thể làm thay đổi dữ liệu được biểu diễn.
- **Cây nhị phân** (*binary tree*): mỗi nút có tối đa hai vị trí con, thường gọi là trái và phải.

Một cây nhị phân **không mặc nhiên là BST**. Ví dụ:

~~~text
        10
       /  \
      90   2
~~~

Đây là một cây nhị phân hợp lệ về hình dạng, nhưng **không phải BST** theo quy ước khóa trái nhỏ hơn nút và khóa phải lớn hơn nút.

### 1.2. Hình dạng cây và ý nghĩa dữ liệu là hai quyết định riêng

Ta cần phân biệt:

1. **Topology / shape:** nút nào nối với nút nào, có bao nhiêu con, cây cân bằng hay lệch.
2. **Semantics / invariant:** dữ liệu trong nút có quy tắc gì, thứ tự con có ý nghĩa gì, thao tác nào được bảo đảm hiệu quả.

Một cây nhị phân có thể là cây biểu thức, BST hoặc heap. Cả ba có tối đa hai con, nhưng **bất biến và cách đọc dữ liệu hoàn toàn khác nhau**.

## 2. Cây biểu diễn dữ liệu: bảo toàn quan hệ phân cấp

Một cây biểu diễn dữ liệu thông thường đặt trọng tâm vào **ý nghĩa của các quan hệ cha–con**. Nó không cần duy trì thứ tự khóa toàn cục hay thứ tự ưu tiên.

### 2.1. Cây thư mục và cây tổ chức

Trong cây thư mục, **home** là cha của **learner**, **learner** là cha của **notes.txt** và **projects**. Nếu ứng dụng yêu cầu mỗi mục có đúng một thư mục cha trong quan hệ chứa trực tiếp, mỗi nút khác gốc có một cha.

Các thao tác thường gặp:

| Thao tác | Ý nghĩa | Chi phí điển hình |
| --- | --- | --- |
| **children(node)** | Liệt kê con trực tiếp | **O(d)**, với **d** là số con |
| **parent(node)** | Lấy cha trực tiếp | **O(1)** nếu lưu con trỏ cha |
| **traverse(root)** | Duyệt toàn bộ | **O(n)** |
| **subtree_size(node)** | Đếm nút trong cây con | **O(s)** nếu phải duyệt **s** nút |
| **find_by_name(name)** | Tìm theo tên trong cây tổng quát | **O(n)** nếu không có chỉ mục phụ |

Một cây thư mục có thể lưu hai file cùng tên trong hai thư mục khác nhau. Tên file **không nhất thiết duy nhất trên toàn cây**; tính duy nhất có thể chỉ áp dụng trong phạm vi từng thư mục. Đây là quy tắc nghiệp vụ của mô hình, không phải quy tắc BST.

### 2.2. Cây biểu thức

Một biểu thức số học có thể được biểu diễn bằng cây nhị phân:

~~~text
          (+)
         /   \
       (*)    5
      /   \
     2     3
~~~

Nút toán tử là cha, các toán hạng là con. **Thứ tự trái/phải có ý nghĩa**: **2 - 3** khác **3 - 2**. Việc duyệt cây tạo ra các dạng biểu diễn:

- Preorder: **+ * 2 3 5** (tiền tố).
- Inorder: **2 * 3 + 5** (cần ngoặc khi muốn bảo toàn ưu tiên trong mọi trường hợp).
- Postorder: **2 3 * 5 +** (hậu tố).

Các vị trí con được quyết định bởi cú pháp biểu thức, **không phải bằng cách so sánh giá trị số**.

### 2.3. Bất biến chính của cây biểu diễn dữ liệu

Tùy bài toán, các bất biến có thể gồm:

- Có một gốc xác định; mọi nút hợp lệ đều tới được từ gốc.
- Mỗi nút khác gốc có đúng một cha nếu mô hình là cây phân cấp đơn.
- Không có chu trình cha–con.
- Danh sách con và con trỏ cha nhất quán nếu lưu cả hai.
- Nếu cây có thứ tự, vị trí trái/phải hoặc thứ tự danh sách con phải được bảo toàn.

**Không có bất biến “khóa trái < khóa cha < khóa phải”**, trừ khi ta đang nói tới BST. Vì vậy, tìm một giá trị bất kỳ trong cây tổng quát thường cần duyệt nhiều nút.

## 3. Cây tìm kiếm nhị phân: vị trí mã hóa thứ tự khóa

BST là một loại **cây nhị phân có bất biến thứ tự**. Với khóa phân biệt và quy ước nhỏ hơn sang trái, lớn hơn sang phải:

\[
\forall x\in left(v): key(x)<key(v),
\]
\[
\forall y\in right(v): key(y)>key(v).
\]

Hai điều kiện áp dụng cho **toàn bộ cây con trái/phải**, không chỉ hai nút con trực tiếp.

Ví dụ:

~~~text
                 40
               /    \
             20      60
            /  \    /  \
          10   30  50   70
~~~

Tìm khóa **50**:

1. So với **40**: **50 > 40**, đi phải.
2. So với **60**: **50 < 60**, đi trái.
3. Gặp **50**, thành công.

Mỗi bước loại bỏ một nhánh không thể chứa khóa cần tìm nhờ **bất biến thứ tự**.

### 3.1. Inorder của BST cho khóa tăng dần

Duyệt theo thứ tự **trái → nút → phải** (*inorder*) trên BST sẽ xuất khóa tăng dần:

~~~text
10, 20, 30, 40, 50, 60, 70
~~~

Tính chất này không đúng với mọi cây nhị phân. Nếu cây chỉ là cây biểu diễn dữ liệu, inorder có thể có ý nghĩa riêng hoặc không có ý nghĩa so sánh nào.

### 3.2. Khóa trùng cần chính sách rõ ràng

BST phải định nghĩa cách xử lý khóa bằng nhau:

- Từ chối khóa trùng, mỗi khóa chỉ có một nút.
- Lưu một danh sách/bộ đếm các giá trị trùng tại nút khóa.
- Dùng comparator có tie-breaker để tạo khóa tổng hợp, chẳng hạn **(score, id)**.
- Quy định khóa bằng nhau luôn đi một phía, nhưng phải giữ nhất quán trong cả tìm, chèn và xóa.

Không có một quy ước duy nhất cho mọi BST. Các ví dụ sau đây dùng **khóa duy nhất** để làm rõ bất biến.

## 4. Heap: hình dạng gần đầy đủ và thứ tự ưu tiên cục bộ

Heap nhị phân (*binary heap*) cũng là một cây nhị phân, nhưng nó không sắp tất cả khóa theo quan hệ trái/phải. Heap có hai bất biến:

1. **Bất biến hình dạng:** cây là **complete binary tree** (cây nhị phân hoàn chỉnh theo mức): mọi mức trước mức cuối đều đầy; các nút ở mức cuối được lấp từ trái sang phải.
2. **Bất biến heap-order:** trong **min-heap**, khóa cha nhỏ hơn hoặc bằng khóa của từng con; trong **max-heap**, khóa cha lớn hơn hoặc bằng khóa của từng con.

Min-heap ví dụ:

~~~text
             4
           /   \
          8     6
         / \   /
        15  10 9
~~~

Ta có:

- **4 <= 8** và **4 <= 6**.
- **8 <= 15**, **8 <= 10**.
- **6 <= 9**.

Vì thế **gốc là phần tử nhỏ nhất**. Nhưng hai nhánh không được sắp theo thứ tự toàn cục: **8** lớn hơn **6** dù nằm bên trái; **15** có thể lớn hơn các nút ở nhánh khác.

### 4.1. Heap không phải BST

Xét min-heap:

~~~text
          2
        /   \
       7     4
      / \
     9   8
~~~

Heap hợp lệ vì mỗi cha không lớn hơn con. Nhưng nó **không phải BST**: con phải của **2** là **4**, còn cây con trái chứa **7, 9, 8**, đều lớn hơn **2**; quan hệ BST không được thỏa trên cây con trái.

Nếu tìm **8** trong heap, ta không thể dùng quy tắc BST “nhỏ hơn đi trái, lớn hơn đi phải”. Một phép tìm tùy ý có thể phải xét **O(n) nút**.

### 4.2. Heap chỉ bảo đảm phần tử ưu tiên nhất ở gốc

- Min-heap: **peek_min** lấy gốc trong **O(1)**.
- Max-heap: **peek_max** lấy gốc trong **O(1)**.
- Thêm phần tử (*push*) và lấy gốc (*pop*): **O(log n)** nhờ chiều cao complete tree là **O(log n)**.
- Tìm một khóa bất kỳ: **O(n)** trong trường hợp tổng quát.

Nếu cần mọi khóa tăng dần, có thể liên tục lấy phần tử nhỏ nhất từ min-heap; tổng thời gian **O(n log n)** và heap bị tiêu thụ nếu thao tác trực tiếp. Heap **không cung cấp sorted traversal miễn phí**.

## 5. So sánh ba loại bất biến

Đây là điểm cốt lõi của bài:

| Loại cây | Bất biến hình dạng / cấu trúc | Bất biến giá trị | Thao tác được ưu tiên |
| --- | --- | --- | --- |
| **Cây biểu diễn dữ liệu** | Quan hệ cha–con, có thể tổng quát hoặc nhị phân | Theo ngữ nghĩa dữ liệu; không bắt buộc thứ tự khóa | Duyệt phân cấp, liệt kê con, thao tác cây con |
| **BST** | Cây nhị phân; hình dạng không nhất thiết complete | Mọi khóa cây con trái nhỏ hơn nút; cây con phải lớn hơn nút (theo comparator) | Tìm, chèn, xóa và truy vấn theo thứ tự |
| **Min-heap / Max-heap** | Complete binary tree | Cha ưu tiên hơn hoặc bằng các con | Lấy min/max nhanh, quản lý ưu tiên |

**Không thể thay thế một loại bằng loại khác chỉ vì chúng đều có nút và cạnh.** Nếu thay đổi cách tổ chức mà không bảo toàn bất biến, thao tác được kỳ vọng có thể trả sai.

### 5.1. Hình dạng và thứ tự có thể độc lập

- Một cây biểu diễn dữ liệu có thể cân bằng hoặc lệch mà vẫn biểu diễn đúng phân cấp.
- Một BST có thể rất lệch nhưng vẫn giữ bất biến thứ tự.
- Một heap phải complete theo mức, nhưng không cần giữ thứ tự BST.

Vì vậy:

- **Complete** là điều kiện hình dạng, không đồng nghĩa cân bằng theo mọi tiêu chí.
- **Balanced BST** có thêm điều kiện về chiều cao để bảo đảm tìm kiếm logarit.
- **Heap-order** chỉ so sánh cha với con, không so sánh mọi cặp nút.
- **BST-order** so sánh toàn bộ khóa ở cây con trái/phải.

## 6. Biểu diễn trong bộ nhớ: con trỏ và mảng

### 6.1. Cây tổng quát bằng danh sách con

~~~python
class GeneralNode:
    def __init__(self, value):
        self.value = value
        self.children = []

root = GeneralNode("/")
home = GeneralNode("home")
system = GeneralNode("system")
root.children = [home, system]
~~~

Mỗi nút giữ danh sách con. Chi phí bộ nhớ cho **n** nút và tổng **n-1** liên kết là **O(n)** (chưa tính dung lượng giá trị và capacity của các list).

### 6.2. BST bằng nút có hai liên kết

~~~python
class BSTNode:
    def __init__(self, key, value=None):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
~~~

Các trường **left**, **right** thể hiện hai vị trí con; một nút có thể thiếu một hoặc cả hai con. Để duy trì BST, code chèn/tìm phải dùng cùng comparator.

### 6.3. Heap bằng mảng

Nhờ tính chất complete binary tree, heap nhị phân thường được lưu hiệu quả bằng **mảng không cần con trỏ con/cha**. Với chỉ số 0-based:

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor\quad(i>0),
\]
\[
left(i)=2i+1,\qquad right(i)=2i+2.
\]

Mảng:

~~~text
Index:  0  1  2   3   4  5
Value: [4, 8, 6, 15, 10, 9]

                  4 (0)
                /       \
             8 (1)      6 (2)
             /  \       /
          15 (3) 10 (4) 9 (5)
~~~

Mảng biểu diễn các mức từ trái sang phải, không có ô trống ở giữa do complete-tree invariant. Điều này giúp lấy cha/con bằng phép tính chỉ số **O(1)**.

**Cây tổng quát hoặc BST không complete** không thể tự động dùng công thức mảng heap như vậy nếu không có quy ước lưu trữ riêng; có thể phải dành nhiều ô trống hoặc dùng con trỏ.

## 7. Cùng một dữ liệu, ba cách tổ chức khác nhau

Giả sử có các số **[40, 20, 60, 10, 30, 50, 70]**.

### 7.1. Cây biểu diễn dữ liệu

Nếu đây là các bước của một quy trình, ta có thể tổ chức:

~~~text
       "Khởi tạo"
       /      \
   "Đọc"     "Ghi"
    /          \
 "Kiểm tra"   "Lưu"
~~~

Giá trị nút là nhãn bước. Không có yêu cầu rằng nhánh trái nhỏ hơn nhánh phải theo alphabet hoặc theo số.

### 7.2. BST

Nếu dùng các số làm khóa, ta có thể xây BST:

~~~text
                 40
               /    \
             20      60
            /  \    /  \
          10   30  50   70
~~~

Inorder trả **10, 20, 30, 40, 50, 60, 70**.

### 7.3. Min-heap

Với cùng số liệu, một min-heap hợp lệ có thể là:

~~~text
                 10
               /    \
             20      50
            /  \    /  \
          40   30  60   70
~~~

Chỉ cần cha không lớn hơn con. **Không có bảo đảm** rằng nhánh trái chứa toàn số nhỏ hơn nhánh phải hoặc inorder trả dãy tăng.

Ba hình đều là cây nhị phân trong ví dụ, nhưng:

- Cây biểu diễn dữ liệu bảo toàn ý nghĩa quan hệ.
- BST bảo toàn thứ tự khóa.
- Heap bảo toàn thứ tự ưu tiên cục bộ và hình dạng complete.

## 8. Độ phức tạp: phải nêu rõ loại cây và chiều cao

Gọi **n** là số nút và **h** là chiều cao tính theo cạnh. Với cây tổng quát, nhiều thao tác duyệt tốn **O(n)**. Với BST không cân bằng, tìm kiếm phụ thuộc **h**. Với heap complete, chiều cao luôn **O(log n)**.

| Thao tác | Cây biểu diễn tổng quát | BST thường | BST cân bằng | Binary heap |
| --- | --- | --- | --- | --- |
| Duyệt toàn bộ | **O(n)** | **O(n)** | **O(n)** | **O(n)** |
| Tìm khóa bất kỳ | **O(n)** nếu không có index | **O(h)**, xấu nhất **O(n)** | **O(log n)** | **O(n)** |
| Thêm một nút | **O(1)** nếu đã biết cha và thêm cuối danh sách con | **O(h)** để tìm vị trí | **O(log n)** | **O(log n)** |
| Xóa nút | Phụ thuộc quy tắc xóa cây con/nối lại | **O(h)** | **O(log n)** | Lấy gốc **O(log n)**; xóa tùy ý cần định vị |
| Lấy khóa nhỏ nhất | Có thể **O(n)** | **O(h)** đi nhánh trái | **O(log n)** hoặc **O(1)** nếu lưu con trỏ biên hợp lệ | **O(1)** với min-heap |
| Lấy khóa lớn nhất | Có thể **O(n)** | **O(h)** đi nhánh phải | **O(log n)** hoặc **O(1)** nếu lưu con trỏ biên hợp lệ | **O(1)** với max-heap |
| Range query | Thường **O(n)** | **O(h+k)** với traversal có cắt tỉa | **O(log n+k)** | Thường **O(n)** để lọc tùy điều kiện |

**Chú ý:** BST thường có **O(h)**; nếu cây lệch, **h=n-1**, nên **O(n)**. Chỉ **balanced BST** có bảo đảm **h=O(log n)**. Heap tìm phần tử tùy ý thường **O(n)**, dù chiều cao logarit, bởi heap-order không cho phép bỏ qua cả nhánh theo giá trị truy vấn.

### 8.1. Chi phí bộ nhớ

- Cây nút với danh sách con hoặc BST dùng **O(n)** bộ nhớ cho nút và liên kết.
- Heap mảng dùng **O(n)** ô dữ liệu; capacity có thể lớn hơn size do mảng động.
- BFS có thể cần queue tới **O(w)**, với **w** là số nút rộng nhất của một mức.
- DFS đệ quy cần call stack tới **O(h)**; DFS lặp có bộ nhớ tùy cách lưu nút chờ, có thể tới **O(n)**.

Không được chỉ so sánh bộ nhớ của payload: con trỏ trái/phải, danh sách con, metadata cân bằng, hoặc vùng trống trong mảng đều có chi phí.

## 9. BST: thao tác và bất biến thứ tự

### 9.1. Tìm khóa

~~~text
search(node, key):
    while node != null:
        if key == node.key:
            return node
        if key < node.key:
            node = node.left
        else:
            node = node.right
    return NOT_FOUND
~~~

Mỗi bước đi xuống một cấp, nên thời gian **O(h)**. Nếu BST cân bằng thì **O(log n)**; nếu tạo từ dãy tăng **10, 20, 30, 40** mà không tự cân bằng, nó có thể thành:

~~~text
10
  \
   20
     \
      30
        \
         40
~~~

Lúc đó tìm **40** cần đi qua gần mọi nút, **O(n)**.

### 9.2. Chèn

Chèn khóa mới đi theo so sánh từ gốc tới vị trí null đầu tiên, rồi gắn nút vào đó. Thao tác giữ bất biến nếu comparator nhất quán và khóa trùng được xử lý theo chính sách.

### 9.3. Xóa

Xóa một nút BST có ba trường hợp:

1. **Không có con:** tháo nút khỏi cha.
2. **Một con:** nối cha trực tiếp với con duy nhất.
3. **Hai con:** thay khóa/value bằng **inorder successor** (nhỏ nhất trong cây con phải) hoặc **inorder predecessor** (lớn nhất trong cây con trái), rồi xóa nút thay thế ở vị trí cũ.

Đối với BST cân bằng, các bước tìm và sửa cần giữ điều kiện cân bằng; AVL/red-black tree có các quy tắc xoay/đổi màu riêng.

### 9.4. Vì sao BST không tự động là cây cân bằng?

Bất biến thứ tự không kiểm soát độ cao. Chèn lần lượt **1, 2, 3, 4, 5** vào BST không tự cân bằng có thể tạo một đường thẳng. **Cân bằng là một bất biến bổ sung**, không suy ra từ tính chất BST.

## 10. Heap: thao tác và bất biến ưu tiên

### 10.1. Push (sift-up)

Thêm phần tử mới vào **vị trí trống cuối cùng** để giữ complete shape, rồi so sánh với cha. Nếu vi phạm heap-order, đổi chỗ lên trên cho tới khi đúng:

~~~text
push(x):
    đặt x vào cuối mảng
    while x vi phạm thứ tự với parent:
        swap(x, parent)
        tiếp tục tại vị trí parent
~~~

Độ cao complete tree là **O(log n)**, nên push mất **O(log n)**.

### 10.2. Pop root (sift-down)

Lấy phần tử ở gốc, đưa phần tử cuối lên gốc, rồi đổi xuống với con ưu tiên hơn cho tới khi heap-order được khôi phục:

~~~text
pop_root():
    lưu root để trả về
    đưa phần tử cuối lên root
    loại ô cuối
    while root vi phạm với các con:
        đổi với con có ưu tiên hơn
    return giá trị root cũ
~~~

Thời gian **O(log n)** do đi qua tối đa chiều cao cây.

### 10.3. Build heap

Có thể biến một mảng bất kỳ thành heap bằng **sift-down từ các nút trong cuối cùng về gốc**. Thuật toán bottom-up có chi phí **O(n)**, không phải **O(n log n)** như cách chèn từng phần tử một. Lý do: phần lớn nút nằm gần lá, nên chúng có ít tầng để sift-down.

### 10.4. Heap không hỗ trợ tìm khóa tùy ý nhanh

Trong min-heap, nếu cần tìm **x**, có thể cắt tỉa một nút **v** khi **v.key > x** chỉ khi đang tìm một khóa có thể so sánh theo điều kiện phù hợp và tất cả hậu duệ đều không nhỏ hơn **v**; tuy vậy nếu **v.key < x**, cả hai nhánh vẫn có thể chứa **x**. Trường hợp tổng quát phải xem **O(n)** nút.

Ví dụ min-heap:

~~~text
        1
       / \
      4   2
     / \
    7   5
~~~

Tìm **5**: không thể biết ngay đi trái hay phải chỉ bằng so sánh **5** với gốc **1**, vì cả hai nhánh đều có thể chứa một giá trị lớn hơn **1**.

## 11. Ví dụ Python: cây phân cấp, BST và heap

Các ví dụ dưới đây minh họa **ba API khác nhau**. Chúng không cố gắng dùng một lớp chung cho cả ba vì mỗi cấu trúc có hợp đồng riêng.

### 11.1. Cây tổng quát: duyệt quan hệ cha–con

~~~python
class TreeNode:
    def __init__(self, value):
        self.value = value
        self.children = []


def preorder(root):
    if root is None:
        return []
    result = [root.value]
    for child in root.children:
        result.extend(preorder(child))
    return result


root = TreeNode("A")
b = TreeNode("B")
c = TreeNode("C")
d = TreeNode("D")
e = TreeNode("E")

root.children = [b, c]
b.children = [d, e]

assert preorder(root) == ["A", "B", "D", "E", "C"]
~~~

Hàm preorder duyệt mọi nút một lần, nên thời gian **O(n)**; call stack đệ quy tới **O(h)**. Cây tổng quát không tìm **"D"** trong **O(log n)** nếu không có chỉ mục phụ.

### 11.2. BST: tìm theo khóa

~~~python
class BSTNode:
    def __init__(self, key, value=None):
        self.key = key
        self.value = value
        self.left = None
        self.right = None


def bst_find(root, key):
    node = root
    while node is not None:
        if key == node.key:
            return node
        if key < node.key:
            node = node.left
        else:
            node = node.right
    return None


root = BSTNode(40)
root.left = BSTNode(20)
root.right = BSTNode(60)
root.left.left = BSTNode(10)
root.left.right = BSTNode(30)
root.right.left = BSTNode(50)
root.right.right = BSTNode(70)

assert bst_find(root, 50).key == 50
assert bst_find(root, 99) is None
~~~

Đây là BST cân đối trong ví dụ, nhưng hàm tìm vẫn có độ phức tạp **O(h)**, không tự bảo đảm **O(log n)** cho mọi cây BST. Hàm trả **None** khi không tìm thấy; nếu value của nút cũng có thể là **None**, caller cần kiểm tra **node có tồn tại** chứ không chỉ đọc **node.value**.

### 11.3. Heap: lấy phần tử ưu tiên nhất

Python **heapq** triển khai **min-heap** trên list:

~~~python
import heapq

tasks = [(30, "job-C"), (10, "job-A"), (20, "job-B")]
heapq.heapify(tasks)  # O(n)

assert tasks[0] == (10, "job-A")  # min ở gốc

heapq.heappush(tasks, (5, "urgent"))
priority, task = heapq.heappop(tasks)

assert (priority, task) == (5, "urgent")
~~~

Nếu tuple có hai trường, Python so sánh theo thứ tự từ trường đầu; nếu ưu tiên trùng, trường thứ hai có thể được dùng để tie-break. Nếu trường thứ hai là đối tượng không so sánh được, nên thêm một **counter tăng đơn điệu** làm khóa phụ. Với dữ liệu ưu tiên thay đổi, **heapq** không tự cập nhật vị trí của entry; thường dùng lazy deletion/version hoặc cấu trúc có handle/index nếu cần cập nhật trực tiếp.

### 11.4. So sánh mục tiêu của ba ví dụ

| API | Câu hỏi được tối ưu | Không được giả định |
| --- | --- | --- |
| **TreeNode.children** | Nút nào là con của nút này? | Tìm giá trị tùy ý logarit |
| **bst_find** | Khóa có nằm trong BST không? | Cây luôn cân bằng |
| **heapq** | Phần tử ưu tiên nhỏ nhất hiện tại là gì? | Duyệt toàn bộ theo thứ tự đã sắp |

## 12. Ứng dụng và lựa chọn cấu trúc

| Bài toán | Cấu trúc phù hợp | Lý do |
| --- | --- | --- |
| Thư mục, DOM, sơ đồ tổ chức một-cha | **Cây biểu diễn dữ liệu** | Quan hệ phân cấp là dữ liệu cốt lõi |
| Phân tích cú pháp, biểu thức | **Cây cú pháp/AST** | Vị trí nút thể hiện cấu trúc cú pháp |
| Từ điển cần tìm khóa và range theo khóa | **Balanced BST / ordered map** | Bất biến thứ tự hỗ trợ lower_bound/range |
| Lấy công việc có deadline sớm nhất liên tục | **Min-heap** | Gốc luôn là ưu tiên nhỏ nhất |
| Lấy điểm cao nhất liên tục | **Max-heap** | Gốc luôn là điểm cao nhất |
| Tìm ID chính xác với tần suất cao | **Hash map** | Lookup kỳ vọng **O(1)** |
| Vừa tra ID vừa liệt kê theo điểm | **Hash map + ordered index** | Hai cấu trúc phục vụ hai kiểu truy vấn |
| Duyệt các đỉnh theo khoảng cách từ gốc | **Cây + BFS/queue** | Xử lý theo từng mức |

### 12.1. Ví dụ chọn cấu trúc cho hệ thống bài tập

Một nền tảng học tập cần:

1. Xem bài nộp theo **submissionId**.
2. Lấy bài cần chấm có ưu tiên cao nhất.
3. Liệt kê cấu trúc chương–bài–chủ đề.

Có thể dùng:

- **Hash map** **submissionId → submission** cho truy cập chính xác.
- **Heap** cho hàng đợi ưu tiên chấm bài.
- **Cây phân cấp** cho module/chương/bài/chủ đề.

Không nên dùng một heap để biểu diễn module/chương vì heap-order không bảo toàn quan hệ cha–con theo nội dung. Cũng không nên dùng cây phân cấp để tìm ID chính xác nhanh nếu cây không có bất biến thứ tự hay chỉ mục phụ.

Nếu ưu tiên của bài nộp thay đổi, heap và hash map cần đồng bộ. Nếu chương chuyển bài sang nhánh khác, cây nội dung cần bảo toàn không chu trình và cha duy nhất. **Cùng một ứng dụng có thể cần nhiều cấu trúc khác nhau**, mỗi cấu trúc giữ một tập bất biến riêng.

## 13. Các lỗi thường gặp khi gọi mọi cấu trúc là “cây”

1. **Nghĩ cây nhị phân đồng nghĩa BST.** Cây nhị phân chỉ giới hạn tối đa hai con; chưa có bất biến khóa.
2. **Nghĩ heap là BST.** Heap chỉ so sánh cha với con; không có thứ tự toàn cục trái/phải.
3. **Nghĩ complete tree là balanced BST.** Complete là hình dạng; BST-order và cân bằng là các bất biến khác.
4. **Nghĩ cây biểu diễn dữ liệu tự tìm kiếm logarit.** Không có chỉ mục thứ tự thì tìm một giá trị bất kỳ thường **O(n)**.
5. **Dùng inorder trên cây tổng quát rồi mong khóa tăng dần.** Chỉ BST với quy tắc phù hợp mới có tính chất ấy.
6. **Lấy gốc heap làm đại diện cho mọi phần tử ưu tiên tiếp theo.** Gốc là cực trị; muốn phần tử kế tiếp phải pop và khôi phục heap.
7. **Cho rằng chiều cao cây luôn logarit.** Cây tổng quát hoặc BST lệch có thể cao **O(n)**.
8. **Dùng heap để range query.** Heap không duy trì thứ tự đủ mạnh để bỏ qua nhánh theo khoảng.
9. **Cập nhật dữ liệu mà không duy trì bất biến.** Đổi khóa trong BST hoặc đổi ưu tiên trong heap mà không tái cấu trúc sẽ làm truy vấn sai.
10. **Dùng một cấu trúc cho nhiều nhu cầu mà không xét chi phí đồng bộ.** Hash + heap hoặc hash + ordered index phải cập nhật nhất quán.
11. **Không phân biệt value null với node không tồn tại.** API tìm kiếm nên biểu diễn riêng trạng thái found/missing khi giá trị rỗng hợp lệ.
12. **Bỏ qua chính sách khóa trùng.** BST và heap cần tie-break hoặc semantics rõ nếu ưu tiên/khóa bằng nhau.

## 14. Kiểm thử bất biến theo từng loại

Không thể dùng một bộ kiểm thử chung chỉ kiểm tra “đã có root và mọi node nối được”. Cần kiểm tra đúng bất biến của cấu trúc.

### 14.1. Cây biểu diễn dữ liệu

- Gốc không có cha.
- Mỗi nút khác gốc có đúng một cha trong mô hình cây phân cấp đơn.
- Mọi nút tới được từ gốc.
- Không có chu trình.
- Nếu lưu **parent** và **children**, mỗi liên kết phải đối xứng.
- Với cây có thứ tự, vị trí các con phải khớp quy tắc nghiệp vụ.

### 14.2. BST

- Mọi khóa cây con trái phải nhỏ hơn khóa nút.
- Mọi khóa cây con phải phải lớn hơn khóa nút theo chính sách khóa trùng.
- Không có một nút bị nối sai vị trí hoặc tạo chu trình.
- Inorder phải tạo dãy khóa tăng nghiêm ngặt nếu khóa duy nhất.
- Nếu là balanced BST, kiểm tra thêm bất biến cân bằng/metadata của loại cây cụ thể.

**Chỉ kiểm tra con trái nhỏ hơn nút và con phải lớn hơn nút ở mức trực tiếp là chưa đủ.** Ví dụ nút **25** nằm trong cây con trái của **40** nhưng lớn hơn nút cha trực tiếp **20** có thể vi phạm BST dù các so sánh cục bộ khác trông hợp lệ. Validator nên truyền **giới hạn min/max** xuống từng cây con hoặc kiểm tra inorder.

### 14.3. Heap

- Mảng biểu diễn complete tree: không có lỗ trống giữa các vị trí logic đang dùng.
- Min-heap: với mọi **i>0**, **a[parent(i)] <= a[i]**.
- Max-heap: với mọi **i>0**, **a[parent(i)] >= a[i]**.
- Số phần tử logic khớp với length/size.
- Nếu heap lưu handle/index phụ, các vị trí phải được cập nhật sau mỗi swap.

Heap validator không cần kiểm tra mảng tăng dần; đó **không phải** bất biến heap.

## 15. Kiểm thử ví dụ nhỏ

Các ví dụ sau là các điều kiện kiểm tra có thể áp dụng cho code tương ứng:

~~~python
# Cây biểu diễn dữ liệu: preorder theo quan hệ con
root = TreeNode("root")
root.children = [TreeNode("left"), TreeNode("right")]
assert preorder(root) == ["root", "left", "right"]

# BST: tìm được khóa và không tìm thấy khóa
bst = BSTNode(10)
bst.left = BSTNode(5)
bst.right = BSTNode(15)
assert bst_find(bst, 5).key == 5
assert bst_find(bst, 99) is None

# Min-heap: phần tử gốc là nhỏ nhất
h = [9, 12, 10, 20, 15]
heapq.heapify(h)
assert h[0] == 9
assert heapq.heappop(h) == 9
assert h[0] == 10
~~~

Khi kiểm thử đầy đủ:

- Với **cây biểu diễn**, thử thêm/xóa/chuyển cây con và kiểm tra cha duy nhất, không chu trình, duyệt đúng.
- Với **BST**, thử chèn tăng dần, giảm dần, ngẫu nhiên, khóa trùng và xóa nút có 0/1/2 con; xác minh inorder.
- Với **heap**, thử phần tử trùng ưu tiên, push/pop xen kẽ, heapify mảng không sắp xếp; sau mỗi thao tác kiểm tra cha–con.

## 16. Bài tập tự luyện và gợi ý

**Bài 1.** Một cây nhị phân có nút gốc **10**, con trái **90**, con phải **2**. Nó có phải BST không? Có thể là cây biểu diễn dữ liệu hợp lệ không?

*Gợi ý:* Không phải BST theo quy tắc trái nhỏ hơn/phải lớn hơn. Nhưng nó có thể là cây biểu diễn dữ liệu nếu vị trí hai con mang ý nghĩa riêng.

**Bài 2.** Một min-heap có gốc **3**, hai con **8** và **5**. Có thể kết luận cây con trái chứa mọi giá trị nhỏ hơn cây con phải không?

*Gợi ý:* Không. Heap chỉ yêu cầu **3 <= 8** và **3 <= 5**; không quy định quan hệ giữa **8** và **5** hay các hậu duệ ở hai nhánh.

**Bài 3.** Vì sao tìm một khóa bất kỳ trong heap có thể là **O(n)** dù chiều cao heap là **O(log n)**?

*Gợi ý:* Heap-order không cho phép chọn duy nhất nhánh trái/phải theo khóa cần tìm. Nhiều nhánh vẫn có thể chứa khóa đó.

**Bài 4.** Chèn lần lượt **1, 2, 3, 4, 5** vào BST không tự cân bằng. Hình dạng có thể ra sao và tìm **5** tốn bao nhiêu bước?

*Gợi ý:* Có thể thành một chuỗi lệch phải; tìm **5** đi qua **O(n)** nút, cụ thể gần 5 phép so sánh trong ví dụ.

**Bài 5.** Một heap lưu deadline và ID tác vụ. Hai tác vụ có cùng deadline. Vì sao nên có tie-breaker như **(deadline, sequence)**?

*Gợi ý:* Tạo thứ tự so sánh xác định; nếu payload không so sánh được, heap vẫn có cách phân biệt hai phần tử ưu tiên bằng nhau.

**Bài 6.** Một cây thư mục cho phép tìm file theo tên. Nếu không có chỉ mục phụ, tìm file có thể tốn bao nhiêu? Nếu thêm hash map **name → node**, cần chú ý điều gì khi hai thư mục có file trùng tên?

*Gợi ý:* Duyệt cây **O(n)**; khóa chỉ mục nên có phạm vi thư mục, ví dụ **(parentId, name)**, hoặc mỗi thư mục có map con riêng.

**Bài 7.** Một ứng dụng cần lấy điểm cao nhất liên tục và tra hồ sơ theo ID. Nên dùng một cấu trúc nào hay kết hợp cấu trúc nào?

*Gợi ý:* Hash map cho ID và max-heap cho điểm cao nhất; phải duy trì đồng bộ khi cập nhật/xóa điểm.

**Bài 8.** Một BST có inorder là **[2, 4, 6, 8]**. Có thể kết luận BST cân bằng không?

*Gợi ý:* Không. Inorder chỉ xác minh thứ tự khóa; một cây lệch cũng có thể có cùng dãy inorder.

**Bài 9.** Một mảng heap min là **[1, 3, 2, 8, 5, 4]**. Hãy tính chỉ số cha của phần tử tại index **5** (0-based) và kiểm tra heap-order tại vị trí đó.

*Gợi ý:* **parent(5)=floor((5-1)/2)=2**; **a[2]=2 <= a[5]=4**, hợp lệ.

**Bài 10.** Vì sao cây biểu thức **2 - 3** phải giữ đúng con trái **2**, con phải **3**, còn min-heap có thể đổi vị trí các nút con nếu vẫn thỏa heap-order?

*Gợi ý:* Cây biểu thức mã hóa cú pháp có thứ tự; heap chỉ mã hóa quan hệ ưu tiên cha–con, không gắn ý nghĩa phép toán trái/phải.

## 17. Ghi nhớ trọng tâm

- **Cây biểu diễn dữ liệu** bảo toàn quan hệ phân cấp hoặc cấu trúc nội dung; không mặc nhiên có thứ tự khóa hay ưu tiên.
- **BST** bổ sung bất biến thứ tự: mọi khóa trong cây con trái nhỏ hơn nút, mọi khóa trong cây con phải lớn hơn nút (theo comparator và chính sách khóa trùng).
- **Heap** bổ sung hai bất biến khác: cây nhị phân complete và quan hệ ưu tiên cha–con; gốc là min/max, nhưng các nhánh không được sắp toàn cục.
- **Cây nhị phân**, **BST**, **balanced BST**, **min/max-heap** là những khái niệm khác nhau. Hình dạng giống nhau không có nghĩa hành vi giống nhau.
- Tìm kiếm trong cây tổng quát thường **O(n)**; BST là **O(h)** và chỉ có bảo đảm **O(log n)** khi được cân bằng; heap tìm khóa tùy ý thường **O(n)**.
- Heap hỗ trợ **peek** cực trị **O(1)**, **push/pop** **O(log n)**; BST/ordered tree phù hợp hơn cho predecessor, successor và range query.
- Biểu diễn heap bằng mảng hiệu quả nhờ complete-tree shape; cây tổng quát/BST thường dùng liên kết nút hoặc một biểu diễn riêng.
- Khi chọn cấu trúc, hãy xuất phát từ **truy vấn cần tối ưu và bất biến phải duy trì**, không chỉ từ hình vẽ có dạng cây.

Khi gặp một cấu trúc có nút và cạnh, hãy hỏi ba câu: **các cạnh biểu diễn quan hệ gì, giá trị trong nút phải tuân theo bất biến nào, và thao tác nào cần được nhanh?** Nếu câu trả lời là “cha–con”, chọn cây biểu diễn dữ liệu; nếu là “tìm theo thứ tự khóa”, cân nhắc BST cân bằng; nếu là “lấy ưu tiên cao nhất/thấp nhất”, cân nhắc heap. Đó là cách chọn cấu trúc dựa trên hợp đồng thực tế thay vì đánh đồng mọi loại cây.
