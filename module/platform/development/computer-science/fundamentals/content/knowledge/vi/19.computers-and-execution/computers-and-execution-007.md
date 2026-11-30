# Từ mã nguồn qua biên dịch, liên kết, nạp đến chạy chương trình

Khi viết `printf("Xin chào\n");` rồi nhấn nút **Run**, chúng ta nhìn thấy vài dòng chữ xuất hiện và dễ nghĩ máy tính đã «hiểu mã C». Thực tế, mã nguồn do con người viết phải trải qua nhiều bước trước khi CPU thực hiện các chỉ thị máy. Trình biên dịch kiểm tra và chuyển đổi chương trình, trình liên kết ghép các thành phần, hệ điều hành cùng bộ nạp thiết lập tiến trình, thư viện runtime khởi tạo môi trường, và cuối cùng CPU thực hiện lệnh trong sự phối hợp với bộ nhớ, hệ điều hành và các thiết bị I/O.

Không phải mọi ngôn ngữ đều đi theo **cùng một đường duy nhất**. Một chương trình Java thường đi qua bytecode và JVM; Python trên CPython biên dịch mã nguồn thành bytecode nội bộ rồi thực thi trong runtime; JavaScript có thể được engine tối ưu bằng nhiều kỹ thuật. Tuy nhiên, các khái niệm **dịch mã, giải quyết phụ thuộc, nạp vào bộ nhớ và thực thi** vẫn giúp ta lý giải hệ thống.

Trong chương **Máy tính và thực thi** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**, bài học này liên kết cách biểu diễn thông tin thành bit, thuật toán, hàm, bộ nhớ, hệ điều hành, mạng và cơ sở dữ liệu với quá trình một chương trình thực sự chạy. Ví dụ trung tâm là chương trình C trên hệ thống kiểu Unix với bộ công cụ C thông dụng; những chi tiết nền tảng khác được đánh dấu rõ để không nhầm quy trình minh họa với chuẩn bắt buộc của mọi máy.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ được chuỗi **mã nguồn → tiền xử lý → biên dịch → hợp dịch → tệp đối tượng → liên kết → tệp thực thi → nạp → chạy**.
2. Phân biệt **tệp nguồn**, **bản dịch (*translation unit*)**, **mã hợp dịch**, **tệp đối tượng**, **thư viện**, **tệp thực thi** và **tiến trình**.
3. Giải thích vai trò của **symbol**, **định nghĩa và tham chiếu**, **relocation**, liên kết tĩnh và liên kết động.
4. Hiểu sự khác biệt giữa **định dạng tệp thực thi**, **mã máy/ISA**, **ABI**, **OS** và runtime.
5. Mô tả cách OS/bộ nạp tạo **không gian địa chỉ ảo**, ánh xạ các segment và chuyển điều khiển đến điểm vào chương trình.
6. Giải thích vì sao `main` thường **không phải chỉ thị đầu tiên** của cả tiến trình và chức năng của mã khởi động runtime.
7. Liên kết vòng **fetch–decode–execute** của CPU với lời gọi hàm, truy cập bộ nhớ, system call và I/O.
8. Nhận diện lỗi ở từng giai đoạn: **syntax/type error, undefined reference, lỗi nạp thư viện, lỗi thời gian chạy**, cùng cách chẩn đoán.
9. So sánh đường thực thi của **C/C++, Python, Java và JavaScript** mà không áp dụng một mô hình cứng cho tất cả.
10. Nắm nguyên tắc kiểm thử, xây dựng tái lập, tương thích nền tảng, bảo mật và phân tích hiệu năng trong một quy trình phát triển.

## 1. Bức tranh lớn: từ văn bản sang hoạt động của CPU

Một đường đi điển hình đối với **chương trình C biên dịch sang native executable**:

```mermaid
flowchart TD
    A["Mã nguồn .c + header .h"] --> B["Tiền xử lý: include, macro, điều kiện dịch"]
    B --> C["Biên dịch: phân tích, kiểm tra, tối ưu, sinh assembly"]
    C --> D["Hợp dịch: assembly → object .o"]
    D --> E["Liên kết: ghép object, giải quyết symbol/relocation"]
    L["Thư viện và mã khởi động phù hợp"] --> E
    E --> F["Tệp thực thi / artifact"]
    F --> G["OS + loader: lập không gian địa chỉ, ánh xạ segment"]
    G --> H["Runtime startup → main"]
    H --> I["CPU chạy chỉ thị, gọi OS khi cần I/O"]
```

Những công cụ như `cc`, `gcc`, `clang` hoặc IDE thường đóng vai **driver**: gọi nhiều công đoạn phía sau bằng một lệnh. Vì vậy một thao tác «Compile & Run» có thể đã tiền xử lý, biên dịch, hợp dịch, liên kết và khởi chạy mà không hiển thị từng bước.

### 1.1. Bảng đầu vào, đầu ra và trách nhiệm

| Giai đoạn | Đầu vào điển hình | Đầu ra điển hình | Câu hỏi được giải quyết |
| --- | --- | --- | --- |
| Tiền xử lý | `.c` và `.h` | Mã nguồn sau mở rộng | Những dòng/macro nào thực sự tham gia bản dịch? |
| Biên dịch | Bản dịch sau tiền xử lý | Assembly hoặc dạng mã trung gian | Cú pháp, kiểu và ngữ nghĩa được kiểm tra/chuyển đổi ra sao? |
| Hợp dịch | Assembly | Object `.o` / `.obj` | Mã máy và thông tin symbol/relocation được biểu diễn thế nào? |
| Liên kết | Nhiều object, thư viện, mã startup | Executable hoặc shared library | Lời gọi tới mã ở đơn vị khác nối vào đâu? |
| Nạp | Executable, phụ thuộc runtime | Không gian địa chỉ của tiến trình | Những vùng mã/dữ liệu nào được ánh xạ, bắt đầu ở đâu? |
| Thực thi | Trạng thái CPU, bộ nhớ, môi trường | Kết quả, hiệu ứng I/O, trạng thái kết thúc | Những chỉ thị được thực hiện và tác động gì? |

Các tên đuôi tệp, bước nội bộ và việc tạo file trung gian **không được chuẩn ngôn ngữ C ấn định**. Bộ công cụ có thể gộp nhiều bước, giữ mã trung gian trong bộ nhớ hoặc sinh mã máy trực tiếp. Bảng phản ánh một pipeline **giải thích** phổ biến, không phải yêu cầu mọi compiler phải tạo tệp `.s`.

### 1.2. Các đối tượng dễ nhầm

**Mã nguồn** là dữ liệu cho công cụ dịch. **Tệp thực thi** là một artifact có cấu trúc, thường chứa mã máy và metadata. **Tiến trình** là một lần thực hiện đang có trạng thái, tài nguyên và không gian địa chỉ theo OS. Một executable có thể khởi chạy **nhiều tiến trình khác nhau**; xóa executable không đồng nghĩa xóa ngay mọi tiến trình đã chạy nó.

## 2. Ví dụ xuyên suốt: một chương trình C tính tiến độ học tập

Ta tách phép tính tỷ lệ hoàn thành khỏi phần in kết quả. Giả sử ứng dụng có ba **tệp mã được mô tả trong bài**; đây chỉ là ví dụ, không phải yêu cầu tạo các tệp bổ sung trong workspace.

### 2.1. Khai báo giao diện — `progress.h`

```c
#ifndef PROGRESS_H
#define PROGRESS_H

/* Trả 1 nếu dữ liệu hợp lệ, ghi tỷ lệ [0,1] vào *out.
   Trả 0 nếu total == 0, completed > total hoặc out == NULL. */
int completion_ratio(unsigned completed, unsigned total, double *out);

#endif
```

Một **header** giúp các file nguồn thống nhất khai báo kiểu và tên hàm. Cặp `#ifndef` và `#define` là **include guard**, giúp tránh một số lỗi khi header bị chèn nhiều lần trong một translation unit.

### 2.2. Định nghĩa hàm — `progress.c`

```c
#include "progress.h"

int completion_ratio(unsigned completed, unsigned total, double *out) {
    if (out == 0 || total == 0 || completed > total) {
        return 0;
    }

    *out = (double)completed / (double)total;
    return 1;
}
```

Hàm này không biết HTTP, database hoặc cách hiển thị. Nó hiện thực một hợp đồng toán học nhỏ: nếu `0 ≤ completed ≤ total` và `total > 0`, kết quả thuộc đoạn `[0,1]`. Phép ép kiểu tránh phép chia nguyên bị cắt phần thập phân.

### 2.3. Điểm gọi trong ứng dụng — `main.c`

```c
#include <stdio.h>
#include "progress.h"

int main(void) {
    double ratio = 0.0;

    if (!completion_ratio(3u, 4u, &ratio)) {
        fputs("Invalid progress\n", stderr);
        return 1;
    }

    printf("Progress: %.1f%%\n", ratio * 100.0);
    return 0;
}
```

Kết quả mong đợi trên một môi trường C thông thường:

```text
Progress: 75.0%
```

Chương trình có một phần **logic thuần gần với nghiệp vụ** ở `progress.c`, một phần **I/O** ở `main.c` và một **hợp đồng chung** ở `progress.h`. Việc đặt phần định nghĩa trong một file khác sẽ giúp thấy rõ vai trò của **linker**.

### 2.4. Lệnh build minh họa trên Unix-like với công cụ C tương thích

```bash
# Mỗi dòng ở dưới minh họa một bước; không cần chạy khi đọc bài.
cc -std=c11 -Wall -Wextra -Wpedantic -O0 -g -c progress.c -o progress.o
cc -std=c11 -Wall -Wextra -Wpedantic -O0 -g -c main.c -o main.o
cc main.o progress.o -o progress
./progress
```

Hai lệnh có `-c` tạo object **chưa phải executable độc lập**. Lệnh thứ ba ghép chúng thành chương trình và thường tự chọn các thành phần startup, thư viện cần thiết theo môi trường. `./progress` là bước **chạy**, không phải bước biên dịch.

Trên Windows, tên object/executable và cách gọi lệnh có thể khác, ví dụ `.obj` và `.exe`; không nên chép nguyên lệnh Unix rồi mặc định sẽ chạy ở mọi máy.

## 3. Tiền xử lý: `#include`, macro và biên dịch có điều kiện

Đối với pipeline C thông dụng, **preprocessor** xử lý các chỉ thị bắt đầu bằng `#` trước khi compiler phân tích cú pháp C hoàn chỉnh.

Những chỉ thị quen thuộc:

- `#include`: đưa nội dung header vào bản dịch theo quy tắc tìm kiếm header.
- `#define`: khai báo macro và hằng macro.
- `#if`, `#ifdef`, `#ifndef`, `#else`, `#endif`: chọn phần mã tham gia dịch.
- `#error`: phát thông báo lỗi có chủ đích khi cấu hình không phù hợp.

### 3.1. `#include` không phải liên kết mã máy

```c
#include <stdio.h>
#include "progress.h"
```

Header `stdio.h` chủ yếu cung cấp những khai báo liên quan I/O; nó không tự **chép toàn bộ hiện thực của `printf`** vào chương trình. Việc tìm và nối tới hiện thực hàm thư viện thuộc các bước khác của công cụ dịch, linker, loader và runtime theo môi trường.

Tương tự, `#include "progress.h"` giúp compiler biết chữ ký `completion_ratio`; bản thân nó không đưa **thân hàm trong `progress.c`** vào `main.c`. Muốn tạo executable dùng hàm đó, ta còn phải biên dịch/ghép định nghĩa tương ứng.

### 3.2. Macro là biến đổi văn bản/token theo quy tắc tiền xử lý

```c
#define COURSE_LIMIT 100

int is_valid_score(int score) {
    return score >= 0 && score <= COURSE_LIMIT;
}
```

