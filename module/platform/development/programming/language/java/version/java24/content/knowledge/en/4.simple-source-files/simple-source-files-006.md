# Quy tắc khởi tạo đối tượng và lựa chọn `main` khi khởi chạy

> **Phạm vi:** Tệp nguồn đơn giản (*simple source files*) và instance `main` trong **Java 24 — JEP 495, Fourth Preview**. Từ **Java 25 — JEP 512**, tính năng đã **chính thức** với tên *Compact Source Files and Instance Main Methods*. Quy tắc chọn `main` và tạo đối tượng trình bày dưới đây vẫn có giá trị khi phát triển trên JDK hiện hành. Mọi lệnh dùng JDK 24 chỉ dành cho tái hiện/kiểm tra tương thích: Java 24 là bản **non-LTS** đã kết thúc vòng cập nhật thông thường; ứng dụng được bảo trì dài hạn nên dùng bản JDK còn nhận bản vá, chẳng hạn **Java 25 LTS**.

## 1. Có thể có `main` mà không khai báo `class`

Trước khi có JEP 495, chương trình Java khởi chạy theo dạng phổ biến là `public static void main(String[] args)` trong một lớp tường minh. Java 24 bổ sung hai khả năng **preview** để viết chương trình nhỏ dễ đọc hơn:

1. **Tệp nguồn đơn giản:** Viết field và method ở cấp tệp, không cần khai báo lớp bao ngoài. Compiler **tự khai báo một lớp ngầm định** để chứa các thành viên này.
2. **Instance `main`:** Điểm vào chương trình có thể là phương thức không `static`; `main` cũng có thể không có tham số và không nhất thiết `public`.

Ví dụ lưu thành `Greeting.java`:

```java
String greeting = "Xin chào Java!";

void main() {
    System.out.println(greeting);
}
```

`greeting` thực chất là **field của đối tượng**; `main()` là **phương thức instance**. Khi launcher chọn `main()`, nó **tạo một đối tượng của lớp ngầm định** rồi mới gọi phương thức.

**Chạy trên JDK 24 — chỉ để nghiên cứu phiên bản preview:**

```sh
java --enable-preview Greeting.java
```

**Chạy trên JDK 25 trở lên — cú pháp đã ổn định:**

```sh
java Greeting.java
```

Kết quả mong đợi trong cả hai trường hợp:

```text
Xin chào Java!
```

Các ví dụ dùng `System.out.println` vì cú pháp này ổn định xuyên phiên bản. **Không nên sao chép máy móc ví dụ I/O của JDK 24 sang JDK 25:** tiện ích `java.io.IO` từng tự được nhập ở simple source file Java 24 đã được thay bằng `java.lang.IO` trong Java 25; cú pháp mới là `IO.println(...)`.

## 2. Lớp ngầm định được tạo ra có đặc điểm gì?

Khi tệp có khai báo phương thức ở cấp tệp (không nằm trong lớp tường minh), compiler xử lý nó như một *simple/compact compilation unit* và tạo **implicitly declared class**.

| Thuộc tính | Quy tắc |
| --- | --- |
| Vị trí | Lớp top-level thuộc **unnamed package**, trong **unnamed module** |
| Kế thừa | `extends Object`, không triển khai interface |
| Tính kế thừa | Lớp là `final` |
| Constructor | Chỉ có **default constructor không tham số** do compiler sinh |
| Thành viên | Các field, method và kiểu thành viên khai báo tại cấp tệp trở thành thành viên của lớp |
| Khả năng truy cập theo tên | **Không thể nhắc tên lớp ngầm định trong mã nguồn Java** để `new`, kế thừa hay tham chiếu tĩnh |
| Điểm vào | Phải khai báo ít nhất một **candidate `main`** có thể khởi chạy; nếu không compiler báo lỗi |

Không thể tự viết constructor cho lớp ngầm định, cũng không thể đặt các khối **instance initializer** `{ ... }` hoặc **static initializer** `static { ... }` ở cấp tệp. Tuy nhiên, **field initializer** vẫn hợp lệ và chạy theo cơ chế khởi tạo thông thường:

```java
static int commonCount = 10;  // Khởi tạo field tĩnh khi lớp được khởi tạo.
int localCount = 1;           // Khởi tạo field instance khi có đối tượng.

void main() {
    System.out.println(commonCount + localCount);
}
```

Lớp ngầm định không thể được gọi bằng tên trong source, nhưng JDK vẫn tạo/nhận diện class file để launcher khởi chạy. Tên class file được chọn từ tên tệp (ví dụ `Greeting.class`) là **chi tiết hiện thực**; không nên thiết kế API hoặc phụ thuộc thư viện dựa vào tên lớp này.

## 3. Thế nào là một `main` hợp lệ để launcher cân nhắc?

Một phương thức là **candidate `main`** khi đáp ứng **đồng thời**:

- Tên là `main`, kiểu trả về là **`void`**.
- Có **không tham số** hoặc **đúng một tham số `String[]`** (viết `String... args` tương đương `String[] args`).
- Mức truy cập là **`public`**, **`protected`** hoặc **package access** (không viết access modifier). **`private` không phải candidate**.
- Có thể là **`static` hoặc instance**. `throws` được phép.

| Khai báo | Candidate? | Ghi chú |
| --- | --- | --- |
| `public static void main(String[] args)` | Có | Dạng truyền thống vẫn hoạt động |
| `static void main(String... args)` | Có | Varargs tương đương `String[]` |
| `void main(String[] args)` | Có | Instance `main`, nhận đối số |
| `protected void main()` | Có | Instance `main`, không tham số |
| `static void main()` | Có | Static `main`, không tham số |
| `void main() throws Exception` | Có | Launcher không yêu cầu bỏ `throws` |
| `private void main()` | **Không** | `private` không tham gia lựa chọn |
| `int main()` | **Không** | Phải trả về `void` |
| `void main(int value)` | **Không** | Kiểu tham số không phù hợp |
| `void main(String a, String b)` | **Không** | Có hai tham số |

Đừng nhầm **candidate** với **được chọn**: một lớp có thể khai báo **nhiều overload `main` hợp lệ**, và launcher vẫn chỉ chọn **một**.

Trong *simple/compact source file*, nếu không có candidate `main`, compiler báo lỗi ngay. Với lớp tường minh, một lớp không có `main` vẫn có thể hợp lệ để biên dịch thành thư viện, nhưng **không thể khởi chạy trực tiếp bằng lớp đó**.

## 4. Launcher chọn `main` nào trước?

Thứ tự ưu tiên được xác định theo **chữ ký tham số**:

1. Nếu có candidate `main(String[])` hoặc `main(String...)`, **chọn phương thức này**.
2. Nếu không có candidate nhận `String[]`, chọn candidate **`main()` không tham số**.
3. Nếu không có candidate thuộc hai nhóm trên, **khởi chạy thất bại**.

**`static` hay instance, `public` hay package access không quyết định độ ưu tiên.** Dù người dùng **không** nhập đối số, `main(String[])` vẫn thắng `main()`: khi đó `args` là mảng rỗng, **không phải `null`**.

```mermaid
flowchart TD
    A["Khởi chạy lớp hoặc tệp nguồn"] --> B["Tải/liên kết/khởi tạo lớp"]
    B --> C{"Có candidate main(String[])/main(String...)? "}
    C -->|Có| D["Chọn main(String[])"]
    C -->|Không| E{"Có candidate main()?"}
    E -->|Có| F["Chọn main()"]
    E -->|Không| G["Báo lỗi điểm vào"]
    D --> H{"main được chọn là static?"}
    F --> H
    H -->|Có| I["Gọi trực tiếp; không tạo đối tượng vì main"]
    H -->|Không| J["Tạo đối tượng bằng constructor không tham số"]
    J --> K["Khởi tạo field instance"]
    K --> L["Gọi main trên đối tượng"]
```

Sơ đồ mô tả các bước quan sát được về lựa chọn và khởi tạo. JVM có nhiều bước nạp/liên kết chi tiết hơn; phần quan trọng là **class initialization đi trước**, **constructor/instance initialization chỉ diễn ra nếu cần instance `main`**.

