# Máy ảo tiến trình và máy ảo hệ thống

## 1. Máy ảo là gì và vì sao có nhiều loại?

Máy ảo (Virtual Machine – VM) là một môi trường thực thi được tạo ra bằng phần mềm để cung cấp một mô hình máy hoặc môi trường chương trình có thể sử dụng. Thành phần chạy bên trong VM nhìn thấy một tập tài nguyên và quy tắc được mô tả bởi lớp ảo hóa, thay vì phải tương tác trực tiếp với toàn bộ phần cứng và hệ điều hành vật lý.

Từ “máy ảo” thường chỉ hai loại có phạm vi rất khác nhau:

- **Máy ảo tiến trình (Process Virtual Machine / Application Virtual Machine):** cung cấp môi trường thực thi cho một chương trình hoặc một tiến trình. VM thường quản lý cách chương trình được nạp, biểu diễn lệnh, truy cập bộ nhớ và sử dụng dịch vụ runtime. Vòng đời của VM thường gắn với vòng đời chương trình.
- **Máy ảo hệ thống (System Virtual Machine):** mô phỏng hoặc ảo hóa một máy tính ở cấp phần cứng. VM cung cấp CPU, bộ nhớ, thiết bị và firmware ảo để một hệ điều hành khách (guest OS) có thể khởi động và quản lý các tiến trình của nó.

Hai loại cùng dùng ý tưởng tạo một môi trường máy trừu tượng, nhưng khác nhau về đối tượng được ảo hóa, lớp quản lý, vòng đời và mức độ độc lập với hệ điều hành host.

Bài học thuộc chương **Máy ảo** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Vì vậy, máy ảo tiến trình được xem như một loại execution runtime tổng quát: nó có thể thực thi bytecode, intermediate representation, instruction set được mô phỏng hoặc một dạng chương trình đã đóng gói; không đồng nhất khái niệm này với riêng một ngôn ngữ.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Virtual Machine (VM)** | Môi trường máy hoặc chương trình được tạo và quản lý bằng phần mềm |
| **Process VM** | VM cung cấp môi trường thực thi cho một chương trình/tiến trình |
| **System VM** | VM cung cấp một máy tính ảo có thể chạy hệ điều hành khách |
| **Host** | Máy vật lý hoặc môi trường sở hữu tài nguyên và chạy lớp ảo hóa |
| **Guest** | Hệ điều hành hoặc chương trình chạy bên trong VM |
| **Hypervisor / VMM** | Lớp quản lý và cung cấp máy ảo hệ thống |
| **Virtual hardware** | CPU, memory, storage, network và thiết bị được trình bày dưới dạng ảo |
| **Guest OS** | Hệ điều hành được cài đặt và chạy trong system VM |
| **Execution runtime** | Thành phần cung cấp môi trường để chương trình được nạp, thực thi và quản lý |
| **Emulation** | Mô phỏng hành vi của một kiến trúc hoặc thiết bị bằng phần mềm |

## 2. Máy ảo tiến trình (Process Virtual Machine)

### 2.1. Mục tiêu

Máy ảo tiến trình tạo một môi trường thực thi cho một chương trình hoặc một nhóm module thuộc cùng ứng dụng. Nó có thể cung cấp:

- Mô hình lệnh hoặc instruction representation mà chương trình được build theo.
- Cách nạp module, kiểm tra định dạng và liên kết thành phần.
- Không gian địa chỉ hoặc vùng nhớ được quản lý.
- Quy tắc gọi hàm, chuyển điều khiển và xử lý lỗi.
- Dịch vụ runtime như cấp phát bộ nhớ, quản lý task, I/O hoặc tương tác với host.
- Ranh giới bảo vệ giữa chương trình và một số tài nguyên của host.

Process VM thường chạy trên hệ điều hành host như một process bình thường. Nó sử dụng các dịch vụ của host OS để lấy CPU, memory, file, network và các tài nguyên khác.

### 2.2. Vòng đời thường gắn với chương trình

Một process VM có thể được tạo khi chương trình bắt đầu, nạp module, thiết lập runtime state, thực thi và kết thúc khi chương trình hoàn thành. Một runtime có thể tạo nhiều execution context bên trong cùng một VM, nhưng VM vẫn thường thuộc về một ứng dụng hoặc một phiên thực thi.