Macro có thể làm mã ngắn hơn hoặc chọn phiên bản xây dựng, nhưng **không có đầy đủ ngữ nghĩa hàm thông thường**. Một macro có tham số có thể đánh giá biểu thức đối số nhiều lần nếu viết không cẩn thận; vì vậy khi phù hợp, một hàm hoặc `const`/`enum` có thể rõ ràng và an toàn hơn.

### 3.3. Biên dịch có điều kiện

```c
#ifdef ENABLE_VERBOSE_LOG
    puts("Progress calculation started");
#endif
```

Đoạn bên trong có thể có hoặc không trong bản dịch tùy cấu hình macro. Điều này khác với câu lệnh `if` của C, vốn tồn tại trong chương trình ở mức ngữ nghĩa và được đánh giá theo điều kiện khi thực thi, dù compiler vẫn có thể tối ưu bỏ nhánh nếu biết kết quả.

### 3.4. Quan sát bản tiền xử lý

Lệnh minh họa với compiler hỗ trợ cờ tương ứng:

```bash
cc -E main.c -o main.i
```

Tệp `main.i` có thể dài vì chứa khai báo từ các header và chỉ thị đánh dấu vị trí nguồn. Nó là **đầu ra trung gian**, không phải một executable. Không nên mở rộng mọi include bằng tay trong dự án thật chỉ để chạy chương trình.

## 4. Biên dịch: từ cấu trúc ngôn ngữ đến lệnh mục tiêu

Compiler thực hiện nhiều công việc hơn việc thay từng từ khóa bằng một chỉ thị CPU. Một pipeline khái niệm:

```mermaid
flowchart LR
    A["Tokens sau tiền xử lý"] --> B["Phân tích cú pháp"]
    B --> C["Cây cú pháp / biểu diễn nội bộ"]
    C --> D["Phân tích ngữ nghĩa, kiểu, tên"]
    D --> E["Biểu diễn trung gian IR"]
    E --> F["Tối ưu hóa hợp lệ"]
    F --> G["Sinh mã mục tiêu / assembly"]
```

Các compiler thực có thể sắp xếp, lặp lại hoặc kết hợp công đoạn khác đi. Đặc biệt, compiler có thể tạo object mà không cần ghi một file assembly trung gian.

### 4.1. Phân tích cú pháp và ngữ nghĩa

Ví dụ lỗi cú pháp:

```c
/* Ví dụ SAI — chỉ dùng để phân tích lỗi:
int main(void) {
    return 0
}
*/
```

Thiếu dấu chấm phẩy làm mã không hợp lệ theo cú pháp C, nên compiler có thể chặn từ giai đoạn dịch.

Ví dụ lỗi liên quan kiểu:

```c
/* Ví dụ SAI:
int number = "hello";
*/
```

Đây là phép gán không tương thích về kiểu trong ngữ cảnh thông thường; compiler phải chẩn đoán vi phạm ràng buộc phù hợp với chuẩn, mặc dù việc có tiếp tục biên dịch sau cảnh báo/lỗi hay không phụ thuộc công cụ và chế độ.

### 4.2. Compiler chưa cần biết hiện thực của mọi hàm

Trong `main.c`, header khai báo:

```c
int completion_ratio(unsigned completed, unsigned total, double *out);
```

Compiler có thể kiểm tra số lượng và kiểu đối số khi gọi hàm mà **chưa thấy thân hàm**. Nó sinh thông tin **tham chiếu tới symbol** để linker xử lý sau.

Vì vậy, mã C có thể **biên dịch từng file thành công** nhưng **liên kết thất bại** nếu không có định nghĩa thích hợp ở nơi khác.

### 4.3. Tối ưu hóa không tự sửa thuật toán

Compiler có thể rút gọn phép tính, loại mã chết, nội tuyến hàm hoặc sử dụng lệnh CPU hiệu quả hơn trong giới hạn các quy tắc ngôn ngữ và chế độ đã chọn.

Nhưng nếu thuật toán dùng tìm kiếm tuyến tính trong một vòng lặp lồng nhau và có độ phức tạp `O(n^2)`, tăng mức tối ưu không bảo đảm biến nó thành thuật toán `O(n)`. Hiệu năng phụ thuộc cả **cách chọn cấu trúc dữ liệu** và **mã máy được sinh**.

### 4.4. Xem assembly minh họa

```bash
cc -std=c11 -O0 -S progress.c -o progress.s
```

Nội dung `progress.s` phụ thuộc **kiến trúc CPU, ABI, phiên bản compiler, hệ điều hành và cờ tối ưu**. Không nên học một đoạn assembly duy nhất rồi kết luận đó là bản dịch bắt buộc của mã C.

## 5. Hợp dịch: từ assembly đến tệp đối tượng

**Assembler** chuyển dạng hợp dịch thành mã máy và các cấu trúc thông tin cần thiết của tệp đối tượng (*object file*).

Lệnh minh họa:

```bash
cc -c progress.s -o progress.o
```

Trong một pipeline được công cụ hỗ trợ, `progress.o` có thể chứa:

| Thành phần | Ý nghĩa |
| --- | --- |
| `.text` | Mã chỉ thị đã dịch (theo định dạng mục tiêu) |
| `.rodata` | Dữ liệu hằng hoặc chỉ đọc, tùy cách tổ chức của toolchain |
| `.data` | Dữ liệu tĩnh/toàn cục được khởi tạo theo bố trí của định dạng |
| `.bss` | Dữ liệu tĩnh/toàn cục zero-initialized hoặc chưa khởi tạo tường minh theo quy ước phù hợp |
| Symbol table | Tên được định nghĩa hoặc còn tham chiếu để linker xem xét |
| Relocation entries | Vị trí cần điều chỉnh khi biết bố trí và địa chỉ cuối |
| Debug information | Thông tin hỗ trợ debugger khi được yêu cầu, không bắt buộc |

Tên section ở bảng là **quy ước phổ biến của ELF/toolchain**, không phải cấu trúc bắt buộc của mọi object trên PE/COFF hoặc Mach-O. Compiler có thể đặt hằng và biến vào những section khác tùy mục tiêu.

### 5.1. Object file chưa được nạp chạy như một chương trình hoàn chỉnh

Object `progress.o` chứa định nghĩa `completion_ratio` nhưng không nhất thiết có chương trình startup và điểm vào của tiến trình. Nó cũng có thể chứa các tham chiếu chưa giải quyết. **Không chạy `./progress.o` như chạy `./progress`.**

### 5.2. Vấn đề địa chỉ chưa biết

Trong quá trình dịch riêng `main.c`, compiler/assembler thường chưa biết hàm `completion_ratio` sẽ nằm chính xác ở đâu trong artifact cuối. Nó sinh một tham chiếu với thông tin để linker **gắn địa chỉ hoặc cập nhật cách truy cập** ở giai đoạn tiếp theo.

Đây là vai trò quan trọng của **relocation**, được phân tích sau.

## 6. Translation unit và biên dịch độc lập

Trong C, sau tiền xử lý, mỗi nguồn đầu vào tạo một **translation unit** theo quy tắc ngôn ngữ. Hai tệp `main.c` và `progress.c` thường được dịch **độc lập** thành hai object.

```text
main.c + progress.h    ──> main.o
progress.c + progress.h ─> progress.o

main.o + progress.o + runtime objects/libraries ──> progress
```

### 6.1. Vì sao dùng header?

Header mô tả hợp đồng **cùng một kiểu hàm** cho cả nơi gọi lẫn nơi định nghĩa. Nếu nơi gọi tưởng hàm nhận hai số `double` nhưng hiện thực nhận ba tham số theo cách khác, chương trình có thể không dịch đúng, không liên kết tương thích hoặc gây lỗi khi thực thi tùy trường hợp.

**Khai báo nhất quán và compiler kiểm tra kiểu ở ranh giới nguồn** giúp giảm rủi ro ABI, nhưng trong C vẫn phải quản lý phần khai báo không được kiểm tra xuyên toàn bộ các ngôn ngữ hoặc thư viện native.

### 6.2. Không `#include` một file `.c` chỉ để tránh linker

`#include "progress.c"` về mặt tiền xử lý có thể chèn nguyên mã nguồn vào một translation unit. Tuy đôi khi dùng trong những mô hình đặc biệt có chủ ý, nó **không phải cách tổ chức mặc định tốt** cho dự án chia thành nhiều module: dễ sinh định nghĩa trùng khi file đó cũng được dịch riêng, che giấu ranh giới build và làm khó duy trì.

### 6.3. Biên dịch độc lập giúp build tăng dần

Nếu chỉ sửa `progress.c`, một hệ thống build được cấu hình đúng có thể chỉ cần dịch lại object tương ứng rồi liên kết lại. Nếu sửa `progress.h`, cả hai translation unit cùng dùng header có thể phải được dịch lại để phản ánh hợp đồng mới.

Đây là một lý do thực tế cần **hệ thống theo dõi phụ thuộc nguồn**: build tăng dần chỉ đáng tin nếu nó biết file nào phụ thuộc header nào.

## 7. Symbol: tên nào được định nghĩa, tên nào còn đang chờ?

**Symbol** trong linking đại diện cho các thực thể như hàm hoặc đối tượng có thể cần được tham chiếu giữa những thành phần đã dịch.

Trong ví dụ:

- `progress.o` có thể cung cấp **định nghĩa symbol** `completion_ratio`.
- `main.o` có thể chứa **tham chiếu chưa giải quyết** tới `completion_ratio`.
- `printf`/`fputs` thường được cung cấp thông qua thành phần thư viện runtime C thích hợp.

### 7.1. Định nghĩa và khai báo không giống nhau

```c
/* Khai báo: mô tả hàm tồn tại. */
int compute(int x);

/* Định nghĩa: cung cấp thân hàm. */
int compute(int x) {
    return x * 2;
}
```

Một khai báo có thể xuất hiện ở nhiều nơi theo quy tắc của ngôn ngữ. Với một hàm có **external linkage**, việc có các định nghĩa không tương thích hoặc thừa trong các translation unit có thể gây lỗi liên kết hay vi phạm quy tắc của chương trình.

### 7.2. Undefined reference là lỗi liên kết điển hình

Nếu biên dịch thành công `main.o` nhưng bỏ `progress.o` khỏi lệnh liên kết:

```bash
cc main.o -o progress
```

Linker thường báo một lỗi dạng:

```text
undefined reference to 'completion_ratio'
```

Thông điệp thực tế tùy nền tảng/toolchain. Nó cho biết một symbol cần để tạo artifact đã không tìm được định nghĩa hợp lệ trong các object/thư viện được liên kết, **không phải** bản thân cú pháp ở `main.c` chắc chắn sai.

### 7.3. Multiple definition

Nếu hai object cùng cung cấp định nghĩa mạnh không được phép của cùng một symbol external, linker có thể báo **multiple definition/duplicate symbol**. Một lỗi thường gặp là đặt **định nghĩa biến global** trực tiếp trong header rồi include vào nhiều file C, thay vì dùng khai báo `extern` trong header và một định nghĩa duy nhất ở một tệp nguồn.

```c
/* global.h — chỉ là khai báo. */
extern unsigned total_lessons;

/* global.c — một nơi định nghĩa. */
unsigned total_lessons = 0;
```

Cơ chế symbol có nhiều chi tiết như local/global, strong/weak, visibility và quy tắc riêng theo định dạng tệp. Với người mới học, điều thiết yếu là **phân biệt nơi định nghĩa với nơi tham chiếu**.

## 8. Relocation: khi địa chỉ cuối chưa biết ở bước dịch

Giả sử `main.o` có một lệnh gọi `completion_ratio` nhưng vị trí cuối của hàm trong executable chưa được xác định. Assembler có thể ghi một **relocation entry** nói rằng «trường lệnh hoặc dữ liệu tại vị trí này phải được điều chỉnh khi xác định vị trí symbol».

Linker đặt các đoạn mã/dữ liệu và áp dụng những relocation tương ứng.

