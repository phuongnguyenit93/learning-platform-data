# Khác biệt giữa môi trường xây dựng và môi trường thực thi

## 1. Một artifact được tạo ở đâu và sẽ chạy ở đâu?

Một phần mềm thường được tạo ra trong một môi trường có compiler, build tool, SDK, thư viện phát triển, source code và các công cụ kiểm thử. Sau khi build, artifact được đưa tới một môi trường khác để chạy: máy chủ, container, thiết bị nhúng, máy người dùng hoặc nền tảng cloud. Hai môi trường này có thể khác nhau về hệ điều hành, kiến trúc CPU, thư viện, quyền, đường dẫn, biến môi trường, mạng và giới hạn tài nguyên.

**Môi trường xây dựng (build environment)** là tập hợp công cụ, dependency, cấu hình và tài nguyên được dùng để tạo artifact. **Môi trường thực thi (runtime environment)** là hệ thống thực tế cung cấp điều kiện để artifact được nạp, khởi chạy và hoạt động.

Build thành công chỉ chứng minh rằng quá trình tạo artifact đã hoàn thành trong môi trường build. Nó không tự chứng minh artifact có thể chạy ở môi trường đích. Artifact có thể thiếu shared library, yêu cầu ISA mới hơn CPU đích, dùng ABI không tương thích, phụ thuộc đường dẫn chỉ tồn tại trên máy build hoặc cần quyền mà service runtime không được cấp.

Bài học thuộc chương **Đóng gói và tương thích** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Trọng tâm là nhận diện các khác biệt giữa nơi tạo artifact và nơi thực thi, đóng gói dependency đúng phạm vi, và xác minh khả năng chạy trên môi trường đích.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Build environment** | Môi trường dùng để biên dịch, đóng gói và tạo artifact |
| **Runtime environment** | Môi trường cung cấp OS, runtime services, dependency và tài nguyên để chạy artifact |
| **Build artifact** | Sản phẩm được tạo ra, như executable, library, package, image hoặc bundle |
| **Build toolchain** | Compiler, linker, assembler, packager và các công cụ tạo artifact |
| **SDK** | Bộ công cụ/API/header/library hỗ trợ phát triển hoặc build cho một nền tảng |
| **Sysroot** | Tập header và library đại diện cho hệ thống đích khi cross-compile |
| **Target platform** | Nền tảng mà artifact được tạo ra để chạy |
| **Runtime dependency** | Thành phần cần có khi artifact được nạp hoặc thực thi |
| **Reproducible build** | Build có thể tái tạo artifact tương đương từ cùng đầu vào và điều kiện được kiểm soát |
| **Environment parity** | Mức độ tương đồng có chủ đích giữa các môi trường |

## 2. Ba môi trường cần phân biệt: build, host và target

Trong build thông thường, máy chạy compiler cũng là máy mà artifact hướng tới. Nhưng với cross-compilation, ba vai trò có thể khác nhau:

- **Build machine:** máy thực thi compiler và build tools.
- **Host machine:** máy mà công cụ được build sẽ chạy trên đó; thuật ngữ này thường xuất hiện khi xây compiler/toolchain.
- **Target machine:** máy hoặc nền tảng mà sản phẩm cuối cùng sẽ chạy.

Ví dụ, một developer dùng máy x86-64 để chạy cross-compiler tạo binary cho thiết bị ARM64. Build machine là x86-64; target là ARM64. Compiler itself có thể là công cụ host-native chạy trên x86-64 nhưng sinh artifact cho target ARM64.

~~~mermaid
flowchart LR
    A["Build machine"] --> B["Compiler / SDK / build tools"]
    B --> C["Build artifact"]
    C --> D["Package / deploy"]
    D --> E["Target runtime environment"]
    E --> F["Program executes"]
~~~

### 2.1. Build machine không phải target

Không nên dùng thông tin của máy build để tự suy ra target. CPU feature, OS version, filesystem layout và thư viện có trên máy build có thể không tồn tại ở target.

### 2.2. Build tool chạy trên host nhưng tạo mã cho target

