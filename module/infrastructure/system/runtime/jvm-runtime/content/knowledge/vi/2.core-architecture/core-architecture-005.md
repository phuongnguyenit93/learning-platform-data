# Cầu nối giữa mã Java, thư viện native và hệ điều hành

Java cung cấp môi trường thực thi có quản lý: JVM nạp lớp, kiểm tra bytecode, quản lý heap, lập lịch các luồng Java và thu gom đối tượng không còn được tham chiếu. Tuy nhiên, nhiều công việc vẫn cần khả năng của hệ điều hành hoặc thư viện được viết bằng C, C++ và ngôn ngữ native khác. Ví dụ: đọc thiết bị, dùng thư viện mã hóa tối ưu, gọi API hệ điều hành, điều khiển phần cứng hoặc tích hợp một bộ máy xử lý đã có.

Để thực hiện những công việc đó, ứng dụng Java có thể đi qua một ranh giới gọi là **native boundary**. JNI, JNA và Foreign Function & Memory API (FFM) là những cách phổ biến để nối mã Java với mã native. Qua ranh giới này, ứng dụng phải quan tâm đến quy ước gọi hàm, kiểu dữ liệu, quyền sở hữu bộ nhớ, vòng đời tài nguyên, luồng và lỗi ở cả hai phía.

Một lời gọi native vẫn chạy trong tiến trình của ứng dụng Java. Mã native thường có quyền truy cập bộ nhớ và tài nguyên của tiến trình như mã native thông thường. JVM không thể bảo vệ heap Java khỏi mọi lỗi con trỏ, ghi tràn bộ nhớ hoặc hành vi không hợp lệ của thư viện native. Vì vậy, hiểu ranh giới Java/native là điều cần thiết khi tích hợp thư viện và điều tra sự cố runtime.

## 1. JVM đứng ở đâu trong đường đi đến hệ điều hành?

Mã Java thường gọi API chuẩn như `Files.readString`, `Socket` hoặc `System.nanoTime`. API Java có thể được triển khai hoàn toàn bằng Java, hoặc cuối cùng gọi mã native để sử dụng dịch vụ của hệ điều hành. Một thư viện native bên thứ ba cũng có thể được ứng dụng gọi trực tiếp thông qua JNI, JNA hoặc FFM.

~~~mermaid
flowchart TB
    APP["Mã ứng dụng Java"]
    API["Java API / thư viện Java"]
    BRIDGE["Cầu nối Java-native: JNI, JNA hoặc FFM"]
    LIB["Thư viện native: C / C++ / Rust..."]
    OSAPI["API hệ điều hành / thư viện hệ thống"]
    KERNEL["Kernel và thiết bị"]
    APP --> API
    API --> BRIDGE
    APP --> BRIDGE
    BRIDGE --> LIB
    LIB --> OSAPI
    OSAPI --> KERNEL
~~~

Đây là sơ đồ khái niệm. Không phải mọi lời gọi Java đều đi qua JNI, và cũng không phải mọi lời gọi native đều gọi system call. Ví dụ, một hàm native có thể chỉ tính toán trong CPU hoặc gọi một thư viện native khác. Khi cần truy cập tệp hay socket, thư viện thường dùng API hệ thống hoặc thư viện runtime của nền tảng; cuối cùng kernel xử lý các thao tác được yêu cầu.

Một số điểm quan trọng:

- **JVM quản lý phần Java:** lớp, bytecode, heap, trạng thái luồng Java, ngoại lệ Java và GC.
- **Thư viện native thực thi trong cùng tiến trình:** nó có thể gọi hàm C/C++, đọc ghi vùng nhớ và tạo tài nguyên native.
- **Hệ điều hành quản lý tài nguyên cấp tiến trình:** lập lịch OS thread, cấp file descriptor/handle, ánh xạ bộ nhớ và thực hiện I/O.
- **Ranh giới native là ranh giới về quy ước và an toàn:** JVM không tự động hiểu mọi con trỏ, cấu trúc dữ liệu hoặc quy tắc giải phóng của thư viện native.

## 2. Khi nào cần gọi mã native?

Ứng dụng nên dùng Java API khi API đó đã đáp ứng yêu cầu. Gọi native thường có lý do cụ thể:

