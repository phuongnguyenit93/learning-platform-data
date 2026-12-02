# Trình soạn thảo, IDE, trình biên dịch và bộ gỡ lỗi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt vai trò của **trình soạn thảo mã nguồn (code editor)**, **môi trường phát triển tích hợp (IDE)**, **trình biên dịch (compiler)** và **bộ gỡ lỗi (debugger)**.
2. Mô tả luồng từ mã nguồn tới chương trình chạy được: lưu tệp, phân tích mã, biên dịch, liên kết, nạp và thực thi; giải thích sự khác nhau giữa biên dịch, thông dịch và biên dịch đúng lúc (JIT).
3. Đọc thông báo lỗi của trình biên dịch, phân biệt lỗi cú pháp, lỗi kiểu, lỗi liên kết, lỗi khi chạy và lỗi logic.
4. Sử dụng breakpoint, bước chạy, call stack và biến quan sát để điều tra hành vi chương trình.
5. Thiết lập quy trình làm việc có thể lặp lại với công cụ phù hợp, cấu hình rõ ràng, kiểm thử và quản lý phiên bản môi trường.

Bài thuộc chương **Công cụ và môi trường** của học phần **Nền tảng khoa học máy tính (COMPUTER_SCIENCE_FUNDAMENTALS)**. Chủ đề kết nối các khái niệm về thuật toán, biểu diễn thông tin, bộ nhớ, hệ điều hành và cấu trúc chương trình với những công cụ mà lập trình viên sử dụng hằng ngày.

## 1. Một chương trình đi từ ý tưởng tới lúc chạy như thế nào?

Hãy hình dung cần viết chương trình tìm giá trị lớn nhất trong một dãy số. Người lập trình soạn mã thành tệp; công cụ xây dựng kiểm tra và chuyển mã sang dạng có thể thực thi; hệ điều hành nạp chương trình; nếu kết quả sai, người lập trình cần tìm hiểu chương trình đã chạy qua những câu lệnh nào, dữ liệu thay đổi ra sao.

~~~mermaid
flowchart TD
    A[Ý tưởng / yêu cầu] --> B[Viết mã bằng editor hoặc IDE]
    B --> C[Lưu mã nguồn]
    C --> D{Cách thực thi}
    D -->|Ngôn ngữ biên dịch sẵn| E[Compiler và linker]
    D -->|Runtime / interpreter / JIT| F[Hệ thống thực thi ngôn ngữ]
    E --> G[Chương trình chạy]
    F --> G
    G --> H{Kết quả đúng?}
    H -->|Có| I[Kiểm thử, đóng gói, triển khai]
    H -->|Không| J[Debugger, log, test]
    J --> B
~~~

Đây là mô hình khái quát; trình biên dịch có thể sinh mã trung gian hoặc bytecode, runtime có thể tiếp tục biên dịch JIT, còn một IDE có thể tích hợp toàn bộ công cụ trong cùng giao diện. Điều quan trọng là hiểu **vai trò**, không nhầm một sản phẩm phần mềm với tất cả các bước của chu trình.

| Thành phần | Câu hỏi mà nó giải quyết | Đầu ra điển hình |
|---|---|---|
| **Code editor** | Làm sao nhập, xem và chỉnh sửa mã thuận tiện? | Tệp mã nguồn. |
| **IDE** | Làm sao tổ chức việc viết, xây dựng, chạy, kiểm thử và gỡ lỗi trong một quy trình? | Không gian làm việc và thao tác tích hợp. |
| **Compiler** | Làm sao phân tích, kiểm tra và chuyển mã từ ngôn ngữ nguồn sang dạng đích? | Mã máy, object file, bytecode hoặc biểu diễn trung gian. |
| **Linker** | Làm sao kết hợp các đơn vị chương trình và thư viện thành kết quả liên kết? | Tệp thực thi hoặc thư viện. |
| **Debugger** | Chương trình đã đi qua đường chạy nào, các biến đang chứa gì và vì sao kết quả sai? | Thông tin trạng thái khi chạy, không phải bản sửa lỗi tự động. |

Một **editor không tự biến mã thành chương trình**. Một **IDE không đồng nghĩa trình biên dịch**: IDE thường gọi compiler, interpreter, build system hoặc debugger được cài đặt hay cung cấp kèm. Một **compiler không bảo đảm thuật toán đúng**: chương trình biên dịch thành công vẫn có thể tính sai.

## 2. Trình soạn thảo mã nguồn: nơi làm việc với văn bản có cấu trúc

Về bản chất, mã nguồn là văn bản được viết theo cú pháp của một ngôn ngữ lập trình. Có thể dùng trình soạn thảo văn bản thuần túy để viết mã, nhưng **code editor** bổ sung nhiều trợ giúp nhằm giảm lỗi và tăng tốc độ đọc, sửa.

### 2.1. Những chức năng cơ bản

- **Syntax highlighting:** tô màu từ khóa, chuỗi, chú thích, số và dấu phân cách để nhận diện cấu trúc nhanh.
- **Indentation và format:** căn lề, định dạng mã nhất quán; đặc biệt hữu ích với các ngôn ngữ dùng khối lệnh hoặc khoảng trắng có ý nghĩa.
- **Tìm kiếm, thay thế, nhiều con trỏ:** thực hiện chỉnh sửa lặp lại trong tệp hoặc toàn dự án.
- **Điều hướng:** tới định nghĩa, tìm các nơi tham chiếu, liệt kê ký hiệu hoặc chuyển giữa tệp.
- **Autocomplete và diagnostics:** gợi ý tên hàm, tham số, cảnh báo lỗi khi đang viết.
- **Refactoring:** đổi tên một ký hiệu trên nhiều tệp hoặc tách hàm dựa trên phân tích ngữ nghĩa, khác với tìm và thay văn bản đơn thuần.
- **Tích hợp terminal và Git:** chạy lệnh, xem thay đổi, so sánh bản sửa trong cùng giao diện.

