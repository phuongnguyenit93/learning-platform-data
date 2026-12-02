# Quyền sở hữu, mượn tài nguyên và trách nhiệm thu hồi

Một chương trình mở tệp để đọc dữ liệu, cấp phát bộ nhớ để xử lý, giữ một khóa để cập nhật cấu trúc chung, rồi ghi kết quả xuống cơ sở dữ liệu. Tệp, bộ nhớ, khóa và giao dịch đều có vòng đời. Nếu chương trình **quên giải phóng**, nó có thể cạn tài nguyên; nếu **giải phóng quá sớm**, phần mã còn cần tài nguyên có thể lỗi; nếu **hai nơi cùng nghĩ mình chịu trách nhiệm thu hồi**, ta có thể đóng hoặc giải phóng trùng. Những lỗi ấy thường không hiện ra trong một ví dụ nhỏ nhưng có thể làm dịch vụ dài ngày không ổn định.

Giả sử một hàm mở tệp rồi phát sinh ngoại lệ trước khi đóng:

~~~python
def load_first_line_bad(path: str) -> str:
    stream = open(path, "r", encoding="utf-8")
    line = stream.readline()
    process(line)             # Có thể ném ngoại lệ.
    stream.close()            # Không được thực hiện nếu process lỗi.
    return line
~~~

Trong ví dụ, `stream.close()` không có đường thực thi đảm bảo khi `process` lỗi. Cách tốt hơn với đối tượng tệp Python là đưa thao tác vào một **ngữ cảnh quản lý tài nguyên**:

~~~python
def load_first_line(path: str) -> str:
    with open(path, "r", encoding="utf-8") as stream:
        line = stream.readline()
        process(line)
        return line
~~~

Khối `with` gọi cơ chế kết thúc ngữ cảnh cả khi thoát bình thường lẫn khi thân khối ném ngoại lệ. Với tệp thông thường, cơ chế đó đóng tệp; nhưng lỗi khi đóng/flush vẫn cần được hiểu theo hợp đồng cụ thể.

Bài học **“Quyền sở hữu, mượn tài nguyên và trách nhiệm thu hồi”** thuộc chương **Chương trình và bộ nhớ** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Mục tiêu là xây dựng nền tảng khoa học máy tính qua biểu diễn thông tin, cấu trúc dữ liệu, logic, thuật toán và tính đúng đắn, đồng thời kết nối các khái niệm này với cơ chế hệ điều hành, mạng, cơ sở dữ liệu và những chương trình thực tế. Ta sẽ tìm hiểu **ai sở hữu tài nguyên**, **ai được mượn để sử dụng**, **tài nguyên còn hợp lệ đến bao giờ**, và **ai phải thu hồi trong mọi đường thực thi**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **tài nguyên**, **vòng đời**, **quyền sở hữu** (*ownership*), **mượn** (*borrowing*) và **thu hồi** (*cleanup/release*) bằng các ví dụ cụ thể.
2. Phân biệt **danh tính đối tượng**, **tham chiếu/con trỏ**, **quyền sửa**, **quyền sở hữu** và **thời gian sống**; không đồng nhất một biến có tham chiếu với chủ sở hữu.
3. Nhận diện các lỗi **memory leak, resource leak, use-after-free, dangling reference, double free, double close**, và trường hợp dùng khóa sau khi trạng thái đã thay đổi.
4. Phân biệt **bộ nhớ stack/heap**, vùng nhớ tự quản lý, bộ nhớ do garbage collector quản lý và tài nguyên ngoài bộ nhớ.
5. Mô phỏng quy tắc **move, immutable borrow, mutable borrow và lifetime** trong Rust ở mức cơ bản.
6. Mô tả **RAII** và sự khác nhau giữa `std::unique_ptr`, `std::shared_ptr`, `std::weak_ptr` trong C++.
7. Dùng `with`/context manager và `try/finally` của Python, `try-with-resources` của Java để thu hồi đúng khi xảy ra lỗi.
8. Thiết kế hợp đồng API cho **trả quyền sở hữu, nhận quyền sở hữu, mượn chỉ đọc, mượn có thể sửa** và giới hạn thời gian sống của kết quả trả.
9. Quản lý vòng đời **tệp, socket, khóa, giao dịch DB, worker và tác vụ bất đồng bộ** với một chủ thể điều phối rõ ràng.
10. Phân tích đánh đổi giữa **copy và chia sẻ**, reference counting, garbage collection, cấu trúc bất biến và zero-copy.
11. Viết bất biến về vòng đời, kiểm thử đường lỗi và lập luận vì sao một phương thức phải có đúng một chính sách thu hồi.
12. Liên hệ sở hữu tài nguyên với tính đúng, hiệu năng, đồng thời và khả năng vận hành của hệ thống.

## 2. Tài nguyên là gì và tại sao có vòng đời?

Trong lập trình, **tài nguyên** là thứ chương trình sử dụng mà việc chiếm giữ, chia sẻ hoặc giải phóng phải tuân theo một quy tắc. Không phải tài nguyên nào cũng là một object cấp cao hay một vùng RAM.

| Tài nguyên | Hành động nhận/khởi tạo | Hành động giải phóng/kết thúc | Rủi ro nếu bỏ quên |
|---|---|---|---|
| Vùng nhớ cấp phát động | `malloc`, `new` hoặc allocator | `free`, `delete` hay cơ chế quản lý tương ứng | Tăng bộ nhớ, cạn heap |
| Tệp đang mở | `open`/mở handle | `close`, context manager/RAII | Hết file descriptor, mất thời điểm flush |
| Socket mạng | Tạo/kết nối socket | Đóng hoặc shutdown phù hợp | Hết descriptor, kết nối treo |
| Khóa đồng bộ | `lock.acquire()` | `lock.release()` | Deadlock, tác vụ khác chờ mãi |
| Kết nối DB | Mượn/tạo connection | Trả pool hoặc đóng tùy hợp đồng | Cạn pool, timeout |
| Giao dịch | Begin transaction | Commit hoặc rollback | Giữ lock, thay đổi dở dang |
| Bộ đệm/memory map | Ánh xạ/cấp phát | Unmap/release | Chiếm địa chỉ, file handle |
| Tác vụ worker/thread | Khởi chạy task | Join/cancel/await hoặc chuyển quyền giám sát | Tác vụ chạy lạc, treo shutdown |
| Đăng ký callback/subscribe | Subscribe/register | Unsubscribe/dispose | Callback còn chạy, giữ đối tượng sống |
| Phiên/lease | Acquire lease | Release hoặc đợi hết hạn theo hợp đồng | Khóa logic lâu, dữ liệu cũ |

Một vòng đời tối thiểu có thể hình dung:

~~~text
CHƯA NHẬN ──acquire──> ĐANG SỞ HỮU ──release──> ĐÃ KẾT THÚC
                           │
                           ├─ borrow/use ──> đang sử dụng, chưa chuyển quyền
                           │
                           └─ transfer ownership ──> chủ sở hữu khác
~~~

Thao tác **acquire có thể thất bại**, thao tác **release cũng có thể thất bại**, và nhiều tài nguyên cho phép nhiều người dùng đọc đồng thời nhưng không cho phép thay đổi đồng thời. Vì thế sơ đồ đơn giản trên cần được gắn với hợp đồng của từng loại tài nguyên.

### 2.1. Ba câu hỏi luôn phải trả lời

Với một tài nguyên cụ thể, hãy xác định:

1. **Ai là chủ sở hữu?** Thành phần nào phải bảo đảm tài nguyên được kết thúc đúng quy tắc?
2. **Ai được sử dụng, theo quyền gì?** Đọc, sửa, giữ lâu, gửi sang luồng khác, hay chỉ sử dụng trong một lời gọi?
3. **Tài nguyên còn hợp lệ đến lúc nào?** Kết thúc scope, sau lời gọi `close`, lúc transaction commit, sau callback, hay khi một owner khác quyết định?

Nếu không xác định rõ, các lỗi dạng “người gọi nghĩ hàm sẽ đóng, còn hàm nghĩ người gọi sẽ đóng” rất dễ xảy ra.

### 2.2. Quyền sở hữu không đồng nghĩa có quyền truy cập

Ví dụ một service có thể **mượn** kết nối từ pool. Trong lúc mượn, service được thực hiện truy vấn theo hợp đồng, nhưng **pool vẫn chịu trách nhiệm sở hữu/duy trì kết nối vật lý**, còn service chịu trách nhiệm **trả lượt mượn** đúng cách.

Tương tự, một hàm nhận `const std::string&` trong C++ có quyền đọc chuỗi, nhưng thường **không sở hữu** đối tượng và không được tự gọi `delete` vào địa chỉ ấy. Một hàm nhận `&str` của Rust mượn dữ liệu chuỗi, không tự giành ownership của `String`.

### 2.3. Quyền sở hữu là một hợp đồng, không phải địa chỉ vật lý

Một con trỏ, tham chiếu hoặc ID cho biết **cách tìm đến một đối tượng/tài nguyên**, nhưng không tự cho biết:

- Có được quyền sửa đối tượng không?
- Có được phép giữ con trỏ sau khi hàm trả về không?
- Có được phép giải phóng nó không?
- Liệu đối tượng còn sống khi dùng không?
- Ai bảo đảm tài nguyên được giải phóng đúng một lần?

Với C/C++, một con trỏ thô có thể là **owning** hoặc **non-owning** tùy hợp đồng; cú pháp `T*` một mình không giải quyết sự khác biệt đó. Với Python, có một tham chiếu tới object khiến object còn được tham chiếu trong runtime phù hợp, nhưng không tự làm người giữ tham chiếu chịu trách nhiệm đóng socket/file.

## 3. Mô hình quyền sở hữu: độc quyền, chia sẻ và mượn

Có nhiều cách tổ chức quyền sở hữu; ba mô hình cơ bản là:

### 3.1. Sở hữu độc quyền (*unique/exclusive ownership*)

Tại một thời điểm, một chủ thể là owner chịu trách nhiệm kết thúc tài nguyên. Nó có thể **cho mượn** quyền truy cập giới hạn, hoặc **chuyển quyền** cho chủ thể khác theo hợp đồng.

~~~text
Owner A ──owns──> Resource R
   │
   ├── borrow read ──> Function F
   └── transfer ownership ──> Owner B
                               │
                               └── now responsible for release
~~~

Ưu điểm: thời điểm thu hồi dễ xác định; giảm double free và chi phí đồng bộ đếm owner. Nhược điểm: cần thiết kế rõ khi nhiều thành phần cùng muốn sử dụng hoặc khi thời gian sống không lồng nhau đơn giản.

### 3.2. Sở hữu chia sẻ (*shared ownership*)

Nhiều chủ thể cùng **giữ quyền sở hữu** một đối tượng; tài nguyên được kết thúc khi những owner theo cơ chế đó không còn hoặc khi hợp đồng kết thúc rõ.

Ví dụ trong C++ có `std::shared_ptr<T>` sử dụng quản lý tham chiếu chung. Nhưng:

- Shared ownership **không đồng nghĩa thread-safety của chính đối tượng T**.
- Vòng tham chiếu mạnh (*reference cycle*) có thể ngăn cơ chế reference counting thu hồi.
- Chia sẻ ownership không bảo đảm mỗi owner có quyền sửa tùy ý.

### 3.3. Mượn tài nguyên (*borrowing*)

Một nơi được phép truy cập tài nguyên **trong một phạm vi hoặc thời gian sống giới hạn**, nhưng không sở hữu và không quyết định thu hồi. Mượn có thể:

- **Chỉ đọc**: được quan sát dữ liệu, không sửa qua đường mượn đó.
- **Có thể sửa**: được thay đổi dữ liệu trong phạm vi đã quy định.
- **Mượn từ pool**: có lượt sử dụng tài nguyên nhưng phải trả cho owner/pool, không hủy tài nguyên vật lý.
- **Mượn một view/slice**: được truy cập một phần dữ liệu của owner mà không tự tạo bản sao.

Sự khác biệt này rất quan trọng: **được phép dùng không có nghĩa được phép giải phóng**.

## 4. Các lỗi vòng đời điển hình

### 4.1. Rò rỉ bộ nhớ (*memory leak*)

Chương trình cấp phát vùng nhớ nhưng đánh mất con đường hoặc trách nhiệm giải phóng, khiến vùng nhớ không được tái sử dụng theo chính sách.

~~~c
#include <stdlib.h>

void leaking(void) {
    int *data = malloc(1000 * sizeof *data);
    if (data == NULL) return;
    data[0] = 42;
    // Thiếu free(data): vùng nhớ không được giải phóng trước khi rời hàm.
}
~~~

Nếu `leaking()` được gọi rất nhiều lần trong một tiến trình chạy lâu, bộ nhớ có thể tăng dần. Việc hệ điều hành có thể thu hồi tài nguyên của tiến trình **khi tiến trình kết thúc** không sửa được hậu quả trong lúc tiến trình còn hoạt động.

### 4.2. Dùng sau khi giải phóng (*use-after-free*)

~~~c
#include <stdlib.h>

void bad_use(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) return;
    *p = 7;
    free(p);
    // Không được đọc *p từ đây: vùng nhớ đã được free.
}
~~~

Đọc hoặc ghi qua con trỏ đã hết hiệu lực có thể tạo **undefined behavior** trong C/C++, không đơn giản chỉ là “giá trị sai”. Trong thực tế, lỗi có thể gây crash, làm hỏng dữ liệu hoặc tạo lỗ hổng bảo mật. **Không chạy phần truy cập sau free để thử may rủi**.

### 4.3. Giải phóng hai lần (*double free*)

~~~c
#include <stdlib.h>

void bad_double_free(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) return;
    free(p);
    // free(p) lần nữa là không hợp lệ.
}
~~~

Tình huống này thường xuất hiện khi hai thành phần cùng nghĩ mình sở hữu một con trỏ, hoặc khi đường xử lý lỗi giải phóng rồi đường kết thúc bình thường lại giải phóng.

### 4.4. Tham chiếu treo (*dangling reference*)

Một hàm trả địa chỉ của biến cục bộ có thời gian sống đã kết thúc:

