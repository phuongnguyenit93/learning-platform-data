# Lập bản đồ từ tạo tác chương trình đến các lớp môi trường thực thi

## 1. Mục tiêu của bài thực hành

Một chương trình không đi thẳng từ mã nguồn tới CPU. Trước khi chạy, nó có thể trải qua quá trình build, liên kết, đóng gói và cài đặt. Khi khởi chạy, loader tạo process hoặc execution context, nạp dependency, thiết lập runtime, rồi chương trình tương tác với OS, phần cứng và dịch vụ bên ngoài.

Bài thực hành này giúp người học lập bản đồ toàn bộ đường đi đó. Thay vì chỉ nhớ tên các thành phần, người học sẽ xác định:

- Tạo tác nào được tạo ra ở mỗi giai đoạn.
- Thành phần nào đọc, tạo hoặc biến đổi tạo tác đó.
- Môi trường đích cần điều kiện gì để nạp và thực thi.
- Runtime cung cấp dịch vụ nào cho chương trình.
- Tài nguyên nào thuộc runtime, process, OS hoặc hệ thống bên ngoài.
- Một lỗi quan sát được có khả năng nằm ở lớp nào và cần bằng chứng gì để xác minh.

Bài học thuộc chương **Thực hành nền tảng** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong module này là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Các ví dụ có thể là native executable, script, bytecode, virtual machine, container hoặc service.

## 2. Kết quả cần đạt

Sau khi hoàn thành, người học có thể:

1. Phân biệt source, object, executable, library, bytecode, package và container image.
2. Xác định build host, target architecture, OS, ABI và dependency.
3. Mô tả loader làm gì trước khi entry point của chương trình được chạy.
4. Phân biệt process, runtime, kernel, hardware và external service.
5. Vẽ quan hệ giữa runtime task/worker với OS thread, handle và resource.
6. Xác định tài nguyên do ứng dụng/runtime quản lý và tài nguyên OS quản lý.
7. Lần theo một startup path từ artifact tới request đầu tiên.
8. Khoanh vùng lỗi bằng cách xác định lớp đầu tiên có bằng chứng không thỏa contract.

## 3. Phạm vi và cách làm

Đây là bài tập về **chương trình và môi trường thực thi nói chung**. Không giả định chương trình phải được viết bằng một ngôn ngữ cụ thể, cũng không giả định mọi chương trình đều có compiler, garbage collector, JIT hoặc container.

Một số artifact có thể chạy trực tiếp bởi OS loader. Một số khác cần interpreter, virtual machine, browser engine, application host hoặc một runtime chuyên dụng. Hãy đưa các thành phần thực sự có trong hệ thống đang phân tích vào bản đồ; không thêm một lớp chỉ vì ví dụ khác có lớp đó.

Với mỗi bài tập, hãy ghi ba loại thông tin:

- **Dữ kiện:** thông tin được cung cấp trong tình huống.
- **Suy luận:** điều có thể kết luận từ dữ kiện và contract đã biết.
- **Cần xác minh:** điều chưa thể kết luận nếu thiếu log, metadata, symbol, cấu hình hoặc phép đo.

## 4. Bản đồ tổng quát từ source tới execution

Sơ đồ dưới đây là bản đồ khái niệm. Một số hệ thống bỏ qua vài bước; một số bước được gộp hoặc lặp lại.

~~~text
SOURCE AND INPUTS
    |
    v
BUILD TOOLCHAIN
    |  compiler / assembler / linker / packager
    v
BUILD ARTIFACTS
    |  executable / libraries / bytecode / scripts / metadata
    v
PACKAGE OR DEPLOYMENT UNIT
    |  dependencies / config / runtime / image / signature
    v
INSTALL OR DEPLOY
    |  files / permissions / environment / secrets
    v
OS OR HOST LOADER
    |  validate format / map / resolve dependencies / initialize
    v
PROCESS OR EXECUTION CONTEXT
    |  address space / threads / handles / security identity
    v
PROGRAM RUNTIME
    |  scheduler / memory services / libraries / I/O / timers
    v
OPERATING SYSTEM KERNEL
    |  CPU scheduling / virtual memory / files / sockets / devices
    v
HARDWARE AND EXTERNAL SYSTEMS
       CPU / memory / storage / network / GPU / database / broker
~~~

Không nên đọc sơ đồ như một chuỗi tuyến tính tuyệt đối. Ví dụ, một interpreter có thể đọc script sau khi process đã chạy; JIT có thể tạo machine code trong lúc runtime hoạt động; plugin có thể được nạp nhiều giờ sau startup; external service có thể được gọi nhiều lần trong suốt vòng đời.

