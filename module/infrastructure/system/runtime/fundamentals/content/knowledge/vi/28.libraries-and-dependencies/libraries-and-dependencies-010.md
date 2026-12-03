# Truy vết phụ thuộc thực tế để giải thích khác biệt giữa các môi trường

Một ứng dụng có thể chạy tốt trên máy phát triển nhưng lỗi khi triển khai lên máy khác, container, máy ảo hoặc server production. Hai môi trường có thể dùng cùng source code và cùng phiên bản ứng dụng nhưng vẫn nạp những thư viện khác nhau, chọn plugin khác nhau hoặc tìm thấy file phụ thuộc ở những vị trí khác nhau.

Để giải thích khác biệt đó, cần truy vết **phụ thuộc thực tế** của process đang chạy. Danh sách package khai báo trong source hoặc manifest chỉ là điểm bắt đầu. Nó chưa chắc phản ánh toàn bộ module đã được build vào binary, thư viện động mà loader đã nạp, plugin được tải muộn, system library, driver, runtime component hoặc tài nguyên mà ứng dụng tìm thấy qua search path.

Cần phân biệt ít nhất bốn lớp:

- **Declared dependencies:** phụ thuộc được khai báo trong manifest, build file hoặc cấu hình.
- **Resolved dependencies:** phiên bản và artifact mà package manager/build system đã chọn để tạo môi trường hoặc build.
- **Packaged dependencies:** những thành phần được đóng gói cùng ứng dụng hoặc artifact triển khai.
- **Loaded/active dependencies:** module, thư viện, plugin hoặc thành phần thực tế được process nạp và sử dụng trong một lần chạy cụ thể.

Các lớp này có thể khác nhau. Một dependency đã resolve có thể không được load trong execution path hiện tại; một plugin không xuất hiện trong manifest chính có thể được load động theo cấu hình; một system library có thể được cung cấp từ OS và không nằm trong package lock của ứng dụng.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Phương pháp truy vết áp dụng cho executable native, managed runtime, service, plugin host, ứng dụng desktop, container và hệ thống server; công cụ cụ thể phụ thuộc OS, loader, package manager và cách triển khai.

## 1. Vì sao cần truy vết phụ thuộc thực tế?

Khi một chương trình hoạt động khác nhau giữa hai môi trường, việc so sánh source code hoặc package manifest có thể không đủ. Cùng một dependency name có thể được resolve thành phiên bản khác; cùng một tên thư viện có thể trỏ tới file khác; loader có thể ưu tiên thư viện trong thư mục riêng thay vì system library; plugin có thể chỉ được nạp khi một feature được bật.

Ví dụ:

- Máy phát triển có thư viện native phiên bản mới trong system path.
- Container production chỉ chứa phiên bản cũ trong base image.
- Máy A có plugin tùy chọn, máy B không có.
- Một process khởi chạy từ working directory khác nên tìm nhầm file cấu hình hoặc module.
- Một dependency transitive bị nâng phiên bản dù dependency trực tiếp không đổi.
- Binary được build cho một ABI hoặc architecture khác.
- Một thư viện được tìm thấy từ cache hoặc thư mục cài đặt cũ còn sót lại.

Truy vết thực tế giúp trả lời: process đã nạp file nào, từ đường dẫn nào, phiên bản/hash nào, do thành phần nào yêu cầu, vào thời điểm nào và bằng cơ chế resolution nào.

## 2. Bốn trạng thái: declared, resolved, packaged và loaded

Không nên dùng từ “dependency” cho tất cả trạng thái mà không nói rõ.

| Trạng thái | Câu hỏi | Bằng chứng thường gặp |
| --- | --- | --- |
| Declared | Dự án yêu cầu phụ thuộc nào? | Manifest, build file, package declaration |
| Resolved | Hệ thống chọn artifact/version nào? | Lockfile, dependency resolution report, build graph |
| Packaged | Artifact triển khai chứa những gì? | Package inventory, image layers, archive contents, SBOM |
| Loaded/active | Process thực tế đã nạp hoặc kích hoạt những gì? | Module map, loader trace, process inspection, runtime diagnostics |

