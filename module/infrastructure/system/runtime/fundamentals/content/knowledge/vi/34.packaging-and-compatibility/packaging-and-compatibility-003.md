# Phụ thuộc vào kiến trúc CPU, hệ điều hành và ABI

## 1. Vì sao một gói phần mềm không chạy được trên mọi máy?

Một gói phần mềm có thể chứa executable, thư viện, dữ liệu và metadata. Để chạy được, các thành phần nhị phân phải phù hợp với CPU, hệ điều hành, định dạng binary, ABI và dependency có trên máy đích. Cùng tên ứng dụng hoặc cùng mã nguồn không bảo đảm binary tương thích.

Ví dụ, executable được build cho x86-64/Linux không thể mặc nhiên chạy trực tiếp trên ARM64/Windows. Ngay cả hai máy cùng dùng x86-64 và Linux, binary vẫn có thể thất bại nếu yêu cầu ISA extension mà CPU đích không có, cần phiên bản glibc mới hơn, hoặc phụ thuộc ABI khác.

Bài học thuộc chương **Đóng gói và tương thích** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Theo phạm vi module, runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài xét chương trình native, thư viện, runtime host, package và môi trường triển khai.

**Ý chính:** khả năng chạy của một binary là giao điểm của nhiều điều kiện: kiến trúc/ISA, hệ điều hành, binary format, ABI, thư viện/runtime, phiên bản nền tảng và cấu hình. Packaging cần mô tả đúng các điều kiện đó để cài đặt và chạy trên target phù hợp.

## 2. Tương thích là nhiều tầng

Một chương trình cần vượt qua nhiều lớp tương thích:

~~~text
Application behavior
        |
        v
Package metadata and dependencies
        |
        v
Runtime libraries / native libraries
        |
        v
ABI and binary format
        |
        v
Operating system APIs and kernel interface
        |
        v
CPU architecture and ISA features
        |
        v
Hardware
~~~

Một lớp không tương thích có thể khiến chương trình không cài được, không load được, không khởi động được hoặc chạy sai khi gặp một instruction/API cụ thể.

Khi đánh giá tương thích, hãy hỏi: CPU có thực thi được instruction không; OS có hiểu executable format không; ABI có khớp không; dynamic dependencies có sẵn không; API/kernel feature có được hỗ trợ không; package có khai báo đúng platform không?

## 3. Kiến trúc CPU và microarchitecture

**CPU architecture** hoặc instruction set architecture (ISA) định nghĩa hợp đồng mà mã máy sử dụng: instruction, register, memory model, exception và các tính năng kiến trúc.

**Microarchitecture** là cách một CPU cụ thể hiện thực ISA đó, ví dụ pipeline, cache, execution unit và branch predictor.

Hai CPU khác microarchitecture nhưng cùng hỗ trợ một ISA baseline có thể chạy cùng binary. Hiệu năng và mức tiêu thụ điện có thể khác nhau đáng kể.

Ngược lại, hai CPU có tên thương mại gần giống vẫn có thể khác feature ISA hoặc extension. Binary dùng extension không có trên CPU đích có thể phát sinh illegal instruction.

## 4. ISA và instruction extensions

Các họ ISA phổ biến gồm x86/x86-64, ARM/AArch64, RISC-V, Power ISA và một số kiến trúc mainframe hoặc embedded khác.

Một ISA có thể có nhiều extension hoặc feature:

- SIMD/vector instructions.
- Crypto instructions.
- Atomic operations.
- Bit manipulation.
- Matrix/vector acceleration.
- Virtualization features.

Khi build, compiler có thể tạo mã chỉ dùng baseline phổ biến hoặc tận dụng extension cụ thể. Nếu binary chứa instruction không được CPU đích hỗ trợ, chương trình có thể crash ngay khi thực thi đường mã đó.

Không nên chỉ ghi package là x86-64 rồi mặc định mọi CPU x86-64 đều chạy được. Cần biết binary yêu cầu ISA baseline/extension nào.

## 5. 32-bit, 64-bit và word size

32-bit và 64-bit thường liên quan tới độ rộng register, pointer và mô hình địa chỉ mà ABI/platform sử dụng. Khác biệt này ảnh hưởng:

- Kích thước con trỏ.
- Kích thước size_t hoặc kiểu native tương đương.
- Layout struct và alignment.
- Khả năng địa chỉ hóa memory.
- Calling convention và register usage.
- Kích thước binary và thư viện.

Một binary 32-bit có thể chạy trên OS 64-bit nếu OS hỗ trợ compatibility layer và có đủ thư viện 32-bit. Chiều ngược lại thường không thể chạy binary 64-bit trên OS/kernel chỉ hỗ trợ userland 32-bit.

