# Nhập, xuất cơ bản bằng java.lang.IO của Java 25

## 1. Mục tiêu và phạm vi

Bài này thuộc chương **Chương trình gọn** trong module `JAVA_VERSION_JAVA23`. Mặc dù các ý tưởng về *implicitly declared classes* và *instance main methods* đã được thử nghiệm quanh Java 23, trọng tâm trực tiếp của bài là **nhập/xuất cơ bản qua `java.lang.IO` đã chuẩn hóa ở Java 25**, tức cơ chế vẫn có giá trị trên JDK hiện đại.

Sau bài học, người học có thể:

1. Dùng đúng `IO.print(Object)`, `IO.println(Object)`, `IO.println()`, `IO.readln()` và `IO.readln(String prompt)`.
2. Phân biệt **in không xuống dòng**, **in kết thúc dòng**, **prompt** và **đọc một dòng từ standard input**.
3. Viết compact source file có `void main()` và chương trình Java dạng class truyền thống dùng cùng API.
4. Hiểu vì sao `IO` được dùng không cần import package trong mọi source Java 25+, nhưng các static methods của nó **không được import ngầm**.
5. Phân biệt dòng trống `""` với **EOF trả về `null`**, đọc số và xử lý lỗi nhập hợp lý.
6. Chạy bằng terminal, IDE, pipe/redirect; nhận diện vấn đề charset, buffering và việc trộn các API đọc `System.in`.
7. Quyết định khi nào nên dùng `IO`, `Console`, `Scanner`, `BufferedReader` hoặc API tệp/nhị phân chuyên dụng.
8. Chuyển mã Java 23–24 preview cũ sang `java.lang.IO` chuẩn trên Java 25+ mà không mang theo cú pháp lỗi thời.

> **Trạng thái hiện hành đến 29/11/2026:** **JEP 512 — Compact Source Files and Instance Main Methods** đã thành **final/standard trong Java 25**. Class `java.lang.IO` tồn tại từ Java 25 và còn áp dụng trên JDK mới; không cần `--enable-preview` cho `IO` hoặc compact source files. Java 23 là bản **non-LTS** đã hết vòng cập nhật thông thường: hãy dùng JDK còn được vendor hỗ trợ để chạy mã mới, và không nhầm preview API cũ với API hiện hành.

**Phạm vi:** `IO` là API nhỏ cho **line-oriented standard I/O** trong các bài học, chương trình ngắn và command-line tools đơn giản; nó **không** là thư viện đọc file, networking, password-safe input hay logging có cấu trúc.

## 2. Phân biệt Java 23 preview và Java 25 final

| JDK | Cột mốc | Vị trí lớp IO | Trạng thái và cách viết |
|---|---|---|---|
| Java 23 | **JEP 477**, Implicitly Declared Classes and Instance Main Methods (Third Preview) | `java.io.IO` trong preview | Compact source từng ngầm static-import các phương thức I/O |
| Java 24 | **JEP 495**, Simple Source Files and Instance Main Methods (Fourth Preview) | `java.io.IO` preview | API/semantics chưa ổn định |
| **Java 25** | **JEP 512**, Compact Source Files and Instance Main Methods | **`java.lang.IO`** | **Final**: viết `IO.println(...)` hoặc static import tường minh |
| Java 26–27 | Sử dụng API đã được chuẩn hóa từ 25 | `java.lang.IO` | Không cần preview chỉ vì `IO` hay compact source |

**Ba thay đổi cần ghi nhớ:**

1. Java 25 chuyển lớp I/O tiện ích từ **`java.io.IO` preview** sang **`java.lang.IO` chuẩn**.
2. Static methods của `IO` **không còn được import ngầm** vào compact source files; `println("Hi")` không tự hợp lệ, phải viết `IO.println("Hi")` hoặc thêm `import static java.lang.IO.println;`.
3. Implementation Java 25 đọc/ghi từ **`System.in`/`System.out`**, không dựa vào việc terminal có thiết bị console tương tác.

Đây là lý do bài học nằm trong module tìm hiểu **hướng tiến hóa từ Java 23**, nhưng hướng dẫn lập trình cụ thể dựa trên **Java 25+**, không tiếp tục sử dụng code preview không ổn định. Một chương trình Java 23 dùng `java.io.IO` **không thể** được nâng bằng cách giữ nguyên source/binary và chỉ bỏ cờ preview.

## 3. API thực tế của `java.lang.IO`

Theo Javadoc chuẩn của Java 25, `java.lang.IO` là một `final class` có các static methods:

| Phương thức | Kiểu trả về | Tác dụng | Lưu ý |
|---|---|---|---|
| `IO.print(Object obj)` | `void` | Viết dạng chuỗi lên `System.out` | **Không** tự xuống dòng |
| `IO.println(Object obj)` | `void` | Viết đối tượng và xuống dòng | Tương đương `System.out.println(obj)` |
| `IO.println()` | `void` | Viết một dòng trống | Dùng line separator |
| `IO.readln()` | `String` / `null` | Đọc một dòng từ `System.in` | Không giữ newline; EOF ngay đầu dòng trả `null` |
| `IO.readln(String prompt)` | `String` / `null` | In prompt như `IO.print`, sau đó đọc một dòng | Prompt **không** tự có newline |

`IO.readln()` trả dữ liệu **dưới dạng chuỗi**. Không có `IO.readInt()`, `IO.readDouble()`, `IO.printf()`, `IO.readPassword()` hay `IO.readFile()`. Cần tự parse số, dùng `String.format`/`System.out.printf` nếu cần format nâng cao, hoặc dùng thư viện I/O chuyên dụng.

### 3.1. In ra màn hình

Tạo chương trình compact **`Print25.java`**:

```java
void main() {
    IO.print("Tổng = ");
    IO.println(3 + 4);
    IO.println();
    IO.println(true);
    IO.println((Object) null);
}
```

Kết quả:

```text
Tổng = 7

true
null
```

`IO.print` **không tự kết thúc dòng**, nên `println(3 + 4)` tiếp nối cùng dòng. `IO.println()` không đối số tạo một dòng trống. Đối với `null`, phương thức nhận `Object` in ra biểu diễn chuỗi `null`.

**Cẩn thận với mảng và các overloads:** `IO.println(new int[] {1, 2})` không in đẹp mảng số; `IO.println` chỉ có overload `Object`, khác bộ overload phong phú của `PrintStream`. Dùng `Arrays.toString(...)` (hoặc `List`) khi muốn thấy các phần tử, ví dụ:

```java
void main() {
    int[] values = {1, 2, 3};
    IO.println(Arrays.toString(values));
}
```

Compact source file Java 25 tự nhập các **types** public của `java.base`, trong đó có `java.util.Arrays`. Một source trong class thông thường cần `import java.util.Arrays;` nếu sử dụng simple name đó.

### 3.2. Đọc một dòng

`IO.readln()` đọc các ký tự cho đến dấu kết thúc dòng (ví dụ Enter) hoặc EOF; dấu kết thúc dòng **không nằm trong kết quả**. Nó **không tự trim** khoảng trắng. Bảng phân biệt:

| Đầu vào | Kết quả `readln` | Xử lý phù hợp |
|---|---|---|
| `Lan` rồi Enter | `"Lan"` | Có thể dùng trực tiếp |
| `  Lan  ` rồi Enter | `"  Lan  "` | `strip()` nếu ứng dụng muốn bỏ whitespace ngoài |
| Chỉ Enter | `""` | Dòng rỗng, **không** phải EOF |
| EOF trước bất kỳ ký tự của dòng | `null` | Kết thúc xử lý hoặc thông báo EOF |
| `42` rồi Enter | `"42"` | Muốn số thì parse `Integer.parseInt` |
| Input read failure | Ném `java.io.IOError` | Phân biệt lỗi I/O với dữ liệu sai định dạng |

Một dòng `"  "` có hai dấu cách là **không rỗng** theo `isEmpty()` nhưng **là blank** theo `isBlank()`. Khi làm sạch input, chọn phương pháp theo nghiệp vụ; không gộp `null` và `""` vào cùng thông báo một cách vô thức.

### 3.3. Lời nhắc nhập

`IO.readln("Tên: ")` làm hai bước: **in `"Tên: "` không tự xuống dòng**, sau đó đọc. Tương tự:

```java
IO.print("Tên: ");
String name = IO.readln();
```

Không đưa ký tự `\n` vào prompt trừ khi thật sự muốn lời nhắc nằm trên một dòng riêng. Khi **pipe** dữ liệu từ file, bàn phím không echo ký tự đã gõ; vì thế prompt và output tiếp theo có thể nối cùng dòng. Đây là khác biệt presentation, **không phải đọc sai input**.

### 3.4. Một số hành vi không nên đoán

- `IO.println` viết dòng theo `System.out.println`; `IO.print` viết mà không thêm line separator.
- `IO.readln` có thể **blocking** trong khi đợi một dòng hoặc EOF; nó không tự đặt timeout.
- `IO.readln` **không validate dữ liệu**: parse, range checks, masking, error handling là nhiệm vụ ứng dụng.
- `readln` không yêu cầu `System.console() != null`; nó đọc từ `System.in` và có thể hoạt động với pipe/redirect.
- `IO` không quản lý mật khẩu được che echo, không có các phương thức lấy token theo whitespace như `Scanner`.

## 4. Ví dụ Hello World trong compact source file

Tạo **`Hello25.java`**:

```java
void main() {
    IO.println("Xin chào từ Java 25!");
}
```

Chạy:

```bash
java --version
javac --version
java Hello25.java
```

Kỳ vọng:

```text
Xin chào từ Java 25!
```

**Tại sao mã hợp lệ?**

- Compact source file có phương thức `void main()` đứng ở cấp file, không có declaration `class` bao ngoài. Compiler tạo **implicitly declared class** ở unnamed package.
- `main()` có thể là **instance main** và không cần `public static`/`String[] args` trong ví dụ này.
- `IO` có sẵn bằng **simple class name** vì thuộc `java.lang`, một package được implicit import trong mọi Java source.
- **Không** có static import ngầm cho `println`; viết `IO.println(...)` mới đúng nếu không có `import static`.
- `java Hello25.java` thực hiện source-file launch (biên dịch rồi chạy), không cần `javac` riêng.

Có thể compile rồi run:

```bash
javac --release 25 Hello25.java
java Hello25
```

`--release 25` dùng API/ngữ pháp Java 25 và tạo class-file thường major **69**. Khi target JVM chỉ là Java 23 (major **67**), **không** chạy được class Java 25. Lệnh `javac --release 23 Hello25.java` trên compiler mới **không** backport `java.lang.IO`; cũng không hợp lệ nếu dùng cú pháp compact source của Java 25 chưa được chuẩn hóa trên target 23.

> **Không cần `--enable-preview` khi chỉ dùng compact source files và `java.lang.IO` trên Java 25+.** Bật flag ấy trên JDK mới chỉ vì đọc một tutorial preview cũ là nhầm trạng thái feature.

## 5. Dùng `IO` với class thông thường và static import

`java.lang.IO` **không bị giới hạn cho compact source files**. Tạo **`NamedHello25.java`**:

```java
public final class NamedHello25 {
    public static void main(String[] args) {
        IO.print("Xin chào, ");
        IO.println(args.length == 0 ? "khách" : args[0]);
    }
}
```

Biên dịch/chạy trên JDK 25+:

```bash
javac --release 25 NamedHello25.java
java NamedHello25
java NamedHello25 Lan
```

Output tương ứng:

```text
Xin chào, khách
Xin chào, Lan
```

Đây là **hai lần chạy**, mỗi lần xuất một dòng. `IO` dùng được không cần `import java.lang.IO;` vì Java luôn implicit-import các types public trong `java.lang`; không cần viết chương trình gọn để có quyền dùng API này.

### 5.1. Static methods không được nhập ngầm

Nếu viết trong **`Wrong25.java`**:

```java
void main() {
    println("Hello");
}
```

compiler Java 25 có thể báo `cannot find symbol: method println(String)`. Sửa bằng **`IO.println("Hello")`** — cách rõ ràng nhất.

Hoặc import tường minh method. File **`StaticHello25.java`**:

```java
import static java.lang.IO.println;

public final class StaticHello25 {
    public static void main(String[] args) {
        println("Xin chào với static import!");
    }
}
```

`import static java.lang.IO.*;` cũng được Java cho phép, nhưng dùng nhiều static imports có thể tạo trùng tên và khó xác định nguồn. **Không** giả định compact source file tự import toàn bộ methods từ `java.lang.IO` chỉ vì Java 23 preview từng làm vậy với `java.io.IO`.

### 5.2. Compact source file có import types rộng hơn