Ví dụ:

~~~python
def area_rectangle(width: float, height: float) -> float:
    return width * height

print(area_rectangle(4, 3))
~~~

Editor có thể tô màu `def` và `return`, đề xuất tên `area_rectangle`, hoặc báo lỗi khi thiếu dấu `:`. Tuy nhiên, mức hiểu đúng ý nghĩa của chương trình tùy thuộc hỗ trợ ngôn ngữ và công cụ phân tích đi kèm.

### 2.2. Editor hiểu ngôn ngữ bằng cách nào?

Có nhiều mức hỗ trợ:

1. **Nhận dạng từ vựng:** tô màu dựa trên mẫu ký tự hoặc ngữ pháp.
2. **Phân tích cú pháp:** xây cây cấu trúc của chương trình, giúp nhận diện khối lệnh và ký hiệu.
3. **Phân tích ngữ nghĩa:** biết một tên biến trỏ tới khai báo nào, nhận diện kiểu và phát hiện một số bất nhất.

Nhiều editor giao tiếp với **language server** thông qua *Language Server Protocol (LSP)*. Language server có thể cung cấp chẩn đoán, gợi ý, đi tới định nghĩa và thao tác đổi tên. Đây là dịch vụ phân tích mã; nó không nhất thiết là compiler dùng để tạo bản phát hành cuối cùng.

### 2.3. Các chi tiết nhỏ ảnh hưởng trực tiếp đến chương trình

**Tên tệp và cấu trúc thư mục:** một dự án có thể có mã nguồn, tệp cấu hình, mã kiểm thử, tài nguyên và kết quả xây dựng. Lưu nhầm tệp, chạy từ thư mục khác hoặc tham chiếu sai đường dẫn tương đối có thể gây lỗi.

**Mã hóa và xuống dòng:** UTF-8 biểu diễn được tiếng Việt; hệ điều hành và Git có thể dùng quy ước xuống dòng khác nhau (LF và CRLF). Công cụ tốt thường nhận diện và cho phép điều chỉnh, nhưng thay đổi hàng loạt quy ước xuống dòng có thể tạo chênh lệch không cần thiết trong Git.

**Tự động lưu:** editor có thể hiển thị nội dung mới nhưng chương trình đang chạy được xây dựng từ phiên bản đã lưu trước đó. Khi kết quả khó hiểu, kiểm tra tệp đã lưu, cấu hình chạy và đường dẫn thực thi.

**Tiện ích mở rộng:** extension có thể chạy mã và được cấp quyền truy cập tệp, mạng hoặc terminal. Chỉ cài nguồn tin cậy và chú ý quyền mà extension yêu cầu.

## 3. IDE: kết nối nhiều công cụ thành một môi trường

**Integrated Development Environment (IDE)** thường cung cấp editor, trình quản lý dự án, điều hướng mã, cấu hình build/run, kiểm thử, tích hợp debugger và các công cụ phát triển khác trong một ứng dụng.

Ví dụ về sản phẩm thường gặp: Visual Studio, IntelliJ IDEA, PyCharm, Eclipse; Visual Studio Code là editor có hệ sinh thái extension và có thể cung cấp quy trình gần IDE khi được cấu hình đầy đủ. Ranh giới sản phẩm không tuyệt đối: nhiều editor rất mạnh, còn nhiều IDE vẫn cần công cụ bên ngoài.

### 3.1. IDE giúp ở những tình huống nào?

Giả sử một dự án có 200 tệp, nhiều thư viện, các bài kiểm thử và hai cấu hình chạy:

- IDE có thể lập **chỉ mục mã** để tìm nhanh nơi hàm được khai báo và gọi.
- IDE có thể quản lý **run/debug configuration**, gồm tệp đầu vào, tham số, biến môi trường và thư mục làm việc.
- IDE có thể gọi build system, chạy test và mở trực tiếp vị trí chứa lỗi trong editor.
- IDE có thể đặt breakpoint bằng cách bấm lề dòng, sau đó hiển thị biến và call stack.
- IDE có thể dùng kiến thức về cấu trúc dự án để hỗ trợ refactor an toàn hơn sửa chuỗi văn bản.

IDE giảm số thao tác thủ công nhưng không thay thế việc hiểu chương trình. Khi IDE báo `build failed`, phải tìm ra lệnh công cụ mà IDE đã chạy, lỗi cụ thể, phiên bản compiler hoặc dependency nào gây ra.

### 3.2. Phân biệt workspace, project và toolchain

| Khái niệm | Vai trò |
|---|---|
| **Workspace** | Không gian làm việc được editor/IDE mở; có thể chứa một hoặc nhiều thư mục dự án. |
| **Project** | Đơn vị mã và cấu hình mà hệ thống phát triển dùng để tổ chức xây dựng/chạy. |
| **Toolchain** | Tập công cụ như compiler, assembler, linker, debugger, runtime và thư viện liên quan. |
| **Build system** | Định nghĩa bước xây dựng, thứ tự phụ thuộc và cách gọi công cụ; ví dụ Make, CMake, Gradle hoặc MSBuild tùy ngôn ngữ. |
| **SDK** | Bộ thư viện, công cụ và tài liệu để phát triển cho một nền tảng hay API. |
| **Runtime** | Môi trường cung cấp khả năng thực thi cần thiết khi chương trình chạy, ví dụ máy ảo ngôn ngữ hoặc thư viện hệ thống. |

