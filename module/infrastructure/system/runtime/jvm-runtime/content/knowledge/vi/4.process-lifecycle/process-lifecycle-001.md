# Các giai đoạn từ khởi động JVM đến gọi điểm vào ứng dụng

Khi chạy một chương trình Java, câu lệnh `java` không nhảy thẳng vào phương thức `main`. Trước lời gọi đó, hệ điều hành phải tạo tiến trình, trình khởi chạy Java phải đọc tham số, máy ảo Java (JVM) phải khởi tạo môi trường thực thi, hệ thống module hoặc class path phải tìm được lớp đích, rồi bộ nạp lớp phải nạp và chuẩn bị lớp. JVM còn kiểm tra bytecode và thực hiện khởi tạo lớp trước khi gọi điểm vào ứng dụng.

Hiểu chuỗi sự kiện này giúp xác định lỗi xảy ra ở giai đoạn nào. Ví dụ, lỗi không tìm thấy lớp chính thường xuất hiện trước khi mã ứng dụng chạy; lỗi trong khối khởi tạo tĩnh xuất hiện sau khi lớp đã được nạp nhưng trước khi `main` bắt đầu; còn lỗi trong logic nghiệp vụ thường xuất hiện sau khi điểm vào đã được gọi.

## 1. Phân biệt tiến trình, JVM và ứng dụng Java

Ba khái niệm này liên quan chặt chẽ nhưng không đồng nghĩa:

- **Tiến trình hệ điều hành (OS process)** là thực thể được hệ điều hành tạo ra khi người dùng hoặc một tiến trình khác khởi chạy chương trình. Nó có không gian địa chỉ, mã định danh tiến trình (PID), quyền truy cập tài nguyên và các luồng thực thi.
- **JVM** là môi trường thực thi bytecode Java. Trong cách triển khai phổ biến như HotSpot, JVM chạy bên trong tiến trình được khởi chạy bởi chương trình native `java`. JVM quản lý heap, bộ nhớ metadata của lớp, luồng Java, bộ thu gom rác (GC), trình thông dịch và trình biên dịch JIT.
- **Ứng dụng Java** là mã chương trình mà JVM thực thi, thường gồm lớp chính và các lớp phụ thuộc. Ứng dụng có thể tạo thêm luồng, mở kết nối mạng, đọc tệp hoặc gọi mã native.

Trong trường hợp thông thường, một lần chạy lệnh `java` tạo một tiến trình và một JVM trong tiến trình đó. Một tiến trình có thể chứa nhiều luồng Java. Các luồng cùng chia sẻ heap và vùng metadata của JVM. Với platform thread, mỗi luồng có stack riêng; virtual thread được JVM quản lý và không cần một OS thread riêng trong toàn bộ thời gian sống.

Việc biên dịch mã nguồn thường diễn ra trước đó. Lệnh `javac` chuyển mã nguồn `.java` thành bytecode trong tệp `.class`; lệnh `java` khởi chạy JVM để nạp và thực thi bytecode. Chế độ chạy trực tiếp tệp nguồn là một trường hợp đặc biệt của trình khởi chạy, không làm thay đổi vai trò của JVM.

## 2. Từ lệnh chạy đến tiến trình hệ điều hành

Giả sử có lớp sau:

~~~java
package com.example;

public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello, JVM");
    }
}
~~~

Sau khi biên dịch, có thể chạy lớp bằng:

~~~bash
javac -d out src/com/example/Hello.java
java -cp out com.example.Hello one two
~~~

Shell tìm chương trình `java` theo đường dẫn thực thi, thường được cấu hình qua `PATH`. `JAVA_HOME` thường được dùng để xác định thư mục cài JDK, nhưng bản thân JVM không tự suy ra mọi cấu hình ứng dụng từ biến này. Khi chương trình native `java` được hệ điều hành khởi chạy, hệ điều hành tạo tiến trình mới, thiết lập môi trường, chuyển các đối số dòng lệnh và nạp những thư viện native cần thiết.

Ở thời điểm này, phương thức `main` của ứng dụng vẫn chưa chạy. Trình khởi chạy Java còn phải phân tích đối số để xác định cách khởi chạy và cấu hình môi trường JVM.

