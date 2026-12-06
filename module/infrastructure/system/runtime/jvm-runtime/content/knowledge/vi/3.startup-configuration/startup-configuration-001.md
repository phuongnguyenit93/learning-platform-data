# Java launcher và các bước tạo một tiến trình JVM

Khi chạy một chương trình Java, lệnh `java` khởi động một tiến trình của hệ điều hành, nạp môi trường chạy Java vào tiến trình đó, tạo một máy ảo Java (JVM), rồi yêu cầu JVM nạp và thực thi điểm vào của ứng dụng. Chuỗi hoạt động này nối cấu hình lúc khởi động với những phần còn lại của runtime: nạp lớp, thực thi bytecode, biên dịch JIT, quản lý bộ nhớ, garbage collection và quản lý luồng.

Hiểu rõ quá trình khởi động giúp trả lời những câu hỏi thường gặp: Vì sao chương trình không tìm thấy lớp chính? Vì sao một tùy chọn JVM bị từ chối? `-Xmx` giới hạn phần bộ nhớ nào? Vì sao phương thức `main` đã kết thúc mà tiến trình vẫn chạy? Những câu trả lời nằm ở việc phân biệt launcher, tiến trình hệ điều hành và JVM.

## 1. Phân biệt Java launcher, tiến trình và JVM

**Java launcher** là chương trình native mà người dùng gọi bằng lệnh `java`. Tệp thực thi thường có tên `java.exe` trên Windows và `java` trên Linux hoặc macOS. Launcher đọc tham số, xác định runtime cần dùng, xử lý chế độ chạy và khởi tạo JVM.

**Tiến trình hệ điều hành** là đơn vị được hệ điều hành tạo ra khi chạy chương trình `java`. Tiến trình này có không gian địa chỉ ảo, mã native, các luồng hệ điều hành và những tài nguyên như tệp, socket. JVM thường được khởi tạo bên trong chính tiến trình đó.

**JVM** là môi trường thực thi bytecode Java. JVM quản lý heap, metadata của lớp, luồng Java, bộ thu gom rác, trình thông dịch, bộ biên dịch JIT và các cấu trúc runtime khác. JVM không đồng nghĩa với toàn bộ tiến trình: tiến trình còn chứa launcher, thư viện native, bộ nhớ native và những thành phần của hệ điều hành.

Vì vậy, với cách chạy thông thường:

- Hệ điều hành tạo tiến trình để chạy chương trình `java`.
- Launcher khởi tạo một JVM bên trong tiến trình đó.
- JVM chạy ứng dụng và các luồng của ứng dụng.
- Khi JVM kết thúc, tiến trình `java` cũng kết thúc và trả mã thoát cho hệ điều hành.

Một chương trình native cũng có thể nhúng JVM thông qua JNI Invocation API. Trong trường hợp đó, chương trình native đã có tiến trình trước, sau đó gọi API như `JNI_CreateJavaVM` để tạo JVM bên trong tiến trình. Đây là một cách dùng khác với việc người dùng gọi trực tiếp lệnh `java`.

## 2. Cú pháp và các chế độ chạy của launcher

Launcher hỗ trợ một số dạng lệnh chính:

```text
java [options] <mainclass> [args...]
java [options] -jar <jarfile> [args...]
java [options] -m <module>[/<mainclass>] [args...]
java [options] <source-file> [args...]
```

Dạng thứ nhất chạy một lớp có phương thức điểm vào. Dạng `-jar` chạy ứng dụng được đóng gói trong JAR. Dạng `-m` hoặc `--module` chạy một module trên module path. Chế độ source-file cho phép chạy trực tiếp một tệp nguồn Java trên các phiên bản JDK hỗ trợ chế độ này.

Launcher phân biệt **tùy chọn của launcher/JVM** với **đối số của ứng dụng** dựa trên vị trí của điểm vào. Các tùy chọn như `-Xmx` và `-D` phải đứng trước tên lớp, `-jar` hoặc `-m`. Những đối số đứng sau điểm vào được chuyển cho ứng dụng và xuất hiện trong `main(String[] args)`.

Ví dụ:

```bash
java -Xms128m -Xmx512m -Dapp.env=dev -cp out com.example.Hello one two
```

Trong lệnh trên:

