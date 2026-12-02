# Thêm phần tử bằng đẩy lên

Một hàng đợi thông thường lấy phần tử theo thứ tự đến trước. Nhưng trong nhiều bài toán, phần tử cần xử lý tiếp theo lại là phần tử có **độ ưu tiên cao nhất**: công việc khẩn cấp, sự kiện sắp đến hạn, hoặc đỉnh có khoảng cách nhỏ nhất trong thuật toán đường đi ngắn nhất. Cấu trúc phù hợp cho thao tác này là **hàng đợi ưu tiên** (*priority queue*).

Một **heap nhị phân** (*binary heap*) là cách cài đặt hàng đợi ưu tiên phổ biến. Khi thêm một phần tử, ta đặt nó vào vị trí trống tiếp theo ở cuối cây hoàn chỉnh, sau đó so sánh với cha và đổi chỗ khi cần. Quá trình phần tử đi dần về phía gốc này gọi là **đẩy lên** (*sift-up*, còn gọi là *bubble-up* hoặc *swim*).

Bài học thuộc chương **Heap và hàng đợi ưu tiên** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **thêm phần tử bằng đẩy lên**, gồm hình dạng cây hoàn chỉnh, bất biến heap, biểu diễn mảng, min-heap/max-heap, chứng minh tính đúng và chi phí thao tác.

Sau bài học, bạn có thể:

- Phân biệt bất biến hình dạng của heap với bất biến thứ tự heap.
- Giải thích vì sao phần tử mới luôn được thêm vào vị trí cuối cùng của cây hoàn chỉnh.
- Tính chỉ số cha của một phần tử trong mảng zero-based.
- Thực hiện từng bước sift-up cho min-heap và max-heap.
- Viết thao tác `push` với vòng lặp, dừng đúng khi cha đã có độ ưu tiên phù hợp.
- Chứng minh thao tác thêm giữ hai bất biến của heap.
- Phân tích trường hợp tốt nhất, xấu nhất và bộ nhớ phụ.
- Dùng heap làm nền cho hàng đợi ưu tiên và xử lý các phần tử có cùng độ ưu tiên.

## 1. Heap nhị phân là gì?

Heap nhị phân là một cây nhị phân thỏa mãn đồng thời hai điều kiện:

1. **Bất biến hình dạng:** cây là cây nhị phân hoàn chỉnh (*complete binary tree*).
2. **Bất biến thứ tự heap:** mỗi nút có quan hệ ưu tiên phù hợp với các nút con trực tiếp.

Hai bất biến này giải quyết hai việc khác nhau. Bất biến hình dạng giúp lưu cây gọn trong mảng; bất biến thứ tự giúp lấy phần tử ưu tiên nhất ở gốc.

### 1.1. Cây nhị phân hoàn chỉnh

Một cây nhị phân hoàn chỉnh có tất cả các mức trước mức cuối được lấp đầy. Mức cuối được lấp từ **trái sang phải**, không để khoảng trống trước một nút đã có.

Ví dụ hợp lệ:

```text
              2
            /   \
           5     3
          / \   /
         9   7 8
```

Cây này có mức cuối lấp từ trái sang phải. Cây sau không hoàn chỉnh vì có vị trí trống ở bên trái nhưng lại có nút ở bên phải:

```text
              2
            /   \
           5     3
            \   /
             7 8
```

Heap không yêu cầu cây phải cân bằng theo chiều cao bằng phép xoay như AVL. Hình dạng hoàn chỉnh tự giới hạn chiều cao ở mức logarithm.

### 1.2. Min-heap và max-heap

**Min-heap:** khóa ở cha nhỏ hơn hoặc bằng khóa ở mỗi con: `parent <= child`. Gốc chứa phần tử nhỏ nhất.

**Max-heap:** khóa ở cha lớn hơn hoặc bằng khóa ở mỗi con: `parent >= child`. Gốc chứa phần tử lớn nhất.

Ví dụ min-heap:

```text
              1
            /   \
           5     2
          / \   / \
         9   7 8   3
```

Ví dụ max-heap với cùng tập giá trị:

```text
              9
            /   \
           7     8
          / \   / \
         1   5 2   3
```

