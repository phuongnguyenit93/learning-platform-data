# Hành trình một chương trình: từ mã nguồn đến tiến trình đang chạy

Một tệp mã nguồn chưa phải là chương trình đang chạy. Trước khi CPU thực thi được lệnh, mã nguồn phải được xử lý theo ngôn ngữ lập trình, chuyển thành mã máy, liên kết với các thành phần cần thiết, được hệ điều hành nạp vào bộ nhớ và khởi tạo thành một tiến trình. Sau đó, CPU mới thực thi các lệnh của chương trình dưới sự quản lý của hệ điều hành.

Có thể xem hành trình này như một chuỗi chuyển đổi:

**Mã nguồn → tiền xử lý → biên dịch → hợp dịch → liên kết → tệp thực thi → nạp chương trình → khởi tạo runtime → tiến trình đang chạy.**

Mỗi giai đoạn có nhiệm vụ và loại lỗi riêng. Lỗi cú pháp thường xuất hiện khi biên dịch; lỗi thiếu symbol có thể xuất hiện khi liên kết; lỗi thiếu thư viện có thể xảy ra khi nạp; còn lỗi truy cập bộ nhớ hoặc logic thường chỉ xuất hiện khi chương trình thực thi. Hiểu chuỗi này giúp người học đọc được thông báo lỗi, biết công cụ nào cần dùng và giải thích cách một ứng dụng trở thành tiến trình được CPU lập lịch.

Bài học dùng chương trình C trên Linux/ELF làm ví dụ xuyên suốt vì có thể quan sát rõ các bước bằng GCC, binutils và giao diện của hệ điều hành. Các khái niệm tổng quát cũng áp dụng cho nhiều ngôn ngữ và nền tảng, dù tên tệp, định dạng thực thi và runtime có thể khác.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt mã nguồn, mã máy, tệp đối tượng, tệp thực thi và tiến trình.
2. Mô tả các giai đoạn tiền xử lý, biên dịch, hợp dịch và liên kết.
3. Giải thích vai trò của symbol, relocation, thư viện tĩnh và thư viện động.
4. Nhận diện cấu trúc cơ bản của tệp ELF và phân biệt section với segment.
5. Mô tả cách hệ điều hành nạp chương trình, thiết lập không gian địa chỉ và khởi tạo stack.
6. Giải thích vai trò của dynamic linker, runtime startup và hàm `main`.
7. Lần theo cách chương trình gọi system call để sử dụng tài nguyên kernel.
8. Phân biệt tệp thực thi với tiến trình, đồng thời mô tả lập lịch và vòng đời tiến trình.
9. Dùng một số công cụ Linux để quan sát tệp thực thi và tiến trình đang chạy.

## 1. Từ mã nguồn đến chương trình đang chạy

### 1.1. Các khái niệm không nên nhầm lẫn

| Khái niệm | Là gì? | Ví dụ |
| --- | --- | --- |
| **Mã nguồn (source code)** | Văn bản được viết theo một ngôn ngữ lập trình | `hello.c`, `main.cpp` |
| **Mã trung gian (intermediate representation)** | Biểu diễn trung gian mà compiler dùng để phân tích/tối ưu | LLVM IR, GIMPLE |
| **Mã hợp dịch (assembly)** | Dạng văn bản gần với lệnh máy của kiến trúc | `hello.s` |
| **Tệp đối tượng (object file)** | Mã máy và metadata chưa nhất thiết được liên kết hoàn chỉnh | `hello.o` |
| **Tệp thực thi (executable)** | Tệp có cấu trúc để hệ điều hành hoặc runtime nạp và chạy | ELF executable trên Linux |
| **Tiến trình (process)** | Một lần thực thi được hệ điều hành quản lý, có trạng thái và tài nguyên | PID 2450 |
| **Luồng (thread)** | Đơn vị thực thi được lập lịch bên trong tiến trình hoặc theo mô hình runtime | Main thread của ứng dụng |

Một tệp thực thi có thể được chạy nhiều lần để tạo nhiều tiến trình. Các tiến trình có thể dùng chung một tệp thực thi trên đĩa nhưng có trạng thái, không gian địa chỉ và PID riêng. Ngược lại, một tiến trình có thể tạo thêm luồng để thực hiện nhiều công việc trong cùng không gian địa chỉ.

### 1.2. Bức tranh tổng thể

~~~mermaid
flowchart TD
    A["Mã nguồn .c / .cpp"] --> B["Tiền xử lý"]
    B --> C["Biên dịch"]
    C --> D["Hợp dịch"]
    D --> E["Tệp đối tượng .o"]
    E --> F["Liên kết"]
    F --> G["Tệp thực thi"]
    G --> H["Shell / runtime yêu cầu chạy"]
    H --> I["execve và bộ nạp của kernel"]
    I --> J["Ánh xạ bộ nhớ, stack, thư viện"]
    J --> K["Runtime startup"]
    K --> L["main()"]
    L --> M["Tiến trình thực thi"]
~~~

Các bước có thể được công cụ gộp lại. Ví dụ, lệnh `gcc hello.c -o hello` thường gọi tiền xử lý, compiler, assembler và linker trong một lần chạy. Việc hiểu từng bước giúp ta tách quy trình khi cần kiểm tra lỗi hoặc nghiên cứu kết quả trung gian.

### 1.3. Biên dịch và thông dịch

Không phải mọi ngôn ngữ đều tạo ra một tệp mã máy độc lập theo cùng cách:

- **Biên dịch native:** mã nguồn được biên dịch thành mã máy cho kiến trúc đích, thường được liên kết thành executable hoặc thư viện.
- **Thông dịch:** runtime đọc và thực hiện chương trình theo một mô hình thông dịch.
- **Bytecode và virtual machine:** mã nguồn được biên dịch thành bytecode; runtime/VM thực thi hoặc biên dịch tiếp.
- **JIT (Just-in-Time compilation):** một phần mã được biên dịch thành mã máy trong lúc chương trình chạy, thường dựa trên hành vi thực tế.

Một ứng dụng Java thường được biên dịch thành bytecode rồi JVM nạp và thực thi; JavaScript engine có thể thông dịch và JIT; C thường được biên dịch thành mã máy native. Tuy nhiên, các mô hình có thể kết hợp: runtime của ngôn ngữ thông dịch cũng có thể dùng mã máy native cho các thư viện hoặc đoạn mã đã tối ưu.

## 2. Tiền xử lý (preprocessing)

### 2.1. Tiền xử lý làm gì?

Trong C/C++, tiền xử lý xử lý các chỉ thị bắt đầu bằng dấu `#` trước khi compiler phân tích cú pháp chính. Những công việc phổ biến:

- Mở rộng macro bằng `#define`.
- Chèn nội dung header qua `#include`.
- Chọn nhánh biên dịch bằng `#if`, `#ifdef`, `#ifndef`.
- Xử lý một số chỉ thị như `#pragma` theo compiler.

Ví dụ:

~~~c
#include <stdio.h>

#define GREETING "Xin chao"

int main(void) {
    printf("%s\n", GREETING);
    return 0;
}
~~~

Sau tiền xử lý, nội dung header được đưa vào đơn vị biên dịch và macro `GREETING` được thay bằng chuỗi tương ứng. File kết quả thường lớn hơn mã nguồn ban đầu rất nhiều vì header có thể bao gồm nhiều khai báo và header khác.

### 2.2. Quan sát kết quả tiền xử lý

Với GCC:

~~~sh
gcc -E hello.c -o hello.i
~~~

- `-E` yêu cầu dừng sau tiền xử lý.
- `hello.i` chứa mã đã mở rộng macro và chèn header.
- Compiler chưa tạo mã máy ở bước này.

Không nên sửa trực tiếp file tiền xử lý để thay đổi logic ứng dụng trừ khi có mục đích thử nghiệm. Đây là sản phẩm trung gian hữu ích để kiểm tra macro, include path và nhánh điều kiện.

### 2.3. Header không phải bản thân thư viện

Một header thường cung cấp khai báo hàm, kiểu dữ liệu, macro và giao diện cần thiết khi biên dịch. Nó không nhất thiết chứa phần triển khai thực tế của hàm.

Ví dụ `stdio.h` khai báo giao diện như `printf`; phần triển khai của thư viện C được cung cấp bởi thư viện được liên kết vào chương trình. Vì vậy, việc compiler tìm thấy header không bảo đảm linker tìm được thư viện tương ứng.

## 3. Biên dịch (compilation)

### 3.1. Compiler phân tích và chuyển đổi mã

Sau tiền xử lý, compiler thường thực hiện các công việc:

1. **Lexical analysis:** chia chuỗi ký tự thành token như từ khóa, tên biến, toán tử và hằng số.
2. **Parsing:** kiểm tra cấu trúc cú pháp và xây dựng cây cú pháp.
3. **Semantic analysis:** kiểm tra kiểu dữ liệu, khai báo, phạm vi tên và các quy tắc ngữ nghĩa.
4. **Intermediate representation:** chuyển chương trình sang một dạng trung gian thuận tiện cho phân tích và tối ưu.
5. **Optimization:** biến đổi mã để giảm công việc hoặc tận dụng kiến trúc đích mà vẫn giữ semantics được yêu cầu.
6. **Code generation:** tạo mã hợp dịch hoặc mã máy cho kiến trúc đích.

Tên gọi và thứ tự chi tiết thay đổi theo compiler. Một compiler có thể có nhiều IR, nhiều vòng tối ưu và các bước đặc thù cho kiến trúc.

### 3.2. Ví dụ lỗi ở giai đoạn biên dịch

~~~c
int main(void) {
    int count = 10
    return count;
}
~~~

Dòng khai báo thiếu dấu chấm phẩy. Compiler có thể báo lỗi cú pháp và không tạo được tệp đối tượng hợp lệ. Đây là lỗi khác với lỗi linker không tìm thấy hàm được khai báo.

Ví dụ khác:

~~~c
int main(void) {
    return unknown_function();
}
~~~

Compiler có thể phát cảnh báo hoặc lỗi về khai báo hàm tùy chuẩn C và chế độ compiler; nếu vẫn tạo object trong trường hợp cho phép, linker sau đó có thể báo không tìm thấy định nghĩa symbol. Trong C hiện đại, gọi hàm không có khai báo phù hợp không phải cách viết hợp lệ.

### 3.3. Tạo mã hợp dịch

Có thể yêu cầu GCC dừng ở mã hợp dịch:

~~~sh
gcc -S hello.c -o hello.s
~~~

File `hello.s` là văn bản assembly theo kiến trúc và cú pháp mà compiler lựa chọn. Có thể thấy các lệnh tải, lưu, cộng, nhảy, gọi hàm và các chỉ thị dữ liệu.

Assembly giúp quan sát compiler đã chuyển biểu thức cấp cao thành lệnh máy như thế nào. Nhưng không nên kỳ vọng mỗi dòng C tương ứng đúng một dòng assembly: tối ưu hóa có thể loại bỏ biến, gộp biểu thức, inline hàm hoặc thay đổi thứ tự lệnh trong phạm vi được phép.

### 3.4. Tối ưu hóa và tính đúng

Compiler có thể áp dụng tối ưu hóa ở mức `-O0`, `-O1`, `-O2`, `-O3` hoặc các cấu hình khác. Tối ưu hóa có thể làm:

- Loại bỏ phép tính không ảnh hưởng kết quả.
- Inline một số hàm.
- Tối ưu vòng lặp.
- Phân bổ biến vào thanh ghi.
- Sắp xếp lại lệnh khi semantics cho phép.
- Vectorize một số vòng lặp để xử lý nhiều phần tử trong một lệnh SIMD.

Tối ưu hóa không được phép tùy tiện thay đổi hành vi được ngôn ngữ bảo đảm. Tuy nhiên, hành vi không xác định (undefined behavior) trong C/C++ có thể khiến compiler giả định rằng tình huống đó không xảy ra và tạo ra kết quả bất ngờ nếu chương trình vi phạm quy tắc ngôn ngữ.

## 4. Hợp dịch (assembly)

### 4.1. Assembly thành mã máy

Assembler chuyển assembly thành mã máy và tạo **tệp đối tượng**. Tệp object thường chứa:

- Các byte lệnh máy.
- Dữ liệu tĩnh và dữ liệu khởi tạo.
- Bảng symbol.
- Thông tin relocation.
- Metadata định dạng tệp và tùy chọn debug.

Trên Linux, object file phổ biến có định dạng ELF relocatable (ET_REL). Nó chưa nhất thiết có thể chạy trực tiếp như một chương trình hoàn chỉnh vì địa chỉ cuối cùng và một số symbol còn phải được linker xử lý.

~~~sh
gcc -c hello.c -o hello.o
file hello.o
readelf -h hello.o
~~~

Lệnh `-c` yêu cầu biên dịch và hợp dịch nhưng không liên kết thành executable.

### 4.2. Symbol là gì?

**Symbol** là tên được dùng để đại diện cho một thực thể trong chương trình, chẳng hạn:

- Hàm `main`.
- Hàm `printf` được tham chiếu từ thư viện.
- Biến toàn cục.
- Một đối tượng hoặc hàm được định nghĩa trong tệp object khác.

Symbol có thể được định nghĩa trong object hiện tại, được khai báo là cần tìm ở nơi khác, hoặc bị loại bỏ/ẩn theo quy tắc liên kết. Linker dùng bảng symbol để kết nối các tham chiếu với định nghĩa tương ứng.

### 4.3. Relocation

Khi assembler tạo object, nó có thể chưa biết địa chỉ cuối cùng của một hàm hoặc biến ở executable. Nó để lại thông tin **relocation** để linker hoặc dynamic loader cập nhật tham chiếu khi biết vị trí phù hợp.

Ví dụ object A gọi hàm `calculate` được định nghĩa trong object B. Khi tạo object A, địa chỉ cuối cùng của `calculate` chưa chắc đã biết. Linker kết hợp hai object, tìm symbol và áp dụng relocation để lệnh gọi trỏ đúng vị trí.

Relocation cũng quan trọng với executable PIE và thư viện dùng chung, vì chúng có thể được nạp tại địa chỉ khác nhau giữa các lần chạy.

## 5. Liên kết (linking)

### 5.1. Linker làm gì?

**Linker** kết hợp các tệp object và thư viện thành một executable hoặc thư viện mới. Các nhiệm vụ thường gồm:

- Kết hợp các section tương ứng.
- Tìm và giải quyết symbol giữa nhiều object.
- Xử lý relocation.
- Tạo segment và metadata cần cho loader.
- Ghi entry point và thông tin phụ thuộc thư viện.
- Áp dụng các lựa chọn như static linking, dynamic linking và PIE.

Ví dụ chương trình gồm hai tệp:

~~~c
/* main.c */
#include <stdio.h>

int add(int a, int b);

int main(void) {
    printf("%d\n", add(4, 5));
    return 0;
}
~~~

~~~c
/* math.c */
int add(int a, int b) {
    return a + b;
}
~~~

Biên dịch riêng rồi liên kết:

~~~sh
gcc -c main.c -o main.o
gcc -c math.c -o math.o
gcc main.o math.o -o calculator
./calculator
~~~

Kết quả:

~~~text
9
~~~

Nếu bỏ `math.o` khỏi lệnh liên kết, linker sẽ không tìm thấy định nghĩa symbol `add` và thường báo lỗi undefined reference.

### 5.2. Thư viện tĩnh

Thư viện tĩnh (static library) thường là tập hợp object file được đóng gói, ví dụ archive `.a` trên Linux. Linker lấy các object cần thiết từ thư viện và đưa mã liên quan vào executable.

Ưu điểm:

- Không cần tìm đúng shared library tương ứng lúc chạy cho phần mã đã liên kết tĩnh.
- Dễ triển khai trong một số môi trường hạn chế thư viện runtime.
- Phiên bản mã thư viện được đóng vào executable tại thời điểm liên kết.

Hạn chế:

- Executable thường lớn hơn.
- Nếu thư viện được cập nhật, chương trình đã liên kết tĩnh thường cần build lại để nhận bản sửa.
- Nhiều executable có thể chứa các bản sao của cùng mã thư viện.

Liên kết tĩnh hoàn toàn với mọi thành phần hệ thống không phải lúc nào cũng đơn giản; một số thư viện hoặc chức năng có thể vẫn phụ thuộc môi trường runtime.

### 5.3. Thư viện động

Thư viện động (shared library) được nạp và dùng trong lúc chương trình chạy. Trên Linux thường gặp tên `.so`; trên Windows là `.dll`; trên macOS là `.dylib`.

Ưu điểm:

- Nhiều tiến trình có thể dùng chung các trang mã thư viện trong RAM.
- Có thể cập nhật thư viện độc lập với từng executable nếu tương thích ABI.
- Executable thường nhỏ hơn so với nhúng toàn bộ mã thư viện.

Hạn chế:

- Khi chạy cần tìm được đúng thư viện và phiên bản tương thích.
- Thay đổi ABI hoặc thiếu thư viện có thể làm chương trình không khởi động.
- Quá trình nạp, relocation và symbol resolution có chi phí.

### 5.4. Dynamic linker/loader

Với executable ELF liên kết động, tệp thường có một mục `PT_INTERP` chỉ đường dẫn đến dynamic linker/loader, ví dụ một loader của glibc trên Linux. Khi kernel nạp executable, nó có thể nạp loader này; loader tiếp tục tìm shared library, ánh xạ chúng, xử lý relocation và chuẩn bị chuyển điều khiển tới chương trình.

Cần phân biệt:

- **Static linker:** chạy trong quá trình build, tạo executable hoặc thư viện từ object và thư viện.
- **Dynamic linker/loader:** chạy lúc khởi động chương trình, nạp shared library và xử lý các liên kết động cần thiết.

Tên “linker” đôi khi được dùng cho cả hai, nhưng chúng hoạt động ở hai giai đoạn khác nhau.

### 5.5. Kiểm tra phụ thuộc thư viện

Trên Linux:

~~~sh
readelf -d calculator
~~~

Có thể thấy các mục dynamic như `NEEDED`, chỉ ra thư viện mà executable yêu cầu. Để xem đường dẫn interpreter:

~~~sh
readelf -l calculator
~~~

Tìm segment `INTERP`. Công cụ `ldd` cũng thường được dùng để hiển thị thư viện động được phân giải trên một hệ thống, nhưng không nên chạy `ldd` với executable không đáng tin cậy; tùy nền tảng/cách triển khai, việc kiểm tra có thể kích hoạt mã. Với tệp không đáng tin, ưu tiên đọc metadata bằng `readelf` hoặc công cụ phân tích tĩnh phù hợp.

## 6. Tệp thực thi ELF trên Linux

### 6.1. ELF là gì?

**ELF (Executable and Linkable Format)** là định dạng nhị phân được dùng phổ biến trên Linux cho executable, object file, shared library và core dump.

ELF header cho biết các thông tin như:

- Kiểu tệp: relocatable, executable, shared object hoặc core.
- Kiến trúc đích và class 32/64 bit.
- Endianness.
- Entry point.
- Vị trí và kích thước program header table.
- Vị trí và kích thước section header table.

Có thể xem ELF header bằng:

~~~sh
readelf -h calculator
~~~

Không phải mọi nền tảng đều dùng ELF. Windows thường dùng PE/COFF; macOS dùng Mach-O. Các khái niệm object, symbol, segment, relocation và loader vẫn có thể xuất hiện dưới tên/định dạng tương ứng.

