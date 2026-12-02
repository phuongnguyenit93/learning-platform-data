# Lần theo một chương trình từ biên dịch, liên kết đến không gian địa chỉ

Khi chạy một chương trình C, CPU không đọc trực tiếp các dòng mã nguồn mà lập trình viên viết. Mã nguồn được tiền xử lý, biên dịch và hợp dịch thành các tệp đối tượng; linker kết hợp các tệp này và thư viện thành một tệp thực thi; hệ điều hành cùng bộ nạp động thiết lập chương trình trong không gian địa chỉ ảo của một tiến trình. Mỗi giai đoạn tạo ra một dạng dữ liệu khác nhau và để lại dấu vết có thể kiểm tra.

Bài thực hành tích hợp này thuộc module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, kết nối kiến thức về biểu diễn lệnh máy, CPU, bộ nhớ, lưu trữ, mạng và hệ điều hành. Ta sẽ xây dựng một chương trình C nhỏ trên Linux, lần theo các tạo tác từ mã nguồn đến tệp ELF, rồi quan sát các vùng nhớ khi chương trình đang chạy. Mục tiêu là giải thích được một địa chỉ hoặc một lỗi xuất hiện ở giai đoạn nào và vì sao.

## 1. Mục tiêu và mô hình cần theo dõi

Sau khi hoàn thành, người học có thể:

- Phân biệt tiền xử lý, biên dịch, hợp dịch và liên kết qua đầu vào, đầu ra của từng bước.
- Đọc symbol table và relocation để giải thích cách các tệp đối tượng tham chiếu đến nhau.
- Phân biệt section trong tệp với segment mà hệ điều hành ánh xạ vào bộ nhớ.
- Theo dõi cách kernel và dynamic linker nạp chương trình, thư viện và khởi tạo tiến trình.
- Nhận diện các vùng mã, dữ liệu, heap, stack và thư viện trong không gian địa chỉ ảo.
- Dùng công cụ dòng lệnh để khoanh vùng lỗi build, lỗi liên kết và lỗi khi nạp chương trình.

Ta dùng Linux với GCC, binutils và định dạng ELF. Các lệnh có thể chạy trên máy Linux thật hoặc môi trường Linux như WSL. Tên section, lệnh disassemble và chi tiết ABI có thể khác theo kiến trúc; ví dụ về relocation cụ thể sẽ được hiểu theo toolchain tạo ra tệp.

```mermaid
flowchart TD
    A["Mã nguồn C và header"] --> B["Tiền xử lý"]
    B --> C["Biên dịch thành mã hợp dịch"]
    C --> D["Hợp dịch thành tệp đối tượng"]
    D --> E["Liên kết tệp đối tượng và thư viện"]
    E --> F["Tệp thực thi ELF"]
    F --> G["Kernel tạo ảnh tiến trình và ánh xạ segment"]
    G --> H["Dynamic linker nạp thư viện và relocation"]
    H --> I["Runtime khởi động rồi gọi main"]
    I --> J["CPU thực thi trong không gian địa chỉ ảo"]
```

Đây là mô hình điển hình cho chương trình C native liên kết động. Một số toolchain tích hợp assembler; chương trình liên kết tĩnh không cần dynamic linker để nạp thư viện dùng chung; chương trình dùng bytecode hoặc JIT có chuỗi thực thi khác.

## 2. Tạo chương trình mẫu gồm nhiều đơn vị dịch

Chương trình có ba tệp. `math_ops.h` khai báo hàm `add`; `math_ops.c` định nghĩa hàm; `main.c` gọi hàm đó và in địa chỉ của một số đối tượng nằm ở các vùng nhớ khác nhau.

**Tệp `math_ops.h`:**

```c
#ifndef MATH_OPS_H
#define MATH_OPS_H

int add(int left, int right);

#endif
```

**Tệp `math_ops.c`:**

```c
#include "math_ops.h"

int add(int left, int right) {
    return left + right;
}
```

**Tệp `main.c`:**

