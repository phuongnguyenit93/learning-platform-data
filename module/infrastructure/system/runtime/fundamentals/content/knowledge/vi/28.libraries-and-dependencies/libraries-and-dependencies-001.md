# Vai trò của thư viện hệ thống, thư viện runtime và thư viện ứng dụng

## 1. Vì sao cần phân biệt các nhóm thư viện?

Một chương trình hiếm khi tự thực hiện mọi chức năng. Nó thường gọi tới các thư viện để dùng dịch vụ của hệ điều hành, hỗ trợ quá trình thực thi hoặc tái sử dụng những năng lực mà ứng dụng cần. Các thư viện có thể cùng xuất hiện trong một process nhưng phục vụ những mục tiêu khác nhau.

Phân biệt **thư viện hệ thống (system libraries)**, **thư viện runtime (runtime libraries)** và **thư viện ứng dụng (application libraries)** giúp trả lời:

- Thành phần nào cung cấp cầu nối tới hệ điều hành và nền tảng?
- Thành phần nào hỗ trợ chương trình vận hành đúng trong suốt vòng đời thực thi?
- Thành phần nào cung cấp chức năng dùng lại cho ứng dụng hoặc nghiệp vụ?
- Ai chịu trách nhiệm cập nhật, tương thích ABI, cấp phát/giải phóng tài nguyên và xử lý lỗi?

Bài học thuộc chương **Thư viện và phụ thuộc** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Theo phạm vi của module, runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào.

**Ý chính:** ba nhóm được phân biệt theo vai trò. Thư viện hệ thống cung cấp năng lực nền tảng của hệ điều hành/môi trường; thư viện runtime hỗ trợ các quy tắc và dịch vụ cần để chương trình thực thi; thư viện ứng dụng cung cấp năng lực dùng lại gần với chức năng sản phẩm hoặc miền nghiệp vụ. Một thư viện cụ thể có thể đảm nhiệm nhiều vai trò.

## 2. Thư viện là gì?

**Library (thư viện)** là tập hợp mã, dữ liệu hoặc tài nguyên có thể được chương trình khác sử dụng thông qua một giao diện xác định. Thư viện có thể cung cấp:

- Hàm và thủ tục.
- Kiểu dữ liệu, cấu trúc và thuật toán.
- Đối tượng hoặc dịch vụ có vòng đời.
- Driver wrapper hoặc adapter.
- Resource, metadata, bảng tra cứu và dữ liệu đi kèm.
- API để truy cập chức năng của hệ điều hành, thiết bị hoặc dịch vụ khác.

Thư viện có thể được liên kết vào executable, được nạp động khi chạy, được runtime quản lý, hoặc được phân phối như một package mà ứng dụng tải và sử dụng.

### Library không đồng nghĩa với executable

Executable thường là đơn vị có entry point để hệ điều hành hoặc runtime khởi chạy. Library thường được nạp hoặc liên kết để cung cấp chức năng cho một executable hoặc thành phần khác. Tuy nhiên, một số nền tảng cho phép thư viện có thể được khởi chạy trực tiếp hoặc chứa plugin entry point; cần xét vai trò thực tế thay vì chỉ dựa vào phần mở rộng tệp.

## 3. Thư viện hệ thống là gì?

**System library** là thư viện cung cấp chức năng nền tảng của hệ điều hành hoặc môi trường hệ thống cho các chương trình. Nó thường nằm giữa ứng dụng và các giao diện hệ điều hành cấp thấp, giúp chương trình sử dụng dịch vụ chung theo một hợp đồng ổn định hơn.

Các nhóm chức năng thường gặp:

- File và filesystem.
- Process, thread và synchronization.
- Network socket và giao tiếp liên tiến trình.
- Memory mapping và quản lý bộ nhớ ở cấp hệ thống.
- Thời gian, timer và clock.
- Thiết bị, đồ họa hoặc giao diện hệ điều hành.
- Mã hóa, xác thực hoặc các dịch vụ nền tảng được OS cung cấp.

Thư viện hệ thống thường được nhiều chương trình dùng chung. Chúng có thể được cài đặt và cập nhật cùng hệ điều hành hoặc theo bộ runtime/platform package.

## 4. Vai trò của thư viện hệ thống

Thư viện hệ thống giúp ứng dụng dùng năng lực nền tảng mà không phải tự triển khai mọi chi tiết phụ thuộc OS hoặc phần cứng.

### Cung cấp abstraction cho OS services

Ví dụ, ứng dụng muốn mở tệp có thể gọi một API thư viện thay vì tự tạo syscall instruction, thiết lập register và diễn giải mã lỗi kernel.

### Chuẩn hóa cách truy cập tài nguyên

Thư viện có thể cung cấp kiểu handle, wrapper, cấu trúc dữ liệu và quy tắc quản lý cho file, socket, thread hoặc timer.

### Che giấu khác biệt nền tảng ở mức phù hợp

Một API thư viện có thể cung cấp giao diện chung trên nhiều phiên bản OS, dù bên dưới phải dùng các system call hoặc cơ chế khác nhau.