~~~c
// VÍ DỤ SAI: không sử dụng hàm này.
int *invalid_pointer(void) {
    int local = 10;
    return &local; // Con trỏ tới đối tượng tự động đã hết lifetime khi hàm trả.
}
~~~

Không thể vì địa chỉ số học “trông còn có dữ liệu” mà kết luận tham chiếu hợp lệ. **Lifetime** là điều kiện ngữ nghĩa, không phải chỉ là liệu byte cũ có còn nằm trong RAM.

### 4.5. Rò rỉ tài nguyên ngoài bộ nhớ

Một tệp mở nhưng không đóng; một kết nối không trả lại pool; một lock đã acquire nhưng không release; một transaction bỏ dở — tất cả có thể gây lỗi vận hành dù bộ nhớ object được garbage collector thu hồi.

### 4.6. Giải phóng quá sớm và quyền mượn chưa kết thúc

Nếu một hàm nhận con trỏ tới vùng nhớ do caller sở hữu, nhưng tự gọi `free(pointer)`, caller có thể tiếp tục dùng vùng nhớ đã hết hiệu lực. Ngược lại, nếu caller giải phóng trong khi một callback bất đồng bộ vẫn dùng con trỏ mượn, callback có thể truy cập tài nguyên không còn sống.

**Bất biến cốt lõi:** không sử dụng tài nguyên qua một đường truy cập sau khi thời gian sống hợp lệ của tài nguyên đã kết thúc.

## 5. Bộ nhớ, scope và lifetime không phải cùng một khái niệm

### 5.1. Scope là phạm vi tên được truy cập, lifetime là thời gian đối tượng hợp lệ

**Scope** thường là phạm vi mã nguồn mà một tên được nhận diện theo quy tắc ngôn ngữ. **Lifetime** là khoảng thời gian mà đối tượng hoặc vùng lưu trữ tồn tại hợp lệ. Hai thứ có thể liên quan nhưng không đồng nhất.

Trong C:

~~~c
int *create_number(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) return NULL;
    *p = 42;
    return p;
}
~~~

Tên cục bộ `p` hết scope khi hàm trả về, nhưng vùng nhớ mà nó trỏ đến vẫn **chưa được giải phóng** và được caller nhận trách nhiệm theo hợp đồng. Ngược lại:

~~~c
int *invalid(void) {
    int x = 42;
    return &x;  // Sai: x hết lifetime khi hàm kết thúc.
}
~~~

Tên `x` cục bộ và đối tượng tự động có lifetime kết thúc khi hàm trả. Trả địa chỉ `&x` không kéo dài thời gian sống của `x`.

### 5.2. Stack và heap là mô hình lưu trữ, không phải tên gọi ownership

Trong mô hình triển khai thông dụng:

- **Stack/call stack** lưu thông tin lời gọi và nhiều đối tượng có thời gian sống tự động; phần cấp phát và thu hồi thường gắn với gọi/trả hàm.
- **Heap/dynamic storage** hỗ trợ đối tượng có thời gian sống không cố định bởi một khung lời gọi, được quản lý qua allocator, RAII, runtime/GC hoặc cơ chế khác.
- **Static/global storage** có vòng đời riêng, thường liên quan đến thời gian chạy của chương trình hoặc module.

Nhưng không nên khẳng định mọi biến cục bộ chắc chắn nằm vật lý trên stack, mọi object đều nằm trên heap, hoặc một object được cấp phát heap phải có nhiều owner. Compiler có thể tối ưu lưu vào thanh ghi, loại bỏ cấp phát hoặc tổ chức dữ liệu theo chiến lược khác. **Quy tắc ngôn ngữ và lifetime hợp lệ mới là nền tảng để suy luận**.

### 5.3. Borrow có thể ngắn hơn lifetime của tài nguyên

~~~text
time ───────────────────────────────────────────────────────>
Owner tạo R ──┬───────────────────────────────┬── kết thúc R
              │                               │
              ├─ borrow read ──┐              │
              │                └─ hết borrow  │
              │                               │
              └────────── R vẫn hợp lệ ───────┘
~~~

Khi borrow kết thúc, **tài nguyên không nhất thiết được giải phóng**. Owner vẫn có thể sử dụng hoặc cho mượn lại R. Ngược lại, tài nguyên không nên kết thúc trong khi còn người mượn hợp lệ cần sử dụng, trừ khi hợp đồng có cơ chế từ chối/hủy lượt mượn được định nghĩa và kiểm soát an toàn.

### 5.4. Một tên có thể thay đổi mà object cũ vẫn còn

Trong Python:

~~~python
a = ["P01"]
b = a
a = ["P02"]

print(b)  # ['P01']
print(a)  # ['P02']
~~~

Phép gán lại `a` không tự “xóa” list cũ, bởi `b` còn tham chiếu tới nó. Trong một runtime có quản lý bộ nhớ, thời gian sống của object không được suy chỉ từ việc một tên bị gán lại; các tham chiếu khác, vòng tham chiếu, GC và đối tượng ngoại vi đều có ảnh hưởng.

## 6. C: quyền thu hồi phải được biểu diễn bằng hợp đồng

C cung cấp `malloc`/`calloc`/`realloc` và `free` cho bộ nhớ động, cùng API tài nguyên như `fopen`/`fclose`, `socket`/`close` trên các nền tảng thích hợp. Ngôn ngữ không tự cấp một hệ thống ownership tĩnh phổ quát cho mọi con trỏ. Vì vậy người viết API cần nói rõ **ai cấp phát, ai giải phóng, ai chỉ mượn**.

### 6.1. Cấp phát rồi chuyển quyền cho caller

~~~c
#include <stdlib.h>

int *make_number(int value) {
    int *p = malloc(sizeof *p);
    if (p == NULL) return NULL;
    *p = value;
    return p;
}

int main(void) {
    int *number = make_number(42);
    if (number == NULL) return 1;

    /* number hiện là con trỏ owning theo hợp đồng này. */
    int answer = *number;
    free(number);
    number = NULL;

    return answer == 42 ? 0 : 1;
}
~~~

Hợp đồng của `make_number`: thành công thì **chuyển ownership của vùng nhớ** sang caller. Caller phải gọi `free` đúng một lần sau khi không còn cần và không dùng con trỏ cũ nữa. Gán `number = NULL` sau `free` giúp tránh dùng nhầm **chính biến đó**, nhưng không làm các alias khác tự trở thành NULL.

### 6.2. Một hàm chỉ mượn con trỏ

~~~c
#include <stddef.h>

long sum_array(const int *values, size_t length) {
    long sum = 0;
    for (size_t i = 0; i < length; ++i) {
        sum += values[i];
    }
    return sum;
}
~~~

Hợp đồng minh họa: `values` trỏ đến ít nhất `length` phần tử `int` hợp lệ; hàm **đọc, không sở hữu** và **không gọi free(values)**. Caller vẫn chịu trách nhiệm thời gian sống của mảng. `const int *` giới hạn thay đổi giá trị qua đường con trỏ này; không tự bảo đảm không có tác vụ khác đang sửa mảng, và không kiểm tra độ dài vật lý của vùng nhớ.

Với tổng rất lớn, kiểu `long` vẫn có thể tràn tùy miền đầu vào, dẫn đến lỗi độc lập với vấn đề ownership. Đây là ví dụ cho thấy **tính đúng thuật toán và tính hợp lệ tài nguyên** phải được xem xét cùng nhau.

### 6.3. Dùng một đường dọn dẹp chung khi có nhiều bước thất bại

Trong C, mẫu `goto cleanup` có thể làm rõ trách nhiệm nếu một hàm sở hữu nhiều tài nguyên:

~~~c
#include <stdio.h>
#include <stdlib.h>

int read_one_line(const char *path) {
    FILE *file = NULL;
    char *buffer = NULL;
    int result = -1;

    file = fopen(path, "r");
    if (file == NULL) goto cleanup;

    buffer = malloc(256);
    if (buffer == NULL) goto cleanup;

    if (fgets(buffer, 256, file) == NULL) goto cleanup;

    /* Xử lý buffer tại đây; không giữ con trỏ sang sau free. */
    result = 0;

cleanup:
    free(buffer);  /* free(NULL) được định nghĩa là hợp lệ. */
    if (file != NULL && fclose(file) != 0) {
        result = -1;
    }
    return result;
}
~~~

Các đường lỗi khác nhau đều đi qua **một vùng thu hồi**, giảm nguy cơ quên `free` hoặc `fclose`. Ở đây file được đóng kể cả khi `malloc` hoặc `fgets` thất bại. Hàm trả mã lỗi thay vì im lặng về lỗi đóng.

Đây là một trong nhiều mẫu hợp lệ. Với nhiều tài nguyên, thường thu hồi **theo thứ tự ngược với thứ tự nhận** để tránh một tài nguyên phụ thuộc tài nguyên khác đã bị đóng trước.

### 6.4. Khi nào hàm nhận và chiếm quyền sở hữu?

Giả sử API:

~~~c
/* Hợp đồng giả định: consume_buffer CHIẾM QUYỀN con trỏ buffer khi nhận.
   Caller không được dùng hay free(buffer) sau khi chuyển thành công. */
void consume_buffer(char *buffer);
~~~

Chỉ nhìn chữ ký `char *` không cho biết điều này. Phải có tài liệu/hợp đồng về:

- Điều kiện con trỏ hợp lệ và bộ cấp phát tương thích.
- Thành công thì quyền thuộc ai và được giải phóng bằng hàm nào.
- Nếu hàm trả lỗi thì đã nhận ownership hay caller vẫn giữ?
- Có đường gọi bất đồng bộ giữ buffer sau khi hàm trả không?

Nếu API không nói rõ, hai bên dễ có **double free** hoặc **leak**. Những quy ước đặt tên như `create/destroy`, `take/borrow`, và công cụ phân tích tĩnh giúp tăng khả năng đọc nhưng không tự biến cú pháp con trỏ thành hệ thống sở hữu an toàn.

### 6.5. `realloc`: khi cấp phát thất bại không được làm mất con trỏ cũ

Một lỗi C thường gặp:

~~~c
/* VÍ DỤ SAI nếu realloc thất bại:
   p = realloc(p, new_size);
   => nếu trả NULL, ta có thể mất con trỏ vùng nhớ cũ. */
~~~

Cách giữ con trỏ cũ:

~~~c
#include <stdlib.h>

int grow_int_buffer(int **owner, size_t new_count) {
    if (owner == NULL) return -1;
    /* Giả sử new_count > 0 và phép nhân kích thước không tràn. */
    void *candidate = realloc(*owner, new_count * sizeof(int));
    if (candidate == NULL) return -1;

    *owner = candidate;
    return 0;
}
~~~

Đây chỉ là mô hình giao diện tối giản; sản phẩm cần kiểm tra **tràn phép nhân kích thước**, trường hợp kích thước bằng 0, và trạng thái ownership trong mọi nhánh. Khi `realloc` thành công, vùng nhớ có thể chuyển địa chỉ và **mọi alias tới vùng cũ cần được xem xét lại**, không được dùng những con trỏ con còn trỏ vào vị trí cũ một cách mù quáng.

## 7. C++ và RAII: gắn thu hồi với vòng đời object quản lý

**Resource Acquisition Is Initialization (RAII)** là phong cách C++ đặt ownership của tài nguyên vào một object có constructor/destructor, sao cho khi object owner ra khỏi lifetime thông thường, destructor có thể giải phóng tài nguyên mà không cần caller tự gọi cleanup ở mọi đường.

### 7.1. Scoped object quản lý tài nguyên

~~~cpp
#include <fstream>
#include <stdexcept>
#include <string>

std::string first_line(const std::string& path) {
    std::ifstream input(path);
    if (!input.is_open()) {
        throw std::runtime_error("Không mở được tệp");
    }

    std::string line;
    std::getline(input, line);
    return line;  // input bị hủy khi rời phạm vi theo RAII.
}
~~~

Không cần gọi `input.close()` ở từng nhánh `return`/ngoại lệ; destructor của `std::ifstream` đóng handle mà nó sở hữu. Tuy nhiên lỗi I/O trong lúc làm việc và lỗi khi flush/đóng cần được xem theo hợp đồng stream; destructor không phải cơ chế báo mọi lỗi thu hồi chi tiết cho caller.

### 7.2. `std::unique_ptr`: một chủ sở hữu

~~~cpp
#include <iostream>
#include <memory>
#include <utility>

int main() {
    auto owner_a = std::make_unique<int>(42);

    // auto owner_b = owner_a;   // Không hợp lệ: không copy unique_ptr.
    auto owner_b = std::move(owner_a);

    if (!owner_a) {
        std::cout << "Ownership đã được chuyển\n";
    }
    std::cout << *owner_b << '\n';  // 42
}
~~~

`std::unique_ptr<T>` quản lý một con trỏ theo **unique ownership**. `std::move` cho phép chuyển ownership qua move operation của `unique_ptr`; sau move, `owner_a` ở trạng thái rỗng trong ví dụ, còn `owner_b` chịu trách nhiệm hủy đối tượng khi lifetime kết thúc.

**Quan trọng:** `std::move` là một phép chuyển kiểu để cho phép chọn move operation; nó không tự “di chuyển mọi byte” hoặc tự giải phóng. Hiệu ứng thực tế do move constructor/assignment của kiểu quyết định.

### 7.3. Một hàm mượn dữ liệu không cần sở hữu

~~~cpp
#include <string>

std::size_t name_size(const std::string& name) {
    return name.size();
}
~~~

`const std::string&` ở đây dùng để **mượn đọc** chuỗi hợp lệ trong thời gian lời gọi. Hàm không tự sở hữu chuỗi và không gọi `delete`. Caller phải bảo đảm chuỗi còn sống trong thời gian cần dùng. Tham chiếu const không tự tạo bất biến toàn cục của object nếu tồn tại alias khác hay có truy cập đồng thời không được bảo vệ.

### 7.4. RAII cho khóa

~~~cpp
#include <mutex>

std::mutex mu;
int counter = 0;

void increment() {
    std::lock_guard<std::mutex> guard(mu);
    ++counter;
}  // guard hủy và unlock mu ở cuối scope.
~~~

