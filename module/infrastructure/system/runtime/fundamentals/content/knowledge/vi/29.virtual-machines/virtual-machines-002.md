# Tập lệnh ảo và trạng thái máy cần được duy trì

## 1. Vì sao máy ảo cần có tập lệnh và trạng thái riêng?

Máy ảo (virtual machine, VM) tạo ra một môi trường thực thi được mô tả bằng một tập quy tắc và trạng thái máy. Chương trình hoặc hệ điều hành khách nhìn thấy một máy có CPU, bộ nhớ, thiết bị hay một mô hình thực thi trừu tượng. Phần mềm quản lý VM phải duy trì trạng thái đó để mỗi thao tác quan sát được đúng theo hợp đồng của máy ảo.

Một VM có thể được triển khai theo nhiều cách: diễn giải từng lệnh, dịch lệnh sang mã máy thật, kết hợp interpreter với JIT compiler, hoặc dùng phần cứng hỗ trợ virtualization. Dù cách thực hiện khác nhau, VM vẫn phải bảo đảm rằng trạng thái mà guest quan sát được phù hợp với ngữ nghĩa của tập lệnh ảo.

Bài học thuộc chương **Máy ảo** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Theo phạm vi module, runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Vì vậy, bài xét cả system VM mô phỏng/ảo hóa máy tính và process/application VM cung cấp một máy thực thi trừu tượng.

**Ý chính:** tập lệnh ảo xác định máy có thể làm gì; trạng thái máy xác định máy đang ở đâu và đang giữ dữ liệu nào. Mỗi lệnh, lần chuyển quyền điều khiển, I/O, exception, snapshot hoặc migration đều phải bảo toàn tính nhất quán của trạng thái đó.

## 2. Máy ảo là gì?

**Virtual machine** là một môi trường máy được phần mềm tạo ra và quản lý. Guest sử dụng giao diện máy ảo thay vì phụ thuộc trực tiếp vào toàn bộ chi tiết của máy vật lý.

Hai nhóm lớn thường gặp:

| Nhóm | Máy ảo cung cấp | Ví dụ vai trò |
| --- | --- | --- |
| **System VM** | Một máy tính ảo với CPU, bộ nhớ, thiết bị và firmware/boot environment ở mức nền tảng | Chạy một hệ điều hành khách hoặc hệ thống phần mềm riêng |
| **Process/application VM** | Một mô hình thực thi trừu tượng cho một process hoặc workload | Chạy bytecode, instruction set ảo, module hoặc chương trình được quản lý |

Đây là cách phân loại theo phạm vi môi trường. Các triển khai thực tế có thể kết hợp nhiều lớp VM, container, runtime host và hypervisor.

### Điểm chung

Dù VM mô tả cả máy tính hay chỉ môi trường thực thi của một chương trình, nó vẫn cần:

- Một mô hình lệnh hoặc thao tác được phép.
- Một trạng thái thực thi hiện tại.
- Quy tắc chuyển từ trạng thái này sang trạng thái tiếp theo.
- Cách xử lý lỗi, exception, interrupt hoặc sự kiện bất đồng bộ.
- Cơ chế quản lý tài nguyên và vòng đời.
- Một cách ánh xạ việc thực thi ảo lên tài nguyên host.

## 3. Tập lệnh ảo là gì?

**Virtual instruction set (tập lệnh ảo)** định nghĩa những thao tác mà máy ảo hiểu. Mỗi instruction có một ý nghĩa xác định: nó đọc dữ liệu nào, ghi dữ liệu nào, thay đổi trạng thái ra sao, có thể phát sinh lỗi gì và điều kiện nào làm luồng thực thi chuyển hướng.

Tập lệnh ảo có thể mô tả:

- Phép toán số học và logic.
- Đọc/ghi register hoặc operand stack.
- Truy cập bộ nhớ.
- Nhảy, gọi hàm và trả về.
- Tạo hoặc kiểm tra object/handle.
- Thực hiện I/O hoặc gọi dịch vụ của VM.
- Đồng bộ, atomic operation hoặc chuyển trạng thái task.
- Phát sinh trap, exception hoặc kết thúc thực thi.

Tập lệnh ảo không nhất thiết giống tập lệnh CPU vật lý. Nó có thể dùng register ảo, operand stack, object reference, instruction có kiểu dữ liệu hoặc thao tác cấp cao hơn lệnh máy thật.

## 4. Tập lệnh ảo và tập lệnh vật lý

| Tập lệnh vật lý (ISA) | Tập lệnh ảo |
| --- | --- |
| Được CPU hoặc kiến trúc phần cứng định nghĩa | Được VM/runtime hoặc nền tảng ảo định nghĩa |
| Là hợp đồng giữa mã máy và CPU | Là hợp đồng giữa guest/program và VM |
| Có register, memory addressing, privilege và exception theo kiến trúc | Có thể có register ảo, stack ảo, object, handle hoặc thiết bị ảo |
| CPU thực thi trực tiếp hoặc qua cơ chế phần cứng | VM có thể interpret, translate, JIT hoặc dùng hardware virtualization |
| Gắn với kiến trúc/phiên bản ISA cụ thể | Có thể được thiết kế độc lập hơn với ISA host |

