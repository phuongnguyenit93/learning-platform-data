# Ngăn xếp bằng danh sách liên kết

Một **ngăn xếp (stack)** hoạt động theo nguyên tắc **LIFO — Last In, First Out**: phần tử được đưa vào sau cùng sẽ được lấy ra trước tiên. Ta có thể cài ngăn xếp bằng mảng, mảng động hoặc **danh sách liên kết**. Với danh sách liên kết đơn, cách tự nhiên nhất là đặt **đỉnh ngăn xếp (`top`)** tại **đầu danh sách**, để thêm hoặc lấy phần tử chỉ cần thay đổi một vài liên kết.

Bài này thuộc chương **Ngăn xếp** trong học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Ở đây, ta tập trung vào **mô hình stack cài bằng danh sách liên kết**, cách chứng minh tính đúng đắn, xử lý bộ nhớ và so sánh với stack cài bằng mảng động.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả chính xác ngữ nghĩa `push`, `pop`, `peek` và `is_empty` của ngăn xếp LIFO.
2. Cài stack bằng các nút `value` và `next`, cùng một tham chiếu `top`.
3. Chứng minh `push` và `pop` chỉ cập nhật một số cố định liên kết nên có thời gian `O(1)` trong mô hình thông dụng.
4. Xử lý ngăn xếp rỗng, một phần tử, lỗi cấp phát và việc truy cập sai sau khi xóa nút.
5. Phân biệt **chi phí thao tác stack** với **chi phí tìm kiếm/dọn dẹp cả danh sách**.
6. So sánh stack dựa trên danh sách liên kết với stack dựa trên mảng động về thời gian, bộ nhớ và tính cục bộ cache.
7. Áp dụng stack vào kiểm tra dấu ngoặc và duyệt đồ thị theo chiều sâu.

## 2. Stack là kiểu dữ liệu trừu tượng, không phải một dạng lưu trữ duy nhất

**Stack (ngăn xếp)** là một **kiểu dữ liệu trừu tượng (ADT — Abstract Data Type)**: nó quy định **các thao tác quan sát được và thứ tự kết quả**, không bắt buộc phải sử dụng một cách lưu trữ duy nhất.

Giả sử `S` biểu diễn các phần tử từ **đáy đến đỉnh**. Với `S = [A, B]`, phần tử `B` ở đỉnh.

| Thao tác | Ý nghĩa | Ví dụ |
|---|---|---|
| `push(x)` | Đặt `x` lên đỉnh | `[A, B] → [A, B, X]` |
| `pop()` | Lấy **và xóa** phần tử trên đỉnh | `[A, B, X] → [A, B]`, trả `X` |
| `peek()` / `top()` | Xem phần tử trên đỉnh, **không xóa** | Trả `X`, stack không đổi |
| `is_empty()` | Kiểm tra có phần tử nào không | `[]` → `true` |
| `size()` | Số phần tử đang có | `[A, B]` → `2` |

**LIFO** không có nghĩa là phần tử lớn nhất, nhỏ nhất hay có độ ưu tiên cao nhất được lấy ra. Stack chỉ quan tâm đến **thứ tự được đưa vào**, khác với **queue** theo FIFO và **priority queue/heap** theo độ ưu tiên.

Ví dụ, với chuỗi thao tác:

```text
push(A) → push(B) → push(C) → pop() → push(D) → pop()
                                    │                │
                                    C                D
```

Hai lần `pop` lần lượt trả `C` và `D`. Stack cuối cùng còn `[A, B]` theo thứ tự đáy → đỉnh.

## 3. Biểu diễn stack bằng danh sách liên kết đơn

Mỗi **nút (node)** có hai trường:

- `value`: giá trị dữ liệu.
- `next`: tham chiếu đến nút nằm **ngay dưới** nó trong stack; nút đáy có `next = null`.

Đối tượng stack giữ `top`, có thể giữ thêm `size` để truy vấn số phần tử nhanh.

```text
                   top
                    │
                    ▼
                 ┌────────────┐
                 │ value: C   │   ĐỈNH: vào sau cùng
                 │ next: ─────┼────┐
                 └────────────┘    │
                                   ▼
                              ┌────────────┐
                              │ value: B   │
                              │ next: ─────┼────┐
                              └────────────┘    │
                                                ▼
                                           ┌────────────┐
                                           │ value: A   │   ĐÁY: vào đầu tiên
                                           │ next: null │
                                           └────────────┘

           Thứ tự pop: C → B → A
           size = 3
```

Khác với danh sách liên kết đôi, ta **không cần trường `prev`** cho thao tác stack cơ bản. Vì stack chỉ thêm và xóa ở một đầu, một liên kết `next` trên mỗi nút là đủ.

### Vì sao đỉnh nên là đầu danh sách?

Nếu `top` trỏ đến **đầu danh sách**, ta có thể:

- Thêm nút mới **trước đầu cũ** trong `O(1)`.
- Xóa nút đầu và chuyển `top` đến `top.next` trong `O(1)`.

