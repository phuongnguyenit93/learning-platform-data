# Core dump, thư viện native và thông tin cần cho phân tích sâu

## 1. Khi nào cần core dump và phân tích native?

Một ứng dụng Java có thể gặp nhiều loại lỗi khác nhau: exception do code Java, OutOfMemoryError, process bị hệ điều hành kết thúc, hoặc JVM/native code crash. Mỗi loại để lại bằng chứng khác nhau.

Core dump là bản ghi trạng thái bộ nhớ và một phần trạng thái process tại thời điểm process crash hoặc được yêu cầu dump. Nó có thể giúp debugger phân tích:
- Native stack của các thread.
- Program counter, registers và signal/exception tại thời điểm lỗi.
- Shared library đã được load.
- Native heap và các vùng memory mapping.
- Trạng thái runtime/JVM nếu debugger và symbol phù hợp.

HotSpot thường ghi thêm fatal error log, thường có tên dạng hs_err_pid<pid>.log. File này tóm tắt loại lỗi, thread gặp lỗi, problematic frame, native stack, JVM flags, phiên bản runtime và một số thông tin process.

Core dump và fatal error log bổ sung cho nhau. Log thường dễ đọc và nhỏ hơn; core dump có dữ liệu sâu hơn nhưng lớn, nhạy cảm và cần symbol chính xác.

Không phải mọi lỗi Java đều cần core dump. Một NullPointerException hoặc validation exception thông thường không phải native crash. OutOfMemoryError: Java heap space thường cần GC log, heap metrics và heap dump; core dump không thay thế heap dump.

## 2. Phân biệt Java exception, OOME và fatal native crash

| Loại sự cố | Ví dụ | Bằng chứng ưu tiên |
|---|---|---|
| Java exception | NullPointerException, IllegalStateException | Application log, stack trace, request/context |
| Java heap OOME | OutOfMemoryError: Java heap space | GC log, heap metrics, heap dump |
| Metaspace/code cache OOME | OutOfMemoryError: Metaspace, code cache exhaustion | Memory pools, class loader stats, compiler/code cache |
| Native allocation failure | Native allocation hoặc unable to create native thread | OS limits, RSS, NMT, thread count, native allocator |
| Fatal JVM/native crash | SIGSEGV, SIGBUS, SIGILL, SIGABRT hoặc Windows access violation | hs_err log, core/minidump, debugger, native symbols |
| OS/container kill | OOM-kill, service manager termination | Kernel/container events, exit status, cgroup metrics |

Một Java exception thường được xử lý bởi runtime và không làm process kết thúc. Fatal native crash có thể khiến JVM không còn cơ hội ghi application log hoặc flush buffer.

OOME cũng không nhất thiết tạo core dump. Với heap OOME, có thể bật heap dump:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure/dumps
~~~

Đây là heap dump chứa object graph Java. Nó khác core dump của process.

## 3. Những dấu hiệu trong fatal error log

### 3.1. Problematic frame

Fatal error log thường có phần mô tả signal/exception và problematic frame. Frame có thể thuộc:
- JVM runtime hoặc compiler.
- JNI/native library của ứng dụng.
- Thư viện hệ thống hoặc driver.
- Native agent/profiler.
- Code được JIT biên dịch.

Một frame trong thư viện native không tự động chứng minh thư viện đó có bug. Bộ nhớ có thể đã bị ghi hỏng trước đó, rồi crash xảy ra khi thư viện đọc vùng nhớ sai. Cần xem toàn bộ native stack, registers, thời điểm lỗi và lịch sử thao tác.

### 3.2. Current thread và native stack

Log có thể cho biết thread hiện tại, Java thread name, native thread ID, trạng thái và native stack. Với crash trong JNI, stack có thể đi qua nhiều lớp:
- Java method gọi native method.
- JNI entry point.
- Hàm C/C++ trong thư viện.
- Allocator, runtime hoặc system call.

