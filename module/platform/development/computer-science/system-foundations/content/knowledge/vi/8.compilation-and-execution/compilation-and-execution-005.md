# Bộ nạp chương trình, thư viện động và thời điểm phân giải phụ thuộc

## Vì sao chương trình cần bộ nạp và thư viện?

Một tệp thực thi đã được biên dịch vẫn chưa chắc có thể chạy ngay. Khi người dùng yêu cầu hệ điều hành chạy chương trình, hệ thống cần đọc định dạng tệp, tạo không gian địa chỉ, ánh xạ mã và dữ liệu vào bộ nhớ, chuẩn bị stack, thiết lập các tham số khởi động và kết nối chương trình với những thư viện mà nó phụ thuộc.

Một chương trình có thể dùng mã từ thư viện chuẩn, thư viện đồ họa, thư viện mạng hoặc các thành phần do ứng dụng cung cấp. Nếu mã thư viện được liên kết tĩnh, phần mã cần thiết thường được đưa vào tệp thực thi lúc liên kết. Nếu dùng thư viện động, chương trình giữ các tham chiếu đến thư viện và hệ thống phải tìm, nạp, ánh xạ cũng như phân giải các tham chiếu đó vào lúc chương trình được nạp hoặc trong khi chạy.

**Bộ nạp chương trình (loader)** là thành phần của hệ thống chịu trách nhiệm đưa chương trình vào trạng thái có thể thực thi. Với chương trình liên kết động, **bộ liên kết động (dynamic linker)** còn tìm thư viện phụ thuộc, xử lý các relocation và liên kết các tham chiếu symbol. Trên một số hệ điều hành, phần việc này do thành phần user-space thực hiện sau khi kernel khởi tạo tiến trình; trên nền tảng khác, cách phân chia có thể khác.

Chủ đề này giúp phân biệt ba giai đoạn thường bị nhầm lẫn:

- **Compile time:** trình biên dịch chuyển mã nguồn thành mã máy hoặc mã đối tượng.
- **Link time:** linker kết hợp các object file, thư viện và thông tin symbol để tạo executable hoặc shared library.
- **Load time và run time:** loader/dynamic linker ánh xạ chương trình và thư viện vào không gian địa chỉ, giải quyết các phụ thuộc còn lại; một số thư viện có thể được nạp muộn khi ứng dụng yêu cầu.

Trong module COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS, chủ đề kết nối trình biên dịch, định dạng tệp thực thi, bộ nhớ ảo, tiến trình và hệ điều hành. Việc nạp chương trình sử dụng cơ chế ánh xạ trang và quyền bộ nhớ; việc liên kết động phụ thuộc vào đường dẫn thư viện, ABI và cơ chế phân giải symbol; còn cách quản lý thư viện ảnh hưởng tính di động, hiệu năng, khả năng cập nhật và bảo mật.

## Phân biệt compiler, linker và loader

Ba thành phần tham gia vào các giai đoạn khác nhau:

| Thành phần | Thời điểm chính | Công việc |
|---|---|---|
| Compiler | Compile time | Phân tích mã nguồn, kiểm tra kiểu, tối ưu và tạo mã đối tượng |
| Static linker | Link time | Kết hợp object file, thư viện tĩnh, giải quyết symbol và tạo executable/shared object |
| Program loader | Khi khởi chạy | Tạo tiến trình, ánh xạ các segment và chuẩn bị ngữ cảnh thực thi |
| Dynamic linker/loader | Load time hoặc run time | Nạp shared library, xử lý relocation và phân giải symbol động |

Ví dụ, mã nguồn C gọi hàm printf. Compiler tạo lời gọi và thông tin tham chiếu đến symbol printf trong object file. Linker quyết định cách tham chiếu đó được giải quyết: có thể lấy mã từ thư viện tĩnh hoặc ghi nhận phụ thuộc vào thư viện C động. Khi chạy, loader và dynamic linker bảo đảm mã thực thi có thể gọi đúng địa chỉ của printf.

Compiler không tự nạp chương trình vào RAM. Linker không quản lý tiến trình đang chạy. Loader cũng không biên dịch lại mã nguồn. Mỗi thành phần giải quyết một phần riêng của chuỗi thực thi.

## Tệp thực thi, object file và shared library

### Object file

Sau khi biên dịch, compiler thường tạo tệp object chứa mã máy, dữ liệu, bảng symbol, thông tin relocation và metadata. Object file có thể chứa tham chiếu chưa được giải quyết vì định nghĩa symbol nằm trong object file hoặc thư viện khác.

Trên Linux và nhiều hệ Unix-like, định dạng phổ biến là **ELF (Executable and Linkable Format)**. ELF có thể mô tả object file có thể liên kết, executable, shared object và core dump.

Trên Windows, định dạng thực thi phổ biến là **PE/COFF (Portable Executable / Common Object File Format)**. macOS dùng **Mach-O**. Các định dạng khác nhau về cấu trúc header, bảng symbol, relocation và cơ chế nạp, nhưng cùng cần mô tả mã, dữ liệu và phụ thuộc.

### Static library và shared library

| Loại | Linux/Unix-like | Windows | Đặc điểm |
|---|---|---|---|
| Thư viện tĩnh | Thường là .a | .lib dạng static library | Mã object được linker lấy vào executable |
| Thư viện động | Thường là .so | .dll | Được loader ánh xạ vào tiến trình khi cần |
| Import library | Có thể không cần tách riêng | .lib dạng import library | Hỗ trợ linker ghi nhận tham chiếu đến DLL |

Tên phần mở rộng không đủ để kết luận một tệp .lib trên Windows là thư viện tĩnh hay import library; cần xem nội dung và cách build.

### Liên kết tĩnh (static linking)

Với static linking, linker lấy các object cần thiết từ thư viện tĩnh và đưa chúng vào executable. Chương trình không cần nạp chính thư viện tĩnh đó khi chạy.

Ưu điểm:

- giảm phụ thuộc vào việc tìm đúng phiên bản shared library trên máy đích;
- triển khai thuận tiện hơn trong một số môi trường;
- có thể tối ưu liên mô-đun tốt hơn khi linker có đủ thông tin và được cấu hình phù hợp.