```mermaid
flowchart LR
    A["main.o: tham chiếu completion_ratio"] --> C["Linker: xây bảng symbol, bố trí output"]
    B["progress.o: định nghĩa completion_ratio"] --> C
    C --> D["Áp relocation / tạo metadata động khi cần"]
    D --> E["Executable hoặc shared object"]
```

### 8.1. Địa chỉ có thể tương đối, tuyệt đối hoặc qua bảng gián tiếp

Tùy **ISA, kiểu lệnh, ABI và định dạng object**, cách giải quyết tham chiếu có thể là:

- Giá trị địa chỉ tuyệt đối.
- Khoảng lệch tương đối theo program counter.
- Tham chiếu qua bảng địa chỉ hoặc cơ chế gián tiếp.
- Relocation để **dynamic loader** xử lý ở thời điểm nạp hoặc trong lúc chạy.

Vì vậy không nên mô tả rằng «linker thay mọi tên hàm bằng một địa chỉ tuyệt đối cố định»; với **PIE, shared library và ASLR**, nhiều địa chỉ thực tế chỉ có ý nghĩa khi tiến trình đang được nạp.

### 8.2. Tên symbol không nhất thiết còn nguyên trong executable cuối

Artifact có thể được **strip**, tối ưu hoặc sắp xếp lại; thông tin symbol phục vụ debugger cũng khác bảng symbol cần thiết cho dynamic linking. Một trình biên dịch có thể nội tuyến hàm khiến không còn lời gọi máy riêng tương ứng với một lời gọi hàm ở mã nguồn.

Tuy nhiên, về **ngữ nghĩa chương trình**, lời gọi vẫn phải tạo hiệu ứng tương đương trong phạm vi compiler được phép tối ưu.

## 9. Linker: ghép các thành phần thành sản phẩm

**Linker** nhận object và những thư viện liên quan để tạo **executable**, **shared library** hoặc sản phẩm liên kết khác. Các công việc thường có:

1. Xác định các symbol được định nghĩa và còn tham chiếu.
2. Chọn những thành phần thư viện cần thiết theo quy tắc liên kết.
3. Bố trí các section/segment của output.
4. Áp hoặc tạo metadata **relocation**.
5. Tạo các bảng động, thông tin entry point hoặc metadata định dạng file cần thiết.
6. Chẩn đoán symbol thiếu, định nghĩa trùng và nhiều lỗi tương thích.

### 9.1. Object và thư viện tĩnh

Một **static library** trên hệ Unix thường là archive `.a` chứa các object. Linker có thể chọn các thành viên cần thiết từ archive theo chính sách toolchain. Đây là một cách phân phối mã dùng lại mà không phải gửi từng file `.o` riêng.

Lệnh minh họa để tạo archive từ object đã có:

```bash
ar rcs libprogress.a progress.o
cc main.o ./libprogress.a -o progress
```

**Lưu ý:** có thư viện tĩnh trong lệnh không đồng nghĩa toàn bộ chương trình được «liên kết tĩnh 100%»; các thư viện runtime khác vẫn có thể được liên kết động.

### 9.2. Thư viện động

**Shared library/dynamic library** chứa mã có thể được nạp và chia sẻ theo cơ chế OS/loader, ví dụ `.so` trong môi trường ELF, `.dll` trên Windows, `.dylib` trong môi trường Mach-O.

Trong liên kết động, executable có thể giữ thông tin về **những thư viện cần nạp** và các symbol phải tìm. Việc xác định một số địa chỉ có thể diễn ra **khi nạp** hoặc **khi thực thi**, tùy nền tảng, cờ liên kết và chiến lược eager/lazy binding.

### 9.3. Bảng so sánh link tĩnh và link động

| Khía cạnh | Liên kết tĩnh (phần được link tĩnh) | Liên kết động |
| --- | --- | --- |
| Mã thư viện | Thường được lấy vào artifact cuối trong quá trình link | Tham chiếu tới shared library được nạp |
| Phụ thuộc khi chạy | Có thể ít phụ thuộc file thư viện ngoài hơn | Cần thư viện động đúng ABI/phiên bản |
| Kích thước artifact | Có thể lớn hơn do mang mã thư viện | Có thể nhỏ hơn nhờ dùng thư viện dùng chung |
| Cập nhật thư viện | Thường cần build/phân phối lại artifact có mã đã nhúng | Có thể cập nhật thư viện ngoài, nhưng phải giữ tương thích |
| Bộ nhớ nhiều tiến trình | Phụ thuộc cơ chế chia sẻ trang mã và cách đóng gói | OS có thể chia sẻ các trang mã chỉ đọc giữa tiến trình |
| Khả chuyển | Vẫn phụ thuộc ISA, OS, ABI và các cơ chế hệ thống | Phụ thuộc thêm khả năng tìm và nạp thư viện phù hợp |

Không nên kết luận «liên kết tĩnh luôn nhanh hơn», «động luôn nhỏ hơn» hoặc «tĩnh luôn an toàn hơn». Mỗi lựa chọn có đánh đổi về startup, cập nhật, giấy phép, bảo mật, kích thước, tính tương thích và cách triển khai.

### 9.4. Liên kết chỉ là một phần của giải quyết phụ thuộc

Ngay cả khi link thành công, chương trình dùng shared library có thể thất bại lúc **nạp** vì không tìm được file thư viện, sai kiến trúc, thiếu symbol/version tương thích hoặc sai chính sách tìm thư viện. Lỗi này xảy ra **sau khi build**, trước khi chạy logic nghiệp vụ bình thường.

## 10. Executable: tệp có cấu trúc, không chỉ là «dãy lệnh»

Một executable native thường chứa:

- Mã máy cho ISA mục tiêu.
- Dữ liệu tĩnh và những thông tin để khởi tạo vùng dữ liệu.
- Metadata để loader biết cần ánh xạ vùng nào và với quyền gì.
- Thông tin entry point, thư viện động, relocation và các thông tin khác tùy định dạng.

### 10.1. Ba họ định dạng thường gặp

| Môi trường tiêu biểu | Định dạng thường gặp | Ghi chú |
| --- | --- | --- |
| Linux/Unix-like nhiều nền tảng | **ELF** | Có ELF header, program headers, sections... |
| Windows | **PE/COFF** | Thường dùng executable `.exe` và DLL |
| macOS/iOS | **Mach-O** | Có thể gói nhiều slice kiến trúc ở một số kiểu artifact |

Tên file `progress` không cần đuôi `.exe` trên Linux để được OS xem là executable theo cơ chế quyền và định dạng phù hợp. Một tệp có đuôi `.exe` trên Linux cũng **không tự trở thành** executable native Linux.

### 10.2. Section và segment khác vai trò

Trong ELF, **section** thường phục vụ việc tổ chức mã/dữ liệu cho linker và các công cụ phân tích; **program header/segment** hướng dẫn loader ánh xạ nội dung cần cho tiến trình.

```text
Object:  .text  .rodata  .data  .bss  relocation  symbols
                     │
                     ▼
                Linker xử lý
                     │
                     ▼
ELF executable: program headers chỉ ra các vùng LOAD,
                quyền truy cập, kích thước file/bộ nhớ,
                entry point và metadata phụ thuộc.
```

Không phải một section tương ứng chính xác với một segment: nhiều section có thể được xếp vào một segment. Loader cũng **không nhất thiết cần section header để chạy** một ELF executable.

### 10.3. Tệp trên đĩa khác ảnh tiến trình trong bộ nhớ

Executable chứa thông tin để tạo ảnh bộ nhớ của tiến trình. Dữ liệu `.bss` thường có **kích thước khi chạy lớn hơn lượng byte lưu trong tệp** vì các vùng zero-initialized có thể không cần chiếm toàn bộ chỗ trong file.

OS có thể ánh xạ tệp và nạp trang **theo nhu cầu**, thay vì đọc nguyên executable vào một mảng RAM bằng một phép copy đơn giản.

## 11. Loader và hệ điều hành: tạo một tiến trình để chạy

Một executable hợp lệ chưa phải tiến trình đang chạy. Hệ điều hành phải thiết lập điều kiện thực thi.

Trên Linux, một tiến trình có thể gọi `execve` theo giao diện hệ thống để **thay ảnh chương trình hiện tại bằng chương trình mới** (khi thành công). Lệnh `./progress` gõ trong shell thường dẫn tới các thao tác tạo/quản lý tiến trình và thực thi file theo cơ chế shell/OS.

### 11.1. Khái niệm fork/exec/wait

Trên nhiều hệ Unix-like, shell có thể dùng một mô hình tương tự:

```text
Shell đang chạy
    |
    | fork/posix_spawn hoặc cơ chế phù hợp
    v
Tiến trình con
    |
    | execve("./progress", argv, envp)
    v
Ảnh chương trình progress được thiết lập
    |
    | runtime startup, main(), exit
    v
Shell nhận trạng thái kết thúc qua wait/cơ chế tương ứng
```

Đây là **mô hình thường gặp**, không phải quy tắc mọi shell luôn gọi đúng `fork` rồi mới `execve`. Một số shell hoặc runtime dùng `posix_spawn`, tối ưu khác, hoặc trực tiếp `exec` trong những hoàn cảnh đặc biệt.

### 11.2. Những việc OS/loader thường chuẩn bị

- Xác minh định dạng, quyền và khả năng thực thi theo chính sách OS.
- Thiết lập **không gian địa chỉ ảo** của chương trình.
- Ánh xạ những segment code/data tương ứng với quyền truy cập.
- Cấp phát hoặc chuẩn bị **stack** và dữ liệu khởi tạo.
- Cung cấp tham số dòng lệnh, biến môi trường và thông tin phụ trợ.
- Sắp xếp nạp các shared library cần thiết theo mô hình nền tảng.
- Đặt **program counter** tại điểm vào thích hợp, khởi tạo thanh ghi cần thiết.

Trên Linux ELF liên kết động, một **dynamic loader/interpreter** được chỉ định trong metadata có thể thực hiện các bước nạp thư viện và relocation sau phần chuẩn bị ban đầu của kernel. Vì vậy không nên gộp tất cả công việc này vào một thành phần có tên «kernel loader».

### 11.3. Không phải tài nguyên mới nào cũng được tạo từ đầu

Sau `execve` thành công, tiến trình có ảnh mã/dữ liệu mới, nhưng một số thuộc tính tiến trình và file descriptor có thể được **kế thừa hoặc giữ lại** theo quy tắc và cờ của OS; những descriptor có cờ **close-on-exec** sẽ bị đóng. Điều này quan trọng khi shell thiết lập stdin/stdout/stderr cho pipe hoặc chuyển hướng I/O.

### 11.4. Loader có thể báo lỗi trước `main`

Ví dụ: executable yêu cầu một shared library không tồn tại hoặc sai kiến trúc. Dynamic loader có thể báo lỗi rồi dừng tiến trình **trước khi `main` được gọi**. Debug lỗi đó cần xem metadata phụ thuộc và môi trường nạp, không phải chỉ nhìn vào biểu thức tính tỷ lệ trong `progress.c`.

## 12. Không gian địa chỉ ảo: tiến trình nhìn thấy bộ nhớ nào?

Hệ điều hành và phần cứng quản lý **địa chỉ ảo** và ánh xạ sang bộ nhớ vật lý hoặc các cơ chế lưu trữ phù hợp. Một tiến trình không cần biết vị trí RAM vật lý cụ thể của mọi byte nó truy cập.

Sơ đồ khái niệm cho một tiến trình native:

```text
Địa chỉ ảo cao hơn
┌──────────────────────────────┐
│ Stack của luồng              │
├──────────────────────────────┤
│ Vùng ánh xạ / shared library │
├──────────────────────────────┤
│ Heap và cấp phát động        │
├──────────────────────────────┤
│ Dữ liệu tĩnh .data / .bss    │
├──────────────────────────────┤
│ Mã và dữ liệu chỉ đọc        │
└──────────────────────────────┘
Địa chỉ ảo thấp hơn
```

