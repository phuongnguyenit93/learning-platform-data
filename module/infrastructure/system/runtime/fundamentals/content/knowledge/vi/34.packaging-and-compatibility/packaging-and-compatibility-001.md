# Thành phần cần có để một tạo tác chạy được trên máy đích

## 1. Vì sao tạo tác chạy được trên máy build chưa chắc chạy được trên máy đích?

Một chương trình có thể biên dịch thành công trên máy phát triển nhưng thất bại khi được chuyển sang máy khác. Máy build có sẵn thư viện, runtime, công cụ, biến môi trường, chứng chỉ, quyền truy cập và cấu hình mà máy đích không có. Tệp thực thi có thể tồn tại đầy đủ nhưng loader không tìm thấy thư viện động; runtime engine không đúng phiên bản; CPU không hỗ trợ instruction được sinh ra; file dữ liệu hoặc certificate store bị thiếu; hoặc tài khoản chạy chương trình không có quyền cần thiết.

Vì vậy, một **tạo tác triển khai (deployable artifact)** không chỉ là một tệp executable. Nó là tập hợp những thành phần cần thiết để máy đích có thể nạp, khởi tạo và thực thi workload theo đúng hợp đồng đã định.

Tập hợp đó được gọi khái quát là **runtime closure**: toàn bộ thành phần trực tiếp và gián tiếp cần có tại thời điểm chạy, cùng những điều kiện môi trường mà chương trình phụ thuộc. Một phần closure có thể được đóng gói bên trong artifact; phần khác có thể được cung cấp bởi hệ điều hành, runtime cài sẵn, dịch vụ ngoài hoặc cấu hình của môi trường triển khai.

Ví dụ, một chương trình native có thể cần executable, dynamic libraries, loader, dữ liệu timezone và quyền đọc một thư mục. Một ứng dụng bytecode có thể cần bytecode package cùng runtime engine tương thích. Một container image có thể chứa application, user-space libraries và entrypoint nhưng vẫn dùng kernel của host. Một VM image thường bao gồm cả guest operating system và cấu hình thiết bị ảo.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này tập trung vào thành phần cần có để một tạo tác chạy được trên máy đích, từ binary, loader và runtime engine tới resource, cấu hình, quyền, hệ điều hành và dịch vụ bên ngoài.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt source code, build artifact, package và deployment unit.
2. Xác định runtime closure của một tạo tác.
3. Phân biệt build-time dependency và runtime dependency.
4. So sánh gói native, static, dynamic, script/bytecode, application bundle, container và VM image.
5. Kiểm tra tương thích OS, CPU architecture, ABI, loader, kernel và runtime engine.
6. Xác định file, resource, cấu hình, quyền và dịch vụ cần thiết trên máy đích.
7. Thiết kế manifest, integrity check, signature và quy trình cài đặt/cập nhật.
8. Kiểm chứng package trong môi trường sạch tương tự máy đích.

## 2. Source, artifact, package và deployment unit

Các từ này mô tả những giai đoạn hoặc phạm vi khác nhau:

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Source** | Mã nguồn, định nghĩa, tài nguyên đầu vào và cấu hình dùng để tạo chương trình |
| **Build artifact** | Kết quả được tạo từ quá trình build, ví dụ executable, thư viện, bytecode hoặc file dữ liệu đã sinh |
| **Package** | Một hoặc nhiều artifact được sắp xếp, mô tả và phân phối theo định dạng nhất định |
| **Deployment unit** | Đơn vị được cài đặt, triển khai, khởi động hoặc rollback trên môi trường đích |
| **Runtime closure** | Toàn bộ thành phần và điều kiện cần thiết để workload thực thi đúng |

### 2.1. Một artifact có thể cần nhiều file

Executable có thể cần thư viện động, resource bundle, schema, file cấu hình mặc định và certificate. Nếu chỉ sao chép executable, package có thể thiếu các thành phần cần thiết.

### 2.2. Một package có thể chứa nhiều artifact

Package có thể bao gồm executable chính, helper process, plugin, service unit, migration script, tài liệu, file license và metadata.

### 2.3. Deployment unit có thể lớn hơn package

Để triển khai một dịch vụ, ngoài package ứng dụng còn có thể cần secret, cấu hình môi trường, network policy, volume, identity và dịch vụ phụ thuộc. Những thứ này thuộc deployment contract dù không nhất thiết nằm trong package.

### 2.4. Không nên nhầm package với runtime closure

Package có thể chỉ chứa phần ứng dụng và khai báo những thành phần máy đích phải cung cấp. Runtime closure là phạm vi đầy đủ hơn, bao gồm cả dependency bên ngoài và điều kiện thực thi.

## 3. Runtime closure: xác định mọi thứ cần thiết khi chạy

Runtime closure là tập hợp các thành phần mà workload cần để khởi động và thực hiện những capability đã cam kết. Có thể phân thành các nhóm:

1. **Executable/code:** binary, bytecode, script, module hoặc instruction image.
2. **Loader/runtime engine:** dynamic loader, interpreter, VM engine hoặc runtime host.
3. **Libraries/components:** thư viện native, module, plugin và dependency gián tiếp.
4. **Platform capabilities:** OS API, kernel feature, CPU instruction set, ABI và driver.
5. **Data/resources:** schema, template, model, locale, timezone, certificate và file tĩnh.
6. **Configuration:** tham số, endpoint, feature flag và policy không bí mật.
7. **Secrets/identity:** credential, certificate private key, token và quyền truy cập được cấp qua kênh an toàn.
8. **External services:** database, message broker, identity provider, DNS hoặc API khác.
9. **Execution conditions:** user/group, working directory, environment variables, filesystem layout, port và resource limits.