Một thư viện có thể được declared nhưng không resolved cho target cụ thể vì dependency có điều kiện. Một dependency đã resolved có thể bị tree-shaking hoặc static linking vào binary. Một file có trong package nhưng không được load. Một plugin được load động có thể không xuất hiện trong dependency tree tĩnh.

~~~mermaid
flowchart TD
    D["Declared dependencies"]
    R["Resolved artifacts"]
    P["Packaged components"]
    L["Loaded / active components"]
    D --> R
    R --> P
    P --> L
    X["Dynamic loading / OS components"]
    X --> L
    N["Static linking / bundling"]
    R --> N
    N --> P
~~~

Sơ đồ mô tả các nguồn bằng chứng thường gặp; luồng thực tế có thể khác theo build system và loader.

## 3. Dependency graph: mô hình hóa quan hệ phụ thuộc

Dependency graph biểu diễn các thành phần và quan hệ yêu cầu giữa chúng.

- **Node:** ứng dụng, package, library, plugin, runtime component hoặc system component.
- **Edge:** quan hệ phụ thuộc, liên kết, load, import, plugin registration hoặc service call.
- **Root:** executable, service hoặc module khởi đầu.
- **Transitive dependency:** thành phần được yêu cầu gián tiếp thông qua một dependency khác.

Ví dụ:

~~~text
Application
  -> Image module
      -> Compression library
          -> System C runtime
  -> Database adapter
      -> Network library
          -> TLS library
  -> Optional plugin
      -> Vendor SDK
~~~

Khi lỗi xuất hiện, cần lần theo đường đi từ root tới dependency liên quan. Một package trực tiếp có thể chỉ là nơi kéo vào dependency transitive gây xung đột.

Dependency graph cũng cần ghi loại cạnh. “Build-time dependency”, “runtime load dependency” và “network service dependency” có ý nghĩa khác nhau; gộp tất cả vào một đồ thị không phân loại có thể gây nhầm.

## 4. Direct, transitive, optional và runtime dependency

Các dependency có thể được chia theo vai trò:

- **Direct dependency:** ứng dụng khai báo hoặc gọi trực tiếp.
- **Transitive dependency:** được một dependency khác yêu cầu.
- **Optional dependency:** chỉ cần cho feature, platform hoặc cấu hình nhất định.
- **Development dependency:** dùng cho build, test, lint hoặc công cụ phát triển; không nhất thiết có mặt khi chạy.
- **Build dependency:** compiler, linker, generator hoặc toolchain tạo artifact.
- **Runtime dependency:** cần để chương trình thực thi.
- **Peer/shared dependency:** host và plugin cùng kỳ vọng một bản hoặc một contract chung.
- **System dependency:** được OS hoặc môi trường nền cung cấp.

Một package có thể đồng thời thuộc nhiều nhóm tùy ngữ cảnh. Ví dụ một compiler là build dependency của sản phẩm, nhưng lại là runtime dependency của một dịch vụ build chạy lâu dài.

Đừng kết luận package trong dev dependency list sẽ không xuất hiện trong production nếu build process đóng gói hoặc thực thi một phần công cụ đó ở runtime.

## 5. Package manager và dependency resolution

Package manager đọc các constraint, metadata repository, platform marker và policy rồi chọn phiên bản artifact phù hợp.

Kết quả phụ thuộc vào:

- Version range và constraint.
- Phiên bản package manager/resolver.
- Repository hoặc registry được cấu hình.
- Platform, architecture và ABI target.
- Feature flags, extras hoặc optional dependency.
- Thời điểm resolve và metadata hiện có.
- Quy tắc ưu tiên nguồn, mirror và cache.
- Lockfile và chế độ frozen/locked.

Cùng một manifest không có nghĩa mọi lần cài đặt đều chọn cùng artifact. Nếu không có lockfile hoặc lockfile không được dùng, resolver có thể chọn phiên bản mới hơn nằm trong constraint.

## 6. Manifest và lockfile có vai trò khác nhau

**Manifest** mô tả ý định hoặc constraint của dự án. **Lockfile** ghi lại một kết quả resolution cụ thể, thường bao gồm phiên bản, nguồn và checksum tùy hệ sinh thái.

