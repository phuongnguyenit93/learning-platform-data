# An toàn bộ nhớ, lỗi truy cập và cơ chế giảm thiểu

Một chương trình đọc tệp ảnh, xử lý gói tin mạng hoặc giải mã dữ liệu nhị phân thường làm việc với những **vùng nhớ có kích thước và vòng đời cụ thể**. Chỉ cần một phép tính kích thước sai, một lần đọc vượt giới hạn hoặc một con trỏ tiếp tục được dùng sau khi đối tượng đã giải phóng, chương trình có thể trả kết quả sai, bị dừng đột ngột hoặc làm lộ và thay đổi dữ liệu ngoài ý muốn.

Ví dụ, nếu một bộ đệm chứa đúng 16 byte nhưng hàm cố ghi 17 byte, byte thứ 17 không “tự động” trở thành bộ nhớ hợp lệ chỉ vì máy có nhiều RAM. Với một số ngôn ngữ và môi trường, hành vi truy cập như vậy **không được bảo đảm**. Đôi khi chương trình crash; đôi khi lỗi không biểu hiện ngay; đôi khi dữ liệu ở vị trí khác bị hỏng. Chính sự không chắc chắn ấy khiến an toàn bộ nhớ là chủ đề vừa thuộc **tính đúng đắn chương trình**, vừa thuộc **an toàn thông tin**.

~~~text
                Dữ liệu từ tệp / mạng / người dùng
                               |
                               v
                    Parse và kiểm tra kích thước
                               |
                               v
               ┌────────────────────────────────┐
               │ Đối tượng trong bộ nhớ          │
               │                                │
               │   byte 0  byte 1  ... byte 15  │
               │   [  ...  VÙNG HỢP LỆ   ... ]  │
               └────────────────────────────────┘
                       |                   |
                   Truy cập hợp lệ       byte 16?
                       |                   |
                       v                   v
                   Đúng biên       Ngoài phạm vi đối tượng
                                           |
                            lỗi, crash, rò rỉ hoặc hỏng trạng thái
~~~

Bài **“An toàn bộ nhớ, lỗi truy cập và cơ chế giảm thiểu”** thuộc chương **An toàn thông tin** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Bài kết nối các nền tảng biểu diễn thông tin, logic, cấu trúc dữ liệu, thuật toán, độ phức tạp, con trỏ, quy trình thực thi, hệ điều hành và mạng với việc bảo vệ **tính bí mật, tính toàn vẹn và tính sẵn sàng** của phần mềm.

Nội dung tập trung vào **hiểu lỗi, viết mã an toàn, kiểm thử và phòng thủ nhiều lớp**. Các đoạn C, Rust, Python và lệnh biên dịch là ví dụ học tập trong môi trường được phép; chúng không nhằm xây dựng mã khai thác. Hành vi của lỗi truy cập bộ nhớ có thể khác giữa compiler, hệ điều hành, kiến trúc CPU và cấu hình bảo vệ, nên không suy kết quả bảo mật chỉ từ một lần chạy.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ý nghĩa **địa chỉ bộ nhớ**, byte, vùng nhớ, đối tượng, con trỏ, căn chỉnh, quyền truy cập và không gian địa chỉ ảo.
2. Phân biệt **stack, heap, vùng dữ liệu tĩnh, vùng mã** và vai trò của hệ điều hành trong ánh xạ/quyền trang nhớ.
3. Nêu khái niệm **memory safety** và phân biệt **spatial safety (đúng biên)** với **temporal safety (đúng vòng đời)**.
4. Nhận biết **out-of-bounds read/write**, lỗi off-by-one, buffer overflow/underflow, null dereference và invalid pointer.
5. Phân tích **use-after-free, dangling pointer, double free** cùng quy tắc ownership và lifetime.
6. Hiểu **uninitialized memory, invalid conversion, arithmetic overflow** trong phép tính kích thước và rủi ro của chuỗi kết thúc bằng NUL.
7. Phân biệt **undefined behavior**, crash, rò rỉ thông tin và một lỗ hổng có khả năng bị khai thác.
8. Xây dựng tiền điều kiện và bất biến an toàn cho các hàm nhận **pointer + length**, array, slice và buffer động.
9. Trình bày cách quản lý tài nguyên bằng **RAII, ownership, borrowing, scope, smart pointer** và các vùng cần `unsafe/FFI`.
10. Biết vai trò của **kiểm tra biên lúc chạy, type safety, garbage collection** và giới hạn của chúng.
11. Giải thích cơ chế giảm thiểu ở compiler/OS/hardware như **stack canary, ASLR, PIE, NX/DEP, W^X, guard page, CFI, shadow stack và bảo vệ allocator** ở mức nguyên lý.
12. Hiểu vì sao một mitigation chỉ **giảm xác suất hoặc hậu quả**, không tự sửa nguyên nhân logic.
13. Chọn công cụ phát hiện như **AddressSanitizer, UndefinedBehaviorSanitizer, MemorySanitizer, static analysis, fuzz testing và code review** trong phạm vi hỗ trợ.
14. Thiết kế kiểm thử cho độ dài 0, cực đại, input lỗi, tràn số, vòng đời đối tượng và tranh chấp đồng thời.
15. Áp dụng tư duy **defense in depth** để bảo vệ chương trình nhận dữ liệu không đáng tin cậy từ tệp/mạng.
16. Lập quy trình **triage → tái hiện → xác định nguyên nhân → sửa → regression test → triển khai → theo dõi** một lỗi an toàn bộ nhớ.
17. Đánh giá điểm giao với **data race, thread safety, TOCTOU, FFI và thư viện native**.
18. Phân biệt lỗi **memory leak** ảnh hưởng tài nguyên với lỗi truy cập ngoài biên/dùng sau giải phóng ảnh hưởng tính an toàn.
19. Tránh khẳng định quá mức như “bật ASLR là hết buffer overflow” hoặc “garbage collection ngăn mọi lỗi an toàn”.
20. Tự phân tích các tình huống và giải thích phương án phòng vệ có đánh đổi rõ ràng.

## 2. Mô hình nền: chương trình nhìn thấy bộ nhớ như thế nào?

### 2.1. Byte, địa chỉ và đối tượng

Trong mô hình thông dụng, bộ nhớ được đánh địa chỉ theo **byte**. Địa chỉ là cách một CPU/chương trình tham chiếu vùng nhớ theo cơ chế kiến trúc và hệ điều hành. Một **đối tượng** có vùng lưu trữ, kiểu, độ lớn, căn chỉnh và vòng đời. Cách diễn đạt chi tiết phụ thuộc ngôn ngữ.

Một biến kiểu `int` có thể chiếm nhiều byte; một mảng 16 phần tử `uint8_t` thường chiếm 16 byte trong C. Nhưng ta **không nên suy mọi kiến trúc có độ dài con trỏ, thứ tự byte hay căn chỉnh giống nhau**.

~~~text
Ví dụ: bộ đệm 8 phần tử byte

chỉ số:     0   1   2   3   4   5   6   7
          ┌───┬───┬───┬───┬───┬───┬───┬───┐
buffer:   │ A │ B │ C │ D │ E │ F │ G │ H │
          └───┴───┴───┴───┴───┴───┴───┴───┘

Vị trí hợp lệ cho 1 byte: 0 <= index < 8
index = 8: không có phần tử buffer[8]
~~~

Một con trỏ tới vùng chứa n phần tử có thể được dùng với các phép toán hợp lệ theo ngôn ngữ; không phải mọi địa chỉ số học có vẻ nằm trong RAM đều được phép dereference.

### 2.2. Không gian địa chỉ ảo của tiến trình

Trong nhiều hệ điều hành hiện đại, một tiến trình làm việc với **địa chỉ ảo**. Hệ điều hành và phần cứng quản lý ánh xạ địa chỉ ảo sang trang bộ nhớ vật lý hoặc tài nguyên backing khác, cùng quyền đọc/ghi/thực thi.

Một sơ đồ khái quát:

~~~text
Không gian địa chỉ ảo của một tiến trình
+--------------------------------------------+
| Những vùng được ánh xạ (shared libraries)  |
|                                            |
| Stack của thread / vùng stack khác         |
|                                            |
| Khu vực heap / memory allocator            |
|                                            |
| Data và BSS (biến tĩnh/toàn cục)           |
|                                            |
| Code / read-only data / các mapping khác   |
+--------------------------------------------+
      ↕ trang và quyền do OS/CPU quản lý
Bộ nhớ vật lý / thiết bị / backing storage
~~~

**Không xem sơ đồ này là thứ tự địa chỉ bắt buộc**: bố trí thật thay đổi theo OS, binary, ASLR, kiến trúc và runtime. Heap cũng có thể gồm nhiều arena/mapping, stack có thể có nhiều thread, và vùng memory-mapped file không nhất thiết nằm trong một “khối duy nhất”.

### 2.3. Stack

**Stack** thường được dùng cho activation records của lời gọi hàm, biến tự động và một số thông tin điều khiển, tùy ABI và tối ưu hóa compiler.

~~~c
int sum_two(int a, int b) {
    int total = a + b;
    return total;
}
~~~

Có thể hình dung `total` là biến cục bộ của lần gọi, nhưng compiler có thể giữ nó trong thanh ghi và tối ưu bỏ vùng nhớ stack. Vì vậy **mô hình stack là cách suy luận về phạm vi/vòng đời**, không phải lời hứa mỗi biến C đều có một ô stack.

Một con trỏ tới biến tự động không được tiếp tục dereference sau khi lifetime tương ứng kết thúc.

### 2.4. Heap

**Heap** là cách nói thông dụng về các vùng lưu trữ cấp phát động do allocator/runtime quản lý. C có `malloc/free`, C++ có `new/delete` hoặc RAII containers, Rust có `Box/Vec`, ngôn ngữ managed có bộ cấp phát và thu gom rác.

~~~c
#include <stdlib.h>

void example(void) {
    int *values = malloc(4 * sizeof *values);
    if (values == NULL) {
        return;
    }

    values[0] = 10;
    values[1] = 20;

    free(values);
    values = NULL;
}
~~~

Đoạn này kiểm tra lỗi cấp phát, dùng chỉ số hợp lệ và giải phóng theo đúng cặp API. Đặt con trỏ thành NULL sau `free` **chỉ bảo vệ biến con trỏ ấy**, không tự vô hiệu hóa các alias khác có thể còn giữ địa chỉ cũ.

### 2.5. Segment không phải ranh giới an toàn của mọi đối tượng

Một vùng heap được ánh xạ và có quyền ghi không có nghĩa mọi byte trong trang ấy thuộc một đối tượng do bạn sở hữu. **Spatial memory safety** quan tâm phạm vi **đối tượng**, không chỉ phạm vi trang memory có quyền write.

Ví dụ bộ đệm 16 byte nằm cùng trang với một đối tượng khác; ghi byte thứ 17 có thể không gây page fault vì trang vẫn được ghi, nhưng nó vẫn **ngoài biên đối tượng** và là lỗi.

### 2.6. Quyền của trang nhớ

Một trang có thể được gắn quyền đọc, ghi, thực thi theo cơ chế OS/CPU. Nếu chương trình truy cập một địa chỉ không được ánh xạ hoặc trái quyền trang, hệ điều hành có thể gửi tín hiệu/ngoại lệ, làm chương trình kết thúc hoặc xử lý theo runtime.

Tuy vậy, **không có crash không chứng minh truy cập hợp lệ**. Lỗi trong cùng trang còn ánh xạ có thể không bị cơ chế bảo vệ trang phát hiện.

## 3. Định nghĩa an toàn bộ nhớ và hai chiều chính

### 3.1. Spatial safety: chỉ truy cập vùng hợp lệ

Một chương trình spatially safe không đọc/ghi ra ngoài **phạm vi đối tượng/vùng được phép** theo mô hình ngôn ngữ và runtime. Ví dụ:

- Đọc `array[5]` khi chỉ có phần tử 0–4.
- Ghi quá byte cuối của buffer.
- Truy cập trước đầu buffer bằng chỉ số âm trong ngữ cảnh không hợp lệ.
- Dùng length lớn hơn dung lượng thực.

Có thể gọi các biểu hiện là **out-of-bounds read/write**, buffer overflow/underflow. Đọc ngoài biên có thể làm lộ dữ liệu hoặc gây crash; ghi ngoài biên có thể phá dữ liệu/trạng thái.

### 3.2. Temporal safety: chỉ dùng đối tượng trong lifetime

Một chương trình temporally safe không dereference con trỏ đến đối tượng **chưa bắt đầu hoặc đã kết thúc vòng đời**.

Ví dụ:

- Dùng con trỏ sau `free` → *use-after-free*.
- Trả con trỏ tới biến cục bộ rồi dereference ở caller → dangling stack pointer.
- Giải phóng cùng allocation hai lần qua alias → double free.
- Đọc qua reference tới vùng đã bị reallocate và invalidated → stale pointer.

### 3.3. Tính khởi tạo và tính hợp lệ của giá trị

Ngoài spatial/temporal safety, cần quan tâm:

- **Uninitialized read:** dùng dữ liệu chưa được khởi tạo hợp lệ.
- **Invalid pointer:** con trỏ sai/căn chỉnh sai, hoặc không hợp lệ để dereference.
- **Invalid type representation:** diễn giải byte thành giá trị kiểu mà ngôn ngữ không cho phép.
- **Integer overflow/cast:** phép tính kích thước sai dẫn tới cấp phát thiếu rồi ghi quá biên.

Các loại lỗi có thể kết hợp; ví dụ tràn số trong `count * sizeof(Element)` có thể tạo **buffer quá nhỏ** và dẫn tới out-of-bounds write sau đó.

### 3.4. Memory safety và memory leak

**Memory leak** là việc bộ nhớ/tài nguyên được giữ mà không thể hoặc không được giải phóng khi không cần, dẫn tới tăng tài nguyên. Một leak có thể làm hệ hết bộ nhớ và mất khả dụng, nhưng **không đồng nghĩa** truy cập ngoài biên hoặc UAF.

Ngược lại, chương trình giải phóng đầy đủ mọi allocation vẫn có thể có buffer overflow. Hai tiêu chí cần kiểm tra riêng.

### 3.5. Hậu quả đối với CIA

Trong mô hình bảo mật, cùng một lỗi có thể ảnh hưởng:

| Tính chất | Ví dụ hậu quả có thể |
|---|---|
| **Confidentiality (bí mật)** | Đọc nhầm vùng chứa dữ liệu riêng tư rồi đưa vào output/log |
| **Integrity (toàn vẹn)** | Ghi ngoài biên làm thay đổi dữ liệu hoặc cấu trúc quản lý |
| **Availability (sẵn sàng)** | Crash, lặp crash hoặc hết tài nguyên khiến dịch vụ ngừng |
| **Correctness (độ đúng)** | Chương trình trả kết quả sai âm thầm mà chưa biểu hiện lỗi bảo mật |

Mức độ tác động thực tế phụ thuộc đường đi input, quyền của process, các ranh giới tin cậy và biện pháp giảm thiểu. **Không phải mọi crash đều là khả năng chạy mã tùy ý**, cũng không được suy ngược rằng crash chỉ là vấn đề ổn định vô hại.

### 3.6. “Một địa chỉ có thể đọc được” không có nghĩa “được phép đọc”

Ở C/C++, nhiều loại truy cập không hợp lệ có **undefined behavior (UB)** dù hệ điều hành vẫn ánh xạ và cho phép đọc trang đó. UB là khái niệm của hợp đồng ngôn ngữ/compiler; page fault là kết quả của cơ chế phần cứng/OS. Hai khái niệm không tương đương.

### 3.7. Các lớp kiểm soát

~~~text
Thiết kế API & dữ liệu
  ↓
Kiểu, ownership, lifetime và range checks
  ↓
Compiler/static analysis/sanitizers
  ↓
Runtime/allocator và guard
  ↓
OS/CPU page permissions, ASLR, execution control
  ↓
Sandbox, least privilege, monitoring và phục hồi
~~~

Càng phòng từ thiết kế/ngôn ngữ, càng giảm số lỗi tới được các lớp sau. Các mitigation thấp hơn có vai trò **hạn chế hậu quả khi lỗi vẫn tồn tại**.

