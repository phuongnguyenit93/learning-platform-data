# Ký hiệu, phân giải ký hiệu, định vị lại và lỗi liên kết

Một chương trình C hoặc C++ thường được chia thành nhiều tệp nguồn. Trình biên dịch có thể dịch từng tệp thành một tệp đối tượng (object file) riêng, nhưng các lời gọi hàm và biến toàn cục trong những tệp khác nhau vẫn phải được kết nối thành một chương trình hoàn chỉnh. Công việc đó thuộc về **trình liên kết (linker)**.

Để kết nối các phần của chương trình, linker cần biết một tên trong mã nguồn đại diện cho hàm hoặc dữ liệu nào, định nghĩa của nó nằm ở tệp đối tượng hay thư viện nào, và địa chỉ cuối cùng của nó sẽ là bao nhiêu. Ba khái niệm cốt lõi là **symbol (ký hiệu)**, **symbol resolution (phân giải ký hiệu)** và **relocation (định vị lại)**. Khi một bước không thành công, linker có thể báo lỗi như `undefined reference`, `multiple definition` hoặc lỗi relocation.

## 1. Từ tệp nguồn đến tệp thực thi

Quá trình xây dựng một chương trình nhiều tệp thường gồm các bước:

1. Tiền xử lý mã nguồn, mở rộng macro và xử lý các chỉ thị `#include`.
2. Biên dịch từng translation unit thành mã máy và dữ liệu trong tệp đối tượng.
3. Liên kết các tệp đối tượng với nhau và với thư viện cần thiết.
4. Tạo executable hoặc shared library với bố cục địa chỉ và các thông tin liên kết phù hợp.
5. Khi chạy, loader của hệ điều hành nạp chương trình; nếu có thư viện dùng chung, dynamic linker có thể tiếp tục nạp thư viện và giải quyết các ký hiệu động.

```mermaid
flowchart TD
    A[main.c] --> P1[Tiền xử lý và biên dịch]
    B[math.c] --> P2[Tiền xử lý và biên dịch]
    C[io.c] --> P3[Tiền xử lý và biên dịch]
    P1 --> O1[main.o]
    P2 --> O2[math.o]
    P3 --> O3[io.o]
    O1 --> L[Linker]
    O2 --> L
    O3 --> L
    LIB[Thư viện] --> L
    L --> EXE[Executable hoặc shared library]
    EXE --> LD[Loader và dynamic linker]
    LD --> RUN[Chương trình đang chạy]
```

Mỗi tệp `.c` được biên dịch độc lập thường tạo thành một **translation unit**. Trình biên dịch có thể kiểm tra cú pháp và kiểu dữ liệu trong translation unit hiện tại, nhưng thường chưa biết định nghĩa của mọi hàm được gọi ở tệp khác. Linker xử lý các tham chiếu còn lại sau khi đã có các tệp đối tượng và thư viện đầu vào.

## 2. Symbol là gì?

**Symbol (ký hiệu)** là tên mà công cụ biên dịch và liên kết dùng để nhận diện một thực thể trong chương trình, chẳng hạn hàm, biến toàn cục, dữ liệu tĩnh hoặc một điểm vào đặc biệt. Ví dụ, trong đoạn mã:

```c
int total = 0;

int add(int a, int b) {
    return a + b;
}
```

`total` và `add` là các tên có thể xuất hiện trong bảng ký hiệu của tệp đối tượng. Trình biên dịch và linker dùng thông tin này để kết nối nơi định nghĩa với nơi tham chiếu.

Một symbol thường có các thuộc tính như:

- **Tên:** tên ký hiệu, hoặc tên đã được biến đổi (mangled name) trong một số ngôn ngữ như C++.
- **Giá trị (value):** thường là địa chỉ hoặc offset tương đối tới thực thể, tùy loại tệp và loại symbol.
- **Kích thước (size):** kích thước dữ liệu hoặc hàm nếu định dạng cung cấp.
- **Loại (type):** ví dụ function, object, section hoặc loại đặc biệt khác.
- **Binding:** quy định phạm vi liên kết như local, global hoặc weak trong định dạng ELF.
- **Visibility:** quy định symbol có thể được nhìn thấy hoặc xuất ra ngoài phạm vi nào, đặc biệt với shared library.
- **Section index:** cho biết symbol thuộc section nào, hoặc là trạng thái đặc biệt như undefined.

Trong tệp đối tượng ELF, thông tin symbol thường nằm trong `.symtab` cùng chuỗi tên `.strtab`. Với chương trình hoặc thư viện dùng liên kết động, `.dynsym` chứa tập ký hiệu phục vụ dynamic linker; `.dynstr` chứa tên tương ứng. Một executable đã strip có thể không còn `.symtab` đầy đủ, nhưng vẫn giữ các thông tin động cần thiết để chạy.

### Symbol được định nghĩa và symbol chưa được định nghĩa

Một symbol **defined** có định nghĩa trong tệp đối tượng hiện tại. Một symbol **undefined** là tên được tham chiếu nhưng định nghĩa sẽ được cung cấp từ một tệp đối tượng hoặc thư viện khác.

Ví dụ, `main.c` gọi `add()` nhưng không định nghĩa hàm đó:

```c
/* main.c */
int add(int a, int b);

int main(void) {
    return add(2, 3);
}
```

Trong `main.o`, symbol `add` là undefined. Nếu `math.o` định nghĩa hàm `add`, linker có thể kết nối tham chiếu đó với định nghĩa trong `math.o`.

## 3. Bảng ký hiệu (symbol table)

Tệp đối tượng chứa bảng ký hiệu để mô tả những tên mà nó định nghĩa hoặc tham chiếu. Bảng này không phải bảng biến của chương trình ở thời điểm chạy; nó là metadata phục vụ công cụ liên kết và, trong một số trường hợp, gỡ lỗi.

Một cách nhìn đơn giản:

| Symbol | Tệp đối tượng | Trạng thái | Ý nghĩa |
| --- | --- | --- | --- |
| `main` | `main.o` | Defined | Hàm được định nghĩa trong tệp này. |
| `add` | `main.o` | Undefined | Hàm được gọi nhưng định nghĩa ở nơi khác. |
| `total` | `math.o` | Defined | Biến toàn cục được định nghĩa trong tệp này. |
| `printf` | `main.o` | Undefined | Hàm thư viện C được cung cấp khi liên kết với thư viện phù hợp. |

Linker so sánh tên và thuộc tính của các symbol để xác định định nghĩa nào đáp ứng tham chiếu. Trong C, tên symbol ở cấp liên kết thường gần với tên hàm hoặc biến trong mã nguồn. Trong C++, tên có thể được **name mangling** để mã hóa namespace, lớp, kiểu tham số và các thông tin khác; do đó một hàm có tên `process` có thể xuất hiện trong symbol table dưới dạng tên dài, khó đọc hơn.

## 4. Phạm vi liên kết: local, global và weak

Trong ELF, thuộc tính binding của symbol ảnh hưởng đến cách linker xử lý tên đó:

- **Local:** chỉ có ý nghĩa trong tệp đối tượng chứa symbol. Symbol local cùng tên ở tệp khác không xung đột với nó.
- **Global:** có thể được dùng để đáp ứng tham chiếu từ các tệp đối tượng khác.
- **Weak:** là định nghĩa hoặc tham chiếu có mức ưu tiên đặc biệt; một định nghĩa global mạnh thường được ưu tiên hơn định nghĩa weak cùng tên.

Trong C, từ khóa `static` ở phạm vi tệp tạo internal linkage cho hàm hoặc biến. Tên đó chỉ được dùng trong translation unit hiện tại:

```c
/* counter.c */
static int local_count = 0;

static void increment_local(void) {
    ++local_count;
}
```

