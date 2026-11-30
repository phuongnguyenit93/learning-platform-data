# Chèn nút mới và chính sách xử lý khóa trùng

## 1. Vì sao chèn trong cây tìm kiếm nhị phân cần một chính sách rõ ràng?

Một **cây tìm kiếm nhị phân** (*Binary Search Tree — BST*) lưu các khóa theo quan hệ thứ tự. Nhờ bất biến giữa khóa ở nút cha và các cây con, thao tác tìm kiếm không cần quét mọi nút: tại mỗi bước, ta quyết định đi sang trái hoặc phải.

Khi chèn một khóa mới, mục tiêu là **đặt khóa vào đúng vị trí lá** sao cho bất biến BST vẫn được giữ. Nhưng trước khi tạo nút, thuật toán phải trả lời một câu hỏi quan trọng: **nếu khóa đã có trong cây thì làm gì?**

Tùy ngữ nghĩa dữ liệu, khóa trùng có thể:

- Bị từ chối hoặc bỏ qua, nếu BST đang biểu diễn một **tập hợp** (*set*).
- Làm tăng bộ đếm tại nút hiện có, nếu BST biểu diễn **đa tập** (*multiset*).
- Cập nhật giá trị, nếu BST biểu diễn **ánh xạ** (*map/dictionary*).
- Được lưu trong một danh sách giá trị tại nút khóa, nếu một khóa có nhiều bản ghi.
- Được phân biệt bằng khóa phụ duy nhất, nếu từng bản ghi trùng khóa chính vẫn cần một vị trí riêng.

Không có một chính sách “đúng cho mọi BST”. Chính sách phải phù hợp với **bất biến thứ tự, phép tìm kiếm, xóa, duyệt và các phép cân bằng cây**.

Trong chương **Cây tìm kiếm nhị phân** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này tập trung vào thao tác chèn và cách xử lý khóa trùng. Kiến thức liên hệ trực tiếp với cây cơ bản, duyệt cây, độ sâu, chiều cao, stack đệ quy và độ phức tạp thời gian–bộ nhớ để chọn cấu trúc phù hợp bên cạnh mảng, danh sách liên kết, stack, queue, bảng băm, heap và đồ thị.

**Sau bài học, bạn có thể:**

1. Phát biểu bất biến BST bằng quan hệ thứ tự nghiêm ngặt.
2. Theo dõi đường tìm vị trí chèn và giải thích vì sao nút mới được thêm ở lá.
3. Cài đặt chèn đệ quy và lặp, phân tích chi phí theo chiều cao cây.
4. So sánh các chính sách khóa trùng và chọn chính sách theo set, multiset hoặc map.
5. Nhận biết vì sao quy tắc “đẩy khóa bằng nhau về một phía” cần được xem xét cẩn thận khi xoay cây cân bằng.
6. Kiểm thử bất biến thứ tự, số lượng khóa và hành vi cập nhật.

## 2. Bất biến của cây tìm kiếm nhị phân

Với mỗi nút `u` có khóa `u.key`, BST phải bảo đảm:

- Mọi khóa trong cây con trái của `u` **nhỏ hơn** `u.key`.
- Mọi khóa trong cây con phải của `u` **lớn hơn** `u.key`.
- Quy tắc này áp dụng cho **toàn bộ cây con**, không chỉ hai nút con trực tiếp.

Viết theo khoảng giá trị:

\[
\forall x\in left(u),\quad x.key<u.key
\]
\[
\forall y\in right(u),\quad y.key>u.key.
\]

Đây là BST **không lưu khóa trùng dưới dạng nút riêng**. Nếu cần khóa trùng, ta phải định nghĩa rõ phần mở rộng của bất biến.

### 2.1. Ví dụ một BST hợp lệ

```text
                 8
               /   \
              3     10
             / \      \
            1   6      14
               / \     /
              4   7   13
```

Tại nút `8`, mọi khóa ở cây trái nhỏ hơn 8 và mọi khóa ở cây phải lớn hơn 8. Tại nút `3`, các khóa `1, 4, 6, 7` thuộc cây con trái của `8` nhưng vẫn phải thỏa quy tắc cục bộ của nút `3`: `1` nằm trái, `4, 6, 7` nằm phải.

**Lỗi thường gặp:** chỉ kiểm tra `left.key < node.key < right.key` ở từng nút mà quên ràng buộc từ tổ tiên. Một nút có thể nhỏ hơn cha trực tiếp nhưng vẫn vi phạm giới hạn do một tổ tiên đặt ra.

### 2.2. Khóa cần có quan hệ thứ tự nhất quán

Thuật toán BST dựa trên khả năng so sánh khóa. Với khóa tổng quát, cần một quan hệ thứ tự:

- Có thể xác định khóa nào nhỏ hơn khóa nào.
- Có tính bắc cầu.
- So sánh nhất quán qua mọi lần chèn và tìm.
- Nếu hai khóa được coi là tương đương theo comparator, thuật toán phải áp dụng chính sách khóa trùng đã chọn.

Trong ví dụ Python, ta dùng `key < node.key` và `key > node.key`; nếu cả hai đều sai, coi hai khóa là tương đương theo thứ tự đang dùng. Điều này giả định đầu vào có **thứ tự toàn phần phù hợp**. Ví dụ số thực `NaN` có quan hệ so sánh đặc biệt: cả `<`, `>` và `==` với chính nó đều sai, nên không nên đưa `NaN` vào BST số học nếu chưa định nghĩa quy tắc riêng.