Tên method ở frame đầu tiên chỉ cho biết nơi lỗi được phát hiện. Nguyên nhân có thể nằm ở frame trước đó hoặc một thread khác đã làm hỏng dữ liệu.

### 3.3. JVM arguments và environment

Fatal error log thường ghi JVM version, command line, một số flags, OS/CPU và memory information. Giữ nguyên file log vì đây là bằng chứng để xác định đúng build và cấu hình.

Thông tin environment có thể không đầy đủ hoặc bị redacted. Bổ sung deployment revision, container image digest, environment variables liên quan thư viện native và command line từ hệ thống triển khai nếu có.

### 3.4. Đường dẫn fatal error log

Có thể cấu hình vị trí và tên file:

~~~bash
-XX:ErrorFile=/secure/logs/hs_err_pid%p.log
~~~

Placeholder %p được thay bằng process ID trên HotSpot hỗ trợ. Kiểm tra đường dẫn có quyền ghi, dung lượng và rotation. Nếu JVM không thể ghi file do disk đầy hoặc process crash quá sớm, file có thể thiếu hoặc không tồn tại.

## 4. Bảo toàn bằng chứng ngay sau crash

Trước khi restart hoặc redeploy, nếu quy trình vận hành cho phép, hãy giữ:
- hs_err_pid log nguyên bản.
- Core dump hoặc Windows minidump.
- Application log, GC log và các file log đã rotate.
- JFR recording còn lưu trên disk.
- Container/pod events, exit code và restart count.
- JVM command line, flags, JDK vendor/version/build.
- Application build/commit/image digest.
- Danh sách native library và version/build ID.
- Host kernel/OS version, architecture và CPU.
- Thời điểm crash, timezone và clock offset nếu biết.

Không chỉ copy file core. Cần giữ executable và native libraries tương ứng với thời điểm crash, hoặc ít nhất ghi rõ build ID và nơi lấy đúng binary. Nếu deploy mới ghi đè thư viện cũ, symbol có thể không còn khớp.

Tạo checksum để bảo đảm artifact không đổi trong quá trình chuyển giao:

~~~bash
sha256sum hs_err_pid*.log core*
~~~

PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -Path .\*
~~~

Ghi checksum, file size, timestamp, host và người/công cụ thu thập vào manifest.

## 5. Core dump trên Linux

### 5.1. Kiểm tra process có được phép tạo core không

Giới hạn core file size của shell có thể chặn việc tạo dump:

~~~bash
ulimit -c
ulimit -c unlimited
~~~

Lệnh thay đổi giới hạn trong shell hiện tại và các process con được khởi chạy sau đó. Nó không tự thay đổi giới hạn của JVM đã chạy.

Với process đang chạy, xem giới hạn:

~~~bash
cat /proc/<pid>/limits
~~~

Có thể dùng prlimit để xem hoặc điều chỉnh giới hạn process nếu quyền và policy cho phép. Việc điều chỉnh process production cần tuân theo quy trình vận hành.

### 5.2. Kiểm tra core_pattern

Linux quyết định nơi lưu hoặc chương trình nhận core qua:

~~~bash
cat /proc/sys/kernel/core_pattern
~~~

Nếu giá trị là đường dẫn, core có thể được ghi vào file theo pattern. Nếu giá trị bắt đầu bằng pipe, kernel chuyển dữ liệu tới handler như systemd-coredump. Vì vậy không phải lúc nào cũng tìm thấy file tên core trong working directory.

Một số môi trường còn giới hạn core qua systemd unit, container runtime, security policy hoặc filesystem quota.

### 5.3. systemd-coredump

Trên host dùng systemd-coredump, xem danh sách và metadata:

~~~bash
coredumpctl list
coredumpctl info <PID>
~~~

Xuất core ra file để phân tích:

~~~bash
coredumpctl dump <PID> --output=core.<PID>
~~~

Tên option có thể thay đổi theo systemd version; kiểm tra coredumpctl --help trên host. Core có thể bị giới hạn kích thước hoặc xóa theo retention policy. Nếu cần phân tích sau này, export và checksum trong thời gian artifact còn tồn tại.

