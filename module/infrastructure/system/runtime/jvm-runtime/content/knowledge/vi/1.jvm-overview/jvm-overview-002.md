# Phân biệt JDK, môi trường runtime, JVM và thư viện chuẩn

## 1. Vì sao cần phân biệt bốn khái niệm?

Khi cài Java hoặc triển khai một ứng dụng Java, ta thường gặp các tên **JDK**, **JRE**, **JVM** và **Java Standard Library**. Chúng có quan hệ chặt chẽ nhưng đảm nhiệm những phần việc khác nhau. Nếu xem tất cả là một thành phần duy nhất, ta dễ chọn sai gói cài đặt, cấu hình nhầm môi trường, hoặc chẩn đoán lỗi thiếu lớp và lỗi phiên bản không chính xác.

Hãy bắt đầu bằng bốn câu hỏi:

- **JDK:** Bộ công cụ nào cần có để phát triển, biên dịch, đóng gói và chẩn đoán ứng dụng Java?
- **Môi trường runtime:** Những thành phần nào cần có để một ứng dụng Java đã biên dịch chạy được?
- **JVM:** Thành phần nào nạp và thực thi bytecode, quản lý các cơ chế runtime như stack, heap, luồng và GC?
- **Thư viện chuẩn:** Những lớp và API dùng chung như `String`, collections, I/O, thời gian và networking được cung cấp ở đâu?

Mô hình khái quát:

```mermaid
flowchart TB
    JDK[JDK - bo cong cu phat trien]
    JDK --> TOOLS[Cac cong cu: javac, jar, javadoc, jlink, jcmd...]
    JDK --> RT[Moi truong runtime]
    RT --> JVM[JVM - nap va thuc thi bytecode]
    RT --> LIB[Thu vien Java chuan]
    RT --> SUPPORT[Module, tai nguyen va tep runtime ho tro]
    APP[Ung dung Java va dependency cua ung dung] --> JVM
    APP --> LIB
```

Sơ đồ này mô tả quan hệ chức năng. Cách đóng gói trên đĩa có thể khác nhau giữa các nhà cung cấp và phiên bản Java. Một runtime image tùy chỉnh có thể chỉ chứa những module cần thiết, còn một JDK đầy đủ thường kèm cả môi trường chạy lẫn công cụ phát triển.

## 2. JVM: máy thực thi bytecode

**JVM (Java Virtual Machine)** là máy trừu tượng được đặc tả để nạp và thực thi bytecode. Nó định nghĩa cách đọc cấu trúc tệp `.class`, kiểm tra bytecode, quản lý vùng dữ liệu runtime, gọi phương thức, xử lý ngoại lệ và phối hợp các luồng.

Khi ứng dụng chạy, JVM đảm nhiệm những công việc như:

- Nạp và liên kết định nghĩa lớp khi chương trình cần sử dụng.
- Tạo và quản lý các vùng dữ liệu runtime, trong đó có heap và stack của luồng.
- Thực thi bytecode bằng trình thông dịch hoặc mã máy được biên dịch JIT, tùy triển khai.
- Phối hợp garbage collector để thu hồi bộ nhớ đối tượng không còn reachable.
- Hỗ trợ luồng Java, đồng bộ hóa và kết nối với hệ điều hành hoặc mã native.

JVM không đồng nghĩa với toàn bộ Java. Ví dụ, JVM cung cấp cơ chế để thực thi lệnh gọi phương thức `List.add()`, nhưng định nghĩa API `java.util.List` và các lớp triển khai như `ArrayList` thuộc thư viện Java, không phải là tập lệnh của JVM.

JVM Specification mô tả hành vi mà một triển khai tương thích phải đáp ứng. Các triển khai như HotSpot và Eclipse OpenJ9 có thể khác nhau về bộ thu gom rác, chiến lược JIT, cấu trúc nội bộ, tùy chọn và công cụ quan sát. Vì vậy, khi đọc tài liệu vận hành hoặc xử lý sự cố, hãy xác định nhà cung cấp và phiên bản JVM thực tế.

