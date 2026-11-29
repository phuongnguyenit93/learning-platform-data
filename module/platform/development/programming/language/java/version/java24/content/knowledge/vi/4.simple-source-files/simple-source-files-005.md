# Nhập xuất console với `print`, `println` và `readln` của API preview

> **Lưu ý phiên bản (29/11/2026):** Đề tài này xuất phát từ **Java 24**, khi `java.io.IO` và cú pháp gọi thẳng `print(...)`, `println(...)`, `readln(...)` trong *simple source file* còn là **preview** theo JEP 495. Từ **Java 25 (JEP 512)**, tính năng đã **chính thức** với tên *compact source files*, và API I/O chuyển thành **`java.lang.IO`**. Trên JDK 25, 26 và 27, cách viết nên dùng là **`IO.print(...)`, `IO.println(...)`, `IO.readln(...)`**. Bài học giải thích mốc Java 24 để biết cách đọc/migrate mã cũ, nhưng phần thực hành chính sử dụng API ổn định hiện hành.

## 1. Mục tiêu học tập và phạm vi

Sau bài này, bạn sẽ:

1. Phân biệt `print` (không xuống dòng), `println` (có xuống dòng) và `readln` (đọc một dòng từ đầu vào).
2. Chạy chương trình tương tác dạng một tệp `.java` bằng **JDK 25 LTS trở lên**, không phải bật preview cho các API đã chính thức.
3. Xử lý **EOF**, chuỗi rỗng, dữ liệu nhập sai và sự khác biệt giữa terminal, IDE, pipeline/đầu vào chuyển hướng.
4. Giải thích vì sao ví dụ Java 24 dùng `print(...)`/`readln(...)` không còn biên dịch nguyên trạng trên JDK mới, và chuyển sang cú pháp hiện hành.

`java.lang.IO` phục vụ các ví dụ nhập/xuất văn bản ngắn, đặc biệt khi học Java hoặc viết tiện ích dòng lệnh. Với một hệ thống lớn cần logging, định dạng đầu vào phức tạp hay bảo mật thông tin nhập, lựa chọn API phải theo yêu cầu thực tế. Việc ứng dụng dùng **Stream Gatherers, Class-File API, virtual threads, AOT hoặc mật mã hậu lượng tử** không làm thay đổi quy tắc nhập/xuất console nêu ở đây.

## 2. Bối cảnh: từ `java.io.IO` preview của Java 24 đến `java.lang.IO` ổn định

| Vấn đề | **Java 24** — JEP 495 (*Fourth Preview*) | **Java 25 trở lên** — JEP 512 (*Final*) |
|---|---|---|
| Tên tính năng | *Simple Source Files and Instance Main Methods* | *Compact Source Files and Instance Main Methods* |
| Trạng thái | **Preview**, phải bật `--enable-preview` khi dùng tính năng này | **Chính thức**, không cần `--enable-preview` cho tính năng này |
| Lớp I/O | `java.io.IO` — bản thân lớp là API preview | **`java.lang.IO`** — API chuẩn từ Java 25 |
| Cách gọi trong tệp nguồn tối giản | Tự nhập tĩnh phương thức của `java.io.IO`: gọi `println("Chào")` trực tiếp | **Không còn tự nhập tĩnh** các phương thức: gọi `IO.println("Chào")` hoặc tự `import static java.lang.IO.*;` |
| Cơ chế nhập/xuất phía dưới | Dựa vào `System.console()`; gọi API sẽ ném `IOError` nếu không có system console | Dựa vào **`System.in` và `System.out`**; dùng được với luồng tiêu chuẩn khi chuyển hướng/pipe |
| Cách chạy ví dụ một tệp | Trên **JDK 24**: `java --enable-preview --source 24 Hello24.java` | Trên **JDK 25+**: `java Hello.java` |

Vì vậy, không nên học thuộc một cách máy móc cú pháp preview của năm 2025. Java 24 là **bản phát hành không LTS**; để tạo tài liệu hoặc dự án mới hiện nay, hãy kiểm tra bản JDK đang được nhà cung cấp bảo trì và ưu tiên một bản phù hợp, thường là **JDK 25 LTS** nếu các thư viện của ứng dụng tương thích.

