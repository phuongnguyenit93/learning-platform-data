# Ranh giới tin cậy giữa mã ứng dụng, thư viện, runtime và hệ điều hành

Một chương trình thường được tạo thành từ nhiều thành phần: mã ứng dụng, thư viện, plugin, runtime, dịch vụ nền và hệ điều hành. Các thành phần này trao đổi dữ liệu, gọi hàm, chia sẻ bộ nhớ hoặc yêu cầu tài nguyên. Mỗi lần dữ liệu hay quyền điều khiển đi qua một ranh giới, hệ thống cần xác định thành phần nào được tin cậy, thành phần nào có thể sai hoặc bị xâm phạm, và quyền nào được phép đi qua ranh giới đó.

**Ranh giới tin cậy (trust boundary)** là nơi một thành phần nhận dữ liệu, yêu cầu hoặc quyền từ một miền có mức tin cậy khác. Ranh giới không nhất thiết trùng với ranh giới module trong source code. Hai thư viện nằm ở hai package khác nhau nhưng chạy trong cùng process thường có cùng quyền hệ điều hành. Ngược lại, hai process cùng chạy trên một máy có thể được cô lập bằng identity, address space, access control và sandbox.

Để thiết kế an toàn, cần hiểu vai trò của từng lớp:

- **Mã ứng dụng:** quyết định nghiệp vụ, xử lý input và gọi các thành phần khác.
- **Thư viện:** cung cấp chức năng được tái sử dụng; khi chạy cùng process, code của thư viện thường có quyền tương đương ứng dụng.
- **Runtime:** quản lý thực thi, bộ nhớ, thread, module và interop; runtime có thể cung cấp sandbox nhưng không mặc nhiên là ranh giới bảo mật.
- **Hệ điều hành:** thực thi identity, quyền truy cập, address-space isolation, syscall boundary và các cơ chế bảo vệ tài nguyên.
- **Dịch vụ/hệ thống bên ngoài:** có identity, policy, protocol và failure mode riêng; kết nối tới chúng là một ranh giới tin cậy qua IPC hoặc network.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các nguyên tắc áp dụng cho executable native, managed runtime, service, plugin host, container, VM và hệ thống phân tán; cơ chế cụ thể phụ thuộc OS, runtime, phần cứng và kiến trúc triển khai.

## 1. Trust boundary là gì?

Trust boundary là điểm mà dữ liệu, lệnh hoặc quyền đi từ một miền tin cậy sang miền khác. Tại đó, bên nhận phải kiểm tra điều kiện trước khi sử dụng dữ liệu hoặc thực hiện hành động.

Ví dụ:

- Trình duyệt gửi request tới service.
- Ứng dụng gọi thư viện native qua ABI.
- Plugin gửi yêu cầu tới host.
- Process user gọi system call vào kernel.
- Container truy cập file được mount từ host.
- Service gọi database bằng credential riêng.
- Runtime nạp module hoặc script từ một nguồn bên ngoài.

Một boundary có thể là ranh giới dữ liệu, ranh giới quyền, ranh giới bộ nhớ, ranh giới process hoặc ranh giới tổ chức. Chỉ tách code thành module không tạo ra security boundary nếu các module vẫn chạy cùng identity và chia sẻ cùng address space.

## 2. Threat model: xác định điều cần bảo vệ

Trước khi chọn cơ chế cô lập, cần xác định threat model:

- **Assets:** dữ liệu, credential, code signing key, tài nguyên, tính toàn vẹn của process và dịch vụ.
- **Actors:** người dùng, plugin, process khác, remote client, operator hoặc dependency bên thứ ba.
- **Entry points:** API, file, IPC, network, command line, environment, plugin loader và device interface.
- **Trust assumptions:** thành phần nào được kiểm soát, thành phần nào có thể sai hoặc bị xâm phạm.
- **Security goals:** confidentiality, integrity, availability, accountability và isolation.
- **Failure impact:** nếu một thành phần bị compromise, thiệt hại lan tới đâu?

Threat model giúp tránh thiết kế chung chung. Một plugin nội bộ đã được kiểm duyệt có thể có yêu cầu khác plugin do người dùng cài. Một service xử lý dữ liệu công khai có threat model khác process nắm private key hoặc quyền quản trị.