### 3.1. Direct và transitive runtime requirements

Chương trình có thể gọi trực tiếp thư viện A; A lại cần thư viện B. Nếu B không có trên máy đích, chương trình vẫn có thể thất bại dù dependency trực tiếp A đã được cài.

Tương tự, một thư viện có thể cần file dữ liệu hoặc service bên ngoài trong lúc chạy. Cần lần theo quan hệ gián tiếp tới điểm cuối, không chỉ xem danh sách package mà ứng dụng khai báo trực tiếp.

### 3.2. Closure theo capability

Không phải mọi capability đều cần toàn bộ dependency. Một chương trình có thể khởi động và cung cấp health endpoint mà chưa cần module xuất báo cáo. Nên mô tả closure theo từng capability:

- Closure bắt buộc để process khởi động.
- Closure cần để readiness đạt.
- Closure cần cho từng chức năng hoặc loại request.
- Closure chỉ cần trong tác vụ bảo trì hoặc cập nhật.

### 3.3. Closure có thể thay đổi theo cấu hình

Nếu bật plugin, backend hoặc định dạng bổ sung, tập dependency cần có có thể thay đổi. Package manifest hoặc deployment descriptor nên chỉ rõ các capability được bật và thành phần tương ứng.

### 3.4. Không nhất thiết đóng gói tất cả

Một dependency có thể được cung cấp bởi OS hoặc một service được quản trị riêng. Điều quan trọng là phải ghi rõ nguồn cung cấp, phiên bản/contract và cách kiểm tra, thay vì mặc định nó sẽ có mặt.

## 4. Build-time dependency và runtime dependency

Build-time dependency được dùng để tạo artifact. Runtime dependency cần thiết khi artifact thực thi. Một thành phần có thể thuộc cả hai nhóm nhưng không phải lúc nào cũng vậy.

| Thành phần | Build time | Runtime |
| --- | --- | --- |
| Compiler/linker | Thường cần | Thường không cần nếu mã đã được tạo |
| Build system/generator | Cần để tạo artifact | Chỉ cần nếu ứng dụng thực sự gọi nó khi chạy |
| Dynamic library | Có thể cần để link | Cần nếu binary còn tham chiếu động tới nó |
| Interpreter/VM engine | Có thể không cần khi build | Cần nếu artifact cần engine để thực thi |
| Schema compiler | Cần để sinh mã hoặc dữ liệu | Runtime có thể chỉ cần schema đã sinh hoặc vẫn cần schema gốc |
| Test framework | Cần cho kiểm thử | Thường không nằm trong production closure |
| Migration tool | Có thể cần trong pipeline | Cần ở giai đoạn triển khai nếu migration được chạy tại đích |

### 4.1. Build thành công không chứng minh runtime closure đầy đủ

Máy build có thể có thư viện trong system path, runtime mới hơn hoặc dữ liệu cấu hình cục bộ. Linker và test trên máy đó có thể thành công dù package không mang theo hoặc không khai báo các thành phần này.

### 4.2. Build artifact có thể chứa mã được tạo trước

Compiler, code generator và asset pipeline có thể tạo file cuối cùng để runtime không cần các công cụ build. Chỉ đưa tool vào package khi có lý do runtime thực sự cần.

### 4.3. Không đưa secret build vào artifact

Credential dùng để tải dependency hoặc ký artifact không được sao chép vào package cuối. Build-time secret phải tách khỏi runtime configuration và không xuất hiện trong image layer, log hoặc metadata phân phối.

## 5. Các hình thức đóng gói phổ biến

Không có một hình thức package phù hợp cho mọi workload. Lựa chọn phụ thuộc vào mức độ kiểm soát môi trường, tính di động, dung lượng, bảo mật và yêu cầu cập nhật.

| Hình thức | Nội dung điển hình | Điều máy đích vẫn cần |
| --- | --- | --- |
| Native executable | Mã máy và metadata cần thiết | OS, kiến trúc, ABI, loader và thư viện chưa được đóng gói |
| Dynamically linked package | Executable cùng một phần thư viện | Loader và các thư viện hệ thống/ngoài package |
| Statically linked executable | Mã ứng dụng và một số thư viện đã link tĩnh | Kernel, CPU, tài nguyên dữ liệu và các dịch vụ cần thiết |
| Script/bytecode package | Script, bytecode hoặc module | Interpreter/VM engine và runtime libraries tương thích |
| Application bundle | Executable, thư viện riêng và resources | OS/platform API, driver hoặc thành phần hệ thống còn thiếu |
| Container image | Application, user space, libraries và filesystem image | Kernel host tương thích, container runtime và quyền/capability |
| VM image | Guest OS, kernel, application và virtual disk | Hypervisor/virtualization platform và tài nguyên host |

## 6. Native executable và tương thích nền tảng

Native executable chứa instruction cho một kiến trúc CPU và một định dạng executable cụ thể. Để chạy được, máy đích phải hiểu định dạng file và cung cấp ABI/platform mà binary mong đợi.

### 6.1. OS và executable format

Các hệ điều hành có định dạng executable và quy tắc nạp khác nhau. Một binary được tạo cho một định dạng có thể không được loader của hệ điều hành khác nhận diện.

### 6.2. CPU architecture

Binary cho x86-64 không thể mặc định chạy trực tiếp trên ARM64. Có thể cần build riêng, translation layer hoặc emulator.

### 6.3. Instruction set feature

Ngay cả khi cùng architecture family, binary có thể dùng extension mà CPU đích không hỗ trợ. Ví dụ, một binary yêu cầu tập instruction mới hơn có thể lỗi illegal instruction trên CPU cũ.

