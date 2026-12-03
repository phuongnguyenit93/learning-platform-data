# Container không đồng nghĩa với máy ảo hệ thống hoặc runtime ngôn ngữ

Container, máy ảo hệ thống và runtime ngôn ngữ thường xuất hiện cùng nhau trong một kiến trúc triển khai, nhưng chúng giải quyết những bài toán khác nhau. Container đóng gói ứng dụng và các thành phần user-space cần thiết, đồng thời dùng cơ chế của hệ điều hành để cô lập process và giới hạn tài nguyên. Máy ảo hệ thống (system virtual machine) mô phỏng hoặc ảo hóa phần cứng để một guest operating system chạy với kernel riêng. Runtime ngôn ngữ (language runtime) cung cấp môi trường để một chương trình được nạp, quản lý và thực thi theo mô hình của nền tảng đó.

Ba khái niệm nằm ở các lớp khác nhau:

- **Container:** ranh giới triển khai và cô lập ở cấp hệ điều hành.
- **System VM:** ranh giới ảo hóa phần cứng và môi trường hệ điều hành khách.
- **Language runtime:** môi trường thực thi chương trình, có thể cung cấp interpreter, JIT, garbage collector, module loader, scheduler hoặc các dịch vụ runtime khác.

Một ứng dụng có thể chạy trong language runtime bên trong container, rồi container chạy trong một system VM. Việc chúng xuất hiện cùng nhau không làm chúng trở thành một khái niệm.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Bài này dùng language runtime như một lớp để phân biệt với container và system VM; phạm vi runtime tổng quát còn bao gồm môi trường thực thi, loader, thư viện, dịch vụ nền và cơ chế quản lý tài nguyên của phần mềm.

## 1. Ba khái niệm, ba câu hỏi khác nhau

Có thể nhận diện từng khái niệm bằng câu hỏi mà nó trả lời:

| Khái niệm | Câu hỏi chính | Thành phần điển hình |
| --- | --- | --- |
| Container | Đóng gói và cô lập ứng dụng trên một kernel OS như thế nào? | Image, filesystem view, namespaces, cgroups, capabilities, container runtime |
| System VM | Cung cấp một máy tính ảo có guest OS riêng như thế nào? | Hypervisor, virtual CPU, virtual memory, virtual devices, guest OS/kernel |
| Language runtime | Chương trình được nạp và thực thi theo mô hình của nền tảng ra sao? | Runtime host, interpreter/JIT, managed heap, module loader, runtime libraries |

Container tập trung vào cách process nhìn thấy và sử dụng tài nguyên OS. System VM tạo ra một máy ảo ở cấp phần cứng để chạy một hệ điều hành khách. Language runtime quản lý cách chương trình thực thi trong một process hoặc môi trường thực thi cụ thể.

Không nên so sánh chúng như ba lựa chọn thay thế trực tiếp. Chúng có thể được dùng đồng thời và ở những lớp khác nhau.

## 2. Container là gì?

Container là một cách đóng gói và triển khai ứng dụng cùng các thành phần user-space cần thiết, kết hợp với cơ chế cô lập do kernel và nền tảng container cung cấp.

Một container thường có:

- Image chứa filesystem layers, executable, thư viện và metadata.
- Process hoặc nhóm process được khởi chạy từ image.
- Filesystem view riêng, có thể kết hợp read-only layers và writable layer.
- Namespace hoặc cơ chế tương đương để giới hạn góc nhìn về process, network, mount, user và các tài nguyên khác.
- Cgroup hoặc cơ chế tương đương để đo lường/giới hạn tài nguyên.
- Security policy như capabilities, syscall filtering và mandatory access control tùy cấu hình.
- Network, volume, secret và environment được cấu hình lúc triển khai.

Container không cần mang theo một kernel riêng trong mô hình OS-level container thông thường. Nó sử dụng kernel của host để thực hiện system call.

## 3. Container không phải một máy tính ảo thu nhỏ

Một container có thể có hostname, filesystem view, process ID namespace và network interface riêng. Những đặc điểm này khiến nó trông giống một máy riêng khi nhìn từ bên trong, nhưng chúng không chứng minh rằng container có kernel riêng.

Trong container thông thường:

- Process bên trong vẫn là process được host kernel quản lý.
- System call đi tới kernel host.
- CPU và memory được lập lịch/cấp phát bởi kernel host.
- Các namespace giới hạn góc nhìn hoặc phạm vi tài nguyên.
- Cgroup và policy giới hạn hoặc đo mức sử dụng.
- Một số interface của kernel vẫn được chia sẻ với host.

Container tạo một môi trường user-space được cô lập theo policy. Nó không tái tạo toàn bộ phần cứng và kernel như system VM.

## 4. System VM là gì?

System virtual machine mô phỏng hoặc ảo hóa một máy tính để guest operating system có thể chạy như thể đang sử dụng phần cứng riêng.

Một system VM thường có:

- Virtual CPU và memory.
- Virtual disk và thiết bị I/O.
- Virtual network interface.
- Firmware/boot environment ảo.
- Guest operating system với kernel riêng.
- Driver và service chạy trong guest.
- Hypervisor quản lý tài nguyên vật lý được phân phối cho guest.

Guest OS quản lý process, thread, virtual memory và system call của chính nó. Khi guest cần truy cập phần cứng, hypervisor và cơ chế ảo hóa chuyển tiếp hoặc mô phỏng thao tác đó theo kiến trúc nền tảng.

System VM có boundary ở cấp máy ảo. Nó thường tạo mức cách ly kernel mạnh hơn container thông thường, nhưng vẫn phụ thuộc vào cấu hình hypervisor, virtual device, shared folder, management interface và host security.

## 5. Language runtime là gì?

Language runtime là môi trường thực thi hỗ trợ chương trình theo mô hình của một ngôn ngữ hoặc nền tảng thực thi cụ thể. Nó có thể cung cấp:

- Nạp executable, bytecode hoặc module.
- Interpreter hoặc JIT compiler.
- Garbage collection hoặc cơ chế quản lý object.
- Memory allocation và runtime metadata.
- Exception/error handling.
- Thread, task, coroutine hoặc scheduler abstraction.
- Module loading, reflection và dynamic linking.
- I/O, networking, cryptography hoặc API nền tảng.
- FFI và interoperation với native code.

Không phải language runtime nào cũng có virtual machine riêng. Một số runtime chủ yếu là thư viện và dịch vụ hỗ trợ cho native executable; một số dùng bytecode VM; một số kết hợp interpreter, JIT và native code.

Từ “runtime” rộng hơn “language runtime”: trong bài học này, runtime nói chung là môi trường mà chương trình và phần mềm được thực thi, không bị giới hạn vào một ngôn ngữ.

## 6. Container runtime và language runtime cũng khác nhau

Có một tên gọi dễ gây nhầm lẫn: **container runtime**.

Container runtime là phần mềm trên host dùng để tạo, cấu hình, khởi chạy và quản lý container theo image và policy. Nó phối hợp với kernel, filesystem, network và cơ chế resource control.

Language runtime là thành phần mà ứng dụng sử dụng để thực thi code theo mô hình runtime của nó.

Ví dụ về các vai trò:

- Container runtime: quản lý lifecycle container, mount, namespace, cgroup và process launch.
- Language runtime: quản lý bytecode, JIT, heap, module hoặc các dịch vụ thực thi của ứng dụng.
- Application runtime nói chung: tập thành phần thực thi và hỗ trợ mà phần mềm cần, có thể gồm cả native libraries, runtime services và host integration.

Tên gọi “container runtime” không có nghĩa đó là runtime của ngôn ngữ ứng dụng. Chúng có thể là hai process/thành phần hoàn toàn riêng.

## 7. Ba lớp có thể lồng nhau

Một kiến trúc phổ biến có thể chứa cả system VM, container và language runtime:

~~~mermaid
flowchart TD
    H["Physical host"]
    V["Hypervisor"]
    G["Guest OS / guest kernel"]
    C["Container runtime"]
    N["Container: image + process + OS isolation"]
    A["Application process"]
    L["Language / application runtime"]
    H --> V --> G --> C --> N --> A --> L
~~~

Sơ đồ thể hiện một trường hợp container chạy bên trong guest OS của VM. Cũng có thể chạy container trực tiếp trên host OS mà không có system VM ở giữa. Trong cả hai trường hợp, application process vẫn có thể sử dụng language runtime.

Do đó, câu hỏi “ứng dụng chạy trong container hay VM?” chưa chắc đủ. Cần hỏi container đang chạy trên host nào, có guest OS hay không và process ứng dụng dùng runtime nào.