## 4. Con trỏ, mảng và hợp đồng truy cập trong C

C là ngôn ngữ tốt để quan sát các hợp đồng vùng nhớ vì nó cho phép lập trình viên thao tác pointer/length trực tiếp. Những ví dụ dưới đây **chỉ nên chạy trong môi trường học tập được phép**.

### 4.1. Mảng không tự kiểm tra chỉ số tại runtime

~~~c
#include <stddef.h>

int sum_array(const int *values, size_t n, int *out) {
    if (out == NULL || (n > 0 && values == NULL)) {
        return 0;
    }

    int sum = 0;
    for (size_t i = 0; i < n; ++i) {
        /* Giả định tổng không vượt miền giá trị int. */
        sum += values[i];
    }

    *out = sum;
    return 1;
}
~~~

Hàm chỉ an toàn nếu **caller thật sự cung cấp một vùng có ít nhất n phần tử int hợp lệ** và tổng không tràn signed int. Việc có đối số `n` không tự chứng minh caller đã đưa đúng kích thước.

Muốn robust hơn, cần xét **overflow phép cộng** hoặc dùng kiểu/cách tính đáp ứng miền giá trị thực. Quan trọng là chỉ số `i < n` đúng về mặt logic, và hợp đồng vùng nhớ phải khớp.

### 4.2. Pointer + length là một cặp hợp đồng

Một API mẫu:

~~~c
int copy_bytes(
    unsigned char *dst, size_t dst_capacity,
    const unsigned char *src, size_t src_length
);
~~~

Những tiền điều kiện tối thiểu:

- `dst` trỏ tới vùng ghi được có ít nhất `dst_capacity` byte.
- `src` trỏ tới vùng đọc được có ít nhất `src_length` byte.
- `src_length <= dst_capacity`.
- Vòng đời hai vùng còn hiệu lực suốt phép copy.
- Quy tắc **vùng nhớ chồng lấp** phải được nêu rõ; `memcpy` không dùng được với vùng chồng lấp, trong khi `memmove` có hợp đồng cho phép.
- Nếu có output length, hàm phải quy định chính xác số byte thực sự ghi.

### 4.3. Một hàm copy có kiểm tra cơ bản

~~~c
#include <stddef.h>
#include <string.h>

int copy_bytes(
    unsigned char *dst,
    size_t dst_capacity,
    const unsigned char *src,
    size_t src_length
) {
    if (src_length > dst_capacity) {
        return 0;
    }

    if (src_length == 0) {
        return 1;
    }

    if (dst == NULL || src == NULL) {
        return 0;
    }

    /* Hợp đồng: hai vùng không được chồng lấp. */
    memcpy(dst, src, src_length);
    return 1;
}
~~~

Hàm tránh việc copy nhiều byte hơn dung lượng đích **theo dữ liệu được khai báo**, nhưng **không thể kiểm chứng con trỏ có thật sự trỏ tới vùng lớn như caller nói hay không**. Nó cũng yêu cầu vùng không overlap. Nếu overlap hợp lệ theo nghiệp vụ, chọn `memmove` và hợp đồng tương ứng.

### 4.4. Truy cập một phần tử cuối

Nếu buffer có `n` phần tử, chỉ số hợp lệ là \(0,1,\dots,n-1\) khi \(n>0\).

Điều kiện vòng lặp:

~~~c
for (size_t i = 0; i < n; ++i) {
    /* xử lý phần tử i */
}
~~~

khác:

~~~c
for (size_t i = 0; i <= n; ++i) {
    /* sai với truy cập array[i] nếu chỉ có n phần tử */
}
~~~

Lỗi `<=` thay vì `<` là một **off-by-one** kinh điển. Trong C, có thể tạo một pointer **one-past-the-end** hợp lệ trong ngữ cảnh được phép, nhưng **không dereference** pointer đó.

### 4.5. Không trả con trỏ tới biến cục bộ

~~~c
/* Ví dụ phản mẫu: không được sử dụng kết quả. */
int *invalid_result(void) {
    int local = 42;
    return &local;  /* Trở thành dangling sau khi hàm kết thúc. */
}
~~~

Cách an toàn hơn là **trả giá trị**:

~~~c
int answer(void) {
    return 42;
}
~~~

Hoặc caller cấp vùng output với vòng đời rõ ràng. Một trình biên dịch có thể cảnh báo phản mẫu, nhưng không nên chỉ dựa vào cảnh báo nếu codebase có nhiều đường alias phức tạp.

### 4.6. Con trỏ không kèm chứng nhận dung lượng

Từ một `char *p`, C không có cách tổng quát đáng tin để tìm **kích thước đối tượng được cấp phát**. `sizeof p` cho kích thước bản thân con trỏ, không cho độ dài buffer mà nó trỏ tới. Cần lưu/truyền chiều dài/capacity đúng từ nơi sở hữu allocation.

### 4.7. Không cho rằng all-zero bytes luôn là mọi giá trị hợp lệ

Các kiểu dữ liệu có hợp đồng biểu diễn khác nhau theo ngôn ngữ/ABI. Ghi byte 0 vào một struct rồi coi mọi thành viên có thể dùng hợp lệ trong mọi kiến trúc là giả định nguy hiểm. Với C thông dụng có những bảo đảm riêng về các kiểu số, nhưng pointer/enum/bitfield, padding, representation và FFI cần được xét theo hợp đồng cụ thể. Khởi tạo bằng cú pháp kiểu hoặc constructor phù hợp thường rõ hơn.

### 4.8. Một bug có thể không xuất hiện ở lần chạy này

Nếu chương trình có UB, compiler được phép tối ưu dựa trên giả định chương trình tuân thủ quy tắc. Kết quả có thể thay đổi giữa build debug/release, tối ưu hóa, CPU và dữ liệu. Vì vậy không đủ nói “trên máy tôi chạy được”; phải **loại bỏ điều kiện truy cập bất hợp lệ từ mã nguồn và kiểm thử**.

## 5. Lỗi ngoài biên và tính toán kích thước

### 5.1. Out-of-bounds read và write

**Out-of-bounds read** là đọc dữ liệu ngoài phạm vi đối tượng; có thể gây crash, trả giá trị sai hoặc lộ dữ liệu không thuộc về kết quả. **Out-of-bounds write** là ghi ngoài đối tượng; có thể phá dữ liệu hay trạng thái nội bộ.

| Lỗi | Tình huống thường gặp | Hậu quả có thể |
|---|---|---|
| Đọc cuối buffer | `index >= length` | Sai kết quả, rò rỉ byte, crash |
| Ghi cuối buffer | `write_count > capacity` | Hỏng dữ liệu lân cận |
| Đọc/ghi trước đầu | Chỉ số âm, phép trừ sai | Truy cập vùng không thuộc đối tượng |
| Parse bản ghi thiếu byte | Chưa kiểm tra độ dài header | Đọc vượt input |
| Dùng length từ file trực tiếp | Không giới hạn miền, sai kiểu | Đọc/ghi ngoài biên |
| Cấp phát thiếu | Overflow khi nhân số phần tử | Buffer nhỏ hơn lượng dữ liệu xử lý |

Không có crash không có nghĩa truy cập hợp lệ; ranh giới đối tượng nhỏ hơn ranh giới trang OS và compiler có thể khai thác các giả định ngôn ngữ.

### 5.2. Off-by-one ở C string

Trong C, chuỗi kết thúc bằng NUL `'\0'` cần thêm một byte sau phần dữ liệu văn bản. Nếu có 8 byte nội dung, cần tối thiểu 9 byte để lưu đúng C string:

\[
\text{required capacity}=\text{content bytes}+1.
\]

**Số byte UTF-8 không giống số ký tự hiển thị**; một ký tự có thể mã hóa bởi nhiều byte. Capacity để cấp phát phải theo byte thực sự, không theo độ dài giao diện khi không có phép chuyển đổi.

### 5.3. Ví dụ sao chép chuỗi với capacity rõ

~~~c
#include <stddef.h>
#include <string.h>

int copy_c_string(
    char *dst, size_t dst_capacity,
    const char *src, size_t src_len
) {
    if (dst == NULL || src == NULL ||
        dst_capacity == 0 || src_len >= dst_capacity) {
        return 0;
    }

    /* Giả định src chứa ít nhất src_len byte,
       dst có dst_capacity byte và hai vùng không overlap. */
    memcpy(dst, src, src_len);
    dst[src_len] = '\0';
    return 1;
}
~~~

Kiểm tra `src_len >= dst_capacity` bảo đảm còn chỗ cho NUL mà không phải tính `src_len + 1` trước — phép cộng đó có thể overflow khi length cực lớn. Hàm chưa thể xác minh con trỏ thực sự có dung lượng đã khai báo, và `memcpy` không an toàn khi vùng chồng lấp; hợp đồng caller vẫn cần rõ.

### 5.4. Không dùng strlen trên bytes không có NUL

`strlen` cần chuỗi NUL-terminated tồn tại trong vùng nhớ đọc được. Một packet nhị phân dài 32 byte không nhất thiết có byte NUL; gọi `strlen(packet)` để tìm length có thể đọc vượt input.

Với file/network binary, dùng **pointer + explicit byte length** hoặc kiểu slice/container theo ngôn ngữ.

### 5.5. Kiểm tra độ dài trước khi trừ

Giả sử message có header dài `header_size`, chứa `payload_len` trong input `input_len`. Trước khi đọc cần xác minh:

\[
\text{header\_size}\le\text{input\_len}
\]

rồi:

\[
\text{payload\_len}\le\text{input\_len}-\text{header\_size}.
\]

Nếu chưa kiểm tra `header_size <= input_len`, phép trừ unsigned `input_len - header_size` có thể underflow thành số rất lớn. Không được suy “đã so sánh với remaining nên an toàn” nếu remaining được tính sai.

### 5.6. Kiểm tra tràn phép nhân trước khi cấp phát

Cho `count` phần tử kiểu `int`:

\[
\text{bytes}=\text{count}\cdot\text{sizeof(int)}.
\]

~~~c
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>

int *alloc_array(size_t count) {
    if (count == 0 || count > SIZE_MAX / sizeof(int)) {
        return NULL;
    }
    return malloc(count * sizeof(int));
}
~~~

Mẫu này đặt policy không cấp phát khi count=0; điều đó khác với việc nói count=0 là lỗi trong mọi API. Cần phân biệt “mảng rỗng hợp lệ” và “cấp phát thất bại” trong contract trả kết quả. Với hệ thật, còn phải giới hạn **memory budget** ngoài kiểm tra overflow.

### 5.7. Kiểm tra phép cộng có header và NUL

Muốn tính \(total=h+p+1\) trên kiểu `size_t`, kiểm tra trước:

~~~c
#include <stdint.h>
#include <stddef.h>

int checked_total(size_t h, size_t p, size_t *out) {
    if (out == NULL || h > SIZE_MAX - p) {
        return 0;
    }
    size_t subtotal = h + p;
    if (subtotal == SIZE_MAX) {
        return 0;
    }
    *out = subtotal + 1;
    return 1;
}
~~~

Tránh dùng “tính xong rồi xem có bị âm không”: với unsigned wrap, kết quả có thể rất nhỏ; với signed overflow trong C, bản thân phép tính có thể đã là UB.

### 5.8. Signed/unsigned conversion

Một `int length=-1` khi chuyển sang `size_t` có thể trở thành giá trị rất lớn. Cần kiểm tra **miền hợp lệ trước khi chuyển kiểu** rồi mới tính capacity; dùng một đơn vị length thống nhất (byte, phần tử, code point).

### 5.9. Không tràn số vẫn có thể làm hết RAM

Một input yêu cầu cấp phát 8 GiB có thể vừa `size_t` trên nền 64-bit nhưng quá lớn cho service. Parser ảnh/nén cũng có thể có đầu vào nhỏ giải nén ra lượng dữ liệu khổng lồ. Nên giới hạn **kích thước, số phần tử, chiều sâu lồng nhau, tỉ lệ nén và thời gian xử lý** theo nghiệp vụ và nguồn không tin cậy.

### 5.10. Byte, Unicode code point và grapheme

Giới hạn “50 ký tự hiển thị” khác giới hạn “50 byte”. Một chuỗi UTF-8 có thể gồm code points đa byte hoặc nhiều code points biểu thị một grapheme; cắt chuỗi tại byte tùy ý có thể làm hỏng encoding. Phần tính toán cấp phát phải dùng **số byte đã mã hóa**, còn validation nghiệp vụ cần chọn đơn vị đúng.

## 6. Lỗi vòng đời: use-after-free, double free và con trỏ treo

### 6.1. Lifetime là một điều kiện truy cập

Một con trỏ có thể chứa địa chỉ có vẻ hợp lệ nhưng object đã hết lifetime. **Temporal memory safety** yêu cầu không dereference đối tượng sau khi giải phóng/kết thúc vòng đời.

### 6.2. Use-after-free

~~~c
#include <stdlib.h>

void example(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) {
        return;
    }
    *p = 7;
    free(p);
    /* Không dereference p sau free. */
}
~~~

Nếu code dùng `*p` sau `free(p)`, đó là **use-after-free (UAF)**. Vùng địa chỉ chưa bị OS thu hồi không làm đối tượng đã free trở lại hợp lệ.

### 6.3. Dangling pointer và alias

~~~c
int *p = malloc(sizeof *p);
int *alias = p;
if (p != NULL) {
    free(p);
    p = NULL;
}

/* alias có thể vẫn giữ địa chỉ allocation đã free. */
~~~

Đặt `p=NULL` chỉ thay một biến; alias vẫn trỏ tới object đã hết lifetime. Vì vậy “luôn đặt NULL sau free” hữu ích ở phạm vi biến nhưng **không thay quy tắc ownership khi có nhiều alias**.

### 6.4. Double free

~~~text
allocate A
P -> A, Q -> A
free(P)  => A hết lifetime
free(Q)  => lỗi double free
~~~

Hệ quản lý cấp phát có thể phát hiện và dừng chương trình, nhưng không nên dựa vào việc “có hoặc không crash” như bằng chứng an toàn.

### 6.5. Memory leak khác UAF

**Memory leak** là tài nguyên không còn được giải phóng/tìm thấy theo policy, làm tăng sử dụng RAM theo thời gian. Nó có thể gây mất khả dụng nhưng không đồng nghĩa UAF/OOB. Một chương trình quản lý mọi allocation không leak vẫn có thể ghi ngoài biên.

### 6.6. Realloc và invalidation

`realloc` có thể di chuyển đối tượng; sau khi thành công, không được tiếp tục dùng pointer/alias cũ dù giá trị số của địa chỉ có vẻ giống. Một pattern giảm lỗi:

~~~c
#include <stdint.h>
#include <stdlib.h>

int grow_ints(int **data, size_t count) {
    if (data == NULL || count == 0 ||
        count > SIZE_MAX / sizeof **data) {
        return 0;
    }

    int *new_data = realloc(*data, count * sizeof **data);
    if (new_data == NULL) {
        return 0; /* Owner vẫn giữ allocation cũ. */
    }
    *data = new_data;
    return 1;
}
~~~

Hàm không khởi tạo phần tử mới, không kiểm soát alias và chỉ mô tả một phần contract. Caller phải biết số phần tử đã khởi tạo, dừng dùng mọi view cũ sau realloc thành công và chịu trách nhiệm `free` sau cùng.

### 6.7. Ownership và borrowing

- **Owner** chịu trách nhiệm quản lý lifetime/release.
- **Borrowed view/pointer** chỉ hợp lệ khi đối tượng còn sống và không bị invalidated.
- **Transfer ownership** chuyển trách nhiệm cho bên nhận; bên gửi không còn tự free.
- **Shared ownership** cần cơ chế tham chiếu/phân quyền vòng đời.
- **Weak reference** không giữ đối tượng sống, phải kiểm tra trước khi sử dụng.

C++ có RAII/smart pointers; Rust đặt ownership/borrowing vào hệ thống kiểu cho phần mã safe; C cần API contract và kỷ luật rõ.

### 6.8. Stack pointers và callback bất đồng bộ

