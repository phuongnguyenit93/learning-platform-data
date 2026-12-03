# Thông dịch, biên dịch và dùng máy ảo có thể cùng xuất hiện

## 1. Vì sao ba khái niệm này thường bị xem là loại trừ nhau?

Khi tìm hiểu cách một chương trình chạy, người học thường gặp ba mô tả: chương trình được **biên dịch**, được **thông dịch**, hoặc chạy trên **máy ảo**. Cách diễn đạt đơn giản như “ngôn ngữ A là ngôn ngữ biên dịch, ngôn ngữ B là ngôn ngữ thông dịch” dễ tạo cảm giác rằng một chương trình chỉ có thể chọn một trong ba cách.

Thực tế, ba khái niệm trả lời những câu hỏi khác nhau:

- **Biên dịch (compilation):** một thành phần chuyển đổi biểu diễn chương trình sang biểu diễn khác trước hoặc trong khi thực thi.
- **Thông dịch (interpretation):** một thành phần đọc biểu diễn chương trình và điều khiển việc thực hiện các thao tác của nó.
- **Máy ảo (virtual machine, VM):** một môi trường thực thi cung cấp mô hình máy trừu tượng hoặc môi trường tài nguyên riêng cho chương trình.

Một chương trình có thể được biên dịch từ source code sang bytecode, bytecode được máy ảo thông dịch lúc đầu, phần code chạy thường xuyên được JIT compiler chuyển thành machine code, rồi CPU thực thi machine code đó. Trong pipeline này, biên dịch, thông dịch và máy ảo cùng xuất hiện mà không mâu thuẫn.

Bài thuộc chương **Ngộ nhận thường gặp** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Vì vậy, ví dụ sẽ bao gồm application runtime, bytecode engine, database execution engine, WebAssembly runtime và các lớp máy ảo khác nhau.

Sau bài này, người học có thể:

- Phân biệt compilation, interpretation và virtual machine.
- Nhận diện các giai đoạn chuyển đổi code: build time, install time, load time và runtime.
- Giải thích pipeline source → intermediate representation → bytecode → native code.
- Hiểu cách interpreter, JIT, AOT và tiered compilation phối hợp.
- Phân biệt process/application VM với system VM do hypervisor quản lý.
- Nhận diện những ngộ nhận về “ngôn ngữ biên dịch”, “ngôn ngữ thông dịch” và hiệu năng VM.
- Phân tích trade-off về startup, throughput, portability, debugging và security.

## 2. Ba khái niệm trả lời ba câu hỏi khác nhau

| Khái niệm | Câu hỏi chính | Vai trò |
| --- | --- | --- |
| **Biên dịch** | Biểu diễn này được chuyển thành biểu diễn nào? | Chuyển đổi source, IR, bytecode hoặc machine code. |
| **Thông dịch** | Ai đọc biểu diễn và điều khiển từng thao tác? | Thực hiện semantics của chương trình thông qua một engine. |
| **Máy ảo** | Chương trình đang chạy trên mô hình máy/môi trường nào? | Cung cấp instruction model, memory model, API hoặc tài nguyên trừu tượng. |

Các khái niệm có thể kết hợp. VM có thể thông dịch bytecode, JIT compile bytecode hoặc chạy code đã AOT compile. Compiler có thể tạo code cho một VM thay vì tạo native instruction trực tiếp. Interpreter bản thân nó cũng thường là một executable native đã được biên dịch trước.

## 3. Biên dịch không nhất thiết tạo machine code

Compilation là quá trình chuyển đổi một biểu diễn chương trình sang biểu diễn khác. Đầu ra có thể là:

- Native machine code cho một CPU/OS target.
- Bytecode cho một VM.
- Intermediate representation (IR) cho compiler backend hoặc optimizer.
- Một ngôn ngữ nguồn khác qua transpilation.
- Query plan hoặc execution plan cho một engine.
- Một artifact đã được tối ưu hoặc đóng gói cho bước thực thi tiếp theo.

Vì vậy, nói “đã compile” chưa đủ để biết CPU sẽ chạy trực tiếp artifact đó. Cần hỏi compiler tạo ra loại output nào và thành phần nào sẽ thực thi output ấy.

## 4. Thông dịch không nhất thiết đọc source từng dòng

Interpreter có thể thực thi nhiều loại biểu diễn:

- Source text sau khi parse.
- Abstract syntax tree (AST).
- Bytecode hoặc instruction stream.
- Một execution plan hoặc command representation.
- Một dạng IR nội bộ.