```c
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include "math_ops.h"

int global_initialized = 42;
int global_zero;
static const char label[] = "address-space-demo";

int main(void) {
    int local = 7;
    int *heap_value = malloc(sizeof *heap_value);

    if (heap_value == NULL) {
        perror("malloc");
        return 1;
    }

    *heap_value = 35;

    printf("PID=%ld\n", (long)getpid());
    printf("label=%s\n", label);
    printf("result=%d\n", add(global_initialized, *heap_value));
    printf("&global_initialized=%p\n", (void *)&global_initialized);
    printf("&global_zero=%p\n", (void *)&global_zero);
    printf("&local=%p\n", (void *)&local);
    printf("heap_value=%p\n", (void *)heap_value);
    fflush(stdout);

    puts("Press Enter to exit...");
    (void)getchar();

    free(heap_value);
    return 0;
}
```

Hai biến toàn cục giúp quan sát dữ liệu đã khởi tạo và dữ liệu mặc định bằng 0. `label` là mảng ký tự chỉ đọc. `local` là biến tự động trong hàm; `heap_value` là con trỏ cục bộ, còn vùng nhớ mà nó trỏ tới được cấp phát bằng `malloc`. Chương trình in PID rồi chờ Enter để ta có thời gian xem bản đồ bộ nhớ từ terminal thứ hai.

Các địa chỉ được in là địa chỉ ảo trong tiến trình hiện tại. Không nên mong chúng giống nhau giữa các lần chạy: ASLR, PIE, thư viện, allocator và môi trường có thể làm bố trí thay đổi.

## 3. Lần theo tiền xử lý, biên dịch và hợp dịch

Chạy các lệnh sau trong thư mục chứa ba tệp nguồn. Có thể dùng một thư mục build riêng để giữ mã nguồn và tạo tác tách biệt.

```bash
mkdir -p build-trace
cp main.c math_ops.c math_ops.h build-trace/
cd build-trace
```

Các lệnh sau giả sử ba tệp nguồn đã được sao chép vào `build-trace`; nếu muốn làm việc trực tiếp trong thư mục chứa mã nguồn, hãy bỏ cả ba lệnh chuẩn bị thư mục và chạy các lệnh build tại đó.

### Bước 1: tiền xử lý

```bash
gcc -E main.c -o main.i
```

`-E` yêu cầu GCC chỉ chạy tiền xử lý. Tệp `main.i` vẫn là mã C, nhưng nội dung header đã được mở rộng, macro đã được thay thế và các nhánh tiền xử lý đã được chọn. Các dòng chỉ dẫn vị trí nguồn mà GCC chèn vào giúp giữ thông tin ánh xạ về tệp và dòng mã gốc cho những công đoạn tiếp theo.

Có thể tìm lời gọi `add` và khai báo từ header trong tệp đã tiền xử lý:

```bash
grep -n "int add" main.i
grep -n "global_initialized" main.i
```

Header không trở thành một tệp đối tượng riêng. Mỗi tệp `.c` được tiền xử lý thành một đơn vị dịch độc lập; vì vậy `main.c` và `math_ops.c` thường tạo ra hai tệp đối tượng riêng.

### Bước 2: biên dịch thành mã hợp dịch

```bash
gcc -S -O0 -g main.i -o main.s
```

`-S` yêu cầu dừng sau khi compiler sinh mã hợp dịch. `-O0` tắt phần lớn tối ưu hóa để ví dụ dễ theo dõi; `-g` yêu cầu tạo thông tin gỡ lỗi. Mở `main.s` để xem các nhãn, mnemonic và chỉ thị assembler. Tên thanh ghi và lệnh phụ thuộc kiến trúc CPU.

Compiler thực hiện phân tích cú pháp, kiểm tra ngữ nghĩa, chuyển chương trình qua các biểu diễn trung gian, tối ưu hóa theo tùy chọn và sinh mã cho target. Với kiến trúc có ABI khác nhau, cách truyền tham số, lưu thanh ghi và bố trí dữ liệu có thể khác.

### Bước 3: hợp dịch thành tệp đối tượng

```bash
gcc -c -O0 -g main.s -o main.o
gcc -c -O0 -g math_ops.c -o math_ops.o
```

