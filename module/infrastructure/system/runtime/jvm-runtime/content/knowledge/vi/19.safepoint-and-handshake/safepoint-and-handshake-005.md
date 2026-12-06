# Trạng thái thực thi mã native và ảnh hưởng tới thao tác của JVM

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Mô tả quá trình một Java thread chuyển từ bytecode/JIT sang native method và quay lại JVM.
- Phân biệt trạng thái Java `Thread.State` với trạng thái nội bộ của thread trong HotSpot.
- Giải thích vì sao thread đang thực thi native code thường được xem là an toàn khi JVM yêu cầu safepoint.
- Nhận diện các trường hợp native code có thể làm chậm hoặc hạn chế thao tác của JVM, đặc biệt JNI critical region.
- Hiểu cách JNI reference bảo vệ object khi GC di chuyển object trong heap.
- Phân biệt global safepoint với thread-local handshake và hiểu vai trò của các điểm polling.
- Đánh giá ảnh hưởng của native method, native callback, thread attach/detach và monitor đang giữ tới GC, JIT và tiến trình.
- Dùng thread dump, mixed stack, JFR và safepoint log để điều tra ứng dụng có native code.

## 1. Java thread có thể thực thi cả Java code lẫn native code

Một Java method thông thường được biên dịch thành bytecode trong class file. JVM có thể thực thi bytecode bằng interpreter hoặc mã máy được JIT compiler tạo ra. Tuy nhiên, ứng dụng Java cũng có thể gọi native method được triển khai bằng mã máy bên ngoài JVM, thường thông qua Java Native Interface (JNI).

Ví dụ:

```java
final class NativeDigest {
    static {
        System.loadLibrary("digest_native");
    }

    native byte[] calculate(byte[] input);
}
```

Method `calculate()` được khai báo trong Java nhưng phần triển khai nằm trong thư viện native. Khi Java code gọi method này, cùng một Java thread chuyển qua native code. Nó không tự động tạo một Java thread mới chỉ vì method chạy trong C/C++.

Trong một ứng dụng thực tế, native code có thể xuất hiện qua:

- JNI do ứng dụng hoặc thư viện tự viết.
- Thư viện mật mã, nén, xử lý ảnh hoặc cơ sở dữ liệu có native implementation.
- Java runtime và JDK native libraries cho file, socket, thread, clock hoặc hệ điều hành.
- Framework dùng native transport hoặc thư viện C/C++.
- Native agent, profiler hoặc công cụ instrumentation.

Khi điều tra runtime, cần biết thread đang ở Java code, trong JVM runtime hay trong native library. Mỗi trạng thái có quy tắc phối hợp với GC và safepoint khác nhau.

## 2. Các lớp trạng thái cần phân biệt

### 2.1. `Thread.State` là abstraction công khai của Java

Java API định nghĩa sáu trạng thái: `NEW`, `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING` và `TERMINATED`. Các trạng thái này mô tả vòng đời và trạng thái chờ theo ngữ nghĩa Java.

Một thread thực thi native method thường vẫn được quan sát là `RUNNABLE` qua `Thread.getState()`, kể cả khi native code đang chờ system call. Java state không cho biết đầy đủ trạng thái scheduler của OS.

### 2.2. HotSpot có trạng thái nội bộ riêng

HotSpot theo dõi trạng thái thực thi của Java thread bằng các trạng thái runtime nội bộ. Một số tên thường thấy trong mã nguồn hoặc log HotSpot gồm:

| Trạng thái nội bộ minh họa | Ý nghĩa khái niệm |
|---|---|
| `_thread_in_Java` | Thread đang thực thi Java code do interpreter/JIT quản lý |
| `_thread_in_native` | Thread đang thực thi native code bên ngoài JVM |
| `_thread_in_vm` | Thread đang chạy mã runtime/JVM, chẳng hạn xử lý một VM operation |
| `_thread_blocked` | Thread đang ở trạng thái runtime blocked theo giao thức nội bộ |
| `_thread_in_native_trans` | Trạng thái chuyển tiếp liên quan native transition trong một số phiên bản/đường đi |

Đây là tên và mô hình nội bộ của HotSpot, không phải API Java và không phải một bộ enum ổn định qua mọi JVM. Các implementation khác có thể dùng mô hình khác.

### 2.3. Một thread có thể đổi trạng thái nhiều lần trong một lời gọi

```mermaid
flowchart TD
    A[Java code: interpreter/JIT] --> B[JNI transition]
    B --> C[Native method]
    C --> D{Native code goi lai JVM?}
    D -->|Khong| E[Tiep tuc native code]
    E --> F[Return transition]
    D -->|Co| G[JNI call / callback vao JVM]
    G --> H[VM hoac Java code]
    H --> I[Quay lai native code neu can]
    I --> E
    F --> J[Java code tiep tuc sau khi duoc phep]
```