## 3. Các lớp ranh giới trong một hệ thống phần mềm

Một ứng dụng có thể có nhiều lớp boundary lồng nhau:

~~~mermaid
flowchart TD
    U["User / external input"]
    A["Application code"]
    L["Library / plugin"]
    R["Runtime"]
    K["Operating system kernel"]
    S["Other process / external service"]
    U -->|"API / file / protocol"| A
    A -->|"function call / ABI"| L
    L -->|"runtime API"| R
    A -->|"system call"| K
    R -->|"system call"| K
    A -->|"IPC / network"| S
~~~

Mỗi mũi tên có contract riêng. Function call trong cùng process không cung cấp isolation như IPC giữa hai process. Runtime API có thể kiểm tra kiểu dữ liệu nhưng vẫn thực thi trên quyền của process. System call là điểm kernel kiểm tra yêu cầu truy cập tài nguyên theo identity và policy.

Không nên đánh giá mức bảo vệ chỉ bằng số lớp trong sơ đồ. Cần biết boundary nào được OS cưỡng chế, boundary nào chỉ là quy ước của ứng dụng.

## 4. Module boundary không tự động là security boundary

Hai module trong cùng process thường chia sẻ:

- Cùng virtual address space.
- Cùng process identity và OS permissions.
- Cùng quyền mở file, socket hoặc handle theo process.
- Khả năng đọc/ghi bộ nhớ mà process có thể truy cập nếu không có cơ chế bổ sung.
- Khả năng ảnh hưởng tới trạng thái hoặc làm crash toàn process.

Một thư viện có thể dùng API riêng và không truy cập dữ liệu của ứng dụng theo thiết kế, nhưng đây thường là ranh giới kiến trúc hoặc API contract, không phải cách ly được kernel bảo đảm.

Nếu thư viện không tin cậy hoặc có thể bị compromise, cần cân nhắc process isolation, sandbox, broker hoặc một boundary được OS cưỡng chế. Đưa thư viện vào một package khác hoặc dùng interface trừu tượng không đủ để hạn chế quyền của code đó.

## 5. Thư viện chạy cùng process có quyền gì?

Khi dynamic loader nạp shared library vào process, mã của thư viện thường chạy với quyền của process chủ. Thư viện có thể gọi các API mà process được phép gọi, truy cập memory mà process có quyền truy cập và có thể ảnh hưởng tới execution của process.

Điều đó có nghĩa:

- Một thư viện lỗi có thể corrupt memory hoặc crash host.
- Một thư viện độc hại có thể đọc dữ liệu mà process truy cập được.
- Một thư viện có thể mở file/socket nếu process có quyền.
- Một thư viện có thể tạo thread hoặc thay đổi process state.
- Unload library khi callback còn chạy có thể gây lỗi lifetime và an toàn.

Vì vậy, chọn dependency là một quyết định về trust. Chỉ nạp thư viện từ nguồn tin cậy, kiểm tra provenance và giới hạn quyền của process chủ.

## 6. Runtime quản lý thực thi nhưng không mặc nhiên cô lập bảo mật

Runtime có thể cung cấp garbage collection, type checks, memory safety, module loader, permission API hoặc sandbox. Tuy nhiên, các tính năng này có mục tiêu và phạm vi khác nhau.

Ví dụ:

- Type safety giúp ngăn một số thao tác dữ liệu sai kiểu, nhưng không tự ngăn truy cập file nếu runtime cấp API file.
- Garbage collection quản lý lifetime object, nhưng không ngăn code đọc secret mà process có quyền đọc.
- Managed exception giúp truyền lỗi trong runtime, nhưng không phải security boundary.
- Module namespace có thể tách identity của module nhưng không nhất thiết tách quyền OS.
- Script sandbox có thể giới hạn API được expose, nhưng cần kiểm tra khả năng thoát qua native extension hoặc host object.

Hãy xem runtime sandbox như một lớp policy cụ thể, cần hiểu threat model và giới hạn của implementation. Không nên mặc định “managed” đồng nghĩa “an toàn trước code không tin cậy”.

## 7. User mode và kernel mode

