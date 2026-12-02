# Bài toán chương trình nhỏ và đường chuyển sang lớp có tên

> **Chương:** Chương trình gọn — **JAVA_VERSION_JAVA23**. Bài học xem xét một vấn đề thực tiễn: viết chương trình nhỏ nhanh, ít nghi thức nhưng **không tạo một ngôn ngữ Java riêng**, rồi phát triển nó thành **lớp có tên, package, cấu trúc dự án và kiểm thử** khi yêu cầu lớn dần. Trọng tâm là **compact source files**, **instance `main`**, import tự động và các bước nâng cấp source giữ nguyên hành vi.

**Tính cập nhật (29/11/2026):** Khả năng này được giới thiệu ở **JDK 21 (JEP 445, preview)**, preview lần hai ở **JDK 22 (JEP 463)** và lần ba ở **JDK 23 (JEP 477)**, tiếp tục ở **JDK 24 (JEP 495, preview lần bốn)**, rồi **chính thức (final) từ JDK 25 qua JEP 512: Compact Source Files and Instance Main Methods**. Trên **JDK 25–27**, không cần `--enable-preview`. Các ví dụ chính dùng **cú pháp final**; các khác biệt của JDK 23 chỉ được nêu nhằm đọc/migrate mã cũ, **không khuyến nghị đưa preview binaries JDK 23 vào hệ thống hiện hành**.

## 1. Mục tiêu và sản phẩm của bài

Sau bài này, bạn có thể:

1. Giải thích vì sao chương trình nhỏ chưa cần `public class`, `static`, `String[] args` hoặc hệ thống packages.
2. Viết **compact source file** chứa instance fields, helper methods và `void main()`/`void main(String[] args)`.
3. Phân biệt **compact source file** với **regular source file có explicit named class**.
4. Biết class do compiler **khai báo ngầm** vẫn là một class Java thật, nhưng không thể được gọi tên trực tiếp trong source.
5. Chạy `java Example.java` (source-file mode) hoặc biên dịch `javac` rồi chạy compiled class.
6. Sử dụng `java.lang.IO` từ JDK 25+ và phân biệt nó với `java.io.IO` preview của JDK 23/24.
7. Hiểu **automatic import** của các public top-level types thuộc packages được `java.base` export trong compact source file.
8. Phát hiện lỗi import sau khi chuyển sang **lớp có tên**, do automatic module import không còn.
9. Bọc fields/methods trong `public final class`, giữ instance `main` khi minimum Java là **25+**.
10. Chuyển tiếp sang `public static void main(String[] args)` để hỗ trợ Java **21/23 ổn định** mà không bật preview.
11. Chuyển từ một file nguồn sang package, service class và test có thể gọi lại.
12. Đọc arguments, validate input và báo lỗi rõ ràng.
13. Chạy smoke tests, kiểm version/compiler target, tạo executable JAR khi cần.
14. Biết những tình huống **không nên** dùng compact source file: thư viện public, dependency từ named packages, modules, API cần reuse.
15. Chẩn đoán lỗi `cannot find symbol`, `NoSuchMethodError`, `UnsupportedClassVersionError`, `main method not found` và preview mismatch.

**Điều kiện:** Các ví dụ compact source file chính dùng **JDK 25 hoặc mới hơn** có `java`/`javac`. Để chạy phiên bản chuyển đổi tương thích Java 21/23, dùng compiler hỗ trợ `--release 21` và một runtime phù hợp. Không cần dependency bên ngoài.

## 2. Vấn đề: ứng dụng 10 dòng có cần nhiều nghi thức?

Chương trình Java cổ điển bắt đầu như sau:

~~~java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello, World!");
    }
}
~~~

Đây vẫn là **cách viết chính xác, ổn định và thường phù hợp** trong sản phẩm. Tuy nhiên, người mới học hoặc tác giả một phép thử nhanh phải gặp `class`, `public`, `static` và `String[]` trước khi thực sự viết logic.

Trên **JDK 25+**, cùng mục tiêu có thể viết trong một file `Hello.java`:

~~~java
void main() {
    IO.println("Hello, World!");
}
~~~

Chạy:

~~~shell
java Hello.java
~~~

Kết quả:

~~~text
Hello, World!
~~~

Đây **không phải JavaScript/Python**, không phải script engine, không phải cú pháp top-level statement tùy ý. `void main()` là **một method**, còn compiler tự tạo **lớp bao ngoài ngầm định** để method đó thuộc về một class Java.

### Hai kiểu mở đầu đều hợp lệ

| Yêu cầu | Cách bắt đầu phù hợp |
|---|---|
| Kiểm tra thuật toán nhanh, một file | Compact source file và `void main()` |
| Người học mới tập vòng lặp/list | Compact source file, helper methods dần xuất hiện |
| CLI nhỏ chạy ở JDK 25+ | Compact file hoặc explicit class tùy scope |
| Ứng dụng có package, nhiều modules và tests | Explicit **named class** |
| Public library/API tái sử dụng từ class khác | Named class có contract rõ |
| Bắt buộc chạy Java 21/23 **không preview** | Named class + classic `public static main` |

**Nguyên tắc:** Một nguồn Java gọn là **điểm bắt đầu**, không phải khuôn ép mọi chương trình phải nằm trong một file mãi mãi.

## 3. Bản đồ phiên bản và tính năng được hỗ trợ

| Phiên bản | Tên/cấp độ ở bản đó | Cơ chế I/O trong chương trình gọn | Cách áp dụng |
|---|---|---|---|
| **Java 21** | JEP 445 — **Unnamed Classes and Instance Main Methods**, preview | Không coi `IO.println` hiện hành là API chuẩn của 21 | Chỉ dùng để nghiên cứu lịch sử; muốn code ổn định dùng classic main |
| **Java 22** | JEP 463 — **Implicitly Declared Classes and Instance Main Methods**, second preview | API/convenience thay đổi theo preview | Không giữ source/binary preview như API final |
| **Java 23** | JEP 477 — **Third Preview** | `java.io.IO` và `println(...)` tự import tĩnh trong implicit class | Dùng đúng JDK 23 + preview để nghiên cứu, **không áp nguyên cú pháp lên JDK 25+** |
| **Java 24** | JEP 495 — **Simple Source Files and Instance Main Methods**, fourth preview | Vẫn dùng `java.io.IO` và `println(...)` tự động theo preview | Chỉ là bản preview trước final |
| **Java 25** | **JEP 512 — Compact Source Files and Instance Main Methods, FINAL** | **`java.lang.IO`**; gọi `IO.println(...)` tường minh | **Ưu tiên cho code JDK 25+**, không preview |
| **Java 26–27** | Tính năng final vẫn còn | `java.lang.IO` tiếp tục được hỗ trợ | Theo JLS/API chuẩn của bản JDK đang chạy |

Mốc này cho thấy **không thể dạy nguyên ví dụ JDK 23 preview rồi gắn nhãn “Java hiện đại”**: cách gọi I/O đã thay đổi.

### Khi nào vẫn cần quan tâm Java 23?

- Khi đọc source bài học `JEP 477` và muốn hiểu ý tưởng khởi nguồn.
- Khi review code đang dùng `println(...)`/`readln(...)` ngầm trên JDK 23 preview và cần nâng lên JDK 25+.
- Khi xây migration guide mà phải phân biệt **source preview** và **API final**.
- Khi cùng học các tính năng Java 23 đã final khác, ví dụ **Javadoc Markdown (JEP 467)**, vốn không yêu cầu preview.

**Không dùng `--enable-preview` cho JDK 25+ chỉ vì một bài Java 23 cũ có flag đó**. Preview flags phục vụ các preview features **thuộc chính phiên bản compiler/runtime tương ứng**.

## 4. Compact source file thực chất là gì?

Trong Java, method không tồn tại bên ngoài mọi class. Khi compiler thấy một compilation unit có **methods/fields không đặt trong một explicit class declaration** theo cú pháp compact, nó tạo một **implicitly declared class** chứa các members đó.

~~~mermaid
flowchart LR
    A["CompactScores.java"] --> B["Field scores"]
    A --> C["Method eligible()"]
    A --> D["Instance void main()"]
    B --> E["Implicitly declared class"]
    C --> E
    D --> E
    E --> F["JVM launch main()"]