Nếu phần bên trong ném ngoại lệ, RAII vẫn giải phóng lock trong các đường unwinding thông thường. Nhưng chương trình còn phải tránh deadlock do lấy nhiều khóa sai thứ tự, callback gọi lại hoặc giữ lock trong I/O chậm. RAII giúp **đảm bảo thu hồi lượt sở hữu khóa**, không tự chứng minh mọi bất biến đồng thời đều đúng.

### 7.5. `std::shared_ptr` và `std::weak_ptr`

Khi nhiều thành phần thực sự cần sở hữu chung một object, C++ có `std::shared_ptr<T>`. Vùng quản lý theo reference counting giúp đối tượng được hủy khi **strong ownership cuối cùng kết thúc** (theo điều kiện, deleter và vòng đời phù hợp).

~~~cpp
#include <memory>
#include <string>

int main() {
    auto first = std::make_shared<std::string>("hello");
    auto second = first;  // Cùng sở hữu một đối tượng string.
    first.reset();        // second vẫn giữ ownership.
    return second->size() == 5 ? 0 : 1;
}
~~~

Nếu object A giữ `shared_ptr` tới B và B giữ `shared_ptr` tới A, vòng strong reference có thể ngăn cả hai được thu hồi bằng cơ chế đếm tham chiếu. `std::weak_ptr` biểu diễn **quan sát không giữ strong ownership**, có thể được `lock()` thành strong reference tạm thời nếu đối tượng còn sống.

~~~cpp
#include <memory>

struct Node {
    std::shared_ptr<Node> child;
    std::weak_ptr<Node> parent;  // Tránh chu trình strong owner hai chiều.
};
~~~

Shared ownership mang chi phí điều khiển đếm tham chiếu/control block; việc quản lý tham chiếu giữa luồng có những bảo đảm nhất định nhưng **không làm object được trỏ tới tự động thread-safe**. Truy cập và sửa `*ptr` vẫn phải tuân thủ quy tắc đồng bộ của dữ liệu.

### 7.6. View và tham chiếu có thể mất hiệu lực

Một `std::span<T>`, `std::string_view`, iterator hoặc con trỏ tới phần tử vector thường là **non-owning view**. Việc sử dụng chúng phải tôn trọng lifetime và điều kiện mất hiệu lực (*invalidation*).

~~~cpp
#include <vector>

void example() {
    std::vector<int> values{1, 2, 3};
    int* first = &values[0];

    // Nếu thao tác tăng kích thước khiến vector tái cấp phát,
    // first có thể bị invalidated.
    values.push_back(4);

    // Không dùng *first nếu chưa biết first còn hợp lệ.
}
~~~

Một object owner vẫn còn sống **không bảo đảm mọi con trỏ/vùng xem vào nội bộ nó còn hợp lệ** sau thay đổi cấu trúc. Ownership, lifetime và **điều kiện invalidation của container** là những lớp hợp đồng khác nhau.

### 7.7. Những ngoại lệ của RAII cần nhớ

- Destructor thông thường nên **không ném ngoại lệ**; ném khi stack unwinding có thể làm chương trình kết thúc.
- Các tài nguyên cần trả lỗi chi tiết khi đóng/commit có thể đòi **phương thức hoàn tất tường minh** trước destructor, còn destructor chỉ làm cleanup an toàn theo chính sách.
- Không dùng cùng con trỏ raw để tạo hai `unique_ptr` độc lập; điều đó dẫn đến hai owner cùng delete.
- Trong `new[]`/`delete[]`, `malloc`/`free` hay API đặc thù, bộ cấp phát và cách thu hồi phải **tương thích**. Không dùng `free` cho vùng cấp phát bằng `new`.

## 8. Rust: ownership, borrowing, move và lifetime

Rust đưa quy tắc quyền sở hữu và mượn tài nguyên vào **hệ thống kiểu và borrow checker**. Nhiều kiểu lỗi dùng sau giải phóng, chuyển ownership không hợp lệ hoặc tham chiếu sống quá ngắn bị phát hiện **khi biên dịch**, đối với các đoạn mã an toàn tuân theo quy tắc Rust.

Điều này không có nghĩa Rust không thể có leak, deadlock, lỗi logic hay bất kỳ lỗi an toàn nào; `unsafe` và FFI đòi hợp đồng bổ sung, còn một số mô hình reference counting vẫn có thể giữ tài nguyên vô thời hạn.

### 8.1. Một giá trị có một owner chính theo mô hình thông dụng

~~~rust
fn main() {
    let owner_a = String::from("Xin chào");
    let owner_b = owner_a; // Ownership của String được move.

    // println!("{}", owner_a); // Không biên dịch: owner_a đã move.
    println!("{}", owner_b);
}
~~~

`String` sở hữu vùng đệm chuỗi có cấp phát động. Trong ví dụ, phép gán `let owner_b = owner_a` là **move**, không tạo bản sao sâu của nội dung. `owner_a` không còn được phép dùng giá trị ấy. Khi `owner_b` ra khỏi scope, cơ chế `Drop` của `String` thu hồi vùng nhớ do nó quản lý.

Đối với những kiểu `Copy` như `i32`, phép gán thông thường lại sao chép giá trị:

~~~rust
fn main() {
    let a: i32 = 7;
    let b = a;
    println!("{} {}", a, b); // 7 7
}
~~~

**Không suy** từ ví dụ String rằng mọi phép gán Rust đều move; cách xử lý phụ thuộc kiểu và trait `Copy`.

### 8.2. Chuyển ownership vào một hàm

~~~rust
fn consume(text: String) {
    println!("{}", text);
} // text ra khỏi scope và được drop nếu không chuyển tiếp.

fn main() {
    let name = String::from("Lan");
    consume(name);

    // println!("{}", name); // Không hợp lệ: name đã được move.
}
~~~

Hàm `consume` nhận ownership của `String` theo chữ ký `text: String`. Nếu caller muốn giữ dữ liệu mà không chuyển quyền, có thể **mượn** bằng tham chiếu.

### 8.3. Mượn chỉ đọc với `&T`

~~~rust
fn length(text: &str) -> usize {
    text.len()
}

fn main() {
    let owner = String::from("hello");
    let n = length(&owner);

    println!("{} {}", owner, n); // hello 5
}
~~~

Hàm `length` nhận `&str` — một tham chiếu mượn tới lát chuỗi UTF-8; nó không sở hữu vùng đệm. Chuỗi do `owner` quản lý vẫn hợp lệ sau lời gọi.

Chú ý `str.len()` trong Rust trả **số byte UTF-8**, không phải số ký tự Unicode hay số grapheme người dùng nhìn thấy. Với chuỗi tiếng Việt có dấu, phân biệt này quan trọng khi tính kích thước vùng dữ liệu.

### 8.4. Có thể có nhiều mượn chỉ đọc đồng thời

~~~rust
fn main() {
    let name = String::from("An");
    let first = &name;
    let second = &name;

    println!("{} {}", first, second);
}
~~~

Các tham chiếu chỉ đọc hợp lệ có thể cùng tồn tại. Borrow checker dùng thông tin lifetime để ngăn những thay đổi có thể phá quy tắc tham chiếu trong phạm vi mã an toàn.

### 8.5. Mượn có thể sửa với `&mut T`

~~~rust
fn append_mark(text: &mut String) {
    text.push('!');
}

fn main() {
    let mut title = String::from("Chào");
    append_mark(&mut title);
    println!("{}", title); // Chào!
}
~~~

Hàm nhận mượn mutable và được phép thay đổi đối tượng `String` gốc. Trong mô hình tham chiếu Rust thông thường, một mượn mutable đang hoạt động **không được chồng lấn với một mượn khác** tới cùng dữ liệu có thể gây truy cập xung đột.

Ví dụ minh họa một chồng lấn bị từ chối:

~~~rust
fn main() {
    let mut text = String::from("abc");
    let view = &text;

    // Nếu kích hoạt dòng sau trong khi view còn được dùng phía dưới,
    // mã không hợp lệ vì có immutable borrow đang hoạt động:
    // text.push('d');

    println!("{}", view);
}
~~~

Các phiên bản Rust hiện đại có **non-lexical lifetimes (NLL)**: borrow có thể kết thúc tại lần sử dụng cuối thay vì buộc tồn tại tới cuối block từ vựng. Vì vậy khi đánh giá ví dụ, cần xét **thời gian thực sự borrow còn được dùng**, không chỉ nhìn cặp ngoặc nhọn.

### 8.6. Không trả tham chiếu tới biến cục bộ sắp bị hủy

~~~rust
// Ý tưởng sau không biên dịch:
//
// fn bad_reference() -> &String {
//     let local = String::from("hello");
//     &local
// }
~~~

`local` hết lifetime khi hàm kết thúc, nên trả `&local` sẽ tạo tham chiếu treo. Borrow checker từ chối cách viết không hợp lệ này. Nếu muốn trả một chuỗi độc lập, có thể **trả ownership**:

~~~rust
fn make_text() -> String {
    String::from("hello")
}

fn main() {
    let name = make_text();
    println!("{}", name);
}
~~~

Giá trị `String` chuyển ownership qua giá trị trả, thay vì trả một tham chiếu tới owner cục bộ đã kết thúc.

### 8.7. Lifetime annotations mô tả quan hệ hợp lệ

Một hàm trả một trong hai tham chiếu cần mô tả thời gian sống có liên hệ với các tham số:

~~~rust
fn longer<'a>(x: &'a str, y: &'a str) -> &'a str {
    if x.len() >= y.len() { x } else { y }
}

fn main() {
    let a = String::from("hello");
    let b = String::from("hi");
    let chosen = longer(&a, &b);
    println!("{}", chosen);
}
~~~

Ký hiệu `'a` thể hiện quan hệ về lifetime giữa input và output theo các ràng buộc Rust. **Nó không kéo dài lifetime thực của dữ liệu** và không tạo ra một bản sao. Caller phải bảo đảm tham chiếu trả về chỉ được dùng khi dữ liệu đích vẫn còn hợp lệ.

Trong ví dụ, so sánh `len()` là so sánh **độ dài byte UTF-8** của hai chuỗi, không phải số ký tự hiển thị.

### 8.8. Clone khác borrow

~~~rust
fn main() {
    let a = String::from("data");
    let b = a.clone();  // Tạo bản sao String độc lập.
    println!("{} {}", a, b);
}
~~~

`clone()` có thể tốn chi phí liên quan đến kích thước dữ liệu, khác với mượn `&a` không sao chép nội dung chuỗi. Không nên clone tràn lan để “dập” mọi lỗi borrow checker nếu việc chia sẻ hoặc phân chia ownership hợp lý hơn, nhưng cũng không nên né copy khi hợp đồng thật sự yêu cầu bản sao độc lập.

### 8.9. `Box`, `Rc`, `Arc` và quyền sở hữu

| Kiểu/cơ chế | Ý nghĩa phổ biến | Cẩn trọng |
|---|---|---|
| `Box<T>` | Một owner cho giá trị T được cấp phát động | Giá trị được move theo ownership |
| `Rc<T>` | Reference counting chia sẻ ownership trong ngữ cảnh một luồng | Không dùng `Rc` để chia sẻ trực tiếp qua luồng |
| `Arc<T>` | Reference counting nguyên tử cho ownership đa luồng khi các trait phù hợp | Không tự bảo đảm T được sửa an toàn |
| `&T` | Mượn chỉ đọc | Phải hợp lệ theo lifetime |
| `&mut T` | Mượn có thể sửa độc quyền theo quy tắc thông thường | Không chồng lấn mượn xung đột |
| `RefCell<T>` | Kiểm tra quy tắc mượn ở runtime với interior mutability | Vi phạm quy tắc mượn có thể panic |
| `Mutex<T>` | Bảo vệ truy cập bằng khóa, có thể dùng qua nhiều luồng với điều kiện phù hợp | Deadlock, poisoning và thứ tự khóa vẫn cần xử lý |

Ví dụ chia sẻ một bộ đếm qua các luồng cần cả ownership lẫn đồng bộ:

~~~rust
use std::sync::{Arc, Mutex};
use std::thread;

fn main() {
    let shared = Arc::new(Mutex::new(0));

    let worker_view = Arc::clone(&shared);
    let handle = thread::spawn(move || {
        let mut value = worker_view.lock().unwrap();
        *value += 1;
    });

    handle.join().unwrap();
    let result = *shared.lock().unwrap();
    assert_eq!(result, 1);
}
~~~

`Arc` quản lý ownership chia sẻ của `Mutex<i32>`; `Mutex` quản lý quyền truy cập có đồng bộ. `Arc` một mình **không đủ** để nhiều luồng sửa một số nguyên thường mà không có cơ chế phù hợp.

### 8.10. Rust vẫn có thể rò rỉ tài nguyên

Một vòng strong reference như `Rc<RefCell<Node>>` trong đó hai node giữ `Rc` tới nhau có thể không được giải phóng bằng cơ chế đếm tham chiếu. Dùng `Weak<T>` cho liên kết ngược phù hợp giúp phá chu trình strong ownership. Mã Rust còn có thể chủ động không chạy destructor qua những API như `std::mem::forget`, hoặc giữ dữ liệu sống lâu hơn mức cần thiết.

Vì vậy **kiểm soát ownership giúp loại bỏ nhiều lớp lỗi**, nhưng thiết kế vòng đời, quản lý tài nguyên và kiểm thử vẫn cần thiết.

## 9. Python: garbage collection không thay thế context manager

Python quản lý nhiều đối tượng bộ nhớ bằng cơ chế reference counting và garbage collection tùy runtime/triển khai. Nhưng **garbage collection không đồng nghĩa thu hồi đúng lúc mọi tài nguyên ngoài bộ nhớ**.

### 9.1. `with` xác định phạm vi sử dụng tệp

~~~python
def read_header(path: str) -> str:
    with open(path, "r", encoding="utf-8") as stream:
        return stream.readline().rstrip("\n")
~~~

Khi thoát khối `with`, đối tượng tệp được kết thúc theo context manager của nó, kể cả khi một câu lệnh trong thân khối ném ngoại lệ.

**Lưu ý:** `return` nằm trong khối vẫn chạy cơ chế `__exit__` trước khi hàm thực sự trả kết quả. `with` không tự nuốt mọi ngoại lệ: điều đó tùy context manager có quyết định suppress exception theo hợp đồng hay không.

