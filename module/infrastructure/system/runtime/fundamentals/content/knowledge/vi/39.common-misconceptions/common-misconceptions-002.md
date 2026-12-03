# Chương trình native vẫn có thể cần thư viện và dịch vụ hỗ trợ khi chạy

Một chương trình được biên dịch thành mã máy native có thể chạy trực tiếp trên CPU của nền tảng đích, nhưng điều đó không có nghĩa executable tự chứa mọi thứ cần thiết để hoạt động. Khi khởi động, process vẫn có thể cần dynamic linker, shared libraries, runtime support, system calls, kernel services, driver, file cấu hình, dữ liệu chứng thư, timezone database, plugin hoặc dịch vụ mạng. Nếu một thành phần không có mặt, không tương thích hoặc không thể truy cập, chương trình có thể không khởi động, khởi động nhưng thiếu tính năng, hoặc chỉ thất bại khi đi tới một code path cụ thể.

Bài thuộc chương **Ngộ nhận thường gặp** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Bài làm rõ rằng “native” mô tả cách mã chương trình được thực thi trên nền tảng đích, còn khả năng chạy độc lập phụ thuộc vào toàn bộ môi trường và dependency cần thiết. Ta sẽ phân biệt thư viện static/dynamic, loader và ABI, dịch vụ của hệ điều hành, runtime support, plugin, dữ liệu đi kèm và dịch vụ bên ngoài; sau đó xem cách đóng gói, triển khai và chẩn đoán lỗi dependency.

Sau bài học, bạn có thể:

- Giải thích vì sao native executable không đồng nghĩa với chương trình không có dependency.
- Phân biệt native code, ahead-of-time compilation và managed execution.
- Phân biệt static linking, dynamic linking và dynamic loading.
- Hiểu vai trò của dynamic linker/loader, symbol resolution và library search path.
- Giải thích ABI và vì sao thư viện đúng tên vẫn có thể không tương thích.
- Nhận diện dependency từ OS, kernel, driver, runtime support và dữ liệu cấu hình.
- Phân biệt thư viện được liên kết với dịch vụ bên ngoài qua network.
- Hiểu giới hạn của static linking và container packaging.
- Lập danh sách runtime dependency và đóng gói chúng đúng cách.
- Chẩn đoán lỗi thiếu thư viện, sai kiến trúc, sai ABI, thiếu data file hoặc dependency unavailable.

## 1. Native mô tả cách thực thi, không mô tả mức độ độc lập

Một executable **native** thường chứa mã máy được tạo cho một kiến trúc CPU và định dạng executable của một nền tảng cụ thể. Khi chạy, hệ điều hành nạp executable vào process và thiết lập môi trường cần thiết để CPU thực thi mã đó.

Native thường được đối chiếu với cách thực thi cần một managed runtime hoặc virtual machine chuyên biệt. Tuy nhiên, ranh giới này không có nghĩa native program không dùng runtime support. Một chương trình native vẫn có thể gọi thư viện chuẩn, runtime library, system API, dynamic loader hoặc dịch vụ của hệ điều hành.

### 1.1. Ba câu hỏi khác nhau

| Câu hỏi | Ý nghĩa | Ví dụ |
|---|---|---|
| Chương trình được thực thi theo cách nào? | Native machine code, interpreted, bytecode/VM hoặc mô hình kết hợp | Executable ELF chạy trên Linux |
| Chương trình cần gì để chạy? | Runtime dependencies và môi trường | Shared library, kernel API, certificate bundle |
| Chương trình có thể triển khai độc lập tới đâu? | Mức độ các dependency đã được đóng gói hoặc cung cấp bởi nền tảng | Một binary đi kèm thư viện riêng nhưng vẫn cần OS |

Một executable native có thể phụ thuộc nhiều thư viện dùng chung. Ngược lại, một chương trình dùng managed runtime cũng có thể được đóng gói cùng runtime để giảm yêu cầu cài đặt trên máy đích. Cách thực thi và mức độ tự chứa là hai trục khác nhau.

### 1.2. Native thường gắn với một target platform

Executable native được tạo cho target cụ thể, chẳng hạn:

- Kiến trúc CPU: x86-64, ARM64 hoặc kiến trúc khác.
- Hệ điều hành: Linux, Windows, macOS hoặc hệ thống nhúng.
- Binary format và calling convention của nền tảng.
- ABI và phiên bản các system interface được sử dụng.

Một binary native cho một target không tự động chạy trên target khác chỉ vì cả hai dùng cùng CPU family. OS, binary format, ABI, system call interface và dependency cũng phải tương thích.

## 2. Runtime dependency là gì?

**Runtime dependency** là bất kỳ thành phần nào mà chương trình cần trong lúc khởi động hoặc thực hiện một chức năng. Dependency có thể nằm trong executable, được nạp từ filesystem, được cung cấp bởi OS, hoặc nằm ở một hệ thống khác.

Các nhóm thường gặp:

1. **Shared libraries:** thư viện dùng chung được loader nạp khi khởi động hoặc trong lúc chạy.
2. **Runtime support libraries:** thành phần hỗ trợ cấp phát bộ nhớ, xử lý exception, threading, startup/shutdown hoặc chức năng thư viện chuẩn.
3. **OS interfaces:** system call, system library, service manager, IPC và các dịch vụ nền của hệ điều hành.
4. **Drivers và thiết bị:** driver đồ họa, âm thanh, network, storage, USB hoặc thiết bị chuyên dụng.
5. **Runtime data:** certificate bundle, timezone data, locale data, model, schema, plugin, configuration và file resource.
6. **External services:** DNS, database, message broker, authentication provider, API hoặc object storage.
7. **Platform facilities:** GPU runtime, cryptographic provider, container runtime hoặc hypervisor interface.

### 2.1. Dependency không nhất thiết là file thư viện

Một ứng dụng có thể khởi động thành công nhưng vẫn không hoạt động nếu database chưa sẵn sàng, certificate bundle thiếu, DNS không phân giải được hoặc driver không hỗ trợ thiết bị. Những thành phần này là dependency trong vận hành dù không được linker ghi vào danh sách shared library.

### 2.2. Dependency có thể là bắt buộc hoặc tùy chọn

- **Bắt buộc khi startup:** thiếu thì process không thể khởi động hoặc không thể đạt readiness.
- **Bắt buộc theo tính năng:** process khởi động được, nhưng chức năng tương ứng thất bại nếu dependency không có.
- **Tùy chọn:** chương trình có thể chạy với chế độ hoặc tính năng giảm đi.
- **Tùy môi trường:** chỉ cần trên một OS, thiết bị, plugin hoặc deployment profile nhất định.

Phân loại này hữu ích khi thiết kế startup check, readiness và thông báo lỗi.

## 3. Static linking, dynamic linking và dynamic loading

Các thuật ngữ này mô tả cách executable tìm và sử dụng mã thư viện.

| Cơ chế | Mã thư viện được cung cấp thế nào? | Thời điểm liên kết/nạp |
|---|---|---|
| Static linking | Object code từ static library được đưa vào executable | Chủ yếu tại build/link time |
| Dynamic linking | Executable tham chiếu shared library bên ngoài | Thường được loader xử lý khi process khởi động |
| Dynamic loading | Chương trình chủ động yêu cầu nạp module/library | Có thể diễn ra trong lúc chạy |

### 3.1. Static linking

Với static linking, linker đưa phần mã cần thiết từ static library vào executable. Máy đích không cần có đúng file static library gốc để chạy executable đó.

Tuy nhiên, static linking chỉ giải quyết những thành phần đã được đưa vào binary. Nó không tự đóng gói:

- Kernel và system call interface.
- Driver hoặc thiết bị.
- File cấu hình và dữ liệu runtime.
- Plugin được nạp sau.
- Dịch vụ bên ngoài.
- Những shared library mà binary hoặc module khác vẫn tham chiếu.

### 3.2. Dynamic linking

Với dynamic linking, executable chứa thông tin về shared library cần thiết. Loader tìm library phù hợp, ánh xạ vào process và thực hiện symbol resolution/relocation theo nền tảng.

Ưu điểm có thể gồm giảm kích thước binary, chia sẻ code giữa nhiều process và cập nhật library độc lập. Đổi lại, deployment phải cung cấp library tương thích và loader phải tìm thấy nó.

### 3.3. Dynamic loading

Ứng dụng có thể nạp plugin hoặc module sau khi đã khởi động. Ví dụ:

- Module xử lý định dạng file.
- Plugin tích hợp.
- Backend database.
- Driver hoặc provider được chọn theo cấu hình.
- Extension do bên thứ ba cung cấp.

Dependency kiểu này có thể không xuất hiện trong danh sách thư viện được nạp ngay khi process khởi động. Lỗi chỉ xuất hiện khi người dùng bật tính năng hoặc ứng dụng yêu cầu module đó.

### 3.4. Static linking không đồng nghĩa static executable tuyệt đối

Một binary có thể liên kết static với một số thư viện nhưng vẫn dynamic link với thư viện khác. Một executable cũng có thể cần dynamic loader hoặc system library tùy cách build. Cần kiểm tra binary artifact thực tế thay vì suy ra từ nhãn “static”.

## 4. Dynamic linker/loader làm gì?

Dynamic linker/loader là thành phần của nền tảng chịu trách nhiệm đưa executable và các shared library cần thiết vào không gian địa chỉ của process, rồi chuẩn bị các tham chiếu symbol để mã có thể chạy.

Quy trình khái quát:

1. OS nhận diện định dạng executable.
2. Loader đọc metadata về interpreter hoặc dynamic linker nếu binary yêu cầu.
3. Dynamic linker tìm các shared library phụ thuộc.
4. Các library được ánh xạ vào process.
5. Symbol được phân giải và relocation được thực hiện.
6. Một số initialization routine được gọi theo quy tắc nền tảng.
7. Control được chuyển tới entry point của chương trình.

~~~mermaid
flowchart TD
    A["OS nhận yêu cầu chạy executable"] --> B["Đọc binary format và metadata"]
    B --> C{"Có dynamic dependencies?"}
    C -- "Có" --> D["Dynamic linker tìm shared libraries"]
    D --> E["Load libraries và resolve symbols"]
    C -- "Không" --> F["Chuẩn bị executable theo định dạng"]
    E --> G["Relocation / initialization"]
    F --> G
    G --> H["Chuyển tới entry point"]
    H --> I["Process thực thi"]
