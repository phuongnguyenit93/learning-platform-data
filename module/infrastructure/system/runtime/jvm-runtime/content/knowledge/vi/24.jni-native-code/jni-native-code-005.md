# Chuyển luồng giữa trạng thái Java, VM và native

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt ba trạng thái thực thi nội bộ thường gặp của HotSpot: Java, VM và native.
- Giải thích vì sao chuyển từ Java sang native không đồng nghĩa tạo một Java thread hoặc OS thread mới.
- Mô tả đường đi của một native method từ Java caller qua JNI wrapper, native function và quay lại Java.
- Phân biệt `JavaVM*` với `JNIEnv*` và hiểu vì sao `JNIEnv*` chỉ được dùng trên thread đã nhận nó.
- Giải thích cách một JNI call có thể đi từ native vào VM, và cách native callback quay lại Java.
- Hiểu vai trò của safepoint polling, native transition và handshake khi thread quay lại Java execution.
- Nhận diện các rủi ro liên quan JNI references, pending exception, monitor, critical region và native thread attach/detach.
- Dùng thread dump, mixed stack, safepoint log và JFR để điều tra vấn đề tại ranh giới Java/native.

## 1. Một thread Java có thể chạy qua nhiều môi trường thực thi

Một ứng dụng Java thường thực thi bytecode bằng interpreter hoặc mã máy do JIT compiler tạo ra. Khi cần gọi một thư viện hệ điều hành hoặc thư viện C/C++, Java có thể gọi native method thông qua Java Native Interface (JNI).

Ví dụ:

```java
public final class NativeChecksum {
    static {
        System.loadLibrary("checksum");
    }

    public static native int calculate(byte[] input);
}
```

Method `calculate()` được khai báo trong Java nhưng phần triển khai nằm trong thư viện native. Khi Java code gọi method này, thông thường chính thread đang chạy Java caller sẽ chuyển sang thực thi native function. JVM không tự tạo thêm một Java thread chỉ vì lời gọi đi qua JNI.

Trong HotSpot, cùng một Java thread có thể luân phiên ở những trạng thái thực thi nội bộ như:

- **Java state:** đang thực thi Java code bằng interpreter hoặc JIT code.
- **VM state:** đang thực thi mã runtime của JVM, ví dụ xử lý một VM operation hoặc một JNI service cần runtime.
- **Native state:** đang thực thi mã native bên ngoài JVM, chẳng hạn C/C++ library hoặc native system call.

Đây là trạng thái nội bộ của HotSpot, không phải ba giá trị của `java.lang.Thread.State`. Java API vẫn chỉ công bố `NEW`, `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING` và `TERMINATED`.

## 2. Ba trạng thái thực thi nội bộ của HotSpot

### 2.1. Java state

Khi một Java thread đang chạy bytecode bằng interpreter hoặc JIT code, HotSpot xem thread đang ở trạng thái thực thi Java, thường được gọi nội bộ là `_thread_in_Java`.

Trong trạng thái này, thread có thể:

- Thực thi lệnh Java thông thường.
- Đọc/ghi field, gọi method và cấp phát object.
- Đi qua các điểm kiểm tra safepoint được runtime/compiler thiết lập.
- Chuyển vào VM runtime khi gặp một đường thực thi cần dịch vụ của JVM.
- Chuyển sang native khi gọi native method.

Thread vẫn có thể bị OS preempt và chờ CPU. Java state của HotSpot không có nghĩa thread luôn đang chạy vật lý trên CPU.

### 2.2. VM state

Khi Java thread đi vào mã runtime của JVM, HotSpot có thể đánh dấu nó là `_thread_in_vm`. Thread vẫn là cùng một Java thread và thường vẫn dùng cùng OS thread; nó chỉ đang thực thi phần mã do JVM quản lý.

Ví dụ công việc có thể đi qua VM runtime:

- Xử lý slow path khi cấp phát object.
- Resolve class, method hoặc field khi cần runtime support.
- Thực hiện một số thao tác monitor/locking hoặc exception handling.
- Gọi các JNI function cần truy cập dịch vụ hoặc cấu trúc nội bộ JVM.
- Thực hiện transition và callback qua JNI.

Không phải mọi bytecode hoặc mọi JNI function đều tạo một lần chuyển state tường minh giống nhau. HotSpot có fast path, intrinsic và các wrapper khác nhau. Tên trạng thái ở đây giúp hiểu mô hình phối hợp, không phải một bản đồ instruction cố định.

### 2.3. Native state

Khi Java thread đã chuyển quyền thực thi sang native function, HotSpot thường ghi nhận trạng thái `_thread_in_native`.

Native code có thể:

- Tính toán CPU-bound trong C/C++.
- Gọi API OS hoặc thư viện bên thứ ba.
- Chờ socket, file, mutex hoặc tài nguyên native.
- Gọi JNI function để truy cập object hoặc gọi callback Java.

Native state không đồng nghĩa OS thread đang ngủ. Native code có thể đang chạy trên CPU hoặc bị OS scheduler preempt; nếu gọi system call blocking, OS thread có thể chờ kernel trong khi Java API vẫn quan sát Java thread là `RUNNABLE`.

### 2.4. So sánh ba trạng thái

| Trạng thái HotSpot | Mã thực thi chủ yếu | Ví dụ | Java `Thread.State` có thể quan sát |
|---|---|---|---|
| `_thread_in_Java` | Bytecode interpreter/JIT code | Chạy business method | Thường `RUNNABLE` |
| `_thread_in_vm` | JVM runtime/VM entry code | JNI service, runtime slow path | Thường `RUNNABLE`, tùy điểm chờ |
| `_thread_in_native` | C/C++ hoặc native library | JNI method, native I/O | Thường `RUNNABLE`, kể cả khi native code đang chờ OS |

Các tên `_thread_in_*` là chi tiết HotSpot, có thể thay đổi giữa các phiên bản hoặc implementation. Không nên dùng chúng như API để ứng dụng tự điều khiển thread.

## 3. Một thread chuyển trạng thái như thế nào?

```mermaid
flowchart TD
    A[Java execution] -->|Goi native method| B[Java-to-native transition]
    B --> C[Native execution]
    C -->|Goi JNI service| D[Native-to-VM transition]
    D --> E[VM runtime]
    E -->|JNI callback| F[Java execution callback]
    F -->|Callback ket thuc| E
    E -->|Tra ve native| C
    C -->|Native method return| G[Native-to-Java transition]
    G --> H[Java execution tiep tuc]
    E -->|VM operation ket thuc| A
```

Đây là luồng khái niệm. Một lời gọi thực tế có thể đi qua nhiều wrapper, transition stub và fast path. Callback Java cũng có thể gọi lại native hoặc đi vào VM runtime nhiều lần.

Điểm cốt lõi: **Java, VM và native là các trạng thái thực thi của cùng thread**. Số lượng Java thread không tự tăng khi thread gọi JNI.

## 4. Đường đi Java-to-native

### 4.1. Khai báo native method

Trong Java, native method được khai báo bằng từ khóa `native` và không có method body:

```java
public final class NativeChecksum {
    public static native int calculate(byte[] input);
}
```

Khi thư viện được nạp, JVM cần tìm native implementation tương ứng. Việc liên kết có thể dùng tên JNI theo quy ước hoặc đăng ký tường minh bằng `RegisterNatives()`.

### 4.2. Native function nhận `JNIEnv*`

Một native implementation theo tên JNI có thể có dạng:

```c
#include <jni.h>

JNIEXPORT jint JNICALL
Java_com_example_NativeChecksum_calculate(
        JNIEnv *env,
        jclass clazz,
        jbyteArray input) {
    jsize length = (*env)->GetArrayLength(env, input);
    return (jint) length;
}
```

