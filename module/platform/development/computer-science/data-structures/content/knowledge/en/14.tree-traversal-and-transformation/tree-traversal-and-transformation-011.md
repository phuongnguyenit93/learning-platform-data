# Duyệt Morris bằng liên kết tạm và điều kiện sử dụng an toàn

Khi duyệt inorder một cây nhị phân, cách quen thuộc là dùng đệ quy hoặc một stack để nhớ những nút sẽ quay lại. Nhưng nếu cây rất sâu, ta có thể dùng **Morris traversal**: tạm thời tạo một liên kết từ nút ngoài cùng bên phải của cây con trái về nút cha, rồi dùng chính liên kết đó để quay lại sau khi đã duyệt xong nhánh trái.

Ý tưởng này đạt **thời gian `O(n)` và bộ nhớ phụ `O(1)`** cho quá trình duyệt, nhưng có một điều kiện quan trọng: thuật toán **thay đổi các con trỏ `right` của cây trong lúc chạy**. Nếu dừng sớm, phát sinh ngoại lệ, cho một generator tạm dừng, hoặc để luồng khác đọc cây giữa chừng, cây có thể đang chứa liên kết tạm và không còn thỏa bất biến cây thông thường.

Bài thuộc chương **Duyệt và biến đổi cây** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **cách Morris traversal dùng liên kết tạm để thay stack**, và những điều kiện phải bảo đảm để các liên kết đó được khôi phục an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt inorder, preorder và cách duyệt cây bằng đệ quy, stack tường minh hoặc Morris.
2. Xác định **inorder predecessor** của một nút có cây con trái.
3. Giải thích cách tạo và gỡ một **temporary thread** từ predecessor về nút hiện tại.
4. Viết Morris inorder và preorder, dùng phép so sánh **identity** để nhận diện liên kết tạm.
5. Giải thích vì sao Morris traversal có thời gian `O(n)` và bộ nhớ phụ `O(1)`.
6. Nêu các điều kiện an toàn: cây nhị phân hợp lệ, quyền sửa liên kết, độc quyền truy cập và duyệt đến khi khôi phục hết thread.
7. Nhận diện rủi ro của early return, callback ném ngoại lệ, generator tạm dừng, truy cập đồng thời và metadata phụ thuộc cấu trúc.
8. Chọn giữa Morris, stack tường minh và đệ quy theo yêu cầu về bộ nhớ, tính bất biến và khả năng dừng sớm.

## 2. Bài toán duyệt cây và chi phí của stack

Với cây nhị phân, mỗi nút có tối đa hai liên kết: `left` và `right`.

```text
                 4
               /   \
              2     6
             / \   / \
            1   3 5   7
```

Ba thứ tự duyệt DFS cơ bản:

| Kiểu duyệt | Thứ tự xử lý | Kết quả với cây trên |
|---|---|---|
| **Preorder** | Nút → Trái → Phải | `4, 2, 1, 3, 6, 5, 7` |
| **Inorder** | Trái → Nút → Phải | `1, 2, 3, 4, 5, 6, 7` |
| **Postorder** | Trái → Phải → Nút | `1, 3, 2, 5, 7, 6, 4` |

Đệ quy dùng **call stack** để nhớ nơi cần quay lại. Một thuật toán DFS lặp thường dùng stack do chương trình quản lý. Cả hai có thể cần `O(h)` bộ nhớ phụ, với `h` là chiều cao cây:

- Cây cân bằng có `h = O(log n)`.
- Cây lệch thành một dây có `h = Θ(n)`.

Morris traversal khai thác những con trỏ con phải vốn đang `null` để lưu tạm đường quay lại. Nhờ vậy, nó không cần stack đệ quy hay stack tường minh.

## 3. Inorder predecessor là nút nào?

Với nút `current` có cây con trái, **inorder predecessor** là nút nằm **ngoài cùng bên phải trong cây con trái** của `current`.

```text
             8  ◀── current
            /
           4
          / \
         2   6
            / \
           5   7  ◀── predecessor

predecessor(current=8) = 7
```

Vì inorder xử lý toàn bộ cây con trái trước nút `current`, nút predecessor là nút cuối cùng được thăm trong nhánh trái đó. Sau khi xử lý predecessor, thuật toán cần quay lại `current` để thăm nó rồi đi sang cây con phải.

Trong một cây nhị phân thông thường, liên kết `right` của predecessor là `null`: nó không có con phải trong cây gốc. Morris tận dụng đúng chỗ trống đó để tạo đường quay lại.

## 4. Ý tưởng Morris: biến một liên kết null thành đường quay lại tạm thời

Giả sử `current` có cây con trái và `pred` là inorder predecessor của nó.

**Lần gặp thứ nhất:** nếu `pred.right` đang là `null`, ta tạm đặt:

```text
pred.right = current
```

Sau đó đi xuống `current.left`. Liên kết vừa tạo được gọi là **thread**: khi duyệt hết nhánh trái và đi tới predecessor, thuật toán có thể theo `pred.right` quay lại `current`.

**Lần gặp thứ hai:** khi đi tới `current` qua thread, ta nhận ra `pred.right is current`. Khi đó phải **xóa thread** bằng cách:

```text
pred.right = null
```

Rồi xử lý `current` và đi sang cây con phải.

```text
Trước khi tạo thread:             Trong lúc duyệt nhánh trái:

       current                            current
       /                                  /
      ...                                ...
       \                                /
       pred                            pred
       right = null                    right ─────▶ current

Sau lần quay lại:

       current
       /
      ...
       \
       pred
       right = null       (thread đã được gỡ)
```

Liên kết tạm làm đồ thị con trỏ **có chu trình trong thời gian ngắn**: từ `current` đi xuống cây con trái tới `pred`, rồi `pred.right` quay lại `current`. Thuật toán kiểm soát chu trình đó bằng cách nhận diện chính xác `pred.right is current` và gỡ nó ở lần gặp thứ hai.

**Morris không tạo thêm nút mới.** Nó tạm thay đổi một trường liên kết có sẵn, sau đó khôi phục giá trị ban đầu của trường ấy.

## 5. Hai lần gặp một nút có cây con trái

Trong Morris inorder, mỗi nút `current` có con trái được xử lý theo hai trạng thái:

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| Chưa tạo thread | `pred.right is None` | Gán `pred.right = current`, đi xuống `current.left` |
| Đã có thread quay lại | `pred.right is current` | Gỡ thread, thăm `current`, đi sang `current.right` |

Nếu `current.left is None`, không cần tìm predecessor: thăm `current` ngay rồi đi `current.right`. Liên kết phải có thể là con phải thật hoặc một thread đã được tạo trước đó; vòng lặp sẽ tiếp tục xử lý nút mà nó trỏ tới.

### Vì sao cần so sánh bằng identity?

Trong Python, phải viết `pred.right is current`, chứ không nên dựa vào `pred.right == current`. Morris cần xác định **liên kết đang trỏ chính xác tới đối tượng `current` nào**. Hai nút khác nhau có thể chứa cùng giá trị hoặc một lớp có thể định nghĩa `__eq__` khiến chúng bằng nhau theo nội dung. Điều đó không chứng minh `pred.right` là thread quay về nút hiện tại.

Trong C/C++, phép so sánh con trỏ `pred->right == current` cũng là so sánh identity địa chỉ của đối tượng.

## 6. Theo dõi Morris inorder trên một cây nhỏ

Xét cây:

```text
                 4
               /   \
              2     6
             / \   / \
            1   3 5   7
```

Ta lần lượt thực hiện:

1. `current=4`: predecessor của `4` là `3`. `3.right` đang null, tạo thread `3.right=4`; đi xuống `2`.
2. `current=2`: predecessor là `1`. Tạo thread `1.right=2`; đi xuống `1`.
3. `current=1`: không có con trái, thăm `1`, đi theo `1.right` tới `2` (thread).
4. `current=2`: predecessor `1` có `right is 2`; gỡ thread, thăm `2`, đi sang `3`.
5. `current=3`: không có con trái, thăm `3`, đi theo `3.right` tới `4` (thread).
6. `current=4`: predecessor `3` có `right is 4`; gỡ thread, thăm `4`, đi sang `6`.
7. `current=6`: predecessor là `5`. Tạo thread `5.right=6`; đi xuống `5`.
8. `current=5`: thăm `5`, đi theo thread về `6`.
9. `current=6`: nhận ra và gỡ thread `5.right=6`; thăm `6`, đi sang `7`.
10. `current=7`: thăm `7`; đi tới null và kết thúc.

```text
Các thread được tạo:
    1.right ──temporary──▶ 2
    3.right ──temporary──▶ 4
    5.right ──temporary──▶ 6

Mỗi thread được gỡ trước khi thuật toán kết thúc:
    1.right = null
    3.right = null
    5.right = null

Thứ tự inorder: 1, 2, 3, 4, 5, 6, 7
```

Điểm cần quan sát là `1`, `3`, `5` vốn là những nút không có con phải thật trong cây gốc. Các liên kết phải của chúng chỉ được dùng làm đường quay lại, rồi trở về `null`.

## 7. Thuật toán Morris inorder

Mã giả:

```text
morris_inorder(root):
    current = root

    while current != null:
        if current.left == null:
            visit(current)
            current = current.right
        else:
            pred = current.left
            while pred.right != null and pred.right != current:
                pred = pred.right

            if pred.right == null:
                pred.right = current       // Tạo thread.
                current = current.left
            else:
                pred.right = null          // Gỡ thread.
                visit(current)
                current = current.right
```

Điểm mấu chốt:

- **Không có stack hoặc đệ quy.**
- Mỗi lần cần quay lại một nút, thuật toán tìm predecessor và dùng `right` của nó.
- Khi thread đã đưa ta trở lại `current`, ta gỡ thread **trước khi tiếp tục**.
- Thứ tự thăm là **trái → nút → phải**, đúng inorder.

## 8. Cài đặt Python: Morris inorder

Ví dụ dùng lớp nút đơn giản:

```python
from dataclasses import dataclass


@dataclass(eq=False)
class Node:
    value: int
    left: "Node | None" = None
    right: "Node | None" = None


def morris_inorder(root: Node | None) -> list[int]:
    result = []
    current = root

    while current is not None:
        if current.left is None:
            result.append(current.value)
            current = current.right
            continue

        predecessor = current.left
        while (
            predecessor.right is not None
            and predecessor.right is not current
        ):
            predecessor = predecessor.right

        if predecessor.right is None:
            # Lần gặp thứ nhất: tạo đường quay lại current.
            predecessor.right = current
            current = current.left
        else:
            # Lần gặp thứ hai: gỡ đường tạm trước khi đi tiếp.
            predecessor.right = None
            result.append(current.value)
            current = current.right

    return result


root = Node(
    4,
    left=Node(2, Node(1), Node(3)),
    right=Node(6, Node(5), Node(7)),
)

print(morris_inorder(root))  # [1, 2, 3, 4, 5, 6, 7]

# Sau khi hàm hoàn tất, các liên kết gốc đã được khôi phục.
assert root.left.right.value == 3
assert root.left.right.right is None
assert root.right.left.right is None
```

`result` là danh sách đầu ra nên bản thân kết quả chiếm `O(n)` bộ nhớ. **Bộ nhớ phụ của thuật toán Morris** là `O(1)` nếu bỏ qua bộ nhớ đầu ra; các biến `current`, `predecessor` và một số tham chiếu tạm có số lượng cố định.

Để dùng đúng lợi thế bộ nhớ, có thể thay `result.append(...)` bằng một thao tác xử lý tại chỗ, nhưng callback đó phải **không ném ngoại lệ, không dừng sớm và không truy cập cấu trúc cây trong lúc thread còn tồn tại**. Điều kiện này rất quan trọng và sẽ được phân tích ở phần an toàn.

## 9. Morris preorder: thăm nút khi tạo thread

Preorder có thứ tự **nút → trái → phải**. Morris preorder dùng cùng predecessor và cùng cách tạo/gỡ thread; chỉ thay đổi thời điểm thăm:

- Nếu `current.left is None`, thăm `current` rồi đi phải.
- Nếu có cây con trái và `pred.right is None`, **thăm `current` ngay trước khi tạo thread**, rồi đi trái.
- Nếu thread đã tồn tại, gỡ thread và đi phải; **không thăm lại `current`**.

```text
morris_preorder(root):
    current = root

    while current != null:
        if current.left == null:
            visit(current)
            current = current.right
        else:
            pred = current.left
            while pred.right != null and pred.right != current:
                pred = pred.right

            if pred.right == null:
                visit(current)             // Preorder: thăm lần đầu.
                pred.right = current
                current = current.left
            else:
                pred.right = null
                current = current.right
```

Với cây mục 6, kết quả là `4, 2, 1, 3, 6, 5, 7`.

```python
def morris_preorder(root: Node | None) -> list[int]:
    result = []
    current = root

    while current is not None:
        if current.left is None:
            result.append(current.value)
            current = current.right
            continue

        predecessor = current.left
        while (
            predecessor.right is not None
            and predecessor.right is not current
        ):
            predecessor = predecessor.right

        if predecessor.right is None:
            result.append(current.value)
            predecessor.right = current
            current = current.left
        else:
            predecessor.right = None
            current = current.right

    return result


print(morris_preorder(root))  # [4, 2, 1, 3, 6, 5, 7]
```

Điểm dễ sai là **thăm nút ở cả hai lần gặp**. Preorder chỉ thăm khi tạo thread lần đầu; lần thứ hai chỉ gỡ thread và đi tiếp.

## 10. Vì sao Morris traversal có thời gian O(n)?

Nhìn vào vòng lặp tìm predecessor:

```text
predecessor = current.left
while predecessor.right is not null
      and predecessor.right is not current:
    predecessor = predecessor.right
```

Có vẻ một vòng lặp lồng bên trong vòng lặp khác có thể làm thuật toán thành `O(n²)`. Nhưng tổng số bước di chuyển qua liên kết phải **được giới hạn tuyến tính khi xét cả quá trình**:

1. Mỗi nút được xử lý theo số lần hữu hạn của quy trình: trong inorder, nút được thăm khi không có con trái hoặc khi thread quay lại.
2. Mỗi thread được tạo tối đa một lần và gỡ đúng một lần.
3. Khi tìm predecessor, ta đi dọc các liên kết phải trong cây con trái; các đoạn đường này không làm phát sinh một lần duyệt lại toàn bộ cây cho mỗi nút.
4. Có thể phân tích tổng số lần đi qua liên kết và thread là một hằng số nhân với số nút/cạnh.

Do đó:

\[
T(n)=O(n).
\]

Với một cây có `n` nút, thuật toán phải thăm mỗi nút ít nhất một lần, nên cận dưới là `\Omega(n)`. Kết hợp lại:

\[
\boxed{T(n)=\Theta(n).}
\]

### Bộ nhớ phụ

Morris chỉ giữ một số lượng cố định tham chiếu và biến đếm:

\[
\boxed{S_{\mathrm{aux}}(n)=O(1).}
\]

