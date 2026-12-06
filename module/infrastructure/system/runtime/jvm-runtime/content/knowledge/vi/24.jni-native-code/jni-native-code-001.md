# JNI là gì và ranh giới giữa mã Java với mã máy ngoài JVM

Java được thiết kế để chạy bytecode trong JVM, nơi runtime quản lý class, object, thread và bộ nhớ heap. Tuy nhiên, một ứng dụng đôi khi cần gọi thư viện C/C++ có sẵn, truy cập API của hệ điều hành, dùng driver hoặc tích hợp một thành phần native được tối ưu cho phần cứng. Java Native Interface (JNI) là giao diện chuẩn cho phép mã Java và mã native trao đổi với nhau trong cùng tiến trình.

JNI tạo ra một ranh giới kỹ thuật giữa hai môi trường thực thi. Phía Java dùng kiểu dữ liệu, object reference, exception và garbage collector của JVM. Phía native dùng kiểu dữ liệu, con trỏ, cấp phát bộ nhớ và quy tắc vòng đời của C/C++ cùng hệ điều hành. Khi vượt qua ranh giới này, lập trình viên phải quản lý đúng reference, buffer, thread và exception. Một lỗi native như ghi vượt buffer hoặc dùng con trỏ đã giải phóng có thể làm hỏng toàn bộ tiến trình JVM.

Bài học thuộc chương JNI và mã native của module RUNTIME_JVM_RUNTIME. Nội dung giới thiệu vai trò của JNI, đường đi từ lời gọi Java đến mã máy native, cách khai báo và liên kết native method, kiểu dữ liệu JNI, trách nhiệm của JNIEnv/JavaVM, vòng đời object và thread, cùng các chi phí và rủi ro khi vượt ranh giới runtime.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích JNI là gì và vì sao JVM cần một giao diện gọi mã native.
- Phân biệt bytecode Java, mã máy JIT và mã máy của thư viện native.
- Mô tả luồng gọi Java sang native và native gọi ngược Java.
- Khai báo native method và nạp thư viện bằng System.loadLibrary.
- Hiểu vai trò của JNIEnv, JavaVM và các kiểu dữ liệu JNI.
- Giải thích local/global reference, pending exception và thread attachment.
- Nhận diện những trách nhiệm bộ nhớ không còn được garbage collector quản lý tự động.
- Biết cách tạo header JNI và biên dịch thư viện native ở mức cơ bản.
- Đánh giá khi nào JNI phù hợp và khi nào nên cân nhắc API khác.

## 1. JNI là gì?

JNI là một đặc tả giao diện lập trình cho phép mã Java chạy trong JVM gọi hàm được viết bằng ngôn ngữ native như C hoặc C++, đồng thời cho phép mã native tương tác ngược với JVM. JNI định nghĩa cách biểu diễn kiểu dữ liệu, truyền object reference, gọi method Java, truy cập field, xử lý exception và gắn thread native vào JVM.

JNI không phải là một JVM khác và cũng không phải một tiến trình phụ. Trong cách tích hợp thông thường, thư viện native được nạp vào cùng tiến trình với JVM. Mã Java và mã native chia sẻ không gian địa chỉ của tiến trình, nhưng tuân theo hai mô hình quản lý tài nguyên khác nhau.

### 1.1. Vì sao cần JNI?

Các lý do phổ biến:

- Tái sử dụng thư viện C/C++ đã được kiểm chứng hoặc đang được nhiều hệ thống dùng.
- Gọi API hệ điều hành hoặc driver chưa có API Java phù hợp.
- Tích hợp thiết bị, codec, thư viện đồ họa, xử lý âm thanh hoặc xử lý tín hiệu.
- Kết nối với phần mềm cũ có giao diện native.
- Dùng một thư viện chuyên dụng có thuật toán hoặc phần cứng native.
- Thực hiện một đoạn tính toán native sau khi đã đo và chứng minh có lợi ích.

Không nên dùng JNI chỉ vì cho rằng C/C++ luôn nhanh hơn Java. JVM có JIT compiler, tối ưu hóa runtime và garbage collector. Một lời gọi JNI có chi phí chuyển ranh giới, có thể phải chuyển đổi hoặc sao chép dữ liệu, và có thể làm giảm khả năng tối ưu của JIT. Chỉ nên chuyển phần việc sang native khi có yêu cầu tích hợp hoặc số liệu đo chứng minh lợi ích.

### 1.2. JNI không phải sandbox

Native library chạy trong cùng tiến trình với JVM và thường có quyền truy cập bộ nhớ của tiến trình theo quyền của process. Một lỗi ghi sai địa chỉ có thể phá hỏng heap native, dữ liệu JVM hoặc cấu trúc runtime. Native code cũng có thể gọi system call, mở file, tạo socket hoặc tiêu thụ tài nguyên hệ điều hành.

Vì vậy:

- JNI không cô lập lỗi native khỏi JVM.
- JVM không thể tự động thu hồi mọi vùng nhớ do C/C++ cấp phát.
- Java exception không thể bắt mọi native crash.
- Native code có thể làm hỏng dữ liệu mà JVM không biết.
- Thư viện native cần được quản lý như một thành phần có quyền và rủi ro của tiến trình.

