# Thông dịch, AOT, JIT và sự khác nhau giữa máy ảo với máy vật lý

## 1. Từ chương trình nguồn đến lúc lệnh được thực thi

Một chương trình được viết bằng ngôn ngữ bậc cao không tự chạy trực tiếp trên CPU. Trước hoặc trong lúc chạy, hệ thống cần biến đổi chương trình thành dạng mà một môi trường thực thi có thể xử lý.

Có nhiều con đường:

- **Thông dịch (interpretation)**: một chương trình thông dịch đọc và thực hiện các cấu trúc của chương trình hoặc bytecode trong lúc chạy.
- **Biên dịch trước (Ahead-of-Time compilation, AOT)**: dịch chương trình thành mã máy hoặc một dạng mã trung gian trước khi chương trình bắt đầu thực thi.
- **Biên dịch đúng lúc chạy (Just-in-Time compilation, JIT)**: biên dịch một phần hoặc toàn bộ chương trình trong lúc chạy, thường dựa trên thông tin quan sát được từ workload thực tế.

Một runtime hiện đại có thể kết hợp cả ba cách. Ví dụ, runtime có thể nạp bytecode, thông dịch các hàm ít được gọi, thu thập profile rồi JIT biên dịch các đoạn nóng thành mã máy tối ưu.

Chủ đề thuộc chương Biên dịch và thực thi của Computer Science System Foundations. Nó kết nối compiler, runtime, CPU, instruction set architecture, bộ nhớ và ảo hóa để giải thích vì sao cùng một chương trình có thể chạy qua nhiều tầng, và vì sao máy ảo không đồng nghĩa với một máy vật lý khác.

## 2. Các tầng biểu diễn của chương trình

Một chương trình có thể đi qua nhiều dạng biểu diễn trước khi CPU thực thi:

~~~mermaid
flowchart TD
    A["Mã nguồn"] --> B["Phân tích cú pháp và ngữ nghĩa"]
    B --> C["Biểu diễn trung gian hoặc bytecode"]
    C --> D{"Cách thực thi"}
    D --> E["Interpreter"]
    D --> F["AOT compiler"]
    D --> G["JIT compiler"]
    E --> H["Runtime thực hiện semantics bytecode"]
    H --> K["CPU chạy mã native của interpreter/runtime"]
    F --> I["Mã máy native"]
    G --> I
    I --> J["Instruction set của CPU"]
    J --> K
~~~

Các tầng có vai trò khác nhau:

- **Mã nguồn** mô tả logic theo ngôn ngữ lập trình.
- **Compiler front end** phân tích cú pháp, kiểm tra kiểu và ngữ nghĩa theo ngôn ngữ.
- **Intermediate representation (IR)** là dạng trung gian để tối ưu và sinh mã.
- **Bytecode** là tập lệnh cho một môi trường thực thi ảo, không nhất thiết là ISA của CPU thật.
- **Native machine code** là lệnh theo ISA cụ thể như x86-64 hoặc AArch64.
- **Runtime** cung cấp dịch vụ như nạp module, quản lý bộ nhớ, xử lý exception, đồng bộ và liên kết thư viện.

Không phải ngôn ngữ nào cũng có đầy đủ các tầng này. Một compiler AOT có thể dịch thẳng mã nguồn qua IR thành native code; một interpreter có thể đọc AST; một runtime khác có thể nạp bytecode rồi JIT từng hàm.

## 3. Thông dịch là gì?

Interpreter là chương trình thực thi logic của chương trình khác. Nó đọc một biểu diễn như mã nguồn, abstract syntax tree (AST) hoặc bytecode, sau đó thực hiện các thao tác tương ứng.

Một vòng lặp thông dịch bytecode đơn giản:

~~~text
while chương trình chưa kết thúc:
    instruction = lấy lệnh tiếp theo
    đọc operand và trạng thái runtime
    thực hiện thao tác của instruction
    cập nhật program counter
~~~

Ví dụ, bytecode có thể gồm các lệnh LOAD, ADD, CALL và RETURN. Interpreter đọc opcode, tìm cách xử lý tương ứng rồi cập nhật stack hoặc trạng thái máy ảo.

### 3.1. Thông dịch AST

Một interpreter có thể thực thi trực tiếp cây cú pháp trừu tượng:

~~~text
evaluate(node):
    nếu node là số:
        trả về giá trị số
    nếu node là phép cộng:
        left = evaluate(node.left)
        right = evaluate(node.right)
        trả về left + right
    nếu node là lời gọi hàm:
        đánh giá đối số
        gọi hàm theo môi trường hiện tại
~~~

Mô hình này dễ triển khai cho ngôn ngữ nhỏ và công cụ học tập. Tuy nhiên, việc duyệt node và dispatch thao tác liên tục có thể tốn chi phí nếu chương trình chạy nhiều lần.

### 3.2. Thông dịch bytecode

Thay vì đọc mã nguồn, interpreter có thể chạy bytecode đã được compiler chuyển đổi trước. Bytecode thường gọn và có cấu trúc dễ kiểm tra hơn AST hoặc mã nguồn.