Một virtual ISA có thể được dịch sang nhiều ISA vật lý khác nhau. Đây là một cách tạo tính di động, nhưng chỉ khi semantics, kiểu dữ liệu, memory model và dịch vụ nền tảng được định nghĩa đủ rõ.

## 5. Mô hình register machine và stack machine

Một VM có thể chọn mô hình lệnh khác nhau:

### Register machine

Instruction thao tác trên các register ảo được đặt tên hoặc đánh số:

~~~text
LOAD  r1, [address]
ADD   r2, r1, r3
STORE [result_address], r2
~~~

Máy ảo cần duy trì giá trị của từng register ảo và trạng thái điều khiển liên quan.

### Stack machine

Instruction lấy operand từ một stack ảo và đẩy kết quả trở lại:

~~~text
PUSH  10
PUSH  20
ADD
STORE result
~~~

Sau hai lệnh PUSH, stack có hai giá trị; ADD lấy hai operand, tính tổng và đặt kết quả lên stack theo quy tắc của VM.

### Mô hình lai

Một VM có thể kết hợp register, operand stack, local variable slots và object heap. Cách biểu diễn ảnh hưởng đến kích thước instruction, chi phí dispatch, khả năng tối ưu hóa và cách lưu trạng thái.

## 6. Ngữ nghĩa của một instruction

Một instruction cần được định nghĩa đủ rõ để mọi implementation cho cùng kết quả quan sát được.

Một mô tả instruction thường cần:

- Opcode và định dạng operand.
- Kiểu dữ liệu và kích thước thao tác.
- Trạng thái được đọc.
- Trạng thái được ghi.
- Quy tắc overflow, rounding hoặc conversion nếu có.
- Điều kiện trap/exception.
- Quy tắc cập nhật instruction pointer/program counter.
- Tác động tới memory ordering hoặc synchronization nếu instruction có liên quan.

Ví dụ, instruction ADD có thể được mô tả là đọc hai operand, tính tổng theo kiểu dữ liệu đã quy định, ghi kết quả vào đích và cập nhật PC. Nếu phép toán có thể overflow, VM phải xác định kết quả wrap, trap, set flag hay dùng semantics khác.

Không thể chỉ nhìn tên opcode rồi suy đoán semantics. Các VM khác nhau có thể đặt quy tắc khác nhau cho instruction cùng tên.

## 7. Vòng lặp fetch, decode và execute

Một interpreter đơn giản có thể vận hành theo vòng lặp:

~~~text
while machine_is_runnable:
    instruction = fetch(memory, program_counter)
    decoded = decode(instruction)
    result = execute(decoded, machine_state)
    machine_state = commit(result)
~~~

Các bước khái quát:

1. **Fetch:** lấy instruction tại địa chỉ/chỉ số mà PC chỉ tới.
2. **Decode:** xác định opcode, operand và kiểu dữ liệu.
3. **Execute:** tính toán hoặc yêu cầu một dịch vụ.
4. **Commit/update:** ghi thay đổi vào trạng thái máy theo quy tắc instruction.
5. **Dispatch:** tiếp tục instruction kế tiếp, chuyển sang handler hoặc nhường quyền.

Implementation thực tế có thể gộp, sắp xếp lại hoặc tối ưu các bước này. Nhưng kết quả quan sát được phải tương đương với semantics của virtual ISA.

## 8. Trạng thái máy ảo gồm những gì?

**Machine state** là tập thông tin đủ để xác định máy ảo đang ở trạng thái nào và có thể tiếp tục thực thi đúng từ đó.

Với system VM, trạng thái có thể gồm:

- General-purpose registers.
- Floating-point/vector registers.
- Program counter/instruction pointer.
- Flags và control registers.
- Stack pointer và trạng thái privilege/mode.
- Bản đồ bộ nhớ, page table hoặc cấu hình memory virtualization.
- Pending interrupt/exception và trạng thái CPU.
- Trạng thái thiết bị ảo, timer và I/O đang chờ.

Với process/application VM, trạng thái có thể gồm:

- Virtual PC hoặc vị trí instruction tiếp theo.
- Register ảo hoặc operand stack.
- Call frames và local variables.
- Heap, object references và metadata.
- Exception state và pending events.
- Task/thread state và scheduler metadata.
- I/O request, handle và continuation đang chờ.

Không phải mọi VM lưu tất cả trạng thái trong cùng một cấu trúc. Điều quan trọng là xác định đầy đủ trạng thái có ảnh hưởng tới kết quả thực thi.

## 9. Trạng thái kiến trúc và trạng thái triển khai

Cần phân biệt:

- **Architectural/guest-visible state:** trạng thái mà chương trình hoặc hệ điều hành khách được phép quan sát theo virtual ISA.
- **Implementation/host state:** dữ liệu nội bộ VM dùng để thực hiện nhanh hơn hoặc quản lý host, chẳng hạn cache decode, JIT code cache, host register mapping, scheduler queue và metadata phụ.

Host state có thể được tái tạo hoặc loại bỏ nếu không làm thay đổi kết quả quan sát được. Guest-visible state phải được bảo toàn theo hợp đồng.

Ví dụ, interpreter có thể cache instruction đã decode. Nếu cache bị xóa, VM vẫn có thể decode lại từ virtual memory mà không đổi semantics. Nhưng nếu virtual register bị mất, chương trình guest có thể cho kết quả sai.

## 10. Program counter và vị trí thực thi

