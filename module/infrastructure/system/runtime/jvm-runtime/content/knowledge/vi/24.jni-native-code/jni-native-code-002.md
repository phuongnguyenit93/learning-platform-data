# Nạp thư viện native và phân biệt java.library.path với classpath

JNI (Java Native Interface) cho phép mã Java gọi hàm được triển khai trong thư viện native, thường viết bằng C hoặc C++. JVM phải tìm và nạp được file thư viện phù hợp với hệ điều hành và kiến trúc CPU trước khi lời gọi native có thể thực thi. Hai cấu hình thường bị nhầm trong bước này là `java.library.path` và `classpath`.

`classpath` chỉ định nơi Java runtime tìm class và resource của ứng dụng. `java.library.path` là đường tìm kiếm thư viện native mà JVM dùng khi xử lý `System.loadLibrary()`. Một thư mục chứa file `.class` có thể nằm trên classpath nhưng điều đó không làm JVM tìm thấy `.dll`, `.so` hoặc `.dylib` trong thư mục đó. Ngược lại, thêm thư mục thư viện native vào `java.library.path` không giúp JVM tìm class Java nằm trong thư mục ấy.

Để nạp native library ổn định, cần hiểu tên thư viện logic, quy tắc ánh xạ tên thành file theo nền tảng, khác biệt giữa `System.loadLibrary()` và `System.load()`, cách hệ điều hành tìm các thư viện phụ thuộc, và mối liên hệ giữa class loader với native library. Bài học này đi từ cấu hình cơ bản đến ví dụ JNI hoàn chỉnh và quy trình chẩn đoán `UnsatisfiedLinkError`.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của JNI và vì sao ứng dụng cần nạp native library.
2. Phân biệt classpath, module path và `java.library.path`.
3. Phân biệt `System.loadLibrary()` với `System.load()`.
4. Hiểu cách `System.mapLibraryName()` ánh xạ tên logic thành tên file nền tảng.
5. Cấu hình đường dẫn native library khi JVM khởi động.
6. Tạo, biên dịch và nạp một JNI library đơn giản.
7. Phân biệt JVM tìm thư viện chính với OS loader tìm thư viện phụ thuộc.
8. Nhận diện các nguyên nhân thường gặp của `UnsatisfiedLinkError`.
9. Hiểu mối quan hệ giữa native library và class loader.
10. Xây dựng quy trình kiểm tra an toàn, khả năng tương thích và vận hành thư viện native.

## 1. JNI và native library trong JVM

### 1.1. JNI là cầu nối giữa Java và mã native

Java code thông thường chạy trong JVM và sử dụng các class, object, exception và garbage collector. Một số chức năng cần gọi thư viện hệ điều hành hoặc mã đã được triển khai bằng C/C++, chẳng hạn:

- Tích hợp với thư viện xử lý ảnh, âm thanh hoặc codec native.
- Gọi API hệ điều hành chưa có abstraction Java phù hợp.
- Tích hợp thiết bị hoặc SDK có giao diện native.
- Tái sử dụng thư viện C/C++ hiện có.
- Thực hiện một phần công việc tính toán hoặc I/O qua native implementation.

JNI định nghĩa giao diện để Java và native code trao đổi. Ở phía Java, method được khai báo với từ khóa `native`. Ở phía C/C++, hàm được triển khai theo quy ước JNI, nhận các tham số như `JNIEnv*` và handle của class/object.

Ví dụ tối giản:

~~~java
public final class NativeMath {
    static {
        System.loadLibrary("native_math");
    }

    public static native int add(int left, int right);
}
~~~

Khai báo `native` chỉ cho JVM biết method có implementation bên ngoài Java bytecode. Để method gọi được, ứng dụng phải nạp đúng library và library phải cung cấp native implementation khớp với class, method và signature.

### 1.2. Native library là file thực thi theo nền tảng

Thư viện native thường là shared library hoặc dynamic-link library:

| Nền tảng | Ví dụ tên file |
|---|---|
| Linux | `libnative_math.so` |
| macOS | `libnative_math.dylib` |
| Windows | `native_math.dll` |

Đây là các tên thường gặp; quy tắc đặt tên, định dạng binary và khả năng tương thích còn phụ thuộc toolchain và platform.

Native library phải phù hợp với hệ điều hành và kiến trúc process. Một file Linux ELF không thể nạp trực tiếp như Windows DLL. Binary 32-bit và 64-bit cũng không thể tùy ý trộn trong cùng một process.

### 1.3. Nạp thư viện là bước riêng với gọi method

Luồng khái niệm:

~~~text
Java class được load
        |
        v
Static initializer hoặc code ứng dụng chạy
        |
        v
System.loadLibrary("native_math")
        |
        v
JVM tìm file native library
        |
        v
OS dynamic loader nạp binary và dependencies
        |
        v