### Các chế độ khởi chạy thường gặp

| Cách chạy | Ý nghĩa |
|---|---|
| `java -cp out com.example.Hello` | Tìm lớp chính theo tên trong class path. |
| `java -jar app.jar` | Đọc lớp chính từ thuộc tính `Main-Class` trong manifest của JAR. |
| `java --module-path mods -m com.example.app/com.example.Main` | Khởi chạy lớp chính thuộc một module trên module path. |
| `java Hello.java` | Chế độ chạy tệp nguồn; trình khởi chạy biên dịch và chạy tệp nguồn theo quy tắc của chế độ này. |

Với chế độ `-jar`, lớp chính được lấy từ manifest. Tham số class path thông thường không được dùng để chọn lớp chính trong chế độ này; manifest có thể khai báo thêm các JAR phụ thuộc qua thuộc tính `Class-Path`. Với chế độ module, trình khởi chạy phân giải module và xác định lớp chính theo cú pháp module/lớp.

Đối số đứng sau tên lớp chính, tên JAR hoặc đích khởi chạy được chuyển cho ứng dụng. Trong ví dụ đầu tiên, `one` và `two` trở thành các phần tử của mảng `args`.

## 3. Trình khởi chạy phân tích tùy chọn và cấu hình JVM

Trình khởi chạy phân biệt tùy chọn của JVM, tùy chọn của chính trình khởi chạy và đích khởi chạy. Vị trí của tùy chọn rất quan trọng: các cờ cấu hình JVM thường được đặt trước tên lớp, `-jar` hoặc `-m`.

~~~bash
java -Xms256m -Xmx1g -Xss1m -Dapp.env=dev -cp out com.example.Hello
~~~

Các tùy chọn trong ví dụ có ý nghĩa:

- `-Xms256m` đặt kích thước heap ban đầu theo cấu hình JVM.
- `-Xmx1g` đặt giới hạn heap tối đa.
- `-Xss1m` đặt kích thước stack cho platform thread theo cách triển khai JVM; virtual thread không có stack native riêng tương ứng trong toàn bộ thời gian sống.
- `-Dapp.env=dev` tạo system property có thể đọc bằng `System.getProperty("app.env")`.
- `-cp out` đưa thư mục `out` vào class path.

Ngoài tham số dòng lệnh, môi trường có thể bổ sung tùy chọn. `JDK_JAVA_OPTIONS` cho phép thêm tùy chọn vào lệnh khởi chạy; `JAVA_TOOL_OPTIONS` có thể đưa tùy chọn vào lúc JVM được tạo. Khi điều tra một tiến trình có cấu hình khác dự kiến, cần kiểm tra cả câu lệnh thực tế lẫn các biến môi trường liên quan.

Nếu tùy chọn không hợp lệ, JVM không khởi động thành công và mã ứng dụng chưa được gọi. Nếu class path, module path hoặc đích khởi chạy không hợp lệ, lỗi thường được báo bởi trình khởi chạy trước khi đi vào `main`.

## 4. JVM khởi tạo môi trường thực thi

Sau khi xác định cấu hình, trình khởi chạy tạo JVM trong tiến trình hiện tại. Các chi tiết cụ thể phụ thuộc vào nhà cung cấp và phiên bản JVM; phần mô tả dưới đây lấy HotSpot làm ví dụ phổ biến.

Trong giai đoạn khởi tạo, JVM thiết lập hoặc chuẩn bị các thành phần như:

- **Heap** để chứa đối tượng và mảng được tạo trong lúc chạy.
- **Vùng metadata của lớp** (ví dụ Metaspace ở HotSpot) để lưu cấu trúc lớp và thông tin liên quan.
- **Stack của luồng** để lưu khung ngăn xếp của các lời gọi phương thức.
- **Runtime constant pool**, bảng phương thức và cấu trúc hỗ trợ nạp, liên kết lớp.
- **Bộ thu gom rác**, trình thông dịch bytecode, vùng lưu mã máy đã biên dịch và các dịch vụ runtime.
- **Các cơ chế native** như xử lý tín hiệu, đồng bộ hóa và tương tác với hệ điều hành.