| Nhu cầu | Ví dụ | Hướng tích hợp có thể cân nhắc |
|---|---|---|
| Tái sử dụng thư viện hiện có | Bộ giải mã, thư viện khoa học, driver thiết bị | JNI, JNA hoặc FFM |
| Gọi API riêng của hệ điều hành | API quản lý tiến trình hoặc thiết bị | Java API có sẵn trước; nếu chưa có, xem JNI/FFM |
| Tối ưu một phần tính toán | Thuật toán C/C++ đã tối ưu hoặc tận dụng thư viện native | Đo hiệu năng trước; sau đó cân nhắc FFM/JNI |
| Tích hợp mã native có callback | Thư viện gọi ngược vào ứng dụng khi có sự kiện | JNI hoặc FFM upcall |
| Làm việc với vùng nhớ ngoài heap | Buffer I/O, thư viện xử lý ảnh/âm thanh | Direct buffer hoặc FFM MemorySegment |

Không nên chuyển một đoạn mã sang native chỉ vì cho rằng C/C++ luôn nhanh hơn Java. JVM có JIT tối ưu dựa trên hành vi thực tế; việc qua lại giữa Java và native có chi phí chuyển biên, chuyển đổi dữ liệu, đồng bộ và quản lý vòng đời. Cần đo bằng workload đại diện, gồm cả chi phí chuẩn bị dữ liệu và xử lý lỗi.

## 3. JNI: giao diện native của JVM

**Java Native Interface (JNI)** là giao diện chuẩn để mã Java tương tác với mã native và ngược lại. JNI định nghĩa kiểu dữ liệu, hàm truy cập đối tượng Java, cách gọi phương thức Java từ native, quản lý tham chiếu và cơ chế gắn luồng native với JVM.

JNI thường phù hợp khi:

- Đã có thư viện native và cần tích hợp sâu.
- Cần kiểm soát trực tiếp việc truyền dữ liệu, vòng đời hoặc callback.
- Cần tương thích với mã C/C++ hiện hữu.
- Muốn xây dựng một lớp native mỏng để bao bọc API phức tạp.

### 3.1. Khai báo native method ở Java

Một phương thức native được khai báo bằng từ khóa `native`. Phần thân của phương thức nằm trong thư viện native:

~~~java
public class NativeMath {
    static {
        System.loadLibrary("nativemath");
    }

    public native int add(int left, int right);

    public static void main(String[] args) {
        NativeMath math = new NativeMath();
        System.out.println(math.add(20, 22));
    }
}
~~~

`System.loadLibrary("nativemath")` yêu cầu JVM nạp thư viện theo tên logic. Tên tệp thực tế phụ thuộc nền tảng, ví dụ `libnativemath.so` trên Linux, `libnativemath.dylib` trên macOS hoặc `nativemath.dll` trên Windows. Thư viện phải phù hợp kiến trúc và ABI của tiến trình, chẳng hạn x64 hoặc ARM64.

### 3.2. Sinh header và triển khai bằng C

Có thể dùng `javac -h` để sinh header JNI từ lớp đã biên dịch:

~~~bash
javac -h native -d out src/NativeMath.java
~~~

Header được sinh ra chứa khai báo hàm theo tên lớp và chữ ký phương thức. Phần triển khai C có dạng:

~~~c
#include <jni.h>
#include "NativeMath.h"

JNIEXPORT jint JNICALL
Java_NativeMath_add(JNIEnv *env, jobject self, jint left, jint right) {
    return left + right;
}
~~~

`JNIEnv *env` cung cấp các hàm JNI cho luồng hiện tại. `jobject self` là tham chiếu đến đối tượng nhận lời gọi vì `add` là phương thức instance. Nếu phương thức được khai báo `static native`, tham số tương ứng là `jclass`. `jint` là kiểu số nguyên có kích thước được JNI định nghĩa tương ứng với `int` Java.

Ví dụ biên dịch thư viện trên Linux với GCC (đường dẫn JDK phải trỏ đến JDK dùng để build):

~~~bash
gcc -fPIC \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -shared -o libnativemath.so native/nativemath.c

java -Djava.library.path=. -cp out NativeMath
~~~

Các hệ điều hành khác dùng include directory, linker và định dạng thư viện tương ứng. Trên Windows thường dùng MSVC và tệp DLL; trên macOS dùng cấu hình header và dynamic library của nền tảng. Thư viện được build phải tương thích với kiến trúc, ABI và runtime mà tiến trình Java đang sử dụng.

### 3.3. Kiểu dữ liệu và chữ ký JNI

JNI có các kiểu tương ứng với kiểu nguyên thủy Java:

| Java | JNI | Ghi chú |
|---|---|---|
| `boolean` | `jboolean` | Giá trị đúng/sai theo JNI. |
| `byte` | `jbyte` | Số nguyên 8 bit có dấu. |
| `char` | `jchar` | Giá trị ký tự UTF-16 16 bit. |
| `short` | `jshort` | Số nguyên 16 bit có dấu. |
| `int` | `jint` | Số nguyên 32 bit. |
| `long` | `jlong` | Số nguyên 64 bit. |
| `float` | `jfloat` | Số thực 32 bit. |
| `double` | `jdouble` | Số thực 64 bit. |
| Đối tượng | `jobject` và các kiểu con | Là handle/tham chiếu JNI, không phải con trỏ C tùy ý đến layout đối tượng Java. |

