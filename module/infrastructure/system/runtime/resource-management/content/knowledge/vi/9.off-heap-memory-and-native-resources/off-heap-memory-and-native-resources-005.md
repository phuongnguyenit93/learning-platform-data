# Chi phí JNI và thư viện native trong ngân sách tiến trình

## 1. Vì sao JNI và thư viện native ảnh hưởng ngân sách runtime?

Một ứng dụng Java có thể gọi mã native để dùng thư viện nén, mã hóa, xử lý ảnh, cơ sở dữ liệu, tính toán số học hoặc API của hệ điều hành. JNI (Java Native Interface) cung cấp cầu nối giữa Java và mã C/C++. Các thư viện native có thể cải thiện hiệu năng hoặc mở ra khả năng mà Java API không cung cấp trực tiếp, nhưng chúng cũng đưa thêm chi phí và trách nhiệm quản lý vào tiến trình.

Điểm quan trọng là Java heap không đại diện cho toàn bộ bộ nhớ mà process sử dụng. Một thư viện native có thể cấp phát bộ nhớ bằng malloc/new, tạo thread riêng, mở file/socket, ánh xạ file vào bộ nhớ hoặc giữ cache nội bộ. Các vùng này có thể không xuất hiện trong heap dump như object Java thông thường, nhưng vẫn tiêu thụ memory limit của container hoặc máy chủ.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, quản lý CPU, heap và off-heap, thread, file, socket, connection pool và buffer phải được nhìn như một ngân sách thống nhất. Bài này tập trung vào chi phí JNI và thư viện native, gồm:

- Chi phí đi qua ranh giới Java/native và chuyển đổi dữ liệu.
- Bộ nhớ native, direct buffer, native thread và tài nguyên do thư viện sở hữu.
- Vòng đời cấp phát, chuyển giao và giải phóng.
- Cách đo native memory, RSS/PSS và giới hạn container.
- Cách phát hiện leak, CPU contention, lỗi JNI và sự cố native.

JNI không tự động làm ứng dụng nhanh hơn. Nó chỉ là một cơ chế gọi mã khác. Hiệu năng cuối cùng phụ thuộc kích thước công việc, số lần qua ranh giới, cách truyền dữ liệu, chi phí copy, khả năng tận dụng thư viện và cách quản lý vòng đời.

## 2. Java heap và native memory là hai vùng khác nhau

Java heap chứa object được JVM quản lý bởi Garbage Collector. Native memory nằm ngoài heap và có thể được cấp phát bởi JVM, JNI code, thư viện native hoặc hệ điều hành.

Một mô hình ngân sách tiến trình có thể gồm:

    Process memory
      = Java heap
      + Metaspace
      + Code cache
      + Java thread stacks
      + Native-created thread stacks
      + Direct buffers
      + JNI / native library allocations
      + Memory-mapped regions
      + Shared libraries and runtime overhead

Đây là mô hình phân loại để điều tra, không phải phép cộng chính xác cho mọi hệ điều hành. Một số vùng được chia sẻ giữa nhiều process; RSS, PSS và cgroup memory có cách accounting khác nhau.

### 2.1. Những vùng thường nằm ngoài heap

| Vùng | Nguồn cấp phát | Ví dụ |
|---|---|---|
| JNI/native heap | malloc, calloc, realloc, C++ new hoặc allocator riêng | Buffer C, cấu trúc dữ liệu, cache của thư viện |
| Direct memory | ByteBuffer.allocateDirect hoặc API native tương ứng | Buffer phục vụ I/O |
| Thread stack | JVM hoặc thư viện tạo thread | Stack của Java thread và native thread |
| Metaspace/code cache | JVM | Metadata class và mã JIT |
| Memory mapping | mmap hoặc API ánh xạ của hệ điều hành | File mapping, thư viện dùng vùng chia sẻ |
| Native handle | API hệ điều hành hoặc thư viện | File descriptor, socket, GPU/context handle |
| Shared library pages | Loader của hệ điều hành | Mã và dữ liệu của file thư viện đã nạp |

Một số thư viện giữ bộ nhớ đã giải phóng ở allocator arena hoặc cache nội bộ để tái sử dụng. Vì vậy, gọi free() thành công không bảo đảm RSS giảm ngay. Cần phân biệt bộ nhớ không còn được ứng dụng sử dụng với bộ nhớ allocator vẫn giữ để tái sử dụng.

### 2.2. Vì sao heap còn dư nhưng container vẫn OOM?

Giả sử JVM đặt heap max là 1 GiB và heap đang dùng 500 MiB. Container có memory limit 2 GiB, nhưng thư viện native tạo thêm nhiều buffer và thread. Tổng memory charge của container có thể vượt 2 GiB dù Java heap chưa gần giới hạn.

Trong tình huống này:

- GC có thể chạy nhiều hơn nhưng không thu hồi được malloc buffer do native code sở hữu.
- Heap dump có thể không chỉ ra vùng native đang chiếm bộ nhớ.
- Process có thể bị hệ điều hành hoặc container runtime kết thúc do vượt memory limit.
- JVM có thể không kịp ném OutOfMemoryError Java heap space trước khi process bị kill.

Do đó, khi heap ổn định nhưng RSS hoặc cgroup memory tăng, cần điều tra off-heap và native allocation.

## 3. Chi phí đi qua ranh giới JNI

Một lời gọi Java sang native có thể bao gồm nhiều bước:

1. JVM chuyển từ execution context Java sang native method.
2. JNI cung cấp JNIEnv và các API để native code tương tác với JVM.
3. Tham số được chuyển đổi hoặc tham chiếu theo quy tắc JNI.
4. Native code thực hiện công việc và có thể gọi ngược về Java.
5. Kết quả được chuyển lại Java và các reference tạm được xử lý.

Bản thân việc chuyển ranh giới có overhead. Chi phí có thể nhỏ so với một phép tính native lớn, nhưng trở nên đáng kể khi một thao tác rất nhỏ được gọi hàng triệu lần.

### 3.1. Gọi native quá nhỏ và quá thường xuyên

Ví dụ, nếu Java gọi native cho từng phần tử:

    for (int i = 0; i < values.length; i++) {
        values[i] = nativeTransform(values[i]);
    }

Ứng dụng có thể phải trả chi phí chuyển Java/native cho mỗi phần tử. Với phép biến đổi đơn giản, overhead gọi JNI và chuyển tham số có thể lớn hơn công việc thực tế.

Một thiết kế khác là gom dữ liệu thành batch:

    nativeTransformBatch(values, values.length);

Native code xử lý cả vùng dữ liệu trong một lần gọi. Batching giảm số lần chuyển ranh giới, nhưng cần cân nhắc kích thước batch, latency, bộ nhớ tạm và khả năng hủy.

Nguyên tắc là giữ công việc đủ lớn trong mỗi lần gọi native để overhead của JNI không chiếm phần lớn thời gian.

### 3.2. Marshalling và copy dữ liệu

Khi truyền object hoặc array Java sang native, dữ liệu có thể cần chuyển đổi định dạng hoặc sao chép. Ví dụ, một String Java dùng UTF-16 nội bộ theo mô hình JVM, trong khi thư viện native có thể cần UTF-8. Việc chuyển encoding tạo CPU cost và buffer tạm.

Với byte array hoặc primitive array, JNI có các API như GetByteArrayElements. JVM có thể trả pointer trực tiếp tới vùng dữ liệu hoặc tạo bản sao, tùy implementation và trạng thái runtime. Code không được giả định lúc nào cũng zero-copy.

Nếu JNI trả về một bản sao, native code phải gọi ReleaseByteArrayElements với mode phù hợp. Nếu không release, có thể giữ tài nguyên hoặc không đồng bộ dữ liệu theo ý định. Các mode phổ biến gồm:

- 0: copy dữ liệu đã thay đổi về array nếu cần và release pointer.
- JNI_COMMIT: commit nội dung nhưng giữ pointer để tiếp tục dùng theo hợp đồng API.
- JNI_ABORT: bỏ thay đổi trên bản sao và release pointer.

Cần đọc đúng semantics của từng API; không dùng mode chỉ dựa trên tên gọi.

### 3.3. Pinning và critical array access

Một số API có thể pin vùng nhớ Java trong thời gian native code truy cập. Pinning kéo dài có thể cản trở một số hoạt động của GC hoặc làm giảm khả năng di chuyển object tùy collector và implementation.

GetPrimitiveArrayCritical và ReleasePrimitiveArrayCritical được thiết kế cho vùng truy cập ngắn, nhạy với copy/pinning. Trong critical section:

- Không giữ pointer lâu hơn mức cần thiết.
- Không thực hiện I/O hoặc chờ lock.
- Không gọi các JNI function tùy ý ngoài những thao tác được phép trong critical section.
- Luôn release pointer trên mọi đường chạy.

Không dùng critical API như cách mặc định để tăng tốc một đoạn native dài. Nếu công việc dài, hãy cân nhắc copy có kiểm soát, direct buffer hoặc API phù hợp hơn.

## 4. Direct ByteBuffer và truyền dữ liệu off-heap

Direct ByteBuffer có thể được dùng để chia sẻ vùng nhớ trực tiếp giữa Java và native code. JNI có thể lấy địa chỉ và capacity của direct buffer thông qua GetDirectBufferAddress và GetDirectBufferCapacity.

Ví dụ minh họa:

    ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
    nativeProcess(buffer, buffer.remaining());

Native method có thể nhận ByteBuffer và đọc/ghi vùng dữ liệu tương ứng. Cách này có thể tránh một số lần copy giữa heap array và native buffer, đặc biệt trong đường I/O hoặc xử lý dữ liệu lớn.

Tuy nhiên, direct buffer không bảo đảm toàn bộ pipeline zero-copy. Một thư viện hoặc hệ điều hành vẫn có thể copy dữ liệu ở các tầng khác. Direct buffer cũng tiêu thụ native memory và cần được giới hạn.

### 4.1. Giữ ByteBuffer sống trong thời gian native dùng địa chỉ

Địa chỉ lấy từ direct buffer chỉ hợp lệ theo vòng đời và hợp đồng của buffer. Java code phải giữ reference tới buffer trong suốt thời gian native code sử dụng vùng nhớ. Không lưu pointer rồi tiếp tục dùng sau khi buffer không còn được bảo đảm sống.

Nếu native code giữ pointer sau khi lời gọi JNI trả về, API phải có hợp đồng lifetime rõ ràng: ai giữ buffer, khi nào được release và làm sao bảo đảm Java object vẫn sống. Một lựa chọn là native code chỉ dùng buffer đồng bộ trong lời gọi; cách này dễ quản lý hơn.

### 4.2. ByteBuffer position, limit và slice

Native code cần biết offset và số byte hợp lệ. Không giả định capacity là số byte còn lại. Java ByteBuffer có position, limit và capacity; phần dữ liệu hợp lệ thường được mô tả bởi position/remaining.