Một native method có thể gọi nhiều JNI function, gọi callback ngược vào Java, rồi quay lại C/C++ trước khi trả về Java caller. Vì thế, một thread không nhất thiết nằm liên tục trong một trạng thái native từ đầu đến cuối.

## 3. Java-to-native transition

### 3.1. JVM phải thiết lập trạng thái và môi trường JNI

Khi Java code gọi native method, runtime thực hiện các bước chuyển tiếp cần thiết:

1. Xác định native entry point và quy ước gọi phù hợp.
2. Thiết lập môi trường JNI cho thread, bao gồm `JNIEnv*`.
3. Chuyển trạng thái thread theo giao thức runtime để JVM biết thread đang ở native code.
4. Gọi native function.
5. Khi native function trả về, thực hiện transition về trạng thái Java/VM và kiểm tra các điều kiện runtime cần xử lý trước khi tiếp tục Java code.

Các wrapper, stub và transition frame cụ thể phụ thuộc JVM, kiến trúc và phiên bản. Ứng dụng chỉ nên dựa vào JNI specification và contract Java.

### 3.2. `JNIEnv*` thuộc về thread hiện tại

`JNIEnv*` là giao diện JNI gắn với thread đang gọi. Native code không được lưu một `JNIEnv*` rồi dùng tùy ý từ thread khác. Nếu một native thread khác cần gọi JNI, nó phải attach vào JVM và lấy `JNIEnv*` riêng của chính thread đó.

Ví dụ chữ ký native method:

```c
JNIEXPORT jint JNICALL
Java_NativeDigest_nativeVersion(JNIEnv *env, jclass clazz) {
    return 1;
}
```

`env` là pointer đến JNI function table/interface cho thread hiện tại. Nó không phải object dùng chung an toàn giữa các thread.

### 3.3. Native method có thể chạy lâu hoặc chờ OS

Native code có thể tính toán CPU-bound, gọi thư viện bên ngoài hoặc chờ I/O. Nếu thread đang ở native state theo đúng giao thức JVM, JVM thường có thể coi thread đó là an toàn đối với global safepoint vì thread không thực thi Java instructions và các tham chiếu Java được truy cập qua JNI handle.

Điều này không có nghĩa native code không ảnh hưởng ứng dụng:

- Native code CPU-bound vẫn tiêu thụ CPU và có thể cạnh tranh tài nguyên với GC/JIT.
- Native code có thể chờ socket, file hoặc lock bên ngoài rất lâu.
- Native code có thể giữ monitor Java mà caller đã lấy trước khi gọi native method.
- Native code có thể giữ tài nguyên native hoặc pointer tới vùng nhớ ngoài heap.
- Một số JNI critical region có thể hạn chế khả năng GC hoặc làm chậm thao tác cần di chuyển object.

JVM có thể tiếp tục một số thao tác toàn cục trong khi thread đang native, nhưng tính an toàn phụ thuộc native code tuân thủ JNI contract và không giữ tài nguyên đặc biệt cản trở thao tác đó.

## 4. Vì sao thread trong native thường an toàn tại safepoint?

### 4.1. Safepoint cần JVM biết các thread đang ở trạng thái an toàn

Một số thao tác của JVM cần có trạng thái nhất quán của các Java thread, chẳng hạn một số pha GC, deoptimization, class redefinition hoặc xử lý runtime toàn cục. Trong global safepoint, các Java thread liên quan phải dừng ở vị trí mà JVM có thể kiểm tra và xử lý trạng thái của chúng một cách an toàn.

Thread đang thực thi Java code thường phải quan sát yêu cầu safepoint tại các polling point. Khi thread đang ở native state đúng giao thức, JVM biết thread không tiếp tục chạy Java bytecode/JIT code và có thể xem nó là safe đối với safepoint toàn cục.

Vì vậy, một native method thông thường có thể tiếp tục chạy trong khi JVM thực hiện một global safepoint. Khi native method quay lại Java, transition protocol phải bảo đảm thread quan sát yêu cầu safepoint trước khi tiếp tục thực thi Java code.

### 4.2. JNI handle giúp GC quản lý tham chiếu

GC có thể di chuyển object trong heap. Nếu native code giữ một raw pointer tới vị trí object cũ rồi dùng sau khi GC di chuyển object, pointer có thể không còn hợp lệ.

JNI giải quyết việc này bằng reference handle. Native code giữ `jobject`, `jclass`, `jstring` hoặc reference JNI khác theo contract; JVM quản lý handle và cập nhật/giải quyết vị trí object phù hợp khi cần.

Không được giả định một `jobject` là địa chỉ heap ổn định. Cũng không được chuyển đổi nó thành raw pointer rồi lưu lâu dài ngoài các API JNI được thiết kế cho việc truy cập đó.

