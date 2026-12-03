# Nạp, kiểm tra và thực thi mã trong môi trường có quản lý

Một chương trình có thể được thực thi trực tiếp từ mã máy dành cho bộ xử lý, hoặc thông qua một môi trường thực thi có quản lý. Trong mô hình thứ hai, chương trình thường được chuyển thành một dạng mã trung gian hoặc bytecode. Một thành phần gọi là **máy ảo thực thi** (managed execution virtual machine) nạp mã, kiểm tra cấu trúc và các quy tắc hợp lệ, liên kết những thành phần cần thiết, khởi tạo trạng thái runtime rồi thực thi lệnh bằng interpreter, JIT compiler hoặc mã đã biên dịch trước.

Quy trình này tạo ra một lớp trừu tượng giữa chương trình và phần cứng. Cùng một định dạng mã trung gian có thể chạy trên nhiều nền tảng nếu mỗi nền tảng có VM tương thích và cung cấp các dịch vụ runtime cần thiết. Đổi lại, chương trình phải tuân theo định dạng mã, quy tắc kiểm tra, ABI nội bộ và giới hạn mà môi trường thực thi quy định.

Trong module **RUNTIME_FUNDAMENTALS**, bài này nói về runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Cần phân biệt managed execution VM với system virtual machine: loại thứ nhất thực thi mã hoặc module bên trong một process/runtime; loại thứ hai ảo hóa máy tính để chạy một hệ điều hành khách. Cả hai đều dùng khái niệm máy ảo nhưng có mục tiêu, ranh giới và cơ chế quản lý khác nhau.

## 1. Máy ảo trong runtime là gì?

### 1.1. Môi trường thực thi trừu tượng

**Virtual machine (VM)** là một môi trường mô phỏng hoặc cung cấp một giao diện thực thi trừu tượng. Trong ngữ cảnh bài này, managed execution VM định nghĩa một tập lệnh, mô hình dữ liệu và quy tắc vận hành mà chương trình có thể sử dụng mà không cần trực tiếp phụ thuộc vào mọi chi tiết của CPU vật lý.

Một VM có thể cung cấp:

- Một tập lệnh trung gian hoặc instruction set ảo.
- Mô hình stack, register ảo hoặc frame để thực thi.
- Quy tắc gọi hàm và chuyển điều khiển.
- Mô hình kiểu dữ liệu và kiểm tra hợp lệ.
- Quản lý bộ nhớ và object lifetime.
- Cơ chế exception, thread và synchronization.
- Cầu nối đến thư viện native hoặc dịch vụ của host.
- Bộ nạp module, linker và cơ chế quản lý phiên bản.

VM không nhất thiết là một process riêng. Nó thường là một thành phần runtime chạy bên trong process ứng dụng, dù một số kiến trúc có thể dùng process riêng để cô lập hoặc quản lý nhiều VM.

### 1.2. Managed execution VM và system VM

| Loại máy ảo | Đơn vị được thực thi | Ranh giới chính | Ví dụ mục đích |
|---|---|---|---|
| Managed execution VM | Bytecode, module hoặc mã trung gian | Runtime và chương trình | Kiểm tra, quản lý bộ nhớ, thực thi mã portable |
| System VM | Một máy tính ảo với CPU, bộ nhớ và thiết bị ảo | Hypervisor và hệ điều hành khách | Chạy một OS hoặc workload riêng |
| Process/container isolation | Process hoặc nhóm process trong namespace/cgroup/sandbox | Kernel và cơ chế cô lập hệ điều hành | Giới hạn tài nguyên và quyền của process |

Managed execution VM có thể quản lý instruction và object ở mức runtime. System VM mô phỏng hoặc ảo hóa phần cứng để hệ điều hành khách có thể chạy như trên một máy tính riêng. Container thường chia sẻ kernel host và không phải system VM theo nghĩa hypervisor.

### 1.3. VM không đồng nghĩa với interpreter

VM là môi trường và mô hình thực thi. Interpreter chỉ là một cách thực thi instruction của VM. Một VM có thể:

- Diễn giải từng instruction.
- Biên dịch một số đoạn sang mã máy bằng JIT.
- Dùng mã máy đã biên dịch trước (AOT).
- Kết hợp nhiều chiến lược tùy thời điểm hoặc loại module.

Do đó, không nên định nghĩa VM chỉ là một chương trình đọc bytecode rồi chạy từng lệnh.

### 1.4. Vì sao dùng VM?

Một môi trường thực thi có quản lý có thể đem lại:

- Tính portable giữa các nền tảng có VM tương thích.
- Kiểm tra bytecode trước khi chạy.
- Quản lý memory và object lifetime tập trung.
- Cơ chế nạp module và liên kết có kiểm soát.
- Khả năng tối ưu hóa khi runtime quan sát được hành vi thực tế.
- Cầu nối được chuẩn hóa đến hệ điều hành hoặc native code.
- Một số ranh giới bảo vệ và giới hạn tài nguyên.

Các lợi ích này không tự động xuất hiện chỉ vì có VM. Chúng phụ thuộc vào thiết kế runtime, verifier, API host, chính sách bảo mật và cách triển khai.

## 2. Artifact được VM nạp

### 2.1. Từ mã nguồn đến mã trung gian

Một pipeline phổ biến:

~~~text
Source hoặc input cấp cao
          │
          ▼
Compiler / translator
          │
          ▼
Intermediate representation
          │
          ▼
Bytecode hoặc module artifact
          │
          ▼
VM loader
~~~

Artifact có thể chứa instruction, metadata, bảng symbol, mô tả kiểu, thông tin dependency, debug information và dữ liệu cần cho runtime.

Không phải mọi VM đều dùng bytecode. Một số môi trường nạp module đã biên dịch thành native code nhưng vẫn quản lý lifecycle, memory hoặc execution context bằng runtime riêng. Điểm chung là runtime có hợp đồng nạp và quản lý thành phần thực thi.

### 2.2. Bytecode là gì?

**Bytecode** là một dạng mã máy trừu tượng được thiết kế cho VM thay vì một CPU vật lý cụ thể. Instruction có thể mô tả:

- Nạp và lưu giá trị.
- Thực hiện phép toán.
- So sánh và rẽ nhánh.
- Gọi hàm hoặc method.
- Tạo object.
- Truy cập field hoặc phần tử.
- Ném hoặc bắt exception.
- Trả kết quả hoặc kết thúc frame.

Bytecode có thể được mã hóa thành byte sequence, nhưng ý nghĩa của từng opcode được định nghĩa bởi instruction set của VM.

### 2.3. Module và metadata

Artifact thường chứa nhiều hơn instruction:

| Thành phần | Mục đích |
|---|---|
| Header/magic | Nhận diện định dạng artifact |
| Format version | Cho biết phiên bản định dạng |
| Instruction/code section | Chứa mã thực thi |
| Constant pool/data section | Chứa hằng số và dữ liệu tham chiếu |
| Type metadata | Mô tả kiểu, field và method |
| Symbol/reference table | Định danh thành phần được tham chiếu |
| Dependency metadata | Khai báo module hoặc thư viện cần thiết |
| Entry point | Điểm bắt đầu thực thi nếu có |
| Verification metadata | Hỗ trợ kiểm tra mã nếu định dạng có |
| Debug/source metadata | Hỗ trợ chẩn đoán và ánh xạ về mã nguồn |

VM cần biết phần nào là dữ liệu, phần nào là instruction và cách diễn giải từng vùng. Không nên giả định mọi byte trong artifact đều là mã có thể thực thi.

### 2.4. Định dạng và version

Loader cần kiểm tra định dạng có được hỗ trợ không. Các yếu tố liên quan:

- Magic number hoặc format identifier.
- Byte order và encoding.
- Format version.
- Instruction set version.
- Feature flags.
- Target runtime hoặc platform profile.
- Metadata bắt buộc và phần mở rộng.

Một artifact có thể được tạo bởi compiler mới nhưng không chạy trên VM cũ nếu nó dùng opcode hoặc metadata chưa được VM hỗ trợ.

### 2.5. Artifact không đáng tin cậy

Nếu artifact đến từ nguồn bên ngoài, loader phải coi nội dung là input không đáng tin cho đến khi kiểm tra xong. Header, length, offset, count và index đều cần được xác minh để tránh:

- Đọc vượt biên.
- Cấp phát bộ nhớ quá lớn.
- Truy cập section không tồn tại.
- Vòng lặp parser vô hạn.
- Reference đến vùng dữ liệu sai.
- Kích hoạt bug trong verifier hoặc loader.

Kiểm tra bytecode không thể bù cho một parser có lỗi memory safety hoặc xử lý kích thước không an toàn.

## 3. Kiến trúc tổng quát của managed VM

### 3.1. Các thành phần chính

Một VM có thể gồm:

~~~text
             Application / Host
                     │
                     ▼
               VM Runtime API
                     │
       ┌─────────────┼─────────────┐
       ▼             ▼             ▼
     Loader       Runtime       Host Bridge
       │          Services          │
       ▼             │              ▼
   Verifier          │        OS / Native APIs
       │             │
       ▼             ▼
    Linker       Memory / Thread /
       │         Exception / I/O
       ▼
  Execution Engine
   ├── Interpreter
   ├── JIT compiler
   └── AOT code
~~~

Đây là sơ đồ khái niệm. Một implementation có thể gộp loader và linker, hoặc dùng compiler service riêng.

### 3.2. Loader

Loader đọc artifact, kiểm tra định dạng, tạo biểu diễn nội bộ và chuẩn bị module để kiểm tra hoặc liên kết.

### 3.3. Verifier

Verifier kiểm tra các quy tắc mà VM có thể xác minh tĩnh hoặc bán tĩnh: cấu trúc instruction, kiểu dữ liệu, control flow, giới hạn tham chiếu và những invariant của execution model.

### 3.4. Linker/resolver

Linker hoặc resolver tìm thành phần mà module tham chiếu, kiểm tra tương thích và kết nối reference với implementation hoặc runtime handle tương ứng.

### 3.5. Execution engine

Execution engine thực thi instruction. Nó có thể dùng interpreter, JIT hoặc mã AOT và có thể chuyển chiến lược trong vòng đời module.

### 3.6. Runtime services

VM thường cung cấp dịch vụ dùng trong khi chạy: memory management, exception, thread, synchronization, type metadata, I/O bridge, timer hoặc profiling.

### 3.7. Host bridge

Host bridge cho phép mã trong VM yêu cầu dịch vụ của môi trường bên ngoài. Nó có thể là native interface, system API, capability handle hoặc IPC. Đây là ranh giới quan trọng về ABI, ownership và security.

## 4. Pipeline nạp, kiểm tra và thực thi

### 4.1. Thứ tự khái niệm

~~~text
Artifact được tìm thấy
        │
        ▼
1. Parse format và metadata
        │
        ▼
2. Validate cấu trúc và giới hạn
        │
        ▼
3. Verify instruction và control flow
        │
        ▼
4. Resolve dependency / link symbol
        │
        ▼
5. Initialize module và runtime state
        │
        ▼
6. Execute entry point hoặc method
        │
        ▼
7. Monitor, optimize và cleanup
~~~

Thứ tự thực tế có thể khác. Một VM có thể resolve một số dependency trước hoặc sau verification; có thể lazy-load module; hoặc thực hiện một phần verification khi code được gọi lần đầu. Điều quan trọng là biết chính xác contract của runtime và không coi mọi implementation đều có cùng pipeline.

### 4.2. Parse trước khi tin dữ liệu

Parser cần kiểm tra cấu trúc file, length, offset, index và version. Nếu một trường chỉ ra vùng dữ liệu nằm ngoài artifact, loader phải từ chối thay vì tiếp tục đọc tùy tiện.

### 4.3. Verification trước khi thực thi

Verifier xác định instruction có phù hợp với execution model không. Nếu artifact không qua kiểm tra bắt buộc, VM không nên chuyển nó sang trạng thái sẵn sàng thực thi.