## 3. Ý tưởng chèn: đi theo bất biến tới vị trí rỗng

Giả sử cây hiện tại có gốc `8`, ta muốn chèn khóa `5`:

1. So sánh `5` với `8`: nhỏ hơn, đi trái.
2. Tới nút `3`: `5` lớn hơn, đi phải.
3. Tới nút `6`: `5` nhỏ hơn, đi trái tới nút `4`.
4. Tại nút `4`, `5` lớn hơn và con phải đang rỗng; tạo nút `5` tại đó.

```text
Trước:

                 8
               /   \
              3     10
             / \      \
            1   6      14
               / \     /
              4   7   13

Đường tìm vị trí: 8 → 3 → 6 → 4 → right (rỗng)

Sau khi chèn 5:

                 8
               /   \
              3     10
             / \      \
            1   6      14
               / \     /
              4   7   13
               \
                5
```

Nút mới luôn được đặt tại một liên kết con đang rỗng. Do đường tìm kiếm đã chọn trái/phải theo mọi tổ tiên, vị trí rỗng đó nằm trong khoảng hợp lệ của khóa mới.

### 3.1. Vì sao chèn ở lá bảo toàn BST?

Giả sử ta đi từ gốc xuống theo các phép so sánh:

- Mỗi lần đi trái tại nút có khóa `p`, khóa mới `k` thỏa `k < p`.
- Mỗi lần đi phải tại nút có khóa `q`, khóa mới `k` thỏa `k > q`.

Vì vậy, khi tới vị trí rỗng, `k` đã thỏa mọi giới hạn do các tổ tiên trên đường đi đặt ra. Gắn nút mới vào liên kết trái hoặc phải cuối cùng giữ bất biến toàn cục.

### 3.2. Không chèn bằng cách nối vào vị trí bất kỳ

Nếu thêm một nút mới làm con trái của một nút bất kỳ mà không xét tất cả tổ tiên, BST có thể bị hỏng. **Chèn phải đi qua đúng quy trình so sánh từ gốc**, hoặc dùng một vị trí được chứng minh tương đương bởi cấu trúc hiện tại.

## 4. Chèn đệ quy

Đệ quy mô tả trực tiếp định nghĩa BST:

```text
INSERT(node, key):
    nếu node là rỗng:
        trả về nút mới chứa key

    nếu key < node.key:
        node.left = INSERT(node.left, key)
    ngược lại nếu key > node.key:
        node.right = INSERT(node.right, key)
    ngược lại:
        xử lý khóa trùng theo chính sách đã chọn

    trả về node
```

**Trường hợp cơ sở** là liên kết rỗng. Khi đó vị trí đã được xác định và có thể tạo nút. Mỗi lời gọi không rỗng đi xuống đúng một cây con, nên độ sâu lời gọi tỷ lệ với đường tìm kiếm.

### 4.1. Cài đặt BST tập hợp: bỏ qua khóa trùng

Với ngữ nghĩa **set**, mỗi khóa chỉ xuất hiện một lần. Nếu khóa đã tồn tại, `insert` không thay đổi cây:

```python
class Node:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None


def insert_set(node, key):
    if node is None:
        return Node(key), True

    if key < node.key:
        node.left, inserted = insert_set(node.left, key)
        return node, inserted

    if key > node.key:
        node.right, inserted = insert_set(node.right, key)
        return node, inserted

    # Khóa tương đương đã có: giữ nguyên cây.
    return node, False


root = None
for key in (8, 3, 10, 1, 6, 14, 4, 7, 13):
    root, inserted = insert_set(root, key)

root, inserted_again = insert_set(root, 6)
print(inserted_again)  # False
```

Hàm trả `(root, inserted)` để người gọi biết khóa có được thêm mới hay không. Nếu khóa trùng, `inserted=False`, không tạo nút và không tăng số lượng phần tử phân biệt.

### 4.2. Cập nhật gốc sau lời gọi

Một lời gọi đệ quy có thể tạo gốc mới nếu cây đang rỗng. Vì vậy cần gán lại:

```python
root, inserted = insert_set(root, 12)
```

Nếu bỏ phép gán `root = ...` ở trường hợp cây ban đầu rỗng, nút mới không được giữ làm gốc. Với cây không rỗng, các lời gọi thường trả lại nút gốc cũ của cây con sau khi cập nhật liên kết.

## 5. Chèn lặp bằng vòng lặp

Có thể thực hiện cùng đường tìm kiếm bằng vòng lặp, không dùng call stack:

```text
INSERT_ITERATIVE(root, key):
    nếu root rỗng:
        root = nút mới(key)
        trả root, true

    current = root

    lặp:
        nếu key < current.key:
            nếu current.left rỗng:
                current.left = nút mới(key)
                trả root, true
            current = current.left

        ngược lại nếu key > current.key:
            nếu current.right rỗng:
                current.right = nút mới(key)
                trả root, true
            current = current.right

        ngược lại:
            xử lý khóa trùng
            trả root, false
```

### 5.1. Cài đặt Python

```python
def insert_set_iterative(root, key):
    if root is None:
        return Node(key), True

    current = root
    while True:
        if key < current.key:
            if current.left is None:
                current.left = Node(key)
                return root, True
            current = current.left

        elif key > current.key:
            if current.right is None:
                current.right = Node(key)
                return root, True
            current = current.right

        else:
            return root, False
```