Một callback giữ pointer tới request buffer rồi chạy sau khi handler đã giải phóng buffer có thể UAF. Hãy chuyển ownership, tạo bản sao theo giới hạn hoặc giữ lifetime bằng cấu trúc tham chiếu phù hợp, **không dựa vào giả định callback thường chạy nhanh**.

### 6.9. Use-after-scope và use-after-return

Không chỉ heap mới có lifetime: pointer tới biến trong block con có thể invalid sau block ấy; pointer tới biến tự động trong hàm có thể invalid sau return. Cần xét **scope** và thời điểm kết thúc đối tượng, không chỉ việc có gọi `free` hay không.

### 6.10. Một owner rõ tốt hơn nhiều đường free

Nếu nhiều nhánh error handling cùng gọi free trên cùng buffer, double-free hoặc leak dễ xuất hiện. Hướng thiết kế là **một quy tắc cleanup rõ**, cặp acquire/release cân bằng, RAII hoặc structured cleanup trong C, và kiểm thử cả đường lỗi.

## 7. Null, uninitialized memory, representation và format string

### 7.1. Null dereference

Một con trỏ NULL không trỏ tới đối tượng hợp lệ. Dereference NULL là lỗi; OS có thể gây crash nhưng hành vi cụ thể phụ thuộc ngữ cảnh/ngôn ngữ/runtime.

~~~c
#include <stddef.h>

int read_first(const int *values, size_t count, int *out) {
    if (out == NULL || values == NULL || count == 0) {
        return 0;
    }
    *out = values[0];
    return 1;
}
~~~

Hàm chỉ an toàn khi caller thật sự cung cấp ít nhất một phần tử `int` hợp lệ. Kiểm tra `p != NULL` không tự bảo vệ lifetime, biên hoặc pointer provenance.

### 7.2. Uninitialized read

Đọc giá trị chưa được khởi tạo hợp lệ có thể gây UB, dữ liệu rác hoặc lộ byte từ vùng nhớ cũ theo hoàn cảnh. Không được giả định bộ nhớ mới cấp luôn bằng 0 khi dùng `malloc`.

~~~c
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>

int alloc_zeroed_array(size_t count, int **out) {
    if (out == NULL || count == 0 ||
        count > SIZE_MAX / sizeof(int)) {
        return 0;
    }

    int *p = calloc(count, sizeof *p);
    if (p == NULL) {
        return 0;
    }
    *out = p;
    return 1;
}
~~~

`calloc` cấp phát và khởi tạo byte theo hợp đồng. Tuy nhiên không thay thế việc xây dựng invariant hợp lệ của các loại object phức tạp/FFI; vẫn cần xác định số phần tử sống và người chịu trách nhiệm giải phóng.

### 7.3. Padding và gửi dữ liệu qua mạng

Một `struct` trong C có thể chứa **padding bytes** do quy tắc căn chỉnh. Gửi nguyên `sizeof(struct)` byte qua mạng có thể làm lộ bytes không thuộc dữ liệu nghiệp vụ, và layout/endianness/ABI có thể khác giữa thiết bị.

Nên **serialize từng trường theo định dạng rõ ràng**, xác định độ dài, byte order, phiên bản và giá trị hợp lệ. Không dựa vào memory layout cục bộ như một định dạng mạng ổn định.

### 7.4. Invalid representation và type confusion

Diễn giải một vùng byte như một object thuộc kiểu khác không phù hợp có thể vi phạm alignment, lifetime, strict aliasing hoặc invariant kiểu. Ép kiểu chỉ để compiler hết cảnh báo **không làm vùng nhớ biến thành đối tượng hợp lệ**.

Với dữ liệu từ file/network, cần deserialize theo parser kiểm tra biên, range, version và semantic constraints trước khi dựng object.

### 7.5. Integer overflow cũng có thể trở thành lỗi truy cập

Một phép tính `count * stride + header` nếu overflow có thể tạo total quá nhỏ, làm buffer cấp phát thiếu rồi ghi quá biên. Signed integer overflow trong C có thể là UB; unsigned overflow theo modulo không tự là UB nhưng vẫn có thể sai nguy hiểm khi dùng làm length.

Tư duy đúng: **kiểm tra trước khi cộng/nhân và giới hạn số byte tối đa**, không chỉ kiểm tra giá trị sau phép tính.

### 7.6. Dữ liệu không đáng tin làm format string

Các hàm như `printf` diễn giải ký hiệu trong chuỗi định dạng để quyết định cách sử dụng đối số. Truyền input không đáng tin trực tiếp làm format string là lỗi kiểu **format string vulnerability**.

Ví dụ an toàn hơn:

~~~c
#include <stdio.h>

void log_user_text(const char *user_text) {
    if (user_text != NULL) {
        printf("%s", user_text);
    }
}
~~~

Ở đây chuỗi format cố định, input là dữ liệu. Thực tế còn cần hạn chế độ dài, xử lý ký tự xuống dòng/log injection, encoding và tránh log secrets.

### 7.7. Zero, NULL và dữ liệu hợp lệ khác nhau

- **NULL pointer:** không có object được trỏ tới.
- **Pointer hợp lệ đến buffer 0 byte hoặc slice rỗng:** không có phần tử để dereference nhưng có thể là giá trị hợp lệ theo API.
- **Byte toàn số 0:** không tự là một object hợp lệ cho mọi kiểu/ABI.
- **Uninitialized:** chưa có giá trị có thể dùng theo quy tắc.
- **String rỗng:** C string `""` chứa byte NUL, không đồng nghĩa pointer NULL.

Thiết kế API phải làm rõ những trường hợp này. Khi NULL được dùng để báo lỗi, cũng cần cách biểu diễn “kết quả rỗng nhưng hợp lệ”.

### 7.8. Không lấy “không crash” làm kiểm định an toàn

Một parser có thể đọc vài byte ngoài biên nhưng vẫn nằm trong trang memory được ánh xạ và không crash; lỗi có thể chỉ hiện ra ở production với layout khác. Test process vẫn chạy không đủ; cần xét **hợp đồng kích thước/vòng đời** và dùng công cụ hỗ trợ.

## 8. Tranh chấp đồng thời và vòng đời của dữ liệu

### 8.1. Data race

Trong C/C++, nếu hai thread truy cập cùng object đồng thời, ít nhất một thao tác ghi, không có quan hệ đồng bộ/happens-before hợp lệ và không dùng atomic phù hợp, có thể xuất hiện **data race** gây UB.

Một bug chỉ xuất hiện khi các thread xen kẽ theo thứ tự hiếm không trở thành “không có bug” vì test chạy một lần thành công.

### 8.2. Atomic counter không bảo vệ toàn bộ object

Một biến đếm kiểu atomic có thể được increment đúng dưới cạnh tranh, nhưng điều đó không bảo vệ con trỏ trỏ tới vùng đã free. Thread A có thể giữ pointer tới object còn Thread B giải phóng nó; dùng atomic flag không đủ nếu không có **giao thức ownership/lifetime đồng bộ**.

Các kỹ thuật có thể bao gồm lock bảo vệ lifetime, reference counting đúng, epoch-based reclamation hoặc hazard pointers, tùy yêu cầu và đội ngũ. Chúng có invariant riêng và cần kiểm chứng.

### 8.3. TOCTOU (*time-of-check to time-of-use*)

Thread A kiểm tra vùng nhớ hợp lệ, Thread B thay đổi/free trước khi A dùng:

~~~text
Thread A                         Thread B
check buffer.valid = true
                                 free/replace buffer
read buffer.data                  (pointer có thể treo)
~~~

Điều kiện từng đúng **lúc check** không chắc còn đúng **lúc use**. Cần giữ lock/ownership/snapshot qua cả hai bước, hoặc dùng API nguyên tử có bảo vệ invariant.

### 8.4. Resize và invalidated reference

Một vector/container có thể di chuyển allocation khi tăng capacity. Pointer/reference/iterator cũ có thể bị invalid ngay cả khi cùng thread. Với nhiều thread, concurrent mutation và truy cập thiếu đồng bộ càng nguy hiểm.

Phải đọc **quy tắc iterator invalidation** của loại container cụ thể, không suy từ việc biến pointer không bị thay số.

### 8.5. Callback và cancellation

Một asynchronous task giữ borrowed pointer, còn owner bị cancel/destroy trước khi task xong có thể UAF. Cần chuyển ownership, giữ token/lifetime, phối hợp cancellation và tránh callback chạy sau khi resource đã release.

**Không được dựa vào thứ tự thời gian “thường thấy”** của scheduler như một bảo đảm.

### 8.6. Thread safety không thay business correctness

Một collection memory-safe có thể tránh OOB/UAF nhưng hai thread vẫn làm **lost update** về nghiệp vụ nếu cùng đọc rồi ghi đè một tổng. Ngược lại, một thuật toán nghiệp vụ đúng trên một thread có thể unsafe khi callback chạy muộn. Tính an toàn bộ nhớ, đồng bộ và đúng nghiệp vụ có giao thoa nhưng không đồng nhất.

### 8.7. ThreadSanitizer và giới hạn

**ThreadSanitizer (TSan)** có thể phát hiện nhiều data races trong build có instrumentation trên nền được hỗ trợ. Một lần chạy sạch không chứng minh hết race, vì một interleaving hiếm có thể chưa được thực thi. Một số sanitizer không thể kết hợp trực tiếp trong cùng binary, nên cần pipeline phù hợp.

### 8.8. Lock cũng cần hợp đồng

Một mutex chỉ giúp nếu **mọi đường truy cập** đều tuân thủ cùng giao thức, lock còn sống và không có đường callback giữ alias dùng sau khi unlock/lifetime kết thúc. Một lock được đặt quanh một câu SELECT/chỉ kiểm tra condition mà thao tác use sau đó không khóa vẫn có thể gặp TOCTOU.

## 9. Từ lỗi bộ nhớ đến rủi ro bảo mật: phân tích mà không suy diễn

### 9.1. Nguồn input không đáng tin

Dữ liệu do người dùng hoặc hệ ngoài kiểm soát có thể đi qua:

~~~text
Tệp / network packet / API payload / ảnh / archive
                           |
                           v
                     Parser/decoder
                           |
                      Dữ liệu nội bộ
                           |
                           v
                  Database / cache / output
~~~

Lỗ hổng bộ nhớ trở nên đặc biệt quan trọng khi dữ liệu không đáng tin **có thể kích hoạt đường code lỗi** ở một process có quyền truy cập dữ liệu quan trọng.

### 9.2. Ranh giới tin cậy và quyền của process

Một lỗi trong phần mềm chỉ đọc file offline có bề mặt tấn công khác một lỗi trong service public Internet có quyền ghi database. Đánh giá cần xét:

- Input có bị điều khiển bởi attacker không?
- Có cần đăng nhập/đặc quyền để đưa input tới parser không?
- Đường code vulnerable có thể được chạy từ xa không?
- Process chạy dưới tài khoản/quyền nào?
- Có sandbox, resource quota và network egress restrictions không?
- Hậu quả có thể là crash, rò rỉ hay sửa dữ liệu?

Không khẳng định tất cả OOB đều cho phép chạy mã tùy ý; đó là một **khả năng phụ thuộc nhiều điều kiện**, không phải hệ quả tự động.

### 9.3. OOB read và tính bí mật

Một out-of-bounds read có thể kéo byte ngoài phạm vi dự kiến vào thông tin trả về. Nếu byte đó chứa dữ liệu của request khác, giá trị nhạy cảm hoặc cấu trúc nội bộ, rủi ro có thể ảnh hưởng **confidentiality**.

Phòng vệ gốc: check mọi độ dài trước đọc, serialize chỉ dữ liệu được phép, không để uninitialized bytes vào output, hạn chế quyền process. ASLR có thể làm layout khó đoán hơn nhưng **không thay boundary checks**.

### 9.4. OOB write và tính toàn vẹn

Ghi ngoài biên có thể thay đổi trạng thái object hoặc metadata. Hậu quả có thể khó dự đoán do UB; khả năng khai thác phụ thuộc layout, quyền nhớ, compiler và các cơ chế bảo vệ. Phòng vệ tốt nhất là **không cho ghi ngoài buffer ngay từ code/language**, không kỳ vọng một canary bắt mọi dạng ghi sai.

### 9.5. Use-after-free và tính thời gian

Nếu đối tượng đã được free rồi allocator tái dùng vùng nhớ cho một đối tượng khác, pointer treo có thể tham chiếu dữ liệu hoàn toàn khác với ý định ban đầu. Điều này có thể tạo lỗi dữ liệu hoặc rủi ro bảo mật; nhưng việc tái sử dụng địa chỉ và hậu quả cụ thể thay đổi theo allocator/workload.

Phòng vệ gồm ownership/lifetime, vùng mã safe, sanitizer, hardened allocator và review các đường async/callback.

### 9.6. Stack overflow theo hai nghĩa

Cần phân biệt:

- **Stack buffer overflow:** ghi quá biên một buffer có lifetime stack.
- **Stack exhaustion/stack overflow do đệ quy sâu:** tiêu thụ quá nhiều stack và chạm guard/giới hạn tài nguyên.

Hai hiện tượng có thể đều gây crash nhưng **nguyên nhân và biện pháp sửa khác nhau**. Với đệ quy sâu, kiểm soát depth hoặc chuyển sang thuật toán iterative có cấu trúc dữ liệu heap phù hợp; với stack buffer OOB, sửa bound/capacity.

### 9.7. Denial-of-service và resource exhaustion

Một parser không OOB vẫn có thể tiêu tốn CPU/RAM bất thường do input cực lớn hoặc thuật toán độ phức tạp xấu. **Memory safety không đồng nghĩa availability được bảo đảm**; cần quotas, max depth, timeouts, backpressure và giới hạn số công việc đồng thời.

### 9.8. Mức độ khẩn cấp của lỗi

Một lỗi memory-safety reachable qua mạng với quyền cao cần ưu tiên khác một lỗi chỉ tồn tại trong một công cụ thử nghiệm không nhận input ngoài. Tuy nhiên tránh hạ thấp vì không tái hiện được exploit: **crash reproducible trên input không tin cậy đã là tín hiệu nghiêm túc** cần triage và sửa theo rủi ro.

### 9.9. Không gán tên lỗ hổng dựa chỉ vào thông báo crash

Một stack trace có `SIGSEGV`, access violation hoặc abort có thể do NULL, UAF, OOB, race hay invariant bị phá từ trước. Cần xác định **thao tác truy cập đầu tiên không hợp lệ và nguồn dữ liệu**; “dòng crash” có thể chỉ là nơi hậu quả lộ ra, không phải nơi lỗi bắt đầu.

### 9.10. Phòng vệ nhiều lớp

| Lớp | Vai trò |
|---|---|
| Thiết kế/đặc tả | Ranh giới input và ownership rõ |
| Code/kiểu ngôn ngữ | Ngăn truy cập sai ở nơi bắt đầu |
| Compiler/static checker | Phát hiện một số lỗi trước hoặc khi build |
| Runtime/sanitizer | Phát hiện truy cập bất hợp lệ khi test |
| Allocator/OS/CPU | Phát hiện/hạn chế một số hậu quả còn lại |
| Process sandbox | Hạn chế quyền khi lỗi bị kích hoạt |
| Monitoring/incident response | Phát hiện, ngăn lan rộng và khôi phục |

**Các lớp hỗ trợ nhau nhưng không thay thế việc sửa root cause.**

## 10. Các cơ chế giảm thiểu phổ biến ở compiler và hệ điều hành

### 10.1. Stack canary

Một số compiler có thể đặt **giá trị bảo vệ (canary)** cạnh vùng dữ liệu điều khiển trong một số stack frame. Trước khi trả khỏi hàm, code kiểm tra canary; nếu phát hiện thay đổi, chương trình có thể abort thay vì tiếp tục một đường thực thi không đáng tin.

Giới hạn:

- Không bảo vệ mọi write ngoài biên, đặc biệt heap/global hay các trường không đi qua canary.
- Có thể không bắt lỗi chỉ đọc ngoài biên.
- Chỉ phát hiện **một số kiểu hỏng stack** ở điểm kiểm tra, không thay boundary checks.
- Tùy compiler, build flags và loại function mới được instrument.

