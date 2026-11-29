# Chạy mã nguồn trực tiếp và thử biểu thức bằng JShell trên JDK 24

## 1. Mục tiêu và vị trí của bài học

Khi học hoặc đánh giá một API Java, không phải lúc nào cũng cần tạo dự án Maven/Gradle rồi biên dịch cả ứng dụng. JDK 24 cung cấp hai cách thử nhanh:

- **Source-file mode:** chạy một chương trình từ tệp nguồn `.java` bằng lệnh `java TenTep.java`. Java biên dịch mã nguồn cần thiết và khởi chạy chương trình trong cùng một lệnh.
- **JShell:** mở môi trường tương tác để nhập biểu thức, biến, phương thức, kiểu dữ liệu và xem kết quả ngay, không cần viết lớp chứa `main`.

Bài học thuộc chương **Môi trường JDK 24** của học phần `JAVA_VERSION_JAVA24`. Sau khi học, bạn có thể kiểm tra đúng JDK đang chạy, thực thi tệp nguồn có tham số, phân biệt cách chạy ổn định với cú pháp preview của Java 24, dùng JShell để thăm dò API và lựa chọn công cụ phù hợp khi thử các khả năng như Stream Gatherers, Class-File API, virtual threads, AOT hoặc các API mật mã hậu lượng tử.

> **Phạm vi phiên bản:** Java 24 là bản phát hành không LTS, giai đoạn hỗ trợ thông thường của Oracle đã kết thúc vào tháng 9/2025. Tại thời điểm học, hãy dùng JDK 24 khi cần tái hiện đúng hành vi của phiên bản này; dự án mới dùng trong môi trường vận hành nên chọn một phiên bản JDK còn được bảo trì phù hợp, chẳng hạn JDK 25 LTS. Các ví dụ cốt lõi bên dưới vẫn có giá trị với Java hiện đại, nhưng cú pháp preview phải được đối chiếu riêng theo phiên bản.

## 2. Chuẩn bị và xác minh JDK thực tế

Cần cài **JDK**, tức bộ công cụ có `java`, `javac` và `jshell`. Mở Terminal, PowerShell hoặc Command Prompt rồi chạy:

```text
java --version
javac --version
jshell --version
```

Với bài thực hành tái hiện Java 24, cả ba lệnh phải trỏ đến **JDK 24** (ví dụ, dòng phiên bản hiển thị `24` hoặc `24.0.x`). Không suy ra phiên bản từ tên thư mục hay cấu hình IDE: máy có thể cài nhiều JDK, trong khi `PATH` đang trỏ đến một bản khác.

Nếu phiên bản không trùng, kiểm tra chương trình thực tế được gọi:

| Hệ điều hành / shell | Kiểm tra đường dẫn |
| --- | --- |
| Windows PowerShell | `Get-Command java`; `Get-Command jshell` |
| Windows Command Prompt | `where java`; `where jshell` |
| Linux/macOS | `command -v java`; `command -v jshell` |

Chỉnh `JAVA_HOME` và `PATH` của phiên terminal hoặc IDE để chúng trỏ nhất quán tới bộ JDK dự định dùng, sau đó mở terminal mới và kiểm tra lại. Không cần cài Maven, Gradle hay IDE để thực hành bài này.

## 3. Chạy một tệp `.java` trực tiếp

### 3.1. Ví dụ đầu tiên

Tạo tệp **`XinChao.java`** ở thư mục làm việc với nội dung:

```java
public class XinChao {
    public static void main(String[] args) {
        String ten = args.length > 0 ? args[0] : "Java 24";
        System.out.printf("Xin chào, %s!%n", ten);
    }
}
```

Từ chính thư mục chứa tệp, chạy:

```console
java XinChao.java
```

Kết quả:

```text
Xin chào, Java 24!
```

Truyền tham số cho chương trình bằng cách đặt chúng **sau tên tệp nguồn**:

```console
java XinChao.java Minh
```

Kết quả:

```text
Xin chào, Minh!
```

