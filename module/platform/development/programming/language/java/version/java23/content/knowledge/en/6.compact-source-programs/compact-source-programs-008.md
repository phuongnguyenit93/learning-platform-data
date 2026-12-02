# Nhập tự động các kiểu công khai được export bởi `java.base`

Trong Java thông thường, trình biên dịch tự động nhập các kiểu công khai trong `java.lang`, nhưng lập trình viên phải khai báo `import` cho những package khác. Các chương trình nhỏ vì thế vẫn cần nhiều dòng khai báo trước khi thể hiện được logic chính.

Compact source file giải quyết phần việc lặp lại này. Một compact source file có thể khai báo trường và phương thức trực tiếp ở cấp cao nhất, không cần viết lớp bao quanh. Trình biên dịch tạo một lớp cấp cao nhất ngầm định cho các thành viên đó. Lớp ngầm định này tự động nhập theo nhu cầu tất cả kiểu lớp và interface cấp cao nhất có phạm vi `public` trong mọi package được module `java.base` export.

Quy tắc này đặc biệt hữu ích cho chương trình một tệp, ví dụ minh họa API, bài thực hành và công cụ dòng lệnh nhỏ. Người viết có thể tập trung vào xử lý dữ liệu mà không phải liệt kê hàng loạt package nền tảng.

## 1. Phạm vi của cơ chế nhập tự động

`java.base` là module nền tảng mà mọi module Java đều phụ thuộc trực tiếp hoặc ngầm định. Module này export các package cốt lõi như `java.lang`, `java.io`, `java.math`, `java.net`, `java.nio.file`, `java.time`, `java.util`, `java.util.function` và `java.util.stream`.

Trong compact source file, các kiểu công khai cấp cao nhất thuộc những package được export đó có thể được tham chiếu bằng tên đơn giản. Ví dụ:

| Package được export bởi `java.base` | Một số kiểu có thể dùng trực tiếp |
| --- | --- |
| `java.lang` | `String`, `System`, `Math`, `Integer` |
| `java.util` | `List`, `Map`, `Set`, `Optional` |
| `java.util.stream` | `Stream`, `Collectors` |
| `java.time` | `LocalDate`, `Instant`, `Duration` |
| `java.nio.file` | `Path`, `Files` |
| `java.math` | `BigDecimal`, `BigInteger` |
| `java.io` | `File`, `IOException`, `BufferedReader` |

Về mặt ngôn ngữ, đây là một dạng nhập theo nhu cầu (*on-demand import*). Có thể hình dung trình biên dịch xử lý compact source file như thể có khai báo sau ở đầu tệp:

```java
import module java.base;
```

Khai báo tương đương này giúp giải thích phạm vi của tính năng; người viết compact source file không cần thêm nó vì việc nhập đã được thực hiện ngầm định.

## 2. Ví dụ sử dụng không cần khai báo `import`

Đoạn mã sau dùng các kiểu thuộc nhiều package khác nhau trong `java.base`:

```java
void main() {
    List<String> products = List.of("keyboard", "mouse", "monitor");

    Map<Integer, List<String>> grouped = products.stream()
            .collect(Collectors.groupingBy(String::length));

    Path report = Path.of("products.txt");
    LocalDate generatedOn = LocalDate.now();
    BigDecimal unitPrice = new BigDecimal("125.50");

    System.out.println("Ngày tạo: " + generatedOn);
    System.out.println("Tệp báo cáo: " + report);
    System.out.println("Đơn giá: " + unitPrice);

    grouped.forEach((length, items) ->
            System.out.println(length + " ký tự: " + items));
}
```

Tệp không khai báo `import`, nhưng vẫn sử dụng được:

- `List` và `Map` từ `java.util`;
- `Collectors` từ `java.util.stream`;
- `Path` từ `java.nio.file`;
- `LocalDate` từ `java.time`;
- `BigDecimal` từ `java.math`;
- `String` và `System` từ `java.lang`.