### 4.3. Khi native method trả về Java

Trước khi Java code tiếp tục, JVM phải đảm bảo transition tuân thủ trạng thái safepoint hiện hành. Nếu global safepoint đang được yêu cầu, thread có thể phải chờ ở transition cho đến khi JVM kết thúc thao tác và cho phép tiếp tục.

Do đó, một native method có thể hoàn tất công việc native nhưng Java caller vẫn chưa chạy tiếp ngay nếu có safepoint đang diễn ra. Đây là hành vi phối hợp runtime bình thường, không nhất thiết là native method bị treo.

## 5. Những trường hợp native code có thể cản trở hoặc kéo dài thao tác JVM

### 5.1. JNI critical region

JNI có các API critical như `GetPrimitiveArrayCritical()` và `GetStringCritical()` để truy cập dữ liệu primitive/string với khả năng tránh copy trong một số implementation. Đổi lại, vùng critical có các ràng buộc rất nghiêm ngặt.

Ví dụ minh họa:

```c
JNIEXPORT void JNICALL
Java_NativeProcessor_process(JNIEnv *env, jclass cls, jbyteArray input) {
    jsize length = (*env)->GetArrayLength(env, input);
    jboolean isCopy = JNI_FALSE;
    jbyte *bytes = (*env)->GetPrimitiveArrayCritical(env, input, &isCopy);
    if (bytes == NULL) {
        return; // Exception co the dang pending.
    }

    // Chi xu ly nhanh tren vung du lieu critical.
    // Khong block, khong I/O, khong goi JNI tuy y o day.
    processBytesQuickly(bytes, length);

    (*env)->ReleasePrimitiveArrayCritical(env, input, bytes, 0);
}
```

Đoạn mã chỉ minh họa ý tưởng; cần lấy length trước khi vào critical region và tuân thủ đầy đủ giới hạn JNI của đúng API/JDK. Trong critical region, native code phải hoàn tất nhanh, không block, không chờ lock, không thực hiện I/O và không gọi các JNI function bị cấm bởi contract. Luôn release pointer trên mọi đường thoát.

Một số JVM/GC có thể pin object hoặc dùng cơ chế GC locker để trì hoãn một số hoạt động di chuyển/GC cho đến khi critical region được giải phóng. Vì vậy, critical region dài hoặc bị kẹt có thể gây GC chờ, allocation pressure tăng và làm ứng dụng gặp pause hoặc thậm chí lỗi cấp phát.

Không dùng critical API như một cách tổng quát để giữ pointer tới array trong suốt một công việc dài. Nếu cần xử lý lâu, hãy cân nhắc `GetByteArrayRegion()`/`SetByteArrayRegion()` để copy theo chunk, hoặc thiết kế buffer native/direct memory với ownership và lifecycle rõ ràng.

### 5.2. Native code giữ monitor Java

Một Java caller có thể gọi native method khi đang giữ monitor:

```java
synchronized (lock) {
    nativeLibrary.performBlockingOperation();
}
```

Thread có thể ở native state trong thời gian gọi thư viện, nhưng vẫn giữ monitor `lock` đã lấy ở Java. Các thread khác cần cùng monitor sẽ bị `BLOCKED` cho đến khi native call trả về và synchronized block kết thúc.

Safepoint có thể vẫn diễn ra, nhưng ứng dụng có thể mất tiến triển do monitor bị giữ quá lâu. Nếu native code gọi callback ngược vào Java và callback cần monitor khác, nó còn có thể tạo chu trình khóa hoặc deadlock.

Hãy tránh gọi native operation có thời gian không xác định trong critical section. Nếu cần, lấy snapshot dưới khóa, nhả monitor rồi thực hiện native I/O/công việc dài; sau đó đồng bộ lại để cập nhật nếu invariant cho phép.

### 5.3. Native code chạy vô hạn hoặc không trả về

Một native method CPU-bound kéo dài thường không ngăn JVM đạt global safepoint nếu thread ở native state hợp lệ. Tuy nhiên:

- Thread đó vẫn dùng CPU và có thể làm giảm CPU dành cho application/GC threads.
- Java caller đang chờ native method không thể tiếp tục.
- Nếu native method giữ monitor hoặc native mutex, các thread phụ thuộc có thể bị chặn.
- Nếu native code hỏng bộ nhớ, gọi sai ABI hoặc gây segmentation fault, toàn bộ process có thể crash.
- Nếu native code không tuân thủ JNI handle/reference rules, GC có thể không bảo vệ được pointer mà code giữ sai cách.

JVM không thể tự động interrupt mọi native function đang chạy. Cần timeout, cancellation và API native có cơ chế hủy phù hợp nếu operation phải có giới hạn thời gian.

### 5.4. Native thread chưa attach và native thread đã attach