Ví dụ:

- CPython thường biên dịch mã nguồn Python thành bytecode rồi thực thi bằng virtual machine của interpreter.
- Một số runtime Java có thể thông dịch Java bytecode trước khi JIT biên dịch các đoạn nóng.
- WebAssembly runtime có thể thông dịch hoặc biên dịch module WebAssembly tùy triển khai.

Vì vậy, nói một ngôn ngữ là “thông dịch” không có nghĩa runtime luôn đọc từng ký tự mã nguồn mỗi khi thực hiện một phép toán.

### 3.3. Ưu điểm và giới hạn

Ưu điểm:

- Có thể chạy chương trình mà không cần tạo executable native riêng cho từng ISA.
- Dễ kiểm tra, sandbox hoặc quan sát từng thao tác ở runtime.
- Có thể khởi động nhanh với chương trình nhỏ nếu không phải biên dịch nhiều.
- Hỗ trợ môi trường tương tác và phát triển linh hoạt.

Giới hạn:

- Dispatch và kiểm tra runtime có thể tạo overhead.
- Tối ưu hóa toàn cục khó hơn nếu interpreter chỉ thực hiện từng lệnh.
- Hiệu năng có thể thấp hơn mã native đã tối ưu cho workload dài.
- Runtime vẫn cần quản lý bộ nhớ, exception và tương tác hệ điều hành.

## 4. Biên dịch AOT

**Ahead-of-Time compilation** chuyển chương trình thành dạng thực thi trước khi chạy. Trong trường hợp phổ biến, compiler tạo mã máy native cho một kiến trúc và hệ điều hành cụ thể.

~~~mermaid
flowchart LR
    A["Mã nguồn"] --> B["Compiler"]
    B --> C["Tối ưu hóa"]
    C --> D["Object files"]
    D --> E["Linker"]
    E --> F["Executable native"]
    F --> G["Loader của hệ điều hành"]
    G --> H["CPU"]
~~~

### 4.1. Compiler và linker

Compiler thường dịch từng đơn vị nguồn thành object file chứa mã máy, dữ liệu và thông tin relocation. Linker kết hợp các object file và thư viện để tạo executable hoặc shared library.

Ở thời điểm chạy, loader của hệ điều hành ánh xạ executable và thư viện vào không gian địa chỉ, chuẩn bị stack, heap, các segment và chuyển quyền điều khiển đến điểm vào chương trình.

### 4.2. Ưu điểm của AOT

- Phần lớn chi phí biên dịch đã được trả trước khi chương trình chạy.
- Có thể khởi động nhanh vì không cần JIT nhiều mã trong lần chạy đầu.
- Dễ triển khai binary cố định trong môi trường đã biết.
- Compiler có thể tối ưu mạnh khi biết target ISA và các cờ build.
- Không cần mang theo một compiler JIT đầy đủ trong runtime.

### 4.3. Giới hạn của AOT

- Binary native thường phụ thuộc ISA, ABI, hệ điều hành và thư viện.
- Nếu không dùng profile-guided optimization, compiler thường không biết chính xác kiểu dữ liệu, nhánh và tần suất hàm của workload thực tế.
- Một binary tối ưu cho CPU cụ thể có thể không chạy trên CPU khác nếu dùng instruction extension không được hỗ trợ.
- Thay đổi cấu hình hoặc dữ liệu runtime có thể khiến một số giả định tối ưu không còn phù hợp.

### 4.4. Cross-compilation

Compiler có thể chạy trên một máy nhưng tạo mã cho máy đích khác. Ví dụ, developer dùng máy x86-64 để biên dịch executable AArch64 cho thiết bị ARM.

Máy chạy compiler là **build host**; nền tảng mà binary được tạo để chạy là **target**. Cross-compilation hữu ích cho embedded system, thiết bị di động và build pipeline, nhưng cần toolchain, thư viện và ABI tương thích với target.

## 5. Biên dịch JIT

**Just-in-Time compilation** thực hiện biên dịch trong khi chương trình đang chạy. Runtime có thể bắt đầu bằng thông dịch hoặc mã ít tối ưu, rồi quan sát hành vi và biên dịch các đoạn được thực thi thường xuyên thành native code.

Một quy trình JIT phổ biến:

1. Nạp bytecode hoặc biểu diễn trung gian.
2. Thông dịch hoặc chạy mã ở mức tối ưu thấp.
3. Thu thập profile như số lần gọi hàm, kiểu dữ liệu và nhánh thường đi qua.
4. Xác định hot method hoặc hot loop.
5. JIT compiler tối ưu và sinh mã native.
6. Runtime chuyển luồng thực thi sang mã đã biên dịch.

~~~mermaid
flowchart TD
    A["Nạp bytecode"] --> B["Thông dịch hoặc chạy baseline code"]
    B --> C["Thu thập profile"]
    C --> D{"Đoạn mã đủ nóng?"}
    D -->|Chưa| B
    D -->|Đủ nóng| E["JIT tối ưu và sinh native code"]
    E --> F["Chạy mã native"]
    F --> G{"Giả định tối ưu còn đúng?"}
    G -->|Có| F
    G -->|Không| H["Deoptimization"]
    H --> B
