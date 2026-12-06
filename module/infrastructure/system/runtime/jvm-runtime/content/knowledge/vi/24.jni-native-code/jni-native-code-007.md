# Lỗi native, truy cập sai bộ nhớ và ảnh hưởng toàn tiến trình

Java thường bảo vệ chương trình khỏi nhiều lỗi truy cập bộ nhớ bằng hệ thống kiểu, kiểm tra biên mảng và garbage collector. Nhưng khi ứng dụng gọi mã C/C++ qua JNI, một phần chương trình chạy bên ngoài các bảo đảm đó. Native code có thể đọc hoặc ghi qua con trỏ không hợp lệ, dùng vùng nhớ đã giải phóng, ghi vượt buffer, giải phóng hai lần hoặc tạo data race. Một lỗi như vậy có thể làm hỏng trạng thái của toàn bộ tiến trình JVM, kể cả khi lỗi xảy ra trong một thư viện chỉ được gọi bởi một request.

JNI library thông thường được nạp vào cùng process với JVM. Vì vậy, native code chia sẻ không gian địa chỉ, tài nguyên và vòng đời process với Java application. Nếu native code gây SIGSEGV, access violation, stack corruption hoặc làm hỏng cấu trúc runtime, JVM không thể bảo đảm tiếp tục chạy an toàn. Kết quả có thể là fatal error log, core dump và process termination; các thread Java khác trong cùng process cũng bị ảnh hưởng.

Bài học thuộc chương JNI và mã native của module RUNTIME_JVM_RUNTIME. Nội dung giải thích các lớp lỗi native memory-safety, cơ chế lỗi lan tới toàn JVM, các rủi ro thường gặp ở JNI boundary, cách đọc crash evidence, dùng sanitizer/debugger và thiết kế ownership, lifetime, synchronization để phòng ngừa.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao lỗi native có thể làm sập toàn bộ JVM process.
- Phân biệt Java exception với native crash và process corruption.
- Nhận diện null/dangling pointer, use-after-free, out-of-bounds, double free, invalid free và data race.
- Phân tích lỗi lifetime khi dùng JNI reference, array, string và direct buffer.
- Hiểu vì sao lỗi memory corruption có thể xuất hiện muộn và ở một frame không phải nơi gây lỗi.
- Đọc các phần quan trọng của HotSpot fatal error log và native backtrace.
- Dùng AddressSanitizer, UndefinedBehaviorSanitizer, ThreadSanitizer, Valgrind và debugger trong môi trường phù hợp.
- Thiết kế ownership, cleanup, bounds checking và đồng bộ ở ranh giới Java/native.
- Xây dựng quy trình tái hiện, kiểm chứng bản sửa và giảm rủi ro khi triển khai.

## 1. Vì sao một lỗi native ảnh hưởng toàn JVM?

Một JNI library thông thường chạy bên trong cùng tiến trình với JVM. JVM, Java heap, thread stacks, native library và các cấu trúc runtime đều nằm trong không gian địa chỉ của process. Native code có thể gọi API hệ điều hành và truy cập vùng nhớ thông qua con trỏ.

~~~text
Một JVM process
|
+-- JVM runtime (libjvm)
|   +-- Java heap
|   +-- class metadata / code cache
|   +-- GC structures
|   +-- runtime threads
|
+-- Java application và framework
|
+-- JNI shared library A
|   +-- native heap allocations
|   +-- native globals / mutexes
|
+-- JNI shared library B
|
+-- OS resources: sockets, files, mappings, handles
~~~

Nếu native library ghi nhầm vào một địa chỉ thuộc vùng nhớ của JVM, hậu quả không bị giới hạn trong thư viện đó. Nó có thể phá hỏng object header, metadata, native allocator state, thread stack hoặc cấu trúc đồng bộ. JVM có thể tiếp tục chạy một thời gian rồi crash ở một thao tác GC, JIT hoặc class loading không liên quan trực tiếp đến lệnh ghi sai.

### 1.1. Không có process isolation giữa Java và JNI

JNI không tạo process riêng. Nó chỉ tạo giao diện gọi giữa Java và native code trong cùng process. Một segmentation fault trong JNI library có thể kết thúc process chứa toàn bộ ứng dụng Java.

Nếu cần cô lập lỗi, chạy thành phần native trong process hoặc service riêng và giao tiếp qua IPC, socket hoặc message protocol. Cách này tăng chi phí giao tiếp và vận hành, nhưng một crash ở native worker không nhất thiết kéo JVM host xuống theo.

### 1.2. JVM không thể phục hồi mọi memory corruption

JVM có thể phát hiện một số lỗi và tạo fatal error log. Tuy nhiên, khi native code đã ghi hỏng bộ nhớ, runtime không thể biết chắc mọi cấu trúc nội bộ còn hợp lệ. Tiếp tục chạy có thể gây thêm hỏng dữ liệu hoặc crash khó dự đoán.

Vì vậy, fatal native error thường dẫn đến kết thúc process thay vì cố bắt lỗi và tiếp tục phục vụ request.

## 2. Java exception khác native crash

Java exception là cơ chế điều khiển luồng được JVM quản lý. Ứng dụng có thể catch những exception phù hợp và thực hiện cleanup. Native crash là sự kiện ở mức process/OS, ví dụ signal hoặc access violation, không tự biến thành một Java exception thông thường.

