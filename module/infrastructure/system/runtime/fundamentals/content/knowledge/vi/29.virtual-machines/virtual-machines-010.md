# Giới hạn của tính di động và sự khác nhau giữa các triển khai máy ảo

## 1. Vì sao cùng một máy ảo vẫn có thể chạy khác nhau?

Máy ảo (virtual machine, VM) tạo ra một hợp đồng thực thi trừu tượng để chương trình hoặc hệ điều hành khách không phải phụ thuộc trực tiếp vào mọi chi tiết của máy vật lý. Tuy nhiên, trừu tượng hóa không có nghĩa là mọi khác biệt của host đều biến mất.

Một chương trình có thể chạy trên nhiều VM nhưng vẫn gặp khác biệt do:

- Phiên bản virtual instruction set hoặc virtual hardware khác nhau.
- Runtime/VM implementation diễn giải hoặc tối ưu instruction khác nhau.
- Host OS, CPU feature, memory model và thiết bị khác nhau.
- Thư viện native, system API hoặc FFI phụ thuộc nền tảng.
- Clock, scheduler, filesystem, network và giới hạn tài nguyên khác nhau.
- Cấu hình bảo mật, quyền và capability khác nhau.

Bài học thuộc chương **Máy ảo** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Theo phạm vi module, runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài xét cả system VM và process/application VM, đồng thời phân biệt tính di động của chương trình, môi trường thực thi và trạng thái máy ảo.

**Ý chính:** tính di động luôn có điều kiện. Cần xác định phần nào được chuẩn hóa bởi virtual ISA/ABI, phần nào phụ thuộc runtime implementation, và phần nào còn phụ thuộc host hoặc dịch vụ bên ngoài.

## 2. Tính di động của VM là gì?

**Portability (tính di động)** là khả năng chuyển một chương trình, workload hoặc trạng thái thực thi sang môi trường khác mà vẫn giữ được hành vi cần thiết theo một hợp đồng đã xác định.

Từ “di động” có thể nói về nhiều thứ khác nhau:

- **Source portability:** mã nguồn có thể được build trên nhiều nền tảng.
- **Binary portability:** binary có thể được nạp và chạy trên nhiều nền tảng mà không cần build lại.
- **Virtual instruction portability:** bytecode hoặc virtual ISA có thể được nhiều VM implementation thực thi.
- **Runtime portability:** runtime có mặt trên các nền tảng đích và cung cấp cùng semantics cần thiết.
- **Environment portability:** cấu hình, thư viện, quyền và dịch vụ cần thiết có thể được tái tạo.
- **State portability:** snapshot/checkpoint có thể được restore ở implementation hoặc host khác.
- **Operational portability:** workload có thể triển khai, giám sát, backup và phục hồi theo quy trình tương đương.

Một workload có thể portable ở tầng instruction nhưng không portable ở tầng device, native library hoặc snapshot.

## 3. Hai phạm vi VM có giới hạn di động khác nhau

| Khía cạnh | System VM | Process/application VM |
| --- | --- | --- |
| Môi trường cung cấp | Máy tính ảo gồm CPU, memory, firmware và thiết bị | Mô hình thực thi cho một process/workload |
| Đơn vị cần di chuyển | VM image, disk, memory và virtual device state | Bytecode/module, runtime configuration, heap/task state nếu cần |
| Phụ thuộc nổi bật | Hypervisor, virtual hardware, CPU features, device model | Virtual ISA, runtime version, host APIs và native dependencies |
| Cross-architecture | Thường cần emulation/translation nếu khác ISA | Có thể khả thi nếu có VM implementation cho host mới |
| Snapshot | Có thể chứa CPU, RAM, device và disk state | Có thể chứa heap, thread/task, continuation và runtime metadata |

Hai loại đều cần bảo đảm trạng thái và semantics, nhưng phạm vi phụ thuộc khác nhau. Không nên lấy khả năng di động của bytecode để suy ra rằng toàn bộ system VM image cũng chạy được trên mọi host.

## 4. Các tầng quyết định tính di động

Có thể phân tích portability theo các tầng:

~~~text
Application behavior and data
            |
            v
Application libraries / native extensions
            |
            v
Runtime APIs and virtual instruction semantics
            |
            v
Virtual ABI / module and state format
            |
            v
VM implementation / hypervisor
            |
            v
Host OS, CPU, devices and external services
~~~

Tầng trên có thể portable nhưng vẫn gọi xuống một tầng dưới phụ thuộc nền tảng. Ví dụ, bytecode có thể chạy trên nhiều kiến trúc, nhưng native extension chỉ được build cho một OS/CPU cụ thể.

### Câu hỏi phân tích

Ở mỗi tầng, cần xác định:

- Hợp đồng nào được chuẩn hóa?
- Thành phần nào cung cấp implementation?
- Có version hoặc feature negotiation không?
- Khác biệt nào được phép và khác biệt nào làm thay đổi hành vi?
- Có adapter hoặc fallback khi host thiếu capability không?