Một biến hoặc hàm ở phạm vi tệp không có `static` thường có external linkage, trừ khi có quy tắc ngôn ngữ khác áp dụng. Các tệp khác có thể khai báo tên đó để tham chiếu tới định nghĩa.

### Khai báo `extern` và định nghĩa

Khai báo cho trình biên dịch biết tên và kiểu của thực thể. Định nghĩa cung cấp thực thể thực tế và thường cấp phát lưu trữ cho đối tượng hoặc cung cấp phần thân hàm.

```c
/* settings.h */
extern int retry_limit;   /* khai báo, không tạo định nghĩa */

/* settings.c */
int retry_limit = 5;      /* một định nghĩa */
```

Các tệp khác có thể include `settings.h` và dùng `retry_limit`. Chỉ một translation unit nên chứa định nghĩa biến toàn cục thông thường này. Nếu đặt `int retry_limit = 5;` trực tiếp trong header rồi include ở nhiều tệp, linker có thể báo multiple definition.

Với hàm, header thường chứa prototype và một tệp `.c` chứa phần thân hàm. Định nghĩa hàm không có quy tắc cho phép lặp lại đặt trong header rồi được include ở nhiều translation unit có thể tạo nhiều định nghĩa trùng lặp. Trong C++, hàm `inline` và template thường được định nghĩa trong header theo quy tắc ODR của ngôn ngữ; không nên áp dụng cảnh báo về định nghĩa trùng cho các trường hợp này một cách máy móc. Trong C, hàm `static` trong header tạo một bản riêng có internal linkage ở mỗi translation unit; cách này có thể hợp lệ nhưng cần chủ ý về mã sinh ra và trạng thái riêng.

## 5. Symbol resolution: linker tìm định nghĩa như thế nào?

**Symbol resolution (phân giải ký hiệu)** là quá trình linker tìm một định nghĩa phù hợp cho mỗi tham chiếu tới symbol chưa được định nghĩa. Về khái niệm, linker:

1. Đọc symbol table của các tệp đối tượng đầu vào.
2. Thu thập các định nghĩa symbol có thể được xuất ra để liên kết.
3. Tìm định nghĩa phù hợp cho từng tham chiếu undefined.
4. Kiểm tra các định nghĩa xung đột, quy tắc binding và những ràng buộc định dạng/kiến trúc.
5. Ghi nhận địa chỉ hoặc thông tin cần thiết để bước relocation cập nhật các vị trí tham chiếu.

Ví dụ, `main.o` tham chiếu `add`, còn `math.o` định nghĩa `add`. Linker ghép tham chiếu ở `main.o` với định nghĩa ở `math.o`. Sau đó, nó có thể thay placeholder trong mã máy của `main.o` bằng địa chỉ hoặc độ lệch thích hợp để lệnh gọi đi tới hàm `add`.

### Ví dụ nhiều tệp C

```c
/* math_utils.h */
#ifndef MATH_UTILS_H
#define MATH_UTILS_H

int add(int a, int b);

#endif
```

```c
/* math_utils.c */
#include "math_utils.h"

int add(int a, int b) {
    return a + b;
}
```

```c
/* main.c */
#include "math_utils.h"

int main(void) {
    return add(2, 3) == 5 ? 0 : 1;
}
```

Biên dịch và liên kết:

```bash
cc -Wall -Wextra -c main.c -o main.o
cc -Wall -Wextra -c math_utils.c -o math_utils.o
cc main.o math_utils.o -o demo
./demo
```

Hai lệnh `-c` tạo object file mà chưa liên kết thành executable. Lệnh cuối đưa cả hai object file vào linker, cho phép linker tìm định nghĩa `add` và tạo chương trình `demo`.

Nếu bỏ `math_utils.o`:

```bash
cc main.o -o demo
```

linker không tìm thấy định nghĩa `add` và thường báo `undefined reference to 'add'` trên hệ GNU toolchain.

