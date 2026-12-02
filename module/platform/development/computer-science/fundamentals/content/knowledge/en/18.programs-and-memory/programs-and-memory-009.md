# Rò rỉ bộ nhớ, tham chiếu treo và sử dụng sau khi giải phóng

Một dịch vụ học tập chạy bình thường trong vài phút nhưng sau nhiều ngày sử dụng lại tiêu thụ ngày càng nhiều RAM. Một chương trình C vừa giải phóng một vùng nhớ đã truy cập vùng đó lần nữa, đôi khi vẫn đọc được «giá trị cũ», đôi khi bị dừng bất thường. Một ứng dụng JavaScript đóng màn hình nhưng bộ lắng nghe sự kiện vẫn giữ đối tượng của màn hình, khiến bộ thu gom rác không thể giải phóng chúng. Ba hiện tượng này có liên quan tới **vòng đời dữ liệu trong bộ nhớ**, nhưng **không phải cùng một loại lỗi**.

**Rò rỉ bộ nhớ** (*memory leak*) chủ yếu là vấn đề bộ nhớ không còn phục vụ nhu cầu nhưng không được thu hồi khi cần. **Tham chiếu treo** (*dangling reference/pointer*) là một đường dẫn tới đối tượng hoặc vùng nhớ **không còn sống hợp lệ**. **Sử dụng sau khi giải phóng** (*use-after-free, UAF*) xảy ra khi chương trình **truy cập vùng nhớ qua một tham chiếu không còn hợp lệ sau khi đối tượng/vùng nhớ đã kết thúc vòng đời**. Lỗi UAF có thể gây hỏng dữ liệu, hành vi không xác định hoặc rủi ro bảo mật, chứ không chỉ tiêu thụ RAM.

Bài học thuộc chương **Chương trình và bộ nhớ** của nền tảng khoa học máy tính. Ta sẽ liên hệ khái niệm cấp phát–sử dụng–thu hồi với cấu trúc dữ liệu, thuật toán, runtime, hệ điều hành, tiến trình, luồng, máy ảo, cơ sở dữ liệu và dịch vụ mạng. Mục tiêu là hiểu **vì sao lỗi xuất hiện, cách thiết kế tránh lỗi và cách kiểm chứng an toàn**, không dựa vào những kết quả tình cờ của một lần chạy.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả **vòng đời đối tượng**, sự khác biệt giữa **vùng nhớ được cấp phát**, **đối tượng đang sống**, **tên biến**, **con trỏ** và **tham chiếu**.
2. Phân biệt chính xác **memory leak**, **dangling pointer**, **use-after-free**, **double free** và **use-after-scope**.
3. Giải thích vì sao `free` trong C không tự đặt mọi bí danh con trỏ thành `NULL`, và vì sao «chưa bị crash» không chứng minh truy cập hợp lệ.
4. Sử dụng nguyên tắc **quyền sở hữu** (*ownership*), **vòng đời** (*lifetime*) và **RAII** để giảm rủi ro quản lý bộ nhớ thủ công.
5. Hiểu những lỗi giữ tham chiếu trong ngôn ngữ có **garbage collection**: cache vô hạn, listener chưa bỏ đăng ký, đối tượng global và chu trình tham chiếu đặc biệt.
6. Phân tích cách **Rust** kiểm tra quyền mượn (*borrowing*) trong mã an toàn, và giới hạn của bảo đảm này với `unsafe`, FFI và hệ thống bên ngoài.
7. Nhận diện các công cụ phát hiện như **AddressSanitizer**, **LeakSanitizer**, **Valgrind**, `tracemalloc` và heap profiler theo đúng phạm vi.
8. Thiết kế kiểm thử tăng tải/giảm tải, đo bộ nhớ hợp lý, khoanh vùng nguyên nhân và phân biệt rò rỉ RAM với rò rỉ tài nguyên hệ điều hành.

## 1. Từ biến tới đối tượng: dữ liệu sống ở đâu và trong bao lâu?

Một chương trình có **mã lệnh** và **trạng thái**. Trạng thái có thể gồm các giá trị cục bộ, đối tượng được tạo động, bộ đệm I/O, bộ nhớ được ánh xạ và dữ liệu do runtime quản lý. Không phải mọi giá trị đều được lưu theo cùng một cách trên mọi ngôn ngữ.

Ta thường phân biệt ở mức khái niệm:

| Vùng hoặc cơ chế | Vai trò thông dụng | Điều cần nhớ |
| --- | --- | --- |
| **Ngăn xếp lời gọi (stack)** | Giữ trạng thái các lời gọi đang hoạt động | Khung lời gọi kết thúc khi luồng điều khiển rời phạm vi tương ứng; bố trí vật lý tùy runtime |
| **Heap/bộ nhớ cấp phát động** | Chứa những đối tượng có vòng đời không nhất thiết trùng một lời gọi | Cần cơ chế quản lý quyền sở hữu/thu hồi |
| **Bộ nhớ tĩnh/toàn cục** | Lưu giá trị và tham chiếu có vòng đời dài | Dễ vô tình giữ dữ liệu suốt đời tiến trình |
| **Bộ đệm runtime/allocator** | Phục vụ cấp phát và thực thi hiệu quả | Được giữ lại không đồng nghĩa rò rỉ |
| **Bộ nhớ ánh xạ/tài nguyên OS** | Chia sẻ tệp, ánh xạ trang, bộ đệm hệ thống | Có giới hạn và cơ chế thu hồi riêng |

Trong CPython, một tên biến cục bộ thường giữ **tham chiếu tới đối tượng**, không phải một bản sao đầy đủ của mọi đối tượng trên «stack». Trong C, một biến tự động cục bộ có vùng lưu trữ theo quy tắc thời hạn lưu trữ của C, nhưng vị trí vật lý phụ thuộc trình biên dịch. Vì vậy, không nên diễn đạt «mọi biến nằm trên stack, mọi đối tượng nằm trên heap» như một chân lý tuyệt đối.

### 1.1. Tên biến, con trỏ, tham chiếu và đối tượng không đồng nhất

Ví dụ Python:

```python
a = [71, 72]
b = a
b.append(73)

print(a)  # [71, 72, 73]
print(b)  # [71, 72, 73]
```

Hai tên `a` và `b` đang cùng tham chiếu đến **một đối tượng list**. Đổi `b` thành một list khác chỉ đổi liên kết tên; `b.append(...)` sửa chính list đang được chia sẻ.

Trong C, một con trỏ có thể giữ địa chỉ một vùng nhớ, nhưng **địa chỉ số học không phải bằng chứng đối tượng tại đó vẫn còn sống**. Sau khi vòng đời đối tượng kết thúc, việc dùng con trỏ cũ như thể đối tượng vẫn tồn tại là không hợp lệ, bất kể địa chỉ trông có vẻ giống trước.

### 1.2. Vòng đời quan trọng hơn vị trí địa chỉ

Khi kiểm tra một con trỏ, cần trả lời:

1. Vùng nhớ được tạo ra bởi thao tác nào?
2. Ai có quyền quyết định nó được giải phóng?
3. Đối tượng có còn trong **vòng đời hợp lệ** tại thời điểm dùng không?
4. Có bao nhiêu bí danh đang trỏ tới nó?
5. Có thể có luồng khác thay đổi hoặc thu hồi nó đồng thời không?

Những câu hỏi này quan trọng hơn việc chỉ nhìn một địa chỉ hex trong debugger.

## 2. Vòng đời cấp phát–sử dụng–thu hồi

Đối với một vùng nhớ cấp phát động trong C, chuỗi đơn giản có thể là:

```text
Yêu cầu malloc(n)
    |
    v
malloc thành công: nhận con trỏ tới khối n byte
    |
    v
Ghi/đọc trong phạm vi và vòng đời hợp lệ
    |
    v
Không còn cần dữ liệu, bảo đảm không có người dùng hợp lệ nào còn dùng
    |
    v
free(ptr)
    |
    v
Khối đã được giải phóng; mọi đường truy cập cũ phải ngừng dùng
```

Một sơ đồ khái niệm:

```mermaid
flowchart TD
    A["Chưa cấp phát"] --> B["malloc / tạo đối tượng"]
    B --> C{"Cấp phát thành công?"}
    C -- "Không" --> D["Xử lý thiếu tài nguyên"]
    C -- "Có" --> E["Đối tượng còn sống, được phép truy cập hợp lệ"]
    E --> F["Kết thúc sử dụng/giải phóng đúng cách"]
    F --> G["Vùng nhớ không còn thuộc đối tượng cũ"]
    G -. "Truy cập qua con trỏ cũ" .-> H["Use-after-free: lỗi"]
    E -. "Quên giải phóng khi cần" .-> I["Có thể rò rỉ bộ nhớ"]
```

Trong ngôn ngữ có bộ thu gom rác, quá trình thu hồi có thể do runtime thực hiện sau khi đối tượng trở nên **không còn đạt tới được từ các gốc truy cập**. Còn trong Rust an toàn, nhiều tài nguyên được thu hồi khi **chủ sở hữu rời phạm vi** theo quy tắc quyền sở hữu. Không nên áp đặt mô hình `malloc/free` trực tiếp lên mọi hệ sinh thái.

### 2.1. «Không còn cần» và «không còn tham chiếu» là hai trạng thái khác

Một bộ nhớ đệm của ứng dụng có thể giữ đối tượng dù không một người dùng nào còn cần nó. Đối tượng đó vẫn **đạt tới được** từ một dict toàn cục và do đó không thể bị thu gom như một đối tượng không còn tham chiếu.

Ngược lại, trong C, một khối có thể **không còn con trỏ nào truy cập được** nhưng chương trình chưa gọi `free`. Khối này thường đã bị rò rỉ vì địa chỉ dùng để giải phóng bị mất.

Điểm phân biệt là **quyền truy cập còn tồn tại**, **nhu cầu nghiệp vụ còn tồn tại** và **khả năng thu hồi** không phải lúc nào cũng trùng nhau.

## 3. Ba lỗi chính: định nghĩa và sự khác biệt