~~~mermaid
flowchart TD
    A["Start application"] --> B["Create process VM"]
    B --> C["Load program / modules"]
    C --> D["Verify and prepare execution"]
    D --> E["Interpret / translate / execute"]
    E --> F["Runtime services"]
    F --> E
    E --> G["Program exits"]
    G --> H["Release VM resources"]
~~~

### 2.3. Chương trình chạy trong VM có nhất thiết là bytecode không?

Không. Bytecode là một dạng đầu vào phổ biến, nhưng process VM có thể thực thi nhiều loại biểu diễn:

- Bytecode hoặc intermediate representation độc lập phần cứng.
- Một tập lệnh ảo do runtime định nghĩa.
- Instruction set của kiến trúc khác thông qua emulator/binary translator.
- Mã native được nạp trong một execution environment có kiểm soát.
- Module được biên dịch hoặc dịch động trước khi thực thi.

Điểm cốt lõi là process VM cung cấp một hợp đồng thực thi riêng. Nó không nhất thiết phải là runtime của một ngôn ngữ lập trình cụ thể.

### 2.4. Interpreter và JIT có thể là các thành phần của process VM

Một process VM có thể diễn giải lệnh từng bước, biên dịch một phần sang mã native khi chạy (JIT), hoặc kết hợp nhiều phương thức. Interpreter/JIT là cơ chế thực thi; process VM là môi trường rộng hơn, có thể bao gồm loader, memory management, runtime services, security policy và lifecycle.

## 3. Máy ảo hệ thống (System Virtual Machine)

### 3.1. Mục tiêu

System VM cung cấp một máy tính ảo gần với máy vật lý: guest nhìn thấy CPU, bộ nhớ, thiết bị lưu trữ, card mạng và các thiết bị khác theo một cấu hình nhất định. Một guest OS có thể boot trên máy ảo và quản lý ứng dụng như khi chạy trên máy riêng.

Hypervisor hoặc Virtual Machine Monitor (VMM) quản lý việc tạo VM, phân phối tài nguyên vật lý, xử lý truy cập đặc quyền và cô lập các guest.

### 3.2. Vòng đời của system VM

Một system VM thường có vòng đời dài hơn một lần chạy ứng dụng:

1. Tạo cấu hình CPU, memory, disk, network và firmware ảo.
2. Khởi động virtual machine.
3. Firmware ảo thực hiện quá trình boot.
4. Guest OS khởi động kernel và dịch vụ.
5. Ứng dụng bên trong guest chạy.
6. VM có thể pause, resume, snapshot, migrate hoặc shutdown.

~~~mermaid
flowchart TD
    A["Physical host"] --> B["Hypervisor / VMM"]
    B --> C["Virtual CPU, memory, devices"]
    C --> D["Guest firmware / boot"]
    D --> E["Guest OS kernel"]
    E --> F["Guest services and applications"]
    F --> G["VM pause / snapshot / migrate / shutdown"]
~~~

### 3.3. Một system VM có thể chạy nhiều process

Guest OS trong system VM quản lý process, thread, file system, network stack và quyền truy cập giống một hệ điều hành độc lập. Vì vậy một system VM có thể chạy nhiều ứng dụng cùng lúc, trong khi process VM thường tập trung cung cấp môi trường cho một chương trình hoặc ứng dụng cụ thể.

## 4. Kiến trúc tổng quát của hai loại VM

### 4.1. Process VM

~~~mermaid
flowchart TD
    A["Physical machine"] --> B["Host OS"]
    B --> C["Host process"]
    C --> D["Process VM / execution runtime"]
    D --> E["Program and modules"]
    D --> F["Virtual execution model"]
    D --> G["Runtime services"]
    G --> B
~~~

Process VM thường là một lớp nằm trong process của host OS. Nó không cần boot một guest kernel đầy đủ.

### 4.2. System VM

~~~mermaid
flowchart TD
    A["Physical hardware"] --> B["Hypervisor / VMM"]
    B --> C["System VM"]
    C --> D["Virtual CPU / memory / devices"]
    D --> E["Guest OS"]
    E --> F["Guest processes and services"]
    B --> G["Other system VMs"]
~~~

System VM ảo hóa một máy tính để guest OS quản lý các process bên trong. Hypervisor nằm dưới guest OS hoặc hoạt động cùng host OS tùy kiến trúc.

## 5. So sánh Process VM và System VM