## 5. Phân biệt artifact, environment và runtime

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Source/input | Chương trình và cấu hình được mô tả ở đâu? | Source files, script, schema, build settings |
| Build artifact | Kết quả build là gì? | Object file, executable, shared library, bytecode |
| Package | Những gì được phân phối cùng nhau? | Executable, dependency, metadata, config template |
| Deployment unit | Đơn vị được đưa lên môi trường chạy là gì? | Package, application bundle, container image |
| Execution environment | Điều kiện nào cho phép chương trình chạy? | OS, CPU, ABI, libraries, permissions, quotas |
| Runtime | Dịch vụ nào hỗ trợ chương trình trong lúc chạy? | Loader/runtime host, scheduler, memory, I/O, timers |
| OS kernel | Tài nguyên hệ thống được quản lý thế nào? | Process, thread, memory mapping, socket, device |
| External system | Trạng thái nào nằm ngoài process/host? | Database, broker, remote API, object storage |

Một package không nhất thiết chứa runtime. Một container image không chứa kernel host. Một runtime library không nhất thiết là toàn bộ runtime environment. Hãy dùng tên gọi theo đúng thành phần thực tế.

## 6. Inventory các loại tạo tác chương trình

Trước khi vẽ execution path, hãy liệt kê artifact có mặt:

| Artifact | Được tạo bởi | Được đọc bởi | Điều kiện tương thích đáng chú ý |
| --- | --- | --- | --- |
| Source | Developer hoặc generator | Build tool/interpreter | Encoding, syntax, source version |
| Object file | Compiler/assembler | Linker | Object format, architecture, ABI |
| Executable | Linker hoặc toolchain | OS loader/runtime host | Binary format, ISA, ABI, OS |
| Shared library | Linker/build pipeline | Dynamic loader/runtime | Architecture, ABI, symbol/version |
| Script | Developer/build/package | Interpreter hoặc host | Interpreter/host version, API |
| Bytecode | Compiler/translator | Virtual machine | Bytecode format và VM capability |
| Runtime component | Runtime vendor/build pipeline | Loader hoặc application host | Runtime version, architecture, ABI |
| Package manifest | Packager | Package manager/deployer | Platform identifiers, dependencies |
| Container image | Image builder | Container runtime | Image architecture, host kernel compatibility |
| Debug symbols | Build toolchain | Debugger/symbol service | Phải khớp binary/build identifier |
| Configuration | Operator/deployer | Application/runtime | Schema, type, value, secret source |

Không phải artifact nào cũng xuất hiện trong mọi hệ thống. Ghi “không áp dụng” nếu một loại không tồn tại.

## 7. Build host và target environment

Build host là máy chạy build tools. Target environment là nơi artifact dự kiến được nạp và thực thi. Hai nơi có thể khác nhau.

Khi mô tả target, cần ghi:

- CPU architecture và ISA baseline.
- Word size/data model nếu ảnh hưởng binary interface.
- OS/platform và phiên bản tối thiểu.
- Binary format.
- ABI và calling convention.
- Runtime/system library requirement.
- Device/driver hoặc external capability nếu có.

Một target không nên chỉ được mô tả là “Linux” hoặc “64-bit”. Những mô tả đó có thể thiếu architecture, libc, ABI hoặc minimum kernel requirement.

## 8. Loader và startup path

Loader hoặc application host chịu trách nhiệm chuẩn bị executable cho execution. Tùy loại chương trình, các công việc có thể gồm:

1. Kiểm tra executable format và architecture.
2. Tạo process hoặc execution context.
3. Map executable segment, script hoặc bytecode.
4. Nạp dynamic dependency hoặc runtime host.
5. Resolve symbol và relocation khi cần.
6. Thiết lập arguments, environment, working directory và security context.
7. Chạy initialization routine theo contract.
8. Chuyển quyền điều khiển tới entry point hoặc interpreter.

Một lỗi trước entry point có thể khiến ứng dụng chưa có cơ hội ghi log riêng. Khi đó cần xem OS loader message, process exit status, package metadata và dependency resolution.

## 9. Các lớp môi trường thực thi

Hãy phân biệt các lớp sau khi lập bản đồ:

| Lớp | Trách nhiệm chính | Ví dụ câu hỏi |
| --- | --- | --- |
| Hardware | Thực thi instruction và cung cấp thiết bị | CPU có ISA feature cần thiết không? |
| Kernel | Quản lý process, memory, scheduling và I/O | Kernel có hỗ trợ syscall/driver không? |
| OS userland | Cung cấp loader, system library và service | Shared library/API có đúng version không? |
| Process | Không gian thực thi và quyền của chương trình | Process chạy dưới identity nào? |
| Program runtime | Hỗ trợ scheduling, memory, I/O và lifecycle | Task nào đang chờ, worker nào đang chạy? |
| Application | Logic nghiệp vụ và resource ownership | Ai phải commit, ack hoặc close? |
| External system | Trạng thái và dịch vụ ở ngoài process | Remote transaction đã commit chưa? |

Một số runtime là thư viện trong process; một số là host process riêng; một số chức năng được OS cung cấp. Bản đồ cần ghi đúng ranh giới triển khai.

## 10. Mẫu bản đồ cần điền

Dùng mẫu này cho mỗi hệ thống:

~~~text
SYSTEM:
PURPOSE:
BUILD HOST:
TARGET:

SOURCE / INPUTS:
BUILD TOOLS:
ARTIFACTS:
PACKAGE / DEPLOYMENT UNIT:
CONFIGURATION / SECRETS:

LOADER / HOST:
PROCESS / EXECUTION CONTEXT:
PROGRAM RUNTIME:
OS USERLAND:
KERNEL:
HARDWARE:
EXTERNAL SYSTEMS:

STARTUP ORDER:
RESOURCE OWNERS:
DEPENDENCY EDGES:
OBSERVABILITY:
KNOWN LIMITS:
UNVERIFIED ASSUMPTIONS:
~~~

## 11. Bài tập 1 — Lập inventory cho một công cụ native

### Tình huống

Một nhóm phát hành công cụ dòng lệnh. Pipeline tạo:

- Một executable cho Linux x86-64.
- Một shared library nội bộ.
- Một file cấu hình mẫu.
- Một package archive.
- Một bộ debug symbols lưu riêng.

Máy build là Linux x86-64. Máy đích cũng là Linux x86-64 nhưng thuộc một bản phân phối cũ hơn.

### Yêu cầu

1. Liệt kê từng artifact và vai trò của nó.
2. Chỉ ra artifact nào được OS loader đọc trực tiếp.
3. Chỉ ra dependency nào cần có trên máy đích.
4. Nêu metadata còn cần biết trước khi kết luận package tương thích.
5. Giải thích vì sao debug symbols cần được giữ đúng phiên bản với executable.

### Gợi ý suy nghĩ

Không kết luận tương thích chỉ dựa trên tên architecture. Hãy xét binary format, ABI, libc/shared library version, minimum kernel/OS requirement và symbol requirement.

## 12. Bài tập 1 — Lời giải tham khảo

1. Executable là chương trình được khởi chạy; shared library là dependency được loader nạp; config mẫu cung cấp giá trị khởi tạo; package archive là đơn vị phân phối; debug symbols phục vụ symbolication và debugging.
2. OS loader đọc executable. Dynamic loader có thể đọc shared library theo dependency metadata. Package manager hoặc công cụ cài đặt đọc package archive và manifest nếu có. Debugger/symbol service đọc debug symbols.
3. Máy đích cần OS loader phù hợp, shared library nội bộ đúng architecture/ABI, system libraries/runtime dependencies và cấu hình hợp lệ. Nếu executable cần libc symbol version mới hơn bản có trên máy đích, startup có thể thất bại.
4. Cần binary format, ABI, target triple, libc và symbol version requirement, minimum kernel/OS version, dependency list, package metadata và ISA baseline.
5. Debug symbols chứa mapping địa chỉ instruction tới source/function/type. Nếu symbols thuộc build khác, địa chỉ và line mapping có thể sai, dẫn tới stack trace hoặc variable view gây hiểu nhầm.

## 13. Bài tập 2 — Vẽ target compatibility

### Tình huống

Một artifact được build cho x86-64 và dùng vector instruction extension mới. Người dùng thử chạy trên ba máy:

- Máy A: x86-64, OS mới, CPU hỗ trợ extension.
- Máy B: x86-64, OS mới, CPU không hỗ trợ extension.
- Máy C: ARM64, OS mới, có compatibility subsystem nhưng chưa biết đã cấu hình hay chưa.

### Yêu cầu

1. Máy nào có khả năng chạy native theo dữ kiện đã cho?
2. Vì sao máy B có thể lỗi dù cùng architecture?
3. Vì sao chưa thể kết luận máy C chạy được?
4. Nêu hai chiến lược phát hành để hỗ trợ nhiều CPU.
5. Bằng chứng nào xác nhận đúng code path đã được chọn?

## 14. Bài tập 2 — Lời giải tham khảo

1. Máy A có khả năng chạy native nếu OS, ABI và dependencies cũng đáp ứng. Dữ kiện hiện tại chưa xác nhận các lớp đó, nên đây chưa phải kết luận tuyệt đối.
2. Binary yêu cầu instruction extension mà CPU B không hỗ trợ. Khi đường mã đó được thực thi, có thể xảy ra illegal instruction.
3. ARM64 khác ISA với x86-64. Compatibility subsystem hoặc emulation cần hỗ trợ đúng binary format, API và behavior; sự tồn tại của subsystem chưa chứng minh toàn bộ chương trình tương thích.
4. Build artifact riêng theo architecture/ISA baseline; hoặc đóng gói baseline path cùng optimized path rồi runtime dispatch sau khi kiểm tra CPU/OS capability.
5. Ghi nhận CPU feature detection, dispatch decision và code path; kiểm tra trên CPU có và không có extension. Không chỉ suy ra từ tên CPU.

## 15. Bài tập 3 — Lần theo startup của một chương trình cần runtime host

### Tình huống

Một package chứa:

- Application entry script hoặc bytecode.
- Một runtime host.
- Hai native libraries.
- Một file cấu hình.

Khi khởi chạy, người vận hành thấy lỗi “native module could not be loaded”. Chưa có log từ application.

### Yêu cầu