Kết luận này **không tính** danh sách kết quả nếu ta thu thập mọi giá trị, bộ nhớ do callback hoặc các cấu trúc khác mà ứng dụng tự dùng. Nếu code trả về một list gồm `n` giá trị như ví dụ Python, tổng bộ nhớ của hàm có `O(n)` cho kết quả; chỉ **trạng thái điều khiển của Morris** là `O(1)`.

## 11. Vì sao các liên kết tạm được khôi phục khi duyệt hoàn tất?

Morris inorder dựa vào hai trạng thái của mỗi predecessor:

1. **Trước lần gặp thứ nhất:** `pred.right` là `None`. Đây là liên kết phải trống trong cây gốc.
2. **Sau lần gặp thứ nhất:** `pred.right` trỏ về `current`. Khi đi tới predecessor, thuật toán dùng liên kết này quay lại `current`.
3. **Lần gặp thứ hai:** thuật toán nhận ra đúng con trỏ `pred.right is current`, gán lại `None`, rồi mới đi tiếp.

Mỗi thread được tạo khi đi vào cây con trái và được gỡ khi thuật toán quay lại qua đúng thread đó. Khi vòng lặp kết thúc bình thường (`current is None`), **không còn thread nào do thuật toán tạo**.

Điều này đòi hỏi vòng lặp phải chạy đến cùng. Nếu điều khiển bị thoát giữa chừng, quy trình “tạo một thread rồi gỡ nó sau” không còn được hoàn tất.

### Cây được khôi phục về cấu trúc, nhưng không nhất thiết mọi thứ khác được khôi phục

Morris chỉ khôi phục những trường liên kết `right` mà nó tạm sửa. Nếu trong callback, ứng dụng thay đổi `left`, `right`, xóa nút hoặc cập nhật metadata, thuật toán không có nghĩa vụ hoàn tác những thay đổi đó. Để có bảo đảm khôi phục cấu trúc, **không được sửa cây theo cách khác trong khi Morris đang chạy**.

## 12. Điều kiện an toàn thứ nhất: phải là cây nhị phân phù hợp

Morris traversal cơ bản giả định:

- Mỗi nút có trường `left` và `right` có thể đọc/ghi.
- Đầu vào là một **cây nhị phân đúng nghĩa**: không có chu trình ban đầu, không có một nút con được chia sẻ từ nhiều cha.
- Các liên kết `right` dùng cho predecessor có thể là `None` trước khi tạo thread.
- Thuật toán được chạy trên cây có quyền sửa các liên kết đó.

Không thể áp dụng nguyên dạng cho cây n-ary không có hai trường trái/phải, đồ thị có chu trình hoặc DAG chia sẻ nút, cây đã threaded theo quy ước khác nếu không phân biệt được thread sẵn có, hoặc cấu trúc dùng sentinel thay cho null mà thuật toán không hiểu.

Nếu đầu vào không thỏa mô hình, hãy dùng stack/đệ quy hoặc một thuật toán duyệt phù hợp với cấu trúc thực tế.

## 13. Điều kiện an toàn thứ hai: phải có quyền sửa và khôi phục liên kết

Trong lúc Morris chạy, một trường `right` vốn là `None` có thể tạm trỏ lên tổ tiên. Do đó:

- Cây không được là cấu trúc **immutable/persistent** cấm sửa.
- Không được coi mọi con trỏ `right` trong lúc chạy là cạnh con thật.
- Phải có quyền ghi vào các trường `right` được dùng làm thread.
- Không được có thao tác khác sửa các trường đó đồng thời.
- Khi thuật toán kết thúc bình thường, các liên kết phải được gỡ lại.

Nếu kiểu dữ liệu có `parent`, `height`, `subtree_size`, checksum hoặc metadata được tính từ cấu trúc cây, thread tạm có thể làm những metadata đó **không còn đúng trong thời gian duyệt**. Morris cơ bản không cập nhật các trường phụ này vì nó xem liên kết tạm chỉ là công cụ điều khiển.

**Ví dụ:** một hàm khác tính chiều cao bằng cách đi theo `right` trong lúc Morris đang chạy có thể gặp đường quay về tổ tiên và lặp không đúng như một cây. Dù Morris sẽ gỡ thread khi hoàn tất, điều đó không làm cho việc đọc đồng thời ở giữa quá trình trở nên an toàn.

## 14. Điều kiện an toàn thứ ba: không thoát sớm khi còn thread

Đây là một rủi ro thực tế thường bị bỏ qua. Xét code:

```python
def unsafe_find(root, target):
    current = root
    while current is not None:
        if current.left is not None:
            predecessor = current.left
            while (
                predecessor.right is not None
                and predecessor.right is not current
            ):
                predecessor = predecessor.right

            if predecessor.right is None:
                predecessor.right = current
                current = current.left
                continue

            predecessor.right = None
            if current.value == target:
                return current  # NGUY HIỂM: có thể còn thread khác.
            current = current.right
        else:
            if current.value == target:
                return current  # Cũng có thể còn thread ở tổ tiên.
            current = current.right
```