Java 25 compact source file được coi như đã có một **module import on-demand của `java.base`**. Vì vậy ngoài `String` và `IO`, ví dụ sau dùng `List` mà không cần `import java.util.List;`:

```java
void main() {
    List<String> names = List.of("Lan", "Minh", "An");
    IO.println("Số người = " + names.size());
}
```

Mẫu **trong class thông thường** thì cần `import java.util.List;` hoặc import hợp lệ tương đương:

```java
import java.util.List;

public final class NamedList25 {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh");
        IO.println(names.size());
    }
}
```

**Điều cần phân biệt:** compact source tự nhập **tên kiểu public** từ các packages xuất bởi `java.base`; **không** đồng nghĩa tự static-import methods từ `IO`. Nếu có hai type names xung đột, vẫn cần imports tường minh hoặc tên đầy đủ.

## 6. Đọc tên: prompt, input trống và EOF

Tạo file **`Greet25.java`**:

```java
void main() {
    String name = IO.readln("Tên của bạn: ");

    if (name == null) {
        IO.println();
        IO.println("Đã hết dữ liệu đầu vào (EOF).");
        return;
    }

    String cleaned = name.strip();
    if (cleaned.isEmpty()) {
        IO.println("Bạn chưa nhập tên.");
        return;
    }

    IO.println("Xin chào, " + cleaned + "!");
}
```

Chạy tương tác:

```bash
java Greet25.java
```

Ví dụ người dùng gõ `Lan` và nhấn Enter:

```text
Tên của bạn: Lan
Xin chào, Lan!
```

**Đây là hiển thị của một terminal tương tác:** đoạn `Lan` trên dòng đầu là ký tự người dùng nhập và được terminal echo, **không phải `IO.readln` tự in lại dữ liệu**.

### 6.1. Dùng pipe để test mà không cần gõ

Linux/macOS hoặc terminal POSIX:

```bash
printf 'Lan\n' | java Greet25.java
printf '\n' | java Greet25.java
printf '' | java Greet25.java
```

Với đầu vào `Lan` qua pipe, output có thể là:

```text
Tên của bạn: Xin chào, Lan!
```

Do pipe **không echo lại ký tự `Lan` và Enter**; prompt không tự xuống dòng. Đây là khác biệt về hiển thị, **không** phải hành vi sai. Với dòng trống, kết quả là `Bạn chưa nhập tên.`; với EOF, chương trình vào nhánh `name == null`.

Trong Windows PowerShell có thể dùng:

```powershell
"Lan" | java Greet25.java
"" | java Greet25.java
```

Để kiểm tra EOF thật, dùng một file rỗng làm standard input qua command runner phù hợp, hoặc gõ tín hiệu EOF theo terminal đang dùng. Khác với POSIX, lệnh PowerShell pipeline có các quy tắc encoding/line endings riêng: với dữ liệu Unicode tiếng Việt, cần xác minh encoding của terminal, không lấy sự khác nhau về hiển thị làm bằng chứng ứng dụng xử lý sai.

### 6.2. Giải thích ba trạng thái

| Trạng thái | `name == null` | `name.isEmpty()` | `name.isBlank()` |
|---|---:|---:|---:|
| EOF trước khi đọc ký tự | **true** | Không được gọi (NullPointerException) | Không được gọi |
| Người dùng chỉ Enter, `""` | false | **true** | **true** |
| Nhập ba spaces, `"   "` | false | false | **true** |
| Nhập `" Lan "` | false | false | false |

**Luôn kiểm `null` trước khi gọi `strip()`/`isBlank()`/`length()`**. `String.strip()` tạo chuỗi mới, có thể loại whitespace đầu/cuối theo Unicode; việc chuẩn hóa như vậy phải căn cứ nghiệp vụ (tên có thể cần giữ spaces nội bộ).

## 7. Đọc số và vòng lặp xác thực đơn giản

`IO.readln` **không parse số**. Viết chương trình **`Number25.java`**:

```java
void main() {
    while (true) {
        String line = IO.readln("Nhập số nguyên từ 0 đến 120 (q để thoát): ");

        if (line == null) {
            IO.println();
            IO.println("Kết thúc đầu vào.");
            return;
        }

        String value = line.strip();
        if (value.equalsIgnoreCase("q")) {
            IO.println("Đã thoát.");
            return;
        }

        if (value.isEmpty()) {
            IO.println("Dòng trống; vui lòng nhập số.");
            continue;
        }

        try {
            int number = Integer.parseInt(value);
            if (number < 0 || number > 120) {
                IO.println("Số phải trong khoảng 0..120.");
                continue;
            }
            IO.println("Giá trị hợp lệ: " + number);
        } catch (NumberFormatException ex) {
            IO.println("Không phải số nguyên 32-bit hợp lệ.");
        }
    }
}
```

Chạy tương tác với:

```bash
java Number25.java
```

Kiểm bằng pipe trên POSIX:

```bash
printf 'abc\n200\n42\nq\n' | java Number25.java
```

Các phản hồi nghiệp vụ (không tính prompt dính nhau khi pipe) phải chứa:

```text
Không phải số nguyên 32-bit hợp lệ.
Số phải trong khoảng 0..120.
Giá trị hợp lệ: 42
Đã thoát.
```

**Tránh vòng lặp vô hạn:** khi dùng pipe đã hết dữ liệu, `IO.readln` trả `null` và chương trình **return**. Không đặt logic `if (line == null) continue;`, vì khi EOF đã xuất hiện, lặp có thể không bao giờ kết thúc.

### 7.1. Vì sao phải `strip()` trước `parseInt`?

`Integer.parseInt(" 42 ")` sẽ ném `NumberFormatException`. Nếu yêu cầu chấp nhận spaces quanh số, dùng `Integer.parseInt(line.strip())`. Chương trình vẫn phải xử lý:

- Chuỗi rỗng/whitespace-only.
- Chữ cái, dấu thập phân hay ký tự không hợp lệ.
- Giá trị vượt phạm vi `int` (số rất dài).
- Giá trị hợp cú pháp nhưng ngoài giới hạn nghiệp vụ 0..120.

**Không bắt `NumberFormatException` rồi in lại nguyên input chứa dữ liệu nhạy cảm.** Thông báo chung và event log có kiểm soát tốt hơn.

### 7.2. Đừng cho phép nhập liệu dài vô hạn trong dịch vụ công khai