### Hai đoạn mã dễ nhầm lẫn

**Chỉ để nhận diện mã Java 24 cũ, không dùng làm mẫu hiện hành** (`Hello24.java`, chạy trên JDK 24 có bật preview):

```java
// Java 24 (JEP 495 preview) — ví dụ mang tính lịch sử
void main() {
    String name = readln("Tên bạn: ");
    print("Xin chào, ");
    println(name);
}
```

**Cách viết được khuyến nghị từ JDK 25** (`Hello.java`, không cần preview):

```java
// Java 25+ (JEP 512 final)
void main() {
    String name = IO.readln("Tên bạn: ");
    IO.print("Xin chào, ");
    IO.println(name);
}
```

Ở hai ví dụ, `void main()` là phương thức `main` không cần khai báo `class` tường minh. Nó nằm trong **lớp được khai báo ngầm** của *simple/compact source file*. Trong Java 25+, tên `IO` được nhận diện tự động vì thuộc `java.lang`; **tên các phương thức tĩnh** của `IO` không được tự nhập, nên phải ghi tiền tố `IO.` hoặc khai báo `import static` tường minh.

> **Lưu ý:** Phiên bản Java 24 ở ví dụ trên còn có thể lỗi trong IDE, đầu vào chuyển hướng hoặc CI nếu `System.console()` trả về `null`. **Không dùng cú pháp Java 24 để kiểm tra hành vi redirect/pipeline trên JDK 25**; hai phiên bản có cơ chế I/O bên dưới khác nhau.

## 3. Ba thao tác cơ bản trong API `java.lang.IO`

Các chữ ký được tài liệu chính thức của **Java SE 25** xác nhận và vẫn có trong **Java SE 27**:

| Phương thức | Kết quả | Ví dụ |
|---|---|---|
| `IO.print(Object value)` | Ghi biểu diễn văn bản của đối tượng ra **standard output**, **không** thêm ký tự xuống dòng | `IO.print("Tên: ");` |
| `IO.println(Object value)` | Ghi biểu diễn văn bản và **kết thúc dòng** | `IO.println("Lan");` |
| `IO.println()` | Chỉ ghi ký tự kết thúc dòng (tạo dòng trống) | `IO.println();` |
| `IO.readln(String prompt)` | In `prompt` **không xuống dòng**, đọc một dòng từ **standard input**, trả về `String` | `String name = IO.readln("Tên: ");` |
| `IO.readln()` | Đọc một dòng **không in prompt**, trả về `String` | `String line = IO.readln();` |

`print` và `println` nhận một `Object` (cả `String`, số nguyên được boxing, danh sách, v.v.). Đây không phải phương thức `printf`: nếu cần định dạng số hoặc bố cục đầu ra, có thể tạo chuỗi bằng `String.format(...)` trước khi in, hoặc sử dụng API định dạng thích hợp.

`readln` **không tự chuyển dữ liệu thành số**, không đọc nhiều dòng một lần và không giữ ký tự kết thúc dòng (`\n`, `\r\n`) trong chuỗi trả về. **Khi đầu vào đã kết thúc và không đọc được ký tự nào, kết quả là `null`**, khác với `""` khi người dùng chỉ nhấn Enter. API có thể ném `IOError` khi có lỗi I/O.

### Vì sao `readln("Tên: ")` hữu ích?

Thay vì gọi hai hàm riêng:

```java
IO.print("Tên: ");
String name = IO.readln();
```

Ta có thể dùng:

```java
String name = IO.readln("Tên: ");
```

Hai cách cùng thể hiện thao tác thông thường: hiện lời nhắc trên dòng hiện tại, nhận **một dòng**. Người dùng nhìn thấy con trỏ sau dấu hai chấm thay vì chuyển sang một dòng mới để nhập.

## 4. Ví dụ chạy ngay trên JDK 25+

### 4.1. Kiểm tra JDK

