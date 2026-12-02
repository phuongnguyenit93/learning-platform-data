# Ngăn xếp bằng mảng cố định hoặc mảng động

**Ngăn xếp (stack)** là cấu trúc dữ liệu theo nguyên tắc **vào sau, ra trước** (*Last In, First Out — LIFO*). Người dùng chỉ thêm, lấy hoặc quan sát phần tử ở **đỉnh** (*top*) của ngăn xếp. Hai cách biểu diễn phổ biến là **mảng cố định** và **mảng động**: cả hai đều lưu các phần tử theo chỉ số trên một vùng bộ nhớ liên tiếp, nhưng khác nhau về giới hạn sức chứa và chi phí mở rộng.

Bài học thuộc chương **Ngăn xếp** của mô-đun cấu trúc dữ liệu. Mục tiêu là hiểu mối liên hệ giữa **bất biến, thao tác, thời gian và bộ nhớ**, để biết lúc nào nên chọn mảng cố định, mảng động hay một cấu trúc thay thế như danh sách liên kết. Cách tư duy này cũng hữu ích khi học mảng, queue, bảng băm, cây, heap và đồ thị.

Sau bài này, bạn có thể:

1. Biểu diễn stack bằng mảng và biến đếm hoặc chỉ số đỉnh.
2. Thực hiện **push, pop, peek, size, is_empty** theo đúng LIFO.
3. Xử lý **overflow** (thêm khi đã đầy) và **underflow** (lấy khi đang rỗng).
4. Giải thích vì sao thao tác thêm cuối mảng động thường có chi phí **O(1) khấu hao**, nhưng một lần riêng lẻ có thể **O(n)**.
5. So sánh bộ nhớ, tính cục bộ dữ liệu, vòng đời tham chiếu và tính phù hợp với ứng dụng.

## 1. Đặc tả logic của stack và quy tắc LIFO

Giả sử lần lượt thêm A, B, C vào một stack rỗng:

~~~text
push(A)           push(B)           push(C)

   top               top               top
    ▼                 ▼                 ▼
 ┌─────┐           ┌─────┐           ┌─────┐
 │  A  │           │  B  │           │  C  │
 └─────┘           ├─────┤           ├─────┤
                   │  A  │           │  B  │
                   └─────┘           ├─────┤
                                     │  A  │
                                     └─────┘

pop() trả C; pop() tiếp theo trả B; pop() cuối trả A.
~~~

| Phép toán | Đặc tả | Ví dụ trên stack [A, B, C] (đáy tới đỉnh) |
| --- | --- | --- |
| **push(x)** | Đưa x lên đỉnh | push(D) cho [A, B, C, D] |
| **pop()** | Trả về và loại bỏ đỉnh | Trả C, còn [A, B] |
| **peek()** hoặc **top()** | Đọc đỉnh, không xóa | Trả C, stack không đổi |
| **is_empty()** | Kiểm tra rỗng | Sai |
| **size()** | Số phần tử hiện có | 3 |
| **is_full()** | Đã dùng hết sức chứa hiện tại hay chưa? | Chỉ áp dụng khi đã định nghĩa capacity |

**Stack là hợp đồng hành vi**, không phải tên của một cách cấp phát bộ nhớ. Dù mảng có khả năng truy cập ngẫu nhiên, một API stack không nên cho phép chèn/xóa tùy ý ở giữa nếu mục tiêu là bảo đảm LIFO.

Đặc tả còn phải nói rõ lỗi được biểu diễn thế nào. Ví dụ, khi stack rỗng, pop có thể trả trạng thái thất bại, ném ngoại lệ hoặc trả một kiểu giá trị có/không. Không thể dùng giá trị 0 để báo rỗng nếu 0 cũng là dữ liệu hợp lệ.

## 2. Biểu diễn bằng buffer, size và top

Một stack trên mảng có thể lưu **size** là số phần tử hiện tại và **capacity** là tổng số ô được cấp:

~~~text
capacity = 6; size = 3

chỉ số        0      1      2      3      4      5
           ┌─────┬─────┬─────┬─────┬─────┬─────┐
buffer     │  A  │  B  │  C  │  -- │  -- │  -- │
           └─────┴─────┴─────┴─────┴─────┴─────┘
                           ▲      ▲
                          top   ô để push tiếp

Các vị trí [0, size) chứa phần tử logic.
Các vị trí [size, capacity) là ô dự phòng.
~~~