### 9.2. `try/finally` cho tài nguyên có API acquire/release

~~~python
def use_resource(resource) -> None:
    resource.acquire()
    try:
        resource.do_work()
    finally:
        resource.release()
~~~

Trong các đường thực thi thoát khỏi thân `try` theo cơ chế thông thường của Python, `finally` được chạy ngay cả khi `do_work()` lỗi. Nhưng nếu `acquire()` thất bại trước khi vào `try`, `release()` không được gọi trong ví dụ; điều này thường đúng nếu acquire chưa thành công, song mỗi API có thể có **partial acquisition** cần hợp đồng riêng.

Một giới hạn khác: không cơ chế Python thông thường nào bảo đảm `finally` chạy khi tiến trình bị kill ngay lập tức, máy mất điện hay runtime hỏng nghiêm trọng. Do đó với tài nguyên phân tán hoặc lock/lease dài hạn, còn cần **timeout, lease và recovery**.

### 9.3. Tự tạo context manager

~~~python
from contextlib import contextmanager

@contextmanager
def managed_lock(lock):
    lock.acquire()
    try:
        yield
    finally:
        lock.release()


from threading import Lock

lock = Lock()

with managed_lock(lock):
    print("Trong critical section")
~~~

Đoạn mã minh họa một ngữ cảnh giữ khóa. Thực tế `threading.Lock` của Python cũng hỗ trợ dùng trực tiếp trong `with lock:`, thường gọn và tránh viết lại mã thu hồi không cần thiết.

### 9.4. Không đóng một tài nguyên mà mình chỉ mượn

Giả sử một hàm nhận stream do caller sở hữu:

~~~python
def parse_first_line(stream) -> str:
    return stream.readline().strip()
~~~

Hợp đồng hợp lý có thể là: **hàm chỉ mượn stream để đọc; caller chịu trách nhiệm đóng**.

~~~python
with open("input.txt", encoding="utf-8") as stream:
    title = parse_first_line(stream)
    # Caller vẫn sở hữu stream tới cuối khối with.
~~~

Nếu `parse_first_line` tự đóng stream, nó phá kỳ vọng của caller khi caller muốn đọc các dòng tiếp theo. Quy tắc tổng quát: **hàm không nên tự đóng tài nguyên do caller sở hữu nếu không có hợp đồng chuyển quyền rõ ràng**.

### 9.5. Đối tượng được thu gom rác vẫn có thể giữ tài nguyên lâu

~~~python
saved_streams = []

def keep_open_bad(path: str) -> None:
    stream = open(path, "rb")
    saved_streams.append(stream)
~~~

Vì list `saved_streams` giữ tham chiếu tới các stream, chương trình có thể tích lũy rất nhiều handle mà GC không có lý do thu hồi object ấy. Dù không còn dùng chúng, chúng vẫn **reachable** và tài nguyên còn bị giữ.

Không nên phụ thuộc vào thời điểm `__del__` chạy để đóng tài nguyên quan trọng. Đặc tính finalization thay đổi theo runtime, vòng tham chiếu và thời điểm chương trình kết thúc. Với resource hữu hạn, ưu tiên **thu hồi tường minh hoặc context manager**.

### 9.6. Shared ownership của object không phải quyền đóng chung

~~~python
stream = open("report.txt", "w", encoding="utf-8")
first = stream
second = stream

first.close()
# second vẫn là một tham chiếu tới cùng object,
# nhưng việc ghi qua second giờ không còn hợp lệ.
~~~

Có hai alias đến object không có nghĩa hai “quyền mở tệp” độc lập. Một lệnh đóng qua alias ảnh hưởng khả năng dùng của alias còn lại. Nếu chia sẻ stream giữa nhiều thành phần, cần xác định **owner duy nhất chịu trách nhiệm close**, và **lượt mượn nào phải kết thúc trước khi close**.

## 10. Java và một số cơ chế thu hồi tài nguyên khác

### 10.1. Java: `try-with-resources`

Java có garbage collector để quản lý đối tượng bộ nhớ, nhưng tệp, socket hoặc connection vẫn cần đóng đúng thời điểm. Với object triển khai `AutoCloseable`:

~~~java
import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;

public class Example {
    static String readFirstLine(String path) throws IOException {
        try (BufferedReader reader = new BufferedReader(new FileReader(path))) {
            return reader.readLine();
        }
    }
}
~~~

`try-with-resources` tự gọi `close()` khi thoát khối, gồm những đường ngoại lệ thông thường. Nếu cả phần thân và `close()` đều ném ngoại lệ, Java có cơ chế **suppressed exceptions** để không đơn giản làm mất nguyên nhân chính theo quy tắc của cấu trúc này.

**Khác biệt cần nhớ:** Garbage collector xử lý vòng đời bộ nhớ của object theo runtime; `AutoCloseable.close()` xử lý **vòng đời tài nguyên logic/ngoại vi** theo thời điểm lập trình viên xác định.

### 10.2. JavaScript: `try/finally` và API có hợp đồng

Trong JavaScript, một thao tác cần release có thể được bao bởi `try/finally`:

~~~javascript
async function withResource(pool, operation) {
  const resource = await pool.acquire();
  try {
    return await operation(resource);
  } finally {
    await pool.release(resource);
  }
}
~~~

Ví dụ chỉ đúng khi `pool.acquire()` thành công thì pool yêu cầu release, và `pool.release(resource)` phù hợp với API của pool. Nếu operation giữ reference và tiếp tục sử dụng **sau khi promise resolve**, việc release trong `finally` sẽ quá sớm. Người thiết kế phải quy định operation kết thúc **mọi công việc dùng resource** trước khi scope kết thúc.

Nếu release tự lỗi, lỗi ấy cần được log/báo cáo phù hợp và có thể ảnh hưởng lỗi trước đó theo ngữ nghĩa promise; không nên âm thầm bỏ qua.

### 10.3. Go: `defer` gắn cleanup với hàm

Trong Go:

~~~go
package main

import "os"

func readFile(path string) error {
    file, err := os.Open(path)
    if err != nil {
        return err
    }
    defer file.Close()

    // Đọc và xử lý file tại đây.
    return nil
}
~~~

`defer` lên lịch gọi `file.Close()` khi hàm chứa `defer` trả về theo đường bình thường hoặc trong quá trình unwind do panic. Nhưng ví dụ **bỏ qua lỗi trả về từ Close**; với tài nguyên mà lỗi đóng/flush ảnh hưởng tính đúng, cần xử lý theo hợp đồng và cấu trúc chương trình phù hợp. `defer` cũng không được hiểu là đảm bảo cleanup khi tiến trình bị chấm dứt cưỡng bức.

### 10.4. GC, reference counting, RAII và borrow checking

| Cơ chế | Quản lý chủ yếu | Ưu thế | Giới hạn phải hiểu |
|---|---|---|---|
| **Manual memory management** | Lập trình viên gọi cấp phát/thu hồi | Kiểm soát rõ, ít runtime quản lý | Rò rỉ, double free, use-after-free nếu sai |
| **RAII C++** | Object owner có destructor theo lifetime | Cleanup tự động theo scope/ownership, phù hợp ngoại lệ | Cần thiết kế owner đúng, tránh chu trình shared_ptr, destructor không bảo đảm mọi lỗi thu hồi |
| **Rust ownership + borrow checker** | Ràng buộc move/borrow/lifetime khi biên dịch | Ngăn nhiều lỗi bộ nhớ trong mã safe | Không tự ngăn leak, deadlock, lỗi miền hoặc vấn đề unsafe/FFI |
| **Reference counting** | Đếm tham chiếu owner | Thu hồi có thể gắn với mất strong reference cuối | Vòng strong reference, overhead đếm, không tự quản lý mọi resource |
| **Tracing GC** | Tìm object reachable/unreachable | Giảm gánh nặng giải phóng bộ nhớ thủ công | Thời điểm thu gom không nhất thiết dự đoán được; không thay việc close tệp |
| **Context manager/try-with-resources/defer** | Cleanup khi kết thúc block/scope/hàm | Làm rõ đường thoát và trách nhiệm | Phải chọn đúng scope; cleanup có thể lỗi; không giải quyết phân tán hay shutdown cưỡng bức |

Các cơ chế **có thể kết hợp**: Java có GC và try-with-resources; Python có quản lý bộ nhớ và context manager; Rust có kiểm tra ownership và mã thư viện dùng Drop/RAII; C++ có RAII và shared ownership. Không nên hiểu bảng là các nhóm ngôn ngữ loại trừ nhau.

## 11. Thu hồi tài nguyên khi có lỗi, ngoại lệ và thao tác dở dang

Chương trình chạy thành công ở “đường thẳng” chưa đủ. Các đường lỗi thường có **nhiều trạng thái đã acquire một phần**:

~~~text
Acquire A  ──> Acquire B  ──> Acquire C ──> Do work ──> Release C,B,A
    |               |              |          |
    v               v              v          v
  fail A          fail B         fail C      work fails
                  phải          phải        phải
                 release A      release B,A release C,B,A
~~~

**Bất biến thu hồi:** với mỗi tài nguyên đã nhận thành công và chưa chuyển ownership, phải có đường hoàn tất/thu hồi phù hợp trong các đường thoát được hỗ trợ.

### 11.1. Cleanup theo thứ tự ngược với acquire

Nếu B phụ thuộc A còn mở, ta nên nhận A rồi B và **thu hồi B trước A**. Ví dụ:

~~~python
from contextlib import ExitStack

def process_two_files(path_a: str, path_b: str) -> tuple[str, str]:
    with ExitStack() as stack:
        a = stack.enter_context(open(path_a, encoding="utf-8"))
        b = stack.enter_context(open(path_b, encoding="utf-8"))

        return a.readline(), b.readline()
~~~

Nếu mở tệp B thất bại, `ExitStack` vẫn đóng A; nếu xử lý lỗi hoặc trả sớm, các context manager được kết thúc theo thứ tự ngược. Không cần viết thủ công mọi nhánh `try/finally` khi có nhiều tài nguyên theo scope.

### 11.2. Acquire thất bại giữa chừng

Một API có thể cấp phát một phần rồi ném lỗi. Owner của API **phải công bố** nó đã tự hoàn nguyên hay để caller nhận trách nhiệm dọn phần còn lại. Không nên gọi `release` bừa khi `acquire` chưa tạo tài nguyên hợp lệ; ngược lại cũng không được bỏ sót một handle đã được cấp phát.

Ví dụ `open()` có thể thành công, sau đó `connect()` thất bại. Nếu cả hai thuộc cùng một quá trình khởi tạo, cần đảm bảo handle tệp/socket đã nhận được thu hồi ở nhánh lỗi theo đúng contract.

### 11.3. Lỗi trong chính thao tác cleanup

Thu hồi không luôn là hành động chắc chắn thành công:

- `fclose` có thể báo lỗi flush dữ liệu.
- `commit` có thể lỗi hoặc có kết quả không rõ ràng khi mất kết nối mạng.
- `socket.close` có thể có ngữ nghĩa và trạng thái phụ thuộc hệ điều hành.
- `pool.release` có thể từ chối một lease đã bị trả hoặc phát hiện connection hỏng.
- Callback cleanup có thể ném ngoại lệ.

Cần chính sách về **lỗi chính và lỗi thu hồi**, **ghi log**, **retry an toàn**, **rollback** và khả năng biết thao tác đã xảy ra hay chưa. Một chương trình không nên âm thầm chuyển trạng thái “thành công” chỉ vì cleanup không ném ngoại lệ, cũng không nên làm mất nguyên nhân lỗi ban đầu nếu vẫn cần chẩn đoán.

### 11.4. Không cleanup bằng cách che giấu lỗi quan trọng

~~~python
def risky_cleanup(resource) -> None:
    try:
        resource.do_work()
    finally:
        resource.close()
~~~

Mẫu này đảm bảo lời gọi `close` trong đường thoát thông thường. Nếu `close` tự ném lỗi, ngoại lệ close có thể làm thay đổi ngoại lệ được quan sát bởi caller; khi thiết kế library nên quyết định cách ghi nhận **cả lỗi xử lý và lỗi đóng**.

Điều này không có nghĩa mọi hàm phải nuốt lỗi close. Có những tình huống lỗi flush/commit là **thất bại dữ liệu quan trọng**, không được bỏ qua. Thứ tự ưu tiên lỗi và giao diện báo lỗi cần theo hợp đồng.

### 11.5. “Đảm bảo cleanup” có phạm vi giới hạn

Khối `finally`/destructor/RAII thông thường đảm bảo đường thoát khi mã còn chạy dưới cơ chế ngôn ngữ. Không có cơ chế nội bộ nào luôn chạy khi:

- Thiết bị mất điện;
- Hệ điều hành kill cưỡng bức tiến trình;
- Bộ nhớ/process hỏng nghiêm trọng;
- Tiến trình bị kết thúc mà không thực hiện unwinding;
- Dịch vụ ở máy khác bị mất kết nối.

Với tài nguyên phân tán, cần có **lease, timeout, heartbeat, recovery và cơ chế tái hòa giải trạng thái** phù hợp, thay vì tin rằng mọi tài nguyên đều được “close” đồng bộ khi chủ thể biến mất.

## 12. Khóa đồng thời: mượn quyền truy cập trong một critical section

Một lock không chỉ là một object; nó cấp **quyền vào vùng quan trọng** trong một thời gian. Owner logic của vùng dữ liệu chịu trách nhiệm đặt thao tác vào critical section đúng phạm vi, còn mỗi lượt acquire lock phải được release theo quy tắc.

### 12.1. Kiểm tra–cập nhật phải cùng được bảo vệ

~~~python
from threading import Lock

class Inventory:
    def __init__(self, initial: dict[str, int]):
        if any(type(v) is not int or v < 0 for v in initial.values()):
            raise ValueError("Số lượng ban đầu phải nguyên không âm")
        self._stock = dict(initial)
        self._lock = Lock()

    def reserve(self, product_id: str, quantity: int) -> bool:
        if type(quantity) is not int or quantity <= 0:
            raise ValueError("quantity phải nguyên dương")

        with self._lock:
            current = self._stock.get(product_id, 0)
            if current < quantity:
                return False
            self._stock[product_id] = current - quantity
            return True

    def quantity_of(self, product_id: str) -> int:
        with self._lock:
            return self._stock.get(product_id, 0)