| Thành phần | Manifest | Lockfile |
| --- | --- | --- |
| Mục tiêu | Khai báo dependency mong muốn | Khóa kết quả resolution |
| Version | Có thể là range | Thường là version cụ thể |
| Transitive dependencies | Có thể không liệt kê trực tiếp | Thường ghi lại toàn cây đã resolve |
| Nguồn artifact | Có thể chỉ định repository | Có thể ghi source và checksum |
| Platform variation | Có thể dùng condition/marker | Có thể có nhiều nhánh theo target |
| Dùng để tái tạo | Chưa chắc đủ | Giúp tái tạo resolution trong điều kiện tương thích |

Lockfile không đảm bảo toàn bộ môi trường runtime giống nhau. Nó có thể không khóa system library, driver, OS patch, environment variable, plugin cài ngoài, secret/config, kernel hoặc service từ xa.

Cần kiểm tra lockfile có được commit, có được CI sử dụng và có đúng với target platform hay không.

## 7. Build graph và runtime graph không giống nhau

Build system có thể resolve nhiều tool và library chỉ phục vụ quá trình biên dịch. Ngược lại, runtime có thể load plugin hoặc system component mà build graph không biết.

Một số khác biệt:

- Static library có thể được liên kết vào executable và không còn xuất hiện như module riêng khi process chạy.
- Shared library có thể được nạp bởi dynamic loader lúc process start.
- Plugin có thể được load muộn khi người dùng bật feature.
- Module có thể được tải qua reflection, script engine hoặc runtime import.
- Một executable có thể spawn child process với dependency graph riêng.
- Một dependency được gọi qua network là runtime service dependency, nhưng không phải loaded library trong address space.

Khi điều tra, cần hỏi đang muốn truy vết build inputs, packaged artifacts, loaded modules của một process hay toàn bộ service dependency chain.

## 8. Static linking, dynamic linking và bundling

**Static linking** đưa mã hoặc object code của dependency vào binary. Runtime không nhất thiết cần file thư viện riêng tương ứng, dù binary vẫn có thể phụ thuộc system ABI hoặc runtime khác.

**Dynamic linking** giữ tham chiếu tới shared library và loader tìm/nạp thư viện khi khởi động hoặc trong lúc chạy.

**Bundling** đóng gói dependency vào archive, application directory, image hoặc artifact theo quy tắc của nền tảng. Bundling không luôn đồng nghĩa static linking; file có thể vẫn được load riêng từ bundle.

~~~mermaid
flowchart TD
    A["Application source"]
    A --> S["Static library"]
    A --> D["Dynamic library"]
    A --> B["Bundled package"]
    S --> X["Một phần mã nằm trong executable"]
    D --> L["Loader tìm shared library"]
    B --> P["Runtime/package loader đọc từ bundle"]
~~~

Một binary có thể kết hợp cả ba cách. Để xác định nguồn gốc code, cần xem build metadata và kiểm tra artifact lẫn process thực tế.

## 9. Dynamic loader và thứ tự tìm thư viện

Khi executable yêu cầu một shared library, dynamic loader phải tìm file tương ứng. Cơ chế tìm kiếm có thể xét:

- Đường dẫn tuyệt đối hoặc tương đối được ghi trong binary.
- RPATH/RUNPATH hoặc cơ chế tương đương.
- Thư mục ứng dụng.
- Environment variable điều khiển loader.
- System library directories.
- Loader cache hoặc registry.
- Kiến trúc và ABI của file được tìm thấy.

Thứ tự chính xác khác nhau giữa OS và loader. Không nên lấy quy tắc của một nền tảng áp dụng cho nền tảng khác.

Một tên thư viện giống nhau không đảm bảo nội dung giống nhau. Ví dụ, hai file cùng tên có thể khác version, build flags, vendor patch, architecture hoặc checksum. Cần ghi lại đường dẫn canonical và hash khi so sánh.

## 10. Search path, working directory và environment variable

Module loader, runtime và ứng dụng có thể dùng các search path khác nhau để tìm dependency hoặc tài nguyên.

Một số nguồn ảnh hưởng:

- Working directory của process.
- Thư mục chứa executable.
- Thư mục module/package.
- Environment variable của loader hoặc runtime.
- Configuration file chỉ định plugin/module path.
- User profile hoặc home directory.
- System-wide installation path.
- Registry hoặc service configuration trên một số OS.
- Mount point và container filesystem.

Hai process chạy cùng binary nhưng có working directory hoặc environment khác nhau có thể chọn file cấu hình/plugin khác nhau.

Không nên dựa vào current working directory như một vị trí ổn định nếu service manager, scheduler hoặc container có thể khởi chạy process từ thư mục khác. Với tài nguyên quan trọng, nên dùng path được xác định rõ và log kết quả resolution.

## 11. Phiên bản hiển thị không đủ để nhận diện artifact

Một library có thể tự báo version string giống nhau nhưng binary khác nhau do:

- Vendor patch hoặc downstream patch.
- Build flags khác nhau.
- Debug/release hoặc feature khác nhau.
- ABI compatibility level khác.
- Architecture khác.
- Compiler/runtime khác.
- Backport security fix.
- Build từ source revision khác nhưng giữ version label.

Khi cần so sánh chính xác, thu thập nhiều lớp định danh:

1. Package name và version.
2. Source repository/registry và revision.
3. Artifact URL hoặc package source.
4. Checksum/hash.
5. Build ID hoặc debug identifier nếu có.
6. Architecture, ABI và build configuration.
7. Signer/provenance nếu quy trình phát hành yêu cầu.

Version string hữu ích để giao tiếp, nhưng hash/build identity giúp xác định file cụ thể.

## 12. Native library, system runtime và ABI compatibility

Một dependency native có thể phụ thuộc thêm vào:

- OS và phiên bản API.
- CPU architecture và instruction set.
- ABI/calling convention.
- C runtime hoặc language runtime.
- libc/CRT version.
- System framework hoặc driver.
- Symbol version và exported symbol.
- Kernel feature hoặc device interface.

Một package manager có thể cài đúng package version nhưng binary vẫn không chạy nếu target ABI không tương thích. Ngược lại, hai bản package có version khác nhau có thể cùng tương thích ABI.

Cần phân biệt **package compatibility**, **source/API compatibility** và **binary/ABI compatibility**. Chúng là những hợp đồng khác nhau.

## 13. Plugin và module được nạp muộn

Plugin thường không được load ở startup. Host có thể quét thư mục, đọc cấu hình, nhận yêu cầu từ người dùng hoặc gọi API load module khi một feature được kích hoạt.

Điều này khiến dependency graph thay đổi theo:

- Feature flag.
- User profile.
- Plugin discovery path.
- Permission hoặc policy.
- Event xảy ra trong runtime.
- Phiên bản plugin được cài thêm sau khi ứng dụng phát hành.
- Điều kiện platform hoặc device.

Một lần chụp module list ngay sau startup có thể bỏ sót plugin được load sau đó. Cần quan sát theo thời gian hoặc kích hoạt đúng execution path gây lỗi.

Plugin cũng có thể mang dependency riêng hoặc chia sẻ dependency với host. Nếu hai bên load hai bản library cùng tên nhưng khác ABI/state, có thể phát sinh lỗi khó chẩn đoán.

## 14. Duplicate dependency và xung đột phiên bản

Một process có thể vô tình sử dụng nhiều bản của cùng một thư viện:

- Hai plugin đóng gói hai bản dependency riêng.
- Một thư viện được load từ system path và một bản từ application directory.
- Runtime có nhiều module identity dù tên package giống nhau.
- Một phần code dùng shared singleton, phần khác dùng bản copy riêng.
- Dependency transitive kéo vào version không tương thích.

Không phải mọi duplicate đều lỗi. Isolation theo module có thể là chủ ý. Rủi ro xuất hiện khi hai bản chia sẻ object, memory, global state hoặc ABI contract không tương thích.

Cần kiểm tra module identity theo path/hash/version và xem dependency có được isolate hay share. Đặc biệt chú ý allocator, type identity, global registry, TLS state và object ownership khi trao đổi object giữa hai bản library.

## 15. Dependency có điều kiện và khác biệt theo platform

