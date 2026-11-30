# Xóa nút lá và nút chỉ có một con

**Cây tìm kiếm nhị phân** (*Binary Search Tree — BST*) lưu khóa theo quan hệ thứ tự giữa cây con trái, nút hiện tại và cây con phải. Nhờ bất biến đó, ta có thể tìm một khóa bằng cách đi xuống một nhánh thay vì quét toàn bộ cây. Khi xóa một khóa, thử thách là **loại bỏ đúng nút nhưng vẫn giữ nguyên thứ tự tìm kiếm của tất cả nút còn lại**.

Bài này tập trung vào hai trường hợp cơ bản: **xóa nút lá** (không có con) và **xóa nút chỉ có một con**. Đây là hai trường hợp đơn giản nhất trong thuật toán xóa BST; chúng cũng là nền tảng để hiểu trường hợp nút có hai con. Ta sẽ xem xét cách nối lại liên kết, xử lý riêng khi nút bị xóa là gốc, cài đặt bằng đệ quy và lặp, rồi phân tích độ phức tạp theo chiều cao cây.

Sau bài học, bạn có thể:

1. Nêu bất biến thứ tự của BST và điều kiện cần giữ sau khi xóa.
2. Xóa nút lá bằng cách bỏ liên kết từ cha tới nút.
3. Xóa nút có một con bằng cách **nối cha trực tiếp với đứa con duy nhất**.
4. Xử lý đúng trường hợp nút cần xóa là gốc, kể cả khi cây chỉ còn một nút.
5. Viết thao tác xóa trả về gốc cây con mới hoặc cập nhật liên kết cha một cách nhất quán.
6. Phân tích thời gian O(h), với h là chiều cao cây, và phân biệt cây cân bằng với cây lệch.

## 1. Ôn lại bất biến của cây tìm kiếm nhị phân

BST là cây nhị phân có khóa ở mỗi nút và thỏa **quy tắc thứ tự**. Với quy ước không cho phép khóa trùng:

\[
\boxed{\forall x\in left(v):\ key(x)<key(v)}
\]

\[
\boxed{\forall y\in right(v):\ key(y)>key(v)}
\]

Nói cách khác:

- Mọi khóa trong **cây con trái** của nút v nhỏ hơn khóa tại v.
- Mọi khóa trong **cây con phải** của nút v lớn hơn khóa tại v.
- Quy tắc áp dụng cho **toàn bộ hậu duệ**, không chỉ hai con trực tiếp.

Ví dụ:

~~~text
              50
            /    \
          30      70
         /  \    /  \
       20   40  60   80
~~~

Tại gốc 50, mọi khóa trong cây trái đều nhỏ hơn 50 và mọi khóa trong cây phải đều lớn hơn 50. Ở nút 30, 20 nhỏ hơn 30, còn 40 lớn hơn 30. Các điều kiện phải đồng thời đúng ở mọi nút.

### Tìm kiếm dựa trên bất biến

Muốn tìm khóa k tại nút có khóa v:

- Nếu `k == v`: tìm thấy.
- Nếu `k < v`: chỉ cần tiếp tục ở cây con trái.
- Nếu `k > v`: chỉ cần tiếp tục ở cây con phải.

Nhờ đó, một đường đi từ gốc xuống lá hoặc vị trí trống là đủ. Độ dài đường đi không vượt quá chiều cao h của cây.

### Vì sao xóa phải giữ đúng bất biến?

Nếu ta chỉ bỏ một nút khỏi bộ nhớ nhưng không cập nhật liên kết, cây có thể chứa con trỏ treo hoặc nút con bị tách khỏi gốc. Nếu nối nhầm cây con trái vào vị trí phải, hoặc ngược lại, thứ tự BST có thể bị phá vỡ. **Xóa đúng** phải đồng thời:

1. Làm cho khóa cần xóa không còn xuất hiện trong cây.
2. Giữ mọi khóa còn lại đúng một lần theo chính sách khóa của BST.
3. Bảo toàn quan hệ trái/phải của mọi cây con được giữ lại.
4. Cập nhật gốc hoặc liên kết từ cha để tất cả nút còn lại vẫn truy cập được.

## 2. Xác định nút cần xóa và nút cha

Trước khi xóa, ta tìm nút có khóa k. Khi đi từ gốc, cần biết **nút hiện tại** và, nếu cài đặt có liên kết cha, cả **nút cha** của nó.

Ví dụ tìm khóa 20:

~~~text
              50
             /
           30
          /
        20

Đường tìm: 50 → 30 → 20
parent = 30
target = 20
~~~

Một nút BST thường lưu:

~~~text
Node:
    key
    left
    right
    (optional) parent
~~~

Không phải mọi triển khai đều lưu `parent`. Có hai cách phổ biến:

- **Đệ quy trả về gốc cây con mới:** hàm xóa trả lại tham chiếu gốc sau khi xử lý; cha gán kết quả vào `left` hoặc `right`.
- **Lặp và giữ biến parent:** tìm nút cần xóa cùng cha của nó, rồi sửa đúng liên kết từ cha; nếu target là gốc thì cập nhật biến root.

Hai cách có thể cùng đúng. Điều quan trọng là không quên trường hợp target chính là **gốc của toàn cây**, vì lúc đó không có cha để nối lại.

