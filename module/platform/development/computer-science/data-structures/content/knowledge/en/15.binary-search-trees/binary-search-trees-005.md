# Tìm khóa gần nhất theo cận dưới và cận trên

Trong một hệ thống lưu điểm số, nhiệt độ hoặc mốc thời gian đã sắp xếp, đôi khi ta cần tìm **giá trị có sẵn gần nhất với một mục tiêu**. Nếu mục tiêu không tồn tại trong cây, ta không cần duyệt toàn bộ dữ liệu: trong **cây tìm kiếm nhị phân (Binary Search Tree — BST)**, chỉ cần tìm hai ứng viên bao quanh mục tiêu — khóa lớn nhất không vượt quá mục tiêu và khóa nhỏ nhất không nhỏ hơn mục tiêu. Hai ứng viên ấy được gọi là **floor/predecessor** và **ceil/successor** theo quy ước bao gồm hoặc loại trừ cần xác định.

Kỹ thuật tìm hai cận tận dụng bất biến BST: mọi khóa ở cây con trái nhỏ hơn khóa nút, còn mọi khóa ở cây con phải lớn hơn khóa nút (trong phiên bản không cho khóa trùng). Ta có thể đi từ gốc xuống một đường duy nhất, cập nhật ứng viên tốt nhất khi rẽ trái hoặc phải. Thời gian là **O(h)** với h là chiều cao cây — O(log n) khi cây cân bằng, nhưng O(n) trong trường hợp cây lệch.

Bài thuộc chương **Cây tìm kiếm nhị phân** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Bài này làm rõ các phép tìm **cận dưới, cận trên, floor, ceil, predecessor, successor**, cách tìm khóa gần nhất, điều kiện về thứ tự và khoảng cách, cùng những trường hợp biên.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phát biểu bất biến BST và giải thích vì sao việc tìm một cận chỉ cần đi theo một đường từ gốc.
2. Phân biệt **lower bound**, **upper bound**, **floor**, **ceil**, **predecessor** và **successor** theo quy ước so sánh.
3. Cài đặt các phép tìm cận dưới/cận trên bằng thuật toán lặp trong O(h) thời gian và O(1) bộ nhớ phụ.
4. Tìm đồng thời hai ứng viên bao quanh mục tiêu trong một lượt duyệt.
5. Chọn khóa gần nhất bằng khoảng cách khi miền khóa có một metric phù hợp, chẳng hạn số thực hoặc thời điểm.
6. Xử lý khóa bằng mục tiêu, mục tiêu nhỏ hơn mọi khóa, mục tiêu lớn hơn mọi khóa, cây rỗng và các ứng viên bị thiếu.
7. Xác định chính sách khi nhiều bản ghi có cùng khóa hoặc khi khoảng cách hai ứng viên bằng nhau.
8. Phân biệt tìm cận trong BST với tìm kiếm tuyến tính, tìm nhị phân trên mảng đã sắp xếp và truy vấn khoảng.
9. Phân tích O(h), phân biệt cây cân bằng với cây lệch, và nhận diện khi nào cần AVL/Red-Black tree hoặc một cấu trúc có thứ tự khác.

## 2. Bất biến của cây tìm kiếm nhị phân

### 2.1. Quy tắc thứ tự

Một BST có thứ tự thỏa mãn:

- Mọi khóa trong **cây con trái** của nút u nhỏ hơn khóa u.
- Mọi khóa trong **cây con phải** của nút u lớn hơn khóa u.
- Hai cây con cũng phải là BST theo cùng quy tắc.

Trong bài này, mã mẫu dùng BST **không chứa khóa trùng**: mỗi khóa xuất hiện tối đa một lần. Nếu ứng dụng có nhiều bản ghi cùng khóa, ta sẽ xét chính sách riêng ở mục 12.

Ví dụ:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
~~~

Với cây trên:

- Cây con trái của 50 có các khóa nhỏ hơn 50.
- Cây con phải của 50 có các khóa lớn hơn 50.
- Trong cây con gốc 30, các khóa 20 và 40 tiếp tục thỏa bất biến.
- Trong cây con gốc 70, các khóa 60 và 80 tiếp tục thỏa bất biến.

### 2.2. Tìm kiếm thông thường

Khi tìm khóa x:

1. Nếu x bằng khóa nút hiện tại, đã tìm thấy.
2. Nếu x nhỏ hơn khóa hiện tại, mọi khóa phù hợp (nếu có) chỉ nằm ở cây con trái.
3. Nếu x lớn hơn khóa hiện tại, mọi khóa phù hợp chỉ nằm ở cây con phải.

~~~python
def search(root, target):
    current = root

    while current is not None:
        if target == current.key:
            return current

        if target < current.key:
            current = current.left
        else:
            current = current.right

    return None
~~~

Tìm cận dưới/cận trên có cùng cấu trúc, nhưng khi nút hiện tại chưa phải đáp án, ta có thể lưu nó làm **ứng viên tạm thời** rồi tiếp tục đi về phía có khả năng tìm được khóa tốt hơn.

### 2.3. Vì sao chỉ cần đi một nhánh?

Nếu target nhỏ hơn key hiện tại, mọi nút ở cây con phải đều lớn hơn key hiện tại, do đó chắc chắn lớn hơn target. Chúng không thể là **khóa lớn nhất ≤ target** và cũng không thể là **khóa nhỏ nhất ≥ target** tốt hơn những ứng viên đã có theo hướng cần tìm. Ta chỉ cần sang trái.