### 5.4. Cấu hình core cho service systemd

Với service được quản lý bởi systemd, giới hạn core có thể được cấu hình qua LimitCORE trong unit hoặc override:

~~~ini
[Service]
LimitCORE=infinity
~~~

Sau khi thay đổi unit, cần reload manager và restart service theo quy trình triển khai để cấu hình áp dụng. Không giả định thay đổi này có hiệu lực với process hiện tại.

### 5.5. Core dump trong container

Container dùng kernel của host. Khả năng tạo core phụ thuộc:
- Core limit của process/container.
- kernel.core_pattern và host coredump handler.
- Namespace và quyền truy cập filesystem.
- Container security profile/capability.
- Writable volume, disk quota và runtime policy.
- PID namespace và cách ánh xạ PID container với PID host.

Một container không có core file trong filesystem riêng không chứng minh kernel không tạo dump. Kiểm tra host coredump handler, container events và mapping PID.

## 6. Tạo core dump có chủ đích và tác động

### 6.1. Core dump sau crash

Với HotSpot hỗ trợ, flag sau điều khiển việc tạo core khi JVM gặp fatal error:

~~~bash
-XX:+CreateCoredumpOnCrash
~~~

Kiểm tra flag trên đúng JDK vendor/version và policy của OS. Việc tạo core có thể thất bại nếu core limit bằng 0, filesystem không đủ chỗ hoặc handler không lưu artifact.

### 6.2. Gửi tín hiệu hoặc chủ động dump

Không gửi SIGSEGV/SIGABRT tùy tiện để “thử” core trên production. Signal có thể kết thúc process và làm gián đoạn dịch vụ.

Công cụ như gcore có thể chụp memory của process đang chạy:

~~~bash
gcore -o /secure/dumps/java <pid>
~~~

Attach debugger hoặc gcore thường làm process bị dừng/đóng băng trong một khoảng thời gian và có thể tạo file rất lớn. Chỉ dùng khi có kế hoạch, quyền truy cập, disk headroom và chấp nhận tác động.

Nếu mục tiêu là thread state hoặc heap analysis, thread dump/JFR/heap dump phù hợp hơn và thường có phạm vi dữ liệu khác.

## 7. Phân tích core bằng GDB

### 7.1. Mở đúng executable và core

Dùng executable Java đúng với process đã crash:

~~~bash
gdb -q /path/to/exact-jdk/bin/java /path/to/core.<PID>
~~~

Không mở core bằng một binary Java bất kỳ từ PATH. Build khác có thể làm lệch địa chỉ, symbol, layout nội bộ và stack interpretation.

### 7.2. Lệnh điều tra ban đầu

Trong GDB:

~~~gdb
set pagination off
info files
info threads
thread apply all bt
info sharedlibrary
~~~

Các lệnh giúp xem executable/core, danh sách thread, backtrace của mọi thread và shared library đã load.

Để lấy thêm context:

~~~gdb
thread <N>
bt full
info registers
x/i $pc
disassemble
~~~

bt full có thể hiển thị giá trị local hoặc dữ liệu nhạy cảm. Giới hạn quyền truy cập và cẩn trọng khi đưa output vào ticket hoặc log chia sẻ.

### 7.3. Tìm thread và frame gặp crash

Đối chiếu thread được ghi trong hs_err log với thread trong GDB. Xem program counter, registers, signal và native stack.

Một stack kết thúc trong memcpy, malloc/free hoặc hàm hệ thống có thể là nơi phát hiện corruption, không nhất thiết là nơi gây corruption. Tìm frame application/native library phía trên và các thread có thao tác liên quan.

### 7.4. Đọc shared library và symbol

~~~gdb
info sharedlibrary
~~~

GDB cần tìm đúng shared library. Nếu thư viện đã bị thay thế sau deployment, hãy khôi phục đúng binary từ image/artifact của build đã crash.