### Ví dụ A: `main(String[])` static thắng `main()` instance

Lưu thành `ChooseStatic.java`:

```java
String state = trace("Khởi tạo instance field");

static String trace(String message) {
    System.out.println(message);
    return message;
}

void main() {
    System.out.println("main() instance");
}

static void main(String[] args) {
    System.out.println("main(String[]) static; args = " + args.length);
}
```

Chạy trên JDK 25 trở lên:

```sh
java ChooseStatic.java
```

Kết quả:

```text
main(String[]) static; args = 0
```

Dù có `void main()` instance, **launcher chọn phiên bản có `String[]`**. Vì phương thức được chọn là **static**, không có đối tượng `ChooseStatic` nào được launcher tạo ra, nên lời in trong field initializer **không xuất hiện**.

Chạy lại với tham số:

```sh
java ChooseStatic.java Alice 42
```

Kết quả:

```text
main(String[]) static; args = 2
```

### Ví dụ B: `main(String[])` instance thắng `main()` static

Lưu thành `ChooseInstance.java`:

```java
String state = trace("Khởi tạo instance field");

static String trace(String message) {
    System.out.println(message);
    return message;
}

static void main() {
    System.out.println("main() static");
}

void main(String[] args) {
    System.out.println("main(String[]) instance; args = " + args.length);
}
```

Chạy:

```sh
java ChooseInstance.java Bob
```

Kết quả:

```text
Khởi tạo instance field
main(String[]) instance; args = 1
```

Lựa chọn vẫn dựa trên `String[]`, dù phương thức đó **không static**. Launcher phải tạo đối tượng trước, nên field initializer chạy.

### Ví dụ C: Không có overload nhận `String[]`

```java
// OnlyNoArgs.java
static void main() {
    System.out.println("Chạy static main() không tham số");
}
```

```sh
java OnlyNoArgs.java ignored
```

Kết quả:

```text
Chạy static main() không tham số
```

Launcher không truyền `ignored` vào `main()`, vì phương thức không nhận tham số. Nếu chương trình phải nhận đối số CLI, hãy khai báo `main(String[] args)`.

**Không thể đồng thời khai báo `void main(String[] args)` và `void main(String... args)` trong cùng lớp**: đó là cùng chữ ký Java. Tương tự, không thể khai báo cả `static void main()` và `void main()` trong cùng lớp; `static` không làm thay đổi chữ ký dùng để overload.

## 5. Thứ tự khởi tạo: static field, constructor, instance field, `main`

Khi JVM khởi chạy một lớp, nó tải/liên kết và **khởi tạo lớp** trước khi gọi phương thức điểm vào. Khởi tạo lớp xử lý **static field initializer** (và static initializer nếu có trong lớp tường minh) theo thứ tự văn bản. Sau đó:

- Nếu chọn **static `main`**, JVM **gọi trực tiếp**, không tạo đối tượng của lớp chỉ để gọi `main`.
- Nếu chọn **instance `main`**, launcher **tạo một instance bằng constructor không tham số hợp lệ**. Quá trình tạo instance làm các field instance được khởi tạo theo quy tắc Java, rồi `main` chạy trên đối tượng đó.
- Nếu khởi tạo lớp, constructor hoặc field initializer ném lỗi, tiến trình có thể kết thúc **trước khi `main` bắt đầu**; không có cơ chế tự bỏ qua lỗi để thử một overload `main` khác.

### Ví dụ thể hiện thứ tự

Lưu thành `StartupOrder.java`:

```java
static String shared = trace("1. Khởi tạo static field");
String personal = trace("2. Khởi tạo instance field");

static String trace(String value) {
    System.out.println(value);
    return value;
}

void main() {
    System.out.println("3. Gọi instance main()");
    System.out.println("shared = " + shared);
    System.out.println("personal = " + personal);
}
```

Chạy trên JDK 25 trở lên:

```sh
java StartupOrder.java
```

Kết quả:

```text
1. Khởi tạo static field
2. Khởi tạo instance field
3. Gọi instance main()
shared = 1. Khởi tạo static field
personal = 2. Khởi tạo instance field
```

