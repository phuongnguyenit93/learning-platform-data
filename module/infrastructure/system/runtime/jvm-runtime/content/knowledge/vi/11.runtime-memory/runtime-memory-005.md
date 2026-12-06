# Native method stack và các chi tiết phụ thuộc triển khai

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích vai trò của native method stack trong mô hình runtime data area của JVM.
- Phân biệt JVM stack, native method stack và stack của thread hệ điều hành.
- Mô tả luồng gọi từ Java sang native code qua JNI và cách thread chuyển giữa hai môi trường thực thi.
- Nhận biết các chi tiết phụ thuộc implementation như cách HotSpot bố trí stack, kích thước stack, guard page và việc cấp phát native memory.
- Phân biệt platform thread với virtual thread khi xét stack và lời gọi native method.
- Chẩn đoán `StackOverflowError`, `OutOfMemoryError: unable to create native thread`, native crash và áp lực native memory.
- Dùng thread dump, `jstack`, `jcmd`, Native Memory Tracking và log crash để điều tra vấn đề liên quan đến native stack.

## 1. Native method stack nằm ở đâu trong mô hình JVM?

Một thread Java có trạng thái thực thi riêng. Trong mô hình runtime data area của Java Virtual Machine Specification (JVMS), mỗi thread có JVM stack và PC register; implementation có thể cung cấp thêm native method stack để hỗ trợ việc thực thi native method.

JVM stack phục vụ lời gọi method Java. Mỗi lần gọi method, JVM tạo một frame chứa local variables, operand stack và dữ liệu phục vụ lời gọi/hoàn tất method. Native method stack hỗ trợ việc thực thi mã native, thường là mã được viết bằng C hoặc C++ và được gọi qua JNI.

Native method stack là khái niệm trong mô hình JVM. JVMS không bắt buộc mọi implementation phải có một vùng bộ nhớ native stack tách biệt với JVM stack. Một implementation có thể dùng stack native của thread để phục vụ cả Java frame và native frame; implementation khác có thể tổ chức các vùng này theo cách riêng. Vì vậy, cần phân biệt **mô hình logic được đặc tả** với **bố trí bộ nhớ thực tế của một JVM cụ thể**.

```mermaid
flowchart TB
    subgraph JVM[Mot JVM process]
        H[Heap dung chung]
        M[Class metadata va runtime services]
        subgraph T1[Platform thread A]
            P1[PC register]
            J1[JVM stack frames]
            N1[Native method frames]
        end
        subgraph T2[Platform thread B]
            P2[PC register]
            J2[JVM stack frames]
            N2[Native method frames]
        end
    end
    J1 -->|JNI call| N1
    J2 -->|JNI call| N2
    N1 -->|JNI references| H
    N2 -->|JNI references| H
```

Sơ đồ biểu diễn các thành phần theo khái niệm. Trên HotSpot với platform thread, JVM thường sử dụng native stack của OS thread để lưu các Java frame và native frame trong quá trình thực thi; không nên hiểu sơ đồ như hai vùng vật lý luôn được cấp phát riêng.

## 2. JVM stack, native method stack và OS thread stack

Ba thuật ngữ này liên quan nhưng không đồng nghĩa hoàn toàn:

| Khái niệm | Vai trò | Mức mô tả |
|---|---|---|
| JVM stack | Chứa frame của các method Java đang hoạt động | Runtime data area trong JVMS, gắn với từng thread |
| Native method stack | Hỗ trợ thực thi native method | Runtime data area được JVMS mô tả nhưng cách hiện thực tùy JVM |
| OS thread stack | Stack mà hệ điều hành cấp cho native thread, theo ABI và cơ chế của nền tảng | Tài nguyên hệ điều hành, không phải tên một vùng logic bắt buộc của JVMS |

Trên HotSpot, platform thread thường tương ứng với một native OS thread. Stack native của OS thread được JVM sử dụng để thực thi Java code và native code. Java interpreter, mã JIT đã biên dịch, runtime stub và JNI/native library có thể cùng hoạt động trên stack của thread đó. Cách bố trí frame khác nhau tùy interpreter, compiler, kiến trúc CPU và phiên bản JVM.