Với static native method, tham số thứ hai là `jclass`; với instance native method, tham số thứ hai là `jobject` đại diện cho `this`. Tên symbol trong ví dụ phụ thuộc package/class/method và quy tắc JNI name mangling; overload có thể cần phần signature bổ sung. Dùng `RegisterNatives()` là một lựa chọn để đăng ký mapping rõ ràng hơn.

### 4.3. Transition khi gọi native method

Ở mức khái niệm, runtime thực hiện:

1. Java caller gọi native method.
2. JVM đi qua native method wrapper/entry stub.
3. Runtime thiết lập môi trường JNI cho thread và chuyển state sang native theo giao thức HotSpot.
4. Native function chạy trên thread hiện tại.
5. Native function trả về hoặc phát sinh exception theo JNI contract.
6. Wrapper thực hiện native-to-Java transition, kiểm tra các điều kiện runtime cần xử lý rồi trả kết quả cho Java caller.

JVM cần lưu đủ thông tin để quản lý stack/frame và tham chiếu Java trong suốt transition. Các chi tiết ABI, wrapper và stub phụ thuộc JDK, CPU architecture và cách method được liên kết.

### 4.4. Native method không tự động tạo OS thread

Nếu thread `http-worker-1` gọi một native method, native code chạy trên OS thread tương ứng với `http-worker-1` trong suốt lời gọi thông thường. Nếu native library tự tạo pthread/OS thread mới, đó là một thread khác và phải được quản lý riêng; nếu thread đó cần gọi Java, nó phải attach vào JVM.

Phân biệt hai tình huống này rất quan trọng khi đọc thread count và native stack:

- Java thread gọi JNI: chuyển trạng thái thực thi của thread hiện tại.
- Native library tạo OS thread: tạo một thread hệ điều hành mới; thread đó chưa tự động là Java thread.

## 5. `JavaVM*` và `JNIEnv*` khác nhau thế nào?

### 5.1. `JavaVM*` đại diện JVM

`JavaVM*` là interface để native code tương tác với JVM ở mức vòng đời/thread attachment. Nó thường được giữ lại sau khi nhận qua `JNI_OnLoad()` hoặc từ JNI Invocation API.

Các thao tác điển hình gồm:

- `GetEnv()` để kiểm tra thread hiện tại đã attach và lấy JNI environment.
- `AttachCurrentThread()` để attach native-created thread.
- `AttachCurrentThreadAsDaemon()` để attach thread theo daemon semantics.
- `DetachCurrentThread()` để detach native-created thread khi hoàn tất.

### 5.2. `JNIEnv*` là interface của thread hiện tại

`JNIEnv*` cung cấp các function để thao tác với object, class, field, method, array, string và exception qua JNI. Nó gắn với thread hiện tại.

Không được lưu một `JNIEnv*` từ thread A rồi dùng trong thread B. Mỗi thread cần lấy environment hợp lệ của chính nó thông qua JNI call/attach flow.

```text
JavaVM*  -> interface dai dien JVM
JNIEnv*  -> interface JNI cua mot thread cu the
```

### 5.3. Lỗi dùng chung `JNIEnv*`

Ví dụ thiết kế sai:

```c
static JNIEnv *savedEnv;

// Thread A luu savedEnv.
// Thread B su dung savedEnv de goi JNI.
```

Đây là cách dùng không hợp lệ. Nếu thread B cần gọi Java, nó phải attach vào JVM (nếu chưa attach), lấy `JNIEnv*` của B rồi dùng trên chính B. Không truyền `JNIEnv*` qua queue để thread khác gọi JNI.

## 6. Native-to-VM transition khi gọi JNI function

### 6.1. JNI function không chỉ là lời gọi C thông thường

Trong native method, code C/C++ có thể gọi JNI function qua `JNIEnv*`, ví dụ:

```c
jclass type = (*env)->GetObjectClass(env, object);
jmethodID method = (*env)->GetMethodID(env, type, "refresh", "()V");
```

Các JNI function cần truy cập metadata, object heap hoặc runtime service có thể đi qua transition/wrapper để JVM thực hiện công việc an toàn. HotSpot có những fast path và leaf operation khác nhau; không nên giả định mỗi JNI function đều chuyển sang `_thread_in_vm` theo cùng một cách.