### 6.4. Word size và data model

32-bit và 64-bit khác nhau về kích thước con trỏ, layout dữ liệu và ABI. Một thư viện 32-bit không nhất thiết được nạp vào process 64-bit.

### 6.5. Binary format không phải toàn bộ compatibility

Loader có thể nhận file nhưng chương trình vẫn lỗi do thiếu symbol, sai ABI, thiếu OS API hoặc resource. Kiểm tra định dạng chỉ là bước đầu.

## 7. ABI, libc và dynamic loader

ABI (Application Binary Interface) quy định cách các thành phần nhị phân tương tác: calling convention, register usage, data layout, symbol naming/resolution, object format và các quy ước liên quan.

### 7.1. API và ABI

- **API:** giao diện ở mức source hoặc contract lập trình.
- **ABI:** giao diện ở mức nhị phân giữa executable, thư viện và runtime.

Hai phiên bản có thể giữ API nhưng thay đổi ABI, khiến binary cũ không còn tương thích.

### 7.2. Dynamic loader

Khi khởi chạy binary liên kết động, loader tìm và nạp các shared library cần thiết, resolve symbol và chuẩn bị môi trường trước khi chuyển điều khiển tới entry point của chương trình.

### 7.3. Thiếu shared library

Nếu loader không tìm thấy một thư viện bắt buộc, chương trình có thể thất bại trước khi chạy tới mã khởi tạo của ứng dụng. Đây là lỗi deployment/runtime closure, không nhất thiết là lỗi logic trong chương trình.

### 7.4. Symbol versioning

Một binary có thể cần symbol hoặc symbol version cụ thể. Thư viện có cùng tên nhưng thiếu symbol tương ứng vẫn không tương thích.

### 7.5. libc và ABI hệ thống

Binary có thể phụ thuộc vào một họ libc hoặc mức symbol nhất định. Build trên hệ thống quá mới có thể tạo binary cần symbol mà máy đích cũ không cung cấp. Cần chọn baseline build phù hợp với nền tảng đích.

### 7.6. Search path và rủi ro bảo mật

Loader có thể tìm thư viện theo search path, cấu hình hệ thống hoặc vị trí tương đối. Search path không an toàn có thể khiến chương trình nạp nhầm thư viện do người khác kiểm soát. Cần giới hạn nguồn thư viện và tránh dựa vào thư mục ghi được tùy tiện.

## 8. Static linking và dynamic linking

Static linking đưa mã thư viện cần thiết vào binary hoặc artifact tại thời điểm link. Dynamic linking giữ tham chiếu tới thư viện sẽ được loader nạp khi chạy.

| Khía cạnh | Static linking | Dynamic linking |
| --- | --- | --- |
| Thư viện trong artifact | Nhiều mã được tích hợp trực tiếp | Một phần được cung cấp riêng |
| Kích thước binary | Có thể lớn hơn | Có thể nhỏ hơn |
| Dependency khi chạy | Giảm một số dependency thư viện | Cần loader và thư viện tương thích |
| Cập nhật thư viện | Thường cần rebuild/redeploy artifact | Có thể cập nhật thư viện riêng nếu ABI tương thích |
| Chia sẻ mã trong RAM | Có thể ít dùng chung theo cơ chế thư viện | OS có thể chia sẻ trang mã của shared library |
| Rủi ro tương thích | Vẫn phụ thuộc OS/ABI/kernel và dữ liệu | Phụ thuộc thêm phiên bản/symbol của thư viện |

### 8.1. Static linking không tạo ra package hoàn toàn độc lập

Binary link tĩnh vẫn cần CPU tương thích, kernel và các dịch vụ hệ điều hành. Nó có thể vẫn đọc timezone database, CA certificates, locale, DNS/NSS configuration hoặc resource bên ngoài.

### 8.2. Dynamic linking giảm trùng lặp nhưng tăng yêu cầu máy đích

Nhiều ứng dụng có thể dùng chung một thư viện hệ thống. Đổi lại, máy đích phải có phiên bản ABI tương thích và loader phải tìm đúng thư viện.

### 8.3. Bundling shared libraries

Package có thể mang theo shared libraries riêng trong thư mục ứng dụng. Cần kiểm soát search path và version để tránh xung đột với thư viện hệ thống hoặc ứng dụng khác.

### 8.4. Chọn baseline tương thích

Build trên nền tảng cũ hơn hoặc baseline ABI được hỗ trợ có thể giúp binary chạy trên nhiều máy mới hơn. Nhưng cần xác định chính sách hỗ trợ rõ và kiểm thử trên từng nền tảng mục tiêu.

## 9. Script, bytecode và runtime engine

Một package có thể chứa mã không phải native executable. Máy đích cần một engine hiểu định dạng và semantics của mã đó.

### 9.1. Script

Script có thể cần interpreter, module tìm kiếm, thư viện chuẩn, shell hoặc command-line utility. Shebang hoặc launcher có thể trỏ tới interpreter không tồn tại trên máy đích.

### 9.2. Bytecode

Bytecode cần runtime engine hoặc VM tương thích với phiên bản format, instruction set, metadata và thư viện runtime mà package sử dụng.

### 9.3. Runtime engine version

Engine quá cũ có thể không hiểu opcode hoặc metadata mới. Engine quá mới cũng có thể thay đổi hành vi hoặc loại bỏ capability cũ. Nên khai báo version range và kiểm thử contract thực tế.

### 9.4. Runtime libraries

Ngoài engine, package có thể cần runtime library cung cấp memory management, I/O, threading, cryptography, serialization hoặc các dịch vụ nền khác.

### 9.5. Engine có thể được đóng gói