## 5. Virtual ISA portable tới đâu?

Một virtual ISA có thể định nghĩa instruction độc lập với ISA vật lý. Nếu hai VM implementation tuân thủ cùng semantics, cùng bytecode có thể chạy trên nhiều kiến trúc host.

Nhưng tính di động phụ thuộc:

- Định dạng module/bytecode có tương thích không?
- Opcode và semantics có giống nhau không?
- Kiểu số, overflow, conversion và floating-point có cùng quy tắc không?
- Memory model và atomic operation có được hỗ trợ không?
- Exception, trap và instruction side effect có tương đương không?
- Extension hoặc feature optional có được kiểm tra không?

Chỉ giống opcode là chưa đủ. Hai implementation phải thống nhất cả cách instruction xử lý kiểu dữ liệu, lỗi và trạng thái quan sát được.

## 6. Version của virtual ISA và module format

Virtual ISA có thể tiến hóa theo thời gian:

- Thêm instruction hoặc feature mới.
- Sửa lỗi hoặc làm rõ semantics.
- Thay đổi module metadata.
- Thêm kiểu dữ liệu hoặc memory model.
- Loại bỏ feature cũ hoặc đánh dấu deprecated.

Một module được tạo cho phiên bản mới có thể không chạy trên VM cũ. Ngược lại, VM mới có thể cần chế độ tương thích để chạy module cũ.

### Các chiến lược tương thích

- Gắn version vào module hoặc bytecode.
- Khai báo feature bắt buộc và feature tùy chọn.
- Từ chối module không được hỗ trợ bằng lỗi rõ ràng.
- Duy trì compatibility profile cho module cũ.
- Chuyển đổi module bằng toolchain có kiểm tra semantics.

Không nên giả định mọi VM implementation tự động hỗ trợ mọi version hoặc extension của cùng một định dạng.

## 7. Runtime implementation có thể khác nhau

Cùng một virtual ISA có thể được thực thi bằng nhiều chiến lược:

| Cách triển khai | Cách hoạt động | Đặc điểm |
| --- | --- | --- |
| **Interpreter** | Đọc, decode và thực thi từng instruction hoặc nhóm instruction | Dễ kiểm soát semantics; có chi phí dispatch |
| **JIT compiler** | Dịch instruction thành mã máy khi chương trình chạy | Có thể tối ưu theo workload; cần quản lý code cache và deoptimization |
| **AOT compiler** | Dịch trước khi chạy sang mã máy hoặc representation đã tối ưu | Giảm công việc compile lúc chạy; binary thường gắn với target cụ thể |
| **Dynamic translator** | Dịch block hoặc instruction từ ISA nguồn sang ISA host | Có thể hỗ trợ khác kiến trúc; cần giữ chính xác trạng thái nguồn |
| **Hardware-assisted virtualization** | Dùng tính năng CPU để chạy guest với hỗ trợ của hypervisor | Hiệu quả với host/guest ISA tương thích; vẫn có VM exit và chi phí I/O |
| **Full emulation** | Mô phỏng hành vi CPU/thiết bị bằng phần mềm | Có thể mô phỏng khác kiến trúc; thường tốn chi phí hơn |

Các chiến lược có thể kết hợp. Ví dụ, VM có interpreter làm đường chạy ban đầu rồi JIT các đoạn nóng.

## 8. Interpreter và JIT có thể khác về hiệu năng nhưng không được khác semantics

Interpreter và JIT có thể có latency khởi động, throughput, memory footprint và cách quan sát khác nhau. Nhưng nếu cùng tuyên bố hỗ trợ một virtual ISA profile, chúng phải giữ hành vi mà profile đó quy định.

Các điểm cần tương đương:

- Kết quả instruction và kiểu dữ liệu.
- Thứ tự side effect theo memory model.
- Exception/trap và vị trí PC khi lỗi.
- Hành vi overflow, conversion và rounding.
- Quy tắc truy cập object/memory.
- Semantics của atomic và synchronization.

JIT có thể tối ưu dựa trên giả định. Khi giả định sai, runtime phải deoptimize hoặc chuyển sang đường thực thi đúng. Nếu implementation tối ưu tạo kết quả khác interpreter ở trường hợp hợp lệ, đó là lỗi tương thích.

## 9. AOT và binary phụ thuộc target

AOT compilation có thể tạo mã máy trước khi chương trình chạy. Mã đầu ra thường phụ thuộc:

- ISA và extension CPU.
- OS và binary format.
- ABI và calling convention.
- Runtime support library.
- Linker, loader và relocation rules.

Một binary AOT cho x86-64 không mặc nhiên chạy trực tiếp trên AArch64. Có thể cần build lại, dùng dynamic translation hoặc chạy trong một VM/emulator hỗ trợ ISA đó.