### 4.4. Linking trước khi dùng reference

Một module có thể tham chiếu đến type, function hoặc resource nằm trong module khác. Những reference cần thiết phải được resolve hoặc có cơ chế lazy resolution được xác định rõ.

### 4.5. Initialization trước khi báo READY

Module có thể cần chạy initialization hook, tạo runtime object hoặc đăng ký service. Loader thành công không đồng nghĩa module đã sẵn sàng phục vụ. Runtime cần phân biệt loaded, verified, linked, initialized và ready.

### 4.6. Execution và cleanup

Khi thực thi, VM theo dõi frame, memory, exception và runtime service. Khi module unload hoặc VM shutdown, runtime phải xử lý task, callback, object và reference còn tồn tại theo lifetime contract.

## 5. Parsing và validation artifact

### 5.1. Kiểm tra header

Loader thường bắt đầu bằng việc xác nhận:

- Artifact có đúng định dạng không?
- Magic/version có được hỗ trợ không?
- Target architecture hoặc VM profile có phù hợp không?
- Các section bắt buộc có hiện diện không?
- Metadata có nằm trong giới hạn cho phép không?

### 5.2. Kiểm tra section và offset

Mỗi section cần có offset, length và alignment hợp lệ. Các phép tính offset + length phải được kiểm tra overflow trước khi truy cập.

### 5.3. Kiểm tra bảng tham chiếu

Index trong constant pool, symbol table hoặc type table phải nằm trong phạm vi hợp lệ. Reference không được trỏ đến entry thiếu hoặc sai loại.

### 5.4. Kiểm tra instruction boundary

Instruction có thể có độ dài cố định hoặc biến đổi. Parser cần biết ranh giới instruction hợp lệ để branch target không nhảy vào giữa operand hoặc vùng dữ liệu.

### 5.5. Giới hạn tài nguyên

Artifact có thể khai báo số lượng type, method, constant hoặc section rất lớn. Loader nên áp dụng giới hạn về:

- Kích thước artifact.
- Số section.
- Số instruction.
- Độ sâu lồng nhau.
- Số dependency.
- Bộ nhớ cần cấp phát.
- Thời gian parse và verify.

Giới hạn này giúp giảm nguy cơ denial of service từ artifact được tạo có chủ đích để tiêu thụ tài nguyên.

## 6. Bytecode verification

### 6.1. Mục tiêu của verifier

Verifier kiểm tra mã trung gian có tuân theo những quy tắc mà VM yêu cầu trước khi hoặc trong khi thực thi. Các kiểm tra có thể bao gồm:

- Opcode có hợp lệ không?
- Operand có đúng dạng không?
- Stack hoặc register state có nhất quán không?
- Control-flow target có hợp lệ không?
- Kiểu dữ liệu có phù hợp với thao tác không?
- Reference có trỏ đến type/member hợp lệ không?
- Quyền truy cập có được phép không?
- Các điểm merge của control flow có trạng thái tương thích không?

Verifier giảm số lỗi có thể xảy ra do bytecode sai cấu trúc hoặc vi phạm execution model.

### 6.2. Structural verification

Kiểm tra cấu trúc xác nhận:

- Instruction không bị cắt cụt.
- Operand có đủ byte.
- Branch target nằm tại instruction boundary.
- Index và constant reference hợp lệ.
- Method body và metadata có cấu trúc hợp lệ.

### 6.3. Type verification

Với VM có type system, verifier có thể theo dõi kiểu của giá trị qua các instruction. Ví dụ, một phép cộng số nguyên không được nhận một reference tùy ý nếu instruction set yêu cầu integer.

Type verification có thể phát hiện một số lỗi trước khi thực thi, nhưng không chứng minh logic nghiệp vụ đúng.

### 6.4. Stack-state verification

Với stack-based VM, verifier có thể theo dõi số phần tử và kiểu phần tử trên operand stack tại từng điểm control flow.

~~~text
Block A:
  push integer
  push integer
  add
  branch Block C

Block B:
  push reference
  branch Block C

Block C:
  merge state
~~~

Nếu hai đường đi đến Block C với stack height hoặc type state không tương thích theo contract, verifier có thể từ chối module.

### 6.5. Control-flow verification

Verifier có thể kiểm tra:

- Branch target có hợp lệ không?
- Có đường đi rơi khỏi method body không?
- Return instruction có phù hợp method signature không?
- Exception handler range có hợp lệ không?
- Control flow có tuân thủ quy tắc của VM không?

### 6.6. Access verification

Một số VM kiểm tra quyền truy cập đến type, method, field hoặc capability. Điều này giúp bảo đảm module không gọi một thành phần mà contract không cho phép.

Access check cần được kết hợp với kiểm tra runtime nếu trạng thái hoặc quyền có thể thay đổi sau khi verification.

### 6.7. Verification không chứng minh chương trình đúng

Một module qua verifier vẫn có thể:

- Tính sai kết quả nghiệp vụ.
- Vòng lặp vô hạn.
- Tiêu thụ quá nhiều CPU hoặc memory.
- Gọi dịch vụ ngoài với dữ liệu không phù hợp.
- Deadlock.
- Gây lỗi logic hoặc dữ liệu sai.

Verifier kiểm tra một tập quy tắc cụ thể, không phải chứng minh toàn bộ chương trình an toàn hoặc hữu ích.

### 6.8. Verify tĩnh và kiểm tra động

Một số điều có thể kiểm tra trước khi chạy; một số chỉ biết khi có giá trị thực tế, trạng thái host hoặc quyền hiện tại. Runtime có thể cần dynamic check như:

- Bounds check.
- Null/reference check.
- Permission/capability check.
- Array/type check.
- Resource quota check.
- Guard cho giả định JIT.

Verification và runtime check bổ sung cho nhau.

## 7. Linking và resolution

### 7.1. Reference trong module

Bytecode thường không chứa địa chỉ máy cố định cho mọi hàm hoặc type. Nó có thể chứa symbolic reference đến tên, index hoặc ID của thành phần.