Nếu đặt đỉnh tại **cuối danh sách liên kết đơn**, `push` có thể vẫn `O(1)` khi có `tail`, nhưng để `pop` phần tử cuối, thường phải tìm **nút đứng ngay trước cuối** bằng cách duyệt từ đầu, mất `O(n)`. Dùng danh sách liên kết đôi có thể xử lý cuối trong `O(1)`, nhưng tốn thêm liên kết `prev` trên từng nút. Với stack dựa trên danh sách đơn, **đặt đỉnh ở đầu là giải pháp đơn giản và phù hợp nhất**.

## 4. Bất biến phải luôn đúng

Với cấu trúc dùng `top` và `size`, các **bất biến** là:

1. **Trạng thái rỗng:** `top is null` khi và chỉ khi `size = 0`.
2. **Chuỗi hợp lệ:** nếu không rỗng, lần theo `next` từ `top` đi qua đúng `size` nút và kết thúc tại `null`.
3. **Không có vòng:** chuỗi `next` không chứa chu trình và không đi qua cùng một nút nhiều lần.
4. **LIFO:** nút `top` chứa giá trị được `push` gần nhất trong số các phần tử chưa bị `pop`.
5. **Quyền sở hữu rõ ràng:** mỗi nút của stack được quản lý theo một giao thức; không được vừa giải phóng vừa tiếp tục dùng nút đó.

Trong mô hình này, `size` không bắt buộc. Nếu không lưu `size`, có thể xác định số phần tử bằng cách duyệt danh sách `O(n)`. Lưu `size` chỉ tốn thêm một trường metadata và thêm một phép tăng/giảm mỗi lần `push`/`pop`, nhưng cho `size() = O(1)`.

Một phép cập nhật được xem là **đúng** khi từ trạng thái thỏa bất biến, thao tác trả kết quả đúng ngữ nghĩa LIFO và trạng thái mới **vẫn thỏa các bất biến**.

## 5. Push: thêm nút mới lên đỉnh trong O(1)

Giả sử stack đang có `top → B → A → null`. Để thực hiện `push(C)`:

1. Tạo nút mới `x` chứa giá trị `C`.
2. Cho `x.next` trỏ đến đỉnh cũ (`B`).
3. Đổi `top` thành `x`.
4. Nếu lưu `size`, tăng `size` lên 1.

```text
Trước push(C):
top ───▶ [B] ───▶ [A] ───▶ null

Chuẩn bị nút mới:
[C].next ───▶ [B]

Sau push(C):
top ───▶ [C] ───▶ [B] ───▶ [A] ───▶ null
```

Mã giả:

```text
push(stack, value):
    node = allocate_node(value)   // Có thể thất bại.
    if node allocation failed:
        report failure
        leave stack unchanged

    node.next = stack.top
    stack.top = node
    stack.size += 1
    return success
```

**Thứ tự rất quan trọng:** phải gán `node.next = stack.top` **trước khi** đổi `stack.top`. Nếu viết `stack.top = node` trước rồi mới lấy `stack.top` làm nút sau, chương trình có thể tạo `node.next = node`, tức **vòng một nút**, đồng thời đánh mất đường tới các nút cũ.

**Khi stack rỗng:** `stack.top = null`, nên `node.next = null`; sau đó `top = node`. Không cần trường hợp biên riêng cho thao tác chèn.

### Vì sao push có chi phí O(1)?

Với nút có kích thước cố định và giả định thao tác cấp phát/khởi tạo giá trị là `O(1)`, `push` chỉ tạo **một** nút và thực hiện **một số cố định phép gán** dù stack đang có 0, 10 hay 1 triệu phần tử. Bởi vậy thời gian thường được phân tích là **`O(1)` mỗi lần push**.

Không có bước **sao chép toàn bộ các nút cũ** hay **mở rộng bộ đệm liên tiếp** như một số lần `append` của mảng động. Tuy nhiên, thời gian thực tế của bộ cấp phát có thể thay đổi; phân tích `O(1)` ở đây là trong **mô hình thao tác bộ nhớ thông dụng**, không phải bảo đảm thời gian thực tuyệt đối từ hệ điều hành.

## 6. Pop: tháo nút ở đỉnh trong O(1)

Giả sử `top → C → B → A → null`. Muốn `pop()`:

1. Nếu `top = null`, xử lý **underflow**: không có phần tử để lấy.
2. Lưu tham chiếu `old = top` và giá trị cần trả từ nút này.
3. Cập nhật `top = old.next`.
4. Tách nút cũ khỏi chuỗi, giảm `size`.
5. Giải phóng nút cũ **theo cơ chế sở hữu của ngôn ngữ**, rồi trả giá trị đã lưu.

```text
Trước pop():
top ───▶ [C] ───▶ [B] ───▶ [A] ───▶ null
          │
          └─ nút cần tháo

Sau pop():
top ────────────▶ [B] ───▶ [A] ───▶ null

Giá trị trả về: C
```

Mã giả:

```text
pop(stack):
    if stack.top == null:
        report underflow

    old = stack.top
    result = old.value
    stack.top = old.next
    old.next = null          // Tách liên kết, nếu hữu ích.
    stack.size -= 1
    release_node(old)        // Theo giao thức quản lý bộ nhớ.
    return result
```