Hệ điều hành thường phân biệt user mode và kernel mode. Ứng dụng thông thường chạy ở user mode với quyền hạn chế. Kernel mode có quyền quản lý memory, scheduler, device và các tài nguyên cốt lõi.

Ứng dụng yêu cầu một dịch vụ đặc quyền thông qua system call hoặc cơ chế tương đương. Kernel kiểm tra tham số, identity, quyền truy cập và trạng thái tài nguyên trước khi thực hiện.

~~~mermaid
flowchart TD
    A["Application / user mode"]
    S["System call boundary"]
    K["Kernel mode"]
    A -->|"Request + arguments"| S
    S -->|"Validate identity / permissions"| K
    K -->|"Result / error"| S
    S --> A
~~~

System call boundary là một cơ chế bảo vệ quan trọng, nhưng không có nghĩa mọi system call đều an toàn với mọi input. Kernel phải xác thực pointer, length, handle và quyền; ứng dụng cũng phải xử lý lỗi đúng cách.

## 8. Process isolation và address space

Mỗi process thường có virtual address space riêng. Một process không thể tùy ý đọc/ghi bộ nhớ của process khác chỉ bằng pointer thông thường. OS và phần cứng quản lý page tables và quyền truy cập memory.

Process isolation giúp giới hạn ảnh hưởng của:

- Memory corruption.
- Crash.
- Global state bị thay đổi.
- Thread hoặc runtime state lỗi.
- Một số dạng truy cập dữ liệu ngoài phạm vi process.

Tuy nhiên, process isolation không tự động chặn mọi tương tác. Process vẫn có thể giao tiếp qua file, socket, shared memory, pipe, IPC, debugger interface hoặc các quyền được cấp. Cần cấu hình access control cho các kênh này.

## 9. IPC và network là boundary dữ liệu

Khi hai process trao đổi qua pipe, socket, shared memory, message queue hoặc RPC, dữ liệu đi qua một boundary mà bên nhận phải coi là input.

Các bước an toàn thường gồm:

1. Xác định peer identity và quyền của peer.
2. Kiểm tra message size và framing.
3. Parse theo protocol rõ ràng.
4. Validate field, type, range và version.
5. Giới hạn memory, CPU và thời gian xử lý.
6. Áp dụng authorization cho từng operation.
7. Trả lỗi theo contract mà không tiết lộ dữ liệu nhạy cảm.

Không nên tin message chỉ vì nó đến từ localhost hoặc process cùng user. Local process có thể bị compromise hoặc có quyền thấp hơn/khác nhau. IPC cũng cần authentication/authorization khi threat model yêu cầu.

## 10. Input validation tại boundary

Dữ liệu đi qua boundary cần được kiểm tra trước khi ảnh hưởng tới state hoặc tài nguyên.

Các loại validation:

- Kích thước tổng và độ dài từng field.
- Encoding và normalization.
- Kiểu dữ liệu, enum và version.
- Range số học, overflow và giá trị âm.
- Path, URL và tên resource.
- Quyền của caller đối với object được yêu cầu.
- Quan hệ giữa các field.
- Số lượng phần tử lồng nhau và độ sâu parse.
- Deadline và resource budget.

Validation nên được thực hiện tại nơi dữ liệu đi vào miền tin cậy. Một lớp phía trước có thể validate để cải thiện UX, nhưng lớp thực hiện hành động nhạy cảm vẫn cần kiểm tra quyền và invariant của chính nó.

## 11. Authentication và authorization

Hai khái niệm này khác nhau:

- **Authentication:** xác định caller là ai hoặc request đến từ identity nào.
- **Authorization:** quyết định identity đó được phép thực hiện hành động nào trên resource nào.

Một process có thể được xác thực thành công nhưng vẫn không có quyền đọc file hoặc gọi operation quản trị.

Authorization nên gắn với object và operation cụ thể. Không nên suy ra quyền chỉ từ việc request đến từ network nội bộ, process cùng máy hoặc user đã đăng nhập.

Khi có nhiều tầng, cần tránh mất identity gốc. Ví dụ gateway xác thực người dùng rồi gọi backend bằng service identity; backend cần nhận được thông tin caller đã được xác minh theo một cơ chế tin cậy, không lấy username từ field tùy ý trong payload.

## 12. Identity và quyền của process