JVM đăng ký/tra cứu native implementation
        |
        v
Java gọi native method
~~~

Có thể nạp library trong static initializer để bảo đảm nó được nạp trước khi method native được gọi. Tuy nhiên, nếu class được khởi tạo trong môi trường classloader phức tạp, cần chú ý class loader sở hữu library và thời điểm load.

### 1.4. JNI không biến native code thành Java code

Sau khi nạp, native code chạy trong cùng process với JVM. Nó không được garbage collector quản lý như Java object và không được JVM kiểm tra an toàn bộ nhớ như bytecode Java.

Một lỗi như ghi sai địa chỉ, use-after-free hoặc tràn buffer trong C/C++ có thể làm hỏng process hoặc khiến JVM crash. JNI cần quản lý lifetime, reference, exception và tài nguyên native cẩn thận.

## 2. Classpath là gì?

### 2.1. Classpath chỉ định nơi tìm Java class và resource

Classpath là danh sách thư mục và archive (thường là JAR) mà Java launcher hoặc class loader dùng để tìm class/resource của ứng dụng.

Ví dụ:

~~~bash
java -cp app/classes:lib/common.jar com.example.Main
~~~

Trên Windows, dấu phân cách path list thường là dấu chấm phẩy:

~~~powershell
java -cp "app\classes;lib\common.jar" com.example.Main
~~~

Classpath có thể chứa:

- Thư mục có cấu trúc package và file `.class`.
- JAR chứa class và resource.
- Nhiều thư mục/JAR được nối bằng path separator của hệ điều hành.

Classpath không phải danh sách thư mục native library. Thêm thư mục chứa `native_math.dll` vào `-cp` không làm `System.loadLibrary("native_math")` tự động tìm được DLL đó.

### 2.2. Class loader sử dụng classpath

Application class loader thường tìm class theo classpath được cung cấp cho Java launcher. Các class loader tùy chỉnh có thể lấy class từ JAR, network, encrypted archive hoặc nguồn khác.

Khi class không được tìm thấy, ứng dụng có thể gặp:

- `ClassNotFoundException` khi code yêu cầu tải class theo tên và việc tìm kiếm thất bại.
- `NoClassDefFoundError` khi JVM cần một class mà quá trình định nghĩa/khởi tạo không thể cung cấp.

Đây là nhóm lỗi tìm Java class. Nó khác lỗi không tìm được native library.

### 2.3. Module path cũng là đường tìm Java code

Ứng dụng modular có thể dùng `--module-path` để JVM tìm module và class trong module. Module path vẫn phục vụ Java module/class resolution; nó không thay thế `java.library.path`.

Ví dụ:

~~~bash
java --module-path mods -m com.example.app/com.example.Main
~~~

Nếu ứng dụng modular cần JNI, vẫn phải bảo đảm native library được nạp theo cơ chế native library phù hợp.

## 3. java.library.path là gì?

### 3.1. Đường tìm kiếm thư viện native

`java.library.path` là thuộc tính hệ thống thường được JVM khởi tạo để thể hiện các thư mục tìm kiếm native library. Khi ứng dụng gọi:

~~~java
System.loadLibrary("native_math");
~~~

JVM dùng tên logic `native_math` để tìm thư viện tương ứng theo quy tắc nền tảng và native library search path.

Trên HotSpot, đường tìm kiếm được thiết lập khi JVM khởi động từ các nguồn cấu hình của runtime và môi trường. Có thể cấu hình rõ bằng system property:

~~~bash
java -Djava.library.path=./native -cp app/classes com.example.Main
~~~

Với nhiều thư mục, dùng path separator của nền tảng:

- Linux/macOS: thường là dấu hai chấm `:`.
- Windows: thường là dấu chấm phẩy `;`.

Ví dụ:

~~~bash
# Linux
java -Djava.library.path=./native:/opt/vendor/lib -cp app/classes com.example.Main
~~~

~~~powershell
# Windows
java -Djava.library.path=".\native;C:\vendor\lib" -cp "app\classes" com.example.Main
~~~

### 3.2. Kiểm tra giá trị đang có

Có thể in property từ ứng dụng:

~~~java
System.out.println(System.getProperty("java.library.path"));
~~~

Hoặc xem các property lúc khởi động:

~~~bash
java -XshowSettings:properties -version
~~~

Giá trị này giúp xác nhận JVM nhận cấu hình nào. Nó không chứng minh mọi file trong path đều tồn tại, có đúng kiến trúc hoặc load được dependencies.

### 3.3. Nên cấu hình trước khi JVM khởi động

Hãy đặt `-Djava.library.path` trên command line hoặc trong cấu hình khởi chạy process. Không nên dựa vào việc gọi `System.setProperty("java.library.path", ...)` sau khi JVM đã chạy để cập nhật native search path. Cơ chế nội bộ của JVM có thể đã khởi tạo/cached search path trước đó; thay property lúc runtime không phải cách cấu hình đáng tin cậy.