Hạn chế:

- executable thường lớn hơn;
- nếu thư viện có bản vá bảo mật, từng executable đã liên kết tĩnh có thể cần được build và triển khai lại;
- vẫn có thể còn phụ thuộc động khác, chẳng hạn dynamic loader hoặc thư viện hệ thống tùy cách build;
- có thể làm tăng số bản sao mã thư viện trong bộ nhớ nếu nhiều chương trình cùng dùng.

Static linking không đồng nghĩa toàn bộ chương trình luôn độc lập với hệ điều hành. Một executable có thể liên kết tĩnh một thư viện ứng dụng nhưng vẫn cần runtime hoặc system call theo nền tảng.

### Liên kết động (dynamic linking)

Với dynamic linking, executable giữ thông tin phụ thuộc và các tham chiếu đến symbol trong shared library. Khi chạy, dynamic linker tìm thư viện, ánh xạ nó vào không gian địa chỉ và xử lý các relocation cần thiết.

Ưu điểm:

- nhiều tiến trình có thể chia sẻ các trang mã chỉ đọc của cùng một thư viện trong RAM;
- cập nhật thư viện dùng chung có thể sửa lỗi cho nhiều ứng dụng mà không phải liên kết lại từng ứng dụng, nếu vẫn tương thích ABI;
- executable thường nhỏ hơn;
- thư viện có thể được thay thế hoặc nạp theo nhu cầu.

Một tiến trình đang chạy thường tiếp tục dùng các trang thư viện đã được ánh xạ từ trước. Sau khi cập nhật file thư viện trên đĩa, các tiến trình mới thường nhận phiên bản mới; tiến trình cũ thường cần được khởi động lại để nạp bản cập nhật.

Hạn chế:

- chương trình phụ thuộc vào thư viện có sẵn và tương thích trên máy đích;
- việc tìm thư viện và phân giải symbol có thể làm tăng thời gian khởi động hoặc lần gọi đầu;
- xung đột phiên bản và sai ABI có thể khiến chương trình không chạy;
- đường dẫn tìm thư viện sai hoặc không an toàn có thể tạo rủi ro bảo mật.

Dynamic linking giúp tái sử dụng mã, nhưng yêu cầu quản lý phiên bản và môi trường triển khai chặt chẽ.

## Thời điểm phân giải phụ thuộc

Một câu hỏi quan trọng là: **khi nào hệ thống biết symbol hoặc thư viện nào sẽ được dùng?** Có nhiều thời điểm khác nhau.

| Thời điểm | Công việc được giải quyết | Ví dụ |
|---|---|---|
| Compile time | Kiểm tra khai báo, kiểu và tạo tham chiếu trong object file | Compiler biết printf được khai báo trong header |
| Link time | Kết hợp object, tìm thư viện và ghi nhận phụ thuộc | Linker ghi DT_NEEDED cho shared object |
| Load time | Tìm và nạp thư viện cần thiết, xử lý relocation khởi động | Dynamic linker nạp libc trước khi main chạy |
| First-call / lazy binding | Phân giải địa chỉ hàm khi hàm được gọi lần đầu | PLT/GOT chuyển lời gọi qua resolver |
| Run time explicit loading | Nạp thư viện hoặc plugin theo yêu cầu ứng dụng | dlopen() hoặc LoadLibrary() |

Các thời điểm này có thể được thay đổi bằng tùy chọn linker, cấu hình loader và API của ứng dụng. Không phải mọi symbol đều được phân giải lazy; nhiều relocation dữ liệu và relocation cần thiết cho khởi động phải được xử lý trước khi chương trình chạy bình thường.

## Quá trình nạp một ELF executable trên Linux

### Vai trò của kernel và dynamic linker

Trên Linux, khi một tiến trình gọi execve(), kernel đọc executable và xác định định dạng. Với ELF executable động, ELF header có thể chứa một segment đặc biệt tên **PT_INTERP**. Segment này chỉ ra đường dẫn đến dynamic linker, ví dụ một đường dẫn ld-linux phù hợp với kiến trúc và hệ thống.

Một trình tự khái quát:

1. Tiến trình gọi execve() với đường dẫn executable và môi trường.
2. Kernel kiểm tra executable, tạo không gian địa chỉ mới và ánh xạ các segment PT_LOAD của chương trình.
3. Nếu executable có PT_INTERP, kernel ánh xạ dynamic linker được chỉ định và chuyển quyền điều khiển đến entry point của linker.
4. Dynamic linker đọc metadata động như DT_NEEDED, tìm và ánh xạ các shared library phụ thuộc.
5. Dynamic linker xử lý relocation và thiết lập các cấu trúc như GOT/PLT cần thiết.
6. Các hàm khởi tạo thư viện và chương trình được chạy theo quy tắc ABI/runtime.
7. Quyền điều khiển cuối cùng đến startup code của executable, rồi startup code gọi main().

~~~mermaid
sequenceDiagram
    participant App as Tiến trình gọi execve
    participant K as Linux kernel
    participant L as Dynamic linker
    participant Lib as Shared libraries
    participant Main as Startup code / main
    App->>K: execve(executable)
    K->>K: Tạo address space, ánh xạ PT_LOAD
    K->>L: Chuyển điều khiển qua PT_INTERP
    L->>Lib: Tìm và ánh xạ DT_NEEDED
    Lib-->>L: Các shared object sẵn sàng
    L->>L: Relocation và symbol binding
    L->>Main: Chạy initialization rồi chuyển đến entry
    Main->>Main: Startup runtime gọi main()
~~~

Đây là mô hình khái quát. Chi tiết thứ tự initialization, TLS, relocation và startup phụ thuộc ABI, linker, libc và loại executable. Với executable liên kết tĩnh, thông thường không có dynamic linker được chỉ ra qua PT_INTERP; runtime khởi tạo theo cách khác.

### ELF segments và memory mapping

ELF có hai góc nhìn chính:

- **Sections:** hữu ích cho linker và công cụ phân tích, ví dụ .text, .data, .bss, .dynsym, .dynstr, .rela.dyn, .rela.plt.
- **Segments:** hướng đến loader, mô tả vùng cần ánh xạ vào bộ nhớ, ví dụ PT_LOAD, PT_INTERP, PT_DYNAMIC, PT_TLS và PT_GNU_STACK.

Loader chủ yếu dựa vào program headers để biết vùng nào cần ánh xạ, quyền truy cập ra sao và interpreter nào cần chạy. Không phải mọi section đều được nạp thành một vùng riêng; nhiều section cùng nằm trong một segment.

Một số vùng thường gặp:

| Vùng | Nội dung | Quyền thường gặp |
|---|---|---|
| .text | Lệnh máy | Đọc và thực thi |
| .rodata | Hằng số chỉ đọc | Đọc |
| .data | Biến toàn cục đã khởi tạo | Đọc/ghi |
| .bss | Biến toàn cục zero-initialized | Đọc/ghi, thường được zero khi nạp |
| .dynamic | Metadata cho dynamic linker | Được dùng để tìm dependency và thông tin liên kết |
| .dynsym / .dynstr | Symbol động và tên symbol | Dữ liệu phục vụ phân giải symbol |
| .got / .plt | Bảng địa chỉ và stub gọi hàm | Hỗ trợ dynamic linking |

Kernel thường ánh xạ segment theo trang và dùng demand paging. Vì vậy, “nạp chương trình” không nhất thiết có nghĩa đọc toàn bộ nội dung executable và thư viện vào RAM ngay lập tức. Một trang có thể chỉ được đọc từ file khi tiến trình truy cập lần đầu.

### Stack ban đầu và auxiliary vector

Khi tạo tiến trình mới, kernel chuẩn bị stack ban đầu cho chương trình. Trên Linux, vùng này chứa các đối số argc/argv, các biến môi trường envp và một cấu trúc gọi là **auxiliary vector (auxv)**. Auxv truyền thông tin cho startup code và dynamic linker, chẳng hạn kích thước trang, địa chỉ program headers, entry point của executable, địa chỉ nạp interpreter và một số dữ liệu ngẫu nhiên phục vụ bảo mật.

Dynamic linker dùng thông tin khởi động này để xác định vị trí các segment đã được ánh xạ và hoàn tất quá trình nạp. Sau đó runtime của chương trình tiếp tục khởi tạo môi trường C/C++ và gọi main(). Chi tiết trường auxv và cách startup hoạt động phụ thuộc kiến trúc, ABI và runtime.

### ASLR và load bias

**Address Space Layout Randomization (ASLR)** thay đổi vị trí ánh xạ các vùng bộ nhớ giữa những lần chạy để làm khó việc dự đoán địa chỉ. Shared library và PIE executable thường có thể được ánh xạ tại địa chỉ thay đổi.

Vì địa chỉ thực tế có thể khác địa chỉ giả định khi liên kết, loader áp dụng **relocation** để điều chỉnh tham chiếu. Với shared object position-independent, nhiều tham chiếu được thiết kế để hoạt động tại địa chỉ nạp thay đổi mà không cần sửa mọi lệnh máy.

## Relocation và phân giải symbol

### Symbol là gì?

Symbol là tên được dùng để đại diện cho một hàm, biến hoặc đối tượng trong quá trình biên dịch và liên kết. Ví dụ, hàm calculate_total có thể được định nghĩa trong một object file và được gọi từ object file khác.

Bảng symbol lưu thông tin như tên, loại, phạm vi liên kết, section và giá trị hoặc chỉ số liên quan. Trong executable hoặc shared library, dynamic symbol table giữ những symbol cần thiết cho liên kết động.

Các loại liên kết thường gặp:

- **Local symbol:** chỉ có ý nghĩa trong object/module chứa nó.
- **Global symbol:** có thể được tham chiếu từ object/module khác.
- **Weak symbol:** có độ ưu tiên thấp hơn strong symbol trong một số quy tắc phân giải; cách xử lý chi tiết phụ thuộc định dạng và ABI.
- **Undefined symbol:** được tham chiếu nhưng định nghĩa nằm ở nơi khác và cần được linker hoặc loader tìm thấy.

### Relocation là gì?

Compiler thường chưa biết địa chỉ cuối cùng của mọi hàm và biến. Linker hoặc dynamic linker cần sửa các vị trí tham chiếu để chúng trỏ đến địa chỉ đúng. Thông tin mô tả nơi cần sửa và cách tính giá trị được gọi là **relocation entry**.

Ví dụ, một object file có lệnh gọi hàm external_func nhưng chưa biết hàm sẽ nằm ở đâu. Relocation record chỉ ra vị trí cần cập nhật và loại phép tính địa chỉ. Static linker có thể giải quyết lúc link time; dynamic linker xử lý các relocation còn lại khi nạp shared object.

Trong ELF, relocation có thể chứa offset, loại relocation, symbol index và addend. Các loại relocation khác nhau theo kiến trúc, ví dụ x86-64 có R_X86_64_RELATIVE, R_X86_64_GLOB_DAT, R_X86_64_JUMP_SLOT và nhiều loại khác.

### Symbol lookup

Khi cần giải quyết một tham chiếu động, loader tìm symbol trong các shared object thuộc lookup scope. Phạm vi tìm kiếm và thứ tự ưu tiên phụ thuộc ELF ABI, thứ tự dependency, visibility, symbol versioning và cấu hình loader.

Nếu không tìm thấy symbol cần thiết, loader có thể dừng khởi chạy với lỗi undefined symbol hoặc phát sinh lỗi khi lazy binding được thực hiện ở lần gọi đầu. Nếu có nhiều thư viện cùng định nghĩa symbol, quy tắc lookup và symbol interposition có thể quyết định định nghĩa nào được dùng.

Visibility có thể giới hạn symbol được nhìn thấy từ bên ngoài:

- **default visibility:** symbol có thể tham gia phân giải động theo quy tắc thông thường.
- **hidden visibility:** symbol không được xuất ra để các object khác phân giải như symbol công khai.

Giới hạn symbol công khai giúp giảm xung đột tên và có thể hỗ trợ tối ưu hóa.

