# Bản dump tiến trình, trạng thái thanh ghi và dữ liệu tại thời điểm lỗi

## 1. Vì sao cần lưu trạng thái tại thời điểm lỗi?

Khi một chương trình crash, treo hoặc trả kết quả sai, log thường chỉ cho biết một phần câu chuyện. Log có thể ghi nhận request, lỗi nghiệp vụ hoặc một stack trace đã được chuyển thành văn bản, nhưng không nhất thiết giữ được trạng thái bộ nhớ và CPU tại đúng thời điểm sự cố.

**Process dump** là dữ liệu chụp lại một phần hoặc toàn bộ trạng thái của process tại một thời điểm. Tùy định dạng và công cụ, dump có thể chứa thông tin về thread, register context, stack, vùng nhớ, module đã nạp, exception hoặc signal, địa chỉ lỗi và metadata của hệ điều hành. Dữ liệu này cho phép điều tra sau khi process đã kết thúc hoặc khi process vẫn đang chạy nhưng cần chụp trạng thái.

Trạng thái thanh ghi (register state) đặc biệt quan trọng vì nó cho biết CPU đang thực thi hoặc dừng ở đâu: program counter, stack pointer, frame pointer, các general-purpose register, flags và đôi khi cả vector/FPU register. Kết hợp register context với stack, memory mapping và symbol đúng bản build giúp debugger dựng lại call stack và hiểu dữ liệu tại thời điểm lỗi.

Bài thuộc chương **Gỡ lỗi** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Nội dung áp dụng cho process native, VM, interpreter, JIT/AOT runtime, service và worker; các ví dụ Linux, Windows và macOS minh họa cơ chế theo nền tảng.

Sau bài này, người học có thể:

- Phân biệt process dump, core dump, minidump, stack trace và memory snapshot.
- Hiểu dữ liệu register context và ý nghĩa của PC, SP, FP, LR cùng general-purpose registers.
- Đọc mối liên hệ giữa thread, stack, instruction pointer và fault address.
- Phân biệt crash dump, hang dump và dump chủ động.
- Hiểu giới hạn của dump một phần, dump đầy đủ và snapshot không nhất quán.
- Biết vì sao symbol, unwind metadata, module list và load address phải khớp bản build.
- Nhận diện ảnh hưởng của optimization, inlining, tail call và ASLR khi đọc stack.
- Lập quy trình thu thập, bảo vệ, phân tích và lưu trữ dump an toàn.

## 2. Process dump là gì?

Process dump là một artifact ghi lại trạng thái của process tại một thời điểm. Tùy loại dump, nó có thể chứa:

- Thông tin process và thread.
- Register context của một hoặc nhiều thread.
- Stack memory của thread.
- Một số vùng virtual memory hoặc toàn bộ vùng nhớ được chọn.
- Danh sách module/shared library đã nạp.
- Địa chỉ base và thông tin mapping.
- Exception record, signal information hoặc fault address.
- OS/runtime metadata, handle hoặc thông tin bổ sung.

Dump không nhất thiết là bản sao hoàn chỉnh của mọi byte trong process. Một dump dạng triage có thể chỉ giữ thread context, module list và một số vùng nhớ cần thiết. Dump đầy đủ có thể lớn, chứa nhiều dữ liệu nhạy cảm và vẫn không ghi lại mọi trạng thái bên ngoài process như nội dung remote service, thiết bị hoặc sự kiện đã xảy ra trước đó.

## 3. Phân biệt dump, stack trace và log

| Artifact | Nội dung chính | Câu hỏi trả lời tốt |
| --- | --- | --- |
| **Log** | Sự kiện và thông điệp do chương trình ghi. | Điều gì đã xảy ra theo góc nhìn ứng dụng? |
| **Stack trace** | Chuỗi frame/call site tại một thời điểm. | Đường gọi nào dẫn tới vị trí đang quan sát? |
| **Thread dump** | Danh sách thread và trạng thái/stack của chúng. | Các thread đang chạy, chờ hoặc bị block ở đâu? |
| **Process dump** | Một phần hoặc toàn bộ trạng thái process. | Bộ nhớ, register và module state lúc chụp là gì? |
| **Core dump** | Tên thường dùng cho dump process trên Unix-like OS. | Có thể điều tra trạng thái process sau crash như thế nào? |
| **Minidump** | Dump có chọn lọc, thường nhỏ hơn full dump. | Có đủ metadata và vùng nhớ cần thiết để triage không? |

Một stack trace có thể được trích xuất từ dump, nhưng stack trace riêng không giữ toàn bộ memory state. Log và dump bổ sung cho nhau: log cung cấp timeline và nghiệp vụ; dump cung cấp bằng chứng trạng thái thấp hơn tại một thời điểm.

## 4. Core dump, minidump và crash report

Tên gọi phụ thuộc hệ điều hành và công cụ:

- **Core dump:** thuật ngữ phổ biến trên Unix-like systems cho file chứa trạng thái process sau một số loại termination hoặc khi được yêu cầu chụp.
- **Minidump:** định dạng dump có cấu trúc, thường lưu metadata và các vùng nhớ được chọn; thường gặp trên Windows.
- **Crash report:** báo cáo do OS hoặc crash reporter tạo, có thể chứa stack, thread, exception, binary image và thông tin môi trường; không nhất thiết chứa toàn bộ memory.
- **Full memory dump:** dump giữ phạm vi memory lớn hơn, có thể bao gồm nhiều vùng nhớ của process.
- **Triage dump:** tập dữ liệu tối thiểu được chọn để xác định nguyên nhân hoặc phân loại lỗi ban đầu.