Các khóa bằng nhau được phép xuất hiện. Min-heap chỉ yêu cầu cha không lớn hơn con; max-heap chỉ yêu cầu cha không nhỏ hơn con. Không có yêu cầu thứ tự giữa hai anh em.

### 1.3. Heap không phải mảng đã sắp xếp

Trong min-heap `[1, 5, 2, 9, 7, 8, 3]`, phần tử nhỏ nhất là `1` ở gốc, nhưng mảng không tăng dần: `5` đứng trước `2`.

Heap chỉ bảo đảm thứ tự **cha–con**, không bảo đảm thứ tự giữa mọi cặp phần tử. Vì vậy:

- `peek` lấy phần tử ưu tiên nhất ở gốc trong `O(1)`.
- Tìm một giá trị bất kỳ không có cận `O(log n)` như tìm kiếm trong BST; thường phải duyệt `O(n)`.
- Thêm phần tử có thể làm phần tử mới đi lên một số mức.

## 2. Biểu diễn heap bằng mảng

Vì cây hoàn chỉnh không có khoảng trống giữa các vị trí ở mức cuối, ta có thể lưu các nút theo thứ tự từng mức (*level-order*) trong một mảng liên tục.

Với chỉ số bắt đầu từ `0`:

| Vị trí | Công thức |
| --- | --- |
| Cha của nút ở chỉ số `i` | `(i - 1) // 2`, khi `i > 0` |
| Con trái | `2*i + 1` |
| Con phải | `2*i + 2` |
| Nút gốc | `0` |

Ví dụ mảng:

`[2, 5, 3, 9, 7, 8]`

được hiểu thành:

```text
Chỉ số:       0
             [2]
            /   \
Chỉ số:    1     2
          [5]   [3]
          / \   /
Chỉ số:  3   4 5
        [9] [7][8]
```

Các công thức chỉ số cho phép đi lên cha hoặc xuống con bằng phép tính số học, không cần lưu con trỏ cha/trái/phải trong từng nút.

### 2.1. Vì sao thêm ở cuối mảng?

Nếu heap đang có `n` phần tử, các vị trí hợp lệ trong biểu diễn level-order là `0, 1, ..., n-1`. Vị trí kế tiếp là `n`.

Thêm phần tử mới vào chỉ số `n`:

- Giữ nguyên mọi vị trí trước đó.
- Lấp đúng ô trống tiếp theo ở mức cuối.
- Không tạo khoảng trống ở bên trái.
- Bảo toàn tính chất cây nhị phân hoàn chỉnh.

Nếu chèn phần tử mới vào giữa mảng, các chỉ số cây con có thể không còn tương ứng với hình dạng hoàn chỉnh. Nếu cố tìm một vị trí bất kỳ có giá trị phù hợp, ta có thể phá vỡ bất biến hình dạng.

## 3. Ý tưởng đẩy lên (sift-up)

Giả sử ta có min-heap và muốn thêm `1` vào heap:

`[2, 5, 3, 9, 7, 8]`.

Thực hiện hai giai đoạn:

1. **Append:** thêm `1` vào cuối mảng, tại chỉ số `6`.
2. **Sift-up:** so sánh phần tử mới với cha. Nếu phần tử mới nhỏ hơn cha, đổi chỗ. Tiếp tục từ vị trí mới cho tới khi không cần đổi hoặc đã lên gốc.

### 3.1. Mô phỏng từng bước

<text color="secondary" size="sm">Min-heap · thêm khóa 1</text>

```text
Bước 0 — Heap ban đầu:

              2
            /   \
           5     3
          / \   /
         9   7 8

Bước 1 — Append 1 vào vị trí kế tiếp:

              2
            /   \
           5     3
          / \   / \
         9   7 8   1

Bước 2 — Cha của 1 là 3, vì 1 < 3: đổi chỗ:

              2
            /   \
           5     1
          / \   / \
         9   7 8   3

Bước 3 — Cha mới của 1 là 2, vì 1 < 2: đổi chỗ:

              1
            /   \
           5     2
          / \   / \
         9   7 8   3
```

Mảng thay đổi:

| Giai đoạn | Mảng |
| --- | --- |
| Ban đầu | `[2, 5, 3, 9, 7, 8]` |
| Append | `[2, 5, 3, 9, 7, 8, 1]` |
| Đổi với cha `3` | `[2, 5, 1, 9, 7, 8, 3]` |
| Đổi với cha `2` | `[1, 5, 2, 9, 7, 8, 3]` |

Sau bước cuối, `1` ở gốc nên không còn cha để so sánh. Heap vẫn hoàn chỉnh và mọi cha đều có giá trị không lớn hơn con.

### 3.2. Pseudocode cho min-heap

```text
PUSH(heap, value):
    append value vào cuối heap
    i = chỉ số cuối cùng

    while i > 0:
        p = (i - 1) // 2

        if heap[p] <= heap[i]:
            break

        swap(heap[p], heap[i])
        i = p
```

Với max-heap, chỉ cần đảo điều kiện dừng:

```text
        if heap[p] >= heap[i]:
            break
```

Hoặc viết cả hai bằng một phép so sánh ưu tiên chung: chỉ đổi chỗ nếu phần tử con có độ ưu tiên cao hơn cha.

## 4. Từng bước của thuật toán

Giả sử heap hiện có `n` phần tử và mảng dùng chỉ số từ `0`.

**Bước 1 — Thêm ở cuối.** Gọi `append(value)`. Phần tử mới có chỉ số `i=n`.

**Bước 2 — Tính cha.** Khi `i>0`, chỉ số cha là `p=(i-1)//2`.

**Bước 3 — Kiểm tra thứ tự.** Với min-heap, nếu `heap[p] <= heap[i]`, dừng. Nếu không, cạnh cha–con đang vi phạm và cần đổi chỗ.

**Bước 4 — Đổi chỗ và đi lên.** Đổi hai phần tử rồi gán `i=p`. Phần tử mới đã tiến lên một mức.

**Bước 5 — Kết thúc.** Dừng khi phần tử mới không còn ưu tiên hơn cha hoặc đã ở gốc (`i=0`).

Mỗi lần lặp làm chỉ số của phần tử mới giảm từ `i` xuống `(i-1)//2`, nên thuật toán chắc chắn kết thúc.

## 5. Cài đặt Python cho min-heap và max-heap

Ta có thể viết một lớp heap nhị phân dùng hàm so sánh `higher_priority(a, b)`:

- Trả về `True` nếu `a` có độ ưu tiên cao hơn `b`.
- Min-heap dùng `a < b`.
- Max-heap dùng `a > b`.

Cách này giúp dùng chung thuật toán sift-up mà không phải viết hai phiên bản gần như giống hệt nhau.

```python
from collections.abc import Callable
from typing import Generic, TypeVar


T = TypeVar("T")


class BinaryHeap(Generic[T]):
    def __init__(self, higher_priority: Callable[[T, T], bool]):
        self._items: list[T] = []
        self._higher_priority = higher_priority

    def __len__(self) -> int:
        return len(self._items)

    def push(self, value: T) -> None:
        # 1. Bảo toàn hình dạng complete tree bằng cách append.
        self._items.append(value)
        child = len(self._items) - 1

        # 2. Chỉ phần tử mới có thể vi phạm quan hệ với cha.
        while child > 0:
            parent = (child - 1) // 2

            # Cha đã có độ ưu tiên ít nhất bằng con: hoàn tất.
            if not self._higher_priority(
                self._items[child],
                self._items[parent],
            ):
                break

            self._items[parent], self._items[child] = (
                self._items[child],
                self._items[parent],
            )
            child = parent

    def peek(self) -> T:
        if not self._items:
            raise IndexError("peek từ heap rỗng")
        return self._items[0]

    def is_valid(self) -> bool:
        for child in range(1, len(self._items)):
            parent = (child - 1) // 2
            if self._higher_priority(
                self._items[child],
                self._items[parent],
            ):
                return False
        return True


min_heap = BinaryHeap[int](higher_priority=lambda a, b: a < b)
for value in [2, 5, 3, 9, 7, 8, 1]:
    min_heap.push(value)

assert min_heap.peek() == 1
assert min_heap.is_valid()
assert len(min_heap) == 7

max_heap = BinaryHeap[int](higher_priority=lambda a, b: a > b)
for value in [2, 5, 3, 9, 7, 8, 1]:
    max_heap.push(value)

assert max_heap.peek() == 9
assert max_heap.is_valid()
```