Nếu ứng dụng cần chọn library theo vị trí động, hãy dùng `System.load()` với đường dẫn tuyệt đối đã được xác định, hoặc cơ chế class loader/native loading phù hợp.

### 3.4. java.library.path không phải PATH của hệ điều hành

Hai khái niệm này có thể cùng tham gia vào quá trình nạp, nhưng có vai trò khác nhau:

- `java.library.path` giúp JVM tìm native library chính khi xử lý `System.loadLibrary()`.
- `PATH` trên Windows, `LD_LIBRARY_PATH` trên Linux hoặc các cơ chế tương ứng trên macOS có thể ảnh hưởng tới cách OS loader tìm dependency của library, tùy nền tảng và chính sách bảo mật.
- RPATH/RUNPATH, install name, loader cache và cấu hình binary cũng có thể quyết định dependency được tìm ở đâu.

Vì vậy, tìm thấy file `libnative_math.so` chưa đảm bảo load thành công nếu file đó phụ thuộc vào một shared library khác mà OS loader không tìm thấy.

## 4. System.loadLibrary() và System.load()

### 4.1. System.loadLibrary() nhận tên logic

`System.loadLibrary(String libname)` nhận tên thư viện logic, thường không có prefix `lib` và không có suffix file.

Ví dụ:

~~~java
System.loadLibrary("native_math");
~~~

JVM ánh xạ tên này theo nền tảng để tìm file tương ứng. Thông thường:

| Nền tảng | Tên logic | File được tìm |
|---|---|---|
| Linux | `native_math` | `libnative_math.so` |
| macOS | `native_math` | `libnative_math.dylib` |
| Windows | `native_math` | `native_math.dll` |

Không nên truyền trực tiếp tên file như `libnative_math.so` vào `loadLibrary` trừ khi đó chính là tên logic theo quy tắc platform cụ thể — thông thường cách đó là sai.

### 4.2. System.mapLibraryName()

Có thể yêu cầu JVM ánh xạ tên logic thành tên file nền tảng:

~~~java
String mapped = System.mapLibraryName("native_math");
System.out.println(mapped);
~~~

Giá trị trả về phụ thuộc OS/JVM. API này hữu ích khi cần kiểm tra tên file mà JVM kỳ vọng.

### 4.3. System.load() nhận đường dẫn tuyệt đối

`System.load(String filename)` nạp library từ đường dẫn tuyệt đối tới file:

~~~java
import java.nio.file.Path;

Path library = Path.of("native", System.mapLibraryName("native_math"))
                   .toAbsolutePath();

System.load(library.toString());
~~~

Với `System.load()`, ứng dụng tự xác định file cụ thể. Đường dẫn phải là absolute path. Cách này hữu ích khi thư viện nằm cạnh ứng dụng hoặc được giải nén vào thư mục versioned riêng.

Không nhầm `System.load()` với việc thêm thư mục vào classpath. Nó nạp native binary theo đường dẫn file, không tải Java class.

### 4.4. So sánh

| Tiêu chí | `System.loadLibrary()` | `System.load()` |
|---|---|---|
| Đầu vào | Tên logic của thư viện | Đường dẫn tuyệt đối tới file |
| Ánh xạ tên theo OS | JVM thực hiện | Ứng dụng chỉ định file |
| Phụ thuộc `java.library.path` | Thường có | Không dùng để tìm file chính |
| Ví dụ | `loadLibrary("native_math")` | `load("/opt/app/lib/libnative_math.so")` |
| Phù hợp | Cấu hình native path lúc khởi chạy | Ứng dụng quản lý vị trí file cụ thể |

Cả hai đều yêu cầu binary tương thích và các dependency có thể được OS loader tìm thấy.

## 5. Phân biệt ba loại đường dẫn

| Cấu hình | Dùng để tìm | Ví dụ |
|---|---|---|
| `-cp` / `-classpath` | Java class và resource | `app/classes`, `lib/app.jar` |
| `--module-path` | Java modules | `mods/` |
| `-Djava.library.path` | Native library chính cho `System.loadLibrary()` | `./native`, `C:\vendor\bin` |
| OS loader path/config | Dependencies của native library | `PATH`, `LD_LIBRARY_PATH`, RPATH/RUNPATH |

Ví dụ, một ứng dụng có cấu trúc:

~~~text
my-app/
  app/
    classes/
      com/example/Main.class
  native/
    libnative_math.so
    libvendor_runtime.so
  lib/
    common.jar
~~~

Có thể chạy:

~~~bash
java \
  -Djava.library.path=./native \
  -cp "app/classes:lib/common.jar" \
  com.example.Main
~~~

Ở đây:

- `app/classes` và `lib/common.jar` được class loader dùng để tìm Java code.
- `./native` được JVM dùng để tìm thư viện chính khi gọi `System.loadLibrary()`.
- Nếu `libnative_math.so` phụ thuộc `libvendor_runtime.so`, OS loader cũng phải tìm được dependency đó theo quy tắc của hệ điều hành.

Nếu chỉ cấu hình `-cp` mà thiếu `-Djava.library.path`, Java class vẫn có thể được tìm thấy nhưng lời gọi `System.loadLibrary()` có thể thất bại.

## 6. Ví dụ JNI hoàn chỉnh trên Linux

Ví dụ dưới đây tạo class Java có native method, sinh JNI header, biên dịch shared library rồi nạp library bằng `java.library.path`.

### 6.1. Cấu trúc dự án

~~~text
jni-demo/
  src/
    org/example/NativeMath.java
  native/
    native_math.c
  out/
~~~

### 6.2. Viết Java class

File `src/org/example/NativeMath.java`:

~~~java
package org.example;

public final class NativeMath {
    static {
        System.loadLibrary("native_math");
    }

    private NativeMath() {
    }

    public static native int add(int left, int right);

    public static void main(String[] args) {
        System.out.println("20 + 22 = " + add(20, 22));
    }
}
~~~

Static initializer nạp library trước lần sử dụng class. Native method `add` chưa có Java body; implementation sẽ nằm trong C.

### 6.3. Sinh JNI header

Đặt `JAVA_HOME` trỏ tới JDK đang dùng và tạo thư mục output:

~~~bash
mkdir -p out native
javac -h native -d out src/org/example/NativeMath.java
~~~

Tùy chọn `-h` yêu cầu `javac` sinh header chứa khai báo JNI cho các native method. File header được sinh vào thư mục `native`, thường có tên:

~~~text
native/org_example_NativeMath.h
~~~

Dùng header được sinh bởi chính JDK đang build giúp tránh tự viết sai tên hàm hoặc signature JNI.

### 6.4. Viết C implementation

File `native/native_math.c`:

~~~c
#include "org_example_NativeMath.h"

JNIEXPORT jint JNICALL
Java_org_example_NativeMath_add(
    JNIEnv *env,
    jclass type,
    jint left,
    jint right
) {
    return left + right;
}
~~~

Vì native method là static, tham số thứ hai là `jclass`. Nếu method là instance method, tham số tương ứng sẽ là `jobject`.

### 6.5. Biên dịch shared library

Trên Linux x86-64, dùng compiler C tương thích:

~~~bash
cc -fPIC -shared \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -Inative \
  -o native/libnative_math.so \
  native/native_math.c
~~~

`-fPIC` tạo position-independent code; `-shared` tạo shared library. Thư mục include của JNI cung cấp các header như `jni.h` và header theo nền tảng.

Trên macOS, dùng header platform `darwin` và linker option phù hợp như `-dynamiclib` để tạo `.dylib`. Trên Windows, dùng toolchain tạo DLL và header platform `win32`. Cờ compiler/linker cụ thể phụ thuộc toolchain, JDK và kiến trúc.

### 6.6. Chạy ứng dụng

Từ thư mục gốc dự án:

~~~bash
java \
  -Djava.library.path="$PWD/native" \
  -cp out \
  org.example.NativeMath
~~~

Kết quả mong đợi:

~~~text
20 + 22 = 42
~~~

Nếu JVM không tìm được file native library chính, nó thường báo `UnsatisfiedLinkError` kèm tên library hoặc thông tin search path.

## 7. OS loader và thư viện phụ thuộc

### 7.1. Nạp library chính chưa đủ

Một shared library có thể liên kết tới các shared library khác. Ví dụ `libnative_math.so` có thể phụ thuộc `libvendor_runtime.so`. JVM tìm thấy library chính thông qua native library search path, nhưng OS loader vẫn cần resolve dependencies.

Do đó, lỗi nạp có thể xảy ra dù file chính đã tồn tại đúng thư mục.

### 7.2. Linux

Trên Linux, dynamic linker/loader sử dụng các quy tắc như RPATH/RUNPATH, loader cache và các biến môi trường như `LD_LIBRARY_PATH`. Thứ tự tìm kiếm chi tiết phụ thuộc binary, dynamic loader và chế độ bảo mật.

Có thể kiểm tra dependency của binary bằng công cụ hệ thống phù hợp, ví dụ:

~~~bash
ldd native/libnative_math.so
~~~

Chỉ chạy công cụ phân tích dependency với binary đáng tin cậy. Với binary không tin cậy, ưu tiên công cụ đọc metadata tĩnh và môi trường cô lập.

### 7.3. macOS