**Program counter (PC)** hoặc instruction pointer xác định vị trí instruction mà VM sẽ thực hiện tiếp theo theo quy tắc của nó.

PC thay đổi khi:

- Instruction hoàn tất bình thường.
- Lệnh branch/jump chuyển hướng.
- Call/return thay đổi luồng điều khiển.
- Exception/trap chuyển tới handler.
- Interrupt hoặc event làm VM chuyển sang handler.
- VM dừng, yield hoặc resume.

Một lỗi phổ biến là cập nhật PC sai thời điểm khi instruction phát sinh exception. VM phải xác định PC quan sát được là instruction gây lỗi, instruction tiếp theo hay một vị trí khác theo virtual ISA. Quy tắc này ảnh hưởng tới retry, debugger và exception handler.

## 11. Register, flag và trạng thái điều khiển

Với register-based VM, trạng thái register cần được duy trì chính xác giữa các instruction và khi chuyển task.

Một register có thể chứa:

- Số nguyên, số thực hoặc vector.
- Địa chỉ hoặc reference.
- Giá trị tạm của phép tính.
- Stack pointer, frame pointer hoặc control value.

Flags/control state có thể biểu diễn zero, carry, overflow, interrupt enable, execution mode hoặc trạng thái đặc biệt khác tùy VM.

Nếu VM dùng host register để giữ virtual register, nó phải biết virtual value nào đang nằm trong host register nào. Khi chuyển context, gọi host function hoặc xử lý trap, mapping này cần được lưu/khôi phục hoặc tái dựng đúng.

## 12. Bộ nhớ ảo và không gian địa chỉ

VM thường cung cấp một không gian địa chỉ mà guest sử dụng. Không gian đó có thể được ánh xạ tới bộ nhớ host:

- Guest virtual address.
- Guest physical address trong system VM.
- Host virtual address.
- Host physical memory/page backing.

Các tầng ánh xạ khác nhau theo kiến trúc và implementation. Trong system VM có thể có nhiều lớp translation; process VM có thể ánh xạ object heap hoặc virtual memory region vào address space của process host.

### Điều cần duy trì

- Quyền truy cập và protection.
- Mapping giữa địa chỉ guest và backing memory.
- Page permission và trạng thái dirty/accessed nếu có.
- Quy tắc alignment và kích thước truy cập.
- Tính nhất quán khi page được di chuyển, copy-on-write hoặc snapshot.

Guest không được phép đọc/ghi tùy ý bộ nhớ host ngoài vùng được VM cấp quyền.

## 13. Call stack, frame và trạng thái hàm

VM có thể duy trì stack/frame riêng cho từng thread hoặc task. Một frame có thể chứa:

- Return location.
- Local variables hoặc register slots.
- Operand stack base/top.
- Tham số.
- Exception handler metadata.
- Reference tới frame cha hoặc caller.
- Debug/unwind information.

Khi gọi hàm, VM tạo hoặc thiết lập frame theo semantics của virtual ISA. Khi return, nó khôi phục frame trước và chuyển PC về vị trí đã lưu.

Nếu VM cho phép coroutine, fiber hoặc task suspension, frame có thể tồn tại trong khi task không chiếm một host thread. Runtime phải giữ đủ trạng thái để tiếp tục task sau này.

## 14. Heap, object reference và metadata

Với VM quản lý object, machine state còn liên quan tới heap:

- Vùng nhớ chứa object.
- Object header và metadata.
- Reference giữa các object.
- Trạng thái cấp phát/thu hồi.
- GC roots hoặc reference handles nếu có collector.
- Trạng thái finalization/cleanup tùy mô hình.

Một reference ảo không nhất thiết là raw pointer host. VM có thể dùng handle table, compressed reference, object ID hoặc representation khác để hỗ trợ relocation, isolation và garbage collection.

Nếu collector di chuyển object, các reference đang được giữ trong register, stack hoặc heap phải được cập nhật hoặc ánh xạ theo cơ chế mà VM định nghĩa.

## 15. Trạng thái máy phải được cập nhật nhất quán

Mỗi instruction làm thay đổi một phần machine state. VM phải bảo đảm các thay đổi tuân theo semantics và không để trạng thái ở dạng không hợp lệ mà guest có thể quan sát.

Ví dụ instruction cộng:

~~~text
before:
    PC = 100
    r1 = 12
    r2 = 30
    r3 = 0

execute ADD r3, r1, r2

after:
    PC = next_instruction
    r1 = 12
    r2 = 30
    r3 = 42
~~~

Nếu instruction lỗi trước khi commit, VM cần có quy tắc rõ về phần trạng thái nào đã thay đổi và phần nào chưa. Điều này đặc biệt quan trọng với instruction có nhiều tác động hoặc có thể truy cập bộ nhớ/I/O.

## 16. Atomicity và precise exception

Một VM có thể cần bảo đảm instruction được quan sát như một bước nguyên tử theo mô hình kiến trúc, hoặc xác định chính xác trạng thái khi exception xảy ra.

**Precise exception** thường có nghĩa:

- Các instruction trước instruction lỗi đã có hiệu lực theo thứ tự kiến trúc.
- Instruction gây lỗi được nhận diện chính xác.
- Các instruction sau nó chưa tạo hiệu ứng kiến trúc không được phép quan sát.
- Trạng thái PC/register/memory có thể được khôi phục hoặc xử lý theo contract.