### 6.2. Vì sao JVM cần transition?

Khi native code yêu cầu JVM:

- Resolve class hoặc method.
- Tạo, xóa hoặc kiểm tra reference.
- Truy cập field/array/string.
- Ném hoặc kiểm tra Java exception.
- Gọi method Java.

JVM cần áp dụng quy tắc về thread state, safepoint, object reference và exception. Transition giúp runtime biết thread đang ở native code hay đang thực thi dịch vụ VM, từ đó phối hợp GC và các thao tác runtime khác.

### 6.3. JNI callback quay lại Java

Native code có thể gọi một method Java bằng các hàm như `CallVoidMethod`, `CallIntMethod` hoặc biến thể tương ứng.

```c
JNIEXPORT void JNICALL
Java_com_example_NativeBridge_invokeCallback(
        JNIEnv *env,
        jobject self,
        jobject callback) {
    jclass callbackClass = (*env)->GetObjectClass(env, callback);
    if (callbackClass == NULL) {
        return; // Exception co the dang pending.
    }

    jmethodID method = (*env)->GetMethodID(
            env, callbackClass, "onComplete", "()V");
    if (method != NULL) {
        (*env)->CallVoidMethod(env, callback, method);
    }

    if ((*env)->ExceptionCheck(env)) {
        // Xu ly hoac de exception propagate theo JNI contract.
    }
    (*env)->DeleteLocalRef(env, callbackClass);
}
```

Khi callback được gọi, cùng thread rời native execution để vào JVM và thực thi Java method. Callback có thể cấp phát object, lấy monitor, block, gọi thêm JNI hoặc ném exception. Khi callback kết thúc, native function có thể tiếp tục từ vị trí gọi JNI.

## 7. Safepoint và native transition

### 7.1. Vì sao Java code cần polling?

Một số VM operation cần trạng thái Java thread nhất quán. HotSpot yêu cầu thread đang chạy Java quan sát safepoint request tại polling point hoặc transition phù hợp.

Polling point có thể được đặt ở những vị trí do interpreter/JIT/runtime kiểm soát, ví dụ loop backedge hoặc một số điểm vào/ra method. Vị trí cụ thể phụ thuộc compiler và JDK.

### 7.2. Thread ở native state thường được xem là safepoint-safe

Khi thread đang ở native state hợp lệ, nó không thực thi Java bytecode/JIT code và JVM có thể coi nó là an toàn đối với global safepoint. Native code không cần tự kiểm tra Java safepoint ở mỗi lệnh C/C++.

Tuy nhiên, điều này dựa trên việc native code tuân thủ JNI contract:

- Tham chiếu Java phải được giữ bằng JNI reference hợp lệ.
- Không giữ raw pointer tới object heap qua GC nếu API không bảo đảm điều đó.
- JNI critical region phải tuân thủ giới hạn đặc biệt và được release nhanh.
- Native code phải quay lại JVM qua transition hợp lệ khi gọi JNI service/callback.

### 7.3. Khi quay lại Java, thread phải quan sát yêu cầu runtime

Nếu global safepoint đang diễn ra khi native method trả về, thread không được tiếp tục Java code và bỏ qua yêu cầu đó. Native-to-Java transition kiểm tra trạng thái runtime; thread có thể phải chờ cho đến khi safepoint kết thúc rồi mới tiếp tục.

Điều này giải thích vì sao native function đã trả về nhưng Java caller vẫn có thể chưa chạy tiếp ngay. Độ trễ có thể nằm ở transition/safepoint coordination, không nhất thiết ở chính native function.

### 7.4. Handshake khác global safepoint

Thread-local handshake cho phép JVM yêu cầu một hành động với thread mục tiêu mà không nhất thiết dừng mọi Java thread trong tiến trình. Thread mục tiêu phối hợp tại điểm runtime phù hợp; các thread không liên quan có thể tiếp tục.