### Data model

Kích thước kiểu long, int, size_t và pointer phụ thuộc data model/ABI:

| Data model | int | long | Pointer |
| --- | ---: | ---: | ---: |
| ILP32 | 32 bit | 32 bit | 32 bit |
| LP64 | 32 bit | 64 bit | 64 bit |
| LLP64 | 32 bit | 32 bit | 64 bit |

Nhiều Unix-like 64-bit dùng LP64; Windows 64-bit thường dùng LLP64. Code hoặc binary serialization giả định long luôn rộng bằng pointer có thể không portable.

## 6. Endianness và biểu diễn dữ liệu

**Endianness** mô tả thứ tự byte khi biểu diễn một giá trị nhiều byte trong memory:

- Little-endian: byte ít quan trọng hơn ở địa chỉ thấp hơn.
- Big-endian: byte quan trọng hơn ở địa chỉ thấp hơn.

Một số kiến trúc hỗ trợ nhiều chế độ hoặc có quy ước riêng cho một số giao tiếp. Không nên giả định mọi CPU hoặc thiết bị dùng cùng byte order.

Nếu chương trình ghi raw memory của struct vào file hoặc network, dữ liệu có thể phụ thuộc endianness, word size, padding và ABI. Định dạng dữ liệu portable nên quy định byte order, field width, encoding và version thay vì dump trực tiếp layout bộ nhớ.

## 7. Target architecture và target triple

Khi build phần mềm native, toolchain thường cần biết target platform. Một **target triple** có thể mô tả architecture/CPU family, vendor hoặc platform family, operating system và ABI/environment variant.

Ví dụ:

~~~text
x86_64-unknown-linux-gnu
aarch64-unknown-linux-gnu
x86_64-pc-windows-msvc
aarch64-apple-darwin
~~~

Định dạng và thành phần chính xác phụ thuộc toolchain. Triple giúp compiler chọn instruction, calling convention, object format, system headers và thư viện phù hợp.

### Build host và target

- **Build host:** máy chạy compiler/build tools.
- **Target:** nền tảng mà binary đầu ra sẽ chạy.

Hai nền tảng này có thể khác nhau khi cross-compilation. Không được nhầm thư viện của build host với thư viện cần cho target.

## 8. Hệ điều hành và userland

Hệ điều hành cung cấp nhiều lớp:

- Kernel và system call interface.
- User-space system libraries.
- Dynamic loader.
- Filesystem và device interfaces.
- Process/thread/synchronization API.
- Service manager và dịch vụ nền tảng.

Hai hệ điều hành cùng chạy trên một CPU architecture vẫn có thể dùng binary format, ABI, syscall interface và system API khác nhau.

Ví dụ, executable ELF cho Linux không tự động chạy như một PE executable trên Windows chỉ vì cả hai máy dùng x86-64.

## 9. Kernel compatibility và user-space compatibility

Kernel quản lý process, memory, device, filesystem và cung cấp system call. Userland gồm loader, libc/system libraries, runtime và ứng dụng.

Một chương trình có thể load được nhưng gọi system API không có trên OS version cũ; dùng syscall mới mà kernel cũ không hỗ trợ; cần user-space library mới dù kernel đủ mới; hoặc không tìm được dynamic loader dù file đã được cài.

Vì vậy, yêu cầu phiên bản OS cần mô tả cả kernel feature lẫn user-space dependency khi chúng ảnh hưởng tới ứng dụng.

## 10. Binary format: ELF, PE và Mach-O

OS loader cần hiểu định dạng executable/shared library:

| Binary format | Nền tảng thường gặp | Thành phần liên quan |
| --- | --- | --- |
| ELF | Linux, nhiều Unix-like | Program headers, sections, symbols, relocations, dynamic metadata |
| PE/COFF | Windows | Headers, sections, import/export tables, relocations |
| Mach-O | Apple platforms | Load commands, segments, symbols, dylib references |

Các định dạng này không thể thay thế trực tiếp cho nhau. Mỗi loader có quy tắc riêng về mapping, relocation, symbol resolution, dependency và initialization.

Một file có đúng phần mở rộng hoặc tên không bảo đảm binary format bên trong phù hợp.

## 11. Loader và quá trình nạp binary

Khi khởi chạy executable, OS loader hoặc runtime loader thường cần:

1. Kiểm tra định dạng và kiến trúc binary.
2. Tạo process address space và map các segment cần thiết.
3. Nạp hoặc tìm dynamic dependencies.
4. Áp dụng relocation.
5. Resolve symbols/imports.
6. Thiết lập stack, environment và startup state.
7. Chạy initializer theo quy tắc nền tảng.
8. Chuyển quyền điều khiển tới entry point.

Lỗi ở bất kỳ bước nào có thể làm chương trình không khởi động dù file đã được cài thành công.

## 12. ABI là gì và vì sao ảnh hưởng tương thích?

**Application Binary Interface (ABI)** là hợp đồng nhị phân giữa các thành phần đã biên dịch. ABI có thể quy định:

- Calling convention.
- Register dùng cho tham số và kết quả.
- Caller-saved/callee-saved registers.
- Stack layout và alignment.
- Data type size, alignment và struct layout.
- Symbol naming và name mangling.
- Exception/unwind convention.
- TLS, object layout hoặc runtime metadata theo nền tảng.

Hai binary có thể cùng ISA nhưng không tương thích nếu dùng ABI khác nhau.

### API compatibility khác ABI compatibility

API là hợp đồng ở mức mã nguồn và hành vi. ABI là hợp đồng ở mức binary. Giữ nguyên tên hàm không bảo đảm giữ nguyên ABI nếu kiểu dữ liệu, calling convention, struct layout hoặc symbol version thay đổi.

## 13. Calling convention và register mapping

Calling convention quy định caller truyền tham số và nhận kết quả thế nào. Các ABI có thể khác nhau về:

- Register nào chứa integer/pointer arguments.
- Register nào chứa floating-point/vector arguments.
- Tham số dư nằm ở stack ra sao.
- Register nào callee phải bảo toàn.
- Stack alignment tại call site.
- Hidden parameter cho aggregate return.

Ví dụ, Windows x64 và System V AMD64 dùng cách phân bổ tham số khác nhau dù cùng x86-64. Một thư viện được build theo ABI không phù hợp có thể nhận sai tham số hoặc phá trạng thái caller.

## 14. Data layout và struct packing

Layout của struct/record có thể phụ thuộc:

- Field type và kích thước.
- Alignment của từng field.
- Padding do compiler chèn.
- Packing options.
- ABI và compiler target.
- Bitfield representation.
- Enum size và underlying type.

Nếu hai binary trao đổi struct qua memory mà không thống nhất layout, field có thể bị đọc sai.

Để thiết kế interface ổn định, hãy dùng kiểu có kích thước cố định khi cần binary format ổn định; định nghĩa version và packing rõ ràng; dùng serialization thay vì dump raw struct; dùng opaque handle khi muốn che layout nội bộ; tránh expose bitfield hoặc kiểu native phụ thuộc compiler qua ABI công khai.

## 15. System call ABI

System call interface cũng có quy ước nhị phân: số syscall, register chứa tham số, cách truyền con trỏ, cách trả mã lỗi và quy tắc chuyển vào kernel.

Ứng dụng thường gọi system library thay vì tự phát sinh syscall. Thư viện chuyển lời gọi API thành syscall phù hợp và xử lý chi tiết platform.

Nếu chương trình tự dùng syscall trực tiếp, nó phụ thuộc chặt hơn vào OS, kiến trúc và ABI syscall. Kernel có thể thay đổi hoặc không hỗ trợ syscall trên phiên bản cũ.

## 16. System libraries và C runtime

Binary native thường phụ thuộc các thư viện user-space:

- libc hoặc system C library.
- Threading library.
- Math library.
- Runtime startup/support library.
- Dynamic loader.
- Crypto, graphics, networking hoặc platform framework.

Trên Linux, binary có thể phụ thuộc glibc hoặc musl. Hai môi trường này không phải lúc nào cũng tương thích ABI trực tiếp. Binary liên kết với glibc có thể yêu cầu symbol version mới hơn bản glibc có trên máy đích.

Package nên khai báo hoặc đóng gói dependency theo chính sách nền tảng. Không nên giả định mọi host đều đã cài đúng system library chỉ vì chúng có cùng tên OS.

## 17. Dynamic linking và shared library

Dynamic linking cho phép executable tham chiếu tới shared library được loader nạp khi chạy hoặc khi cần.

Lợi ích:

- Nhiều process có thể chia sẻ code pages.
- Có thể cập nhật thư viện riêng nếu ABI tương thích.
- Giảm việc đóng gói lặp lại cùng một thư viện.

Rủi ro:

- Thiếu thư viện khi chạy.
- Phiên bản không đáp ứng symbol/version requirement.
- Tìm nhầm thư viện cùng tên.
- ABI mismatch.
- Search path không an toàn hoặc bị thay đổi.

