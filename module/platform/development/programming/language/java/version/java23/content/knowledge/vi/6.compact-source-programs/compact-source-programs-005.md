# Instance `main` có hoặc không có tham số `String[]`: viết chương trình Java gọn đúng cách

> **Chương:** Chương trình gọn  
> **Module:** `JAVA_VERSION_JAVA23` — khảo sát các cải tiến được giới thiệu quanh Java 23 còn giá trị đối với Java hiện đại, nhất là Javadoc Markdown, công cụ, thư viện và xu hướng phát triển ngôn ngữ; luôn phân biệt cơ chế đã chuẩn hóa với preview/incubator.  
> **Trạng thái đối chiếu:** 29/11/2026. **Java 23/JEP 477** cung cấp *Implicitly Declared Classes and Instance Main Methods* ở **Third Preview**. Kể từ **Java 25/JEP 512**, tính năng đã được **chuẩn hóa** dưới tên *Compact Source Files and Instance Main Methods* và tiếp tục có trong **JDK 27**. Các ví dụ áp dụng trong bài nhắm **JDK 25+**, **không** dùng `--enable-preview`. Cú pháp/IO từ JDK 23 chỉ được nói đến để tránh nhầm khi nâng cấp, không phải cách được khuyến nghị triển khai mới.

## 1. Vì sao Java không còn bắt đầu bằng `public static void main(String[] args)`?

Mẫu quen thuộc đã có từ lâu:

```java
public class HelloTraditional {
    public static void main(String[] args) {
        System.out.println("Xin chào Java!");
    }
}
```

Mẫu này **vẫn đúng và vẫn được hỗ trợ** trên JDK hiện hành. Tuy nhiên, nó buộc người mới phải học ngay nhiều khái niệm chưa cần thiết cho một ví dụ nhỏ: `public`, `class`, `static`, kiểu mảng `String[]` và cú pháp tham số phương thức.

Từ **JDK 25**, một *compact source file* có thể chỉ gồm:

```java
void main() {
    IO.println("Xin chào Java!");
}
```

Lưu nội dung này thành `HelloCompact.java` rồi dùng JDK 25, 26 hoặc 27:

```bash
java HelloCompact.java
```

Kết quả **dự kiến**:

```text
Xin chào Java!
```

Khi cần lấy đối số truyền qua command line, chỉ việc khai báo phiên bản khác:

```java
void main(String[] args) {
    IO.println("Số đối số: " + args.length);
}
```

**Hai mẫu đều là instance main hợp lệ**, vì không có modifier `static`. Khác biệt cốt lõi của bài là **có hay không có tham số `String[]`**, ảnh hưởng tới cách chương trình nhận đối số và quy tắc lựa chọn entry point của Java launcher.

### 1.1. Kết quả học tập

Sau bài học, người đọc phải:

1. Viết được **`void main()`**, **`void main(String[] args)`** và biến thể `String... args` trên **JDK 25+**.
2. Hiểu **instance method** khác **static method** ở chỗ launcher phải tạo đối tượng khi gọi instance `main`.
3. Biết **đối số CLI** được truyền vào `String[]` và khi chạy `main()` thì chúng **không được truyền** vào phương thức.
4. Giải thích đúng **quy tắc ưu tiên**: `main(String[])` được chọn trước `main()`, **không ưu tiên static theo thứ tự riêng**.
5. Phân biệt *compact source file* (không khai báo class tường minh) với *ordinary/named class* cũng có thể chứa instance `main`.
6. Nêu các yêu cầu còn áp dụng: kiểu trả về `void`, tham số hợp lệ, quyền truy cập **không `private`**, constructor không tham số khi cần khởi tạo một named class.
7. Dùng đúng lệnh `java File.java`, `javac --release 25 File.java` và `java ClassName`; biết khác nhau giữa **JVM options** và **program arguments**.
8. Chuyển ví dụ preview JDK 23 sang API/cú pháp ổn định hiện tại, không còn phụ thuộc preview flags hoặc import IO cũ.

## 2. Timeline: Java 23 là bản preview, Java 25 mới là mốc chuẩn