### Tái sử dụng và bảo trì

Các chương trình dùng chung một implementation đã được kiểm thử và cập nhật. Lỗi hoặc bản vá trong thư viện hệ thống có thể được sửa ở một nơi rồi áp dụng cho nhiều ứng dụng tương thích.

## 5. Thư viện hệ thống không phải kernel

Kernel là phần lõi của hệ điều hành chạy với quyền đặc biệt, quản lý tài nguyên và cung cấp system call. System library thường là mã chạy ở user space, cung cấp API cho chương trình và có thể gọi xuống kernel.

~~~text
Application
    |
    v
System library / OS user-space API
    |
    v
System call interface
    |
    v
Kernel
    |
    v
Driver / hardware
~~~

Đây là mô hình khái quát. Không phải mọi lời gọi thư viện đều dẫn tới syscall; một số thao tác có thể được xử lý hoàn toàn ở user space, đọc cache hoặc dùng cơ chế shared memory.

### Vì sao phân biệt quan trọng?

- Lỗi trong system library không nhất thiết là lỗi kernel.
- Cập nhật thư viện user-space khác với cập nhật kernel.
- Quyền và ranh giới bảo mật của hai thành phần khác nhau.
- Một số API hệ thống chỉ là wrapper hoặc abstraction cho nhiều cơ chế bên dưới.

## 6. Ví dụ về thư viện hệ thống trên các nền tảng

Tên và cách phân phối phụ thuộc hệ điều hành:

| Nền tảng | Ví dụ | Vai trò điển hình |
| --- | --- | --- |
| Linux và Unix-like | libc, thư viện hệ thống C, thư viện giao tiếp nền tảng | File, process, memory, thread và API user-space phổ biến |
| Apple platforms | System frameworks và thư viện nền tảng | Dịch vụ OS, networking, graphics, security và giao diện hệ thống |
| Windows | System DLL và các thư viện Win32/platform | Process, file, synchronization, network và dịch vụ Windows |
| Android | Native system libraries và platform libraries | Kết nối ứng dụng với dịch vụ và thành phần Android |

Đây là ví dụ để nhận diện vai trò, không phải danh sách đầy đủ hay lời khẳng định rằng mọi API của các nền tảng đều nằm trong cùng một thư viện.

## 7. Thư viện runtime là gì?

**Runtime library** là thư viện hỗ trợ các dịch vụ và quy tắc cần thiết khi chương trình đang thực thi. Nó thường cung cấp phần triển khai dùng chung cho những thao tác mà compiler, executable, runtime host hoặc ứng dụng cần trong quá trình chạy.

Các chức năng có thể gồm:

- Khởi tạo và kết thúc process/runtime.
- Hỗ trợ cấp phát, giải phóng và quản lý bộ nhớ.
- Hỗ trợ thread, synchronization và task scheduling.
- Exception handling, stack unwinding và cleanup.
- Quản lý object hoặc garbage collection nếu môi trường sử dụng.
- Hỗ trợ I/O, chuỗi, định dạng, số học hoặc các thao tác nền tảng.
- Khởi tạo module, TLS (thread-local storage) và runtime metadata.

Không phải runtime library nào cũng có tất cả các chức năng trên. Phạm vi phụ thuộc runtime, platform, compiler và cách chương trình được build.

## 8. Runtime library hỗ trợ điều gì?

Runtime library thường thực hiện hoặc hỗ trợ những phần việc cần có để mã đã biên dịch vận hành theo semantics mà môi trường thực thi cung cấp.

Ví dụ:

- Một hàm cấp phát bộ nhớ có thể yêu cầu allocator của runtime.
- Một thao tác tạo thread có thể cần runtime wrapper để quản lý trạng thái và tích hợp scheduler.
- Exception có thể cần metadata và helper để tìm handler, unwind stack và gọi cleanup.
- Một executable có thể cần startup routine để thiết lập môi trường trước khi vào entry point của chương trình.
- Runtime có thể cần thực hiện cleanup hoặc gọi finalization khi process kết thúc theo contract.

Runtime library vì vậy có thể nằm trên system libraries và gọi chúng để thực hiện công việc. Nó cũng có thể chứa mã độc lập với OS hoặc cung cấp abstraction dùng chung.

## 9. Runtime trong bài này không thuộc riêng một ngôn ngữ

Một số tài liệu thường dùng cụm runtime library để nói tới thư viện đi kèm một ngôn ngữ hoặc compiler cụ thể. Trong module này, cần hiểu ở phạm vi rộng hơn: **runtime là môi trường và cơ chế giúp chương trình/phần mềm thực thi**, không mặc định là runtime của một language.

Vì vậy, thư viện runtime có thể hỗ trợ:

- Chương trình native viết bằng một hay nhiều ngôn ngữ.
- Ứng dụng được host bởi máy ảo hoặc execution engine.
- Server có event loop, worker pool và task scheduler.
- Hệ thống plugin hoặc process có lifecycle riêng.
- Phần mềm dùng allocator, threading, exception hoặc I/O support chung.