Một số hệ thống tạo nhiều code variant hoặc dùng portable intermediate representation rồi compile tại máy đích. Cần phân biệt file module trung gian với native binary cuối cùng.

## 10. Hardware virtualization và emulation không giống nhau

**Hardware virtualization** cho phép guest chạy trên CPU có hỗ trợ virtualization, với hypervisor kiểm soát các hoạt động đặc quyền và tài nguyên. Thông thường guest virtual CPU có cùng họ ISA với host CPU, dù hypervisor có thể che bớt hoặc mô phỏng một số feature.

**Emulation** mô phỏng một kiến trúc hoặc thiết bị bằng phần mềm. Nó có thể cho phép chạy guest ISA khác host ISA, nhưng phải chuyển đổi instruction, register, exception và device behavior.

| Tiêu chí | Hardware virtualization | Emulation |
| --- | --- | --- |
| ISA guest/host | Thường cùng họ hoặc tương thích | Có thể khác kiến trúc |
| Thực thi CPU | Phần lớn instruction chạy trực tiếp với kiểm soát của hypervisor | Instruction được mô phỏng/dịch bằng phần mềm hoặc kết hợp |
| Hiệu năng | Thường gần native hơn với workload phù hợp | Có thể chậm hơn, đặc biệt khi mô phỏng thiết bị/ISA |
| Portability | Phụ thuộc feature CPU và hypervisor | Có thể rộng hơn về kiến trúc nhưng phụ thuộc độ đầy đủ của emulator |
| Device behavior | Virtual device hoặc passthrough | Device model được mô phỏng hoặc chuyển tiếp |

Không phải mọi tính năng đều được hỗ trợ chỉ vì CPU có virtualization extension; hypervisor và cấu hình VM cũng phải hỗ trợ.

## 11. Host CPU feature và ISA extension

Hai máy cùng kiến trúc tổng quát vẫn có thể khác tập tính năng CPU:

- Vector/SIMD extension.
- Atomic instruction hoặc memory feature.
- Crypto acceleration.
- Virtualization extension.
- Register hoặc control state bổ sung.
- Page size và các tính năng quản lý bộ nhớ.

Nếu VM expose feature mà host đích không có, guest có thể không khởi động hoặc instruction gây lỗi khi chạy.

### CPU feature baseline

Một cách tăng portability là cấu hình virtual CPU theo baseline chung mà mọi host đích đều hỗ trợ. Guest sẽ ít thấy feature riêng của host, đổi lại có thể không tận dụng phần cứng mới.

Nếu cần feature nâng cao, cần:

- Kiểm tra capability trước khi sử dụng.
- Dùng code path fallback.
- Chỉ migration giữa host có tập feature tương thích.
- Giữ virtual CPU model ổn định trong vòng đời VM.

## 12. Endianness, word size và data representation

Virtual ISA có thể định nghĩa byte order, kích thước kiểu và cách biểu diễn dữ liệu. Nhưng khi chương trình gọi native code hoặc trao đổi dữ liệu với host, khác biệt có thể xuất hiện:

- Little-endian và big-endian.
- 32-bit và 64-bit pointer width.
- Kích thước kiểu native như long hoặc enum.
- Struct padding và alignment.
- Biểu diễn floating-point hoặc vector.
- Character encoding và string representation.

Nếu module dùng định dạng serialization portable với kích thước/byte order rõ ràng, dữ liệu có thể chuyển giữa host dễ hơn. Nếu ghi raw memory layout của struct vào file hoặc network, dữ liệu có thể phụ thuộc compiler/ABI/architecture.

## 13. Floating-point và tính nhất quán số học

Các implementation có thể khác nhau về:

- Hỗ trợ và sử dụng fused multiply-add.
- Thứ tự thực hiện phép toán.
- Rounding mode.
- Subnormal handling.
- NaN payload và so sánh NaN.
- Precision trung gian.
- Thư viện toán học và thuật toán tối ưu.

Virtual ISA có thể chuẩn hóa một phần semantics, nhưng kết quả vẫn có thể khác nếu specification cho phép sai số hoặc implementation dùng thư viện host khác nhau.

### Cách thiết kế

- Xác định tolerance số học cho bài toán.
- Không so sánh floating-point bằng equality tuyệt đối khi không phù hợp.
- Dùng thuật toán ổn định về số học.
- Kiểm thử trên các host/runtime implementation khác nhau.
- Nếu cần kết quả bit-for-bit, phải định nghĩa chặt rounding, operation ordering và thư viện toán học.

Không nên mặc định mọi phép toán floating-point đều cho kết quả bit-identical trên mọi CPU và runtime.

## 14. Memory model và concurrency

Một VM có thể chạy trên CPU host với memory model khác. Runtime phải triển khai semantics của virtual machine mà chương trình dựa vào.

Khác biệt có thể nằm ở:

- Thứ tự load/store được quan sát giữa thread.
- Atomic operation và memory order.
- Visibility của dữ liệu sau lock/unlock.
- Cache coherence và barrier.
- Scheduling và timing của race condition.

Một chương trình có data race hoặc phụ thuộc vào thứ tự không được bảo đảm có thể tình cờ chạy trên một implementation rồi thất bại trên implementation khác.

### Portability cần synchronization đúng

- Dùng lock, atomic và synchronization primitive theo contract.
- Không dựa vào timing hoặc thứ tự thread tình cờ.
- Không giả định volatile thay thế được atomic/memory barrier.
- Kiểm thử với nhiều vCPU/thread và mức tải khác nhau.

## 15. Host OS và system API

Process VM có thể cung cấp instruction portable, nhưng chương trình vẫn có thể gọi API của host:

- File và filesystem.
- Process, thread và signal.
- Network socket.
- Clock và timer.
- Device, graphics và audio.
- Credential, security store và service manager.

Các API này khác nhau giữa hệ điều hành. Một runtime có thể cung cấp abstraction chung, nhưng nếu ứng dụng gọi native API trực tiếp thì tính di động giảm.

### Ví dụ

Một module bytecode có thể chạy trên nhiều OS. Nhưng nếu nó yêu cầu một thư viện native chỉ có trên Windows hoặc gọi một API Linux-specific, module đó không còn portable trên mọi host chỉ nhờ bytecode.

## 16. Filesystem và đường dẫn

Filesystem có nhiều khác biệt:

- Path separator và quy tắc drive/volume.
- Case-sensitive hoặc case-insensitive.
- Permission model, owner và ACL.
- Symbolic link, hard link và file type.
- File locking và sharing semantics.
- Atomic rename và durability.
- Maximum path length và tên dành riêng.
- Timestamp resolution và metadata.

Một ứng dụng giả định A.txt và a.txt luôn là hai file riêng có thể hoạt động khác nhau trên filesystem không phân biệt hoa thường.

### Giảm phụ thuộc

- Dùng filesystem API của runtime hoặc abstraction layer.
- Chuẩn hóa encoding và quy tắc đường dẫn.
- Không hard-code path tuyệt đối.
- Kiểm tra permission và feature thay vì suy đoán.
- Dùng định dạng dữ liệu portable thay vì dump raw memory.

## 17. Network, proxy và dịch vụ bên ngoài

Kết nối mạng phụ thuộc nhiều hơn virtual ISA:

- DNS, proxy và routing.
- Firewall, NAT và load balancer.
- TLS library, certificate store và trust policy.
- Socket option và timeout behavior.
- IPv4/IPv6 và network interface.
- Protocol version và server capability.

Một VM image có thể chạy giống nhau trên hai host nhưng request vẫn thất bại do network policy hoặc dependency bên ngoài khác nhau.

### External services không được snapshot tự động

Database session, message broker connection, cloud identity và remote lease có thể hết hạn hoặc thay đổi khi VM pause/restore/migrate. Sau khi tiếp tục, ứng dụng cần reconnect hoặc xác thực lại theo contract.

## 18. Thiết bị ảo, passthrough và portability

System VM thường dùng virtual device model để guest thấy một thiết bị chuẩn hóa. Nhưng các VM có thể hỗ trợ model/version khác nhau:

- Virtual disk controller.
- Network adapter.
- Display/graphics adapter.
- USB controller.
- Timer/interrupt controller.
- TPM hoặc thiết bị bảo mật ảo.

### Passthrough làm tăng phụ thuộc host

Khi gán thiết bị vật lý trực tiếp cho VM, guest có thể đạt hiệu năng hoặc tính năng tốt hơn. Tuy nhiên:

- Host đích cần thiết bị tương thích.
- Driver guest phải hỗ trợ thiết bị.
- IOMMU và hypervisor phải cho phép mapping an toàn.
- Device state có thể không snapshot/migrate được.
- Thiết bị có thể không được detach hoặc reset theo cách cần thiết.

VM dùng virtual device chuẩn thường dễ di động hơn VM phụ thuộc thiết bị passthrough.

## 19. Paravirtualization và guest drivers

Một số VM dùng **paravirtualized interface**: guest driver biết mình đang chạy trong môi trường ảo và giao tiếp với hypervisor bằng interface tối ưu thay vì mô phỏng hoàn toàn thiết bị vật lý.

Ưu điểm:

- Giảm chi phí device emulation.
- Tăng throughput I/O.
- Có thể cải thiện latency và batching.

Đánh đổi:

- Guest cần driver hoặc module tương thích.
- Hypervisor/host phải hỗ trợ cùng protocol/version.
- Migration có thể cần bảo đảm driver và device model tương thích.

Paravirtualization là một hợp đồng giữa guest và hypervisor; nó không tự động portable nếu interface chỉ có trên một nền tảng.

## 20. Clock, timer và thời gian pause

