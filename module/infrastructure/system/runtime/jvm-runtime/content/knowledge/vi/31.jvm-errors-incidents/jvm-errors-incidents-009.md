# Fatal error, hs_err_pid và định vị luồng, frame gây sự cố

## Mục tiêu bài học

Khi một JVM kết thúc bất thường, log ứng dụng thường chỉ cho biết process đã dừng hoặc một request bị lỗi. Để tìm nguyên nhân, cần đọc dấu vết ở cấp JVM và hệ điều hành. Trên HotSpot, một fatal error thường tạo báo cáo có tên dạng `hs_err_pid<PID>.log`. Báo cáo này ghi lại loại lỗi, địa chỉ lệnh gây sự cố, thread đang liên quan, stack frames, registers, trạng thái JVM, tham số khởi động và thông tin hệ thống. Nếu hệ điều hành được cấu hình phù hợp, một core dump hoặc process dump có thể được tạo để phân tích sâu hơn.

Điểm quan trọng là không kết luận nguyên nhân chỉ từ dòng đầu tiên hoặc từ nhãn problematic frame. Frame đó cho biết vị trí JVM phát hiện lỗi, nhưng lỗi có thể bắt nguồn từ một native library, JNI misuse, dữ liệu bị hỏng từ trước, lỗi JIT/JVM, driver hoặc phần cứng. Tương tự, thread được ghi là current thread thường là thread tại thời điểm fatal error được phát hiện; nó không nhất thiết là nơi dữ liệu bị làm hỏng ban đầu.

Bài học này hướng dẫn cách đọc hs_err log có hệ thống, xác định thread và frame cần điều tra, liên kết địa chỉ máy với binary/symbol đúng phiên bản, và phối hợp báo cáo với core dump, JFR, GC log cùng OS evidence. Bạn sẽ biết cách bảo toàn bằng chứng và viết kết luận có mức độ chắc chắn phù hợp.

Sau bài học, bạn có thể:

- Phân biệt Java exception, Java OutOfMemoryError, process exit và fatal JVM/native error.
- Xác định vị trí hs_err_pid log và hiểu vai trò của ErrorFile option.
- Đọc signal/exception, problematic frame, current thread, native/Java frames và registers.
- Phân biệt Java thread ID, native thread ID, thread name và OS TID.
- Nhận diện các nhóm frame phổ biến và giới hạn của việc suy luận từ một frame.
- Liên kết program counter với shared library, build ID, symbol và source line.
- Phân biệt lỗi trong application native code, JNI, JVM, JIT, GC và môi trường OS.
- Hiểu khi nào cần core dump và cách dùng debugger hoặc jhsdb.
- Ghép hs_err với JFR, GC log, application log và OS event theo timeline.
- Thiết kế quy trình điều tra, tái hiện và báo cáo fatal incident.

## 1. Fatal error khác Java exception như thế nào?

### 1.1. Java exception

Java exception là cơ chế điều khiển lỗi trong ngôn ngữ. Ví dụ:

- NullPointerException.
- IllegalStateException.
- IOException.
- ClassCastException.
- Một exception do application tự định nghĩa.

Nếu exception không được xử lý, thread có thể kết thúc sau khi JVM in stack trace. Thông thường, một uncaught exception trong một thread không làm toàn bộ JVM process crash.

### 1.2. Java OutOfMemoryError

OutOfMemoryError là một Error trong Java runtime. Ví dụ:

- Java heap space.
- Metaspace.
- Direct buffer memory.
- Unable to create native thread.

Đây là lỗi nghiêm trọng ở cấp ứng dụng/runtime nhưng không tự động đồng nghĩa với fatal JVM crash. Process có thể tiếp tục chạy, hoặc application có thể mất khả năng phục vụ.

Các option như `-XX:+ExitOnOutOfMemoryError` hoặc `-XX:+CrashOnOutOfMemoryError` có thể thay đổi hành vi khi OOME xảy ra. Cần đọc đúng tài liệu JDK và cấu hình của process.

### 1.3. Fatal JVM error

Fatal error là lỗi khiến JVM không thể tiếp tục an toàn. Một số nguyên nhân thường gặp:

- Native code truy cập địa chỉ bộ nhớ không hợp lệ.
- JNI code vi phạm contract hoặc làm hỏng heap/native state.
- Lỗi trong JVM hoặc JIT compiler.
- Lỗi runtime khi xử lý GC, class loading hoặc thread state.
- CPU instruction không hợp lệ hoặc lỗi phần cứng.
- Assertion hoặc internal VM error.
- Native library, driver hoặc agent can thiệp vào process.

HotSpot thường cố ghi báo cáo fatal error trước khi process kết thúc. Báo cáo này thường có tên hs_err_pid<PID>.log.

### 1.4. Process có thể chết mà không có hs_err

Không phải mọi process termination đều tạo hs_err log. Ví dụ:

- OS OOM killer gửi SIGKILL.
- Quản trị viên hoặc orchestrator kill process.
- Container bị terminate cưỡng bức.
- Máy bị reset hoặc mất điện.
- JVM không còn khả năng ghi file.
- Crash xảy ra trước khi JVM khởi tạo cơ chế error reporting.
- Process bị kill bởi signal không cho phép xử lý như SIGKILL.

