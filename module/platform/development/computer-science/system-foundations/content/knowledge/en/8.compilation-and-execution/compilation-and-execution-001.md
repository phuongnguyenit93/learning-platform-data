# Biên dịch, hợp dịch, liên kết, nạp và các tạo tác trung gian

Một chương trình được viết bằng ngôn ngữ lập trình bậc cao chưa thể được CPU thực thi trực tiếp. Trước khi chạy, mã nguồn thường đi qua nhiều công đoạn: tiền xử lý, biên dịch, hợp dịch, liên kết và nạp. Mỗi công đoạn biến đổi chương trình sang một dạng phù hợp hơn, kiểm tra một nhóm điều kiện riêng và có thể tạo ra những tệp trung gian.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, chủ đề này nối kiến thức về biểu diễn nhị phân và CPU với bộ nhớ, tiến trình và hệ điều hành. Khi hiểu chuỗi công cụ tạo ra chương trình, người học có thể giải thích vì sao một lỗi xuất hiện lúc biên dịch, lúc liên kết hay chỉ khi khởi chạy; đồng thời hiểu tệp thực thi được đưa vào không gian địa chỉ của tiến trình như thế nào.

## 1. Bức tranh tổng thể

Với một chương trình C được biên dịch trước (ahead-of-time), luồng xử lý điển hình là:

```mermaid
flowchart LR
    A["Mã nguồn .c và header .h"] --> B["Tiền xử lý"]
    B --> C["Biên dịch: phân tích, tối ưu, sinh mã"]
    C --> D["Hợp dịch"]
    D --> E["Tệp đối tượng .o / .obj"]
    E --> F["Liên kết với tệp đối tượng và thư viện"]
    F --> G["Tệp thực thi hoặc thư viện"]
    G --> H["Bộ nạp của hệ điều hành"]
    H --> I["Không gian địa chỉ của tiến trình"]
```

Các công đoạn có trách nhiệm khác nhau:

| Công đoạn | Đầu vào thường gặp | Kết quả chính | Trách nhiệm |
|---|---|---|---|
| Tiền xử lý | Mã nguồn và header | Mã nguồn đã mở rộng | Xử lý chỉ thị tiền xử lý, macro và phần mã được chọn theo điều kiện |
| Biên dịch | Mã nguồn đã tiền xử lý | Mã hợp dịch hoặc dạng mã trung gian | Phân tích cú pháp, kiểm tra ngữ nghĩa, tối ưu và sinh mã cho kiến trúc đích |
| Hợp dịch | Mã hợp dịch | Tệp đối tượng | Mã hóa lệnh máy và tạo thông tin về ký hiệu, vùng dữ liệu, vị trí cần hiệu chỉnh |
| Liên kết | Tệp đối tượng và thư viện | Tệp thực thi hoặc thư viện | Kết hợp các đơn vị mã, giải quyết ký hiệu và xử lý địa chỉ/relocation |
| Nạp | Tệp thực thi và các thư viện cần thiết | Tiến trình đã được thiết lập để bắt đầu chạy | Ánh xạ chương trình vào bộ nhớ ảo, chuẩn bị môi trường chạy và chuyển quyền điều khiển |

Đây là mô hình khái quát. Một trình điều khiển như `gcc` hoặc `clang` có thể gọi nhiều chương trình con nhưng che giấu chúng sau một lệnh. Một số trình biên dịch tích hợp bộ hợp dịch hoặc tạo trực tiếp tệp đối tượng, vì vậy người dùng không nhất thiết nhìn thấy mọi tệp trung gian. Các hệ thống dùng máy ảo hoặc biên dịch đúng lúc (JIT) có chuỗi thực thi khác; phần cuối bài sẽ phân biệt những trường hợp đó.

## 2. Tiền xử lý: chuẩn bị đơn vị dịch

Trước khi trình biên dịch phân tích mã C, bộ tiền xử lý xử lý các chỉ thị bắt đầu bằng `#`. Những thao tác thường gặp gồm:

- Mở rộng `#include` bằng nội dung của tệp được đưa vào.
- Thay thế macro được khai báo bằng `#define`.
- Chọn hoặc loại bỏ đoạn mã theo các điều kiện như `#if`, `#ifdef` và `#ifndef`.
- Xử lý một số chỉ thị khác như `#undef`, `#pragma` và `#line` theo quy tắc của ngôn ngữ và trình biên dịch.

