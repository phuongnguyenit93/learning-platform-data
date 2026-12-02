# Trường, phương thức và lớp được khai báo ngầm

> **Chương: Chương trình gọn — Java 23.** Java 23 giới thiệu vòng preview thứ ba của **Implicitly Declared Classes and Instance Main Methods (JEP 477)**: có thể đặt **trường, phương thức và kiểu thành viên** trực tiếp trong một tệp Java mà không tự viết vỏ `class ... { ... }`. Compiler vẫn tạo một **lớp Java thực sự** để chứa các thành viên này. Từ **Java 25**, cơ chế đã **chính thức theo JEP 512**, mang tên **Compact Source Files and Instance Main Methods**. Vì yêu cầu của module là chỉ dùng kiến thức còn áp dụng đến **29/11/2026**, bài ưu tiên **ngữ nghĩa JDK 25+ đã final** và chỉ nhắc Java 23 preview để giải thích thay đổi cần di trú.

## 1. Mục tiêu học tập và kết quả kiểm chứng

Sau bài học, người đọc có thể:

1. Phân biệt **compact source file**, **compact compilation unit** và **implicitly declared class** — không nhầm Java với ngôn ngữ script có phương thức thực sự tồn tại ngoài lớp.
2. Khai báo **instance field, static field, instance method, static method, nested record/class/interface** bên ngoài một class declaration tường minh nhưng vẫn ở trong lớp được compiler khai báo ngầm.
3. Giải thích **default zero-argument constructor**, thứ tự **field initialization → instance main** và cách dùng `this`/`this::helper`.
4. Biết lớp ngầm **có tên do host xác định nhưng tên không được đưa vào source scope**; không thể dùng tên tệp để viết `new GeneratedClass()` trong chính compact source.
5. Xác định những thứ **không được khai báo** trong compact unit: constructor, static/instance initializer block, `package` declaration, explicit extends/implements của lớp ngầm hoặc thiếu candidate `main`.
6. Phân biệt `void main()`, `void main(String[] args)` và `static void main()`; hiểu quy tắc lựa chọn entry point.
7. Dùng `IO.println(...)` và automatic imports của `java.base` **đúng với JDK 25+**, tránh sao chép các lời gọi `println(...)` implicit từ Java 23.
8. Chạy bằng `java File.java` hoặc `javac --release 25 File.java` rồi `java File`, có kết quả expected và negative tests.
9. Biết thời điểm chuyển sang **lớp tường minh, named package/module và các APIs dễ tái sử dụng** khi ứng dụng phát triển.

### Checklist kết quả bài thực hành

| Kiểm chứng | Expected |
| --- | --- |
| Hello trên JDK 25 | `void main() { IO.println("..."); }` chạy **không bật preview** |
| Field và helper | `count` tăng theo số phần tử hợp lệ, helper dùng chung state của implicit object |
| Static member | `static final` constant và static helper được dùng hợp lệ |
| Member type | `record`/`interface` trực tiếp trong compact source là **nested types** của implicit class |
| Class visibility | Compiler tạo runnable class nhưng source **không thể trỏ tới implicit class bằng tên** |
| Errors | Code thiếu main, khai báo constructor/block initializer bị compiler từ chối |
| Migration | Cách dùng `java.io.IO` hoặc `println(...)` cũ được chuyển sang `java.lang.IO`/`IO.println(...)` |
| Compiler release | `--release 21` từ chối compact source syntax của Java 25 |

## 2. Timeline từ Java 21 đến JDK hiện hành

| JDK | JEP | Tên và trạng thái | Thay đổi đáng nhớ |
| --- | --- | --- | --- |
| **21** | **JEP 445** | *Unnamed Classes and Instance Main Methods* — first preview | Cho phép entry point đơn giản, chưa có hợp đồng final |
| **22** | **JEP 463** | *Implicitly Declared Classes and Instance Main Methods* — second preview | Tên lớp do host lựa chọn |
| **23** | **JEP 477** | Cùng tên — **third preview** | Tự import các public types của `java.base` và static methods của `java.io.IO` |
| **24** | **JEP 495** | *Simple Source Files and Instance Main Methods* — fourth preview | Điều chỉnh thuật ngữ, vẫn chưa final |
| **25 LTS** | **JEP 512** | *Compact Source Files and Instance Main Methods* — **final** | `java.lang.IO`; **không còn tự static-import IO methods** |
| **26–27** | Tiếp tục cơ chế final | Không phải preview nữa | Dùng JLS/Javadoc của JDK đích |

**Phân biệt tên:** Java 23 mô tả *simple compilation unit*, Java 25 final gọi *compact compilation unit*. Cả hai đều chỉ source file chứa thành viên của một lớp được tạo ngầm. **Không phải tất cả semantics của preview thứ ba đều được giữ nguyên**, đặc biệt cách sử dụng `IO`.

**Hướng sử dụng hiện nay:** viết code mới với **JDK 25 LTS hoặc một JDK còn hỗ trợ có tính năng final**; khi vẫn hỗ trợ Java 21, giữ một entry point/ordinary class tương thích hoặc phân tách source theo release. Không mang class file preview Java 23 sang JVM Java 25/27 mà không biên dịch lại.

## 3. Chương trình gọn đầu tiên: có lớp dù không viết `class`

Tệp **`Hello25.java`**:

```java
String greeting = "Xin chào từ Java 25!";

void main() {
    IO.println(greeting);
}
```

Chạy trực tiếp với JDK 25+:

```sh
java --version
java Hello25.java
```

Output:

```text
Xin chào từ Java 25!
```

Không có dòng khai báo class tường minh, nhưng compiler hiểu tệp này tương tự một lớp có:

- Field `greeting` là **instance field**.
- Method `main()` là **instance method**.
- **Default constructor không tham số** do compiler cung cấp.
- Tính chất thông thường của một class Java như kế thừa `java.lang.Object`.

Để hình dung, đây là **bản minh họa semantics**, **không phải source do compiler tự ghi**:

```java
final class Hello25 {
    String greeting = "Xin chào từ Java 25!";

    void main() {
        IO.println(greeting);
    }
}
```