## 3. Thư viện chuẩn Java: các API dùng chung

**Java Standard Library** (thường gọi là thư viện chuẩn hoặc Java class libraries) là tập hợp các API và lớp được nền tảng Java cung cấp để ứng dụng thực hiện những công việc phổ biến mà không phải tự xây dựng từ đầu.

Một số nhóm API tiêu biểu:

| Nhóm chức năng | Ví dụ API/package | Công dụng |
|---|---|---|
| Kiểu dữ liệu và tiện ích cơ bản | `java.lang`, `java.util` | `String`, `Object`, collections, collections utilities, `Optional` |
| Nhập xuất | `java.io`, `java.nio` | Đọc ghi file, stream, buffer và thao tác hệ thống file |
| Thời gian | `java.time` | Ngày, giờ, múi giờ, khoảng thời gian và định dạng thời gian |
| Mạng | `java.net`, `java.net.http` | Socket, URI, HTTP client và các chức năng mạng |
| Đồng thời | `java.util.concurrent` | Executor, future, concurrent collections, semaphore và lock |
| Cơ sở dữ liệu | `java.sql` | JDBC API để kết nối và làm việc với cơ sở dữ liệu |
| Giao diện desktop | `java.awt`, `javax.swing` | Thành phần giao diện và xử lý đồ họa desktop |
| Ghi log | `java.util.logging` | API ghi log có sẵn trong nền tảng |

Các API chuẩn được tổ chức thành những **module nền tảng** trong Java hiện đại. Một số module thường gặp là:

- `java.base`: module nền tảng cốt lõi, cung cấp các package như `java.lang`, `java.util`, `java.io`, `java.time` và nhiều API cơ bản khác. Module này luôn được đưa vào runtime.
- `java.logging`: API ghi log chuẩn.
- `java.sql`: JDBC API.
- `java.net.http`: HTTP Client API.
- `java.desktop`: API AWT và Swing.

Module là đơn vị đóng gói và khai báo phụ thuộc. Một module có thể chứa nhiều package; package là không gian tên của các lớp. Hai khái niệm này liên quan nhưng không thay thế cho nhau.

Thư viện chuẩn được cung cấp cùng nền tảng/runtime Java. Ứng dụng vẫn có thể cần các thư viện bên ngoài như Spring, Jackson, Guava hoặc JUnit. Những thư viện này là dependency riêng của ứng dụng; việc cài JDK không tự động cung cấp chúng. Công cụ quản lý dependency như Maven hoặc Gradle thường tải và đưa các thư viện đó vào quá trình biên dịch, kiểm thử hoặc đóng gói.

Không nên kết luận một thư viện là thư viện chuẩn chỉ dựa trên tên package hoặc việc nó được viết bằng Java. Hãy kiểm tra API đó có thuộc đặc tả Java SE và module nền tảng tương ứng hay không.

## 4. Môi trường runtime và khái niệm JRE

**Môi trường runtime** là tập hợp thành phần cần thiết để chạy ứng dụng Java. Ở mức khái quát, nó gồm:

1. Một triển khai JVM tương thích để thực thi bytecode.
2. Các thư viện và module Java mà ứng dụng cần.
3. Những tệp, tài nguyên và thành phần hỗ trợ khác của runtime, chẳng hạn thư viện native đi kèm bản phân phối.

Thuật ngữ **JRE (Java Runtime Environment)** thường được dùng để chỉ gói môi trường chạy gồm JVM, thư viện Java và các thành phần hỗ trợ cần thiết. Trong cách đóng gói truyền thống, JDK chứa một JRE; người chỉ chạy ứng dụng có thể cài một gói JRE riêng mà không cần toàn bộ công cụ phát triển.

Với Java hiện đại, không nên giả định mọi bản phân phối đều có một thư mục `jre` riêng hoặc luôn cung cấp bộ cài JRE độc lập. Từ Java 9, nền tảng được tổ chức theo module và runtime image có thể được tạo hoặc tùy chỉnh. Nhiều bản phân phối cung cấp runtime image bên trong JDK; một số nhà cung cấp cũng cung cấp gói runtime riêng. Điều cần kiểm tra là runtime image có đúng JVM, phiên bản và module mà ứng dụng yêu cầu hay không.

