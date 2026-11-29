# JEP 495: Simple Source Files and Instance Main Methods (preview lần 4 trong JDK 24)

## 1. Mục tiêu và trạng thái tính năng

Sau bài học, bạn có thể:

- Viết một chương trình Java gọn trong một tệp `.java` mà không phải tự khai báo lớp bao quanh hoặc `public static void main(String[] args)`.
- Hiểu cách JDK nhận diện *simple source file*, tự tạo lớp ngầm định (*implicitly declared class*) và chọn phương thức `main` để chạy.
- Phân biệt **cú pháp preview của Java 24 (JEP 495)** với **cú pháp chuẩn hóa từ Java 25 (JEP 512)**, đặc biệt ở các hàm nhập/xuất console.
- Biên dịch, chạy và kiểm tra chương trình đúng phiên bản JDK; biết khi nào nên chuyển sang lớp Java thông thường.

> **Tình trạng hiện hành (11/2026):** JEP 495 mang tên **Simple Source Files and Instance Main Methods (Fourth Preview)** trong **JDK 24**. Tính năng này **không còn là preview trên các JDK từ 25 trở đi**: JEP 512 đã chuẩn hóa nó ở JDK 25 với tên **Compact Source Files and Instance Main Methods**. Do đó, hướng dẫn Java 24 dưới đây có giá trị để học cơ chế của bản phát hành 24, bảo trì hoặc tái hiện môi trường JDK 24; khi viết chương trình mới trên JDK còn được hỗ trợ, ưu tiên cú pháp chuẩn của Java 25 trở lên. JDK 24 là bản non-LTS đã qua chu kỳ cập nhật thông thường; không chọn nó làm nền tảng sản xuất mới nếu không có nhu cầu và chính sách bảo trì cụ thể.

Trong phạm vi module `JAVA_VERSION_JAVA24`, đây là một tính năng **cú pháp và khởi chạy chương trình** dành cho mã Java ngắn. Nó độc lập về mục tiêu với Stream Gatherers, Class-File API, tối ưu virtual threads, AOT hay mật mã hậu lượng tử: có thể dùng cùng các API ấy khi phù hợp, nhưng bản thân JEP 495 không thay thế chúng và không tự động làm cho mọi API mới trở nên ổn định.

## 2. Vấn đề được giải quyết

Trước khi có cách viết rút gọn, một bài Java nhập môn thường bắt đầu như sau:

```java
public class HelloWorld {
    public static void main(String[] args) {
        System.out.println("Xin chao, Java!");
    }
}
```

Đây vẫn là kiểu chương trình **hợp lệ và thích hợp** cho dự án có nhiều lớp. Nhưng nếu mục tiêu chỉ là thực hành biến, điều kiện, vòng lặp hoặc viết script nhỏ, người mới phải hiểu sớm một số khái niệm chưa cần thiết cho bài toán: `class`, `public`, `static` và `String[] args`.

Với **JDK 24 + preview**, tệp `HelloWorld.java` có thể viết ngắn hơn:

```java
void main() {
    println("Xin chao, Java!");
}
```

Chạy bằng chính **JDK 24**:

```bash
java --enable-preview --source 24 HelloWorld.java
```

Kết quả:

```text
Xin chao, Java!
```

Trong ví dụ này:

1. `main` là một **phương thức thực thể** (*instance method*) vì không có `static`.
2. Lớp chứa phương thức được trình biên dịch **khai báo ngầm** từ nội dung tệp nguồn.
3. `println` dùng được không cần tiền tố vì **simple source file ở JDK 24** tự nhập các phương thức `static` của `java.io.IO`.
4. `--enable-preview` cho phép dùng đặc tả thử nghiệm của **đúng JDK 24**.

Lưu ý: `println("...")` viết trần như trên là **cú pháp đặc thù của preview JDK 24**. Ở JDK 25+, theo mặc định cần viết `IO.println("...")` hoặc sử dụng `System.out.println("...")`. Không nên sao chép ví dụ JDK 24 mà bỏ tùy ý `--enable-preview` hoặc chạy bằng JDK khác.

## 3. Cơ chế simple source file và lớp được khai báo ngầm