Lệnh đầu hợp dịch tệp `main.s`; lệnh thứ hai để GCC thực hiện tiền xử lý, biên dịch và hợp dịch `math_ops.c` rồi dừng trước liên kết. Tùy chọn `-c` có nghĩa là tạo tệp đối tượng, không tạo tệp thực thi cuối cùng.

Tệp đối tượng thường chứa mã máy và dữ liệu trong các section như `.text`, `.rodata`, `.data`, `.bss`; bảng ký hiệu; các mục relocation; và có thể có thông tin gỡ lỗi. Các tham chiếu tới hàm hoặc biến ở tệp khác có thể vẫn chưa được giải quyết.

Trong thực tế, có thể rút gọn ba bước trên cho mỗi tệp nguồn bằng một lệnh:

```bash
gcc -O0 -g -c main.c -o main.o
gcc -O0 -g -c math_ops.c -o math_ops.o
```

Trình điều khiển GCC tự gọi các công đoạn cần thiết. Muốn xem các lệnh con mà nó thực hiện, dùng `-v` hoặc `-###`.

## 4. Quan sát symbol và relocation trước khi liên kết

Linker cần biết một tệp đối tượng định nghĩa ký hiệu nào và tham chiếu đến ký hiệu nào. `nm` và `readelf` giúp quan sát thông tin này.

```bash
nm -C main.o
nm -C math_ops.o
nm -u main.o
readelf -s main.o
readelf -r main.o
```

Trong `main.o`, `add` thường xuất hiện dưới dạng ký hiệu chưa được định nghĩa tại tệp này, thường được `nm` đánh dấu `U` (undefined). Trong `math_ops.o`, `add` là ký hiệu được định nghĩa trong vùng mã, thường có ký hiệu loại `T`. Các ký hiệu như `printf`, `malloc`, `free` hoặc `getpid` cũng có thể xuất hiện là undefined trong `main.o`; chúng sẽ được cung cấp qua thư viện runtime tương ứng.

Relocation entry đánh dấu vị trí trong mã hoặc dữ liệu mà địa chỉ chưa thể được điền chính xác khi tạo riêng tệp đối tượng. Khi linker bố trí các phần đầu vào, nó giải quyết symbol và tính giá trị cần ghi vào vị trí relocation. Tên loại relocation, ví dụ `R_X86_64_PLT32` trên một số bản build x86-64, phụ thuộc kiến trúc, ABI, compiler và linker; không nên coi một tên cụ thể là quy tắc chung cho mọi máy.

Có thể xem mã máy kèm relocation bằng:

```bash
objdump -dr main.o
```

Ở đây, `-d` disassemble mã và `-r` hiển thị relocation liên quan. Nếu thấy một lời gọi hàm có relocation gắn với `add`, đó là dấu vết cho thấy địa chỉ đích sẽ được xử lý ở giai đoạn liên kết.

## 5. Liên kết thành tệp thực thi

Kết hợp hai tệp đối tượng:

```bash
gcc -O0 -g main.o math_ops.o -Wl,-Map=demo.map -o demo
```

GCC gọi linker cùng các tệp khởi động và thư viện runtime phù hợp. `-Wl,-Map=demo.map` chuyển tùy chọn tạo link map cho linker; tệp `demo.map` giúp quan sát các section đầu vào được ghép và bố trí ra sao.

Linker thực hiện các việc chính:

1. Thu thập tệp đối tượng và thư viện được chỉ định.
2. Giải quyết tham chiếu symbol, chẳng hạn ghép lời gọi `add` trong `main.o` với định nghĩa trong `math_ops.o`.
3. Kết hợp các section tương ứng, bố trí chúng trong tệp đầu ra và xử lý relocation.
4. Tạo cấu trúc executable theo định dạng mục tiêu, gồm header, program header và thông tin phụ thuộc thư viện nếu liên kết động.

Với lệnh trên, `demo` thường là ELF executable liên kết động. Trên nhiều bản phân phối Linux hiện đại, GCC mặc định tạo PIE; vì vậy ELF header có thể ghi loại `DYN` dù tệp là chương trình thực thi PIE. Hãy dùng `file` cùng `readelf -h` để nhận diện thay vì suy luận chỉ từ một trường đơn lẻ.

