# Heap, cấp phát động và thời gian sống vượt khỏi lời gọi hàm

Một hàm tạo ra danh sách học viên rồi trả danh sách đó cho hàm gọi. Sau khi hàm tạo kết thúc, **danh sách có còn tồn tại không?** Nếu có, nó đang được lưu ở đâu, ai chịu trách nhiệm giải phóng bộ nhớ, và điều gì xảy ra khi nhiều nơi cùng tham chiếu danh sách? Câu hỏi tưởng đơn giản này dẫn tới ba chủ đề cốt lõi: **cấp phát động**, **vùng nhớ heap** và **thời gian sống của đối tượng**.

Trong C, trả về con trỏ tới một biến cục bộ tự động có thể khiến chương trình đọc vùng nhớ đã hết thời gian sống; nhưng trả về con trỏ tới bộ nhớ được `malloc` thành công có thể hợp lệ nếu bên gọi chịu trách nhiệm `free`. Trong Python, một hàm có thể trả về `list` hoặc tạo **closure** giữ trạng thái sau khi lời gọi kết thúc. Trong C++ và Rust, các cơ chế RAII và ownership giúp mô tả rõ ai quản lý tài nguyên. Sự khác biệt không phải chỉ là “ngôn ngữ nào dùng heap”, mà là **ngôn ngữ, runtime và chương trình xác định vòng đời dữ liệu như thế nào**.

Bài học thuộc chương **Chương trình và bộ nhớ** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung kết nối biểu diễn thông tin, tư duy thuật toán, cấu trúc dữ liệu, độ phức tạp và tính đúng với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các ứng dụng thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **stack gọi hàm**, **vùng cấp phát động (heap)**, **vùng lưu trữ tĩnh** và những đối tượng có thời gian sống khác nhau.
2. Giải thích vì sao **phạm vi nhìn thấy của tên** (*scope*) không đồng nghĩa **thời gian sống của đối tượng** (*lifetime*).
3. Xác định khi nào dữ liệu **có thể tồn tại sau khi hàm tạo ra nó trả về** và điều kiện để tiếp tục truy cập dữ liệu an toàn.
4. Đọc sơ đồ tham chiếu/con trỏ, nhận biết **owner**, **alias**, **reachable**, **dangling reference** và **memory leak**.
5. Viết mã C với `malloc`/`calloc`/`realloc`/`free` có kiểm tra lỗi và tránh trả con trỏ tới đối tượng đã hết thời gian sống.
6. So sánh quản lý bộ nhớ thủ công, **RAII**, smart pointer, ownership/borrowing, đếm tham chiếu và garbage collection.
7. Giải thích closure, đối tượng được trả về, đối tượng lưu trong container và tác dụng của nhiều tham chiếu.
8. Phân tích chi phí cấp phát, giải phóng, cache, phân mảnh, giới hạn bộ nhớ và ảnh hưởng tới hiệu năng/độ ổn định.
9. Nhận diện các lỗi **use-after-free**, **double-free**, **memory leak**, **dangling pointer**, **out-of-memory** và giữ tài nguyên quá lâu.
10. Lựa chọn chiến lược vòng đời phù hợp cho dữ liệu trong một hàm, cache ứng dụng, yêu cầu mạng hay dịch vụ chạy dài.

## 1. Trước hết: “heap” là hai khái niệm khác nhau

Từ *heap* được dùng trong ít nhất hai ngữ cảnh của khoa học máy tính:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Memory heap** / vùng cấp phát động | Khu vực/cơ chế quản lý bộ nhớ được cấp phát theo nhu cầu, với vòng đời không nhất thiết gắn với một lời gọi hàm | `malloc` trong C, đối tượng do runtime quản lý |
| **Binary heap** / cấu trúc dữ liệu heap | Cây nhị phân gần hoàn chỉnh được biểu diễn thường bằng mảng, thỏa quan hệ thứ tự ưu tiên cha–con | `heapq`, priority queue |

Hai khái niệm **không tương đương**. Một **binary heap** có thể được lưu trong một mảng đặt trên stack, trong vùng tĩnh hoặc vùng cấp phát động; ngược lại một khối bộ nhớ lấy từ **memory heap** không tự có tính chất của priority queue.

Trong phần còn lại, **heap** chủ yếu mang nghĩa *memory heap* — vùng hoặc cơ chế **cấp phát động**.

## 2. Cần một mô hình bộ nhớ, nhưng không được xem nó là sơ đồ vật lý bắt buộc

Một tiến trình thường có nhiều loại lưu trữ. Sơ đồ dưới đây là **mô hình giáo dục** cho một tiến trình điển hình, không phải bản đồ địa chỉ chuẩn cho mọi hệ điều hành hoặc mọi runtime.

~~~mermaid
flowchart TB
    P["Tiến trình"] --> C["Mã lệnh / vùng thực thi"]
    P --> S["Dữ liệu tĩnh: global, static"]
    P --> H["Bộ cấp phát động: heap/allocator"]
    P --> T["Call stack: frame của lời gọi"]
    P --> O["Ánh xạ bộ nhớ, thư viện và các vùng khác"]
    T -. "Có thể giữ con trỏ" .-> H
    S -. "Có thể giữ con trỏ" .-> H
~~~

Các vai trò thường gặp:

- **Call stack** hỗ trợ lời gọi hàm: địa chỉ trả về, thông tin quản lý và một phần dữ liệu cục bộ, tùy ABI, trình biên dịch và tối ưu.
- **Bộ cấp phát động (heap/allocator)** cấp phát các khối có vòng đời được quản lý tách khỏi riêng một lần gọi.
- **Vùng có thời gian lưu trữ tĩnh** chứa những đối tượng tồn tại trong suốt thời gian chạy chương trình theo quy tắc ngôn ngữ, chẳng hạn nhiều biến toàn cục và `static` trong C.
- **Vùng ánh xạ bộ nhớ** có thể dùng cho tệp, thư viện, bộ nhớ chia sẻ và nhiều mục đích khác.

Trên hệ điều hành hiện đại, địa chỉ mà chương trình thấy thường thuộc **không gian địa chỉ ảo**; việc ánh xạ tới RAM vật lý, trang bộ nhớ hoặc swap do hệ điều hành quản lý. Vì thế một hình vẽ “stack ở trên, heap ở dưới” chỉ có tính minh họa.

### 2.1. Đừng đồng nhất biến cục bộ với stack

Trong một bản biên dịch, biến cục bộ có thể nằm trong stack frame; trong bản khác nó có thể chỉ nằm trong **thanh ghi**, bị loại bỏ do tối ưu hoặc được chuyển sang một cấu trúc khác. Các ngôn ngữ như Python quản lý frame và đối tượng theo cơ chế runtime riêng.

Phát biểu an toàn hơn là:

> “Đối tượng có **thời gian lưu trữ tự động** trong C thông thường hết thời gian sống khi ra khỏi block tương ứng; chương trình không được tiếp tục dùng con trỏ tới đối tượng ấy sau đó.”

Phát biểu này tập trung vào **quy tắc vòng đời**, thay vì giả định một địa chỉ vật lý cố định.

## 3. Scope, lifetime, storage duration và ownership khác nhau

Các từ thường bị dùng thay thế cho nhau nhưng mô tả những điều khác nhau.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Scope (phạm vi tên)** | Tên `x` có thể được viết/tra cứu ở đâu trong mã? | `x` là tên cục bộ của hàm |
| **Lifetime (thời gian sống)** | Đối tượng/giá trị còn có thể được sử dụng hợp lệ tới khi nào? | Khối `malloc` còn hợp lệ tới khi được `free` |
| **Storage duration** | Theo quy tắc ngôn ngữ, bộ nhớ cho đối tượng được duy trì trong thời gian nào? | Automatic, static, allocated trong C |
| **Ownership** | Ai chịu trách nhiệm cuối cùng giải phóng/quản lý tài nguyên? | Caller nhận con trỏ và phải `free` |
| **Reachability** | Có đường tham chiếu từ những gốc đang tồn tại tới đối tượng không? | Một list nằm trong dictionary toàn cục |

**Scope không quyết định trực tiếp lifetime.** Một con trỏ khai báo trong hàm có scope chỉ trong hàm, nhưng khối bộ nhớ mà con trỏ trỏ tới có thể tiếp tục tồn tại sau khi hàm trả về. Ngược lại, một biến toàn cục chứa con trỏ không làm khối đó sống mãi nếu chương trình đã giải phóng nó.

### 3.1. Ba câu hỏi riêng biệt

Với mỗi phần tử dữ liệu, hãy hỏi lần lượt:

1. **Nó được tạo và giữ ở đâu?**
2. **Khi nào sự tồn tại hợp lệ của nó kết thúc?**
3. **Ai có trách nhiệm hoặc cơ chế đảm bảo kết thúc ấy an toàn?**

Một số mô hình dùng `free`, một số dùng destructor, ownership hoặc garbage collector. Không có một lệnh chung áp dụng cho mọi ngôn ngữ.

## 4. Ví dụ đầu tiên: trả giá trị sau khi hàm kết thúc

Trong Python:

~~~python
def build_student_ids() -> list[str]:
    ids = ["SV001", "SV002", "SV003"]
    return ids


students = build_student_ids()
assert students == ["SV001", "SV002", "SV003"]
students.append("SV004")
assert len(students) == 4
~~~

Tên cục bộ `ids` không còn được truy cập bằng tên ấy từ phía caller sau khi lời gọi hoàn tất. Nhưng **đối tượng list** vẫn có thể được dùng thông qua tên `students`, vì giá trị trả về tạo đường tham chiếu hợp lệ đến đối tượng.

Đây là một ví dụ điển hình về **dữ liệu còn tồn tại sau lời gọi hàm tạo ra nó**.

### 4.1. Đừng mô tả là “trả nguyên stack frame”

Hàm không cần giữ toàn bộ frame gọi hàm chỉ để người gọi dùng danh sách. Một runtime có thể quản lý frame và list bằng các cơ chế khác nhau. Điều người học cần nhận ra là **thời gian sống của đối tượng list không bị buộc phải kết thúc cùng tên cục bộ `ids`**.

### 4.2. Tại sao cùng câu hỏi trong C lại khác?

Trong C, nếu trả **một giá trị số nguyên**:

~~~c
int square(int x) {
    return x * x;
}
~~~

Caller nhận **giá trị kết quả**. Nhưng nếu trả một **địa chỉ**, phải biết địa chỉ đó trỏ tới đối tượng nào và đối tượng còn sống không. Chính ranh giới này tạo ra nhiều lỗi bộ nhớ nghiêm trọng.

## 5. C: sai lầm trả con trỏ tới biến cục bộ tự động

Ví dụ **không được dùng**:

~~~c
/* SAI: chỉ để phân tích, không phải mã để chạy. */
int *bad_counter(void) {
    int value = 42;
    return &value; /* Trả địa chỉ của đối tượng tự động. */
}