Interpreter thường có vòng lặp lấy instruction, giải mã hoặc dispatch operation, rồi cập nhật trạng thái thực thi. Một số interpreter dùng threaded dispatch, computed-goto, register-based bytecode hoặc kỹ thuật khác để giảm chi phí.

Thông dịch không đồng nghĩa với việc chương trình không có bước compile. Source có thể được parse và compile thành bytecode trước; sau đó bytecode interpreter mới thực hiện.

## 5. Máy ảo là môi trường thực thi trừu tượng

Một VM cung cấp một mô hình máy mà chương trình có thể chạy trên đó. Mô hình có thể định nghĩa:

- Instruction set hoặc bytecode.
- Register, stack, operand hoặc execution frame.
- Memory/object model.
- Module loading và linking.
- Exception, thread và synchronization semantics.
- API hoặc host capability.

VM thường được hiện thực bằng một chương trình chạy trên OS thật. Nó có thể dùng interpreter, JIT, AOT hoặc kết hợp các cơ chế đó.

Trong bài này, “máy ảo” chủ yếu nói tới VM ở mức ứng dụng/process, như bytecode virtual machine hoặc runtime engine. System VM do hypervisor cung cấp là một khái niệm khác và được phân biệt ở phần sau.

## 6. Các chiều độc lập trong mô hình thực thi

Để tránh gộp nhầm khái niệm, hãy xem một chương trình theo nhiều chiều:

1. **Input representation:** source, AST, bytecode, IR hay native code?
2. **Transformation:** có compiler/optimizer nào chuyển đổi code không?
3. **Execution engine:** interpreter, native CPU hay kết hợp?
4. **Execution environment:** process thông thường, application VM, container hay system VM?
5. **Timing:** chuyển đổi diễn ra lúc build, install, load hay runtime?

~~~mermaid
flowchart TD
    A["Program artifact"]
    B["Representation<br/>source / IR / bytecode / native"]
    C["Transformation<br/>compiler / optimizer / translator"]
    D["Execution engine<br/>interpreter / CPU / mixed"]
    E["Environment<br/>process / application VM / system VM"]
    A --> B --> C --> D --> E
    B --> D
    C --> B
~~~

Đây là mô hình phân tích, không phải pipeline bắt buộc. Một native executable có thể bỏ qua bytecode VM; một interpreter có thể chạy trực tiếp AST; một VM có thể thực thi code đã được compile thành native.

## 7. Compilation có thể xảy ra ở nhiều thời điểm

Không phải mọi compilation đều diễn ra trước khi người dùng chạy chương trình:

- **Build-time compilation:** compiler chạy trong pipeline build và tạo artifact phân phối.
- **Install-time compilation:** installer hoặc package manager tạo code phù hợp với máy đích.
- **Load-time compilation/linking:** loader hoặc runtime chuẩn bị module, resolve symbol hoặc chuyển đổi code trước khi gọi.
- **Runtime compilation:** JIT compiler tạo machine code khi process đang chạy.
- **Background compilation:** runtime compile hoặc tối ưu code ở thread nền trong khi ứng dụng tiếp tục hoạt động.

Một ứng dụng có thể dùng nhiều thời điểm khác nhau. Ví dụ, phần lớn code được AOT compile lúc build, một số module được load và link lúc startup, còn hot method được JIT compile sau khi runtime quan sát workload.

## 8. Pipeline từ source tới CPU có thể có nhiều tầng

Một pipeline khái quát:

~~~mermaid
flowchart TD
    A["Source / configuration / query"]
    B["Parser and frontend"]
    C["Intermediate representation"]
    D["Optimization"]
    E["Bytecode / VM instruction"]
    F["Interpreter"]
    G["JIT or AOT compiler"]
    H["Native machine code"]
    I["CPU"]
    A --> B --> C --> D
    D --> E --> F --> I
    E --> G --> H --> I
    D --> G
~~~

Compiler frontend có thể parse và kiểm tra chương trình; optimizer làm việc trên IR; backend tạo bytecode hoặc machine code. Runtime có thể tiếp tục tối ưu hoặc compile lại trong lúc chạy.

## 9. Ví dụ: compile sang bytecode rồi thông dịch trên VM

Giả sử một hệ thống có compiler tạo bytecode cho một VM:

1. Developer viết source code.
2. Compiler parse source và kiểm tra semantics.
3. Compiler tạo bytecode artifact.
4. Runtime load bytecode và kiểm tra format/metadata.
5. VM interpreter đọc instruction và thực hiện.

Trong hệ thống này, chương trình đã được biên dịch, nhưng đường thực thi vẫn có thông dịch. VM là môi trường thực thi bytecode.

Đây là ví dụ trực tiếp cho thấy “biên dịch” và “thông dịch” không phải hai nhãn loại trừ nhau.

## 10. Ví dụ: JIT compiler trong VM

JIT (Just-in-Time compilation) compile một phần chương trình sang native machine code khi process đang chạy. VM có thể bắt đầu bằng interpreter hoặc baseline compiler, sau đó JIT compile các đoạn được thực thi thường xuyên.

Một đường đi thường gặp:

1. Load bytecode hoặc IR.
2. Interpreter/baseline engine thực thi ban đầu.
3. Runtime đếm số lần gọi hoặc số vòng lặp.
4. Hot code được đưa vào JIT compiler.
5. JIT tạo native code cho CPU hiện tại.
6. Runtime chuyển execution sang native code.

VM vẫn tồn tại sau khi JIT compile. Nó tiếp tục quản lý module, object, memory, exception, thread và các dịch vụ runtime khác.

## 11. Tiered compilation

Một số runtime dùng nhiều tầng compilation:

- Interpreter hoặc execution engine đơn giản để startup nhanh.
- Baseline compiler tạo native code nhanh với mức tối ưu vừa phải.
- Optimizing compiler dành nhiều thời gian hơn để tối ưu hot code.
- Deoptimization hoặc recompilation khi giả định tối ưu không còn đúng.

Mục tiêu là cân bằng startup, thời gian compile và steady-state performance. Không phải mọi function đều cần compiler tối ưu mạnh; compile mọi thứ ngay từ đầu có thể làm startup chậm và lãng phí công sức cho code ít chạy.

~~~mermaid
flowchart TD
    A["Load bytecode"]
    B["Interpret / baseline execute"]
    C{"Code becomes hot?"}
    D["Baseline native code"]
    E["Optimizing JIT"]
    F["Optimized native code"]
    G["Deopt / recompile if assumptions fail"]
    A --> B --> C
    C -->|"No"| B
    C -->|"Yes"| D --> E --> F
    F --> G
    G --> B
~~~

Sơ đồ minh họa một kiểu triển khai. Thứ tự và số tầng cụ thể phụ thuộc runtime.

## 12. AOT compilation và runtime vẫn có thể tồn tại

AOT (Ahead-of-Time compilation) tạo machine code trước khi chương trình chạy, thường trong build hoặc install stage.

Một chương trình AOT vẫn có thể cần runtime để:

- Load module và resolve dependency.
- Quản lý memory hoặc object lifetime.
- Cung cấp exception và thread services.
- Thực hiện reflection hoặc dynamic loading.
- Cấp phát native/managed resource.
- Gọi API hệ điều hành và thư viện.
- Hỗ trợ FFI hoặc plugin.

AOT chỉ mô tả thời điểm tạo machine code cho phần code được biên dịch. Nó không có nghĩa chương trình không có runtime hoặc mọi phần code đều là native.

## 13. AOT và JIT có thể cùng xuất hiện

Một ứng dụng có thể AOT compile phần lớn code để giảm startup, sau đó JIT compile một số hot path để thích nghi với CPU hoặc workload. Runtime cũng có thể dùng AOT code làm baseline và thay thế bằng optimized code khi đủ dữ liệu profile.

Một số runtime không hỗ trợ JIT trong mọi môi trường, ví dụ do policy bảo mật, sandbox hoặc nền tảng hạn chế executable memory. Khi đó có thể dùng AOT hoặc interpreter fallback.

## 14. Interpreter bản thân nó cũng thường là native program

Một interpreter không phải phép thuật chạy ngoài CPU. Interpreter thường là một chương trình native đã được compile cho OS/CPU của máy. CPU thực thi interpreter; interpreter đọc bytecode/AST và mô phỏng semantics của chương trình đích.

Do đó, có hai tầng code:

- **Interpreter implementation:** machine code chạy trực tiếp trên CPU.
- **Program representation:** source, AST hoặc bytecode mà interpreter đang xử lý.

Một interpreter có thể được viết bằng ngôn ngữ khác và được biên dịch thành native executable. Điều này không làm chương trình mà nó thực thi tự động trở thành native code.

