# Tính di động của mã trung gian và giới hạn tương thích của mã native

## 1. Vì sao cùng một chương trình có thể chạy ở nơi này nhưng không chạy ở nơi khác?

Một chương trình có thể được viết một lần nhưng khi phân phối lại gặp nhiều kết quả khác nhau: chạy trên máy phát triển nhưng không chạy trên máy người dùng; chạy trên Linux nhưng không chạy trên Windows; chạy trên CPU x86-64 nhưng không chạy trên ARM64; chạy với runtime phiên bản mới nhưng lỗi với runtime cũ; hoặc load được executable nhưng thiếu thư viện native cần thiết.

Nguyên nhân là khả năng di động (portability) không chỉ phụ thuộc vào ngôn ngữ hoặc định dạng file. Một chương trình cần một tập điều kiện tương thích:

- Kiến trúc tập lệnh của CPU hoặc máy ảo đích.
- Định dạng mã và phiên bản runtime có thể thực thi định dạng đó.
- ABI, calling convention, data layout và quy tắc liên kết.
- API hệ điều hành và các dịch vụ nền tảng mà chương trình sử dụng.
- Thư viện, module, plugin và dependency cần thiết.
- Cấu hình, quyền, dữ liệu và điều kiện môi trường khi chạy.

Mã trung gian thường dễ di động hơn mã native vì nó được thiết kế để một runtime có thể thực thi trên nhiều kiến trúc. Tuy nhiên, mã trung gian vẫn phụ thuộc vào runtime, phiên bản bytecode, API và dependency. Mã native thường phụ thuộc chặt hơn vào kiến trúc CPU, ABI, hệ điều hành và thư viện nhị phân cụ thể.

Bài thuộc chương **Đóng gói và tương thích** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong module là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các ví dụ bytecode, IL, WebAssembly, executable và shared library chỉ minh họa các dạng artifact khác nhau; nguyên tắc áp dụng cho VM, interpreter, JIT/AOT runtime và phần mềm native.

Sau bài này, người học có thể:

- Phân biệt portability với compatibility.
- Hiểu vì sao mã trung gian có thể chạy trên nhiều CPU nhưng vẫn cần runtime phù hợp.
- Xác định các ràng buộc của native binary theo ISA, ABI, OS và dependency.
- Đọc target platform và target triple của artifact.
- Phân biệt source package, bytecode package, native package và universal/fat binary.
- Hiểu vai trò của dynamic linking, static linking, loader và runtime library.
- Đánh giá giới hạn của container, emulation và compatibility layer.
- Thiết kế versioning, packaging metadata và kiểm thử đa nền tảng.

## 2. Portability và compatibility là hai câu hỏi khác nhau

**Portability (tính di động)** hỏi một chương trình hoặc artifact có thể được chuyển sang môi trường khác với mức thay đổi nào. **Compatibility (tính tương thích)** hỏi hai thành phần hoặc hai phiên bản có thể làm việc với nhau đúng hợp đồng hay không.

Ví dụ:

- Một bytecode package có thể portable giữa x86-64 và ARM64 nếu cả hai có runtime tương thích.
- Một native library được build cho x86-64 Linux có thể không tương thích với ARM64 Linux dù cùng hệ điều hành.
- Hai phiên bản thư viện có thể cùng chạy trên một OS/CPU nhưng ABI khác nhau nên không thể thay thế trực tiếp.
- Một chương trình có thể load được trên runtime mới nhưng dùng API đã bị loại bỏ nên không còn tương thích ở mức hành vi.

Portability thường là thuộc tính của artifact cùng với tập môi trường mục tiêu. Compatibility là quan hệ giữa hai phía cụ thể: producer/consumer, caller/callee, application/runtime hoặc package/dependency.

## 3. Các chiều tương thích cần xem xét

| Chiều | Câu hỏi |
| --- | --- |
| CPU/ISA | Binary có chứa instruction mà CPU đích hỗ trợ không? |
| Binary format | Loader của OS có hiểu định dạng executable/library không? |
| ABI | Calling convention, symbol, layout và data width có khớp không? |
| OS API | Chương trình có gọi API tồn tại trên OS/version đích không? |
| Runtime | Runtime có hiểu bytecode, metadata và semantics cần thiết không? |
| Library | Dependency có đúng phiên bản, kiến trúc và ABI không? |
| Data/config | File, encoding, path và cấu hình có tương thích không? |
| Security policy | Identity, permission, sandbox và signing policy có cho phép chạy không? |
| Behavior | Các thành phần có giữ cùng semantics mà ứng dụng mong đợi không? |

Một package chỉ được xem là chạy được khi mọi chiều bắt buộc đều thỏa. Việc file tồn tại hoặc loader mở được binary chỉ xác nhận một phần rất nhỏ.