**Chú ý:** trong compact source thật, tên lớp ngầm **không nằm trong lexical scope**. Việc launcher có thể tạo/chạy file `Hello25.class` không làm `new Hello25()` hoặc `Hello25::main` trở thành cú pháp hợp lệ để tham chiếu lớp ấy trong source.

### Hình dung từ source tới chương trình

```mermaid
flowchart TD
    A["Hello25.java: field và void main()"] --> B["JDK 25 javac / source launcher"]
    B --> C["Implicitly declared final top-level class"]
    C --> D["Implicit no-arg constructor"]
    D --> E["Tạo instance, chạy field initializers"]
    E --> F["Gọi instance main()"]
    F --> G["IO.println(greeting)"]
```

`java File.java` là **source-file launcher**: bên trong vẫn biên dịch nguồn rồi chạy chương trình, không phải trình thông dịch bỏ qua Java class semantics.

## 4. JLS final: loại thành viên và các giới hạn

Theo **Java SE 25 JLS §7.3 và §8.1.8**, compact compilation unit gồm các **class member declarations**, có **ít nhất một method declaration** và phải khai báo **ít nhất một candidate `main`**.

### 4.1. Những khai báo hợp lệ

| Mã ở cấp compact file | Ý nghĩa |
| --- | --- |
| `int count = 0;` | Instance field; tồn tại trên một instance lớp ngầm |
| `private final List<String> names = new ArrayList<>();` | Private final instance field |
| `static final int LIMIT = 10;` | Static field |
| `String normalized(String text) { ... }` | Instance method |
| `static boolean valid(String text) { ... }` | Static method |
| `private void helper() { ... }` | Private instance method |
| `record Result(int count) {}` | Nested record |
| `interface Formatter { ... }` | Nested interface |
| `class Helper { ... }` | **Nested member class**, không phải class top-level thứ hai |
| `void main() { ... }` | Candidate instance main |

Thành viên có thể mang modifiers `private`, `static`, `final` phù hợp quy tắc Java bình thường. Không được nhầm chúng với modifiers của **lớp ngầm**.

### 4.2. Đặc điểm của lớp được khai báo ngầm

- Là **top-level class, final, non-abstract, package-access**.
- Thuộc **unnamed package** và **unnamed module**.
- Kế thừa `Object`, **không có direct superinterfaces**.
- Chứa các fields, methods và nested types của tệp.
- Chỉ có một **default no-arg constructor được compiler cung cấp**, không có constructor khai báo tường minh.
- Có tên hợp lệ do host system chọn; tên này **không ở trong scope Java source**.
- Phải khai báo ít nhất một candidate `main` để trở thành compact source hợp lệ.

**Không gọi lớp này là một biến hoặc một instance được “khai báo ngầm”.** Lớp là **type**; instance chỉ được tạo khi launcher cần gọi **instance main**. Field tĩnh thuộc class, field instance thuộc object.

### 4.3. Những khai báo không hợp lệ ở mức ngoài

| Ví dụ / ý định | Vì sao sai? |
| --- | --- |
| `package com.example;` cùng với methods nằm ngoài lớp tường minh | Compact compilation unit không có package declaration |
| Constructor `Hello25() { ... }` | Không được tự khai báo constructor của lớp ngầm |
| Initializer block `{ ... }` | Không cho instance initializer block tại cấp compact file |
| Static initializer block `static { ... }` | Không cho static initializer block tại cấp compact file |
| Cố thêm `extends Base` hay `implements X` cho lớp ngầm | Không có header của lớp ngầm để thay superclass/interfaces |
| Chỉ khai báo fields và nested types, không có method | Không phù hợp grammar compact compilation unit |
| Có helpers nhưng thiếu candidate `main` | Compiler từ chối lớp ngầm không có điểm chạy |
| Gọi `new Hello25()` trong compact source | Tên lớp ngầm không ở trong scope |
| Chỉ khai báo `private void main()` | Private main **không** phải candidate để launcher gọi |

**Field initializer vẫn hợp lệ**, ví dụ `int count = initialValue();` hoặc `static final int LIMIT = 10;`. Chỉ **initializer blocks riêng biệt** bị cấm ở cấp lớp ngầm; không nên hiểu lầm là cấm mọi khởi tạo fields.


## 5. Trường và phương thức: trạng thái thực của implicit object

### 5.1. Ví dụ hoàn chỉnh: `Counter25.java`

Chương trình này giữ một **danh sách trong instance field** và gọi **instance helper** nhiều lần. Tệp chỉ có khai báo fields và methods; không có vỏ class.

```java
// Counter25.java
final List<String> accepted = new ArrayList<>();
int count = 0;
static final int MAX_LENGTH = 12;

String normalize(String text) {
    return text.strip();
}

void add(String raw) {
    String name = normalize(raw);

    if (!name.isEmpty() && name.length() <= MAX_LENGTH) {
        count++;
        accepted.add(name);
    }
}

void main(String[] args) {
    List<String> inputs = args.length == 0
            ? List.of(" An ", "", " Binh ")
            : Arrays.asList(args);

    for (String input : inputs) {
        add(input);
    }

    IO.println("count=" + count);
    IO.println("names=" + accepted);
}
```

Lệnh với **JDK 25+**:

```sh
java Counter25.java

# Hoặc biên dịch tường minh và chạy lớp được launcher tìm:
javac --release 25 -d out Counter25.java
java -cp out Counter25
```

Kết quả mặc định:

```text
count=2
names=[An, Binh]
```

Lệnh có đối số:

```sh
java Counter25.java "  A  " "" " B "
```

Kết quả:

```text
count=2
names=[A, B]
```

**Phân tích thành viên:**

- `accepted` và `count` là **instance fields**. Khi launcher chọn instance main, nó tạo object lớp ngầm bằng default constructor và khởi tạo fields của object đó.
- `MAX_LENGTH` là **static final field**, thuộc lớp ngầm, không phải một biến cục bộ.
- `normalize` và `add` là **instance methods**; `main` gọi trực tiếp mà không cần `static`.
- `inputs`, `input` và `name` là **local variables**. Scope của chúng vẫn theo khối method/vòng lặp thông thường.
- `List`, `ArrayList`, `Arrays` có thể dùng tên ngắn nhờ **automatic import-on-demand `java.base`** trong compact compilation unit.