Ví dụ:

```c
#include <stdio.h>
#define DEFAULT_PORT 8080

int main(void) {
    printf("Port: %d\n", DEFAULT_PORT);
    return 0;
}
```

Sau tiền xử lý, nội dung header được mở rộng vào đơn vị dịch và `DEFAULT_PORT` được thay bằng `8080`. Với GCC hoặc Clang, có thể xem kết quả bằng:

```bash
gcc -E main.c -o main.i
```

Tệp `.i` thường là mã C đã tiền xử lý. Tệp header `.h` thường không được biên dịch thành một tệp đối tượng riêng; nội dung của nó được đưa vào đơn vị dịch thông qua `#include`. Vì vậy, thay đổi một header có thể khiến nhiều tệp nguồn phải được biên dịch lại.

Tiền xử lý không kiểm tra đầy đủ ý nghĩa của chương trình. Chẳng hạn, macro có thể mở rộng thành một biểu thức sai cú pháp; lỗi đó thường được phát hiện ở bước phân tích cú pháp tiếp theo. Một đường dẫn include không hợp lệ lại có thể khiến tiền xử lý dừng ngay với lỗi không tìm thấy header.

## 3. Biên dịch: từ ngôn ngữ bậc cao đến mã đích

Trình biên dịch nhận một đơn vị dịch đã tiền xử lý và chuyển nó thành dạng mã phù hợp với kiến trúc đích. Công việc thường gồm các bước sau:

1. **Phân tích từ vựng và cú pháp:** nhận diện token, cấu trúc biểu thức, câu lệnh, khai báo và khối chương trình.
2. **Phân tích ngữ nghĩa:** kiểm tra kiểu dữ liệu, phạm vi tên, quy tắc gọi hàm và các ràng buộc của ngôn ngữ.
3. **Tạo biểu diễn trung gian (IR):** chuyển chương trình thành cấu trúc dễ phân tích và biến đổi hơn mã nguồn ban đầu.
4. **Tối ưu hóa:** thực hiện những biến đổi bảo toàn ngữ nghĩa theo các giả định của ngôn ngữ, chẳng hạn loại bỏ tính toán dư thừa, lan truyền hằng số hoặc rút gọn luồng điều khiển.
5. **Sinh mã:** chọn lệnh, thanh ghi và cách truy cập bộ nhớ theo tập lệnh, quy ước gọi hàm và ABI của nền tảng đích.

Một trình biên dịch có thể được tổ chức thành phần trước (front end) hiểu ngôn ngữ nguồn, phần tối ưu trên IR và phần sau (back end) sinh mã cho một kiến trúc. Cách tổ chức này cho phép nhiều ngôn ngữ dùng chung một back end hoặc một ngôn ngữ được biên dịch cho nhiều kiến trúc.

Với GCC hoặc Clang, tùy chọn `-S` yêu cầu dừng sau khi sinh mã hợp dịch:

```bash
gcc -S main.c -o main.s
```

Tệp `.s` chứa các mnemonic và chỉ thị hợp dịch, ví dụ `mov`, `add`, nhãn và chỉ thị khai báo vùng dữ liệu. Nó giúp con người quan sát mã được sinh, nhưng không phải định dạng tệp thực thi cuối cùng.

Kết quả phụ thuộc vào kiến trúc và các tùy chọn biên dịch. Mã cho x86-64 không thể mặc nhiên chạy trên ARM64; quy ước truyền tham số, cách bố trí kiểu dữ liệu và định dạng đối tượng cũng có thể khác nhau. Tùy chọn như `-O0`, `-O2` hoặc `-g` ảnh hưởng đến tối ưu hóa và thông tin gỡ lỗi. Tối ưu hóa có thể làm mã máy khó đối chiếu từng dòng với mã nguồn hơn, nhưng không có nghĩa chương trình được phép thay đổi kết quả theo ngữ nghĩa của ngôn ngữ.

## 4. Hợp dịch: mã hóa lệnh máy và tạo tệp đối tượng