`is_valid()` là hàm kiểm tra toàn bộ các cạnh cha–con, hữu ích khi học và kiểm thử. Không cần gọi hàm này sau mỗi lần thêm trong chương trình hiệu năng, vì nó duyệt `O(n)` cạnh.

### 5.1. Tại sao dùng so sánh nghiêm ngặt?

Với min-heap, comparator dùng `<`, không dùng `<=`. Nếu cha và con bằng nhau, không cần đổi chỗ: bất biến `parent <= child` đã đúng.

Comparator nên nhất quán và tạo ra một thứ tự ưu tiên hợp lý (thường là một thứ tự yếu nghiêm ngặt). Không nên để độ ưu tiên của phần tử thay đổi âm thầm khi nó đang nằm trong heap; thay đổi đó có thể làm vi phạm bất biến mà không có lần sift-up/sift-down nào chạy.

## 6. Vì sao sift-up giữ được hai bất biến?

Ta chứng minh riêng hình dạng và thứ tự.

### 6.1. Bất biến hình dạng được giữ

Trước khi thêm, mảng biểu diễn một cây hoàn chỉnh có `n` nút. Phần tử mới được append ở chỉ số `n`, đúng vị trí level-order kế tiếp.

Sift-up chỉ **hoán đổi giá trị** giữa hai ô mảng; không thêm, xóa hoặc di chuyển vị trí các ô. Vì thế hình dạng cây không thay đổi sau append.

### 6.2. Bất biến thứ tự được khôi phục

Trước khi thêm, mọi cạnh cha–con đều hợp lệ. Phần tử mới là một lá nên chỉ tạo ra một cạnh mới: cạnh từ cha của nó đến vị trí mới.

Với min-heap:

- Nếu cha nhỏ hơn hoặc bằng phần tử mới, cạnh mới hợp lệ và thuật toán dừng.
- Nếu phần tử mới nhỏ hơn cha, đổi chỗ để phần tử mới đi lên.
- Nút cha cũ đi xuống vị trí con; quan hệ của nó với các cây con vốn có vẫn hợp lệ vì trước đó cha cũ đã không lớn hơn các nút con cũ.
- Sau đổi chỗ, cạnh duy nhất còn có thể vi phạm là cạnh từ vị trí mới của phần tử đang đẩy lên đến cha mới của nó.

Vì vậy, sau mỗi vòng lặp, toàn bộ heap hợp lệ ngoại trừ nhiều nhất một cạnh trên đường đi của phần tử mới. Khi phần tử dừng hoặc lên gốc, không còn cạnh vi phạm; heap hợp lệ hoàn toàn.

### 6.3. Bất biến vòng lặp

Tại đầu mỗi vòng:

1. Mảng vẫn biểu diễn cây nhị phân hoàn chỉnh.
2. Các cạnh không nằm trên đường từ vị trí hiện tại của phần tử mới lên gốc đều thỏa bất biến heap.
3. Nếu có vi phạm, nó chỉ nằm giữa phần tử mới và cha trực tiếp.

Mỗi lần đổi chỗ đưa phần tử mới lên một mức. Khi điều kiện dừng đúng, bất biến heap được khôi phục trên toàn cây.

## 7. Ví dụ khi không cần đổi chỗ

Không phải lần thêm nào cũng cần phần tử đi lên.

Min-heap:

```text
              2
            /   \
           5     3
```

Thêm `7`:

```text
              2
            /   \
           5     3
          /
         7
```

Cha của `7` là `5`. Vì `5 <= 7`, ta dừng ngay sau khi append.

Trường hợp tốt nhất chỉ cần một phép so sánh (nếu phần tử không ở gốc) và không có phép đổi chỗ. Nếu heap chỉ có một phần tử trước khi thêm, phần tử mới ở chỉ số `1`, vẫn chỉ cần kiểm tra một cạnh.

## 8. Sift-up trong max-heap

