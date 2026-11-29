# Biên dịch và chạy chương trình đầu tiên bằng javac và java

> **Phạm vi:** Môi trường JDK 24 — bài thực hành nền tảng trong lộ trình tìm hiểu Java 24. Bạn sẽ tự viết một tệp `.java`, biên dịch bằng `javac`, chạy bằng `java`, truyền tham số, quản lý thư mục đầu ra và phân biệt cách chạy mã nguồn trực tiếp. Những thao tác này vẫn áp dụng cho các JDK hiện đại.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Kiểm tra máy đang dùng đúng **JDK** cho cả trình biên dịch và bộ chạy Java.
2. Tạo và biên dịch chương trình có phương thức `public static void main(String[] args)`.
3. Giải thích quan hệ giữa `Hello.java`, `Hello.class`, JVM và classpath.
4. Truyền đối số dòng lệnh cho chương trình, sửa mã và biên dịch lại.
5. Dùng `-d`, `-cp` và `--release 24` cho cấu trúc có package.
6. Phân biệt `java Hello.java` với `javac Hello.java` rồi `java Hello`; nhận diện phần nào là tính năng chuẩn, phần nào là preview của Java 24.

**Điều kiện đầu vào:** JDK 24 đã được cài đặt, một terminal (PowerShell, Command Prompt, Bash hoặc tương đương) và một trình soạn thảo văn bản lưu được UTF-8. Bài này không cần IDE, Maven hay Gradle.

> **Lưu ý phiên bản:** Java 24 là bản phát hành không thuộc nhánh LTS. Kể từ khi Java 25 LTS ra mắt, JDK 24 không còn là lựa chọn mặc định thích hợp cho dự án production cần cập nhật bảo mật dài hạn. Bài thực hành dùng JDK 24 để học đúng bối cảnh phiên bản; cú pháp biên dịch/chạy ở đây vẫn là kiến thức nền khi chuyển sang JDK còn được bảo trì.

## 2. Kiểm tra JDK trước khi viết mã

Mở terminal rồi chạy:

~~~shell
java --version
javac --version
~~~

Khi sử dụng JDK 24, dòng thông tin phiên bản của cả hai lệnh phải cho thấy phiên bản chính **24** (số bản vá, nhà phân phối và chuỗi build có thể khác nhau).

- `java` là chương trình khởi chạy ứng dụng trên Java Virtual Machine (JVM).
- `javac` là trình biên dịch mã nguồn Java sang các tệp bytecode `.class`.
- Có `java` nhưng thiếu `javac` thường nghĩa là bạn đang trỏ tới runtime không kèm trình biên dịch, hoặc biến `PATH` chưa trỏ đến thư mục `bin` của JDK.

Nếu đang cài nhiều JDK, tìm chương trình thực tế mà terminal gọi:

~~~powershell
# PowerShell hoặc Command Prompt trên Windows
where.exe java
where.exe javac
~~~

~~~bash
# macOS/Linux (shell hỗ trợ command -v)
command -v java
command -v javac
~~~

Đối chiếu đường dẫn với bản JDK mong muốn. Khi vừa sửa `PATH` hay `JAVA_HOME`, mở **terminal mới** rồi chạy lại hai lệnh kiểm tra. `JAVA_HOME` nên trỏ đến thư mục gốc JDK, còn `PATH` chứa thư mục `bin` của JDK đó. Không cần đổi cấu hình toàn hệ thống chỉ để thử một đoạn mã nếu đã có terminal đang dùng đúng JDK.

## 3. Viết chương trình Hello đầu tiên

Tạo một thư mục học tập mới, chuyển vào đó và dùng trình soạn thảo tạo tệp **`Hello.java`**:

~~~shell
mkdir hello-java24
cd hello-java24
~~~

Nội dung `Hello.java`:

~~~java
public class Hello {
    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "Java 24";
        System.out.println("Xin chào, " + name + "!");
    }
}
~~~

Giải thích từng phần:

| Thành phần | Ý nghĩa |
|---|---|
| `public class Hello` | Khai báo lớp tên `Hello`. Vì lớp là `public`, tên tệp phải là `Hello.java` (đúng cả chữ hoa/chữ thường). |
| `public static void main(String[] args)` | Điểm bắt đầu chương trình theo cú pháp Java truyền thống, ổn định và dùng rộng rãi. |
| `String[] args` | Mảng các đối số người dùng truyền sau tên lớp khi chạy. |
| `args.length > 0 ? args[0] : "Java 24"` | Lấy đối số đầu tiên nếu có; nếu không, dùng giá trị mặc định. |
| `System.out.println(...)` | Ghi một dòng ra đầu ra chuẩn (terminal). |

Lưu mã nguồn dưới dạng **UTF-8**. Văn bản tiếng Việt trong chuỗi `"Xin chào"` cũng là dữ liệu mã nguồn, nên mã hóa của tệp cần nhất quán với trình biên dịch.

### Bước 1: Biên dịch

Đứng trong thư mục `hello-java24`, chạy:

~~~shell
javac -encoding UTF-8 Hello.java
~~~

Nếu không có lỗi, `javac` thường **không in thông báo thành công**. Thư mục làm việc sẽ có:

~~~text
hello-java24/
├── Hello.java
└── Hello.class
~~~

`Hello.class` chứa bytecode mà JVM có thể nạp và thực thi; đây không phải tệp mã nguồn và cũng không phải ứng dụng thực thi độc lập kiểu `.exe`. Tùy chọn `-encoding UTF-8` chỉ rõ cách đọc tệp nguồn; ngay cả khi môi trường mặc định đã là UTF-8, ghi rõ tùy chọn sẽ giúp bài thực hành dễ lặp lại.

### Bước 2: Chạy lớp đã biên dịch

~~~shell
java -cp . Hello
~~~

Kết quả:

~~~text
Xin chào, Java 24!
~~~

`-cp .` (viết đầy đủ là `--class-path .`) yêu cầu Java tìm các lớp trong **thư mục hiện tại**; `Hello` là tên lớp cần chạy, **không phải** tên tệp `Hello.class`. Với môi trường mặc định và không có cấu hình classpath đặc biệt, `java Hello` cũng thường chạy được, nhưng chỉ rõ `-cp .` giúp hạn chế tác động của biến môi trường `CLASSPATH`.

### Bước 3: Truyền đối số

~~~shell
java -cp . Hello Minh
java -cp . Hello "Lập trình viên"
~~~

Kết quả lần lượt:

~~~text
Xin chào, Minh!
Xin chào, Lập trình viên!
~~~

Dấu ngoặc kép trong lệnh thứ hai đảm bảo cụm có khoảng trắng được truyền thành **một** đối số. Ở đây `args[0]` nhận `Minh` hoặc `Lập trình viên`. Đối số đặt **sau tên lớp**, nên không nhầm với tùy chọn của `java`.

### Bước 4: Thay mã nguồn thì biên dịch lại

Thử sửa `"Xin chào, "` thành `"Chúc mừng bạn, "`, lưu `Hello.java` rồi chạy:

~~~shell
javac -encoding UTF-8 Hello.java
java -cp . Hello
~~~

Đầu ra sẽ đổi thành `Chúc mừng bạn, Java 24!`. Nếu chỉ sửa `.java` rồi chạy lại `java -cp . Hello` mà bỏ qua biên dịch, JVM vẫn dùng bytecode `.class` **cũ**, nên kết quả có thể không đổi.

## 4. Hiểu luồng thực thi

~~~mermaid
flowchart LR
    A["Hello.java<br/>Mã nguồn Java"] -->|"javac"| B["Hello.class<br/>Bytecode"]
    B -->|"java -cp . Hello"| C["JVM<br/>Nạp và chạy lớp"]
    C --> D["Terminal<br/>Xin chào, Java 24!"]
~~~

| Lệnh | Đầu vào chính | Kết quả |
|---|---|---|
| `javac -encoding UTF-8 Hello.java` | Mã nguồn `.java` | Kiểm tra cú pháp, kiểu dữ liệu và ghi `.class` nếu thành công. |
| `java -cp . Hello` | Tên lớp `Hello` và classpath | Khởi động JVM, tìm lớp và gọi `main`. |
| `java Hello.java` | Đường dẫn mã nguồn `.java` | Kích hoạt **source-file mode**, biên dịch trong quá trình khởi chạy rồi thực thi; không cần tự tạo `Hello.class` trước. |