Quy ước **size là số phần tử**:

- **push(x):** ghi vào ô buffer[size], sau đó tăng size; điều kiện là còn chỗ.
- **pop():** giảm size rồi lấy buffer[size]; điều kiện là size lớn hơn 0.
- **peek():** đọc buffer[size - 1] mà không thay size; cũng cần size lớn hơn 0.
- **is_empty():** size bằng 0.
- **is_full():** size bằng capacity.

**Bất biến quan trọng nhất:**

\[
\boxed{0 \le \mathrm{size} \le \mathrm{capacity}}
\]

Nếu size lớn hơn 0, chỉ số đỉnh là **size - 1**. Các phần tử từ chỉ số 0 đến size - 1 phải giữ đúng thứ tự được thêm vào và chưa bị lấy ra. Các ô từ size tới trước capacity **không phải dữ liệu logic**, dù còn giữ các bit cũ.

### Quy ước dùng top_index

Một cài đặt khác lưu **top_index** là chỉ số của phần tử đỉnh, dùng giá trị **-1** để biểu diễn stack rỗng. Hai quy ước có quan hệ:

\[
\mathrm{top\_index} = \mathrm{size} - 1.
\]

Khi dùng kiểu **size_t** không dấu trong C, biểu diễn theo size thường thuận tiện hơn vì không cần dùng -1 làm giá trị canh gác. Không được trộn hai cách: nếu size đã là số phần tử, thì **buffer[size] là ô mới để thêm, không phải phần tử đỉnh hiện tại**.

## 3. Stack dùng mảng cố định

**Mảng cố định** có tổng sức chứa **C** được xác định khi tạo. Capacity không thay đổi trong suốt quá trình stack hoạt động; chỉ size tăng/giảm.

~~~text
capacity=4

Ban đầu: size=0    [ -- ][ -- ][ -- ][ -- ]
push(10): size=1   [ 10 ][ -- ][ -- ][ -- ]
push(20): size=2   [ 10 ][ 20 ][ -- ][ -- ]
push(30): size=3   [ 10 ][ 20 ][ 30 ][ -- ]
push(40): size=4   [ 10 ][ 20 ][ 30 ][ 40 ]
                              đã đầy!

push(50): báo overflow; size và các phần tử cũ không đổi.
~~~

Nếu **size < capacity**, push chỉ cần một phép gán và một lần tăng biến đếm, nên thường **O(1)** thời gian. Khi pop hoặc peek không rỗng, cũng chỉ cần vài thao tác, nên **O(1)**.

### Overflow: thử thêm khi đầy

Khi **size == capacity**, ô buffer[size] nằm ngoài vùng hợp lệ. Một API có thể trả **false**, ném ngoại lệ hoặc từ chối dữ liệu theo hợp đồng. **Không được ghi vượt mảng**, vì trên C/C++ hành vi đó có thể không xác định, gây lỗi chương trình hoặc làm hỏng bộ nhớ.

### Underflow: thử lấy khi rỗng

Khi **size == 0**, pop và peek không có phần tử để trả. Trong C, nếu size có kiểu **size_t** không dấu, phép giảm --size từ 0 sẽ cuộn vòng về một số rất lớn. Vì vậy cần **kiểm tra size trước khi giảm**.

| Thao tác | Tiền điều kiện thành công | Hậu điều kiện | Chi phí khi hợp lệ |
| --- | --- | --- | --- |
| push(x) | size nhỏ hơn capacity | size tăng 1; x thành đỉnh | O(1) |
| pop() | size lớn hơn 0 | Trả đỉnh cũ; size giảm 1 | O(1) |
| peek() | size lớn hơn 0 | Trả đỉnh; size không đổi | O(1) |

## 4. Cài đặt stack mảng cố định bằng C

Ví dụ dùng bốn ô số nguyên nằm trực tiếp trong một struct. Phép toán trả **bool** để phân biệt thành công và thất bại; với pop/peek, dữ liệu được ghi qua tham số đầu ra.

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>

enum { STACK_CAPACITY = 4 };

typedef struct {
    int data[STACK_CAPACITY];
    size_t size;
} FixedStack;

static void stack_init(FixedStack *s) {
    s->size = 0;
}

static bool stack_is_empty(const FixedStack *s) {
    return s->size == 0;
}

static bool stack_is_full(const FixedStack *s) {
    return s->size == STACK_CAPACITY;
}

