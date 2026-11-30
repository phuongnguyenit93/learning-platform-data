# Liên kết tĩnh, liên kết động và thư viện dùng chung

## 1. Vì sao chương trình cần liên kết thư viện?

Một chương trình thường không tự cài đặt mọi chức năng từ đầu. Khi cần đọc tệp, xử lý chuỗi, mã hóa dữ liệu hoặc giao tiếp mạng, chương trình có thể gọi các hàm đã được cung cấp bởi thư viện. Thư viện giúp tái sử dụng mã, giảm công sức phát triển và tạo ra giao diện chung giữa các thành phần phần mềm.

Mã nguồn gọi một hàm thư viện chưa đủ để tạo thành chương trình có thể chạy. Trình biên dịch có thể chuyển từng tệp nguồn thành tệp đối tượng, nhưng các lời gọi hàm và biến toàn cục vẫn cần được kết nối với phần định nghĩa tương ứng. Quá trình kết hợp các tệp đối tượng và thư viện để tạo chương trình hoặc thư viện khác được gọi là **liên kết (linking)**.

Có hai cách tổ chức phổ biến:

- **Liên kết tĩnh (static linking):** mã cần thiết từ thư viện được đưa vào tệp thực thi hoặc thư viện đầu ra trong quá trình liên kết.
- **Liên kết động (dynamic linking):** chương trình giữ các tham chiếu tới thư viện dùng chung; trình nạp (loader) và bộ liên kết động (dynamic linker) tìm, ánh xạ và kết nối thư viện khi chương trình được nạp hoặc trong lúc chạy.

Thư viện dùng chung (shared library) là cách phân phối mã có thể được nhiều chương trình sử dụng. Liên kết động thường dùng thư viện dùng chung, nhưng hai khái niệm không hoàn toàn đồng nghĩa: “liên kết động” mô tả cách giải quyết phụ thuộc khi nạp/chạy, còn “thư viện dùng chung” mô tả dạng thư viện có thể được chia sẻ giữa các chương trình.

## 2. Từ mã nguồn đến tệp thực thi

### 2.1. Các bước biên dịch và liên kết

Một quy trình native build điển hình gồm:

1. **Tiền xử lý (preprocessing):** xử lý chỉ thị như include, macro và điều kiện biên dịch.
2. **Biên dịch (compilation):** chuyển mã nguồn thành mã máy hoặc dạng trung gian, thường tạo tệp assembly hoặc object.
3. **Lắp ráp (assembling):** chuyển assembly thành tệp đối tượng có mã máy, dữ liệu, bảng ký hiệu và thông tin relocation.
4. **Liên kết (linking):** kết hợp các tệp đối tượng, thư viện, giải quyết ký hiệu và áp dụng relocation để tạo tệp thực thi hoặc thư viện.
5. **Nạp (loading):** hệ điều hành tạo tiến trình, ánh xạ các phân đoạn cần thiết vào không gian địa chỉ và chuyển quyền điều khiển tới điểm vào chương trình.

Sơ đồ:

    Mã nguồn A       Mã nguồn B
        |                |
        v                v
    Compiler         Compiler
        |                |
        v                v
    A.o / A.obj      B.o / B.obj
        \                /
         \              /
          v            v
            Linker + Libraries
                    |
                    v
              Executable
                    |
                    v
             Loader / OS
                    |
                    v
               Process

Tệp đối tượng thường chứa các section như mã lệnh, dữ liệu đã khởi tạo, dữ liệu chưa khởi tạo, bảng ký hiệu và thông tin relocation. Linker sử dụng các thông tin này để xác định địa chỉ cuối cùng của hàm và biến.

### 2.2. Symbol và symbol resolution

**Symbol (ký hiệu)** là tên mà trình biên dịch và linker dùng để đại diện cho hàm, biến hoặc đối tượng cần liên kết. Ví dụ, một tệp nguồn có thể gọi hàm `calculate_total()`, nhưng phần định nghĩa hàm nằm trong một tệp đối tượng khác.

Trong quá trình liên kết, linker thực hiện **symbol resolution**:

