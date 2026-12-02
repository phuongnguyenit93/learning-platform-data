# Các trường hợp pinning còn lại liên quan native code và callback

> **Chương:** Virtual thread và `synchronized` — **JAVA_VERSION_JAVA24**. Bài học phân tích các tình huống virtual thread vẫn giữ chặt carrier thread khi đi qua mã native (JNI, Foreign Function & Memory API) rồi có callback trở về Java và thực hiện thao tác chờ. Nội dung giúp phát hiện nút nghẽn khi nâng cấp ứng dụng lên JDK mới, kết hợp cách quan sát bằng Java Flight Recorder (JFR) và giải pháp thiết kế thích hợp. Đây là một mảnh ghép trong lộ trình Java 24 bên cạnh Stream Gatherers, Class-File API, AOT và mật mã hậu lượng tử.

**Phạm vi hiện hành (tháng 11/2026):** Virtual threads đã là tính năng **chuẩn từ Java 21** (JEP 444). **Java 24 (JEP 491)** loại bỏ nguyên nhân pinning phổ biến do dùng Java monitor/`synchronized` trong luồng thuần Java, nhưng **native frame và callback thực hiện blocking operation vẫn có thể pin**. Từ **JDK 26**, thay đổi **JDK-8369238** còn xử lý phần lớn các trường hợp đợi một thread khác khởi tạo class. Vì vậy, không sử dụng nguyên xi hướng dẫn chẩn đoán và thay `synchronized` của JDK 21–23 như thể vẫn đúng với tất cả JDK 24+.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `virtual thread`, `carrier thread`, `mount`, `unmount` và `pinning`.
2. Mô tả chính xác chuỗi `virtual thread → JNI/FFM → native frame → Java callback → blocking` và vì sao pinning còn xảy ra.
3. Phân biệt thao tác **block bên trong native** với **block trong callback Java khi native frame vẫn nằm trên stack**.
4. Biết trường hợp nào `synchronized`, `Object.wait()` đã được cải thiện nhờ JEP 491; phân biệt thêm thay đổi JDK 26 về khởi tạo class.
5. Tạo ví dụ JNI tối giản để quan sát tình huống pinning, đồng thời có một ví dụ Java thuần làm đường cơ sở.
6. Dùng `jdk.VirtualThreadPinned`, `jfr` và `jcmd` để tìm bằng chứng trước khi sửa code.
7. Đề xuất cách giảm pinning bằng việc tách callback nhanh khỏi thao tác chờ, hoặc đưa native work bắt buộc sang một nhóm platform threads có giới hạn.

**Điều kiện thực hành:** JDK 24+ và terminal. Phần quan sát Java thuần chỉ cần JDK; **phần JNI cần thêm trình biên dịch C** cùng header JNI có sẵn trong JDK. Nếu chưa có compiler C, bạn vẫn có thể học sơ đồ, chạy đường cơ sở và phân tích bản ghi JFR từ ứng dụng đang có.

## 2. Hiểu pinning trước khi sửa code

Một virtual thread là `java.lang.Thread` do JVM lên lịch. Khi chạy code, nó được **mount** trên một platform thread, thường gọi là **carrier**. Với nhiều thao tác I/O chờ được JDK hỗ trợ, virtual thread có thể **unmount** để carrier chạy công việc khác trong khi virtual thread vẫn đang chờ.

~~~mermaid
flowchart TD
    A["Virtual thread đang chạy"] --> B["Mount trên carrier"]
    B --> C{"Thao tác phải chờ?"}
    C -->|"Không"| D["Tiếp tục tính toán"]
    C -->|"Có, không bị pin"| E["Unmount; giải phóng carrier"]
    C -->|"Có, đang bị pin"| F["Carrier phải chờ cùng virtual thread"]
    E --> G["Khi sẵn sàng, remount"]
    F --> H["Tăng chiếm dụng platform thread"]
~~~

**Pinning** là trạng thái virtual thread **không thể unmount khỏi carrier tại một điểm mà nó cần block**. Nó không có nghĩa dữ liệu bị lỗi, JVM deadlock chắc chắn xảy ra, hay mọi lệnh `native` đều bị coi là sự cố hiệu năng.

- Một native call rất ngắn, chỉ tính toán rồi trả về, có thể giữ virtual thread mounted thoáng qua nhưng **không gây thời gian chờ đáng kể**.
- Nếu native frame vẫn nằm trên stack khi Java callback thực hiện `Thread.sleep`, `LockSupport.park`, chờ I/O hoặc chờ monitor, virtual thread không thể tự do unmount như khi chạy thuần Java: **carrier bị giữ cùng lượt chờ**.
- Khi nhiều callback chờ lâu cùng lúc, số carrier có thể bị chiếm, làm giảm khả năng lên lịch của các virtual threads khác; nguy cơ *starvation* hoặc độ trễ tăng.
- Virtual threads giúp tăng khả năng phục vụ công việc chờ I/O, **không làm CPU hay native operation chạy nhanh hơn**.

