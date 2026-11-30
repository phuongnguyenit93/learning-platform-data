# Giá trị, địa chỉ, con trỏ, tham chiếu và tính gián tiếp

Hai cấu trúc dữ liệu đều có thể chứa cùng một tập giá trị nhưng lại khác nhau rất nhiều về cách các giá trị được đặt trong bộ nhớ và cách chương trình đi tới chúng. Một **mảng** thường lưu phần tử liên tiếp để truy cập theo chỉ số; một **danh sách liên kết** nối các nút bằng con trỏ hoặc tham chiếu; một **cây** nối nút cha với nút con; một **đồ thị** lưu quan hệ giữa các đỉnh. Hiểu **giá trị, địa chỉ, con trỏ, tham chiếu và tính gián tiếp** giúp giải thích vì sao các thao tác trên những cấu trúc đó có chi phí khác nhau và vì sao một thao tác tưởng đơn giản có thể gây lỗi bộ nhớ.

Bài này thuộc chương **Bộ nhớ và biểu diễn** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, đồng thời xét bất biến, thao tác, độ phức tạp thời gian và bộ nhớ để lựa chọn cấu trúc phù hợp. Ví dụ dùng C để quan sát địa chỉ và con trỏ, C++ để phân biệt tham chiếu, và Python để hiểu các tên cùng trỏ tới một đối tượng. Các ngôn ngữ có mô hình bộ nhớ khác nhau; không nên tự động áp quy tắc của ngôn ngữ này sang ngôn ngữ khác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **giá trị của đối tượng**, **địa chỉ của đối tượng**, **giá trị con trỏ** và **đối tượng được con trỏ trỏ tới**.
2. Đọc được các biểu thức cơ bản `&x`, `p`, `*p`, `&p` trong C/C++; giải thích tính gián tiếp qua một hoặc nhiều cấp.
3. So sánh **con trỏ C/C++**, **tham chiếu C++** và **tham chiếu đối tượng trong Python** mà không nhầm chúng thành cùng một cơ chế.
4. Nhận diện alias, thay đổi tại chỗ, gán lại tham chiếu, vòng đời đối tượng, con trỏ treo và các bất biến an toàn bộ nhớ.
5. Liên hệ cách biểu diễn với thao tác và chi phí của mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap, đồ thị.
6. Giải thích sự khác nhau giữa độ phức tạp Big-O và hiệu năng bộ nhớ thực tế như tính cục bộ dữ liệu và số lần truy cập gián tiếp.

## 2. Từ giá trị tới địa chỉ: mô hình tối thiểu

### 2.1. Giá trị là gì?

**Giá trị** là nội dung mà một biểu thức hoặc một đối tượng biểu diễn tại một thời điểm. Trong C:

~~~c
int x = 42;
int y = x;

y = 99;
/* x vẫn là 42; y là 99. */
~~~

Ở đây `x` và `y` là hai đối tượng `int` riêng biệt, dù `y` ban đầu nhận bản sao của giá trị `x`. Gán `y = 99` không sửa `x`.

Cần phân biệt **giá trị** với **đối tượng lưu giá trị**. Đối tượng có danh tính trong chương trình, có thời gian tồn tại và, với đối tượng C thông thường có thể lấy địa chỉ, có một vị trí lưu trữ. Hai đối tượng có thể có giá trị bằng nhau nhưng vẫn là hai đối tượng khác nhau.

### 2.2. Địa chỉ là gì?

**Địa chỉ bộ nhớ** xác định nơi có thể truy cập một đối tượng trong mô hình bộ nhớ của chương trình. Trên hệ điều hành hiện đại, địa chỉ mà một tiến trình nhìn thấy thường là **địa chỉ ảo** do hệ điều hành và phần cứng ánh xạ; không nên diễn giải nó như số ô nhớ vật lý cố định.

Trong C, toán tử `&` lấy địa chỉ của đối tượng thích hợp:

~~~c
#include <stdio.h>

int main(void) {
    int x = 42;
    printf("Gia tri x: %d\n", x);
    printf("Dia chi x: %p\n", (void *)&x);
    return 0;
}
~~~

Kết quả địa chỉ thay đổi theo hệ thống, mỗi lần chạy và cách biên dịch. Biểu thức `&x` có kiểu `int *` — một giá trị con trỏ có thể trỏ tới `int`. Dạng in `%p` yêu cầu đối số `void *`, vì vậy ví dụ chuyển kiểu sang `(void *)`.

Minh họa dưới đây **chỉ là địa chỉ giả định**:

~~~text
Địa chỉ ảo         Nội dung đối tượng
0x1000             x: 42                 (kiểu int)
0x2000             p: 0x1000             (kiểu int *)

p chứa giá trị địa chỉ của x.
Bản thân biến p cũng chiếm chỗ ở địa chỉ 0x2000.

p  ───────────────>  x
[0x1000]              [42]
~~~

Sơ đồ chỉ biểu diễn quan hệ; nó **không** khẳng định `int` hay con trỏ có kích thước cố định, hay hai đối tượng nhất thiết được đặt ở những địa chỉ này.

### 2.3. Giá trị, vị trí và danh tính không tương đương

Ba câu hỏi khác nhau:

- **Giá trị:** `x` đang bằng bao nhiêu?
- **Vị trí:** `x` đang được lưu ở đâu trong mô hình bộ nhớ?
- **Danh tính:** `x` có phải cùng một đối tượng mà một tham chiếu/con trỏ khác đang nói tới không?

Trong cấu trúc dữ liệu, một **khóa định danh** như `student_id` không phải địa chỉ bộ nhớ. ID có thể được lưu trên đĩa, gửi qua mạng, dùng lại trong những lần chạy khác; còn địa chỉ thường chỉ có ý nghĩa trong một không gian địa chỉ và vòng đời phù hợp. Một đối tượng có thể được sao chép hoặc di chuyển sang vùng nhớ khác mà vẫn giữ nguyên ID nghiệp vụ.