~~~

Theo Java SE 25/JLS, class ngầm được khai báo có đặc điểm:

- Là **top-level final class** trong **unnamed package**.
- Thừa kế `java.lang.Object`, không implement interface nào.
- Có **default constructor không tham số**, không khai báo constructor khác trong compact source.
- Có các fields/methods và các thành phần được khai báo trong compact file như những **members của class**.
- **Không thể được tham chiếu trong Java source bằng tên của class đó**, dù compiler/launcher có thể dùng tên dựa trên filename làm **implementation detail**.
- Phải có **launchable `main` method** để thực hiện vai trò chương trình.
- Có thể dùng `this` trong instance methods và fields, giống instance members trong explicit class.

### Một biến ở đầu file là field, không phải biến global

~~~java
int counter = 0;

void increase() {
    counter++;
}

void main() {
    increase();
    IO.println(counter);
}
~~~

Tệp `Counter.java` trên JDK 25+ có một **instance field `counter`**, một instance method `increase` và instance `main`; nó không tạo một global variable độc lập khỏi object.

**Không suy ra mọi file Java có thể bỏ `class` hoặc `package` tùy ý.** Cú pháp compact dành cho một compilation unit kiểu riêng, và class ngầm sống ở **unnamed package**. Khi cần named package/module, sử dụng explicit class.

## 5. Entry point linh hoạt: chọn main nào?

Từ Java 25, Java launcher hỗ trợ **instance main** cả trong compact source file lẫn explicit named class.

Các hình thức có thể launch nếu method trả `void` và có access phù hợp:

~~~java
void main() {
    IO.println("No arguments");
}
~~~

~~~java
void main(String[] args) {
    IO.println("Args count=" + args.length);
}
~~~

Trong một explicit class còn có:

~~~java
public static void main(String[] args) {
    System.out.println("Classic entry point");
}
~~~

### Quy tắc quan trọng

1. Ứng viên `main` có **một tham số `String[]`/`String...`** được ưu tiên hơn ứng viên **không tham số**.
2. Sau khi chọn method, nếu nó là `static` thì gọi trực tiếp.
3. Nếu là **instance main**, launcher **tạo object** qua constructor không tham số hợp lệ rồi gọi method trên object đó.
4. Access `public`, `protected` hoặc **package-private** có thể dùng; `private main` **không phải launch candidate**.
5. Kết quả phải là `void`, không phải `int` hay `String`; method có thể có `throws` clause.
6. Không có ứng viên `main` hợp lệ hoặc không thể tạo instance khi cần thì launch thất bại.

### Thí nghiệm thứ tự chọn overload

File `MainChoice.java`:

~~~java
void main() {
    IO.println("no-arg");
}

void main(String[] args) {
    IO.println("array-length=" + args.length);
}
~~~

Chạy:

~~~shell
java MainChoice.java
java MainChoice.java x y
~~~

Kết quả lần lượt:

~~~text
array-length=0
array-length=2
~~~

**Không phải lỗi:** Có thể có cả hai overload; **`main(String[])` luôn được ưu tiên** ngay cả khi người dùng không truyền argument. Chỉ khi không có candidate dạng `String[]`, launcher mới xét `main()`.

## 6. I/O: khác biệt preview Java 23 và Java 25 final

Đây là **bẫy nâng cấp quan trọng nhất** cho chương trình gọn.

### Java 23/24 preview — chỉ để hiểu lịch sử

Ví dụ trong hướng dẫn JDK 23 từng dùng:

~~~java
void main() {
    println("Hello");
}
~~~

Tại thời điểm **JEP 477**:

- Hệ thống có helper **`java.io.IO`** ở trạng thái đi kèm preview.
- Compact/implicit class có **implicit static import** những helper methods, nên gọi `println(...)` không có qualifier.
- Đây **không phải contract final của Java 25+**.

### Java 25+ final — cách viết nên dùng

~~~java
void main() {
    IO.println("Hello");
}
~~~

Từ **JEP 512**:

- API `IO` được chuyển sang **`java.lang.IO`**, là public final class chuẩn từ Java 25.
- `java.lang` được import ngầm trong mọi Java source file, kể cả **named classes**, nên viết `IO.println(...)` không cần `import java.lang.IO;`.
- Các **static methods** `println`, `print`, `readln` **không còn tự import** riêng cho compact source files.
- Nếu nhất định muốn gọi `println(...)` trực tiếp, phải **tự khai báo `import static java.lang.IO.println;`** hoặc dùng cơ chế static import thường khác, không được dựa vào preview convenience.
- Implementation hiện hành dựa trên `System.out`/`System.in`, thay vì cách triển khai qua `java.io.Console` ở preview.

### Một bảng migration

| Source preview cũ | Java 25–27 nên dùng |
|---|---|
| `println("Hi");` không import | `IO.println("Hi");` |
| `print("Name: ");` không import | `IO.print("Name: ");` |
| `readln("Name: ");` không import | `IO.readln("Name: ");` |
| `java.io.IO` (preview) | **`java.lang.IO`** (final) |
| `--enable-preview` cho compact files | **Không cần** ở JDK 25+ |

Với code hướng tới **Java 21/23 ổn định**, phương án tương thích rộng hơn vẫn là `System.out.println(...)` và `BufferedReader`/`Scanner` phù hợp. **`java.lang.IO` chỉ tồn tại từ Java 25**, không thể gọi trong source có `--release 21` hoặc `--release 23`.

### Một ví dụ tương tác nhỏ

Tệp `Greet.java` trên JDK 25+:

~~~java
void main() {
    String name = IO.readln("Your name: ");
    if (name == null || name.isBlank()) {
        IO.println("Hello, guest!");
        return;
    }
    IO.println("Hello, " + name.strip() + "!");
}
~~~

`readln(String)` đọc từ `System.in`, trả **`null` khi EOF**. Không giả định terminal luôn tương tác (CI, container có thể không có input). **Không dùng `readln` để thu thập bí mật** và in ra log; nếu ứng dụng cần mật khẩu, dùng API/phương thức phù hợp môi trường và threat model.

Đặc biệt, Javadoc `java.lang.IO` cảnh báo: **sau khi gọi `readln` lần đầu, trộn lẫn tiếp tục đọc `System.in` bằng API khác có hành vi không được đặc tả**. Chọn **một cách đọc stdin nhất quán** trong mỗi chương trình thay vì đan xen `Scanner`/`BufferedReader`/`IO.readln` tùy tiện.

## 7. Automatic import từ java.base: tiện lúc nhỏ, phải hiểu khi chuyển đổi

Trong compact source file final, Java tự import on demand **các public top-level classes/interfaces thuộc packages được module `java.base` export**. Nó tương đương về phạm vi tên với việc có:

~~~java
import module java.base;
~~~

ở đầu compact file.

Ví dụ bạn có thể dùng những tên sau mà **không tự viết imports**:

| Simple name | Package | Vì sao dùng được trong compact file? |
|---|---|---|
| `List` | `java.util` | `java.base` export |
| `Map` | `java.util` | `java.base` export |
| `Stream` | `java.util.stream` | `java.base` export |
| `Collectors` | `java.util.stream` | `java.base` export |
| `Function` | `java.util.function` | `java.base` export |
| `Path` | `java.nio.file` | `java.base` export |
| `Duration` | `java.time` | `java.base` export |

`java.lang` vẫn được import ngầm trong **mọi** Java compilation unit; đừng nhầm cơ chế chung đó với **module import tự động riêng cho compact source files**.

### Minh họa không cần imports

~~~java
void main() {
    List<String> items = List.of("a", "b", "a");

    Map<String, Long> counts = items.stream()
            .collect(Collectors.groupingBy(
                    Function.identity(),
                    Collectors.counting()));

    IO.println(counts);
}
~~~

Trong named class, `List`/`Map`/`Collectors`/`Function` **không tự xuất hiện** chỉ vì class nằm ở cùng JDK. Cần imports cụ thể hoặc `import module java.base;` (final từ JDK 25, JEP 511).