### 10.2. NX/DEP và W^X

**Non-executable memory (NX/DEP)** giúp đánh dấu một số vùng dữ liệu không được phép thực thi như mã. **W^X** là nguyên tắc tránh những vùng vừa writable vừa executable trong trạng thái vận hành bình thường.

Cơ chế này **giảm một lớp hậu quả**, không ngăn OOB/UAF, không ngăn mọi dạng chuyển hướng luồng điều khiển và không sửa lỗi logic. Những runtime cần JIT có thể phải chuyển quyền trang theo policy an toàn.

### 10.3. ASLR

**Address Space Layout Randomization (ASLR)** thay đổi vị trí một số mapping/stack/heap/library giữa những lần chạy, làm layout khó đoán hơn. Hiệu quả phụ thuộc entropy, kiến trúc, OS, PIE và các leak khác.

ASLR **không ngăn đọc/ghi ngoài biên**, và không bảo đảm mọi vùng đều ngẫu nhiên như nhau. Nó là mitigation, không phải thay thế kiểm tra memory safety.

### 10.4. PIE

**Position-Independent Executable (PIE)** cho phép executable có thể được đặt ở địa chỉ tải thay đổi để kết hợp ASLR cho phần mã chính. PIE và ASLR là hai khái niệm liên quan nhưng khác: PIE là tính chất build; ASLR là cơ chế bố trí chạy của OS/runtime.

### 10.5. Guard page

Một số runtime/OS có thể đặt **trang không được ánh xạ hoặc không có quyền truy cập** ở gần stack/arena để phát hiện truy cập vượt một ranh giới trang.

Giới hạn lớn là **độ hạt trang**: một lỗi OOB nhỏ trong cùng trang vẫn có thể không chạm guard. Guard page hữu ích cho một số overflow/exhaustion, không đủ để bảo vệ từng object byte-level.

### 10.6. Stack protector và mã không build cùng cấu hình

Một binary được biên dịch với stack protector không bảo đảm thư viện native/plug-in tải vào có cùng cờ build. Cần có **build policy thống nhất, kiểm chứng binary và cập nhật dependencies**. Không suy tên compiler flags của một module nói lên toàn bộ tiến trình.

### 10.7. Bảng tổng quan

| Cơ chế | Bảo vệ chủ yếu | Không bảo đảm |
|---|---|---|
| Bound/slice check | Truy cập theo chỉ số trong phạm vi | Không giải quyết mọi lifetime/logic |
| Stack canary | Phát hiện một số hỏng stack frame | Không bắt mọi heap/UAF/OOB |
| NX/DEP | Hạn chế thực thi từ vùng dữ liệu | Không ngăn memory corruption |
| W^X | Giảm vùng vừa ghi vừa thực thi | Không ngăn dữ liệu bị phá |
| ASLR | Làm địa chỉ/layout ít dự đoán | Không ngăn ghi ngoài biên |
| PIE | Cho phép đổi vị trí mã chính | Không tự là một sandbox |
| Guard page | Bắt một số truy cập qua biên trang | Không bắt OOB trong cùng trang |
| Least privilege | Giảm blast radius process bị lỗi | Không sửa memory bug |

Không có hàng nào trong bảng nghĩa là “đã bật thì an toàn tuyệt đối”.

## 11. Những cơ chế giảm thiểu nâng cao và giới hạn của chúng

### 11.1. Control-Flow Integrity (CFI)

**CFI** là nhóm kỹ thuật hạn chế đường đi điều khiển của chương trình theo một mô hình các đích hợp lệ, thường tập trung vào một số loại nhảy/gọi gián tiếp. Nó có thể giúp giảm hậu quả của một số lỗi làm hỏng dữ liệu điều khiển, nhưng hiệu quả tùy **compiler instrumentation, tập module được bảo vệ, metadata, chính sách target và runtime**.

CFI không chứng minh dữ liệu nghiệp vụ không bị ghi đè và không thay thế memory safety. Một lỗi sửa biến trạng thái quan trọng mà không thay đổi luồng điều khiển vẫn có thể nguy hiểm.

### 11.2. Shadow stack

**Shadow stack** lưu một bản sao thông tin return address hoặc chuỗi điều khiển cần bảo vệ tách khỏi stack dữ liệu thông thường, theo cơ chế phần cứng hoặc phần mềm được hỗ trợ. Khi có sai lệch, runtime/hardware có thể phát hiện.

Shadow stack bảo vệ một loại mục tiêu luồng điều khiển, không tự ngăn OOB read, UAF hay sửa dữ liệu không thuộc điều khiển. Cần phần mềm/OS/CPU tương thích và cơ chế quản lý context switch/signal theo nền tảng.

### 11.3. Hardware-enforced control flow

Một số CPU cung cấp những tính năng như **Intel CET** (ví dụ shadow stack, indirect branch tracking theo khả năng cấu hình) hoặc cơ chế tương tự của các kiến trúc khác. Chúng cần tích hợp với OS, compiler, loader và binary tương ứng.

Không nên coi tên một tính năng CPU là bằng chứng **mọi process** thực sự được bảo vệ; phải kiểm cấu hình được bật trong môi trường chạy thật.

### 11.4. Pointer Authentication (PAC)

Một số nền tảng ARM có thể dùng **Pointer Authentication Codes** để phát hiện một số sửa đổi không hợp lệ của con trỏ được ký theo ngữ cảnh. PAC có ranh giới hỗ trợ và threat model riêng, phụ thuộc cách compiler/OS sử dụng.

PAC không phải phép chứng minh pointer luôn thuộc đúng object/lifetime, cũng không tự chặn mọi data-only memory corruption.

### 11.5. Memory Tagging Extension (MTE)

Một số phần cứng/OS hỗ trợ **memory tagging**, gắn tag cho vùng nhớ và pointer rồi kiểm tra sự tương thích khi truy cập theo độ hạt nhất định. Điều này có thể giúp phát hiện **một số** truy cập ngoài biên hoặc use-after-free, tùy granularity, tag reuse, chế độ kiểm tra và hệ thống.

Tag trùng ngẫu nhiên hoặc lỗi trong cùng granule có thể hạn chế khả năng phát hiện. MTE không thay full bounds/lifetime proof; hiệu quả cần đo theo workload và cấu hình thực tế.

### 11.6. Hardened allocator

Allocator tăng cường bảo vệ có thể dùng canary/metadata checks, delayed reuse (*quarantine*), randomization, guard pages hoặc cấu trúc dữ liệu khó bị hỏng hơn. Nó có thể phát hiện hoặc làm khó một số lỗi, nhưng đổi lấy overhead CPU/RAM và không chặn mọi OOB/UAF.

**Quarantine** giữ vùng đã free trong một khoảng trước khi tái sử dụng có thể giúp phát hiện UAF trong test, nhưng không bảo đảm một pointer treo trở nên an toàn.

### 11.7. Fortified library functions

Một số toolchain hỗ trợ bổ sung kiểm tra kích thước cho các hàm thư viện khi **compiler biết kích thước đối tượng** ở điểm gọi (thường được gắn với các tùy chọn fortify). Điều này giúp bắt một số trường hợp copy vượt buffer.

Nếu kích thước không được biết, con trỏ mang contract sai, hoặc đường code không đi qua API được instrument, bảo vệ có giới hạn. Không xem fortify là lý do được bỏ qua length validation.

### 11.8. RELRO và bảo vệ cấu trúc nạp động

Một số tùy chọn liên kết như **RELRO** giúp làm read-only các vùng dữ liệu liên quan tới linker/loader sau giai đoạn khởi tạo ở những cấu hình thích hợp. Mục tiêu là giảm những vị trí trạng thái nhạy cảm có thể bị sửa sau khởi tạo.

Chúng không làm toàn bộ heap/global object thành immutable và không sửa root cause của một phép ghi ngoài biên.

### 11.9. Sanitizer trong test không đồng nghĩa mitigation production

**ASan/UBSan/MSan** chủ yếu giúp phát hiện lỗi khi **code đã được instrument và đường lỗi được thực thi**. Chạy sanitizer build trong CI có thể phát hiện vấn đề sớm, nhưng không mặc định một production binary không instrument sẽ được bảo vệ giống vậy.

Một số sanitizer/hardening mode có thể có chi phí lớn, tương tác runtime hoặc khác biệt bảo mật. Không triển khai sanitizer như một biện pháp duy nhất mà chưa hiểu mục tiêu và giới hạn.

### 11.10. Sandboxing và giới hạn quyền

Dù memory bug chưa được ngăn hoàn toàn, process chạy với **least privilege**, filesystem permissions, network egress limits, syscall filtering, container/isolation theo threat model có thể giảm hậu quả khi sự cố xảy ra.

Sandbox cũng cần hardening/update và ranh giới đúng. Chạy trong container **không phải bằng chứng không thể ảnh hưởng host hoặc dịch vụ khác**.

### 11.11. Không cộng những tỷ lệ bảo vệ như xác suất độc lập

Nhiều mitigation chồng lớp không đồng nghĩa bảo đảm tổng thể “99,999% an toàn”. Lỗi có thể đi qua ranh giới chung hoặc một cấu hình sai vô hiệu nhiều lớp. Cần **threat model, kiểm chứng thực tế, regression tests và monitoring**, không lấy tên tính năng bảo vệ để tính độ an toàn tùy tiện.

## 12. Ngôn ngữ an toàn bộ nhớ và ownership

Một hướng hiệu quả là chọn **ngôn ngữ/kiểu dữ liệu làm các trạng thái truy cập sai khó biểu diễn hoặc bị chặn**. Những quyết định này giúp phòng lỗi từ gốc thay vì chỉ phát hiện hậu quả.

### 12.1. C và C++: quyền kiểm soát cao, trách nhiệm lớn

C/C++ có thể thao tác pointer, memory layout và allocator trực tiếp; điều này phục vụ hệ thống cần hiệu năng/ABI/hardware interface, nhưng cũng cho phép nhiều đường lỗi nếu code vi phạm tiền điều kiện.

C++ cung cấp công cụ giảm rủi ro:

- `std::vector`, `std::array`, `std::string` giữ kích thước và quản lý allocation.
- `std::span` diễn đạt một view có pointer và length theo contract.
- `std::unique_ptr` thể hiện ownership đơn nhất; `std::shared_ptr` chia sẻ ownership với chi phí/quy tắc riêng.
- RAII đảm bảo destructor/release theo scope, giúp xử lý nhánh lỗi.
- API `at()` của một số container có kiểm tra biên, khác với `operator[]` thường không tự có runtime bounds check.

Các công cụ này **giảm lớp lỗi**, không tự cứu mọi raw pointer, iterator invalidation, data race hoặc lifetime bug qua API unsafe.

### 12.2. RAII: tài nguyên gắn với lifetime object

~~~cpp
#include <vector>
#include <cstddef>
#include <stdexcept>

int first_or_default(const std::vector<int>& values) {
    if (values.empty()) {
        return 0;
    }
    return values.at(0);
}
~~~

Ở đây `std::vector` quản lý allocation; `at(0)` kiểm tra biên theo giao diện container; reference `values` vẫn cần caller bảo đảm lifetime hợp lệ trong lúc gọi. Không có `malloc/free` thủ công trong hàm nên giảm nguy cơ leak/double-free do đường return.

### 12.3. Rust: ownership và borrowing trong safe code

Ví dụ:

~~~rust
fn sum_bytes(data: &[u8]) -> u64 {
    data.iter().map(|&x| u64::from(x)).sum()
}

fn main() {
    let bytes = vec![1_u8, 2, 3, 4];
    assert_eq!(sum_bytes(&bytes), 10);

    match bytes.get(10) {
        Some(value) => println!("value={value}"),
        None => println!("index ngoài phạm vi"),
    }
}
~~~

- `Vec<u8>` giữ dữ liệu và dung lượng.
- `&[u8]` là slice có thông tin length và borrow.
- `get(index)` trả `Option`, giúp xử lý chỉ số không hợp lệ mà không dereference OOB.
- Compiler kiểm tra nhiều quy tắc ownership/lifetime, không cho các pattern UAF trong safe Rust theo mô hình bảo đảm.

### 12.4. Rust không đồng nghĩa toàn bộ chương trình không có bug

Safe Rust không loại bỏ:

- Logic sai, phân quyền sai, kết quả sai.
- Resource exhaustion và denial-of-service.
- Deadlock hoặc race nghiệp vụ (dù ngôn ngữ ngăn nhiều data races trong safe code).
- Việc xử lý input không giới hạn.
- Lỗi trong `unsafe` blocks, FFI hoặc native libraries được gọi.
- Sai lầm từ thư viện/bên ngoài không tuân thủ contract an toàn.

**Bảo đảm phụ thuộc vào phần safe code và soundness của các unsafe abstractions bên dưới.**

### 12.5. Garbage collection

Trong ngôn ngữ managed như Java, C# hoặc Python thông thường, GC quản lý nhiều object lifetimes nên giảm khả năng UAF/double-free từ code managed bình thường. Các container có bounds checks hoặc exceptions khi truy cập sai chỉ số.

Nhưng GC không tự giải quyết:

- Giữ reference quá lâu khiến RAM tăng (*logical memory leak*).
- Lỗi logic hoặc sai phân quyền.
- FFI/native extension có memory bug.
- Race giữa thread/process và concurrency correctness.
- Object tài nguyên ngoài bộ nhớ (file/socket) cần close/dispose theo contract.

### 12.6. Python: IndexError thay vì OOB tùy ý

~~~python
def first_or_none(values: list[int]) -> int | None:
    return values[0] if values else None


assert first_or_none([]) is None
assert first_or_none([7, 8]) == 7
~~~

Với kiểu danh sách và interpreter thông thường, truy cập chỉ số ngoài phạm vi gây `IndexError` thay vì cho phép đọc/ghi byte tùy ý trong vùng nhớ lân cận. Nhưng nếu một Python extension viết bằng C có lỗi memory safety, toàn process vẫn có thể bị ảnh hưởng.

### 12.7. Khả năng kiểm soát lỗi và chi phí

Ngôn ngữ có runtime checks, GC hoặc borrow checker có tradeoff khác nhau về hiệu năng, ergonomics, công cụ, footprint và khả năng tích hợp legacy. Quyết định lựa chọn nên dựa trên **threat model, phạm vi native code, năng lực đội ngũ, yêu cầu vận hành** thay vì khẳng định “ngôn ngữ X luôn an toàn hơn trong mọi tiêu chí”.

### 12.8. Bảng đối chiếu

| Môi trường | Hỗ trợ giảm lỗi | Vùng cần đặc biệt chú ý |
|---|---|---|
| C | API rõ pointer/length, static/dynamic tools | Manual lifetime, bounds, arithmetic, UB |
| C++ hiện đại | RAII, containers, smart pointers, spans | Raw pointer, invalidated iterators, races, FFI |
| Rust safe | Borrow checker, slice checks, types | Unsafe abstraction, FFI, logic/resource limits |
| Java/C# | Managed memory, array bounds checks | Native interop, resource lifecycle, logic/races |
| Python managed | Container bounds checks, GC/reference management | C extensions, unbounded input, logic |
| WASM runtime | Sandboxed linear memory theo runtime và host policy | Host calls, shared memory, module/runtime bugs |

Cột “hỗ trợ” không phải chứng chỉ cho toàn sản phẩm. Phải xét thư viện, compiler, runtime và các ranh giới không an toàn.

## 13. FFI, ABI và thư viện native: nơi các giả định gặp nhau

### 13.1. FFI là gì?

**Foreign Function Interface (FFI)** cho phép mã ở một ngôn ngữ gọi hàm/đối tượng từ ngôn ngữ khác. Ví dụ Python gọi thư viện C, Rust gọi thư viện native, Java qua JNI hoặc C# P/Invoke.

FFI có thể đưa memory corruption vào ứng dụng vốn dùng ngôn ngữ managed nếu code native bị lỗi.

### 13.2. Các hợp đồng phải rõ