### 3.1. Rò rỉ bộ nhớ (*memory leak*)

Một dạng rò rỉ phổ biến là **bộ nhớ được cấp phát nhưng không còn được dùng hoặc không còn đường giải phóng hợp lệ**, trong khi tài nguyên vẫn bị giữ. Trong ngôn ngữ có GC, hiện tượng tương tự có thể xuất hiện khi một đối tượng **vẫn còn tham chiếu mạnh** nhưng không còn phục vụ yêu cầu.

Hậu quả thường là:

- Bộ nhớ tiêu thụ tăng theo số yêu cầu, số lần mở màn hình hoặc số sự kiện.
- Tiến trình có thể chạy chậm vì áp lực thu gom rác, paging hoặc thiếu bộ nhớ.
- Dịch vụ có thể bị hệ điều hành/container dừng khi vượt giới hạn.
- Hệ thống mất ổn định dần theo thời gian, dù mỗi thao tác riêng lẻ có vẻ đúng.

**Memory leak không bắt buộc gây crash ngay**. Nó cũng không nhất thiết là lỗi con trỏ không hợp lệ.

### 3.2. Tham chiếu treo (*dangling pointer/reference*)

Một tham chiếu trở nên **treo** khi đối tượng/vùng nhớ được tham chiếu đã **kết thúc vòng đời**, trong khi một đường dẫn cũ vẫn còn được giữ lại.

Ví dụ, hai con trỏ C cùng giữ địa chỉ một khối. Khi một con trỏ được dùng để giải phóng khối, con trỏ còn lại **không tự trở nên an toàn**. Nó vẫn là một bí danh tới bộ nhớ không còn thuộc đối tượng cũ.

**Chỉ tồn tại một bí danh treo và sử dụng nó là hai tình huống khác nhau**. Không dereference hoặc dùng không đúng cách là yêu cầu để tránh lỗi; truy cập qua nó có thể dẫn tới UAF.

### 3.3. Sử dụng sau khi giải phóng (*use-after-free, UAF*)

UAF xảy ra khi chương trình **sử dụng một đối tượng/vùng nhớ sau khi vòng đời hợp lệ kết thúc**, thường qua con trỏ/bí danh đã treo. Đây là lỗi an toàn bộ nhớ nghiêm trọng trong các ngôn ngữ cho phép truy cập thấp cấp không được kiểm tra đầy đủ.

Hậu quả có thể gồm:

- Đọc dữ liệu cũ hoặc ngẫu nhiên.
- Ghi nhầm vào vùng nhớ đã được tái sử dụng cho đối tượng khác.
- Làm hỏng trạng thái allocator hoặc dữ liệu chương trình.
- Dừng tiến trình; trong một số hoàn cảnh có thể tạo lỗ hổng bảo mật.

Trong C/C++, nhiều truy cập UAF tạo **hành vi không xác định** (*undefined behavior, UB*): chuẩn ngôn ngữ không hứa chương trình sẽ dừng, báo lỗi hay trả một giá trị cụ thể.

### 3.4. Bảng so sánh

| Câu hỏi | Memory leak | Dangling reference | Use-after-free |
| --- | --- | --- | --- |
| Vấn đề cốt lõi | Bộ nhớ không được thu hồi khi cần | Đường tham chiếu trỏ tới đối tượng hết vòng đời | Dùng đường tham chiếu không hợp lệ sau thu hồi |
| Vùng nhớ cũ có nhất thiết đã giải phóng? | **Không** | Thường đã hết vòng đời | **Có**, theo nghĩa đã hết vòng đời/cấp phát bị thu hồi |
| Có nhất thiết đã truy cập sai? | Không | Không | **Có** |
| Triệu chứng hay gặp | Bộ nhớ tăng lâu dài | Chưa chắc có triệu chứng ngay | Crash, hỏng dữ liệu, lỗi khó lặp |
| Có thể gặp trong mã C thủ công? | Có | Có | Có |
| GC có loại hết nguy cơ? | Không loại hết giữ bộ nhớ vô ích | Ngăn nhiều kiểu dangling managed references | Không loại hết UAF ở native/FFI |

**Mấu chốt:** một chương trình có thể rò rỉ mà không UAF; có thể UAF mà không rò rỉ; và có thể có con trỏ treo trước khi nó thực sự bị dùng.

## 4. Các lỗi liên quan: double free, invalid free và use-after-scope

Rò rỉ và UAF thường xuất hiện gần những sai sót vòng đời khác.

### 4.1. Giải phóng hai lần (*double free*)

Một khối được giải phóng rồi chương trình lại cố giải phóng cùng khối bằng một con trỏ cũ. Với bộ cấp phát C thông thường, đây là lỗi không hợp lệ, có thể làm hỏng cấu trúc quản lý heap hoặc bị công cụ phát hiện.

Ví dụ chỉ để **đọc và phân tích**, không chạy đoạn sai:

```c
#include <stdlib.h>

void example_bad(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) return;

    free(p);
    /* SAI: free(p); - cố giải phóng lại khối đã giải phóng. */
}
```

### 4.2. Giải phóng bộ nhớ không thuộc quyền giải phóng

Không phải mọi địa chỉ đều được truyền cho `free`. Ví dụ không gọi `free` cho một biến tự động cục bộ hoặc một con trỏ trỏ vào giữa một khối `malloc` theo cách không hợp lệ.

```c
/* Ví dụ SAI nếu thực hiện:
int x = 5;
free(&x);  // x không được cấp phát bởi malloc.
*/
```

Tương tự, một hàm có thể **mượn** con trỏ chỉ để đọc; người được mượn không được tự quyết định giải phóng khi hợp đồng không trao quyền sở hữu.

### 4.3. Dùng sau khi rời phạm vi (*use-after-scope*)

Một biến cục bộ có thời hạn sống giới hạn. Trả địa chỉ của biến cục bộ tự động trong C khiến người gọi giữ con trỏ tới vùng lưu trữ không còn hợp lệ khi hàm đã kết thúc.

```c
/* Ví dụ SAI; không sử dụng:
int *bad_pointer(void) {
    int local = 42;
    return &local;  // địa chỉ không còn hợp lệ sau khi rời hàm.
}
*/
```

Đây là lỗi **vòng đời đối tượng**, không nhất thiết đã có `malloc` hoặc `free`. Nó liên quan trực tiếp tới tư duy về tham chiếu treo.

### 4.4. Ghi ngoài vùng cấp phát không giống UAF

Một lần ghi `array[n]` khi mảng chỉ có chỉ số hợp lệ `0..n-1` là **out-of-bounds write**. Nó có thể làm hỏng heap và tạo triệu chứng giống UAF, nhưng nguyên nhân khác. Khi chẩn đoán phải xác định loại truy cập, không gộp mọi lỗi bộ nhớ thành «rò rỉ».

## 5. C trong thực hành: cấp phát, kiểm tra và giải phóng có chủ sở hữu

Ngôn ngữ C cho phép quản lý bộ nhớ động qua các API như `malloc` và `free`. Sự linh hoạt này đi kèm trách nhiệm **theo dõi ai sở hữu khối và khi nào khối còn hợp lệ**.

### 5.1. Một ví dụ quản lý đúng

```c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    size_t count = 3;
    int *scores = malloc(count * sizeof *scores);

    if (scores == NULL) {
        fputs("Khong du bo nho\n", stderr);
        return EXIT_FAILURE;
    }

    scores[0] = 75;
    scores[1] = 80;
    scores[2] = 90;

    int total = scores[0] + scores[1] + scores[2];
    printf("Tong = %d\n", total);

    free(scores);
    scores = NULL;  /* Tránh dùng lại qua chính biến này. */
    return EXIT_SUCCESS;
}
```

Trong ví dụ:

1. `malloc` xin một khối cho ba số nguyên.
2. `scores == NULL` kiểm tra cấp phát thất bại.
3. Chỉ truy cập các phần tử trong phạm vi hợp lệ.
4. Sau khi dùng xong, `free(scores)` thu hồi khối.
5. `scores = NULL` giảm nguy cơ vô ý dùng lại **qua biến `scores`**.

Tuy nhiên, đặt biến thành `NULL` **không làm mọi bí danh tới khối cũng thành NULL**. Đây là điểm cực kỳ quan trọng.

### 5.2. Rò rỉ vì đánh mất con trỏ gốc

```c
/* Ví dụ SAI, chỉ để phân tích:
int *p = malloc(100 * sizeof *p);
if (p == NULL) return;

p = malloc(200 * sizeof *p);
// Không còn lưu con trỏ tới khối thứ nhất để free khối đó.
*/
```

Nếu lần cấp phát thứ hai thành công và không có bí danh khác giữ khối đầu, **địa chỉ của khối thứ nhất bị mất**, nên chương trình không còn cách giải phóng nó qua đường truy cập bình thường. Tùy ngữ cảnh, lần cấp phát thứ hai còn cần được kiểm tra thất bại và giải phóng khi không cần.

### 5.3. Một con trỏ khác vẫn treo sau `free`

```c
/* Ví dụ SAI nếu thực hiện phép truy cập bị chú thích:
int *a = malloc(sizeof *a);
if (a == NULL) return;

*a = 71;
int *b = a;      // b là bí danh của cùng khối.
free(a);
a = NULL;       // Chỉ a bị đổi thành NULL.

// int lesson_id = *b;  // USE-AFTER-FREE: không hợp lệ.
// free(b);             // DOUBLE-FREE: không hợp lệ.
*/
```

Hai con trỏ cùng **địa chỉ** trước giải phóng nhưng không có một cơ chế tự động cập nhật cả hai. Nếu một thư viện đang giữ `b` mà nơi gọi tự `free(a)`, lỗi có thể xảy ra rất xa chỗ giải phóng ban đầu.

### 5.4. Không được dùng kết quả «vẫn đọc đúng» để đánh giá an toàn