Các kiểu này đều là kiểu công khai cấp cao nhất trong package được `java.base` export. Việc nhập tự động chỉ giúp rút gọn tên kiểu trong mã nguồn; cách gọi phương thức, kiểm tra kiểu, xử lý ngoại lệ và các quy tắc Java còn lại vẫn giữ nguyên.

## 3. Giới hạn cần hiểu đúng

Tính năng này không có nghĩa là mọi API trong JDK đều được nhập tự động. Phạm vi phụ thuộc vào những package mà `java.base` export.

- **Chỉ áp dụng cho compact source file.** Một lớp được khai báo theo cách thông thường không tự động nhận các kiểu từ `java.util`, `java.time` hay package khác ngoài `java.lang`.
- **Chỉ nhập kiểu công khai cấp cao nhất.** Kiểu không công khai và package không được export không trở nên truy cập được nhờ cơ chế này.
- **Không bao gồm module khác.** Các API như `java.sql` hoặc `java.awt` thuộc module khác, vì vậy vẫn cần khai báo import phù hợp. Thư viện bên thứ ba cũng cần được import và cấu hình dependency như bình thường.
- **Không phải static import.** Cơ chế nhập kiểu không tự đưa các phương thức hoặc trường static vào phạm vi tên đơn giản. Muốn gọi thành viên static mà không ghi tên lớp, cần một khai báo `import static` phù hợp.
- **Tên kiểu trùng nhau vẫn cần được phân giải.** Nếu nhiều kiểu có cùng tên đơn giản xuất hiện trong phạm vi import, hãy dùng tên đầy đủ hoặc khai báo import tường minh để làm rõ kiểu cần tham chiếu.

Điểm phân biệt quan trọng là `java.base` export package nào, chứ không phải package đó có tên bắt đầu bằng `java.` hay không. Không nên hiểu tính năng này là một wildcard đệ quy cho toàn bộ thư viện chuẩn.

## 4. Phân biệt compact source file, lớp thông thường và module import

Có hai cơ chế liên quan nhưng có phạm vi sử dụng khác nhau:

| Cách viết | Các kiểu được nhập tự động | Cách dùng thêm API của `java.base` |
| --- | --- | --- |
| Compact source file | Các kiểu công khai cấp cao nhất trong mọi package được `java.base` export, ngoài quy tắc nhập `java.lang` chung | Không cần khai báo thêm |
| Lớp thông thường | Các kiểu công khai trong `java.lang` | Khai báo `import` theo package hoặc dùng `import module java.base;` trên JDK hỗ trợ chính thức |

Từ Java 25, `import module java.base;` là cú pháp chính thức theo JEP 511. Cú pháp này có thể dùng trong một compilation unit thông thường để nhập theo nhu cầu các kiểu công khai cấp cao nhất từ những package được module chỉ định export:

```java
import module java.base;

class ProductReport {
    public static void main(String[] args) {
        List<String> products = List.of("keyboard", "mouse");
        Path output = Path.of("products.txt");

        System.out.println(products);
        System.out.println(output);
    }
}
```

Trong ví dụ này, lớp vẫn được khai báo tường minh. Dòng `import module java.base;` là khai báo do lập trình viên viết, khác với việc compact source file tự động có cùng phạm vi nhập. Module import cũng không tự động nhập các thành viên static.

## 5. Lịch sử phiên bản và trạng thái hiện tại

Quy tắc nhập tự động các kiểu từ `java.base` được bổ sung trong quá trình phát triển của tính năng lớp được khai báo ngầm định và phương thức `main` dạng instance:

| Phiên bản | JEP | Trạng thái liên quan |
| --- | --- | --- |
| Java 23 | JEP 477 | Lần preview thứ ba của implicitly declared classes và instance main methods; bổ sung nhập tự động các kiểu công khai từ package được `java.base` export |
| Java 24 | JEP 495 | Preview lần thứ tư của tính năng nguồn đơn giản và instance main methods |
| Java 25 | JEP 512 | Compact source files và instance main methods trở thành tính năng chính thức |