Nhiều lỗi cấu hình xuất hiện vì IDE trỏ tới phiên bản compiler khác với terminal; project chọn SDK sai; build system dùng thư mục làm việc khác; hoặc máy có nhiều phiên bản runtime. Khi đó, “cùng một mã” có thể cho kết quả xây dựng khác nhau.

## 4. Trình biên dịch thực hiện những bước gì?

**Compiler** chuyển một chương trình từ ngôn ngữ nguồn sang dạng đích, thường qua nhiều bước. Với ngôn ngữ như C, có thể hình dung:

~~~mermaid
flowchart LR
    A[Tệp nguồn C] --> B[Tiền xử lý]
    B --> C[Phân tích cú pháp và ngữ nghĩa]
    C --> D[Tối ưu hóa và sinh mã]
    D --> E[Object file]
    E --> F[Linker + thư viện]
    F --> G[Tệp thực thi]
    G --> H[Hệ điều hành nạp và chạy]
~~~

Ở từng bước:

1. **Tiền xử lý (preprocessing):** mở rộng chỉ thị như `#include` và `#define` trong C.
2. **Phân tích từ vựng/cú pháp:** chuyển ký tự thành token rồi cấu trúc cú pháp; kiểm tra cách viết lệnh.
3. **Phân tích ngữ nghĩa:** kiểm tra kiểu, khai báo, cách dùng tên và những ràng buộc của ngôn ngữ.
4. **Biểu diễn trung gian/tối ưu hóa/sinh mã:** chọn cách biểu diễn và chuyển tới mã đích phù hợp với kiến trúc CPU hoặc môi trường thực thi.
5. **Liên kết (linking):** giải quyết tham chiếu giữa các tệp object, thư viện và ký hiệu cần thiết để tạo kết quả liên kết.
6. **Nạp và thực thi:** hệ điều hành, bộ nạp và runtime thực hiện phần việc cần thiết để chương trình bắt đầu chạy.

Các bước này là mô hình khái quát, không phải công thức bắt buộc của mọi ngôn ngữ hoặc compiler. Một compiler có thể sinh **bytecode** cho máy ảo thay vì mã máy; một số bước có thể kết hợp, lặp lại hoặc được xử lý lúc chạy.

### 4.1. Biên dịch khác thông dịch như thế nào?

| Cách thực thi | Ví dụ điển hình | Điểm cần hiểu |
|---|---|---|
| **Ahead-of-time (AOT) compilation** | C, C++ trong cấu hình thông thường | Tạo kết quả đích trước khi chạy; vẫn có thể cần thư viện động và runtime. |
| **Thông dịch / thực thi bởi runtime** | Python thông dụng (CPython) | Mã nguồn thường được biên dịch thành bytecode rồi máy ảo thực thi; không phải đọc từng dòng nguồn trực tiếp theo nghĩa đơn giản. |
| **Biên dịch JIT** | Java HotSpot, .NET trong nhiều cấu hình, JavaScript engine hiện đại | Runtime có thể biên dịch một phần mã sang mã máy trong khi chạy để cải thiện hiệu năng. |

Không nên phân loại cứng “ngôn ngữ A là biên dịch, ngôn ngữ B là thông dịch”. Đó thường là đặc tính của **cách triển khai và cấu hình runtime**. Một ngôn ngữ có thể có cả interpreter, AOT compiler và JIT compiler.

### 4.2. Compiler kiểm tra được gì và không kiểm tra được gì?

Compiler có thể phát hiện lỗi cú pháp, sai kiểu hoặc thiếu khai báo trong phạm vi ngôn ngữ và cấu hình kiểm tra. Nhưng:

- `int result = 0` là mã C hợp lệ ngay cả khi khởi tạo bằng 0 khiến thuật toán tìm giá trị lớn nhất bị sai.
- Một chương trình có thể biên dịch thành công nhưng bị chia cho 0, truy cập ngoài vùng nhớ hoặc dùng sai đầu vào.
- Compiler có thể cảnh báo một số lỗi tiềm ẩn, nhưng cảnh báo không thay thế kiểm thử hay phân tích yêu cầu.

Hãy đọc **thông báo lỗi đầu tiên có ý nghĩa** và vị trí liên quan trước khi sửa các lỗi dây chuyền. Các thông báo sau đôi khi chỉ là hệ quả của một dấu ngoặc hoặc khai báo sai phía trước.

## 5. Một ví dụ xuyên suốt: mã hợp lệ nhưng thuật toán sai

Yêu cầu: tìm số lớn nhất trong mảng **không rỗng**. Mã C ban đầu:

~~~c
#include <stddef.h>
#include <stdio.h>

int max_value(const int values[], size_t n) {
    int result = 0;  // Sai khi mọi phần tử đều âm.

    for (size_t i = 0; i < n; ++i) {
        if (values[i] > result) {
            result = values[i];
        }
    }
    return result;
}

int main(void) {
    int numbers[] = {-8, -3, -5};
    size_t n = sizeof numbers / sizeof numbers[0];

    int actual = max_value(numbers, n);
    printf("Gia tri lon nhat: %d\n", actual);
    return actual == -3 ? 0 : 1;
}
~~~