## 15. VM không nhất thiết phải thông dịch

VM định nghĩa môi trường/instruction model; nó không bắt buộc phải dùng interpreter. Một VM có thể:

- Interpret bytecode.
- JIT compile bytecode.
- AOT compile bytecode trước khi chạy.
- Dùng native code đã được biên dịch sẵn.
- Kết hợp nhiều engine theo module hoặc theo thời điểm.

Một runtime có thể cung cấp cùng một VM abstraction nhưng thay đổi backend execution theo OS, CPU, policy hoặc cấu hình.

## 16. Interpreter có thể chạy code đã được compile trước

Trong một số hệ thống, compiler tạo bytecode hoặc execution plan; interpreter thực thi artifact đó. Một database có thể parse query, tối ưu thành plan, sau đó engine thực hiện các operator hoặc bytecode instruction.

Một runtime cũng có thể compile source thành AST/bytecode khi load, lưu cache, rồi thông dịch representation đã chuẩn bị. Vì vậy, câu “chương trình được thông dịch” không cho biết nó có hay không có compilation stage.

## 17. Transpilation cũng là một dạng chuyển đổi code

Transpiler chuyển source từ một ngôn ngữ hoặc dialect sang source/representation khác. Sau đó output vẫn cần compiler hoặc interpreter phù hợp.

Ví dụ khái quát:

1. Source A được transpile thành source B.
2. Runtime/compiler của B parse hoặc compile output.
3. Bytecode hoặc native code được tạo.
4. Interpreter, VM hoặc CPU thực thi kết quả.

Transpilation không phải execution engine. Nó là một bước chuyển đổi trong pipeline.

## 18. Runtime có thể compile và tối ưu dựa trên hành vi thực tế

Một runtime động có thể quan sát:

- Function nào được gọi thường xuyên.
- Kiểu dữ liệu thực tế xuất hiện.
- Branch nào thường được chọn.
- Object allocation và lifetime.
- Loop hotness.
- Call target và inline opportunity.

JIT có thể dùng thông tin đó để specialization, inlining hoặc loại bỏ một số kiểm tra dựa trên giả định. Runtime phải theo dõi giả định; nếu chúng không còn đúng, có thể deoptimize và quay lại execution path tổng quát hơn.

Đây là một ví dụ về việc compilation, interpretation và runtime adaptation cùng tham gia một process.

## 19. Deoptimization không phải compile thất bại

Optimizing JIT đôi khi tạo code dựa trên giả định như “call target này thường là một type” hoặc “branch này hiếm khi xảy ra”. Nếu giả định bị phá vỡ, runtime có thể:

- Thoát khỏi optimized code.
- Khôi phục execution state.
- Chuyển về interpreter hoặc baseline code.
- Ghi nhận profile mới.
- Compile lại với giả định khác.

Deoptimization là cơ chế bảo toàn semantics khi code tối ưu không còn áp dụng. Nó có thể tạo latency spike hoặc làm performance dao động nếu xảy ra thường xuyên, nhưng không nhất thiết là lỗi correctness.

## 20. Ví dụ từ các runtime phổ biến

Các hệ sinh thái minh họa những cách kết hợp khác nhau:

| Runtime family | Một pipeline thường gặp | Điều cần nhớ |
| --- | --- | --- |
| JVM-based runtime | Source → class bytecode → VM interpreter/baseline → JIT native code. | Bytecode được compile trước; hot code có thể được JIT. |
| .NET runtime | Source → IL/metadata → runtime execution, JIT hoặc AOT tùy cấu hình. | IL, native code và runtime services có thể cùng tồn tại. |
| JavaScript engine | Source → parse/bytecode hoặc IR → interpreter/baseline/JIT tiers. | Engine có thể thay đổi chiến lược trong lúc chạy. |
| Python interpreter | Source → code object/bytecode → interpreter; implementation khác có thể dùng thêm JIT. | Bytecode không đồng nghĩa native executable. |
| WebAssembly engine | Wasm module → validation → interpreter/JIT/AOT backend. | Host imports và runtime feature vẫn cần tương thích. |
| Database engine | Query text → parse/plan → operator/bytecode/native execution. | Query engine cũng có compilation và interpretation stages. |

Đây là các pipeline tiêu biểu, không phải mô tả bất biến cho mọi phiên bản hoặc mọi implementation. Một runtime có thể đổi backend, thêm JIT/AOT hoặc dùng cấu hình khác.