**Khác biệt về biến:** thay đổi `count` trong `add` vẫn được thấy ở `main` vì hai method cùng thao tác trên **một instance**. Ngược lại, biến cục bộ `String name` trong `add` không thể được truy cập trực tiếp bởi `main`.

### 5.2. Có thể dùng `private` và `this` không?

Có. Đây là một lớp Java thực, nên vẫn có instance identity và member access.

```java
// ThisDemo25.java
private String prefix = "Xin chào, ";

private String decorate(String name) {
    return prefix + name.strip();
}

void main() {
    List<String> result = List.of(" An ", " Binh ")
            .stream()
            .map(this::decorate)
            .toList();

    IO.println(result);
}
```

Output:

```text
[Xin chào, An, Xin chào, Binh]
```

Ở đây:

- `this` chỉ **instance** do launcher tạo để chạy instance `main`.
- `this::decorate` là **method reference tới instance method**.
- `private` giới hạn quyền truy cập thành viên theo Java rules.
- Không thể viết `ThisDemo25::decorate` để tham chiếu lớp ngầm bằng tên file trong Java source.

**Không hiểu sai:** có thể dùng `this` **không** đồng nghĩa có thể dùng tên của implicit class. JLS còn quy định **scope của implicit class declaration là rỗng**.

### 5.3. Static members và instance members khác gì?

```java
// StaticMembers25.java
static final String PREFIX = "N=";
int lastValue = 0;

static int twice(int x) {
    return x * 2;
}

void remember(int x) {
    lastValue = twice(x);
}

void main() {
    remember(5);
    IO.println(PREFIX + lastValue);
}
```

Output:

```text
N=10
```

- `PREFIX` và `twice` là static members; một **static method** không được tự tham chiếu `lastValue` như một instance field nếu không có object.
- `remember` và `main` là instance methods; có thể dùng field `lastValue`.
- Muốn giữ chương trình nhỏ dễ dạy, thường nên bắt đầu bằng instance methods. Nhưng **không có quy định cấm static members** ở compact source.
- Không dùng tên lớp ngầm để gọi `StaticMembers25.twice(...)` trong source; có thể gọi `twice(...)` từ methods cùng tệp.

### 5.4. Field initializer khác initializer block

**Hợp lệ:**

```java
int start = 1;
final String message = "started";
static final int LIMIT = 100;

void main() {
    IO.println(message + ": " + (start + LIMIT));
}
```

**Không hợp lệ ở cấp ngoài compact file:**

```java
int value = 1;

// Lỗi: instance initializer block của lớp ngầm không được phép.
{
    value++;
}

void main() {
    IO.println(value);
}
```

Cũng không thể đặt `static { ... }` làm khối khởi tạo riêng ở cấp ngoài. Nếu cần logic setup, dùng **field initializer**, **helper method được main gọi**, hoặc chuyển sang lớp tường minh để thiết kế lifecycle rõ.

### 5.5. Không biến instance field thành state toàn ứng dụng một cách vô tình

Lớp ngầm **không tự cung cấp dependency injection, scope theo request, transaction context hay thread-safety**. Trong một chương trình console nhỏ, một instance được tạo khi launcher chọn instance main là đủ. Trong dịch vụ dài hạn nhiều phiên, giữ mutable fields như `List` hoặc `int count` trên một object dùng chung đòi **thiết kế concurrency và ownership** riêng.

**Quy tắc thực tế:** dùng compact files để dạy phương thức, dữ liệu, luồng điều khiển và tạo một entrypoint ngắn; khi cần nhiều objects, public APIs, packages hoặc lifecycle phức tạp, chuyển sang class tường minh.

## 6. Nested classes, records và interfaces trong compact source

Một compact source file có thể chứa **member type declarations**. Chúng là **nested types của lớp ngầm**, không phải các public top-level classes độc lập.

### 6.1. Ví dụ record và instance helper

```java
// Scores25.java
record Score(String name, int points) { }

private int total(List<Score> scores) {
    return scores.stream()
            .mapToInt(Score::points)
            .sum();
}

void main() {
    List<Score> scores = List.of(
            new Score("An", 6),
            new Score("Binh", 9));

    IO.println("total=" + total(scores));
}
```

Output:

```text
total=15
```

- `Score` là **nested record** (record classes là static member types theo Java rules).
- `total` là **private instance method** của lớp ngầm.
- `new Score(...)` hợp lệ vì **tên Score được khai báo tường minh**.
- `new Scores25()` vẫn không hợp lệ **ngay trong compact source** vì `Scores25` chỉ là tên file/host-class implementation detail, không phải tên source của implicit class.

### 6.2. Nested interface và class

```java
// NestedTypes25.java
interface Formatter {
    String apply(String text);
}

class PrefixFormatter implements Formatter {
    public String apply(String text) {
        return "-> " + text;
    }
}

void main() {
    Formatter formatter = new PrefixFormatter();
    IO.println(formatter.apply("Hello"));
}
```

Output:

```text
-> Hello
```

`Formatter` và `PrefixFormatter` ở đây đều là **member types** của implicit class. **Không nên dùng chúng làm public library API** vì enclosing implicit class không thể được đặt tên trực tiếp từ source bên ngoài.

Nếu cần các types tồn tại độc lập ở package/module có tên, hãy chuyển chúng thành **top-level classes/interfaces/records trong các tệp riêng**.

### 6.3. Không nhầm member class với second top-level class

Ví dụ:

```java
class Helper {
    int square(int x) { return x * x; }
}

void main() {
    IO.println(new Helper().square(5));
}
```

Đây vẫn là **một compact compilation unit** vì có method ở mức ngoài. `Helper` trở thành **member class** của implicit class.

Ngược lại, nếu tệp chỉ chứa:

```java
class Helper {
    int square(int x) { return x * x; }
}
```