Linker/resolver chuyển reference đó thành liên kết đến implementation hoặc runtime object phù hợp.

### 7.2. Các bước resolution

~~~text
Symbolic reference
       │
       ▼
Tìm module/type/member
       │
       ▼
Kiểm tra version và visibility
       │
       ▼
Kiểm tra ABI/contract
       │
       ▼
Tạo resolved reference hoặc handle
~~~

### 7.3. Eager và lazy resolution

- **Eager resolution:** resolve các reference cần thiết trong lúc load/link. Lỗi được phát hiện sớm hơn nhưng startup có thể lâu hơn.
- **Lazy resolution:** chỉ resolve khi reference được sử dụng. Startup có thể nhanh hơn, nhưng lỗi thiếu dependency xuất hiện muộn ở đường chạy tính năng.

Một runtime có thể kết hợp cả hai, ví dụ eager resolution cho dependency bắt buộc và lazy resolution cho plugin tùy chọn.

### 7.4. Version và compatibility

Resolver cần xác định module được tìm thấy có tương thích với caller không:

- Format version.
- VM instruction version.
- Public API version.
- ABI hoặc calling convention của native bridge.
- Type layout và runtime metadata.
- Platform/capability requirement.

Chỉ cùng tên module không bảo đảm tương thích.

### 7.5. Dependency cycle

Module A có thể tham chiếu B và B tham chiếu A. Một số VM cho phép giải quyết symbolic reference trước khi initialization hoàn tất; một số yêu cầu thứ tự hoặc cơ chế lazy resolution.

Cycle đặc biệt nguy hiểm khi initialization của A gọi B, còn initialization của B lại gọi A khi A chưa sẵn sàng. Runtime cần quy tắc rõ về trạng thái partially initialized.

### 7.6. Link thành công không đồng nghĩa initialization thành công

Symbol có thể được resolve đúng nhưng initializer vẫn thất bại do thiếu config, resource hoặc service. Cần tách trạng thái linked và initialized để tránh dùng module chưa sẵn sàng.

## 8. Module initialization và lifecycle

### 8.1. Các trạng thái module

Một module có thể đi qua các trạng thái:

~~~text
DISCOVERED
    │
    ▼
LOADED
    │
    ▼
VERIFIED
    │
    ▼
LINKED
    │
    ▼
INITIALIZING
    │
    ▼
READY
    │
    ▼
UNLOADING
    │
    ▼
UNLOADED
~~~

Đây là state model minh họa. Một VM có thể gộp hoặc tách trạng thái, hoặc cho phép lazy verification/linking theo từng method.

### 8.2. Initialization order

Nếu module A cần B trong lúc khởi tạo, B phải đạt trạng thái phù hợp trước khi A sử dụng. Thứ tự có thể được xác định từ dependency graph, metadata hoặc quy tắc loader.

### 8.3. Partial initialization

Nếu initialization thất bại giữa chừng, một phần resource có thể đã được tạo. Runtime cần:

- Ghi nhận module chưa READY.
- Không cho caller sử dụng module như thể đã khởi tạo xong.
- Chạy cleanup cho phần đã tạo nếu contract yêu cầu.
- Giữ lỗi gốc và thông tin cleanup failure.
- Xử lý dependency khác đã được khởi tạo.

### 8.4. Initialization side effect

Initializer có thể mở file, đăng ký callback, tạo thread hoặc kết nối service. Những side effect này có thể xảy ra trước khi module READY. Vì vậy initialization nên có khả năng rollback/cleanup hoặc được thiết kế để retry an toàn.

### 8.5. Unloading

Không nên unload module khi:

- Thread đang thực thi code của module.
- Callback của module còn pending.
- Object do module tạo vẫn được sử dụng.
- Function pointer còn được giữ ở module khác.
- TLS hoặc cleanup hook còn cần chạy.

Unload cần ngừng công việc mới, drain reference/task, cleanup và chỉ sau đó giải phóng code/data.

## 9. Execution model của VM

### 9.1. Instruction set ảo

VM định nghĩa các instruction và ý nghĩa của chúng. Instruction có thể biểu diễn phép toán, truy cập dữ liệu, điều khiển luồng, gọi hàm hoặc tương tác với runtime.

Instruction set ảo không nhất thiết giống ISA của CPU. Một instruction VM có thể được diễn giải bằng nhiều instruction máy hoặc được JIT biên dịch thành một đoạn mã native.

### 9.2. Stack-based VM

Trong stack-based VM, instruction thường lấy operand từ stack và đẩy kết quả trở lại:

~~~text
push 7
push 5
add
return

Operand stack:
  [7]       push 7
  [7, 5]    push 5
  [12]      add
~~~

Ưu điểm:

- Instruction có thể ngắn và ít phải chỉ rõ register.
- Bytecode tương đối độc lập với số register CPU.
- Stack state có thể được verifier theo dõi.

Nhược điểm có thể gồm nhiều thao tác push/pop và áp lực lên interpreter nếu implementation không tối ưu.

### 9.3. Register-based VM

Trong register-based VM, instruction tham chiếu các register ảo:

~~~text
r0 = 7
r1 = 5
r2 = add r0, r1
return r2
~~~

Register ảo không nhất thiết ánh xạ một-một sang register vật lý. Interpreter có thể lưu chúng trong frame; JIT có thể phân bổ chúng vào CPU registers.

### 9.4. Frame và function call

Khi gọi một function, VM có thể tạo execution frame chứa:

- Local variable hoặc register ảo.
- Operand stack nếu dùng stack model.
- Tham số.
- Return location.
- Metadata phục vụ exception và debug.
- Reference đến module/type hiện tại.

Khi function trả về, frame được thu hồi theo quy tắc VM. Recursive call có thể tạo nhiều frame; runtime cần giới hạn hoặc xử lý stack overflow.

### 9.5. Control flow

VM hỗ trợ branch, conditional branch, call, return và exception transfer. Verifier có thể kiểm tra các target, nhưng execution engine vẫn cần duy trì trạng thái runtime chính xác.

### 9.6. VM instruction và native instruction