- Kiểu, kích thước, signedness và alignment của các tham số.
- Layout struct và calling convention theo ABI.
- Pointer nullability và tính hợp lệ.
- Buffer length/capacity và đơn vị tính.
- Lifetime: ai cấp phát, ai giải phóng, khi nào được giữ pointer.
- Có được callback bất đồng bộ sau khi caller return không.
- Thread affinity, locking và reentrancy.
- Trường hợp lỗi: return code, exception, ownership khi fail.
- Encoding văn bản và NUL termination.

Một signature chỉ ghi `char *data` không thể hiện đủ tất cả hợp đồng.

### 13.3. Ai cấp phát thì ai giải phóng?

Trong một số FFI, giải phóng bằng allocator không tương thích với nơi cấp phát có thể gây lỗi. Không mặc định `free()` ở bên A hợp lệ cho mọi pointer do runtime B cấp.

Mẫu thiết kế là API có cặp rõ:

~~~text
library_create_buffer(...) → pointer + length
library_release_buffer(pointer) → chính thư viện giải phóng
~~~

Hoặc caller cấp vùng để thư viện chỉ ghi trong capacity được truyền. Hợp đồng phải nêu trường hợp lỗi, null và thời điểm release.

### 13.4. Không giữ pointer sang GC-managed data tùy ý

Một runtime GC có thể di chuyển hoặc giải phóng đối tượng khi không còn reference hợp lệ. Nếu chuyển pointer của managed object tới native code lưu lại lâu hơn lời gọi, cần dùng cơ chế pinning/handle/copy theo runtime để bảo vệ lifetime. **Không suy một địa chỉ tạm thời là ổn định vĩnh viễn**.

### 13.5. Callback vượt vòng đời

Một C library nhận callback và context pointer rồi gọi từ thread khác sau khi hàm đăng ký return. Caller phải bảo đảm context còn sống, đồng bộ truy cập và có **unregister/shutdown handshake** trước khi giải phóng. Quên bước này là nguồn UAF khó tái hiện.

### 13.6. ABI không thay validation

Ngay cả khi struct layout trùng, dữ liệu từ mạng/file vẫn có thể malformed. Không đọc byte không tin cậy bằng cast raw pointer thành struct mà bỏ qua length/endian/range/version validation.

### 13.7. Dependency updates và supply chain

Một thư viện native được cập nhật có thể sửa memory bug, thay ABI hoặc giới hạn input. Cần pin version thích hợp, theo dõi advisory, chạy regression/sanitizer tests cho boundary code và kiểm tra behavior sau upgrade. Không copy thư viện lạ/không kiểm chứng vào process quyền cao chỉ để xử lý một file format.

## 14. Thiết kế parser nhị phân an toàn từ đầu

Một parser nhận bytes từ tệp/mạng là ví dụ điển hình của ranh giới dữ liệu không tin cậy. Cách tiếp cận tốt là **kiểm tra chiều dài trước mọi lần đọc, giới hạn domain và không giả định padding/layout**.

### 14.1. Định dạng giả định

Giả sử một message có:

~~~text
Offset 0: 1 byte phiên bản; bắt buộc = 1
Offset 1: 1 byte số phần tử; tối đa 16
Offset 2: mỗi phần tử gồm 2 byte unsigned big-endian
Tổng chiều dài cần thiết = 2 + count * 2
Không cho byte dư ngoài định dạng
~~~

Đây là định dạng giả định để luyện thiết kế parser, không phải protocol mạng thực.

### 14.2. Parser C kiểm tra chiều dài

~~~c
#include <stddef.h>
#include <stdint.h>

enum { MAX_ITEMS = 16 };

int parse_two_byte_values(
    const uint8_t *data, size_t len,
    uint16_t *out, size_t out_capacity,
    size_t *out_count
) {
    if (data == NULL || out_count == NULL || len < 2) {
        return 0;
    }
    if (data[0] != 1) {
        return 0;
    }

    size_t count = data[1];
    if (count > MAX_ITEMS || count > out_capacity) {
        return 0;
    }

    /* Vì count <= 16, phép nhân count * 2 luôn nhỏ.
       Kiểm tra độ dài chính xác trước khi đọc tiếp. */
    size_t expected = 2 + count * 2;
    if (len != expected) {
        return 0;
    }
    if (count > 0 && out == NULL) {
        return 0;
    }

    for (size_t i = 0; i < count; ++i) {
        size_t pos = 2 + i * 2;
        out[i] = (uint16_t)(
            ((uint16_t)data[pos] << 8) |
            (uint16_t)data[pos + 1]
        );
    }

    *out_count = count;
    return 1;
}
~~~

Điều kiện an toàn phụ thuộc **caller thực sự cung cấp data dài ít nhất len và out chứa out_capacity phần tử ghi được**. Parser không thể tự xác minh kích thước allocation từ raw pointer. Trong ứng dụng, nên dùng kiểu slice/span hoặc API owner quản lý byte buffer để giảm nguy cơ truyền length sai.

### 14.3. Tại sao kiểm tra phiên bản?

Không xác nhận version có thể khiến parser dùng layout cũ cho message mới, đọc trường tại offset sai. Nếu định dạng tiến hóa, cần handler theo version hoặc từ chối có kiểm soát; không “thử parse như version 1” khi đầu vào không rõ.

### 14.4. Tại sao giới hạn count?

Giới hạn count vừa ngăn kích thước vượt miền parser, vừa giảm nguy cơ input kích hoạt cấp phát/xử lý quá lớn. Với định dạng lớn, cần checked multiplication; ở đây count tối đa 16 nên phép nhân `count * 2` được chứng minh nhỏ và không overflow.

### 14.5. Byte order và alignment

Parser đọc từng byte rồi ghép big-endian, thay vì cast `data + 2` thành `uint16_t *`. Cách ghép này tránh phụ thuộc vào byte order của host và tránh yêu cầu alignment của pointer 16-bit tại offset bất kỳ.

### 14.6. Kiểm tra output capacity

Hàm kiểm `count <= out_capacity` trước khi ghi. Nếu count=0, cho phép out=NULL; nếu count>0, yêu cầu out khác NULL. Đây là **hợp đồng dữ liệu rỗng** rõ hơn so với cấm mọi input có 0 phần tử.

### 14.7. Không đọc/trả kết quả một phần khi input sai

Ở ví dụ này, mọi điều kiện format/length được kiểm tra trước vòng lặp. Nếu message sai, hàm không ghi một nửa mảng output. Với parser nhiều tầng hơn, có thể dùng local temporary result, commit output sau khi validate toàn phần hoặc thiết kế trạng thái lỗi có thể rollback.

### 14.8. Không giới hạn an toàn bằng một parser thành công

Ngay cả parser có bound checks đúng, phần code tiêu thụ output có thể dùng index sai, truyền borrowed pointer qua async task hoặc cộng tổng gây overflow. Kiểm tra an toàn cần chạy **suốt chuỗi xử lý**, không chỉ ở cổng nhận input.

### 14.9. Tính đúng của parser có thể diễn đạt bằng bất biến

Trước khi đọc tại vị trí `pos` và `pos+1`, điều kiện cần:

\[
0 \le pos,\quad pos+1 < len.
\]

Từ count <= 16, len=2+2*count và i<count, suy ra:

\[
pos=2+2i,\qquad pos+1=3+2i < 2+2count=len.
\]

Đây là ví dụ **dùng lý luận toán học chứng minh phạm vi truy cập**, kết nối kiến thức logic/thuật toán với security.

### 14.10. Biên giới tiếp theo: logic nghiệp vụ

Nếu `uint16_t` đọc được biểu diễn “số lượng sản phẩm”, giá trị 65.535 có thể hợp lệ về **memory bounds** nhưng vô lý về nghiệp vụ. Sau parse cần kiểm tra **miền giá trị, quan hệ trường, quyền người gửi và hạn mức tài nguyên**, không chỉ tránh OOB.

## 15. Phát hiện lỗi: compiler warnings, sanitizer và phân tích tĩnh

Không một công cụ nào thấy mọi lỗi. Một pipeline tốt kết hợp **suy luận về contract, phân tích tĩnh, kiểm thử động và quan sát thực tế**.

### 15.1. Compiler warnings

Bật warning thích hợp giúp phát hiện nhiều lỗi sớm: chuyển kiểu nguy hiểm, hàm thiếu return, format string không đúng đối số, con trỏ tới local, biến chưa khởi tạo hoặc thao tác đáng ngờ.

Một lệnh **minh họa** cho môi trường Clang/GCC:

~~~bash
cc -std=c11 -Wall -Wextra -Wpedantic -Wconversion \
   -g -O1 example.c -o example
~~~

Tên cờ và mức hỗ trợ khác nhau theo compiler/version/OS. Có thể bật `-Werror` trong CI khi project đủ sạch, nhưng phải cân nhắc external headers và migration; không coi mọi warning đều chính xác tuyệt đối hoặc im lặng warning là hết lỗi.

### 15.2. AddressSanitizer (ASan)

**ASan** instrument các truy cập và quản lý một số metadata để phát hiện nhiều lỗi như:

- Heap/stack/global buffer overflow trong đường thực thi được quan sát.
- Use-after-free đối với nhiều trường hợp.
- Một số stack use-after-return/use-after-scope tùy compiler và cấu hình.
- Một số lỗi lifetime/allocator khác, tùy runtime.

Ví dụ build test có hỗ trợ:

~~~bash
cc -std=c11 -g -O1 -fno-omit-frame-pointer \
   -fsanitize=address example.c -o example_asan
~~~

ASan cần **chạy chương trình với input đi qua đường lỗi**. Nó không chứng minh toàn bộ chương trình an toàn khi test chạy sạch; có thể có blind spots, đường code chưa được thực thi và khác biệt giữa bản build test và production.

### 15.3. UndefinedBehaviorSanitizer (UBSan)

**UBSan** có thể instrument các nhóm hành vi không xác định/không hợp lệ như signed integer overflow, misaligned access, một số conversion/shift sai hoặc truy cập out-of-bounds trong phạm vi instrumented tùy tùy chọn.

~~~bash
cc -std=c11 -g -O1 -fsanitize=undefined \
   example.c -o example_ubsan
~~~

Kết hợp ASan và UBSan có thể hữu ích khi toolchain hỗ trợ. Tuy nhiên **không phải mọi UB đều được UBSan phát hiện**; một lỗi logic nghiệp vụ không nhất thiết bị sanitizer đánh dấu.

### 15.4. MemorySanitizer (MSan)

**MSan** tập trung phát hiện nhiều tình huống **dùng dữ liệu chưa khởi tạo** trong code instrumented. Nó thường đòi các dependency/runtime phù hợp và có yêu cầu môi trường chặt hơn so với việc chỉ bật một flag. Không suy một bản build MSan chạy được trên mọi OS/toolchain hoặc mọi thư viện native không instrument.

### 15.5. LeakSanitizer (LSan)

**LSan** giúp tìm nhiều trường hợp **memory leak** bằng cách theo dõi allocations và reachability theo cơ chế runtime. Nó hữu ích cho process sống lâu, nhưng leak detection khác memory corruption detection. Một chương trình không leak vẫn có thể OOB/UAF.

### 15.6. ThreadSanitizer (TSan)

**TSan** giúp phát hiện nhiều data races khi chương trình đi qua interleaving tương ứng trong runtime được hỗ trợ. Đôi khi cần một build/test job riêng vì TSan và các sanitizer khác có thể không tương thích để bật chung.

### 15.7. Valgrind và dynamic instrumentation

Các công cụ dynamic instrumentation như **Valgrind Memcheck** trên nền hỗ trợ có thể phát hiện nhiều lỗi đọc/ghi vùng nhớ, giá trị chưa khởi tạo và leaks. Chúng có overhead đáng kể, khác sanitizer compiler ở khả năng hỗ trợ kiến trúc và loại lỗi.

Không mặc định mọi tool chạy được trên cùng máy hoặc tương thích tất cả runtime/JIT.

### 15.8. Static analysis

**Phân tích tĩnh** kiểm tra mã nguồn/IR mà không cần thực thi mọi input, có thể phát hiện đường sử dụng pointer chưa khởi tạo, lỗi null, resource leak, thiếu kiểm tra biên hay lạm dụng API.

Phân tích tĩnh có thể sinh **false positive** và bỏ sót do alias, path explosion, concurrency hoặc giả định thư viện thiếu. Kết quả cần triage dựa trên đường code và threat model, không chỉ đếm số cảnh báo.

### 15.9. Code review dựa trên bất biến

Một reviewer nên hỏi:

- Pointer lấy từ đâu, ai sở hữu và nó còn sống tới khi nào?
- Length đi kèm pointer có thật sự bằng dung lượng vùng nhớ không?
- Check có xảy ra trước phép toán có thể overflow không?
- Có đường lỗi/return nào quên giải phóng hoặc giải phóng hai lần?
- Callback async có giữ borrowed pointer quá lâu không?
- Có thể hai thread cùng sửa buffer/lifetime không?
- Dữ liệu từ file/network có được kiểm tra trước khi cast/parse không?
- Có dùng `strlen, memcpy, realloc, sprintf` theo contract phù hợp không?

Review như vậy tìm **nguồn gốc lỗi**, thay vì chỉ phản ứng khi một test báo crash.

### 15.10. Bảng chọn công cụ

| Loại vấn đề | Công cụ/biện pháp phù hợp | Giới hạn |
|---|---|---|
| OOB/UAF | ASan, kiểm tra biên, review ownership | Cần đường code được chạy, không bắt mọi loại |
| Uninitialized read | MSan, static analysis, initialization policy | Dependency instrumentation khó |
| Integer UB | UBSan, checked arithmetic, property tests | Không thay domain validation |
| Data race | TSan, concurrency tests, lock/ownership review | Interleaving hiếm có thể chưa xảy ra |
| Leak | LSan/Valgrind, long-run stress tests | Leak không đồng nghĩa corruption |
| Format string | Compiler warnings, static analysis, API wrappers | Không thay kiểm soát log nội dung |
| FFI lifetime | Review ABI, wrappers, integration tests | Cần hợp đồng hai bên |
| Logic/resource DoS | Load/fuzz tests, quotas, complexity analysis | Memory-safe code vẫn có thể tốn tài nguyên |

**Không nên xem kết quả “0 finding” là chứng nhận chương trình không còn lỗ hổng.**

## 16. Fuzzing và kiểm thử ranh giới đầu vào

### 16.1. Fuzz testing là gì?

**Fuzzing** tự động sinh hoặc biến đổi nhiều input để đưa vào parser/API nhằm tìm crash, sanitizer findings, invariant violations hoặc chênh lệch kết quả bất thường.

Với trình giải mã ảnh, đầu vào có thể là những byte bất kỳ, file bị cắt, trường length rất lớn hoặc cấu trúc lồng sâu. Fuzzer không cần biết một payload “khai thác”; mục tiêu trong QA là **tìm input làm chương trình vi phạm contract** để sửa.

### 16.2. Harness cần nhỏ và xác định

Một fuzz harness cho parser có thể:

~~~text
fuzz_one_input(bytes, length):
    nếu length > MAX_INPUT_SIZE: bỏ qua an toàn
    gọi parser(bytes, length)
    nếu parser trả success:
        assert output_count <= MAX_ITEMS
        assert mỗi output nằm trong miền định nghĩa
    giải phóng tài nguyên đúng cách
    return
~~~

Harness phải tự **memory-safe**, không tạo lỗi giả do thiếu cleanup hoặc truyền length sai. Nên tránh network/database bên ngoài để test nhanh, cô lập và tái lập.

### 16.3. Corpus và seed cases

Một corpus hữu ích gồm:

- Input rỗng.
- Input ngắn hơn header tối thiểu.
- Header hợp lệ nhưng payload thiếu.
- Count bằng 0, 1, max và max+1.
- Bytes chứa NUL.
- Kiểu dữ liệu có giá trị cực hạn.
- Các phiên bản format được hỗ trợ.
- File hợp lệ với nhiều phần tử.
- File có byte dư hoặc độ dài không nhất quán.
- Các biến thể encoding và alignment nếu liên quan.