Tương tự, nếu target lớn hơn key hiện tại, mọi khóa ở cây con trái đều nhỏ hơn key hiện tại, nên không thể cải thiện cận đang tìm ở phía lớn hơn. Ta chỉ cần sang phải.

Đây là lý do tìm cận trong BST đi theo một đường, thay vì duyệt mọi nút.

## 3. Chuẩn hóa thuật ngữ cận dưới và cận trên

Tên gọi giữa sách, thư viện và ngôn ngữ có thể khác nhau. Để tránh nhập nhằng, bài này dùng các định nghĩa sau với một tập khóa đã sắp tăng:

| Tên | Định nghĩa | So với target | Tên thường gặp |
| --- | --- | --- | --- |
| **Floor** | Khóa lớn nhất không vượt quá target | `key <= target` | predecessor bao gồm |
| **Strict predecessor** | Khóa lớn nhất nhỏ hơn target | `key < target` | predecessor nghiêm ngặt |
| **Ceil** | Khóa nhỏ nhất không nhỏ hơn target | `key >= target` | successor bao gồm |
| **Strict successor** | Khóa nhỏ nhất lớn hơn target | `key > target` | successor nghiêm ngặt |
| **Lower bound** | Phần tử đầu tiên không nhỏ hơn target | `key >= target` | tương đương ceil |
| **Upper bound** | Phần tử đầu tiên lớn hơn target | `key > target` | strict successor |

Trong một số tài liệu, “cận dưới” có thể được dùng theo ngữ cảnh khác. Vì vậy khi thiết kế API, hãy ghi rõ **điều kiện `<`, `<=`, `>`, hay `>=`** thay vì chỉ đặt tên `lower` hoặc `upper`.

Ví dụ với các khóa:

~~~text
[10, 20, 30, 40, 50]
~~~

và target = 30:

- Floor(30) = 30.
- Strict predecessor(30) = 20.
- Ceil(30) = 30.
- Strict successor(30) = 40.
- Lower bound(30) = 30.
- Upper bound(30) = 40.

Nếu target = 35:

- Floor(35) = 30.
- Strict predecessor(35) = 30.
- Ceil(35) = 40.
- Strict successor(35) = 40.

Nếu target = 10, strict predecessor không tồn tại; nếu target = 50, strict successor không tồn tại.

## 4. Tìm floor: khóa lớn nhất ≤ target

### 4.1. Ý tưởng

Ta cần khóa lớn nhất thỏa:

\[
key \le target.
\]

Tại nút có khóa k:

- Nếu `k == target`, k chính là floor; có thể trả ngay.
- Nếu `k < target`, k là một **ứng viên floor**. Tuy nhiên có thể có khóa lớn hơn target ở cây con phải nhưng vẫn ≤ target, nên tiếp tục sang phải.
- Nếu `k > target`, k và toàn bộ cây con phải đều quá lớn; đi sang trái để tìm khóa nhỏ hơn.

### 4.2. Mã Python lặp

~~~python
def floor_node(root, target):
    """Trả nút có key lớn nhất <= target; None nếu không tồn tại."""
    current = root
    candidate = None

    while current is not None:
        if current.key == target:
            return current

        if current.key < target:
            candidate = current
            current = current.right
        else:
            current = current.left

    return candidate
~~~

Ví dụ:

~~~python
# Dùng lớp Node(key, left, right) sẽ định nghĩa ở mục 7.
~~~

### 4.3. Mô phỏng

Với BST:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
~~~

Tìm floor(45):

1. 45 < 50 → sang trái, chưa có ứng viên.
2. 45 > 30 → lưu 30 làm ứng viên, sang phải.
3. 45 > 40 → cập nhật ứng viên thành 40, sang phải.
4. Không còn nút → trả 40.

Kết quả **floor(45) = 40**. Nút 40 là khóa lớn nhất trong cây mà không vượt quá 45.

### 4.4. Bất biến khi tìm floor

Trong suốt vòng lặp:

- `candidate` là khóa lớn nhất đã gặp và thỏa `candidate.key <= target`.
- Nếu `current.key < target`, các khóa ở cây con trái đều nhỏ hơn current, nên không thể tốt hơn current làm floor; current trở thành ứng viên rồi ta tìm ở phải.
- Nếu `current.key > target`, current và cây con phải đều lớn hơn target, nên không thể là đáp án; chỉ cây con trái còn khả năng.

Khi đường tìm kiếm kết thúc, mọi vùng có thể chứa khóa lớn hơn ứng viên nhưng vẫn ≤ target đã được loại trừ. Vì vậy candidate là floor nếu tồn tại.

## 5. Tìm ceil: khóa nhỏ nhất ≥ target

### 5.1. Ý tưởng

Ta cần khóa nhỏ nhất thỏa:

\[
key \ge target.
\]

Tại nút có khóa k:

- Nếu `k == target`, trả ngay.
- Nếu `k > target`, k là ứng viên ceil; tiếp tục sang trái để tìm một khóa nhỏ hơn nhưng vẫn ≥ target.
- Nếu `k < target`, k và toàn bộ cây con trái đều quá nhỏ; sang phải.

### 5.2. Mã Python lặp

~~~python
def ceil_node(root, target):
    """Trả nút có key nhỏ nhất >= target; None nếu không tồn tại."""
    current = root
    candidate = None

    while current is not None:
        if current.key == target:
            return current

        if current.key > target:
            candidate = current
            current = current.left
        else:
            current = current.right

    return candidate
~~~

Với cây mẫu, tìm ceil(45):

1. 45 < 50 → lưu 50 làm ứng viên, sang trái.
2. 45 > 30 → sang phải.
3. 45 > 40 → sang phải.
4. Không còn nút → trả 50.