Các VM implementation có thể khác nhau về:

- Virtual wall clock và monotonic clock.
- Timer có tính thời gian pause/suspend không.
- Cách bù clock drift sau migration.
- Cách inject timer interrupt.
- Độ trễ khi guest nhận timer event.
- Nguồn thời gian sau snapshot/restore.

Nếu ứng dụng dựa vào giả định timer luôn chạy trong lúc VM pause, kết quả có thể khác giữa hypervisor. Nếu deadline được tính từ wall clock, clock step có thể làm timeout bất ngờ.

### Nguyên tắc

- Dùng monotonic clock cho duration/deadline.
- Xác định rõ timer có tính thời gian suspend hay không.
- Đồng bộ thời gian guest sau resume theo chính sách nền tảng.
- Không dùng raw monotonic timestamp từ VM cũ như timestamp toàn cục sau restore.

## 21. Randomness và nguồn entropy

Randomness có thể đến từ:

- Virtual CPU instruction.
- OS random service.
- Entropy pool của guest.
- Hypervisor-provided virtual device.
- Seed được cấp khi tạo VM.

Clone một snapshot có thể nhân bản trạng thái PRNG hoặc entropy pool. Nếu nhiều VM clone tiếp tục từ cùng trạng thái, chúng có thể tạo chuỗi giả ngẫu nhiên giống nhau hoặc làm suy yếu tính độc lập.

Với mục đích bảo mật, cần dùng cryptographic random API của OS/runtime và bảo đảm guest được seed/reseed phù hợp sau clone, restore hoặc resume. Không dùng timestamp làm nguồn entropy bảo mật.

## 22. Native library và FFI là giới hạn lớn của portability

Một process VM có thể chạy module portable nhưng vẫn phụ thuộc native library:

- Thư viện được build cho một OS/CPU/ABI.
- Struct layout và calling convention khác nhau.
- Native handle hoặc pointer không có representation portable.
- Allocator và ownership khác nhau.
- Exception hoặc callback ABI không tương thích.

### Cách giảm ràng buộc

- Dùng interface chuẩn hoặc C-compatible ABI có contract rõ.
- Đóng gói binary riêng cho từng target.
- Dùng adapter để che khác biệt platform.
- Tránh serialize raw pointer hoặc native object layout.
- Giữ ownership và allocator trong cùng boundary.

Nếu cần portability cao, chỉ nên dùng FFI ở một số boundary nhỏ và cô lập phần native-specific.

## 23. Runtime API và extension không đồng nhất

Hai runtime cùng hỗ trợ một virtual ISA có thể khác nhau ở API mở rộng:

- File/network API bổ sung.
- Threading/task model.
- Reflection hoặc metadata service.
- Native interop.
- Graphics/audio/device service.
- Security provider và cryptography.
- Debugging/profiling interface.

Một chương trình chỉ dùng phần chuẩn chung có thể portable rộng hơn. Chương trình dùng extension cần khai báo feature/version và có fallback khi runtime không hỗ trợ.

### Capability detection

Không nên chỉ kiểm tra tên hoặc version runtime nếu feature có thể bị tắt theo cấu hình. Hãy truy vấn capability cụ thể và xử lý trường hợp không có.

## 24. Environment và cấu hình host

Hành vi ứng dụng có thể phụ thuộc:

- Environment variables.
- Locale và character encoding.
- Timezone và DST rules.
- Current working directory.
- User/group identity và permission.
- Certificate store và trust roots.
- Proxy, DNS và network policy.
- Resource limit, quota và cgroup.

Một VM image giống nhau nhưng cấu hình host khác nhau có thể tạo hành vi khác. Cần quản lý environment như một phần của deployment contract.

## 25. Resource limit và scheduling

VM chia sẻ CPU, memory, storage và network với host hoặc các VM khác. Giới hạn có thể đến từ:

- vCPU quota hoặc CPU shares.
- Memory limit, ballooning hoặc overcommit.
- Storage IOPS/throughput quota.
- Network bandwidth và packet rate.
- File descriptor và process limit.
- Worker/thread limit.
- Hypervisor scheduling và noisy neighbor.

Một chương trình có thể chạy đúng nhưng latency/throughput khác mạnh giữa host. Portability về chức năng không bảo đảm hiệu năng giống nhau.

### Capacity là một phần của môi trường

Ứng dụng nên có giới hạn concurrency, backpressure, timeout và resource monitoring. Không giả định guest luôn được cấp toàn bộ tài nguyên ảo cùng lúc.

## 26. Determinism và kết quả có thể tái lập

Hai lần chạy cùng module có thể cho kết quả khác nếu chương trình phụ thuộc:

- Thứ tự thread hoặc event.
- Clock/timezone.
- Random seed.
- Network response.
- Filesystem state.
- External service.
- Floating-point behavior.
- Resource pressure và timeout.