Một runtime cụ thể có thể phụ thuộc ngôn ngữ, nhưng khái niệm runtime library trong bài được phân loại theo **vai trò hỗ trợ thực thi**.

## 10. Ví dụ về runtime library

| Thành phần | Vai trò runtime thường gặp |
| --- | --- |
| Startup/initialization support | Thiết lập trạng thái trước khi chương trình đi vào phần logic chính |
| Memory allocator | Cấp phát và giải phóng vùng nhớ theo chính sách runtime |
| Threading/task support | Tạo, điều phối hoặc quản lý thread/task |
| Exception/unwind support | Tìm handler, unwind stack và thực hiện cleanup |
| Garbage collector support | Theo dõi object và thu hồi vùng nhớ nếu runtime có GC |
| I/O support | Buffering, stream hoặc wrapper I/O dùng chung |
| Runtime metadata support | Cung cấp thông tin về module, type, symbol hoặc object cho runtime |

Một số thành phần có thể được tích hợp vào executable thay vì tồn tại như thư viện riêng. Vai trò runtime không phụ thuộc chúng có được đóng gói thành một file library hay không.

## 11. Thư viện ứng dụng là gì?

**Application library** là thư viện cung cấp chức năng mà ứng dụng hoặc sản phẩm cần để giải quyết công việc cụ thể. Nó thường nằm gần nhu cầu của người dùng, sản phẩm hoặc miền nghiệp vụ hơn so với system/runtime library.

Ví dụ:

- HTTP client, RPC client và SDK dịch vụ.
- Database driver hoặc data access library.
- Thư viện xử lý ảnh, âm thanh, video và tài liệu.
- Thư viện giao diện, biểu đồ và hiển thị dữ liệu.
- Thư viện nén, mã hóa ở cấp ứng dụng hoặc xử lý định dạng.
- Thư viện tính toán, tìm kiếm, phân tích hoặc nghiệp vụ.
- Thư viện xác thực, thanh toán, bản đồ hoặc thông báo.

Application library giúp nhóm phát triển tập trung vào logic sản phẩm thay vì tự xây dựng lại các chức năng phổ biến.

## 12. Vai trò của thư viện ứng dụng

### Cung cấp năng lực nghiệp vụ hoặc chức năng sản phẩm

Ví dụ, thư viện xử lý ảnh có thể đọc định dạng, resize, chuyển màu và xuất ảnh; thư viện database client có thể quản lý query, connection và mapping dữ liệu.

### Đóng gói thuật toán và quy trình dùng lại

Một thư viện có thể cung cấp thuật toán tìm kiếm, validation, serialization, compression hoặc business rules cho nhiều ứng dụng.

### Tạo abstraction ở mức ứng dụng

Thay vì thao tác trực tiếp với socket, ứng dụng dùng HTTP client. Thay vì tự xây giao thức database, ứng dụng dùng driver hoặc SDK.

### Cho phép thay đổi implementation

Nếu hợp đồng thư viện ổn định, ứng dụng có thể thay implementation hoặc provider mà ít phải thay đổi logic sử dụng.

## 13. So sánh ba nhóm thư viện

| Tiêu chí | System library | Runtime library | Application library |
| --- | --- | --- | --- |
| **Mục tiêu chính** | Cung cấp chức năng nền tảng của OS/platform | Hỗ trợ chương trình thực thi và duy trì semantics runtime | Cung cấp năng lực dùng lại cho ứng dụng/sản phẩm |
| **Người dùng trực tiếp** | Ứng dụng, runtime, framework, thư viện khác | Executable, runtime host, compiler-generated code hoặc ứng dụng | Application service, product code, framework |
| **Phạm vi** | Hệ điều hành, process, tài nguyên và nền tảng | Lifecycle, memory, threading, scheduling, exception, I/O support | Protocol, format, thuật toán, UI và nghiệp vụ |
| **Phụ thuộc thường gặp** | OS/platform và ABI | OS, system library, compiler/runtime contract | System/runtime libraries và dependency khác |
| **Cách cập nhật** | Thường theo OS/platform package | Theo runtime/toolchain hoặc cách phân phối ứng dụng | Theo dependency của sản phẩm |
| **Rủi ro chính** | Platform compatibility và system ABI | Runtime mismatch, lifecycle, allocator/threading contract | Version conflict, API/ABI, security và business behavior |

Đây là phân loại theo vai trò điển hình. Một thư viện có thể vừa là thành phần runtime vừa là thư viện hệ thống, hoặc một application library có thể cung cấp abstraction mà nhiều ứng dụng dùng chung.

## 14. Các nhóm có vùng giao nhau

Ranh giới không phải lúc nào cũng tuyệt đối:

- Thư viện thread của OS có thể được runtime dùng để triển khai scheduler.
- Runtime I/O có thể gọi system networking library.
- Thư viện TLS có thể được OS phân phối nhưng ứng dụng trực tiếp sử dụng.
- Một database driver có thể được nhiều ứng dụng dùng, nhưng vẫn là dependency ở tầng ứng dụng.
- Một framework UI có thể cung cấp API sản phẩm nhưng dựa trên system framework.