Package phải mô tả dependency động và đảm bảo loader có thể tìm đúng bản thư viện.

## 18. Static linking không loại bỏ mọi phụ thuộc nền tảng

Static linking đưa mã thư viện cần thiết vào binary tại build time. Cách này có thể giảm dependency shared library trên máy đích, nhưng không làm binary trở thành portable tuyệt đối.

Binary vẫn phụ thuộc ISA và CPU feature, OS binary format và system call behavior, kernel feature và permission, ABI của các interface còn dynamic, driver/device hoặc dịch vụ bên ngoài, plugin hoặc thư viện được nạp động sau đó.

Static linking cũng có thể làm binary lớn hơn và khiến cập nhật bản vá thư viện cần rebuild/redeploy ứng dụng.

## 19. Dynamic loader search path

Loader tìm shared library theo quy tắc của OS và binary metadata. Các nguồn có thể gồm system library directories, loader cache/configuration, RPATH/RUNPATH hoặc metadata tương đương, environment variable, application bundle directory và Windows DLL search rules.

Search path không an toàn có thể khiến process nạp thư viện giả mạo hoặc thư viện sai phiên bản. Với ứng dụng đặc quyền, cần tránh dựa vào thư mục có thể bị người không tin cậy ghi.

Không nên copy search path từ một OS sang OS khác; loader semantics khác nhau.

## 20. Symbol versioning và compatibility

Một shared library có thể export nhiều symbol hoặc version của symbol. Symbol versioning giúp binary yêu cầu đúng interface mà nó được build với.

Nếu binary cần symbol version mới nhưng máy đích chỉ có phiên bản cũ, loader có thể từ chối khởi chạy với lỗi unresolved version/symbol.

Các cơ chế versioning khác nhau giữa ELF, PE và Mach-O. Package cần khai báo minimum platform/library version và kiểm thử trên môi trường cũ nhất được hỗ trợ.

## 21. Runtime dependency

Một binary có thể cần runtime support ngoài system libraries:

- Runtime startup library.
- Exception/unwind support.
- Garbage collector hoặc object runtime.
- JIT/compiler runtime.
- Thread/task scheduler support.
- Native extension host.
- Runtime-specific metadata hoặc shared components.

Một số runtime được đóng gói kèm ứng dụng; số khác được cài chung trên máy. Nếu package yêu cầu runtime ngoài nhưng không khai báo, ứng dụng có thể chạy trên máy phát triển rồi thất bại trên máy sạch.

### Self-contained và framework-dependent

- **Self-contained deployment:** package chứa runtime/dependency cần thiết theo mô hình triển khai, giúp giảm yêu cầu cài runtime riêng nhưng có thể tăng kích thước.
- **Framework-dependent deployment:** package yêu cầu runtime/framework phù hợp đã có trên máy đích.

Tên gọi cụ thể phụ thuộc hệ sinh thái. Dù chọn cách nào, cần nêu rõ phiên bản runtime và kiến trúc target.

## 22. OS version và minimum deployment target

Binary có thể phụ thuộc API hoặc kernel feature chỉ có từ một phiên bản OS nhất định.

Các yêu cầu thường gồm minimum OS version, minimum kernel version, API level/platform SDK, minimum system library version, driver/device feature và security framework/certificate store capability.

Build với SDK mới không tự động có nghĩa binary chạy được trên mọi OS cũ. Compiler/linker có thể tạo tham chiếu tới API mới hoặc symbol chưa có trên target cũ.

## 23. Linux distribution và libc compatibility

Các bản phân phối Linux có thể khác nhau về glibc version, musl hoặc libc khác, dynamic loader path, library packaging và symbol versions, kernel version/configuration, system service và filesystem layout.

Binary build trên distro mới có thể yêu cầu glibc symbol version mà distro cũ không cung cấp. Build trên môi trường baseline cũ hơn có thể tăng khả năng chạy trên nhiều distro mới, miễn các dependency khác tương thích.

Linux kernel syscall ABI là một lớp; user-space ABI, libc và package conventions là các lớp khác. Cần chỉ rõ target environment thay vì ghi chung Linux.

## 24. Windows và runtime redistributables

Ứng dụng Windows có thể phụ thuộc Windows API và minimum Windows version, DLL hệ thống, Visual C++ runtime hoặc runtime redistributable khác, Windows SDK/API set, architecture x86/x64/ARM64, calling convention và compiler ABI.

Nếu thiếu runtime DLL, loader có thể báo không tìm thấy module. Nếu DLL tồn tại nhưng sai architecture hoặc không có export cần thiết, load cũng có thể thất bại.