## 8. Kernel: khác biệt quan trọng nhất giữa container thông thường và system VM

Container OS-level thông thường chia sẻ kernel với host. System VM có guest kernel riêng.

| Đặc điểm | Container thông thường | System VM |
| --- | --- | --- |
| Kernel | Chia sẻ kernel host | Guest OS có kernel riêng |
| System call | Đi tới kernel host | Đi tới guest kernel; hypervisor quản lý phần cứng ảo |
| OS user-space | Image mang user-space riêng | Guest disk/image mang OS user-space riêng |
| Boot | Khởi chạy process/container | Boot guest OS |
| Kernel version | Phụ thuộc kernel host và compatibility | Có thể chọn guest kernel trong phạm vi hypervisor hỗ trợ |
| Isolation boundary | OS namespaces, cgroups, access control và policy | Hypervisor và guest boundary, cùng policy tích hợp |
| Overhead | Thường thấp hơn do không boot guest OS | Thường có thêm chi phí guest OS và virtualization |

Đây là mô hình khái quát. Một số nền tảng có chế độ container isolation dựa trên utility VM hoặc lightweight VM; khi đó cần xác định chính xác implementation thay vì suy từ từ “container”.

## 9. Filesystem của container không phải disk ảo của VM

Container image thường cung cấp một filesystem view từ các layer. Khi chạy, container có thể có writable layer và mount volume từ host hoặc storage bên ngoài.

System VM thường có virtual disk hoặc disk image chứa filesystem của guest OS. Guest kernel quản lý filesystem đó như thiết bị lưu trữ của máy ảo.

Khác biệt:

- Container image chủ yếu đóng gói user-space và ứng dụng.
- VM disk image có thể chứa cả bootloader, kernel, OS user-space và dữ liệu guest.
- Container mount có thể expose thư mục host vào container.
- VM shared folder hoặc virtual disk cũng có thể tạo kênh chia sẻ với host, nhưng theo cơ chế virtualization khác.

Không nên coi container image là một VM disk image chỉ vì cả hai đều có filesystem.

## 10. Image không đồng nghĩa với một máy đang chạy

Container image là artifact bất biến theo cách đóng gói: nó mô tả filesystem layers và metadata cần thiết để tạo container. Container đang chạy là instance được tạo từ image cùng cấu hình runtime như environment, mounts, network, limits và command.

Một image có thể tạo nhiều container instance. Các instance có thể dùng cùng image nhưng khác:

- Environment variables.
- Command/entrypoint.
- Mounts và secrets.
- Network attachment.
- CPU/memory limits.
- User identity và security profile.
- Runtime configuration.

Image không tự chứa toàn bộ trạng thái vận hành của một instance. Để tái tạo môi trường, cần ghi image digest cùng cấu hình chạy.

## 11. Process bên trong container vẫn là process của OS

Container không làm process biến thành một loại execution entity hoàn toàn khác. Process vẫn có PID trong kernel host; namespace có thể cung cấp PID view khác cho container.

Process vẫn có:

- Address space và memory mappings.
- Thread và scheduler state.
- File descriptor/handle.
- Signal hoặc control event.
- System call.
- Exit status.
- Resource accounting.

Container runtime hoặc orchestrator quản lý lifecycle ở lớp bên ngoài. Ứng dụng bên trong vẫn cần xử lý startup, stop request, signal, cleanup và exit status theo contract của OS/runtime.

## 12. Network namespace không phải một network stack độc lập như guest OS

Container có thể được cấp network namespace riêng với interface, routing table, port space và firewall view khác host. Tuy nhiên, network namespace là cơ chế kernel của host.

System VM có virtual NIC được nối vào virtual switch/bridge hoặc mạng vật lý; guest OS sở hữu network stack và cấu hình interface bên trong guest.

Cả hai đều có thể cung cấp địa chỉ IP riêng, nhưng implementation và boundary khác nhau. Một IP riêng không chứng minh có guest kernel hoặc VM.

Cần kiểm tra port publishing, NAT, firewall, service discovery và policy ở cả host, container và guest nếu có.

## 13. Resource limits: cgroup khác virtual hardware

Container có thể bị giới hạn CPU, memory, process count, I/O hoặc các tài nguyên khác bằng cgroup và cơ chế OS tương đương.

System VM được cấp vCPU, RAM và virtual devices. Guest OS nhìn thấy tài nguyên ảo được hypervisor cung cấp; host vẫn quản lý tài nguyên vật lý và có thể áp policy ở cấp VM.