| Thành phần | Ý nghĩa |
|---|---|
| `-Xms128m` | Đặt kích thước heap ban đầu theo cấu hình của JVM. |
| `-Xmx512m` | Đặt giới hạn tối đa của Java heap. |
| `-Dapp.env=dev` | Tạo system property `app.env` có giá trị `dev`. |
| `-cp out` | Thêm thư mục `out` vào class path. |
| `com.example.Hello` | Lớp được launcher yêu cầu chạy. |
| `one two` | Hai đối số ứng dụng, được chuyển vào mảng `args`. |

Các nhóm tùy chọn thường gặp:

| Nhóm | Ví dụ | Tác động chính |
|---|---|---|
| Chọn điểm vào | `-jar`, `-m` | Chọn JAR hoặc module làm ứng dụng cần chạy. |
| Tìm lớp/module | `-cp`, `--class-path`, `-p`, `--module-path` | Xác định nơi tìm lớp hoặc module. |
| System property | `-Dname=value` | Cung cấp cấu hình đọc được bằng `System.getProperty`. |
| Bộ nhớ | `-Xms`, `-Xmx` | Cấu hình heap ban đầu và giới hạn heap tối đa. |
| Luồng | `-Xss` | Cấu hình kích thước stack cho luồng Java theo triển khai JVM. |
| Tùy chọn nâng cao | `-XX:...` | Điều chỉnh GC, JIT, logging và các chi tiết của JVM cụ thể. |

`-X` và `-XX` thường là các tùy chọn phụ thuộc triển khai. Cú pháp hoặc hành vi có thể khác giữa các nhà cung cấp và phiên bản JVM. Khi triển khai ứng dụng, hãy kiểm tra tùy chọn với đúng bản JDK đang chạy thay vì mặc định rằng mọi JVM đều hỗ trợ giống nhau.

### 2.1 Class path, JAR và module path

**Class path** là danh sách thư mục hoặc JAR mà class loader dùng để tìm các lớp theo cơ chế class path. Có thể đặt bằng `-cp` hoặc `--class-path`:

```bash
# Linux/macOS
java -cp "out:lib/*" com.example.Main

# Windows
java -cp "out;lib/*" com.example.Main
```

Trên Windows, dấu phân tách các phần tử class path là dấu chấm phẩy (`;`); trên Linux và macOS là dấu hai chấm (`:`). Dấu ngoặc kép giúp shell xử lý đường dẫn có ký tự đặc biệt hoặc khoảng trắng.

Với `-jar`, launcher đọc thuộc tính `Main-Class` trong manifest của JAR để xác định lớp chính:

```bash
java -Dapp.env=prod -jar app.jar one
```

Trong chế độ này, class path do `-cp` hoặc `CLASSPATH` cung cấp không được dùng để tìm các lớp ứng dụng như khi chạy lớp trực tiếp. Nếu ứng dụng cần thư viện phụ thuộc, có thể đóng gói chúng, khai báo class path phù hợp trong manifest hoặc chọn cách khởi chạy khác.

**Module path** dùng để tìm các module Java. Ví dụ:

```bash
java --module-path mods -m com.example.app/com.example.Main
```

Launcher yêu cầu chạy lớp `com.example.Main` trong module `com.example.app`. Module system thực hiện phân giải module và kiểm tra quan hệ phụ thuộc, quyền truy cập theo quy tắc module trước khi ứng dụng chạy.

### 2.2 Biến môi trường và argument file

Lệnh `java` được tìm thông qua `PATH`. `JAVA_HOME` thường được các script và công cụ build dùng để xác định thư mục JDK, nhưng bản thân việc gõ `java` trong terminal vẫn phụ thuộc vào executable được tìm thấy trên `PATH`.

Biến `JDK_JAVA_OPTIONS` cho phép thêm các tùy chọn mà launcher ghép vào dòng lệnh. Điều này hữu ích khi môi trường triển khai cần áp dụng một số cấu hình mặc định. Vì biến môi trường ảnh hưởng đến nhiều lần chạy trong cùng môi trường, cần kiểm tra nó khi hành vi thực tế khác với lệnh được ghi trong script.

Khi dòng lệnh dài, có thể đặt các đối số trong argument file và truyền tệp bằng tiền tố `@`:

```text
# jvm.args
-Xms128m
-Xmx512m
-Dapp.env=staging
-cp
out
com.example.Main
```

```bash
java @jvm.args
```