Hàm trên có thể trả về khi một hoặc nhiều thread của các tổ tiên vẫn chưa được gỡ. Cây sau đó có thể còn chu trình tạm, khiến một lần duyệt thông thường bị lặp vô hạn hoặc đọc sai.

**Không thêm `return` giữa vòng Morris chỉ vì đã tìm thấy kết quả.** Nếu cần dừng sớm, phải có một cơ chế **dọn tất cả thread còn tồn tại** trước khi thoát. Cách này đòi hỏi thiết kế và kiểm chứng riêng; nó không tự có trong thuật toán Morris cơ bản.

Một lựa chọn đơn giản hơn là **tiếp tục duyệt đến hết nhưng ngừng thu thập kết quả** sau khi đã tìm thấy mục tiêu. Khi đó vẫn trả về đúng trạng thái cây ban đầu, đổi lại không tiết kiệm được toàn bộ số bước duyệt.

## 15. Callback, ngoại lệ và generator có thể để lại cây ở trạng thái tạm

### Callback ném ngoại lệ

Nếu code gọi `visit(node)` ngay giữa Morris và callback phát sinh ngoại lệ, vòng lặp bị ngắt. Những thread đã tạo nhưng chưa đi tới lần gỡ có thể còn tồn tại.

```python
def visit(node):
    if node.value == 4:
        raise RuntimeError("Lỗi xử lý")
```

Nếu `visit` được gọi khi một thread của tổ tiên vẫn đang tồn tại, ngoại lệ sẽ thoát khỏi hàm và **không có lần quay lại để gỡ thread**. Vì thế, không nên truyền một callback tùy ý có thể ném ngoại lệ vào Morris nếu chưa có chiến lược cleanup đã được chứng minh.

### Generator yield làm lộ trạng thái trung gian

Một hàm generator có thể `yield node.value` trong lúc Morris đang có thread. Khi yield, hàm **tạm dừng** và cây vẫn đang mang những liên kết tạm đó. Người gọi có thể đọc cây trong lúc generator tạm dừng, chỉ lấy một vài phần tử rồi bỏ generator, hoặc đóng generator/hủy tác vụ trước khi thuật toán đi hết.

Nếu generator bị bỏ giữa chừng, code sau điểm `yield` có thể không chạy để gỡ thread. Vì vậy, **không biến Morris thành generator thông thường** trừ khi có một giao thức cleanup khi đóng/hủy và đã kiểm thử đầy đủ.

### Có thể dùng try/finally không?

`try/finally` hữu ích để bảo đảm cleanup được gọi, nhưng **bản thân nó không biết những predecessor nào đang mang thread**. Muốn `finally` khôi phục chính xác, thuật toán phải lưu hoặc có thể tái dựng đầy đủ trạng thái cần dọn. Một danh sách lưu các thread đang hoạt động có thể cần `O(h)` bộ nhớ, làm mất lợi thế `O(1)` của Morris.

Không nên thêm `finally: root = rebuild(root)` giả định hoặc gán `right=None` hàng loạt: có thể xóa **con phải thật** và làm hỏng dữ liệu.

## 16. Truy cập đồng thời: cây không an toàn để người khác đọc giữa lúc duyệt

Morris tạm thời biến một số liên kết `right` thành đường quay lại tổ tiên. Vì thế, trong thời gian thuật toán đang chạy:

- Một luồng khác duyệt cây theo DFS/BFS có thể đi vào thread và gặp chu trình.
- Một luồng sửa con trái/phải có thể làm predecessor không còn đúng.
- Một truy vấn parent/children/height có thể quan sát trạng thái không nhất quán.
- Trong ngôn ngữ có mô hình data race, đọc/ghi cùng trường không đồng bộ có thể là hành vi không hợp lệ.

Nếu dùng Morris trong hệ thống đa luồng, cần **độc quyền truy cập toàn bộ cây trong suốt quá trình tạo và gỡ thread**, ví dụ giữ một khóa ghi phù hợp. Khóa riêng từng nút hoặc khóa chỉ trong lúc tạo thread không đủ nếu người khác vẫn có thể đi qua cây.

Nếu ứng dụng cần nhiều reader cùng truy cập, cấu trúc immutable/persistent hoặc thuật toán stack không sửa cây thường phù hợp hơn.

## 17. Cây có parent pointer hoặc metadata: khi nào nên tránh Morris?

Morris cơ bản chỉ thay đổi `right`, không sửa `parent`. Nếu nút có cả `left`, `right` và `parent` thì thread `predecessor.right = current` **không cập nhật `predecessor.parent` thành `current`**. Trong thời gian tồn tại thread, quan hệ `parent` và `children` không còn nhất quán.

Tương tự, nếu mỗi nút lưu `subtree_size`, `height`, `depth`, hash/Merkle digest của cây con, chỉ mục Euler tour hoặc bảng tổ tiên, thì những giá trị này được tính theo cây gốc và không tự phản ánh thread tạm. Morris không phải một phép biến đổi cây nghiệp vụ; nó chỉ tạm dùng lại liên kết để điều khiển duyệt.

