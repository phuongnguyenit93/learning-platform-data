# Phần thực hành dùng compact source file và instance main của Java 25 trở lên

> **Chương:** Chương trình gọn · **Module:** `JAVA_VERSION_JAVA23` · **Cập nhật:** 29/11/2026.  
> Bài thực hành tập trung vào **cú pháp đã được chuẩn hóa từ Java 25** theo **JEP 512 — Compact Source Files and Instance Main Methods** và còn sử dụng được trên **JDK 26–27**. Tính năng này từng được thử nghiệm trên **Java 23** dưới tên *Implicitly Declared Classes and Instance Main Methods (Third Preview, JEP 477)*; **không lấy cú pháp preview cũ làm lời giải cho bài mới**. Học viên sẽ tạo, chạy, biên dịch, kiểm tra các chương trình nhỏ, dùng `IO` và các kiểu của `java.base`, xử lý dữ liệu đầu vào, hiểu vòng đời `instance main`, cuối cùng chuyển dần sang class/package thông thường khi ứng dụng lớn lên.

## 1. Kết quả học tập và cách sử dụng bài

Sau bài này, bạn có thể:

1. Viết một file `Hello.java` chỉ chứa `void main()` mà **không khai báo `class`**, chạy bằng `java Hello.java` trên JDK 25+.
2. Dùng `void main(String[] args)` để nhận command-line arguments, kiểm tra thiếu tham số và dữ liệu sai.
3. Tạo fields và helper methods cùng cấp với `main`, hiểu chúng thực chất là thành viên của **lớp được khai báo ngầm**.
4. Dùng `java.lang.IO.println`, `IO.print` và `IO.readln` đúng API chuẩn JDK 25+, tránh `println(...)` không có import.
5. Sử dụng `List`, `Map`, `Stream`, `Files` và `Path` **không khai báo import từng package** trong compact source file nhờ automatic import của `java.base`.
6. So sánh `java File.java` (compile-run theo source-file mode) và `javac File.java` rồi `java File` (compile tường minh); biết chọn cách phù hợp khi kiểm thử/build.
7. Phân biệt **instance main** với static main; áp dụng launch protocol khi có nhiều overload.
8. Chỉ ra giới hạn của implicit class: unnamed package, không gọi bằng class name từ source, không trực tiếp làm reusable public library.
9. Di trú từ preview Java 23 sang **JEP 512 final**; nhận biết lúc nào cần chuyển sang class thông thường, build tool, package và module.

**Phạm vi:** Java SE/JDK **25 trở lên**, không sử dụng một tính năng preview để minh họa compact source file. Các lệnh dưới đây giả định file được lưu bằng UTF-8, terminal đứng ở thư mục chứa file và JDK 25/26/27 đã cài. **Chưa thực sự chạy mã trong nhiệm vụ biên soạn bài**, nên output được đánh dấu là *kết quả kỳ vọng* để học viên kiểm tra.

## 2. Bản đồ phiên bản: vì sao một bài Java 23 lại dùng Java 25?

| Phiên bản | Tên hướng phát triển | Trạng thái tại release | Cách dùng trong bài |
| --- | --- | --- | --- |
| **Java 21** | JEP 445 — Unnamed Classes and Instance Main Methods | Preview lần đầu | Mốc lịch sử, **không** sao chép preview flags cho bài mới |
| **Java 22** | JEP 463 — Implicitly Declared Classes and Instance Main Methods | Preview lần hai | Mốc lịch sử |
| **Java 23** | JEP 477 — Implicitly Declared Classes and Instance Main Methods | **Third Preview** | Giải thích nguồn gốc ý tưởng, không dùng cơ chế preview hiện đã thay |
| **Java 24** | JEP 495 — Simple Source Files and Instance Main Methods | Preview lần bốn | Cầu nối tên gọi, tiếp tục có điều chỉnh trước khi chuẩn hóa |
| **Java 25** | **JEP 512 — Compact Source Files and Instance Main Methods** | **Final, permanent** | **Mốc thực hành chính**, không cần `--enable-preview` |
| **Java 26–27** | Tiếp tục hỗ trợ JEP 512 | Tính năng chuẩn trong Java Language Updates | Có thể áp dụng cùng cú pháp; xác minh behavior bằng JDK thật |

**Điểm nâng cấp không được bỏ qua:** trong Java 23 preview, một số hướng dẫn dùng `java.io.IO` và gọi trực tiếp `println("...")` nhờ implicit static imports. **Từ Java 25 final**, class `IO` thuộc **`java.lang.IO`**, các method `IO.println`/`IO.readln` **không còn tự được static-import**. Vì vậy dùng **`IO.println("Xin chào")`** hoặc `System.out.println(...)`; không viết `println(...)` trần nếu chưa `import static java.lang.IO.println;`.

Tính năng **Module Import Declarations — JEP 511** cũng trở thành chuẩn từ Java 25. Compact source file tự có hiệu ứng import toàn bộ public top-level types của những package được export từ `java.base`, tương tự `import module java.base;`. Đây là một lợi ích quan trọng khi thực hành, nhưng **không có nghĩa mọi thư viện ngoài Java SE đều tự có sẵn**.