Mở terminal (PowerShell trên Windows, Bash/zsh trên macOS/Linux) rồi chạy:

```bash
java -version
javac -version
```

Nếu lệnh thông báo phiên bản **25 trở lên**, bạn có thể chạy các ví dụ chính bên dưới. Với một tệp `.java`, `java TenTep.java` sẽ biên dịch mã nguồn vào bộ nhớ rồi chạy chương trình, vì vậy không cần bước `javac` riêng. Với mã đã chuyển sang JDK 25+, **không thêm `--enable-preview`** cho `IO` hoặc compact source files.

### 4.2. So sánh `print` và `println`

Tạo tệp `OutputDemo.java` (UTF-8):

```java
void main() {
    IO.print("Xin chào, ");
    IO.println("Java!");
    IO.println();
    IO.println("Số mục: " + 3);
    IO.print("Hoàn ");
    IO.println("tất.");
}
```

Chạy:

```bash
java OutputDemo.java
```

Kết quả:

```text
Xin chào, Java!

Số mục: 3
Hoàn tất.
```

Ở dòng đầu, `IO.print` giữ con trỏ ở **cùng dòng** để `IO.println` viết tiếp và kết thúc dòng. `IO.println()` không có đối số sinh một dòng trống.

### 4.3. Nhập và phản hồi thông tin từ terminal

Tạo tệp `Greeting.java`:

```java
void main() {
    String name = IO.readln("Tên của bạn: ");

    if (name == null) {
        IO.println("Không có dữ liệu đầu vào (EOF).");
        return;
    }

    name = name.strip();
    if (name.isEmpty()) {
        IO.println("Bạn chưa nhập tên.");
        return;
    }

    IO.print("Chào ");
    IO.println(name + "!");
}
```

Chạy:

```bash
java Greeting.java
```

Một phiên làm việc minh họa:

```text
Tên của bạn: Lan
Chào Lan!
```

Ba trường hợp cần kiểm thử riêng:

1. Gõ `Lan` rồi Enter → `readln` trả về `"Lan"`; chương trình chào người dùng.
2. Chỉ gõ Enter → `readln` trả về `""`; chương trình thông báo chưa nhập tên.
3. Gửi **EOF** khi chưa có ký tự → `readln` trả về `null`; chương trình kết thúc theo nhánh EOF, không gọi `.strip()` trên `null`.

Điểm quan trọng là kiểm tra `null` **trước** khi sử dụng `strip()`, `trim()`, `isBlank()` hoặc chuyển đổi kiểu. EOF thường xảy ra khi đọc hết nội dung từ file/pipe hoặc người dùng gửi tín hiệu kết thúc đầu vào.

### 4.4. Đầu vào hợp lệ và không hợp lệ

Tạo `Order.java` để nhập số lượng và tính tiền. Mẫu này có thể dùng làm khung cho các công cụ terminal đơn giản:

```java
void main() {
    final long unitPrice = 25_000;

    while (true) {
        String line = IO.readln("Số lượng sản phẩm (> 0): ");

        if (line == null) {
            IO.println("Đã kết thúc đầu vào.");
            return;
        }

        try {
            int quantity = Integer.parseInt(line.strip());
            if (quantity <= 0) {
                IO.println("Hãy nhập số nguyên dương.");
                continue;
            }

            long total = unitPrice * quantity;
            IO.println("Tổng tiền: " + total + " VND");
            return;
        } catch (NumberFormatException ex) {
            IO.println("Đầu vào không phải số nguyên hợp lệ; thử lại.");
        }
    }
}
```

Kết quả một phiên thử:

```text
Số lượng sản phẩm (> 0): abc
Đầu vào không phải số nguyên hợp lệ; thử lại.
Số lượng sản phẩm (> 0): -3
Hãy nhập số nguyên dương.
Số lượng sản phẩm (> 0): 4
Tổng tiền: 100000 VND
```