## 3. Con trỏ trong C: giá trị chỉ tới một đối tượng

### 3.1. Khai báo, lấy địa chỉ và giải tham chiếu

**Con trỏ** là một giá trị có kiểu con trỏ, dùng để biểu diễn địa chỉ/đích trỏ thích hợp. Một biến kiểu con trỏ **cũng là đối tượng**, nên bản thân nó có thể có địa chỉ riêng.

~~~c
#include <assert.h>

int main(void) {
    int x = 42;
    int *p = &x;       /* p lưu địa chỉ của x */

    assert(*p == 42);  /* *p đọc đối tượng mà p trỏ tới */
    *p = 50;           /* ghi gián tiếp vào x */
    assert(x == 50);

    int **pp = &p;     /* pp trỏ tới biến con trỏ p */
    assert(**pp == 50);

    return 0;
}
~~~

Bốn biểu thức cần hiểu đúng:

| Biểu thức | Vai trò | Khi `int x = 42; int *p = &x;` |
| --- | --- | --- |
| `x` | Đọc giá trị đối tượng `x` | `42` |
| `&x` | Lấy địa chỉ đối tượng `x` | Giá trị kiểu `int *` |
| `p` | Đọc **giá trị của biến con trỏ** | Cùng địa chỉ với `&x` |
| `*p` | Truy cập **đối tượng tại đích trỏ** | Đọc/ghi đối tượng `x` |
| `&p` | Lấy địa chỉ **của chính biến p** | Giá trị kiểu `int **`, khác `&x` |

Dấu `*` có hai vai trò tùy vị trí: trong khai báo `int *p`, nó xác định `p` là con trỏ tới `int`; trong biểu thức `*p`, nó **giải tham chiếu** để truy cập đích trỏ. Toán tử `&` trong biểu thức `&x` là lấy địa chỉ; trong C++ còn có cú pháp `&` để khai báo tham chiếu (sẽ xét sau).

### 3.2. Vì sao gọi là “gián tiếp”?

Đọc trực tiếp `x` là nói tới đối tượng theo tên. Đọc `*p` là:

1. Lấy giá trị con trỏ `p`.
2. Dùng giá trị đó để xác định đối tượng đích.
3. Đọc hoặc ghi đối tượng đích.

Đây là **một cấp gián tiếp**. `int **pp` có thể chứa địa chỉ của một biến con trỏ; `**pp` là **hai cấp gián tiếp**.

~~~text
pp                 p                  x
[địa chỉ p]  ----> [địa chỉ x]  ---->  [50]

*pp là đối tượng p (giá trị: địa chỉ x).
**pp là đối tượng x (giá trị: 50).
~~~

Càng nhiều cấp gián tiếp, ta càng cần xác định rõ **ai sở hữu đối tượng, đích trỏ còn sống không, và đích trỏ có thay đổi được không**. Nhiều cấp không tự làm Big-O thành O(n), nhưng có thể làm việc truy cập khó dự đoán hơn ở mức bộ nhớ máy.

### 3.3. Sao chép con trỏ khác sao chép đối tượng

~~~c
#include <assert.h>

int main(void) {
    int a = 10;
    int b = a;      /* Sao chép giá trị int */
    int *p = &a;
    int *q = p;     /* Sao chép giá trị con trỏ, không sao chép a */

    b = 20;
    assert(a == 10);

    *q = 30;
    assert(a == 30);
    assert(*p == 30);

    int c = 40;
    q = &c;         /* Đổi đích của q; p vẫn trỏ tới a */
    *q = 50;
    assert(c == 50 && a == 30);

    return 0;
}
~~~

`p` và `q` lúc đầu là **hai biến con trỏ** khác nhau nhưng **cùng trỏ tới một đối tượng**. Hai cách truy cập cùng đối tượng này gọi là **alias** (bí danh). Việc `q = &c` thay đổi giá trị con trỏ `q`, không thay đổi bản thân `p` hoặc chuyển đối tượng `a`.

### 3.4. Con trỏ null và điều kiện giải tham chiếu hợp lệ

Con trỏ có thể mang **giá trị null**, biểu thị không trỏ tới đối tượng/hàm nào; trong C thường dùng `NULL`, trong C++ hiện đại dùng `nullptr`.

~~~c
#include <stddef.h>

int read_or_default(const int *p, int fallback) {
    if (p == NULL) {
        return fallback;
    }
    return *p;
}
~~~

**Không giải tham chiếu con trỏ null.** Trước khi dùng `*p`, cần bảo đảm `p` thực sự trỏ tới một đối tượng còn tồn tại, có kiểu và quyền truy cập phù hợp. Kiểm tra `p != NULL` là **cần nhưng chưa đủ**: con trỏ không null vẫn có thể bị treo, chưa khởi tạo, hoặc nằm ngoài phạm vi hợp lệ.

Một con trỏ chưa khởi tạo không phải “tự động trỏ tới null”:

~~~c
/* Ví dụ lỗi: KHÔNG thực thi. */
void invalid_example(void) {
    int *p;     /* Chưa khởi tạo, giá trị không xác định */
    *p = 5;     /* Hành vi không xác định (undefined behavior) */
}
~~~

## 4. Tham chiếu: cùng tên gọi nhưng khác ngữ nghĩa theo ngôn ngữ

### 4.1. Tham chiếu C++ là bí danh của đối tượng

Trong C++, khai báo `T&` tạo **lvalue reference**. Nó phải được khởi tạo với đối tượng phù hợp và sau đó biểu thức tên tham chiếu là một cách gọi khác tới đối tượng đó.

~~~cpp
#include <cassert>

int main() {
    int x = 10;
    int& ref = x;       // ref là bí danh của x.
    int* ptr = &x;      // ptr lưu địa chỉ của x.

    ref = 20;           // Ghi vào x.
    assert(x == 20);

    int y = 30;
    ref = y;            // GÁN GIÁ TRỊ 30 cho x; không đổi đích của ref.
    ptr = &y;           // Đổi đích của con trỏ ptr.

    assert(x == 30);
    assert(*ptr == 30);
    assert(&ref == &x);

    return 0;
}
~~~