Các kiểu như `jstring`, `jarray`, `jobjectArray` và các kiểu mảng nguyên thủy có API truy cập riêng. Không được giả định rằng một đối tượng Java có thể được ép trực tiếp thành struct C/C++ với cùng bố cục bộ nhớ. JVM có thể di chuyển đối tượng trong quá trình GC và biểu diễn nội bộ không phải ABI công khai.

Không đồng nhất `jlong` với kiểu C `long`: `jlong` luôn có độ rộng 64 bit, trong khi độ rộng của `long` phụ thuộc ABI (ví dụ khác nhau giữa Windows 64 bit và Unix 64 bit). Khi cần kiểu số nguyên native có độ rộng cố định, dùng kiểu như `int64_t` và chuyển đổi tường minh.

Tên hàm JNI có thể mã hóa tên lớp, tên phương thức và chữ ký. Với lớp có package, tên hàm bao gồm phần package đã đổi dấu phân cách theo quy tắc JNI. Sinh header bằng `javac -h` giúp tránh tự viết sai tên và chữ ký.

## 4. JNIEnv, JavaVM và vòng đời luồng

Hai khái niệm dễ nhầm trong JNI là `JNIEnv*` và `JavaVM*`:

- **`JNIEnv*`** là giao diện JNI gắn với một luồng đã attach vào JVM. Con trỏ này chỉ được sử dụng trên luồng tương ứng; không lưu một `JNIEnv*` rồi dùng tùy tiện từ luồng khác.
- **`JavaVM*`** là giao diện đại diện cho JVM. Mã native có thể giữ tham chiếu này để attach một luồng native vào JVM khi cần.

Khi JVM gọi một native method, luồng Java hiện tại đã ở trong JVM và được cung cấp `JNIEnv*`. Nhưng nếu thư viện C tự tạo OS thread rồi muốn gọi ngược vào Java, luồng đó phải attach vào JVM trước khi dùng các hàm JNI.

Luồng native có thể attach theo cách sau (đã lược bỏ kiểm tra lỗi để tập trung vào luồng xử lý):

~~~c
JNIEnv *env = NULL;
if ((*java_vm)->AttachCurrentThread(java_vm, (void **)&env, NULL) == JNI_OK) {
    /* Có thể gọi JNI trên luồng hiện tại. */

    (*java_vm)->DetachCurrentThread(java_vm);
}
~~~

Chỉ detach một luồng mà mã native đã attach và khi luồng không còn thực hiện lời gọi JNI. Không detach luồng đang được JVM quản lý theo lời gọi Java thông thường. Với luồng native sống lâu, phải thiết kế rõ lúc attach, lúc dừng và lúc detach; quên detach có thể giữ tài nguyên hoặc gây vấn đề khi JVM shutdown.

### Callback từ native về Java

Một thư viện native có thể gọi ngược vào Java khi có sự kiện. Để làm việc này, native code cần có tham chiếu đến đối tượng hoặc lớp Java, lấy `jmethodID` phù hợp rồi gọi hàm JNI tương ứng. Nếu callback diễn ra trên luồng native, luồng đó phải attach trước.

Không nên lưu một local reference rồi sử dụng sau khi lời gọi native kết thúc. Trong native method được gọi từ Java, local reference thường chỉ có hiệu lực trong phạm vi lời gọi đó và được JVM giải phóng khi lời gọi trả về. Trên luồng native đã attach nhưng không nằm trong một native method call, cần chủ động quản lý local reference bằng `DeleteLocalRef` hoặc local frame; chúng có thể tồn tại cho đến khi luồng detach. Nếu cần giữ đối tượng lâu hơn, tạo global reference bằng `NewGlobalRef` và giải phóng bằng `DeleteGlobalRef` khi không còn dùng. Với tham chiếu cache không cần giữ đối tượng sống, có thể cân nhắc weak global reference.

## 5. Quản lý đối tượng, chuỗi và mảng qua JNI

### Tham chiếu JNI không phải con trỏ sở hữu

Một `jobject` là tham chiếu do JVM quản lý. Mã native không được tự giải phóng tham chiếu bằng `free()`, không được suy luận địa chỉ nội bộ của đối tượng và không được lưu local reference ngoài vòng đời cho phép. Quy tắc local/global/weak reference giúp JVM biết đối tượng nào cần được giữ sống trong lúc native code sử dụng.

