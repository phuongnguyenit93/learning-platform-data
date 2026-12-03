# Một ngôn ngữ không nhất thiết chỉ có một mô hình runtime

Khi học một ngôn ngữ lập trình, người học thường thấy một công cụ hoặc môi trường quen thuộc: một compiler, một interpreter, một virtual machine hoặc một bộ runtime được cài trên máy. Từ trải nghiệm đó, dễ hình thành suy nghĩ rằng mỗi ngôn ngữ chỉ có đúng một runtime và chương trình của ngôn ngữ ấy phải chạy theo một cách cố định. Thực tế rộng hơn nhiều: cùng một ngôn ngữ có thể có nhiều implementation, nhiều engine và nhiều cách thực thi; ngược lại, một runtime có thể hỗ trợ nhiều ngôn ngữ khác nhau.

Cần phân biệt **ngôn ngữ**, **implementation**, **execution model**, **runtime engine**, **runtime environment** và **host platform**. Ngôn ngữ mô tả cú pháp và semantics mà chương trình cần tuân theo. Implementation hiện thực ngôn ngữ. Execution model mô tả cách code được chuyển thành và thực thi dưới dạng instruction hoặc operation. Runtime environment cung cấp các dịch vụ cần thiết khi chương trình chạy, như loader, thư viện, memory management, scheduling và host API. Host platform cung cấp OS, kernel, CPU, filesystem, network và tài nguyên hệ thống.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là môi trường thực thi của chương trình và phần mềm nói chung, không thuộc riêng một language nào. Bài này dùng ví dụ từ nhiều hệ sinh thái để làm rõ khái niệm, nhưng mục tiêu là hiểu nguyên tắc tổng quát: tên ngôn ngữ không quyết định duy nhất cách chương trình được thực thi, và tên runtime cũng không nhất thiết chỉ gắn với một ngôn ngữ.

## 1. Ngôn ngữ và runtime là hai khái niệm khác nhau

### 1.1. Ngôn ngữ mô tả chương trình

Một ngôn ngữ lập trình thường định nghĩa hoặc quy ước:

- Cú pháp và cấu trúc chương trình.
- Ý nghĩa của biểu thức và câu lệnh.
- Kiểu dữ liệu và quy tắc chuyển đổi.
- Quy tắc phạm vi, tên và lifetime theo mô hình của ngôn ngữ.
- Hành vi của function, module và exception.
- Một phần hoặc toàn bộ thư viện chuẩn.
- Các yêu cầu đối với execution environment, tùy đặc tả.

Ngôn ngữ giúp người viết mô tả computation. Bản thân tên ngôn ngữ không nói đầy đủ executable sẽ được chạy bằng interpreter, VM, JIT, AOT compiler hay native execution environment nào.

### 1.2. Runtime cung cấp môi trường thực thi

Runtime là tập thành phần và dịch vụ giúp chương trình thực hiện công việc khi chạy. Tùy hệ thống, runtime có thể gồm:

- Loader và cơ chế nạp executable/module.
- Interpreter, virtual machine hoặc execution engine.
- Runtime libraries.
- Memory allocator, garbage collector hoặc cơ chế lifetime.
- Thread/task scheduler và synchronization services.
- Exception, signal hoặc error support.
- Dynamic linking và native interface.
- File, network, clock, process và host APIs.
- JIT compiler, code cache hoặc profiling subsystem.

Không phải runtime nào cũng có đủ mọi thành phần. Một chương trình native nhỏ có thể dựa chủ yếu vào OS loader và thư viện hệ thống; một managed runtime có thể cung cấp nhiều dịch vụ hơn trong process.

### 1.3. Runtime không đồng nghĩa compiler

Compiler biến đổi source hoặc intermediate representation thành một dạng artifact khác. Runtime chịu trách nhiệm thực thi artifact và cung cấp các dịch vụ cần khi chạy.

Một hệ thống có thể có compiler mà không cần một VM chuyên biệt; một runtime có thể chạy bytecode được tạo từ nhiều compiler; một runtime có thể vừa interpret vừa JIT compile.

### 1.4. Runtime không đồng nghĩa operating system

OS cung cấp kernel, process, memory, filesystem, network và quyền hệ thống. Runtime chạy trên hoặc tích hợp với các dịch vụ đó. Một số runtime có thể được nhúng vào OS hoặc thiết bị, nhưng runtime và OS vẫn là những lớp khái niệm khác nhau.

### 1.5. Runtime không đồng nghĩa host application

Host application là chương trình chứa hoặc nhúng một runtime hay engine. Ví dụ, một ứng dụng có thể nhúng scripting engine để chạy script. Host application cung cấp API riêng; engine thực thi code; OS quản lý process và tài nguyên.

## 2. Những lớp cần phân biệt

### 2.1. Language specification

Language specification mô tả các quy tắc của ngôn ngữ. Đặc tả có thể xác định semantics, type behavior, evaluation order, memory model hoặc library contract ở mức nhất định.

Đặc tả thường không bắt buộc chỉ một implementation duy nhất. Nhiều implementation có thể tuân thủ cùng đặc tả nhưng khác compiler, engine, GC, JIT hoặc cách tích hợp host.

### 2.2. Language implementation

Implementation là một sản phẩm hoặc hệ thống hiện thực ngôn ngữ. Nó có thể bao gồm compiler, interpreter, standard library, package tools, debugger và runtime support.

Hai implementation của cùng ngôn ngữ có thể khác:

- Cách parse và compile.
- Cách biểu diễn object.
- Memory management.
- Threading và concurrency.
- JIT/AOT strategy.
- Native extension interface.
- Tập thư viện và mức tương thích.