Hai cách giới hạn có semantics khác nhau:

- Container memory limit có thể áp vào nhóm process và tính các loại memory theo cgroup accounting.
- VM RAM là memory được cấp/ảo hóa cho guest, nhưng resident/overcommit/ballooning semantics phụ thuộc hypervisor.
- CPU quota của container có thể giới hạn thời gian CPU của nhóm process.
- vCPU của VM là CPU ảo được guest scheduler sử dụng và hypervisor lập lịch trên CPU vật lý.

Không nên so sánh con số “2 CPU, 4 GB RAM” nếu không biết đó là cgroup quota/limit hay virtual hardware allocation.

## 14. Security boundary và mức cô lập

Container và VM đều có thể góp phần cô lập, nhưng mức bảo vệ phụ thuộc cấu hình và threat model.

Container thông thường dựa vào:

- Namespace.
- Cgroup.
- User/group mapping.
- Linux capabilities hoặc quyền tương đương.
- Seccomp/system-call filtering.
- SELinux, AppArmor hoặc LSM policy.
- Filesystem mounts và device access.
- Network policy.

System VM dựa vào:

- Hypervisor isolation.
- Guest memory/address-space boundary.
- Virtual device model.
- Host/guest integration controls.
- Virtual network và storage policy.
- Hypervisor patching và management plane security.

VM thường cung cấp kernel boundary riêng, hữu ích khi cần chạy guest OS hoặc workload không tin cậy với isolation mạnh hơn. Tuy nhiên, hypervisor escape, shared devices, guest tools và cấu hình host vẫn là attack surface.

## 15. Container không tự động an toàn vì có filesystem riêng

Container có thể được cấp quyền truy cập host thông qua:

- Bind mount thư mục nhạy cảm.
- Docker/container socket.
- Privileged mode.
- Host PID/network namespace.
- Device passthrough.
- Linux capabilities rộng.
- Mount writable từ host.
- Credential được đưa vào environment hoặc filesystem.

Nếu container có quyền quá rộng, ranh giới cô lập có thể bị suy yếu nghiêm trọng. Filesystem view riêng chỉ là một phần của policy; cần kiểm tra mọi mount, handle, capability và interface được expose.

## 16. VM cũng không tự động an toàn chỉ vì có guest OS

VM có guest kernel riêng, nhưng có thể được cấu hình chia sẻ:

- Clipboard hoặc drag-and-drop.
- Shared folders.
- Guest agent/tools.
- Virtual device và passthrough.
- Management API.
- Credential hoặc secret được inject.
- Network bridge tới mạng nội bộ.
- Snapshot/image repository.

Các integration này tạo đường giao tiếp giữa guest và host. Nếu không cần, hãy hạn chế hoặc tắt chúng theo policy. Guest OS và hypervisor cũng cần được vá và quản lý identity riêng.

## 17. Language runtime không tự tạo process isolation

Một managed runtime có thể có heap riêng, type system, garbage collector, module loader và execution engine. Những đặc điểm đó không tự động tạo một process boundary.

Nếu nhiều module/plugin chạy trong cùng process và runtime cấp cho chúng quyền truy cập filesystem hoặc network, chúng có thể sử dụng quyền của process theo API được expose. Một lỗi memory hoặc native extension cũng có thể ảnh hưởng toàn process.

Nếu cần cô lập code không tin cậy, có thể dùng process riêng, sandbox được OS cưỡng chế, container hoặc VM tùy mức rủi ro. Không nên xem việc chạy trong một language VM là tương đương chạy trong system VM.

## 18. “Virtual machine” trong language runtime không phải system VM

Một số language runtime sử dụng từ “virtual machine”, ví dụ bytecode VM hoặc managed execution engine. Từ “virtual machine” ở đây chỉ mô hình thực thi instruction/bytecode trừu tượng hoặc managed code.

System VM ảo hóa phần cứng để guest OS chạy. Language VM thực thi chương trình theo instruction set hoặc representation của runtime.

| Khía cạnh | Language VM | System VM |
| --- | --- | --- |
| Đối tượng ảo hóa | Instruction/execution model của chương trình | Máy tính/phần cứng |
| Chạy gì? | Bytecode/managed module hoặc code theo runtime | Guest OS và các process trong guest |
| Kernel riêng | Không bắt buộc; thường dùng kernel OS host | Guest OS có kernel riêng |
| Quản lý memory | Runtime heap/GC hoặc execution memory | Guest memory do guest OS quản lý, hypervisor quản lý backing |
| Ví dụ chức năng | Interpreter, JIT, managed execution | Boot OS, virtual CPU, virtual disk, virtual NIC |