nó là **ordinary compilation unit** với một top-level class tường minh; **không có implicit class**, không có entry point. **Không phải chỉ cần bỏ `public` là sẽ có chương trình gọn.**

## 7. Quy tắc chọn `main` và lifecycle của chương trình

### 7.1. Những dạng candidate main được hỗ trợ

Từ JDK 25, các method tên `main` có thể là **static hoặc instance**, access **public/protected/package** (nhưng không private), trả `void` và nhận **không tham số hoặc một `String[]`**.

| Khai báo | Có thể được launcher chọn? | Ghi chú |
| --- | --- | --- |
| `void main()` | Có | Instance, package access |
| `void main(String[] args)` | Có | Instance, nhận tham số command line |
| `static void main()` | Có | Static, không tạo instance để gọi main |
| `public static void main(String[] args)` | Có | Dạng truyền thống |
| `protected void main(String... args)` | Có | Varargs tương đương array parameter |
| `private void main()` | **Không** | Private không là candidate |
| `int main()` | **Không** | Return type phải `void` |
| `void main(int number)` | **Không** | Tham số không phải `String[]` |

**Chọn một dạng main cho bài học nếu có thể.** Việc khai báo nhiều overload khác nhau có thể gây bất ngờ khi chọn entry point.

### 7.2. Nếu có cả `main(String[] args)` và `main()`

```java
// WhichMain25.java
void main() {
    IO.println("no-args version");
}

void main(String[] args) {
    IO.println("args version, size=" + args.length);
}
```

Chạy:

```sh
java WhichMain25.java
java WhichMain25.java A B
```

Expected:

```text
args version, size=0
args version, size=2
```

Theo launcher protocol **candidate main nhận `String[]` được ưu tiên** so với candidate không tham số, kể cả khi argv rỗng. Nếu candidate được chọn là **instance method**, launcher tạo object bằng default constructor rồi gọi method. Nếu candidate được chọn là **static**, không cần tạo object chỉ để gọi main.

### 7.3. Thứ tự thực hiện khi chọn instance main

```mermaid
flowchart TD
    A["Launcher chọn candidate main"] --> B{"Main được chọn là static?"}
    B -->|Có| C["Gọi static main; khởi tạo class khi cần"]
    B -->|Không| D["Dùng implicit default no-arg constructor"]
    D --> E["Tạo implicit instance"]
    E --> F["Thực hiện instance field initializers"]
    F --> G["Gọi instance main trên object"]
    C --> H["Chương trình thực thi"]
    G --> H
```

Các **static field initializers** vẫn tuân quy tắc khởi tạo lớp của JVM. **Không nói tất cả fields luôn phải khởi tạo trước mọi static main** — phân biệt class initialization với object instantiation. Nếu một static main không tạo object, các instance fields **không được khởi tạo thành một object** chỉ vì field declarations tồn tại.

### 7.4. Vì sao không dùng constructor tường minh cho lớp ngầm?

Không có **source-level type name** của implicit class, cũng không có header lớp để định nghĩa constructors. Điều này là **giới hạn thiết kế có chủ ý**: lập trình viên học fields và methods trước khi học cấu trúc class/constructor. Khi cần dependency injection hoặc tạo nhiều instances với parameters, hãy chuyển sang **ordinary class**.

### 7.5. Ngoại lệ có thể xảy ra trước khi vào `main`

- Một **static field initializer** có thể ném exception trong class initialization.
- Một **instance field initializer** có thể ném exception trong lúc gọi implicit default constructor cho instance main.
- Helper được gọi trong `main` có thể ném exception như Java method bình thường.
- **Compact syntax không bỏ qua Java exceptions, type checking hoặc initialization order**.

Khi test negative cases, lưu stack trace nhưng không nhầm lỗi ứng dụng với lỗi cú pháp JEP 512.


## 8. `java.lang.IO`: khác biệt dễ sai nhất khi nâng Java 23 → 25

### 8.1. Java 23 preview từng cho phép gọi `println(...)` trực tiếp

**Chỉ để hiểu lịch sử Java 23/JEP 477:**

```java
// Legacy23.java — VÍ DỤ PREVIEW LỊCH SỬ, không dùng nguyên ở JDK 25.
String greeting = "Xin chào";

void main() {
    println(greeting);
}
```

Trong Java 23, compact/simple compilation unit tự nhập **static methods của `java.io.IO`**, nên `println(greeting)` hoạt động trong preview khi có flags thích hợp.

**Cảnh báo:** không đem snippet preview này thành hướng dẫn code Java 25. Java 25 đã thay đổi cả **package của IO** và **quy tắc tự import static methods**.

### 8.2. Cách viết đã final từ Java 25

```java
// Modern25.java — JDK 25+, không preview.
String greeting = "Xin chào";

void main() {
    IO.println(greeting);
}
```

**Theo JEP 512:**

- `IO` nằm ở **`java.lang.IO`**, không còn là `java.io.IO` như bản preview Java 23.
- Java tự import các public types của `java.lang` vào **mọi** compilation unit, không riêng compact files.
- Nhưng **static methods của `IO` không được tự import ngầm** vào compact source nữa.
- Vì vậy viết **`IO.println(value)`**, hoặc chọn `System.out.println(value)` đã quen thuộc.
- Nếu thực sự cần tên ngắn, có thể **explicit `import static java.lang.IO.println;`**, nhưng không cần làm vậy cho bài nhập môn.
- `IO.readln(String prompt)` là phương thức đọc input từ console; phải thiết kế test tránh block nếu không có input tương tác.

Cùng một method call `println(...)` đã từng hợp lệ trong JDK 23 preview **có thể không biên dịch trên Java 25 final** nếu không thêm import thích hợp. **Đây là khác biệt migration thực**, không chỉ thay tên JEP.

### 8.3. Mã mới nên dùng gì?