Thao tác `pop` **không cần duyệt tìm nút đứng trước `top`**, vì đỉnh chính là nút đầu; sau khi tháo nút đầu, nút `next` đã chỉ sẵn đỉnh mới.

**Trường hợp stack có một phần tử:** `old.next = null`, sau `top = old.next` thì `top = null` và `size = 0`. Bất biến trạng thái rỗng được phục hồi tự nhiên.

**Chi phí:** số lần đọc/ghi liên kết và cập nhật `size` là hằng số, nên `pop` có thời gian **`O(1)`** theo mô hình tương tự `push`. Việc hủy đối tượng phức tạp hoặc trả tài nguyên ra ngoài có thể có chi phí riêng; phải tính thêm khi các giá trị lưu trong nút không hủy được trong thời gian hằng số.

### Đừng giải phóng nút quá sớm

Trong ngôn ngữ quản lý bộ nhớ thủ công, cách sau là sai:

```text
release_node(stack.top)
stack.top = stack.top.next     // SAI: dùng nút sau khi giải phóng.
```

Phải lấy liên kết `next` và giá trị cần trả **trước khi giải phóng**. Nếu mã còn giữ con trỏ đến nút đã `pop` và giải phóng, dùng lại nó có thể gây **use-after-free** hoặc **double free**.

## 7. Peek, is_empty và size

Không phải mọi thao tác đều thay đổi cấu trúc:

```text
peek(stack):
    if stack.top == null:
        report underflow
    return stack.top.value

is_empty(stack):
    return stack.top == null

size(stack):
    return stack.size
```

Mỗi thao tác trên có thể thực hiện trong **`O(1)`** khi `size` được lưu sẵn. `peek` khác `pop` ở chỗ **không tháo nút và không giảm `size`**.

Khi muốn lưu giá trị `null`/`None` như **dữ liệu hợp lệ**, không nên dùng giá trị `None` của `peek` hoặc `pop` làm tín hiệu duy nhất rằng stack rỗng: kết quả sẽ bị mơ hồ. Có thể sử dụng **ngoại lệ** (`IndexError`), một cặp `(success, value)`, hoặc kiểu `Option/Optional` theo hợp đồng của ngôn ngữ.

Đặt một quy tắc xử lý rỗng thống nhất giúp mọi nơi gọi API phân biệt lỗi và dữ liệu.

## 8. Theo dõi một chuỗi thao tác đầy đủ

Xét stack ban đầu rỗng, `top = null` và `size = 0`:

| Bước | Thao tác | Chuỗi từ đỉnh xuống đáy | Giá trị trả | `size` |
|---:|---|---|---|---:|
| 0 | Khởi tạo | `[]` | — | 0 |
| 1 | `push(4)` | `[4]` | Thành công | 1 |
| 2 | `push(9)` | `[9,4]` | Thành công | 2 |
| 3 | `peek()` | `[9,4]` | `9` | 2 |
| 4 | `push(2)` | `[2,9,4]` | Thành công | 3 |
| 5 | `pop()` | `[9,4]` | `2` | 2 |
| 6 | `pop()` | `[4]` | `9` | 1 |
| 7 | `pop()` | `[]` | `4` | 0 |
| 8 | `pop()` | `[]` | Underflow | 0 |

Với tất cả bước thành công, ta thấy **giá trị ở đỉnh luôn là giá trị của lần `push` gần nhất chưa được `pop`**. Ở bước 8, trạng thái phải **giữ nguyên**, không được thay đổi `size` thành số âm hoặc truy cập `top.next` khi `top` là `null`.

## 9. Cài đặt Python đầy đủ

Trong Python, một `list` có thể dùng làm stack qua `append`/`pop` ở cuối, nhưng ví dụ này **cố ý tự cài bằng nút liên kết** để quan sát rõ bất biến `top` và `next`.

```python
class _Node:
    __slots__ = ("value", "next")

    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class LinkedStack:
    def __init__(self):
        self._top = None
        self._size = 0

    def push(self, value):
        # Chuẩn bị nút mới trỏ đến top cũ, rồi cập nhật top.
        self._top = _Node(value, self._top)
        self._size += 1

    def pop(self):
        if self._top is None:
            raise IndexError("pop from empty stack")

        old_top = self._top
        result = old_top.value
        self._top = old_top.next
        old_top.next = None  # Không để nút đã tháo trỏ tới phần còn lại.
        self._size -= 1
        return result

    def peek(self):
        if self._top is None:
            raise IndexError("peek from empty stack")
        return self._top.value

    def is_empty(self):
        return self._top is None

    def __len__(self):
        return self._size

    def to_list_top_first(self):
        # Hàm quan sát, đi qua các nút: O(n).
        result = []
        cursor = self._top
        while cursor is not None:
            result.append(cursor.value)
            cursor = cursor.next
        return result

    def clear(self):
        # Gỡ từng nút bằng vòng lặp; O(n), không đệ quy.
        while self._top is not None:
            self.pop()


stack = LinkedStack()
stack.push("A")
stack.push("B")
stack.push("C")
print(stack.to_list_top_first())  # ['C', 'B', 'A']
print(stack.peek())               # C, stack vẫn có 3 phần tử.
print(stack.pop())                # C
print(stack.pop())                # B
print(len(stack))                 # 1
print(stack.pop())                # A
print(stack.is_empty())           # True

try:
    stack.pop()
except IndexError as exc:
    print(exc)                    # pop from empty stack
```