| Tình huống | Cách biểu hiện | Có thể catch bằng try/catch Java? |
|---|---|---|
| IllegalArgumentException do Java validation | Java exception | Có |
| OutOfMemoryError do heap allocation | Java Error do JVM ném | Có thể catch về mặt ngôn ngữ, nhưng không nên giả định process còn đủ tài nguyên để tiếp tục an toàn |
| UnsatisfiedLinkError | Java Error khi load/link native method | Có |
| SIGSEGV do dereference pointer sai | Native process crash | Không như Java exception thông thường |
| Windows access violation trong native code | Native exception/process fault | Không như Java exception thông thường |
| Stack corruption hoặc allocator corruption | Hành vi không xác định, có thể crash muộn | Không |

Không dùng try/catch để thay thế kiểm tra pointer, bounds hoặc ownership trong C/C++.

### 2.1. Một số lỗi native có thể trả về mã lỗi

Không phải mọi lỗi native đều phải crash. Native API có thể trả mã lỗi khi input không hợp lệ, thiếu tài nguyên hoặc thao tác hệ điều hành thất bại. JNI wrapper nên chuyển các lỗi có thể phục hồi thành một hợp đồng rõ ràng, ví dụ trả result code hoặc đặt Java exception.

Lỗi truy cập bộ nhớ bất hợp lệ, stack corruption và undefined behavior không phải lỗi nghiệp vụ có thể xử lý bằng một result code đơn giản.

## 3. Các loại lỗi truy cập bộ nhớ phổ biến

### 3.1. Null pointer dereference

Null pointer dereference xảy ra khi code truy cập qua con trỏ null.

~~~c
int read_value(const int *value) {
    return *value; /* Không hợp lệ nếu value == NULL. */
}
~~~

Ở Java, null thường tạo NullPointerException tại điểm dereference. Trong C/C++, dereference null có thể gây SIGSEGV hoặc access violation, nhưng biểu hiện phụ thuộc kiến trúc và hệ điều hành.

Kiểm tra pointer trước khi dùng:

~~~c
if (value == NULL) {
    return ERROR_INVALID_ARGUMENT;
}
~~~

Kiểm tra null không đủ để chứng minh pointer hợp lệ: pointer có thể khác NULL nhưng đã hết lifetime hoặc trỏ đến vùng nhớ không còn được sở hữu.

### 3.2. Dangling pointer và use-after-free

Dangling pointer là con trỏ vẫn giữ địa chỉ của vùng nhớ đã hết lifetime. Use-after-free xảy ra khi code tiếp tục đọc/ghi vùng nhớ sau khi đã free hoặc delete.

~~~c
char *buffer = malloc(128);
if (buffer == NULL) {
    return ERROR_NO_MEMORY;
}

free(buffer);

buffer[0] = 'A'; /* Use-after-free. */
~~~

Sau free, allocator có thể tái sử dụng vùng nhớ cho allocation khác. Lệnh ghi có thể:

- Làm hỏng metadata của allocator.
- Ghi đè dữ liệu của object native khác.
- Phá hỏng cấu trúc mà JVM hoặc thư viện khác đang dùng.
- Không gây lỗi ngay, khiến sự cố xuất hiện ở thời điểm khác.

Một cách giảm rủi ro là đặt pointer về NULL sau khi giải phóng trong phạm vi biến có thể cập nhật:

~~~c
free(buffer);
buffer = NULL;
~~~

Biện pháp này không sửa được mọi alias khác đang giữ cùng địa chỉ. Ownership phải được thiết kế để chỉ một nơi chịu trách nhiệm giải phóng và không còn consumer nào dùng pointer sau thời điểm đó.

### 3.3. Out-of-bounds read/write

Out-of-bounds xảy ra khi truy cập trước đầu hoặc sau cuối vùng nhớ được cấp phát.

~~~c
char name[8];
memcpy(name, source, source_length); /* Thiếu kiểm tra source_length. */
~~~

Ghi vượt biên có thể phá hỏng biến lân cận, stack canary, return address hoặc allocator metadata. Đọc vượt biên có thể làm lộ dữ liệu hoặc tạo kết quả không xác định.

Trước khi copy:

- Xác định capacity thật của đích.
- Kiểm tra length không âm.
- Kiểm tra phép cộng offset + length không overflow.
- Xác minh nguồn có ít nhất length byte hợp lệ.
- Xử lý trường hợp buffer rỗng và null.

### 3.4. Double free

Double free là giải phóng cùng một allocation nhiều lần:

~~~c
free(buffer);
free(buffer); /* Double free. */
~~~

Allocator có thể phát hiện và abort, hoặc trạng thái heap bị hỏng. Đặt pointer về NULL sau lần free đầu có thể giúp tránh lặp lại qua cùng biến vì free(NULL) là hợp lệ trong C, nhưng không xử lý được alias khác.

### 3.5. Invalid free

Invalid free xảy ra khi truyền cho free/delete một địa chỉ không phải allocation hợp lệ từ allocator tương ứng, hoặc giải phóng sai cách:

- Free địa chỉ ở giữa một allocation.
- Free pointer do stack hoặc static storage quản lý.
- Trộn malloc với delete.
- Trộn new với free.
- Giải phóng cùng vùng qua hai allocator khác nhau.

Phải ghép đúng cặp allocation/deallocation:

| Cấp phát | Giải phóng tương ứng |
|---|---|
| malloc/calloc/realloc | free |
| new T | delete |
| new T[n] | delete[] |
| API create của thư viện | API destroy/release do thư viện quy định |

### 3.6. Uninitialized memory

Đọc vùng nhớ chưa được khởi tạo có thể trả dữ liệu rác, làm quyết định điều khiển sai hoặc làm lộ dữ liệu cũ. Các allocation malloc không tự zero toàn bộ nội dung; calloc có hành vi khởi tạo về zero cho vùng cấp phát.