| Tiêu chí | Process VM | System VM |
|---|---|---|
| Đối tượng được ảo hóa | Môi trường thực thi của chương trình | Một máy tính/hardware platform |
| Thành phần chạy bên trong | Một chương trình hoặc ứng dụng | Một guest OS và nhiều ứng dụng |
| Hệ điều hành guest | Thường không cần guest OS riêng | Có guest OS |
| Lớp quản lý chính | Execution runtime/VM engine | Hypervisor/VMM |
| Vòng đời | Thường theo vòng đời chương trình | Có thể tồn tại lâu dài qua nhiều phiên ứng dụng |
| Instruction | Có thể là bytecode, IR, native hoặc ISA được mô phỏng | Thường là ISA CPU mà guest OS nhìn thấy |
| Thiết bị | Dùng API/runtime abstraction hoặc thiết bị ảo cấp ứng dụng | Virtual disk, NIC, controller, firmware và thiết bị khác |
| Isolation | Theo sandbox/runtime policy và OS process boundary | Theo hypervisor, guest kernel và cấu hình VM |
| Khả năng chạy nhiều OS | Không phải mục tiêu chính | Có thể chạy nhiều guest OS độc lập trên một host |
| Ví dụ sử dụng | Runtime thực thi module portable hoặc sandboxed application | Server consolidation, desktop VM, lab OS, cloud instance |

Tên gọi “process VM” và “application VM” đôi khi được dùng khác nhau giữa tài liệu. Cần xác định phạm vi ảo hóa thực tế thay vì chỉ dựa vào tên sản phẩm.

## 6. Hypervisor và Virtual Machine Monitor

Hypervisor là lớp quản lý system VM. Nó tạo virtual CPU, quản lý memory mapping, ảo hóa thiết bị và điều phối tài nguyên giữa guest và host.

### 6.1. Type 1 và Type 2

Một cách phân loại phổ biến:

- **Type 1 (bare-metal):** hypervisor chạy trực tiếp trên phần cứng hoặc là lớp nền tảng chính, quản lý guest VM.
- **Type 2 (hosted):** hypervisor chạy như phần mềm trên một host OS; host OS quản lý thiết bị vật lý và hypervisor dùng các dịch vụ của host.

~~~mermaid
flowchart TD
    subgraph T1["Type 1"]
        H1["Physical hardware"] --> V1["Hypervisor"]
        V1 --> G1["Guest VMs"]
    end
    subgraph T2["Type 2"]
        H2["Physical hardware"] --> O2["Host OS"]
        O2 --> V2["Hosted hypervisor"]
        V2 --> G2["Guest VMs"]
    end
~~~

Đây là mô hình khái quát. Sản phẩm thực tế có thể dùng kiến trúc lai, module trong kernel hoặc dịch vụ quản lý bên ngoài.

### 6.2. Hypervisor chịu trách nhiệm gì?

- Tạo và hủy VM.
- Phân phối vCPU và memory.
- Chặn hoặc điều phối thao tác đặc quyền của guest.
- Ánh xạ guest memory tới host memory.
- Cung cấp thiết bị ảo và I/O path.
- Quản lý interrupt/timer ảo.
- Theo dõi trạng thái VM để pause, snapshot hoặc migrate.
- Cô lập VM và áp dụng quota/policy.

Hypervisor không nhất thiết tự thực hiện mọi chức năng quản trị. Một management plane bên ngoài có thể điều khiển VM, storage, network và policy.

## 7. CPU virtualization: guest thực thi lệnh như thế nào?

### 7.1. Virtual CPU

Guest OS nhìn thấy một hoặc nhiều virtual CPU (vCPU). Hypervisor ánh xạ vCPU lên logical CPU hoặc core vật lý theo scheduler. Khi guest chạy, một phần instruction có thể thực thi trực tiếp trên CPU; thao tác cần quyền đặc biệt hoặc không thể chạy trực tiếp được xử lý qua cơ chế virtualization.

### 7.2. Trap-and-emulate

Trong mô hình trap-and-emulate, một thao tác nhạy cảm của guest gây trap hoặc VM exit tới hypervisor. Hypervisor kiểm tra trạng thái, mô phỏng kết quả hoặc thực hiện thao tác an toàn rồi cho guest tiếp tục.

~~~mermaid
sequenceDiagram
    participant G as Guest
    participant C as CPU virtualization
    participant H as Hypervisor
    G->>C: Execute guest instruction
    C->>C: Normal instruction runs
    C-->>H: Trap / VM exit for controlled operation
    H->>H: Validate and emulate/handle
    H-->>G: Resume guest
~~~