Vì vậy, trong tài liệu kỹ thuật, “JRE” có thể đang nói đến khái niệm môi trường chạy, một sản phẩm runtime cụ thể của nhà cung cấp, hoặc cách đóng gói cũ. Cần đọc ngữ cảnh để hiểu đúng.

### Runtime image và runtime tùy chỉnh

Một **runtime image** là cấu trúc cài đặt có thể chạy ứng dụng Java, chứa JVM cùng các module runtime được chọn và những thành phần cần thiết khác. Runtime image không nhất thiết có mọi module của Java SE.

JDK cung cấp công cụ `jlink` để tạo runtime image tùy chỉnh từ các module cần thiết. Cách này hữu ích khi triển khai ứng dụng trên máy chủ hoặc container có yêu cầu kích thước gọn và muốn kiểm soát rõ thành phần runtime.

Ví dụ minh họa trên JDK có hỗ trợ module system:

```bash
jlink --add-modules java.base,java.logging --output runtime-minimal
```

Lệnh trên tạo một runtime image chỉ định hai module trong ví dụ. Nó không phải cấu hình dùng chung cho mọi ứng dụng: nếu ứng dụng cần `java.sql`, `java.desktop`, `java.net.http` hoặc module khác, phải bổ sung các module cần thiết. Có thể dùng `jdeps` để phân tích phụ thuộc module của ứng dụng, sau đó kiểm tra lại runtime image bằng chính ứng dụng trong môi trường đích.

## 5. JDK: bộ công cụ phát triển Java

**JDK (Java Development Kit)** là bộ công cụ dành cho nhà phát triển. Một JDK đầy đủ thường cung cấp runtime image và các công cụ để biên dịch, đóng gói, tạo tài liệu, phân tích dependency và chẩn đoán ứng dụng.

| Công cụ | Vai trò |
|---|---|
| `java` | Khởi chạy ứng dụng Java và runtime tương ứng |
| `javac` | Biên dịch mã nguồn `.java` thành bytecode trong `.class` |
| `jar` | Tạo, liệt kê và thao tác với tệp JAR |
| `javadoc` | Sinh tài liệu API từ mã nguồn và comment Javadoc |
| `jshell` | Môi trường tương tác để thử biểu thức và đoạn mã Java |
| `jlink` | Tạo runtime image tùy chỉnh từ các module |
| `jdeps` | Phân tích phụ thuộc package và module của class/JAR |
| `jcmd` | Gửi lệnh chẩn đoán đến tiến trình JVM đang chạy |
| `jstack` | Lấy thread dump trong các môi trường hỗ trợ công cụ này |
| `jmap` | Hỗ trợ quan sát heap và tạo heap dump theo tùy chọn phù hợp |

Danh sách công cụ cụ thể có thể thay đổi theo phiên bản, nhà cung cấp và hệ điều hành. Không phải mọi lệnh đều có trong runtime image tối giản. Công cụ xây dựng dự án như Maven, Gradle, Ant hoặc hệ thống CI thường được cài riêng; chúng không phải thành phần bắt buộc của JDK.

JDK cũng không phải một JVM riêng biệt. Một bản JDK bao gồm một triển khai runtime cùng các công cụ phát triển và những thành phần cần thiết để làm việc với nền tảng Java. Khi cài JDK, thông thường ta có thể vừa biên dịch vừa chạy chương trình.

## 6. Quan hệ giữa các thành phần trong vòng đời ứng dụng

Hãy theo dõi một chương trình đơn giản từ mã nguồn đến khi chạy:

```java
package demo;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

public class RuntimeParts {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        names.add("JDK");
        names.add("JVM");

        System.out.println(LocalDate.now());
        System.out.println(names);
    }
}
```