Nếu cần cô lập crash hoặc giới hạn quyền của thư viện không đáng tin cậy, hãy cân nhắc chạy nó trong một process/service riêng và giao tiếp qua IPC hoặc network protocol.

## 2. Ranh giới giữa Java, JVM và mã máy native

Trong JVM, mã Java thường được biên dịch thành bytecode trong file class. JVM xác minh và thực thi bytecode bằng interpreter hoặc JIT-compiled machine code. JNI cho phép JVM chuyển điều khiển sang một hàm native trong thư viện đã nạp.

~~~text
Java source
    |
    v
javac
    |
    v
Java bytecode (.class)
    |
    v
JVM execution
    |
    +---- interpreter / JIT-compiled code
    |
    +---- Java method gọi native method
                 |
                 v
             JNI bridge
                 |
                 v
          Native shared library
             C / C++ machine code
                 |
                 v
       OS API, CPU, files, sockets, devices
~~~

JIT-compiled code và native library đều là mã máy chạy trên CPU, nhưng nguồn gốc và hợp đồng runtime khác nhau:

| Khía cạnh | Java/JIT code | JNI native code |
|---|---|---|
| Đầu vào | Bytecode Java | Native binary đã biên dịch cho OS/CPU/ABI |
| Thực thi | Do JVM quản lý | Do CPU thực thi trong process |
| Kiểu dữ liệu | Kiểu Java và object reference | Kiểu C/C++ cùng kiểu JNI |
| Bộ nhớ object | Heap do JVM/GC quản lý | Có thể dùng JNI reference hoặc native allocation |
| Exception | Java exception | Native error/exception và pending Java exception |
| An toàn bộ nhớ | Có kiểm tra ở mức Java/JVM | Con trỏ native có thể truy cập sai vùng nhớ |
| Tính di động | Bytecode thường chạy trên JVM tương thích | Binary phụ thuộc OS, kiến trúc và ABI |

### 2.1. JVM vẫn quản lý tiến trình

Khi native method được gọi, JVM không biến mất. JVM vẫn sở hữu thread, heap, class metadata, GC và các runtime structures. Thread đang thực thi native method vẫn là thread của tiến trình JVM; khi native method trả về, luồng điều khiển có thể tiếp tục ở Java caller.

Native code không được tự ý thay đổi cấu trúc nội bộ của JVM hoặc ghi trực tiếp vào object layout. Hãy dùng JNI API được đặc tả để truy cập object, field, method và exception.

### 2.2. JNI là một ABI/API boundary

JNI định nghĩa chữ ký hàm, kiểu dữ liệu và quy tắc gọi ở ranh giới Java/native. Thư viện native còn phải phù hợp với:

- Hệ điều hành đích.
- Kiến trúc CPU, chẳng hạn x86-64 hoặc ARM64.
- ABI và calling convention của nền tảng.
- JDK/JVM implementation và JNI version được hỗ trợ.
- Các dependency native khác của thư viện.

Một file thư viện biên dịch cho Linux không thể được nạp trực tiếp như DLL trên Windows. Binary sai kiến trúc hoặc sai ABI có thể khiến việc nạp thư viện thất bại trước khi native method được gọi.

## 3. Hai chiều giao tiếp

JNI hỗ trợ cả hai hướng.

### 3.1. Java gọi native

Đây là luồng phổ biến:

1. Java khai báo một method có từ khóa native.
2. JVM nạp thư viện native.
3. JVM liên kết native method với hàm trong thư viện.
4. Java code gọi method như gọi một method bình thường.
5. JVM chuyển điều khiển sang hàm native và truyền JNIEnv cùng các tham số.
6. Hàm native thực hiện công việc rồi trả kết quả hoặc đặt pending exception.
7. JVM tiếp tục thực thi Java caller.

### 3.2. Native gọi ngược Java

Native code có thể dùng JNI để:

- Tìm class.
- Lấy method ID hoặc field ID.
- Gọi instance/static method.
- Đọc hoặc ghi field.
- Tạo object và array.
- Tạo Java exception.

Ví dụ, thư viện native có thể nhận callback object từ Java, lưu global reference có vòng đời được quản lý, rồi gọi một method callback khi hoàn tất công việc. Cách làm này cần xử lý thread attachment và reference lifetime chính xác.

### 3.3. Native tạo JVM: Invocation API

JNI còn định nghĩa Invocation API để một ứng dụng native khởi tạo hoặc kết nối với JVM, sau đó gọi Java code. Đây là chiều tích hợp ngược: chương trình C/C++ đóng vai trò host và nhúng JVM vào process.

Các thao tác ở mức khái niệm gồm:

- Tạo JVM với cấu hình và classpath/options.
- Lấy JavaVM handle.
- Attach native thread nếu thread cần gọi Java.
- Gọi Java method qua JNI.
- Detach thread và hủy JVM khi vòng đời host kết thúc.

Không phải mọi ứng dụng đều cần Invocation API. Phần lớn ứng dụng Java thông thường chỉ nạp native library và gọi native method.