### 6.2. Section và segment khác nhau thế nào?

Đây là điểm quan trọng khi đọc ELF:

- **Section** phục vụ góc nhìn liên kết và phân tích: `.text`, `.rodata`, `.data`, `.bss`, symbol table, relocation và debug information.
- **Segment** phục vụ góc nhìn nạp chương trình: program header mô tả các vùng cần ánh xạ vào bộ nhớ cùng quyền truy cập và kích thước.

Một segment có thể chứa nhiều section. Kernel loader thường dựa vào program headers, đặc biệt các segment `PT_LOAD`, để ánh xạ executable vào không gian địa chỉ. Không nên cho rằng kernel phải nạp từng section riêng lẻ.

| Section thường gặp | Nội dung |
| --- | --- |
| `.text` | Lệnh máy |
| `.rodata` | Dữ liệu chỉ đọc như chuỗi hằng |
| `.data` | Biến toàn cục/static đã khởi tạo |
| `.bss` | Biến toàn cục/static chưa khởi tạo hoặc khởi tạo zero |
| `.symtab` | Bảng symbol đầy đủ nếu được giữ lại |
| `.strtab` | Chuỗi tên symbol |
| `.debug_*` | Thông tin debug nếu build có tạo |

`.bss` thường không cần lưu toàn bộ byte zero trong tệp. Metadata của section/segment mô tả kích thước cần cấp phát; loader thiết lập phần bộ nhớ tương ứng ở trạng thái zero theo quy tắc định dạng.

### 6.3. Quyền của segment

Các segment nạp vào bộ nhớ thường có quyền như:

- Read (R): đọc.
- Write (W): ghi.
- Execute (X): thực thi lệnh.

Phân quyền giúp giảm nguy cơ dữ liệu bị thực thi như mã hoặc mã bị sửa ngoài ý muốn. Một vùng code thường được ánh xạ đọc/thực thi, còn vùng data thường đọc/ghi và không thực thi. Chính sách cụ thể phụ thuộc executable, loader, kernel và kiến trúc.

## 7. Hệ điều hành nạp chương trình

### 7.1. Shell yêu cầu chạy một lệnh

Khi người dùng nhập:

~~~sh
./calculator 12 30
~~~

Shell phân tích lệnh, tách tên chương trình và tham số, tìm executable theo đường dẫn hoặc biến môi trường PATH nếu không có đường dẫn tường minh, rồi yêu cầu hệ điều hành chạy chương trình.

Một shell thông thường có thể tạo tiến trình con bằng `fork` hoặc cơ chế tương đương, rồi tiến trình con gọi `execve` để thay thế image hiện tại bằng chương trình mới. Shell cha thường chờ tiến trình con hoàn tất nếu lệnh chạy foreground; với lệnh background, shell có thể tiếp tục nhận lệnh khác.

Không phải mọi lệnh shell đều tạo tiến trình mới. Lệnh built-in như `cd` thường được shell thực hiện ngay trong tiến trình shell vì thay đổi thư mục làm việc của một tiến trình con sẽ không thay đổi thư mục của shell cha.

### 7.2. execve làm gì?

Trên Unix/Linux, `execve(path, argv, envp)` yêu cầu kernel thay thế chương trình đang chạy trong tiến trình gọi bằng một chương trình mới.

Các điểm quan trọng:

- `execve` thường không tạo PID mới; tiến trình gọi giữ PID của nó.
- Không gian địa chỉ cũ được thay bằng image mới nếu exec thành công.
- Kernel kiểm tra quyền thực thi và định dạng tệp.
- Kernel thiết lập các mapping cần thiết, stack ban đầu và thông tin truyền cho chương trình.
- Descriptor được đánh dấu close-on-exec sẽ được đóng; các descriptor khác có thể tiếp tục tồn tại theo quy tắc.
- Nếu exec thành công, luồng điều khiển không quay lại dòng lệnh sau lời gọi exec trong image cũ.

Nếu shell đã fork một tiến trình con rồi child gọi execve, PID của child được giữ nguyên trong suốt việc thay image. Đó là lý do process ID hiển thị trong công cụ quản lý tiến trình tương ứng với tiến trình con được tạo trước khi chương trình mới chạy.

### 7.3. Kernel ánh xạ executable vào bộ nhớ

Với executable ELF, kernel đọc header và program headers để xác định các segment cần nạp. Các vùng `PT_LOAD` được ánh xạ vào không gian địa chỉ ảo với quyền thích hợp. Một số trang có thể được nạp theo cơ chế demand paging: chúng chỉ được đưa vào RAM vật lý khi tiến trình truy cập.

Kernel cũng cần thiết lập:

- Stack ban đầu chứa tham số dòng lệnh, biến môi trường và auxiliary vector.
- Vùng dữ liệu zero-initialized tương ứng với phần memory size lớn hơn file size của segment.
- Entry point để bắt đầu thực thi.
- Trạng thái tiến trình và luồng ban đầu.
- Dynamic linker nếu executable yêu cầu `PT_INTERP`.

Không phải toàn bộ executable luôn được đọc hết vào RAM ngay lúc khởi động. Memory mapping và demand paging cho phép hệ thống nạp trang theo nhu cầu.

### 7.4. Stack ban đầu, argv và envp

Chương trình C nhận tham số qua:

~~~c
int main(int argc, char *argv[])
~~~

- `argc`: số phần tử trong mảng đối số.
- `argv`: mảng con trỏ tới chuỗi đối số; `argv[0]` thường là tên/đường dẫn được dùng để gọi chương trình.
- Biến môi trường được truyền qua môi trường tiến trình và có thể truy cập bằng `getenv` hoặc thông qua `envp` ở một số giao diện runtime.

Kernel chuẩn bị các chuỗi và con trỏ ban đầu trên stack theo ABI của nền tảng. Runtime C thiết lập các cấu trúc cần thiết trước khi gọi `main`.

## 8. Không gian địa chỉ của tiến trình

### 8.1. Các vùng bộ nhớ thường gặp

Một tiến trình native thường có nhiều vùng ánh xạ:

~~~text
Không gian địa chỉ ảo của một tiến trình (mô hình khái quát)

Địa chỉ cao
┌──────────────────────────────────────┐
│ Stack của luồng chính                │
│ argv, envp và khung gọi hàm           │
├──────────────────────────────────────┤
│ Vùng mmap / shared libraries         │
│ dynamic linker và các mapping khác   │
├──────────────────────────────────────┤
│ Heap                                 │
│ cấp phát động, ví dụ malloc          │
├──────────────────────────────────────┤
│ BSS                                  │
│ biến toàn cục/static chưa khởi tạo   │
├──────────────────────────────────────┤
│ Data                                 │
│ biến toàn cục/static đã khởi tạo     │
├──────────────────────────────────────┤
│ Text / code                          │
│ lệnh máy của chương trình            │
└──────────────────────────────────────┘
Địa chỉ thấp
~~~