Nếu không có hs_err, điều đó không chứng minh JVM chưa gặp lỗi. Kiểm tra exit code, container events, system journal, Windows Event Viewer hoặc core dump policy.

### 1.5. So sánh nhanh

| Tình huống | Dấu hiệu thường thấy | Toàn JVM có thể tiếp tục? |
|---|---|---|
| Exception được catch | Application xử lý lỗi | Có |
| Uncaught exception | Stack trace và thread kết thúc | Thường có |
| OutOfMemoryError | Java stack trace, có thể OOME handler | Có thể |
| Fatal JVM/native error | hs_err, signal/exception, process termination | Thường không |
| SIGKILL/OOM killer | Exit do OS, có thể không có hs_err | Không |
| Native library abort | Signal/abort, có thể có hs_err và core | Thường không |

## 2. hs_err_pid log được tạo ở đâu?

### 2.1. Tên file mặc định

Trên HotSpot, báo cáo fatal error thường có tên:

~~~text
hs_err_pid<PID>.log
~~~

Nếu không cấu hình đường dẫn khác, JVM thường thử ghi file trong working directory của process. Working directory là thư mục hiện hành của process, không nhất thiết là thư mục chứa file JAR hoặc thư mục terminal đang mở.

Nếu không thể tạo file tại vị trí mặc định, JVM có thể thử vị trí temporary theo cơ chế của runtime/platform. Vì vậy, cần kiểm tra stderr, service logs, container filesystem và thư mục tạm thay vì chỉ tìm cạnh JAR.

### 2.2. Chỉ định ErrorFile

Có thể chỉ định đường dẫn bằng option:

~~~bash
-XX:ErrorFile=/var/log/my-service/hs_err_pid%p.log
~~~

Placeholder phổ biến:

- %p: process ID.
- %t: timestamp.

Ví dụ:

~~~bash
-XX:ErrorFile=/var/log/my-service/hs_err_pid%p_%t.log
~~~

Đường dẫn cần tồn tại hoặc có khả năng được tạo theo quyền của process. User chạy JVM phải có quyền ghi. Trong container, volume phải được mount và còn dung lượng.

### 2.3. Windows

Trên Windows có thể dùng:

~~~text
-XX:ErrorFile=C:\service-diagnostics\hs_err_pid%p.log
~~~

Kiểm tra service account có quyền ghi thư mục. Đường dẫn có dấu cách cần được quote đúng trong service wrapper hoặc command line.

### 2.4. Không nhầm ErrorFile với core dump

ErrorFile là báo cáo text do JVM tạo. Core dump là ảnh chụp process memory/register/thread do OS hoặc runtime dump mechanism tạo.

Hai artifact có mục đích khác nhau:

- hs_err giúp xác định signal, thread, frame và trạng thái VM.
- Core dump cho phép debugger kiểm tra registers, memory, native stack và các thread tại thời điểm dump.

Có hs_err không bảo đảm có core dump; có core dump cũng không bảo đảm hs_err được ghi đầy đủ.

### 2.5. Bảo toàn file gốc

Khi tìm được hs_err:

1. Copy file gốc sang khu vực điều tra có quyền truy cập hạn chế.
2. Ghi thời gian, hostname/container, PID và process start time.
3. Ghi kích thước và checksum nếu cần bảo toàn bằng chứng.
4. Không sửa trực tiếp file gốc.
5. Tạo bản trích xuất hoặc ghi chú riêng khi chia sẻ.

Báo cáo có thể chứa command line, environment details, đường dẫn nội bộ, thread names và dữ liệu runtime nhạy cảm.

## 3. Cấu trúc thường gặp của hs_err log

Nội dung và thứ tự section phụ thuộc JDK, OS và loại lỗi. Một báo cáo có thể chứa các phần sau:

| Section | Câu hỏi được trả lời |
|---|---|
| Fatal error header | Lỗi/signal nào được phát hiện? |
| Problematic frame | PC đang nằm ở frame hoặc module nào? |
| Current thread | Thread nào đang liên quan khi lỗi được phát hiện? |
| Native frames | Native/VM stack tại thời điểm lỗi ra sao? |
| Java frames | Java call path liên quan là gì? |
| Registers | Register values và PC/SP/BP ở thời điểm lỗi? |
| Stack information | Stack bounds, stack slots và memory mapping? |
| Process/VM state | JVM đang ở trạng thái nào? |
| Heap/GC information | Heap và collector có thông tin gì tại thời điểm lỗi? |
| VM arguments | JVM được khởi động với flags nào? |
| Environment | OS, CPU, libraries và environment ra sao? |
| Loaded libraries | Binary/native libraries nào đã được load? |
| Core dump information | Core dump có được tạo hoặc yêu cầu không? |

Không phải file nào cũng có đủ mọi section. Một số phần có thể bị lược bỏ nếu crash làm hỏng stack hoặc JVM không thể hoàn tất error reporting.

### 3.1. Đọc từ trên xuống

Khi bắt đầu, tập trung theo thứ tự:

1. Fatal error type và signal/exception.
2. Problematic frame.
3. Current thread và thread state.
4. Native frames và Java frames.
5. Registers và program counter.
6. Process/VM state.
7. VM arguments và environment.
8. Loaded libraries và core dump status.