OS gắn process với security context như user/group identity, token, integrity level, privileges, capabilities hoặc access-control context tùy nền tảng.

Các yếu tố cần biết:

- Process chạy dưới identity nào?
- Group hoặc role nào được gán?
- Có privilege/capability đặc biệt nào?
- File và directory nào process có thể truy cập?
- Socket/port hoặc device nào được phép dùng?
- Child process kế thừa identity và handle nào?
- Có impersonation hoặc identity switching không?

Chạy process dưới tài khoản riêng với quyền tối thiểu giúp giới hạn thiệt hại nếu ứng dụng hoặc dependency bị compromise.

## 13. Least privilege và quyền tối thiểu

**Least privilege** là chỉ cấp quyền đủ để thành phần hoàn thành nhiệm vụ cần thiết, trong phạm vi và thời gian cần thiết.

Ví dụ:

- Service chỉ đọc thư mục dữ liệu cần thiết.
- Worker xử lý ảnh không có quyền truy cập database quản trị.
- Plugin chỉ được gọi API host đã cho phép.
- Process không cần quyền root/administrator thì không chạy với quyền đó.
- Credential chỉ có quyền trên một database/schema hoặc một resource group.
- Capability chỉ được cấp trong container cần dùng.

Quyền tối thiểu giảm blast radius. Tuy nhiên, policy phải được kiểm thử với đường đi vận hành thực tế: backup, log rotation, health check, update và recovery cũng cần quyền phù hợp.

## 14. Capability và handle như quyền được trao

Capability là một tham chiếu không thể giả mạo hoặc khó giả mạo tới một object/resource, đi kèm quyền thao tác được phép. Nhiều OS API dùng handle hoặc descriptor như một dạng capability theo ngữ cảnh.

Thay vì cho process quyền truy cập toàn bộ filesystem, host có thể mở một file cụ thể rồi truyền handle đã giới hạn quyền. Process nhận được khả năng thao tác trên resource đó mà không nhất thiết cần quyền tìm mọi file trong hệ thống.

Cần chú ý:

- Handle có quyền đọc, ghi hay cả hai?
- Handle có thể được duplicate hoặc inherit không?
- Handle có gắn với object cụ thể hay tên có thể được resolve lại?
- Ai chịu trách nhiệm close?
- Có thể truyền handle qua IPC không?
- Quyền có thể bị nâng lên ngoài ý muốn không?

Capability-based design có thể giảm phụ thuộc vào ambient authority như PATH, current directory hoặc quyền rộng của process.

## 15. Ambient authority và confused deputy

**Ambient authority** là quyền mà một thành phần có thể sử dụng chỉ vì nó đang chạy trong một context có quyền, dù caller không chủ động trao quyền cụ thể cho operation đó.

**Confused deputy** xảy ra khi một thành phần có quyền cao thực hiện hành động thay caller nhưng không kiểm tra đúng caller được phép yêu cầu hành động đó hay không.

Ví dụ, một service có quyền ghi vào thư mục dùng chung nhận yêu cầu “ghi file này” từ caller. Nếu service không kiểm tra caller có quyền trên resource đích, caller có thể lợi dụng quyền của service để ghi vào nơi họ không được phép.

Cách giảm rủi ro:

- Truyền identity/capability rõ ràng.
- Kiểm tra authorization tại điểm thực hiện hành động.
- Hạn chế quyền mặc định của service.
- Không tin path hoặc resource name do caller cung cấp.
- Phân tách operation theo quyền và resource.
- Audit caller, action và kết quả.

## 16. Plugin và extension là mã có thể mở rộng quyền host

Plugin thường chạy trong process host để dễ chia sẻ object và giảm chi phí IPC. Đổi lại, plugin có thể có quyền tương đương host.

Trước khi cho phép plugin, cần xác định:

- Ai có thể cài và cập nhật plugin?
- Plugin được ký hoặc xác minh nguồn gốc thế nào?
- Plugin có được truy cập file, network hoặc secret không?
- Plugin có được gọi native API hay mở process khác không?
- Host có thể giới hạn thời gian, memory và concurrency không?
- Crash plugin có làm crash host không?
- Có thể unload plugin an toàn không?