Bộ hợp dịch (assembler) chuyển mã hợp dịch thành mã máy. Nó xử lý mnemonic, toán hạng, nhãn và các chỉ thị dành cho assembler. Kết quả thường là tệp đối tượng có phần mã máy, dữ liệu và metadata cần cho liên kết hoặc gỡ lỗi.

Tệp đối tượng thường chứa một số thành phần sau:

- **Sections:** các vùng như `.text` cho mã, `.data` cho dữ liệu đã khởi tạo và `.bss` cho dữ liệu tĩnh/toàn cục chưa khởi tạo hoặc được khởi tạo bằng 0. Tên và cách tổ chức cụ thể phụ thuộc định dạng tệp.
- **Symbol table:** mô tả các ký hiệu được định nghĩa hoặc được tham chiếu, chẳng hạn tên hàm và biến toàn cục.
- **Relocation entries:** chỉ ra những vị trí mà địa chỉ hoặc giá trị cần được hiệu chỉnh khi linker biết bố trí cuối cùng.
- **Debug information:** thông tin ánh xạ mã máy về mã nguồn, tên biến và kiểu dữ liệu khi được yêu cầu.

Với GCC hoặc Clang, có thể yêu cầu tạo tệp đối tượng bằng `-c`:

```bash
gcc -c main.c -o main.o
```

Trình điều khiển thường thực hiện cả tiền xử lý, biên dịch và hợp dịch, rồi dừng trước liên kết. Nếu đã có tệp hợp dịch, có thể gọi assembler trực tiếp, hoặc dùng trình điều khiển để gọi nó:

```bash
gcc -c main.s -o main.o
```

Tệp `.o` (trên nhiều hệ Unix-like) hoặc `.obj` (thường gặp trên Windows) chưa nhất thiết là chương trình có thể chạy độc lập. Một tệp đối tượng có thể tham chiếu đến hàm nằm trong tệp khác, ví dụ `add`, mà địa chỉ cuối cùng chưa được xác định. Thông tin ký hiệu và relocation cho phép linker hoàn tất việc đó.

Không phải mọi toolchain đều tạo tệp `.s` nhìn thấy được. Một số trình biên dịch dùng assembler tích hợp và tạo `.o` trực tiếp; điều này không làm mất đi vai trò hợp dịch trong mô hình xử lý.

## 5. Liên kết: kết hợp các đơn vị mã thành sản phẩm

Một chương trình có thể được chia thành nhiều tệp nguồn để tổ chức mã, tái sử dụng thư viện và giảm thời gian biên dịch lại. Sau khi từng đơn vị dịch được tạo thành tệp đối tượng, linker (trình liên kết) kết hợp chúng cùng các thư viện cần thiết.

Các nhiệm vụ quan trọng của linker gồm:

1. **Giải quyết ký hiệu (symbol resolution):** tìm định nghĩa tương ứng cho các tham chiếu bên ngoài. Ví dụ, `main.o` gọi `add`, còn `math_ops.o` định nghĩa `add`.
2. **Kết hợp và bố trí sections:** ghép các vùng mã và dữ liệu từ nhiều đầu vào theo quy tắc của định dạng tệp và linker script hoặc cấu hình tương ứng.
3. **Xử lý relocation:** điền hoặc điều chỉnh địa chỉ tại những vị trí đã được đánh dấu trong tệp đối tượng.
4. **Tạo cấu trúc đầu ra:** ghi header, bảng chương trình/section, thông tin nhập thư viện và metadata cần thiết cho bộ nạp hoặc công cụ khác.

Có hai cách liên kết thư viện phổ biến:

| Kiểu liên kết | Cách hoạt động | Đặc điểm |
|---|---|---|
| Liên kết tĩnh | Linker lấy các phần mã cần thiết từ thư viện tĩnh và đưa vào sản phẩm liên kết | Sản phẩm thường mang theo mã thư viện đã chọn; tệp có thể lớn hơn và việc cập nhật thư viện thường cần liên kết lại |
| Liên kết động | Chương trình tham chiếu đến thư viện dùng chung; thư viện được ánh xạ và liên kết khi nạp hoặc trong lúc chạy | Nhiều tiến trình có thể dùng chung các trang mã của thư viện; chương trình phụ thuộc vào thư viện tương thích có mặt ở môi trường chạy |