Khởi tạo mọi field trước khi đọc và không dựa vào giá trị tình cờ từ allocator.

### 3.7. Integer overflow dẫn đến cấp phát hoặc bounds sai

Khi tính kích thước buffer, phép nhân hoặc cộng có thể overflow:

~~~c
size_t bytes = count * element_size;
void *data = malloc(bytes);
~~~

Nếu count * element_size overflow, chương trình có thể cấp phát buffer nhỏ hơn dự kiến rồi ghi vượt biên. Hãy kiểm tra trước phép nhân:

~~~c
if (element_size != 0 &&
    count > SIZE_MAX / element_size) {
    return ERROR_SIZE_OVERFLOW;
}
size_t bytes = count * element_size;
~~~

## 4. Lỗi lifetime tại ranh giới JNI

JNI reference, array và string có quy tắc lifetime riêng. Vi phạm các quy tắc này có thể dẫn đến lỗi JNI, memory corruption hoặc crash.

### 4.1. Dùng JNI reference hết hạn

Local reference thường hết hiệu lực khi native method invocation kết thúc. Không lưu local reference vào biến global C rồi sử dụng ở lần gọi sau.

Nếu cần giữ object qua nhiều native call, tạo global reference bằng NewGlobalRef và xóa bằng DeleteGlobalRef khi hoàn tất.

Weak global reference không giữ object sống; phải kiểm tra referent và tạo local reference hợp lệ trước khi sử dụng.

### 4.2. Dùng JNIEnv trên thread khác

JNIEnv gắn với thread hiện tại. Không lấy JNIEnv ở thread A rồi chia sẻ sang thread B. Native-created thread cần attach vào JVM và lấy JNIEnv riêng trước khi gọi JNI.

JavaVM handle có thể được chia sẻ theo hợp đồng JNI; JNIEnv thì không.

### 4.3. Dùng pointer sau Release

Các hàm như GetByteArrayElements, GetStringUTFChars hoặc GetPrimitiveArrayCritical trả pointer có quy tắc release. JVM có thể đã copy dữ liệu hoặc pin vùng nhớ. Sau hàm Release tương ứng, native code không được tiếp tục dùng pointer đó.

~~~c
jbyte *bytes = (*env)->GetByteArrayElements(env, array, NULL);
if (bytes == NULL) {
    return; /* Có thể có exception pending. */
}

/* Dùng bytes trong vùng lifetime được phép. */

(*env)->ReleaseByteArrayElements(env, array, bytes, JNI_ABORT);
bytes = NULL;
~~~

JNI_ABORT không copy thay đổi từ bản copy về Java array; nếu JVM trả pointer trực tiếp, không có bản copy để hoàn tác. Chọn mode release theo mục đích và hợp đồng API.

### 4.4. Direct buffer và native pointer

GetDirectBufferAddress có thể trả địa chỉ vùng dữ liệu của direct ByteBuffer. Native code phải bảo đảm buffer còn sống trong toàn bộ thời gian pointer được sử dụng.

Với thao tác bất đồng bộ:

- Giữ strong reference phù hợp đến buffer hoặc chuyển ownership sang native allocation riêng.
- Không trả khỏi Java scope rồi giả định buffer vẫn sống.
- Đồng bộ để Java không thay đổi/đóng resource trong lúc native code dùng.
- Kiểm tra capacity, offset và length trước truy cập.

Không giữ raw pointer sau khi vùng backing memory đã hết lifetime.

### 4.5. JNI critical array

GetPrimitiveArrayCritical có thể cho phép truy cập array với một số hạn chế nghiêm ngặt. Trong critical region, native code không nên thực hiện thao tác có thể block lâu hoặc gọi JNI function không được phép. Phải gọi ReleasePrimitiveArrayCritical càng sớm càng tốt theo hợp đồng.

Giữ critical region lâu có thể ảnh hưởng khả năng GC và gây pause hoặc suy giảm hiệu năng. Không dùng API này như cách mặc định để đạt zero-copy.

## 5. Data race và lỗi đồng bộ

Hai thread cùng truy cập một vùng nhớ, trong đó có ít nhất một thao tác ghi và không có synchronization hợp lệ, có thể tạo data race trong C/C++.

Hậu quả:

- Đọc giá trị không nhất quán.
- Thấy trạng thái object/handle một phần đã cập nhật.
- Use-after-free do một thread giải phóng trong khi thread khác đang dùng.
- Corrupt linked list, queue hoặc allocator state.
- Lỗi khó tái hiện vì phụ thuộc timing và CPU scheduling.

### 5.1. Ví dụ race với native pointer

~~~c
static char *shared_buffer;

void release_buffer(void) {
    free(shared_buffer);
    shared_buffer = NULL;
}

void use_buffer(void) {
    if (shared_buffer != NULL) {
        consume(shared_buffer); /* Có thể bị thread khác free. */
    }
}
~~~

Kiểm tra NULL không bảo vệ được khoảng thời gian giữa check và use. Thread khác có thể giải phóng buffer sau khi điều kiện đã được kiểm tra.

Giải pháp cần một cơ chế ownership/synchronization, ví dụ mutex bao quanh cả check và use, reference counting được triển khai đúng, hoặc chuyển dữ liệu qua message queue để chỉ một thread sở hữu.

### 5.2. Không trộn tùy tiện Java monitor và native mutex