Các điểm khác nhau quan trọng:

| Khía cạnh | Con trỏ C++ `T*` | Lvalue reference C++ `T&` |
| --- | --- | --- |
| Cách dùng | Thường cần `*p` hoặc `p->field` để vào đích | Dùng tên `ref` như một bí danh của đối tượng |
| Khởi tạo | Có thể đặt `nullptr` | Phải gắn với đích hợp lệ khi khởi tạo |
| Đổi đích | Có thể gán địa chỉ khác, trừ khi bản thân con trỏ là const | Không thể “gắn lại” sau khi khởi tạo |
| Giá trị null hợp lệ | Có | Không có tham chiếu null hợp lệ trong chương trình C++ đúng chuẩn |
| Cài đặt máy | Thường lưu địa chỉ ở đâu đó | Có thể dùng cơ chế địa chỉ bên dưới, nhưng ngôn ngữ **không yêu cầu** nó phải là một biến con trỏ riêng |

**Cần tránh:** viết `ref = y` rồi tưởng tham chiếu chuyển sang `y`. Đó là phép gán cho đối tượng `x` đang được tham chiếu.

C++ còn có **rvalue reference** `T&&`, phục vụ các ngữ nghĩa như di chuyển tài nguyên (move semantics); đây là một chủ đề khác với lvalue reference `T&` đang dùng để giải thích alias trong bài này.

### 4.2. Tham chiếu đối tượng trong Python: tên gắn với đối tượng

Python cho phép nhiều tên cùng tham chiếu tới một đối tượng. Gán tên khác cho một đối tượng có sẵn **không tự sao chép đối tượng**.

~~~python
a = [10, 20]
b = a              # Cùng tham chiếu tới một list.

b.append(30)
assert a == [10, 20, 30]
assert a is b      # Kiểm tra cùng một đối tượng.

b = [40, 50]       # b được gắn với một list khác.
assert a == [10, 20, 30]
assert b == [40, 50]
assert a is not b
~~~

Đây là **ngữ nghĩa gắn tên với đối tượng** của Python. Python không có cú pháp con trỏ kiểu C để người dùng tùy ý tính địa chỉ và giải tham chiếu. Hàm `id(obj)` trả về một định danh của đối tượng trong thời gian tồn tại của nó; **không được mặc định** rằng `id` luôn là địa chỉ bộ nhớ trong mọi triển khai Python.

Với đối tượng **bất biến** như `int` hay `str`, thao tác tưởng như “sửa” thường tạo/gắn tên sang giá trị đối tượng khác:

~~~python
x = 10
y = x

y += 1
assert x == 10
assert y == 11
~~~

Bài học ở đây không phải “Python truyền tất cả theo tham chiếu C++”. Trong Python, hàm nhận tham chiếu đối tượng qua tham số được gắn tên cục bộ: sửa **đối tượng có thể thay đổi** làm các tên cùng thấy thay đổi; gán lại tên tham số không gán lại tên ở nơi gọi.

~~~python
def mutate(items):
    items.append("B")    # Thay đổi đối tượng truyền vào.

def rebind(items):
    items = ["X"]        # Chỉ gắn lại tên cục bộ.
    return items

data = ["A"]
mutate(data)
assert data == ["A", "B"]

other = rebind(data)
assert data == ["A", "B"]
assert other == ["X"]
~~~

Trong Java, biến kiểu nguyên thủy như `int` giữ giá trị nguyên thủy, còn biến kiểu đối tượng giữ giá trị tham chiếu. **Đối số vẫn được truyền theo giá trị**: khi đối số là tham chiếu đối tượng, giá trị tham chiếu được sao chép vào tham số. Đây là lý do có thể sửa trường của đối tượng nhận được nhưng gán tham số sang đối tượng mới không thay biến ở hàm gọi.

### 4.3. Giá trị bằng nhau khác cùng đối tượng

- **Bằng nhau theo giá trị**: nội dung hoặc quan hệ so sánh được định nghĩa là bằng.
- **Cùng đối tượng**: hai tên/tham chiếu chỉ về cùng một thực thể.

Trong Python, `==` thường xét bằng nhau theo giá trị do kiểu định nghĩa, còn `is` xét danh tính đối tượng. Hai list có cùng phần tử có thể `==` nhưng không `is`:

~~~python
left = [1, 2]
right = [1, 2]

assert left == right
assert left is not right
~~~

Trong C/C++, việc so sánh hai giá trị hoặc hai con trỏ có quy tắc riêng; ví dụ, `p == q` so sánh giá trị con trỏ, không tự so sánh nội dung của `*p` và `*q`.

## 5. Tính gián tiếp xuất hiện trong cấu trúc dữ liệu như thế nào?

**Tính gián tiếp (indirection)** là việc tới dữ liệu thông qua một lớp trung gian: địa chỉ, con trỏ, tham chiếu, chỉ mục, ID hoặc bảng tra cứu. Các cơ chế này **không đồng nhất về ngữ nghĩa**. Một chỉ mục mảng là số nguyên, một ID có thể là chuỗi, còn con trỏ là giá trị kiểu địa chỉ; chúng đều có thể đóng vai trò “đường đi” tới dữ liệu.

### 5.1. Truy cập trực tiếp bằng chỉ số mảng

Các phần tử của một mảng C có kiểu phần tử cố định được bố trí liên tiếp. Với `int a[4]`, phép truy cập `a[i]` có ngữ nghĩa tương đương `*(a + i)` khi i nằm trong phạm vi hợp lệ:

~~~c
#include <assert.h>

int main(void) {
    int a[4] = {5, 10, 15, 20};

    assert(a[2] == 15);
    assert(*(a + 2) == 15);
    assert(&a[2] == a + 2);

    return 0;
}
~~~