## 4. Khai báo native method trong Java

Một native method được khai báo bằng từ khóa native và không có thân method Java:

~~~java
package com.example.nativecode;

public final class NativeMath {
    static {
        System.loadLibrary("nativemath");
    }

    public native int add(int left, int right);

    public static native long checksum(byte[] data);
}
~~~

Trong ví dụ:

- add là instance native method, vì vậy hàm native nhận object reference đại diện cho this.
- checksum là static native method, vì vậy hàm native nhận jclass đại diện cho class.
- System.loadLibrary yêu cầu JVM nạp thư viện theo tên logic, không ghi phần prefix/suffix phụ thuộc nền tảng.

Ví dụ tên thư viện theo nền tảng thường gặp:

| Hệ điều hành | Tên file ví dụ | Tên truyền cho loadLibrary |
|---|---|---|
| Linux | libnativemath.so | nativemath |
| macOS | libnativemath.dylib | nativemath |
| Windows | nativemath.dll | nativemath |

Tên và vị trí thực tế còn phụ thuộc toolchain, cấu hình đóng gói và library search path.

### 4.1. System.loadLibrary và System.load

System.loadLibrary nhận tên thư viện logic, không có đường dẫn tuyệt đối và thường không cần phần mở rộng. JVM tìm thư viện theo cơ chế tìm kiếm của runtime và nền tảng, có thể liên quan java.library.path hoặc cơ chế loader của OS.

System.load nhận đường dẫn tuyệt đối đến file thư viện:

~~~java
System.load("/opt/myapp/native/libnativemath.so");
~~~

Không truyền một đường dẫn tương đối tùy ý cho System.load. Nếu ứng dụng cần kiểm soát chính xác artifact được nạp, dùng đường dẫn đã xác minh và bảo đảm quyền truy cập phù hợp.

### 4.2. Nạp thư viện một lần và vòng đời class loader

Thư viện native được gắn với class loader đã nạp nó theo quy tắc của JVM. Một native library thường không thể được nạp lại đồng thời bởi một class loader khác theo cách tùy ý; việc nạp trùng có thể dẫn đến UnsatisfiedLinkError.

Trong ứng dụng dùng plugin hoặc nhiều class loader, cần thiết kế nơi sở hữu native library rõ ràng. Không nên để nhiều module độc lập cùng cố nạp một file native mà không thống nhất vòng đời.

## 5. Tạo header JNI và liên kết hàm native

JDK cung cấp javac để biên dịch Java và sinh header C/C++ cho native method.

### 5.1. Sinh header bằng javac -h

Với cấu trúc ví dụ:

~~~text
src/
  com/example/nativecode/NativeMath.java
native/
out/
~~~

Có thể chạy:

~~~bash
javac -h native -d out src/com/example/nativecode/NativeMath.java
~~~

Tùy chọn -h tạo header JNI trong thư mục native. Header mô tả tên hàm, tham số và kiểu trả về để mã C/C++ triển khai đúng chữ ký.

Nên dùng header được sinh từ class thực tế thay vì tự đoán tên hàm, đặc biệt khi method có overload hoặc package/class name phức tạp.

### 5.2. Cài đặt bằng C

Một triển khai đơn giản:

~~~c
#include "com_example_nativecode_NativeMath.h"

JNIEXPORT jint JNICALL
Java_com_example_nativecode_NativeMath_add(
        JNIEnv *env,
        jobject self,
        jint left,
        jint right) {
    return left + right;
}
~~~

Các thành phần:

- JNIEXPORT: macro export symbol theo quy ước của JNI/platform.
- JNICALL: calling convention theo nền tảng.
- jint: kiểu số nguyên JNI tương ứng với Java int.
- JNIEnv*: bảng hàm JNI gắn với thread hiện tại.
- jobject: reference tới instance this.

Với static native method, tham số thứ hai thường là jclass thay cho jobject.

### 5.3. Overload và tên native symbol

Khi có overload, tên symbol mặc định phải mã hóa thêm chữ ký tham số để phân biệt. Quy tắc mangling có thể phức tạp với package, class, array và kiểu object. Dùng header do javac -h sinh để tránh sai tên.

Một cách khác là đăng ký hàm tường minh bằng RegisterNatives trong JNI_OnLoad. Cách này ánh xạ tên method và descriptor JNI đến function pointer, giúp tránh phụ thuộc vào tên symbol được mangling theo quy tắc mặc định.

### 5.4. Biên dịch thư viện

Ví dụ trên Linux với GCC:

~~~bash
gcc -fPIC \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -shared \
  -o libnativemath.so \
  native/nativemath.c
~~~

Đường dẫn include phụ thuộc JAVA_HOME và nền tảng. Trên macOS, thư mục platform header thường là darwin; trên Windows là win32 và toolchain có thể là MSVC. Cờ compiler và cách xuất symbol cần theo toolchain.

Sau khi biên dịch, chạy ứng dụng với thư viện nằm trong đường tìm kiếm:

~~~bash
java -Djava.library.path=./native -cp out \
  com.example.nativecode.Main
~~~

