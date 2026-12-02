# Các vùng mã, dữ liệu, BSS, heap và stack trong ảnh tiến trình

Khi một chương trình được chạy, hệ điều hành tạo một **tiến trình** và thiết lập không gian địa chỉ ảo để chương trình có thể thực thi. Trong không gian đó, mã máy, biến toàn cục, dữ liệu chưa khởi tạo, vùng cấp phát động và ngăn xếp lời gọi hàm có những vai trò khác nhau. Các vùng thường được gọi là **text/code, data, BSS, heap và stack**.

Hiểu cách tổ chức này giúp giải thích nhiều hiện tượng trong lập trình hệ thống: vì sao biến toàn cục tồn tại suốt vòng đời tiến trình, vì sao biến cục bộ thường biến mất khi hàm trả về, vì sao malloc cần free, vì sao stack overflow xảy ra, và vì sao hai tiến trình chạy cùng một chương trình vẫn có địa chỉ ảo riêng.

Bài này thuộc chương **Biên dịch và thực thi** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ nối các giai đoạn compiler, linker và loader với ảnh tiến trình; phân biệt ELF section với memory segment; xác định vùng mã, dữ liệu, BSS, heap, stack và memory mapping; rồi quan sát chúng bằng các công cụ Linux.

## 1. Ảnh tiến trình là gì?

**Ảnh tiến trình (process image)** là cách gọi khái quát cho nội dung và các ánh xạ bộ nhớ mà một tiến trình dùng khi chạy. Nó thường gồm:

- Mã thực thi của chương trình.
- Dữ liệu toàn cục và dữ liệu static.
- Vùng heap cho cấp phát động.
- Stack của từng luồng.
- Các thư viện dùng chung được ánh xạ vào không gian địa chỉ.
- Các vùng ánh xạ khác như file mapping, anonymous mapping và vDSO.

Mỗi tiến trình có không gian địa chỉ ảo riêng. Một địa chỉ ảo trong tiến trình A không mặc nhiên trỏ tới cùng dữ liệu vật lý với địa chỉ có cùng giá trị trong tiến trình B. Bộ quản lý bộ nhớ và bảng trang của CPU/hệ điều hành ánh xạ địa chỉ ảo sang trang vật lý hoặc trạng thái backing phù hợp.

~~~mermaid
flowchart TB
    PROC["Tiến trình"] --> VM["Không gian địa chỉ ảo"]
    VM --> CODE["Vùng mã / text"]
    VM --> RODATA["Dữ liệu chỉ đọc / rodata"]
    VM --> DATA["Data và BSS"]
    VM --> HEAP["Heap"]
    VM --> MAP["Memory mappings và thư viện"]
    VM --> STACK["Stack của luồng"]
    VM --> KERNEL["Vùng kernel: không gian được bảo vệ"]
~~~

Sơ đồ chỉ mô tả các loại vùng logic. Vị trí và thứ tự địa chỉ thực tế phụ thuộc kiến trúc, hệ điều hành, ABI, linker, loader, ASLR và cách chương trình cấp phát bộ nhớ.

## 2. Từ mã nguồn tới ảnh tiến trình

Để hiểu các vùng bộ nhớ, cần nhìn lại đường đi của chương trình:

1. **Compiler** dịch mã nguồn thành mã máy và các section trong object file.
2. **Assembler** tạo object file, thường ở định dạng ELF trên Linux.
3. **Linker** kết hợp object file, thư viện và thông tin relocation để tạo executable hoặc shared library.
4. **Loader** của hệ điều hành đọc executable, ánh xạ các segment cần thiết, chuẩn bị stack ban đầu và chuyển điều khiển tới entry point.
5. Runtime của chương trình có thể tiếp tục khởi tạo thư viện, biến static và gọi hàm main.

~~~mermaid
flowchart LR
    SRC["Mã nguồn C"] --> COMP["Compiler"]
    COMP --> OBJ["Object file: ELF sections"]
    OBJ --> LINK["Linker"]
    LINK --> EXE["Executable: ELF segments"]
    EXE --> LOAD["Kernel loader / dynamic linker"]
    LOAD --> IMAGE["Ảnh tiến trình trong virtual address space"]
    IMAGE --> RUN["Thực thi"]
~~~

Các vùng text, data và BSS có liên hệ với cách compiler/linker tổ chức executable. Heap và stack chủ yếu được thiết lập hoặc mở rộng trong lúc chương trình chạy.

## 3. Không gian địa chỉ ảo và quyền truy cập trang

CPU phát sinh địa chỉ ảo khi thực thi lệnh load, store hoặc fetch instruction. MMU và bảng trang dịch địa chỉ đó sang địa chỉ vật lý, đồng thời kiểm tra quyền truy cập như đọc, ghi và thực thi.