~~~

### 5.1. Hot code

Một hàm được gọi hàng triệu lần hoặc một vòng lặp chạy nhiều lần có thể trở thành hot code. Nếu JIT chỉ tối ưu đoạn này, nó tránh phải trả chi phí biên dịch tối ưu cho toàn bộ chương trình.

Ví dụ, một ứng dụng server có thể có một số handler nhận phần lớn request. Runtime thu thập profile rồi tối ưu các handler thường xuyên được gọi.

### 5.2. Profile-guided optimization

JIT có thể quan sát:

- Hàm nào được gọi thường xuyên.
- Một call site thường nhận object thuộc kiểu nào.
- Nhánh điều kiện nào thường đúng.
- Vòng lặp có thể vectorize hoặc unroll không.
- Một lời gọi có thể inline an toàn dưới giả định nào.

Thông tin runtime giúp compiler tối ưu theo workload thực tế. Tuy nhiên, profile chỉ là quan sát trong một khoảng thời gian; workload thay đổi có thể làm các giả định cũ sai.

### 5.3. Deoptimization

JIT có thể tối ưu dựa trên giả định như một biến thường có kiểu cụ thể hoặc một lời gọi thường trỏ đến một implementation. Nếu giả định bị phá vỡ, runtime cần quay lại đường thực thi tổng quát hơn.

**Deoptimization** chuyển trạng thái đang chạy từ mã tối ưu về trạng thái mà interpreter hoặc mã ít tối ưu có thể tiếp tục. Runtime phải tái tạo stack frame, biến cục bộ và vị trí thực thi tương ứng.

Deoptimization là một phần có chủ đích của JIT speculative optimization, không nhất thiết là lỗi chương trình. Nếu xảy ra quá thường xuyên, nó có thể làm giảm hiệu năng.

## 6. Tiered compilation

Một runtime không nhất thiết chỉ có interpreter và một mức JIT. **Tiered compilation** dùng nhiều tầng thực thi:

- Interpreter hoặc baseline compiler để khởi động nhanh.
- Compiler mức trung gian để tạo mã nhanh với tối ưu cơ bản.
- Optimizing compiler để tạo mã tốt hơn cho hot code.

Ví dụ khái quát:

~~~text
Bytecode
   |
   v
Interpreter / baseline
   |
   | profile cho thấy hot
   v
Compiler mức trung gian
   |
   | profile ổn định hơn
   v
Optimizing JIT
~~~

Lợi ích là runtime có thể phản hồi sớm, sau đó cải thiện throughput khi có đủ dữ liệu profile. Đổi lại, hệ thống phải quản lý nhiều phiên bản mã, code cache, profile và các lần chuyển tầng.

## 7. So sánh Interpreter, AOT và JIT

| Tiêu chí | Interpreter | AOT | JIT |
|---|---|---|---|
| Thời điểm dịch | Trong lúc chạy | Trước khi chạy | Trong lúc chạy |
| Đầu vào thường gặp | AST hoặc bytecode | Mã nguồn hoặc IR | Bytecode hoặc IR |
| Kết quả | Thực hiện qua interpreter | Binary hoặc artifact đã biên dịch | Native code được tạo động |
| Chi phí lúc khởi động | Có thể thấp | Thường thấp nếu binary sẵn sàng | Có thể có chi phí profile/biên dịch |
| Hiệu năng dài hạn | Phụ thuộc interpreter | Ổn định, có thể tối ưu trước | Có thể cao nhờ profile runtime |
| Phụ thuộc target | Thường thấp hơn ở dạng bytecode | Native binary phụ thuộc target | Runtime cần hỗ trợ target và sinh mã phù hợp |
| Bộ nhớ | Interpreter và trạng thái runtime | Mã và runtime cần thiết | Có thêm code cache và profile |
| Tình huống phù hợp | Script, tương tác, bytecode VM | CLI, embedded, startup nhạy cảm | Runtime server, ứng dụng chạy lâu |

Không có phương pháp nào luôn nhanh nhất. Kết quả phụ thuộc thời gian chạy, kích thước ứng dụng, workload, compiler, runtime, CPU và yêu cầu triển khai.

## 8. Máy ảo là gì?

Thuật ngữ **máy ảo (virtual machine, VM)** có ít nhất hai cách dùng quan trọng trong hệ thống máy tính:

1. **Máy ảo ngôn ngữ hoặc runtime VM**: cung cấp một mô hình thực thi trừu tượng cho bytecode hoặc chương trình, ví dụ JVM và .NET CLR.
2. **Máy ảo hệ thống (system VM)**: mô phỏng hoặc ảo hóa một máy tính hoàn chỉnh để chạy hệ điều hành khách, ví dụ một VM chạy Linux trên hypervisor.

Hai loại máy ảo có mục tiêu và ranh giới khác nhau. Trong chủ đề biên dịch và thực thi, runtime VM giúp giải thích bytecode, interpreter và JIT; system VM giúp so sánh máy ảo với máy vật lý ở tầng phần cứng và hệ điều hành.