Điều này giải thích vì sao một thread dump có thể hiển thị Java frame, `Native Method` hoặc frame native tùy công cụ và cách thu thập. Các dòng đó mô tả vị trí thực thi; chúng không chứng minh JVM luôn cấp một Java stack và một native stack độc lập cho mỗi platform thread.

### 2.1. Native method không có thân Java bytecode

Một method được khai báo với từ khóa `native` không có phần thân Java:

```java
public final class NativeDigest {
    static {
        System.loadLibrary("digest");
    }

    public native byte[] hash(byte[] input);
}
```

Compiler ghi nhận method native trong class file. Khi method được gọi, JVM tìm implementation native theo cơ chế đã đăng ký hoặc quy tắc JNI. Phần xử lý thực tế chạy trong thư viện native, không phải một chuỗi bytecode Java như method thông thường.

Thư viện native có thể gọi ngược vào Java thông qua JNI. Khi đó, cùng một thread có thể chuyển qua lại giữa Java và native code nhiều lần trong một luồng xử lý.

## 3. Luồng gọi Java sang native code qua JNI

JNI (Java Native Interface) là giao diện chuẩn để native code tương tác với JVM. Nó cho phép Java gọi hàm native, còn native code có thể đọc/ghi field, gọi method Java, tạo object và quản lý tham chiếu đến object Java.

Luồng gọi điển hình:

1. Thread Java đang thực thi method Java và có stack frame hiện tại.
2. Bytecode gọi native method; JVM tìm implementation native đã được liên kết hoặc đăng ký.
3. JVM chuyển thread sang trạng thái phù hợp để chạy native code và thiết lập ngữ cảnh JNI, bao gồm `JNIEnv*`.
4. Native function chạy trên native stack của thread, có thể gọi API JNI để tương tác với object Java.
5. Khi native function trả về, JVM chuyển lại ngữ cảnh Java, tiếp tục method caller và xử lý giá trị trả về hoặc exception.

```mermaid
sequenceDiagram
    participant J as Java method
    participant V as JVM / JNI bridge
    participant N as Native library
    participant H as Java heap
    J->>V: Goi native method
    V->>N: Chuyen sang native code
    N->>V: Dung JNIEnv va JNI API
    V->>H: Tao/tra cuu object va references
    H-->>V: Tra ket qua
    V-->>N: JNI result
    N-->>V: Return native function
    V-->>J: Tro lai Java frame
```

JVM cần theo dõi trạng thái thread khi chuyển giữa Java và native để phối hợp garbage collection, safepoint, exception và các hoạt động runtime khác. Chi tiết nội bộ của transition thay đổi theo JVM và phiên bản.

### 3.1. Ví dụ native method và JNI

Phía Java:

```java
public final class NativeMath {
    static {
        System.loadLibrary("nativemath");
    }

    public static native int add(int left, int right);
}
```

Phía C theo quy ước JNI truyền thống:

```c
#include <jni.h>

JNIEXPORT jint JNICALL
Java_NativeMath_add(JNIEnv *env, jclass type, jint left, jint right) {
    return left + right;
}
```

Tên hàm minh họa theo quy tắc name-based JNI. Trong dự án thật, package, tên class, overload và cấu hình build ảnh hưởng đến tên symbol; có thể dùng `javac -h` để sinh header JNI phù hợp. JNI cũng hỗ trợ `RegisterNatives()` để đăng ký implementation tường minh.

### 3.2. `JNIEnv*` gắn với thread

`JNIEnv*` là giao diện JNI dành cho thread hiện tại. Native code không được lấy `JNIEnv*` từ một thread rồi dùng tùy tiện trên thread khác. Mỗi thread có ngữ cảnh JNI riêng.

Thread do Java tạo và gọi native method đã được JVM quản lý. Nếu native library tự tạo một OS thread rồi muốn gọi JNI, thread đó phải attach vào JVM bằng API như `AttachCurrentThread()` hoặc `AttachCurrentThreadAsDaemon()` trước khi dùng JNI. Khi thread kết thúc, native code cần detach theo vòng đời thích hợp.

Một native thread đã attach có thể tạo local reference và global reference. Local reference thường có vòng đời gắn với native call/frame; global reference tồn tại cho đến khi được xóa bằng `DeleteGlobalRef()`. Nếu giữ global reference lâu hơn cần thiết, object Java có thể không được GC thu hồi.