Đừng bắt đầu bằng việc đọc hàng trăm dòng library map nếu chưa biết frame hoặc thread cần tìm.

## 4. Hiểu signal và exception code

### 4.1. Linux/Unix signals

Một số signal có thể xuất hiện trong fatal error report:

| Signal | Ý nghĩa khái quát | Điều cần kiểm tra |
|---|---|---|
| SIGSEGV | Truy cập memory không hợp lệ | Null/invalid pointer, use-after-free, corruption |
| SIGBUS | Lỗi truy cập memory/bus | Alignment, mapped file, hardware hoặc OS condition |
| SIGILL | Instruction không hợp lệ | CPU feature, corrupted code, binary compatibility |
| SIGFPE | Arithmetic exception hoặc floating-point trap | Native arithmetic, compiler/runtime behavior |
| SIGABRT | Process chủ động abort | Assertion, abort trong library, internal fatal path |

Signal chỉ là loại sự kiện. Ví dụ SIGSEGV không tự xác định library nào có bug; nó chỉ cho biết process gặp memory access fault.

### 4.2. Windows exception code

Một mã thường gặp là:

~~~text
EXCEPTION_ACCESS_VIOLATION (0xc0000005)
~~~

Mã này biểu thị truy cập bộ nhớ không hợp lệ. Debugger có thể cho biết read/write/execute access và địa chỉ liên quan.

Một số lỗi khác có thể liên quan illegal instruction hoặc stack overflow. Cần xem exception code, fault address và context trong Windows dump/debugger.

### 4.3. Signal không phải root cause

Một native library có thể ghi sai pointer trước đó rồi process chỉ crash ở lần dereference sau. Thread và frame tại thời điểm crash là nơi phát hiện hậu quả, không nhất thiết là nơi gây corruption.

Do đó, phải kiểm tra call path, ownership/lifetime của native memory và lịch sử operation trước thời điểm crash.

## 5. Problematic frame là gì?

### 5.1. Vai trò của problematic frame

Problematic frame thường chỉ frame liên quan trực tiếp tới program counter hoặc instruction mà JVM ghi nhận khi fatal error xảy ra.

Ví dụ minh họa:

~~~text
# Problematic frame:
# C  [libimagecodec.so+0x18a40]  decode_block+0x70
~~~

Điều này cho biết PC nằm trong native library libimagecodec.so tại offset được hiển thị. Nó chưa chứng minh library đó tự gây lỗi; library có thể nhận pointer đã bị hỏng từ caller hoặc dữ liệu không hợp lệ.

### 5.2. Các marker frame phổ biến

HotSpot có thể dùng các ký hiệu để phân loại frame. Các marker thường gặp gồm:

- C: native C/C++ frame.
- j: interpreted Java frame.
- J: compiled Java frame.
- V: VM/internal frame hoặc frame thuộc code của VM theo cách hiển thị của runtime.

Cách hiển thị có thể khác theo phiên bản và tool. Hãy đọc phần chú giải trong file hoặc tài liệu của JDK tương ứng; không xem danh sách này là đầy đủ cho mọi build.

### 5.3. Frame nằm trong libjvm

Nếu problematic frame trỏ tới libjvm hoặc code của VM, có thể là:

- Lỗi JVM/JIT/GC.
- Corrupted state do JNI/native library gây ra trước đó.
- Invalid assumption từ agent hoặc instrumentation.
- Binary mismatch hoặc bug chỉ xuất hiện với một workload.
- Hardware/OS issue ảnh hưởng memory/code execution.

Không kết luận ngay “JDK bug”. Cần exact JDK build, core dump, reproduction và stack context.

### 5.4. Frame nằm trong thư viện bên thứ ba

Nếu frame trỏ tới libfoo.so, DLL hoặc dylib:

- Ghi đúng path và version.
- Xác định binary build ID/hash.
- Kiểm tra symbol và source tương ứng.
- Xác định library được gọi từ Java/JNI hay thread native riêng.
- Kiểm tra ownership, lifetime và thread-safety của dữ liệu truyền qua boundary.
- Tái hiện với library version khác nếu có controlled test.

### 5.5. Frame là compiled Java method

Nếu frame là JIT compiled Java method, cần xem thêm:

- Java method/class được hiển thị.
- Compile ID hoặc compilation metadata nếu có.
- JDK build và compiler tier.
- Deoptimization/compilation events trước crash.
- Có native call, unsafe operation, off-heap access hoặc agent instrumentation trong call path không.

Một compiled Java frame không tự chứng minh lỗi nằm trong JIT. Nó có thể chỉ là caller tại thời điểm fault.

## 6. Xác định thread gây sự cố

### 6.1. Current thread

hs_err thường có section Current thread, ví dụ:

~~~text
Current thread (0x000001f4a1234000):
  JavaThread "http-worker-17" [_thread_in_native,
  id=18432, stack(0x000000a1b2c00000,0x000000a1b2d00000)]
~~~

Đây là ví dụ minh họa, không phải format cố định. Dòng này có thể cung cấp:

- Internal thread address.
- Java thread name.
- Thread state.
- OS/native thread ID.
- Stack address bounds.