Đây là **source-file mode** của trình khởi chạy `java`. Chương trình được biên dịch và chạy trực tiếp từ mã nguồn; bạn không phải chủ động tạo tệp `.class` trước khi chạy. Cách này có từ Java 11, không phải tính năng preview chỉ có ở JDK 24.

### 3.2. Điều gì diễn ra khi chạy?

```mermaid
flowchart LR
    A["XinChao.java"] --> B["java: biên dịch mã nguồn"]
    B --> C["Lớp nạp để chạy trong JVM"]
    C --> D["main(args)"]
    D --> E["Kết quả trên terminal"]
```

Trong source-file mode, `java` nhận diện tệp `.java`, gọi trình biên dịch trong quá trình khởi chạy, rồi thực thi lớp bắt đầu của tệp. Lớp được biên dịch phục vụ lần chạy này, vì vậy quy trình không yêu cầu lưu tệp `.class` xuống thư mục làm việc.

So sánh với quy trình biên dịch tường minh:

```console
javac XinChao.java
java XinChao Minh
```

Hai lệnh này tạo `XinChao.class` rồi chạy theo **tên lớp** `XinChao`. Lưu ý sự khác biệt giữa `java XinChao.java` (tham số là **tệp nguồn**) và `java XinChao` (tham số là **tên lớp đã biên dịch**, cần tìm thấy lớp trên classpath).

| Tiêu chí | `java XinChao.java` | `javac XinChao.java` rồi `java XinChao` |
| --- | --- | --- |
| Chuẩn bị | Một tệp nguồn; một lệnh | Hai bước tường minh |
| Tệp `.class` trong thư mục | Không yêu cầu tạo | Được tạo bởi `javac` |
| Truyền tham số chương trình | Sau tên `.java` | Sau tên lớp |
| Phù hợp | Thử nhanh, ví dụ, tiện ích nhỏ | Build, kiểm thử, đóng gói và vận hành dự án |
| Kiểm soát biên dịch | Hạn chế hơn | Kiểm soát đầy đủ hơn qua `javac` và hệ thống build |

### 3.3. Tùy chọn của Java và tham số ứng dụng

Những tùy chọn dành cho JVM hoặc trình khởi chạy cần xuất hiện **trước tên tệp**:

```console
java -Xmx256m XinChao.java Mai
```

Ở đây `-Xmx256m` giới hạn heap JVM, còn `Mai` là phần tử `args[0]` bên trong chương trình. Nếu đặt `-Xmx256m` sau tên tệp, chương trình sẽ nhận nó như một đối số thay vì cấu hình JVM.

Để nêu rõ mức ngôn ngữ/API đang thử với đúng JDK 24:

```console
java --source 24 XinChao.java Mai
```

`--source 24` không có nghĩa là mọi JDK mới đều hỗ trợ biên dịch cho 24 mãi mãi: trình biên dịch chỉ chấp nhận một tập phiên bản nguồn có giới hạn. Khi cần kiểm tra chính xác hành vi của Java 24, hãy chạy bằng bộ JDK 24 đã xác minh ở bước chuẩn bị.

### 3.4. Mã nguồn gồm nhiều tệp

Từ Java 22 trở đi, source-file mode có thể tìm và biên dịch thêm các tệp nguồn phụ thuộc trong cây nguồn phù hợp. Ví dụ tạo **hai tệp trong cùng một thư mục**:

**`ChayThu.java`**

```java
public class ChayThu {
    public static void main(String[] args) {
        String ten = args.length > 0 ? args[0] : "bạn";
        System.out.println(DinhDang.loiChao(ten));
    }
}
```

**`DinhDang.java`**

```java
class DinhDang {
    static String loiChao(String ten) {
        return "Xin chào, " + ten.strip() + "!";
    }
}
```

Chạy:

```console
java ChayThu.java An
```

Kết quả:

```text
Xin chào, An!
```