Trong **simple/compact source file**, bạn không được viết constructor hoặc initializer block tường minh của lớp ngầm định. Có thể khởi tạo trạng thái qua **biểu thức gán field**, hoặc chuyển thành lớp tường minh khi cần điều khiển constructor/invariants rõ ràng.

Điểm dễ nhầm: `static` field được khởi tạo **kể cả khi `main` được chọn là instance**; `instance` field chỉ được khởi tạo khi có đối tượng. Lớp ngầm định được khởi tạo theo cơ chế class thông thường, không tạo đối tượng ngay khi compiler đọc tệp.

## 6. Khi nào constructor không tham số là bắt buộc?

### Với tệp nguồn đơn giản/compact

Lớp ngầm định **được cấp sẵn default constructor không tham số**. Bạn không cần và không thể tự viết:

```java
// QuickCheck.java
int count = 3;

void main() {
    System.out.println("count = " + count);
}
```

`java QuickCheck.java` trên JDK 25+ chạy được; launcher dùng default constructor của lớp ngầm định rồi gọi instance `main()`.

### Với lớp tường minh

Instance `main` **không dành riêng** cho tệp nguồn đơn giản. Một lớp bình thường cũng có thể khai báo instance `main` với Java 24 preview/Java 25+ final:

```java
// ExplicitApp.java
class ExplicitApp {
    private final String message;

    ExplicitApp() { // Constructor không tham số, package access
        message = "Đã tạo đối tượng";
    }

    void main() {
        System.out.println(message);
    }
}
```

```sh
# JDK 25+
java ExplicitApp.java
```

Kết quả:

```text
Đã tạo đối tượng
```

Nếu một lớp tường minh **chỉ** khai báo constructor có tham số, launcher **không có đối số để truyền cho constructor** khi gọi instance `main`; chương trình không khởi chạy instance `main` thành công. Để khởi chạy kiểu này, bảo đảm có **constructor không tham số có thể truy cập** (public/protected/package access) và quá trình tạo đối tượng hoàn tất thành công.

Ví dụ sửa lớp có constructor yêu cầu tham số:

```java
class ServiceRunner {
    private final String environment;

    ServiceRunner(String environment) {
        this.environment = environment;
    }

    // Constructor mà launcher có thể dùng
    ServiceRunner() {
        this("development");
    }

    void main() {
        System.out.println("Môi trường: " + environment);
    }
}
```

**Lưu ý thực tế:** `private` constructor không tham số không đáp ứng yêu cầu launcher đối với instance `main`. Không dựa vào việc Java reflection ở nơi khác có thể mở quyền truy cập constructor để suy ra launcher sẽ làm tương tự. Nếu trạng thái khởi tạo phức tạp hoặc cần dependency injection, một **static `main(String[])` rõ ràng** thường dễ kiểm soát hơn: tự tạo object và xử lý lỗi trước khi gọi service.

## 7. Cách chạy đúng trên JDK 24 và JDK 25+

### Tái hiện trên JDK 24: preview của JEP 495

```sh
java --version
javac --version

# Chạy trực tiếp source-file mode
java --enable-preview StartupOrder.java

# Hoặc biên dịch rồi chạy class
javac --enable-preview --release 24 StartupOrder.java
java --enable-preview StartupOrder
```

Các lệnh này đòi hỏi **JDK 24** cho compiler lẫn launcher. Khi biên dịch mã dùng preview trong Java 24, class file có thể mang minor version preview `65535`; **không chuyển nguyên class file preview của Java 24 sang JDK mới hơn**.

### Dùng hiện nay trên JDK 25 LTS hoặc bản mới hơn được hỗ trợ

```sh
java --version
javac --version

# Chạy trực tiếp source-file mode
java StartupOrder.java

# Hoặc biên dịch rồi chạy
javac --release 25 StartupOrder.java
java StartupOrder
```

Hai lệnh cuối giả định dùng **compiler/runtime JDK 25** cho ví dụ `--release 25`; với JDK mới hơn hãy chọn `--release` phù hợp. Sau khi tính năng thành final, ví dụ chỉ dùng compact source file và instance `main` **không cần `--enable-preview`**. Một dự án có dùng *preview khác* thì vẫn phải xét cờ riêng theo phiên bản đích.