## 3. Phân loại nút trước khi xóa

Sau khi tìm thấy target, chỉ cần kiểm tra hai liên kết con:

| Điều kiện | Loại nút | Cách xử lý |
| --- | --- | --- |
| `left == null` và `right == null` | **Nút lá** | Thay nút bằng null trong liên kết của cha; nếu là gốc thì cây trở thành rỗng |
| Chỉ một trong hai `left`, `right` khác null | **Nút có một con** | Nối cha với con duy nhất; nếu là gốc thì con duy nhất trở thành gốc |
| Cả `left` và `right` đều khác null | Nút có hai con | Cần bước thay thế bằng successor/predecessor; không thuộc trọng tâm bài này |

Trong Python, liên kết vắng mặt thường được biểu diễn bằng `None`; trong C/C++ có thể là con trỏ `NULL` hoặc `nullptr`. **Không được nhầm nút có giá trị khóa bằng 0 với nút không tồn tại**: sự hiện diện của nút được xác định bởi liên kết, không phải giá trị khóa.

Sơ đồ quyết định:

~~~text
             Tìm thấy target
                    |
                    v
             target.left?
               /       \
             null     khác null
              |           |
              v           v
       target.right?   target.right?
          /    \          /    \
        null  khác       null  khác
         |      |         |      |
         v      v         v      v
        Lá   Một con    Một con  Hai con
~~~

## 4. Xóa nút lá: bỏ liên kết từ cha

**Nút lá** là nút không có con trái và cũng không có con phải. Khi xóa một nút lá, không có cây con nào cần giữ lại. Ta chỉ cần làm cho liên kết từ cha tới nút đó trở thành null.

Ví dụ xóa 20:

~~~text
Trước:                         Sau:

          50                         50
         /  \                       /  \
       30    70                   30    70
      / \                         \
    20  40                        40

20 là lá: left = null, right = null.
Cha của 20 là 30; 30.left được đặt thành null.
~~~

Các bước:

1. Tìm target và parent.
2. Xác nhận target không có con.
3. Nếu target là gốc, đặt root thành null.
4. Nếu target là con trái của parent, đặt `parent.left = null`.
5. Nếu target là con phải của parent, đặt `parent.right = null`.
6. Thu hồi bộ nhớ của target nếu ngôn ngữ yêu cầu quản lý thủ công.

**Không cần di chuyển các nút khác.** Các khóa còn lại vẫn nằm trong đúng cây con trái/phải của tổ tiên. Chỉ một liên kết bị bỏ.

### Trường hợp xóa gốc là lá

~~~text
Trước:        Sau:

   50          cây rỗng
~~~

Nếu cây chỉ có một nút và ta xóa nút đó, root phải được cập nhật thành null. Không thể cố tìm cha của root vì root **không có cha**.

### Trường hợp lá là con trái hay con phải

~~~text
Xóa 20:                 Xóa 40:

       30                     30
      /  \                   /  \
    20   40                20   40

30.left = null           30.right = null
~~~

Phải xác định đúng phía của target. Nếu chỉ gán `parent.left = null` mà target thực tế là con phải, ta có thể làm mất nhầm cây con bên trái hoặc để liên kết target còn tồn tại.

## 5. Xóa nút chỉ có một con: nối cha với con duy nhất

Một nút có một con khi **chính xác một** trong hai liên kết trái/phải tồn tại. Sau khi xóa target, cây con duy nhất ấy có thể thay thế target trực tiếp vì mọi khóa trong nó vẫn nằm đúng phía tương đối với tổ tiên.

### Trường hợp chỉ có con trái

~~~text
Trước:                         Sau khi xóa 30:

          50                           50
         /  \                         /  \
       30    70                      20    70
      /
    20

30.left = 20
30.right = null

Nối 50.left trực tiếp tới 20.
~~~

Vì 30 nằm trong cây con trái của 50 nên mọi khóa ở dưới 30 đều nhỏ hơn 50. Đưa cây con gốc 20 lên vị trí 30 vẫn giữ tất cả khóa đó ở bên trái 50.

### Trường hợp chỉ có con phải

~~~text
Trước:                         Sau khi xóa 30:

          50                           50
         /  \                         /  \
       30    70                      40    70
         \
          40

30.left = null
30.right = 40

Nối 50.left trực tiếp tới 40.
~~~

Tương tự, 30 vốn nằm bên trái 50; cây con gốc 40 của nó cũng chứa toàn khóa nhỏ hơn 50. Vì vậy, nối 40 vào vị trí của 30 là hợp lệ.

### Tại sao có thể nối cả cây con lên?

Giả sử target có khóa x và chỉ có một cây con C:

- Nếu C là **cây con trái**, mọi khóa trong C nhỏ hơn x.
- Nếu C là **cây con phải**, mọi khóa trong C lớn hơn x.

Nếu target là con trái của cha p, mọi khóa trong toàn bộ target vốn nằm trong khoảng giới hạn của cây trái p. Vì cây con C là một phần của target, nó vẫn thỏa giới hạn đó. Tương tự khi target là con phải của p. **Ta không cần thay đổi bất kỳ liên kết nội bộ nào trong C.**

### Trường hợp nút gốc chỉ có một con