~~~

Sơ đồ là mô hình khái quát. Thứ tự và thành phần cụ thể khác giữa ELF/Linux, PE/Windows, Mach-O/macOS và các nền tảng khác.

### 4.1. Thiếu library có thể làm process không khởi động

Nếu một shared library bắt buộc không tìm thấy, loader có thể dừng quá trình khởi động và báo lỗi. Application code có thể chưa chạy tới entry point, vì vậy log ứng dụng chưa chắc tồn tại.

### 4.2. Tìm thấy library chưa chắc dùng được

Library có thể tồn tại nhưng:

- Sai kiến trúc CPU.
- Sai binary format.
- Thiếu symbol mà executable yêu cầu.
- Symbol version không tương thích.
- ABI hoặc calling convention không khớp.
- Phụ thuộc bắc cầu của library lại bị thiếu.

Do đó, kiểm tra tên file tồn tại là chưa đủ.

### 4.3. Dependency bắc cầu

Executable có thể phụ thuộc library A; library A lại phụ thuộc B và C. Nếu B thiếu, ứng dụng vẫn thất bại dù A có mặt. Cần kiểm tra toàn bộ dependency graph mà loader thực sự cần.

## 5. Library search path và môi trường tìm kiếm

Loader cần quy tắc để tìm shared library. Nguồn tìm kiếm có thể gồm:

- Metadata/path được ghi trong executable.
- Thư mục hệ thống mặc định.
- Cấu hình linker cache hoặc loader configuration.
- Search path theo cơ chế riêng của executable.
- Environment variables được nền tảng hỗ trợ.
- Vị trí cài đặt hoặc application bundle.

### 5.1. Mỗi OS có quy tắc riêng

Ví dụ:

- ELF trên Linux có thể dùng **DT_NEEDED**, **RPATH/RUNPATH**, loader cache và các biến môi trường liên quan.
- Windows dùng cơ chế tìm DLL theo quy tắc của loader, application directory, system locations và một số cấu hình tìm kiếm.
- macOS dùng install name và các cơ chế như **@rpath**, **@loader_path** hoặc **@executable_path**.

Đây là ví dụ theo nền tảng; không nên áp dụng search rule của một OS cho OS khác.

### 5.2. Search path là một phần của deployment contract

Nếu binary được build với giả định library nằm trong một thư mục nhưng gói triển khai đặt ở nơi khác, loader có thể không tìm thấy dependency. Cần quy định rõ thư mục cài đặt, relative path, application bundle hoặc image layout.

### 5.3. Search path có thể tạo rủi ro bảo mật

Nếu loader tìm library trong một thư mục mà người không đáng tin có thể ghi, executable có thể nạp nhầm mã. Cần bảo vệ quyền ghi của thư mục, tránh search path mơ hồ và tuân thủ cơ chế an toàn của OS.

## 6. ABI: vì sao thư viện đúng tên vẫn không tương thích?

**ABI (Application Binary Interface)** quy định cách các thành phần đã biên dịch tương tác ở mức nhị phân. ABI có thể bao gồm:

- Calling convention và cách truyền tham số.
- Cách trả về giá trị.
- Register usage và stack layout.
- Data type size, alignment và structure layout.
- Symbol naming/mangling và symbol version.
- Quy tắc exception/unwinding.
- Quy tắc cấp phát/giải phóng bộ nhớ qua boundary.
- Quy ước tương tác với OS và thư viện nền tảng.

Hai thành phần có thể cùng dùng một ngôn ngữ hoặc cùng tên API nhưng không tương thích ABI nếu build cho nền tảng, compiler/runtime ABI hoặc phiên bản khác nhau.

### 6.1. API và ABI khác nhau

- **API** mô tả giao diện ở mức source hoặc contract mà lập trình viên sử dụng.
- **ABI** mô tả cách binary gọi và trao đổi dữ liệu khi đã biên dịch.

API không đổi chưa chắc ABI không đổi. Một thay đổi layout của structure, calling convention hoặc symbol export có thể phá binary compatibility dù tên hàm vẫn giống.

### 6.2. ABI phụ thuộc target

ABI có thể khác theo:

- OS và kiến trúc CPU.
- Toolchain và compiler options.
- Runtime/library implementation.
- Phiên bản nền tảng.
- Kiểu dữ liệu và quy tắc alignment.

Một binary x86-64 Linux không tự động tương thích với ARM64 Linux hoặc x86-64 Windows.

### 6.3. Memory ownership qua ABI boundary

Nếu một module cấp phát memory và module khác giải phóng, hai bên phải dùng allocator và quy tắc ownership tương thích. Trộn allocator/runtime khác nhau có thể gây corruption hoặc lỗi khó tái hiện. Contract nên quy định bên nào cấp phát, bên nào giải phóng và API nào dùng để cleanup.

## 7. Runtime support library vẫn có thể cần trong chương trình native

Một native executable có thể cần các thành phần hỗ trợ cho những thao tác cơ bản:

- Khởi tạo process và thư viện.
- Cấp phát/giải phóng memory.
- Xử lý exception hoặc stack unwinding.
- Threading và synchronization.
- I/O, formatting và locale.
- Cryptography hoặc compression.
- Startup/termination routine.
- Runtime metadata hoặc instrumentation.

Những chức năng này có thể nằm trong static library, shared library, OS API hoặc được compiler/runtime tích hợp vào binary.

### 7.1. Không phải mọi chương trình đều cần cùng runtime library

Một executable tối giản có thể chỉ dùng một tập system interface nhỏ. Một ứng dụng lớn có thể cần nhiều thư viện support. Dependency thực tế phụ thuộc code path, build flags, compiler/toolchain và cách đóng gói.

### 7.2. Runtime support không nhất thiết là managed VM

Một thư viện hỗ trợ memory allocation, exception, threading hoặc startup routine vẫn là runtime support dù chương trình chạy native machine code và không có virtual machine riêng.

### 7.3. Static runtime support vẫn có nguồn gốc và version

Nếu runtime support được link static vào binary, mã đó đã nằm trong executable. Việc cập nhật thường cần rebuild/relink ứng dụng hoặc phát hành binary mới. Điều này khác với cập nhật shared library độc lập trên máy đích.

## 8. OS API, system call và kernel services

Native code không chạy trong khoảng trống. Process thường tương tác với hệ điều hành qua API và system call để sử dụng tài nguyên.

Ví dụ dịch vụ:

- Tạo process/thread và scheduling.
- Virtual memory và memory mapping.
- File, directory và filesystem.
- Socket, network và IPC.
- Timer, clock và signal/event.
- Permission, identity và security policy.
- Device access và I/O.

### 8.1. System library và system call không phải một khái niệm

Ứng dụng thường gọi API từ system library. Library có thể xử lý logic ở user space rồi gọi system call khi cần kernel thực hiện thao tác đặc quyền.

Ví dụ, một hàm file I/O có thể bao gồm buffering ở user space và system calls để đọc/ghi file. Vì vậy, “dùng system library” và “gọi system call” là hai tầng liên quan nhưng khác nhau.

### 8.2. Kernel version và system interface

Binary có thể yêu cầu một system call hoặc kernel feature không có trên kernel cũ. Khi đó, chương trình có thể không khởi động hoặc một tính năng chỉ thất bại khi được gọi.

### 8.3. Quyền và policy cũng là dependency

File tồn tại nhưng process không có quyền đọc; socket tồn tại nhưng policy chặn kết nối; device có mặt nhưng container không được phép truy cập. Dependency hiện diện về mặt vật lý không có nghĩa process có thể sử dụng.

## 9. Driver và thiết bị phần cứng

Chương trình native có thể cần driver hoặc runtime hỗ trợ thiết bị để sử dụng GPU, audio, camera, storage, network adapter hoặc thiết bị chuyên dụng.

### 9.1. Driver thường thuộc phạm vi nền tảng

Ứng dụng có thể gọi API user-space của vendor hoặc OS; driver kernel hoặc service nền thực hiện phần giao tiếp thiết bị. Một số nền tảng còn cần user-space driver/runtime riêng.

### 9.2. GPU là ví dụ nhiều tầng

Một ứng dụng dùng GPU có thể cần:

- GPU phần cứng phù hợp.
- Kernel driver.
- User-space driver.
- Compute/graphics runtime.
- Thư viện toán hoặc compiler/runtime cho kernel.
- Device firmware và quyền truy cập thiết bị.

Thiếu một tầng có thể khiến ứng dụng không phát hiện GPU hoặc chỉ chuyển sang CPU fallback.

### 9.3. Thiết bị có mặt không bảo đảm tương thích

Cần kiểm tra model, capability, driver version, firmware, runtime version và quyền truy cập. Một API tồn tại trên máy phát triển chưa chắc được hỗ trợ trên mọi máy triển khai.

## 10. Plugin và module nạp lúc chạy

Plugin là dependency được chọn hoặc nạp theo cấu hình trong lúc process đang hoạt động. Chúng có thể mở rộng tính năng nhưng làm tăng số trạng thái cần quản lý.

### 10.1. Plugin có thể không xuất hiện khi kiểm tra executable ban đầu

Executable có thể chỉ chứa tên hoặc quy tắc tìm plugin. Library thực tế chỉ được nạp khi:

- Người dùng bật tính năng.
- Một file có định dạng đặc biệt được mở.
- Cấu hình chọn backend.
- Một thiết bị được phát hiện.
- Một event kích hoạt extension.

### 10.2. Plugin cần tương thích ABI

Plugin thường phải khớp ABI, interface version, kiến trúc, calling convention và quy tắc ownership với host. Cần có version negotiation hoặc plugin contract rõ ràng.

### 10.3. Plugin lỗi có thể làm hỏng host

Nếu plugin chạy trong cùng process, lỗi memory hoặc crash có thể ảnh hưởng toàn bộ ứng dụng. Khi cần mức cô lập cao hơn, có thể chạy extension trong process riêng và giao tiếp qua IPC/protocol được kiểm soát.

### 10.4. Không nạp plugin từ vị trí không đáng tin