~~~

`with self._lock` acquire/release theo ngữ cảnh. Quan trọng hơn, **đọc–kiểm tra–ghi cùng nằm trong một critical section**, giữ bất biến không bán vượt số lượng của instance này khi mọi thao tác cùng tuân thủ khóa.

Chỉ khóa bước đọc, nhả khóa, rồi khóa bước ghi **không đảm bảo** dữ liệu không bị thay đổi giữa hai bước. Đó là vấn đề nguyên tử của **cả thao tác nghiệp vụ**, không chỉ một câu lệnh.

### 12.2. Có khóa đúng nơi nhưng sai phạm vi chia sẻ

Nếu server có bốn **tiến trình**, mỗi tiến trình tạo một instance `Inventory` với một `Lock` riêng, không khóa nào bảo vệ được bản ghi tồn kho chung trong DB nếu các tiến trình truy cập độc lập. Phải đồng bộ ở **nguồn dữ liệu chung** bằng transaction hoặc primitive lưu trữ thích hợp.

Không dùng GIL của Python làm bằng chứng mọi read-modify-write cấp ứng dụng đều nguyên tử; chi tiết bytecode/runtime không thay thế bất biến đồng thời và contract của lock.

### 12.3. Deadlock và thứ tự khóa

Hai luồng có thể chờ nhau mãi:

~~~text
Luồng A: acquire(lock_X) ──> chờ lock_Y
Luồng B: acquire(lock_Y) ──> chờ lock_X
~~~

RAII và `with lock` đảm bảo giải phóng khi scope kết thúc, nhưng trong deadlock cả hai scope **không thể kết thúc** vì đang chờ lock khác. Các cách giảm rủi ro gồm:

- Thiết lập thứ tự lấy khóa thống nhất.
- Không gọi I/O chậm hoặc callback không kiểm soát trong khi giữ nhiều khóa nếu có thể tránh.
- Giảm phạm vi trạng thái dùng chung.
- Dùng primitive có thể nhận nhiều khóa theo hợp đồng được hỗ trợ.
- Thêm timeout/giám sát khi phù hợp, nhưng không coi timeout là giải pháp bảo toàn bất biến thay cho thiết kế.

### 12.4. Thread và quyền chịu trách nhiệm join

Một thread được khởi chạy có thể tiếp tục chạy khi hàm tạo nó đã trả về. Nếu thread mượn con trỏ tới dữ liệu cục bộ của hàm, dữ liệu có thể hết lifetime trước khi thread sử dụng, trừ khi có cơ chế đồng bộ và ownership phù hợp.

Trong C++ với `std::thread`, đối tượng thread joinable còn tồn tại khi destructor chạy mà chưa `join()`/`detach()` sẽ dẫn đến `std::terminate()`. Đây là một biểu hiện cụ thể của yêu cầu **owner phải xử lý vòng đời worker**. C++20 có `std::jthread` với chính sách quản lý vòng đời khác giúp nhiều trường hợp dễ xử lý hơn, nhưng code vẫn phải thiết kế việc dừng và tài nguyên mà worker sử dụng.

Trong Python, `Thread.join()` giúp chờ thread kết thúc, nhưng nó không tự dừng công việc. Nếu muốn shutdown có kiểm soát, cần một tín hiệu dừng/event và kiểm soát thời gian chờ, exception và dữ liệu chia sẻ.

## 13. Connection pool và giao dịch: “trả lại” khác “đóng”

### 13.1. Ai sở hữu connection?

Một pool có thể sở hữu nhiều connection vật lý đến DB. Khi request mượn một connection:

~~~text
ConnectionPool
  ├── owns connection A
  ├── owns connection B
  └── owns connection C

Request 1 ──borrow──> connection B
       │
       └── release lease ──> pool nhận lại B để tái sử dụng
~~~

Một request gọi `pool.release(connection)` không nhất thiết phải đóng socket đến DB; nó có thể **trả connection về pool**. Nếu code nhầm “mượn” thành “sở hữu” rồi đóng/tự phá connection, nó có thể làm hỏng chính sách reuse, gây connection churn hoặc làm những nơi khác thất bại.

### 13.2. Một giao diện với scope rõ

Giả mã theo kiểu Python:

~~~python
def run_query(pool, sql, params):
    connection = pool.acquire()
    try:
        return connection.execute(sql, params)
    finally:
        pool.release(connection)
~~~

Mẫu này chỉ minh họa quản lý **lượt mượn connection**; nó giả định `pool.acquire()` thành công thì caller phải release đúng một lần, và `execute` trả một kết quả **không cần giữ connection sau khi trả**.

Nếu `execute` trả **cursor hoặc iterator lazy**, kết quả có thể vẫn mượn connection để đọc tiếp. Release trước khi caller duyệt sẽ làm kết quả mất hiệu lực. Khi đó phải đưa **cả quá trình sử dụng cursor** vào phạm vi mượn, hoặc materialize dữ liệu trước khi trả tùy hợp đồng và chi phí.

### 13.3. Transaction là một vòng đời riêng

Một transaction không kết thúc chỉ vì connection được trả pool. Cần quy định:

- **Begin**: bắt đầu ranh giới transaction.
- **Commit**: xác nhận thay đổi theo đảm bảo DB.
- **Rollback**: hủy thay đổi chưa commit theo contract.
- **Release/return connection**: trả quyền dùng connection cho pool sau khi transaction được giải quyết theo hợp đồng.

~~~text
borrow connection ──> begin transaction ──> operations
                            │
                            ├── success ──> commit ──┐
                            └── failure ──> rollback┤
                                                     v
                                            return connection
~~~

Một số thư viện tự commit/rollback khi thoát context; một số yêu cầu gọi tường minh. **Đọc contract của thư viện** trước khi dựa vào `with connection:` hay destructor, không suy rằng mọi connection context manager có cùng hành vi.

### 13.4. Ví dụ cập nhật tồn kho có điều kiện

~~~sql
UPDATE inventory
SET stock = stock - :quantity
WHERE product_id = :product_id
  AND stock >= :quantity;
~~~

Bên ứng dụng phải xác thực `quantity` nguyên dương, kiểm tra số hàng thực sự cập nhật, quản lý transaction và xử lý các lỗi/rollback. Khi cần vừa ghi đơn hàng vừa giảm tồn kho, hai bước có thể phải thuộc **cùng transaction** nếu chúng cùng nằm trong một DB có cơ chế phù hợp.

Ownership của một object repository không tự tạo atomicity của transaction; **giao dịch là tài nguyên nghiệp vụ có ranh giới cần quản lý riêng**.

### 13.5. Nếu commit không có phản hồi rõ ràng?

Giả sử lệnh commit đã gửi tới DB, nhưng mạng đứt trước khi ứng dụng nhận câu trả lời. Trạng thái “không thấy response” không chứng minh DB đã rollback. Retry mù có thể tạo bản ghi trùng hoặc trừ tồn kho hai lần nếu thao tác không idempotent.

Cần cơ chế **ID nghiệp vụ, constraint, idempotency, đọc lại trạng thái và quy trình recovery** phù hợp, không chỉ cố gọi `rollback()` sau mọi timeout rồi mặc định sự thật đã đảo ngược.

## 14. Async, cancellation và tác vụ còn mượn tài nguyên

### 14.1. Scope bất đồng bộ

Một tác vụ bất đồng bộ có thể bắt đầu công việc rồi trả quyền điều khiển tại `await`. Nếu owner đóng tài nguyên trong khi công việc được lên lịch vẫn đang sử dụng, có thể xảy ra lỗi “resource already closed” hoặc truy cập đối tượng không còn hợp lệ.

~~~python
import asyncio

async def use_connection(pool):
    connection = await pool.acquire()
    try:
        return await connection.fetch("SELECT 1")
    finally:
        await pool.release(connection)
~~~

Mẫu này giả định `fetch` kết thúc hoàn toàn trước khi hàm trả và pool chấp nhận release theo contract. Nếu thao tác tạo một task **chạy độc lập** rồi không await task đó, `finally` có thể release quá sớm đối với task còn dùng connection.

### 14.2. Structured concurrency: vòng đời con nằm trong vòng đời cha

Một ý tưởng hữu ích là **công việc con có owner rõ ràng**, và scope cha không kết thúc khi còn tác vụ con cần sử dụng tài nguyên do scope cha sở hữu.

Trong Python hiện đại, `asyncio.TaskGroup` giúp tổ chức nhiều tác vụ con để đợi hoàn tất hoặc hủy/thu nhận lỗi theo contract:

~~~python
import asyncio

async def fetch_one(client, item_id: str):
    return await client.get(item_id)

async def fetch_all(client, ids: list[str]):
    async with asyncio.TaskGroup() as group:
        tasks = [
            group.create_task(fetch_one(client, item_id))
            for item_id in ids
        ]
    return [task.result() for task in tasks]
~~~

Khi thoát `async with TaskGroup()` thành công, những task con đã kết thúc, nên không còn task con âm thầm dùng `client` sau ranh giới theo chính cấu trúc đó. Ví dụ giả định client còn hợp lệ trong phạm vi TaskGroup và `client.get()` là coroutine phù hợp. Thao tác thất bại có thể làm TaskGroup hủy các tác vụ còn lại và báo lỗi theo cơ chế exception group; phải hiểu phiên bản Python và contract cụ thể nếu dùng trong sản phẩm.

### 14.3. Cancellation không đảm bảo cleanup bất đồng bộ hoàn tất

Khi coroutine bị cancel, `finally` có thể được thực thi trong đường hủy theo ngữ nghĩa runtime, nhưng nếu cleanup **cần await một thao tác có thể bị hủy/timeout**, phải xác định chính sách:

- Cleanup có thể bị cancel tiếp không?
- Cần giới hạn thời gian cleanup?
- Có cần đặt tài nguyên ở trạng thái hỏng rồi discard thay vì trả pool?
- Làm sao tránh bỏ mất ngoại lệ chính khi cleanup cũng lỗi?
- Nếu process mất kết nối, ai dọn tài nguyên từ xa?

Có các công cụ runtime như `asyncio.shield` hoặc scope hủy có cấu trúc trong thư viện khác, nhưng **không có công cụ nào bảo đảm tiến trình không thể bị chấm dứt cưỡng bức**. Chỉ dùng chúng khi hiểu rõ contract và tác dụng phụ.

### 14.4. Task detached cần một owner khác

Nếu API khởi chạy task nền rồi lập tức trả về:

~~~python
# Minh họa ý tưởng cần cẩn trọng:
task = asyncio.create_task(background_send(message))
~~~

ai chịu trách nhiệm giữ `task`, thu nhận exception, hủy khi shutdown và đảm bảo `message`/connection còn sống? Nếu không có owner, task có thể bị bỏ quên hoặc sử dụng tài nguyên sau khi scope request kết thúc.

Thiết kế tốt cần một supervisor/queue/TaskGroup hay thành phần quản lý công việc phù hợp. **Chuyển công việc sang background cũng là chuyển trách nhiệm theo dõi vòng đời**, không phải xóa trách nhiệm đó.

## 15. Buffer, view và zero-copy: hiệu năng đổi lấy ràng buộc lifetime

### 15.1. Bản sao độc lập và view mượn

Một `bytes` trong Python là giá trị bất biến theo giao diện; `bytearray` mutable. Một `memoryview` có thể cung cấp truy cập **không sao chép dữ liệu** đến buffer bên dưới.

~~~python
buffer = bytearray(b"ABCDE")
view = memoryview(buffer)[1:4]

print(bytes(view))  # b'BCD'
buffer[2] = ord("x")
print(bytes(view))  # b'BxD'

view.release()
~~~

`view` quan sát dữ liệu của `buffer`, nên sửa buffer ở vị trí nằm trong view làm kết quả thay đổi. View không phải một bản sao độc lập. Việc release view là thao tác **kết thúc lượt sử dụng view**, không đồng nghĩa xóa `buffer` nếu vẫn còn owner khác.

Trong Python, một số thay đổi làm **resize** `bytearray` khi còn export buffer có thể bị cấm, vì resize có thể làm view mất hiệu lực. Đây là ví dụ runtime bảo vệ một phần hợp đồng borrow.

### 15.2. Zero-copy không có nghĩa không có chi phí

Tránh copy một buffer dài \(B\) byte có thể tiết kiệm chi phí \(O(B)\) cho việc sao chép nội dung, nhưng việc giữ view:

- Làm owner buffer phải còn hợp lệ.
- Có thể ngăn resize hoặc khiến bộ nhớ lớn bị giữ lâu.
- Có thể tạo race nếu dữ liệu mutable được sửa đồng thời.
- Cần định nghĩa kết quả trả là **snapshot hay live view**.
- Không làm biến mất chi phí đọc, xử lý và I/O sau đó.

Nếu phải gửi dữ liệu sang tiến trình khác qua mạng, runtime có thể vẫn cần mã hóa, copy hoặc chuyển qua kernel theo cơ chế transport. Tên API “zero-copy” không chứng minh tất cả tầng đều không sao chép.

### 15.3. Borrowed slice không được vượt quá owner

Trong C++ hay Rust, một slice/view mượn dữ liệu không được dùng sau khi vùng chứa bên dưới hết lifetime hoặc bị invalidated theo contract. Khi một API trả view, caller cần biết:

- View sống được bao lâu?
- Có bị vô hiệu khi owner sửa, reallocate, close hoặc unmap không?
- Nó chỉ đọc hay mutable?
- Có thể dùng từ luồng khác không?
- Có thể giữ qua callback/await không?

Nếu không thể bảo đảm, việc **trả một bản sao độc lập** có thể an toàn và đơn giản hơn, dù tốn thêm bộ nhớ.

## 16. Thiết kế API với ownership tường minh

Một API tốt không bắt người gọi suy đoán ai sẽ cleanup. Ngay cả khi ngôn ngữ không có ownership type tĩnh, hợp đồng nên nói rõ.