Đầu vào `[-8, -3, -5]` có giá trị lớn nhất là `-3`, nhưng hàm trả `0`. Chương trình **không mắc lỗi cú pháp**. Vấn đề nằm ở giả định ngầm rằng giá trị lớn nhất ít nhất bằng 0.

### 5.1. Biên dịch và chạy từ terminal

Với một trình biên dịch C tương thích như GCC hoặc Clang đã cài và có trong `PATH`, lưu mã thành `main.c` rồi chạy:

~~~sh
cc -std=c11 -Wall -Wextra -Wpedantic -g -O0 main.c -o demo
~~~

Ý nghĩa các tùy chọn thường được GCC/Clang hỗ trợ:

| Tùy chọn | Tác dụng |
|---|---|
| `-std=c11` | Chọn chuẩn ngôn ngữ C11. |
| `-Wall -Wextra -Wpedantic` | Bật thêm các nhóm cảnh báo hữu ích; không có nghĩa bật *mọi* cảnh báo. |
| `-g` | Thêm thông tin phục vụ gỡ lỗi vào kết quả xây dựng. |
| `-O0` | Tắt các tối ưu hóa thông thường để việc theo dõi dòng lệnh và biến dễ hơn. |
| `-o demo` | Chọn tên tệp đầu ra; trên Windows công cụ có thể tạo `demo.exe`. |

Chạy ở Linux/macOS:

~~~sh
./demo
~~~

Trong PowerShell trên Windows, nếu đầu ra là `demo.exe`:

~~~powershell
.\demo.exe
~~~

Kết quả dự kiến:

~~~text
Gia tri lon nhat: 0
~~~

Chương trình trả mã thoát `1` theo biểu thức ở `main` để biểu thị ví dụ kiểm tra đã thất bại. Việc in kết quả không đúng **không khiến trình biên dịch tự báo lỗi**.

Lưu ý: `cc` là tên lệnh phổ biến trên môi trường Unix và khi đã cấu hình một bộ công cụ C phù hợp; Windows không mặc định có lệnh này. Nếu dùng MSVC, cú pháp compiler và công cụ debug khác. Đây là ví dụ về **quy trình**, không giả định công cụ đã sẵn có trên mọi máy.

### 5.2. Sửa thuật toán

Vì tiền điều kiện là mảng có ít nhất một phần tử, hãy khởi tạo bằng phần tử đầu tiên:

~~~c
int max_value(const int values[], size_t n) {
    // Tien dieu kien: values hop le va n >= 1.
    int result = values[0];

    for (size_t i = 1; i < n; ++i) {
        if (values[i] > result) {
            result = values[i];
        }
    }
    return result;
}
~~~

Giờ dãy toàn số âm cũng hoạt động: `result` bắt đầu bằng `-8`, tăng lên `-3`, rồi giữ nguyên khi gặp `-5`.

Bài toán có thêm quyết định thiết kế: nếu cho phép mảng rỗng thì không thể đọc `values[0]`. API phải xác định cách báo kết quả “không có giá trị lớn nhất”, chẳng hạn trả trạng thái thành công/thất bại qua một tham số hoặc cấu trúc kết quả. Không nên tự chọn `0` làm đáp án mặc định vì 0 cũng có thể là số hợp lệ.

## 6. Bộ gỡ lỗi: quan sát chương trình đang chạy

**Debugger** cho phép dừng và tiếp tục chương trình tại những thời điểm được chọn, kiểm tra trạng thái và theo dõi dòng điều khiển. Trong trường hợp hỗ trợ, debugger liên kết địa chỉ mã máy với tệp và dòng mã nguồn thông qua **debug symbols**.

### 6.1. Các thao tác cần biết

| Tính năng | Mục đích |
|---|---|
| **Breakpoint** | Dừng khi chương trình đến một vị trí, ví dụ dòng trong hàm `max_value`. |
| **Conditional breakpoint** | Chỉ dừng khi điều kiện đúng, ví dụ `i == 2`; phụ thuộc hỗ trợ của debugger/ngôn ngữ. |
| **Step over / Next** | Chạy tới bước tiếp theo trong cùng cấp lời gọi; không đi vào chi tiết hàm được gọi theo cách thông thường. |
| **Step into / Step** | Đi vào hàm được gọi để xem các câu lệnh bên trong khi có thông tin và mã phù hợp. |
| **Step out / Finish** | Tiếp tục tới lúc hàm hiện tại trả về để quay lại nơi gọi. |
| **Continue** | Tiếp tục chạy tới breakpoint khác, điểm dừng khác hoặc lúc chương trình kết thúc. |
| **Call stack / Backtrace** | Xem chuỗi hàm đang gọi nhau, vị trí và ngữ cảnh của mỗi lời gọi. |
| **Locals / Watch / Evaluate** | Xem biến tại frame hiện tại, theo dõi biểu thức hoặc đánh giá biểu thức; lưu ý một số cách đánh giá có thể gây tác dụng phụ. |
| **Watchpoint / Data breakpoint** | Dừng khi vùng nhớ hoặc giá trị được theo dõi bị truy cập/thay đổi, tùy nền tảng hỗ trợ. |

Một **breakpoint** không phải là bản sửa chương trình; nó chỉ khiến quá trình thực thi dừng để quan sát. Chạy dưới debugger có thể làm thay đổi thời gian thực thi, đặc biệt với lỗi liên quan luồng hoặc cạnh tranh đồng thời.

### 6.2. Lần theo lỗi `max_value`

Nếu chương trình được xây dựng bằng GCC/Clang với `-g -O0` và máy đã cài GDB phù hợp, có thể bắt đầu bằng:

~~~sh
gdb ./demo
~~~