Tham khảo: [JEP 512](https://openjdk.org/jeps/512), [JEP 477](https://openjdk.org/jeps/477), [Oracle JDK 25 Language Updates](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html), [Oracle JDK 27 Language Changes](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html).

## 3. Chuẩn bị JDK và thư mục thực hành

Chọn một JDK đang nhận cập nhật bảo mật; ví dụ cuối 2026, **JDK 25 LTS** phù hợp cho lộ trình ổn định, còn **JDK 27** là bản non-LTS gần nhất tại thời điểm viết. JDK 25 LTS không có nghĩa mọi vendor đều cung cấp cùng thời hạn hỗ trợ; tổ chức phải kiểm tra chính sách JDK vendor.

**Các lệnh kiểm tra:**

```bash
java -version
javac -version
java --help
javac --help
```

Kết quả của hai lệnh version cần cho thấy **25 hoặc cao hơn**, không phải JDK 23. Khi máy có nhiều bản JDK, kiểm tra `JAVA_HOME`, `PATH`, executable thực của `java` và `javac` có cùng bản. Một máy dùng `java` 25 nhưng `javac` 21 có thể chạy source-file mode thành công rồi lại compile bằng tool cũ và báo lỗi.

**Cấu trúc thư mục gợi ý (mỗi bài là một file riêng):**

```text
compact-lab/
  Hello.java
  Arguments.java
  State.java
  Greeting.java
  CollectionsDemo.java
  TempFileDemo.java
  MainPriority.java
  App.java
```

Tất cả file Java trong các bài đầu **không có `package` declaration** và **không khai báo top-level class bao quanh main**. Đừng copy mọi ví dụ dưới đây vào cùng một file: các chương trình có các `main` và fields khác nhau, cần được thử lần lượt.

## 4. Thực hành 1 — Hello World chỉ với `void main()`

Tạo `Hello.java`:

```java
void main() {
    IO.println("Xin chào từ Java 25+!");
}
```

Chạy trực tiếp:

```bash
java Hello.java
```

Kết quả kỳ vọng:

```text
Xin chào từ Java 25+!
```

Không cần viết `public class Hello`, `static`, `String[] args`, import `java.lang.IO` hoặc `--enable-preview`. `IO` được tự import như các class khác trong `java.lang`, còn `println` là **static method phải được gọi qua `IO.`** (hoặc có explicit static import).

**Phân tích:**

- `void main()` là **một instance method**, bởi không khai báo `static`.
- Source file không chứa một class declaration, nhưng compiler tạo **lớp ngầm** chứa method này.
- Khi launch, JVM tạo một instance của implicit class rồi gọi `main()` trên instance đó.
- Lời gọi `IO.println(...)` có tác động đầu ra tương đương với `System.out.println(...)` cho trường hợp hiển thị đơn giản này.
- Không có ngôn ngữ Java mới tách biệt tên “script Java”; đây vẫn là **Java language**, được đơn giản hóa để học và làm chương trình nhỏ.

### 4.1. So với mẫu truyền thống

Cách quen thuộc vẫn hoàn toàn hợp lệ trên JDK 25+:

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Xin chào từ Java 25+!");
    }
}
```

**Không phải cú pháp cũ bị loại bỏ.** Kiểu truyền thống phù hợp khi triển khai ứng dụng/module hoặc library có class name và public API rõ ràng. Compact source thích hợp cho bài thực hành, tiện ích nhỏ, thí nghiệm và học nhập môn; bạn vẫn có thể chuyển dần lên class thông thường.

### 4.2. Thực hành ngắn

Đổi message thành một câu tiếng Việt do bạn tự chọn và chạy lại `java Hello.java`. Sau đó đổi `IO.println(...)` thành `System.out.println(...)`. Hai biến thể phải có cùng dòng văn bản. Trả lời: phần nào trong `Hello.java` là **Java source**, phần nào do compiler tạo ngầm?

## 5. Cơ chế lớp ngầm: `compact source file` thật sự chứa gì?

Theo JLS 25, khi compiler thấy methods/fields **không nằm trong một class declaration**, source file được hiểu là **compact compilation unit** và một **implicitly declared class** được tạo để bao bọc members.

Lớp ngầm đó:

- Là **top-level final class** trong **unnamed package** thuộc **unnamed module**.
- Kế thừa `Object`; không kế thừa một class khác hoặc trực tiếp implement interfaces khác.
- Có **default constructor không tham số**, không được khai báo constructor tùy ý.
- Chứa các fields, methods và member type declarations nằm ở cấp nguồn trong compact file.
- Bắt buộc có một **launchable `main`** để file là chương trình có thể chạy.
- Không thể được nhắc tới trong **Java source** bằng tên do compiler đặt; không dùng `new Hello()` để khởi tạo lớp ngầm, cũng không làm reusable type công khai.
- Có thể dùng `this` và method references tới **instance methods** vì vẫn có một instance thực sự.

Sơ đồ:

```mermaid
flowchart TD
    A["State.java: fields, helpers, void main()"] --> B["javac / source-file launcher"]
    B --> C["Implicit final class trong unnamed package"]
    C --> D["Default no-arg constructor"]
    D --> E["Khởi tạo instance"]
    E --> F["Gọi instance main"]
    F --> G["Thực thi helpers, fields, IO"]
```

**Không hiểu lầm:** “không khai báo `class`” không có nghĩa JVM chạy statements tự do ở cấp file như một số scripting languages. `main` vẫn là **method của class**, và fields vẫn có visibility/instance/static semantics của Java.

### 5.1. Những thứ có thể khai báo ở cấp compact file

```java
int counter = 0;              // instance field
static final int LIMIT = 3;   // static field
String title() {              // instance method
    return "Đếm";
}

void main() {                 // instance main
    while (counter < LIMIT) {
        IO.println(title() + ": " + ++counter);
    }
}
```

Các methods/fields có thể có modifiers hợp lệ như `private`, `static`, `final` và annotations ở các vị trí tương ứng với class members. Bạn cũng có thể khai báo nested classes/records/interfaces để nhóm kiểu phục vụ bài tập; **không thể khai báo một constructor cho implicit class bằng tên tệp**.

**Điều không làm được:** thêm `package com.example;` vào compact compilation unit để biến lớp ngầm thành public type của package. Khi cần package/named module và các hợp đồng truy cập, hãy chuyển sang **ordinary class** (phần 14).

## 6. Quy tắc chọn `main` trong JDK 25+

JEP 512 không chỉ cho phép thiếu `class`; nó còn **mở rộng launch protocol** cho cả explicit classes.

Một candidate `main` hợp lệ có:

- Tên **`main`**, kiểu trả về **`void`**.
- **Không có tham số** hoặc có **một tham số kiểu `String[]`** (cú pháp `String...` cùng loại).
- Quyền truy cập **`public`, `protected` hoặc package-private**; **`private` không phải launchable main**.
- Có thể **static** hoặc **instance**; có thể có `throws` clause.

| Khai báo | Candidate trên JDK 25+? | Cách launcher gọi |
| --- | --- | --- |
| `void main()` | Có | Tạo instance và gọi method |
| `void main(String[] args)` | Có | Tạo instance rồi truyền args |
| `void main(String... args)` | Có | Như `String[]` |
| `static void main()` | Có | Gọi static method |
| `static void main(String[] args)` | Có | Gọi static method với args |
| `public static void main(String[] args)` | Có | Dạng truyền thống |
| `private void main()` | **Không** | Không được chọn làm entry point |
| `int main()` | **Không** | Sai return type |
| `void main(int n)` | **Không** | Sai kiểu tham số |
| `void main(String arg)` | **Không** | Phải là mảng `String[]` hoặc không tham số |

**Thứ tự chọn khi có hai candidate khác chữ ký:** `main(String[])` được ưu tiên **dù danh sách command-line args rỗng**; chỉ khi không có candidate nhận mảng chuỗi mới chọn `main()`. Việc `main` được phép có `throws` không có nghĩa mọi lỗi sẽ được launcher tự xử lý.

### 6.1. Thực hành với thứ tự ưu tiên

Tạo `MainPriority.java`:

```java
void main() {
    IO.println("main() không tham số");
}