Tên gọi giống nhau nhưng abstraction khác nhau. Cần nhìn vào đối tượng mà VM mô phỏng để hiểu boundary.

## 19. Runtime của ứng dụng có thể là native, managed hoặc hybrid

Ứng dụng có thể thực thi theo nhiều mô hình:

- Native executable chạy trực tiếp trên OS, có thể dùng shared libraries.
- Managed application chạy qua runtime host và managed execution engine.
- Script chạy trong interpreter hoặc embedded engine.
- Hybrid application kết hợp managed code và native modules.
- Service sử dụng runtime chung cùng các runtime services riêng của nền tảng.

Tất cả những mô hình đó đều có thể được đóng gói trong container hoặc chạy bên trong guest OS của VM. Container không quyết định ứng dụng phải dùng native hay managed runtime.

## 20. Container runtime khởi chạy process như thế nào?

Container runtime phối hợp với host OS để chuẩn bị môi trường và khởi chạy process. Ở mức khái niệm, quy trình có thể gồm:

1. Lấy image và chuẩn bị filesystem layers.
2. Tạo namespace và resource control.
3. Cấu hình mount, network, user và security policy.
4. Chuẩn bị environment và command.
5. Tạo process theo cấu hình.
6. Theo dõi process state, exit và resource usage.
7. Thu thập log/event và thực hiện cleanup khi container dừng.

Ứng dụng bên trong có thể là native executable hoặc khởi chạy qua language runtime. Container runtime không cần hiểu semantics của bytecode hoặc garbage collector để quản lý process lifecycle.

## 21. Container không nhất thiết chứa một ứng dụng duy nhất

Một container thường được thiết kế theo hướng một service/process chính, nhưng không có quy tắc vật lý nào bắt buộc một container chỉ có một process. Nó có thể chứa process supervisor và nhiều process con nếu image/entrypoint được thiết kế như vậy.

Điều cần chú ý:

- PID 1 và cách nhận/truyền signal.
- Thu thập exit status của child.
- Reaping process đã kết thúc.
- Shutdown và drain process tree.
- Log từ nhiều process.
- Resource limit áp dụng cho nhóm process.
- Failure của process chính có làm container kết thúc không.

Một container có nhiều process vẫn chia sẻ cùng kernel và resource boundary của container. Nó không biến thành một VM.

## 22. Linux container, Windows container và ngoại lệ cần hiểu đúng

Container là một mô hình, nhưng implementation khác nhau theo OS.

- Linux container thông thường sử dụng kernel Linux của host.
- Windows Server container thường chia sẻ kernel Windows host trong phạm vi version/compatibility được hỗ trợ.
- Hyper-V isolation cho Windows container sử dụng một utility VM để tạo kernel boundary riêng hơn.
- Trên Windows, việc chạy Linux container thường cần một môi trường Linux VM/WSL2 hoặc backend tương đương.
- Các nền tảng managed/container service có thể ẩn VM layer bên dưới container.

Do đó, phát biểu “container luôn chia sẻ kernel host” đúng với container OS-level thông thường, nhưng cần nêu rõ loại isolation. Một số nền tảng triển khai container bên trong lightweight VM hoặc utility VM.

## 23. Deployment topology: container trực tiếp trên host hay trong VM

Hai topology phổ biến:

~~~mermaid
flowchart TD
    A["Physical host"]
    A --> B["Host OS / kernel"]
    B --> C["Container runtime"]
    C --> D["Container A"]
    C --> E["Container B"]
~~~

~~~mermaid
flowchart TD
    A["Physical host"]
    A --> H["Hypervisor"]
    H --> V1["Guest OS 1"]
    H --> V2["Guest OS 2"]
    V1 --> C1["Container runtime"]
    C1 --> D1["Container A"]
    V2 --> C2["Container runtime"]
    C2 --> D2["Container B"]
~~~

Topology thứ nhất chạy container trực tiếp trên host OS. Topology thứ hai chạy container bên trong guest OS của một hoặc nhiều VM. Mô hình thứ hai có thêm lớp kernel/virtualization boundary nhưng cũng thêm overhead và operational layer.