Với max-heap, phần tử có giá trị lớn hơn phải tiến lên. Chỉ cần đảo hướng so sánh.

Ví dụ heap:

```text
              9
            /   \
           7     8
          / \
         2   5
```

Thêm `10`:

```text
Append:
              9
            /   \
           7     8
          / \   /
         2   5 10

Đổi với cha 8:
              9
            /   \
           7    10
          / \   /
         2   5  8

Đổi với cha 9:
             10
            /  \
           7    9
          / \  /
         2  5 8
```

Mảng ban đầu `[9, 7, 8, 2, 5]` sau append và hai lần đổi chỗ trở thành `[10, 7, 9, 2, 5, 8]`.

## 9. Độ phức tạp thời gian và bộ nhớ

Gọi `n` là số phần tử **sau khi thêm**.

### 9.1. Chiều cao heap

Heap là cây nhị phân hoàn chỉnh. Ở mức có độ sâu `d`, chỉ số nút nằm trong khoảng từ `2^d - 1` đến `2^(d+1) - 2`. Vì có `n` nút, độ sâu lớn nhất là:

`h = floor(log2(n))`.

Phần tử mới chỉ có thể đi từ vị trí cuối lên gốc, nên số lần lặp tối đa là `h`.

### 9.2. Thời gian của sift-up và push

| Phần thao tác | Công việc | Độ phức tạp |
| --- | --- | --- |
| Append vào mảng có sẵn dung lượng | Ghi phần tử vào ô cuối | `O(1)` |
| Sift-up tốt nhất | Cha đã đúng thứ tự hoặc phần tử ở gốc | `O(1)` |
| Sift-up xấu nhất | Đi từ lá mới lên tận gốc | `O(log n)` |
| Append vào mảng động | Có thể phải cấp phát vùng nhớ mới và sao chép | `O(1)` khấu hao; một lần tăng dung lượng có thể `O(n)` |

Mỗi vòng sift-up chỉ thực hiện một phép so sánh và tối đa một lần đổi chỗ. Vì chiều cao là `O(log n)`, riêng sift-up có thời gian xấu nhất `O(log n)`. Với mảng động thông thường, append có chi phí `O(1)` khấu hao, nên `push` có chi phí `O(log n)` khấu hao. Nếu xét một lần gọi riêng lẻ đúng lúc mảng phải tăng dung lượng và sao chép toàn bộ phần tử, thời gian thực tế có thể là `O(n)`. Nếu mảng đã được cấp đủ dung lượng, `push` bị chặn bởi `O(log n)`.

### 9.3. Bộ nhớ

Nếu dùng mảng động:

- Thêm phần tử cần thêm một ô lưu trữ; đôi khi mảng phải cấp phát lại và sao chép nội bộ.
- Sift-up lặp chỉ dùng một vài biến chỉ số và biến tạm.
- Bộ nhớ phụ của thuật toán sift-up là `O(1)`, không tính vùng nhớ mới nếu mảng phải tăng dung lượng.
- Tổng bộ nhớ lưu heap là `O(n)`.

Nếu cài đặt sift-up bằng đệ quy, stack lời gọi có thể dùng `O(log n)`; phiên bản vòng lặp tránh phần bộ nhớ này.

## 10. Hàng đợi ưu tiên dùng heap

Hàng đợi ưu tiên cung cấp một giao diện trừu tượng:

- `push(item)`: thêm phần tử cùng độ ưu tiên.
- `peek()`: xem phần tử ưu tiên nhất.
- `pop()`: lấy và loại bỏ phần tử ưu tiên nhất.

Heap nhị phân hỗ trợ `push` bằng sift-up và thường hỗ trợ `pop` bằng cách đưa phần tử cuối lên gốc rồi đẩy xuống (*sift-down*). Bài này tập trung vào `push`; hai thao tác còn lại giúp đặt thao tác thêm vào đúng ngữ cảnh của hàng đợi ưu tiên.

Ví dụ, một hệ thống xử lý công việc có thể dùng min-heap theo thời điểm đến hạn:

```text
Task A: deadline 14:00
Task B: deadline 10:30
Task C: deadline 12:15

Min-heap ưu tiên deadline sớm nhất:
gốc = Task B (10:30)
```