Trên macOS, dynamic loader sử dụng install name, rpath và các cơ chế tìm kiếm thư viện như `@rpath`, `@loader_path` và `@executable_path`. Biến môi trường `DYLD_LIBRARY_PATH` có thể bị giới hạn hoặc bỏ qua trong một số bối cảnh bảo mật và cách khởi chạy.

Có thể xem dependency và install name bằng các công cụ như `otool -L`.

### 7.4. Windows

Trên Windows, DLL loader có quy tắc tìm kiếm riêng, chịu ảnh hưởng bởi vị trí module, system directories, application directories, PATH và các API thay đổi DLL search directory. Hành vi còn phụ thuộc phiên bản Windows và cách process khởi chạy.

Nếu DLL chính tồn tại nhưng một DLL phụ thuộc không có trong search path thích hợp, việc nạp vẫn thất bại. Có thể dùng công cụ phân tích dependency PE/DLL và kiểm tra PATH của process.

### 7.5. Không dùng một path để giải quyết mọi lớp phụ thuộc

Khi xử lý lỗi, tách hai câu hỏi:

1. JVM có tìm thấy file native library chính không?
2. OS loader có tìm thấy mọi dependency mà file đó cần không?

`java.library.path` chủ yếu giải quyết câu hỏi đầu khi dùng `System.loadLibrary()`. Câu hỏi thứ hai phải được xử lý theo loader của hệ điều hành.

## 8. Class loader và native library

### 8.1. Library gắn với class loader

Trong mô hình JNI của JVM, native library được nạp trong ngữ cảnh class loader. Native method thuộc về class được định nghĩa bởi một class loader cụ thể; JVM cần duy trì mối liên hệ đó để quản lý việc phân giải method và vòng đời library.

Một native library không thể được nạp độc lập lặp lại tùy ý bởi nhiều class loader. Nếu cùng file library đã được một class loader nạp, yêu cầu nạp file đó từ class loader khác có thể dẫn tới `UnsatisfiedLinkError` báo library đã được nạp trong một class loader khác.

### 8.2. Vì sao ứng dụng server dễ gặp vấn đề này?

Các ứng dụng server, plugin host hoặc container có thể tạo nhiều class loader để cô lập ứng dụng. Nếu nhiều ứng dụng cùng cố nạp một native library, có thể xảy ra xung đột sở hữu library.

Một số cách thiết kế:

- Đặt phần JNI dùng chung trong class loader cha được chia sẻ.
- Chỉ để một class loader sở hữu native library.
- Dùng một service Java làm facade cho các module cần native function.
- Quản lý vòng đời plugin để không giả định library có thể unload/reload tùy ý.
- Tránh đóng gói nhiều bản native library trùng tên rồi nạp đồng thời từ các class loader khác nhau.

### 8.3. Native library unloading không giống class unloading thông thường

Class loader có thể trở thành eligible for garbage collection khi không còn reference phù hợp. Tuy nhiên, việc native library được unload phụ thuộc quy tắc JVM, class loader và trạng thái native method đang sử dụng. Không nên dùng việc bỏ reference class loader như một cơ chế đảm bảo unload tức thì.

Nếu cần cập nhật native binary, thường nên triển khai quy trình restart/redeploy process hoặc dùng tên/versioned library phù hợp, thay vì giả định có thể thay file đang được process nạp.

### 8.4. Custom class loader

Class loader tùy chỉnh có thể override cơ chế tìm native library qua `findLibrary()` để cung cấp đường dẫn native phù hợp. Đây là API dành cho triển khai class loader, cần trả về đường dẫn tuyệt đối hợp lệ và tuân thủ quy tắc quản lý library của JVM.

Không cần tạo custom class loader chỉ để sửa một cấu hình path thông thường. Trước hết hãy dùng `java.library.path` hoặc `System.load()` theo đúng nhu cầu.

## 9. Các lỗi thường gặp khi nạp native library

### 9.1. Không tìm thấy thư viện chính

Ví dụ lỗi:

~~~text
java.lang.UnsatisfiedLinkError:
no native_math in java.library.path
~~~

Nguyên nhân có thể:

- Sai tên logic truyền vào `System.loadLibrary()`.
- Thư mục chứa binary không có trong native search path.
- Sai prefix/suffix theo nền tảng.
- Path chứa dấu cách hoặc ký tự đặc biệt nhưng command line không được quote đúng.
- File không có quyền đọc hoặc không truy cập được.
- Cấu hình `-Djava.library.path` đặt sau main class nên bị hiểu là application argument thay vì JVM option.

Cách kiểm tra:

1. In `System.getProperty("java.library.path")`.
2. Kiểm tra tên file bằng `System.mapLibraryName()`.
3. Xác nhận file tồn tại trong đúng thư mục.
4. Xác nhận JVM option xuất hiện trước tên main class.
5. Thử `System.load()` với absolute path để phân biệt lỗi tìm file chính với lỗi loader/dependency.