### Vì sao nên bổ sung explicit imports khi chuyển sang lớp có tên?

- Giảm tên nhập nhằng khi nhiều packages/modules có public types trùng simple name.
- Làm dependencies source dễ đọc trong code review.
- Giúp code có thể target **Java 21/23 stable** nếu các API còn lại cho phép.
- Không dựa vào automatic module import vốn chỉ áp dụng cho compact source file.

**Không hiểu automatic imports là tự tải toàn bộ JDK classes lúc runtime.** `import` chỉ là **quy tắc name resolution trong compilation**, không tự tạo tất cả objects hay gọi static initializers.

## 8. Bài toán end-to-end: báo cáo điểm đầu vào

Chúng ta xây một công cụ nhỏ nhận **một ngưỡng điểm tối thiểu** từ dòng lệnh và lọc dữ liệu mẫu:

~~~text
scores = [12, 18, 20]

Không truyền threshold:
  eligible=[12, 18, 20]
  total=50

Truyền threshold=18:
  eligible=[18, 20]
  total=38

Truyền threshold=21:
  eligible=[]
  total=0
~~~

Công cụ nhỏ phù hợp compact source file. Nhưng khi có yêu cầu **đóng gói, kiểm thử helper method, dùng lại trong application khác**, ta chuyển **cùng logic** sang named class.

~~~mermaid
flowchart TD
    A["Stage A: CompactScores.java<br/>implicit class, instance main"] --> B["Stage B: CompactScores.java<br/>explicit named class, instance main"]
    B --> C["Stage C: demo.scores.ScoreReport<br/>named package + static main"]
    C --> D["Stage D: ScoreReportTest<br/>API riêng, smoke test"]
    D --> E["Stage E: executable JAR<br/>build + test"]
    A --> F["Tập trung vào một file và thuật toán"]
    B --> G["Tên type, imports, access modifiers"]
    C --> H["Tương thích Java21/23 stable"]
    D --> I["Tái sử dụng và validation"]
    E --> J["Phát hành có kiểm soát"]
~~~

**Mục tiêu chuyển đổi:** Với ngưỡng 18, mọi stage đều cho **`eligible=[18, 20]`** và **`total=38`**. Mỗi bước thêm cấu trúc tổ chức code, **không thay đổi nghiệp vụ**.

## 9. Stage A: chương trình gọn hoàn chỉnh trên JDK 25+

Tạo **`CompactScores.java`**:

~~~java
// Java 25+ final compact source file.
// Không có package, import, class hoặc static main.

List<Integer> scores = List.of(12, 18, 20);

List<Integer> eligible(int minimum) {
    return scores.stream()
            .filter(score -> score >= minimum)
            .toList();
}

void main(String[] args) {
    if (args.length > 1) {
        throw new IllegalArgumentException(
                "Usage: java CompactScores.java [minimum]");
    }

    int minimum = args.length == 0
            ? 0
            : Integer.parseInt(args[0]);

    List<Integer> selected = eligible(minimum);
    int total = selected.stream()
            .mapToInt(Integer::intValue)
            .sum();

    IO.println("eligible=" + selected);
    IO.println("total=" + total);
}
~~~

**Đây là file Java hoàn chỉnh:** compiler tạo implicit class bao các members. Biến `scores` là **instance field**, `eligible` là **instance method**, `main` là **instance method**.

### Chạy trực tiếp từ source

~~~shell
java --version
javac --version

# JDK 25+:
java CompactScores.java
java CompactScores.java 18
java CompactScores.java 21
~~~

Ba lần chạy dự kiến:

~~~text
eligible=[12, 18, 20]
total=50
~~~

~~~text
eligible=[18, 20]
total=38
~~~

~~~text
eligible=[]
total=0
~~~

**Không cần `--enable-preview`**. `List` được tự động import qua `java.base` trong compact source; `IO` đến từ `java.lang` (JDK 25+).

### Truyền input lỗi

~~~shell
java CompactScores.java wrong
java CompactScores.java 1 2
~~~

Kỳ vọng: chương trình **trả nonzero** vì `NumberFormatException` hoặc `IllegalArgumentException`. Khi chuyển sang CLI sản phẩm cần thêm exit-code convention và hướng dẫn usage, không chỉ trông chờ stack trace.

### Biên dịch thành class rồi chạy

~~~shell
javac --release 25 -encoding UTF-8 CompactScores.java
java CompactScores 18
~~~

Theo hướng dẫn Oracle JDK 25, compiler/launcher **có thể đặt tên class file theo basename** `CompactScores` và `java CompactScores` chạy được như ví dụ. Nhưng đó **không có nghĩa** source code khác có thể viết `new CompactScores()` để khởi tạo implicit class: **tên đó không được phép tham chiếu trực tiếp trong Java source**.

Đối với file thực hành một lần, `java CompactScores.java` gọn hơn. Khi cần artifact ổn định, package và public API, hãy chuyển sang explicit class.

## 10. Stage B: bao method/field trong một lớp có tên

Giữ cùng **tên file `CompactScores.java`**, nhưng thay nội dung bằng:

~~~java
import java.util.List;

public final class CompactScores {
    private final List<Integer> scores = List.of(12, 18, 20);

    private List<Integer> eligible(int minimum) {
        return scores.stream()
                .filter(score -> score >= minimum)
                .toList();
    }

    // Instance main được hỗ trợ chính thức từ JDK 25.
    void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException(
                    "Usage: java CompactScores [minimum]");
        }

        int minimum = args.length == 0
                ? 0
                : Integer.parseInt(args[0]);

        List<Integer> selected = eligible(minimum);
        int total = selected.stream()
                .mapToInt(Integer::intValue)
                .sum();

        IO.println("eligible=" + selected);
        IO.println("total=" + total);
    }
}
~~~

### Những thay đổi so với Stage A

| Trước: compact file | Sau: named class |
|---|---|
| Không có `class` trong source | `public final class CompactScores` |
| Compiler tự tạo implicit class | Type được khai báo tường minh, **có tên** |
| `List` tự imported qua `java.base` | **`import java.util.List;`** được bổ sung |
| `scores` là instance field với default access | `private final`, rõ encapsulation |
| `eligible` package-private | `private` (hoặc API access khác nếu test/reuse cần) |
| `void main(String[] args)` instance | **Giữ nguyên** được trên JDK 25+ |
| `IO.println` | **Giữ nguyên** do `IO` trong `java.lang` ở JDK 25+ |
| Không thể tham chiếu implicit class theo tên | Có thể gọi `new CompactScores()` nếu constructor accessible |

**Đây là đường nâng cấp ít đổi code nhất trên JDK 25–27.** Không cần ép tất cả methods thành `static` khi biến source file thành một explicit class, vì **instance main đã là feature final**.

### Chạy và kiểm kết quả

~~~shell
javac --release 25 -encoding UTF-8 CompactScores.java
java CompactScores 18
~~~

Kỳ vọng:

~~~text
eligible=[18, 20]
total=38
~~~

### Lỗi nếu quên import java.util.List

Nếu chỉ đặt:

~~~java
public final class CompactScores {
    List<Integer> scores = List.of(12, 18, 20);
}
~~~

compiler sẽ báo **cannot find symbol: List** trong regular named source file, vì **automatic import của cả module `java.base` chỉ dành cho compact source file**, không áp dụng cho mọi file Java. Named class vẫn nhận `java.lang.*` mặc định, nhưng **không nhận `java.util.*`** mặc định.

Cách sửa là `import java.util.List;` hoặc FQN `java.util.List`. Khi code có nhiều package liên quan, có thể dùng `import module java.base;` trên JDK 25+, nhưng **explicit imports** thường dễ review hơn và vẫn có thể dùng cho Java 21/23 stable.

## 11. Khi nào chỉ chuyển sang lớp có tên là đủ?

Stage B hợp lý khi:

- Có một vài helper methods và fields cần đặt private.
- Muốn tạo object, trích xuất interface/reusable class và test logic.
- Chỉ triển khai **JDK 25 trở lên**, không cần runtime floor cũ.
- Chưa cần named package hoặc nhiều modules.