void main(String[] args) {
    IO.println("main(String[]) được chọn, số args = " + args.length);
}
```

Chạy:

```bash
java MainPriority.java
java MainPriority.java one two
```

Kết quả kỳ vọng:

```text
main(String[]) được chọn, số args = 0
main(String[]) được chọn, số args = 2
```

Đó là **hai lần chạy riêng**, mỗi lần in một dòng. Launcher không gọi cả hai overload. Đừng dùng `void main(String[] args)` chỉ vì thích có mảng args mà quên kiểm tra `args.length` trước khi truy cập phần tử.

### 6.2. Instance `main` không phải chỉ có trong compact file

Một class khai báo tường minh cũng có thể dùng instance main:

```java
class ExplicitEntry {
    void main() {
        IO.println("Instance main trong ordinary class");
    }
}
```

Dùng:

```bash
java ExplicitEntry.java
```

Dạng này được hỗ trợ từ JDK 25 final, với điều kiện launcher có thể tạo instance phù hợp; hãy có **no-arg constructor truy cập được**, đừng đặt một private-only constructor rồi kỳ vọng instance main luôn khởi động. Mẫu `public static void main(String[] args)` vẫn có giá trị cho các dự án muốn tương thích với runtime cũ hơn.

Nguồn: [JLS 25 — mục 12.1.4, Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html), [JEP 512](https://openjdk.org/jeps/512).

## 7. Thực hành 2 — Đọc command-line arguments có kiểm tra

Tạo `Arguments.java`:

```java
void main(String[] args) {
    if (args.length == 0) {
        IO.println("Cách dùng: java Arguments.java <tên>");
        return;
    }

    String name = args[0].strip();

    if (name.isBlank()) {
        IO.println("Tên không được trống.");
        return;
    }

    IO.println("Xin chào, " + name + "!");

    if (args.length > 1) {
        IO.println("Có thêm " + (args.length - 1) + " tham số.");
    }
}
```

Chạy:

```bash
java Arguments.java
java Arguments.java Linh
java Arguments.java Linh them
```

Kết quả kỳ vọng:

```text
Cách dùng: java Arguments.java <tên>
Xin chào, Linh!
Xin chào, Linh!
Có thêm 1 tham số.
```

Lưu ý ba lần chạy trên tạo **1 + 1 + 2 = 4 dòng**; `<tên>` trong output usage là một placeholder giải thích cách dùng, **không phải tham số shell cần gõ kèm dấu ngoặc**. Để truyền một tên chứa khoảng trắng, cần quote theo shell, ví dụ `java Arguments.java "Nguyen Van A"`.

**Vì sao kiểm tra đầu vào?** Nếu viết `args[0]` khi người chạy không truyền gì, JVM ném `ArrayIndexOutOfBoundsException`. Compact syntax không thay các quy tắc an toàn dữ liệu của Java.

### 7.1. Nâng bài: nhập số nguyên

Ví dụ `Repeat.java`, một compact source khác:

```java
void main(String[] args) {
    if (args.length != 2) {
        IO.println("Cách dùng: java Repeat.java <số-lần> <lời-chào>");
        return;
    }

    final int count;
    try {
        count = Integer.parseInt(args[0]);
    } catch (NumberFormatException ex) {
        IO.println("Số lần phải là số nguyên.");
        return;
    }

    if (count < 1 || count > 20) {
        IO.println("Số lần phải nằm trong đoạn 1..20.");
        return;
    }

    for (int i = 0; i < count; i++) {
        IO.println((i + 1) + ". " + args[1]);
    }
}
```

```bash
java Repeat.java 3 "Chào Java"
java Repeat.java x "Chào Java"
java Repeat.java 30 "Chào Java"
```

Kết quả mong đợi: lần đầu in ba dòng có số thứ tự; lần hai in thông báo số nguyên không hợp lệ; lần ba in giới hạn 1..20. Đây là **xử lý dữ liệu Java thông thường**, không có quy tắc đặc biệt chỉ cho compact program.

## 8. Thực hành 3 — Fields, helper methods và trạng thái instance

Tạo `State.java`:

```java
int counter = 0;              // state của một instance
final int limit = 4;

void increment() {
    counter++;
}

String status() {
    return "Đã đếm: " + counter;
}

void main() {
    while (counter < limit) {
        increment();
        IO.println(status());
    }
}
```

```bash
java State.java
```

Kết quả kỳ vọng:

```text
Đã đếm: 1
Đã đếm: 2
Đã đếm: 3
Đã đếm: 4
```

**Điều cần hiểu:** `counter`/`limit` là instance fields và `increment()`/`status()`/`main()` là instance methods của **cùng lớp ngầm**. Vì vậy bạn có thể gọi `increment()` trực tiếp trong `main()` mà không biến mọi helper thành `static`.

### 8.1. So với `static`

Bạn có thể tạo helper `static` ở compact class:

```java
static int square(int value) {
    return Math.multiplyExact(value, value);
}