Nếu plugin không hoàn toàn tin cậy, chạy nó trong process riêng hoặc sandbox có thể tạo boundary mạnh hơn. Host nên expose một API hẹp qua IPC và kiểm tra từng request.

## 17. FFI và native extension mở rộng attack surface

Foreign Function Interface (FFI) cho phép runtime hoặc ứng dụng gọi code native qua ABI. Nó hữu ích để tích hợp thư viện hệ thống, driver và component hiệu năng cao.

Tuy nhiên, FFI thường vượt qua một phần bảo đảm của runtime managed:

- Native code có thể truy cập memory theo quy tắc của process.
- Pointer sai hoặc lifetime sai có thể gây memory corruption.
- Native exception/unwind có thể không tương thích runtime.
- Thread native có thể cần attach vào managed runtime.
- Library có thể gọi system API với quyền process.
- Callback có thể chạy trên thread/context bất ngờ.

Nên giới hạn FFI ở adapter nhỏ, validate dữ liệu trước/sau boundary, dùng ownership rõ ràng và chỉ nạp native library từ nguồn đã xác minh.

## 18. Sandbox và giới hạn của nó

Sandbox là môi trường thực thi với các quyền hoặc khả năng bị giới hạn. Sandbox có thể giới hạn filesystem, network, system call, process creation, device access, runtime API hoặc tài nguyên.

Các lớp sandbox thường gặp:

- Runtime-level sandbox hoặc interpreter policy.
- Process sandbox với OS access control.
- System-call filtering.
- Filesystem namespace hoặc restricted directory.
- Network namespace/policy.
- Container security profile.
- VM hoặc microVM.
- Hardware-enforced isolation trong một số nền tảng.

Không có sandbox nào tự động an toàn chỉ vì được bật. Cần kiểm tra cấu hình, attack surface, host interface, update policy và khả năng thoát qua API được expose. Sandbox cũng cần resource limits để ngăn denial of service.

## 19. Container isolation và shared kernel

Container thường cô lập process bằng namespace, cgroup, filesystem view, capability và security policy. Tuy nhiên, container thông thường vẫn chia sẻ kernel với host.

Điều này có nghĩa:

- Namespace thay đổi góc nhìn về process, network, mount hoặc user.
- Cgroup giới hạn/đo CPU, memory và một số tài nguyên.
- Linux capabilities có thể tách một số quyền đặc biệt khỏi quyền root truyền thống.
- Seccomp có thể lọc system call.
- LSM policy như SELinux/AppArmor có thể giới hạn truy cập.
- Mount và device mapping quyết định tài nguyên nào được expose.

Container không phải VM đầy đủ. Một kernel vulnerability hoặc cấu hình quyền quá rộng có thể ảnh hưởng host. Không nên chạy container không tin cậy với privileged mode, mount host nhạy cảm hoặc capability rộng nếu không có lý do và kiểm soát tương ứng.

## 20. VM và ranh giới hypervisor

Virtual machine cung cấp guest OS riêng và thường có ranh giới cách ly mạnh hơn container thông thường vì guest kernel chạy trong môi trường ảo hóa. Hypervisor quản lý CPU, memory và device virtualization.

Tuy vậy, VM vẫn có boundary cần bảo vệ:

- Hypervisor và virtual device model.
- Shared folder, clipboard, guest tools và agent.
- Virtual network và management plane.
- Image/template và snapshot.
- Credential hoặc secret được inject vào guest.
- Host integration interface.

VM không xóa mọi rủi ro. Cần cập nhật hypervisor, giới hạn integration, tách management network và kiểm soát image provenance.

## 21. Filesystem boundary và path handling

Filesystem là một boundary quan trọng vì path có thể trỏ tới dữ liệu khác với dự kiến do symlink, mount, namespace hoặc race.

Các nguyên tắc:

- Xác thực quyền trên object thực tế, không chỉ chuỗi path.
- Hạn chế root directory mà process có thể truy cập.
- Cẩn thận với symlink và path traversal.
- Tránh kiểm tra path rồi mở lại bằng tên nếu object có thể bị thay đổi giữa hai bước.
- Dùng handle-based operation hoặc API an toàn theo OS khi phù hợp.
- Kiểm soát file permission, ownership và mount option.
- Không chạy file vừa tải về hoặc file plugin chỉ dựa vào tên/extension.