Tuy nhiên, nếu code cần chạy trên JDK **21/23 không preview**, **instance main** và `java.lang.IO` không có hợp đồng ổn định tương đương trên các release đó. Hãy chuyển tiếp sang **Stage C** với `public static void main(String[] args)` và `System.out.println(...)`, đồng thời chọn compiler `--release` phù hợp.

### Bắt buộc phân biệt “tên class” với “package”

Có `public class CompactScores` **chưa tự tạo named package**. Nếu không có `package ...;`, class vẫn nằm trong **unnamed package**. Nó đã có tên để Java source có thể tham chiếu trong phạm vi cho phép, nhưng code từ **named packages** không thể import type thuộc unnamed package như một API thư viện thông thường.

Khi dự án cần phân tầng, test có packages, module descriptors hoặc build tools, nên chuyển sang:

~~~java
package demo.scores;

public final class ScoreReport {
    // ...
}
~~~

và đặt file đúng đường dẫn `src/main/java/demo/scores/ScoreReport.java`.

## 12. Stage C: lớp có tên, named package và main tương thích Java 21/23

Khi chuyển chương trình từ ví dụ học tập thành thành phần có thể tích hợp, ta nên có **package tường minh**, **API có thể kiểm thử** và **entry point không phụ thuộc preview của JDK 23**.

Cây thư mục:

~~~text
score-report/
├── src/
│   ├── main/
│   │   └── java/
│   │       └── demo/
│   │           └── scores/
│   │               └── ScoreReport.java
│   └── test/
│       └── java/
│           └── demo/
│               └── scores/
│                   └── ScoreReportTest.java
└── build/                          # Tạo ra khi build, không commit
    ├── classes/
    │   ├── main/
    │   └── test/
    └── score-report.jar
~~~

### File src/main/java/demo/scores/ScoreReport.java

~~~java
package demo.scores;

import java.util.List;

/** Tạo báo cáo điểm từ một tập dữ liệu cố định. */
public final class ScoreReport {

    private final List<Integer> scores;

    public ScoreReport(List<Integer> scores) {
        this.scores = List.copyOf(scores);
    }

    /** Các điểm không nhỏ hơn ngưỡng cho trước. */
    public List<Integer> eligible(int minimum) {
        return scores.stream()
                .filter(score -> score >= minimum)
                .toList();
    }

    /** Tổng các điểm vượt qua ngưỡng. */
    public int total(int minimum) {
        return eligible(minimum).stream()
                .mapToInt(Integer::intValue)
                .sum();
    }

    /** Entry point ổn định từ các bản Java trước JDK 21. */
    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException(
                    "Usage: ScoreReport [minimum]");
        }

        int minimum = args.length == 0
                ? 0
                : Integer.parseInt(args[0]);

        ScoreReport report =
                new ScoreReport(List.of(12, 18, 20));

        System.out.println("eligible=" + report.eligible(minimum));
        System.out.println("total=" + report.total(minimum));
    }
}
~~~

### Những thay đổi có chủ đích

1. **`package demo.scores;`**: tạo namespace có thể import từ package khác; file đặt đúng cây thư mục.
2. **`import java.util.List;`**: không còn phụ thuộc automatic import dành cho compact files.
3. **`public final class ScoreReport`**: type có tên/canonical name, có thể được tham chiếu từ Java source khác.
4. **Constructor nhận `List<Integer>`**: không còn hard-code toàn bộ dữ liệu trong instance field initializer; cho phép tests truyền fixtures khác.
5. **`List.copyOf(scores)`**: tránh code bên ngoài sửa danh sách nguồn sau khi truyền; lưu ý đây là shallow snapshot và không nhận `null` elements.
6. **`eligible` và `total` là instance methods**: nghiệp vụ có thể dùng/tái sử dụng mà không chạy CLI.
7. **`public static void main(String[] args)`**: tương thích với launcher của **JDK 21/23 stable**, không cần instance-main preview.
8. **`System.out.println(...)`**: có mặt trên JDK 21/23, không gọi `java.lang.IO` chỉ có từ JDK 25.
9. **`String[] args`**: tiếp nhận input từ command line theo contract thông dụng, dễ tích hợp build tools.
10. **`final` class**: ngăn kế thừa ngoài ý muốn trong ví dụ; ứng dụng thật chỉ giữ `final` nếu thiết kế không cần extension.

### Biên dịch và chạy ở compatibility floor Java 21

Từ thư mục gốc `score-report/`:

~~~shell
java --version
javac --version

mkdir -p build/classes/main build/classes/test

javac --release 21 -encoding UTF-8 \
  -d build/classes/main \
  src/main/java/demo/scores/ScoreReport.java

java -cp build/classes/main demo.scores.ScoreReport 18
~~~

Lệnh trên viết cách nối dòng của **Bash**; trên **PowerShell** (tạo thư mục trước khi biên dịch):

~~~powershell
New-Item -ItemType Directory -Force -Path "build/classes/main","build/classes/test" | Out-Null
javac --release 21 -encoding UTF-8 -d build/classes/main src/main/java/demo/scores/ScoreReport.java
java -cp build/classes/main demo.scores.ScoreReport 18
~~~

**Chuẩn bị output:** `javac -d` có thể tạo subdirectories cho package khi output root đã tồn tại; vì vậy các lệnh phía trên chủ động tạo `build/classes/main` và `build/classes/test` để dùng được ngay trên một workspace mới.

Kết quả:

~~~text
eligible=[18, 20]
total=38
~~~

**Tại sao `--release 21`?** Mã sử dụng những API đã ổn định ở Java 21, nên không cần ép môi trường chạy lên Java 25. Nếu hợp đồng sản phẩm là **Java 23 tối thiểu**, có thể dùng `--release 23` với cùng code. `--release` khóa cú pháp, classfile target và API nền tảng; nó **không cài đặt hay chạy JVM của target release**.

## 13. Stage D: smoke test độc lập không cần JUnit

Tạo file **`src/test/java/demo/scores/ScoreReportTest.java`**:

~~~java
package demo.scores;

import java.util.List;

public final class ScoreReportTest {

    private static void checkEquals(
            Object expected, Object actual, String caseName) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    caseName + ": expected=" + expected
                            + ", actual=" + actual);
        }
    }

    public static void main(String[] args) {
        ScoreReport report =
                new ScoreReport(List.of(12, 18, 20));

        checkEquals(
                List.of(12, 18, 20),
                report.eligible(0),
                "no threshold");

        checkEquals(
                List.of(18, 20),
                report.eligible(18),
                "threshold 18");

        checkEquals(38, report.total(18), "total 18");

        checkEquals(
                List.of(),
                report.eligible(21),
                "threshold 21");

        checkEquals(0, report.total(21), "empty total");

        System.out.println("ALL TESTS PASSED");
    }
}
~~~

Biên dịch và chạy:

~~~shell
# Sau khi đã build main:
javac --release 21 -encoding UTF-8 \
  -cp build/classes/main \
  -d build/classes/test \
  src/test/java/demo/scores/ScoreReportTest.java

java -cp "build/classes/test:build/classes/main" \
  demo.scores.ScoreReportTest
~~~

Trên Windows PowerShell, dấu phân tách classpath là **`;`**:

~~~powershell
javac --release 21 -encoding UTF-8 -cp build/classes/main -d build/classes/test src/test/java/demo/scores/ScoreReportTest.java
java -cp "build/classes/test;build/classes/main" demo.scores.ScoreReportTest
~~~

Kết quả mong đợi:

~~~text
ALL TESTS PASSED
~~~

### Vì sao Stage D tốt hơn chỉ chạy main?

- Test truyền **cùng dữ liệu mẫu** nhưng kiểm các ngưỡng khác nhau, không cần khởi động nhiều JVM CLI.
- Test trực tiếp **business logic** (`eligible`, `total`) mà không parse stdout.
- Có ca **empty result**, giúp kiểm trường hợp không phần tử nào đạt threshold.
- `checkEquals` ném `AssertionError` chủ động, không bị vô hiệu hóa khi Java `assert` mặc định tắt (`-ea` mới bật `assert`).
- Không phụ thuộc mạng, stdin, đồng hồ hệ thống hoặc thread scheduling: kết quả **deterministic**.

