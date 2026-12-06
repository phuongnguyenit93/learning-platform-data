# Khả năng tương thích hệ điều hành, CPU và thư viện native

Một ứng dụng Java có thể chạy cùng bytecode trên nhiều hệ điều hành, nhưng điều đó không có nghĩa toàn bộ ứng dụng tự động tương thích với mọi môi trường. Khi ứng dụng sử dụng JNI, Foreign Function and Memory API (FFM), thư viện native của framework, agent, compression codec, database driver hoặc phần mềm hệ thống, khả năng chạy còn phụ thuộc vào hệ điều hành, kiến trúc CPU, ABI, dynamic linker và các thư viện native được cài đặt.

Một file JAR có thể độc lập với CPU ở phần bytecode nhưng vẫn chứa hoặc tải một thư viện native chỉ được biên dịch cho Linux x86-64. Chạy cùng JAR trên Windows ARM64 có thể thất bại vì không tìm thấy binary phù hợp, sai định dạng executable, sai ABI hoặc thiếu dependency native. Một binary có đúng kiến trúc cũng có thể không chạy nếu cần phiên bản glibc, libstdc++ hoặc OpenSSL khác với môi trường đích.

Để triển khai đáng tin cậy, cần xem compatibility như một ma trận gồm JDK vendor/version, OS/version, CPU architecture và feature set, ABI/runtime, native libraries, container base image và cơ chế nạp thư viện. Bài học này hướng dẫn xác định môi trường thực tế, kiểm tra binary và dependency, xử lý lỗi native loading, thiết kế packaging đa nền tảng và xây dựng kiểm thử trước khi phát hành.

## 1. Java portability và giới hạn của bytecode portability

Java bytecode được thiết kế để chạy trên JVM tương thích với class file version và các API mà ứng dụng sử dụng. Bytecode không chứa trực tiếp mã máy x86-64 hay AArch64. JVM có thể thông dịch hoặc JIT compile bytecode thành mã máy phù hợp với CPU hiện tại.

Điều đó tạo ra một lớp portability mạnh:

- Cùng một JAR có thể chạy trên Linux, Windows và macOS nếu có JDK/JRE tương thích.
- Cùng bytecode có thể được JIT compile cho các kiến trúc CPU khác nhau.
- JVM cung cấp API chuẩn để che giấu nhiều khác biệt hệ điều hành.
- Build một lần có thể triển khai ở nhiều môi trường Java tương thích.

Tuy nhiên, portability bị giới hạn khi ứng dụng phụ thuộc vào chi tiết bên ngoài JVM.

### 1.1. Các nguồn phụ thuộc nền tảng

| Thành phần | Vì sao phụ thuộc nền tảng? | Ví dụ |
|---|---|---|
| JNI library | Chứa mã máy và tuân theo ABI của OS/CPU | libcodec.so, codec.dll, libcodec.dylib |
| FFM downcall | Gọi native function theo calling convention và layout của ABI | C library dùng struct, pointer, size_t |
| Native agent | Được nạp vào process JVM theo định dạng executable của OS | profiler agent, monitoring agent |
| Executable phụ | JVM gọi chương trình ngoài qua ProcessBuilder | ffmpeg, git, shell command |
| File system | Path, permission, case sensitivity và locking khác nhau | /opt/app so với C:\app |
| System library | Native binary liên kết với runtime libraries cụ thể | glibc, musl, libstdc++, OpenSSL |
| CPU instruction | Binary có thể yêu cầu instruction set cụ thể | AVX2, AVX-512, NEON |
| OS service | API hệ điều hành và cơ chế I/O khác nhau | epoll, kqueue, IOCP |

Một ứng dụng Java thuần có thể portable hơn đáng kể so với ứng dụng Java có native dependencies. Khi đánh giá compatibility, cần liệt kê cả dependency trực tiếp và dependency native được framework tải gián tiếp.

### 1.2. Một JAR không nhất thiết là một artifact portable

JAR có thể chứa:
- Java class files.
- Resource độc lập nền tảng.
- Native binary cho một hoặc nhiều OS/CPU.
- Script cài đặt hoặc launcher.
- Cấu hình chọn thư viện theo OS/architecture.

Nếu JAR chỉ đóng gói một binary native, nó chỉ tương thích với tổ hợp môi trường mà binary đó hỗ trợ. Nếu đóng gói nhiều binary, code loader phải chọn đúng artifact theo OS và architecture, đồng thời xử lý trường hợp không có bản phù hợp.

## 2. Xác định môi trường runtime thực tế

Trước khi debug native loading, ghi lại môi trường của đúng JVM process. Không suy ra OS hoặc CPU từ máy phát triển hay từ tên container image.

### 2.1. Thu thập thông tin từ Java

Có thể ghi các system properties sau khi ứng dụng khởi động:

~~~java
public final class RuntimeEnvironment {
    public static void print() {
        String[] keys = {
            "java.version",
            "java.runtime.version",
            "java.vendor",
            "java.vm.name",
            "java.vm.version",
            "os.name",
            "os.version",
            "os.arch",
            "sun.arch.data.model",
            "file.separator",
            "path.separator",
            "line.separator",
            "java.library.path"
        };

        for (String key : keys) {
            System.out.println(
                key + "=" + System.getProperty(key, "<not available>")
            );
        }
    }
}
~~~

Không phải mọi property đều là API chuẩn có cam kết giống nhau trên mọi vendor. Ví dụ os.arch thường là tên kiến trúc mà JVM báo, không phải danh sách đầy đủ CPU features. Hãy kết hợp với OS tools khi cần xác minh ABI hoặc instruction set.

### 2.2. Thu thập thông tin từ JVM process

Các lệnh hữu ích:

~~~shell
java -version
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> VM.system_properties
~~~