| Nhu cầu | Lựa chọn |
| --- | --- |
| Console exercise JDK 25+ | `IO.println("hello")` |
| Chương trình cần Java 21 LTS compatibility | `System.out.println("hello")` |
| Đọc từng dòng input cho bài học JDK 25+ | `IO.readln("Tên: ")`, có kiểm soát input |
| Thư viện production | Logging framework/structured logging phù hợp, không in secrets qua console |
| Di trú preview JDK 23 | Đổi `java.io.IO` sang `java.lang.IO`, thay `println(...)` bằng `IO.println(...)` khi cần |
| Ví dụ Java 25 compact | Không thêm `--enable-preview` chỉ để dùng `IO` hoặc instance main |

**Không coi `IO` là cơ chế nhập/xuất mọi file hoặc HTTP**. Đây là tiện ích line-oriented console I/O; ứng dụng thực còn cần error handling, encoding, logging và input validation.

## 9. Automatic imports của `java.base` và giới hạn

Một compact compilation unit trên JDK 25 **tự import on demand các public top-level classes và interfaces từ packages mà `java.base` export**, như thể có:

```java
import module java.base;
```

Điều đó cho phép dùng các types từ nhiều packages của java.base, ví dụ `java.util.List`, `java.util.Map`, `java.util.function.Function` và `java.util.stream.Stream` mà không viết imports cho từng type.

### 9.1. Chương trình không cần một import nào

```java
// Frequency25.java — JDK 25+, file compact source.
void main() {
    Map<String, Long> counts = Stream.of("an", "binh", "an")
            .collect(Collectors.groupingBy(
                    Function.identity(),
                    TreeMap::new,
                    Collectors.counting()));

    IO.println(counts);
}
```

Expected:

```text
{an=2, binh=1}
```

`Map`, `Stream`, `Collectors`, `Function`, `TreeMap` đều thuộc exported packages trong module `java.base`. Không có implicit import cho **mọi** Java/JDK module.

### 9.2. Ngoài `java.base` vẫn phải import

Ví dụ client HTTP thuộc **`java.net.http`**, không thuộc `java.base`. Compact source file muốn dùng `HttpClient` cần import:

```java
// HttpType25.java — bài tập chỉ kiểm tra type, không gửi network request.
import java.net.http.HttpClient;

void main() {
    IO.println(HttpClient.class.getName());
}
```

Có thể thay bằng **`import module java.net.http;`** theo **JEP 511 final JDK 25** nếu đã hiểu module imports và module readability. Nhưng **compact source mặc định không tự nhập mọi module có trong runtime image**.

### 9.3. Automatic import có thể gây tên nhập nhằng

Nếu file compact còn nhập một module/package khác có public type trùng simple name, compiler sẽ áp dụng **quy tắc shadowing và ambiguity** của Java 25. Ví dụ `java.util.List` trong `java.base` và `java.awt.List` trong `java.desktop`.

Khi lỗi, **dùng `java.util.List` dạng fully qualified** hoặc **import kiểu cụ thể**. Đừng coi “import tự động” đồng nghĩa luôn có một lựa chọn type đúng duy nhất. Cũng không dùng `--add-exports` tùy tiện để sửa lỗi tên.

## 10. Chạy, biên dịch và kiểm tra artifact

### 10.1. Source-file launcher, đường ngắn nhất

Từ thư mục chứa `Hello25.java`:

```sh
java --version
javac --version

# Trình chạy source sẽ biên dịch tạm theo compiler của chính JDK.
java Hello25.java
```

Không cần classpath hay IDE phức tạp cho một file chỉ dùng Java SE APIs sẵn có.

### 10.2. Biên dịch rõ ràng

```sh
javac --release 25 -d out Hello25.java
java -cp out Hello25

# Xem metadata lớp được tạo: tên file là chi tiết host/compiler.
javap -p -classpath out Hello25
```

**Bằng chứng cần kiểm tra:**

- Class file được tạo và có field/method theo khai báo.
- Không có source-level class declaration trong tệp `Hello25.java`.
- `void main()` có thể được launcher chọn trên JDK 25.
- Dùng `--release 25` (hoặc JDK đích tương ứng), không bật preview.
- `javap` là công cụ xem bytecode/class metadata; sự xuất hiện tên `Hello25` **không cấp quyền dùng tên lớp ngầm trong source code**.

### 10.3. JDK mới hơn, source target và class-file version

Trên **JDK 27**, có thể biên dịch code final theo release 27 hoặc (nếu compiler còn hỗ trợ target) 25:

```sh
javac --release 25 -d out Hello25.java
java -cp out Hello25
```

Lớp biên dịch theo Java 25 thông thường có **class-file major 69, minor 0**. Preview class files tạo từ JDK 23 có thể dùng **major 67, minor 65535** và **không thể được JVM Java 25/27 load như preview tương thích**. Phải **biên dịch lại source sau khi sửa những thay đổi preview → final**.

### 10.4. Điều gì xảy ra với target Java 21?

Thử một **negative test** trên compiler JDK 25:

```sh
javac --release 21 Hello25.java
```

**Expected: compiler error** vì source có field và method ở cấp compact file, một dạng ngữ pháp chưa là tính năng Java 21 ổn định. **`--release` kiểm soát syntax, APIs và class-file target**, không chỉ version bytecode.

Tương tự, dù `void main()` đã có trong bản final Java 25, không nên copy mã đó vào codebase cần compiler Java 21 mà không nâng minimum source level.

### 10.5. Cờ preview cũ chỉ dành cho việc tái hiện lịch sử

Nếu chủ động học JEP 477 bằng **JDK 23**:

```sh
# Chỉ trên JDK 23 và dùng source phù hợp preview của 23.
javac --enable-preview --release 23 Legacy23.java
java --enable-preview Legacy23
```

Đây là **thí nghiệm lịch sử**. **Đừng** dùng `javac --enable-preview --release 23` trên JDK 25: preview chỉ được bật cho release hiện tại của compiler. Không tiếp tục duy trì class files preview 23 trong artifact dài hạn.

## 11. Khi chương trình lớn lên: chuyển sang lớp tường minh

Một compact file phù hợp cho chương trình ngắn, prototype và nhập môn. Khi cần **cấu trúc API có tên, package, testable services hoặc dependency injection**, việc chuyển sang ordinary class rất thẳng thắn.