Một bộ cấp phát có thể chưa ghi đè những byte vừa giải phóng, nên một lần chạy sai vẫn «in ra 71». Lần khác, khối có thể đã được tái sử dụng. Compiler còn được phép tối ưu dựa trên các quy tắc ngôn ngữ, nên hành vi của mã có UB không phải thứ có thể dự đoán từ bản dump bộ nhớ.

**Một kết quả có vẻ đúng sau UAF không phải bằng chứng chương trình hợp lệ.**

## 6. Hợp đồng quyền sở hữu trong API C

Hàm cấp phát và hàm nhận con trỏ cần có **hợp đồng quyền sở hữu**, không chỉ kiểu đối số.

Ví dụ ba dạng ý nghĩa:

```c
/* Tên hàm và chữ ký mang tính minh họa. */

/* Trả con trỏ do người gọi phải giải phóng. */
char *create_title_copy(const char *source);

/* Mượn con trỏ chỉ để đọc trong thời gian gọi. */
size_t title_length(const char *title);

/* Nhận và tiếp quản quyền sở hữu một khối. */
void take_ownership(char *allocated_title);
```

Chữ ký C **không tự mã hóa đầy đủ** liệu một con trỏ được mượn, được sở hữu, có thể `NULL`, có thể giữ lại sau hàm gọi hay không. Vì vậy tài liệu API và thỏa thuận ở ranh giới thư viện là thiết yếu.

### 6.1. Ví dụ trả một bản sao mà nơi gọi sở hữu

```c
#include <stdlib.h>
#include <string.h>

char *copy_text(const char *source) {
    if (source == NULL) return NULL;

    size_t length = strlen(source);
    if (length == (size_t)-1) return NULL; /* Chặn tràn length+1. */

    char *copy = malloc(length + 1);
    if (copy == NULL) return NULL;

    memcpy(copy, source, length + 1);
    return copy;
}

/* Ví dụ nơi gọi:
char *title = copy_text("Computer Science");
if (title != NULL) {
    // Dùng title khi còn sở hữu nó.
    free(title);
    title = NULL;
}
*/
```

Trong ví dụ, hàm cấp phát và **trả quyền sở hữu** cho nơi gọi. Nếu không có người gọi giải phóng, bộ nhớ có thể bị rò rỉ. `source` phải trỏ tới một chuỗi C hợp lệ, kết thúc bằng ký tự NUL; đó là **tiền điều kiện** cần công bố.

### 6.2. Đường lỗi phải giải phóng đúng tài nguyên đã tạo

Hàm khởi tạo nhiều đối tượng có thể lỗi ở bước thứ ba. Nếu đã cấp phát hai khối ở các bước trước, đường lỗi phải giải phóng những khối mà nó đang sở hữu, không chỉ `return NULL`.

Một cách lập luận:

```text
Tạo A thành công → đang sở hữu A
Tạo B thành công → đang sở hữu A và B
Tạo C thất bại → giải phóng B rồi A nếu không bàn giao cho ai
Trả lỗi → không giữ khối thất lạc
```

Trong C, một nhánh dọn dẹp tập trung với nhãn `cleanup` đôi khi giúp tránh lặp logic giải phóng. Cách tổ chức cụ thể tùy hợp đồng, miễn là **mỗi tài nguyên được thu hồi đúng một lần bởi bên có quyền**.

### 6.3. `realloc` có thể làm mất hiệu lực con trỏ cũ

Không nên gán đè trực tiếp con trỏ sở hữu bằng kết quả `realloc` mà không kiểm tra, vì `realloc` có thể thất bại và trả `NULL` trong khi khối cũ vẫn còn được cấp phát.

```c
#include <stdlib.h>

/* owned trỏ tới BIẾN CON TRỎ mà nơi gọi đang sở hữu;
   new_size > 0; trả 1 nếu thành công, 0 nếu thất bại. */
int try_grow_buffer(unsigned char **owned, size_t new_size) {
    if (owned == NULL || new_size == 0) return 0;

    void *candidate = realloc(*owned, new_size);
    if (candidate == NULL) {
        /* Khi thất bại, *owned vẫn giữ khối cũ và quyền sở hữu. */
        return 0;
    }

    *owned = candidate;  /* Chỉ cập nhật con trỏ khi thành công. */
    return 1;
}
```

Hàm trên nhận **địa chỉ biến con trỏ đang sở hữu**, nên khi thất bại không làm mất địa chỉ khối cũ. Một cách đơn giản khác là gọi `realloc` vào **biến tạm tại chính nơi đang sở hữu `buf`** rồi chỉ cập nhật `buf` khi thành công:

```c
/* Giả sử buf đang trỏ đến khối malloc hợp lệ và new_size > 0:
void *candidate = realloc(buf, new_size);
if (candidate != NULL) {
    buf = candidate;
} else {
    // buf vẫn là con trỏ sở hữu khối cũ;
    // xử lý lỗi hoặc tiếp tục dùng khối cũ.
}
*/
```

Khi `realloc` thành công, vùng nhớ có thể **di chuyển**; những bí danh trước đó vào khối cũ phải được coi là không còn hợp lệ. Không được dereference chúng chỉ vì địa chỉ trông chưa thay đổi.

## 7. RAII và các con trỏ thông minh trong C++

C++ có cơ chế **RAII — Resource Acquisition Is Initialization**: buộc quyền sở hữu tài nguyên vào vòng đời của một đối tượng; khi đối tượng sở hữu bị hủy, destructor chịu trách nhiệm dọn dẹp.

RAII không chỉ áp dụng cho bộ nhớ; nó còn có thể quản lý tệp, mutex và các tài nguyên khác.

### 7.1. `std::unique_ptr`: một chủ sở hữu

```cpp
#include <iostream>
#include <memory>
#include <string>

int main() {
    auto title = std::make_unique<std::string>("CS Fundamentals");
    std::cout << *title << '\n';

    // title tự quản lý đối tượng khi rời phạm vi.
    return 0;
}
```

`std::unique_ptr` thể hiện **quyền sở hữu độc quyền** theo hợp đồng của kiểu. Không cần `delete` thủ công trong đường thực thi bình thường của ví dụ.

### 7.2. Chuyển quyền sở hữu bằng move

```cpp
#include <memory>

void consume(std::unique_ptr<int> value) {
    // value là chủ sở hữu trong phạm vi hàm.
}

int main() {
    auto p = std::make_unique<int>(71);
    consume(std::move(p));
    // Sau move, p không còn sở hữu đối tượng trước đó.
}
```

Đây là khác biệt lớn với một hàm C nhận con trỏ trần không công bố quyền sở hữu. Tuy nhiên, nếu lấy ra một **raw pointer** từ `unique_ptr` rồi dùng nó sau khi chủ sở hữu bị hủy, vẫn có thể tạo con trỏ treo. Con trỏ thông minh giúp quản lý quyền sở hữu nhưng **không hợp thức hóa mọi bí danh không sở hữu**.

### 7.3. `std::shared_ptr`: quyền sở hữu được chia sẻ

`std::shared_ptr` quản lý vòng đời đối tượng qua cơ chế đếm quyền sở hữu chia sẻ. Đối tượng thường được thu hồi khi **không còn chủ sở hữu mạnh**.

```cpp
#include <memory>
#include <string>

int main() {
    auto a = std::make_shared<std::string>("Algorithms");
    auto b = a;  // Cùng sở hữu đối tượng.

    a.reset();
    // b vẫn sở hữu đối tượng và có thể sử dụng hợp lệ.
    return 0;
}
```

`shared_ptr` không có nghĩa mọi truy cập song song vào **đối tượng được quản lý** tự an toàn. Cơ chế đếm chủ sở hữu và việc sửa dữ liệu bên trong là hai vấn đề khác nhau.

### 7.4. Chu trình `shared_ptr` có thể gây rò rỉ

Hai đối tượng cùng giữ `shared_ptr` trỏ lẫn nhau có thể khiến **đếm sở hữu không bao giờ về 0**, dù không còn chủ sở hữu bên ngoài.

```cpp
#include <memory>

struct Node {
    std::shared_ptr<Node> next;
};

void make_cycle() {
    auto a = std::make_shared<Node>();
    auto b = std::make_shared<Node>();

    a->next = b;
    b->next = a;
    // Kết thúc hàm: hai Node vẫn giữ chủ sở hữu mạnh của nhau.
}
```

Giải pháp thường là dùng `std::weak_ptr` cho liên kết **không sở hữu**, đặc biệt với quan hệ cha–con hoặc liên kết ngược. Ví dụ:

```cpp
#include <memory>

struct Child {
    std::weak_ptr<Child> peer;
};

void example() {
    auto a = std::make_shared<Child>();
    auto b = std::make_shared<Child>();
    a->peer = b;
    b->peer = a;
}
```

Khi cần dùng một đối tượng từ `weak_ptr`, gọi `lock()` để lấy một `shared_ptr` còn sống nếu đối tượng vẫn tồn tại. **Không được tự biến weak reference thành con trỏ sống mà không kiểm tra.**

## 8. Rust: quyền sở hữu, mượn và thời hạn sống trong mã an toàn

Rust thiết kế các quy tắc **ownership** và **borrowing** để nhiều lỗi quản lý bộ nhớ được phát hiện **khi biên dịch**, trước khi chương trình chạy.

### 8.1. Một giá trị có chủ sở hữu

```rust
fn main() {
    let title = String::from("Computer Science");
    print_title(&title);  // Mượn để đọc.
    println!("{}", title);  // Chủ sở hữu vẫn dùng được.
}

fn print_title(title: &str) {
    println!("{}", title);
}
```

Tham số `&str` trong ví dụ mượn dữ liệu chuỗi để đọc. Hàm không sở hữu `String` và không tự quyết định hủy nó.

### 8.2. Move làm tên cũ không còn sở hữu

```rust
fn main() {
    let a = String::from("CS");
    let b = a; // Chuyển quyền sở hữu.
    println!("{}", b);

    // println!("{}", a); // Lỗi biên dịch: đã move khỏi a.
}
```

Với giá trị có ngữ nghĩa move như `String`, compiler ngăn việc dùng tên cũ sau khi quyền sở hữu đã chuyển. Đây không phải «gắn a = NULL» lúc chạy, mà là một quy tắc kiểm tra tĩnh của ngôn ngữ.