Kiểm soát nguồn plugin, chữ ký/integrity nếu có, quyền ghi thư mục và chính sách cập nhật. Dynamic loading là một ranh giới thực thi mã, không chỉ là thao tác đọc file.

## 11. Runtime data: file cấu hình, chứng thư và dữ liệu nền

Một executable có thể không cần thêm thư viện nhưng vẫn không hoạt động nếu thiếu dữ liệu mà chương trình cần khi chạy.

Ví dụ:

- Configuration file và policy.
- Certificate authority bundle.
- Timezone database.
- Locale/Unicode data.
- Schema, template và static assets.
- Model hoặc lookup table.
- Plugin manifest.
- Database migration hoặc query metadata.
- File từ điển, rule set hoặc dữ liệu cập nhật.

### 11.1. Certificate bundle

Một client HTTPS thường cần trust store hoặc certificate bundle để xác minh chứng thư của server. Binary có thể khởi động bình thường nhưng kết nối TLS thất bại nếu trust store thiếu, sai đường dẫn hoặc quá cũ.

### 11.2. Timezone và locale data

Thư viện có thể cung cấp API định dạng ngày/giờ, nhưng cần data package để biết quy tắc vùng miền, DST hoặc locale. Thiếu data có thể làm format sai hoặc không resolve được timezone.

### 11.3. Configuration là dependency có thể thay đổi

File cấu hình có thể quyết định endpoint, plugin, feature flag, path hoặc credential provider. Cần xác định nguồn, schema, quyền truy cập, validation và hành vi khi thiếu hoặc sai cấu hình.

### 11.4. Không nhầm data dependency với code dependency

Shared library cung cấp mã thực thi; certificate bundle hoặc timezone database cung cấp dữ liệu. Cả hai đều cần khi chạy nhưng cách versioning, cập nhật và kiểm tra khác nhau.

## 12. Dịch vụ bên ngoài cũng là runtime dependency

Một chương trình có thể cần dịch vụ khác để hoàn tất operation:

- DNS resolver.
- Database.
- Message broker.
- Authentication/identity provider.
- HTTP API.
- Object/file storage.
- License server.
- Secret manager.
- Telemetry collector.

### 12.1. Process có thể khởi động khi dependency chưa sẵn sàng

Nhiều ứng dụng chỉ kết nối dependency khi request đầu tiên tới. Vì vậy process start thành công không chứng minh toàn bộ hệ thống đã sẵn sàng.

### 12.2. Dependency có nhiều trạng thái

Một dependency có thể:

- Không phân giải được tên.
- Không thiết lập được network connection.
- TLS/authentication thất bại.
- Kết nối được nhưng operation chậm.
- Từ chối request do quota hoặc policy.
- Mất kết nối tạm thời.

Readiness check cần phản ánh đúng dependency nào thực sự bắt buộc để phục vụ traffic.

### 12.3. Timeout, retry và circuit breaker

Dependency ngoài process có latency và failure độc lập. Ứng dụng cần timeout, retry có giới hạn, backoff, idempotency và cơ chế degraded mode phù hợp. Retry vô hạn có thể biến một dependency chậm thành overload lan truyền.

### 12.4. Không phải dependency nào cũng nên chặn startup

Một dịch vụ telemetry có thể là optional; database chính có thể là bắt buộc. Phân loại dependency giúp quyết định process nên fail-fast, chờ readiness hay chạy với tính năng giảm đi.

## 13. Build-time dependency khác runtime dependency

Một số thành phần chỉ cần khi biên dịch hoặc đóng gói; một số thành phần cần khi executable chạy.

| Loại | Khi cần | Ví dụ |
|---|---|---|
| Build dependency | Build/compile/link | Compiler, linker, header, static archive |
| Test dependency | Chạy test/validation | Test framework, mock server, fixture |
| Packaging dependency | Tạo image/package | Package manager, bundler, signing tool |
| Runtime dependency | Khởi động hoặc thực thi chức năng | Shared library, certificate data, database |
| Optional runtime dependency | Chỉ khi bật tính năng | Plugin, GPU backend, export module |

### 13.1. Build thành công không chứng minh runtime environment đầy đủ

Build machine có thể có mọi thư viện và tool cần thiết. Binary sau đó được chuyển sang một máy sạch không có shared library hoặc data file tương ứng. Build pipeline nên kiểm tra artifact trong môi trường gần với deployment target.

### 13.2. Không đóng gói compiler chỉ vì cần runtime

Compiler, linker và build tools thường không cần có trên máy production nếu binary đã được build hoàn chỉnh. Nhưng runtime support library hoặc system library mà binary tham chiếu có thể vẫn cần.

### 13.3. Dependency manifest nên phân loại theo phase

Manifest tốt nên cho biết dependency nào cần ở build, test, package, startup và từng feature runtime. Điều này giúp giảm image size mà không bỏ sót thành phần cần thiết.

## 14. Static linking có làm chương trình độc lập hoàn toàn không?

Static linking có thể giảm dependency tới shared library user-space, nhưng không loại bỏ mọi dependency.

### 14.1. Những dependency vẫn còn