**Giới hạn:** Đây là smoke test giáo dục, không thay thế JUnit/CI integration suite của sản phẩm. Nếu sản phẩm xử lý điểm ngoài khoảng hợp lệ, dữ liệu null, tràn số `int`, hoặc dữ liệu người dùng lớn, cần thêm validation và kiểm thử tương ứng.

## 14. Stage E: đóng executable JAR với class có tên

Sau khi biên dịch Stage C, có thể đóng artifact:

~~~shell
# Bash hoặc PowerShell, khi thư mục build/ tồn tại:
jar --create --file build/score-report.jar \
  --main-class demo.scores.ScoreReport \
  -C build/classes/main .
~~~

PowerShell một dòng:

~~~powershell
jar --create --file build/score-report.jar --main-class demo.scores.ScoreReport -C build/classes/main .
~~~

Xác minh:

~~~shell
jar --list --file build/score-report.jar
java -jar build/score-report.jar 18
~~~

Trong JAR phải có:

~~~text
META-INF/MANIFEST.MF
demo/scores/ScoreReport.class
~~~

Và **không cần** chứa `demo/scores/ScoreReportTest.class`. Khi dùng `-C build/classes/main .`, test classes đã ở output directory riêng nên không lọt vào artifact.

Kết quả chạy JAR:

~~~text
eligible=[18, 20]
total=38
~~~

**Không giả định `javac` tự tạo executable JAR**: `javac` sinh classfiles, `jar --create --main-class` mới tạo archive/manifest. Nếu muốn tích hợp nhiều dependencies hoặc mã nguồn sinh ra, chọn Maven/Gradle với packaging/reproducibility rõ ràng.

### Có thể đóng JAR trực tiếp từ compact source không?

Compact source vẫn là Java source và compiler có thể tạo class file, nhưng **tên class ngầm không được tham chiếu trong Java source theo cách thông thường**. Nếu mục tiêu là phát hành thành thư viện reusable hoặc API chính thức, hãy **chuyển sang explicit named class** trước, thay vì dựa vào tên class ngầm được implementation chọn để thiết kế artifact lâu dài.

## 15. Source-file mode, javac và Java launcher khác nhau

| Cách chạy | Ví dụ | Đặc điểm |
|---|---|---|
| **Source-file launch** | `java CompactScores.java 18` | Launcher biên dịch source rồi chạy trực tiếp |
| **Biên dịch rõ ràng** | `javac --release 25 CompactScores.java` | Sinh class file để chạy tiếp |
| **Class launch** | `java CompactScores 18` | Dùng class đã được compile |
| **Named package class launch** | `java -cp build/classes/main demo.scores.ScoreReport 18` | Classpath + canonical name |
| **Executable JAR** | `java -jar build/score-report.jar 18` | Artifact có manifest/entry point |

### Không đồng nhất file extension với API contract

Với `java File.java`, Java launcher nhận **một file source** và dùng source-file mode. Với `java demo.scores.ScoreReport`, launcher nhận **fully qualified class name** và tìm class trong classpath/module path.

Trong JDK hiện đại, source-file mode đã tiếp tục được cải tiến (bao gồm **multi-file source-code programs**). Tuy nhiên, điều đó **không tự thay thế** quy trình packaging và quản lý dependencies: ứng dụng có lifecycle/deployments cần một build có thể tái tạo.

### File gọn không phải “script chạy qua interpreter”

`java CompactScores.java` vẫn sử dụng **Java compiler** trong quy trình launcher; nó không biên dịch từng dòng theo lối interpreter. Lỗi type checking vẫn là lỗi compile, ví dụ gọi một method không tồn tại hoặc gán type sai.

**Không suy từ việc không có class declaration rằng JVM có top-level functions**: methods/fields thực chất nằm trong **implicitly declared class**.

## 16. Giới hạn của compact source files trong thiết kế lớn

| Nhu cầu | Compact source file | Explicit named class |
|---|---|---|
| Một chương trình nhỏ chạy một lần | Rất phù hợp | Cũng được, thêm nghi thức |
| Một vài instance fields/helper methods | Có | Có |
| Reuse type từ named package khác | **Không phù hợp**; implicit class không có canonical source name sử dụng được | Phù hợp |
| Đặt source trong named package | Không phải cấu trúc compact | Có với `package ...;` |
| Khai báo public API | Không phải mục tiêu | Có |
| Constructor có tham số | Không cho implicit class khai báo constructor tùy ý | Có |
| Interface inheritance/extends tùy chỉnh | Không áp dụng cho implicit class | Có |
| `module-info.java` và JPMS public boundary | Không phải mục tiêu | Có |
| Unit tests trực tiếp tạo object | Không thể `new` implicit class bằng tên Java source | Có |
| CLI có nhiều commands, layers, dependencies | Cần cân nhắc chuyển đổi | Dễ tổ chức hơn |
| Runtime Java 21/23 không preview | **Không dùng dạng compact final của Java 25** | Classic main phù hợp |

### Tại sao không nên “giả lập” tên implicit class?

Compiler JDK 25 có thể đặt tên class ngầm dựa trên basename của tệp source, nhưng **đó là lựa chọn host/tooling**. Bản thân Java source không có declaration cho tên đó, nên không thể dùng nó như contract `public API`.

Nếu bạn bắt đầu muốn:

- viết `new CompactScores()` từ source khác;
- khai báo constructor có tham số;
- áp dụng interface vào type;
- import từ một named package khác;
- mock/test method theo type được import;
- dùng `ServiceLoader` hoặc mô hình module hoá;

thì **nên chuyển sang named class** thay vì tìm workaround phụ thuộc implementation detail.

## 17. Tư duy “mở rộng dần”: từng yêu cầu dẫn đến cấu trúc mới

~~~mermaid
flowchart TD
    A["Bài toán nhỏ với một lệnh main"] --> B{"Có helper/field?"}
    B -->|"Có"| C["Thêm instance methods/fields<br/>vào compact file"]
    B -->|"Không"| D["Giữ compact file"]
    C --> E{"Cần type có tên để reuse/test?"}
    E -->|"Chưa"| D
    E -->|"Có"| F["Bao trong explicit named class<br/>bổ sung imports"]
    F --> G{"Cần JDK < 25 ổn định?"}
    G -->|"Có"| H["public static main + API tương thích<br/>--release theo runtime floor"]
    G -->|"Không"| I["Có thể giữ instance main"]
    H --> J["Tách package/service/tests/JAR"]
    I --> J
    J --> K["CI, compatibility, dependencies"]
~~~

### Một “mốc chuyển đổi” có thể quan sát

| Khi xuất hiện nhu cầu | Hành động |
|---|---|
| Cần dữ liệu thay vì hard-code | Tạo method/constructor nhận input |
| Phép tính phải gọi được từ test | Tách tính toán khỏi `main` |
| Có nhiều file Java | Đặt package, dùng build tool thích hợp |
| Có nhiều người phát triển | Named class/API, README, tests |
| Cần chạy trên Java 21/23 | Không dùng source syntax/API chỉ final từ Java 25 |
| Cần phát hành binary | Build classfiles/JAR, test runtime floor |
| Có secrets, file uploads, I/O lớn | Thêm validation, giới hạn tài nguyên, phân quyền |
| Cần logging/metrics/retry | Tách presentation với business logic, kiểm thử riêng |

Bài toán “nhỏ → lớn” không chỉ là thêm các dấu ngoặc nhọn `class { ... }`. Chuyển đổi tốt còn làm rõ **namespace, API contract, dữ liệu đầu vào, runtime compatibility và testability**.

## 18. Các lỗi chuyển đổi điển hình

### 18.1. Quên imports khi bỏ compact syntax

~~~java
public class Broken {
    List<String> names = List.of("a", "b");
}
~~~

Compiler có thể báo `cannot find symbol: List`. Vì file đã là **regular compilation unit**, nó không tự import tất cả exported packages từ `java.base`. Sửa bằng:

~~~java
import java.util.List;

public class Fixed {
    List<String> names = List.of("a", "b");
}
~~~