## 9. Máy ảo ngôn ngữ (runtime virtual machine)

Runtime VM định nghĩa một môi trường trừu tượng để thực thi chương trình. Nó có thể định nghĩa:

- Tập lệnh bytecode.
- Kiểu dữ liệu và quy tắc tính toán.
- Stack frame và cách gọi hàm.
- Mô hình heap và tham chiếu object.
- Xử lý exception.
- Quy tắc nạp class/module.
- Cơ chế quản lý bộ nhớ và tương tác với native code.

### 9.1. Java Virtual Machine

Java compiler thường biên dịch mã nguồn Java thành bytecode trong file class. JVM nạp và xác minh bytecode, sau đó thực thi bằng interpreter, JIT hoặc kết hợp nhiều tầng.

Bytecode JVM không phải lệnh x86-64 hay AArch64. JVM implementation trên từng nền tảng sẽ ánh xạ bytecode sang hành vi phù hợp với CPU và hệ điều hành bên dưới.

### 9.2. .NET Common Language Runtime

.NET compiler thường tạo Intermediate Language (IL) cùng metadata. CLR nạp assembly, kiểm tra và quản lý thực thi. Tùy runtime và cấu hình, IL có thể được JIT thành native code hoặc được biên dịch trước bằng công cụ như Native AOT.

### 9.3. WebAssembly runtime

WebAssembly (Wasm) định nghĩa một định dạng mã và mô hình thực thi có cấu trúc. Runtime có thể xác minh module, thông dịch hoặc biên dịch Wasm thành mã native. Wasm thường được dùng trong trình duyệt và cả môi trường server.

### 9.4. Runtime VM không nhất thiết là một máy tính có hệ điều hành riêng

JVM hoặc CLR thường chạy như một tiến trình trong hệ điều hành host. Nó không nhất thiết khởi động một guest OS hoặc mô phỏng đầy đủ thiết bị phần cứng. Runtime VM cung cấp môi trường thực thi cho chương trình bên trong tiến trình đó.

## 10. Máy vật lý và instruction set

Máy vật lý là hệ thống phần cứng thực sự gồm:

- CPU và các lõi xử lý.
- Thanh ghi, cache và MMU.
- RAM.
- Thiết bị lưu trữ.
- Bộ điều khiển và thiết bị I/O.
- Bus và các liên kết phần cứng.

CPU thực thi các instruction theo **Instruction Set Architecture (ISA)**. ISA định nghĩa tập lệnh, thanh ghi kiến trúc, chế độ địa chỉ, mô hình bộ nhớ và các hành vi quan sát được ở mức máy.

Ví dụ ISA:

- x86-64 phổ biến trên nhiều máy chủ và máy tính cá nhân.
- AArch64 được dùng trong nhiều thiết bị ARM và máy chủ.
- RISC-V là ISA mở được dùng trong nghiên cứu và nhiều loại thiết bị.

Một executable native cần tương thích với ISA, ABI, định dạng executable và môi trường hệ điều hành mục tiêu.

## 11. Máy ảo hệ thống và hypervisor

System VM mô phỏng hoặc ảo hóa một máy tính có CPU, RAM, thiết bị lưu trữ và thiết bị mạng ảo. Một hệ điều hành khách (guest OS) chạy bên trong VM như thể nó đang sử dụng phần cứng riêng.

**Hypervisor** là lớp quản lý các VM và phân chia tài nguyên phần cứng.

~~~mermaid
flowchart TD
    A["Ứng dụng trong guest"] --> B["Guest OS"]
    B --> C["Thiết bị và CPU ảo"]
    C --> D["Hypervisor"]
    D --> E["CPU, RAM, storage và NIC vật lý"]
~~~

### 11.1. Type 1 hypervisor

Type 1 thường chạy trực tiếp trên phần cứng hoặc trên một lớp nền rất mỏng, quản lý nhiều guest VM. Nó thường được dùng trong hạ tầng máy chủ và trung tâm dữ liệu.

### 11.2. Type 2 hypervisor

Type 2 chạy như một ứng dụng trên hệ điều hành host. Hypervisor sử dụng dịch vụ của host để truy cập CPU, RAM, lưu trữ và thiết bị.

Phân loại type 1/type 2 là mô hình khái quát; sản phẩm thực tế có thể có kiến trúc lai và thành phần đặc thù.

### 11.3. Hardware-assisted virtualization

CPU hiện đại có hỗ trợ ảo hóa phần cứng, ví dụ Intel VT-x hoặc AMD-V. Các tính năng này giúp hypervisor quản lý guest execution và chuyển đổi quyền điều khiển an toàn hơn.

MMU và cơ chế như Extended Page Tables (EPT) hoặc Nested Page Tables (NPT) hỗ trợ ánh xạ địa chỉ bộ nhớ của guest sang địa chỉ vật lý host.

Ảo hóa phần cứng giúp giảm nhiều chi phí so với giả lập hoàn toàn, nhưng vẫn có overhead do VM exit, quản lý bộ nhớ, I/O ảo và tranh chấp tài nguyên.