Khi truyền buffer, hãy truyền rõ offset và length hoặc quy ước rằng native code bắt đầu từ địa chỉ tương ứng với buffer base. Nếu dùng slice hoặc duplicate, kiểm tra cách API trả địa chỉ và capacity cho object đó.

### 4.3. Giới hạn direct memory

Direct buffer không nằm trong Java heap. Tùy cấu hình JVM, lượng direct memory có thể bị giới hạn bởi MaxDirectMemorySize hoặc các giới hạn khác của runtime. Khi direct memory cạn, ứng dụng có thể nhận lỗi cấp phát direct buffer dù heap còn dư.

Theo dõi:

- Direct buffer count và total capacity nếu MXBean hỗ trợ.
- Direct memory usage theo JMX hoặc runtime metrics.
- Số buffer đang mượn và đang rảnh trong pool.
- Thời gian giữ buffer.
- Container memory và process RSS.

Nếu dùng buffer pool, phải trả buffer đúng một lần sau khi mọi consumer hoàn tất. Không trả buffer khi native code vẫn đang đọc hoặc ghi.

## 5. Native allocation và ownership

Native memory không được GC thu hồi như object Java thông thường. Nếu code gọi malloc/new, cần có thao tác free/delete hoặc API destroy tương ứng.

### 5.1. Ghép cặp cấp phát và giải phóng

Mỗi API tạo resource phải có đường giải phóng tương ứng:

| Cấp phát/tạo | Giải phóng/đóng |
|---|---|
| malloc / calloc | free |
| C++ new | delete |
| new[] | delete[] |
| thư viện createHandle | thư viện destroyHandle |
| tạo native context | close/destroy context |
| mở native file/socket | close tương ứng |
| tạo native thread | yêu cầu dừng và join hoặc detach theo hợp đồng |

Không được trộn cặp cấp phát và giải phóng từ allocator khác nhau. Ví dụ, bộ nhớ được cấp bởi allocator riêng của thư viện cần được trả bằng hàm release của chính thư viện, không tự ý gọi free().

### 5.2. Một owner rõ ràng cho native handle

Java wrapper có thể đại diện cho native handle bằng một long hoặc object opaque. Wrapper nên triển khai AutoCloseable để caller dùng try-with-resources:

    try (NativeImage image = NativeImage.open(path)) {
        image.resize(width, height);
        image.write(outputPath);
    }

Ở phía Java, close() gọi native destroy/release tương ứng. API cần quy định:

- Handle do ai tạo và ai sở hữu?
- Có được chia sẻ giữa nhiều thread không?
- close() có idempotent không?
- Sau close(), method khác trả lỗi gì?
- Nếu tạo native resource thành công một phần rồi thất bại thì ai cleanup?
- Nếu callback hoặc tác vụ bất đồng bộ còn dùng handle thì close phải chờ hay từ chối?

### 5.3. Đóng an toàn và chống double free

Một wrapper có thể bảo vệ việc close nhiều lần:

    public final class NativeImage implements AutoCloseable {
        private long handle;

        public synchronized void close() {
            if (handle != 0) {
                long current = handle;
                handle = 0;
                nativeDestroy(current);
            }
        }
    }

Đây là ví dụ minh họa. Trong code thực tế, cần đồng bộ cả các method đang dùng handle với close(). Nếu một thread đang gọi native method trong khi thread khác close, native code có thể truy cập vùng nhớ đã free. Có thể dùng lock, reference count hoặc lease để đợi operation đang chạy kết thúc trước khi destroy.

Đặt handle về trạng thái invalid trước khi destroy giúp ngăn một số lần close lặp, nhưng không tự giải quyết race với native operation đang chạy.

### 5.4. Cleaner không thay thế close xác định

Cleaner hoặc cơ chế fallback có thể hỗ trợ thu hồi khi caller quên đóng, nhưng thời điểm chạy không được bảo đảm. Không dùng Cleaner làm cơ chế chính cho resource native có giới hạn hoặc có tác dụng phụ.

Ưu tiên AutoCloseable và try-with-resources. Có thể dùng Cleaner như hàng rào an toàn để ghi cảnh báo hoặc cleanup dự phòng, nhưng vẫn phải thiết kế explicit close.

## 6. JNI references và object lifetime

JNI cung cấp local reference, global reference và weak global reference để native code giữ tham chiếu tới object Java.

### 6.1. Local reference

Local reference thường chỉ có hiệu lực trong native method invocation và được JVM thu hồi khi native method kết thúc. Tuy nhiên, nếu native method chạy lâu và tạo nhiều local reference trong vòng lặp lớn, số reference có thể tăng đáng kể trước khi method trả về.

Có thể xóa local reference sớm bằng DeleteLocalRef hoặc dùng PushLocalFrame/PopLocalFrame để quản lý một nhóm reference:

    for (int i = 0; i < count; i++) {
        jobject item = createJavaObject(env, i);
        processObject(env, item);
        env->DeleteLocalRef(item);
    }

Điều này đặc biệt quan trọng trong native method xử lý hàng nghìn hoặc hàng triệu phần tử.

### 6.2. Global reference

Global reference giữ object Java sống qua nhiều native method invocation. Nó phải được giải phóng bằng DeleteGlobalRef khi không còn cần thiết.

Nếu thư viện tạo global reference cho callback, listener hoặc cache mà quên xóa, object Java và toàn bộ graph mà nó giữ có thể không được GC thu hồi. Đây là một dạng retention do JNI gây ra dù native allocation không trực tiếp lớn.

### 6.3. Weak global reference

