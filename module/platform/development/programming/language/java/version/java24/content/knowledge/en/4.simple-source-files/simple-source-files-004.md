# Tự động import `java.base` và các phương thức static của `java.io.IO` trong Java 24

## 1. Mục tiêu và phạm vi phiên bản

Bài học thuộc chương **Tệp nguồn đơn giản** (*Simple Source Files*) của học phần `JAVA_VERSION_JAVA24`. Khi khảo sát Java 24 và các khả năng mới như Stream Gatherers, Class-File API, virtual threads, AOT hay mật mã hậu lượng tử, chương trình nhỏ chạy trực tiếp từ mã nguồn là một cách phù hợp để kiểm chứng nhanh hành vi của API. Tuy vậy, **cú pháp import ngầm và lớp `IO` đã thay đổi khi Java 25 chuẩn hóa tính năng này**. Cần phân biệt mã dành riêng cho JDK 24 với cách viết được hỗ trợ trên những JDK còn được bảo trì.

Sau bài này, bạn sẽ:

1. Hiểu chính xác `java.base` được nhập ngầm như thế nào trong **simple source files của JDK 24**.
2. Dùng đúng các phương thức `print`, `println`, `readln` của **`java.io.IO` trong JDK 24**.
3. Biết khi nào import ngầm hoạt động và những gì **không** được tự động import.
4. Chạy, chẩn đoán lỗi và chuyển ví dụ Java 24 sang **compact source files của JDK 25 trở lên**.
5. Lựa chọn cách viết ổn định cho ví dụ học tập, kiểm thử và mã ứng dụng cần nâng cấp lâu dài.

> **Lưu ý hiện hành (tháng 11/2026):** Đây là bài giải thích hành vi của **Java 24**, nơi *Simple Source Files and Instance Main Methods* là **preview lần thứ tư** (JEP 495). Từ **Java 25**, tính năng đã được chuẩn hóa với tên *Compact Source Files and Instance Main Methods* (JEP 512). Quy tắc tự nhập các kiểu thuộc `java.base` tiếp tục có giá trị; riêng **tự động import các phương thức `static` của `java.io.IO` là cơ chế cũ, không còn áp dụng từ Java 25**. Bài này luôn ghi rõ phiên bản của ví dụ để tránh sử dụng nhầm cú pháp đã thay đổi.

## 2. Nền tảng: tệp nguồn đơn giản là gì?

Trong Java 24, **simple source file** cho phép khai báo phương thức và trường ở mức ngoài cùng của tệp mà không tự viết lớp bao ngoài. Trình biên dịch tạo một **lớp được khai báo ngầm** (*implicitly declared class*) để chứa các thành phần đó.

Tạo tệp `ChaoBan.java`:

```java
void main() {
    println("Xin chào từ Java 24!");
}
```

Chạy bằng **JDK 24**:

```bash
java --enable-preview --source 24 ChaoBan.java
```

Kết quả khi có console tương thích:

```text
Xin chào từ Java 24!
```

Ba điểm đáng chú ý:

- Không có khai báo `class ChaoBan`: đây là tệp nguồn đơn giản, nên có các import ngầm dành riêng cho loại tệp này.
- `void main()` được dùng làm điểm vào chương trình mà không cần `public static`: trong JDK 24, phần cú pháp này thuộc **preview**.
- `println(...)` gọi phương thức `static` của **`java.io.IO`** được import ngầm, **không phải** `System.out.println(...)`.

Lệnh `java ... ChaoBan.java` là cách chạy **mã nguồn trực tiếp** (*source-file mode*). Chức năng chạy tệp `.java` trực tiếp đã là khả năng ổn định từ Java 11; phần cần `--enable-preview` ở đây là **cú pháp simple source file của Java 24**, không phải bản thân source-file mode.

## 3. Tự động import các kiểu công khai từ `java.base`

### 3.1. Quy tắc chính xác