Kiểm tra access rồi mới mở có thể tạo TOCTOU race. Khi có thể, hãy mở resource một lần theo policy rồi thao tác trên handle đã xác thực.

## 22. Environment, loader path và cấu hình có thể ảnh hưởng trust

Environment variable, current working directory, PATH và dynamic loader search path có thể quyết định executable hoặc library nào được nạp.

Nếu process đặc quyền tin vào path hoặc environment do caller kiểm soát, nó có thể nạp nhầm executable/module hoặc dùng cấu hình không an toàn.

Các biện pháp:

- Dùng absolute path hoặc search path được kiểm soát cho executable quan trọng.
- Làm sạch environment khi khởi chạy process đặc quyền.
- Hạn chế quyền ghi vào thư mục chứa executable/library.
- Xác minh module path, signature và provenance.
- Không load plugin từ thư mục user-writable nếu plugin không được coi là code tin cậy.
- Không dùng current directory làm nguồn tin cậy cho module hoặc config nhạy cảm.

Loader policy khác nhau theo OS; cần kiểm tra contract của nền tảng cụ thể.

## 23. Secret boundary và quản lý credential

Secret như password, API token, private key và certificate cần được cấp cho đúng thành phần và trong đúng thời gian.

Một số nguyên tắc:

- Không hardcode secret trong binary hoặc source.
- Không truyền secret qua command line nếu process inspection có thể làm lộ.
- Giới hạn environment inheritance.
- Dùng secret manager hoặc credential provider khi phù hợp.
- Cấp identity riêng cho từng service/worker.
- Ưu tiên short-lived credential và rotation.
- Không log payload hoặc error detail chứa secret.
- Thu hồi quyền khi process/plugin không còn cần.

Nếu một thư viện chạy trong cùng process có thể đọc memory của host, việc giữ secret trong biến riêng của module không tạo isolation. Cần tách process hoặc dịch vụ quản lý secret nếu thành phần đó không được tin cậy.

## 24. Supply chain và code provenance

Mã ứng dụng không phải nguồn code duy nhất chạy trong process. Dependency, native library, plugin, runtime, driver và update package đều có thể ảnh hưởng trust.

Cần quản lý:

- Nguồn package và repository.
- Version, checksum và signature.
- Build provenance và toolchain.
- SBOM hoặc inventory dependency.
- Quy trình review và cập nhật dependency.
- Quyền publish artifact.
- Key ký code và rotation.
- Chính sách plugin và extension.
- Kiểm tra integrity trước khi load hoặc update.

Code signing giúp xác minh artifact được ký bởi identity nào và có bị thay đổi hay không; nó không tự chứng minh code an toàn. Cần kết hợp nguồn phát hành, review, vulnerability management và quyền runtime.

## 25. Data validation và serialization boundary

Khi dữ liệu đi qua IPC hoặc network, serialization format là một phần của security boundary. Parser có thể gặp message quá lớn, nesting quá sâu, duplicate key, integer overflow, encoding không hợp lệ hoặc cấu trúc gây tốn tài nguyên.

Cần:

- Giới hạn message size, nesting depth và collection length.
- Đặt timeout cho parsing và xử lý.
- Kiểm tra version/schema.
- Reject field không hợp lệ theo policy.
- Tránh deserialization tùy tiện thành object có side effect.
- Không tin type tag hoặc class name do sender tự khai báo.
- Xác thực quyền sau khi parse, trước khi thực hiện operation.

Một message parse thành công vẫn có thể không được phép thực hiện. Parsing và authorization là hai bước riêng.

## 26. Error handling không làm rò rỉ thông tin

Lỗi tại boundary cần đủ chi tiết cho vận hành nhưng không tiết lộ thông tin nhạy cảm cho caller không được phép.

Ví dụ, phản hồi “không thể xác thực request” có thể an toàn hơn việc tiết lộ user có tồn tại hay không, tùy threat model. Nội bộ có thể ghi error domain/code và correlation ID để điều tra.

Cần phân biệt:

- Error công khai dành cho caller.
- Diagnostic detail nội bộ.
- Audit event về access denied hoặc policy violation.
- Crash dump và memory dump có thể chứa dữ liệu nhạy cảm.