~~~text
Chỉ có con trái:          Chỉ có con phải:

      50                         50
     /                             \
   30                               70
  /                                  \
20                                    80

Xóa root 50:             Xóa root 50:

      30                         70
     /                             \
   20                               80

root = 30                root = 70
~~~

Với root, không có cha để sửa. Ta chỉ cần **gán root bằng con duy nhất** của target. Đây là một trong những lỗi thường gặp nhất khi viết thuật toán xóa lặp.

## 6. Thuật toán tổng quát cho nút lá và nút một con

Ta có thể gộp hai trường hợp thành một quy tắc rất ngắn. Gọi:

- `target` là nút cần xóa.
- `replacement` là con duy nhất nếu có, hoặc null nếu target là lá.

Khi target có **không quá một con**:

\[
replacement=
\begin{cases}
target.left, & \text{nếu có con trái},\\
target.right, & \text{ngược lại}.
\end{cases}
\]

Sau đó, thay **liên kết đang trỏ tới target** bằng replacement. Nếu liên kết ấy là biến root, root mới chính là replacement. Nếu liên kết thuộc cha, cập nhật đúng trường left hoặc right của cha.

~~~text
delete_leaf_or_one_child(root, key):
    target_link = liên kết bắt đầu từ root
    đi theo BST để tìm target_link trỏ tới nút có key

    nếu không tìm thấy:
        return root

    target = *target_link
    nếu target có cả left và right:
        xử lý trường hợp hai con bằng thuật toán riêng

    nếu target.left khác null:
        replacement = target.left
    ngược lại:
        replacement = target.right  // có thể null nếu target là lá

    *target_link = replacement
    thu hồi target nếu cần
    return root mới
~~~

**Điểm tinh tế:** target_link không nhất thiết là một con trỏ cha; đó là **liên kết đang giữ địa chỉ của target**. Nó có thể chính là biến root hoặc trường left/right của cha. Cách diễn đạt này giúp xử lý trường hợp xóa gốc và xóa nút thường bằng cùng một thao tác thay liên kết.

### Bảng chuyển liên kết

| Vị trí target | Số con | Liên kết thay thế |
| --- | ---: | --- |
| Root | 0 | `root = null` |
| Root | 1 | `root = child` |
| Con trái của P | 0 | `P.left = null` |
| Con phải của P | 0 | `P.right = null` |
| Con trái của P | 1 | `P.left = child` |
| Con phải của P | 1 | `P.right = child` |

Với nút một con, **không quan trọng con duy nhất là trái hay phải**: ta nối đúng cây con đó lên. Không cần đảo con trái thành con phải hoặc ngược lại.

## 7. Cài đặt Python bằng đệ quy: trả về gốc cây con mới

Cách đệ quy phổ biến là hàm xóa trả về **gốc mới của cây con**. Cha nhận kết quả và cập nhật liên kết. Vì gốc toàn cây cũng có thể thay đổi, bên gọi phải gán lại:

~~~python
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass
class Node:
    key: int
    left: Optional["Node"] = None
    right: Optional["Node"] = None


def delete_leaf_or_one_child(
    root: Optional[Node], key: int
) -> Tuple[Optional[Node], bool]:
    """Xóa key nếu nút có 0 hoặc 1 con.

    Trả về (gốc cây mới, đã xóa hay chưa).
    Nút có hai con được dành cho bước xóa kế tiếp của bài học.
    """
    if root is None:
        return None, False

    if key < root.key:
        root.left, deleted = delete_leaf_or_one_child(root.left, key)
        return root, deleted

    if key > root.key:
        root.right, deleted = delete_leaf_or_one_child(root.right, key)
        return root, deleted

    # Đã tìm thấy nút cần xóa.
    if root.left is not None and root.right is not None:
        raise ValueError("Nút có hai con: cần thuật toán thay thế riêng")

    # Lá: replacement là None.
    # Một con: replacement là chính cây con đang tồn tại.
    replacement = root.left if root.left is not None else root.right

    # Tách nút bị xóa khỏi cây; hữu ích nếu mã khác còn giữ tham chiếu.
    root.left = None
    root.right = None
    return replacement, True


def insert(root, key):
    if root is None:
        return Node(key)
    if key < root.key:
        root.left = insert(root.left, key)
    elif key > root.key:
        root.right = insert(root.right, key)
    else:
        raise ValueError("Ví dụ này không cho phép khóa trùng")
    return root


def inorder(root):
    result = []

    def visit(node):
        if node is None:
            return
        visit(node.left)
        result.append(node.key)
        visit(node.right)

    visit(root)
    return result


root = None
for value in [50, 30, 70, 20, 40, 60, 80]:
    root = insert(root, value)

print(inorder(root))
# [20, 30, 40, 50, 60, 70, 80]

root, deleted = delete_leaf_or_one_child(root, 20)  # Xóa lá.
print(deleted, inorder(root))
# True [30, 40, 50, 60, 70, 80]

# Tạo một nút chỉ có một con: 30 có con phải 40.
root, deleted = delete_leaf_or_one_child(root, 30)
print(deleted, inorder(root))
# True [40, 50, 60, 70, 80]

# Xóa lá 40 để root 50 chỉ còn con phải 70.
root, deleted = delete_leaf_or_one_child(root, 40)
print(deleted, inorder(root))
# True [50, 60, 70, 80]