Một số vùng nhớ được dành trước nhưng chưa nhất thiết được cấp phát vật lý toàn bộ ngay lập tức. JVM cũng có thể khởi tạo một số dịch vụ hoặc luồng nội bộ theo nhu cầu. Vì vậy, kích thước heap tối đa cấu hình bằng `-Xmx` không đồng nghĩa toàn bộ lượng bộ nhớ đó được sử dụng ngay khi tiến trình bắt đầu.

JVM chuẩn bị luồng chính để thực thi chương trình. Trong quá trình ứng dụng hoạt động, các luồng GC, biên dịch hoặc dịch vụ runtime có thể xuất hiện tùy cấu hình và hoạt động của JVM. Những luồng này thuộc tiến trình JVM nhưng không phải luồng nghiệp vụ do ứng dụng tạo ra.

JIT cũng không biên dịch toàn bộ ứng dụng trước khi gọi `main`. JVM có thể bắt đầu bằng cách thông dịch bytecode và thu thập thông tin thực thi. Những phương thức được gọi thường xuyên hoặc được đánh giá là đủ nóng có thể được biên dịch thành mã máy trong quá trình chạy. Cơ chế này giúp cân bằng thời gian khởi động với hiệu năng dài hạn.

## 5. Tìm và nạp lớp chính

Khi JVM đã sẵn sàng, trình khởi chạy xác định lớp chính theo chế độ đã chọn. Với class path, tên lớp đầy đủ được ánh xạ thành đường dẫn tài nguyên, ví dụ `com.example.Hello` tương ứng với `com/example/Hello.class`. Với JAR, thông tin lớp chính đến từ manifest. Với module, trình khởi chạy dùng module đã phân giải và lớp chính được chỉ định.

Việc tìm và nạp lớp được thực hiện thông qua hệ thống **ClassLoader**. Trong mô hình thông dụng của JVM hiện đại, có thể hình dung ba bộ nạp lớp chính:

1. **Bootstrap ClassLoader** nạp các lớp nền tảng cốt lõi của Java.
2. **Platform ClassLoader** nạp các lớp nền tảng thuộc nền tảng Java.
3. **Application ClassLoader** nạp lớp và thư viện của ứng dụng từ class path hoặc cấu hình khởi chạy tương ứng.

Cơ chế ủy quyền nạp lớp thường yêu cầu bộ nạp lớp con hỏi bộ nạp lớp cha trước. Cơ chế này giúp các lớp cốt lõi có định nghĩa thống nhất và tránh việc ứng dụng vô tình thay thế các lớp nền tảng. Một số framework hoặc máy chủ ứng dụng có thể tạo bộ nạp lớp riêng để cô lập plugin, ứng dụng hoặc phiên bản thư viện.

Nạp lớp không có nghĩa là chạy ngay các khối `static`. Về khái niệm, JVM tìm bytecode, tạo biểu diễn runtime của lớp và thực hiện các bước liên kết. Việc khởi tạo lớp là một bước riêng, diễn ra khi lớp được sử dụng theo những điều kiện nhất định.

## 6. Liên kết lớp: xác minh, chuẩn bị và phân giải

Sau khi nạp, lớp đi qua giai đoạn liên kết. Ba hoạt động quan trọng là xác minh, chuẩn bị và phân giải.

### Xác minh (verification)

JVM kiểm tra cấu trúc tệp class và tính hợp lệ của bytecode. Việc kiểm tra nhằm bảo đảm các quy tắc của máy ảo được tuân thủ, chẳng hạn kiểu dữ liệu trên stack toán hạng phù hợp, lệnh nhảy hợp lệ và lời gọi phương thức có cấu trúc hợp lệ.

Xác minh bytecode không thay thế kiểm thử nghiệp vụ. Nó giúp JVM từ chối bytecode sai cấu trúc hoặc vi phạm các ràng buộc an toàn của máy ảo trước khi thực thi phần mã tương ứng.

### Chuẩn bị (preparation)

JVM cấp phát cấu trúc cần thiết cho các biến lớp (static field) và gán giá trị mặc định theo kiểu dữ liệu. Ví dụ, trường kiểu số nguyên nhận giá trị mặc định là `0`, trường tham chiếu nhận `null`, và trường boolean nhận `false`. Các biểu thức khởi tạo tĩnh thông thường chưa được chạy ở bước này; chúng thuộc giai đoạn khởi tạo lớp.

