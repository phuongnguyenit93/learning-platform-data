# An toàn bộ nhớ: tràn bộ đệm, use-after-free và truy cập ngoài biên

## 1. An toàn bộ nhớ là gì?

Chương trình thao tác với chuỗi, mảng, cấu trúc, bộ đệm mạng và đối tượng cấp phát động. Mỗi vùng nhớ có kích thước, thời gian tồn tại và quy tắc truy cập. **An toàn bộ nhớ (memory safety)** bảo đảm chương trình chỉ truy cập vùng nhớ hợp lệ, đúng phạm vi, đúng thời điểm và phù hợp với kiểu dữ liệu.

Một thao tác đọc hoặc ghi sai có thể làm hỏng dữ liệu khác, làm tiến trình sập, làm rò rỉ thông tin hoặc tạo điều kiện cho kẻ tấn công tác động tới luồng thực thi. Các lỗi này đặc biệt nguy hiểm trong C/C++ vì ngôn ngữ cho phép thao tác con trỏ ở mức thấp và nhiều lỗi truy cập bộ nhớ dẫn tới hành vi không xác định (undefined behavior).

Ba nhóm lỗi trọng tâm:

- **Tràn bộ đệm (buffer overflow):** ghi vượt dung lượng bộ đệm; đọc vượt giới hạn thường được gọi cụ thể là buffer over-read.
- **Use-after-free (UAF):** tiếp tục sử dụng con trỏ tới vùng nhớ sau khi vùng đó đã được giải phóng hoặc đối tượng đã hết vòng đời.
- **Truy cập ngoài biên (out-of-bounds, OOB):** đọc hoặc ghi ở vị trí nằm ngoài phạm vi hợp lệ của mảng, buffer hoặc đối tượng.

Các nhóm lỗi có thể liên quan nhau. Phép nhân số phần tử với kích thước phần tử bị tràn có thể làm chương trình cấp phát buffer quá nhỏ; thao tác sao chép sau đó gây buffer overflow. Tương tự, một luồng giải phóng đối tượng trong khi luồng khác đang sử dụng có thể tạo UAF.

Bài học đặt các lỗi trong bối cảnh hệ thống máy tính: bố trí stack/heap, con trỏ và vòng đời đối tượng, quy tắc C/C++, cơ chế bảo vệ của compiler và hệ điều hành, cùng cách phát hiện và phòng ngừa trong quy trình phát triển.

## 2. Vùng nhớ, đối tượng và vòng đời

### 2.1. Địa chỉ hợp lệ không chỉ là một con số

Một con trỏ lưu địa chỉ, nhưng việc địa chỉ có thể truy cập được về mặt phần cứng không đồng nghĩa chương trình được phép dùng nó. Để thao tác hợp lệ, cần xét:

- Vùng nhớ đã được cấp phát hoặc ánh xạ và còn tồn tại.
- Địa chỉ nằm trong phạm vi đối tượng được phép truy cập.
- Kích thước thao tác không vượt ranh giới.
- Kiểu truy cập, alignment và quy tắc aliasing phù hợp.
- Đối tượng đã được khởi tạo theo yêu cầu.
- Không có thao tác đồng thời làm vùng nhớ bị thay đổi hoặc giải phóng ngoài đồng bộ.

Một con trỏ có thể vẫn chứa địa chỉ cũ sau `free()`. Giá trị số của con trỏ chưa chắc thay đổi, nhưng đối tượng mà nó từng trỏ tới đã hết vòng đời. Dereference con trỏ đó là không hợp lệ.

### 2.2. Stack, heap và vùng dữ liệu tĩnh

Không gian địa chỉ của tiến trình thường có các vùng logic sau:

| Vùng | Công dụng thường gặp | Vòng đời điển hình |
|---|---|---|
| Text/code | Mã lệnh chương trình và thư viện | Trong thời gian tiến trình hoặc mapping |
| Data/BSS | Biến toàn cục và biến static | Từ lúc chương trình được nạp tới khi kết thúc |
| Stack | Biến cục bộ, tham số, địa chỉ trả về và frame gọi hàm | Theo vòng đời lời gọi hàm/thread |
| Heap | Đối tượng cấp phát động | Từ khi cấp phát tới khi giải phóng |
| Memory mapping | Tệp ánh xạ, shared memory, thư viện | Theo vòng đời mapping và đối tượng nền |

Stack và heap là cách tổ chức phổ biến, không phải mô hình bắt buộc giống hệt trên mọi kiến trúc. Compiler có thể tối ưu biến vào thanh ghi; runtime có thể dùng allocator riêng; hệ điều hành quản lý mapping theo trang.

### 2.3. Lifetime và dangling pointer

Một **dangling pointer** là con trỏ còn giữ địa chỉ nhưng đối tượng đích không còn hợp lệ. Các tình huống phổ biến:

- Con trỏ trỏ tới vùng heap đã `free()` hoặc `delete`.
- Trả về địa chỉ biến cục bộ của hàm đã kết thúc.
- Giữ con trỏ tới phần tử vector/container sau khi container reallocate.
- Giữ con trỏ tới buffer đã được thay thế hoặc unmap.
- Một luồng giải phóng đối tượng trong khi luồng khác còn dùng.

Đặt con trỏ về `NULL` hoặc `nullptr` sau khi giải phóng có thể giúp tránh tái sử dụng chính biến con trỏ đó, nhưng không sửa các bản sao alias khác. Cách phòng ngừa tốt hơn là xác định rõ quyền sở hữu và vòng đời của đối tượng.