Global safepoint có phạm vi phối hợp rộng hơn. Một thao tác cụ thể dùng safepoint hay handshake phụ thuộc JDK và implementation. Cả hai đều cần thread state hợp lệ để runtime đọc hoặc cập nhật thông tin an toàn.

## 8. JNI references bảo vệ object qua transition

### 8.1. Không coi `jobject` là raw heap pointer

GC có thể di chuyển object trong heap. Một `jobject` là JNI reference/handle được JVM quản lý, không phải cam kết địa chỉ object bất biến.

Native code không được ép `jobject` thành raw pointer tới object rồi giữ qua một lần GC. Dùng các JNI API phù hợp để truy cập field/array/string và giữ reference đúng lifecycle.

### 8.2. Local reference

Local reference thường sống trong phạm vi native call/thread frame và được giải phóng tự động khi native method trả về. Trong vòng lặp xử lý nhiều object, hãy xóa local reference sớm hoặc dùng local frame để tránh tích lũy quá nhiều reference.

```c
for (jsize i = 0; i < count; i++) {
    jobject item = (*env)->GetObjectArrayElement(env, items, i);
    if (item == NULL) {
        break;
    }

    processItem(env, item);
    (*env)->DeleteLocalRef(env, item);
}
```

### 8.3. Global và weak global reference

- `NewGlobalRef()` giữ object sống cho đến khi native code gọi `DeleteGlobalRef()`.
- `NewWeakGlobalRef()` không tự giữ object sống; native code phải kiểm tra reference còn hợp lệ trước khi dùng.

Global reference bị quên xóa có thể giữ request object, class hoặc class loader lâu hơn dự kiến. Đây là một nguồn retention có thể xuất hiện trong heap dump dưới đường GC root liên quan JNI.

### 8.4. Exception pending

Một JNI function có thể để lại Java exception pending và trả `NULL` hoặc giá trị mặc định. Native code cần kiểm tra bằng `ExceptionCheck()`/`ExceptionOccurred()` và tuân thủ danh sách JNI function được phép gọi khi exception đang pending.

Không tiếp tục sử dụng kết quả `NULL` như một object hợp lệ hoặc gọi tùy ý các JNI API sau lỗi. Xử lý exception đúng giúp tránh làm hỏng transition và trạng thái thread.

## 9. JNI critical region và tác động tới GC

Một số API như `GetPrimitiveArrayCritical()` và `GetStringCritical()` cho phép truy cập dữ liệu với khả năng pin hoặc tránh copy trong một số implementation. Đổi lại, native code phải giữ vùng critical rất ngắn.

```c
jsize length = (*env)->GetArrayLength(env, input);
jboolean isCopy = JNI_FALSE;
jbyte *bytes = (*env)->GetPrimitiveArrayCritical(env, input, &isCopy);
if (bytes == NULL) {
    return; // Exception co the dang pending.
}

// Chi xu ly nhanh tren vung du lieu.
// Khong block, khong I/O, khong cho mutex va khong goi JNI tuy y.
processBytesQuickly(bytes, length);

(*env)->ReleasePrimitiveArrayCritical(env, input, bytes, 0);
```

Đây là ví dụ khái niệm. Code thực tế phải bảo đảm release trên mọi đường thoát và tuân thủ đúng giới hạn của JNI API. Không gọi I/O, sleep, chờ lock hoặc thực hiện công việc không giới hạn trong critical region.

Một số GC có thể trì hoãn hoặc hạn chế thao tác di chuyển object khi critical region còn mở. Critical region kéo dài có thể làm GC chờ, tăng allocation pressure hoặc gây pause bất thường. Không dùng critical API như cách giữ pointer tới array trong toàn bộ một tác vụ dài.

## 10. Native-created thread và attach/detach

### 10.1. Thread do native library tạo

Native library có thể tạo OS thread bằng pthread hoặc API hệ điều hành khác. Thread đó không tự động có Java Thread object hoặc `JNIEnv*`.