### Phân giải (resolution)

Các tham chiếu ký hiệu trong runtime constant pool, chẳng hạn tham chiếu đến lớp, trường hoặc phương thức khác, được chuyển thành tham chiếu mà JVM có thể sử dụng trực tiếp. JVM có thể thực hiện một số phân giải khi cần thay vì phân giải tất cả ngay lập tức. Vì vậy, một phụ thuộc chỉ được sử dụng ở nhánh xử lý hiếm gặp có thể chưa gây lỗi cho đến khi nhánh đó được thực thi.

Ba hoạt động trên giải thích vì sao một lỗi liên kết có thể xuất hiện trước hoặc trong lúc ứng dụng sử dụng một lớp, dù mã nguồn đã biên dịch thành công.

## 7. Khởi tạo lớp trước khi gọi điểm vào

Khởi tạo lớp (initialization) là lúc JVM thực thi các biểu thức khởi tạo trường tĩnh và các khối khởi tạo tĩnh. Trình biên dịch biểu diễn phần công việc này trong phương thức khởi tạo lớp có tên đặc biệt là `<clinit>`.

JVM khởi tạo lớp trước lần sử dụng chủ động đầu tiên theo quy tắc của đặc tả Java. Những trường hợp phổ biến gồm:

- Tạo đối tượng của lớp bằng `new`.
- Gọi một phương thức static của lớp.
- Đọc hoặc ghi một trường static không phải hằng số thời gian biên dịch.
- Yêu cầu phản chiếu nạp và khởi tạo lớp, chẳng hạn `Class.forName(name)` với chế độ khởi tạo được bật.

Khi khởi tạo một lớp, JVM bảo đảm lớp cha cần thiết được khởi tạo trước. Các phép khởi tạo trường static và khối static trong cùng lớp được thực hiện theo thứ tự xuất hiện trong phần khai báo. Một trường `static final` có giá trị hằng được biết tại thời điểm biên dịch có quy tắc đặc biệt; việc đọc hằng đó không nhất thiết kích hoạt khởi tạo lớp khai báo nó.

Ví dụ:

~~~java
public class BootTrace {
    private static final String REGION = loadRegion();

    static {
        System.out.println("[init] chạy khối static");
    }

    private static String loadRegion() {
        System.out.println("[init] đọc cấu hình vùng");
        return "ap-southeast";
    }

    public static void main(String[] args) {
        System.out.println("[main] ứng dụng bắt đầu");
        System.out.println("[main] region = " + REGION);
        System.out.println("[main] số đối số = " + args.length);
    }
}
~~~

Khi chạy lớp này, hai thông báo `[init]` xuất hiện trước thông báo `[main]`. JVM phải khởi tạo `BootTrace` trước khi gọi phương thức `main`; trong quá trình đó, biểu thức gán `REGION` chạy trước khối static vì nó được khai báo trước.

Nếu mã trong khối static hoặc biểu thức khởi tạo trường static ném ngoại lệ, lớp có thể không khởi tạo thành công. Lần khởi tạo đầu tiên thường được báo qua `ExceptionInInitializerError` nếu lỗi ban đầu không phải lỗi kiểu `Error`. Những lần sử dụng sau có thể nhận `NoClassDefFoundError` vì JVM đánh dấu lớp đó ở trạng thái khởi tạo lỗi. Khi gặp hai lỗi này, cần tìm nguyên nhân ban đầu trong phần khởi tạo tĩnh thay vì chỉ xem dòng gọi `main`.

## 8. JVM gọi phương thức điểm vào

Trong mô hình khởi chạy truyền thống được dùng rộng rãi, lớp chính khai báo phương thức:

~~~java
public static void main(String[] args)
~~~

Phương thức có thể dùng dạng varargs tương đương về mặt khai báo tham số:

~~~java
public static void main(String... args)
~~~

Trình khởi chạy truyền các đối số của ứng dụng vào mảng `args`. Các cờ JVM như `-Xmx` không nằm trong mảng này; chúng đã được trình khởi chạy xử lý trước đó. Với lệnh:

~~~bash
java -cp out com.example.Hello alpha 42
~~~

`args[0]` là `"alpha"` và `args[1]` là `"42"`. Mọi phần tử trong `args` đều là chuỗi; ứng dụng phải tự chuyển kiểu nếu cần số hoặc boolean.

JVM gọi `main` trên luồng chính và tạo khung ngăn xếp cho lời gọi phương thức. Từ thời điểm này, luồng điều khiển đi vào mã ứng dụng. Khi `main` gọi một lớp khác lần đầu, lớp đó có thể tiếp tục được nạp, liên kết và khởi tạo theo nhu cầu. Vì thế, việc gọi `main` không có nghĩa mọi lớp trong toàn bộ ứng dụng đã được nạp xong.

Từ JDK 25, Java chuẩn hóa mô hình phương thức main linh hoạt và tệp nguồn rút gọn, mở rộng một số dạng điểm vào có thể được trình khởi chạy nhận diện. Dạng `public static void main(String[] args)` vẫn là lựa chọn rõ ràng, quen thuộc và tương thích rộng cho ứng dụng nhiều lớp. Khi sử dụng dạng main mới, cần kiểm tra phiên bản JDK mục tiêu và quy tắc khởi chạy tương ứng.

## 9. Sơ đồ tổng thể

~~~mermaid
flowchart TD
    A["Người dùng / script gọi lệnh java"] --> B["Hệ điều hành tạo tiến trình"]
    B --> C["Trình khởi chạy phân tích tham số"]
    C --> D["Tạo và cấu hình JVM"]
    D --> E["Chọn lớp chính từ class path, JAR hoặc module"]
    E --> F["ClassLoader nạp lớp"]
    F --> G["Liên kết: xác minh, chuẩn bị, phân giải"]
    G --> H["Khởi tạo lớp: chạy mã khởi tạo"]
    H --> I["JVM gọi main trên luồng chính"]
    I --> J["Mã ứng dụng thực thi"]
    J --> K["Thông dịch và JIT tối ưu trong lúc chạy"]
~~~

Đây là mô hình logic để định vị các giai đoạn. Một số hoạt động nội bộ có thể xen kẽ hoặc được trì hoãn đến khi cần, đặc biệt là nạp lớp phụ thuộc, phân giải tham chiếu và biên dịch JIT.

## 10. Quan sát quá trình khởi động

Có thể bật unified logging của HotSpot để quan sát lớp được nạp và khởi tạo:

~~~bash
java -Xlog:class+load=info,class+init=info -cp out BootTrace demo
~~~

Log `class+load` giúp xác định lớp được nạp từ nguồn nào; log `class+init` cho thấy hoạt động khởi tạo lớp. Lượng log có thể lớn vì JVM cần nhiều lớp nền tảng trước khi chạy ứng dụng. Hãy lọc theo tên lớp hoặc tìm các dòng gần thời điểm lỗi.

Một số lệnh hữu ích khác:

~~~bash
# Xem các thuộc tính JVM và môi trường Java
java -XshowSettings:properties -version

# Xem bytecode và metadata của lớp sau khi biên dịch
javap -c -v -classpath out BootTrace

# Liệt kê các tiến trình Java mà jcmd nhìn thấy
jcmd -l

# Với PID của tiến trình đang chạy:
jcmd <pid> VM.command_line
jcmd <pid> VM.system_properties
jcmd <pid> Thread.print
~~~

`javap` cho phép kiểm tra bytecode, bao gồm phương thức `main` và `<clinit>`. `jcmd` hữu ích khi tiến trình còn sống đủ lâu để nhận lệnh chẩn đoán; một chương trình kết thúc ngay sau khi in kết quả có thể biến mất trước khi bạn kịp attach. Khi thực hành, có thể tạm giữ chương trình bằng một khoảng chờ trong `main` để quan sát PID và trạng thái luồng.

Khi điều tra lỗi khởi động, nên ghi lại câu lệnh đầy đủ, phiên bản JDK, class path hoặc module path, các biến môi trường tùy chọn JVM và log khởi tạo lớp. Những dữ liệu này giúp tái hiện cùng một điều kiện chạy trên máy khác.

## 11. Nhận diện lỗi theo giai đoạn