### 2.3. Execution engine

Execution engine là thành phần trực tiếp thực hiện code hoặc instruction. Nó có thể là interpreter, bytecode VM, native CPU execution, JIT-generated code engine hoặc tổ hợp nhiều cơ chế.

### 2.4. Runtime environment

Runtime environment rộng hơn engine. Nó có thể bao gồm engine, thư viện, loader, host APIs, configuration và các dịch vụ hỗ trợ process.

### 2.5. Host platform

Host platform là nền tảng nơi runtime hoạt động: OS, kernel, CPU architecture, ABI, device, filesystem, network, container hoặc VM. Cùng runtime có thể hoạt động khác nhau trên host khác nhau nếu capability hoặc configuration khác.

### 2.6. Runtime model

Runtime model mô tả cách một chương trình được biểu diễn và thực thi cùng những dịch vụ nền tảng mà nó dựa vào. Ví dụ:

- Interpreter thực thi source hoặc instruction trung gian.
- Bytecode VM thực thi instruction của một virtual machine.
- JIT runtime biên dịch một phần code trong lúc chạy.
- AOT/native model tạo machine code trước khi triển khai.
- Hybrid runtime kết hợp interpreter, JIT, AOT và cache.

Một runtime product cụ thể có thể hỗ trợ nhiều model hoặc nhiều chế độ trong cùng một process.

## 3. Cùng một ngôn ngữ có thể có nhiều implementation

### 3.1. Đặc tả chung, cách hiện thực khác nhau

Nếu một ngôn ngữ có đặc tả hoặc semantics được chia sẻ, nhiều nhóm có thể xây dựng implementation khác nhau. Mỗi implementation có thể chọn compiler, execution engine, memory model implementation và host integration riêng, miễn đáp ứng contract mà nó tuyên bố hỗ trợ.

Điều này giống như nhiều trình duyệt cùng hỗ trợ một chuẩn web nhưng dùng engine khác nhau. Người dùng vẫn viết cùng một loại nội dung, còn cách engine xử lý bên trong có thể khác.

### 3.2. Tính tương thích không tự động hoàn toàn

Hai implementation cùng mang tên một ngôn ngữ không có nghĩa mọi chương trình đều chạy giống hệt. Khác biệt có thể xuất hiện ở:

- Phiên bản ngôn ngữ được hỗ trợ.
- Standard library hoặc module có sẵn.
- Extension/native API.
- Undefined, implementation-defined hoặc implementation-specific behavior.
- Threading và scheduling semantics.
- Floating-point hoặc platform behavior.
- Performance và resource usage.
- Tooling, debugger và deployment format.

Khi chuyển implementation, cần xác định phần nào thuộc language contract và phần nào phụ thuộc implementation cụ thể.

### 3.3. Một implementation có thể thay đổi execution model theo cấu hình

Không chỉ giữa các implementation mới có khác biệt. Cùng một runtime có thể chạy ở interpreter mode, bật/tắt JIT, dùng tiered compilation hoặc tạo native image. Cấu hình, target và workload có thể làm execution model thay đổi.

### 3.4. Implementation có vòng đời riêng

Mỗi implementation có lịch phát hành, mức hỗ trợ, security patch, compatibility policy và roadmap riêng. Việc một ngôn ngữ có nhiều implementation tạo lựa chọn, nhưng cũng yêu cầu kiểm tra support status và ecosystem.

## 4. Một ngôn ngữ có thể dùng nhiều execution model

### 4.1. Interpreted execution

Interpreter đọc source hoặc một dạng biểu diễn trung gian rồi thực hiện operation theo logic của interpreter.

Đặc điểm thường gặp:

- Có thể chạy mà không cần tạo native executable trước.
- Có thể thuận tiện cho tương tác và phát triển.
- Có interpreter overhead trong một số workload.
- Có thể hỗ trợ dynamic behavior linh hoạt.

Interpreter không nhất thiết chậm trong mọi trường hợp; hiệu năng phụ thuộc implementation, workload, native library và các tối ưu khác.

### 4.2. Bytecode virtual machine

Compiler có thể chuyển source thành bytecode hoặc intermediate instruction. VM đọc và thực thi instruction đó.

Bytecode giúp tách source khỏi machine code cụ thể ở một mức độ, nhưng runtime vẫn cần tương thích với bytecode format, metadata, library và host platform.

### 4.3. Just-in-time compilation

JIT compiler biên dịch code hoặc phần code được chọn thành native machine code trong lúc chạy. Runtime có thể dùng profiling để xác định hot path, tạo optimized code rồi thay thế hoặc nâng cấp code version.

JIT có thể cải thiện throughput của workload dài hạn nhưng cần warm-up, code cache và chi phí compile; startup hoặc workload ngắn có thể có trade-off khác.

### 4.4. Ahead-of-time compilation

AOT compiler tạo machine code hoặc artifact thực thi trước khi chương trình được chạy. Điều này có thể giảm công việc compile lúc startup hoặc giúp triển khai không cần compiler/JIT đầy đủ.

AOT không đồng nghĩa chương trình không cần runtime support. Nó vẫn có thể cần startup code, memory allocator, GC, exception support, dynamic loader, OS services hoặc thư viện runtime.

### 4.5. Native compilation

Native compilation tạo code phù hợp với target architecture/ABI. Artifact thường được OS loader nạp và CPU thực thi.

Một chương trình native vẫn có thể phụ thuộc C runtime, C++ standard library, dynamic libraries, thread library, unwinder hoặc runtime support do compiler thêm vào.

### 4.6. Transpilation