Bộ xử lý có thể tính địa chỉ từ **địa chỉ phần tử đầu + chỉ số × kích thước phần tử**. Vì vậy truy cập phần tử thứ i là **O(1)** theo mô hình phân tích thao tác thông thường.

Không được dùng `a[4]` với mảng trên: chỉ số hợp lệ là 0 đến 3. C cho phép tạo con trỏ **một phần tử sau cuối mảng** trong một số phép tính/so sánh hợp lệ, nhưng **không** được giải tham chiếu nó như một phần tử thật.

Một chi tiết C quan trọng: tên mảng trong **nhiều biểu thức** chuyển thành con trỏ tới phần tử đầu, nhưng bản thân mảng **không phải biến con trỏ có thể gán lại**. Chẳng hạn, `sizeof a` cho kích thước toàn bộ mảng (tính bằng byte) ngay tại nơi `a` vẫn là mảng, không phải kích thước của một con trỏ.

### 5.2. Danh sách liên kết: đi theo con trỏ kế tiếp

Mỗi nút của danh sách liên kết giữ dữ liệu và liên kết đến nút khác:

~~~text
head
 |
 v
[10 | next] ───> [20 | next] ───> [30 | NULL]
~~~

Ví dụ C minh họa một danh sách **không cấp phát động** để tách riêng khái niệm liên kết khỏi `malloc`:

~~~c
#include <assert.h>
#include <stddef.h>

struct Node {
    int value;
    struct Node *next;
};

int main(void) {
    struct Node third = {30, NULL};
    struct Node second = {20, &third};
    struct Node first = {10, &second};
    struct Node *head = &first;

    int sum = 0;
    for (struct Node *current = head;
         current != NULL;
         current = current->next) {
        sum += current->value;
    }

    assert(sum == 60);
    return 0;
}
~~~

`current->value` là cách viết ngắn của `(*current).value`. Mỗi bước `current = current->next` là một lần theo liên kết. Muốn lấy nút ở vị trí thứ i, ta thường phải theo i liên kết từ `head`: **O(i)**, và **O(n)** trong trường hợp xấu nhất. Trong khi đó, nếu **đã có con trỏ tới nút cần chèn sau**, thay đổi các liên kết cần thiết có thể chỉ O(1).

Bất biến danh sách liên kết đơn không vòng thường gồm: `head` hoặc null hoặc trỏ tới nút hợp lệ; mọi `next` trỏ tới nút hợp lệ còn sống hoặc null; không có vòng nếu cấu trúc yêu cầu kết thúc tại null. Nếu những điều kiện này bị phá vỡ, phép duyệt có thể đi sai, lặp vô hạn hoặc chạm vùng nhớ không hợp lệ.

### 5.3. Tính gián tiếp không nhất thiết dùng con trỏ

Một danh sách liên kết còn có thể lưu bằng **mảng nút và chỉ số**:

~~~text
index  value  next_index
  0     10        2
  1     30       -1
  2     20        1

head_index = 0
Đường duyệt: 0 -> 2 -> 1 -> -1
~~~

Ở đây `next_index` không phải con trỏ máy; đó là **chỉ số** được diễn giải theo một bảng nút nhất định. Cách làm này có thể hữu ích khi lưu dữ liệu tuần tự, truyền qua mạng hoặc muốn tránh các địa chỉ không còn ý nghĩa sau khi tải lại. Tuy nhiên, mỗi lần truy cập vẫn phải theo một liên kết logic để tới nút tiếp theo.

Tương tự, **bảng băm** dùng hàm băm và vị trí ô/bucket để dẫn tới bản ghi; **đồ thị** có thể lưu ID đỉnh trong danh sách kề thay vì giữ con trỏ tới đối tượng đỉnh. Khái niệm “gián tiếp” rộng hơn cú pháp `*` trong C.

## 6. Vòng đời đối tượng và vùng lưu trữ

### 6.1. Cấp phát tự động và cấp phát động

Một biến cục bộ C thông thường có **thời gian lưu trữ tự động**: đối tượng tồn tại trong phạm vi thực thi liên quan đến khối lệnh. Máy thường hiện thực các đối tượng này trên **ngăn xếp lời gọi** (call stack), nhưng tiêu chuẩn ngôn ngữ không buộc mọi biến cục bộ phải đặt ở một vùng phần cứng gọi là stack.

`malloc` cấp phát một khối lưu trữ **động** và trả con trỏ trỏ tới vùng nhớ đó hoặc `NULL` khi thất bại:

~~~c
#include <assert.h>
#include <stdlib.h>

int main(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) {
        return 1;
    }

    *p = 123;
    assert(*p == 123);

    free(p);    /* Kết thúc vòng đời vùng lưu trữ động. */
    p = NULL;   /* Tránh vô tình dùng lại qua chính p. */

    return 0;
}
~~~

`malloc(sizeof *p)` dùng kích thước của kiểu mà `p` trỏ tới; cách viết này giảm nguy cơ nhầm kích thước khi đổi kiểu của `p`. Bộ nhớ từ `malloc` **chưa được khởi tạo theo giá trị mong muốn**, nên ví dụ gán `*p = 123` trước khi đọc.

**Stack và heap ở đây là các khái niệm về quản lý vùng lưu trữ**, không nên nhầm với hai cấu trúc dữ liệu cũng có tên **stack (LIFO)** và **heap nhị phân (hàng đợi ưu tiên)**:

| Thuật ngữ | Ý nghĩa trong bài toán cấu trúc dữ liệu | Ý nghĩa về lưu trữ |
| --- | --- | --- |
| **Stack** | Cấu trúc thao tác theo LIFO: push/pop | “Call stack” thường giữ thông tin lời gọi, biến cục bộ và trạng thái hàm |
| **Heap** | Cấu trúc thỏa bất biến ưu tiên cha–con | “Heap memory” thường chỉ vùng cấp phát động qua bộ cấp phát |

Heap nhị phân có thể được lưu gọn trong một mảng; mảng đó có thể là đối tượng cấp phát động. Tên gọi trùng nhau **không** có nghĩa cấu trúc heap nhị phân được tạo trực tiếp bởi thuật toán cấp phát heap memory.