Không nên tự copy DLL hệ thống tùy tiện vào package. Cần tuân theo quy tắc redistributable và servicing của nền tảng.

## 25. Apple platforms và universal binaries

Apple platforms dùng Mach-O và có các target khác nhau như macOS, iOS và các platform liên quan. Cùng architecture không có nghĩa binary dùng được trên mọi Apple OS vì API, entitlement, sandbox và minimum deployment target khác nhau.

**Universal/fat binary** có thể chứa nhiều architecture slices trong cùng một file, ví dụ x86-64 và arm64. Loader chọn slice phù hợp với máy chạy.

Universal binary giải quyết khác biệt architecture trong phạm vi platform được hỗ trợ; nó không làm một binary macOS trở thành binary iOS hoặc tự giải quyết mọi dependency.

## 26. Multi-architecture package

Một package repository có thể phân phối nhiều artifact:

~~~text
application/
    linux-x86_64/
    linux-aarch64/
    windows-x86_64/
    windows-arm64/
    macos-universal/
~~~

Package manager hoặc installer chọn artifact phù hợp với target. Cách tổ chức thực tế có thể dùng tên package, metadata, manifest hoặc multi-platform index.

Metadata cần mô tả OS/platform, CPU architecture, ISA feature baseline nếu cần, ABI/environment variant, minimum OS/runtime version, dependency và integrity information.

Không nên dựa vào tên file để chọn artifact nếu metadata có thể mô tả target rõ ràng hơn.

## 27. Cross-compilation

Cross-compilation là build trên một host nhưng tạo binary cho target khác.

~~~text
Build host: x86_64 Linux
Target:     aarch64 Linux

Compiler runs on x86_64
Compiler emits AArch64 object code
Linker uses AArch64 target libraries
Output runs on compatible AArch64 environment
~~~

Cross-compile cần compiler hỗ trợ target, target headers và libraries, sysroot phù hợp, linker và binary tools cho target, build scripts phân biệt build-time tool với target executable, cùng cấu hình target ABI và CPU feature.

Một lỗi phổ biến là build script chạy nhầm binary target như thể nó là build-host tool.

## 28. Sysroot và toolchain

**Sysroot** là cây thư mục đại diện cho môi trường target mà compiler/linker dùng để tìm headers, libraries và một số metadata nền tảng.

Sysroot giúp tránh vô tình link với thư viện của build host. Tuy nhiên, sysroot cần phù hợp với target architecture, ABI và libc, minimum OS/kernel environment, SDK version và toolchain/linker.

Nếu sysroot mới hơn môi trường đích, binary có thể tham chiếu symbol/API không có trên máy cũ.

## 29. Native extension và FFI

Một chương trình có virtual machine hoặc runtime portable vẫn có thể gọi native extension qua FFI. Extension đó thường được build riêng cho từng tổ hợp OS, CPU architecture, ABI/calling convention, runtime version/extension API và libc/system library.

Ví dụ, một module portable gọi native image codec có thể cần các binary codec riêng cho Linux x86-64, Linux ARM64 và Windows x64.

Để giảm rủi ro, hãy đóng gói artifact theo target, dùng ABI boundary ổn định, kiểm tra capability trước khi load extension, cung cấp fallback nếu phù hợp và báo lỗi rõ khi extension không có hoặc không tương thích.

## 30. Container image và kiến trúc CPU

Container image thường chứa userland và application dependencies cho một target architecture. Container không mang kernel riêng; nó dùng kernel host.

Image có thể khai báo platform như Linux/amd64 hoặc Linux/arm64. Multi-platform image manifest cho phép runtime chọn image variant phù hợp.

Container image vẫn phụ thuộc host kernel và system call compatibility, CPU architecture/ISA, native libraries bên trong image, driver/device access và runtime/container engine features.

Một Linux/amd64 image không chạy trực tiếp trên Linux/arm64 nếu không có emulation/translation phù hợp. Container cũng không làm Windows kernel tương đương Linux kernel.

## 31. Emulation và compatibility layer

Khi target khác host, có thể dùng:

- **CPU emulation:** mô phỏng instruction của ISA khác.
- **Dynamic binary translation:** dịch block mã nguồn sang host ISA khi chạy.
- **OS compatibility layer:** chuyển API/ABI của một môi trường sang môi trường khác.
- **Subsystem/virtualization:** cung cấp kernel hoặc execution environment tương thích.

Các cách này có mức độ tương thích khác nhau. Một compatibility layer có thể hỗ trợ phần lớn API phổ biến nhưng không phải mọi syscall, driver hoặc behavior đặc biệt.