## 12. Giả lập và ảo hóa không giống nhau

**Emulation** mô phỏng hành vi của một kiến trúc hoặc thiết bị khác. Nó có thể cho phép chạy phần mềm được biên dịch cho ISA khác, nhưng phải chuyển đổi hoặc mô phỏng các lệnh và thiết bị.

**Virtualization** thường cho guest chạy trên cùng ISA với host, sử dụng hỗ trợ CPU và hypervisor để chia sẻ tài nguyên phần cứng.

| Đặc điểm | Emulation | Hardware virtualization |
|---|---|---|
| ISA guest và host | Có thể khác nhau | Thường cùng ISA |
| Cách thực hiện | Mô phỏng/chuyển dịch hành vi | Guest chạy với hỗ trợ ảo hóa |
| Overhead | Có thể cao khi phải dịch lệnh | Thường thấp hơn khi workload được hỗ trợ |
| Tình huống | Chạy phần mềm cho kiến trúc khác, giả lập thiết bị | Chạy nhiều guest OS trên cùng máy |

Một số hệ thống kết hợp cả hai, ví dụ giả lập thiết bị hoặc kiến trúc trong khi dùng virtualization cho phần còn lại.

## 13. Máy ảo hệ thống khác máy vật lý như thế nào?

| Tiêu chí | Máy vật lý | Máy ảo hệ thống |
|---|---|---|
| CPU | CPU thật | vCPU được hypervisor lập lịch lên CPU thật |
| RAM | RAM vật lý | RAM guest được ánh xạ lên RAM host |
| Lưu trữ | Thiết bị thật hoặc volume | Đĩa ảo thường được lưu trong file hoặc volume backend |
| Thiết bị mạng | NIC vật lý | NIC ảo nối qua switch ảo hoặc backend |
| Firmware/boot | Firmware của máy | Firmware ảo như UEFI/BIOS ảo |
| Hệ điều hành | Chạy trực tiếp trên phần cứng hoặc nền tảng của máy | Guest OS chạy trên phần cứng ảo |
| Cô lập | Ranh giới phần cứng và OS của máy | Ranh giới do hypervisor và cấu hình VM cung cấp |
| Hiệu năng | Không có tầng hypervisor cho workload trực tiếp | Gần native với workload phù hợp, nhưng có thể có overhead |
| Di chuyển | Cần di chuyển phần cứng hoặc tái cài đặt | Có thể snapshot, clone hoặc live migrate tùy nền tảng |

Máy ảo không có CPU vật lý riêng chỉ dành cho nó trừ khi được cấu hình pinning hoặc cấp phát chuyên biệt. vCPU là tài nguyên logic; hypervisor quyết định khi nào vCPU được chạy trên một CPU vật lý.

## 14. Địa chỉ bộ nhớ trong máy ảo

Trong môi trường ảo hóa, địa chỉ mà guest OS sử dụng không nhất thiết là địa chỉ RAM vật lý.

Có thể phân biệt:

- **Guest virtual address**: địa chỉ ảo mà tiến trình trong guest sử dụng.
- **Guest physical address**: địa chỉ vật lý mà guest OS nhìn thấy.
- **Host physical address**: địa chỉ RAM vật lý thực trên máy host.

MMU và hypervisor phối hợp ánh xạ qua các tầng. Với nested paging, CPU có thể hỗ trợ dịch guest physical address sang host physical address mà không cần hypervisor can thiệp ở mỗi lần truy cập bộ nhớ.

Việc ánh xạ nhiều tầng có thể tăng chi phí TLB miss hoặc page table walk trong một số tình huống. Các tính năng phần cứng hiện đại giảm overhead nhưng không làm biến mất mọi chi phí ảo hóa.

## 15. Thiết bị I/O trong máy ảo

Guest OS nhìn thấy thiết bị ảo như disk controller, NIC hoặc GPU ảo. Khi guest gửi I/O, yêu cầu có thể đi qua:

1. Driver trong guest.
2. Thiết bị ảo hoặc virtio interface.
3. Hypervisor hoặc backend process.
4. Driver host.
5. Thiết bị vật lý hoặc storage/network backend.

Thiết bị ảo có thể dùng emulation, paravirtualization hoặc passthrough.

- **Emulated device** mô phỏng thiết bị quen thuộc để guest dùng driver tương thích.
- **Paravirtualized device** dùng giao diện được thiết kế cho ảo hóa, giảm chi phí mô phỏng; ví dụ virtio.
- **Passthrough** cho VM truy cập thiết bị vật lý hoặc chức năng thiết bị được gán riêng, thường cần IOMMU và cấu hình phù hợp.

Passthrough có thể tăng hiệu năng I/O nhưng giảm tính linh hoạt trong chia sẻ, snapshot hoặc live migration tùy thiết bị.

## 16. Runtime VM và system VM: so sánh trực tiếp

Hai loại VM có thể cùng xuất hiện trên một máy:

| Tiêu chí | Runtime VM (JVM/CLR) | System VM (guest OS) |
|---|---|---|
| Đối tượng được ảo hóa | Môi trường thực thi ngôn ngữ | Máy tính và thiết bị phần cứng |
| Thành phần chính | Bytecode, stack, heap, runtime services | vCPU, RAM, disk, NIC và guest firmware |
| Hệ điều hành riêng | Thường không | Có guest OS |
| Thành phần quản lý | Interpreter/JIT/runtime | Hypervisor |
| Đơn vị thực thi | Method, function, bytecode hoặc module | Tiến trình và kernel của guest OS |
| Mục tiêu | Tính di động mã, quản lý runtime, tối ưu động | Cô lập máy, hợp nhất phần cứng, chạy nhiều OS |
| Ví dụ | JVM, CLR, Wasm runtime | KVM, Hyper-V, VMware ESXi, Xen |

Ví dụ: một ứng dụng Java có thể chạy trong JVM bên trong một máy ảo Linux. JVM là runtime VM; Linux guest là hệ điều hành chạy trong system VM; hypervisor quản lý system VM; CPU và RAM vật lý nằm ở host.

## 17. Container khác máy ảo

Container thường bị gọi nhầm là máy ảo. Container chia sẻ kernel của hệ điều hành host nhưng dùng cơ chế cô lập tiến trình và tài nguyên như namespaces, cgroups và filesystem layers.

~~~mermaid
flowchart TD
    subgraph VM["Máy ảo hệ thống"]
        A["Ứng dụng A"] --> B["Guest OS A"]
        C["Ứng dụng B"] --> D["Guest OS B"]
        B --> H["Hypervisor"]
        D --> H
    end
    H --> P["Phần cứng"]
    subgraph CT["Container trên một host"]
        E["Container A"] --> K["Kernel host"]
        F["Container B"] --> K
    end
    K --> Q["Phần cứng"]
~~~

Điểm khác nhau:

- VM hệ thống có guest kernel riêng; container chia sẻ kernel host.
- VM thường tạo ranh giới ảo hóa phần cứng; container cô lập ở cấp hệ điều hành.
- Container thường khởi động nhanh và nhẹ hơn vì không boot một guest OS đầy đủ.
- VM có thể chạy guest OS khác host nếu hypervisor hỗ trợ kiến trúc đó; container cần tương thích kernel host.

Container vẫn cần runtime và có thể chạy chương trình được biên dịch AOT hoặc thông dịch/JIT. Container không thay thế compiler hay runtime VM của ngôn ngữ.

## 18. Hiệu năng: native, interpreter, JIT và VM

Không nên gộp tất cả overhead thành một con số duy nhất. Có nhiều nguồn chi phí:

- Chi phí thông dịch mỗi bytecode.
- Chi phí JIT compile và profile.
- Chi phí quản lý heap, garbage collection và runtime checks.
- Chi phí chuyển đổi qua hypervisor, VM exit và I/O ảo.
- Tranh chấp CPU, RAM, cache và storage giữa nhiều workload.

Một chương trình native chạy trong system VM vẫn là native code đối với ISA mà guest thấy. Nó có thể chạy gần hiệu năng native nếu hypervisor và thiết bị ảo hỗ trợ tốt. Ngược lại, chương trình Java chạy trên máy vật lý vẫn có thể chịu chi phí runtime VM và JIT.

### 18.1. Startup latency và warm-up

Interpreter hoặc AOT binary có thể bắt đầu xử lý sớm tùy ứng dụng. JIT runtime có thể cần thời gian warm-up để thu thập profile và biên dịch hot code.

Với dịch vụ chạy lâu, chi phí warm-up có thể được bù bằng throughput tốt hơn về sau. Với command-line tool chạy vài giây, thời gian JIT có thể chiếm tỷ lệ lớn.

### 18.2. Throughput và latency

JIT thường hướng tới tối ưu throughput sau khi có profile, nhưng biên dịch nền có thể cạnh tranh CPU với request đang xử lý. Một số ứng dụng nhạy với p99 latency cần kiểm soát tiering, compilation thread và warm-up.

AOT có thể giảm biến động do JIT trong runtime, nhưng không bảo đảm latency luôn thấp: I/O, page fault, scheduling, GC nếu vẫn có runtime, và tranh chấp tài nguyên đều có thể ảnh hưởng.

### 18.3. Code cache và bộ nhớ

JIT cần nơi lưu mã native được sinh ra, profile và metadata để liên kết mã tối ưu với trạng thái runtime. Nếu code cache đầy, runtime có thể ngừng biên dịch thêm, loại bỏ mã cũ hoặc thay đổi chính sách tối ưu tùy triển khai.

Runtime VM cũng cần heap, stack, metadata và vùng native. Đo RSS của tiến trình có thể bao gồm nhiều loại bộ nhớ; không nên đồng nhất heap ứng dụng với tổng RAM tiến trình.

## 19. Bảo mật và ranh giới tin cậy

Interpreter, runtime VM và hypervisor đều có thể là một phần của ranh giới bảo mật, nhưng chúng bảo vệ những đối tượng khác nhau.

### 19.1. Runtime VM