/* int *p = bad_counter();
   printf("%d\n", *p);  // Không được truy cập như vậy. */
~~~

`value` có **thời gian lưu trữ tự động**. Khi hàm kết thúc, thời gian sống của `value` kết thúc; địa chỉ được trả về không còn cho phép caller truy cập đối tượng cũ.

Ngay cả khi chương trình thử nghiệm vô tình in được 42, kết quả đó **không chứng minh đoạn mã hợp lệ**. Tối ưu trình biên dịch, lời gọi tiếp theo hoặc layout bộ nhớ có thể làm lỗi biểu hiện khác.

### 5.1. Phân biệt con trỏ với đối tượng được trỏ tới

Trong `int *p`, biến `p` mang **giá trị con trỏ** (một cách nhận diện địa chỉ). Con trỏ **không tự sở hữu** bộ nhớ. Khi phân tích an toàn, đừng chỉ hỏi “p còn tồn tại không?” mà cần hỏi “**đối tượng p trỏ tới có còn thời gian sống hợp lệ không?**”.

Một con trỏ có thể:

- Trỏ tới đối tượng đang tồn tại.
- Bằng `NULL`.
- Trỏ một-past-the-end theo quy tắc cho phép của C (nhưng không được dereference).
- Trở thành con trỏ treo khi đối tượng đích hết thời gian sống.

Không được suy rằng mọi giá trị địa chỉ trông có vẻ hợp lý đều được phép dereference.

## 6. C: cấp phát động cho đối tượng có thể sống qua lời gọi

Một cách để tạo giá trị số nguyên còn hợp lệ sau khi hàm trả về là **cấp phát động** bằng `malloc`:

~~~c
#include <stdio.h>
#include <stdlib.h>

int *make_counter(int initial) {
    int *result = malloc(sizeof *result);
    if (result == NULL) {
        return NULL;
    }
    *result = initial;
    return result;
}

int main(void) {
    int *count = make_counter(42);
    if (count == NULL) {
        fputs("Khong du bo nho\n", stderr);
        return EXIT_FAILURE;
    }

    printf("%d\n", *count);
    *count += 1;
    printf("%d\n", *count);

    free(count);
    count = NULL;
    return EXIT_SUCCESS;
}
~~~

Trong ví dụ:

1. Biến cục bộ `result` tồn tại trong lời gọi `make_counter`.
2. `malloc(sizeof *result)` yêu cầu vùng lưu trữ cấp phát động đủ cho một `int`.
3. Nếu cấp phát thất bại, hàm trả `NULL`; chương trình **không được dereference** `NULL`.
4. Nếu thành công, `*result = initial` khởi tạo giá trị trong vùng vừa cấp phát.
5. Hàm trả **giá trị con trỏ**, không trả stack frame.
6. Caller tiếp tục dùng đối tượng `int` thông qua `count`.
7. Khi không còn cần, caller gọi `free(count)` **đúng một lần**.

### 6.1. Sơ đồ vòng đời

~~~mermaid
flowchart LR
    A["make_counter: tên result"] --> B["malloc: đối tượng int"]
    B --> C["return: caller nhận count"]
    C --> D["Caller đọc/ghi *count"]
    D --> E["free(count): hết thời gian sống"]
    E --> F["Không dereference alias cũ"]
~~~

Điểm mấu chốt là **khối cấp phát động có thời gian sống không tự kết thúc khi `make_counter` trả về**. Trong C, nếu không có cơ chế đặc biệt ở tầng ứng dụng, bên sở hữu phải gọi `free` để kết thúc vòng đời cấp phát ấy.

### 6.2. Cấp phát và giải phóng phải đúng cặp

Với bộ cấp phát chuẩn của C:

- `malloc`, `calloc`, `realloc` tạo hoặc điều chỉnh vùng lưu trữ được quản lý bởi họ allocator C.
- `free` giải phóng vùng đã được cấp phát phù hợp và chưa bị giải phóng.
- `free(NULL)` hợp lệ và không làm gì.

Không nên truyền cho `free` địa chỉ của biến tự động, địa chỉ đã bị giải phóng hay một địa chỉ nằm giữa khối đã cấp phát. Các trường hợp sai có thể tạo **undefined behavior**.

## 7. Cấp phát động: `malloc`, `calloc`, `realloc`, `free`

| Hàm C | Vai trò thường gặp | Lưu ý quan trọng |
| --- | --- | --- |
| `malloc(size)` | Yêu cầu vùng lưu trữ `size` byte | Nội dung ban đầu chưa được khởi tạo thành giá trị có nghĩa; phải kiểm tra kết quả |
| `calloc(count, size)` | Yêu cầu vùng cho nhiều phần tử; byte ban đầu bằng 0 | Không được giả định “mọi bit 0” tương đương giá trị khởi tạo hợp lệ của mọi kiểu tùy ý |
| `realloc(ptr, new_size)` | Thử đổi kích thước vùng đã cấp phát | Có thể đổi địa chỉ; con trỏ cũ không được dùng sau lần realloc thành công |
| `free(ptr)` | Kết thúc vùng cấp phát phù hợp | Không dùng lại đối tượng hay alias cũ |

### 7.1. Kích thước số phần tử và số byte

Muốn cấp phát một mảng n số nguyên:

\[
B=n\cdot\operatorname{sizeof}(\texttt{int}).
\]

Nhưng phép nhân với kiểu `size_t` cũng có thể bị **tràn số** nếu n quá lớn. Do đó cần kiểm tra trước khi nhân:

~~~c
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>

int *allocate_ints(size_t n) {
    if (n == 0 || n > SIZE_MAX / sizeof(int)) {
        return NULL;
    }
    int *values = malloc(n * sizeof *values);
    return values; /* Caller phải free nếu khác NULL. */
}
~~~

Trong ví dụ, ta **chủ động từ chối n = 0** để có hợp đồng đơn giản. Chuẩn C cho phép hành vi phụ thuộc triển khai đối với một số lời gọi cấp phát kích thước 0; không nên coi `malloc(0)` luôn trả `NULL` hoặc luôn trả con trỏ có thể dereference.

### 7.2. `malloc` không khởi tạo các phần tử thành 0

~~~c
int *values = malloc(3 * sizeof *values);
if (values != NULL) {
    values[0] = 10;
    values[1] = 20;
    values[2] = 30;
    /* Bây giờ mới có ba giá trị int đã được gán rõ. */
    free(values);
}
~~~

Đọc các phần tử trước khi chúng được khởi tạo phù hợp là không an toàn. Nếu muốn mảng byte ban đầu bằng 0, có thể xét `calloc`, nhưng vẫn cần hiểu kiểu phần tử và hợp đồng dữ liệu.

### 7.3. Mẫu `realloc` tránh mất con trỏ khi thất bại

~~~c
#include <stdint.h>
#include <stdlib.h>

int grow_int_array(int **data, size_t new_count) {
    if (data == NULL || new_count == 0 ||
        new_count > SIZE_MAX / sizeof **data) {
        return 0;
    }

    int *tmp = realloc(*data, new_count * sizeof **data);
    if (tmp == NULL) {
        /* Vùng cũ vẫn thuộc quyền sở hữu của caller. */
        return 0;
    }

    *data = tmp;
    /* Các phần tử mới tăng thêm chưa được gán giá trị. */
    return 1;
}
~~~

Đây là mã minh họa, giả định `*data` là `NULL` hoặc con trỏ hợp lệ từ họ allocator C chưa bị giải phóng; caller phải lưu kích thước cũ/mới và chỉ đọc các phần tử đã khởi tạo.

**Đừng viết trực tiếp `p = realloc(p, ...)` rồi coi `p == NULL` là vùng cũ đã biến mất.** Khi `realloc` thất bại theo yêu cầu kích thước dương, vùng cũ vẫn còn hợp lệ; gán đè mất con trỏ cũ có thể dẫn tới **memory leak**.

## 8. Vòng đời của bộ nhớ cấp phát động trong C

Đối với một lần `malloc` thành công:

~~~text
Yêu cầu cấp phát
      |
      v
malloc thành công → vùng tồn tại, caller sở hữu
      |
      +--> khởi tạo giá trị
      |       |
      |       v
      |    đọc/ghi hợp lệ trong phạm vi khối
      |
      +--> chuyển quyền sở hữu nếu hợp đồng cho phép
      |
      v
free đúng khối, đúng một lần
      |
      v
không con trỏ/alias nào được dùng để truy cập khối cũ
~~~

### 8.1. “Con trỏ mất đi” không có nghĩa bộ nhớ đã được giải phóng

~~~c
void leak_example(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) {
        return;
    }
    *p = 42;
    /* Không gọi free; p ra khỏi phạm vi sau dấu }. */
}
~~~

Khi hàm trả về, biến cục bộ `p` không còn dùng được theo tên đó, nhưng **khối cấp phát chưa được `free`**. Nếu không còn cách nào lấy lại địa chỉ, chương trình không thể giải phóng khối thông qua con trỏ đã mất: đó là một **rò rỉ bộ nhớ** theo mô hình quản lý thủ công.

### 8.2. “Con trỏ vẫn tồn tại” không có nghĩa dữ liệu còn sống

~~~c
int *p = malloc(sizeof *p);
if (p != NULL) {
    int *alias = p;
    *p = 42;
    free(p);
    p = NULL;

    /* SAI: alias vẫn giữ giá trị con trỏ tới khối đã free. */
    /* printf("%d\n", *alias); */
}
~~~

Gán `p = NULL` chỉ thay đổi **một biến con trỏ**. Nó không tự đặt `alias` thành `NULL` và không “hồi sinh” vùng bộ nhớ đã giải phóng.

**Hai bài toán độc lập:** rò rỉ khi **không giải phóng**, và con trỏ treo khi **tiếp tục truy cập sau giải phóng**.

## 9. Tại sao dữ liệu có thể sống lâu hơn lời gọi hàm?

Có ba trường hợp phổ biến:

1. Hàm tạo **đối tượng được cấp phát động** rồi chuyển khả năng truy cập/quyền sở hữu cho caller.
2. Hàm **đưa đối tượng vào cấu trúc có vòng đời dài hơn**, ví dụ map/cache hoặc một đối tượng khác.
3. Hàm tạo **closure** hoặc callback giữ tham chiếu tới trạng thái mà nó cần sử dụng trong tương lai.

Thời gian sống của **tên cục bộ** thường kết thúc khi rời phạm vi nhưng thời gian sống của **đối tượng được tham chiếu** có thể kéo dài theo những quy tắc sở hữu hoặc reachability của ngôn ngữ.

### 9.1. Vòng đời theo đường tham chiếu

~~~mermaid
flowchart LR
    F["Hàm tạo object"] --> O["Đối tượng dữ liệu"]
    F --> C["Trả tham chiếu cho caller"]
    C --> O
    C --> K["Đưa tham chiếu vào cache"]
    K --> O
    F -. "Kết thúc lời gọi" .-> X["Tên cục bộ hết scope"]