Một VM instruction là đơn vị của bytecode; native instruction là lệnh CPU. Một VM instruction có thể tương ứng:

- Nhiều native instruction.
- Một native instruction.
- Một lời gọi runtime helper.
- Một nhánh interpreter dispatch.
- Một đoạn mã JIT được tối ưu hóa.

Không nên suy ra chi phí của VM instruction chỉ từ số lượng opcode trong bytecode.

## 10. Interpreter

### 10.1. Interpreter thực thi instruction

Interpreter đọc instruction tiếp theo, giải mã opcode, lấy operand, thực hiện semantics và cập nhật program counter hoặc frame state.

~~~text
while execution_not_finished:
    instruction = fetch(program_counter)
    opcode, operands = decode(instruction)
    execute(opcode, operands, vm_state)
    update(program_counter)
~~~

Đây là pseudocode khái niệm. Interpreter thực tế có thể dùng dispatch table, threaded dispatch, decoded instruction cache hoặc cơ chế khác.

### 10.2. Ưu điểm

- Có thể khởi động nhanh mà không cần biên dịch native code trước.
- Dễ kiểm soát semantics của instruction.
- Có thể hỗ trợ nhiều kiến trúc CPU bằng cùng bytecode.
- Có thể cung cấp instrumentation và debug ở mức instruction.

### 10.3. Hạn chế

- Mỗi instruction cần fetch/decode/dispatch.
- Chi phí interpreter có thể lớn với workload nhiều instruction nhỏ.
- Tối ưu hóa toàn cục khó hơn nếu chỉ thực thi từng instruction.
- Performance phụ thuộc chất lượng interpreter và runtime services.

### 10.4. Interpreter không nhất thiết chậm trong mọi trường hợp

Workload ngắn, startup-sensitive hoặc chủ yếu chờ I/O có thể không hưởng lợi từ JIT. Một interpreter được tối ưu tốt có thể phù hợp hơn việc trả chi phí compile và warm-up.

## 11. Just-in-time compilation (JIT)

### 11.1. JIT là gì?

**Just-in-time compilation** biên dịch mã trung gian sang native code trong lúc chương trình chạy. VM có thể chọn biên dịch method, function hoặc hot region sau khi quan sát tần suất thực thi.

~~~text
Bytecode
   │
   ├── cold code ──► Interpreter
   │
   └── hot code ───► JIT compiler
                         │
                         ▼
                     Native code
                         │
                         ▼
                     CPU executes
~~~

### 11.2. Hotness detection

VM có thể thu thập:

- Số lần gọi function.
- Số vòng lặp.
- Branch frequency.
- Kiểu dữ liệu thường gặp.
- Call target thường xuất hiện.

Khi một vùng mã đủ nóng, runtime có thể đưa nó vào JIT compilation.

### 11.3. Optimization

JIT có thể áp dụng:

- Inline function call.
- Constant folding.
- Dead code elimination.
- Loop optimization.
- Register allocation.
- Common subexpression elimination.
- Devirtualization khi có đủ bằng chứng.

Tối ưu hóa dựa trên giả định cần có guard hoặc cơ chế invalidation nếu điều kiện thay đổi.

### 11.4. Speculative optimization

VM có thể tối ưu dựa trên quan sát, ví dụ một call site thường gọi cùng một implementation. Nếu giả định không còn đúng, runtime cần chuyển sang đường tổng quát hoặc deoptimize.

Không được để speculative assumption biến thành kết quả sai. Guard, dependency tracking và deoptimization là những cơ chế quan trọng.

### 11.5. Warm-up

JIT có thể làm startup hoặc những lần chạy đầu chậm hơn vì phải thu thập profile và compile. Sau warm-up, hot path có thể nhanh hơn.

Vì vậy, benchmark cần phân biệt:

- Cold start.
- First invocation.
- Warm-up.
- Steady state.
- Compilation overhead.

### 11.6. Code cache

Native code được JIT tạo có thể được giữ trong code cache. Runtime cần quản lý dung lượng, invalidation, unloading và metadata liên quan.

## 12. Ahead-of-time compilation (AOT)

### 12.1. AOT là gì?

**Ahead-of-time compilation** biên dịch mã trung gian hoặc source sang native code trước khi chương trình chạy hoặc trước khi triển khai.

~~~text
Source / bytecode
       │
       ▼
 AOT compiler
       │
       ▼
Native artifact
       │
       ▼
Runtime / OS loader
       │
       ▼
CPU executes
~~~

### 12.2. Ưu điểm

- Giảm hoặc loại bỏ chi phí JIT lúc chạy.
- Startup có thể nhanh hơn.
- Không cần quyền tạo executable code trong runtime nếu artifact đã được chuẩn bị.
- Có thể phù hợp môi trường hạn chế dynamic code generation.

### 12.3. Hạn chế

- Artifact thường gắn với architecture và platform cụ thể.
- Có thể mất cơ hội tối ưu dựa trên profile thực tế.
- Cần phát hành artifact tương ứng từng target.
- Một số runtime service vẫn cần thiết cho memory, exception hoặc object model.

### 12.4. Hybrid execution

Một runtime có thể kết hợp:

- AOT cho startup-critical code.
- Interpreter cho cold code.
- JIT cho hot code.
- Native library cho tác vụ chuyên biệt.

Không có một chiến lược duy nhất phù hợp cho mọi workload.

## 13. Managed memory và object model

### 13.1. VM có thể quản lý object

Một managed VM có thể định nghĩa object, array, reference, type metadata và lifetime. Runtime chịu trách nhiệm cấp phát, theo dõi và thu hồi một phần hoặc toàn bộ các object đó.

### 13.2. Garbage collection

Một số VM dùng **garbage collection (GC)** để thu hồi object không còn reachable theo mô hình quản lý của runtime. GC có thể:

- Tìm object còn reachable từ root.
- Thu hồi object không còn reachable.
- Di chuyển object để giảm fragmentation.
- Điều chỉnh heap hoặc allocation region.

Không phải mọi VM đều có GC; một số dùng ownership, reference counting, region hoặc cơ chế khác.

