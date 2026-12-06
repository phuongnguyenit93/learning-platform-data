# JNI local/global reference và tác động đến khả năng thu hồi đối tượng

Garbage Collector (GC) chỉ có thể thu hồi một Java object khi object đó không còn reachable từ các GC root. JNI có thể tạo thêm những đường tham chiếu từ mã native vào heap Java. Nếu native code giữ một global reference, object được tham chiếu vẫn sống dù Java code không còn biến nào trỏ đến nó. Một local reference cũng giữ object sống trong phạm vi hiệu lực của nó. Vì vậy, reference JNI ảnh hưởng trực tiếp đến khả năng thu hồi object và có thể tạo memory retention nếu vòng đời không được quản lý đúng.

JNI reference là handle do JVM quản lý, không phải con trỏ C/C++ thông thường. Ba loại quan trọng là local reference, global reference và weak global reference. Local reference có vòng đời ngắn; global reference giữ object sống cho đến khi được xóa; weak global reference không giữ object sống và có thể bị GC xóa. Hiểu đúng sự khác nhau này giúp tránh leak, lỗi dùng reference hết hạn và lỗi truy cập object đã bị thu hồi.

Bài học thuộc chương JNI và mã native của module RUNTIME_JVM_RUNTIME. Nội dung giải thích GC root và reachability, vòng đời từng loại JNI reference, cách tạo/xóa reference, quản lý local reference trong vòng lặp và native thread, tác động của global reference đến class loader, cùng cách điều tra object retention bằng heap dump và công cụ JVM.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích GC root, reachability và điều kiện object có thể được thu hồi.
- Phân biệt local, global và weak global reference của JNI.
- Mô tả cách local/global reference giữ object sống.
- Tạo, sử dụng và giải phóng JNI reference đúng vòng đời.
- Quản lý local reference trong vòng lặp dài và native-created thread.
- Dùng weak global reference khi native code cần cache object không sở hữu mạnh.
- Tránh so sánh reference bằng địa chỉ hoặc dùng local reference sai thread.
- Nhận diện memory retention do global reference và class loader.
- Dùng heap dump, GC root path và các công cụ JNI để điều tra.

## 1. GC root và khả năng thu hồi object

GC không thu hồi object chỉ vì biến Java ở một method đã kết thúc hoặc object không còn được dùng theo ý định của lập trình viên. GC xác định object còn reachable hay không bằng cách bắt đầu từ một tập điểm gốc gọi là GC roots, sau đó lần theo các tham chiếu.

Một object có thể được thu hồi khi không còn đường tham chiếu mạnh từ bất kỳ GC root nào, theo quy tắc reachability của Java. Những GC root thường gặp gồm:

- Reference từ stack của thread đang hoạt động.
- Static reference còn sống.
- Một số reference do JVM/runtime giữ.
- JNI local reference và JNI global reference.
- Các root đặc thù khác do JVM implementation quản lý.

JNI reference là một phần của đồ thị reachability. Native code có thể giữ object sống ngay cả khi mọi biến Java thông thường đã mất.

### 1.1. Reachability minh họa

~~~text
GC roots
   |
   +--> Java static field ------> Object A
   |
   +--> Java thread stack -----> Object B
   |
   +--> JNI local reference ---> Object C
   |
   +--> JNI global reference --> Object D

Object D có thể giữ thêm các object khác:
Object D --> Object E --> Object F

Nếu global reference đến Object D chưa bị xóa,
Object D, E và F vẫn reachable theo đường tham chiếu mạnh.
~~~

Không phải chỉ object được native code giữ trực tiếp mới bị giữ sống. Toàn bộ object có thể truy cập từ object đó qua các trường tham chiếu mạnh cũng có thể được giữ lại.

### 1.2. Object không được thu hồi ngay khi reference biến mất

Khi một local/global reference được xóa, object có thể trở thành eligible for garbage collection nếu không còn đường tham chiếu mạnh nào khác. Điều đó không có nghĩa GC phải thu hồi object ngay tại thời điểm xóa.

GC chạy theo chính sách và thời điểm của JVM. Vì vậy, kiểm tra một object còn tồn tại ngay sau DeleteGlobalRef không chứng minh thao tác xóa thất bại. Hãy kiểm tra reachability và xu hướng heap qua các chu kỳ GC, thay vì kỳ vọng object biến mất tức thì.