- Tìm định nghĩa cho các symbol được tham chiếu.
- Xác định symbol nào được xuất ra để thành phần khác có thể sử dụng.
- Kiểm tra các tham chiếu chưa được giải quyết.
- Xử lý trường hợp có nhiều định nghĩa hoặc xung đột theo quy tắc của định dạng và ngôn ngữ.

Nếu một symbol được gọi nhưng không có định nghĩa phù hợp trong các object file hoặc thư viện được cung cấp, linker thường báo lỗi unresolved/undefined reference. Nếu có nhiều định nghĩa xung đột, linker có thể báo lỗi multiple definition hoặc áp dụng quy tắc cụ thể của nền tảng.

### 2.3. Relocation

Một tệp object chưa biết chính xác vị trí cuối cùng của mọi đoạn mã và dữ liệu trong chương trình. Lệnh gọi hàm có thể cần địa chỉ hàm đích; lệnh truy cập biến toàn cục cần địa chỉ dữ liệu. **Relocation** là quá trình điều chỉnh các vị trí tham chiếu khi linker hoặc loader biết địa chỉ phù hợp.

Với liên kết tĩnh, linker thường áp dụng nhiều relocation trước khi tạo executable. Với thư viện dùng chung, một số relocation có thể được xử lý khi nạp hoặc trong lúc chạy, tùy định dạng tệp và cơ chế liên kết.

Các định dạng phổ biến gồm ELF trên nhiều hệ Unix-like, PE/COFF trên Windows và Mach-O trên macOS. Cấu trúc cụ thể khác nhau nhưng đều cần thông tin để linker và loader kết nối mã với dữ liệu, symbol và thư viện.

## 3. Liên kết tĩnh (Static Linking)

### 3.1. Cách hoạt động

Với liên kết tĩnh, linker lấy các phần mã và dữ liệu cần thiết từ object file hoặc thư viện tĩnh rồi đưa vào đầu ra. Trên Unix-like, thư viện tĩnh thường có phần mở rộng `.a`; trên Windows thường gặp `.lib` cho thư viện tĩnh, dù `.lib` cũng có thể là import library dùng với DLL.

Một thư viện tĩnh thường là tập hợp các object file được đóng gói trong archive. Linker tìm các symbol cần thiết và lấy object member phù hợp để giải quyết tham chiếu. Tùy linker và tùy chọn build, toàn bộ object member hoặc section không dùng có thể được loại bỏ; không nên mặc định mọi byte trong archive đều được đưa vào executable.

Ví dụ với GCC:

```sh
gcc -c main.c -o main.o
gcc -c math_utils.c -o math_utils.o
ar rcs libmath_utils.a math_utils.o
gcc main.o -L. -lmath_utils -o app
```

Lệnh cuối yêu cầu linker tìm thư viện `libmath_utils.a` trong thư mục hiện tại. Nếu thư viện tĩnh được chọn, các object member cần thiết được kết hợp vào `app`.

Trình tự thư viện trên dòng lệnh có thể quan trọng với linker truyền thống: thư viện thường cần xuất hiện sau object file hoặc thư viện đang tham chiếu tới symbol của nó. Các linker hiện đại có thể có tùy chọn group hoặc cơ chế khác, nhưng vẫn cần hiểu thứ tự phụ thuộc khi xử lý lỗi undefined reference.

### 3.2. Đặc điểm của executable liên kết tĩnh

Sau khi liên kết tĩnh thành công, mã thư viện cần thiết thường nằm trong chính executable. Khi chạy, chương trình không cần tìm đúng bản thư viện tĩnh ban đầu để giải quyết những symbol đã được liên kết vào tệp.

Điều đó giúp việc triển khai đơn giản hơn ở khía cạnh phụ thuộc thư viện, nhưng không có nghĩa executable hoàn toàn độc lập với môi trường. Chương trình vẫn có thể phụ thuộc vào kernel, system call, thiết bị, cấu hình, dữ liệu ngoài, chứng thư, plugin hoặc các thành phần động khác.

### 3.3. Ưu điểm