Khi tạo nhiều local reference trong một vòng lặp native dài, cần giải phóng chúng bằng `DeleteLocalRef` hoặc tạo local frame với `PushLocalFrame` / `PopLocalFrame`. Điều này tránh tích lũy quá nhiều local reference trong cùng một native call.

### Chuỗi Java và encoding

Java `String` dùng UTF-16 về mặt mô hình dữ liệu. JNI cung cấp các hàm như `GetStringChars`, `ReleaseStringChars`, `GetStringUTFChars` và `ReleaseStringUTFChars`. Tên `UTF` trong `GetStringUTFChars` chỉ dạng Modified UTF-8 theo JNI, không phải luôn là UTF-8 chuẩn như nhiều thư viện C mong đợi.

Phải gọi hàm `Release...` tương ứng sau khi sử dụng dữ liệu chuỗi được lấy từ JNI. JVM có thể cung cấp bản sao hoặc vùng nhớ tạm tùy triển khai; không được giả định con trỏ luôn trỏ trực tiếp vào nội dung String.

### Mảng Java và vùng nhớ tạm

Với mảng nguyên thủy, JNI cung cấp các hàm như `GetIntArrayElements` và `ReleaseIntArrayElements`. JVM có thể pin vùng nhớ hoặc tạo bản sao. Vì vậy, luôn gọi hàm release phù hợp và chọn chế độ release theo yêu cầu. Không giữ con trỏ mảng lâu hơn phạm vi được cho phép.

Các hàm `GetPrimitiveArrayCritical` và `ReleasePrimitiveArrayCritical` có thể giúp giảm chi phí sao chép trong một số trường hợp, nhưng vùng critical cần được giữ ngắn. Trong khoảng này, tránh gọi các hàm JNI có thể làm JVM block, cấp phát hoặc kích hoạt GC; tuân thủ chặt chẽ ràng buộc của JNI.

## 6. Ngoại lệ Java và lỗi native

JNI có các hàm như `Throw`, `ThrowNew`, `ExceptionCheck` và `ExceptionOccurred` để làm việc với ngoại lệ Java. Khi một lời gọi JNI đặt ngoại lệ đang chờ (pending exception), native code phải xử lý theo quy tắc JNI. Không nên tiếp tục gọi các hàm JNI tùy ý như thể không có ngoại lệ; nhiều thao tác không được phép khi ngoại lệ đang chờ.

Một mẫu xử lý lỗi đơn giản:

~~~c
jclass ex = (*env)->FindClass(env, "java/lang/IllegalArgumentException");
if (ex == NULL) {
    /* JVM đã có thể đặt ngoại lệ, ví dụ lỗi tìm lớp. */
    return 0;
}

(*env)->ThrowNew(env, ex, "Gia tri dau vao khong hop le");
return 0;
~~~

Trong mã thực tế cần xử lý cả trường hợp không tìm thấy lớp ngoại lệ và tránh giữ local reference không cần thiết. Ngoại lệ Java được ném từ native có thể được JVM truyền về phía Java caller khi native method trả về.

Lỗi native có thể nghiêm trọng hơn ngoại lệ Java:

- Truy cập con trỏ không hợp lệ có thể gây segmentation fault hoặc access violation.
- Ghi vượt giới hạn buffer có thể làm hỏng dữ liệu hoặc cấu trúc nội bộ của tiến trình.
- Deadlock giữa khóa Java và khóa native có thể khiến ứng dụng treo.
- Native code gọi hàm JNI trên luồng chưa attach có thể gây lỗi hoặc làm hỏng JVM.
- Quản lý sai vòng đời bộ nhớ có thể gây use-after-free, double-free hoặc rò rỉ.

Nếu native wrapper được viết bằng C++, phải bắt và xử lý ngoại lệ C++ bên trong lớp native. Không để C++ exception thoát xuyên qua ranh giới JNI hoặc FFM như thể đó là Java exception. Có thể chuyển lỗi thành ngoại lệ Java bằng JNI hoặc trả mã lỗi/đối tượng kết quả có cấu trúc theo hợp đồng API.

Các lỗi bộ nhớ native không nhất thiết được chuyển thành Java exception. JVM có thể kết thúc bất thường và tạo tệp báo lỗi như `hs_err_pid*.log` (tùy cấu hình và nền tảng). Khi đó cần xem phần problematic frame, native stack và thư viện liên quan.

## 7. ABI, linker và nạp thư viện native