Trong mỗi simple source file của JDK 24, trình biên dịch hành xử **như thể** đã có khai báo:

```java
import module java.base;
```

Điều này làm cho **các lớp và interface top-level có quyền truy cập `public`** thuộc **những package được module `java.base` export** có thể được gọi trực tiếp bằng tên ngắn. Đây là **module import on-demand**, không phải chỉ import một package duy nhất.

Các ví dụ thường dùng:

| Kiểu có thể dùng không cần import tường minh | Package thuộc `java.base` | Mục đích |
| --- | --- | --- |
| `String`, `Math`, `System` | `java.lang` | Kiểu và tiện ích cơ bản |
| `List`, `Map`, `ArrayList`, `TreeMap` | `java.util` | Collections |
| `Stream`, `Collectors`, `Gatherers` | `java.util.stream` | Xử lý luồng dữ liệu; `Gatherers` chính thức ở Java 24 |
| `Function`, `Predicate` | `java.util.function` | Functional interfaces |
| `Path`, `Files` | `java.nio.file` | Đường dẫn và tệp |
| `IOException`, `BufferedReader` | `java.io` | I/O |
| `LocalDate`, `Duration` | `java.time` | Ngày giờ |
| `HttpClient` | *Không thuộc* `java.base` (`java.net.http`) | **Không** được import ngầm bằng quy tắc này |

**Ví dụ: tệp đơn giản dùng nhiều package mà không khai báo `import`.** Tạo `ThongKeTen.java`:

```java
void main() {
    List<String> ten = List.of("An", "Bình", "Chi", "An");

    Map<String, Long> soLan =
        ten.stream().collect(
            Collectors.groupingBy(
                Function.identity(),
                TreeMap::new,
                Collectors.counting()
            )
        );

    println(soLan);
}
```

Chạy bằng **JDK 24**:

```bash
java --enable-preview --source 24 ThongKeTen.java
```

Kết quả:

```text
{An=2, Bình=1, Chi=1}
```

Trong ví dụ này, `List`, `Map`, `Collectors`, `Function` và `TreeMap` được nhìn thấy nhờ `java.base`; `println` được nhìn thấy nhờ một **quy tắc import ngầm riêng cho `java.io.IO`** được giải thích ở mục 4.

### 3.2. Import ngầm **không** có nghĩa là import toàn bộ JDK

Hãy phân biệt các trường hợp:

- **Có:** những kiểu `public` top-level thuộc package được `java.base` export; ví dụ `List`, `Path`, `IOException`.
- **Không:** các kiểu từ module khác, ví dụ `HttpClient` của `java.net.http`, `JFrame` của `java.desktop` hoặc thư viện bên thứ ba. Chúng vẫn cần import/khai báo module phụ thuộc phù hợp.
- **Không:** các thành phần nằm trong package nội bộ không được module export; quy tắc này **không** phá vỡ module encapsulation.
- **Không mặc định:** các phương thức hoặc trường `static` của mọi lớp trong `java.base`. Ví dụ `Math.max(2, 5)` vẫn phải ghi `Math.` hoặc dùng `import static java.lang.Math.max;`.
- **Không tự động áp dụng:** cho tệp nguồn thông thường có lớp top-level tường minh. Trong kiểu tệp đó, Java tiếp tục có import ngầm cơ bản `java.lang.*`, không tự coi toàn bộ `java.base` là import sẵn.

Ví dụ với `HttpClient` trong một simple source file (JDK 24):

```java
import java.net.http.HttpClient;

void main() {
    HttpClient client = HttpClient.newHttpClient();
    println(client.version());
    client.close();
}
```

Chỉ có `import java.net.http.HttpClient;` là phần import tường minh cần thêm. Module `java.net.http` **không thuộc** `java.base`. Cần dùng bản JDK tương thích với các API gọi trong ví dụ; trên JDK 24, `HttpClient.close()` đã có sẵn.