Nếu thiếu symbol, backtrace có thể chỉ hiện địa chỉ hoặc tên hàm không đầy đủ. Không suy diễn từ một stack thiếu symbol.

## 8. Dùng symbol và debug information đúng build

### 8.1. Vì sao symbol phải khớp?

Debug symbol ánh xạ địa chỉ machine code sang function, source file, line và biến. Symbol không khớp binary có thể:
- Hiển thị sai tên function/line.
- Không giải mã được frame.
- Đưa ra giá trị biến vô nghĩa.
- Làm debugger không tìm được source hoặc shared library.

Cần khớp architecture, build ID hoặc binary identity, compiler options và phiên bản thư viện.

### 8.2. Kiểm tra build ID trên Linux

Với ELF binary hoặc shared library:

~~~bash
readelf -n /path/to/libexample.so
readelf -n /path/to/java
~~~

Ghi build ID và so với artifact/debuginfo tương ứng. Có thể cần debug package riêng hoặc file .debug tách rời.

### 8.3. Nguồn symbol

Lưu:
- JDK build chính xác và debuginfo tương ứng.
- Native library binary cùng build ID.
- Debug symbols/PDB hoặc .debug file.
- Source revision và compiler version.
- Build flags, ABI và architecture.
- Container image digest hoặc package version.

Không tải một phiên bản library mới hơn chỉ vì tên file giống nhau rồi dùng symbol đó để đọc core cũ.

## 9. Dùng jhsdb để đọc JVM state trong core

GDB tập trung vào native process state. Với HotSpot, Serviceability Agent có thể giúp đọc một số cấu trúc JVM từ core nếu JDK và core tương thích.

Ví dụ JDK có jhsdb:

~~~bash
jhsdb jstack --exe /path/to/exact-jdk/bin/java --core /path/to/core.<PID>
~~~

Có thể xem heap summary:

~~~bash
jhsdb jmap --heap --exe /path/to/exact-jdk/bin/java --core /path/to/core.<PID>
~~~

Tên lệnh, option và khả năng hỗ trợ phụ thuộc JDK. Core cần executable tương ứng và dữ liệu cần thiết. Không phải mọi loại crash hoặc mọi build đều cho phép Serviceability Agent đọc đầy đủ.

Không nhầm:
- jcmd cần JVM process còn sống và attach được.
- jhsdb có thể phân tích core/offline theo hỗ trợ của JDK.
- GDB đọc native process/core state.
- Heap dump là định dạng HPROF riêng, không phải core dump.

## 10. Thư viện native được nạp như thế nào?

### 10.1. Java gọi native qua JNI

Ứng dụng có thể gọi native code qua JNI, thường bằng System.loadLibrary hoặc System.load. Thư viện có thể phụ thuộc vào:
- JDK/JVM native interface.
- Native runtime C/C++.
- OpenSSL, compression, database driver hoặc multimedia library.
- GPU/accelerator runtime.
- System library và vendor driver.

Một Java method gọi JNI có thể đi qua nhiều shared library. Crash có thể xảy ra trong thư viện trực tiếp hoặc dependency bậc sâu.

### 10.2. Dynamic linker tìm thư viện

Trên Linux, dynamic loader tìm shared library theo RPATH/RUNPATH, loader cache, môi trường như LD_LIBRARY_PATH và các quy tắc của hệ thống. Thứ tự cụ thể phụ thuộc binary và loader.

Kiểm tra dependency của ELF:

~~~bash
readelf -d /path/to/libexample.so
readelf -Ws /path/to/libexample.so
~~~

Có thể xem loader cache:

~~~bash
ldconfig -p
~~~

ldd hữu ích trên binary đáng tin cậy, nhưng không nên dùng với executable không tin cậy vì một số implementation/loader có thể thực thi code trong quá trình phân tích dependency. Ưu tiên readelf cho kiểm tra tĩnh đối với artifact không tin cậy.