Transpiler chuyển code từ một ngôn ngữ hoặc dialect sang ngôn ngữ/format khác. Artifact cuối có thể được chạy bởi runtime của target language hoặc host platform.

Transpilation không tự tạo một runtime độc lập; nó chuyển trách nhiệm thực thi sang target environment, trừ khi output kèm runtime support riêng.

### 4.7. Hybrid execution

Một runtime có thể bắt đầu bằng interpreter, compile một số method bằng JIT, dùng AOT code có sẵn và quay lại interpreter khi cần. Các chế độ này có thể phối hợp trong cùng một chương trình.

### 4.8. Các model không loại trừ nhau

Các thuật ngữ interpreter, VM, JIT, AOT và native thường mô tả những khía cạnh khác nhau:

- VM mô tả abstraction/môi trường instruction.
- Interpreter và JIT mô tả cách thực thi hoặc biên dịch instruction.
- AOT và JIT mô tả thời điểm tạo machine code.
- Native mô tả artifact/code chạy trên CPU/OS target.

Một VM có thể vừa interpret bytecode vừa JIT compile; một native executable có thể chứa interpreter hoặc runtime VM bên trong.

## 5. Một runtime có thể hỗ trợ nhiều ngôn ngữ

### 5.1. Runtime như nền tảng thực thi chung

Một runtime có thể định nghĩa bytecode, object model, memory management, calling convention hoặc host APIs mà nhiều ngôn ngữ cùng target.

Compiler của từng ngôn ngữ chuyển source sang dạng mà runtime hiểu. Runtime không nhất thiết quan tâm source ban đầu được viết bằng ngôn ngữ nào, miễn artifact tuân theo contract.

### 5.2. Nhiều frontend, một execution environment

~~~text
Language A source -- compiler A --+
                                  |
Language B source -- compiler B --+--> Common runtime / VM
                                  |       |
Language C source -- compiler C --+       v
                                      Host OS / CPU
~~~

Mô hình này có thể cho phép code từ nhiều ngôn ngữ tương tác qua object model, library hoặc ABI chung.

### 5.3. Ví dụ JVM

Java Virtual Machine là một runtime/VM specification và execution environment được nhiều ngôn ngữ target. Java, Kotlin, Scala, Clojure và một số ngôn ngữ khác có compiler hoặc toolchain tạo bytecode chạy trên JVM.

Các ngôn ngữ đó không vì thế trở thành cùng một ngôn ngữ. Chúng có syntax, type system, semantics và tooling riêng, nhưng có thể dùng chung một phần runtime services và thư viện JVM.

### 5.4. Ví dụ .NET CLR

.NET runtime cung cấp execution environment cho các language/toolchain như C#, F# và Visual Basic .NET. Các compiler khác nhau có thể tạo intermediate language và metadata theo contract .NET.

Khả năng tương tác phụ thuộc type system, metadata, language feature và library API; không phải mọi tính năng của ngôn ngữ đều tự động chuyển đổi hoàn hảo giữa nhau.

### 5.5. Ví dụ BEAM

BEAM là execution environment được dùng trong hệ sinh thái Erlang và Elixir, cùng một số ngôn ngữ khác. Các ngôn ngữ có thể tận dụng process model, scheduler và runtime services của BEAM nếu compiler/runtime integration tuân thủ contract tương ứng.

### 5.6. Ví dụ WebAssembly runtime

WebAssembly là một portable instruction format và execution target, không phải một source language duy nhất. Nhiều toolchain từ C, C++, Rust, Go và các ngôn ngữ khác có thể tạo WebAssembly module.

Wasm runtime thực thi module theo instruction và host interface được cấp. Module vẫn cần host functions, WASI hoặc API tương ứng nếu muốn truy cập filesystem, network hay clock.

### 5.7. Shared runtime không đồng nghĩa shared semantics

Nhiều ngôn ngữ dùng chung runtime không có nghĩa chúng có cùng:

- Type system.
- Exception model.
- Memory/lifetime semantics ở source level.
- Concurrency model.
- Standard library.
- Package manager.
- Build workflow.

Runtime cung cấp contract thực thi chung; compiler và language implementation chịu trách nhiệm ánh xạ semantics của từng ngôn ngữ sang contract đó.

## 6. Ví dụ: cùng một ngôn ngữ, nhiều runtime hoặc engine

### 6.1. Java và các JVM implementation

Java bytecode có thể được chạy trên nhiều JVM implementation. HotSpot và OpenJ9 là những ví dụ về implementation khác nhau của JVM. Chúng có thể khác về JIT, GC, memory footprint, startup, diagnostics và tuning.

Một chương trình Java tương thích với các API và bytecode contract được hỗ trợ có thể chạy trên nhiều JVM, nhưng hiệu năng và một số behavior phụ thuộc implementation/version/configuration.

GraalVM cũng cung cấp môi trường chạy Java và các ngôn ngữ khác trong hệ sinh thái của nó; Native Image là một chế độ AOT tạo executable native với tập runtime support và trade-off khác với chạy trên JVM thông thường.

### 6.2. JavaScript và nhiều engine

JavaScript được thực thi bởi nhiều engine, ví dụ V8, SpiderMonkey và JavaScriptCore. Các engine có parser, interpreter, JIT, GC và optimization strategy riêng.

Một engine cũng có thể được nhúng vào nhiều host. Ví dụ, cùng một engine có thể xuất hiện trong browser hoặc server-side runtime, nhưng các host APIs mà chương trình nhìn thấy có thể khác nhau.

### 6.3. JavaScript engine khác JavaScript host runtime

Engine thực thi JavaScript language semantics. Host runtime bổ sung môi trường xung quanh:

- Browser cung cấp DOM, rendering, event loop và web APIs.
- Server-side host có thể cung cấp filesystem, process, networking và module APIs.
- Embedded host có thể chỉ expose một tập API nhỏ do ứng dụng chủ quản định nghĩa.

Vì vậy, hai môi trường dùng cùng engine vẫn có thể không tương thích ở mức application nếu host API khác nhau.

### 6.4. Python và nhiều implementation

Python có nhiều implementation, ví dụ CPython, PyPy, GraalPy, Jython và IronPython. Chúng có thể khác về interpreter/JIT strategy, host integration, native extension compatibility và mức hỗ trợ phiên bản.

Một package phụ thuộc C extension dành cho CPython không mặc nhiên chạy trên mọi implementation Python. Tương thích ngôn ngữ ở mức source không bảo đảm tương thích native extension hoặc ABI.

### 6.5. Ruby và nhiều implementation

Ruby có các implementation như CRuby/MRI, JRuby và TruffleRuby. Chúng có thể khác execution engine, JIT, threading integration và extension interface.

Một ứng dụng Ruby dùng API chuẩn có thể dễ chuyển hơn ứng dụng phụ thuộc native extension hoặc behavior riêng của implementation.

### 6.6. C và C++ trên nhiều runtime environment

C/C++ thường được biên dịch thành native code, nhưng môi trường chạy vẫn có nhiều thành phần:

- OS loader và ABI.
- C runtime library.
- C++ standard library.
- Compiler runtime support.
- Threading, unwinding và exception support.
- Dynamic libraries và system APIs.

Trên các hệ điều hành hoặc toolchain khác nhau, chương trình có thể liên kết với runtime library khác nhau, ví dụ glibc, musl, Microsoft C Runtime, libstdc++ hoặc libc++.

Điều này cho thấy ngay cả khi không dùng một managed VM, cùng một ngôn ngữ vẫn có thể dựa vào nhiều runtime environment và ABI.

### 6.7. Cùng source không đồng nghĩa cùng binary

Cùng source code có thể được compile bởi compiler khác, target ABI khác, optimization khác hoặc runtime library khác. Kết quả có thể là binary khác và yêu cầu deployment khác.

## 7. Một engine có thể được nhúng trong nhiều host

### 7.1. Engine và host tách biệt

Engine chịu trách nhiệm thực thi code. Host application quyết định engine được khởi tạo ra sao, API nào được expose, tài nguyên nào được cấp và cách kết quả được sử dụng.

### 7.2. Browser và server host

Một JavaScript engine có thể chạy trong browser hoặc được nhúng vào server-side runtime. Engine có thể tương tự nhưng môi trường toàn cục và host APIs khác:

| Khía cạnh | Browser host | Server-side host |
|---|---|---|
| UI/document | Có thể có DOM và rendering APIs | Thường không có DOM mặc định |
| Filesystem | Bị giới hạn theo browser security model | Có thể có filesystem API theo quyền process |
| Network | Theo browser origin/security policy | Theo host network APIs và policy |
| Process | Không expose OS process API tùy ý | Có thể expose process/subprocess APIs |
| Lifecycle | Gắn với tab/page/worker | Gắn với process/service/job |

Bảng mô tả xu hướng tổng quát; API cụ thể phụ thuộc host và phiên bản.

### 7.3. Embedded scripting

Một ứng dụng desktop, game engine, database hoặc thiết bị có thể nhúng scripting engine. Host quyết định script được phép gọi API nào và dữ liệu nào được truy cập.

Script cùng ngôn ngữ có thể hoạt động trong hai host khác nhau nhưng không tương thích vì host API, lifecycle hoặc capability khác nhau.

### 7.4. Host API là một phần của runtime environment

Khi so sánh runtime, không chỉ so engine version. Cần xem cả host APIs, standard/runtime libraries, module loader, permission model, event loop và deployment assumptions.

## 8. Nhiều runtime không có nghĩa nhiều ngôn ngữ

### 8.1. Cùng source language, nhiều target

Một source language có thể được compile đến:

- Native executable.
- Bytecode cho VM.
- WebAssembly module.
- Intermediate representation cho compiler khác.
- JavaScript hoặc một target language khác.

Mỗi target có runtime requirements riêng.

### 8.2. Cross-compilation

Cross-compiler tạo artifact cho target OS/architecture khác với build host. Runtime và ABI của target quyết định artifact có chạy được hay không.

### 8.3. AOT và JIT cùng tồn tại

Một implementation có thể cung cấp JIT trong runtime thông thường và AOT compiler cho deployment khác. Hai cách chạy có thể dùng chung source và một phần library nhưng khác startup, memory, debugging và dynamic feature support.

### 8.4. Native và managed target

Một ngôn ngữ có thể có implementation tạo native code và implementation target managed VM. Điều này làm thay đổi cách quản lý memory, FFI, exception, thread và deployment, dù source language giống nhau.

### 8.5. Runtime portability

Portability phụ thuộc target artifact, ABI, library, host API và behavior mà chương trình sử dụng. Source portability không tự động bảo đảm binary portability.

## 9. Một runtime có thể hỗ trợ nhiều mô hình bên trong

### 9.1. Tiered execution

Một runtime có thể khởi chạy bằng interpreter hoặc baseline compiler, sau đó nâng hot code lên optimized JIT tier. Mỗi tier cân bằng startup cost và steady-state performance khác nhau.

### 9.2. Interpreter kết hợp JIT