### 3.3. JNI reference không phải native pointer thông thường

JNI thường cung cấp `jobject`, `jclass`, `jstring` và các kiểu handle tương tự. Native code nên xem chúng là reference handle do JVM quản lý, không tự diễn giải thành địa chỉ object Java hoặc lưu lại như con trỏ C thông thường.

Để giữ object qua nhiều lần gọi native, dùng global reference theo đúng quy tắc. Không giữ địa chỉ phần tử array hoặc ký tự string sau khi đã release pointer được JNI cấp. Vi phạm quy tắc lifetime có thể gây lỗi bộ nhớ native, crash JVM hoặc làm sai dữ liệu.

## 4. Native stack và các chi tiết phụ thuộc implementation

### 4.1. JVM không bắt buộc một bố cục stack vật lý duy nhất

JVMS mô tả native method stack như một vùng runtime có thể được dùng để hỗ trợ native method. Tuy nhiên, implementation có thể:

- Không cung cấp một native method stack riêng nếu cách thực thi native method không cần cấu trúc đó.
- Dùng native stack của OS thread cho cả Java frame và native frame.
- Quản lý stack theo vùng địa chỉ được reserve trước và commit dần theo nhu cầu.
- Dùng guard page hoặc cơ chế bảo vệ khác để phát hiện stack sắp vượt giới hạn.
- Có quy tắc khác nhau giữa platform thread, virtual thread và các môi trường runtime đặc biệt.

Do đó, không thể suy ra một kích thước native stack cố định cho mọi JVM hoặc mọi hệ điều hành chỉ từ JVMS.

### 4.2. HotSpot và platform thread

Trên HotSpot, platform thread thường được ánh xạ đến native thread của hệ điều hành. JVM yêu cầu hệ điều hành tạo thread và thiết lập stack theo cấu hình, giới hạn hệ điều hành và kiến trúc. `-Xss` là tùy chọn phổ biến để cấu hình kích thước stack của thread Java trong HotSpot.

Stack đó được dùng trong quá trình thực thi Java và khi đi vào native code. Một method Java gọi JNI không có nghĩa HotSpot phải chuyển sang một stack thứ hai hoàn toàn độc lập; native frame thường nằm trên stack của cùng OS thread theo quy ước nền tảng.

Kích thước stack, cách reserve/commit, guard page và chi phí bộ nhớ thay đổi theo hệ điều hành, kiến trúc, JVM build và tùy chọn runtime. Đọc `-Xss` như một con số bộ nhớ chắc chắn đã resident cho mỗi thread là không chính xác: một phần stack có thể chỉ được reserve trong không gian địa chỉ và được commit khi cần.

### 4.3. Frame Java khi interpreter và JIT thực thi

Một Java frame có thể được thực hiện khác nhau tùy method đang chạy bằng interpreter hay mã JIT đã biên dịch. Interpreter dùng cấu trúc frame phù hợp để duy trì local variables và operand stack. Mã JIT có thể đặt một số giá trị trong register, loại bỏ frame hoặc inline method theo tối ưu hóa, nhưng vẫn phải bảo đảm ngữ nghĩa quan sát được của Java.

Khi một thread đi vào native method, JVM phải cung cấp đường chuyển tiếp phù hợp để native code gọi API JNI và trở lại Java. Các stub, wrapper và transition frame có thể xuất hiện trong stack trace hoặc log nội bộ. Tên và cách hiển thị chúng là chi tiết implementation.

### 4.4. Quy tắc cấp phát và giới hạn theo JVMS

JVMS cho phép native method stack có kích thước cố định hoặc được mở rộng/thu nhỏ động, tùy implementation. Nếu thread cần nhiều native stack hơn mức tối đa được phép, JVM có thể ném `StackOverflowError`. Nếu implementation hỗ trợ mở rộng động nhưng không thể cấp thêm bộ nhớ khi cần, JVM có thể ném `OutOfMemoryError`.