# Xóa root 50: gốc mới là 70.
root, deleted = delete_leaf_or_one_child(root, 50)
print(deleted, inorder(root))
# True [60, 70, 80]
~~~

### Vì sao phải gán lại root?

Lời gọi `delete_leaf_or_one_child(root, key)` có thể trả về:

- `None` nếu nút duy nhất trong cây bị xóa.
- Một nút con nếu gốc cũ có đúng một con.
- Chính gốc cũ nếu xóa một nút sâu hơn hoặc không tìm thấy khóa.

Nếu gọi hàm mà không nhận giá trị trả về, biến root bên ngoài vẫn giữ tham chiếu tới **gốc cũ**, có thể là nút đã bị xóa. Do đó, luôn viết:

~~~python
root, deleted = delete_leaf_or_one_child(root, key)
~~~

**Lưu ý về phạm vi:** hàm này cố ý từ chối nút có hai con thay vì âm thầm bỏ một cây con. Khi hoàn thiện API xóa BST đầy đủ, nhánh đó sẽ được xử lý bằng successor hoặc predecessor.

## 8. Cài đặt Python lặp: giữ cha và thay liên kết

Một cách khác là tìm target bằng vòng lặp, giữ cha của nó. Sau đó xác định con duy nhất và cập nhật đúng liên kết.

~~~python
def delete_leaf_or_one_child_iterative(root, key):
    parent = None
    target = root

    # Tìm target và parent.
    while target is not None and target.key != key:
        parent = target
        if key < target.key:
            target = target.left
        else:
            target = target.right

    if target is None:
        return root, False

    if target.left is not None and target.right is not None:
        raise ValueError("Nút có hai con: cần thuật toán thay thế riêng")

    child = target.left if target.left is not None else target.right

    if parent is None:
        # target chính là root.
        root = child
    elif parent.left is target:
        parent.left = child
    else:
        # Trong BST hợp lệ, target phải là parent.right.
        parent.right = child

    # Tách target khỏi cây trước khi trả về.
    target.left = None
    target.right = None
    return root, True
~~~

Trong cài đặt trên, phép kiểm tra `parent.left is target` dùng **định danh đối tượng**, không so sánh khóa. Vì target đã được tìm thấy từ một trong hai liên kết của parent, nếu không phải con trái thì nó là con phải. Trong mã kiểm tra nghiêm ngặt, có thể thêm nhánh xác nhận `parent.right is target` và báo lỗi nếu liên kết cha–con bị sai.

### So sánh đệ quy và lặp

| Tiêu chí | Đệ quy trả về root mới | Lặp giữ parent |
| --- | --- | --- |
| Cách cập nhật con trái/phải | Cha gán giá trị trả về từ lời gọi đệ quy | Tự kiểm tra target là con trái hay phải |
| Xóa root | Bên gọi nhận root mới | Nhánh `parent is None` cập nhật root |
| Bộ nhớ phụ | O(h) stack lời gọi | O(1) tham chiếu |
| Dễ đọc | Gần với định nghĩa đệ quy của BST | Rõ từng bước liên kết |
| Cây lệch rất sâu | Có nguy cơ vượt giới hạn đệ quy | Không dùng stack đệ quy |

Hai phiên bản giả định BST **không chứa khóa trùng** và chỉ xử lý nút có tối đa một con. Chúng trả lại cờ deleted để bên gọi phân biệt “không tìm thấy” với “đã xóa”.

## 9. Cài đặt C: dùng con trỏ tới liên kết cần thay

Trong C, ta có thể tránh lưu riêng cha bằng cách giữ **con trỏ tới vị trí đang trỏ tới nút** (`Node **link`). Ban đầu đó là địa chỉ biến root; khi đi trái/phải, nó lần lượt trở thành địa chỉ trường left/right của nút cha.

~~~c
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct Node {
    int key;
    struct Node *left;
    struct Node *right;
} Node;

typedef enum {
    BST_NOT_FOUND,
    BST_DELETED,
    BST_REQUIRES_TWO_CHILDREN
} DeleteStatus;

static DeleteStatus delete_leaf_or_one_child(Node **root, int key) {
    if (root == NULL) {
        return BST_NOT_FOUND;
    }

    /* link luôn trỏ tới biến root hoặc trường left/right của cha. */
    Node **link = root;
    while (*link != NULL && (*link)->key != key) {
        if (key < (*link)->key) {
            link = &(*link)->left;
        } else {
            link = &(*link)->right;
        }
    }

    if (*link == NULL) {
        return BST_NOT_FOUND;
    }

    Node *target = *link;
    if (target->left != NULL && target->right != NULL) {
        return BST_REQUIRES_TWO_CHILDREN;
    }

    /* Lá: child == NULL; một con: child là cây con còn lại. */
    Node *child = (target->left != NULL)
                    ? target->left
                    : target->right;

    *link = child;   /* Nối cha (hoặc root) với replacement. */
    free(target);    /* Chỉ giải phóng nút target, không free child. */
    return BST_DELETED;
}

static Node *new_node(int key) {
    Node *node = malloc(sizeof *node);
    if (node == NULL) {
        return NULL;
    }
    node->key = key;
    node->left = NULL;
    node->right = NULL;
    return node;
}