`Integer.parseInt` có thể ném `NumberFormatException` cho ký tự không hợp lệ hoặc số vượt phạm vi `int`; vòng lặp cho phép nhập lại. Phép nhân dùng `long` (`unitPrice`) giúp tránh phép nhân `int` tràn trong ví dụ; với tiền tệ thực tế cần thêm kiểm tra giới hạn, cách biểu diễn tiền và quy tắc nghiệp vụ.

## 5. Chạy với pipe hoặc chuyển hướng đầu vào

Từ JDK 25, `java.lang.IO` làm việc qua **standard input/output**, nên có thể dùng trong script và CI không có terminal tương tác. Với tệp `Greeting.java` ở trên:

**Bash (Linux/macOS):**

```bash
printf 'Lan\n' | java Greeting.java
```

**PowerShell (Windows):**

```powershell
"Lan" | java Greeting.java
```

Output sẽ bao gồm lời nhắc rồi thông điệp chào:

```text
Tên của bạn: Chào Lan!
```

Khi chuyển hướng đầu vào, `Lan` không còn được terminal **echo** như lúc người dùng gõ trực tiếp, nên phần output không hiển thị `Lan` ngay sau lời nhắc; chỉ có câu chào được chương trình in. Nếu muốn một file riêng, Bash có thể dùng `java Greeting.java < input.txt`; trên Windows PowerShell 5.1 có thể dùng `Get-Content input.txt | java Greeting.java`. Với lệnh pipeline, chương trình cần dự liệu file rỗng/EOF như ví dụ.

> **Khác biệt lịch sử cần nhớ:** `java.io.IO` của **JDK 24 preview** phụ thuộc `System.console()` và có thể ném `IOError` khi không có console. Không lấy kết quả chạy pipe trên JDK 25+ để suy ra hành vi của API preview JDK 24.

### Đầu vào UTF-8 và bộ đệm

Theo Javadoc Java 25+, `IO.readln` giải mã byte từ `System.in` theo thuộc tính `stdin.encoding`, và dùng **UTF-8** nếu thuộc tính không có hoặc không nạp được charset được nêu. Vì vậy, với bài thực hành tiếng Việt, nên lưu file và chuẩn bị dữ liệu đầu vào theo UTF-8; nếu môi trường truyền dữ liệu ở mã hóa khác, cần thiết lập và kiểm thử rõ ràng.

`IO.readln` có thể **đọc đệm vượt quá các byte của dòng vừa trả về**. Sau lần gọi `IO.readln` đầu tiên, sử dụng tiếp `System.in` theo cách đọc khác có **hành vi không xác định** theo tài liệu API. Hãy thống nhất một cách đọc standard input trong cùng chương trình, tránh pha trộn `IO.readln`, `Scanner(System.in)` và `BufferedReader(System.in)` sau khi đã bắt đầu đọc.

## 6. Dùng `IO` trong chương trình Java thông thường

`IO` từ Java 25 là lớp trong package `java.lang`, nên **không giới hạn** ở compact source file. Một ứng dụng có lớp và `main` truyền thống cũng có thể sử dụng API ổn định này:

```java
public class NormalApp {
    public static void main(String[] args) {
        IO.println("Chạy từ lớp thông thường.");
    }
}
```

Chạy `java NormalApp.java` trên JDK 25+ sẽ in dòng văn bản tương ứng. Điều cần tách bạch là:

- **Compact source file**: cách viết nguồn ngắn gọn, có thể dùng `void main()` ngoài khai báo `class` tường minh; chính thức từ Java 25.
- **`java.lang.IO`**: API hỗ trợ nhập/xuất cơ bản trên standard streams; chính thức từ Java 25 và dùng được cả trong class thường.
- **`import static java.lang.IO.*;`**: cú pháp Java hợp lệ nếu muốn gọi `print(...)`, `println(...)`, `readln(...)` không có tiền tố, nhưng **không phải import ngầm** trong compact source file Java 25+. Với tài liệu và dự án mới, `IO.` thường rõ ràng hơn.

Lớp `IO` thích hợp cho tương tác đơn giản; nó không thay thế `System.out.printf`, bộ ghi log có mức độ, API xử lý file, các thư viện parsing hay nhập mật khẩu an toàn. Với đầu vào nhạy cảm cần ẩn ký tự, hãy chọn API phù hợp như `Console.readPassword` khi môi trường có console và thiết kế bảo mật cho trường hợp console không sẵn có.