Một **simple source file** theo JEP 495 là tệp nguồn chứa các khai báo thành viên lớp (phương thức, trường, lớp lồng nhau...) **không được đặt trong một khai báo `class` bao quanh**. Trình biên dịch hiểu các khai báo đó là thành viên của một lớp được tạo ngầm, đồng thời yêu cầu tệp có một `main` hợp lệ để khởi chạy.

Ví dụ `Profile.java`:

```java
String name = "An";

String greeting() {
    return "Xin chao, " + name;
}

void main() {
    println(greeting());
}
```

Ở đây `name` là **trường của lớp ngầm định**, `greeting()` và `main()` là **phương thức thực thể**. Chúng có thể tham chiếu nhau giống như khi cùng nằm trong một lớp Java được khai báo tường minh; `main` không cần tạo đối tượng bằng tay.

Theo đặc tả JDK 24, lớp ngầm định:

- Là một lớp cấp cao nhất (*top-level*), `final`, thuộc **unnamed package** và kế thừa `Object`.
- Có hàm khởi tạo mặc định không tham số, không tự khai báo constructor khác, không khai báo `extends` hay `implements`.
- Có thể chứa các trường, phương thức, lớp và interface thành viên. Không chứa khai báo `package`, constructor viết tường minh hoặc khối khởi tạo instance/static tại cấp tệp.
- Có tên do môi trường triển khai chọn (thường suy ra tên tệp khi biên dịch), nhưng **mã nguồn không được tham chiếu tên lớp ngầm định đó** để gọi `new Profile()`, khai báo kiểu `Profile` hoặc mở rộng nó.
- Cần có ít nhất một phương thức `main` có thể chạy được; nếu thiếu, biên dịch thất bại.

Điểm quan trọng: **không phải bỏ đi mô hình hướng đối tượng**. Lớp vẫn tồn tại; lập trình viên chỉ lược bớt phần khai báo chưa cần cho chương trình nhỏ. Khi ứng dụng lớn lên, bạn có thể bọc những thành viên đang có bằng một lớp tường minh, bổ sung package và tổ chức nhiều lớp như bình thường.

### Các kiểu `main` được hỗ trợ

Với JEP 495, phương thức khởi chạy phải trả về `void` và có một trong hai dạng tham số: **không tham số**, hoặc **một tham số `String[]`** (cú pháp `String...` cũng tương đương). `main` có thể là `static` hoặc instance; quyền truy cập hợp lệ là `public`, `protected` hoặc mặc định (package-private), **không phải `private`**.

Ví dụ về các khai báo có thể khởi chạy:

```java
void main() { /* ... */ }
```

```java
void main(String[] args) { /* ... */ }
```

```java
static void main() { /* ... */ }
```

```java
public static void main(String[] args) { /* ... */ }
```

Các đoạn trên minh họa **những lựa chọn khác nhau**, không phải ghép cả bốn vào một tệp. Có thể có overload `main` cùng tên nhưng khác tham số; khi có cả dạng `main(String[])` và `main()`, trình khởi chạy **ưu tiên dạng nhận `String[]`**, kể cả nếu bạn không truyền đối số từ dòng lệnh.

Ví dụ đầy đủ `ArgsDemo.java` trên JDK 24:

```java
void main() {
    println("Khong co tham so");
}

void main(String[] args) {
    println("So doi so: " + args.length);
}
```

Chạy:

```bash
java --enable-preview --source 24 ArgsDemo.java mot hai
```

Kết quả:

```text
So doi so: 2
```

Đối với `main` không phải `static`, launcher tạo một thể hiện của lớp đầu vào qua constructor không tham số phù hợp rồi mới gọi phương thức. Quy tắc mở rộng này cũng áp dụng cho **lớp khai báo tường minh** khi chạy trên JDK có hỗ trợ tính năng; nó không bị giới hạn ở simple source file.

## 4. Hai cơ chế tự nhập trong JDK 24

### 4.1. Các hàm console ngắn từ `java.io.IO` — chỉ nên dùng khi học JEP 495