### 8.3. Borrow checker ngăn tham chiếu sống lâu hơn dữ liệu

```rust
/* Ví dụ không biên dịch, chỉ minh họa:
fn invalid() -> &String {
    let s = String::from("CS");
    &s // Trả tham chiếu tới s sẽ bị hủy khi rời hàm.
}
*/
```

Rust an toàn từ chối kiểu dùng tham chiếu có thời hạn sống không hợp lệ này. Phạm vi kiểm tra còn gồm nhiều trường hợp **mượn mutable độc quyền** và **mượn chỉ đọc**.

### 8.4. Những giới hạn cần nêu chính xác

- Rust **an toàn** có các bảo đảm mạnh đối với các lỗi UAF thông thường mà quy tắc borrow/ownership kiểm soát.
- Mã `unsafe`, **raw pointers**, FFI với C/C++ hoặc những hiện thực thư viện không đúng cam kết an toàn có thể vẫn tạo UAF/UB.
- Quyền sở hữu **không tự giải quyết mọi loại rò rỉ**. Ví dụ `Rc` có thể tạo chu trình mạnh; `std::mem::forget` có thể cố ý không chạy destructor.
- Không có ngôn ngữ nào tự đảm bảo mọi thiết kế nghiệp vụ, giao dịch hay hệ thống phân tán đều đúng.

Vì vậy, nhận định chính xác là **Rust chuyển nhiều lỗi vòng đời sang kiểm tra tĩnh trong mã an toàn**, chứ không phải «Rust không thể có bất cứ lỗi bộ nhớ hoặc rò rỉ nào».

## 9. GC: thu gom rác giúp gì, và không giúp gì?

**Garbage collection (GC)** quản lý thu hồi đối tượng theo cơ chế của runtime, thường dựa trên khả năng **còn đạt tới được từ một tập gốc tham chiếu**.

Trong ngôn ngữ có GC, chương trình thường không tự `free` các đối tượng managed thông thường. Điều này giúp tránh một lớp lớn lỗi dangling pointer/UAF do giải phóng thủ công.

### 9.1. Đối tượng còn reachable không thể bị coi là rác

Ví dụ Python:

```python
all_reports: list[dict] = []


def record_report(report: dict) -> None:
    all_reports.append(report)


record_report({"course_id": 7, "learners": 100})
```

Mọi bản báo cáo được đưa vào `all_reports` vẫn **đạt tới được từ biến toàn cục**. Dù phần còn lại của chương trình không cần các báo cáo cũ, GC không thể tự đoán «dữ liệu này hết giá trị nghiệp vụ» để giải phóng.

### 9.2. GC không đồng nghĩa lúc nào cũng trả RAM ngay cho OS

Một runtime có thể thu hồi đối tượng nhưng giữ lại những vùng bộ nhớ cho các lần cấp phát sau. Allocator cũng có thể giữ arena hoặc cache. Vì vậy, **bộ nhớ tiến trình (RSS) chưa giảm** không đủ để kết luận còn đối tượng bị rò rỉ.

Cần phân biệt:

- Bộ nhớ của **đối tượng còn sống**.
- Bộ nhớ allocator đã giữ nhưng có thể **tái sử dụng**.
- Bộ nhớ phân mảnh.
- Bộ nhớ native và bộ đệm hệ thống.
- Bộ nhớ resident/virtual theo cách hệ điều hành đo.

### 9.3. Python: đếm tham chiếu và thu gom chu trình

Trong **CPython**, tham chiếu đếm (*reference counting*) giữ vai trò chính trong quản lý nhiều đối tượng, và một bộ thu gom chu trình xử lý các nhóm đối tượng có tham chiếu vòng phù hợp.

```python
class Node:
    def __init__(self):
        self.next = None


a = Node()
b = Node()
a.next = b
b.next = a

del a, b
# Với CPython và điều kiện thu gom phù hợp, GC có thể thu hồi
# chu trình khi nó không còn được truy cập từ các gốc tham chiếu.
```

Một chu trình tham chiếu Python không tự đồng nghĩa «rò rỉ vĩnh viễn», khác với **chu trình sở hữu mạnh qua `std::shared_ptr`** trong C++ không có cơ chế GC dành cho nó.

Tuy nhiên, các đối tượng còn được tham chiếu từ global, cache, callback, traceback hoặc vùng native vẫn có thể được giữ lâu hơn ý định.

### 9.4. GC của các ngôn ngữ khác có quy tắc cụ thể riêng

Java, JavaScript và các runtime managed khác có chiến lược GC khác nhau về thế hệ đối tượng, dấu–quét, nén hoặc các thuật toán liên quan. Không nên lấy quan sát «CPython thường giải phóng khi bộ đếm tham chiếu về 0» áp dụng như một cam kết thời điểm thu hồi cho mọi ngôn ngữ có GC.

## 10. Memory leak trong Python: cache và tham chiếu mạnh

Một lỗi thực tế thường không phải «quên gọi `free`», mà là **giữ thêm đối tượng vào một cấu trúc có vòng đời dài**.

### 10.1. Ví dụ cache không giới hạn

```python
unbounded_cache: dict[int, bytes] = {}


def cache_payload(course_id: int, payload: bytes) -> None:
    unbounded_cache[course_id] = payload
```

Nếu ID tăng mãi hoặc nhiều dữ liệu không còn cần, số phần tử `unbounded_cache` có thể tăng không giới hạn theo tải. GC không thu hồi các `payload` còn được cache tham chiếu.

Một cache có giới hạn là một lựa chọn:

```python
from functools import lru_cache


@lru_cache(maxsize=128)
def compute_course_summary(course_id: int) -> tuple[int, int]:
    # Minh họa phép tính; không phải truy vấn CSDL.
    return course_id, course_id * 2


print(compute_course_summary(7))  # (7, 14)
```

`maxsize=128` giới hạn số mục được giữ theo chính sách của decorator. Nó không bảo đảm **tổng số byte** cố định nếu khóa và giá trị có kích thước rất khác nhau. Lựa chọn giới hạn phải dựa vào mục tiêu bộ nhớ, độ trễ, tính đúng và cách vô hiệu hóa cache.

### 10.2. Dữ liệu phụ thuộc người dùng và cache

Cache dữ liệu hồ sơ học viên còn đặt ra các câu hỏi khác:

- Khóa có bao gồm **tenant và quyền truy cập** phù hợp không?
- Dữ liệu được cập nhật thì cache hết hạn thế nào?
- Có đang giữ thông tin cá nhân lâu hơn chính sách cho phép không?
- Có thời hạn hoặc giới hạn dung lượng không?

Một cache có thể vừa gây áp lực bộ nhớ, vừa gây lỗi **dữ liệu cũ** hoặc **lộ dữ liệu sai phạm vi**. Giải pháp không phải luôn xóa cache, mà là thiết kế cache với **hợp đồng vòng đời và quyền truy cập rõ**.

### 10.3. Tham chiếu giữ bởi closure/callback

```python
callbacks = []


def register_callback(large_report: bytes) -> None:
    def callback() -> int:
        return len(large_report)

    callbacks.append(callback)
```

Mỗi closure tham chiếu tới `large_report`. Nếu `callbacks` là list dài hạn và không bao giờ xóa những callback cũ, dữ liệu lớn có thể bị giữ dù màn hình đã đóng hoặc tác vụ hoàn tất.

Giải pháp là **hủy đăng ký khi hết vòng đời**, hoặc tránh giữ dữ liệu lớn trong closure nếu chỉ cần một giá trị nhỏ như độ dài:

```python
callbacks = []


def register_length_callback(report: bytes) -> None:
    length = len(report)
    callbacks.append(lambda: length)
```

Phiên bản sau chỉ giữ `length` thay vì giữ toàn bộ `report` trong closure. Nó vẫn cần chính sách quản lý số lượng callback.

## 11. Weak reference: quan sát đối tượng mà không kéo dài vòng đời

**Tham chiếu mạnh** (*strong reference*) góp phần giữ đối tượng còn đạt tới được. **Tham chiếu yếu** (*weak reference*) cho phép quan sát đối tượng **mà không tự ngăn đối tượng được thu hồi**.

### 11.1. Python `weakref`

```python
import weakref


class Course:
    def __init__(self, code: str):
        self.code = code


course = Course("CS101")
weak_course = weakref.ref(course)

current = weak_course()
if current is not None:
    print(current.code)  # CS101

del current
del course

# Khi không còn tham chiếu mạnh và đối tượng đã được thu hồi,
# weak_course() trả None.
```

Không phải mọi đối tượng Python hỗ trợ weak reference trực tiếp; ví dụ một số kiểu built-in và lớp với cấu hình `__slots__` đặc biệt có giới hạn. Cũng không được giả định **thời điểm GC** là tuyệt đối giống nhau trên mọi hiện thực Python.

### 11.2. Weak reference không phải quyền truy cập chắc chắn

Nếu nơi gọi dùng `weak_course()`, đối tượng có thể đã bị thu hồi và kết quả là `None`. Vì vậy:

1. Lấy một tham chiếu mạnh tạm thời khi cần.
2. Kiểm tra đối tượng còn sống.
3. Chỉ sử dụng trong khoảng thời gian có tham chiếu mạnh phù hợp.

Không dùng weak reference cho dữ liệu mà chương trình **bắt buộc phải giữ sống**, trừ khi còn một chủ sở hữu mạnh khác theo hợp đồng.

### 11.3. Khi nào weak reference giúp ích?

- Bảng tra cứu phụ không cần sở hữu đối tượng.
- Danh sách người quan sát cần tránh giữ chủ thể quá lâu.
- Cache phụ được phép mất mục nếu không còn chủ sở hữu ngoài.

Weak reference không thay thế quản lý vòng đời listener, khóa hoặc giao dịch. Nó là **một công cụ dành cho quan hệ không sở hữu**.

## 12. JavaScript: listener, timer và đối tượng DOM bị giữ lại