void main() {
    IO.println(square(7)); // 49
}
```

`static` phù hợp khi logic không phụ thuộc state của instance; nó **không phải yêu cầu** của method `main` trên JDK 25+. `Math.multiplyExact` dùng để minh họa API chuẩn có khả năng phát hiện overflow; code với 7 cho kết quả 49, còn số lớn có thể ném `ArithmeticException`.

### 8.2. Tránh lạm dụng state toàn cục cho công cụ lớn

Compact source file vẫn có fields mutable và side effects. Nếu chương trình phát triển thành xử lý nhiều request/threads, hãy cân nhắc explicit class, immutable data, injected dependencies và testable services. Sự ngắn gọn của cú pháp không tự bảo đảm thread safety hoặc thiết kế tốt.

## 9. Thực hành 4 — `java.lang.IO`: xuất, nhập và EOF

Trên JDK 25+, `java.lang.IO` có các static methods:

| API chuẩn | Ý nghĩa | Điểm cần nhớ |
| --- | --- | --- |
| `IO.println(Object)` | In đối tượng và kết thúc dòng | Dùng `IO.` hoặc explicit static import |
| `IO.println()` | In một dòng trống | Không cần `System.out.println()` |
| `IO.print(Object)` | In không tự thêm ký tự xuống dòng | Hữu ích cho prompt |
| `IO.readln()` | Đọc một dòng từ `System.in` | Trả về **`null`** khi EOF |
| `IO.readln(String prompt)` | In prompt rồi đọc một dòng | Không tự ném `NumberFormatException` khi parse số |

**Chính xác theo Java 25 Javadoc:** các hàm đọc dùng charset của `stdin.encoding` nếu khả dụng, nếu không thì dùng UTF-8; sau lần đầu gọi `readln`, **không trộn với các thao tác khác trực tiếp đọc `System.in`**, bởi `IO` có thể buffer thêm bytes và tương tác trộn có hành vi không được định nghĩa rõ.

### 9.1. Chương trình chào hỏi

Tạo `Greeting.java`:

```java
void main() {
    String name = IO.readln("Bạn tên gì? ");

    if (name == null) {
        IO.println("Không có dữ liệu: đã gặp cuối luồng (EOF).");
        return;
    }

    name = name.strip();

    if (name.isEmpty()) {
        IO.println("Bạn chưa nhập tên.");
        return;
    }

    IO.println("Chào, " + name + "!");
}
```

Chạy:

```bash
java Greeting.java
```

Nếu gõ `Linh` rồi Enter, kỳ vọng:

```text
Bạn tên gì? Linh
Chào, Linh!
```

**Prompt và input được terminal hiển thị**, không phải cả dòng `Bạn tên gì? Linh` do chương trình tự in. Trong CI hoặc khi stdin không kết nối console, `readln` có thể nhận EOF và trả về `null`; ví dụ đã xử lý đúng thay vì gọi `strip()` trên null.

### 9.2. Thực hành toán học có bắt lỗi

Tạo `SquareInput.java`:

```java
void main() {
    String raw = IO.readln("Nhập số nguyên: ");

    if (raw == null || raw.isBlank()) {
        IO.println("Chưa có số hợp lệ.");
        return;
    }

    try {
        int input = Integer.parseInt(raw.strip());
        int result = Math.multiplyExact(input, input);
        IO.println("Bình phương: " + result);
    } catch (NumberFormatException ex) {
        IO.println("Chuỗi nhập không phải số nguyên int.");
    } catch (ArithmeticException ex) {
        IO.println("Kết quả vượt phạm vi của int.");
    }
}
```

Trên JDK 25+, không cần import `Math` hay `Integer` vì `java.lang` được tự import trong mọi source file. `IO.readln` **không tự chuyển chuỗi thành số**; bạn cần `parseInt` và xử lý nhập sai/overflow.

### 9.3. Không lẫn với `Console.readLine` hoặc `Scanner`

- `IO.readln` đơn giản, phù hợp ví dụ nhập từng dòng.
- `Scanner` có parsing tokens, locale và buffering riêng; chọn nếu bài toán cần tokenization phức tạp.
- `System.console()` có thể trả `null` khi chạy qua IDE/CI/pipes; `IO` dựa trên standard streams, phù hợp tình huống đơn giản hơn.
- Không kết hợp **`IO.readln` và `Scanner(System.in)`** trên cùng luồng khi chưa có thiết kế buffering rõ ràng.
- Không dùng console input làm phương án mặc định lấy mật khẩu sản xuất; ưu tiên secret manager/cơ chế nhập secrets được kiểm soát và không log input.

Nguồn: [Oracle JDK 25 `java.lang.IO` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html), [Oracle JDK 27 Compact Source Files Guide](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html).

## 10. Thực hành 5 — Tự import các kiểu của `java.base`

Đối với **compact source file**, compiler tự import on demand **các top-level public types trong những packages được `java.base` export**, như thể có một declaration `import module java.base;` ở đầu file. Đây là một khả năng đã chuẩn hóa qua JEP 512 kết hợp JEP 511 trong JDK 25.

Vì `java.base` chứa `java.util` và `java.util.stream`, bạn có thể dùng các tên `List`, `Map`, `TreeMap`, `Stream`, `Collectors`, `Function`, `Path` và `Files` **mà không viết import thủ công**.

### 10.1. Thống kê danh sách bằng Stream

Tạo `CollectionsDemo.java`:

```java
void main() {
    List<String> names = List.of("An", "Bình", "An", "Linh", "Bình", "An");

    Map<String, Long> counts = names.stream()
            .collect(Collectors.groupingBy(
                    name -> name,
                    TreeMap::new,
                    Collectors.counting()));

    counts.forEach((name, count) ->
            IO.println(name + " xuất hiện " + count + " lần"));
}
```

```bash
java CollectionsDemo.java
```

Kết quả kỳ vọng (theo thứ tự key từ `TreeMap`):

```text
An xuất hiện 3 lần
Bình xuất hiện 2 lần
Linh xuất hiện 1 lần
```

Đoạn này **không có `import java.util.*;` hoặc `import java.util.stream.*;`**, nhưng vẫn dùng được `List`, `Map`, `Collectors` và `TreeMap` trong compact file. `TreeMap` được chọn để output có thứ tự theo key rõ ràng, tránh suy rằng `HashMap` luôn duyệt theo thứ tự cố định.

**Thử nghiệm so sánh:**

1. Chạy `java CollectionsDemo.java` trên JDK 25+.
2. Bao toàn bộ methods trong `class CollectionsDemo { ... }`, **không thêm imports**, rồi thử biên dịch. `List`/`Map`/`Collectors` có thể không được tìm vì ordinary class **không tự import toàn bộ `java.base`**.
3. Thêm vào đầu ordinary source `import module java.base;` (JDK 25+) **hoặc** các import riêng như `import java.util.List;`, `import java.util.Map;`, `import java.util.TreeMap;`, `import java.util.stream.Collectors;`.
4. Chạy lại và giải thích: automatic module import là **tính chất của compact compilation unit**, không phải mọi ordinary Java source file.

### 10.2. `import module` có còn hữu ích trong compact source không?

`import module java.base;` trong compact source là **thừa** vì đã có automatic import tương đương. Nhưng khi cần thư viện trong module khác, chẳng hạn `java.sql`, có thể dùng `import module java.sql;` theo JEP 511 (hoặc import từng type); dự án dùng module path phải bảo đảm module/dependencies được resolve.

**Cảnh giác tên trùng:** module imports có thể đưa vào scope nhiều types có cùng simple name (ví dụ `java.awt.List` và `java.util.List`). Khi compiler báo **ambiguous reference**, dùng **fully qualified type** hoặc import tường minh hơn. **Không** xem automatic import là thay thế cho việc hiểu package/module và dependency management.

**Không tự có thư viện ngoài JDK.** `com.fasterxml.jackson.databind.ObjectMapper`, JDBC drivers bên thứ ba, framework annotations… cần dependency và classpath/module path riêng; compact syntax không tải JAR từ Internet.

Nguồn: [Oracle JDK 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html), [JEP 511](https://openjdk.org/jeps/511).

## 11. Thực hành 6 — Ghi và đọc một file tạm bằng `Path`/`Files`

Ví dụ này cho thấy công cụ nhỏ dùng **file I/O thật**, không cần tạo ordinary class. Tạo `TempFileDemo.java`:

```java
void main() throws java.io.IOException {
    Path temp = Files.createTempFile("compact-java-", ".txt");

    try {
        Files.writeString(temp, "Java 25: compact source file\n");
        String content = Files.readString(temp);

        IO.println("Nội dung: " + content.strip());
        IO.println("Tên file: " + temp.getFileName());
    } finally {
        Files.deleteIfExists(temp);
    }
}
```

Chạy:

```bash
java TempFileDemo.java
```

Một output hợp lệ (tên file chứa phần ngẫu nhiên do OS tạo):

```text
Nội dung: Java 25: compact source file
Tên file: compact-java-1234567890123456789.txt
```

**Giải thích:**

- `Path` thuộc `java.nio.file` và `Files` cũng thuộc `java.nio.file`; chúng tự được import vì `java.base`.
- `throws java.io.IOException` hợp lệ trên instance `main()`. Cũng có thể ghi `throws IOException` vì compact file auto-import `java.base`.
- `Files.createTempFile` dùng thư mục tạm theo hệ điều hành/runtime; không tự chọn thư mục production hoặc ghi đè một file có giá trị.
- `finally` cố gắng xóa file sau khi đọc, ngay cả khi `readString` có lỗi; nếu xóa thất bại, exception có thể truyền ra ngoài.
- `Files.writeString`/`readString` mặc định dùng UTF-8; khi xử lý văn bản có encoding cụ thể, nên chỉ rõ charset.
- Đường dẫn và số ở tên file là ví dụ; kết quả từng lần chạy có thể khác nhau. **Không kiểm tra output bằng cách so nguyên tên file**.

### 11.1. Đổi yêu cầu: đọc file do người dùng cung cấp

Nếu muốn chuyển sang nhận `Path` từ command-line args, phải xét:

- File path có tồn tại không, ứng dụng có quyền đọc không?
- Kích thước file có thể quá lớn không? `Files.readString` tải toàn bộ vào bộ nhớ.
- Đường dẫn có thể chỉ vào file bí mật/symlink ngoài phạm vi cho phép không?
- Với dữ liệu từ người dùng không tin cậy, cần giới hạn `allowed root` và chống path traversal, không chỉ `Path.normalize()`.

**Compact syntax không cấp thêm quyền bảo mật**; process vẫn có quyền filesystem/network của user OS đang chạy JVM.

## 12. Hai cách chạy: `java File.java` và `javac` + `java`

| Cách | Lệnh | Đặc điểm |
| --- | --- | --- |
| **Source-file mode** | `java Hello.java` | Launcher biên dịch source vào memory rồi chạy, tiện cho bài học/script |
| **Compile tường minh** | `javac Hello.java`, sau đó `java Hello` | Sinh `Hello.class` trên filesystem trong cách triển khai JDK thông dụng |
| **Build với target version** | `javac --release 25 -d out Hello.java`, rồi `java -cp out Hello` | Có thể đóng gói/kiểm soát bytecode/output; vẫn test trên JVM 25+ |
| **Explicit ordinary class** | `javac -d out src/com/example/App.java` rồi `java -cp out com.example.App` | Hợp lý cho ứng dụng có packages, tests, dependencies và tool build |

### 12.1. Thực hành compile tường minh

Với `Hello.java` của phần 4:

```bash
# Đứng tại thư mục chứa Hello.java, JDK phải là 25+:
mkdir -p out
javac --release 25 -d out Hello.java