### Điều gì xảy ra với bộ nhớ trong Python?

Mỗi lần `push` tạo một đối tượng `_Node`. Mỗi lần `pop` đặt `_top` về nút tiếp theo; nếu không có tham chiếu nào khác giữ nút cũ, bộ nhớ của nó có thể được runtime thu hồi theo cơ chế quản lý bộ nhớ.

Việc đặt `old_top.next = None` làm nút đã tách không còn giữ phần stack phía dưới thông qua liên kết `next`. Trong mã này, nút là thành phần **nội bộ**, không được trả cho mã bên ngoài. Giá trị `result` có thể vẫn là một đối tượng được tham chiếu ở nơi khác — **xóa nút không đồng nghĩa xóa dữ liệu mà những nơi khác vẫn sử dụng**.

`clear()` trong ví dụ lần lượt `pop` cho đến khi rỗng, nên mất `O(n)` thời gian với `n` nút. Dùng vòng lặp thay vì hủy đệ quy qua chuỗi `next` cũng giúp trình bày rõ quá trình dọn dẹp khi stack rất dài.

## 10. Cài đặt C: cấp phát và giải phóng từng nút

Trong C, trách nhiệm quản lý vùng nhớ phải được chỉ rõ. Ví dụ dưới đây có API:

- `stack_push` trả `true` khi cấp phát và thêm thành công, `false` khi cấp phát thất bại.
- `stack_pop` và `stack_peek` trả `false` nếu rỗng hoặc con trỏ kết quả không hợp lệ.
- `stack_clear` giải phóng **từng nút** và trả stack về trạng thái rỗng.

```c
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct Node {
    int value;
    struct Node *next;
} Node;

typedef struct {
    Node *top;
    size_t size;
} LinkedStack;

void stack_init(LinkedStack *stack) {
    stack->top = NULL;
    stack->size = 0;
}

bool stack_is_empty(const LinkedStack *stack) {
    return stack->top == NULL;
}

bool stack_push(LinkedStack *stack, int value) {
    // Nếu size đã đạt SIZE_MAX, không được làm tràn size.
    if (stack->size == (size_t)-1) {
        return false;
    }

    Node *node = malloc(sizeof *node);
    if (node == NULL) {
        return false;                 // Stack chưa thay đổi.
    }

    node->value = value;
    node->next = stack->top;
    stack->top = node;
    ++stack->size;
    return true;
}

bool stack_peek(const LinkedStack *stack, int *out_value) {
    if (stack->top == NULL || out_value == NULL) {
        return false;
    }
    *out_value = stack->top->value;
    return true;
}

bool stack_pop(LinkedStack *stack, int *out_value) {
    if (stack->top == NULL || out_value == NULL) {
        return false;
    }

    Node *old_top = stack->top;
    *out_value = old_top->value;
    stack->top = old_top->next;       // Lưu đường đi trước khi free.
    --stack->size;
    free(old_top);
    return true;
}

void stack_clear(LinkedStack *stack) {
    while (stack->top != NULL) {
        Node *old_top = stack->top;
        stack->top = old_top->next;
        free(old_top);
    }
    stack->size = 0;
}

int main(void) {
    LinkedStack stack;
    stack_init(&stack);

    if (!stack_push(&stack, 10) ||
        !stack_push(&stack, 20) ||
        !stack_push(&stack, 30)) {
        stack_clear(&stack);
        return 1;
    }

    int value = 0;
    while (stack_pop(&stack, &value)) {
        printf("%d ", value);        // 30 20 10
    }
    printf("\n");

    stack_clear(&stack);              // An toàn khi stack đã rỗng.
    return 0;
}
```

### Các bảo đảm và tiền điều kiện trong C

Ví dụ giả định các con trỏ `stack` truyền vào hàm là **hợp lệ, trỏ tới một cấu trúc đã khởi tạo và không bị truy cập đồng thời mà thiếu đồng bộ**. `stack_push` cố ý cấp phát nút **trước khi cập nhật `top`**: nếu `malloc` thất bại, không làm hỏng stack hiện tại.

`stack_pop` đọc giá trị và `next` trước khi `free` nút. Nó trả `bool` riêng vì một giá trị `int` bất kỳ — kể cả `0` hay `-1` — đều có thể là dữ liệu hợp lệ, không nên dùng một giá trị số để báo stack rỗng.

`stack_clear` duyệt `n` nút và giải phóng từng nút, nên mất **`O(n)` thời gian** với giả định mỗi lần `free` nút có chi phí hằng số trong mô hình. Với cấu trúc chứa con trỏ đến dữ liệu được cấp phát động riêng, còn phải quy định **stack có sở hữu dữ liệu đích hay chỉ sở hữu nút chứa con trỏ** để tránh rò rỉ hoặc giải phóng nhầm.