### 2.4. Quy tắc truy cập mảng trong C

Mảng có `n` phần tử, chỉ số hợp lệ là từ 0 tới `n - 1`. Con trỏ có thể được tính tới vị trí one-past-the-end để dùng trong một số phép so sánh hoặc lặp, nhưng không được dereference vị trí đó.

~~~c
int values[4] = {10, 20, 30, 40};

int first = values[0];   /* hợp lệ */
int last = values[3];    /* hợp lệ */

/* values[4] nằm ngoài mảng: không được đọc hoặc ghi. */
~~~

Trong C, việc hình thành hoặc sử dụng con trỏ ngoài phạm vi cho phép của cùng đối tượng mảng cũng bị giới hạn bởi quy tắc pointer arithmetic. Không nên dựa vào việc địa chỉ đó tình cờ nằm trong một trang RAM có thể đọc được.

## 3. Tràn bộ đệm (Buffer Overflow)

### 3.1. Cơ chế lỗi

Buffer overflow xảy ra khi chương trình ghi nhiều byte hơn dung lượng đã cấp cho buffer. Các byte vượt giới hạn có thể ghi đè vùng nhớ lân cận như biến khác, metadata allocator hoặc dữ liệu điều khiển. Vị trí bị ảnh hưởng phụ thuộc layout, compiler, allocator, kiến trúc và cách chương trình chạy.

Ví dụ:

~~~c
#include <string.h>

void copy_name(const char *input) {
    char name[8];
    strcpy(name, input); /* nguy hiểm nếu input dài hơn 7 byte */
}
~~~

Mảng `name` chỉ chứa tối đa 8 byte, bao gồm byte NUL nếu lưu chuỗi C. Nếu đầu vào có 8 ký tự trở lên, `strcpy()` còn phải ghi byte kết thúc chuỗi ngoài mảng. Đây là lỗi ghi vượt buffer.

### 3.2. Stack-based buffer overflow

Nếu buffer nằm trong stack frame, ghi vượt có thể làm hỏng biến cục bộ khác hoặc dữ liệu điều khiển được lưu trên stack. Trên một số cấu hình, dữ liệu điều khiển bị ảnh hưởng có thể gồm địa chỉ trả về hoặc thông tin phục vụ điều khiển luồng.

Không nên giả định mọi stack frame có layout giống nhau. Compiler có thể đổi thứ tự biến, thêm padding, bỏ biến hoặc dùng thanh ghi. Stack protector và các cơ chế bảo vệ cũng thay đổi bố trí. Điều cốt lõi là ghi vượt một đối tượng vẫn là lỗi, bất kể dữ liệu kế bên là gì.

### 3.3. Heap-based buffer overflow

Buffer trên heap thường được cấp phát bằng `malloc()`, `calloc()`, `realloc()` hoặc `new`. Ghi vượt có thể làm hỏng đối tượng cấp phát khác, metadata allocator hoặc dữ liệu mà chương trình sẽ sử dụng sau đó.

Heap overflow không nhất thiết làm chương trình sập ngay. Dữ liệu hỏng có thể chỉ được dùng ở thời điểm khác, khiến lỗi khó tái hiện. Nếu đối tượng bị ảnh hưởng là con trỏ, độ dài hoặc trạng thái quyền truy cập, hậu quả có thể nghiêm trọng.

### 3.4. Buffer over-read

Đọc vượt buffer không ghi đè dữ liệu nhưng có thể làm lộ nội dung ngoài vùng dữ liệu dự kiến. Ví dụ, chương trình gửi `sizeof(buffer)` byte qua mạng trong khi chỉ có `length` byte đầu được khởi tạo. Phần còn lại có thể chứa dữ liệu cũ trong bộ nhớ.

Lỗi over-read có thể làm lộ dữ liệu nhạy cảm, như dữ liệu của request trước, cấu trúc nội bộ hoặc nội dung chưa được khởi tạo. Khi gửi buffer, cần truyền đúng số byte hợp lệ, không chỉ kích thước tối đa đã cấp phát.

### 3.5. Cách sửa: kiểm tra độ dài trước khi sao chép

Một cách an toàn hơn là dùng độ dài tường minh và từ chối đầu vào quá lớn:

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <string.h>

bool copy_name(char *destination,
               size_t destination_size,
               const char *source,
               size_t source_length) {
    if (destination == NULL || source == NULL ||
        destination_size == 0) {
        return false;
    }

    /* Cần chỗ cho source_length byte và byte NUL. */
    if (source_length >= destination_size) {
        return false;
    }

    memcpy(destination, source, source_length);
    destination[source_length] = '\0';
    return true;
}
~~~

Hàm giả định `source` trỏ tới ít nhất `source_length` byte hợp lệ và hai vùng không chồng lấp. Nếu có thể chồng lấp, cần dùng `memmove()` hoặc thiết kế lại API. Trong mã thực tế, cần thống nhất độ dài tính theo byte hay ký tự; với UTF-8, số byte và số ký tự không giống nhau.

### 3.6. Vì sao một số hàm chuỗi dễ gây lỗi?