Trong một ứng dụng web, mở–đóng màn hình nhiều lần có thể tạo ra callback, bộ hẹn giờ hoặc tham chiếu tới đối tượng DOM. Nếu một thành phần dài hạn giữ những callback đó, bộ nhớ của màn hình có thể không được thu hồi khi người dùng điều hướng đi.

### 12.1. Đăng ký và hủy đăng ký đúng vòng đời

```javascript
function attachClickCounter(button) {
  let clicks = 0;
  function onClick() {
    clicks += 1;
    console.log(clicks);
  }

  button.addEventListener("click", onClick);

  // Trả hàm dọn dẹp khi thành phần không còn cần listener.
  return function detach() {
    button.removeEventListener("click", onClick);
  };
}

// const detach = attachClickCounter(button);
// Khi màn hình/component kết thúc: detach();
```

`removeEventListener` cần tham chiếu tới **đúng callback** đã đăng ký, cùng các tùy chọn liên quan như cờ capture. Một lời gọi với hàm ẩn danh mới không tương đương cùng một callback cũ.

### 12.2. Listener không tự đồng nghĩa leak

Nếu cả nút DOM, listener và closure đều không còn đạt tới được từ các gốc truy cập, GC có thể thu hồi cả nhóm liên quan. Lỗi xảy ra khi **một nguồn dài hạn vẫn giữ lại** nút/callback hoặc dữ liệu thông qua chúng, như:

- Registry sự kiện toàn cục.
- Listener trên đối tượng sống dài hơn màn hình, ví dụ `window`.
- Timer chưa hủy.
- Bộ sưu tập callback của một dịch vụ singleton.

Vì vậy, cần **kiểm tra đường tham chiếu giữ lại** bằng công cụ heap snapshot, không chỉ thấy có listener rồi kết luận chắc chắn rò rỉ.

### 12.3. `WeakMap` dùng được khi nào?

Trong JavaScript, `WeakMap` cho phép gắn dữ liệu với **khóa là đối tượng** theo cơ chế yếu, thích hợp cho metadata không muốn kéo dài vòng đời của đối tượng khóa chỉ vì còn một mục trong map. Nó **không phải dict tổng quát** để lưu các khóa chuỗi/số như `Map`.

```javascript
const metadata = new WeakMap();
const node = { id: 71 };

metadata.set(node, { selected: true });
console.log(metadata.get(node)); // { selected: true }
```

Mục đích dùng `WeakMap` phải dựa trên quan hệ vòng đời, không phải thay thế mọi `Map` để «tránh rò rỉ» một cách máy móc.

## 13. Rò rỉ bộ nhớ và rò rỉ tài nguyên hệ điều hành

Không phải mọi vấn đề tài nguyên đều là **rò rỉ heap**.

| Tài nguyên | Ví dụ rò rỉ | Hậu quả |
| --- | --- | --- |
| Bộ nhớ heap | Đối tượng không còn cần nhưng vẫn được giữ | RAM tăng, áp lực GC |
| File descriptor/handle | Mở tệp nhưng không đóng | Chạm giới hạn số handle |
| Socket/kết nối mạng | Tạo kết nối không giải phóng | Hết cổng/tài nguyên, giữ bộ đệm |
| Kết nối DB | Không trả connection về pool | Pool cạn, yêu cầu mới chờ |
| Luồng/tác vụ | Tạo liên tục không có điểm kết thúc | Bộ nhớ stack, tài nguyên scheduler tăng |
| Timer/subscription | Đăng ký mãi không hủy | Callback, đối tượng liên quan bị giữ |

Một đối tượng quản lý tệp có thể chiếm ít RAM nhưng giữ file descriptor có giới hạn rất thấp so với dung lượng RAM.

### 13.1. `with` giúp ràng buộc vòng đời tài nguyên trong Python

```python
from pathlib import Path


def read_lesson(path: Path) -> str:
    with path.open("r", encoding="utf-8") as stream:
        return stream.read()
```

Context manager giúp gọi thao tác đóng tệp khi rời khối, kể cả khi lỗi phát sinh theo giao thức của đối tượng. Điều này giảm rủi ro quên đóng.

### 13.2. Không phải mọi context manager đều đóng kết nối

Với `sqlite3`, dùng `with conn:` chủ yếu quản lý giao dịch; nó **không tự đóng connection**. Muốn đảm bảo đóng có thể dùng `contextlib.closing` hoặc cách quản lý vòng đời phù hợp:

```python
from contextlib import closing
import sqlite3


def count_courses() -> int:
    with closing(sqlite3.connect(":memory:")) as conn:
        with conn:
            conn.execute("CREATE TABLE course (id INTEGER PRIMARY KEY)")
            conn.execute("INSERT INTO course (id) VALUES (7)")

        row = conn.execute("SELECT COUNT(*) FROM course").fetchone()
        assert row is not None
        return int(row[0])


print(count_courses())  # 1
```

Trong hệ thống DB thực, có thể dùng **connection pool**. «Đóng» ở tầng ứng dụng đôi khi có nghĩa **trả kết nối về pool**, không phải luôn đóng socket vật lý ngay lập tức; phải hiểu giao diện thư viện đang dùng.

### 13.3. Tài nguyên managed và tài nguyên native

Một đối tượng Python có thể bọc bộ đệm native hoặc kết nối OS. Việc nó được GC thu hồi «vào lúc nào đó» không phải lúc nào cũng đáp ứng yêu cầu **giải phóng kịp thời**. Với tài nguyên cần giải phóng đúng thời điểm, ưu tiên cơ chế vòng đời tường minh như `with`/`close`, RAII hoặc scope.

## 14. Tham chiếu treo do dữ liệu bị di chuyển hoặc sửa cấu trúc

Không chỉ `free` trực tiếp mới làm một đường truy cập cũ trở nên không hợp lệ. Một cấu trúc dữ liệu có thể **thay đổi vị trí lưu trữ** khi mở rộng hoặc xóa phần tử.

### 14.1. `std::vector` trong C++

```cpp
#include <vector>

int main() {
    std::vector<int> values{71, 72};
    int *first = &values[0];

    values.push_back(73);
    // Nếu vector tái cấp phát, first không còn hợp lệ.
    // KHÔNG dereference first ở đây.

    return 0;
}
```

`push_back` **có thể** gây tái cấp phát khi dung lượng không đủ; khi đó con trỏ/tham chiếu/iterator tới phần tử cũ có thể mất hiệu lực. Việc một lần chạy không tái cấp phát không làm mã dựa vào `first` sau thay đổi trở thành an toàn tổng quát.

### 14.2. Bất biến định danh và bất biến địa chỉ

Một đối tượng có thể được nhận diện bằng **ID nghiệp vụ** trong CSDL, còn địa chỉ bộ nhớ chỉ là chi tiết tạm thời. Với dữ liệu có thể di chuyển hoặc tái cấu trúc, giữ **ID/index được xác thực lại** hoặc tham chiếu có hợp đồng vòng đời rõ có thể an toàn hơn giữ raw pointer dài hạn.

Không phải chỉ số nào cũng ổn định: nếu xóa một phần tử khỏi list, vị trí của những phần tử sau có thể thay đổi. Cần hiểu **hợp đồng của chính cấu trúc dữ liệu**.

### 14.3. Iterator invalidation là họ lỗi gần UAF

Sau khi sửa container, iterator có thể không còn hợp lệ dù bản thân chương trình không gọi `free` tường minh. Trong C++, quy tắc iterator invalidation khác nhau giữa `vector`, `list`, `unordered_map` và các thao tác cụ thể. Không được áp dụng một quy tắc chung «mọi iterator luôn sống tới khi container bị hủy».

## 15. Concurrency: ai đang dùng khi người khác giải phóng?

Trong chương trình đa luồng, lỗi vòng đời có thêm yếu tố **thời gian giữa các luồng**.

Một tình huống khái niệm:

```text
Luồng A: nhận con trỏ tới đối tượng X.
Luồng B: quyết định X không còn cần, giải phóng X.
Luồng A: tiếp tục đọc thuộc tính của X.
        → có thể use-after-free.
```

### 15.1. Kiểm tra rồi dùng không phải một phép nguyên tử

Lệnh «nếu con trỏ chưa NULL thì đọc» không đủ để bảo đảm an toàn nếu một luồng khác có thể giải phóng đối tượng **ngay sau bước kiểm tra**.

Đúng đắn đòi hỏi hợp đồng đồng bộ và vòng đời, chẳng hạn:

- Khóa/mutex phù hợp bảo vệ cả thời gian truy cập.
- Quyền sở hữu chia sẻ với đồng bộ đúng kiểu.
- Đọc theo snapshot bất biến có thời hạn sống được bảo đảm.
- Các kỹ thuật chuyên dụng như hazard pointers hoặc epoch-based reclamation trong cấu trúc đồng thời, khi có lý do và kiến thức phù hợp.

Không nên tự xây cơ chế thu hồi bộ nhớ lock-free phức tạp chỉ để thay một mutex nếu chưa có yêu cầu hiệu năng và kiểm chứng đủ mạnh.

### 15.2. Vấn đề ABA

Ở mức khái niệm, một vị trí bộ nhớ có thể:

1. Chứa đối tượng A.
2. Được giải phóng.
3. Được cấp phát lại và chứa đối tượng B **tại cùng địa chỉ**.

Nếu thuật toán chỉ so sánh địa chỉ, nó có thể tưởng «không có gì thay đổi». Đây là một nguyên nhân của **vấn đề ABA** trong một số thuật toán đồng thời. Địa chỉ bằng nhau **không chứng minh cùng một vòng đời đối tượng**.

### 15.3. Dữ liệu bền vững vẫn cần cơ chế riêng

Ngay cả khi chương trình dùng Rust an toàn hoặc GC đúng, hai request cập nhật một bản ghi khóa học đồng thời vẫn có thể gây **lost update** trong CSDL. Memory safety và tính nhất quán giao dịch là **hai bài toán khác nhau**.

## 16. Phân tích chi phí bộ nhớ theo số lượt yêu cầu