Launcher mở rộng nội dung argument file thành các đối số khởi chạy. Khi điều tra cấu hình, cần xem cả lệnh gọi, argument file và biến môi trường liên quan; chỉ đọc một dòng lệnh rút gọn có thể bỏ sót tùy chọn thực sự được áp dụng.

## 3. Các bước từ lệnh `java` đến khi ứng dụng chạy

Sơ đồ dưới đây mô tả luồng khái niệm. Chi tiết nội bộ và thứ tự khởi tạo một số thành phần có thể thay đổi theo phiên bản hoặc nhà cung cấp JVM.

```mermaid
flowchart TD
    A[Shell, service manager hoặc công cụ triển khai] --> B[Hệ điều hành tạo tiến trình java]
    B --> C[Launcher đọc đối số và biến môi trường]
    C --> D[Chọn runtime image và phân tích chế độ chạy]
    D --> E[Khởi tạo JVM qua Invocation API]
    E --> F[Khởi tạo các subsystem của runtime]
    F --> G[Chuẩn bị nạp lớp/module điểm vào]
    G --> H[Load, link và initialize lớp/module cần thiết]
    H --> I[Gọi phương thức main]
    I --> J[Ứng dụng chạy: bytecode, JIT, GC và các luồng]
    J --> K[Shutdown hooks và dọn dẹp khi JVM kết thúc]
```

### Bước 1: Hệ điều hành tạo tiến trình native

Khi người dùng, script, service manager hoặc công cụ triển khai gọi `java`, hệ điều hành tìm executable tương ứng và tạo tiến trình để thực thi nó. Hệ điều hành ánh xạ chương trình native và các thư viện cần thiết vào không gian địa chỉ của tiến trình.

Ở thời điểm này, tiến trình đã tồn tại nhưng ứng dụng Java chưa chạy. Đây là lý do có thể gặp lỗi ngay cả trước khi `main` được gọi: executable không tồn tại, quyền thực thi không phù hợp, thư viện native không tải được hoặc môi trường runtime không hợp lệ.

### Bước 2: Launcher đọc và diễn giải cấu hình

Launcher đọc các đối số, xử lý argument file, xem xét các tùy chọn được thêm qua `JDK_JAVA_OPTIONS`, rồi xác định chế độ chạy. Nó cần biết ứng dụng sẽ được khởi chạy từ tên lớp, JAR, module hay source file.

Launcher cũng xác định runtime image và thư viện JVM sẽ sử dụng. Vì thế, hai terminal có thể chạy hai phiên bản Java khác nhau nếu `PATH`, `JAVA_HOME`, script khởi chạy hoặc cấu hình service khác nhau.

Một số lỗi được phát hiện ở giai đoạn này, chẳng hạn tùy chọn không hợp lệ, thiếu đối số bắt buộc hoặc không tìm được tệp JAR được chỉ định.

### Bước 3: Launcher tạo JVM trong tiến trình

Trong triển khai OpenJDK/HotSpot phổ biến, launcher sử dụng lớp native của bộ khởi chạy và JNI Invocation API để khởi tạo JVM. Điểm gọi quan trọng ở mức khái niệm là `JNI_CreateJavaVM`: hàm này tạo một VM và trả về các giao diện JNI cần thiết cho tiến trình native.

Lời gọi này **không tạo thêm một tiến trình hệ điều hành riêng cho JVM**. Nó khởi tạo máy ảo trong tiến trình đang chạy launcher. JNI Invocation API cũng cho phép một chương trình native chủ động nhúng JVM theo cách tương tự.

JVM kiểm tra và tiếp nhận các tùy chọn VM, tạo những cấu trúc runtime ban đầu, thiết lập môi trường native cần thiết rồi chuẩn bị các subsystem để chạy mã Java.

### Bước 4: JVM khởi tạo các subsystem

JVM cần thiết lập nhiều thành phần trước khi ứng dụng có thể thực thi. Tùy triển khai, các thành phần này được khởi tạo theo những thứ tự và mức độ trì hoãn khác nhau. Các nhóm chính gồm:

- **Quản lý bộ nhớ:** thiết lập heap, vùng lưu metadata của lớp, code cache và các cấu trúc native phục vụ quản lý bộ nhớ.
- **Garbage collector:** khởi tạo bộ thu gom rác được chọn cùng các cấu trúc theo dõi vùng nhớ, tập hợp đối tượng và luồng GC.
- **Hệ thống luồng:** thiết lập hỗ trợ tạo, lập lịch ở mức JVM, đồng bộ hóa, monitor và safepoint; các luồng nội bộ có thể được tạo trong quá trình khởi tạo.
- **Thực thi bytecode:** chuẩn bị interpreter và hạ tầng biên dịch JIT. Việc biên dịch mã nóng thường diễn ra sau khi có đủ thông tin thực thi, không có nghĩa toàn bộ ứng dụng được biên dịch trước khi `main` bắt đầu.
- **Runtime và native interface:** thiết lập các lớp lõi, bảng biểu tượng, cơ chế exception, JNI và các thành phần kết nối với hệ điều hành.

Các thành phần này liên hệ trực tiếp với những nội dung khác của module JVM runtime. Chẳng hạn, `-Xmx` tác động đến heap; số lượng luồng và `-Xss` ảnh hưởng đến bộ nhớ stack; JIT sử dụng code cache; GC hoạt động trên đối tượng trong heap.

### Bước 5: Nạp lớp hoặc phân giải module và điểm vào

Sau khi JVM sẵn sàng, launcher yêu cầu chạy điểm vào đã chọn. Với ứng dụng class path, JVM sử dụng class loader thích hợp để tìm bytecode của lớp chính. Với ứng dụng module, module system phân giải module và các phụ thuộc trên module path.

Vòng đời nạp lớp thường được mô tả qua ba giai đoạn:

1. **Loading (nạp):** tìm biểu diễn bytecode và tạo đối tượng `Class` tương ứng trong JVM.
2. **Linking (liên kết):** gồm verification để kiểm tra tính hợp lệ của bytecode, preparation để chuẩn bị vùng lưu biến static và các bước resolution để giải quyết tham chiếu biểu tượng. Một số tham chiếu có thể chỉ được resolution khi cần.
3. **Initialization (khởi tạo):** thực thi mã khởi tạo lớp, bao gồm static field initializer và khối `static` được biên dịch vào phương thức khởi tạo lớp `<clinit>`.

Không phải mọi lớp mà ứng dụng có thể sử dụng đều được nạp ngay khi JVM bắt đầu. Class loading thường diễn ra theo nhu cầu. Một lớp chỉ được initialize khi có hoạt động sử dụng lớp thuộc các điều kiện kích hoạt theo quy tắc của Java; vì vậy việc một lớp đã được load không đồng nghĩa static initializer của nó đã chạy.

Với dạng điểm vào truyền thống, launcher gọi `public static void main(String[] args)` của lớp chính. Lớp chính phải được load, link và initialize đủ để có thể gọi phương thức này. Do đó, khối `static` của lớp chính chạy trước phần thân `main`.

### Bước 6: Ứng dụng thực thi và runtime tiếp tục thích nghi

Khi `main` bắt đầu, ứng dụng chạy trên luồng chính, thường có tên `main`. JVM có thể diễn giải bytecode trước; khi phương thức hoặc đoạn mã trở nên nóng, JIT có thể biên dịch thành mã máy để tăng tốc. Với HotSpot, tiered compilation có thể sử dụng nhiều mức biên dịch và dữ liệu profiling để lựa chọn mã cần tối ưu.

Trong lúc ứng dụng chạy, GC thu hồi đối tượng không còn được tham chiếu, JVM quản lý các luồng Java và đồng bộ hóa, còn các hoạt động native có thể sử dụng JNI hoặc thư viện hệ điều hành. Quá trình khởi động vì thế không kết thúc ở lời gọi `main`: nó mở đầu cho vòng đời runtime của toàn bộ ứng dụng.

## 4. Ví dụ quan sát thứ tự khởi động

Tạo lớp sau tại `src/com/example/Hello.java`:

```java
package com.example;

import java.util.Arrays;

public class Hello {
    static {
        System.out.println("class initialized");
    }

    public static void main(String[] args) {
        System.out.println("thread = " + Thread.currentThread().getName());
        System.out.println("args = " + Arrays.toString(args));
        System.out.println("app.env = " + System.getProperty("app.env", "default"));
    }
}
```

Biên dịch và chạy từ thư mục dự án:

```bash
javac -d out src/com/example/Hello.java
java -Xms128m -Xmx512m -Dapp.env=dev -cp out com.example.Hello one two
```