Đây là nền tảng cho debugger, exception handler, restart và virtual CPU emulation chính xác.

Không phải mọi VM đều yêu cầu mọi instruction có cùng mức atomicity. Cần đọc semantics của virtual ISA, nhất là với I/O, atomic operation và instruction có nhiều hiệu ứng.

## 17. Interpreter duy trì trạng thái như thế nào?

Interpreter thường giữ machine state trong các cấu trúc dữ liệu của process host:

- PC được lưu trong biến hoặc trường của VM context.
- Register ảo nằm trong array/structure.
- Operand stack nằm trong vùng nhớ riêng.
- Call frame được quản lý trong frame stack.
- Heap và object metadata do VM/runtime quản lý.

Mỗi lần dispatch, interpreter đọc trạng thái hiện tại, thực hiện instruction và ghi trạng thái tiếp theo.

### Ưu điểm và đánh đổi

- Dễ kiểm soát semantics và quan sát trạng thái.
- Dễ hỗ trợ debugger, tracing và kiểm tra instruction.
- Có thể tốn chi phí decode/dispatch cho mỗi instruction.
- Cần quản lý cẩn thận state khi gọi helper hoặc host API.

Interpreter là một cách thực hiện VM, không phải định nghĩa của VM.

## 18. JIT compiler và ánh xạ trạng thái ảo lên CPU thật

JIT compiler dịch một phần virtual instruction thành mã máy host khi chương trình đang chạy. Để làm được điều đó, JIT có thể:

- Ánh xạ virtual registers vào host registers.
- Giữ một số giá trị trong host register qua nhiều virtual instruction.
- Loại bỏ thao tác không ảnh hưởng kết quả.
- Gộp nhiều virtual instruction thành một chuỗi mã máy.
- Sinh mã kiểm tra điều kiện và chuyển về runtime khi cần.

Tối ưu hóa chỉ hợp lệ nếu kết quả và trạng thái quan sát được vẫn tương đương virtual ISA.

### Virtual state có thể không nằm trong memory mọi lúc

JIT có thể giữ virtual register trong CPU register thật để tăng tốc. Khi cần exception, safepoint, debugger, deoptimization hoặc context switch, nó phải biết cách ghi/khôi phục giá trị virtual state từ vị trí đang được giữ.

## 19. Deoptimization và state reconstruction

JIT có thể tối ưu dựa trên giả định, ví dụ một kiểu dữ liệu thường gặp hoặc một nhánh hiếm khi xảy ra. Nếu giả định không còn đúng, VM có thể phải **deoptimize**: rời mã tối ưu và quay về interpreter hoặc mã ít tối ưu hơn.

Để làm điều đó, runtime cần metadata ánh xạ:

- Host register/stack slot nào chứa virtual value nào.
- Virtual PC tương ứng với vị trí mã máy nào.
- Các frame ảo cần dựng lại.
- Object/reference nào cần materialize.
- Giá trị nào đã bị tối ưu bỏ nhưng cần tái tạo.

Nếu state reconstruction sai, lỗi có thể xuất hiện chỉ khi một nhánh hiếm, exception hoặc GC xảy ra.

## 20. Save và restore trạng thái máy

VM cần lưu/khôi phục trạng thái khi:

- Guest vCPU bị scheduler chuyển ra ngoài.
- Một process VM task yield hoặc chờ I/O.
- VM exit để hypervisor xử lý.
- Debugger tạm dừng VM.
- Snapshot hoặc checkpoint.
- Live migration sang host khác.
- Suspend/resume theo lifecycle của nền tảng.

Một context có thể bao gồm register, PC, flags, stack state, control state, memory mapping và trạng thái thiết bị liên quan. Tập trường cần lưu phụ thuộc loại VM và điểm dừng.

### Save/restore phải có cặp semantics tương thích

Save một tập trạng thái rồi restore thiếu một trường có ảnh hưởng thực thi có thể khiến guest tiếp tục sai. Ví dụ, lưu register nhưng bỏ pending interrupt, timer deadline hoặc I/O completion có thể làm thay đổi hành vi sau resume.

## 21. Context switch giữa các virtual CPU hoặc task

Khi host scheduler chuyển CPU thật từ VM/task này sang VM/task khác, VM state của task cũ cần được bảo toàn và state của task mới được nạp hoặc tái dựng.

~~~text
VM/task A running
       |
       v
save A's required state
       |
       v
scheduler selects B
       |
       v
restore B's required state
       |
       v
VM/task B resumes
~~~

Đối với system VM, mỗi virtual CPU có trạng thái CPU riêng. Đối với process VM, mỗi thread/task có thể có PC, stack/frame và trạng thái riêng.

Không phải mọi chuyển task đều cần lưu toàn bộ heap hoặc toàn bộ VM memory; phần lớn bộ nhớ có thể tiếp tục nằm nguyên trong address space, trong khi chỉ context cần thiết được chuyển.

## 22. Interrupt, exception và trap

Một VM cần mô hình hóa sự kiện làm thay đổi luồng thực thi:

- **Exception:** phát sinh do instruction hoặc điều kiện thực thi, ví dụ chia cho 0 hoặc truy cập bộ nhớ không hợp lệ.
- **Interrupt:** sự kiện bất đồng bộ, ví dụ timer hoặc thiết bị báo cần phục vụ.
- **Trap/hypercall:** cơ chế chuyển điều khiển có chủ đích tới VM monitor, hypervisor hoặc handler.