Một rò rỉ nhỏ nhưng lặp lại có thể trở thành vấn đề lớn.

Giả sử mỗi request làm giữ lại thêm một đối tượng kích thước hiệu dụng `b` byte, sau `r` request:

$$
M(r) = M_0 + b\,r.
$$

Với `b=2\ \text{KiB}` và `r=500\,000`:

$$
\Delta M = 2\times500\,000\ \text{KiB}
=1\,000\,000\ \text{KiB}
\approx 976.6\ \text{MiB}.
$$

Đây là **mô hình minh họa**, không phải cam kết tiến trình sẽ tăng RSS đúng bằng con số đó. Chi phí đối tượng, metadata allocator và cơ chế GC có thể làm đo đạc khác đi.

### 16.1. Rò rỉ tuyến tính và dữ liệu hợp lệ tăng trưởng

Giả sử một dịch vụ cần giữ 100 bài học trong cache và số lượng bài học ổn định. Nếu sau mỗi lần đọc toàn bộ nội dung lại thêm 100 bản sao vào list toàn cục, dung lượng có xu hướng tăng theo số lượt đọc: đó là dấu hiệu rò rỉ theo tải.

Ngược lại, một hệ thống vừa nhập thêm 1 triệu bản ghi **thực sự cần lưu trong bộ nhớ** có thể dùng nhiều RAM hơn mà không phải memory leak. Cần hỏi: **dữ liệu còn cần hay đã hết vòng đời nghiệp vụ?**

### 16.2. Bộ nhớ đỉnh và tổng cấp phát là hai đại lượng khác

Một thuật toán có thể:

- Cấp phát tổng cộng nhiều GiB qua hàng nghìn vòng.
- Giải phóng/tái sử dụng liên tục.
- Chỉ có vài MiB **đồng thời còn sống**.

Vì vậy, cần phân biệt **total allocated bytes**, **live/retained bytes**, **peak memory** và **RSS**. Chúng trả lời các câu hỏi hiệu năng khác nhau.

### 16.3. Độ phức tạp không gian

Nếu mỗi request thêm một mục mới vào cache không giới hạn, không gian có thể `O(r)` theo số yêu cầu phân biệt. Một cache giới hạn theo số mục có thể có `O(K)` mục, với `K` là giới hạn; tuy nhiên **kích thước mục** và bộ nhớ đỉnh vẫn cần được giới hạn riêng khi cần.

## 17. Phát hiện lỗi thấp cấp: AddressSanitizer và LeakSanitizer

Các **sanitizer** là công cụ chẩn đoán có thể phát hiện một số lỗi bộ nhớ khi chạy bản chương trình đã được biên dịch/thiết lập tương ứng.

### 17.1. AddressSanitizer (ASan)

ASan thường hữu ích để phát hiện:

- Truy cập heap sau khi giải phóng.
- Một số truy cập ngoài biên vùng nhớ.
- Một số dạng dùng bộ nhớ khi đã hết phạm vi sống.
- Các lỗi bộ nhớ khác theo khả năng của trình biên dịch/runtime.

Ví dụ lệnh biên dịch **minh họa dành cho môi trường C hỗ trợ Clang hoặc GCC và ASan**:

```bash
cc -g -O1 -fsanitize=address -fno-omit-frame-pointer \
   example.c -o example_asan

./example_asan
```

Trong quy trình bài học này **không chạy lệnh trên**. Cú pháp dòng lệnh và tính khả dụng phụ thuộc nền tảng, compiler và cách liên kết. Khi dùng công cụ, hãy chạy trên mã thử nghiệm có kiểm soát.

### 17.2. ASan phát hiện vấn đề khi đường lỗi được thực thi

Một chương trình có lỗi UAF nằm trong nhánh chưa từng chạy có thể không bị phát hiện chỉ vì build bật sanitizer. Cần các trường hợp thử phù hợp để **đi qua đường lỗi**.

Ngoài ra, một báo cáo từ ASan cho biết điều gì đã được quan sát trong môi trường có instrumentation; nó không phải chứng minh hình thức chương trình đã hoàn toàn không còn lỗi.

### 17.3. LeakSanitizer (LSan)

LSan dùng để phát hiện những khối cấp phát còn chưa được giải phóng trong hoàn cảnh công cụ có thể theo dõi. Nó có thể tích hợp với ASan trên một số nền tảng, hoặc dùng theo cấu hình riêng tùy compiler/runtime.

Các điểm cần nhớ:

- Không phải mọi hệ điều hành/compiler đều hỗ trợ giống nhau.
- Thư viện native, allocator riêng hoặc cách kết thúc tiến trình có thể ảnh hưởng báo cáo.
- Một khối được tham chiếu từ biến global có thể được công cụ phân loại khác với khối hoàn toàn thất lạc; không nên gọi mọi báo cáo «still reachable» là cùng một loại rò rỉ nghiệp vụ.

### 17.4. Dấu vết cấp phát và giải phóng

Một báo cáo hữu ích thường trả lời:

1. Vùng nhớ được **cấp phát ở đâu**?
2. Nó được **giải phóng ở đâu**?
3. Truy cập sai xảy ra ở **dòng nào và trên đường gọi nào**?

Với UAF, ba mốc này tạo thành chuỗi nguyên nhân rõ hơn việc chỉ xem địa chỉ hay câu lệnh bị crash cuối cùng.

## 18. Valgrind, debugger và giới hạn của từng công cụ

**Valgrind Memcheck** trên các nền tảng được hỗ trợ có thể giúp tìm:

- Một số truy cập bộ nhớ không hợp lệ.
- Sử dụng giá trị chưa khởi tạo theo cơ chế theo dõi của công cụ.
- Các khối bộ nhớ thất lạc hoặc còn đạt tới khi chương trình kết thúc.

Lệnh minh họa trên nền tảng cài Valgrind:

```bash
valgrind --leak-check=full --show-leak-kinds=all ./example
```

Valgrind có thể làm chương trình chạy chậm đáng kể. Nó cũng không thay thế mọi cơ chế kiểm tra và không được hỗ trợ đầy đủ cho mọi OS/kiến trúc/kiểu chương trình.

### 18.1. Debugger giúp kiểm tra trạng thái

Một debugger có thể:

- Đặt breakpoint tại hàm cấp phát và giải phóng.
- Xem backtrace của các lời gọi.
- Kiểm tra biến giữ con trỏ và trạng thái chủ sở hữu.
- Theo dõi lúc một đối tượng bị hủy.

Nhưng chỉ dựa vào debugger không bảo đảm phát hiện tất cả lỗi, đặc biệt lỗi phụ thuộc thời điểm đồng thời, tối ưu hóa compiler hoặc tải dài hạn.

### 18.2. Sanitizer và memory profiler phục vụ mục tiêu khác

| Công cụ | Mục tiêu chính | Không tự bảo đảm |
| --- | --- | --- |
| ASan | Phát hiện nhiều truy cập bộ nhớ không hợp lệ khi chạy mã được instrument | Không bao phủ mọi nhánh hoặc mọi cơ chế cấp phát |
| LSan | Tìm nhiều dạng cấp phát chưa được giải phóng | Không tự xác định nhu cầu nghiệp vụ của mọi cache |
| Valgrind Memcheck | Theo dõi nhiều lỗi heap/giá trị chưa khởi tạo trên nền tảng hỗ trợ | Không chạy tối ưu trên mọi môi trường |
| Debugger | Lần vết luồng điều khiển và trạng thái cụ thể | Không tự chứng minh không có lỗi bộ nhớ |
| Heap profiler | Đo đối tượng còn sống, đường giữ tham chiếu hoặc cấp phát | Không nhất thiết chỉ ra một UAF thấp cấp |
| Giám sát RSS | Quan sát mức RAM resident của tiến trình | Không chứng minh có/không có leak |

**Phối hợp công cụ theo giả thuyết lỗi** thường hiệu quả hơn việc bật một công cụ rồi mong nó trả mọi câu trả lời.

## 19. Python `tracemalloc`: theo dõi cấp phát được runtime ghi nhận

Trong Python, `tracemalloc` có thể ghi nhận nhiều phép cấp phát bộ nhớ được theo dõi bởi Python, giúp so sánh các snapshot để tìm vị trí mã tạo ra tăng trưởng.

### 19.1. Ví dụ chụp trước và sau

```python
import tracemalloc


def build_reports(n: int) -> list[bytes]:
    return [bytes(2048) for _ in range(n)]


tracemalloc.start()
before = tracemalloc.take_snapshot()

reports = build_reports(1000)

after = tracemalloc.take_snapshot()
for stat in after.compare_to(before, "lineno")[:5]:
    print(stat)

# Xóa tham chiếu khi không còn cần:
del reports
tracemalloc.stop()
```

Chú ý: do đối tượng `reports` còn được giữ khi chụp `after`, tăng trưởng ở snapshot đó **là có chủ đích trong ví dụ**. Muốn kết luận leak, cần xem sau khi dữ liệu đã hết vòng đời nghiệp vụ và sau các pha tải–nghỉ lặp lại.

### 19.2. Vì sao `tracemalloc` không phải công cụ đo mọi RAM?

`tracemalloc` theo dõi những cấp phát được tích hợp với cơ chế theo dõi của Python. Nó có thể **không thấy đầy đủ bộ nhớ native** được quản lý bên ngoài cơ chế đó, ví dụ một số extension hoặc thư viện C tự cấp phát. Nếu RSS tăng mà snapshot Python không tăng tương ứng, cần xem xét native allocations, allocator cache, mmap và các nguồn tài nguyên khác.

### 19.3. Đọc snapshot theo đường giữ tham chiếu

Một vị trí cấp phát xuất hiện nhiều trong thống kê chưa đủ để kết luận nó sai. Cần xác định:

1. Đối tượng được cấp phát do thao tác nào?
2. Sau khi thao tác hoàn tất, điều gì vẫn giữ tham chiếu tới nó?
3. Số lượng đối tượng **còn sống** có tăng theo yêu cầu phân biệt không?
4. Có cache/buffer hợp lệ giữ lại để tái sử dụng không?