Java synchronized/Lock và native mutex là hai cơ chế riêng. Nếu một luồng lấy Java lock rồi native code lấy mutex, trong khi luồng khác lấy mutex rồi callback vào Java để lấy Java lock, có thể hình thành deadlock.

Thiết kế thứ tự lock nhất quán, tránh callback vào Java khi đang giữ native lock và giữ critical section ngắn.

## 6. Undefined behavior và hậu quả khó dự đoán

Trong C/C++, một số thao tác là undefined behavior (UB), chẳng hạn dereference pointer hết lifetime hoặc truy cập ngoài giới hạn object. Khi UB xảy ra, compiler không phải bảo toàn hành vi mà lập trình viên mong đợi.

Vì vậy, lỗi có thể biểu hiện khác nhau giữa:

- Build debug và release.
- Compiler hoặc version compiler khác nhau.
- Kiến trúc x86-64 và ARM64.
- Chạy dưới debugger và chạy bình thường.
- Workload nhỏ và workload production.

Một bug có thể biến mất khi thêm log vì timing hoặc memory layout thay đổi. Không xem việc “không còn crash khi debug” là bằng chứng đã sửa.

### 6.1. Crash muộn

Một out-of-bounds write có thể ghi đè metadata nhưng không làm process crash ngay. Crash chỉ xuất hiện khi allocator xử lý allocation tiếp theo, GC duyệt object, thread kết thúc hoặc thư viện đọc dữ liệu bị hỏng.

Stack tại thời điểm crash có thể chỉ ra nơi phát hiện corruption, không phải nơi gây ra corruption. Cần sanitizer hoặc công cụ memory-debugging để bắt lỗi gần thời điểm phát sinh.

### 6.2. Memory corruption có thể làm sai dữ liệu trước khi crash

Không phải mọi memory corruption đều dẫn đến crash tức thì. Một giá trị có thể bị ghi đè nhưng vẫn nằm trong miền hợp lệ, khiến ứng dụng trả kết quả sai hoặc vi phạm invariant. Vì vậy, kiểm thử phải xác minh cả tính đúng đắn của kết quả, không chỉ process có còn sống hay không.

## 7. Dấu hiệu native crash trong HotSpot

Khi HotSpot gặp lỗi nghiêm trọng, nó thường cố ghi fatal error log, thường có tên dạng hs_err_pid<PID>.log. Có thể cấu hình đường dẫn:

~~~bash
-XX:ErrorFile=/evidence/hs_err_pid%p.log
~~~

Trên một số HotSpot build và nền tảng, có thể yêu cầu tạo core dump khi crash:

~~~bash
-XX:+CreateCoredumpOnCrash
~~~

Core dump còn phụ thuộc OS, quyền, giới hạn file size, cấu hình core_pattern và dung lượng đĩa.

### 7.1. Những phần cần đọc trong hs_err

- Signal hoặc exception code.
- Problematic frame.
- Current thread và stack.
- Native frames nếu có.
- Registers tại thời điểm crash.
- Loaded libraries và memory map.
- JDK version, VM arguments và OS details.
- Thông tin core dump nếu có.

### 7.2. Problematic frame không luôn là nguyên nhân gốc

Nếu problematic frame nằm trong thư viện C/C++, cần xem native source, symbol và binary đúng build. Nếu frame nằm trong libjvm, không vội kết luận JVM có bug. Một native library trước đó có thể đã ghi hỏng memory và lỗi chỉ lộ ra khi JVM sử dụng cấu trúc bị hỏng.

### 7.3. Signal thường gặp

| Signal/exception | Ý nghĩa thường gặp | Điều tra tiếp |
|---|---|---|
| SIGSEGV | Truy cập địa chỉ không hợp lệ | Pointer lifetime, bounds, null, use-after-free |
| SIGBUS | Truy cập mapping/alignment không hợp lệ | File mapping, alignment, vùng file thay đổi |
| SIGILL | Lệnh CPU không hợp lệ | CPU feature, binary mismatch, code corruption |
| SIGABRT | Process tự abort | Assertion, allocator detection, fatal check |
| Windows access violation | Truy cập bộ nhớ không hợp lệ | Exception address, native stack, symbols |

Signal cho biết cách lỗi được báo, không đủ để xác định nguồn lỗi.

## 8. Core dump và native debugger

Core dump lưu trạng thái process tại thời điểm crash, bao gồm register, thread stacks và memory mappings theo cấu hình dump. Đây là bằng chứng quan trọng khi cần tái dựng native call stack.

### 8.1. Linux: kiểm tra core dump

~~~bash
ulimit -c
cat /proc/sys/kernel/core_pattern
~~~

Trong lab, shell có thể cần:

~~~bash
ulimit -c unlimited
~~~

Nếu hệ thống dùng systemd-coredump:

~~~bash
coredumpctl list
coredumpctl info <pid>
coredumpctl dump <pid> --output=/evidence/java-core
~~~

Quyền và lệnh cụ thể tùy bản phân phối. Với container, core dump có thể cần cấu hình ở host và một volume có thể ghi.

### 8.2. Mở core bằng GDB

~~~bash
gdb /path/to/java /evidence/java-core
~~~

Trong GDB:

~~~text
info threads
thread apply all bt
thread <n>
bt
info registers
info sharedlibrary
frame <n>
info locals
~~~

Các lệnh giúp liệt kê native thread, lấy backtrace, xem register và thư viện đã nạp. Local variables chỉ hiển thị hữu ích khi có symbol/debug information phù hợp.

### 8.3. Phải dùng đúng binary và symbol

Để backtrace đáng tin, cần:

- Java executable của đúng JDK build.
- libjvm tương ứng.
- JNI shared libraries đúng phiên bản.
- Symbol/debug packages hoặc unstripped binary nếu có.
- Source revision khớp với binary.

Nếu dùng symbol từ build khác, tên hàm và line number có thể sai. Ghi lại build ID hoặc hash để xác nhận binary.

### 8.4. Java stack trong core

GDB chủ yếu hiểu native frames. Với HotSpot core tương thích, có thể dùng Serviceability Agent:

~~~bash
jhsdb jstack --exe /path/to/java --core /evidence/java-core
~~~

Khả năng tái dựng Java threads/heap phụ thuộc JDK, core completeness và symbol. Không phải core nào cũng cung cấp đầy đủ Java-level state.

### 8.5. Windows dump

Trên Windows, ProcDump có thể tạo full dump trong môi trường lab:

~~~powershell
procdump -ma <pid> C:\evidence\java-full.dmp
~~~

Mở bằng WinDbg và dùng các lệnh phân tích exception/thread/module phù hợp:

~~~text
!analyze -v
~* kb
lm
~~~

Full dump có thể chứa dữ liệu nhạy cảm và dung lượng lớn. Bảo vệ file và dùng đúng symbol.

## 9. Dùng sanitizer để bắt lỗi gần nơi phát sinh

Sanitizer thường hiệu quả hơn việc chỉ đọc stack khi process đã crash, vì chúng instrument binary để phát hiện một số lỗi memory/concurrency gần thời điểm xảy ra.

### 9.1. AddressSanitizer (ASan)

ASan phát hiện nhiều lỗi memory-safety như:

- Heap/stack/global buffer overflow.
- Use-after-free.
- Double free và một số invalid free.
- Một số dạng use-after-return tùy cấu hình.

Ví dụ build thư viện native trên toolchain hỗ trợ:

~~~bash
clang -O1 -g -fno-omit-frame-pointer \
  -fsanitize=address \
  -fPIC -shared \
  -o libnative_debug.so native.c
~~~

Khi chạy, ASan có thể in stack của allocation, free và thao tác truy cập sai. Cần runtime ASan tương thích và cấu hình preload/link đúng với process Java. Cách tích hợp phụ thuộc OS, compiler và cách nạp shared library.

ASan có overhead về memory và CPU. Ưu tiên dùng trong test/staging hoặc môi trường tái hiện, không bật tùy tiện trên mọi production instance.

### 9.2. UndefinedBehaviorSanitizer (UBSan)

UBSan phát hiện một số dạng undefined behavior như:

- Signed integer overflow trong những trường hợp được instrument.
- Misaligned access.
- Một số invalid shift hoặc conversion.
- Một số kiểu truy cập không hợp lệ.

Ví dụ:

~~~bash
clang -O1 -g -fsanitize=undefined \
  -fPIC -shared -o libnative_ubsan.so native.c
~~~

UBSan không phát hiện mọi UB. Kết quả phụ thuộc compiler và loại check được bật.

### 9.3. ThreadSanitizer (TSan)

TSan tìm data race trong code được instrument. Nó hữu ích khi native library có shared state, callback hoặc worker thread.

~~~bash
clang -O1 -g -fsanitize=thread \
  -fPIC -shared -o libnative_tsan.so native.c
~~~

TSan có overhead lớn và giới hạn tương thích. Không giả định có thể kết hợp mọi sanitizer trong cùng binary hoặc mọi runtime. Kiểm tra tài liệu compiler và chạy trong môi trường riêng.

### 9.4. Valgrind Memcheck

Valgrind Memcheck có thể phát hiện invalid read/write, use-after-free, uninitialized memory và một số leak trong binary tương thích.

Ví dụ chạy ứng dụng lab:

~~~bash
valgrind --tool=memcheck --leak-check=full \
  --track-origins=yes \
  java -jar application.jar
~~~

Chạy JVM dưới Valgrind có thể rất chậm và tạo nhiều báo cáo từ runtime. Cần filter/suppressions phù hợp và tập trung vào native library do ứng dụng sở hữu. Valgrind phù hợp cho tái hiện có kiểm soát hơn là tải production.

### 9.5. Sanitizer không thay thế kiểm thử

Sanitizer chỉ phát hiện lỗi trên đường chạy đã thực thi và loại lỗi được instrument. Không có báo cáo không chứng minh code hoàn toàn an toàn. Kết hợp unit tests, fuzzing, stress/concurrency tests và code review.

## 10. JNI checks và kiểm tra hợp đồng API

HotSpot có tùy chọn:

~~~bash
java -Xcheck:jni -jar application.jar
~~~

Tùy chọn này thêm kiểm tra một số cách dùng JNI không hợp lệ, ví dụ một số lỗi reference, thread hoặc lời gọi API. Nó có overhead và không phát hiện mọi memory corruption trong C/C++.

Nên chạy trong môi trường test khi:

- Thêm native method mới.
- Thay đổi reference lifetime.
- Thêm callback hoặc native-created thread.
- Thay đổi array/string/direct-buffer access.
- Điều tra lỗi JNI khó tái hiện.

Không coi -Xcheck:jni là thay thế ASan/UBSan/TSan hoặc native debugger.

## 11. Thiết kế ownership và lifetime an toàn

Phần lớn lỗi use-after-free, double free và leak xuất phát từ ownership không rõ ràng.

### 11.1. Mỗi tài nguyên cần một owner

Với mỗi native buffer/handle, xác định:

- Ai tạo?
- Ai sở hữu?
- Ai được đọc/ghi?
- Ai được giải phóng?
- Khi nào lifetime kết thúc?
- Nếu khởi tạo thất bại một phần, ai cleanup?
- Nếu request timeout/cancel, ai dừng native operation?

Không để hai module cùng nghĩ rằng mình sở hữu quyền free.

### 11.2. Dùng RAII trong C++

RAII gắn lifetime tài nguyên với lifetime object C++. Khi object ra khỏi scope, destructor giải phóng tài nguyên.

~~~cpp
#include <memory>
#include <cstdlib>

struct FreeDeleter {
    void operator()(void *p) const noexcept {
        std::free(p);
    }
};

using NativeBuffer = std::unique_ptr<void, FreeDeleter>;

NativeBuffer make_buffer(std::size_t size) {
    return NativeBuffer(std::malloc(size));
}
~~~

Với API phức tạp, dùng wrapper có destructor tương ứng release function của thư viện. Tránh dùng raw pointer làm owner nếu có thể dùng smart pointer hoặc RAII handle.

### 11.3. Không trả pointer không có hợp đồng

Nếu JNI method trả một native handle dạng long cho Java, cần quy định:

- Handle có hợp lệ đến khi close hay chỉ trong một operation?
- Close có idempotent không?
- Dùng handle sau close được xử lý thế nào?
- Có thể close trong lúc operation đang chạy không?
- Ai chịu trách nhiệm close khi Java object bị GC?

Không dựa hoàn toàn vào finalizer hoặc Cleaner để bảo đảm tài nguyên native được đóng đúng thời điểm. Cung cấp close rõ ràng, ví dụ AutoCloseable, và dùng Cleaner như biện pháp dự phòng phù hợp.

### 11.4. Cleanup mọi đường đi

Cleanup phải chạy khi:

- Native call thành công.
- JNI function đặt pending exception.
- Cấp phát tiếp theo thất bại.
- Timeout/cancellation.
- Callback ném exception.
- Shutdown xảy ra giữa operation.

Trong C++, RAII giúp giảm nhánh cleanup thủ công. Trong C, dùng một cleanup path rõ ràng và kiểm tra mọi lỗi trả về.

## 12. Kiểm tra bounds và chuyển đổi kiểu

JNI thường nhận jsize, jint, jlong và các kiểu có độ rộng xác định. Khi chuyển sang size_t hoặc kiểu C khác, cần kiểm tra miền giá trị.

Ví dụ:

~~~c
if (length < 0) {
    return ERROR_INVALID_LENGTH;
}

size_t n = (size_t)length;
if (n > MAX_ALLOWED_BYTES) {
    return ERROR_TOO_LARGE;
}
~~~

Trước khi truy cập:

- Kiểm tra reference có NULL không.
- Kiểm tra JNI exception pending.
- Lấy array length/capacity từ API phù hợp.
- Kiểm tra offset <= capacity.
- Kiểm tra length <= capacity - offset để tránh overflow.
- Xác minh pointer có lifetime hợp lệ.

Không dùng offset + length <= capacity nếu phép cộng có thể overflow trước khi so sánh.

## 13. Threading và callback an toàn

Native library đa luồng cần quản lý cả Java thread và native thread.

### 13.1. JNIEnv là thread-specific

Không truyền JNIEnv* từ thread này sang thread khác. Native-created thread cần AttachCurrentThread và lấy JNIEnv riêng. Khi thread kết thúc, detach nếu chính native code đã attach thread đó.

### 13.2. Không callback khi giữ lock không cần thiết

Native callback có thể gọi lại Java, rồi Java có thể gọi ngược vào native library. Nếu callback diễn ra khi đang giữ mutex, có nguy cơ reentrancy hoặc deadlock.

Một thiết kế an toàn hơn:

1. Lấy dữ liệu cần thiết dưới lock.
2. Cập nhật trạng thái native.
3. Thả lock.
4. Gọi callback Java.
5. Xử lý kết quả và lỗi callback.

Nếu cần bảo vệ object qua callback, dùng reference lifecycle phù hợp và đồng bộ close với callback đang chạy.

### 13.3. Shutdown

Khi JVM bắt đầu shutdown:

- Ngừng nhận công việc native mới.
- Ngăn callback mới bắt đầu.
- Chờ operation đang chạy trong giới hạn thời gian.
- Dừng và join native worker.
- Xóa global/weak global references.
- Giải phóng native buffers và handles.
- Không gọi JNI sau khi JVM đã bị destroy.

SIGKILL hoặc process crash không cho native cleanup chạy; tài nguyên của process sẽ do OS thu hồi khi process kết thúc, nhưng dữ liệu chưa flush hoặc tác động bên ngoài có thể vẫn còn.

## 14. Kiểm thử native code trước khi tích hợp

### 14.1. Unit test native library

Kiểm thử C/C++ độc lập khỏi JVM khi có thể. Điều này giúp sanitizer báo lỗi với stack đơn giản hơn và giảm nhiễu từ runtime.

### 14.2. JNI integration tests

Kiểm thử:

- Null và empty input.
- Input cực đại và vượt giới hạn.
- Offset/length không hợp lệ.
- Allocation failure.
- Java exception phát sinh giữa native operation.
- Callback đồng thời.
- Close khi operation đang chạy.
- Thread attach/detach.
- Lặp create/use/close nhiều lần.

### 14.3. Fuzzing

Fuzz dữ liệu đầu vào cho parser/codec native để tìm bounds errors và UB. Bắt đầu trong process test riêng với timeout, memory limit và sanitizer. Lưu seed tái hiện mỗi lỗi tìm được.

### 14.4. Stress và concurrency