### 7.3. Hardware-assisted virtualization

CPU hiện đại có extension hỗ trợ virtualization, cho phép guest chạy trong execution mode được kiểm soát, với trạng thái CPU guest và host được quản lý rõ ràng. Khi cần can thiệp, CPU chuyển quyền điều khiển tới hypervisor theo cấu hình.

Hardware assistance giảm nhu cầu binary translation cho nhiều workload, nhưng không làm mọi thao tác trở nên miễn phí. VM exit, interrupt injection, memory translation và I/O vẫn có thể tạo overhead.

### 7.4. vCPU không phải core vật lý riêng

VM cấu hình 8 vCPU không đồng nghĩa host dành riêng 8 core vật lý. vCPU có thể được chia sẻ, overcommit hoặc bị giới hạn bởi scheduler/quota. Nếu host bận, guest có thể thấy vCPU ready nhưng chưa được cấp CPU.

## 8. Memory virtualization

### 8.1. Nhiều lớp địa chỉ trong system VM

Trong system VM có thể có ba lớp địa chỉ:

- **Guest virtual address:** địa chỉ mà process trong guest sử dụng.
- **Guest physical address:** địa chỉ vật lý mà guest OS tin rằng máy có.
- **Host physical address:** địa chỉ RAM vật lý thực trên host.

MMU và hypervisor phối hợp dịch địa chỉ qua các lớp này. Các cơ chế như nested paging (EPT/NPT trên những nền tảng tương ứng) giúp phần cứng hỗ trợ dịch guest physical sang host physical.

~~~text
Guest process virtual address
            |
       Guest page tables
            |
Guest physical address
            |
   Nested page translation
            |
Host physical address
            |
       Physical RAM
~~~

### 8.2. Overcommit và memory pressure

Hypervisor có thể cấp cho các VM tổng memory lớn hơn RAM vật lý nếu dựa vào giả định không phải guest nào cũng dùng hết cùng lúc. Khi nhiều guest cùng tăng memory usage, host có thể chịu áp lực và phải reclaim, balloon, swap hoặc áp dụng policy khác.

Memory overcommit tăng mức sử dụng tài nguyên nhưng cũng làm latency khó dự đoán và có nguy cơ host/guest thiếu memory.

### 8.3. Process VM có memory model riêng

Process VM có thể cung cấp vùng nhớ ảo cho chương trình, kiểm tra access, quản lý heap/stack hoặc dùng sandbox. Tuy nhiên, vùng nhớ đó vẫn thường được backing bởi memory của host process và host OS. Không nên nhầm memory abstraction của process VM với toàn bộ memory virtualization của system VM.

## 9. Device virtualization và I/O

System VM cần cung cấp thiết bị mà guest OS có thể điều khiển:

- Virtual disk/controller.
- Virtual network interface.
- Console/display.
- Timer và interrupt controller.
- USB hoặc thiết bị passthrough nếu nền tảng hỗ trợ.
- GPU hoặc accelerator ảo/chia sẻ tùy giải pháp.

### 9.1. Emulated device

Hypervisor mô phỏng hành vi của một thiết bị quen thuộc. Guest dùng driver có sẵn cho thiết bị đó; hypervisor chuyển yêu cầu tới backend trên host. Cách này có tính tương thích tốt nhưng có thể tốn CPU và tạo nhiều context switch.

### 9.2. Paravirtualized device

Guest dùng driver được thiết kế để giao tiếp hiệu quả với hypervisor, giảm chi phí mô phỏng một thiết bị vật lý đầy đủ. Ví dụ, virtio là một họ giao diện thiết bị paravirtualized thường gặp.

### 9.3. Device passthrough

Một thiết bị hoặc function phần cứng có thể được gán trực tiếp cho VM qua cơ chế như IOMMU và PCI passthrough. Cách này có thể cải thiện hiệu năng, nhưng làm giảm khả năng chia sẻ thiết bị và tăng yêu cầu về isolation, reset và quản lý lifecycle.

### 9.4. I/O path có thể trở thành bottleneck

Một workload CPU-bound có thể chạy gần native, nhưng I/O-heavy workload vẫn chịu overhead từ virtual device, host storage, network stack, interrupt và queueing. Cần benchmark theo đúng loại workload.

## 10. Isolation và ranh giới bảo mật

### 10.1. Isolation của process VM