Trên các runtime có heap snapshot/retaining path, đường «root → global cache → callback → dữ liệu lớn» thường là bằng chứng thuyết phục hơn một con số RSS.

## 20. Chẩn đoán theo quy trình: từ triệu chứng tới giả thuyết

Một quy trình kiểm tra rò rỉ trong dịch vụ học tập:

### Bước 1 — Xác định triệu chứng và đơn vị đo

Ghi rõ bộ nhớ nào tăng: RSS, heap used, số đối tượng Python, native heap, số file descriptor hay số kết nối DB. Những đồ thị khác nhau có thể cùng tăng nhưng cần cách sửa khác nhau.

### Bước 2 — Tạo một tải có thể lặp lại

Ví dụ mô phỏng:

```text
1. Khởi động dịch vụ ở một trạng thái đã biết.
2. Gọi API đọc bài học 1.000 lần với cùng tập ID.
3. Để hoàn tất các tác vụ và cho GC hoạt động theo cơ chế runtime.
4. Đo heap còn sống và số resource chưa đóng.
5. Lặp 3–5 chu kỳ với điều kiện so sánh tương đương.
```

Không kết luận từ một phép đo duy nhất ngay sau lúc hệ thống vừa tăng dung lượng cache.

### Bước 3 — So sánh sau pha nghỉ

Nếu sau mỗi vòng tải và nghỉ, số đối tượng còn sống tăng bền vững mà dữ liệu nghiệp vụ không tăng, hãy tìm các đường giữ tham chiếu. Nếu chỉ RSS tăng một đợt rồi ổn định, có thể là **warm-up, cấp phát vùng đệm hoặc allocator giữ bộ nhớ để tái sử dụng**.

### Bước 4 — Khoanh vùng bằng nhóm chức năng

So sánh các tuyến xử lý:

- API chỉ đọc danh sách khóa học.
- API tạo báo cáo lớn.
- Luồng import dữ liệu CSV.
- Đăng ký/hủy đăng ký listener.
- Tác vụ định kỳ.

Một mẫu tăng trưởng chỉ xuất hiện khi mở–đóng báo cáo gợi ý nên kiểm tra listener, cache và closure ở luồng đó.

### Bước 5 — Chọn công cụ theo ngôn ngữ và loại lỗi

Nếu crash trên C/C++ với địa chỉ đã `free`, ưu tiên sanitizer và backtrace cấp phát–giải phóng. Nếu số đối tượng Python sống lâu tăng, dùng snapshot/heap profiler. Nếu nhiều kết nối DB bị giữ, kiểm tra pool và đường `close`.

### Bước 6 — Sửa quyền sở hữu/vòng đời, không chỉ che triệu chứng

Restart tiến trình mỗi đêm hoặc tăng RAM có thể là biện pháp giảm ảnh hưởng tạm thời, nhưng không tự sửa chỗ giữ tham chiếu hoặc truy cập bộ nhớ hết hạn.

### Bước 7 — Viết kiểm thử hồi quy

Tạo test cho:

- Đường lỗi sau khi một phần tài nguyên đã được cấp.
- Nhiều lượt tạo–hủy đối tượng.
- Đầu vào rỗng và dữ liệu lớn.
- Cập nhật đồng thời nếu có trạng thái chia sẻ.
- Hành vi khi bộ cấp phát hoặc dịch vụ ngoài báo lỗi.

**Báo cáo phải gắn với một nguyên nhân và điều kiện tái hiện**, không chỉ phát biểu chung «bộ nhớ có vẻ tăng».

## 21. Thiết kế tránh lỗi trong dịch vụ và hệ thống thực tế

### 21.1. Quy tắc vòng đời rõ hơn việc nhớ từng lệnh `free`

Trong mọi ngôn ngữ, hãy trả lời:

- Ai tạo tài nguyên?
- Ai sở hữu?
- Ai được phép **mượn** và dùng tới khi nào?
- Ai giải phóng?
- Nếu lỗi giữa chừng, đường dọn dẹp ở đâu?

Một mô-đun có API rõ có thể giảm số đường đi tự do của tài nguyên; nhưng **quá nhiều tầng trừu tượng không có hợp đồng** lại che mất chủ sở hữu thực.

### 21.2. Ưu tiên cấu trúc có vòng đời xác định

Ví dụ:

- C++: `std::vector`, `std::string`, `std::unique_ptr` thay cho quản lý raw pointer trong nhiều trường hợp.
- Python: context manager cho tệp và giao dịch; danh sách/dict được giới hạn theo nhu cầu.
- JavaScript: hủy listener/timer/subscription khi component kết thúc.
- Rust: áp dụng ownership/borrowing, ưu tiên mã an toàn và hạn chế `unsafe`.

### 21.3. Bảo đảm thất bại không để tài nguyên thất lạc

Một API lấy dữ liệu có thể mở tệp rồi lỗi khi parse. Một giao dịch DB có thể ghi một phần rồi lỗi khi mạng đứt. Cần thiết kế:

- Dọn dẹp qua `finally`/context manager/RAII.
- Rollback khi giao dịch không hoàn tất theo hợp đồng.
- Timeout và cơ chế hủy tác vụ có kiểm soát.
- Không dùng tham chiếu đến buffer đã trả về pool.

### 21.4. Quản lý cache theo dữ liệu và tải thật

Một cache cần công bố:

- Khóa và phạm vi người dùng/tenant.
- Giới hạn số mục và/hoặc dung lượng byte.
- Thời hạn tồn tại và chính sách thay thế.
- Cách cập nhật/vô hiệu hóa khi nguồn dữ liệu đổi.
- Cách tránh giữ đối tượng lớn qua closure hoặc listener không cần thiết.

### 21.5. Mối liên hệ với an toàn bảo mật

UAF trong mã native có thể trở thành **lỗ hổng an toàn bộ nhớ**. Một số kẻ tấn công có thể cố điều khiển dữ liệu/timing để làm chương trình dùng vùng nhớ đã tái cấp phát. Vì vậy:

- Đừng coi UAF chỉ là «lỗi crash».
- Dùng compiler hardening và sanitizer trong quá trình kiểm thử thích hợp.
- Rà soát ranh giới FFI, buffer và thư viện native.
- Giảm quyền tiến trình và giới hạn bề mặt tấn công.
- Vá lỗi, cập nhật phụ thuộc và kiểm thử hồi quy.

Mục tiêu là **ngăn lỗi vòng đời từ thiết kế**; không dựa vào một cơ chế bảo vệ duy nhất.

## 22. Những ngộ nhận phổ biến

| Ngộ nhận | Thực tế |
| --- | --- |
| «Rò rỉ bộ nhớ là truy cập sau `free`» | Rò rỉ là không thu hồi khi cần; truy cập sau thu hồi là UAF |
| «Còn con trỏ nghĩa là còn đối tượng» | Con trỏ có thể treo sau khi vòng đời đối tượng kết thúc |
| «`free(p)` đặt mọi bí danh thành NULL» | Không; những con trỏ khác vẫn có thể trỏ tới khối đã giải phóng |
| «Nếu không crash thì UAF không nguy hiểm» | Hành vi không xác định, kết quả tình cờ không phải bảo đảm |
| «Một lần `free` bị quên luôn làm RSS tăng ngay» | Allocator, tải và OS có thể che triệu chứng |
| «Mọi con trỏ lạ đều là UAF» | Có thể là con trỏ chưa khởi tạo, ngoài biên, use-after-scope... |
| «GC loại bỏ mọi memory leak» | GC không thu hồi đối tượng còn tham chiếu mạnh dù không còn cần |
| «Chu trình tham chiếu Python chắc chắn leak» | CPython có bộ thu gom chu trình phù hợp |
| «`shared_ptr` không bao giờ leak» | Chu trình sở hữu mạnh có thể giữ các đối tượng mãi |
| «Rust không thể rò rỉ hoặc có UAF trong mọi trường hợp» | Safe Rust có bảo đảm mạnh, nhưng `unsafe`/FFI và một số cách giữ vòng đời vẫn có giới hạn |
| «`unique_ptr` làm raw pointer đi kèm tự an toàn» | Raw pointer có thể treo khi chủ sở hữu bị hủy |
| «`with conn` trong sqlite3 luôn đóng connection» | Context manager connection xử lý giao dịch, không tự đóng |
| «RSS không giảm chứng minh memory leak» | Allocator/GC có thể giữ bộ nhớ để tái sử dụng |
| «Sanitizer chạy một lần không báo lỗi là mã an toàn» | Chỉ những đường thực thi và lỗi trong phạm vi phát hiện được kiểm tra |
| «Đặt cache thành dict là tối ưu chắc chắn» | Cache vô hạn có thể tăng RAM và giữ dữ liệu cũ |
| «Async hoặc dùng lớp là hết vấn đề» | Đồng thời, ownership và vòng đời vẫn cần thiết kế |

## 23. Bài tập thực hành và đáp án gợi ý

### Bài 1 — Phân biệt ba khái niệm

Cho ba tình huống:

1. Hàm C cấp phát một khối rồi làm mất mọi con trỏ tới khối mà không `free`.
2. Biến `b` vẫn chứa địa chỉ của khối đã được `free` qua `a`.
3. Chương trình đọc `*b` sau bước 2.

Hãy gọi đúng tên của mỗi tình huống.

**Đáp án:** (1) memory leak, (2) con trỏ treo, (3) use-after-free. Chỉ có con trỏ treo chưa đồng nghĩa đã thực hiện truy cập UAF.

### Bài 2 — Vì sao đặt `NULL` chưa đủ?

Đoạn C có `int *a = malloc(...); int *b = a; free(a); a = NULL;`. `b` có tự trở thành `NULL` không? Có được dereference `b` nữa không?

**Đáp án:** không. `b` là bí danh riêng, không tự đổi; khối đã hết vòng đời nên không được dereference `b`.

### Bài 3 — Một chương trình vẫn in được số cũ

Một chương trình C đã `free(p)` nhưng `printf("%d", *p)` tình cờ vẫn in giá trị trước đó. Có thể kết luận thao tác an toàn không?