### 13.3. Safepoint và execution state

Nếu runtime cần dừng hoặc phối hợp thread để quét/di chuyển object, nó cần biết các điểm mà execution state có thể được quan sát an toàn. Một số VM dùng safepoint hoặc stack map để xác định reference sống.

JIT/AOT code phải cung cấp metadata phù hợp để runtime tìm được root reference trong register và stack.

### 13.4. Managed object và native resource

Object do VM quản lý có thể giữ native resource như file handle, socket hoặc GPU resource. GC thu hồi object không nhất thiết giải phóng native resource đúng thời điểm mong muốn.

Tài nguyên cần đóng đúng lúc nên có cơ chế dispose/close/lease rõ ràng; không nên dựa vào thời điểm GC chạy.

### 13.5. Heap và native memory

VM heap có thể chỉ là một phần bộ nhớ process. Native library, JIT code cache, thread stack, direct buffer và memory mapping có thể nằm ngoài managed heap.

Do đó, heap usage thấp không chứng minh process không thiếu memory. Cần theo dõi cả native memory và giới hạn hệ thống.

## 14. Threading, exception và runtime services

### 14.1. Thread model

VM có thể ánh xạ thread abstraction sang OS thread, dùng user-mode scheduler hoặc kết hợp nhiều mô hình. Contract cần xác định:

- Thread được tạo và kết thúc thế nào.
- Scheduling và priority.
- Thread-local state.
- Synchronization primitive.
- Callback chạy trên thread nào.
- Cách shutdown và join.

### 14.2. Exception model

VM có thể định nghĩa cách tạo, ném, bắt và truyền exception qua frame. Exception handler cần tương thích với bytecode metadata và execution engine.

Nếu code JIT, native stack unwinding cần metadata phù hợp để runtime có thể xử lý exception và cleanup.

### 14.3. Type metadata và reflection

Một số VM giữ metadata về type, method, field hoặc annotation để hỗ trợ reflection, dynamic dispatch, serialization hoặc diagnostics. Metadata này có thể làm tăng kích thước artifact và memory footprint.

### 14.4. Runtime API và host services

VM có thể cung cấp API cho:

- File và stream.
- Network.
- Timer và clock.
- Thread và synchronization.
- Process và environment.
- Logging và diagnostics.
- Crypto hoặc random source.

API có thể là wrapper của OS, abstraction portable hoặc capability do host cấp. Việc có VM không có nghĩa mọi API đều portable hoặc mọi quyền đều được cấp.

## 15. Isolation và giới hạn bảo mật

### 15.1. VM không tự động là sandbox

Managed VM có thể kiểm tra bytecode và quản lý object, nhưng nếu code được phép gọi native API hoặc host service không giới hạn, nó vẫn có thể truy cập tài nguyên nhạy cảm theo quyền của process.

Verifier không tự biến một module không đáng tin thành an toàn.

### 15.2. Trust boundary

Khi nạp code từ nguồn khác, cần xác định:

- Ai tạo và ký artifact?
- Có xác minh nguồn và integrity không?
- Module có được phép gọi host API nào?
- Có được phép load native library không?
- Có quyền đọc/ghi file hoặc network không?
- Có thể tạo thread hoặc process không?
- Có giới hạn CPU, memory và thời gian không?

### 15.3. Capability-based access

Một thiết kế có thể chỉ cấp cho module các capability cần thiết thay vì quyền truy cập toàn bộ process. Ví dụ, module chỉ nhận một handle đọc một thư mục cụ thể hoặc gọi một service API có giới hạn.

Capability phải được kiểm tra ở boundary; không chỉ ẩn API khỏi tài liệu.

### 15.4. Resource limits

VM hoặc host có thể giới hạn:

- Heap size.
- CPU time hoặc instruction budget.
- Số thread/task.
- Số file/socket handle.
- Kích thước message.
- Độ sâu call stack.
- Thời gian chạy một request.
- Số module hoặc số lần compile.

Giới hạn cần được áp dụng ở tầng phù hợp. Một module có thể tiêu thụ native memory hoặc tạo request mạng ngoài VM heap, nên quota phải bao phủ những tài nguyên đó nếu cần.

### 15.5. Native escape và process isolation

Nếu module có thể gọi native code, FFI hoặc host API mạnh, ranh giới managed VM có thể bị vượt qua. Khi cần chạy code không đáng tin cậy, process isolation, sandbox của hệ điều hành, container hoặc system VM có thể cần thiết.

Ngay cả system VM cũng cần cấu hình bảo mật, cập nhật hypervisor và giới hạn thiết bị ảo; tên gọi “virtual machine” không phải bảo đảm tuyệt đối.

## 16. Compatibility giữa artifact và VM

### 16.1. Bytecode compatibility

Artifact cần phù hợp với VM:

- Format version.
- Opcode set.
- Type system.
- Metadata format.
- Runtime API.
- Security policy.
- Platform-specific extension.

### 16.2. Backward và forward compatibility

- **Backward compatibility:** VM mới có thể chạy artifact cũ trong phạm vi hỗ trợ.
- **Forward compatibility:** VM cũ có thể hiểu artifact mới; điều này thường khó hơn nếu artifact dùng opcode hoặc metadata mới.

Không nên mặc định VM mới luôn chạy mọi artifact cũ hoặc VM cũ có thể bỏ qua mọi phần mở rộng của artifact mới.

### 16.3. Capability negotiation

Một module có thể khai báo feature cần thiết. VM có thể cung cấp capability set hoặc version để quyết định có thể nạp module hay cần fallback.

### 16.4. Native dependency vẫn cần ABI compatibility

Bytecode portable không loại bỏ dependency native. Khi module gọi shared library hoặc host bridge, caller và callee vẫn phải thống nhất ABI, platform và ownership contract.

### 16.5. Runtime upgrade

Nâng cấp VM có thể ảnh hưởng:

- Performance và JIT decisions.
- Garbage collection behavior.
- Thread scheduling.
- Default limits.
- API behavior.
- Security checks.
- Supported bytecode version.