Nếu native-created thread cần gọi Java, nó phải attach vào JVM bằng `AttachCurrentThread()` hoặc `AttachCurrentThreadAsDaemon()`.

### 10.2. Ví dụ attach

```c
JavaVM *vm = /* JavaVM da duoc luu theo contract */;
JNIEnv *env = NULL;

jint result = (*vm)->AttachCurrentThreadAsDaemon(
        vm, (void **)&env, NULL);
if (result != JNI_OK) {
    return;
}

// Goi JNI bang env cua thread hien tai.

(*vm)->DetachCurrentThread(vm);
```

Ví dụ chỉ minh họa lifecycle. Code production cần bảo đảm detach trên mọi đường hoàn tất thích hợp, không detach thread do JVM quản lý theo cách không hợp lệ và xử lý exception/reference trước khi rời JVM.

### 10.3. Thread đã attach tham gia runtime coordination

Sau khi attach, native thread trở thành một thread mà JVM quản lý cho các thao tác JNI. Nó cần tuân thủ JNI reference rules, pending exception rules, safepoint/handshake coordination và lifecycle detach.

Nếu native-created thread không detach khi kết thúc, JVM có thể giữ thread state/resource lâu hơn dự kiến. Nếu thread được attach như daemon, nó không giữ JVM sống theo cùng semantics với non-daemon attached thread; lựa chọn phải phù hợp lifecycle của ứng dụng.

## 11. Monitor và native call

Một Java thread có thể gọi native method trong khi đang giữ monitor:

```java
synchronized (lock) {
    nativeLibrary.performBlockingOperation();
}
```

Trong thời gian native call, thread có thể ở native state nhưng vẫn giữ monitor Java đã lấy trước đó. Thread khác cần cùng monitor có thể bị `BLOCKED` cho đến khi native method trả về và block kết thúc.

Các rủi ro:

- Native I/O chậm làm monitor bị giữ lâu.
- Native code chờ mutex C/C++ trong khi giữ Java monitor.
- Native callback gọi Java và cố lấy monitor khác, tạo lock-order cycle.
- Một thread giữ native lock rồi callback vào Java trong khi thread khác giữ Java monitor và chờ native lock.

Tránh gọi native operation có thời gian không xác định bên trong synchronized block. Nếu cần, lấy snapshot dưới lock, nhả monitor rồi thực hiện native work; sau đó đồng bộ lại để cập nhật khi invariant cho phép.

## 12. Đọc thread dump và mixed stack

### 12.1. Java thread dump

Trên HotSpot:

```bash
jcmd <pid> Thread.print -l
```

Thread dump thường hiển thị Java thread state, stack frame, native thread ID (`nid`) và một số lock information. Native method có thể xuất hiện dưới dạng `Native Method` trong Java stack.

Một thread `RUNNABLE` ở `Native Method` chưa chắc đang dùng CPU. Nó có thể đang chờ trong system call hoặc native library. Cần thêm OS data hoặc native stack để biết.

### 12.2. Mixed Java/native stack

Trên một số JDK/nền tảng, có thể dùng:

```bash
jstack -m <pid>
```

Mixed stack có thể hiển thị Java frames cùng native frames. Khả năng sử dụng phụ thuộc OS, JDK build, symbol và quyền attach. Nếu không có mixed stack, dùng debugger hoặc profiler native của hệ điều hành.

### 12.3. Đối chiếu native thread ID

HotSpot thread dump thường hiển thị `nid` dạng hexadecimal. Trên Linux, đối chiếu với TID từ:

```bash
ps -L -p <pid> -o pid,tid,stat,pcpu,wchan:32,comm
top -H -p <pid>
```

Kiểm tra CPU usage, kernel state và wait channel. TID có thể kết thúc hoặc được tái sử dụng; luôn đối chiếu đúng PID và thời điểm lấy dump.

## 13. Safepoint log và JFR tại ranh giới native

### 13.1. Safepoint logging

Trên JDK 9 trở lên, có thể bật log:

```bash
java -Xlog:safepoint*=debug:file=safepoint.log:time,uptime,level,tags -jar application.jar
```