Mục tiêu chẩn đoán là xác định **thời lượng và tần suất carrier bị giữ khi lẽ ra có thể nhả**, chứ không đơn giản đếm số chỗ xuất hiện `native` hoặc `synchronized` trong source.

## 3. So sánh các đời JDK: điều gì đã được giải quyết?

| Tình huống | JDK 21–23 | JDK 24–25 | JDK 26+ |
|---|---|---|---|
| Block khi giữ một Java `synchronized` monitor thông thường | Có thể pin carrier | **Không còn pin chỉ vì giữ monitor**, nhờ JEP 491 | Giữ cải tiến từ JEP 491 |
| Chờ vào monitor bị tranh chấp (thuần Java) | Có thể giữ carrier | JVM hỗ trợ virtual thread unmount trong nhiều trường hợp monitor | Tiếp tục hỗ trợ |
| `Object.wait()` trong code thuần Java | Có các hạn chế pin/đợi carrier ở JDK cũ | Được cải tiến theo JEP 491, không coi là nguồn pin chỉ vì `wait()` | Giữ cải tiến |
| Native/JNI/FFM frame còn trên stack, callback Java **block** | Có thể pin | **Vẫn có thể pin** | **Vẫn có thể pin** |
| Virtual thread chờ thread khác hoàn tất **class initialization** | Có thể pin theo một số đường đi VM | Vẫn là tình huống cần kiểm tra | **Phần lớn các đường đi phổ biến đã có thể unmount** nhờ JDK-8369238, vẫn có ngoại lệ |
| Native operation tự block ở ngoài Java code | Có thể giữ platform thread | Vẫn có thể giữ platform thread | Vẫn phải đo và xem xét cách tích hợp native |

Điểm cần ghi nhớ: **JEP 491 (JDK 24)** xử lý vấn đề monitor; nó **không thay đổi bản chất native stack frame**. Vì vậy, lời khuyên cũ “cứ thay `synchronized` bằng `ReentrantLock` để chữa pinning” không còn là chẩn đoán mặc định trên Java 24+.

**Hai giới hạn của bảng:** Trạng thái class initialization phụ thuộc **bản build JDK và đường đi VM**; một số thao tác native mang tính platform-specific. Không suy ra một event JFR sẽ xuất hiện với mọi lần gọi JNI, hoặc hễ thấy `synchronized` là bug.

## 4. Cơ chế native frame và callback

### 4.1. JNI callback chạy trên chính thread đã gọi native

Một ứng dụng Java có thể gọi xuống thư viện C/C++ bằng JNI:

~~~text
Virtual thread V
  └─ Java method callLibrary()
      └─ JNI native method          [native frame còn active]
          └─ JNI CallStaticVoidMethod / CallVoidMethod
              └─ Java callback      [vẫn cùng virtual thread V]
                  └─ Thread.sleep(300) / BlockingQueue.take()
                      └─ cần block nhưng chưa thể unmount V
                         → giữ carrier
~~~

Native code có thể gọi Java qua JNI, ví dụ `CallVoidMethod`/`CallStaticVoidMethod`. Trong dạng **callback đồng bộ trên chính thread của lời gọi**, native frame **chưa rời stack** trong suốt thời gian Java callback chạy. Đây là lý do phát sinh giới hạn.

Cần phân biệt:

| Chuỗi lời gọi | Có cùng virtual thread không? | Điều cần quan sát |
|---|---|---|
| Java virtual thread → native → trả về Java → sau đó mới `sleep` | Có, nhưng native frame **đã trở về** | `sleep` có thể unmount bình thường; native call trước đó không tự động pin thao tác chờ sau nó. |
| Java virtual thread → native → JNI gọi Java callback đồng bộ → callback `sleep` | **Có, và native frame còn active** | Đây là ví dụ điển hình của **pinning khi block**. |
| Native code tạo OS thread riêng → `AttachCurrentThread` → callback Java | Callback chạy trên thread native được attach, không tự động là virtual thread ban đầu | Không được nhầm thread callback mới với virtual thread đã gọi native. |
| Java virtual thread → FFM downcall → native gọi FFM upcall callback Java → callback block | Có thể cùng virtual thread trên chuỗi call/upcall | Phải kiểm tra stack native và điểm chờ tương tự JNI. |

Một lệnh native tính toán ngắn mà **không block** vẫn cần thực thi trên một OS thread. Nó không khiến hệ thống nhất thiết bị nghẽn vì virtual threads không được thiết kế để tối ưu công việc thuần CPU.

### 4.2. Foreign Function & Memory API cũng cần lưu ý

Foreign Function & Memory API (FFM) đã **chuẩn hóa từ JDK 22 (JEP 454)**. API `Linker` cung cấp downcall đến hàm native và upcall từ native trở về mã Java. Về bản chất, một **native/foreign frame** trên đường thực thi cũng có thể cản unmount.