## 2. JNI reference là handle, không phải raw pointer

Các kiểu như jobject, jclass, jstring và jobjectArray đại diện cho reference handle do JVM quản lý. Native code không được giả định rằng giá trị handle chính là địa chỉ vật lý của object trên heap.

JVM có thể di chuyển object trong quá trình GC. Handle JNI cho phép JVM duy trì khả năng truy cập object theo hợp đồng mà không yêu cầu native code biết object đang nằm ở địa chỉ nào.

### 2.1. Không dereference handle

Không làm những việc sau:

- Ép jobject thành struct C/C++ rồi đọc field bằng offset tự đoán.
- Giữ giá trị jobject như một raw pointer sau khi reference hết hiệu lực.
- So sánh hai jobject bằng toán tử == để kết luận chúng trỏ đến cùng object.
- Chuyển local reference sang thread khác.

Hãy dùng JNI API để truy cập field, method và identity của object.

### 2.2. So sánh identity bằng IsSameObject

Để kiểm tra hai JNI reference có đại diện cho cùng một Java object hay không, dùng:

~~~c
jboolean same = (*env)->IsSameObject(env, first, second);
~~~

Không dùng phép so sánh địa chỉ C. Hai handle khác nhau có thể đại diện cho cùng một object; một handle cũng có thể không còn hợp lệ sau khi vòng đời kết thúc.

### 2.3. Kiểm tra loại reference

JNI có GetObjectRefType để xác định loại reference trong những trường hợp cần chẩn đoán:

~~~c
jobjectRefType type = (*env)->GetObjectRefType(env, reference);
~~~

Kết quả có thể cho biết reference là local, global, weak global hoặc invalid. Đây là công cụ hỗ trợ kiểm tra, không thay thế việc thiết kế ownership và lifetime rõ ràng.

## 3. Ba loại JNI reference

| Loại | Giữ object sống? | Vòng đời | Cách giải phóng |
|---|---|---|---|
| Local reference | Có | Thường đến khi native method trả về; với thread native attach trực tiếp cần quản lý local frame/reference | DeleteLocalRef hoặc PopLocalFrame; tự giải phóng khi native method kết thúc |
| Global reference | Có, giữ mạnh | Cho đến khi native code xóa | DeleteGlobalRef |
| Weak global reference | Không giữ object sống | Có thể bị GC xóa khi object không còn strong reachable | DeleteWeakGlobalRef |

Chọn loại reference theo mục đích:

- Dùng local reference cho thao tác tạm thời trong một native call.
- Dùng global reference khi native code cần giữ object qua nhiều native call hoặc callback.
- Dùng weak global reference khi native code cần giữ một handle không sở hữu mạnh, chẳng hạn cache có thể bỏ khi object bị GC.

## 4. Local reference

Local reference thường được tạo khi JNI function trả về object hoặc khi native code tạo một object reference. Nó có hiệu lực trong phạm vi native method invocation hiện tại.

Ví dụ:

~~~c
JNIEXPORT void JNICALL
Java_com_example_NativeWorker_process(
        JNIEnv *env,
        jobject self,
        jobject input) {

    jclass inputClass = (*env)->GetObjectClass(env, input);
    if (inputClass == NULL) {
        return;
    }

    /* Dùng inputClass trong native method này. */

    (*env)->DeleteLocalRef(env, inputClass);
}
~~~

Local reference được tạo trong native method sẽ được JVM tự giải phóng khi native method trả về. Tuy nhiên, xóa sớm bằng DeleteLocalRef có ích khi method tạo rất nhiều reference hoặc giữ native frame lâu.

### 4.1. Local reference và GC

Trong khi local reference còn hiệu lực, object được reference giữ sống. Ví dụ, nếu native method nhận một jobject input, object đó vẫn reachable qua local reference trong thời gian native method sử dụng reference hợp lệ.

Khi method trả về, các local reference của invocation được giải phóng. Nếu không còn strong reference nào khác, object có thể trở thành eligible for GC.

### 4.2. Xóa local reference sớm

Trong vòng lặp xử lý nhiều object, có thể xóa reference sau mỗi lần dùng:

~~~c
for (jsize i = 0; i < count; i++) {
    jobject item = (*env)->GetObjectArrayElement(
            env, items, i);
    if (item == NULL) {
        if ((*env)->ExceptionCheck(env)) {
            return;
        }
        /* Phần tử Java có thể là null; xử lý theo nghiệp vụ rồi tiếp tục. */
        continue;
    }

    /* Xử lý item. */

    (*env)->DeleteLocalRef(env, item);
}
~~~

Nếu không xóa, local reference có thể tích lũy cho đến khi native method kết thúc. Với mảng lớn hoặc vòng lặp dài, số lượng reference tăng có thể làm tăng áp lực lên bảng quản lý reference và giữ nhiều object sống lâu hơn cần thiết.

### 4.3. PushLocalFrame và PopLocalFrame

JNI cung cấp PushLocalFrame và PopLocalFrame để quản lý nhóm local reference:

~~~c
if ((*env)->PushLocalFrame(env, 64) < 0) {
    return; /* Thường có exception pending khi cấp frame thất bại. */
}

/* Tạo và sử dụng các local reference trong frame. */

(*env)->PopLocalFrame(env, NULL);
~~~

PopLocalFrame xóa các local reference được tạo trong frame. Nếu cần giữ lại một object reference để trả ra ngoài frame, truyền reference đó cho PopLocalFrame theo đúng API; hàm trả về local reference mới trong frame trước đó.

PushLocalFrame có thể thất bại nếu không cấp được dung lượng reference. Hãy kiểm tra exception và không tiếp tục xử lý như thể frame đã được tạo.

### 4.4. EnsureLocalCapacity

EnsureLocalCapacity yêu cầu JVM bảo đảm có thể tạo thêm một số local reference trong native frame hiện tại:

~~~c
jint result = (*env)->EnsureLocalCapacity(env, 32);
if (result < 0) {
    return;
}
~~~

Đây là cách báo trước nhu cầu local reference. Nó không thay thế việc xóa reference không còn dùng hoặc dùng local frame cho vòng lặp có nhiều object tạm thời.

## 5. Local reference trên native-created thread

Một điểm dễ bỏ sót: local reference được tạo trong native method invocation thường tự giải phóng khi native method trả về. Nhưng một thread do native code tạo và attach vào JVM có thể gọi JNI mà không nằm trong một native method invocation thông thường. Local reference được tạo trên thread đó không tự động được dọn sau mỗi lần gọi JNI; chúng có thể tồn tại cho đến khi thread detach.

Nếu native thread chạy lâu và liên tục gọi JNI, local reference có thể tích lũy. Cần dùng DeleteLocalRef hoặc PushLocalFrame/PopLocalFrame theo từng đơn vị công việc.

### 5.1. Mẫu vòng lặp trên attached native thread

~~~c
for (;;) {
    if ((*env)->PushLocalFrame(env, 32) < 0) {
        break;
    }

    /* Tìm class, tạo object hoặc lấy array tạm thời. */
    /* Xử lý một đơn vị công việc. */

    (*env)->PopLocalFrame(env, NULL);

    /* Chờ hoặc lấy công việc tiếp theo. */
}
~~~

Trong ví dụ, mỗi vòng lặp có một local frame riêng. Khi PopLocalFrame chạy, các local reference tạm thời trong frame được giải phóng.

### 5.2. Local reference không được chuyển sang thread khác

Local reference thuộc phạm vi thread/native frame tạo ra nó. Không đưa local reference vào queue để một native thread khác dùng. Nếu cần chia sẻ object giữa các thread, hãy tạo global reference và bảo đảm thread nhận đã attach vào cùng JVM.

Khi thread nhận dùng global reference, nó có thể tạo local reference riêng nếu cần giữ object trong phạm vi công việc.

## 6. Global reference

Global reference được tạo bằng NewGlobalRef:

~~~c
jobject global = (*env)->NewGlobalRef(env, localObject);
if (global == NULL) {
    /* Không tiếp tục dùng global; có thể có exception pending. */
    return;
}
~~~

Global reference giữ object sống cho đến khi native code gọi DeleteGlobalRef:

~~~c
(*env)->DeleteGlobalRef(env, global);
global = NULL;
~~~

Khác với local reference, global reference tồn tại qua nhiều native method invocation và có thể được sử dụng từ các thread đã attach vào cùng JVM.