### Liên kết tĩnh và liên kết động

Khi liên kết tĩnh, linker đưa mã cần thiết từ thư viện tĩnh vào sản phẩm. Khi liên kết động, tệp thực thi ghi nhận các thư viện dùng chung cần thiết; bộ nạp động tìm và ánh xạ chúng khi chương trình chạy.

Có thể tạo một thư viện dùng chung từ `math_ops.c`:

```bash
gcc -fPIC -shared math_ops.c -o libmath_ops.so
gcc -O0 -g main.c -L. -lmath_ops -Wl,-rpath,'$ORIGIN' -o demo_shared
```

`-fPIC` tạo mã phù hợp cho shared object; `-shared` tạo thư viện dùng chung. `-L.` thêm thư mục hiện tại vào nơi tìm thư viện ở thời điểm liên kết; `-lmath_ops` chọn thư viện có tên gốc `math_ops`. `-rpath,'$ORIGIN'` ghi đường dẫn runtime tương đối theo thư mục chứa executable để bộ nạp có thể tìm `libmath_ops.so` trong cùng thư mục. Dấu nháy đơn giữ `$ORIGIN` nguyên vẹn để dynamic linker diễn giải lúc chạy trong shell kiểu Bash.

Kiểm tra dependency:

```bash
readelf -d demo_shared
ldd ./demo_shared
```

Trong dynamic section, `DT_NEEDED` liệt kê các thư viện cần thiết. `ldd` hiển thị các thư viện mà môi trường hiện tại phân giải được. Chỉ dùng `ldd` với chương trình do mình tạo hoặc nguồn đáng tin cậy; khi phân tích tệp lạ, ưu tiên đọc metadata bằng `readelf`.

Có thể thử liên kết tĩnh nếu toolchain đã cài các thư viện static cần thiết:

```bash
gcc -static -O0 -g main.c math_ops.c -o demo_static
```

Lệnh này có thể thất bại nếu hệ thống thiếu gói thư viện tĩnh. Một executable liên kết tĩnh thường không cần dynamic linker để nạp thư viện dùng chung, nhưng vẫn phụ thuộc vào kernel, kiến trúc và các tài nguyên hệ thống cần thiết.

## 6. Đọc cấu trúc ELF: section và segment

Sau khi liên kết, hãy kiểm tra định dạng và cấu trúc tệp:

```bash
file demo
readelf -h demo
readelf -S demo
readelf -l demo
readelf -d demo
size -A demo
```

Các lệnh cho biết những lớp thông tin khác nhau:

| Công cụ/tham số | Thông tin cần tìm |
|---|---|
| `file` | Định dạng, kiến trúc, executable hay shared object và có thể là PIE |
| `readelf -h` | ELF class, endianness, machine, loại tệp và entry point |
| `readelf -S` | Section như `.text`, `.rodata`, `.data`, `.bss`, `.symtab` và `.debug_*` |
| `readelf -l` | Program header và các segment mà bộ nạp quan tâm |
| `readelf -d` | Dynamic section, thư viện `NEEDED`, RPATH/RUNPATH nếu có |
| `size -A` | Kích thước các section theo cách công cụ trình bày |

**Section và segment phục vụ hai mục đích khác nhau.** Section tổ chức nội dung phục vụ linker, symbol và công cụ phát triển. Segment mô tả các vùng mà hệ điều hành cần ánh xạ khi nạp. Một segment `PT_LOAD` có thể chứa nhiều section; không phải mọi section đều được ánh xạ khi chạy, chẳng hạn một số section phục vụ symbol hoặc debug có thể không cần cho quá trình thực thi.

Những section thường gặp:

- `.text`: lệnh máy của chương trình.
- `.rodata`: dữ liệu chỉ đọc như chuỗi hằng.
- `.data`: biến toàn cục hoặc static đã khởi tạo với giá trị khác 0.
- `.bss`: vùng cho biến toàn cục hoặc static chưa khởi tạo tường minh hoặc có giá trị khởi tạo bằng 0. Trong ELF, section này thường là `SHT_NOBITS`, nên không cần lưu toàn bộ byte 0 trong tệp.
- `.symtab`, `.strtab`: bảng symbol và chuỗi tên symbol, thường phục vụ liên kết và phân tích; có thể bị loại bỏ khi strip.
- `.debug_*`: thông tin gỡ lỗi khi build với `-g` và chưa bị loại bỏ.