- **Triển khai dễ dự đoán hơn:** các phần mã thư viện được liên kết vào executable nên giảm phụ thuộc vào việc máy đích có cài đúng phiên bản thư viện đó.
- **Giảm lỗi thiếu thư viện lúc chạy:** các symbol đã được liên kết tĩnh không cần loader tìm thư viện tương ứng.
- **Kiểm soát phiên bản tại thời điểm build:** phiên bản mã thư viện được chọn khi tạo executable.
- **Có thể phù hợp với môi trường tối giản:** một số công cụ dòng lệnh, tiện ích phục hồi hoặc phần mềm nhúng muốn giảm phụ thuộc runtime.
- **Một số đường gọi có thể đơn giản hơn:** không cần tra cứu symbol động cho các hàm đã được liên kết tĩnh, dù compiler/linker vẫn có thể tối ưu cả hai kiểu.

### 3.4. Nhược điểm

- **Tệp thực thi có thể lớn hơn:** mã thư viện cần thiết được đưa vào mỗi executable. Nếu nhiều chương trình dùng cùng thư viện, mã có thể bị lặp trong các tệp.
- **Cập nhật thư viện cần build lại:** khi thư viện có bản vá bảo mật hoặc sửa lỗi, executable đã liên kết tĩnh thường cần được liên kết lại và triển khai lại để nhận mã mới.
- **Tốn dung lượng lưu trữ và có thể tăng áp lực bộ nhớ:** các chương trình khác nhau có thể mang bản sao mã thư viện riêng; hệ điều hành không thể luôn chia sẻ chúng hiệu quả như các trang mã của một shared library.
- **Khó cập nhật độc lập:** nhà vận hành không thể đơn giản thay một shared library để cập nhật tất cả chương trình tương thích.
- **Có thể gặp vấn đề giấy phép hoặc cấu hình build:** việc phân phối mã thư viện trong executable phải tuân thủ giấy phép và điều kiện kỹ thuật của thư viện.

Liên kết tĩnh không nhất thiết luôn tạo tệp lớn hoặc chậm. Linker có thể loại bỏ section không dùng, compiler có thể tối ưu liên thủ tục trong một số cấu hình, và phần chi phí thực tế phụ thuộc kích thước thư viện cùng cách triển khai.

## 4. Liên kết động (Dynamic Linking)

### 4.1. Cách hoạt động

Với liên kết động, executable chứa thông tin về các thư viện cần thiết và các symbol mà chương trình sử dụng. Khi chương trình được khởi chạy, loader hoặc dynamic linker tìm thư viện, ánh xạ chúng vào không gian địa chỉ và giải quyết những tham chiếu cần thiết.

Trên Linux, thư viện dùng chung thường có phần mở rộng `.so`; trên macOS thường là `.dylib` hoặc framework; trên Windows thường là `.dll`. Tên và cơ chế tìm kiếm khác nhau theo hệ điều hành.

Ví dụ, chương trình có thể được liên kết với thư viện dùng chung:

```sh
gcc main.o -L. -lmath_utils -Wl,-rpath,'$ORIGIN' -o app
```

Nếu linker chọn shared library `libmath_utils.so`, executable lưu thông tin phụ thuộc tương ứng. Tùy cấu hình, rpath ở ví dụ giúp loader tìm thư viện trong thư mục cạnh executable trên ELF systems hỗ trợ `$ORIGIN`.

### 4.2. Vai trò của loader và dynamic linker

Khi hệ điều hành tạo tiến trình, loader và dynamic linker phối hợp để:

1. Đọc định dạng executable và xác định các segment cần ánh xạ.
2. Tìm các thư viện phụ thuộc theo quy tắc của nền tảng.
3. Ánh xạ executable và shared libraries vào không gian địa chỉ.
4. Thực hiện relocation cần thiết.
5. Giải quyết symbol động và thiết lập các bảng/thunk phục vụ lời gọi.
6. Chạy các hàm khởi tạo thư viện theo quy tắc runtime.
7. Chuyển điều khiển tới entry point của chương trình.

Không phải mọi nền tảng đều thực hiện toàn bộ các bước theo cùng thứ tự hoặc cùng một thành phần. Trên một số hệ thống, kernel loader và user-space dynamic linker chia sẻ trách nhiệm.

### 4.3. Load-time linking và runtime loading

Cần phân biệt hai tình huống:

- **Liên kết động khi nạp (load-time dynamic linking):** chương trình khai báo phụ thuộc thư viện; các thư viện được tìm và liên kết khi executable khởi động.
- **Nạp thư viện trong lúc chạy (runtime/dynamic loading):** chương trình chủ động yêu cầu nạp một thư viện hoặc module khi cần, ví dụ plugin.

Trên POSIX, các API như `dlopen()`, `dlsym()` và `dlclose()` hỗ trợ nạp thư viện, tìm symbol và giảm tham chiếu tới handle. Trên Windows có các API như `LoadLibrary()`, `GetProcAddress()` và `FreeLibrary()`.

Runtime loading cho phép ứng dụng chỉ nạp plugin khi tính năng được dùng, nhưng cần xử lý trường hợp thiếu file, sai phiên bản, symbol không tồn tại hoặc module không tương thích.

### 4.4. Lazy binding và eager binding

Một số nền tảng hỗ trợ **lazy binding**: trì hoãn giải quyết một số symbol hàm cho tới lần đầu tiên hàm được gọi. Cơ chế này có thể giảm công việc khởi động nếu nhiều hàm thư viện không bao giờ được sử dụng.

**Eager binding** giải quyết các symbol cần thiết sớm hơn, thường trong lúc nạp. Điều này có thể làm tăng thời gian khởi động nhưng giúp phát hiện lỗi phụ thuộc sớm và tránh chi phí tra cứu ở lần gọi đầu.

Cách hoạt động và tùy chọn điều khiển phụ thuộc hệ điều hành, định dạng binary, linker và loader. Lazy binding không phải luôn được bật và không áp dụng giống nhau cho mọi loại relocation.

## 5. Thư viện dùng chung (Shared Libraries)

### 5.1. Chia sẻ mã giữa nhiều tiến trình

Một shared library là một module mã đã được biên dịch, có thể được nhiều tiến trình nạp và sử dụng. Mỗi tiến trình có không gian địa chỉ riêng, nhưng hệ điều hành có thể ánh xạ cùng các trang mã chỉ đọc của thư viện vào nhiều tiến trình.

Ví dụ, nếu nhiều ứng dụng cùng dùng thư viện chuẩn C, hệ điều hành có thể giữ các trang mã thư viện trong RAM và ánh xạ chúng vào nhiều tiến trình. Điều này giúp tránh phải giữ một bản mã vật lý riêng cho từng tiến trình trong nhiều trường hợp.

Không nên hiểu rằng mọi dữ liệu trong thư viện đều được chia sẻ. Vùng dữ liệu có thể ghi thường có trạng thái riêng theo tiến trình hoặc được xử lý bằng cơ chế copy-on-write. Mã có thể chia sẻ vật lý, trong khi dữ liệu toàn cục thay đổi vẫn được cô lập theo ngữ nghĩa của tiến trình.

### 5.2. Position-independent code (PIC)

Thư viện dùng chung thường được xây dựng dưới dạng **position-independent code (PIC)** hoặc cơ chế tương đương để có thể được ánh xạ tại địa chỉ khác nhau mà không cần sửa trực tiếp mọi lệnh mã.

Trên ELF, PIC có thể dùng Global Offset Table (GOT) và Procedure Linkage Table (PLT) để truy cập dữ liệu hoặc gọi hàm qua các mục tham chiếu được điều chỉnh khi nạp hoặc lúc chạy. Cấu trúc cụ thể phụ thuộc kiến trúc CPU và công cụ build.

PIC hỗ trợ Address Space Layout Randomization (ASLR), vì thư viện có thể được đặt ở địa chỉ khác nhau giữa các lần chạy mà vẫn hoạt động đúng theo quy tắc relocation.

### 5.3. Lợi ích

- **Tiết kiệm bộ nhớ:** các trang mã dùng chung có thể được nhiều tiến trình ánh xạ.
- **Giảm kích thước executable:** chương trình lưu tham chiếu tới thư viện thay vì chứa toàn bộ mã thư viện.
- **Cập nhật độc lập:** có thể thay phiên bản thư viện tương thích mà không cần build lại mọi chương trình, trong giới hạn ABI.
- **Tái sử dụng và module hóa:** nhiều ứng dụng có thể dùng cùng một implementation.
- **Hỗ trợ plugin:** ứng dụng có thể nạp module khi cần.