Một ứng dụng có thể bundle engine riêng để kiểm soát phiên bản. Cách này giảm phụ thuộc cài đặt toàn máy nhưng làm package lớn hơn và tạo trách nhiệm cập nhật engine trong ứng dụng.

## 10. Runtime bootstrap và entrypoint

Ngay cả khi mọi file đã có mặt, hệ thống vẫn cần biết bắt đầu từ đâu và chuẩn bị môi trường thế nào.

Một luồng khởi động khái niệm:

~~~text
Operating system / container runtime
              |
              v
Resolve executable or entrypoint
              |
              v
Load runtime engine and libraries
              |
              v
Prepare environment and working directory
              |
              v
Load configuration and required resources
              |
              v
Initialize application components
              |
              v
Validate required capabilities
              |
              v
Start serving work
~~~

### 10.1. Entrypoint

Entrypoint xác định lệnh hoặc chương trình được chạy khi package/service/container bắt đầu. Entrypoint sai path, sai shell hoặc thiếu quyền execute có thể làm toàn bộ deployment thất bại.

### 10.2. Arguments và environment

Tham số dòng lệnh và environment variables có thể thay đổi endpoint, mode, feature flag hoặc đường dẫn resource. Cần mô tả biến bắt buộc, giá trị mặc định và cách xác thực.

### 10.3. Working directory

Ứng dụng dùng đường dẫn tương đối có thể hoạt động trên máy build nhưng thất bại khi working directory ở máy đích khác. Nên xác định rõ thư mục gốc ứng dụng và phân biệt path tương đối với path tuyệt đối.

### 10.4. User và quyền

Process có thể được chạy dưới user/group khác với người cài đặt. Cần xác định quyền đọc executable, thư viện, resource, ghi thư mục dữ liệu, tạo socket và bind port.

### 10.5. Signal và shutdown

Launcher hoặc service manager cần chuyển tín hiệu dừng đúng cách để ứng dụng có thể ngừng nhận request, hoàn tất/flush công việc và giải phóng tài nguyên. Wrapper script không nên nuốt signal hoặc để process con mồ côi.

## 11. File, resource và dữ liệu đi kèm

Runtime closure thường chứa các file không phải mã thực thi:

- Template, static assets và UI resources.
- Schema, mapping, model hoặc rule set.
- Locale, timezone và dữ liệu định dạng.
- CA certificate và trust store.
- File migration hoặc seed data.
- License notice và metadata.
- File mặc định để ứng dụng tạo cấu hình lần đầu.

### 11.1. Resource path

Ứng dụng nên xác định resource dựa trên vị trí cài đặt hoặc cơ chế resource resolver ổn định. Không nên giả định process luôn chạy từ thư mục source hoặc working directory của máy build.

### 11.2. File permission và ownership

Executable cần quyền đọc/thực thi; cấu hình có thể cần chỉ đọc; dữ liệu runtime cần quyền ghi phù hợp. Không nên cấp quyền ghi rộng cho toàn bộ thư mục cài đặt chỉ để ứng dụng có thể lưu log hoặc state.

### 11.3. Case sensitivity và filesystem semantics

Tên file có thể phân biệt chữ hoa/chữ thường trên nền tảng này nhưng không phân biệt trên nền tảng khác. Symlink, file locking, atomic rename, path length và permission semantics cũng có thể khác.

### 11.4. Line ending và encoding

Script hoặc file cấu hình có thể phụ thuộc line ending và encoding. Package cần bảo đảm định dạng file mà runtime/parser trên máy đích hỗ trợ.

### 11.5. Mutable data không nên trộn với immutable package

Log, database cục bộ, upload và cache thường cần vị trí lưu trữ có thể ghi. Nếu đặt chúng trong thư mục package bất biến hoặc container layer chỉ đọc, ứng dụng có thể lỗi khi chạy hoặc mất dữ liệu khi thay image.

## 12. Configuration, secret và identity

Cấu hình quyết định cách artifact hoạt động trong một môi trường cụ thể. Secret và identity quyết định chương trình được phép truy cập những gì.

### 12.1. Default configuration

Package có thể cung cấp cấu hình mặc định an toàn và tài liệu hóa các giá trị có thể thay đổi. Không nên đóng gói endpoint production, password hoặc token thật vào binary/image.

### 12.2. Environment-specific configuration

Endpoint, port, feature flag và resource path có thể khác giữa development, staging và production. Nên đưa cấu hình môi trường vào deployment system hoặc external configuration store.

### 12.3. Secret delivery

Credential nên được cấp qua secret manager, file mount có quyền hạn chế, OS credential store hoặc cơ chế identity tương ứng. Tránh ghi secret vào command line, log, image layer hoặc manifest công khai.

### 12.4. Identity và permission

Một package có thể chạy được nhưng không có quyền kết nối database, đọc certificate hoặc truy cập thiết bị. Cần kiểm tra cả khả năng tồn tại và quyền sử dụng.

### 12.5. Configuration validation

Nên kiểm tra cấu hình bắt buộc khi startup hoặc trước khi kích hoạt capability. Báo rõ key nào thiếu hoặc không hợp lệ mà không in giá trị secret.

## 13. OS API, kernel feature và driver

Binary có thể cần các dịch vụ do hệ điều hành hoặc kernel cung cấp. Các dịch vụ đó không nhất thiết được đóng gói cùng application.

Ví dụ:

- System call hoặc OS API có sẵn từ phiên bản hệ điều hành nhất định.
- Kernel feature như namespace, cgroup, filesystem hoặc network capability.
- Driver cho thiết bị hoặc accelerator.
- TLS provider, DNS resolver, NSS module hoặc certificate store.
- Service manager, logging facility hoặc IPC mechanism.