Thông tin cần lưu:
- JDK vendor và build.
- Java feature version và runtime patch version.
- JVM implementation.
- Các flags ảnh hưởng container, CPU hoặc native access.
- System properties.
- PID, command line và thời điểm khởi động.

Một máy có nhiều JDK có thể chạy ứng dụng bằng runtime khác với kết quả của lệnh java trong terminal. Kiểm tra executable thực sự được service manager, container entrypoint hoặc process supervisor gọi.

### 2.3. Thu thập thông tin từ hệ điều hành

Linux:

~~~shell
uname -a
uname -m
getconf LONG_BIT
cat /etc/os-release
lscpu
~~~

macOS:

~~~shell
uname -a
uname -m
sw_vers
sysctl -a | grep machdep.cpu
~~~

Windows PowerShell:

~~~powershell
[System.Runtime.InteropServices.RuntimeInformation]::OSDescription
[System.Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture
[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
Get-CimInstance Win32_OperatingSystem
Get-CimInstance Win32_Processor
~~~

Các công cụ và field có thể khác theo bản phân phối hoặc quyền truy cập. Trong container, uname có thể phản ánh kernel host, trong khi userland libraries đến từ container image. Phải ghi nhận cả host kernel, container userland và kiến trúc process.

## 3. Hệ điều hành: binary format, loader và runtime

Các hệ điều hành sử dụng định dạng executable và dynamic library khác nhau.

| Hệ điều hành | Executable / library format | Dynamic loader hoặc cơ chế liên quan |
|---|---|---|
| Linux | ELF, shared object thường có đuôi .so | ELF interpreter và dynamic linker/loader |
| Windows | PE/COFF, dynamic library thường là .dll | Windows loader |
| macOS | Mach-O, dynamic library thường là .dylib | dyld |

Đuôi file không chứng minh binary có đúng định dạng hoặc kiến trúc. Một file tên libfoo.so vẫn có thể là ELF cho AArch64 trong khi JVM process chạy x86-64.

### 3.1. Linux

Linux native libraries thường là ELF shared objects. Dynamic linker giải quyết dependency theo SONAME, RPATH/RUNPATH, loader cache và các đường dẫn cấu hình.

Những điểm cần kiểm tra:
- ELF class: 32-bit hay 64-bit.
- Machine architecture: x86-64, AArch64, ARM, RISC-V hoặc kiến trúc khác.
- Dynamic dependencies.
- Required symbol versions.
- glibc hoặc musl compatibility.
- RPATH/RUNPATH và library search path.
- Permission và mount options.

Các công cụ:
~~~shell
file libnative.so
readelf -h libnative.so
readelf -d libnative.so
readelf --version-info libnative.so
ldd libnative.so
~~~

Lưu ý: không chạy ldd trên một binary không tin cậy. Tùy implementation, ldd có thể kích hoạt việc thực thi loader hoặc code của binary. Với artifact không tin cậy, ưu tiên file và readelf để kiểm tra tĩnh; dùng ldd chỉ với binary đã tin cậy trong môi trường kiểm soát.

### 3.2. Windows

Windows native library thường là DLL theo định dạng PE. Việc nạp có thể thất bại do:
- Sai machine type (x64, ARM64, x86).
- Thiếu dependent DLL.
- Thiếu Visual C++ Redistributable hoặc runtime tương ứng.
- DLL search path không chứa thư mục cần thiết.
- Phiên bản export/import symbol không tương thích.
- Quyền truy cập, policy hoặc endpoint protection.

Công cụ:
~~~powershell
dumpbin /headers native.dll
dumpbin /dependents native.dll
where.exe native.dll
Get-Process -Id <pid>
~~~

dumpbin thuộc bộ công cụ Visual Studio. Nếu không có, dùng công cụ phân tích PE tương thích. Process Monitor có thể giúp tìm DLL lookup failure và đường dẫn mà loader đã thử.

### 3.3. macOS

macOS native libraries thường dùng Mach-O. Kiểm tra:
~~~shell
file libnative.dylib
otool -L libnative.dylib
otool -hv libnative.dylib
lipo -info libnative.dylib
codesign -dv --verbose=4 libnative.dylib
~~~

Apple Silicon thường chạy ARM64; máy Intel dùng x86-64. Một số binary universal chứa nhiều architecture slices. Một binary chỉ có x86-64 có thể chạy qua Rosetta trên môi trường hỗ trợ, nhưng không nên mặc định Rosetta có sẵn trong production hoặc container.

Các policy code signing, notarization, hardened runtime và library validation có thể ảnh hưởng khả năng nạp code. Cần kiểm tra signing policy của ứng dụng và library.

## 4. CPU architecture và instruction set

CPU architecture xác định instruction set cơ bản và calling convention ở mức native. Những kiến trúc thường gặp:
- x86-64 / AMD64.
- AArch64 / ARM64.
- x86 32-bit.
- ARM 32-bit.
- RISC-V 64-bit.

JVM có thể chạy bytecode trên các architecture được build hỗ trợ. Nhưng native library phải có binary đúng kiến trúc và đúng ABI của process.

### 4.1. Kiến trúc OS và kiến trúc process

Một OS 64-bit có thể hỗ trợ process 32-bit trong một số cấu hình. Vì vậy, OS architecture và process architecture không nhất thiết giống nhau.

Các trường cần phân biệt:
- Host CPU architecture.
- Kernel architecture.
- Userland architecture.
- JVM process architecture.
- Native library architecture.

JNI library phải tương thích với process architecture của JVM. Một JVM 32-bit không thể nạp native library 64-bit chỉ vì OS là 64-bit.

### 4.2. CPU feature flags

Cùng là x86-64 nhưng CPU có thể hỗ trợ tập instruction khác nhau:
- SSE2, SSE4.x.
- AVX, AVX2.
- AVX-512 subsets.
- AES-NI.
- BMI, FMA.

ARM64 có thể có các feature extensions khác nhau như crypto, SVE hoặc các extension theo platform.

Native binary được compile với target CPU quá mới có thể gặp Illegal instruction khi chạy trên CPU cũ hơn. Đây không phải lỗi bytecode Java; process đã thực thi một instruction mà CPU không hỗ trợ.

Trên Linux có thể xem:

~~~shell
lscpu
grep -m1 -E 'flags|Features' /proc/cpuinfo
~~~

Trên macOS:
~~~shell
sysctl -a | grep machdep.cpu
~~~

Trên Windows có thể dùng công cụ vendor hoặc API hệ thống để xác định feature set. Đừng chỉ dựa vào model name; máy ảo, hypervisor và cloud instance có thể expose feature set khác host vật lý.

### 4.3. JIT và CPU feature detection

HotSpot JIT có thể chọn code generation dựa trên CPU features mà runtime nhìn thấy. JVM có thể tối ưu một số operation bằng vector instructions hoặc intrinsics khi phần cứng hỗ trợ.

Điều này khác với native library được build sẵn:
- JIT code được sinh theo runtime CPU feature detection và JVM implementation.
- Native library thường được biên dịch trước cho một target architecture/feature baseline.
- Một binary dùng instruction quá mới có thể thất bại trước khi Java code có cơ hội xử lý.
- Một số thư viện cung cấp nhiều implementation và chọn runtime dispatch.

Không nên vô hiệu hóa JIT để xử lý Illegal instruction từ JNI library nếu bằng chứng cho thấy lỗi nằm trong native code. Xác định instruction pointer, module và stack trong crash report.

### 4.4. Chọn CPU baseline khi build native

Dùng target baseline tương thích với tập CPU nhỏ nhất mà sản phẩm cam kết hỗ trợ. Tránh compile toàn bộ library với native machine flags nếu artifact phải chạy trên nhiều đời CPU.

Một số build toolchain hỗ trợ:
- Target architecture cụ thể.
- CPU baseline.
- Runtime dispatch cho implementation tối ưu.
- Tách object file theo feature set.
- Kiểm tra feature trước khi gọi code path chuyên biệt.

Tài liệu compiler và vendor CPU cần được xem xét khi chọn baseline. Tên flag cụ thể phụ thuộc GCC, Clang, MSVC và toolchain.

## 5. ABI, calling convention và data layout

ABI (Application Binary Interface) quy định cách các thành phần native tương tác ở mức binary:
- Calling convention và cách truyền argument/return value.
- Register usage và stack alignment.
- Kích thước, alignment và layout của type.
- Name mangling.
- Symbol visibility và linking.
- Exception/unwind conventions.
- C++ runtime compatibility.

Hai thư viện cùng kiến trúc CPU nhưng ABI không tương thích vẫn có thể không liên kết hoặc gây lỗi runtime.

### 5.1. 32-bit và 64-bit data model

Các hệ thống có thể dùng data model khác nhau như LP64 hoặc LLP64.

Ví dụ phổ biến:
- Unix-like 64-bit thường dùng LP64: long và pointer là 64-bit.
- Windows 64-bit thường dùng LLP64: long vẫn 32-bit, pointer là 64-bit.

Không giả định C long luôn có cùng kích thước trên mọi OS 64-bit. Điều này đặc biệt quan trọng khi ánh xạ C types trong JNI hoặc FFM.

### 5.2. C type và Java type không phải lúc nào cũng ánh xạ trực tiếp

Ví dụ:
- C int thường là 32-bit trên các ABI phổ biến, nhưng phải xác minh ABI.
- C long có kích thước phụ thuộc data model.
- size_t có kích thước theo pointer width.
- void* là pointer.
- C struct có padding và alignment.
- enum representation phụ thuộc compiler/ABI.
- C string là chuỗi byte với encoding convention do API quy định.

Trong FFM, dùng ValueLayout và MemoryLayout phù hợp với ABI thay vì tự giả định kích thước. Trong JNI, dùng đúng JNI types và không ép pointer thành Java int trên process 64-bit.

### 5.3. Calling convention

Calling convention xác định argument được truyền qua register hay stack, ai bảo toàn register và cách trả kết quả. FFM Linker cần FunctionDescriptor và Linker.Option phù hợp với native ABI của platform.

Không gọi một hàm native bằng descriptor chỉ dựa trên tên hàm. Cần xác định:
- Prototype chính xác.
- Return type.
- Argument type.
- Variadic hay fixed-arity.
- Struct layout.
- Alignment.
- Calling convention/ABI.
- Ownership và lifetime của pointer.

Sai descriptor có thể gây crash, stack corruption hoặc dữ liệu sai thay vì một exception Java dễ hiểu.

## 6. Thư viện hệ thống và runtime dependencies

Native library thường phụ thuộc vào các thư viện khác. Một shared object có thể tồn tại nhưng vẫn không load được vì thiếu dependency gián tiếp.

### 6.1. Linux: glibc và musl

Các distribution Linux có thể dùng glibc hoặc musl libc. Ví dụ, nhiều image Debian/Ubuntu dùng glibc; Alpine Linux thường dùng musl.

Một binary được build với glibc có thể không chạy trực tiếp trên Alpine nếu không có compatibility layer phù hợp. Ngược lại, binary build cho musl có thể không tương thích với môi trường glibc nếu nó dựa vào semantics hoặc symbol cụ thể.

Ngoài libc, có thể còn phụ thuộc:
- libstdc++.
- libgcc_s.
- OpenSSL/libcrypto.
- zlib.
- libstdc++ symbol versions.
- libgcc ABI.
- Graphics, database hoặc media libraries.

Kiểm tra dynamic dependencies và symbol versions. Không giải quyết bằng cách copy ngẫu nhiên một file .so vào image vì có thể tạo xung đột ABI hoặc dependency chain.

### 6.2. Windows runtime dependencies

DLL native có thể phụ thuộc:
- Visual C++ runtime.
- Universal C Runtime.
- Windows API version.
- DLL khác do vendor cung cấp.
- Side-by-side assembly hoặc manifest.

Đóng gói đúng DLL và redistributable theo license/vendor guidance. Không chép DLL hệ thống từ máy developer sang production để chữa thiếu dependency.

### 6.3. macOS frameworks và deployment target

Binary macOS có thể yêu cầu:
- Phiên bản macOS tối thiểu.
- Framework hệ thống cụ thể.
- Architecture slice phù hợp.
- Code signing và hardened runtime policy.
- Library path hoặc install name phù hợp.

Một binary build trên macOS mới có thể vô tình phụ thuộc API chưa tồn tại trên macOS cũ. Cấu hình deployment target và kiểm thử trên OS baseline là cần thiết.

## 7. JNI: nạp và liên kết native library

JNI cho phép Java gọi native code. Một thư viện JNI phải được build cho đúng OS, architecture, process bitness và ABI của JVM.

### 7.1. System.loadLibrary và System.load

Ví dụ:

~~~java
public final class NativeCodec {
    static {
        System.loadLibrary("codec");
    }

    public static native byte[] compress(byte[] input);
}
~~~

System.loadLibrary nhận logical library name. JVM tìm library theo platform naming convention và java.library.path/loader behavior tương ứng.

System.load nhận đường dẫn tuyệt đối tới file native library:

~~~java
System.load("/opt/app/native/libcodec.so");
~~~

Đường dẫn, separator và naming convention khác nhau giữa OS. Không hard-code .so khi ứng dụng phải chạy trên Windows hoặc macOS.

### 7.2. java.library.path

Có thể kiểm tra:

~~~java
System.out.println(System.getProperty("java.library.path"));
~~~

Đường tìm kiếm có thể chịu ảnh hưởng bởi startup flags và platform loader behavior. Không nên sửa java.library.path sau khi library đã được nạp và kỳ vọng mọi loader cache thay đổi theo.

Tổ chức native libraries ở một vị trí rõ ràng, đặt quyền truy cập phù hợp và ưu tiên đường dẫn tuyệt đối nếu packaging yêu cầu. Tránh đặt thư viện native trong thư mục mà người dùng không tin cậy có thể ghi.

### 7.3. Lỗi UnsatisfiedLinkError

Ví dụ:
- no codec in java.library.path.
- wrong ELF class.
- Can't load AMD 64-bit .dll on a IA 32-bit platform.
- undefined symbol.
- dependent shared library not found.
- symbol lookup error.

Mỗi lỗi có thể xuất phát từ một lớp khác nhau:
1. Không tìm thấy file.
2. Tìm thấy file nhưng sai định dạng/architecture.
3. Loader tìm thấy binary nhưng thiếu dependency.
4. Dependency tồn tại nhưng symbol/version không khớp.
5. Library load được nhưng JNI method binding không khớp.
6. Library được load nhưng native function lỗi khi thực thi.

Không xử lý mọi UnsatisfiedLinkError bằng cách thêm thư mục vào java.library.path. Đọc message đầy đủ và xác định bước loader thất bại.

### 7.4. JNI library và class loader lifecycle

Native library được nạp gắn với semantics của class loader và JVM. Một số JVM hạn chế việc nạp cùng một native library vào nhiều class loaders để tránh xung đột trạng thái native.

Trong môi trường plugin/hot reload:
- Tránh để nhiều plugin generation cố nạp cùng một binary theo cách không tương thích.
- Đặt owner rõ cho native library.
- Quản lý callback và global references.
- Không giả định unload class loader sẽ unload native library ngay.
- Kiểm tra giới hạn của JDK và vendor.

Nếu library có global state, singleton native resources hoặc callback, lifecycle của nó cần được thiết kế rõ hơn một class Java thông thường.

## 8. FFM: ABI và native access theo JDK

Foreign Function and Memory API cho phép Java tương tác với native memory và gọi native function thông qua Linker/SymbolLookup. FFM được hoàn tất trong JDK 22 theo JEP 454.

### 8.1. FFM vẫn phụ thuộc OS/CPU/ABI

FFM giảm nhu cầu viết JNI glue code nhưng không làm native API trở thành portable tự động. Ứng dụng vẫn phải:
- Chọn đúng native library cho OS/architecture.
- Dùng đúng C ABI.
- Mô tả đúng FunctionDescriptor.
- Dùng đúng MemoryLayout và alignment.
- Quản lý pointer lifetime.
- Xử lý native error conventions.
- Đảm bảo native dependency tồn tại.

Một downcall descriptor sai có thể gây memory corruption hoặc crash.

### 8.2. Linker và canonical layouts

Linker cung cấp thông tin ABI và canonical layouts cho platform. Dùng layout từ Linker/ValueLayout thay vì giả định pointer hoặc C long có cùng kích thước trên mọi OS.

Ví dụ khái niệm:

~~~java
Linker linker = Linker.nativeLinker();
var addressLayout = linker.canonicalLayouts().get("void*");
var sizeTLayout = linker.canonicalLayouts().get("size_t");
~~~

Tên layout và cách dùng phụ thuộc API JDK cụ thể. Kiểm tra API documentation của JDK mục tiêu. Không hard-code kích thước pointer hoặc size_t nếu code phải chạy nhiều architecture.

### 8.3. Native access restrictions

Từ JDK 22, FFM là API final. JDK 24 tiếp tục thay đổi cảnh báo và kiểm soát native access cho JNI theo JEP 472. Ứng dụng cần xem xét native access configuration theo JDK đang chạy.

Với code trên classpath, có thể cần bật native access cho unnamed module:

~~~shell
java --enable-native-access=ALL-UNNAMED -jar app.jar
~~~

Với named modules, bật cho đúng module cần quyền. Không cấp native access rộng hơn cần thiết. Các chế độ cảnh báo/từ chối có thể thay đổi theo release; kiểm tra tài liệu JDK và startup warnings của đúng runtime.

### 8.4. JNI và FFM không thay thế kiểm thử ABI

Dù dùng JNI hay FFM, cần kiểm thử trên từng tổ hợp OS/CPU/ABI. FFM giúp mô tả native layout trong Java và có thể giảm boilerplate, nhưng không sửa một native library build sai architecture hoặc dependency thiếu.

## 9. Container image và userland compatibility

Container đóng gói userland libraries và application dependencies, nhưng vẫn dùng kernel host. Vì vậy, container không hoàn toàn độc lập với host OS/kernel.

### 9.1. Base image ảnh hưởng native compatibility

Ví dụ:
- Debian/Ubuntu images thường dùng glibc.
- Alpine images thường dùng musl.
- Distroless images giảm shell/tools nhưng vẫn có runtime libraries cần thiết.
- Custom images có thể loại bỏ dependency mà native library yêu cầu.

Chọn base image theo native dependencies, không chỉ theo kích thước image. Một image nhỏ hơn có thể không chứa libc hoặc runtime mà library cần.

### 9.2. Multi-architecture images

Container registry có thể lưu manifest list/index trỏ tới image theo architecture, ví dụ linux/amd64 và linux/arm64.

Kiểm tra:
~~~shell
docker buildx imagetools inspect <image>
docker image inspect <image>
~~~

Đảm bảo image chứa đúng JDK và native binaries cho architecture đích. Multi-arch Java image không tự làm cho native JAR dependency multi-arch. Nếu application JAR chỉ chứa libfoo.so cho amd64, chạy image arm64 vẫn thất bại.

### 9.3. Build native trong môi trường tương thích

Native binary nên được build trong toolchain có target rõ ràng:
- OS target.
- CPU architecture.
- ABI/libc baseline.
- Compiler version.
- C/C++ runtime.
- Minimum OS version.
- CPU feature baseline.

Cross-compilation có thể dùng, nhưng cần kiểm thử binary trên runtime target thật hoặc emulator phù hợp. Build thành công không chứng minh library có thể load trong production image.

### 9.4. Không dựa vào host library ngẫu nhiên

Một image có thể chạy trên máy developer vì host có sẵn thư viện thông qua bind mount hoặc shared path. Production image có thể thiếu dependency đó.

Kiểm thử container final image trong môi trường sạch:
- Không mount thư viện từ host ngoài yêu cầu.
- Chạy đúng user và permission.
- Dùng đúng entrypoint.
- Kiểm tra loader path.
- Kiểm tra OS release và libc.
- Thử startup và gọi thực sự native function, không chỉ load class.

## 10. Các khác biệt OS ở ngoài native binary

Ngay cả khi native library tương thích, ứng dụng vẫn có thể khác hành vi do OS APIs và file system.

### 10.1. Path và file name

Khác biệt thường gặp:
- Path separator: / và \.
- Path list separator: : và ;.
- Case sensitivity khác nhau.
- Reserved names trên Windows.
- Symlink và permission semantics.
- File locking và rename behavior.
- Unicode normalization trên một số filesystem.
- Maximum path length theo môi trường.

Dùng java.nio.file.Path và Files thay vì nối chuỗi path thủ công. Không giả định path là một chuỗi có thể nối bằng dấu slash.

### 10.2. Process execution

ProcessBuilder dùng executable và arguments của OS. Các lệnh shell không portable:
- bash/sh trên Linux.
- PowerShell/cmd trên Windows.
- zsh hoặc shell khác trên macOS.

Không ghép một command string rồi giả định mọi OS parse giống nhau. Dùng ProcessBuilder với executable và arguments tách biệt; nếu cần shell, chọn shell theo platform và xử lý quoting có chủ đích.

### 10.3. Signals, sockets và I/O

Các khác biệt OS có thể ảnh hưởng:
- Signal handling.
- Socket options.
- Epoll trên Linux.
- Kqueue trên BSD/macOS.
- IOCP trên Windows.
- File descriptor/handle limits.
- Unix domain sockets.
- File watcher behavior.

JDK thường cung cấp API portable nhưng implementation và tuning khác nhau. Khi framework dùng native transport (ví dụ event loop native), cần có fallback hoặc artifact riêng cho từng OS/architecture.

### 10.4. TLS và cryptography

TLS behavior có thể phụ thuộc:
- JDK security provider.
- Native crypto library.
- OS certificate store.
- OpenSSL version.
- Cipher availability.
- FIPS mode hoặc policy.
- System clock và trust store.

Một ứng dụng chạy được nhưng không kết nối TLS được có thể gặp incompatibility ở security provider/certificate layer, không phải native library load. Thu exception chain, provider list và TLS debug logs trong môi trường kiểm soát.

## 11. Native dependency trong framework và agent

Nhiều ứng dụng không tự viết JNI nhưng vẫn tải native code thông qua:
- Netty native transports.
- Compression libraries.
- Database drivers.
- Image/video processing libraries.
- Cryptography providers.
- Machine learning runtimes.
- Profiler/monitoring agents.
- Container security agents.

### 11.1. Xác định native dependency gián tiếp

Không chỉ tìm từ khóa System.loadLibrary trong source. Cần xem:
- Dependency tree của build tool.
- JAR contents và native resource paths.
- Startup log của framework.
- Loaded modules/shared libraries của process.
- Native agent command-line flags.
- SBOM hoặc dependency inventory.

Một số thư viện giải nén native binary vào temporary directory trước khi load. Khi container filesystem read-only hoặc noexec, quá trình này có thể thất bại dù binary đúng kiến trúc.

### 11.2. Temporary directory và quyền truy cập

Kiểm tra:
- java.io.tmpdir.
- Thư mục có tồn tại không.
- Process user có quyền ghi không.
- Mount có read-only không.
- noexec có chặn việc nạp executable mapping không.
- Disk quota còn đủ không.
- Security policy có chặn file extraction không.

Không mở quyền toàn filesystem để chữa lỗi. Chỉ cấp quyền tối thiểu cho thư mục mà ứng dụng cần.

### 11.3. Java agents và native agents

Java agent dùng instrumentation API và thường là bytecode-level, nhưng agent có thể kéo theo native libraries. Native JVMTI agent thường được nạp bằng tùy chọn agent thích hợp và phải tương thích với OS/CPU/JDK.

Profiler hoạt động trên laptop không đảm bảo chạy được trong production image. Xác minh:
- Agent binary architecture.
- JDK version support.
- JVMTI compatibility.
- Native dependencies.
- Container permissions/capabilities.
- ptrace/security restrictions nếu công cụ yêu cầu.

## 12. Chẩn đoán lỗi native loading theo lớp

Khi startup báo UnsatisfiedLinkError hoặc process crash trong native code, đi theo thứ tự để xác định chính xác bước thất bại.

### 12.1. Bước 1: xác nhận runtime identity

Thu:
- JDK vendor/version/build.
- OS release và kernel.
- Process architecture và bitness.
- Container image/base image.
- JVM flags và java.library.path.
- User, working directory và mount permissions.

Không dùng kết quả từ máy build thay cho process production.

### 12.2. Bước 2: xác nhận binary format và architecture

Linux:
~~~shell
file libnative.so
readelf -h libnative.so
~~~

macOS:
~~~shell
file libnative.dylib
lipo -info libnative.dylib
~~~

Windows:
~~~powershell
dumpbin /headers native.dll
~~~

Nếu architecture hoặc binary format sai, thay bằng artifact đúng. Thêm path không thể sửa sai machine type.

### 12.3. Bước 3: kiểm tra dependency chain

Linux:
~~~shell
readelf -d libnative.so
readelf --version-info libnative.so
ldd libnative.so
~~~

macOS:
~~~shell
otool -L libnative.dylib
~~~

Windows:
~~~powershell
dumpbin /dependents native.dll
~~~

Xác định dependency nào thiếu hoặc symbol version nào không tương thích. Kiểm tra cả dependency gián tiếp.

### 12.4. Bước 4: quan sát dynamic loader

Linux có thể bật diagnostics trong một lần chạy kiểm soát:

~~~shell
LD_DEBUG=libs java -jar app.jar
~~~

Có thể dùng strace để theo dõi file lookup và system calls nếu có quyền:

~~~shell
strace -f -e trace=openat,access,execve java -jar app.jar
~~~

macOS có các biến diagnostics của dyld nhưng bị giới hạn bởi security policy và SIP tùy môi trường. Windows có thể dùng Process Monitor để xem DLL search attempts.

Không bật loader tracing lâu dài trên production vì log có thể rất lớn và lộ đường dẫn nội bộ.

### 12.5. Bước 5: phân biệt load failure với native crash

- UnsatisfiedLinkError: library hoặc symbol không được resolve theo cơ chế JNI/loader.
- NoClassDefFoundError: Java class/resource dependency có thể thiếu, dù đôi khi xảy ra trong wrapper code quanh native loading.
- SIGSEGV / EXCEPTION_ACCESS_VIOLATION: có thể là native memory access bug.
- Illegal instruction: CPU không hỗ trợ instruction hoặc binary chọn sai feature path.
- hs_err_pid log: cung cấp native stack, problematic frame, loaded libraries và JVM environment khi HotSpot ghi được fatal error report.

Nếu process crash sau khi library load thành công, điều tra native code, ABI, pointer lifetime, thread safety và CPU instructions; không dừng ở kiểm tra java.library.path.

## 13. Kiểm thử compatibility matrix

Một ứng dụng cần công bố rõ các tổ hợp được hỗ trợ thay vì nói chung chung là chạy trên Java 21.

### 13.1. Ma trận tối thiểu

| Dimension | Ví dụ giá trị cần kiểm tra |
|---|---|
| JDK | Vendor, feature version, patch/build |
| OS | Linux distribution/release, Windows version, macOS version |
| CPU | x86-64, AArch64; feature baseline |
| Process bitness | 64-bit hoặc 32-bit nếu còn hỗ trợ |
| libc/runtime | glibc version, musl, Windows runtime, macOS deployment target |
| Native dependency | Version, architecture, ABI, checksum |
| Container | Base image, manifest platform, runtime configuration |
| Security | Native access flags, code signing, filesystem permissions |
| Workload | Startup, native function execution, concurrency, shutdown |

Không cần kiểm thử mọi tổ hợp có thể tưởng tượng. Chọn baseline và các tổ hợp được cam kết hỗ trợ, cộng thêm môi trường có rủi ro cao như Alpine/musl, ARM64 hoặc container read-only.

### 13.2. Test stages

1. **Build test:** xác nhận toolchain tạo artifact cho target architecture.
2. **Static inspection:** kiểm tra format, machine type, dynamic dependencies và symbol versions.
3. **Load test:** khởi động JVM và nạp native library.
4. **Functional test:** gọi native functions với input đại diện.
5. **Stress test:** concurrency, memory ownership, error paths và long-running calls.
6. **Shutdown test:** giải phóng resource, callback và native threads.
7. **Container test:** chạy final image với user/permissions/limits thực tế.
8. **Compatibility test:** chạy trên mỗi OS/JDK/CPU baseline được hỗ trợ.

Load thành công chưa chứng minh library đúng. Một ABI mismatch có thể chỉ gây corruption khi gọi một function hoặc truyền struct cụ thể.

### 13.3. Test cả negative paths

Cần kiểm tra:
- Không có native binary tương ứng.
- Binary sai architecture.
- Dependency bị thiếu.
- Permission bị từ chối.
- Temporary directory read-only/noexec.
- Native function trả error code.
- Native function ném signal/crash do input lỗi.
- Shutdown trong khi native call đang chạy.
- Nhiều class loaders hoặc nhiều thread cùng truy cập library.

Negative tests giúp lỗi compatibility xuất hiện ở CI thay vì production.

## 14. Thiết kế packaging đa nền tảng

Có một số chiến lược đóng gói:

### 14.1. Một artifact cho mỗi OS/architecture

Ví dụ:
- app-linux-x86_64.tar.gz.
- app-linux-aarch64.tar.gz.
- app-windows-x86_64.zip.
- app-macos-aarch64.tar.gz.

Ưu điểm là dependency native rõ ràng và dễ kiểm soát. Nhược điểm là số artifact tăng.

### 14.2. Một JAR chứa nhiều native variants

JAR có thể chứa:
~~~text
META-INF/native/linux-x86_64/libcodec.so
META-INF/native/linux-aarch64/libcodec.so
META-INF/native/windows-x86_64/codec.dll
META-INF/native/macos-aarch64/libcodec.dylib
~~~

Loader chọn variant dựa trên OS/architecture, giải nén vào thư mục tạm hoặc thư mục cache, kiểm tra checksum và nạp thư viện.

Cần xử lý:
- OS/architecture mapping chính xác.
- Process bitness.
- Cache directory và permissions.
- Atomic extraction.
- File locking khi nhiều process khởi động.
- Version/checksum để tránh load stale library.
- Read-only/noexec container.
- Không giải nén binary từ nguồn không tin cậy.

### 14.3. Container image multi-arch

Build image riêng cho từng architecture và publish manifest list/index. Mỗi image cần có:
- JDK đúng architecture.
- Native libraries đúng ABI.
- Base image tương thích.
- Entrypoint và permissions giống nhau.
- Smoke tests trên architecture tương ứng.

Không chỉ đổi manifest metadata mà giữ nguyên binary amd64 bên trong image arm64.

### 14.4. SBOM và provenance

Native dependencies cần được kiểm kê cùng version và license. SBOM nên bao gồm:
- Java dependencies.
- Native shared libraries.
- OS packages.
- Compiler/runtime libraries.
- Agent binaries.
- Architecture và source provenance.
- Checksums hoặc artifact digest.

Khi một native library được nâng version, kiểm thử compatibility và security trên tất cả target đã cam kết.

## 15. Bảo mật khi nạp native code

Native library chạy trong process với quyền của ứng dụng và có thể truy cập memory trực tiếp. Sai pointer hoặc native bug có thể làm hỏng toàn bộ JVM process.

Các nguyên tắc:
- Chỉ nạp binary từ nguồn tin cậy và được xác minh integrity.
- Dùng thư mục native library không cho user không tin cậy ghi.
- Tránh library path có thư mục hiện hành hoặc writable directory không kiểm soát.
- Pin version và checksum.
- Quản lý code signing/notarization trên platform cần thiết.
- Giới hạn native access theo module và chính sách JDK.
- Không truyền pointer hoặc buffer sau khi lifetime đã kết thúc.
- Cập nhật native dependencies theo security advisories.
- Tách workload native rủi ro cao sang process riêng khi cần isolation.

JNI và FFM không tạo sandbox cho native code. Một native library có thể crash JVM, đọc/ghi memory không hợp lệ hoặc thực hiện thao tác hệ thống theo quyền process.

## 16. Ví dụ tình huống và cách xử lý

### 16.1. UnsatisfiedLinkError trên Alpine Linux

Triệu chứng:
- JAR chạy trên Ubuntu.
- Cùng JAR trong Alpine báo không load được native library.
- File .so tồn tại và đúng x86-64.

Giả thuyết:
- Binary được build phụ thuộc glibc nhưng image dùng musl.
- Dependency gián tiếp hoặc symbol version không tồn tại.

Kiểm tra:
1. file và readelf -h để xác nhận ELF architecture.
2. readelf -d và --version-info để xem dependencies/symbol versions.
3. Xác định libc của image.
4. Dùng artifact build cho musl hoặc chọn base image tương thích.
5. Chạy functional test trong final image.

### 16.2. Illegal instruction trên một node ARM/CPU cũ

Triệu chứng:
- Native function chạy trên node mới nhưng crash trên node cũ.
- hs_err_pid log cho thấy problematic frame trong native library.
- CPU báo thiếu feature mà binary sử dụng.

Giả thuyết:
- Binary được compile với CPU baseline quá mới hoặc runtime dispatch chọn nhầm implementation.

Khắc phục:
- Build lại với baseline hỗ trợ.
- Dùng runtime feature detection.
- Test trên CPU baseline thấp nhất được cam kết.
- Không chỉ tăng JDK version nếu instruction nằm trong native library.

### 16.3. DLL load thất bại trên Windows

Triệu chứng:
- Java báo UnsatisfiedLinkError.
- DLL chính tồn tại nhưng loader báo không tìm thấy module.

Giả thuyết:
- Một dependency DLL bị thiếu.
- Sai architecture hoặc thiếu Visual C++ runtime.
- Search path không đúng.

Khắc phục:
- Dùng dumpbin /dependents.
- Dùng Process Monitor để xem DLL lookup.
- Cài/đóng gói redistributable theo hướng dẫn vendor.
- Xác nhận JVM và DLL cùng process architecture.

### 16.4. Native agent chạy trên laptop nhưng fail trong container

Triệu chứng:
- Agent được load trên máy developer.
- Trong container, agent không tìm được dependency hoặc không thể ghi file tạm.
- Image chạy non-root và filesystem read-only.

Giả thuyết:
- Thiếu runtime package.
- Temporary directory không writable.
- Agent cần native capability/ptrace bị policy chặn.
- Binary không đúng architecture.

Khắc phục:
- Kiểm tra dependency chain và agent docs.
- Cấp writable temp volume riêng với permission tối thiểu.
- Xác nhận security capabilities cần thiết.
- Dùng agent build hỗ trợ OS/CPU/JDK tương ứng.

## 17. Checklist trước khi phát hành

### Runtime identity
- [ ] JDK vendor, feature version, patch/build đã được xác nhận.
- [ ] OS release và kernel baseline được ghi lại.
- [ ] JVM process architecture và bitness đúng.
- [ ] Container userland/libc được xác nhận.

### Native artifacts
- [ ] Mỗi library đúng binary format và architecture.
- [ ] ABI/calling convention/data layout được kiểm tra.
- [ ] Dynamic dependencies và symbol versions đầy đủ.
- [ ] CPU feature baseline tương thích.
- [ ] Checksums, version và provenance được ghi nhận.

### Packaging and loading
- [ ] Library path và temporary directory đúng.
- [ ] Quyền ghi/execute phù hợp với container security.
- [ ] Không phụ thuộc thư viện ngẫu nhiên trên host.
- [ ] Multi-arch image chứa đúng native artifacts.
- [ ] Native access flags/module policy phù hợp JDK.

### Runtime validation
- [ ] Startup/load smoke test pass.
- [ ] Native function functional tests pass.
- [ ] Stress/concurrency tests pass.
- [ ] Error paths và shutdown cleanup được kiểm tra.
- [ ] Crash logs và diagnostics có thể thu thập.

### Operations
- [ ] Compatibility matrix được công bố.
- [ ] SBOM gồm native dependencies.
- [ ] Monitoring ghi runtime identity.
- [ ] Rollback artifact khả dụng.
- [ ] Production image được test trong môi trường sạch.

## 18. Ghi nhớ

- Java bytecode portable không đồng nghĩa toàn bộ ứng dụng có native dependencies portable.
- JNI, FFM, native agents và executable phụ phụ thuộc OS, CPU, ABI và runtime libraries.
- Xác định đúng JDK vendor/build, OS, kernel, userland, process architecture và bitness của process.
- Linux ELF/.so, Windows PE/DLL và macOS Mach-O/.dylib có loader và dependency semantics khác nhau.
- CPU architecture không đủ; native binary còn có thể yêu cầu instruction set như AVX2 hoặc ARM extensions.
- JIT code generation dựa trên runtime CPU features khác với native binary build sẵn.
- ABI quy định calling convention, data layout, alignment, symbol và runtime compatibility.
- C long, size_t và pointer không có kích thước giống nhau trên mọi data model; dùng layout đúng ABI trong FFM/JNI.
- glibc và musl không thể được xem là thay thế tương đương cho mọi native binary.
- Kiểm tra dependency chain bằng file/readelf/otool/dumpbin và dynamic loader diagnostics phù hợp OS.
- UnsatisfiedLinkError có thể do file không tìm thấy, sai architecture, thiếu dependency hoặc symbol mismatch.
- JEP 454 hoàn tất FFM trong JDK 22; JEP 472 thay đổi cảnh báo native access cho JNI trong JDK 24.
- Container image cần chứa đúng native dependencies; multi-arch Java image không tự làm native JAR dependency multi-arch.
- Test trên final image, đúng user, permissions, libc và CPU baseline.
- Kiểm thử load thành công chưa đủ; phải gọi function, stress, error path và shutdown.
- Native code chạy trong quyền process và có thể crash JVM; chỉ nạp artifact tin cậy, có provenance và checksum.
- Công bố compatibility matrix theo tổ hợp JDK/OS/CPU/ABI/native dependency thay vì cam kết chung chung.

Khi một ứng dụng Java không chạy được trên môi trường mới, hãy tách lớp bytecode khỏi lớp native. Xác định runtime identity, kiểm tra binary format và architecture, xác minh ABI cùng dependency chain, rồi thử native function trong final image. Ma trận compatibility được kiểm thử trên các baseline được hỗ trợ sẽ giúp lỗi loader, CPU instruction và native runtime xuất hiện trước khi phát hành.

## Tài liệu tham khảo

- Java Native Interface Specification: https://docs.oracle.com/en/java/javase/24/docs/specs/jni/
- Foreign Function and Memory API: https://docs.oracle.com/en/java/javase/24/core/foreign-function-and-memory-api.html
- JEP 454 — Foreign Function and Memory API: https://openjdk.org/jeps/454
- JEP 472 — Prepare to Restrict the Use of JNI: https://openjdk.org/jeps/472
- Linux ELF documentation: https://man7.org/linux/man-pages/man5/elf.5.html
- Linux dynamic linker documentation: https://man7.org/linux/man-pages/man8/ld.so.8.html
- Docker multi-platform builds: https://docs.docker.com/build/building/multi-platform/
- Microsoft DLL search order: https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-search-order
- Apple universal binaries: https://developer.apple.com/documentation/apple-silicon/building-a-universal-macos-binary