~~~mermaid
flowchart TD
    A["Package / artifact"]
    B["Format và runtime version"]
    C["OS và API profile"]
    D["CPU / ISA"]
    E["ABI và dependency"]
    F["Data, config và security policy"]
    G{"Mọi điều kiện bắt buộc đều thỏa?"}
    H["Có thể triển khai và kiểm thử"]
    I["Không tương thích: cần artifact / adapter khác"]
    A --> B --> G
    A --> C --> G
    A --> D --> G
    A --> E --> G
    A --> F --> G
    G -->|"Có"| H
    G -->|"Không"| I
~~~

## 4. Source code, mã trung gian và mã native

Có thể phân biệt ba dạng artifact phổ biến:

- **Source code:** biểu diễn chương trình ở mức ngôn ngữ nguồn. Cần compiler/interpreter và dependency phù hợp để thực thi.
- **Intermediate representation/code (IR/bytecode/IL):** biểu diễn trung gian mà một runtime hoặc compiler backend hiểu. Có thể được interpreter thực thi, JIT compile hoặc AOT compile.
- **Native machine code:** instruction được tạo cho một ISA và ABI cụ thể, thường được OS loader nạp trực tiếp hoặc thông qua thư viện.

~~~mermaid
flowchart TD
    A["Source code"]
    B["Compiler / frontend"]
    C["Intermediate code"]
    D["Interpreter"]
    E["JIT compiler"]
    F["AOT compiler"]
    G["Native machine code"]
    H["CPU / OS"]
    A --> B --> C
    C --> D --> H
    C --> E --> G --> H
    C --> F --> G
~~~

Không phải mọi hệ thống đều có đủ ba giai đoạn. Một số compiler tạo native code trực tiếp; một số runtime dùng bytecode; một số dùng IR nội bộ rồi tạo machine code. Sơ đồ thể hiện các đường triển khai thường gặp, không phải pipeline bắt buộc.

## 5. Vì sao mã trung gian có tính di động cao hơn?

Mã trung gian thường mô tả thao tác ở mức trừu tượng hơn instruction set của CPU. Runtime trên từng nền tảng chịu trách nhiệm thực thi hoặc chuyển mã đó thành machine code phù hợp.

Ví dụ:

- Bytecode của một VM có thể được interpreter trên nhiều kiến trúc.
- Runtime có JIT có thể compile cùng bytecode sang machine code khác nhau trên x86-64 và ARM64.
- WebAssembly module có thể chạy trên nhiều host có WebAssembly runtime tương thích.
- Một dạng IL có thể được runtime hỗ trợ trên nhiều OS/CPU nếu API và dependency cũng có mặt.

Điều này chuyển một phần công việc thích nghi nền tảng từ nhà phát triển ứng dụng sang runtime. Nhưng runtime không thể tự biến mọi API hệ điều hành hoặc native dependency thành portable.

## 6. Mã trung gian vẫn phụ thuộc runtime

Bytecode không phải một định dạng phổ quát mà mọi VM đều hiểu. Mỗi runtime có thể quy định:

- Magic number, file format và metadata layout.
- Opcode hoặc instruction set.
- Version của bytecode và metadata.
- Type system, verification rules và execution semantics.
- Garbage collection hoặc object model.
- Exception, threading và synchronization semantics.
- Native interface và cách resolve external symbols.

Một file bytecode dành cho runtime A không tự động chạy trên runtime B chỉ vì cả hai đều được gọi là VM. Runtime B cần hỗ trợ đúng format và semantics, hoặc có compiler/translator tương thích.

## 7. Bytecode version và runtime version

Runtime thường có một phạm vi phiên bản bytecode mà nó hiểu. Runtime mới có thể hỗ trợ bytecode cũ; runtime cũ có thể không hiểu opcode, metadata hoặc feature mới được compiler phát ra.

Một package cần mô tả:

- Phiên bản format tối thiểu.
- Phiên bản runtime tối thiểu/tối đa nếu có giới hạn.
- Feature hoặc extension bắt buộc.
- API profile hoặc platform target.
- Cách xử lý khi runtime quá cũ.

Không nên suy luận rằng “runtime phiên bản mới hơn luôn chạy mọi package cũ” hoặc “bytecode version giống nhau thì mọi API đều giống nhau”. Runtime có thể giữ format nhưng thay đổi API, security policy hoặc behavior ở một thành phần khác.

## 8. Ví dụ về bytecode và host runtime

Các hệ sinh thái có cách định nghĩa mã trung gian khác nhau:

| Hệ sinh thái | Artifact trung gian | Điều kiện để chạy |
| --- | --- | --- |
| JVM-based | Class file/bytecode | JVM hỗ trợ class-file version, bytecode feature và API cần thiết. |
| .NET | CIL/IL trong assembly | Runtime hỗ trợ IL, metadata, target framework và dependency. |
| WebAssembly | Wasm module | Engine hỗ trợ proposal/feature cần thiết và host cung cấp imports tương ứng. |
| Python | Bytecode/cache nội bộ của interpreter | Phải phù hợp implementation và phiên bản interpreter; không nên coi pyc là artifact portable giữa mọi Python runtime. |