Interpreter có thể thu thập profile trong lúc chạy. Khi một function hoặc loop đủ nóng, JIT compile thành native code. Nếu giả định tối ưu không còn đúng, runtime có thể deoptimize về execution path khác.

### 9.3. AOT kết hợp runtime services

Executable được AOT compile vẫn có thể dùng GC, scheduler, reflection metadata, exception handling hoặc dynamic library loading. AOT chỉ mô tả thời điểm compile, không tự mô tả toàn bộ runtime.

### 9.4. Cached compilation

Runtime có thể lưu compiled code hoặc metadata cache giữa các lần chạy. Cache có thể giảm startup hoặc compilation work, nhưng phụ thuộc version, target, security và invalidation policy.

### 9.5. Interpreter fallback

Một số runtime dùng interpreter làm fallback khi JIT không hỗ trợ instruction hoặc khi code chưa được compile. Runtime vì vậy có nhiều đường thực thi trong cùng một application.

## 10. Runtime khác nhau có thể có trade-off khác nhau

### 10.1. Startup time

Interpreter hoặc AOT artifact có thể có startup behavior khác với JIT runtime cần warm-up. Nhưng kết quả còn phụ thuộc loader, initialization, dependency và workload.

### 10.2. Throughput và latency

JIT có thể tối ưu hot path sau khi thu thập profile. Interpreter hoặc AOT có thể có behavior khác với workload ngắn, workload dài hoặc latency-sensitive.

Không có kết luận chung rằng JIT luôn nhanh hơn AOT hoặc interpreter luôn chậm hơn native; cần benchmark theo workload.

### 10.3. Memory footprint

Runtime có thể dùng memory cho heap, code cache, metadata, JIT profile, GC structures hoặc native library. Một implementation có thể tối ưu footprint cho server throughput, implementation khác cho startup hoặc memory-constrained device.

### 10.4. Concurrency

Runtime có thể cung cấp OS thread, green thread, fiber, actor, event loop hoặc task scheduler. Cùng source language nhưng implementation khác có thể có concurrency behavior và scaling khác.

### 10.5. Garbage collection và lifetime

Một runtime có thể dùng tracing GC; runtime khác có thể dùng reference counting, ownership model, region hoặc explicit allocation. Những lựa chọn này ảnh hưởng latency, memory usage, FFI và cách quản lý resource.

### 10.6. Debugging và observability

Runtime khác nhau có debugger, profiler, symbol format, tracing hook và diagnostic interface khác nhau. Công cụ của một implementation không nhất thiết dùng được với implementation khác.

### 10.7. Native extension và ABI

Extension có thể phụ thuộc ABI, calling convention, memory ownership và runtime internals. Chuyển implementation có thể yêu cầu rebuild hoặc thay extension.

## 11. Compatibility: cần xác định tương thích ở lớp nào

### 11.1. Source compatibility

Source compatibility nghĩa là source có thể được chấp nhận bởi compiler/interpreter khác. Nó phụ thuộc language version, syntax, library và implementation-specific feature.

### 11.2. Language semantic compatibility

Hai implementation có thể chấp nhận cùng source nhưng cần giữ cùng semantics theo đặc tả. Nếu dựa vào behavior không được bảo đảm hoặc implementation-specific, kết quả có thể khác.

### 11.3. Bytecode/IR compatibility

Artifact trung gian cần tương thích với bytecode/IR version, metadata và runtime contract. Một VM mới có thể hỗ trợ bytecode cũ, nhưng không nên giả định mọi version tương thích hai chiều.

### 11.4. Binary compatibility

Binary compatibility phụ thuộc machine architecture, executable format, ABI, loader, calling convention và linked libraries. Source compatibility không bảo đảm binary chạy được.

### 11.5. ABI compatibility

ABI quy định cách binary tương tác: symbol naming, layout dữ liệu, register/stack convention, exception/unwind, alignment và calling convention. Runtime hoặc native extension có thể phụ thuộc ABI cụ thể.

### 11.6. Runtime API compatibility

Runtime API có thể thay đổi giữa version hoặc implementation. Một chương trình phụ thuộc API riêng của runtime A không tự động chạy trên runtime B chỉ vì cả hai hỗ trợ cùng ngôn ngữ.

### 11.7. Host API compatibility

Chương trình có thể phụ thuộc DOM, filesystem, process, device, database driver hoặc service API. Hai host dùng cùng engine vẫn có thể expose API khác nhau.

### 11.8. Behavioral compatibility

Ngay cả khi chương trình build và chạy được, khác biệt về scheduling, timing, floating point, locale, filesystem, network hoặc error handling có thể làm kết quả khác.

### 11.9. Performance compatibility

Một chương trình có thể đúng trên nhiều runtime nhưng hiệu năng khác xa nhau. Performance portability cần đo và có thể cần tuning riêng cho từng runtime/host.

## 12. Runtime và ABI/FFI boundary

### 12.1. FFI

Foreign Function Interface (FFI) cho phép code trong runtime gọi function hoặc thư viện được xây dựng theo một interface khác, thường là native ABI hoặc một runtime khác.

### 12.2. Vì sao FFI phụ thuộc implementation?

FFI cần quy định:

- Calling convention.
- Kiểu dữ liệu và layout.
- String/array representation.
- Memory ownership và lifetime.
- Exception/error translation.
- Thread attachment hoặc callback rules.
- Handle và resource release.

Hai runtime của cùng một ngôn ngữ có thể cung cấp FFI API khác nhau.

### 12.3. Runtime boundary có thể phá tính portable

Một chương trình chỉ dùng language core có thể chuyển implementation dễ hơn chương trình gọi native library, dùng runtime-specific extension hoặc phụ thuộc internal object layout.