### 3.3. Phân biệt import ngầm với khai báo `import module` chủ động

Ở Java 24, `import module java.base;` là cú pháp của **Module Import Declarations (Second Preview, JEP 494)**. Trong **simple source file**, trình biên dịch áp dụng hiệu ứng này ngầm; bạn không cần viết khai báo đó.

Nếu muốn nhận hiệu ứng tương tự trong một **lớp được khai báo tường minh**, bạn phải thêm import phù hợp. Ví dụ dành cho **JDK 24 có bật preview**:

```java
import module java.base;

public class ThuModuleImport {
    public static void main(String[] args) {
        List<String> ten = List.of("An", "Bình");
        System.out.println(ten);
    }
}
```

```bash
java --enable-preview --source 24 ThuModuleImport.java
```

Trong **Java 25 trở lên**, `import module java.base;` đã là cú pháp chuẩn (JEP 511), không cần bật preview. Ngược lại, nếu dùng lớp thông thường và **không** có `import module java.base;` hay `import java.util.List;`, tên `List` sẽ không được tự động tìm thấy.

> **Điểm mấu chốt:** import là quy tắc **phân giải tên trong lúc biên dịch**. Nó không tải thư viện Maven, không biến mọi module Java thành phụ thuộc và cũng không bảo đảm các API không được export trở nên truy cập được.

## 4. Tự động import `static` từ `java.io.IO` của **JDK 24**

### 4.1. Cơ chế và phạm vi

Ngoài import `java.base`, mỗi simple source file của JDK 24 còn có hiệu ứng **tương đương**:

```java
import static java.io.IO.*;
```

Vì vậy, các phương thức tiện ích của lớp `java.io.IO` có thể được gọi trực tiếp mà không viết `IO.` hay `System.out.`.

| Phương thức ở **Java 24** | Chức năng | Ví dụ |
| --- | --- | --- |
| `println(Object)` | In giá trị, xuống dòng và flush console | `println("Chào");` |
| `println()` | Xuống dòng và flush console | `println();` |
| `print(Object)` | In giá trị, **không** xuống dòng và flush console | `print("Tên: ");` |
| `readln(String)` | In thông báo nhắc rồi đọc một dòng | `readln("Nhập tên: ");` |
| `readln()` | Đọc một dòng không in lời nhắc | `readln();` |

Hai phiên bản `println()` và `readln()` **không có tham số** được bổ sung trong Java 24. Đối với đầu vào, `readln` trả về `String` không chứa ký tự kết thúc dòng, hoặc `null` khi đã hết dữ liệu.

**Khác biệt rất quan trọng của JDK 24:** `java.io.IO` là **preview API**, các phương thức dựa trên **`System.console()`**, và có thể ném `IOError` nếu không có console (ví dụ một số terminal nhúng IDE, môi trường CI hoặc khi chuyển hướng input/output). `println(...)` của `java.io.IO` vì vậy **không luôn thay thế an toàn** cho `System.out.println(...)` trong mã dùng cho automation.

### 4.2. Ví dụ console có đầu vào

Tạo `HoiTen24.java` (chỉ dành cho **JDK 24 + preview**):

```java
void main() {
    if (System.console() == null) {
        System.err.println("Chương trình này cần console tương tác.");
        return;
    }

    String ten = readln("Bạn tên gì? ");
    if (ten == null || ten.isBlank()) {
        println("Chưa có tên hợp lệ.");
        return;
    }

    print("Xin chào, ");
    println(ten.strip() + "!");
}
```

Chạy trong một terminal tương thích:

```bash
java --enable-preview --source 24 HoiTen24.java
```

Phiên làm việc mẫu:

```text
Bạn tên gì? An
Xin chào, An!
```

Chương trình kiểm tra `System.console()` để tránh lỗi do môi trường không có console và kiểm tra `null` khi đọc đến cuối dữ liệu. Đây là yêu cầu thực tế khi đánh giá code dùng `java.io.IO` của Java 24.