## Eager binding và lazy binding

### Eager binding — phân giải sớm

Với eager binding, các symbol cần liên kết động được phân giải trong quá trình nạp trước khi chương trình bắt đầu thực thi phần mã ứng dụng. Điều này giúp lỗi symbol thường xuất hiện sớm khi khởi động, thay vì chỉ xuất hiện khi một hàm hiếm khi dùng được gọi.

Trên ELF/glibc, có thể yêu cầu binding sớm bằng tùy chọn linker như -Wl,-z,now hoặc biến môi trường LD_BIND_NOW=1. Tùy chọn cụ thể và phạm vi áp dụng phụ thuộc toolchain/loader.

Ưu điểm:

- phát hiện một số lỗi thiếu symbol ngay lúc khởi động;
- tránh chi phí resolver ở lần gọi đầu tiên;
- có thể kết hợp với full RELRO để bảo vệ vùng GOT sau khi relocation hoàn tất.

Hạn chế là thời gian khởi động có thể tăng vì loader phải xử lý cả những hàm mà ứng dụng không bao giờ gọi.

### Lazy binding — phân giải khi gọi lần đầu

Lazy binding trì hoãn phân giải một số lời gọi hàm cho đến khi hàm được gọi lần đầu. Cách triển khai ELF phổ biến dùng **Procedure Linkage Table (PLT)** và **Global Offset Table (GOT)**.

Trình tự khái quát:

1. Lệnh gọi hàm đi qua một PLT entry.
2. Lần đầu, GOT slot chưa chứa địa chỉ hàm cuối cùng và dẫn đến resolver của dynamic linker.
3. Resolver tìm symbol, áp dụng quy tắc lookup và ghi địa chỉ đích vào GOT slot.
4. Lời gọi được chuyển đến hàm trong shared library.
5. Những lần gọi sau có thể nhảy trực tiếp qua địa chỉ đã được ghi trong GOT.

~~~mermaid
flowchart TD
    A["Ứng dụng gọi hàm foo"] --> B["PLT entry"]
    B --> C{"GOT slot đã được phân giải?"}
    C -->|"Chưa"| D["Dynamic linker resolver"]
    D --> E["Tìm symbol foo"]
    E --> F["Ghi địa chỉ foo vào GOT"]
    F --> G["Chuyển đến foo trong shared library"]
    C -->|"Rồi"| G
~~~

Lazy binding giảm công việc khởi động nếu nhiều hàm không bao giờ được gọi. Đổi lại, lần gọi đầu có thêm chi phí phân giải và lỗi symbol có thể chỉ xuất hiện tại thời điểm đó. Không phải mọi loại relocation đều hỗ trợ lazy binding; cơ chế phổ biến nhất áp dụng cho function call qua PLT.

### RELRO và bảo vệ GOT

**RELRO (Relocation Read-Only)** cho phép loader đánh dấu một số vùng chứa dữ liệu relocation thành chỉ đọc sau khi hoàn tất các bước cần thiết. Partial RELRO bảo vệ một phần cấu trúc relocation; full RELRO kết hợp RELRO với eager binding để GOT có thể được bảo vệ sau khi các symbol cần thiết đã được phân giải.

Với GNU linker, cấu hình thường gặp là:

~~~bash
gcc app.c -Wl,-z,relro,-z,now -o app
~~~

Full RELRO làm giảm khả năng kẻ tấn công ghi đè các địa chỉ trong GOT sau khi chương trình chạy. Đổi lại, eager binding có thể làm tăng thời gian khởi động. Hiệu quả thực tế phụ thuộc linker, loader và các tùy chọn build.

### So sánh

| Tiêu chí | Eager binding | Lazy binding |
|---|---|---|
| Thời điểm phân giải | Khi nạp trước khi vào mã ứng dụng | Khi symbol function được gọi lần đầu |
| Thời gian khởi động | Có thể dài hơn | Có thể ngắn hơn |
| Lần gọi đầu | Không phải trả chi phí resolver lazy | Có thể tốn thêm thời gian |
| Phát hiện lỗi thiếu symbol | Thường sớm hơn | Có thể muộn đến lần gọi |
| GOT sau khi phân giải | Có thể được bảo vệ sớm | Một số slot cần cập nhật trong lúc chạy |

## GOT, PLT và Position-Independent Code

### Global Offset Table

**GOT (Global Offset Table)** là bảng chứa địa chỉ hoặc giá trị cần thiết để mã position-independent truy cập dữ liệu và hàm ở địa chỉ có thể thay đổi. Thay vì mã máy nhúng địa chỉ tuyệt đối cố định, lệnh có thể đọc địa chỉ từ GOT.

### Procedure Linkage Table

**PLT (Procedure Linkage Table)** chứa các stub phục vụ lời gọi hàm trong shared library. Với lazy binding, PLT entry đầu tiên chuyển qua resolver; sau khi GOT slot được cập nhật, những lần gọi sau đi đến hàm đã phân giải.

Không phải mọi kiến trúc hoặc toolchain đều tạo PLT/GOT giống hệt nhau. Đây là mô hình phổ biến trong ELF trên Linux.

### Position-independent code

**Position-Independent Code (PIC)** là mã có thể chạy đúng khi được ánh xạ tại các địa chỉ khác nhau. Shared library thường được biên dịch với -fPIC để có thể dùng chung giữa nhiều tiến trình và hỗ trợ ASLR.

Executable PIE (Position-Independent Executable) cũng có thể được ánh xạ tại địa chỉ ngẫu nhiên. Compiler/linker thường hỗ trợ bằng các tùy chọn như -fPIE và -pie.

PIC/PIE không loại bỏ mọi relocation. Loader vẫn có thể cần xử lý một số relocation dữ liệu hoặc symbol, nhưng thiết kế mã giúp giảm nhu cầu sửa mã lệnh và cho phép chia sẻ các trang mã chỉ đọc.

## Đường dẫn tìm shared library trên Linux

### DT_NEEDED và SONAME

Khi liên kết động, executable thường ghi metadata về các thư viện cần thiết trong dynamic section. Với ELF, mỗi dependency trực tiếp thường được biểu diễn bằng mục **DT_NEEDED** chứa tên thư viện.