Một OS thread được tạo hoàn toàn bên ngoài JVM không tự động trở thành Java thread. Nếu native code muốn gọi JNI hoặc tương tác với Java runtime, thread đó cần attach vào JVM bằng `AttachCurrentThread()` hoặc `AttachCurrentThreadAsDaemon()`.

Thread đã attach được JVM quản lý như một JavaThread tương ứng và phải tuân theo quy tắc JNI. Khi không còn sử dụng JVM, native-created thread cần `DetachCurrentThread()` theo lifecycle phù hợp.

Một thread chưa attach không có Java Thread object/Java stack do JVM quản lý theo cách thông thường. JVM không thể xem nó như một Java thread bình thường trong thread dump hoặc quản lý safepoint; nó chỉ tương tác với JVM qua các cơ chế được phép.

## 6. JNI reference và GC trong native method

### 6.1. Local reference

JNI function thường trả về local reference. Local reference được gắn với native call frame/thread và tự được giải phóng khi native method trả về, nhưng không nên tạo vô hạn local reference trong vòng lặp dài.

Ví dụ xử lý nhiều object:

```c
for (jsize i = 0; i < count; i++) {
    jobject item = (*env)->GetObjectArrayElement(env, items, i);
    if (item == NULL) {
        // Xu ly exception/null theo contract.
        break;
    }

    processItem(env, item);
    (*env)->DeleteLocalRef(env, item);
}
```

Nếu native method tạo rất nhiều local reference, dùng `DeleteLocalRef()` hoặc `PushLocalFrame()`/`PopLocalFrame()` để giới hạn số reference sống đồng thời.

### 6.2. Global và weak global reference

- `NewGlobalRef()` tạo global reference giữ object sống cho đến khi gọi `DeleteGlobalRef()`.
- `NewWeakGlobalRef()` tạo weak global reference không tự giữ object sống; native code phải kiểm tra còn hợp lệ theo JNI contract trước khi sử dụng.

Global reference không được quên xóa. Nếu native library giữ global reference đến request object, class loader hoặc buffer trong thời gian dài, object đó có thể không được GC thu hồi dù Java code không còn dùng.

### 6.3. Exception pending trong JNI

Một JNI call có thể gây Java exception pending. Native code phải kiểm tra và xử lý theo contract thay vì tiếp tục gọi API tùy ý như thể mọi thứ thành công. `ExceptionCheck()` hoặc `ExceptionOccurred()` có thể giúp nhận diện trạng thái exception.

Khi JNI call thất bại, một số API trả `NULL` hoặc giá trị mặc định và để exception pending. Không được bỏ qua điều này rồi dùng pointer/reference không hợp lệ.

## 7. Global safepoint và thread-local handshake

### 7.1. Global safepoint

Global safepoint là một điểm phối hợp tại đó các Java thread liên quan đã dừng ở trạng thái an toàn để JVM thực hiện một VM operation cần trạng thái nhất quán toàn cục.

Khái niệm tổng quát:

1. JVM yêu cầu các thread tham gia đi tới trạng thái safepoint-safe.
2. Thread đang chạy Java quan sát yêu cầu tại polling point hoặc transition thích hợp.
3. Thread đang ở native state hợp lệ thường được xem là safe vì không thực thi Java code; transition trở lại Java phải kiểm tra yêu cầu.
4. Khi các thread cần thiết đã an toàn, VM operation thực hiện công việc.
5. JVM kết thúc safepoint và cho phép các thread Java tiếp tục.

Không phải mọi thao tác JVM đều cần dừng toàn bộ Java thread. Các collector concurrent và nhiều cơ chế runtime thực hiện phần lớn công việc trong khi application tiếp tục chạy, nhưng vẫn có thể cần một số pha safepoint ngắn.

### 7.2. Thread-local handshake

Handshake là cơ chế phối hợp ở phạm vi một thread hoặc một nhóm thread mục tiêu, thay vì yêu cầu tất cả Java thread dừng cùng lúc. Trong HotSpot, thread-local handshakes được đưa vào từ JDK 10 (JEP 312).

JVM có thể yêu cầu một hành động được thực hiện liên quan tới một thread cụ thể. Thread mục tiêu hợp tác tại điểm thích hợp hoặc runtime xử lý theo trạng thái thread; các thread không liên quan có thể tiếp tục chạy.

Handshake hữu ích khi thao tác chỉ cần trạng thái của một thread, chẳng hạn một số công việc kiểm tra hoặc cập nhật dữ liệu gắn với thread. Việc một operation cụ thể dùng handshake hay global safepoint phụ thuộc implementation và phiên bản JDK.

### 7.3. So sánh safepoint và handshake