Log có thể cho thấy thời gian yêu cầu safepoint, thời gian chờ các thread phối hợp và thời gian VM operation. Khi nghi ngờ native transition, hãy tìm:

- Thời gian reaching safepoint có tăng bất thường không?
- Có thread cần thiết nào đang ở transition hoặc chưa tới polling point không?
- Có JNI critical region hoặc native operation liên quan không?
- VM operation time dài hay phần chờ đạt safepoint mới là thành phần chi phối?

Tag và mức chi tiết phụ thuộc JDK. Bật debug có thể tạo log lớn, nên dùng có mục tiêu.

### 13.2. Java Flight Recorder

JFR có thể bổ sung timeline về execution sample, thread CPU, GC, safepoint và một số native-related activity tùy JDK/settings.

```bash
jcmd <pid> JFR.start name=jni-transition settings=profile duration=60s filename=jni-transition.jfr
```

Mở recording trong Java Mission Control và đối chiếu timestamp với thread dump/safepoint log. Event cụ thể và khả năng lấy native stack phụ thuộc runtime. Nếu cần biết thread đang ở system call hoặc native library function nào, dùng OS profiler/debugger.

## 14. Các tình huống thường gặp và cách suy luận

| Quan sát | Diễn giải có thể | Dữ liệu cần kiểm tra |
|---|---|---|
| Thread dump hiển thị `RUNNABLE` tại `Native Method` | Thread đang ở native function; có thể chạy CPU hoặc chờ OS | Mixed stack, native TID CPU, wait channel |
| Java caller đã vào native nhưng request chưa hoàn tất | Native operation có thể chậm hoặc block | Native stack, timeout, I/O metrics |
| Native function trả về nhưng Java caller tiếp tục muộn | Transition có thể phải chờ safepoint/handshake hoặc runtime work | Safepoint log, JFR timestamp, thread state |
| Nhiều thread `BLOCKED` trên cùng monitor và owner ở native call | Native call được thực hiện trong synchronized region | Monitor owner, native stack, thời gian giữ lock |
| RSS tăng nhưng heap ổn định sau GC | Native allocation, direct buffer, thread stack hoặc mapping tăng | NMT, BufferPoolMXBean, OS maps |
| Heap giữ object/class loader qua JNI | Global reference có thể đang giữ object sống | Heap dump GC roots, JNI global reference lifecycle |
| GC pause tăng khi native code xử lý array | Critical region có thể kéo dài hoặc GC có đường xử lý bị trì hoãn | JNI code, critical API, GC/safepoint log |
| Native-created thread không xuất hiện như Java worker mong đợi | Thread có thể chưa attach vào JVM | Native thread lifecycle, attach/detach code |

Không kết luận nguyên nhân chỉ từ một dòng stack. Hãy kết hợp thread state, native stack, OS metrics và runtime logs theo cùng timeline.

## 15. Quy trình điều tra một vấn đề tại JNI boundary