Ví dụ minh họa đường đi, **không phải code FFM hoàn chỉnh**:

~~~text
Java (virtual thread)
  → Linker downcall tới thư viện bên ngoài
    → hàm C nhận callback pointer
      → Linker upcall stub gọi Java callback
        → callback chờ Future.get() hoặc Thread.sleep()
          → có thể giữ carrier
~~~

FFM và JNI khác cơ chế khai báo/binding, nhưng ở đây cùng gặp giới hạn **không thể chuyển một call stack có native frames sang carrier khác khi block**. Với FFM, bạn cũng phải quản lý đúng lifetime của `Arena`/upcall stub và cấp quyền truy cập native theo phiên bản JDK; không phải mọi ví dụ JNI đều có thể chuyển máy móc sang FFM.

### 4.3. Native block trực tiếp: một điểm khó quan sát bằng JFR

Nếu hàm native tự gọi API hệ điều hành và **chờ hoàn toàn bên trong C**, carrier vẫn bị chiếm cho đến khi native call kết thúc. Tuy nhiên, **không phải mọi thời gian chờ trong native đều sinh `jdk.VirtualThreadPinned`**: event gắn với một số đường đi **Java/VM blocking khi đã pin**, còn OS thread chờ hoàn toàn trong native có thể cần công cụ profiling/native tracing khác để quan sát.

Vì vậy:

- **Có event pinned** là bằng chứng hữu ích rằng carrier không được nhả trong khoảng thời gian ghi nhận.
- **Không thấy event** không đủ chứng minh đường đi native không tiêu thụ carrier.
- Khi nghi vấn native I/O chậm, xem cả thời lượng native call, thread dump, CPU sample/native profiler, tải thực tế và số carrier bị chiếm.

## 5. Thực hành Java thuần: `synchronized` không còn là thủ phạm mặc định

Tạo tệp **`MonitorBaseline.java`**:

~~~java
public class MonitorBaseline {
    private static final Object LOCK = new Object();

    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofVirtual().name("monitor-baseline").start(() -> {
            synchronized (LOCK) {
                try {
                    Thread.sleep(250);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        worker.join();
        System.out.println("Hoàn thành baseline");
    }
}
~~~

Chạy với JDK 24 trở lên:

~~~shell
javac MonitorBaseline.java
java MonitorBaseline
~~~

Đầu ra:

~~~text
Hoàn thành baseline
~~~

Chương trình vẫn có `synchronized` và `Thread.sleep`. Trên Java 24+, **riêng sự kết hợp này trong Java code thuần không còn là nguyên nhân pinning cố hữu** như trên JDK 21–23. Thử nghiệm **không chứng minh mọi trường hợp đồng bộ là tối ưu**: monitor vẫn bảo đảm mutual exclusion và có thể làm các nhiệm vụ nối đuôi nhau nếu critical section giữ lâu. Tránh giữ lock trong lúc gọi network/database khi điều đó không cần thiết về mặt nghiệp vụ.

> **Quan trọng:** Nếu cùng khối `synchronized` này được gọi từ **callback bên trong một JNI/FFM native frame còn active**, native frame vẫn có thể khiến virtual thread bị pin. Bỏ `synchronized` ở callback **chưa chắc giải quyết pinning** nếu điểm chờ còn nằm dưới native frame.

## 6. Thực hành JNI: native gọi ngược Java và Java callback block

Ví dụ hai tệp nguồn sau tạo đường đi **Java virtual → JNI native → Java callback → sleep**. Bạn sẽ tự biên dịch thư viện native, sau đó ghi JFR. Đây là phần thực hành tùy chọn khi có compiler C; không cần kết nối mạng, quyền quản trị hoặc thư viện bên thứ ba.

### 6.1. Viết `NativeCallbackPinning.java`

~~~java
public final class NativeCallbackPinning {
    static {
        System.loadLibrary("pin_demo");
    }

    private static native void invokeCallbackFromNative();

    // JNI sẽ gọi callback này ngay trên chính virtual thread đang gọi native.
    private static void onCallback() {
        System.out.println("Trong callback, virtual = "
                + Thread.currentThread().isVirtual());

        try {
            Thread.sleep(300);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofVirtual()
                .name("jni-callback-virtual")
                .start(NativeCallbackPinning::invokeCallbackFromNative);

        worker.join();
        System.out.println("Hoàn thành");
    }
}
~~~

Đây là code Java **chuẩn từ Java 21+**, không cần preview. Native method `invokeCallbackFromNative` có chữ ký `()V` (không tham số, trả `void`). Callback `onCallback` là một static method `private`; JNI vẫn có thể tìm method này theo tên/chữ ký từ class hiện tại.

### 6.2. Viết `native_pin_demo.c`

~~~c
#include <jni.h>

JNIEXPORT void JNICALL
Java_NativeCallbackPinning_invokeCallbackFromNative(
        JNIEnv *env, jclass clazz) {

    jmethodID callback = (*env)->GetStaticMethodID(
            env, clazz, "onCallback", "()V");

    if (callback == NULL) {
        return;  // JVM đã thiết lập exception đang chờ, nếu tra cứu lỗi.
    }

    // Gọi lại Java đồng bộ; native frame vẫn còn trên stack khi callback block.
    (*env)->CallStaticVoidMethod(env, clazz, callback);
}
~~~

C không tự gọi `sleep`; nó chỉ gọi lại Java qua JNI. **`Thread.sleep(300)` xảy ra trong Java callback nhưng dưới native frame**, khác với `MonitorBaseline`.

Nếu callback ném exception, JNI để exception Java pending; code production cần thiết kế chính sách xử lý/propagation và resource cleanup đúng với JNI spec. Ví dụ tối giản không giữ native references dài hạn và không cấp phát native heap.

### 6.3. Biên dịch trên Linux (có GCC/Clang)

Đảm bảo biến môi trường `JAVA_HOME` trỏ tới **JDK đang dùng**, và đã cài C compiler. Các lệnh chạy trong thư mục chứa hai tệp:

~~~bash
javac -h . NativeCallbackPinning.java

cc -fPIC -shared \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -o libpin_demo.so native_pin_demo.c
~~~

`javac -h .` tạo JNI header với tên/hàm chính xác. Ví dụ C trên dùng đúng tên hàm `Java_NativeCallbackPinning_invokeCallbackFromNative`; hãy đối chiếu header được sinh nếu đổi package, tên class hoặc chữ ký native method.

Trên **macOS**, dùng thư mục include `darwin` và đặt tên thư viện thành `libpin_demo.dylib`:

~~~bash
javac -h . NativeCallbackPinning.java
cc -dynamiclib -fPIC \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/darwin" \
  -o libpin_demo.dylib native_pin_demo.c
~~~

Trên **Windows**, cần C compiler tương thích và các header JNI trong `%JAVA_HOME%\include` và `%JAVA_HOME%\include\win32`; thư viện tương ứng là `pin_demo.dll`. Tên/cách gọi compiler phụ thuộc bộ công cụ cài trên máy. Trong cả ba trường hợp, `System.loadLibrary("pin_demo")` yêu cầu tên logic `pin_demo` chứ không viết kèm đuôi `.so`/`.dylib`/`.dll`.

### 6.4. Chạy và ghi JFR

Ví dụ trên Linux/macOS/Windows khi thư viện nằm ở thư mục hiện tại:

~~~shell
java -Djava.library.path=. NativeCallbackPinning
~~~

Đầu ra thường thấy:

~~~text
Trong callback, virtual = true
Hoàn thành
~~~

Để ghi JFR vào tệp `pinning.jfr`:

~~~shell
java -Djava.library.path=. \
     -XX:StartFlightRecording=filename=pinning.jfr,dumponexit=true \
     NativeCallbackPinning
~~~

> **Nếu dùng PowerShell/Command Prompt:** Hãy đặt các tùy chọn của lệnh `java` trên **cùng một dòng**, không dùng dấu `\` xuống dòng của Bash.

Sau khi chương trình kết thúc, đọc tệp JFR:

~~~shell
jfr summary pinning.jfr
jfr print --events jdk.VirtualThreadPinned pinning.jfr
~~~

Trong môi trường JDK hỗ trợ và cấu hình ghi event phù hợp, việc `Thread.sleep(300)` dưới JNI frame là một **đường đi có thể tạo event pinning**. Event `jdk.VirtualThreadPinned` thường bật mặc định với ngưỡng thời gian **20 ms**. Kết quả chính xác phụ thuộc phiên bản/build JDK, thời lượng, JFR settings và đường đi JVM; **không giả lập một bản ghi JFR cố định** để khẳng định đã tái hiện nếu bạn chưa thực sự quan sát thấy nó.

Nếu JFR phát event, hãy tìm:

| Trường/dữ liệu | Cách đọc |
|---|---|
| `duration` | Virtual thread bị block khi pin trong bao lâu, không phải thời lượng toàn bộ native call. |
| `eventThread` | Virtual thread phát sinh sự kiện. |
| `stackTrace` | Khung Java nơi block; thường gồm callback và `Thread.sleep`/park. |
| `blockingOperation` (JDK có trường này) | Phép chờ ở tầng Java/VM, ví dụ `LockSupport.park`. |
| `pinnedReason` (JDK có trường này) | Ví dụ `Native or VM frame on stack`. |
| `carrierThread` (JDK có trường này) | Platform thread bị giữ khi virtual thread không unmount được. |

Dùng `jfr print --events jdk.VirtualThreadPinned` để truy sự kiện; nếu không xuất hiện, hãy kiểm tra `jfr summary`, thời lượng, cấu hình event/threshold và kết quả thực tế trên JDK đang dùng trước khi kết luận.

## 7. Callback có thể block ở những đâu?

`Thread.sleep` chỉ là ví dụ dễ tái hiện. Trong ứng dụng tích hợp thư viện native, callback còn có thể chờ:

| Callback Java thực hiện | Loại chờ | Rủi ro nếu native frame còn active |
|---|---|---|
| `Thread.sleep(...)` | Chờ có hẹn giờ | Carrier có thể bị giữ trong suốt thời gian ngủ. |
| `BlockingQueue.take()` | Đợi có phần tử | Có thể giữ carrier lâu khi queue rỗng. |
| `Future.get()` / `CompletableFuture.join()` | Đợi kết quả bất đồng bộ | Dễ kéo dài nếu task đích chưa hoàn thành hoặc phụ thuộc tài nguyên khan hiếm. |
| `LockSupport.park(...)` | Park thread | Không unmount nếu còn native frame cản continuation. |
| `Object.wait(...)` / chờ monitor | Chờ signal hoặc sở hữu monitor | JEP 491 xử lý Java monitor thuần; **native frame còn active** vẫn là nguyên nhân pinning độc lập. |
| Thực hiện network/database I/O blocking trong callback | Đợi hệ thống ngoài | Nếu đường đi cần park virtual thread mà có native frame, carrier có thể bị chiếm. |

Không phải mọi callback đều nguy hiểm. Callback **chạy nhanh, không chờ, không giữ lock quá lâu** thường không đáng lo. Cần tìm chỗ block dài **và thường xuyên** dưới native frame, đặc biệt khi nhiều virtual threads cùng đi qua một wrapper native.

### Các kiểu callback dễ nhầm

- **JNI đồng bộ:** Native trực tiếp gọi Java method trên chính thread gọi vào; đây là tình huống bài tập.
- **FFM upcall đồng bộ:** Foreign function gọi Java `MethodHandle` qua upcall stub; nếu được gọi trên cùng virtual thread có native frame, nguy cơ tương tự.
- **Callback trên OS thread riêng:** Thư viện native tự tạo thread và attach JVM rồi gọi Java. Callback chạy trong thread đó, **không tự động là virtual thread**, nên không được quy hết mọi chậm trễ cho virtual-thread pinning.
- **Event loop nội bộ của thư viện:** Callback được gọi trên thread riêng do thư viện/framework điều phối; phải biết đúng threading model trước khi thay thiết kế.

Lệnh `Thread.currentThread().isVirtual()` trong callback là một bước kiểm tra thực tế, nhưng **chỉ cho biết loại thread**, không chứng minh có hay không native frame pin. Kết hợp với JFR, stack traces và tài liệu của thư viện.

## 8. Giảm pinning bằng thiết kế callback nhanh

Mục tiêu là **rời native frame càng sớm càng hợp lý**, sau đó thực hiện phần Java có thể block trong một virtual thread độc lập hoặc trong hệ thống xử lý sự kiện đã có.

Giả sử native callback báo một sự kiện và **không yêu cầu câu trả lời đồng bộ**. Thay vì:

~~~java
// Tránh làm việc chờ lâu trong callback đồng bộ từ JNI/FFM:
static void onEvent(String payload) throws InterruptedException {
    Thread.sleep(300);
    process(payload);
}
~~~

Có thể tách tiếp nhận và xử lý:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.atomic.LongAdder;

public class CallbackHandoff {
    private static final BlockingQueue<String> EVENTS =
            new ArrayBlockingQueue<>(1024);
    private static final LongAdder DROPPED = new LongAdder();

    // Native callback gọi method này: nhanh, không dùng put()/take().
    public static void onEventFromNative(String payload) {
        if (!EVENTS.offer(payload)) {
            DROPPED.increment(); // Ví dụ chính sách: ghi nhận sự kiện bị từ chối.
        }
    }

    // Chạy ở virtual thread riêng, ngoài stack JNI của callback.
    public static void consumeForever() throws InterruptedException {
        while (!Thread.currentThread().isInterrupted()) {
            String event = EVENTS.take();
            process(event);
        }
    }

    private static void process(String payload) {
        System.out.println("Đã xử lý: " + payload);
    }
}
~~~

Ví dụ này là **một phần kiến trúc**, không tự sinh và khởi chạy consumer. Trong ứng dụng thực, cần khởi tạo consumer có quản lý lifecycle, shutdown/interrupt, chính sách backpressure, retry và lưu bền nếu không cho phép mất sự kiện.

**Không đổi `offer` thành `put` một cách vô ý** trong callback: `put` có thể chờ khi queue đầy, đưa đúng thao tác blocking quay lại bên dưới native frame. Nếu dữ liệu bắt buộc không mất, bạn cần giao thức xác nhận và bộ đệm/luồng native hỗ trợ, hoặc thiết kế xử lý đồng bộ với giới hạn song song rõ ràng.

Nếu JNI/FFM callback **bắt buộc trả về kết quả ngay** cho native caller, bạn **không thể** tự ý biến nó thành asynchronous rồi trả về trước. Khi đó phải cân nhắc thay đổi giao thức, giảm độ dài callback hoặc chuyển toàn bộ native interaction sang nhóm thread riêng.

## 9. Trường hợp không thể bỏ native call đồng bộ

Với thư viện legacy hoặc thiết bị buộc gọi native lâu, lựa chọn thực tế là **cách ly native work** khỏi carrier pool bằng một nhóm **platform threads có giới hạn**, để virtual thread phía trên chờ `Future.get()`.

Sơ đồ:

~~~mermaid
flowchart LR
    A["Virtual thread xử lý request"] -->|"submit"| B["Hàng đợi có giới hạn"]
    B --> C["Nhóm platform threads"]
    C --> D["Gọi native/JNI/FFM"]
    D --> E["Trả kết quả"]
    E --> A
    A -. "Future.get() chờ:<br/>virtual thread thường unmount" .-> C
~~~

Ví dụ phần thân của một dịch vụ đã có `ExecutorService nativeWorkers`:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;

public class NativeIsolation {
    // Khởi tạo có giới hạn số worker; đóng executor khi ứng dụng kết thúc.
    private static final ExecutorService NATIVE_WORKERS =
            Executors.newFixedThreadPool(4);

    static int performFromVirtualThread() throws Exception {
        Future<Integer> task = NATIVE_WORKERS.submit(
                NativeIsolation::nativeDependentWork);
        return task.get();
    }

    private static int nativeDependentWork() {
        // Thay bằng JNI/FFM blocking call thực sự của ứng dụng.
        return 42;
    }

    public static void main(String[] args) throws Exception {
        try {
            Thread worker = Thread.ofVirtual().start(() -> {
                try {
                    System.out.println(performFromVirtualThread());
                } catch (Exception e) {
                    throw new RuntimeException(e);
                }
            });
            worker.join();
        } finally {
            NATIVE_WORKERS.shutdown();
        }
    }
}
~~~

Đoạn này chạy thuần Java để minh họa **luồng điều phối**; `nativeDependentWork()` là stub, chưa chứa native work. Khi thay bằng lời gọi native thật, các thread đang làm native call là **platform threads**, giúp giới hạn số lời gọi native đồng thời và tránh giữ các carrier của virtual thread scheduler trên những lời gọi đó.

Những đánh đổi:

- Chúng ta vẫn **tiêu thụ OS threads** ở nhóm platform; mục đích là **đặt giới hạn** và **cô lập tài nguyên**.
- `Executors.newFixedThreadPool(4)` có **queue mặc định không giới hạn**, không nên dùng nguyên trạng khi lượng request có thể tăng vô hạn. Ứng dụng thực nên dùng `ThreadPoolExecutor` với **queue có giới hạn**, timeout/rejection policy và giám sát backlog.
- `Future.get()` có thể unmount virtual thread đang chờ trên JDK hiện đại, nhưng không tự khắc phục native code vốn block/dừng lâu hoặc không phản hồi interruption.
- Cần thiết kế rõ timeout, hủy tác vụ, shutdown và cách propagate exception; `Future.cancel(true)` **không bảo đảm** một native call không hỗ trợ interrupt sẽ dừng ngay.
- Nếu mọi request đều chờ một native API tuần tự, throughput vẫn bị giới hạn bởi tài nguyên native đó.

Chỉ chọn cách này **sau khi đo được** native boundary thực sự gây tiêu hao carrier và có nhu cầu cách ly. Không áp dụng bừa cho mọi JNI call nhỏ, vì chuyển thread/queue cũng có chi phí và có thể ảnh hưởng thứ tự sự kiện.

## 10. Chẩn đoán bằng JFR, thread dump và đo tải

### 10.1. Ghi JFR khi khởi động ứng dụng

Đây là lệnh thường dùng để ghi bản chạy của ứng dụng Java:

~~~shell
java -XX:StartFlightRecording=filename=app.jfr,dumponexit=true \
     -jar your-app.jar
~~~

Đặt chung một dòng trên Windows. Bản ghi kết thúc khi JVM thoát, sau đó đọc:

~~~shell
jfr summary app.jfr
jfr print --events jdk.VirtualThreadPinned app.jfr
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed app.jfr
~~~

Theo hướng dẫn Oracle, `jdk.VirtualThreadPinned` được bật mặc định với ngưỡng **20 ms** trong cấu hình phổ biến. Nếu muốn phát hiện nhiều sự kiện ngắn hơn hoặc phiên bản JDK/cấu hình JFR có khác biệt, xem cấu hình event trong **JDK Mission Control/JFR settings** thay vì giả định ngưỡng có giá trị cố định cho mọi lần ghi.

Với chương trình server đang chạy và có PID, có thể bắt đầu ghi JFR:

~~~shell
jcmd <PID> JFR.start name=pin-check settings=profile duration=60s filename=pin-check.jfr
~~~

Sau khi bản ghi đã hoàn tất, xem nội dung:

~~~shell
jfr print --events jdk.VirtualThreadPinned pin-check.jfr
~~~

Dùng `jcmd <PID> JFR.check` để xem tình trạng recording nếu cần.

### 10.2. Thread dump để kiểm tra loại thread và call stack

~~~shell
jcmd <PID> Thread.dump_to_file -format=text threads.txt
jcmd <PID> Thread.dump_to_file -format=json threads.json
~~~

Các bản dump này hỗ trợ quan sát platform/virtual threads trong hệ thống, nhưng **không thay thế** event JFR mang thời lượng pin. Việc có frame native hay callback trong dump là một manh mối; hãy đối chiếu với số liệu JFR, native trace hoặc các request đang kẹt.

Trên một số JDK mới hơn còn có các lệnh chẩn đoán scheduler như `Thread.vthread_scheduler`, nhưng **phải kiểm tra lệnh hiện diện bằng `jcmd <PID> help`** theo chính phiên bản JDK đang chạy; đừng mặc định mọi lệnh của JDK 26 có trên JDK 24.

### 10.3. Đọc bằng chứng rồi quyết định ưu tiên

| Dấu hiệu | Cách kiểm tra | Hành động hợp lý |
|---|---|---|
| Nhiều `jdk.VirtualThreadPinned` kéo dài, stack ở JNI callback | JFR event và call stack | Rút ngắn callback hoặc tránh block dưới native frame. |
| Tải chậm, không có pinned event, native call vẫn chiếm nhiều OS threads | Native profiler, thread dump, thời gian call | Đo thời gian native trực tiếp, cân nhắc bounded platform worker pool. |
| `synchronized` giữ lock lâu nhưng không có native frame | Monitor profiling, lock contention/độ trễ | Giảm critical section/loại I/O khỏi lock **vì contention**, không tự quy thành pinning Java 24. |
| Pinned event liên quan class initialization | JFR, stack trace, build JDK cụ thể | Kiểm tra phiên bản; JDK 26+ đã giảm phần lớn trường hợp đợi initializer của thread khác, nhưng vẫn có ngoại lệ. |
| Callback diễn ra trên thread do thư viện native tạo | `Thread.currentThread().isVirtual()`, tên thread, native docs | Kiểm tra threading model thật trước khi đổi cách xử lý. |
| Hàng đợi native worker tăng liên tục | Queue length, reject count, p95/p99 wait time | Đặt backpressure và giới hạn tốc độ yêu cầu, điều chỉnh pool theo khả năng native. |

Một quy trình kiểm tra đáng tin cậy là **đo tải thật** → **bắt JFR/thread dump** → **xác định call stack và version** → **sửa ranh giới blocking** → **đo lại throughput/latency, carrier utilization và lỗi**. Sự kiện hiếm kéo dài vài chục mili giây thường có mức độ ưu tiên khác với hàng nghìn callback pin carrier trong nhiều giây.

## 11. Lưu ý đặc biệt về class initialization và các hướng dẫn cũ

Các tài liệu virtual threads viết cho JDK 21–23 thường có ví dụ:

~~~java
synchronized (lock) {
    blockingOperation();
}
~~~

Sau đó khuyên thay bằng `ReentrantLock` để tránh pin. **Trên Java 24+**, JEP 491 đã thay đổi cách JVM xử lý monitor; không nên áp dụng quy tắc trên như một bắt buộc chung. Nếu `blockingOperation()` đi qua native frame và có callback đồng bộ, **đổi lock trong Java không giải quyết được native frame**.

Một nhánh khác cần phân biệt là **class initialization**:

- Trên JDK 24–25, virtual thread đợi một class đang được thread khác khởi tạo có thể bị giữ carrier theo một số đường đi nội bộ của VM.
- **JDK 26 (JDK-8369238)** cải tiến các đường khởi tạo phổ biến: virtual thread **thường có thể unmount** khi phải đợi một thread khác hoàn tất khởi tạo class.
- Đây **không phải** lời cam kết “mọi class initializer hoàn toàn không pin” trên mọi đường đi. Code chủ động làm việc chờ lâu bên trong `static { ... }` vẫn cần kiểm tra tùy môi trường; các đường đi qua native method/VM đặc biệt vẫn có thể khác nhau.

Để giảm nguy cơ không liên quan tới pinning thuần:

- Hạn chế network I/O, chờ lock hoặc chờ tương hỗ từ thread khác trong `static initializer`.
- Đừng để việc khởi tạo class phụ thuộc vòng tròn giữa các tác vụ đang đợi nhau.
- Nếu nghi ngờ lỗi chờ class initialization, kiểm tra build và các release notes JDK 26+ trước khi sao chép workaround dành cho JDK 24.

**Mục tiêu chính của bài vẫn là native code và callback** — giới hạn này vẫn được Oracle ghi rõ trong tài liệu virtual threads của JDK hiện hành.

## 12. Bài tập và câu hỏi tự đánh giá

1. **Giải thích sơ đồ:** Vẽ luồng `virtual thread → JNI → Java callback → BlockingQueue.take()`. Xác định thời điểm native frame tồn tại và carrier không thể unmount.
2. **Phân biệt cùng/khác thread:** So sánh JNI `CallVoidMethod` đồng bộ và native code tạo OS thread rồi attach JVM để gọi callback. Trường hợp nào callback chạy trên virtual thread ban đầu?
3. **Đường cơ sở:** Chạy `MonitorBaseline.java` trên JDK 24+ và giải thích vì sao `synchronized` đơn thuần không còn là lý do pinning như JDK 21–23.
4. **JNI thực hành:** Nếu có C compiler, biên dịch `NativeCallbackPinning.java` và `native_pin_demo.c`, sau đó ghi `pinning.jfr`. Cho biết bạn **thực sự quan sát thấy** event hay chưa; nếu không, kiểm tra các nguyên nhân khả dĩ.
5. **Phát hiện điểm chờ:** Thay `Thread.sleep(300)` trong callback bằng chờ `BlockingQueue.take()` có cách giải phóng an toàn; quan sát thời lượng pin. Đừng để demo treo vô hạn.
6. **Thiết kế tách ranh giới:** Đề xuất queue có giới hạn cho callback chỉ gửi sự kiện một chiều. Trình bày chính sách khi queue đầy và vì sao `queue.put(...)` có thể tái tạo pinning.
7. **Native worker pool:** Giải thích vì sao `Future.get()` trên virtual thread có thể chờ mà không giữ carrier, trong khi platform worker vẫn bận ở native call. Nêu cách giới hạn backlog.
8. **Kiểm tra phiên bản:** Nêu thay đổi của JEP 491 (JDK 24) và JDK-8369238 (JDK 26) mà tài liệu cũ chưa phản ánh.
9. **Phân biệt giám sát:** Vì sao không xuất hiện `jdk.VirtualThreadPinned` **không đủ** để khẳng định một native function không chiếm OS thread?
10. **Đánh giá tác động:** Với 200 callbacks mỗi giây, mỗi callback chờ 300 ms dưới native frame, ước lượng trung bình số carrier có thể bị chiếm nếu không có giới hạn đồng thời; giải thích vì sao cần đo tải thực tế và tính burst.

**Tiêu chí hoàn thành:** Bạn phân biệt được **pinning do native frame còn active** với vấn đề `synchronized` đã được JEP 491 cải thiện; có thể đọc các chỉ báo JFR, mô tả callback đồng bộ và đưa ra một phương án sửa có giới hạn về tài nguyên, timeout/backpressure và kiểm thử lại.

## 13. Tài liệu tham khảo

1. OpenJDK, [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — cải tiến monitor/`Object.wait()` trong JDK 24 và cơ chế quan sát pinning.
2. Oracle, [Virtual Threads — Java 24](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html) — carrier, mount/unmount, pinning còn lại ở native/foreign function và sự kiện JFR.
3. Oracle, [Virtual Threads — Java 27](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — hướng dẫn cập nhật về native pinning và `jdk.VirtualThreadPinned`.
4. Oracle, [JDK 26 Release Notes — JDK-8369238](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — virtual threads thường unmount khi đợi thread khác khởi tạo class.
5. Oracle, [Java Native Interface Specification — Design Overview](https://docs.oracle.com/en/java/javase/24/docs/specs/jni/design.html) — mô hình JNI, native method, `JNIEnv` và callback.
6. Oracle, [Java Native Interface Specification — Functions](https://docs.oracle.com/en/java/javase/24/docs/specs/jni/functions.html) — `GetStaticMethodID`, `CallStaticVoidMethod`, `AttachCurrentThread`.
7. Oracle, [Linker — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/Linker.html) — FFM downcall/upcall và tương tác native.
8. Oracle, [jfr Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html) — đọc, tóm tắt và in các event của bản ghi JFR.

> **Quy tắc vận hành:** Sử dụng JDK còn được cập nhật bảo mật phù hợp môi trường triển khai, kiểm thử mọi thư viện JNI/FFM theo bản build/OS đích và dựa trên kết quả đo. **Pinning không tự chứng minh code sai**; nó đáng xử lý khi **thường xuyên, kéo dài và ảnh hưởng đáng kể tới khả năng mở rộng**.