| Tiêu chí | Global safepoint | Thread-local handshake |
|---|---|---|
| Phạm vi phối hợp | Các Java thread liên quan trên toàn VM | Thread mục tiêu hoặc nhóm thread mục tiêu |
| Mức dừng ứng dụng | Có thể tạm dừng Java execution trên phạm vi rộng | Các thread không phải mục tiêu có thể tiếp tục |
| Mục đích | VM operation cần trạng thái nhất quán rộng | Công việc cần trạng thái hoặc hành động của thread cụ thể |
| Cơ chế | Safepoint request, polling/transition và đồng bộ thread | Handshake request và điểm hợp tác của thread mục tiêu |
| Quan hệ với native code | Native state hợp lệ thường được xem là safe; transition về Java phải kiểm tra | Runtime xử lý theo trạng thái của thread và handshake protocol |

Handshake không phải tên khác của safepoint và cũng không có nghĩa JVM không cần bất kỳ sự hợp tác nào từ thread mục tiêu. Cả hai đều dựa trên giao thức runtime để tránh quan sát trạng thái thread không nhất quán.

## 8. Safepoint polling và đường quay lại Java

### 8.1. Polling point

Thread thực thi Java code phải có cơ hội quan sát safepoint request. HotSpot có thể chèn polling tại các vị trí như loop backedge, method entry/return hoặc những điểm kiểm soát runtime phù hợp. Cơ chế cụ thể phụ thuộc JIT compiler và phiên bản.

Một thread chạy vòng lặp Java rất dài vẫn cần có cơ hội poll. JIT không được tối ưu theo cách phá vỡ semantics safepoint và các yêu cầu runtime; compiler/runtime phối hợp để giữ các điểm kiểm tra cần thiết.

### 8.2. Native transition là một điểm phối hợp

Khi thread rời Java để vào native, JVM cập nhật trạng thái nội bộ theo giao thức transition. Khi native method trả về, thread không được tự ý chạy Java code mà bỏ qua safepoint đang chờ. Runtime kiểm tra trạng thái và có thể buộc thread dừng trước khi trở lại Java execution.

Đây là lý do một native method thông thường không cần tự poll Java safepoint trong từng lệnh C/C++. Nhưng native code vẫn phải tuân thủ JNI rules, đặc biệt với critical region và object reference.

### 8.3. Độ trễ đạt safepoint

Thời gian từ lúc JVM yêu cầu safepoint đến lúc tất cả thread cần thiết an toàn thường được gọi là thời gian reaching/synchronizing to safepoint. Nó khác thời gian VM operation thực thi khi đã ở safepoint.

Những yếu tố có thể ảnh hưởng:

- Thread Java mất nhiều thời gian mới đến polling point hoặc transition.
- Thread đang ở native transition hoặc xử lý JNI theo đường đặc biệt.
- JNI critical region kéo dài và làm GC/runtime chờ.
- OS scheduling khiến thread cần thiết không được cấp CPU đúng lúc.
- Thread giữ lock hoặc native resource khiến ứng dụng chậm tiến triển, dù không nhất thiết chặn global safepoint.

Không nên quy mọi pause dài cho “GC chậm”. Cần tách thời gian reaching safepoint, thời gian VM operation và thời gian resume/cleanup.

## 9. Những thao tác JVM có thể chịu ảnh hưởng

Một số hoạt động JVM cần hoặc có thể dùng safepoint/handshake tùy implementation:

| Hoạt động | Mối liên hệ với thread/native state |
|---|---|
| Một số pha GC và root processing | Cần xác định Java thread roots và trạng thái tham chiếu an toàn; JNI handles và critical region rất quan trọng |
| Deoptimization hoặc xử lý frame | Cần trạng thái stack/frame nhất quán; một số công việc có thể dùng safepoint hoặc handshake |
| Class redefinition/retransformation | Có thể cần phối hợp thread và code đang chạy; chi tiết phụ thuộc JVMTI/JVM |
| Thread stack inspection/JVMTI operation | Cần đọc stack an toàn; handshake có thể phù hợp với thao tác theo thread |
| Một số VM operation quản lý runtime | Có thể yêu cầu global safepoint nếu cần invariant toàn VM |
| JFR, profiler hoặc agent sampling | Có thể dùng cơ chế runtime/handshake phù hợp để quan sát thread; không phải mọi event đều dừng toàn VM |

Đây là nhóm ví dụ, không phải cam kết rằng mọi thao tác trong hàng đều luôn tạo global safepoint. JDK, collector, agent và implementation quyết định đường thực thi thực tế.

### 9.1. GC và native code

GC cần tìm object còn sống. Java reference được JVM quản lý theo root set; JNI local/global reference cũng được tính là GC roots theo JNI semantics. Native code phải giữ reference qua JNI handle thay vì raw heap pointer không được bảo vệ.