Khi sự kiện xảy ra, VM có thể phải:

1. Xác định loại và nguồn sự kiện.
2. Lưu trạng thái cần thiết.
3. Cập nhật PC/mode/privilege theo quy tắc.
4. Chuyển tới handler hoặc host monitor.
5. Phục hồi trạng thái và tiếp tục nếu được phép.

Virtual ISA cần xác định sự kiện nào được guest nhìn thấy, sự kiện nào được hypervisor xử lý và sự kiện nào được chuyển thành lỗi ở process VM.

## 23. Thiết bị ảo và trạng thái I/O

System VM thường mô phỏng hoặc ảo hóa thiết bị như disk, network interface, timer, console hoặc interrupt controller. Thiết bị ảo có trạng thái riêng:

- Register hoặc command queue.
- Buffer và descriptor ring.
- Request đang chờ.
- Completion chưa được guest nhận.
- Interrupt pending.
- Cấu hình thiết bị và trạng thái reset.

Nếu VM snapshot CPU/memory nhưng bỏ trạng thái thiết bị, sau restore guest có thể thấy request đã gửi nhưng completion biến mất, hoặc thiết bị lặp lại một thao tác.

### I/O có side effect

Một thao tác gửi packet hoặc ghi storage có thể đã tới thiết bị/remote peer trước khi snapshot. Việc restore trạng thái cũ có thể khiến guest gửi lại thao tác. Cần phối hợp device model, storage semantics và protocol để tránh kết quả không nhất quán.

## 24. Timer và clock trong máy ảo

VM có thể cung cấp clock/timer ảo cho guest. Hypervisor/runtime phải xác định:

- Guest thấy thời gian tiến theo wall clock hay monotonic semantics nào.
- Timer có tính thời gian VM pause/suspend hay không.
- Timer pending được lưu/khôi phục ra sao.
- Virtual clock được hiệu chỉnh khi host migrate hoặc resume thế nào.
- Nhiều vCPU quan sát clock có đủ nhất quán không.

Nếu VM bị pause 30 giây, timer ảo có thể được cấu hình để tính hoặc không tính khoảng pause tùy semantics. Ứng dụng guest cần biết loại clock/timer mà nền tảng cam kết.

## 25. Snapshot và checkpoint

**Snapshot** thường lưu một trạng thái VM tại một thời điểm để có thể quay lại hoặc tạo một bản sao. **Checkpoint** thường nhấn mạnh lưu trạng thái đủ để tiếp tục thực thi sau khi dừng hoặc khôi phục.

Một snapshot nhất quán có thể cần:

- CPU/vCPU state.
- RAM và memory mapping.
- Thiết bị ảo và request đang chờ.
- Timer/interrupt state.
- Storage state hoặc quan hệ với disk snapshot.
- Network/device connection state theo khả năng nền tảng.
- Metadata của VM và cấu hình phần cứng ảo.

### Crash-consistent và application-consistent

- **Crash-consistent snapshot:** tương tự trạng thái khi máy bị dừng đột ngột; hệ điều hành/ứng dụng cần recovery như sau crash.
- **Application-consistent snapshot:** ứng dụng được phối hợp hoặc freeze ở điểm an toàn để dữ liệu liên quan đạt trạng thái nhất quán hơn.

Snapshot RAM và disk ở những thời điểm không tương thích có thể tạo trạng thái mà guest chưa từng quan sát trong một lần chạy bình thường.

## 26. Restore và fork từ snapshot

Restore có thể tiếp tục VM từ checkpoint hoặc tạo VM mới từ snapshot. Hai cách có hệ quả khác nhau:

- **Resume original:** tiếp tục cùng một execution lineage theo contract của nền tảng.
- **Clone/fork:** tạo một hoặc nhiều VM có trạng thái ban đầu giống nhau nhưng sau đó chạy độc lập.

Nếu clone snapshot có chứa identity, key, hostname, machine ID, network address hoặc transaction token, nhiều VM có thể vô tình dùng chung danh tính. Cần quy trình regenerate identity hoặc xử lý clone-aware ở guest.

### Trạng thái ngoài VM memory

Không phải mọi state đều nằm trong snapshot:

- Remote database session.
- Lease trên dịch vụ điều phối.
- Distributed lock.
- Credential hoặc token đã hết hạn.
- Network connection qua NAT/load balancer.
- External side effect đã xảy ra.

Sau restore, các state bên ngoài có thể đã thay đổi. Ứng dụng cần reconnect, renew lease, xác thực lại hoặc reconcile trạng thái nghiệp vụ.

## 27. Live migration

**Live migration** chuyển một VM đang chạy từ host này sang host khác với thời gian gián đoạn được giảm thiểu.

Một quy trình khái quát có thể:

1. Thiết lập host đích và kiểm tra tương thích.
2. Copy phần lớn memory trong khi guest vẫn chạy.
3. Theo dõi và gửi lại các trang bị thay đổi (dirty pages).
4. Tạm dừng guest ở một điểm đồng bộ.
5. Chuyển phần state CPU, memory còn lại và device state.
6. Khôi phục VM ở host đích.
7. Chuyển traffic hoặc quyền sở hữu tài nguyên theo thiết kế.
8. Giải phóng VM ở host nguồn sau khi xác nhận thành công.