~~~

Đối tượng chưa trở thành vô dụng chỉ vì một tên cục bộ mất đi; nó có thể tiếp tục được truy cập thông qua caller và cache. Nhưng khi cache giữ dữ liệu quá lâu, **bộ nhớ sống lâu hơn nhu cầu thực tế** cũng là một loại vấn đề vận hành.

## 10. Python: tham chiếu, đối tượng và thời gian sống

Python quản lý đối tượng bằng runtime; người dùng thường không gọi `malloc`/`free` trực tiếp cho list, dict hoặc string.

~~~python
def create_roster():
    roster = ["An", "Bình"]
    return roster


first = create_roster()
second = first
second.append("Chi")

assert first == ["An", "Bình", "Chi"]
assert first is second
~~~

`first` và `second` tham chiếu **cùng list**. Gán `second = first` không sao chép list; thêm phần tử thông qua một tên làm đối tượng thay đổi và được quan sát từ tên còn lại.

### 10.1. Thay tham chiếu không nhất thiết xóa đối tượng

~~~python
left = {"count": 1}
right = left
left = None

assert right["count"] == 1
~~~

Sau `left = None`, `right` vẫn giữ tham chiếu tới dictionary. Không thể suy rằng từ việc **một tên được gán lại**, đối tượng ngay lập tức không còn sống.

### 10.2. Thời điểm thu hồi là chi tiết runtime

CPython truyền thống thường dùng **reference counting** kết hợp garbage collector cho những chu trình tham chiếu có thể được thu gom; các triển khai Python khác có thể dùng chiến lược khác. Vì vậy:

- Không nên viết ứng dụng dựa vào việc destructor được gọi **đúng ngay khi** một tên ra khỏi scope.
- Với tệp, socket và kết nối DB, dùng **context manager** (`with`) hoặc cơ chế đóng tài nguyên tường minh thay vì chờ GC.
- Việc ngôn ngữ quản lý bộ nhớ không đồng nghĩa chương trình không thể tiêu thụ RAM quá mức.

### 10.3. Rò rỉ logic trong ngôn ngữ có GC

~~~python
cache = {}

def keep_every_report(report_id: str, payload: bytes) -> None:
    cache[report_id] = payload
~~~

Nếu `cache` cứ tăng và không có chính sách loại bỏ, các đối tượng vẫn **reachable** nên GC không có lý do để thu hồi. Đây là một dạng **giữ bộ nhớ ngoài ý muốn** trong thiết kế ứng dụng, dù không phải kiểu mất con trỏ của C.

**Bài học:** GC xử lý những đối tượng **không còn reachable theo mô hình của collector**; nó không thể tự đoán dữ liệu nào không còn cần về mặt nghiệp vụ.

## 11. Closure: trạng thái vẫn được truy cập sau khi hàm tạo kết thúc

Một closure là hàm đi kèm quyền truy cập tới các ràng buộc từ môi trường định nghĩa của nó.

~~~python
def make_counter():
    count = 0

    def increment():
        nonlocal count
        count += 1
        return count

    return increment


counter_a = make_counter()
assert counter_a() == 1
assert counter_a() == 2

counter_b = make_counter()
assert counter_b() == 1
assert counter_a() == 3
~~~

Hai lời gọi `make_counter` tạo hai trạng thái độc lập. Sau khi `make_counter` trả về, `increment` vẫn có thể truy cập `count` tương ứng vì **closure giữ môi trường cần thiết**.

### 11.1. Điều này có nghĩa cả call stack bị giữ lại không?

Không nhất thiết. Runtime có thể biến các biến bị capture thành **cell/environment object**, lưu hoặc quản lý chúng ngoài frame gọi hàm thông thường. Cơ chế vật lý phụ thuộc ngôn ngữ và trình biên dịch.

Nguyên tắc ngữ nghĩa là: **biến được capture còn có thể được sử dụng theo hợp đồng của closure**, ngay cả khi lời gọi tạo closure đã kết thúc.

### 11.2. Closure cũng có thể giữ dữ liệu quá lâu

~~~python
def make_lookup(large_data: dict[str, str]):
    def lookup(key: str):
        return large_data.get(key)
    return lookup


lookup_fn = make_lookup({"A": "alpha", "B": "beta"})
assert lookup_fn("A") == "alpha"
~~~

Trong trường hợp này, closure giữ tham chiếu tới `large_data`. Nếu dữ liệu rất lớn và `lookup_fn` được giữ trong cache toàn cục, toàn bộ dictionary có thể tiếp tục sống lâu hơn dự kiến.

**Sử dụng closure có ý thức về vòng đời và kích thước của những đối tượng bị capture.**

## 12. JavaScript: closure và đối tượng được giữ bởi callback

Nguyên lý tương tự có thể gặp trong JavaScript:

~~~javascript
function makeCounter() {
  let count = 0;
  return function increment() {
    count += 1;
    return count;
  };
}

const counter = makeCounter();
console.assert(counter() === 1);
console.assert(counter() === 2);
~~~

Hàm được trả về còn sử dụng được binding `count` sau khi `makeCounter()` kết thúc.

### 12.1. Event listener và callback kéo dài vòng đời

Khi một callback được đăng ký với hệ thống sự kiện, timer hoặc một bộ quản lý subscription, nơi đăng ký có thể tiếp tục giữ tham chiếu đến callback và những đối tượng mà callback capture.

~~~javascript
function subscribeButton(button, largeModel) {
  const onClick = () => {
    console.log(largeModel.title);
  };
  button.addEventListener("click", onClick);

  // Trả một hàm tháo đăng ký; nơi gọi phải dùng khi không còn cần.
  return () => button.removeEventListener("click", onClick);
}
~~~

Ví dụ tập trung vào **quyền sở hữu subscription**. Nếu callback còn được giữ theo mô hình reachability của runtime, `largeModel` có thể còn được giữ vì closure tham chiếu tới nó. Nhưng collector cũng có thể thu hồi cả **chu trình không thể truy cập từ root**; không phải mọi vòng tham chiếu đều là memory leak trong hệ GC.

### 12.2. Callback không phải cam kết thực thi mãi mãi

Thời gian sống của callback còn phụ thuộc đối tượng chủ đăng ký, việc tháo listener, hủy timer, đóng component và ràng buộc của runtime. Không suy rằng “đã đăng ký event” thì callback chắc chắn sẽ chạy hoặc giữ được đối tượng bất kể môi trường.

## 13. C++: RAII gắn tài nguyên với thời gian sống đối tượng

C++ dùng cơ chế **RAII** (*Resource Acquisition Is Initialization*): tài nguyên được gắn với thời gian sống của đối tượng quản lý, và destructor chịu trách nhiệm dọn dẹp khi vòng đời đối tượng quản lý kết thúc.

Ví dụ `std::vector`:

~~~cpp
#include <vector>

std::vector<int> make_scores() {
    std::vector<int> scores{60, 80, 90};
    return scores;
}

int main() {
    auto scores = make_scores();
    scores.push_back(100);
    return scores.size() == 4 ? 0 : 1;
}
~~~

`std::vector` thường quản lý vùng lưu trữ động cho phần tử. Việc trả vector theo giá trị là **hợp lệ**: C++ có cơ chế move/copy và các tối ưu như copy elision tùy trường hợp, không yêu cầu caller giữ tham chiếu tới đối tượng cục bộ đã chết.

Khi đối tượng vector còn sở hữu dữ liệu kết thúc thời gian sống, destructor của nó thu hồi tài nguyên theo quy tắc thư viện. Không cần viết `delete` cho vùng nhớ mà vector tự quản lý.

### 13.1. `unique_ptr` mô tả một owner duy nhất

~~~cpp
#include <memory>

std::unique_ptr<int> make_counter(int initial) {
    return std::make_unique<int>(initial);
}

int main() {
    auto counter = make_counter(42);
    ++(*counter);
    return *counter == 43 ? 0 : 1;
}
~~~

`std::unique_ptr` giữ **quyền sở hữu độc nhất** đối với đối tượng mà nó quản lý. Khi smart pointer được hủy hoặc reset, tài nguyên được giải phóng theo deleter. Quyền sở hữu có thể chuyển qua **move**; không được sao chép tùy ý thành hai owner cùng `delete` một đối tượng.

### 13.2. `shared_ptr` và `weak_ptr`

Nếu nhiều owner thực sự cần chia sẻ vòng đời, C++ có `std::shared_ptr` (đếm owner) và `std::weak_ptr` (quan sát không giữ quyền sở hữu).

~~~cpp
#include <memory>

struct Node {
    std::shared_ptr<Node> next;
    std::weak_ptr<Node> parent; // Không giữ owner đối với parent.
};
~~~

Hai đối tượng chỉ giữ `shared_ptr` tới nhau theo một chu trình có thể khiến bộ đếm owner không về 0; đây là dạng **chu trình sở hữu** cần được phá bằng `weak_ptr` hoặc thiết kế khác.

**Không nên dùng `shared_ptr` cho mọi con trỏ chỉ để “an toàn”.** Nó có chi phí đếm tham chiếu và làm mô hình sở hữu phức tạp nếu dùng tùy tiện.

## 14. Rust: ownership và borrowing giúp kiểm soát vòng đời

Rust sử dụng hệ thống **ownership** và **borrowing** để kiểm tra nhiều quy tắc vòng đời lúc biên dịch trong phần mã an toàn. Mỗi giá trị thường có owner; khi owner kết thúc phạm vi và không chuyển ownership đi, cơ chế `Drop` giải phóng tài nguyên tương ứng.

~~~rust
fn make_numbers() -> Vec<i32> {
    let numbers = vec![10, 20, 30];
    numbers
}

fn main() {
    let mut values = make_numbers();
    values.push(40);
    assert_eq!(values.len(), 4);
}
~~~

`Vec<i32>` thường quản lý một buffer cấp phát động. Giá trị `Vec` được **chuyển quyền sở hữu** ra khỏi hàm. Không có việc caller phải dùng tham chiếu treo tới biến cục bộ đã bị drop.

### 14.1. `Box<T>` tạo ownership đối với dữ liệu cấp phát động

~~~rust
fn make_counter(initial: i32) -> Box<i32> {
    Box::new(initial)
}

fn main() {
    let mut counter = make_counter(42);
    *counter += 1;
    assert_eq!(*counter, 43);
}
~~~

`Box<T>` là một cách biểu diễn **ownership của một giá trị cấp phát động**. Khi `counter` bị drop sau khi còn ownership, vùng được quản lý được giải phóng theo cơ chế của Rust.

### 14.2. Vì sao không trả tham chiếu tới biến cục bộ?

~~~rust
// SAI: không biên dịch theo cách viết này.
// fn bad_counter() -> &'static i32 {
//     let x = 42;
//     &x
// }
~~~