Một native method thông thường có thể tiếp tục chạy trong lúc GC thực hiện global safepoint nếu thread đang ở native state hợp lệ. Nhưng critical region, global reference giữ object lâu hoặc native resource không được release có thể ảnh hưởng thời gian thu hồi hoặc lượng heap được giữ.

### 9.2. JIT và deoptimization

JIT compiler tạo mã máy từ bytecode. Khi JVM cần deoptimize hoặc kiểm tra stack/frame, runtime cần một trạng thái có thể diễn giải và điều chỉnh an toàn. Native code không có Java frame để deoptimize theo cách Java frame được xử lý; tuy nhiên Java caller/callee frame và transition metadata vẫn phải được quản lý đúng.

Nếu native method gọi callback Java, thread quay lại Java execution và các quy tắc safepoint/deoptimization áp dụng cho phần Java đó.

### 9.3. Thread dump và profiler

Thread dump có thể cho thấy Java frame cuối cùng là `Native Method` hoặc trạng thái `RUNNABLE`. Nó không luôn hiển thị đầy đủ native stack. Dùng mixed-mode stack hoặc profiler OS khi cần biết thread đang ở thư viện native/system call nào.

## 10. Native callback từ C/C++ vào Java

JNI cho phép native code gọi lại method Java thông qua `Call<Type>Method`, `CallStatic<Type>Method` và các API tương ứng.

Ví dụ khái niệm:

```c
JNIEXPORT void JNICALL
Java_NativeBridge_runCallback(JNIEnv *env, jobject self, jobject callback) {
    jclass type = (*env)->GetObjectClass(env, callback);
    jmethodID method = (*env)->GetMethodID(env, type, "onComplete", "()V");
    if (method == NULL) {
        return; // Exception co the dang pending.
    }

    (*env)->CallVoidMethod(env, callback, method);

    if ((*env)->ExceptionCheck(env)) {
        // Xu ly hoac de exception propagate theo contract JNI.
    }
    (*env)->DeleteLocalRef(env, type);
}
```

Khi gọi callback, thread chuyển từ native execution vào JVM/Java execution theo JNI transition. Điều đó có thể làm thread phải tham gia safepoint hoặc handshake trước khi thực thi Java code. Sau callback, nó có thể quay lại native code.

Các lưu ý:

- `JNIEnv*` phải thuộc thread hiện tại.
- Method ID và class reference phải được quản lý đúng lifecycle; nếu giữ class/reference lâu, dùng global reference và xóa đúng lúc.
- Kiểm tra exception pending sau JNI call có thể ném exception.
- Không gọi Java callback khi đang giữ native mutex hoặc monitor theo cách tạo lock-order cycle.
- Callback có thể chạy logic ứng dụng bất kỳ, block, cấp phát hoặc ném exception; không giả định callback là thao tác ngắn.

## 11. Native thread attach/detach

Một thư viện native có thể tạo OS thread riêng bằng pthread hoặc API tương đương. Nếu thread đó cần gọi Java, nó phải attach vào JVM:

```c
JavaVM *vm = /* VM da duoc luu theo contract */;
JNIEnv *env = NULL;

jint result = (*vm)->AttachCurrentThreadAsDaemon(
        vm, (void **)&env, NULL);
if (result != JNI_OK) {
    return;
}

// Goi JNI tren thread hien tai.

(*vm)->DetachCurrentThread(vm);
```

Ví dụ minh họa lifecycle, cần xử lý cleanup trên mọi đường thoát và không detach một thread được JVM quản lý theo cách không hợp lệ. Với native-created thread, attach tạo môi trường để gọi JNI và JVM theo dõi thread; detach kết thúc liên kết đó.

Các điểm cần nhớ:

- Mỗi native thread cần attach trước khi dùng `JNIEnv*`.
- Không chia sẻ `JNIEnv*` giữa các thread.
- Không attach/detach liên tục trong vòng lặp nhỏ nếu có thể thiết kế một worker native có lifecycle rõ.
- Native thread daemon và non-daemon có ảnh hưởng khác nhau đến việc JVM chờ khi shutdown.
- Khi thread đã attach, quản lý local reference, exception và safepoint như một thread tương tác với JVM.

## 12. Chẩn đoán bằng thread dump và mixed stack

### 12.1. Lấy thread dump

Trên HotSpot:

```bash
jcmd <pid> Thread.print -l
```

Thread dump thường cho biết Java thread name, state, stack trace, `nid` và lock information tùy phiên bản. Native method có thể hiện là `Native Method` ở Java stack.

### 12.2. Lấy mixed Java/native stack

Trên một số nền tảng và JDK, `jstack -m` có thể hiển thị mixed Java và native frames:

```bash
jstack -m <pid>
```

Khả năng và định dạng phụ thuộc hệ điều hành, JDK build, symbol và quyền attach. Trên production, không nên giả định mixed stack luôn khả dụng.