Trên các hệ thống Unix-like, thư viện tĩnh thường có đuôi `.a`, còn thư viện dùng chung thường có đuôi `.so` (Linux) hoặc `.dylib` (macOS). Trên Windows, các định dạng tương ứng thường gặp là `.lib` và `.dll`; vai trò của `.lib` phụ thuộc nó là thư viện tĩnh hay thư viện import cho DLL.

Một thư viện tĩnh thường là một archive chứa nhiều tệp đối tượng. Linker chỉ lấy các thành viên cần thiết theo tham chiếu và quy tắc liên kết. Với một số linker, thứ tự thư viện trên dòng lệnh có ý nghĩa: đối tượng tham chiếu đến ký hiệu thường nên đứng trước archive định nghĩa ký hiệu đó.

Ví dụ lệnh liên kết hai tệp đối tượng bằng GCC:

```bash
gcc main.o math_ops.o -o demo
```

Lệnh này gọi linker cùng các tệp khởi động và thư viện runtime phù hợp với toolchain. Vì vậy, gọi `ld` trực tiếp thường đòi hỏi người dùng tự chỉ định thêm nhiều thành phần mà trình điều khiển compiler vốn đã thiết lập.

### Liên kết tĩnh và liên kết động trong thực tế

Với liên kết tĩnh, mã từ thư viện được đưa vào tệp đầu ra tại thời điểm build. Cách này giảm phụ thuộc vào việc tìm đúng phiên bản thư viện dùng chung khi chạy, nhưng không tự động làm chương trình an toàn hay hoàn toàn độc lập: chương trình vẫn có thể phụ thuộc vào hệ điều hành, runtime, dữ liệu hoặc dịch vụ bên ngoài.

Với liên kết động, tệp thực thi ghi nhận các thư viện cần thiết và thông tin để bộ nạp động tìm chúng. Điều này giúp cập nhật thư viện dùng chung và tiết kiệm bộ nhớ vật lý khi nhiều tiến trình cùng ánh xạ các trang mã tương ứng. Đổi lại, thiếu thư viện, sai phiên bản hoặc không tương thích ABI có thể khiến chương trình không khởi chạy được.

Một số toolchain hỗ trợ **Link Time Optimization (LTO)**. Khi build giữ lại biểu diễn trung gian phù hợp, linker có thể phối hợp tối ưu trên ranh giới nhiều đơn vị dịch. Vì vậy, ranh giới giữa biên dịch và liên kết có thể linh hoạt hơn mô hình đơn giản ở trên.

## 6. Nạp: đưa chương trình vào không gian địa chỉ của tiến trình

Tệp thực thi đã liên kết vẫn là dữ liệu được lưu trên thiết bị lưu trữ. Để chạy, hệ điều hành tạo một tiến trình và thiết lập không gian địa chỉ ảo cho chương trình. Bộ nạp (loader) phối hợp với cơ chế quản lý bộ nhớ và, nếu cần, bộ nạp động (dynamic loader) để chuẩn bị mã cùng các thư viện.

Ở mức khái quát, quá trình nạp gồm:

1. Kiểm tra định dạng tệp và kiến trúc đích; xác định các vùng cần đưa vào không gian địa chỉ.
2. Ánh xạ các segment cần thiết của tệp vào bộ nhớ ảo với quyền truy cập phù hợp. Hệ điều hành thường dùng ánh xạ tệp thay vì đọc toàn bộ chương trình vào RAM ngay lập tức; các trang có thể được nạp khi cần.
3. Thiết lập vùng dữ liệu, vùng được khởi tạo bằng 0, stack ban đầu và thông tin khởi động như tham số dòng lệnh, biến môi trường.
4. Nếu là chương trình liên kết động, tìm và ánh xạ các thư viện dùng chung, giải quyết các tham chiếu động và thực hiện relocation cần thiết.
5. Chạy mã khởi động runtime, sau đó chuyển quyền điều khiển đến điểm vào chương trình theo quy ước của nền tảng.

Trên Linux dùng định dạng ELF, kernel đọc các program header để biết những segment cần ánh xạ. Nếu tệp chỉ định bộ thông dịch ELF qua `PT_INTERP`, kernel còn khởi chạy bộ liên kết động được chỉ định; bộ này nạp các thư viện dùng chung và xử lý liên kết động. Sau phần khởi động runtime (thường bắt đầu ở `_start`), chương trình mới đi đến hàm `main` của C. Vì vậy, `main` thường không phải điểm vào trực tiếp mà kernel nhảy tới.