### 10.3. Windows DLL

Trên Windows, loader tìm DLL theo application directory, system locations, configured search path và cơ chế side-by-side/dependency phù hợp. PATH hoặc cách load DLL có thể làm JVM nạp nhầm version.

Có thể xem dependency bằng công cụ phù hợp như dumpbin /DEPENDENTS hoặc công cụ phân tích PE. Ghi lại đường dẫn DLL thực tế đã load, không chỉ tên file.

### 10.4. Trùng tên nhưng khác binary

Hai file cùng tên libcrypto.so hoặc native.dll có thể khác ABI, version, build option hoặc symbol. Một thư viện được load từ thư mục không mong đợi có thể gây crash chỉ trên một host/container.

Ghi path thực tế, version, build ID/hash và dependency chain. Kiểm tra khác biệt giữa local, staging và production.

## 11. Các lỗi JNI/native thường gây crash

### 11.1. Dùng sai JNI reference

JNI local reference có lifetime gắn với native call/frame và thread. Không giữ local reference để dùng sau khi native method kết thúc hoặc truyền tùy tiện sang thread khác.

Global reference có thể tồn tại lâu hơn nhưng phải được giải phóng bằng DeleteGlobalRef. Quên giải phóng global reference có thể gây giữ object và class loader lâu dài.

### 11.2. Dùng sai JNIEnv

JNIEnv là interface gắn với thread hiện tại. Không lưu một JNIEnv pointer rồi dùng từ thread khác.

Native-created thread cần attach vào JVM trước khi gọi JNI, và detach khi kết thúc nếu thread đó đã attach theo cách yêu cầu. Thread lifecycle không đúng có thể gây lỗi runtime hoặc resource leak.

### 11.3. Truy cập memory sau khi release

Các hàm như GetStringUTFChars, GetByteArrayElements hoặc GetPrimitiveArrayCritical có quy tắc release tương ứng. Không tiếp tục đọc/ghi pointer sau khi release.

Không giữ critical pointer quá lâu hoặc thực hiện thao tác blocking trong critical section nếu JNI contract không cho phép; điều đó có thể cản trở GC hoặc làm runtime hoạt động sai.

### 11.4. Buffer overrun, use-after-free và double free

Native code có thể ghi vượt buffer, dùng pointer sau khi free, free hai lần hoặc truyền sai kích thước. Những lỗi này có thể làm hỏng allocator metadata và chỉ crash ở một thao tác allocation/free về sau.

Khi stack crash trong allocator, xem các native allocation/free path trước đó. Dùng sanitizer hoặc native allocator diagnostics trên build test để tìm thời điểm memory corruption xảy ra.

### 11.5. Exception và ABI boundary

Không để C++ exception vượt qua JNI boundary. Bắt exception native và chuyển thành Java exception theo JNI API phù hợp.

Kiểm tra JNI method signature, calling convention, struct layout, pointer width, alignment, compiler ABI và kiến trúc. Sai ABI có thể làm dữ liệu bị đọc lệch hoặc stack/register bị hỏng.

### 11.6. Thread safety và callback

Native library có thể dùng global state, callback hoặc singleton không thread-safe. Tải đồng thời cao có thể làm race condition chỉ xuất hiện khi nhiều Java thread gọi cùng API.

Tạo reproduction với concurrency có kiểm soát, ghi JFR/thread dump và dùng sanitizer trong môi trường test nếu có thể.

## 12. Phân tích core trên Windows

### 12.1. Minidump và full user dump

Windows Error Reporting (WER) có thể được cấu hình để lưu local dump cho ứng dụng. ProcDump cũng có thể tạo dump theo process hoặc exception.

Ví dụ tạo full dump của process đang chạy:

~~~powershell
procdump -ma <pid> C:\SecureDumps\java-full.dmp
~~~

Ví dụ chờ unhandled exception theo cú pháp ProcDump phiên bản đang dùng:

~~~powershell
procdump -ma -e -w java.exe C:\SecureDumps
~~~