## 7. Chuyển ví dụ từ Java 24 lên Java 25–27

Khi gặp tài liệu/đoạn code về “API preview `print`, `println`, `readln` của Java 24”, hãy kiểm tra và chuyển có chủ đích:

| Trong mã Java 24 preview | Trong mã hiện hành Java 25+ | Vì sao |
|---|---|---|
| `println("Hello")` trong simple source file | `IO.println("Hello")` | Không còn implicit static import phương thức của `IO`. |
| `print("Nhập: ")` | `IO.print("Nhập: ")` | Thể hiện rõ phương thức tĩnh của `java.lang.IO`. |
| `String x = readln("Tên: ");` | `String x = IO.readln("Tên: ");` | Chuyển sang API final với cùng mục đích tương tác. |
| `import static java.io.IO.*;` | `import static java.lang.IO.*;` nếu thật sự cần | `IO` đổi từ `java.io` sang `java.lang`. |
| `java --enable-preview --source 24 Demo.java` trên JDK 24 | `java Demo.java` trên JDK 25+ | Compact source files và `java.lang.IO` không còn yêu cầu preview. |
| Giả định luôn có `System.console()` | Đọc từ `System.in`, ghi vào `System.out` và kiểm tra EOF | Cơ chế I/O thay đổi, ảnh hưởng chạy trong CI/pipe. |

**Không thể** biên dịch mã dùng `java.lang.IO` cho target Java 24 chỉ bằng cách thêm `--release 24`: API `java.lang.IO` mới có từ Java 25. Nếu sản phẩm vẫn bắt buộc hỗ trợ Java 24 vì một ràng buộc cụ thể, cần dùng mã tương thích API thực sự có trong Java 24 và kiểm soát preview; hoặc dùng những API ổn định có từ trước như `BufferedReader`/`System.out` khi phù hợp.

Một ứng dụng sản xuất đã có baseline Java 21 không nên tăng baseline lên 25 **chỉ để** dùng `IO.println` thay `System.out.println`. Cân nhắc vòng đời JDK, cập nhật bảo mật, thư viện phụ thuộc và các tính năng chính thức khác như Stream Gatherers hoặc Class-File API trước khi quyết định nâng cấp.

## 8. Sai lầm thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| `cannot find symbol: method println(...)` khi viết `println(...)` trong compact source file JDK 25 | Phương thức tĩnh không tự import nữa | Dùng `IO.println(...)` hoặc `import static java.lang.IO.*;`. |
| `package java.io` không chứa `IO` trên JDK 25+ | Mã vẫn dùng lớp preview của Java 24 | Đổi sang `java.lang.IO`, bỏ import lỗi thời. |
| JDK 24 báo lỗi tính năng preview | Chưa bật preview cho mã chỉ có ở Java 24 | Nếu thực sự phải kiểm thử trên JDK 24, chạy bằng JDK 24 cùng `--enable-preview --source 24`; tốt hơn là chuyển sang API final ở JDK còn được bảo trì. |
| `NullPointerException` sau `readln` | EOF trả về `null`, không phải chuỗi rỗng | Kiểm tra `line == null` trước khi gọi phương thức trên `line`. |
| Giá trị không chuyển thành số | `readln` luôn trả về chuỗi | Dùng `Integer.parseInt`/`Double.parseDouble` và bắt lỗi nhập; kiểm soát định dạng miền giá trị. |
| Prompt và output xuất hiện liền nhau trong pipeline | Dữ liệu pipe không được terminal echo như nhập trực tiếp | Đây là khác biệt hiển thị bình thường; cần format output theo yêu cầu script. |
| Kết quả không đúng khi vừa gọi `readln` vừa đọc `System.in` bằng API khác | Xung đột bộ đệm và cách giải mã đầu vào | Chọn một API đọc nhất quán trong toàn luồng xử lý. |
| `IOError` trên JDK 24 khi chạy trong IDE/CI | `java.io.IO` preview phụ thuộc console thực | Đối chiếu phiên bản và sử dụng `java.lang.IO` từ JDK 25+ nếu nền tảng cho phép. |