Tên “mini” không bảo đảm file luôn nhỏ hoặc đủ cho mọi cuộc điều tra. Kích thước và nội dung phụ thuộc capture options, loại process, memory layout và công cụ.

## 5. Quy trình từ lỗi tới phân tích dump

Một quy trình điển hình:

1. Sự cố xảy ra: crash, unhandled exception, signal, hang hoặc lỗi được phát hiện.
2. Cơ chế capture được kích hoạt: OS, service manager, runtime, debugger hoặc crash handler.
3. Trạng thái process được ghi thành dump hoặc crash report.
4. Dump được lưu cùng metadata về build, môi trường và thời điểm.
5. Debugger nạp binary, symbol và module tương ứng.
6. Người điều tra xem exception/fault, thread context, registers, stack và memory.
7. Kết hợp dump với log, trace, deployment version và dữ liệu tái hiện.
8. Xác định giả thuyết, kiểm chứng và sửa nguyên nhân.

~~~mermaid
flowchart TD
    A["Crash / hang / unexpected state"]
    B["Capture process state"]
    C["Dump + metadata"]
    D["Load matching binary and symbols"]
    E["Inspect exception, threads, registers, stack"]
    F["Correlate logs / traces / environment"]
    G["Hypothesis and reproduction"]
    H["Root cause and fix"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

Dump chỉ là bằng chứng tại thời điểm capture. Không nên coi một dòng stack hoặc một fault address là nguyên nhân gốc trước khi kiểm tra các thread, memory state và bối cảnh.

## 6. Thread context và register context

CPU thực thi từng thread với một tập trạng thái. Khi thread bị dừng hoặc được chụp, hệ điều hành/debugger có thể lưu một **thread context** gồm register state cần thiết để tiếp tục hoặc phân tích thread.

Register context có thể gồm:

- General-purpose registers.
- Program counter/instruction pointer.
- Stack pointer.
- Frame pointer hoặc base pointer nếu kiến trúc/compiler sử dụng.
- Link register trên một số kiến trúc.
- Processor flags/status register.
- Floating-point và SIMD/vector registers.
- Một số control/debug register tùy quyền và định dạng.

Dump có thể lưu context của thread gây lỗi, mọi thread hoặc chỉ những thread được chọn. Nếu dump không chứa context của một thread, debugger có thể không dựng được stack của thread đó.

## 7. Program counter, instruction pointer và fault address

Program counter (PC) hoặc instruction pointer (IP) xác định vị trí instruction mà CPU đang thực thi hoặc sẽ tiếp tục thực thi theo context đã lưu.

Fault address là địa chỉ liên quan tới thao tác gây lỗi, ví dụ địa chỉ memory không hợp lệ mà instruction cố đọc/ghi. Hai địa chỉ này không nhất thiết giống nhau:

- IP thường nằm trong code segment.
- Fault address thường nằm trong vùng dữ liệu hoặc địa chỉ mà instruction tham chiếu.
- Với một số exception, faulting instruction có thể được retry hoặc PC được điều chỉnh theo kiến trúc.

Khi đọc dump, cần xem exception/signal metadata và disassemble instruction tại IP. Không nên kết luận rằng IP chính là địa chỉ memory sai.

## 8. Stack pointer, frame pointer và link register

- **Stack pointer (SP):** trỏ tới vị trí hiện tại của stack theo quy ước ABI/architecture.
- **Frame pointer (FP/BP):** có thể dùng làm mốc cho stack frame, nhưng compiler có thể bỏ frame pointer để tối ưu.
- **Link register (LR):** trên một số kiến trúc như ARM64, giữ địa chỉ return của lời gọi; có thể được lưu vào stack khi function prologue chạy.

Debugger dùng các register này cùng unwind metadata để dựng call stack. Nếu stack bị corrupt, frame pointer không hợp lệ hoặc unwind metadata thiếu, stack trace có thể bị đứt, sai hoặc chỉ hiện một phần.

## 9. General-purpose, flags và vector registers

General-purpose registers chứa số nguyên, pointer, tham số hoặc giá trị trung gian theo calling convention. Processor flags có thể phản ánh trạng thái so sánh, arithmetic hoặc điều kiện thực thi.

Floating-point/SIMD registers có thể giữ dữ liệu số thực, vector hoặc trạng thái tính toán. Chúng hữu ích khi điều tra:

- Sai kết quả số học.
- NaN/Infinity hoặc overflow.
- Lỗi trong code vectorized.
- State bị clobber do vi phạm calling convention.
- Lỗi xảy ra trong native math/media code.

Không phải mọi dump format đều giữ toàn bộ register extension state. Cần kiểm tra architecture, OS context format và capture options.

## 10. Register state phụ thuộc architecture và ABI

Tên register và vai trò khác nhau theo kiến trúc:

| Khái niệm | x86-64 ví dụ | ARM64/AArch64 ví dụ |
| --- | --- | --- |
| Instruction pointer | RIP | PC |
| Stack pointer | RSP | SP |
| Frame/base pointer | RBP (nếu dùng) | X29 thường được dùng làm FP |
| Link/return register | Return address thường qua stack theo ABI | X30/LR |
| General-purpose | RAX, RBX, RCX... | X0–X28 (vai trò theo ABI) |
| Flags/status | RFLAGS | PSTATE |

Đây là ví dụ khái quát. Calling convention quy định register nào truyền tham số, giữ giá trị qua call và dùng cho return. Không nên áp dụng cách đọc register x86-64 cho ARM64 hoặc ngược lại.

## 11. Stack frame và call stack

Một function call có thể tạo stack frame chứa:

- Return address.
- Saved registers.
- Local variables/spill slots.
- Stack arguments.
- Alignment/padding theo ABI.
- Exception/unwind metadata liên quan.

Compiler tối ưu có thể không tạo frame pointer truyền thống, gộp biến, đặt biến trong register, inline function hoặc loại bỏ code không cần. Vì vậy, debugger không phải lúc nào cũng hiển thị một stack frame giống hệt cấu trúc source code.

~~~mermaid
flowchart TD
    A["Thread context"]
    B["SP / FP / PC"]
    C["Unwind metadata"]
    D["Stack memory"]
    E["Call stack frames"]
    F["Symbols and source mapping"]
    A --> B
    B --> C
    B --> D
    C --> E
    D --> E
    F --> E
~~~

Call stack là kết quả suy luận từ context, memory và unwind rules; nó không đơn giản là đọc một danh sách địa chỉ nằm sẵn trong dump.

## 12. Unwinding và unwind metadata

**Stack unwinding** là quá trình tìm frame gọi trước đó bằng cách khôi phục register và stack state theo quy tắc của ABI/compiler.

Nguồn thông tin có thể gồm:

- Frame pointer chain nếu có và còn hợp lệ.
- DWARF Call Frame Information trên nhiều hệ Unix-like.
- Windows unwind metadata trong binary.
- Architecture-specific calling convention.
- Runtime-specific metadata cho managed frames.

Nếu binary bị strip nhưng unwind metadata vẫn còn, debugger có thể dựng frame address nhưng thiếu tên function/source line. Nếu metadata không khớp binary hoặc stack đã bị hỏng, kết quả unwind có thể sai.

## 13. Managed frame và native frame trong cùng dump

Một process dùng VM có thể chứa cả:

- Native thread/runtime frames.
- Managed/interpreted frames.
- JIT-compiled frames.
- Runtime helper hoặc GC frames.
- Native extension/FFI frames.

Debugger cần biết runtime version và metadata phù hợp để diễn giải managed frame. Một native debugger có thể chỉ hiển thị các frame runtime hoặc địa chỉ JIT code nếu không có extension/runtime-aware debugger.

JIT code có thể được tạo động, di chuyển hoặc giải phóng theo runtime. Dump cần đủ thông tin mapping JIT code tới method/IL/source; nếu metadata đó không được capture hoặc lưu riêng, stack có thể hiện địa chỉ không có tên.

## 14. Exception, signal và crash metadata

Để hiểu vì sao process dừng, cần xem metadata của sự kiện:

- Exception code/type.
- Signal number và signal-specific information.
- Fault address.
- Thread gây exception.
- Access type như read/write/execute nếu OS cung cấp.
- Exception parameters hoặc error status.
- Process exit status và termination reason.
- Timestamp, OS version và capture mechanism.

Không phải mọi crash đều là access violation. Có thể là assertion failure, abort, stack overflow, illegal instruction, arithmetic exception, unhandled managed exception hoặc deliberate termination.

Crash handler cũng có thể tự gây lỗi nếu chạy trong trạng thái process đã hỏng. Vì vậy, thông tin từ OS/debugger thường đáng tin hơn việc cố chạy nhiều code ứng dụng bên trong handler.

## 15. Faulting thread và các thread còn lại

Thread gây crash thường là nơi debugger bắt đầu điều tra, nhưng nguyên nhân có thể nằm ở thread khác:

- Thread A ghi hỏng object, thread B đọc object và crash.
- Thread A giải phóng resource, thread B dùng pointer cũ.
- Thread giữ lock khiến thread gây lỗi bị block.
- Background worker ghi vào buffer trong lúc request thread dùng nó.
- GC hoặc allocator phát hiện corruption xảy ra trước đó.

Vì vậy, khi dump có đủ thông tin, hãy xem tất cả thread và trạng thái của chúng. Một faulting instruction có thể chỉ là nơi corruption được phát hiện, không phải nơi corruption bắt đầu.

## 16. Memory map và module list

Dump hữu ích khi có danh sách vùng nhớ và module:

- Base address và size của executable/library.
- Memory permissions: read/write/execute.
- File mapping và anonymous mapping.
- Heap, stack và guard pages.
- Shared memory hoặc mapped file.
- Module path, timestamp/build ID/UUID và version.

Module list giúp chuyển địa chỉ instruction trong dump thành module tương ứng. Memory map giúp biết một fault address thuộc stack, heap, code, unmapped region hay vùng không có quyền phù hợp.

Nếu dump không chứa memory map hoặc module metadata, việc phân tích địa chỉ có thể khó hơn đáng kể.

## 17. ASLR và địa chỉ trong dump

Address Space Layout Randomization (ASLR) thay đổi địa chỉ nạp module hoặc vùng nhớ giữa các lần chạy. Vì vậy, một địa chỉ tuyệt đối từ dump không thể luôn được so sánh trực tiếp với địa chỉ trong một lần chạy khác.

Để ánh xạ địa chỉ:

1. Xác định module chứa địa chỉ.
2. Lấy base/load address của module trong dump.
3. Tính offset tương đối trong module.
4. Dùng đúng binary và symbol để resolve offset.

Không nên tìm source line chỉ bằng địa chỉ tuyệt đối từ một build khác. Build ID, UUID hoặc PDB identity cần khớp với artifact thực tế.

## 18. Debug symbols và symbol matching

Symbol cung cấp tên function, biến, type và mapping tới source line. Tùy nền tảng:

- ELF thường dùng DWARF/debug info và build ID.
- Windows thường dùng PDB với GUID/age matching.
- macOS thường dùng dSYM/UUID matching.
- Runtime/JIT có thể cần symbol map hoặc metadata riêng.

Binary và symbol phải thuộc đúng build. Symbol gần giống hoặc build từ cùng source nhưng khác compiler flags có thể dẫn tới tên, line hoặc variable location sai.

### 18.1. Stripped binary

Binary production thường được strip để giảm kích thước hoặc hạn chế lộ debug information. Có thể lưu symbol riêng trong artifact repository và tra theo build ID/UUID.

Không nên rebuild từ source hiện tại rồi dùng symbol mới để phân tích dump cũ nếu không bảo đảm build reproducible và binary identity khớp. Tối ưu hóa, compiler version, linker order hoặc build flags có thể làm địa chỉ và layout thay đổi.

## 19. Source line không phải lúc nào cũng là vị trí lỗi chính xác

Debug line mapping thường gắn instruction range với source line. Do optimization:

- Nhiều instruction có thể gắn cùng một dòng.
- Một dòng source có thể được chia thành nhiều code range.
- Function có thể được inline vào caller.
- Code có thể được reorder hoặc loại bỏ.
- Một biến source có thể không còn tồn tại ở memory/register.

Source line hiển thị là manh mối, không phải bằng chứng duy nhất. Hãy disassemble quanh PC và kiểm tra register/memory để hiểu instruction thực sự làm gì.

## 20. Dump đầy đủ và dump tối thiểu

| Loại | Dữ liệu thường có | Trade-off |
| --- | --- | --- |
| Full process dump | Phạm vi memory lớn, thread/module/context và metadata. | File lớn, có nhiều secret, tốn thời gian capture/storage. |
| Triage/minidump | Chọn lọc thread, module, stack và vùng nhớ. | Nhẹ hơn nhưng có thể thiếu object hoặc dữ liệu cần điều tra. |
| Thread-focused dump | Một số thread/context và stack. | Hữu ích cho hang cục bộ; có thể bỏ qua nguyên nhân ở thread khác. |
| Heap-focused dump | Vùng heap hoặc object data được chọn. | Hữu ích cho memory leak/corruption; phụ thuộc công cụ và runtime. |
| Core/report summary | Metadata và stack/report. | Dễ chia sẻ nhưng hạn chế điều tra memory sâu. |

Dump đầy đủ không tự động tốt hơn trong mọi trường hợp. Chọn nội dung theo loại sự cố, privacy, chi phí và khả năng tái hiện.

## 21. Dump khi crash và dump chủ động

Dump có thể được tạo:

- Tự động khi process gặp unhandled exception hoặc signal được cấu hình.
- Theo yêu cầu operator/debugger.
- Khi health check phát hiện trạng thái bất thường.
- Khi watchdog phát hiện process không phản hồi.
- Khi runtime phát hiện assertion hoặc invariant violation.
- Theo lịch hoặc theo trigger chẩn đoán.

Dump chủ động hữu ích khi lỗi khó tái hiện nhưng process vẫn sống. Tuy nhiên, chụp dump có thể dừng hoặc làm chậm process; cần cân nhắc ảnh hưởng tới production.

## 22. Core dump trên Unix-like systems

Trên Unix-like systems, core dump có thể được tạo khi process kết thúc bởi một số signal hoặc theo policy hệ thống. Việc tạo file phụ thuộc:

- Core size limit.
- Process permissions và dumpability.
- Kernel/system configuration.
- Filesystem path và dung lượng còn lại.
- Service manager hoặc core dump collector.
- Chính sách privacy/security.

Trên Linux, `ulimit -c`, cấu hình kernel core pattern và dịch vụ thu thập core có thể ảnh hưởng nơi lưu và cách quản lý. Một số hệ thống dùng collector để nén, đặt tên hoặc chuyển dump vào kho riêng thay vì tạo file trong working directory.

Không nên giả định crash luôn tạo file `core` ngay cạnh executable. Cần kiểm tra cấu hình và collector thực tế.

## 23. Minidump trên Windows và crash report trên macOS

Trên Windows, minidump thường được tạo bởi OS error reporting, debugger hoặc ứng dụng crash handler. Nội dung phụ thuộc dump type/flags và các vùng memory được yêu cầu.

Trên macOS, crash report thường được hệ thống lưu trong diagnostic report location và có thể chứa thread backtrace, crashed thread, exception type, binary images và thông tin môi trường. Không phải report nào cũng là full memory dump.

Tên file, vị trí và nội dung phụ thuộc phiên bản OS, quyền, cấu hình và công cụ. Quy trình vận hành nên ghi rõ nơi tìm artifact và cách bảo vệ dữ liệu.

## 24. Dump của process treo (hang dump)

Một process không crash vẫn có thể không phản hồi vì:

- Deadlock.
- Lock contention kéo dài.
- Thread pool starvation.
- Queue bị nghẽn.
- I/O hoặc network call không có timeout.
- Event loop bị block.
- Thread đang chờ condition/event không bao giờ được signal.

Hang dump chụp các thread tại một hoặc nhiều thời điểm để xem chúng đang chạy hoặc chờ ở đâu. Một dump đơn lẻ có thể chỉ chụp đúng lúc thread tạm chờ bình thường; nhiều dump cách nhau một khoảng ngắn giúp phân biệt trạng thái ổn định với tiến trình đang tiến triển.

### 24.1. So sánh nhiều hang dump

Nếu cùng một thread giữ nguyên stack và wait state qua nhiều dump, đó là dấu hiệu cần điều tra. Nhưng không thể kết luận deadlock chỉ từ một frame `wait`; cần xem lock owner, dependency graph, thread state và khả năng progress.

## 25. Snapshot consistency và giới hạn capture

Process có thể thay đổi memory liên tục trong lúc dump được tạo. Công cụ capture có thể tạm dừng process hoặc thread, chụp từng phần, dùng OS snapshot mechanism hoặc đọc memory trong khi process tiếp tục chạy.

Tùy cơ chế:

- Một số snapshot có tính nhất quán tốt hơn vì process được dừng.
- Một số dump có thể chứa vùng nhớ ở các thời điểm hơi khác nhau.
- Thread khác có thể thay đổi object trong lúc capture.
- Shared memory hoặc external resource không nhất thiết được chụp cùng thời điểm.
- Dump có thể bỏ qua page không resident hoặc vùng bị loại trừ.

Khi phân tích corruption hoặc race condition, cần biết capture method và giới hạn consistency. Không nên giả định dump luôn là một ảnh chụp nguyên tử của toàn bộ thế giới bên ngoài process.

## 26. Crash handler và an toàn khi capture

Crash handler chạy khi process có thể đang ở trạng thái bất thường: heap corrupt, lock bị giữ, stack gần cạn hoặc runtime đang xử lý exception. Nếu handler cấp phát memory, lấy lock hoặc gọi logging phức tạp, nó có thể deadlock hoặc crash lần nữa.

Nguyên tắc:

- Giữ handler nhỏ và có đường thoát rõ.
- Tránh allocation và lock không cần thiết trong signal context.
- Dùng API capture được nền tảng hỗ trợ.
- Nếu phù hợp, chuyển việc ghi dump sang helper process.
- Đặt timeout và giới hạn kích thước.
- Tránh tạo nhiều dump đồng thời cho cùng một sự cố.

Trên POSIX, signal handler chỉ được gọi các thao tác async-signal-safe theo chuẩn và tài liệu hệ điều hành. Trên Windows, exception filter/crash callback cũng có giới hạn về trạng thái process và thread; không nên giả định mọi API ứng dụng đều an toàn trong crash path.

## 27. Dump có thể chứa dữ liệu nhạy cảm

Memory dump có thể chứa:

- Password, access token, API key và private key.
- Cookie, session và dữ liệu cá nhân.
- Request/response body.
- Nội dung file đã đọc hoặc dữ liệu database.
- TLS/session state và credential tạm.
- Đường dẫn, hostname và cấu hình nội bộ.

Dump cần được xem như dữ liệu nhạy cảm tương đương hoặc cao hơn log thông thường. Việc gửi dump cho vendor hoặc lưu vào ticket cần có policy rõ.

### 27.1. Bảo vệ dump

- Giới hạn quyền tạo, đọc, tải xuống và chia sẻ.
- Mã hóa khi truyền và lưu trữ.
- Đặt retention và deletion policy.
- Dùng kho artifact có audit.
- Redact hoặc giảm phạm vi memory khi công cụ hỗ trợ.
- Không đính kèm dump vào ticket công khai.
- Ghi nhận ai thu thập, ai truy cập và vì sao.

Không nên giả định minidump không có secret chỉ vì nó nhỏ.

## 28. Kích thước, thời gian và dung lượng lưu trữ

Full dump có thể gần bằng kích thước memory được capture, nhưng không nhất thiết bằng toàn bộ virtual address space. File có thể được nén hoặc chỉ chứa vùng được chọn.

Các yếu tố ảnh hưởng:

- Resident/committed memory.
- Số thread và kích thước stack.
- Heap size và mapped regions.
- Module count.
- Capture flags và memory filters.
- Compression và storage format.

Dump lớn có thể mất nhiều thời gian ghi, tạo pause, làm đầy disk hoặc làm tăng chi phí upload. Hãy có quota, rate limit, retention và chính sách giữ dump ưu tiên theo severity.

## 29. Thu thập dump trong production

Trước khi bật automatic dump:

1. Xác định loại lỗi cần bắt và cơ chế trigger.
2. Chọn minidump/triage hay full dump.
3. Kiểm tra dung lượng, I/O và tác động pause.
4. Đặt giới hạn số dump theo process/time window.
5. Xác định đường lưu, encryption, ACL và retention.
6. Đồng bộ build ID/symbol artifact.
7. Thử nghiệm capture trong staging.
8. Kiểm tra alert khi dump không được tạo hoặc upload thất bại.

Không nên tạo full dump cho mọi exception nhỏ trong một service có traffic lớn. Dump storm có thể làm sự cố nặng hơn vì disk/network bị quá tải.

## 30. Debugger phân tích dump như thế nào?

Quy trình phân tích thường gồm:

1. Xác định OS, architecture và dump format.
2. Xác định process/thread gây lỗi và exception/signal.
3. Load executable và module đúng phiên bản.
4. Load symbol tương ứng.
5. Chọn thread context cần phân tích.
6. Xem registers và instruction tại PC/IP.
7. Unwind stack và kiểm tra caller chain.
8. Xem memory quanh fault address, SP và pointer liên quan.
9. Kiểm tra các thread khác, lock/wait state và shared object.
10. Đối chiếu log, trace, deployment và runtime metadata.

~~~text
identify dump
  -> match binary and symbols
  -> inspect exception / signal
  -> inspect thread context and registers
  -> unwind stack
  -> inspect memory and modules
  -> correlate other threads and telemetry
~~~

Các lệnh debugger cụ thể phụ thuộc công cụ và OS. Không nên chạy một lệnh đọc memory hoặc evaluate expression tùy tiện nếu expression có side effect hoặc debugger cần execute code trong process.

## 31. Disassembly và register inspection

Khi source line không giải thích được crash, disassemble instruction quanh PC/IP:

- Instruction đang đọc/ghi register hoặc memory nào?
- Pointer được lấy từ register nào?
- Có phép cộng offset gây overflow không?
- Instruction cần CPU feature nào?
- Có vi phạm alignment hoặc access permission không?
- Register có giá trị hợp lý theo calling convention không?

So sánh register với ABI giúp hiểu tham số đầu vào, return value và caller-saved/callee-saved state. Tuy nhiên, compiler optimization có thể tái sử dụng register; không thể luôn suy ra biến source chỉ từ một register.

## 32. Memory inspection và fault address

Khi xem memory:

- Xác định vùng address thuộc module, stack, heap hay mapping nào.
- Kiểm tra quyền read/write/execute.
- Xem pointer có null, stale, misaligned hoặc vượt bounds không.
- Kiểm tra object header/allocator metadata nếu runtime hỗ trợ.
- So sánh dữ liệu với invariant và expected layout.
- Kiểm tra vùng nhớ có được capture đầy đủ hay không.

Không nên dereference một địa chỉ chỉ vì nó xuất hiện trong register. Dump có thể không chứa page tương ứng hoặc pointer có thể đã stale. Debugger báo memory unavailable không nhất thiết có nghĩa địa chỉ đó không tồn tại lúc process chạy.

## 33. Stack corruption và giới hạn unwind

Stack trace có thể bị sai khi:

- Stack overflow.
- Return address bị ghi đè.
- Stack pointer bị thay đổi sai.
- ABI/calling convention bị vi phạm.
- Unwind metadata không khớp.
- Native exception đi qua boundary không được hỗ trợ.
- Dump thiếu memory page cần cho unwind.

Nếu stack bị corrupt, hãy xem register context, disassembly và memory gần SP thay vì tin hoàn toàn vào call stack đã dựng. Có thể cần nhiều thread dump hoặc reproduction với sanitizer/guard mechanism để tìm điểm corruption sớm hơn.

## 34. Optimized code, inlining và tail calls

Build production thường có optimization. Điều này ảnh hưởng debugger:

- Inline function không có frame riêng.
- Tail call có thể loại bỏ frame caller.
- Biến có thể bị constant-fold hoặc register allocation.
- Instruction có thể được reorder.
- Dead code bị loại bỏ.
- Source line mapping có thể không liên tục.

Một stack trace không hiển thị function source không có nghĩa function đó chưa chạy; nó có thể đã được inline. Debug build dễ đọc hơn nhưng có timing và layout khác, nên có thể không tái hiện đúng lỗi production.

## 35. JIT code và runtime-generated code

Trong JIT runtime, machine code được tạo trong lúc chạy. Địa chỉ code có thể không tồn tại trong executable file ban đầu.

Để phân tích cần:

- Runtime version và JIT metadata.
- Mapping từ code address tới method/IL/source.
- Thông tin tiering/recompilation nếu có.
- Native code range và lifetime.
- Managed stack metadata.

Nếu dump không chứa hoặc không đi kèm JIT symbol map, debugger có thể chỉ hiển thị địa chỉ hoặc runtime stub. Một số runtime có cơ chế ghi JIT dump/symbol map riêng; cần cấu hình và lưu cùng build artifact.

## 36. Dump của memory leak và heap growth

Một dump đơn lẻ có thể cho thấy heap đang lớn, nhưng chưa chứng minh leak. Để điều tra:

- Chụp nhiều snapshot theo thời gian hoặc sau các workload tương đương.
- So sánh retained object/heap size.
- Xem allocation site và reference path nếu runtime hỗ trợ.
- Phân biệt memory leak với cache growth, fragmentation hoặc allocator retention.
- Theo dõi native heap ngoài GC heap.
- Đối chiếu memory metrics và request volume.

Với managed runtime, heap snapshot có thể giúp tìm object còn reachable. Với native allocation, cần allocator profiler hoặc memory tracking tương ứng. Process dump chỉ chứa trạng thái tại thời điểm chụp; việc so sánh nhiều dump cần cùng cách capture và môi trường đủ tương đồng.

## 37. Dump và race condition

Dump có thể chụp trạng thái sau khi race đã xảy ra, nhưng không nhất thiết cho biết thứ tự sự kiện dẫn tới race. Một thread có thể đã ghi đè dữ liệu trước thời điểm crash; thread gây crash chỉ là thread đầu tiên chạm vào dữ liệu hỏng.

Kết hợp:

- Thread context và stack của mọi thread.
- Lock/wait state.
- Atomic/shared variable state.
- Logs/traces có timestamp hoặc sequence ID.
- Scheduler/thread events nếu đã thu thập.
- Sanitizer hoặc race detector trong môi trường tái hiện.

Dump không thay thế trace lịch sử. Nếu cần biết thứ tự memory operation, phải có instrumentation hoặc record phù hợp trước khi sự cố xảy ra.

## 38. Dump và deadlock

Đối với deadlock, xem:

- Thread nào đang chờ lock/event/condition.
- Thread nào sở hữu lock nếu debugger/runtime cung cấp.
- Có chu trình wait-for giữa các thread không.
- Thread giữ lock đang chờ resource nào.
- Có lock order inversion không.
- Một thread có đang chờ I/O hoặc callback mà không thể hoàn tất không.

Một thread ở trạng thái wait không đủ chứng minh deadlock. Cần xây dựng dependency graph hoặc so sánh nhiều dump để xác nhận không có progress.

## 39. Metadata phải đi cùng dump

Một dump có thể khó phân tích nếu thiếu thông tin build và môi trường. Nên lưu kèm:

| Metadata | Mục đích |
| --- | --- |
| Timestamp và timezone | Đối chiếu log/incident. |
| OS version/kernel | Diễn giải exception và process behavior. |
| CPU architecture | Chọn register layout và debugger target. |
| Application version/commit | Xác định source/build. |
| Build ID/UUID/PDB identity | Ghép đúng binary và symbol. |
| Runtime version/config | Diễn giải managed/JIT frames. |
| Module list/version | Resolve địa chỉ và dependency. |
| Capture tool/options | Hiểu vùng nhớ và context được giữ. |
| Trigger/reason | Phân biệt crash, hang và manual capture. |
| Correlation ID | Nối dump với request/log/trace. |

Không ghi secret hoặc toàn bộ environment vào metadata chỉ để tiện điều tra. Chỉ giữ các trường cần thiết và bảo vệ chúng như dump.

## 40. Ví dụ quy trình điều tra crash

Giả sử một worker xử lý file thỉnh thoảng crash trong native decoder:

1. Thu thập dump cùng process version, decoder version và architecture.
2. Xác định faulting thread và exception type.
3. Kiểm tra PC/IP nằm trong decoder hay runtime.
4. Resolve symbol đúng build và disassemble quanh instruction lỗi.
5. Xem register chứa pointer, length và offset.
6. Kiểm tra memory mapping và fault address.
7. Xem các thread khác để tìm concurrent mutation hoặc unload.
8. Đối chiếu request ID, file metadata và log trước crash.
9. Tái hiện với input đã được kiểm soát, sanitizer hoặc decoder build có diagnostics.
10. Xác nhận bản sửa bằng test regression và dump mới nếu cần.

Không nên kết luận “decoder có lỗi” chỉ vì PC nằm trong decoder. Pointer có thể đã bị làm hỏng trước đó hoặc caller truyền length không hợp lệ.

## 41. Ví dụ quy trình điều tra hang

Giả sử một service vẫn sống nhưng health check timeout:

1. Chụp thread dump/process dump khi service không phản hồi.
2. Xác định event loop, request worker, GC/runtime thread và exporter thread.
3. Xem thread nào đang block và trên lock/condition/I/O nào.
4. Nếu có thể, chụp thêm dump sau một khoảng thời gian.
5. So sánh stack và wait state để xác định thread có tiến triển không.
6. Dựng wait-for graph và kiểm tra lock ownership.
7. Đối chiếu queue depth, request latency và dependency timeout.
8. Xác định bottleneck là deadlock, starvation, blocking call hay dependency chậm.

Dump hang cần được đối chiếu với telemetry. Một thread chờ network không nhất thiết là deadlock; có thể remote service chậm hoặc timeout không được cấu hình.

## 42. Quyền truy cập và vòng đời của dump

Dump thường chứa dữ liệu process nhạy cảm và có thể giúp người phân tích hiểu cấu trúc nội bộ. Cần:

- Giới hạn ai được trigger capture.
- Giới hạn ai được đọc/tải dump.
- Mã hóa khi truyền và lưu.
- Kiểm soát quyền truy cập symbol/source riêng nếu cần.
- Đặt retention và xóa theo policy.
- Audit việc export/chia sẻ.
- Không gửi dump qua kênh chat hoặc ticket công khai.

Dump của tenant hoặc user khác nhau cần được phân vùng như dữ liệu production tương ứng. Một dump đã được redacted vẫn cần kiểm tra vì có thể còn pointer, path, identifier hoặc secret ở vùng chưa xử lý.

## 43. Chẩn đoán khi dump không hữu ích

| Triệu chứng | Nguyên nhân có thể |
| --- | --- |
| Không có file dump | Core limit, policy, disk full, permission hoặc collector không hoạt động. |
| Stack chỉ có địa chỉ | Thiếu symbol, sai build hoặc module metadata. |
| Symbol hiện tên sai | Symbol không khớp build ID/UUID/PDB identity. |
| Không unwind được | Stack corruption, thiếu unwind metadata hoặc thiếu memory page. |
| Không thấy biến local | Optimization, stripped debug info hoặc variable đã bị loại bỏ. |
| Fault address không nằm trong dump | Vùng memory không được capture hoặc đã unmapped. |
| JIT frame chỉ hiện địa chỉ | Thiếu runtime/JIT symbol map. |
| Dump quá lớn | Full memory capture, nhiều mapping hoặc heap lớn. |
| Capture làm service pause lâu | Memory lớn, I/O chậm hoặc dump được tạo đồng bộ. |
| Hang dump không chỉ ra deadlock | Chỉ có một snapshot hoặc thiếu lock ownership/context. |
| Dump không tái hiện lịch sử race | Dump chỉ là snapshot, không có event history. |
| File dump bị từ chối truy cập | ACL, ownership hoặc secure storage policy. |

### 43.1. Câu hỏi trước khi phân tích sâu

- Dump có đúng process và đúng thời điểm không?
- Architecture/OS có khớp debugger target không?
- Binary và symbols có khớp build identity không?
- Dump có register context và memory region cần thiết không?
- Có exception/signal/fault metadata không?
- Có module list và load address không?
- Có runtime/JIT metadata nếu cần không?
- Có log/trace để đối chiếu timeline không?
- Dump có bị cắt, nén lỗi hoặc thiếu page không?

## 44. Những nhầm lẫn thường gặp

**“Core dump luôn chứa toàn bộ memory.”** Không. Nội dung phụ thuộc policy, dump type và capture options.

**“Stack trace chính là process dump.”** Không. Stack trace chỉ là một phần thông tin có thể được trích từ dump.

**“Faulting instruction luôn là nơi gây ra corruption.”** Không. Nó có thể chỉ là nơi phát hiện dữ liệu đã bị hỏng trước đó.

**“PC và fault address là cùng một địa chỉ.”** Không. PC xác định instruction; fault address có thể là vùng dữ liệu mà instruction truy cập.

**“Frame pointer luôn tồn tại.”** Không. Compiler có thể bỏ frame pointer hoặc dùng register đó cho mục đích khác.

**“Debug symbols từ cùng source là đủ.”** Không. Phải khớp binary build cụ thể.

**“Dump nhỏ không chứa secret.”** Không. Minidump vẫn có thể chứa credential hoặc dữ liệu nhạy cảm.

**“Một hang dump đủ chứng minh deadlock.”** Không. Cần xem lock ownership, dependency và progress qua thời gian.

**“Try/catch có thể tạo dump an toàn sau mọi crash.”** Không. Crash path có thể có heap/lock/stack đã hỏng; handler phải rất hạn chế.

**“Dump cho biết mọi sự kiện đã xảy ra.”** Không. Dump là snapshot, không phải flight recorder hay event history.

## 45. Tình huống tự kiểm tra

**Tình huống A — PC và fault address.** Dump cho thấy RIP nằm trong function xử lý buffer, còn fault address là một địa chỉ không mapped. Hai địa chỉ khác nhau có hợp lý không? **Có.** RIP là vị trí instruction; fault address là vùng memory instruction cố truy cập.

**Tình huống B — Symbol mismatch.** Debugger hiển thị tên function vô lý dù file PDB/DWARF có cùng tên ứng dụng. Cần kiểm tra gì? **Build ID, UUID hoặc PDB GUID/age và đúng binary đã chạy.**

**Tình huống C — Stack unwind.** Stack chỉ hiện một frame sau native crash. Nguyên nhân nào cần xem? **Stack corruption, thiếu unwind metadata, sai ABI hoặc memory page cần unwind không có trong dump.**

**Tình huống D — Crash sau free.** Thread B crash khi đọc object đã giải phóng; thread A trước đó đã free object. Faulting thread có phải nơi bug bắt đầu không? **Không.** Cần tìm nơi ownership/lifetime bị vi phạm trước đó.

**Tình huống E — JIT frame.** Dump cho địa chỉ trong vùng executable memory nhưng không có tên method. Cần dữ liệu gì? **JIT/runtime code map và metadata tương ứng với runtime/build.**

**Tình huống F — Hang.** Một thread đang wait trên mutex trong một dump. Có đủ kết luận deadlock không? **Không.** Cần biết lock owner, wait-for cycle và so sánh progress qua thời gian.

**Tình huống G — Core không được tạo.** Process crash nhưng không có core file. Cần kiểm tra gì? **Core limit, dumpability, kernel pattern/collector, permission và dung lượng filesystem.**

**Tình huống H — Full dump production.** Service xử lý dữ liệu nhạy cảm muốn bật full dump cho mọi crash. Rủi ro gì? **Dump có thể chứa secret/PII, tốn I/O/storage và tạo dump storm; cần policy capture, access và retention.**

**Tình huống I — Frame pointer.** Debugger không tìm thấy frame pointer chain. Có chắc stack bị hỏng không? **Không.** Build tối ưu có thể omit frame pointer; cần unwind metadata phù hợp.

**Tình huống J — Snapshot memory.** Dump không chứa một page mà instruction đã truy cập. Có thể kết luận page chưa tồn tại lúc crash không? **Không.** Capture options hoặc snapshot mechanism có thể đã bỏ page đó.

**Tình huống K — Race condition.** Dump cho thấy object bị hỏng nhưng không có thứ tự write trước đó. Cần thêm gì? **Event tracing, sequence metadata, sanitizer/race detector hoặc reproduction có instrumentation.**

**Tình huống L — Dump privacy.** Minidump được gửi cho vendor để phân tích. Cần làm gì trước? **Kiểm soát dữ liệu, quyền truy cập, encryption, retention và quy trình chia sẻ được phê duyệt.**

## 46. Ghi nhớ

Process dump là snapshot một phần hoặc toàn bộ trạng thái process; core dump, minidump, crash report, thread dump và stack trace có phạm vi khác nhau. Register context cho biết CPU state của thread, trong đó PC/IP xác định instruction, SP xác định stack position, FP/LR hỗ trợ unwind theo kiến trúc và ABI. Fault address có thể khác PC. Call stack được dựng từ context, stack memory và unwind metadata chứ không phải lúc nào cũng là chuỗi frame có sẵn.

Phân tích đáng tin cần binary và symbol đúng build, module/load address, architecture, runtime/JIT metadata nếu có và exception/signal context. Optimization, inlining, tail call, ASLR, stack corruption và dump thiếu memory đều có thể làm debugger hiển thị không đầy đủ. Dump chỉ ghi lại một thời điểm, không thay thế event history hoặc telemetry. Khi thu thập production, phải kiểm soát pause, dung lượng, quyền truy cập, secret và retention; sau đó đối chiếu dump với log/trace và kiểm chứng giả thuyết bằng reproduction hoặc dữ liệu bổ sung.