`IO.readln` là tiện ích cho standard input, không cung cấp sẵn cơ chế giới hạn số ký tự mỗi dòng, deadline/timeout hoặc parsing schema. Với dữ liệu không đáng tin (đặc biệt server/protocol), chọn reader/parser có **giới hạn input**, xử lý quotas, cancellation và security. Việc mã ngắn không thay thế threat model.

## 8. Một chương trình gọn có nhiều bước nhập/xuất

Tạo file **`Sum25.java`**:

```java
void main() {
    String left = IO.readln("Số A: ");
    if (left == null) {
        IO.println();
        IO.println("Không có dữ liệu A.");
        return;
    }

    String right = IO.readln("Số B: ");
    if (right == null) {
        IO.println();
        IO.println("Không có dữ liệu B.");
        return;
    }

    try {
        int a = Integer.parseInt(left.strip());
        int b = Integer.parseInt(right.strip());
        int sum = Math.addExact(a, b);

        IO.print("Tổng = ");
        IO.println(sum);
    } catch (NumberFormatException ex) {
        IO.println("Lỗi: A và B phải là số nguyên.");
    } catch (ArithmeticException ex) {
        IO.println("Lỗi: tổng vượt giới hạn số nguyên int.");
    }
}
```

Chạy trực tiếp:

```bash
java Sum25.java
```

Ví dụ người dùng nhập 2 và 3:

```text
Số A: 2
Số B: 3
Tổng = 5
```

Chạy pipe:

```bash
printf '2\n3\n' | java Sum25.java
```

Output thường là:

```text
Số A: Số B: Tổng = 5
```

Vì các prompt không thêm newline và pipe không echo input. Nếu muốn output có line breaks ổn định trong scripts, ứng dụng có thể tự gọi `IO.println()` sau khi đọc (chấp nhận thêm blank lines khi chạy tương tác), hoặc **tách mode interactive vs batch**, không ép một định dạng presentation cho mọi kênh.

**Vì sao dùng `Math.addExact`?** Phép cộng `int` thông thường có thể overflow im lặng. Khi bài tập được nâng lên CLI công cụ tính toán thật, kiểm tra dữ liệu và overflow làm kết quả đáng tin hơn, dù không phải tính năng riêng của `IO`.

## 9. Encoding, buffering và `System.in`: các ràng buộc quan trọng

### 9.1. Mã hóa đầu vào được chọn như thế nào?

Theo đặc tả `java.lang.IO` từ Java 25:

- `IO.readln()` và `IO.readln(prompt)` **đọc byte từ `System.in` rồi decode thành ký tự**.
- Charset để decode lấy từ property **`stdin.encoding`** nếu property hợp lệ và có charset tương ứng.
- Nếu property **không tồn tại** hoặc giá trị không tải được, `IO` dùng **UTF-8** làm mặc định.
- Byte sequences bị lỗi mã hóa hoặc không ánh xạ được được thay bằng **replacement string** của charset; không phải cứ đầu vào byte sai là ném `MalformedInputException`.
- Decoder được thiết lập ở **lần đầu tiên gọi một trong hai `readln` methods**.

**Không đánh đồng `stdin.encoding` với `file.encoding` hoặc `stdout.encoding`**. Trong môi trường CLI, đầu vào và đầu ra có thể bị encode/decode theo các thiết lập khác nhau. Đối với bài lab tiếng Việt:

1. Lưu file Java source dạng UTF-8.
2. Dùng terminal/pipe gửi văn bản với encoding tương thích cấu hình đầu vào.
3. Ghi `java --version`, OS, shell và các thuộc tính relevant khi có lỗi hiển thị dấu tiếng Việt.
4. Kiểm input trong ứng dụng bằng logic nghiệp vụ; đừng tự giả định mọi ký tự xuất ra sai là do `java.lang.IO` bị lỗi.

Ví dụ quan sát properties:

```bash
java -XshowSettings:properties -version
```

Lệnh này có thể in ra nhiều properties; nếu chia sẻ logs, chỉ giữ thông tin liên quan charset/JDK, không xuất nguyên environment có tokens/đường dẫn nhạy cảm. Đối với batch processing cần encoding cố định theo giao thức, có thể dùng `InputStreamReader(System.in, StandardCharsets.UTF_8)` trong chương trình được thiết kế riêng **thay vì** `IO.readln`, và test byte streams thật.

### 9.2. Không trộn `IO.readln` với cách đọc `System.in` khác

**Ràng buộc API chính thức:** `IO.readln` có thể **đọc đệm thêm bytes vượt quá một dòng**. Sau **lần gọi `readln` đầu tiên**, nếu chương trình tiếp tục truy cập `System.in` bằng cách khác, **hành vi là unspecified**. Do đó, tránh:

```java
// VÍ DỤ SAI VỀ CHIẾN LƯỢC ĐỌC, KHÔNG DÙNG TRONG APP:
String name = IO.readln("Tên: ");
Scanner scanner = new Scanner(System.in);
String age = scanner.nextLine();
```

Lỗi không phải vì `Scanner` nói chung không tốt, mà do **hai reader khác nhau cùng cạnh tranh một nguồn byte đã bị buffer**. Lựa chọn một chủ sở hữu input:

| Kịch bản | Chọn reader | Cách tiếp cận |
|---|---|---|
| Học Java, script đơn giản, toàn bộ input theo dòng | `IO.readln` | Chỉ dùng `IO.readln` cho mọi dòng |
| Cần token parsing/regex/typed numbers | `Scanner` | Dùng **một** Scanner trên `System.in`; đừng trộn với IO.readln |
| Cần reader cấu hình charset, buffering, test dependency injection | `BufferedReader` | Tự tạo reader và truyền vào hàm xử lý |
| Đọc password terminal mà không echo | `Console.readPassword` | Phải có console phù hợp; xử lý trường hợp không có console |
| Đọc file text/csv/JSON | `Files` hoặc parser chuyên dụng | Chọn charset/schema, giới hạn kích thước và lỗi |
| Dữ liệu nhị phân/protocol | InputStream/binary decoder | Không dùng `readln` vì line-oriented |

**Trong unit tests:** các thư viện có thể thay `System.in` và `System.out` để mock I/O, nhưng `IO` có thể đã giữ state reader. Để test end-to-end, **khởi động một tiến trình Java riêng** với stdin được cấp từ test và kiểm stdout/exit status; hoặc tách logic xử lý thành hàm nhận `String`/`Reader` và cho `IO` chỉ đảm nhiệm adapter CLI.

### 9.3. Output khác input