### 11.1. Từ compact source

```java
// Counter25.java
int count = 0;

void add() {
    count++;
}

void main() {
    add();
    IO.println(count);
}
```

### 11.2. Sang lớp tường minh

```java
// src/com/example/CounterApp.java
package com.example;

public final class CounterApp {
    private int count = 0;

    private void add() {
        count++;
    }

    private void run() {
        add();
        System.out.println(count);
    }

    public static void main(String[] args) {
        new CounterApp().run();
    }
}
```

Biên dịch:

```sh
javac --release 25 -d out src/com/example/CounterApp.java
java -cp out com.example.CounterApp
```

**Tại sao dùng dạng truyền thống trong ví dụ?**

- Lớp có **tên tường minh** `com.example.CounterApp`, có thể tham chiếu trong source.
- Có thể **thêm constructor**, constructor injection, interfaces và khai báo API công khai.
- Có thể đưa logic vào service classes và viết unit tests độc lập.
- `System.out.println` hoạt động ở cả JDK cũ, nếu ứng dụng cần target tương thích thấp hơn.
- Khi chuyển thành ordinary source, automatic module import `java.base` của **compact unit không còn áp dụng**; nếu dùng `List`/`Stream`, cần các imports thông thường hoặc `import module java.base;` trên JDK 25+.

**Điểm mấu chốt:** không cần giữ implicit class một cách miễn cưỡng. Compact files là bước học tập và tiện ích cho chương trình nhỏ, không phải yêu cầu viết toàn bộ ứng dụng lớn ở dạng này.

### 11.3. Khi nào nên giữ compact source?

| Tình huống | Chọn compact source? |
| --- | --- |
| Một ví dụ về loops, conditions, methods/fields | **Có**, giúp người học tập trung vào logic |
| Một script Java CLI ngắn dùng Java 25+ | **Có thể**, khi quản lý runtime và dependencies rõ |
| Công cụ prototyping chỉ cần single-file main | **Có thể** |
| Framework backend với nhiều public endpoints và DI | **Không phù hợp làm cấu trúc chính** |
| Thư viện công khai cần API docs và packages | **Không**, nên dùng explicit classes |
| Code bắt buộc biên dịch bằng JDK 21 | **Không**, syntax chưa final ở target đó |
| Module JPMS có exports/requires cụ thể | **Không dùng compact file làm thay cho module-info.java** |
| Tổ chức cần binary/API compatibility ổn định lâu dài | Ưu tiên explicit classes và contract tests |


## 12. Ma trận kiểm thử source, scope và lifecycle

Để tránh các kết luận sai, tách **positive tests** (phải compile/run) và **negative tests** (phải bị compiler từ chối với lý do đúng). Một negative test **PASS khi compiler trả lỗi mong đợi**, không phải khi process luôn exit 0.

| Test ID | Tình huống | Expected | Cấp kiểm chứng |
| --- | --- | --- | --- |
| **SRC-01** | `Hello25.java`, JDK 25, `void main()` | Chạy không cần preview | Final syntax |
| **SRC-02** | `Counter25.java` có instance fields/helpers | `count=2`, `names=[An, Binh]` | State |
| **SRC-03** | `static final` field + static method | `N=10` theo ví dụ | Static members |
| **SRC-04** | `this::decorate` trong instance main | Danh sách tên trang trí đúng | Instance method reference |
| **SRC-05** | Nested `record Score` | `total=15` | Member type |
| **SRC-06** | Nested `class Helper` + `void main()` | Khởi tạo được `new Helper()` | Member class |
| **SRC-07** | Chỉ `class Helper {}`, không có top-level method | Ordinary source, **không** compact source | Grammar |
| **SRC-08** | Compact source không có candidate `main` | Compiler từ chối | Entry point |
| **SRC-09** | Chỉ có `private void main()` | Compiler từ chối | Main visibility |
| **SRC-10** | Constructor có tên file ở cấp compact | Compiler từ chối | No constructor |
| **SRC-11** | `static { ... }` ở cấp compact | Compiler từ chối | No initializer blocks |
| **SRC-12** | `{ ... }` ở cấp compact | Compiler từ chối | No initializer blocks |
| **SRC-13** | `package com.example;` + top-level compact main | Compiler từ chối | Unnamed package |
| **SRC-14** | `new Hello25()` trong compact file | Compiler từ chối type name | Implicit-class scope |
| **MAIN-01** | Chỉ có `void main()` | Launcher tạo object và gọi instance main | Launch protocol |
| **MAIN-02** | Chỉ có `static void main()` | Launcher gọi static main | Launch protocol |
| **MAIN-03** | Cả `main()` và `main(String[] args)` | **Chọn bản String[]** | Overload priority |
| **IMP-01** | Compact `Frequency25.java` dùng Map/Stream không imports | Biên dịch trên JDK 25 | Automatic java.base import |
| **IMP-02** | Compact code dùng `HttpClient` mà không import | Compiler lỗi | Outside java.base |
| **IMP-03** | Thêm `import java.net.http.HttpClient;` | Biên dịch | Explicit import |
| **IO-01** | `IO.println(...)` JDK 25 | Hợp lệ | java.lang.IO |
| **IO-02** | `println(...)` không import tĩnh ở JDK 25 | Không resolve method | Preview → final delta |
| **IO-03** | `import java.io.IO;` trên JDK 25 | Không dùng được như API `IO` final | Package migration |
| **MIG-01** | `javac --release 21 Hello25.java` | Compiler từ chối cú pháp compact | Source compatibility |
| **MIG-02** | `javac --release 25 Hello25.java` | Compiler thành công | Source compatibility |
| **MIG-03** | Di trú code preview Java 23, biên dịch lại JDK 25 | Không còn phụ thuộc preview class 67.65535 | Bytecode migration |
| **OPS-01** | Source launcher `java Hello25.java` | Chạy được không cần bước javac thủ công | Tooling |
| **OPS-02** | Build `javac -d out` rồi `java -cp out Hello25` | Chạy cùng behavior | Tooling |
| **OPS-03** | Refactor sang `com.example.CounterApp` | Behavior được giữ, có tên type rõ ràng | Design |