Đây là mô hình phổ biến, không phải thuật toán bắt buộc của mọi hypervisor. Có nền tảng dùng post-copy, storage migration hoặc kỹ thuật khác.

## 28. Tương thích host và virtual CPU

Để migration hoặc restore sang host khác, host đích cần hỗ trợ những tính năng CPU/thiết bị mà VM đang sử dụng hoặc có cơ chế mô phỏng tương đương.

Các khác biệt có thể gồm:

- ISA extension và feature bits.
- Register state bổ sung.
- Control register và virtualization feature.
- Memory page size hoặc capability.
- Interrupt controller và timer model.
- Thiết bị ảo và version của device model.

Một VM được cấu hình để thấy một tập CPU feature ổn định có thể dễ migration hơn so với VM phơi toàn bộ đặc điểm riêng của host nguồn. Đổi lại, guest có thể không sử dụng được mọi khả năng phần cứng mới.

## 29. Đồng thời và nhiều virtual CPU

Một system VM có thể có nhiều vCPU. Các vCPU có thể được schedule trên nhiều host CPU và cùng truy cập bộ nhớ guest.

VM phải duy trì:

- Trạng thái register/PC riêng của mỗi vCPU.
- Bộ nhớ dùng chung và memory ordering theo virtual architecture.
- Atomic operation và synchronization.
- Interrupt delivery và affinity nếu có.
- Thứ tự quan sát của I/O và shared device.
- Trạng thái pause/resume nhất quán giữa các vCPU.

Với process VM, nhiều thread/task cũng có thể chia sẻ heap hoặc object. Runtime phải bảo đảm synchronization semantics mà VM công bố.

### Snapshot nhiều vCPU

Nếu chỉ dừng một vCPU trong khi vCPU khác vẫn cập nhật memory hoặc device state, snapshot có thể không đại diện cho một trạng thái nhất quán. Hypervisor thường cần phối hợp pause/barrier hoặc cơ chế tương đương để chụp state.

## 30. Memory ordering và atomic operation

Virtual ISA hoặc memory model có thể quy định thứ tự mà các load/store được quan sát giữa các vCPU/thread. Host CPU có thể có memory model khác; VM implementation phải bảo đảm guest nhìn thấy semantics được công bố.

Ví dụ:

- Guest yêu cầu atomic compare-and-swap.
- Guest dùng memory barrier trước khi publish dữ liệu.
- Hai vCPU cập nhật một cấu trúc dùng chung.

VM có thể dùng hardware atomic instruction, lock, emulation hoặc translation. Nhưng không được làm yếu semantics guest yêu cầu chỉ vì host có cơ chế khác.

## 31. Isolation và ranh giới bảo mật

VM thường được dùng để cô lập guest khỏi host hoặc khỏi VM khác. Tính cô lập phụ thuộc:

- Memory isolation và kiểm soát mapping.
- Privilege boundary và virtualization mode.
- Kiểm soát thiết bị, DMA và IOMMU khi có.
- Hypercall/API được phép.
- Kiểm soát file, network và shared folder.
- Cách xử lý guest input và image không tin cậy.
- Bản vá hypervisor, emulator và device model.

Virtual machine không tự động an toàn chỉ vì nó được gọi là «máy ảo». Lỗi trong hypervisor, emulator hoặc thiết bị ảo có thể làm suy yếu isolation. Cấu hình chia sẻ tài nguyên cũng có thể mở đường truy cập ngoài ý muốn.

## 32. Lưu trạng thái và định dạng tương thích

State snapshot/checkpoint thường cần một định dạng lưu trữ có version:

- VM configuration và virtual hardware version.
- CPU/device state schema.
- Memory metadata.
- Pending event/interrupt/timer.
- Disk snapshot reference.
- Runtime/hypervisor metadata.

Khi format thay đổi, phần mềm restore cần biết cách đọc phiên bản cũ, chuyển đổi state hoặc từ chối nếu không tương thích.

Không nên serialize raw host pointer hoặc địa chỉ phụ thuộc process vào snapshot có thể restore trên host khác. Dùng identifier, offset, handle được quản lý hoặc representation có quy tắc tái lập.

## 33. Debugging và quan sát trạng thái máy ảo

Để điều tra VM bị treo hoặc chạy sai, cần quan sát cả guest-visible state và trạng thái quản lý:

- PC và instruction gần nhất.
- Register/operand stack.
- Call stack/frame và task state.
- Exception/interrupt pending.
- vCPU scheduling và thời gian bị deschedule.
- Memory mapping và page fault.
- Device queue, I/O completion và interrupt.
- Virtual clock/timer và deadline.
- VM exit/hypercall reason.

### Trace instruction và state transition

Trace có thể ghi instruction, PC, register thay đổi và event liên quan. Tuy nhiên, trace đầy đủ có thể tạo overhead lớn và dữ liệu rất nhiều. Nên dùng sampling, ring buffer hoặc trace có chọn lọc.

Với JIT, debugger cần ánh xạ mã máy host về virtual PC và frame tương ứng. Nếu không có metadata, stack trace hoặc breakpoint có thể không khớp với vị trí guest quan sát.

## 34. Hiệu năng và chi phí duy trì trạng thái

VM có thể phát sinh overhead từ:

- Instruction decode và dispatch.
- Translation/JIT compilation.
- Save/restore register và control state.
- VM exit/entry và hypercall.
- Memory address translation.
- Emulation thiết bị và I/O interception.
- Synchronization giữa vCPU.
- Snapshot dirty-page tracking và migration.

Hardware virtualization có thể giảm chi phí cho một số thao tác nhưng không loại bỏ mọi overhead. I/O, page fault, interrupt, nested virtualization hoặc device emulation vẫn có thể tốn đáng kể.

### Tối ưu không được làm sai guest state

VM có thể cache, batch, reorder nội bộ hoặc JIT code nếu vẫn giữ semantics quan sát được. Một tối ưu hợp lệ cần bảo toàn kết quả, exception behavior, memory ordering và trạng thái tại các điểm mà guest/debugger/runtime có thể quan sát.

## 35. Các lỗi thường gặp khi duy trì machine state

| Lỗi | Hậu quả có thể gặp |
| --- | --- |
| PC cập nhật sai khi branch/exception | Lặp instruction, bỏ qua instruction hoặc resume sai vị trí |
| Register ảo không được save/restore | Kết quả tính toán sai sau context switch |
| Stack/frame metadata không nhất quán | Return sai, exception/unwind lỗi |
| Memory mapping bị stale | Đọc/ghi nhầm trang hoặc vi phạm isolation |
| Pending interrupt bị mất | Guest bỏ lỡ sự kiện hoặc timer |
| Device queue không được snapshot | I/O bị mất, lặp hoặc completion sai |
| Virtual clock thay đổi ngoài contract | Timeout và lịch chạy sai |
| JIT state map sai | Deoptimization/GC/debugger khôi phục giá trị sai |
| Snapshot CPU và memory không đồng bộ | Guest phục hồi vào trạng thái không thể xảy ra |
| Restore identity không đổi khi clone | Trùng machine ID, key hoặc network identity |
| Host feature không tương thích | VM không khởi động hoặc thực thi sai sau migration |
| Memory ordering bị làm yếu | Race condition và dữ liệu không nhất quán |

## 36. Ví dụ tổng hợp: một instruction gây page fault

Giả sử virtual CPU thực hiện instruction đọc dữ liệu từ một địa chỉ guest:

~~~text
LOAD r1, [guest_address]
~~~

Quy trình khái quát:

1. VM fetch instruction tại PC.
2. Decode opcode LOAD, register đích và địa chỉ cần đọc.
3. Kiểm tra quyền truy cập và dịch địa chỉ guest.
4. Nếu mapping hợp lệ, đọc dữ liệu và cập nhật r1, sau đó tiến PC.
5. Nếu phát sinh page fault, không commit kết quả LOAD như thể đã thành công.
6. Lưu trạng thái cần thiết và chuyển tới handler theo virtual architecture.
7. Guest OS xử lý fault, có thể tạo mapping hoặc từ chối truy cập.
8. Khi tiếp tục, VM resume theo PC và state semantics đã định nghĩa.

Nếu hypervisor dùng nested translation, fault có thể cần được phân biệt giữa guest page fault và lỗi mapping ở tầng host/hypervisor. Chi tiết phụ thuộc kiến trúc và virtualization mode.

Ví dụ cho thấy VM không chỉ «chạy instruction»; nó còn phải duy trì PC, register, memory translation, privilege và exception state nhất quán.

## 37. Checklist thiết kế và vận hành VM

- [ ] Định nghĩa rõ virtual ISA và semantics của từng instruction.
- [ ] Xác định guest-visible state và implementation-only state.
- [ ] Bảo toàn PC, register, flags, stack và control state.
- [ ] Quy định chính xác hành vi exception, trap và interrupt.
- [ ] Duy trì memory mapping, permission và isolation.
- [ ] Quản lý object/reference/GC state nếu VM có heap được quản lý.
- [ ] Save/restore đầy đủ context khi yield, switch hoặc pause.
- [ ] Phối hợp CPU, memory, timer và device state khi snapshot.
- [ ] Định nghĩa virtual clock và suspend/resume behavior.
- [ ] Giữ memory ordering và atomic semantics.
- [ ] Kiểm tra CPU/device compatibility khi restore hoặc migrate.
- [ ] Version hóa snapshot/state format và có chiến lược chuyển đổi.
- [ ] Bảo vệ hypervisor, emulator, device model và VM boundary.
- [ ] Có trace/debug metadata để quan sát virtual PC và state.
- [ ] Kiểm thử exception, page fault, I/O pending, pause/resume và migration.