Hai tình huống này phản ánh hai giới hạn khác nhau: một trường hợp đã chạm giới hạn stack cho phép; trường hợp còn lại không thể cấp phát thêm vùng nhớ cần thiết. Cách phát hiện và thông điệp cụ thể phụ thuộc JVM, hệ điều hành và native runtime. Với native code làm hỏng stack hoặc vượt guard page ngoài cơ chế mà JVM kiểm soát, tiến trình cũng có thể crash thay vì nhận được Java error.

## 5. Stack size, guard page và lỗi tràn stack

### 5.1. `StackOverflowError`

`StackOverflowError` thường xuất hiện khi thread cần thêm stack cho Java frame hoặc native method nhưng vượt quá giới hạn stack mà JVM hoặc implementation cho phép. Một nguyên nhân phổ biến là đệ quy quá sâu:

```java
static int recurse(int value) {
    return 1 + recurse(value + 1);
}
```

Method này không có điều kiện dừng, nên mỗi lời gọi tạo thêm frame. Cuối cùng thread không thể tiếp tục mở rộng stack và JVM ném `StackOverflowError` nếu phát hiện được điều kiện đó.

Tràn stack cũng có thể do chuỗi lời gọi lồng nhau quá sâu, parser xử lý input lồng sâu, callback vòng hoặc native code sử dụng stack quá nhiều. Đệ quy không phải nguyên nhân duy nhất. Với native stack được mở rộng động, lỗi cấp phát khi mở rộng có thể được biểu diễn thành `OutOfMemoryError` theo quy tắc JVMS.

### 5.2. Guard page

Một số JVM và hệ điều hành sử dụng guard page hoặc vùng bảo vệ ở gần ranh giới stack. Khi thread chạm đến vùng bảo vệ, runtime có thể phát hiện stack overflow và chuyển thành `StackOverflowError` hoặc thực hiện xử lý đặc biệt.

Guard page là cơ chế implementation/OS, không phải một vùng runtime data area bắt buộc có tên trong JVMS. Vị trí, số lượng và hành vi khi chạm guard page phụ thuộc nền tảng.

Native code chạy sai quy tắc, ghi tràn stack hoặc làm hỏng guard page có thể khiến tiến trình crash thay vì nhận được exception Java có thể bắt. Không nên giả định mọi stack overflow đều được chuyển thành `StackOverflowError`.

### 5.3. Điều chỉnh `-Xss`

Ví dụ:

```bash
java -Xss1m -jar application.jar
```

Tùy chọn này yêu cầu HotSpot dùng stack size khoảng 1 MiB cho mỗi platform thread, với cách áp dụng cụ thể tùy nền tảng và phiên bản. Cần kiểm tra tài liệu của JDK đang triển khai.

Giảm `-Xss` có thể giảm không gian stack reserve trên mỗi thread nhưng làm tăng nguy cơ `StackOverflowError`. Tăng `-Xss` có thể giúp ứng dụng cần call depth lớn, nhưng khi có nhiều thread, tổng nhu cầu native memory và không gian địa chỉ có thể tăng đáng kể.

Không nên thay đổi `-Xss` trước khi xác định call stack có thực sự quá sâu hay không. Với đệ quy không có giới hạn, tăng stack chỉ trì hoãn lỗi.

## 6. Native stack và áp lực native memory

### 6.1. Stack của nhiều platform thread

Mỗi platform thread cần tài nguyên native của hệ điều hành, bao gồm stack và cấu trúc quản lý thread. Khi ứng dụng tạo quá nhiều thread, tiến trình có thể hết tài nguyên ngay cả khi Java heap còn nhiều dung lượng.

Ví dụ, một server tạo hàng nghìn thread platform với stack size lớn có thể tiêu thụ nhiều không gian địa chỉ hoặc native memory. Trên thực tế, lượng RAM resident không nhất thiết bằng số thread nhân với `-Xss`, vì stack có thể được reserve/commit theo cách khác nhau. Tuy nhiên, số thread và stack size vẫn là hai yếu tố quan trọng khi đánh giá giới hạn tài nguyên.

### 6.2. `OutOfMemoryError: unable to create native thread`

Thông báo này thường xuất hiện khi JVM hoặc hệ điều hành không thể tạo thêm native thread. Các nguyên nhân có thể gồm:

- Quá nhiều platform thread đang tồn tại.
- Giới hạn số process/thread của user hoặc container bị chạm.
- Không đủ native memory hoặc không gian địa chỉ để cấp stack và cấu trúc thread.
- Stack size quá lớn so với số thread dự kiến.
- Hạn mức tài nguyên của hệ điều hành, container hoặc runtime bị giới hạn.

Lỗi này khác với `OutOfMemoryError: Java heap space`. Tăng `-Xmx` không giải quyết được việc OS không tạo thêm thread; trong một số cấu hình, tăng heap còn làm giảm phần native memory còn lại cho thread và runtime.

### 6.3. Native memory ngoài stack

Native method stack chỉ là một phần của native memory. Một tiến trình JVM còn có thể dùng native memory cho:

- Metaspace và class metadata trong HotSpot.
- JIT code cache.
- Native thread stack và cấu trúc quản lý thread.
- Direct byte buffer và các vùng off-heap.
- JNI library, thư viện C/C++ và các allocator riêng.
- GC structures, compiler, symbol tables và runtime services.

Vì vậy, heap dump không thể cho thấy toàn bộ mức tiêu thụ bộ nhớ của tiến trình. Khi RSS hoặc native memory tăng nhưng heap không tăng tương ứng, cần xem cả NMT, số thread, direct buffer và native library.

## 7. Native method và garbage collection

Native code có thể giữ tham chiếu đến object Java thông qua JNI. Một global reference được tạo bằng `NewGlobalRef()` sẽ giữ object sống cho đến khi native code gọi `DeleteGlobalRef()`. Nếu quên xóa global reference, object có thể tồn tại lâu hơn dự kiến và gây tăng heap.

Local reference có phạm vi ngắn hơn. Trong native method thông thường, local reference được giải phóng khi native call kết thúc. Với native code tạo nhiều local reference trong vòng lặp dài, có thể dùng `DeleteLocalRef()` hoặc `PushLocalFrame()`/`PopLocalFrame()` để quản lý số lượng reference.

Khi dùng `GetPrimitiveArrayCritical()` hoặc `GetStringCritical()`, native code cần giữ khoảng thời gian critical ngắn và tuân thủ hạn chế JNI. Trong khoảng critical, JVM có thể bị hạn chế trong việc thực hiện một số hoạt động GC hoặc di chuyển object tùy implementation. Không nên block, chờ khóa lâu hoặc thực hiện công việc không cần thiết khi đang giữ critical pointer.

Địa chỉ native được cấp bởi `malloc()` hoặc allocator của thư viện không tự động được GC thu hồi. Native code phải giải phóng bằng cơ chế tương ứng. Với `DirectByteBuffer`, foreign memory hoặc API native khác, hãy quản lý vòng đời theo API; không giả định GC sẽ thu hồi native allocation ngay khi biến Java ra khỏi scope.

## 8. Platform thread và virtual thread

### 8.1. Platform thread

Platform thread thường gắn với một native OS thread. Nó có stack native do hệ điều hành cấp và được HotSpot sử dụng cho Java frame, native frame cùng runtime transition. Chi phí tạo và duy trì nhiều platform thread vì vậy chịu ảnh hưởng từ giới hạn OS và native memory.

### 8.2. Virtual thread

Virtual thread là thread Java nhẹ, được JVM lập lịch lên một nhóm platform thread gọi là carrier thread. Virtual thread không cần một native OS thread riêng trong toàn bộ vòng đời của nó.

Trong HotSpot, stack của virtual thread được biểu diễn bằng các stack chunk quản lý trên Java heap. Khi virtual thread được mount lên carrier, nó thực thi trên carrier; khi unmount, trạng thái stack của nó được lưu trong các chunk để tiếp tục sau đó. Cách biểu diễn này khác platform thread có native stack riêng.

Do đó:

- `-Xss` điều chỉnh stack của platform/native thread; không có nghĩa mỗi virtual thread được cấp một OS stack có cùng kích thước.
- Số lượng virtual thread lớn không đồng nghĩa tạo cùng số native thread.
- Native method vẫn phải chạy trên một carrier platform thread. Trong thời gian gọi native method, virtual thread thường không thể unmount khỏi carrier theo cách của một thao tác Java có thể suspend; native call có thể pin virtual thread.
- Một native library block lâu có thể chiếm carrier và làm giảm khả năng phục vụ virtual thread khác. Cần xem xét thiết kế API native, timeout và cơ chế offload khi cần.