Manifest có thể chỉ định dependency theo OS, architecture, feature hoặc version runtime. Resolver có thể chọn cây khác nhau cho Linux, Windows, macOS, ARM64 hoặc x86-64.

Các nguyên nhân phổ biến:

- Platform marker hoặc conditional dependency.
- Optional feature/extras.
- Native package riêng theo ABI.
- Driver hoặc system package chỉ có trên một OS.
- Fallback implementation khi native extension không có.
- Feature detection lúc runtime.
- Environment variable bật/tắt backend.

Khi so sánh hai môi trường, đừng chỉ diff danh sách package tổng. Hãy xác định target markers và feature set đã thực sự được bật ở mỗi môi trường.

## 16. Environment drift: khác biệt tích lũy theo thời gian

**Environment drift** là sự khác biệt giữa môi trường thực tế và môi trường đã được định nghĩa hoặc kiểm thử trước đó.

Drift có thể đến từ:

- OS image hoặc system package được cập nhật ngoài lịch phát hành.
- Package được cài thủ công sau deployment.
- Lockfile không được dùng hoặc bị bỏ qua.
- Cache chứa artifact cũ.
- PATH/search path thay đổi.
- Plugin được thêm hoặc gỡ.
- Runtime hoặc driver được nâng cấp.
- Config/feature flag khác.
- Secret hoặc credential làm ứng dụng chọn backend khác.
- Container image tag trỏ tới image mới dù tên tag không đổi.

Một môi trường có thể drift dù source repository không thay đổi. Vì vậy, cần lưu inventory và provenance của artifact đã triển khai, không chỉ commit hash.

## 17. Container không tự bảo đảm dependency giống nhau

Container image giúp đóng gói user-space filesystem và dependency, nhưng process vẫn tương tác với kernel host, thiết bị, mount, network và runtime container.

Những phần có thể khác:

- Host kernel và kernel features.
- CPU architecture và instruction support.
- Device driver hoặc GPU runtime.
- Bind mount ghi đè thư mục trong image.
- Secret/config mount.
- Environment variable và startup command.
- Container base image được rebuild.
- Runtime security profile và capability.
- DNS, proxy và network policy.

Hai container cùng image digest vẫn có thể khác hành vi nếu mounts, environment, host kernel hoặc service bên ngoài khác nhau. Image tag không phải bằng chứng nội dung bất biến; nên ghi image digest và runtime configuration đã triển khai.

## 18. Child process có dependency graph riêng

Một ứng dụng có thể spawn executable khác để thực hiện công việc. Child process có address space, loader context và environment riêng.

Nó có thể chọn:

- Executable khác thông qua PATH.
- Runtime khác qua shebang hoặc launcher.
- Working directory khác.
- Environment variable kế thừa hoặc bị ghi đè.
- Plugin/config path riêng.
- System library theo loader của executable đó.

Vì vậy, inventory module của process cha không cho biết đầy đủ dependency của child. Khi trace lỗi, ghi process tree, executable path, command line, environment cần thiết và module map của đúng process gây lỗi.

Không nên thu thập hoặc log toàn bộ environment nếu có secret; chỉ ghi các biến liên quan đã được lọc.

## 19. Dependency qua network khác loaded library

Ứng dụng thường phụ thuộc vào database, API, message broker, identity provider hoặc service discovery. Những thành phần này là **service dependencies**, không phải shared library được nạp vào process.

Cần phân biệt:

- Local module dependency: được import/link/load trong process.
- OS/system dependency: do hệ điều hành cung cấp.
- External service dependency: được gọi qua network/IPC.
- Data/config dependency: file, schema, certificate, secret hoặc policy cần để hoạt động.
- Device dependency: driver, firmware hoặc thiết bị được runtime truy cập.

Một service call thất bại không có nghĩa loader thiếu thư viện. Tương tự, library load thành công không đảm bảo remote service tương thích hoặc sẵn sàng.

Đồ thị production nên thể hiện cả module edges lẫn service edges nhưng dùng loại cạnh riêng.

## 20. Truy vết dependency trong process đang chạy

Để biết process đã nạp gì, cần quan sát chính process đó, không chỉ xem manifest.