### 4.3. Tại sao import này chỉ dành cho tệp nguồn đơn giản?

Xét đoạn mã với **lớp tường minh**:

```java
public class KhongPhaiSimpleSource {
    public static void main(String[] args) {
        println("Xin chào");
    }
}
```

Trên JDK 24, đoạn mã trên **không biên dịch** do `println` không được tự động import trong ordinary source file. Có thể sửa bằng:

```java
import static java.io.IO.println;

public class CoImportTuongMinh {
    public static void main(String[] args) {
        println("Xin chào");
    }
}
```

Lớp `java.io.IO` vẫn là **preview API** trong Java 24, nên phải bật preview khi biên dịch/chạy, và các ràng buộc của console vẫn còn. Nếu không cần thử đặc điểm riêng của Java 24, chọn phương thức ổn định:

```java
public class OnDinh {
    public static void main(String[] args) {
        System.out.println("Xin chào");
    }
}
```

Cách sau tương thích với nhiều phiên bản Java, không phụ thuộc import tự động của simple source file hay API preview.

## 5. Điều đã thay đổi từ Java 25 và cách nâng cấp

Từ **Java 25**, JEP 512 chính thức hóa dạng tệp nguồn rút gọn với tên **compact source files**. Lớp `IO` được chuyển từ `java.io.IO` sang **`java.lang.IO`**, được chuẩn hóa và dùng `System.in`/`System.out` thay vì `System.console()`. Quy tắc **tự import các phương thức `static` của `IO` đã bị bỏ**. Các thay đổi này tiếp tục áp dụng ở JDK 26.

| Nội dung | JDK 24 — JEP 495 (preview) | JDK 25+ — JEP 512 (chuẩn) |
| --- | --- | --- |
| Tên tính năng | Simple source files | Compact source files |
| `void main()` không khai báo lớp | Có, cần bật preview | Có, không cần cờ preview |
| Import ngầm kiểu `public` từ các package được `java.base` export | Có | **Tiếp tục có** |
| Import ngầm `static` cho `println`, `print`, `readln` | **Có** | **Không còn** |
| Vị trí lớp `IO` | `java.io.IO` (preview) | `java.lang.IO` (chuẩn) |
| In nhanh trong tệp rút gọn | `println("Chào");` | `IO.println("Chào");` |
| Nguồn I/O của lớp `IO` | `System.console()` | `System.in` và `System.out` |
| Chạy ví dụ | `java --enable-preview --source 24 Ten.java` | `java Ten.java` |

### 5.1. Chuyển mã JDK 24 sang JDK 25+

**Mã Java 24** (đặt trong `Chao24.java`):

```java
void main() {
    List<String> ten = List.of("An", "Bình");
    println(ten);
}
```

```bash
java --enable-preview --source 24 Chao24.java
```

**Mã Java 25+ tương đương** (đặt trong `Chao25.java`):

```java
void main() {
    List<String> ten = List.of("An", "Bình");
    IO.println(ten);
}
```

```bash
java Chao25.java
```

`List` vẫn có thể viết trực tiếp nhờ import ngầm `java.base`. Chỉ cách gọi hàm in thay đổi. Nếu giữ nguyên `println(ten)` khi chạy tệp đó trên Java 25+, compiler báo lỗi kiểu **`cannot find symbol: method println(...)`** nếu không có import hay định nghĩa phương thức mang tên đó.

Nếu có nhu cầu dùng tên ngắn, import tường minh từ **đúng vị trí mới**:

```java
import static java.lang.IO.*;

void main() {
    println("Chạy trên Java 25 trở lên");
}
```

Tuy nhiên, viết `IO.println(...)` giúp người đọc nhận ra nguồn gốc phương thức và thuận tiện khi nâng cấp.

### 5.2. Cách viết ít phụ thuộc phiên bản nhất