Đây là **sơ đồ dạy khái niệm, không phải sơ đồ địa chỉ cố định**. Vị trí thực của stack, heap, thư viện, vùng mmap và mã chương trình phụ thuộc OS, kiến trúc, ASLR, kiểu executable và cấu hình. Heap không nhất thiết là một đoạn duy nhất, stack của mỗi luồng có thể ở vùng khác, và các mapping có thể không được xếp như hình.

### 12.1. Quyền trang và bảo vệ bộ nhớ

Trang bộ nhớ ảo có thể có các quyền như đọc, ghi và thực thi. Hệ thống hiện đại thường cố gắng tránh cho các trang dữ liệu có quyền thực thi khi không cần; cơ chế tương tự **NX/DEP** có thể hỗ trợ hạn chế một số hướng khai thác.

Việc một vùng được đánh dấu «read-only» hay «executable» là chính sách cấp ánh xạ, không thay đổi ý nghĩa toán học của phép cộng. Nhưng nó quyết định **CPU có được phép truy cập theo cách đó hay không**.

### 12.2. ASLR và địa chỉ khi chạy

**Address Space Layout Randomization (ASLR)** làm thay đổi vị trí của những vùng thích hợp trong không gian địa chỉ giữa các lần chạy theo cấu hình. **PIE (Position-Independent Executable)** giúp code executable có thể được nạp ở vị trí thay đổi trên những nền tảng hỗ trợ.

ASLR làm khó một số kỹ thuật khai thác dựa trên địa chỉ đoán được, nhưng **không sửa lỗi UAF hoặc ghi ngoài biên**; nó là một cơ chế giảm thiểu, không phải chứng minh chương trình an toàn.

### 12.3. Demand paging

OS có thể chỉ đưa trang dữ liệu vào RAM khi tiến trình truy cập, sau đó xử lý page fault để thiết lập trang tương ứng. **Page fault không tự đồng nghĩa lỗi chương trình**: có những lỗi trang hợp lệ được OS giải quyết, và có những truy cập bất hợp lệ dẫn tới thông báo lỗi/khả năng dừng tiến trình.

## 13. Điểm vào chương trình: từ `_start` đến `main`

Với C chạy trong một hệ Unix-like thông dụng, **`main` là điểm vào ở cấp ngôn ngữ C của chương trình hosted**, nhưng thường **không phải entry point đầu tiên mà OS/loader nhảy tới**.

Một mô hình đơn giản:

```mermaid
flowchart TD
    A["OS/dynamic loader chuyển điều khiển"] --> B["Runtime startup / entry stub"]
    B --> C["Khởi tạo môi trường C, thư viện, constructor theo nền tảng"]
    C --> D["Gọi main(argc, argv) hoặc biến thể hợp lệ"]
    D --> E["main trả int hoặc chương trình gọi exit"]
    E --> F["Xử lý kết thúc runtime và trả trạng thái cho OS"]
```

Trên nhiều hệ, mã startup có symbol như `_start` và sử dụng các thành phần hỗ trợ của **C runtime (CRT)** và thư viện C. Tên symbol, trình tự và giao diện chính xác **không phải tất cả đều do chuẩn C quy định**, và một hệ bare-metal có thể có mô hình khác.

### 13.1. Vai trò của `argc` và `argv`

Một chương trình có thể nhận các chuỗi đối số khi khởi chạy:

```c
#include <stdio.h>

int main(int argc, char *argv[]) {
    printf("So doi so: %d\n", argc);
    if (argc > 1) {
        printf("Doi so dau: %s\n", argv[1]);
    }
    return 0;
}
```

Trong C hosted thông dụng, `argc` bao gồm phần tử tên/lệnh chương trình theo những quy tắc khởi chạy liên quan; `argv[argc]` là con trỏ null theo chuẩn. Giá trị `argv[0]` không nên được dùng như một đường dẫn tuyệt đối đáng tin cậy hoặc nguồn phân quyền.

### 13.2. Biến môi trường

Shell hoặc tiến trình cha có thể truyền các biến môi trường tới tiến trình con. Thư viện C có API như `getenv` để truy cập biến môi trường.

```c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    const char *mode = getenv("APP_MODE");
    puts(mode != NULL ? mode : "default");
    return 0;
}
```

Biến môi trường có thể dùng cho cấu hình, nhưng **không được coi mặc nhiên đáng tin cậy**. Không đưa mật khẩu vào log, và không phụ thuộc giá trị môi trường để thay cho kiểm tra quyền truy cập.

### 13.3. Trả về từ `main` và kết thúc tiến trình

`return 0;` từ `main` trong môi trường hosted tương đương về mặt kết thúc chương trình với trạng thái thành công theo quy tắc C. Giá trị khác 0 thường báo thất bại cho nơi gọi, nhưng cách shell/OS biểu diễn exit status có giới hạn và quy ước riêng.

Những thao tác dọn dẹp runtime như flush buffered I/O hoặc gọi các hàm đã đăng ký khi kết thúc phụ thuộc đường kết thúc được chọn. Kết thúc bất thường, gọi API OS thấp cấp hoặc bị dừng cưỡng bức có thể không thực hiện cùng quá trình dọn dẹp như `return` bình thường.

## 14. CPU thực thi mã máy như thế nào?

Sau khi loader và runtime thiết lập trạng thái ban đầu, CPU thực hiện **các chỉ thị của kiến trúc tập lệnh (ISA)** mục tiêu. Một mô hình dạy học đơn giản:

1. **Fetch:** lấy chỉ thị ở vị trí mà program counter đang chỉ tới.
2. **Decode:** xác định chỉ thị cần thao tác gì, với các toán hạng nào.
3. **Execute:** thực hiện phép toán, truy cập dữ liệu, đổi điều khiển hoặc phối hợp các đơn vị thực thi khác.
4. **Retire/commit:** các kiến trúc hiện đại có cơ chế công bố kết quả theo những quy tắc đảm bảo trạng thái quan sát được.

```mermaid
flowchart LR
    A["PC: vị trí chỉ thị"] --> B["Fetch"]
    B --> C["Decode"]
    C --> D["Execute / memory access"]
    D --> E["Cập nhật trạng thái kiến trúc"]
    E --> A
```

Đây là **mô hình logic**, không mô tả đầy đủ pipeline CPU hiện đại với cache, speculative execution, out-of-order execution và nhiều chỉ thị đang được xử lý đồng thời.

### 14.1. ISA khác ngôn ngữ lập trình

Lệnh cộng trong C không nhất thiết tương ứng đúng **một** chỉ thị cộng trong executable; compiler có thể kết hợp, bỏ, nội tuyến hoặc đổi thành nhiều chỉ thị theo tối ưu.

Mã máy được sinh cho **x86-64** thường không chạy trực tiếp trên CPU **ARM64** nếu không có lớp dịch/giả lập thích hợp. Cùng mã nguồn có thể được **biên dịch lại** cho nhiều ISA nếu nó và các phụ thuộc tuân thủ các quy tắc khả chuyển phù hợp.

### 14.2. Bộ nhớ đệm CPU không phải RAM mới

CPU thường có các mức **cache** và hệ thống phân cấp bộ nhớ giúp truy cập nhanh hơn khi dữ liệu phù hợp. Chênh lệch thời gian giữa thanh ghi, cache và bộ nhớ có thể khiến những thuật toán có cùng Big-O có hiệu năng rất khác nhau.

Một vòng lặp duyệt mảng liên tục có thể hưởng lợi từ tính cục bộ bộ nhớ; một cấu trúc liên kết con trỏ phân tán có thể phải chờ truy cập bộ nhớ nhiều hơn. Đây là mối liên hệ giữa **cấu trúc dữ liệu** và **thực thi trên phần cứng**.

### 14.3. Chuyển điều khiển khi gọi hàm

Ở mức mã máy, gọi hàm liên quan tới **quy ước gọi (calling convention)**: cách truyền tham số, dùng thanh ghi/stack, lưu địa chỉ trả về và trả giá trị. Những chi tiết cụ thể do **ISA/ABI và compiler** quyết định.

`main` gọi `completion_ratio` không có nghĩa CPU chỉ biết «gọi một hàm C». Nó thực hiện những chỉ thị máy và quy ước trạng thái khiến hai đoạn mã cộng tác đúng.

## 15. System call: từ chương trình người dùng tới dịch vụ của OS

Chương trình không trực tiếp thao tác mọi thiết bị như khi viết mã đọc một mảng trong RAM. Nhiều chức năng như **đọc tệp, gửi dữ liệu qua socket, tạo tiến trình và yêu cầu bộ nhớ** cần dùng các giao diện do hệ điều hành cung cấp.

### 15.1. Function call khác system call

- **Function call:** chuyển điều khiển theo cơ chế gọi hàm, có thể hoàn toàn ở user space.
- **System call:** yêu cầu chức năng của kernel qua **giao diện đặc quyền** do OS/ISA cung cấp.
- **Library wrapper:** một hàm thư viện có thể gọi system call, nhưng cũng có thể làm việc hoàn toàn trong user space hoặc gộp nhiều thao tác.

Vì thế, `printf` **không nhất thiết gọi system call cho mỗi ký tự**. Nó dùng cơ chế đệm của thư viện I/O; dữ liệu có thể được gom rồi ghi ra file descriptor bằng thao tác thích hợp.

### 15.2. Đường đi minh họa của `printf`

```text
main() gọi printf("Progress: 75.0%\n")
    |
    v
Thư viện C định dạng dữ liệu và có thể dùng buffer stdout
    |
    v
Một thao tác ghi phù hợp đến stdout/file descriptor
    |
    v
Kernel xử lý yêu cầu theo loại đích và quyền
    |
    +--> Terminal / file / pipe / thiết bị khác
```

Tùy trạng thái buffer và môi trường, thông điệp có thể được flush tại dấu xuống dòng trên terminal, khi buffer đầy hoặc khi kết thúc bình thường. **Đừng dựa vào `printf` như bằng chứng một syscall ngay lập tức đã xảy ra.**

### 15.3. stdout và stderr

`stdout` thường dùng cho kết quả chương trình; `stderr` thường dùng cho thông báo lỗi. Shell có thể **chuyển hướng** hai luồng riêng:

```bash
./progress > result.txt 2> errors.txt
```

Đường chuyển hướng do shell/OS thiết lập, không làm thay đổi ý nghĩa phép tính tỷ lệ. Trong ví dụ, `result.txt` và `errors.txt` chỉ là các tên tệp minh họa cho lệnh chạy, không phải tệp cần tạo ở nhiệm vụ này.

### 15.4. Hệ điều hành không tự sửa lỗi logic

Kernel kiểm soát quyền và tài nguyên, nhưng nếu chương trình tính `3 / 4` bằng phép chia nguyên rồi in `0`, OS không thể tự biết nghiệp vụ muốn **75%**. Độ đúng tính toán vẫn nằm ở thuật toán và cách dùng kiểu dữ liệu.

## 16. Runtime: lớp hỗ trợ giữa mã người dùng và môi trường chạy

**Runtime** là thuật ngữ bao quát những thành phần và dịch vụ hỗ trợ thực thi một chương trình. Trong các hệ sinh thái khác nhau, nó có phạm vi rất khác:

- Với một chương trình C hosted, có thể gồm **mã startup, thư viện C, hỗ trợ cấp phát, ngoại lệ theo các mở rộng liên quan, thư viện động**.
- Với C++, còn có các cơ chế khởi tạo/hủy đối tượng, exception handling, RTTI tùy cấu hình.
- Với Python, một interpreter như CPython quản lý object model, module import, bytecode và nhiều dịch vụ khác.
- Với Java, JVM cung cấp quản lý class, verification, bộ nhớ, GC, môi trường thread và tối ưu runtime.
- Với JavaScript, engine và **host environment** (browser hoặc Node.js) cung cấp những tầng hỗ trợ khác nhau.

### 16.1. Runtime không nhất thiết đồng nghĩa garbage collector