### 5.4. Nhược điểm

- **Phụ thuộc runtime:** nếu thư viện thiếu hoặc loader tìm nhầm phiên bản, chương trình có thể không khởi động.
- **Tương thích ABI:** thư viện thay đổi giao diện nhị phân có thể làm ứng dụng cũ không còn chạy đúng.
- **Chi phí khởi động và giải quyết symbol:** loader cần tìm, ánh xạ và liên kết thư viện.
- **Rủi ro tìm nhầm thư viện:** cấu hình search path không an toàn có thể khiến ứng dụng nạp mã không đáng tin cậy.
- **Quản lý phiên bản phức tạp:** nhiều ứng dụng có thể yêu cầu các phiên bản hoặc ABI khác nhau.

## 6. So sánh liên kết tĩnh và liên kết động

| Tiêu chí | Liên kết tĩnh | Liên kết động |
|---|---|---|
| Thời điểm kết nối thư viện | Chủ yếu tại build/link time | Khi nạp hoặc lúc chạy |
| Mã thư viện trong executable | Các phần cần thiết thường được đưa vào | Thường chỉ có tham chiếu và metadata phụ thuộc |
| Phụ thuộc runtime | Ít phụ thuộc shared library đã liên kết | Cần thư viện tương thích có thể được loader tìm thấy |
| Kích thước executable | Thường lớn hơn | Thường nhỏ hơn |
| Chia sẻ trang mã giữa tiến trình | Ít thuận lợi hơn với bản sao mã nằm trong mỗi executable | Có thể chia sẻ các trang mã chỉ đọc |
| Cập nhật thư viện | Thường cần liên kết và triển khai lại executable | Có thể cập nhật thư viện độc lập nếu ABI tương thích |
| Độ phức tạp triển khai | Dễ gói mã thư viện hơn | Cần quản lý search path, phiên bản và phụ thuộc |
| Plugin lúc chạy | Không phải cơ chế tự nhiên | Hỗ trợ nạp module động |
| Rủi ro tương thích | Phiên bản được đóng vào build, nhưng vẫn có phụ thuộc khác | Có thể gặp lỗi thiếu symbol hoặc không tương thích ABI |

Không nên chỉ dựa vào kích thước file để kết luận tổng mức tiêu thụ bộ nhớ. Một ứng dụng liên kết động có thể cần nhiều thư viện được ánh xạ; ứng dụng tĩnh có thể chứa nhiều mã hơn nhưng không phải mọi trang đều được đọc vào RAM ngay lập tức. Cần đo theo workload và cách loader, hệ điều hành quản lý bộ nhớ.

## 7. Symbol, ABI và tương thích phiên bản

### 7.1. API và ABI

**API (Application Programming Interface)** là giao diện ở mức mã nguồn: tên hàm, tham số, kiểu dữ liệu và quy tắc sử dụng mà lập trình viên nhìn thấy.

**ABI (Application Binary Interface)** là giao diện ở mức nhị phân: quy ước gọi hàm, cách truyền tham số, cách trả kết quả, layout kiểu dữ liệu, tên symbol, quy tắc liên kết và các chi tiết tương thích giữa binary.

Hai phiên bản thư viện có thể giữ API tương tự nhưng phá vỡ ABI nếu thay đổi layout cấu trúc, quy ước gọi hoặc symbol xuất. Ngược lại, thư viện có thể thay đổi phần triển khai nội bộ mà vẫn giữ ABI tương thích.

### 7.2. Symbol versioning

Một số hệ thống hỗ trợ gắn phiên bản với symbol để một executable yêu cầu đúng phiên bản giao diện nhị phân mà nó được build dựa trên. Trên ELF, symbol versioning có thể cho phép nhiều phiên bản symbol cùng tồn tại trong một shared library, tùy công cụ và quy tắc phát hành.

Nếu thư viện bỏ một symbol mà ứng dụng cần, loader hoặc dynamic linker có thể báo lỗi khi khởi động hoặc khi symbol được giải quyết. Nếu symbol tồn tại nhưng ABI đã thay đổi không tương thích, chương trình có thể lỗi ở runtime hoặc hành xử sai.