**Deterministic execution** yêu cầu kiểm soát hoặc ghi lại các nguồn không xác định. VM có thể hỗ trợ deterministic replay, nhưng cần capture đủ event và state; chỉ snapshot RAM không đủ tái tạo mọi tương tác bên ngoài.

### Tách correctness khỏi reproducibility

Một chương trình có thể đúng theo contract dù thứ tự log hoặc thời gian hoàn thành khác nhau. Nếu cần kết quả bit-for-bit hoặc replay chính xác, yêu cầu phải được nêu rõ và kiểm soát clock, random, I/O, scheduling cùng external dependencies.

## 27. Snapshot và migration có thể không portable giữa VM implementation

Snapshot thường chứa dữ liệu phụ thuộc implementation:

- CPU model và register state.
- Virtual device model/version.
- Hypervisor metadata.
- Memory layout và page state.
- Timer/interrupt state.
- Disk format và snapshot chain.
- Runtime/JIT metadata hoặc native code cache.

Một snapshot tạo bởi hypervisor A có thể không restore trực tiếp trên hypervisor B dù cả hai đều chạy cùng guest OS.

### Phân biệt ba loại artifact

| Artifact | Nội dung | Khả năng di động thường gặp |
| --- | --- | --- |
| Application package/module | Code, config và dependency ứng dụng | Có thể cao nếu interface portable |
| VM disk/image | OS, filesystem và phần mềm cài trong guest | Phụ thuộc virtual hardware, boot và image format |
| VM snapshot/checkpoint | RAM/CPU/device state tại một thời điểm | Thường phụ thuộc chặt implementation và version |

Đừng coi snapshot là một định dạng trao đổi chung nếu nền tảng không công bố compatibility contract.

## 28. Live migration có điều kiện

Live migration thường yêu cầu host nguồn và đích tương thích về:

- CPU feature và virtual CPU model.
- Hypervisor version hoặc migration protocol.
- Virtual device model và driver.
- Storage visibility hoặc cơ chế copy disk.
- Network configuration và identity.
- Timer, interrupt và device state.
- Security policy và encryption key.

Migration có thể thất bại nếu host đích thiếu feature hoặc thiết bị đang passthrough không thể chuyển. Một số nền tảng chỉ hỗ trợ migration trong cùng cluster/version hoặc cùng compatibility profile.

### Migration không di chuyển external state một cách thần kỳ

Database session, distributed lock, lease và remote transaction có thể hết hạn trong lúc migration. Ứng dụng cần reconnect, renew lease và kiểm tra trạng thái side effect sau khi tiếp tục.

## 29. Containers không giống system VM

Container thường cô lập process và tài nguyên bằng cơ chế của kernel host, nhưng chia sẻ kernel đó. System VM cung cấp một kernel guest riêng chạy trên virtual hardware.

| Container | System VM |
| --- | --- |
| Chia sẻ kernel host | Có kernel guest riêng |
| Image chủ yếu chứa user-space filesystem và config | Image có thể chứa disk của cả guest OS |
| Phụ thuộc kernel host và ABI hệ thống | Phụ thuộc hypervisor, virtual hardware và guest OS |
| Thường nhẹ và khởi động nhanh | Thường có overhead và thời gian khởi động cao hơn |
| Không thể chạy kernel khác họ chỉ bằng cách đổi image trên host không hỗ trợ | Có thể chạy guest OS khác nếu hypervisor/emulator hỗ trợ |

Container có thể chạy bên trong system VM. Khi đó portability phụ thuộc cả container image, kernel guest, host hypervisor và cấu hình.

## 30. Bảo mật và policy có thể giới hạn portability

Một VM có thể chạy được về mặt kỹ thuật nhưng bị policy chặn:

- Hypervisor không cho phép nested virtualization.
- Guest không được passthrough thiết bị.
- Sandbox chặn syscall hoặc host import.
- Capability hoặc permission không được cấp.
- Secure boot yêu cầu key/certificate khác.
- Encryption key không có ở host đích.
- Runtime policy tắt JIT hoặc native code.

Portability cần tính cả khả năng được phép sử dụng tài nguyên, không chỉ khả năng kỹ thuật.

### Least privilege

Để dễ triển khai an toàn, nên khai báo rõ capability cần dùng và chỉ cấp những quyền đó. Một VM yêu cầu quyền host rộng có thể khó di chuyển qua môi trường có policy chặt hơn.

## 31. Version skew giữa host, hypervisor và guest tools

Trong một hệ thống ảo hóa, có thể có nhiều phiên bản độc lập:

- Guest OS.
- Guest additions/tools/driver.
- Virtual hardware version.
- Hypervisor.
- Management plane.
- Snapshot format.
- VM configuration schema.

Một phiên bản guest driver mới có thể cần device model mới; hypervisor cũ có thể không hiểu feature mới. Cần có ma trận tương thích và quy trình nâng cấp theo thứ tự.