Tham chiếu tới biến tự động `x` không thể hợp lệ như một tham chiếu sống `'static`. Bộ kiểm tra mượn (*borrow checker*) ngăn nhiều trường hợp sử dụng tham chiếu vượt quá thời gian sống của đối tượng.

Nhưng Rust không bảo đảm loại bỏ tất cả lỗi chương trình: `unsafe`, FFI, deadlock, lỗi logic, tràn tải và các vấn đề ứng dụng vẫn cần được đánh giá.

## 15. Scope kết thúc nhưng dữ liệu được chuyển ownership: một phép so sánh

| Ngôn ngữ/cơ chế | Giá trị được trả sau hàm | Điều gì giữ dữ liệu hợp lệ? | Ai thu hồi? |
| --- | --- | --- | --- |
| C: trả `int` theo giá trị | Bản sao giá trị logic | Kết quả không phụ thuộc đối tượng cục bộ | Không có allocation cần giải phóng cho `int` này |
| C: `malloc` rồi trả `int *` | Con trỏ tới allocation còn sống | Chưa gọi `free`, caller tuân thủ ownership | Bên nhận trách nhiệm `free` theo hợp đồng |
| C: trả `&local` | Con trỏ tới đối tượng tự động đã hết thời gian sống | **Không hợp lệ** | Không được dùng con trỏ ấy |
| Python: trả `list` | Tham chiếu tới list | Còn được giữ qua đường tham chiếu hợp lệ | Runtime quản lý đối tượng |
| JavaScript: trả closure | Hàm và môi trường capture | Runtime giữ môi trường khi còn reachable | GC của runtime theo điều kiện riêng |
| C++: trả `std::vector` | Giá trị vector có ownership hợp lệ | Move/copy/elision theo quy tắc ngôn ngữ | Destructor của vector |
| C++: trả `unique_ptr<T>` | Chuyển quyền sở hữu của pointer | Owner được chuyển sang caller | Deleter khi owner kết thúc |
| Rust: trả `Vec<T>`/`Box<T>` | Chuyển ownership | Borrow/ownership rules | `Drop` khi owner kết thúc |

Bảng so sánh **ngữ nghĩa dùng được của dữ liệu**, không khẳng định vị trí vật lý cố định của mọi đối tượng trên stack/heap.

## 16. Những lỗi nguy hiểm: dangling, use-after-free và double-free

**Dangling pointer/reference** là con trỏ hoặc tham chiếu không còn trỏ tới một đối tượng đang sống hợp lệ. Hai cách dẫn tới vấn đề:

- Trả địa chỉ của đối tượng **tự động đã hết thời gian sống**.
- `free` một vùng đã cấp phát nhưng vẫn giữ **alias** cho phép chương trình cố truy cập vùng cũ.

### 16.1. Use-after-free

~~~c
/* SAI: minh họa hành vi không được thực hiện. */
#include <stdlib.h>

void bad_use(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) {
        return;
    }
    *p = 10;
    free(p);
    /* int result = *p; */ /* Use-after-free: undefined behavior. */
}
~~~

Sau `free(p)`, chương trình **không còn quyền truy cập đối tượng cũ**. Bộ cấp phát có thể tái sử dụng vùng đó cho đối tượng khác hoặc phát hiện lỗi; việc thấy dữ liệu cũ trong một lần chạy không làm truy cập trở nên hợp lệ.

### 16.2. Double-free

~~~c
/* SAI: minh họa hai owner giả định giải phóng cùng một khối. */
void bad_double_free(int *p) {
    free(p);
    /* free(p); */ /* Không được giải phóng lại khối cũ. */
}
~~~

Double-free có thể làm hỏng trạng thái bộ cấp phát. Gán con trỏ thành `NULL` sau `free` có thể phòng **một lần dùng nhầm qua đúng biến ấy**, nhưng không xử lý các alias khác.

### 16.3. Buffer overflow và out-of-bounds

~~~c
#include <stdlib.h>

void safe_bounds_example(void) {
    size_t count = 3;
    int *a = malloc(count * sizeof *a);
    if (a == NULL) {
        return;
    }
    for (size_t i = 0; i < count; ++i) {
        a[i] = (int)i;
    }
    /* a[3] = 99; */ /* SAI: chỉ số hợp lệ là 0,1,2. */
    free(a);
}
~~~

Một lỗi truy cập quá giới hạn **không nhất thiết cần đối tượng đã bị free**. Chương trình có thể ghi ra ngoài khối trong khi khối còn sống; lỗi này thuộc **kiểm soát biên và an toàn bộ nhớ**.

### 16.4. Khi nào ba lỗi này không tương đương?

| Lỗi | Đối tượng có còn sống không? | Vấn đề chính |
| --- | --- | --- |
| Use-after-free | Đã kết thúc thời gian sống | Vẫn truy cập qua con trỏ cũ |
| Double-free | Đã được giải phóng trước đó | Cố giải phóng lại |
| Out-of-bounds | Có thể vẫn sống | Truy cập địa chỉ ngoài phạm vi cho phép |
| Memory leak | Có thể vẫn được allocator giữ | Không có đường hoặc cơ chế giải phóng đúng lúc |

Trong mã C/C++ có hành vi không xác định, không được dự đoán “chắc chắn sẽ crash”. Lỗi có thể **ẩn**, biểu hiện muộn hoặc bị tối ưu hóa làm thay đổi cách quan sát.

## 17. Garbage collection: reachability và vòng đời quan sát được

**Garbage collection (GC)** là nhóm kỹ thuật quản lý bộ nhớ tự động. Một mô hình thông dụng là bắt đầu từ các **root** mà runtime biết, xác định đối tượng nào còn có thể truy cập và thu hồi đối tượng không còn reachable.

~~~mermaid
flowchart TD
    R["GC roots"] --> A["Đối tượng A"]
    A --> B["Đối tượng B"]
    A --> C["Đối tượng C"]
    X["Đối tượng X"] --> Y["Đối tượng Y"]
    Y --> X
    note["X và Y không có đường từ root: có thể được thu gom"]
    note -.-> X
~~~

**Chu trình tham chiếu** tự nó không có nghĩa rò rỉ trong một collector có khả năng truy vết. X và Y có thể chỉ trỏ tới nhau nhưng không được truy cập từ root, nên có thể được thu hồi.

### 17.1. Reference counting

**Đếm tham chiếu** ghi nhận số tham chiếu thuộc diện đếm tới đối tượng. Khi số đếm về 0, runtime có thể thu hồi đối tượng theo cơ chế của nó.

Ưu điểm thường gặp:

- Nhiều đối tượng có thể được xử lý sớm khi không còn tham chiếu.
- Mô hình sở hữu tham chiếu tương đối trực quan trong một số thư viện/runtime.

Giới hạn:

- Thay đổi tham chiếu có chi phí duy trì bộ đếm.
- Chu trình owner có thể khiến số đếm không tự về 0.
- Thời điểm callback/hủy đối tượng còn chịu quy tắc ngôn ngữ và runtime.

Python trong CPython kết hợp reference counting với cơ chế thu gom chu trình; C++ `shared_ptr` thường quản lý vòng đời bằng reference counting của ownership. Đây là **hai hệ sinh thái khác nhau** và không nên đồng nhất toàn bộ hành vi.

### 17.2. Tracing GC và những biến thể

Một collector có thể dùng các ý tưởng:

- **Mark–sweep**: đánh dấu đối tượng reachable rồi thu hồi đối tượng không được đánh dấu.
- **Copying/compacting**: chuyển/thu gọn các đối tượng sống để quản lý không gian hiệu quả hơn trong cấu hình phù hợp.
- **Generational GC**: tổ chức đối tượng theo nhóm tuổi với giả thuyết nhiều đối tượng sống ngắn.
- **Incremental/concurrent collection**: phân tán hoặc thực hiện một phần công việc thu gom song song với chương trình.

Không có nghĩa mọi runtime đều dùng tất cả kỹ thuật này. **Cần xem phiên bản và cấu hình GC cụ thể** khi cần phân tích latency, throughput hoặc giới hạn RAM.

### 17.3. Reachable không đồng nghĩa còn hữu ích

~~~python
all_results = []

def remember_result(result: bytes) -> None:
    all_results.append(result)
~~~

Nếu ứng dụng chạy liên tục và `all_results` không được giới hạn, các `bytes` cũ vẫn reachable. GC không biết điều kiện nghiệp vụ “chỉ cần kết quả trong 30 phút”.

Một **cache có giới hạn kích thước/thời gian sống** và chính sách loại bỏ thường quan trọng hơn cố ép collector chạy liên tục.

### 17.4. Không trông chờ GC để đóng tài nguyên ngoài RAM

Đối tượng Python giữ file descriptor hoặc socket có thể được collector xử lý ở một thời điểm không xác định với ứng dụng; nhưng hệ điều hành lại có **giới hạn số handle**, kết nối và tài nguyên tương tự. Việc chờ bộ nhớ hết reachable không thay thế **đóng kết nối khi không cần**.

## 18. Giải phóng bộ nhớ khác giải phóng tài nguyên hệ điều hành

Một tiến trình sử dụng nhiều loại tài nguyên:

| Tài nguyên | Ví dụ | Kết thúc vòng đời thế nào? |
| --- | --- | --- |
| Bộ nhớ động | Khối cấp phát, buffer | `free`, destructor, `Drop` hoặc GC theo mô hình |
| Tệp đang mở | File descriptor/handle | `close` hoặc cơ chế RAII/context manager |
| Socket mạng | TCP connection | `close`, shutdown, xử lý timeout |
| Kết nối DB | Connection/transaction | Trả về pool, commit/rollback, close |
| Khóa đồng bộ | Mutex/lock | Unlock theo đúng hợp đồng |
| Subscription | Event listener, callback | Hủy đăng ký khi không còn cần |
| GPU buffer | VRAM | API giải phóng của thiết bị/thư viện |

Các tài nguyên này **có thể được mô tả bằng đối tượng trong heap**, nhưng bản thân tài nguyên không nhất thiết chỉ là vài byte RAM của đối tượng ấy.

### 18.1. Context manager trong Python

~~~python
from pathlib import Path

def first_line(path: Path) -> str:
    with path.open("r", encoding="utf-8") as file:
        return file.readline().rstrip("\n")
~~~

`with` giúp **đóng file** khi rời context, kể cả khi code trong block ném ngoại lệ theo cơ chế context manager. Dữ liệu chuỗi được trả về vẫn hợp lệ sau khi file đã đóng.

### 18.2. RAII trong C++

~~~cpp
#include <fstream>
#include <string>

std::string read_first_line(const std::string& path) {
    std::ifstream file(path);
    std::string line;
    std::getline(file, line);
    return line;
}
~~~

Đối tượng `std::ifstream` quản lý file. Khi đối tượng hết thời gian sống, destructor giải phóng tài nguyên file theo ngữ nghĩa thư viện. Việc **trả chuỗi** không cần giữ file mở.