Để phân loại, hãy hỏi **thành phần này chịu trách nhiệm chính cho điều gì và hợp đồng của nó phục vụ tầng nào?** Không nên chỉ dựa vào tên package, vendor hoặc vị trí file.

## 15. Một chương trình thường dùng cả ba nhóm như thế nào?

Ví dụ một server nhận request, đọc dữ liệu, xử lý và trả response:

~~~text
Application logic
    |
    +--> Application libraries
    |       HTTP routing, database client, serialization
    |
    +--> Runtime libraries
    |       task scheduling, memory, threading, exception support
    |
    +--> System libraries
            sockets, files, clocks, synchronization, OS services
                    |
                    v
                 Kernel / devices
~~~

Sơ đồ thể hiện vai trò logic. Trong binary thực tế, dependency có thể gọi chéo, được inline hoặc được nạp qua nhiều tầng. Không phải mọi ứng dụng đều có ba lớp tách thành ba bộ tệp độc lập.

## 16. Thư viện hệ thống và system call

Ứng dụng thường không gọi trực tiếp kernel bằng cách tự chuẩn bị mọi chi tiết kiến trúc. Nó có thể gọi system library; thư viện chuyển lời gọi thành system call phù hợp, chuẩn hóa tham số và diễn giải kết quả.

Ví dụ khái niệm:

~~~text
application calls open_file()
        |
        v
system library validates/prepares arguments
        |
        v
system call enters kernel
        |
        v
kernel checks permission and filesystem state
        |
        v
library returns handle or error
~~~

Một số API thư viện không tương ứng một-một với system call. Thư viện có thể thực hiện nhiều syscall, dùng cache, hoặc hoàn tất thao tác ở user space.

## 17. Runtime library và startup của chương trình

Khi process bắt đầu, trước khi logic ứng dụng chạy có thể cần các bước:

- Thiết lập stack và trạng thái ban đầu theo ABI.
- Khởi tạo runtime metadata hoặc TLS.
- Thiết lập allocator hoặc subsystem cần thiết.
- Chạy initializer của module/thư viện theo quy tắc nền tảng.
- Chuẩn bị tham số đầu vào và environment.
- Gọi entry point của ứng dụng.

Khi kết thúc, runtime có thể thực hiện finalizer, cleanup hoặc flush theo contract. Không phải mọi chương trình đều có một startup library rõ ràng; một phần công việc có thể do loader, OS hoặc executable tự đảm nhiệm.

## 18. Linking: thư viện được gắn với chương trình thế nào?

Hai cách liên kết phổ biến:

- **Static linking:** mã thư viện cần thiết được đưa vào executable hoặc binary output tại thời điểm build.
- **Dynamic linking:** executable tham chiếu tới shared library; loader tìm và nạp thư viện khi chương trình khởi chạy hoặc khi cần.

| Đặc điểm | Static linking | Dynamic linking |
| --- | --- | --- |
| Đóng gói | Có thể chứa mã thư viện trong binary | Phụ thuộc shared library bên ngoài |
| Cập nhật thư viện | Thường cần build/phát hành lại executable | Có thể cập nhật thư viện riêng nếu ABI tương thích |
| Kích thước | Có thể lớn hơn do chứa mã được liên kết | Có thể chia sẻ một bản library giữa nhiều process |
| Rủi ro | Có thể giữ mã cũ lâu nếu không rebuild | Có thể gặp thiếu library hoặc version mismatch khi chạy |
| Quan sát dependency | Một phần dependency đã nằm trong binary | Dependency động cần được loader giải quyết |

Static/dynamic linking là cách đóng gói/liên kết, không phải cách phân loại system/runtime/application. Cả ba nhóm đều có thể được static hoặc dynamic link tùy nền tảng.

## 19. Dynamic loader và tìm thư viện

Khi khởi chạy executable có dynamic dependencies, loader cần xác định các thư viện được yêu cầu:

1. Đọc metadata dependency trong binary.
2. Tìm shared library theo quy tắc của OS, loader configuration và application packaging.
3. Kiểm tra kiến trúc/định dạng và khả năng tương thích cần thiết.
4. Nạp các segment cần thiết vào address space.
5. Thực hiện relocation và symbol resolution.
6. Chạy initialization routine theo quy tắc nền tảng.
7. Chuyển điều khiển tới chương trình.

Tên file, search path, cache, versioned symbol và thứ tự resolution khác nhau giữa các OS. Không nên mang quy tắc tìm DLL của Windows áp dụng cho ELF hoặc ngược lại.

### Lỗi thường gặp

- Không tìm thấy shared library.
- Tìm thấy thư viện sai kiến trúc.
- Symbol cần thiết không tồn tại.
- ABI không tương thích.
- Phiên bản dependency không đáp ứng yêu cầu.
- Initialization routine thất bại.

## 20. Dependency graph và phụ thuộc bắc cầu

Một ứng dụng có thể phụ thuộc trực tiếp vào thư viện A, trong khi A phụ thuộc B và C:

~~~text
Application
    |
    +--> Library A
    |       |
    |       +--> Library B
    |       |
    |       +--> Library C
    |
    +--> Library D
            |
            +--> Library C
~~~

B và C là **transitive dependencies** (phụ thuộc bắc cầu). Ứng dụng có thể không gọi trực tiếp chúng nhưng vẫn cần chúng để A hoặc D hoạt động.

### Vì sao cần biết dependency graph?

- Xác định nguồn của lỗi runtime.
- Phát hiện version conflict.
- Kiểm tra thư viện lỗi thời hoặc có lỗ hổng.
- Hiểu kích thước và bề mặt tấn công của ứng dụng.
- Biết thư viện nào cần được đóng gói hoặc cài trên máy đích.
- Xác định dependency nào có thể được thay thế hoặc loại bỏ.

## 21. Versioning và tương thích

Một thư viện có thể thay đổi API, ABI hoặc hành vi giữa các phiên bản.

- **Source/API compatibility:** mã nguồn caller có còn biên dịch và dùng đúng interface không?
- **Binary/ABI compatibility:** binary đã build trước có còn gọi được thư viện mới theo cùng hợp đồng không?
- **Behavioral compatibility:** hành vi quan sát được có còn phù hợp kỳ vọng của caller không?
- **Data/protocol compatibility:** định dạng dữ liệu hoặc giao thức giữa hai phiên bản có còn tương thích không?

Một phiên bản có thể giữ nguyên tên hàm nhưng thay đổi layout struct, ownership hoặc semantics khiến binary/API caller gặp lỗi.

### Semantic versioning không thay thế kiểm tra ABI

Quy tắc version như major/minor/patch giúp truyền đạt ý định tương thích, nhưng chỉ đáng tin khi dự án tuân thủ đúng chính sách. Với binary dependency, cần kiểm tra ABI, symbol version, compiler options và platform target thực tế.

## 22. ABI và ranh giới giữa các thư viện

Khi hai thư viện tương tác, chúng cần thống nhất:

- Calling convention và cách truyền tham số.
- Kích thước, alignment và layout của dữ liệu.
- Quyền sở hữu object/buffer.
- Allocator nào cấp phát và allocator nào giải phóng.
- Cách truyền lỗi/exception.
- Threading và callback lifetime.
- Phiên bản symbol và contract của interface.

Một thư viện có thể biên dịch thành công nhưng vẫn không tương thích với caller nếu dùng ABI khác. Đây là lý do các ranh giới plugin, FFI và shared library thường cần interface ổn định, opaque handle hoặc adapter.

## 23. Ownership và quản lý tài nguyên giữa các thư viện

Khi một library trả object hoặc buffer cho caller, hai bên cần biết:

- Ai sở hữu object?
- Ai có quyền giải phóng?
- Object có thể được dùng sau khi hàm trả về không?
- Có được chia sẻ giữa nhiều thread không?
- Callback có thể giữ reference bao lâu?
- Khi lỗi/cancellation, ai cleanup?

### Không tùy tiện trộn allocator

Nếu thư viện A cấp phát object bằng allocator nội bộ, caller không nên tự dùng allocator B để giải phóng nếu contract không cho phép. Hai allocator có thể có metadata và cách quản lý heap khác nhau.

Một pattern phổ biến là thư viện cung cấp cặp hàm create/destroy hoặc allocate/free để cùng một thành phần quản lý vòng đời.

## 24. Thread safety và reentrancy

Thư viện cần công bố rõ quy tắc dùng đồng thời:

- **Thread-safe:** nhiều thread có thể gọi đồng thời theo contract mà không làm hỏng trạng thái dùng chung.
- **Reentrant:** có thể được gọi lại trong những tình huống lồng nhau hoặc gián đoạn phù hợp mà không phá trạng thái nội bộ; định nghĩa cụ thể tùy ngữ cảnh.
- **Thread-confined:** object hoặc context chỉ được sử dụng từ một thread.
- **Externally synchronized:** caller phải tự đồng bộ khi nhiều thread truy cập.

Không nên giả định mọi function trong cùng một library đều có cùng thread-safety. Một số API stateless có thể thread-safe trong khi object hoặc global state của thư viện cần lock.

## 25. Lỗi và exception qua ranh giới library

Một library cần định nghĩa cách báo lỗi:

- Error code/status.
- Result object.
- Exception theo runtime tương thích.
- Callback error channel.
- Future/task failure.

Ở ranh giới ABI hoặc FFI, không nên để exception tùy tiện vượt qua nếu hai phía không dùng chung exception ABI và runtime. Có thể bắt lỗi bên trong library rồi chuyển thành error code/result ổn định.

Khi chuyển lỗi, nên giữ cause và context cần thiết, đồng thời không tiết lộ dữ liệu nội bộ nhạy cảm qua API public.

## 26. Khởi tạo và kết thúc thư viện

Một thư viện có thể cần khởi tạo:

- Global state.
- Thread pool hoặc scheduler.
- Cache và connection pool.
- TLS/context hoặc cấu hình.
- Resource handle tới OS/device.
- Module registration hoặc plugin hooks.