Khi muốn cùng một ví dụ về collections hoặc API Java chạy trên **cả JDK 24 và JDK 25+** bằng cú pháp tệp rút gọn, hãy dùng `System.out.println`:

```java
void main() {
    List<String> danhSach = List.of("Java", "JDK", "JShell");
    System.out.println(danhSach);
}
```

Lệnh chạy:

```bash
# JDK 24: cần preview vì cú pháp tệp nguồn đơn giản
java --enable-preview --source 24 ViDu.java

# JDK 25 trở lên: dạng tệp compact đã chính thức
java ViDu.java
```

Nếu còn cần hỗ trợ cả các JDK **trước khi simple/compact source files được chuẩn hóa**, hãy dùng **lớp tường minh** và import thông thường:

```java
import java.util.List;

public class ViDuOnDinh {
    public static void main(String[] args) {
        List<String> danhSach = List.of("Java", "JDK", "JShell");
        System.out.println(danhSach);
    }
}
```

Đây là lựa chọn dễ đưa vào build, test, CI và dự án lớn. Việc dùng bản JDK được hỗ trợ vẫn phụ thuộc các API khác mà chương trình sử dụng.

### 5.3. Khác biệt về nhập dữ liệu cần kiểm tra lại

Từ Java 25, `java.lang.IO.readln(...)` đọc từ **`System.in`** và `IO.print/println` ghi ra **`System.out`**. Vì vậy kiểu ứng dụng đọc từ **standard input được chuyển hướng** phù hợp hơn với `java.lang.IO` mới.

Ví dụ Java 25+:

```java
void main() {
    String ten = IO.readln("Nhập tên: ");
    IO.println(
        ten == null || ten.isBlank()
            ? "Chưa nhập tên"
            : "Xin chào, " + ten.strip()
    );
}
```

Chạy bằng `java HoiTen25.java` trên JDK 25+. `readln` vẫn có thể trả `null` khi gặp cuối luồng dữ liệu. Theo tài liệu API `java.lang.IO`, sau khi gọi `readln` lần đầu, **không nên trộn cách đọc đó với các kỹ thuật khác trực tiếp trên `System.in`** vì bộ đệm đầu vào có thể làm hành vi không được đặc tả. Với ứng dụng cần kiểm soát charset, binary I/O, test input tinh vi hoặc xử lý dữ liệu lớn, sử dụng `BufferedReader`/`Scanner` hoặc API I/O chuyên dụng phù hợp.

## 6. Các quy tắc import qua ví dụ đối chiếu

Đặt các tệp ví dụ trong **những tệp riêng biệt** để kiểm tra đúng trường hợp.

| Trường hợp | Kiểu tệp và JDK | `List.of(...)` không import | `println("X")` không qualifier | `IO.println("X")` |
| --- | --- | --- | --- | --- |
| A | JDK 24, simple source file, bật preview | ✅ Có | ✅ Có (`java.io.IO`) | ✅ Có (`java.io.IO` từ import kiểu ngầm) |
| B | JDK 24, lớp tường minh, không import | ❌ Không | ❌ Không | ❌ Không (thiếu import `java.io.IO`) |
| C | JDK 25+, compact source file | ✅ Có | ❌ Không | ✅ Có (`java.lang.IO`) |
| D | JDK 25+, lớp tường minh, không import | ❌ Không | ❌ Không | ✅ Có (`java.lang.IO` thuộc `java.lang`) |

`✅` trong bảng là **khả năng phân giải tên**; ứng dụng sử dụng `java.io.IO` trên JDK 24 vẫn chịu điều kiện preview và console như đã nêu.

### 6.1. Không nhầm `import module` với `import static`

Ví dụ (JDK 25+):

```java
import module java.base;      // Các kiểu được export bởi java.base
import static java.lang.Math.max; // Một phương thức static cụ thể

public class PhanBietImport {
    public static void main(String[] args) {
        List<Integer> so = List.of(3, 7, 5);
        IO.println(max(so.get(0), so.get(1)));
    }
}
```