## 11. Lập luận tính đúng đắn bằng bất biến

Có thể chứng minh bằng **quy nạp theo số thao tác** rằng stack liên kết trả kết quả đúng LIFO.

### Trạng thái ban đầu

Stack rỗng có `top = null`, `size = 0`. Chuỗi nút là rỗng; bất biến `top`, độ dài và không có chu trình đều đúng.

### Sau một phép push(x) thành công

Giả sử trước thao tác các nút từ đỉnh xuống là `[a, b, c, …]`, đúng thứ tự phần tử từ mới đến cũ. Tạo nút `x` và đặt `x.next` đến `top` cũ, nên chuỗi mới là:

\[
[x,a,b,c,\ldots].
\]

Nút mới đứng đầu, không làm thay đổi liên kết của các nút bên dưới. Nếu không tái sử dụng nút đã thuộc cấu trúc, không tạo vòng mới. `size` tăng một, nên độ dài đếm được cũng tăng một. `x` là phần tử mới nhất — đúng LIFO.

### Sau một phép pop() thành công

Với chuỗi trước thao tác là `[x,a,b,\ldots]`, giá trị trên đỉnh là `x`. Đổi `top` thành `old_top.next`, ta có chuỗi mới:

\[
[a,b,\ldots].
\]

Thao tác trả `x` và giảm `size` một đơn vị, giữ nguyên thứ tự các nút còn lại. Vậy `pop` trả **đúng phần tử được thêm gần nhất trong số các phần tử còn tồn tại**.

### Nếu thao tác thất bại

- `pop`/`peek` trên stack rỗng báo lỗi và **không thay đổi trạng thái**.
- `push` thất bại khi cấp phát không được làm thay đổi `top` hay `size`.

Nhờ đó bất biến được duy trì qua mọi chuỗi thao tác hợp lệ. Chi phí của `push` và `pop` không phụ thuộc số nút trong chuỗi, vì chúng chỉ truy cập `top` và tối đa một liên kết `next`.

## 12. Độ phức tạp thời gian và bộ nhớ

Giả sử lưu `n` phần tử, mỗi nút có kích thước cố định và thao tác cấp phát, truy cập, giải phóng một nút được tính là `O(1)`.

| Thao tác | Thời gian | Bộ nhớ phụ do thao tác | Lý do |
|---|---|---|---|
| `push(x)` | `O(1)` | `O(1)` cho một nút mới | Nối nút mới trước `top` |
| `pop()` | `O(1)` | `O(1)` trong quá trình tháo | Lấy `top` rồi chuyển sang `next` |
| `peek()` | `O(1)` | `O(1)` | Đọc giá trị từ `top` |
| `is_empty()` | `O(1)` | `O(1)` | So sánh `top` với `null` |
| `size()` nếu lưu bộ đếm | `O(1)` | `O(1)` | Đọc metadata |
| `size()` nếu không lưu bộ đếm | `O(n)` | `O(1)` | Phải đếm các nút |
| Duyệt toàn bộ stack | `\Theta(n)` | `O(1)` nếu chỉ dùng biến con trỏ | Thăm từng nút |
| Sao chép toàn bộ stack | `O(n)` nếu sao chép từng nút/giá trị `O(1)` | `O(n)` | Phải tạo `n` nút |
| `clear()` | `O(n)` | `O(1)` nếu giải phóng lặp | Xử lý từng nút |

**Dung lượng lưu trữ của stack:** `O(n)` để giữ `n` nút, mỗi nút gồm giá trị và ít nhất một liên kết. `size` và `top` chỉ cần bộ nhớ metadata `O(1)`.

Chú ý rằng “`pop` bộ nhớ phụ `O(1)`” không có nghĩa stack vẫn chiếm đúng số byte như trước: một nút có thể được **giải phóng**. Ngược lại, bộ cấp phát hoặc runtime có thể giữ vùng nhớ đã được giải phóng ở cấp phát thấp để tái sử dụng, nên số byte bộ nhớ tiến trình thấy từ hệ điều hành **không nhất thiết giảm ngay**.

Với phần tử là đối tượng lớn có thao tác sao chép/hủy không hằng số, cần cộng chi phí **khởi tạo/sao chép/hủy giá trị** vào phân tích; thời gian `O(1)` ở đây nói về **số bước liên kết nút** theo mô hình đã giả định.

## 13. So sánh stack liên kết với stack mảng động

Một stack cũng có thể cài bằng **mảng động**, đặt đỉnh ở **cuối mảng** để `push` tương ứng với `append`, `pop` tương ứng với xóa phần tử cuối.