Windows dùng định dạng PE và có cơ chế nạp, bảng import cùng quy tắc relocation riêng. macOS dùng Mach-O và cơ chế nạp tương ứng. Chi tiết cấu trúc khác nhau, nhưng mục tiêu chung là thiết lập mã, dữ liệu, thư viện và trạng thái ban đầu để CPU có thể thực thi chương trình trong một tiến trình.

Việc ánh xạ segment cũng gắn với quyền bộ nhớ. Vùng mã thường có quyền đọc và thực thi, trong khi vùng dữ liệu thường có quyền đọc/ghi. Cách bố trí này hỗ trợ cơ chế bảo vệ bộ nhớ của hệ điều hành. Các kỹ thuật như ASLR có thể làm địa chỉ ánh xạ thay đổi giữa những lần chạy, nên địa chỉ thực tế không nhất thiết cố định trong mọi lần khởi động.

## 7. Những tạo tác trung gian và cách đọc chúng

Tên phần mở rộng giúp nhận biết loại tệp, nhưng không phải lúc nào cũng bảo đảm định dạng bên trong. Cần xem thêm toolchain và nền tảng tạo ra tệp.

| Tạo tác | Ví dụ tên | Ý nghĩa |
|---|---|---|
| Mã nguồn | `main.c`, `math_ops.cpp` | Nội dung do lập trình viên viết |
| Header | `math_ops.h` | Khai báo được đưa vào đơn vị dịch qua cơ chế include |
| Mã đã tiền xử lý | `main.i` | Kết quả sau khi mở rộng include, macro và điều kiện tiền xử lý |
| Mã hợp dịch | `main.s` | Dạng văn bản gần với lệnh máy và chỉ thị assembler |
| Tệp đối tượng | `main.o`, `main.obj` | Mã máy và metadata còn có thể chứa tham chiếu/relocation chưa hoàn tất |
| Thư viện tĩnh | `libmath_ops.a`, `math_ops.lib` | Tập hợp mã đối tượng để linker chọn và đưa vào sản phẩm liên kết |
| Thư viện dùng chung | `libmath_ops.so`, `math_ops.dll` | Mã có thể được nạp và dùng chung lúc chạy; tên và cơ chế phụ thuộc nền tảng |
| Tệp thực thi | `demo`, `demo.exe` | Sản phẩm liên kết có cấu trúc để hệ điều hành nạp |
| Thông tin gỡ lỗi | DWARF trong tệp hoặc `.pdb`, `.dSYM` | Ánh xạ mã máy về tệp nguồn, dòng lệnh, biến và kiểu dữ liệu |
| Bản đồ liên kết | `demo.map` | Thông tin về bố trí section, symbol và địa chỉ sau liên kết |

Một số lệnh hữu ích trên Linux và các hệ Unix-like:

```bash
file demo                 # Nhận diện định dạng và kiến trúc tệp
nm main.o                 # Xem các ký hiệu trong tệp đối tượng
readelf -h -S -l demo     # Xem header, sections và program headers của ELF
objdump -d demo           # Disassemble mã máy
ldd demo                  # Xem các thư viện động mà hệ thống phân giải cho demo
```

Các lệnh trên không phải công cụ đa nền tảng. `readelf` và `objdump` thường dùng cho ELF, còn PE và Mach-O có bộ công cụ kiểm tra riêng. Không nên chạy `ldd` với một tệp thực thi không đáng tin cậy; khi chỉ cần khảo sát metadata, hãy dùng công cụ phân tích định dạng phù hợp.

## 8. Ví dụ xuyên suốt: biên dịch chương trình gồm hai tệp nguồn

Giả sử chương trình có ba tệp sau:

`math_ops.h` khai báo hàm:

```c
int add(int a, int b);
```

`math_ops.c` định nghĩa hàm:

```c
#include "math_ops.h"

int add(int a, int b) {
    return a + b;
}
```

`main.c` gọi hàm đã khai báo:

```c
#include <stdio.h>
#include "math_ops.h"

int main(void) {
    int result = add(19, 23);
    printf("Result: %d\n", result);
    return 0;
}
```