Đây là **hai file riêng** nếu dùng hai public classes; không chép cả hai vào cùng một file `.java`.

### 18.2. Dùng IO.println trên target Java 21/23

~~~java
public class BrokenOldTarget {
    public static void main(String[] args) {
        IO.println("Hello"); // java.lang.IO chỉ có từ 25
    }
}
~~~

Nếu compile `--release 21` hoặc `--release 23`, compiler phải từ chối: `java.lang.IO` chưa tồn tại ở target. Dùng:

~~~java
public class FixedOldTarget {
    public static void main(String[] args) {
        System.out.println("Hello");
    }
}
~~~

**Đừng “sửa” bằng cách bỏ `--release` rồi để compiler JDK 27 biên dịch Java 27 API trong classfile target cũ:** phải dùng mức API thấp nhất của runtime thực sự hỗ trợ.

### 18.3. Giữ println không qualifier từ preview

~~~java
void main() {
    println("Hello"); // Java 25 final: không tự import static IO.println
}
~~~

Sửa:

~~~java
void main() {
    IO.println("Hello");
}
~~~

Hoặc import static tường minh từ **`java.lang.IO`**, nhưng với ví dụ cho người học `IO.println` rõ ràng hơn.

### 18.4. Quên chuyển static main khi target thấp hơn 25

~~~java
// Instance main được final ở Java 25,
// nhưng không phải một entry point ổn định trên Java 21/23:
public class BrokenCompatibility {
    void main() {
        System.out.println("Demo");
    }
}
~~~

Giải pháp để hỗ trợ Java 21/23 stable:

~~~java
public class StableCompatibility {
    public static void main(String[] args) {
        System.out.println("Demo");
    }
}
~~~

**Về compile vs launch:** Một method `void main()` ở Java 21 có thể được compiler chấp nhận như một method bình thường trong explicit class, nhưng **launcher Java 21 sẽ không chọn nó làm entry point**. Đây là vấn đề **launch protocol**, không nhất thiết là cú pháp method.

### 18.5. Thêm package statement vào compact file

Không thể vừa giữ một file chứa methods đứng ngoài mọi explicit class vừa coi nó như class trong **named package** bình thường. Khi cần `package demo.scores;`, hãy **đặt methods/fields trong class có tên**, đúng như Stage C.

### 18.6. Cố dùng new với implicit class

~~~java
// Không có source-level type declaration "CompactScores"
// chỉ vì file compact tên CompactScores.java:
CompactScores report = new CompactScores();
~~~

Dù có thể nhìn thấy file `CompactScores.class` sau khi compile, implicit class **không được tham chiếu bằng tên trong Java source**. Chuyển sang explicit named class để có constructor/API.

## 19. Kiểm thử đặc biệt cho phiên bản và launch protocol

### 19.1. Các ca thành công

| Source | Compiler/runtime | Kỳ vọng |
|---|---|---|
| `CompactScores.java` (compact) | JDK 25, `java CompactScores.java 18` | `eligible=[18, 20]`, `total=38` |
| `CompactScores.java` (compact) | JDK 27, source-file mode | Cùng kết quả |
| `CompactScores.java` (explicit named + instance main) | JDK 25+ | Compile/run không preview |
| `ScoreReport.java` (named + static main) | Compiler JDK 25/27, `--release 21` | Compile thành công |
| `ScoreReportTest.java` | Runtime Java 21+ phù hợp | `ALL TESTS PASSED` |
| `score-report.jar` | Runtime Java 21+ phù hợp | Chạy được nếu dependencies tương thích |

### 19.2. Các ca thất bại dự kiến

| Source/command | Kỳ vọng | Giải thích |
|---|---|---|
| Compact source `--release 21` không preview | Compiler từ chối | Syntax final chỉ từ Java 25 |
| Compact source `--release 23` không preview | Compiler từ chối | Java 23 chỉ preview JEP 477 |
| Named file dùng `IO.println` với `--release 21` | Compile fail | `java.lang.IO` từ 25 |
| File explicit class quên `import List` | Compile fail | Không còn automatic import java.base |
| `java CompactScores.java abc` | Runtime nonzero | Integer input không hợp lệ |
| `java CompactScores.java 1 2` | Runtime nonzero | Quá nhiều arguments |
| `private void main()` là entry point duy nhất | Launch fail | Private không phải launch candidate |
| `int main()` là entry point duy nhất | Launch fail | Candidate phải trả void |
| JDK 21 launcher chỉ có `void main()` instance | Launch fail | Entry point kiểu này chưa final ở 21 |
| File class target 25 chạy trên Java 21 | `UnsupportedClassVersionError` | Classfile major quá mới |
| Preview classfile JDK 23 chạy trên JDK 25 | Không nên kỳ vọng chạy được | Preview binary gắn release |
| Source có package nhưng methods đứng ngoài class | Syntax error | Không phải compact compilation unit hợp lệ |

**Test âm không nên chỉ kiểm “exit code nonzero”** rồi coi là thành công: cần xác nhận **nguyên nhân lỗi mong đợi**, nếu không thiếu JDK hoặc sai đường dẫn file cũng có thể được hiểu nhầm là test pass.

### 19.3. Class-file major version

Khi compiler tạo classfile theo target:

| Java target | Class-file major |
|---|---:|
| Java 21 | 65 |
| Java 23 | 67 |
| Java 24 | 68 |
| **Java 25** | **69** |
| Java 27 | 71 |

Kiểm tra:

~~~shell
javap -verbose build/classes/main/demo/scores/ScoreReport.class
~~~

Với Stage C dùng `--release 21`, mong đợi **`major version: 65`**. Classfile target là **điều kiện cần** cho runtime, không phải bằng chứng tất cả dependency hoặc reflection đều tương thích.

## 20. Sự khác nhau giữa source compatibility và runtime compatibility

Một số người hiểu sai rằng source chạy bằng `java File.java` trên JDK 27 thì chắc chắn xây được JAR chạy JDK 21. Thực tế có **ba tầng riêng**:

1. **Syntax/language:** Compiler có nhận `compact source file`, `instance main` và cú pháp khác không?
2. **Platform APIs:** Những methods/classes được source tham chiếu đã tồn tại trên runtime thấp nhất chưa?
3. **Runtime/packaging:** Class-file major version, dependencies, module path, native libraries và launcher entry point có hoạt động ở môi trường triển khai không?

| Cách làm | Ngữ nghĩa |
|---|---|
| `javac --release 25 CompactScores.java` | Có quyền dùng compact final + `java.lang.IO`, tạo classfile target 25 |
| `javac --release 21 ScoreReport.java` | Dùng syntax/APIs tối đa tới Java 21, classfile target 21 |
| `javac --source 21 --target 21 ...` trên compiler JDK 27 | **Không** khóa Java platform API ở 21 như `--release` |
| `java CompactScores.java` trên JDK 27 | Chạy source theo compiler/runtime hiện hành, **không** tự đảm bảo Java 21 compatibility |
| `java -jar score-report.jar` trên JDK 21 | Kiểm artifact thật, còn phụ thuộc APIs và dependencies |

**Chọn target theo runtime tối thiểu cần hỗ trợ**, không theo số JDK cài trên laptop hoặc phiên bản của bài học. Nếu ứng dụng chỉ cần JDK 25 LTS, bạn **có thể** giữ instance main/`IO` ở Stage B; nếu JDK 21 bắt buộc, Stage C là lựa chọn ổn định.

## 21. Tổ chức dự án có nhiều file và tài nguyên

Khi một chương trình gọn bắt đầu cần CSV, cấu hình hoặc API HTTP, đừng đặt tất cả trong một method `main` lớn. Cấu trúc tham khảo:

~~~text
my-service/
├── src/main/java/demo/scores/
│   ├── ScoreReport.java       # entry point
│   ├── ScoreService.java      # nghiệp vụ
│   ├── ScoreRepository.java   # đọc dữ liệu
│   └── Score.java             # record/model
├── src/main/resources/
│   └── data/example-scores.csv
├── src/test/java/demo/scores/
│   └── ScoreServiceTest.java
└── build/
~~~

Đây là **gợi ý kiến trúc**, không phải những file đã tạo trong ví dụ chạy phía trên. Khi dùng build tool:

- Main sources và test sources được biên dịch bằng tasks riêng.
- Main resources đi vào classpath/JAR ứng dụng; test fixtures chỉ vào test classpath.
- Dữ liệu thay đổi khi chạy nên ở **external file/database**, không viết ngược vào resource trong JAR.
- API cần import từ package khác phải thuộc **named class**, không là implicit class từ compact source.
- Nếu dùng JPMS, source phải có `module-info.java` hợp lệ và module exports/requires đúng thiết kế.
- Không commit secrets/API keys hay dữ liệu cá nhân vào `src/main/resources`.

Compact source files có ích khi **bắt đầu** một ý tưởng; explicit classes/modules có ích khi **tái sử dụng, kiểm thử và bảo trì dài hạn**.

## 22. Tích hợp Maven/Gradle theo runtime floor

### Maven: cấu hình release API

Ví dụ fragment trong `pom.xml` khi Stage C phải hỗ trợ Java 21:

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Đây không phải POM hoàn chỉnh. Maven Compiler Plugin có thể ánh xạ giá trị sang `javac --release`, nhưng bản JDK thực sự chạy Maven/Compiler Plugin phải được xác minh trong toolchains/build logs.

Nếu source còn dùng **compact file** hoặc `java.lang.IO`, `--release 21` là **không tương thích**: phải nâng runtime floor lên 25 hoặc đổi code sang Stage C.

### Gradle Kotlin DSL: phân biệt JDK compiler và release target

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
    options.encoding = "UTF-8"
}
~~~

- **Compiler**: JDK 25.
- **Target**: language/classfile/API Java 21.
- **Runtime tests**: phải cấu hình và xác minh riêng; toolchain compiler **không tự bảo đảm** integration tests chạy ở JVM thấp nhất.
- Với sản phẩm chỉ chạy JDK 25+, có thể đặt `options.release.set(25)` sau khi chính thức ngừng hỗ trợ runtime cũ.

**Đừng coi Maven/Gradle tự biến compact source file thành regular class**. Build tool sẽ gửi source cho javac theo compiler release; phải dùng cú pháp phù hợp version target.

## 23. Quy trình CI: không nhầm “chạy trên máy tôi” với portable artifact

~~~mermaid
flowchart TD
    A["Xác định runtime tối thiểu"] --> B["Chọn javac JDK được hỗ trợ"]
    B --> C["Compile với --release theo floor"]
    C --> D{"Compile đạt?"}
    D -->|"Không"| E["Sửa syntax/API<br/>hoặc nâng minimum runtime có chủ đích"]
    D -->|"Có"| F["Unit/smoke tests"]
    F --> G["Package artifact"]
    G --> H["java -jar trên runtime thấp nhất"]
    H --> I{"Pass?"}
    I -->|"Không"| J["Sửa dependency, classfile, module, launch"]
    I -->|"Có"| K["Test tiếp trên JDK triển khai hiện hành"]
    K --> L["Publish nếu đạt"]
~~~

### Các quality gates gợi ý

| Gate | Kiểm gì? |
|---|---|
| **Version check** | `java --version`, `javac --version` và supported `--release` |
| **Compile** | Source đúng language/API target |
| **Logic test** | `ScoreReportTest` so đúng output |
| **CLI smoke** | Với ngưỡng 18, output chính xác |
| **Negative tests** | Input sai/không hợp lệ không bị bỏ qua |
| **Artifact** | JAR chỉ có production classes, manifest Main-Class |
| **Runtime floor** | Chạy JAR trên JDK tối thiểu thực sự cam kết |
| **Current JDK** | Regression test trên JDK được triển khai |
| **Preview audit** | Không phát hành binary phụ thuộc preview JDK 23/24 |
| **Security** | Không log secrets, không tải file/URL ngoài không kiểm soát |

### Bash smoke test đơn giản cho Stage C

~~~bash
#!/usr/bin/env bash
set -euo pipefail

javac --release 21 -encoding UTF-8 \
  -d build/classes/main \
  src/main/java/demo/scores/ScoreReport.java

javac --release 21 -encoding UTF-8 \
  -cp build/classes/main \
  -d build/classes/test \
  src/test/java/demo/scores/ScoreReportTest.java

java -cp "build/classes/test:build/classes/main" \
  demo.scores.ScoreReportTest

java -cp build/classes/main demo.scores.ScoreReport 18
~~~

Đây là một **smoke script** không so sánh stdout tự động; nó dừng khi compiler/test trả nonzero và in output để quan sát. Với CI sản phẩm, nên thêm assertion về stdout/exit code của CLI, kiểm JAR contents và matrix runtime.

PowerShell tương đương cần dùng `$LASTEXITCODE` sau mỗi lệnh ngoài shell, đặc biệt khi test âm là lệnh **cố ý fail**; không dựa vào `$?` hoặc chỉ nhìn dòng output.

## 24. Những nhầm lẫn thường gặp

| Nhầm lẫn | Giải thích chính xác |
|---|---|
| “Compact file là script không được biên dịch” | Launcher vẫn dùng compiler/source-file mode |
| “Java 23 đã final compact source files” | **Sai**: JDK 23 là **third preview JEP 477**, final từ **JDK 25 JEP 512** |
| “Bật `--enable-preview` trên JDK 27 để chạy preview 23” | Không: preview gắn với release của compiler/runtime tương ứng |
| “`println(...)` tự có ở JDK 25 compact file” | Không: dùng **`IO.println(...)`** hoặc explicit static import |
| “`java.io.IO` vẫn là API final” | Không: API final là **`java.lang.IO`** |
| “`IO.println` chạy được với `--release 21`” | Không: `java.lang.IO` có từ JDK 25 |
| “`List` luôn tự import ở mọi Java file” | Không: automatic import rộng từ `java.base` dành cho compact compilation unit |
| “Tên file chính là tên class có thể `new` từ source” | Không: tên của **implicit class** không thể tham chiếu như source-level type |
| “Instance main chỉ tồn tại trong compact file” | Không: từ JDK 25, explicit named class cũng có thể có instance main |
| “`void main()` dùng làm entry point ổn định trên JDK 21” | Không: launcher entry main truyền thống phải `public static void main(String[])` |
| “Hai overload main gây lỗi” | Không: `main(String[])` được ưu tiên, kể cả khi argv rỗng |
| “Chỉ cần bao code trong class rồi xong” | Cần xử lý imports, package, access, constructors, tests, runtime target |
| “`--release` chỉ quyết định bytecode” | Còn giới hạn **language rules và Java platform APIs** |
| “Dùng `java MyFile.java` là đã tạo JAR” | Không: source-file launch không phải packaging |
| “JDK 25 source chạy trên JDK 27 nên chắc chắn chạy JDK 21” | Không: kiểm compile floor, runtime floor và dependencies |
| “Có `public class` tức có named package” | Không: muốn named package phải có `package ...;` |
| “`readln` có thể trộn tự do với `Scanner(System.in)`” | Javadoc `java.lang.IO` cảnh báo hành vi không được đặc tả sau lần `readln` đầu tiên |
| “Compact source file hợp cho public library” | Không: implicit class không tham chiếu theo tên, không phải public reusable API |

## 25. Checklist chuyển đổi chương trình gọn thành lớp có tên

### Khi bắt đầu bằng compact source file

- [ ] Dùng JDK **25+** cho cú pháp final; không vô tình bật preview Java 23/24.
- [ ] `void main()` hoặc `void main(String[] args)` có thể launch.
- [ ] Gọi `IO.println`, không dựa vào `println` tự import của preview cũ.
- [ ] Chỉ dùng `java.lang.IO` khi target JDK 25+; tránh nhập nhằng `java.io.IO`.
- [ ] Nếu dùng `List`, `Path`, `Collectors` không có import, biết đó là automatic module import riêng của compact source.
- [ ] Input CLI có validation và kết quả xác định.
- [ ] Dùng compact file cho chương trình thật sự đơn giản, không chứa secrets hoặc dữ liệu cần bảo mật.

### Khi chuyển sang explicit named class