Process VM có thể giới hạn quyền truy cập file, network, system API, memory hoặc module. Nhưng mức isolation phụ thuộc vào sandbox policy, runtime implementation và quyền của host process. Nếu runtime có lỗ hổng hoặc host process được cấp quyền quá rộng, boundary có thể bị vượt qua.

### 10.2. Isolation của system VM

System VM tạo boundary giữa guest và hypervisor/host. Guest thường không thể truy cập trực tiếp memory hoặc thiết bị của VM khác nếu isolation hoạt động đúng. Tuy nhiên, hypervisor, virtual device model, host kernel, management plane và shared hardware đều nằm trong threat model.

### 10.3. VM không phải ranh giới tuyệt đối

Rủi ro vẫn có thể đến từ:

- Hypervisor escape hoặc lỗi virtual device.
- Sai cấu hình shared folder, clipboard hoặc device passthrough.
- Side-channel qua CPU cache hoặc shared resource.
- Management API/credential bị lộ.
- Guest agent có quyền cao.
- Host compromise.

Isolation cần nhiều lớp: cập nhật hypervisor, giới hạn quyền, phân đoạn network, kiểm soát secret, logging và cấu hình tối thiểu.

## 11. Process VM và sandbox

Process VM có thể được dùng như sandbox để chạy chương trình không hoàn toàn tin cậy. Sandbox có thể giới hạn:

- System calls hoặc host API được phép.
- File system paths.
- Network destinations.
- CPU time và memory.
- Module được nạp.
- Quyền tạo thread/process.
- Truy cập thiết bị.

Một sandbox chỉ có hiệu lực trong phạm vi policy mà runtime thực sự cưỡng chế. Nếu chương trình được phép gọi native extension hoặc API host có quyền rộng, boundary có thể yếu hơn mong đợi.

Không nên đánh đồng “chạy trong VM” với “an toàn tuyệt đối”. Cần xác định attacker model, capability được cấp và đường thoát sang host.

## 12. Process VM và system VM có thể lồng nhau

Một process VM có thể chạy bên trong guest OS của system VM:

~~~mermaid
flowchart TD
    A["Physical host"] --> B["Hypervisor"]
    B --> C["System VM"]
    C --> D["Guest OS"]
    D --> E["Host process inside guest"]
    E --> F["Process VM / application runtime"]
    F --> G["Application"]
~~~

Ví dụ, một máy ảo hệ thống chạy Linux guest; bên trong guest, một process runtime thực thi chương trình portable. Khi đó:

- Hypervisor quản lý CPU/memory/device của system VM.
- Guest OS quản lý process và tài nguyên của ứng dụng.
- Process VM quản lý execution model và runtime services của chương trình.

Mỗi lớp có policy, resource accounting và failure boundary riêng. Một giới hạn memory ở process VM có thể nằm trong giới hạn memory của guest, vốn lại nằm trong giới hạn host.

## 13. Snapshot, checkpoint và restore

System VM có thể được lưu trạng thái để khôi phục về sau. Snapshot/checkpoint có thể bao gồm:

- vCPU state và register.
- Guest memory.
- Virtual device state.
- Disk state hoặc reference tới disk snapshot.
- Network/device metadata theo công cụ.

### 13.1. Snapshot không nhất thiết là backup đầy đủ

Một snapshot có thể chỉ lưu khác biệt của disk hoặc trạng thái memory, phụ thuộc nền tảng. Nếu storage nền bị mất hoặc snapshot chain hỏng, snapshot có thể không khôi phục được. Backup cần chính sách retention, kiểm tra restore và tính nhất quán dữ liệu.

### 13.2. Crash-consistent và application-consistent

- **Crash-consistent:** trạng thái tương tự mất điện đột ngột; guest OS và ứng dụng phải tự recovery.
- **Application-consistent:** ứng dụng được phối hợp quiesce/flush hoặc checkpoint trước khi snapshot để giảm nguy cơ dữ liệu dở dang.

Snapshot memory không tự bảo đảm database transaction hoặc dữ liệu ở remote service được commit đồng bộ.

### 13.3. Process VM checkpoint

Một process VM/runtime có thể hỗ trợ checkpoint trạng thái execution, heap hoặc task. Việc khôi phục phụ thuộc runtime có thể tái lập file handle, socket, clock, thread và external side effect hay không. Một snapshot memory đơn thuần không đủ để khôi phục mọi tài nguyên bên ngoài process.

## 14. Live migration và di chuyển VM

Live migration chuyển một system VM từ host vật lý này sang host khác trong khi cố gắng giảm thời gian gián đoạn:

1. Kiểm tra CPU feature, network và storage compatibility.
2. Copy phần lớn memory khi guest vẫn chạy.
3. Theo dõi và copy các page bị thay đổi.
4. Tạm dừng VM trong một khoảng ngắn.
5. Chuyển trạng thái CPU/device còn lại.
6. Resume VM trên host đích.

~~~mermaid
sequenceDiagram
    participant S as Source host
    participant D as Destination host
    participant G as Guest VM
    S->>D: Pre-copy memory pages
    G->>G: Continues running; pages change
    S->>D: Copy dirty pages again
    S->>G: Pause VM briefly
    S->>D: Transfer final CPU/device state
    D->>G: Resume on destination
~~~

Live migration cần compatibility về CPU features, virtual device model, storage/network và hypervisor version theo policy. Nếu host đích không cung cấp instruction/feature mà guest đã dùng, migration có thể thất bại hoặc cần CPU compatibility mode.

## 15. Containers khác máy ảo như thế nào?

Container thường cô lập process bằng các cơ chế của kernel host, chẳng hạn namespace, control group, filesystem isolation và security policy. Container không nhất thiết có guest kernel riêng.

| Tiêu chí | Container | System VM |
|---|---|---|
| Kernel | Dùng kernel host (trong mô hình container OS-level thông thường) | Có guest kernel riêng |
| Boundary chính | Process/resource isolation của OS | Hypervisor và virtual hardware |
| Startup | Thường nhanh và nhẹ hơn | Thường cần boot guest OS |
| OS kernel khác host | Thường không chạy kernel khác trực tiếp | Có thể chạy guest OS khác nếu hypervisor hỗ trợ |
| Overhead | Thường thấp hơn | Có thêm virtualization và guest OS overhead |
| Isolation | Phụ thuộc kernel host và cấu hình | Có boundary VM riêng nhưng hypervisor vẫn là trust base |
| Snapshot | Thường lưu image/volume/process state theo công cụ | Có thể snapshot disk, memory và device state |

Container và VM có thể được kết hợp: container chạy trong guest OS của system VM. Khi đó container cung cấp isolation cấp process bên trong boundary của VM.

Process VM lại là một khái niệm khác: nó cung cấp execution model cho chương trình và có thể chạy trong container hoặc trong system VM.

## 16. Virtualization khác emulation

Hai khái niệm có liên quan nhưng không giống nhau:

- **Virtualization:** tạo môi trường ảo hóa để guest sử dụng tài nguyên máy theo một kiến trúc được hỗ trợ; nhiều instruction có thể chạy trực tiếp trên CPU với sự kiểm soát của hypervisor.
- **Emulation:** mô phỏng hành vi của kiến trúc/thiết bị bằng phần mềm, có thể dịch từng instruction hoặc mô phỏng state machine.

Nếu host và guest dùng kiến trúc tương thích, hardware-assisted virtualization có thể chạy phần lớn code trực tiếp. Nếu host và guest khác ISA, emulator hoặc binary translation có thể cần chuyển instruction của guest thành instruction host.

Emulation thường linh hoạt hơn về khác biệt kiến trúc nhưng có thể chậm hơn đáng kể. Virtualization không đồng nghĩa mọi thiết bị đều được passthrough hoặc không có overhead.

## 17. Resource management và overcommit

VM không tạo thêm tài nguyên vật lý. Nó phân chia, chia sẻ hoặc giới hạn tài nguyên đang có:

- **CPU:** số vCPU, scheduling weight, quota, pinning và reservation.
- **Memory:** cấp phát, ballooning, swapping, reservation và limit.
- **Storage:** virtual disk, IOPS, throughput và capacity.
- **Network:** virtual switch, bandwidth limit, queue và packet processing.
- **Devices:** virtual device, passthrough và resource sharing.

### 17.1. Overcommit

Overcommit là cấp tổng tài nguyên ảo lớn hơn lượng tài nguyên vật lý có sẵn, dựa trên giả định mức sử dụng thực tế không đồng thời đạt cực đại. Nó có thể tăng utilization nhưng làm hiệu năng biến động khi nhiều VM cùng hoạt động mạnh.

### 17.2. Noisy neighbor

Một VM dùng nhiều CPU, I/O hoặc network có thể ảnh hưởng VM khác nếu tài nguyên được chia sẻ. Cần quota, reservation, QoS, storage/network isolation và monitoring.