Để gọi hàm native thành công, hai phía phải thống nhất **Application Binary Interface (ABI)**: cách truyền tham số, trả kết quả, bố trí kiểu dữ liệu, căn chỉnh, tên symbol, calling convention và quy tắc sử dụng thư viện runtime.

Một thư viện build cho Linux x86-64 không thể mặc nhiên được nạp trong tiến trình Windows ARM64. Ngay cả cùng hệ điều hành, khác kiến trúc, compiler hoặc runtime C/C++ cũng có thể gây xung đột ABI.

### Tên thư viện và đường dẫn tìm kiếm

Java có hai API thường gặp:

- `System.loadLibrary("nativemath")` nhận tên thư viện logic; JVM áp dụng quy tắc tên file của nền tảng và tìm trong đường dẫn thư viện native.
- `System.load("/absolute/path/libnativemath.so")` yêu cầu đường dẫn tuyệt đối đến tệp thư viện.

Trên nhiều nền tảng, `java.library.path` và cơ chế tìm thư viện động của OS ảnh hưởng việc tìm thư viện. Tuy nhiên, thư viện chính có thể phụ thuộc thêm các thư viện native khác; dynamic loader của hệ điều hành sẽ giải quyết các phụ thuộc đó theo quy tắc nền tảng.

Các lệnh kiểm tra phụ thuộc tùy hệ điều hành:

~~~bash
# Linux: xem dependency động và symbol
ldd ./libnativemath.so
readelf -h ./libnativemath.so

# macOS
otool -L ./libnativemath.dylib
~~~

Trên Windows có thể dùng công cụ như `dumpbin /DEPENDENTS` từ Visual Studio Developer Command Prompt hoặc Process Monitor để xem quá trình tìm DLL. Không dùng `ldd` như công cụ kiểm tra DLL trên Windows.

### Các lỗi nạp thư viện thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `UnsatisfiedLinkError: no ... in java.library.path` | Không tìm thấy thư viện theo tên | Kiểm tra tên, đường dẫn, `java.library.path` và quyền truy cập. |
| `UnsatisfiedLinkError: ... wrong ELF class` | Sai kiến trúc hoặc 32/64 bit trên Linux | Kiểm tra kiến trúc JVM và thư viện. |
| Không tìm thấy symbol | Tên hàm, chữ ký JNI, export hoặc phiên bản thư viện không khớp | Kiểm tra header sinh từ `javac -h`, symbol export và ABI. |
| Thiếu dependency khi load | Thư viện native phụ thuộc một thư viện khác không có trong loader path | Kiểm tra dependency bằng công cụ của OS. |
| JVM crash trong native frame | Lỗi con trỏ, ABI, đồng bộ hoặc lỗi trong thư viện | Đọc `hs_err_pid`, native stack và symbol của thư viện. |

Nạp được thư viện chưa chắc đã gọi được đúng hàm. JVM có thể tìm thấy file nhưng không tìm được symbol khớp chữ ký, hoặc hàm chạy rồi gây lỗi do dữ liệu đầu vào hay ABI không tương thích.

## 8. JNA: gọi hàm native qua khai báo Java

**Java Native Access (JNA)** là thư viện bên thứ ba giúp gọi hàm trong thư viện native mà không phải tự viết JNI wrapper cho từng hàm. Người phát triển khai báo interface Java hoặc lớp ánh xạ, JNA tìm thư viện và chuyển đổi tham số theo cơ chế của nó.

Ví dụ minh họa với thư viện C có hàm `int abs(int)`:

~~~java
import com.sun.jna.Library;
import com.sun.jna.Native;

public interface CStdlib extends Library {
    CStdlib INSTANCE = Native.load("c", CStdlib.class);
    int abs(int value);
}
~~~

~~~java
public class JnaExample {
    public static void main(String[] args) {
        System.out.println(CStdlib.INSTANCE.abs(-42));
    }
}
~~~

Tên thư viện C runtime và cách nạp có thể khác theo nền tảng; ví dụ trên chỉ minh họa ý tưởng ánh xạ hàm. Ứng dụng thực tế cần dependency JNA, thư viện đúng nền tảng và khai báo kiểu dữ liệu phù hợp.

JNA tiện lợi khi tích hợp API C đơn giản hoặc muốn giảm lượng mã C/C++ phải duy trì. Đổi lại, việc ánh xạ kiểu, xử lý cấu trúc, callback và quản lý bộ nhớ vẫn cần chính xác. Lớp ánh xạ sai có thể gây hỏng dữ liệu hoặc crash giống như JNI. Không nên xem JNA là lớp bảo vệ an toàn tuyệt đối.

## 9. Foreign Function & Memory API (FFM)