Khi có một công việc mới với deadline sớm hơn gốc, `push` sẽ đưa công việc đó lên theo các bước so sánh cha–con. Việc chọn đúng comparator quyết định ý nghĩa “ưu tiên cao nhất”.

## 11. Nhiều phần tử có cùng độ ưu tiên

Heap không mặc nhiên **ổn định** (*stable*). Nếu hai phần tử có cùng độ ưu tiên, cấu trúc không đảm bảo phần tử được thêm trước sẽ được lấy ra trước.

Nếu ứng dụng cần thứ tự ổn định, hãy thêm một bộ đếm tăng dần làm tiêu chí phụ:

```python
from itertools import count


sequence = count()
stable_min_heap = BinaryHeap(
    higher_priority=lambda a, b: (a[0], a[1]) < (b[0], b[1])
)

stable_min_heap.push((2, next(sequence), "task A"))
stable_min_heap.push((1, next(sequence), "task B"))
stable_min_heap.push((2, next(sequence), "task C"))
```

Mỗi phần tử là `(priority, sequence_number, payload)`. Với min-heap, ưu tiên số nhỏ trước; nếu cùng priority, sequence number nhỏ hơn (đến trước) được ưu tiên. Comparator không cần so sánh payload.

## 12. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chèn phần tử vào một vị trí bất kỳ | Phá vỡ hình dạng complete tree | Luôn append ở cuối mảng |
| Chỉ append mà không sift-up | Cạnh cha–con mới có thể vi phạm | So sánh và đổi chỗ dọc đường lên |
| Sift-up bằng cách so với anh em | Anh em không quyết định bất biến heap | Chỉ so sánh với cha trực tiếp |
| Dùng công thức cha của mảng 1-based cho mảng 0-based | Đi sai chỉ số hoặc truy cập sai ô | Dùng `(i-1)//2` khi `i>0` |
| Quên cập nhật chỉ số sau swap | Lặp lại cùng vị trí hoặc đi sai đường | Gán `i = parent` sau khi đổi |
| Dùng điều kiện min-heap cho max-heap | Gốc không còn là phần tử lớn nhất | Đảo comparator theo loại heap |
| Dùng `<=` để kiểm tra ưu tiên nghiêm ngặt | Phần tử bằng nhau cũng bị đổi chỗ không cần thiết | Dùng comparator nghiêm như `<` hoặc `>` |
| Nghĩ mảng heap đã được sắp xếp | Tìm kiếm bất kỳ bị đánh giá sai | Chỉ suy ra quan hệ cha–con |
| Cho rằng heap giữ thứ tự chèn khi ưu tiên bằng nhau | Hành vi lấy phần tử không ổn định | Dùng sequence number nếu cần ổn định |
| Sửa trực tiếp priority khi phần tử đang nằm trong heap | Có thể làm sai bất biến | Cập nhật có kiểm soát và sift lại, hoặc xóa rồi thêm |
| Dùng validator `O(n)` trong mỗi lần push | Tăng chi phí thao tác | Chỉ dùng validator trong kiểm thử |

## 13. Bài tập vận dụng

**Bài 1 — Công thức chỉ số.** Với mảng zero-based, phần tử ở chỉ số `i=10` có cha, con trái và con phải ở chỉ số nào?

**Bài 2 — Mô phỏng min-heap.** Thêm `4` vào min-heap `[2,5,3,9,7,8]`. Viết mảng sau append và sau từng lần đổi chỗ.

**Bài 3 — Mô phỏng max-heap.** Thêm `12` vào max-heap `[10,7,9,2,5,8]`. Phần tử đi lên bao nhiêu mức và mảng cuối là gì?

**Bài 4 — Dừng sớm.** Min-heap `[1,4,2,8,6]` được thêm `7`. Thuật toán có đổi chỗ không? Vì sao?

**Bài 5 — Bất biến.** Sau khi append một phần tử, vì sao chỉ có cạnh giữa nút mới và cha của nó có thể vi phạm heap-order property?