Việc tệp Java 24 có tên *simple source file* và Java 25 có tên *compact source file* chỉ phản ánh quá trình hoàn thiện tính năng. **Quy tắc lựa chọn `main` và khởi tạo instance được giữ lại trong Java 25+**.

## 8. Tình huống cần thiết kế điểm vào rõ ràng

### Trường hợp 1: Ứng dụng CLI nhận tham số

Ưu tiên `main(String[] args)` để có thể kiểm tra và phân tích đối số:

```java
// TaskCli.java
void main(String[] args) {
    if (args.length != 1) {
        System.err.println("Cách dùng: java TaskCli.java <tên-tác-vụ>");
        return;
    }

    System.out.println("Đang xử lý tác vụ: " + args[0]);
}
```

Chạy `java TaskCli.java daily` trên JDK 25+. Launcher tạo đối tượng để gọi instance `main(String[])`, và `args[0]` nhận giá trị `daily`. Nếu chương trình nhỏ không cần đối số, `void main()` có ít phần phải giải thích hơn.

### Trường hợp 2: Muốn tránh side effect khởi tạo trước main

Nếu lớp có instance field khởi tạo tài nguyên, **đừng giả định `main()` sẽ chạy trước initializer**. Thay vào đó, tổ chức luồng một cách tường minh:

```java
// Boot.java
class Boot {
    public static void main(String[] args) {
        // Đọc cấu hình/validate trước, rồi mới tạo đối tượng.
        App app = new App(args);
        app.run();
    }
}

class App {
    private final String[] args;

    App(String[] args) {
        this.args = args;
    }

    void run() {
        System.out.println("Nhận " + args.length + " đối số");
    }
}
```

Dạng lớp tường minh này thuận tiện khi ứng dụng mở rộng thành nhiều module, cần dependency injection, log khởi tạo hoặc quản trị vòng đời tài nguyên. Việc tạo `App` do chương trình quyết định thay vì gắn vào protocol khởi chạy `main`.

### Trường hợp 3: Công cụ build / test / triển khai yêu cầu điểm vào truyền thống

Một số công cụ hoặc plugin có thể giả định một entry point `public static void main(String[])`, dù Java 25+ cho phép các dạng khác. Khi đóng gói JAR hoặc chạy framework, hãy kiểm tra **launcher và plugin thực tế** thay vì dựa vào khả năng của lệnh `java` thuần. Dạng truyền thống vẫn được hỗ trợ và là lựa chọn tương thích tốt trong ứng dụng nhiều thành phần.

Không cần bật Stream Gatherers, Class-File API, cải tiến virtual threads, AOT Class Loading & Linking hay API mật mã hậu lượng tử để dùng cách chọn `main` này. Đó là **các khả năng JDK độc lập**: việc chọn điểm vào chỉ phụ thuộc **chữ ký `main` và quy tắc khởi tạo JVM**, còn tình trạng hỗ trợ của mỗi API/cơ chế phải kiểm tra riêng khi nâng cấp.

## 9. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách giải quyết |
| --- | --- | --- |
| JDK 24 báo lỗi preview cho `void main()` ở tệp nguồn đơn giản | Chưa bật preview | Dùng `java --enable-preview File.java` hoặc `javac --enable-preview --release 24` khi tái hiện trên JDK 24 |
| JDK 25+ không tìm thấy `main` | Chỉ có `main(int)`, `int main()`, `private main()` hoặc không có candidate | Khai báo một `void main()` hoặc `void main(String[])` có access hợp lệ |
| `main()` không chạy như mong đợi | Đã có candidate `main(String[])` ưu tiên hơn | Xóa/đổi tên overload hoặc đặt logic chung vào method riêng rồi gọi từ main được chọn |
| Không thấy field initializer instance được gọi | Launcher chọn **static `main`** | Kiểm tra overload nào được chọn; muốn khởi tạo object thì dùng instance main hoặc `new` tường minh |
| Lỗi khi gọi instance `main` của lớp tường minh | Không có constructor không tham số truy cập được hoặc constructor/initializer thất bại | Cung cấp constructor phù hợp và kiểm soát exception |
| Biên dịch simple source file nhưng không chạy | Thiếu candidate `main`, nhầm phiên bản Java hoặc class/JDK preview | Xác minh `java --version`, `javac --version`, trạng thái preview/final |
| Muốn dùng lại bytecode preview JDK 24 trên JDK 25+ | Class preview gắn với release của JVM | **Biên dịch lại source** bằng JDK còn hỗ trợ, kiểm thử trên bản mới |
| Tài liệu Java 24 dùng `println(...)` nhưng Java 25 không nhận | I/O helper từ `java.io.IO` đổi thành `java.lang.IO` | Dùng `IO.println(...)` trên Java 25+ hoặc `System.out.println(...)` xuyên phiên bản |