static bool stack_push(FixedStack *s, int value) {
    if (stack_is_full(s)) {
        return false; /* Overflow, không đổi trạng thái. */
    }
    s->data[s->size] = value;
    s->size += 1;
    return true;
}

static bool stack_pop(FixedStack *s, int *out) {
    if (out == NULL || stack_is_empty(s)) {
        return false; /* Underflow hoặc tham số lỗi. */
    }
    s->size -= 1;
    *out = s->data[s->size];
    return true;
}

static bool stack_peek(const FixedStack *s, int *out) {
    if (out == NULL || stack_is_empty(s)) {
        return false;
    }
    *out = s->data[s->size - 1];
    return true;
}

int main(void) {
    FixedStack s;
    stack_init(&s);
    stack_push(&s, 10);
    stack_push(&s, 20);
    stack_push(&s, 30);
    stack_push(&s, 40);

    printf("size=%zu, full=%d\n", s.size, stack_is_full(&s));
    printf("push(50)=%d\n", stack_push(&s, 50));

    int value;
    while (stack_pop(&s, &value)) {
        printf("%d ", value);
    }
    printf("\n");
    printf("empty=%d\n", stack_is_empty(&s));
    printf("pop_empty=%d\n", stack_pop(&s, &value));
    return 0;
}
~~~

Kết quả chính:

~~~text
size=4, full=1
push(50)=0
40 30 20 10
empty=1
pop_empty=0
~~~

Mã giả định con trỏ tới FixedStack hợp lệ, chỉ có một luồng thao tác và phần tử là int, không sở hữu tài nguyên khác. Nếu triển khai thành thư viện, cần định nghĩa đầy đủ cách kiểm tra tham số, vòng đời đối tượng và tính an toàn trong môi trường đồng thời.

### Chi phí bộ nhớ của mảng cố định

Với C ô, mỗi ô w byte, vùng lưu phần tử chiếm khoảng **C × w byte**, cộng metadata và padding. Có thể nói dùng **O(C) bộ nhớ theo tham số capacity C**; nếu C được giữ cố định, đó là **O(1) theo số phần tử logic n**. Không được kết luận chỉ dựa vào ký hiệu O(1) mà chương trình chắc chắn tiêu thụ rất ít byte: C có thể là một hằng số lớn.

Khi khai báo một đối tượng FixedStack lớn trong hàm C, đối tượng có thể nằm trong vùng lưu biến cục bộ gắn với **call stack** của chương trình. Call stack của môi trường thực thi là khái niệm khác với **cấu trúc dữ liệu stack**; một bộ đệm có kích thước cố định cũng có thể được cấp trên heap nếu ứng dụng cần.

## 5. Stack bằng mảng động: khi chưa biết trước độ sâu

**Mảng động** giữ thêm **buffer, size và capacity**, với bất biến 0 ≤ size ≤ capacity. Khi đầy, stack có thể **tăng dung lượng** nếu hệ thống còn bộ nhớ:

~~~text
Ban đầu sau push(A), push(B):
[ A ][ B ]                 size=2, capacity=2

push(C):
  cấp vùng mới bốn ô
  chuyển A, B theo đúng thứ tự
  ghi C ở vị trí 2
[ A ][ B ][ C ][ -- ]       size=3, capacity=4

push(D):
[ A ][ B ][ C ][ D ]        size=4, capacity=4

push(E):
[ A ][ B ][ C ][ D ][ E ][ -- ][ -- ][ -- ]
                            size=5, capacity=8
~~~

Quy trình trừu tượng:

~~~text
push(x):
    nếu size == capacity:
        chọn capacity mới đủ chứa size + 1 phần tử
        thử cấp hoặc mở rộng buffer
        nếu thất bại: báo lỗi, giữ nguyên trạng thái cũ
        nếu phải chuyển bộ đệm: giữ nguyên thứ tự phần tử
    buffer[size] = x
    size = size + 1
~~~

Chính sách tăng phổ biến là **nhân capacity với một tỉ lệ lớn hơn 1** (ví dụ gấp đôi). Cách này tránh phải cấp phát và chép lại toàn bộ dữ liệu sau mỗi lần thêm. Khi cần lưu đối tượng phức tạp, quá trình mở rộng còn phải tôn trọng quy tắc sao chép, di chuyển, hủy đối tượng và xử lý ngoại lệ.

### Có nên thu nhỏ buffer sau pop?

Không nhất thiết. Pop có thể giảm size mà giữ nguyên capacity để dùng lại:

~~~text
Trước pop: size=5, capacity=8
[ A ][ B ][ C ][ D ][ E ][ -- ][ -- ][ -- ]

Sau pop trả E: size=4, capacity=8
[ A ][ B ][ C ][ D ][ -- ][ -- ][ -- ][ -- ]
~~~

Nếu thu nhỏ mỗi lần xóa, một chuỗi push/pop quanh ngưỡng có thể gây nhiều lần cấp phát lại (*thrashing*). Có thể dùng thao tác thu nhỏ riêng hoặc ngưỡng giảm dung lượng thấp hơn nhiều ngưỡng tăng (ví dụ size ≤ capacity/4). Đây là lựa chọn cài đặt, không phải đặc điểm bắt buộc của mọi stack động.

## 6. Cài đặt stack động bằng Python

Trong Python, **list.append()** và **list.pop()** không có đối số đều làm việc tại **cuối danh sách**. Điều này khớp với đỉnh stack. Lớp sau chỉ bộc lộ các thao tác LIFO:

~~~python
class ArrayStack:
    def __init__(self):
        self._items = []

    def is_empty(self):
        return len(self._items) == 0

    def size(self):
        return len(self._items)

    def push(self, value):
        self._items.append(value)

    def pop(self):
        if self.is_empty():
            raise IndexError("pop từ stack rỗng")
        return self._items.pop()

    def peek(self):
        if self.is_empty():
            raise IndexError("peek từ stack rỗng")
        return self._items[-1]


stack = ArrayStack()
for x in ("A", "B", "C"):
    stack.push(x)

print(stack.peek())       # C
print(stack.size())       # 3
print(stack.pop())        # C
print(stack.pop())        # B
print(stack.pop())        # A
print(stack.is_empty())   # True
~~~

**Lưu ý:** trong CPython phổ biến, list dùng mảng động chứa **tham chiếu** tới đối tượng và có thể cấp dư sức chứa. Chính sách tăng capacity nội bộ không phải một hợp đồng cố định của ngôn ngữ Python. Dùng **list.pop(0)** sẽ lấy phần tử đầu và thường phải dịch các tham chiếu còn lại, có thể mất O(n), nên không phù hợp khi đã chọn cuối list làm đỉnh.

## 7. Cài đặt stack động thủ công bằng C

Để quan sát rõ cách quản lý bộ đệm, ví dụ tiếp theo dùng **malloc/realloc** và **free** để quản lý vùng lưu int. Lần đầu cấp ít nhất bốn ô; những lần tiếp theo tăng gấp đôi khi an toàn. Mỗi hàm thêm hoặc lấy phần tử trả về trạng thái thành công/thất bại.

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    int *buffer;
    size_t size;
    size_t capacity;
} DynamicStack;

static void ds_init(DynamicStack *s) {
    s->buffer = NULL;
    s->size = 0;
    s->capacity = 0;
}

/* Bảo đảm có ít nhất minimum ô; size không đổi. */
static bool ds_reserve(DynamicStack *s, size_t minimum) {
    if (minimum <= s->capacity) {
        return true;
    }

    const size_t limit = SIZE_MAX / sizeof *s->buffer;
    if (minimum > limit) {
        return false; /* Ngăn tràn khi tính số byte. */
    }

    size_t next = s->capacity == 0 ? 4 : s->capacity;
    if (next > limit) {
        next = limit;
    }

    while (next < minimum) {
        if (next > limit / 2) {
            next = limit;
        } else {
            next *= 2;
        }
    }

    int *new_buffer = realloc(s->buffer,
                              next * sizeof *s->buffer);
    if (new_buffer == NULL) {
        return false;
    }

    s->buffer = new_buffer;
    s->capacity = next;
    return true;
}

static bool ds_push(DynamicStack *s, int value) {
    if (s->size == SIZE_MAX) {
        return false; /* Không thể tính size + 1. */
    }
    if (s->size == s->capacity &&
        !ds_reserve(s, s->size + 1)) {
        return false; /* Thất bại: stack không thay đổi. */
    }

    s->buffer[s->size] = value;
    s->size += 1;
    return true;
}

static bool ds_pop(DynamicStack *s, int *out) {
    if (out == NULL || s->size == 0) {
        return false;
    }
    s->size -= 1;
    *out = s->buffer[s->size];
    return true;
}