Shared library thường khai báo **SONAME (shared object name)** để biểu diễn tên ABI mà executable phụ thuộc. Ví dụ, một thư viện có thể có tệp thật libsample.so.1.4.2, SONAME là libsample.so.1, và các symlink phát triển như libsample.so trỏ đến bản phù hợp.

Một cấu trúc ví dụ:

~~~text
libsample.so       -> libsample.so.1
libsample.so.1     -> libsample.so.1.4.2
libsample.so.1.4.2
~~~

Executable liên kết với SONAME libsample.so.1 có thể tiếp tục chạy với bản cập nhật tương thích ABI trong cùng major version. Nếu nhà phát triển phá vỡ ABI, thư viện nên đổi SONAME để ứng dụng cũ không vô tình nạp một phiên bản không tương thích.

### Search path trên glibc/Linux

Khi một dependency không chứa dấu gạch chéo trong tên, glibc dynamic linker tìm thư viện theo các nguồn cấu hình. Trình tự chi tiết có thể phụ thuộc tag ELF, secure-execution mode, cache và cấu hình hệ thống. Một quy tắc khái quát phổ biến là:

1. DT_RPATH của executable/dependency nếu không có DT_RUNPATH tương ứng;
2. biến môi trường LD_LIBRARY_PATH, trừ các trường hợp secure-execution loại bỏ nó;
3. DT_RUNPATH của object chứa dependency trực tiếp;
4. cache do ldconfig tạo, thường là /etc/ld.so.cache;
5. các thư mục mặc định theo kiến trúc và cấu hình hệ thống.

Đây là mô tả cho glibc/Linux phổ biến; các loader khác có thể có thứ tự và quy tắc khác. DT_RPATH có hành vi kế thừa qua cây dependency khác DT_RUNPATH; RUNPATH thường chỉ áp dụng cho dependency trực tiếp của object khai báo nó.

Nếu tên dependency chứa dấu /, loader có thể xem đó là đường dẫn trực tiếp thay vì tìm theo danh sách thư mục.

### LD_LIBRARY_PATH

LD_LIBRARY_PATH cho phép thêm thư mục tìm thư viện khi chạy. Ví dụ:

~~~bash
LD_LIBRARY_PATH=/opt/myapp/lib ./myapp
~~~

Cách này hữu ích khi thử nghiệm hoặc triển khai ứng dụng tự chứa trong một thư mục riêng. Tuy nhiên, nếu thư mục trong biến môi trường có thể bị người không tin cậy ghi, kẻ tấn công có thể đặt shared library giả để được nạp thay cho thư viện mong muốn.

Trong secure-execution mode, chẳng hạn một số trường hợp executable có set-user-ID hoặc file capabilities, glibc bỏ qua hoặc lọc nhiều biến môi trường loader nhạy cảm. Không nên dựa vào biến môi trường để cấu hình thư viện cho chương trình đặc quyền.

### RPATH, RUNPATH và $ORIGIN

Linker có thể nhúng đường dẫn tìm thư viện vào executable hoặc shared library. $ORIGIN thường được mở rộng thành thư mục chứa ELF object đang được xét, cho phép xây dựng ứng dụng có cấu trúc thư mục tương đối:

~~~text
myapp/
  bin/myapp
  lib/libsample.so.1
~~~

Có thể liên kết với RUNPATH tương đối bằng tùy chọn tương tự:

~~~bash
gcc app.c -L./lib -lsample -Wl,-rpath,'$ORIGIN/../lib' -o myapp
~~~

Lệnh trên là ví dụ cho GCC và ELF linker phổ biến. Dấu nháy đơn giúp shell không mở rộng $ORIGIN; dynamic linker mới xử lý token này. Cần kiểm tra kết quả bằng readelf vì toolchain có thể tạo DT_RUNPATH hoặc DT_RPATH tùy linker và tùy chọn.

Không nên nhúng đường dẫn đến thư mục có thể bị người dùng không tin cậy ghi. Một RUNPATH trỏ vào thư mục dùng chung có quyền ghi rộng có thể tạo nguy cơ library hijacking.

### ldconfig và cache thư viện

Trên nhiều hệ Linux dùng glibc, ldconfig quét các thư mục thư viện được cấu hình, cập nhật symlink phù hợp và xây dựng cache /etc/ld.so.cache. Khi cài thư viện hệ thống, package manager thường tích hợp bước này.

Người quản trị có thể khai báo thư mục thư viện bổ sung trong cấu hình hệ thống theo quy định của bản phân phối rồi chạy ldconfig. Không nên tùy tiện sửa cache hoặc symlink thủ công nếu package manager đang quản lý thư viện đó.

## ABI, phiên bản thư viện và tương thích

### API và ABI

**API (Application Programming Interface)** mô tả giao diện ở mức mã nguồn: tên hàm, tham số, kiểu dữ liệu và hợp đồng sử dụng.

**ABI (Application Binary Interface)** mô tả quy ước ở mức nhị phân, chẳng hạn:

- cách truyền tham số qua thanh ghi hoặc stack;
- cách trả kết quả;
- quy tắc đặt tên symbol (name mangling);
- bố cục struct/class và alignment;
- quy ước gọi hàm;
- định dạng object, relocation và symbol;
- quy tắc xử lý exception, TLS và runtime.

Hai phiên bản thư viện có API giống nhau vẫn có thể không tương thích ABI nếu thay đổi bố cục dữ liệu, calling convention hoặc quy tắc symbol. Ngược lại, thư viện có thể thay đổi phần cài đặt nội bộ mà vẫn giữ ABI tương thích.

### SONAME và symbol versioning

SONAME giúp executable ghi nhận ABI family mà nó cần. Symbol versioning cho phép một shared library cung cấp nhiều phiên bản của cùng một symbol hoặc đánh dấu phiên bản ABI mà executable yêu cầu.