**Đáp án:** không. Đây là hành vi không xác định do UAF; kết quả một lần chạy không bảo đảm gì cho lần sau, compiler khác hoặc dữ liệu khác.

### Bài 4 — Double free và giải phóng sai đối tượng

Vì sao hai câu lệnh `free(p); free(p);` thường sai, còn `free(NULL);` được C cho phép?

**Đáp án:** lần `free(p)` đầu làm khối được giải phóng; nếu `p` vẫn giữ giá trị cũ, lần hai cố giải phóng một khối đã được thu hồi là không hợp lệ. `free(NULL)` được định nghĩa không thực hiện thao tác nào. Đặt `p=NULL` chỉ bảo vệ chính con trỏ đó, không các bí danh.

### Bài 5 — Tham chiếu tới biến cục bộ

Một hàm C trả `&local` khi `local` là biến tự động. Vì sao con trỏ không còn dùng hợp lệ sau khi hàm trả?

**Đáp án:** vòng đời của biến cục bộ kết thúc khi rời phạm vi tương ứng, con trỏ trở thành treo. Không phải cần gọi `free` mới có lỗi hết vòng đời.

### Bài 6 — Bản ghi cache không giới hạn

Một dict toàn cục giữ mọi báo cáo từng được yêu cầu và không xóa mục. Vì sao GC không «tự dọn các báo cáo cũ»?

**Đáp án:** dict là tham chiếu mạnh từ gốc còn sống, nên các báo cáo còn đạt tới được. Cần giới hạn cache, hết hạn dữ liệu hoặc bỏ tham chiếu theo hợp đồng.

### Bài 7 — Chu trình `shared_ptr`

Hai đối tượng C++ dùng `shared_ptr` trỏ tới nhau. Khi không còn biến ngoài giữ chúng, điều gì có thể xảy ra? Nêu cơ chế giảm nguy cơ.

**Đáp án:** số chủ sở hữu mạnh của mỗi đối tượng có thể vẫn lớn hơn 0 vì chúng giữ nhau, gây rò rỉ. Dùng `weak_ptr` cho liên kết không sở hữu phù hợp.

### Bài 8 — Rust và move

Với `let a = String::from("CS"); let b = a;`, vì sao Rust an toàn từ chối dùng lại `a` như chủ sở hữu chuỗi? Nó có bảo đảm mã `unsafe` hoặc FFI luôn đúng không?

**Đáp án:** quyền sở hữu `String` đã chuyển sang `b`, nên dùng lại `a` bị kiểm tra tĩnh từ chối. `unsafe`/FFI vẫn đòi hỏi lập trình viên duy trì các bất biến an toàn.

### Bài 9 — Bộ nhớ tiến trình không giảm

Sau khi hoàn tất một tác vụ lớn, đồ thị RSS không giảm nhưng heap snapshot cho thấy số đối tượng còn sống trở lại mức ổn định. Có thể kết luận đã memory leak chưa?

**Đáp án:** chưa. Allocator có thể giữ bộ nhớ để tái sử dụng. Cần đo live/retained objects, allocator/native memory và xu hướng qua nhiều chu kỳ.

### Bài 10 — Listener dài hạn

Một màn hình web mỗi lần mở đều đăng ký listener lên `window` nhưng không hủy khi đóng. Giải thích vì sao bộ nhớ có thể tăng.

**Đáp án:** đối tượng `window` sống dài; listener và closure có thể giữ dữ liệu màn hình, khiến GC không thu hồi. Hủy đăng ký đúng callback và kiểm tra đường giữ tham chiếu.

### Bài 11 — Vì sao không chỉ dùng `tracemalloc`?

Một extension C cấp phát buffer native lớn không qua các cơ chế được `tracemalloc` theo dõi. Tại sao snapshot có thể không thấy bộ nhớ đó?

**Đáp án:** `tracemalloc` không phải bộ đo toàn bộ RAM của tiến trình; cần kết hợp công cụ theo dõi native memory/RSS/allocator tương ứng.

### Bài 12 — Lựa chọn công cụ

Hãy chọn công cụ hoặc phương pháp phù hợp cho ba tình huống: C++ truy cập con trỏ sau `delete`; Python giữ list báo cáo mãi; dịch vụ thiếu connection DB.

**Đáp án gợi ý:** ASan và backtrace cho C++; heap snapshot/`tracemalloc` cùng điều tra tham chiếu cho Python; thống kê pool/connection và đường dọn dẹp tài nguyên cho DB.

### Bài 13 — Tái cấp phát `std::vector`

Vì sao con trỏ `&values[0]` có thể không dùng được sau `values.push_back(...)`?

**Đáp án:** `vector` có thể tái cấp phát vùng lưu trữ khi không đủ dung lượng. Con trỏ tới phần tử cũ mất hiệu lực nếu điều đó xảy ra; phải xét quy tắc invalidation của container.

### Bài 14 — Lập công thức tăng trưởng

Mỗi lượt xử lý làm giữ lại 4 KiB dữ liệu không còn cần. Sau 100.000 lượt, tổng dữ liệu giữ thêm khoảng bao nhiêu MiB, bỏ qua overhead?

**Đáp án:** `400\,000` KiB, tương đương khoảng `390.625` MiB. Đây là chi phí dữ liệu theo mô hình đơn giản, không phải dự đoán RSS chính xác.

### Bài 15 — Rò rỉ RAM và rò rỉ tài nguyên OS

Một tiến trình mở tệp qua hàng nghìn yêu cầu và quên đóng; heap không tăng đáng kể nhưng không mở thêm tệp được. Tại sao?

**Đáp án:** file descriptor/handle là tài nguyên có giới hạn riêng. Đó là **rò rỉ tài nguyên**, không nhất thiết thể hiện thành tăng heap lớn. Dùng `with` hoặc cơ chế đóng tương đương.

### Bài 16 — Đề xuất chiến lược cho dịch vụ học tập

Một dịch vụ Python tạo báo cáo tiến độ bằng cách lấy dữ liệu từ DB, dựng một dict kết quả, đưa nó vào cache toàn cục rồi trả JSON. Sau nhiều ngày bộ nhớ tăng đều. Hãy nêu các bước điều tra và hai phương án sửa.

**Gợi ý:** đo số mục/dung lượng cache qua chu kỳ tải–nghỉ; so sánh snapshot; kiểm tra dữ liệu đã hết thời hạn hay còn người dùng thật; xem closure/listener và native allocations. Có thể dùng cache có giới hạn/TTL, bỏ tham chiếu khi hết vòng đời, hoặc chỉ cache thông tin tổng hợp nhỏ theo khóa ổn định với chính sách vô hiệu hóa.

## 24. Bảng kiểm trước khi hoàn thành một chức năng dùng bộ nhớ

1. **Vòng đời:** dữ liệu được tạo khi nào và khi nào không còn cần?
2. **Quyền sở hữu:** ai có trách nhiệm thu hồi tài nguyên?
3. **Mượn và bí danh:** những thành phần nào giữ tham chiếu tới cùng đối tượng?
4. **Giải phóng:** có đường nào giải phóng quá sớm, hai lần hoặc không giải phóng không?
5. **Thời hạn sống:** có con trỏ tới biến cục bộ hoặc phần tử container đã bị invalidation không?
6. **Đường lỗi:** nếu một bước cấp phát/truy vấn thất bại, các tài nguyên trước đó có được dọn dẹp không?
7. **Cache:** có giới hạn mục/dung lượng, thời hạn và quy tắc vô hiệu hóa rõ không?
8. **GC:** còn tham chiếu mạnh nào từ global, callback, closure hoặc registry tới đối tượng không cần nữa không?
9. **Weak reference:** có quan hệ không sở hữu nào phù hợp và đã xử lý trường hợp đối tượng biến mất chưa?
10. **Tài nguyên OS:** tệp, socket, timer, task và connection pool có được đóng/trả lại đúng vòng đời không?
11. **Đồng thời:** có ai truy cập đối tượng trong lúc một luồng khác thu hồi nó không?
12. **Cấu trúc dữ liệu:** thao tác thêm/xóa có làm iterator/con trỏ hiện có mất hiệu lực không?
13. **Công cụ:** sanitizer, heap profiler hoặc thống kê pool nào phù hợp với giả thuyết lỗi?
14. **Đo đạc:** đã tách RSS, live heap, peak, total allocations và native memory chưa?
15. **Kiểm thử:** đã thử tải lặp, đường lỗi, dữ liệu lớn, dữ liệu rỗng và cập nhật đồng thời chưa?
16. **Bảo mật:** mã native/FFI có ranh giới ownership và kiểm thử an toàn bộ nhớ chưa?
17. **Hợp đồng:** người gọi có biết hàm trả quyền sở hữu hay chỉ một tham chiếu mượn không?
18. **Tái hiện:** có thể mô tả điều kiện tạo lỗi và kiểm chứng sửa lỗi bằng một test hồi quy không?

**Ghi nhớ:** **rò rỉ bộ nhớ** là vấn đề **không thu hồi dữ liệu/tài nguyên khi không còn cần**; **tham chiếu treo** là đường dẫn tới đối tượng đã hết vòng đời; **use-after-free** là **dùng đường dẫn đó sau khi vùng nhớ đã được thu hồi**, có thể tạo hành vi không xác định và lỗ hổng bảo mật. GC làm giảm gánh nặng giải phóng thủ công nhưng không biết mục nào trong cache hay listener đã hết giá trị nghiệp vụ; RAII, con trỏ thông minh và Rust an toàn giúp làm rõ quyền sở hữu theo những cách khác nhau nhưng vẫn phải dùng đúng hợp đồng. Muốn xây chương trình bền vững, hãy thiết kế **quyền sở hữu và vòng đời ngay từ đầu**, giới hạn tài nguyên dài hạn, xử lý đồng thời và lỗi, rồi kiểm chứng bằng **đo bộ nhớ phù hợp, sanitizer/profiler và kiểm thử tải–nghỉ có thể lặp lại**.