| Tiêu chí | Stack bằng danh sách liên kết đơn | Stack bằng mảng động |
|---|---|---|
| Vị trí đỉnh | Nút đầu `top` | Phần tử cuối vùng dữ liệu |
| `push` | `O(1)` thay liên kết; thường cấp phát một nút | `O(1)` **khấu hao** khi tăng dung lượng theo tỷ lệ; lần mở rộng có thể `O(n)` |
| `pop` | `O(1)`, tháo nút đầu | `O(1)` cho xóa cuối trong các triển khai thông dụng; có thể phụ thuộc chính sách thu hẹp |
| Chi phí bộ nhớ | Mỗi nút thêm ít nhất một liên kết và overhead cấp phát | Một vùng lưu trữ liên tiếp, có thể dư `capacity - size` ô |
| Cấp phát | Thường một nút khi mỗi lần `push` | Thường mở rộng theo từng đợt |
| Tính cục bộ cache | Các nút có thể nằm rải rác | Phần tử thường được đặt liên tiếp, thuận lợi hơn khi duyệt |
| Địa chỉ phần tử | Các nút còn sống thường không phải di chuyển khi thêm nút khác | Reallocation có thể làm thay đổi địa chỉ phần tử |
| Giới hạn sức chứa | Thường không có `capacity` logic cố định, nhưng bị giới hạn bởi bộ nhớ | Cũng bị giới hạn bởi bộ nhớ, kích thước và chính sách cấp phát |

**Kết luận chọn cấu trúc:** nếu chỉ cần LIFO với giá trị nhỏ và hiệu năng thực tế tốt, stack dựa trên mảng động thường hấp dẫn do ít nút cấp phát riêng và tính cục bộ bộ nhớ. Nếu cần thêm/xóa đầu bằng cách nối nút, muốn tránh dời các nút hiện có, hoặc dữ liệu đã tồn tại sẵn dưới dạng các nút liên kết, stack liên kết đáng cân nhắc.

Không nên suy ra **stack liên kết luôn nhanh hơn** chỉ vì `push` có worst-case `O(1)` về số bước liên kết. Chi phí cấp phát một nút, phân mảnh, truy cập con trỏ và hiệu năng cache có thể khiến nó chậm hơn mảng động trong nhiều trường hợp thực tế.

### So với queue và heap

Stack liên kết đơn **thêm và xóa cùng một đầu**, phù hợp LIFO. Queue FIFO cần **đưa vào một đầu và lấy ra ở đầu còn lại**; nếu cài bằng danh sách đơn thường giữ cả `head` và `tail` để `enqueue/dequeue` `O(1)`. Priority queue bằng heap chọn theo **độ ưu tiên**, không phải theo thời điểm vào. Hãy chọn ADT theo **bất biến thứ tự xử lý**, rồi mới chọn biểu diễn dữ liệu phù hợp.

## 14. Ứng dụng 1: kiểm tra dấu ngoặc đúng thứ tự

Một trường hợp ứng dụng LIFO là kiểm tra dấu ngoặc mở/đóng trong biểu thức. Khi gặp dấu mở, đưa vào stack; khi gặp dấu đóng, lấy **dấu mở gần nhất chưa được ghép** để đối chiếu. Đây là đúng tính chất LIFO.

```python
def balanced_brackets(text):
    openings = "([{"
    matching_open = {")": "(", "]": "[", "}": "{"}
    stack = LinkedStack()  # Dùng lớp ở mục 9.

    for ch in text:
        if ch in openings:
            stack.push(ch)
        elif ch in matching_open:
            if stack.is_empty():
                return False
            if stack.pop() != matching_open[ch]:
                return False
        # Các ký tự khác không tham gia kiểm tra dấu ngoặc.

    return stack.is_empty()


print(balanced_brackets("a * (b + [c])"))  # True
print(balanced_brackets("([)]"))           # False
print(balanced_brackets("(()"))            # False
print(balanced_brackets("())"))            # False
```

Với chuỗi `n` ký tự, mỗi ký tự được đọc một lần và mỗi dấu ngoặc được `push` hoặc `pop` nhiều nhất một lần; thời gian **`O(n)`** theo mô hình thao tác stack `O(1)`, bộ nhớ phụ **`O(n)`** ở trường hợp tất cả ký tự là dấu mở.

**Giới hạn ví dụ:** đoạn mã chỉ kiểm tra thứ tự ba loại dấu ngoặc và **bỏ qua các ký tự khác**. Nếu đầu vào là một ngôn ngữ lập trình có chuỗi ký tự, chú thích và escape, việc phân tích cú pháp thật phải phân biệt dấu ngoặc **nằm trong literal/comment** với dấu ngoặc thực sự tạo cấu trúc.

## 15. Ứng dụng 2: duyệt DFS trên đồ thị không đệ quy

**DFS (Depth-First Search)** có thể dùng stack tường minh để duyệt đồ thị theo hướng ưu tiên một nhánh rồi quay lui. Khi thay lời gọi đệ quy bằng stack, ta chủ động quản lý những đỉnh còn chờ xử lý.

Ví dụ dùng danh sách kề `graph`, trong đó mỗi đỉnh là một khóa có thể băm:

```python
def iterative_dfs(graph, start):
    seen = {start}
    stack = LinkedStack()
    stack.push(start)
    order = []

    while not stack.is_empty():
        vertex = stack.pop()
        order.append(vertex)

        for neighbor in graph.get(vertex, []):
            if neighbor not in seen:
                seen.add(neighbor)  # Đánh dấu khi push: tránh push lặp.
                stack.push(neighbor)

    return order


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}

print(iterative_dfs(graph, "A"))  # ['A', 'C', 'D', 'B']
```