Các mapping thường có quyền:

- **R (read):** cho phép đọc.
- **W (write):** cho phép ghi.
- **X (execute):** cho phép lấy lệnh để thực thi.

Ví dụ thường gặp:

| Vùng | Quyền thường gặp | Lý do |
|---|---|---|
| Text / code | R-X | Đọc lệnh và thực thi; thường không cho ghi |
| Rodata | R-- | Hằng và literal chỉ đọc |
| Data / BSS | RW- | Biến toàn cục/static có thể thay đổi |
| Heap | RW- | Đối tượng cấp phát động |
| Stack | RW- | Frame và dữ liệu tự động của luồng |

Quyền cụ thể phụ thuộc executable, linker script, loader và cơ chế bảo vệ. Hệ thống hiện đại thường áp dụng nguyên tắc W^X: một trang không nên đồng thời writable và executable nếu không có lý do đặc biệt. Điều này giảm khả năng dữ liệu bị sửa rồi thực thi như mã.

Không gian địa chỉ ảo thường được chia thành nhiều vùng mapping, không nhất thiết là một dải liên tục có ranh giới cố định. Các vùng có thể có khoảng trống chưa ánh xạ giữa chúng.

## 4. Vùng mã — text segment

**Text segment** (thường liên quan section .text) chứa mã máy có thể thực thi của chương trình: lệnh được compiler tạo ra cho các hàm, nhánh, vòng lặp và thao tác tính toán.

Ví dụ mã nguồn:

~~~c
int add(int a, int b) {
    return a + b;
}
~~~

Compiler tạo các instruction tương ứng. Linker đặt mã vào section .text của executable hoặc shared library. Loader ánh xạ các phần mã cần thiết vào không gian địa chỉ tiến trình với quyền đọc và thực thi.

Đặc điểm thường gặp:

- Chứa instruction, không phải nơi lưu các biến cục bộ thông thường.
- Có thể được nhiều tiến trình cùng chạy một executable chia sẻ các trang vật lý ở chế độ đọc/thực thi.
- Thường không cho ghi để bảo vệ mã khỏi bị sửa ngoài ý muốn.
- Có thể nằm trong nhiều mapping khác nhau khi chương trình dùng shared library hoặc module được nạp động.

Mã máy không nhất thiết được nạp toàn bộ vào RAM ngay khi tiến trình bắt đầu. Hệ điều hành có thể dùng demand paging: trang chỉ được đưa vào bộ nhớ vật lý khi chương trình truy cập.

## 5. Vùng dữ liệu chỉ đọc — rodata

Section .rodata thường chứa dữ liệu hằng chỉ đọc, chẳng hạn:

- String literal.
- Mảng hằng hoặc bảng tra cứu không cần sửa.
- Một số hằng được compiler/linker đặt vào vùng read-only.

Ví dụ:

~~~c
const char greeting[] = "Hello";
const int lookup_table[] = {2, 3, 5, 7, 11};
~~~

Trên một ELF build thông thường, các đối tượng này có thể được đặt trong .rodata và ánh xạ với quyền chỉ đọc. Tuy nhiên, vị trí section cụ thể phụ thuộc compiler, linker và relocation; từ khóa const trong C thể hiện giới hạn sửa đổi qua biểu thức truy cập tương ứng, không phải lời hứa phổ quát rằng mọi đối tượng const luôn nằm trong một section vật lý riêng.

String literal trong C có thời gian lưu trữ tĩnh; sửa nội dung string literal gây hành vi không xác định. Vì vậy, nên dùng const char * khi chỉ cần đọc chuỗi.

## 6. Vùng dữ liệu đã khởi tạo — .data

**.data** thường chứa các biến toàn cục hoặc static có giá trị khởi tạo khác 0 hoặc có dữ liệu khởi tạo cần được lưu trong executable.

Ví dụ:

~~~c
int global_count = 12;
static int retry_limit = 5;

void update(void) {
    static int calls = 1;
    calls++;
}
~~~

global_count và retry_limit có thời gian lưu trữ tĩnh. Biến calls là biến local static: phạm vi tên chỉ ở trong hàm update, nhưng thời gian tồn tại kéo dài suốt vòng đời chương trình. Các biến này thường được đặt trong vùng dữ liệu đã khởi tạo.

Khi loader ánh xạ executable, nội dung khởi tạo của .data được lấy từ file image vào mapping tương ứng. Sau đó các lần ghi của chương trình thay đổi bản dữ liệu riêng trong không gian tiến trình theo cơ chế memory management.

## 7. Vùng dữ liệu chưa khởi tạo — .bss