Phiên bản lặp không tạo frame đệ quy theo chiều cao. Nó dùng một số biến như `current`, và có thể thêm `parent` nếu cần thao tác với nút cha. Vì vậy bộ nhớ phụ cho đường tìm kiếm là `O(1)`, chưa tính nút mới được cấp phát.

### 5.2. Khi nào cần lưu nút cha?

Nếu nút không có con trỏ `parent`, khi chèn có thể lưu:

- `parent`: nút ngay trước `current`.
- `side`: vị trí con trái hay con phải cần gắn.

Trong ví dụ trên, ta gắn nút mới trực tiếp khi thấy liên kết con rỗng, nên không cần lưu cha riêng. Nhưng khi triển khai phép xoay cây, cập nhật cha hoặc xóa nút, con trỏ cha hay một ngăn xếp đường đi có thể hữu ích.

## 6. Chính sách khóa trùng: chọn theo ngữ nghĩa dữ liệu

Trước khi chọn cách lưu, hãy xác định **“trùng” có nghĩa là gì**. Với BST, hai khóa được coi là trùng nếu comparator xem chúng tương đương, hoặc theo quy tắc equality mà cấu trúc quy định.

| Ngữ nghĩa | Khi gặp khóa đã tồn tại | Số nút cho một khóa tương đương |
| --- | --- | ---: |
| Set | Bỏ qua hoặc báo lỗi | 1 |
| Multiset | Tăng bộ đếm | 1 |
| Map | Cập nhật giá trị | 1 |
| Một khóa, nhiều bản ghi | Thêm bản ghi vào bucket/list tại nút | 1 |
| Mỗi bản ghi là một mục riêng | Dùng khóa phụ để tạo thứ tự toàn phần | Có thể nhiều |

Chính sách phải được áp dụng thống nhất trong **insert, search, delete, traversal, size, rank/select và các phép cân bằng** nếu có.

## 7. Chính sách A: từ chối hoặc bỏ qua khóa trùng

Đây là lựa chọn tự nhiên khi BST biểu diễn một **set**:

- **Bỏ qua:** nếu khóa đã có, giữ cây nguyên trạng và báo `False`.
- **Từ chối:** ném ngoại lệ hoặc trả mã lỗi để người gọi biết thao tác không hợp lệ.

Hai cách đều giữ bất biến “mỗi khóa tương đương xuất hiện tối đa một lần”. Khác nhau ở hợp đồng API.

Ví dụ:

```python
root = None
for key in (8, 3, 10, 3):
    root, inserted = insert_set(root, key)
    print(key, inserted)

# 8 True
# 3 True
# 10 True
# 3 False
```

**Không tăng `size` khi bỏ qua khóa trùng.** Nếu `size` đếm số nút, nó phải luôn bằng số khóa phân biệt được lưu.

### 7.1. Khi nào bỏ qua, khi nào báo lỗi?

- Dữ liệu đến từ nguồn có thể gửi lại cùng một sự kiện (retry), bỏ qua trùng có thể làm thao tác **idempotent**.
- Nếu trùng cho thấy vi phạm khóa duy nhất của nghiệp vụ, báo lỗi giúp phát hiện vấn đề sớm.
- Nếu ứng dụng cần phân biệt “đã tồn tại” và “được thêm”, trả boolean hoặc enum rõ ràng.

## 8. Chính sách B: lưu số lần xuất hiện (multiset)

Một **multiset** cho phép một giá trị xuất hiện nhiều lần nhưng không cần tạo một nút riêng cho mỗi lần. Mỗi nút lưu:

- `key`: giá trị.
- `count`: số lần xuất hiện của khóa đó.
- `left`, `right`: các cây con chứa khóa nhỏ hơn/lớn hơn.

Bất biến thứ tự vẫn nghiêm ngặt giữa các **khóa phân biệt**; `count` luôn là số nguyên dương.

### 8.1. Chèn vào multiset

```text
INSERT_MULTISET(node, key):
    nếu node rỗng:
        trả về Node(key, count=1), true

    nếu key < node.key:
        chèn vào cây trái
    nếu key > node.key:
        chèn vào cây phải
    nếu tương đương:
        node.count = node.count + 1
        trả node, false

    trả node và thông tin có tạo khóa phân biệt mới hay không
```

Khi gặp khóa trùng, **không đi trái hoặc phải để tạo một nút khác**. Ta tăng `count` ngay tại nút đang có.

### 8.2. Cài đặt Python

```python
class MultiNode:
    def __init__(self, key):
        self.key = key
        self.count = 1
        self.left = None
        self.right = None


def insert_multiset(node, key):
    if node is None:
        return MultiNode(key), True

    if key < node.key:
        node.left, created = insert_multiset(node.left, key)
        return node, created

    if key > node.key:
        node.right, created = insert_multiset(node.right, key)
        return node, created

    node.count += 1
    return node, False


root = None
distinct_size = 0
total_size = 0

for key in (5, 2, 8, 5, 5, 7):
    root, created = insert_multiset(root, key)
    total_size += 1
    if created:
        distinct_size += 1

print(total_size)     # 6 lần xuất hiện
print(distinct_size)  # 4 khóa phân biệt
```

### 8.3. Hai cách đếm kích thước

Với multiset cần phân biệt:

- `total_size`: tổng số lần xuất hiện, bằng tổng `count` trên mọi nút.
- `distinct_size`: số khóa phân biệt, bằng số nút.

Ví dụ các giá trị `5, 2, 8, 5, 5, 7`:

```text
        5 (count=3)
       / \
  2 (1)   8 (1)
          /
        7 (1)

total_size    = 3 + 1 + 1 + 1 = 6
distinct_size = 4 nút
```

Nếu API chỉ có một hàm `len`, phải quyết định nó trả số **lần xuất hiện** hay số **khóa phân biệt**. Không để tên `size` mơ hồ trong code.

### 8.4. Xóa trong multiset cần tôn trọng count

Dù bài tập trung vào chèn, chính sách trùng phải dự đoán được thao tác xóa:

- Nếu `count > 1`, xóa một lần xuất hiện chỉ giảm `count` đi 1; nút vẫn còn.
- Nếu `count == 1`, xóa nút theo thuật toán BST thông thường và giảm số khóa phân biệt.
- Nếu muốn xóa **tất cả** lần xuất hiện, cần một thao tác riêng, giảm `total_size` theo `count` và xóa nút.

Nhờ lưu count tại một nút, các lần lặp không làm tăng chiều cao cây. Chiều cao phụ thuộc số khóa phân biệt và thứ tự chèn các khóa phân biệt, không phụ thuộc trực tiếp số lần xuất hiện.

## 9. Chính sách C: cập nhật giá trị trong map

BST có thể lưu cặp `key → value`. Khóa quyết định đường đi; giá trị được lấy hoặc cập nhật khi tìm thấy khóa.

Khi chèn cặp `(key, value)`:

- Nếu khóa chưa tồn tại: tạo nút mới.
- Nếu khóa đã tồn tại: cập nhật `value` theo chính sách, thường là **giá trị mới thay thế giá trị cũ**.
- Không tạo hai nút cùng khóa và không tăng số khóa phân biệt khi cập nhật.

Ví dụ:

```text
put("user-7", "active")
put("user-3", "pending")
put("user-7", "suspended")

Kết quả:
user-3 → pending
user-7 → suspended

Số khóa phân biệt = 2, không phải 3.
```

Đây là ngữ nghĩa quen thuộc của map/dictionary. Nếu muốn giữ lịch sử các giá trị cũ, nên lưu một danh sách phiên bản hoặc sự kiện tại nút, hoặc dùng một cấu trúc dữ liệu khác cho lịch sử.

## 10. Chính sách D: gom các bản ghi cùng khóa vào một bucket

Trong một số ứng dụng, khóa chính không duy nhất nhưng ta muốn truy vấn tất cả bản ghi theo khóa đó. Có thể dùng một nút cho mỗi khóa phân biệt và lưu danh sách bản ghi:

```text
                 "team-A"
                    |
             ┌──────┴──────┐
             ▼             ▼
          record 1      record 2
             |
          record 3

Nút BST chỉ định vị "team-A";
bucket chứa các bản ghi cùng khóa.
```

Ví dụ:

- Khóa là mã phòng ban; bucket là danh sách nhân viên thuộc phòng ban đó.
- Khóa là ngày; bucket là các sự kiện xảy ra trong ngày.
- Khóa là tên nhóm; bucket là nhiều bản ghi cùng nhóm.

Tìm kiếm khóa vẫn theo chiều cao cây `O(h)`. Lấy **tất cả bản ghi** còn cần duyệt bucket, tốn `O(k)` với `k` là số bản ghi trong bucket. Thêm một bản ghi có thể `O(1)` nếu thêm đầu danh sách, hoặc chi phí khác nếu cần giữ thứ tự.

## 11. Chính sách E: lưu các nút trùng ở một phía

Một số bài học nhập môn quy định:

- Nếu `key < node.key`, đi trái.
- Nếu `key >= node.key`, đi phải.

Hoặc quy tắc ngược lại: khóa bằng nhau luôn đi trái. Cách này giữ được một quy tắc chèn nhất quán trong **BST không xoay** nếu bất biến được phát biểu tương ứng:

- Chính sách trùng phải: mọi khóa ở trái nhỏ hơn khóa nút; mọi khóa ở phải lớn hơn hoặc bằng khóa nút.
- Chính sách trùng trái: mọi khóa ở trái nhỏ hơn hoặc bằng khóa nút; mọi khóa ở phải lớn hơn khóa nút.

### 11.1. Ví dụ trùng luôn đi phải

```text
Chèn lần lượt 5, 3, 5, 7:

        5
       / \
      3   5
           \
            7
```

Các nút `5` thứ hai được đặt ở cây con phải. Tìm khóa `5` có thể dừng ở nút đầu tiên; nếu cần tìm **tất cả** khóa `5`, phải tiếp tục xét vùng có thể chứa khóa tương đương.

### 11.2. Hạn chế khi cây có phép xoay

Quy tắc “khóa bằng nhau luôn nằm bên phải” **không tự động được bảo toàn qua phép xoay cây**.

Ví dụ:

```text
Trước phép xoay trái:

    5
     \
      5

Sau khi xoay trái:

      5
     /
    5
```

Khóa bằng nhau đã chuyển sang **bên trái** nút mới. Vì vậy, bất biến nghiêm ngặt “trùng chỉ được nằm bên phải” bị phá vỡ, dù thứ tự inorder không giảm.

Nếu dùng AVL, Red–Black Tree hoặc BST tự cân bằng khác, các lựa chọn bền vững hơn là:

1. **Gộp count** cho khóa trùng tại một nút.
2. **Gom bucket** các bản ghi có cùng khóa.
3. Dùng **khóa tổng hợp** có thành phần phụ duy nhất để mỗi nút có thứ tự nghiêm ngặt.

Nếu vẫn lưu các nút bằng nhau riêng lẻ và cho phép xoay, phải chọn bất biến tương thích với xoay (ví dụ cho phép bằng nhau ở cả hai phía và bảo đảm inorder không giảm), đồng thời thiết kế `search`, `delete`, `rank` và `select` theo bất biến đó. Không dùng quy tắc trùng một phía rồi giả định nó sẽ luôn đúng sau cân bằng.

## 12. Khóa tổng hợp để giữ từng bản ghi riêng biệt

Khi mỗi bản ghi cần một nút riêng, ta có thể tạo khóa sắp xếp:

\[
composite(record)=(record.primary\_key,\ record.unique\_id).
\]

So sánh từ điển theo cặp:

1. So sánh khóa chính.
2. Nếu khóa chính tương đương, so sánh ID duy nhất.

Ví dụ:

```text
(5, 101) < (5, 205) < (5, 310) < (8, 120)
```

BST lúc này lưu các **khóa tổng hợp khác nhau**, nên bất biến nghiêm ngặt vẫn được giữ:

- Trái nhỏ hơn cặp khóa hiện tại.
- Phải lớn hơn cặp khóa hiện tại.

Để tìm tất cả bản ghi có khóa chính bằng `5`, có thể tìm khoảng:

```text
(5, -∞) ... (5, +∞)
```

hoặc dùng hai phép tìm cận (`lower_bound`/`upper_bound`) nếu BST hỗ trợ truy vấn theo khoảng. Cách này phù hợp với cây cân bằng cần giữ mỗi bản ghi riêng, nhưng cần ID duy nhất và chi phí truy vấn theo khóa chính có thể phải duyệt một khoảng `k` bản ghi.

**Không nên dùng vị trí chèn hoặc địa chỉ bộ nhớ làm tie-breaker nếu chúng không ổn định qua vòng đời dữ liệu.** Một ID duy nhất, bất biến và có thứ tự rõ ràng dễ kiểm soát hơn.

## 13. So sánh chính sách khóa trùng

| Chính sách | Nút cho mỗi khóa tương đương | `size` nên đếm | Tìm tất cả lần xuất hiện | Phù hợp |
| --- | ---: | --- | --- | --- |
| Từ chối/bỏ qua | 1 | Khóa phân biệt | Không áp dụng | Set, khóa duy nhất |
| Count | 1 | Cần phân biệt tổng count và số nút | Đọc `count` | Multiset |
| Cập nhật value | 1 | Khóa phân biệt | Chỉ có giá trị hiện tại | Map |
| Bucket/list | 1 | Khóa hoặc bản ghi, tùy API | Duyệt bucket | Một khóa nhiều bản ghi |
| Khóa tổng hợp | Nhiều | Số bản ghi | Truy vấn khoảng theo khóa chính | Cần giữ từng bản ghi và cân bằng cây |
| Nút trùng một phía | Nhiều | Số nút | Có thể cần duyệt nhiều nhánh | BST đơn giản không xoay, nếu quy tắc được ghi rõ |

**Lựa chọn mặc định thường hợp lý:**

- Set: từ chối hoặc bỏ qua.
- Multiset: dùng count.
- Map: cập nhật value.
- Cây cân bằng lưu nhiều bản ghi trùng khóa chính: bucket hoặc khóa tổng hợp.

Việc lưu các khóa trùng thành nhiều nút riêng lẻ mà không có quy tắc rõ thường khiến tìm kiếm và xóa phức tạp hơn, đồng thời có thể làm cây lệch nhanh.

## 14. Chi phí thời gian và bộ nhớ của thao tác chèn

Gọi:

- `n`: số khóa phân biệt (hoặc số nút, tùy chính sách).
- `h`: chiều cao cây tính bằng cạnh.

Một lần chèn đi theo **một đường từ gốc xuống vị trí rỗng hoặc khóa tương đương**. Vì vậy:

\[
T_{insert}=O(h+1).
\]

Viết gọn `O(h)` khi cây không rỗng và `h` đủ lớn.

| Hình dạng cây | Chiều cao | Chèn/tìm kiếm |
| --- | --- | --- |
| Cây cân bằng | `O(log n)` | `O(log n)` |
| Cây lệch thành chuỗi | `O(n)` | `O(n)` |
| Cây rỗng | 0 cạnh, không có gốc | Chèn gốc mới `O(1)` |

### 14.1. Thời gian kỳ vọng và trường hợp xấu

Nếu các khóa được chèn theo thứ tự ngẫu nhiên phù hợp và không có đối kháng, BST thường có chiều cao kỳ vọng `O(log n)`. Nhưng **BST thường không tự cân bằng**.

Chèn dãy đã tăng:

```text
1, 2, 3, 4, 5

1
 \
  2
   \
    3
     \
      4
       \
        5
```

Tạo cây dạng chuỗi có `h=n-1`; tổng thời gian chèn cả dãy là:

\[
1+2+\cdots+(n-1)=\frac{n(n-1)}{2}=O(n^2).
\]

Nếu dùng AVL hoặc Red–Black Tree, phép chèn có thêm chi phí cập nhật chiều cao/metadata và xoay, nhưng cây được giữ cân bằng để thao tác theo khóa có bảo đảm `O(log n)` trong trường hợp xấu nhất.

### 14.2. Bộ nhớ

