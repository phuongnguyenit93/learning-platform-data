# Ánh xạ phương thức native và nguyên nhân UnsatisfiedLinkError

Java có thể gọi hàm được viết bằng C, C++ hoặc ngôn ngữ native khác thông qua Java Native Interface (JNI). Khi một lớp khai báo phương thức native, JVM cần tìm được implementation tương ứng trong thư viện native đã nạp. Việc tìm implementation phụ thuộc tên lớp, tên method, chữ ký tham số, cách export symbol, cách nạp thư viện và class loader sở hữu thư viện.

UnsatisfiedLinkError xuất hiện khi JVM không thể thỏa mãn một liên kết native cần thiết. Lỗi có thể xảy ra lúc nạp thư viện hoặc lúc JVM tìm implementation cho một native method. Hai tình huống này có nguyên nhân và cách điều tra khác nhau. Chỉ thêm thư mục vào java.library.path có thể giải quyết lỗi tìm file thư viện, nhưng không sửa được symbol sai tên, ABI không tương thích hoặc dependency native bị thiếu.

Bài học thuộc chương **JNI và mã native** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cách JVM ánh xạ phương thức Java sang hàm native, cách đăng ký method tường minh và cách phân loại, chẩn đoán UnsatisfiedLinkError.

## 1. JNI nằm ở đâu trong đường gọi?

JNI là giao diện chuẩn để code Java tương tác với native code. Nó định nghĩa:

- Cách Java khai báo và gọi native method.
- Kiểu dữ liệu Java tương ứng với các kiểu JNI.
- Cách native code truy cập object, field và method Java.
- Cách quản lý reference, exception và thread state.
- Cách nạp thư viện và đăng ký implementation.

Ví dụ Java:

~~~java
package com.example;

public final class NativeMath {
    static {
        System.loadLibrary("nativemath");
    }

    public native int add(int left, int right);
}
~~~

Phương thức add không có thân Java. Khi code gọi new NativeMath().add(2, 3), JVM cần tìm hàm native được liên kết với method com.example.NativeMath.add(int, int).

Đường gọi khái quát:

~~~text
Java call site
     |
     v
Native method declaration
     |
     v
JVM native method resolution
     |
     +---- JNI symbol lookup
     |        hoặc
     +---- RegisterNatives mapping
     |
     v
Exported function trong shared library
     |
     v
Native implementation (C/C++)
~~~

JVM không tự suy ra hàm C/C++ từ tên file source. Native library phải được build cho nền tảng đích, chứa symbol hoặc registration tương ứng và có thể được dynamic linker nạp cùng các dependency của nó.

## 2. Khai báo native method và kiểu JNI

### 2.1 Từ khóa native

Một method được đánh dấu native nhưng không có body:

~~~java
public native long checksum(byte[] data);
~~~

Method vẫn là thành viên của class Java. Nó có access modifier, tham số, kiểu trả về và method descriptor như các method khác. Điểm khác biệt là phần thực thi nằm trong thư viện native.

Một class có thể chứa cả method Java và native method. Static initializer thường nạp thư viện trước khi method được gọi:

~~~java
public final class NativeCodec {
    static {
        System.loadLibrary("codec");
    }

    public native byte[] encode(byte[] input);
    public static native int nativeVersion();
}
~~~

Nếu không nạp thư viện hoặc không đăng ký implementation trước lần gọi đầu tiên, JVM có thể không tìm thấy native method.

### 2.2 Kiểu Java và kiểu JNI

JNI định nghĩa kiểu tương ứng với kiểu nguyên thủy Java:

| Java | JNI |
|---|---|
| boolean | jboolean |
| byte | jbyte |
| char | jchar |
| short | jshort |
| int | jint |
| long | jlong |
| float | jfloat |
| double | jdouble |
| void | void |
| Object/reference | jobject hoặc kiểu reference chuyên biệt |

Các kiểu như jstring, jarray, jbyteArray, jclass và jthrowable là JNI reference types. Không được giả định chúng là con trỏ trực tiếp tới cấu trúc object Java nội bộ. JNI quản lý reference handle và yêu cầu native code sử dụng API JNI để thao tác.

### 2.3 Instance method và static method

Với instance native method, hàm JNI nhận jobject đại diện cho receiver:

~~~c
JNIEXPORT jint JNICALL
Java_com_example_NativeMath_add(JNIEnv *env,
                                jobject self,
                                jint left,
                                jint right) {
    return left + right;
}
~~~

Với static native method, tham số thứ hai là jclass:

~~~java
public static native int nativeVersion();
~~~

~~~c
JNIEXPORT jint JNICALL
Java_com_example_NativeCodec_nativeVersion(JNIEnv *env,
                                           jclass declaringClass) {
    return 1;
}
~~~