Trong GDB, thao tác cơ bản:

~~~text
(gdb) break max_value
(gdb) run
(gdb) next
(gdb) print n
(gdb) print result
(gdb) print values[0]
(gdb) next
(gdb) print result
(gdb) backtrace
(gdb) continue
(gdb) quit
~~~

Lệnh `next` chạy qua một dòng hoặc lệnh ở mức mã nguồn; có thể cần lặp `next` hoặc đặt breakpoint ngay tại dòng `if` để theo dõi từng vòng lặp. Vị trí dừng và cách trình bày biến còn tùy bản biên dịch và debugger.

Điều cần quan sát là:

1. Vào `max_value` với mảng ba số âm.
2. Sau khi câu lệnh khởi tạo chạy, `result` bằng **0**.
3. Điều kiện `values[i] > result` sai với từng số âm.
4. Không vòng lặp nào cập nhật `result`; hàm trả **0**.

Vậy bằng chứng đủ để kết luận lỗi nằm ở **giá trị khởi tạo**, không nằm ở `printf`, `main` hoặc máy biên dịch.

Trong IDE, các bước thường tương ứng với nút đặt breakpoint bên lề tệp, nút *Start Debugging*, *Step Over*, bảng *Variables* và *Call Stack*. Các công cụ có thể sử dụng một giao thức như **Debug Adapter Protocol (DAP)** để kết nối giao diện editor với debugger phía sau; DAP không phải trình biên dịch.

### 6.3. Đọc call stack

Ví dụ:

~~~text
main()
  -> process_request()
      -> compute_total()
          -> read_item()
~~~

Khi dừng trong `read_item`, call stack giúp biết **ai đã gọi nó**, từ đâu và với tham số nào. Rất nhiều lỗi xảy ra do dữ liệu truyền từ nơi gọi, chứ không phải do dòng mà chương trình vừa dừng.

Phân biệt thêm:

- **Stack frame:** ngữ cảnh của một lời gọi hàm cụ thể; có thể chứa tham số, biến cục bộ và địa chỉ quay về.
- **Heap:** vùng cấp phát động, có thời gian sống khác với frame; một con trỏ trong frame có thể tham chiếu tới dữ liệu trên heap.
- **Scope của biến:** phạm vi tên biến tồn tại theo ngôn ngữ; có biến “không hiển thị” trong debugger do scope, tối ưu hóa hoặc thiếu debug symbols.

Cần hiểu cấu trúc chương trình và mô hình bộ nhớ khi xem lỗi con trỏ, tham chiếu `null`, truy cập mảng hoặc đối tượng bị hủy.

## 7. Phân loại lỗi để tìm đúng công cụ

| Loại lỗi | Ví dụ | Dấu hiệu | Công cụ hữu ích |
|---|---|---|---|
| **Cú pháp** | Quên `;` trong C hoặc `:` trong Python | Trình phân tích cú pháp báo lỗi trước hoặc khi chạy | Editor diagnostics, compiler/interpreter. |
| **Kiểu / ngữ nghĩa tĩnh** | Gọi hàm với kiểu tham số không phù hợp | Compiler hoặc bộ kiểm tra kiểu báo lỗi | Compiler, static analyzer, type checker. |
| **Liên kết** | Khai báo hàm nhưng thiếu định nghĩa cần liên kết | `undefined reference` hoặc lỗi ký hiệu tương đương | Linker, build config, trình quản lý thư viện. |
| **Khi chạy** | Chia cho 0; truy cập sai vùng nhớ | Exception, crash, kết quả không hợp lệ hoặc hành vi không xác định | Debugger, log, sanitizer, kiểm thử. |
| **Logic** | Hàm tìm max trả 0 cho dãy toàn số âm | Chạy bình thường nhưng kết quả sai | Test theo trường hợp, debugger, kiểm tra bất biến. |
| **Môi trường** | Sai phiên bản SDK, thiếu DLL/shared library, sai `PATH` | Máy này chạy được, máy khác không | Terminal, cấu hình runtime, quản lý dependency. |
| **Hiệu năng** | Độ trễ cao, CPU hoạt động quá mức | Chương trình đúng nhưng chậm | Profiler, benchmark, tracing; debugger chỉ hỗ trợ tìm hiểu một phần. |

Lỗi hiển thị tại một dòng **không nhất thiết có nguyên nhân ở dòng đó**. Ví dụ bộ nạp báo thiếu thư viện khi chạy là lỗi môi trường/phụ thuộc, khác với lỗi compiler phân tích mã nguồn.

Với lỗi bộ nhớ trong C/C++, các công cụ phát hiện lỗi runtime như AddressSanitizer hoặc UndefinedBehaviorSanitizer (khi compiler và nền tảng hỗ trợ) có thể bổ sung bằng chứng. Chúng cũng không thay thế thiết kế dữ liệu và kiểm thử.

## 8. Thực hành tương tự với ngôn ngữ có runtime: Python

Python giúp quan sát một quy trình khác. Lưu `example.py`:

~~~python
def average(values):
    return sum(values) / len(values)

print(average([2, 4, 6]))  # 4.0
print(average([]))         # ZeroDivisionError
~~~

Kiểm tra cú pháp (không chạy thân chương trình):

~~~sh
python -m py_compile example.py
~~~

Khi sử dụng CPython, thao tác này biên dịch mã thành bytecode và có thể tạo tệp trong thư mục `__pycache__`. Nó phát hiện lỗi cú pháp, nhưng **không** phát hiện phép chia cho 0 phát sinh khi thực thi đoạn mã.