### 13.1. Kernel compatibility

Container image thường mang user space nhưng dùng kernel host. Nếu ứng dụng cần system call hoặc kernel feature không có trên host, container vẫn có thể không chạy dù image hoàn chỉnh.

### 13.2. Driver compatibility

Ứng dụng dùng GPU, camera, storage controller hoặc thiết bị đặc biệt cần driver tương thích với kernel, thiết bị và runtime user space. Package ứng dụng không thể tự bảo đảm driver host đã sẵn sàng.

### 13.3. Permission khác với capability

Kernel feature có thể tồn tại nhưng container/process không được cấp quyền sử dụng. Cần phân biệt unsupported, disabled và permission denied.

### 13.4. Minimum supported platform

Package nên khai báo hệ điều hành và phiên bản tối thiểu, kernel requirement, kiến trúc CPU và các feature đặc biệt. Chỉ ghi “Linux” hoặc “Windows” thường chưa đủ.

## 14. External service và network requirements

Một package có thể tự chứa đầy đủ mã nhưng vẫn cần dịch vụ bên ngoài để hoạt động.

Ví dụ:

- Database hoặc storage service.
- DNS và network route.
- Identity provider hoặc secret manager.
- Message broker.
- API của hệ thống khác.
- License server hoặc time service.

### 14.1. Service dependency là một phần deployment contract

Manifest triển khai cần mô tả endpoint logic, giao thức, xác thực, timeout và readiness condition. Không nhất thiết đóng gói service vào artifact ứng dụng.

### 14.2. Startup không đồng nghĩa dependency đã sẵn sàng

Một process có thể khởi động trước database. Cần xác định ứng dụng có thể ở trạng thái starting/degraded hay phải chờ dependency bắt buộc trước khi nhận traffic.

### 14.3. DNS, proxy và TLS

Máy đích có thể cần DNS, proxy, CA trust store, TLS protocol/cipher tương thích và route tới endpoint. Những điều kiện này thường không xuất hiện trong danh sách file của package.

### 14.4. Offline và air-gapped deployment

Nếu môi trường không có internet, mọi artifact và dependency cần được tải, xác minh và chuyển vào trước. Runtime không nên âm thầm tải package từ nguồn ngoài trong lần khởi động nếu deployment contract yêu cầu offline.

## 15. Container image: đóng gói user space, dùng kernel host

Container image thường gồm filesystem layers chứa application, runtime libraries, user-space tools và metadata để khởi chạy. Container runtime tạo namespace/cgroup và cấu hình process trên host.

### 15.1. Image không chứa kernel riêng

Container thông thường dùng kernel của host. Vì vậy, image cần tương thích với kernel và kiến trúc host; nó không thể tự mang một kernel khác rồi thay thế kernel host như một VM đầy đủ.

### 15.2. Base image

Base image cung cấp user space, package manager hoặc runtime libraries. Chọn base image ảnh hưởng libc, CA certificates, timezone data, shell, user account và kích thước.

### 15.3. Multi-stage build

Có thể dùng image build đầy đủ để tạo binary, sau đó copy chỉ runtime artifacts vào image cuối. Cách này giảm kích thước và tránh mang compiler/test tools vào production image.

### 15.4. Image layers và immutable deployment

Image thường được phân lớp và nhận diện bằng digest. Container instance có thể có writable layer tạm thời; dữ liệu cần tồn tại qua restart nên đặt ở volume hoặc storage ngoài.

### 15.5. Container vẫn cần host configuration

Port mapping, volume, secret, user namespace, capabilities, resource limit, DNS và network policy thường được cấu hình khi tạo container, không nằm trọn trong image.

## 16. VM image: đóng gói cả guest operating system

VM image có thể chứa virtual disk với guest OS, kernel, application, libraries và cấu hình hệ thống.

### 16.1. Guest kernel riêng

Khác container thông thường, VM khởi động guest operating system với kernel riêng. Hypervisor cung cấp CPU, RAM, firmware, disk và thiết bị ảo.

### 16.2. Hypervisor compatibility

VM image cần định dạng disk/configuration và loại thiết bị ảo mà hypervisor đích hỗ trợ. Firmware mode, virtual hardware version, CPU feature và boot configuration có thể ảnh hưởng khả năng khởi động.

### 16.3. Image không bao gồm mọi phụ thuộc bên ngoài

VM vẫn có thể cần network, DNS, external storage, identity service, secret, license hoặc driver passthrough từ host.

### 16.4. Image size và lifecycle

VM image có thể lớn và chứa state. Cần quản lý version, snapshot, patch guest OS, disk expansion, backup và rollback.

## 17. Relocatability và đường dẫn cài đặt

Một package relocatable có thể được đặt ở vị trí khác mà không cần build lại hoặc sửa nhiều cấu hình nội bộ.

### 17.1. Absolute path

Nếu binary hoặc config ghi cứng path của máy build, package có thể lỗi khi cài ở thư mục khác. Nên dùng install prefix, resource resolver hoặc path tương đối được xác định từ vị trí ứng dụng.

### 17.2. Loader path

Thư viện động đi kèm cần được tìm thấy theo search path có kiểm soát. Cần tránh phụ thuộc vào current working directory hoặc môi trường shell riêng của người cài.

### 17.3. Symlink và filesystem

Package có thể dùng symlink cho current version hoặc shared resource. Cần kiểm tra quyền, semantics và khả năng atomic switch trên filesystem đích.

### 17.4. Writable directories

Phân biệt install directory, configuration directory, state/data directory, cache directory và log directory. Mỗi nơi có lifecycle và permission khác nhau.

## 18. Manifest và mô tả package