**.bss** thường chứa biến toàn cục hoặc static không có initializer tường minh, hoặc được khởi tạo bằng 0 theo quy tắc của ngôn ngữ và được linker gom vào vùng zero-initialized.

Ví dụ:

~~~c
int request_total;
static char cache_state[4096];

void record(void) {
    static unsigned long calls;
    calls++;
}
~~~

Các biến có static storage duration được khởi tạo về 0 nếu không có initializer. Trên ELF, .bss thường có loại section SHT_NOBITS: nó chiếm dung lượng trong ảnh bộ nhớ khi chạy nhưng không cần lưu toàn bộ các byte zero trong file executable.

Khi loader tạo mapping, phần BSS được bảo đảm có giá trị ban đầu bằng 0. Trong ELF program header, điều này thường thể hiện qua việc kích thước bộ nhớ của một PT_LOAD segment lớn hơn kích thước dữ liệu lấy từ file:

\[
p\_memsz > p\_filesz.
\]

Phần chênh lệch được zero-fill. Cách biểu diễn cụ thể phụ thuộc linker và loader, nhưng ý tưởng chung là tránh phải lưu hàng megabyte số 0 trong executable.

~~~mermaid
flowchart LR
    FILE["Executable trên đĩa"] --> LOAD["PT_LOAD mapping"]
    LOAD --> INIT["Bytes có trong file: .data"]
    LOAD --> ZERO["Phần memory-only: zero-fill cho .bss"]
    INIT --> RAM["Ảnh dữ liệu lúc chạy"]
    ZERO --> RAM
~~~

Phân biệt quan trọng:

- .data: có nội dung khởi tạo cần được nạp từ file.
- .bss: cần bộ nhớ lúc chạy nhưng thường không cần lưu các byte zero tương ứng trong file.

## 8. Heap — vùng cấp phát động

**Heap** là vùng bộ nhớ mà chương trình sử dụng để tạo các đối tượng có thời gian sống được quản lý động. Trong C, các API thường gặp:

- malloc(size): yêu cầu cấp phát một vùng có ít nhất size byte.
- calloc(count, size): cấp phát cho mảng và khởi tạo các byte về 0.
- realloc(ptr, size): thay đổi kích thước vùng đã cấp phát; vùng mới có thể nằm ở địa chỉ khác.
- free(ptr): trả vùng đã cấp phát về allocator.

Ví dụ:

~~~c
#include <stdlib.h>

int main(void) {
    int *values = malloc(100 * sizeof(*values));
    if (values == NULL) {
        return 1;
    }

    values[0] = 42;
    free(values);
    return 0;
}
~~~

Địa chỉ trả về từ malloc có thể được dùng sau khi hàm cấp phát kết thúc, miễn là vùng nhớ chưa được free hoặc realloc theo cách làm mất hiệu lực con trỏ cũ. Heap phù hợp với dữ liệu cần sống lâu hơn một stack frame, có kích thước chỉ biết khi chạy hoặc cần chia sẻ giữa nhiều hàm theo quyền sở hữu rõ ràng.

### Heap có luôn là một vùng liên tục?

Trong mô hình đơn giản, heap thường được minh họa là vùng mở rộng từ vùng dữ liệu về phía địa chỉ cao hơn. Trên Linux, allocator có thể dùng brk/sbrk để mở rộng data segment, đồng thời dùng mmap cho các vùng cấp phát riêng, đặc biệt với allocation lớn hoặc trong nhiều arena.

Do đó, không nên giả định mọi malloc đều lấy một đoạn liên tục từ một heap duy nhất. Heap allocator quản lý các block và metadata; một số vùng có thể được trả lại kernel, một số giữ lại để tái sử dụng.

### Các lỗi thường gặp với heap

- **Memory leak:** mất mọi tham chiếu tới vùng đã cấp phát mà không free.
- **Use-after-free:** truy cập vùng nhớ sau khi đã free.
- **Double free:** giải phóng cùng vùng nhiều lần.
- **Buffer overflow:** ghi vượt giới hạn vùng cấp phát.
- **Heap fragmentation:** bộ nhớ trống bị chia thành nhiều mảnh khó ghép thành block lớn.

Quyền sở hữu vùng heap phải rõ: thành phần nào cấp phát, thành phần nào giải phóng, và con trỏ còn hợp lệ trong bao lâu.

## 9. Stack — vùng lưu trữ tự động và lời gọi hàm

**Stack** thường được dùng để lưu trạng thái của lời gọi hàm. Mỗi lần hàm được gọi, compiler có thể tạo một **stack frame** chứa một phần các thông tin như:

- Địa chỉ quay về sau khi hàm kết thúc.
- Một số thanh ghi cần lưu/khôi phục theo calling convention.
- Tham số hoặc biến cục bộ cần nằm trên stack.
- Vùng tạm hoặc spill slot khi không đủ thanh ghi.

Ví dụ:

~~~c
int sum(int a, int b) {
    int result = a + b;
    return result;
}
~~~

Khi sum được gọi, một frame có thể được thiết lập theo ABI của kiến trúc. Khi hàm trả về, stack pointer được điều chỉnh để thu hồi frame. Không phải mọi biến cục bộ đều chắc chắn nằm trên stack: compiler có thể giữ biến trong thanh ghi, loại bỏ biến không cần thiết hoặc tối ưu hóa toàn bộ frame.

Trong nhiều kiến trúc phổ biến, stack phát triển về địa chỉ thấp hơn khi thêm frame, nhưng hướng phát triển là đặc điểm ABI/kiến trúc, không phải quy tắc bắt buộc của mọi hệ thống.

## 10. Stack frame và đệ quy

Mỗi lần gọi hàm đệ quy tạo một lần thực thi mới với trạng thái riêng. Ví dụ:

~~~c
int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
~~~

factorial(4) tạo chuỗi lời gọi factorial(4), factorial(3), factorial(2), factorial(1). Các frame phải giữ những thông tin cần thiết để khi lời gọi sâu nhất trả về, chương trình tiếp tục tính các lời gọi trước.

~~~mermaid
flowchart TB
    F4["factorial(4)"] --> F3["factorial(3)"]
    F3 --> F2["factorial(2)"]
    F2 --> F1["factorial(1)"]
    F1 --> R1["return 1"]
    R1 --> R2["2 * 1 = 2"]
    R2 --> R3["3 * 2 = 6"]
    R3 --> R4["4 * 6 = 24"]
~~~

Nếu đệ quy quá sâu hoặc frame quá lớn, stack có thể vượt giới hạn mapping/stack limit và gây stack overflow hoặc lỗi truy cập bộ nhớ. Độ sâu tối đa phụ thuộc kích thước frame, giới hạn stack, kiến trúc, compiler và runtime.

## 11. Stack của từng luồng

Một tiến trình đa luồng thường có:

- Một không gian địa chỉ ảo chung.
- Các vùng code, data, BSS và heap được các luồng chia sẻ.
- Một stack riêng cho mỗi luồng.
- Một tập thanh ghi và trạng thái thực thi riêng cho từng luồng.

~~~mermaid
flowchart TB
    PROCESS["Một tiến trình / address space"]
    PROCESS --> SHARED["Code + Data + BSS + Heap + shared mappings"]
    PROCESS --> T1["Thread 1"]
    PROCESS --> T2["Thread 2"]
    PROCESS --> T3["Thread 3"]
    T1 --> S1["Stack 1"]
    T2 --> S2["Stack 2"]
    T3 --> S3["Stack 3"]
~~~

Các luồng có thể truy cập cùng heap và biến toàn cục. Điều này cho phép chia sẻ dữ liệu hiệu quả nhưng cũng tạo race condition nếu nhiều luồng đọc/ghi mà không đồng bộ.

Mỗi thread cần stack riêng vì các luồng có call chain, local state và return address khác nhau. Stack của thread mới thường được runtime cấp phát và ánh xạ riêng; hệ điều hành hoặc thư viện thread có thể đặt guard page để phát hiện truy cập vượt stack.

## 12. Stack ban đầu khi chương trình bắt đầu

Khi kernel khởi chạy một executable, stack ban đầu của luồng chính thường chứa thông tin để runtime khởi tạo:

- argc: số lượng đối số dòng lệnh.
- argv: mảng con trỏ tới chuỗi đối số.
- envp: mảng con trỏ tới biến môi trường.
- Auxiliary vector (auxv): các giá trị hỗ trợ runtime, chẳng hạn thông tin page size, entry point hoặc vDSO.

Ở mức C, main thường nhận argc và argv. Biến môi trường có thể được truy cập qua environ hoặc getenv. Runtime khởi tạo các thành phần cần thiết trước khi gọi main.

Không nên giả định stack ban đầu có cùng bố cục byte trên mọi ABI. Thứ tự, padding, alignment và auxiliary vector do kiến trúc cùng ABI quy định.

## 13. Biến nào nằm ở vùng nào?

Bảng dưới đây mô tả vị trí thường gặp trong một chương trình C được biên dịch theo mô hình ELF phổ biến:

| Khai báo | Thời gian lưu trữ | Vùng thường gặp | Ghi chú |
|---|---|---|---|
| Hàm được biên dịch | Suốt vòng đời mapping mã | .text | Lệnh máy |
| String literal | Static storage duration | .rodata | Không được sửa nội dung |
| Global có initializer | Static storage duration | .data | Nội dung khởi tạo từ file |
| Global không initializer | Static storage duration | .bss | Zero-initialized |
| Static local có initializer | Static storage duration | .data hoặc vùng dữ liệu phù hợp | Phạm vi tên ở trong hàm |
| Static local không initializer | Static storage duration | .bss hoặc vùng zero-initialized | Không tạo mới mỗi lần gọi |
| Local automatic variable | Automatic storage duration | Register hoặc stack frame | Compiler có thể tối ưu |
| Đối tượng malloc | Dynamic storage duration | Heap allocator hoặc mapping riêng | Phải quản lý lifetime |
| Biến thread_local | Thread storage duration | TLS area (.tdata/.tbss hoặc mapping TLS) | Mỗi thread có bản riêng |

Không thể xác định chính xác section chỉ từ một dòng khai báo trong mọi bản build. Compiler optimization, linker, relocation, LTO, ABI và cách sử dụng biến có thể thay đổi vị trí hoặc khiến đối tượng không còn tồn tại như một vùng nhớ riêng.

## 14. Ví dụ C quan sát địa chỉ của các vùng

Chương trình sau khai báo biến global, static, const, biến local và đối tượng cấp phát động. Nó in địa chỉ để người học quan sát các nhóm địa chỉ trên máy đang chạy.

~~~c
#include <stdio.h>
#include <stdlib.h>

int initialized_global = 42;
int zero_initialized_global;
static int initialized_static = 7;
static int zero_initialized_static;
const char read_only_text[] = "read only data";

static void show_static_local(void) {
    static int call_count;
    call_count++;
    printf("static local:       %p, value=%d\n",
           (void *)&call_count, call_count);
}

int main(void) {
    int automatic_local = 10;
    int *heap_value = malloc(sizeof(*heap_value));
    if (heap_value == NULL) {
        perror("malloc");
        return 1;
    }
    *heap_value = 99;

    printf("initialized global: %p, value=%d\n",
           (void *)&initialized_global, initialized_global);
    printf("zero global:        %p, value=%d\n",
           (void *)&zero_initialized_global,
           zero_initialized_global);
    printf("initialized static: %p, value=%d\n",
           (void *)&initialized_static, initialized_static);
    printf("zero static:        %p, value=%d\n",
           (void *)&zero_initialized_static,
           zero_initialized_static);
    printf("rodata array:       %p, text=%s\n",
           (void *)read_only_text, read_only_text);
    printf("automatic local:    %p, value=%d\n",
           (void *)&automatic_local, automatic_local);
    printf("heap allocation:    %p, value=%d\n",
           (void *)heap_value, *heap_value);

    show_static_local();
    show_static_local();

    free(heap_value);
    return 0;
}
~~~

Biên dịch và chạy:

~~~bash
gcc -Wall -Wextra -O0 -g memory_layout.c -o memory_layout
./memory_layout
~~~

Kết quả địa chỉ sẽ khác nhau giữa các lần chạy và các hệ thống. ASLR có thể làm thay đổi vị trí mapping; allocator và compiler cũng ảnh hưởng vị trí. Mục tiêu là nhận diện nhóm biến và lifetime, không phải ghi nhớ một địa chỉ cụ thể.

Ở mức chuẩn C, compiler có quyền tối ưu hóa và không bắt buộc mọi biến phải có một vị trí vật lý riêng. Dùng -O0 giúp việc quan sát đơn giản hơn nhưng vẫn không biến một bố cục cụ thể thành bảo đảm của ngôn ngữ.

## 15. ELF section và program segment không giống nhau

Một điểm dễ nhầm là **section** và **segment** trong ELF:

- **Section** phục vụ compiler, assembler, linker và công cụ phân tích. Ví dụ .text, .rodata, .data, .bss, .symtab và .strtab.
- **Program segment** mô tả các vùng mà loader cần ánh xạ khi tạo tiến trình. Các PT_LOAD thường gom nhiều section vào cùng một mapping có quyền phù hợp.

Executable ELF có hai bảng quan trọng:

- Section Header Table: mô tả section và phục vụ liên kết/kiểm tra.
- Program Header Table: mô tả segment và cách loader tạo memory mapping.