Kết quả **ceil(45) = 50**.

### 5.3. Bất biến khi tìm ceil

- `candidate` là khóa nhỏ nhất đã gặp và thỏa `candidate.key >= target`.
- Nếu `current.key > target`, cây con phải chỉ có khóa lớn hơn current nên không thể cải thiện ceil; lưu current và đi trái.
- Nếu `current.key < target`, current và cây con trái đều nhỏ hơn target; đi phải.

Khi kết thúc, candidate là khóa nhỏ nhất không nhỏ hơn target nếu có.

## 6. Tìm cận dưới và cận trên trong cùng một lượt

Nếu mục tiêu cuối cùng là tìm **khóa gần nhất**, ta thường cần cả hai ứng viên:

- floor = khóa lớn nhất ≤ target.
- ceil = khóa nhỏ nhất ≥ target.

Có thể tìm đồng thời bằng một đường đi:

~~~python
def floor_ceil_nodes(root, target):
    """Trả (floor_node, ceil_node), mỗi bên có thể là None."""
    current = root
    floor_candidate = None
    ceil_candidate = None

    while current is not None:
        if current.key == target:
            return current, current

        if current.key < target:
            floor_candidate = current
            current = current.right
        else:
            ceil_candidate = current
            current = current.left

    return floor_candidate, ceil_candidate
~~~

### 6.1. Mô phỏng tìm hai ứng viên

Tìm quanh target = 45 trong cây mẫu:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
~~~

| Nút đang xét | So sánh | Ứng viên floor | Ứng viên ceil | Hướng tiếp theo |
| ---: | --- | ---: | ---: | --- |
| 50 | 45 < 50 | — | 50 | Trái |
| 30 | 45 > 30 | 30 | 50 | Phải |
| 40 | 45 > 40 | 40 | 50 | Phải |
| None | Kết thúc | 40 | 50 | — |

Kết quả:

\[
floor(45)=40,\qquad ceil(45)=50.
\]

Đây là hai khóa kề mục tiêu trong thứ tự đã sắp. Không cần tìm tất cả khóa rồi sắp xếp lại.

### 6.2. Khi target bằng một khóa có sẵn

Nếu gặp `current.key == target`, cả floor và ceil bao gồm đều bằng khóa đó. Hàm trả cùng một nút ở hai vị trí:

~~~python
floor_node, ceil_node = floor_ceil_nodes(root, 40)

assert floor_node.key == 40
assert ceil_node.key == 40
assert floor_node is ceil_node
~~~

Nếu API yêu cầu **strict predecessor** và **strict successor**, khóa bằng target phải bị bỏ qua; xem mục 8.

## 7. Cài đặt hoàn chỉnh và ví dụ chạy

### 7.1. Định nghĩa nút và dựng BST mẫu

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    key: int
    left: "Node | None" = None
    right: "Node | None" = None


def insert(root, key):
    if root is None:
        return Node(key)

    current = root

    while True:
        if key == current.key:
            # Chính sách của ví dụ: không chèn khóa trùng.
            return root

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
for key in [50, 30, 70, 20, 40, 60, 80]:
    root = insert(root, key)
~~~

### 7.2. Kết hợp các hàm tìm cận

~~~python
def floor_value(root, target):
    node = floor_node(root, target)
    return None if node is None else node.key


def ceil_value(root, target):
    node = ceil_node(root, target)
    return None if node is None else node.key


def floor_ceil_values(root, target):
    floor, ceil = floor_ceil_nodes(root, target)
    return (
        None if floor is None else floor.key,
        None if ceil is None else ceil.key,
    )


assert floor_value(root, 45) == 40
assert ceil_value(root, 45) == 50
assert floor_ceil_values(root, 45) == (40, 50)

assert floor_ceil_values(root, 40) == (40, 40)
assert floor_ceil_values(root, 10) == (None, 20)
assert floor_ceil_values(root, 90) == (80, None)
assert floor_ceil_values(None, 45) == (None, None)
~~~

Các hàm trả `None` khi không có cận tương ứng. Trong ứng dụng thật, nếu `None` cũng là một khóa hợp lệ, nên trả kết quả có cờ tồn tại hoặc dùng sentinel riêng thay vì dùng `None` cho cả “không có nút”.

### 7.3. Độ phức tạp của cài đặt

Mỗi vòng lặp đi đúng một nhánh trái hoặc phải. Với chiều cao h:

- Thời gian: **O(h)**.
- Bộ nhớ phụ: **O(1)** với phiên bản lặp.
- Không tạo danh sách tất cả khóa và không sắp xếp lại dữ liệu.

Cây cân bằng có h = O(log n), nên tìm cận O(log n). Cây lệch có h = O(n), nên tìm cận có thể O(n).

## 8. Cận nghiêm ngặt: predecessor và successor

Floor/ceil bao gồm trường hợp bằng target. Nhiều API cần cận **nghiêm ngặt**:

- **Predecessor(x):** khóa lớn nhất `< x`.
- **Successor(x):** khóa nhỏ nhất `> x`.

### 8.1. Cài đặt predecessor

~~~python
def predecessor_node(root, target):
    """Khóa lớn nhất < target."""
    current = root
    candidate = None

    while current is not None:
        if current.key < target:
            candidate = current
            current = current.right
        else:
            # current >= target, chỉ nhánh trái còn cơ hội.
            current = current.left

    return candidate
~~~

### 8.2. Cài đặt successor