**Chạy tests có tổ chức:** đừng đặt các snippet cố tình lỗi trong cùng một thư mục/batch compile sản phẩm rồi coi mọi build error là pass. Tạo từng case với expected exit code và compiler diagnostics; chỉ tích hợp các mã **hợp lệ** vào artifact ứng dụng.

### 12.1. Ví dụ negative test: thiếu candidate main

```java
// MissingMain25.java — KHÔNG HỢP LỆ.
int count = 0;

void increase() {
    count++;
}
```

**Expected:** compiler từ chối compact class vì không có method `main` được launcher chấp nhận. Việc có `increase()` làm tệp thỏa điều kiện **có ít nhất một method**, nhưng **không thỏa điều kiện candidate main**.

### 12.2. Ví dụ negative test: cố gọi lớp ngầm bằng tên file

```java
// NameIsNotInScope25.java — KHÔNG HỢP LỆ.
void main() {
    new NameIsNotInScope25();
}
```

**Expected:** compiler báo không tìm được type `NameIsNotInScope25` trong source. Đừng nhầm với việc `java -cp out NameIsNotInScope25` có thể dùng tên do compiler lưu trong class file để launcher tìm entry point.

### 12.3. Ví dụ negative test: gọi static IO không tường minh

```java
// MissingIOImport25.java — KHÔNG HỢP LỆ nếu không import static.
void main() {
    println("Không còn implicit static import từ JDK 25");
}
```

**Sửa thành:**

```java
void main() {
    IO.println("Đã sửa theo JDK 25 final");
}
```

**Không sửa bằng `--enable-preview`:** vấn đề ở đây là **quy tắc import tĩnh đã thay đổi**, không phải thiếu preview flag.

## 13. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `javac: class, interface, enum, or record expected` tại field/method đầu file | Compiler/source target cũ | Dùng compiler/JDK 25+ final hoặc viết ordinary class |
| `java` báo không tìm thấy `main` | Thiếu candidate hoặc main `private`/sai params/return type | Dùng `void main()` hoặc `void main(String[] args)` hợp lệ |
| `println` không resolve sau nâng Java 23 lên 25 | JDK 25 không implicit static-import IO | Dùng `IO.println(...)` hay `System.out.println(...)` |
| `java.io.IO` không có như code preview cũ | `IO` đã ở `java.lang` từ JDK 25 | Sửa code, biên dịch lại theo final API |
| `List` resolve được mà không import | Compact unit tự import `java.base` | Không suy điều này có trong ordinary class Java 21 |
| `HttpClient` không resolve bằng simple name | Không thuộc `java.base` | Thêm `import java.net.http.HttpClient;` |
| Dùng `this` trong static main gây lỗi | Static context không có implicit object reference | Đổi sang instance main hoặc tạo object của **type tường minh** |
| Method helper không thấy field | Helper static nhưng field instance | Chuyển helper sang instance hoặc thiết kế state rõ |
| Gõ constructor `FileName() { ... }` không biên dịch | Implicit class không có source-level name/constructor tường minh | Dùng field initializer/helper, hoặc chuyển explicit class |
| Khối `static { ... }`/`{ ... }` ở mức file lỗi | Compact unit cấm initializer blocks | Refactor thành field initializer/helper |
| Một file chỉ có nested class không tự chạy | Nó là ordinary compilation unit, không phải compact | Thêm method `main` cấp compact hoặc entrypoint trong explicit class |
| Tạo `new FileName()` trong compact file không resolve | Tên host-class không có scope Java source | Dùng `this` trong instance method, nested type hoặc explicit class |
| Preview class Java 23 không chạy JVM 25 | Preview binary version gắn với release | Di trú source và biên dịch lại |
| `javac --release 21` không nhận compact syntax | Ngôn ngữ Java 21 chưa final feature này | Giữ ordinary class target 21 hoặc nâng minimum source |
| JavaDoc không tạo public API docs mong muốn | Implicit class không là type có public source name | Dùng explicit class để xây API tài liệu dài hạn |
| Project nhiều package/modules khó quản lý | Compact unit nằm trong unnamed package | Tách thành named packages/JPMS modules với ordinary classes |
| IDE tô đỏ trong khi compiler 25 chạy được | Language level/plugin chưa cập nhật | Chọn JDK 25+ và nâng IDE syntax support |
| Output thay đổi giữa Java 23 preview và 25 | IO import và console implementation thay đổi | Dùng IO final API và test hành vi, không giữ bản preview |

**Không chữa mọi lỗi bằng JVM flags.** Trước hết phân biệt **compiler syntax**, **JLS scope**, **entrypoint selection**, **IO API migration** và **runtime packaging**.

## 14. Câu hỏi ôn tập có đáp án

**1. Một field trong compact source có thật là biến ở cấp file không?**

Không. Compiler đặt field thành **thành viên của lớp ngầm**. Field không có `static` là **instance field**; static field thuộc lớp như trong Java thường.

**2. Vì sao `void main()` có thể gọi `add()` trực tiếp?**

Vì cả hai là **instance methods của cùng lớp ngầm**, và launcher tạo instance để gọi instance `main`. Không cần tạm đổi tất cả helpers thành static.

**3. Có thể khai báo `static final` constant trong compact source không?**

Có. Các class members tuân Java rules thông thường; `static final int MAX = 10;` hợp lệ.

**4. Lớp ngầm có phải không có tên ở runtime không?**

Không. Host chọn một tên cho representation và compiled class; chỉ là **tên đó không ở trong Java source scope**. Có thể dùng `this` nhưng không thể dùng tên file để tham chiếu implicit class như một type.

**5. Tại sao `new Score(...)` hợp lệ nhưng `new Scores25()` không?**

`Score` được **khai báo tường minh như nested record**. `Scores25` chỉ là tên file/host-chosen class, không có source-level declaration của implicit class.

**6. Có thể viết constructor hoặc initializer block cho implicit class không?**

Không. JLS chỉ cho **implicit default constructor**. Có thể khởi tạo fields bằng expression và dùng helper được main gọi, hoặc chuyển sang explicit class.