Manifest mô tả nội dung và yêu cầu của package để installer, deployment system hoặc runtime kiểm tra.

Thông tin có thể gồm:

- Package name, version và build identifier.
- Artifact type và entrypoint.
- OS, architecture, ABI và minimum platform.
- Runtime engine/version requirement.
- Libraries/components được bundle hoặc cần có bên ngoài.
- Files, resource paths, permissions và ownership.
- Configuration keys và secret references.
- External services/capabilities cần thiết.
- Resource requests/limits và port.
- File digest, signature và license metadata.
- Update/rollback compatibility.

### 18.1. Manifest không thay thế kiểm thử

Manifest là lời khai của package producer. Máy đích hoặc pipeline vẫn cần xác minh artifact thực tế khớp khai báo và có thể chạy trong môi trường mục tiêu.

### 18.2. Version pinning

Khai báo version hoặc digest cụ thể giúp tái lập deployment. Nếu chỉ khai báo latest, hai lần triển khai có thể nhận dependency khác nhau.

### 18.3. Optional feature

Manifest có thể phân biệt required component và optional capability. Installer không nên bỏ qua thành phần required; feature optional cần có trạng thái enable/disable rõ ràng.

### 18.4. Platform matrix

Nếu phát hành cho nhiều OS/architecture, manifest hoặc release metadata cần ánh xạ artifact đúng target. Không nên giả định một binary phù hợp mọi máy.

## 19. Integrity, signature và provenance

Package được tải hoặc sao chép qua mạng cần được xác minh trước khi cài hoặc chạy.

### 19.1. Hash/digest

Digest giúp phát hiện nội dung bị thay đổi so với giá trị tham chiếu. Digest không tự xác minh ai đã tạo package nếu giá trị tham chiếu không đến từ nguồn tin cậy.

### 19.2. Digital signature

Chữ ký số gắn artifact với khóa ký. Máy đích cần trust key hoặc certificate phù hợp và phải kiểm tra trạng thái chữ ký theo policy.

### 19.3. Provenance

Provenance mô tả nguồn source, quy trình build, toolchain và danh tính pipeline tạo artifact. Nó hỗ trợ xác minh artifact đến từ quy trình được tin cậy.

### 19.4. SBOM

Software Bill of Materials liệt kê thành phần phần mềm và dependency có trong artifact hoặc deployment. SBOM hỗ trợ inventory, vulnerability response và quản lý license; nó cần phản ánh đúng nội dung đã phát hành.

### 19.5. Verify trước khi execute

Quy trình cài đặt nên kiểm tra digest/signature, nguồn phân phối và metadata trước khi chạy installer hoặc entrypoint. Không tải mã thực thi từ nguồn không tin cậy rồi chạy chỉ vì tên package đúng.

## 20. Installer và quá trình cài đặt

Installer biến package thành trạng thái có thể chạy trên máy đích.

Các bước thường gặp:

1. Xác minh package và platform compatibility.
2. Kiểm tra quyền cài đặt và dung lượng.
3. Giải nén hoặc copy file.
4. Cài thư viện/resource vào đúng vị trí.
5. Tạo user/group hoặc service identity nếu được cho phép.
6. Tạo cấu hình mặc định và thư mục dữ liệu.
7. Đăng ký service, shortcut hoặc entrypoint.
8. Chạy migration hoặc setup cần thiết.
9. Kiểm tra capability và startup.
10. Ghi nhận version đã cài.

### 20.1. Idempotent installation

Chạy installer lại không nên tạo trạng thái hỏng hoặc nhân đôi service. Các bước cần xác định trạng thái hiện tại và xử lý việc đã tồn tại theo cách dự đoán được.

### 20.2. Least privilege

Installer chỉ nên yêu cầu quyền quản trị khi thật sự cần, ví dụ cài system service hoặc driver. Phần lớn hoạt động runtime nên chạy dưới identity ít quyền.

### 20.3. Atomic install/switch

Có thể cài version mới vào thư mục riêng, kiểm tra xong rồi chuyển current pointer hoặc service target. Cách này giảm thời gian ở trạng thái package nửa cũ nửa mới.

### 20.4. Post-install validation

Kiểm tra executable, loader, resource, permission và capability sau cài đặt. Một exit code thành công của installer không chứng minh mọi đường chức năng đều hoạt động.

## 21. Update, migration và rollback

Package mới có thể cần thay đổi schema, data format, configuration hoặc external contract. Cập nhật vì vậy không chỉ là thay file binary.

### 21.1. Backward/forward compatibility

- **Backward compatibility:** phiên bản mới có thể đọc hoặc tương tác với dữ liệu/giao diện cũ theo contract.
- **Forward compatibility:** phiên bản cũ có thể xử lý dữ liệu/giao diện mới ở mức được định nghĩa.

Không phải hệ thống nào cũng hỗ trợ cả hai. Cần xác định hướng tương thích theo từng loại dữ liệu và API.

### 21.2. Database/schema migration

Migration có thể thay đổi schema hoặc data. Cần biết phiên bản ứng dụng nào có thể chạy với schema trước và sau migration, cũng như cách xử lý khi migration thất bại giữa chừng.

### 21.3. Rollback không chỉ là đổi binary

Nếu version mới đã thay đổi dữ liệu không tương thích ngược, chạy lại binary cũ có thể không hoạt động. Cần thiết kế migration có khả năng expand/contract hoặc có backup/restore và quy trình phục hồi.

### 21.4. Update theo giai đoạn

Rolling update hoặc canary giúp phát hiện lỗi trên một phần workload trước khi thay toàn bộ. Cần theo dõi compatibility giữa version cũ và mới trong giai đoạn cùng tồn tại.