~~~mermaid
flowchart TD
    ELF["ELF executable"]
    ELF --> SEC["Section Header Table"]
    ELF --> PH["Program Header Table"]
    SEC --> TEXT[".text"]
    SEC --> ROD[".rodata"]
    SEC --> DATA[".data"]
    SEC --> BSS[".bss"]
    PH --> LOAD1["PT_LOAD: R-X"]
    PH --> LOAD2["PT_LOAD: R--"]
    PH --> LOAD3["PT_LOAD: RW-"]
    TEXT --> LOAD1
    ROD --> LOAD2
    DATA --> LOAD3
    BSS --> LOAD3
~~~

Một PT_LOAD có thể chứa nhiều section. Ví dụ .data và .bss thường cùng thuộc một segment có quyền đọc/ghi, trong đó .bss chiếm phần memory-only được zero-fill. Loader dựa vào program header để tạo mapping; section header không phải bản đồ trực tiếp của các vùng runtime.

## 16. Thư viện dùng chung và memory mapping

Khi chương trình liên kết động, loader có thể ánh xạ shared libraries như libc vào không gian địa chỉ. Mã thư viện thường được chia sẻ trang vật lý giữa nhiều tiến trình khi chỉ đọc/thực thi; dữ liệu có thể ghi của mỗi tiến trình được quản lý riêng nhờ cơ chế copy-on-write và mapping riêng.

Các mapping khác có thể đến từ:

- mmap() ánh xạ tệp vào không gian địa chỉ.
- Anonymous mapping không gắn trực tiếp với một tệp thông thường.
- Vùng shared memory dùng để trao đổi dữ liệu giữa các tiến trình.
- vDSO là vùng do kernel cung cấp để một số thao tác có thể được thực hiện hiệu quả qua mã user-space được ánh xạ.
- Thread-local storage (TLS) cho dữ liệu riêng từng luồng.

Vì vậy, không gian địa chỉ tiến trình không chỉ có năm vùng text, data, BSS, heap và stack. Đây là mô hình nền tảng hữu ích; một tiến trình hiện đại thường có nhiều mapping khác nhau.

## 17. ASLR và địa chỉ thay đổi giữa các lần chạy

**Address Space Layout Randomization (ASLR)** làm ngẫu nhiên một số vị trí vùng nhớ như stack, heap, shared library và base address của executable dạng PIE. Mục tiêu là khiến kẻ tấn công khó dự đoán địa chỉ để khai thác lỗi bộ nhớ.

Hệ quả:

- Địa chỉ của biến heap hoặc stack có thể thay đổi giữa các lần chạy.
- Shared library có thể được ánh xạ ở vị trí khác.
- Executable PIE có thể có base address khác nhau.
- Khoảng cách giữa các vùng và vùng trống có thể thay đổi.

ASLR không thay thế memory safety. Lỗi out-of-bounds, use-after-free hoặc stack overflow vẫn có thể xảy ra; ASLR chỉ là một lớp giảm khả năng khai thác.

## 18. fork(), copy-on-write và exec()

Khi tiến trình gọi fork(), tiến trình con có không gian địa chỉ logic ban đầu gần như bản sao của tiến trình cha. Hệ điều hành thường dùng **copy-on-write (COW)** để tránh sao chép toàn bộ trang ngay lập tức:

1. Cha và con ban đầu có thể cùng tham chiếu các trang vật lý.
2. Các mapping được đánh dấu để phát hiện ghi.
3. Khi một bên ghi vào trang COW, kernel tạo bản sao riêng cho bên đó.
4. Các thay đổi sau đó không làm thay đổi trang riêng của bên còn lại.

~~~mermaid
flowchart TD
    FORK["fork()"] --> SHARED["Cha và con cùng tham chiếu trang ban đầu"]
    SHARED --> WRITE["Một tiến trình ghi vào trang"]
    WRITE --> FAULT["Page fault bảo vệ COW"]
    FAULT --> COPY["Kernel tạo bản sao trang"]
    COPY --> PRIVATE["Tiến trình ghi có trang riêng"]
~~~

exec() thay thế ảnh tiến trình hiện tại bằng một chương trình mới. Các mapping của ảnh cũ được thay thế; tiến trình tiếp tục với image mới, stack mới và entry point mới. File descriptor không có cờ close-on-exec thường được giữ qua exec theo quy tắc POSIX.

## 19. Heap và stack: so sánh vòng đời

| Tiêu chí | Heap | Stack |
|---|---|---|
| Mục đích | Đối tượng cấp phát động | Trạng thái lời gọi hàm và dữ liệu tự động |
| Cách quản lý | malloc/calloc/realloc/free hoặc allocator khác | Theo quy tắc gọi hàm và ABI |
| Thời gian sống | Tới khi được free/realloc làm mất hiệu lực; allocator có thể giữ block để tái sử dụng | Thường gắn với phạm vi thực thi/frame |
| Kích thước | Linh hoạt, phụ thuộc tài nguyên và giới hạn tiến trình | Có giới hạn theo thread/OS/runtime |
| Chia sẻ giữa luồng | Có thể chia sẻ trong cùng tiến trình | Mỗi luồng có stack riêng |
| Lỗi điển hình | Leak, use-after-free, fragmentation, overflow | Stack overflow, dangling pointer tới local |