## 6. Thư viện tĩnh và thứ tự liên kết

Định nghĩa symbol có thể đến từ object file riêng, thư viện tĩnh hoặc thư viện dùng chung.

**Thư viện tĩnh** thường là một archive chứa nhiều object file, ví dụ `libmath.a`. Linker có thể lấy những object member cần thiết để giải quyết các symbol chưa được đáp ứng. Với GNU `ld`, thư viện archive truyền thống thường được xử lý theo thứ tự xuất hiện trên dòng lệnh: tại thời điểm gặp archive, linker tìm các member cần thiết cho những tham chiếu đang chưa được giải quyết.

Vì vậy, thứ tự thường dùng là đặt object file và thư viện phụ thuộc trước thư viện cung cấp định nghĩa:

```bash
cc main.o -lmath -o demo
```

Nếu `libmath.a` lại phụ thuộc `libsupport.a`, thứ tự thường là:

```bash
cc main.o -lmath -lsupport -o demo
```

Quy tắc cụ thể có thể khác với linker khác hoặc khi dùng group option, whole-archive hay cơ chế liên kết khác. Khi gặp undefined reference dù thư viện đã có mặt, hãy kiểm tra cả đường dẫn thư viện và thứ tự các đối số.

**Thư viện dùng chung** (shared library, như `.so` trên Linux) thường được liên kết để chương trình tham chiếu tới symbol động. Executable lưu thông tin phụ thuộc và dynamic symbol cần thiết; khi chạy, dynamic linker tìm và nạp thư viện tương ứng.

## 7. Relocation: cập nhật địa chỉ sau khi bố trí mã và dữ liệu

Khi biên dịch một tệp nguồn riêng lẻ, compiler chưa biết chắc linker sẽ đặt section mã và dữ liệu ở địa chỉ cuối cùng nào. Vì vậy, mã máy trong object file có thể chứa các trường địa chỉ tạm thời hoặc giá trị chưa hoàn chỉnh.

**Relocation (định vị lại)** là quá trình linker hoặc dynamic linker cập nhật những vị trí cần tham chiếu tới symbol sau khi đã xác định vị trí của chúng. Một **relocation entry** thường mô tả:

- Vị trí cần cập nhật trong section hoặc vùng mã/dữ liệu.
- Loại relocation, xác định cách tính giá trị cần ghi.
- Symbol được tham chiếu.
- Addend (hằng số cộng thêm), nếu loại relocation và định dạng lưu trữ cung cấp.

Trong ELF, các section relocation thường có tên như `.rel.text`, `.rela.text` hoặc các section relocation khác tùy kiến trúc và object file. Relocation entry trỏ tới symbol table để linker biết tên nào cần được phân giải.

### Ví dụ: lời gọi hàm ở tệp khác

Giả sử `main.o` chứa lệnh gọi `add()`. Compiler biết có một symbol tên `add` nhưng chưa biết địa chỉ cuối cùng của hàm. Object file có thể chứa một relocation entry tại trường địa chỉ/độ lệch của lệnh gọi, tham chiếu tới symbol `add`.

Khi linker đặt hàm `add` vào executable, nó tính giá trị cần ghi vào trường tham chiếu theo loại relocation của kiến trúc. Lệnh gọi trong `main` sau đó có thể chuyển điều khiển tới đúng địa chỉ của `add`.

### Công thức relocation khái quát

Ký hiệu thường dùng trong mô tả relocation:

- `S`: địa chỉ của symbol sau khi phân giải.
- `A`: addend, hằng số cộng thêm.
- `P`: địa chỉ của vị trí chứa trường cần relocation.

Một số dạng relocation phổ biến có thể được mô tả khái quát như sau:

| Dạng | Công thức minh họa | Ý nghĩa |
| --- | --- | --- |
| Absolute | `S + A` | Ghi địa chỉ hoặc giá trị tuyệt đối liên quan tới symbol. |
| PC-relative | `S + A - P` | Ghi độ lệch từ vị trí tham chiếu tới symbol. |