### 12.4. Stable ABI

Một số ecosystem định nghĩa stable ABI để giảm yêu cầu rebuild extension theo từng runtime release. Stable ABI vẫn có phạm vi và giới hạn; nó không bảo đảm mọi extension hoặc runtime implementation tương thích.

### 12.5. Memory ownership qua boundary

Nếu một runtime cấp memory và runtime khác giải phóng bằng allocator khác, có thể xảy ra corruption. Contract cần chỉ rõ bên nào allocate, bên nào free và cách truyền buffer/handle an toàn.

## 13. Runtime selection và deployment

### 13.1. Chọn theo requirement

Việc chọn runtime nên dựa trên:

- Language/runtime compatibility.
- OS và CPU architecture.
- Startup, throughput và latency.
- Memory footprint.
- Concurrency model.
- Library/native extension availability.
- Security support và patch cadence.
- Debugging, profiling và observability.
- Packaging và deployment model.
- Team expertise và operational cost.

### 13.2. Runtime version là một dependency

Runtime version ảnh hưởng bytecode compatibility, API, JIT behavior, GC, security patch và diagnostics. Cần pin hoặc quản lý version theo policy thay vì dựa vào runtime tình cờ có trên host.

### 13.3. Runtime có thể được đóng gói cùng ứng dụng

Một số deployment đóng gói runtime trong image hoặc application bundle để kiểm soát version. Một số deployment dùng runtime do OS hoặc host cài đặt. Mỗi cách có trade-off về size, patching, compatibility và operational ownership.

### 13.4. Self-contained và framework-dependent

Một artifact self-contained có thể mang theo nhiều runtime components hơn. Framework-dependent deployment dựa vào runtime đã cài trên host. Tên gọi và semantics cụ thể tùy ecosystem; cần kiểm tra runtime thực tế được sử dụng.

### 13.5. Container không xóa host dependency

Đóng gói runtime user space vào container giúp ổn định một phần môi trường, nhưng host vẫn cung cấp kernel, CPU architecture, driver, device và resource controls. Runtime selection vẫn phải xét host compatibility.

### 13.6. Reproducibility

Để tái tạo execution environment, cần lưu:

- Runtime implementation và version.
- Runtime configuration.
- Artifact identity.
- Dependency versions.
- OS/kernel/architecture baseline.
- Host API và native library requirements.
- Environment variables và deployment policy cần thiết.

## 14. Chuyển từ runtime này sang runtime khác

### 14.1. Không chỉ thay executable name

Chuyển runtime có thể thay đổi interpreter/engine, libraries, GC, threading, FFI, loader và diagnostics. Cần đánh giá dependency thực tế trước khi chuyển.

### 14.2. Kiểm kê dependency

Phân loại:

- Language core feature.
- Standard library.
- Runtime-specific API.
- Native extension.
- Host API.
- External service.
- Build tool và package manager.

Những phần ngoài language core thường là nguồn incompatibility lớn.

### 14.3. Test conformance và behavior

Chạy test suite trên implementation mới, đặc biệt với:

- Edge case semantics.
- Exception/error behavior.
- Concurrency và memory ordering.
- Encoding, locale và time.
- Filesystem/network.
- Native extension/FFI.
- Serialization và binary format.

### 14.4. Benchmark lại

Đo startup, steady-state throughput, tail latency, memory, GC/allocator và resource usage. Không suy luận performance từ danh tiếng hoặc loại execution model.

### 14.5. Rollout có kiểm soát

Có thể triển khai canary, so sánh output và metrics, giới hạn traffic ban đầu, giữ rollback path và theo dõi lỗi hiếm trước khi chuyển toàn bộ workload.

### 14.6. Giữ khả năng tái hiện

Lưu runtime version, config, build identity và host baseline của từng release. Nếu không, một lỗi chỉ xuất hiện trên runtime mới có thể khó tái hiện sau khi môi trường đã thay đổi.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| Mỗi ngôn ngữ chỉ có một runtime | Một ngôn ngữ có thể có nhiều implementation, engine và runtime environment |
| Runtime chỉ là interpreter | Runtime có thể là VM, JIT, AOT support, native libraries, loader và host services |
| Compiler và runtime là một | Compiler tạo artifact; runtime cung cấp môi trường thực thi và dịch vụ lúc chạy |
| Một runtime chỉ chạy một ngôn ngữ | Một runtime/VM có thể nhận artifact từ nhiều language toolchain |
| Cùng ngôn ngữ thì binary chạy được ở mọi runtime | Cần tương thích format, ABI, runtime API, library và host |
| Cùng engine nghĩa là cùng môi trường | Host APIs, permission, lifecycle và services có thể khác |
| AOT nghĩa là không có runtime | AOT artifact vẫn có thể cần runtime libraries và OS services |
| JIT và interpreter loại trừ nhau | Một runtime có thể kết hợp interpreter, JIT và tiered execution |
| Native code không cần runtime | Native program vẫn có loader, ABI, CRT và system libraries |
| Cùng source version thì behavior giống nhau | Compiler, flags, runtime, dependency và host có thể làm behavior khác |
| Source compatibility bảo đảm ABI compatibility | ABI và native extension có contract riêng |
| Container làm chương trình độc lập với host | Container vẫn phụ thuộc kernel, architecture, driver và host resources |
| Runtime đổi không ảnh hưởng performance | Startup, throughput, memory và tail latency có thể thay đổi đáng kể |
| Runtime có cùng tên nghĩa là cùng implementation | Product family có thể chứa nhiều engine, mode hoặc deployment target |
| Runtime support language nghĩa là mọi library đều chạy | Library có thể phụ thuộc ABI, native extension hoặc host API riêng |