Ví dụ này chỉ là luồng tối thiểu. Dự án thật thường cần build system như CMake, Make, Maven/Gradle integration hoặc pipeline native riêng để quản lý nhiều kiến trúc và dependency.

## 6. Kiểu dữ liệu ở ranh giới JNI

JNI không dùng trực tiếp mọi kiểu C/C++ tùy ý. Nó định nghĩa kiểu dữ liệu riêng để tạo hợp đồng ổn định giữa Java và native code.

| Java type | JNI type thường dùng |
|---|---|
| boolean | jboolean |
| byte | jbyte |
| char | jchar |
| short | jshort |
| int | jint |
| long | jlong |
| float | jfloat |
| double | jdouble |
| Object | jobject |
| Class | jclass |
| String | jstring |
| Array | jarray và các kiểu array chuyên biệt |
| Throwable | jobject/jthrowable |

Không tự thay jint bằng một kiểu C có kích thước không bảo đảm tương ứng. Dùng kiểu JNI được khai báo trong jni.h.

### 6.1. Primitive và reference

Primitive value thường được truyền theo giá trị. Object, string và array được truyền qua JNI reference. Reference không phải địa chỉ C/C++ có thể dereference trực tiếp.

Muốn truy cập object, native code phải gọi JNI function tương ứng, ví dụ GetObjectClass, GetFieldID, GetIntField hoặc CallObjectMethod.

### 6.2. String và modified UTF-8

JNI có các hàm như GetStringChars và GetStringUTFChars để truy cập nội dung jstring. GetStringUTFChars trả về modified UTF-8 theo đặc tả JNI, không phải lúc nào cũng giống UTF-8 chuẩn trong mọi trường hợp Unicode.

Nếu nhận pointer từ GetStringUTFChars, phải gọi ReleaseStringUTFChars đúng object và pointer khi hoàn tất. Không giữ pointer sau khi release.

### 6.3. Array và khả năng copy

Các hàm như GetIntArrayElements có thể trả về pointer trực tiếp hoặc một bản copy tùy JVM. Native code không nên giả định lúc nào cũng là con trỏ trực tiếp đến heap.

Khi hoàn tất, phải gọi ReleaseIntArrayElements theo đúng mode:

- 0: copy dữ liệu về nếu cần và giải phóng/cancel vùng truy cập theo hợp đồng.
- JNI_ABORT: không copy thay đổi về Java array.
- JNI_COMMIT: commit dữ liệu nhưng giữ vùng truy cập để có thể tiếp tục dùng cho đến lần release phù hợp.

Quy tắc chính xác cần theo JNI specification và API được gọi. Không giữ pointer sau khi release.

### 6.4. Direct ByteBuffer

Direct ByteBuffer có thể cung cấp vùng nhớ native phù hợp cho trao đổi dữ liệu với thư viện native. JNI có thể dùng GetDirectBufferAddress và GetDirectBufferCapacity để lấy địa chỉ và capacity khi buffer hỗ trợ direct access.

Native code cần bảo đảm:

- Buffer còn sống trong toàn bộ thời gian pointer được dùng.
- Offset và length nằm trong capacity.
- Không truy cập sau khi vòng đời buffer kết thúc.
- Đồng bộ truy cập nếu Java và native cùng đọc/ghi.

Direct buffer có thể giảm một số lần copy trong đường I/O, nhưng không tự động làm mọi JNI call nhanh hơn và vẫn tiêu thụ native memory.

## 7. JNIEnv và JavaVM

Hai kiểu dữ liệu quan trọng nhất trong JNI là JNIEnv và JavaVM.

### 7.1. JNIEnv

JNIEnv là giao diện các hàm JNI mà native code dùng để tương tác với JVM. Nó gắn với thread hiện tại. Không lưu một JNIEnv* rồi dùng từ thread khác.

Native method được JVM gọi sẽ nhận JNIEnv* làm tham số đầu tiên. Nếu native code tạo thread riêng và thread đó cần gọi JNI, nó phải attach thread vào JVM để lấy JNIEnv phù hợp cho thread đó.

### 7.2. JavaVM

JavaVM là handle đại diện cho JVM instance. Native code có thể giữ JavaVM* để attach/detach thread và thực hiện các thao tác ở mức JVM.

Khác với JNIEnv, JavaVM handle có thể được chia sẻ giữa các thread theo hợp đồng JNI. Mỗi thread cần lấy JNIEnv riêng bằng GetEnv hoặc AttachCurrentThread.

### 7.3. Mẫu lấy JNIEnv trên native thread

Ví dụ khái niệm:

~~~c
JNIEnv *env = NULL;
jint result = (*javaVm)->GetEnv(
        javaVm,
        (void **)&env,
        JNI_VERSION_1_8);

if (result == JNI_EDETACHED) {
    result = (*javaVm)->AttachCurrentThread(
            javaVm,
            (void **)&env,
            NULL);
    /* Ghi nhận thread đã được attach bởi đoạn code này. */
}

if (result == JNI_OK) {
    /* Dùng env trên chính thread hiện tại. */
}
~~~