Weak global reference không giữ object sống như global reference thông thường. Native code cần kiểm tra object còn tồn tại trước khi sử dụng và không được coi weak reference là owner của object.

Dùng weak global reference khi cache hoặc callback không cần giữ object sống lâu, nhưng cần xử lý trường hợp object đã bị GC.

### 6.4. Pending Java exception

Một JNI call có thể làm phát sinh Java exception. Native code phải kiểm tra trạng thái exception và xử lý đúng. Khi Java exception đang pending, nhiều JNI call tiếp theo không được thực hiện như bình thường.

Dùng ExceptionCheck hoặc ExceptionOccurred theo đúng API, sau đó trả về Java hoặc xử lý exception có chủ đích. Không bỏ qua exception rồi tiếp tục thao tác với object hoặc handle có thể không hợp lệ.

## 7. Native thread và chi phí stack

Thư viện native có thể tạo thread riêng để xử lý nền, quản lý connection, nén, giải mã hoặc callback. Những thread này vẫn thuộc process và tiêu thụ native stack cùng các tài nguyên khác.

### 7.1. Thread được tạo từ Java và thread được tạo từ native

Nếu Java tạo thread rồi gọi native method, JVM đã quản lý thread đó. Native code nhận JNIEnv tương ứng trong lời gọi.

Nếu thư viện C/C++ tự tạo thread và muốn gọi JNI, thread đó phải attach vào JVM trước khi dùng JNI, sau đó detach khi kết thúc theo hợp đồng.

Một số nguyên tắc:

- JNIEnv là thread-specific; không chia sẻ JNIEnv pointer giữa các thread.
- Native-created thread cần AttachCurrentThread hoặc API tương ứng trước khi gọi JNI.
- Thread cần DetachCurrentThread khi hoàn tất nếu nó đã attach theo cách thủ công.
- Không detach thread do JVM quản lý từ Java code.
- Global reference dùng cho callback phải được giải phóng khi callback kết thúc hoặc bị hủy.

### 7.2. Thread stack và thread count

Mỗi native thread thường cần stack và metadata riêng. Nếu thư viện tạo quá nhiều thread, process có thể tăng memory footprint dù số Java thread không thay đổi.

Một số thư viện còn tạo worker pool nội bộ. Nếu ứng dụng có nhiều replica hoặc mỗi request khởi tạo một native context tạo thêm thread, tổng thread có thể tăng nhanh.

Theo dõi:

- Tổng số thread của process.
- Số Java thread và native thread nếu có thể phân biệt.
- Thread stack size và virtual memory.
- CPU usage theo thread.
- Thread do từng thư viện tạo.
- Thread có bị giữ lại sau khi context đóng không.

Nên cấu hình số worker native theo CPU quota và concurrency thực tế. Không để mỗi request tự tạo một nhóm thread riêng nếu một pool dùng chung có thể đáp ứng.

## 8. Callback từ native sang Java và lifetime bất đồng bộ

Một số thư viện native gọi callback Java khi công việc hoàn tất hoặc khi có event. Callback có thể được gọi từ native-created thread, vì vậy cần xử lý thread attachment và reference lifetime.

### 8.1. Giữ callback object

Nếu native code cần gọi lại Java sau khi native method ban đầu đã trả về, nó thường phải giữ global reference tới callback object. Khi đăng ký callback, cần có API unregister/cancel và giải phóng global reference khi callback không còn được gọi.

Không giữ callback vô thời hạn trong global map nếu request hoặc session đã kết thúc. Nếu callback gắn với một tác vụ, cleanup phải diễn ra khi tác vụ hoàn tất, thất bại hoặc bị hủy.

### 8.2. Không gọi callback sau khi owner đã đóng

Race có thể xảy ra giữa callback và close:

1. Native worker chuẩn bị gọi callback.
2. Java owner gọi close và giải phóng native context.
3. Native worker tiếp tục dùng callback hoặc context đã bị destroy.

Cần một cơ chế đồng bộ lifecycle: ngừng phát callback mới, chờ callback đang chạy hoàn tất, rồi mới destroy context và xóa global reference. Không chỉ xóa reference trong Java mà bỏ qua thread native còn đang dùng nó.

### 8.3. Cancellation native không tự theo Java interrupt

Thread.interrupt() không tự động dừng một native function đang block trong thư viện. Cần API cancellation riêng, timeout native, đóng handle để đánh thức I/O hoặc cơ chế stop được thư viện hỗ trợ.

Nếu native operation có thể chạy lâu, API Java nên cung cấp deadline/cancel handle. Khi caller timeout, owner cần biết native operation đã dừng thật hay vẫn giữ buffer, thread và handle.

## 9. Exception, lỗi native và độ an toàn của process

Java exception và lỗi native có mô hình khác nhau.

### 9.1. Chuyển lỗi native thành Java exception

JNI code nên phát hiện lỗi từ thư viện native và chuyển thành exception phù hợp, ví dụ IOException, IllegalStateException hoặc exception chuyên biệt. Không để mã lỗi bị bỏ qua rồi trả về object không hợp lệ.

Nếu native code phát sinh C++ exception, cần bắt exception bên trong biên native và chuyển thành Java exception hoặc error code. Không để C++ exception vượt qua JNI boundary.

### 9.2. Segmentation fault và memory corruption

Lỗi như use-after-free, buffer overflow, double free hoặc truy cập pointer không hợp lệ có thể làm crash toàn bộ JVM process. Khác với Java exception, lỗi native có thể không được catch an toàn ở tầng ứng dụng.

Dấu hiệu có thể gồm:

- Process kết thúc bất ngờ.
- File hs_err_pid xuất hiện.
- Core dump hoặc crash dump được tạo.
- Log báo SIGSEGV, SIGBUS hoặc lỗi native tương ứng.
- Crash stack trace chỉ tới thư viện native hoặc JNI method.

Khi gặp lỗi, lưu lại JVM version, OS/architecture, phiên bản thư viện, JVM flags và crash dump phù hợp. Native crash cần được điều tra bằng symbol và debug information của đúng binary.

### 9.3. Kiểm tra JNI trong môi trường test

HotSpot có tùy chọn -Xcheck:jni để phát hiện một số lỗi sử dụng JNI như reference sai, tham số không hợp lệ hoặc gọi API sai thread. Tùy chọn này có overhead và phù hợp với môi trường development/test hoặc một đợt kiểm tra có kiểm soát.

Với native code do đội ứng dụng sở hữu, có thể dùng AddressSanitizer, UndefinedBehaviorSanitizer, Valgrind hoặc công cụ tương ứng của compiler/platform để tìm memory error. Chỉ dùng công cụ phù hợp với hệ điều hành, toolchain và cách build thư viện.

## 10. Chi phí CPU của JNI và thư viện native

Native code có thể nhanh hơn Java khi dùng thuật toán tối ưu, SIMD, thư viện chuyên dụng hoặc API hệ điều hành. Tuy nhiên, tổng chi phí không chỉ là thời gian chạy bên trong hàm native.

Một lời gọi có thể tiêu tốn:

- Chi phí chuyển Java/native.
- Chuyển đổi kiểu và encoding.
- Copy dữ liệu vào/ra.
- Cấp phát buffer tạm.
- Đồng bộ hóa giữa Java thread và native thread.
- Callback qua lại giữa hai môi trường.
- Chi phí quản lý handle và lifecycle.

Nếu native code xử lý một lượng dữ liệu lớn trong một lần gọi, overhead ranh giới có thể nhỏ so với công việc. Nếu chỉ xử lý vài byte mỗi lần và gọi lặp rất thường xuyên, overhead có thể chiếm phần lớn latency.

### 10.1. Benchmark đúng đường đi thực tế

Khi so sánh Java với JNI, cần đo:

1. Thời gian của thuật toán thuần Java.
2. Thời gian native computation khi dữ liệu đã ở native memory.
3. Tổng thời gian gồm marshalling/copy và JNI boundary.
4. Allocation và memory footprint của cả hai cách.
5. Throughput và tail latency khi chạy concurrency thực tế.
6. CPU usage của process và container.

Không benchmark riêng hàm native rồi kết luận toàn bộ ứng dụng sẽ nhanh hơn. Hãy đo cả dữ liệu vào/ra, chuyển đổi, allocation và đồng bộ.

### 10.2. Batch, reuse và giảm copy

Các cách giảm chi phí:

- Gộp nhiều thao tác nhỏ thành một lời gọi batch.
- Dùng buffer có lifetime rõ để tái sử dụng.
- Tránh chuyển String/array qua lại nhiều lần.
- Chỉ chuyển dữ liệu mà native code thực sự cần.
- Tránh callback qua biên giới trong vòng lặp nóng.
- Giảm đồng bộ giữa Java thread và native worker.
- Dùng direct buffer khi phù hợp và đã đo lợi ích.

Tối ưu phải dựa trên profile. Không thêm native layer chỉ vì kỳ vọng mã C luôn nhanh hơn Java.

## 11. Lập ngân sách bộ nhớ cho JNI và native library

Heap max chỉ giới hạn Java heap, không phải giới hạn toàn bộ process. Cần dành ngân sách riêng cho native allocation, direct memory, thread stack và vùng memory-mapped.

Ví dụ minh họa với container memory limit 2 GiB:

| Hạng mục | Ngân sách dự kiến |
|---|---:|
| Java heap max | 768 MiB |
| Metaspace | 128 MiB |
| Code cache | 64 MiB |
| Thread stacks | 128 MiB |
| Direct buffers | 192 MiB |
| JNI và native library allocations | 256 MiB |
| Mapped/shared/runtime overhead | 128 MiB |
| Safety headroom | 256 MiB |
| **Tổng kế hoạch** | **1.920 MiB** |
| Phần còn lại chưa phân bổ | 128 MiB |

Đây là ví dụ để lập kế hoạch, không phải cấu hình mặc định. Giá trị thực tế phải được đo trên workload, số thread, native library và giới hạn container. Không phải mọi hạng mục đều có thể được giới hạn bằng một JVM flag duy nhất.

### 11.1. Ngân sách native phải có owner

Với mỗi thư viện native, cần xác định:

- Native library có cache hoặc arena nội bộ không?
- Mỗi context/handle tiêu thụ bao nhiêu bộ nhớ?
- Mỗi request có tạo native context mới không?
- Có giới hạn số context, buffer hoặc native worker không?
- API destroy có giải phóng toàn bộ memory và thread không?
- Memory allocator có giữ arena sau khi free không?
- Có metric để đo native allocation hoặc số handle đang sống không?

Nếu thư viện không cung cấp metric, cần dùng profiler hoặc instrumentation phù hợp. Đừng mặc định native allocation không giới hạn chỉ vì không nằm trong heap.

### 11.2. Tính tổng theo số replica

Nếu mỗi replica có ngân sách native tối đa 256 MiB và hệ thống chạy 12 replica, khả năng tiêu thụ native memory ở cấp toàn hệ thống có thể lên tới 3 GiB, chưa tính các thành phần khác.