Ví dụ, thư viện C++ có thể xuất hiện lỗi kiểu GLIBCXX_3.4.xx not found khi chương trình yêu cầu phiên bản symbol mà libstdc++ hiện có không cung cấp. Lỗi này không nhất thiết là thiếu toàn bộ thư viện; có thể thư viện tìm thấy nhưng phiên bản symbol không phù hợp.

Không nên chỉ tạo symlink giả để ép tên thư viện mới thành tên cũ. Symlink không làm cho ABI không tương thích trở nên tương thích. Cách xử lý đúng là cài phiên bản thư viện phù hợp, rebuild ứng dụng với ABI mục tiêu hoặc đóng gói đúng runtime dependency.

### Dependency graph và transitive dependency

Một executable có thể phụ thuộc trực tiếp vào libA, còn libA lại phụ thuộc libB và libC. Đây là dependency graph. Loader phải tìm và nạp các dependency cần thiết theo quy tắc của nền tảng, bao gồm cả phụ thuộc bắc cầu.

Một chương trình có thể tìm thấy libA nhưng vẫn thất bại vì libB thiếu hoặc symbol cần từ libC không có. Vì vậy, kiểm tra chỉ danh sách thư viện trực tiếp chưa đủ; cần xem toàn bộ cây dependency và phiên bản symbol.

## Nạp thư viện trong lúc chạy: dlopen và dlsym

### Vì sao cần nạp muộn?

Một số ứng dụng không muốn nạp mọi module ngay khi khởi động. Ví dụ:

- trình chỉnh sửa chỉ nạp plugin khi người dùng bật plugin;
- ứng dụng media chỉ nạp codec khi gặp định dạng tương ứng;
- chương trình có backend cơ sở dữ liệu tùy cấu hình;
- ứng dụng hỗ trợ driver hoặc extension do bên thứ ba cung cấp.

Trên Linux/POSIX, API thường dùng là dlopen(), dlsym() và dlclose() từ thư viện dynamic loading.

### Ví dụ dlopen/dlsym

~~~c
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>

typedef int (*compute_fn)(int, int);

int main(void) {
    void *handle = dlopen("./plugins/libcompute.so", RTLD_NOW);
    if (handle == NULL) {
        fprintf(stderr, "dlopen: %s\n", dlerror());
        return 1;
    }

    dlerror();
    compute_fn compute = (compute_fn)dlsym(handle, "compute");
    const char *error = dlerror();

    if (error != NULL) {
        fprintf(stderr, "dlsym: %s\n", error);
        dlclose(handle);
        return 1;
    }

    printf("result = %d\n", compute(7, 5));
    dlclose(handle);
    return 0;
}
~~~

Có thể build chương trình với:

~~~bash
gcc main.c -o app -ldl
~~~

Ví dụ giả định plugin export symbol compute với ABI tương thích chữ ký hàm đã khai báo. Trong C, chuyển đổi từ void * trả về bởi dlsym sang function pointer là cách dùng được hỗ trợ theo quy ước POSIX, dù quy tắc ngôn ngữ C thuần có những khác biệt giữa nền tảng.

dlopen() trả về handle hoặc NULL. dlsym() tra symbol trong phạm vi handle và các dependency liên quan. dlerror() cung cấp thông tin lỗi; nên xóa lỗi cũ trước khi gọi dlsym và kiểm tra lỗi sau đó, vì một symbol hợp lệ về mặt ABI có thể có giá trị địa chỉ NULL trong các trường hợp đặc biệt.

### RTLD_LAZY và RTLD_NOW

- RTLD_LAZY: trì hoãn một số phân giải function symbol đến lần gọi đầu tiên, nếu loader hỗ trợ.
- RTLD_NOW: yêu cầu phân giải các symbol cần thiết trước khi dlopen() trả về thành công.

RTLD_LOCAL thường giữ symbol của object mới nạp trong phạm vi cục bộ; RTLD_GLOBAL cho phép symbol của object đó tham gia phân giải cho các object được nạp sau trong phạm vi phù hợp. Các cờ và hành vi chi tiết tùy nền tảng.

### dlclose và vòng đời module

dlclose() giảm tham chiếu đến handle. Khi số tham chiếu phù hợp về 0, loader có thể tháo shared object khỏi tiến trình và chạy hàm kết thúc theo quy tắc nền tảng. Tuy nhiên, không nên giả định mọi object lập tức được unmap; dependency, handle khác, TLS, callback hoặc runtime có thể còn tham chiếu.

Nếu ứng dụng giữ function pointer, callback hoặc đối tượng có code nằm trong plugin sau khi dlclose(), lời gọi sau đó có thể nhảy vào vùng mã đã bị tháo. Vì vậy, cần hủy callback, giải phóng đối tượng và bảo đảm không còn luồng đang thực thi trong plugin trước khi đóng module.

## Thư viện động trên Windows

Windows dùng định dạng PE và cơ chế DLL. Executable có thể khai báo dependency trong import table. Khi khởi chạy, Windows loader tìm DLL, ánh xạ image vào tiến trình, xử lý import và relocation cần thiết, rồi thực hiện các bước initialization theo quy tắc nền tảng.

Một số khái niệm tương ứng:

| ELF/Linux | Windows PE |
|---|---|
| Shared object .so | Dynamic-link library .dll |
| Dynamic linker/loader | Windows loader |
| DT_NEEDED | Import table / dependency metadata |
| GOT/PLT | Import Address Table (IAT) và cơ chế thunk |
| dlopen() | LoadLibrary() |
| dlsym() | GetProcAddress() |
| dlclose() | FreeLibrary() |
| RPATH/RUNPATH và LD_LIBRARY_PATH | DLL search path và các cơ chế cấu hình tìm DLL |

Windows có thể nạp DLL khi khởi động nếu executable import trực tiếp, hoặc nạp muộn bằng LoadLibrary(). GetProcAddress() lấy địa chỉ export theo tên hoặc ordinal. FreeLibrary() giảm reference count của module.

### DLL search order

Windows tìm DLL theo quy tắc phụ thuộc phiên bản, cấu hình Safe DLL Search Mode, Known DLLs, package, application directory, system directories, PATH và các API lựa chọn đường dẫn. Không nên ghi nhớ một danh sách đơn giản như thể mọi phiên bản Windows đều có thứ tự giống hệt nhau.