Sơ đồ không thể hiện tỷ lệ thật và thứ tự chính xác có thể thay đổi theo kiến trúc, ABI, ASLR, linker và runtime. Stack thường phát triển theo hướng địa chỉ giảm trên nhiều kiến trúc phổ biến; heap có cách quản lý riêng và không phải lúc nào cũng là một vùng liên tục đơn giản.

### 8.2. ASLR

**ASLR (Address Space Layout Randomization)** làm ngẫu nhiên một số vị trí vùng nhớ khi chương trình được nạp, chẳng hạn vị trí stack, mmap, thư viện và executable PIE. Mục tiêu là khiến kẻ tấn công khó đoán địa chỉ chính xác của mã hoặc dữ liệu.

ASLR không thay thế kiểm tra biên, memory-safe programming hay các cơ chế bảo vệ khác. Nó là một lớp giảm khả năng khai thác; hiệu quả phụ thuộc entropy, cấu hình, loại executable và việc có rò rỉ địa chỉ hay không.

### 8.3. Heap và stack không giống nhau

- **Stack:** thường chứa khung gọi hàm, biến cục bộ có thời gian sống gắn với lời gọi và địa chỉ trả về. Việc cấp phát/thu hồi thường tự động theo quy tắc gọi hàm.
- **Heap:** dùng cho đối tượng cấp phát động; chương trình hoặc allocator quản lý vòng đời thông qua các API như malloc/free.

Không phải mọi biến cục bộ đều chắc chắn nằm trên stack: compiler có thể đặt giá trị trong thanh ghi hoặc tối ưu loại bỏ. Tương tự, heap có thể gồm nhiều vùng do allocator quản lý và không nhất thiết chỉ có một mapping.

## 9. Dynamic loader và runtime startup

### 9.1. Dynamic loader chạy trước main

Với executable liên kết động, kernel nạp dynamic linker được chỉ định trong `PT_INTERP`. Dynamic linker có thể:

1. Đọc danh sách thư viện cần thiết.
2. Tìm thư viện theo quy tắc tìm kiếm của hệ thống.
3. Ánh xạ các shared library vào không gian địa chỉ.
4. Xử lý relocation và symbol resolution.
5. Chuẩn bị các cấu trúc runtime cần thiết.
6. Chuyển quyền điều khiển sang điểm khởi đầu của chương trình.

Các cơ chế như lazy binding hoặc immediate binding ảnh hưởng thời điểm một số symbol được giải quyết. Chi tiết phụ thuộc ABI, linker, loader và cấu hình.

### 9.2. Vì sao main không phải lệnh đầu tiên?

Trong chương trình C native trên Linux, điểm vào của executable thường là symbol như `_start`, không phải `main`. Mã khởi động từ C runtime (CRT) thiết lập môi trường chạy, xử lý một số khởi tạo thư viện và global constructor theo nền tảng, sau đó gọi `main`.

Khi `main` trả về, runtime thường chuyển giá trị trả về thành mã thoát của tiến trình và gọi cơ chế kết thúc phù hợp. Vì vậy, `main` là điểm vào ở mức ngôn ngữ C mà lập trình viên thường viết, còn `_start` là điểm vào ở mức executable/ABI.

~~~text
Kernel nạp executable
        │
        ▼
Dynamic linker (nếu cần)
        │
        ▼
Entry point: _start
        │
        ▼
C runtime startup
        │
        ├── chuẩn bị môi trường runtime
        ├── chạy các khởi tạo cần thiết
        ▼
      main()
        │
        ▼
  return / exit()
        │
        ▼
Kernel thu hồi tài nguyên
~~~

Executable viết bằng ngôn ngữ khác có thể dùng entry point và runtime startup khác. Ví dụ JVM khởi tạo runtime và class loader trước khi gọi phương thức main của ứng dụng Java.

## 10. Khi chương trình chạy: CPU, thư viện và kernel

### 10.1. CPU thực thi lệnh máy

Sau khi runtime chuyển điều khiển đến chương trình, CPU thực hiện chu trình lấy lệnh, giải mã và thực thi theo kiến trúc. Bộ đếm chương trình (program counter/instruction pointer) xác định vị trí lệnh tiếp theo; thanh ghi giữ toán hạng và trạng thái tạm.

Lệnh có thể:

- Tính toán số học/logic trong ALU.
- Đọc hoặc ghi bộ nhớ qua hệ thống cache và MMU.
- Rẽ nhánh hoặc gọi hàm.
- Thực hiện lệnh đặc biệt để chuyển sang kernel hoặc xử lý ngắt.

Mã máy được thực thi trên CPU; hệ điều hành không cần diễn giải từng dòng C sau khi chương trình native đã được nạp.

### 10.2. User mode và kernel mode

Ứng dụng thông thường chạy ở **user mode**, nơi quyền truy cập phần cứng và vùng nhớ bị giới hạn. Kernel chạy ở **kernel mode** với quyền cao hơn để quản lý bộ nhớ, tiến trình, thiết bị và tài nguyên hệ thống.

Khi chương trình cần đọc tệp, tạo socket hoặc yêu cầu bộ nhớ từ kernel, nó dùng system call hoặc API runtime dẫn đến system call. CPU chuyển sang chế độ đặc quyền theo cơ chế kiến trúc; kernel xác minh tham số, thực hiện thao tác rồi trả kết quả.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng (user mode)
    participant Lib as Thư viện/runtime
    participant Kernel as Kernel (kernel mode)
    participant Dev as Thiết bị / filesystem
    App->>Lib: gọi API đọc dữ liệu
    Lib->>Kernel: system call read
    Kernel->>Kernel: kiểm tra descriptor và quyền
    Kernel->>Dev: yêu cầu dữ liệu nếu cần
    Dev-->>Kernel: dữ liệu / trạng thái
    Kernel-->>Lib: trả số byte hoặc lỗi
    Lib-->>App: trả kết quả API
~~~

Không phải mọi lời gọi hàm thư viện đều tạo system call. Ví dụ, một số thao tác chuỗi hoặc phép tính chỉ chạy trong user space. Một API như `printf` có thể định dạng và buffer dữ liệu ở user space, sau đó mới gọi `write` để chuyển dữ liệu xuống kernel.

### 10.3. File descriptor và tài nguyên