**Foreign Function & Memory API** là API chuẩn trong JDK hiện đại để làm việc với bộ nhớ ngoài heap và gọi hàm native. API này thuộc package `java.lang.foreign`, được chuẩn hóa từ JDK 22. FFM cung cấp các khái niệm chính:

- **`MemorySegment`** biểu diễn một vùng nhớ có giới hạn.
- **`Arena`** quản lý vòng đời vùng nhớ và thời điểm giải phóng.
- **`MemoryLayout`** mô tả bố cục dữ liệu, kích thước và căn chỉnh.
- **`Linker`** tạo downcall handle để Java gọi hàm native và upcall stub để native gọi lại Java.
- **`SymbolLookup`** tìm symbol trong thư viện hoặc symbol mặc định của nền tảng.

FFM giảm nhu cầu viết JNI wrapper cho nhiều trường hợp. Tuy vậy, người dùng vẫn phải khai báo đúng layout, kiểu tham số, calling convention, quyền sở hữu bộ nhớ và vòng đời tài nguyên.

### 9.1. Gọi hàm native bằng downcall

Ví dụ sau gọi hàm `abs(int)` từ thư viện C runtime. Mẫu này dành cho JDK 22 trở lên:

~~~java
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;

public class FfmExample {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();
        SymbolLookup lookup = linker.defaultLookup();

        var symbol = lookup.find("abs").orElseThrow();
        MethodHandle abs = linker.downcallHandle(
            symbol,
            FunctionDescriptor.of(
                ValueLayout.JAVA_INT,
                ValueLayout.JAVA_INT
            )
        );

        int result = (int) abs.invokeExact(-42);
        System.out.println(result);
    }
}
~~~

`FunctionDescriptor` mô tả kiểu trả về và kiểu tham số. `ValueLayout.JAVA_INT` chỉ định giá trị nguyên Java 32 bit tương ứng với kiểu C `int` trên ABI được linker hỗ trợ. Ví dụ dùng symbol `abs` của C runtime; khả năng tìm symbol phụ thuộc nền tảng và thư viện mặc định.

FFM sử dụng các thao tác truy cập native bị giới hạn. Với ứng dụng trên class path, tùy phiên bản JDK và chính sách native access đang áp dụng, có thể cần bật quyền bằng:

~~~bash
java --enable-native-access=ALL-UNNAMED FfmExample
~~~

Nếu ứng dụng nằm trong named module, dùng tên module thay cho `ALL-UNNAMED`. Hãy kiểm tra cảnh báo và yêu cầu của phiên bản JDK mục tiêu. Không bật native access rộng hơn phạm vi module cần thiết nếu có thể giới hạn rõ ràng.

### 9.2. Cấp phát và quản lý bộ nhớ bằng Arena

FFM cho phép cấp phát vùng nhớ ngoài heap và gắn vòng đời với Arena:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class NativeMemoryExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment numbers =
                arena.allocateArray(ValueLayout.JAVA_INT, 3);

            numbers.setAtIndex(ValueLayout.JAVA_INT, 0, 10);
            numbers.setAtIndex(ValueLayout.JAVA_INT, 1, 20);
            numbers.setAtIndex(ValueLayout.JAVA_INT, 2, 30);

            int second = numbers.getAtIndex(ValueLayout.JAVA_INT, 1);
            System.out.println(second);
        }
    }
}
~~~

Khi rời khỏi khối try-with-resources, Arena đóng và vùng nhớ do Arena quản lý được giải phóng. Các truy cập sau thời điểm đóng sẽ không hợp lệ. `Arena.ofConfined()` giới hạn việc sử dụng segment vào luồng tạo Arena; nếu cần chia sẻ theo cách an toàn giữa nhiều luồng, phải chọn loại Arena phù hợp và đồng bộ truy cập.

### 9.3. Downcall và upcall

- **Downcall:** mã Java gọi một hàm native thông qua `MethodHandle` do `Linker.downcallHandle` tạo.
- **Upcall:** Java tạo một stub đại diện cho callback Java; thư viện native gọi stub đó như một hàm theo ABI.

Upcall stub và vùng nhớ liên quan phải còn sống trong toàn bộ thời gian thư viện native có thể gọi chúng. Nếu đóng Arena hoặc giải phóng callback quá sớm, lần gọi sau có thể truy cập địa chỉ không còn hợp lệ. Đây là ví dụ điển hình cho việc vòng đời tài nguyên native phải được thiết kế rõ ràng.

## 10. So sánh JNI, JNA và FFM