## 10. Bài tập tự kiểm tra

**Bài 1.** Xem đoạn mã:

```java
int value = 7;

static void main(String[] args) {
    System.out.println("static");
}

void main() {
    System.out.println(value);
}
```

Khi chạy trên JDK 25+, dòng nào được in? Instance field có được khởi tạo không?

<details>
<summary>Đáp án và giải thích</summary>

In `static`. `main(String[])` ưu tiên hơn `main()`; vì lựa chọn là static nên launcher không tạo instance, initializer của `value` không chạy.

</details>

**Bài 2.** Xem đoạn mã:

```java
String id = "A";

static void main() {
    System.out.println("no-args");
}

void main(String[] args) {
    System.out.println(id + ":" + args.length);
}
```

Chạy `java Exercise.java x y` sẽ in gì?

<details>
<summary>Đáp án và giải thích</summary>

In `A:2`. `main(String[])` được ưu tiên, launcher tạo instance và khởi tạo `id` trước khi gọi method.

</details>

**Bài 3.** Lớp tường minh chỉ có `Runner(String path)` và `void main()`. Điều gì còn thiếu để launcher tự chạy instance main?

<details>
<summary>Đáp án và giải thích</summary>

Một **constructor không tham số truy cập được**. Cung cấp `Runner() { this("..."); }` hoặc thay điểm vào thành static main để tự kiểm soát việc tạo object.

</details>

## 11. Checklist khi áp dụng

- [ ] Xác định phiên bản và trạng thái: **Java 24 preview**, **Java 25+ final**.
- [ ] `main` có kiểu trả về `void`, tham số hợp lệ và không `private`.
- [ ] Nếu có cả hai overload, đã tính đúng ưu tiên **`main(String[])` trên `main()`**.
- [ ] Biết rõ launcher sẽ có hay không tạo object của lớp điểm vào.
- [ ] Đã đánh giá tác dụng phụ và exception trong static field, constructor, instance field trước khi `main` chạy.
- [ ] Với lớp tường minh dùng instance main, có constructor không tham số phù hợp.
- [ ] Đã kiểm tra lệnh CLI, IDE, build tool, JAR/container bằng **JDK và entry point sẽ triển khai thực tế**.
- [ ] Khi nâng cấp từ JDK 24, đã biên dịch lại từ source, bỏ flag preview không còn cần và chạy kiểm thử trên một JDK còn cập nhật.

## Nguồn tham khảo chính thức

- [JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): mục tiêu và giao thức khởi chạy trong Java 24.
- [Java SE 24 Language Guide — Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): quy tắc lớp ngầm định và `main` trong JDK 24.
- [Java SE 24 JLS Preview — Simple Source Files and Instance Main Methods](https://docs.oracle.com/javase/specs/jls/se24/preview/specs/simple-source-files-instance-main-methods-jls.html): định nghĩa candidate `main`, thứ tự chọn, constructor, class initialization.
- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): bản **final trong Java 25**.
- [Java SE 25 Language Guide — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): cú pháp ổn định và I/O helper `java.lang.IO`.
- [Java SE 25 JLS §12.1.4 — Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4): giao thức chọn `main` và tạo instance trong đặc tả chính thức.
- [Java SE 24 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): cách dùng `--enable-preview` trên JDK 24.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): vòng đời Java non-LTS/LTS và lựa chọn bản JDK còn cập nhật.