Runtime có thể xác minh bytecode, kiểm tra kiểu, giới hạn quyền truy cập hoặc cung cấp sandbox. Tuy nhiên, sandbox chỉ an toàn nếu runtime, thư viện native, class loader và API được cấp quyền được cấu hình đúng.

Một chương trình chạy trong JVM không tự động bị cô lập khỏi mọi tài nguyên hệ điều hành. Nó vẫn chạy với quyền của tiến trình JVM.

### 19.2. Hypervisor

Hypervisor cô lập guest VM và kiểm soát truy cập CPU, RAM, I/O ảo. Lỗi hypervisor, cấu hình thiết bị passthrough hoặc chia sẻ tài nguyên có thể làm suy yếu ranh giới này.

Không nên coi VM là bảo đảm tuyệt đối. Cần cập nhật hypervisor, giới hạn quyền quản trị, kiểm soát mạng quản lý và cấu hình tài nguyên.

### 19.3. Side-channel

Ngay cả khi hai VM được cô lập logic, chúng có thể chia sẻ cache, bộ nhớ, CPU hoặc thiết bị vật lý. Side-channel như cache timing hoặc tranh chấp tài nguyên có thể làm lộ thông tin trong một số mô hình tấn công.

Các biện pháp giảm thiểu tùy nền tảng có thể gồm pinning, phân vùng tài nguyên, cập nhật microcode/kernel/hypervisor và tránh chia sẻ workload có mức tin cậy khác nhau trên cùng host khi threat model yêu cầu.

## 20. Ví dụ chọn mô hình thực thi

| Tình huống | Cách tiếp cận thường phù hợp | Lý do |
|---|---|---|
| Script quản trị nhỏ | Interpreter | Phát triển và sửa đổi nhanh |
| Công cụ CLI cần khởi động nhanh | AOT hoặc runtime tối giản | Giảm chi phí warm-up |
| Server chạy lâu với workload lặp lại | JIT hoặc tiered runtime | Có profile để tối ưu hot code |
| Ứng dụng cần chạy trên nhiều ISA | Bytecode/runtime VM hoặc build đa target | Tách mã nguồn khỏi ISA cụ thể |
| Chạy nhiều hệ điều hành trên một host | System VM và hypervisor | Mỗi guest có kernel riêng |
| Triển khai dịch vụ đồng nhất trên cùng kernel | Container | Đóng gói ứng dụng và phụ thuộc với overhead thấp |
| Chạy binary cho ISA khác | Emulation hoặc cross-compile | Cần dịch lệnh hoặc tạo binary đúng target |

Đây là định hướng, không phải quy tắc cứng. Quyết định cuối cùng cần dựa trên startup, throughput, tail latency, khả năng vận hành, tương thích và threat model.

## 21. Đo lường và chẩn đoán

Khi so sánh interpreter, AOT và JIT, cần đo cùng workload và môi trường:

- Thời gian khởi động đến request đầu tiên.
- Thời gian warm-up đến khi throughput ổn định.
- Throughput ở trạng thái ổn định.
- p50, p95 và p99 latency.
- CPU time cho ứng dụng và cho compiler/runtime.
- Peak RSS, heap size và code cache.
- Số lần deoptimization hoặc compilation nếu runtime cung cấp.

Khi so sánh máy ảo hệ thống với máy vật lý, cần kiểm soát:

- Cùng thế hệ CPU hoặc cùng giới hạn CPU được cấp.
- Cùng dung lượng RAM và chính sách NUMA.
- Cùng loại storage và network backend.
- Cùng phiên bản kernel, driver và thư viện.
- Tải nền từ các VM hoặc tiến trình khác.
- CPU pinning, vCPU overcommit và memory ballooning.

Một benchmark VM chậm hơn có thể do storage backend hoặc vCPU contention chứ không nhất thiết do bản thân lệnh CPU ảo hóa.

### 21.1. Tránh so sánh không công bằng

- Không so JIT ở lần chạy đầu với AOT đã được warm cache mà không nêu rõ.
- Không so AOT build tối ưu release với interpreter ở chế độ debug.
- Không chạy VM trên host đang quá tải rồi kết luận mọi VM đều chậm.
- Không dùng một microbenchmark nhỏ để đại diện cho toàn bộ ứng dụng.
- Không bỏ qua biến động theo thời gian và phân phối latency.

## 22. Các lỗi hiểu nhầm thường gặp