### 7.3. Semantic compatibility

Ngay cả khi ABI không đổi, thay đổi ngữ nghĩa vẫn có thể làm ứng dụng hoạt động khác. Ví dụ, hàm vẫn có cùng chữ ký nhưng thay đổi cách xử lý timeout, thứ tự kết quả hoặc chính sách lỗi. Vì vậy, tương thích nhị phân không thay thế kiểm thử hành vi và cam kết tương thích của nhà cung cấp thư viện.

### 7.4. Semantic versioning không tự bảo đảm ABI

Một thư viện có thể dùng version dạng MAJOR.MINOR.PATCH, nhưng quy tắc tăng phiên bản chỉ có ý nghĩa nếu dự án thực thi chính sách rõ ràng. Không thể suy ra mọi bản cập nhật minor đều giữ ABI nếu nhà cung cấp không cam kết điều đó.

## 8. Tìm thư viện lúc chạy và lỗi phụ thuộc

### 8.1. Runtime search path

Loader cần tìm các shared library mà executable yêu cầu. Các nền tảng có quy tắc tìm kiếm riêng:

- Trên Linux/ELF, việc tìm thư viện có thể liên quan đến RPATH/RUNPATH, biến môi trường như `LD_LIBRARY_PATH`, cache của loader và các thư mục hệ thống.
- Trên Windows, DLL search order xem xét nhiều vị trí như thư mục ứng dụng, thư mục hệ thống và các đường dẫn được cấu hình; thứ tự cụ thể phụ thuộc API và chế độ an toàn.
- Trên macOS, install name, rpath và cơ chế tìm kiếm của dyld ảnh hưởng cách tìm dylib/framework.

Không nên giả định một đường dẫn tìm thư viện có cùng thứ tự trên mọi nền tảng.

### 8.2. Lỗi thường gặp

- **Library not found:** loader không tìm thấy thư viện được yêu cầu.
- **Undefined symbol:** thư viện được tìm thấy nhưng thiếu symbol mà executable hoặc thư viện khác cần.
- **Wrong architecture:** binary hoặc thư viện không phù hợp kiến trúc CPU hoặc định dạng đang chạy.
- **ABI mismatch:** symbol có thể tồn tại nhưng quy ước nhị phân không tương thích.
- **Dependency conflict:** hai thành phần yêu cầu phiên bản hoặc symbol không tương thích.
- **Unsafe search path:** chương trình nạp thư viện từ vị trí mà kẻ tấn công có thể kiểm soát.

Một số công cụ hỗ trợ điều tra như `ldd` trên Linux cho biết phụ thuộc ELF ở mức thực thi; `otool -L` trên macOS liệt kê thư viện liên kết; `dumpbin /DEPENDENTS` trên Windows hiển thị DLL dependency. Cần dùng công cụ phù hợp nền tảng và thận trọng với việc chạy công cụ phân tích trên binary không đáng tin cậy.

### 8.3. Dependency hell

**Dependency hell** là tình trạng các ứng dụng hoặc thư viện có yêu cầu phụ thuộc xung đột, khó cài đặt hoặc khó nâng cấp cùng nhau. Ví dụ, ứng dụng A cần phiên bản thư viện X có ABI cũ, trong khi ứng dụng B cần phiên bản mới không tương thích.

Các cách giảm vấn đề gồm:

- Quản lý phiên bản và ABI có chính sách rõ.
- Đóng gói thư viện cùng ứng dụng trong thư mục riêng khi phù hợp.
- Dùng package manager hoặc container để quản lý môi trường.
- Đặt tên thư viện theo phiên bản ABI khi nền tảng hỗ trợ.
- Kiểm thử nâng cấp và tương thích ngược.
- Tránh thay thế thư viện hệ thống bằng bản tùy chỉnh không được kiểm soát.

## 9. Ví dụ thực tế với C

Giả sử có một thư viện đơn giản:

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

Ứng dụng sử dụng thư viện:

```c
/* main.c */
#include <stdio.h>
#include "math_utils.h"

int main(void) {
    printf("%d\n", add(20, 22));
    return 0;
}
```

### 9.1. Tạo thư viện tĩnh