Ở ví dụ, thứ tự duyệt các đỉnh kề **có ảnh hưởng** đến thứ tự DFS vì đỉnh được `push` sau sẽ được `pop` trước. Việc đánh dấu vào `seen` **khi `push`** giúp mỗi đỉnh được thêm nhiều nhất một lần; với danh sách kề, thao tác duyệt các cạnh và đỉnh có tổng thời gian **`O(V+E)`** đối với đồ thị được duyệt, giả định thao tác tập băm có chi phí kỳ vọng `O(1)`. Bộ nhớ cho `seen` và stack tường minh là **`O(V)`** ngoài dữ liệu đồ thị.

**Phân biệt hai mục tiêu:** DFS tường minh này trả **thứ tự các đỉnh được thăm**, không phải cây DFS với đầy đủ thời điểm vào/ra hay phân loại cạnh như một số thuật toán đồ thị chuyên sâu. Nếu cần mô phỏng chính xác hành vi vào/ra của DFS đệ quy, stack có thể phải lưu **khung trạng thái** gồm đỉnh và vị trí duyệt hàng xóm, chứ không chỉ lưu đỉnh.

## 16. Những lỗi thường gặp khi cài stack liên kết

| Lỗi | Triệu chứng | Cách sửa |
|---|---|---|
| Gán `top = node` rồi `node.next = top` | Nút mới tự trỏ tới mình, mất chuỗi cũ | Gán `node.next = top` trước, rồi đổi `top` |
| `pop` truy cập `top.next` khi rỗng | Truy cập `null` hoặc exception | Kiểm tra underflow trước |
| Giải phóng `top` trước khi đọc `next` | Use-after-free | Lưu nút/`next` trước khi giải phóng |
| Quên cập nhật `size` | Metadata không khớp số nút | Tăng sau `push` thành công, giảm sau `pop` thành công |
| `push` cập nhật `top` trước khi biết cấp phát thành công | Stack có thể hỏng khi hết bộ nhớ | Chuẩn bị nút trước khi nối |
| Không giải phóng nút khi xóa trong C | Memory leak | `free` mỗi nút đúng một lần |
| Dùng `None` hoặc `-1` làm dấu underflow duy nhất | Nhầm lẫn với dữ liệu thật | Dùng ngoại lệ hoặc trạng thái thành công riêng |
| Dùng nút cuối làm đỉnh của danh sách đơn không có `prev` | `pop` có thể phải duyệt `O(n)` | Dùng nút đầu làm đỉnh |
| Dùng tên `stack` để suy luận luôn nằm trên call stack | Nhầm ADT với vùng nhớ lời gọi hàm | Phân biệt ngăn xếp dữ liệu và call stack của runtime |
| Hai luồng cùng sửa `top` không đồng bộ | Mất nút, cập nhật sai hoặc lỗi vòng đời | Dùng khóa hoặc stack đồng thời được thiết kế riêng |

### Stack liên kết không tự động an toàn khi chạy đa luồng

`push` và `pop` có một vài phép gán con trỏ, nhưng **không phải vì vậy mà chúng nguyên tử (atomic)**. Nếu hai luồng cùng đọc và ghi `top` không được đồng bộ, một cập nhật có thể ghi đè cập nhật khác, gây mất dữ liệu. Trong thiết kế stack lock-free, việc cập nhật `top` thường sử dụng thao tác nguyên tử thích hợp và còn phải xử lý vấn đề **ABA**, thu hồi nút an toàn (ví dụ hazard pointers hoặc epoch-based reclamation). Đây là bài toán khác với cài đặt stack đơn luồng cơ bản.

## 17. Bài tập vận dụng

**Bài 1 — Mô phỏng trạng thái.** Stack ban đầu rỗng. Thực hiện `push(1)`, `push(3)`, `push(5)`, `pop()`, `push(8)`, `peek()`, `pop()`. Hai lần `pop` và một lần `peek` trả về gì? Stack cuối cùng chứa gì từ đỉnh xuống?

**Gợi ý:** `pop` đầu trả `5`; `peek` trả `8`; `pop` cuối trả `8`. Stack còn `[3, 1]` từ đỉnh xuống.

**Bài 2 — Kiểm tra bất biến.** Stack liên kết đơn có `top → N3 → N2 → N1 → null`, `size = 3`. Sau `pop()`, hãy mô tả `top`, `size` và liên kết của nút đã tháo.

**Gợi ý:** `top = N2`, `size = 2`. Nút `N3` được tách; nếu còn giữ nó trong mô hình quản lý, có thể đặt `N3.next = null` trước khi giải phóng.

**Bài 3 — Phát hiện lỗi.** Vì sao đoạn mã `stack.top = node; node.next = stack.top;` không đúng cho `push`?

**Gợi ý:** Sau phép gán đầu tiên, `stack.top` đã là `node`, nên `node.next` sẽ trỏ chính `node`. Chuỗi cũ bị mất khỏi `top`; bất biến không có chu trình bị phá vỡ.