1. **Xác định thread:** ghi thread name, Java state, `nid` và stack trace.
2. **Tìm native boundary:** xác định native method hoặc JNI callback trong call path.
3. **Phân loại trạng thái:** thread đang ở Java, VM runtime hay native code theo bằng chứng runtime.
4. **Đối chiếu OS:** xem TID có CPU-bound, sleeping hay chờ kernel/resource.
5. **Kiểm tra JNI environment:** xác nhận mỗi thread dùng `JNIEnv*` của chính nó và native-created thread attach đúng cách.
6. **Kiểm tra references:** rà local/global/weak refs, raw pointer và cleanup.
7. **Kiểm tra exception:** bảo đảm pending exception được phát hiện và xử lý đúng contract.
8. **Kiểm tra critical region:** xác nhận pointer được release nhanh trên mọi đường thoát.
9. **Kiểm tra lock:** xác định Java monitor hoặc native mutex có bị giữ qua native call/callback không.
10. **Đối chiếu safepoint/JFR:** tách thời gian native operation, reaching safepoint và VM operation.
11. **Sửa theo nguyên nhân:** thêm timeout, giảm critical section, sửa reference lifecycle hoặc thay đổi lock ordering.
12. **Đo lại:** so sánh latency, CPU, GC pause, thread count và native memory trên workload tương đương.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Java, VM và native là ba loại thread khác nhau | Đây là các trạng thái thực thi mà cùng một Java thread có thể chuyển qua |
| Gọi native method tạo OS thread mới | Native method thường chạy trên OS thread của Java caller |
| `_thread_in_vm` là một VM thread riêng | Đây là trạng thái của JavaThread đang chạy mã JVM runtime |
| `JNIEnv*` có thể chia sẻ giữa mọi thread | `JNIEnv*` gắn với thread hiện tại; mỗi thread cần environment riêng |
| `JavaVM*` và `JNIEnv*` là một thứ | `JavaVM*` đại diện JVM; `JNIEnv*` là JNI interface của một thread |
| Mọi JNI function đều có cùng transition | HotSpot có wrapper/fast path khác nhau; chi tiết phụ thuộc function và JDK |
| Native state luôn có nghĩa OS thread đang ngủ | Native code có thể chạy CPU-bound hoặc chờ OS |
| Native state luôn ngăn safepoint | Native state hợp lệ thường được xem là safe; critical region có ràng buộc riêng |
| `jobject` là địa chỉ object ổn định | JNI reference là handle do JVM quản lý; GC có thể di chuyển object |
| Callback Java tạo thread mới | Callback thường chạy trên cùng thread đang thực hiện native method |
| Thread đã attach có thể bỏ qua JNI lifecycle | Nó phải tuân thủ reference, exception, safepoint và detach rules |
| Java thread `RUNNABLE` trong native method chắc chắn dùng CPU | Cần OS CPU/wait data hoặc native profiler để xác định |

## 17. Tự kiểm tra sau bài học

1. Phân biệt `_thread_in_Java`, `_thread_in_vm` và `_thread_in_native`.
2. Vì sao gọi native method thông thường không tạo Java thread hoặc OS thread mới?
3. Đường đi chính của một native method từ Java caller đến native function và quay lại là gì?
4. `JavaVM*` khác `JNIEnv*` ở phạm vi và lifecycle như thế nào?
5. Vì sao không được dùng `JNIEnv*` của thread A trong thread B?
6. Native-to-VM transition có vai trò gì khi native code gọi JNI function?
7. Callback Java từ native code thường chạy trên thread nào?
8. Vì sao thread ở native state hợp lệ thường được coi là safepoint-safe và điều gì xảy ra khi nó quay lại Java?
9. Local reference, global reference và weak global reference khác nhau như thế nào?
10. JNI critical region có thể ảnh hưởng GC ra sao?
11. Native-created thread cần làm gì trước khi gọi JNI?
12. Khi thread dump hiển thị `RUNNABLE` tại `Native Method`, cần thu thập thêm dữ liệu gì?

## Ghi nhớ

Java, VM và native là các trạng thái thực thi nội bộ mà cùng một Java thread có thể chuyển qua. Java state chạy bytecode/JIT code; VM state chạy runtime code của JVM; native state chạy C/C++ hoặc native library. Một native method thường chạy trên OS thread của Java caller, còn native-created thread phải attach nếu cần gọi Java. `JavaVM*` đại diện JVM, trong khi `JNIEnv*` gắn với một thread cụ thể và không được chia sẻ giữa các thread. JNI wrapper và transition giúp JVM quản lý thread state, references, exceptions và safepoint khi đi qua ranh giới native. Thread native hợp lệ thường an toàn tại global safepoint, nhưng JNI critical region, global references và monitor đang giữ có thể ảnh hưởng GC hoặc tiến triển ứng dụng. Khi điều tra, kết hợp thread dump/mixed stack, native TID, OS profiler, safepoint log và JFR để phân biệt native execution, runtime transition và thời gian chờ safepoint.