Emulation giúp mở rộng phạm vi chạy nhưng thường thêm chi phí và có thể không hỗ trợ mọi feature.

## 32. CPU feature detection và runtime dispatch

Một ứng dụng có thể chứa nhiều code path: baseline dùng instruction phổ biến; optimized path dùng SIMD/crypto extension; fallback path cho CPU thiếu feature.

Runtime dispatch cần:

1. Phát hiện feature CPU theo API đáng tin cậy.
2. Kiểm tra OS đã bật/lưu trạng thái cần thiết cho feature đó chưa.
3. Chỉ gọi code path khi toàn bộ điều kiện thỏa.
4. Có fallback đúng semantics.
5. Kiểm thử trên CPU thiếu extension.

Chỉ kiểm tra model name hoặc giả định dựa trên tần số CPU không đủ. Nếu dispatch sai, chương trình có thể crash do illegal instruction.

## 33. Package metadata và dependency declaration

Package manager cần biết package phù hợp với môi trường nào. Metadata thường mô tả package name/version, OS/distribution/platform, CPU architecture, ABI hoặc libc requirement, minimum OS/runtime version, dependency/version constraints, optional feature/conflict, file ownership/entry point/install script và signature/checksum/provenance.

Metadata chính xác giúp package manager từ chối cài đặt không phù hợp trước khi binary được chạy.

Dependency constraints quá rộng có thể cài nhầm version không tương thích; quá hẹp có thể làm package khó cài trên hệ thống vẫn đáp ứng thực tế.

## 34. Package format và package manager

Các hệ sinh thái có package format và quy tắc quản lý khác nhau:

- Debian package.
- RPM package.
- Windows installer/MSIX hoặc package format khác.
- Apple application bundle/package.
- Container image.
- Archive hoặc portable application bundle.

Package format quyết định cách metadata, file, dependency, install script và signature được biểu diễn. Một package format không tự làm binary bên trong portable sang OS khác.

## 35. Versioning và compatibility policy

Một sản phẩm nên công bố OS version thấp nhất được hỗ trợ, CPU architecture và ISA baseline, ABI/libc/runtime requirement, phiên bản shared library tối thiểu, runtime/SDK/API level, device/driver requirement và những platform không còn hỗ trợ.

Compatibility policy giúp người dùng và hệ thống triển khai biết target nào được hỗ trợ. Khi bỏ hỗ trợ một nền tảng, cần thông báo rõ và có lộ trình nâng cấp.

### Backward và forward compatibility

- **Backward compatibility:** phiên bản mới vẫn hỗ trợ artifact/interface cũ theo contract.
- **Forward compatibility:** thành phần cũ có thể xử lý dữ liệu/interface mới ở mức được quy định.

Không nên giả định một package cũ tự hiểu feature mới hoặc package mới luôn chạy trên OS cũ.

## 36. Security và integrity của package

Package cần bảo vệ cả nguồn gốc lẫn tính toàn vẹn:

- Chữ ký số hoặc signature verification.
- Checksum/integrity check.
- Repository đáng tin cậy.
- Provenance/build metadata.
- Kiểm soát dependency và update source.
- Quy trình cập nhật bảo mật.
- Kiểm tra install script và quyền thực thi.

Signature xác thực artifact được ký bởi key được tin cậy và không bị thay đổi sau khi ký theo cơ chế xác minh; nó không tự chứng minh code an toàn hoặc không có lỗ hổng.

## 37. Reproducible build và artifact theo target

Reproducible build giúp xác minh artifact được tạo từ source và build inputs xác định. Với nhiều target, cần ghi lại source revision, compiler/linker/toolchain version, target triple và CPU feature baseline, sysroot/SDK, dependency versions, build flags/environment và artifact checksum/signature.

Điều này hỗ trợ điều tra vì sao hai package cùng version nhưng binary khác nhau, hoặc vì sao một target có lỗi riêng.

## 38. Chẩn đoán lỗi tương thích

Khi binary không chạy trên máy đích, kiểm tra theo thứ tự:

1. **Architecture:** binary có đúng CPU architecture không?
2. **ISA features:** CPU có hỗ trợ instruction extension được dùng không?
3. **Binary format:** loader có nhận định dạng executable không?
4. **OS version:** API/kernel feature tối thiểu có sẵn không?
5. **ABI:** calling convention, data layout và symbol contract có khớp không?
6. **Dynamic dependencies:** loader có tìm được đúng shared libraries không?
7. **Runtime:** runtime support library có đúng version/architecture không?
8. **Package metadata:** artifact có được chọn đúng target không?
9. **Permission/policy:** OS có cho phép chạy hoặc load binary không?
10. **Device/external dependency:** driver, service hoặc thiết bị cần thiết có sẵn không?