Trên Unix/Linux, tiến trình dùng file descriptor để tham chiếu tệp, pipe, socket và một số đối tượng I/O. Các số phổ biến ban đầu:

- 0: standard input (stdin).
- 1: standard output (stdout).
- 2: standard error (stderr).

Khi chương trình gọi `open`, kernel tạo hoặc tìm đối tượng mở phù hợp và trả descriptor. Khi gọi `read` hoặc `write`, kernel dùng descriptor để xác định đối tượng và kiểm tra quyền. Descriptor thuộc bảng của tiến trình; đối tượng kernel phía sau có thể được tham chiếu bởi nhiều descriptor hoặc nhiều tiến trình theo quy tắc hệ điều hành.

### 10.4. Buffered I/O

Hàm `printf` thuộc thư viện C. Nó có thể ghi dữ liệu vào buffer trong user space và chỉ gọi `write` khi buffer đầy, khi flush hoặc khi chương trình kết thúc bình thường. Vì vậy, một lời gọi `printf` không nhất thiết tương ứng đúng một system call `write`.

Điều này quan trọng khi quan sát bằng `strace`: số lần system call có thể ít hơn số lần gọi hàm thư viện. Khi chương trình bị dừng bất thường, dữ liệu còn nằm trong buffer user space có thể không được flush.

## 11. Tiến trình được lập lịch như thế nào?

### 11.1. Process không chiếm CPU liên tục

Hệ điều hành quản lý nhiều tiến trình và luồng nhưng số lõi CPU hữu hạn. **Scheduler** quyết định luồng nào được chạy trên lõi nào và trong khoảng thời gian nào.

Các trạng thái tiến trình/luồng thường được mô tả khái quát:

- **Running:** đang thực thi trên CPU.
- **Runnable/Ready:** sẵn sàng chạy, đang chờ được cấp CPU.
- **Blocked/Waiting:** đang chờ I/O, sự kiện hoặc tài nguyên.
- **Stopped:** bị tạm dừng theo cơ chế hệ điều hành.
- **Zombie (trên Unix/Linux):** tiến trình đã kết thúc nhưng còn thông tin trạng thái chờ tiến trình cha thu nhận.

Tên trạng thái và mô hình chi tiết phụ thuộc hệ điều hành. Trên Linux, công cụ `ps` hiển thị các trạng thái như R, S, D, T, Z theo quy ước của nó.

### 11.2. Context switch

Khi chuyển CPU từ luồng này sang luồng khác, kernel lưu trạng thái cần thiết của luồng hiện tại và khôi phục trạng thái của luồng tiếp theo. Công việc này gọi là **context switch**.

Trạng thái có thể gồm:

- Thanh ghi CPU và instruction pointer.
- Stack pointer.
- Thông tin scheduling.
- Thông tin không gian địa chỉ và trạng thái bảo vệ.
- Trạng thái liên quan đến floating point/SIMD khi cần.

Context switch có chi phí: thời gian kernel, ảnh hưởng cache/TLB và mất locality. Nhiều luồng hơn không tự động làm chương trình nhanh hơn; quá nhiều luồng runnable có thể tăng tranh chấp CPU và chi phí chuyển đổi.

### 11.3. Khi nào tiến trình chờ?

Một tiến trình có thể chuyển sang blocked khi:

- Chờ đọc dữ liệu từ ổ đĩa hoặc mạng.
- Chờ một mutex/condition variable.
- Chờ tiến trình con kết thúc.
- Chờ timer hoặc sự kiện.
- Chờ buffer hoặc tài nguyên chưa sẵn sàng.

Khi sự kiện hoàn tất, kernel đưa luồng về trạng thái runnable. Scheduler sẽ cấp CPU khi phù hợp. Đây là cách hệ điều hành chia sẻ CPU giữa các chương trình trong khi chúng chờ I/O hoặc phối hợp với nhau.

## 12. Vòng đời một tiến trình

Một vòng đời phổ biến trên Unix/Linux:

~~~text
Shell / tiến trình cha
       │
       ├── fork() hoặc posix_spawn()
       │       │
       │       ▼
       │    Tiến trình con
       │       │
       │       ├── execve() nạp chương trình mới
       │       │
       │       ▼
       │    Running / Runnable
       │       │
       │       ├── chờ I/O / sự kiện ──> Blocked
       │       │                         │
       │       │                         └── sự kiện xong ──> Runnable
       │       │
       │       ├── kết thúc
       │       ▼
       │    Exit / Zombie (tạm thời)
       │       │
       └── wait()/waitpid() thu nhận trạng thái
               │
               ▼
          Tài nguyên được thu hồi
~~~

Các ý cần nhớ:

- `fork` tạo tiến trình con trên Unix/Linux; `execve` thay image chương trình trong tiến trình gọi.
- Một tiến trình có thể kết thúc bình thường bằng mã thoát hoặc do tín hiệu/lỗi.
- Tiến trình cha có thể dùng `wait`/`waitpid` để thu nhận trạng thái tiến trình con.
- Kernel thu hồi phần lớn tài nguyên khi tiến trình kết thúc; trạng thái zombie giữ lại một phần thông tin đến khi được thu nhận.
- Trên Windows, API tạo tiến trình và quản lý vòng đời có mô hình riêng; không nên áp dụng nguyên xi thuật ngữ fork/exec cho mọi nền tảng.

## 13. Ví dụ thực hành xuyên suốt

### 13.1. Mã nguồn C

Lưu nội dung sau vào `hello.c`:

~~~c
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int initialized_global = 42;
int zero_initialized_global;

int main(int argc, char *argv[]) {
    int local_value = 7;
    int *heap_value = malloc(sizeof(*heap_value));

    if (heap_value == NULL) {
        perror("malloc");
        return 1;
    }

    *heap_value = 99;

    printf("PID: %ld\n", (long)getpid());
    printf("argc: %d\n", argc);
    printf("argv[0]: %s\n", argc > 0 ? argv[0] : "(none)");
    printf("HOME: %s\n", getenv("HOME") ? getenv("HOME") : "(unset)");

    printf("global: %p\n", (void *)&initialized_global);
    printf("bss:    %p\n", (void *)&zero_initialized_global);
    printf("local:  %p\n", (void *)&local_value);
    printf("heap:   %p\n", (void *)heap_value);

    free(heap_value);
    return 0;
}
~~~

Chương trình minh họa PID, tham số dòng lệnh, biến môi trường và một số địa chỉ biến. Địa chỉ in ra thay đổi giữa các lần chạy nếu ASLR hoạt động; bố cục cũng phụ thuộc compiler và kiến trúc. Không dùng các địa chỉ này để suy ra layout cố định của mọi tiến trình.