Chương trình C thường không có GC tự động cho mọi `malloc`, nhưng vẫn có các thành phần runtime và thư viện chuẩn. Ngược lại, một runtime có GC không tự bảo đảm không rò rỉ tài nguyên OS hoặc không giữ object mãi trong cache.

### 16.2. Runtime và thư viện có thể nằm trong nhiều artifact

Một phần runtime có thể được đưa vào executable qua liên kết tĩnh; một phần khác được nạp qua shared libraries. Việc «không thấy file runtime riêng» không chứng minh runtime không tồn tại.

### 16.3. Không phải mọi chương trình có `main`

Chương trình nhúng bare-metal, chương trình kernel, ứng dụng được host gọi bằng callback, thư viện và các dạng WebAssembly module có thể có điểm khởi động khác. Bài dùng `main` vì nó là cách giải thích rõ **mô hình C hosted phổ biến**, không phải khuôn mẫu bắt buộc cho mọi môi trường máy tính.

## 17. Liên kết động khi nạp: tìm thư viện và giải quyết symbol

Với một executable liên kết động, bước build có thể thành công nhưng chương trình vẫn cần **dynamic loader** tìm các shared library thích hợp lúc khởi chạy.

Một pipeline minh họa:

```mermaid
flowchart TD
    A["Executable chứa metadata phụ thuộc"] --> B["OS khởi tạo tiến trình / dynamic loader"]
    B --> C{"Tìm được thư viện tương thích?"}
    C -- "Không" --> D["Báo lỗi nạp, không vào main"]
    C -- "Có" --> E["Ánh xạ thư viện và xử lý relocation/binding"]
    E --> F["Khởi tạo phù hợp"]
    F --> G["Chuyển tới startup/main"]
```

### 17.1. Cách tìm thư viện phụ thuộc OS và cấu hình

Trên những môi trường ELF thông dụng, metadata của executable/shared object và cấu hình dynamic loader có thể ảnh hưởng đường tìm thư viện. Trên Windows, quy tắc tìm DLL và chính sách bảo vệ tương ứng có mô hình khác. Trên macOS, cơ chế nạp Mach-O và các tên cài đặt/tham chiếu thư viện cũng khác.

Vì thế, **không có một biến môi trường hoặc một thư mục hệ thống duy nhất đúng cho mọi OS**.

### 17.2. Eager và lazy binding

Một số dạng liên kết động giải quyết địa chỉ hàm ngay khi nạp; dạng khác có thể trì hoãn tới thời điểm hàm được gọi (*lazy binding*), theo cấu hình và cơ chế loader.

Các cơ chế ELF quen thuộc như **GOT** (*Global Offset Table*) và **PLT** (*Procedure Linkage Table*) thường xuất hiện trong giải thích liên kết động cho một số kiến trúc, nhưng không phải mọi binary hoặc mọi lời gọi động đều dùng cùng bố trí bảng này.

Điều quan trọng là: **giá trị địa chỉ cuối có thể được xác định muộn hơn bước static link**, và quá trình tìm symbol có thể có chi phí hoặc lỗi riêng.

### 17.3. API tương thích chưa chắc ABI tương thích

Một thư viện mới có thể giữ cùng tên hàm trong header nhưng thay đổi cách biểu diễn cấu trúc, kích thước kiểu dữ liệu hoặc quy ước gọi. Đó là nguy cơ **ABI incompatibility**.

Nếu executable đã build theo ABI cũ, chỉ thay file thư viện bằng một bản không tương thích có thể gây lỗi nạp hoặc hành vi sai khi chạy, dù biên dịch lại mã nguồn với bản thư viện mới có thể thành công.

### 17.4. Đường tìm thư viện là vấn đề bảo mật

Nếu loader bị điều hướng tới một file thư viện do kẻ tấn công kiểm soát, mã không đáng tin cậy có thể được nạp vào tiến trình. Do đó, không nên sửa mọi lỗi «không tìm được thư viện» bằng cách thêm tùy tiện thư mục tải về hoặc thay đổi đường tìm trong môi trường đặc quyền.

Trong vận hành, cần quản lý **nguồn thư viện, quyền thư mục, phiên bản, đường nạp và tính toàn vẹn artifact**.

## 18. ABI: hợp đồng ở ranh giới mã máy

**ABI — Application Binary Interface** là tập quy ước cần thiết để các thành phần mã nhị phân tương tác. Khi làm việc ở cấp source, người lập trình thấy:

```c
int completion_ratio(unsigned completed, unsigned total, double *out);
```

Nhưng ở cấp máy, một bên gọi và một bên được gọi phải thống nhất:

- Tham số nào được truyền bằng **thanh ghi** hay **stack**.
- Kết quả được trả về qua vị trí nào.
- Những thanh ghi nào cần được **bảo toàn** qua lời gọi.
- Kích thước, căn chỉnh và layout của các kiểu dữ liệu.
- Cách biểu diễn con trỏ và một số kiểu tổng hợp.
- Quy tắc tên symbol, liên kết thư viện và thông tin unwind khi cần.

### 18.1. ISA và ABI khác nhau

**ISA** quy định các chỉ thị và trạng thái kiến trúc mà CPU hiểu. **ABI** quy định cách các thành phần phần mềm phối hợp trên một nền tảng xác định.

Hai hệ điều hành cùng dùng CPU x86-64 có thể vẫn có **ABI khác**. Vì thế, một executable build cho Linux x86-64 không mặc nhiên chạy native trên Windows x86-64, dù CPU hiểu nhiều lệnh máy tương tự.

### 18.2. Giao diện hàm C và FFI

Khi Python gọi một thư viện C qua FFI, hoặc một runtime Java gọi mã native qua cơ chế được cung cấp, thành phần biên giới phải thống nhất kiểu dữ liệu, ownership và ABI. Chỉ vì tên hàm giống nhau không có nghĩa có thể truyền tùy ý một đối tượng Python như một con trỏ C hợp lệ.

Ví dụ cần phân biệt:

| Ở mã nguồn | Ở ranh giới nhị phân |
| --- | --- |
| `double` trong C | Cách biểu diễn và truyền số dấu phẩy động theo ABI |
| `struct` | Layout, căn chỉnh, padding, giá trị trường |
| Con trỏ | Địa chỉ và quyền truy cập hợp lệ trong tiến trình |
| Mảng | Thường cần kèm kích thước/hợp đồng vòng đời |
| Chuỗi | Bộ mã, độ dài hoặc dấu kết thúc, ownership |

### 18.3. «Biên dịch được» chưa có nghĩa «tương thích ở runtime»

Nếu một phần của hệ thống được build bằng những compiler/cấu hình khác nhau, phải xem các thành phần có dùng **ABI chung** hay không. Điều này đặc biệt quan trọng với extension C/C++, cấu trúc đóng gói, thư viện native, hệ điều hành và việc nâng cấp phiên bản.

## 19. Khả chuyển và biên dịch chéo

**Cross-compilation** là tạo artifact cho một nền tảng **khác nền tảng đang chạy compiler**. Chẳng hạn, môi trường build x86-64 có thể tạo phần mềm cho thiết bị ARM64 nếu có toolchain và thư viện đích phù hợp.

### 19.1. Host, build, target

Trong toolchain:

- **Build machine:** máy thực thi các bước xây dựng.
- **Host machine:** máy sẽ chạy chương trình được tạo ra (hoặc tool được build).
- **Target machine:** với compiler và các công cụ sinh mã, máy/ISA mà công cụ đó tạo mã cho.

Những thuật ngữ này có ý nghĩa tinh tế khác nhau trong việc **xây compiler** so với **xây ứng dụng bằng compiler**. Với người mới, câu hỏi quan trọng là: *artifact này được tạo để chạy ở đâu, trên ISA/OS/ABI nào?*

### 19.2. Vì sao chỉ định CPU chưa đủ?

Chạy được một chương trình cần phù hợp nhiều yếu tố:

| Yếu tố | Ví dụ điều cần kiểm tra |
| --- | --- |
| ISA/kiến trúc | x86-64, ARM64, RISC-V; những extension lệnh cần thiết |
| OS | Linux, Windows, macOS hoặc môi trường bare-metal |
| ABI | Calling convention, định dạng đối tượng và thư viện |
| Runtime | Thư viện C, loader, phiên bản JVM/Python/Node.js nếu cần |
| Thư viện native | Đúng kiến trúc và phụ thuộc hệ thống |
| Quyền và cấu hình | Có thể mở file/kết nối mạng, chạy được loader |

Một file ELF hợp lệ cho ARM64 không tự chạy trên CPU x86-64 chỉ vì cùng là Linux. Có thể cần biên dịch lại hoặc **giả lập/dịch nhị phân** phù hợp, với những đánh đổi riêng.

### 19.3. Mã nguồn khả chuyển vẫn có thể chứa giả định sai

Một chương trình C có thể giả định `sizeof(long) == 8` hoặc coi endian của dữ liệu đọc trên mạng giống thứ tự byte của CPU. Những giả định này không phải quy tắc phổ quát của mọi nền tảng.

Khi biểu diễn dữ liệu lưu trữ hoặc truyền qua mạng:

- Định nghĩa **độ rộng dữ liệu** và thứ tự byte ở ranh giới giao thức.
- Dùng các kiểu có ý nghĩa phù hợp và kiểm tra giới hạn.
- Đọc/ghi theo định dạng được quy định, không ghi thẳng layout `struct` tùy ABI rồi coi đó là giao thức phổ quát.

Đây là mối nối giữa **biểu diễn thông tin** và **cách mã chạy trên nhiều máy**.

## 20. Mã nguồn không nhất thiết trở thành executable native ngay

Một số hệ thống dịch ra mã trung gian hoặc để runtime thực hiện nhiều việc sau khi chương trình khởi chạy.

### 20.1. CPython: mã nguồn Python và bytecode nội bộ

Một đường đi thông dụng:

```mermaid
flowchart LR
    A[".py"] --> B["Parser/Compiler của CPython"]
    B --> C["Bytecode/Code object"]
    C --> D["Bộ thực thi CPython"]
    D --> E["Thao tác đối tượng, thư viện, native code khi cần"]
    E --> F["OS / CPU"]
```

Thông thường, người dùng chạy:

```bash
python main.py
```

Ở đây tệp `main.py` **không cần được liên kết bằng linker C** theo cách `main.o + progress.o` trong ví dụ trước. Interpreter/runtime Python **đã là phần mềm executable native** được xây dựng bằng các công cụ phù hợp; nó đọc/biên dịch/thực thi mã người dùng theo mô hình của CPython.

**Bytecode Python không phải mã máy CPU**, và những file cache như `.pyc` phụ thuộc các quy tắc tương thích nội bộ của runtime; không nên dùng chúng như một định dạng phân phối máy ảo độc lập luôn tương thích mọi phiên bản Python.

### 20.2. Java: bytecode và JVM

Trong pipeline Java điển hình:

```text
Main.java
    ↓ javac
Main.class — bytecode Java
    ↓ java / JVM
Nạp và xác minh class, liên kết theo mô hình JVM
    ↓
Thông dịch và/hoặc JIT, tối ưu theo runtime
    ↓
Chỉ thị CPU, I/O và dịch vụ OS
```

Lệnh minh họa:

```bash
javac Main.java
java Main
```

Khái niệm **linking trong JVM** không hoàn toàn giống static linker cho object C: trong mô hình JVM, nạp và liên kết class bao gồm những công việc như verification, preparation và resolution theo đặc tả/runtime.

### 20.3. JavaScript: engine và host environment

JavaScript có thể chạy trên engine trong trình duyệt hoặc trong Node.js. Ngoài ngữ nghĩa JavaScript, nơi chạy còn cung cấp các API **đặc thù môi trường**.

```javascript
function completionRatio(done, total) {
  if (total === 0 || done < 0 || done > total) {
    throw new RangeError("Invalid progress");
  }
  return done / total;
}

console.log(completionRatio(3, 4)); // 0.75
```