### Triệu chứng gợi ý

| Triệu chứng | Lớp cần kiểm tra |
| --- | --- |
| Exec format error / bad image | Binary format, architecture hoặc executable header |
| Illegal instruction | ISA extension hoặc CPU feature baseline |
| Missing DLL/shared object | Dynamic dependency và loader search path |
| Undefined symbol/version | ABI, symbol export hoặc library version |
| Entry point/API not found | OS version hoặc platform API |
| Crash tại FFI boundary | Calling convention, layout, ownership hoặc ABI |
| Chỉ lỗi trên distro cũ | libc, symbol version, kernel hoặc system library |
| Container start fail trên ARM | Image architecture, emulation hoặc native build |

## 39. Ma trận kiểm thử tương thích

Không nên chỉ thử trên máy build. Một ma trận kiểm thử có thể gồm:

| Trục | Các biến thể cần xem xét |
| --- | --- |
| CPU architecture | x86-64, ARM64 và các target thực tế |
| ISA baseline | CPU cũ nhất và CPU có extension tối ưu |
| OS | Các OS/platform được công bố hỗ trợ |
| OS version | Minimum supported và bản hiện hành |
| ABI/libc | ABI variant, glibc/musl hoặc runtime ABI liên quan |
| Runtime | Phiên bản tối thiểu và phiên bản mới |
| Linking | Static, dynamic và plugin/native extension |
| Packaging | Installer, package manager, bundle hoặc container |
| Lifecycle | Fresh install, upgrade, rollback và uninstall |

Nếu ma trận quá lớn, chọn tổ hợp đại diện theo rủi ro, nhưng luôn kiểm tra minimum target, architecture khác nhau và đường dependency quan trọng.

## 40. Ví dụ tổng hợp: phát hành một công cụ dòng lệnh

Giả sử công cụ được phát hành cho Linux, Windows và macOS, hỗ trợ x86-64 và ARM64.

Một quy trình phát hành có thể:

1. Xác định target triple cho từng artifact.
2. Chọn CPU baseline phù hợp, không mặc định extension mới nhất.
3. Build với sysroot/SDK tương ứng.
4. Kiểm tra ABI và runtime dependencies.
5. Tạo artifact theo OS/architecture hoặc universal binary nếu nền tảng hỗ trợ.
6. Sinh package metadata và dependency declaration.
7. Kiểm tra dynamic loader trên máy sạch.
8. Ký artifact và tạo checksum/provenance.
9. Cài đặt, nâng cấp và chạy smoke test trên target thực.
10. Công bố minimum OS, CPU feature, runtime requirement và giới hạn hỗ trợ.

### Ví dụ artifact matrix

| Artifact | Target | Ghi chú |
| --- | --- | --- |
| tool-linux-x86_64 | Linux x86-64 | Phụ thuộc ABI/libc được công bố |
| tool-linux-aarch64 | Linux ARM64 | Build native hoặc cross-compile |
| tool-windows-x64 | Windows x86-64 | PE format và runtime DLL cần thiết |
| tool-windows-arm64 | Windows ARM64 | ABI và native dependency ARM64 |
| tool-macos-universal | macOS x86-64 + arm64 | Chứa nhiều architecture slices |

Tên artifact chỉ minh họa. Package thực tế cần metadata và signature phù hợp.

## 41. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Cùng mã nguồn nghĩa là cùng binary chạy được ở mọi nơi.» | Binary cần build theo ISA, OS, ABI và dependency của target. |
| «Cùng x86-64 là chắc chắn tương thích.» | CPU feature baseline, OS, ABI và library version vẫn có thể khác. |
| «64-bit chỉ có nghĩa pointer rộng 64 bit.» | Data model còn quyết định kích thước kiểu native, layout và ABI. |
| «Linux là một target duy nhất.» | Distro, libc, loader, kernel và userland có thể khác. |
| «Static linking loại bỏ mọi dependency.» | Binary vẫn phụ thuộc ISA, OS/kernel, driver, policy và external services. |
| «Cài package thành công nghĩa binary sẽ chạy.» | Loader, symbol resolution, permission và runtime dependencies vẫn có thể thất bại. |
| «Tên DLL/shared library giống nhau nghĩa ABI giống nhau.» | Cần kiểm tra architecture, symbol version, ABI và behavior. |
| «Cross-compile chỉ cần đổi tên output.» | Cần target compiler, sysroot, headers, libraries và linker phù hợp. |
| «Container image chứa kernel nên chạy ở mọi host.» | Container chia sẻ kernel host và vẫn phụ thuộc architecture/kernel features. |
| «Universal binary chạy trên mọi OS của vendor.» | Nó chỉ chứa nhiều architecture slices trong phạm vi platform được build. |
| «Package signature chứng minh phần mềm an toàn.» | Signature xác thực nguồn ký và integrity, không chứng minh code không có lỗi. |
| «Chỉ cần test trên máy mới nhất.» | Cần test minimum supported target và các ABI/dependency boundary. |