## 24. Khi nào chọn container, khi nào chọn system VM?

Container thường phù hợp khi:

- Cần đóng gói user-space và triển khai nhất quán.
- Muốn khởi chạy nhanh và mật độ workload cao.
- Các workload tương thích với kernel host.
- Cần scale và orchestration theo process/service.
- Cần quản lý resource bằng namespace/cgroup và policy OS.

System VM thường phù hợp khi:

- Cần guest OS hoặc kernel riêng.
- Cần chạy OS khác với host trong phạm vi hypervisor hỗ trợ.
- Cần kernel module/driver hoặc cấu hình kernel riêng.
- Cần boundary giữa các workload ở cấp guest kernel.
- Cần mô phỏng một máy tính hoặc môi trường OS hoàn chỉnh.

Có thể kết hợp cả hai: dùng VM làm boundary hạ tầng và container làm đơn vị triển khai bên trong guest OS.

## 25. Khi nào cần language runtime?

Language runtime được chọn theo cách ứng dụng được xây dựng và execution model:

- Chương trình cần interpreter hoặc bytecode engine.
- Ứng dụng cần JIT hoặc managed memory.
- Runtime cung cấp module loading, reflection, scheduler hoặc async execution.
- Ứng dụng cần runtime library/API cụ thể.
- Nền tảng triển khai yêu cầu một runtime version tương thích.

Đây không phải quyết định thay thế container hay VM. Nếu ứng dụng cần runtime, runtime đó có thể được bundled trong image, cài trên host, hoặc được cung cấp bên trong guest OS.

## 26. Ví dụ kiến trúc kết hợp

Một service có thể được triển khai như sau:

~~~text
Physical infrastructure
  -> Hypervisor
      -> Guest Linux OS
          -> Container runtime
              -> Application container
                  -> Application process
                      -> Managed language runtime
                          -> Application modules
                  -> Native shared libraries
~~~

Trong ví dụ này:

- Hypervisor cung cấp system VM.
- Guest Linux cung cấp kernel và OS user-space.
- Container runtime tạo container trong guest OS.
- Container image đóng gói ứng dụng và dependency user-space.
- Application process sử dụng managed language runtime.
- Native libraries được load trong process theo ABI và loader policy.

Mỗi lớp có version, configuration, security boundary và lifecycle riêng. Điều tra lỗi cần xác định lỗi thuộc hypervisor, guest OS, container setup, application process, language runtime hay native dependency.

## 27. Performance trade-offs

Không thể kết luận container luôn nhanh hơn VM hoặc language runtime luôn chậm hơn native code chỉ từ tên gọi.

Các yếu tố ảnh hưởng:

- Startup: tạo process/container thường khác boot guest OS.
- CPU: container thường dùng host scheduler; VM có thêm guest scheduling và hypervisor scheduling.
- Memory: VM có guest OS overhead; container có user-space và resource accounting riêng.
- I/O: virtualization, storage/network backend và mount mode có thể ảnh hưởng.
- Runtime: JIT warm-up, GC, interpreter và module loading phụ thuộc ứng dụng.
- Density: container có thể tăng mật độ process; VM có thể tăng isolation nhưng tốn guest overhead.
- Observability: metric host, guest, cgroup và process không cùng accounting domain.

Benchmark cần giữ workload và resource limits tương đương, đồng thời đo ở đúng lớp. Không so sánh RSS của process trong container với RAM cấp cho VM như thể chúng là cùng metric.

## 28. Compatibility: kernel, ABI và runtime version

Container image có thể mang user-space libraries riêng nhưng vẫn phụ thuộc kernel interface của host. Một binary hoặc native library có thể yêu cầu syscall, kernel feature hoặc ABI không có trên host.

System VM có guest kernel riêng, nhưng vẫn cần hypervisor hỗ trợ CPU feature và virtual device. Guest OS cần driver phù hợp với thiết bị ảo.

Language runtime có compatibility contract riêng: runtime version, architecture, native ABI, module format và runtime library. Nếu runtime dùng native library, compatibility chain còn phụ thuộc OS và loader.

Khi kiểm tra compatibility, phân lớp:

1. Hardware/CPU capability.
2. Hypervisor và virtual hardware nếu có.
3. Guest/host kernel interface.
4. Container runtime và isolation features.
5. User-space libraries và ABI.
6. Application runtime và module format.
7. Application configuration và external services.