**Bài 6 — Chứng minh.** Nêu bất biến vòng lặp của sift-up và giải thích vì sao khi dừng, mọi cạnh cha–con đều hợp lệ.

**Bài 7 — Độ phức tạp.** Vì sao sift-up có thời gian xấu nhất `O(log n)` nhưng bộ nhớ phụ của phiên bản lặp là `O(1)`? Mảng động có thể làm một lần push riêng lẻ tốn `O(n)` trong tình huống nào?

**Bài 8 — Phân biệt.** Vì sao `[1,5,2,9,7,8,3]` có thể là min-heap dù không tăng dần từ trái sang phải?

**Bài 9 — Ưu tiên bằng nhau.** Heap có bảo đảm hai task cùng priority được xử lý theo thứ tự đến trước không? Nếu cần, hãy thiết kế khóa so sánh phụ.

**Bài 10 — Tìm lỗi.** Một hàm push append phần tử rồi dùng `parent = i // 2`. Lỗi nằm ở đâu nếu mảng zero-based? Công thức đúng là gì?

<details>
<summary>Gợi ý đáp án</summary>

1. Cha là `(10-1)//2 = 4`; con trái là `21`; con phải là `22`.
2. Append: `[2,5,3,9,7,8,4]`. Cha của `4` là `3`, không đổi chỗ vì `3 <= 4`. Kết quả cuối giữ nguyên mảng sau append.
3. Append `12`: `[10,7,9,2,5,8,12]`; đổi với cha `9`: `[10,7,12,2,5,8,9]`; đổi với cha `10`: `[12,7,10,2,5,8,9]`. Đi lên hai mức.
4. Không đổi chỗ. `7` được append ở chỉ số 5, cha ở chỉ số 2 có giá trị `2`; `2 <= 7`.
5. Các cạnh cũ không đổi; nút mới là lá nên nó chỉ tạo một cạnh mới đến cha.
6. Mọi cạnh ngoài đường đi của phần tử mới đều hợp lệ; nếu có vi phạm thì chỉ là cạnh giữa phần tử mới và cha trực tiếp. Mỗi swap đưa phần tử mới lên một mức. Khi cha đã có ưu tiên ít nhất bằng con hoặc phần tử lên gốc, không còn vi phạm.
7. Chiều cao complete binary tree là `floor(log2 n)`, nên số vòng lặp tối đa là logarithm. Vòng lặp chỉ dùng chỉ số và biến tạm, không tạo stack lời gọi. Mảng động có thể phải cấp phát vùng mới và sao chép `n` phần tử khi hết dung lượng; chi phí push khấu hao vẫn là `O(log n)`.
8. Min-heap chỉ yêu cầu mỗi cha không lớn hơn con trực tiếp; không yêu cầu hai nhánh hoặc toàn mảng tăng dần.
9. Không. Thêm sequence number và so sánh cặp `(priority, sequence_number)` để phần tử đến trước thắng khi priority bằng nhau.
10. `i//2` là công thức của một số quy ước chỉ số khác và sai với mảng zero-based. Dùng `(i-1)//2` khi `i>0`.

</details>

## 14. Ghi nhớ

**Thêm phần tử vào heap nhị phân gồm append rồi sift-up.** Append vào cuối mảng giữ cây hoàn chỉnh; sau đó so sánh phần tử mới với cha và đổi chỗ khi nó có độ ưu tiên cao hơn. Với mảng zero-based, cha của chỉ số `i>0` là `(i-1)//2`.

Min-heap đưa giá trị nhỏ nhất lên gốc; max-heap đưa giá trị lớn nhất lên gốc. Sift-up chỉ đi trên đường từ nút mới lên gốc, nên thời gian xấu nhất là `O(log n)`, trường hợp tốt nhất `O(1)` và bộ nhớ phụ của phiên bản lặp là `O(1)`. Với mảng động, `push` có chi phí `O(log n)` khấu hao; một lần gọi riêng lẻ có thể tốn `O(n)` nếu phải cấp phát lại và sao chép mảng. Heap duy trì thứ tự cha–con chứ không sắp xếp toàn bộ mảng; nếu cần thứ tự ổn định khi ưu tiên bằng nhau, hãy bổ sung sequence number vào khóa so sánh.