| Nhầm lẫn | Vì sao không chính xác | Cách hiểu đúng |
|---|---|---|
| Ngôn ngữ thông dịch không có compiler | Nhiều runtime biên dịch sang bytecode hoặc IR trước khi thông dịch | Phân biệt compiler front end với cách thực thi cuối |
| AOT luôn nhanh hơn JIT | JIT có thể dùng profile thực tế để tối ưu hot code | Đo theo workload và vòng đời ứng dụng |
| JIT luôn nhanh hơn AOT | JIT có chi phí warm-up và compilation | Xem startup, steady-state và tail latency |
| Bytecode là mã máy | Bytecode thường là ISA trừu tượng của runtime | Runtime phải thông dịch hoặc biên dịch nó |
| JVM là một máy ảo có guest OS | JVM thường là runtime trong một tiến trình host | Phân biệt runtime VM với system VM |
| VM hệ thống có CPU riêng | vCPU thường được hypervisor lập lịch lên CPU vật lý | Kiểm tra vCPU pinning và overcommit |
| VM luôn chậm hơn máy vật lý rất nhiều | Hardware virtualization có thể gần native với workload phù hợp | Đo CPU, memory và I/O riêng |
| Container là VM nhẹ | Container chia sẻ kernel host | Phân biệt cô lập kernel với ảo hóa phần cứng |
| Máy ảo luôn an toàn tuyệt đối | Hypervisor và tài nguyên chia sẻ vẫn có rủi ro | Đánh giá threat model và cấu hình |
| AOT native binary chạy trên mọi CPU | Binary phụ thuộc ISA, ABI và hệ điều hành | Build cho đúng target hoặc dùng runtime portable |

## 23. Quy trình chọn và triển khai

Khi chọn mô hình thực thi, hãy xác định:

1. Chương trình chạy ngắn hay chạy dài?
2. Startup latency hay steady-state throughput quan trọng hơn?
3. Có thể chấp nhận runtime JIT và warm-up không?
4. Cần hỗ trợ nhiều ISA hoặc hệ điều hành đến mức nào?
5. Có cần chạy guest OS riêng hay chỉ cần đóng gói tiến trình?
6. Mức cô lập yêu cầu là process, container hay system VM?
7. Workload có yêu cầu p99 latency ổn định không?
8. Có thể đo profile thực tế và theo dõi deoptimization không?
9. Cần kiểm soát code signing, thư viện native và quyền runtime ra sao?
10. Môi trường triển khai có hỗ trợ hardware virtualization hoặc AOT target không?

Sau khi triển khai, hãy benchmark trong điều kiện gần production, theo dõi thay đổi workload và cập nhật runtime/compiler/hypervisor theo quy trình tương thích.

## 24. Tự kiểm tra

1. Interpreter thực thi chương trình theo cách nào?
2. Bytecode khác native machine code ra sao?
3. AOT compiler và linker có vai trò gì?
4. Vì sao JIT thường thu thập profile trước khi tối ưu hot code?
5. Deoptimization là gì và khi nào xảy ra?
6. Tiered compilation cân bằng startup với throughput như thế nào?
7. Runtime VM khác system VM ở đối tượng được ảo hóa nào?
8. Vì sao JVM không cần một guest OS riêng?
9. vCPU được ánh xạ lên CPU vật lý ra sao?
10. Hardware-assisted virtualization giúp giảm loại chi phí nào?
11. Emulation khác virtualization thế nào?
12. Guest virtual address, guest physical address và host physical address khác nhau ra sao?
13. Vì sao container không phải system VM?
14. Một ứng dụng Java chạy trong Linux VM có những lớp thực thi nào?
15. Cần đo những gì để so sánh JIT và AOT công bằng?

**Gợi ý trả lời:** Interpreter đọc AST hoặc bytecode rồi thực hiện thao tác; bytecode là tập lệnh trừu tượng còn native code theo ISA CPU; AOT tạo mã trước khi chạy và linker kết hợp object/library; profile giúp JIT tìm đoạn nóng và giả định tối ưu; deoptimization quay về trạng thái thực thi tổng quát khi giả định không còn đúng; tiering dùng interpreter/baseline sớm rồi tối ưu hot code; runtime VM ảo hóa mô hình thực thi ngôn ngữ còn system VM ảo hóa máy tính; JVM thường là tiến trình trong OS host; hypervisor lập lịch vCPU lên CPU vật lý; phần cứng hỗ trợ guest execution và dịch địa chỉ; emulation mô phỏng kiến trúc có thể khác ISA còn virtualization thường dùng cùng ISA; ba loại địa chỉ thuộc các tầng dịch khác nhau; container chia sẻ kernel host; Java app có JVM, guest OS, hypervisor và phần cứng; so sánh cần startup, warm-up, throughput, latency, CPU và bộ nhớ.

## 25. Kết luận

Thông dịch, AOT và JIT là những cách tổ chức việc biến đổi và thực thi chương trình ở các thời điểm khác nhau. Interpreter thực hiện AST hoặc bytecode qua runtime; AOT tạo artifact trước khi chạy; JIT dùng profile runtime để tối ưu các đoạn mã nóng và có thể deoptimize khi giả định không còn đúng. Runtime VM như JVM cung cấp một máy trừu tượng cho bytecode, trong khi system VM dùng hypervisor để cung cấp một máy tính ảo có guest OS. Máy vật lý thực thi lệnh trên CPU và thiết bị thật; VM chia sẻ và ánh xạ các tài nguyên đó qua lớp ảo hóa. Container lại chia sẻ kernel host. Chọn mô hình phù hợp cần xét startup, throughput, tail latency, tính di động, khả năng cô lập và chi phí vận hành thay vì giả định một cách thực thi luôn nhanh hoặc an toàn hơn mọi cách khác.