Cần nhân ngân sách theo số replica tối đa và xem autoscaling. Cũng cần tính các native thread, connection và cache được tạo theo mỗi instance.

### 11.3. Đặt giới hạn cho từng loại bộ nhớ

Có thể dùng:

- Heap max để giới hạn Java heap.
- MaxDirectMemorySize để giới hạn direct buffer theo hành vi JVM hỗ trợ.
- Giới hạn thread/concurrency để kiểm soát stack và native context.
- Pool size để giới hạn số handle hoặc context đồng thời.
- Library-specific configuration để giới hạn cache, worker hoặc allocator.
- Container memory limit để đặt giới hạn cuối cùng cho process group.

Container limit là hàng rào cuối, không thay thế ngân sách nội bộ. Nếu chỉ dựa vào container kill, ứng dụng có thể bị kết thúc đột ngột trước khi cleanup hoặc trả lỗi có kiểm soát.

## 12. Đo native memory và đối chiếu RSS/PSS

### 12.1. Native Memory Tracking (NMT)

HotSpot có Native Memory Tracking để theo dõi một số nhóm native memory do JVM quản lý. Có thể bật từ lúc khởi động:

    -XX:NativeMemoryTracking=summary

Hoặc mức chi tiết:

    -XX:NativeMemoryTracking=detail

Sau đó dùng jcmd:

    jcmd <pid> VM.native_memory summary scale=MB
    jcmd <pid> VM.native_memory baseline
    jcmd <pid> VM.native_memory summary.diff scale=MB

NMT hữu ích để theo dõi các vùng như Java Heap, Class, Thread, Code, GC và các vùng JVM khác tùy phiên bản. NMT có overhead và cần được bật lúc JVM khởi động.

**Giới hạn quan trọng:** NMT không bảo đảm theo dõi mọi malloc/new được thực hiện trực tiếp bên trong thư viện bên thứ ba. Một thư viện native có thể cấp phát qua allocator riêng hoặc gọi malloc trực tiếp mà không đi qua cơ chế tracking của HotSpot. Vì vậy, NMT không thay thế công cụ đo native allocation của hệ điều hành hoặc allocator.

### 12.2. RSS và PSS

Trên Linux:

- **RSS (Resident Set Size):** số trang bộ nhớ đang resident của process. Trang shared có thể được tính vào RSS của nhiều process.
- **PSS (Proportional Set Size):** phân bổ trang shared theo tỷ lệ giữa các process cùng chia sẻ.
- **Virtual size:** không gian địa chỉ ảo được ánh xạ hoặc dành trước; không đồng nghĩa toàn bộ đã chiếm RAM vật lý.

Có thể kiểm tra bằng các công cụ như:

    ps -o pid,rss,vsz,nlwp,cmd -p <pid>
    pmap -x <pid>
    cat /proc/<pid>/smaps_rollup

RSS tăng có thể đến từ heap, native malloc, direct buffer, thread stack, mapped file hoặc shared library pages. PSS giúp hiểu phần bộ nhớ chia sẻ, nhưng vẫn cần đối chiếu cgroup.

### 12.3. Container memory và cgroup

Trong Linux cgroup v2, có thể quan sát các file như:

    cat /sys/fs/cgroup/memory.current
    cat /sys/fs/cgroup/memory.max
    cat /sys/fs/cgroup/memory.stat
    cat /sys/fs/cgroup/memory.events

Các file này cho biết memory usage, limit, thành phần accounting và sự kiện như OOM theo cgroup. Đường dẫn thực tế phụ thuộc runtime và mount namespace.

Cgroup memory có thể bao gồm anonymous memory, file-backed memory và một số loại kernel memory. Không nên cộng RSS của từng process một cách máy móc để suy ra memory.current; shared pages và accounting có thể làm kết quả khác.

Trên Windows, có thể dùng Process Explorer, VMMap và Performance Monitor để xem working set, private bytes, mapped files và thread. Chọn công cụ theo hệ điều hành chạy production, không chỉ theo máy phát triển.

### 12.4. Đối chiếu các nguồn đo

| Nguồn đo | Phản ánh | Giới hạn |
|---|---|---|
| Heap metrics/JMX | Java heap used, committed, max | Không bao phủ native allocation |
| NMT | Nhiều nhóm native memory do HotSpot quản lý | Không bao phủ mọi allocator của thư viện ngoài |
| RSS | Trang resident của process | Shared pages có thể bị tính lặp khi cộng nhiều process |
| PSS | Phân bổ trang shared | Không thay thế cgroup accounting |
| cgroup memory.current | Memory charge của container/cgroup | Không luôn khớp tổng RSS của các process |
| Native allocator profiler | Allocation/free của allocator được instrument | Cần đúng allocator và có thể có overhead |

## 13. Chẩn đoán native memory leak

Native memory leak xảy ra khi bộ nhớ được cấp phát nhưng không được release, hoặc reference/handle khiến resource không thể thu hồi. Nó có thể tồn tại dù Java heap sau GC ổn định.

Dấu hiệu:

- RSS hoặc cgroup memory tăng theo thời gian.
- Heap used sau GC tương đối ổn định.
- NMT có thể cho thấy một số category JVM tăng, hoặc không giải thích được phần tăng.
- Số native thread hoặc native handle tăng.
- Ứng dụng lỗi cấp phát native memory hoặc bị container OOM kill.
- Restart process làm memory usage giảm tạm thời.

### 13.1. Quy trình điều tra