### 6.1. Global reference là strong GC root

Khi native code giữ global reference đến object A:

~~~text
JNI global reference
        |
        v
     Object A
        |
        +----> Object B
        |
        +----> Object C
                  |
                  +----> Object D
~~~

Object A vẫn reachable từ GC root. Các object B, C, D cũng có thể vẫn reachable thông qua các trường tham chiếu mạnh.

Nếu native code quên DeleteGlobalRef, toàn bộ đồ thị object phía sau có thể bị giữ lại. Đây là một dạng memory retention dù Java code không còn sử dụng object đó.

### 6.2. Global reference phải có owner và lifecycle

Mỗi global reference cần có quy tắc rõ:

- Nơi tạo reference.
- Thành phần sở hữu reference.
- Thời điểm reference bắt đầu có hiệu lực.
- Thời điểm reference không còn được dùng.
- Nơi gọi DeleteGlobalRef.
- Cách xử lý khi khởi tạo thất bại hoặc ứng dụng shutdown.

Không tạo global reference cho mọi object chỉ để “phòng khi cần”. Chỉ giữ những object thật sự cần sống qua native method hiện tại.

### 6.3. Ví dụ giữ callback

Native library có thể giữ callback object để gọi lại Java khi hoàn thành công việc:

~~~c
static jobject callbackGlobal = NULL;

JNIEXPORT void JNICALL
Java_com_example_NativeBridge_registerCallback(
        JNIEnv *env,
        jobject self,
        jobject callback) {

    jobject replacement = (*env)->NewGlobalRef(env, callback);
    if (replacement == NULL) {
        return;
    }

    /* Ví dụ đơn giản này giả định lời gọi được serialize.
       Production code cần đồng bộ khi thay thế hoặc dùng callback. */
    if (callbackGlobal != NULL) {
        (*env)->DeleteGlobalRef(env, callbackGlobal);
    }
    callbackGlobal = replacement;
}

JNIEXPORT void JNICALL
Java_com_example_NativeBridge_clearCallback(
        JNIEnv *env,
        jobject self) {

    if (callbackGlobal != NULL) {
        (*env)->DeleteGlobalRef(env, callbackGlobal);
        callbackGlobal = NULL;
    }
}
~~~

Đây là ví dụ minh họa ownership, không phải implementation thread-safe hoàn chỉnh. Nếu callback có thể được gọi đồng thời trong lúc clear hoặc register, cần mutex và quy tắc giữ reference an toàn trong thời gian callback. Không xóa global reference khi thread khác vẫn đang dùng nó.

### 6.4. DeleteGlobalRef không ép GC chạy ngay

Sau DeleteGlobalRef, object chỉ mất một strong root. Nếu Java static field, thread stack, một global reference khác hoặc object khác vẫn trỏ đến nó, object vẫn reachable.

Nếu không còn strong path, object trở thành eligible for GC. Thời điểm thu hồi thực tế do collector quyết định.

## 7. Weak global reference

Weak global reference được tạo bằng NewWeakGlobalRef:

~~~c
jweak weak = (*env)->NewWeakGlobalRef(env, object);
if (weak == NULL) {
    return;
}
~~~

Weak global reference không giữ object sống. Nếu object không còn strong reachable, GC có thể thu hồi object và weak reference có thể bị xóa. Native code phải kiểm tra trạng thái trước khi dùng.

### 7.1. Nâng weak reference thành local reference

Cách an toàn để dùng object được tham chiếu yếu là tạo một local reference:

~~~c
jobject local = (*env)->NewLocalRef(env, weak);
if (local == NULL) {
    /* Object đã bị thu hồi hoặc weak reference không còn hợp lệ. */
    return;
}

/* Dùng local trong phạm vi hiện tại. */

(*env)->DeleteLocalRef(env, local);
~~~

Nếu NewLocalRef trả về NULL, không được tiếp tục sử dụng object như thể nó còn sống. Việc tạo local reference tạo một strong reference trong phạm vi local, giúp object không bị thu hồi trong lúc xử lý hợp lệ.

### 7.2. Xóa weak reference

Khi native code không cần weak handle nữa:

~~~c
(*env)->DeleteWeakGlobalRef(env, weak);
weak = NULL;
~~~