static bool insert(Node **root, int key) {
    Node **link = root;
    while (*link != NULL) {
        if (key < (*link)->key) {
            link = &(*link)->left;
        } else if (key > (*link)->key) {
            link = &(*link)->right;
        } else {
            return false; /* Không cho phép khóa trùng. */
        }
    }

    *link = new_node(key);
    return *link != NULL;
}

static void inorder(const Node *root) {
    if (root == NULL) {
        return;
    }
    inorder(root->left);
    printf("%d ", root->key);
    inorder(root->right);
}

static void destroy(Node *root) {
    if (root == NULL) {
        return;
    }
    destroy(root->left);
    destroy(root->right);
    free(root);
}

int main(void) {
    Node *root = NULL;
    const int values[] = {50, 30, 70, 20, 40, 60, 80};
    const size_t count = sizeof values / sizeof values[0];

    for (size_t i = 0; i < count; ++i) {
        if (!insert(&root, values[i])) {
            destroy(root);
            return EXIT_FAILURE;
        }
    }

    puts("Before:");
    inorder(root);
    puts("");

    DeleteStatus status = delete_leaf_or_one_child(&root, 20);
    printf("Delete leaf 20: %d\n", (int)status);
    inorder(root);
    puts("");

    /* Sau khi xóa 20, nút 30 chỉ còn con phải 40. */
    status = delete_leaf_or_one_child(&root, 30);
    printf("Delete one-child node 30: %d\n", (int)status);
    inorder(root);
    puts("");

    /* Xóa lá 40 để root 50 chỉ còn con phải 70. */
    status = delete_leaf_or_one_child(&root, 40);
    printf("Delete leaf 40: %d\n", (int)status);
    inorder(root);
    puts("");

    /* Xóa root 50; link lúc này chính là &root, child là nút 70. */
    status = delete_leaf_or_one_child(&root, 50);
    printf("Delete root 50: %d\n", (int)status);
    inorder(root);
    puts("");

    destroy(root);
    return EXIT_SUCCESS;
}
~~~

### Vì sao Node** xử lý được root?

Khi bắt đầu, `link = root` nghĩa là link trỏ tới biến lưu gốc. Nếu target là root, phép gán `*link = child` thực chất cập nhật biến root. Nếu target là con trái của P, sau khi đi theo nhánh trái, link trỏ tới `P.left`; tương tự với con phải. Vì vậy, **cùng một câu lệnh thay liên kết** xử lý cả gốc và nút bên trong.

**Quản lý bộ nhớ:** `free(target)` giải phóng đúng nút bị xóa. Không giải phóng child vì child cùng toàn bộ cây con của nó vẫn được giữ trong BST. Sau `free`, không được đọc target hoặc dùng con trỏ cũ trỏ vào nó.

Ví dụ này dùng khóa int, không cho phép khóa trùng, không lưu parent pointer và giả định cây không bị nhiều luồng sửa đồng thời. Mã sản phẩm cần quy định thêm quyền sở hữu node, đồng bộ, và cách xử lý khi bộ nhớ được quản lý bởi arena/pool thay vì malloc/free.

## 10. Nếu nút có liên kết parent: phải cập nhật hai phía

Một số BST lưu thêm trường `parent` để đi ngược từ nút lên cha mà không cần tìm lại từ gốc. Khi xóa nút một con, ngoài việc cập nhật liên kết từ cha tới child, phải cập nhật **parent của child**.

Ví dụ target T là con trái của P và có con duy nhất C:

~~~text
Trước:
P.left = T
T.left = C
C.parent = T

Sau:
P.left = C
C.parent = P
~~~

Nếu target là gốc, child trở thành root và **parent của child phải là null**:

~~~text
Trước: root = T, T.right = C, C.parent = T
Sau:   root = C, C.parent = null
~~~

Nếu target là lá, chỉ cần bỏ liên kết từ cha; không có child để cập nhật parent. Nếu target là nút duy nhất, root thành null.

### Mã giả với parent pointer

~~~text
replace_node(target, child):
    parent = target.parent

    nếu parent == null:
        root = child
    ngược lại nếu parent.left == target:
        parent.left = child
    ngược lại:
        parent.right = child

    nếu child != null:
        child.parent = parent

    target.left = null
    target.right = null
    target.parent = null
~~~

Quy trình tìm target và xác nhận target có tối đa một con giống các phần trước. Sau khi chọn child, gọi `replace_node`. Nếu cấu trúc có thêm metadata như số nút trong cây con, chiều cao hoặc cân bằng, phải cập nhật các giá trị đó theo đường tổ tiên; **chỉ sửa parent/child pointer chưa đủ** cho các biến thể BST có metadata.

## 11. Chứng minh tính đúng đắn của phép nối

Ta chứng minh thao tác thay target bằng replacement giữ được bất biến BST, giả sử trước khi xóa cây là BST hợp lệ và các khóa phân biệt.

### Trường hợp 1: target là lá

Target không có cây con. Bỏ liên kết từ cha tới target chỉ loại đúng khóa target. Không có khóa nào khác bị di chuyển hoặc đổi vị trí. Mọi quan hệ thứ tự giữa các nút còn lại giữ nguyên. Nếu target là root duy nhất, kết quả là cây rỗng, cũng là BST hợp lệ.