Mã bytecode do JDK 24 tạo ở chế độ mặc định có **class-file major version 68**. JVM đời cũ hơn Java 24 không hiểu định dạng này. Ngược lại, khi dùng JDK mới hơn, bạn có thể yêu cầu biên dịch theo phiên bản đích cụ thể nếu trình biên dịch còn hỗ trợ phiên bản đó.

## 5. Chạy trực tiếp tệp .java: source-file mode

Với chương trình nhỏ, JDK 24 cho phép chạy:

~~~shell
java Hello.java
java Hello.java Linh
~~~

Kết quả tương ứng:

~~~text
Xin chào, Java 24!
Xin chào, Linh!
~~~

Đây là **chức năng chuẩn đã tồn tại trước Java 24**, không cần `--enable-preview`. Java launcher nhận diện phần mở rộng `.java`, tự biên dịch mã nguồn và chạy lớp khởi đầu. Với source-file mode, kết quả biên dịch được dùng trong phiên chạy này; không cần có sẵn `Hello.class` và không tạo ra tệp `.class` bên cạnh mã nguồn theo cách `javac Hello.java` làm.

Bạn cũng có thể chỉ rõ mức ngôn ngữ/API khi chạy trực tiếp:

~~~shell
java --source 24 Hello.java
~~~

Khi truyền `--source 24`, Java launcher dùng ngữ nghĩa tương đương `--release 24` cho bước biên dịch trong source-file mode. Trên chính JDK 24, ví dụ đơn giản này không cần `--source`; tùy chọn có ích khi bạn cần thể hiện rõ phiên bản mục tiêu.

**Chọn cách nào?** `java Hello.java` thuận tiện để thử ví dụ, bài tập nhỏ và script. Quy trình `javac` → `java` cho bạn kiểm soát đầu ra `.class`, classpath, thư mục build và các bước kiểm thử/đóng gói; đó là nền tảng khi làm ứng dụng lớn hơn. Source-file mode của JDK 24 còn có thể tìm và biên dịch các nguồn phụ thuộc trong cây mã nguồn phù hợp, nhưng không thay thế toàn bộ quy trình build của dự án có nhiều cấu hình/phụ thuộc.

## 6. Tách mã nguồn và bytecode bằng -d, tổ chức package

Dự án thực tế thường không đặt lẫn các tệp nguồn và `.class`. Hãy tạo **một ví dụ độc lập** với cấu trúc:

~~~text
demo-project/
└── src/
    └── demo/
        └── Greeter.java
~~~

Nội dung `src/demo/Greeter.java`:

~~~java
package demo;

public class Greeter {
    public static void main(String[] args) {
        String who = args.length == 0 ? "bạn" : args[0];
        System.out.println("Chào " + who + "!");
    }
}
~~~

Từ thư mục gốc `demo-project`, biên dịch:

~~~shell
mkdir out
javac --release 24 -encoding UTF-8 -d out src/demo/Greeter.java
~~~

Sau đó chạy:

~~~shell
java -cp out demo.Greeter
java -cp out demo.Greeter Hà
~~~

Kết quả:

~~~text
Chào bạn!
Chào Hà!
~~~

Cấu trúc lúc này:

~~~text
demo-project/
├── src/
│   └── demo/
│       └── Greeter.java
└── out/
    └── demo/
        └── Greeter.class
~~~

Cần hiểu ba chi tiết:

- `package demo;` đặt lớp trong package `demo`. Tên lớp đầy đủ là `demo.Greeter`; vì vậy lệnh chạy phải dùng **tên đầy đủ**, không chỉ `Greeter`.
- `-d out` đặt bytecode vào thư mục đầu ra, đồng thời tổ chức đường dẫn con theo package. Dùng `-cp out` để JVM tìm `demo/Greeter.class` từ **gốc classpath**.
- `--release 24` yêu cầu trình biên dịch tạo class file và kiểm tra ngôn ngữ/API theo mức phát hành Java 24. Trên JDK 24, đây là cách ghi rõ mục tiêu; trên JDK mới hơn, nó chỉ có tác dụng nếu compiler còn hỗ trợ `24`. Không kết hợp `--release` với `--source` hay `--target` trong cùng lệnh.