Một engine có thể dùng nhiều tầng phân tích, biên dịch và tối ưu. Không nên khẳng định **JavaScript luôn được thông dịch từng dòng** hoặc **mọi engine bắt buộc dùng JIT theo cùng cách**.

### 20.4. Một ngôn ngữ có nhiều cách hiện thực

Python có nhiều hiện thực; Java có thể dùng các hình thức biên dịch trước theo công cụ phù hợp; JavaScript có engine với các chiến lược khác nhau. Vì vậy, **compiler/interpreter/JIT là đặc điểm của pipeline hiện thực cụ thể**, không phải nhãn đơn giản bất biến của tên ngôn ngữ.

## 21. AOT, bytecode, JIT và WebAssembly

Có nhiều nơi có thể dịch chương trình:

| Cơ chế | Thời điểm và dạng dịch thường gặp | Đánh đổi |
| --- | --- | --- |
| **AOT (Ahead-of-Time)** | Dịch trước khi chạy phần việc đó | Có thể giảm chi phí dịch lúc chạy, nhưng artifact gắn với nền tảng/định dạng |
| **Bytecode VM** | Thực thi biểu diễn trung gian qua máy ảo | Linh hoạt ở cấp định dạng/VM tương thích, có chi phí runtime |
| **JIT (Just-in-Time)** | Tạo/tối ưu mã máy khi chương trình đang thực thi | Có thể tối ưu theo quan sát runtime nhưng cần CPU/bộ nhớ cho quá trình dịch |
| **Interpretation** | Diễn giải một biểu diễn trong runtime | Đường thực thi đơn giản về phân phối trong một số mô hình, nhưng chi phí phụ thuộc hiện thực |

### 21.1. «JIT nhanh hơn» là nhận định thiếu điều kiện

JIT có thể tăng hiệu năng sau giai đoạn warm-up cho những đoạn mã nóng, nhưng còn chi phí **khởi động, profiling, bộ nhớ lưu mã dịch và các điều kiện khiến tối ưu bị hủy**. Với ứng dụng chạy rất ngắn hoặc bị giới hạn tài nguyên, AOT hoặc interpreter có thể phù hợp hơn tùy nhiệm vụ.

### 21.2. WebAssembly là một ví dụ về mã trung gian có môi trường host

**WebAssembly (Wasm)** là định dạng nhị phân và mô hình thực thi được thiết kế để chạy trên các engine/runtime phù hợp. Mã nguồn từ những ngôn ngữ khác nhau có thể được chuyển thành module Wasm trong những toolchain thích hợp.

Nhưng một module Wasm **không mặc nhiên có quyền truy cập tệp, mạng hay mọi API OS**. Các khả năng này đến từ **host** và những giao diện được cung cấp, như các API của browser hoặc môi trường WASI tương ứng.

### 21.3. Mã trung gian không làm biến mất mã máy

Cuối cùng, CPU vẫn thực hiện chỉ thị thuộc ISA mà phần cứng hoặc lớp giả lập hỗ trợ. Máy ảo, interpreter và JIT là các tầng thực hiện chương trình ở phía phần mềm; chúng không thay đổi việc phần cứng cần xử lý **mã máy và dữ liệu**.

## 22. Hệ thống build: quản lý đồ thị phụ thuộc chứ không chỉ gọi compiler

Một dự án nhỏ có thể chạy vài lệnh `cc` thủ công. Với hàng trăm module, test và cấu hình đích, cần quản lý **những artifact nào phụ thuộc nguồn nào**, khi nào phải build lại, và cách chuyển từ source tới sản phẩm.

### 22.1. Đồ thị build minh họa

```mermaid
flowchart BT
    H["progress.h"] --> M["main.o"]
    H --> P["progress.o"]
    A["main.c"] --> M
    B["progress.c"] --> P
    M --> E["Executable progress"]
    P --> E
    E --> T["Chạy kiểm thử tích hợp"]
```

Khi sửa `progress.h`, cả `main.o` và `progress.o` có thể cần xây lại. Nếu chỉ sửa `progress.c`, thường chỉ cần xây `progress.o` và liên kết lại, miễn là các đầu vào khác không đổi.

### 22.2. Một Makefile đơn giản minh họa

```make
CC = cc
CFLAGS = -std=c11 -Wall -Wextra -Wpedantic -O0 -g

progress: main.o progress.o
	$(CC) main.o progress.o -o progress

main.o: main.c progress.h
	$(CC) $(CFLAGS) -c main.c -o main.o

progress.o: progress.c progress.h
	$(CC) $(CFLAGS) -c progress.c -o progress.o

clean:
	rm -f main.o progress.o progress
```

Trong file Makefile truyền thống, **các dòng lệnh recipe cần ký tự TAB thực**, không phải các dấu cách đầu dòng. Đây là một ví dụ cú pháp Make có giới hạn; không phải quy trình build duy nhất, và chưa bao gồm các cấu hình cross-platform, test, cài đặt hoặc đóng gói.

### 22.3. Build system không thay thế compiler/linker

Make, CMake, Ninja hoặc các hệ thống build khác thường điều phối **những công cụ dịch và liên kết**. Một lỗi «không tìm được `progress.h`» có thể là vấn đề cấu hình đường dẫn include; một lỗi symbol thiếu có thể là do target chưa chứa `progress.o`.

Trong môi trường Java/Python/JavaScript, công cụ build và package manager có những vai trò khác nhau; không nên áp dụng nguyên mô hình object file C cho mọi hệ sinh thái.

### 22.4. Tái lập build

Hai lần build cùng mã nguồn vẫn có thể tạo artifact khác nhau nếu:

- Compiler/linker hoặc thư viện hệ thống khác phiên bản.
- Cờ tối ưu/target/ABI khác nhau.
- Macro, biến môi trường, đường dẫn hoặc thời gian build được nhúng vào output.
- Phụ thuộc từ mạng đổi phiên bản hoặc nguồn phát hành.
- Quy trình sinh mã và sắp xếp đầu vào không cố định.

Vì vậy, **reproducible build** cần kiểm soát tập đầu vào, toolchain, phụ thuộc và cấu hình; không chỉ lưu một bản sao mã nguồn.

## 23. Debugger, symbol và công cụ quan sát pipeline

Các công cụ kiểm tra thường phụ thuộc định dạng executable và nền tảng. Dưới đây là **những ví dụ lệnh để học khái niệm**, không yêu cầu chạy trên workspace ở nhiệm vụ viết bài.

### 23.1. Các công cụ thường gặp trên Linux/ELF

```bash
# Nhận diện loại file theo chữ ký/metadata.
file ./progress

# Xem ELF header và program headers.
readelf -h ./progress
readelf -l ./progress

# Xem thông tin liên kết động khi có.
readelf -d ./progress

# Xem symbol ở object.
nm main.o
nm progress.o

# Disassemble mã máy ở executable.
objdump -d ./progress
```

Cần cài các công cụ tương ứng. Trên Windows/PE hoặc macOS/Mach-O, có các công cụ khác hoặc các biến thể cung cấp chức năng tương tự. `readelf` không phải trình phân tích tổng quát dành cho mọi định dạng nhị phân.

### 23.2. Phân biệt phần định nghĩa và tham chiếu trong `nm`

Trong một số đầu ra `nm` trên ELF:

- Ký hiệu như `T` thường biểu thị symbol trong vùng mã được định nghĩa theo cách công cụ phân loại.
- Ký hiệu `U` thường cho biết một symbol đang **undefined** trong object cần linker giải quyết.

Nhưng ký hiệu chính xác còn phụ thuộc toolchain, visibility, loại symbol và định dạng; không nên dựa vào một bảng chữ cái ngắn để tự phân tích mọi object phức tạp.

### 23.3. Debugger và thông tin dòng nguồn

Biên dịch với `-g` thường thêm thông tin hỗ trợ ánh xạ chỉ thị máy về vị trí nguồn. Trình gỡ lỗi như GDB/LLDB có thể đặt breakpoint, xem stack và biến.

Ở mức tối ưu cao, compiler có thể inline, đổi thứ tự hoặc loại một số biến trung gian; vì vậy kết quả debugger không nhất thiết phản ánh một–một cách các dòng C xuất hiện trong file.

### 23.4. Quan sát system call

Trên Linux, một công cụ như `strace` có thể cho thấy một số thao tác system call của tiến trình:

```bash
strace -o trace.log ./progress
```

Đây là lệnh minh họa; khi sử dụng thực tế, **log có thể chứa đường dẫn, đối số và dữ liệu nhạy cảm**. Bản trace có thể tốn chi phí và làm thay đổi thời gian chạy.

### 23.5. Cẩn trọng với binary không tin cậy

Một số công cụ chỉ phân tích metadata mà không cần chạy chương trình; một số cơ chế kiểm tra phụ thuộc, hook hoặc debugger có thể kích hoạt loader hay thực thi mã. **Không chạy một binary không rõ nguồn chỉ để «xem nó thiếu thư viện nào»**. Ưu tiên công cụ phân tích tĩnh và môi trường cách ly được thiết kế phù hợp.

## 24. Chẩn đoán lỗi: xác định đúng giai đoạn

Các giai đoạn khác nhau có những kiểu lỗi đặc trưng.

| Triệu chứng | Giai đoạn nghi ngờ | Hướng kiểm tra |
| --- | --- | --- |
| `expected ';'` hoặc token không hợp lệ | Tiền xử lý/biên dịch | Cú pháp nguồn và macro mở rộng |
| Kiểu tham số không tương thích | Phân tích ngữ nghĩa | Khai báo, định nghĩa, include và kiểu dữ liệu |
| `undefined reference to completion_ratio` | Liên kết | Có `progress.o`/thư viện định nghĩa hàm không? |
| `multiple definition` / duplicate symbol | Liên kết | Có đặt định nghĩa toàn cục sai trong header không? |
| `cannot find -l...` | Liên kết | Đường tìm thư viện và file phù hợp đích |
| Shared library missing / bad ELF interpreter | Nạp | Metadata phụ thuộc, loader, kiến trúc và đường nạp |
| `Exec format error` | Nạp/OS | Định dạng, ISA, kiểu artifact có phù hợp không? |
| `Permission denied` khi chạy | OS | Quyền file, filesystem, chính sách thực thi |
| Segmentation fault / access violation | Thời gian chạy | Truy cập bộ nhớ, lifetime, ABI, dữ liệu đầu vào |
| Trả sai tỷ lệ tiến độ | Logic/runtime | Kiểu phép chia, điều kiện biên, dữ liệu nghiệp vụ |
| Không thấy `printf` ngay | Runtime I/O | Buffer stdout, chuyển hướng và flush |
| Kết nối API timeout | I/O mạng | DNS, kết nối, máy chủ, timeout, quyền mạng |

Một lỗi phát sinh **trong thời gian chạy** không chứng minh trình biên dịch hoạt động sai. Ngược lại, việc biên dịch thành công không chứng minh chương trình không có lỗi logic hay an toàn bộ nhớ.

### 24.1. Một chiến lược khoanh vùng đơn giản

Khi công cụ thông báo lỗi, hỏi theo thứ tự:

1. File `.o` đã được tạo chưa?
2. Linker có tạo executable thành công không?
3. OS có nhận diện và nạp executable không?
4. Runtime có vào được logic ứng dụng hay dừng trước đó?
5. Nếu đã chạy, lỗi thuộc **dữ liệu, thuật toán, I/O hoặc quyền truy cập** nào?

Không chỉnh code nghiệp vụ để sửa một lỗi loader thiếu shared library; không tự cài thư viện mới để sửa một phép chia nguyên sai.

## 25. Kiểm chứng ví dụ từ đầu đến cuối

Với `progress.h`, `progress.c` và `main.c` của bài, ta có thể lập bảng dự đoán **trước khi chạy**:

| Bước | Điều cần tìm | Kỳ vọng |
| --- | --- | --- |
| Tiền xử lý `main.c` | Khai báo `completion_ratio` từ header | Có trong bản dịch sau include |
| Compile `main.c` | Thân hàm `completion_ratio` | **Không cần** hiện diện ở đây |
| Tạo `main.o` | Tham chiếu tới `completion_ratio` | Có thể chưa được giải quyết |
| Compile `progress.c` | Định nghĩa `completion_ratio` | Có trong object của nó |
| Link hai object | Giải quyết tham chiếu | Tìm thấy định nghĩa tương ứng |
| Load executable | Tạo môi trường chạy | Artifact đúng định dạng/phụ thuộc |
| Startup | Gọi `main` | Hàm tiến độ được gọi từ `main` |
| Tính toán | `(double)3 / (double)4` | `0.75` |
| Định dạng | `ratio * 100` và `%.1f%%` | `Progress: 75.0%` |
| Kết thúc | `return 0` | Thành công theo quy ước chương trình |

### 25.1. Thử thay đổi có chủ đích

**Thay đổi A:** bỏ `progress.o` khỏi lệnh link. Dự đoán: lỗi **undefined reference**, không phải chạy ra kết quả sai.

**Thay đổi B:** đổi dòng chia thành phép chia nguyên rồi ép sang `double` *sau khi chia*. Dự đoán: với 3 và 4, kết quả sai thành 0.0. Đây là lỗi **logic/kiểu phép toán**, không phải linker.

**Thay đổi C:** thử `completed=5` và `total=4`. Hàm `completion_ratio` trả 0, nhánh lỗi in thông báo và `main` trả mã lỗi 1. Đây là kiểm tra **hợp đồng nghiệp vụ** ở thời gian chạy.

**Thay đổi D:** tạo file executable cho một OS/ISA khác và cố chạy như native trên máy hiện tại. Dự đoán: có thể bị OS từ chối nạp hoặc cần lớp tương thích/giả lập; lỗi ở **nền tảng thực thi**, không phải nhất thiết là cú pháp C.

### 25.2. Vì sao cần giữ các bước độc lập trong tư duy?

Nếu chỉ có một nút **Run**, lập trình viên có thể nhầm:

- Compiler đã kiểm tra hàm, nên chắc chắn linker sẽ tìm được.
- Linker đã tạo file, nên OS chắc chắn nạp được.
- OS đã nạp, nên `main` chắc chắn chạy tới dòng cuối.
- `main` trả 0, nên kết quả nghiệp vụ chắc chắn đúng.

Không mệnh đề nào trong bốn mệnh đề đó là bảo đảm đầy đủ. Chúng là **những tầng kiểm tra khác nhau**, cần được kiểm thử/quan sát theo hợp đồng của từng tầng.

## 26. Hiệu năng: không chỉ tối ưu compiler

Một chương trình trải qua nhiều loại chi phí:

1. **Build time:** tiền xử lý, biên dịch, liên kết.
2. **Startup time:** OS/loader, nạp thư viện, khởi tạo runtime.
3. **CPU time:** thực hiện các phép toán và điều khiển.
4. **Memory cost:** bộ nhớ mã, dữ liệu, stack, heap, cache.
5. **I/O wait:** chờ tệp, mạng, DB hoặc thiết bị.

### 26.1. Chi phí build không đồng nghĩa chi phí chạy

Một mức tối ưu cao có thể làm **biên dịch lâu hơn** nhưng tạo code thực thi nhanh hơn cho một số workload. Một chương trình JIT có thể cần warm-up trong lúc chạy. Còn một binary native có thể khởi động nhanh nhưng vẫn chờ mạng rất lâu.

Đừng đánh giá «tốc độ ngôn ngữ» bằng cách cộng bừa thời gian compiler với thời gian thuật toán khi mục tiêu đo chỉ là throughput dịch vụ đang chạy; cũng đừng bỏ startup khi ứng dụng thuộc loại CLI gọi nhiều lần rất ngắn.

### 26.2. Big-O và chi phí hằng

Nếu mỗi truy vấn tiến độ duyệt tuần tự một list `n` bài học để tìm ID, thời gian xấu nhất cho `m` truy vấn có thể là `O(mn)`. Chuyển sang một cấu trúc tra cứu phù hợp như hash map/set có thể giảm nhiều công việc trung bình, đổi lại cần thêm bộ nhớ và cách duy trì dữ liệu.

Compiler có thể giúp tối ưu code sinh ra, nhưng việc chọn **thuật toán và cấu trúc dữ liệu đúng** thường quyết định bậc tăng trưởng.

### 26.3. I/O và DB có thể chi phối

Một phép tính tỷ lệ hoàn thành có thể rất rẻ, nhưng gọi DB 100 lần cho 100 bài có thể tốn hơn nhiều so với việc lấy dữ liệu theo lô hoặc truy vấn phù hợp.

Nếu cần cải thiện độ trễ API, hãy phân rã:

```text
Tổng thời gian phản hồi
  = thời gian ứng dụng xử lý
  + thời gian chờ I/O/DB/mạng
  + chi phí xếp hàng, lập lịch và các khoản khác
```

Đây là một cách phân loại đơn giản; trong hệ thống bất đồng bộ, các khoảng có thể **chồng lấp**, nên không phải lúc nào cũng cộng trực tiếp những phép đo độc lập. Cần đo trên đường thực tế của request.

### 26.4. Debug build và optimized build

Cờ `-O0 -g` trong ví dụ nhằm thuận tiện học và debug; build triển khai có thể dùng những lựa chọn khác. Một số lỗi **undefined behavior** trong C/C++ có thể biểu hiện khác giữa debug và optimized build.

**Đừng dựa vào hành vi của mã UB trong một bản build để khẳng định mã đó hợp lệ.** Cần tránh UB và dùng công cụ kiểm tra an toàn bộ nhớ khi thích hợp.

## 27. Bảo mật từ nguồn mã đến tiến trình đang chạy

Mỗi bước trong pipeline mở ra một nhóm rủi ro:

| Bước | Rủi ro ví dụ | Biện pháp phù hợp |
| --- | --- | --- |
| Nguồn mã và phụ thuộc | Mã độc, gói giả mạo | Review, nguồn tin cậy, quản lý dependency |
| Build | Script không đáng tin, toolchain bị thay | Quyền tối thiểu, môi trường build kiểm soát, provenance |
| Link | Liên kết thư viện sai phiên bản hoặc nguồn | Quy tắc chọn thư viện và phiên bản rõ |
| Load | Library search path hijacking | Quyền, cấu hình nạp và nguồn artifact đáng tin |
| Thực thi native | UAF, ghi ngoài biên, khai thác mã | Memory-safe design, compiler hardening, sanitizer, cập nhật |
| Runtime và OS | Quyền file/network quá rộng | Chạy quyền tối thiểu, sandbox phù hợp |
| I/O và dữ liệu | Dữ liệu đầu vào không tin cậy | Xác thực, phân quyền, giới hạn tài nguyên, mã hóa |

### 27.1. Cơ chế giảm thiểu, không phải thay thế kiểm tra

- **ASLR/PIE** giúp thay đổi bố trí địa chỉ khi chạy.
- **NX/DEP** hạn chế thực thi trực tiếp ở những trang dữ liệu không được phép.
- **Stack canaries** có thể phát hiện một số dạng hỏng stack.
- **RELRO** trên ELF có thể giúp bảo vệ một số cấu trúc relocation sau khi được khởi tạo phù hợp.
- **Code signing** ở các nền tảng áp dụng có thể hỗ trợ xác minh nguồn gốc/toàn vẹn theo chính sách.

Không cơ chế nào một mình bảo đảm không còn lỗi logic, UAF, SQL injection hoặc cấu hình quyền sai. Cần bảo vệ theo nhiều lớp và kiểm thử các luồng thực.

### 27.2. Build và run nên có quyền tách biệt

Một quy trình CI chạy compiler và script build có thể thực thi mã của phụ thuộc. Do đó, không nên cấp sẵn mọi bí mật production cho một job build nhận mã chưa được kiểm tra.

Executable chạy production cũng nên có quyền cần thiết, không mặc nhiên chạy với đặc quyền quản trị. Đây là một quyết định vận hành gắn với **vòng đời từ source đến tiến trình**.

## 28. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác hơn |
| --- | --- |
| «`cc main.c` chỉ biên dịch một bước» | Driver có thể thực hiện nhiều giai đoạn và cả link |
| «`#include` chèn mọi mã thư viện đã biên dịch» | Header thường cung cấp khai báo; định nghĩa cần từ object/thư viện |
| «Có file `.o` là chạy được» | Relocatable object thường cần linking và startup thích hợp |
| «Compiler biết mọi hàm ở mọi file» | Biên dịch độc lập có thể để lại tham chiếu cho linker |
| «Linker chỉ ghép file nối đuôi nhau» | Nó giải quyết symbol, relocation, layout và metadata |
| «Liên kết thành công thì mọi thư viện chắc chắn có lúc chạy» | Dynamic loader vẫn có thể gặp thiếu/sai phụ thuộc |
| «Link tĩnh nghĩa là executable không phụ thuộc OS» | Vẫn phụ thuộc ISA, ABI, OS và những dịch vụ runtime phù hợp |
| «Địa chỉ hàm luôn cố định trong tệp» | PIE/ASLR/dynamic relocation có thể quyết định vị trí khi chạy |
| «`main` là chỉ thị đầu tiên CPU chạy trong tiến trình» | Thường có loader/startup/runtime trước `main` |
| «Tệp executable và tiến trình là một» | File là artifact; tiến trình là phiên thực thi có trạng thái |
| «Section ELF chính là segment» | Section và segment phục vụ linker/loader với vai trò khác nhau |
| «Page fault luôn là lỗi gây crash» | OS có thể xử lý fault hợp lệ khi nạp trang theo nhu cầu |
| «CPU hiểu trực tiếp cú pháp Python/C» | CPU thực thi ISA; compiler/runtime biến đổi hoặc diễn giải mã |
| «JavaScript luôn thông dịch từng dòng» | Engine có nhiều chiến lược dịch và tối ưu |
| «Có JVM là không phụ thuộc nền tảng nào» | Cần JVM tương thích và phụ thuộc môi trường thích hợp |
| «`printf` = một system call ngay lập tức» | stdio có buffer và cơ chế flush |
| «Cùng CPU là chạy được cùng binary» | OS, ABI, loader và thư viện cũng phải phù hợp |
| «`-O3` luôn làm mọi chương trình nhanh hơn» | Hiệu quả tùy workload, compiler, kích thước mã và điều kiện |
| «Biên dịch không báo lỗi nghĩa là chương trình đúng» | Vẫn có thể sai logic, UB, lỗi bộ nhớ và I/O |

## 29. Bài tập tự luyện có đáp án gợi ý

### Bài 1 — Xếp đúng thứ tự

Cho các giai đoạn: **nạp**, **biên dịch**, **thực thi**, **liên kết**, **hợp dịch**, **tiền xử lý**. Hãy xếp theo một pipeline C native phổ biến.

**Đáp án:** tiền xử lý → biên dịch → hợp dịch → liên kết → nạp → thực thi. Những bước này có thể được công cụ kết hợp hoặc ẩn đi; thứ tự là sơ đồ khái niệm.

### Bài 2 — Header và file nguồn

`main.c` include `progress.h` và gọi `completion_ratio`. Vì sao chỉ biên dịch `main.c` rồi link một mình có thể gặp `undefined reference`?

**Đáp án:** header có **khai báo**, không chứa định nghĩa trong `progress.c`. Linker cần object/thư viện có định nghĩa phù hợp của hàm.

### Bài 3 — Lệnh `-c`

Lệnh `cc -c main.c -o main.o` có tạo executable dùng để chạy ngay không?

**Đáp án:** thường tạo relocatable object `main.o`, chưa phải executable hoàn chỉnh; còn cần linking với phần định nghĩa và runtime thích hợp.