### 17.3. Resource accounting nhiều tầng

Trong nested environment, cùng một workload có thể bị giới hạn ở nhiều lớp:

~~~text
Physical host capacity
    |
Hypervisor allocation / VM limit
    |
Guest OS quota / scheduler
    |
Container or process limit
    |
Process VM/runtime limit
    |
Application workload
~~~

Khi ứng dụng chậm, phải xác định lớp nào đang giới hạn tài nguyên. Tăng heap limit trong process VM không giúp nếu guest memory hoặc host memory đã cạn.

## 18. Hiệu năng và chi phí của virtualization

Virtualization có thể tạo overhead ở:

- VM entry/exit và trap handling.
- Nested page translation và TLB behavior.
- Virtual interrupt/timer.
- Virtual disk/network I/O.
- Device emulation và context switching.
- Guest OS scheduler cộng với host scheduler.
- Memory overcommit và swapping.
- Observability/agent trong guest.

### 18.1. CPU-bound workload

CPU-bound workload trên cùng ISA và hardware-assisted virtualization có thể chạy gần hiệu năng native trong nhiều trường hợp, nhưng kết quả phụ thuộc VM exit frequency, vCPU scheduling, memory translation và CPU contention.

### 18.2. I/O-bound workload

I/O-bound workload có thể chịu overhead lớn hơn do virtual device, storage backend, network virtualization và queueing. Paravirtualized driver hoặc passthrough có thể cải thiện nhưng đổi lấy yêu cầu compatibility và quản trị.

### 18.3. Process VM overhead

Process VM có thể thêm chi phí loader, verification, interpretation, JIT compilation, memory checks, runtime scheduling hoặc boundary crossing. Một số workload có thể được tối ưu tốt nhờ JIT/cache; workload khác cần khởi động nhanh hoặc latency ổn định hơn.

### 18.4. Benchmark đúng lớp

Đo riêng:

- Startup/boot time.
- Time to first useful work.
- Steady-state throughput.
- p95/p99 latency.
- CPU time và wall time.
- Memory footprint.
- I/O throughput/IOPS.
- VM exit hoặc context-switch rate nếu có công cụ.

Không dùng một chỉ số duy nhất để kết luận VM nhanh/chậm. So sánh cần cùng workload, resource limit, host load, storage/network backend và warm-up policy.

## 19. Khi nào dùng Process VM và khi nào dùng System VM?

| Nhu cầu | Mô hình phù hợp để cân nhắc | Lý do |
|---|---|---|
| Chạy chương trình theo một execution model portable | Process VM | Tách chương trình khỏi một số chi tiết nền tảng |
| Chạy module không hoàn toàn tin cậy trong sandbox | Process VM có policy chặt | Giới hạn API, memory và resource ở cấp chương trình |
| Chạy nhiều OS trên cùng server | System VM | Mỗi VM có guest OS riêng |
| Kiểm thử kernel/driver hoặc môi trường OS khác | System VM | Có thể boot guest OS và virtual devices |
| Cô lập workload server theo máy ảo | System VM | Boundary và resource allocation ở cấp máy |
| Chạy ứng dụng cũ cần OS/driver cụ thể | System VM hoặc emulation | Cung cấp môi trường hệ điều hành/thiết bị tương thích |
| Chạy containerized service | Container, có thể đặt trong System VM | Chọn theo yêu cầu kernel, deployment và isolation |
| Thực thi binary của ISA khác | Emulator/binary translation hoặc VM phù hợp | Cần hỗ trợ ISA và OS ABI mục tiêu |

Hai loại có thể kết hợp. Ví dụ, system VM cung cấp guest OS; container chạy trong guest; process VM chạy một ứng dụng portable bên trong container.

## 20. Quan sát và chẩn đoán VM

### 20.1. Chỉ số của Process VM

- Startup và module load time.
- Instruction/bytecode execution rate nếu có.
- JIT compile time và cache hit.
- Heap, stack và memory footprint.
- GC hoặc memory management activity nếu runtime có.
- Runtime task/thread count.
- Sandbox denials và host API failures.
- Exception/error rate hoặc execution failures.

### 20.2. Chỉ số của System VM

- vCPU utilization và vCPU ready/wait time.
- Guest CPU usage so với host CPU usage.
- Memory assigned, active, ballooned và swapped.
- Disk latency, throughput và IOPS.
- Network throughput, drops và queue depth.
- VM exit rate hoặc virtualization overhead nếu công cụ cung cấp.
- Snapshot/migration duration và failure.
- Host contention và noisy-neighbor signals.