1. Ghi lại baseline của heap, RSS/PSS, cgroup memory và số thread.
2. Bật NMT nếu có thể thực hiện từ lần khởi động kế tiếp.
3. Lấy NMT baseline và diff theo các cửa sổ thời gian.
4. So sánh heap after GC với RSS và cgroup memory.
5. Kiểm tra direct buffer count/capacity.
6. Kiểm tra số native thread, file/socket handle và native context.
7. Dùng native allocator profiler hoặc công cụ hệ điều hành nếu NMT không giải thích phần tăng.
8. Xem các đường code tạo handle, buffer, callback và global reference.
9. Kiểm tra mọi nhánh success, exception, timeout, cancellation và shutdown.
10. Lặp lại workload tương tự sau khi sửa để xác nhận memory growth không còn tăng liên tục.

### 13.2. Phân biệt leak với allocator retention

Sau khi free, allocator có thể giữ vùng nhớ trong arena để tái sử dụng thay vì trả ngay cho OS. RSS có thể vẫn cao dù ứng dụng không còn giữ allocation đó.

Để phân biệt:

- Theo dõi allocated/in-use bytes nếu allocator cung cấp.
- So sánh heap/native allocation profiler với RSS.
- Kiểm tra số context/handle đang sống.
- Xem memory usage có ổn định sau warm-up hay tăng liên tục.
- Đánh giá hành vi allocator khi workload giảm.

Không gọi đây là leak chỉ vì RSS không giảm ngay sau free. Cần xem bộ nhớ còn được allocator giữ để tái sử dụng hay vẫn có allocation không được giải phóng.

## 14. Lỗi tích hợp JNI và thư viện native thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Quên free/destroy | Native memory leak | Wrapper AutoCloseable và ownership rõ |
| Double free | Heap corruption hoặc crash | Handle state, idempotent close và đồng bộ lifetime |
| Dùng pointer sau khi release | Use-after-free, crash hoặc dữ liệu sai | Ràng buộc pointer lifetime và chờ consumer |
| Quên ReleaseByteArrayElements | Giữ pointer/copy hoặc làm sai đồng bộ dữ liệu | Ghép acquire/release trong mọi nhánh |
| Quên DeleteGlobalRef | Giữ object Java sống ngoài ý muốn | Unregister callback và xóa global reference |
| Local reference tích lũy trong loop | Tăng áp lực reference/native bookkeeping | DeleteLocalRef hoặc local frame |
| Chia sẻ JNIEnv giữa thread | JNI misuse, crash hoặc undefined behavior | Lấy JNIEnv riêng sau attach trên từng thread |
| Native thread không detach | Giữ tài nguyên thread/JVM | Detach khi thread kết thúc theo hợp đồng |
| Exception C++ vượt JNI boundary | Hành vi không xác định hoặc terminate | Catch và chuyển thành Java exception/error |
| Java exception đang pending bị bỏ qua | JNI call tiếp theo sai hoặc lỗi | Kiểm tra và xử lý pending exception |
| Native call block vô hạn | Giữ thread, buffer và handle | Timeout/cancel API ở tầng native |
| ABI/library mismatch | UnsatisfiedLinkError hoặc crash | Kiểm tra OS, architecture, ABI và dependency |

## 15. Quản lý nạp thư viện và tương thích runtime

Thư viện native phụ thuộc hệ điều hành, kiến trúc CPU, ABI, phiên bản compiler/runtime và các thư viện phụ thuộc. Một binary build cho Linux x86-64 không thể dùng trực tiếp trên Windows hoặc ARM64.

### 15.1. Nạp thư viện

Java thường nạp thư viện qua System.loadLibrary hoặc System.load. Cần xác định:

- Đường dẫn thư viện thực tế.
- Phiên bản binary.
- Kiến trúc và ABI.
- Dependency native cần có trên máy.
- Cơ chế class loader và nơi thư viện được nạp.
- Cách cập nhật hoặc rollback binary.

Một số lỗi xuất hiện khi thư viện không tìm thấy, thiếu symbol hoặc dependency không tương thích. Cần kiểm tra thông báo UnsatisfiedLinkError và dependency tree của binary.

### 15.2. Vòng đời library-level và request-level

Thư viện thường được nạp ở application/class-loader scope, trong khi native context có thể được tạo theo request, session hoặc worker. Không nên nạp/unload thư viện cho mỗi request nếu không có lý do rõ ràng.

Phân biệt:

- Library loaded: mã thư viện đã được nạp vào process.
- Native context created: một instance/tài nguyên cụ thể do thư viện quản lý.
- Operation running: một lần xử lý đang dùng context.
- Context destroyed: tài nguyên instance được giải phóng.
- Library unloaded: mã thư viện được gỡ theo cơ chế runtime/class loader, nếu điều kiện cho phép.

Không dựa vào JNI_OnUnload để cleanup resource của từng request. Thời điểm unload library không phải lifecycle event xác định cho từng operation.

## 16. Thiết kế tích hợp native an toàn

Một thiết kế tốt cần giữ boundary hẹp và hợp đồng ownership rõ.

### 16.1. Bọc native API bằng Java facade

Không để nhiều module gọi native method trực tiếp. Tạo facade Java có trách nhiệm:

- Kiểm tra input và giới hạn kích thước.
- Tạo native context.
- Chuyển đổi dữ liệu.
- Áp dụng timeout/cancellation nếu hỗ trợ.
- Chuyển lỗi native thành Java exception.
- Đóng native handle đúng lúc.
- Ghi metric về thời gian, allocation và số resource.

Facade giúp code nghiệp vụ không phải biết chi tiết malloc/free, JNIEnv hay handle native.