JDK 24 có thể tìm `DinhDang.java` trong cây nguồn và biên dịch lớp cần thiết. Tính năng này hữu ích cho vài tệp đơn giản, nhưng không thay thế cơ chế phân giải phụ thuộc, xử lý annotation, quản lý tài nguyên và kiểm thử của một dự án có cấu trúc. Đặc biệt, **annotation processing bị tắt trong source-file mode**; ứng dụng lệ thuộc mã được sinh bởi annotation processor cần quy trình build phù hợp.

## 4. Phân biệt source-file mode ổn định và cú pháp preview trong JDK 24

Hai ví dụ sau có vẻ giống nhau vì đều chạy bằng `java TenTep.java`, nhưng **mức độ ổn định của ngôn ngữ khác nhau**.

**Cách ổn định, dùng được khi không bật preview:**

```java
public class CoDien {
    public static void main(String[] args) {
        System.out.println("Chương trình Java thông thường");
    }
}
```

```console
java CoDien.java
```

**Cách rút gọn thuộc preview của đúng JDK 24 (JEP 495):**

Tạo tệp `DonGian.java`:

```java
void main() {
    println("Chạy chương trình ngắn với Java 24");
}
```

Chạy bằng **JDK 24**:

```console
java --enable-preview --source 24 DonGian.java
```

Trong Java 24, *Simple Source Files and Instance Main Methods (Fourth Preview)* cho phép khai báo `main` ở dạng phương thức instance, không khai báo lớp bao ngoài; các phương thức in/nhập đơn giản từ `java.io.IO` cũng được nhập tự động trong tệp nguồn đơn giản. Vì đây là preview, cần `--enable-preview`; `--source 24` nêu rõ phiên bản được thử. Có thể thấy thông báo cảnh báo preview khi chạy hoặc biên dịch.

Nếu muốn biên dịch tường minh một chương trình dùng preview bằng JDK 24:

```console
javac --enable-preview --release 24 DonGian.java
java --enable-preview DonGian
```

**Lưu ý khi nâng cấp:** cú pháp chương trình rút gọn đã tiếp tục phát triển sau Java 24 và được chuẩn hóa trong Java 25 (JEP 512, với tên gọi *Compact Source Files and Instance Main Methods*). Khi chuyển sang JDK mới, hãy dùng tài liệu đúng phiên bản và các tính năng đã chuẩn hóa; đừng mặc định mọi ví dụ preview của JDK 24 đều cần cùng một tập cờ ở phiên bản khác.

## 5. JShell: nhập lệnh Java và xem kết quả ngay

JShell là một **REPL** (*Read–Eval–Print Loop*): nhập một đoạn mã (snippet), JShell thực thi và trả về phản hồi, đồng thời giữ lại các biến và khai báo còn hiệu lực để dùng trong lệnh kế tiếp.

Khởi động:

```console
jshell
```

Thử lần lượt các snippet sau ở dấu nhắc `jshell>`; **không gõ phần `jshell>`** nếu sao chép nội dung vào chương trình:

```java
2 + 3 * 4

var donGia = 125_000;
var soLuong = 3;
donGia * soLuong

"  Java 24  ".strip().toUpperCase()
```

JShell hiển thị các kết quả tương ứng: `14`, khai báo hai biến, `375000` và chuỗi `"JAVA 24"`. Với biểu thức chưa gán tên, JShell có thể tự tạo tên như `$1`, `$2`; số thứ tự phụ thuộc lịch sử phiên làm việc, không phải một phần của kết quả nghiệp vụ.

Điểm khác biệt quan trọng: trong JShell bạn có thể nhập **biểu thức hoặc khai báo đơn lẻ**, ví dụ `2 + 3`, mà không cần tự viết `class` hoặc `main`. Nhưng tệp `.java` thông thường vẫn phải tuân thủ cấu trúc chương trình Java tương ứng với phiên bản ngôn ngữ.

### 5.1. Thử collections, Stream và API chuẩn

Nhập lần lượt:

```java
import java.util.List;

var diem = List.of(12, 15, 8, 19);
diem.stream().filter(x -> x >= 12).mapToInt(Integer::intValue).sum()
```

