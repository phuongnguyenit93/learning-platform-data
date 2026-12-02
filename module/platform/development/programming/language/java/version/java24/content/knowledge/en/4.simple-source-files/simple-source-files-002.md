# Viết `void main()` và chọn chữ ký `main` hợp lệ trong Java 24

## 1. Mục tiêu và trạng thái tính năng

Trong Java truyền thống, chương trình thường bắt đầu bằng phương thức `public static void main(String[] args)` nằm trong một lớp tường minh. **Java 24** mở rộng cách viết điểm khởi chạy: phương thức `main` có thể là **instance method** (không có `static`), có thể không có tham số và có thể không khai báo `public`. Đồng thời, một **simple source file** có thể chứa `void main()` ngay ở cấp tệp mà không cần tự viết `class`.

Đây là **JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)** của Java 24, phục vụ việc học Java, viết chương trình ngắn, bản thử nghiệm và công cụ nhỏ. Trong module `JAVA_VERSION_JAVA24`, tính năng này là một phần của quá trình khảo sát JDK mới bên cạnh Stream Gatherers, Class-File API, virtual threads, AOT và mật mã hậu lượng tử; mỗi nhóm tính năng có trạng thái chuẩn hóa riêng.

> **Trạng thái đến tháng 11/2026:** Cú pháp `void main()` và tệp nguồn rút gọn **không lỗi thời**. Chúng đã trở thành **tính năng chính thức trong Java 25**, theo **JEP 512 — Compact Source Files and Instance Main Methods**, với một vài điều chỉnh về API I/O. Khi **đích là Java 24**, vẫn phải sử dụng cách bật preview của chính JDK 24; khi **đích là Java 25 trở lên**, không cần preview cho tính năng đã chính thức. Java 24 là bản **non-LTS** cũ; đối với dự án duy trì dài hạn, chọn JDK còn được hỗ trợ (ví dụ JDK 25 LTS) và kiểm thử tương thích.

| Nội dung | Java 24 | Java 25 trở lên |
| --- | --- | --- |
| Tên chính thức | **Simple Source Files and Instance Main Methods** | **Compact Source Files and Instance Main Methods** |
| Trạng thái | JEP 495, **preview lần 4** | JEP 512, **permanent** từ Java 25 |
| `void main()`, `void main(String[] args)` dạng instance | Có khi bật preview | Có trực tiếp |
| `main` viết ngoài `class` tường minh | Có khi bật preview; compiler tạo lớp ngầm | Có trực tiếp; tiếp tục dùng lớp ngầm |
| I/O rút gọn | `java.io.IO`, các phương thức như `println(...)` được import tĩnh ngầm trong simple source file | `java.lang.IO`; dùng `IO.println(...)` hoặc import tĩnh rõ ràng, **không còn** tự import phương thức |
| Khuyến nghị cho ví dụ chạy qua nhiều bản JDK | `System.out.println(...)` | `System.out.println(...)` |

## 2. Hiểu đúng `main`, `class` và tệp nguồn đơn giản

### Cách viết cổ điển vẫn hợp lệ

```java
public class HelloClassic {
    public static void main(String[] args) {
        System.out.println("Chào từ main cổ điển!");
    }
}
```

Đây vẫn là lựa chọn phù hợp cho codebase truyền thống, công cụ cần hỗ trợ JDK cũ hoặc dự án có quy ước rõ ràng về điểm khởi chạy. **Java 24 không xóa bỏ cách viết này**. Với đoạn mã trên, không cần bật preview vì không dùng tính năng preview.

### Cách viết mới trong Java 24: tệp chỉ có `void main()`

Tạo tệp **`HelloSimple.java`**:

```java
void main() {
    System.out.println("Chào từ Java 24!");
}
```

Ở đây:

- `void` là kiểu trả về bắt buộc đối với phương thức `main` có thể khởi chạy.
- `main()` không nhận tham số; khác với `main(String[] args)` ở việc không cần nhận đối số từ dòng lệnh.
- Không có `static` nên đây là **instance method**; trình khởi chạy tạo đối tượng của lớp rồi mới gọi `main()`.
- Không có cặp `class HelloSimple { ... }`, nhưng Java **vẫn dùng lớp**. Compiler tạo một **implicitly declared class** (lớp được khai báo ngầm) cho tệp nguồn.
- Lớp ngầm thuộc **unnamed package**, là lớp `final`, có constructor không tham số và không thể tham chiếu trực tiếp bằng tên trong mã nguồn Java.

Đừng nhầm với “top-level function” độc lập như ở các ngôn ngữ khác: trong Java, `main` này vẫn là phương thức của một lớp.

### Chạy tệp `HelloSimple.java` bằng JDK 24

Kiểm tra compiler và runtime:

```shell
java -version
javac -version
```

Hai lệnh phải dùng **JDK 24** cho các ví dụ preview tiếp theo. **Cách A: chạy trực tiếp từ tệp nguồn** (source-file mode, biên dịch vào bộ nhớ):

```shell
java --enable-preview --source 24 HelloSimple.java
```

Kết quả:

```text
Chào từ Java 24!
```

**Cách B: biên dịch rồi chạy**:

```shell
javac --enable-preview --release 24 HelloSimple.java
java --enable-preview HelloSimple
```

`--enable-preview` bật phần ngôn ngữ đang preview. `--release 24`/`--source 24` đặt phiên bản ngôn ngữ/API trong lúc biên dịch, còn `java --enable-preview` bật thực thi bytecode preview. Với `.java`, lệnh chạy nguồn bằng JDK 24 có thể rút ngắn thành `java --enable-preview HelloSimple.java`, do launcher tự suy ra source release hiện tại. Trong hướng dẫn này, viết rõ `--source 24` để người học dễ phân biệt hai kiểu chạy.

**Không dùng JDK 25/26 để biên dịch “preview của Java 24” bằng cách gắn `--enable-preview --release 24`:** compiler chỉ bật preview của **phiên bản JDK hiện hành**. Nếu dùng JDK 25 trở lên, biên dịch theo ngôn ngữ và API của phiên bản đó.

### Cùng ví dụ trên Java 25 đã chuẩn hóa

Trên **JDK 25**, vẫn giữ nguyên nội dung `HelloSimple.java`, nhưng chạy đơn giản:

```shell
java HelloSimple.java
```

Hoặc:

```shell
javac HelloSimple.java
java HelloSimple
```

Các lệnh JDK 25 không dùng `--enable-preview` **vì riêng tính năng này đã hoàn thiện**, không hàm ý mọi tính năng preview khác của JDK 25 đều đã chuẩn hóa.

## 3. Các chữ ký `main` được phép khởi chạy trong Java 24

Để được chọn làm **launchable main method**, phương thức phải thỏa mãn đồng thời:

1. Tên đúng là `main` và **kiểu trả về là `void`**.
2. Có **0 tham số** hoặc **1 tham số kiểu `String[]`** (có thể viết `String...` theo cú pháp varargs).
3. Mức truy cập là `public`, `protected` hoặc **package-private** (bỏ access modifier); **`private` không được**.
4. Có thể là **`static` hoặc instance**. Phương thức instance chỉ chạy được khi trình khởi chạy có thể tạo đối tượng bằng constructor không tham số có quyền truy cập phù hợp.

Những tổ hợp dưới đây đều là dạng chữ ký có thể làm điểm khởi chạy trong **Java 24 khi bật preview**. Mỗi dòng là **một phương thức riêng**, không phải khai báo đồng thời toàn bộ trong cùng lớp.