Trên Linux với GCC:

```sh
gcc -c math_utils.c -o math_utils.o
ar rcs libmath_utils.a math_utils.o
gcc main.c -L. -lmath_utils -o app_static
./app_static
```

Linker lấy object member cần thiết từ `libmath_utils.a` và đưa mã hàm `add` vào executable. Sau khi tạo thành công, có thể triển khai `app_static` mà không cần file archive gốc để giải quyết hàm này khi chạy.

### 9.2. Tạo thư viện dùng chung

```sh
gcc -fPIC -c math_utils.c -o math_utils.o
gcc -shared -o libmath_utils.so math_utils.o
gcc main.c -L. -lmath_utils -Wl,-rpath,'$ORIGIN' -o app_dynamic
./app_dynamic
```

Tùy chọn `-fPIC` tạo mã phù hợp để đưa vào shared library trên nền tảng hỗ trợ. `-shared` tạo thư viện dùng chung. Rpath trong ví dụ giúp loader tìm thư viện cùng thư mục với executable trên hệ ELF hỗ trợ cú pháp đó.

Nếu bỏ cấu hình tìm thư viện phù hợp, chương trình có thể liên kết thành công nhưng không chạy được vì loader không tìm thấy `libmath_utils.so`. Đây là khác biệt quan trọng: linker tìm thư viện tại build time; loader tìm phụ thuộc tại runtime.

### 9.3. Nạp plugin khi chạy

Một ứng dụng có thể không liên kết trực tiếp với plugin. Khi người dùng bật một tính năng, ứng dụng gọi `dlopen()` để nạp module, rồi dùng `dlsym()` tìm hàm entry point. Cách này phù hợp với kiến trúc plugin nhưng cần hợp đồng ABI ổn định, kiểm tra symbol, quản lý vòng đời module và xử lý lỗi nạp.

## 10. Bảo mật và độ tin cậy của thư viện

Thư viện được nạp vào tiến trình thường chạy với quyền của tiến trình đó. Nếu loader tìm nhầm thư viện hoặc ứng dụng nạp plugin không đáng tin cậy, mã độc có thể chạy trong ngữ cảnh của ứng dụng.

Các nguyên tắc quan trọng:

- Dùng đường dẫn và search path đáng tin cậy; tránh thư mục do người dùng không tin cậy kiểm soát trong đường tìm thư viện của ứng dụng đặc quyền.
- Giữ thư viện được cập nhật và theo dõi lỗ hổng của các phụ thuộc.
- Kiểm tra chữ ký, nguồn gốc gói và tính toàn vẹn artifact khi triển khai.
- Giới hạn quyền của tiến trình; không chạy ứng dụng với quyền cao nếu không cần.
- Tránh nạp plugin tùy tiện từ thư mục hoặc nguồn không xác thực.
- Kiểm kê phụ thuộc để biết thư viện nào được đóng tĩnh và thư viện nào được nạp động.

Liên kết tĩnh có thể làm việc cập nhật bản vá khó hơn vì mỗi executable chứa bản mã riêng. Liên kết động giúp cập nhật thư viện tập trung hơn nhưng tạo rủi ro nếu bản thư viện thay đổi không tương thích hoặc bị thay thế trái phép. Cả hai cách đều cần quy trình quản lý phiên bản, build và triển khai.

## 11. Khi nào nên chọn liên kết tĩnh hay liên kết động?

Không có lựa chọn duy nhất phù hợp cho mọi ứng dụng. Có thể cân nhắc theo mục tiêu:

| Nhu cầu | Hướng lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Công cụ cần triển khai trên môi trường tối giản | Tĩnh hoặc gói thư viện theo ứng dụng | Giảm phụ thuộc thư viện có sẵn trên máy |
| Nhiều ứng dụng dùng chung thư viện lớn | Động | Có thể chia sẻ trang mã và cập nhật thư viện tập trung |
| Plugin cần nạp theo tính năng | Dynamic loading | Chỉ nạp module khi cần |
| Muốn đóng băng phiên bản thư viện theo từng bản phát hành | Tĩnh hoặc bundle dependency | Giảm thay đổi thư viện ngoài ý muốn |
| Thư viện nền tảng cần cập nhật bản vá cho nhiều ứng dụng | Động với chính sách ABI ổn định | Có thể cập nhật thư viện mà không build lại từng ứng dụng |
| Môi trường container cần artifact dễ tái lập | Tĩnh hoặc bundle shared libraries | Kiểm soát phụ thuộc trong image và build |