Một compiler cross-platform cần ít nhất hai nhóm thông tin:

- Cách chạy công cụ trên build machine.
- ISA, ABI, system interface và dependency mà artifact target phải tuân theo.

Nhầm lẫn hai nhóm này có thể tạo ra binary hợp lệ trên máy build nhưng sai kiến trúc hoặc ABI cho target.

## 3. Thành phần của build environment

Build environment có thể bao gồm:

- Source code, generated source và resource files.
- Compiler, linker, assembler và build system.
- SDK, headers, import libraries và sysroot.
- Dependency dùng trong build/test.
- Build scripts, plugins và code generators.
- Environment variables và build flags.
- Credentials truy cập repository/artifact registry.
- Cache, temporary directory và filesystem.
- OS, architecture và CPU features của build worker.
- Network, package registry và nguồn dependency.

### 3.1. Build-time dependency

Build-time dependency chỉ cần để tạo artifact. Ví dụ compiler, code generator, header package, schema compiler hoặc minifier. Chúng không nhất thiết cần được cài trên máy chạy sản phẩm.

### 3.2. Build tool không mặc nhiên là runtime dependency

Một compiler có thể cần trên CI nhưng không cần trên production host nếu artifact đã được tạo hoàn chỉnh. Đóng gói compiler vào production image khi không cần thiết làm tăng kích thước và attack surface.

### 3.3. Build script cũng là một phần của chuỗi cung ứng

Build script có thể tải dependency, chạy generator hoặc thực thi code. Nếu script bị thay đổi hoặc dependency bị thay thế, artifact cuối cùng có thể khác dù source chính không đổi. Cần kiểm soát nguồn, version và quyền thực thi của build steps.

## 4. Thành phần của runtime environment

Runtime environment thường gồm:

- CPU/ISA và các feature được hỗ trợ.
- Hệ điều hành, kernel và system call interface.
- Dynamic loader và shared libraries.
- Runtime engine hoặc execution services nếu artifact cần.
- File system, mount, path và quyền truy cập.
- Environment variables, configuration và secrets.
- Network, DNS, proxy, certificate và endpoint.
- Clock, locale, timezone và encoding.
- Memory, CPU, thread, process, handle và I/O limits.
- Device driver, GPU hoặc accelerator khi cần.
- Container, VM, sandbox và policy quản trị.

Runtime environment không nhất thiết là một máy vật lý. Nó có thể là container, VM, process sandbox, thiết bị nhúng hoặc môi trường serverless. Điểm chung là nó cung cấp các điều kiện thực tế để chương trình hoạt động.

## 5. Build dependency và runtime dependency

Hai nhóm dependency có thể giao nhau nhưng không giống nhau:

| Dependency | Khi cần | Ví dụ |
|---|---|---|
| Compiler/toolchain | Build | Compiler, linker, assembler |
| SDK/header | Build hoặc phát triển | Header, import library, platform API |
| Code generator | Build | Schema generator, resource compiler |
| Test tool | Build/CI | Test runner, mock server, coverage tool |
| Shared library | Runtime nếu binary liên kết động | System library hoặc application library |
| Runtime engine | Runtime nếu artifact cần | VM engine, execution service |
| Native driver | Runtime nếu workload cần thiết bị | GPU/device driver |
| Configuration | Runtime | Port, endpoint, timeout |
| Secret/credential | Runtime hoặc deploy bootstrap | Certificate, token, password |

### 5.1. Static và dynamic linking

Với static linking, một phần code của library được đưa vào artifact lúc link. Điều này có thể giảm nhu cầu cài shared library tương ứng, nhưng không loại bỏ dependency của OS, kernel, loader, CPU feature hoặc các thư viện vẫn được link động.

Với dynamic linking, executable tham chiếu shared library được loader tìm và nạp lúc runtime. Nếu library thiếu, sai version hoặc sai ABI, chương trình có thể không khởi chạy.

### 5.2. Runtime dependency bắc cầu

Một thư viện có thể phụ thuộc thư viện khác. Artifact chỉ khai báo dependency trực tiếp nhưng loader/runtime còn phải tìm được toàn bộ dependency bắc cầu tương thích.