| Chữ ký | Kiểu | Hợp lệ làm điểm khởi chạy? |
| --- | --- | --- |
| `public static void main(String[] args)` | Static, nhận đối số | Có; cũng là dạng cổ điển |
| `public static void main(String... args)` | Static, varargs | Có; tương đương tham số `String[]` |
| `static void main(String[] args)` | Static, package-private | Có |
| `protected static void main()` | Static, không tham số | Có |
| `public static void main()` | Static, không tham số | Có |
| `public void main(String[] args)` | Instance, nhận đối số | Có |
| `protected void main(String... args)` | Instance, varargs | Có |
| `void main(String[] args)` | Instance, package-private | Có |
| `public void main()` | Instance, không tham số | Có |
| `protected void main()` | Instance, không tham số | Có |
| `void main()` | Instance, package-private | Có |
| `private void main()` | Instance, private | **Không** |
| `private static void main(String[] args)` | Static, private | **Không** |
| `int main()` | Sai kiểu trả về | **Không** |
| `void main(String name)` | Sai kiểu tham số | **Không** |
| `void main(Object[] values)` | Sai kiểu tham số | **Không** |

**Ghi nhớ:** `String... args` và `String[] args` có cùng chữ ký phương thức ở cấp kiểu tham số, vì vậy **không thể** khai báo cả hai để overload trong một lớp. Tên biến `args` có thể thay bằng tên khác, ví dụ `arguments`; `throws Exception` cũng được phép trong khai báo `main`.

### Ví dụ instance `main` nằm trong lớp tường minh

Tạo **`Greeting.java`**:

```java
class Greeting {
    private final String message = "Xin chào!";

    void main(String[] args) {
        String who = args.length > 0 ? args[0] : "Java 24";
        System.out.println(message + " " + who);
    }
}
```

Chạy bằng **JDK 24**:

```shell
javac --enable-preview --release 24 Greeting.java
java --enable-preview Greeting "Lập trình viên"
```

Kết quả:

```text
Xin chào! Lập trình viên
```

Trường hợp này **có khai báo `class`**; phần được mở rộng chính là chữ ký `void main(String[] args)` không có `public static`. Không nên đồng nhất “instance main” với “simple source file”: có thể sử dụng chúng độc lập.

## 4. Nếu có nhiều `main`, Java gọi phương thức nào?

Trong Java 24, quy tắc chọn phương thức khởi chạy **ưu tiên số tham số**:

1. Nếu tìm được candidate `main(String[] args)` (hoặc `main(String... args)`), **chọn phương thức đó**.
2. Nếu không có candidate nhận `String[]`, tìm `main()` **không tham số**.
3. Nếu không có candidate nào hợp lệ, launcher báo lỗi.
4. Khi phương thức được chọn là `static`, gọi trực tiếp; khi là instance, khởi tạo đối tượng rồi gọi phương thức.

**Không có quy tắc “luôn ưu tiên static hơn instance”.** Phương thức nhận `String[]` được chọn ngay cả khi phương thức `main()` kia là `static`.

Ví dụ, tệp **`MainPriority.java`**:

```java
static void main() {
    System.out.println("main() không tham số");
}

void main(String[] args) {
    System.out.println("main(String[]): " + args.length + " đối số");
}
```

Chạy bằng JDK 24:

```shell
java --enable-preview --source 24 MainPriority.java one two
```

Kết quả:

```text
main(String[]): 2 đối số
```

Trình khởi chạy không gọi `static void main()` trong ví dụ trên, vì candidate có tham số `String[]` được ưu tiên. Khi viết bài học cho người mới, **nên khai báo chỉ một `main`** để ý định rõ ràng.

### Instance `main` cần constructor không tham số thích hợp

Với **simple source file**, compiler tự tạo lớp ngầm cùng constructor không tham số nên trường hợp `void main()` thông thường hoạt động ngay. Với **class tường minh**, một instance `main` phải có thể dùng một constructor **không tham số** có quyền `public`, `protected` hoặc package-private.

Ví dụ **`BadConstructor.java`**:

```java
class BadConstructor {
    BadConstructor(String value) {
        System.out.println(value);
    }

    void main() {
        System.out.println("Không khởi chạy được bằng instance main.");
    }
}
```

Đoạn mã có thể biên dịch, nhưng launcher không thể gọi `main()` vì lớp **chỉ có constructor nhận `String`**. Sửa bằng cách khai báo thêm constructor không tham số thích hợp, hoặc sử dụng `static main` nếu không cần trạng thái của đối tượng:

```java
class GoodConstructor {
    GoodConstructor() {
    }

    void main() {
        System.out.println("Khởi chạy thành công.");
    }
}
```

## 5. Tệp nguồn đơn giản có thể chứa thêm gì?

Ngoài `main`, simple source file có thể khai báo **field, method, lớp/kiểu lồng bên trong**; tất cả thuộc lớp ngầm, không phải khai báo toàn cục độc lập.

Tạo **`CounterDemo.java`**:

```java
int counter = 0;

void add(int amount) {
    counter += amount;
}

void main(String[] args) {
    int step = args.length == 0 ? 1 : Integer.parseInt(args[0]);
    add(step);
    add(step);
    System.out.println("counter = " + counter);
}
```

```shell
java --enable-preview --source 24 CounterDemo.java 3
```

Kết quả: `counter = 6`. Lớp ngầm có trạng thái `counter` và phương thức `add(...)`; instance `main` truy cập trực tiếp những thành phần này.

Một số giới hạn cần nhớ:

- Tệp rút gọn phải có **phương thức khởi chạy hợp lệ**; không thể chỉ có field hoặc một method tùy ý mà thiếu `main`.
- Không khai báo `package ...;` trong simple source file; lớp ngầm thuộc unnamed package.
- Không thể tự khai báo constructor bằng tên lớp ngầm hay gọi `new HelloSimple()` trong mã Java, vì tên lớp ngầm không thể tham chiếu trực tiếp từ mã nguồn.
- Khi ứng dụng lớn dần, có thể chuyển phần khai báo thành viên vào một **`class` tường minh** (giữ các câu `import` ngoài lớp) để làm rõ API, namespace, cấu trúc module và khả năng kiểm thử.

## 6. Bật preview đúng trong IDE và công cụ build

Nếu bài học yêu cầu **chính Java 24**, cần đồng bộ **compiler**, **language level** và **runtime**:

| Môi trường | Cấu hình tối thiểu cần kiểm tra |
| --- | --- |
| **IntelliJ IDEA** | Project/Module SDK dùng **JDK 24**; language level **24 (Preview)**; thêm `--enable-preview` vào VM options của Run/Debug nếu IDE chưa tự thêm; đồng bộ cấu hình build nếu dùng Maven/Gradle. |
| **Eclipse IDE** | Chọn JDK 24 ở Installed JREs/JRE System Library, Java compiler compliance **24** và bật preview features; Run Configuration dùng JDK 24 với `--enable-preview`. |
| **Visual Studio Code** | Java extension và project runtime phải nhận JDK 24; nếu chạy `java` trực tiếp bằng terminal, dùng các lệnh mục 2; nếu Run/Debug, cấu hình JVM preview trong launch configuration phù hợp và kiểm tra compiler options. |
| **Maven/Gradle** | Cấu hình JDK 24, source/release **24**, cho phép `--enable-preview` ở **compile** và **run/test**; không chỉ bật ở VM chạy ứng dụng. |

Ví dụ minh họa các tùy chọn cốt lõi của compiler và runtime:

```text
Compiler: javac --enable-preview --release 24 ...
Runtime:  java  --enable-preview ...
```

Đối với Java 25 LTS hoặc các bản JDK mới còn hỗ trợ, dùng chế độ **thông thường** cho `void main()` và compact source files. Không bật preview một cách đại trà chỉ để chạy tính năng vốn đã chính thức; preview chỉ dành cho các JEP khác thật sự cần nó.

## 7. Lỗi thường gặp và cách xác minh