static bool ds_peek(const DynamicStack *s, int *out) {
    if (out == NULL || s->size == 0) {
        return false;
    }
    *out = s->buffer[s->size - 1];
    return true;
}

static void ds_destroy(DynamicStack *s) {
    free(s->buffer);
    s->buffer = NULL;
    s->size = 0;
    s->capacity = 0;
}

int main(void) {
    DynamicStack s;
    ds_init(&s);

    for (int x = 10; x <= 50; x += 10) {
        if (!ds_push(&s, x)) {
            fputs("Không đủ bộ nhớ để thêm phần tử\n", stderr);
            ds_destroy(&s);
            return EXIT_FAILURE;
        }
        printf("push(%d): size=%zu, capacity=%zu\n",
               x, s.size, s.capacity);
    }

    int top;
    if (ds_peek(&s, &top)) {
        printf("peek=%d\n", top);
    }
    while (ds_pop(&s, &top)) {
        printf("pop=%d\n", top);
    }

    ds_destroy(&s);
    return EXIT_SUCCESS;
}
~~~

Kết quả theo chính sách tăng dung lượng đã cài:

~~~text
push(10): size=1, capacity=4
push(20): size=2, capacity=4
push(30): size=3, capacity=4
push(40): size=4, capacity=4
push(50): size=5, capacity=8
peek=50
pop=50
pop=40
pop=30
pop=20
pop=10
~~~

### Các điều kiện an toàn đáng chú ý

1. **Giới hạn số byte:** trước khi cấp phát, kiểm tra số phần tử không vượt quá SIZE_MAX chia cho kích thước một phần tử. Nếu nhân trước rồi mới kiểm tra, phép nhân số nguyên có thể tràn và cấp một vùng quá nhỏ.
2. **Con trỏ tạm cho realloc:** khi realloc thất bại, buffer cũ vẫn còn. Nếu ghi đè thẳng biến buffer bằng NULL, chương trình mất tham chiếu đến vùng nhớ cũ.
3. **Commit metadata sau khi thành công:** chỉ cập nhật buffer/capacity sau khi cấp phát thành công; chỉ tăng size sau khi ghi phần tử mới.
4. **Không cấp phát lại khi pop:** giảm size không buộc phải thu nhỏ buffer. Với int, không cần gọi destructor; với phần tử phức tạp, phải xử lý đúng quyền sở hữu.
5. **Giải phóng đúng một lần:** ds_destroy gọi free rồi trả metadata về trạng thái rỗng. Không dùng con trỏ cũ sau khi bộ đệm đã được giải phóng.

Đây là **cài đặt minh họa một luồng**, giả định con trỏ DynamicStack truyền vào là hợp lệ; nó chưa phải thư viện hỗ trợ đa luồng, đối tượng có hàm hủy hoặc mọi chế độ lỗi của hệ thống.

## 8. Phân tích thời gian và bộ nhớ

Đặt **n = size**, **C = capacity**. Giả sử việc sao chép một phần tử tốn O(1), các phép toán chỉ số và cấp phát được phân tích theo mô hình thông dụng, còn chi phí nghiệp vụ trên giá trị không được tính vào thao tác cấu trúc.

| Thao tác / đặc điểm | Mảng cố định | Mảng động tăng dung lượng theo tỉ lệ |
| --- | --- | --- |
| push khi còn ô trống | **O(1)** | **O(1)** |
| push khi đầy | Báo overflow trong **O(1)** | Có thể chép n phần tử, **O(n)** trường hợp xấu |
| push qua chuỗi nhiều lần thêm | **O(1)** mỗi lần thành công trước khi hết C ô | **O(1) khấu hao** mỗi lần thêm |
| pop khi không rỗng, không thu nhỏ | **O(1)** | **O(1)** |
| peek | **O(1)** | **O(1)** |
| is_empty, size | **O(1)** | **O(1)** |
| Bộ nhớ vùng phần tử | **Θ(C)** vị trí | **Θ(capacity)** vị trí tại thời điểm xét |
| Bộ nhớ bổ sung khi mở rộng | Không có mở rộng | Có thể tạm thời cần **O(n)** vị trí cho buffer mới |

### Vì sao push trên mảng động chỉ O(1) khấu hao?

Giả sử capacity tăng gấp đôi. Khi bắt đầu từ một ô, các mức sức chứa lần lượt là 1, 2, 4, 8, 16,... Nếu lần mở rộng phải chuyển toàn bộ phần tử đang có, tổng số lần chuyển qua một chuỗi n lần push bị chặn bởi cấp số nhân:

\[
1+2+4+8+\cdots<2n.
\]

Cộng với n lần ghi phần tử mới, tổng lượng công việc là **O(n)**. Chia cho n lần push, chi phí trung bình **khấu hao** là **O(1)** mỗi lần. Nếu bắt đầu với sức chứa 4 thay vì 1, chỉ khác hằng số.

**Khấu hao không phải kỳ vọng xác suất:** nó phân bổ tổng chi phí của cả một chuỗi thao tác; một lần push riêng lẻ vẫn có thể mất O(n) khi phải thay buffer. Nếu ứng dụng cần giới hạn thời gian cứng của từng thao tác, sự kiện cấp phát lại cần được xử lý riêng, chẳng hạn dùng một stack giới hạn cố định hoặc đặt trước đủ capacity.

### Vì sao tăng từng một ô có thể thành Θ(n²)?

Nếu mỗi lần đầy chỉ thêm một ô và phải sao chép toàn bộ dữ liệu cũ, n lần push có thể phải sao chép:

\[
1+2+\cdots+(n-1)=\frac{n(n-1)}{2}=\Theta(n^2).
\]

Do đó, chính sách tăng trưởng **hình học** giúp tránh việc phần lớn chi phí bị tiêu tốn vào sao chép.

### Dung lượng dự phòng và bộ nhớ đỉnh

Với mảng cố định, vùng cho C ô được dành sẵn ngay cả khi stack rỗng. Với mảng động, vùng cho capacity ô có thể lớn hơn số phần tử n để giúp push nhanh hơn. Sau một chuỗi chỉ thêm với chính sách tăng gấp đôi, capacity thường cùng bậc với n; nhưng **sau nhiều lần pop mà không thu nhỏ**, capacity có thể vẫn rất lớn dù n nhỏ. Vì vậy, nói bộ nhớ tại mọi thời điểm là O(n) theo size hiện tại sẽ sai trong trường hợp đó; mô tả chính xác hơn là **O(capacity)**.

Khi realloc phải cấp buffer mới và sao chép dữ liệu, tại một thời điểm có thể tồn tại cả buffer cũ và mới, làm **bộ nhớ đỉnh** cao hơn lượng bộ nhớ dành cho phần tử đang tồn tại.

### Tính cục bộ và vòng đời địa chỉ

Hai kiểu mảng đều lưu các ô liên tiếp, nên việc duyệt từ đáy tới đỉnh có thể tận dụng nhiều phần tử trên cùng một cache line. Stack thông thường chủ yếu thao tác ở một đầu nên cấu trúc đơn giản và có chi phí metadata thấp.

Với mảng động, **địa chỉ phần tử có thể thay đổi khi mở rộng**. Trong C, nếu realloc thành công, không được tiếp tục dùng con trỏ cũ trỏ tới vùng trước realloc, **ngay cả khi giá trị địa chỉ trông như không đổi**. Hãy lưu chỉ số rồi tính lại địa chỉ từ buffer hiện tại. Với mảng cố định, địa chỉ các ô ổn định khi đối tượng chứa mảng không bị di chuyển hoặc giải phóng.

## 9. Phân biệt stack dữ liệu với call stack

Hai thuật ngữ có cùng tên nhưng khác chức năng:

- **Stack cấu trúc dữ liệu:** một tập hợp phần tử được thao tác theo LIFO; tự biểu diễn bằng mảng hoặc danh sách liên kết.
- **Call stack:** vùng và cơ chế môi trường thực thi dùng quản lý các lời gọi hàm, địa chỉ trở về và một phần dữ liệu cục bộ.

Khai báo một FixedStack cục bộ trong C không biến đối tượng đó thành call stack; nó vẫn chỉ là **một đối tượng chứa dữ liệu LIFO**. Ngược lại, khi viết thuật toán đệ quy, các lời gọi hàm sử dụng cơ chế call stack, dù chương trình không tự tạo một biến kiểu stack.

Một stack dữ liệu hữu ích trong **DFS lặp**, **kiểm tra dấu ngoặc**, **chuyển đổi biểu thức**, **undo/redo** và việc mô phỏng những thao tác cần quay lui. Chuyển DFS đệ quy thành DFS lặp với stack tường minh có thể tránh giới hạn độ sâu gọi hàm, nhưng vẫn cần bộ nhớ lưu những đỉnh/trạng thái chưa xử lý.