# Chạy class mà javac của JDK này đã sinh:
java -cp out Hello
```

Kết quả kỳ vọng vẫn là:

```text
Xin chào từ Java 25+!
```

Trên JDK 25, compiler thông dụng lấy tên file `Hello.java` để đặt tên lớp ngầm thành `Hello` ở class-file output. **Nhưng chương trình Java không nên dựa vào tên ấy như một public, discoverable API type**: lớp ngầm vẫn không được phép tham chiếu trực tiếp trong Java source. Vì vậy `java Hello.java` là cách dễ hiểu hơn cho thực hành compact file, còn `java Hello` là một thao tác launcher với output đã compile.

Có thể quan sát classfile:

```bash
javap -private -classpath out Hello
javap -verbose -classpath out Hello
```

`javap` cho biết các methods/fields/major version; nó **không làm lớp ngầm trở thành một class mà Java source bên ngoài có thể import/call theo contract**. Với `--release 25`, classfile major thông thường là **69**; trên JDK 26/27, `javac --release 25` vẫn tạo output nhắm Java 25 nếu code/API tương thích.

### 12.2. Những điểm đáng biết của source-file mode

Theo man page `java` JDK 25:

- Một đường dẫn `*.java` sau JVM options kích hoạt **source-file mode**; `java Hello.java` không bắt buộc trước đó có `Hello.class`.
- Launcher compile source vào **memory** rồi chạy; không mặc định ghi `Hello.class` ở thư mục hiện tại như `javac Hello.java`.
- Các command-line arguments đứng **sau tên file source** được truyền cho `main(String[] args)` khi có candidate phù hợp.
- `--source N` có thể chỉ rõ source/API release khi launcher hỗ trợ; ví dụ muốn mô tả rõ JDK 25 có thể dùng `java --source 25 Hello.java`, **không cần preview**.
- Launcher có thể xử lý **multi-file source programs** (JEP 458, Java 22+), biên dịch các source phụ thuộc dưới source-root thích hợp; compact file không ép mọi helper phải nằm trong một file, nhưng **public API từ implicit class vẫn có giới hạn**.
- Source-file mode **không chạy annotation processing** (tương đương `-proc:none`). Với processor-generated code hoặc pipeline phức tạp, ưu tiên `javac`/Maven/Gradle có cấu hình processor rõ.
- Source-file launcher vẫn cho `--class-path`, `--module-path` và các JVM/launcher options cần thiết **trước tên file source**, nhưng không tự tải third-party dependencies.

Cần tránh lẫn:

```bash
java Hello.java       # Biên dịch source và chạy
java Hello            # Chạy class có sẵn trên classpath (nếu đã javac)
javac Hello.java      # Chỉ biên dịch, không chạy main
```

Một số IDE có nút **Run File** nhưng dùng cấu hình khác terminal; khi gặp lỗi chỉ trên IDE, hãy so toolchain và command line thực tế.

### 12.3. Cách kiểm tra kết quả theo chính sách CI

Đối với một chương trình có output xác định như `Hello.java`, CI có thể chạy cả hai đường:

```bash
java Hello.java

mkdir -p out
javac --release 25 -d out Hello.java
java -cp out Hello
```

**Quan trọng:** trong một dự án thực, so output hoặc exit code bằng một script test được review, nhưng đừng chỉ kiểm tra có thể compile. Nếu bài có console input, dùng test harness cung cấp stdin, kiểm tra EOF/blank line và không đưa secrets vào log. **Những lệnh trong bài là hướng dẫn cho người học, không phải bằng chứng rằng chúng đã được chạy trong nhiệm vụ soạn Markdown.**

Nguồn: [JDK 25 — `java` Source-File Mode](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html), [JDK 27 `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html), [JEP 458 — Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458).

## 13. Di trú từ Java 23 preview sang Java 25 final

Đây là trọng tâm của `SPECIAL_NOTE`: **chỉ giữ kiến thức còn áp dụng**, xem Java 23 preview như lịch sử, không dạy cờ/tên API tạm như con đường production hiện hành.

| Vấn đề | Hướng dẫn cũ quanh Java 23 (preview) | Cách đúng trên Java 25+ |
| --- | --- | --- |
| Trạng thái tính năng | **JEP 477 Third Preview**, cần flags preview | **JEP 512 Final**, **không** cần `--enable-preview` |
| Tên tính năng | Implicitly Declared Classes and Instance Main Methods | **Compact Source Files and Instance Main Methods** |
| Cú pháp `void main()` | Thử nghiệm qua preview | **Đã chuẩn**, dùng bình thường |
| Console helper type | `java.io.IO` trong giai đoạn preview | **`java.lang.IO`** trong JDK 25+ |
| In văn bản ngắn | `println("...")` có thể chạy nhờ auto static imports preview | Dùng **`IO.println("...")`** hoặc explicit `import static java.lang.IO.println;` |
| IO implementation | Dựa trên `Console` giai đoạn preview | Dùng `System.out` và `System.in`, có hỗ trợ stdin pipes |
| Java base types | Tự import nhiều types từ `java.base` trong compact source | Tiếp tục áp dụng ổn định trên Java 25+ |
| Module import | JEP 476 preview Java 23 | **JEP 511 Final** Java 25+ |
| Build/runtime | Gắn chặt preview binary và release | Biên dịch với `javac --release 25` (hoặc mới hơn), test theo minimum runtime |
| Bảo trì dài hạn | API/behavior còn có thể thay giữa preview versions | Được chuẩn hóa; vẫn cần cập nhật JDK patches và review dependencies |

### 13.1. Ví dụ chuyển đổi trực tiếp

Mẫu đã xuất hiện trong một số tài liệu preview Java 23:

```java
// MINH HỌA LỊCH SỬ — KHÔNG dùng làm mẫu JDK 25+
void main() {
    println("Hello");
}
```

Mẫu **hiện hành**:

```java
// Hello.java — JDK 25+ FINAL
void main() {
    IO.println("Hello");
}
```

Hoặc ghi Java SE API cổ điển nhưng luôn hợp lệ:

```java
void main() {
    System.out.println("Hello");
}
```

**Không cố “sửa” Java 23 preview bằng `--enable-preview` trên JDK 25**: preview syntax/library có thể khác đã chuẩn hóa, và classfiles có preview marker của một release không trở thành portable binary cho release khác. **Cập nhật source sang final syntax rồi build lại** là hướng phù hợp.

### 13.2. Trường hợp JDK target nhỏ hơn 25

Nếu một ứng dụng/library bắt buộc chạy trên **Java 21** hoặc **Java 23**, không được dùng `void main()` final JDK 25 trong production code của release đó rồi kỳ vọng `--release 21`/`--release 23` tự biến cú pháp mới thành cũ.

Giải pháp: giữ **ordinary class** và `public static void main(String[] args)` nếu cần khả năng tương thích rộng, tách lớp demo Java 25+ khỏi module build cũ, hoặc nâng minimum Java runtime sau khi có migration plan. Java 23 non-LTS không nên là đích vận hành lâu dài khi có các LTS còn nhận security fixes.