Ở đây:

- `List` và `IO` nhìn thấy nhờ `import module java.base;` (riêng `IO` còn nằm trong `java.lang`).
- `max(...)` nhìn thấy nhờ `import static java.lang.Math.max;`.
- `println(...)` đứng riêng vẫn **không** được import: phải viết `IO.println(...)` hoặc thêm `import static java.lang.IO.println;`.

Trong JDK 24, quy tắc import tự động của tệp đơn giản đã thực hiện **cả hai hiệu ứng**, nhưng điều đó **không** làm hai loại import đồng nghĩa.

### 6.2. Tên kiểu trùng nhau và độ rõ ràng của mã nguồn

Việc nhập nhiều package cùng lúc có thể gây **mơ hồ tên kiểu** khi các package export trùng tên. Khi gặp lỗi `reference to ... is ambiguous`, hãy chỉ rõ tên đầy đủ (ví dụ `java.util.List`) hoặc dùng import một kiểu cụ thể phù hợp.

Trong tài liệu, ví dụ học tập và thử nhanh, auto import giúp giảm phần nghi thức. Khi viết API, mã production hoặc dự án phức tạp, import rõ ràng giúp đọc code, quản lý phụ thuộc và kiểm soát khả năng tương thích tốt hơn.

## 7. Lỗi thường gặp và cách sửa

### Lỗi `preview features are disabled` trên JDK 24

**Nguyên nhân:** chạy/biên dịch simple source file hoặc dùng cú pháp preview nhưng không có các cờ cần thiết.

**Sửa:**

```bash
java --enable-preview --source 24 TenTep.java
```

Nếu muốn biên dịch tường minh bằng JDK 24:

```bash
javac --enable-preview --release 24 TenTep.java
```

`--source 24` trong source-file mode và `--release 24` trong lệnh `javac` là hai cách chỉ rõ phiên bản cho từng công cụ. Hãy kiểm tra `java --version` và `javac --version` để chắc chắn đang chạy đúng JDK 24.

### Lỗi `cannot find symbol: method println(...)` trên JDK 25+

**Nguyên nhân:** vẫn sử dụng import ngầm `java.io.IO.*` theo cơ chế preview của Java 24. Cơ chế này đã bị loại bỏ khi Java 25 chuẩn hóa tính năng.

**Sửa:** dùng `IO.println(...)`, hoặc `import static java.lang.IO.println;`. Nếu không cần API `IO` thì dùng `System.out.println(...)`.

### Lỗi `package java.io does not contain IO` trên JDK 25+

**Nguyên nhân:** dùng `import static java.io.IO.*;` cũ. **Lớp mới là `java.lang.IO`.**

**Sửa:** cập nhật thành `import static java.lang.IO.*;` hoặc gọi trực tiếp `IO.println(...)`.

### Không nhận ra `List` hoặc `Stream` trong một lớp bình thường

**Nguyên nhân:** import ngầm `java.base` theo kiểu module chỉ tự áp dụng cho tệp rút gọn; lớp tường minh thường không có hiệu ứng này.

**Sửa:** thêm `import java.util.List;`, `import java.util.stream.Stream;` hoặc, trên JDK 25+, chủ động dùng `import module java.base;` nếu thực sự thích hợp.

### `java.io.IO` ném `IOError` trên JDK 24 khi chạy trong IDE/CI

**Nguyên nhân:** `System.console()` có thể trả `null`. Đó là hành vi được mô tả của API preview Java 24, không phải lỗi do thiếu import.

**Sửa:** kiểm tra `System.console()` trước khi gọi; dùng `System.out` hoặc API I/O ổn định phù hợp nếu mục tiêu là chạy trong automation. Nếu nâng cấp JDK 25+, lưu ý `java.lang.IO` sử dụng standard streams nên hành vi đã khác.