Đối với mã Java **không thuộc named module** như ví dụ này, `-cp` là cách đặt classpath phù hợp. Khi dự án dùng Java Platform Module System với `module-info.java`, cách cấu hình sẽ chuyển sang `--module-path` và các lệnh tương ứng; không cần module path để hoàn thành bài cơ bản này.

### Đường dẫn classpath trên các hệ điều hành

Nếu sau này cần nhiều thư mục/JAR, các thành phần classpath ngăn cách bằng dấu:

| Hệ điều hành | Ví dụ |
|---|---|
| Windows | `java -cp "out;libs/example.jar" demo.Greeter` |
| macOS/Linux | `java -cp "out:libs/example.jar" demo.Greeter` |

Đây là **ví dụ cú pháp**: `libs/example.jar` phải thực sự tồn tại khi bạn dùng lệnh đó. Trong bài hiện tại, chương trình chỉ dùng thư viện chuẩn nên `-cp out` là đủ. Hãy đặt classpath **tường minh trong lệnh** thay vì dựa vào cấu hình `CLASSPATH` toàn hệ thống khó kiểm soát.

## 7. Cú pháp chuẩn và tính năng phụ thuộc phiên bản Java 24

Java 24 có một số khả năng mới quan trọng cho người học, nhưng không phải mọi cú pháp xuất hiện trong ví dụ Java 24 đều đã trở thành tính năng chuẩn tại thời điểm phát hành.

| Khả năng | Trạng thái trong JDK 24 | Cách dùng trong bài |
|---|---|---|
| `public static void main(String[] args)` | Cú pháp chuẩn, tương thích lâu dài | Dùng cho cả hai ví dụ. |
| `javac`, `java`, `-d`, `-cp`, `--release` | Công cụ/tùy chọn thông dụng, chuẩn của JDK | Dùng trong toàn bộ quy trình. |
| `java Hello.java` (source-file mode) | Đã là tính năng ổn định trước JDK 24 | Dùng để chạy thử nhanh. |
| *Simple Source Files and Instance Main Methods* (JEP 495) | **Fourth Preview** trong Java 24 | Chỉ giới thiệu phạm vi; không dùng để tránh lệ thuộc cú pháp preview. |

Nếu cố ý thử tính năng ngôn ngữ preview **trên JDK 24**, cần bật nó ở cả bước biên dịch và chạy class đã tạo, ví dụ dạng lệnh tổng quát:

~~~shell
javac --enable-preview --release 24 TenLop.java
java --enable-preview -cp . TenLop
~~~

Ví dụ này chỉ minh họa **vị trí của cờ**; `TenLop.java` phải chứa mã thực sự sử dụng cú pháp thích hợp và phù hợp với tên lớp. Khi dùng source-file mode, cờ preview đặt trước tên tệp, chẳng hạn `java --enable-preview TenLop.java`. Các tính năng preview có thể thay đổi hoặc được chuẩn hóa theo hình thức khác ở JDK sau; không nên coi cú pháp preview của 24 là hợp đồng tương thích dài hạn.

Điểm cốt lõi là **không cần preview** để học, biên dịch hay chạy chương trình Hello bằng cú pháp `main` truyền thống.

## 8. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `javac` không được nhận diện (`command not found` / `not recognized`) | Chưa cài JDK đầy đủ hoặc `PATH` chưa trỏ tới JDK `bin` | Kiểm tra `javac --version`, đường dẫn chương trình, cấu hình `JAVA_HOME`/`PATH` rồi mở terminal mới. |
| `class Hello is public, should be declared in a file named Hello.java` | Tên lớp `public` và tên tệp khác nhau | Đặt tên `Hello.java` đúng chính tả/chữ hoa. |
| `Could not find or load main class Hello` | Sai thư mục làm việc, sai classpath hoặc sai tên lớp/package | Kiểm tra `Hello.class`; chạy `java -cp . Hello` tại đúng thư mục, hoặc dùng `java -cp out demo.Greeter`. |
| `Main method not found` | Không có điểm vào phù hợp với cách khởi chạy | Dùng đúng `public static void main(String[] args)` cho chương trình cơ bản. |
| `UnsupportedClassVersionError` | JVM chạy ứng dụng cũ hơn mức bytecode đã biên dịch | So sánh `java --version` và `javac --version`; dùng runtime đủ mới hoặc biên dịch lại với `--release` phù hợp. |
| `unmappable character for encoding` hoặc chữ Việt hiển thị lỗi | Mã hóa tệp nguồn/terminal không khớp | Lưu mã nguồn UTF-8, biên dịch với `-encoding UTF-8`; nếu biên dịch thành công nhưng terminal hiện sai dấu, kiểm tra mã hóa hiển thị của terminal. |
| Chạy lại vẫn thấy kết quả cũ | Đã sửa `.java` nhưng chưa cập nhật `.class` | Biên dịch lại, hoặc dùng source-file mode `java Hello.java` khi muốn thử nhanh. |
| `package ... does not exist` | Thiếu mã nguồn/lớp/thư viện trong đường tìm kiếm của compiler | Kiểm tra tệp phụ thuộc, cấu hình `--class-path` hoặc `--source-path` khi cần. |