Ứng dụng nên kiểm thử trên runtime version mục tiêu và có chính sách rollback nếu thay đổi làm lộ lỗi phụ thuộc vào behavior không được bảo đảm.

## 17. Startup, warm-up và performance

### 17.1. Các giai đoạn thời gian

Thời gian khởi động VM có thể gồm:

1. Khởi tạo process và runtime host.
2. Tìm và đọc artifact.
3. Parse metadata.
4. Verify code.
5. Resolve dependency và link.
6. Initialize module.
7. JIT compile hoặc chuẩn bị AOT code.
8. Chạy application entry point.

Một số bước có thể lazy hoặc song song, nhưng đo lường cần biết giai đoạn nào nằm trong startup.

### 17.2. Cold start và warm start

Cold start có thể chịu chi phí nạp, parse, verify, link và khởi tạo cache. Warm start có thể hưởng lợi từ OS file cache, runtime cache hoặc profile đã có, tùy implementation.

Không nên so sánh hai lần chạy nếu điều kiện cache, JIT profile hoặc workload khác nhau mà không ghi nhận.

### 17.3. Warm-up

JIT runtime có thể cần thực thi một số lần để nhận diện hot code. Benchmark ngắn có thể chủ yếu đo interpreter và compilation overhead thay vì steady-state performance.

### 17.4. Profile-guided optimization

Runtime có thể dùng profile từ các lần chạy để tối ưu code hoặc sắp xếp layout. Profile cũ có thể không còn phù hợp khi workload thay đổi; cần cơ chế kiểm tra và cập nhật.

### 17.5. Chi phí không chỉ là execution

Hiệu năng tổng thể còn phụ thuộc:

- Load/verification time.
- Dependency resolution.
- JIT compilation.
- Garbage collection.
- Native bridge overhead.
- I/O và service latency.
- Memory footprint.
- Startup readiness.

Tối ưu interpreter instruction count mà bỏ qua dependency load hoặc GC pause có thể không cải thiện latency người dùng.

## 18. Lỗi thường gặp và chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| VM từ chối artifact ngay khi load | Sai format/version hoặc target | Kiểm tra header, format và VM version |
| Parse lỗi hoặc báo section không hợp lệ | Offset, length hoặc index sai | Kiểm tra cấu trúc artifact và giới hạn |
| Verification failure | Opcode, type hoặc control flow không hợp lệ | Xem verifier diagnostic và compiler output |
| Missing symbol/type | Dependency chưa được resolve | Kiểm tra module graph, search path và version |
| Module link được nhưng init thất bại | Thiếu config/resource/service hoặc initializer lỗi | Kiểm tra lifecycle state và init error |
| Lỗi chỉ xuất hiện khi gọi một tính năng | Lazy-loaded dependency hoặc lazy verification | Kiểm tra đường chạy và module được nạp lúc đó |
| Crash trong native bridge | ABI, ownership hoặc pointer lifetime sai | Kiểm tra caller/callee contract và native stack |
| Performance tăng sau một thời gian | JIT warm-up hoặc cache | Phân biệt cold và steady-state metrics |
| Memory tăng dù managed heap ổn định | Native memory, code cache hoặc resource leak | Theo dõi process memory và runtime pools |
| Unload gây crash | Callback/thread/reference còn trỏ vào module | Kiểm tra drain và unload protocol |
| Module không đáng tin tiêu thụ tài nguyên | Thiếu quota hoặc host API giới hạn | Kiểm tra resource budget và isolation |
| Hành vi khác giữa các VM version | Contract hoặc implementation behavior thay đổi | So sánh version, feature và compatibility notes |

### 18.1. Phân biệt lỗi loader, verifier và execution

- **Loader error:** artifact không được đọc hoặc chuẩn bị đúng.
- **Verification error:** mã không đáp ứng quy tắc VM yêu cầu.
- **Link error:** reference không thể được giải quyết.
- **Initialization error:** module không đạt trạng thái READY.
- **Execution error:** lỗi phát sinh khi instruction hoặc runtime service đang chạy.

Phân loại đúng giúp tránh tìm lỗi trong JIT khi artifact thực tế chưa qua verifier.

### 18.2. Thông tin cần lưu

Để chẩn đoán, nên ghi:

- Artifact identity/hash và format version.
- VM/runtime version và build.
- OS, architecture và platform profile.
- Module/dependency graph đã resolve.
- Verifier/linker diagnostic.
- Execution mode: interpreter, JIT hay AOT.
- JIT compilation và deoptimization event nếu có.
- Exception, stack trace và module identity.
- Resource limits và memory statistics.

Không ghi secret hoặc dữ liệu nhạy cảm trong artifact metadata hay diagnostic log nếu không cần.

## 19. Ví dụ tổng hợp: nạp một module xử lý dữ liệu

Giả sử một host ứng dụng nạp module xử lý dữ liệu từ package. Module chứa bytecode, type metadata và tham chiếu đến một thư viện chuẩn của VM.

### 19.1. Discovery và parsing

Host tìm artifact theo package metadata, xác minh nguồn và đọc header. Loader kiểm tra format version, section length, instruction set và target runtime.

### 19.2. Verification

Verifier kiểm tra instruction boundary, branch target, operand type, stack state và access rule. Nếu module không hợp lệ, nó bị từ chối trước khi entry point chạy.

### 19.3. Linking

Resolver tìm type và function trong module chuẩn. Nó kiểm tra version/capability và tạo resolved reference. Nếu dependency bắt buộc thiếu, module không được đánh dấu LINKED.

### 19.4. Initialization

Runtime tạo module state, đăng ký type và chuẩn bị resource. Nếu initialization thất bại, runtime cleanup phần đã tạo và báo lỗi rõ.

### 19.5. Execution

VM chạy entry point bằng interpreter. Khi một function trở nên hot, JIT có thể biên dịch nó sang native code. Runtime duy trì metadata để xử lý exception, memory và safepoint.

### 19.6. Shutdown

Host ngừng gửi công việc mới đến module, chờ task đang chạy, hủy callback, giải phóng object/handle và sau đó mới unload module.