- `gets()` không nhận giới hạn kích thước buffer và đã bị loại khỏi chuẩn C hiện đại.
- `strcpy()` không kiểm tra dung lượng đích.
- `strcat()` cần vùng đích đủ chỗ cho chuỗi hiện tại, chuỗi nối thêm và byte NUL.
- `sprintf()` không giới hạn số byte được ghi; `snprintf()` có tham số kích thước nhưng vẫn cần kiểm tra giá trị trả về để biết nội dung có bị cắt.
- `strncpy()` không phải lúc nào cũng tự thêm NUL nếu nguồn dài bằng hoặc vượt giới hạn; tên hàm không bảo đảm nó luôn tạo chuỗi C hợp lệ.

Không có hàm nào tự động thay thế việc xác định kích thước, đơn vị độ dài và hợp đồng dữ liệu. Cần kiểm tra kết quả và quy tắc kết thúc chuỗi ở mọi đường đi.

## 4. Truy cập ngoài biên (Out-of-Bounds)

### 4.1. OOB read và OOB write

**Out-of-bounds read** đọc dữ liệu nằm ngoài đối tượng; **out-of-bounds write** ghi dữ liệu ngoài đối tượng. Buffer overflow thường là một dạng OOB write, nhưng OOB còn bao gồm chỉ số sai, pointer arithmetic sai và truy cập sai slice.

Ví dụ lỗi off-by-one:

~~~c
#include <stddef.h>

void initialize(int *items, size_t count) {
    for (size_t i = 0; i <= count; ++i) {
        items[i] = 0; /* vòng lặp chạm items[count] */
    }
}
~~~

Điều kiện đúng là `i < count`. Khi `i == count`, chỉ số đã nằm one-past-the-end.

### 4.2. Chỉ số âm và chuyển kiểu

Nếu chỉ số là kiểu signed, giá trị âm cũng có thể gây OOB. Nếu đổi một số âm sang kiểu unsigned, giá trị có thể trở thành một số rất lớn theo quy tắc modulo của kiểu đích.

~~~c
#include <stddef.h>

int index = -1;
size_t position = (size_t)index;

/* position có thể là số unsigned rất lớn; không dùng để truy cập mảng. */
~~~

Cần kiểm tra dấu trước khi chuyển kiểu và kiểm tra giới hạn trước khi truy cập. Các trường length nhận từ mạng hoặc tệp không nên được tin cậy chỉ vì đã chuyển sang `size_t`.

### 4.3. OOB trong slice và pointer arithmetic

Với một vùng dữ liệu có base và length, điều kiện truy cập cần bảo đảm offset nằm trong vùng và kích thước thao tác không vượt phần còn lại.

~~~c
#include <stdbool.h>
#include <stddef.h>

bool range_is_valid(size_t total,
                    size_t offset,
                    size_t length) {
    return offset <= total && length <= total - offset;
}
~~~

Kiểm tra `offset <= total` trước rồi mới tính `total - offset` giúp tránh phép trừ unsigned bị wrap. Nếu chỉ kiểm tra `offset + length <= total`, phép cộng có thể overflow trước khi so sánh.

Sau khi kiểm tra, chương trình vẫn phải bảo đảm vùng nhớ không bị giải phóng, thay đổi kích thước hoặc thay thế đồng thời trước lúc sử dụng. Kiểm tra biên không tự giải quyết lỗi lifetime hoặc race condition.

### 4.4. Đọc qua ranh giới đối tượng

Một địa chỉ có thể nằm trong vùng nhớ đã map nhưng vẫn vượt khỏi đối tượng logic mà chương trình được phép truy cập. Ví dụ, một buffer 16 byte nằm trong trang nhớ 4 KiB; đọc byte thứ 17 có thể không gây page fault, nhưng vẫn vượt buffer.

Vì vậy, kiểm tra ở cấp trang của MMU không thay thế kiểm tra bounds ở cấp đối tượng. Nhiều lỗi OOB không làm tiến trình sập ngay vì địa chỉ vẫn thuộc trang được ánh xạ.

## 5. Use-after-free (UAF)

### 5.1. Cơ chế lỗi

Use-after-free xảy ra khi chương trình tiếp tục đọc hoặc ghi qua con trỏ sau khi vùng nhớ đã được giải phóng:

~~~c
#include <stdlib.h>
#include <stdio.h>

int main(void) {
    int *value = malloc(sizeof *value);
    if (value == NULL) {
        return 1;
    }

    *value = 42;
    free(value);

    printf("%d\n", *value); /* use-after-free */
    return 0;
}
~~~

Sau `free(value)`, chương trình không còn quyền sử dụng đối tượng cũ. Allocator có thể tái sử dụng vùng nhớ đó cho một cấp phát khác, ghi metadata vào đó hoặc giữ nguyên byte cũ trong một thời gian. Không có bảo đảm rằng giá trị đọc được sẽ là 42 hay bất kỳ giá trị cụ thể nào.

### 5.2. Vì sao UAF nguy hiểm?

UAF có thể dẫn tới:

- Crash khi truy cập vùng nhớ đã bị thu hồi hoặc bảo vệ.
- Đọc dữ liệu mới được cấp phát cho đối tượng khác.
- Ghi đè dữ liệu của đối tượng khác nếu allocator tái sử dụng vùng nhớ.
- Vi phạm kiểm tra quyền hoặc trạng thái vì con trỏ cũ trỏ tới đối tượng mới.
- Hành vi không xác định, khiến compiler tối ưu dựa trên giả định chương trình không có lỗi lifetime.

Trong một số tình huống, kẻ tấn công có thể tác động tới việc tái sử dụng vùng nhớ và làm tăng khả năng kiểm soát dữ liệu bị truy cập. Đây là lý do UAF thường được xếp vào nhóm lỗi bảo mật nghiêm trọng.