Đây là khác biệt quan trọng: **dữ liệu kết quả** có thể sống lâu hơn hàm, còn **tài nguyên tạm thời dùng để tính kết quả** nên được giải phóng ngay khi không còn cần.

## 19. Ownership và aliasing: ai được phép giải phóng?

Khi nhiều con trỏ hoặc tham chiếu cùng chỉ tới một đối tượng, cần xác định **bên nào sở hữu**, bên nào chỉ **mượn để sử dụng**.

### 19.1. Ba kiểu hợp đồng thường gặp

| Hợp đồng | Caller được làm gì? | Trách nhiệm |
| --- | --- | --- |
| **Owned result** | Giữ kết quả qua lời gọi, chuyển quyền sở hữu nếu cho phép | Giải phóng qua đúng API |
| **Borrowed view/reference** | Đọc/ghi trong phạm vi và điều kiện đã công bố | Không tự giải phóng đối tượng |
| **Shared ownership** | Nhiều owner cùng giữ đối tượng | Quản lý đếm ownership hoặc cơ chế tương ứng |

Trong C, kiểu `int *` **không tự cho biết** đây là owned hay borrowed pointer. Phải dựa vào tài liệu API, convention hoặc wrapper.

### 19.2. Một API C dễ hiểu hơn khi ghi rõ ownership

~~~c
/* API ví dụ:
 * create_buffer(count): trả owned pointer; NULL báo lỗi hoặc count=0
 * consume_buffer(data, count): chỉ mượn, không free
 * destroy_buffer(data): giải phóng pointer do create_buffer cấp phát
 */
~~~

Với hợp đồng như trên, cần phân biệt rõ `NULL` khi **count=0 thành công** và `NULL` do **cấp phát thất bại**. Một API tốt có thể trả **mã trạng thái** riêng và đưa kết quả qua out-parameter.

### 19.3. Shallow copy và deep copy

Trong Python:

~~~python
original = [[1], [2]]
shallow = original.copy()
shallow[0].append(99)

assert original[0] == [1, 99]
assert shallow is not original
assert shallow[0] is original[0]
~~~

`original.copy()` tạo **list ngoài mới**, nhưng những list con vẫn được chia sẻ. Nếu hợp đồng đòi **bản sao độc lập toàn bộ cấu trúc**, phải cân nhắc deep copy với các loại đối tượng và liên kết phù hợp.

**Deep copy không luôn mong muốn:** đối với kết nối DB, file descriptor, khóa hoặc đối tượng quản lý tài nguyên, sao chép mù quáng có thể vô nghĩa hoặc nguy hiểm.

## 20. Sơ đồ đối tượng: một owner, nhiều view và thời điểm kết thúc

Giả sử trong C++ một đối tượng `std::vector` sở hữu vùng dữ liệu và code khác chỉ giữ một view hoặc con trỏ:

~~~text
owner: std::vector<int>
      |
      +---- owns ----> buffer [10, 20, 30]
                            ^           ^
                            |           |
                      borrowed view   pointer

Sau khi owner giải phóng buffer:
  - view và pointer cũ không còn được dùng để truy cập dữ liệu.
~~~

View **không giữ đối tượng sống** nếu hợp đồng của nó là non-owning. Ví dụ `std::span`, `std::string_view` và những con trỏ C++ thô có thể trở thành dangling nếu owner kết thúc hoặc chuyển vùng lưu trữ.

### 20.1. C++: trả `string_view` tới chuỗi cục bộ là lỗi

~~~cpp
// SAI: chỉ để phân tích.
#include <string>
#include <string_view>

std::string_view bad_title() {
    std::string title = "Hello";
    return std::string_view(title);
}
~~~

`std::string_view` không sở hữu chuỗi. Khi `title` hết thời gian sống, view trả về không còn tham chiếu tới một chuỗi sống hợp lệ.

Thay bằng một **`std::string` trả theo giá trị** nếu caller cần sở hữu nội dung, hoặc trả view tới dữ liệu có vòng đời dài hơn **đã được hợp đồng bảo đảm**.

### 20.2. Con trỏ vào vector có thể mất hiệu lực sau khi resize

~~~cpp
#include <vector>

void invalidation_example() {
    std::vector<int> data{1, 2};
    int *old = data.data();
    data.push_back(3);
    // Không được mặc định dùng old: push_back có thể reallocate.
}
~~~

Ngay cả khi owner `data` còn sống, việc **thay đổi cấu trúc lưu trữ** có thể làm con trỏ/view cũ mất hiệu lực. Vì thế lifetime cần xét **cả phép biến đổi dữ liệu**, không chỉ lúc đối tượng quản lý bị hủy.

## 21. Escape analysis và quyết định đặt dữ liệu ở đâu

Một số trình biên dịch/runtime có thể thực hiện **escape analysis**: phân tích xem tham chiếu/đối tượng có thể được sử dụng ngoài phạm vi hiện tại hay không, từ đó chọn cách lưu và tối ưu hóa.

### 21.1. Ví dụ Go

~~~go
package main

import "fmt"

func MakeCounter() *int {
    x := 42
    return &x
}

func main() {
    p := MakeCounter()
    fmt.Println(*p)
}
~~~

Ví dụ Go là **hợp lệ về mặt ngôn ngữ**: trình biên dịch/runtime phải bảo đảm đối tượng còn sống khi caller dùng con trỏ hợp lệ. Compiler có thể quyết định đưa `x` lên heap nếu cần, nhưng **địa điểm cấp phát thực tế là quyết định tối ưu và phân tích của compiler**, không phải một luật đơn giản rằng mọi `&x` luôn đặt trên heap.

So sánh với C ở phần 5: `return &local` trong C tạo con trỏ tới đối tượng tự động đã kết thúc vòng đời; không thể sao chép kinh nghiệm từ Go sang C mà bỏ qua **ngữ nghĩa ngôn ngữ**.

### 21.2. Không phải đối tượng nào “có dạng object” cũng bắt buộc vào heap

Compiler tối ưu có thể:

- Giữ dữ liệu trong thanh ghi.
- Loại bỏ hoàn toàn allocation nếu không cần đối tượng vật lý.
- Đặt dữ liệu trong vùng có vòng đời phù hợp khi chứng minh được tính an toàn.
- Dùng stack allocation hay scalar replacement trong những tình huống runtime hỗ trợ.

Với JVM và những hệ JIT khác, một số allocation có thể được tối ưu hóa dựa trên escape analysis. **Không suy từ dòng mã `new` rằng luôn có một khối heap vật lý tồn tại đúng như hình dung ban đầu** trong mọi lần chạy.

### 21.3. Phân biệt bảo đảm ngôn ngữ và cách hiện thực

| Phát biểu | Thuộc về |
| --- | --- |
| “Caller có thể dùng kết quả trả về hợp lệ” | Ngữ nghĩa/hợp đồng ngôn ngữ và API |
| “Object nằm ở địa chỉ X thuộc heap” | Chi tiết runtime, allocator, tối ưu và môi trường |
| “Đối tượng được thu hồi đúng khi dòng code Y chạy” | Chỉ đúng nếu ngôn ngữ/API có bảo đảm tương ứng |
| “Compiler chắc chắn chuyển biến local lên heap” | Cần kiểm chứng theo compiler, phiên bản và mã cụ thể |

**Kết luận:** chọn thiết kế dựa trên **bảo đảm về vòng đời**, dùng profiler và tài liệu runtime khi muốn biết **cấp phát vật lý**.

## 22. Hệ điều hành cấp bộ nhớ và allocator quản lý các khối ra sao?

Trong một tiến trình, `malloc` thường làm việc thông qua **allocator trong thư viện runtime**. Allocator có thể tái sử dụng các khối đã có và khi cần thì yêu cầu thêm vùng địa chỉ/bộ nhớ từ hệ điều hành theo cơ chế tương ứng.

~~~mermaid
flowchart TD
    A["Ứng dụng: malloc/new/object allocation"] --> B["Allocator của runtime"]
    B --> C["Khối đang cấp phát và khối có thể tái sử dụng"]
    B --> D["API hệ điều hành / ánh xạ trang"]
    D --> E["Không gian địa chỉ ảo của tiến trình"]
    E --> F["Trang vật lý/swap theo chính sách OS"]
~~~

**Không nên kết luận** mỗi lần `malloc(32)` tương ứng một lần gọi hệ điều hành hoặc một trang RAM mới. Allocator thường giữ cấu trúc quản lý để đáp ứng nhiều yêu cầu nhỏ mà không gọi OS cho từng khối.

### 22.1. Địa chỉ ảo khác RAM vật lý

- **Không gian địa chỉ ảo** là các địa chỉ mà tiến trình có thể dùng theo ánh xạ.
- **RAM vật lý** là tài nguyên thật trên máy.
- **Page table**, bộ nhớ ảo và cơ chế phân trang điều phối ánh xạ.
- Trong một số cấu hình, vùng địa chỉ đã được cấp phát chưa chắc đã có đủ trang vật lý được chạm tới và sẵn sàng.

Vì thế “đã `malloc` thành công” không phải lời bảo đảm tuyệt đối rằng mọi thao tác ghi sau đó chắc chắn không gặp lỗi tài nguyên trên mọi hệ điều hành/cấu hình. Cần hiểu **overcommit**, giới hạn cgroup/container, quota và chính sách OOM phù hợp môi trường.

### 22.2. Không phải `free` là RAM lập tức trả về OS

Khi `free`, allocator có thể **giữ lại khối** để tái sử dụng trong tiến trình; nó không nhất thiết lập tức trả trang về hệ điều hành. Vì vậy số đo RSS của tiến trình không luôn giảm ngay sau một lần `free`.

**Liveness đối tượng**, **dung lượng allocator đã quản lý** và **bộ nhớ vật lý đo được** là các khái niệm liên quan nhưng khác nhau.

## 23. Phân mảnh bộ nhớ và locality

Cấp phát/xóa nhiều khối kích thước khác nhau có thể tạo **fragmentation**, làm không gian khó sử dụng hiệu quả.

### 23.1. Hai ý nghĩa phân mảnh

- **External fragmentation**: vùng trống bị chia nhỏ, khó đáp ứng một yêu cầu khối lớn liên tục trong ngữ cảnh allocator cần sự liên tục.
- **Internal fragmentation**: allocator cấp phát khối lớn hơn nhu cầu thực tế do lớp kích thước, canh hàng hoặc metadata.

Khi mô tả phân mảnh phải nói rõ bộ cấp phát và cách quản lý địa chỉ. Bộ nhớ ảo và allocator hiện đại có nhiều cách giảm tác động; không nên xem hình minh họa đơn giản là trạng thái bắt buộc của mọi heap.

### 23.2. Cache locality và bố trí dữ liệu

Một `vector` hoặc mảng dữ liệu liên tục có thể thuận lợi cho CPU cache khi duyệt tuần tự. Một linked list gồm nhiều nút cấp phát rời rạc có thể cần theo con trỏ qua các vị trí khác nhau, gây nhiều cache miss.