Chạy nhiều thread cùng gọi native API, xen kẽ close/cancel và callback. Dùng TSan nếu tương thích. Đảm bảo test có thể lặp lại và ghi lại seed, concurrency, input và build.

### 14.5. Kiểm tra nhiều nền tảng

Native binary phụ thuộc OS/architecture/ABI. Kiểm thử trên mọi nền tảng hỗ trợ, không chỉ môi trường developer. Một lỗi alignment hoặc data race có thể chỉ lộ trên ARM64 hoặc compiler optimization khác.

## 15. Quy trình điều tra khi JVM crash do native code

### Bước 1: Bảo toàn bằng chứng

Giữ application logs, hs_err log, core dump, JDK version, command line, native library versions, image digest và timestamp. Không restart/xóa container trước khi lưu file có thể mất.

### Bước 2: Đọc fatal error log

Xác định signal/exception, problematic frame, current thread, native stack và loaded libraries. Ghi lại PID, thread ID và thời điểm crash.

### Bước 3: Xác minh binary và symbols

Đảm bảo executable, libjvm, JNI library và symbol đúng build. Sai symbol có thể dẫn đến kết luận sai.

### Bước 4: Phân tích core

Dùng GDB/WinDbg để lấy native backtrace cho các thread. Dùng jhsdb nếu cần Java-level stack và core tương thích.

### Bước 5: Lần ngược JNI call path

Từ native frame, tìm function và caller. Kiểm tra các JNI entry point gần đó, input, buffer lifetime, reference, native handle và cleanup path.

### Bước 6: Tái hiện có kiểm soát

Chạy đúng binary và workload trong lab. Bật -Xcheck:jni, ASan/UBSan/TSan hoặc Valgrind phù hợp. Giữ input và seed tái hiện.

### Bước 7: Sửa nguyên nhân

Sửa ownership, bounds, lifetime hoặc synchronization. Không chỉ thêm null check tại dòng crash nếu nguyên nhân thực là use-after-free hoặc memory corruption trước đó.

### Bước 8: Xác minh

Chạy lại test lỗi, fuzz, stress, concurrency và shutdown. So sánh crash rate, correctness và resource usage.

## 16. Ví dụ: lỗi ghi vượt buffer làm crash JVM muộn

Một service nhận payload từ Java và chuyển sang native decoder. Java kiểm tra payload không null nhưng không giới hạn kích thước. Native code cấp phát buffer 1 KiB rồi copy theo length nhận được từ Java.

~~~c
JNIEXPORT jint JNICALL
Java_com_example_Decoder_decode(
        JNIEnv *env,
        jobject self,
        jbyteArray input) {

    jsize length = (*env)->GetArrayLength(env, input);
    char *buffer = malloc(1024);
    if (buffer == NULL) {
        return -1;
    }

    jbyte *bytes = (*env)->GetByteArrayElements(env, input, NULL);
    if (bytes == NULL) {
        free(buffer);
        return -1;
    }

    memcpy(buffer, bytes, (size_t)length); /* Có thể ghi vượt 1024 byte. */

    (*env)->ReleaseByteArrayElements(env, input, bytes, JNI_ABORT);
    int result = native_decode(buffer, (size_t)length);
    free(buffer);
    return result;
}
~~~

Nếu length lớn hơn 1024, memcpy ghi vượt buffer. Crash có thể không xuất hiện tại memcpy; allocator hoặc một thread khác có thể phát hiện corruption sau đó.

### 16.1. Cách sửa

- Kiểm tra length trước khi cấp phát/copy.
- Cấp phát đúng kích thước với overflow check.
- Kiểm tra kết quả GetByteArrayElements.
- Bảo đảm release array ở mọi đường đi.
- Dùng RAII trong C++ hoặc cleanup path trong C.
- Kiểm thử payload biên và payload vượt giới hạn.

Ví dụ kiểm tra:

~~~c
if (length < 0 || (size_t)length > MAX_INPUT_SIZE) {
    jclass ex = (*env)->FindClass(
            env, "java/lang/IllegalArgumentException");
    if (ex != NULL) {
        (*env)->ThrowNew(env, ex, "input too large");
    }
    return -1;
}
~~~

Sau đó cấp phát theo length đã được xác minh, hoặc dùng buffer có capacity được kiểm tra rõ.

### 16.2. Bằng chứng xác nhận

- ASan báo heap-buffer-overflow tại copy.
- Stack chỉ ra native decoder và JNI entry point.
- Test với payload dưới giới hạn thành công.
- Test payload vượt giới hạn trả Java exception có chủ đích.
- Stress test không còn fatal error.

## 17. Ví dụ: use-after-free do callback bất đồng bộ

Java gửi một direct buffer cho native library để xử lý bất đồng bộ. Native code lấy địa chỉ bằng GetDirectBufferAddress, lưu pointer vào task queue rồi trả về Java. Java method kết thúc và không giữ buffer sống. Khi worker native chạy sau đó, vùng backing memory có thể không còn hợp lệ.

### 17.1. Nguyên nhân

Pointer chỉ có ý nghĩa trong lifetime của backing memory. Lưu raw pointer vào queue không tự giữ Java buffer hoặc native allocation sống.

### 17.2. Hướng sửa

Một trong các thiết kế:

- Giữ global reference đến ByteBuffer trong native task context và xóa khi task hoàn tất.
- Copy dữ liệu sang native-owned buffer có ownership rõ.
- Thiết kế API đồng bộ để native operation kết thúc trước khi Java buffer hết lifetime.