### Checklist kiểm tra một ví dụ đang bảo trì

1. **Phiên bản**: xem `java -version`, `javac -version`, đảm bảo runtime/thư viện thực sự hỗ trợ API đang gọi.
2. **Trạng thái API**: Java 24 `java.io.IO` là preview; Java 25+ `java.lang.IO` đã chính thức. Không mang nguyên cú pháp preview sang phiên bản khác.
3. **Đầu vào**: thử chuỗi bình thường, chỉ Enter, EOF, số không hợp lệ; phân biệt giá trị `null` và chuỗi trống.
4. **Môi trường chạy**: thử terminal tương tác và pipe/file/CI nếu ứng dụng cần hỗ trợ những môi trường này.
5. **Mức phù hợp**: bài học và tiện ích console ngắn có thể dùng `IO`; ứng dụng lớn cần chiến lược log, dữ liệu và bảo mật riêng.

## 9. Bài tập tự thực hành

1. Viết `Price.java` hỏi tên hàng hóa và số lượng, sau đó in tổng tiền trên hai dòng riêng. Tối thiểu phải xử lý chuỗi rỗng, EOF và số lượng không hợp lệ.
2. Dùng `IO.print` và `IO.println` để tạo đúng output `Mã: A01 | SL: 3` trên một dòng mà không dùng `printf`.
3. Viết lại chương trình Java 24 dùng `readln`, `print`, `println` thành `IO.readln`, `IO.print`, `IO.println` để chạy trên JDK 25+; giải thích tại sao phải bỏ import `java.io.IO` và thay đổi tùy chọn dòng lệnh.
4. So sánh kết quả `java Greeting.java` khi nhập tương tác và khi dùng `printf 'Lan\n' | java Greeting.java` trên Bash. Vì sao bản ghi output của pipe không chứa ký tự người dùng gõ sau lời nhắc?
5. Giải thích vì sao không nên đọc dòng tiếp theo bằng `new java.util.Scanner(System.in)` sau một lần gọi `IO.readln()`.

## 10. Nguồn tham khảo chính thức

- [Oracle — Java 24: Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): trạng thái **preview** trong JDK 24, tên *simple source file* và cơ chế nhập tĩnh phương thức `java.io.IO`.
- [Oracle — Java SE 24 `java.io.IO` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/IO.html): xác nhận lớp preview dùng `System.console()`, `IOError` khi không có console, chữ ký các phương thức.
- [Oracle — Java 25: Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): tính năng chính thức, cú pháp `IO.println(...)` và khả năng chạy một tệp nguồn trực tiếp.
- [Oracle — Java SE 25 `java.lang.IO` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): chữ ký và hành vi `print`, `println`, `readln`, EOF, giải mã ký tự và lưu ý bộ đệm `System.in`.
- [Oracle — Java SE 27 `java.lang.IO` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/IO.html): đối chiếu rằng API chuẩn còn hiện diện trên JDK 27.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): thay đổi vị trí `IO`, cách import và chuyển implementation từ console sang standard streams.
- [OpenJDK — JEP 495](https://openjdk.org/jeps/495) và [JEP 512](https://openjdk.org/jeps/512): thiết kế lịch sử preview của Java 24 và phiên bản chính thức từ Java 25.

**Điểm cần ghi nhớ:** Trong **Java 24**, `print`, `println`, `readln` của `java.io.IO` xuất hiện ở trạng thái preview và được gọi trực tiếp trong simple source files. Từ **Java 25**, cách viết chuẩn, còn áp dụng trên JDK 27, là **`IO.print(...)`, `IO.println(...)`, `IO.readln(...)`** của `java.lang.IO`. Học sự khác biệt phiên bản giúp bạn tránh lỗi khi sao chép ví dụ cũ, đồng thời viết chương trình console đơn giản có kiểm soát EOF và dữ liệu nhập.