Đây là lý do hai cách hiện thực cùng có độ phức tạp O(n) khi duyệt vẫn có thể khác **hằng số thời gian và hành vi bộ nhớ** đáng kể.

### 23.3. Pool, arena và bump allocator

Khi ứng dụng tạo nhiều đối tượng cùng kiểu hoặc có cùng ranh giới vòng đời, có thể cân nhắc:

- **Object pool**: tái sử dụng các đối tượng/khối theo chính sách.
- **Arena/region allocator**: cấp phát nhiều đối tượng trong một vùng và giải phóng cả vùng ở một mốc.
- **Bump allocator**: cấp phát bằng cách tiến con trỏ trong một vùng đã chuẩn bị.

Các kỹ thuật này có thể giảm chi phí cấp phát và phân mảnh trong đúng workload, nhưng **thay đổi mô hình ownership**. Nếu một đối tượng trong arena cần sống sau khi arena bị giải phóng, tham chiếu tới nó sẽ trở thành vô hiệu. Không dùng arena chỉ vì “nhanh” mà không chứng minh vòng đời phù hợp.

## 24. Chi phí cấp phát và Big-O

Ta thường phân tích thuật toán bằng thời gian O(n), O(log n) và bộ nhớ phụ. Với cấp phát động, cần làm rõ **đã tính những chi phí nào**.

### 24.1. Một đối tượng không chỉ có phần payload

Giả sử muốn lưu n số nguyên:

\[
B_{\text{payload}}=n\cdot \operatorname{sizeof}(\texttt{int}).
\]

Bộ nhớ thực còn có thể chứa:

- Metadata của allocator, alignment và lớp kích thước.
- Overhead của container, con trỏ và capacity dự trữ.
- Đối tượng runtime, header, thông tin kiểu hoặc GC.
- Bộ nhớ cache, stack, tài nguyên từ thư viện khác.

Do đó **n × kích thước giá trị** chỉ là một phần của bộ nhớ đỉnh.

### 24.2. Mảng động: thêm cuối O(1) khấu hao

Một mảng động có thể tăng capacity theo cấp số nhân khi đầy. Khi phải tăng từ c lên khoảng 2c, có thể cần sao chép c phần tử, khiến **một lần append** tốn O(c).

Nhưng tổng số phần tử được sao chép qua một chuỗi n lần append có thể được chặn bởi cấp số nhân:

\[
1+2+4+\cdots+2^k < 2^{k+1}=O(n).
\]

Vì vậy **append có O(1) khấu hao** trong mô hình tăng capacity phù hợp, không phải O(1) xấu nhất cho từng lần. Chi phí thực còn phụ thuộc allocator, kiểu phần tử và ngôn ngữ.

### 24.3. Tạo n đối tượng riêng lẻ và một mảng không giống nhau

Hai thiết kế có thể có cùng O(n) tổng dung lượng payload nhưng khác:

- Số lần allocator được gọi.
- Số header và con trỏ.
- Độ cục bộ dữ liệu.
- Chi phí GC/destructor.
- Số lượng trang nhớ cần chạm tới.

Khi **n lớn**, số allocation và bố trí dữ liệu có thể quan trọng. Một mảng cấu trúc liên tục, struct-of-arrays hoặc buffer nhị phân có thể phù hợp hơn hàng triệu object nhỏ, nếu bài toán và ngôn ngữ cho phép.

### 24.4. Không có định lý “malloc luôn O(1)”

Thời gian của `malloc`/`free` tùy allocator, độ lớn yêu cầu, contention, phân mảnh, trang nhớ và chính sách runtime. Không nên ghi “`malloc` O(1) xấu nhất” nếu chưa có mô hình và bảo đảm tương ứng.

## 25. Một ví dụ C đầy đủ: tạo mảng trong hàm, dùng ở caller, rồi free

Hợp đồng của ví dụ:

- `build_ids(count, out)` tạo mảng `count` số nguyên không âm từ 0 đến `count - 1`.
- Với `count=0`, trả **thành công**, `*out=NULL`, caller không có phần tử để truy cập.
- Với `count>0`, thành công trả **con trỏ thuộc quyền sở hữu caller** qua `*out`.
- Nếu không đủ bộ nhớ hoặc kích thước không hợp lệ, trả 0 và giữ `*out=NULL`.
- Caller chịu trách nhiệm `free(*out)` đúng một lần khi xong.

~~~c
#include <limits.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>

/* Trả 1 nếu thành công, 0 nếu thất bại.
   Caller sở hữu *out khi trả 1 với count > 0. */
int build_ids(size_t count, int **out) {
    if (out == NULL) {
        return 0;
    }

    *out = NULL;
    if (count > SIZE_MAX / sizeof(int) ||
        count > (size_t)INT_MAX) {
        return 0;
    }
    if (count == 0) {
        return 1;
    }

    int *buffer = malloc(count * sizeof *buffer);
    if (buffer == NULL) {
        return 0;
    }

    for (size_t i = 0; i < count; ++i) {
        buffer[i] = (int)i; /* i nhỏ hơn INT_MAX. */
    }

    *out = buffer;
    return 1;
}

int main(void) {
    int *ids = NULL;
    const size_t count = 5;

    if (!build_ids(count, &ids)) {
        fputs("Khong tao duoc mang\n", stderr);
        return EXIT_FAILURE;
    }

    for (size_t i = 0; i < count; ++i) {
        printf("%d\n", ids[i]);
    }

    free(ids);
    ids = NULL;
    return EXIT_SUCCESS;
}
~~~

**Lý do đoạn mã an toàn theo hợp đồng đã chọn:**

1. Kiểm tra `out` trước khi ghi.
2. Gán `*out=NULL` để caller có trạng thái rõ khi thất bại.
3. Kiểm tra **overflow kích thước byte** và giới hạn giá trị `int`.
4. Xử lý `count=0` mà không phải phụ thuộc hành vi `malloc(0)`.
5. Kiểm tra kết quả cấp phát trước khi ghi.
6. Chỉ ghi phần tử trong miền chỉ số `0 <= i < count`.
7. Chuyển quyền sở hữu rõ bằng out-parameter.
8. Caller đọc theo đúng độ dài và **`free` một lần**.

Mã này dành để **người học biên dịch/thử nghiệm độc lập**. Không có khẳng định rằng bài học đã chạy chương trình hoặc đã qua công cụ phân tích lỗi bộ nhớ. Với ứng dụng thật, phải bổ sung kiểm thử, giới hạn kích thước nghiệp vụ và xử lý nhiều nhánh lỗi.

### 25.1. Nếu caller quên free?

Khối cấp phát có thể tồn tại tới khi tiến trình kết thúc hoặc runtime thu hồi tài nguyên theo môi trường, nhưng **đó không thay thế việc quản lý vòng đời đúng trong chương trình đang chạy**. Một server chạy nhiều ngày và lặp lại việc cấp phát mà không free có thể tiêu thụ RAM ngày càng nhiều.

### 25.2. Nếu caller free ngay rồi trả con trỏ?

~~~c
/* SAI: không được trả pointer tới khối đã free. */
int *bad_build(void) {
    int *data = malloc(sizeof *data);
    if (data == NULL) {
        return NULL;
    }
    *data = 42;
    free(data);
    return data;
}
~~~

Con trỏ trả về không còn tham chiếu tới một đối tượng sống hợp lệ. Quy tắc cốt lõi **không phụ thuộc vị trí kết thúc của hàm**: sau `free`, khối không thể được dùng nữa.

## 26. Trong dịch vụ thực: vòng đời vượt qua nhiều request

Một server có thể có những dữ liệu với thời gian sống khác nhau:

| Dữ liệu | Vòng đời mong muốn | Chiến lược phù hợp |
| --- | --- | --- |
| Buffer parse JSON của một request | Tới khi xử lý request xong | Giải phóng khi request kết thúc |
| Đối tượng lệnh đã validate | Trong thời gian xử lý nghiệp vụ | Sở hữu bởi request/task hoặc chuyển tiếp có hợp đồng |
| Kết nối DB trong pool | Tồn tại theo vòng đời pool, nhưng mỗi request chỉ **mượn** tạm | Trả kết nối về pool đúng lúc |
| Cache khóa bài học | Vượt nhiều request, có giới hạn | TTL/LRU hoặc eviction có kiểm soát |
| Hàng đợi trong RAM | Trong vòng đời tiến trình | Đánh giá nhu cầu bền vững và backpressure |
| Dữ liệu cần lưu nhiều năm | Vượt vòng đời tiến trình | Ghi DB/file/object storage |
| Kết quả API | Tồn tại đủ để serialize và gửi | Không xuất con trỏ nội bộ thay payload |

### 26.1. Dữ liệu trên đĩa không giống đối tượng trong heap

Khi một tiến trình dừng, đối tượng heap của nó không còn là đối tượng sống cho chương trình mới truy cập trực tiếp. Nếu muốn dữ liệu tồn tại qua việc khởi động lại, phải **tuần tự hóa** thông tin cần giữ vào bộ lưu trữ bền vững.

Việc serialize JSON hoặc Protobuf chuyển giá trị thành một biểu diễn có thể lưu/truyền. **Địa chỉ con trỏ** trong tiến trình không phải khóa nhận diện ổn định của đối tượng sau khi restart hoặc ở tiến trình khác.

### 26.2. Không gửi địa chỉ heap qua mạng để chia sẻ đối tượng

Giả sử tiến trình A có `0x1234` là địa chỉ của một vùng nhớ. Tiến trình B không thể đơn giản dùng cùng số địa chỉ đó để đọc đối tượng của A: chúng có không gian địa chỉ và quyền truy cập khác. Muốn chia sẻ dữ liệu cần:

- Giao thức truyền byte có schema.
- Cơ chế IPC hoặc vùng nhớ chia sẻ được thiết lập hợp lệ.
- Quản lý quyền, đồng bộ và thời gian sống của vùng chung.

**Giá trị dữ liệu** mới là đối tượng cần trao đổi, không phải địa chỉ con trỏ nội bộ tùy ý.

### 26.3. Async task có thể giữ dữ liệu sau request

Nếu một request tạo task nền và task còn giữ payload hoặc closure lớn, bộ nhớ có thể tồn tại lâu hơn khoảng thời gian handler trả response. Cần định nghĩa:

1. Task có được phép tiếp tục sau request không?
2. Ai sở hữu dữ liệu và có thể hủy task?
3. Có phải sao chép dữ liệu trước khi tách task không?
4. Nếu server dừng, nhiệm vụ có được lưu bền vững không?
5. Có giới hạn số task và byte đang chờ không?

Vòng đời dữ liệu là **một phần của kiến trúc xử lý đồng thời**, không chỉ là một chi tiết nhỏ của allocator.

## 27. Đồng thời: một đối tượng còn sống vẫn có thể bị truy cập sai

Tính hợp lệ của lifetime **không tự bảo đảm an toàn đồng thời**.