JDK 24 preview cung cấp `java.io.IO` và tự nhập các thành viên `static` của nó vào **simple source file**, tương đương `import static java.io.IO.*;`. Các hàm có ích gồm:

| Hàm ở JDK 24 simple source file | Tác dụng |
|---|---|
| `println(value)` | In giá trị và xuống dòng. |
| `println()` | In một dòng trống. |
| `print(value)` | In giá trị không tự thêm dòng mới. |
| `readln(prompt)` | Hiện lời nhắc, đọc một dòng văn bản. |
| `readln()` | Đọc một dòng văn bản. |

Ví dụ `Greet.java` dành **riêng cho JDK 24**:

```java
void main() {
    String name = readln("Ten cua ban: ");
    println("Xin chao, " + name + "!");
}
```

Chạy `java --enable-preview --source 24 Greet.java`, rồi nhập một tên ở terminal để quan sát kết quả. API console này dành cho bài tập tương tác đơn giản; với ứng dụng nghiệp vụ cần kiểm soát encoding, luồng chuẩn/luồng lỗi, log, kiểm thử I/O hoặc đọc file, tiếp tục dùng những API phù hợp như `System.in`, `System.out`, `java.nio.file` và logging framework.

**Không dùng mã `java.io.IO` của preview 24 làm khuyến nghị cho JDK hiện tại:** từ JDK 25, lớp `IO` được chuyển sang **`java.lang.IO`**, và hàm `static` của nó **không còn được tự nhập**. Phần 7 đưa ví dụ chuyển đổi chính xác.

### 4.2. Tự nhập `java.base` trong simple source file

Ngoài các hàm `IO`, simple source file ở JDK 24 được tự nhập các lớp và interface công khai từ các package mà module `java.base` xuất ra, như thể có:

```java
import module java.base;
```

Vì thế có thể dùng trực tiếp `List`, `Map`, `Stream`, `Collectors`... mà không cần khai báo `import java.util.*;` hay `import java.util.stream.*;` trong **simple source file**. Ví dụ `Stats.java`:

```java
void main() {
    List<Integer> scores = List.of(7, 8, 10);
    int total = scores.stream()
        .mapToInt(Integer::intValue)
        .sum();

    println("Tong diem: " + total);
}
```

Đây là cách viết hợp lệ với JDK 24 khi bật preview. **Không suy rộng** rằng mọi thư viện Java hoặc thư viện bên thứ ba đều được tự nhập: chỉ các kiểu công khai từ những package được module `java.base` xuất ra nằm trong cơ chế này. Những API ở module khác vẫn cần nhập và cấu hình module/classpath thích hợp. Với source file thông thường có khai báo lớp, quy tắc `import` bình thường vẫn áp dụng.

Từ JDK 25, module import declarations (JEP 511) và compact source files (JEP 512) đều đã là tính năng chuẩn, nên **khả năng tự nhập kiểu thuộc `java.base` vẫn còn**; chỉ cách tự nhập các hàm console đã thay đổi như mô tả ở trên.

## 5. Biên dịch và chạy trên đúng JDK 24

Ví dụ thiết lập trên Windows, macOS hoặc Linux đều cần một bản **JDK 24 đầy đủ**. Đầu tiên xác minh hai lệnh thuộc đúng bộ cài:

```bash
java --version
javac --version
```

Cả hai phải báo số phiên bản bắt đầu bằng `24`. Nếu có nhiều bản JDK, kiểm tra thêm đường dẫn thực thi (`where.exe java` / `where.exe javac` trên Windows, `command -v java` / `command -v javac` trên macOS/Linux), và bảo đảm `PATH` trỏ đến đúng JDK 24.

### Cách A: Chạy trực tiếp một tệp nguồn

Lưu ví dụ `HelloWorld.java` ở phần 2 rồi chạy:

```bash
java --enable-preview --source 24 HelloWorld.java
```

Cách này dùng chế độ **source-file mode**: launcher biên dịch nguồn trong bộ nhớ rồi chạy, không đòi hỏi bạn biên dịch thủ công ra `.class`. Khi đang dùng chính JDK 24, tài liệu launcher cũng cho phép lược bỏ `--source 24` nếu đã bật `--enable-preview`; tuy vậy, việc ghi rõ phiên bản giúp bài thực hành dễ kiểm chứng hơn.