### Trường hợp 2: target chỉ có con trái C

Gọi khóa target là x. Vì C là cây con trái, mọi khóa trong C nhỏ hơn x. Nếu target có cha p và target là con trái của p, trước khi xóa mọi khóa trong toàn bộ target nằm trong khoảng giá trị được phép ở cây trái của p. C là tập con của target nên vẫn nằm trong khoảng đó. Nếu target là con phải của p, tương tự mọi khóa trong C vẫn nằm trong khoảng bên phải p. Các quan hệ bên trong C không đổi khi ta nối C lên vị trí target.

### Trường hợp 3: target chỉ có con phải C

Tương tự, mọi khóa trong C lớn hơn x. Khi C được đưa lên vị trí target, nó vẫn nằm trong cùng giới hạn do các tổ tiên áp đặt. Quan hệ BST bên trong C được giữ nguyên.

### Kết luận

Trong cả ba trường hợp, khóa target bị loại bỏ, mọi nút còn lại vẫn có đúng vị trí tương đối theo bất biến, và root/liên kết cha được cập nhật để cây còn lại truy cập được. Do đó, phép **thay target bằng cây con duy nhất hoặc null** là đúng cho nút có không quá một con.

### Vì sao không áp dụng thẳng cho nút hai con?

Nếu target có cả cây con trái L và cây con phải R, không thể nối đồng thời cả hai cây con vào **một** liên kết duy nhất từ cha. Chọn L làm replacement rồi bỏ R sẽ mất dữ liệu; chọn R rồi bỏ L cũng vậy. Trường hợp hai con cần một nút thay thế theo thứ tự — thường là **successor** (nhỏ nhất của cây con phải) hoặc **predecessor** (lớn nhất của cây con trái) — rồi xử lý liên kết của nút thay thế. Đó là một trường hợp riêng của thuật toán xóa BST đầy đủ.

## 12. Khóa trùng và chính sách so sánh

Các thuật toán trong bài dùng quy ước **mỗi khóa xuất hiện tối đa một lần**:

\[
key(left)<key(node)<key(right).
\]

Trong ứng dụng thật, có thể có nhiều bản ghi cùng một khóa. Khi ấy cần chọn chính sách trước khi cài đặt:

| Chính sách | Cách tổ chức | Ảnh hưởng khi xóa |
| --- | --- | --- |
| **Từ chối khóa trùng** | Chỉ chèn khi chưa có khóa | Xóa một khóa duy nhất; mã ví dụ của bài dùng cách này |
| **Gộp giá trị** | Một nút khóa giữ danh sách/counter các bản ghi cùng khóa | Xóa một bản ghi có thể chỉ giảm collection; chỉ bỏ nút khi collection rỗng |
| **Quy định khóa bằng nhau đi về một phía** | Ví dụ khóa bằng nhau luôn đi phải | Phải giữ nhất quán khi tìm, chèn, xóa và khi tái cấu trúc |
| **Dùng khóa ghép** | So sánh cặp (key, unique_id) | Mỗi bản ghi có khóa thứ tự duy nhất |

Nếu cho phép khóa trùng bằng quy tắc “bằng thì đi phải”, sau khi xóa và nối cây con lên, vẫn phải kiểm tra quy ước cụ thể ấy có được giữ hay không. Các bản sao cùng khóa có thể nằm trong cả những vùng khác nhau tùy định nghĩa bất biến. Cách an toàn là đặc tả **thứ tự toàn phần trên khóa dùng để so sánh**, hoặc lưu các giá trị trùng trong một nút.

**Không dùng phép so sánh bằng nhau không nhất quán.** Ví dụ hàm so sánh xem hai khóa tương đương khi `compare(a,b)==0`; mọi thao tác tìm/chèn/xóa phải dùng cùng một quy tắc. Nếu dùng `==` ở một chỗ và một comparator khác ở chỗ khác, thuật toán có thể không tìm thấy khóa đã lưu.

## 13. Độ phức tạp thời gian và bộ nhớ

Gọi:

- `n` là số nút trong BST.
- `h` là chiều cao cây, tính theo số cạnh từ gốc tới lá sâu nhất.
- `d(v)` là số con trực tiếp của nút v.

Để xóa một khóa, trước hết phải **tìm nút**. Sau khi tìm thấy, phân loại lá/một con và thay liên kết chỉ tốn O(1) thao tác. Vì vậy, tổng thời gian chủ yếu là chi phí tìm kiếm:

\[
\boxed{T_{\text{delete}}=O(h).}
\]

| Hình dạng cây | Chiều cao h | Tìm và xóa |
| --- | --- | --- |
| Cây cân bằng hoặc gần cân bằng | O(log n) | O(log n) |
| Cây hoàn chỉnh | O(log n) | O(log n) |
| Cây lệch thành một đường | O(n) | O(n) |

### Đệ quy và lặp dùng bộ nhớ phụ khác nhau

- Bản **đệ quy** giữ một frame lời gọi cho mỗi mức đường tìm kiếm: bộ nhớ stack phụ **O(h)**.
- Bản **lặp** giữ `parent`, `target` và một vài con trỏ: bộ nhớ phụ **O(1)**.
- Bản thân thao tác nối cây con không cần cấp phát một nút mới.
- Trong C, `free(target)` trả bộ nhớ nút bị xóa về allocator; trong Python, việc thu hồi phụ thuộc tham chiếu còn lại và garbage collector.