Ví dụ hai thread cùng cập nhật một biến chia sẻ mà không đồng bộ:

~~~text
Giá trị ban đầu: 10
Thread A: đọc 10
Thread B: đọc 10
Thread A: tính 11
Thread B: tính 11
Thread A: ghi 11
Thread B: ghi 11
Kết quả có thể: 11 (mất một lần tăng)
~~~

Không có con trỏ nào nhất thiết đã hết thời gian sống, nhưng hệ thống vẫn **sai logic**. Trong C/C++, data race trên những truy cập không nguyên tử có thể tạo **undefined behavior** theo mô hình bộ nhớ ngôn ngữ.

### 27.1. Vòng đời và đồng bộ phải thiết kế cùng nhau

Nếu một thread giải phóng đối tượng trong lúc thread khác còn truy cập, có thể xảy ra use-after-free. Cần cơ chế phù hợp như:

- Ownership rõ ràng, không cho thread khác dùng sau mốc giải phóng.
- Mutex, atomic, message passing hoặc cấu trúc đồng bộ.
- Reference counting đồng bộ khi hợp đồng thực sự yêu cầu shared ownership.
- Truyền dữ liệu bất biến hoặc chuyển ownership để giảm chia sẻ.

**Atomic reference count** giúp quản lý một phần vòng đời nhưng **không tự bảo vệ mọi phép sửa dữ liệu bên trong đối tượng**. Đó là hai vấn đề khác nhau.

### 27.2. Không dùng con trỏ tới buffer bị thay đổi mà không có hợp đồng

Một reader có thể có con trỏ/view tới buffer do writer quản lý. Nếu writer `realloc`, clear hoặc thay dữ liệu trong khi reader dùng, có thể xuất hiện lỗi lifetime hoặc data race. Cần quy tắc “ai được thay buffer, khi nào và dưới đồng bộ nào”.

## 28. Đo, phát hiện và phân loại sự cố bộ nhớ

Khi nghi có lỗi memory, hãy phân biệt:

- **Allocation failure/OOM**: không đủ khả năng cấp thêm bộ nhớ.
- **Memory leak thật**: vùng cấp phát không còn đường quản lý/giải phóng phù hợp.
- **Giữ dữ liệu quá lâu**: vẫn reachable nhưng không cần nữa (cache, closure, queue).
- **Fragmentation/allocator retention**: vùng nhớ đã giải phóng ở mức object nhưng chưa trả cho OS.
- **Use-after-free/out-of-bounds**: truy cập sai vùng nhớ, không thể sửa bằng cách chỉ tăng RAM.
- **Stack overflow**: vượt giới hạn stack, thường do đệ quy sâu hoặc đối tượng tự động lớn theo môi trường.

### 28.1. Công cụ kiểm tra phù hợp từng ngữ cảnh

| Môi trường | Nhóm công cụ có thể cân nhắc | Để điều tra |
| --- | --- | --- |
| C/C++ | AddressSanitizer (ASan) | Use-after-free, out-of-bounds và một số lỗi bộ nhớ |
| C/C++ | LeakSanitizer, Valgrind/Memcheck tùy nền tảng | Rò rỉ, truy cập không hợp lệ theo khả năng công cụ |
| C/C++ | UndefinedBehaviorSanitizer (UBSan) | Một số hành vi không xác định có thể kiểm tra lúc chạy |
| Python | `tracemalloc`, memory profiler, GC diagnostics | Nguồn allocation Python và giữ object |
| Java/JVM | Heap dump, profiler, GC logs | Object graph, retained size, GC pause |
| JavaScript | Heap snapshot, profiler của engine | Retaining path, listener/cache giữ object |
| Rust | Compiler/borrow checker, profiler, sanitizer theo toolchain hỗ trợ | Vòng đời và lỗi runtime nằm ngoài bảo đảm tĩnh |
| Hệ điều hành/container | RSS, page faults, cgroup metrics, OOM logs | Mức sử dụng tài nguyên thực tế |

**Giới hạn:** công cụ nào cũng chỉ phát hiện một tập lỗi trong những điều kiện nó quan sát được. ASan không chứng minh chương trình không còn lỗi; memory snapshot không tự xác định dữ liệu nào hữu ích về nghiệp vụ; một lần benchmark không chứng minh worst-case.

### 28.2. Truy vết một lần tăng RAM

Quy trình điều tra:

1. Ghi lại **workload** và thời điểm RAM bắt đầu tăng.
2. Phân biệt **số object sống**, **dung lượng allocator** và **RSS**.
3. Tìm **đường giữ tham chiếu** tới đối tượng lớn: cache, closure, queue, subscription.
4. Kiểm tra có giới hạn **TTL/max entries/max bytes** không.
5. Đối với mã unmanaged, kiểm tra mọi nhánh lỗi đã giải phóng đúng chưa.
6. Với dữ liệu không còn cần, thử xóa tham chiếu/đóng tài nguyên theo hợp đồng.
7. Đo lại trên workload tương đương và quan sát thời gian đủ dài.

Không nên gọi `gc.collect()` liên tục như một “cách sửa leak” nếu object vẫn reachable; cần sửa **nguyên nhân retention**.

## 29. Các bài học thiết kế từ một hệ thống giữ dữ liệu lâu

Giả sử một dịch vụ báo cáo cần lưu các kết quả phân tích học tập.

### 29.1. Thiết kế A — Giữ mọi kết quả trong bộ nhớ

~~~python
reports: dict[str, bytes] = {}

def save_report_in_memory(report_id: str, content: bytes) -> None:
    reports[report_id] = content
~~~

Ưu điểm: tra cứu trực tiếp thuận tiện khi tiến trình còn sống.

Rủi ro: số report và tổng byte có thể tăng mãi, không bền vững sau restart, có thể bị cạnh tranh đồng thời hoặc giới hạn RAM.

### 29.2. Thiết kế B — Lưu bền vững và giới hạn cache

Ví dụ khái niệm:

~~~text
API nhận yêu cầu
  -> Xác thực và kiểm tra
  -> Ghi report vào kho lưu trữ bền vững
  -> Lưu metadata/chỉ mục
  -> Có thể cache các report được truy cập gần đây
  -> Evict theo TTL/max bytes
  -> Khi request xong: giải phóng buffer tạm và trả connection về pool
~~~

Thiết kế B thêm chi phí I/O/triển khai, nhưng giải quyết yêu cầu **bền vững dữ liệu** và **giới hạn bộ nhớ** rõ hơn. Lựa chọn cụ thể cần xét giao dịch, tính nhất quán và độ trễ mà sản phẩm yêu cầu.

### 29.3. Ownership của dữ liệu khi tạo kết quả bất đồng bộ

Giả sử task nền cần `content` sau khi request kết thúc. Có thể:

- Chuyển ownership của một buffer độc lập cho task.
- Serialize dữ liệu vào hàng đợi bền vững trước khi request kết thúc.
- Giữ tham chiếu tới object theo cơ chế managed runtime nhưng **giới hạn số task**.

Không được chỉ giữ con trỏ tới **buffer tạm thời thuộc request** nếu buffer bị giải phóng khi request hoàn tất.

## 30. Sai lầm thường gặp về heap và thời gian sống

| Sai lầm | Hậu quả/điểm sai | Cách sửa |
| --- | --- | --- |
| “Heap bộ nhớ chính là binary heap” | Nhầm vùng lưu trữ với cấu trúc ưu tiên | Phân biệt thuật ngữ ngay từ đầu |
| “Biến cục bộ chắc chắn luôn nằm trên stack” | Bỏ qua compiler/runtime và tối ưu | Phân biệt scope, lifetime và nơi lưu vật lý |
| “Ra khỏi hàm thì mọi object được tạo đều chết” | Không hiểu kết quả trả về, closure, cache | Theo dõi owner/reference |
| “Con trỏ còn địa chỉ thì đối tượng còn sống” | Dangling pointer/use-after-free | Dùng quy tắc lifetime, không dựa vào số địa chỉ |
| “Trả `&local` trong C giống Go” | Sai ngữ nghĩa ngôn ngữ | Xét storage duration/escape rules |
| “`malloc` trả bộ nhớ đã là 0” | Đọc dữ liệu chưa khởi tạo | Gán rõ giá trị hoặc dùng API khởi tạo phù hợp |
| “`malloc(0)` luôn trả NULL” | Phụ thuộc triển khai | Xác định hợp đồng riêng cho kích thước 0 |
| “`realloc` thất bại thì vùng cũ mất” | Dễ mất con trỏ gây leak | Dùng con trỏ tạm, giữ vùng cũ khi thất bại |
| “`free(p)` đặt mọi alias thành NULL” | Alias vẫn trỏ vùng cũ | Thiết kế ownership và tránh alias nguy hiểm |
| “Cứ free hai lần cho chắc” | Double-free | Mỗi allocation có một trách nhiệm giải phóng hợp lệ |
| “Có GC thì chắc chắn không leak” | Cache/closure/listener vẫn giữ object | Giới hạn retention, tháo subscription |
| “GC sẽ đóng file đúng lúc” | Hết file descriptor/socket | `with`, RAII hoặc close tường minh |
| “Mọi shared_ptr đều tốt” | Chu trình ownership, overhead, khó quản lý | Dùng unique ownership khi có thể, weak reference đúng nơi |
| “`string_view` giữ dữ liệu sống” | View có thể dangling | Đảm bảo owner sống lâu hơn view |
| “`malloc` luôn O(1)” | Không có bảo đảm tổng quát | Xét allocator và workload |
| “Gọi free thì RSS phải giảm ngay” | Allocator có thể giữ trang | Phân biệt live objects, allocator và OS memory |
| “Con trỏ hợp lệ thì thao tác đa luồng an toàn” | Data race vẫn có thể xảy ra | Đồng bộ/ownership cho cả truy cập lẫn lifetime |
| “Địa chỉ heap dùng được ở tiến trình khác” | Không gian địa chỉ khác nhau | Serialize hoặc dùng IPC/shared memory có hợp đồng |
| “Để dữ liệu trong RAM thì restart vẫn còn” | Mất trạng thái khi tiến trình kết thúc | Lưu bền vững theo thiết kế |

## 31. Bài tập tự luyện

### Bài 1 — Heap nào?

Hãy phân biệt: (a) vùng nhớ được `malloc` cấp phát; (b) min-heap dùng để xử lý công việc ưu tiên. Một min-heap có thể được lưu bằng mảng cấp phát động không? Hai khái niệm có đồng nghĩa không?

### Bài 2 — Scope và lifetime

Cho hàm C `int *f(){ int x=42; return &x; }`. Hãy giải thích tên `x` có scope ở đâu, đối tượng `x` có thời gian sống đến khi nào, và vì sao caller không được dereference kết quả.

### Bài 3 — Caller sở hữu kết quả