Có thể quan sát từng công đoạn trên `main.c` như sau:

```bash
# 1. Tiền xử lý main.c và ghi kết quả vào main.i
gcc -E main.c -o main.i

# 2. Biên dịch mã đã tiền xử lý thành mã hợp dịch
gcc -S main.i -o main.s

# 3. Hợp dịch thành tệp đối tượng
gcc -c main.s -o main.o

# 4. Biên dịch và hợp dịch đơn vị nguồn còn lại
gcc -c math_ops.c -o math_ops.o

# 5. Liên kết hai tệp đối tượng thành chương trình
gcc main.o math_ops.o -o demo

# 6. Chạy chương trình
./demo
```

Kết quả là `Result: 42`. Trong thực tế, bước 3 có thể được rút gọn thành `gcc -c main.c -o main.o`; trình điều khiển tự thực hiện tiền xử lý, biên dịch và hợp dịch. Ta tách lệnh ở đây để nhìn rõ từng tạo tác.

Trước khi liên kết, có thể dùng `nm` để quan sát quan hệ giữa hai tệp đối tượng:

```bash
nm main.o
nm math_ops.o
```

Trong `main.o`, ký hiệu `add` thường xuất hiện dưới dạng chưa được định nghĩa tại tệp đó (ký hiệu tham chiếu bên ngoài). Trong `math_ops.o`, `add` được định nghĩa. Linker ghép hai thông tin này, tìm vị trí mã của `add` và xử lý các relocation liên quan. Nếu bỏ `math_ops.o` khỏi lệnh liên kết, lỗi thường gặp là `undefined reference to 'add'`.

Có thể yêu cầu trình điều khiển giữ lại nhiều tệp trung gian để khảo sát:

```bash
gcc -save-temps -c main.c -o main.o
```

Tùy chọn và tên tệp sinh ra có thể khác giữa các phiên bản hoặc toolchain. Dùng `gcc -v` để xem các lệnh con mà trình điều khiển gọi trong một lần build.

### Thử liên kết qua thư viện tĩnh

Có thể đóng gói `math_ops.o` thành thư viện tĩnh rồi liên kết `main.o` với thư viện đó:

```bash
ar rcs libmath_ops.a math_ops.o
gcc main.o -L. -lmath_ops -o demo_static
```

`-L.` bổ sung thư mục hiện tại vào nơi tìm thư viện, còn `-lmath_ops` yêu cầu tìm thư viện có tên gốc `math_ops` theo quy tắc nền tảng. Trên Linux, linker thường tìm `libmath_ops.so` hoặc `libmath_ops.a` tùy chế độ và tệp có sẵn. Đặt `-lmath_ops` sau `main.o` giúp linker thấy tham chiếu đến `add` trước khi quét archive.

## 9. Phân biệt lỗi theo công đoạn

Xác định đúng công đoạn phát sinh lỗi giúp khoanh vùng nguyên nhân nhanh hơn.

| Dấu hiệu | Công đoạn thường liên quan | Hướng kiểm tra |
|---|---|---|
| `fatal error: ... file not found` | Tiền xử lý | Kiểm tra tên header, thư mục include và tùy chọn `-I` |
| `expected ';'` hoặc lỗi kiểu dữ liệu | Biên dịch | Kiểm tra cú pháp, khai báo, kiểu và phạm vi tên trong mã nguồn |
| `undefined reference to ...` | Liên kết | Kiểm tra tệp đối tượng định nghĩa symbol có được đưa vào hay thư viện đã được chỉ định đúng chưa |
| `multiple definition of ...` | Liên kết | Tìm các định nghĩa trùng nhau; kiểm tra cách đặt định nghĩa trong header và các đơn vị dịch |
| `cannot find -l...` | Liên kết | Kiểm tra tên thư viện, thư mục tìm kiếm `-L`, kiến trúc và biến thể thư viện |
| `error while loading shared libraries` | Nạp hoặc liên kết động lúc chạy | Kiểm tra thư viện dùng chung, đường dẫn tìm kiếm và phiên bản ABI |
| `Exec format error` hoặc lỗi kiến trúc | Nạp | Kiểm tra định dạng tệp, kiến trúc CPU và môi trường chạy |