## 21. Database query: ví dụ ngoài ngôn ngữ lập trình ứng dụng

Database engine cho thấy mô hình này không giới hạn ở compiler của ngôn ngữ:

1. Nhận query text hoặc request.
2. Parse thành syntax/semantic representation.
3. Tạo và tối ưu query plan.
4. Thực thi plan bằng operator engine hoặc bytecode VM.
5. Một số engine có thể JIT compile phần expression hoặc operator.
6. CPU thực thi native code hoặc engine loop.

Query được “compile” thành plan nhưng vẫn được một runtime engine thực thi. Một số hệ thống dùng vectorized execution, interpreter hoặc JIT tùy loại operator và workload.

## 22. WebAssembly: format trung gian, VM và nhiều backend

WebAssembly module có một format instruction được định nghĩa rõ. Runtime có thể validate module rồi:

- Interpret instruction.
- JIT compile sang native code.
- AOT compile trước hoặc trong lúc cài đặt.

Host vẫn cung cấp memory/resource limits, imports và API như WASI hoặc host function. Cùng một module có thể chạy trên nhiều architecture nếu runtime tương thích, nhưng không có nghĩa mọi host đều cung cấp cùng capability.

## 23. Phân biệt application VM và system VM

Từ “máy ảo” có ít nhất hai cách dùng phổ biến:

| Loại | Mô hình | Ví dụ mục đích |
| --- | --- | --- |
| **Application/process VM** | Cung cấp instruction/runtime model cho một chương trình hoặc module. | Chạy bytecode, managed code hoặc Wasm module. |
| **System VM** | Mô phỏng/cung cấp một máy tính ảo gồm CPU, memory và device cho guest OS. | Chạy một hệ điều hành guest qua hypervisor. |

Application VM có thể nằm trong một process OS thông thường. System VM thường chạy dưới hypervisor hoặc virtualization platform và guest OS quản lý process riêng của nó.

Không nên dùng hai nghĩa này thay thế nhau. Một Java-like VM không phải một guest computer; một VM do hypervisor tạo không nhất thiết hiểu bytecode của application runtime.

## 24. Container không phải VM theo nghĩa system virtualization

Container thường cô lập process bằng namespace, cgroup, filesystem view, capability và policy của kernel. Container image đóng gói application cùng userspace dependency, nhưng container thường chia sẻ kernel host.

System VM cung cấp môi trường guest với kernel riêng. Container và VM đều giúp triển khai/isolate workload, nhưng nằm ở lớp khác nhau:

- Application VM: trừu tượng hóa execution model của chương trình.
- Container: đóng gói và cô lập process/userspace bằng OS facilities.
- System VM: cung cấp máy ảo cho guest OS.

Một ứng dụng chạy trong container vẫn có thể dùng application VM bên trong. Nếu container chạy trong system VM, cả ba lớp có thể cùng xuất hiện.

~~~mermaid
flowchart TD
    A["Physical host"]
    B["Hypervisor"]
    C["Guest OS / system VM"]
    D["Container runtime / container"]
    E["Application process"]
    F["Application VM / interpreter"]
    G["Program bytecode or module"]
    A --> B --> C --> D --> E --> F --> G
~~~

Đây là một cấu trúc lồng nhau có thể gặp, không phải yêu cầu bắt buộc. Có thể chạy application trực tiếp trên OS, hoặc dùng container mà không có system VM.

## 25. “Ngôn ngữ biên dịch” và “ngôn ngữ thông dịch” là cách nói rút gọn

Một ngôn ngữ thường có nhiều implementation và execution strategy. Cùng một source language có thể:

- Compile trực tiếp sang native code.
- Compile sang bytecode rồi chạy trên VM.
- Parse thành AST và interpret.
- Dùng JIT.
- Dùng AOT.
- Kết hợp nhiều chiến lược.

Vì vậy, cách nói “ngôn ngữ này là compiled” thường đang nói về một implementation/toolchain phổ biến, không phải một quy luật bắt buộc do cú pháp ngôn ngữ quyết định.

## 26. “Thông dịch” không có nghĩa là chậm trong mọi trường hợp

Interpreter thường có chi phí dispatch và xử lý instruction, nhưng hiệu năng thực tế phụ thuộc:

- Mức tối ưu của interpreter.
- Biểu diễn bytecode và dispatch strategy.
- Workload có nhiều native library call hay không.
- Cache locality và allocation behavior.
- Runtime có JIT/AOT backend không.
- Startup và steady-state có được tính riêng không.