Không nên xem heap là “bộ nhớ lớn vô hạn” hoặc stack là “bộ nhớ nhỏ cố định”. Cả hai đều có giới hạn và chi phí; heap cần quản lý lifetime, stack cần kiểm soát độ sâu lời gọi và kích thước frame.

## 20. Dangling pointer và lifetime của biến

Một con trỏ chỉ hợp lệ khi đối tượng mà nó trỏ tới còn tồn tại và vùng nhớ vẫn được phép truy cập.

Ví dụ sai:

~~~c
int *bad_pointer(void) {
    int local = 42;
    return &local; /* Trả địa chỉ biến local sắp hết lifetime */
}
~~~

Khi bad_pointer trả về, lifetime của local kết thúc. Con trỏ trả về không còn hợp lệ để dereference; việc sử dụng nó gây undefined behavior.

Ví dụ đúng hơn khi caller chịu trách nhiệm giải phóng:

~~~c
#include <stdlib.h>

int *make_value(void) {
    int *value = malloc(sizeof(*value));
    if (value == NULL) {
        return NULL;
    }
    *value = 42;
    return value;
}
~~~

Caller phải gọi free đúng một lần sau khi không còn dùng đối tượng. Một lựa chọn khác là caller truyền buffer do mình sở hữu vào hàm để tránh cấp phát động.

## 21. Quan sát section và segment bằng công cụ ELF

Trên Linux, sau khi biên dịch chương trình memory_layout:

~~~bash
size memory_layout
readelf -S memory_layout
readelf -l memory_layout
nm -S --size-sort memory_layout
objdump -h memory_layout
~~~

Ý nghĩa:

- size tóm tắt kích thước text, data và BSS theo cách công cụ định nghĩa.
- readelf -S hiển thị section header, trong đó có .text, .rodata, .data và .bss nếu được giữ.
- readelf -l hiển thị program header và các PT_LOAD segment mà loader sử dụng.
- nm -S liệt kê symbol cùng kích thước; symbol B/b thường biểu thị dữ liệu BSS, D/d thường biểu thị dữ liệu khởi tạo, T/t thường biểu thị mã, nhưng ký hiệu phụ thuộc loại symbol và định dạng.
- objdump -h hiển thị header các section.

Một số executable đã strip có thể không còn symbol table đầy đủ. Điều đó không có nghĩa mã hoặc dữ liệu không tồn tại; chỉ là metadata phục vụ công cụ phân tích đã bị loại bỏ.

## 22. Quan sát mapping của tiến trình đang chạy

Có thể chạy chương trình đủ lâu để đọc bản đồ bộ nhớ của nó. Ví dụ thêm lệnh sleep ở cuối chương trình hoặc chạy một ứng dụng thử nghiệm đang chờ input, rồi xem:

~~~bash
cat /proc/<PID>/maps
~~~

Thay <PID> bằng process ID thực tế. Mỗi dòng thường hiển thị:

- Khoảng địa chỉ ảo.
- Quyền truy cập như r-xp hoặc rw-p.
- Offset trong file được ánh xạ.
- Device và inode.
- Đường dẫn file mapping nếu có.

Ví dụ định dạng:

~~~text
55a100000000-55a100001000 r--p 00000000 ... /path/memory_layout
55a100001000-55a100002000 r-xp 00001000 ... /path/memory_layout
55a100002000-55a100003000 r--p 00002000 ... /path/memory_layout
55a100003000-55a100004000 rw-p 00002000 ... /path/memory_layout
55a120000000-55a120021000 rw-p 00000000 00:00 0 [heap]
7ffd...-7ffd... rw-p 00000000 00:00 0 [stack]
~~~

Địa chỉ trong ví dụ chỉ minh họa định dạng, không phải địa chỉ cố định. Mapping thực tế có thể có nhiều dòng cho executable và thư viện; heap có thể không hiện dưới một nhãn đơn giản nếu allocator dùng mmap; stack của các thread khác có thể không được gắn nhãn giống stack của thread chính.

## 23. Bài thực hành

Thực hiện trên Linux hoặc môi trường có compiler GCC/Clang và công cụ binutils:

1. Tạo file memory_layout.c từ ví dụ ở mục 14.
2. Biên dịch với -O0 -g và chạy ít nhất ba lần.
3. Ghi lại địa chỉ của global, static local, automatic local, rodata array và heap allocation.
4. So sánh địa chỉ qua các lần chạy; giải thích vai trò ASLR.
5. Dùng size để xem text/data/BSS.
6. Dùng readelf -S để xác định section .text, .rodata, .data và .bss.
7. Dùng readelf -l để xác định PT_LOAD segment và quyền R/W/X.
8. Giữ tiến trình chạy đủ lâu, đọc /proc/PID/maps và tìm executable, heap, stack, shared library.
9. Thử thay đổi kích thước mảng toàn cục chưa khởi tạo, biên dịch lại và so sánh kích thước BSS.
10. Thử cấp phát một vùng heap lớn hơn, rồi quan sát mapping; không giả định allocator luôn dùng brk.

### Câu hỏi phân tích

1. Vì sao BSS làm tăng kích thước bộ nhớ lúc chạy nhưng không nhất thiết làm executable lớn tương ứng?
2. Biến static local khác biến automatic local ở lifetime và vùng lưu trữ thế nào?
3. Vì sao một biến local có thể không xuất hiện trên stack trong mã máy tối ưu?
4. Vì sao heap allocation có thể xuất hiện trong một mapping anonymous thay vì vùng [heap]?
5. Vì sao các tiến trình chạy cùng executable có thể chia sẻ trang code nhưng có data riêng?
6. fork dùng copy-on-write giúp tiết kiệm chi phí gì?
7. Vì sao exec thay thế ảnh tiến trình nhưng có thể giữ lại một số file descriptor?
8. Section .bss và PT_LOAD segment liên hệ với nhau như thế nào?

## 24. Những nhầm lẫn thường gặp

1. **Cho rằng mọi biến local đều nằm trên stack:** compiler có thể dùng register hoặc tối ưu hóa biến.
2. **Cho rằng biến static local nằm trên stack:** nó có static storage duration và tồn tại suốt vòng đời chương trình.
3. **Cho rằng BSS lưu toàn bộ byte zero trong executable:** BSS thường là section NOBITS và được zero-fill lúc tạo ảnh bộ nhớ.
4. **Cho rằng heap là một dải liên tục duy nhất:** allocator có thể dùng brk, mmap và nhiều arena.
5. **Cho rằng mỗi tiến trình có địa chỉ vật lý riêng:** tiến trình có virtual address space riêng; các trang vật lý có thể được chia sẻ.
6. **Cho rằng stack luôn phát triển xuống:** đây là đặc điểm thường gặp, không phải quy tắc cho mọi kiến trúc.
7. **Cho rằng section và segment là một:** section phục vụ linker/công cụ; program segment phục vụ loader ánh xạ.
8. **Cho rằng .rodata luôn chứa mọi đối tượng const:** cách đặt phụ thuộc compiler, linker và relocation.
9. **Cho rằng free lập tức trả RAM về hệ điều hành:** allocator có thể giữ block để tái sử dụng.
10. **Cho rằng ASLR sửa được lỗi memory safety:** ASLR chỉ làm khó dự đoán địa chỉ, không loại bỏ lỗi.
11. **Cho rằng code luôn được nạp toàn bộ vào RAM khi start:** demand paging có thể nạp trang khi cần.
12. **Cho rằng close hoặc exec luôn làm mọi mapping chia sẻ biến mất ngay lập tức:** lifetime mapping phụ thuộc tiến trình, luồng và tham chiếu còn lại.

## 25. Ghi nhớ

Ảnh tiến trình là không gian địa chỉ ảo chứa các mapping phục vụ chương trình. Text thường chứa mã máy và có quyền đọc/thực thi; rodata chứa dữ liệu chỉ đọc; .data chứa biến toàn cục/static đã khởi tạo; .bss chứa dữ liệu static zero-initialized và thường được zero-fill khi loader tạo mapping. Heap phục vụ cấp phát động, còn stack giữ trạng thái lời gọi hàm và có một vùng riêng cho mỗi luồng.

ELF section mô tả cách linker tổ chức nội dung; program segment như PT_LOAD mô tả cách loader ánh xạ nội dung vào tiến trình. Heap và stack có thể thay đổi khi chạy; thư viện, mmap, TLS và vDSO bổ sung nhiều mapping khác. ASLR làm vị trí vùng nhớ thay đổi; fork có thể dùng copy-on-write; exec thay ảnh tiến trình bằng chương trình mới.

**Khi phân tích một địa chỉ hoặc biến, hãy hỏi lifetime của nó, ai sở hữu vùng nhớ, nó thuộc section/segment nào và mapping có quyền gì.** Đây là cách nối mã nguồn, executable và trạng thái bộ nhớ khi chương trình thực thi.