- Kernel và system call interface.
- Quyền, filesystem và device access.
- DNS resolver configuration và network environment.
- Certificate trust store nếu chương trình dùng TLS theo cấu hình hệ thống.
- Timezone/locale data nếu ứng dụng cần.
- Plugin/module được nạp động.
- Database, API hoặc dịch vụ bên ngoài.
- Driver và firmware của thiết bị.

### 14.2. Có thể nhúng dữ liệu hoặc library vào binary

Ứng dụng có thể bundle certificate, timezone data, asset hoặc thư viện vào executable. Điều đó chuyển dependency từ file bên ngoài thành dữ liệu/mã nằm trong binary, nhưng vẫn cần cập nhật binary khi nội dung đó thay đổi.

### 14.3. Static linking có trade-off

- Binary lớn hơn.
- Nhiều process có thể chứa bản sao code thay vì chia sẻ một library mapping.
- Security update của thư viện có thể yêu cầu rebuild và redeploy ứng dụng.
- License/redistribution terms có thể khác.
- Một số library hoặc platform interface không hỗ trợ static link theo cách mong muốn.

Không nên coi static linking là mặc định tốt hơn dynamic linking. Cần chọn theo mục tiêu triển khai, cập nhật, footprint và compatibility.

## 15. Container không tự mang theo toàn bộ runtime dependency

Container image đóng gói filesystem và metadata cần thiết cho container, nhưng process vẫn dùng kernel của host và có thể phụ thuộc tài nguyên hoặc dịch vụ bên ngoài.

### 15.1. Container thường mang theo gì?

Image có thể chứa:

- Executable.
- Shared libraries.
- Runtime support.
- Certificate/locale/timezone data.
- Configuration mặc định.
- Plugin và resource.

Những gì được đưa vào phụ thuộc Dockerfile/build process hoặc cơ chế đóng gói tương đương.

### 15.2. Container vẫn dùng kernel host

Container không mang một kernel riêng theo mô hình thông thường. System call được xử lý bởi kernel host, và compatibility phụ thuộc kernel feature, architecture, namespace, cgroup và security policy.

### 15.3. Một số dependency nằm ngoài image

- GPU/device driver trên host.
- Mounted secret/config volume.
- DNS và network.
- Database/API.
- Kernel module.
- Runtime socket hoặc host service.

Vì vậy, image chạy được trên node này chưa chắc chạy được trên node khác nếu capability hoặc host dependency khác nhau.

### 15.4. Minimal image cần được kiểm thử thực tế

Image nhỏ có thể thiếu shell, certificate bundle, timezone data, shared library hoặc user/group metadata mà ứng dụng giả định có sẵn. Cần kiểm tra đúng chức năng và dependency, không chỉ kiểm tra binary có thể được execute.

## 16. Compatibility: kiến trúc, OS, ABI và phiên bản thư viện

Để binary hoạt động, nhiều lớp compatibility phải khớp.

### 16.1. CPU architecture

Binary phải được tạo cho kiến trúc phù hợp hoặc chạy qua một cơ chế translation/emulation được hỗ trợ. Không thể suy ra tương thích chỉ từ việc hai máy cùng là máy tính 64-bit.

### 16.2. Executable format và OS

ELF, PE và Mach-O là những định dạng khác nhau. Loader của OS phải hiểu định dạng và metadata tương ứng.

### 16.3. ABI và symbol version

Shared library có thể cùng tên nhưng export symbol/version khác. Binary cần symbol mà library thực tế cung cấp với ABI tương thích.

### 16.4. Library version và compatibility policy

Một số library duy trì backward ABI compatibility; một số thay đổi ABI giữa major version hoặc build configuration. Không nên chỉ pin theo tên package chung mà cần biết contract/version range.

### 16.5. libc và nền tảng user-space

Trên Linux, binary được build dựa trên một user-space ABI/libc cụ thể có thể không chạy trên môi trường dùng libc khác hoặc phiên bản cũ hơn nếu thiếu symbol cần thiết. Ví dụ, binary build với glibc có thể không chạy nguyên trạng trên môi trường chỉ cung cấp musl. Cần build cho target phù hợp hoặc đóng gói theo chiến lược được hỗ trợ.

## 17. Đóng gói và triển khai dependency

Một gói triển khai tốt phải mô tả rõ dependency nào được bundle, dependency nào do OS cung cấp và dependency nào do hạ tầng vận hành cung cấp.

### 17.1. Application bundle

Có thể đóng gói executable cùng:

- Shared libraries riêng của ứng dụng.
- Plugin được phê duyệt.
- Resource/data file.
- Configuration template.
- Runtime support cần thiết.

Không nên sao chép tùy tiện thư viện hệ thống vào thư mục ứng dụng nếu nền tảng yêu cầu dùng bản system-managed hoặc có ràng buộc ABI/security.

### 17.2. OS package manager

Package manager có thể khai báo dependency package và version range để cài đặt đúng thư viện hệ thống. Điều này giúp quản lý cập nhật và dependency graph, nhưng cần repository phù hợp và kiểm soát version.

### 17.3. Container image

Image nên pin base image và package version theo chiến lược cập nhật. Build sạch giúp phát hiện dependency bị thiếu mà máy phát triển vô tình cung cấp.