Weak global reference cũng là một tài nguyên native cần được giải phóng. Không xóa nó có thể làm tăng số lượng handle được quản lý dù nó không giữ object sống.

### 7.3. Weak global reference dùng khi nào?

Một số trường hợp:

- Native cache giữ handle đến object Java nhưng không muốn cache quyết định lifetime của object.
- Native side lưu callback tùy chọn mà Java có thể bỏ khi không còn sử dụng.
- Native code giữ liên kết quan sát đến object có thể bị GC thu hồi.

Không dùng weak reference nếu native operation bắt buộc object phải sống đến khi hoàn tất. Khi cần bảo đảm object sống, hãy dùng global reference hoặc một local reference trong phạm vi công việc phù hợp.

### 7.4. Weak global reference và java.lang.ref.WeakReference

Weak global reference là cơ chế weak handle của JNI ở phía native. java.lang.ref.WeakReference là abstraction Java trong thư viện chuẩn. Cả hai đều không giữ referent sống theo nghĩa strong reachability, nhưng API, cách quản lý và cách quan sát khác nhau.

Không coi một weak JNI reference là một object WeakReference Java. Chọn cơ chế theo phía đang sở hữu và cần truy cập reference.

## 8. So sánh local, global và weak global

| Tiêu chí | Local | Global | Weak global |
|---|---|---|---|
| Giữ object sống | Có | Có | Không |
| Sống qua native method return | Không, với invocation thông thường | Có | Có thể tồn tại như handle nhưng referent có thể bị GC |
| Dùng từ thread khác | Không | Có, nếu thread attach cùng JVM | Có, nhưng phải kiểm tra referent |
| Tự giải phóng | Khi native method trả về; attached native thread cần quản lý rõ | Không | Không |
| API xóa | DeleteLocalRef/PopLocalFrame | DeleteGlobalRef | DeleteWeakGlobalRef |
| Rủi ro chính | Tích lũy local ref, dùng ngoài scope | Giữ object/class loader sống ngoài ý muốn | Dùng referent sau khi đã bị GC |
| Trường hợp điển hình | Object tạm thời trong native call | Callback hoặc state native cần giữ mạnh | Cache/association không sở hữu mạnh |

## 9. Ảnh hưởng đến class loader và plugin

Global reference có thể giữ sống không chỉ một object mà cả class loader đã định nghĩa class của object đó.

Ví dụ, một ứng dụng có plugin class loader:

~~~text
Native global reference
        |
        v
Plugin callback object
        |
        v
Plugin class
        |
        v
Plugin ClassLoader
        |
        +--> Các class và metadata liên quan
~~~

Nếu native library giữ global reference đến callback của plugin, plugin class loader có thể không được thu hồi. Dù ứng dụng đã bỏ plugin khỏi registry Java, callback object vẫn được giữ bởi JNI global reference.

### 9.1. Vì sao đây là class loader leak?

Class loader chỉ có thể được thu hồi khi không còn đường tham chiếu mạnh giữ nó hoặc các class/object liên quan sống. Một global reference đến object của plugin có thể tạo đường giữ sống xuyên qua class metadata về class loader.

Hậu quả:

- Class metadata không được thu hồi.
- Object của plugin tiếp tục tồn tại.
- Metaspace có thể tăng qua nhiều lần reload.
- Mỗi lần reload plugin có thể để lại một nhóm class loader cũ.

### 9.2. Không dựa vào JNI_OnUnload để tự cứu global reference giữ class loader

JNI_OnUnload có thể được JVM gọi khi class loader sở hữu native library được thu hồi. Nhưng nếu global reference do native library giữ lại đang giữ object của class loader đó sống, class loader có thể không bao giờ trở thành eligible for unloading. Khi đó, chờ JNI_OnUnload để xóa chính reference đang ngăn unload là vòng phụ thuộc sai.

Hãy cung cấp API lifecycle rõ ràng như unregisterCallback, close hoặc destroy để Java chủ động yêu cầu native code xóa global reference trước khi bỏ plugin.

### 9.3. Thiết kế plugin an toàn

- Mỗi plugin có một native context riêng nếu cần state native.
- Khi unload, ngừng callback mới.
- Chờ callback đang chạy hoàn tất.
- Xóa global reference và weak global reference.
- Giải phóng native state và thread.
- Sau đó mới bỏ các Java reference và class loader.