### Cách B: Biên dịch trước, rồi chạy class

Trong thư mục chứa `HelloWorld.java`:

```bash
javac --enable-preview --release 24 HelloWorld.java
java --enable-preview HelloWorld
```

Với cách cài đặt JDK 24 phổ biến, `javac` tạo `HelloWorld.class` từ simple source file. Tên này là **quyết định của trình biên dịch/triển khai**, không có nghĩa mã Java bên trong được phép tham chiếu lớp ngầm định theo tên.

Có thể lưu file kết quả vào thư mục `out` (tạo `out` trước nếu cần), biên dịch bằng `javac --enable-preview --release 24 -d out HelloWorld.java`, sau đó chạy `java --enable-preview -cp out HelloWorld`.

| Cách chạy | JDK 24 | JDK 25 trở lên khi dùng cú pháp chuẩn |
|---|---|---|
| Chạy tệp nguồn | `java --enable-preview --source 24 HelloWorld.java` | `java HelloWorld.java` |
| Biên dịch | `javac --enable-preview --release 24 HelloWorld.java` | `javac HelloWorld.java` |
| Chạy class đã biên dịch | `java --enable-preview HelloWorld` | `java HelloWorld` |
| Nhập/xuất rút gọn | `println(...)`, `readln(...)` trong simple source file | `IO.println(...)`, `IO.readln(...)` |

**Chú ý về preview:** Cờ `--enable-preview` phải được thiết lập ở **cả lúc biên dịch và lúc chạy** mã class dùng preview JDK 24. Khi dùng `javac --enable-preview`, `--release 24` hoặc `--source 24` phải trùng với phiên bản của **trình biên dịch đang dùng**. Không thể dùng `javac` của JDK 25+ để biên dịch cú pháp preview của JDK 24 chỉ bằng cách thêm `--release 24 --enable-preview`; hãy dùng đúng JDK 24 hoặc chuyển mã sang cú pháp đã chuẩn hóa.

Kết quả build sử dụng preview không nên xem là artefact nhị phân tương thích lâu dài với các JDK tương lai. Khi nâng cấp JDK hoặc chuẩn hóa dự án, hãy **biên dịch lại nguồn**, chạy kiểm thử và kiểm tra thay đổi API.

## 6. Thực hành: cộng các số từ đối số dòng lệnh

Bài toán: viết chương trình nhận một hoặc nhiều số nguyên, tính tổng, sau đó in kết quả. Ví dụ `Sum.java` dưới đây sử dụng **JEP 495 của Java 24**:

```java
void main(String[] args) {
    if (args.length == 0) {
        println("Cach dung: java ... Sum.java <so1> <so2> ...");
        return;
    }

    int total = 0;
    for (String value : args) {
        total += Integer.parseInt(value);
    }

    println("Tong = " + total);
}
```

Chạy:

```bash
java --enable-preview --source 24 Sum.java 3 5 7
```

Kết quả:

```text
Tong = 15
```

Ví dụ cho thấy `void main(String[] args)` vừa tránh các khai báo không cần thiết, vừa đọc được tham số dòng lệnh. Tuy nhiên `Integer.parseInt` sẽ ném `NumberFormatException` nếu đối số không phải số nguyên, và phép cộng `int` có thể tràn số khi tổng vượt phạm vi. Đối với ứng dụng nghiêm túc, hãy thêm xử lý lỗi nhập và chọn kiểu số phù hợp.

**Bài tập tự kiểm tra:**

1. Đổi `main(String[] args)` thành `main()` và thử tham chiếu `args`; giải thích lỗi biên dịch.
2. Bổ sung phương thức `int parse(String value)` trong cùng tệp, gọi từ `main`; quan sát rằng hai phương thức là thành viên của cùng lớp ngầm định.
3. Thêm overload `void main()` bên cạnh `void main(String[] args)` và kiểm tra phương thức nào được chọn.
4. Chuyển nguồn `Sum.java` sang JDK 25+ bằng cách thay `println` thành `IO.println` và bỏ cờ preview; chạy lại bộ đầu vào tương tự.