Không chỉ tạo random bytes hoàn toàn; các input hợp lệ giúp fuzzer đi sâu vào những nhánh xử lý nhiều lớp.

### 16.4. Coverage-guided fuzzing

Một số fuzzers dùng **coverage feedback** để ưu tiên input mở đường đi mới trong code. Điều này giúp khám phá nhánh parser nhưng không chứng minh code chưa chạy không có lỗi. Khi thay schema hoặc thêm parser case, cập nhật corpus và harness.

### 16.5. Property-based testing

Thay vì chỉ so output với vài fixture, có thể kiểm tra thuộc tính:

- Parse input hợp lệ không đọc/ghi ngoài buffer.
- Serialize rồi parse cho dữ liệu hợp lệ trả về giá trị tương đương theo contract.
- Cùng input cho parser xác định trả cùng kết quả, nếu không có trạng thái ngoài.
- Input bị cắt ở mọi vị trí được từ chối hoặc xử lý theo định dạng.
- Output count luôn không vượt capacity.
- Failure không để output ở trạng thái “thành công một phần” ngoài contract.

Property tests có thể sinh nhiều ví dụ, nhưng cần **oracle/invariant đúng**; một property sai sẽ dẫn hướng QA sai.

### 16.6. Differential testing

Nếu có hai parser độc lập cho cùng một định dạng, có thể gửi input giống nhau và so kết quả. Bất đồng là tín hiệu cần điều tra; không được suy parser A chắc đúng vì B khác, và việc cả hai giống nhau không chứng minh đều đúng.

### 16.7. Tối giản input gây lỗi

Khi một input gây sanitizer report, công cụ giảm kích thước testcase (*minimization*) giúp giữ trường thiết yếu để tái hiện. Điều này hỗ trợ xác định root cause, viết regression test và xem lỗi thuộc cùng một nguồn.

### 16.8. Fuzzer phải có giới hạn tài nguyên

Fuzzing chạy untrusted inputs và có thể chủ động chạm các trường hợp crash. Nên dùng môi trường test cô lập, timeout, memory quota, giới hạn file output/log và không chạy mã xử lý input độc hại với quyền hệ thống cao. Không fuzz dịch vụ công cộng không được cấp quyền.

### 16.9. Crash không phải mục tiêu cuối cùng

Tìm crash mới là **bắt đầu quá trình sửa lỗi**. Cần xác định input/đường code, chứng minh check nào thiếu, sửa logic và xác minh lại với sanitizer và corpus. Không chỉ thêm `if (p != NULL)` ở dòng crash khi nguồn gốc có thể là dangling pointer từ callback trước đó.

### 16.10. Regression suite sau khi sửa

Một bug OOB được sửa nên có testcase kiểm tra **input tối giản cũ** và những biến thể lân cận: độ dài vừa đủ, ngắn 1 byte, dài 1 byte, count cực đại và overflow. Điều này tránh code refactor hoặc thay compiler vô tình làm lỗi tái xuất hiện.

## 17. Quy trình phòng ngừa từ thiết kế tới CI/CD

### 17.1. Chọn loại dữ liệu biểu diễn được invariant

Nếu API cần buffer có length, ưu tiên slice/span/container thay vì raw pointer rời một con số length không kiểm chứng. Nếu ownership chuyển, diễn đạt bằng kiểu/contract; nếu lifetime chỉ mượn, làm rõ caller không được hủy trong thời gian sử dụng.

**Đảm bảo đúng bằng thiết kế type/API** thường hiệu quả hơn thêm một if ở mỗi call site.

### 17.2. Validation ở ranh giới

Tại input boundary, kiểm:

- Tổng input bytes và trường version.
- Mọi chiều dài, count, offset trước khi dùng.
- Phép toán checked size và maximum limits.
- Kiểu dữ liệu, encoding, endianness.
- Quan hệ giữa các trường.
- Quyền truy cập và ý nghĩa nghiệp vụ.
- Tài nguyên và deadline.

Ranh giới đã validate không có nghĩa các hàm sau được phép tự ý dùng pointer đã hết lifetime hoặc bỏ qua invariant.

### 17.3. Tách parser với tác dụng bên ngoài

Một parser nhận bytes nên có thể test như hàm thuần trong phạm vi thích hợp: input → structured value hoặc error. Tránh để parser tự ghi file, gọi network, cập nhật DB khi chưa validate xong, vì lỗi giữa chừng có thể để lại trạng thái khó hồi phục.

### 17.4. Bảo vệ mặc định trong build

Một chính sách build có thể:

- Bật warning phù hợp.
- Bật hardening flags được nền tảng hỗ trợ.
- Build/test sanitizer job.
- Chạy static analysis và kiểm tra dependency.
- Loại bỏ debug-only unsafe shortcuts.
- Dùng reproducible/reviewable build artifacts khi cần.
- Kiểm tra loader/OS hardening trong môi trường triển khai.

**Không sao chép một bộ compiler flags vào mọi dự án mà không kiểm tra compatibility và threat model.** Một flag có thể không hỗ trợ hoặc tương tác khác trên Windows/Linux/macOS/embedded.

### 17.5. Ưu tiên thư viện được duy trì

Tự viết parser nén, crypto, unicode hay allocator phức tạp khi không cần tăng rủi ro. Thư viện có tài liệu API, test/fuzzing, xử lý CVE và hợp đồng input rõ thường là lựa chọn tốt hơn. Tuy vậy dependency vẫn có thể có bug; cần theo dõi advisories, version và quyền.

### 17.6. Defense in depth trong production

Ngoài code an toàn, service xử lý file upload có thể chạy với:

- Tài khoản ít quyền, chỉ truy cập dữ liệu cần thiết.
- Process sandbox/container phù hợp.
- CPU/RAM/time quotas.
- Mạng outbound hạn chế.
- File type validation và scanning theo policy.
- Giám sát crash rate, OOM, latency.
- Cơ chế rollback và vô hiệu hóa tính năng khi cần.

Một image decoder có bug trong sandbox vẫn cần vá, nhưng sandbox có thể làm rủi ro lan sang DB/host thấp hơn.

### 17.7. Không để CI chỉ chạy happy path

Một pipeline tốt có thể bao gồm unit tests, edge cases, fuzz smoke, ASan/UBSan, static analysis và tests ở môi trường gần production. Những job tốn thời gian như fuzz dài có thể chạy theo lịch phù hợp; tài liệu này **không yêu cầu worker làm nền** hay thiết lập lịch — chỉ mô tả quy trình kỹ thuật.

### 17.8. Đo hiệu quả bảo mật

Có thể theo dõi:

- Số lỗi memory-safety được phát hiện trước release.
- Thời gian từ report tới fix/patch.
- Tỉ lệ fuzz corpus chạy được; coverage các parser quan trọng.
- Số dependency native chưa cập nhật.
- Số crash/OOM trên input thật theo loại lỗi.
- Tuân thủ hardening config theo binary.
- Tỉ lệ regression tests cho các bug đã sửa.

Số cảnh báo thấp không tự đồng nghĩa ít rủi ro; cần đánh giá **độ phủ của phương pháp và mức độ phơi lộ input**.

## 18. Quy trình phản ứng khi phát hiện một lỗi truy cập

### 18.1. Phân loại ban đầu

Khi nhận một crash report, xác định:

1. Input và điều kiện môi trường nào kích hoạt?
2. Có nguồn input không tin cậy/ngoài tổ chức không?
3. Process chạy với quyền nào, dữ liệu nào có thể bị ảnh hưởng?
4. Có phát hiện OOB, UAF, NULL hay lỗi logic khác bằng evidence?
5. Có thể tái hiện trong môi trường test an toàn không?
6. Có ảnh hưởng nhiều phiên bản/sản phẩm/thư viện không?

Không gán mức độ nghiêm trọng chỉ từ tên exception; crash không chứng minh root cause hay khả năng exploit.

### 18.2. Tái hiện có kiểm soát

Dùng bản build có symbol, sanitizer và testcase đã tối giản. Không chạy input không đáng tin trên máy có secrets/quyền production. Giữ log có giới hạn và không công khai dữ liệu người dùng trong report.

Một số crash chỉ xuất hiện trong optimized build hoặc nhiều luồng; cần tái hiện với cấu hình gần môi trường có lỗi, không áp đặt test debug làm chân lý.

### 18.3. Tìm nguyên nhân đầu tiên

Một trace báo crash tại `memcpy` có thể chỉ là **nạn nhân**: caller đã truyền capacity sai, length bị overflow hoặc buffer bị freed từ trước. Hãy truy ngược **nguồn ownership, kích thước thực và chuỗi sự kiện**.

### 18.4. Sửa root cause

Cách sửa có thể gồm:

- Thay raw API bằng slice/container.
- Bổ sung/đúng hóa length validation trước phép tính.
- Dùng checked arithmetic.
- Sửa ownership transfer và callback lifecycle.
- Tách data parser khỏi mutation.
- Khóa/synchronize object lifetime.
- Cập nhật thư viện lỗi và kiểm chứng ABI/compatibility.
- Bổ sung quotas khi input hợp lệ vẫn gây DoS.

**Không chỉ che crash bằng try/catch hoặc tắt sanitizer**. Một lỗi memory corruption bị nuốt ngoại lệ vẫn có thể tồn tại.

### 18.5. Viết regression test

Tạo testcase cho input kích hoạt, trường hợp biên, cùng nhiều đường gọi liên quan. Test phải thất bại trên phiên bản lỗi (trong môi trường an toàn) và đạt trên bản sửa theo tiêu chí rõ; với UAF có thể cần ASan/TSan để biến một lỗi hiếm thành tín hiệu.

### 18.6. Release và kiểm chứng triển khai

Kiểm tra binary thực đã build với patch và hardening phù hợp; xác minh thư viện không bị load version cũ. Triển khai theo canary/rollout policy, theo dõi crash/error rate và chuẩn bị rollback/roll-forward.

### 18.7. Bảo vệ người dùng và điều tra

Nếu có bằng chứng dữ liệu đã bị truy cập/trả ra ngoài dự kiến, cần phối hợp quy trình incident response, bảo vệ thông tin nhạy cảm và nghĩa vụ thông báo theo chính sách/law applicable. Không công bố input chứa dữ liệu cá nhân trực tiếp trong issue công khai.

### 18.8. Ngăn tái phát ở cùng lớp lỗi

Một lỗi `malloc(count * size)` thiếu overflow check có thể xuất hiện ở nhiều parser. Sau khi sửa một chỗ, nên rà các call sites tương tự theo phạm vi cho phép, bổ sung helper checked arithmetic, coding guideline và CI checks. **Sửa một testcase** không bảo đảm toàn bộ họ lỗi đã hết.

## 19. Tình huống xuyên suốt: dịch vụ xử lý một định dạng tệp

Giả sử một dịch vụ nhận file upload chứa danh sách giá trị cảm biến. File có một header và một mảng các bản ghi. Dịch vụ cần giải mã, tính trung bình và lưu kết quả vào database. Input có thể do người dùng tạo nên **không đáng tin**.

### 19.1. Contract của format

Định dạng giả định:

~~~text
Version: 1 byte
Count: 4 byte unsigned big-endian
Record: mỗi phần tử 12 byte
Tổng kích thước: 5 + Count * 12 byte
Giới hạn nghiệp vụ: Count <= 100_000
Không chấp nhận byte dư, version lạ hay record thiếu
~~~

Ngay lập tức phải đặt hai loại giới hạn:

- **An toàn số học/bộ nhớ:** phép tính `5 + count*12` không overflow và dữ liệu đủ byte.
- **An toàn tài nguyên/nghiệp vụ:** không cấp phát/đọc quá giới hạn dù giá trị số học vẫn hợp lệ.

### 19.2. Thiết kế phản mẫu

Một parser phản mẫu có thể:

~~~text
read count from first bytes without ensuring header exists
bytes = count * record_size
buffer = allocate(bytes)
copy bytes from input into buffer without checking input length
process each record via raw pointer
~~~

Các điểm rủi ro:

1. Input chưa đủ header → OOB read.
2. Count lớn làm nhân overflow → allocation thiếu.
3. Input payload thiếu → OOB read.
4. Buffer cap sai → OOB write.
5. Pointer được giữ qua callback sau khi buffer đã free → UAF.
6. Count hợp lệ theo số học nhưng quá lớn → resource exhaustion.

Không cần tạo mẫu khai thác để thấy lỗi: chỉ cần **đối chiếu tiền điều kiện của từng thao tác** với khả năng input.

### 19.3. Thiết kế đúng ranh giới

Một luồng xử lý tốt:

~~~text
Nhận bytes và actual_input_length
    |
    v
Kiểm tra MAX_INPUT_BYTES và header tối thiểu
    |
    v
Giải mã version/count theo byte order định nghĩa
    |
    v
Kiểm tra version, count <= MAX_RECORDS
    |
    v
Checked multiplication count * RECORD_SIZE
    |
    v
Kiểm tra actual_input_length bằng kích thước kỳ vọng
    |
    v
Cấp phát vùng dữ liệu phù hợp quota
    |
    v
Đọc từng record bằng slice có biên
    |
    v
Validate numeric ranges và thống kê
    |
    v
Commit kết quả theo chính sách nghiệp vụ
    |
    v
Release theo ownership/lifetime rõ
~~~

Nếu parse fail, dịch vụ trả lỗi có kiểm soát, không tiếp tục xử lý đối tượng chưa được khởi tạo đầy đủ hoặc để lại kết quả nửa chừng.

### 19.4. Bảo vệ callback và xử lý bất đồng bộ

Nếu dịch vụ cần đưa record sang thread pool, không truyền pointer tới buffer tạm sẽ bị free khi request kết thúc. Thay vào đó:

- Chuyển ownership của một buffer theo contract.
- Tạo immutable snapshot phù hợp.
- Hoặc giữ shared ownership có đồng bộ.
- Quản lý cancellation và cleanup khi task hoàn tất/thất bại.

Chỉ bảo vệ parser đầu vào mà bỏ qua lifetime qua thread pool vẫn có nguy cơ UAF.

### 19.5. Tính toán số liệu cũng cần overflow/domain checks

Giá trị cảm biến là số nguyên 32-bit; nếu cộng 100.000 giá trị bằng accumulator 32-bit, tổng có thể overflow dù mọi record hợp lệ. Có thể dùng accumulator lớn hơn và checked arithmetic, hoặc thuật toán streaming ổn định theo miền dữ liệu.

**An toàn bộ nhớ, độ đúng số học và tính đúng nghiệp vụ** đều cần thiết để kết quả đáng tin.

### 19.6. Quản trị tài nguyên

- Đặt giới hạn body size ở gateway và tại parser.
- Giới hạn số request parse đồng thời.
- Dùng timeout/deadline và memory quota.
- Không đọc toàn file vào RAM nếu có thể stream với invariant rõ.
- Cô lập decoder khỏi quyền DB không cần thiết.
- Ghi metric cho input bị từ chối và crash.
- Dùng queue/backpressure nếu công việc nặng.

Không một giới hạn đơn lẻ đủ bảo vệ toàn bộ pipeline nếu công việc có thể fan-out sang nhiều service.

### 19.7. Test các trường hợp cụ thể

| Testcase | Kết quả mong muốn |
|---|---|
| File rỗng | Từ chối an toàn, không đọc header |
| Có 1–4 byte header | Từ chối, không OOB |
| Version lạ | Từ chối có mã lỗi rõ |
| Count = 0 | Chấp nhận/từ chối theo contract được định nghĩa |
| Count = 1, payload đúng 12 byte | Parse thành công |
| Count = 1, payload chỉ 11 byte | Từ chối trước đọc phần thiếu |
| Count = MAX_RECORDS | Chạy trong resource budget |
| Count > MAX_RECORDS | Từ chối không cấp phát lớn |
| Count rất lớn gây overflow | Từ chối trước phép nhân/cấp phát |
| Có byte dư cuối file | Từ chối nếu contract yêu cầu chính xác |
| Callback chạy sau request end | Không UAF nhờ ownership rõ |
| Hai request đồng thời | Không data race hoặc hỏng dữ liệu |
| Crash trước lưu kết quả | Không có bản ghi nửa chừng theo transaction |