Các ví dụ này không có cùng mức ổn định hoặc cam kết tương thích. Một định dạng có specification công khai vẫn có thể phụ thuộc host API, extension hoặc profile cụ thể.

## 9. WebAssembly: portable instruction format nhưng phụ thuộc host

WebAssembly định nghĩa một định dạng mã và execution model có thể được nhiều runtime triển khai trên nhiều kiến trúc. Tuy nhiên, module vẫn có thể cần host imports để đọc file, truy cập clock, tạo socket hoặc gọi dịch vụ.

Khả năng chạy phụ thuộc:

- Runtime hỗ trợ phiên bản và proposal mà module dùng.
- Host cung cấp imports đúng tên, kiểu và semantics.
- WASI hoặc API host tương thích nếu module phụ thuộc vào chúng.
- Memory/table limits và feature được bật phù hợp.
- Module không giả định một capability mà host không cấp.

Một Wasm module có thể hợp lệ theo format nhưng không instantiate được vì thiếu import. Portability của instruction format không đồng nghĩa portability của toàn ứng dụng.

## 10. API profile và platform dependency

Mã trung gian có thể gọi API trừu tượng do runtime cung cấp hoặc API gắn với một nền tảng. Ví dụ, một ứng dụng dùng API file/network tiêu chuẩn của runtime có thể portable hơn ứng dụng gọi trực tiếp một API chỉ có trên một OS.

Một **API profile** mô tả tập API mà package yêu cầu. Tập API đó có thể là:

- API chuẩn do runtime cung cấp.
- API theo target framework/version.
- API theo OS family.
- API extension do vendor cung cấp.
- Host imports hoặc capability do embedding application cấp.

Nếu package cần một API không có trên mọi nền tảng, phải khai báo rõ platform target hoặc cung cấp adapter/fallback.

## 11. Native binary bị ràng buộc bởi ISA

Native machine code được tạo cho một instruction set architecture (ISA) hoặc tập ISA cụ thể. Binary x86-64 không tự chạy trực tiếp trên CPU ARM64; binary ARM64 cũng không chạy trực tiếp trên x86-64 nếu không có emulation/translation.

Ngay trong cùng một họ CPU, binary có thể yêu cầu feature cụ thể:

- AVX/AVX2/AVX-512 trên một số CPU x86.
- NEON hoặc extension khác trên ARM.
- Instruction set version hoặc extension của RISC-V.
- Vector, crypto hoặc accelerator instruction tùy nền tảng.

Nếu compiler phát instruction mà CPU đích không hỗ trợ, chương trình có thể lỗi illegal instruction. Build target cần xác định baseline ISA và feature được phép dùng.

## 12. Target triple và target platform

Compiler thường cần biết target để tạo artifact. Một target triple có thể mô tả:

- Architecture: x86_64, aarch64, riscv64...
- Vendor hoặc platform family.
- Operating system.
- ABI/environment, ví dụ một biến thể libc hoặc calling convention.

Ví dụ dạng khái niệm:

~~~text
x86_64-unknown-linux-gnu
aarch64-unknown-linux-musl
x86_64-pc-windows-msvc
aarch64-apple-darwin
~~~

Tên triple thực tế và cách diễn giải phụ thuộc toolchain. Hai artifact cùng architecture và OS vẫn có thể khác ABI, libc, minimum OS version hoặc runtime dependency.

Không nên gọi một binary là “Linux binary” hoặc “Windows binary” rồi bỏ qua architecture và ABI.

~~~mermaid
flowchart LR
    A["Source / IR"]
    B["Toolchain"]
    C["Target triple + sysroot"]
    D["ISA-specific code"]
    E["OS binary format"]
    F["Loader + ABI + libraries"]
    G["Target machine"]
    A --> B --> C --> D --> E --> F --> G
~~~

## 13. ABI là ranh giới tương thích của native code

Application Binary Interface quy định cách binary components trao đổi:

- Calling convention và register/stack usage.
- Kiểu dữ liệu, width, alignment và struct layout.
- Symbol naming, export/import và versioning.
- Cách trả giá trị và truyền aggregate.
- Exception/unwind convention.
- Thread-local storage và một số quy tắc runtime.

Hai thư viện được build cho cùng CPU và OS vẫn có thể không tương thích ABI. Ví dụ, caller kỳ vọng một struct có field layout A nhưng library dùng layout B; hoặc caller và callee dùng calling convention khác.

### 13.1. API compatibility không đồng nghĩa ABI compatibility

Hai phiên bản có thể giữ nguyên tên hàm và ý nghĩa ở mức source API nhưng thay đổi binary layout hoặc calling convention. Khi đó source code có thể compile lại thành công nhưng binary cũ không thể dùng library mới an toàn.

Ngược lại, ABI có thể giữ nguyên nhưng behavior của API thay đổi theo cách làm ứng dụng sai logic. Cần kiểm tra cả source/API contract, ABI và behavior.

## 14. Native binary phụ thuộc hệ điều hành