Để giảm rủi ro DLL search-order hijacking:

- ưu tiên nạp DLL bằng đường dẫn tuyệt đối khi ứng dụng biết vị trí tin cậy;
- dùng SetDefaultDllDirectories và AddDllDirectory khi phù hợp;
- tránh thư mục có quyền ghi cho người dùng không tin cậy trong search path;
- không đặt DLL nhạy cảm trong thư mục làm việc hiện tại nếu thư mục đó có thể bị thay đổi;
- kiểm tra chữ ký và nguồn gốc binary theo chính sách triển khai.

Delay loading cho phép trì hoãn việc nạp một số DLL đến khi hàm import tương ứng được gọi lần đầu. Cơ chế này tương tự ý tưởng lazy loading, nhưng chi tiết triển khai của PE khác PLT/GOT trên ELF.

## Các lỗi thường gặp khi nạp và liên kết thư viện

| Thông báo hoặc hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| cannot open shared object file | Loader không tìm thấy shared library | Kiểm tra DT_NEEDED, search path, cache và kiến trúc |
| undefined symbol | Thiếu symbol hoặc lookup scope không có định nghĩa tương thích | Kiểm tra symbol table, dependency và visibility |
| version X not found | Thư viện tìm thấy nhưng thiếu symbol version được yêu cầu | Kiểm tra symbol version và phiên bản package |
| wrong ELF class | Trộn binary 32-bit và 64-bit không tương thích | Kiểm tra ELF class và kiến trúc |
| Exec format error | Định dạng hoặc kiến trúc executable không được hỗ trợ | Kiểm tra file format, architecture và quyền thực thi |
| DLL not found | Windows loader không tìm thấy DLL | Kiểm tra dependency và DLL search path |
| Entry point not found | DLL không export symbol mà ứng dụng yêu cầu | Kiểm tra export table và phiên bản DLL |
| Chương trình chạy trên máy build nhưng lỗi trên máy khác | Môi trường thư viện hoặc ABI khác nhau | Kiểm tra runtime dependency và đóng gói |

Một lỗi loader có thể xảy ra trước khi main() chạy. Vì vậy, log của ứng dụng có thể chưa được khởi tạo; thông báo lỗi có thể đến trực tiếp từ dynamic linker hoặc hệ điều hành.

## Công cụ kiểm tra dependency trên Linux

### readelf

readelf đọc cấu trúc ELF mà không cần thực thi chương trình:

~~~bash
# Xem program headers, gồm PT_INTERP và PT_LOAD
readelf -l ./myapp

# Xem dynamic section, gồm NEEDED, RPATH và RUNPATH
readelf -d ./myapp

# Xem symbol động
readelf --dyn-syms ./myapp

# Xem relocation
readelf -r ./myapp
~~~

Các lệnh này hữu ích khi muốn xác định executable cần interpreter nào, thư viện nào và symbol/relocation nào được ghi nhận.

### objdump

objdump cũng có thể hiển thị metadata và bảng symbol:

~~~bash
objdump -p ./myapp
objdump -T ./myapp
~~~

### ldd và cảnh báo với binary không tin cậy

ldd ./myapp thường hiển thị shared library mà loader sẽ dùng trong môi trường hiện tại. Tuy nhiên, không nên dùng ldd một cách tùy tiện với executable không tin cậy: tùy cách triển khai và lịch sử nền tảng, việc kiểm tra có thể dẫn đến thực thi mã. Với binary lạ, ưu tiên readelf -d hoặc objdump -p để đọc dependency metadata mà không chạy chương trình.

### LD_DEBUG

Trên glibc, có thể bật log chẩn đoán của dynamic linker:

~~~bash
LD_DEBUG=libs,reloc,bindings ./myapp
~~~

Các nhóm log có thể cho biết loader tìm thư viện ở đâu, xử lý relocation và bind symbol thế nào. Nội dung rất chi tiết nên chỉ nên bật khi cần chẩn đoán và tránh để log nhạy cảm xuất hiện trong môi trường sản xuất.

## Bảo mật của dynamic loading

### Library hijacking

Nếu loader tìm thư viện trong thư mục mà người không tin cậy có thể ghi, kẻ tấn công có thể đặt một thư viện giả có cùng tên. Khi ứng dụng khởi chạy, loader có thể nạp thư viện giả trước thư viện thật theo search order. Đây là một dạng library hijacking.

Trên Linux, rủi ro có thể đến từ LD_LIBRARY_PATH, RPATH/RUNPATH trỏ vào thư mục ghi được hoặc cấu hình package sai. Trên Windows, DLL search-order hijacking có thể xảy ra nếu DLL được tìm trong thư mục không tin cậy.

### LD_PRELOAD và symbol interposition

LD_PRELOAD cho phép yêu cầu glibc nạp một số shared object trước các dependency thông thường để symbol trong đó có thể được ưu tiên trong một số quy tắc lookup. Cơ chế này hữu ích cho profiling, tracing, thay thế hàm hoặc thử nghiệm.

Ví dụ, một thư viện instrumentation có thể bọc hàm malloc để đo số lần cấp phát. Tuy nhiên, cùng cơ chế có thể bị lạm dụng để chặn hoặc thay đổi hành vi chương trình. Trong secure-execution mode, glibc giới hạn hoặc bỏ qua các biến môi trường loader nhạy cảm như LD_PRELOAD.

### Nguyên tắc triển khai an toàn

- chỉ nạp thư viện từ nguồn và thư mục tin cậy;
- giới hạn quyền ghi trên thư mục chứa executable và shared library;
- kiểm soát search path, tránh thư mục hiện hành hoặc thư mục tạm không tin cậy;
- quản lý dependency bằng package manager hoặc manifest có kiểm soát;
- kiểm tra chữ ký/hash theo quy trình phát hành;
- giữ ABI và SONAME nhất quán;
- không cho plugin không tin cậy chạy trong tiến trình có quyền cao nếu chưa có sandbox hoặc ranh giới bảo vệ phù hợp;
- ghi log nguồn thư viện được nạp và xử lý lỗi dependency rõ ràng.