Không phải mọi thông báo đều chỉ ra duy nhất một nguyên nhân. Ví dụ, một khai báo hàm không khớp định nghĩa có thể tạo cảnh báo ở bước biên dịch rồi dẫn đến lỗi liên kết. Đọc toàn bộ thông báo đầu tiên có ích hơn việc chỉ nhìn lỗi cuối cùng.

## 10. Những biến thể của chuỗi công cụ

Chuỗi tiền xử lý → biên dịch → hợp dịch → liên kết → nạp mô tả rõ cách nhiều chương trình C/C++ native được xây dựng, nhưng không phải quy trình bắt buộc cho mọi ngôn ngữ.

- **Trình biên dịch tích hợp:** Clang hoặc một toolchain khác có thể tích hợp assembler, tạo tệp đối tượng mà không lưu mã hợp dịch ra đĩa. Tệp trung gian vẫn có thể tồn tại trong bộ nhớ hoặc dạng IR.
- **Mã trung gian và máy ảo:** Java thường biên dịch mã nguồn thành bytecode trong `.class` hoặc gói `.jar`; JVM nạp bytecode, kiểm tra và có thể JIT một phần thành mã máy khi chạy. Nền tảng .NET cũng có dạng mã trung gian và runtime riêng.
- **Ngôn ngữ thông dịch hoặc JIT:** một số môi trường phân tích cú pháp và thực thi trực tiếp, biên dịch một phần khi chạy, hoặc kết hợp nhiều chiến lược. Không nên giả định luôn có một tệp `.o` và một executable native.
- **Biên dịch chéo (cross-compilation):** máy build và máy chạy có thể khác kiến trúc. Compiler, assembler và linker phải tạo đầu ra cho đúng target; việc build thành công không chứng minh máy hiện tại có thể nạp đầu ra đó.
- **Build tăng dần:** hệ thống build theo dõi phụ thuộc giữa tệp nguồn, header, thư viện và đầu ra. Khi một header thay đổi, các đơn vị dịch phụ thuộc vào nó có thể cần biên dịch lại; nếu chỉ thay đổi một tệp nguồn, các đối tượng không liên quan thường được giữ lại và linker chạy lại để tạo sản phẩm mới.

Đầu ra còn phụ thuộc phiên bản compiler, tùy chọn build, thư viện, target ABI và môi trường. Hai lần build từ cùng mã nguồn có thể tạo tệp khác nhau nếu các yếu tố đó thay đổi. Vì vậy, khi tái hiện lỗi build, cần ghi lại lệnh build và cấu hình liên quan, không chỉ lưu mã nguồn.

## 11. Kết nối với CPU, bộ nhớ và hệ điều hành

Chuỗi công cụ giải thích cách một mô tả ở mức ngôn ngữ lập trình trở thành lệnh mà CPU có thể thực thi. Compiler chọn lệnh theo tập lệnh và ABI; assembler mã hóa lệnh; linker kết hợp mã và hoàn tất các tham chiếu; loader thiết lập ánh xạ bộ nhớ và trạng thái tiến trình. Mỗi tầng dựa trên hợp đồng của tầng dưới, như định dạng đối tượng, quy ước gọi hàm, định dạng executable và giao diện nạp thư viện.

Tệp đối tượng và tệp thực thi cũng cho thấy mối liên hệ giữa lưu trữ và bộ nhớ. Mã và dữ liệu được tổ chức thành vùng/segment; khi chạy, hệ điều hành ánh xạ những vùng đó vào không gian địa chỉ ảo. CPU truy cập địa chỉ ảo thông qua cơ chế dịch địa chỉ của phần cứng và hệ điều hành. Với thư viện dùng chung, nhiều tiến trình có thể cùng ánh xạ các trang mã chỉ đọc, trong khi mỗi tiến trình vẫn có trạng thái dữ liệu và không gian địa chỉ riêng theo quy tắc của hệ thống.

Khi gỡ lỗi, hãy tự hỏi ba câu: **mã đã được biên dịch đúng chưa**, **mọi ký hiệu và thư viện đã được liên kết chưa**, và **hệ điều hành có nạp được đúng định dạng cùng các phụ thuộc của chương trình không**. Ba câu hỏi này tương ứng với ba ranh giới thường gây nhầm lẫn nhất giữa biên dịch, liên kết và thực thi.