### 16.1. Bốn mẫu trách nhiệm phổ biến

| Hành vi của API | Quy tắc ownership | Ví dụ |
|---|---|---|
| **Tạo rồi trao ownership** | Caller nhận trách nhiệm kết thúc | C hàm trả con trỏ owning; Rust hàm trả `String` |
| **Mượn đọc** | Caller giữ ownership; callee chỉ dùng trong khoảng hợp lệ | C++ `const T&`; Rust `&T`; Python stream truyền vào để đọc |
| **Mượn sửa** | Caller giữ ownership; callee được đổi trạng thái theo hợp đồng | Rust `&mut T`; Python hàm `modify_in_place` |
| **Nhận và tiêu thụ** | Caller chuyển ownership; không dùng quyền cũ sau thành công | Rust hàm nhận `String`; C API `take_buffer` được mô tả rõ |
| **Sở hữu chia sẻ** | Nhiều owner theo một cơ chế quản lý | C++ `shared_ptr`; Rust `Arc` |
| **Mượn từ pool** | Pool sở hữu tài nguyên; caller có nghĩa vụ trả lease | Connection pool, worker pool |

Một kiểu như `FileHandle` còn có thể vừa **sở hữu đối tượng wrapper** vừa **mượn tài nguyên hệ điều hành** từ một owner rộng hơn. Tránh dùng một từ “sở hữu” cho mọi tầng mà không nêu chính xác tầng nào được nói tới.

### 16.2. Quy ước tên và tài liệu

Tên hàm có thể giúp truyền đạt ý định:

- `open_connection()` / `close_connection()`.
- `borrow_connection()` / `return_connection()`.
- `get_snapshot()` / `get_live_view()`.
- `with_transaction(...)` hoặc `transaction_scope()`.
- `consume_buffer(...)` / `read_buffer(...)`.
- `copy_items()` / `items_view()`.

Tên hữu ích nhưng **không thay hợp đồng**. Tài liệu cần mô tả chuyện gì xảy ra khi lỗi, khi caller đóng hai lần, khi resource đã đóng, khi callback còn chạy và khi kết thúc chương trình.

### 16.3. Đừng che ownership bằng getter

~~~python
class Cache:
    def __init__(self):
        self._items = []

    def get_items(self):
        return self._items  # Trả thẳng list mutable nội bộ.
~~~

Caller có thể sửa `cache._items` qua kết quả trả về mà không đi qua validation. Nếu hợp đồng không cho phép, nên trả tuple/snapshot hoặc giao diện đọc phù hợp. Nhưng một tuple chứa record mutable vẫn không tạo bất biến sâu; đừng chỉ thay cú pháp container rồi tuyên bố an toàn.

### 16.4. Không đóng tài nguyên của caller theo mặc định

Ví dụ một hàm nhận `stream`:

~~~python
def count_lines(stream) -> int:
    return sum(1 for _ in stream)
~~~

Nên công bố rằng hàm **mượn stream và đọc đến hết**, nhưng **không đóng** stream; caller giữ quyền đóng sau khi dùng. Điều này giúp một pipeline có thể tái sử dụng hoặc điều phối stream theo ý muốn. Nếu hàm tự mở tệp từ `path`, nó lại thường nên **sở hữu và đóng tệp do mình mở** trong cùng scope.

### 16.5. Thời gian sống của kết quả trả phải được định nghĩa

Một hàm có thể trả:

- **Giá trị sao chép độc lập**: caller có thể giữ sau khi owner cũ kết thúc.
- **View/slice mượn**: chỉ hợp lệ khi owner còn sống và không invalidated.
- **Handle chuyển ownership**: caller có nghĩa vụ đóng.
- **Lease từ pool**: caller có nghĩa vụ trả; không được sử dụng sau khi trả.
- **Future/task**: caller hoặc supervisor phải bảo đảm tác vụ được theo dõi và hoàn tất/hủy đúng contract.

Đây là một phần của **kiểu dữ liệu ở cấp thiết kế**, ngay cả khi ngôn ngữ không biểu diễn tất cả ràng buộc ấy trong type checker.

## 17. Đánh đổi hiệu năng: copy, borrow, share và release

Quản lý tài nguyên liên quan trực tiếp tới hiệu năng, nhưng không thể kết luận **“mượn luôn nhanh hơn sao chép”** hoặc **“garbage collector luôn chậm hơn thu hồi thủ công”** mà không nêu mô hình và dữ liệu thực tế.

### 17.1. Sao chép \(B\) byte và truyền tham chiếu

Giả sử một buffer dài \(B\) byte:

- **Sao chép đầy đủ** thường cần công việc và bộ nhớ phụ tỷ lệ với \(B\): \(\Theta(B)\) theo mô hình byte được xử lý hằng số.
- **Truyền một con trỏ/view** có thể chỉ cần lượng dữ liệu biểu diễn nhỏ trong mô hình RAM, thường coi là \(O(1)\) cho phần truyền đầu mối truy cập.
- **Duyệt nội dung** qua con trỏ vẫn phải đọc dữ liệu cần xử lý; tổng chi phí của thuật toán không tự thành \(O(1)\).

Vì thế:

\[
T_{\mathrm{copy+process}}(B)
\approx T_{\mathrm{copy}}(B)+T_{\mathrm{process}}(B),
\]

trong khi:

\[
T_{\mathrm{borrow+process}}(B)
\approx T_{\mathrm{borrow}}+T_{\mathrm{process}}(B).
\]

Các biểu thức là **mô hình tách chi phí**, chưa tính cache, phân trang, NUMA, allocator, copy-on-write hay tối ưu compiler. Với payload rất nhỏ, độ phức tạp lý thuyết chưa đủ để quyết định lựa chọn nhanh hơn.

### 17.2. Khi copy giúp giảm thời gian chờ

Giả sử có một lock bảo vệ cấu trúc dữ liệu và một thao tác đọc cần phân tích danh sách lớn. Một lựa chọn:

1. Giữ lock khi duyệt toàn bộ dữ liệu ⇒ thời gian giữ khóa tỷ lệ với công việc.
2. Giữ lock ngắn để tạo snapshot rồi thả lock, xử lý snapshot ngoài lock ⇒ tăng chi phí sao chép nhưng giảm thời gian tranh chấp (tùy cách snapshot được tạo).

**Đánh đổi:** tăng memory và copy có thể cải thiện throughput hoặc độ trễ của các tác vụ khác. Nhưng snapshot phải thực sự nhất quán và đủ sâu theo hợp đồng; bản sao nông có thể còn chia sẻ nội dung mutable bị sửa đồng thời.

### 17.3. Reference counting và garbage collection

Reference counting có thể tạo overhead mỗi khi thêm/bỏ strong owner; atomic reference counting qua luồng có thể còn cần đồng bộ ở lớp đếm. Tracing GC có thể tăng chi phí theo chu kỳ quét/thu gom và ảnh hưởng latency theo runtime.

Ngược lại, nhiều GC có tối ưu vùng nhớ, cấp phát tuần tự hoặc generational collection, nên không nên kết luận mọi chương trình GC có tốc độ thấp hơn quản lý thủ công. **Đo trên workload thực tế** mới cho kết quả cần thiết.

### 17.4. Resource pool và giới hạn dung lượng

Một pool với tối đa \(C\) connection có thể tránh tạo kết nối liên tục, nhưng nếu số request cần connection đồng thời lớn hơn \(C\), sẽ có request chờ. Nếu một request mượn connection nhưng không trả, số lượt khả dụng giảm; đến lúc pool cạn, toàn hệ thống có thể timeout.

Cần xác định:

- Pool có bao nhiêu tài nguyên tối đa?
- Mỗi lượt mượn được giữ bao lâu?
- Có timeout chờ khi pool cạn không?
- Connection lỗi được loại bỏ hay tái dùng?
- Có metric số lease đang mở và thời gian mượn không?
- Nơi nào chịu trách nhiệm release khi request bị hủy?

Tối ưu resource pool không chỉ là tăng kích thước \(C\); quá nhiều kết nối có thể làm DB/OS chịu tải vượt khả năng.

### 17.5. Bộ nhớ được thu hồi nhưng độ trễ vẫn xấu

Một chương trình có thể không leak nhưng vẫn phân bổ và thu hồi hàng triệu object tạm, gây overhead allocator/GC. Ngược lại, một chương trình dùng pool lớn có thể giữ bộ nhớ lâu mà không phải leak theo thiết kế, nhưng gây memory pressure.

Phân biệt các trường hợp:

- **Leak**: tài nguyên bị giữ mà không còn mục đích và không thể/không được thu hồi theo hợp đồng.
- **Retention có chủ đích**: cache/pool giữ tài nguyên để tái sử dụng trong giới hạn.
- **Over-allocation/churn**: lượng cấp phát hoặc tốc độ cấp phát lớn dù release đúng.
- **Dangling/stale reference**: truy cập không còn hợp lệ dù có thể không làm tăng bộ nhớ.

Các metric cần phản ánh đúng mục tiêu: bộ nhớ sống, lượng cấp phát, file descriptor, connection lease, số lock chờ, thời gian giữ khóa, số tác vụ chưa kết thúc.

## 18. Thiết kế kiểm thử và lập luận về vòng đời

Bảo đảm “đã thu hồi tài nguyên” phải được kiểm tra ở **đường thành công, đường lỗi và đường hủy**, không chỉ ở một lần gọi bình thường.

### 18.1. Bất biến trạng thái và số lượt release

Một tài nguyên có trạng thái mô hình:

~~~text
NEW ──acquire──> OPEN ──release──> CLOSED
                  │
                  └──use() hợp lệ
CLOSED ──use()──> lỗi theo hợp đồng
CLOSED ──release() lần nữa──> báo lỗi hoặc no-op tùy API
~~~

Các bất biến mẫu:

- Không dùng tài nguyên ở trạng thái `CLOSED`.
- Một **owner duy nhất** chịu trách nhiệm một lần thu hồi logic trong mô hình unique ownership.
- Nếu ownership đã chuyển thành công, owner cũ không gọi release.
- Borrow không được sống quá resource theo contract.
- Nếu acquire thành công, mọi đường thoát được hỗ trợ đều có cleanup hoặc **chuyển ownership được ghi nhận**.
- Nếu một resource phụ thuộc resource khác, thứ tự thu hồi không phá hợp đồng.
- Không dùng kết quả lazy iterator sau khi đã release connection cung cấp dữ liệu.

Lưu ý API cụ thể có thể cho `close()` nhiều lần như một thao tác idempotent. Khi đó bất biến “không gọi close hai lần” không phải quy tắc chung; điều quan trọng là **không kết thúc tài nguyên khi còn lượt sử dụng hợp lệ và không giả định hợp đồng idempotency nếu chưa biết**.

### 18.2. Một fake resource để quan sát cleanup

~~~python
class FakeResource:
    def __init__(self, fail_on_work: bool = False):
        self.open = False
        self.acquire_count = 0
        self.release_count = 0
        self.fail_on_work = fail_on_work

    def acquire(self) -> None:
        if self.open:
            raise RuntimeError("Đã acquire")
        self.open = True
        self.acquire_count += 1

    def do_work(self) -> str:
        if not self.open:
            raise RuntimeError("Không còn resource")
        if self.fail_on_work:
            raise ValueError("Lỗi công việc giả lập")
        return "ok"

    def release(self) -> None:
        if not self.open:
            raise RuntimeError("Đã release hoặc chưa acquire")
        self.open = False
        self.release_count += 1


def run_with_resource(resource: FakeResource) -> str:
    resource.acquire()
    try:
        return resource.do_work()
    finally:
        resource.release()


success = FakeResource()
assert run_with_resource(success) == "ok"
assert success.acquire_count == 1
assert success.release_count == 1
assert success.open is False

failure = FakeResource(fail_on_work=True)
try:
    run_with_resource(failure)
except ValueError:
    pass
else:
    raise AssertionError("Lỗi công việc chưa được báo")

assert failure.acquire_count == 1
assert failure.release_count == 1
assert failure.open is False
~~~

Test chứng minh hành vi của **mẫu quản lý giả lập này** trong hai nhánh; không chứng minh socket hoặc DB thật an toàn khi mất mạng, kill tiến trình hay lỗi release. Thử nghiệm bổ sung có thể cho `release()` ném lỗi để kiểm tra cách báo **lỗi kép**.

### 18.3. Kiểm thử chuyển ownership

Một API unique ownership cần test:

1. Khi hàm tạo tài nguyên thành công, caller nhận được handle hợp lệ.
2. Khi API tiêu thụ/chuyển ownership, caller không còn được dùng quyền cũ (được kiểm tra tĩnh nếu ngôn ngữ hỗ trợ).
3. Khi hàm sử dụng resource mượn, nó không tự release resource.
4. Khi hàm thất bại, ownership thuộc về ai theo contract được giữ chính xác.
5. Release xảy ra đúng lúc: sau lượt mượn cuối cùng; không trước một callback/task còn chạy.

Với Rust safe code, nhiều case sai có thể được minh họa như **compile-fail tests**; với C/C++, static analysis và sanitizer hỗ trợ phát hiện một số lỗi động. Không dùng sanitizer như bằng chứng toán học đã loại bỏ mọi lỗi lifetime.

### 18.4. Fault injection

Trong hệ thống thật, nên chủ động thử các thất bại tại từng bước:

| Điểm có thể lỗi | Điều cần quan sát |
|---|---|
| `open/acquire` thất bại | Không release handle chưa có; không để rò các handle nhận trước |
| Tính toán trong scope lỗi | Context manager/finally/destructor cleanup phù hợp |
| `close/release` lỗi | Báo và xử lý lỗi theo hợp đồng; không giả thành công |
| Thời gian chờ lock hết hạn | Không để trạng thái cập nhật nửa vời |
| Connection bị mất giữa transaction | Không xác nhận thành công mù; recovery/idempotency |
| Task bị cancel khi đang dùng socket | Cleanup được lên lịch/giám sát; lease không bị dùng sau khi trả |
| Retry request sau timeout | Không tạo giao dịch nghiệp vụ trùng |
| Pool hết connection | Hệ thống có timeout/backpressure thay vì treo vô hạn |
| Buffer resize khi còn view | Runtime/API phát hiện và giữ hợp đồng hợp lệ |
| Owner bị shutdown khi còn worker | Worker được join/cancel hoặc chuyển owner phù hợp |