**Cốt lõi:** chọn **source/target API contract** theo runtime nhỏ nhất còn hỗ trợ, không theo compiler mới nhất vô điều kiện.

## 14. Từ compact script lên ordinary class/package khi ứng dụng lớn

Compact source file **không phải thiết kế cuối cùng cho mọi hệ thống**. Nó là bước khởi đầu để học variables/loops/methods, hoặc tiện viết script nhỏ. Khi cần public types, packages, testability và dependency injection, chuyển sang **ordinary class**.

### 14.1. Giai đoạn 1 — Compact source

`App.java`:

```java
List<String> users = List.of("An", "Bình", "Linh");

void main() {
    users.forEach(IO::println);
}
```

```bash
java App.java
```

### 14.2. Giai đoạn 2 — Tạo class explicit, giữ instance main

`App.java` (thay nội dung ở ví dụ 14.1, không dùng cả hai cùng lúc):

```java
import java.util.List;

public final class App {
    private final List<String> users = List.of("An", "Bình", "Linh");

    public App() {}  // constructor không tham số dùng được bởi launcher

    public void main() {
        users.forEach(IO::println);
    }
}
```

```bash
java App.java
```

**Sự khác biệt:**

- `List` không còn được auto import từ toàn bộ `java.base`; cần `import java.util.List;` hoặc `import module java.base;` trên JDK 25+.
- `IO` vẫn nhận diện được vì thuộc `java.lang`, nên ordinary class cũng dùng `IO::println` được.
- `App` bây giờ là một Java type **có tên thật trong source**, có thể được class/module khác nhắc tới theo accessibility rules.
- `public void main()` vẫn hợp lệ trên JDK 25+, nhưng có explicit no-arg constructor để người đọc không lo launcher không tạo instance được.

**Đừng biến chuyển đổi trên thành “Java 25 bắt buộc static main”**. JEP 512 cho phép instance main ở ordinary class; chuyển sang static entry point khi kiến trúc/yêu cầu tương thích cần.

### 14.3. Giai đoạn 3 — Package và entry point phù hợp ứng dụng

`src/com/example/app/App.java`:

```java
package com.example.app;

import java.util.List;

public final class App {
    private App() {}  // static main không cần tạo instance

    public static void main(String[] args) {
        List<String> users = List.of("An", "Bình", "Linh");
        users.forEach(System.out::println);
    }
}
```

Biên dịch/chạy:

```bash
mkdir -p out
javac --release 25 -d out src/com/example/app/App.java
java -cp out com.example.app.App
```

Đây là một **ordinary class ở named package**. Bước tiếp theo có thể là module `module-info.java`, Maven/Gradle, tests, library packaging, command-line argument parsers và production observability. Việc dùng `public static void main(String[] args)` ở đây là **lựa chọn thiết kế/compatibility**, không phải một dấu hiệu instance main bị lỗi thời.

### 14.4. Mốc chuyển đổi đề xuất

| Khi nào | Compact source có còn phù hợp? | Hướng phát triển |
| --- | --- | --- |
| Hello World/bài học một file | Rất phù hợp | Giữ `void main()` |
| Lệnh kiểm tra dữ liệu ngắn, internal script nhỏ | Có thể | Giữ source file có kiểm soát và tests |
| Code cần được module khác import như public API | **Không phù hợp** | Tạo named class/package |
| Có nhiều classes, dependency graph và build profiles | Cân nhắc | Maven/Gradle, packages, modules |
| Nhiều developers, versioning, release pipeline | Thường không là trọng tâm | Ordinary classes và kiến trúc rõ |
| Cần hỗ trợ Java 21 runtime | **Không dùng cú pháp final 25** | Entry point compatible, compile/test Java 21 |
| Chạy user-supplied source không tin cậy | **Không coi compact syntax là sandbox** | Process isolation, giới hạn quyền OS/network |

## 15. Kiểm thử, lỗi biên dịch và cách đọc diagnostics

Compact file vẫn là Java source nên bạn kiểm tra bằng compiler/launcher như bình thường. Với mỗi bài thực hành, nên có **ít nhất một case thành công và một case lỗi đầu vào**.

### 15.1. Ma trận kiểm thử gợi ý

| File | Positive case | Negative case | Điều cần kiểm tra |
| --- | --- | --- | --- |
| `Hello.java` | `java Hello.java` | Chạy với JDK 21 không có final syntax | Bản JDK và exit status |
| `Arguments.java` | `java Arguments.java Linh` | Không có args, tên rỗng | Không có uncaught exception |
| `Repeat.java` | `java Repeat.java 3 Chao` | `x`, `-1`, `999` | Parse và bounds checks |
| `MainPriority.java` | Có và không args | — | Luôn chọn `main(String[])` |
| `State.java` | Đếm 1..4 | Đổi `limit=0` | Vòng lặp, state |
| `Greeting.java` | stdin có dòng tên | EOF hoặc dòng trống | `null` handling |
| `SquareInput.java` | Nhập 7, nhận 49 | Nhập x hoặc 50000 | `NumberFormatException`/overflow |
| `CollectionsDemo.java` | Count 3, 2, 1 | Danh sách rỗng | Map count và thứ tự `TreeMap` |
| `TempFileDemo.java` | Đọc đúng UTF-8 | Không có quyền ghi temp | `IOException` và cleanup |
| `App.java` (ordinary) | Output danh sách | Xóa import `List` | Nhận diện auto-import chỉ compact |

**Không chạy các case âm tính bằng cách sửa một production file và commit lỗi.** Tạo test fixture/branch học tập, so kết quả rồi khôi phục source.

### 15.2. Chẩn đoán theo message, không “thử bật preview” máy móc

| Triệu chứng | Nguyên nhân có thể | Cách xử lý đúng |
| --- | --- | --- |
| Lệnh `java Hello.java` báo syntax error ở `void main()` | `java`/`javac` trước Java 25, dùng syntax final trên JDK cũ | Chọn JDK 25+; kiểm tra `java -version` và `javac -version` |
| `cannot find symbol: IO` | Toolchain chưa có `java.lang.IO` final | Sử dụng JDK 25+, hoặc dùng `System.out.println` trong source phù hợp |
| `cannot find symbol: println` | Gọi `println(...)` trần từ tutorial preview cũ | Đổi thành `IO.println(...)` hoặc explicit static import |
| `cannot find symbol: List` | Đã bọc thành ordinary class và quên import | Thêm `import java.util.List;` hoặc `import module java.base;` |
| `main method not found` | Chưa khai báo launchable main, `private`/return type/args sai | Kiểm tra bảng candidate `main` |
| `ArrayIndexOutOfBoundsException` | Đọc `args[0]` khi không có args | Kiểm tra `args.length` |
| `NullPointerException` sau `IO.readln` | Gặp EOF, nhận `null` | Kiểm tra null trước `strip`/`parseInt` |
| `NumberFormatException` | Chuỗi không chuyển được thành số | `try/catch` và thông báo hợp lý |
| `ArithmeticException` | Overflow từ `Math.multiplyExact`/`addExact` | Kiểm tra range hoặc chọn `long`/`BigInteger` tùy bài |
| `FileNotFound`/`AccessDeniedException` | Sai đường dẫn/quyền truy cập | Kiểm tra cwd, OS permissions và input |
| `ClassNotFoundException` khi `java Hello` | Chưa compile thành classfile hoặc classpath sai | Chạy `java Hello.java` hoặc `javac -d out` + `-cp out` |
| `UnsupportedClassVersionError` | Classfile mới chạy trên JVM cũ | Kiểm tra target `--release` và min runtime |
| `cannot declare constructor` trong compact source | Thử viết `Hello()` như ordinary class | Không có explicit ctor cho implicit class; chuyển ordinary class |
| `package declaration` không phù hợp | Đã dùng compact compilation unit nhưng muốn named package | Chuyển thành named class/ordinary compilation unit |
| Link tới implicit class không thể import | Implicit class không có source-visible name | Trích logic vào ordinary public class/interface |
| IO prompt mất dữ liệu | Trộn `IO.readln` với `Scanner(System.in)`/đọc `System.in` trực tiếp | Dùng một cơ chế nhập thống nhất |
| Chạy qua IDE khác terminal | IDE dùng JDK khác hoặc build flags khác | So toolchain, main target và launch command |
| `--enable-preview` vẫn được dùng từ mẫu Java 23 | Dùng hướng dẫn Third Preview sau khi đã chuẩn hóa | Bỏ preview flags, sửa IO API và build JDK 25+ |