1. Vẽ thứ tự các thành phần có thể được nạp trước khi application logic chạy.
2. Phân biệt runtime host với native library.
3. Liệt kê các lớp có thể gây lỗi load.
4. Chọn bằng chứng cần thu thập trước khi sửa cấu hình.
5. Giải thích vì sao chưa có application log không có nghĩa ứng dụng không có lỗi.

## 16. Bài tập 3 — Lời giải tham khảo

Một startup path có thể là: OS loader khởi chạy runtime host; host đọc entry script/bytecode; host nạp native libraries; runtime khởi tạo subsystem; application entry logic mới bắt đầu. Thứ tự cụ thể tùy host.

Runtime host điều phối hoặc cung cấp môi trường thực thi cho script/bytecode. Native library là binary phụ trợ có thể được nạp qua loader hoặc FFI boundary.

Các lớp có thể gây lỗi gồm architecture mismatch, binary format, ABI/calling convention, thiếu dependency bắc cầu, symbol version không có, quyền đọc file, loader search path và runtime extension API không tương thích.

Thu thập package manifest, host/runtime version, OS/architecture, native library metadata, dependency inspection, loader diagnostics, build ID và permission. Chỉ thay cấu hình sau khi xác định lớp không đáp ứng.

Application log có thể chưa tồn tại vì lỗi xảy ra ở OS loader, runtime host hoặc native module initialization trước khi application logger được khởi tạo.

## 17. Bài tập 4 — Ánh xạ task, thread và tài nguyên

### Tình huống

Một service có:

- 2.000 logical tasks.
- 16 runtime workers.
- 18 OS threads trong process.
- 240 file descriptors/handles.
- 24 connection pool entries, trong đó 18 active và 6 idle.

### Yêu cầu

1. Giải thích vì sao 2.000 task không đồng nghĩa 2.000 OS threads.
2. Vì sao worker count có thể khác OS thread count?
3. Vì sao 24 pool entries không nhất thiết bằng 24 socket đang hoạt động?
4. Chỉ số nào cho biết pool có bị bão hòa?
5. Nếu handle count tăng đều nhưng request rate ổn định, cần kiểm tra gì?

## 18. Bài tập 4 — Lời giải tham khảo

1. Runtime có thể lưu task như logical work item và multiplex chúng lên worker. Task đang chờ I/O không cần giữ một kernel thread riêng.
2. Process có thể có thread dành cho GC, I/O completion, runtime housekeeping, native library hoặc main thread ngoài worker pool.
3. Pool entry là abstraction; một entry có thể lazy-connect, wrapper có thể đại diện session, socket có thể được share/proxy, hoặc socket state ở kernel còn tồn tại sau khi application close.
4. Cần total/maximum, active, idle, pending acquire, acquire wait duration, lease duration và timeout/failure rate. Chỉ có active=18/24 chưa đủ để kết luận bão hòa.
5. Phân loại handle, xem create/close rate, tuổi resource, owner/call site, exception/cancellation cleanup path, socket/file/pipe breakdown và process quota.

## 19. Bài tập 5 — Phân biệt runtime service với OS service

### Tình huống

Một ứng dụng dùng timer, worker pool, file stream, socket và memory buffer. Khi shutdown:

- Runtime dừng scheduler.
- Ứng dụng flush file stream.
- Ứng dụng đóng connection pool.
- Process kết thúc.
- OS thu hồi address space và handle còn lại.

### Yêu cầu

1. Phân loại mỗi hành động theo owner chính.
2. Điều gì có thể xảy ra nếu process bị force kill trước khi flush?
3. Vì sao OS thu hồi socket handle không bảo đảm remote session đã kết thúc đúng protocol?
4. Vì sao không nên dùng finalizer làm cơ chế duy nhất để đóng database transaction?
5. Nêu một resource có thể tồn tại sau process exit.

## 20. Bài tập 5 — Lời giải tham khảo

Scheduler và worker pool thuộc runtime/application lifecycle. Flush file stream và đóng connection pool là application cleanup gọi API runtime/OS. Process exit kích hoạt OS reclamation cho address space và handle process-owned.

Nếu bị force kill trước flush, dữ liệu còn trong application buffer có thể mất. Dữ liệu đã gửi tới kernel cũng chưa chắc durable trên storage nếu chưa dùng durability API cần thiết.

OS quản lý transport socket; remote application session cần protocol close, timeout hoặc server-side cleanup. Finalizer không bảo đảm thời điểm chạy và có thể không chạy trước force termination; transaction cần commit/rollback tường minh.

Ví dụ tài nguyên có thể còn lại: temp file có tên, named shared memory, child process, remote lease, database session cho tới khi server phát hiện disconnect hoặc cloud resource.

## 21. Bài tập 6 — Container image và host

### Tình huống

Một image được build cho Linux/amd64, chứa application, native library và userland dependencies. Nhóm triển khai thử image trên host Linux/arm64.

### Yêu cầu

1. Thành phần nào nằm trong image?
2. Thành phần nào vẫn thuộc host?
3. Vì sao image không mang theo kernel riêng?
4. Các lựa chọn để chạy workload là gì?
5. Nếu dùng emulation, cần kiểm thử những lớp nào?