Bộ test này có thể đưa vào fuzz corpus/property tests. Test parser phải đo **giá trị đã parse và lỗi được trả**, không chỉ “process chưa crash”.

### 19.8. Ưu tiên sửa lỗi dựa trên threat model

Một lỗ hổng ở parser nhận file từ Internet có rủi ro khác một lỗi ở tool chỉ đọc dữ liệu do developer tạo. Tuy nhiên nếu tool thứ hai được đưa vào một service production, threat model đổi; không xem đánh giá rủi ro là nhãn bất biến của một dòng code.

### 19.9. Học cách phân rã an toàn

Từ ví dụ trên, có thể thấy cấu trúc an toàn đến từ việc chia một nhiệm vụ lớn thành các hợp đồng có thể kiểm chứng:

- Decoder header bảo vệ phạm vi byte.
- Validator bảo vệ miền giá trị.
- Allocator interface bảo vệ capacity/quota.
- Parser record bảo vệ offset.
- Task handoff bảo vệ lifetime.
- Transaction bảo vệ kết quả nghiệp vụ.
- Runtime/OS hardening giới hạn hậu quả còn lại.

Đó là cách kết nối **tư duy tính toán, đặc tả, logic, lập trình và bảo mật** trong một bài toán thực.

## 20. Những ngộ nhận về an toàn bộ nhớ và giảm thiểu

| Ngộ nhận | Điều đúng cần nhớ |
|---|---|
| “Địa chỉ có trong RAM là truy cập hợp lệ” | Còn phải thuộc đối tượng, lifetime, kiểu và quyền hợp lệ |
| “Page không fault nghĩa là không OOB” | OOB có thể nằm trong cùng trang được ánh xạ |
| “Chỉ ghi ngoài biên mới nguy hiểm” | OOB read có thể rò rỉ dữ liệu và crash |
| “Crash là bằng chứng code execution” | Khả năng khai thác phụ thuộc nhiều điều kiện |
| “Không crash nghĩa là an toàn” | UB có thể im lặng hoặc hiện trong build khác |
| “Mỗi biến local chắc chắn nằm trên stack” | Compiler có thể giữ trong thanh ghi hoặc tối ưu bỏ |
| “Heap là một khối liền kề duy nhất” | Allocator dùng nhiều arena/mapping tùy runtime |
| “sizeof pointer cho chiều dài buffer” | `sizeof p` là kích thước con trỏ, không phải vùng đích |
| “strlen an toàn cho mọi dữ liệu byte” | Cần NUL trong vùng đọc hợp lệ |
| “Sao chép 8 byte chỉ cần buffer 8 byte cho C string 8 byte” | C string còn cần NUL kết thúc |
| “Unicode length giống byte length” | UTF-8 code points có số byte khác nhau |
| “Đổi length sang size_t là hết overflow” | Unsigned wrap/conversion vẫn gây kích thước sai |
| “Kiểm tra h+p sau cộng là đủ” | Phải tránh overflow trước phép toán |
| “count hợp lệ theo size_t nghĩa cấp phát được” | Còn memory budget và lỗi allocator |
| “Dùng memcpy thì compiler tự biết capacity thật” | Caller phải bảo đảm vùng và không overlap |
| “Đặt p=NULL sau free ngăn mọi UAF” | Alias khác vẫn có thể dangling |
| “Free hai lần là cách chắc chắn dọn sạch” | Double free là lỗi lifetime nghiêm trọng |
| “Không leak thì không có memory corruption” | Leak và OOB/UAF là lỗi khác nhau |
| “GC ngăn mọi lỗi bảo mật” | Logic, FFI, resource exhaustion và auth vẫn có thể sai |
| “C++ smart pointer giải quyết mọi iterator bug” | Reference invalidation và raw views vẫn cần xét |
| “Safe Rust không thể có lỗi phần mềm” | Logic/resource bugs và unsafe/FFI vẫn tồn tại |
| “Atomic counter nghĩa cả object thread-safe” | Lifetime/compound invariants cần đồng bộ riêng |
| “volatile thay mutex/atomic” | `volatile` không thay cơ chế synchronization |
| “Mutex bảo vệ dù caller không lock” | Mọi đường truy cập phải tuân thủ cùng giao thức |
| “ASLR ngăn buffer overflow từ gốc” | Nó đổi layout, không ngăn OOB |
| “NX làm mọi dữ liệu không thể bị phá” | NX tập trung quyền thực thi, không ngăn ghi sai |
| “Stack canary bắt cả heap overflow và UAF” | Canary có phạm vi phát hiện hẹp hơn |
| “Guard page bắt mọi sai lệch 1 byte” | Guard theo độ hạt trang, không theo từng object |
| “CFI bảo vệ mọi dữ liệu của chương trình” | Nó tập trung một số chuyển hướng control flow |
| “PAC/MTE bảo đảm không bao giờ UAF” | Có giới hạn tag, pointer, nền tảng và cấu hình |
| “Bật hardening flag là đủ khỏi review” | Defense in depth không thay sửa root cause |
| “ASan pass một lần chứng minh không có UAF” | Chỉ đường thực thi đã chạy và lỗi tool hỗ trợ |
| “UBSan phát hiện mọi undefined behavior” | Không bao phủ mọi loại UB |
| “Valgrind dùng được cho mọi kiến trúc” | Có giới hạn OS/runtime/CPU và overhead |
| “Fuzzer không tìm crash tức không còn bug” | Coverage/oracle/seed và thời gian giới hạn |
| “File format có magic bytes hợp lệ là đáng tin” | Length, version, checksum, domain vẫn phải kiểm |
| “Struct C có thể gửi nguyên qua mạng” | Padding, endian, ABI và byte chưa khởi tạo |
| “FFI pointer tự có lifetime của caller” | Phải thiết kế ownership/pinning/callback contract |
| “Cứ bắt exception rồi bỏ qua memory corruption” | Hỏng trạng thái có thể tồn tại, cần sửa nguồn |
| “Nhìn dòng SIGSEGV là biết bug bắt đầu đâu” | Lỗi trước đó có thể chỉ phát lộ ở dòng crash |
| “Parser memory-safe thì service không thể DoS” | Tài nguyên và độ phức tạp vẫn có thể bị khai thác |
| “Sandbox thay thế bản vá thư viện lỗi” | Sandbox chỉ giảm blast radius theo khả năng |
| “Mỗi crash report phải công khai raw input” | Input có thể chứa dữ liệu nhạy cảm, cần bảo vệ |
| “Viết một if ở dòng crash là đã sửa xong” | Cần tìm nguyên nhân và thêm regression tests |

## 21. Bài luyện tập có lời giải định hướng

Các bài tập dùng ví dụ lập trình và tình huống phòng thủ. Khi thấy một lỗi truy cập, hãy trả lời **vùng nhớ nào đang được dùng, độ dài và lifetime ra sao, điều kiện nào thiếu, hậu quả nào có thể xảy ra và cách sửa từ nguyên nhân**. Không cần tạo mã khai thác hoặc chạy chương trình trên hệ không được phép.

### Bài 1 — Chỉ số cuối mảng

Một mảng C có `int values[5]` và code truy cập `values[5]`.

**Yêu cầu:** Chỉ số nào hợp lệ? Có chắc truy cập chỉ số 5 sẽ crash không?

**Hướng giải:** Chỉ số hợp lệ là 0,1,2,3,4. `values[5]` là ngoài biên, không hợp lệ để đọc/ghi. Trong C kết quả có thể là UB và **không nhất thiết crash ngay**. Sửa điều kiện vòng lặp từ `i <= 5` thành `i < 5` khi xử lý đúng 5 phần tử.

### Bài 2 — Vùng heap có capacity 12 byte

Một parser cấp phát 12 byte rồi copy 13 byte.

**Yêu cầu:** Nếu OS cấp cả một trang 4 KiB cho allocator, copy 13 byte có thành hợp lệ không?

**Hướng giải:** Không. Phạm vi object đã cấp là 12 byte theo contract; byte thứ 13 nằm ngoài object, bất kể trang OS có thể còn writable. Cần kiểm `src_len <= dst_capacity` trước copy và bảo đảm con trỏ nguồn có đủ byte.

### Bài 3 — Thiếu NUL

Một buffer có dung lượng 8 byte, ứng dụng muốn lưu một C string có đúng 8 byte văn bản.

**Yêu cầu:** Có đủ chỗ không? Vì sao?

**Hướng giải:** Không, C string cần byte NUL thứ 9. Nếu muốn copy 8 byte như **binary payload không cần NUL**, buffer 8 byte đủ theo length; hai contract khác nhau. Không dùng `strlen` trên payload không NUL.

### Bài 4 — Độ dài UTF-8

Người dùng nhập một chuỗi gồm 6 chữ cái có dấu, API giới hạn 6 ký tự hiển thị.

**Yêu cầu:** Có thể cấp phát 7 byte để chứa C string không?

**Hướng giải:** Không thể suy từ số ký tự. UTF-8 có thể dùng nhiều byte cho mỗi ký tự; cần mã hóa/đo **byte length** thực tế và cộng 1 cho NUL nếu dùng C string. Quy tắc giới hạn hiển thị và kích thước cấp phát là hai phép kiểm khác nhau.

### Bài 5 — Vòng lặp off-by-one

~~~c
for (size_t i = 0; i <= count; ++i) {
    consume(data[i]);
}
~~~

**Yêu cầu:** Nếu data chứa đúng count phần tử, lỗi ở đâu?

**Hướng giải:** Vòng lặp truy cập `data[count]` ở lần cuối, ngoài biên. Đổi điều kiện thành `i < count`; đồng thời bảo đảm data thực sự có ít nhất count phần tử và `consume` không giữ pointer quá lifetime.

### Bài 6 — Trừ unsigned trước khi kiểm

Parser kiểm `payload_len <= total_len - header_len`, nhưng chưa kiểm `total_len >= header_len`.

**Yêu cầu:** Rủi ro nào?

**Hướng giải:** Nếu total_len nhỏ hơn header_len, phép trừ trên `size_t` có thể underflow thành số rất lớn, làm điều kiện so sánh đánh lừa logic. Đầu tiên kiểm `header_len <= total_len`; rồi mới tính bytes còn lại.

### Bài 7 — Tràn phép nhân kích thước

Ứng dụng nhận `count` do file cung cấp, tính `count * sizeof(Record)` để cấp phát.

**Yêu cầu:** Đưa ra điều kiện kiểm tra trước khi nhân.

**Hướng giải:** Kiểm `count <= SIZE_MAX / sizeof(Record)` với size khác 0; sau đó còn cần `count <= MAX_RECORDS` hoặc tổng byte không vượt quota. Phép nhân phải được thực hiện **sau khi** điều kiện an toàn đã đúng.

### Bài 8 — Tràn phép cộng

Cần tính `header + payload + 1`.

**Yêu cầu:** Có được chỉ tính kết quả rồi so với LIMIT không?

**Hướng giải:** Không. Nếu overflow, kết quả có thể nhỏ giả. Kiểm lần lượt `header <= SIZE_MAX - payload`, sau đó `subtotal < SIZE_MAX` trước cộng 1, rồi mới kiểm tổng không vượt LIMIT. Có thể dùng checked-arithmetic primitive nếu toolchain hỗ trợ.

### Bài 9 — Length âm được ép kiểu

Một API C nhận `int length = -1` rồi cast sang `size_t` để copy.

**Yêu cầu:** Điều gì có thể xảy ra?

**Hướng giải:** Giá trị có thể trở thành số unsigned rất lớn, gây phép copy/cấp phát sai. Kiểm `length >= 0` và giới hạn tối đa **trước** khi chuyển kiểu.

### Bài 10 — Đặt NULL sau free

~~~c
int *p = malloc(sizeof *p);
int *q = p;
free(p);
p = NULL;
~~~

**Yêu cầu:** Có thể dùng `*q` an toàn không?

**Hướng giải:** Không. q là alias tới allocation đã free; đặt p=NULL không thay đổi lifetime hay giá trị q. Phải quản lý ownership/alias và không dùng q sau free.

### Bài 11 — Double free ở hai nhánh lỗi

Hàm có cleanup ở cả `if (error) free(buf)` và đoạn cuối `free(buf)` nhưng không return hoặc cập nhật owner sau lần đầu.

**Yêu cầu:** Rủi ro và cách thiết kế lại?

**Hướng giải:** Có đường thực thi free hai lần. Nên có **một điểm cleanup có quy tắc rõ**, set state phù hợp hoặc dùng RAII/ownership wrapper; test cả đường lỗi. Đừng dùng “free lần nữa cho chắc”.

### Bài 12 — Con trỏ tới biến local

Một hàm trả `&local_var` và caller giữ pointer sau khi hàm return.

**Yêu cầu:** Thuộc loại lỗi nào? Giải pháp?

**Hướng giải:** Dangling pointer / use-after-return, vi phạm temporal safety. Trả **giá trị**, truyền output pointer từ caller có lifetime đủ hoặc cấp phát/chuyển ownership rõ.

### Bài 13 — Realloc và alias

Một vector C có pointer p, alias q trỏ vào phần tử đầu. Sau `realloc(p, larger)` thành công, code dùng q.

**Yêu cầu:** Vì sao nguy hiểm ngay cả khi địa chỉ p mới có vẻ giống?

**Hướng giải:** Theo hợp đồng realloc, pointer cũ và alias tới allocation cũ không còn được dùng như cũ khi reallocation thành công. Phải lấy reference mới từ owner, tránh giữ stale pointers và quản lý phần tử mới chưa khởi tạo.

### Bài 14 — Memory leak và OOB

Một server cấp 1 KiB mỗi request rồi không free; các truy cập đều đúng phạm vi.

**Yêu cầu:** Có chắc memory-safe theo mọi nghĩa không? Vấn đề chính là gì?

**Hướng giải:** Không có bằng chứng OOB/UAF từ dữ liệu này, nhưng **resource leak** làm RAM tăng, có thể gây DoS theo thời gian. Cần cleanup/quota/ownership; phân biệt leak với corruption.

### Bài 15 — NULL không đồng nghĩa buffer rỗng

Một API cho phép gửi empty payload bằng `len=0` và `data=NULL`; API khác yêu cầu data khác NULL dù len=0.

**Yêu cầu:** API nào “đúng”?

**Hướng giải:** Cả hai có thể hợp lệ nếu **contract được định nghĩa và nhất quán**. Cần test rõ empty buffer, NULL pointer và input lỗi. Không tự suy “len=0 thì có thể dereference data”.

### Bài 16 — Struct padding

Một chương trình gửi nguyên `sizeof(MyStruct)` byte qua socket rồi app khác decode bằng cùng struct trên CPU khác.

**Yêu cầu:** Vì sao không phải serialization an toàn?

**Hướng giải:** Layout/padding/alignment/endianness/ABI có thể khác, và padding có thể chứa byte không thuộc dữ liệu cần gửi. Serialize từng field theo định dạng versioned, validate length và miền dữ liệu.

### Bài 17 — Format string

Một logger nhận user_text, developer muốn hiển thị nguyên văn.

**Yêu cầu:** Nên dùng `printf(user_text)` hay `printf("%s", user_text)` và vì sao?

**Hướng giải:** Dùng format cố định `"%s"` với tham số chuỗi, sau khi kiểm tra pointer và chính sách log. Không để input trở thành format điều khiển variadic arguments. Vẫn cần giới hạn/escape dữ liệu log phù hợp.

### Bài 18 — Data race và lifetime

Thread A đang đọc object; Thread B gọi free object mà không đồng bộ.

**Yêu cầu:** Một atomic counter được tăng bởi A có đủ bảo vệ không?

**Hướng giải:** Không. Counter atomic không tự bảo vệ lifetime; cần owner protocol, lock, reference counting đúng hoặc cơ chế memory reclamation thích hợp. Cần bảo đảm B không free khi A vẫn có quyền dùng.

### Bài 19 — TOCTOU

A kiểm tra `length <= capacity`, B thay capacity/free buffer, A thực hiện copy.

**Yêu cầu:** Cần sửa ở ranh giới nào?