### 13.2. Tách các giai đoạn build

~~~sh
# 1. Tiền xử lý
gcc -E hello.c -o hello.i

# 2. Biên dịch thành assembly
gcc -S hello.c -o hello.s

# 3. Hợp dịch thành object
gcc -c hello.c -o hello.o

# 4. Liên kết thành executable
gcc hello.o -o hello

# 5. Chạy và truyền tham số
./hello first second
~~~

Lệnh GCC driver tự chọn compiler, assembler và linker phù hợp. Các file `.i`, `.s`, `.o` giúp quan sát từng sản phẩm trung gian. Nếu chỉ cần build thông thường, có thể dùng một lệnh:

~~~sh
gcc -Wall -Wextra -O2 hello.c -o hello
~~~

### 13.3. Quan sát định dạng và symbol

~~~sh
file hello
readelf -h hello
readelf -l hello
readelf -S hello
readelf -d hello
nm hello
objdump -d hello
~~~

- `file`: nhận diện loại tệp, kiến trúc và một số đặc điểm.
- `readelf -h`: đọc ELF header.
- `readelf -l`: xem program headers/segments.
- `readelf -S`: xem section headers.
- `readelf -d`: xem dynamic section nếu có.
- `nm`: liệt kê symbol theo khả năng thông tin còn giữ.
- `objdump -d`: disassemble mã máy thành assembly.

Executable đã strip có thể không còn đầy đủ symbol/debug information; kết quả `nm` vì thế có thể ít hơn object file.

### 13.4. Quan sát system call

Trên Linux có thể dùng `strace` để theo dõi system call của chương trình:

~~~sh
strace -f -e trace=execve,openat,mmap,brk,read,write,close ./hello first
~~~

Có thể thấy các hoạt động như:

- `execve`: nạp image chương trình.
- `openat`: mở tệp, chẳng hạn shared library hoặc cấu hình.
- `mmap`: ánh xạ vùng nhớ, thư viện hoặc file.
- `brk`: điều chỉnh một phần vùng heap truyền thống trên Linux.
- `read`/`write`: đọc/ghi qua kernel.
- `close`: đóng descriptor.

Không phải mọi lần cấp phát heap đều gọi `brk`; allocator có thể dùng `mmap` hoặc tái sử dụng vùng đã cấp. Cũng không phải mọi lời gọi thư viện đều tạo system call.

### 13.5. Quan sát tiến trình khi nó đang chạy

Để tiến trình tồn tại đủ lâu cho việc quan sát, có thể thêm một khoảng chờ ngắn vào ví dụ hoặc chạy một chương trình thử nghiệm có vòng chờ. Sau đó dùng:

~~~sh
ps -o pid,ppid,stat,comm,args -p 12345
cat /proc/12345/status
cat /proc/12345/cmdline
cat /proc/12345/maps
readlink /proc/12345/exe
~~~

Thay `12345` bằng PID thực tế.

- `status`: trạng thái, PID/PPID, số luồng và thông tin bộ nhớ.
- `cmdline`: tham số khởi chạy, được phân tách bằng byte NUL.
- `maps`: các vùng địa chỉ ảo và quyền ánh xạ.
- `exe`: liên kết tới executable mà tiến trình đang dùng.

Giao diện `/proc` là đặc trưng của Linux. Quyền đọc một số tệp có thể bị hạn chế bởi user, namespace hoặc chính sách bảo mật.

## 14. Các lỗi thường gặp theo từng giai đoạn

| Giai đoạn | Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- | --- |
| Tiền xử lý | `fatal error: header.h: No such file` | Thiếu header hoặc include path sai | Kiểm tra package/header và tùy chọn `-I` |
| Biên dịch | Syntax error, type error | Cú pháp hoặc kiểu dữ liệu không hợp lệ | Đọc dòng lỗi đầu tiên và kiểm tra khai báo |
| Hợp dịch | Lệnh/kiến trúc không được hỗ trợ | Assembly không phù hợp target hoặc assembler | Kiểm tra target compiler và toolchain |
| Liên kết | `undefined reference` | Thiếu định nghĩa symbol hoặc thư viện | Kiểm tra object, thứ tự thư viện và linker flags |
| Nạp | `No such file or directory` dù executable tồn tại | Có thể thiếu dynamic loader được ghi trong PT_INTERP | Dùng `readelf -l` kiểm tra interpreter |
| Nạp thư viện | `error while loading shared libraries` | Thiếu hoặc không tìm thấy shared library | Kiểm tra NEEDED, library path và phiên bản |
| Khởi tạo runtime | Lỗi trước khi vào main | Runtime, constructor, loader hoặc cấu hình môi trường | Dùng debugger/log loader phù hợp |
| Thực thi | Segmentation fault | Truy cập bộ nhớ sai, use-after-free, stack overflow | Debugger, core dump, sanitizer |
| I/O | Permission denied hoặc lỗi đọc/ghi | Quyền, descriptor, filesystem hoặc thiết bị | Kiểm tra errno, quyền và log kernel |
| Hiệu năng | CPU thấp nhưng chương trình chậm | Chờ I/O, lock, scheduler hoặc mạng | Đo thời gian chờ, system call và profile |

Một thông báo “No such file or directory” khi chạy executable không nhất thiết có nghĩa bản thân tệp executable không tồn tại. Với ELF liên kết động, kernel có thể không tìm thấy interpreter được chỉ định trong `PT_INTERP`. Đây là một ví dụ cho thấy đọc metadata executable có thể tiết kiệm thời gian chẩn đoán.

## 15. Những khác biệt giữa các nền tảng và ngôn ngữ

Chuỗi build và load trên Linux/C giúp làm rõ khái niệm, nhưng mỗi hệ sinh thái có thể tổ chức khác:

| Nền tảng/ngôn ngữ | Tệp hoặc mã trung gian | Runtime/loader |
| --- | --- | --- |
| C/C++ trên Linux | Object ELF, executable ELF, shared object | Kernel ELF loader, dynamic linker, C/C++ runtime |
| Windows native | COFF object, PE executable/DLL | Windows loader và runtime tương ứng |
| macOS native | Mach-O object/executable/dylib | dyld và runtime |
| Java | Bytecode trong class/JAR | JVM, class loader, JIT |
| .NET | IL trong assembly | CLR, JIT hoặc cơ chế AOT |
| Python | Mã nguồn và bytecode tùy phiên bản/runtime | Python interpreter và runtime native |

Ngay cả khi hai ngôn ngữ cùng tạo mã native, ABI, calling convention, định dạng object, cách quản lý exception và runtime startup vẫn có thể khác. Vì vậy, công cụ như `readelf` chỉ phù hợp với ELF; với PE hoặc Mach-O cần công cụ tương ứng.