Tham số đầu JNIEnv *env cung cấp các hàm JNI để truy cập object, tạo string, gọi method, quản lý reference và xử lý exception. Tham số thứ hai là object receiver hoặc class tùy method là instance hay static.

### 2.4 Quy ước export của hàm JNI

Một hàm JNI theo quy ước thường dùng:

- JNIEXPORT để export symbol phù hợp trên nền tảng.
- JNICALL để dùng calling convention được JNI định nghĩa.
- Kiểu trả về JNI tương ứng.
- Tên hàm được VM phân giải hoặc được đăng ký tường minh.
- Tham số JNIEnv * và jobject/jclass trước các tham số Java.

Nếu viết implementation bằng C++, cần tránh C++ name mangling cho symbol JNI theo tên chuẩn. Cách thường dùng là đặt prototype trong extern "C" hoặc biên dịch file JNI entry point theo quy ước C:

~~~cpp
extern "C" {
JNIEXPORT jint JNICALL
Java_com_example_NativeMath_add(JNIEnv *env,
                                jobject self,
                                jint left,
                                jint right) {
    return left + right;
}
}
~~~

Nếu compiler export tên đã bị C++ name mangling, JVM có thể không tìm thấy symbol theo tên JNI dù hàm có trong binary.

## 3. Method descriptor và tên symbol JNI

### 3.1 Descriptor mô tả chữ ký method

JVM dùng descriptor trong class file để mô tả tham số và kiểu trả về. Một số ký hiệu cơ bản:

| Descriptor | Kiểu |
|---|---|
| Z | boolean |
| B | byte |
| C | char |
| S | short |
| I | int |
| J | long |
| F | float |
| D | double |
| V | void (chỉ kiểu trả về) |
| Lpkg/Type; | Reference type |
| [T | Array của kiểu T |

Ví dụ:

~~~text
int add(int, int)
Descriptor: (II)I

long checksum(byte[])
Descriptor: ([B)J

String join(String, String)
Descriptor: (Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
~~~

Descriptor rất quan trọng khi đăng ký native method bằng RegisterNatives, khi phân tích class file hoặc khi kiểm tra overload.

### 3.2 Tên JNI theo quy tắc symbol

Với cơ chế tìm symbol truyền thống, tên hàm native được tạo từ:

~~~text
Java_<escaped-class-name>_<escaped-method-name>
~~~

Tên class dùng dạng binary name đã escape; dấu / phân tách package được đổi thành _. Tên method cũng được escape theo quy tắc JNI.

Ví dụ class com.example.NativeMath, method add có tên symbol dạng:

~~~text
Java_com_example_NativeMath_add
~~~

Tên native symbol không phải lúc nào cũng giống tên method Java. Một số ký tự được escape:

| Ký tự trong tên | Dạng escape JNI |
|---|---|
| / | _ |
| _ | _1 |
| ; | _2 |
| [ | _3 |
| Ký tự Unicode đặc biệt | _0 theo mã hex 4 chữ số |

Vì vậy, không nên tự đoán symbol khi tên class hoặc method có underscore, ký tự Unicode hay cấu trúc package phức tạp.

### 3.3 Overloaded native methods

Nếu class có nhiều native method cùng tên nhưng khác tham số, tên symbol cần phần hậu tố dài chứa thông tin kiểu tham số để phân biệt overload. Phần hậu tố được tạo từ descriptor tham số đã escape; kiểu trả về không được dùng để phân biệt overload trong Java.

Ví dụ:

~~~java
public native int parse(byte[] input);
public native int parse(String input);
~~~

Hai method cùng tên parse cần symbol dài tương ứng với tham số. Với tham số String, phần descriptor chứa Ljava/lang/String;, được escape theo quy tắc JNI.

Không nên tự viết symbol bằng cách nối chuỗi theo trí nhớ. Tên chính xác có thể lấy từ header được tạo bằng javac -h hoặc đối chiếu JNI specification.

### 3.4 Dùng javac -h tạo header

javac -h tạo header native từ source/class Java và là cách đáng tin cậy để lấy prototype cùng tên JNI:

~~~bash
javac -h native/include -d build/classes src/com/example/NativeMath.java
~~~

Header sinh ra chứa prototype có JNIEXPORT, JNICALL, kiểu JNI và tên symbol tương ứng. Dùng header này trong native build để giảm lỗi sai tên hoặc sai kiểu tham số.

Quy trình build đơn giản:

1. Viết class Java khai báo native method.
2. Chạy javac -h để sinh JNI header.
3. Include header trong file C/C++ implementation.
4. Build thành shared library đúng OS/CPU/ABI.
5. Đảm bảo library và dependency có thể được dynamic linker nạp.
6. Chạy Java process với cấu hình library path phù hợp.

## 4. Cơ chế tìm native method

JVM có hai cách chính để liên kết một native method với implementation:

1. Tìm exported JNI symbol theo tên quy ước.
2. Đăng ký function pointer tường minh bằng RegisterNatives.

### 4.1 Symbol lookup truyền thống

Khi native method chưa được đăng ký tường minh, JVM tìm implementation theo tên JNI trong các thư viện native đã được nạp phù hợp với class loader. Nếu symbol không tồn tại, sai tên hoặc không được export, lời gọi native method có thể thất bại với UnsatisfiedLinkError.

Ví dụ implementation:

~~~c
#include "com_example_NativeMath.h"

JNIEXPORT jint JNICALL
Java_com_example_NativeMath_add(JNIEnv *env,
                                jobject self,
                                jint left,
                                jint right) {
    return left + right;
}
~~~

Header do javac -h tạo ra là nguồn tham chiếu cho prototype. Nếu Java method thay đổi tham số nhưng native library không được build lại, descriptor/symbol có thể không còn khớp.

### 4.2 Dynamic registration bằng RegisterNatives

Thay vì export từng symbol theo tên dài, native library có thể đăng ký function pointer với JVM:

~~~c
static jint nativeAdd(JNIEnv *env,
                      jobject self,
                      jint left,
                      jint right) {
    return left + right;
}

static const JNINativeMethod methods[] = {
    {"add", "(II)I", (void *) nativeAdd}
};

JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM *vm, void *reserved) {
    JNIEnv *env = NULL;
    if ((*vm)->GetEnv(vm, (void **) &env, JNI_VERSION_1_8) != JNI_OK) {
        return JNI_ERR;
    }

    jclass clazz = (*env)->FindClass(env, "com/example/NativeMath");
    if (clazz == NULL) {
        return JNI_ERR;
    }

    if ((*env)->RegisterNatives(
            env,
            clazz,
            methods,
            sizeof(methods) / sizeof(methods[0])) != JNI_OK) {
        return JNI_ERR;
    }

    return JNI_VERSION_1_8;
}
~~~

Đây là ví dụ C theo JNI interface style; cần kiểm tra exception pending và xử lý reference phù hợp trong implementation thực tế. Nếu FindClass hoặc RegisterNatives thất bại, JNI call có thể để lại exception pending; JNI_OnLoad phải trả mã lỗi phù hợp.

JNINativeMethod chứa:

- Tên method Java, ví dụ add.
- Descriptor đầy đủ, ví dụ (II)I.
- Function pointer tới implementation native.

Dynamic registration hữu ích khi:

- Muốn ẩn tên function nội bộ khỏi symbol table.
- Tên class/method phức tạp hoặc được tạo bởi code generation.
- Muốn kiểm tra mapping ngay khi thư viện được nạp.
- Muốn quản lý mapping tập trung trong JNI_OnLoad.

Nó không loại bỏ yêu cầu descriptor chính xác. Sai tên hoặc descriptor khiến registration thất bại; cần kiểm tra mã trả về và exception JNI.

### 4.3 JNI_OnLoad và JNI_OnUnload

Nếu thư viện export JNI_OnLoad, JVM gọi hàm này khi thư viện được nạp. Nó thường được dùng để:

- Trả về JNI version mà thư viện yêu cầu.
- Lấy JNIEnv cho thread đang gọi.
- Tìm class và đăng ký native method.
- Khởi tạo trạng thái native cần thiết.

JNI_OnLoad phải trả về một JNI version được VM hỗ trợ. Nếu trả về version không hợp lệ hoặc quá trình khởi tạo thất bại, thao tác load có thể thất bại.

JNI_OnUnload có thể được VM gọi khi class loader sở hữu thư viện được thu hồi và thư viện được unload theo điều kiện runtime. Không được giả định callback này chạy ngay khi ứng dụng không còn gọi native method. Dọn tài nguyên quan trọng cần API lifecycle tường minh, không phụ thuộc thời điểm unload.

## 5. Nạp thư viện native

### 5.1 System.loadLibrary

System.loadLibrary nhận tên logic, không phải đường dẫn file đầy đủ:

~~~java
static {
    System.loadLibrary("nativemath");
}
~~~

JVM ánh xạ tên logic sang tên thư viện theo nền tảng. Ví dụ thường gặp:

| Nền tảng | Tên file thường gặp |
|---|---|
| Linux | libnativemath.so |
| macOS | libnativemath.dylib |
| Windows | nativemath.dll |

Dùng System.mapLibraryName("nativemath") để xem tên file được JVM mong đợi trên runtime hiện tại.

### 5.2 System.load

System.load nhận đường dẫn tuyệt đối:

~~~java
static {
    System.load("/opt/app/native/libnativemath.so");
}
~~~

Đường dẫn phải trỏ tới file native hợp lệ cho OS/architecture hiện tại. System.load không tự chuyển một tên logic sang file theo quy ước nền tảng.

Không ghép đường dẫn tương đối theo working directory một cách ngầm định. Nếu cần cấu hình thư viện theo môi trường triển khai, hãy truyền đường dẫn tuyệt đối qua config hoặc dùng cơ chế packaging rõ ràng.

### 5.3 java.library.path

java.library.path là property mà JVM dùng để tìm thư viện khi gọi System.loadLibrary theo cơ chế mặc định. Có thể kiểm tra:

~~~bash
java -XshowSettings:properties -version
~~~

Hoặc in trực tiếp:

~~~java
System.out.println(System.getProperty("java.library.path"));
~~~

Có thể đặt property lúc khởi động:

~~~bash
java -Djava.library.path=/opt/app/native -jar service.jar
~~~

Đặt property sau khi JVM đã khởi tạo class loader hoặc sau khi một lần load thất bại không nhất thiết làm cơ chế tìm thư viện được cập nhật như mong muốn. Cấu hình path nên được truyền ngay từ lúc khởi động.

### 5.4 Library path khác dependency search path của OS

Tìm được file thư viện chính không có nghĩa dynamic linker nạp được nó. Shared library có thể phụ thuộc vào các thư viện khác:

- Linux: dependency .so được dynamic linker tìm theo cơ chế như RUNPATH/RPATH, loader cache và các biến môi trường liên quan.
- macOS: dependency .dylib được xử lý theo install name, rpath và quy tắc dynamic loader.
- Windows: dependency DLL được tìm theo quy tắc loader search order và cấu hình runtime.

java.library.path giúp JVM tìm thư viện được yêu cầu; nó không thay thế dependency search path của hệ điều hành.

## 6. Class loader và quyền sở hữu native library

Native library được liên kết với class loader đã nạp nó. Điều này quan trọng trong application server, plugin framework, OSGi-like environment hoặc ứng dụng tạo nhiều class loader.

Các điểm cần lưu ý:

- Hai class loader có thể định nghĩa hai class cùng tên nhưng đó là hai class khác nhau trong JVM.
- Một native library đã được nạp bởi class loader này không thể tùy ý được nạp lại bởi class loader khác.
- Cố gắng nạp cùng một native library qua class loader khác có thể dẫn tới UnsatisfiedLinkError báo thư viện đã được nạp trong class loader khác.
- Unload class loader không đồng nghĩa thư viện native chắc chắn được unload ngay; còn phụ thuộc reference, runtime và điều kiện unload.

~~~text
Application server
   |
   +-- WebAppClassLoader A
   |      |
   |      +-- NativeCodec
   |      +-- libcodec.so loaded
   |
   +-- WebAppClassLoader B
          |
          +-- NativeCodec
          +-- attempts to load same libcodec.so
~~~

Nếu hai ứng dụng web độc lập cùng cố nạp một native library có trạng thái toàn cục, có thể gặp lỗi class-loader ownership hoặc xung đột trạng thái native. Hướng xử lý thường là nạp thư viện tại một class loader chung được thiết kế để sở hữu nó, hoặc tách thành tiến trình/service riêng nếu cần isolation.

Không chỉ copy thêm một bản thư viện vào folder khác để né lỗi. Hai bản có thể vẫn xung đột symbol, global state hoặc tài nguyên hệ điều hành.

## 7. UnsatisfiedLinkError có thể xuất hiện ở đâu?

UnsatisfiedLinkError là một LinkageError. Nó không chỉ có một nguyên nhân. Trước khi sửa, cần xác định lỗi xảy ra trong bước nạp thư viện hay bước resolve native method.

### 7.1 Không tìm thấy thư viện khi load

Ví dụ thông báo:

~~~text
java.lang.UnsatisfiedLinkError: no nativemath in java.library.path
~~~

Ý nghĩa: JVM không tìm thấy thư viện theo tên logic trong các vị trí tìm kiếm được cấu hình.

Kiểm tra:

- System.loadLibrary có truyền đúng tên logic, không có prefix/suffix không?
- System.mapLibraryName trả tên file gì?
- File có nằm trong java.library.path tại thời điểm khởi động không?
- Tên file và chữ hoa/thường có đúng trên OS phân biệt case không?
- Có đang chạy đúng container/image và working environment không?

### 7.2 Không nạp được file thư viện hoặc dependency

File chính có thể tồn tại nhưng không nạp được vì:

- Dependency native bị thiếu.
- Binary không đúng định dạng.
- Kiến trúc CPU không tương thích.
- ABI hoặc calling convention không phù hợp.
- Một symbol dependency không được export.
- Runtime C/C++ cần thiết không có.
- File không có quyền đọc/execute phù hợp hoặc bị policy chặn.

Thông báo có thể chứa Can't load, wrong ELF class, not a valid Win32 application, image not found hoặc tên dependency thiếu. Một số nền tảng chỉ đưa ra thông báo tổng quát; dùng công cụ native để kiểm tra binary.

### 7.3 Nạp thư viện thành công nhưng không tìm thấy native method

Ví dụ:

~~~text
java.lang.UnsatisfiedLinkError:
    'int com.example.NativeMath.add(int, int)'
~~~

Ý nghĩa thường gặp: thư viện đã được nạp nhưng JVM không tìm được symbol hoặc registration phù hợp với method.

Kiểm tra:

- Class binary name và package có đúng không?
- Tên method có đúng chữ hoa/thường không?
- Method có bị overload không?
- Native library có được build lại sau khi thay đổi tham số không?
- Symbol có được export ra dynamic symbol table không?
- C++ compiler có name-mangle symbol không?
- RegisterNatives có đăng ký đúng descriptor và class không?

### 7.4 Sai tên do overload hoặc escape

Một method có thể hoạt động khi chưa overload, sau đó lỗi khi thêm method cùng tên. Nguyên nhân là symbol cần dạng long name chứa descriptor tham số. Tương tự, class/method có underscore hoặc ký tự đặc biệt phải được escape chính xác.

Dùng header javac -h và kiểm tra symbol thực tế trong binary. Không sửa bằng cách đổi tên method tùy tiện nếu chưa xác định symbol mismatch.

### 7.5 Native library đã được nạp bởi class loader khác

Một thông báo có thể nêu thư viện đã được nạp trong một class loader khác. Đây là vấn đề ownership/class-loader isolation, không phải đơn thuần thiếu file trên disk.

Kiểm tra nơi gọi System.loadLibrary, class loader của class gọi load và lifecycle của application/plugin. Thiết kế một nơi sở hữu native library rõ ràng.

### 7.6 JNI_OnLoad hoặc registration thất bại

Nếu JNI_OnLoad trả version không được hỗ trợ, không tìm được class hoặc đăng ký method thất bại, quá trình load/khởi tạo native binding có thể thất bại. Kiểm tra:

- JNI version được trả về.
- Class name dùng trong FindClass.
- Method name và descriptor trong JNINativeMethod.
- Giá trị trả về từ GetEnv và RegisterNatives.
- Exception pending sau JNI call.

Lỗi registration không phải lúc nào cũng có cùng thông báo với symbol lookup failure. Hãy đọc exception thực tế và log native.

## 8. Phân biệt lỗi JNI với lỗi native runtime khác

Không phải mọi sự cố khi gọi native code đều là UnsatisfiedLinkError.

| Triệu chứng | Khả năng | Nhóm điều tra |
|---|---|---|
| no ... in java.library.path | Không tìm thấy thư viện | Library path, tên file, packaging |
| Native method not found hoặc method signature trong ULE | Không tìm thấy binding | JNI symbol, overload, RegisterNatives |
| wrong ELF class / binary format error | Sai kiến trúc/định dạng | Build target, 32/64-bit, OS |
| Missing dependent library | Dependency của shared library không có | OS dynamic linker, RPATH/RUNPATH/PATH |
| already loaded in another classloader | Native library ownership conflict | Class loader lifecycle |
| JNI_ERR/exception trong JNI_OnLoad | Khởi tạo/registration thất bại | JNI version, FindClass, descriptor |
| JVM crash hoặc EXCEPTION_ACCESS_VIOLATION | Native memory corruption, ABI mismatch hoặc bug | Core dump, hs_err log, native debugger |
| NoSuchMethodError khi RegisterNatives | Descriptor/class không khớp trong registration | Java method signature và registration table |
| IllegalCallerException/native-access warning trên JDK mới | Native access policy/API restriction | Module/native access configuration |

UnsatisfiedLinkError là lỗi liên kết. Segmentation fault, heap corruption hoặc use-after-free thường xảy ra sau khi binding thành công và native implementation đã chạy. Khi JVM crash, cần xem hs_err_pid log, core dump và native stack; đổi library path không giải quyết được memory corruption.

## 9. Kiểm tra Java declaration và descriptor

### 9.1 Dùng javap

javap có thể hiển thị method descriptor trong class file:

~~~bash
javap -classpath build/classes -p -s com.example.NativeMath
~~~

Ví dụ output minh họa:

~~~text
public native int add(int, int);
  descriptor: (II)I
~~~

Đối chiếu descriptor với:

- Header do javac -h tạo.
- JNINativeMethod table nếu dùng RegisterNatives.
- Method declaration của class được nạp trong runtime.

### 9.2 Kiểm tra class thực tế được nạp

Trong ứng dụng có nhiều class loader, cùng một tên class có thể được định nghĩa nhiều lần. Hãy ghi nhận:

~~~java
System.out.println(NativeMath.class.getClassLoader());
System.out.println(NativeMath.class.getName());
~~~

Nếu có nhiều plugin/web application, log class loader identity cùng nơi load library. Đừng chỉ so sánh class name.

### 9.3 Kiểm tra method có đúng là native

Dùng javap -p -s để xem modifier và descriptor. Nếu bản class được đóng gói khác với source hiện tại, có thể Java class và native library được build từ hai phiên bản không đồng bộ.

Kiểm tra artifact thực sự được triển khai, không chỉ source trong workspace.

## 10. Kiểm tra shared library và exported symbols

### 10.1 Linux

~~~bash
file libnativemath.so
ldd libnativemath.so
nm -D --defined-only libnativemath.so
readelf -Ws libnativemath.so
~~~

- file giúp xác định binary format và architecture.
- ldd hiển thị dependency được dynamic linker resolve trên môi trường hiện tại.
- nm -D và readelf -Ws giúp xem dynamic symbols được export.

Không chạy ldd trên binary không đáng tin cậy trong môi trường nhạy cảm; dùng công cụ phân tích ELF an toàn phù hợp khi nguồn binary chưa được xác minh.

### 10.2 macOS

~~~bash
file libnativemath.dylib
otool -L libnativemath.dylib
nm -gU libnativemath.dylib
~~~

otool -L hiển thị dependency và install names; nm giúp kiểm tra symbol export.

### 10.3 Windows

~~~powershell
dumpbin /HEADERS nativemath.dll
dumpbin /DEPENDENTS nativemath.dll
dumpbin /EXPORTS nativemath.dll
~~~

Kiểm tra kiến trúc PE, DLL dependency và exported function. Dùng Developer Command Prompt/Visual Studio tools phù hợp với toolchain build.

### 10.4 Kiểm tra architecture và ABI

JVM và native library phải tương thích về:

- Operating system.
- CPU architecture.
- 32-bit/64-bit process model.
- ABI/calling convention.
- Kiểu dữ liệu và layout struct trao đổi.
- Phiên bản C/C++ runtime hoặc dependency native.

Một DLL/.so build cho ARM64 không thể được nạp như library x86-64. Một binary 32-bit không thể được nạp vào process JVM 64-bit thông thường.

Đừng chỉ kiểm tra tên file. Binary có thể có đúng tên nhưng sai architecture hoặc thiếu dependency.

## 11. Quy trình điều tra UnsatisfiedLinkError

Thực hiện theo thứ tự để không trộn lẫn lỗi load và lỗi method mapping:

1. **Lấy stack trace đầy đủ:** xác định lỗi xảy ra tại System.loadLibrary, System.load hay lần gọi native method.
2. **Đọc thông báo nguyên văn:** phân biệt no library in java.library.path, dependency failure, class-loader conflict và native method signature.
3. **Xác định runtime:** ghi JDK vendor/version, OS, architecture và 32/64-bit.
4. **Kiểm tra tên library:** xem argument của load call và System.mapLibraryName.
5. **Kiểm tra search path:** xem java.library.path và dependency path của OS.
6. **Xác minh file:** xác nhận file tồn tại, đúng định dạng, đúng architecture và quyền truy cập.
7. **Kiểm tra dependency:** dùng công cụ OS (ldd, otool, dumpbin) trên môi trường triển khai.
8. **Kiểm tra Java declaration:** dùng javap -p -s để lấy tên class, method và descriptor thực tế.
9. **Kiểm tra symbol:** dùng javac -h, nm, readelf, otool hoặc dumpbin để xác nhận symbol được export.
10. **Kiểm tra registration:** nếu dùng RegisterNatives, kiểm tra tên, descriptor, class loader, function pointer và mã trả về.
11. **Kiểm tra class loader:** xác định loader sở hữu class và loader đã load native library.
12. **Tạo reproduction nhỏ:** load đúng thư viện và gọi đúng method trong process dùng cùng JDK/OS/container.
13. **Sửa đúng lớp nguyên nhân:** library packaging/path, dependency/ABI, symbol mapping hoặc class-loader ownership.
14. **Kiểm thử trên môi trường đích:** xác nhận cold start, nhiều class loader nếu có, và tất cả overload.

## 12. Bật log và quan sát việc nạp thư viện

### 12.1 Xem property và runtime

~~~bash
java -XshowSettings:properties -version
~~~

Trong code có thể log:

~~~java
System.out.println("java.library.path="
        + System.getProperty("java.library.path"));
System.out.println("mappedName="
        + System.mapLibraryName("nativemath"));
System.out.println("os.name=" + System.getProperty("os.name"));
System.out.println("os.arch=" + System.getProperty("os.arch"));
~~~

### 12.2 JNI diagnostics

Một số HotSpot/JDK hỗ trợ -verbose:jni để hiển thị thông tin liên quan JNI:

~~~bash
java -verbose:jni -Djava.library.path=/opt/app/native -jar service.jar
~~~

Unified logging có thể cung cấp tag về library loading trên các bản HotSpot phù hợp. Dùng:

~~~bash
java -Xlog:help
~~~

để xem tag và level thật sự có trong runtime. Không giả định mọi JDK có cùng tag hoặc cùng format.

Log chi tiết có thể tạo nhiều output. Bật trong thời gian điều tra có kiểm soát và tắt khi không còn cần.

## 13. Thiết kế JNI_OnLoad và RegisterNatives an toàn

### 13.1 Kiểm tra từng bước

Một JNI_OnLoad nên:

1. Kiểm tra GetEnv và JNI version.
2. Tìm class theo internal name, ví dụ com/example/NativeCodec.
3. Kiểm tra class tìm được.
4. Đăng ký method với descriptor chính xác.
5. Kiểm tra return code và exception pending.
6. Xử lý local references theo đúng lifecycle.
7. Chỉ trả về JNI version sau khi khởi tạo thành công.

Không bỏ qua lỗi từ RegisterNatives. Nếu registration thất bại, tiếp tục khởi tạo như thể thành công sẽ làm lỗi xuất hiện muộn và khó xác định.

### 13.2 FindClass và class loader context

FindClass tìm class theo ngữ cảnh JNI hiện tại. Trong JNI_OnLoad, việc tìm class thường gắn với class loader đã nạp thư viện. Trong native-created thread đã attach vào VM, context class loader và quy tắc FindClass có thể khác.

Nếu native code cần giữ class để dùng về sau, hãy tạo global reference và quản lý lifetime. Không lưu local reference qua JNI call boundary hoặc qua thread khác.

### 13.3 Quản lý reference và exception

JNI local references thường chỉ hợp lệ trong phạm vi native call/thread frame tương ứng. Với native loop tạo nhiều object, cần xóa local references hoặc dùng local frame để tránh tăng reference table.

Global references giữ object/class sống cho tới khi được xóa bằng JNI API. Global reference không được quên giải phóng; chúng có thể tạo retention và ngăn class loader unload.

Khi JNI function phát sinh Java exception, exception trở thành pending trên thread. Native code cần kiểm tra exception theo quy tắc JNI và không gọi tùy tiện các JNI function khi exception đang pending.

## 14. Các ví dụ lỗi phổ biến

### 14.1 Sai tên thư viện

~~~java
System.loadLibrary("libnativemath.so"); // Sai cách dùng tên logic trên Linux
~~~

Với System.loadLibrary, truyền tên logic:

~~~java
System.loadLibrary("nativemath");
~~~

Nếu cần đường dẫn file tuyệt đối:

~~~java
System.load("/opt/app/native/libnativemath.so");
~~~

Không trộn tên file có prefix/suffix với tên logic.

### 14.2 C++ name mangling

Một implementation C++:

~~~cpp
JNIEXPORT jint JNICALL
Java_com_example_NativeMath_add(JNIEnv *env,
                                jobject self,
                                jint a,
                                jint b) {
    return a + b;
}
~~~

Nếu không đặt extern "C" hoặc dùng header có linkage phù hợp, compiler có thể export tên đã mangled. JVM tìm symbol JNI chuẩn nhưng không thấy. Dùng generated header và kiểm tra symbol export.

### 14.3 Method đổi tham số nhưng native library chưa build lại

Java:

~~~java
public native long checksum(byte[] input);
~~~

Sau đó đổi thành:

~~~java
public native long checksum(byte[] input, int length);
~~~

Descriptor đã đổi từ ([B)J sang ([BI)J. Nếu native library vẫn chứa mapping cũ, symbol hoặc registration không còn khớp. Build lại native code cùng Java declaration và cập nhật artifact đồng bộ.

### 14.4 Thiếu dependency

libnativemath.so có thể tồn tại nhưng cần libmathcore.so không có trong loader path. JVM tìm được library chính, nhưng OS dynamic linker không hoàn tất việc load dependency. Dùng ldd/otool/dumpbin để xác định dependency còn thiếu và sửa packaging/loader configuration.

### 14.5 Nạp cùng thư viện từ nhiều class loader

Plugin A và plugin B cùng gọi System.loadLibrary("codec"). Nếu native library đã thuộc loader của A, loader B có thể không được phép nạp cùng library đó. Thiết kế một class loader chung sở hữu library, hoặc chuyển native capability thành service có boundary rõ ràng.

## 15. Checklist trước khi phát hành native library

- Java native declaration và native header được sinh từ cùng phiên bản source.
- Descriptor được kiểm tra bằng javap -p -s.
- Native function prototype khớp header do javac -h tạo.
- C++ entry point có C linkage phù hợp.
- JNIEXPORT/JNICALL và kiểu tham số/return đúng.
- Overloaded method có mapping chính xác hoặc dùng RegisterNatives.
- JNI_OnLoad kiểm tra JNI version, FindClass, RegisterNatives và exception.
- Shared library được build cho đúng OS, CPU architecture, bitness và ABI.
- Mọi native dependency được đóng gói và tìm thấy bởi OS loader.
- System.loadLibrary dùng tên logic; System.load dùng absolute path.
- java.library.path được cấu hình lúc JVM khởi động.
- Class loader sở hữu native library được xác định rõ trong môi trường plugin/container.
- Global/local references và native resources có lifecycle rõ ràng.
- Kiểm thử load library và gọi mọi native method trong image/container production.
- Có log đầy đủ để phân biệt library-load failure với method-resolution failure.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Có file .so/.dll là JVM sẽ gọi được. | File phải đúng định dạng/architecture, dependency phải được resolve và symbol/registration phải khớp. |
| java.library.path quyết định mọi dependency native. | Nó giúp JVM tìm library chính; OS dynamic linker có search path riêng cho dependency. |
| Tên hàm C chỉ cần giống tên method Java. | JNI symbol còn chứa class/package và có thể cần suffix descriptor cho overload cùng quy tắc escape. |
| Java overload chỉ khác return type có thể phân giải bằng JNI suffix. | Java không cho overload chỉ khác return type; descriptor/symbol cần phản ánh tham số. |
| System.loadLibrary nhận đường dẫn file. | Nó nhận tên logic; dùng System.load cho absolute path. |
| Đổi java.library.path trong code sau khi khởi động sẽ luôn có tác dụng. | Cấu hình nên có ngay lúc JVM khởi động; cơ chế tìm kiếm có thể đã được khởi tạo. |
| RegisterNatives không cần descriptor. | Descriptor chính xác là một phần của mapping. |
| JNI_OnLoad chỉ là callback tùy chọn không quan trọng. | Nó thường là nơi xác nhận JNI version và đăng ký native method; lỗi ở đây có thể làm load thất bại. |
| Cùng một native library có thể được mọi class loader nạp độc lập. | Native library có ownership theo class loader; load từ loader khác có thể thất bại. |
| Mọi lỗi native đều là UnsatisfiedLinkError. | Native crash, memory corruption và access violation là nhóm lỗi khác, thường xảy ra sau khi binding thành công. |
| JNI reference là con trỏ object Java có thể giữ tùy ý. | Reference là handle theo quy tắc JNI; local/global reference có lifetime và thread constraints. |

## 17. Những điểm cần ghi nhớ

- JNI nối native method trong Java với implementation trong shared library; JVM cần library load thành công và binding chính xác.
- Native method có descriptor JVM; descriptor là cơ sở kiểm tra chữ ký và đăng ký method.
- JNI symbol truyền thống được tạo từ class/package/method và quy tắc escape; overload cần tên dài chứa kiểu tham số.
- javac -h giúp tạo header chính xác; nên dùng header này thay vì tự đoán tên symbol/prototype.
- RegisterNatives đăng ký method name, descriptor và function pointer; cần kiểm tra return code và exception.
- JNI_OnLoad là nơi phổ biến để kiểm tra JNI version và đăng ký native method; JNI_OnUnload không phải callback cleanup có thời điểm xác định.
- System.loadLibrary nhận tên logic; System.load nhận absolute path.
- java.library.path tìm thư viện chính, còn dependency của thư viện được OS dynamic linker tìm theo quy tắc riêng.
- Native library gắn với class loader; môi trường plugin/application server cần xác định một nơi sở hữu library.
- UnsatisfiedLinkError có thể do thiếu library, dependency, sai architecture/ABI, symbol không export, overload mismatch, registration failure hoặc class-loader conflict.
- Dùng javap, javac -h, nm/readelf, otool, dumpbin, JDK properties và JNI logs để tách từng lớp nguyên nhân.
- Nếu JVM crash sau khi gọi native code, điều tra native memory/ABI/core dump thay vì coi đó là lỗi tìm symbol.