### 21.5. Runtime closure phải được cập nhật đồng bộ

Binary mới có thể cần thư viện, runtime engine hoặc OS feature mới. Cập nhật riêng executable mà không cập nhật dependency tương ứng có thể tạo deployment không nhất quán.

## 22. Reproducible build và triển khai tái lập

Một artifact đáng tin cậy cần có thể truy ngược tới đầu vào và quy trình đã tạo ra nó.

### 22.1. Build inputs

Ghi nhận source revision, dependency versions, compiler/linker, build flags, base image, generated resources và cấu hình build không bí mật.

### 22.2. Lockfile và dependency pinning

Khóa dependency giúp build lại cùng một tổ hợp. Tuy nhiên, cần cập nhật lock có kiểm soát để nhận bản vá bảo mật và tránh giữ mã lỗi thời.

### 22.3. Deterministic output

Build tái lập cố gắng tạo output giống nhau từ cùng đầu vào. Timestamp, thứ tự file, random seed, đường dẫn máy build và môi trường không kiểm soát có thể làm output khác nhau.

### 22.4. Build environment isolation

Build trong môi trường xác định giúp tránh vô tình dùng thư viện hoặc tool cài sẵn trên máy developer. Build container hoặc builder image có version rõ ràng có thể hỗ trợ điều này.

### 22.5. Reproducible không đồng nghĩa compatible

Có thể tạo lại chính xác một binary nhưng binary đó vẫn không chạy trên máy đích nếu target OS/ABI/architecture không phù hợp. Reproducibility và compatibility là hai mục tiêu riêng.

## 23. Offline deployment và phân phối qua nhiều môi trường

Một số môi trường không thể truy cập package repository hoặc internet trong lúc cài đặt/chạy.

### 23.1. Đóng gói dependency trước

Thu thập package, image, runtime engine, module và metadata cần thiết trong pipeline có kiểm soát; xác minh signature/digest trước khi chuyển vào môi trường offline.

### 23.2. Local repository

Có thể dùng repository hoặc registry nội bộ để phân phối artifact đã được phê duyệt. Cần quản lý retention, version, access control và provenance.

### 23.3. Không tải ngầm lúc startup

Nếu ứng dụng tự tải plugin hoặc runtime dependency lúc khởi động, nó có thể thất bại trong môi trường offline hoặc tải một phiên bản ngoài dự kiến. Cần khai báo hành vi này rõ ràng và cho phép kiểm soát.

### 23.4. Certificate và trust store

Máy offline vẫn cần trust material phù hợp nếu package hoặc service dùng TLS. Việc đóng gói certificate cần xem xét lifecycle, cập nhật và chính sách tin cậy.

## 24. Kiểm chứng package trên máy đích

Kiểm thử trên máy build thường che giấu dependency vì môi trường đã có nhiều thành phần. Nên xác minh trong môi trường sạch hoặc gần giống máy đích nhất có thể.

### 24.1. Clean environment

Tạo VM/container/test machine mới chỉ có những thành phần được deployment contract yêu cầu. Không cài thêm tool hoặc thư viện ngẫu nhiên để “làm cho chạy được”.

### 24.2. Compatibility checks

- OS/version và kernel feature.
- CPU architecture, instruction set và word size.
- ABI, loader, shared library và runtime engine.
- Driver, device và permission.
- File/resource/configuration path.
- User/group, executable bit và writable directory.
- Network, DNS, TLS, identity và external service.
- CPU/memory quota và các giới hạn khác.

### 24.3. Startup và capability tests

Kiểm tra process có khởi động, readiness có đạt và từng capability quan trọng có hoạt động. Một health endpoint thành công không chứng minh chức năng xuất file hoặc truy cập thiết bị đã chạy được.

### 24.4. Test dưới identity thực tế

Chạy bằng user/service account tương tự production. Chạy test bằng administrator/root có thể che giấu permission thiếu.

### 24.5. Test update và rollback

Kiểm tra cài mới, nâng cấp từ version cũ, restart, rollback và phục hồi dữ liệu. Test cả trường hợp package hoặc migration thất bại giữa chừng.

## 25. Ma trận tương thích và release target

Một sản phẩm có thể cần phát hành nhiều artifact cho các target khác nhau.

| Dimension | Ví dụ target | Câu hỏi |
| --- | --- | --- |
| OS | Linux, Windows, macOS | Executable format và OS API có phù hợp không? |
| Architecture | x86-64, ARM64 | Instruction set và word size có phù hợp không? |
| ABI | libc family/version, calling convention | Loader và symbol có tương thích không? |
| Kernel | Minimum kernel feature/version | System call hoặc capability cần thiết có sẵn không? |
| Runtime engine | Version range | Engine có hiểu format và API cần dùng không? |
| Device/driver | GPU generation, driver family | Thiết bị và user-space library có tương thích không? |
| Filesystem | Case sensitivity, path/permission semantics | Resource và state có hoạt động đúng không? |
| Service contract | API/protocol version | Dependency ngoài có đáp ứng contract không? |

### 25.1. Release matrix

Mỗi target được hỗ trợ nên có artifact, build identifier, checksum/signature và kết quả kiểm thử riêng. Nếu dùng một universal/fat binary hoặc multi-platform image index, metadata vẫn phải ánh xạ đúng platform variant.

### 25.2. Minimum supported version

Ghi rõ phiên bản OS, kernel hoặc runtime thấp nhất được hỗ trợ. Nếu không thể kiểm thử mọi bản, cần phân biệt target được xác nhận với target chỉ dự kiến tương thích.

### 25.3. Unsupported target