Executable và shared library cần định dạng mà loader của OS hiểu:

- ELF trên nhiều hệ Unix-like.
- PE/COFF trên Windows.
- Mach-O trên macOS.

Các định dạng này có metadata, relocation, symbol, section và quy tắc loader khác nhau. Binary được build cho một định dạng không tự load được trên OS dùng định dạng khác.

Ngoài file format, native code còn có thể gọi OS API riêng: Win32, POSIX, Linux-specific API, Apple frameworks hoặc driver interface. Có thể dùng compatibility layer hoặc porting layer, nhưng không nên mặc định mọi API đều có bản tương đương.

## 15. libc, runtime library và C++ ABI

Native application thường phụ thuộc runtime library:

- C runtime/libc.
- C++ standard library và ABI implementation.
- Compiler runtime support.
- Unwinder và exception runtime.
- Threading, math hoặc sanitizer runtime.
- Runtime library riêng của vendor.

Trên Linux, khác biệt giữa glibc và musl có thể ảnh hưởng binary compatibility. Một binary được link với symbol/version của glibc mới có thể không chạy trên hệ thống chỉ có glibc cũ. Static linking có thể giảm một số dependency nhưng không loại bỏ mọi phụ thuộc kernel, loader hoặc dynamic plugin.

Với C++, ABI của compiler, standard library, exception, RTTI, allocator và layout class có thể tạo ràng buộc. Không nên giả định hai compiler hoặc hai phiên bản standard library có thể trao đổi object C++ tùy ý. C ABI với opaque handle và kiểu dữ liệu rõ thường được dùng để giảm coupling, nhưng vẫn cần hợp đồng ABI.

## 16. Dynamic linking và dependency resolution

Một native executable có thể phụ thuộc shared library. Loader tìm và nạp dependency lúc startup hoặc khi module được load động.

Dependency resolution có thể phụ thuộc:

- Library name và version.
- Search path và loader configuration.
- System library path.
- RPATH/RUNPATH hoặc cơ chế tương đương.
- Environment variables.
- Kiến trúc và ABI của dependency.
- Symbol version và export table.

Nếu thiếu library hoặc symbol, chương trình có thể không khởi động hoặc chỉ lỗi khi code path load module đó được sử dụng.

### 16.1. Search path là một phần của tính tương thích và bảo mật

Một chương trình có thể load nhầm library cùng tên từ thư mục khác. Search path không rõ ràng vừa gây lỗi compatibility vừa tạo rủi ro nạp mã không mong muốn.

Package nên xác định dependency rõ, ưu tiên đường dẫn và cơ chế loader có kiểm soát, tránh dựa vào working directory hoặc environment không tin cậy.

## 17. Static linking không làm binary độc lập tuyệt đối

Static linking nhúng một số library code vào executable, giúp giảm phụ thuộc shared library tại runtime. Nhưng binary vẫn phụ thuộc:

- ISA và CPU feature.
- Binary format và loader.
- System call và kernel behavior.
- Driver/device interface.
- File, certificate, locale hoặc resource bên ngoài.
- Plugin hoặc module được load động.
- Chính sách security và quyền truy cập.

Static linking cũng có trade-off về kích thước binary, cập nhật security fix, license obligations và việc nhiều process chứa bản code trùng nhau. Nó không phải câu trả lời mặc định cho mọi vấn đề phân phối.

## 18. Native library và plugin compatibility

Plugin native thường cần khớp với host về:

- Architecture và binary format.
- ABI/calling convention.
- Plugin API version.
- Struct layout và ownership rules.
- Runtime library và dependency version.
- Threading, callback và unload semantics.

Host có thể kiểm tra plugin metadata trước khi load. Tuy nhiên, metadata chỉ giúp phát hiện mismatch; nó không chứng minh plugin an toàn hoặc tuân thủ mọi semantics.

Một plugin build cho ABI version cũ có thể cần adapter hoặc compatibility shim. Nếu ABI thay đổi không tương thích, giải pháp an toàn thường là versioned interface, rebuild plugin hoặc tách plugin thành process với protocol ổn định.

## 19. Forward compatibility và backward compatibility

Hai khái niệm thường được dùng:

- **Backward compatibility:** phiên bản mới tiếp tục hỗ trợ artifact/client cũ.
- **Forward compatibility:** thành phần cũ có thể xử lý dữ liệu hoặc artifact mới ở mức được định nghĩa.

Forward compatibility khó hơn nếu định dạng mới thêm opcode, field hoặc semantics mà reader cũ không hiểu. Một reader có thể bỏ qua unknown fields trong schema data, nhưng không thể tự thực thi một instruction mới nếu runtime không biết ý nghĩa của nó.

Khi thiết kế format:

- Dùng version rõ ràng.
- Quy định cách xử lý unknown field/extension.
- Dành reserved field khi cần.
- Tránh thay đổi semantics hiện có một cách âm thầm.
- Xác định feature negotiation hoặc minimum runtime version.

## 20. Compatibility matrix