### 15.3. Kiểm tra classfile/bytecode có giúp không?

Có thể dùng `javap -p` sau khi compile tường minh để thấy `void main()` đã nằm trong một JVM class file. **Nhưng classfile format là artifact triển khai**, không là bằng chứng implicit class có public name mà Java source khác import được.

JDK 25 classfile major **69**, JDK 26 major **70**, JDK 27 major **71**; **chọn `--release` đúng** để khống chế classfile và Java SE API target. Không đưa bytecode Java 27 vào một project runtime Java 25 mà kỳ vọng JVM 25 nạp được.

## 16. Những hiểu lầm cần loại bỏ

| Hiểu lầm | Giải thích |
| --- | --- |
| “Compact source file là ngôn ngữ scripting mới, không có class.” | **Sai:** compiler vẫn tạo class ngầm, instance main là method của class ấy |
| “`void main()` chỉ chạy khi bật `--enable-preview`.” | **Sai trên JDK 25+:** JEP 512 đã final |
| “Java 23 đã có `java.lang.IO` và syntax y hệt JDK 25.” | **Sai:** có thay đổi API/implicit static import qua các preview |
| “`IO.println` chỉ dùng trong compact source file.” | **Sai:** `java.lang.IO` là public API, ordinary classes cũng có thể dùng |
| “`IO.println` là built-in keyword.” | **Sai:** `IO` là class, `println` là static method |
| “Không cần import nên mọi third-party JAR đều có.” | **Sai:** automatic import chỉ bao phủ exported types trong `java.base` |
| “Không có `static` tức là không có object.” | **Sai:** launcher tạo implicit-class instance để gọi instance main |
| “Tên `Hello.java` là public class name có thể `new Hello()` trong source.” | **Sai:** implicit class không tham chiếu bằng tên trong Java source |
| “Có hai `main` thì launcher chạy lần lượt cả hai.” | **Sai:** chọn một candidate, ưu tiên `main(String[])` |
| “`java Foo.java` phải tạo `Foo.class` trên disk.” | **Sai:** source-file mode compile vào memory trong thiết kế launcher hiện hành |
| “`javac Foo.java` cũng tự chạy chương trình.” | **Sai:** `javac` chỉ compile, không launch |
| “Compact source giải quyết security khi chạy source của user.” | **Sai:** mã có quyền của process JVM; cần OS/process isolation |
| “JDK 25+ bắt buộc chuyển mọi class về `void main()`.” | **Sai:** entry point `public static void main(String[])` vẫn hỗ trợ và hữu ích |
| “Bài tập một file có thể lớn lên vô hạn mà không phải đổi thiết kế.” | **Sai:** khi cần library/module/API, nên chuyển ordinary class, dependency/test structure |

## 17. Bài tập tổng hợp — Mini công cụ chấm điểm nhiệm vụ

Mục tiêu: tạo một tiện ích **không khai báo class**, có **member record**, **instance main có tham số**, **`List`/`ArrayList` được import tự động**, logic kiểm tra đầu vào và tổng điểm.

Tạo `Tasks.java`:

```java
record Task(String name, int points) {}

void main(String[] args) {
    if (args.length == 0) {
        IO.println("Cách dùng: java Tasks.java docs:3 tests:5");
        return;
    }

    List<Task> tasks = new ArrayList<>();

    for (String token : args) {
        String[] pair = token.split(":", 2);

        if (pair.length != 2 || pair[0].isBlank()) {
            IO.println("Sai định dạng: " + token);
            return;
        }

        try {
            int points = Integer.parseInt(pair[1]);
            if (points < 0 || points > 1000) {
                IO.println("Điểm phải trong đoạn 0..1000.");
                return;
            }

            tasks.add(new Task(pair[0].strip(), points));
        } catch (NumberFormatException ex) {
            IO.println("Điểm không phải số nguyên: " + pair[1]);
            return;
        }
    }

    int total = 0;
    for (Task task : tasks) {
        total = Math.addExact(total, task.points());
    }

    IO.println("Số nhiệm vụ: " + tasks.size());
    IO.println("Tổng điểm: " + total);

    for (Task task : tasks) {
        IO.println("- " + task.name() + ": " + task.points());
    }
}
```

Chạy:

```bash
java Tasks.java docs:3 tests:5
```

Kết quả kỳ vọng:

```text
Số nhiệm vụ: 2
Tổng điểm: 8
- docs: 3
- tests: 5
```

**Điều cần tự giải thích:**

- `record Task(...)` là **member type declaration** của implicit class, không phải một top-level public class ở package `com.example`.
- `List` và `ArrayList` nằm trong `java.base`, vì thế không cần import khi đang ở compact source file.
- `void main(String[] args)` là method instance với candidate signature hợp lệ.
- `split(":", 2)` chỉ chia ở dấu `:` đầu; tên chứa `:` ở phần hai lúc đó sẽ làm `Integer.parseInt` thất bại, một quy tắc đầu vào có thể được ghi vào README.
- `Math.addExact` làm phép cộng có kiểm tra overflow; số lượng arguments thực tế của shell có giới hạn, nhưng sản phẩm nghiêm túc vẫn cần error handling/cost bounds.
- Code dừng ở lỗi đầu tiên; một ứng dụng muốn xử lý hàng nghìn dòng cần cơ chế báo lỗi có location, skip/retry và test phù hợp.

### 17.1. Yêu cầu mở rộng theo cấp độ

1. **Cấp 1:** thêm `java Tasks.java docs:3 bad:test`; xác minh output báo lỗi parse, không in tổng điểm sai.
2. **Cấp 2:** thêm `java Tasks.java "x:0" "y:1000"`; xác minh hai biên hợp lệ.
3. **Cấp 3:** xuất danh sách theo thứ tự điểm giảm dần bằng `tasks.stream().sorted(Comparator.comparingInt(Task::points).reversed()).toList()`; mọi type dùng trong biểu thức nằm trong `java.base`.
4. **Cấp 4:** đổi source thành `public final class Tasks`, thêm imports `java.util.List`/`java.util.ArrayList`, giữ instance main; kiểm thử đường `java Tasks.java`.
5. **Cấp 5:** tách `Task` thành reusable public record trong một package, thêm `public static void main(String[])` ở class entry point, tạo Maven/Gradle project và unit tests.