**7. Hai overload `main()` và `main(String[] args)` được ưu tiên ra sao?**

Launcher ưu tiên **candidate main có String[] parameter**. Khi không có candidate dạng đó, mới chọn candidate không tham số.

**8. Vì sao `println("hi")` trong blog Java 23 có thể lỗi trên Java 25?**

Java 23 preview tự import static methods từ `java.io.IO`; Java 25 final đã chuyển `IO` sang `java.lang` và **không tự import static methods**. Dùng `IO.println("hi")`.

**9. Compact source có thay thế được JPMS `module-info.java` không?**

Không. Compact class ở **unnamed package/module**, dành cho single-file learning/prototyping. Nó không cung cấp một mô-đun API với `requires`/`exports` như một named module.

**10. `javac --release 21` có biên dịch được compact source Java 25 không?**

Không. `--release` kiểm soát **source language level và API/class-file target**, không chỉ bytecode version. Cần ordinary class phù hợp Java 21 hoặc nâng release target.

## 15. Checklist để không dùng kiến thức preview đã lỗi thời

- [ ] Biết Java 23 dùng **JEP 477 third preview**, không nhầm với Java 25 final.
- [ ] Khi viết code mới, theo **JEP 512/JLS SE25+**.
- [ ] Không bật `--enable-preview` chỉ để dùng compact files trên JDK 25.
- [ ] Dùng JDK/vendor còn được hỗ trợ, không giữ JDK 23 non-LTS làm chuẩn production.
- [ ] Nhớ compact file vẫn tạo **một implicitly declared Java class**.
- [ ] Lớp ngầm là top-level, final, package-access, trong unnamed package/module.
- [ ] Không đặt `package ...;` trong compact compilation unit.
- [ ] Biết compiler tạo **default no-arg constructor**, không tự viết constructor.
- [ ] Không dùng static/instance initializer blocks ở cấp compact.
- [ ] Có ít nhất **một method declaration và một candidate main**.
- [ ] Phân biệt instance và static fields/methods như trong Java thường.
- [ ] Có thể dùng `this`/`this::helper` ở instance methods.
- [ ] Không dùng tên host-chosen/generated class trong Java source.
- [ ] Nested `record`, `class`, `interface` là thành viên của implicit class.
- [ ] Không nhầm nested class với một public top-level library class.
- [ ] Hiểu thứ tự ưu tiên `main(String[] args)` trước `main()`.
- [ ] Biết static main không tự cần tạo instance để chạy.
- [ ] Field initializers hợp lệ; khác initializer blocks bị cấm.
- [ ] Dùng `IO.println(...)` của `java.lang.IO` trên JDK 25+.
- [ ] Không copy `println(...)` implicit của Java 23 vào source final.
- [ ] Biết automatic imports chỉ bao phủ exported packages của `java.base`.
- [ ] Với `java.net.http.HttpClient`, khai báo import phù hợp.
- [ ] Kiểm tra `java File.java` và `javac --release 25` riêng.
- [ ] Không mang class file preview **67.65535** sang JVM mới.
- [ ] Không dùng `--release 21` với cú pháp compact source final ở 25.
- [ ] Negative tests báo compile errors **có chủ đích** và được kiểm tra.
- [ ] Khi ứng dụng lớn lên, chuyển thành explicit classes, packages và API contracts.
- [ ] CI có kiểm tra compiler version, runtime, scope, main selection và IO migration.

## 16. Kết luận

**Điểm tiến hóa bền vững của Java 23 không phải “Java không còn lớp”, mà là “người viết chương trình nhỏ không phải khai báo lớp ngay từ đầu”.** Các fields, methods, nested types trong compact source vẫn là các members của một **implicitly declared final class**, tuân theo **field initialization, method invocation, modifiers và type safety** của Java. Java 25 đã đưa cơ chế này thành tính năng chuẩn theo **JEP 512**, đi kèm **`java.lang.IO`**, automatic import-on-demand của `java.base` và khả năng gọi instance main.

Đối với code hiện hành, hãy dùng **JDK 25+ final syntax**, **`IO.println(...)` hoặc `System.out.println(...)`**, viết tests cho trạng thái, entry points và inputs. Khi cần public API, nhiều objects, named packages/modules hoặc tích hợp framework, **chuyển sang explicit class**. Những ví dụ preview Java 23 chỉ hữu ích như bối cảnh để hiểu sự thay đổi; không nên khóa dự án mới vào source/class files preview cũ.

## Tài liệu tham khảo chính thức

- [JEP 445 — Unnamed Classes and Instance Main Methods (Preview)](https://openjdk.org/jeps/445) — first preview JDK 21.
- [JEP 463 — Implicitly Declared Classes and Instance Main Methods (Second Preview)](https://openjdk.org/jeps/463) — Java 22.
- [JEP 477 — Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) — Java 23.
- [JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495) — Java 24.
- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — **final Java 25**.
- [Oracle Java 23 — Implicitly Declared Classes and Instance Main Methods](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html) — cú pháp, `java.io.IO` và automatic imports của bản preview.
- [Oracle Java 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — mô hình lớp ngầm, `java.lang.IO`, launch protocol và chuyển sang explicit class.
- [Oracle Java 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — lịch sử preview → final.
- [Oracle Java 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — các khác biệt IO giữa preview và final.
- [Java SE 25 JLS §7.3 — Compilation Units](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3) — grammar compact compilation unit.
- [Java SE 25 JLS §8.1.8 — Implicitly Declared Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.8) — class properties, fields/methods/member types và constructor restriction.
- [Java SE 25 JLS §12.1.4 — Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4) — main candidates, selection và instance invocation.
- [Oracle Java 25 — java.lang.IO](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html) — console print/println/readln.
- [Oracle Java 25 — javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release` và source compatibility.
- [Oracle Java 25 — java Launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — source-file mode và entry points.
- [Oracle Java 27 — Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — trạng thái final còn áp dụng ở JDK hiện hành.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — lựa chọn dòng JDK còn được cập nhật bảo mật.