**Chỉ cân nhắc Morris khi các liên kết tạm không bị quan sát bởi logic khác**, hoặc khi cấu trúc cây không có những bất biến phụ bị vi phạm theo cách ảnh hưởng tới ứng dụng. Nếu không thể bảo đảm điều đó, dùng stack tường minh thường dễ kiểm soát hơn.

## 18. So sánh Morris, stack tường minh và đệ quy

| Tiêu chí | Đệ quy | Stack tường minh | Morris |
|---|---|---|---|
| Thứ tự duyệt | Dễ thể hiện | Cần quản lý trạng thái | Dùng thread để quay lại |
| Thời gian | `O(n)` | `O(n)` | `O(n)` |
| Bộ nhớ phụ | `O(h)` call stack | `O(h)` stack trong DFS điển hình | `O(1)` trạng thái điều khiển |
| Sửa cây đầu vào | Không cần | Không cần | **Có, tạm thời** |
| Dừng sớm | Tự nhiên | Tự nhiên | Nguy hiểm nếu còn thread |
| Callback/exception | Dễ quản lý hơn | Dễ quản lý hơn | Có nguy cơ để lại thread |
| Đọc đồng thời | Phù hợp nếu không sửa | Phù hợp nếu không sửa | Không an toàn khi thread còn tồn tại |
| Cây immutable | Dùng được | Dùng được | Không dùng nguyên dạng |

Morris đặc biệt hữu ích khi **bộ nhớ phụ là ràng buộc quan trọng** và có thể đảm bảo cây được truy cập độc quyền, không bị dừng giữa chừng. Nếu ưu tiên tính dễ bảo trì, khả năng hủy sớm hoặc chia sẻ cây với nhiều reader, stack tường minh thường là lựa chọn thực tế hơn.

## 19. Postorder Morris và lý do phức tạp hơn

Morris inorder và preorder dùng một thread từ predecessor về `current` rồi xử lý nút tại thời điểm thích hợp. **Postorder (trái → phải → nút)** khó hơn vì phải xử lý các nút ở biên phải của cây con khi quay lại.

Một cách cài đặt kinh điển:

1. Tạo một **dummy root** có `left = root` để xử lý cả trường hợp gốc ban đầu.
2. Dùng thread từ predecessor về `current` như Morris inorder.
3. Khi quay lại, **đảo chiều tạm thời các liên kết phải trên đường biên** từ `current.left` tới predecessor.
4. Thăm các nút theo chiều ngược từ predecessor về `current.left`.
5. Đảo lại đường biên để khôi phục, rồi gỡ thread.

```text
Đường biên phải của cây con trái:

        current
        /
       L
        \
         A
          \
           B
            \
             pred ──thread──▶ current

Tạm đảo đường biên để thăm:

pred → B → A → L

Sau khi thăm, đảo lại:
L → A → B → pred

Rồi gỡ pred.right = current.
```

Postorder Morris vẫn có thể đạt `O(n)` thời gian và `O(1)` bộ nhớ phụ, nhưng code đảo và khôi phục đường biên dễ sai hơn đáng kể. Nếu mục tiêu chỉ là học cách dùng thread tạm và điều kiện an toàn, **inorder là ví dụ nền tảng rõ nhất**; chỉ triển khai postorder khi đã có kiểm thử bất biến riêng cho bước đảo đường biên.

## 20. Kiểm thử: không chỉ kiểm tra thứ tự đầu ra

Một Morris traversal có thể in đúng thứ tự nhưng vẫn quên gỡ một thread ở một trường hợp biên. Vì vậy, kiểm thử phải xác minh **cả kết quả và cấu trúc cây sau khi chạy**.

Các trường hợp nên có:

1. Cây rỗng.
2. Cây chỉ có một nút.
3. Cây chỉ có nhánh trái.
4. Cây chỉ có nhánh phải.
5. Cây cân bằng có cả hai con ở nhiều nút.
6. Cây lệch với nhiều tầng có cây con trái.
7. Cây có nút predecessor đã có con phải thật ở sâu hơn trên đường tìm predecessor.
8. Chạy inorder rồi preorder trên cùng cây và kiểm tra liên kết vẫn nguyên.
9. So sánh kết quả với duyệt đệ quy/stack tham chiếu.
10. Kiểm tra mọi thread đã được gỡ sau khi hàm hoàn tất bình thường.

### Kiểm tra liên kết bằng snapshot

Với cây nhỏ, có thể ghi lại các cạnh trước khi duyệt:

```python
def snapshot_links(root: Node | None):
    result = {}
    stack = [] if root is None else [root]
    while stack:
        node = stack.pop()
        result[id(node)] = (
            id(node.left) if node.left is not None else None,
            id(node.right) if node.right is not None else None,
        )
        if node.left is not None:
            stack.append(node.left)
        if node.right is not None:
            stack.append(node.right)
    return result


before = snapshot_links(root)
inorder = morris_inorder(root)
after = snapshot_links(root)

assert inorder == [1, 2, 3, 4, 5, 6, 7]
assert before == after
```

Hàm snapshot dùng stack và bộ nhớ `O(n)` **chỉ để kiểm thử**. Không được tính chi phí này vào bộ nhớ phụ của Morris traversal.