### 5.3. Aliasing: đặt con trỏ về NULL chưa đủ

~~~c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int *first = malloc(sizeof *first);
    if (first == NULL) return 1;
    int *alias = first;

    free(first);
    first = NULL;

    /* alias vẫn là dangling pointer. */
    printf("%d\n", *alias); /* use-after-free */
    return 0;
}
~~~

Hai biến `first` và `alias` cùng giữ địa chỉ. Gán `first = NULL` không thay đổi `alias`. Vì vậy, cần quản lý quyền sở hữu và quy tắc mượn tham chiếu thay vì chỉ dựa vào việc xóa giá trị một biến con trỏ.

### 5.4. Trả về địa chỉ biến cục bộ

~~~c
int *make_value(void) {
    int local = 10;
    return &local; /* sai: local hết lifetime khi hàm kết thúc */
}
~~~

Khi hàm kết thúc, biến `local` không còn tồn tại. Con trỏ trả về là dangling pointer. Nếu cần trả một giá trị, hãy trả theo value; nếu cần vùng nhớ sống lâu hơn, dùng vùng nhớ có lifetime phù hợp và xác định rõ bên sở hữu.

### 5.5. Cách phòng ngừa UAF

- Xác định một chủ sở hữu chịu trách nhiệm giải phóng đối tượng.
- Quy định rõ thời điểm các tham chiếu không còn được dùng.
- Tránh lưu con trỏ lâu hơn lifetime của đối tượng.
- Dùng RAII và smart pointer trong C++ khi phù hợp.
- Trong C, dùng API ownership rõ ràng và quy ước chuyển giao quyền sở hữu.
- Khi có nhiều luồng, đồng bộ việc truy cập và giải phóng.
- Không giữ pointer/reference tới phần tử container qua thao tác có thể reallocate hoặc erase.
- Kiểm thử đường lỗi, cancellation và shutdown, không chỉ đường chạy thành công.

Gán con trỏ về `NULL` sau khi `free()` là biện pháp phụ có ích cho biến sở hữu, nhưng không thay thế quản lý alias và lifetime.

## 6. Lỗi lifetime liên quan: double free, invalid free và use-after-return

### 6.1. Double free

Double free xảy ra khi cùng một vùng nhớ được giải phóng nhiều lần:

~~~c
#include <stdlib.h>

int main(void) {
    int *p = malloc(sizeof *p);
    if (p != NULL) {
        free(p);
        free(p); /* double free */
    }
    return 0;
}
~~~

Double free có thể làm hỏng trạng thái allocator hoặc khiến chương trình bị dừng. Một biến con trỏ chỉ nên được giải phóng đúng một lần theo hợp đồng ownership. Khi quyền sở hữu được chuyển sang hàm khác, bên gửi không nên tiếp tục giải phóng nếu hợp đồng đã chuyển quyền.

### 6.2. Invalid free

`free()` chỉ được gọi với con trỏ trả về từ allocator tương ứng và chưa được giải phóng, hoặc `NULL`. Không được truyền con trỏ tới biến stack, con trỏ giữa một allocation, con trỏ đã bị free hoặc con trỏ từ allocator không tương thích.

~~~c
#include <stdlib.h>

int main(void) {
    int values[4];
    free(values); /* invalid free: values không đến từ malloc/calloc/realloc */
    return 0;
}
~~~

### 6.3. Use-after-return

Use-after-return là trường hợp con trỏ hoặc tham chiếu được giữ sau khi stack frame chứa đối tượng đã kết thúc. Nó có cùng gốc lifetime với UAF, dù vùng nhớ ban đầu là stack chứ không phải heap.

Một số sanitizer có thể phát hiện một phần trường hợp này, nhưng việc phát hiện phụ thuộc cấu hình compiler và runtime. Quy tắc phòng ngừa vẫn là không để tham chiếu vượt quá lifetime của đối tượng.

## 7. Integer overflow có thể dẫn tới lỗi bộ nhớ

### 7.1. Cấp phát buffer quá nhỏ

Giả sử chương trình cần cấp phát `count` phần tử, mỗi phần tử `element_size` byte:

\[
allocation\_size = count \times element\_size
\]

Nếu phép nhân unsigned overflow, kết quả có thể nhỏ hơn kích thước cần thiết. Sau đó vòng lặp ghi đủ `count` phần tử sẽ vượt vùng đã cấp phát.

Mẫu kiểm tra trước phép nhân:

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

void *allocate_array(size_t count, size_t element_size) {
    if (element_size != 0 && count > SIZE_MAX / element_size) {
        return NULL;
    }

    size_t bytes = count * element_size;
    return malloc(bytes);
}
~~~

Kiểm tra này ngăn phép nhân vượt `SIZE_MAX`. Ứng dụng vẫn cần đặt giới hạn nghiệp vụ, xử lý `malloc()` thất bại và kiểm tra các phép cộng kích thước bổ sung như header hoặc terminator.

### 7.2. Kiểm tra sau khi tính có thể đã quá muộn

Mẫu sau không an toàn:

~~~c
#include <stddef.h>

size_t count = 100;
size_t element_size = 16;
size_t bytes = count * element_size;
if (bytes / element_size != count) {
    /* phát hiện tràn - nhưng phép chia có thể không đủ để xử lý mọi trường hợp */
}
~~~

Ngoài vấn đề `element_size == 0`, phép nhân đã diễn ra theo modulo trước khi kiểm tra. Cách đúng là kiểm tra giới hạn trước phép nhân, hoặc dùng API checked arithmetic phù hợp.