Hãy viết hàm C tạo một `int` động với giá trị do caller cung cấp, trả `NULL` khi không thể cấp phát, và đoạn mã caller kiểm tra lỗi, sử dụng, giải phóng đúng một lần.

### Bài 4 — Hai lỗi khác nhau

Với một `int *p` trả về từ `malloc`, phân biệt:

1. Không bao giờ gọi `free(p)` và mất mọi tham chiếu.
2. Gọi `free(p)` rồi dereference `*p`.
3. Gọi `free(p)` hai lần.

Hãy gọi tên và giải thích rủi ro của từng trường hợp.

### Bài 5 — `realloc` an toàn

Vì sao nên dùng `tmp = realloc(p, size)` rồi kiểm tra trước khi thay `p`? Nếu `realloc` trả `NULL` cho kích thước dương, vùng cũ có còn thuộc caller không? Nếu thành công, caller có còn được dùng alias cũ không?

### Bài 6 — Overflow kích thước

Viết kiểm tra trước khi cấp phát `n * sizeof(double)`. Vì sao biểu thức `n > SIZE_MAX / sizeof(double)` phải được xét **trước** phép nhân? Đầu vào n = 0 được quy định thế nào trong API của bạn?

### Bài 7 — Closure Python

Hãy dự đoán kết quả:

~~~python
counter_1 = make_counter()
counter_2 = make_counter()
print(counter_1(), counter_1(), counter_2(), counter_1())
~~~

Đáp án: `1 2 1 3`. Giải thích vì sao hai closure giữ hai trạng thái độc lập dù những lời gọi tạo đã kết thúc.

### Bài 8 — Aliasing

Cho `a=[1,2]`, `b=a`, `c=a.copy()`. Sau `b.append(3)`, giá trị của a, b, c ra sao? Nếu a chứa **list con**, shallow copy có đủ tạo bản sao độc lập không?

### Bài 9 — Reference counting và chu trình

Vì sao hai đối tượng C++ cùng giữ `shared_ptr` tới nhau có thể không được hủy khi các owner bên ngoài biến mất? `weak_ptr` có vai trò gì? Một tracing GC có thể xử lý chu trình không reachable theo cách khác thế nào?

### Bài 10 — Rust và Go

Trong Rust, vì sao trả `&x` tới biến cục bộ tự động không hợp lệ trong ví dụ? `Box<i32>` giúp thay đổi mô hình ownership thế nào? Trong Go, vì sao `return &x` có thể hợp lệ, và tại sao không nên kết luận mọi `x` như vậy chắc chắn được cấp phát vật lý trên heap?

### Bài 11 — Vector và view

Một hàm C++ trả `std::string_view` tới một `std::string` được tạo cục bộ. Hãy tìm lỗi. Nếu trả `std::string` theo giá trị, điều gì thay đổi? Khi vector `push_back`, những con trỏ nào có thể bị vô hiệu?

### Bài 12 — Chi phí bộ nhớ

Một chương trình tạo 10 triệu đối tượng nhỏ. Vì sao “mỗi đối tượng có payload 16 byte” không có nghĩa RAM chính xác bằng 160 MB? Liệt kê những overhead và điều kiện có thể khiến chênh lệch lớn.

### Bài 13 — Đo bộ nhớ

Sau khi gọi `free` nhiều khối, RSS chưa giảm. Đây có chắc là memory leak không? Hãy mô tả cách phân biệt **object còn sống**, **allocator retention** và **dữ liệu không còn được dùng nhưng vẫn reachable**.

### Bài 14 — Tài nguyên ngoài RAM

Một hàm mở file, đọc một dòng rồi trả chuỗi. Hãy giải thích vì sao chuỗi có thể còn được dùng khi file đã đóng. Viết lại bằng `with` trong Python hoặc RAII trong C++.

### Bài 15 — Dữ liệu qua mạng

Vì sao không thể gửi `0x1234` — địa chỉ con trỏ của tiến trình A — rồi dùng trực tiếp làm địa chỉ dữ liệu trong tiến trình B? Hãy đề xuất phương án trao đổi bằng JSON, Protobuf hoặc shared memory có hợp đồng rõ.

### Bài 16 — Cache và GC

Một cache Python luôn thêm `report_id -> payload` nhưng không xóa. Vì sao gọi `gc.collect()` không nhất thiết giảm RAM? Đề xuất TTL, giới hạn byte hoặc chính sách loại bỏ.

### Bài 17 — Đồng thời

Một thread đang đọc buffer, thread khác giải phóng buffer ấy. Hãy giải thích rủi ro lifetime. Nếu không có giải phóng mà cả hai thread cùng sửa bộ đếm, có thể vẫn sai vì lý do nào?

### Bài 18 — Arena allocator

Giả sử một request tạo 100.000 đối tượng tạm trong arena. Việc giải phóng cả arena khi request kết thúc có lợi gì? Nếu một task nền giữ con trỏ tới một đối tượng trong arena, rủi ro là gì?

### Bài 19 — Kiểm tra hàm `build_ids`

Hãy theo dõi kết quả khi `count=0`, `count=5`, kích thước quá lớn và allocator trả `NULL`. Với mỗi trường hợp, caller có thể dùng `*out` ra sao, khi nào cần `free`?

### Bài 20 — Thiết kế service

Một dịch vụ API giữ buffer parse request, kết nối DB, một cache bài học và task nền để tổng hợp báo cáo. Hãy lập bảng **owner, vòng đời mong muốn, cơ chế cleanup và rủi ro giữ quá lâu** cho cả bốn loại tài nguyên.

### Bài 21 — Lựa chọn cấu trúc dữ liệu

Một chương trình cần duyệt 5 triệu bản ghi theo thứ tự. So sánh việc lưu dữ liệu trong một mảng liên tục và trong 5 triệu nút linked list về cấp phát, overhead và locality. Phân tích Big-O có đủ để kết luận tốc độ thực tế không?

### Bài 22 — Đọc báo cáo lỗi

Giả sử profiler cho thấy số object sống không tăng nhưng RSS tăng từng đợt; hoặc số object sống tăng cùng số entry trong cache. Hãy nêu hướng điều tra thích hợp và tránh kết luận thiếu căn cứ.

## 32. Checklist khi thiết kế và đánh giá vòng đời bộ nhớ

1. **Đang nói về heap nào?** Vùng cấp phát động hay cấu trúc binary heap?
2. **Đối tượng nào có thời gian sống gì?** Automatic, static, dynamically allocated hay managed object?
3. **Tên biến có scope ở đâu?** Có đang nhầm scope với lifetime không?
4. **Ai sở hữu đối tượng?** Một owner, shared ownership hay chỉ borrowed view?
5. **Đối tượng cần sống qua lời gọi hàm không?** Nếu có, cơ chế chuyển ownership/tham chiếu hợp lệ là gì?
6. **Có trả con trỏ/view tới đối tượng tự động sắp hết thời gian sống không?**
7. **Có kiểm tra lỗi cấp phát, overflow kích thước và n=0 không?**
8. **Mỗi allocation có đường giải phóng đúng một lần không?** Có lỗi trên nhánh early return/exception không?
9. **Có alias tiếp tục dùng sau khi owner free/reallocate/destroy không?**
10. **Managed runtime có giữ dữ liệu quá lâu không?** Cache, listener, closure, queue, task nền?
11. **Đã tách bộ nhớ và tài nguyên OS chưa?** File, socket, transaction, lock có cleanup tường minh không?
12. **Đồng thời có an toàn không?** Ai được sửa, ai được giải phóng, có data race không?
13. **Có giới hạn tổng RAM và peak memory không?** Đã tính overhead, allocator, stack, output chưa?
14. **Đã xét phân mảnh và locality chưa?** Nhiều object nhỏ hay buffer liên tục?
15. **Dữ liệu phải tồn tại sau restart không?** Nếu có, cần lưu bền vững, không phải giữ heap lâu hơn.
16. **Dữ liệu đi qua process/network thế nào?** Truyền giá trị bằng schema, không truyền con trỏ trần.
17. **Có kiểm thử với dữ liệu lớn và lỗi tài nguyên không?** Có thử allocation fail và huỷ task?
18. **Có công cụ phát hiện lỗi phù hợp không?** Sanitizer, heap profiler, runtime logs, OS metrics?
19. **Kết luận có dựa vào ngữ nghĩa ngôn ngữ không?** Tránh suy từ một lần chạy hoặc một sơ đồ bộ nhớ.
20. **Có ghi rõ những giả định chưa kiểm chứng?** Runtime, compiler, allocator, nền tảng, phiên bản?

## Ghi nhớ

- **Memory heap không phải binary heap.** Một bên là cơ chế/vùng cấp phát động; bên kia là cấu trúc dữ liệu ưu tiên.
- **Scope của tên** và **lifetime của đối tượng** khác nhau. Tên cục bộ kết thúc không đồng nghĩa đối tượng được trả về hoặc được capture bị hủy.
- Với **C**, `malloc` tạo vùng cấp phát có vòng đời độc lập với lời gọi hàm; caller phải kiểm tra lỗi và giải phóng theo hợp đồng. Trả `&local` tới đối tượng tự động rồi dereference sau khi hàm kết thúc là sai.
- **Ownership và alias** quyết định ai quản lý vòng đời và ai chỉ mượn dữ liệu. Sau `free`, destructor hoặc reallocation làm đối tượng/view mất hiệu lực, không được dùng lại con trỏ cũ.
- **Python/JavaScript** có đối tượng và closure tồn tại qua lời gọi nhờ tham chiếu/môi trường được runtime quản lý. GC không thể tự biết cache hay listener nào không còn cần về nghiệp vụ.
- **C++ RAII/smart pointer** và **Rust ownership/borrowing** giúp biểu đạt quản lý vòng đời; mỗi cơ chế có điều kiện, chi phí và giới hạn.
- **Bộ nhớ động** còn liên quan allocator, địa chỉ ảo, fragmentation, cache, peak RAM và giới hạn tài nguyên. Không đánh đồng `free` với RSS giảm ngay.
- **Đúng lifetime chưa đủ đúng hệ thống**: còn cần đồng bộ, an toàn truy cập, dọn tệp/socket/DB, tính bền vững dữ liệu và bảo mật.
- Luôn phân biệt **bảo đảm của ngôn ngữ** với **chi tiết tối ưu của compiler/runtime**. Khi cần kết luận về memory thực tế, hãy dùng phép đo và công cụ phù hợp.

**Câu hỏi tự kiểm tra:** Một hàm tạo buffer trong RAM, trả một tham chiếu cho caller, đồng thời đăng ký callback dùng buffer và gửi một task nền giữ lại buffer ấy. Khi nào buffer còn hợp lệ? Ai chịu trách nhiệm đóng các tài nguyên liên quan? Những alias nào có thể trở thành treo nếu bộ nhớ được giải phóng hoặc di chuyển? Bạn cần hợp đồng ownership, giới hạn retention và phép kiểm thử nào để chứng minh chương trình an toàn trên runtime cụ thể?