Ví dụ sử dụng `java.time.LocalDate`, `java.util.List` và `java.util.ArrayList` từ thư viện chuẩn. Các lớp này có sẵn trong module `java.base` của runtime Java hiện đại.

Giả sử mã nguồn nằm tại `src/demo/RuntimeParts.java`. Biên dịch và chạy bằng JDK:

```bash
javac -d out src/demo/RuntimeParts.java
java -cp out demo.RuntimeParts
```

Các bước có thể hiểu như sau:

1. Nhà phát triển dùng JDK, cụ thể là `javac`, để biên dịch mã nguồn.
2. `javac` sử dụng các API nền tảng mà JDK cung cấp để kiểm tra tên lớp, kiểu dữ liệu và chữ ký phương thức. Nó tạo bytecode trong `out/demo/RuntimeParts.class`.
3. Khi chạy lệnh `java`, trình khởi chạy chọn runtime theo cấu hình và khởi động JVM.
4. JVM nạp lớp ứng dụng cùng những lớp thư viện cần thiết từ runtime và classpath/module path.
5. Bytecode gọi các API thư viện chuẩn như `LocalDate.now()` và `ArrayList.add()`. JVM thực thi các lệnh gọi đó; phần cài đặt của API được cung cấp bởi runtime.

Lệnh `import` trong mã nguồn chỉ giúp tham chiếu tên lớp ngắn gọn khi biên dịch. Nó không tải thư viện từ Internet và cũng không đóng gói dependency. Nếu ứng dụng dùng một thư viện bên ngoài, dependency đó phải được cung cấp trên classpath, module path hoặc được đóng gói theo cách triển khai của ứng dụng.

## 7. Phiên bản JDK, phiên bản runtime và tính tương thích

Một dự án có thể được biên dịch bằng một phiên bản JDK và chạy trên một phiên bản runtime khác. Để chạy thành công, runtime phải hiểu phiên bản class file và cung cấp các API mà ứng dụng sử dụng.

Ví dụ, nếu biên dịch bằng JDK mới rồi chạy trên JVM quá cũ, ứng dụng có thể gặp `UnsupportedClassVersionError`. Nếu mã nguồn sử dụng một API chỉ xuất hiện ở phiên bản Java mới hơn, biên dịch hoặc chạy trên runtime cũ có thể thất bại vì API đó không tồn tại.

Với JDK 9 trở lên, tùy chọn `--release` giúp biên dịch mã nguồn theo một phiên bản Java mục tiêu, bao gồm mức ngôn ngữ, định dạng class file và tập API công khai tương ứng:

```bash
javac --release 17 -d out src/demo/RuntimeParts.java
```

Ví dụ này yêu cầu JDK đang dùng hỗ trợ tùy chọn `--release 17`. Việc chọn đúng `--release` giúp tránh vô tình dùng API mới hơn phiên bản runtime dự kiến. Nó không tự bảo đảm mọi dependency bên ngoài hoặc mã native đều tương thích; các phần đó vẫn cần được quản lý riêng.

Ngoài số phiên bản Java, còn cần xem xét:

- **Nhà cung cấp và triển khai JVM:** các bản phân phối có thể dùng HotSpot hoặc một triển khai khác, với tùy chọn và công cụ khác nhau.
- **Module có trong runtime:** runtime image tùy chỉnh có thể thiếu module mà ứng dụng yêu cầu.
- **Dependency ứng dụng:** thư viện bên thứ ba phải đúng phiên bản và có mặt khi chạy.
- **Môi trường hệ điều hành:** thư viện native, quyền truy cập, biến môi trường, đường dẫn và cấu hình hệ thống có thể ảnh hưởng đến ứng dụng.

## 8. Kiểm tra môi trường Java đang sử dụng

Khi một máy có nhiều JDK hoặc runtime, lệnh `java` và `javac` có thể trỏ đến những bản cài khác nhau do cấu hình `PATH` hoặc `JAVA_HOME`. Hãy kiểm tra thay vì suy đoán:

```bash
java -version
javac -version
```