Current thread thường là thread đang được xử lý khi fatal error được phát hiện. Nếu lỗi xảy ra trong VM thread hoặc GC worker, tên thread có thể phản ánh runtime worker thay vì request thread.

### 6.2. Java thread ID và native thread ID

Không nhầm các định danh:

- **Java Thread ID:** ID do Java runtime/API expose.
- **Native thread ID (nid):** định danh thread ở cấp OS hoặc native runtime.
- **Internal thread pointer/address:** địa chỉ cấu trúc thread nội bộ HotSpot.
- **PID:** process ID của JVM.
- **TID:** thread ID theo cách OS/tool hiển thị.

Trong hs_err, trường id có thể là OS thread ID trong format của runtime. Không mặc định nó bằng Thread.getId() hoặc ThreadMXBean ID.

### 6.3. Chuyển đổi định danh

Trên Linux, nid có thể được hiển thị dạng hexadecimal. Ví dụ nid=0x47f0 tương ứng decimal 18416. Dùng conversion chính xác trước khi đối chiếu với top -H, pidstat hoặc /proc.

Không chỉ so sánh chuỗi thread name vì nhiều pool có thể dùng tên lặp lại.

### 6.4. Thread state

Các state thường gặp trong HotSpot có thể gồm:

- _thread_in_Java.
- _thread_in_native.
- _thread_in_vm.
- _thread_blocked.
- _thread_new hoặc state tương tự.

Tên cụ thể phụ thuộc runtime. State cho biết JVM đang phân loại thread ở thời điểm ghi; không phải đầy đủ Java Thread.State hoặc OS scheduler state.

Ví dụ, _thread_in_native cho biết thread đang ở native code boundary. Nó không tự chứng minh native code là nguyên nhân; cần xem native frames và caller Java frames.

### 6.5. Nếu current thread là GC worker

Nếu current thread có tên liên quan GC, hãy xem:

- GC phase đang chạy.
- GC log/JFR event gần timestamp crash.
- Collector và worker count.
- Heap occupancy và reserve/evacuation state.
- Có JNI/native corruption trước đó không.
- Crash có lặp lại với cùng JDK/collector không.

GC thread là nơi fault được phát hiện có thể do GC đang truy cập object graph đã bị corruption từ trước.

### 6.6. Nếu current thread là VM thread

VM thread xử lý một số operation nội bộ như safepoint coordination và VM operations. Nếu crash trên VM thread:

- Xem VM state và operation đang thực hiện.
- Đối chiếu safepoint/GC/class unloading events.
- Xem các native agents hoặc JNI calls trước đó.
- Kiểm tra exact JDK build và known issues.

Không kết luận VM thread là nguồn gốc lỗi chỉ vì nó là current thread.

## 7. Đọc native frames và Java frames

### 7.1. Native frames

Native frames có thể chỉ ra:

- Native library và symbol.
- Offset trong binary.
- Caller chain.
- Boundary giữa JVM, JNI và thư viện bên ngoài.

Ví dụ minh họa:

~~~text
Native frames:
C  [libcodec.so+0x18a40]  decode_block+0x70
C  [libcodec.so+0x19420]  decode_image+0x110
C  [libjvm.so+0x7c1234]  Java_com_example_Codec_decode
j  com.example.Codec.decode0([B)I+0
J  com.example.ImageService.render(ImageService.java:82)
~~~

Stack format và frame marker có thể khác. Mục đích là lần theo chuỗi caller từ fault frame về Java entry point.

### 7.2. Java frames

Java frames có thể hiển thị:

- Class và method.
- Bytecode/interpreted hoặc compiled state.
- Source line nếu debug/source metadata có sẵn.
- Inlined logical frames tùy runtime/tool.

Nếu source line không có, không có nghĩa method không tồn tại; có thể thiếu debug metadata hoặc binary không khớp.

### 7.3. Native boundary

JNI method có thể chuyển từ Java sang native code. Khi fault xảy ra trong native code, Java frames phía dưới giúp tìm caller. Cần xác định:

- Java method gọi JNI.
- Dữ liệu truyền vào native function.
- Buffer size và lifetime.
- Thread ownership.
- Có giữ pointer sau khi JNI call kết thúc không.
- Có vi phạm JNI local/global reference rules không.

### 7.4. Stack không đầy đủ

Stack có thể bị hỏng hoặc bị cắt. Một số native frames không được unwind chính xác nếu thiếu unwind metadata hoặc symbols. Nếu stack thiếu caller, dùng core dump và debugger để kiểm tra thêm.

## 8. Registers và program counter

### 8.1. Program counter (PC)

PC là địa chỉ instruction đang được thực thi hoặc instruction liên quan tới fault. Nó giúp liên kết problematic frame với binary/module.

Ví dụ:

~~~text
Registers:
RIP=0x00007f1234568a40
RSP=0x00007f1200abc000
RBP=0x00007f1200abc080
~~~

Trên kiến trúc khác, register names có thể là PC, LR, SP, FP hoặc các tên riêng. Không hard-code x86-64 register names.

### 8.2. Fault address

Một số report ghi địa chỉ memory mà instruction truy cập gây lỗi. Địa chỉ đó có thể là null, unmapped hoặc không có quyền truy cập.

So sánh PC và fault address:

- PC: instruction nằm ở đâu.
- Fault address: memory location được truy cập gây fault.

Hai địa chỉ có vai trò khác nhau. Fault address không phải địa chỉ của frame.

### 8.3. Disassembly

Nếu có exact binary và symbols, disassemble instruction quanh PC. Kiểm tra:

- Instruction đang load/store hay branch.
- Register nào chứa pointer.
- Pointer có null hoặc invalid không.
- Offset truy cập có hợp lý với struct/array layout không.
- Binary có khớp build ID của process không.

Không dùng binary khác version để diễn giải PC offset.

### 8.4. Stack slots và memory mapping

hs_err có thể ghi stack bounds, top of stack hoặc mapping information. Dữ liệu này giúp debugger xác định stack có hợp lệ và địa chỉ thuộc vùng nào.

Không đọc stack dump như dữ liệu source-level chắc chắn; stack có thể chứa pointer, primitive values, stale values hoặc dữ liệu bị corruption.

## 9. Liên kết problematic frame với binary và source

### 9.1. Xác định đúng thư viện

Ghi đầy đủ:

- Library path.
- Library version.
- File size và timestamp.
- Build ID hoặc hash.
- Architecture.
- Runtime search path nếu cần.
- Package/container image digest.

Tên file giống nhau không bảo đảm binary giống nhau. Một thư viện được cập nhật nhưng giữ cùng filename có thể có layout/offset khác.

### 9.2. Symbol resolution

Trên Linux, nếu có debug symbols và địa chỉ/offset phù hợp:

~~~bash
addr2line -Cfipe libcodec.so 0x18a40
~~~

Hoặc dùng công cụ symbol tương ứng của toolchain. Cần xác minh offset là relative offset trong module, không phải absolute process address.

Trên Windows có thể cần PDB đúng build. Trên macOS có thể cần dSYM tương ứng. Symbol của build khác có thể trả source line sai.

### 9.3. Build ID và symbol server

Giữ build ID/hash của native library. Nếu binary đã strip symbols, lấy debug package hoặc symbol artifact đúng build từ CI/release pipeline.

Không ghép một PDB/dSYM chỉ vì tên module trùng nhau.

### 9.4. JDK symbols

Nếu problematic frame nằm trong libjvm, cần exact JDK vendor/build và symbol package phù hợp. Một patch release khác có thể đổi offset và layout.

Ghi cả java -version, VM version, vendor, runtime image và package/build metadata.

## 10. Phân biệt các nhóm nguyên nhân

### 10.1. JNI misuse

Dấu hiệu có thể gồm:

- Problematic frame trong native library được gọi từ JNI.
- Java frames cho thấy method native tương ứng.
- Crash xuất hiện với input hoặc concurrency nhất định.
- Native pointer/reference được giữ qua thời điểm không hợp lệ.
- Buffer size hoặc lifetime không được kiểm tra.

Kiểm tra JNI references, array/string access/release, direct buffer address, thread attachment và ownership.

### 10.2. Native memory corruption

Một write sai có thể làm hỏng object hoặc metadata, nhưng crash chỉ xảy ra sau đó ở một frame khác.

Dấu hiệu:

- Crash location thay đổi giữa các lần chạy.
- Problematic frame không ổn định.
- Crash xuất hiện trong GC, JIT hoặc VM operation.
- Core dump cho thấy pointer/metadata không hợp lệ.
- Native sanitizer hoặc allocator checks phát hiện lỗi sớm hơn.

Dùng AddressSanitizer/UndefinedBehaviorSanitizer hoặc native debugging trên build phù hợp nếu có thể. Không bật instrumentation nặng trên production mà chưa đánh giá.

### 10.3. JVM/JIT bug

Dấu hiệu có thể gồm:

- Crash lặp lại với cùng method và JDK build.
- Frame thuộc compiled code hoặc libjvm.
- Deoptimization/compilation events có pattern bất thường.
- Vấn đề chỉ xuất hiện ở một compiler tier hoặc flag set.
- Có reproduction nhỏ và deterministic.

Thu exact JDK build, flags, JFR, hs_err và core dump. Thử trên patch JDK khác trong môi trường test để kiểm tra regression, nhưng không đổi production trước khi có kế hoạch.

### 10.4. GC-related failure

Nếu crash xảy ra trong GC worker hoặc GC phase:

- Đọc GC logs trước crash.
- Kiểm tra collector và flags.
- Xem heap occupancy, reserve, evacuation failure và reference processing.
- Kiểm tra native code có giữ pointer tới object/array qua JNI sai cách không.
- Tìm dấu hiệu heap corruption trước GC.

GC có thể là nơi phát hiện corruption, không nhất thiết là nơi tạo corruption.

### 10.5. Native library/driver

Kiểm tra version, ABI compatibility, architecture, thread safety, allocator ownership, lifecycle và known issues. Native driver có thể được gọi từ thread pool hoặc thread native riêng.

### 10.6. OS, CPU và phần cứng

Xem system logs, machine check events, kernel messages, memory errors, CPU feature flags, container limits và filesystem. SIGBUS hoặc SIGILL đôi khi liên quan mapping, binary compatibility hoặc hardware conditions.

## 11. Core dump: khi nào và vì sao cần?

### 11.1. Vai trò của core dump

Core dump lưu trạng thái process tại thời điểm crash theo cơ chế OS. Nó có thể chứa:

- Memory mappings.
- Thread contexts và registers.
- Native stacks.
- Heap/native memory pages.
- Loaded module information.
- Signal/exception context.

Core dump cho phép debugger truy vấn nhiều thread và memory mà hs_err text không thể hiển thị đầy đủ.

### 11.2. Kích thước và bảo mật

Core dump có thể rất lớn, đôi khi gần với lượng memory của process được dump. Nó có thể chứa secrets và dữ liệu người dùng.

Trước khi bật:

- Kiểm tra disk capacity và quota.
- Kiểm tra core size limit.
- Kiểm tra core dump destination/pattern.
- Xác định retention và access control.
- Xác định transfer/encryption.
- Thử nghiệm trên staging.

### 11.3. Linux core dump

Một số lệnh kiểm tra phổ biến:

~~~bash
ulimit -c
cat /proc/sys/kernel/core_pattern
~~~

Trên hệ thống dùng systemd-coredump, có thể kiểm tra:

~~~bash
coredumpctl list
coredumpctl info <PID>
~~~

Cấu hình cụ thể phụ thuộc distribution, systemd, container runtime và quyền. Core dump có thể bị vô hiệu hóa hoặc được lưu ở service khác.

### 11.4. Windows dump

Windows có thể tạo process dump qua Windows Error Reporting LocalDumps, ProcDump hoặc công cụ debugging. Cần xác định dump type, destination, quota và policy của tổ chức.

Không giả định Windows sẽ tạo dump chỉ vì hs_err tồn tại.

### 11.5. Core dump và hs_err phải cùng một process

Đối chiếu PID, process start time, timestamp, executable, JDK build và signal. PID có thể được tái sử dụng; không ghép core và hs_err chỉ bằng PID filename.

## 12. Phân tích core dump bằng debugger

### 12.1. GDB trên Linux

Ví dụ:

~~~bash
gdb /path/to/java /path/to/core
~~~

Một số lệnh hữu ích:

~~~gdb
info threads
thread apply all bt
thread <N>
bt
info registers
x/i $pc
info sharedlibrary
~~~

Các lệnh giúp liệt kê threads, xem backtrace, registers, instruction tại PC và loaded libraries. Cần exact executable, shared libraries và symbols để kết quả có ý nghĩa.

### 12.2. LLDB

Ví dụ mở core:

~~~bash
lldb /path/to/java -c /path/to/core
~~~

Lệnh thường dùng:

~~~text
thread list
thread backtrace all
thread select <index>
register read
disassemble --pc
image list
~~~

Command cụ thể và khả năng đọc core phụ thuộc OS, LLDB version và dump format.

### 12.3. jhsdb

JDK có thể cung cấp jhsdb để phân tích core hoặc attach vào process đang chạy. Ví dụ:

~~~bash
jhsdb jstack --exe /path/to/java --core /path/to/core
jhsdb jmap --exe /path/to/java --core /path/to/core
~~~

Một số subcommand khác có thể hữu ích như clhsdb. Cú pháp và platform support thay đổi theo JDK; xem jhsdb --help và trợ giúp của subcommand.

### 12.4. Không dùng tool tùy ý lên core nhạy cảm

Core chứa dữ liệu memory. Chỉ phân tích trên máy/volume được phép, giới hạn quyền và không upload lên dịch vụ công cộng nếu chưa có phê duyệt.

## 13. Liên kết hs_err với JFR, GC log và application log

### 13.1. Tạo timeline

Ghi lại:

- Wall-clock timestamp trong hs_err.
- JVM uptime.
- PID và process start time.
- JFR recording start/end.
- GC log timestamp/uptime.
- Application request/error timestamp.
- OS event timestamp.
- Container restart/termination event.

Dùng cả wall-clock và uptime vì clock có thể bị lệch hoặc điều chỉnh.

### 13.2. JFR trước crash

Nếu recording được cấu hình từ trước, JFR có thể cung cấp:

- Execution samples.
- Compilation/deoptimization events.
- GC phases.
- Thread lifecycle và park.
- Monitor contention.
- Allocation samples.
- File/socket I/O events tùy settings.

Một số cấu hình có thể dump recording khi JVM exit hoặc giữ recording trên disk. Cần kiểm tra JFR start options và retention trước incident. Không giả định recording luôn được ghi hoàn chỉnh sau fatal crash.

### 13.3. GC logs

Đọc các event gần thời điểm crash:

- Collection cause.
- Pause/phase durations.
- Heap before/after.
- Concurrent phases.
- Evacuation failure hoặc warning nếu có.
- Safepoint timing.

Một GC event ngay trước crash là tương quan thời gian; chưa đủ chứng minh GC gây crash.

### 13.4. Application logs

Tìm:

- Request hoặc message cuối cùng.
- Input size/type.
- Native operation đang chạy.
- Deployment/configuration change.
- Retry storm hoặc traffic spike.
- Shutdown/restart signal.
- Thread/task identity nếu log có correlation ID.

Không giả định log cuối cùng là operation gây lỗi; buffered logging có thể chưa flush hoặc thứ tự log giữa thread có thể khác.

### 13.5. OS/container logs

Kiểm tra:

- OOM killer.
- Container termination reason.
- Signal delivery.
- Disk full.
- Native library load failure.
- Kernel memory/hardware error.
- CPU throttling hoặc resource limits.
- Process supervisor restart.

Nếu process bị SIGKILL, hs_err có thể không có vì JVM không có cơ hội chạy error handler.

## 14. Quy trình điều tra fatal incident

### Bước 1: Bảo toàn bằng chứng

Thu hs_err, core dump nếu có, application logs, GC logs, JFR và OS/container events. Không chỉnh sửa file gốc.

### Bước 2: Xác minh identity

Ghi hostname/container, PID, process start time, JDK vendor/version, executable path, architecture và deployment image digest.

### Bước 3: Đọc fatal header

Ghi signal/exception, fault address, problematic frame và timestamp. Phân biệt fatal VM error với Java exception/OOME.

### Bước 4: Xác định current thread

Ghi thread name, native ID, state, stack bounds và thread role. Đối chiếu OS TID nếu cần.

### Bước 5: Lần theo stack

Đọc native frames và Java frames. Tìm JNI/native boundary, caller, library path và source line. Xem frame marker theo chú giải của runtime.

### Bước 6: Xác minh binary và symbols

Lấy exact JDK/native library build. Đối chiếu build ID/hash, symbols và architecture. Không dùng symbol của build khác.

### Bước 7: Ghép timeline

Đặt hs_err timestamp cạnh JFR, GC logs, application logs và OS events. Phân biệt event trước crash với event chỉ trùng thời gian.

### Bước 8: Phân loại giả thuyết

Ví dụ:

- JNI/native memory misuse.
- Third-party library/driver bug.
- JVM/JIT/GC bug.
- Native allocator issue.
- OS/hardware/binary compatibility.
- Process bị kill từ bên ngoài.

Mỗi giả thuyết cần bằng chứng hỗ trợ và dữ liệu còn thiếu.

### Bước 9: Phân tích core nếu có

Dùng debugger với exact executable, libraries và symbols. Kiểm tra all threads, registers, PC, native backtrace và memory quanh fault address.

### Bước 10: Tái hiện có kiểm soát

Dùng input, concurrency và runtime tương đương trên staging. Thử một thay đổi tại một thời điểm: JDK patch, library version, collector, compiler mode hoặc native feature.

### Bước 11: Kết luận và giảm rủi ro

Ghi mức độ chắc chắn, phạm vi ảnh hưởng, mitigation và bằng chứng cần thêm. Không áp dụng workaround làm giảm crash nhưng che memory corruption mà không có đánh giá.

## 15. Ví dụ: crash trong native codec

Giả sử hs_err cho thấy:

~~~text
SIGSEGV
Problematic frame:
C  [libcodec.so+0x18a40] decode_block+0x70

Current thread:
JavaThread "image-worker-12" [_thread_in_native, nid=0x47f0]

Native frames:
C  [libcodec.so+0x18a40] decode_block+0x70
C  [libcodec.so+0x19420] decode_image+0x110
C  [libjvm.so+0x...] Java_com_example_Codec_decode
j  com.example.Codec.decode0([B)I
J  com.example.ImageService.render(ImageService.java:82)
~~~

Quy trình:

1. Xác nhận libcodec.so đúng version/build.
2. Chuyển nid 0x47f0 sang OS TID để tìm thread trong core hoặc OS logs.
3. Resolve offset 0x18a40 bằng debug symbols đúng build.
4. Xem fault address và instruction tại PC.
5. Kiểm tra byte array/direct buffer truyền vào JNI.
6. Kiểm tra library có giữ pointer sau khi JNI method trả về không.
7. Kiểm tra input size, bounds và concurrent access.
8. Tái hiện bằng input tương tự trên staging.

Kết luận ban đầu phù hợp là fault được phát hiện trong native codec trên thread image-worker-12. Chưa đủ bằng chứng để kết luận codec tự làm hỏng memory; pointer có thể đã invalid trước khi decode_block truy cập.

## 16. Ví dụ: problematic frame nằm trong libjvm

Giả sử:

~~~text
SIGSEGV
Problematic frame:
V  [libjvm.so+0x7c1234]
Current thread:
JavaThread "GC Thread#2" [_thread_in_vm, nid=0x2a10]
~~~

Các bước:

1. Ghi exact JDK vendor/build và architecture.
2. Lấy core dump và symbols của đúng libjvm.
3. Đọc GC log/JFR events gần thời điểm crash.
4. Kiểm tra collector, heap size và flags.
5. Xem thread dump/core có dấu hiệu heap/object metadata corruption không.
6. Kiểm tra JNI/native library đã chạy trước đó.
7. Tái hiện trên cùng JDK và thử patch khác trong môi trường test.

Frame trong libjvm và GC worker là bằng chứng quan trọng, nhưng vẫn có thể là nơi JVM phát hiện corruption đã xảy ra trước đó.

## 17. Ví dụ: process biến mất mà không có hs_err

Giả sử orchestrator báo container exit code 137, không tìm thấy hs_err.

Có thể là process nhận SIGKILL, thường do OOM killer hoặc termination cưỡng bức. Điều tra:

1. Kiểm tra container last state và termination reason.
2. Xem cgroup memory.current, memory.max và memory.events.
3. Kiểm tra kernel/system logs và OOM killer record.
4. Đối chiếu RSS, heap, NMT và native memory metrics trước khi chết.
5. Kiểm tra restart/termination policy.
6. Xác định có core dump hay không; SIGKILL thường không cho JVM cơ hội ghi hs_err.

Exit code 137 thường liên quan SIGKILL trong container conventions, nhưng cần xác nhận runtime/orchestrator cụ thể. Không kết luận OOM chỉ từ code 137.

## 18. Những lỗi diễn giải thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| Problematic frame là root cause chắc chắn | Nó thường là nơi fault được phát hiện |
| Current thread luôn là thread làm hỏng dữ liệu | Nó là thread tại thời điểm lỗi được phát hiện |
| Frame trong libjvm chứng minh JVM bug | Native corruption có thể được phát hiện trong VM code |
| Frame trong native library chứng minh library tự gây lỗi | Caller có thể truyền pointer/dữ liệu đã hỏng |
| SIGSEGV luôn là null pointer | Có thể là use-after-free, buffer overrun hoặc invalid mapping |
| Có hs_err thì chắc chắn có core dump | Hai artifact có cơ chế tạo khác nhau |
| Không có hs_err nghĩa không có crash | SIGKILL, OOM killer hoặc lỗi ghi file có thể không tạo report |
| Thread id trong hs_err bằng Thread.getId() | Native ID và Java thread ID khác nhau |
| PID đủ để ghép artifact | PID có thể được tái sử dụng |
| Stack luôn đầy đủ | Corruption hoặc thiếu symbols có thể làm stack không hoàn chỉnh |
| Một event GC ngay trước crash chứng minh GC gây lỗi | Cần causal evidence và core/stack analysis |
| Binary cùng tên là cùng build | Cần build ID/hash và exact symbols |
| Exit code 137 luôn là OOM | Có thể là SIGKILL từ nguyên nhân khác |

## 19. Mẫu báo cáo fatal incident

Một báo cáo hữu ích có thể theo cấu trúc:

~~~text
Incident:
- Service / version:
- Host / container:
- PID / process start time:
- JDK vendor / full version:
- OS / architecture:
- Timestamp / JVM uptime:

Fatal error:
- Signal / exception:
- Fault address:
- Problematic frame:
- Current thread name:
- Native thread ID:
- Thread state:

Stack analysis:
- Native frames:
- Java frames:
- JNI/native boundary:
- Library path / version / build ID:
- PC offset / resolved symbol:

Correlated evidence:
- hs_err path:
- Core dump path:
- JFR recording:
- GC log:
- Application log:
- OS/container events:

Hypotheses:
- Supported by evidence:
- Not yet verified:
- Missing evidence:

Impact and mitigation:
- Affected instances:
- User impact:
- Temporary mitigation:
- Reproduction status:
- Next validation:
~~~

Ghi rõ đâu là quan sát trực tiếp, đâu là giả thuyết và đâu là kết luận đã được tái hiện.

## 20. Checklist đọc hs_err và định vị frame

- Đã bảo toàn hs_err gốc và ghi checksum chưa?
- Đã xác định đúng PID, process start time và container chưa?
- JDK vendor/version/build có được ghi không?
- Signal/exception code và fault address có được xác định không?
- Problematic frame đã được đọc cùng module path và offset chưa?
- Current thread name, native ID và state có được ghi không?
- Native frames và Java frames có được lần theo không?
- Có phân biệt native ID với Java thread ID không?
- Binary và symbols có đúng build ID/hash không?
- PC và fault address có được phân biệt không?
- Có xem registers/disassembly khi cần không?
- Core dump có được tạo và ghép đúng process không?
- JFR/GC/application/OS logs có cùng timeline không?
- Có kiểm tra SIGKILL/OOM killer/container termination không?
- Giả thuyết JNI/native/JVM/GC/OS có bằng chứng riêng không?
- Kết luận có nêu giới hạn và mức độ chắc chắn không?
- Artifact có được bảo vệ vì có thể chứa secrets không?

## Ghi nhớ

hs_err_pid là báo cáo quan trọng khi HotSpot gặp fatal JVM/native error, nhưng nó không tự chỉ ra root cause. Hãy đọc signal/exception, problematic frame, current thread, native/Java frames và registers; phân biệt PC với fault address, Java thread ID với native TID, và command duration với thời điểm crash. Problematic frame thường là nơi fault được phát hiện; corruption có thể bắt đầu ở một operation trước đó. Dùng exact JDK/library binaries và symbols để resolve offset, ghép báo cáo với core dump, JFR, GC log, application log và OS/container events trên cùng timeline. Core dump cho phép debugger xem thêm threads, registers và memory nhưng có thể rất lớn và chứa secrets. Nếu process bị SIGKILL hoặc OOM killer, hs_err có thể không được tạo. Kết luận tốt phải tách quan sát khỏi giả thuyết, nêu thread/frame và bằng chứng cụ thể, rồi đề xuất reproduction hoặc phép đo tiếp theo để xác nhận nguyên nhân.