## 22. Bài tập 6 — Lời giải tham khảo

Image thường chứa filesystem userland, application artifacts, runtime components và package metadata. Host cung cấp kernel, CPU, device, network và container runtime.

Container thông thường chia sẻ kernel host; image không đóng gói một guest kernel như system VM.

Các lựa chọn gồm build image native cho ARM64, publish multi-platform manifest, hoặc dùng emulation/translation nếu nền tảng hỗ trợ và workload chấp nhận được.

Nếu emulation, cần kiểm tra executable format/ISA translation, syscall behavior, native dependencies, performance, device access, signal behavior và runtime/container engine support.

## 23. Bài tập 7 — Plugin và ABI boundary

### Tình huống

Một host application nạp plugin native từ thư mục extension. Host và plugin đều được build cho cùng CPU architecture nhưng khác compiler/toolchain version. Khi gọi một function trả về struct, host nhận giá trị sai.

### Yêu cầu

1. Vì sao cùng architecture chưa đủ?
2. Những phần nào của ABI cần kiểm tra?
3. Vì sao struct layout có thể khác?
4. Thiết kế lại boundary thế nào để ổn định hơn?
5. Cần lưu artifact nào để debug?

## 24. Bài tập 7 — Lời giải tham khảo

Cùng architecture chỉ xác nhận instruction family ở mức khái quát. Host và plugin còn phải tương thích calling convention, register/stack usage, type size, alignment, struct packing, symbol naming, exception/unwind convention và runtime ownership.

Struct layout có thể khác do ABI, compiler flags, packing, alignment, enum size hoặc data model. Một interface ổn định có thể dùng opaque handle, fixed-width fields, versioned C-style interface hoặc serialization thay vì expose struct nội bộ.

Cần lưu host executable, plugin binary, matching debug symbols, build identifiers, toolchain/SDK version, ABI documentation, plugin manifest và runtime logs.

## 25. Bài tập 8 — Khoanh vùng lỗi theo lớp

Ghép mỗi triệu chứng với lớp cần kiểm tra đầu tiên. Có thể có nhiều lớp liên quan, nhưng hãy chọn nơi có bằng chứng trực tiếp nhất.

| Triệu chứng | Lớp nghi ngờ đầu tiên |
| --- | --- |
| A. OS báo executable format không hợp lệ |  |
| B. Process khởi động rồi báo thiếu shared library |  |
| C. Native plugin load được nhưng truyền struct sai |  |
| D. Application chạy nhưng request đầu tiên timeout khi lấy connection |  |
| E. Container chạy trên amd64 nhưng không chạy trên arm64 |  |
| F. Service đã exit nhưng temp file vẫn còn |  |
| G. Task queue tăng nhưng OS thread count ổn định |  |
| H. Process chết, remote operation có kết quả chưa rõ |  |

### Lời giải tham khảo

| Triệu chứng | Lớp cần kiểm tra đầu tiên | Lý do |
| --- | --- | --- |
| A | Binary format/architecture/loader | OS chưa thể nạp artifact |
| B | Dynamic dependency/loader search path | Dependency không được resolve |
| C | ABI/data layout/FFI boundary | Hai binary hiểu interface khác nhau |
| D | Runtime/application pool và dependency | Process đã chạy; lỗi ở resource acquisition hoặc downstream |
| E | Image platform/ISA và host compatibility | Artifact target không khớp host hoặc thiếu emulation |
| F | Application cleanup/recovery | OS không tự xóa file có tên theo ý nghĩa nghiệp vụ |
| G | Runtime scheduler/queue/worker | Logical task backlog có thể tăng mà thread count không đổi |
| H | External service/transaction semantics | Process exit không xác định remote side effect |

## 26. Bài tập tích hợp — Lập bản đồ cho một API service

### Tình huống

Một API service được build và deploy như sau:

- Source được build trên CI host x86-64.
- Pipeline tạo executable, hai shared libraries và debug symbols.
- Package chứa executable, native libraries, config template và manifest.
- Deployment đưa package vào Linux container image cho amd64.
- Container chạy trên host Linux có CPU quota và memory limit.
- Service dùng runtime worker pool, async task queue, database connection pool và remote message broker.
- Khi nhận request, service parse input, tạo task, gọi database, publish message và trả response.

Trong giờ cao điểm, hệ thống có triệu chứng:

- Request latency tăng.
- Task queue depth tăng.
- Pool pending acquire tăng.
- OS thread count gần như không đổi.
- Một số message được xử lý lại sau khi instance restart.

### Nhiệm vụ A — Artifact map

Liệt kê source, build outputs, package contents, container image layers, debug symbols và runtime dependencies. Ghi ai tạo và ai đọc từng artifact.

### Nhiệm vụ B — Target map

Ghi build host, target architecture, ISA baseline, OS/kernel requirement, ABI, shared library dependency, image platform và host constraints.

### Nhiệm vụ C — Startup map

Vẽ thứ tự từ container runtime khởi chạy process, OS loader nạp executable, dynamic loader resolve libraries, application runtime khởi tạo worker pool, config load, database/broker client connect tới readiness.