**Bài 4 — Thời gian xử lý.** Cần thực hiện `n` lần `push` rồi `n` lần `pop` trên stack danh sách liên kết. Tổng số bước liên kết và chi phí bộ nhớ lớn nhất là bao nhiêu, với giả định mỗi nút có kích thước cố định?

**Gợi ý:** Tổng thời gian `O(n)` trong mô hình mỗi thao tác `O(1)`; số nút lớn nhất là `n` nên bộ nhớ đỉnh `O(n)`.

**Bài 5 — Lựa chọn cấu trúc.** Vì sao stack bằng danh sách liên kết đơn không cần `tail`, trong khi queue cài bằng danh sách đơn thường lưu cả `head` và `tail`?

**Gợi ý:** Stack chỉ thêm/xóa ở đầu nên chỉ cần `top`. Queue thêm ở cuối và xóa ở đầu để đáp ứng FIFO; giữ `tail` cho thêm cuối `O(1)`.

**Bài 6 — An toàn bộ nhớ.** Trong C, vì sao phải đọc `old_top->next` trước khi gọi `free(old_top)`? Khi nào nên phân biệt giải phóng nút và giải phóng dữ liệu mà nút trỏ tới?

**Gợi ý:** Sau `free` không được truy cập `old_top`. Nếu `value` là con trỏ đến bộ nhớ được quản lý riêng, phải có hợp đồng rõ ai sở hữu dữ liệu đích; không tự `free` nếu stack chỉ mượn tham chiếu.

**Bài 7 — Bài toán ứng dụng.** Với chuỗi dấu ngoặc `"([]{})"`, giải thích ngắn gọn những thao tác stack khi gặp dấu đóng `']'` và `'}'`. Nếu chuỗi là `"([)]"`, thuật toán phát hiện sai ở đâu?

**Gợi ý:** Với chuỗi hợp lệ, `']'` cần gặp `'['` đang ở đỉnh và `'}'` cần gặp `'{'`. Với `"([)]"`, khi gặp `')'` thì đỉnh đang là `'['`, không khớp `'('` nên trả sai.

## 18. Checklist khi triển khai

Trước khi dùng stack liên kết trong một hệ thống thật, hãy tự kiểm tra:

1. **Ngữ nghĩa LIFO** đã được thể hiện bằng các phép `push`, `pop`, `peek` chưa?
2. **`top` trỏ đầu danh sách** để cả thêm và xóa đều không phải tìm nút trước?
3. **Bất biến rỗng và `size`** được giữ đúng sau mọi thao tác?
4. **Nút mới được chuẩn bị trước khi đổi `top`**, đặc biệt khi cấp phát có thể thất bại?
5. **`pop` xử lý underflow** và không truy cập nút sau khi giải phóng?
6. **Quyền sở hữu dữ liệu** khác với quyền sở hữu nút đã được quy định rõ chưa?
7. **Chi phí cấp phát/giải phóng, bộ nhớ mỗi nút và cache locality** đã được cân nhắc khi so sánh với mảng động?
8. **Truy cập đồng thời** có bị cấm, khóa lại hoặc xử lý bởi cấu trúc thread-safe thích hợp chưa?
9. **Các trường hợp biên** — rỗng, một phần tử, nhiều phần tử, lỗi cấp phát, `clear` lặp lại — đã được kiểm tra?

## 19. Tổng kết

**Stack bằng danh sách liên kết đơn** là một cách cài đặt LIFO gọn: mỗi nút chứa `value` và `next`, còn stack giữ tham chiếu **`top`** đến nút đầu. `push` nối nút mới lên trước `top`; `pop` tháo nút hiện tại rồi chuyển `top` tới `next`. Khi đã có `top` hợp lệ, **hai thao tác chỉ cập nhật số lượng liên kết không đổi**, thường được phân tích là **`O(1)` mỗi lần**.

Đánh đổi của biểu diễn liên kết là **con trỏ và cấp phát riêng trên mỗi nút**, tính cục bộ bộ nhớ thường kém hơn vùng lưu trữ liên tiếp, cùng trách nhiệm giữ vòng đời nút an toàn. Stack dựa trên mảng động có `push` **khấu hao `O(1)`** và có thể tận dụng cache tốt; stack liên kết tránh phải dời toàn bộ các nút khi tăng quy mô. Việc chọn biểu diễn nên dựa trên **bất biến LIFO, mẫu thao tác, chi phí bộ nhớ, độ trễ và ngôn ngữ sử dụng**, thay vì chỉ nhìn một ký hiệu Big-O.

Nắm vững cách liên kết `top` cũng mở đường cho nhiều thuật toán thực tế: **kiểm tra dấu ngoặc, phân tích biểu thức, hoàn tác thao tác và duyệt sâu đồ thị**. Điểm quan trọng nhất không chỉ là viết được `push/pop`, mà còn **giữ đúng thứ tự LIFO, bất biến liên kết, trách nhiệm giải phóng và hợp đồng lỗi** qua mọi trường hợp.