Các nguồn bằng chứng có thể gồm:

- Danh sách loaded modules/shared libraries.
- Đường dẫn file thực tế được map vào process.
- Loader diagnostic/log.
- Runtime module registry.
- Plugin manager inventory.
- Open file/handle inspection.
- Stack trace hoặc symbol information.
- Event trace ghi nhận module load/unload theo thời gian.

Trên Linux, một số cách quan sát:

~~~bash
# Shared objects đang được map vào process
cat /proc/1234/maps

# File và socket đang được process mở
lsof -p 1234

# Các dependency được khai báo trong ELF dynamic section
readelf -d ./app
~~~

readelf -d cho biết metadata dependency của ELF, không chứng minh tất cả module đã được load trong execution path. /proc/<pid>/maps phản ánh mapping tại thời điểm đọc; module có thể được load/unload sau đó.

Với binary không tin cậy, tránh chạy công cụ có thể thực thi target để phân tích dependency. Ưu tiên công cụ đọc metadata tĩnh và môi trường sandbox.

## 21. Công cụ quan sát trên Windows và macOS

Trên Windows, có thể kết hợp:

~~~text
# Liệt kê module của process bằng PowerShell (có thể cần quyền phù hợp)
Get-Process -Id 1234 -Module

# Xem dependency được khai báo trong binary bằng Developer Command Prompt
dumpbin /DEPENDENTS app.exe
~~~

Process Explorer hoặc công cụ tương đương có thể giúp quan sát DLL đang được load, đường dẫn và process owner. dumpbin /DEPENDENTS cho biết dependency tĩnh được khai báo trong binary; nó không liệt kê mọi DLL load động sau startup.

Trên macOS:

~~~bash
# Dependency được khai báo trong Mach-O binary
otool -L ./app

# Quan sát mapping của process (tùy quyền và phiên bản OS)
vmmap 1234
~~~

Công cụ và quyền truy cập thay đổi theo phiên bản OS. Luôn ghi rõ công cụ đang cho biết dependency khai báo, dependency resolve hay module đang thực sự được map.

## 22. Trace dynamic loading và module resolution

Nếu nghi ngờ loader chọn nhầm file, cần trace quyết định resolution ở thời điểm process khởi chạy hoặc load module.

Một số cách:

- Bật diagnostic mode của loader trong môi trường kiểm thử.
- Ghi log module name, requested version, resolved path và load result từ plugin manager.
- Theo dõi file access khi process mở thư viện.
- Ghi module load/unload event qua tracing facility của OS.
- Kiểm tra RPATH/RUNPATH, loader config và environment search path.
- So sánh resolved canonical path và hash giữa hai môi trường.

Ví dụ trên một số hệ Linux, loader hỗ trợ biến diagnostic **LD_DEBUG** cho binary tin cậy. Cách dùng và output phụ thuộc loader; không nên bật rộng trên production nếu log quá lớn hoặc làm lộ thông tin path.

Điều quan trọng là ghi nhận **quyết định resolution thực tế**, không chỉ suy đoán từ thứ tự thư mục trong tài liệu.

## 23. So sánh hai môi trường có kiểm soát

Khi môi trường A chạy được và B lỗi, thu thập inventory theo cùng schema:

| Nhóm | Trường cần so sánh |
| --- | --- |
| Application | Build ID, version, artifact hash |
| OS | Distribution/edition, version, kernel/build |
| Architecture | CPU architecture, ABI, instruction features |
| Runtime | Runtime name/version, configuration |
| Packages | Resolved name/version/source/hash |
| Native modules | Loaded path, file version, hash, ABI |
| Plugins | Plugin ID/version/path/load status |
| Loader | Search path, cache, resolution trace |
| Configuration | Feature flags, working directory, relevant env |
| Container/VM | Image digest, mounts, host/guest runtime |
| Services | Endpoint, protocol version, TLS/certificate metadata |
| Security | User identity, permissions, sandbox/capabilities |

So sánh cần cùng thời điểm hoặc cùng execution scenario. Nếu chỉ lấy snapshot ở startup của A và sau khi feature chạy ở B, module inventory có thể khác đơn giản vì execution path khác nhau.