Đây là ví dụ minh họa cho quy trình, không phải hàm hoàn chỉnh để copy vào production. Chữ ký và kiểu tham số cụ thể cần đối chiếu header JNI của JDK/toolchain đang dùng.

Khi native-created thread kết thúc, nếu chính code đó đã attach thread thì cần detach trước khi thread exit. Không detach một Java thread đang được JVM quản lý theo cách tùy tiện.

## 8. Reference và vòng đời object

Java object được garbage collector quản lý, nhưng native code không được giữ một raw pointer đến object Java. JNI cung cấp reference handle với các loại và vòng đời khác nhau.

### 8.1. Local reference

Local reference thường tồn tại trong phạm vi native method invocation hiện tại. Khi native method trả về, JVM có thể giải phóng các local reference được tạo trong invocation đó.

Local reference phù hợp cho thao tác ngắn trong một lần gọi JNI. Trong vòng lặp native dài tạo nhiều object, cần giải phóng local reference hoặc dùng local frame để tránh tích lũy quá nhiều reference.

### 8.2. Global reference

Global reference tồn tại qua nhiều native call và có thể được giữ để dùng về sau. Nó giữ object reachable đối với GC cho đến khi native code gọi DeleteGlobalRef.

Nếu quên xóa global reference, object Java có thể không được thu hồi, gây retention hoặc memory leak.

### 8.3. Weak global reference

Weak global reference không giữ object sống theo cách global reference thông thường. Object vẫn có thể bị GC thu hồi; native code cần kiểm tra reference còn trỏ đến object hợp lệ bằng IsSameObject hoặc tạo local reference phù hợp trước khi dùng.

### 8.4. Local frame

JNI có PushLocalFrame và PopLocalFrame để quản lý nhóm local reference trong một vùng thao tác. Đây là cách hữu ích khi native code lặp qua nhiều object:

~~~c
if ((*env)->PushLocalFrame(env, 32) < 0) {
    return; /* Exception có thể đang pending. */
}

/* Tạo và sử dụng các local reference trong frame. */

(*env)->PopLocalFrame(env, NULL);
~~~

Nếu cần giữ một object sau khi pop frame, có thể truyền reference cần giữ vào PopLocalFrame theo đúng API. Hãy kiểm tra pending exception khi PushLocalFrame thất bại.

### 8.5. Không dereference jobject như con trỏ C

jobject và các kiểu reference JNI là handle do JVM quản lý. Không ép kiểu chúng thành struct nội bộ hoặc truy cập field bằng offset tự đoán. Dùng JNI API để lấy field/method hoặc chuyển dữ liệu sang native buffer có ownership rõ ràng.

## 9. Exception qua ranh giới JNI

Java exception và lỗi C/C++ không tự động chuyển thành nhau. JNI định nghĩa pending exception để native code báo một Java exception cho caller.

### 9.1. Đặt Java exception từ native code

Ví dụ:

~~~c
if (length < 0) {
    jclass exClass = (*env)->FindClass(
            env, "java/lang/IllegalArgumentException");
    if (exClass != NULL) {
        (*env)->ThrowNew(
                env, exClass, "length must be non-negative");
    }
    return;
}
~~~

Sau khi Throw hoặc ThrowNew thành công, exception ở trạng thái pending. Native code thường cần dừng luồng xử lý hiện tại và trả về để JVM ném exception ở phía Java.

### 9.2. Kiểm tra pending exception

JNI function có thể làm phát sinh Java exception. Native code cần kiểm tra:

~~~c
if ((*env)->ExceptionCheck(env)) {
    return;
}
~~~

Không tiếp tục gọi tùy tiện các JNI function trong khi exception đang pending. Chỉ một số hàm JNI được phép dùng trong trạng thái này, ví dụ kiểm tra hoặc mô tả exception, xóa exception khi thiết kế yêu cầu xử lý rõ ràng.

### 9.3. Lỗi native không phải Java exception

Segmentation fault, stack corruption, abort hoặc access violation không tự biến thành Java exception có thể catch. Chúng có thể khiến tiến trình JVM crash. Không dùng try/catch Java như cơ chế bảo vệ mọi lỗi từ native library.

Native code cần kiểm tra đầu vào, kích thước buffer, null pointer, trạng thái handle và kết quả API của hệ điều hành. Với lỗi có thể phục hồi, hãy chuyển thành mã lỗi hoặc Java exception theo một hợp đồng được định nghĩa.

## 10. Thread và đồng bộ ở ranh giới

Java thread gọi native method vẫn là thread đang thực thi trong JVM. Native library có thể tạo thêm thread riêng hoặc dùng thread pool native.

### 10.1. Native-created thread

Thread do native code tạo không tự động có JNIEnv. Nếu cần gọi Java, thread phải attach vào JVM trước. Khi không còn cần tương tác JNI, thread cần detach theo đúng vòng đời.

Các lỗi phổ biến:

- Dùng JNIEnv của thread A trong thread B.
- Native thread gọi JNI trước khi attach.
- Quên detach native-created thread.
- Giữ global reference cho callback mà không xóa.
- JVM bắt đầu shutdown trong khi native thread vẫn gọi JNI.