### 9.2. Tìm thấy library nhưng thiếu dependency

Thông báo thường đề cập shared object hoặc DLL phụ thuộc không tìm thấy. Khi đó:

- Xác định library chính đã tồn tại.
- Kiểm tra dependency bằng công cụ phù hợp hệ điều hành.
- Kiểm tra RPATH/RUNPATH, PATH hoặc loader configuration.
- Xác nhận dependency đúng phiên bản và kiến trúc.
- Kiểm tra các dependency bắc cầu, không chỉ dependency trực tiếp.

Thêm thư mục library chính vào `java.library.path` không nhất thiết giải quyết dependency search của OS loader.

### 9.3. Sai kiến trúc hoặc định dạng binary

Các lỗi như wrong ELF class, bad CPU type hoặc invalid Win32 application thường chỉ ra binary không phù hợp:

- JVM 64-bit nhưng library 32-bit.
- Binary được build cho kiến trúc CPU khác.
- File là static archive hoặc object file thay vì shared library.
- Binary hỏng hoặc định dạng không tương thích.

Xác nhận kiến trúc JVM và binary bằng công cụ hệ thống trước khi build lại.

### 9.4. Không tìm thấy native method implementation

Library có thể nạp thành công nhưng khi gọi native method lại gặp thông báo dạng:

~~~text
java.lang.UnsatisfiedLinkError:
' int org.example.NativeMath.add(int, int) '
~~~

Các nguyên nhân có thể:

- Tên JNI function không khớp package/class/method.
- Signature hoặc kiểu tham số sai.
- Native header được tạo từ source Java khác.
- Native method bị đổi tên hoặc đổi overload nhưng C implementation chưa được cập nhật.
- JNI registration bằng `RegisterNatives` khai báo sai signature hoặc function pointer.

Hãy dùng `javac -h` để sinh header, đối chiếu function prototype và đảm bảo binary được build từ đúng source/header.

### 9.5. Library đã được nạp bởi class loader khác

Thông báo có thể nêu native library đã được nạp trong một class loader khác. Kiểm tra:

- Plugin/application nào đã nạp library trước?
- Có nhiều class loader cùng cố sở hữu library không?
- Native code có thể được đưa vào class loader cha dùng chung không?
- Có thể tập trung việc gọi native vào một facade/service không?

Không cố nạp lại cùng binary từ mỗi plugin class loader.

### 9.6. Sai thứ tự JVM options

Đúng:

~~~bash
java -Djava.library.path=./native -cp app/classes com.example.Main
~~~

Sai trong ý nghĩa cấu hình JVM:

~~~bash
java -cp app/classes com.example.Main -Djava.library.path=./native
~~~

Ở ví dụ sai, chuỗi sau tên main class được truyền vào chương trình dưới dạng application argument. JVM không áp dụng nó như system property lúc khởi động.

### 9.7. Lỗi không nhất thiết xuất hiện ngay lúc khởi động

Nếu library chỉ được nạp trong static initializer của một class dùng muộn, ứng dụng có thể khởi động bình thường rồi mới gặp lỗi ở request đầu tiên sử dụng class đó.

Vì vậy, smoke test cần chủ động gọi đường code native, không chỉ kiểm tra process có start thành công.

## 10. Quy trình chẩn đoán UnsatisfiedLinkError

### Bước 1 — Phân loại lỗi

Đọc thông báo để xác định lỗi xảy ra khi:

- Tìm file library chính.
- Nạp binary/dependency.
- Phân giải native method.
- Nạp lại library từ class loader khác.

Không xử lý mọi trường hợp như lỗi classpath.

### Bước 2 — Xác nhận JVM và OS

Thu thập:

- JDK vendor/version.
- JVM architecture và OS architecture.
- Command line thực tế.
- Class loader sở hữu class native.
- Native binary format, architecture và dependency.

### Bước 3 — Kiểm tra hai search path riêng

In:

~~~java
System.out.println("java.class.path = "
        + System.getProperty("java.class.path"));
System.out.println("java.library.path = "
        + System.getProperty("java.library.path"));
~~~

Nếu dùng module path, kiểm tra cách ứng dụng được launch. Hai property trên không phải toàn bộ cấu hình class loading trong ứng dụng modular hoặc custom class loader, nhưng giúp kiểm tra các cấu hình cơ bản.

### Bước 4 — Xác nhận file chính

Với `System.loadLibrary("native_math")`, kiểm tra tên mapping:

~~~java
System.out.println(System.mapLibraryName("native_math"));
~~~

Tìm file đúng trong các native search directory và kiểm tra quyền truy cập.

### Bước 5 — Kiểm tra dependency của OS loader

Nếu file chính tồn tại, dùng công cụ nền tảng để xem dependency:

- Linux: `ldd` hoặc công cụ đọc ELF phù hợp.
- macOS: `otool -L`.
- Windows: công cụ phân tích PE/DLL dependency.

Kiểm tra cả dependency bắc cầu và loader search path thực tế.

### Bước 6 — Kiểm tra JNI symbol/signature

Nếu library đã nạp nhưng method không resolve:

- Sinh lại JNI header từ source Java hiện tại.
- Đối chiếu package, class, method và signature.
- Kiểm tra method static/instance.
- Kiểm tra overload và `RegisterNatives` nếu có.
- Build lại library từ đúng source và JDK headers.

### Bước 7 — Kiểm tra class loader ownership

Nếu thông báo đề cập library đã được nạp bởi class loader khác, lập bản đồ class loader của các plugin/module. Chuyển việc sở hữu library vào một loader chung hoặc thiết kế một facade native service.

### Bước 8 — Kiểm tra trong môi trường triển khai thật

Máy phát triển và production có thể khác nhau về OS, architecture, container image, thư mục cài đặt và loader path. Chạy smoke test native trong đúng image/host tương ứng.

## 11. Đóng gói và triển khai native library

### 11.1. Tổ chức thư mục riêng

Có thể đóng gói Java artifact và native artifact theo cấu trúc:

~~~text
distribution/
  app.jar
  lib/
    common.jar
  native/
    linux-x86_64/
      libnative_math.so
    linux-aarch64/
      libnative_math.so
    windows-x86_64/
      native_math.dll
    macos-aarch64/
      libnative_math.dylib
~~~

Chỉ chọn binary đúng nền tảng khi triển khai. Không đưa nhiều file cùng tên khác kiến trúc vào cùng một thư mục search path rồi dựa vào thứ tự tìm kiếm.

### 11.2. Cấu hình qua launcher/service

Ví dụ shell launcher:

~~~bash
#!/usr/bin/env sh
APP_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
exec java \
  -Djava.library.path="$APP_DIR/native/linux-x86_64" \
  -cp "$APP_DIR/app.jar:$APP_DIR/lib/common.jar" \
  com.example.Main
~~~

Trong môi trường Windows, service wrapper hoặc script PowerShell cần cấu hình đúng dấu phân cách và quote đường dẫn.

### 11.3. Quản lý phiên bản native artifact

Java artifact và native library cần được phát hành tương thích. Khi thay đổi JNI signature, struct layout, calling convention hoặc native ABI, build và triển khai đồng bộ.

Nên ghi nhận:

- Version native library.
- OS/CPU architecture.
- Compiler/toolchain.
- JDK/JNI headers dùng để build.
- Các shared library dependency.
- Hash hoặc nguồn artifact trong pipeline phát hành.

### 11.4. Không đặt binary tùy tiện vào thư mục hệ thống

Thư viện nên được phân phối cùng ứng dụng hoặc được cài vào vị trí quản lý có quyền hạn rõ ràng. Tránh phụ thuộc vào một file native tình cờ tồn tại trên máy developer hoặc một thư mục PATH toàn cục khó kiểm soát.

## 12. An toàn và độ tin cậy của JNI

### 12.1. Native code chạy với quyền của process

Native library có thể đọc/ghi bộ nhớ process, gọi hệ điều hành và tương tác với tài nguyên ngoài heap. Nếu library lỗi hoặc bị thay thế bằng binary không tin cậy, toàn bộ process có thể bị ảnh hưởng.

Chỉ nạp library từ nguồn tin cậy và đường dẫn được kiểm soát. Không lấy tên/path native library từ input người dùng rồi nạp tùy ý.

### 12.2. Quản lý reference JNI

JNI phân biệt local reference và global reference. Local reference thường có phạm vi theo native call/thread; global reference phải được giải phóng bằng API tương ứng khi không còn dùng.

Giữ global reference quá lâu có thể khiến Java object không được thu hồi và gây heap retention. Cần quản lý lifecycle rõ ràng.

### 12.3. Exception và resource lifecycle

Native code cần kiểm tra pending Java exception sau các JNI call có thể phát sinh exception. Không gọi JNI function tùy tiện khi exception đang pending; trả quyền điều khiển về Java theo contract phù hợp.

Đối với file descriptor, native allocation, mutex hoặc handle OS, cần có đường cleanup rõ ràng, kể cả khi native operation thất bại.

### 12.4. Native crash và chẩn đoán

Lỗi memory safety trong native code có thể gây process crash thay vì Java exception. Khi đó, cần xem fatal error log của HotSpot, core dump và native stack cùng source/build symbol tương ứng.

JNI giúp tích hợp chức năng, nhưng tăng phạm vi lỗi vượt khỏi kiểm tra bytecode và garbage collection. Giữ native surface nhỏ, validate input và test trên đúng nền tảng.

## 13. Checklist trước khi phát hành JNI library