### Nhiệm vụ D — Request map

Vẽ request từ listener qua admission, task queue, worker, connection pool, database, broker và response. Đánh dấu nơi có thể chờ hoặc retry.

### Nhiệm vụ E — Resource ownership

Với task, worker, kernel thread, socket, pool lease, transaction, message delivery, timer và buffer, ghi owner, create event, release event và metric cần quan sát.

### Nhiệm vụ F — Chẩn đoán

Nêu ít nhất ba giả thuyết cho latency tăng. Với mỗi giả thuyết, ghi bằng chứng ủng hộ, bằng chứng bác bỏ và phép đo tiếp theo.

## 27. Bài tích hợp — Bản đồ tham khảo

### Artifact và target

Executable và shared libraries là binary artifacts; config template và manifest là deployment/config artifacts; debug symbols cần khớp build identifier. Image chứa application/userland dependencies cho Linux/amd64 nhưng dùng kernel host. Target cần khớp ISA, ABI, loader, library versions và minimum kernel features.

### Startup path

~~~text
Container runtime
    |
    v
Host kernel creates process
    |
    v
OS loader maps executable
    |
    v
Dynamic loader resolves shared libraries
    |
    v
Application entry point
    |
    v
Runtime initializes scheduler/workers
    |
    v
Configuration and secrets loaded
    |
    v
Database and broker clients connect
    |
    v
Readiness becomes true
~~~

Thứ tự cụ thể có thể khác nếu runtime host hoặc entrypoint shell tham gia.

### Request path

~~~text
Client
  |
  v
Listener / admission
  |
  v
Request task
  |
  v
Task queue
  |
  v
Runtime worker
  |
  +------> Database pool acquire
  |              |
  |              v
  |          Transaction/query
  |
  +------> Broker publish/ack
  |
  v
Response
~~~

### Các giả thuyết cần kiểm tra

1. **Database pool saturation:** pending acquire tăng có thể làm request chờ. Kiểm tra active/idle/maximum, lease duration, query latency và transaction cleanup.
2. **Worker starvation hoặc queue overload:** queue depth tăng trong khi thread count ổn định có thể do worker bận hoặc block. Kiểm tra worker utilization, task wait, blocking call và event loop lag.
3. **Database hoặc broker chậm:** worker có thể bị giữ trong remote I/O. Kiểm tra downstream latency, timeout, retry và connection state.
4. **CPU quota throttling:** thread count ổn định không chứng minh CPU capacity đủ. Kiểm tra CPU throttled time, run queue và CPU usage so với quota.
5. **Message redelivery sau restart:** message chưa ack hoặc side effect đã xảy ra trước ack. Kiểm tra ack timing, lease/visibility timeout, idempotency key và transaction boundary.

Chưa đủ dữ kiện để chọn một nguyên nhân duy nhất. Cần đối chiếu metric, trace, log và resource snapshot cùng một cửa sổ thời gian.

## 28. Template bản đồ artifact

Điền bảng này cho hệ thống bạn đang học hoặc đang vận hành:

| Artifact | Path/name/version | Target | Producer | Consumer | Evidence |
| --- | --- | --- | --- | --- | --- |
| Source/input |  |  |  |  |  |
| Object/bytecode |  |  |  |  |  |
| Executable |  |  |  |  |  |
| Shared/native library |  |  |  |  |  |
| Runtime component |  |  |  |  |  |
| Package/image |  |  |  |  |  |
| Config/manifest |  |  |  |  |  |
| Debug symbols |  |  |  |  |  |

## 29. Template bản đồ lớp thực thi

| Lớp | Thành phần thực tế | Điều kiện/giới hạn | Bằng chứng |
| --- | --- | --- | --- |
| CPU/ISA |  |  |  |
| OS/kernel |  |  |  |
| OS userland/loader |  |  |  |
| ABI/system libraries |  |  |  |
| Process/security identity |  |  |  |
| Program runtime |  |  |  |
| Application components |  |  |  |
| Container/VM/sandbox |  |  |  |
| External services |  |  |  |

Nếu một lớp không tồn tại, ghi rõ không áp dụng. Nếu chưa biết, ghi chưa xác minh thay vì đoán.

## 30. Template dependency và ownership

| Resource/dependency | Created by | Owned by | Used by | Release/cleanup | Failure if unavailable |
| --- | --- | --- | --- | --- | --- |
| Runtime worker |  |  |  |  |  |
| OS thread |  |  |  |  |  |
| File handle |  |  |  |  |  |
| Socket |  |  |  |  |  |
| Pool connection/lease |  |  |  |  |  |
| Transaction |  |  |  |  |  |
| Message delivery |  |  |  |  |  |
| Timer/event registration |  |  |  |  |  |
| Native buffer/device resource |  |  |  |  |  |

Ownership không nhất thiết trùng với nơi thực thi. Ví dụ, runtime worker có thể sử dụng socket do OS quản lý và connection session do database server giữ.

## 31. Template startup timeline