| JDK | JEP | Trạng thái khi phát hành | Ý nghĩa đối với bài học |
|---|---|---|---|
| **21** | [JEP 445](https://openjdk.org/jeps/445) | First Preview | Bắt đầu khảo sát unnamed classes và instance `main`. |
| **22** | [JEP 463](https://openjdk.org/jeps/463) | Second Preview | Tiếp tục thử nghiệm launch protocol và source program gọn. |
| **23** | [JEP 477](https://openjdk.org/jeps/477) | **Third Preview** | Mốc lịch sử của module Java 23; còn yêu cầu preview flags ở thời điểm đó. |
| **24** | [JEP 495](https://openjdk.org/jeps/495) | Fourth Preview | Vẫn chưa là ngôn ngữ Java SE chính thức. |
| **25** | [JEP 512](https://openjdk.org/jeps/512) | **Final / Permanent** | *Compact Source Files and Instance Main Methods* thành cơ chế chuẩn. |
| **26–27** | Tiếp tục tính năng đã final | **Standard** | Có thể chạy các ví dụ bài này mà không cần `--enable-preview`. |

**Vì sao không dùng nguyên bài hướng dẫn JDK 23?**

- Cơ chế năm 2024 được phân loại **preview**, có thể thay đổi giữa các vòng và chỉ chạy với cặp **compiler/runtime đúng phiên bản preview**.
- Từ JDK 25, tên chính thức là **compact source files**; một số chi tiết I/O thay đổi. Trong JDK 23 preview, các static methods của `java.io.IO` từng được tự import trong chương trình gọn. Trong bản final, **`java.lang.IO`** là class chuẩn và cần gọi **`IO.println(...)`** (hoặc import static tường minh), không mặc định gọi trần `println(...)`.
- Không cần `--enable-preview` khi dùng riêng tính năng này ở JDK 25–27. Thêm cờ để “cho chắc” là không cần thiết và làm khó đánh giá chính sách build.
- Một class file phụ thuộc preview Java 23 **không trở thành portable** chỉ bằng cách chạy nó trên JVM mới; hãy **port source và biên dịch lại** theo JDK mục tiêu.

### 2.1. Chọn công cụ phát triển

```bash
java --version
javac --version
```

**Yêu cầu cho các ví dụ dưới đây:** JDK **25 trở lên**, tốt nhất một vendor/build còn được hỗ trợ trong vòng đời sản phẩm. **JDK 25 là LTS**, nên thường phù hợp cho dự án cần chu kỳ bảo trì dài hơn; JDK 27 là feature release mới ở thời điểm bài viết. Luôn kiểm chính sách support của nhà cung cấp, không suy ra mọi feature release đều có cùng thời gian cập nhật bảo mật.

## 3. Compact source file thực sự là gì?

Một **compact source file** chứa declarations không nằm trong khai báo `class` tường minh. Compiler coi chúng là các thành viên của một **implicitly declared class**. Điều này **không có nghĩa Java trở thành một ngôn ngữ scripting khác**: phương thức vẫn ở trong class theo mô hình Java, vẫn được biên dịch thành bytecode/JVM class.

Theo [Oracle JDK 27 Language Guide](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html), implicitly declared class:

- Là **top-level final class** trong **unnamed package** thuộc **unnamed module**.
- Kế thừa `java.lang.Object`, không tự khai báo `extends` hay `implements`.
- Có **default constructor không tham số**, không được định nghĩa các constructor khác.
- Chứa các fields, methods và các nested member types xuất hiện trong compact source file.
- **Phải có một launchable `main`**; thiếu sẽ bị compiler từ chối.
- **Không thể được gọi theo tên** của nó từ Java source; không thể `new ImplicitClass()` để sử dụng như public API.
- Có thể dùng `this` trong instance methods và truy cập instance fields/methods bình thường.

Ví dụ file `Greeting.java`:

```java
String greeting = "Xin chào";       // instance field

String format(String name) {         // instance method
    return greeting + ", " + name + "!";
}

void main() {                       // instance main
    IO.println(format("Minh"));
}
```

Chạy:

```bash
java Greeting.java
```

Kết quả:

```text
Xin chào, Minh!
```

**Điểm cần nhớ:** `greeting` và `format` không phải static vì khai báo trong compact source. `main` là instance method nên có thể gọi trực tiếp `format(...)` hoặc dùng `this.format(...)`. JVM/launcher chịu trách nhiệm khởi tạo instance ngầm.

### 3.1. Bảng so sánh compact và ordinary class

| Tiêu chí | Compact source file | Ordinary/named class |
|---|---|---|
| Khai báo `class` tường minh | **Không cần**. | **Có**. |
| Tên class trong source | Không tham chiếu được bằng tên do compiler chọn. | Tên định danh tường minh, dùng cho imports/creation/API. |
| `void main()` | **Hợp lệ, final từ JDK 25**. | **Cũng hợp lệ** trên JDK 25+. |
| `void main(String[] args)` | Hợp lệ và đọc được CLI arguments. | Hợp lệ và đọc được CLI arguments. |
| Constructor | Default no-args; không khai báo mới. | Có thể định nghĩa constructors; instance main cần tạo được object. |
| Field/helper method | Là các member của implicit class. | Là các member của named class. |
| Package/module | Implicit class ở unnamed package/module. | Có thể là named package/module phù hợp. |
| Lựa chọn dùng | Học nhập môn, CLI ngắn, demo, scripts Java nhỏ. | Library/public API, framework, service nhiều packages/modules. |

**Quan trọng:** Tính năng **instance main không giới hạn trong compact source file**. Một class đặt tên có `void main()` là một chương trình hợp lệ từ Java 25+.

## 4. Trường hợp A — `void main()` không nhận tham số

File `HelloNoArgs.java`:

```java
void main() {
    IO.println("Hello từ instance main()!");
}
```

Lệnh:

```bash
java HelloNoArgs.java
```

Kết quả:

```text
Hello từ instance main()!
```

Không có `public`, `static` hoặc `String[] args`. Trên JDK 25+, method này **launchable** vì có tên `main`, trả về `void`, không có tham số và có quyền truy cập package-private (do không ghi modifier). Launcher tạo instance của implicit class rồi gọi phương thức.

### 4.1. Nếu người dùng vẫn truyền đối số thì sao?

```bash
java HelloNoArgs.java alpha "beta gamma"
```

Program vẫn chỉ in:

```text
Hello từ instance main()!
```

**Lý do:** `java` launcher vẫn nhận các token sau source-file làm **program arguments**, nhưng phương thức được chọn là `main()` **không có tham số để nhận mảng này**. Không có biến `args` nào được tạo trong phạm vi method. Các đối số **không tự thành biến toàn cục**, không được tự đưa vào I/O và không tạo lỗi chỉ vì số lượng > 0.

Điều đó **không** biến `void main()` thành một công cụ CLI có khả năng đọc arguments mà không cần mã khác: nếu yêu cầu parse command line, hãy viết **`void main(String[] args)`**.

### 4.2. Instance state khi gọi `main()`

File `CounterNoArgs.java`:

```java
int counter = 0;

void increment() {
    counter++;
}

void main() {
    increment();
    increment();
    IO.println("counter=" + counter);
}
```

Chạy:

```bash
java CounterNoArgs.java
```

Kết quả:

```text
counter=2
```

Đây là **instance state** của một đối tượng được launcher tạo. Không cần đổi mọi field/helper method thành `static` chỉ để gọi từ `main`. Tuy nhiên, **đừng nhầm một instance tạo lúc startup với application-scoped singleton**: mỗi lần khởi động JVM mới có một vòng đời khác; việc khởi chạy nhiều lần không bảo toàn trạng thái giữa các process.

### 4.3. Khi nào nên chọn `main()`?

Chọn khi chương trình **không cần** nhận tham số bên ngoài, chẳng hạn một bài học in dữ liệu, test một API, hoặc CLI chạy một tác vụ cố định. Đây là cách viết **chủ động bỏ tham số**, không phải một phiên bản “kém chính thức” hơn `main(String[])`.

Khi cần cấu hình, có thể đọc config/environment như một ứng dụng bình thường, nhưng **đừng giấu yêu cầu arguments trong các biến môi trường không được tài liệu hóa**. Nếu CLI phải hỗ trợ `--help`, `--input`, filenames hoặc batch sizes, dùng `main(String[])` rõ ràng sẽ tốt hơn.

## 5. Trường hợp B — `void main(String[] args)` nhận đối số

File `HelloArgs.java`:

```java
void main(String[] args) {
    IO.println("Số đối số = " + args.length);
    for (int i = 0; i < args.length; i++) {
        IO.println("args[" + i + "] = " + args[i]);
    }
}
```

Chạy:

```bash
java HelloArgs.java alpha "beta gamma" 42
```

Kết quả:

```text
Số đối số = 3
args[0] = alpha
args[1] = beta gamma
args[2] = 42
```

**Vì sao `"beta gamma"` là một phần tử?** Shell nhóm các ký tự trong cặp nháy thành **một argument**; launcher nhận danh sách từ OS rồi đưa thành `String[]`, không tách lại theo dấu cách. Trên PowerShell cũng nên đặt phần có dấu cách trong dấu nháy:

```powershell
java HelloArgs.java alpha "beta gamma" 42
```

**Dữ liệu CLI luôn là chuỗi**. Giá trị `42` đến Java ở dạng `String "42"`, không tự chuyển thành `int`; nếu muốn số học phải parse và validate.

### 5.1. Mảng `args` không có phần tử khi không nhập gì

```bash
java HelloArgs.java
```

Kết quả:

```text
Số đối số = 0
```

**Đừng viết `args[0]` ngay khi chưa kiểm `args.length`.** Khi mảng rỗng, truy cập phần tử 0 ném `ArrayIndexOutOfBoundsException`. Không cần kiểm `args == null` trong luồng launcher chuẩn, vì launcher truyền **mảng hợp lệ** cho signature `String[]`; nhưng helper method do code khác gọi trực tiếp có thể nhận `null`, khi đó hãy đặt contract riêng.

### 5.2. CLI có kiểm tra tham số: ví dụ cộng hai số

File `AddNumbers.java`:

```java
void main(String[] args) {
    if (args.length != 2) {
        System.err.println("Usage: java AddNumbers.java <a> <b>");
        System.exit(2);
    }

    try {
        long a = Long.parseLong(args[0]);
        long b = Long.parseLong(args[1]);
        long total = Math.addExact(a, b);
        IO.println("Tổng = " + total);
    } catch (NumberFormatException ex) {
        System.err.println("a và b phải là số nguyên hợp lệ.");
        System.exit(2);
    } catch (ArithmeticException ex) {
        System.err.println("Tổng vượt giới hạn long.");
        System.exit(2);
    }
}
```

Chạy:

```bash
java AddNumbers.java 12 -4
# Tổng = 8

java AddNumbers.java 12
# In thông báo Usage và trả exit code 2.

java AddNumbers.java ten 5
# In lỗi số nguyên và trả exit code 2.
```

**Tính đúng:** `Long.parseLong` bắt đầu từ chuỗi, không chấp nhận `ten`; `Math.addExact` phát hiện overflow thay vì âm thầm wrap-around. Với một CLI thật, cân nhắc trả mã lỗi nhất quán, ghi ra stderr, có `--help`, giới hạn kích thước đầu vào và tránh in dữ liệu nhạy cảm từ args lên logs.

**Giới hạn của `System.exit`:** nó kết thúc **toàn bộ JVM**, nên không nên dùng trong một method được gọi như thư viện hoặc unit test cần giữ process. Ở ứng dụng nhỏ độc lập, có thể dùng; trong sản phẩm lớn, thường tách business logic ra helper có thể test và đặt việc quyết định exit code ở lớp launcher.

## 6. Một cách viết tham số tương đương: `String... args`

Java cho phép khai báo **varargs** thay cho tham số mảng:

File `VarargsMain.java`:

```java
void main(String... args) {
    IO.println("Các tham số: " + java.util.Arrays.toString(args));
}
```

Lệnh:

```bash
java VarargsMain.java red blue green
```

Kết quả:

```text
Các tham số: [red, blue, green]
```

Trong ngữ cảnh **launcher**, `void main(String... args)` có cùng mô hình nhận đối số với `void main(String[] args)`; ở mức khai báo phương thức Java, varargs được biểu diễn thành tham số **mảng `String[]`**.

**Không thể khai báo cả hai signature trong cùng một class:**

```java
// Ví dụ SAI, chỉ để nhận diện lỗi "method main(String[]) is already defined".
void main(String[] args) { }
void main(String... args) { }
```

Hai method trên có **cùng signature** sau khi varargs được biểu diễn thành array, nên compiler từ chối **trùng khai báo**. Nó **không** phải hai overload có thứ tự ưu tiên khác nhau.

### 6.1. Ký hiệu tên tham số không quan trọng

`void main(String[] items)`, `void main(String[] args)`, `void main(String... values)` đều hợp lệ. `args` là **tên tham số do lập trình viên đặt**, không phải từ khóa. Kiểu phải là **mảng `java.lang.String`** (hoặc varargs tương đương), không phải một `String` đơn.

## 7. Quy tắc chọn `main`: ưu tiên tham số, không ưu tiên `static`

Đây là quy tắc **quan trọng nhất khi có nhiều `main`**. Theo **Java Language Specification 27 §12.1.4**, launcher tìm một *candidate main method* trả về `void`, có quyền truy cập `public`, `protected` hoặc package-private, và có một trong hai dạng:

- **Một tham số** kiểu `String[]` hoặc `String...`.
- **Không có tham số**.

Trong cả hai trường hợp, method có thể là **static hoặc instance**. Khi tồn tại nhiều candidate, launcher áp dụng thứ tự:

1. Chọn **`main(String[])`** nếu có.
2. Chỉ nếu không có dạng trên, mới chọn **`main()`**.
3. **Sau** khi chọn, nếu là `static` thì gọi trực tiếp; nếu là **instance** thì tạo đối tượng của class ban đầu rồi gọi method.

**Không có quy tắc “static thắng instance” trước việc so tham số.** Vì vậy `void main(String[] args)` có thể **thắng** `static void main()`.

### 7.1. Sơ đồ ra quyết định

```mermaid
flowchart TD
    A["Launcher nhận initial class / compact source"] --> B{"Có candidate void main(String[] / String...)?"}
    B -->|"Có"| C["Chọn main(String[])"]
    B -->|"Không"| D{"Có candidate void main()?"}
    D -->|"Có"| E["Chọn main()"]
    D -->|"Không"| F["Lỗi: không có launchable main"]
    C --> G{"Method đã chọn là static?"}
    E --> G
    G -->|"Có"| H["Gọi static main"]
    G -->|"Không"| I["Tạo instance bằng no-arg constructor"]
    I --> J["Gọi instance main"]
```

**Lưu ý:** sơ đồ giản lược đi các chi tiết về inherited candidates, class initialization và lỗi khởi tạo class; các quy tắc lựa chọn cốt lõi ở trên vẫn đúng trên JDK 25–27. Chọn signature không phụ thuộc số lượng đối số thực tế được truyền.

### 7.2. Hai instance methods cùng tên: `String[]` thắng

File `ChooseInstance.java`:

```java
void main() {
    IO.println("main() không tham số");
}

void main(String[] args) {
    IO.println("main(String[]) được chọn; count=" + args.length);
}
```

Chạy cả hai trường hợp:

```bash
java ChooseInstance.java
java ChooseInstance.java one two
```

Kết quả lần lượt:

```text
main(String[]) được chọn; count=0
main(String[]) được chọn; count=2
```

**Không có đối số vẫn chọn `main(String[])`** vì việc chọn method dựa trên **candidate signatures**, **không dựa trên `args.length`**.

### 7.3. `static main()` và instance `main(String[])`: instance thắng

File `ChooseMixed.java`:

```java
static void main() {
    IO.println("static main() không được gọi");
}

void main(String[] args) {
    IO.println("instance main(String[]) được chọn");
}
```

```bash
java ChooseMixed.java x y
```

Kết quả:

```text
instance main(String[]) được chọn
```

Đây là phản ví dụ cho cách nhớ sai **“JVM luôn ưu tiên static main”**. Quy tắc mới ở JDK 25 chọn **theo tham số trước**.

### 7.4. `static main(String[])` và instance `main()`: chọn static do có tham số

File `ChooseStatic.java`:

```java
static void main(String[] args) {
    IO.println("static main(String[]) được chọn");
}

void main() {
    IO.println("instance main() không được gọi");
}
```

```bash
java ChooseStatic.java
```

Kết quả:

```text
static main(String[]) được chọn
```

Tình huống này **không chứng minh static có độ ưu tiên cao hơn**, chỉ chứng minh **mẫu có `String[]` ưu tiên**. Cả hai code `ChooseMixed.java` và `ChooseStatic.java` cần được hiểu cùng nhau.

### 7.5. Bảng tổng hợp những cặp hợp lệ

| Một class có những methods nào? | Candidate được launcher chọn | Vì sao? |
|---|---|---|
| `void main()` | Instance `main()` | Chỉ có dạng không tham số. |
| `void main(String[])` | Instance `main(String[])` | Chỉ có dạng có mảng. |
| `static void main()` | Static `main()` | Chỉ có dạng không tham số. |
| `static void main(String[])` | Static `main(String[])` | Chỉ có dạng có mảng. |
| `void main()` + `void main(String[])` | Instance `main(String[])` | Ưu tiên mảng. |
| `static void main()` + `void main(String[])` | Instance `main(String[])` | Mảng thắng mặc dù method kia là static. |
| `static void main(String[])` + `void main()` | Static `main(String[])` | Ưu tiên mảng. |
| `static void main(String[])` + `static void main()` | Static `main(String[])` | Ưu tiên mảng. |
| `void main(String[])` + `void main(String...)` | **Lỗi compile** | Trùng signature. |

**Không nên khai báo nhiều `main` trong chương trình mới nếu không có nhu cầu minh họa.** Việc overload có thể hợp lệ nhưng dễ khiến người đọc hiểu nhầm method nào sẽ chạy; trong production hãy giữ **một entry point rõ ràng**.

## 8. Instance main khác static main về vòng đời đối tượng

Các method **static** thuộc class nên launcher gọi mà **không tạo instance để gọi method**. Các method **instance** được gọi trên **đối tượng đã được tạo**; constructor và instance-field initializers sẽ chạy khi khởi tạo.

### 8.1. Compact source có constructor mặc định

File `LifecycleCompact.java`:

```java
int instanceNumber = setup();

int setup() {
    IO.println("Khởi tạo instance field");
    return 7;
}

void main() {
    IO.println("main đọc field: " + instanceNumber);
}
```

```bash
java LifecycleCompact.java
```

Kết quả:

```text
Khởi tạo instance field
main đọc field: 7
```

**Giải thích:** đối tượng được tạo trước khi instance `main()` chạy, nên `instanceNumber` được khởi tạo xong. Trong một compact source file **không được khai báo constructor tường minh**, chỉ có constructor không tham số do compiler cung cấp.

### 8.2. Ordinary class cũng có instance `main` — và constructor do ta viết

File `NamedApp.java`:

```java
class NamedApp {
    private final String greeting;

    NamedApp() {                         // non-private no-arg constructor
        greeting = "Xin chào từ constructor";
        System.out.println("constructor chạy");
    }

    void main(String[] args) {          // instance method
        System.out.println(greeting);
        System.out.println("argc=" + args.length);
    }
}
```

Chạy JDK 25+:

```bash
java NamedApp.java a b
```

Kết quả:

```text
constructor chạy
Xin chào từ constructor
argc=2
```

Đây là **ordinary/named class** vì có `class NamedApp` tường minh. Dù không có `public static`, Java launcher vẫn có thể chọn **instance main** từ JDK 25+, tạo instance với **constructor không tham số truy cập được** rồi gọi `main(args)`.

**Không lấy ví dụ này để suy ra launcher sẽ truyền tham số CLI vào constructor**: constructor luôn được gọi **không có tham số**. Nếu cần cấu hình instance qua args, phải parse trong `main(String[])` hoặc truyền args tới helper/factory do chính mã chương trình quản lý.

### 8.3. Vì sao không dùng `private` constructor cho named instance main?

Nếu một named class chỉ có constructor `NamedApp(String config)`, launcher không biết tạo instance vì không có **no-arg constructor**. Nếu constructor duy nhất là `private NamedApp()`, hành vi chi tiết từng bản runtime đã có thay đổi giữa JDK 25 và JDK 27; **không dùng pattern này** làm entry point portable giữa các JDK.

**Khuyến nghị hiện hành:** khi chủ đích dùng named **instance main**, cung cấp một **no-argument constructor không private**, với initialization không có side effects nguy hiểm. Nếu class cần constructor chỉ có tham số (dependency injection, config), dùng **static main** làm composition root để tự xây object theo hợp đồng rõ ràng.

### 8.4. Thực hành static entry point để tự quản lý khởi tạo

File `ServiceBootstrap.java`:

```java
public class ServiceBootstrap {
    private final String mode;

    private ServiceBootstrap(String mode) {
        this.mode = mode;
    }

    public static void main(String[] args) {
        String mode = args.length == 0 ? "dev" : args[0];
        ServiceBootstrap app = new ServiceBootstrap(mode);
        app.run();
    }

    private void run() {
        System.out.println("Running mode=" + mode);
    }
}
```

Đây **vẫn là code Java hiện đại hợp lệ**; không nên thay mọi `public static void main(String[])` bằng instance main chỉ vì cú pháp mới. Một entry point static thường hữu ích cho các ứng dụng cần **dependency injection, application lifecycle management, logging/tracing và cleanup có kiểm soát**.

## 9. Cách chạy: source-file mode và compile trước thành class file

### 9.1. Source-file mode: `java File.java`

Đối với compact source:

```bash
java HelloArgs.java Alice "Da Nang"
```

Quy trình launcher: nhận source file, biên dịch trong bộ nhớ bằng compiler thuộc JDK đang chạy, tìm class ban đầu và gọi main theo quy tắc phần 7. **Không cần gọi `javac` trước**; mặc định không ghi ra `.class` trong cùng thư mục khi dùng lệnh source-file trực tiếp.

Các chuỗi `Alice` và `Da Nang` sau source filename là **program arguments**. Nếu dùng command-line option của JVM/launcher, hãy đặt nó **trước** tên source file:

```bash
# -D được phân tích là JVM option khi đặt TRƯỚC source file.
java -Dapp.env=demo HelloArgs.java alpha

# Từ sau tên file, token này trở thành argument của app,
# KHÔNG phải cách cấu hình property của JVM:
java HelloArgs.java -Dapp.env=demo
```

Nếu ứng dụng cần phân biệt `--help`/`--version` là **arguments của nó**, parser nằm trong `main(String[])`, không được tự đưa vào tập tùy chọn của Java launcher.

### 9.2. Compile trước bằng `javac`, chạy bằng tên class

Từ một thư mục thực hành sạch:

```bash
javac --release 25 HelloArgs.java
java HelloArgs one two
```

**`--release 25`** yêu cầu compiler của **JDK 25 trở lên**, khóa source level, available platform APIs và target bytecode ở Java 25. Nếu bạn dùng JDK 27 nhưng muốn build ứng dụng yêu cầu **JDK 25 LTS**, cách đặt `--release 25` giúp phát hiện việc vô tình dùng API chỉ có ở 26/27.

Trong các compiler JDK hiện hành, việc biên dịch compact file `HelloArgs.java` tạo class tương ứng để launcher chạy với tên cơ sở của file. **Tên của implicit class là chi tiết implementation phục vụ biên dịch/chạy**, không phải một type người lập trình có thể đưa vào public API hay tham chiếu bằng `new HelloArgs()` từ Java source.

### 9.3. Đừng nhầm option `--release` với `--source`

| Nhiệm vụ | Mẫu lệnh | Chức năng |
|---|---|---|
| Chạy source code trực tiếp với JDK hiện hành | `java HelloArgs.java foo` | Dùng compiler của launcher, không tạo file class cạnh source theo mặc định. |
| Buộc source-file mode dùng nền tảng Java 25 | `java --source 25 HelloArgs.java foo` | Khi launcher JDK mới hỗ trợ, chọn source/API level 25 cho source file. |
| Tạo class files target Java25 | `javac --release 25 HelloArgs.java` | Compile kiểm source/API của Java25 và bytecode cho target 25. |
| Chạy compiled class | `java HelloArgs foo` | Tải class đã compile từ classpath, **không biên dịch lại nguồn**. |
| Bật Java23 preview cho file mới | **Không khuyến nghị** | JEP512 đã final trong JDK25, không cần preview. |

Khi dùng Maven/Gradle cho project nhiều modules, nên cấu hình **Java toolchain và target release** trong build thay vì phụ thuộc máy cá nhân đang chọn JDK nào. Đừng nhầm `--source 25` ở *source-file launcher* với `--release 25` ở *javac* dù chúng có liên hệ về source/API constraints.

### 9.4. File name, packages và thư mục

Đặt compact source file trong một đường dẫn dễ hiểu như `examples/HelloArgs.java`. Nó **không có package declaration** và không được dùng như một thư viện public với type name riêng. Nếu project cần `package com.example;`, test source độc lập, classes tái sử dụng và module descriptors, hãy **chuyển sang ordinary class** và build tooling thích hợp.

**Không nên nghĩ `java HelloArgs.java` là một script shell “bỏ qua Java compiler”.** Nó vẫn **compile Java source** và có thể báo compile errors; chỉ là compiler được gọi thông qua Java launcher.

## 10. Quyền truy cập, tham số, kiểu trả về: thế nào là *launchable main*?

Từ Java 25, Java Language Specification cho phép nhiều dạng entry point hơn trước. Điều kiện cơ bản của candidate:

| Thuộc tính | Hợp lệ? | Giải thích |
|---|---|---|
| `void main()` | **Có** | Instance, package-private, không tham số. |
| `void main(String[] args)` | **Có** | Instance, package-private, nhận mảng đối số. |
| `void main(String... args)` | **Có** | Varargs tương đương `String[]`. |
| `static void main()` | **Có** | Static, không tham số. |
| `static void main(String[] args)` | **Có** | Static, nhận mảng đối số. |
| `public void main()` | **Có** | Instance, public. |
| `protected void main(String[] args)` | **Có** | Instance, protected. |
| `private void main()` | **Không** | `private` không tạo candidate launcher. |
| `int main()` | **Không** | Sai kiểu trả về, launcher yêu cầu `void`. |
| `String main(String[] args)` | **Không** | Cũng không trả về `void`. |
| `void main(String name)` | **Không** | Một `String` không phải mảng `String[]`. |
| `void main(int[] numbers)` | **Không** | Sai loại phần tử mảng. |
| `void main(String[] args, int count)` | **Không** | Hai tham số không phải signature launcher chọn. |
| `void main(String[] args) throws Exception` | **Có** | `throws` clause không làm mất tính launchable. |

**Phân biệt Java compile và launch:** một named class có thể chứa một `private void main()` hoặc `int main()` hợp lệ như phương thức nội bộ nếu code Java hợp lệ, nhưng **Java launcher không coi chúng là entry point**. Trong compact source, compiler còn yêu cầu phải có **ít nhất một `main` launchable**, do đó một file chỉ có `int main()` hoặc `private void main()` sẽ bị lỗi khi compile.

### 10.1. Ví dụ `throws` hợp lệ

File `ThrowingMain.java`:

```java
void main(String[] args) throws Exception {
    if (args.length == 0) {
        throw new IllegalArgumentException("Cần ít nhất một đối số");
    }
    IO.println(args[0]);
}
```

```bash
java ThrowingMain.java ok
# ok

java ThrowingMain.java
# Thất bại với IllegalArgumentException (khác exit 0).
```

Launcher có thể gọi một `main` có `throws` clause. **Ngoại lệ chưa được xử lý sẽ làm chương trình thất bại**; đừng nhầm việc method được chọn là launchable với sự bảo đảm chạy thành công trên mọi input.

### 10.2. Không nên dùng `private main` trong CLI

File `PrivateMain.java` (được cố ý minh họa lỗi ở bước launch):

```java
class PrivateMain {
    private void main() {
        System.out.println("Không được launcher gọi");
    }
}
```

Đoạn này **có thể biên dịch như Java class bình thường**, vì một method private tên `main` tự thân không sai. Nhưng chạy:

```bash
javac --release 25 PrivateMain.java
java PrivateMain
```

sẽ thất bại vì **không có candidate `main` non-private**. **Không sửa bằng cách thêm `--enable-preview`**; cần đổi access modifier hoặc thêm một main hợp lệ.

### 10.3. Constructor của named class là một điều kiện riêng

File `NeedsDependency.java` (phản ví dụ chạy sai):

```java
class NeedsDependency {
    NeedsDependency(String config) {
        System.out.println(config);
    }

    void main() {
        System.out.println("Ready");
    }
}
```

Java code có thể **compile** với `javac --release 25`, nhưng launcher cần một instance để gọi `main()` mà class **chỉ có constructor nhận `String`**. Do đó **không có constructor không tham số** để launcher gọi và chương trình không khởi động được.

**Sửa phù hợp:** thêm một no-arg constructor non-private có khởi tạo hợp lệ, **hoặc** đổi sang một `static main(String[])` làm entry point và tự truyền config tới constructor.

## 11. `java.lang.IO` và import tự động trong compact source từ JDK 25

Ví dụ đầu bài dùng `IO.println(...)` thay cho `System.out.println(...)`. `java.lang.IO` là class **chuẩn** từ JDK 25. Hai điều cần nhớ:

1. **`IO` thuộc package `java.lang`**, được import ngầm như những Java class phổ thông khác (ví dụ `String`, `Math`).
2. **Static methods của `IO` không tự được import**. Cú pháp gọi trần `println("text")` **không hợp lệ** trong compact source nếu bạn không tự import static hoặc định nghĩa helper cùng tên.

Ví dụ đúng trên JDK 25+:

```java
void main() {
    IO.println("Đúng: IO.println");
    System.out.println("Đúng: System.out.println");
}
```

Ví dụ cố ý sai (không nên chạy như mã mẫu chính):

```java
void main() {
    println("Sai nếu chưa import static java.lang.IO.println");
}
```

### 11.1. Nếu muốn gọi `println` không có prefix

File `ExplicitStaticImport.java`:

```java
import static java.lang.IO.println;

void main() {
    println("Có static import tường minh nên hợp lệ");
}
```

Đây là cú pháp Java chuẩn, nhưng không phải yêu cầu của compact source. Trong bài nhập môn, **`IO.println(...)` trực quan hơn** vì người đọc nhìn thấy class sở hữu method.

### 11.2. Đọc một dòng console trong `main()`

File `ReadName.java`:

```java
void main() {
    String name = IO.readln("Nhập tên: ");
    if (name == null || name.isBlank()) {
        System.err.println("Không có tên hợp lệ.");
        return;
    }
    IO.println("Xin chào, " + name.strip() + "!");
}
```

```bash
java ReadName.java
```

Người chạy tương tác nhập một dòng rồi Enter; ví dụ kiểm `null` để xử lý EOF. **Không đưa ví dụ gọi `IO.readln` vào CI không có stdin** mà không cung cấp input/timeout, vì chương trình có thể phải đợi người dùng nhập dữ liệu.

Với app cần đọc dữ liệu lớn, xử lý encoding cụ thể, tài nguyên file/network hoặc I/O bất đồng bộ, tiếp tục dùng **`BufferedReader`, `Files`, NIO và các thư viện phù hợp**; `IO` là tiện ích console đơn giản, **không thay thế toàn bộ java.io/java.nio**.

### 11.3. Automatic import từ `java.base`

Một compact source file được hưởng import theo module `java.base`, nên có thể dùng các tên như `List`, `Map`, `Stream` mà **không cần import tường minh**:

File `ListCompact.java`:

```java
void main() {
    List<String> names = List.of("An", "Bình", "Chi");
    IO.println(names);
}
```

```bash
java ListCompact.java
```

Đây là cách hoạt động chính thức gắn với JEP 512, gần tương đương `import module java.base;` — cú pháp module import cũng đã final ở **JDK 25** theo [JEP 511](https://openjdk.org/jeps/511). **Không suy ra rằng mọi class trong toàn bộ installed modules đều được import tự động**: tính năng này gắn với **exported packages của `java.base`**, không nhập sẵn thư viện của ứng dụng hay bên thứ ba.

**Lời khuyên cho production:** với named classes/public APIs nhiều dependencies, dùng import tường minh khi giúp giảm ambiguity và làm code review rõ hơn. Compact source là tiện lợi, **không phải lý do xóa mọi import trong hệ thống lớn**.

## 12. Source-file arguments và JVM options: lỗi CLI dễ bỏ qua

Đặt cạnh nhau hai lệnh:

```bash
java -Dapp.env=stage HelloArgs.java --user "Mai Lan"
java HelloArgs.java -Dapp.env=stage --user "Mai Lan"
```

Ở lệnh thứ nhất, `-Dapp.env=stage` được Java launcher hiểu là **JVM system property**; các token sau `HelloArgs.java` vào `String[] args`: `--user` và `Mai Lan`. Ở lệnh thứ hai, `-Dapp.env=stage` cũng chỉ là một **program argument**, không đặt system property.

### 12.1. Đối số có dấu cách, chuỗi rỗng và path

| Cách gọi | Giá trị có thể thấy trong `args` | Điều cần ghi nhớ |
|---|---|---|
| `java HelloArgs.java alpha beta` | Hai phần tử `alpha`, `beta`. | Shell tách theo tokens. |
| `java HelloArgs.java "alpha beta"` | Một phần tử `alpha beta`. | Dấu nháy grouping. |
| `java HelloArgs.java ""` | Một phần tử **chuỗi rỗng**. | `args.length == 1`, `args[0].isEmpty()` là `true`. |
| `java HelloArgs.java 2 10` | Hai strings `"2"`, `"10"`. | Không tự parse integers. |
| `java HelloNoArgs.java a b` | Method `main()` không nhận array. | Không phát sinh biến `args` trong method. |
| `java HelloArgs.java --help` | Một phần tử `"--help"`. | Ứng dụng tự parse `--help`. |

**Khác biệt hệ điều hành:** Bash, Zsh, PowerShell và Windows CMD có quy tắc quoting/escaping riêng cho dấu nháy, dấu backslash và wildcard. Luôn **test lệnh trên shell thực** và dùng array-based process APIs khi tạo subprocess từ chương trình khác để tránh lỗi quote/command injection.

### 12.2. Không biến CLI arguments thành secrets trong logs

Tránh viết:

```java
void main(String[] args) {
    IO.println(java.util.Arrays.toString(args)); // Chỉ demo, không log token thật.
}
```

nếu ứng dụng nhận password, API token hoặc thông tin cá nhân qua command line. Command-line arguments có thể được OS/process monitoring hoặc logs nhìn thấy. Nên dùng **mô hình cung cấp secrets do platform quản lý**, và không in raw `args` trong production diagnostics.

### 12.3. Một CLI parsing demo an toàn hơn

File `GreetingCli.java`:

```java
void main(String[] args) {
    if (args.length != 1 || args[0].isBlank()) {
        System.err.println("Usage: java GreetingCli.java <name>");
        System.exit(2);
    }
    IO.println("Xin chào, " + args[0].strip() + "!");
}
```

```bash
java GreetingCli.java "Lê Mai"
# Xin chào, Lê Mai!

java GreetingCli.java
# Usage + exit code 2.
```

**Thiết kế kiểm thử:** kiểm cả argc = 0, = 1, > 1; tên trắng, Unicode và chính sách tránh injection vào câu lệnh OS hoặc SQL nếu dữ liệu được dùng ở bước sau. **Không** ghép chuỗi args thành shell command rồi chạy lại khi chưa escaping/sanitization theo API đúng.

## 13. Phát triển từ compact source thành named class khi chương trình lớn dần

Compact source giúp nhập môn, nhưng khi có nhiều files, layers, packages, plugins, test suites và public interfaces, **ordinary classes** vẫn là cấu trúc phù hợp.

**Phiên bản compact ban đầu**, file `BudgetSmall.java`:

```java
long base = 100;

void main(String[] args) {
    long extra = args.length == 0 ? 0 : Long.parseLong(args[0]);
    IO.println("Total = " + (base + extra));
}
```

**Phiên bản named class**, file `BudgetApp.java`:

```java
package example.cli;

public final class BudgetApp {
    private final long base;

    public BudgetApp(long base) {
        this.base = base;
    }

    public static void main(String[] args) {
        long extra = args.length == 0 ? 0 : Long.parseLong(args[0]);
        BudgetApp app = new BudgetApp(100);
        System.out.println("Total = " + app.total(extra));
    }

    public long total(long extra) {
        return Math.addExact(base, extra);
    }
}
```

**Vì sao static entry point ở bản sau?** Nó làm rõ **đầu vào CLI → parse → tạo object với constructor cần args → gọi business logic**. Logic `total(...)` giờ dễ viết unit test độc lập, không lệ thuộc cách launcher tạo implicit instance. Bản named class cũng có package để các components khác có thể import.

**Không nhất thiết phải dùng static:** nếu named class có no-arg constructor phù hợp và startup không cần cấu hình dependency qua constructor, một instance `main(String[])` vẫn hợp lệ. Quyết định dựa vào **architecture/readability/testability**, không dựa trên độ mới của syntax.

### 13.1. Test logic độc lập với entry point

Lý tưởng là **parse arguments** và **business logic** tách nhau:

- `main(String[])`: kiểm số lượng arguments, parse dữ liệu, quyết định error/exit codes.
- `BudgetApp.total(long)`: tính tổng với hợp đồng rõ; tests gọi trực tiếp method.
- `BudgetApp(long)`: quản lý object state/dependencies.
- CI: chạy unit tests với edge cases (0, số âm, overflow), và một smoke test CLI.

**Đừng viết mọi business logic vào `main()` chỉ vì compact source làm source ngắn**. Một chương trình gọn là điểm vào học tập, không phải lời khuyên tổ chức code monolithic.

### 13.2. Packages/modules và tên implicit class

Với compact source, implicit class luôn ở unnamed package; bạn **không đặt** `package example.cli;` vào cùng compact source file. Khi cần named package hoặc public API library, chuyển code sang `class BudgetApp` và đặt đường dẫn phù hợp:

```text
src/main/java/example/cli/BudgetApp.java
```

Từ thư mục project gốc, một project không dùng module có thể compile thủ công:

```bash
javac --release 25 -d out src/main/java/example/cli/BudgetApp.java
java -cp out example.cli.BudgetApp 50
```

Kết quả:

```text
Total = 150
```

Đây là ví dụ named class có package và CLI, **không còn là compact source file**. `-cp out` giúp launcher tìm compiled class theo fully-qualified name.

## 14. Kiểm thử cặp `main()` / `main(String[])` bằng CLI thật

Để chứng minh **method nào được launcher gọi**, không cần giải thích bằng suy đoán. Hãy dùng một mẫu tích hợp có thể chạy từ terminal.

### 14.1. File `MainSelectionLab.java`

```java
void main() {
    IO.println("SELECTED=no-args");
}

void main(String[] args) {
    IO.println("SELECTED=args");
    IO.println("COUNT=" + args.length);
    for (int i = 0; i < args.length; i++) {
        IO.println("ARG" + i + "=" + args[i]);
    }
}
```

Chạy hai lần:

```bash
java MainSelectionLab.java
java MainSelectionLab.java alpha "beta gamma"
```

Output **kỳ vọng lần thứ nhất**:

```text
SELECTED=args
COUNT=0
```

Output **kỳ vọng lần thứ hai**:

```text
SELECTED=args
COUNT=2
ARG0=alpha
ARG1=beta gamma
```

Nếu output hiện `SELECTED=no-args` thì kết quả **không khớp** với launch protocol được đặc tả cho JDK 25–27, và phải xác minh **đang dùng JVM nào, source đang chạy nào, có compiled class cũ hay không**. Không kết luận hệ điều hành chọn overload theo số lượng args.

### 14.2. Thử bỏ `main(String[])`

Trong một bản sao lab để thử nghiệm, tạm **xóa method có tham số**, giữ lại:

```java
void main() {
    IO.println("SELECTED=no-args");
}
```

Khi chạy `java MainSelectionLab.java x y`, chương trình vẫn in **`SELECTED=no-args`**; nó không bị launcher từ chối vì có arguments nhưng entry point không nhận tham số. Từ đây phân biệt hai sự thật:

- **Có `String[]`** → launcher cấp array các arguments nếu method đó được chọn.
- **Không có `String[]`** → method chạy với **zero formal parameters**; những arguments có mặt trên CLI **không tự chảy vào logic**.

### 14.3. Bash assertions cho các trường hợp quan trọng

Ví dụ shell script người học có thể tạo **trong thư mục lab riêng** (không phải file STEP 4 tự sinh):

```bash
#!/usr/bin/env bash
set -euo pipefail

# Chạy từ thư mục chứa MainSelectionLab.java với JDK25+.
actual="$(java MainSelectionLab.java)"
expected="$(printf 'SELECTED=args\nCOUNT=0')"
test "$actual" = "$expected"

actual="$(java MainSelectionLab.java alpha "beta gamma")"
expected="$(printf 'SELECTED=args\nCOUNT=2\nARG0=alpha\nARG1=beta gamma')"
test "$actual" = "$expected"

echo "Main selection smoke tests: PASS"
```

**Không coi lệnh `echo PASS` tự nó là bài test.** Đây là smoke test có so sánh stdout thực với expected. Trong CI chính thức nên ghi exit code, JDK build và stderr, bổ sung test cases về exceptions/edge cases, đồng thời tránh lưu thông tin nhạy cảm từ user arguments.

### 14.4. Dùng JUnit khi chương trình phát triển

Một compact source file có thể đủ cho bài học, nhưng nếu muốn test **business logic** lâu dài, hãy đưa logic vào **named class** với method trả về kết quả và kiểm thử bằng JUnit Jupiter hoặc framework hiện có. **Không cần** spin-up một JVM cho mỗi phép cộng đơn giản chỉ để unit test. Phân biệt:

| Tầng kiểm thử | Kiểm gì? | Ví dụ |
|---|---|---|
| **Unit** | Logic không phụ thuộc launcher. | `BudgetApp.total(50) == 150`. |
| **CLI integration** | Entry point được chọn và arguments tới đúng method. | `java MainSelectionLab.java foo` in `COUNT=1`. |
| **Negative launch** | Sai signature/access/constructor bị từ chối. | `private main`, constructor không có no-arg. |
| **Compatibility** | Có chạy trên JDK tối thiểu không? | Compile target 25, run JDK25 và JDK27. |

**JUnit không nằm sẵn trong JDK.** Khi dùng, cần khai báo và khóa dependency/version phù hợp, rồi để Maven/Gradle/test runner chạy tests. Bài học này không yêu cầu thêm thư viện chỉ để kiểm quy tắc launch.

## 15. Ma trận negative tests: lỗi thuộc compiler hay launcher?

Các ví dụ sau là **phản ví dụ có chủ đích**. Không chép chung vào file demo cần chạy thành công.

| Ca | Source pattern | Điểm thất bại dự kiến | Cách sửa |
|---|---|---|---|
| N1 | Compact file chỉ có `void help()`. | **Compiler**: compact source không có launchable main. | Khai báo `void main()` hoặc `void main(String[])`. |
| N2 | Compact file chỉ có `int main()`. | **Compiler**: kiểu trả về không phải void; không có main hợp lệ. | Sửa return type thành `void`. |
| N3 | Compact file chỉ có `private void main()`. | **Compiler**: method private không launchable. | Xóa `private`. |
| N4 | Compact file có `package example;`. | **Compiler**: implicit class phải ở unnamed package. | Dùng named class nếu cần package. |
| N5 | Named class chỉ có `private void main()`. | **Launcher** không tìm candidate, dù source có thể compile. | Dùng non-private main phù hợp. |
| N6 | Named class có instance main nhưng chỉ constructor nhận arguments. | **Launcher** không tạo được instance. | Thêm no-arg constructor non-private hoặc static bootstrap. |
| N7 | Có `main(String[])` và `main(String...)` cùng class. | **Compiler**: trùng signature. | Chỉ giữ một dạng. |
| N8 | `main(String[] args)` truy cập `args[0]` khi rỗng. | **Runtime** `ArrayIndexOutOfBoundsException`. | Kiểm `args.length` trước. |
| N9 | Dùng `Integer.parseInt("abc")`. | **Runtime** `NumberFormatException`. | Validate/parsing và xử lý lỗi. |
| N10 | `java HelloCompact.java` với JDK trước 25 nhưng không preview. | **Compiler/source launcher** từ chối tính năng chưa final. | Dùng JDK25+ với source final; không khuyên preview như giải pháp dài hạn. |
| N11 | Gọi trần `println(...)` trong compact source JDK25+ mà không import. | **Compiler** không tìm thấy method. | Dùng `IO.println(...)` hoặc import static rõ ràng. |
| N12 | `java HelloArgs` khi chưa compile thành `.class`. | **Launcher** không tìm class. | Dùng `java HelloArgs.java` hoặc compile rồi run class. |

### 15.1. Vì sao cần phân biệt giai đoạn xảy ra lỗi?

- **Compile error** xảy ra khi source không hợp lệ với ngữ pháp/API/semantics của Java compiler; **không có class file khả dụng** từ build đó.
- **Launcher error** có thể xảy ra với **class đã biên dịch hợp lệ** nhưng entry point/constructor/classpath không phù hợp.
- **Application runtime error** xảy ra **sau khi launcher gọi main**: ví dụ mảng rỗng, parse lỗi, IO exception hoặc business logic fail.

**Không dùng `--enable-preview` như một “băng dán” cho mọi lỗi.** Cờ đó chỉ bật **preview features của đúng phiên bản JDK** khi thực sự sử dụng chúng. Compact source và instance main bản chuẩn JDK 25+ **không cần cờ**.

### 15.2. Tình huống constructor `private` thay đổi giữa bản runtime

Các hành vi chi tiết quanh **private no-arg constructor** của named classes có ghi nhận khác nhau giữa JDK 25 và JDK 27 khi launch instance main. Đừng dạy việc khai thác một hành vi tình cờ của một vendor build như là **hợp đồng Java SE ổn định**. Quy tắc thực hành **trên mọi JDK đang nhắm**:

1. Với named instance main, **đặt constructor no-arg non-private**.
2. Nếu class có constructor private để bảo vệ factory/singleton, giữ **static `main(String[])`** và xây object qua factory theo ý định.
3. Test launcher trên **đúng JDK vendor/build**, không chỉ chạy `javac`.

Với compact source, implicit class **tự có no-arg constructor**; người viết source không được khai báo constructor của implicit class bằng tên, nên nhánh xử lý này đơn giản hơn.

## 16. Compatibility: final không đồng nghĩa code chạy trên mọi JDK

| Thành phần | JDK tối thiểu / trạng thái | Điều cần nhớ |
|---|---|---|
| `public static void main(String[] args)` | Có từ Java cổ điển; vẫn là lựa chọn chuẩn. | Tương thích rộng và đặc biệt phù hợp khi làm bootstrap. |
| `void main()` instance launchable | **Final từ Java 25**. | Nếu nhắm release cũ hơn 25, không viết như feature đã chuẩn hóa. |
| `void main(String[] args)` instance launchable | **Final từ Java 25**. | JVM runtime cũng cần hỗ trợ quy tắc launch mới. |
| Compact source file không có `class` | **Final từ Java 25**. | Implicit class unnamed package/module. |
| `java.lang.IO` | **Java 25**. | Không có trên JDK 23 final APIs; tên class/package khác preview cũ. |
| Auto-import `java.base` cho compact source | **Final từ Java 25**. | Không import tùy ý third-party classes. |
| JDK 23/JEP477 | **Third Preview tại JDK23**. | Chỉ là nguồn gốc lịch sử, không dạy triển khai mới qua preview flags cũ. |

### 16.1. Class-file major version

JDK 25 compile target Java 25 thông thường tạo class file có **major version 69**, còn JDK 27 target Java 27 có **major version 71**. Nếu code dùng `--release 25`, dù compiler chạy trên JDK 27, target class files vẫn tương ứng version **69**, nhưng cần test API và startup behavior thực trên runtime 25.

```bash
javac --release 25 HelloArgs.java
javap -verbose HelloArgs.class
```

Trong output `javap`, tìm `major version: 69`. Bài viết **không dựa vào việc class name của implicit class là một API được phép import**; `HelloArgs` ở đây chỉ là tên file/class artifact mà compiler/launcher dùng để chạy.

**Đừng áp cách kiểm preview class minor = 65535 ở Java23 cho source final JDK25.** Khi dùng tính năng đã final, không cần `--enable-preview` và không cần phát hành một preview-marked binary cho tính năng này.

### 16.2. Không nhầm source compatibility với runtime compatibility

Thực hành phân biệt ba câu:

1. **Source compile được?** Compiler nhận cú pháp compact và instance main; API từ Java target tồn tại.
2. **Binary có chạy được?** JVM hỗ trợ class file version và kiểu entry point? Ví dụ runtime trước 25 không có hợp đồng instance main final.
3. **Chương trình chạy đúng?** Arguments/constructor/logic/IO đều hợp lệ với input thật?

Một công cụ build chỉ báo “compile PASS” là **chưa đủ** để xác nhận shell entry point hoạt động. Với CLI production, phải có **smoke test chạy bằng chính lệnh launcher sẽ được đóng gói hoặc deploy**.

### 16.3. Preview ở Java 23: chỉ dùng để đọc mã cũ

Trong một repository năm 2024, bạn có thể gặp:

```bash
# Minh họa lịch sử JDK 23 third preview; KHÔNG khuyên dùng mới.
javac --enable-preview --release 23 Example23.java
java --enable-preview Example23
```

Hãy xem đó như **dấu hiệu cần migration**:

- Kiểm code có dùng cú pháp `println(...)` không có `IO.` từ preview cũ.
- Đổi sang `IO.println(...)` hoặc `System.out.println(...)`.
- Biên dịch lại với **`javac --release 25`** hoặc target đang hỗ trợ, **không thêm preview flag nếu chỉ dùng JEP 512 final**.
- Chạy lại các smoke tests trên JDK mục tiêu, kiểm command-line args, overload selection và constructor.
- Không dùng trực tiếp `.class` đã build bằng preview JDK23 rồi kỳ vọng bật flag trên JDK27 sẽ làm nó tương thích.

Nếu ứng dụng còn dùng **một preview feature khác** trong JDK27, việc đó có thể đòi `--enable-preview` riêng, nhưng **không phải yêu cầu của compact source/instance main**.

## 17. CI/CD và quản trị dự án nhỏ

### 17.1. Matrix kiểm thử thực tế

| Job | Command/target | Mục tiêu PASS |
|---|---|---|
| **Toolchain check** | `java --version`, `javac --version` | JDK 25+ và vendor/build đúng policy. |
| **No-args compact** | `java HelloNoArgs.java a b` | Chạy dù có arguments, không tự đọc chúng. |
| **Args compact** | `java HelloArgs.java alpha "beta gamma"` | `args.length=2`, giữ nguyên khoảng trắng trong argument thứ hai. |
| **Varargs entry** | `java VarargsMain.java x y` | `String...` nhận 2 values. |
| **Overload selection** | `java ChooseInstance.java` | Chọn method có `String[]` ngay cả khi argc = 0. |
| **Mixed static/instance** | `java ChooseMixed.java x` | Chọn instance `main(String[])` thay vì static `main()`. |
| **Instance constructor** | `java NamedApp.java a b` | Constructor chạy trước instance `main`. |
| **Bad input** | `java AddNumbers.java ten 5` | Exit nonzero, lỗi parse rõ, không in kết quả sai. |
| **Compiled target** | `javac --release 25 ...` và `java ClassName` | Chạy được trên runtime JDK25 và JDK27 theo matrix. |
| **Production API unit** | Build tool/test runner với named class | Business logic tách khỏi startup được kiểm độc lập. |

### 17.2. Minimal Bash smoke suite

Người học có thể tạo script `verify-main.sh` trong **một thư mục chứa đúng các file minh họa**:

```bash
#!/usr/bin/env bash
set -euo pipefail

java --version

# Mỗi phép đo lại compile source in memory, không phụ thuộc .class cũ.
actual="$(java HelloNoArgs.java alpha)"
test "$actual" = "Hello từ instance main()!"

actual="$(java HelloArgs.java one "two words")"
expected="$(printf 'Số đối số = 2\nargs[0] = one\nargs[1] = two words')"
test "$actual" = "$expected"

actual="$(java ChooseMixed.java anything)"
test "$actual" = "instance main(String[]) được chọn"

# Lệnh lỗi phải trả về nonzero, không phải chỉ in thông báo.
if java AddNumbers.java ten 5 >/dev/null 2>&1; then
    echo "FAIL: invalid integer must be rejected" >&2
    exit 1
fi

echo "MAIN CONTRACT SMOKE TESTS: PASS"
```

**Không bật shell script bằng cách tự động chạy các lệnh trong workspace STEP 4**; đây là **nội dung hướng dẫn**. Khi dùng trong CI, thêm timeout cho chương trình có thể block, clean workspace, lưu version/hardware và fail job ngay nếu bất kỳ assertion nào sai.

### 17.3. Tự động hóa xây source thay vì mang JDK preview cũ

Với dự án có GitHub Actions/GitLab/Jenkins, nên:

1. Pin **JDK vendor và major release** trong CI toolchain.
2. Cấu hình **`--release 25`** hoặc minimum supported runtime tương ứng.
3. Không bật `--enable-preview` toàn repository chỉ vì bài học 2024 nhắc Java23.
4. Chạy tests cho **named modules/library components**, và CLI smoke tests cho entry class.
5. Dùng tagged builds, kết quả test và source commit để tái lập docs/artifacts.
6. Khi cập nhật runtime, kiểm **launcher precedence và constructor assumptions**; không suy luận chỉ từ version của compiler.

Đối với **production CLI** quan trọng, nên có một điểm khởi động và đường quản lý lỗi/exit code rõ ràng; compact source dùng để dạy và thử nghiệm là tốt nhưng không bắt buộc cho application architecture.

## 18. Troubleshooting: nhận diện lỗi và hướng khắc phục

| Triệu chứng | Nguyên nhân có khả năng nhất | Hành động |
|---|---|---|
| JDK 23 báo `preview feature disabled` cho `void main()` | JEP 477 mới third preview năm 2024. | Chọn JDK 25+ để dùng JEP 512 **final**, không biến preview JDK23 thành baseline mới. |
| `error: cannot find symbol: println` | `java.lang.IO` không tự import static methods trong JDK25+. | Đổi `println(...)` thành `IO.println(...)`. |
| `error: cannot find symbol: IO` | Compiler/runtime <25 hoặc code đang dùng vị trí package cũ. | Dùng JDK25+ và `java.lang.IO` chuẩn, hoặc `System.out.println`. |
| `Error: Could not find or load main class HelloArgs` | Chạy `java HelloArgs` nhưng class chưa compile/classpath sai. | `java HelloArgs.java`, hoặc `javac ...` rồi `java HelloArgs`. |
| Không có launchable main | Method sai return type, `private`, sai số/kiểu tham số. | Dùng `void main()` hoặc `void main(String[]/String...)` non-private. |
| `private void main()` hợp lệ trong named class nhưng launcher không chạy | Java class có member private hợp lệ nhưng không có **candidate**. | Đổi access, dùng một main launchable. |
| Instance main fail với constructor cần `String` | Launcher tạo object bằng **no-arg constructor**. | Cung cấp no-arg non-private, hoặc dùng static bootstrap. |
| `main()` không thấy `args` | Method không khai báo tham số, không có biến args. | Dùng `main(String[] args)` khi CLI phải nhận arguments. |
| Có hai overload nhưng `main()` không được gọi | `main(String[])` có ưu tiên cao hơn. | Chỉ giữ một entry point hoặc đổi sang helper method tên khác. |
| `args[0]` báo lỗi | Không có arguments; mảng rỗng. | Kiểm `args.length`, in usage. |
| Lệnh `java HelloArgs.java "two words"` tạo một element | Shell quote grouping. | Là hành vi đúng; đừng tự tách chuỗi có dấu cách nếu không yêu cầu. |
| Lệnh `java HelloArgs.java -Dfoo=bar` không set property | Option đứng **sau** source file, thành app argument. | Đưa `-Dfoo=bar` **trước** source file. |
| `main(String[] args)` nhận số dưới dạng text | CLI đưa vào mảng `String`. | Parse bằng `Integer/Long.parse...` rồi kiểm lỗi/overflow. |
| Named class package được nhưng compact source có `package` lại lỗi | Implicit class được đặt trong unnamed package. | Dùng ordinary class có tên khi cần package/module. |
| Code compile trên JDK27 nhưng chạy JDK25 lỗi class version | Đã tạo class major 71 khi không đặt target. | `javac --release 25` và chạy test trên JDK25 thực. |
| Cảnh báo/flag preview khi port mã năm 2024 | Source/artifact còn phụ thuộc JEP477 preview cũ hoặc preview khác. | Chuyển mã JEP512 final, kiểm các feature preview khác độc lập. |
| Javadoc không document implicit class như public API | Implicit class không có tên source để các class khác import; chỉ là entry point. | Dùng named class cho public API và library docs. |
| `java --source 25` vẫn báo syntax lỗi | Source code thật sai hoặc dùng JDK không hỗ trợ release/feature. | Kiểm `java --version`, `javac`, code và launcher diagnostics. |

**Nguyên tắc chẩn đoán:** tách lỗi **Java compiler**, **launcher/constructor**, **program arguments** và **business logic**. Không sửa nhầm bằng cách bật mọi JVM flag hoặc copy code preview cũ.

## 19. Góc nâng cao: các candidate `main` có thể được kế thừa

Theo [JLS 27 §12.1.4](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.1.4), candidate `main` có thể được khai báo **trực tiếp** hoặc **kế thừa** ở initial class. Vì vậy tên method `main` không nhất thiết xuất hiện trực tiếp trong file class được launch.

File `InheritedMain.java` (named classes, không phải compact source):

```java
class BaseMain {
    public void main(String[] args) {
        System.out.println("INHERITED ARRAY MAIN, count=" + args.length);
    }
}

class InheritedMain extends BaseMain {
    void main() {
        System.out.println("LOCAL NO-ARGS MAIN");
    }
}
```

Trên JDK 25–27, người học có thể biên dịch và launch:

```bash
javac --release 25 InheritedMain.java
java InheritedMain hello
```

Kết quả **theo quy tắc lựa chọn**:

```text
INHERITED ARRAY MAIN, count=1
```

**Giải thích:** `InheritedMain` kế thừa `main(String[])` từ `BaseMain`; mặc dù khai báo một `main()` tại chỗ, launcher vẫn chọn candidate có mảng trước. Điều này có thể gây bất ngờ nếu thư viện/base class vô tình giới thiệu một method có signature launchable.

**Production guidance:** tránh xây một hệ thống entry point dựa trên việc kế thừa và overload các methods tên `main`. Tốt hơn là có **entry point rõ ràng** và sử dụng helper methods với tên mô tả ý nghĩa. Đây là bài nâng cao để hiểu đặc tả, không phải pattern cần nhân rộng.

### 19.1. Có bao nhiêu dạng `main` được Java 25 chấp nhận?

Nếu chỉ tính các lựa chọn độc lập:

- 3 mức truy cập hợp lệ: **`public`, `protected`, package-private**.
- 2 hình thức: **`static` hoặc instance**.
- 2 dạng tham số: **không có**, hoặc **một mảng `String[]`**.

Ta có **3 × 2 × 2 = 12 hình thức** launchable candidate. `String...` là **một cách viết khác cho `String[]`**, **không** cộng thêm 6 chữ ký mới. Những method `private` hoặc trả kiểu khác `void` không được tính.

Đây cũng là lý do ngôn ngữ Java mới cho phép nhiều kiểu entry point hơn trước, nhưng **sự linh hoạt không buộc ta phải sử dụng tất cả biến thể**. Với code team quy mô lớn, **`public static void main(String[])` vẫn dễ nhận biết** và thích hợp.

## 20. Bài tập thực hành theo cấp độ

### Bài 1 — Chương trình không tham số

Viết file compact `HelloNoArgs.java` chỉ gồm `void main()` in `Xin chào`. Chạy với JDK 25+, không dùng preview flags. Chứng minh file source không cần tường minh khai báo `class`.

**Điểm đạt:** `java HelloNoArgs.java` chạy, output chính xác.

### Bài 2 — Truyền arguments tới instance method

Viết `void main(String[] args)` in `args.length` và từng `args[i]`. Chạy với ba arguments, trong đó có một giá trị chứa dấu cách.

**Điểm đạt:** dấu nháy shell giữ được argument nhiều từ trong một phần tử.

### Bài 3 — Không có arguments

Chạy một chương trình có `void main(String[] args)` nhưng không truyền gì. Sau đó cho code đọc `args[0]` mà không kiểm tra để quan sát negative case trong project thử nghiệm.

**Điểm đạt:** hiểu mảng rỗng và cách kiểm `args.length` trước khi index.

### Bài 4 — `String... args`

Đổi signature từ `String[] args` sang `String... args` mà không sửa business logic. Vì sao CLI output không đổi? Hãy thử khai báo cả hai method trong cùng class và ghi compiler error.

**Điểm đạt:** giải thích varargs/array là cùng signature launcher.

### Bài 5 — Hai instance methods

Tạo file có cả `void main()` và `void main(String[])`, mỗi method in thông báo khác nhau. Chạy với **0** và **2** arguments.

**Điểm đạt:** lần nào cũng chọn `main(String[])`, không phụ thuộc `args.length`.

### Bài 6 — Static và instance trộn lẫn

Tạo `static void main()` và `void main(String[])`. Dự đoán method được gọi trước khi chạy.

**Điểm đạt:** instance `main(String[])` thắng static `main()`.

### Bài 7 — Lifecycle của instance

Tạo một **named class** có constructor no-args in thông báo và instance `main(String[])` đọc một field khởi tạo trong constructor.

**Điểm đạt:** output chứng minh constructor chạy trước instance main; class compile/run JDK25+.

### Bài 8 — Không có constructor thích hợp

Một named class có only constructor `App(String config)` và `void main()`. Nó compile được không? Launcher có gọi được không? Đề xuất cách sửa.

**Điểm đạt:** phân biệt compiler với launcher; cung cấp no-args non-private hoặc static bootstrap.

### Bài 9 — Sai access modifier

So sánh `private void main()` ở compact source với ở named class. Nếu không có main nào khác, compiler/launcher báo lỗi ở giai đoạn nào?

**Điểm đạt:** compact cần một main launchable nên compile fail; named class có thể compile nhưng launch fail.

### Bài 10 — Lệnh `java` và `javac`

Chạy một compact file theo hai cách: `java File.java` và `javac --release 25 File.java` rồi `java File`. Phân biệt compilation-in-memory với file class lưu ra đĩa.

**Điểm đạt:** hiểu cả hai workflow, runtime cùng JDK release.

### Bài 11 — `java.lang.IO` bản final

Tạo source với `IO.println(...)`, rồi cố thay bằng `println(...)` không có static import. Khi nào cần `import static java.lang.IO.println;`?

**Điểm đạt:** không dùng kiến thức preview `java.io.IO` của Java 23.

### Bài 12 — Tính tổng có validation

Xây `AddNumbers.java` nhận đúng hai arguments, parse kiểu `long` và dùng `Math.addExact`. Test các ca argc = 0/1/2/3, input không phải số và overflow.

**Điểm đạt:** exit nonzero khi invalid, không âm thầm trả kết quả sai.

### Bài 13 — JVM property so với program argument

So sánh `java -Dmode=test HelloArgs.java x` với `java HelloArgs.java -Dmode=test x`. Kiểm bằng `System.getProperty("mode")` và `Arrays.toString(args)`.

**Điểm đạt:** biết option JVM đặt **trước** filename, arguments đặt **sau** filename.

### Bài 14 — Migrate từ Java23 preview sang Java25+

Một bài giảng năm 2024 dùng `--enable-preview` và `println("Hello")` trong implicitly declared class. Chỉ ra **hai thay đổi cụ thể** cần làm cho cách viết ổn định ở JDK25+.

**Điểm đạt:** bỏ preview flags, dùng `IO.println` hoặc `System.out.println` bản chuẩn.

### Bài 15 — Chuyển thành ordinary class

Cho một compact source có field, helper method và `void main(String[])`. Hãy chuyển nó thành named class trong package `example.cli` và thêm unit test cho helper. Có thể giữ instance main không?

**Điểm đạt:** named instance main vẫn hợp lệ nếu có constructor no-args truy cập được; hoặc dùng static composition root để quản lý dependencies.

### Bài 16 — Chọn entry point khi kế thừa

Cho class `BaseMain` có `public void main(String[])`, subclass có `void main()`. Dự đoán launcher gọi method nào khi launch subclass và giải thích theo JLS.

**Điểm đạt:** candidate kế thừa `main(String[])` thắng local `main()`.

### Bài 17 — Chính sách team và khả năng nâng cấp

Thiết kế checklist cho một CLI nhỏ viết bằng JDK25 final: toolchain, signature, input validation, error codes, classpath, regression tests và kế hoạch chuyển sang packages/modules nếu cần.

**Điểm đạt:** không phụ thuộc preview JDK23, có source-level compatibility và smoke tests thật.

## 21. Đáp án định hướng và rubric

### 21.1. Đáp án nhanh

| Nhóm bài | Đáp án cốt lõi |
|---|---|
| **1–3** | `void main()` hợp lệ, không nhận args; `void main(String[])` nhận mảng, argc=0 khi không có đối số và không đọc phần tử 0 nếu rỗng. |
| **4–6** | `String...` và `String[]` cùng signature; method có array được chọn trước no-args dù static/instance. |
| **7–9** | Instance main cần object/no-arg constructor; compact có constructor mặc định; `private main` không launchable. |
| **10–11** | `java File.java` compile trực tiếp; `javac --release 25` tạo class; `java.lang.IO` dùng `IO.println` trên JDK25+. |
| **12–13** | Parse/validate arguments; `Math.addExact`; JVM options trước source filename, program args sau. |
| **14–15** | JEP512 final JDK25 nên không preview flags; port IO theo final, dùng named class cho package/API hoặc DI. |
| **16–17** | Inherited `main(String[])` được ưu tiên; team policy có smoke tests, release pinning và lifecycle rõ. |

### 21.2. Tiêu chí chấm điểm

| Tiêu chí | Trọng số | Mức đạt |
|---|---:|---|
| **Nhận diện phiên bản** | 15% | Phân biệt JDK23 preview với JDK25+ final, IO đúng package. |
| **Hai dạng instance main** | 20% | Viết, chạy `main()` và `main(String[])`; hiểu args/varargs. |
| **Launcher precedence** | 20% | Dự đoán đúng overload với static/instance, argc 0/2. |
| **Object lifecycle/access** | 15% | Named class, no-arg constructor, non-private method, static bootstrap. |
| **CLI correctness** | 15% | Validation, quoting, error codes, no secret logging. |
| **Toolchain/testing** | 15% | Source-file mode, `--release 25`, CI smoke tests, compatibility. |

**Tổng: 100%.** Không cho điểm đầy đủ chỉ vì chương trình biên dịch nếu người học **chưa chứng minh** main nào thực sự chạy và arguments có đi vào đúng method không.

## 22. Checklist trước khi dùng compact source trong sản phẩm

```text
[ ] Biết Java 23/JEP477 chỉ là Third Preview lịch sử.
[ ] Dùng JDK25+ cho JEP512 Compact Source Files and Instance Main Methods final.
[ ] Không bật --enable-preview nếu chỉ sử dụng JEP512 stable.
[ ] Đã ghi JDK vendor, major/patch/build và minimum runtime support.
[ ] Biết compact file không cần khai báo class, nhưng vẫn là Java class ngầm.
[ ] Compact source nằm unnamed package/module; không khai báo package.
[ ] Không tham chiếu tên implicit class như một public API để import/new.
[ ] Mỗi compact source phải có ít nhất một launchable main.
[ ] Nếu CLI không cần arguments, void main() hợp lệ.
[ ] Nếu CLI cần arguments, void main(String[] args) hoặc String... args hợp lệ.
[ ] Một String[] không bao giờ tự chuyển giá trị sang int/long.
[ ] Không đọc args[0] khi chưa kiểm args.length.
[ ] Biết main(String[]) được chọn trước main() dù không truyền args.
[ ] Biết chọn static/instance sau khi chọn signature, không mặc định static thắng.
[ ] Không khai báo main(String[]) và main(String...) cùng class.
[ ] main phải trả void và không private; public/protected/package được phép.
[ ] Instance main trong named class có no-arg constructor non-private rõ ràng.
[ ] Dùng static bootstrap khi cần constructor có tham số/dependency injection.
[ ] JDK25+ gọi IO.println thay vì println không import static.
[ ] Không dùng java.io.IO preview JDK23 như cách được khuyến nghị mới.
[ ] Hiểu java File.java khác java File sau khi javac đã build class.
[ ] Khi target Java25, dùng javac --release 25 và test runtime JDK25 thực.
[ ] JVM options (-D/--...) đặt trước tên source file, app args đặt sau.
[ ] Quote arguments chứa dấu cách đúng shell, không tự ý split.
[ ] Có invalid input/overflow/exit-code tests cho CLI.
[ ] Không log secrets/raw arguments không an toàn.
[ ] Source/file/JVM version được pin trong CI và reproducible.
[ ] Có smoke tests cho startup method/constructor/args selection.
[ ] Có kế hoạch chuyển compact program thành named class khi project lớn.
[ ] Code lỗi, preview lịch sử và negative fixtures không bị ship nhầm.
```

## 23. Tóm tắt trực quan: chọn loại entry point nào?

| Nhu cầu | Cú pháp | Nên chọn khi |
|---|---|---|
| In kết quả/tác vụ cố định, không cần CLI args | `void main()` trong compact source | Bài tập, demo, chương trình ngắn, JDK25+. |
| Đọc một hoặc nhiều CLI arguments | `void main(String[] args)` trong compact source | CLI đơn giản, parse/validate args rõ ràng. |
| Dùng varargs với cùng semantics | `void main(String... args)` | Ưa cú pháp `...`; không có lợi thế launch riêng. |
| Entry point nằm trong named class, state nhỏ | `void main(String[] args)` trong named class | Có constructor không tham số phù hợp, muốn instance state. |
| Entry point tạo service object với dependencies | `public static void main(String[] args)` | Ứng dụng lớn, DI/config, public tooling, legacy compatibility. |
| Có cả `main()` và `main(String[])` | Launcher chọn **`String[]`** | Chỉ để hiểu overload/legacy; tránh nhiều entry points trong production. |
| Chỉ có `private main`/`int main`/constructor nhận tham số | **Không phải entry point hợp lệ** trong trường hợp không có candidate khác | Sửa method/constructor thay vì thêm preview flags. |

### 23.1. Quy tắc nhớ ngắn

> **Có mảng thì chọn `main(String[])`; không có mảng mới chọn `main()`. Sau khi chọn, `static` thì gọi trực tiếp, instance thì tạo đối tượng.**

Quy tắc này **không thay đổi** chỉ vì command line có 0 hay 10 arguments. `main()` không nhận mảng, nhưng vẫn chạy khi user truyền thêm command-line tokens.

## 24. Kết luận áp dụng cho Java hiện hành

**Java 23** đóng vai trò **bước preview lịch sử** cho *Implicitly Declared Classes and Instance Main Methods*. Đến **Java 25**, [JEP 512](https://openjdk.org/jeps/512) đã hoàn tất, trở thành **Compact Source Files and Instance Main Methods** với những biểu đạt ngắn gọn như `void main()` và `void main(String[] args)`; các khả năng này **tiếp tục áp dụng trên JDK 27**. Không cần preview/incubator options để dùng chính tính năng này.

Hai biến thể **có hoặc không có `String[]`** khác nhau ở **giao diện nhận program arguments**:

- **`void main()`** thích hợp cho chương trình không có yêu cầu CLI arguments.
- **`void main(String[] args)`** thích hợp cho chương trình cần xử lý tokens command line, kèm kiểm tra số lượng, kiểu, phạm vi giá trị và lỗi.
- **`void main(String... args)`** là cách viết varargs cùng kiểu mảng, không phải một overload có thứ tự khác.

Khi cả hai signature cùng tồn tại, **launcher ưu tiên `main(String[])`**, ngay cả nếu no-args là static và array signature là instance. Với instance main, JVM/launcher cần khởi tạo object; implicit class có constructor mặc định, còn named class cần constructor không tham số phù hợp. **Không nhầm tính hợp lệ của một Java method với điều kiện để Java launcher chọn nó.**

**Cách triển khai được khuyến nghị năm 2026**: dùng JDK 25 LTS hoặc JDK còn được vendor hỗ trợ; học compact source trên code ngắn; dùng `IO.println(...)` từ `java.lang.IO` bản final; biên dịch target rõ với `--release`, chạy CLI smoke tests; khi ứng dụng phát triển thành API/service nhiều modules, **chuyển sang named class và entry point thích hợp**, không gắng giữ mọi thứ trong một compact source.

## 25. Tài liệu chính thức và nguồn kiểm chứng

1. [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — tính năng được hoàn thiện trong JDK 25, cú pháp chuẩn và mục tiêu giảm boilerplate.
2. [Oracle JDK 27 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html) — implicit class, `void main()`, `void main(String[] args)`, I/O, automatic imports, source-file invocation, selection rules.
3. [Oracle JDK 25 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — tài liệu bản final đầu tiên, đối chiếu hành vi khi triển khai trên JDK 25 LTS.
4. [Java Language Specification SE 27 §12.1.4 — Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.1.4) — định nghĩa candidate, quyền truy cập, kiểu trả về, static/instance và **ưu tiên String[] trước no-args**.
5. [Java Language Specification SE 27 §8.1.8 — Implicitly Declared Classes](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.1.8) — class ngầm, unnamed package, constructor, member restrictions.
6. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — source-file mode, program arguments, options, class launch, `--source`.
7. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release N`, source/API/bytecode target, compiler diagnostics.
8. [Oracle JDK 27 — The javap Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html) — kiểm bytecode, major/minor class file version sau khi compile.
9. [Oracle JDK 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — JEP 512 final, `java.lang.IO` và thay đổi liên quan đến `println`.
10. [Oracle JDK 27 — java.lang.IO API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/IO.html) — `IO.println`, `IO.print` và `IO.readln`.
11. [OpenJDK — JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) — giai đoạn **JDK 23 preview**, chỉ dùng đối chiếu lịch sử.
12. [Oracle JDK 23 — Implicitly Declared Classes and Instance Main Methods](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html) — cú pháp/thay đổi đã từng là preview JDK 23, không dùng như hướng dẫn production mới.
13. [OpenJDK — JEP 495: Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495) — giai đoạn JDK 24 trước khi final.
14. [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — module import final từ JDK 25, liên hệ với implicit import `java.base` của compact source.
15. [OpenJDK — JEP 458: Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458) — source-file launcher và phát triển chương trình nhỏ qua nhiều source files.
16. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — cân nhắc LTS, vendor updates và minimum runtime khi triển khai.

> **Giới hạn công việc STEP 4:** Các file `HelloNoArgs.java`, `HelloArgs.java`, `ChooseMixed.java` và những tên tương tự là **ví dụ được viết trong Markdown để người học tự tạo**; worker **không tạo thêm source files trong workspace, chưa chạy compiler/JVM/smoke tests và chưa thực hiện Content QA chuyên môn STEP 6**. Mọi output được ghi là **kỳ vọng cần xác minh** với JDK/toolchain đích; bước QA và test thực tế diễn ra riêng.