~~~python
def successor_node(root, target):
    """Khóa nhỏ nhất > target."""
    current = root
    candidate = None

    while current is not None:
        if current.key > target:
            candidate = current
            current = current.left
        else:
            # current <= target, chỉ nhánh phải còn cơ hội.
            current = current.right

    return candidate
~~~

Với target = 40:

~~~python
pred = predecessor_node(root, 40)
succ = successor_node(root, 40)

assert pred.key == 30
assert succ.key == 50
~~~

Với target = 45, hai cận nghiêm ngặt trùng giá trị với floor/ceil vì không có khóa nào bằng 45:

~~~python
assert predecessor_node(root, 45).key == 40
assert successor_node(root, 45).key == 50
~~~

### 8.3. Lower bound và upper bound trong thư viện

Trong nhiều thư viện, tên gọi:

- `lower_bound(x)` trả iterator tới phần tử đầu tiên **không nhỏ hơn x**, tức `>= x`.
- `upper_bound(x)` trả iterator tới phần tử đầu tiên **lớn hơn x**, tức `> x`.

Với BST không có khóa trùng, hai hàm này tương đương **ceil** và **strict successor**. Trong cấu trúc có khóa trùng, khác biệt trở nên quan trọng vì lower bound có thể trỏ tới bản ghi đầu tiên bằng x, còn upper bound trỏ sau tất cả bản ghi bằng x theo thứ tự sắp xếp.

## 9. Chọn khóa gần nhất theo khoảng cách

### 9.1. Chỉ cần so sánh hai ứng viên

Nếu khóa nằm trong miền có khoảng cách xác định — ví dụ số nguyên, số thực, timestamp — khóa gần nhất với target phải là một trong hai ứng viên:

- Khóa lớn nhất ≤ target.
- Khóa nhỏ nhất ≥ target.

Lý do: mọi khóa nhỏ hơn floor đều xa target hơn floor; mọi khóa lớn hơn ceil đều xa target hơn ceil. Vì vậy, chỉ cần so sánh:

\[
d_{\text{floor}}=target-floor,
\qquad
d_{\text{ceil}}=ceil-target.
\]

Với target=45, floor=40, ceil=50:

\[
d_{\text{floor}}=5,\qquad d_{\text{ceil}}=5.
\]

Hai khóa cách đều target; cần chính sách xử lý hòa.

### 9.2. Hàm trả khóa gần nhất cho số

~~~python
def nearest_key(root, target):
    """Trả khóa gần target nhất; hòa thì ưu tiên khóa nhỏ hơn."""
    floor, ceil = floor_ceil_nodes(root, target)

    if floor is None and ceil is None:
        return None

    if floor is None:
        return ceil.key

    if ceil is None:
        return floor.key

    floor_distance = target - floor.key
    ceil_distance = ceil.key - target

    if floor_distance <= ceil_distance:
        return floor.key

    return ceil.key


assert nearest_key(root, 45) == 40  # Hòa: chọn khóa nhỏ hơn.
assert nearest_key(root, 46) == 50
assert nearest_key(root, 44) == 40
assert nearest_key(root, 10) == 20
assert nearest_key(root, 90) == 80
assert nearest_key(None, 45) is None
~~~

Hàm giả định khóa là số có thể trừ và so sánh theo khoảng cách thông thường. Nếu mục tiêu là timestamp, có thể chuyển về số giây hoặc dùng `timedelta` phù hợp. Nếu khóa chỉ là chuỗi hoặc đối tượng không có metric, **không thể tự kết luận khóa nào “gần nhất”** chỉ từ thứ tự.

### 9.3. Quy tắc khi hai ứng viên cách đều

Với target=45, hai khóa 40 và 50 có khoảng cách 5. Các chính sách hợp lệ có thể là:

- Ưu tiên khóa nhỏ hơn (floor).
- Ưu tiên khóa lớn hơn (ceil).
- Trả cả hai ứng viên để caller quyết định.
- Dùng một tiêu chí phụ, ví dụ bản ghi mới hơn, mức độ ưu tiên hoặc thời gian cập nhật.

Không có quy tắc “đúng duy nhất” cho hòa nếu đề bài chưa quy định. Mã mẫu chọn **khóa nhỏ hơn khi bằng khoảng cách**, vì điều kiện `<=` ở phép so sánh khoảng cách.

### 9.4. Tránh dùng khoảng cách sai miền

Với chuỗi:

~~~python
keys = ["apple", "banana", "pear"]
~~~

Ta có thể xác định phần tử đứng trước/sau theo thứ tự từ điển, nhưng `abs("banana" - "apple")` không có ý nghĩa. Nếu cần “gần nhất” theo chuỗi, phải định nghĩa metric riêng, ví dụ Levenshtein distance; khi ấy hai cận từ BST **không nhất thiết** chứa ứng viên có khoảng cách chỉnh sửa nhỏ nhất. Có thể cần duyệt nhiều nút hoặc một chỉ mục chuyên dụng.

Tương tự, với các khóa chỉ có quan hệ thứ tự bộ phận hoặc comparator không tạo thứ tự toàn phần, khái niệm floor/ceil có thể không tồn tại hoặc không duy nhất. BST cần một quan hệ so sánh nhất quán.

## 10. Tìm khoảng khóa và liệt kê các khóa trong đoạn

Khi đã hiểu floor/ceil, ta có thể giải các truy vấn lân cận:

- Tìm khóa đầu tiên `>= low`.
- Duyệt tiếp theo thứ tự inorder cho tới khi khóa vượt `high`.

Với cây BST, một phép duyệt có cắt nhánh:

~~~python
def keys_in_range(root, low, high):
    """Trả các khóa thuộc đoạn đóng [low, high] theo thứ tự tăng."""
    result = []
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            if current.key >= low:
                stack.append(current)
                current = current.left
            else:
                # current < low, toàn bộ cây con trái cũng < low.
                current = current.right

        if not stack:
            break

        node = stack.pop()

        if node.key > high:
            # Nút và toàn bộ cây con phải đều > high.
            break

        result.append(node.key)
        current = node.right

    return result


assert keys_in_range(root, 25, 65) == [30, 40, 50, 60]
assert keys_in_range(root, 10, 20) == [20]
assert keys_in_range(root, 90, 100) == []
assert keys_in_range(root, 70, 60) == []
~~~

Nếu kết quả có k khóa, chi phí lý tưởng của một BST cân bằng là khoảng **O(log n + k)**: đi tới vùng bắt đầu, rồi thăm các nút trong đoạn. Với BST lệch, cận theo chiều cao tổng quát là O(h+k), có thể O(n).

Đây là ưu thế của cấu trúc có thứ tự so với hash map: hash map tìm khóa chính xác nhanh theo kỳ vọng nhưng **không trực tiếp hỗ trợ thứ tự lân cận hoặc truy vấn khoảng**.

## 11. Cận trong BST cân bằng và BST không cân bằng

### 11.1. Cây cân bằng

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
~~~

Chiều cao h có bậc O(log n). Các phép tìm floor, ceil, predecessor, successor đều O(log n).

Các cấu trúc như **AVL tree** và **Red-Black tree** duy trì chiều cao logarithmic thông qua phép quay và quy tắc cân bằng. Vì vậy chúng cung cấp cận O(log n) cho thao tác tìm kiếm/cận trong trường hợp xấu nhất theo các bảo đảm của cấu trúc.

### 11.2. Cây lệch

Nếu chèn các khóa tăng dần vào BST không tự cân bằng:

~~~text
10
  \
   20
     \
      30
        \
         40
           \
            50
~~~

chiều cao h = n. Tìm ceil/floor có thể đi qua gần mọi nút, thành O(n). Việc thuật toán “chỉ đi một nhánh” không bảo đảm O(log n) nếu cây không được cân bằng.

### 11.3. Khi nào cần cấu trúc tự cân bằng?

Nếu dữ liệu được chèn theo thứ tự khó dự đoán hoặc có thể tăng dần liên tục, BST thường không cân bằng có thể suy giảm hiệu năng. Cân nhắc:

- **AVL:** cân bằng chiều cao chặt, phù hợp workload tra cứu nhiều.
- **Red-Black tree:** cân bằng mềm hơn, thường dùng trong ordered map/set.
- **Treap:** kết hợp BST theo khóa và heap theo priority ngẫu nhiên; kỳ vọng chiều cao logarithmic khi priority phù hợp.
- **Sorted array:** tìm cận O(log n), nhưng chèn/xóa ở giữa O(n) do dịch phần tử.
- **B-tree/B+ tree:** hữu ích cho dữ liệu lưu trên đĩa hoặc hệ quản trị cơ sở dữ liệu.

Không phải mọi lớp BST trong ví dụ đều tự cân bằng. Mã `insert` ở mục 7 chỉ để dựng cây nhỏ minh họa; nó không phải AVL hay Red-Black tree.

## 12. Khóa trùng và nhiều bản ghi cùng khóa

Trong ví dụ chính, `insert` bỏ qua khóa đã tồn tại. Nhưng hệ thống thực tế có thể có nhiều bản ghi cùng điểm, cùng thời điểm hoặc cùng giá trị phân loại.

Có ba chính sách phổ biến:

1. **Unique key:** chỉ cho một nút mỗi khóa; chèn trùng là cập nhật giá trị hoặc từ chối.
2. **Bucket/list tại một khóa:** mỗi nút cây lưu khóa và danh sách các bản ghi có cùng khóa.
3. **Composite key:** thêm trường phụ để phân biệt, ví dụ `(score, record_id)`.

### 12.1. Bucket tại mỗi khóa

~~~python
class BucketNode:
    def __init__(self, key, value):
        self.key = key
        self.values = [value]
        self.left = None
        self.right = None
~~~

BST vẫn sắp theo `key`, còn các bản ghi bằng khóa được giữ trong `values`. Floor/ceil trả **khóa** và caller có thể đọc toàn bộ bucket. Nếu yêu cầu tìm một bản ghi cụ thể trong bucket, cần phân tích thêm chi phí tìm trong danh sách đó.

### 12.2. Composite key

Nếu cần thứ tự theo điểm rồi theo ID:

~~~python
records = [
    (80, "r-02"),
    (80, "r-05"),
    (90, "r-01"),
]
~~~

Ta có thể so sánh tuple theo thứ tự từ điển:

- So sánh điểm trước.
- Nếu điểm bằng nhau, so sánh record ID.

Khi đó mọi khóa composite là duy nhất nếu record ID duy nhất, nhưng “gần nhất theo điểm” không đồng nghĩa “gần nhất theo tuple” nếu ID cũng tham gia thứ tự. Nếu muốn lấy tất cả bản ghi có điểm gần target, nên tìm floor/ceil **theo trường điểm** và xử lý bucket hoặc index phụ tương ứng.

### 12.3. Chọn semantics trước khi viết API

Hãy xác định:

- Floor/ceil trả **một khóa**, **một nút**, hay **tất cả bản ghi** tại khóa ấy?
- Khi có nhiều bản ghi cùng khóa, có cần ổn định thứ tự không?
- Cận strict bỏ toàn bộ bucket bằng target hay chỉ bỏ một bản ghi?
- Tie-breaking giữa các khóa khác nhau cách đều được giải quyết ra sao?