- **Nút mới:** `O(1)` bộ nhớ cho một khóa phân biệt.
- **Chèn đệ quy:** call stack phụ `O(h+1)`.
- **Chèn lặp:** `O(1)` biến phụ nếu không lưu đường đi; có thể cần `O(h)` nếu dùng stack đường đi để cân bằng hoặc cập nhật tổ tiên.
- **Count:** mỗi nút có thêm một trường `count`, tức `O(1)` metadata cho mỗi khóa phân biệt.
- **Bucket:** bộ nhớ bổ sung tỷ lệ số bản ghi trùng trong bucket.

Nếu multiset có `N` lần xuất hiện nhưng chỉ `d` khóa phân biệt, cách lưu count dùng `O(d)` nút thay vì `O(N)` nút, ngoài bộ nhớ của bản thân khóa và các metadata.

## 15. Tìm kiếm phải tuân theo cùng chính sách trùng

Với BST chỉ có khóa duy nhất, tìm kiếm:

```text
SEARCH(node, key):
    nếu node rỗng:
        return NOT_FOUND
    nếu key < node.key:
        return SEARCH(node.left, key)
    nếu key > node.key:
        return SEARCH(node.right, key)
    return node
```

Với **count**, tìm kiếm dừng ở nút tương đương và trả `count`.

Với **map**, tìm kiếm dừng ở nút tương đương và trả `value`.

Với **bucket**, tìm kiếm trả bucket hoặc iterator trên các bản ghi.

Với **nút trùng nhiều phía**, tìm kiếm một khóa có thể dừng ở nút tương đương đầu tiên; tìm tất cả cần tiếp tục xét những nhánh có thể chứa khóa bằng nhau theo bất biến không nghiêm ngặt. Điều này có thể tốn hơn một đường `O(h)`.

### 15.1. Ví dụ tìm count

```python
def find_node(root, key):
    current = root
    while current is not None:
        if key < current.key:
            current = current.left
        elif key > current.key:
            current = current.right
        else:
            return current
    return None


node = find_node(root, 5)
if node is not None:
    print(node.count)
```

Đoạn tìm kiếm trên dùng `MultiNode` ở phần multiset. Không dùng nó trực tiếp với nút của BST set nếu lớp `Node` không có trường `count`.

## 16. Kiểm tra bất biến BST sau khi chèn

Một phép kiểm tra tốt không chỉ so sánh nút với con trực tiếp. Nó cần truyền **giới hạn dưới và giới hạn trên** từ tổ tiên xuống:

```text
VALIDATE(node, lower, upper):
    nếu node rỗng:
        return true
    nếu lower tồn tại và node.key <= lower:
        return false
    nếu upper tồn tại và node.key >= upper:
        return false
    return VALIDATE(node.left, lower, node.key)
       và VALIDATE(node.right, node.key, upper)
```

Đây là validator cho **BST khóa duy nhất, thứ tự nghiêm ngặt**. Với multiset count, khóa vẫn nghiêm ngặt giữa các nút; `count` cần dương. Với khóa tổng hợp, so sánh cặp khóa. Với chính sách trùng một phía, điều kiện biên phải thay đổi tương ứng.

### 16.1. Cài đặt validator Python

```python
def is_valid_bst(root):
    def check(node, lower, upper):
        if node is None:
            return True

        if lower is not None and not (lower < node.key):
            return False
        if upper is not None and not (node.key < upper):
            return False

        return (
            check(node.left, lower, node.key)
            and check(node.right, node.key, upper)
        )

    return check(root, None, None)
```

Ví dụ này dùng `None` để biểu thị không có giới hạn, nên **không hỗ trợ `None` làm khóa**. Một triển khai tổng quát có thể dùng sentinel riêng. Nó cũng giả định kiểu khóa hỗ trợ so sánh nhất quán.

### 16.2. Kiểm tra thứ tự inorder

Với BST khóa duy nhất, inorder phải tạo ra dãy tăng nghiêm ngặt:

```python
def inorder_values(node, output):
    if node is None:
        return
    inorder_values(node.left, output)
    output.append(node.key)
    inorder_values(node.right, output)


values = []
inorder_values(root, values)
assert all(values[i - 1] < values[i] for i in range(1, len(values)))
```

Với multiset lưu count, inorder theo khóa phân biệt cũng tăng nghiêm ngặt; nếu muốn xuất mọi lần xuất hiện, lặp `key` theo `count`. Với cây cho phép khóa trùng ở nhiều nút, inorder thường chỉ **không giảm**, không nhất thiết tăng nghiêm ngặt.

## 17. Ứng dụng và ví dụ lựa chọn chính sách

### 17.1. Lưu danh sách mã sản phẩm duy nhất

Nếu mã sản phẩm là khóa duy nhất, BST có ngữ nghĩa set hoặc map:

- Chèn mã chưa có: thêm nút.
- Chèn mã đã có: từ chối hoặc cập nhật thuộc tính theo hợp đồng API.
- Không tạo nút thứ hai chỉ vì cùng một mã được gửi lại.

### 17.2. Đếm tần suất từ

Một từ xuất hiện nhiều lần trong văn bản:

- Dùng `key = word`.
- Mỗi nút lưu `count`.
- Gặp lại từ cũ thì tăng `count`.
- Inorder có thể xuất các từ theo thứ tự từ điển, nếu comparator phù hợp.