Khi target không đáp ứng yêu cầu, installer hoặc launcher nên từ chối với thông báo cụ thể. Cố chạy tiếp có thể gây lỗi khó chẩn đoán hoặc làm hỏng dữ liệu.

## 26. Các lỗi triển khai thường gặp

| Triệu chứng | Nguyên nhân có thể |
| --- | --- |
| Không khởi chạy được executable | Sai format, thiếu execute permission, sai architecture |
| Loader báo thiếu library | Runtime closure thiếu shared library hoặc search path sai |
| Undefined symbol | ABI/symbol version không tương thích |
| Illegal instruction | CPU đích thiếu instruction feature |
| Script không chạy | Interpreter/shebang hoặc module path không tồn tại |
| Bytecode version unsupported | Runtime engine quá cũ hoặc không tương thích |
| File not found | Resource path hoặc working directory sai |
| Permission denied | User/group, ownership, mount hoặc policy không phù hợp |
| TLS connection failure | CA trust, certificate, protocol hoặc clock không phù hợp |
| Container start được nhưng app lỗi | Thiếu config/secret/volume, kernel feature hoặc service |
| VM không boot | Firmware, virtual hardware, disk format hoặc hypervisor không tương thích |
| Update xong không rollback được | Schema/data/config đã đổi không tương thích ngược |

### 26.1. Xác định lỗi ở đúng tầng

Phân biệt lỗi package extraction, loader, runtime bootstrap, application initialization, permission, resource và external service. Thông báo rõ tầng lỗi giúp giảm thời gian điều tra.

### 26.2. Không sửa bằng cách cài ngẫu nhiên trên production

Việc cài thêm library hoặc thay đổi system path trực tiếp có thể làm một máy chạy được nhưng khiến deployment không tái lập. Cần đưa thay đổi vào package/manifest hoặc môi trường được quản lý rồi kiểm thử lại.

## 27. Ví dụ tổng hợp: phát hành một native service

Một service được build thành native executable và dùng một số shared libraries.

### 27.1. Runtime closure

Package có thể cần:

- Executable đúng OS/architecture.
- Shared libraries riêng được bundle.
- Dynamic loader và system libraries tương thích.
- File cấu hình mặc định.
- CA certificates hoặc trust store theo policy.
- Schema/migration resources.
- Service definition và entrypoint.
- User/group cùng quyền truy cập thư mục dữ liệu.
- Endpoint database và secret được cấp ngoài package.

### 27.2. Cài đặt

Installer xác minh signature, kiểm tra platform, đặt file vào versioned directory, tạo cấu hình và service identity, sau đó kiểm tra startup dưới user thực tế.

### 27.3. Nếu thiếu shared library

Loader có thể từ chối khởi chạy trước khi ứng dụng ghi log riêng. Pipeline nên có bước kiểm tra dependency closure và test trên máy sạch cùng ABI baseline.

### 27.4. Nếu database chưa sẵn sàng

Process có thể khởi động nhưng chưa readiness. Deployment system cần biết đây là external dependency condition, không phải lỗi loader/package.

## 28. Ví dụ tổng hợp: phát hành ứng dụng container đa kiến trúc

Một ứng dụng được phân phối dưới dạng container image cho x86-64 và ARM64.

### 28.1. Image composition

- Base user-space image.
- Application binary cho target architecture.
- Runtime libraries và resource cần thiết.
- Entrypoint và user identity.
- Metadata platform và image digest.

### 28.2. Host requirements

Host cần kiến trúc tương thích hoặc translation support, kernel tương thích, container runtime, quyền/capability và resource phù hợp. Image không cung cấp kernel riêng.

### 28.3. Multi-platform manifest

Registry có thể cung cấp một image index ánh xạ tới image variant cho từng OS/architecture. Client chọn variant phù hợp; pipeline cần kiểm thử mỗi variant thay vì chỉ build thành công một architecture.

### 28.4. External configuration

Secret, endpoint, persistent volume, network policy và resource limits được cấp khi triển khai. Không nên nhúng dữ liệu môi trường production vào image dùng chung.

## 29. Ghi nhớ cốt lõi

**Một tạo tác chạy được khi toàn bộ runtime closure và các điều kiện thực thi của máy đích đáp ứng đúng contract của nó.** Executable chỉ là một phần của điều kiện đó.

- Phân biệt source, build artifact, package, deployment unit và runtime closure.
- Runtime closure gồm code, loader/engine, library, platform capability, resource, configuration, identity và external service.
- Build-time dependency không tự động là runtime dependency; không đưa tool build hoặc secret build vào package nếu runtime không cần.
- Native, static, dynamic, script/bytecode, application bundle, container và VM image có phạm vi đóng gói khác nhau.
- OS, CPU architecture, instruction set, word size, ABI, loader, kernel và runtime engine đều có thể quyết định compatibility.
- Static linking giảm một số dependency nhưng không loại bỏ kernel, OS service, data và resource.
- Container đóng gói user space nhưng dùng kernel host; VM image thường có guest OS/kernel riêng và cần hypervisor tương thích.
- Entrypoint, arguments, working directory, user/group, permission và writable path là phần của deployment contract.
- Resource, certificate, configuration, secret và external service cần được cấp từ nguồn phù hợp, không nhúng tùy tiện vào artifact.
- Manifest, digest, signature, provenance và SBOM giúp kiểm tra nội dung, nguồn gốc và thành phần package.
- Installer, update và rollback phải xét cả binary, dependency, schema và data.
- Clean-environment test theo từng target giúp phát hiện dependency bị máy build che giấu.

Đóng gói tốt biến yêu cầu chạy của chương trình thành một contract rõ ràng, có thể kiểm tra và tái lập trên máy đích. Đây là kiến thức nền tảng của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