Một số dự án dùng cách kết hợp: liên kết tĩnh các thư viện nhỏ hoặc cần kiểm soát chặt, liên kết động với thư viện hệ thống, hoặc đóng gói shared libraries riêng trong thư mục ứng dụng. Cần đánh giá kích thước artifact, bộ nhớ, tốc độ khởi động, khả năng cập nhật, giấy phép và bề mặt tấn công.

## 12. Những nhầm lẫn thường gặp

**“Liên kết tĩnh nghĩa là chương trình không phụ thuộc gì bên ngoài.”** Không. Nó chỉ đóng mã thư viện được liên kết tĩnh; chương trình vẫn phụ thuộc kernel, dữ liệu, thiết bị, cấu hình hoặc các thư viện động khác nếu có.

**“Liên kết động luôn tiết kiệm RAM.”** Có thể tiết kiệm khi nhiều tiến trình chia sẻ trang mã, nhưng dữ liệu, relocation, mapping và workload vẫn tiêu tốn bộ nhớ. Cần đo thực tế.

**“Shared library luôn được chia sẻ toàn bộ giữa các tiến trình.”** Các trang mã chỉ đọc có thể chia sẻ; dữ liệu ghi được thường có trạng thái riêng hoặc dùng copy-on-write.

**“Build thành công nghĩa là chạy được.”** Linker có thể tìm được thư viện trong môi trường build nhưng loader trên máy đích không tìm thấy hoặc tìm sai phiên bản.

**“API tương thích thì ABI chắc chắn tương thích.”** Không. Layout cấu trúc, calling convention, symbol hoặc kiểu dữ liệu ở mức nhị phân có thể thay đổi dù mã nguồn trông tương tự.

**“Chỉ cần tăng số phiên bản thư viện là tránh được xung đột.”** Phiên bản chỉ hữu ích khi có chính sách tương thích và cách loader phân biệt đúng ABI. Tên phiên bản không tự bảo đảm hành vi tương thích.

**“Thư viện động chỉ được nạp lúc chương trình gọi hàm lần đầu.”** Nhiều phụ thuộc được nạp khi khởi động; lazy binding chỉ trì hoãn một số bước giải quyết symbol. Runtime loading như dlopen là cơ chế chủ động khác.

## 13. Kết nối với nền tảng hệ thống máy tính

Liên kết và thư viện là cầu nối giữa mã nguồn, mã máy và môi trường thực thi:

- **Biên dịch:** compiler tạo object file chứa mã, dữ liệu, symbol và relocation.
- **ISA và hệ điều hành:** executable phải phù hợp kiến trúc CPU, ABI và định dạng mà hệ điều hành hỗ trợ.
- **Bộ nhớ:** loader ánh xạ segment và shared library vào không gian địa chỉ; các trang mã có thể được chia sẻ giữa tiến trình.
- **Tiến trình:** mỗi tiến trình có không gian địa chỉ riêng dù dùng chung mã thư viện.
- **Lưu trữ và triển khai:** thư viện tĩnh nằm trong artifact; thư viện động cần được đóng gói hoặc cài đặt ở nơi loader tìm thấy.
- **Bảo mật:** nguồn gốc, đường tìm thư viện, cập nhật phụ thuộc và quyền nạp plugin ảnh hưởng bề mặt tấn công.
- **Ảo hóa và container:** môi trường đóng gói cần chứa đúng shared library và ABI mà executable yêu cầu.

Khi chương trình báo lỗi thiếu symbol hoặc không tìm thấy thư viện, hãy xác định lỗi xảy ra ở build time hay runtime; kiểm tra kiến trúc binary, symbol, ABI, phiên bản và search path. Hiểu sự khác nhau giữa liên kết tĩnh, liên kết động và thư viện dùng chung giúp giải thích vì sao một executable có thể build thành công ở máy phát triển nhưng thất bại khi triển khai sang máy khác.