Không nên trả stack trace, absolute path, token hoặc internal topology cho client không tin cậy. Đồng thời không nên nuốt lỗi security silently; cần log và alert phù hợp.

## 27. Audit, monitoring và incident containment

Một boundary quan trọng nên có khả năng quan sát:

- Identity của caller và component.
- Operation và resource mục tiêu.
- Decision allow/deny cùng policy context.
- Module/plugin version và provenance.
- Process/container identity.
- Thay đổi privilege hoặc capability.
- Lần load/unload module.
- Lỗi validation, rate limit và sandbox denial.
- Correlation ID để nối log giữa các tầng.

Audit log phải được bảo vệ khỏi sửa đổi trái phép và tránh ghi secret. Monitoring giúp phát hiện hành vi bất thường; containment giúp giảm phạm vi khi một thành phần bị compromise, ví dụ revoke credential, disable plugin, isolate process hoặc drain instance.

Không nên chỉ dựa vào log ứng dụng nếu một thành phần bị compromise có thể sửa hoặc xóa log đó. Cần cân nhắc gửi audit tới hệ thống độc lập với quyền truy cập riêng.

## 28. Defense in depth và blast radius

Defense in depth sử dụng nhiều lớp kiểm soát độc lập để giảm khả năng một lỗi đơn lẻ dẫn tới compromise toàn hệ thống.

Ví dụ:

- Input validation ở API boundary.
- Authentication và authorization.
- Process identity riêng.
- Filesystem/network restriction.
- Sandbox hoặc syscall filtering.
- Resource limits và rate limiting.
- Secret isolation.
- Code signing và dependency provenance.
- Monitoring, audit và incident response.

**Blast radius** là phạm vi ảnh hưởng nếu một thành phần bị lỗi hoặc compromise. Có thể giảm blast radius bằng process separation, credential riêng, quyền tối thiểu, network segmentation, resource quota và giới hạn shared state.

Nhiều lớp chỉ hữu ích khi chúng không cùng phụ thuộc vào một giả định sai. Ví dụ, validate ở gateway nhưng backend bỏ qua authorization vẫn để lại lỗ hổng ở nơi thực hiện hành động.

## 29. Chẩn đoán boundary và lỗi cô lập

| Triệu chứng | Boundary cần xem xét | Bằng chứng cần thu thập |
| --- | --- | --- |
| Plugin đọc được dữ liệu host | Plugin chạy cùng process/identity | Process model, quyền file, API được expose |
| Process không mở được file | OS access control hoặc sandbox policy | Identity, ACL, mount, denial audit |
| Container truy cập được host path ngoài dự kiến | Mount/capability quá rộng | Mount table, user namespace, capabilities |
| Service bị gọi thay quyền caller | Confused deputy hoặc identity propagation sai | Caller identity, authorization decision, audit |
| Crash sau native call | FFI/ABI và memory boundary | Stack, module version, pointer/lifetime contract |
| Module lạ được load | Loader/search path hoặc supply chain | Resolved path, hash, signer, load trace |
| Secret xuất hiện trong log | Data handling boundary | Logging config, redaction, access history |
| Một request gây cạn tài nguyên | Input/resource boundary | Size, concurrency, quota, queue và timeout |
| IPC message gây lỗi parser | Serialization boundary | Message size, schema, parser error, peer identity |
| Một process compromise ảnh hưởng nhiều service | Shared identity/credential hoặc host boundary | Privilege, secret scope, shared volume/network |

Các triệu chứng tạo giả thuyết. Cần xác minh bằng identity, policy, process model và audit evidence trước khi thay đổi quyền.

## 30. Quy trình thiết kế trust boundary

1. Liệt kê assets và security goals cần bảo vệ.
2. Vẽ process/module/service topology và đánh dấu trust boundary.
3. Phân loại thành phần trusted, partially trusted và untrusted.
4. Xác định dữ liệu và quyền đi qua từng boundary.
5. Chọn cơ chế cô lập phù hợp: API contract, process, OS policy, sandbox, container hoặc VM.
6. Cấp identity và least privilege cho từng process/service.
7. Dùng capability/handle hẹp thay cho ambient authority khi phù hợp.
8. Validate input và giới hạn resource tại điểm vào.
9. Xác thực caller và authorize operation trên resource cụ thể.
10. Kiểm soát plugin, FFI, loader path và dependency provenance.
11. Tách secret và giới hạn inheritance.
12. Thiết kế IPC/network protocol có framing, version, timeout và error policy.
13. Ghi audit có kiểm soát và bảo vệ log.
14. Kiểm thử denial, privilege boundary, process crash, plugin failure và resource exhaustion.
15. Chuẩn bị revoke, isolate, disable và recovery khi boundary bị vi phạm.