Một sản phẩm đa nền tảng nên lập ma trận môi trường hỗ trợ:

| Thành phần | Ví dụ giá trị cần kiểm tra |
| --- | --- |
| OS | Windows, Linux distribution, macOS, BSD... |
| Architecture | x86-64, ARM64, RISC-V... |
| Runtime | Runtime family, version và feature profile. |
| ABI | Calling convention, libc, C++ ABI, plugin ABI. |
| Dependency | Native library, system package, driver, plugin. |
| Packaging | Installer, archive, container image, app bundle. |
| Security | Signing, permission, sandbox và policy. |

Không nhất thiết hỗ trợ mọi tổ hợp. Cần công bố tổ hợp đã kiểm thử và phân biệt supported, tested, best-effort và unsupported.

Một ma trận lớn có thể có hàng trăm tổ hợp. Hãy chọn các tổ hợp đại diện theo mức độ phổ biến, rủi ro và khác biệt ABI; đồng thời kiểm tra riêng những target có dependency hoặc feature đặc biệt.

## 21. Các chiến lược phân phối artifact

Tùy loại chương trình, có thể phân phối:

- Source package để người dùng build trên môi trường đích.
- Bytecode/IL package cần runtime tương thích.
- Native executable riêng cho từng OS/architecture.
- Shared library/plugin theo từng ABI target.
- Universal/fat binary chứa nhiều slice kiến trúc.
- Container image cho một OS/architecture và runtime environment xác định.
- Bundle gồm application, runtime và một phần dependency.

Mỗi cách có trade-off về kích thước, startup, cập nhật, khả năng tái lập, quyền hệ thống và độ phức tạp hỗ trợ.

## 22. Source package và build tại nơi triển khai

Phân phối source cho phép compile theo toolchain và platform của người dùng. Tuy nhiên, build thành công phụ thuộc:

- Compiler và phiên bản compiler.
- Build system và build scripts.
- Header, SDK và system library.
- Compiler flags, feature detection và target triple.
- Dependency source/binary và package manager.
- Network, permission và môi trường build.

Source package không tự portable nếu code dùng API OS riêng hoặc giả định data model cụ thể. Build tại nơi triển khai cũng có thể tạo artifact khác nhau giữa máy, gây khó tái lập và hỗ trợ.

## 23. Bytecode package và bundled runtime

Một package mã trung gian có thể:

- Yêu cầu người dùng cài runtime riêng.
- Đóng gói runtime cùng ứng dụng.
- Chạy trên runtime do host cung cấp.
- Dùng runtime embedded trong một ứng dụng khác.

Bundling runtime giúp kiểm soát version và giảm “máy đích thiếu runtime”, nhưng làm package lớn hơn và tăng trách nhiệm cập nhật security fix. Dùng runtime hệ thống giúp chia sẻ update, nhưng compatibility có thể thay đổi theo môi trường đã cài.

Package cần công bố runtime version, feature requirement, platform API requirement và cách cập nhật runtime.

## 24. Native package theo target

Với native code, thường cần build artifact riêng cho mỗi tổ hợp target:

~~~text
application-linux-x86_64
application-linux-aarch64
application-windows-x86_64
application-windows-arm64
application-macos-arm64
application-macos-x86_64
~~~

Tên file chỉ minh họa cách phân loại. Một target thực tế còn cần xác định minimum OS version, ABI/libc, compiler runtime và CPU baseline.

Không nên đặt các binary khác kiến trúc vào cùng một package mà thiếu metadata hoặc cơ chế chọn artifact. Installer/launcher cần chọn đúng binary và báo lỗi rõ nếu platform không được hỗ trợ.

## 25. Universal/fat binary

Một số nền tảng hỗ trợ một file chứa nhiều bản machine code (slices) cho các kiến trúc khác nhau. Loader hoặc cơ chế launch chọn slice phù hợp với máy.

Ưu điểm:

- Người dùng nhận một artifact duy nhất.
- Installer đơn giản hơn.
- Có thể hỗ trợ nhiều kiến trúc trong cùng package.

Trade-off:

- Kích thước lớn hơn.
- Mọi slice cần được build, ký và kiểm thử.
- Dependency native bên ngoài vẫn phải có slice tương thích.
- Một số feature/OS version có thể khác giữa các slice.

Universal binary không có nghĩa một instruction stream chạy trên mọi CPU; file chứa nhiều biến thể native riêng.

## 26. Container portability có giới hạn

Container image đóng gói filesystem, application và dependency userspace theo một cấu hình. Nó giúp tái tạo môi trường userspace tốt hơn, nhưng container thường dùng kernel của host.

Do đó:

- Linux container cần kernel Linux tương thích trên host.
- Image phải khớp architecture hoặc có emulation phù hợp.
- Kernel feature và system call cần có trên host.
- Device, GPU, filesystem và network behavior phụ thuộc host.
- Runtime/container engine và security policy vẫn là điều kiện.