### 5.3. Dependency không chỉ là file thư viện

Một chương trình có thể phụ thuộc DNS, certificate authority, locale database, timezone data, device driver, service endpoint hoặc policy của host. Các thành phần này cũng cần được xem xét trong deployment contract.

## 6. Khác biệt về OS, kernel và system interface

Binary thường phụ thuộc object format, loader, system call interface và ABI của hệ điều hành. Artifact được build cho một OS không tự động chạy trên OS khác dù cùng CPU architecture.

### 6.1. Object format và loader

Executable/shared library có thể dùng định dạng khác nhau như ELF, PE/COFF hoặc Mach-O. Loader của target phải hiểu format, relocation, symbol và metadata tương ứng.

### 6.2. Kernel interface

Chương trình có thể cần system call hoặc kernel feature chỉ có ở phiên bản OS nhất định. Nếu target kernel quá cũ hoặc bị policy hạn chế, thao tác có thể thất bại dù binary load được.

### 6.3. Minimum supported OS

Artifact hoặc package nên công bố phiên bản OS tối thiểu và feature cần thiết. Build trên OS mới có thể vô tình dùng symbol/API không tồn tại trên OS cũ nếu không target đúng baseline.

### 6.4. User space và kernel space

Một container có thể mang user-space libraries riêng nhưng thường dùng kernel của host. Vì vậy container image không tự đóng gói một kernel độc lập. Kernel feature và compatibility vẫn phụ thuộc host.

## 7. Khác biệt về CPU architecture và feature

### 7.1. ISA

Binary chứa instruction cho một ISA cụ thể. Artifact x86-64 không tự chạy trực tiếp trên ARM64 nếu không có emulator hoặc binary translation phù hợp.

### 7.2. CPU feature baseline

Hai CPU cùng architecture có thể hỗ trợ extension khác nhau. Nếu build bật instruction mới nhưng target không hỗ trợ, chương trình có thể lỗi illegal instruction ngay khi đi vào code path đó.

### 7.3. Feature detection và dispatch

Ứng dụng phân phối tới nhiều loại CPU có thể:

- Build theo baseline chung thấp nhất.
- Kiểm tra CPU feature lúc runtime.
- Chọn implementation phù hợp.
- Đóng gói nhiều code path hoặc binary slice.

Feature detection phải kiểm tra đúng feature và điều kiện OS hỗ trợ, không chỉ so sánh tên CPU.

### 7.4. Word size và ABI

Pointer width, data model, calling convention, alignment và layout dữ liệu có thể khác giữa target. Binary phải được build cho đúng ABI và target data model. Không nên suy ra tương thích chỉ từ việc cả hai máy đều “64-bit”.

## 8. Cross-compilation và sysroot

Cross-compilation là quá trình dùng build machine để tạo artifact cho target khác. Toolchain cần biết target triple hoặc cấu hình tương đương, sysroot, header và library đích.

### 8.1. Sysroot

Sysroot cung cấp cây thư mục đại diện cho user-space của target, thường chứa header, library và metadata cần khi compile/link. Nó giúp compiler không vô tình lấy header/library của build host.

### 8.2. Lỗi trộn host và target dependency

Nếu linker lấy nhầm library của host, artifact có thể mang ABI hoặc object format sai. Build có thể thất bại ngay, nhưng cũng có trường hợp link được một phần rồi lỗi ở runtime hoặc trên target.

### 8.3. Kiểm tra artifact sau build

Không chỉ tin tên output. Cần kiểm tra architecture, object format, ABI tag, dynamic dependencies và CPU feature requirement bằng công cụ phù hợp với target.

### 8.4. Build tools chạy trên host, generated tools có thể chạy trên target

Một dự án cross-compile có thể cần code generator chạy trên build machine và binary generator khác được build để chạy trên target. Phải phân loại rõ công cụ nào là build-time executable, công cụ nào là sản phẩm target.

## 9. Cấu hình build và cấu hình runtime

### 9.1. Build-time configuration

Build-time configuration có thể quyết định:

- Feature nào được biên dịch vào artifact.
- Target architecture/OS/ABI.
- Optimization level.
- Debug symbol và instrumentation.
- Đường dẫn tài nguyên được đóng gói.
- Phiên bản hoặc build metadata.

### 9.2. Runtime configuration

Runtime configuration thường quyết định:

- Port và network endpoint.
- Đường dẫn dữ liệu/log/cache.
- Timeout và retry policy.
- Worker/concurrency limit.
- Feature flag có thể thay đổi khi triển khai.
- Credential và secret reference.

### 9.3. Không đóng cứng cấu hình theo máy build

Địa chỉ production database, credential hoặc path của máy CI không nên bị ghi cố định vào artifact. Artifact nên có thể triển khai qua nhiều môi trường bằng cấu hình bên ngoài có kiểm soát.

### 9.4. Build feature và runtime feature flag khác nhau

Build có thể loại bỏ hoàn toàn một feature khỏi artifact. Runtime flag chỉ bật/tắt code đã có trong artifact. Không thể bật một feature chưa được build hoặc chưa được đóng gói chỉ bằng environment variable.

## 10. Secrets và credentials

Build environment có thể cần credential để đọc repository hoặc tải dependency. Runtime environment có thể cần credential để gọi service, truy cập database hoặc decrypt dữ liệu. Hai nhóm cần được tách biệt.

Nguyên tắc:

- Không bake secret production vào source, build argument hoặc image layer.
- Không ghi credential vào artifact metadata hoặc build log.
- Dùng identity/credential riêng cho build pipeline và runtime workload.
- Cấp quyền tối thiểu và giới hạn thời gian sống.
- Lấy secret từ secret manager hoặc cơ chế triển khai được bảo vệ.
- Hỗ trợ rotation mà không cần rebuild artifact nếu contract cho phép.
- Redact secret trong diagnostics và crash report.

Một build token có quyền đọc source repository không nên tự động xuất hiện trong process runtime. Ngược lại, runtime service credential không nên được dùng để build artifact.

## 11. Filesystem, path và quyền truy cập

Đường dẫn tồn tại trên build machine có thể không tồn tại trên target. Ví dụ, build script dùng thư mục tạm của developer, hoặc binary tham chiếu absolute path trong workspace.

### 11.1. Relative và absolute path

Relative path phụ thuộc working directory. Absolute path phụ thuộc filesystem layout của target. Cả hai đều cần contract rõ:

- Working directory được đặt ở đâu?
- Resource nằm cạnh executable hay trong data directory?
- File có được mount vào container không?
- Service account có quyền đọc/ghi không?
- Path có thể thay đổi theo OS không?

### 11.2. Case sensitivity và path separator

Filesystem có thể phân biệt hoặc không phân biệt chữ hoa/thường; path separator và reserved name cũng khác nhau giữa OS. Tên file hợp lệ trên máy build có thể không hợp lệ hoặc trùng tên trên target.

### 11.3. File permission

Artifact có thể chạy trên máy build vì developer có quyền rộng, nhưng production service account không có quyền đọc file, ghi log hoặc tạo thư mục. Cần test với identity tương tự deployment thực tế.

## 12. Network, DNS, proxy và certificate

Build pipeline và runtime có thể dùng mạng theo cách khác nhau. CI có thể truy cập package registry qua proxy; production chỉ được phép kết nối các service nội bộ. Một endpoint hoạt động trong build test chưa chắc truy cập được từ runtime subnet.

Kiểm tra:

- DNS resolution và search domain.
- Egress/ingress policy.
- Proxy và no-proxy configuration.
- TLS trust store và certificate chain.
- Endpoint/service discovery.
- Firewall, routing và network namespace.
- Timeout, retry và connection limit.

Không nên đóng cứng IP hoặc hostname của môi trường build vào artifact nếu target cần endpoint khác. Dùng runtime configuration và service discovery phù hợp.

## 13. Locale, timezone, encoding và clock

Runtime environment có thể ảnh hưởng cách chương trình xử lý dữ liệu:

- Locale quyết định format số, ngày và quy tắc ký tự.
- Timezone ảnh hưởng chuyển đổi timestamp hiển thị.
- Encoding ảnh hưởng đọc/ghi text.
- Clock và clock synchronization ảnh hưởng timeout, certificate validity và timestamp.

Build/test trên máy có locale khác production có thể che giấu lỗi parse số hoặc ngày tháng. Dữ liệu lưu trữ và protocol nên dùng format xác định, không dựa vào locale mặc định của máy.

Với duration và deadline, dùng clock monotonic phù hợp; với timestamp lịch cần hiểu wall clock và timezone. Không nên dùng giờ địa phương không rõ timezone làm định dạng trao đổi.

## 14. Runtime resource limits và scheduler

Máy build thường có CPU/RAM lớn, quyền cao và ít giới hạn hơn production. Runtime có thể chạy trong container, VM hoặc service manager với quota:

- CPU quota/weight.
- Memory limit và swap policy.
- PID/thread limit.
- File descriptor/handle limit.
- Disk quota và I/O throttling.
- Network bandwidth và connection limit.
- Ephemeral storage.
- Execution deadline hoặc request budget.

Một chương trình vượt qua test trên workstation có thể bị OOM kill, không tạo được thread hoặc hết handle trên target. Cần kiểm tra dưới resource budget thực tế.

## 15. Container image không chứa toàn bộ môi trường host

Container image thường đóng gói application và user-space dependencies, nhưng container chia sẻ kernel host trong mô hình thông thường. Nó không tự mang theo:

- Kernel riêng.
- Mọi device driver của host.
- GPU runtime/driver tương thích.
- Host network route và DNS policy.
- Secrets hoặc mounted volumes chưa được cấp.
- CPU feature mà phần cứng không hỗ trợ.

### 15.1. Image giống nhau nhưng runtime khác nhau

Cùng image có thể hoạt động khác khi:

- Host kernel version/feature khác.
- CPU architecture hoặc feature khác.
- Volume mount/path/permission khác.
- Container memory/PID limit khác.
- DNS/proxy/network policy khác.
- Secret/config version khác.

### 15.2. Container không thay thế compatibility testing

Container giúp đóng gói user-space và giảm một số khác biệt, nhưng vẫn cần xác minh host kernel, device, runtime policy và resource constraints.

## 16. VM, container và thiết bị nhúng

| Môi trường | Những gì thường được đóng gói | Những gì vẫn phụ thuộc môi trường ngoài |
|---|---|---|
| Process trực tiếp trên OS | Executable và dependency theo package | OS, loader, ABI, library, permission, resource |
| Container | Application và phần lớn user-space dependencies | Host kernel, CPU, driver, mount, network, quota |
| System VM | Guest OS, virtual disk và ứng dụng | Hypervisor, CPU feature, virtual device, host resource |
| Thiết bị nhúng | Firmware/application image | Board revision, bootloader, peripheral, firmware và hardware |
| Serverless runtime | Artifact và metadata triển khai | Runtime platform, timeout, memory/CPU limit, IAM, network |

Không có kiểu đóng gói nào loại bỏ mọi dependency môi trường. Cần xác định boundary nào được đóng gói và boundary nào do platform cung cấp.

## 17. Hermetic build và reproducible build

### 17.1. Hermetic build

Hermetic build cố gắng giới hạn build chỉ sử dụng các input được khai báo, có version và được kiểm soát. Build không âm thầm phụ thuộc file, tool hoặc package tình cờ có trên máy developer.

Các thực hành thường dùng:

- Pin version compiler và dependency.
- Dùng toolchain/container build image đã định danh.
- Khai báo input/output của build step.
- Kiểm soát network access hoặc mirror dependency.
- Không đọc file ngoài workspace đã khai báo.
- Dùng cache theo content/hash và input đầy đủ.

### 17.2. Reproducible build

Reproducible build hướng tới tạo artifact giống hệt hoặc tương đương theo tiêu chí đã định khi build lại từ cùng source, toolchain và input. Có thể cần kiểm soát timestamp, file ordering, locale, random seed, absolute path và build metadata.