Nếu chỉ cần đếm tần suất mà không cần truy vấn theo thứ tự, hash map thường đơn giản và nhanh hơn về kỳ vọng; BST hữu ích khi cần các truy vấn theo khoảng hoặc duyệt có thứ tự.

### 17.3. Lưu nhiều sự kiện cùng timestamp

Nếu timestamp có thể trùng:

- Dùng timestamp làm khóa và bucket chứa các sự kiện; hoặc
- Dùng khóa `(timestamp, event_id)` nếu mỗi sự kiện cần vị trí riêng và truy vấn theo khoảng thời gian.

Không nên đặt mọi timestamp trùng về bên phải trong cây tự cân bằng rồi mặc định quy tắc đó vẫn được bảo toàn sau xoay.

### 17.4. Chọn BST hay cấu trúc khác?

| Nhu cầu | Cấu trúc đáng cân nhắc | Lý do |
| --- | --- | --- |
| Thành viên duy nhất, không cần thứ tự | Hash set | Tra cứu kỳ vọng `O(1)` |
| Khóa–giá trị, không cần thứ tự | Hash map | Cập nhật theo khóa thuận tiện |
| Duyệt tăng dần, tìm cận và khoảng | BST cân bằng | Duy trì thứ tự |
| Lấy phần tử ưu tiên nhất | Heap | Truy xuất min/max hiệu quả |
| Truy cập theo chỉ số | Mảng hoặc cấu trúc hỗ trợ indexing | BST thường không có truy cập chỉ số `O(1)` |
| FIFO/LIFO | Queue/stack | Ngữ nghĩa thao tác rõ ràng hơn |

BST thường phù hợp khi **thứ tự khóa là một phần của yêu cầu**. Nếu chỉ cần kiểm tra tồn tại, không nên mặc định dùng BST thường chưa cân bằng.

## 18. Lỗi thường gặp

### Lỗi 1 — Chỉ kiểm tra khóa với cha trực tiếp

Một khóa có thể thỏa cha nhưng vi phạm giới hạn từ tổ tiên. Dùng khoảng lower/upper để kiểm tra toàn cây.

### Lỗi 2 — Quên gán lại gốc

Khi cây rỗng, hàm insert trả nút mới làm gốc. Nếu bỏ kết quả trả về, cây vẫn rỗng.

### Lỗi 3 — Coi cập nhật khóa cũ là thêm nút mới

Trong map, cập nhật value không làm số khóa phân biệt tăng. Trong set, chèn khóa cũ phải báo trùng hoặc bỏ qua. Trong multiset, tăng count nhưng không tăng số nút.

### Lỗi 4 — Không định nghĩa `size`

Với multiset, `size` có thể là tổng số lần xuất hiện hoặc số khóa phân biệt. Đặt tên rõ `total_size` và `distinct_size`.

### Lỗi 5 — Trộn `count` với nhiều nút trùng

Nếu đã dùng count tại một nút, không tạo thêm nút bằng khóa tương đương ở cây con. Hai cách biểu diễn có bất biến và thuật toán tìm/xóa khác nhau.

### Lỗi 6 — Quy tắc trùng một phía không tương thích phép xoay

Xoay trái có thể đưa một khóa bằng nhau từ phải sang trái. Dùng count, bucket hoặc khóa tổng hợp khi cần BST tự cân bằng.

### Lỗi 7 — Cho rằng BST tự cân bằng

BST thông thường có thể thành chuỗi khi chèn dữ liệu đã sắp xếp. Muốn bảo đảm `O(log n)` trường hợp xấu nhất, cần AVL, Red–Black Tree hoặc cơ chế cân bằng tương đương.

### Lỗi 8 — So sánh khóa không nhất quán

Nếu comparator thay đổi hoặc không có thứ tự toàn phần phù hợp, cùng một khóa có thể đi các nhánh khác nhau ở các thao tác. Xác định quy tắc equality/order rõ ràng.

### Lỗi 9 — Dùng `==` thay cho quan hệ tương đương của comparator

Với kiểu khóa tùy chỉnh, comparator có thể coi hai đối tượng tương đương dù identity khác nhau. Chính sách trùng cần dựa trên quan hệ mà BST thực sự dùng.

### Lỗi 10 — Không kiểm tra khóa đặc biệt

NaN, kiểu dữ liệu không so sánh được hoặc đối tượng thay đổi khóa có thể phá bất biến. Từ chối hoặc chuẩn hóa chúng trước khi chèn.

### Lỗi 11 — Nghĩ tìm mọi bản ghi trùng chỉ cần một lần tìm

Một lần tìm khóa có thể trả một nút, nhưng nếu khóa trùng nằm ở nhiều nút, phải duyệt vùng tương đương hoặc dùng bucket/khóa tổng hợp.

### Lỗi 12 — Dùng inorder tăng nghiêm ngặt cho cây có khóa trùng

Nếu cây cho phép nhiều nút cùng khóa, inorder có thể không giảm. Kiểm thử phải khớp chính sách trùng.

## 19. Bài tập tự kiểm tra

**Bài 1 — Theo dấu chèn.** Bắt đầu từ BST rỗng, chèn lần lượt `8, 3, 10, 1, 6, 14, 4, 7, 13`. Vẽ cây sau cùng. Chèn tiếp `5`; ghi đường so sánh và vị trí nút mới.

**Bài 2 — Đếm so sánh.** Với cây ở Bài 1 trước khi chèn `5`, cần so sánh với những nút nào? Nếu chèn `12`, đường tìm vị trí sẽ đi qua những nút nào?