- [ ] Java class và native method signature đã đồng bộ.
- [ ] JNI header được sinh từ source hiện tại bằng `javac -h`.
- [ ] Native binary đúng OS và CPU architecture.
- [ ] Tên file khớp `System.mapLibraryName()` hoặc absolute path được cấu hình đúng.
- [ ] `java.library.path` được đặt trước tên main class khi dùng `System.loadLibrary()`.
- [ ] Classpath/module path chỉ chứa Java classes/modules.
- [ ] OS loader tìm được mọi dependency bắc cầu.
- [ ] Quyền đọc và chính sách thực thi phù hợp.
- [ ] Class loader sở hữu library được xác định rõ.
- [ ] Không có nhiều plugin cố nạp cùng native library độc lập.
- [ ] Smoke test thực sự gọi native method.
- [ ] Có test cho lỗi nạp, lỗi native method và native resource cleanup.
- [ ] Artifact được gắn version, platform và architecture.
- [ ] Native binary đến từ nguồn tin cậy và được kiểm soát trong pipeline.

## 14. Những nhầm lẫn cần tránh

1. **Cho rằng classpath tìm được native library.** Classpath phục vụ Java class/resource; native library có search path riêng.
2. **Cho rằng java.library.path tìm được JAR.** Đây là cấu hình native library, không thay thế classpath hoặc module path.
3. **Cho rằng PATH và java.library.path là một.** Chúng thuộc các lớp loader khác nhau và có thể ảnh hưởng các bước khác nhau.
4. **Cho rằng System.loadLibrary nhận tên file có extension.** Nó thường nhận tên logic không prefix/suffix.
5. **Cho rằng System.load nhận tên logic.** Nó nhận absolute path tới file native.
6. **Cho rằng đổi System property khi runtime luôn cập nhật native search path.** Cấu hình nên được đặt lúc khởi động hoặc dùng System.load với đường dẫn cụ thể.
7. **Cho rằng file library chính tồn tại thì chắc chắn nạp được.** OS loader còn phải tìm được dependency và binary phải tương thích.
8. **Cho rằng native library được tìm giống nhau trên mọi OS.** Quy tắc dynamic loader khác nhau giữa Linux, macOS và Windows.
9. **Cho rằng cùng một native library có thể nạp độc lập từ mọi class loader.** JNI library có quan hệ sở hữu với class loader và có thể xung đột khi nạp lặp.
10. **Cho rằng class load thành công chứng minh native method có implementation.** Library có thể nạp được nhưng JNI symbol/signature vẫn sai.
11. **Cho rằng lỗi UnsatisfiedLinkError luôn do thiếu path.** Lỗi cũng có thể do dependency, architecture, symbol hoặc class loader.
12. **Cho rằng native library được quản lý như Java object.** Binary chạy trong process và không nằm trong Java heap.
13. **Cho rằng bỏ reference class loader sẽ unload library ngay.** Unloading phụ thuộc lifecycle và quy tắc JVM; không đảm bảo tức thời.
14. **Cho rằng JAR chứa DLL sẽ được tự động giải nén và nạp.** Ứng dụng cần cơ chế đóng gói/extract/load rõ ràng.
15. **Cho rằng native crash có thể được bắt như Java exception.** Memory corruption có thể làm JVM/process crash.
16. **Cho rằng một binary có thể dùng cho mọi nền tảng.** Cần build và phát hành binary theo OS, architecture và ABI phù hợp.
17. **Cho rằng đặt option sau tên main class vẫn là JVM option.** Option JVM phải đứng trước tên main class.
18. **Cho rằng smoke test chỉ cần xác nhận ứng dụng khởi động.** Cần thực sự gọi native method để xác nhận toàn bộ chuỗi nạp và liên kết.

## Kết luận

`classpath` và `java.library.path` phục vụ hai nhiệm vụ khác nhau. Classpath/module path giúp JVM tìm Java classes và modules; `java.library.path` giúp JVM tìm native library chính khi ứng dụng gọi `System.loadLibrary()`. OS loader tiếp tục giải quyết các thư viện phụ thuộc theo quy tắc riêng của nền tảng.

`System.loadLibrary("native_math")` dùng tên logic và quy tắc ánh xạ theo OS. `System.load()` nạp file từ absolute path. Khi library không nạp được, hãy phân loại lỗi: không tìm thấy file chính, thiếu dependency, sai kiến trúc/định dạng, không resolve được JNI symbol hay xung đột class loader.

Trong triển khai, build native artifact cho đúng OS/architecture, đặt search path lúc khởi động, kiểm tra dependency của OS loader và giữ một class loader sở hữu library rõ ràng. JNI code chạy trong process của JVM, vì vậy cần kiểm soát nguồn binary, reference lifecycle, native resource cleanup và smoke test trên môi trường triển khai thật.