### 6.2. Con trỏ treo, dùng sau khi giải phóng và rò rỉ

**Con trỏ treo (dangling pointer)** là con trỏ đã từng nhắm tới một đối tượng nhưng vòng đời đối tượng đó đã kết thúc. Việc đích trỏ hết sống không tự động làm mọi con trỏ đang trỏ tới nó thành null.

~~~c
/* Ví dụ sai: KHÔNG thực thi. */
#include <stdlib.h>

void wrong(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) return;

    int *alias = p;
    free(p);

    /* *alias = 7; */  /* Dùng sau free: undefined behavior. */
    /* free(alias); */ /* Giải phóng lần hai cùng vùng: sai. */
}
~~~

Gán `p = NULL` sau `free(p)` chỉ ngăn dùng nhầm **qua p**; nó **không sửa được** `alias` đã sao chép trước đó. Một tình huống khác là trả về địa chỉ biến cục bộ đã hết vòng đời:

~~~c
/* Ví dụ sai: KHÔNG thực thi. */
int *bad_address(void) {
    int local = 5;
    return &local;   /* Con trỏ tới local sẽ bị treo khi hàm kết thúc. */
}
~~~

Với đối tượng cấp phát động, quên `free` khi không còn cách dùng hay thu hồi vùng đó có thể gây **rò rỉ bộ nhớ**. Trong ngôn ngữ có **garbage collector**, chương trình thường không cần gọi `free` cho từng đối tượng, nhưng việc giữ tham chiếu không cần thiết vẫn có thể khiến dữ liệu tiếp tục chiếm bộ nhớ.

Trong C++ hiện đại, ưu tiên cơ chế quản lý vòng đời tự động như `std::vector`, `std::string`, `std::unique_ptr` và RAII (gắn thu hồi tài nguyên với vòng đời đối tượng quản lý):

~~~cpp
#include <cassert>
#include <memory>

struct Node {
    int value;
};

int main() {
    auto node = std::make_unique<Node>();
    node->value = 42;
    assert(node->value == 42);
    // Khi node hết vòng đời, vùng nhớ do unique_ptr sở hữu được thu hồi.
}
~~~

Ví dụ trên chỉ minh họa một chủ sở hữu duy nhất. Nếu cần nhiều đối tượng cùng sở hữu, phải chọn cơ chế phù hợp và cân nhắc chu trình sở hữu, chứ không chỉ sao chép con trỏ thô.

### 6.3. Di chuyển đối tượng và làm mất hiệu lực con trỏ

Không phải con trỏ từng hợp lệ sẽ luôn hợp lệ nếu cấu trúc chứa dữ liệu thay đổi. Ví dụ, `std::vector` có thể **cấp phát lại** khi tăng dung lượng, làm mất hiệu lực các con trỏ, tham chiếu và iterator tới phần tử cũ:

~~~cpp
#include <vector>

int main() {
    std::vector<int> values = {1, 2, 3};
    int* first = &values[0];

    values.push_back(4);
    // Sau push_back, không được mặc định first còn hợp lệ:
    // vector có thể đã cấp phát lại vùng chứa.
    // Không dùng *first nếu chưa bảo đảm điều kiện hiệu lực.
}
~~~

Đây là ví dụ về **bất biến của cấu trúc chứa** ảnh hưởng tới **vòng đời của cách truy cập gián tiếp**. Các cấu trúc khác có quy tắc mất hiệu lực con trỏ/iterator khác nhau; phải đọc hợp đồng của chính cấu trúc đó. Ví dụ, chỉ số vị trí sau khi chèn đầu danh sách vẫn có thể hợp lệ về mặt phạm vi nhưng lại biểu thị phần tử khác trước.

## 7. Sao chép nông, sao chép sâu và thay đổi qua alias

Khi một đối tượng chứa **tham chiếu tới các đối tượng khác**, việc sao chép cấu trúc bên ngoài không nhất thiết sao chép mọi đối tượng ở bên trong.

~~~python
import copy

original = [[1, 2], [3, 4]]
shallow = original.copy()       # List ngoài mới, list con được chia sẻ.
deep = copy.deepcopy(original)  # Sao chép đệ quy các đối tượng phù hợp.

shallow[0].append(99)

assert original[0] == [1, 2, 99]
assert deep[0] == [1, 2]
assert shallow is not original
assert shallow[0] is original[0]
~~~

- **Sao chép nông (shallow copy)**: tạo cấu trúc bao ngoài mới, nhưng có thể giữ các tham chiếu tới cùng đối tượng thành phần.
- **Sao chép sâu (deep copy)**: cố gắng tạo các bản sao cho những đối tượng được tham chiếu theo quy tắc của thao tác sao chép sâu; thường tốn thời gian và bộ nhớ hơn, đồng thời cần xử lý quan hệ chia sẻ và chu trình.
- **Chia sẻ có chủ đích**: đôi khi cần nhiều cấu trúc cùng trỏ tới một bản ghi duy nhất để tránh sao chép; khi đó cần quy tắc thay đổi an toàn.

Ví dụ, map `id -> record` và mảng `display_order` chứa ID có thể tham chiếu tới một bản ghi chung. Không cần sao chép toàn bộ bản ghi vào mọi chỗ, nhưng khi xóa ID phải cập nhật cả map lẫn cấu trúc lưu thứ tự.

Trong C, sao chép một `struct` chứa trường con trỏ **sao chép giá trị con trỏ đó**; nó không tự cấp phát bản sao cho vùng nhớ mà trường con trỏ đang trỏ tới. Điều này đặc biệt quan trọng khi thiết kế “ai có quyền `free`?” cho các nút dữ liệu.

## 8. Biểu diễn dữ liệu ảnh hưởng tới thời gian và bộ nhớ

### 8.1. Số bước thuật toán không phải toàn bộ chi phí

Xét việc đọc 1 triệu phần tử:

- Với mảng liên tiếp, trình duyệt có thể đọc lần lượt những vùng bộ nhớ gần nhau. CPU thường tận dụng **cache line** và cơ chế đọc trước (prefetch).
- Với danh sách liên kết, nút tiếp theo có thể nằm ở vị trí rất xa; chương trình thường phải đọc `next` mới biết địa chỉ cần đọc tiếp. Đó là **pointer chasing** — theo chuỗi con trỏ phụ thuộc nhau.
- Với cây hoặc đồ thị, lần theo các cạnh có thể gây nhiều truy cập bộ nhớ không liên tiếp tùy cách tổ chức nút và dữ liệu.

Cả duyệt mảng và duyệt danh sách n phần tử đều có thể là **O(n)**, nhưng thời gian chạy thực tế khác nhau đáng kể do tính cục bộ dữ liệu, số lần chờ bộ nhớ, chi phí cấp phát và kích thước metadata.

**Không có quy tắc tuyệt đối** rằng mọi phép truy cập gián tiếp đều chậm hơn truy cập trực tiếp; JIT, trình biên dịch tối ưu, kích thước dữ liệu, bộ đệm và cách bố trí cụ thể có thể làm kết quả thay đổi. Big-O mô tả sự tăng trưởng theo kích thước đầu vào dưới giả định mô hình chi phí, không phải số nano giây cho một phép truy cập.

### 8.2. Mỗi liên kết đều có chi phí

Giả sử một nút danh sách liên kết đơn chứa một số nguyên và một con trỏ:

~~~c
struct Node {
    int value;
    struct Node *next;
};
~~~

Dấu `sizeof(struct Node)` cho tổng số byte của cấu trúc trên **môi trường biên dịch cụ thể**, có thể gồm byte đệm (padding) để đáp ứng căn chỉnh (alignment). Không nên luôn tính `sizeof(Node) = sizeof(int) + sizeof(pointer)` vì padding có thể khiến kích thước thực lớn hơn. Nếu mỗi nút được cấp phát riêng, còn phải tính overhead của bộ cấp phát.

Một **mảng các số nguyên** tránh phải lưu con trỏ `next` cho từng phần tử. Một **mảng con trỏ tới đối tượng**, ngược lại, lưu các giá trị con trỏ liên tiếp nhưng **đối tượng đích** có thể nằm phân tán; cần phân biệt “con trỏ nằm liên tiếp” với “dữ liệu đích nằm liên tiếp”.

### 8.3. Bảng đối chiếu với các cấu trúc dữ liệu

| Cấu trúc | Biểu diễn/gián tiếp thường gặp | Hệ quả quan trọng |
| --- | --- | --- |
| **Mảng** | Phần tử đồng kiểu liên tiếp; truy cập bằng chỉ số/offset | Lấy `a[i]` O(1); chèn đầu/giữa thường phải dịch phần tử O(n) |
| **Danh sách liên kết** | Mỗi nút giữ con trỏ/tham chiếu tới nút kế | Duyệt đến nút thứ i O(i); chèn tại chỗ đã có nút có thể O(1); thêm chi phí liên kết |
| **Stack** | Mảng động hoặc các nút liên kết | Push/pop đầu thích hợp O(1) hoặc O(1) khấu hao; LIFO là bất biến về thứ tự |
| **Queue** | Mảng vòng hoặc deque, đôi khi danh sách liên kết | Thêm cuối/lấy đầu thường O(1) với biểu diễn phù hợp; FIFO là bất biến |
| **Bảng băm** | Mảng ô/bucket; có thể có con trỏ tới nút hoặc lưu bản ghi trong ô | Tra khóa O(1) kỳ vọng, nhưng va chạm, mở rộng và cách bố trí ảnh hưởng độ trễ và bộ nhớ |
| **Cây tìm kiếm** | Nút giữ liên kết trái/phải hoặc chỉ số con | Thao tác O(h), với h là chiều cao cây; nếu cân bằng, h = O(log n) |
| **Heap nhị phân** | Thường là mảng, con ở chỉ số `2i+1` và `2i+2` | Không nhất thiết cần con trỏ cha–con; peek O(1), thêm/lấy cực trị O(log n) |
| **Đồ thị** | Danh sách kề chứa ID/chỉ số/tham chiếu, hoặc ma trận kề | Danh sách kề O(V+E) bộ nhớ; ma trận kề O(V²); duyệt phụ thuộc đỉnh và cạnh |

Ký hiệu: `n` là số phần tử, `h` là chiều cao cây, `V` là số đỉnh, `E` là số cạnh. Chi phí trên áp dụng cho cách cài đặt điển hình với điều kiện đã nêu, không phải thuộc tính bất biến của mọi thư viện.

### 8.4. Khi không cần con trỏ dù đang biểu diễn quan hệ

**Heap nhị phân** là ví dụ tốt: các nút cha–con có quan hệ logic, nhưng biểu diễn mảng cho phép tính chỉ số con:

~~~text
Chỉ số:          0    1    2    3    4    5
Giá trị min-heap: 2    5    8    9    7   10

Cha i       -> con trái 2i + 1, con phải 2i + 2
Con tại i>0 -> cha (i - 1) // 2
~~~

Không cần lưu một con trỏ `left` và một con trỏ `right` cho mỗi nút. Bất biến heap là **giá trị ưu tiên của cha ≤ giá trị ưu tiên của từng con**, còn cách biểu diễn bằng mảng là lựa chọn cài đặt giúp giảm metadata và cải thiện tính cục bộ.

**Cây tìm kiếm** thì khác: nếu cần chèn/xóa nút với cấu trúc nhánh linh hoạt, các liên kết nút hoặc chỉ mục nút phù hợp hơn mảng heap với công thức vị trí cứng nhắc. Chọn biểu diễn dựa trên thao tác, không dựa đơn thuần vào việc dữ liệu “hình cây”.

## 9. Gọi hàm: truyền giá trị, sửa đích và gán lại

### 9.1. C luôn truyền đối số theo giá trị