Không nên nâng cấp riêng một thành phần mà không kiểm tra contract giữa các phiên bản.

## 32. Compatibility profile và feature negotiation

Một cách quản lý khác biệt là định nghĩa **compatibility profile**: tập ISA feature, virtual device và runtime API mà một VM/module được phép dựa vào.

Profile có thể xác định:

- Virtual CPU baseline.
- Virtual hardware version.
- Required/optional instruction extensions.
- Runtime API level.
- Device model và driver version.
- Memory model và atomic capability.
- Snapshot/migration compatibility.

Khi khởi chạy, host hoặc runtime có thể kiểm tra capability. Nếu thiếu feature bắt buộc, cần từ chối rõ; nếu feature tùy chọn không có, ứng dụng có thể dùng fallback.

## 33. Kiểm thử tính di động

Không nên chỉ thử trên máy phát triển. Một ma trận kiểm thử hữu ích có thể gồm:

| Trục kiểm thử | Các biến thể |
| --- | --- |
| VM implementation | Interpreter, JIT, AOT, emulator hoặc hypervisor được hỗ trợ |
| Host OS | Các OS/version trong phạm vi hỗ trợ |
| CPU | Kiến trúc và feature baseline khác nhau |
| Runtime/VM version | Phiên bản thấp nhất, phiên bản hiện tại và bản nâng cấp |
| Virtual hardware | Device model/version khác nhau |
| Resource | CPU/memory/I/O quota thấp và cao |
| Lifecycle | Cold start, pause/resume, snapshot/restore, migration |
| Failure | Host restart, network loss, device reset, timeout |

Không cần chạy mọi tổ hợp nếu ma trận quá lớn. Có thể chọn tổ hợp đại diện, pairwise testing và các boundary quan trọng theo rủi ro.

## 34. Kiểm tra semantics thay vì chỉ kiểm tra khởi động

Một VM khởi động thành công chưa chứng minh chương trình portable.

Các kiểm thử cần có:

- Kết quả instruction và kiểu dữ liệu.
- Floating-point và overflow boundary.
- Concurrency, atomic và memory ordering.
- File path, permission và case sensitivity.
- Network timeout, reconnect và TLS.
- Clock step/suspend/resume.
- Native library/FFI và ABI.
- Resource exhaustion và scheduler delay.
- Snapshot/restore khi có I/O đang chờ.
- Error behavior và recovery.

Nên kiểm tra cả kết quả, side effect và trạng thái sau lỗi, không chỉ exit code.

## 35. Chẩn đoán lỗi chỉ xuất hiện trên một VM implementation

Khi lỗi chỉ xảy ra ở một host hoặc VM:

1. Xác định artifact đang chạy: source, bytecode, AOT binary, VM image hay snapshot.
2. Ghi lại VM/runtime implementation và version.
3. Kiểm tra virtual ISA profile và feature được expose.
4. So sánh host OS, CPU feature, ABI và native dependencies.
5. Kiểm tra cấu hình clock, memory, device và resource limit.
6. Kiểm tra log VM exit, exception, JIT/deoptimization và guest driver.
7. Tách lỗi semantics khỏi khác biệt timing/performance.
8. Tạo test nhỏ tái hiện instruction/API gây lỗi.
9. So sánh cùng input trên implementation tham chiếu hoặc interpreter nếu có.
10. Xác định khác biệt là lỗi implementation, unsupported feature hay phụ thuộc môi trường của ứng dụng.

### Thông tin nên ghi lại

- VM/runtime/hypervisor name và version.
- Host OS, CPU model và feature profile.
- Guest OS hoặc module version.
- Virtual hardware/device model.
- Runtime flags và security policy.
- Resource quota và trạng thái pause/migration.
- Input, event sequence và correlation ID.

## 36. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Chạy trên VM nghĩa là chạy được trên mọi máy.» | Còn phụ thuộc virtual ISA version, runtime, host API, native library, device và policy. |
| «Bytecode portable thì toàn bộ ứng dụng portable.» | FFI, native extension, file/network API và external services vẫn có thể phụ thuộc nền tảng. |
| «Cùng virtual ISA thì hiệu năng giống nhau.» | Interpreter, JIT, AOT, CPU và resource scheduling có hiệu năng khác nhau. |
| «Interpreter và JIT có thể cho kết quả khác nhau tùy ý.» | Cùng profile phải giữ semantics; khác biệt kết quả hợp lệ là lỗi hoặc behavior chưa được chuẩn hóa. |
| «Cùng x86-64 là migration được giữa mọi host.» | CPU feature, hypervisor, virtual device và state format vẫn có thể không tương thích. |
| «Hardware virtualization chạy được guest khác ISA.» | Thường cần cùng họ ISA; khác ISA thường cần emulation hoặc translation. |
| «Snapshot là định dạng portable giữa các hypervisor.» | Snapshot thường chứa state phụ thuộc implementation/version. |
| «Copy RAM là đủ để migration.» | Cần phối hợp CPU, memory, timer, device, storage và external state. |
| «Container là một system VM nhẹ.» | Container chia sẻ kernel host; system VM có kernel guest riêng. |
| «Cùng API nghĩa behavior giống nhau.» | OS/runtime có thể khác semantics chi tiết, policy và giới hạn. |
| «Virtualization bảo đảm kết quả deterministic.» | Scheduling, clock, I/O, randomness và external services vẫn có thể không xác định. |
| «Chỉ cần kiểm tra VM khởi động.» | Cần kiểm thử semantics, side effect, lifecycle và recovery. |