Biểu thức cuối trả `46`, vì các phần tử đạt điều kiện là `12`, `15` và `19`.

JShell cũng rất hữu ích khi khám phá API riêng của JDK 24. Chẳng hạn **Stream Gatherers (JEP 485)** đã là tính năng chính thức trong JDK 24:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

Stream.of("A", "B", "C", "D", "E")
      .gather(Gatherers.windowFixed(2))
      .toList()
```

Kết quả tương đương:

```text
[[A, B], [C, D], [E]]
```

Ví dụ cho thấy JShell phù hợp để kiểm nghiệm nhanh hành vi API trước khi chuyển ý tưởng vào mã nguồn chính thức. Cùng cách làm này có thể giúp khảo sát các API Java 24 khác, nhưng những API đang ở giai đoạn preview/incubator hoặc yêu cầu mô-đun, tham số đặc biệt cần được kiểm tra theo tài liệu riêng.

### 5.2. Khai báo phương thức và kiểu dữ liệu

Bạn có thể khai báo rồi dùng lại phương thức hoặc `record` ngay trong một phiên JShell:

```java
record SanPham(String ten, int gia) {}

int thanhTien(SanPham sp, int soLuong) {
    return sp.gia() * soLuong;
}

var sach = new SanPham("Sách Java", 80_000);
thanhTien(sach, 2)
```

Kết quả cuối là `160000`. `record` là tính năng Java đã được chuẩn hóa từ trước Java 24, nên ví dụ này **không cần** bật preview. Khi định nghĩa lại snippet cùng tên, JShell có thể thay thế khai báo cũ; dùng các lệnh `/list` và `/methods` để biết khai báo nào đang hoạt động.

### 5.3. Lệnh quản lý phiên JShell

Các lệnh bắt đầu bằng dấu `/` là **lệnh của JShell**, không phải câu lệnh Java:

| Lệnh | Công dụng |
| --- | --- |
| `/help` hoặc `/help ten-lenh` | Hiển thị hướng dẫn sử dụng |
| `/list` | Liệt kê các snippet đã nhập |
| `/vars` | Hiển thị các biến còn hoạt động |
| `/methods` | Hiển thị các phương thức đã khai báo |
| `/types` | Hiển thị các lớp, interface, record... đã khai báo |
| `/imports` | Xem các import |
| `/edit` | Mở trình chỉnh sửa snippet |
| `/drop ten-hoac-id` | Loại bỏ một snippet khỏi trạng thái hiện tại |
| `/save thu-nghiem.jsh` | Lưu các snippet còn hoạt động ra tệp |
| `/open thu-nghiem.jsh` | Đọc và thực thi các snippet từ tệp |
| `/reload` | Khởi tạo lại phiên và phát lại lịch sử snippet hợp lệ |
| `/reset` | Xóa trạng thái snippet hiện tại và khởi tạo lại |
| `/exit` | Thoát JShell |

Ví dụ, sau khi thử nhiều cách tính:

```text
jshell> /vars
jshell> /methods
jshell> /save thuc-hanh.jsh
jshell> /reset
jshell> /open thuc-hanh.jsh
```

`/reset` loại bỏ biến, phương thức và kiểu đã nhập trong phiên hiện tại; `/open` có thể nạp lại các snippet đã lưu. Nếu cần **phát lại lịch sử** sau khi đổi cách thử, dùng `/reload`. `/save` lưu snippet, không đóng gói một ứng dụng Java hoàn chỉnh.

### 5.4. Chạy một kịch bản JShell có thể tái sử dụng

Tạo tệp `tinh-gia.jsh` bằng trình soạn thảo văn bản:

```java
var donGia = 12_500;
var soLuong = 4;
System.out.println("Tổng tiền: " + donGia * soLuong);
```

Từ terminal ở cùng thư mục, mở JShell rồi nạp:

```text
jshell
jshell> /open tinh-gia.jsh
```

Kết quả in ra:

```text
Tổng tiền: 50000
```

Bạn cũng có thể nhập `jshell tinh-gia.jsh` ngay từ terminal để nạp tệp khi bắt đầu phiên. Nếu mục tiêu là một tiện ích có thể chạy độc lập từ terminal, có tham số đầu vào và dễ tích hợp vào quy trình CI, nên viết thành chương trình `.java` có điểm vào `main` rồi chạy theo source-file mode hoặc quy trình build thông thường.

### 5.5. Cấu hình JShell khi cần

Một số lựa chọn hữu ích:

```console
jshell --feedback verbose
jshell --class-path duong-dan/toi/thu-vien.jar
jshell --enable-preview
```

- `--feedback verbose` giúp người mới thấy thông báo chi tiết hơn; `/set feedback concise` có thể đổi mức phản hồi ngay trong phiên.
- `--class-path` cho phép truy cập lớp đã biên dịch hoặc thư viện JAR ngoài JDK. Đường dẫn phải có thật; nếu có nhiều phần tử classpath, Windows phân tách bằng `;`, còn Linux/macOS dùng `:`.
- `--enable-preview` chỉ dùng khi snippet thực sự phụ thuộc tính năng preview của **đúng bản JDK** đang chạy. Không cần bật khi chỉ thử API ổn định.
- `/env --class-path duong-dan/toi/thu-vien.jar` cập nhật môi trường của phiên, đồng thời đặt lại trạng thái thực thi và phát lại các snippet hợp lệ theo quy tắc của JShell.

JShell hỗ trợ hoàn thành tên bằng phím **Tab** và duyệt lịch sử bằng mũi tên lên/xuống, giúp việc tra cứu API nhanh hơn. Xem `/help` để biết các tùy chọn đang được hỗ trợ bởi phiên bản thực tế.

## 6. Chọn cách thử phù hợp

| Nhu cầu | Công cụ nên dùng | Lý do |
| --- | --- | --- |
| Tính nhanh một biểu thức hoặc thử `List`, `Stream`, `String` | JShell | Không cần tệp hay `main`, giữ trạng thái giữa các lần thử |
| So sánh hành vi của API JDK 24 như `Gatherers.windowFixed` | JShell | Dễ thay đổi đầu vào và quan sát ngay |
| Viết một tiện ích nhận tham số dòng lệnh | `java TenTep.java ...` | Có `main`, nhận `args`, chạy thuận tiện |
| Ví dụ nhỏ có thêm vài tệp nguồn hỗ trợ | Source-file mode JDK 24 | Có thể biên dịch các lớp phụ thuộc tìm thấy trong cây nguồn |
| Thử tính năng cú pháp đang preview ở JDK 24 | Source-file mode/`jshell` với `--enable-preview` | Cho phép đánh giá cú pháp của đúng bản phát hành |
| Dự án có xử lý annotation, nhiều dependency, test, phân phối JAR | `javac` và Maven/Gradle hoặc hệ thống build tương ứng | Kiểm soát đầy đủ quá trình build và tái lập kết quả |

**Quy trình thực hành gợi ý:** bắt đầu bằng JShell để tìm hiểu hành vi của API; khi đoạn mã đã rõ ý tưởng, chuyển thành phương thức được kiểm thử trong tệp nguồn hoặc dự án; nếu là công cụ nhỏ, chạy thử qua `java TenTep.java`; với sản phẩm vận hành, đưa mã vào quy trình build và kiểm thử chuẩn.

## 7. Lỗi thường gặp và cách xử lý

### `java` chạy được nhưng `jshell` không được nhận diện

Thường là do terminal đang dùng một Java runtime hoặc JDK khác, hay cấu hình `PATH` chưa đầy đủ. Chạy lại `java --version`, `javac --version`, `jshell --version` và kiểm tra đường dẫn chương trình thực tế; đảm bảo cả ba cùng thuộc một JDK phù hợp.

### Chạy `java XinChao` khi chỉ mới có `XinChao.java`

`java XinChao` yêu cầu tìm lớp đã biên dịch; còn `java XinChao.java` khởi chạy từ mã nguồn. Dùng đúng lệnh, hoặc biên dịch trước bằng `javac XinChao.java` nếu chọn cách chạy theo tên lớp.

### Báo lỗi không tìm thấy tệp nguồn

Kiểm tra thư mục đang đứng, tên tệp và đuôi `.java`. Lệnh `java XinChao.java` sử dụng đường dẫn tương đối so với thư mục hiện tại. Bạn có thể chuyển vào thư mục chứa tệp hoặc chỉ rõ đường dẫn hợp lệ tới tệp.

### Cú pháp `void main()` không chạy trên JDK 24

Đây là cú pháp preview trong Java 24; dùng `java --enable-preview --source 24 DonGian.java`, và xác nhận `java --version` là JDK 24. Nếu đang dùng JDK khác, đọc tài liệu phiên bản đó vì cú pháp và trạng thái preview có thể thay đổi.

### JShell báo không tìm thấy lớp hoặc package

Đảm bảo đã viết import nếu cần, ví dụ `import java.util.List;`; với thư viện ngoài, đưa đúng JAR hoặc thư mục lớp vào `--class-path`. Cũng cần xem lại xem API đó đã tồn tại ở phiên bản JDK đang dùng hay chưa.

### JShell cho kết quả khác vì còn giá trị cũ

Dùng `/vars` và `/list` kiểm tra các snippet đang hoạt động. Dùng `/reset` để thử lại từ trạng thái sạch, hoặc `/reload` để phát lại lịch sử hợp lệ.

## 8. Bài thực hành tự kiểm tra

1. Tạo `DoiDonVi.java` với phương thức `public static void main(String[] args)`. Nhận một số nguyên từ `args[0]` bằng `Integer.parseInt`, đổi từ phút sang giây và in kết quả. Thử `java DoiDonVi.java 15`; kết quả mong đợi là `900` giây.
2. Trong JShell, tạo `var phut = 15;` rồi tính `phut * 60`. Sau đó đổi `phut` thành `30` và chạy lại để quan sát cách trạng thái phiên được giữ.
3. Trong JShell của JDK 24, dùng `Gatherers.windowFixed(3)` để chia `Stream.of(1, 2, 3, 4, 5, 6, 7)` thành các nhóm. Dự đoán kết quả trước khi thực thi.
4. Lưu các snippet của bài 2 bằng `/save`, gọi `/reset` rồi nạp lại bằng `/open`. Kiểm tra các biến bằng `/vars`.
5. Viết `void main() { println("Xin chào"); }` trong một tệp riêng, chạy với cờ preview của JDK 24 rồi chuyển sang dạng lớp tường minh với `public static void main(String[] args)` để so sánh yêu cầu khởi chạy.

**Đáp án gợi ý:** bài 1 dùng `int giay = Integer.parseInt(args[0]) * 60;`; bài 2 cho `900` rồi `1800`; bài 3 cho `[[1, 2, 3], [4, 5, 6], [7]]`. Ở bài 5, chỉ biến thể rút gọn mới yêu cầu bật preview trên JDK 24.

## 9. Tài liệu đối chiếu

- [Oracle — The `java` Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): source-file mode, tham số dòng lệnh, biên dịch tệp phụ thuộc và giới hạn annotation processing.
- [Oracle — The `jshell` Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jshell.html): cú pháp REPL, tùy chọn dòng lệnh, lệnh quản lý snippet và môi trường.
- [Oracle — Simple Source Files and Instance Main Methods, JDK 24](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): ví dụ về `main` rút gọn và trạng thái preview.
- [Oracle — Preview Features, JDK 24](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): cách bật preview khi biên dịch, chạy và sử dụng JShell.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): trạng thái LTS và thời hạn hỗ trợ các nhánh JDK.
- [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) và [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): phân biệt khả năng đã chuẩn hóa trong Java 24/25 với các bản preview cũ.