Chạy dưới trình gỡ lỗi tiêu chuẩn của Python:

~~~sh
python -m pdb example.py
~~~

Một số lệnh trong `pdb` có tên gần với GDB:

~~~text
(Pdb) b average
(Pdb) c
(Pdb) p values
(Pdb) n
(Pdb) p len(values)
(Pdb) where
(Pdb) c
~~~

`b` đặt breakpoint, `c` tiếp tục, `n` chuyển sang câu lệnh kế tiếp, `p` in biểu thức và `where` hiển thị call stack. Khi hàm được gọi lần thứ hai, `values` là `[]`, độ dài bằng 0 và phép chia gây `ZeroDivisionError`. Có thể dùng `breakpoint()` trong Python để chủ động tạo điểm dừng khi cơ chế debug được cấu hình phù hợp.

Ví dụ cho thấy mỗi môi trường có cách chạy và điều tra riêng, nhưng **quy trình suy luận** giống nhau: tạo đầu vào tái hiện, dừng tại vị trí nghi ngờ, kiểm tra dữ liệu, so sánh với điều kiện tiền đề và sửa nguyên nhân.

## 9. Quy trình gỡ lỗi có phương pháp

Không cần đoán mò hoặc sửa nhiều dòng cùng lúc. Một quy trình ổn định:

### Bước 1: Tái hiện

Ghi lại đầu vào, kết quả mong đợi, kết quả thực tế, phiên bản công cụ, hệ điều hành và lệnh chạy. Nếu lỗi không ổn định, ghi điều kiện tải, thời gian, luồng hoặc dữ liệu gây lỗi.

Ví dụ:

~~~text
Input:  [-8, -3, -5]
Expect: -3
Actual: 0
Build:  cc -std=c11 -g -O0 main.c -o demo
~~~

### Bước 2: Thu hẹp phạm vi

Xác định loại lỗi. Nếu chương trình không biên dịch, đọc lỗi compiler trước. Nếu chạy sai giá trị, viết bài kiểm tra tái hiện tối thiểu và lần theo dữ liệu. Nếu chỉ hỏng trên một máy, kiểm tra môi trường và dependency.

### Bước 3: Đặt giả thuyết có thể kiểm tra

Ví dụ: “Giá trị khởi tạo `result=0` khiến mọi phần tử âm không thể thay thế nó”. Giả thuyết dự đoán được điều quan sát: điều kiện cập nhật luôn sai.

### Bước 4: Kiểm tra bằng bằng chứng

Dùng breakpoint, biến quan sát, log hoặc test để kiểm tra giả thuyết. Ưu tiên giá trị thực tế hơn suy đoán từ mã.

### Bước 5: Sửa nguyên nhân và kiểm thử lại

Sửa khởi tạo, chạy lại trường hợp lỗi và thêm các trường hợp biên:

| Đầu vào | Kết quả mong đợi |
|---|---|
| `[7]` | `7` |
| `[-8, -3, -5]` | `-3` |
| `[0, 0]` | `0` |
| `[4, 10, 2]` | `10` |
| `[-2, -2]` | `-2` |

Đối với đầu vào rỗng, thay vì đoán đáp án, cần làm rõ hợp đồng của hàm. Nếu hàm chỉ nhận mảng không rỗng, điều kiện ấy nên được tài liệu hóa và kiểm tra tại ranh giới nhận dữ liệu.

### Bước 6: Ngăn lỗi tái diễn

Thêm test hồi quy phản ánh tình huống đã hỏng. Giữ lại trường hợp đầu vào nhỏ nhất thể hiện lỗi; không chỉ kiểm tra một bộ dữ liệu ngẫu nhiên “chạy được”.

**Debugger hỗ trợ quan sát; kiểm thử giúp xác minh hành vi mong đợi một cách lặp lại.** Một lần nhìn thấy biến đúng trong debugger chưa đủ chứng minh mọi trường hợp đều đúng.

## 10. Những khó khăn thường gặp khi dùng debugger

### 10.1. Build debug và build release không giống nhau

Một cấu hình debug thường giữ thêm symbol, hạn chế tối ưu hóa để dễ theo dõi. Bản phát hành có thể dùng tối ưu hóa mạnh, làm một số biến bị loại bỏ, gộp hoặc thay đổi vị trí; thứ tự câu lệnh nguồn không còn tương ứng trực tiếp với cách thực thi.

Khi debugger báo biến *optimized out* hoặc bước chạy “nhảy dòng”, đó có thể là hậu quả của tối ưu hóa hoặc thiếu debug symbol, không nhất thiết là lỗi của debugger.

Nếu lỗi chỉ tái hiện ở bản release, có thể cần tái hiện với **cùng cấu hình tối ưu hóa** và giữ symbol thích hợp. Không nên kết luận rằng bản debug chạy đúng thì bản release chắc chắn đúng.

### 10.2. Đa luồng và bất đồng bộ

Khi nhiều luồng hoặc tác vụ bất đồng bộ cùng truy cập trạng thái, một breakpoint có thể làm thay đổi thứ tự thực thi, khiến lỗi cạnh tranh biến mất hoặc xuất hiện theo cách khác (*timing-sensitive bug*).

Hãy xác định luồng đang dừng, xem call stack của từng luồng, thu thập thời điểm và định danh yêu cầu qua log/tracing, và dùng công cụ kiểm tra race khi phù hợp. Trong chương trình bất đồng bộ, call stack vật lý không luôn biểu diễn đầy đủ chuỗi tác vụ logic; cần theo dõi context hoặc trace tương ứng.