Hai lệnh này cho biết phiên bản của chương trình được tìm thấy qua môi trường shell hiện tại. Để xem các module runtime có sẵn trên Java 9 trở lên:

```bash
java --list-modules
java --describe-module java.base
```

Để xem công cụ `jdeps` phân tích phụ thuộc module của một JAR:

```bash
jdeps --print-module-deps app.jar
```

Kết quả phân tích là dữ liệu đầu vào hữu ích khi tạo runtime tối giản. Cần kiểm tra thêm các đường chạy thực tế, reflection, service loading, cấu hình và dependency được nạp động, vì không phải mọi phụ thuộc đều dễ suy ra chỉ từ bytecode tĩnh.

Trên Windows, có thể dùng `where java` và `where javac` để xem các đường dẫn được tìm thấy. Trên Linux hoặc macOS, có thể dùng `which java` và `which javac`. Nếu hai lệnh trỏ đến các thư mục JDK khác nhau, cần điều chỉnh `PATH` và `JAVA_HOME` để quy trình build và chạy dùng đúng bản cài mong muốn.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| JVM và JDK là một | JVM thực thi bytecode; JDK là bộ công cụ phát triển có kèm runtime trong bản phân phối thông thường |
| JRE luôn là một thư mục riêng trong JDK | Đây là cách đóng gói truyền thống; runtime image hiện đại có thể được tổ chức theo module hoặc đóng gói riêng tùy nhà cung cấp |
| JVM chứa mọi API Java | JVM cung cấp máy thực thi; các API như collections, I/O và thời gian thuộc thư viện chuẩn đi cùng runtime |
| `import` tự tải dependency | `import` hỗ trợ phân giải tên trong mã nguồn; dependency phải được cung cấp qua build path, classpath, module path hoặc cách đóng gói phù hợp |
| Cài JDK là có mọi thư viện của hệ sinh thái Java | JDK cung cấp nền tảng và công cụ chuẩn; framework và thư viện bên thứ ba cần được khai báo riêng |
| Có runtime là ứng dụng nào cũng chạy được | Runtime phải đúng phiên bản, có đủ module, API và dependency mà ứng dụng yêu cầu |
| Runtime image nhỏ nhất luôn là tốt nhất | Runtime cần đủ module và thành phần cho đường chạy thực tế; cắt bỏ module không phù hợp có thể làm ứng dụng lỗi khi khởi động hoặc khi gọi chức năng |

## 10. Bài tập tự kiểm tra

1. Một ứng dụng đã có tệp `.class` cần những thành phần nào để chạy? Hãy phân biệt phần thực thi và phần API.
2. Vì sao JVM không thể thay thế thư viện chuẩn Java?
3. Nêu ít nhất bốn công cụ của JDK và giải thích công việc của từng công cụ.
4. JRE thường được hiểu là gì? Vì sao không nên mặc định mọi bản Java hiện đại đều có thư mục `jre` riêng?
5. `java.base` là module gì? Hãy nêu ba API hoặc package quen thuộc được cung cấp trong module này.
6. Nếu chương trình dùng một thư viện như Jackson, việc cài JDK có tự cung cấp dependency đó không? Vì sao?
7. Một ứng dụng biên dịch được trên máy phát triển nhưng báo `UnsupportedClassVersionError` trên máy chủ. Những phiên bản nào cần kiểm tra?
8. Khi tạo runtime image bằng `jlink`, vì sao cần phân tích module và kiểm thử ứng dụng trên image được tạo?

## 11. Ghi nhớ

JDK là bộ công cụ để phát triển và vận hành ứng dụng; môi trường runtime cung cấp các thành phần cần thiết để chạy; JVM nạp và thực thi bytecode; thư viện chuẩn cung cấp các API Java phổ biến mà ứng dụng gọi đến. Các thành phần này được phân phối cùng nhau theo nhiều cách. Khi cài đặt hoặc triển khai, hãy xác minh đúng phiên bản, module runtime, dependency và công cụ thực tế mà dự án cần.