| Triệu chứng | Giải thích | Hướng giải quyết |
| --- | --- | --- |
| `void main()` ở cấp tệp bị báo lỗi cú pháp trên JDK 24 | Chưa bật preview hoặc compiler của IDE chạy JDK khác | Xác thực `javac -version`, bật `--enable-preview --release 24` và đồng bộ language level. |
| `Preview features are not enabled` | `--enable-preview` thiếu ở quá trình compile hoặc runtime | Bật **cả hai phía**; Run Configuration có thể khác terminal. |
| `Main method not found` hoặc thông báo tương đương | Chữ ký `main` là `private`, sai kiểu trả về/tham số, hoặc không có candidate | Đối chiếu bảng chữ ký ở mục 3; dùng `void main()` hay `void main(String[] args)` hợp lệ. |
| Instance `main` không khởi chạy dù chữ ký đúng | Không có constructor không tham số có thể truy cập | Thêm constructor không tham số phù hợp hoặc đổi `main` sang `static`. |
| Cả `main()` và `main(String[])` đều tồn tại nhưng chạy khác dự đoán | Quy tắc chọn ưu tiên phương thức nhận `String[]` | Giữ một điểm khởi chạy hoặc chấp nhận thứ tự chọn ở mục 4. |
| `println("...")` chạy ở Java 24 nhưng lỗi ở Java 25 | Import tĩnh ngầm của `java.io.IO` ở preview không còn trong JEP 512 | Dùng `System.out.println(...)` cho code đa phiên bản, hoặc `IO.println(...)` theo `java.lang.IO` trên JDK 25+. |
| `java --enable-preview` từ JDK mới không chạy bytecode preview được biên dịch bằng JDK 24 | Preview bytecode chỉ tương thích với phiên bản Java đã biên dịch | Biên dịch lại nguồn theo JDK đích; kiểm tra thay đổi ở JEP 512 và thử nghiệm lại. |
| Chạy Java 24 code bằng JDK 23/JDK cũ hơn | Compiler/runtime không hỗ trợ phiên bản hoặc tính năng preview của Java 24 | Cài đúng JDK 24 để thử nghiệm bản preview, hoặc chuyển nguồn sang phiên bản hiện được hỗ trợ. |

**Bài tự kiểm tra nhanh:** Tạo ba tệp riêng: (1) chỉ có `void main()`, (2) class tường minh có `void main(String[] args)`, (3) lớp có cả `static void main()` và `void main(String[])`. Chạy với JDK 24 cùng `--enable-preview` rồi dự đoán phương thức được gọi; sau đó kiểm tra bằng đầu ra. Lặp lại bằng JDK 25 với các lệnh không có preview để thấy tính năng đã được chuẩn hóa.

## 8. Khi nào nên chọn dạng nào?

- **`void main()` trong compact/simple source file:** phù hợp với bài tập, demo API Java 24, tiện ích một tệp và chương trình thử nhanh; dùng `System.out.println` nếu cần tương thích khi nâng từ Java 24 lên Java 25+.
- **`void main(String[] args)`:** nên chọn khi muốn nhận tham số dòng lệnh nhưng không cần boilerplate của `public static`; class có thể tường minh hoặc ngầm.
- **`public static void main(String[] args)`:** vẫn phù hợp với dự án phải chạy trên JDK cũ, cấu hình framework/công cụ hiện có hoặc quy ước đội nhóm.
- **Ứng dụng lớn và được duy trì lâu dài:** khai báo cấu trúc class/module rõ ràng, đặt JDK và mức `--release` trong build tool; chọn JDK còn hỗ trợ và chạy kiểm thử trên runtime đích.

## Tài liệu chính thức

1. [JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): phạm vi tính năng trong Java 24.
2. [Oracle Java 24 — Simple Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): lớp ngầm, lời gọi `main` và import tự động.
3. [Oracle JLS 24 — Simple Source Files and Instance main Methods (Fourth Preview)](https://docs.oracle.com/en/java/javase/24/docs/specs/simple-source-files-instance-main-methods-jls.html): định nghĩa **candidate main** và thứ tự lựa chọn ở `12.1.4`.
4. [Oracle Java 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) và [The java Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): cách bật preview trong compile, runtime và source-file mode.
5. [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) và [Oracle Java 25 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): tính năng chính thức từ Java 25, khác biệt của `java.lang.IO`.