Đây là công thức minh họa cho các dạng thường gặp; công thức chính xác, độ rộng trường, quy tắc signed/unsigned và cách xác định `P` phụ thuộc kiến trúc CPU, ABI và loại relocation cụ thể. Ví dụ, lệnh gọi tương đối trên một số kiến trúc dùng độ lệch từ địa chỉ lệnh kế tiếp thay vì đúng địa chỉ byte của trường relocation.

Relocation không chỉ xuất hiện ở lệnh gọi hàm. Nó cũng có thể cập nhật địa chỉ biến toàn cục, con trỏ tới dữ liệu, bảng hàm, địa chỉ literal hoặc các cấu trúc khác cần tham chiếu giữa những section.

## 8. Static relocation và dynamic relocation

Trong **liên kết tĩnh (static linking)**, linker giải quyết các tham chiếu có thể giải quyết tại thời điểm build, bố trí section và áp dụng relocation để tạo executable hoặc thư viện. Nếu toàn bộ mã thư viện được nhúng từ archive tĩnh, chương trình có thể không cần thư viện đó khi chạy, dù vẫn có thể phụ thuộc vào các thành phần runtime khác của hệ thống.

Trong **liên kết động (dynamic linking)**, executable có thể tham chiếu tới symbol được cung cấp bởi shared library. Một số relocation được dynamic linker xử lý khi chương trình nạp; một số lời gọi hàm có thể được phân giải trễ (lazy binding) khi hàm được gọi lần đầu, nếu cấu hình và nền tảng cho phép.

Trên ELF, hai cấu trúc thường gặp là:

- **GOT (Global Offset Table):** bảng chứa địa chỉ hoặc giá trị được dùng để truy cập symbol toàn cục/dữ liệu và một số tham chiếu cần địa chỉ được cập nhật khi nạp.
- **PLT (Procedure Linkage Table):** các stub phục vụ lời gọi hàm qua shared library; PLT có thể chuyển tới dynamic linker để phân giải symbol rồi cập nhật trạng thái cho các lần gọi sau.

GOT và PLT giúp mã chương trình tham chiếu tới symbol động mà không cần biết trước địa chỉ thư viện trong từng lần chạy. Cách triển khai chi tiết phụ thuộc kiến trúc, ABI, linker và các tùy chọn như eager binding hoặc lazy binding.

```mermaid
flowchart TD
    A[Executable có dynamic symbol và relocation] --> B[Loader nạp executable]
    B --> C[Dynamic linker tìm shared libraries]
    C --> D[Ánh xạ thư viện vào không gian địa chỉ]
    D --> E[Phân giải dynamic symbols]
    E --> F[Áp dụng dynamic relocations]
    F --> G[Khởi chạy chương trình]
    G --> H[Lời gọi qua PLT/GOT nếu được dùng]
```

## 9. Các lỗi liên kết thường gặp

### `undefined reference` hoặc `undefined symbol`

Linker không tìm thấy định nghĩa phù hợp cho symbol được tham chiếu. Các nguyên nhân thường gặp:

- Quên đưa object file chứa định nghĩa vào lệnh liên kết.
- Quên liên kết thư viện cần thiết hoặc dùng sai đường dẫn.
- Thứ tự thư viện không phù hợp với quy tắc của linker.
- Tên hoặc kiểu hàm không khớp, đặc biệt khi trộn C và C++ mà không xử lý name mangling.
- Symbol có internal linkage (`static`) hoặc visibility không cho phép tham chiếu từ bên ngoài.
- Thư viện được chọn không chứa phiên bản symbol mong muốn.

Nếu lỗi xuất hiện lúc build, thường là static linker không giải quyết được tham chiếu. Nếu lỗi xuất hiện khi chạy với thông báo dynamic linker không tìm thấy symbol, hãy kiểm tra shared library thực tế được nạp, phiên bản ABI, symbol export và đường dẫn thư viện.