### 10.3. Gỡ lỗi từ xa và bảo mật

Trong container, máy ảo hoặc máy chủ, mã có thể chạy ngoài máy đang mở editor. **Remote debugger** cho phép kết nối tới tiến trình hoặc dịch vụ mục tiêu nhưng phải cấu hình xác thực, phân quyền và đường kết nối an toàn. Tránh để cổng gỡ lỗi mở công khai, vì một debugger có thể quan sát dữ liệu và điều khiển tiến trình.

Không ghi mật khẩu, token, dữ liệu cá nhân hoặc nội dung riêng tư vào log/debug snapshot. Khi chia sẻ ảnh màn hình debugger, kiểm tra bảng biến và thông tin kết nối trước.

### 10.4. Lỗi chỉ xảy ra trong môi trường thật

Một số lỗi phụ thuộc hệ điều hành, kiến trúc CPU, locale, múi giờ, đường dẫn, quyền truy cập, thư viện, tốc độ mạng hoặc dữ liệu sản xuất. Khi đó, cần tạo bộ dữ liệu tái hiện đã làm sạch, so sánh cấu hình và đo đạc có kiểm soát; tránh sửa code chỉ để che dấu một sự khác biệt môi trường chưa hiểu.

## 11. Xây dựng môi trường phát triển có thể lặp lại

Một lần “chạy được trên máy tôi” chưa đảm bảo thành viên khác có thể chạy lại. Hãy xác định rõ:

1. **Ngôn ngữ và phiên bản runtime/compiler**, ví dụ compiler hỗ trợ chuẩn C11 hoặc phiên bản Python mà dự án yêu cầu.
2. **Dependency và phiên bản**, gồm thư viện, SDK, gói build và cách khóa phiên bản.
3. **Lệnh build, test, run**, nên có đường thực thi từ terminal hoặc CI thay vì phụ thuộc duy nhất vào nút bấm riêng của IDE.
4. **Biến môi trường và quyền**, ví dụ đường dẫn công cụ và tệp cấu hình; tài khoản truy cập cần được quản lý an toàn.
5. **Cấu hình debug/release**, tệp đầu ra, thư mục làm việc và kiến trúc đích.
6. **Cách kiểm tra kết quả**, gồm test đơn vị, test tích hợp, định dạng mã hoặc static analysis khi thích hợp.

### 11.1. Terminal và đường dẫn thực thi

Trước khi kết luận compiler hỏng, xác nhận công cụ được cài và đang được gọi từ đúng môi trường. Các lệnh tham khảo, tùy hệ thống:

~~~sh
cc --version
python --version
~~~

Chúng chỉ có tác dụng khi lệnh tương ứng đã được cài và tìm thấy trong `PATH`. Trên Windows PowerShell, `Get-Command cc` hoặc `Get-Command python` có thể giúp xác định lệnh được phân giải tới đâu; trên môi trường Unix, thường dùng `command -v cc` hoặc `command -v python`.

Biến `PATH` chứa các thư mục được tìm kiếm khi gọi lệnh theo tên; nó không phải thư mục chứa mã nguồn. **Thư mục làm việc hiện hành** ảnh hưởng đến đường dẫn tương đối tới tệp dữ liệu, cấu hình và tệp kết quả. IDE và terminal có thể chọn các thư mục làm việc khác nhau, nên cần kiểm tra cấu hình chạy.

### 11.2. Build system và kiểm soát phụ thuộc

Với một tệp C, lệnh `cc` trực tiếp là đủ để minh họa. Với dự án có nhiều tệp:

- Build system xác định tệp nào phụ thuộc tệp nào, công cụ cần gọi và lúc nào cần xây dựng lại.
- Trình quản lý gói giúp khai báo và lấy thư viện cần thiết; tệp khóa phiên bản có thể giúp lặp lại tập dependency.
- CI có thể chạy build và test tự động trong một môi trường được khai báo để phát hiện lỗi trước khi tích hợp thay đổi.

Điều này liên hệ tới khái niệm **đồ thị phụ thuộc** trong khoa học máy tính: nếu tệp B phụ thuộc A, thay đổi A có thể khiến B phải được xây dựng lại. Công cụ xây dựng thực hiện công việc này thay vì người lập trình gọi từng lệnh thủ công theo trí nhớ.

## 12. Chọn công cụ theo nhiệm vụ

Không có lựa chọn tốt nhất cho tất cả dự án.

| Tình huống | Tiêu chí quan trọng | Hướng lựa chọn |
|---|---|---|
| Bài tập một vài tệp | Cài đặt gọn, xem nhanh kết quả, học lệnh cơ bản | Editor + terminal + compiler/interpreter. |
| Dự án lớn, nhiều ngôn ngữ và tệp | Điều hướng, refactor, kiểm thử, quản lý build | IDE hoặc editor được cấu hình với language server và build tools. |
| Ứng dụng phụ thuộc framework/SDK đặc thù | Template, thiết bị giả lập, debugger tích hợp, quản lý SDK | Môi trường/IDE được nền tảng hỗ trợ tốt. |
| Lỗi runtime khó tái hiện | Call stack, breakpoint, logging, tracing, hỗ trợ gỡ lỗi từ xa | Debugger phù hợp nền tảng, kết hợp log/test. |
| Phân tích chương trình chậm | CPU, bộ nhớ, I/O, mẫu tải | Profiler và benchmark trước khi tối ưu. |
| Nhóm nhiều thành viên | Khả năng chạy lại, format nhất quán, dependency rõ | Lệnh build/test chung, CI, cấu hình chia sẻ được. |