Nếu không định nghĩa những điều này, API có thể đúng về thứ tự cây nhưng sai với nhu cầu nghiệp vụ.

## 13. Các trường hợp biên cần kiểm thử

| Trường hợp | Floor (≤) | Ceil (≥) | Ghi chú |
| --- | --- | --- | --- |
| Cây rỗng | Không có | Không có | Trả sentinel/None |
| Target bằng khóa nhỏ nhất | Khóa đó | Khóa đó | Strict predecessor không có |
| Target bằng khóa lớn nhất | Khóa đó | Khóa đó | Strict successor không có |
| Target nhỏ hơn mọi khóa | Không có | Khóa nhỏ nhất | Chỉ có cận trên |
| Target lớn hơn mọi khóa | Khóa lớn nhất | Không có | Chỉ có cận dưới |
| Target nằm giữa hai khóa | Khóa trước | Khóa sau | So khoảng cách nếu cần nearest |
| Target tồn tại chính xác | Chính nó | Chính nó | Nearest trả target |
| Hai cận cách đều | Có hai ứng viên | Có hai ứng viên | Phải quy định tie-breaking |
| Khóa trùng | Phụ thuộc chính sách | Phụ thuộc chính sách | Bucket hoặc composite key |

Một bộ kiểm thử nhỏ:

~~~python
assert floor_ceil_values(None, 5) == (None, None)

assert floor_ceil_values(root, 10) == (None, 20)
assert floor_ceil_values(root, 20) == (20, 20)
assert floor_ceil_values(root, 45) == (40, 50)
assert floor_ceil_values(root, 80) == (80, 80)
assert floor_ceil_values(root, 90) == (80, None)

assert predecessor_node(root, 20) is None
assert successor_node(root, 80) is None
~~~

Ngoài ra, cần kiểm tra dữ liệu có thực sự là BST. Một thuật toán cận dựa trên bất biến cây; nếu một khóa nằm sai nhánh, hàm có thể bỏ qua ứng viên đúng và trả kết quả sai mà không nhất thiết phát hiện lỗi.

## 14. Kiểm tra BST và quan hệ so sánh

### 14.1. Không chỉ kiểm tra với cha trực tiếp

Cây sau vi phạm BST:

~~~text
       50
      /
     30
       \
        60
~~~

60 nằm trong cây con trái của 50, dù 60 lớn hơn cha trực tiếp 30. Chỉ kiểm tra `left.key < node.key` và `right.key > node.key` ở từng nút **không đủ**. Mọi nút phải thỏa **giới hạn trên/dưới từ tất cả tổ tiên**.

### 14.2. Kiểm tra bằng khoảng giới hạn

~~~python
def is_bst(root):
    stack = [(root, None, None)]

    while stack:
        node, lower, upper = stack.pop()

        if node is None:
            continue

        if lower is not None and not lower < node.key:
            return False
        if upper is not None and not node.key < upper:
            return False

        stack.append((node.right, node.key, upper))
        stack.append((node.left, lower, node.key))

    return True
~~~

Hàm dùng giả định **khóa phân biệt** và có thể so sánh bằng `<` theo một thứ tự toàn phần. Nếu `None` có thể là khóa hợp lệ, cần sentinel riêng để phân biệt “không có giới hạn” với giá trị khóa None.

### 14.3. Comparator phải nhất quán

Các phép tìm cận dựa vào một quan hệ thứ tự nhất quán. Nếu comparator không bắc cầu, hoặc hai đối tượng có thể thay đổi thứ tự so sánh trong lúc nằm trong cây, bất biến BST không còn đáng tin.

Với số thực có `NaN`, các phép so sánh thông thường không tạo thứ tự toàn phần vì `NaN < x`, `NaN > x` và `NaN == x` đều sai theo IEEE floating-point. Cần loại NaN, chuẩn hóa hoặc định nghĩa quy tắc so sánh riêng trước khi lưu vào BST.

## 15. Tìm cận với comparator và khóa không phải số

Tìm **cận** chỉ cần quan hệ thứ tự, không cần phép trừ. Ví dụ có thể dùng BST lưu chuỗi mã khóa:

~~~text
["DS-001", "DS-010", "DS-020", "DS-100"]
~~~

Ta vẫn có thể tìm lower bound theo thứ tự từ điển nếu đó là comparator đã thống nhất. Nhưng để tìm “gần nhất”, phải có một **hàm khoảng cách**:

\[
distance(key,target).
\]

Một metric hợp lệ thường cần không âm và có ý nghĩa theo miền dữ liệu; không phải mọi thứ tự đều cung cấp metric. Ví dụ:

- Số nguyên: `abs(key - target)`.
- Thời gian: chênh lệch giây hoặc mili giây.
- Phiên bản phần mềm: có thể dùng thứ tự phiên bản, nhưng “khoảng cách” cần định nghĩa rõ; không nhất thiết lấy hiệu các thành phần.
- Chuỗi: Levenshtein distance hoặc một metric miền riêng; ứng viên gần nhất có thể không phải floor/ceil từ điển.

Nếu chỉ cần **các khóa ngay trước và ngay sau theo thứ tự**, BST là đủ. Nếu cần “gần nhất” theo một metric khác thứ tự BST, phải chọn thuật toán tìm kiếm phù hợp với metric đó.

## 16. So sánh BST với mảng đã sắp xếp và hash map