## 38. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Máy ảo chỉ là một process bình thường.» | System VM mô hình hóa máy với CPU, memory và thiết bị; process VM có thể cung cấp một execution model riêng. |
| «Virtual instruction set luôn là bytecode của một language.» | Virtual ISA cũng có thể mô tả CPU/máy tính ảo ở mức hệ thống. |
| «VM chỉ cần lưu register là đủ.» | Còn PC, memory mapping, control state, interrupt, timer, device và I/O state. |
| «Host register chính là virtual register.» | Host register chỉ là tài nguyên triển khai; VM phải duy trì mapping tới guest-visible state. |
| «Interpreter là cách duy nhất thực thi VM.» | VM có thể interpret, JIT, translate, emulate hoặc dùng hardware virtualization. |
| «JIT có thể tối ưu tùy ý vì guest không thấy mã máy.» | JIT phải giữ kết quả, exception, memory ordering và state semantics của virtual ISA. |
| «Snapshot RAM là snapshot đầy đủ của VM.» | Cần xét CPU, device, timer, storage và I/O đang chờ. |
| «Restore snapshot luôn tiếp tục cùng một thế giới bên ngoài.» | Remote session, lease, token, network và side effect có thể đã thay đổi. |
| «Live migration chỉ cần copy RAM.» | Còn CPU state, dirty pages, device state, timer và tài nguyên ngoài VM. |
| «Mọi host có cùng CPU architecture đều migration được.» | CPU feature, device model, control state và hypervisor compatibility vẫn có thể khác. |
| «Virtual clock luôn giống wall clock của host.» | VM có clock/timer semantics riêng và có thể xử lý pause/suspend khác host. |
| «VM tự động bảo đảm isolation tuyệt đối.» | Isolation phụ thuộc hypervisor, device model, mapping, cấu hình và bản vá. |

## 39. Tự kiểm tra

**Câu 1.** Tập lệnh ảo khác tập lệnh CPU vật lý ở điểm nào?

**Câu 2.** System VM và process/application VM khác nhau về phạm vi máy mà chúng cung cấp thế nào?

**Câu 3.** Vì sao PC là một phần quan trọng của machine state?

**Câu 4.** Guest-visible state khác implementation/host state ở điểm nào?

**Câu 5.** Vì sao interpreter và JIT phải tạo ra kết quả tương đương với virtual ISA?

**Câu 6.** Khi JIT deoptimize, VM cần metadata gì để tái dựng state?

**Câu 7.** Vì sao snapshot cần phối hợp CPU, memory và device state?

**Câu 8.** Một timer có thể hết hạn khác nhau sau khi VM pause tùy semantics nào?

**Câu 9.** Vì sao restore hoặc clone snapshot có thể gây trùng identity hoặc side effect?

**Câu 10.** Vì sao cùng kiến trúc CPU không bảo đảm mọi host đều tương thích live migration?

### Gợi ý đáp án

1. ISA vật lý là hợp đồng mã máy với CPU; virtual ISA là hợp đồng giữa guest/program và VM, có thể trừu tượng hơn và được interpret/translate/JIT.
2. System VM cung cấp máy tính ảo gồm CPU, memory và thiết bị; process VM cung cấp môi trường thực thi trừu tượng cho một process/workload.
3. PC xác định instruction tiếp theo; nếu lưu/khôi phục sai, VM có thể bỏ lệnh, lặp lệnh hoặc resume sai sau exception/context switch.
4. Guest-visible state là phần guest có thể quan sát theo hợp đồng; host state là chi tiết nội bộ có thể tái tạo nếu không đổi semantics.
5. Vì guest dựa vào semantics của virtual ISA, không phải cách implementation; interpreter/JIT phải cho kết quả và hành vi quan sát được tương đương.
6. Mapping host register/stack slot sang virtual value, virtual PC, frame, object cần materialize và các giá trị đã tối ưu bỏ.
7. Vì CPU có thể đang chờ I/O, device có completion pending và memory chứa trạng thái liên quan; chụp lệch thời điểm có thể tạo trạng thái không nhất quán.
8. Timer có thể dùng clock tính cả thời gian suspend/pause hoặc clock không tính khoảng đó; contract của virtual clock quyết định.
9. Trạng thái bên ngoài như machine ID, key, lease, connection và transaction có thể không được snapshot hoặc đã thay đổi; clone có thể lặp identity/operation.
10. Host có thể khác CPU feature, control state, device model, timer và hypervisor version; guest-visible virtual CPU compatibility cần được kiểm tra.

## 40. Ghi nhớ

Khi phân tích một máy ảo, hãy hỏi:

1. **Máy ảo cung cấp mô hình nào?** Máy tính ảo ở cấp hệ thống hay execution model cho process?
2. **Tập lệnh quy định gì?** Operand, kiểu dữ liệu, side effect, PC update và exception semantics đã rõ chưa?
3. **Trạng thái nào phải được giữ?** PC, register, stack, memory, control, timer, interrupt, device và I/O?
4. **Host thực thi virtual instruction ra sao?** Interpreter, JIT, emulation hay hardware virtualization?
5. **Điểm dừng/tiếp tục có nhất quán không?** Save/restore, context switch, snapshot và migration có giữ đủ state không?
6. **Guest có quan sát được gì?** Memory ordering, clock, device completion, exception và isolation có đúng contract không?

Tập lệnh ảo xác định những thao tác máy có thể thực hiện; machine state xác định vị trí thực thi, register, stack, memory, control state và các sự kiện đang chờ. VM có thể dùng interpreter, JIT, emulation hoặc hardware virtualization, nhưng mọi cách thực hiện phải giữ semantics mà guest quan sát. Khi chuyển context, xử lý exception/I/O, snapshot, restore hoặc live migration, CPU state phải được phối hợp với memory, timer và device state để tránh mất, lặp hoặc làm sai thao tác.

Đối với **runtime của chương trình và phần mềm nói chung**, hiểu virtual ISA và machine state giúp giải thích cách VM thực thi chương trình, tối ưu hóa mà không đổi semantics, khôi phục đúng sau gián đoạn và duy trì tính nhất quán giữa guest với tài nguyên host.