### 18.5. Công cụ quan sát

Tùy nền tảng, có thể sử dụng:

- **Memory sanitizer/AddressSanitizer/UndefinedBehaviorSanitizer** và công cụ phát hiện leak đối với mã native trong khả năng của từng công cụ.
- **Static analysis** về ownership, nullability và path cleanup.
- **Profiler** đếm số byte cấp phát, heap snapshot, object retention.
- **Kiểm tra descriptor/socket/connection pool metrics** trong vận hành.
- **Tracing** thời gian giữ lock, thời gian chờ acquire và vòng đời transaction.
- **Unit test và integration test** kiểm tra đường lỗi, exception và cancellation.

Công cụ hỗ trợ tìm lỗi, nhưng không tự xác định “ai nên là owner” thay cho kiến trúc và hợp đồng nghiệp vụ.

### 18.6. Phân tích một quy trình từng bước

Với một hàm xử lý tệp rồi ghi DB:

~~~text
1. Mượn connection từ pool
2. Mở file
3. Đọc dữ liệu
4. Begin transaction
5. Validate và ghi
6. Commit nếu thành công; rollback khi lỗi
7. Đóng file
8. Trả connection về pool
~~~

Hãy kiểm tra tình huống lỗi ở **bất kỳ bước 1–8**: ví dụ lỗi tại bước 2 phải trả connection; lỗi tại bước 5 phải rollback, đóng file và trả connection; lỗi commit cần chính sách xác nhận trạng thái; lỗi đóng file không được làm nhầm transaction đã commit thành rollback. Một trình tự đúng còn phải xét **mức tách transaction và nguồn dữ liệu** để tránh giữ connection/lock quá lâu khi đọc tệp lớn.

## 19. Những ngộ nhận và lỗi thiết kế thường gặp

| Ngộ nhận / lỗi | Hậu quả | Cách suy luận đúng |
|---|---|---|
| “Có con trỏ tức là sở hữu” | Callee tự free dữ liệu của caller | Chữ ký/hợp đồng phải phân biệt owning và borrowing |
| “Borrow xong phải free” | Double free hoặc giải phóng của owner | Borrow chỉ có quyền sử dụng theo phạm vi |
| “Biến hết scope là mọi vùng nhớ nó từng trỏ tới đều mất” | Không hiểu heap/lifetime | Scope tên khác lifetime đối tượng |
| “Vùng nhớ còn chứa bit cũ thì vẫn hợp lệ” | Use-after-free, undefined behavior | Lifetime hợp lệ không được xác định bằng bit còn sót |
| “Gán NULL sau free xóa mọi alias” | Các alias khác vẫn treo | Kiểm soát toàn bộ quyền truy cập |
| “Hai nơi cùng sở hữu unique_ptr bằng cùng raw pointer sẽ an toàn” | Double deletion | Chỉ chuyển unique ownership đúng cách |
| “shared_ptr không thể leak” | Strong-reference cycle giữ object mãi | Dùng weak_ptr/thiết kế đồ thị ownership |
| “shared_ptr/Arc tự làm đối tượng được sửa an toàn” | Race dữ liệu | Quyền sở hữu và đồng bộ mutation là hai việc |
| “Rust không thể rò rỉ bộ nhớ” | Rc cycle, forget hoặc retention kéo dài | Ownership checker không đảm bảo mọi đối tượng cuối cùng đều được drop |
| “Clone luôn rẻ” | Sao chép object graph lớn | Tính chi phí theo kích thước và quy tắc Clone |
| “Stack/heap quyết định quyền sở hữu” | Nhầm vật lý với semantics | Ownership thuộc hợp đồng, không phải địa chỉ |
| “GC sẽ sớm đóng file/socket” | Cạn handle, dữ liệu flush sai thời điểm | Dùng with/AutoCloseable/RAII/close rõ ràng |
| “Có with là mọi thao tác đều rollback” | Dữ liệu DB bị commit/rollback ngoài ý muốn | Xem hợp đồng context manager của DB |
| “Hàm nhận stream được tự đóng bất kỳ lúc nào” | Caller không thể tiếp tục dùng stream | Borrow không bao gồm quyền thu hồi |
| “Trả iterator từ DB xong có thể trả connection ngay” | Lazy iterator mất nguồn dữ liệu | Giữ lease đến khi duyệt xong hoặc materialize |
| “finally chắc chắn chạy khi kill -9/mất điện” | Bỏ sót recovery | Cleanup nội bộ có giới hạn, cần lease/recovery |
| “Release không bao giờ lỗi” | Che mất lỗi I/O/flush/commit | Xác định cách xử lý lỗi cleanup |
| “Đóng tài nguyên càng sớm càng tốt” | Callback/task còn dùng bị lỗi | Đóng sau lượt mượn hợp lệ cuối cùng |
| “Lock một bước đọc là đủ bảo vệ nghiệp vụ” | Lost update | Bảo vệ toàn bộ bước kiểm tra–ghi |
| “RAII ngăn mọi deadlock” | Hai thread chờ nhau mãi | RAII giúp unlock khi scope thoát; không xử lý deadlock tự động |
| “Lock trong một worker đủ cho DB nhiều worker” | Tranh chấp xuyên tiến trình | Đồng bộ ở nguồn sự thật chia sẻ |
| “Trả connection pool nghĩa là đóng socket thật” | Mất mục tiêu reuse của pool | Pool sở hữu vật lý, caller trả lease |
| “Commit timeout chắc chắn rollback” | Retry gây hiệu ứng lặp | Trạng thái có thể không rõ, cần idempotency/recovery |
| “Task create xong không cần giữ” | Task chạy lạc, exception không ai nhận | Có supervisor/owner theo dõi task |
| “Chỉ cần dùng async thì không có tranh chấp” | Coroutine xen kẽ tại await | Quản lý quyền truy cập và lifetime theo scope |
| “Zero-copy không tốn tài nguyên” | Buffer lớn bị giữ, view stale, race | Tính cả lifetime, cache, I/O và mutation |
| “Read-only view luôn là snapshot” | Kết quả đổi khi owner đổi dữ liệu | Phân biệt live view và bản sao độc lập |
| “Thu hồi đúng nghĩa là độ trễ luôn tốt” | Churn/GC pause/pool contention | Đo cả allocation rate, retention và latency |
| “Đã test đường success là đủ” | Leak khi lỗi, hủy và partial acquire | Test mọi đường thoát có ý nghĩa |

## 20. Bài luyện tập có lời giải định hướng

Các bài tập yêu cầu xác định **owner**, **borrower**, **thời gian sống** và **đường thu hồi**. Với mã native có lỗi, không chạy phần gây undefined behavior; hãy giải thích bằng quy tắc ngôn ngữ.

### Bài 1 — Xác định quyền sở hữu

Một request mượn một connection từ pool, thực hiện truy vấn, rồi trả connection về pool. Hãy phân biệt:

- Ai sở hữu tài nguyên connection vật lý?
- Request có nghĩa vụ gì?
- Sau khi trả connection, request có được giữ cursor lazy và tiếp tục đọc không?

**Hướng giải:** Pool sở hữu/điều phối connection vật lý; request nắm một **lease/lượt mượn** và phải trả theo contract. Request không được tiếp tục dùng cursor cần connection khi lease đã trả. Nếu cần dữ liệu sau đó, duyệt/materialize trước khi trả hoặc thiết kế streaming có scope giữ connection hợp lệ.

### Bài 2 — Rò rỉ bộ nhớ trong C

~~~c
#include <stdlib.h>

void f(void) {
    int *p = malloc(100 * sizeof *p);
    if (p == NULL) return;
    p[0] = 1;
}
~~~

**Yêu cầu:** Lỗi gì xảy ra khi gọi `f()` nhiều lần? Hướng sửa?

**Hướng giải:** Hàm nhận vùng nhớ động rồi không `free(p)` hoặc chuyển ownership; vùng nhớ bị leak theo contract. Nếu dữ liệu chỉ dùng nội bộ, gọi `free(p)` trước khi hàm kết thúc. Nếu cần trả cho caller, phải trả con trỏ owning và công bố caller chịu trách nhiệm `free`.

### Bài 3 — Double free do hai chủ thể hiểu nhầm owner

~~~c
int *p = malloc(sizeof *p);
/* Giả sử p được cấp phát thành công. */
int *q = p;
free(p);
/* Có nên free(q) tiếp không? */
~~~

**Hướng giải:** Không. `p` và `q` trỏ tới cùng một vùng cấp phát; `free(p)` đã kết thúc lifetime vùng ấy. `free(q)` sẽ cố giải phóng lại cùng vùng và là hành vi không hợp lệ. Tạo hai alias **không tạo hai vùng nhớ** và không tự tạo shared ownership được quản lý.

### Bài 4 — Dangling pointer tới biến tự động

~~~c
int *bad(void) {
    int temp = 7;
    return &temp;
}
~~~

**Yêu cầu:** Vì sao không hợp lệ, ngay cả khi caller vừa nhận địa chỉ và thấy byte có vẻ còn?

**Hướng giải:** `temp` có lifetime tự động kết thúc khi hàm trả; trả `&temp` tạo con trỏ treo. Việc byte cũ còn nằm trong vùng stack không tạo quyền truy cập hợp lệ. Cách thay thế: trả **giá trị số nguyên** hoặc cấp phát đúng và chuyển ownership nếu thật sự cần con trỏ tồn tại dài hơn.

### Bài 5 — Mượn đọc mảng C

~~~c
long sum_array(const int *values, size_t n);
~~~

**Yêu cầu:** Chữ ký này tự bảo đảm mảng có đủ `n` phần tử và con trỏ không treo không? Hàm có được `free(values)` không?

**Hướng giải:** Không. `const int *` hạn chế việc sửa dữ liệu qua con trỏ đó, nhưng không tự xác thực độ dài/lifetime. Hàm chỉ nên **mượn đọc** và không free nếu hợp đồng không chuyển quyền. Caller phải cấp vùng hợp lệ trong suốt lượt dùng; hàm vẫn cần xử lý ràng buộc số lượng và nguy cơ tràn tổng.

### Bài 6 — Xử lý partial acquire

Một hàm mở tệp A, sau đó mở tệp B. Mở B thất bại.

**Yêu cầu:** Hàm phải làm gì? Viết mẫu Python ngắn.

**Hướng giải:** A đã được mở thành công phải được đóng, dù B mở lỗi. Có thể dùng:

~~~python
from contextlib import ExitStack

def two_headers(a_path: str, b_path: str):
    with ExitStack() as stack:
        a = stack.enter_context(open(a_path, encoding="utf-8"))
        b = stack.enter_context(open(b_path, encoding="utf-8"))
        return a.readline(), b.readline()
~~~

Nếu B không mở được, stack kết thúc context của A. Cấu trúc quản lý tài nguyên **bao toàn bộ vùng có thể thất bại** sau acquire A.

### Bài 7 — Move `unique_ptr`

~~~cpp
#include <memory>
#include <utility>

auto first = std::make_unique<int>(10);
auto second = std::move(first);
~~~

**Yêu cầu:** Sau đó owner của số nguyên là ai? Có nên dereference `first` không?

**Hướng giải:** `second` sở hữu đối tượng nguyên sau move. `first` ở trạng thái rỗng đối với `unique_ptr` và không được dereference. Khi `second` hết lifetime, nó chịu trách nhiệm delete đối tượng nếu chưa chuyển quyền tiếp.

### Bài 8 — Hai `unique_ptr` từ cùng raw pointer

~~~cpp
int* raw = new int(7);
std::unique_ptr<int> a(raw);
std::unique_ptr<int> b(raw);  // Sai.
~~~

**Yêu cầu:** Vì sao nguy hiểm? Chọn một cách sửa.

**Hướng giải:** Hai `unique_ptr` độc lập cùng tưởng mình là owner, có thể cùng delete một vùng nhớ. Có thể tạo duy nhất một `unique_ptr` bằng `std::make_unique<int>(7)` và **move** nó khi chuyển quyền. Nếu nghiệp vụ thật sự cần nhiều strong owners, dùng `shared_ptr` từ cùng một control block theo cách tạo phù hợp, không tự tạo nhiều control block từ cùng raw pointer.

### Bài 9 — Vòng tham chiếu mạnh

Object A chứa `shared_ptr<B>`, B chứa `shared_ptr<A>`; bên ngoài bỏ các tham chiếu.

**Yêu cầu:** Có chắc A và B được giải phóng theo reference counting không?

**Hướng giải:** Không. Mỗi object còn strong reference từ đối tượng kia, nên số owner mạnh không về 0. Nếu quan hệ “B biết cha A nhưng không sở hữu cha”, dùng `weak_ptr<A>` cho liên kết ngược có thể phá chu trình. Cần xem topology ownership của cả đồ thị, không chỉ đếm biến ngoài.

### Bài 10 — Rust: move hay copy?

~~~rust
fn main() {
    let s = String::from("abc");
    let t = s;
    // println!("{}", s);

    let x: i32 = 3;
    let y = x;
    println!("{} {}", x, y);
}
~~~

**Yêu cầu:** Vì sao `s` không còn dùng được nhưng `x` vẫn dùng được?

**Hướng giải:** `String` không triển khai `Copy` nên ownership được move sang `t`; dùng `s` sau đó bị từ chối khi biên dịch. `i32` là kiểu `Copy` nên `y=x` sao chép giá trị, cả `x` và `y` đều hợp lệ.

### Bài 11 — Rust: mượn và chỉnh sửa

~~~rust
fn main() {
    let mut text = String::from("hello");
    let read_view = &text;

    // text.push('!'); // Nếu read_view còn được dùng sau dòng này.
    println!("{}", read_view);
}
~~~

**Yêu cầu:** Nếu bỏ comment ở dòng `text.push('!')`, tại sao borrow checker từ chối?