### `multiple definition` hoặc duplicate symbol

Có nhiều định nghĩa mạnh cùng tên trong các object file hoặc thư viện đầu vào. Nguyên nhân phổ biến là đặt định nghĩa biến toàn cục trong header được include ở nhiều tệp, hoặc định nghĩa cùng một hàm ở nhiều translation unit.

Cách sửa thường là giữ một định nghĩa trong đúng một tệp nguồn, đưa khai báo `extern` hoặc prototype vào header, rồi include header từ các nơi cần dùng.

### `cannot find -l...`

Linker không tìm thấy thư viện được yêu cầu theo tên. Kiểm tra tên thư viện, thư mục tìm kiếm (`-L`), kiến trúc của thư viện và cách cài đặt gói phát triển. Tên `-lmath` thường tìm một file theo quy ước như `libmath.so` hoặc `libmath.a`, tùy nền tảng và tùy chọn linker.

### Relocation truncated, out of range hoặc relocation không hỗ trợ

Giá trị cần ghi vào trường relocation không vừa độ rộng hoặc không thỏa ràng buộc của loại relocation. Ví dụ, một lệnh nhảy tương đối có miền độ lệch giới hạn nhưng symbol đích nằm quá xa. Cũng có thể object file được tạo cho kiến trúc hoặc ABI không tương thích với linker/đích đang dùng.

Hướng xử lý phụ thuộc kiến trúc: chọn code model phù hợp, dùng tùy chọn biên dịch/liên kết tương thích, bố trí section phù hợp hoặc sửa cách truy cập symbol theo yêu cầu của nền tảng. Không nên chỉ thêm một cờ linker bất kỳ khi chưa biết loại relocation gây lỗi.

### Không tương thích kiến trúc hoặc ABI

Một object file 32-bit không thể luôn được liên kết trực tiếp với object file 64-bit; tương tự, object file cho kiến trúc CPU khác hoặc ABI khác có thể không tương thích. Hãy kiểm tra định dạng, class, machine, calling convention, kiểu dữ liệu và phiên bản thư viện.

## 10. Công cụ kiểm tra symbol và relocation

Trên hệ thống ELF/Linux, một số công cụ hữu ích gồm:

| Công cụ | Mục đích |
| --- | --- |
| `nm file.o` | Liệt kê symbol; thường hiển thị `U` cho undefined và ký hiệu khác cho định nghĩa. |
| `nm -C file.o` | Demangle tên symbol C++ để dễ đọc. |
| `readelf -Ws file.o` | Xem symbol table và các thuộc tính như binding, type, visibility, section index. |
| `readelf -r file.o` | Xem relocation entries. |
| `objdump -dr file.o` | Xem disassembly cùng thông tin relocation gần lệnh máy. |
| `readelf -d app` | Xem dynamic section và thông tin phụ thuộc thư viện. |

Ví dụ:

```bash
nm main.o
readelf -Ws main.o
readelf -r main.o
objdump -dr main.o
```

Nếu `nm main.o` hiển thị `U add`, đó là dấu hiệu `main.o` đang tham chiếu tới symbol `add` nhưng chưa định nghĩa nó trong tệp này. Sau khi liên kết với `math_utils.o`, symbol đó có thể được giải quyết.

Khi linker báo lỗi, nên xác định tên symbol bị lỗi trước, tìm tệp nào tham chiếu và tệp nào định nghĩa nó, rồi kiểm tra binding, visibility, kiến trúc và relocation. Cách này giúp khoanh vùng nguyên nhân thay vì đoán từ dòng lệnh build dài.

## 11. Quy trình chẩn đoán một lỗi liên kết

Giả sử build báo:

```text
undefined reference to `add'
```

Có thể xử lý theo trình tự:

1. **Xác nhận có định nghĩa:** tìm hàm `add` trong các tệp nguồn và xác định tệp nào thực sự biên dịch định nghĩa đó.
2. **Kiểm tra object file:** dùng `nm math_utils.o` để xác nhận symbol được xuất ra; dùng `nm main.o` để xác nhận tham chiếu đang là undefined.
3. **Kiểm tra lệnh liên kết:** bảo đảm `math_utils.o` hoặc thư viện chứa nó có trong lệnh cuối.
4. **Kiểm tra thứ tự archive:** nếu định nghĩa nằm trong `.a`, đặt thư viện sau object file đang cần symbol theo quy tắc linker.
5. **Kiểm tra linkage và visibility:** xác nhận định nghĩa không bị giới hạn bởi `static` hoặc visibility ẩn ngoài dự kiến.
6. **Kiểm tra ngôn ngữ và ABI:** nếu một phía là C++ và phía kia là C, bảo đảm tên symbol được xuất theo quy ước tương thích, ví dụ dùng `extern "C"` cho giao diện C khi cần.
7. **Liên kết lại và kiểm tra executable:** xác nhận linker không còn báo lỗi và chương trình nạp được các thư viện cần thiết.

Nếu lỗi là duplicate symbol, hãy tìm tất cả các định nghĩa thay vì chỉ tìm nơi gọi. Nếu lỗi là relocation out of range, cần xem loại relocation và kiến trúc trong thông báo hoặc output `readelf`/`objdump`.

## 12. Những điểm cần nhớ khi làm việc với C và C++

- Header thường chứa khai báo, kiểu dữ liệu, macro và inline function; định nghĩa biến toàn cục thông thường nên đặt trong một tệp nguồn.
- `extern` thường khai báo một symbol có định nghĩa ở nơi khác; nó không tự tạo định nghĩa cho biến.
- `static` ở phạm vi tệp tạo internal linkage trong C, nên symbol không được dùng như một định nghĩa global từ tệp khác.
- C++ name mangling mã hóa thông tin kiểu và phạm vi tên; hai hàm cùng tên nhưng khác tham số có thể là hai symbol khác nhau.
- `extern "C"` trong C++ yêu cầu linkage theo quy ước C cho khai báo được bọc, thường dùng để tạo giao diện gọi từ C hoặc tương thích ABI C.
- Linker thường không kiểm tra đầy đủ tính tương thích kiểu giữa mọi định nghĩa và khai báo ở các translation unit; header dùng chung giúp giảm nguy cơ khai báo không khớp.
- Static linking và dynamic linking khác nhau về thời điểm phân giải và cách cung cấp mã thư viện; cả hai vẫn cần giải quyết tham chiếu symbol và áp dụng relocation thích hợp.

## Ghi nhớ

- Symbol là tên đại diện cho hàm, biến hoặc thực thể mà công cụ biên dịch/liên kết cần nhận diện.
- Symbol table mô tả symbol được định nghĩa hoặc tham chiếu; undefined symbol có thể được cung cấp bởi object file hay thư viện khác.
- Symbol resolution tìm định nghĩa phù hợp cho từng tham chiếu; binding và visibility ảnh hưởng đến việc một định nghĩa có thể được dùng hay không.
- Relocation cập nhật trường địa chỉ hoặc độ lệch trong mã/dữ liệu sau khi linker biết vị trí của symbol và section.
- Static linker thường xử lý symbol và relocation khi build; dynamic linker tiếp tục xử lý symbol động và relocation khi nạp hoặc trong quá trình chạy.
- `undefined reference` thường chỉ thiếu định nghĩa phù hợp; `multiple definition` thường có nhiều định nghĩa trùng; relocation out of range phản ánh ràng buộc về địa chỉ hoặc độ rộng trường.
- Dùng `nm`, `readelf` và `objdump` để xác định symbol nào đang undefined, định nghĩa nằm ở đâu và relocation nào cần xử lý.