**Bài 3 — Chính sách set.** Chèn dãy `4, 2, 4, 6, 2, 4` vào BST set. Có bao nhiêu nút cuối cùng? Những lần nào trả về `inserted=False`?

**Bài 4 — Chính sách multiset.** Với dãy ở Bài 3, hãy vẽ cây lưu count. Tính `total_size` và `distinct_size`.

**Bài 5 — Map update.** Gọi `put("A", 10)`, `put("B", 20)`, `put("A", 30)`. Có bao nhiêu khóa phân biệt? Giá trị của `"A"` là gì? Vì sao thao tác cuối không tạo nút mới?

**Bài 6 — Nút trùng một phía.** Nếu mọi khóa bằng nhau luôn đi phải, chèn `5, 5, 5, 5` tạo chiều cao theo cạnh bao nhiêu? Vì sao chính sách này có thể làm cây lệch?

**Bài 7 — Phép xoay.** Vẽ phép xoay trái cho hai nút có khóa `5` và `5`. Bất biến “khóa trùng chỉ nằm bên phải” có còn đúng không? Đề xuất một chính sách thay thế phù hợp với AVL.

**Bài 8 — Khóa tổng hợp.** Tạo khóa tổng hợp cho ba bản ghi có `timestamp=100` và ID lần lượt `12, 7, 19`. Sắp thứ tự các cặp và nêu cách lấy tất cả sự kiện timestamp 100.

**Bài 9 — Phân tích độ phức tạp.** Một BST có `n` nút và chiều cao `h`. Phân tích chèn đệ quy về thời gian, bộ nhớ phụ; so sánh với chèn lặp.

**Bài 10 — Dãy đã sắp xếp.** Chèn `1, 2, 3, 4, 5, 6` vào BST thường. Vẽ hình dạng và tính tổng số lần so sánh khóa nếu mỗi lần chèn mới đi từ gốc.

**Bài 11 — Kiểm tra bất biến.** Cho cây có gốc `10`, con trái `5`, con phải `15`, nhưng nút `12` nằm trong cây con trái của `5`. Vì sao kiểm tra cha trực tiếp có thể không phát hiện lỗi? Giới hạn nào bị vi phạm?

**Bài 12 — Chọn cấu trúc.** Ba yêu cầu: (a) tập mã duy nhất, không cần thứ tự; (b) đếm tần suất giá trị; (c) lưu nhiều sự kiện cùng timestamp và truy vấn khoảng thời gian. Chọn chính sách BST hoặc cấu trúc thay thế cho từng trường hợp.

### Gợi ý đáp án chọn lọc

- **Bài 1:** trước khi chèn 5, đường là `8 → 3 → 6 → 4 → right`; nút 5 được gắn làm con phải của 4.
- **Bài 3:** có 3 nút phân biệt là `4, 2, 6`; các lần chèn `4` thứ hai, `2` thứ hai và `4` thứ ba là trùng.
- **Bài 4:** `4(count=3)` là gốc, `2(count=2)` ở trái, `6(count=1)` ở phải; `total_size=6`, `distinct_size=3`.
- **Bài 5:** 2 khóa phân biệt; `"A"` có giá trị 30.
- **Bài 6:** 3 cạnh; mọi khóa mới đi tiếp về phải nên tạo chuỗi.
- **Bài 7:** sau xoay trái, nút 5 cũ nằm bên trái nút 5 mới; bất biến trùng chỉ bên phải bị phá. Dùng count hoặc khóa tổng hợp.
- **Bài 8:** các cặp theo thứ tự `(100,7) < (100,12) < (100,19)`; dùng hai cận trên khoảng khóa chính hoặc duyệt vùng có timestamp 100.
- **Bài 9:** cả hai `O(h+1)` thời gian; đệ quy dùng `O(h+1)` call stack, lặp dùng `O(1)` biến phụ nếu không lưu đường đi.
- **Bài 10:** cây dây cao 5; tổng so sánh khi chèn sáu khóa theo thứ tự tăng là `0+1+2+3+4+5=15`.
- **Bài 11:** 12 không nhỏ hơn 10; nó vi phạm giới hạn trên 10 của toàn cây trái, dù nó có thể lớn hơn cha trực tiếp 5.
- **Bài 12:** set dùng bỏ qua/từ chối trùng; tần suất dùng multiset count hoặc hash map; sự kiện dùng bucket hoặc khóa `(timestamp, id)` trong BST cân bằng.

## 20. Ghi nhớ

Chèn BST bắt đầu từ gốc, so sánh khóa và đi trái hoặc phải cho tới khi gặp vị trí rỗng; nút mới được gắn ở lá để giữ **bất biến thứ tự của toàn bộ tổ tiên**. Chi phí một lần chèn là `O(h+1)` theo chiều cao: cây cân bằng có thể `O(log n)`, còn BST thường có thể suy biến thành chuỗi và tốn `O(n)`. Khóa trùng phải được xử lý theo ngữ nghĩa dữ liệu: **set** bỏ qua/từ chối, **multiset** tăng count, **map** cập nhật value, **bucket** gom nhiều bản ghi, hoặc **khóa tổng hợp** phân biệt từng bản ghi. Quy tắc đẩy khóa bằng nhau về một phía có thể bị phá vỡ bởi phép xoay của cây tự cân bằng; hãy chọn biểu diễn trùng tương thích với bất biến và mọi thao tác về sau.