Các câu hỏi nên đặt khi chọn công cụ: Nó hỗ trợ ngôn ngữ và nền tảng đích không? Có sử dụng được compiler/debugger của dự án không? Có dễ tái hiện build bên ngoài IDE không? Có hỗ trợ những thao tác thường lặp lại không? Chi phí học và vận hành có phù hợp không?

## 13. Bài thực hành tự làm

**Bài 1 — Phân loại công cụ.** Bạn mở tệp C trong editor, viết hàm, bấm *Build* trong IDE, rồi xem chương trình dừng ở breakpoint. Hãy chỉ ra thành phần chịu trách nhiệm chính cho việc sửa văn bản, chuyển mã, liên kết và theo dõi biến đang chạy.

**Gợi ý đáp án:** editor sửa văn bản; compiler xử lý/chuyển mã; linker kết hợp tệp object và thư viện; debugger điều khiển và quan sát chương trình; IDE phối hợp những thao tác ấy.

**Bài 2 — Tìm lỗi logic.** Với mã `max_value` ban đầu, thử `[1, 2, 3]`, `[-1, -2, -3]` và `[0]`. Trường hợp nào thể hiện lỗi? Có thể compiler cảnh báo lỗi logic này một cách chắc chắn không?

**Gợi ý đáp án:** trường hợp toàn âm trả 0 sai; trường hợp còn lại đúng trong ví dụ. Compiler không có nghĩa vụ chứng minh thuật toán đáp ứng mọi yêu cầu; cần test và phân tích logic.

**Bài 3 — Đặt breakpoint có chủ đích.** Với dãy `[-8, -3, -5]`, hãy dừng sau khởi tạo `result`, sau vòng lặp thứ nhất và ngay trước `return`. Ghi lại `result` và `i` khi biến còn trong phạm vi.

**Gợi ý:** kiểm tra `result` luôn bằng 0 ở phiên bản lỗi; sau khi sửa, chuỗi giá trị khi cập nhật có thể là -8, -3, -3.

**Bài 4 — Phân biệt lỗi.** Một dự án báo “không tìm thấy thư viện” khi liên kết; dự án khác xây dựng thành công nhưng lỗi khi đọc file tương đối trong terminal. Hai lỗi nên điều tra ở đâu?

**Gợi ý đáp án:** lỗi đầu xem cấu hình linker, dependency và đường dẫn thư viện; lỗi sau xem thư mục làm việc, đường dẫn tệp và quyền truy cập lúc chạy.

**Bài 5 — Môi trường nhất quán.** Tại sao mở cùng source code trên hai máy có thể sinh hành vi khác nhau?

**Gợi ý:** phiên bản compiler/runtime, hệ điều hành, kiến trúc CPU, phụ thuộc, flags, cấu hình và dữ liệu đầu vào có thể khác; cần khóa thông số quan trọng và tái hiện bằng lệnh rõ ràng.

## 14. Ghi nhớ

- **Editor** giúp viết và điều hướng mã; **IDE** tích hợp quy trình phát triển; **compiler** chuyển mã và phát hiện một lớp lỗi; **debugger** giúp quan sát thực thi để xác định nguyên nhân lỗi.
- Luồng thực thi có nhiều biến thể: compiler có thể tạo mã máy hoặc bytecode, runtime có thể thông dịch hoặc dùng JIT; linker và bộ nạp có vai trò riêng.
- **Biên dịch thành công không chứng minh kết quả đúng.** Hãy kiểm thử trường hợp biên và dùng debugger để xem trạng thái thực sự khi chương trình chạy.
- Cần biết cách tái hiện lỗi bằng **đầu vào, lệnh chạy và cấu hình cụ thể**, sau đó đặt giả thuyết, kiểm tra và sửa nguyên nhân.
- Môi trường phát triển có thể lặp lại giúp giảm lỗi khác biệt giữa máy, hỗ trợ làm việc nhóm, CI và bảo trì lâu dài.

### Bảng thuật ngữ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Code editor | Trình soạn thảo mã với tính năng hỗ trợ cú pháp và thao tác mã. |
| IDE | Môi trường tích hợp các bước viết, build, chạy, kiểm thử và gỡ lỗi. |
| Compiler | Công cụ phân tích và biến đổi mã nguồn sang dạng đích. |
| Linker | Công cụ kết hợp các đơn vị chương trình và giải quyết tham chiếu ký hiệu. |
| Runtime / interpreter | Thành phần cung cấp môi trường và cơ chế thực thi mã ở thời gian chạy. |
| JIT | Biên dịch một phần mã trong lúc chương trình đang chạy. |
| Toolchain | Tập công cụ phục vụ xây dựng và thực thi phần mềm. |
| Build system | Công cụ tổ chức các bước build và quan hệ phụ thuộc. |
| Breakpoint | Điểm dừng có chủ đích để kiểm tra trạng thái thực thi. |
| Step over / into / out | Bước qua lời gọi, vào lời gọi hoặc ra khỏi hàm hiện tại. |
| Call stack | Chuỗi lời gọi hàm đang hoạt động tại thời điểm quan sát. |
| Debug symbols | Thông tin hỗ trợ ánh xạ mã thực thi sang tên ký hiệu, tệp và dòng nguồn. |
| LSP / DAP | Giao thức hỗ trợ tính năng phân tích ngôn ngữ / kết nối giao diện gỡ lỗi. |
| Reproducible build | Khả năng lặp lại quá trình xây dựng với đầu vào và môi trường được kiểm soát. |