Trong C, ngay cả khi tham số là con trỏ, hàm vẫn nhận **bản sao của giá trị con trỏ**:

~~~c
#include <assert.h>

void increment_copy(int n) {
    n = n + 1;        /* Chỉ đổi tham số cục bộ. */
}

void increment_target(int *p) {
    if (p != NULL) {
        *p = *p + 1;  /* Sửa đối tượng mà p trỏ tới. */
    }
}

void rebind_local(int *p, int *other) {
    p = other;        /* Chỉ đổi bản sao con trỏ cục bộ. */
    (void)p;
}

int main(void) {
    int x = 10, y = 100;
    int *ptr = &x;

    increment_copy(x);
    assert(x == 10);

    increment_target(ptr);
    assert(x == 11);

    rebind_local(ptr, &y);
    assert(ptr == &x);   /* Biến ptr ở hàm gọi không đổi. */

    return 0;
}
~~~

Muốn hàm C thay đổi **chính biến con trỏ ở hàm gọi**, có thể truyền địa chỉ của con trỏ, tức `T **`, hoặc thiết kế hàm trả về con trỏ mới. Đây là lý do cần hiểu rõ `p`, `*p`, `&p` trước khi viết những hàm xây dựng danh sách liên kết.

### 9.2. C++ có tham số tham chiếu

~~~cpp
#include <cassert>

void increment(int& value) {
    ++value;
}

int main() {
    int x = 10;
    increment(x);
    assert(x == 11);
}
~~~

Trong C++, `int& value` là tham chiếu tới đối tượng tại nơi gọi. Với tham số chỉ đọc, `const T&` thường tránh sao chép một đối tượng lớn trong khi vẫn ngăn sửa nó thông qua tham chiếu đó; lựa chọn thích hợp còn tùy loại `T`, vòng đời và chi phí sao chép.

Không nên suy ra `const T&` đảm bảo **toàn bộ** đối tượng không thể thay đổi ở nơi khác: một alias không const khác vẫn có thể thay đổi đối tượng vốn không phải const. Đây là vấn đề về **chia sẻ và quyền thay đổi**, không chỉ về cú pháp tham số.

## 10. Những bất biến cần bảo vệ khi dùng tính gián tiếp

Một cấu trúc có liên kết hoạt động đúng khi những quy tắc liên quan tới đối tượng đích luôn được giữ:

1. **Hợp lệ:** mọi con trỏ cần giải tham chiếu đều trỏ tới đối tượng còn sống, nằm trong phạm vi được phép truy cập.
2. **Kiểu và quyền truy cập:** việc đọc/ghi phù hợp kiểu đối tượng và ràng buộc `const`/quyền thay đổi của ngôn ngữ.
3. **Quyền sở hữu:** biết ai chịu trách nhiệm giải phóng vùng nhớ động và ai chỉ mượn tham chiếu.
4. **Đồng bộ alias:** nếu nhiều cấu trúc cùng nói tới một đối tượng, thay đổi/xóa không để lại liên kết hoặc chỉ mục không hợp lệ.
5. **Hình dạng cấu trúc:** danh sách không vòng phải kết thúc ở null; cây phải duy trì quan hệ cha–con và bất biến tìm kiếm/cân bằng; heap giữ điều kiện ưu tiên; đồ thị lưu cạnh đúng hướng.
6. **Hiệu lực khi thay đổi kích thước:** chèn/xóa hoặc cấp phát lại có thể làm con trỏ, tham chiếu, iterator và chỉ số cũ mất hiệu lực hoặc đổi ý nghĩa.
7. **Không truy cập ngoài biên:** mảng có n phần tử chỉ cho phép truy cập các chỉ số hợp lệ, kể cả khi một phép tính con trỏ tạo ra giá trị ngoài vùng mong muốn.
8. **Khóa và ID không phải địa chỉ:** nếu dữ liệu cần được lưu bền hoặc truyền qua tiến trình khác, biểu diễn liên kết bằng ID/offset có định nghĩa rõ; không ghi nguyên địa chỉ của tiến trình rồi kỳ vọng lần chạy sau dùng lại.

Bất biến không chỉ là công thức trên giấy; nó là những điều kiện phải đúng **trước và sau mỗi thao tác** thêm, xóa, nối, cập nhật hoặc di chuyển dữ liệu.

## 11. Lỗi tư duy phổ biến và cách sửa

**“Con trỏ là đối tượng mà nó trỏ tới.”** Không đúng. Con trỏ có **giá trị riêng** (thường biểu diễn đích trỏ), còn đối tượng đích có **giá trị riêng**. `p = &y` đổi đích con trỏ; `*p = 7` ghi vào đích.

**“Địa chỉ là ID ổn định của dữ liệu.”** Địa chỉ có ý nghĩa trong môi trường/vòng đời nhất định, có thể thay đổi khi cấp phát lại. Với bản ghi nghiệp vụ, dùng khóa định danh phù hợp.

**“Hai con trỏ bằng nhau thì có hai bản sao dữ liệu.”** Hai giá trị con trỏ có thể cùng trỏ đến **một** đối tượng; sửa qua một alias làm đối tượng chung thay đổi.

**“Sao chép một biến luôn sao chép toàn bộ dữ liệu lồng bên dưới.”** Trong C, sao chép struct chứa con trỏ không sao chép vùng nhớ được trỏ tới. Trong Python, gán tên không sao chép đối tượng; shallow copy vẫn có thể chia sẻ đối tượng con.

**“Tham chiếu trong Python chính là tham chiếu C++.”** Python gắn tên với đối tượng và cho phép gắn lại tên; lvalue reference C++ là bí danh đã được khởi tạo và không thể gắn lại. C và Java cũng có quy tắc truyền đối số riêng.

**“Con trỏ không null chắc chắn an toàn.”** Một con trỏ không null vẫn có thể treo, chưa khởi tạo, trỏ sai phạm vi hoặc không đáp ứng điều kiện truy cập.