Nó cũng có thể cần shutdown:

- Ngừng nhận công việc mới.
- Chờ hoặc hủy task đang chạy.
- Flush dữ liệu.
- Đóng connection/file/handle.
- Giải phóng thread và buffer.

### Tránh phụ thuộc thứ tự khởi tạo ngầm

Nếu thư viện A giả định B đã được khởi tạo trước nhưng không thể hiện dependency, lỗi có thể xuất hiện chỉ trong một thứ tự nạp hoặc shutdown cụ thể. Nên dùng API init/close rõ ràng hoặc cơ chế lifecycle được nền tảng bảo đảm.

## 27. Hiệu năng và chi phí khi dùng thư viện

Thư viện giúp tái sử dụng nhưng cũng có chi phí:

- Function call và abstraction overhead.
- Chuyển đổi dữ liệu giữa các representation.
- Copy buffer và serialization.
- Lock contention hoặc thread scheduling.
- Dynamic symbol lookup/relocation khi khởi động.
- Memory footprint và cache pressure.
- Khởi tạo subsystem hoặc connection pool.

Không phải mọi abstraction đều chậm. Compiler có thể inline hoặc tối ưu hóa; thư viện có thể dùng thuật toán tốt hơn nhiều so với code tự viết. Cần đo đúng workload thay vì kết luận chỉ từ số lớp gọi.

## 28. Bảo mật và chuỗi cung ứng dependency

Mỗi thư viện thêm vào ứng dụng đều có thể mở rộng bề mặt tấn công:

- Lỗ hổng trong parser, codec, protocol hoặc native code.
- Dependency bắc cầu bị bỏ quên.
- Package bị chiếm quyền hoặc phát hành phiên bản độc hại.
- Binary không rõ nguồn gốc hoặc không thể tái lập.
- Cấu hình build tải dependency không được kiểm soát.
- Thư viện cũ không còn được vá.

### Biện pháp quản lý

- Chỉ dùng nguồn package đáng tin cậy.
- Theo dõi dependency trực tiếp và bắc cầu.
- Pin/version constraint phù hợp và cập nhật có kiểm soát.
- Quét lỗ hổng và theo dõi security advisory.
- Xác minh checksum/signature khi quy trình hỗ trợ.
- Giảm dependency không cần thiết.
- Kiểm tra license và provenance.
- Có kế hoạch vá hoặc thay thế thư viện không còn được hỗ trợ.

Không nên tự động cập nhật mọi dependency trong môi trường production mà không có kiểm thử tương thích.

## 29. Quản lý version và build tái lập

Một dự án nên ghi rõ dependency cần thiết để build và chạy:

- Version hoặc range của package.
- Lockfile hoặc dependency manifest.
- Phiên bản compiler/toolchain và target ABI.
- Shared library/system package cần có trên máy chạy.
- Nguồn package và checksum nếu cần.
- Quy trình update và rollback.

**Reproducible build** giúp cùng source và dependency inputs tạo ra kết quả build có thể tái lập theo mức cam kết của toolchain. Điều này hỗ trợ điều tra lỗi, kiểm toán và phát hiện thay đổi ngoài ý muốn.

Lockfile không bảo đảm tuyệt đối binary tương thích nếu OS, compiler, build flags hoặc ABI target khác nhau. Cần cố định cả môi trường nền tảng khi yêu cầu tái lập cao.

## 30. License và trách nhiệm phân phối

Thư viện có thể có license và điều kiện phân phối khác nhau. Khi đóng gói ứng dụng, cần biết:

- License của thư viện trực tiếp và dependency bắc cầu.
- Điều kiện phân phối source/binary.
- Yêu cầu attribution hoặc notice.
- Điều kiện chia sẻ thay đổi hoặc relink theo license áp dụng.
- Quyền sử dụng tài sản, dữ liệu hoặc codec đi kèm.
- Nghĩa vụ cập nhật bảo mật và thông báo khi phân phối.

Không nên kết luận một dependency được phép sử dụng chỉ vì nó miễn phí tải xuống. Cần đọc license và chính sách pháp lý của tổ chức.

## 31. Chọn loại thư viện phù hợp

Khi đánh giá một dependency, hãy xác định:

1. Nó cung cấp năng lực nền tảng, hỗ trợ runtime hay chức năng ứng dụng?
2. Nó có được OS/runtime cung cấp sẵn không?
3. API và ABI có phù hợp target platform không?
4. Nó có được duy trì và vá bảo mật không?
5. License có phù hợp cách phân phối không?
6. Nó có kéo theo nhiều dependency bắc cầu không?
7. Thread-safety, ownership và error contract có rõ không?
8. Chi phí hiệu năng và memory footprint có chấp nhận được không?
9. Có cách thay thế hoặc adapter nếu dependency ngừng hỗ trợ không?

Không phải lúc nào tự viết cũng tốt hơn. Tự triển khai có thể tăng lỗi, chi phí bảo trì và rủi ro bảo mật. Ngược lại, thêm một thư viện lớn cho chức năng nhỏ có thể làm tăng dependency graph không cần thiết.