### Phân biệt thời gian tìm kiếm với thời gian thu hồi

Nếu nút được giải phóng nhưng bên ngoài còn giữ tham chiếu tới nó, cách quản lý bộ nhớ có thể không thu hồi ngay (Python) hoặc tạo lỗi use-after-free nếu mã C tiếp tục dùng con trỏ. Nếu xóa cả cây con thì đó là một thao tác khác có chi phí O(k) để đi qua và giải phóng k nút; bài này **giữ nguyên cây con duy nhất**, chỉ xóa target.

### Nếu có metadata cây con?

Một BST tăng cường có thể lưu `subtree_size`, chiều cao, số nút theo màu hoặc thông tin tổng hợp khác. Khi target bị bỏ và child thay vị trí, metadata ở các tổ tiên có thể cần cập nhật dọc đường từ parent về root. Chi phí vẫn thường O(h) nếu mỗi nút cập nhật trong O(1), nhưng phải tính riêng cho từng loại metadata.

## 14. Lỗi thường gặp và cách kiểm tra

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Xóa target khỏi bộ nhớ nhưng không bỏ liên kết từ cha | Cha vẫn trỏ tới vùng nhớ đã giải phóng hoặc nút cũ | Cập nhật liên kết trước khi thu hồi target |
| Xóa nút lá nhưng không phân biệt con trái/phải | Bỏ nhầm nhánh của cha | Xác định chính xác liên kết đang trỏ tới target |
| Xóa nút một con bằng cách đặt liên kết thành null | Làm mất toàn bộ cây con còn lại | Nối cha trực tiếp với child duy nhất |
| Chỉ sửa parent mà quên root | Biến root vẫn trỏ tới nút đã xóa | Xử lý riêng khi target là root hoặc dùng liên kết root như Node** |
| Nối child nhưng quên cập nhật child.parent | Hai hướng liên kết không nhất quán | Nếu có parent pointer, cập nhật cả hai phía |
| Gọi hàm đệ quy nhưng bỏ qua root trả về | Gốc cũ không được thay bằng child/null | Gán lại root từ kết quả delete |
| Free cả target và child | Mất cây con phải được giữ lại | Chỉ thu hồi target; child được nối vào cây |
| Cố dùng thuật toán một con cho nút hai con | Mất một trong hai cây con | Từ chối hoặc chuyển sang thuật toán successor/predecessor |
| Không tìm thấy khóa nhưng vẫn sửa liên kết | Cây bị thay đổi dù không có target | Chỉ cập nhật sau khi tìm thấy target |
| Không xác định chính sách khóa trùng | Tìm/xóa có thể tác động nhầm bản ghi | Quy định unique, collection, khóa ghép hoặc comparator |
| Dùng tham chiếu tới nút sau khi free | Undefined behavior/use-after-free | Không dùng target sau khi thu hồi bộ nhớ |
| Quên cập nhật metadata cây con | Kích thước/chiều cao cache sai | Cập nhật dọc đường tổ tiên |

### Checklist sau mỗi lần xóa

1. Khóa cần xóa không còn được tìm thấy.
2. Mọi khóa còn lại vẫn tìm được đúng một lần theo chính sách khóa đã chọn.
3. Duyệt inorder cho ra dãy tăng nghiêm ngặt nếu BST không cho phép khóa trùng.
4. Nút cha của mỗi con (nếu lưu parent) trỏ về đúng cha.
5. Root mới đúng khi xóa root; cây rỗng có root = null.
6. Khi xóa nút một con, toàn bộ cây con duy nhất vẫn còn truy cập được.
7. Số nút giảm đúng một nếu thao tác thành công, không đổi nếu không tìm thấy.
8. Không còn liên kết tới target đã giải phóng.

### Dùng inorder để kiểm tra bất biến

Với BST có khóa phân biệt, duyệt inorder phải trả về dãy **tăng dần nghiêm ngặt**. Ví dụ trước khi xóa:

~~~text
20, 30, 40, 50, 60, 70, 80
~~~

Sau khi xóa lá 20:

~~~text
30, 40, 50, 60, 70, 80
~~~

Sau khi xóa nút một con 30:

~~~text
40, 50, 60, 70, 80
~~~

Kiểm tra inorder rất hữu ích nhưng **chưa đủ** để phát hiện mọi lỗi liên kết: một cây có thể có đường duyệt cho ra dãy tăng nhưng vẫn có nút không thể truy cập từ root hoặc parent pointer sai. Nên kiểm tra thêm số nút, tính liên thông, không chu trình và quan hệ parent-child.

## 15. Bài tập tự kiểm tra

### Bài 1 — Xóa nút lá bên trái

Cho BST:

~~~text
        40
       /  \
     20    60
    / \    /
  10  30  50
~~~

Xóa khóa 10. Nút nào thay đổi liên kết? Inorder sau xóa là gì?

**Đáp án:** 10 là con trái của 20 và là lá. Đặt `20.left = null`. Inorder: **20, 30, 40, 50, 60**.