## 29. Security và blast radius theo từng lớp

Mỗi lớp có thể giới hạn một nhóm rủi ro:

- System VM giúp tách guest kernel và process domain khỏi host/guest khác.
- Container policy giới hạn process, filesystem, network và resource trong một host kernel.
- Language runtime có thể kiểm soát type, memory model, module hoặc API được expose.
- Application authorization quyết định caller được thực hiện operation nào.
- External service identity và network policy giới hạn quyền giữa các service.

Không lớp nào thay thế hoàn toàn lớp khác. Một container chạy với privileged mode có thể có quyền lớn trên host; một VM có shared folder/management channel quá rộng vẫn có đường truy cập host; một managed runtime có native extension không tin cậy vẫn có thể compromise process.

Defense in depth cần cấu hình quyền tối thiểu và kiểm thử boundary thật sự được cưỡng chế.

## 30. Những nhầm lẫn cần tránh

**“Container là một VM nhẹ.”** Không. Container OS-level thông thường cô lập process bằng cơ chế kernel host; system VM ảo hóa phần cứng và chạy guest kernel.

**“Container có kernel riêng vì có filesystem riêng.”** Không. Filesystem view riêng không chứng minh có kernel riêng.

**“Container image là một VM disk image.”** Không. Image container chủ yếu đóng gói user-space layers và metadata; VM disk thường chứa hệ điều hành guest và boot environment.

**“Container runtime là language runtime.”** Không. Container runtime quản lý container lifecycle; language runtime thực thi chương trình theo execution model của nó.

**“Language VM là system VM.”** Không. Language VM thực thi bytecode/managed code; system VM chạy guest OS trên phần cứng ảo.

**“Chạy trong container nghĩa là không cần OS.”** Không. Container phụ thuộc kernel host và các interface OS.

**“Container và VM là hai lựa chọn loại trừ nhau.”** Không. Container thường chạy bên trong VM.

**“Mọi container đều chia sẻ kernel host trong mọi nền tảng.”** Không. Một số nền tảng dùng lightweight/utility VM để cung cấp isolation khác; cần xác định implementation.

**“Container tự động bảo vệ khỏi code độc hại.”** Không. Quyền, capabilities, mounts, syscall policy và kernel attack surface vẫn quan trọng.

**“Shared runtime trong container là runtime của container engine.”** Không. Runtime ứng dụng và container runtime là hai vai trò khác nhau.

**“Đo memory container bằng RSS của một process là đủ.”** Không. Cgroup accounting, page cache, sidecar và process khác có thể đóng góp vào usage.

**“Container hóa ứng dụng tự giải quyết compatibility.”** Không. Kernel, ABI, architecture, native libraries và runtime version vẫn phải tương thích.

## 31. Ghi nhớ

Container, system VM và language runtime là ba lớp khái niệm khác nhau:

1. **Container:** đóng gói user-space và cô lập process/resource bằng cơ chế của OS; container thông thường chia sẻ kernel host.
2. **System VM:** ảo hóa máy tính để chạy guest OS với kernel riêng dưới sự quản lý của hypervisor.
3. **Language runtime:** cung cấp execution environment cho chương trình; có thể gồm interpreter/JIT, memory manager, loader và runtime services.
4. **Container runtime:** phần mềm host tạo và quản lý container; không phải language runtime của ứng dụng.
5. **Có thể lồng nhau:** application runtime chạy trong process của container, container chạy trực tiếp trên host hoặc bên trong guest OS của VM.
6. **Boundary khác nhau:** kernel isolation, hardware virtualization và managed execution là những cơ chế riêng.
7. **Compatibility khác nhau:** kernel/ABI, virtual hardware, user-space library và application runtime version cần được kiểm tra theo từng lớp.
8. **Performance và security cần đo theo đúng lớp:** không suy ra overhead hoặc mức cô lập chỉ từ tên gọi.

Khi nghe một hệ thống “chạy trong VM”, “được container hóa” hoặc “chạy trên một runtime”, hãy hỏi chính xác lớp nào đang được nói tới, ai cung cấp kernel, process được cô lập ra sao và chương trình thực thi bằng thành phần nào. Phân biệt đúng các lớp giúp thiết kế, triển khai, chẩn đoán và bảo vệ phần mềm một cách chính xác, không phụ thuộc ngôn ngữ lập trình.