### 17.4. Reproducible deployment

Ghi nhận:

- Binary hash/version.
- Target architecture và OS.
- Library/runtime versions.
- Image/package digest.
- Configuration schema/version.
- Runtime data package version.
- External service contract/version nếu có.

Thông tin này giúp tái hiện lỗi và xác định thay đổi dependency giữa các lần triển khai.

## 18. Chẩn đoán lỗi dependency khi chạy

Khi native program không chạy trên một môi trường, nên phân loại lỗi theo tầng.

### 18.1. Không thể execute binary

Nguyên nhân có thể:

- Sai architecture.
- Sai executable format.
- Thiếu interpreter/dynamic loader được khai báo.
- Permission hoặc mount policy không cho execute.
- Binary cần kernel feature không có.

### 18.2. Loader báo thiếu shared library

Kiểm tra:

- Danh sách dependency trực tiếp.
- Dependency bắc cầu.
- Library search path.
- Library có đúng architecture không.
- Image/package có chứa library cần thiết không.

### 18.3. Loader tìm thấy library nhưng thiếu symbol

Kiểm tra symbol name/version, ABI compatibility, library version, build options và dependency chain. Không nên giải quyết bằng cách đổi tên file library để đánh lừa loader.

### 18.4. Process chạy nhưng feature thất bại

Kiểm tra dependency được nạp lazy hoặc dynamic loading, file data, plugin, quyền thiết bị, environment/config và dịch vụ bên ngoài.

### 18.5. Một số công cụ kiểm tra

Tùy nền tảng, có thể dùng:

- Công cụ liệt kê dependency của executable.
- Loader diagnostics hoặc trace.
- Process/module inspection.
- Package manager dependency query.
- System call tracing.
- Log của service manager/container runtime.
- Health check và network diagnostics.

Ví dụ trên Linux có thể gặp **readelf**, **objdump**, **ldd** hoặc **strace**; trên Windows có thể dùng công cụ kiểm tra PE/DLL và process module; trên macOS có công cụ kiểm tra Mach-O và dynamic library. Cần chọn công cụ phù hợp và lưu ý một số công cụ phân tích dependency có thể thực thi hoặc nạp artifact trong một số chế độ.

## 19. Quy trình lập inventory runtime dependency

Một inventory có thể được lập theo các bước:

1. Xác định target OS, architecture và deployment model.
2. Kiểm tra binary format và dynamic dependencies.
3. Kiểm tra dependency bắc cầu của từng shared library.
4. Liệt kê module được nạp động theo feature/configuration.
5. Xác định runtime support và system libraries.
6. Ghi OS/kernel feature và quyền cần thiết.
7. Liệt kê driver/device capability nếu có.
8. Liệt kê config, certificate, locale/timezone data và asset.
9. Liệt kê external services, endpoint, authentication và network requirement.
10. Phân loại dependency bắt buộc, optional và feature-specific.
11. Xác định owner, version policy, source và cách cập nhật.
12. Kiểm thử trên môi trường sạch gần với production target.

### 19.1. Ví dụ dependency manifest

| Dependency | Nhóm | Thời điểm cần | Cung cấp bởi |
|---|---|---|---|
| C runtime/shared library | Shared/system library | Startup | OS package |
| TLS library | Shared library | Startup hoặc khi kết nối | Application bundle/OS |
| CA certificate bundle | Runtime data | Khi xác minh TLS | OS package hoặc managed volume |
| Timezone database | Runtime data | Khi format/chuyển đổi timezone | OS package hoặc app bundle |
| GPU driver | Driver/platform | Khi dùng GPU | Host platform |
| Database | External service | Khi truy cập dữ liệu | Hạ tầng |
| Plugin xử lý định dạng | Dynamic module | Khi dùng tính năng tương ứng | Application package |

Đây là manifest minh họa; ứng dụng thực tế cần ghi tên, version, scope và policy cụ thể.

## 20. Ví dụ tổng hợp: native service triển khai lên container tối giản

Một service được build thành native executable. Trên máy phát triển, chương trình chạy bình thường. Khi đưa vào container image tối giản, process khởi động nhưng request HTTPS tới API đối tác thất bại; một tính năng xuất báo cáo cũng không hoạt động.

### 20.1. Các giả thuyết ban đầu

- Binary thiếu shared library trong image.
- TLS library có mặt nhưng CA certificate bundle thiếu.
- Plugin xuất báo cáo không được copy vào image.
- Timezone data thiếu khiến timestamp trong báo cáo sai.
- Container không có quyền hoặc network route tới endpoint.

### 20.2. Điều tra theo từng tầng

1. Xác nhận binary architecture và executable format phù hợp image.
2. Kiểm tra dynamic dependencies và dependency bắc cầu.
3. Kiểm tra loader path và version library.
4. Kiểm tra CA bundle và đường dẫn trust store.
5. Kiểm tra plugin directory và ABI compatibility.
6. Kiểm tra timezone data package.
7. Kiểm tra DNS, network, credentials và external API availability.

### 20.3. Kết quả giả định