Hermetic build hỗ trợ reproducibility nhưng hai khái niệm không đồng nhất. Một build có input được kiểm soát vẫn có thể tạo output khác nếu toolchain không deterministic.

### 17.3. Vì sao reproducibility hữu ích?

- So sánh artifact giữa CI và release.
- Điều tra build bị thay đổi ngoài ý muốn.
- Tăng khả năng audit supply chain.
- Tái tạo bản phát hành cũ để sửa lỗi.
- Xác định khác biệt do source hay do môi trường build.

## 18. Artifact metadata, provenance và SBOM

Artifact nên có metadata đủ để biết nó được tạo cho target nào và từ input nào:

- Product/version/build ID.
- Target OS, architecture và ABI.
- Minimum OS/runtime version.
- Compiler/toolchain version.
- Dependency versions.
- Build configuration/feature set.
- Source revision và build provenance.
- Signature/checksum.
- SBOM hoặc danh sách thành phần phần mềm.

### 18.1. Provenance

Build provenance mô tả nguồn đầu vào và quá trình tạo artifact: source revision, builder identity, workflow, toolchain và dependency. Nó giúp xác minh artifact được tạo từ pipeline được tin cậy.

### 18.2. SBOM

Software Bill of Materials (SBOM) liệt kê các thành phần phần mềm và dependency có trong artifact hoặc package theo phạm vi được công bố. SBOM hỗ trợ inventory và vulnerability response; nó không tự chứng minh mọi dependency đều an toàn hoặc runtime đã cài đủ dependency ngoài package.

### 18.3. Signature và integrity

Checksum giúp phát hiện artifact bị thay đổi so với digest tham chiếu. Digital signature có thể xác minh artifact được ký bởi identity được tin cậy. Cần bảo vệ signing key và xác minh signature trước khi cài/chạy theo policy triển khai.

## 19. Version compatibility và deployment contract

Một artifact có thể yêu cầu:

- OS/ABI tối thiểu.
- CPU architecture/feature baseline.
- Runtime engine version.
- Shared library version.
- Database schema/protocol version.
- Device driver hoặc firmware version.
- Configuration schema version.
- External service API version.

Các yêu cầu này tạo thành deployment contract. Nếu một điều kiện không được đáp ứng, deploy có thể bị từ chối trước khi process khởi chạy.

### 19.1. Compatibility matrix

Có thể lập ma trận:

| Artifact | OS/runtime | Architecture | Dependency | Kết quả |
|---|---|---|---|---|
| Build A | OS version mới | x86-64 baseline | Library v3 | Supported |
| Build A | OS version cũ | x86-64 baseline | Library v2 | Unsupported nếu thiếu symbol |
| Build B | OS version mới | ARM64 | Library v3 ARM64 | Supported nếu ABI khớp |
| Build B | OS version mới | x86-64 | Library v3 ARM64 | Incompatible architecture |

Ma trận thực tế cần dùng version và target cụ thể của sản phẩm.

### 19.2. Backward và forward compatibility

- **Backward compatibility:** phiên bản mới vẫn chấp nhận artifact/data/client cũ theo contract.
- **Forward compatibility:** phiên bản cũ có thể xử lý một phần input hoặc protocol mới theo quy tắc được thiết kế.

Không nên giả định hai chiều tương đương. Deployment cần quy định thứ tự nâng cấp, migration và rollback.

### 19.3. Database và external schema

Artifact có thể chạy được nhưng thất bại vì database schema hoặc message contract không tương thích. Migration nên có kế hoạch expand/contract khi cần triển khai rolling update: phiên bản cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp.

## 20. Dev, test, staging và production

Các môi trường thường khác nhau có chủ đích:

| Môi trường | Mục tiêu | Khác biệt cần quản lý |
|---|---|---|
| Development | Phát triển nhanh | Tooling, debug, local dependency |
| CI/build | Tạo artifact và kiểm thử tự động | Toolchain, cache, network, credentials |
| Test | Xác minh behavior | Mock/service test, data và quota |
| Staging | Gần production để rehearsal | Topology, policy, dependency version |
| Production | Phục vụ workload thật | Security, availability, scale và observability |