Không xóa reference trong khi một native thread khác còn dùng nó. Lifecycle cần đồng bộ giữa Java và native.

## 10. Các lỗi vòng đời reference thường gặp

### 10.1. Quên DeleteGlobalRef

Native code giữ global reference sau khi request/plugin hoàn tất. Object và toàn bộ object graph có thể bị giữ sống vô thời hạn.

### 10.2. Dùng local reference sau khi native method trả về

Một local reference được lưu trong biến global C rồi dùng ở lần gọi JNI sau là lỗi. Reference đã hết scope. Nếu cần giữ qua nhiều lần gọi, tạo global reference.

### 10.3. Dùng local reference trên thread khác

Local reference thuộc thread/frame tạo ra nó. Chia sẻ sang thread khác có thể dẫn đến lỗi JNI hoặc hành vi không hợp lệ. Tạo global reference để chia sẻ object giữa các thread đã attach.

### 10.4. Dùng weak reference mà không nâng thành strong local

Object có thể bị GC thu hồi giữa các thao tác nếu native code không tạo local reference mạnh. Tạo local reference từ weak handle trước khi dùng và kiểm tra NULL.

### 10.5. Xóa reference hai lần hoặc dùng sau khi xóa

Sau DeleteGlobalRef, DeleteWeakGlobalRef hoặc DeleteLocalRef, không tiếp tục dùng handle đã xóa. Đặt biến native về NULL là một quy ước hữu ích để giảm nguy cơ dùng lại nhầm, nhưng không thay thế đồng bộ giữa các thread.

### 10.6. Global reference giữ callback qua shutdown

Nếu shutdown không unregister callback, native thread có thể tiếp tục gọi vào Java object trong khi ứng dụng đang đóng. Điều này vừa giữ object sống vừa có thể gây race hoặc gọi code sau khi dependency đã đóng.

## 11. Điều tra object retention do JNI

Khi heap tăng hoặc class loader không được unload, cần xác định object nào đang được giữ và root path bắt đầu từ đâu.

### 11.1. Dấu hiệu thường gặp

- Heap occupancy sau GC tăng dần dù traffic đã giảm.
- Object callback hoặc listener còn tồn tại sau khi unregister.
- Mỗi lần reload plugin lại có thêm một class loader cũ.
- Một nhóm object có dominator path đi từ JNI global reference.
- Native cache giữ object lâu hơn vòng đời nghiệp vụ.

### 11.2. Heap dump

Có thể lấy heap dump trên HotSpot:

~~~bash
jcmd <pid> GC.heap_dump /evidence/heap.hprof
~~~

Heap dump có thể gây pause hoặc tốn nhiều thời gian/disk tùy kích thước heap và cách lấy. Hãy chọn thời điểm phù hợp và bảo vệ file vì nó có thể chứa dữ liệu nhạy cảm.

Mở dump bằng một heap analyzer như Eclipse MAT và kiểm tra:

- GC roots của object nghi ngờ.
- Path to GC roots.
- Dominator tree và retained heap.
- JNI global references nếu công cụ/runtime hiển thị root loại này.
- Class loader giữ class/object nào.

Nếu đường root bắt đầu từ JNI global reference, cần tìm native component sở hữu handle đó. Heap dump có thể cho biết root type nhưng không nhất thiết cho biết chính xác biến C/C++ hoặc module đã tạo reference.

### 11.3. Class histogram

Có thể xem histogram:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Histogram giúp tìm class có số lượng hoặc tổng shallow size tăng. Nó không giải thích toàn bộ retained heap và không tự chỉ ra ai đang giữ object.

### 11.4. Kiểm tra source native

Tìm các điểm:

- NewGlobalRef và NewWeakGlobalRef.
- DeleteGlobalRef và DeleteWeakGlobalRef.
- Các biến static/global lưu jobject.
- Callback registry.
- Native context create/destroy.
- JNI_OnLoad/JNI_OnUnload.
- Error path không cleanup.
- Shutdown path không unregister.

Lập bảng đối chiếu mỗi nơi tạo reference với nơi giải phóng. Mọi nhánh lỗi, timeout và cancellation đều phải có lifecycle tương ứng.

## 12. Công cụ kiểm tra JNI và giới hạn