Các program header thường đáng chú ý:

- `PT_LOAD`: vùng cần ánh xạ vào không gian địa chỉ. Quyền `R`, `W`, `E` mô tả quyền đọc, ghi và thực thi.
- `PT_INTERP`: tên bộ thông dịch ELF, thường là dynamic linker trên hệ thống liên kết động.
- `PT_DYNAMIC`: thông tin để dynamic linker xử lý dependency, symbol và relocation động.
- `PT_GNU_STACK`: thuộc tính stack, thường dùng để biểu thị stack có được phép thực thi hay không.
- `PT_GNU_RELRO`: vùng có thể được chuyển sang chỉ đọc sau khi hoàn tất một số relocation.

Với `PT_LOAD`, so sánh `FileSiz` và `MemSiz` trong `readelf -l`. Nếu `MemSiz` lớn hơn `FileSiz`, phần chênh lệch được thiết lập như vùng bộ nhớ bổ sung, thường phục vụ `.bss` và được khởi tạo bằng 0. Nhờ đó, chương trình có vùng dữ liệu zero-initialized mà không phải lưu hàng loạt byte 0 trong executable.

## 7. Từ `execve` đến hàm `main`

Khi người dùng gõ `./demo`, shell thường tạo tiến trình con (chẳng hạn bằng `fork` hoặc cơ chế tương đương), sau đó tiến trình con gọi `execve`. `execve` thay ảnh chương trình hiện tại bằng chương trình mới; PID của tiến trình con được giữ nguyên qua thao tác này. Kernel kiểm tra executable, định dạng và kiến trúc, rồi thiết lập ảnh tiến trình mới.

Với ELF liên kết động, luồng khái quát như sau:

1. Kernel đọc ELF header và program header để xác định entry point, các `PT_LOAD` và `PT_INTERP`.
2. Kernel ánh xạ các segment của executable vào không gian địa chỉ ảo với quyền phù hợp. Ánh xạ tệp thường dùng demand paging: một trang có thể chỉ được đọc từ tệp khi CPU truy cập lần đầu và phát sinh page fault.
3. Nếu có `PT_INTERP`, kernel ánh xạ dynamic linker được chỉ định và chuyển quyền điều khiển ban đầu đến entry point của bộ liên kết động.
4. Dynamic linker nạp các shared library cần thiết, xử lý symbol và dynamic relocation, rồi thực hiện các bước khởi tạo runtime cần thiết.
5. Mã khởi động C runtime (thường đi qua `_start`) chuẩn bị môi trường, gọi các hàm khởi tạo phù hợp và cuối cùng gọi `main`.

Vì vậy, `main` thường không phải entry point mà kernel đọc trực tiếp từ ELF header. Trường entry point trong ELF của chương trình C thường trỏ đến mã khởi động runtime. Với executable liên kết tĩnh, không cần nạp dynamic linker qua `PT_INTERP`, nhưng mã khởi động runtime vẫn thực hiện các bước cần thiết trước khi gọi `main`.

### Ánh xạ tệp không đồng nghĩa đọc toàn bộ tệp vào RAM

Kernel thiết lập các vùng địa chỉ ảo gắn với segment của tệp. Khi tiến trình truy cập một trang chưa có trong RAM, cơ chế page fault có thể khiến kernel đọc trang tương ứng từ tệp hoặc tạo trang mới. Nhiều tiến trình có thể cùng ánh xạ trang mã chỉ đọc của một shared library và dùng chung trang vật lý; mỗi tiến trình vẫn có không gian địa chỉ ảo và dữ liệu riêng theo cơ chế bảo vệ bộ nhớ.