## 10. Khi nào chọn mảng cố định, mảng động hay danh sách liên kết?

| Tiêu chí | Mảng cố định | Mảng động | Danh sách liên kết đơn ở đầu |
| --- | --- | --- | --- |
| Sức chứa | Giới hạn C rõ ràng | Tăng tới giới hạn tài nguyên | Phụ thuộc khả năng cấp nút |
| push/pop | O(1) nếu trong giới hạn | push O(1) khấu hao, pop O(1) nếu không thu nhỏ | O(1) ở head |
| Bộ nhớ dự phòng | Luôn dành C ô | Dành capacity ô, có thể dư | Mỗi nút có tham chiếu next và metadata cấp phát |
| Địa chỉ phần tử | Ổn định khi đối tượng không di chuyển | Có thể đổi khi tăng dung lượng | Nút có thể ổn định trong vòng đời nhưng bị phân tán |
| Tính cục bộ | Các ô liên tiếp | Các ô liên tiếp | Phụ thuộc vị trí cấp phát từng nút |
| Lỗi cần xử lý | Overflow khi đầy | Lỗi cấp phát/tràn kích thước | Lỗi cấp phát, liên kết và vòng đời nút |
| Độ phức tạp cài đặt | Thường đơn giản nhất | Cần logic tăng dung lượng | Cần quản lý các nút và con trỏ |

**Chọn mảng cố định** nếu cận trên được biết rõ, cần bộ nhớ dự trù trước và ứng dụng có thể từ chối phần tử vượt giới hạn. Ví dụ, bộ phân tích giao thức chỉ cho phép độ sâu lồng nhau tối đa 32.

**Chọn mảng động** nếu độ sâu khó biết trước, số lượng phần tử thay đổi mạnh và thao tác chủ đạo là push/pop/peek. Đây là giải pháp thường gọn cho duyệt thuật toán hoặc xử lý biểu thức.

**Cân nhắc danh sách liên kết** khi cần nút có vòng đời địa chỉ riêng hoặc không muốn di chuyển một buffer nguyên khối. Cái giá là con trỏ phụ, cấp phát nút và khả năng cục bộ bộ nhớ kém hơn.

### Ví dụ ứng dụng: kiểm tra dấu ngoặc

Để kiểm tra ngoặc tròn, vuông, nhọn trong chuỗi, đưa dấu mở lên stack; khi gặp dấu đóng thì pop và so khớp với dấu mở tương ứng:

~~~python
def valid_brackets(text):
    matching_open = {")": "(", "]": "[", "}": "{"}
    opening = set(matching_open.values())
    stack = []

    for ch in text:
        if ch in opening:
            stack.append(ch)
        elif ch in matching_open:
            if not stack or stack.pop() != matching_open[ch]:
                return False
    return not stack


print(valid_brackets("([]{})"))   # True
print(valid_brackets("([)]"))     # False
print(valid_brackets("(()"))      # False
~~~

Với chuỗi dài n, thuật toán đọc mỗi ký tự một lần, mỗi lần push/pop tại cuối stack có chi phí O(1) khấu hao hoặc O(1) nếu không mở rộng. Tổng thời gian **O(n)**; bộ nhớ phụ tối đa **O(n)** nếu gặp n dấu mở liên tiếp. Nếu stack cố định có capacity C, phải xử lý rõ trường hợp số dấu mở chưa ghép vượt C; âm thầm bỏ qua sẽ làm sai kiểm tra.

## 11. Lỗi triển khai thường gặp

| Sai sót | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Dùng buffer[size] trong peek | Đọc ô chưa thuộc stack hoặc vượt biên | Khi không rỗng, đỉnh là buffer[size - 1]. |
| Giảm size khi size = 0 | Underflow, nhất là khi dùng số không dấu | Kiểm tra rỗng trước khi giảm. |
| Ghi vào buffer[size] khi size = capacity | Tràn vùng nhớ | Stack cố định báo overflow; stack động phải mở rộng thành công. |
| Tăng size trước khi mở rộng và gặp lỗi | Metadata không khớp buffer | Chỉ tăng size sau khi đã ghi thành công. |
| Gán buffer = realloc(buffer, ...) | Có thể mất vùng cũ khi realloc lỗi | Dùng biến con trỏ tạm, kiểm tra rồi mới gán. |
| Tăng capacity thêm một ô mỗi lần | Nhiều lần chép, tổng có thể Θ(n²) | Tăng theo tỉ lệ và kiểm tra tràn số. |
| Dùng pop(0) với list Python có đỉnh ở cuối | Sai LIFO và có thể tốn O(n) | Thao tác thêm và lấy đều ở cuối. |
| Giữ con trỏ vào buffer động qua lần mở rộng | Con trỏ mất hiệu lực | Dùng chỉ số và tính lại từ buffer hiện tại. |
| Coi O(1) khấu hao là O(1) trường hợp xấu | Dự báo sai độ trễ của một lần push | Phân biệt worst-case và amortized. |
| Bỏ qua vòng đời đối tượng khi pop | Có thể giữ hoặc giải phóng tài nguyên sai | Tuân theo quy tắc sở hữu/giải phóng của kiểu phần tử. |