Kết quả dự kiến:

```text
class initialized
thread = main
args = [one, two]
app.env = dev
```

Kết quả cho thấy khối `static` được chạy khi lớp chính được initialize, trước khi `main` thực thi. Hai chuỗi `one` và `two` là đối số của ứng dụng; các tùy chọn `-Xms`, `-Xmx`, `-D` và `-cp` đã được launcher/JVM xử lý trước đó.

Có thể đóng gói lớp vào JAR có manifest `Main-Class` rồi chạy:

```bash
jar --create --file app.jar --main-class com.example.Hello -C out .
java -Dapp.env=prod -jar app.jar one
```

Lúc này launcher đọc `Main-Class` từ manifest để tìm điểm vào. Đối số `one` vẫn được chuyển cho ứng dụng. Nếu chạy bằng `-jar`, đừng giả định class path được truyền bằng `-cp` sẽ hoạt động như chế độ chạy lớp trực tiếp.

## 5. Bộ nhớ và tài nguyên ngay từ lúc khởi động

Một nhầm lẫn phổ biến là coi `-Xmx` như giới hạn tổng bộ nhớ tiến trình. Thực tế, `-Xmx` giới hạn kích thước tối đa của **Java heap**. Tổng bộ nhớ tiến trình còn có thể bao gồm:

- Heap chứa các đối tượng Java.
- Metadata lớp, chẳng hạn vùng Metaspace trong HotSpot.
- Code cache chứa mã máy được JIT biên dịch.
- Stack của các luồng Java và native.
- Bộ đệm trực tiếp, vùng nhớ native do JNI hoặc thư viện bên thứ ba cấp phát.
- Cấu trúc nội bộ của JVM, GC, trình biên dịch và thư viện native.

Vì vậy, một tiến trình có thể dùng bộ nhớ lớn hơn đáng kể so với `-Xmx`. Ngược lại, đặt `-Xmx` quá thấp có thể khiến ứng dụng gặp `OutOfMemoryError: Java heap space` dù máy vẫn còn bộ nhớ ở nơi khác. Số lượng luồng lớn cũng làm tăng nhu cầu bộ nhớ stack; `-Xss` ảnh hưởng đến kích thước stack của từng luồng theo triển khai JVM.

Khi cấu hình trong container, cần xét giới hạn bộ nhớ của container cùng heap, native memory, stack và phần dự phòng cho hệ điều hành. Không nên đặt `-Xmx` bằng toàn bộ giới hạn container nếu tiến trình còn cần bộ nhớ ngoài heap.

## 6. Vòng đời kết thúc của JVM

Việc phương thức `main` trả về không nhất thiết làm tiến trình kết thúc ngay. JVM tiếp tục chạy nếu vẫn còn luồng non-daemon đang hoạt động. Các luồng daemon hỗ trợ công việc nền nhưng không giữ JVM sống khi mọi luồng non-daemon đã kết thúc.

JVM thường bắt đầu quá trình shutdown khi không còn luồng non-daemon nào hoặc khi ứng dụng gọi `System.exit(status)`. Trong quá trình shutdown bình thường, JVM chạy các shutdown hook đã đăng ký, thực hiện những bước dọn dẹp theo cơ chế runtime rồi kết thúc tiến trình với mã thoát tương ứng. Thứ tự chạy giữa các shutdown hook không được bảo đảm.

Điều này giải thích một tình huống thường gặp: log cho thấy `main` đã chạy xong nhưng service vẫn chưa dừng. Khi đó cần kiểm tra các luồng non-daemon còn sống, chẳng hạn executor, scheduler, server thread hoặc luồng do thư viện tạo ra.

## 7. Quan sát cấu hình và chẩn đoán khởi động

Có thể kiểm tra bản Java mà terminal đang gọi:

```bash
java -version
java -XshowSettings:vm -version
java -XshowSettings:properties -version
```

`-XshowSettings:vm` hiển thị một số thông tin cấu hình VM; `-XshowSettings:properties` hiển thị system properties. Để xác định executable được shell chọn, dùng `where.exe java` trên Windows hoặc `command -v java` trên Linux/macOS.

Với một JVM đang chạy, `jcmd` cung cấp thông tin về cấu hình thực tế:

```bash
jcmd -l
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.system_properties
jcmd <pid> Thread.print
```