## 42. Tự kiểm tra

**Câu 1.** Vì sao binary x86-64/Linux không mặc nhiên chạy trên ARM64/Linux?

**Câu 2.** CPU architecture khác microarchitecture ở điểm nào?

**Câu 3.** Vì sao cùng x86-64 nhưng một CPU có thể gặp illegal instruction?

**Câu 4.** ILP32, LP64 và LLP64 mô tả điều gì?

**Câu 5.** Vì sao ELF, PE và Mach-O không thể thay thế trực tiếp cho nhau?

**Câu 6.** ABI ảnh hưởng tới khả năng tương thích giữa executable và shared library như thế nào?

**Câu 7.** Vì sao static linking không làm binary portable tuyệt đối?

**Câu 8.** Cross-compilation cần sysroot để giải quyết vấn đề gì?

**Câu 9.** Vì sao container image vẫn cần đúng architecture và tương thích kernel host?

**Câu 10.** Khi phát hành đa nền tảng, metadata package nên mô tả những yêu cầu nào?

### Gợi ý đáp án

1. Vì binary chứa instruction cho x86-64; ARM64 cần mã máy tương ứng hoặc emulation/translation.
2. Architecture định nghĩa ISA contract; microarchitecture là cách CPU cụ thể thực hiện ISA đó.
3. Binary có thể dùng extension như vector/crypto mà CPU đích không hỗ trợ.
4. Chúng mô tả kích thước của int, long và pointer trong data model; LP64 và LLP64 khác kích thước long trên nền tảng 64-bit.
5. Mỗi OS loader hiểu binary format, header, relocation và dependency metadata riêng.
6. ABI quyết định calling convention, register, stack, layout và symbol; mismatch có thể làm truyền tham số/return sai hoặc load thất bại.
7. Binary vẫn phụ thuộc CPU ISA, OS/kernel, permission, driver, dynamic plugin và dịch vụ ngoài.
8. Sysroot cung cấp headers/libraries/metadata của target để compiler-linker không lấy nhầm từ build host.
9. Container chia sẻ kernel host; image userland phải phù hợp CPU architecture và cần system call/kernel features tương thích.
10. OS/platform, architecture, ISA baseline, ABI/libc, minimum OS/runtime version, dependency, package version và integrity/signature.

## 43. Ghi nhớ

Khi đánh giá một binary hoặc package, hãy hỏi:

1. **Target CPU là gì?** Architecture, word size và ISA extension baseline nào?
2. **Target OS là gì?** Binary format, kernel feature và user-space API/version nào?
3. **ABI nào được yêu cầu?** Calling convention, data layout, symbol và runtime ABI có tương thích không?
4. **Dependency nào cần có?** libc, shared library, runtime support, driver và native extension?
5. **Package metadata có chính xác không?** OS, architecture, minimum version và dependency constraints đã được khai báo chưa?
6. **Artifact được build thế nào?** Native build hay cross-compile; sysroot/SDK và toolchain có đúng target không?
7. **Đã kiểm thử trên target thật chưa?** Minimum supported OS, CPU baseline, loader, upgrade và runtime behavior?

Khả năng tương thích của package phụ thuộc đồng thời vào CPU architecture/ISA, OS và kernel, binary format, ABI, runtime/system libraries cùng metadata dependency. Cùng architecture chưa bảo đảm cùng ISA feature; cùng OS chưa bảo đảm cùng libc hoặc userland; cùng API chưa bảo đảm cùng ABI. Static linking, container image, universal binary và emulation giải quyết những lớp khác nhau, mỗi cách vẫn có giới hạn riêng.

Đối với **runtime của chương trình và phần mềm nói chung**, mô tả target chính xác và kiểm tra từng lớp tương thích giúp chọn đúng artifact, tránh lỗi loader/ABI, đóng gói dependency đầy đủ và phát hành phần mềm có thể cài đặt, khởi chạy và vận hành trên những môi trường đã công bố hỗ trợ.