Nếu dùng global reference, task cleanup phải DeleteGlobalRef ở mọi đường thành công/lỗi/cancel. Close phải chờ task đang chạy trước khi xóa reference.

### 17.3. Kiểm chứng

Chạy stress test với GC pressure, nhiều task đồng thời và cancellation. Bật -Xcheck:jni để phát hiện một số misuse JNI; dùng ASan nếu lỗi nằm ở native allocation/lifetime. Kiểm tra không còn pointer được dùng sau khi task context đóng.

## 18. Giảm blast radius khi native code không ổn định

Nếu thư viện native có lịch sử crash hoặc không thể kiểm soát source:

- Chạy nó trong worker process riêng.
- Dùng protocol có version và schema rõ.
- Đặt timeout và giới hạn kích thước message.
- Thiết kế retry có giới hạn và idempotency.
- Dùng circuit breaker để tránh gọi liên tục khi worker lỗi.
- Giám sát worker restart/crash rate.
- Không chia sẻ raw pointer qua process boundary.

Đánh đổi là thêm serialization, IPC latency, deployment và vận hành. Đổi lại, native worker có thể restart độc lập và crash không nhất thiết làm mất JVM host.

## 19. Những nhầm lẫn thường gặp

1. **“JNI crash chỉ làm hỏng request hiện tại.”** Không đúng. JNI library cùng process với JVM; native crash có thể kết thúc toàn bộ ứng dụng.
2. **“Java try/catch bắt được SIGSEGV.”** Không đúng. Native signal/access violation không phải Java exception thông thường.
3. **“Problematic frame luôn là nơi gây corruption.”** Không đúng. Đó có thể chỉ là nơi phát hiện corruption đã xảy ra trước đó.
4. **“Pointer khác NULL thì an toàn.”** Không đúng. Pointer có thể dangling hoặc trỏ ngoài allocation.
5. **“Thêm null check sửa được use-after-free.”** Không đúng. Cần ownership/lifetime đúng.
6. **“Free rồi RSS phải giảm ngay.”** Không đúng. Allocator có thể giữ arena hoặc page để tái sử dụng.
7. **“-Xcheck:jni phát hiện mọi lỗi C/C++.”** Không đúng. Nó kiểm tra một số quy tắc JNI, không thay sanitizer memory-safety.
8. **“ASan không báo nghĩa là native code không có bug.”** Không đúng. Chỉ những đường chạy và loại lỗi được instrument mới có cơ hội phát hiện.
9. **“Crash trong libjvm chứng minh JVM có bug.”** Không đủ. Memory corruption từ native library trước đó có thể làm JVM crash muộn.
10. **“Core dump từ bất kỳ JDK nào cũng phân tích được.”** Không đúng. Cần executable, library và symbol đúng build.
11. **“Một test chạy thành công chứng minh race đã hết.”** Không đúng. Race phụ thuộc timing; cần stress/concurrency test và sanitizer phù hợp.
12. **“Native thread tự động có JNIEnv.”** Không đúng. Native-created thread phải attach trước khi gọi JNI.
13. **“GC sẽ giữ direct buffer pointer sống vì native code còn dùng.”** Không đúng. Raw pointer không tự tạo GC root; phải quản lý reference/lifetime.
14. **“Process isolation không cần thiết vì JVM đã có sandbox.”** Không đúng. JNI native code chạy với quyền của process và không được sandbox bởi Java type system.

## 20. Checklist phòng ngừa và xử lý native memory error

- Đã xác định rõ ownership cho mọi buffer, pointer và native handle.
- Không dereference null, dangling hoặc pointer ngoài bounds.
- Mọi allocation có cleanup trên đường thành công và lỗi.
- Không trộn malloc/free với new/delete.
- Không dùng pointer sau Release JNI array/string.
- Direct buffer được giữ sống trong suốt native operation.
- JNI reference đúng loại và đúng thread.
- JNIEnv không được chia sẻ giữa các thread.
- Mọi offset/length được kiểm tra và tránh integer overflow.
- Shared state được đồng bộ; callback không tạo lock-order cycle.
- Native-created thread có attach/detach và shutdown lifecycle rõ.
- Test có -Xcheck:jni khi phù hợp.
- Native build test dùng ASan/UBSan/TSan hoặc Valgrind phù hợp.
- Fuzz/stress/concurrency tests có thể tái hiện và lưu input.
- Fatal error log, core dump và symbol đúng build có quy trình lưu trữ.
- Bản sửa được xác minh trên nhiều input, concurrency và shutdown.
- Cân nhắc process isolation nếu native component có blast radius quá lớn.

## Kết luận

Lỗi native memory-safety có thể ảnh hưởng toàn bộ JVM vì JNI library thông thường chạy trong cùng process với runtime. Null/dangling pointer, use-after-free, out-of-bounds, double free, invalid free và data race có thể làm hỏng heap native, stack hoặc cấu trúc JVM. Crash có thể xảy ra ngay tại lệnh sai hoặc muộn hơn ở một thành phần không liên quan trực tiếp.

Để xử lý đáng tin cậy, hãy bảo toàn hs_err log và core dump, xác minh đúng binary/symbol, lần theo native backtrace về JNI boundary và tái hiện bằng sanitizer/debugger. Phòng ngừa bắt đầu từ ownership, lifetime, bounds checking, exception handling và synchronization rõ ràng. Với thư viện không ổn định hoặc không tin cậy, process isolation giúp giới hạn ảnh hưởng của crash. Chỉ coi sự cố đã được xử lý khi test correctness, sanitizer, concurrency và stress đều hỗ trợ kết luận đó.