Container giảm khác biệt giữa các môi trường userspace, nhưng không biến một binary x86-64 thành ARM64 native và không đóng gói một kernel riêng như VM.

## 27. Emulation và compatibility layer

Khi artifact không chạy trực tiếp trên target, có thể dùng:

- **CPU emulation:** mô phỏng ISA khác.
- **Binary translation:** dịch instruction hoặc block code sang ISA host.
- **OS compatibility layer:** cung cấp API/ABI tương thích với một hệ điều hành khác.
- **Runtime compatibility:** triển khai lại runtime hoặc API để chạy bytecode/package.
- **Container/VM:** cung cấp môi trường hệ thống phù hợp hơn.

Các giải pháp này có thể mở rộng khả năng chạy, nhưng không bảo đảm mọi ứng dụng tương thích. Driver, kernel interface, timing, privileged instruction, anti-cheat, JIT, self-modifying code và behavior phụ thuộc nền tảng có thể gây giới hạn.

## 28. Hiệu năng và tính đúng đắn khi emulation

Emulation có thể tăng chi phí CPU và memory, đặc biệt khi phải dịch instruction hoặc chuyển đổi system call. Nhưng mức overhead phụ thuộc công nghệ, workload và host.

Một chương trình chạy được qua compatibility layer vẫn cần kiểm tra:

- Kết quả tính toán và semantics có đúng không.
- Threading, atomic operation và memory ordering có phù hợp không.
- File/network/permission behavior có tương đương không.
- Timing và latency có đáp ứng yêu cầu không.
- JIT và native extension có được hỗ trợ không.
- Error handling và signal/exception behavior có khác không.

“Khởi động được” chỉ là bước đầu; cần kiểm thử chức năng và hiệu năng trên đường chạy thực tế.

## 29. Cross-compilation và build reproducibility

Cross-compilation tạo artifact cho target khác với máy đang build. Toolchain cần biết target architecture, OS, ABI, sysroot và dependency target.

Các rủi ro:

- Dùng nhầm header hoặc library của host.
- Link vào dependency sai architecture.
- Compiler chọn CPU feature không có trên target.
- Sysroot không phản ánh minimum OS/library version.
- Build script chạy binary target trên host mà không có emulator.
- Artifact không tái lập do dependency hoặc build input thay đổi.

Một pipeline tốt pin toolchain và dependency, ghi target metadata, kiểm tra binary output và lưu provenance của build.

## 30. Versioning và compatibility contract

Package và library nên công bố:

- Package version.
- API version.
- ABI version nếu có binary interface.
- Bytecode/file format version.
- Minimum runtime version.
- OS/architecture target.
- Dependency constraints.
- Feature flags hoặc capability requirement.
- Migration/deprecation policy.

Version number một mình không đủ. Cần mô tả compatibility policy: phiên bản nào tương thích ngược, thay đổi nào phá ABI, unknown feature được xử lý ra sao và thời gian hỗ trợ runtime cũ.

## 31. Dependency bundling và system dependency

Có thể đóng gói dependency cùng application hoặc yêu cầu cài từ hệ thống:

| Chiến lược | Lợi ích | Rủi ro/trade-off |
| --- | --- | --- |
| Bundle dependency | Kiểm soát version và giảm thiếu library. | Package lớn, cập nhật security phải theo app. |
| System dependency | Dùng bản được hệ điều hành quản lý. | Version có thể khác giữa máy. |
| Plugin dependency | Có thể cập nhật/tách module. | ABI/version/load path phức tạp. |
| Static link | Giảm shared library dependency. | Binary lớn, update và license cần quản lý. |
| Dynamic link | Chia sẻ library và update độc lập. | Loader/search path/ABI dependency. |

Không có chiến lược tối ưu cho mọi ứng dụng. Cần cân bằng reproducibility, security patching, license, package size và trách nhiệm vận hành.

## 32. Package metadata và manifest

Một manifest tốt giúp installer, launcher hoặc runtime xác định artifact phù hợp:

- Tên và phiên bản package.
- OS và architecture.
- Runtime requirement.
- ABI/API version.
- Entry point và executable.
- Dependency list.
- Resource/data file.
- Capability/permission cần thiết.
- Signature/hash và provenance.

Metadata phải được kiểm tra thay vì chỉ tin tên file. Một package khai báo ARM64 nhưng chứa binary x86-64 vẫn là package sai; hash/signature giúp xác minh tính toàn vẹn và nguồn gốc nhưng không chứng minh code không có bug.

## 33. Reproducible build và software supply chain

Reproducible build hướng tới việc cùng source và build inputs tạo ra artifact giống nhau theo quy tắc được định nghĩa. Điều này giúp điều tra khác biệt và tăng khả năng xác minh nguồn gốc binary.

Các thành phần cần kiểm soát:

- Source revision.
- Compiler, linker và SDK version.
- Build flags và target triple.
- Dependency version và checksum.
- Generated code và build-time tools.
- Timestamp, path và environment ảnh hưởng output.
- Signing và release process.