| Tiêu chí | JNI | JNA | FFM |
|---|---|---|---|
| Tình trạng | API nền tảng lâu đời của Java | Thư viện bên thứ ba | API chuẩn trong JDK từ JDK 22 |
| Mã native trung gian | Thường cần viết C/C++ wrapper | Thường không cần wrapper riêng cho hàm C có thể ánh xạ | Thường không cần JNI wrapper |
| Kiểm soát dữ liệu | Rất linh hoạt, chi tiết | Qua cơ chế ánh xạ của JNA | Qua layout, segment và linker |
| Callback | Có, qua JNI reference và method call | Có, qua callback mapping | Có, qua upcall stub |
| Quản lý bộ nhớ | JNI reference và native allocation do lập trình viên quản lý | Phụ thuộc mapping và cơ chế quản lý JNA | Arena, MemorySegment và quy tắc lifetime |
| Trường hợp phù hợp | Tích hợp sâu, API phức tạp hoặc mã native sẵn có | Tích hợp nhanh các API C đơn giản | Tích hợp native hiện đại với API chuẩn JDK |

Không có lựa chọn nào loại bỏ hoàn toàn rủi ro native. Quyết định nên dựa trên thư viện sẵn có, phiên bản JDK, nền tảng triển khai, yêu cầu hiệu năng, độ phức tạp của kiểu dữ liệu và khả năng bảo trì.

## 11. Những vấn đề thường gặp tại ranh giới native

### Rò rỉ bộ nhớ native

Một thư viện có thể cấp phát bộ nhớ bằng `malloc`, `new` hoặc API hệ thống nhưng không giải phóng đúng lúc. Heap dump có thể không hiển thị vùng nhớ đó. RSS tăng trong khi heap used sau GC ổn định là một dấu hiệu để kiểm tra native memory, direct buffer và thư viện bên thứ ba.

### Sai quyền sở hữu và vòng đời

Nếu Java giải phóng vùng nhớ khi native code vẫn đang sử dụng, có thể xảy ra use-after-free. Nếu cả Java và native cùng giải phóng một vùng nhớ, có thể xảy ra double-free. Nếu không bên nào giải phóng, bộ nhớ có thể tăng dần. Hợp đồng API phải ghi rõ bên cấp phát, bên sở hữu và bên giải phóng.

### Deadlock giữa Java và native

Một luồng có thể giữ Java monitor rồi gọi native function; native function lại chờ khóa do một luồng khác giữ, trong khi luồng kia cần callback vào Java monitor đầu tiên. Đây là deadlock xuyên qua hai hệ thống khóa. Khi thiết kế, tránh giữ khóa Java trong lúc gọi native lâu hoặc gọi callback không kiểm soát; quy định thứ tự lấy khóa và thời gian chờ.

### Lỗi encoding và layout

Chuỗi UTF-16, Modified UTF-8, UTF-8 chuẩn và encoding theo locale không tương đương. Tương tự, struct C có padding và alignment; không thể giả định tổng kích thước bằng tổng kích thước từng trường. FFM cần khai báo layout chính xác; JNI/JNA cần chuyển đổi cấu trúc theo đúng ABI.

### Tải nhầm phiên bản thư viện

Hai phiên bản thư viện cùng tên có thể được tìm thấy từ các thư mục khác nhau. Một hàm mới có thể không tồn tại trong phiên bản được nạp, hoặc cấu trúc dữ liệu đã thay đổi. Cần ghi nhận đường dẫn thư viện thực tế, phiên bản, kiến trúc và các dependency native.

## 12. Chẩn đoán sự cố Java/native

Điều tra native cần thu thập bằng chứng ở cả JVM và hệ điều hành:

1. Ghi lại phiên bản JDK, kiến trúc JVM, hệ điều hành, dòng lệnh, class path/module path và đường dẫn thư viện native.
2. Xác định lỗi xảy ra trước khi load, ngay khi resolve symbol, trong lời gọi native hay sau khi callback về Java.
3. Lưu stack trace Java, log ứng dụng và tệp crash report `hs_err_pid*.log` nếu JVM tạo ra.
4. Lấy thread dump để xem luồng Java đang ở native frame, chờ monitor hay bị kẹt trong callback.
5. Dùng JFR, GC log, heap dump và NMT để xem CPU, allocation, GC và native memory mà JVM có thể theo dõi.
6. Dùng debugger native hoặc công cụ OS để xem stack C/C++, symbol, thư viện đã nạp, file handle và trạng thái tiến trình.

Các công cụ hữu ích tùy nền tảng:

| Công cụ | Mục đích |
|---|---|
| `jcmd` | Lấy thread dump, heap info, cờ JVM, JFR và NMT khi được hỗ trợ. |
| Java Flight Recorder / JMC | Phân tích CPU, allocation, GC, thread park và sự kiện runtime. |
| `gdb` hoặc `lldb` | Debug native stack, breakpoint, con trỏ và crash trong mã C/C++. |
| `addr2line`, symbol/debug info | Ánh xạ địa chỉ native về symbol hoặc dòng mã khi có symbol phù hợp. |
| `ldd`, `readelf`, `otool`, `dumpbin` | Kiểm tra định dạng thư viện, dependency và symbol theo nền tảng. |
| `strace` trên Linux | Quan sát system call và lỗi hệ thống của tiến trình. |
| Process Monitor trên Windows | Theo dõi hoạt động file, registry, process và DLL loading. |

Khi đọc thread dump, các frame như `Native Method` cho thấy luồng đang ở mã native tại thời điểm lấy mẫu. Điều đó chưa đủ để kết luận thư viện bị treo; native call có thể đang chờ I/O bình thường. Cần lấy nhiều mẫu, xem CPU của thread và đối chiếu stack native nếu có.

### Phân biệt các nhóm lỗi

| Dấu hiệu | Lớp lỗi thường gặp | Hướng xử lý ban đầu |
|---|---|---|
| `UnsatisfiedLinkError` | Load library hoặc resolve native method thất bại | Kiểm tra đường dẫn, tên thư viện, symbol, chữ ký và ABI. |
| `NoClassDefFoundError` khi load wrapper | Lớp Java hoặc dependency Java không có | Kiểm tra class path/module path và dependency Java. |
| `SIGSEGV` / access violation | Native code truy cập bộ nhớ không hợp lệ | Đọc crash report, native stack, symbol và kiểm tra con trỏ/lifetime. |
| JVM crash ở native frame | Lỗi trong native library hoặc tương tác JVM/native | Tái hiện tối thiểu, kiểm tra phiên bản thư viện và debug native. |
| Heap ổn định nhưng RSS tăng | Có thể tăng native memory, stack, mapping hoặc cache | Dùng NMT, số thread, direct buffer metric và công cụ OS. |
| Luồng Java ở `Native Method` lâu | Native call đang chạy hoặc chờ | Lấy nhiều thread dump, kiểm tra CPU, I/O và native stack. |

Không phải mọi crash có frame native đều do thư viện bên thứ ba; lỗi có thể xuất phát từ JVM, driver hoặc tương tác giữa các thành phần. Cần xác định symbol, phiên bản và điều kiện tái hiện trước khi kết luận.

## 13. Nguyên tắc thiết kế một lớp tích hợp native an toàn

- Giữ lớp Java-facing nhỏ, có API rõ ràng và kiểm tra đầu vào trước khi qua native boundary.
- Ghi rõ ABI, phiên bản thư viện, kiến trúc và hệ điều hành được hỗ trợ.
- Định nghĩa rõ quyền sở hữu và thời điểm giải phóng mọi vùng nhớ native.
- Không chia sẻ `JNIEnv*` giữa các luồng; quản lý attach/detach cho luồng native.
- Dùng local/global/weak reference đúng vòng đời; giải phóng local reference trong vòng lặp dài.
- Chuyển encoding tường minh; không giả định Modified UTF-8 là UTF-8 chuẩn.
- Giữ native call và critical array section ngắn khi có thể; không giữ khóa Java qua callback không kiểm soát.
- Chuyển lỗi native thành lỗi Java có ngữ cảnh khi có thể; không che giấu crash hoặc lỗi ABI.
- Đo hiệu năng toàn bộ đường đi, gồm chuyển dữ liệu, chuyển biên, đồng bộ và chi phí quản lý bộ nhớ.
- Kiểm thử trên từng nền tảng và kiến trúc thực sự được triển khai; một build chạy được trên máy phát triển chưa bảo đảm tương thích production.

## Ghi nhớ

JVM là môi trường thực thi Java, còn thư viện native chạy trong cùng tiến trình và tương tác với hệ điều hành qua ABI cùng các API nền tảng. JNI cho khả năng tích hợp sâu; JNA giúp ánh xạ hàm native thuận tiện; FFM cung cấp API chuẩn hiện đại để gọi hàm và quản lý bộ nhớ ngoài heap. Dù dùng cách nào, ứng dụng vẫn phải chịu trách nhiệm về kiểu dữ liệu, symbol, quyền sở hữu bộ nhớ, vòng đời luồng và tài nguyên.

Khi sự cố xuất hiện tại ranh giới native, hãy xác định nó nằm ở bước nạp thư viện, tìm symbol, truyền dữ liệu, thực thi native hay callback. Kết hợp log JVM với crash report, native debugger và số liệu hệ điều hành sẽ giúp tìm đúng thành phần gây lỗi.