## 32. Thiết kế ranh giới giữa application và library

Ứng dụng nên phụ thuộc vào hợp đồng rõ thay vì để chi tiết triển khai của thư viện lan khắp codebase.

Các cách thường dùng:

- Adapter/wrapper chuyển API bên ngoài sang interface nội bộ.
- Dependency injection để chọn implementation.
- Opaque handle để che layout object.
- Interface nhỏ chỉ công bố chức năng cần thiết.
- Chuẩn hóa error type ở boundary.
- Quản lý ownership và lifecycle tại một nơi.

Ví dụ:

~~~text
Application service
       |
       v
Internal storage interface
       |
       +--> Adapter for Library A
       |
       +--> Adapter for Library B
~~~

Nếu thư viện thay đổi API, phần adapter có thể là nơi duy nhất cần điều chỉnh. Tuy nhiên, adapter không tự giải quyết ABI mismatch hoặc khác biệt semantics; nó phải chuyển đổi đúng ownership, error, threading và behavior.

## 33. Thư viện và plugin

Plugin thường là module được nạp để bổ sung chức năng vào host. Nó có thể được đóng gói như shared library nhưng không phải mọi shared library đều là plugin.

Plugin boundary cần xác định:

- Entry point và cách host phát hiện plugin.
- ABI/API version và capability negotiation.
- Quyền sở hữu object/buffer.
- Threading và callback lifecycle.
- Error isolation và crash handling.
- Thứ tự init/shutdown.
- Cách unload khi còn callback hoặc code đang chạy.

Nếu host unload library trong khi function pointer hoặc callback của nó vẫn được sử dụng, process có thể crash hoặc thực thi mã không hợp lệ. Lifecycle của plugin cần được đồng bộ trước khi unload.

## 34. Đóng gói thư viện khi triển khai

Thư viện có thể được cung cấp theo nhiều cách:

- Cài đặt cùng hệ điều hành.
- Đóng gói cạnh executable.
- Đặt trong application bundle.
- Nạp từ runtime image hoặc container image.
- Cung cấp bởi package manager.
- Được static link vào binary.

### Cần kiểm tra trên môi trường đích

- Shared library có hiện diện không?
- Kiến trúc và ABI có tương thích không?
- Search path có trỏ đúng nơi không?
- Phiên bản system library có đáp ứng yêu cầu không?
- Runtime dependency có được đóng gói đúng không?
- License và security patch có được quản lý không?

Chạy thành công trên máy build không bảo đảm chạy được trên máy đích nếu máy build có thư viện hoặc phiên bản khác.

## 35. Ví dụ tổng hợp: ứng dụng xử lý ảnh

Một ứng dụng nhận ảnh từ người dùng, xử lý rồi lưu kết quả:

| Thành phần | Vai trò |
| --- | --- |
| System library | Mở file, truy cập filesystem, cấp phát tài nguyên hệ điều hành |
| Runtime library | Quản lý memory, thread/task, exception và lifecycle |
| Application library | Giải mã ảnh, resize, áp filter và mã hóa định dạng đầu ra |
| Application code | Kiểm tra yêu cầu, chọn quy trình xử lý, lưu metadata nghiệp vụ |

Luồng khái quát:

~~~text
User request
    |
    v
Application validation
    |
    v
Image application library
    |
    +--> Runtime memory/thread support
    |
    +--> System file I/O
    |
    v
Output file and application result
~~~

Nếu file không mở được, system layer có thể phát hiện permission error. Application layer quyết định hiển thị lỗi phù hợp. Nếu codec không hỗ trợ định dạng, application library báo format error. Nếu worker bị hủy, runtime/task layer truyền cancellation. Mỗi thành phần phát hiện lỗi trong phạm vi của nó, còn ứng dụng phối hợp hành vi cuối cùng.

## 36. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «System library chính là kernel.» | System library thường chạy ở user space và có thể gọi system call xuống kernel. |
| «Runtime library luôn là thư viện của một ngôn ngữ.» | Trong phạm vi bài này, runtime library được phân loại theo vai trò hỗ trợ thực thi nói chung. |
| «Application library chỉ dùng cho một ứng dụng.» | Nó có thể được nhiều sản phẩm dùng; tên nhóm nói về vai trò chức năng, không phải số lượng consumer. |
| «Ba nhóm luôn tách biệt.» | Một thư viện có thể đảm nhiệm nhiều vai trò hoặc nằm ở vùng giao nhau. |
| «Mọi thư viện đều là shared library.» | Thư viện có thể static link, dynamic link hoặc được tích hợp vào binary. |
| «Static linking loại bỏ mọi dependency runtime.» | Executable vẫn có thể phụ thuộc OS, driver, thiết bị hoặc dịch vụ bên ngoài. |
| «Dynamic library cùng tên là tương thích.» | Cần kiểm tra kiến trúc, symbol, ABI, version và behavior. |
| «API tương thích nghĩa ABI tương thích.» | Binary contract có thể thay đổi dù API ở mức source trông giống nhau. |
| «Dependency trực tiếp là toàn bộ dependency.» | Thư viện còn có phụ thuộc bắc cầu. |
| «Library thread-safe thì mọi object của nó đều thread-safe.» | Thread-safety có thể khác nhau theo API, object và trạng thái. |
| «Caller có thể tự giải phóng object do thư viện trả về.» | Phải tuân theo ownership/allocator contract của thư viện. |
| «Bắt exception ở global handler là đủ.» | Cần xử lý tại lớp có đủ ngữ cảnh và giữ nguyên cause khi truyền lỗi. |
| «Máy build chạy được thì máy production cũng chạy được.» | Môi trường đích có thể thiếu library hoặc có ABI/version khác. |