Địa chỉ ảo được CPU dịch qua cơ chế phân trang và bảng trang do kernel quản lý. Một con trỏ trong chương trình là địa chỉ ảo của tiến trình; nó không phải địa chỉ vật lý và cũng không thể được dùng trực tiếp để suy ra vị trí dữ liệu trong RAM.

## 8. Quan sát không gian địa chỉ khi chương trình đang chạy

Chạy chương trình:

```bash
./demo
```

Chương trình in PID, kết quả tính toán và địa chỉ của các đối tượng rồi chờ Enter. Khi chương trình đang chờ, mở terminal thứ hai và thay `<PID>` bằng số PID vừa in:

```bash
cat /proc/<PID>/maps
grep -E 'demo|libc|ld-linux|heap|stack|vdso|vvar' /proc/<PID>/maps
pmap -x <PID>
```

`/proc/<PID>/maps` mô tả các vùng địa chỉ ảo của tiến trình. Mỗi dòng thường gồm khoảng địa chỉ, quyền truy cập, offset trong tệp, device, inode và tên tệp hoặc nhãn vùng.

| Dấu hiệu trong bản đồ | Vai trò thường gặp |
|---|---|
| Đường dẫn tới `demo` với quyền `r-xp` | Segment chứa mã có thể đọc và thực thi |
| Đường dẫn tới `demo` với quyền `r--p` | Segment chỉ đọc, có thể chứa dữ liệu hằng hoặc metadata cần ánh xạ |
| Đường dẫn tới `demo` với quyền `rw-p` | Segment dữ liệu có thể ghi, gồm dữ liệu khởi tạo và vùng liên quan `.bss` |
| `[heap]` | Vùng heap truyền thống được quản lý qua `brk` trên Linux |
| `[stack]` | Stack chính của luồng ban đầu |
| Đường dẫn tới `libc.so`, `ld-linux` và các `.so` khác | Các thư viện dùng chung đã được ánh xạ |
| `[vdso]`, `[vvar]` | Các vùng đặc biệt do kernel cung cấp để hỗ trợ một số thao tác giữa user space và kernel |

So sánh địa chỉ mà chương trình in ra:

- `&global_initialized` và `&global_zero` thường nằm trong vùng dữ liệu có thể ghi của executable.
- `label` nằm trong vùng dữ liệu chỉ đọc; có thể quan sát nó trong section `.rodata` và segment tương ứng.
- `&local` là địa chỉ của biến cục bộ, thường nằm trong stack của luồng đang chạy.
- `heap_value` là địa chỉ vùng cấp phát bởi `malloc`; vùng này thường nằm trong heap đối với cấp phát nhỏ, nhưng allocator có thể dùng ánh xạ `mmap` riêng nên không phải mọi lần cấp phát đều nằm trong dòng `[heap]`.

Quyền `r`, `w`, `x` tương ứng đọc, ghi và thực thi; hậu tố `p` biểu thị private mapping. Các khoảng địa chỉ và vị trí cụ thể thay đổi theo kiến trúc, kernel, loader, thư viện và ASLR. Vì vậy, hãy dùng bản đồ của chính tiến trình đang quan sát để kết luận.

Nhấn Enter ở terminal thứ nhất để chương trình kết thúc. Khi tiến trình đã thoát, `/proc/<PID>/maps` không còn tồn tại.

### Quan sát bằng GDB

Nếu đã cài GDB, có thể dừng tại `main` và xem địa chỉ cùng các vùng mapping:

```bash
gdb ./demo
```

Trong GDB:

```gdb
start
next
next
next
next
info proc mappings
p &global_initialized
p &global_zero
p &local
p heap_value
x/12i $pc
continue
```

`start` dừng ở đầu hàm `main`; bốn lệnh `next` trong ví dụ lần lượt đi qua khai báo biến, cấp phát heap, kiểm tra con trỏ và gán giá trị. Các lệnh `p` in địa chỉ hoặc giá trị biến. `info proc mappings` hiển thị mapping trên hệ Linux; `x/12i $pc` xem các lệnh máy bắt đầu tại program counter. Thông tin biến phụ thuộc bản build có `-g` và mức tối ưu hóa.

## 9. ASLR và PIE: vì sao địa chỉ thay đổi?