Reproducibility không tự chứng minh source an toàn, nhưng giúp xác minh artifact được tạo từ inputs đã công bố. SBOM/provenance bổ sung thông tin dependency và quá trình build.

## 34. Code signing và platform policy

Một artifact tương thích về kỹ thuật vẫn có thể bị OS hoặc policy từ chối chạy:

- Signature không hợp lệ hoặc signer không được tin cậy.
- Package chưa được notarize/approved theo policy nền tảng.
- Executable bit hoặc file permission không đúng.
- SmartScreen, Gatekeeper, SELinux hoặc policy doanh nghiệp chặn.
- Runtime yêu cầu module được ký hoặc allowlist.

Signing giúp xác minh nguồn và phát hiện thay đổi sau ký; nó không chứng minh artifact tương thích ABI hoặc không có lỗ hổng. Cần kiểm tra cả signature, platform policy và runtime requirements.

## 35. Data portability và định dạng lưu trữ

Chương trình portable không chỉ cần binary chạy được. Dữ liệu mà nó đọc/ghi cũng cần có format ổn định:

- Endianness và integer width.
- Text encoding.
- Timestamp/time zone semantics.
- Path separator và case sensitivity.
- File permission và metadata.
- Schema version và unknown-field handling.
- Floating-point representation và rounding assumptions.

Không nên ghi raw memory layout của struct vào file rồi giả định có thể đọc trên mọi compiler/architecture. Dùng serialization format có schema/version hoặc wire format được định nghĩa rõ.

## 36. Kiểm thử compatibility trên ma trận nền tảng

Kiểm thử cần bao phủ các tổ hợp được hỗ trợ, không chỉ máy phát triển:

- OS/version.
- CPU architecture và feature baseline.
- Runtime/version và mode (interpreter/JIT/AOT).
- ABI và native dependency.
- Installation/upgrade path.
- Permission, signing và sandbox policy.
- Data format/configuration.
- Startup, first use và steady-state.

Có thể chia mức kiểm thử:

- **Build test:** artifact được tạo đúng target.
- **Load test:** loader/runtime nạp được artifact và dependency.
- **Smoke test:** chương trình khởi động và thực hiện một thao tác cơ bản.
- **Functional test:** hành vi và dữ liệu đúng.
- **Integration test:** native library, OS service và external dependency hoạt động.
- **Performance test:** latency/throughput đạt mục tiêu trên target.
- **Upgrade/rollback test:** phiên bản mới và dữ liệu cũ tương tác đúng.

## 37. Chẩn đoán lỗi portability và compatibility

Khi artifact chạy ở môi trường này nhưng lỗi ở môi trường khác, kiểm tra theo lớp:

| Triệu chứng | Điều cần kiểm tra |
| --- | --- |
| Illegal instruction | CPU architecture, ISA baseline và feature flags. |
| Executable format error | Binary format, architecture và OS loader. |
| Missing shared library | Dependency, search path, runtime library và architecture. |
| Undefined symbol | ABI version, export table và symbol version. |
| Bytecode rejected | Runtime version, format version và unsupported feature. |
| Import/function missing | Host API, WASI/profile hoặc plugin interface. |
| Chạy nhưng sai kết quả | Behavior/API compatibility, data layout, encoding và numeric semantics. |
| Chỉ lỗi trên OS cũ | Minimum OS/API/library version. |
| Plugin load fail | Plugin ABI, architecture, dependency và signature. |
| Container chạy trên host này nhưng không chạy host kia | Kernel feature, architecture, cgroup/device và container runtime. |
| Binary chạy nhưng bị chặn | Code signing, permission và platform security policy. |
| Upgrade làm hỏng dữ liệu | Schema/version migration và backward compatibility. |

### 37.1. Câu hỏi trước khi tuyên bố hỗ trợ một nền tảng

- Artifact được build cho target nào?
- Runtime và API version tối thiểu là gì?
- Native dependency nào được yêu cầu?
- Có dùng CPU feature ngoài baseline không?
- Binary có cần libc hoặc compiler runtime cụ thể không?
- Loader có tìm đúng dependency không?
- Plugin/FFI ABI có được version hóa không?
- Data/config có portable không?
- Signing và permission policy đã được kiểm tra chưa?
- Tổ hợp này đã được functional/integration test chưa?

## 38. Những nhầm lẫn thường gặp

**“Mã trung gian chạy ở mọi nơi.”** Không. Nó cần runtime hiểu đúng format, version, API và dependency.

**“Cùng VM nghĩa là cùng bytecode compatibility.”** Không. Runtime khác nhau có thể dùng format hoặc semantics khác; cùng runtime cũng có thể khác version.

**“Cùng OS là native binary tương thích.”** Không. Architecture, ABI, libc, CPU feature và minimum OS version vẫn có thể khác.

**“Cùng CPU architecture là chạy được.”** Không. Binary format, OS API, ABI và dependency có thể không khớp.

**“Container đóng gói cả kernel.”** Không. Container thường chia sẻ kernel host; VM mới cung cấp kernel guest riêng.