| Dấu hiệu | Giai đoạn thường liên quan | Hướng kiểm tra |
|---|---|---|
| `Unrecognized VM option` hoặc lỗi tùy chọn JVM | Phân tích tham số / tạo JVM | Kiểm tra cú pháp cờ, phiên bản JDK và biến môi trường bổ sung tùy chọn. |
| `Could not find or load main class` | Chọn và tìm lớp chính | Kiểm tra tên lớp đầy đủ, cấu trúc thư mục, class path và chữ hoa/chữ thường. |
| `no main manifest attribute` | Khởi chạy JAR | Kiểm tra thuộc tính `Main-Class` trong manifest. |
| `UnsupportedClassVersionError` | Nạp hoặc xác minh lớp | Runtime đang dùng có thể cũ hơn JDK đã biên dịch lớp. |
| `VerifyError` hoặc một `LinkageError` | Xác minh / liên kết | Kiểm tra bytecode, phiên bản thư viện, class loader và các JAR trùng lớp. |
| `ExceptionInInitializerError` | Khởi tạo lớp | Tìm nguyên nhân gốc trong static field initializer hoặc static block. |
| `NoClassDefFoundError` | Nạp phụ thuộc hoặc dùng lớp khởi tạo lỗi | Kiểm tra class path; nếu lớp từng khởi tạo thất bại, tìm lỗi đầu tiên trong log. |
| `Main method not found` hoặc thông báo tương tự | Xác định điểm vào | Kiểm tra dạng main được hỗ trợ bởi phiên bản JDK và chế độ khởi chạy. |
| `OutOfMemoryError` trước khi ứng dụng hoạt động | Khởi tạo JVM hoặc nạp lớp | Xem loại bộ nhớ được báo, giới hạn container/OS, heap, Metaspace và stack. |

Không nên kết luận chỉ dựa trên tên ngoại lệ. Ví dụ, `NoClassDefFoundError` có thể do thiếu bytecode của một lớp phụ thuộc, nhưng cũng có thể xuất hiện sau khi lần khởi tạo trước của lớp thất bại. Stack trace đầy đủ và log ở thời điểm đầu tiên phát sinh lỗi thường có giá trị hơn thông báo cuối cùng.

## 12. Sau khi main trả về, tiến trình có kết thúc ngay không?

Khi phương thức `main` trả về, luồng chính kết thúc. Tuy nhiên, tiến trình JVM chưa chắc kết thúc ngay. JVM tiếp tục chạy khi vẫn còn luồng non-daemon đang hoạt động. Một server có thể khởi chạy luồng nhận request trong `main`, rồi giữ tiến trình sống lâu sau khi `main` kết thúc.

Thông thường, JVM bắt đầu quá trình shutdown khi không còn luồng non-daemon nào, hoặc khi ứng dụng gọi `System.exit(...)`. Các shutdown hook đã đăng ký được chạy trong quá trình shutdown bình thường. Việc kết thúc cưỡng bức từ hệ điều hành hoặc gọi `Runtime.halt(...)` có thể bỏ qua quy trình shutdown thông thường.

Điểm này nối giai đoạn khởi động với toàn bộ vòng đời tiến trình: gọi được `main` chỉ đánh dấu ứng dụng đã bắt đầu thực thi; trạng thái của các luồng và yêu cầu shutdown mới quyết định thời điểm JVM kết thúc.

## Ghi nhớ

Khi lần theo một lần chạy Java, hãy xác định mốc cuối cùng đã thành công:

1. Hệ điều hành đã tạo tiến trình hay chưa?
2. Trình khởi chạy đã chấp nhận tùy chọn và tạo JVM hay chưa?
3. Lớp chính đã được tìm thấy và nạp hay chưa?
4. Lớp đã vượt qua xác minh, liên kết và khởi tạo hay chưa?
5. JVM đã gọi `main` và ứng dụng bắt đầu thực thi hay chưa?

Mốc cuối cùng thành công thường thu hẹp đáng kể phạm vi điều tra. Nó cũng giúp phân biệt lỗi cấu hình khởi chạy, lỗi class loading, lỗi khởi tạo tĩnh và lỗi phát sinh trong logic ứng dụng.