## 7. Chuyển từ JEP 495 sang JDK hiện hành: JEP 512 (Java 25+)

Đây là phần quan trọng nhất để không giữ lại ví dụ **đã lỗi thời** của bản preview.

| Khía cạnh | JDK 24 — JEP 495 (preview lần 4) | Từ JDK 25 — JEP 512 (chuẩn) |
|---|---|---|
| Tên tính năng | *Simple Source Files and Instance Main Methods* | *Compact Source Files and Instance Main Methods* |
| Tình trạng | Preview; yêu cầu `--enable-preview` | Tính năng ngôn ngữ chuẩn; **không cần cờ preview cho tính năng này** |
| `void main()` ngoài lớp | Hỗ trợ khi bật preview | Hỗ trợ mặc định |
| `main` instance trong lớp tường minh | Hỗ trợ khi bật preview | Hỗ trợ mặc định |
| Nhập tự động từ `java.base` trong tệp rút gọn | Có | Có |
| Lớp tiện ích console | `java.io.IO` (preview API) | `java.lang.IO` (chuẩn) |
| Gọi console rút gọn trong tệp | `println("Hi")` | `IO.println("Hi")` |
| Chạy trực tiếp | `java --enable-preview --source 24 Hi.java` | `java Hi.java` |

**Ví dụ mã phù hợp JDK 25+ (`HelloWorld.java`):**

```java
void main() {
    IO.println("Xin chao, Java!");
}
```

Chạy:

```bash
java HelloWorld.java
```

**Nếu muốn dùng biểu thức I/O giống nhau trên JDK 24 và JDK 25+:**

```java
void main() {
    System.out.println("Xin chao, Java!");
}
```

Mã này tránh phụ thuộc vào thay đổi vị trí `IO` và cơ chế nhập `static`. Tuy nhiên **vẫn cần `--enable-preview` trên JDK 24**, vì bản thân việc dùng `void main()` mà không bao quanh bằng `class` là tính năng preview ở phiên bản đó. Nếu cần hỗ trợ phiên bản Java cũ hơn nữa, dùng lớp tường minh với `public static void main(String[] args)`.

### Cách nâng cấp mã cũ từ Java 24

1. Chuyển JDK biên dịch và chạy sang một phiên bản được hỗ trợ có JEP 512 (JDK 25+), xác nhận `java --version` và `javac --version`.
2. Trong simple source file, đổi các lệnh `println(...)`, `print(...)`, `readln(...)` không có tiền tố thành `IO.println(...)`, `IO.print(...)`, `IO.readln(...)`, hoặc thay bằng API I/O thông thường phù hợp.
3. Nếu mã có tham chiếu rõ `java.io.IO`, đổi sang `java.lang.IO`; kiểm tra vị trí import và hành vi console (cách triển khai `IO` cũng thay đổi ở JDK 25).
4. Bỏ `--enable-preview` khi **không còn sử dụng tính năng preview khác** trong dự án.
5. Biên dịch và chạy kiểm thử lại; rà soát môi trường build, IDE, script và CI vì chúng có thể đang cấu hình JDK/preview riêng.

Ví dụ **không tương đương giữa các bản**: sao chép nguyên `println("Hi")` từ bài JDK 24 sang compact source file trên JDK 25 rồi chạy `java Hi.java` có thể gây lỗi không tìm thấy phương thức. Hãy đổi thành `IO.println("Hi")` hoặc `System.out.println("Hi")`.

## 8. Khi nào nên dùng?

**Phù hợp:** bài tập Java, trình diễn thuật toán, script khảo sát API, công cụ dòng lệnh rất nhỏ, ví dụ đào tạo về Java 24/25, hoặc file test thủ công có một điểm vào rõ ràng.

**Nên chuyển sang lớp và cấu trúc dự án đầy đủ** khi mã cần package đặt tên, API chia sẻ giữa nhiều lớp/module, DI/framework, tổ chức test tự động phức tạp, quản lý dependency và cấu hình build ở quy mô nhóm. Simple/compact source file chỉ giúp rút gọn phần khai báo ban đầu; nó **không phải** một ngôn ngữ Java mới, không thay thế Maven/Gradle, và không giải quyết quản lý kiến trúc dự án.