### Kiểm tra bằng tham chiếu thuật toán khác

Với dữ liệu ngẫu nhiên, tạo cây nhị phân hợp lệ, tính inorder bằng đệ quy hoặc stack, rồi so sánh với Morris. Sau mỗi lần chạy, kiểm tra snapshot cạnh trái/phải có giống ban đầu. Cách này phát hiện cả lỗi sai thứ tự lẫn lỗi không khôi phục liên kết.

**Không chạy kiểm tra snapshot trong lúc Morris đang ở giữa vòng lặp**: chính các thread tạm làm cấu trúc không còn là cây thông thường, và snapshot kiểu DFS có thể lặp vô hạn nếu không có `seen`.

## 21. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Không tìm đúng predecessor là nút phải nhất của cây con trái | Tạo thread sai vị trí, bỏ sót hoặc lặp nút | Đi theo `right` đến khi null hoặc trỏ lại `current` |
| Không phân biệt thread với con phải thật | Có thể tạo thread lặp hoặc đi sai nhánh | Kiểm tra `pred.right is current` |
| Dùng equality theo giá trị thay vì identity | Hai nút khác nhau nhưng bằng nhau theo nội dung bị nhầm | Dùng so sánh con trỏ/identity |
| Quên gỡ thread ở lần gặp thứ hai | Cây còn chu trình sau duyệt | Gán lại `pred.right = None` trước khi đi tiếp |
| Thăm nút inorder ở lần gặp đầu | Sai thứ tự inorder | Chỉ thăm khi không có con trái hoặc khi gỡ thread |
| Thăm nút preorder ở cả hai lần gặp | Nút bị xử lý hai lần | Preorder chỉ thăm ở lần tạo thread |
| `return` ngay khi tìm thấy giá trị | Các thread của tổ tiên có thể còn tồn tại | Duyệt tiếp để dọn hoặc dùng thuật toán khác |
| Dùng callback có thể ném ngoại lệ | Vòng lặp dừng khi thread chưa được gỡ | Không dùng callback không kiểm soát hoặc có cleanup đã chứng minh |
| Yield từ generator rồi bỏ sớm | Cây bị treo ở trạng thái tạm | Tránh generator thông thường hoặc có giao thức cleanup đầy đủ |
| Cho luồng khác đọc cây khi đang chạy | Reader có thể gặp chu trình tạm | Độc quyền truy cập toàn bộ cây |
| Dùng trên cây immutable | Không thể tạo thread | Dùng stack hoặc đệ quy |
| Dùng trên DAG/cây có nút chia sẻ | Giả định predecessor/đường đi duy nhất không còn đúng | Dùng thuật toán phù hợp đồ thị |
| Bỏ qua parent pointer/metadata | Bất biến phụ có thể sai trong lúc duyệt | Không dùng Morris nếu các trường này phải luôn nhất quán |

## 22. Bài tập vận dụng

**Bài 1 — Tìm predecessor.** Trong cây gốc `8`, con trái `4`, con phải `12`; nút `4` có con phải `6`, và `6` có con phải `7`. Inorder predecessor của `8` là nút nào?

**Gợi ý:** Nút ngoài cùng bên phải của cây con trái là `7`.

**Bài 2 — Lần gặp thứ nhất.** Với `current=8` và predecessor `7`, nếu `7.right is None`, Morris inorder làm gì tiếp theo?

**Gợi ý:** Gán `7.right = 8` làm thread, rồi đi xuống `8.left`.

**Bài 3 — Lần gặp thứ hai.** Khi thuật toán quay lại `current=8` và thấy `7.right is current`, cần làm gì trước khi đi sang cây con phải?

**Gợi ý:** Gỡ thread bằng `7.right = None`, thăm `8`, rồi đi `8.right`.

**Bài 4 — Phân biệt identity.** Hai nút khác nhau có cùng `value=5`, và lớp nút định nghĩa `__eq__` chỉ so `value`. Vì sao điều kiện nhận biết thread phải dùng `is`?

**Gợi ý:** Thread phải trỏ đúng đối tượng `current`; hai nút bằng nhau theo giá trị không nhất thiết là cùng đối tượng.

**Bài 5 — Preorder.** Với cây `4` có hai cây con như mục 2, khi nào Morris preorder thăm nút `4`?

**Gợi ý:** Ở lần gặp đầu tiên, ngay trước khi tạo thread từ predecessor của cây con trái về `4`.

**Bài 6 — Độ phức tạp.** Morris inorder có vòng tìm predecessor lồng bên trong vòng `while`. Vì sao không kết luận ngay là `O(n²)`?

**Gợi ý:** Tổng số bước di chuyển trên các liên kết trong toàn bộ thuật toán được amortize tuyến tính; mỗi thread được tạo và gỡ một lần, các đường predecessor không khiến toàn bộ cây bị quét lại cho từng nút.

**Bài 7 — Bộ nhớ.** Hàm Morris trả về danh sách chứa `n` giá trị. Tổng bộ nhớ phụ của hàm là `O(1)` hay `O(n)`?