**“Static linking loại bỏ mọi dependency.”** Không. Kernel, loader, device, data và module động vẫn có thể là dependency.

**“Universal binary là một binary instruction stream cho mọi CPU.”** Không. Nó thường chứa nhiều slice native riêng.

**“Emulation bảo đảm ứng dụng hoạt động giống native.”** Không. Có giới hạn về API, driver, timing, performance và behavior.

**“API compatibility nghĩa là ABI compatibility.”** Không. Source/API có thể tương thích nhưng binary layout/calling convention đã thay đổi.

**“Signature hợp lệ nghĩa là package tương thích và an toàn.”** Không. Signature xác minh nguồn/tính toàn vẹn theo trust policy; nó không chứng minh behavior hoặc ABI.

## 39. Tình huống tự kiểm tra

**Tình huống A — Bytecode trên CPU khác.** Một bytecode package chạy trên x86-64 và ARM64. Vì sao có thể? **Cả hai môi trường có runtime hiểu bytecode và cung cấp API/dependency tương thích; runtime thực thi hoặc compile sang ISA riêng.**

**Tình huống B — Bytecode version.** Runtime cũ từ chối class file do compiler mới tạo. Nguyên nhân có thể là gì? **Format/opcode/metadata version hoặc feature mới vượt phạm vi runtime hỗ trợ.**

**Tình huống C — Native ISA.** Binary x86-64 được chép sang máy ARM64. Vì sao không chạy trực tiếp? **Machine instruction được tạo cho ISA khác; cần binary ARM64 hoặc emulation/translation phù hợp.**

**Tình huống D — ABI mismatch.** Caller và shared library cùng Linux x86-64 nhưng struct layout khác. Rủi ro gì? **Hai phía đọc sai field hoặc phá hỏng dữ liệu vì ABI không tương thích.**

**Tình huống E — libc.** Binary build trên hệ thống mới không chạy ở host cũ. Cần kiểm tra gì? **Symbol version và minimum version của libc/runtime dependency, cùng ABI target.**

**Tình huống F — WebAssembly.** Module validate thành công nhưng instantiate thất bại vì thiếu import. Điều đó có mâu thuẫn không? **Không.** Format hợp lệ không bảo đảm host cung cấp mọi capability/import mà module cần.

**Tình huống G — Container.** Image Linux x86-64 chạy trên host Linux ARM64 không có emulation. Có thể chạy native không? **Không.** Container không chuyển đổi ISA; cần image ARM64 hoặc cơ chế translation được hỗ trợ.

**Tình huống H — Static linking.** Binary đã link tĩnh nhưng vẫn lỗi trên kernel cũ. Vì sao? **Nó vẫn phụ thuộc system call và kernel behavior; static linking chỉ gộp một số thư viện vào binary.**

**Tình huống I — Plugin.** Host load plugin được nhưng gọi hàm gây crash. Cần kiểm tra gì? **Plugin ABI, calling convention, struct layout, ownership và version contract.**

**Tình huống J — Universal binary.** Package có slice x86-64 và ARM64 nhưng thiếu native dependency ARM64. Kết quả? **Slice ARM64 có thể được chọn nhưng dependency không load được; mọi dependency cũng cần target tương thích.**

**Tình huống K — Data portability.** Chương trình ghi raw struct lên file trên máy little-endian rồi đọc trên kiến trúc có endianness khác. Rủi ro gì? **Field số có thể bị diễn giải sai; cần wire format và byte order được định nghĩa.**

**Tình huống L — Compatibility claim.** Nhà cung cấp nói “hỗ trợ Linux”. Cần hỏi thêm gì? **Architecture, distribution/libc, kernel baseline, runtime, dependency và các phiên bản đã kiểm thử.**

## 40. Ghi nhớ

Mã trung gian thường di động hơn native code vì runtime có thể thực thi hoặc compile nó cho nhiều kiến trúc. Nhưng portability luôn có điều kiện: runtime phải hiểu đúng format/version, API profile và dependency phải có mặt, host phải cung cấp các capability cần thiết. Bytecode không phải định dạng phổ quát cho mọi VM.

Native binary gắn với ISA, binary format, OS API, ABI, libc/runtime library, CPU feature và dependency. Cùng architecture hoặc cùng OS chưa đủ để bảo đảm tương thích. Container giúp đóng gói userspace nhưng thường chia sẻ kernel; emulation và compatibility layer mở rộng khả năng chạy nhưng có giới hạn về API, behavior và hiệu năng.

Hãy mô tả target platform và compatibility contract trong package metadata; version hóa bytecode, API, ABI và plugin interface; quản lý dependency, signing và provenance; kiểm thử trên ma trận OS/CPU/runtime thực sự được hỗ trợ. Một artifact chỉ portable trong phạm vi môi trường đã được xác định và kiểm chứng, không phải chỉ vì nó mang tên bytecode hoặc được đóng gói thành một file duy nhất.