## 37. Tự kiểm tra

**Câu 1.** Tính di động của virtual instruction khác tính di động của snapshot VM như thế nào?

**Câu 2.** Vì sao cùng virtual ISA nhưng interpreter và JIT vẫn có thể khác hiệu năng?

**Câu 3.** Khi nào hardware virtualization không đủ để chạy guest trên host khác kiến trúc?

**Câu 4.** Vì sao native library có thể làm một module bytecode mất tính di động?

**Câu 5.** Virtual CPU baseline giúp migration thế nào và phải đánh đổi điều gì?

**Câu 6.** Vì sao floating-point result có thể khác giữa implementation?

**Câu 7.** Vì sao snapshot có thể không restore được trên hypervisor khác?

**Câu 8.** Khi VM pause, vì sao timer và lease bên ngoài có thể trở nên không nhất quán?

**Câu 9.** Clone snapshot có thể tạo rủi ro gì với randomness và machine identity?

**Câu 10.** Một ma trận kiểm thử portability nên bao gồm những trục nào?

### Gợi ý đáp án

1. Virtual instruction portability nói về khả năng thực thi cùng module theo ISA contract; snapshot portability còn phụ thuộc CPU/device/runtime state format và hypervisor version.
2. Vì cách decode, dispatch, compile, optimize và quản lý code cache khác nhau; semantics phải giữ nhưng chi phí thực thi khác.
3. Khi guest ISA khác host ISA hoặc host thiếu feature cần thiết; cần emulator/translator hoặc virtual CPU profile tương thích.
4. Native library gắn với OS, CPU, ABI và binary format cụ thể; module có thể gọi ra ngoài virtual ISA.
5. Baseline giới hạn guest vào tập feature chung giữa host, giúp migration; đánh đổi là không dùng được mọi feature mới của host.
6. Rounding, operation ordering, FMA, subnormal handling và math library có thể khác nếu contract cho phép.
7. Snapshot có thể chứa CPU/device model, hypervisor metadata và format riêng không được implementation khác hỗ trợ.
8. VM pause không dừng dịch vụ bên ngoài; lease/connection có thể hết hạn trong khi guest không chạy, còn timer ảo có semantics tính hoặc không tính pause.
9. Clone có thể lặp PRNG/entropy state, key, machine ID hoặc network identity; cần reseed và tái tạo identity phù hợp.
10. VM implementation/version, host OS/CPU, runtime, virtual hardware, resource limit, lifecycle và failure modes.

## 38. Ghi nhớ

Khi đánh giá khả năng di động của một VM hoặc workload, hãy hỏi:

1. **Artifact nào cần di chuyển?** Source, bytecode, native binary, VM image hay snapshot?
2. **Hợp đồng nào được chia sẻ?** Virtual ISA, ABI, runtime API, device model và state format có cùng version không?
3. **Host có capability cần thiết không?** CPU feature, OS service, driver, memory model và security policy?
4. **Implementation khác nhau ở đâu?** Interpreter/JIT/AOT, emulation, hardware virtualization và device model?
5. **Trạng thái bên ngoài có còn hợp lệ?** Clock, network session, lease, identity, randomness và transaction?
6. **Đã kiểm thử behavior trên các môi trường đích chưa?** Khởi động thôi chưa đủ; cần semantics, side effect, lifecycle và recovery.

Tính di động của máy ảo có nhiều tầng: virtual ISA, runtime, ABI/API, host OS, CPU, thiết bị, dữ liệu và trạng thái vận hành. Interpreter, JIT, AOT, emulation và hardware virtualization có thể cùng thực hiện một hợp đồng nhưng khác về hiệu năng, yêu cầu host và phạm vi tương thích. Native dependency, host API, clock, memory model, device passthrough, resource limit và external service đều có thể giới hạn portability. Snapshot và live migration còn cần tương thích CPU/device/state format, không chỉ cùng guest OS.

Đối với **runtime của chương trình và phần mềm nói chung**, phân tích rõ từng tầng giúp xác định portability thực tế, chọn compatibility profile, thiết kế fallback, kiểm thử trên nhiều implementation và tránh nhầm lẫn giữa “có thể khởi chạy” với “hoạt động đúng và có thể vận hành ổn định”.