Một interpreter tối ưu có thể đủ nhanh cho workload cụ thể; một chương trình native cũng có thể chậm do algorithm, I/O, lock hoặc memory access. Không thể xếp hạng hiệu năng chỉ dựa trên nhãn “interpreted” hoặc “compiled”.

## 27. “Máy ảo luôn chậm hơn chạy native”

VM có thể thêm abstraction và runtime management, nhưng có thể dùng JIT/AOT để tạo machine code. Một optimizing JIT có profile thực tế và có thể specialization code theo CPU/workload.

VM cũng có thể giảm một số chi phí khác nhờ memory management, optimized libraries, adaptive compilation hoặc efficient dispatch. Ngược lại, VM startup, warm-up, GC, checks và runtime services có thể tạo overhead.

So sánh phải dùng workload, runtime version, warm-up, compiler flags và môi trường tương đương. “Native” cũng không phải một mức tối ưu duy nhất.

## 28. Vì sao có nhiều execution strategy?

Các strategy tối ưu cho mục tiêu khác nhau:

| Strategy | Điểm mạnh | Chi phí/giới hạn |
| --- | --- | --- |
| Interpretation | Khởi động đơn giản, linh hoạt, dễ hỗ trợ dynamic behavior. | Dispatch overhead và runtime checks có thể tăng. |
| Bytecode VM | Artifact tương đối portable, có verifier/runtime services. | Cần runtime tương thích; có abstraction cost. |
| JIT | Tối ưu theo CPU và hành vi thực tế. | Warm-up, compile CPU/memory và code cache. |
| AOT | Giảm compile work lúc chạy, startup có thể nhanh. | Target-specific, dynamic behavior có thể bị giới hạn. |
| Hybrid/tiered | Cân bằng startup và steady-state. | Phức tạp hơn, performance có thể thay đổi theo phase. |

Không có strategy tốt nhất cho mọi sản phẩm. Runtime designer chọn theo startup, throughput, portability, memory, security policy và deployment model.

## 29. Startup, warm-up và steady-state

Một runtime hybrid có thể có nhiều phase:

- **Startup:** load runtime, parse/verify module, resolve dependency.
- **Initial execution:** interpret hoặc chạy baseline code.
- **Warm-up:** thu thập profile và compile hot code.
- **Steady-state:** phần lớn hot path chạy native optimized code.
- **Adaptation:** deoptimization hoặc recompilation khi workload thay đổi.

Nếu benchmark chỉ chạy vài mili giây, kết quả có thể phản ánh startup/interpreter phase chứ không phải steady-state. Nếu ứng dụng thực tế chạy ngắn rồi thoát, warm-up cost lại rất quan trọng.

## 30. Portability và target compatibility

Bytecode hoặc IR có thể giảm ràng buộc trực tiếp với ISA, nhưng vẫn phụ thuộc:

- Runtime implementation và version.
- Bytecode/IR version.
- Host API/imports.
- Native library/FFI dependency.
- OS service và permission.
- CPU feature nếu runtime dùng native backend hoặc extension.

JIT runtime có thể compile cùng bytecode thành machine code khác nhau trên từng CPU. Điều đó tăng portability của artifact trung gian, nhưng không biến native dependency hoặc platform API thành portable tự động.

## 31. Debugging và profiling trong pipeline hybrid

Một stack có thể chứa:

- Interpreter frames.
- JIT-compiled frames.
- AOT/native frames.
- Runtime helper/GC frames.
- FFI/native library frames.

Debugger cần symbol và metadata tương ứng. JIT code có thể được tạo động nên cần method/code map; AOT/native module cần symbol đúng build. Source line có thể bị ảnh hưởng bởi inlining, optimization và deoptimization.

Khi profiling, cần phân biệt thời gian compile, interpreter dispatch, runtime service, native code và I/O. Một CPU profile chỉ thấy JIT code không có nghĩa runtime không còn tham gia; runtime vẫn quản lý execution và memory.

## 32. Security: VM không tự động là sandbox hoàn chỉnh

VM có thể cung cấp verifier, memory model hoặc API boundary, nhưng mức bảo vệ phụ thuộc implementation và host capability:

- Module có thể chỉ được gọi các host function được cấp.
- Native extension trong cùng process có thể vượt qua managed checks.
- JIT cần quản lý executable memory và code integrity.
- Runtime có thể có vulnerability hoặc cấu hình sai.
- Process/OS sandbox có thể cần để giới hạn filesystem, network và syscall.

Không nên suy luận “chạy trên VM” đồng nghĩa “code không thể truy cập tài nguyên ngoài”. Cần xem host API, process identity, capability và OS isolation.

## 33. Memory management trong interpreter, VM và native code

Runtime có thể quản lý object theo garbage collection, reference counting, region/arena hoặc explicit allocation. Nhưng native code hoặc external resource có thể có lifetime riêng.

Một VM không nhất thiết dùng GC; một native application cũng có thể dùng GC library. Cách quản lý memory là một quyết định runtime/implementation, không phải hệ quả bắt buộc của việc compile hay interpret.

Khi có FFI, cần xác định rõ ownership, pinning, lifetime và cách truyền pointer/handle giữa managed và native side.

## 34. Khi nào nên chọn interpreter, JIT, AOT hoặc hybrid?

Một số câu hỏi thiết kế:

- Cần startup nhanh hay throughput dài hạn?
- Workload có lặp lại đủ để JIT amortize compile cost không?
- Có cần chạy trên nhiều ISA/OS không?
- Runtime có được phép tạo executable memory không?
- Memory budget dành cho code cache/profile là bao nhiêu?
- Có cần dynamic loading, reflection hoặc plugin không?
- Build/install có thể tạo artifact theo target không?
- Debugging, signing và supply-chain requirements ra sao?

Ví dụ, một command-line tool chạy vài giây có thể ưu tiên AOT hoặc interpreter nhẹ. Một server chạy liên tục có thể hưởng lợi từ tiered JIT. Một sandbox chạy module từ nhiều host có thể dùng portable bytecode với host capability được giới hạn.

## 35. Chẩn đoán một chương trình đang dùng cơ chế nào

Để hiểu pipeline thực tế, hãy tìm bằng chứng:

| Câu hỏi | Dấu hiệu cần xem |
| --- | --- |
| Artifact đầu vào là gì? | Source, bytecode, IR, executable hay package. |
| Có compilation stage không? | Build log, compiler output, install cache, JIT events. |
| Output của compiler là gì? | File format, bytecode version, machine architecture. |
| Ai thực thi artifact? | Interpreter, VM, OS loader hay CPU trực tiếp. |
| Có JIT/AOT không? | Runtime config, generated code, code cache và compilation events. |
| VM thuộc lớp nào? | Application VM, container hay system VM/hypervisor. |
| Runtime quản lý gì? | Module, memory, thread, exception, GC, FFI và host API. |
| Khi nào compile? | Build, install, load, startup, hot path hoặc background. |
| Có fallback không? | Interpreter fallback, baseline code hoặc compatibility mode. |

Không nên suy luận execution model chỉ từ phần mở rộng file hoặc tên ngôn ngữ. Cần kiểm tra runtime/toolchain và artifact thực tế.

## 36. Những nhầm lẫn thường gặp

**“Biên dịch và thông dịch loại trừ nhau.”** Không. Compiler có thể tạo bytecode, rồi interpreter thực thi bytecode đó.

**“Biên dịch luôn tạo native machine code.”** Không. Compiler có thể tạo IR, bytecode, query plan hoặc source khác.

**“Thông dịch nghĩa là đọc source từng dòng.”** Không. Interpreter có thể chạy AST, bytecode hoặc execution plan đã được chuẩn bị trước.

**“Máy ảo bắt buộc phải thông dịch.”** Không. VM có thể dùng JIT, AOT hoặc native code đã compile.

**“Đã AOT compile thì không cần runtime.”** Không. Module loading, memory, thread, exception, I/O và dependency vẫn có thể cần runtime services.

**“Interpreter không có compilation stage.”** Không. Source có thể được parse/compile thành bytecode trước khi interpreter thực thi.

**“Interpreter bản thân không phải native code.”** Không. Interpreter implementation thường là executable native chạy trên CPU.

**“Một ngôn ngữ chỉ có một execution strategy.”** Không. Nhiều implementation có thể dùng interpreter, JIT, AOT hoặc hybrid.

**“VM luôn chậm hơn native.”** Không. JIT/AOT có thể tạo native code; hiệu năng phụ thuộc workload và runtime.

**“Application VM và system VM là một.”** Không. Một bên cung cấp execution model cho chương trình; bên kia cung cấp máy ảo cho guest OS.