~~~text
Package artifact
      │
      ▼
Discover + Parse
      │
      ▼
Validate + Verify
      │
      ▼
Resolve + Link
      │
      ▼
Initialize
      │
      ▼
Interpret / JIT / AOT
      │
      ▼
Drain + Cleanup + Unload
~~~

## 20. Nguyên tắc sử dụng managed VM an toàn

1. **Biết loại VM.** Phân biệt managed execution VM với system VM và container.
2. **Xác định artifact contract.** Format, instruction set, version và target runtime phải rõ.
3. **Xem artifact là input.** Parse length, offset, index và metadata có kiểm tra giới hạn.
4. **Verify trước khi thực thi.** Không bỏ qua verifier bắt buộc chỉ vì artifact đến từ build nội bộ.
5. **Phân biệt loaded và ready.** Chỉ cho phép gọi module sau khi dependency và initialization đạt trạng thái cần thiết.
6. **Resolve dependency có kiểm soát.** Kiểm tra version, ABI, platform và search path.
7. **Không dựa vào một execution mode.** Hiểu interpreter/JIT/AOT và chi phí warm-up.
8. **Quản lý resource tường minh.** GC không thay thế close/dispose cho mọi native resource.
9. **Giới hạn quyền và tài nguyên.** VM không tự là sandbox; host bridge cần capability và quota.
10. **Quản lý lifecycle.** Không unload khi task, callback hoặc reference còn hoạt động.
11. **Theo dõi đúng giai đoạn.** Tách loader, verifier, linker, initialization và execution errors.
12. **Kiểm thử trên runtime mục tiêu.** Kiểm tra compatibility và behavior trên đúng version/platform triển khai.

## 21. Câu hỏi tự kiểm tra

**Câu 1.** Managed execution VM là gì?

**Trả lời:** Là môi trường thực thi cung cấp instruction model và runtime services để nạp, kiểm tra, liên kết và thực thi mã hoặc module theo một contract trừu tượng.

**Câu 2.** Managed execution VM khác system VM thế nào?

**Trả lời:** Managed VM thực thi bytecode/module trong runtime; system VM ảo hóa máy tính để chạy một hệ điều hành khách.

**Câu 3.** Bytecode là gì?

**Trả lời:** Là mã theo instruction set trừu tượng của VM, không nhất thiết gắn trực tiếp với instruction set của một CPU vật lý.

**Câu 4.** Vì sao artifact cần metadata ngoài instruction?

**Trả lời:** Loader và runtime cần format version, type, symbol, dependency, entry point và thông tin kiểm tra hoặc chẩn đoán để chuẩn bị thực thi.

**Câu 5.** Verifier có chứng minh chương trình đúng về nghiệp vụ không?

**Trả lời:** Không. Nó kiểm tra một tập quy tắc cấu trúc, kiểu, control flow hoặc access do VM định nghĩa; logic sai, deadlock và tiêu thụ tài nguyên vẫn có thể xảy ra.

**Câu 6.** Eager resolution khác lazy resolution thế nào?

**Trả lời:** Eager resolve dependency sớm trong load/link; lazy resolve khi reference được sử dụng, giúp giảm startup nhưng có thể làm lỗi xuất hiện muộn.

**Câu 7.** Vì sao loaded không đồng nghĩa ready?

**Trả lời:** Module có thể đã được đọc và nạp nhưng chưa verify, link hoặc initialize xong.

**Câu 8.** Interpreter và JIT khác nhau thế nào?

**Trả lời:** Interpreter thực thi instruction VM theo semantics của nó; JIT biên dịch mã VM sang native code trong lúc chạy.

**Câu 9.** AOT có loại bỏ mọi runtime dependency không?

**Trả lời:** Không. AOT tạo native artifact trước khi chạy nhưng vẫn có thể cần runtime services, OS, library và dependency ngoài.

**Câu 10.** Vì sao GC không thay thế việc đóng file hoặc socket?

**Trả lời:** GC thu hồi object theo reachability và lịch của runtime; thời điểm chạy không nhất thiết phù hợp với yêu cầu giải phóng native resource kịp thời.

**Câu 11.** VM có tự động là sandbox an toàn không?

**Trả lời:** Không. Host API, native bridge, quyền process và resource limits quyết định code có thể truy cập những gì.

**Câu 12.** Vì sao cần drain trước khi unload module?

**Trả lời:** Thread, callback, object hoặc function pointer có thể vẫn tham chiếu đến code/data của module; unload sớm có thể gây use-after-unload.

**Câu 13.** Vì sao benchmark VM cần phân biệt cold start và warm-up?

**Trả lời:** Load, verification, JIT compilation và cache có chi phí khác nhau theo giai đoạn; đo một lần ngắn có thể không phản ánh steady-state performance.

## 22. Tóm lược tư duy

Managed execution VM cung cấp một mô hình thực thi trừu tượng cho mã hoặc module. Runtime đọc artifact, kiểm tra định dạng, xác minh các quy tắc cần thiết, resolve dependency, khởi tạo module rồi thực thi bằng interpreter, JIT hoặc AOT. Các bước có thể được thực hiện eager, lazy hoặc kết hợp, nhưng trạng thái loaded, verified, linked, initialized và ready cần được phân biệt.

Verifier giúp phát hiện một số lỗi cấu trúc, kiểu và control flow; nó không chứng minh logic nghiệp vụ đúng hoặc module an toàn trước mọi hành vi. VM có thể quản lý memory, object, thread và exception, nhưng native resource, host API và service ngoài vẫn cần ownership, permission và lifecycle rõ ràng.

VM không tự động là sandbox, bytecode portable không loại bỏ ABI của native dependency, và GC không thay thế việc đóng tài nguyên đúng lúc. Muốn vận hành đáng tin cậy, cần kiểm soát artifact/version, dependency resolution, verification, resource limits, compatibility và shutdown/unload. Đây là nền tảng để hiểu cách nạp, kiểm tra và thực thi mã trong môi trường có quản lý của runtime phần mềm nói chung.