Kiểm tra ProcDump help và policy của host trước khi chạy. Full dump có thể rất lớn và chứa dữ liệu nhạy cảm.

### 12.2. Phân tích bằng WinDbg

Mở dump cùng executable/symbol phù hợp. Các lệnh thường dùng:

~~~text
!analyze -v
.ecxr
k
~* kb
lm
~~~

- !analyze -v: phân tích exception/crash context.
- .ecxr: chuyển tới exception context nếu dump có dữ liệu.
- k: xem stack hiện tại.
- ~* kb: xem stack của các thread.
- lm: liệt kê module đã load.

Cú pháp và kết quả phụ thuộc dump type và WinDbg version. Minidump có thể không chứa đủ memory để phân tích mọi frame.

### 12.3. PDB và symbol path

PDB phải khớp binary build. Cấu hình symbol path theo symbol server/artifact nội bộ và xác nhận WinDbg load đúng PDB. Nếu symbol mismatch, stack có thể thiếu hoặc sai source line.

Giữ executable, DLL, PDB, application build và JDK build cùng một manifest.

## 13. Tái hiện và cô lập lỗi native

Sau khi có core và symbol, tạo reproduction có kiểm soát:
1. Xác nhận đúng JDK, OS, architecture và native library version.
2. Tìm Java entry point dẫn tới native method.
3. Cố định input, concurrency và thời lượng.
4. Giảm bài toán thành một lời gọi native nhỏ nhất có thể.
5. Thử cùng binary trên runtime tương đương.
6. Thử sanitizer/debug build trong môi trường test.
7. So sánh stack và signal giữa các lần crash.
8. Thay một dependency hoặc build option mỗi lượt.

Không chạy binary nghi ngờ trên production chỉ để xem nó có crash lại hay không. Tạo môi trường cô lập và bảo toàn artifact gốc.

## 14. Công cụ phát hiện lỗi native trong môi trường test

### 14.1. AddressSanitizer và UndefinedBehaviorSanitizer

Nếu có thể build native library từ source, AddressSanitizer (ASan) có thể phát hiện nhiều lỗi out-of-bounds, use-after-free và double free. UndefinedBehaviorSanitizer (UBSan) phát hiện một số dạng undefined behavior.

Cần build cả thư viện native với compiler flags phù hợp và chạy trong test environment. ASan không phải lúc nào cũng tương thích với mọi JVM/build/production configuration; đọc hướng dẫn toolchain và runtime.

### 14.2. LeakSanitizer và native allocation tools

LeakSanitizer hoặc allocator profiler có thể giúp tìm allocation không được giải phóng. Valgrind/Memcheck có thể phát hiện invalid read/write và leak nhưng thường có overhead lớn.

Native allocation tools cần được chọn theo allocator, OS, compiler và khả năng instrument. Không xem kết quả của một công cụ là bằng chứng tuyệt đối nếu runtime hoặc dependency không được instrument đầy đủ.

### 14.3. NMT có giới hạn

Native Memory Tracking theo dõi một số nhóm allocation do HotSpot quản lý. Nó không thay thế profiler cho mọi malloc/new trong thư viện bên thứ ba.

Nếu RSS tăng nhưng NMT ổn định, kiểm tra native library, direct buffer, mapping và allocator. Nếu NMT nhóm Thread/Class/Code/GC tăng, đối chiếu với JMX và runtime activity.

## 15. Core dump và dữ liệu nhạy cảm

Core/minidump có thể chứa gần như toàn bộ memory của process, gồm:
- Password, token, cookie và private key ở dạng plaintext nếu còn trong memory.
- Request/response payload, session và dữ liệu khách hàng.
- SQL, query và nội dung file.
- TLS/session state và native buffer.
- Địa chỉ nội bộ, path, environment và cấu hình.