## 24. Từ triệu chứng tới giả thuyết dependency

| Triệu chứng | Giả thuyết cần kiểm tra | Bằng chứng nên lấy |
| --- | --- | --- |
| Missing module/library | File không có hoặc loader không tìm thấy | Load error, search path, package/image inventory |
| Symbol not found | ABI/version hoặc binary không tương thích | Exported/imported symbols, library build ID |
| Crash sau khi load plugin | ABI mismatch, duplicate runtime hoặc ownership lỗi | Module path/hash, plugin version, stack trace |
| Chỉ lỗi trên một OS | Platform-specific dependency hoặc system API | OS/arch, native dependency graph, feature marker |
| Chỉ lỗi trong container | Mount, base image, kernel, env hoặc runtime config | Image digest, mounts, env diff, host kernel |
| Chạy được trên dev, lỗi production | Environment drift hoặc artifact khác | Build hash, lockfile, loaded module inventory |
| Module version hiển thị đúng nhưng hành vi khác | Vendor patch/build flags hoặc file khác | Hash, build ID, provenance |
| Feature chỉ lỗi sau khi bật | Lazy/dynamic plugin load | Trace theo thời gian, plugin registry |
| Child process lỗi | PATH, runtime hoặc environment riêng | Process tree, executable path, child module map |
| Lỗi TLS/network sau nâng cấp | System crypto/TLS library hoặc remote policy | Loaded crypto modules, protocol/cert trace |

Bảng này tạo giả thuyết, không khẳng định nguyên nhân. Cần xác minh bằng artifact và runtime evidence trước khi thay version hoặc cấu hình.

## 25. Quy trình truy vết thực tế

1. **Chọn đúng process và scenario:** xác định executable, PID, thời điểm và thao tác gây lỗi.
2. **Thu thập identity của artifact:** application version, build ID, hash và nguồn phát hành.
3. **Đọc declared dependencies:** manifest, build file và feature/platform conditions.
4. **Đọc resolved dependencies:** lockfile, package resolution report và build graph.
5. **Kiểm tra packaged content:** archive, application directory hoặc container image digest.
6. **Quan sát loaded modules:** module map, runtime registry và loader trace.
7. **Ghi đường dẫn thực tế:** canonical path, symlink resolution, hash và file version.
8. **Kiểm tra environment:** OS, architecture, ABI, runtime, search path, working directory, config và mounts.
9. **Mở rộng tới dependency transitive:** lần theo graph tới library hoặc service gây lỗi.
10. **Kiểm tra dependency ngoài process:** child process, driver, system service và network endpoint.
11. **So sánh A/B cùng scenario:** giữ cùng input, feature flag và giai đoạn runtime.
12. **Thử một thay đổi có kiểm soát:** pin version, sửa path hoặc đóng gói dependency rồi xác nhận kết quả.
13. **Lưu provenance:** artifact hash, lockfile, image digest và inventory để tái hiện sau này.

## 26. Provenance và Software Bill of Materials

**Provenance** mô tả nguồn gốc và quá trình tạo artifact: source revision, builder, toolchain, dependency inputs, build parameters và chữ ký/xác nhận theo quy trình.

**Software Bill of Materials (SBOM)** là inventory các thành phần phần mềm trong một sản phẩm hoặc artifact, thường có package identity, version, supplier, dependency relationship và thông tin định danh khác.

SBOM hữu ích để biết sản phẩm được đóng gói với thành phần nào, nhưng không nhất thiết liệt kê mọi system library mà process nạp từ host, plugin được cài sau đó hoặc dependency service từ xa. Phải biết SBOM được tạo ở giai đoạn source, build, package hay runtime.

Một quy trình tốt liên kết:

- Source revision.
- Build provenance.
- Lockfile và dependency resolution.
- Artifact hash/signature.
- Image digest.
- SBOM của artifact.
- Runtime loaded-module inventory khi cần điều tra.

## 27. Làm cho môi trường có thể tái tạo

Để giảm khác biệt giữa các môi trường:

- Commit và sử dụng lockfile đúng cách.
- Pin toolchain và package manager version khi cần.
- Dùng immutable artifact hoặc image digest.
- Ghi rõ target OS, architecture và ABI.
- Kiểm soát system package và base image.
- Tránh cài dependency thủ công ngoài quy trình.
- Khai báo plugin và feature set.
- Dùng path/config rõ ràng, hạn chế phụ thuộc current working directory.
- Kiểm tra artifact sau build và sau đóng gói.
- Giữ inventory và provenance cho từng release.
- Test trong môi trường gần production.
- Thực hiện rollout có thể rollback khi dependency mới gây lỗi.

Không phải mọi dependency đều có thể đóng gói. Kernel, driver, firmware, external service và một số system component phải được quản lý như prerequisite của môi trường triển khai.

## 28. Những nhầm lẫn cần tránh

**“Manifest là danh sách đầy đủ những gì process dùng.”** Không. Manifest chỉ phản ánh dependency được khai báo; plugin, system library và dynamic load có thể nằm ngoài đó.

**“Lockfile bảo đảm hai máy có runtime giống hệt.”** Không. Nó chủ yếu khóa dependency resolution trong phạm vi package manager; OS, kernel, driver, config và system library vẫn có thể khác.

**“Package đã cài thì chắc chắn được load.”** Không. Dependency có thể không được dùng trong execution path hoặc bị thay bằng implementation khác.

**“Module list lúc startup là đầy đủ.”** Không. Plugin và module có thể được load muộn hoặc unload theo feature.

**“Cùng tên library nghĩa là cùng binary.”** Không. Path, hash, vendor patch, build flags và ABI có thể khác.

**“Version string giống nhau nghĩa là hành vi giống nhau.”** Không. Artifact có thể khác dù version label không đổi.

**“Container image giống nhau bảo đảm mọi thứ giống nhau.”** Không. Host kernel, mount, environment, device và remote service vẫn có thể khác.

**“Dependency transitive không quan trọng vì ứng dụng không gọi trực tiếp.”** Không. Nó vẫn có thể gây symbol conflict, ABI mismatch hoặc lỗi bảo mật.

**“Dependency network là shared library.”** Không. Remote service là một loại dependency khác, cần trace qua endpoint và protocol.

**“Tăng version là cách sửa lỗi thiếu module.”** Không. Cần xác định loader tìm sai path, artifact thiếu, ABI mismatch hay resolution conflict trước.

**“Một snapshot đủ chứng minh module luôn được load.”** Không. Snapshot chỉ phản ánh trạng thái tại thời điểm thu thập; cần trace theo scenario nếu load động.

## 29. Ghi nhớ

Khác biệt giữa các môi trường thường đến từ dependency resolution, artifact thực tế, loader search path, system library, runtime/ABI, plugin, configuration hoặc service bên ngoài. Muốn tìm nguyên nhân, cần đi từ dependency được khai báo tới dependency đã resolve, được đóng gói và thực sự được process load.

Hãy nhớ:

1. **Phân biệt bốn lớp:** declared, resolved, packaged và loaded/active.
2. **Lần theo graph:** direct, transitive, optional, build-time, runtime và system dependency.
3. **Đọc đúng bằng chứng:** manifest/lockfile không thay thế module map và loader trace.
4. **Nhận diện artifact cụ thể:** path, version, build ID, hash và provenance.
5. **Kiểm tra môi trường:** OS, architecture, ABI, runtime, search path, working directory, config, mounts và feature flags.
6. **Quan sát theo thời gian:** plugin và module có thể được load động sau startup.
7. **So sánh cùng scenario:** cùng process role, input, feature và thời điểm lifecycle.
8. **Tái tạo được kết quả:** lock dependency phù hợp, dùng immutable artifact và lưu inventory/provenance.

Truy vết dependency thực tế biến câu hỏi “máy này khác máy kia ở đâu?” thành một tập bằng chứng có thể kiểm tra: thành phần nào được yêu cầu, phiên bản nào được chọn, file nào được nạp, từ nguồn nào và dưới điều kiện nào. Đây là cách giải thích khác biệt runtime giữa các môi trường mà không phụ thuộc một ngôn ngữ lập trình cụ thể.