**Không dùng `Java 23 --enable-preview`** để hoàn thành bài tổng hợp. Khi cần chạy trên JDK cũ hơn 25, **chuyển về source code tương thích**, không ép JVM cũ chấp nhận classfile/preview của JDK mới.

## 18. Checklist hoàn thành bài thực hành

- [ ] `java -version`/`javac -version` cho thấy **JDK 25+**.
- [ ] `Hello.java` chỉ có `void main()` và chạy bằng `java Hello.java` **không preview flags**.
- [ ] Hiểu compiler tạo **implicit final class** ở unnamed package/module, không phải source trực tiếp được JVM interpret như script.
- [ ] Không gọi implicit class bằng `new Hello()` từ Java source.
- [ ] `MainPriority.java` luôn chọn `main(String[])` khi cả hai overload launchable cùng tồn tại.
- [ ] `Arguments.java` xử lý args trống và nội dung thiếu, không ném `ArrayIndexOutOfBoundsException`.
- [ ] `State.java` dùng instance fields/helpers và không cần biến mọi method thành static.
- [ ] `IO.println` được gọi **qua `IO.`**, không sao chép `println` trần từ Java 23 preview.
- [ ] `IO.readln` xử lý `null`/EOF, nhập trắng và invalid numeric input; không trộn cơ chế buffer `System.in`.
- [ ] `CollectionsDemo.java` dùng `List`/`Map`/`Collectors` không khai báo imports.
- [ ] `TempFileDemo.java` dùng `Path`/`Files`, có `finally` cleanup và `IOException` handling.
- [ ] Phân biệt source-file mode `java File.java` với compile `javac` + classpath launch `java File`.
- [ ] Nếu dùng `javac --release 25`, chỉ hứa chạy trên runtime JDK 25+, không JDK 23.
- [ ] Biết `JEP 477` là preview Java 23, `JEP 495` preview Java 24, **`JEP 512` là final Java 25**.
- [ ] Chuyển `java.io.IO` preview thành `java.lang.IO` final và bỏ implicit static import assumptions.
- [ ] Khi chuyển ordinary class, thêm imports `java.util.*` thích hợp hoặc `import module java.base;` nếu dùng JDK 25+.
- [ ] Không coi compact file là public API, production architecture hoặc security sandbox tự động.
- [ ] Hoàn thành `Tasks.java` với hai case thành công và tối thiểu hai case lỗi.
- [ ] Đối chiếu hành vi theo **JDK build thực tế** và tài liệu Oracle/JLS; không chỉ tin output do IDE tô sáng.

## 19. Câu hỏi ôn tập

**1. Java 23 đã có compact source file final chưa?** Chưa. Java 23 có **JEP 477 Third Preview**; final từ **JDK 25 — JEP 512**.

**2. Có cần `--enable-preview` để chạy `void main()` trong `Hello.java` trên JDK 25/27 không?** Không. Đây là cú pháp chuẩn.

**3. Không viết class thì JVM có thực thi method ở “ngoài class” không?** Không. Compiler tạo một implicitly declared class chứa methods/fields; launcher chọn `main` của class đó.

**4. `void main()` là static hay instance method?** **Instance method**, do không có từ khóa `static`.

**5. Có cả `void main()` và `void main(String[] args)`, launcher chọn cái nào?** `main(String[])`, kể cả khi không truyền args.

**6. `private void main()` có launchable không?** Không; candidate cần `public`, `protected` hoặc package access.

**7. Tại sao trong compact file dùng `List.of(...)` mà không import?** Compiler auto-import public top-level types từ các packages `java.base` export, tương tự `import module java.base;`.

**8. `IO.println` khác với `println` của Java 23 preview thế nào?** JDK 25 final đặt `IO` trong `java.lang` và **không auto static import methods**, nên gọi qua `IO.` hoặc import static tường minh.

**9. `IO.readln` trả gì khi input EOF?** `null`. Phải kiểm tra trước `strip()`/parse.

**10. Có nên đọc `System.in` bằng `Scanner` sau `IO.readln` không?** Không nên trộn; `IO.readln` có buffering và tài liệu cảnh báo hành vi khi đọc cùng standard input theo cách khác.

**11. `java Hello.java` và `javac Hello.java` khác nhau ra sao?** Lệnh đầu source-file compile + launch; lệnh sau chỉ compile ra classfile.

**12. Có thể viết `package com.example;` trong compact file để export public implicit class không?** Không; chuyển sang ordinary class trong named package/module.

**13. `javac --release 25` có làm bytecode chạy trên JVM 21 không?** Không. Nó nhắm classfile/API Java 25, JVM cũ không hỗ trợ.

**14. Khi nào nên chuyển từ compact file sang ordinary class?** Khi cần reusable API, named package/module, nhiều classes/libraries, tests/build profiles và contracts rõ ràng.

**15. Vì sao không dùng compact syntax để sandbox code người dùng upload?** Vì code chạy bằng quyền OS/JVM của process; cần process isolation và policy thực sự.

## 20. Nguồn tài liệu chính thức còn áp dụng

1. [JEP 512 — Compact Source Files and Instance Main Methods (Final, JDK 25)](https://openjdk.org/jeps/512): mục tiêu, implicit class, main launch và chuyển từ preview.
2. [Oracle JDK 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): toàn bộ cú pháp và ví dụ chuẩn Java 25.
3. [Oracle JDK 27 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html): chứng cứ tính năng vẫn hoạt động trên JDK hiện hành.
4. [Oracle JDK 27 — Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): Java 23 JEP 477, Java 24 JEP 495, Java 25 JEP 512 final.
5. [JEP 477 — Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477): mốc Java 23, chỉ dùng để so sánh lịch sử.
6. [JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): mốc Java 24.
7. [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511), [Oracle JDK 25 Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): automatic imports và khai báo `import module`.
8. [JLS 25 — Compact Compilation Units, mục 7.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html): ngữ nghĩa source file và khai báo lớp ngầm.
9. [JLS 25 — Implicitly Declared Classes, mục 8.1.8](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html): thuộc tính implicit class.
10. [JLS 25 — Invoke a main Method, mục 12.1.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html): candidate main, ưu tiên `String[]` và yêu cầu khởi tạo instance.
11. [Oracle JDK 25 — `java.lang.IO`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): `print`/`println`/`readln`, EOF, encoding và buffering.
12. [Oracle JDK 25 — `java` Source-File Mode](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): compile in-memory, command-line arguments, multi-file source mode và annotation processing.
13. [Oracle JDK 27 — `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) và [`javap`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html): source/target classfile, disassembly.
14. [JEP 458 — Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458): source launcher xử lý source dependency.
15. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): bối cảnh chọn JDK update/LTS phù hợp vòng đời.

> **Ghi nhớ:** Trên **JDK 25 trở lên**, chương trình ngắn có thể viết gọn thành một file chỉ chứa **`void main()`** hoặc **`void main(String[] args)`**, chạy bằng **`java File.java`** mà **không bật preview**. Compiler vẫn tạo một **implicit final class**, và launcher tạo instance khi `main` là method instance. Dùng **`java.lang.IO`** với lời gọi **`IO.println(...)`/`IO.readln(...)`**, tận dụng automatic imports của `java.base` và giữ kiểm tra args/EOF/errors như Java thông thường. Khi nhu cầu chuyển sang API/library/module lớn, hãy **chuyển dần sang ordinary named class**, không ép compact file làm thứ nó không được thiết kế để làm.