## 16. Bài tập tự kiểm tra

### Bài 1: phân biệt tệp và tiến trình

Một tệp `server` được chạy hai lần. Có thể có hai tiến trình cùng chạy từ một tệp không? Chúng có cùng PID không?

**Gợi ý:** Có thể có hai tiến trình cùng dùng một executable trên đĩa. Mỗi tiến trình có PID riêng và trạng thái thực thi riêng.

### Bài 2: xác định giai đoạn lỗi

Compiler đã tạo `main.o`, nhưng lệnh liên kết báo `undefined reference to calculate`. Lỗi nằm ở giai đoạn nào và nên kiểm tra gì?

**Gợi ý:** Lỗi liên kết. Kiểm tra object/library chứa định nghĩa `calculate`, symbol name, linkage và lệnh linker có đưa đúng object/thư viện vào hay không.

### Bài 3: header và library

Compiler tìm thấy `stdio.h`, nhưng linker không tìm thấy một thư viện tùy chỉnh. Vì sao hai kết quả này không mâu thuẫn?

**Gợi ý:** Header cung cấp khai báo để compiler kiểm tra lời gọi; thư viện chứa phần triển khai để linker liên kết. Hai loại tệp được tìm ở các đường dẫn/cơ chế khác nhau.

### Bài 4: main có phải entry point?

Vì sao chương trình C thường bắt đầu thực thi ở `_start` trước khi gọi `main`?

**Gợi ý:** Runtime startup cần thiết lập môi trường, xử lý khởi tạo và chuẩn bị đối số trước khi chuyển điều khiển tới hàm `main`.

### Bài 5: section và segment

`.text` là section hay segment? Kernel ELF loader thường dựa vào cấu trúc nào để biết vùng cần ánh xạ?

**Gợi ý:** `.text` là section. Loader thường dùng program headers và các segment `PT_LOAD` để ánh xạ executable.

### Bài 6: static và dynamic linking

Một chương trình liên kết động không chạy được vì thiếu shared library. Vì sao chương trình liên kết tĩnh có thể tránh được lỗi tìm thư viện đó cho phần mã đã liên kết tĩnh?

**Gợi ý:** Mã thư viện cần thiết đã được đưa vào executable khi build. Tuy nhiên, một chương trình “static” vẫn có thể phụ thuộc một số thành phần runtime hoặc tài nguyên ngoài tùy cấu hình.

### Bài 7: execve và PID

Một tiến trình con gọi `execve` thành công. PID có đổi không? Không gian địa chỉ thay đổi ra sao?

**Gợi ý:** PID thường giữ nguyên; image chương trình và không gian địa chỉ được thay bằng executable mới. Các descriptor không có cờ close-on-exec có thể tiếp tục tồn tại.

### Bài 8: system call

Một chương trình gọi `printf` mười lần nhưng `strace` chỉ thấy một system call `write`. Có thể giải thích thế nào?

**Gợi ý:** `printf` có thể buffer dữ liệu ở user space; nhiều lần gọi được gom lại trước khi thư viện gọi `write`.

### Bài 9: địa chỉ thay đổi giữa các lần chạy

Cùng một executable in địa chỉ hàm hoặc biến khác nhau ở hai lần chạy. Nguyên nhân nào có thể giải thích?

**Gợi ý:** ASLR và PIE có thể làm vị trí mapping thay đổi. Runtime, loader và bố cục bộ nhớ cũng ảnh hưởng.

### Bài 10: chương trình chậm nhưng CPU ít bận

Những nguyên nhân nào có thể khiến tiến trình chạy lâu trong khi CPU utilization thấp?

**Gợi ý:** Tiến trình có thể blocked chờ I/O, mạng, khóa hoặc sự kiện; cũng có thể bị giới hạn bởi tài nguyên bên ngoài. Cần quan sát trạng thái, system call, thời gian chờ và profile.

## 17. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Source code** | Mã nguồn do lập trình viên viết |
| **Preprocessor** | Thành phần xử lý macro và include trong C/C++ |
| **Compiler** | Thành phần phân tích, tối ưu và chuyển mã nguồn thành biểu diễn thấp hơn |
| **Assembler** | Chuyển assembly thành mã máy/object |
| **Object file** | Tệp chứa mã máy, dữ liệu, symbol và relocation chưa nhất thiết liên kết xong |
| **Linker** | Kết hợp object và thư viện, giải quyết symbol/relocation |
| **Static library** | Thư viện object được liên kết vào executable khi build |
| **Shared library** | Thư viện được nạp và dùng chung lúc chạy |
| **Dynamic linker/loader** | Thành phần nạp shared library và xử lý liên kết động lúc chạy |
| **ELF** | Định dạng executable/object/shared library phổ biến trên Linux |
| **Section / segment** | Đơn vị tổ chức cho linker/debug / đơn vị ánh xạ khi nạp |
| **Symbol** | Tên đại diện cho hàm, biến hoặc thực thể liên kết |
| **Relocation** | Thông tin để cập nhật tham chiếu địa chỉ/symbol khi liên kết hoặc nạp |
| **Entry point / _start** | Điểm bắt đầu ở mức executable/ABI |
| **Runtime** | Môi trường hỗ trợ chương trình trong lúc chạy |
| **System call** | Giao diện yêu cầu kernel thực hiện dịch vụ |
| **Process / thread** | Thực thể thực thi được quản lý / đơn vị thực thi trong tiến trình |
| **Context switch** | Chuyển CPU từ một luồng sang luồng khác |
| **ASLR** | Ngẫu nhiên hóa vị trí vùng nhớ để giảm khả năng đoán địa chỉ |
| **Demand paging** | Nạp trang vào RAM khi cần truy cập |

Một chương trình chỉ trở thành tiến trình chạy được sau khi nhiều lớp phối hợp: compiler tạo mã phù hợp, linker giải quyết các tham chiếu, định dạng executable mô tả cách nạp, kernel thiết lập không gian địa chỉ và trạng thái tiến trình, runtime chuẩn bị môi trường, rồi CPU thực thi lệnh. Khi chương trình cần tệp, mạng hoặc tài nguyên hệ thống, nó đi qua API và system call để yêu cầu kernel. Nắm được từng ranh giới giúp ta xác định lỗi xuất hiện ở lúc build, lúc nạp hay trong lúc chạy, đồng thời hiểu vì sao **tệp thực thi là sản phẩm trên đĩa còn tiến trình là một lần thực thi đang được hệ điều hành quản lý**.