Các lệnh `IO.print`/`IO.println` ghi vào **`System.out`** theo semantics của `System.out.print/println`; chúng không đọc `System.in`. Chương trình vẫn có thể dùng các API output khác nếu có lý do, nhưng nên thống nhất format và logging:

- **Thông báo người dùng:** `IO.println(...)` trong CLI nhỏ.
- **Thông báo lỗi cho shell scripts:** dùng `System.err.println(...)` để tách stderr và stdout nếu cần.
- **Máy đọc dữ liệu đầu ra:** dùng định dạng ổn định (CSV/JSON/protocol), loại bỏ prompt tương tác và ghi lỗi sang stderr.
- **Ứng dụng server/service:** dùng logging có cấu trúc, correlation IDs và policy, không thay logger bằng `IO.println`.

`IO` không có API tạo một `PrintStream` riêng, không quản lý output file và không cung cấp structured logging. Đó là chủ đích giữ API nhỏ.

## 10. Giới hạn về bảo mật và trải nghiệm sử dụng

### 10.1. Không dùng `IO.readln` để nhập mật khẩu nhạy cảm

`IO.readln` đọc từ standard input theo dòng; khi gõ trong terminal bình thường, **các ký tự có thể được echo trên màn hình**. Không dùng:

```java
// KHÔNG PHẢI API NHẬP PASSWORD AN TOÀN:
String password = IO.readln("Password: ");
```

Đối với chương trình terminal cần nhập passphrase, `java.io.Console.readPassword()` có chế độ không echo khi console khả dụng:

```java
import java.io.Console;
import java.util.Arrays;

public final class PasswordExample25 {
    public static void main(String[] args) {
        Console console = System.console();
        if (console == null) {
            System.err.println(
                    "Không có terminal an toàn để nhập mật khẩu.");
            return;
        }

        char[] password = console.readPassword("Mật khẩu: ");
        if (password == null) {
            System.err.println("EOF khi nhập mật khẩu.");
            return;
        }

        try {
            // Truyền char[] vào thành phần xác thực chuyên dụng.
            // Không in, lưu log hoặc chuyển bừa thành String.
            System.out.println("Đã nhận thông tin nhập.");
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

**Đây là minh họa khả năng của Console, không phải triển khai hệ thống xác thực.** Đừng lưu mật khẩu hoặc kiểm tra bằng so sánh plaintext trong code sample; xóa `char[]` sau dùng để giảm thời gian lưu dữ liệu ở bộ nhớ thông thường, nhưng không phải bảo đảm xóa sạch mọi bản sao trong hệ thống.

### 10.2. Khi `System.console() == null`

Khi JVM chạy trong container, IDE, CI hoặc nhận pipe, `System.console()` có thể trả `null`. Đây **không chứng minh standard input không có dữ liệu**: `IO.readln` vẫn có thể đọc từ `System.in` (nếu stream được cấp hợp lệ).

**Không** dùng `System.console().readLine()` mà bỏ qua null check để thay `IO.readln`. Với ứng dụng yêu cầu console an toàn, fail rõ ràng khi không có console tốt hơn fallback âm thầm sang `IO.readln` cho secrets.

### 10.3. Không dùng `IO` cho dữ liệu không đáng tin không giới hạn

CLI nhập số đơn giản có thể dùng `IO.readln`, nhưng một môi trường địch ý có thể gửi dòng rất dài, dữ liệu Unicode bất thường hoặc ngắt kết nối giữa chừng. Trong hệ thống có yêu cầu an ninh:

- Giới hạn kích thước dòng/tổng dữ liệu ở tầng transport/reader.
- Đặt timeout/cancellation nếu protocol yêu cầu.
- Parse và validate type/range trước khi sử dụng.
- Ghi log lỗi theo policy, không echo secrets hay dữ liệu nhạy cảm.
- Dùng try-with-resources, buffering/backpressure cho các API chuyên dụng khi cần.

**Tính năng chuẩn không đồng nghĩa phù hợp mọi use case**. `java.lang.IO` tối ưu cho *programming-in-the-small* và trải nghiệm học tập chứ không thay một lớp I/O có quản trị tài nguyên.

## 11. So sánh `IO` với các API nhập/xuất khác

| API | Ưu điểm | Khi nào chọn | Điều dễ sai |
|---|---|---|---|
| **`java.lang.IO` (Java 25+)** | Ngắn gọn, prompt + một dòng | Bài học, CLI nhanh, toàn bộ input line-oriented | EOF `null`, mixed `System.in` unspecified |
| **`System.out.print/println`** | Chuẩn lâu đời, chạy được JDK cũ, nhiều overloads | Output ứng dụng/CLI trên nhiều Java versions | Không có readln đi kèm, logging chưa cấu trúc |
| **`BufferedReader`** | Chủ động Reader/charset/buffering, dễ inject | CLI phức tạp, testable code, đọc text có kiểm soát | Tự xử lý IOException/EOF và lifecycle |
| **`Scanner`** | Parse token/số, delimiter, locale | Input có cấu trúc đơn giản theo token | `nextInt()`/`nextLine()` dễ gặp newline còn lại; đóng Scanner đóng stream |
| **`Console`** | Gắn với terminal tương tác, hỗ trợ `readPassword` | Prompt an toàn, nhập tại terminal | `System.console()` có thể null trong IDE/pipe |
| **`Files.readString`/`newBufferedReader`** | Đọc/ghi tệp theo path và charset | File data, configs, documents | Không tự đọc keyboard/terminal |
| **`InputStream` / binary protocols** | Xử lý bytes trực tiếp | Network, file binary, protocol | Không được decode tùy tiện bằng `readln` |
| **Logging libraries** | Structured logs, levels, routing, privacy controls | Service, production monitoring | Không dùng logger thay prompt có yêu cầu tương tác |

### 11.1. Tách core logic khỏi I/O

Khi chương trình phát triển, hãy chuyển từ *đọc ngay trong main, tính ngay, in ngay* sang:

```java
public final class SumLogic25 {
    private SumLogic25() {}

    public static String calculate(String left, String right) {
        int a = Integer.parseInt(left.strip());
        int b = Integer.parseInt(right.strip());
        return "Tổng = " + Math.addExact(a, b);
    }