### 16.2. Giới hạn concurrency

Một native library có thể không thread-safe hoặc dùng cache/allocator toàn cục. Cần đọc tài liệu và kiểm thử thread safety.

Nếu thư viện có giới hạn context hoặc native worker, dùng semaphore hoặc pool để giới hạn concurrency. Không tạo vô hạn native context theo số request đồng thời.

### 16.3. Giữ thời gian native call có thể kiểm soát

Native call dài có thể giữ Java worker, direct buffer và native handle. Cần xác định:

- Thời gian xử lý tối đa.
- Cách timeout hoặc cancel.
- Cách đánh thức I/O hoặc worker native.
- Tài nguyên nào phải đóng khi cancel.
- Native call có thể kết thúc trong trạng thái không an toàn không.

Nếu thư viện không hỗ trợ cancellation, có thể cần cô lập công việc trong process riêng để giới hạn ảnh hưởng của crash hoặc call bị treo. Đây là lựa chọn kiến trúc có chi phí IPC và vận hành, chỉ dùng khi yêu cầu độ tin cậy cần thiết.

### 16.4. Cân nhắc Foreign Function & Memory API

Các JDK hiện đại có Foreign Function & Memory API (FFM) để gọi native function và quản lý vùng nhớ ngoài heap với abstraction như MemorySegment và Arena. API này có thể giúp diễn đạt lifetime và scope rõ hơn cho một số tích hợp mới.

FFM không tự động loại bỏ chi phí native, rủi ro ABI hoặc lỗi thư viện. Cần kiểm tra phiên bản JDK mục tiêu, mức hỗ trợ của thư viện và benchmark thực tế. Với thư viện hiện có dùng JNI, không cần chuyển đổi chỉ để chạy theo công nghệ mới.

## 17. Kiểm thử, quan sát và vận hành

Native integration cần kiểm thử cả hiệu năng lẫn vòng đời.

### 17.1. Kiểm thử vòng đời

Tạo test cho:

- Tạo và đóng context bình thường.
- Lỗi trong lúc khởi tạo một phần.
- Exception trong native operation.
- Timeout hoặc cancellation trong khi native call đang chạy.
- Đóng hai lần.
- Đóng khi operation đang dùng handle.
- Callback đến đồng thời với close.
- Native thread dừng và detach.
- Tạo/xóa nhiều context lặp lại.
- Shutdown application khi còn native resource.

Sau mỗi test, kiểm tra số handle, thread, allocation native và memory usage có quay về mức nền hợp lý không.

### 17.2. Stress và soak test

Stress test tăng concurrency để tìm giới hạn và race. Soak test chạy đủ lâu để phát hiện native memory tăng dần hoặc thread bị giữ.

Trong các test này, ghi:

- Heap used/after GC.
- Direct memory.
- RSS/PSS và cgroup memory.
- Native allocation/in-use bytes nếu có.
- Thread count và native worker count.
- CPU time và latency của native call.
- Số native handle/context đang mở.

Một lần chạy ngắn thành công không đủ chứng minh không có native leak.

### 17.3. Theo dõi theo thư viện

Nếu process dùng nhiều native library, cần gắn metric theo library hoặc component owner. Ví dụ, tách native context count, buffer bytes, worker threads và operation duration theo từng thư viện.

Nếu tất cả native allocation chỉ được ghi chung ở cấp process, khó tìm component gây tăng. Instrument facade Java hoặc API quản lý resource để ghi nhận số lượng và thời gian sống.

## 18. Checklist review JNI và native library

Trước khi đưa tích hợp native vào production, hãy xác nhận:

- Native library, OS, architecture, ABI và phiên bản dependency tương thích.
- Mỗi native allocation có API giải phóng tương ứng.
- Ownership của handle, buffer và context được mô tả rõ.
- Java facade triển khai AutoCloseable cho resource có lifetime xác định.
- close() được bảo vệ khỏi double free và race với operation đang chạy.
- Mọi array element pointer được release đúng mode trên mọi nhánh.
- Critical array section ngắn và không thực hiện I/O/chờ.
- Direct buffer có giới hạn và lifetime rõ.
- Global reference được xóa khi callback/listener kết thúc.
- Local reference trong vòng lặp lớn được giải phóng hoặc gom frame.
- JNIEnv không bị chia sẻ giữa thread.
- Native-created thread được attach/detach đúng cách.
- C++ exception không vượt qua JNI boundary.
- Pending Java exception được kiểm tra.
- Native blocking call có timeout/cancellation hoặc giới hạn vận hành.
- Native worker/context concurrency có giới hạn.
- Heap max không được coi là giới hạn toàn bộ process.
- Có ngân sách riêng cho native allocation, direct buffer và thread stack.
- NMT được dùng đúng phạm vi và không bị coi là công cụ theo dõi mọi malloc.
- RSS/PSS được đối chiếu với cgroup memory.
- Có test leak, stress, soak, shutdown và native crash diagnostics.
- Có metric theo component/library để xác định owner khi memory tăng.

JNI và thư viện native mở rộng khả năng của JVM nhưng cũng mở rộng phạm vi tài nguyên mà ứng dụng phải quản lý. Hãy tính chi phí chuyển biên giới, copy và đồng bộ cùng với CPU; tính native allocation, direct buffer, thread stack và mapping trong memory budget; và gắn mỗi handle với owner có trách nhiệm close. Khi các lifetime và giới hạn này được đo rõ ràng, ứng dụng có thể tận dụng native code mà vẫn kiểm soát được memory footprint, latency và độ ổn định của process.