- [ ] Đặt tên class phù hợp với tên file nếu là public class.
- [ ] Bao fields/methods trong class, không đặt code statements trực tiếp tại class-body ngoài initializer.
- [ ] Thêm **explicit imports** cho các public types ngoài `java.lang`.
- [ ] Chọn access modifiers của fields/methods theo API cần cung cấp.
- [ ] Chuyển data hard-coded sang constructor/method parameters khi cần test.
- [ ] Nếu minimum JDK **25+**, có thể giữ instance main.
- [ ] Nếu minimum JDK **21/23 stable**, dùng classic `public static void main(String[])` và APIs cũ còn hỗ trợ.
- [ ] Tách logic khỏi CLI entry point và thêm unit tests.
- [ ] Khi cần reusable component, đặt named package và đúng source path.
- [ ] Biên dịch với `--release` theo runtime thấp nhất thực sự hỗ trợ.
- [ ] Chạy thử compiled class/JAR trên runtime tối thiểu và JDK triển khai.
- [ ] Không xuất bản preview class files hoặc dựa vào tên implicit class làm API.

### Khi hệ thống tăng quy mô

- [ ] Chọn Maven/Gradle toolchains và dependency versions phù hợp.
- [ ] Tách source, test source, resources và build outputs.
- [ ] Dùng JPMS khi có yêu cầu modules/access boundaries, không ép vào compact file.
- [ ] Kiểm soát input và memory, không đọc file quá lớn vào RAM không giới hạn.
- [ ] Thêm CI matrix, artifact provenance, code review và quality gates.
- [ ] Với JDK mới, cập nhật API final và kiểm thử nguồn thay vì giữ preview syntax cũ.

## 26. Bài tập thực hành

1. **Hello:** Viết compact source file `Hello.java` trên JDK 25+ bằng `void main()` và `IO.println`.
2. **Instance state:** Thêm field `int counter` và method `increase()`, quan sát kết quả sau hai lần gọi.
3. **Arguments:** Tạo `void main(String[] args)` in số lượng arguments.
4. **Overload:** Đặt cả `main()` và `main(String[])` trong cùng file; giải thích method được launcher chọn khi argv rỗng.
5. **Automatic imports:** Sử dụng `List`, `Map`, `Collectors`, `Function` trong compact source file không có import; giải thích từ module nào đến.
6. **Ngưỡng:** Chạy `CompactScores.java` với 0, 18, 21 và đối chiếu từng kết quả.
7. **Invalid input:** Truyền `abc` và hai arguments; kiểm tra exit code nonzero.
8. **Stage B:** Bao toàn bộ logic trong `public final class CompactScores`.
9. **Import bug:** Cố tình bỏ `import java.util.List` ở Stage B, quan sát lỗi và sửa.
10. **Instance main:** Chạy class tường minh với `void main(String[] args)` trên JDK 25+.
11. **I/O migration:** Sửa một ví dụ Java 23 preview dùng `println` thành `IO.println` trên JDK 25+.
12. **Cross-version:** Giải thích tại sao `java.lang.IO` không tương thích với `--release 23`.
13. **Stage C:** Tạo `demo.scores.ScoreReport` với `public static void main(String[])`.
14. **Constructor:** Chuyển `List.of(12,18,20)` thành tham số constructor và bảo vệ bằng `List.copyOf`.
15. **Test:** Chạy `ScoreReportTest` và xác minh 5 assertions có kết quả đúng.
16. **Test biên:** Thêm threshold âm, threshold rất lớn và input list rỗng.
17. **Package:** Giải thích vì sao source trong unnamed package không phải public API có thể import tự do từ named packages.
18. **JAR:** Tạo `score-report.jar`, xem manifest, chạy với argument 18.
19. **Release:** Biên dịch Stage C với `--release 21` và dùng `javap -verbose` xác minh major 65.
20. **Test âm:** Thử compile Stage B với `--release 21`; xác định sự khác nhau giữa compiler language errors và launcher protocol.
21. **Readline:** Viết compact file dùng `IO.readln`, xử lý EOF và giải thích vì sao không trộn lẫn reader khác trên `System.in`.
22. **Giải thích class ngầm:** Vì sao tên filename không trở thành source-level type được phép `new`?
23. **Refactor:** Chia `ScoreReport` thành `ScoreService` và CLI entry point, giữ nguyên test.
24. **Maven:** Dùng property `maven.compiler.release=21` cho Stage C, xác minh compiler JDK có hỗ trợ target.
25. **Gradle:** Dùng toolchain JDK 25 và `options.release=21`, phân biệt compile target với test runtime.
26. **Migration preview:** Vẽ timeline JEP 445 → 463 → 477 → 495 → 512, ghi thay đổi `java.io.IO` → `java.lang.IO`.
27. **CI:** Thiết kế pipeline compile → test → package → runtime matrix, tránh coi test âm nonzero bất kỳ là pass.
28. **Decision:** Với một script 15 dòng chỉ dùng JDK 27, bạn có giữ compact source file không? Nếu trở thành library dùng được trên JDK 21 thì cần đổi gì?

**Tiêu chí hoàn thành:** Bạn có thể viết một compact source file **final trên JDK 25+** và chuyển thành named class mà **không đổi kết quả**, hiểu automatic `java.base` imports/`java.lang.IO`, chọn instance hoặc static main đúng **minimum JDK** và tổ chức package/tests/JAR cho dự án ngày càng lớn.

## 27. Tài liệu tham khảo chính thức và còn hiệu lực

1. OpenJDK, [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — **final JDK 25**; contract của compact files và entry point.
2. Oracle, [Compact Source Files and Instance Main Methods — JDK 25](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — hướng dẫn đầy đủ, examples, automatic import, cách “growing a program”.
3. Oracle, [Compact Source Files and Instance Main Methods — JDK 26](https://docs.oracle.com/en/java/javase/26/language/compact-source-files-instance-main-methods.html) — xác nhận hướng dẫn vẫn còn áp dụng.
4. Oracle, [Java Language Changes by Release — JDK 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — xác nhận final tại JDK 25 và các thay đổi `IO`.
5. Oracle, [`java.lang.IO` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html) — API chuẩn kể từ 25, I/O và caveat `System.in`.
6. Oracle, [Java Language Specification — JDK 25, `12.1.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4) — candidate main methods, thứ tự ưu tiên, instance launch.
7. Oracle, [`java` Tool — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — source-file mode và quy trình launcher.
8. Oracle, [`javac` Tool — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release` và compile source.
9. Oracle, [`jar` Tool — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html) — tạo executable JAR với manifest.
10. OpenJDK, [JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) — **JDK 23 preview**, bối cảnh lịch sử.
11. Oracle, [Implicitly Declared Classes and Instance Main Methods — JDK 23](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html) — so sánh helper `java.io.IO` và implicit static imports của preview.
12. OpenJDK, [JEP 495: Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495) — JDK 24 preview.
13. OpenJDK, [JEP 445: Unnamed Classes and Instance Main Methods](https://openjdk.org/jeps/445) — JDK 21 preview đầu.
14. OpenJDK, [JEP 463: Implicitly Declared Classes and Instance Main Methods (Second Preview)](https://openjdk.org/jeps/463) — JDK 22 preview.
15. OpenJDK, [JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — final JDK 25, giúp hiểu `java.base` automatic imports trong compact files.
16. OpenJDK, [JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — một cải tiến **final từ JDK 23** khác, dùng tốt khi viết Javadoc cho named API.
17. Oracle, [Java Platform Modules — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/module-summary.html) — các exported packages của `java.base`.

> **Ghi nhớ:** Compact source file là **Java thật với class ngầm**, rất phù hợp bài toán nhỏ. Khi cần type có tên để tạo object, test, đặt package và phát hành, hãy **bao members trong explicit named class**, bổ sung imports bị thiếu và tách logic khỏi `main`. Với JDK 25–27 có thể giữ **instance main** và dùng **`java.lang.IO`**; muốn hỗ trợ Java 21/23 stable thì dùng **classic `public static main` + `System.out`** và `--release` phù hợp. Đừng áp lại cú pháp `println(...)` tự động hoặc `java.io.IO` từ preview Java 23/24 cho code hiện hành.