    public static void main(String[] args) {
        String a = IO.readln("Số A: ");
        if (a == null) return;

        String b = IO.readln("Số B: ");
        if (b == null) return;

        try {
            IO.println(calculate(a, b));
        } catch (NumberFormatException | ArithmeticException ex) {
            IO.println("Dữ liệu không hợp lệ.");
        }
    }
}
```

Hàm `calculate` là hàm xác định, dễ unit test bằng cách truyền strings trực tiếp; còn `main` chỉ là adapter đọc/ghi. Khi chuyển sang HTTP handler, test harness hoặc message consumer, có thể **tái sử dụng core logic** mà không giả lập standard input.

### 11.2. Phân biệt thư viện `java.base` và phụ thuộc dự án

`java.lang.IO` nằm trong **`java.base`**, luôn là thành phần nền tảng của Java SE 25+; không cần thêm Maven dependency riêng. Nếu build tool không tìm thấy `IO`, thường là:

- Compiler/toolchain đang chạy JDK quá cũ.
- `--release` đặt dưới 25 và API bị ẩn đúng mục đích.
- IDE dùng Project SDK hoặc language level khác CLI.
- Source tự định nghĩa class tên `IO` dẫn đến name resolution nhầm.

**Không thêm một JAR ngoài internet với tên `java.lang.IO`** để sửa vấn đề JDK. Thay compiler/runtime toolchain đúng hoặc dùng API tương thích target cũ.

## 12. Build và kiểm thử trên JDK thực tế

### 12.1. Kiểm tra phiên bản và class-file

Các lệnh tiêu biểu (POSIX shell, Windows PowerShell cũng có thể chạy từng lệnh):

```bash
java --version
javac --version

javac --release 25 -d out Greet25.java
java -cp out Greet25
javap -verbose -classpath out Greet25
```

Đối với class-file Java 25 thông thường, kết quả `javap -verbose` có:

```text
minor version: 0
major version: 69
```

Không suy compiler JDK 25 chỉ từ major 69: compiler mới hơn vẫn có thể tạo class major 69 với `--release 25`. Kiểm `javac --version`, toolchain config và IDE/CI logs để xác định **compiler thật**.

### 12.2. Maven/Gradle — cấu hình language/API target

**Maven**: đoạn trong `pom.xml` của project thực:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
```