Binary và shared libraries đều hợp lệ. API HTTPS thất bại vì image không có CA bundle; tính năng báo cáo thất bại vì plugin bị bỏ khỏi package. Đây là hai runtime dependency khác nhau dù executable native vẫn khởi động được.

### 20.4. Cách khắc phục

- Thêm certificate bundle phù hợp và cập nhật theo policy.
- Đóng gói plugin đúng version/ABI.
- Thêm smoke test HTTPS và test tính năng báo cáo vào image validation.
- Ghi dependency manifest để image tối giản không bỏ sót data/module cần thiết.

Ví dụ cho thấy kiểm tra loader thành công mới xác nhận một phần dependency; vẫn cần test các code path và dịch vụ mà ứng dụng sử dụng.

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Native executable là chương trình độc lập hoàn toàn.” | Native mô tả cách thực thi; process vẫn có thể cần library, OS service, data và external service. |
| “Đã compile thành mã máy thì không cần runtime support.” | Mã native vẫn có thể dùng allocator, startup code, threading, exception hoặc thư viện chuẩn. |
| “Static linking loại bỏ mọi dependency.” | Nó chỉ đưa một số mã library vào binary; kernel, data, driver, plugin và service vẫn có thể cần. |
| “Dynamic linking và dynamic loading là một.” | Dynamic linking thường được loader xử lý khi khởi động; dynamic loading có thể nạp module theo yêu cầu lúc chạy. |
| “Library có đúng tên là đủ.” | Cần đúng architecture, binary format, ABI, symbol và version compatibility. |
| “Build thành công nghĩa là deploy sẽ chạy.” | Build host có thể có dependency mà target image/máy đích không có. |
| “Container chứa ứng dụng thì chứa cả hệ điều hành.” | Container thường dùng kernel host; image chỉ chứa filesystem và thành phần được đóng gói. |
| “Nếu process khởi động được thì mọi feature đều sẵn sàng.” | Plugin, data file hoặc external service có thể chỉ được dùng khi feature chạy. |
| “Certificate bundle là một phần của binary.” | Nó thường là runtime data được cung cấp riêng, trừ khi ứng dụng chủ động bundle. |
| “Shared library luôn được nạp ngay khi process start.” | Module/plugin có thể được dynamic load theo code path hoặc cấu hình. |
| “Static library cần có trên máy production.” | Mã từ static library thường đã được link vào executable; file archive gốc thường chỉ cần ở build time. |
| “Dependency chỉ là thư viện.” | Dependency còn gồm kernel feature, driver, config, data, permission và dịch vụ mạng. |
| “Tăng version library luôn sửa được lỗi thiếu symbol.” | Version mới có thể đổi ABI hoặc tạo dependency khác; phải kiểm tra compatibility. |
| “Có thể copy mọi thư viện từ máy phát triển vào production.” | Có thể sai ABI, license, security patch, architecture hoặc policy của nền tảng. |
| “Một binary chạy trên Linux thì chạy trên mọi Linux.” | Kernel, libc, loader, architecture và library version có thể khác. |

## 22. Ghi nhớ và áp dụng

Khi đánh giá khả năng chạy độc lập của một native program, hãy hỏi:

1. **Target:** Binary dành cho OS, CPU architecture và ABI nào?
2. **Linking:** Static, dynamic hay kết hợp? Có module được nạp động không?
3. **Loader:** Dynamic linker tìm library ở đâu? Dependency bắc cầu có đầy đủ không?
4. **Compatibility:** Library có đúng architecture, symbol version và ABI không?
5. **Runtime support:** Có cần allocator, threading, exception, startup hoặc system runtime library nào?
6. **OS/kernel:** Có cần system call, kernel feature, permission hoặc service nền nào?
7. **Device:** Có driver, firmware, GPU runtime hoặc quyền truy cập thiết bị không?
8. **Data:** Certificate, timezone, locale, config, schema, model và asset được cung cấp từ đâu?
9. **External services:** DNS, database, API, broker và identity provider có sẵn sàng không?
10. **Packaging:** Thành phần nào được bundle, thành phần nào do OS/host/hạ tầng cung cấp?
11. **Lifecycle:** Dependency được version, cập nhật, vá bảo mật và rollback thế nào?
12. **Verification:** Đã kiểm thử trên image/máy sạch, đúng target và qua các feature path quan trọng chưa?

**Native** có nghĩa chương trình được thực thi theo binary/machine interface của nền tảng đích; nó không khẳng định chương trình tự chứa mọi dependency. **Static linking** có thể đưa mã thư viện vào executable nhưng không loại bỏ nhu cầu về kernel, driver, dữ liệu và dịch vụ. **Dynamic linking/loading** cần loader, search path và ABI tương thích. Muốn triển khai đáng tin cậy, phải lập inventory cho cả thư viện, OS, runtime support, dữ liệu và dịch vụ mà chương trình thực sự cần.

Trong **RUNTIME_FUNDAMENTALS**, runtime là môi trường thực thi chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ. Hiểu đúng dependency của native program giúp đóng gói đầy đủ, chọn nền tảng tương thích, cập nhật thư viện an toàn và chẩn đoán lỗi triển khai theo đúng tầng — thay vì suy luận rằng mã máy đồng nghĩa với không cần hỗ trợ khi chạy.