### 10.2. Đồng bộ giữa Java và native

Nếu Java và native code cùng truy cập một vùng dữ liệu, cần xác định ownership và memory visibility. Không giả định rằng việc gọi qua JNI tự động giải quyết mọi data race.

Các lựa chọn:

- Chỉ một phía sở hữu và thay đổi dữ liệu tại một thời điểm.
- Dùng Java lock hoặc native mutex với thứ tự lock rõ ràng.
- Copy dữ liệu qua buffer thay vì chia sẻ mutable memory.
- Định nghĩa protocol chuyển trạng thái và lifetime.

Tránh gọi callback Java khi đang giữ native mutex nếu callback có thể quay lại cùng thư viện hoặc lấy lock theo thứ tự ngược. Điều này có thể tạo deadlock.

### 10.3. Native thread và shutdown

JVM shutdown không bảo đảm mọi native-created thread tự kết thúc theo mong muốn của ứng dụng. Thiết kế thư viện cần có cơ chế stop, interrupt/cancel, join và release tài nguyên. Native thread không được tiếp tục gọi JNI sau khi JVM đã bị hủy.

## 11. Bộ nhớ: GC không quản lý mọi thứ

Đây là khác biệt quan trọng nhất khi tích hợp JNI.

### 11.1. Java heap và native memory

Java object trên heap được JVM quản lý và có thể được GC thu hồi khi không còn reachable. Nhưng vùng nhớ do C/C++ cấp phát bằng malloc/new hoặc allocator riêng phải được giải phóng theo hợp đồng native.

Ví dụ:

~~~c
void *buffer = malloc(size);
if (buffer == NULL) {
    /* Chuyển lỗi phù hợp về Java. */
    return;
}

/* Dùng buffer. */

free(buffer);
~~~

Nếu một nhánh lỗi return trước free, native memory có thể bị leak dù Java heap ổn định.

### 11.2. Ownership phải rõ ràng

Với mỗi native handle hoặc buffer, hãy ghi rõ:

- Ai cấp phát?
- Ai sở hữu?
- Ai được phép đọc/ghi?
- Ai giải phóng?
- Khi nào handle mất hiệu lực?
- Nếu Java exception hoặc native error xảy ra giữa chừng thì cleanup ra sao?

Một API tốt nên làm ownership rõ trong tên hàm và hợp đồng, ví dụ create/close hoặc acquire/release.

### 11.3. Pointer lifetime

Không giữ pointer lấy từ JNI array/string sau khi release. Không giữ địa chỉ của direct buffer sau khi Java buffer có thể bị thu hồi hoặc vùng native backing memory hết hiệu lực. Nếu native operation chạy bất đồng bộ, phải giữ object/reference hoặc dùng native buffer ownership riêng cho đến khi operation hoàn tất.

### 11.4. NMT và giới hạn quan sát

HotSpot Native Memory Tracking (NMT) có thể phân loại một phần native memory mà JVM theo dõi. Nó không nhất thiết nhìn thấy mọi malloc/new do JNI library tự quản lý.

Khi RSS tăng nhưng Java heap không tăng:

- Xem NMT summary/diff.
- Xem direct buffer pool.
- Kiểm tra số thread và stack size.
- Kiểm tra native library allocator.
- Xem memory mapping và RSS/PSS từ OS.

Không kết luận không có native leak chỉ vì NMT không báo tăng.

## 12. Chi phí và tác động hiệu năng của JNI

JNI hữu ích nhưng có chi phí. Mức chi phí phụ thuộc số lần vượt ranh giới, loại tham số, dữ liệu được copy, API được gọi và JVM implementation.

### 12.1. Crossing overhead

Một lời gọi native có thể cần chuyển trạng thái thread, kiểm tra runtime, xử lý reference và tuân theo calling convention. Một lời gọi nhỏ lặp hàng triệu lần có thể tốn hơn việc thực hiện phép tính trực tiếp trong Java.

Nếu công việc có thể gom thành batch, hãy cân nhắc truyền một mảng/buffer lớn cho một native call thay vì gọi JNI cho từng phần tử.

### 12.2. Copy và pinning

JNI array/string API có thể copy dữ liệu hoặc pin vùng nhớ tùy JVM. Copy làm tăng memory bandwidth và allocation; pinning hoặc critical access kéo dài có thể ảnh hưởng GC.

Không giả định API luôn zero-copy. Đo trên đúng JDK và workload.

### 12.3. JIT optimization boundary

Lời gọi native là một ranh giới mà JIT không thể tối ưu như một method Java thông thường. JVM không biết đầy đủ semantics bên trong thư viện native. Điều đó có thể hạn chế inline và một số tối ưu liên phương thức.

Không có nghĩa mọi native call đều chậm; một thư viện native có thể thực hiện khối lượng tính toán lớn rất hiệu quả. Cần đo end-to-end, gồm chi phí chuyển dữ liệu và đồng bộ.

### 12.4. Đo thay vì phỏng đoán

So sánh:

- Java-only implementation.
- JNI implementation với cùng input/output.
- Số lần gọi native.
- Kích thước batch và số byte truyền.
- CPU time, allocation rate và GC time.
- Latency p50/p95/p99.
- Native memory và RSS.

Benchmark phải dùng dữ liệu và concurrency đại diện. Microbenchmark một hàm nhỏ có thể không phản ánh overhead của service thực tế.

## 13. Lỗi thường gặp ở ranh giới Java/native

| Lỗi | Hậu quả có thể gặp | Cách phòng tránh |
|---|---|---|
| Dùng sai JNI signature | UnsatisfiedLinkError hoặc lỗi liên kết | Sinh header bằng javac -h |
| Nạp sai thư viện/kiến trúc | Load failure | Kiểm tra OS, architecture, ABI và dependency |
| Dùng JNIEnv trên thread khác | Hành vi không hợp lệ hoặc crash | Lấy JNIEnv riêng cho từng thread |
| Quên DeleteGlobalRef | Java object bị giữ sống | Quản lý lifecycle và cleanup |
| Dùng pointer sau Release | Use-after-free hoặc dữ liệu hỏng | Ràng buộc pointer lifetime |
| Quên free native allocation | Native memory leak | Ownership rõ và cleanup mọi nhánh |
| Bỏ qua pending exception | Lỗi JNI khó chẩn đoán | ExceptionCheck và trả về đúng |
| Gọi callback khi giữ mutex | Deadlock/reentrancy | Tránh callback trong critical section |
| Buffer length/offset sai | Out-of-bounds access | Kiểm tra capacity và integer overflow |
| Native thread không detach | Rò rỉ thread/resource | Attach/detach theo vòng đời |

## 14. JNI và các lựa chọn tích hợp khác

JNI không phải lựa chọn duy nhất để gọi mã native từ Java.

### 14.1. Java Native Access (JNA)

JNA là thư viện bên thứ ba cung cấp cách gọi native library dựa trên khai báo Java, thường giảm lượng mã JNI C/C++ phải viết. Nó vẫn cần native library đúng nền tảng và có chi phí mapping/call. JNA không loại bỏ rủi ro native memory hoặc ABI.

### 14.2. Foreign Function & Memory API

Foreign Function & Memory API (FFM) cung cấp cách Java tương tác với native function và memory mà không cần viết JNI wrapper truyền thống cho nhiều trường hợp. API này được chuẩn hóa trong Java 22. Cần kiểm tra phiên bản JDK, quyền truy cập native và giới hạn API theo runtime đang dùng.

FFM có thể phù hợp với tích hợp C library mới, đặc biệt khi muốn quản lý native memory bằng abstraction của Java. Nó không tự động thay thế JNI trong mọi ứng dụng, nhất là khi đã có thư viện JNI lâu đời hoặc cần callback/integration đặc thù.

### 14.3. Chạy native code trong process riêng

Nếu thư viện native không ổn định, có yêu cầu cô lập crash hoặc cần giới hạn quyền, có thể chạy nó trong process/service riêng và giao tiếp qua IPC, socket hoặc message protocol.

Đánh đổi:

- Có thêm serialization và network/IPC overhead.
- Có thể restart native worker mà không restart JVM.
- Có ranh giới bảo mật và failure isolation rõ hơn.
- Cần quản lý timeout, retry, protocol version và backpressure.

### 14.4. Cách chọn

| Nhu cầu | Hướng có thể cân nhắc |
|---|---|
| Đã có JNI library ổn định và cần tương thích | Tiếp tục JNI |
| Gọi C API đơn giản, muốn ít wrapper native | JNA hoặc FFM |
| Tích hợp native mới trên JDK hỗ trợ | Đánh giá FFM |
| Cần cách ly crash hoặc native code không tin cậy | Process/service riêng |
| Chỉ cần hiệu năng cao | Đo Java/JIT trước; không mặc định phải dùng native |

## 15. Quy trình tối thiểu khi thêm một JNI integration

1. Xác định lý do cần native và tiêu chí thành công.
2. Xác định OS, CPU architecture, ABI và JDK hỗ trợ.
3. Thiết kế Java API cùng ownership của object/buffer/handle.
4. Khai báo native method và sinh header bằng javac -h.
5. Cài đặt hàm C/C++ dùng đúng kiểu JNI.
6. Xử lý reference, pending exception, thread và memory lifetime.
7. Biên dịch thư viện cho từng nền tảng đích.
8. Nạp thư viện và xác nhận linkage.
9. Viết test cho input biên, lỗi, concurrency và shutdown.
10. Chạy với -Xcheck:jni trong môi trường kiểm thử phù hợp.
11. Đo hiệu năng và memory footprint end-to-end.
12. Chuẩn bị log, fatal error file và quy trình chẩn đoán native.

## 16. Ví dụ hoàn chỉnh ở mức tối thiểu

### 16.1. Java class

~~~java
package com.example.nativecode;

public final class NativeMath {
    static {
        System.loadLibrary("nativemath");
    }

    public native int add(int left, int right);
}
~~~

### 16.2. Sinh header

~~~bash
javac -h native -d out src/com/example/nativecode/NativeMath.java
~~~