**Gradle Kotlin DSL**: đoạn trong `build.gradle.kts` của project đã dùng Java plugin:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
}
```

**Lưu ý:** Maven/Gradle có thể chạy trên một JVM riêng, khác compiler toolchain và JVM chạy tests; version wrappers/plugins cần tương thích JDK đang chọn. Đoạn cấu hình ở trên chỉ mô tả `release` và toolchain, **không tự làm project hoàn chỉnh**, cũng không tự chuyển một runtime Java 21 thành Java 25.

### 12.3. Kiểm output, EOF và error bằng các lần chạy riêng

Để chứng minh chương trình đủ mạnh, tạo bộ test gồm:

| Tình huống | Input | Kết quả cần xác nhận |
|---|---|---|
| Input hợp lệ | `Lan\n` | Chào Lan |
| Chỉ Enter | `\n` | Thông báo tên rỗng |
| Chỉ spaces | `   \n` | `strip()` rút thành rỗng |
| EOF ngay | 0 byte | Không ném NullPointerException, kết thúc |
| Số hợp lệ | `42\nq\n` | Báo giá trị 42 rồi thoát |
| Số chữ | `abc\nq\n` | Báo sai định dạng rồi thoát |
| Số vượt range | `999\nq\n` | Báo sai range |
| Số overflow `int` | `999999999999999999\nq\n` | Báo sai định dạng 32-bit |
| Dòng có Unicode | `Hòa\n` với encoding phù hợp | Trả text chính xác |
| Đầu vào qua pipe | Ký tự truyền nhưng không terminal echo | Prompt không tự xuống dòng, xử lý vẫn đúng |

**Không chỉ so stdout byte-for-byte ở những đường chạy interactive và piped** nếu chưa chuẩn hóa đầu ra theo yêu cầu test. Để kiểm chức năng, bạn có thể so output chứa các phản hồi nghiệp vụ dự kiến; nếu viết golden tests, xác định rõ mode và newline/charset.

### 12.4. IDE, CI và custom runtime

- IntelliJ/Eclipse/VS Code có thể dùng **JDK chạy IDE khác Project SDK/compiler/Run JRE**.
- `java Source.java` dùng JDK của **launcher `java`**, không mặc nhiên dùng compiler `javac` trên PATH.
- JUnit/test runner có thể chạy JDK khác với compiler. In `Runtime.version().feature()` trong test nếu cần xác minh.
- Container hoặc custom `jlink` image cần có Java 25+ API đúng target. `java.base` chứa `IO`, nhưng image dựa trên Java 23 **không** tự có API này.
- Ghi vendor, full build, OS/architecture và image digest khi tạo tài liệu triển khai. Java25 được dùng ở đây vì feature đã chuẩn; production phải nhận các bản vá vendor còn hỗ trợ.

## 13. Bảng lỗi thường gặp và cách sửa đúng

| Lỗi/hiện tượng | Nguyên nhân thường gặp | Hành động phù hợp |
|---|---|---|
| `cannot find symbol: class IO` | Dùng JDK < 25, hoặc `--release` đặt dưới 25 | Kiểm compiler/toolchain, chọn JDK25+ hoặc API phù hợp target cũ |
| `package java.io.IO does not exist` | Copy source **preview Java23/24** dùng vị trí lớp cũ | Đổi sang `java.lang.IO`, cập nhật calls và rebuild trên JDK25+ |
| `cannot find symbol: method println(...)` | Viết `println(...)` không có `IO.` trong compact source Java25 | Dùng `IO.println(...)` hoặc static import tường minh |
| `--enable-preview` vẫn không thấy `IO` | Preview flag không mang API mới về JDK cũ | Dùng JDK đúng API release, không “chữa” bằng cờ |
| `UnsupportedClassVersionError: ... 69 ...` | Chạy class major 69 bằng JVM cũ | Nâng runtime tương thích hoặc build lại target cũ **không dùng IO25** |
| `String.strip()` gây NullPointerException | `IO.readln` trả `null` vì EOF | Kiểm `line == null` trước mọi thao tác chuỗi |
| Dòng rỗng bị hiểu là EOF | Gộp `""` với `null` | Phân biệt empty/blank/EOF bằng điều kiện riêng |
| `NumberFormatException` | Input gồm chữ, spaces chưa xử lý, số vượt int range | `strip`, validate và `try/catch` phù hợp |
| Vòng lặp nhập chạy mãi trên pipe rỗng | Nhánh EOF dùng `continue` | Trả về/thoát loop khi `readln` trả `null` |
| Prompt và kết quả nối chung một dòng trong pipe | `readln(prompt)` in prompt **không newline**, pipe không echo input | Đây là expected; tách mode interactive và batch khi cần |
| Các ký tự tiếng Việt bị sai | Charset input/output/terminal không nhất quán | Kiểm `stdin.encoding`, UTF-8 và môi trường thực |
| Đọc mất một số dòng sau `IO.readln` | Trộn IO.readln với `Scanner`/`System.in` | Dùng duy nhất một reader strategy trong process |
| Thấy `[I@...` thay vì danh sách số | `IO.println(Object)` gọi string representation của array | Dùng `Arrays.toString(values)` |
| `System.console() == null` khi chạy IDE/CI | Không có console device tương tác | IO.readln vẫn dùng được với `System.in` khi stream hợp lệ |
| Password hiển thị trên màn hình | Dùng `IO.readln` để nhập secret | Dùng `Console.readPassword` khi terminal an toàn khả dụng |
| Source-file launcher hoạt động, build project lỗi | Maven/Gradle compiler/toolchain/release khác launcher | So `java --version`, `javac --version`, toolchains, build logs |
| `IO` biên dịch được nhưng final artifact không chạy | Container/runtime image vẫn Java 23/21 | Kiểm JDK thật trong deployment image, major version và CI |
| Unit test I/O phụ thuộc thứ tự test | Reuse input stream đã bị reader cache, global state | Test core logic riêng; end-to-end dùng process isolation |
| Muốn `IO.printf` | API `java.lang.IO` không cung cấp | Dùng `String.formatted(...)` hoặc `System.out.printf(...)` |
| Nhầm source compact với API class public | Compact file có implicitly declared class không tham chiếu bằng tên source | Tạo explicit class có package/API rõ khi dự án cần |

**Quy trình debug thực tế:** xác minh JDK compiler và runtime → xác minh API `java.lang.IO` từ JDK 25 → xác minh cờ `--release`/build tools → kiểm input EOF/encoding → kiểm stdout/stderr/pipe → chạy lại tests. **Không** sao chép ví dụ preview Java 23/24 từ diễn đàn rồi tự cho rằng Java 25 chỉ cần bỏ `--enable-preview`.

## 14. Bài tập tự đánh giá có đáp án

### Bài 1 — Phân biệt `print` và `println`

Dự đoán output:

```java
void main() {
    IO.print("A");
    IO.print("B");
    IO.println("C");
    IO.println();
    IO.println("D");
}
```

**Đáp án:**

```text
ABC

D
```

Hai `print` không xuống dòng; `println("C")` kết thúc dòng; `println()` tạo dòng trống.

### Bài 2 — Gọi tắt `println`

Tại sao source sau sai trên Java25?

```java
void main() {
    println("Hello");
}
```

**Đáp án:** Java 25 không còn tự static-import methods từ `IO` vào compact source file. Dùng `IO.println("Hello");`, hoặc `import static java.lang.IO.println;`.

### Bài 3 — `readln(prompt)` có thêm newline không?

Cho:

```java
void main() {
    String x = IO.readln("Value: ");
    IO.println("Got: " + x);
}
```

**Đáp án:** prompt được in như `IO.print` **không** có newline. Nếu keyboard echo, người dùng thấy ký tự mình gõ; nếu pipe vào thì input không được echo nên prompt có thể nằm ngay trước `Got:...` trên cùng dòng.

### Bài 4 — EOF và dòng trống

`IO.readln()` trả giá trị gì khi:

1. Người dùng chỉ nhấn Enter?
2. Standard input đã EOF trước khi có ký tự?
3. Người dùng nhập ba spaces rồi Enter?

**Đáp án:** (1) `""`; (2) `null`; (3) `"   "`. Kiểm null trước khi gọi `isBlank`/`strip`.

### Bài 5 — Nhập số

Viết chương trình hỏi số nguyên từ 1 đến 10, chấp nhận input `"  7  "` và xử lý input `"seven"` không crash.

**Đáp án gợi ý:**

```java
void main() {
    String line = IO.readln("Số 1..10: ");
    if (line == null) {
        IO.println("EOF");
        return;
    }

    try {
        int n = Integer.parseInt(line.strip());
        if (n < 1 || n > 10) {
            IO.println("Ngoài khoảng 1..10.");
        } else {
            IO.println("Đã nhận " + n);
        }
    } catch (NumberFormatException ex) {
        IO.println("Cần nhập số nguyên.");
    }
}
```

### Bài 6 — API có dùng được trên Java23 không?

Một project chạy JDK23 và đặt `--release 23` muốn biên dịch `IO.readln()` từ tutorial Java25. Chỉ thêm `--enable-preview` có đủ không?

**Đáp án:** **Không**. Java 23 preview từng có một `java.io.IO` khác, trong khi `java.lang.IO` final thuộc Java 25+. Không backport bằng flags. Nâng compiler/runtime sang JDK25+ được hỗ trợ hoặc dùng I/O phù hợp Java23 và không dựa API preview cũ.

### Bài 7 — In mảng

Dự đoán khác biệt giữa:

```java
void main() {
    int[] a = {1, 2, 3};
    IO.println(a);
    IO.println(Arrays.toString(a));
}
```

**Đáp án:** dòng đầu có thể là biểu diễn Object của mảng kiểu `[I@...`, dòng thứ hai là **`[1, 2, 3]`**. `IO.println(Object)` không cung cấp overload in mảng đẹp.

### Bài 8 — Nhập nhiều dòng có thể trộn reader không?

Một method đã gọi `IO.readln`, sau đó khởi tạo `Scanner(System.in)`. Tại sao hai lời gọi có thể nhận các dòng không như kỳ vọng?

**Đáp án:** `IO.readln` có thể buffer thêm bytes; API spec nêu việc dùng `System.in` sau lần readln đầu tiên có **unspecified behavior**. Chọn một I/O strategy hoặc chạy các scenarios ở hai process riêng.

### Bài 9 — Password

Vì sao `IO.readln("Password: ")` không thay `Console.readPassword(...)`?

**Đáp án:** `IO.readln` không cam kết tắt terminal echo/che input. Với secrets, dùng API/password flow chuyên biệt và xử lý `System.console() == null` an toàn; không fallback âm thầm sang echo-visible input.

### Bài 10 — Tách logic khỏi I/O

Đổi chương trình `Sum25.java` thành hàm tính toán có thể kiểm thử độc lập với stdin. Vì sao cách đó tốt hơn tạo một `Scanner`/`IO` mock dùng global streams trong mọi unit test?

**Đáp án:** tạo hàm như `SumLogic25.calculate(String, String)` trả kết quả hoặc ném lỗi rõ ràng; unit tests gọi hàm trực tiếp không phụ thuộc terminal/global reader cache, còn integration test chạy chương trình qua process với pipe để xác minh adapter I/O.

### Bài 11 — Kiểm thử input bằng pipe

Trên POSIX, chạy:

```bash
printf 'abc\n150\n42\nq\n' | java Number25.java
```

**Đáp án:** chương trình ghi lần lượt phản hồi sai format → ngoài range → giá trị hợp lệ 42 → thoát. Prompt có thể nối với các phản hồi vì không có keyboard echo. Test nên kiểm **logic và chính sách formatting** đã xác định, không suy stdout phải giống màn hình lúc gõ.

### Bài 12 — Chọn kỹ thuật cho project thực

Một tool nhỏ đọc tên và in lời chào nên dùng gì? Một service nhận 10 MB JSON với giới hạn request nên dùng gì?

**Đáp án:** CLI nhỏ có thể dùng `java.lang.IO` nếu chỉ cần đọc theo dòng. Service cần parser streaming/JSON có quota, kích thước, timeout và logging phù hợp; không dùng `IO.readln` thay một protocol parser.

## 15. Checklist hoàn thành bài học

- [ ] Biết `java.lang.IO` là API **chuẩn từ Java 25**, không phải `java.io.IO` preview của Java23/24.
- [ ] Biết JEP512 đã final trên Java25; không bật `--enable-preview` khi chỉ dùng compact source/IO.
- [ ] Biết `IO.print(Object)` **không xuống dòng**, `IO.println(Object)`/`IO.println()` có newline.
- [ ] Biết `IO.readln()` đọc một dòng, `IO.readln(prompt)` in prompt **không tự xuống dòng**.
- [ ] Kiểm `null` khi EOF; phân biệt null, empty, blank, value invalid.
- [ ] Biết parse số từ String và xử lý `NumberFormatException` cùng phạm vi nghiệp vụ.
- [ ] Biết `IO` ở `java.lang` nên dùng được cả trong **class truyền thống** và **compact source files**.
- [ ] Biết static methods không implicit-import: `println(...)` cần static import tường minh hoặc `IO.println(...)`.
- [ ] Biết compact source files tự on-demand import **types từ `java.base`**, không đồng nghĩa static import methods của IO.
- [ ] Biết `java Hello25.java` là source-file launcher và `javac --release 25` phát sinh class-file major 69.
- [ ] Biết Unicode input theo `stdin.encoding`, mặc định UTF-8 nếu không có charset hợp lệ.
- [ ] Không trộn `IO.readln` với `Scanner`/`System.in` khác sau khi bắt đầu đọc.
- [ ] Biết input qua pipe không được echo từ terminal, nên prompt/output có thể dính cùng dòng.
- [ ] Biết `IO.readln` không che mật khẩu; dùng `Console.readPassword` khi phù hợp.
- [ ] Biết phân biệt `IOError`, EOF và `NumberFormatException`.
- [ ] Biết `IO` không có `readInt`/`printf`/`readFile` và không là công cụ logging production.
- [ ] Biết chuyển core logic khỏi I/O để unit test, dùng process test riêng cho stdin/stdout.
- [ ] Biết khi nào dùng `BufferedReader`, `Scanner`, `Files`, binary streams hoặc logging libraries.
- [ ] Kiểm Maven/Gradle toolchain, compiler, runtime deployment đúng Java25+.
- [ ] Đã thử case bình thường, blank, EOF, invalid, overflow, pipe và Unicode (nếu có môi trường thực).
- [ ] Có lộ trình nâng JDK còn được vendor bảo trì; không giữ API preview cũ làm chuẩn mới.

## 16. Tài liệu chính thức và còn hiệu lực

1. [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — final ở Java25, chuyển `IO` sang `java.lang` và bỏ implicit static import cũ.
2. [Oracle — `java.lang.IO` API, Java 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html) — **nguồn chuẩn xác nhất** cho signatures, `System.in/out`, `stdin.encoding`, EOF, buffered read và `IOError`.
3. [Oracle — Compact Source Files and Instance Main Methods, Java25](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — `void main()`, compact sources, `java.base` imports và IO.
4. [Oracle — Java Language Changes by Release, Java25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — JEP512 final, thay đổi với Java23/24 preview.
5. [OpenJDK — JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) — mốc Java23; dùng để hiểu lịch sử, không copy API cũ.
6. [OpenJDK — JEP 495: Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495) — mốc Java24 trước final.
7. [Oracle — Implicitly Declared Classes and Instance Main Methods, Java23](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html) — cách preview từng tự static-import `java.io.IO`.
8. [Oracle — `java.io.Console`, Java25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Console.html) — `System.console()` và `readPassword`, khác I/O tiện ích.
9. [Oracle — `java.io.BufferedReader`, Java25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html) — semantics `readLine` và EOF.
10. [Oracle — `java.util.Scanner`, Java25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html) — parsing token và typed input khi muốn điều khiển input riêng.
11. [Oracle — `java.lang.System`, Java25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html) — standard input/output streams và JVM properties.
12. [Oracle — `javac` Command, Java25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release 25`/toolchain.
13. [Oracle — `java` Command, Java25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — source-file launcher và runtime options.
14. [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — API final cho module-import của types từ `java.base` (khác static IO methods).
15. [Oracle — Java Language Changes by Release, Java27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — xác nhận lịch sử chuẩn hóa và cách tránh mang preview semantics lỗi thời lên JDK mới.

**Kết luận:** Với Java 25+, hãy dùng `IO.println(...)` để in kết thúc dòng, `IO.print(...)` cho prompt không xuống dòng, và `IO.readln(...)` để đọc **một dòng String**, luôn kiểm `null` khi EOF. Giữ một chiến lược đọc `System.in` nhất quán; sử dụng `Console`/`Reader`/`Scanner`/`Files` khi yêu cầu phức tạp hơn. **Không đưa `java.io.IO` preview Java23–24 hoặc cú pháp `println(...)` nhập ngầm cũ vào mã Java hiện đại.**