| Cấu trúc | Tìm khóa chính xác | Tìm floor/ceil | Chèn/xóa | Ghi chú |
| --- | --- | --- | --- | --- |
| BST không cân bằng | O(h) | O(h) | O(h) | h có thể O(n) |
| AVL/Red-Black tree | O(log n) | O(log n) | O(log n) | Duy trì cân bằng |
| Mảng đã sắp xếp | O(log n) | O(log n) bằng binary search | O(n) | Tốt khi đọc nhiều, ít cập nhật |
| Hash map | O(1) kỳ vọng | Không có thứ tự cận trực tiếp | O(1) kỳ vọng/khấu hao | Tra chính xác, không hỗ trợ lân cận tự nhiên |
| Heap | O(1) xem min/max tùy loại | Không phù hợp tìm cận tùy target | O(log n) thêm/lấy cực trị | Không giữ thứ tự toàn phần để tìm floor/ceil |

**Ví dụ chọn cấu trúc:**

- Một cache tra theo ID chính xác: hash map thường phù hợp.
- Một bảng giá cần tìm mức giá gần nhất hoặc mọi mức trong khoảng: ordered tree hoặc mảng đã sắp xếp phù hợp hơn.
- Một luồng liên tục cần lấy giá trị nhỏ nhất/lớn nhất hiện tại: heap có thể phù hợp.
- Dữ liệu tĩnh, cập nhật ít và truy vấn cận nhiều: mảng đã sắp xếp với binary search có thể đơn giản và cache-friendly.

Không nên dùng BST chỉ vì nó “có thể tìm nhanh”; cần xét **mẫu truy vấn, cập nhật và yêu cầu thứ tự**.

## 17. Những lỗi tư duy phổ biến

**Lỗi 1 — Nhầm lower bound với floor.** Trong quy ước bài này, lower bound là khóa nhỏ nhất ≥ target (ceil); floor là khóa lớn nhất ≤ target.

**Lỗi 2 — Quên phân biệt inclusive và strict.** Floor/ceil cho phép bằng target; predecessor/successor nghiêm ngặt loại trường hợp bằng.

**Lỗi 3 — Tìm cận bằng cách duyệt toàn bộ cây.** Có thể đúng nhưng tốn O(n); bất biến BST cho phép đi một nhánh O(h).

**Lỗi 4 — Nghĩ O(h) luôn là O(log n).** Chỉ cây cân bằng mới bảo đảm h=O(log n); BST lệch có h=O(n).

**Lỗi 5 — Cập nhật candidate sai hướng.** Tìm floor: gặp key < target thì lưu rồi đi phải. Tìm ceil: gặp key > target thì lưu rồi đi trái.

**Lỗi 6 — Trả ứng viên đầu tiên tìm được.** Ứng viên cần tiếp tục được cải thiện bằng cách đi vào cây con có thể chứa khóa gần target hơn.

**Lỗi 7 — Không xử lý target nằm ngoài miền khóa.** Có thể thiếu floor hoặc ceil; API phải biểu diễn trường hợp không có ứng viên.

**Lỗi 8 — Chọn nearest mà không định nghĩa metric.** Thứ tự từ điển không tự tạo khoảng cách; phải có metric phù hợp.

**Lỗi 9 — Không quy định khi hai cận cách đều.** Cần tie-breaking hoặc trả cả hai.

**Lỗi 10 — Xử lý khóa trùng mà không có chính sách.** Chọn unique key, bucket hoặc composite key trước khi cài cận.

**Lỗi 11 — Dùng BST sai bất biến.** Kiểm tra từng cha-con không đủ; cần đảm bảo giới hạn từ toàn bộ tổ tiên.

**Lỗi 12 — Comparator có NaN hoặc không bắc cầu.** Thuật toán cận không thể hoạt động đúng nếu thứ tự không nhất quán.

**Lỗi 13 — Dùng hash map rồi mong tìm predecessor/successor.** Hash map không giữ thứ tự; cần ordered tree, sorted array hoặc một chỉ mục có thứ tự.

**Lỗi 14 — Dùng phép trừ trên mọi loại khóa.** Chỉ tính nearest bằng khoảng cách khi kiểu khóa hỗ trợ metric đã định nghĩa.

## 18. Bài tập vận dụng có đáp án

Dùng BST:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
~~~

### Bài 1 — Tìm floor và ceil

Với target=65, hãy tìm floor và ceil.

**Đáp án:** floor=60, ceil=70. Đây là hai khóa kề target theo thứ tự.

### Bài 2 — Cận nghiêm ngặt

Với target=70, hãy tìm predecessor và successor.

**Đáp án:** predecessor=60, successor=80. Khóa bằng 70 không được nhận vì cả hai phép đều strict.

### Bài 3 — Mô phỏng floor

Với target=45, liệt kê đường đi khi tìm floor.

**Đáp án:** 50 → 30 → 40 → None. Ứng viên lần lượt là None, 30, 40; kết quả 40.

### Bài 4 — Mô phỏng ceil

Với target=45, liệt kê đường đi khi tìm ceil.

**Đáp án:** 50 → 30 → 40 → None. Ứng viên ceil được lưu tại 50; các nút 30 và 40 nhỏ hơn target nên đi phải; kết quả 50.

### Bài 5 — Target nhỏ hơn mọi khóa

Với target=5, floor và ceil là gì?

**Đáp án:** floor không tồn tại; ceil=20. API trả `(None, 20)` theo quy ước mẫu.

### Bài 6 — Target lớn hơn mọi khóa

Với target=100, floor và ceil là gì?

**Đáp án:** floor=80; ceil không tồn tại. API trả `(80, None)`.

### Bài 7 — Chọn khóa gần nhất