### 7.3. Cộng offset và độ dài

Khi phân tích packet hoặc file, biểu thức `offset + length` có thể overflow. Kiểm tra bằng `offset <= total` và `length <= total - offset` an toàn hơn vì tránh phép cộng trước kiểm tra.

Integer overflow vì vậy thường là mắt xích dẫn tới OOB, chứ không phải một loại lỗi truy cập bộ nhớ riêng biệt trong mọi trường hợp.

## 8. Lỗi bộ nhớ trong môi trường đa luồng

### 8.1. Race giữa truy cập và giải phóng

Một luồng có thể lấy con trỏ từ cấu trúc dùng chung; luồng khác đồng thời giải phóng đối tượng. Nếu không có đồng bộ lifetime, luồng thứ nhất có thể dereference sau khi vùng nhớ đã bị thu hồi.

Ví dụ khái niệm:

    Thread A                         Thread B
       |                                |
       | lấy pointer P                  |
       |                                | free(P)
       | đọc P->field                   |
       |                                |

Việc mỗi thao tác đọc/ghi riêng lẻ có vẻ hợp lệ không bảo đảm toàn bộ chuỗi thao tác an toàn. Cần khóa, reference counting, hazard pointer, epoch-based reclamation hoặc cơ chế lifetime phù hợp.

### 8.2. Data race và memory safety

Data race trong C/C++ xảy ra khi các luồng truy cập cùng vị trí bộ nhớ đồng thời, ít nhất một thao tác ghi, và không có đồng bộ phù hợp theo mô hình bộ nhớ. Data race có thể là undefined behavior và làm hỏng trạng thái dùng chung.

Không phải mọi data race đều trực tiếp tạo OOB hoặc UAF, nhưng race có thể làm sai pointer, length, trạng thái ownership hoặc thứ tự giải phóng. Vì vậy, đồng bộ là một phần quan trọng của memory safety.

### 8.3. Reallocation và invalidated pointer

Các container động như vector có thể di chuyển vùng lưu trữ khi tăng capacity. Con trỏ, reference hoặc iterator tới phần tử cũ có thể mất hiệu lực sau thao tác reallocation.

Trong C, `realloc()` có thể trả về địa chỉ mới và giải phóng allocation cũ nếu di chuyển thành công. Không nên tiếp tục dùng pointer cũ sau khi `realloc()` thành công; cần lưu kết quả vào biến tạm để không mất pointer gốc khi cấp phát thất bại.

~~~c
#include <stdlib.h>

void *memory = malloc(16);
size_t new_size = 32;
void *new_memory = realloc(memory, new_size);
if (new_memory == NULL) {
    /* memory cũ vẫn còn hợp lệ; xử lý lỗi */
} else {
    memory = new_memory;
    /* các con trỏ trỏ vào allocation cũ cần được tính lại */
}
free(memory);
~~~

Đây là lý do việc lưu pointer vào một cấu trúc khác hoặc chia sẻ pointer giữa thread cần có quy tắc invalidation rõ.

## 9. Cách phòng ngừa ở cấp thiết kế và ngôn ngữ

### 9.1. Bounds checking

Kiểm tra index, offset và length trước khi truy cập. Nên truyền buffer kèm kích thước thay vì chỉ truyền con trỏ.

Một API như:

~~~c
bool parse_packet(const unsigned char *data, size_t length);
~~~

cho phép parser kiểm tra còn đủ byte trước khi đọc trường tiếp theo. Nếu chỉ nhận `data` mà không có `length`, hàm không thể tự biết ranh giới buffer một cách đáng tin cậy.

### 9.2. Ownership và lifetime rõ ràng

Mỗi allocation cần có quy tắc:

- Ai tạo?
- Ai sở hữu?
- Khi nào ownership được chuyển?
- Ai được mượn tham chiếu?
- Mượn trong bao lâu?
- Ai giải phóng?
- Điều gì xảy ra khi thao tác lỗi hoặc bị hủy?

Trong C++, RAII giúp gắn lifetime tài nguyên với lifetime đối tượng. `std::unique_ptr` biểu diễn quyền sở hữu độc nhất; `std::shared_ptr` dùng reference counting cho quyền sở hữu chia sẻ; `std::weak_ptr` tạo tham chiếu không sở hữu để tránh một số chu trình. Tuy nhiên, `shared_ptr` không tự bảo vệ dữ liệu đối tượng khỏi data race và không làm mọi raw pointer alias an toàn.

### 9.3. Slice và span có độ dài

Các kiểu mang cả con trỏ và độ dài như `std::span` trong C++ hoặc slice trong Rust giúp API thể hiện phạm vi dữ liệu. Chúng giảm việc truyền pointer trần mà không có kích thước.

Tuy nhiên, `std::span` không sở hữu vùng nhớ và không kéo dài lifetime của buffer. Nếu vùng nhớ nền bị giải phóng hoặc reallocate, span cũng trở nên không hợp lệ. Trong Rust, borrow checker kiểm tra nhiều quy tắc lifetime và aliasing ở compile time trong safe code; `unsafe` vẫn có thể vi phạm các quy tắc đó.

### 9.4. Chọn ngôn ngữ và API phù hợp

Ngôn ngữ có quản lý bộ nhớ tự động hoặc kiểm tra lifetime có thể loại bỏ nhiều lớp lỗi trong code thông thường:

- Java, C# và các runtime managed thường kiểm tra bounds mảng và quản lý lifetime object bằng garbage collector.
- Rust safe code dùng ownership/borrowing để ngăn nhiều trường hợp dangling reference và aliasing không an toàn.
- C/C++ cho phép kiểm soát thấp và tương tác phần cứng tốt, nhưng lập trình viên chịu nhiều trách nhiệm về bounds, ownership và lifetime.

Không ngôn ngữ nào tự loại bỏ mọi lỗi bảo mật. Managed runtime vẫn có lỗi logic, resource exhaustion, native extension và FFI không an toàn. Rust cũng có thể có lỗi trong `unsafe`, logic quyền truy cập hoặc giao thức dữ liệu.

## 10. Cơ chế giảm thiểu ở compiler, runtime và hệ điều hành

Các biện pháp phòng thủ thường được xếp thành nhiều lớp. Chúng làm khó khai thác hoặc phát hiện lỗi sớm, nhưng không thay thế việc sửa lỗi gốc.

| Cơ chế | Mục tiêu | Giới hạn |
|---|---|---|
| Stack canary / stack protector | Phát hiện một số ghi đè stack trước khi hàm trả về | Không phát hiện mọi heap overflow hoặc OOB |
| ASLR | Ngẫu nhiên hóa vị trí vùng nhớ | Không sửa lỗi; hiệu quả phụ thuộc entropy và rò rỉ địa chỉ |
| PIE | Cho phép executable được nạp ở địa chỉ thay đổi, hỗ trợ ASLR | Không phải kiểm tra bounds |
| NX / DEP | Ngăn thực thi mã từ trang dữ liệu không được phép | Không ngăn ghi sai hoặc code-reuse attack |
| RELRO | Bảo vệ một số vùng dữ liệu liên kết động khỏi bị ghi sau relocation | Không ngăn mọi lỗi memory safety |
| Control-Flow Integrity (CFI) | Hạn chế một số chuyển điều khiển không hợp lệ | Phạm vi phụ thuộc kiểu CFI và phần mã được instrument |
| Shadow stack | Bảo vệ địa chỉ trả về khỏi một số kiểu ghi đè | Không bảo vệ mọi con trỏ và dữ liệu |
| Guard pages | Tạo vùng không truy cập cạnh một số allocation/stack | Không bắt mọi OOB nhỏ vẫn nằm trong trang hợp lệ |
| Memory tagging | Gắn tag cho pointer/vùng nhớ để phát hiện một số truy cập sai | Khả năng và độ bao phủ phụ thuộc phần cứng/runtime |

### 10.1. Stack canary

Compiler có thể chèn giá trị canary giữa buffer stack và một số dữ liệu điều khiển. Khi hàm sắp trả về, chương trình kiểm tra canary có bị thay đổi hay không. Nếu bị ghi đè, runtime có thể dừng tiến trình.

Canary chủ yếu phát hiện một số dạng stack overwrite. Nó không đảm bảo mọi biến cục bộ đều được bảo vệ, không ngăn OOB read và không giải quyết use-after-free.

### 10.2. ASLR và PIE

ASLR ngẫu nhiên hóa vị trí các vùng như stack, heap, thư viện và mapping. PIE cho phép executable chính được nạp ở vị trí thay đổi. Chúng làm địa chỉ khó đoán hơn, nhưng nếu chương trình làm lộ địa chỉ hoặc có nguồn entropy thấp, lợi ích giảm.

### 10.3. NX/DEP và CFI

NX/DEP đánh dấu một số trang bộ nhớ là không thực thi, giúp ngăn chạy mã trực tiếp từ buffer dữ liệu. CFI kiểm soát một số cạnh chuyển điều khiển để giảm khả năng nhảy tới đích tùy ý. Cả hai là lớp giảm thiểu khai thác, không phải cơ chế bounds checking.

### 10.4. Memory tagging

Một số kiến trúc hỗ trợ gắn tag vào pointer hoặc granule bộ nhớ. Khi truy cập, tag pointer được đối chiếu với tag vùng nhớ. Tag không khớp có thể tạo lỗi để phát hiện use-after-free hoặc OOB trong phạm vi mà cơ chế bao phủ.

Memory tagging thường có xác suất hoặc giới hạn độ phân giải nhất định; không nên coi nó là chứng minh tuyệt đối rằng mọi truy cập đều hợp lệ.

## 11. Phát hiện lỗi trong quá trình phát triển

### 11.1. AddressSanitizer (ASan)

AddressSanitizer instrument mã để phát hiện nhiều lỗi như heap/stack/global out-of-bounds, use-after-free và một số use-after-return. Khi phát hiện, runtime thường dừng và báo vị trí truy cập lỗi cùng stack trace.

Ví dụ build với Clang hoặc GCC trên nền tảng hỗ trợ:

~~~sh
clang -g -O1 -fsanitize=address -fno-omit-frame-pointer app.c -o app_asan
~~~

ASan có overhead về bộ nhớ và thời gian chạy, nên thường dùng trong kiểm thử và môi trường staging. Nó chỉ phát hiện lỗi trên đường thực thi đã chạy và trong phạm vi instrumentation.

### 11.2. UndefinedBehaviorSanitizer (UBSan)

UBSan phát hiện một số hành vi không xác định như signed integer overflow, một số trường hợp alignment sai, shift không hợp lệ và các lỗi khác tùy cấu hình.

~~~sh
clang -g -O1 -fsanitize=undefined app.c -o app_ubsan
~~~