Xử lý core như dữ liệu nhạy cảm:
- Lưu trong thư mục hạn chế quyền.
- Mã hóa khi lưu/chuyển nếu policy yêu cầu.
- Chỉ cấp quyền cho người điều tra cần thiết.
- Không gửi qua chat công khai hoặc ticket không được bảo vệ.
- Giữ checksum và audit trail.
- Xóa theo retention policy sau khi hoàn tất.

Nếu cần chia sẻ stack trace, ưu tiên trích phần đã kiểm tra và redacted thay vì gửi toàn bộ core.

## 16. Checklist điều tra fatal JVM/native crash

- [ ] Ghi incident ID, thời gian, timezone, host/container và PID.
- [ ] Lưu hs_err_pid log nguyên bản.
- [ ] Lưu core/minidump nếu có và được phép.
- [ ] Ghi exit code, signal/exception và restart count.
- [ ] Lưu JDK vendor/version/build, command line và JVM flags.
- [ ] Lưu application revision và container image digest.
- [ ] Xác định executable Java đúng build.
- [ ] Lưu native library path, version, hash/build ID và dependency.
- [ ] Lưu debug symbols/PDB khớp binary.
- [ ] Kiểm tra core limit, core_pattern hoặc WER policy.
- [ ] Đối chiếu problematic frame, native stack và thread.
- [ ] Dùng GDB/WinDbg và Serviceability Agent khi phù hợp.
- [ ] Kiểm tra JNI reference, JNIEnv, pointer lifetime, ABI và thread safety.
- [ ] Tái hiện trong môi trường test có kiểm soát.
- [ ] Bảo vệ dump như dữ liệu nhạy cảm, lưu checksum và retention.

## 17. Mẫu báo cáo core/native crash

~~~text
Incident ID:
Crash timestamp / timezone:
Host / container / PID:
Application build / image digest:
JDK vendor/version/build:
OS / kernel / architecture:
JVM command line / flags:

Failure type:
  Java exception / OOME / fatal VM crash / OS kill
Signal or exception code:
Exit status:
hs_err log:
Core/minidump:
Core size / checksum:

Problematic frame:
Current thread / native thread ID:
Native stack:
Loaded native libraries:
Library paths / versions / build IDs:
Debug symbols/PDB:
JDK executable and symbols:

Recent deployment/configuration changes:
GC log / JFR / application log:
Reproduction steps:
Sanitizer/native profiler results:
Suspected cause:
Evidence supporting cause:
Evidence against cause:
Mitigation / rollback:
Next action:
Artifact access and retention:
~~~

Phân biệt quan sát với kết luận. Ví dụ, “crash tại libexample.so” là quan sát; “libexample.so gây use-after-free” cần thêm stack, symbol hoặc sanitizer evidence.

## 18. Ghi nhớ

Core dump ghi lại trạng thái process khi crash; hs_err log cung cấp bản tóm tắt fatal JVM error. Hai artifact này đặc biệt hữu ích khi lỗi nằm trong JNI, native library, JVM runtime hoặc memory corruption. Chúng khác heap dump dùng để phân tích Java object graph.

Trên Linux, kiểm tra core limit, core_pattern và systemd-coredump; trong container phải đối chiếu host handler, namespace và PID mapping. Trên Windows, WER/ProcDump tạo minidump hoặc full dump và WinDbg phân tích exception, stack và module. Luôn dùng executable, native library và debug symbols khớp chính xác build đã crash.

Khi phân tích, bắt đầu từ signal/exception, problematic frame, current thread, native stack và shared libraries. Sau đó kiểm tra JNI reference/ENV lifecycle, pointer lifetime, buffer bounds, ABI và thread safety. Dùng sanitizer hoặc native profiler trong môi trường test để tìm lỗi memory corruption.

Core/minidump có thể chứa secrets và dữ liệu người dùng trong memory. Bảo vệ quyền truy cập, checksum và retention như một artifact nhạy cảm. Không kết luận nguyên nhân chỉ từ frame đầu tiên; hãy ghép debugger evidence với build identity, timeline và reproduction có kiểm soát.