Các lệnh trên lần lượt liệt kê JVM mà `jcmd` nhìn thấy, hiển thị dòng lệnh, cờ VM, system properties và thread dump. Dùng `jcmd` thuộc cùng môi trường JDK hoặc phiên bản tương thích với tiến trình cần kiểm tra; một số lệnh chẩn đoán có thể bị giới hạn bởi quyền người dùng hoặc cấu hình runtime.

Để thu thập GC log ngay từ lúc khởi động trên các JDK dùng unified logging, có thể thêm:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -cp out com.example.Main
```

Tùy chọn này ghi các sự kiện liên quan đến GC vào `gc.log`. Đường dẫn phải có quyền ghi và thư mục đích cần tồn tại. Nếu cần ghi nhận hoạt động runtime từ sớm, có thể cấu hình Java Flight Recorder ngay khi khởi chạy bằng các tùy chọn JFR được hỗ trợ bởi bản JDK đang dùng.

### 7.1 Một số lỗi khởi động thường gặp

| Thông báo hoặc triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `Could not find or load main class` | Sai tên lớp, thiếu package, class path sai hoặc thiếu thư mục/JAR chứa lớp. | Kiểm tra tên đầy đủ của lớp và giá trị `-cp`; xác nhận cấu trúc thư mục khớp package. |
| `no main manifest attribute` | JAR không khai báo `Main-Class` nhưng được chạy bằng `-jar`. | Kiểm tra manifest hoặc tạo lại JAR với main class phù hợp. |
| `Unrecognized VM option` | Tùy chọn sai cú pháp, không được JVM hiện tại hỗ trợ hoặc chỉ có ở triển khai khác. | Đối chiếu `java -version` và tài liệu của đúng nhà cung cấp/phiên bản. |
| `Could not create the Java Virtual Machine` | JVM không thể khởi tạo, thường đi kèm một thông báo cụ thể hơn về tùy chọn, bộ nhớ hoặc runtime. | Đọc các dòng lỗi xuất hiện trước thông báo tổng quát; kiểm tra `-Xms`, `-Xmx`, `-Xss` và các cờ `-XX`. |
| `UnsupportedClassVersionError` | Bytecode được biên dịch bằng phiên bản Java mới hơn runtime đang chạy. | Kiểm tra phiên bản JDK biên dịch và runtime; điều chỉnh target khi build hoặc nâng cấp runtime. |
| `Error occurred during initialization of boot layer` | Module không phân giải được, thiếu module phụ thuộc hoặc cấu hình module path không đúng. | Kiểm tra `--module-path`, tên module và các phụ thuộc. |
| `ExceptionInInitializerError` | Mã khởi tạo static của một lớp ném exception. | Xem `Caused by` và stack trace của `<clinit>`; kiểm tra cấu hình hoặc tài nguyên được đọc lúc khởi tạo. |

Một trình tự điều tra ngắn gọn là xác định đúng executable và phiên bản Java, kiểm tra toàn bộ tùy chọn thực tế, xác minh class path hoặc module path, rồi đọc stack trace đầu tiên. Nếu tiến trình đã chạy, dùng `jcmd` để đối chiếu cấu hình thực tế và lấy thread dump hoặc các dữ liệu runtime cần thiết.

## 8. Những điểm cần ghi nhớ

- `java` là native launcher; hệ điều hành tạo tiến trình cho launcher, còn JVM thường được khởi tạo bên trong tiến trình đó.
- Launcher phân tích đối số, chọn runtime và xác định điểm vào từ lớp, JAR, module hoặc source file.
- JVM khởi tạo bộ nhớ, GC, hệ thống luồng, interpreter, JIT và các thành phần runtime trước khi ứng dụng thực thi.
- Nạp lớp, liên kết và khởi tạo lớp là những giai đoạn khác nhau. Static initializer của lớp chính chạy trước phương thức `main` truyền thống.
- `-Xmx` giới hạn Java heap, không giới hạn tổng bộ nhớ của tiến trình. Stack, metadata, code cache và bộ nhớ native vẫn cần được tính đến.
- `main` kết thúc không đồng nghĩa JVM kết thúc; các luồng non-daemon còn sống có thể giữ tiến trình hoạt động.
- Khi chẩn đoán, cần xem phiên bản JDK, lệnh khởi chạy, biến môi trường, argument file và trạng thái thực tế của JVM.