## 16. Ví dụ tổng hợp: một ứng dụng cùng source, hai runtime

Một nhóm phát triển ứng dụng bằng một ngôn ngữ có nhiều implementation. Ban đầu ứng dụng chạy trên runtime A. Nhóm muốn chuyển một số workload sang runtime B để đáp ứng yêu cầu memory footprint hoặc deployment.

### 16.1. Những gì có thể giữ nguyên

Nếu ứng dụng chỉ dùng language features và library APIs có contract tương thích, phần lớn source code có thể được dùng lại. Test nghiệp vụ và dữ liệu đầu vào/đầu ra cũng có thể giữ nguyên.

### 16.2. Những gì cần kiểm tra

Nhóm kiểm kê:

- Runtime-specific APIs.
- Native extensions và FFI.
- Package dependencies.
- Bytecode hoặc artifact format.
- Threading và async behavior.
- Memory management assumptions.
- Runtime flags và environment.
- Debugger/profiler support.

### 16.3. Chạy test

Nhóm chạy conformance và integration tests trên runtime B, so sánh output, exception, ordering, concurrency và resource cleanup với runtime A.

### 16.4. Benchmark

Nhóm đo startup, throughput, P95/P99, RSS, allocation rate, GC/allocator behavior và CPU usage trên host tương đương. Một runtime có thể tốt hơn về startup nhưng kém hơn về throughput hoặc extension compatibility.

### 16.5. Canary rollout

Một phần traffic được chuyển sang runtime B. Metrics và logs được gắn runtime implementation/version để so sánh. Nếu error rate hoặc latency vượt ngưỡng, nhóm rollback về runtime A.

### 16.6. Kết luận

Ngôn ngữ source không thay đổi nhưng execution environment đã thay đổi. Vì thế, runtime phải được xem là một dependency có thể ảnh hưởng compatibility, performance, security và vận hành.

## 17. Cách xác định runtime thực tế của một chương trình

### 17.1. Không chỉ nhìn phần mở rộng file

Phần mở rộng như script, bytecode hoặc executable không luôn cho biết runtime thực tế. Một file có thể được wrapper, launcher hoặc host application nạp theo cách khác.

### 17.2. Kiểm tra process command và module

Có thể quan sát:

- Executable path và command line.
- Loaded modules/shared libraries.
- Runtime version và build identity.
- Process environment phù hợp.
- Host/container image identity.
- Runtime-specific diagnostics.

Thu thập dữ liệu cần tuân thủ quyền và privacy của môi trường.

### 17.3. Kiểm tra dependency manifest

Package manifest, lock file, build manifest hoặc deployment spec có thể cho biết runtime version và library requirements. Tuy nhiên, cần đối chiếu với process thực tế vì host có thể override hoặc load dependency khác.

### 17.4. Kiểm tra runtime mode

Một runtime có thể đang chạy interpreter-only, JIT, tiered hoặc AOT mode. Cần xem effective configuration và diagnostics, không suy từ tên runtime.

### 17.5. Ghi runtime identity trong observability

Log/metric/traces nên có service version, runtime implementation/version, OS/architecture và deployment identity phù hợp. Điều này giúp phát hiện một nhóm instance đang chạy runtime khác với phần còn lại.

## 18. Tiêu chí đánh giá nhiều runtime

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Language conformance | Implementation hỗ trợ phần nào của language spec/version? |
| Library compatibility | Standard và third-party libraries có hoạt động? |
| ABI/FFI | Native extension và calling convention có tương thích? |
| Execution model | Interpreter, VM, JIT, AOT hoặc native? |
| Startup | Thời gian khởi động và warm-up ra sao? |
| Throughput/latency | Workload thực tế có đạt SLO? |
| Memory | Heap, native memory, code cache và RSS thế nào? |
| Concurrency | Thread/task scheduling và synchronization ra sao? |
| Security | Patch cadence, sandbox, permission và code loading? |
| Diagnostics | Debugger, symbols, profiler, tracing và crash dump? |
| Deployment | OS, architecture, container và host dependency? |
| Support | Release lifecycle, community/vendor support và roadmap? |
| Migration | Có thể canary, rollback và tái hiện lỗi không? |

## 19. Quy trình lựa chọn hoặc chuyển runtime

1. **Xác định mục tiêu.** Compatibility, startup, throughput, memory, security hay deployment?
2. **Xác định runtime hiện tại.** Implementation, version, mode và host platform.
3. **Kiểm kê dependency.** Language features, library, ABI, FFI, host APIs và external services.
4. **Đọc compatibility contract.** Language version, bytecode, runtime API, ABI và platform support.
5. **Chọn ứng viên.** Dựa trên support, security, tooling và operational fit.
6. **Chạy conformance tests.** Kiểm tra semantics và edge cases.
7. **Chạy integration tests.** Native extension, network, filesystem, concurrency và data behavior.
8. **Benchmark workload đại diện.** Startup, steady state, tail latency và memory.
9. **Kiểm tra observability.** Symbols, profiler, logs, metrics và crash diagnostics.
10. **Thử deployment target.** OS/kernel, architecture, container và host resources.
11. **Canary rollout.** Theo dõi runtime identity và outcome.
12. **Giữ rollback và provenance.** Lưu artifact, runtime config và host baseline.

## 20. Checklist đọc hiểu một tuyên bố về runtime