### Bài 4 — Lỗi biên dịch hay lỗi liên kết?

Một file C thiếu dấu `;`. Một dự án khác đủ cú pháp nhưng có hai định nghĩa external của cùng một hàm. Hãy chỉ giai đoạn đáng nghi.

**Đáp án:** thiếu `;` là lỗi cú pháp ở bước dịch; trùng định nghĩa thường bị linker chẩn đoán khi ghép object.

### Bài 5 — Phân biệt `.text` và `.bss`

Vì sao một chương trình có mảng global zero-initialized lớn có thể chiếm dung lượng RAM khi chạy lớn hơn số byte tương ứng lưu trong executable?

**Đáp án:** vùng kiểu `.bss` có thể được mô tả bằng kích thước và khởi tạo zero trong ảnh tiến trình, không cần lưu đầy đủ số byte zero trong file.

### Bài 6 — Relocation

Compiler của `main.c` chưa biết nơi `completion_ratio` sẽ nằm trong output. Điều gì giúp nối lời gọi?

**Đáp án:** symbol và relocation metadata được xử lý khi linker bố trí output; một số địa chỉ động còn được loader giải quyết theo cơ chế nền tảng.

### Bài 7 — Tệp và tiến trình

Một file `./progress` được chạy ba lần độc lập. Có bao nhiêu tệp executable nguồn và có thể có bao nhiêu tiến trình đang hoạt động?

**Đáp án:** thường một artifact executable có thể khởi tạo **ba tiến trình riêng** nếu ba lần chạy còn đồng thời; chúng có trạng thái và không gian địa chỉ riêng theo OS.

### Bài 8 — `main` không phải điểm vào đầu tiên

Vì sao debugger có thể thấy startup/runtime code trước khi vào `main`?

**Đáp án:** loader chuyển điều khiển tới entry point và mã startup thích hợp để khởi tạo môi trường C, thư viện và thông tin cần thiết trước khi gọi `main`.

### Bài 9 — Lỗi shared library

Executable đã link thành công trên máy A, nhưng máy B báo thiếu shared library ngay khi chạy. Có chứng minh `main` đang sai không?

**Đáp án:** không. Đây là vấn đề phụ thuộc/loader/ABI khi nạp. Cần kiểm tra metadata thư viện, đường nạp, phiên bản và kiến trúc.

### Bài 10 — ABI và ISA

Hai máy cùng dùng x86-64, một chạy Windows, một chạy Linux. Có được suy ra mọi executable native từ máy thứ nhất chạy trực tiếp ở máy thứ hai không?

**Đáp án:** không. Ngoài ISA còn cần định dạng file, ABI, OS, loader và thư viện tương thích.

### Bài 11 — Python và compiler

Khi chạy `python main.py` trên CPython, có chắc CPU đọc trực tiếp cú pháp Python như chỉ thị máy không?

**Đáp án:** không. CPython phân tích/biên dịch mã nguồn thành biểu diễn nội bộ như bytecode, rồi thực thi bằng runtime; bản thân runtime chạy bằng mã máy phù hợp với nền tảng.

### Bài 12 — Java và bytecode

`javac` tạo file `.class`. File đó có phải luôn là mã máy CPU native chạy không cần JVM tương thích?

**Đáp án:** không. `.class` chứa bytecode và metadata theo mô hình JVM; cần môi trường thực thi phù hợp, hoặc một pipeline chuyển đổi khác theo công cụ hỗ trợ.

### Bài 13 — System call hay function call?

`printf` có tự đồng nghĩa mỗi ký tự in ra một system call không? Vì sao?

**Đáp án:** không. `printf` là hàm thư viện stdio, có thể đệm và gom dữ liệu trước khi gọi thao tác ghi do OS hỗ trợ.

### Bài 14 — Mã nguồn thay đổi một header

`main.c` và `progress.c` đều include `progress.h`. Nếu chữ ký trong header đổi, tại sao hệ thống build có thể cần dịch lại cả hai object?

**Đáp án:** cả hai translation unit phụ thuộc giao diện trong header. Dùng object cũ có thể giữ giả định kiểu/ABI không còn đúng.

### Bài 15 — Tối ưu thuật toán hay cờ compiler?

Một ứng dụng làm `m` lượt tìm tuyến tính trên list `n` phần tử, tốn `O(mn)`. Bật `-O3` có chứng minh được nó sẽ trở thành `O(m+n)` không?

**Đáp án:** không. Muốn đạt bậc trung bình gần `O(m+n)` theo mô hình hash phù hợp, cần đổi cấu trúc dữ liệu/cách truy vấn, chứ không chỉ đổi cờ tối ưu.

### Bài 16 — Phân biệt I/O và logic

Chương trình in 0% thay vì 75% khi tính `3/4`, dù executable tải và chạy bình thường. Bạn nên kiểm tra đầu tiên ở đâu?

**Đáp án:** logic phép chia và kiểu dữ liệu, nhất là **chia nguyên trước khi chuyển kiểu**. Đây là lỗi thuật toán/ngữ nghĩa thời gian chạy, không phải lỗi loader.

### Bài 17 — Bảo mật đường tìm thư viện

Một người đề nghị sửa lỗi không tìm thấy thư viện bằng cách thêm thư mục tải về không xác thực vào đường tìm thư viện của dịch vụ đặc quyền. Nguy cơ là gì?

**Gợi ý:** loader có thể nạp mã không đáng tin vào tiến trình, gây library hijacking. Cần xác minh nguồn, quyền thư mục và cấu hình triển khai.

### Bài 18 — Chọn công cụ quan sát

Một nhà phát triển muốn biết executable ELF yêu cầu shared library nào, symbol nào chưa giải quyết trong object và system call nào xuất hiện lúc chạy. Nêu nhóm công cụ phù hợp.

**Đáp án gợi ý:** `readelf` hoặc công cụ phân tích metadata ELF; `nm`/công cụ symbol; một công cụ system-call tracing như `strace` trên Linux khi được phép quan sát tiến trình. Không chạy binary không đáng tin chỉ để kiểm tra phụ thuộc.

### Bài 19 — Build tái lập

Hai máy lấy cùng commit mã nguồn nhưng sản phẩm nhị phân khác nhau. Liệt kê ít nhất bốn yếu tố có thể gây khác biệt.

**Đáp án:** phiên bản compiler/linker, cờ build, thư viện hệ thống, dependency, target ABI, đường dẫn/thời gian nhúng trong artifact, môi trường build hoặc những bước sinh mã không xác định.

### Bài 20 — Kết nối toàn bộ đường đi

Với lời gọi `completion_ratio(3u, 4u, &ratio)` trong `main.c`, hãy kể từ lúc file nguồn còn trên đĩa tới lúc terminal in ra `Progress: 75.0%`. Ở mỗi chặng, xác định thành phần chịu trách nhiệm.

**Gợi ý:** preprocessor đưa khai báo vào translation unit → compiler kiểm tra lời gọi và sinh mã/tham chiếu → assembler tạo object → linker tìm định nghĩa ở `progress.o`, liên kết runtime và tạo executable → OS/loader ánh xạ, nạp thư viện phù hợp → startup gọi `main` → CPU thực thi phép chia đã được sinh mã → stdio định dạng phần trăm → OS xử lý ghi tới stdout/terminal → chương trình kết thúc với trạng thái phù hợp.

## 30. Bảng kiểm hệ thống: từ source đến chương trình đáng tin cậy

1. **Nguồn:** các file, header, giao diện hàm và quy tắc ngôn ngữ đã nhất quán chưa?
2. **Tiền xử lý:** các macro, include guard và cờ biên dịch có chọn đúng mã cần dịch không?
3. **Biên dịch:** syntax/type diagnostics, warning và phiên bản chuẩn ngôn ngữ có được xem xét không?
4. **Object:** mỗi translation unit tạo artifact đúng target/ABI chưa?
5. **Symbol:** các định nghĩa và tham chiếu có hợp đồng chung, tránh trùng/thiếu không?
6. **Link:** object, thư viện và mã runtime cần thiết đã được nối đúng chưa?
7. **Liên kết động:** phụ thuộc shared library có tương thích và xuất hiện ở môi trường đích không?
8. **Định dạng:** ELF, PE hoặc Mach-O có phù hợp OS/ISA/ABI mục tiêu không?
9. **Loader:** các mapping, quyền và cơ chế nạp động có được thiết lập hợp lệ không?
10. **Startup:** tham số, biến môi trường và các khởi tạo runtime có đúng hợp đồng không?
11. **Memory:** stack, heap, vòng đời dữ liệu và quyền truy cập đã được kiểm tra chưa?
12. **CPU:** thuật toán có tận dụng cấu trúc dữ liệu phù hợp, tránh UB và truy cập sai không?
13. **I/O:** buffering, đường tệp, kết nối mạng và lỗi hệ thống đã được xử lý đúng chưa?
14. **Bảo mật:** phụ thuộc, build, thư viện nạp và quyền tiến trình có nguồn gốc rõ chưa?
15. **Kiểm thử:** đã kiểm tra kết quả nghiệp vụ, trường hợp biên và các đường thất bại chưa?
16. **Quan sát:** debugger, symbol, log, metric và công cụ OS có hỗ trợ tìm nguyên nhân khi lỗi không?
17. **Tái lập:** toolchain, cờ build, artifact và phụ thuộc đã được ghi nhận chưa?
18. **Khả chuyển:** việc chạy trên máy khác đã được kiểm tra bằng môi trường đích thực tế chưa?
19. **Hiệu năng:** đã tách build/startup/CPU/I/O, đo trên workload phù hợp chưa?
20. **Bảo trì:** khi thay một header, thư viện hoặc runtime, có biết module nào phải build/test lại không?

## 31. Tổng kết: phân biệt các tầng để giải thích chương trình đúng

**Biên dịch** chuyển mã nguồn theo quy tắc ngôn ngữ thành biểu diễn thấp hơn; **hợp dịch** tạo mã máy và metadata object theo ISA/định dạng mục tiêu; **liên kết** ghép định nghĩa, tham chiếu, thư viện và relocation; **nạp** tạo điều kiện chạy trong tiến trình; **runtime/startup** chuẩn bị và gọi mã ứng dụng; **CPU** thực thi chỉ thị trong sự phối hợp với **bộ nhớ và OS**.

Không giai đoạn nào một mình bảo đảm chương trình đúng: syntax hợp lệ chưa chứng minh symbol tồn tại, linker thành công chưa chứng minh loader tìm được thư viện, loader vào `main` chưa chứng minh thuật toán cho kết quả đúng, và kết quả đúng trên một máy chưa chứng minh khả chuyển, an toàn hay hiệu năng đủ tốt.

Điểm tựa của tư duy khoa học máy tính là **giữ rõ hợp đồng ở mỗi tầng**: kiểu và hành vi ở cấp ngôn ngữ, symbol/ABI ở cấp nhị phân, ánh xạ bộ nhớ/quyền ở cấp OS, cùng tính đúng và độ phức tạp ở cấp thuật toán. Khi thay đổi ngôn ngữ hoặc runtime, đường đi kỹ thuật có thể khác, nhưng phương pháp phân tách trách nhiệm vẫn giúp ta học, gỡ lỗi và thiết kế những hệ thống chạy đáng tin cậy.

**Ghi nhớ:** **mã nguồn không được CPU thực thi trực tiếp như văn bản**. Trong pipeline native thông dụng, chương trình đi qua **tiền xử lý → biên dịch → hợp dịch → liên kết → nạp → thực thi**; với bytecode, interpreter và JIT, các bước dịch có thể xuất hiện ở những vị trí khác. Hãy phân biệt **source, object, executable, process, runtime, OS và ISA**, tìm lỗi ở đúng giai đoạn, rồi kết hợp kiểm thử, quản lý phụ thuộc, bảo vệ bộ nhớ và đo hiệu năng để xây dựng phần mềm có thể vận hành thực tế.