**“Container là máy ảo có kernel riêng.”** Không. Container thường chia sẻ kernel host; nó không thay thế application VM hoặc system VM.

**“Chạy trên VM là tự động an toàn.”** Không. Security phụ thuộc verifier, host API, capability, process identity và OS sandbox.

## 37. Tình huống tự kiểm tra

**Tình huống A — Bytecode interpreter.** Compiler tạo bytecode, VM interpreter đọc bytecode. Pipeline có cả compilation và interpretation không? **Có.** Compilation tạo representation; interpretation thực thi representation đó.

**Tình huống B — JIT.** Runtime ban đầu interpret một method, sau đó compile method thành native code. VM có biến mất không? **Không.** VM/runtime vẫn quản lý module, memory, exception, thread và code lifecycle.

**Tình huống C — AOT.** Ứng dụng được AOT compile nhưng vẫn dùng garbage collector và module loader. Có mâu thuẫn không? **Không.** AOT chỉ nói về thời điểm tạo machine code; runtime services vẫn có thể tồn tại.

**Tình huống D — Interpreter implementation.** Một interpreter được build thành native executable. Chương trình bytecode mà nó chạy có tự trở thành native binary không? **Không.** Interpreter là native; input representation vẫn là bytecode.

**Tình huống E — VM backend.** Một VM có thể chạy bytecode bằng interpreter trên thiết bị này và JIT trên thiết bị khác không? **Có**, nếu cả hai backend giữ đúng semantics của VM.

**Tình huống F — System VM.** Một guest OS chạy trong hypervisor và trong guest có application VM chạy bytecode. Có thể có cả hai loại VM cùng lúc không? **Có.** Chúng ở hai lớp trừu tượng khác nhau.

**Tình huống G — Container.** Một container chứa runtime interpreter và chạy trong system VM. Có bao nhiêu lớp khái niệm? **Có container/process isolation, application runtime/VM và system VM; chúng phục vụ mục đích khác nhau.**

**Tình huống H — Database.** Query được parse và tối ưu thành execution plan rồi operator engine thực thi. Có thể gọi đây là compile stage kết hợp execution engine không? **Có.** Compilation ở đây tạo plan; engine thực thi plan.

**Tình huống I — Performance.** Một benchmark ngắn cho thấy interpreter chậm hơn JIT, nhưng workload production chỉ chạy vài giây. Cần đo thêm gì? **Startup, warm-up và compile cost**, vì JIT có thể chưa amortize được chi phí.

**Tình huống J — Portability.** Bytecode chạy được trên hai CPU nhưng một host thiếu native library mà module import. Có portable hoàn toàn không? **Không.** Format portable không bảo đảm host API và dependency tương thích.

**Tình huống K — Deoptimization.** JIT quay lại interpreter khi giả định type không còn đúng. Có phải runtime bị crash không? **Không.** Đây có thể là cơ chế bảo toàn semantics và tiếp tục thực thi đúng.

**Tình huống L — Security.** Module chạy trong VM nhưng host cung cấp function cho phép đọc mọi file. Có thể kết luận module bị giới hạn an toàn không? **Không.** Host capability quá rộng; cần policy và OS isolation phù hợp.

## 38. Ghi nhớ

Biên dịch, thông dịch và máy ảo không phải ba lựa chọn loại trừ nhau. Biên dịch là chuyển đổi representation; thông dịch là cách engine thực thi representation; VM là môi trường/mô hình máy trừu tượng. Compiler có thể tạo bytecode, interpreter có thể thực thi bytecode trên VM, JIT có thể compile hot code thành native machine code, còn AOT có thể tạo native code trước khi process chạy. Một runtime hybrid có thể dùng tất cả những cơ chế này ở các phase khác nhau.

Khi phân tích một chương trình, hãy hỏi artifact đầu vào là gì, compiler tạo ra gì, engine nào thực thi, VM thuộc lớp nào và compilation diễn ra lúc nào. Phân biệt application VM với system VM, container và native process. Đánh giá performance cần tách startup, warm-up và steady-state; đánh giá portability cần xét runtime, API và dependency; đánh giá security cần xét host capability và OS isolation. Mô tả execution model bằng pipeline thực tế sẽ chính xác hơn việc gắn nhãn một chương trình hoặc ngôn ngữ là “chỉ biên dịch”, “chỉ thông dịch” hay “chỉ chạy trên máy ảo”.