ASLR (Address Space Layout Randomization) làm thay đổi vị trí một số vùng trong không gian địa chỉ giữa các lần chạy, nhằm gây khó khăn cho việc dự đoán địa chỉ khi khai thác lỗi bộ nhớ. PIE (Position Independent Executable) cho phép executable được ánh xạ tại một base address thay đổi.

Chạy chương trình vài lần và so sánh các địa chỉ. Trên Linux hiện đại, nếu executable là PIE, base address của các segment chương trình thường thay đổi theo ASLR. Địa chỉ của shared library, stack và các vùng ánh xạ khác cũng thường thay đổi. Các giá trị quan sát được trong một lần chạy chỉ có ý nghĩa trong không gian địa chỉ của tiến trình đó.

Kiểm tra PIE và loại ELF:

```bash
file demo
readelf -h demo
```

Có thể tạo bản build non-PIE để so sánh trên GCC/Linux:

```bash
gcc -O0 -g -fno-pie -no-pie main.c math_ops.c -o demo_nonpie
```

Ở executable non-PIE, địa chỉ mã và dữ liệu của chính executable thường có bố trí cố định hơn; stack, heap và shared library vẫn có thể chịu ASLR. Không nên dùng kết quả non-PIE để suy luận rằng địa chỉ luôn cố định trên mọi hệ thống.

## 10. Dùng dấu vết để phân biệt lỗi ở từng giai đoạn

Một chương trình có thể thất bại trước khi executable được tạo, khi linker tạo executable, hoặc sau khi hệ điều hành bắt đầu nạp nó. Phân loại đúng giai đoạn giúp chọn công cụ kiểm tra phù hợp.

| Dấu hiệu | Giai đoạn | Cách khoanh vùng |
|---|---|---|
| `fatal error: math_ops.h: No such file or directory` | Tiền xử lý | Kiểm tra đường dẫn header và tùy chọn `-I` |
| `expected ';'` hoặc lỗi kiểu | Biên dịch | Kiểm tra cú pháp, khai báo, kiểu và phạm vi tên |
| `undefined reference to 'add'` | Liên kết | Kiểm tra `math_ops.o` hoặc thư viện định nghĩa `add` có nằm trong lệnh link không |
| `multiple definition of ...` | Liên kết | Tìm các định nghĩa trùng giữa những đơn vị dịch |
| `cannot find -lmath_ops` | Liên kết | Kiểm tra tên thư viện, thư mục `-L` và kiến trúc thư viện |
| `error while loading shared libraries` | Nạp động lúc chạy | Kiểm tra `DT_NEEDED`, RUNPATH/RPATH và thư viện có sẵn trong môi trường |
| `Exec format error` hoặc sai kiến trúc | Nạp | Kiểm tra ELF machine, định dạng tệp và kiến trúc hệ thống |
| `Segmentation fault` sau khi chương trình bắt đầu | Thực thi | Dùng GDB, core dump và thông tin mapping để tìm truy cập bộ nhớ sai |

Có thể tái hiện lỗi liên kết bằng cách bỏ `math_ops.o`:

```bash
gcc -O0 -g main.o -o demo_missing_symbol
```

Lệnh thường thất bại với `undefined reference to 'add'`, vì `main.o` tham chiếu đến symbol nhưng không có định nghĩa tương ứng trong các đầu vào liên kết. Đây là lỗi linker; kernel chưa có executable hợp lệ để nạp.

Với lỗi thư viện động, executable có thể đã được tạo thành công nhưng không khởi chạy nếu dynamic linker không tìm được thư viện cần thiết. Kiểm tra dependency và đường dẫn tìm kiếm bằng `readelf -d`, `ldd` với executable đáng tin cậy, và biến môi trường hoặc cấu hình loader của hệ thống.

## 11. Bài tập mở rộng

Thực hiện các thay đổi sau và ghi lại quan sát trước/sau:

1. Đổi `global_initialized` từ `42` thành `0`. Build lại rồi so sánh section hoặc symbol của biến. Compiler/linker có thể đặt biến có giá trị khởi tạo bằng 0 vào `.bss` tùy quy tắc và cách sinh mã.
2. Thêm một mảng toàn cục lớn chưa khởi tạo. So sánh kích thước tệp bằng `ls -l demo` và kích thước vùng nhớ qua `size -A` hoặc program header. `.bss` thường làm tăng `MemSiz` mà không tăng tương ứng số byte nội dung trong tệp.
3. Tạo `libmath_ops.so`, liên kết `demo_shared`, rồi so sánh `readelf -d` và `/proc/<PID>/maps` giữa executable liên kết trực tiếp với `math_ops.o` và executable dùng shared library.
4. Chạy chương trình nhiều lần và ghi lại địa chỉ của `main` trong GDB hoặc mapping của executable. Giải thích vai trò của PIE và ASLR.
5. Build với `-O2` thay cho `-O0`. So sánh mã hợp dịch và khả năng quan sát biến trong GDB. Giải thích vì sao tối ưu hóa có thể loại bỏ biến hoặc thay đổi vị trí lưu trữ của chúng.
6. Chạy `readelf -l demo` và `readelf -S demo`, sau đó xác định section nào thuộc segment `PT_LOAD`. Giải thích vì sao linker quan tâm section còn loader quan tâm segment.

Các bài tập chỉ cần thay đổi tệp trong thư mục làm việc của người học. Dùng lại cùng lệnh build để bảo đảm kết quả có thể so sánh được.

## 12. Checklist hoàn thành thực hành

Người học đã lần theo được chương trình khi có thể tự giải thích các điểm sau:

- [ ] `main.i` khác mã nguồn ban đầu ở những điểm nào sau tiền xử lý?
- [ ] `main.s` thể hiện lựa chọn lệnh và quy ước gọi hàm ra sao?
- [ ] Vì sao `main.o` tham chiếu `add` nhưng chưa tự chứa định nghĩa hàm đó?
- [ ] Linker dùng symbol table và relocation để tạo `demo` như thế nào?
- [ ] Section `.text`, `.rodata`, `.data`, `.bss` khác segment `PT_LOAD` ra sao?
- [ ] `PT_INTERP` cho biết điều gì về bộ nạp động?
- [ ] Vì sao kernel thường chuyển quyền điều khiển đến `_start` thay vì `main`?
- [ ] Địa chỉ của biến toàn cục, biến cục bộ và vùng `malloc` xuất hiện ở đâu trong bản đồ bộ nhớ?
- [ ] ASLR và PIE làm thay đổi địa chỉ qua các lần chạy như thế nào?
- [ ] Dùng công cụ nào để phân biệt lỗi tiền xử lý, biên dịch, liên kết, nạp và thực thi?

## 13. Kết nối với các nền tảng hệ thống máy tính

Thực hành cho thấy chương trình đi qua nhiều lớp trừu tượng. Compiler biến cấu trúc ngôn ngữ thành lệnh theo tập lệnh CPU; assembler mã hóa lệnh và tạo metadata; linker giải quyết symbol và relocation; định dạng ELF mô tả cách tổ chức chương trình; kernel cùng dynamic linker thiết lập không gian địa chỉ; MMU và bảng trang giúp CPU truy cập bộ nhớ ảo với quyền phù hợp.

Các tệp `.i`, `.s`, `.o`, executable và shared library là những tạo tác trên lưu trữ. Khi chạy, chúng được ánh xạ thành các vùng trong không gian địa chỉ ảo; trang vật lý có thể được nạp theo nhu cầu và chia sẻ khi phù hợp. Do đó, lỗi build, lỗi dependency, lỗi nạp và lỗi truy cập bộ nhớ là những vấn đề ở các giai đoạn khác nhau của cùng vòng đời chương trình.

Khi gặp một sự cố, hãy lần theo ba mốc: **tệp nào được tạo ra cuối cùng**, **kernel và loader đã ánh xạ những gì**, và **CPU đang thực thi tại vùng địa chỉ nào khi lỗi xảy ra**. Những bằng chứng từ tệp đối tượng, ELF header, program header, dynamic section và `/proc/<PID>/maps` giúp biến việc suy đoán thành một quá trình chẩn đoán có thể kiểm chứng.