### 12.3. Đối chiếu native thread ID

HotSpot dump thường hiển thị `nid` cho native thread. Có thể đối chiếu với TID của OS để xem CPU usage, wait channel hoặc native stack. Trên Linux, `ps -L -p <pid> -o pid,tid,stat,pcpu,wchan:32,comm` và `top -H -p <pid>` là điểm bắt đầu.

Một Java thread ở `RUNNABLE` nhưng native TID ở trạng thái sleeping có thể đang chờ trong native call. Đừng kết luận CPU-bound chỉ từ Java state.

## 13. Đọc safepoint log và JFR

### 13.1. Unified logging

Trên JDK 9 trở lên, có thể bật log safepoint:

```bash
java -Xlog:safepoint*=debug:file=safepoint.log:time,uptime,level,tags -jar application.jar
```

Hoặc kết hợp GC và safepoint:

```bash
java -Xlog:gc*,safepoint:file=gc-safepoint.log:time,uptime,level,tags -jar application.jar
```

Tên tag, mức chi tiết và trường log phụ thuộc JDK. Log có thể cho thấy thời gian yêu cầu safepoint, đồng bộ/reaching safepoint, thời gian VM operation và thông tin thread chậm phối hợp.

Khi đọc, phân biệt:

- Thời gian JVM chờ các thread đến trạng thái safe.
- Thời gian VM operation thực sự chạy khi đã ở safepoint.
- Thời gian cleanup/resume sau operation.

Nếu phần reaching safepoint lớn, hãy điều tra thread chưa đến polling point, JNI critical region, scheduling hoặc transition. Nếu operation time lớn, hãy điều tra chính công việc GC/VM operation.

### 13.2. JFR

JFR có thể ghi nhận safepoint và các event liên quan thread/runtime tùy JDK và recording settings. Dùng recording để đối chiếu thời điểm safepoint với allocation, GC, CPU và native activity.

Ví dụ bắt đầu recording:

```bash
jcmd <pid> JFR.start name=native-safepoint settings=profile duration=60s filename=native-safepoint.jfr
```

Mở file trong Java Mission Control và kiểm tra event có sẵn trên JDK đang chạy. Tên event, ngưỡng và stack trace availability có thể khác giữa các bản phát hành.

JFR không thay thế OS profiler khi cần xem native stack hoặc kernel wait reason. Kết hợp JFR với thread dump, mixed stack và công cụ OS để dựng timeline đầy đủ.

## 14. Quy trình điều tra native method làm chậm JVM

Giả sử service có pause bất thường hoặc request treo trong khi một số thread đang chạy JNI:

1. **Xác định thread liên quan:** lấy thread dump và ghi lại thread name, state, `nid` cùng Java stack.
2. **Xác định native boundary:** tìm `Native Method`, JNI wrapper hoặc thư viện native trong stack.
3. **Lấy mixed stack/OS data:** xác định thread đang CPU-bound, chờ I/O, chờ native mutex hay bị scheduler trì hoãn.
4. **Kiểm tra monitor Java:** xem caller có vào synchronized block trước native call và giữ monitor trong lúc chờ không.
5. **Kiểm tra JNI references:** rà soát local/global references, raw pointer, buffer ownership và exception pending.
6. **Kiểm tra critical API:** tìm `GetPrimitiveArrayCritical`/`GetStringCritical` và xác nhận release nhanh trên mọi đường.
7. **Đối chiếu safepoint log:** tách reaching time khỏi VM operation time; xem có GC locker/critical region hoặc thread transition liên quan không.
8. **Ghi JFR:** đối chiếu CPU, GC, safepoint, allocation và thread events theo timestamp.
9. **Đặt giới hạn operation:** thêm timeout/cancellation hoặc thiết kế native API có thể dừng an toàn nếu nghiệp vụ yêu cầu.
10. **Kiểm thử lại:** xác nhận pause, latency, CPU, lock contention và memory pressure được cải thiện.

Không nên kết luận native method là nguyên nhân chỉ vì stack có `Native Method`. Nó có thể là điểm chờ I/O bình thường. Cần chứng cứ từ thời gian, CPU, lock, OS state và safepoint log.

## 15. Các lỗi native/JNI thường gặp