## 31. Những nhầm lẫn cần tránh

**“Thư viện là module riêng nên được cô lập.”** Không. Nếu chạy cùng process, thư viện thường có quyền tương đương process chủ.

**“Managed runtime luôn an toàn với code không tin cậy.”** Không. Runtime có thể có sandbox, nhưng phải xét API được expose và giới hạn implementation.

**“Process cùng máy là đáng tin.”** Không. Local process vẫn có thể là actor không tin cậy hoặc bị compromise.

**“Container tương đương VM.”** Không. Container thông thường chia sẻ kernel host; isolation phụ thuộc cấu hình và cơ chế OS.

**“Authentication thành công nghĩa là được phép.”** Không. Authorization phải kiểm tra operation và resource cụ thể.

**“Chỉ cần validate ở gateway.”** Không. Thành phần thực hiện hành động nhạy cảm phải bảo vệ invariant và authorization của chính nó.

**“Code signing chứng minh code an toàn.”** Không. Nó xác minh nguồn ký và integrity theo trust chain, không chứng minh không có lỗi hoặc hành vi độc hại.

**“Function pointer hoặc plugin API là boundary an toàn.”** Không. Chúng chỉ là interface nếu không có cơ chế cách ly và kiểm soát quyền bổ sung.

**“Path đã kiểm tra thì mở sau đó luôn an toàn.”** Không. Symlink, mount và race có thể làm object thay đổi giữa check và use.

**“Secret nằm trong biến riêng của module nên module khác không đọc được.”** Không. Cùng process thường chia sẻ address space và quyền truy cập memory.

**“Thêm nhiều lớp bảo vệ là đủ.”** Không. Các lớp phải được cấu hình đúng, kiểm thử và dựa trên giả định rõ ràng.

## 32. Ghi nhớ

Ranh giới tin cậy xác định nơi dữ liệu, quyền hoặc luồng điều khiển đi qua giữa các miền có mức tin cậy khác nhau. Ranh giới module và API giúp tổ chức code; ranh giới process, OS policy, sandbox và VM mới có thể cung cấp mức cô lập được cưỡng chế mạnh hơn, tùy cấu hình.

Hãy nhớ:

1. **Vẽ boundary trước khi cấp quyền:** xác định asset, actor, input và hậu quả khi thành phần bị compromise.
2. **Không nhầm module với isolation:** thư viện cùng process thường chạy với quyền của host.
3. **Hiểu runtime boundary:** type safety, GC và managed execution không tự tạo security boundary.
4. **Dựa vào OS để cưỡng chế quyền:** process identity, address space, ACL, capability và syscall policy.
5. **Kiểm tra mọi input ở điểm vào:** parsing, validation, authorization và resource limit là các bước riêng.
6. **Giảm ambient authority:** cấp handle/capability và quyền hẹp thay vì quyền rộng mặc định.
7. **Coi plugin và native dependency là code cần tin cậy:** kiểm soát provenance, loader và process model.
8. **Cô lập secret và blast radius:** dùng identity riêng, least privilege và credential ngắn hạn khi phù hợp.
9. **Quan sát và phục hồi:** audit boundary decision, phát hiện vi phạm và có cách isolate/revoke.

Một runtime an toàn không chỉ phụ thuộc vào chất lượng mã ứng dụng. Nó phụ thuộc vào cách các thành phần được kết nối, quyền nào được trao, dữ liệu nào được chấp nhận và OS/runtime cưỡng chế boundary ra sao. Khi mỗi ranh giới có contract, identity, policy và cách quan sát rõ ràng, lỗi hoặc compromise của một thành phần sẽ ít có cơ hội lan sang toàn hệ thống, độc lập với ngôn ngữ lập trình.