UBSan không phải công cụ phát hiện mọi OOB. Có thể kết hợp ASan và UBSan để tăng độ bao phủ, nhưng vẫn cần test và review.

### 11.3. MemorySanitizer và ThreadSanitizer

- **MemorySanitizer (MSan):** phát hiện việc sử dụng giá trị chưa khởi tạo trong các tình huống được instrument và runtime hỗ trợ.
- **ThreadSanitizer (TSan):** phát hiện nhiều data race giữa các thread.

TSan không phải bộ kiểm tra UAF tổng quát, nhưng có ích khi điều tra race có thể dẫn tới lifetime bug. MSan cần môi trường build phù hợp và thường yêu cầu các dependency được instrument đồng bộ.

### 11.4. Valgrind Memcheck

Memcheck theo dõi truy cập bộ nhớ và trạng thái khởi tạo trong lúc chạy trên các nền tảng được hỗ trợ. Nó có thể phát hiện invalid read/write, use-after-free, double free và một số leak. Chi phí chạy thường cao, nhưng hữu ích khi không thể dùng sanitizer tương ứng.

### 11.5. Static analysis và code review

Static analyzer có thể tìm các đường đi có nguy cơ như copy không kiểm tra độ dài, dereference sau free, integer overflow trước cấp phát hoặc đường thoát làm mất ownership.

Code review nên tập trung vào:

- Nguồn gốc và kích thước buffer.
- Đơn vị length: byte, phần tử hay ký tự.
- Lifetime và ownership của pointer/reference.
- Các nhánh lỗi, timeout, cancellation và shutdown.
- Thao tác reallocation hoặc resize.
- Đồng bộ giữa truy cập và giải phóng.
- Chuyển kiểu signed/unsigned và phép tính kích thước.

## 12. Fuzzing và kiểm thử biên

### 12.1. Fuzz testing

Fuzzing đưa nhiều đầu vào khác nhau vào parser hoặc API để tìm crash, sanitizer report, timeout hoặc kết quả bất thường. Coverage-guided fuzzer có thể dùng thông tin coverage để tạo đầu vào mới đi sâu hơn vào các nhánh chương trình.

Ví dụ một parser nhận gói tin có header và payload. Fuzzer nên tạo:

- Header ngắn hơn kích thước tối thiểu.
- Length lớn hơn buffer thực tế.
- Length bằng 0 và giá trị cực đại.
- Trường lặp, trường trùng hoặc thứ tự bất thường.
- Payload bị cắt giữa một trường.
- Dữ liệu có encoding sai.
- Nhiều phần tử với tổng kích thước vượt giới hạn.

Khi chạy cùng ASan/UBSan, fuzzing có thể phát hiện nhiều đường OOB và integer overflow mà test thông thường bỏ sót.

### 12.2. Boundary testing

Với buffer có capacity N, cần kiểm thử các giá trị như:

- 0 byte.
- 1 byte.
- N - 1 byte.
- N byte.
- N + 1 byte.
- Kích thước lớn nhất được giao thức cho phép.
- Kích thước lớn hơn giới hạn.

Với index, kiểm tra 0, N - 1, N và giá trị âm nếu kiểu cho phép. Với lifetime, kiểm tra giải phóng đúng một lần, alias còn tồn tại, lỗi cấp phát và shutdown đồng thời.

### 12.3. Reproducibility và triage

Khi sanitizer hoặc fuzzer tìm được lỗi:

1. Lưu input gây lỗi và cấu hình build.
2. Ghi lại stack trace, sanitizer report và phiên bản binary.
3. Thu nhỏ input (minimize) nếu có thể.
4. Xác định đối tượng bị truy cập, phạm vi hợp lệ và thời điểm lifetime kết thúc.
5. Sửa nguyên nhân gốc, không chỉ thêm một điều kiện che triệu chứng.
6. Thêm regression test để giữ lỗi không tái xuất hiện.

Không nên bỏ qua sanitizer report chỉ vì lỗi không tái hiện trong production. Undefined behavior có thể thay đổi theo compiler, tối ưu hóa, allocator và môi trường.

## 13. Quy trình thiết kế an toàn cho buffer và đối tượng

Một quy trình thực tế khi xử lý dữ liệu bên ngoài:

1. **Nhận dữ liệu kèm độ dài:** không giả định chuỗi luôn có NUL hoặc packet luôn đầy đủ.
2. **Kiểm tra giới hạn:** xác minh độ dài, số phần tử và kích thước tối đa trước khi cấp phát.
3. **Kiểm tra phép tính:** tránh overflow trong `count * size`, `offset + length` và các phép cộng header.
4. **Cấp phát có kiểm tra:** xử lý trường hợp allocator trả lỗi; không dùng buffer chưa được cấp phát.
5. **Parse theo phạm vi:** trước mỗi lần đọc trường, xác minh còn đủ byte.
6. **Xác định ownership:** ghi rõ ai sở hữu buffer và ai chỉ mượn tham chiếu.
7. **Đồng bộ lifetime:** không giải phóng hoặc reallocate khi thread khác còn truy cập.
8. **Giải phóng đúng một lần:** dọn dẹp ở cả đường thành công và lỗi.
9. **Instrument và kiểm thử:** chạy sanitizer, static analysis, fuzzing và boundary tests.
10. **Bật lớp giảm thiểu khi triển khai:** dùng compiler flags và OS hardening phù hợp.