## 37. Tự kiểm tra

**Câu 1.** Thư viện hệ thống khác kernel ở điểm nào?

**Câu 2.** Thư viện runtime hỗ trợ những phần việc nào khi chương trình thực thi?

**Câu 3.** Vì sao trong module này không nên đồng nhất runtime library với thư viện của một language cụ thể?

**Câu 4.** Một thư viện HTTP client thường được xếp vào nhóm nào? Vì sao cách phân loại còn phụ thuộc vai trò sử dụng?

**Câu 5.** Vì sao một thư viện có thể vừa có vai trò runtime vừa có vai trò hệ thống?

**Câu 6.** Static linking và dynamic linking khác nhau thế nào?

**Câu 7.** Transitive dependency là gì và vì sao cần theo dõi?

**Câu 8.** Vì sao cùng tên hàm/API chưa đủ để bảo đảm ABI compatibility?

**Câu 9.** Vì sao không nên giải phóng object bằng allocator khác với allocator đã cấp phát nếu contract không cho phép?

**Câu 10.** Khi triển khai ứng dụng sang máy khác, cần kiểm tra những dependency nào?

### Gợi ý đáp án

1. Kernel là phần lõi hệ điều hành chạy với quyền đặc biệt; system library thường chạy ở user space và cung cấp API, có thể gọi system call.
2. Startup, memory allocation, thread/task support, exception/unwind, object lifecycle, I/O helper và các dịch vụ thực thi khác tùy runtime.
3. Vì phạm vi học là runtime của chương trình/phần mềm nói chung, gồm cả cơ chế thực thi không gắn riêng một ngôn ngữ.
4. Thường là application library vì cung cấp chức năng giao tiếp HTTP cho ứng dụng; nếu được tích hợp như thành phần nền tảng của một runtime hoặc OS thì vai trò có thể khác.
5. Runtime có thể dùng trực tiếp dịch vụ OS như thread, clock, memory và I/O; một thư viện nền tảng có thể đồng thời cung cấp hỗ trợ thực thi.
6. Static linking đưa mã thư viện vào binary khi build; dynamic linking tham chiếu shared library được loader tìm/nạp khi chạy hoặc khi cần.
7. Là dependency của một dependency trực tiếp; cần theo dõi để phát hiện version conflict, lỗ hổng, license và lỗi runtime.
8. ABI còn gồm calling convention, register/stack, data layout, ownership và symbol contract.
9. Allocator có thể dùng metadata và heap riêng; giải phóng chéo có thể gây corruption hoặc lỗi bộ nhớ.
10. System libraries, runtime libraries, application dependencies, kiến trúc, ABI, version, search path, license và security patch.

## 38. Ghi nhớ

Khi phân tích một thư viện trong hệ thống, hãy hỏi:

1. **Nó cung cấp năng lực nào?** OS/platform service, execution support hay chức năng ứng dụng?
2. **Tầng nào phụ thuộc vào nó?** Runtime, application, plugin, process hay nhiều thành phần?
3. **Nó liên kết và được nạp ra sao?** Static, dynamic, package, framework hay plugin?
4. **Hợp đồng tương thích là gì?** API, ABI, data layout, symbol và version?
5. **Ai quản lý vòng đời?** Initialization, ownership, allocator, thread và cleanup?
6. **Nó kéo theo rủi ro gì?** Transitive dependencies, security, license, platform và vận hành?

Thư viện hệ thống cung cấp năng lực nền tảng của OS/platform; thư viện runtime hỗ trợ startup, memory, threading, scheduling, exception và các cơ chế cần cho chương trình thực thi; thư viện ứng dụng cung cấp thuật toán, protocol, format hoặc chức năng gần với sản phẩm/nghiệp vụ. Ba nhóm được phân loại theo vai trò và có thể giao nhau. Dù static hay dynamic link, mọi dependency vẫn cần hợp đồng API/ABI, ownership, lifecycle, versioning và chính sách bảo mật rõ ràng.

Đối với **runtime của chương trình và phần mềm nói chung**, hiểu vai trò của từng nhóm thư viện giúp phân tầng hệ thống, chọn dependency phù hợp, chẩn đoán lỗi khi nạp/liên kết, duy trì tương thích binary và quản lý an toàn toàn bộ chuỗi phụ thuộc.