Các chi tiết pinning và khả năng quan sát thay đổi theo phiên bản JDK. Ví dụ, JDK 24 cải thiện hành vi pinning do `synchronized` trong virtual thread, nhưng lời gọi native method vẫn là trường hợp cần chú ý. Khi điều tra, hãy dùng tài liệu và công cụ tương ứng với đúng JDK đang chạy.

## 9. Native crash và khác biệt với exception Java

Một exception Java thường được biểu diễn bằng object `Throwable` và có thể được bắt nếu có handler. Native crash lại có thể xảy ra khi thư viện C/C++ vi phạm quy tắc bộ nhớ hoặc ABI, ví dụ:

- Dereference con trỏ null hoặc con trỏ đã giải phóng.
- Ghi vượt giới hạn buffer.
- Dùng JNI reference sau khi hết lifetime.
- Truy cập `JNIEnv*` từ thread không sở hữu nó.
- Gọi API JNI sai trạng thái hoặc sai thứ tự.
- Làm hỏng stack, heap native hoặc dữ liệu nội bộ của JVM.
- Gọi thư viện native không tương thích ABI hoặc kiến trúc.

Các lỗi này có thể khiến tiến trình JVM dừng bằng fatal signal như segmentation fault hoặc access violation. JVM thường ghi file lỗi `hs_err_pid*.log` nếu có thể. File này có thể chứa:

- Fatal signal hoặc exception của hệ điều hành.
- Thread gây lỗi và trạng thái của nó.
- Native và Java frames quanh vị trí lỗi.
- Thư viện native liên quan và địa chỉ instruction.
- Thông tin JVM, hệ điều hành, CPU và memory map.

Một native crash có thể làm dừng toàn bộ tiến trình, khác với một exception Java không được bắt chỉ làm kết thúc thread tương ứng. Khi có `hs_err_pid`, cần điều tra thư viện native và frame lỗi thay vì chỉ tăng heap.

## 10. Quan sát native stack bằng công cụ JDK

### 10.1. Thread dump

Lấy thread dump:

```bash
jcmd <pid> Thread.print -l
```

Hoặc:

```bash
jstack -l <pid>
```

Thread dump cho biết thread Java đang ở method nào, trạng thái gì và một số thông tin khóa. Native method thường được biểu diễn bằng frame có nhãn `Native Method` hoặc stack frame liên quan đến native transition. Mức chi tiết phụ thuộc JVM và khả năng unwind stack.

### 10.2. Mixed Java/native stack

Trên các nền tảng và JDK hỗ trợ, `jstack -m` yêu cầu hiển thị mixed mode stack trace gồm Java frame và native frame:

```bash
jstack -m <pid>
```

Đây là cách hữu ích khi nghi ngờ native library đang block, đệ quy hoặc crash. Công cụ có thể cần symbol phù hợp và quyền attach; output native frame có thể thiếu tên hàm nếu binary không có symbol hoặc đã bị strip.

### 10.3. Native Memory Tracking (NMT)

HotSpot có Native Memory Tracking để theo dõi một phần native memory do JVM quản lý. NMT phải được bật khi khởi động JVM:

```bash
java -XX:NativeMemoryTracking=summary -jar application.jar
```

Sau đó xem tổng quan:

```bash
jcmd <pid> VM.native_memory summary
```

Có thể tạo baseline và so sánh mức thay đổi:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

Nếu cần chi tiết hơn, bật `-XX:NativeMemoryTracking=detail` từ lúc khởi động và dùng lệnh NMT tương ứng. Không thể bật NMT hồi tố cho một tiến trình đã chạy mà không được cấu hình tracking.

NMT có overhead và không theo dõi mọi allocation do thư viện native bên thứ ba tự thực hiện. Vì vậy, NMT không phải bản đồ đầy đủ của mọi byte trong RSS tiến trình. Hãy kết hợp nó với số liệu hệ điều hành và công cụ profiler native khi cần.

## 11. Kiểm tra giới hạn thread và stack của hệ điều hành

Khi gặp `unable to create native thread`, kiểm tra đồng thời JVM và OS:

1. Số platform thread hiện tại và tốc độ tăng thread.
2. Cấu hình `-Xss` và số thread dự kiến.
3. Giới hạn process/thread của user hoặc container.
4. Native memory, không gian địa chỉ và mức sử dụng RAM của tiến trình.
5. Thread pool có bị tạo không giới hạn hoặc tạo một thread cho mỗi request hay không.

Trên Linux, có thể xem thread count và giới hạn liên quan bằng các công cụ hệ thống như:

```bash
ps -o nlwp= -p <pid>
cat /proc/<pid>/status
cat /proc/<pid>/limits
```

`NLWP` cho biết số lightweight process/thread mà tiến trình đang có. `/proc/<pid>/status` có trường `Threads`; `/proc/<pid>/limits` hiển thị một số giới hạn tài nguyên của tiến trình. Trong container, cần kiểm tra thêm giới hạn PID và memory của cgroup.

Trên Windows, có thể dùng Task Manager, Process Explorer hoặc công cụ phân tích memory map để quan sát thread count, virtual address space và commit. Tên và vị trí chỉ số khác Linux; không nên áp dụng lệnh `/proc` cho Windows.

## 12. Phân biệt các lỗi stack và native memory

| Dấu hiệu | Vùng/tài nguyên nghi ngờ | Hướng điều tra đầu tiên |
|---|---|---|
| `StackOverflowError` trong Java recursion | JVM stack của thread | Thread dump, stack trace, độ sâu đệ quy, `-Xss` |
| Process crash trong native function | Native stack hoặc memory bị hỏng | `hs_err_pid*.log`, mixed stack, native symbols, core dump |
| `OutOfMemoryError: unable to create native thread` | Native thread/stack và giới hạn OS | Thread count, `-Xss`, cgroup/user limits, NMT |
| `OutOfMemoryError: Java heap space` | Java heap | Heap dump, GC log, retained objects |
| Native memory tăng nhưng heap ổn định | Metaspace, code cache, stack, direct buffer hoặc native library | NMT, OS memory map, direct buffer metrics, thread count |
| Object Java không được thu hồi sau JNI call | JNI global/local reference hoặc cấu trúc giữ reference | Kiểm tra `NewGlobalRef`/`DeleteGlobalRef`, heap dump và GC roots |

Không nên tăng `-Xmx` cho mọi lỗi có chữ OutOfMemory. Hãy xác định tài nguyên nào đã cạn trước khi thay đổi cấu hình.

## 13. Quy trình chẩn đoán native method stack

Khi nghi ngờ native stack hoặc JNI gây lỗi, thực hiện theo thứ tự:

1. **Phân loại triệu chứng:** `StackOverflowError`, lỗi tạo native thread, native crash hay native memory tăng?
2. **Xác định thread liên quan:** lấy thread dump và tìm `Native Method`, JNI transition hoặc native frame.
3. **Thu thập log crash:** nếu tiến trình dừng bất thường, giữ `hs_err_pid*.log`, core dump hoặc crash dump của hệ điều hành.
4. **Kiểm tra cấu hình stack:** ghi lại JDK, OS, kiến trúc, `-Xss`, thread count và giới hạn container.
5. **Kiểm tra JNI lifecycle:** rà soát local/global references, attach/detach thread, `JNIEnv*`, array/string critical access và pointer lifetime.
6. **Đo native memory:** dùng NMT nếu đã bật, đối chiếu với RSS/commit và số liệu OS.
7. **Phân tích native frames:** dùng mixed stack, symbol của thư viện, debugger hoặc profiler native phù hợp nền tảng.
8. **Tái hiện có kiểm soát:** giảm workload, bật log và thử phiên bản thư viện native phù hợp.
9. **Xác nhận sau sửa:** kiểm tra thread count, native memory, crash rate và độ ổn định khi tải tăng.

Nếu native library được phát triển nội bộ, bật AddressSanitizer hoặc công cụ kiểm tra bộ nhớ phù hợp trong build/test native khi có thể. Những công cụ này giúp tìm use-after-free, buffer overflow và lỗi con trỏ trước khi triển khai lên JVM production.

## 14. Thiết kế native integration an toàn