Vì vậy, khi dùng Java 23, đây vẫn là tính năng preview. Có thể biên dịch và chạy thử bằng JDK 23 với cờ bật preview:

```shell
javac --enable-preview --release 23 Main.java
java --enable-preview Main
```

Từ Java 25, compact source files và quy tắc nhập tự động `java.base` đã ổn định; không cần bật preview:

```shell
javac Main.java
java Main
```

Module Import Declarations là một JEP riêng. Tính năng này xuất hiện dưới dạng preview trong Java 23 theo JEP 476, được preview lại trong Java 24 và trở thành chính thức trong Java 25 theo JEP 511. Không nên nhầm mốc ổn định của module import với mốc ổn định của compact source files: hai tính năng liên quan nhưng có vòng đời JEP riêng.

### Lưu ý về API nhập xuất console trong preview Java 23

Ở preview Java 23, implicitly declared class còn tự động nhập các phương thức static của `java.io.IO`, cho phép gọi trực tiếp `println(...)`, `print(...)` hoặc `readln(...)`. Chi tiết này đã thay đổi trước khi tính năng được hoàn thiện ở Java 25: lớp `IO` chuyển sang package `java.lang`, và các phương thức static của lớp này không còn được nhập tự động. Với JDK hiện hành, hãy gọi `IO.println(...)` hoặc `System.out.println(...)`; nếu muốn gọi phương thức không kèm tên lớp thì phải khai báo static import rõ ràng.

Lưu ý này quan trọng khi đọc ví dụ Java 23 cũ: một lời gọi `println(...)` không có tên lớp có thể phụ thuộc vào hành vi preview đã thay đổi. Quy tắc nhập tự động các kiểu từ package được `java.base` export vẫn được giữ lại trong phiên bản chính thức.

## 6. Khi nào nên sử dụng

Compact source file phù hợp với chương trình nhỏ, ví dụ hướng dẫn, thử nghiệm API hoặc tiện ích một tệp. Việc tự động nhập `java.base` giúp các ví dụ có `List`, `Map`, `Path`, `LocalDate` hay `Stream` ngắn gọn hơn và giảm phần khai báo không liên quan đến mục tiêu bài học.

Khi chương trình phát triển thành nhiều lớp, package hoặc module, lớp được khai báo tường minh cùng import tường minh thường giúp người đọc nhận ra dependency ngay tại đầu tệp. Nếu muốn rút gọn import trong lớp thông thường, có thể cân nhắc `import module java.base;` trên JDK 25 trở lên. Với API thuộc module khác, cần import module hoặc package tương ứng và bảo đảm module đó được cấu hình trong môi trường biên dịch, chạy.

Trước khi dựa vào cơ chế nhập tự động, hãy kiểm tra ba điểm: tệp có thực sự là compact source file hay không; kiểu cần dùng có thuộc package được `java.base` export hay không; và JDK đang dùng có hỗ trợ tính năng ở trạng thái chính thức hay vẫn yêu cầu preview.

## Tài liệu tham khảo

- [JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) — mô tả trạng thái preview trong Java 23.
- [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — đặc tả tính năng được hoàn thiện trong Java 25.
- [JEP 476: Module Import Declarations (Preview)](https://openjdk.org/jeps/476) và [JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — vòng đời riêng của cú pháp `import module`.
- [Java 23: Implicitly Declared Classes and Instance Main Methods](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html) — mô tả hành vi trong bản preview Java 23.
- [Java 25: Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — mô tả quy tắc nhập tự động `java.base` trong bản chính thức.
- [Java 26: Module Import Declarations](https://docs.oracle.com/en/java/javase/26/language/module-import-declarations.html) — mô tả cú pháp module import trong phiên bản ổn định.