Header được sinh sẽ chứa khai báo hàm với tên và chữ ký tương ứng.

### 16.3. C implementation

~~~c
#include "com_example_nativecode_NativeMath.h"

JNIEXPORT jint JNICALL
Java_com_example_nativecode_NativeMath_add(
        JNIEnv *env,
        jobject self,
        jint left,
        jint right) {
    return left + right;
}
~~~

### 16.4. Build và chạy

Trên Linux, ví dụ:

~~~bash
gcc -fPIC \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -shared \
  -o native/libnativemath.so \
  native/nativemath.c

java -Djava.library.path=native \
  -cp out com.example.nativecode.Main
~~~

Ứng dụng Main có thể tạo NativeMath và gọi add. Nếu JVM không tìm thấy file thư viện hoặc symbol không khớp, lỗi có thể là UnsatisfiedLinkError. Nếu thư viện được nạp nhưng hàm có implementation sai, lỗi có thể xuất hiện khi gọi method.

Ví dụ chỉ minh họa đường đi cơ bản. Production code cần xử lý overflow theo yêu cầu nghiệp vụ, kiểm tra lỗi, build nhiều nền tảng, quản lý version và kiểm thử concurrency.

## 17. Những nhầm lẫn thường gặp

1. **“JNI tạo một process riêng.”** Không đúng. Thư viện JNI thông thường chạy trong cùng process với JVM.
2. **“JVM bảo vệ native code khỏi truy cập bộ nhớ sai.”** Không đúng. Native pointer sai có thể làm crash hoặc phá hỏng dữ liệu tiến trình.
3. **“GC sẽ giải phóng mọi vùng nhớ do JNI tạo.”** Không đúng. Native allocation phải được giải phóng theo ownership của C/C++.
4. **“jobject là con trỏ object có thể dereference trực tiếp.”** Không đúng. Đây là reference handle; dùng JNI API để truy cập object.
5. **“JNIEnv có thể dùng chung giữa các thread.”** Không đúng. JNIEnv gắn với thread hiện tại.
6. **“Native method không có Java caller stack.”** Không đúng. JVM vẫn có thể hiển thị Java frames xung quanh native method.
7. **“Mọi array API JNI đều zero-copy.”** Không đúng. JVM có thể copy hoặc pin tùy API và implementation.
8. **“Java try/catch bắt được SIGSEGV.”** Không đúng. Native crash thường không chuyển thành Java exception có thể catch.
9. **“Nạp thư viện thành công nghĩa mọi native method đã liên kết đúng.”** Không nhất thiết. Linkage có thể được giải quyết khi method được gọi hoặc theo cách đăng ký cụ thể.
10. **“C/C++ luôn nhanh hơn Java.”** Không đúng. JIT có thể tối ưu tốt; JNI boundary và copy có thể làm tổng thể chậm hơn.
11. **“Có thể giữ pointer sau khi release JNI array/string.”** Không đúng. Pointer không còn hợp lệ theo hợp đồng API.
12. **“Native thread có thể gọi Java mà không attach.”** Không đúng. Thread native cần attach để có JNIEnv hợp lệ.

## 18. Checklist trước khi đưa JNI vào ứng dụng

- Có lý do kỹ thuật rõ ràng để vượt ranh giới JVM.
- Đã xác định JDK, OS, CPU architecture và ABI mục tiêu.
- Java API mô tả rõ input, output, lỗi và ownership.
- Native signature khớp header do javac -h sinh hoặc RegisterNatives.
- Thư viện và dependency được đóng gói đúng nền tảng.
- Không chia sẻ JNIEnv giữa các thread.
- Local/global/weak reference có vòng đời rõ ràng.
- Pending exception được kiểm tra và xử lý đúng.
- Pointer, array, string và direct buffer không bị dùng sau release.
- Native allocation có cleanup ở mọi đường đi.
- Native-created thread được attach/detach đúng cách.
- Có test lỗi, concurrency, shutdown và input biên.
- Đã chạy kiểm tra JNI trong môi trường test phù hợp.
- Đã đo latency, throughput, allocation và native memory.
- Có log/fatal error/core dump procedure để chẩn đoán khi cần.

## Kết luận

JNI là giao diện chuẩn để Java và mã native trao đổi trong cùng tiến trình. Java gọi native method qua một chữ ký được liên kết với hàm C/C++; native code có thể dùng JNIEnv để thao tác với object, field, method và exception của JVM. JNI cũng hỗ trợ native thread attach vào JVM và cho phép một ứng dụng native nhúng JVM qua Invocation API.

Ranh giới này mang lại khả năng tái sử dụng thư viện và truy cập hệ điều hành, nhưng chuyển thêm trách nhiệm sang lập trình viên: phải quản lý JNI reference, pointer lifetime, native allocation, thread attachment, exception và đồng bộ. GC không quản lý mọi native memory, còn lỗi con trỏ có thể làm crash toàn bộ JVM. Hãy dùng JNI khi có nhu cầu tích hợp cụ thể, thiết kế ownership rõ ràng, kiểm thử trên đúng nền tảng và đo hiệu năng end-to-end trước khi triển khai.