- Giữ native method ngắn và xác định; tránh giữ native stack trong thời gian chờ không giới hạn.
- Dùng thread pool có giới hạn cho platform thread; không tạo native thread tùy tiện theo mỗi request.
- Quản lý local/global JNI reference theo lifetime rõ ràng.
- Không chia sẻ `JNIEnv*` giữa các thread.
- Attach và detach native-created thread đúng quy tắc.
- Không giữ pointer từ `GetStringChars`, `GetByteArrayElements` hoặc critical API sau khi release.
- Không block hoặc gọi API JNI không được phép trong critical section.
- Giải phóng native allocation và handle bằng cơ chế tương ứng.
- Kiểm thử thư viện native trên đúng OS, kiến trúc và JDK mục tiêu.
- Ghi lại đường dẫn thư viện native, phiên bản và thông tin ABI để hỗ trợ điều tra.
- Khi dùng virtual thread, tránh để native call dài chiếm carrier không cần thiết; cân nhắc offload vào pool platform thread chuyên dụng.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| JVMS bắt buộc mọi JVM có native stack riêng biệt | JVMS mô tả native method stack nhưng cách hiện thực có thể gộp hoặc tổ chức khác |
| JVM stack và OS thread stack luôn là hai vùng vật lý độc lập | HotSpot thường dùng native OS stack cho Java frame và native frame của platform thread |
| Mọi native method có một thread riêng | Native method thường chạy trên thread đã gọi nó |
| `JNIEnv*` có thể dùng chung giữa các thread | `JNIEnv*` gắn với thread hiện tại |
| Native pointer giữ object Java sống | Chỉ JNI reference được quản lý đúng cách mới giữ object theo quy tắc GC |
| GC tự giải phóng mọi native memory | Native allocation cần API/owner giải phóng phù hợp; JNI global reference cũng cần được xóa |
| `-Xss` cấp một lượng RAM resident cố định cho mỗi thread | Stack có thể reserve/commit theo implementation và hệ điều hành |
| `-Xss` giải quyết mọi `unable to create native thread` | Lỗi còn có thể do thread count, native memory và giới hạn OS/container |
| Virtual thread có một OS stack riêng như platform thread | Virtual thread dùng stack chunk trên heap và chạy trên carrier khi mounted |
| Native crash luôn được chuyển thành Java exception | Lỗi native có thể làm crash toàn bộ tiến trình JVM |

## 16. Tự kiểm tra sau bài học

1. Native method stack phục vụ mục đích gì trong mô hình JVMS?
2. Vì sao không thể khẳng định mọi JVM cấp một native stack vật lý riêng ngoài JVM stack?
3. Khi Java gọi một native method, thread nào thực thi native function?
4. Vì sao `JNIEnv*` không được chia sẻ giữa các thread?
5. Phân biệt local reference và global reference trong JNI. Global reference bị quên xóa ảnh hưởng GC thế nào?
6. Vì sao `StackOverflowError` và `OutOfMemoryError: unable to create native thread` cần hai hướng điều tra khác nhau?
7. `-Xss` có ảnh hưởng đến virtual thread giống platform thread không?
8. NMT có thể giúp gì và giới hạn của nó khi phân tích native memory là gì?
9. Một virtual thread gọi native method blocking lâu có thể ảnh hưởng carrier thread như thế nào?
10. Khi JVM crash trong native library, cần thu thập những artifact nào trước khi kết luận lỗi do heap?

## Ghi nhớ

Native method stack là phần của mô hình runtime dùng để hỗ trợ native method, nhưng JVM specification không bắt buộc một bố cục vật lý tách biệt cho mọi implementation. Trên HotSpot, platform thread thường dùng native OS stack cho cả Java và native frame; `-Xss`, guard page và cách reserve/commit phụ thuộc nền tảng. JNI cho phép native code tương tác với Java heap qua reference handle và `JNIEnv*` gắn với từng thread. Virtual thread dùng stack chunk trên heap và chạy trên carrier, nên không có một OS stack riêng cho mỗi virtual thread; native call dài có thể giữ carrier. Khi chẩn đoán, phân biệt stack overflow, native thread exhaustion, native memory pressure và native crash; kết hợp thread dump, mixed stack, NMT, số liệu OS và `hs_err_pid` để tìm đúng tài nguyên hoặc native component gây lỗi.