### 12.1. -Xcheck:jni

Trong môi trường test, có thể bật:

~~~bash
java -Xcheck:jni -jar application.jar
~~~

Tùy chọn này yêu cầu HotSpot kiểm tra thêm một số cách dùng JNI sai, chẳng hạn reference hoặc lời gọi không hợp lệ. Nó có overhead và không phát hiện mọi leak logic. Dùng để tìm misuse sớm trong kiểm thử, không xem nó là bằng chứng rằng JNI code hoàn toàn an toàn.

### 12.2. GetObjectRefType

GetObjectRefType có thể hỗ trợ xác định loại reference trong quá trình debug. Nó không cho biết object đang được giữ bởi bao nhiêu root hoặc root nào khác.

### 12.3. Heap dump và GC roots

Heap dump hữu ích để tìm đường giữ object. Nếu thấy JNI global root, lần theo native component và lifecycle. Nếu không thấy, vẫn cần xem các root Java khác, thread stack, static field và các vùng retention khác.

### 12.4. NMT không đo số JNI reference

Native Memory Tracking phân loại một phần native memory của HotSpot. Nó không phải bộ đếm số lượng local/global reference và không thay thế heap root analysis.

Một JNI global reference có thể giữ một object Java lớn mà không làm native allocation tăng tương ứng. Ngược lại, native code có thể leak malloc memory mà không giữ Java object nào.

## 13. Ví dụ: callback bị giữ sau khi plugin unload

Giả sử ứng dụng nạp plugin qua một class loader riêng. Plugin đăng ký callback với native library. Native code tạo global reference để gọi callback khi có sự kiện.

Quy trình lỗi:

1. Plugin được nạp và tạo callback object.
2. Native code gọi NewGlobalRef và lưu handle.
3. Ứng dụng unregister plugin ở phía Java nhưng quên gọi native clearCallback.
4. Java registry không còn giữ plugin, nhưng JNI global reference vẫn giữ callback.
5. Callback giữ class và class loader của plugin sống.
6. Người vận hành reload plugin nhiều lần; các class loader cũ tiếp tục tồn tại.
7. Metaspace và heap tăng sau mỗi lần reload.

Quy trình sửa:

1. Khi bắt đầu unload, đánh dấu plugin không nhận sự kiện mới.
2. Ngừng native callback dispatch và chờ callback đang chạy kết thúc.
3. Gọi native clearCallback để DeleteGlobalRef.
4. Giải phóng native context và dừng native worker nếu có.
5. Bỏ các Java reference đến plugin.
6. Kiểm tra heap dump sau các chu kỳ GC phù hợp để xác nhận class loader cũ không còn root path.

Không gọi DeleteGlobalRef ngay khi callback vẫn đang chạy. Cần một protocol đồng bộ để tránh use-after-delete ở native side.

## 14. Quy tắc thiết kế API quản lý reference

Một JNI API tốt nên thể hiện ownership rõ ràng.

Ví dụ một lifecycle ở mức khái niệm:

~~~text
register(callback)
    |
    +--> NewGlobalRef(callback)
    |
    +--> lưu reference trong native context

dispatch(event)
    |
    +--> dùng callback khi context còn active
    |
    +--> đồng bộ với close

close()
    |
    +--> ngừng dispatch mới
    |
    +--> chờ callback đang chạy
    |
    +--> DeleteGlobalRef(callback)
    |
    +--> giải phóng native context
~~~

### 14.1. Close phải idempotent

Nếu API close có thể được gọi nhiều lần, lần gọi sau không được xóa lại reference đã xóa hoặc giải phóng native handle lần thứ hai. Đặt trạng thái closed và đồng bộ việc chuyển trạng thái.

### 14.2. Xử lý exception và lỗi khởi tạo

Nếu NewGlobalRef thất bại, không lưu handle NULL như thể registration đã thành công. Kiểm tra pending exception và giải phóng các tài nguyên native đã cấp phát trước đó.

Nếu bước khởi tạo thứ hai thất bại sau khi đã tạo global reference, phải xóa reference trong cleanup path.

### 14.3. Đồng bộ callback và close

Nếu callback có thể chạy đồng thời với close, cần xác định:

- Callback mới có được phép bắt đầu sau khi close được gọi không?
- Close có chờ callback đang chạy không?
- Reference được giữ an toàn trong suốt callback bằng cơ chế nào?
- Thread nào có quyền xóa global reference?
- Điều gì xảy ra nếu callback ném Java exception?

Đừng dùng một biến jobject global không có đồng bộ trong ứng dụng đa luồng.

## 15. Checklist quản lý JNI reference

- Đã xác định mỗi reference là local, global hay weak global.
- Local reference không thoát khỏi native frame nếu chưa được chuyển đúng cách.
- Local reference trong vòng lặp dài được xóa hoặc quản lý bằng local frame.
- Native-created thread quản lý local reference rõ ràng và detach đúng lúc.
- Không chia sẻ local reference giữa các thread.
- Global reference có owner, lifecycle và nơi DeleteGlobalRef.
- Weak global reference được kiểm tra trước khi dùng.
- Weak reference được nâng thành local reference khi cần dùng object ổn định trong một đoạn xử lý.
- Reference được so sánh bằng IsSameObject thay vì địa chỉ.
- Không dùng handle sau khi DeleteLocalRef/DeleteGlobalRef/DeleteWeakGlobalRef.
- Callback unregister và plugin unload xóa reference trước khi bỏ class loader.
- Close đồng bộ với callback đang chạy và có thể gọi an toàn nhiều lần.
- Heap dump/GC root analysis được dùng khi nghi ngờ retention.
- Không coi NMT là công cụ đếm JNI reference.

## 16. Những nhầm lẫn thường gặp

1. **“Local reference không giữ object sống.”** Không đúng. Nó giữ object reachable trong thời gian local reference còn hiệu lực.
2. **“Global reference tự hết hạn khi native method trả về.”** Không đúng. Nó tồn tại cho đến khi native code gọi DeleteGlobalRef.
3. **“Weak global reference giữ object sống như global reference.”** Không đúng. GC có thể thu hồi referent của weak global reference.
4. **“Xóa global reference làm object biến mất ngay.”** Không đúng. Object chỉ trở thành eligible for GC nếu không còn strong path khác.
5. **“jobject là địa chỉ ổn định.”** Không đúng. Nó là handle do JVM quản lý.
6. **“Hai jobject bằng nhau nếu pointer value bằng nhau.”** Không nên dựa vào điều đó. Dùng IsSameObject.
7. **“Local reference có thể chuyển sang native thread khác.”** Không đúng. Dùng global reference để chia sẻ giữa các thread đã attach.
8. **“Local reference trên native-created thread tự dọn sau mỗi lần gọi JNI.”** Không nên giả định như vậy. Quản lý local frame/reference và detach theo vòng đời thread.
9. **“JNI_OnUnload luôn giải phóng được global reference giữ class loader.”** Không đúng. Chính reference đó có thể ngăn class loader trở thành eligible for unloading.
10. **“NMT tăng mới chứng minh có JNI reference leak.”** Không đúng. NMT không đếm JNI reference; cần heap root analysis.
11. **“-Xcheck:jni phát hiện mọi memory retention.”** Không đúng. Nó kiểm tra một số misuse API, không thay thế phân tích reachability.
12. **“DeleteGlobalRef an toàn dù callback khác đang dùng reference.”** Không đúng. Cần đồng bộ lifecycle và chờ thao tác đang chạy kết thúc.

## Kết luận

JNI reference tham gia trực tiếp vào reachability của Java object. Local reference giữ object sống trong phạm vi native call hoặc local frame; global reference giữ mạnh object qua nhiều lần gọi cho đến khi được DeleteGlobalRef; weak global reference không giữ object sống và có thể bị GC xóa. Native code phải quản lý đúng loại reference, scope, thread và thời điểm giải phóng.

Global reference bị quên có thể giữ cả object graph hoặc class loader sống ngoài vòng đời nghiệp vụ. Local reference tích lũy trong vòng lặp hay attached native thread cũng có thể làm tăng retention. Hãy thiết kế ownership rõ ràng, dùng local frame cho thao tác lặp, nâng weak reference thành local reference trước khi dùng, đồng bộ callback với close và kiểm tra GC root path khi điều tra. GC chỉ có thể thu hồi object sau khi mọi strong path hợp lệ đã biến mất; xóa một handle không đồng nghĩa object được thu hồi ngay.