| Thứ tự | Event | Component | Input | Output/state | Failure signal |
| ---: | --- | --- | --- | --- | --- |
| 1 | Artifact selected |  |  |  |  |
| 2 | Process/container created |  |  |  |  |
| 3 | Executable loaded |  |  |  |  |
| 4 | Dependencies resolved |  |  |  |  |
| 5 | Runtime initialized |  |  |  |  |
| 6 | Configuration validated |  |  |  |  |
| 7 | External dependencies connected |  |  |  |  |
| 8 | Readiness enabled |  |  |  |  |
| 9 | First work accepted |  |  |  |  |

## 32. Bản đồ lỗi theo lớp

Khi gặp lỗi, bắt đầu từ triệu chứng và tìm lớp đầu tiên có contract bị vi phạm:

| Giai đoạn lỗi | Ví dụ triệu chứng | Bằng chứng nên lấy |
| --- | --- | --- |
| Artifact selection | Chọn nhầm architecture | Package metadata, platform manifest |
| Loader | Executable không load | OS error, binary header, dependency list |
| Runtime initialization | Host/runtime không khởi tạo | Runtime diagnostics, version, startup log |
| Configuration | Sai type, missing key, invalid range | Config source, schema validation result |
| Process/OS resource | Hết handle, permission denied | OS counters, process identity, quota |
| Runtime scheduler | Task backlog, worker starvation | Task/queue metrics, worker dump |
| Application | Logic hoặc state transition sai | Application log, trace, state snapshot |
| External dependency | Database/broker/API chậm | Downstream telemetry, connection/session state |
| Cleanup/recovery | Orphan file, duplicate message | Lifecycle log, ack/transaction record, recovery audit |

Đừng bắt đầu bằng việc sửa một lớp chỉ vì nó quen thuộc. Chọn bằng chứng có khả năng phân biệt các giả thuyết.

## 33. Tự kiểm tra — câu hỏi khái niệm

**Câu 1.** Artifact khác execution environment ở điểm nào?

**Câu 2.** Vì sao package có thể cài thành công nhưng executable vẫn không khởi động?

**Câu 3.** Loader có vai trò gì trước khi application entry point chạy?

**Câu 4.** Runtime worker khác kernel thread như thế nào?

**Câu 5.** Vì sao container image không thay thế kernel host?

**Câu 6.** Vì sao một runtime wrapper có thể không tương ứng một OS handle?

**Câu 7.** Tại sao database transaction và message acknowledgment thuộc application/external semantics?

**Câu 8.** Khi task queue tăng nhưng thread count ổn định, cần quan sát gì?

**Câu 9.** Vì sao debug symbols phải khớp binary?

**Câu 10.** Khi một lỗi xuất hiện trước application log, nên kiểm tra những lớp nào?

### Gợi ý đáp án

1. Artifact là tạo tác được tạo/đóng gói; execution environment là tập điều kiện và dịch vụ cần để nạp, thực thi và vận hành artifact.
2. Installer chỉ xác nhận package có thể được cài theo quy tắc package manager; loader vẫn có thể gặp architecture, binary format, ABI hoặc dependency mismatch.
3. Loader kiểm tra và map executable, resolve dependency, thiết lập process state và chuyển điều khiển tới entry point/host.
4. Worker là đơn vị runtime dùng để thực thi task; kernel thread là execution entity do OS scheduler quản lý. Nhiều task có thể dùng chung worker/thread.
5. Container thường chia sẻ kernel host; image chứa userland và application dependencies.
6. Wrapper có thể đại diện resource logic, pool lease hoặc nhiều trạng thái; một OS handle có thể được share hoặc duplicate.
7. Kernel không biết semantics của transaction hoặc message delivery; database/broker và application contract quyết định commit, rollback, ack hoặc requeue.
8. Queue depth, runnable/waiting task, worker busy/blocked, queue wait, downstream latency, CPU quota throttling và cancellation/retry.
9. Symbol chứa mapping địa chỉ tới source/type/function; symbol từ build khác có thể giải mã sai địa chỉ và stack.
10. Artifact selection, OS loader, dynamic dependencies, runtime host initialization, permission và security policy.

## 34. Tự kiểm tra — bài lập bản đồ ngắn

Với một ứng dụng bất kỳ, hãy viết tối đa một trang trả lời:

1. Artifact cuối cùng được triển khai là gì?
2. Nó được tạo từ những input/build tools nào?
3. Target CPU/OS/ABI/runtime dependency là gì?
4. Ai nạp artifact và resolve dependency?
5. Process hoặc execution context nào được tạo?
6. Runtime cung cấp scheduler, memory, I/O hoặc lifecycle service nào?
7. OS quản lý thread, memory, handle và network resource nào?
8. External system nào giữ trạng thái ngoài process?
9. Một request/job đi qua những component nào?
10. Nếu process chết đột ngột, tài nguyên và side effect nào còn lại?

Đánh dấu mỗi câu trả lời là **đã xác minh**, **suy luận có cơ sở** hoặc **chưa biết**.