### Bài 2 — Xóa nút lá bên phải

Với cùng cây ở bài 1, xóa khóa 30. Cần sửa liên kết nào?

**Đáp án:** 30 là con phải của 20 và là lá. Đặt `20.right = null`. Không thay đổi liên kết tới 10 hoặc các nhánh khác.

### Bài 3 — Xóa nút chỉ có con trái

Cho cây:

~~~text
       50
      /
    30
   /
  20
~~~

Xóa 30. Root có đổi không? Cây còn lại thế nào?

**Đáp án:** Root vẫn là 50. Nối `50.left` trực tiếp tới 20. Cây còn 50 với cây con trái gốc 20.

### Bài 4 — Xóa nút chỉ có con phải

Cho cây:

~~~text
       50
      /
    30
      \
       40
~~~

Xóa 30. Vì sao 40 có thể trở thành con trái của 50?

**Đáp án:** 30 nằm trong cây con trái của 50 nên mọi khóa trong cây con của 30 đều nhỏ hơn 50. 40 vốn là con phải của 30 và lớn hơn 30; sau khi nối lên vị trí 30, nó vẫn thỏa giới hạn nhỏ hơn 50. Nối `50.left = 40`.

### Bài 5 — Xóa root là lá

BST chỉ có một nút 25. Sau khi xóa 25, giá trị root phải là gì?

**Đáp án:** `null` (Python `None`, C `NULL`). Cây trở thành rỗng.

### Bài 6 — Xóa root có một con

BST có root 40 và chỉ có con phải 60; 60 có con trái 50. Xóa 40. Root mới là nút nào và cây con nào được giữ?

**Đáp án:** Root mới là **60**; cây con trái của 60 vẫn là 50. Không cần di chuyển 50 hoặc thay đổi quan hệ nội bộ của cây con 60.

### Bài 7 — Xác định số con trước khi xóa

Một nút T có `left = null` và `right = R`. Đây là loại nút nào? Replacement là gì?

**Đáp án:** T có **một con**, cụ thể là con phải R. Replacement chính là **R**; nối liên kết cha (hoặc root) tới R.

### Bài 8 — Không tìm thấy khóa

Một BST không chứa khóa 99. Sau lời gọi xóa 99, những liên kết và số nút phải thay đổi thế nào?

**Đáp án:** Không liên kết nào thay đổi; số nút giữ nguyên. API có thể trả `False`, `NOT_FOUND` hoặc một trạng thái tương đương.

### Bài 9 — Vì sao không free child?

Trong C, target có một con C. Sau khi gán `*link = C`, tại sao chỉ gọi `free(target)` mà không gọi `free(C)`?

**Đáp án:** C cùng cây con của nó vẫn là phần dữ liệu cần giữ trong BST. `*link = C` đã nối nó vào đúng vị trí; free(C) sẽ giải phóng nhầm cây con và để lại liên kết treo.

### Bài 10 — Parent pointer

P là cha của T; T chỉ có con phải C. Sau khi xóa T, các liên kết nào cần cập nhật?

**Đáp án:** Liên kết của P tới T được thay bằng C (đúng phía trái/phải mà T đang chiếm); đồng thời `C.parent = P`. Sau đó tách các liên kết của T nếu cần.

### Bài 11 — Độ phức tạp

Một BST có n nút nhưng được tạo bằng cách chèn khóa tăng dần, tạo thành một đường lệch. Xóa nút cuối mất bao nhiêu thời gian trong trường hợp xấu? Vì sao?

**Đáp án:** **O(n)** vì chiều cao h có thể n−1 và phải đi từ root qua gần toàn bộ đường để tìm nút cuối. Phần sửa liên kết sau khi tìm chỉ O(1).

### Bài 12 — Cây có hai con

Một nút T có cả left và right. Vì sao không được dùng luôn công thức replacement = left nếu có, nếu không thì right?

**Đáp án:** Cả hai cây con đều chứa dữ liệu phải giữ. Chọn left sẽ bỏ mất right; chọn right sẽ bỏ mất left. Cần bước thay thế bằng successor/predecessor để hợp nhất hai phía mà vẫn giữ thứ tự BST.

### Bài 13 — Chính sách khóa trùng

Một BST lưu nhiều bản ghi cùng mã khách hàng. Một nút giữ danh sách các bản ghi cùng khóa. Khi xóa một bản ghi nhưng danh sách vẫn còn phần tử, có nên xóa nút BST không?

**Đáp án:** Không. Chỉ xóa bản ghi khỏi collection trong nút. Chỉ khi collection rỗng mới cần loại bỏ nút khóa khỏi BST.

---

**Ghi nhớ:** Với nút BST có **0 con**, xóa bằng cách thay liên kết cha (hoặc root) bằng **null**. Với nút có **1 con**, thay liên kết ấy bằng **chính cây con duy nhất**. Nếu nút bị xóa là root, phải cập nhật root; nếu lưu parent pointer, phải cập nhật cả liên kết con và parent của child. Tìm kiếm tốn **O(h)**, bước nối lại liên kết **O(1)**; cây cân bằng thường cho O(log n), cây lệch có thể O(n). Luôn giữ bất biến thứ tự BST, chính sách khóa trùng và quyền sở hữu bộ nhớ nhất quán.