Các thông báo cụ thể có thể khác một chút giữa các phiên bản và nhà phân phối JDK. Hãy đọc **dòng lỗi đầu tiên có vị trí tệp/dòng mã** khi `javac` báo lỗi, kiểm tra đầu vào của lệnh rồi chạy lại; không cần xóa toàn bộ thư mục dự án để xử lý các lỗi cơ bản.

## 9. Tự thực hành và tự kiểm tra

1. **Đối số:** Chạy `java -cp . Hello "Người học Java"`. Giải thích tại sao chuỗi có khoảng trắng vẫn được xem là `args[0]`.
2. **Vòng sửa–biên dịch–chạy:** Đổi thông điệp trong `Hello.java`. Thử chạy class trước khi biên dịch lại, sau đó biên dịch và so sánh kết quả.
3. **Chạy mã nguồn:** Tạm chuyển `Hello.class` ra khỏi thư mục làm việc, chạy `java Hello.java` và giải thích tại sao lệnh vẫn hoạt động. Khôi phục file nếu bạn còn muốn dùng class đã biên dịch.
4. **Package/classpath:** Trong ví dụ `demo-project`, thử `java -cp out Greeter` rồi `java -cp out demo.Greeter`; giải thích vì sao chỉ lệnh thứ hai đúng.
5. **Đầu ra build:** Mở thư mục `out/demo` và xác nhận `Greeter.class` được đặt đúng cấu trúc package.
6. **Tương thích:** Dùng `javac --help` để kiểm tra `--release` mà compiler hiện tại hỗ trợ; giải thích vì sao không nên tùy ý dùng bytecode Java 24 với runtime Java 23.

Bạn hoàn thành bài khi có thể **tự tạo một tệp mã nguồn mới, biên dịch ra thư mục riêng, khởi chạy bằng tên lớp đầy đủ và giải thích đầu ra/lỗi phát sinh** mà không phụ thuộc nút Run của IDE.

## 10. Ghi nhớ để áp dụng cho dự án thực tế

- Với chương trình đơn giản: `javac -encoding UTF-8 Hello.java` → `java -cp . Hello`.
- Với cấu trúc có package: `javac --release 24 -encoding UTF-8 -d out src/demo/Greeter.java` → `java -cp out demo.Greeter`.
- Để chạy thử nhanh: `java Hello.java` là source-file mode đã ổn định, không cần bật tính năng preview.
- Kiểm tra **đúng cặp** `java`/`javac`; nếu dự án có yêu cầu phiên bản, xác định mức `--release` và runtime đích rõ ràng.
- Đối với hệ thống cần bảo trì lâu dài, dùng một dòng JDK còn được hỗ trợ; chuyển JDK cần đi kèm chạy lại build, kiểm thử và xác minh tương thích thư viện.

## Tài liệu tham khảo chính thức

1. Oracle, [The javac Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html): cú pháp `javac`, `-d`, `-encoding`, `--release` và classpath.
2. Oracle, [The java Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): cách chạy lớp, truyền tham số, source-file mode và classpath.
3. Oracle, [Simple Source Files and Instance Main Methods — Java 24](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): xác nhận tính năng JEP 495 là preview trong Java 24.
4. Oracle, [Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): phân biệt các bản hỗ trợ dài hạn với bản phát hành ngắn hạn.