### 20.1. Environment parity

Staging nên tương đồng với production ở những yếu tố ảnh hưởng hành vi: OS/runtime version, architecture, dependency, network policy, identity, resource limits và deployment topology. Không nhất thiết sao chép dữ liệu production hoặc secret production.

### 20.2. Parity không có nghĩa mọi thứ giống hệt

Staging có thể dùng service/data riêng, certificate riêng và capacity nhỏ hơn. Điều quan trọng là khác biệt phải được biết, có chủ đích và không làm mất khả năng phát hiện lỗi tương thích.

### 20.3. Production-only assumptions

Các giả định như hostname, path, quyền root, internet access hoặc số CPU lớn có thể chỉ đúng trên developer machine. Nên chạy test dưới identity, container limit và network policy gần production.

## 21. Kiểm tra trước khi triển khai

Một pipeline có thể xác minh theo từng lớp:

1. Kiểm tra artifact format, architecture và ABI.
2. Kiểm tra dynamic dependencies và runtime engine version.
3. Kiểm tra minimum OS/kernel và CPU feature.
4. Kiểm tra config schema và required keys.
5. Kiểm tra secrets/identity được cấp qua deployment mechanism.
6. Kiểm tra file path, permission, mount và working directory.
7. Kiểm tra DNS, endpoint, TLS và egress policy.
8. Kiểm tra resource limits và quota.
9. Chạy smoke test trong image/VM hoặc target tương ứng.
10. Chạy integration test với dependency thật hoặc môi trường tương đương.
11. Kiểm tra health, logs, metrics và rollback path.

### 21.1. Fail fast

Nếu thiếu dependency hoặc cấu hình bắt buộc, nên báo lỗi rõ ngay lúc startup thay vì chạy một phần rồi thất bại trong request đầu tiên. Error cần nêu key/dependency/version thiếu nhưng không lộ secret.

### 21.2. Smoke test không thay thế soak/load test

Smoke test xác nhận ứng dụng có thể khởi chạy và thực hiện một đường đi cơ bản. Nó không chứng minh hệ thống chịu tải, không leak resource và không hoạt động ổn định nhiều giờ. Cần bổ sung test theo rủi ro.

## 22. Chẩn đoán: chạy được ở build/test nhưng lỗi ở runtime

| Triệu chứng | Khác biệt có thể gây lỗi | Hướng kiểm tra |
|---|---|---|
| Loader báo thiếu library | Runtime dependency chưa được đóng gói/cài | Kiểm tra dependency tree và loader search path |
| Illegal instruction | CPU target thiếu feature | Kiểm tra ISA baseline và code path |
| Symbol not found | ABI/library version không khớp | Kiểm tra symbol/version và dependency |
| Permission denied | Runtime identity/quyền khác máy build | Kiểm tra service account, file/dir và device access |
| File not found | Path/working directory/mount khác | Kiểm tra runtime filesystem và resource packaging |
| DNS/connect timeout | Network policy, proxy hoặc endpoint khác | Kiểm tra DNS, route, egress và TLS |
| Certificate verify failed | Trust store/certificate khác | Kiểm tra CA bundle, hostname và clock |
| Parse date/number sai | Locale/timezone/encoding khác | Dùng format xác định và test theo runtime locale |
| OOM hoặc không tạo thread | Runtime quota thấp hơn build machine | Kiểm tra cgroup, memory/PID/thread limit |
| Chỉ lỗi khi chạy trong container | Host kernel, mount, capability hoặc device khác | So sánh container và host contract |
| Chỉ lỗi sau rolling upgrade | Schema/protocol hoặc mixed versions | Kiểm tra compatibility và migration order |

## 23. Ví dụ: build trên workstation, chạy trong production container

Giả sử ứng dụng được build trên workstation có:

- CPU x86-64 mới hỗ trợ instruction extension.
- Shared library mới nhất.
- Working directory là workspace của developer.
- User có quyền ghi thư mục hiện tại.
- DNS truy cập được mọi endpoint.
- Không có memory/PID quota đáng kể.