| Lỗi | Hậu quả có thể xảy ra | Hướng kiểm tra |
|---|---|---|
| Giữ pointer từ `GetPrimitiveArrayCritical()` quá lâu | GC bị hạn chế hoặc phải chờ critical region | Critical duration, GC log, JNI code path |
| Quên `ReleasePrimitiveArrayCritical()` | Pin/critical state không được giải phóng đúng | Mọi nhánh return/exception và native cleanup |
| Lưu raw pointer tới object heap qua GC | Truy cập vùng nhớ cũ hoặc crash | Dùng JNI reference/critical API đúng contract |
| Không xóa global reference | Object/class loader bị giữ sống lâu | Global reference lifecycle và heap roots |
| Tạo nhiều local reference trong vòng lặp | Local reference table pressure hoặc lỗi JNI | `DeleteLocalRef`, `PushLocalFrame`/`PopLocalFrame` |
| Dùng `JNIEnv*` từ thread khác | Hành vi không hợp lệ, crash hoặc lỗi runtime | Mỗi thread attach và lấy env riêng |
| Native thread quên detach | JVM giữ thread state/resource lâu hơn dự kiến | Attach/detach lifecycle và shutdown |
| Gọi native I/O khi giữ Java monitor | Thread khác bị BLOCKED lâu | Thread dump, lock owner và native stack |
| Callback vào Java trong khi giữ native lock | Lock-order deadlock hoặc reentrancy bug | Lock graph giữa native và Java |
| Bỏ qua pending Java exception | JNI call tiếp theo có thể vi phạm contract | `ExceptionCheck()` và xử lý lỗi |
| Native memory corruption | JVM crash hoặc dữ liệu hỏng không xác định | hs_err log, core dump, sanitizer/native debugger |

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Native method tạo một thread mới | Thông thường cùng Java thread chuyển sang native code |
| Java `RUNNABLE` nghĩa là native thread đang dùng CPU | Nó có thể đang chờ bên trong native call/system call |
| Thread trong native luôn chặn global safepoint | Native state hợp lệ thường được xem là safe; critical region và tài nguyên đặc biệt là ngoại lệ quan trọng |
| JVM có thể dừng native code ở bất kỳ instruction nào | JVM không tùy ý preempt C/C++ code; native API phải tuân thủ contract và transition protocol |
| `jobject` là địa chỉ heap ổn định | JNI reference là handle; GC có thể di chuyển object |
| JNI critical API là cách nhanh để giữ array tùy ý lâu dài | Critical region phải ngắn, không block và phải release đúng cách |
| Thread đang native không thể giữ Java monitor | Caller có thể gọi native method trong khi đang giữ monitor Java |
| Handshake giống global safepoint | Handshake nhắm tới thread cụ thể; các thread không liên quan có thể tiếp tục |
| Mọi VM operation đều cần global safepoint | Một số thao tác dùng handshake hoặc cơ chế khác; phụ thuộc implementation |
| Thread dump Java luôn hiển thị toàn bộ native stack | Cần mixed stack hoặc OS debugger/profiler khi cần native frames |

## 17. Tự kiểm tra sau bài học

1. Một Java thread gọi native method có tạo một thread OS mới không? Trạng thái của thread hiện tại thay đổi thế nào?
2. Vì sao thread đang ở native state hợp lệ thường được xem là safe trong global safepoint?
3. Khi native method trả về Java trong lúc safepoint đang được yêu cầu, điều gì phải xảy ra trước khi Java code tiếp tục?
4. Vì sao không được xem `jobject` là raw pointer ổn định qua GC?
5. `GetPrimitiveArrayCritical()` có thể ảnh hưởng GC ra sao và native code phải tuân thủ giới hạn nào?
6. Vì sao native method gọi trong synchronized block có thể làm thread khác bị BLOCKED lâu dù JVM vẫn đạt safepoint?
7. `InheritableThreadLocal` không liên quan trực tiếp tới JNI, nhưng thread attach/detach tạo ra khác biệt gì trong quản lý Java thread?
8. Phân biệt global safepoint với thread-local handshake.
9. Khi safepoint log cho thấy reaching time cao, cần điều tra những loại nguyên nhân nào trước?
10. Khi thread dump hiển thị `RUNNABLE` tại `Native Method`, cần thêm dữ liệu gì để biết thread CPU-bound hay đang chờ OS?

## Ghi nhớ

Một Java thread có thể chuyển giữa Java code, JVM runtime và native code mà không tạo thread mới. HotSpot theo dõi các trạng thái nội bộ để phối hợp transition và safepoint; `Thread.State` công khai không phản ánh đầy đủ trạng thái native hoặc scheduler. Native thread ở trạng thái hợp lệ thường được xem là safe trong global safepoint vì không thực thi Java code, và phải kiểm tra safepoint trước khi quay lại Java. JNI handle bảo vệ tham chiếu khi GC di chuyển object; raw pointer không được giữ tùy ý. JNI critical region, monitor Java đang giữ, native lock, global reference và native thread lifecycle có thể ảnh hưởng GC hoặc tiến triển ứng dụng. Global safepoint phối hợp phạm vi rộng, còn handshake nhắm tới thread cụ thể. Khi điều tra, kết hợp thread dump/mixed stack, OS thread data, JFR và safepoint log; luôn phân biệt reaching safepoint với thời gian VM operation trước khi quy nguyên nhân cho native code.