## 12. Bài tập tự kiểm tra

**Bài 1 — Theo dõi LIFO.** Stack rỗng thực hiện push(4), push(7), pop(), push(9), peek(), pop(). Hai lần pop trả giá trị gì, peek trả giá trị gì?

*Đáp án:* Pop đầu trả **7**; peek trả **9**; pop cuối trả **9**. Stack còn [4].

**Bài 2 — Theo dõi mảng cố định.** Stack có capacity 4. Thực hiện push(A), push(B), push(C), pop(), push(D), push(E). Size và đỉnh là gì? Có thể push(F) không?

*Đáp án:* Stack là [A, B, D, E], **size = 4**, đỉnh E. Push(F) phải báo đầy, không sửa các phần tử cũ.

**Bài 3 — Underflow.** Vì sao lệnh lấy buffer[--size] nguy hiểm khi size có kiểu size_t đang bằng 0?

*Đáp án:* Số không dấu cuộn vòng thành giá trị rất lớn; truy cập vượt mảng. Phải kiểm tra size > 0 trước.

**Bài 4 — Tăng dung lượng.** Stack động bắt đầu size = 0, capacity = 0; lần đầu cấp hai ô, những lần sau gấp đôi. Sau năm lần push, size/capacity bằng bao nhiêu? Lần nào tăng lên bốn và tám ô?

*Đáp án:* **size = 5, capacity = 8**. Push thứ ba tăng capacity từ 2 lên 4; push thứ năm tăng từ 4 lên 8.

**Bài 5 — Khấu hao.** Vì sao một lần push có thể mất O(n) nhưng n lần push chỉ tốn O(n) khi dung lượng gấp đôi?

*Gợi ý:* Tổng công việc sao chép ở các lần mở rộng bị chặn bởi cấp số nhân 1 + 2 + 4 + ...; cộng n lần ghi phần tử mới.

**Bài 6 — Chọn biểu diễn.** Thiết bị chỉ cho phép tối đa 32 mức lồng nhau và cần từ chối mức 33; nên chọn stack gì? Với DFS trên đồ thị có độ sâu khó đoán, nên cân nhắc gì?

*Gợi ý đáp án:* Stack mảng cố định 32 ô giúp kiểm soát giới hạn; DFS thường phù hợp mảng động nếu không biết trước độ sâu, nhưng phải xử lý khi thiếu bộ nhớ.

**Bài 7 — Địa chỉ phần tử.** Chương trình C giữ con trỏ tới buffer[2], sau đó push gây realloc thành công. Có được dùng lại con trỏ ấy không?

*Đáp án:* Không. Phải dùng buffer mới và chỉ số hợp lệ để tính lại địa chỉ.

**Bài 8 — Kiểm tra ngoặc.** Với văn bản **([{}])**, khi gặp ký tự ] thì dấu mở ở đỉnh cần đối chiếu là gì?

*Đáp án:* Là dấu **[**. Các cặp ngoặc nhọn bên trong đã được đóng; dấu ( vẫn ở phía dưới stack.

---

**Ghi nhớ:** **Stack** là hợp đồng **LIFO**; **mảng cố định** và **mảng động** chỉ là hai cách biểu diễn. Với quy ước lưu size, đỉnh là **buffer[size - 1]** khi không rỗng. Mảng cố định cần báo overflow khi đầy; mảng động có thể mở rộng, khiến push là **O(1) khấu hao** nhưng có trường hợp riêng lẻ **O(n)**. Dù chọn cách nào, phải giữ **0 ≤ size ≤ capacity**, kiểm tra underflow, xử lý lỗi cấp phát và quản lý vòng đời các tham chiếu đúng cách.
