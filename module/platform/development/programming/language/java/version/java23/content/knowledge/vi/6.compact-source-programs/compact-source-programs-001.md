# Java 23 preview lần 3; hình thức chính thức là compact source file từ Java 25

## 1. Bài học này giải quyết điều gì?

Trong Java truyền thống, một chương trình chỉ cần in một câu chào thường bắt đầu bằng rất nhiều khái niệm:

```java
public class HelloWorld {
    public static void main(String[] args) {
        System.out.println("Xin chào, Java!");
    }
}
```

Đoạn mã hoàn toàn đúng và **tiếp tục được hỗ trợ**. Tuy nhiên, đối với bài tập nhỏ, script một lần hoặc buổi học nhập môn, việc phải giới thiệu ngay `class`, `public`, `static`, `String[] args` làm lu mờ nội dung chính: **viết các câu lệnh Java**.

Hướng cải tiến được thử nghiệm quanh **Java 23** cho phép một chương trình gọn hơn:

```java
void main() {
    System.out.println("Xin chào, Java!");
}
```

Từ **Java 25**, hình thức trên đã **chính thức**: đây là một **compact source file** với một **implicitly declared class** (lớp được khai báo ngầm) và một **instance main method** (phương thức `main` không cần `static`). Mã vẫn biên dịch thành **JVM class** và chạy trên JVM bình thường; đây **không phải một ngôn ngữ con**, JavaScript, hoặc việc JVM cho phép lệnh nằm ngoài mọi lớp.

Đề mục chính xác của bài là **“Java 23 preview lần 3; hình thức chính thức là compact source file từ Java 25”**, thuộc chương **Chương trình gọn** của module **JAVA_VERSION_JAVA23**. Theo định hướng của module, chúng ta nắm lịch sử Java 23 để **hiểu và nhận diện mã cũ**, nhưng **lựa chọn cú pháp chính thức của Java 25 trở lên cho những ví dụ nên được áp dụng hiện nay**. Với ứng dụng đang dùng JDK khác, cần tôn trọng ngôn ngữ và toolchain thực tế thay vì chép flags của preview đã thay đổi.

**Mục tiêu sau bài học:**

1. Biết các mốc **JEP 477 → JEP 495 → JEP 512** và ý nghĩa của “preview lần 3” so với “chính thức”.
2. Viết, chạy và biên dịch **compact source file** trên JDK 25+ mà **không cần `--enable-preview`**.
3. Hiểu lớp ngầm, instance `main`, lựa chọn overload `main`, imports tự động và `java.lang.IO`.
4. Phân biệt **compact source file** với **source-file mode**, JShell và lớp Java truyền thống.
5. Tránh những nhầm lẫn khi nâng mã từ Java 23/24 preview sang Java 25–27.
6. Xác định ranh giới của mô hình: phù hợp **programming-in-the-small**, không tự thay thế cấu trúc class/package/module trong sản phẩm lớn.

> **Trạng thái tính đến 29/11/2026:** Oracle Java 25 Language Guide và Java 27 Language Guide vẫn mô tả **Compact Source Files and Instance Main Methods** là cơ chế ổn định theo **JEP 512**. Không dùng `--enable-preview` cho tính năng này trên JDK 25–27. Đối với deployment thật, ưu tiên bản JDK còn được vendor hỗ trợ, kiểm chứng `java --version`/`javac --version` và chính sách release của dự án.

Nguồn: [Oracle Java 23 — Implicitly Declared Classes and Instance Main Methods](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html), [Oracle Java 25 — Compact Source Files](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html), [Oracle Java 27 — Compact Source Files](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html).

## 2. Dòng thời gian: preview và API hiện hành

| Phiên bản | JEP | Tên chủ đề ở release đó | Trạng thái | Cách hiểu đúng hiện nay |
| --- | --- | --- | --- | --- |
| **JDK 21** | **JEP 445** | Unnamed Classes and Instance Main Methods | Preview lần 1 | Ý tưởng ban đầu, **không phải cú pháp để ghim cho code mới** |
| **JDK 22** | **JEP 463** | Implicitly Declared Classes and Instance Main Methods | Preview lần 2 | Tiếp tục điều chỉnh cú pháp và hành vi |
| **JDK 23** | **JEP 477** | Implicitly Declared Classes and Instance Main Methods | **Preview lần 3** | Mốc lịch sử được bài học khảo sát |
| **JDK 24** | **JEP 495** | Simple Source Files and Instance Main Methods | **Preview lần 4** | Đổi tên khái niệm thành *simple source files*; vẫn preview |
| **JDK 25** | **JEP 512** | Compact Source Files and Instance Main Methods | **Chính thức (final)** | Dùng cú pháp `void main()` và compact source files không cần preview |
| **JDK 26–27** | Tiếp tục theo JEP 512 | Compact Source Files and Instance Main Methods | **Chính thức** | Dùng tài liệu/behavior của chính JDK đang chạy |

**Phân biệt tên gọi:** “unnamed class” (JDK 21), “implicitly declared class” (JDK 22/23), “simple source file” (JDK 24) và “compact source file” (JDK 25+) phản ánh một **quá trình thiết kế đang tiến hóa**. Những tên này **không phải bốn cơ chế production độc lập**. Khi viết tài liệu mới, sử dụng tên **compact source file** của JEP 512 và giải thích rằng nó tạo **implicitly declared class**.

Các mốc liên quan:

- **JEP 445**: [OpenJDK](https://openjdk.org/jeps/445).
- **JEP 463**: [OpenJDK](https://openjdk.org/jeps/463).
- **JEP 477**: [OpenJDK](https://openjdk.org/jeps/477).
- **JEP 495**: [OpenJDK](https://openjdk.org/jeps/495).
- **JEP 512**: [OpenJDK](https://openjdk.org/jeps/512).

### 2.1. Preview không phải feature ổn định

Ở JDK 23, `void main()` đặt ngoài khai báo lớp dùng cơ chế ngôn ngữ **preview**:

```bash
# Chỉ để tái lập hành vi JDK 23 lịch sử:
# Phải chạy chính JDK 23, không đổi sang JDK 27 tùy tiện.
java --version
javac --enable-preview --release 23 Hello23.java
java --enable-preview Hello23
```

Hoặc chạy trực tiếp source trên **JDK 23**:

```bash
java --enable-preview --source 23 Hello23.java
```

**Không dùng những lệnh này làm hướng dẫn Java 25+**. `--enable-preview` gắn với preview của **release compiler hiện hành**, không mở lại hoặc bảo đảm tương thích với mọi cú pháp preview ở release cũ. Khi Java 25 đã chốt tính năng, đường đi bền vững là dùng **JDK 25+ với cú pháp final**, không mang theo `--enable-preview` do thói quen.

## 3. Bốn dòng `void main()` thực chất được Java hiểu ra sao?

Compact source file:

```java
void main() {
    System.out.println("Hello!");
}
```

vẫn phải được diễn giải theo mô hình object-oriented của Java: compiler tạo **một lớp top-level ngầm**, có phương thức `main` là thành viên. Tên lớp mà compiler dùng ở bytecode là **chi tiết triển khai**, thường gắn với tên file, **không phải một tên Java source có thể tham chiếu trực tiếp**.

### 3.1. Tính chất của lớp được khai báo ngầm

Theo Oracle Java 25/27 Language Guide, lớp ngầm của compact source file:

| Tính chất | Hành vi |
| --- | --- |
| Vị trí | Lớp **top-level**, thuộc **unnamed package** và **unnamed module** |
| `final` | **Có**, không cho phép làm superclass cho một class khác |
| Cha trực tiếp | `java.lang.Object` |
| Interfaces | Không implement interface nào tại cấp implicit class |
| Constructor | Một constructor mặc định **không tham số**; không được khai báo constructor tùy ý cho lớp ngầm |
| Thành viên | Các fields, methods và nested types ghi ở top level của compact file trở thành members của lớp ngầm |
| `main` | Bắt buộc có **ít nhất một launchable main method** |
| Tên lớp | Do host/compiler chọn, **không thể gọi tên lớp ngầm ngay trong Java source** |
| Tạo instance | Launcher tạo instance trước khi gọi **instance main**; không thể viết `new <TênLớpNgầm>()` trong source |

**Quan trọng:** Một lớp ngầm không phải “lớp không tồn tại”. Nó tồn tại ở **mô hình runtime/bytecode**; chỉ có **declaration tên lớp bị lược bỏ trong source**. Vì vậy có thể dùng các fields, instance methods, `this` và một số nested classes như thành viên bình thường của lớp đó.

### 3.2. `void main()` là một **instance method** theo mặc định

Ví dụ Java 25+:

```java
String greeting = "Xin chào!";

String message() {
    return greeting + " Từ compact source file.";
}

void main() {
    System.out.println(message());
}
```

Không cần `static` cho `greeting` hoặc `message()`, vì `main()` cũng là instance method. Khi launcher khởi tạo đối tượng lớp ngầm, các **instance fields** được khởi tạo rồi `main()` được gọi.

Điều này không cho phép đưa **một statement tùy ý** ở cấp file:

```java
// SAI nếu đặt ngay ngoài thân method:
System.out.println("Không được đặt statement trực tiếp ở top level");

void main() { }
```

Các cấu phần ngoài class declaration được hỗ trợ là **member declarations** theo ngữ pháp compact compilation unit, không phải các statements tự do như trong một shell script.

### 3.3. Vì sao lớp ngầm không có API public để tái sử dụng theo tên?

Một compact source file chỉ hữu ích khi đóng vai trò **entry point** của một chương trình nhỏ. Code khác không thể:

```java
// KHÔNG hợp lệ theo hợp đồng Java source:
// HelloCompact program = new HelloCompact();
```

vì `HelloCompact` (nếu compiler từng dùng tên như vậy cho classfile) **không phải tên của một declared class được code nguồn tham chiếu**. Để chia sẻ API giữa modules/packages, nên tách những thành phần đó thành **named classes/interfaces/records** thông thường với package và accessibility phù hợp.

## 4. `main` có thể là instance hoặc static, có hoặc không có `String[] args`

Java 25+ mở rộng **launch protocol** và áp dụng cho cả ordinary classes khi phù hợp. Những hình thức phổ biến:

```java
// 1) Method instance, không tham số — mẫu compact đơn giản.
void main() {
    IO.println("Hello");
}
```

```java
// 2) Method instance, nhận command-line arguments.
void main(String[] args) {
    IO.println("args=" + args.length);
}
```

```java
// 3) Method static, không cần public hay đối số, vẫn launchable.
static void main() {
    IO.println("Hello from static");
}
```

```java
// 4) Hình thức truyền thống vẫn hoàn toàn hợp lệ.
public static void main(String[] args) {
    System.out.println("Hello");
}
```

**Đọc ví dụ đúng bối cảnh:** Mỗi code block ở trên là **nội dung của một compact source file riêng** (chạy trên **JDK 25+**). Trong một **ordinary class** cũng có thể đặt các dạng `main` phù hợp; việc thay `public static void main(String[] args)` bằng instance `main` **không đồng nghĩa phải bỏ luôn class declaration**.

| Thuộc tính | Quy tắc |
| --- | --- |
| Tên | Phải là `main` |
| Kiểu trả về | `void` |
| Tham số | Không có tham số **hoặc một `String[]` / `String...`** |
| `static` | **Tùy chọn** |
| Quyền truy cập | `public`, `protected` hoặc package access; **`private` không là launchable main** |
| Ưu tiên | Có candidate `main(String[] args)` thì **được chọn trước** candidate `main()` |
| Instance `main` | Launcher khởi tạo instance bằng constructor không tham số phù hợp rồi gọi method |
| Không có candidate | Lỗi khi compile/launch theo trường hợp; không có entry point hợp lệ |

Để thấy quy tắc ưu tiên, đặt đoạn sau trong **`WhichMain.java`**:

```java
void main() {
    IO.println("no args main");
}

void main(String[] args) {
    IO.println("array main: " + args.length);
}
```

Chạy `java WhichMain.java a b` trên **JDK 25+**: launcher chọn **`main(String[] args)`** và in `array main: 2`. Không coi thứ tự xuất hiện trong source quyết định method được chọn.

## 5. Hai cách chạy trên JDK 25+: trực tiếp source hoặc biên dịch trước

### 5.1. Source-file mode — thao tác đơn giản nhất

Tạo file `HelloCompact.java`:

```java
void main() {
    IO.println("Chạy trực tiếp từ Java source.");
}
```

Lệnh:

```bash
java --version
java HelloCompact.java
```

Trên **JDK 25+**, launcher nhận diện tên file `.java`, biên dịch source cần thiết và chạy entry point **không cần bước `javac` thủ công**.

Đây là **source-file mode**, một khả năng đã tồn tại từ trước compact source files. **Source-file mode và compact syntax là hai ý tưởng khác nhau**:

- Source-file mode: **cách khởi động** chương trình từ file nguồn bằng `java File.java`.
- Compact source file: **hình thức khai báo source** cho phép bỏ khai báo tên class.

Có thể dùng source-file mode để chạy **ordinary class**:

```java
public class RegularHello {
    public static void main(String[] args) {
        System.out.println("ordinary class cũng chạy từ source");
    }
}
```

với lệnh `java RegularHello.java`. Ngược lại, **compact source file vẫn có thể biên dịch bằng `javac`**.

### 5.2. Biên dịch và chạy classfile

Với `HelloCompact.java` ở trên:

```bash
# Chỉ hỗ trợ cú pháp final khi javac đang chạy thuộc JDK 25+.
javac --release 25 HelloCompact.java
java HelloCompact
```

Oracle Java 25 Language Guide đưa ví dụ trực tiếp `javac HelloWorld.java` rồi `java HelloWorld`. Compiler thông thường chọn tên classfile từ tên file. **Nhưng trong Java source, bạn không được viện tên đó như một public Java class đã khai báo**; đừng biến chi tiết triển khai thành API dùng chung.

Nếu compiler hiện hành không chấp nhận `--release 25` hoặc runtime không hỗ trợ bytecode tương ứng, hãy xác minh `javac --version`/`java --version` và các phiên bản mà toolchain hỗ trợ. **`--release 25` không biến JDK 23 thành JDK 25**.

### 5.3. Command-line arguments chỉ tới `main(String[] args)`

```java
void main(String[] args) {
    IO.println("Số tham số: " + args.length);
    for (String arg : args) {
        IO.println("arg=" + arg);
    }
}
```

Lưu thành `Arguments.java` và chạy:

```bash
java Arguments.java one two
```

Kết quả:

```text
Số tham số: 2
arg=one
arg=two
```

Với `void main()` không có parameters, các đối số dòng lệnh **không tự xuất hiện trong một biến `args` không được khai báo**. Nếu ứng dụng cần CLI arguments, hãy dùng `void main(String[] args)`.

## 6. `java.lang.IO` từ Java 25: thay đổi quan trọng nhất khi di trú

Một số ví dụ của **JDK 23/24 preview** viết:

```java
void main() {
    println("Hello");
}
```

Vì trong **preview JDK 23/24**, simple/implicit-class compilation units tự nhập các **static methods** của `java.io.IO`. Đây là **cơ chế lịch sử**, không phải cú pháp ổn định để chép sang JDK 25–27.

Từ **JDK 25**, theo **JEP 512**, class `IO` chuyển sang **`java.lang.IO`** và **không còn tự động static import các methods** vào compact source file. Mẫu hiện hành là:

```java
void main() {
    IO.println("Hello");
}
```

Hoặc dùng API truyền thống, luôn rõ ràng:

```java
void main() {
    System.out.println("Hello");
}
```

| Việc cần làm | Preview JDK 23–24 | Cách dùng chính thức JDK 25–27 |
| --- | --- | --- |
| Class IO | `java.io.IO` | **`java.lang.IO`** |
| Gọi hàm in cơ bản trong compact source | Có thể viết `println("hi")` nhờ implicit static import | **`IO.println("hi")`**, không auto-import static methods |
| Gọi hàm nhập chuỗi | Có thể dùng `readln("prompt")` trong simple file preview | **`IO.readln("prompt")`** |
| Dùng `System.out.println` | Hợp lệ | **Tiếp tục hợp lệ**, không phụ thuộc IO preview |
| Có cần `--enable-preview`? | **Có**, khi dùng feature preview | **Không**, JEP 512 final |

**Vì sao điều này quan trọng?** Đoạn `println(...)` không có qualifier vốn compile được trong compact/simple file JDK 23–24 **có thể không compile trên JDK 25+**, dù tính năng đã “final”. Đây là một thay đổi cú pháp dự kiến khi preview tiến tới ổn định, không phải Java mất khả năng in console.

### 6.1. `IO.readln` và input validation

```java
void main() {
    String raw = IO.readln("Nhập tuổi: ");
    if (raw == null) {
        IO.println("Không có dữ liệu đầu vào (EOF).");
        return;
    }
    try {
        int age = Integer.parseInt(raw.trim());
        if (age < 0 || age > 130) {
            IO.println("Tuổi ngoài phạm vi kiểm tra.");
        } else {
            IO.println("Tuổi hợp lệ: " + age);
        }
    } catch (NumberFormatException e) {
        IO.println("Vui lòng nhập một số nguyên.");
    }
}
```

Đây là ví dụ **để luyện syntax** trên JDK 25+, không phải phương thức nhận input an toàn cho mọi môi trường: cần tính tới **EOF, null, dòng quá dài, encoding, tương tác không có terminal** và chính sách xử lý input thật. Một service/server thường có giao thức input/output riêng; không nên sử dụng console I/O làm API ứng dụng.

### 6.2. Không nhầm với `java.io.Console`

`java.lang.IO` là API đơn giản cho **line-oriented console I/O**, không phải yêu cầu mọi chương trình thay `System.out` hoặc `java.io.Console`. API hiện hành của `IO` được xây quanh `System.in`/`System.out` theo Java 25, khác cách preview dựa trên console. Chọn cơ chế I/O theo nhu cầu ứng dụng (CLI, file, HTTP, structured logs), không vì compact source file mà buộc dùng `IO`.

## 7. Các `import` tự động: nhiều tiện ích của `java.base`, nhưng không phải mọi thư viện

Compact source file trong Java 25 tự động nhập theo kiểu **module-import-on-demand** các public top-level classes và interfaces từ **những packages được export bởi module `java.base`**. Về hiệu quả tra tên type, điều này tương đương:

```java
// Chỉ để minh họa import mà compact source file đã có hiệu lực.
import module java.base;
```

Ví dụ Java 25+:

```java
void main() {
    List<String> names = List.of("Hà", "Linh", "An");
    Map<String, Integer> positions = new LinkedHashMap<>();
    for (int i = 0; i < names.size(); i++) {
        positions.put(names.get(i), i);
    }
    IO.println(positions);
}
```

**Không có import tường minh** cho `List`, `Map` hay `LinkedHashMap`, nhưng mã vẫn có thể compile trong **compact source file** vì các types đó thuộc `java.util`, là package của `java.base`.

### 7.1. Phạm vi của automatic module imports

| Câu hỏi | Trả lời |
| --- | --- |
| Có tự nhập `java.util.List` không? | **Có**, public type từ package được `java.base` export |
| Có tự nhập `java.util.stream.Collectors` không? | **Có**, từ `java.base` |
| Có tự nhập tất cả methods `List.of` như static imports không? | **Không**; `List` được import là **type**, `of` vẫn phải gọi `List.of` |
| Có tự nhập static `IO.println` không? | **Không** từ Java 25; gọi `IO.println(...)` |
| Có tự nhập `java.net.http.HttpClient` không? | **Không**, type nằm ở **`java.net.http` module**, không thuộc `java.base` |
| Có tự nhập class của Maven dependency không? | **Không**; cần classpath/module path và imports phù hợp |
| Có áp dụng y hệt cho ordinary source file không? | **Không**; ordinary file chỉ có imports thông thường nếu không viết `import module java.base;` |
| Có tạo namespace toàn cục cho code khác không? | **Không**; implicit class nằm trong unnamed package/module và không tham chiếu bằng tên từ source |

**Khác biệt với các JEP độc lập:** `import module java.base;` là cú pháp **Module Import Declarations** được chính thức hóa riêng ở **Java 25 (JEP 511)**. Trong **compact source files**, import tương đương `java.base` là **ngầm định**. Không kết luận rằng mọi ordinary class tự nhập tất cả packages của `java.base` chỉ vì compact source file được hỗ trợ.

### 7.2. Kiểm soát tên trùng

Nếu code cần hai classes có tên giống nhau, Java vẫn có quy tắc phân giải tên, explicit imports và qualified names. Ví dụ:

```java
import java.awt.List; // Java AWT, module java.desktop: tên List rất dễ gây nhầm.

// Ví dụ cú pháp: có thể gọi java.util.List bằng tên đủ nếu cần.
void main() {
    java.util.List<String> names = java.util.List.of("a", "b");
    IO.println(names);
}
```

**Đây là ví dụ về namespace, không khuyến nghị tự kéo `java.awt` vào CLI để tránh imports.** Trong ví dụ thực tế, chỉ cần `java.util.List` từ `java.base` là đủ. Việc có implicit module import **không làm biến mất quy tắc giải quyết ambiguity**.

### 7.3. Khi cần thêm module hoặc dependency

```java
import java.net.http.HttpClient;
import java.net.URI;

void main() {
    HttpClient client = HttpClient.newHttpClient();
    URI endpoint = URI.create("https://example.org");
    IO.println("HTTP client available; endpoint=" + endpoint);
    // Không gửi request mạng trong ví dụ này.
    client.close();
}
```

`HttpClient` thuộc **`java.net.http`**, không phải `java.base`, nên **được import tường minh**. `URI` thuộc `java.base`, import tường minh ở đây chỉ để minh họa rằng viết import trong compact file **vẫn hợp lệ**. Với các module khác, việc type accessible còn tùy module resolution, runtime image và flags; không suy từ `import` rằng module chắc chắn tồn tại trong một custom `jlink` image.

## 8. Lab hoàn chỉnh 1: CLI đếm từ, chạy JDK 25–27 không preview

Tạo file **`WordCountCompact.java`**. Đây là một chương trình chạy được **không có class declaration, không import tường minh**, dùng `List`, `Arrays`, `Locale`, `Map`, `LinkedHashMap` và `Collectors` được đưa vào phạm vi tên qua `java.base`. Các xử lý là **Java API ổn định**.

```java
void main(String[] args) {
    List<String> words = args.length == 0
            ? List.of("Java", "compact", "Java", "modern")
            : Arrays.asList(args);

    Map<String, Long> counts = words.stream()
            .map(word -> word.toLowerCase(Locale.ROOT))
            .collect(Collectors.groupingBy(
                    word -> word,
                    LinkedHashMap::new,
                    Collectors.counting()));

    IO.println("tokens=" + words.size());
    IO.println("counts=" + counts);

    long total = counts.values().stream().mapToLong(Long::longValue).sum();
    if (total != words.size()) {
        throw new AssertionError("Word counts do not match input size");
    }
}
```

### 8.1. Chạy trực tiếp source

```bash
java --version
java WordCountCompact.java
java WordCountCompact.java apple BANANA apple
```

**Kỳ vọng với mặc định không có args:**

```text
tokens=4
counts={java=2, compact=1, modern=1}
```

**Kỳ vọng với ba args:**

```text
tokens=3
counts={apple=2, banana=1}
```

Thứ tự trong `Map` ví dụ được giữ bởi `LinkedHashMap` — có chủ đích để output dễ kiểm tra. Nếu đổi sang `HashMap`, không được xem thứ tự keys trong `toString()` là hợp đồng ổn định.

**Điểm cần suy ra:**

1. Method `main(String[] args)` là **instance main** dù không có modifier.
2. Mã nằm ở **top level của compact file** thực chất trở thành method của **lớp ngầm**.
3. `List`, `Arrays`, `Locale`, `LinkedHashMap`, `Collectors` thuộc `java.base` nên không cần import tường minh.
4. `IO.println` gọi class **`java.lang.IO` của Java 25+**, không dùng bare `println` theo preview cũ.
5. `Stream` pipeline và `Collectors` ở đây **không phải preview**.
6. Các tham số được kiểm tra qua phép đếm và assertion; code không gửi mạng, không ghi file, không dùng global mutable state.

### 8.2. Biên dịch tường minh với cùng target

```bash
javac --release 25 WordCountCompact.java
java WordCountCompact apple BANANA apple
```

Điều kiện đạt: source mode và class mode cho cùng **kết quả logic**. Khi dùng công cụ khác JDK, phải thay `--release 25` bằng một release thực sự được compiler hiện hành hỗ trợ nhưng **không thấp hơn 25** nếu muốn dùng feature final.

### 8.3. Giới hạn thực tế của ví dụ

Đây là bài lab CLI, không phải thư viện tokenizer toàn diện:

- Từ được chia theo **mỗi command-line argument**, không phải tokenizer Unicode cho toàn văn bản.
- `Locale.ROOT` cho phép lowercasing ổn định hơn theo locale người dùng, nhưng không giải quyết mọi quy tắc normalization trong NLP.
- `Collectors.groupingBy` materialize một `Map` trong memory; với dữ liệu cực lớn nên xem streaming/file pipelines, bộ nhớ và xử lý incremental.
- `args` đến từ người dùng; không dùng nội dung của `args` để tạo shell commands/SQL hoặc đường dẫn nhạy cảm nếu chưa validate.

## 9. Lab hoàn chỉnh 2: các instance fields, helper methods và `this`

Compact source file cho phép tổ chức một số method/field ở cấp file khi bài toán còn nhỏ. Tạo **`CounterCompact.java`**:

```java
int count = 0;

void increment() {
    count++;
}

String formatResult() {
    return "Đã tăng " + this.count + " lần";
}

void main() {
    for (int i = 0; i < 5; i++) {
        increment();
    }
    IO.println(formatResult());
}
```

Chạy:

```bash
java CounterCompact.java
```

Đầu ra:

```text
Đã tăng 5 lần
```

**Phân tích:** `count` là **instance field** của lớp được compiler khai báo ngầm, `increment` và `formatResult` là instance methods. `this.count` hoạt động vì `main` cũng là instance method, **không cần tạo `new CounterCompact()` trong Java source**. Không diễn giải `count` là một biến global ngoài mọi class.

### 9.1. Có thể viết nested type trong compact source file

```java
record Point(int x, int y) { }

int distanceSquared(Point p) {
    return p.x() * p.x() + p.y() * p.y();
}

void main() {
    Point p = new Point(3, 4);
    IO.println(distanceSquared(p)); // 25
}
```

Trong compact source file, `record Point` là một **member type** của lớp ngầm, không tự trở thành một API public ở top level để các packages/modules khác dùng. Ví dụ phù hợp cho thực hành nhỏ; khi `Point` trở thành một domain type dùng chung, hãy chuyển nó thành **named type** trong package rõ ràng.

### 9.2. Những khai báo không được phép

Đừng viết:

```java
// Sai: statement ở top level, không nằm trong method.
System.out.println("outside method");

// Sai: muốn định nghĩa constructor có tên lớp ngầm, nhưng tên đó
// không phải một identifier mà Java source sử dụng được.
// HelloCompact() { }

void main() { }
```

Ngoài ra, không thể đặt `package ...;` trước các declarations của một compact compilation unit và đồng thời kỳ vọng implicit class nằm trong một **named package**: bản chất nó ở **unnamed package**. Đối với code yêu cầu package/module boundaries, dùng ordinary classes phù hợp.

## 10. Compact source file **khác** instance `main` trong class tường minh

Khi đã hiểu cơ chế entry point, bạn có thể viết **một class tường minh nhưng dùng instance main**:

```java
package example;

public class Entry {
    private final String greeting = "Xin chào từ class bình thường";

    public void main() {
        System.out.println(greeting);
    }
}
```

Với **JDK 25+**, compiler cho phép entry method như trên; `java example.Entry` có thể launch nó, vì class có constructor không tham số phù hợp theo luật access. **Đây không phải compact source file**, vì có khai báo `class Entry` và named package `example`.

Ngược lại:

```java
void main() {
    IO.println("Không có tên class trong source");
}
```

chỉ phù hợp **compact source file**, lớp ngầm thuộc **unnamed package**.

| Đặc điểm | Compact file (JDK 25+) | Ordinary class có instance `main` | Ordinary class truyền thống |
| --- | --- | --- | --- |
| Khai báo `class` | Không cần | Có | Có |
| Đặt `package` | Không cho implicit class | Có thể | Có thể |
| `main` | Instance hoặc static | Instance | Thường `public static void main(String[] args)` |
| Đối tượng chạy | Launcher tạo lớp ngầm nếu instance main | Launcher tạo instance class tường minh nếu instance main | Gọi static main |
| Tên class dùng trong source | Không | Có | Có |
| Làm API dùng lại ở packages khác | Không phù hợp | Có thể | Có thể |
| Mức độ học ban đầu | Rất ít boilerplate | Cần hiểu class | Cần hiểu class/static |

**Mấu chốt:** Hai cải tiến **bổ sung nhau nhưng không đồng nhất**. **Instance main** là một luật chọn entry point; **compact source file** là một loại compilation unit. Không suy rằng mọi instance `main` đều nằm trong implicit class.

## 11. Compact source file khác gì với JShell và source-file mode?

| Công cụ/cơ chế | Đặc tính | Mục tiêu |
| --- | --- | --- |
| **Compact source file** | Hình thức Java source có implicit class, yêu cầu launchable `main` | Viết chương trình gọn nhưng là Java source bình thường |
| **Source-file mode** (`java File.java`) | Launcher compile source rồi chạy entry point, hỗ trợ cả ordinary và compact file | Chạy nhanh source mà không cần `javac` tường minh |
| **JShell** | REPL hỗ trợ snippets, state/expressions trong phiên làm việc | Khám phá API, thử nhanh, không cần source file với `main` |
| **Ordinary source file** | Có tên class/package, main và API bình thường | Thư viện, service, module, code nhiều thành phần |
| **JAR/module packaging** | Đóng gói và quản lý classpath/module path, dependency, artifacts | Build/release/deployment có kiểm soát |

**Tình huống lựa chọn:** Nếu bạn muốn thử một biểu thức `String.strip()` nhanh trong REPL, JShell có thể phù hợp hơn việc tạo file. Nếu muốn lưu **bài tập CLI chạy lại nhiều lần**, compact source file thường dễ đọc hơn. Nếu cần exports, dependency injection, public library API, tests theo package hoặc nhiều người cùng bảo trì, chọn ordinary classes và build-system.

**Không nhầm “source-file mode” với “file đơn lẻ, không thể dùng dependencies”**: Java source-file mode đã phát triển hỗ trợ nhiều file nguồn (JEP 458 từ JDK 22), classpath và modules tùy cách launch. Nhưng điều đó **không làm tên lớp ngầm trong compact file trở thành public API**. Cần tách rõ scope của **launcher** và **ngữ pháp source**.

## 12. Từ compact file tới ordinary class khi chương trình lớn dần

Quá trình chuyển đổi đơn giản: giữ các `import` ở đầu file, đặt các member declarations bên trong **named class**. Ví dụ ban đầu:

```java
// GreetingCompact.java — compact source file, JDK 25+
String greeting(String name) {
    return "Xin chào, " + name;
}

void main(String[] args) {
    String name = args.length > 0 ? args[0] : "bạn";
    IO.println(greeting(name));
}
```

Khi cần đóng gói API rõ ràng:

```java
// File: src/main/java/example/GreetingApp.java
package example;

public final class GreetingApp {
    private GreetingApp() { }

    public static String greeting(String name) {
        return "Xin chào, " + name;
    }

    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "bạn";
        System.out.println(greeting(name));
    }
}
```

Ở bản ordinary class, code **chủ động chọn** thiết kế `static` cho helper và entry point thay vì giữ instance main. Đây là một phương án kiến trúc dễ dùng trong build frameworks và tests, **không phải yêu cầu bắt buộc** của Java 25.

Lệnh ví dụ:

```bash
javac --release 25 -d out src/main/java/example/GreetingApp.java
java -cp out example.GreetingApp "An"
```

**Những gì khác nhau cần được review:**

1. **Package** `example` và **named class** `GreetingApp` có thể được tham chiếu bằng Java code khác.
2. `public static String greeting` là API được công bố **theo quyết định thiết kế**, trong khi helper của compact file không phải một public contract chia sẻ.
3. `System.out.println` vẫn chuẩn; không bắt buộc giữ `IO.println` trong thư viện/service.
4. Nếu nguyên bản có **instance state**, không chuyển tất cả thành static cho dễ; cân nhắc tạo một class domain riêng và inject dependencies.
5. Ordinary class không tự nhập mọi public types từ `java.base`. Nếu chuyển code dùng `List`/`Map`/`Collectors`, hãy thêm **imports tường minh** hoặc dùng **`import module java.base;`** trên JDK 25+ khi chính sách dự án cho phép. Không phụ thuộc implicit import ngoài compact file.

### 12.1. Khi nào nên “nâng cấp cấu trúc”?

- Có nhiều file/module và một số thành phần cần **được tham chiếu bằng tên**.
- Cần API surface ổn định, public interfaces, testing/mocking, package encapsulation.
- Cần quản lý **dependencies, lifecycle, concurrency, transactions, I/O resources** có cấu trúc.
- Đang viết thư viện cho nhóm khác hoặc artifact được publish.
- Nhiều người bảo trì và cần conventions/build automation rõ.

**Compact source file không sai**, nhưng nó tối ưu cho chương trình nhỏ, thiên về học tập/prototyping. “Ít dòng hơn” không phải tiêu chí kiến trúc duy nhất khi yêu cầu vận hành tăng.

## 13. Quy trình di trú từ preview JDK 23/24 lên Java 25+

Giả sử dự án có những bài tập nhỏ được viết năm 2024 trên Java 23:

```java
// File Hello23.java — kiểu viết trong preview JDK 23
void main() {
    println("Xin chào từ preview");
}
```

Về **ý tưởng**, `void main()` vẫn còn; nhưng lời gọi `println` trần không được auto-import từ `java.io.IO` nữa. Để dùng **hình thức final** trên Java 25+:

```java
// File Hello25.java — kiểu viết ổn định, JDK 25+
void main() {
    IO.println("Xin chào từ Java hiện đại");
}
```

Chạy:

```bash
java Hello25.java
```

Các bước di trú:

| Bước | Kiểm tra | Hành động |
| --- | --- | --- |
| **1. Chốt target JDK** | `java --version`/`javac --version`, vendor support, CI image | Dùng JDK ≥ 25 khi muốn tính năng final |
| **2. Inventory preview code** | Có `void main` không bọc class? Có `println(...)`, `readln(...)` trần không? | Tách những API preview đã đổi |
| **3. Cập nhật IO** | Có implicit static imports từ `java.io.IO` JDK 23/24? | Đổi sang `IO.println`/`IO.readln` (Java 25+) hoặc `System.out.println` |
| **4. Kiểm tra implicit module imports** | Các type dùng từ `java.base` hay module ngoài? | Dùng automatic imports đúng phạm vi, thêm imports/dependencies khi cần |
| **5. Bỏ flag preview cũ** | Script có `--enable-preview` chỉ vì compact file? | Xóa trong target Java 25+ nếu không còn **feature preview nào khác** |
| **6. Rà entry point** | Có nhiều `main`, sai signatures hoặc `main` private? | Dùng method launchable, kiểm tra luật chọn `String[]` trước không tham số |
| **7. Chạy hồi quy** | Inputs, outputs, error handling, stdout/exit codes | So sánh hành vi giữa bản mục tiêu và bản được phép tham chiếu |
| **8. Quyết định packaging** | File là script/bài tập hay code chia sẻ? | Giữ compact file cho nhỏ; chuyển ordinary class nếu cần public APIs |

### 13.1. Không giữ `--enable-preview` như “bảo hiểm”

`--enable-preview` trên JDK 25/27 sẽ bật **các preview khác của đúng JDK đó**, không phải cách “đảm bảo code Java 23 preview vẫn chạy” hay điều kiện để dùng JEP 512. Nếu chương trình chỉ sử dụng **compact source file + instance main + `java.lang.IO`**, **không cần flag này**.

Khi migration có nhiều feature preview cùng lúc, phải kiểm tra **từng JEP**; không suy từ việc compact source files đã final rằng Structured Concurrency hoặc primitive patterns cũng đã final.

### 13.2. Không cố duy trì `java.io.IO` preview

Trong JDK 25, API tiện dụng để in/nhập là **`java.lang.IO`**. Đừng phụ thuộc cơ chế nhập tĩnh ngầm định của `java.io.IO` ở các phiên bản preview cũ. Nếu muốn cùng source chạy trên cả JDK 17 và 27, hãy cân nhắc **lớp Java truyền thống với `public static void main(String[] args)`**, và `System.out`/`System.in` cùng API tương thích thay vì dùng JEP 512 ở target Java thấp.

## 14. Lỗi phổ biến và hướng chẩn đoán

| Triệu chứng | Nguyên nhân | Cách sửa hiện hành |
| --- | --- | --- |
| `void main()` bên ngoài class không compile JDK 21/22/23/24 | Feature khi đó là preview, chưa final | Dùng đúng release/flags để tái lập lịch sử, hoặc nâng JDK 25+ |
| Chạy JDK 25+ mà `println("hi")` báo cannot find symbol | Static import từ `java.io.IO` không còn ngầm định | Dùng `IO.println("hi")` hoặc `System.out.println("hi")` |
| IDE cho biết không có `java.io.IO` trên JDK 25 | API preview đã thay đổi | Dùng `java.lang.IO` và API final |
| `IO.println` bị “cannot find symbol” | Toolchain không phải JDK 25+ hoặc compiler target cũ | Kiểm tra `java --version`, `javac --version`, `--release` |
| Java 23 preview chỉ chạy với flag | Đúng trạng thái JEP 477 | `javac --enable-preview --release 23` và `java --enable-preview` **chỉ** khi tái lập |
| `--enable-preview --release 23` không hoạt động với `javac` JDK 27 | Compiler preview chỉ hỗ trợ preview của chính release | Sửa code theo Java 25+ final, không dùng JDK 27 như JDK 23 |
| `java HelloCompact.java` không thấy file | Sai working directory hoặc tên source | Dùng đường dẫn .java chính xác và source-file mode |
| `java HelloCompact` báo class not found | Chưa biên dịch ra classfile ở classpath | Chạy `javac HelloCompact.java` trước hoặc dùng `java HelloCompact.java` |
| Tên implicit class không dùng được trong `new ...()` | Không được tham chiếu theo tên trong Java source | Chuyển sang named class khi cần tạo/reuse instances |
| `void main` khai báo `private` và launcher không chọn | Private main không phải launchable | Dùng package/protected/public access phù hợp |
| `void main` có tham số không phải `String[]` | Không thuộc signature main hợp lệ | Sửa `void main(String[] args)` hoặc `void main()` |
| File có `main(String[] args)` và `main()` nhưng chọn method “khác mong đợi” | Launcher ưu tiên dạng nhận `String[]` | Đọc lại lựa chọn entry point, tránh overload không cần thiết |
| Import tự động không nhận `HttpClient` | Module `java.net.http` không nằm trong `java.base` | Viết `import java.net.http.HttpClient;`/cấu hình module phù hợp |
| `List` bị ambiguous | Trùng simple names từ imports/contexts | Dùng explicit import hoặc fully qualified names |
| Source chứa câu lệnh độc lập ngoài method | Compact file không phải script với free-floating statements | Đưa statements vào `main`/helper method |
| Chèn `package example;` vào compact source file | Implicit class thuộc unnamed package | Tạo named class thực thụ nếu cần package |
| Chỉ thêm `java File.java` mà nghĩ Java tự cấp quyền sandbox | Source mode không phải sandbox | Dùng cơ chế permissions/OS isolation và chỉ chạy nguồn đáng tin |
| Build release cho JDK 17 nhưng dùng compact source final | `--release 17` không hỗ trợ cú pháp Java 25 | Viết class thường hoặc nâng minimum runtime/toolchain |

**Không đánh giá kết quả chỉ từ tên file hoặc một snippet:** chạy đúng executable từ JDK bạn chủ đích, đọc **thông báo compiler đầy đủ** và phân biệt lỗi **ngôn ngữ**, **dependency/module resolution**, **launch protocol** và **input sai**.

## 15. Hiệu năng, đóng gói, bảo mật và tính đúng đắn

### 15.1. Ít boilerplate không có nghĩa JVM thực thi mã nhanh hơn

Một compact source file cuối cùng vẫn được biên dịch thành **classfile** và được JVM thực thi. Không có cơ sở để tuyên bố chương trình `void main()` tự động nhanh hơn ordinary class chỉ vì ít ký tự hơn.

Nếu so sánh:

- **`java App.java` (source mode)** còn có **chi phí biên dịch ở thời điểm khởi chạy**, phù hợp phát triển/thử nhanh.
- **`javac App.java` rồi `java App`** tách chi phí build khỏi launch, thích hợp khi startup latency có ý nghĩa.
- **Ứng dụng đóng gói JAR/module** có classpath, CDS/AOT, configuration và memory profile riêng.

Khi đo startup, phải tách **source compilation time**, JVM startup, class loading và thời gian tới khi công việc thực sự sẵn sàng. **Không** lấy một lần chạy source mode của compact file so với một JAR có sẵn rồi suy “cú pháp compact làm chậm runtime”.

### 15.2. Source-file mode không phải một sandbox an toàn

Chạy `java Untrusted.java` là **thực thi mã Java**, dù không gọi `javac` bằng tay. Nó có thể đọc/ghi file, mở network socket hoặc thực hiện các thao tác được phép bởi JVM/OS và môi trường hiện tại.

Đối với bài tập tải từ Internet, CI nhận contribution chưa tin cậy hoặc hệ thống cho người dùng gửi Java source:

- Không tự chạy source nếu chưa xác minh nguồn và dependencies.
- Dùng container/VM isolation, permissions, network policy, filesystem mounts và resource quotas nếu phải thực thi code từ bên ngoài.
- Kiểm soát secret trong environment variables và command-line arguments.
- Gắn timeouts/CPU/memory limits và giữ logs theo chính sách dữ liệu.
- Đừng coi compact source file hoặc Java source mode là **cơ chế kiểm soát quyền**.

### 15.3. Error handling vẫn là Java bình thường

Trong compact file, `main` và helper methods vẫn nên có validation, exceptions và exit codes phù hợp như mọi ứng dụng:

```java
void main(String[] args) {
    if (args.length != 1) {
        System.err.println("Usage: java RequireNumber.java <integer>");
        System.exit(2);
    }

    try {
        int number = Integer.parseInt(args[0]);
        IO.println("number+1=" + Math.addExact(number, 1));
    } catch (NumberFormatException e) {
        System.err.println("Input must be an integer");
        System.exit(2);
    } catch (ArithmeticException e) {
        System.err.println("Overflow while adding one");
        System.exit(2);
    }
}
```

Ví dụ thể hiện **input validation, overflow handling** và **non-zero exit codes** trong CLI; tên file là `RequireNumber.java`. `System.exit` phù hợp với một số CLI standalone nhưng thường **không phù hợp** cho reusable library code hoặc nơi framework quản lý lifecycle.

**Dấu ngoặc `<integer>` trong usage là văn bản**, không phải Java generic syntax. Nếu chạy từ Bash, shell chỉ xử lý arguments thực tế; đoạn in ra usage không làm shell redirect.

## 16. Kiểm tra những giới hạn về API, package và Javadoc

| Điều kiện | Compact file có hỗ trợ? | Hướng làm đúng |
| --- | --- | --- |
| Nhiều helper methods | **Có** | Viết methods ngoài class declaration; chúng thuộc implicit class |
| Instance fields | **Có** | `void main` có thể dùng fields và `this` |
| Nested class/record | **Có** | Nested member declarations bên trong implicit class |
| Tham số dòng lệnh | **Có** | `void main(String[] args)` |
| Tự nhập public classes của `java.base` | **Có** | Không suy ra tự nhập mọi library/module |
| Tên public class để người khác `new` | **Không** với implicit class | Chuyển sang ordinary named class |
| Implements interface ở cấp implicit class | **Không** | Khai báo một class explicit |
| Extends một superclass tùy chọn | **Không** | Implicit class extends `Object` |
| Constructor tùy ý cho implicit class | **Không** | Dùng fields và initialization phù hợp hoặc ordinary class |
| Named package cho implicit class | **Không** | Chuyển sang `package example; class App { ... }` |
| Javadoc API page cho implicit class | **Không phải public API class bình thường** | Oracle nêu `javadoc` không sinh API docs cho implicit class; tài liệu members có khả năng riêng |
| JAR/CI source build | **Có thể compile trước** | Nhưng cần xem integration với build tools và packaging target |

**Về Javadoc:** Oracle Java 25 Language Guide cho biết `javadoc` **không tạo tài liệu API cho implicit class giống một declared class có thể truy cập được từ class khác**, dù tài liệu cho fields/methods của nó có những khả năng riêng. Đừng dùng compact source file để định nghĩa **public library contract** và kỳ vọng doclet tạo namespace API bình thường.

## 17. Bài tập thực hành và đáp án

### Bài tập A — Nhận diện release và preview

**Câu hỏi:** Một ví dụ viết `void main() { IO.println("Hello"); }` nên chạy tối thiểu trên JDK nào mà **không** cần `--enable-preview`?

**Đáp án:** **JDK 25**. `void main()` trong compact source file là final theo **JEP 512**, và `IO` dạng `java.lang.IO` xuất hiện chính thức ở JDK 25. JDK 23 có preview JEP 477 nhưng không phải chính API final đó; JDK 24 vẫn preview JEP 495.

### Bài tập B — Sửa một chương trình preview cũ

Nguồn lịch sử:

```java
void main() {
    println("Java!");
}
```

**Yêu cầu:** Viết lại để chạy **JDK 25+ không preview**.

**Đáp án:**

```java
void main() {
    IO.println("Java!");
}
```

Hoặc `System.out.println("Java!");` bên trong method. Không cần import `java.io.IO` hoặc `--enable-preview`.

### Bài tập C — Thứ tự chọn `main`

```java
void main() {
    IO.println("A");
}

void main(String[] args) {
    IO.println("B:" + args.length);
}
```

**Câu hỏi:** Chạy `java Choice.java a b` in gì?

**Đáp án:** `B:2`. Khi có cả hai signatures, launcher ưu tiên **`main(String[] args)`**, dù `main()` nằm trước.

### Bài tập D — Imported types ở `java.base`

```java
void main() {
    List<Integer> values = List.of(2, 4, 6);
    IO.println(values.stream().mapToInt(Integer::intValue).sum());
}
```

**Yêu cầu:** Có phải viết `import java.util.List;` không? Kết quả gì?

**Đáp án:** Với **compact source file** của JDK 25+, **không bắt buộc** import `List` vì implicit module import từ `java.base`. Output là `12`.

### Bài tập E — Đặt một câu lệnh trực tiếp cấp file

```java
IO.println("Ngoài method");

void main() { }
```

**Câu hỏi:** Vì sao sai?

**Đáp án:** Compact compilation unit cho phép **members của implicit class** ở cấp file, không cho phép **top-level statements tự do**. Sửa bằng cách đưa `IO.println` vào `main()`.

### Bài tập F — Tạo CLI có kiểm tra đầu vào

Viết một compact source file `Square.java` trên JDK 25+ nhận đúng một số nguyên, tính bình phương và in output. Có kiểm tra input thiếu/sai và overflow.

**Đáp án mẫu:**

```java
void main(String[] args) {
    if (args.length != 1) {
        System.err.println("Usage: java Square.java <integer>");
        System.exit(2);
    }

    try {
        int value = Integer.parseInt(args[0]);
        int square = Math.multiplyExact(value, value);
        IO.println("square=" + square);
    } catch (NumberFormatException | ArithmeticException e) {
        System.err.println("Invalid number or overflow: " + e.getMessage());
        System.exit(2);
    }
}
```

Thử `java Square.java 12` sẽ in `square=144`; thử `java Square.java abc` phải kết thúc với non-zero exit code, không in một kết quả bình phương giả.

### Bài tập G — Chuyển CLI sang named class

Đem `Square.java` chuyển thành `package example; public final class SquareApp { ... }` với `public static void main(String[] args)` và đưa logic tính toán thành method riêng có thể unit test. So sánh **cùng kết quả/exit code**, phân biệt trách nhiệm **Java syntax** và **thiết kế API**.

**Điều kiện PASS cho cả bộ bài tập:** Các ví dụ Java 25+ chạy **không preview**, output đúng, input sai được xử lý, và học viên giải thích được vì sao `IO.println` thay `println` bare của preview 23/24.

## 18. Các câu hỏi nhận thức cần trả lời được

### Câu hỏi 1: “Compact source file” có phải một ngôn ngữ Java mới?

**Không.** JEP 512 mở rộng cách viết một Java compilation unit và entry point. Compiler vẫn tạo **một Java class ngầm**, bytecode chạy theo cùng mô hình Java. Khi yêu cầu package, public API hoặc constructor tùy ý, dùng ordinary class như trước.

### Câu hỏi 2: Tại sao Java 23 gọi là “preview lần 3” mà Java 25 lại chính thức?

Vì feature đã đi qua các vòng preview **JEP 445 (21)**, **JEP 463 (22)**, **JEP 477 (23)**, **JEP 495 (24)** rồi được chuẩn hóa bằng **JEP 512 (25)**. Trong quá trình đó, **cú pháp tiện ích I/O và thuật ngữ** thay đổi. Preview của 2024 là **bối cảnh lịch sử**, không là cam kết vĩnh viễn cho API final.

### Câu hỏi 3: Tại sao không cần `public static void main(String[] args)`?

Vì launch protocol đã được mở rộng để chấp nhận một số dạng **instance/main không public và không tham số**, miễn có `main` hợp lệ và constructor phù hợp để launcher tạo instance nếu cần. Dạng truyền thống **vẫn được hỗ trợ** và rất thích hợp với nhiều hệ thống hiện có.

### Câu hỏi 4: Nếu không có khai báo class thì `this` là gì?

Nó là reference tới **instance của implicitly declared class**. Lớp ngầm vẫn là một class thật, có fields/methods và default constructor; chỉ **không có tên class để chương trình Java source sử dụng trực tiếp**.

### Câu hỏi 5: Sao `List` dùng được mà `HttpClient` không tự nhập?

Vì compact source file tự nhập public types từ packages được export bởi **`java.base`**, còn `HttpClient` nằm ở module **`java.net.http`** khác. Automatic import **không mở rộng ra toàn bộ Java SE hoặc mọi dependency**.

### Câu hỏi 6: Vì sao `println("hi")` compile trong ví dụ Java 23 mà lỗi trên Java 25?

Preview 23/24 tự static-import các methods từ **`java.io.IO`**; bản Java 25 final đưa IO sang **`java.lang.IO`** và **bỏ static import tự động**. Trên Java 25+, dùng **`IO.println("hi")`** hoặc API thông thường `System.out.println("hi")`.

### Câu hỏi 7: Có thể dùng `java HelloCompact.java` cho hệ thống production?

Có thể về kỹ thuật, nhưng cần quyết định theo **startup, dependency, packaging, kiểm soát build, reproducibility và vận hành**. Source-file mode có compile ở lúc launch; một artifact được build/test ký số và triển khai có kiểm soát thường phù hợp hơn với hệ thống lớn. Bản thân source mode **không phải sandbox**.

### Câu hỏi 8: Có cách nào dùng tính năng Java 25 trên JVM 17 chỉ bằng `--enable-preview` không?

**Không.** Preview flags không backport một Java language feature đã ra ở version mới vào compiler/runtime cũ. Nếu product phải target Java 17, viết **ordinary class với `public static void main(String[] args)`** cùng API tương thích, hoặc nâng target JDK sau khi đánh giá compatibility.

## 19. Checklist triển khai và review

1. **Đúng lịch sử:** Java 23 JEP 477 **third preview**; Java 24 JEP 495 **fourth preview**; Java 25 JEP 512 **final**.
2. **Đúng thuật ngữ hiện hành:** gọi là **compact source file** với **implicitly declared class**, không gọi mã final là “unnamed classes preview”.
3. **Đúng toolchain:** xác nhận `java --version` và `javac --version`; cần JDK 25+ cho syntax final.
4. **Không dùng preview nếu không cần:** compact source file JDK 25+ không cần `--enable-preview`.
5. **Cấu trúc hợp lệ:** top-level của compact file chứa fields, methods và nested declarations, không chứa statements tự do.
6. **Có launchable main:** `void main()` hoặc `void main(String[] args)`; có thể static, nhưng không private.
7. **Hiểu luật chọn main:** `String[] args` được ưu tiên khi có cả hai dạng.
8. **Hiểu implicit class:** final, unnamed package/module, extends Object, default no-arg constructor, không thể gọi tên từ source.
9. **Không trông cậy vào tên classfile như public API:** nó là chi tiết triển khai của compiler/launcher.
10. **Dùng IO đúng release:** Java 25+ dùng `java.lang.IO`, gọi `IO.println`/`IO.readln`; không copy `java.io.IO` preview hoặc `println` bare.
11. **Giới hạn implicit import:** chỉ public types từ packages của `java.base`; không tự import arbitrary modules/dependencies.
12. **Phân biệt source mode:** `java File.java` là cách launch, còn compact file là cách viết source.
13. **Có thể compile riêng:** `javac --release 25 File.java`, rồi chạy classfile khi cần tách compilation khỏi startup.
14. **Test arguments và errors:** kiểm tra trường hợp không có tham số, không hợp lệ và overflow; quy định exit codes khi làm CLI.
15. **Không coi compact source là sandbox:** vẫn thực thi mã Java với quyền của runtime/OS.
16. **Chuyển named class khi có API chia sẻ:** nếu cần package/module, interfaces, kế thừa, constructors hoặc public library documentation.
17. **Dùng đúng source target:** JDK 17/21/23 không thể tự nhận cú pháp final của JDK 25 chỉ bằng cờ preview.
18. **Không đánh tráo performance:** source-file mode có compilation-at-launch; runtime performance phải được benchmark tách biệt.
19. **Ghi rõ nguồn phiên bản:** tài liệu preview JDK 23/24 chỉ dùng để đọc hiểu lịch sử, không phải mẫu code production JDK 27.
20. **Luôn thử lại trên JDK đích:** với bộ input và output có thể kiểm tra, không chỉ đọc blog hoặc tên JEP.

## 20. Tài liệu chuẩn và nguồn tham khảo vẫn áp dụng

1. [Oracle JDK 23 — Implicitly Declared Classes and Instance Main Methods](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html): tài liệu **preview lần 3**, nêu luật `main`, implicit class và auto-import của `java.io.IO`.
2. [Oracle JDK 23 — Java Language Changes](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html): xác minh JEP 477 và mức preview của Java 23.
3. [OpenJDK — JEP 445: Unnamed Classes and Instance Main Methods (Preview)](https://openjdk.org/jeps/445): bước đầu Java 21.
4. [OpenJDK — JEP 463: Implicitly Declared Classes and Instance Main Methods (Second Preview)](https://openjdk.org/jeps/463): Java 22.
5. [OpenJDK — JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477): Java 23, mốc trực tiếp của bài.
6. [Oracle JDK 24 — Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): trạng thái **preview lần 4**, tên *simple source file*.
7. [OpenJDK — JEP 495: Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): Java 24.
8. [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): feature **chính thức Java 25**, đổi thuật ngữ và chốt hành vi.
9. [Oracle JDK 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): đặc tả thực hành **main**, implicit class, `java.lang.IO`, imports và launch mode.
10. [Oracle JDK 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): đối chiếu thay đổi `java.io.IO` → `java.lang.IO`, bỏ static imports, và JEP 511/JEP 512.
11. [Oracle JDK 27 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html): xác nhận cách dùng **ổn định tiếp tục áp dụng** ở JDK mới.
12. [Oracle JDK 25 — `java` launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): source-file mode, classpath/module resolution và truyền command-line arguments.
13. [Oracle JDK 25 — `javac` compiler](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release 25`, source/target compatibility và compiler options.
14. [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511): module imports trở thành feature chính thức trong JDK 25, liên quan automatic `java.base` imports của compact file.
15. [OpenJDK — JEP 458: Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458): tiến hóa của **source-file mode** từ Java 22; tách kiến thức launcher khỏi compact syntax.
16. [Oracle JDK 25 — `java.lang.IO` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): các phương thức console I/O được chốt trong Java 25.

**Kết luận:** **Java 23 preview lần 3 (JEP 477) không phải điểm kết thúc của thiết kế**. Java 24 tiếp tục preview, rồi Java 25 chuẩn hóa thành **compact source files và instance main methods (JEP 512)**; cơ chế đó vẫn còn phù hợp trên JDK 27. Khi viết mã mới, dùng **`void main()`/`void main(String[] args)` với `IO.println` hoặc `System.out.println` trên JDK 25+ mà không bật preview**. Hãy hiểu rằng phía sau source ngắn gọn vẫn là **một Java class ngầm**, và chuyển sang named class/package/module khi chương trình cần khả năng tái sử dụng, mở rộng hoặc vận hành dài hạn.