### 20.3. Triệu chứng và hướng kiểm tra

| Triệu chứng | Có thể nằm ở lớp nào? | Hướng kiểm tra |
|---|---|---|
| Process VM startup chậm | Loader, verification, JIT, runtime initialization | Đo từng phase khởi động |
| Guest CPU thấp nhưng ứng dụng chậm | vCPU chưa được host cấp hoặc guest đang chờ I/O | Kiểm tra vCPU ready, guest scheduler và I/O wait |
| Guest báo thiếu memory dù host còn RAM | VM limit, guest quota, container/process limit | Kiểm tra memory ở từng tầng |
| Disk trong guest latency cao | Virtual controller, backend storage, host queue | Đo latency end-to-end và host storage |
| VM migration thất bại | CPU feature, device state, network/storage compatibility | Kiểm tra compatibility matrix |
| Process VM bị sandbox deny | Policy hoặc capability không được cấp | Xem audit/event của runtime |
| VM khác bị chậm cùng lúc | Host contention/noisy neighbor | Correlate CPU, memory, disk và network |

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Mọi VM đều là máy có guest OS.” | Process VM có thể chỉ cung cấp môi trường thực thi cho một chương trình. |
| “Process VM là tên khác của một ngôn ngữ cụ thể.” | Đây là mô hình runtime tổng quát, có thể thực thi nhiều dạng program representation. |
| “Process VM và system VM làm cùng một việc.” | Một loại ảo hóa execution environment; loại kia ảo hóa toàn bộ máy tính. |
| “System VM chỉ chạy một ứng dụng.” | Guest OS có thể quản lý nhiều process và service. |
| “vCPU là core vật lý được dành riêng.” | vCPU thường được scheduler ánh xạ lên CPU vật lý và có thể chia sẻ. |
| “VM không có overhead vì CPU hỗ trợ virtualization.” | VM exit, memory translation, I/O và scheduling vẫn có chi phí. |
| “Virtualization và emulation là một.” | Virtualization thường cho guest chạy trên kiến trúc được hỗ trợ; emulation mô phỏng kiến trúc/thiết bị khác. |
| “Snapshot luôn là backup.” | Snapshot có thể phụ thuộc storage chain và không bảo đảm application consistency. |
| “VM isolation là tuyệt đối.” | Hypervisor, device model, management plane và shared hardware vẫn thuộc threat model. |
| “Container là system VM nhẹ.” | Container thường dùng chung kernel host; system VM có guest kernel riêng. |
| “Tăng giới hạn runtime luôn tăng tài nguyên thật.” | Các giới hạn ở guest, hypervisor và host vẫn có thể chặn workload. |
| “Binary process VM luôn chạy được trên mọi CPU.” | Process VM có thể phụ thuộc host runtime, ISA, OS và native components. |
| “Guest OS không biết mình đang ảo hóa.” | Guest có thể nhận biết virtual hardware và dùng driver/tối ưu dành cho VM. |

## 22. Cách tư duy về máy ảo tiến trình và máy ảo hệ thống

~~~text
                 PHYSICAL HOST
                       |
              HOST OS / HYPERVISOR
                       |
          +------------+-------------+
          |                          |
      PROCESS VM                 SYSTEM VM
          |                          |
   PROGRAM EXECUTION          VIRTUAL HARDWARE
          |                          |
   RUNTIME SERVICES               GUEST OS
          |                          |
   PROGRAM / MODULES          GUEST PROCESSES
                                     |
                               APPLICATIONS
~~~

Process VM cung cấp một môi trường thực thi cho chương trình và thường dựa vào host OS để lấy tài nguyên. System VM cung cấp một máy tính ảo để guest OS boot và quản lý nhiều process. Hypervisor quản lý virtual CPU, memory và device; process runtime quản lý execution model và dịch vụ ở cấp ứng dụng.

Khi phân tích một VM, hãy xác định **đối tượng nào đang được ảo hóa, guest nào chạy bên trong, lớp nào quản lý CPU/memory/I/O, boundary bảo mật nằm ở đâu, tài nguyên được tính ở những tầng nào và vòng đời VM gắn với chương trình hay guest OS**. Phân biệt đúng hai loại VM giúp chọn kiến trúc triển khai, isolation, resource policy và công cụ chẩn đoán phù hợp trong runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