Một parser an toàn cần coi dữ liệu đầu vào là không đáng tin cậy, kể cả khi dữ liệu đến từ tiến trình nội bộ. Lỗi trong một tiến trình có thể làm hỏng shared memory hoặc message mà tiến trình khác tin dùng.

## 14. Ví dụ tổng hợp: xử lý packet có length field

Giả sử một packet có header 4 byte chứa payload length dạng unsigned 32 bit, tiếp theo là payload. Parser nhận con trỏ và kích thước packet:

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

bool parse_packet(const uint8_t *packet,
                  size_t packet_size,
                  const uint8_t **payload,
                  size_t *payload_size) {
    const size_t header_size = 4;

    if (packet == NULL || payload == NULL || payload_size == NULL) {
        return false;
    }

    if (packet_size < header_size) {
        return false;
    }

    uint32_t wire_length =
        ((uint32_t)packet[0] << 24) |
        ((uint32_t)packet[1] << 16) |
        ((uint32_t)packet[2] << 8)  |
        (uint32_t)packet[3];

    size_t length = (size_t)wire_length;

    if (length > packet_size - header_size) {
        return false;
    }

    *payload = packet + header_size;
    *payload_size = length;
    return true;
}
~~~

Ví dụ này kiểm tra header đủ dài trước khi đọc 4 byte và so sánh payload length với phần còn lại. Nó giả định packet đã nằm trong vùng nhớ hợp lệ có ít nhất `packet_size` byte và giao thức dùng big-endian cho trường length. Ứng dụng thực tế còn cần giới hạn payload theo chính sách, xác thực kiểu/version và xử lý dữ liệu sau parse mà không vượt lifetime của packet.

Nếu parser cấp phát một bản sao payload, cần kiểm tra kích thước trước cấp phát. Nếu chỉ trả pointer trỏ vào packet gốc, caller phải bảo đảm packet còn sống trong suốt thời gian sử dụng payload.

## 15. Những nhầm lẫn thường gặp

**“Địa chỉ nằm trong RAM thì truy cập được.”** Không. Địa chỉ có thể nằm trong trang đã map nhưng vượt đối tượng, hoặc đối tượng đã hết lifetime.

**“Thêm NUL vào cuối là đủ an toàn.”** Không. Cần bảo đảm có chỗ cho byte NUL trước khi ghi; nếu buffer đã đầy, thao tác thêm NUL cũng có thể overflow.

**“Đặt pointer về NULL sau free là hết UAF.”** Chỉ biến pointer đó được cập nhật. Các alias khác vẫn có thể dangling.

**“Mọi lỗi OOB đều gây crash.”** Không. Địa chỉ có thể vẫn nằm trong trang hợp lệ; chương trình có thể đọc nhầm dữ liệu hoặc âm thầm ghi hỏng trạng thái.

**“Stack canary ngăn mọi buffer overflow.”** Canary chỉ phát hiện một số dạng ghi đè stack ở điểm kiểm tra. Nó không bảo vệ mọi buffer hoặc heap.

**“ASLR và NX sửa được lỗi memory safety.”** Đây là lớp giảm thiểu khai thác; code vẫn có lỗi và có thể gây crash, leak hoặc bị khai thác bằng kỹ thuật khác.

**“Smart pointer tự ngăn mọi use-after-free.”** Smart pointer giúp quản lý ownership, nhưng raw pointer/reference alias, data race và lifetime của vùng nhớ bên ngoài vẫn cần được kiểm soát.

**“Kiểm tra length một lần là đủ.”** Vùng nhớ có thể bị reallocate, unmap hoặc giải phóng sau lần kiểm tra. Cần bảo đảm lifetime ổn định trong suốt thao tác sử dụng.

## 16. Kết nối với nền tảng hệ thống máy tính

An toàn bộ nhớ kết nối trực tiếp với các lớp nền tảng:

- **Biểu diễn dữ liệu:** độ rộng số nguyên, signedness và integer overflow có thể làm sai kích thước buffer hoặc offset.
- **CPU và ISA:** load/store, pointer arithmetic, alignment và quyền truy cập trang ảnh hưởng cách lỗi biểu hiện.
- **Compiler:** tối ưu hóa dựa trên quy tắc ngôn ngữ; undefined behavior có thể làm chương trình hoạt động khác dự đoán.
- **Bộ nhớ ảo:** page table, guard page, stack/heap mapping và ASLR ảnh hưởng khả năng truy cập và giảm thiểu khai thác.
- **Hệ điều hành:** allocator, memory protection, process isolation và signal/exception xử lý một số lỗi truy cập.
- **Đồng thời:** race condition giữa truy cập, reallocation và giải phóng có thể tạo UAF hoặc dữ liệu không nhất quán.
- **Mạng và I/O:** parser xử lý dữ liệu không đáng tin cậy phải kiểm tra length, framing và giới hạn trước khi đọc/ghi.
- **Bảo mật hệ thống:** canary, NX, CFI, sanitizer, fuzzing và hardening tạo nhiều lớp phát hiện hoặc giảm thiểu.

Khi điều tra một lỗi bộ nhớ, hãy xác định đối tượng nào bị truy cập, kích thước và lifetime hợp lệ của nó, thao tác nào làm vượt biên hoặc kết thúc lifetime, rồi lần ngược tới dữ liệu đầu vào và phép tính tạo ra trạng thái sai. Sửa đúng nguyên nhân, kiểm thử lại bằng sanitizer và fuzzing, đồng thời giữ các lớp hardening để giảm hậu quả nếu lỗi tương tự xuất hiện.