Production lại chạy trong container với:

- CPU baseline thấp hơn.
- Image user-space tối giản.
- Service account không có quyền root.
- Read-only root filesystem.
- Chỉ mount một data directory.
- Egress allowlist.
- Memory và PID limit.

Artifact có thể gặp lỗi dù build/test trên workstation thành công. Cần:

1. Build theo CPU baseline production.
2. Đóng gói shared library cần thiết hoặc khai báo dependency đúng.
3. Dùng data directory được mount và cấu hình rõ.
4. Chạy dưới service identity thực tế.
5. Cấp đúng quyền ghi cho log/cache/temp.
6. Khai báo endpoint qua runtime config.
7. Test dưới memory/PID limit và egress policy tương tự production.

## 24. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Build thành công nghĩa là chạy được ở mọi máy.” | Artifact phụ thuộc target OS, ISA, ABI, libraries và runtime conditions. |
| “Build machine và target machine luôn giống nhau.” | Cross-compilation tách build machine và target. |
| “Compiler/SDK cần lúc build thì production cũng cần.” | Build tools thường không phải runtime dependency. |
| “Static linking làm artifact hoàn toàn độc lập môi trường.” | OS, kernel, CPU, loader, driver và một số dependency vẫn còn. |
| “Container chứa cả kernel host.” | Container thông thường chia sẻ kernel host. |
| “Cùng architecture nghĩa mọi CPU đều chạy được.” | CPU feature baseline có thể khác. |
| “Đóng gói dependency là đủ.” | ABI, OS API, permission, config, network và resource limits vẫn ảnh hưởng. |
| “Environment variable có thể bật mọi feature.” | Feature chưa được build/đóng gói không thể được bật bằng runtime flag. |
| “Config production có thể bake vào artifact.” | Endpoint và secret theo môi trường nên được cung cấp lúc deploy/runtime. |
| “Staging khác production không quan trọng.” | Khác biệt OS, policy, quota và topology có thể che giấu lỗi. |
| “SBOM chứng minh artifact an toàn.” | SBOM là inventory; cần thêm vulnerability analysis, provenance và policy. |
| “Checksum và signature là một.” | Checksum kiểm tra digest; signature xác minh nguồn ký theo trust policy. |
| “Smoke test chứng minh production-ready.” | Cần test compatibility, integration, load, failure và rollback theo rủi ro. |
| “Chỉ cần tăng quyền để sửa permission error.” | Cần xác định quyền tối thiểu mà runtime thực sự cần. |

## 25. Cách tư duy về build environment và runtime environment

~~~text
               BUILD ENVIRONMENT
       SOURCE / TOOLCHAIN / SDK / INPUTS
                    |
                 BUILD
                    |
              BUILD ARTIFACT
       FORMAT / ISA / ABI / DEPENDENCIES
                    |
             PACKAGE + PROVENANCE
                    |
                 DEPLOY
                    |
              RUNTIME ENVIRONMENT
      OS / LIBRARIES / CONFIG / IDENTITY
      NETWORK / DEVICE / LIMITS / POLICY
                    |
             COMPATIBILITY CHECK
                    |
             START + OPERATE
~~~

Build environment quyết định artifact được tạo ra như thế nào; runtime environment quyết định artifact có được nạp và hoạt động đúng hay không. Một artifact có thể build thành công nhưng không tương thích với OS, ABI, CPU, thư viện, quyền, cấu hình hoặc quota của target. Đóng gói cần mô tả rõ phần nào nằm trong artifact và phần nào do platform cung cấp.

Khi chuẩn bị phát hành, hãy xác định **build machine và target là gì, toolchain/sysroot nào được dùng, artifact yêu cầu ISA/ABI/OS nào, dependency nào cần lúc runtime, config/secret được cấp ở đâu, filesystem/network/identity/resource limit khác môi trường test ra sao và pipeline kiểm tra compatibility thế nào**. Hermetic build, provenance, compatibility matrix và test trên môi trường gần target giúp giảm lỗi “chạy được trên máy build nhưng không chạy được khi triển khai” trong runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