Với codebase cần hỗ trợ nhiều bản JDK, hãy cân nhắc:

- Dùng cấu trúc `class` + `public static void main(String[] args)` nếu muốn tương thích rộng.
- Dùng compact source file theo chuẩn JDK 25+ khi baseline của dự án từ 25 trở lên.
- Chỉ dùng JDK 24 preview để kiểm tra lại mã hoặc hành vi phụ thuộc phiên bản đó; tránh đưa dependency preview 24 vào mã sản phẩm mới.

## 9. Lỗi thường gặp và cách xác minh

| Hiện tượng | Cách xử lý |
|---|---|
| Trên JDK 24: lỗi “preview features are disabled” | Thêm `--enable-preview` khi chạy nguồn; khi biên dịch thủ công dùng `javac --enable-preview --release 24`, khi chạy class thêm `java --enable-preview`. |
| Trên JDK 24: `IO.println` không tìm thấy như ví dụ JDK 25 | Dùng `println` được nhập tự động trong simple source file; hoặc `System.out.println`. `java.lang.IO` của JDK 25 không tồn tại ở cùng vị trí trên JDK 24. |
| Trên JDK 25+: `println` không tìm thấy | Đổi thành `IO.println` (hoặc `System.out.println`); không nhầm cú pháp preview với cú pháp chuẩn. |
| `javac --enable-preview --release 24` trên JDK 25 báo lỗi | Chỉ có thể bật preview của đúng phiên bản JDK đang biên dịch; dùng JDK 24 hoặc nâng cấp nguồn theo JEP 512. |
| Có `void main()` nhưng `args` không tồn tại | Dùng `void main(String[] args)` nếu cần tham số dòng lệnh. |
| Tệp có nhiều phương thức `main`, chương trình chạy sai nhánh | Nhớ `main(String[])` được ưu tiên hơn `main()`; tránh overload gây khó đọc. |
| Tìm cách `new` lớp ngầm định từ mã Java khác | Lớp ngầm định không có tên tham chiếu được trong source; hãy chuyển sang lớp được khai báo rõ nếu muốn tái sử dụng. |
| IDE chạy được, terminal không chạy được hoặc ngược lại | Xác minh JDK thực tế của IDE, terminal, build tool và cờ preview; kiểm tra các lệnh `java --version`, `javac --version`. |

## 10. Checklist kiến thức

- [ ] Giải thích được vì sao `void main()` ngoài `class` vẫn có một lớp Java thật sự ở phía sau.
- [ ] Phân biệt được `main()`, `main(String[] args)`, instance và `static`; biết quy tắc ưu tiên khi có cả hai dạng tham số.
- [ ] Chạy thành công ít nhất một simple source file bằng **JDK 24 + `--enable-preview`** nếu đang thực hành bản 24.
- [ ] Biết `java.io.IO` và cách gọi `println(...)` không có tiền tố thuộc **preview JDK 24**.
- [ ] Biết cú pháp **JDK 25+** là `IO.println(...)` với `java.lang.IO` và **không cần preview** cho compact source files.
- [ ] Biết khi nào phải dùng lớp tường minh và khi nào nên nâng cấp khỏi JDK 24.

## Tài liệu tham khảo chính thức

1. [OpenJDK — JEP 495: Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495) — phạm vi và thiết kế của tính năng trên JDK 24.
2. [Oracle — Java 24: Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html) — ví dụ và quy tắc triển khai ở JDK 24.
3. [Oracle — Java 24: Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) — cách dùng `--enable-preview` khi biên dịch và chạy.
4. [Oracle — Java 24: `java` Launcher](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — chế độ chạy trực tiếp file nguồn.
5. [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — đặc tả chuẩn hóa trong Java 25.
6. [Oracle — Java 25: Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — cú pháp `IO.println` và cách chạy chuẩn.
7. [Oracle — Java Language Changes for Java SE 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — khác biệt giữa JEP 495 và JEP 512.