### Tự động import `java.base` nhưng vẫn báo thiếu `HttpClient`

**Nguyên nhân:** `HttpClient` nằm trong module `java.net.http`, ngoài `java.base`.

**Sửa:** `import java.net.http.HttpClient;` hoặc sử dụng cơ chế import module tương ứng khi được hỗ trợ và phù hợp với dự án.

## 8. Bài tập thực hành

1. **JDK 24 — quan sát import ngầm:** tạo simple source file không có dòng `import` với `List.of(2, 4, 6)`, `Stream.of(1, 2, 3)` và `println(...)`. Chạy với `--enable-preview --source 24`. Hãy chỉ ra phần nào dựa vào `java.base`, phần nào dựa vào `java.io.IO`.
2. **JDK 24 — kiểm tra console:** tạo tệp có `void main()`, kiểm tra `System.console() == null` trước khi dùng `readln("Tên: ")`. Thử trong terminal tương tác và trong môi trường IDE để quan sát khác biệt.
3. **JDK 25+ — nâng cấp:** lấy tệp của bài 1, đổi `println` thành `IO.println` và bỏ các cờ preview. Giữ nguyên tên `List`, `Stream` để xác nhận import `java.base` vẫn có.
4. **Lớp tường minh:** viết `public class ThuImport` có `public static void main(String[] args)` và `List.of("A", "B")`. Thử không import, thêm `import java.util.List;` và cuối cùng thử `import module java.base;` trên JDK 25+.
5. **Mức độ tương thích:** viết lại ví dụ của bài 3 bằng `System.out.println`; chỉ ra đoạn nào còn phụ thuộc bản Java 24 preview và đề xuất bản với lớp tường minh nếu cần build trên nhiều JDK.

**Gợi ý tự kiểm tra:** (1) `List` và `Stream` lấy từ module import ngầm; `println` lấy từ import `static` đặc biệt của `java.io.IO`. (2) `System.console()` có thể là `null` khi không có console tương thích. (3) Java 25+ dùng `IO.println`, không dùng `java.io.IO`. (4) Lớp tường minh cần import kiểu hoặc import module được hỗ trợ. (5) `System.out.println` không lệ thuộc lớp `IO`; cú pháp `void main()` ngoài lớp vẫn là preview riêng ở Java 24.

## 9. Tài liệu chính thức để đối chiếu

Nguồn theo phiên bản rất quan trọng vì **cùng tên phương thức `println` nhưng cách import và thực thi đã khác nhau**:

1. [Oracle JDK 24 — Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): cơ chế import ngầm `java.base` và `java.io.IO`, ví dụ chạy source file.
2. [Java Language Specification, JDK 24 — Fourth Preview (JEP 495)](https://docs.oracle.com/en/java/javase/24/docs/specs/simple-source-files-instance-main-methods-jls.html): mô tả chính xác quy tắc tương đương `import module java.base;` và `import static java.io.IO.*;`.
3. [Oracle API, JDK 24 — `java.io.IO`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/IO.html): chữ ký năm phương thức, hành vi `System.console()` và `IOError`.
4. [Oracle JDK 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): hình thức chuẩn hóa của tệp rút gọn và import `java.base`.
5. [Oracle JDK 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): thông báo chuyển `IO` sang `java.lang`, bỏ import `static` ngầm, chuẩn hóa JEP 512 và JEP 511.
6. [Oracle API, JDK 25 — `java.lang.IO`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): các API đầu vào/đầu ra chuẩn và lưu ý về trộn các cách đọc `System.in`.
7. [OpenJDK — JEP 495](https://openjdk.org/jeps/495), [JEP 512](https://openjdk.org/jeps/512), [JEP 494](https://openjdk.org/jeps/494), [JEP 511](https://openjdk.org/jeps/511): lịch sử preview và thay đổi khi chính thức hóa các tính năng.