**Hướng giải:** Có một immutable borrow `read_view` còn được dùng sau vị trí sửa. Thay đổi qua `text.push` trong khi mượn chỉ đọc đang hoạt động vi phạm quy tắc. Có thể đọc xong trước, rồi sửa khi borrow đã kết thúc theo NLL; hoặc tổ chức lại scopes.

### Bài 12 — Rust: trả tham chiếu tới giá trị cục bộ

~~~rust
// fn wrong() -> &String {
//     let text = String::from("temporary");
//     &text
// }
~~~

**Yêu cầu:** Vì sao không biên dịch? Cách trả an toàn đơn giản?

**Hướng giải:** `text` sẽ bị drop khi hàm kết thúc, nên không thể trả tham chiếu tới nó. Có thể trả ownership bằng `fn make() -> String { String::from("temporary") }`. Nếu muốn trả borrow, tham chiếu phải được gắn tới dữ liệu có owner sống đủ lâu, chẳng hạn tham số mượn có lifetime thích hợp.

### Bài 13 — Python: return trong `with`

~~~python
def read_line(path):
    with open(path, encoding="utf-8") as stream:
        return stream.readline()
~~~

**Yêu cầu:** Tệp có được đóng ở đường trả sớm không? Giá trị trả còn dùng được không?

**Hướng giải:** Context manager của tệp được kết thúc trước khi thực sự trả về; handle đóng trong đường thoát thông thường. Giá trị trả là chuỗi kết quả của `readline()`, không phải một view cần stream còn mở, nên có thể dùng sau đó. Nếu trả chính stream hoặc một iterator lazy phụ thuộc stream, phải xét lại lifetime.

### Bài 14 — Python: nhận stream của caller

~~~python
def read_title(stream):
    return stream.readline().strip()
~~~

**Yêu cầu:** Hàm có nên tự gọi `stream.close()` không?

**Hướng giải:** Mặc định nên mô tả nó **mượn stream** và không đóng, trừ khi hợp đồng nói rõ callee nhận ownership. Caller có thể còn muốn đọc những dòng tiếp theo. Nếu hàm tự mở file từ đường dẫn, hàm lại thường nên sở hữu/đóng file nó tạo.

### Bài 15 — Java: GC và tài nguyên ngoài bộ nhớ

Một dịch vụ Java liên tục mở `BufferedReader`, không đóng tường minh và tin rằng GC sẽ giải phóng sớm.

**Yêu cầu:** Thiết kế có an toàn cho dịch vụ dài ngày không? Đề xuất cơ chế ngôn ngữ.

**Hướng giải:** Không nên dựa vào thời điểm GC để close file descriptors. Dùng `try-with-resources` cho đối tượng `AutoCloseable`. Thu gom bộ nhớ của object và thu hồi handle OS là hai vòng đời có trách nhiệm khác nhau.

### Bài 16 — Lock đúng phạm vi

Hai luồng cùng trừ tồn kho 1 đơn vị. Mỗi luồng khóa bước đọc, thả lock, rồi khóa bước ghi.

**Yêu cầu:** Có thể xảy ra lost update không? Cần sửa như thế nào?

**Hướng giải:** Có. Giá trị đã đọc có thể cũ khi ghi; hai luồng cùng thấy đủ hàng rồi đều xác nhận. Cần giữ **cùng lock** quanh bước đọc–kiểm tra–ghi và mọi người truy cập dữ liệu phải tuân thủ; nếu nguồn chung là DB nhiều tiến trình, cần transaction/atomic update ở DB.

### Bài 17 — Lazy cursor và connection pool

~~~python
def rows(pool):
    connection = pool.acquire()
    try:
        return connection.query_lazy("SELECT * FROM items")
    finally:
        pool.release(connection)
~~~

**Yêu cầu:** Vấn đề ownership/lifetime nằm ở đâu?

**Hướng giải:** Nếu `query_lazy` trả một iterator cần connection còn mở khi caller duyệt, function đã trả connection về pool **quá sớm**. Có thể dùng một context manager/generator quản lý connection suốt quá trình duyệt, hoặc materialize kết quả trước khi release (đánh đổi bộ nhớ). Contract của `query_lazy` quyết định lựa chọn.

### Bài 18 — Commit timeout

Ứng dụng gửi COMMIT rồi kết nối đứt. Nó muốn retry tạo cùng đơn với mã mới.

**Yêu cầu:** Có thể gây lỗi gì? Phương án thiết kế?

**Hướng giải:** DB có thể đã commit dù ứng dụng chưa nhận phản hồi; retry với ID mới có thể tạo hai đơn hoặc trừ kho hai lần. Cần ID/idempotency key bền, constraint độc nhất, cơ chế đọc lại/reconciliation và retry theo trạng thái, không suy timeout nghĩa là rollback.

### Bài 19 — Task nền còn dùng resource

~~~python
async def start_job(client):
    asyncio.create_task(send_report(client))
    return "started"
~~~

Caller đóng `client` ngay sau khi `start_job` trả.

**Yêu cầu:** Rủi ro gì? Ai nên quản lý?

**Hướng giải:** Task có thể còn chạy khi client bị đóng, gây lỗi tài nguyên hết lifetime. Task cần được gắn với một **owner/supervisor/TaskGroup** giữ client hợp lệ, theo dõi kết quả, thu nhận exception và có chính sách hủy/shutdown. Nếu chỉ cần chờ gửi xong, có thể await trực tiếp trước khi đóng.

### Bài 20 — Buffer view và bản sao độc lập

~~~python
data = bytearray(b"ABCDE")
view = memoryview(data)[1:4]
copy = bytes(view)

data[2] = ord("x")
print(bytes(view), copy)
~~~

**Yêu cầu:** Dự đoán đầu ra và giải thích ownership.

**Hướng giải:** In `b'BxD' b'BCD'`. `view` mượn quyền truy cập tới buffer ban đầu; sửa `data[2]` làm thay đổi byte giữa phần view. `copy = bytes(view)` tạo dữ liệu bytes độc lập, bất biến; nó không đổi khi buffer gốc thay đổi. Lựa chọn view tránh sao chép nội dung nhưng ràng buộc thời gian sống của buffer và không ngăn mọi race mutation.

### Bài 21 — Phân tích chi phí

Có một buffer dài \(B\) byte. Hai hàm đều xử lý toàn bộ buffer một lượt; hàm A tạo một bản sao trước, hàm B chỉ dùng view mượn hợp lệ.

**Yêu cầu:** Bậc tổng thời gian của mỗi hàm trong mô hình byte hằng số? Bộ nhớ phụ?

**Hướng giải:** Cả hai thường có tổng thời gian \(\Theta(B)\) vì **đều phải xử lý \(B\) byte**. A có thêm \(\Theta(B)\) công việc sao chép và \(\Theta(B)\) bộ nhớ phụ cho bản sao; B có thể chỉ cần \(O(1)\) dữ liệu quản lý view phụ, chưa tính thuật toán xử lý và runtime. Đổi lại, B yêu cầu owner giữ buffer hợp lệ và cần đồng bộ nếu có mutation xung đột.

### Bài 22 — Thiết kế API với ownership tường minh

Một thư viện xử lý ảnh cần:

- Mở tệp ảnh.
- Đọc metadata mà không sửa tệp.
- Trả vùng pixel lớn cho thuật toán khác.
- Ghi ảnh ra tệp mới.
- Dọn mọi tài nguyên ngay cả khi ghi thất bại.

**Yêu cầu:** Xác định owner/borrower và một sơ đồ vòng đời.

**Hướng giải:** Có thể thiết kế một `ImageReader` sở hữu file handle và đóng qua RAII/context manager; phương thức `metadata()` chỉ đọc trong scope; buffer pixel có thể được **trả ownership độc lập** nếu thuật toán khác cần giữ sau khi reader đóng, hoặc **trả view mượn** với giới hạn lifetime rõ. `ImageWriter` sở hữu handle của tệp đầu ra, xử lý flush/close và trạng thái thất bại, có thể cần ghi tệp tạm rồi đổi tên nguyên tử theo khả năng hệ tệp nếu muốn tránh kết quả dở dang. Nếu writer thất bại, mọi handle đã mở phải được thu hồi theo cơ chế scope. Cần làm rõ ai giải phóng pixel buffer và liệu có thể dùng sau khi reader kết thúc.

## 21. Tổng kết và checklist

Có thể tóm tắt **sở hữu–mượn–thu hồi** bằng năm câu hỏi:

1. **Resource là gì?** Vùng nhớ, tệp, socket, lock, transaction, lease, buffer hay task?
2. **Ai sở hữu?** Ai chịu trách nhiệm kết thúc và có được chuyển ownership không?
3. **Ai mượn?** Được đọc, sửa, giữ lâu hay gửi sang luồng/tác vụ khác?
4. **Còn hợp lệ đến khi nào?** Scope, lifetime, close, commit, resize hoặc shutdown?
5. **Thu hồi ra sao trong mọi đường thoát?** Success, error, exception, cancellation, timeout, partial acquire, process crash?

### 21.1. Checklist về ownership và lifetime

- [ ] Tài nguyên có **owner duy nhất hoặc shared ownership được quản lý** rõ ràng?
- [ ] Hợp đồng phân biệt **take/consume**, **borrow read**, **borrow mutable** và **return ownership**?
- [ ] Borrower có tránh tự release tài nguyên của owner?
- [ ] Khi chuyển ownership, owner cũ có ngừng dùng/thu hồi quyền đã chuyển?
- [ ] Các con trỏ/view/iterator có còn hợp lệ theo lifetime và điều kiện invalidation?
- [ ] Đã phân biệt **scope tên**, **lifetime đối tượng**, **stack/heap**?
- [ ] Có tránh use-after-free, double free, mismatched allocator và dangling reference?
- [ ] Với shared ownership, có xét chu trình strong reference và đường weak reference phù hợp?
- [ ] Có phân biệt quyền sở hữu với quyền sửa/truy cập đồng thời?

### 21.2. Checklist về cleanup và lỗi

- [ ] Với từng acquire thành công, có đường release hoặc chuyển ownership hợp lệ?
- [ ] Nếu acquire nhiều tài nguyên, có cleanup **theo thứ tự phụ thuộc hợp lý**?
- [ ] Những đường `return` sớm, exception và lỗi từng bước đều được xét?
- [ ] Lỗi của `close`/`commit`/`release` có cách báo rõ, không che hoặc mất lỗi quan trọng?
- [ ] Không dựa vào GC/`__del__` để thu hồi đúng lúc tài nguyên bên ngoài?
- [ ] Có sử dụng RAII/`with`/`try-with-resources`/`defer` theo contract của ngôn ngữ?
- [ ] Có biết shutdown cưỡng bức không đảm bảo cleanup nội bộ?
- [ ] Với resource phân tán, có timeout/lease/recovery/idempotency khi cần?

### 21.3. Checklist về đồng thời và hệ thống

- [ ] Lock bảo vệ toàn bộ **bất biến đọc–kiểm tra–ghi**, không chỉ từng câu lệnh?
- [ ] Có thứ tự lấy nhiều khóa, tránh deadlock hoặc callback bất ngờ trong critical section?
- [ ] Khóa có đúng **phạm vi chủ thể dùng chung** (luồng, tiến trình, DB)?
- [ ] Connection từ pool được **trả lease**, không bị đóng tùy tiện như owner vật lý?
- [ ] Transaction có commit/rollback theo hợp đồng, có xử lý kết quả commit không rõ?
- [ ] Iterator/cursor/task còn dùng tài nguyên có được kết thúc trước khi release?
- [ ] Async cancellation có đường cleanup, timeout và supervisor phù hợp?
- [ ] Buffer/view zero-copy có tuân thủ lifetime, mutation và resize?
- [ ] Có đo số handle, connection, memory retention và thời gian chờ thay vì chỉ đo heap?

### 21.4. Checklist về kiểm thử

- [ ] Đã test cả đường thành công, acquire lỗi, xử lý lỗi và cleanup lỗi?
- [ ] Có test **không dùng sau close** và **không release khi chỉ mượn**?
- [ ] Có kiểm tra số lượt acquire/release trong các đường có thể kiểm soát?
- [ ] Có test đường cancel/retry/timeout ở tầng hệ thống phù hợp?
- [ ] Có kiểm tra bất biến transaction khi hai yêu cầu đồng thời?
- [ ] Các công cụ sanitizer/static analysis/profiler có được dùng đúng phạm vi, không thay lập luận?
- [ ] Có xem xét chi phí copy, borrow, shared ownership, GC, pool và lock trên workload thật?

### 21.5. Sáu điều cần nhớ

1. **Ownership trả lời ai chịu trách nhiệm**, không phải chỉ con trỏ đang ở đâu.
2. **Borrowing trả lời ai được dùng tạm thời**, không tự cấp quyền giải phóng.
3. **Lifetime quyết định truy cập có hợp lệ**, không phải byte cũ còn tồn tại.
4. **Cleanup phải đi theo mọi đường thoát được hỗ trợ**, kể cả lỗi và hủy; nhưng không thể chỉ dựa vào cleanup nội bộ khi tiến trình có thể biến mất.
5. **Quản lý bộ nhớ khác quản lý tài nguyên bên ngoài**: GC không thay thế close, RAII không tự giải quyết deadlock, DI không tự tạo transaction.
6. **Tính đúng và hiệu năng cùng liên quan ownership**: copy giúp độc lập nhưng tốn tài nguyên; borrow tránh copy nhưng cần lifetime rõ; shared ownership dễ phối hợp hơn nhưng có chi phí và vòng tham chiếu.

**Kết luận:** Thiết kế vòng đời tài nguyên đúng giúp chương trình tránh rò rỉ, dùng sau giải phóng và những lỗi khó tái hiện khi có ngoại lệ hoặc đồng thời. Với mỗi đối tượng, con trỏ, handle, connection hay tác vụ, cần xác định **chủ sở hữu, người mượn, quyền truy cập, thời gian hợp lệ và trách nhiệm thu hồi**. Khi những ranh giới ấy được diễn đạt rõ bằng hợp đồng và cơ chế của ngôn ngữ, chúng trở thành một phần có thể suy luận, kiểm thử và duy trì của chương trình — từ một hàm nhỏ, bộ nhớ trong tiến trình, tới hệ điều hành, mạng và cơ sở dữ liệu.