Với target=44, floor=40 và ceil=50. Khóa nào gần hơn?

**Đáp án:** khoảng cách lần lượt là 4 và 6, nên nearest=40.

### Bài 8 — Tie-breaking

Với target=45, floor=40 và ceil=50 cách đều. Hàm `nearest_key` trong bài trả gì? Vì sao?

**Đáp án:** trả 40 vì mã dùng `floor_distance <= ceil_distance`, nên khi hòa ưu tiên khóa nhỏ hơn. Đây là chính sách được chọn, không phải quy tắc bắt buộc của BST.

### Bài 9 — Cây lệch

Một BST có n nút được tạo bằng cách chèn khóa tăng dần. Cận xấu nhất cho tìm floor là bao nhiêu?

**Đáp án:** O(n), vì chiều cao h=n và thuật toán đi theo đường dài gần n nút.

### Bài 10 — Phân biệt lower_bound và floor

Với tập khóa `[10,20,30]`, target=20, lower_bound và floor trả gì? Nếu target=25 thì sao?

**Đáp án:** target=20: cả hai đều 20. target=25: lower_bound=30, floor=20. Lower bound là khóa nhỏ nhất ≥ target; floor là khóa lớn nhất ≤ target.

### Bài 11 — Khóa trùng

Một cửa hàng có nhiều sản phẩm cùng giá 100. Nên lưu các sản phẩm thế nào để tìm floor/ceil theo giá?

**Đáp án:** Có thể dùng một nút cho khóa giá 100 và lưu danh sách sản phẩm trong bucket; hoặc dùng composite key có ID nhưng phải truy vấn cận theo trường giá. Chọn theo nhu cầu trả một sản phẩm hay tất cả sản phẩm cùng giá.

### Bài 12 — Comparator không có metric

BST lưu tên khóa học theo thứ tự từ điển. Có thể lấy floor và ceil để tìm tên “gần nhất về chính tả” không?

**Đáp án:** Không thể suy ra như vậy. Floor/ceil chỉ cho hai ứng viên theo thứ tự từ điển; khoảng cách chỉnh sửa có thể nhỏ nhất ở một tên nằm xa hơn trong thứ tự. Cần định nghĩa metric và phương pháp tìm kiếm theo metric ấy.

## 19. Quy trình áp dụng trong hệ thống

Khi thiết kế API tìm cận hoặc khóa gần nhất, hãy đi theo các bước:

1. **Chốt quan hệ thứ tự:** khóa so sánh bằng kiểu dữ liệu nào, có thứ tự toàn phần không, có giá trị đặc biệt như NaN không?
2. **Chốt nghĩa cận:** inclusive `<=, >=` hay strict `<, >`; đặt tên API rõ ràng.
3. **Chốt chính sách khóa trùng:** unique, bucket hay composite key.
4. **Tìm hai ứng viên:** đi từ gốc và cập nhật floor/ceil khi gặp nút phù hợp.
5. **Chỉ chọn nearest khi có metric:** tính khoảng cách và xử lý hòa theo quy tắc nghiệp vụ.
6. **Kiểm thử biên:** cây rỗng, khóa nhỏ nhất/lớn nhất, target tồn tại, target nằm ngoài miền và target nằm giữa hai khóa.
7. **Đánh giá chiều cao:** nếu dữ liệu có thể chèn theo thứ tự, chọn AVL/Red-Black tree hoặc cấu trúc có bảo đảm cân bằng.
8. **Đo theo workload:** số truy vấn, tỷ lệ chèn/xóa, kích thước dữ liệu, phân bố khóa và yêu cầu truy vấn khoảng.

Nếu hệ thống chỉ cần tra khóa chính xác, hash map có thể đơn giản hơn. Nếu cần **cận, predecessor/successor, nearest theo thứ tự hoặc truy vấn khoảng**, một ordered map/set như AVL hoặc Red-Black tree thường là lựa chọn phù hợp. Nếu dữ liệu tĩnh, mảng đã sắp xếp và binary search cũng là phương án hiệu quả.

## 20. Tổng kết

**Tìm cận trong BST** tận dụng bất biến thứ tự để xác định ứng viên bằng một đường đi từ gốc:

- **Floor** là khóa lớn nhất `<= target`; nếu nút hiện tại nhỏ hơn target, lưu nó rồi đi phải để tìm khóa lớn hơn.
- **Ceil/lower bound** là khóa nhỏ nhất `>= target`; nếu nút hiện tại lớn hơn target, lưu nó rồi đi trái để tìm khóa nhỏ hơn.
- **Predecessor** và **successor** là hai phiên bản nghiêm ngặt `< target` và `> target`.
- **Nearest key** theo khoảng cách có thể chọn từ floor và ceil, nhưng chỉ khi miền khóa có metric phù hợp; phải quy định cách xử lý hòa.
- Mỗi phép tìm cận tốn **O(h) thời gian, O(1) bộ nhớ phụ** với cách lặp; cây cân bằng cho O(log n), cây lệch có thể O(n).
- Khóa trùng, comparator không nhất quán và dữ liệu không đúng BST cần chính sách rõ ràng trước khi triển khai.

Điểm cần nhớ nhất là **thứ tự và khoảng cách là hai khái niệm khác nhau**. BST giúp tìm hai khóa bao quanh mục tiêu theo thứ tự; ứng dụng mới quyết định hai khóa ấy được so khoảng cách thế nào và trường hợp hòa được giải quyết ra sao. Chọn đúng bất biến, cận và cấu trúc cân bằng giúp thao tác tìm lân cận vừa đúng vừa có hiệu năng dự đoán được.