Dynamic linker hoạt động trong tiến trình của ứng dụng và thường có quyền tương đương tiến trình đó. Nếu ứng dụng chạy với quyền cao, thư viện được nạp cũng có thể thực thi mã với quyền cao. Vì vậy, kiểm soát nguồn thư viện là một phần của kiểm soát chuỗi cung ứng phần mềm.

## Ví dụ tổng hợp: xây dựng và chạy ứng dụng dùng shared library

Giả sử ta có thư viện cung cấp hàm cộng hai số.

Tệp header:

~~~c
#ifndef LIBMATHX_H
#define LIBMATHX_H

int add_numbers(int a, int b);

#endif
~~~

Tệp cài đặt thư viện:

~~~c
#include "libmathx.h"

int add_numbers(int a, int b) {
    return a + b;
}
~~~

Tạo shared library trên Linux:

~~~bash
gcc -fPIC -I. -c mathx.c -o mathx.o
gcc -shared -Wl,-soname,libmathx.so.1 -o libmathx.so.1.0 mathx.o
ln -s libmathx.so.1.0 libmathx.so.1
ln -s libmathx.so.1 libmathx.so
~~~

Chương trình sử dụng thư viện:

~~~c
#include <stdio.h>
#include "libmathx.h"

int main(void) {
    printf("%d\n", add_numbers(10, 20));
    return 0;
}
~~~

Liên kết ứng dụng với thư viện:

~~~bash
gcc main.c -I. -L. -lmathx -Wl,-rpath,'$ORIGIN' -o app
~~~

Nếu thư viện nằm cùng thư mục với executable và RUNPATH được thiết lập như ví dụ, có thể chạy:

~~~bash
./app
~~~

Kết quả:

~~~text
30
~~~

Có thể kiểm tra dependency và RUNPATH:

~~~bash
readelf -d ./app
~~~

Ví dụ này cho thấy:

1. Compiler tạo object code cho thư viện và ứng dụng.
2. Linker tìm libmathx.so trong thư mục -L. tại link time và ghi dependency/relocation cần thiết.
3. Loader tìm thư viện lúc khởi chạy dựa trên RUNPATH và các quy tắc search path.
4. Dynamic linker ánh xạ thư viện, phân giải symbol add_numbers và chương trình gọi hàm.
5. Khi thư viện được cập nhật, ứng dụng có thể dùng bản mới nếu SONAME và ABI vẫn tương thích.

Lưu ý: nếu chỉ có libmathx.so.1.0 mà thiếu symlink phát triển libmathx.so, linker có thể không tìm thấy thư viện với tùy chọn -lmathx; nếu lúc chạy thiếu libmathx.so.1, loader có thể báo không tìm thấy dependency. Link time và load time sử dụng tên/đường dẫn theo mục đích khác nhau.

## Những hiểu lầm thường gặp

- “Compiler tìm và nạp mọi thư viện vào RAM.” Compiler tạo mã và tham chiếu; linker và loader đảm nhiệm các bước liên kết/nạp.
- “Linker và loader là cùng một thành phần.” Linker xử lý symbol và object ở build time; loader chuẩn bị tiến trình và dynamic linker giải quyết phụ thuộc khi chạy.
- “Dynamic library luôn được nạp khi người dùng gọi hàm.” Dependency khai báo bằng DT_NEEDED thường được nạp lúc khởi động; chỉ những binding lazy hoặc thư viện được nạp explicit mới được trì hoãn theo cách tương ứng.
- “TLB hay demand paging quyết định thư viện được liên kết.” TLB và demand paging là cơ chế bộ nhớ; dynamic linker giải quyết dependency và symbol.
- “Lazy binding áp dụng cho mọi relocation.” Lazy binding thường áp dụng cho một số function call qua PLT; nhiều relocation khác được xử lý khi nạp.
- “Tìm thấy đúng tên file nghĩa là ABI tương thích.” Loader còn cần symbol và phiên bản symbol phù hợp; tên file hoặc symlink không bảo đảm ABI.
- “RPATH/RUNPATH và LD_LIBRARY_PATH giống nhau.” Chúng có nguồn cấu hình, thứ tự ưu tiên và quy tắc kế thừa khác nhau.
- “ldd luôn an toàn với mọi executable.” Với binary không tin cậy, nên dùng readelf hoặc objdump để đọc metadata.
- “Shared library chỉ có một bản trong RAM.” Các tiến trình có thể chia sẻ trang mã vật lý, nhưng mỗi tiến trình vẫn có ánh xạ và dữ liệu riêng; writable data thường không được chia sẻ như mã chỉ đọc.
- “Cài bản thư viện mới luôn sửa được ứng dụng cũ.” Bản mới cần duy trì ABI tương thích; nếu không, ứng dụng cần runtime phù hợp hoặc rebuild.

## Ghi nhớ

Loader đưa executable vào không gian địa chỉ của tiến trình và chuẩn bị ngữ cảnh để chương trình chạy. Với liên kết động, dynamic linker tìm các shared library, xử lý relocation và phân giải symbol theo quy tắc của định dạng tệp và hệ điều hành. Trên Linux/ELF, PT_INTERP chỉ ra dynamic linker; DT_NEEDED ghi dependency; GOT/PLT hỗ trợ tham chiếu động; SONAME và symbol versioning giúp quản lý tương thích ABI.

Phân giải có thể diễn ra ở link time, load time, lần gọi đầu theo lazy binding hoặc trong lúc chạy qua API như dlopen/dlsym. Đường dẫn tìm thư viện, dependency bắc cầu, phiên bản ABI và quyền thư mục đều ảnh hưởng kết quả. Trên Windows, PE loader và DLL search path giải quyết bài toán tương tự bằng import table, IAT, LoadLibrary và GetProcAddress.

Hiểu thời điểm phân giải phụ thuộc giúp chẩn đoán lỗi khởi động, giảm thời gian nạp, đóng gói đúng thư viện và tránh library hijacking. Một ứng dụng đáng tin cậy cần quản lý dependency, ABI, search path và nguồn gốc shared library như một phần của quy trình build và triển khai.