**Hướng giải:** Giữ bất biến **suốt check và use**, ví dụ lock đúng object hoặc immutable snapshot/ownership. Một if đơn lẻ trước copy không đủ khi trạng thái có thể thay đổi giữa hai bước.

### Bài 20 — ASLR và PIE

Một binary dùng ASLR ở OS nhưng main executable không hỗ trợ PIE.

**Yêu cầu:** Có thể nói mọi địa chỉ của code chính đã được ngẫu nhiên như nhau không?

**Hướng giải:** Không. Hiệu quả ASLR phụ thuộc tính chất executable và các mapping. PIE hỗ trợ đổi vị trí load của mã chính; phải kiểm binary và runtime. Dù bật đúng, ASLR cũng không chặn lỗi OOB/UAF từ gốc.

### Bài 21 — Stack canary, NX và guard page

Một lỗi ghi quá biên nhỏ xảy ra trên heap trong cùng trang đang writable.

**Yêu cầu:** Có chắc stack canary, NX và guard page đều bắt lỗi không?

**Hướng giải:** Không. Stack canary chủ yếu phát hiện một số hỏng stack frame; NX giới hạn thực thi; guard page có độ hạt trang. Heap OOB nhỏ trong cùng trang có thể không bị các cơ chế này phát hiện. Cần bounds/lifetime safety và sanitizer/test.

### Bài 22 — CFI, shadow stack, PAC và MTE

**Yêu cầu:** Vì sao các công nghệ này không thay được validation length khi parse file?

**Hướng giải:** Chúng nhắm những dạng control-flow integrity, xác thực pointer hoặc tagging theo phạm vi và cấu hình hỗ trợ. Chúng không biến `data[pos]` ngoài input thành phép đọc hợp lệ, cũng không bảo vệ mọi data-only corruption. Fix gốc là kiểm biên/lifetime.

### Bài 23 — Garbage collection

Một ứng dụng managed giữ reference tới hàng triệu đối tượng trong một global list dù không cần nữa.

**Yêu cầu:** Có thể hết RAM không dù có GC?

**Hướng giải:** Có. GC không thu object vẫn còn reachable theo policy; đây là logical leak/resource issue. Cần giới hạn cache, loại bỏ reference khi không cần và monitor memory. GC cũng không sửa lỗi native extension.

### Bài 24 — Rust slice

Một hàm Rust nhận `&[u8]` và gọi `slice.get(index)`.

**Yêu cầu:** Điều gì xảy ra nếu index ngoài biên, và safe Rust bảo vệ phạm vi nào?

**Hướng giải:** `get` trả `None`; code có thể xử lý mà không OOB. Safe Rust giúp ngăn nhiều spatial/temporal violations theo type system/runtime checks; nhưng unsafe code, FFI, logic và resource DoS vẫn cần xét riêng.

### Bài 25 — FFI callback giữ pointer

Python extension native nhận pointer tới buffer do caller quản lý và giữ lại để dùng sau khi request hoàn thành.

**Yêu cầu:** Đề xuất ba điều kiện an toàn.

**Hướng giải:** Cần (1) lifetime/ownership hoặc copy/pinning rõ; (2) thread/cancellation/unregister handshake để callback không chạy sau release; (3) truyền length và kiểm biên, cùng ABI/allocator contract phù hợp.

### Bài 26 — Chọn sanitizer

Một đội muốn kiểm tra OOB/UAF, uninitialized reads và data races trong thư viện C.

**Yêu cầu:** Gợi ý các công cụ và giới hạn.

**Hướng giải:** ASan cho nhiều OOB/UAF, MSan cho nhiều use-of-uninitialized memory, TSan cho data races trên nền hỗ trợ, UBSan cho các nhóm UB và static analysis/review bổ sung. Cần chạy đường code/testcase, có thể phải tách build và không công cụ nào chứng minh an toàn tuyệt đối.

### Bài 27 — Corpus fuzzing

Một parser có header 2 byte và payload dài theo count, tối đa 16 record.

**Yêu cầu:** Nêu ít nhất sáu input biên cần thử.

**Hướng giải:** Empty; 1 byte; 2 byte với count=0; 2 byte với count=1 nhưng thiếu payload; count=16 với payload đúng; count=17; file có byte dư; version lạ; byte order khác; input chứa NUL. Test phải xác nhận reject/parse đúng và không OOB.

### Bài 28 — Lỗi ở dòng memcpy

Sanitizer báo crash tại `memcpy(dst,src,len)`. Trước đó len được tính từ `count * stride`.

**Yêu cầu:** Chỉ thêm `if (dst != NULL)` có đủ không?

**Hướng giải:** Không. Cần kiểm kích thước thật của dst/src, count/stride overflow, caller contract, overlap và lifetime. Dòng crash có thể là hậu quả của phép tính sai trước đó. Fix root cause và viết regression tests.

### Bài 29 — Input hợp lệ nhưng quá tốn tài nguyên

File nén có kích thước 20 KiB nhưng giải nén thành 8 GiB. Decoder không truy cập ngoài biên.

**Yêu cầu:** Vẫn có rủi ro an toàn thông tin không?

**Hướng giải:** Có, **resource exhaustion/DoS** ảnh hưởng availability. Cần giới hạn output size, tỉ lệ nén, CPU/time, concurrency và quota, có thể parse streaming hoặc từ chối input không phù hợp.

### Bài 30 — Bài toán tổng hợp dịch vụ đọc file

Một API public nhận file nhị phân; parser C đọc count rồi cấp phát, một async worker giữ pointer tới kết quả và ghi DB. Trong production có crash không ổn định, RAM tăng và một số request xử lý quá chậm.

**Yêu cầu:** Đề xuất kế hoạch phòng vệ và kiểm thử có ít nhất tám mục.

**Hướng giải:** (1) Threat model input public/quyền process; (2) max upload/count/decompressed bytes; (3) header, version, endian và checked arithmetic trước malloc; (4) pointer+length contract, check capacity trước mọi read/write; (5) ownership/lifetime đúng khi chuyển async task; (6) concurrency synchronization, cancellation/cleanup và không dùng alias cũ; (7) ASan/UBSan/MSan/TSan phù hợp và static analysis; (8) fuzz corpus với file cắt/length cực trị/biến thể hợp lệ; (9) regression test cho crash và test dài hạn phát hiện leak; (10) least privilege/sandbox/resource quotas; (11) kiểm tra binary hardening, dependency native; (12) monitor crash/OOM/latency, triển khai patch có rollback. Thành công phải được xác nhận bằng **bất biến, test và runtime evidence**, không chỉ bằng việc không còn crash trong một lần chạy.

## 22. Tổng kết và checklist an toàn bộ nhớ

### 22.1. Bản đồ kiến thức: từ dữ liệu đầu vào đến cơ chế giảm thiểu

~~~text
          File / network / user input
                       |
                       v
          Định dạng + giới hạn miền dữ liệu
                       |
            Kiểm tra version/length/count
                       |
             Checked size arithmetic
                       |
                       v
          Dữ liệu trong object/slice/buffer
                       |
          +------------+-------------+
          |                          |
      Spatial safety             Temporal safety
   [0 <= index < len]          ownership/lifetime
      capacity hợp lệ           không UAF/double free
          |                          |
          +------------+-------------+
                       |
             Đồng bộ khi concurrent
                       |
                       v
           Kết quả đúng và có giới hạn
                       |
           +-----------+-----------+
           |                       |
       Phát hiện lỗi          Giảm thiểu hậu quả
    warnings / analysis        canary / ASLR / NX
    sanitizers / fuzzing       CFI / tagging / sandbox
           |                       |
           +-----------+-----------+
                       |
                Regression tests
                       |
             Build / deploy / monitor
~~~

**Cách đọc:** Không có mũi tên nào biểu thị một công cụ bảo vệ mọi lỗi. Ví dụ ASLR không thay đổi điều kiện `index < len`, còn một parser có kiểm tra biên vẫn phải quản lý lifetime khi chuyển buffer sang async worker.

### 22.2. Checklist kiểm tra biên và phép tính kích thước

- [ ] Input từ file/network/API có **độ dài thực** và giới hạn tối đa?
- [ ] Header tối thiểu được kiểm tra **trước khi đọc trường**?
- [ ] Phiên bản/encoding/byte order được xác định và validate?
- [ ] Mọi `offset`, `count`, `stride` và `capacity` được tính bằng đơn vị đúng?
- [ ] Phép cộng/nhân liên quan allocation có **overflow checks trước khi thực hiện**?
- [ ] Phép trừ trên unsigned không được tính trước khi xác nhận số bị trừ đủ lớn?
- [ ] Đã kiểm `index < length` chứ không dùng `<=` nhầm?
- [ ] C string có đủ chỗ cho NUL; binary payload không bị nhầm thành C string?
- [ ] Không dùng `sizeof(pointer)` như kích thước buffer?
- [ ] Không dùng raw struct layout làm network format nếu chưa có ABI/serialization contract?
- [ ] Cả nguồn lẫn đích của phép copy có vùng hợp lệ và đủ byte?
- [ ] Đã xét overlap, alignment, NULL và zero-length behavior?
- [ ] Dữ liệu hợp lệ vẫn bị chặn khi vượt memory/CPU/time quotas?

### 22.3. Checklist vòng đời và đồng thời

- [ ] Mỗi allocation có **owner và điểm release** rõ?
- [ ] Borrowed pointer chỉ được dùng khi object còn sống?
- [ ] Không trả con trỏ tới local sau khi lifetime kết thúc?
- [ ] Không còn alias bị dùng sau `free/realloc` hoặc container invalidation?
- [ ] Các nhánh lỗi không double-free, không leak kéo dài?
- [ ] Callback/async task không vượt lifetime của buffer được mượn?
- [ ] Những thao tác check và use cùng được bảo vệ khỏi TOCTOU?
- [ ] Truy cập concurrent được đồng bộ đúng, không chỉ dựa vào `volatile`?
- [ ] Nếu dùng atomic, đã xét cả lifetime của object chứ không chỉ counter?
- [ ] FFI có hợp đồng allocator, ABI, pinning và callback teardown?
- [ ] Code native/unsafe được cô lập, review và test kỹ hơn?

### 22.4. Checklist compiler, runtime và phòng thủ nhiều lớp

- [ ] Compiler warnings phù hợp được bật và triage?
- [ ] CI có ASan/UBSan hoặc công cụ thích hợp trên đường code quan trọng?
- [ ] Đã xét MSan/TSan/LSan cho uninitialized/race/leak khi nền tảng hỗ trợ?
- [ ] Fuzz corpus có input lỗi, cắt ngắn, cực trị, version lạ và input hợp lệ?
- [ ] Có regression test cho những bug đã sửa và cả trường hợp biên lân cận?
- [ ] Hardening flags (PIE, stack protector, fortify, RELRO...) được kiểm theo toolchain?
- [ ] ASLR, NX/DEP, W^X và các bảo vệ OS/hardware được hiểu đúng giới hạn?
- [ ] Thư viện native/FFI được cập nhật và kiểm tra compatibility?
- [ ] Process có least privilege, sandbox/quotas phù hợp?
- [ ] Có monitoring crash/OOM/latency và quy trình patch/rollback?

### 22.5. Checklist triage và quản lý sự cố

- [ ] Đã xác định ranh giới dữ liệu không tin cậy và quyền của process?
- [ ] Đã lưu testcase tối giản trong môi trường an toàn, không rò rỉ dữ liệu riêng tư?
- [ ] Đã phân biệt lỗi phát hiện ở dòng crash với nguồn gốc trước đó?
- [ ] Có bằng chứng thuộc loại OOB/UAF/NULL/uninitialized/race/resource issue?
- [ ] Patch sửa root cause, không chỉ che lỗi?
- [ ] Test fail trên bản lỗi và pass trên bản sửa theo phương pháp phù hợp?
- [ ] Đã rà các call sites có cùng pattern gây lỗi?
- [ ] Các binary/dependencies thật được triển khai có chứa patch/hardening cần thiết?
- [ ] Có theo dõi sự cố tái phát và đánh giá impact với dữ liệu người dùng?

### 22.6. Bảng chọn phương án ưu tiên

| Bài toán | Ưu tiên xử lý từ gốc | Bảo vệ/kiểm chứng bổ sung |
|---|---|---|
| Parser đọc vượt input | Bound-checked slices, kiểm version/length | ASan, fuzzing, regression |
| Ghi quá capacity | Capacity contract + checked size | ASan, fortify, hardening |
| Copy C string | Chừa NUL; API rõ byte length/capacity | Compiler warnings, tests |
| Integer overflow sizing | Checked arithmetic + giới hạn miền | UBSan, property tests |
| Use-after-free | Ownership/lifetime/RAII/borrow | ASan, allocator hardening |
| Double free | Một owner/cleanup protocol | ASan, code review |
| Uninitialized output | Khởi tạo hợp lệ, serialize fields cụ thể | MSan, static analysis |
| Dangling async callback | Ownership transfer/pinning/teardown | Race tests, ASan |
| Data race | Đồng bộ, atomic đúng, bất biến lifetime | TSan, stress tests |
| Nhầm layout FFI | ABI/type/allocator contract | Integration tests |
| Tệp hợp lệ nhưng quá lớn | Resource quota/depth/time limit | Load/fuzz testing, sandbox |
| Lỗi còn tồn tại trong native code | Sửa code/library và kiểm thử | ASLR, NX, canary, CFI/MTE khi hỗ trợ |
| Crash xảy ra trên public endpoint | Triage ưu tiên, patch, least privilege | Monitoring và incident response |

### 22.7. Mười điều cần ghi nhớ

1. **Memory safety nói về phạm vi và vòng đời đối tượng**, không chỉ về việc OS có ánh xạ địa chỉ hay không.
2. **Spatial safety** ngăn đọc/ghi ngoài biên; **temporal safety** ngăn dùng đối tượng không còn sống.
3. **Một byte ngoài phạm vi cũng là lỗi**, kể cả khi không crash; lỗi đọc có thể đụng dữ liệu bí mật, lỗi ghi có thể phá trạng thái.
4. **Checked arithmetic, length/capacity và giới hạn tài nguyên** là điều kiện nền cho parser nhận dữ liệu không đáng tin.
5. **Ownership và aliasing** quyết định ai được giải phóng và ai còn được dùng; đặt một pointer thành NULL không vô hiệu mọi alias.
6. **Concurrency và FFI** tạo các ranh giới khó: một lần check đúng không chắc còn đúng tại thời điểm use nếu lifetime thay đổi.
7. **Ngôn ngữ/cấu trúc an toàn** giúp giảm bug từ gốc; safe Rust, managed languages và C++ RAII có phạm vi bảo đảm khác nhau.
8. **ASLR, NX, stack canary, CFI, PAC, MTE và sandbox** là các lớp giảm thiểu có giới hạn, không sửa lỗi nguồn.
9. **Warnings, static analysis, sanitizers và fuzzing** giúp phát hiện nhưng chỉ trên phạm vi được phân tích/chạy; test sạch không chứng minh hết bug.
10. **Sửa lỗi phải dựa trên đặc tả, bất biến, regression và theo dõi triển khai**, không chỉ làm chương trình “không còn crash” trong một lần thử.

**Kết luận:** Một chương trình an toàn bộ nhớ là chương trình tôn trọng ranh giới của từng đối tượng, kiểm soát vòng đời dữ liệu và xử lý kích thước theo phép toán có điều kiện rõ ràng. Những lỗi như out-of-bounds access, use-after-free hoặc double free có thể gây kết quả sai, mất khả dụng và đôi khi rủi ro nghiêm trọng cho bí mật/toàn vẹn dữ liệu. Phòng vệ hiệu quả bắt đầu từ **mô hình dữ liệu và API an toàn, ownership minh bạch, checked arithmetic và kiểm tra input**, sau đó kết hợp công cụ kiểm thử, giảm thiểu ở compiler/OS/hardware, cô lập quyền và quy trình phản ứng sự cố. Hiểu rõ **cơ chế nào ngăn lỗi, cơ chế nào phát hiện lỗi và cơ chế nào chỉ giảm hậu quả** là nền tảng để thiết kế và vận hành phần mềm đáng tin cậy.