**Gợi ý:** Trạng thái điều khiển Morris là `O(1)`, nhưng danh sách đầu ra chiếm `O(n)`. Khi nói `O(1)` phải loại trừ output.

**Bài 8 — Early exit.** Vì sao `return node` ngay khi tìm thấy mục tiêu có thể làm cây hỏng?

**Gợi ý:** Các thread đã tạo ở tổ tiên chưa chắc đã được gỡ; thoát khỏi vòng lặp bỏ qua những lần quay lại cần thiết.

**Bài 9 — Generator.** Một generator `yield` giá trị ngay khi thăm nút Morris. Điều gì xảy ra với cây trong lúc generator tạm dừng?

**Gợi ý:** Một số liên kết tạm có thể vẫn đang tồn tại; bên gọi đọc cây lúc đó có thể gặp cấu trúc không còn là cây thuần.

**Bài 10 — Parent pointer.** Vì sao Morris không phù hợp nếu ứng dụng yêu cầu `parent` và `children` luôn mô tả cùng một cấu trúc tại mọi thời điểm?

**Gợi ý:** Thread `pred.right=current` không cập nhật `pred.parent`; bất biến hai chiều bị phá tạm thời.

**Bài 11 — Chọn thuật toán.** Một cây immutable được nhiều luồng đọc, ứng dụng cần tìm một nút rồi dừng ngay khi thấy. Nên chọn Morris hay stack?

**Gợi ý:** Stack tường minh hoặc thuật toán không sửa cây. Morris cần ghi liên kết, không an toàn cho cây immutable, truy cập đồng thời và early exit.

**Bài 12 — Kiểm thử khôi phục.** Ngoài việc so sánh thứ tự inorder, cần kiểm tra điều gì để biết Morris không để lại thread?

**Gợi ý:** Ghi snapshot các liên kết `left/right` trước và sau, rồi xác nhận chúng giống nhau sau khi duyệt hoàn tất.

## 23. Checklist sử dụng Morris an toàn

Trước khi chọn Morris traversal, hãy kiểm tra:

1. **Đúng cấu trúc:** đầu vào là cây nhị phân hợp lệ, không có nút chia sẻ hoặc chu trình ban đầu?
2. **Có quyền ghi:** các trường `right` có thể được sửa tạm và khôi phục?
3. **Không có thread sẵn:** cây không dùng một quy ước threaded khác mà thuật toán chưa xử lý?
4. **Không có người đọc khác:** có thể khóa/độc quyền truy cập toàn cây trong thời gian duyệt?
5. **Không có thay đổi cấu trúc khác:** callback hoặc tác vụ khác không sửa `left/right`?
6. **Duyệt đến hết:** không `return`, `break`, hủy tác vụ hoặc bỏ generator giữa chừng khi còn thread?
7. **Ngoại lệ được kiểm soát:** thao tác xử lý nút không ném lỗi làm thoát khỏi vòng lặp trước khi khôi phục?
8. **Metadata tương thích:** parent pointer, height, subtree size và cache có chấp nhận việc tồn tại thread tạm không?
9. **Đầu ra được tính riêng:** nếu thu thập `n` giá trị, có hiểu bộ nhớ output là `O(n)` dù trạng thái Morris `O(1)`?
10. **Đã kiểm thử khôi phục:** mọi liên kết trái/phải sau khi hoàn tất giống trạng thái ban đầu?
11. **Có lý do cần O(1) phụ:** lợi ích tránh stack có đủ quan trọng để chấp nhận độ phức tạp an toàn của việc sửa cây?

## 24. Tổng kết

**Morris traversal** duyệt cây nhị phân mà không cần stack phụ bằng cách tạm dùng liên kết phải đang `null` của **inorder predecessor** để trỏ về nút cha. Khi gặp predecessor lần đầu, thuật toán tạo **thread** rồi đi xuống cây con trái; khi thread đưa nó quay lại, thuật toán gỡ liên kết, thăm nút theo đúng thứ tự và tiếp tục sang phải. Inorder thăm nút ở lần quay lại; preorder thăm nút ngay lần đầu tạo thread.

Với cây nhị phân hợp lệ và vòng duyệt hoàn tất, Morris có **thời gian `Θ(n)` và bộ nhớ phụ `O(1)`**, không tính bộ nhớ đầu ra. Đổi lại, nó **thay đổi cấu trúc cây tạm thời**. Vì vậy, cần quyền sửa liên kết, độc quyền truy cập, không dừng sớm hoặc để callback/generator làm gián đoạn khi còn thread, và phải bảo đảm mọi liên kết được khôi phục.

Morris là lựa chọn hữu ích khi giới hạn bộ nhớ phụ thực sự quan trọng và môi trường có thể bảo đảm các điều kiện trên. Với cây immutable, nhiều reader, thao tác cần dừng sớm hoặc cấu trúc có parent pointer/metadata phải nhất quán liên tục, **stack tường minh thường dễ dùng và an toàn hơn**. Hiểu cả lợi ích `O(1)` lẫn cái giá phải trả về tính đột biến là điều kiện để chọn đúng thuật toán.