- Người viết đang nói về language, implementation, engine, runtime environment hay host?
- Runtime được nhắc đến là một sản phẩm hay một execution model?
- Cùng language implementation khác có được hỗ trợ không?
- Một runtime có thể nhận artifact từ nhiều language toolchain không?
- Artifact là source, bytecode, IR hay native binary?
- Code được interpret, JIT, AOT hay kết hợp?
- Runtime APIs và host APIs có bị nhầm lẫn?
- Library/native extension có phụ thuộc ABI cụ thể?
- Runtime có dựa vào OS/kernel/CPU feature nào?
- Compatibility đang nói ở source, semantic, bytecode, ABI, binary hay performance?
- Có benchmark trên workload đại diện không?
- Runtime version/config có được ghi lại?
- Có security support và patch policy rõ?
- Có debugger/profiler và cách tái hiện sự cố?

## 21. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao một ngôn ngữ không nhất thiết chỉ có một runtime?

**Trả lời:** Đặc tả ngôn ngữ có thể được hiện thực bởi nhiều compiler, interpreter, VM hoặc runtime environment với execution model và host integration khác nhau.

**Câu 2.** Language specification khác runtime implementation thế nào?

**Trả lời:** Specification mô tả quy tắc và semantics của ngôn ngữ; implementation là hệ thống hiện thực những quy tắc đó bằng compiler, engine, libraries và runtime services.

**Câu 3.** Runtime có nhất thiết là interpreter không?

**Trả lời:** Không. Runtime có thể dùng VM, JIT, AOT support, native libraries, loader, scheduler và nhiều dịch vụ khác.

**Câu 4.** Một runtime có thể hỗ trợ nhiều ngôn ngữ bằng cách nào?

**Trả lời:** Các compiler của từng ngôn ngữ có thể chuyển source sang bytecode hoặc representation chung mà runtime hiểu, đồng thời ánh xạ semantics của ngôn ngữ vào runtime contract.

**Câu 5.** JVM là ví dụ cho quan hệ nào?

**Trả lời:** Nhiều ngôn ngữ có thể target cùng JVM, và cùng JVM specification có thể có nhiều implementation.

**Câu 6.** JavaScript engine khác JavaScript host runtime thế nào?

**Trả lời:** Engine thực thi JavaScript; host runtime bổ sung APIs và lifecycle như DOM/browser services hoặc filesystem/process/network APIs.

**Câu 7.** Vì sao cùng một engine chạy trong hai host vẫn có thể không tương thích?

**Trả lời:** Host APIs, permissions, lifecycle, module loader và các service được expose có thể khác nhau.

**Câu 8.** AOT có nghĩa chương trình không cần runtime không?

**Trả lời:** Không. AOT mô tả compile trước khi chạy; artifact vẫn có thể cần allocator, GC, exception support, loader và OS services.

**Câu 9.** JIT và interpreter có loại trừ nhau không?

**Trả lời:** Không. Một runtime có thể interpret code ban đầu rồi JIT compile hot path hoặc dùng nhiều tier execution.

**Câu 10.** Vì sao source compatibility không bảo đảm binary compatibility?

**Trả lời:** Binary còn phụ thuộc architecture, executable format, ABI, loader, calling convention và linked libraries.

**Câu 11.** Vì sao native extension có thể ngăn chuyển runtime?

**Trả lời:** Extension có thể phụ thuộc ABI, object layout, memory ownership, calling convention hoặc API riêng của implementation.

**Câu 12.** C/C++ có runtime dù được compile thành native code không?

**Trả lời:** Có thể có. Chương trình thường dựa vào OS loader, C runtime, C++ standard library, unwinder, thread support và compiler runtime components.

**Câu 13.** WebAssembly là một source language duy nhất phải không?

**Trả lời:** Không. WebAssembly là instruction format/execution target mà nhiều ngôn ngữ và toolchain có thể biên dịch tới.

**Câu 14.** Khi chuyển runtime, vì sao cần benchmark lại?

**Trả lời:** JIT, GC, allocation, scheduling, startup và library implementation có thể khác, khiến latency, throughput và memory thay đổi.

**Câu 15.** Vì sao cần ghi runtime identity trong observability?

**Trả lời:** Để liên hệ sự cố hoặc khác biệt hiệu năng với implementation, version, mode và host platform thực tế.

## 22. Tóm lược tư duy

Ngôn ngữ mô tả chương trình và semantics; implementation hiện thực ngôn ngữ; execution engine thực thi code; runtime environment cung cấp engine, libraries, loader và dịch vụ lúc chạy; host platform cung cấp OS, kernel, CPU và tài nguyên. Đây là các lớp liên quan nhưng không đồng nhất.

Một ngôn ngữ có thể có nhiều implementation và nhiều execution model: interpreter, bytecode VM, JIT, AOT, native hoặc hybrid. Một runtime cũng có thể phục vụ nhiều ngôn ngữ khi các compiler target cùng bytecode, ABI hoặc execution contract. JVM, CLR, BEAM và WebAssembly runtime minh họa các kiểu chia sẻ runtime khác nhau; JavaScript engine/host và các implementation Python minh họa sự khác biệt giữa engine, host APIs và mức tương thích.

Tương thích phải được đánh giá đúng lớp: source, language semantics, bytecode, binary, ABI, runtime API, host API và performance. AOT không loại bỏ mọi runtime service; native code vẫn có thể phụ thuộc CRT và OS; container không xóa host dependency. Khi chọn hoặc chuyển runtime, cần kiểm kê dependency, chạy conformance/integration tests, benchmark trên host mục tiêu, ghi runtime identity và giữ rollback/provenance. Đây là nền tảng để hiểu vì sao một ngôn ngữ không nhất thiết chỉ có một mô hình runtime trong runtime của chương trình và phần mềm nói chung.