## 35. Rubric tự đánh giá

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
| --- | --- | --- | --- |
| Artifact inventory | Thiếu phần lớn artifact | Có artifact chính nhưng thiếu producer/consumer | Đủ artifact, producer, consumer và evidence |
| Target compatibility | Chỉ ghi tên OS | Có architecture/OS | Có ISA, ABI, loader, version và dependency |
| Startup map | Không có thứ tự | Có các bước chính | Có loader, runtime init, config và readiness |
| Layer boundaries | Trộn runtime với OS | Phân biệt một phần | Phân biệt runtime/process/kernel/hardware/external |
| Resource ownership | Không có owner | Có owner cho một số resource | Có create/use/release và recovery owner |
| Diagnosis | Đoán nguyên nhân | Có vài giả thuyết | Mỗi giả thuyết có evidence ủng hộ/bác bỏ |

Tổng điểm tối đa là 12. Điểm số giúp nhận ra phần còn thiếu; điều quan trọng hơn là không biến giả định thành dữ kiện.

## 36. Những lỗi thường gặp khi lập bản đồ

| Lỗi | Cách sửa |
| --- | --- |
| Gọi mọi file được triển khai là executable | Phân loại script, bytecode, library, manifest, config và package |
| Coi package là runtime | Ghi package chứa gì và runtime nào được cung cấp bên ngoài |
| Chỉ ghi OS, bỏ CPU/ABI | Mô tả target architecture, ISA, ABI và binary format |
| Cho rằng container có kernel riêng | Tách image userland khỏi host kernel |
| Coi task bằng thread | Đếm logical task, worker và kernel thread riêng |
| Coi pool entry bằng socket | Xác định abstraction, lease, transport socket và remote session |
| Coi process exit hoàn tất nghiệp vụ | Kiểm tra transaction, message, file durability và remote state |
| Gộp mọi dependency thành một danh sách | Vẽ dependency graph và chỉ ra load-time/runtime-time |
| Đoán từ tên file hoặc extension | Kiểm tra metadata/header/build identifier thực tế |
| Sửa ngay lớp đầu tiên nghĩ tới | Thu thập bằng chứng phân biệt giả thuyết trước |

## 37. Checklist hoàn thành bản đồ

- [ ] Đã liệt kê source và mọi artifact được phân phối.
- [ ] Đã xác định build host và target environment.
- [ ] Đã ghi architecture, ISA baseline, OS, ABI và binary format.
- [ ] Đã liệt kê dynamic/native/runtime dependencies.
- [ ] Đã xác định package/image và metadata.
- [ ] Đã vẽ loader/startup sequence.
- [ ] Đã phân biệt process, runtime, kernel và external service.
- [ ] Đã ghi resource owner và lifecycle.
- [ ] Đã phân biệt task, worker và kernel thread.
- [ ] Đã phân biệt runtime wrapper, OS handle và remote resource.
- [ ] Đã ghi quota/limit có ảnh hưởng.
- [ ] Đã xác định observability source cho mỗi lớp.
- [ ] Đã đánh dấu giả định chưa xác minh.
- [ ] Đã mô tả failure path và recovery path.

## 38. Ghi nhớ

Khi lập bản đồ từ tạo tác chương trình đến môi trường thực thi, hãy đi theo các câu hỏi:

1. **Chương trình được tạo ra từ đâu?** Source, generator, compiler, linker và build inputs nào?
2. **Artifact là gì?** Executable, library, script, bytecode, runtime component hay package?
3. **Artifact dành cho target nào?** CPU/ISA, OS, binary format, ABI và dependency version?
4. **Ai nạp nó?** OS loader, dynamic loader, interpreter, virtual machine hay application host?
5. **Execution context nào được tạo?** Process, address space, security identity, thread và handle?
6. **Runtime cung cấp gì?** Scheduler, memory services, I/O, timer, library và lifecycle?
7. **Kernel và hardware làm gì?** CPU scheduling, memory mapping, socket, file, driver và device?
8. **Trạng thái nào ở ngoài process?** Database, broker, remote session, lease và cloud resource?
9. **Ai sở hữu tài nguyên?** Ai tạo, dùng, đóng, persist hoặc phục hồi sau crash?
10. **Bằng chứng nằm ở đâu?** Build metadata, package manifest, loader log, runtime metrics, OS counters, trace và external telemetry?

Một bản đồ tốt không chỉ liệt kê tên thành phần. Nó mô tả đường đi của artifact, điều kiện target, thứ tự startup, ranh giới quản lý, dependency, ownership và nơi quan sát được bằng chứng. Khi có lỗi, hãy tìm lớp đầu tiên mà contract không được đáp ứng; khi process kết thúc, hãy phân biệt tài nguyên local do OS thu hồi với trạng thái nghiệp vụ hoặc remote state cần application cleanup và recovery.

Đối với **runtime của chương trình và phần mềm nói chung**, kỹ năng lập bản đồ này tạo nền tảng để hiểu chương trình được build, nạp, thực thi, sử dụng tài nguyên và vận hành trong môi trường thực tế như thế nào — bất kể chương trình được viết bằng ngôn ngữ hay công nghệ nào.