**“Giải phóng qua p làm mọi alias tự đổi thành null.”** Không. Các bản sao con trỏ khác không tự nhận biết vùng nhớ đã hết vòng đời.

**“Mọi truy cập O(1) đều nhanh như nhau.”** Truy cập chỉ số mảng và tra khóa bảng băm có thể đều O(1) theo điều kiện phù hợp, nhưng số phép tra cứu, va chạm, tính cục bộ và cấp phát khiến chi phí thực tế khác nhau.

## 12. Bài tập vận dụng có hướng dẫn

### Bài 1. Phân biệt `p`, `*p`, `&p`

Cho mã C:

~~~c
int a = 5;
int b = 8;
int *p = &a;
int *q = p;
*q = 10;
p = &b;
*p = 12;
~~~

Hãy trả lời: giá trị cuối của `a`, `b`, `*p`, `*q` là bao nhiêu? `&p` trỏ tới đối tượng nào?

**Gợi ý tự kiểm tra:** `q` giữ địa chỉ của `a` khi được gán từ `p`; việc gán lại `p` không gán lại `q`. **Đáp án:** `a = 10`, `b = 12`, `*p = 12`, `*q = 10`; `&p` là địa chỉ của chính biến con trỏ `p`.

### Bài 2. Đoán kết quả alias trong Python

~~~python
numbers = [1]
first = numbers
second = numbers.copy()

first.append(2)
second.append(3)
~~~

Hãy nêu `numbers`, `first`, `second` cuối cùng và xác định cặp nào là cùng đối tượng.

**Đáp án:** `numbers == [1, 2]`, `first == [1, 2]`, `second == [1, 3]`; `first is numbers` là `True`, `second is numbers` là `False`.

### Bài 3. Chọn biểu diễn cho danh sách công việc

Có n công việc; thao tác thường gặp là (a) đọc công việc thứ i, (b) tìm công việc theo ID, (c) lấy việc đến sớm nhất, (d) lấy việc ưu tiên cao nhất. Có nên dùng một danh sách liên kết đơn cho tất cả không?

**Gợi ý:** không có một biểu diễn tối ưu đồng thời cho cả bốn thao tác. Mảng thuận cho truy cập chỉ số; map cho tra ID; queue giữ FIFO; heap phục vụ ưu tiên. Nếu kết hợp, nêu rõ thao tác hủy hoặc cập nhật công việc sẽ đồng bộ các cấu trúc như thế nào.

### Bài 4. Vì sao heap có quan hệ cha–con mà không cần con trỏ?

Xét heap nhị phân lưu trong mảng `[2, 5, 8, 9, 7, 10]`. Nút ở chỉ số 1 có những con nào? Vì sao không cần trường `left` và `right`?

**Đáp án:** con trái có chỉ số `2 × 1 + 1 = 3` (giá trị 9), con phải có chỉ số `2 × 1 + 2 = 4` (giá trị 7). Vị trí con xác định được bằng công thức, nên quan hệ có thể được diễn giải bằng **chỉ số**, tránh hai trường con trỏ cho mỗi nút.

### Bài 5. Đọc lỗi vòng đời trước khi chạy

~~~c
/* Mã sai để phân tích, không thực thi. */
int *p = malloc(sizeof *p);
if (p != NULL) {
    int *q = p;
    *p = 3;
    free(p);
    /* printf("%d", *q); */
}
~~~

Dòng bị chú thích có an toàn nếu `q != NULL` không? Nêu phương án sửa về mặt thiết kế.

**Đáp án:** không. Sau `free(p)`, `q` là alias bị treo; điều kiện `q != NULL` không chứng minh đích trỏ còn sống. Chỉ đọc `*q` trước khi giải phóng, hoặc xác định một chủ sở hữu chịu trách nhiệm giữ vùng nhớ còn sống cho tới khi mọi người dùng đã xong; tránh các alias dùng vượt vòng đời.

### Bài 6. Đánh đổi giữa liên kết và tính cục bộ

Hai cách lưu n nút:
- (A) mảng chứa n bản ghi liên tiếp;
- (B) n nút liên kết, mỗi nút được cấp phát riêng, giữ `next`.

Nếu cả hai đều duyệt hết n nút trong O(n), vì sao A có thể nhanh hơn? Trong tình huống nào B vẫn có ưu điểm?

**Gợi ý:** A thường tận dụng cache và không cần đọc `next` để biết vị trí tiếp; B có thể chèn/xóa tại vị trí **đã có tham chiếu tới nút thích hợp** bằng cách đổi liên kết, không cần dịch toàn bộ phần tử của mảng.

## 13. Tổng kết

**Giá trị** trả lời “dữ liệu là gì”; **địa chỉ** trả lời “đối tượng nằm ở đâu trong mô hình bộ nhớ”; **con trỏ** giữ thông tin về đích trỏ; **tham chiếu** cho phép truy cập đối tượng qua một tên/cơ chế khác tùy ngôn ngữ; **tính gián tiếp** là đi tới dữ liệu thông qua con trỏ, tham chiếu, chỉ mục hoặc ID.

Khi đọc hoặc thiết kế cấu trúc dữ liệu, hãy hỏi đồng thời ba nhóm câu hỏi:

1. **Biểu diễn:** dữ liệu nằm liên tiếp, nối bằng liên kết, hay truy cập qua bảng chỉ mục/khóa?
2. **Đúng đắn:** mỗi liên kết trỏ tới đâu, đích còn sống không, ai sở hữu và điều kiện nào phải giữ sau cập nhật?
3. **Hiệu năng:** thao tác cần bao nhiêu bước theo Big-O, cần thêm bao nhiêu bộ nhớ và các bước có phải liên tiếp trong cache hay phải theo nhiều lần gián tiếp?

Cùng một tập dữ liệu có thể chọn nhiều biểu diễn khác nhau. Sự lựa chọn tốt là biểu diễn hỗ trợ đúng thao tác chủ đạo, bảo vệ được bất biến và có chi phí thời gian/bộ nhớ phù hợp với bài toán.
