# Xây dựng tiện ích console bằng simple source file và module import preview

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Thực hành tổng hợp Java 24.
>
> **Mục tiêu:** tạo một tiện ích console chạy từ **một tệp Java** không cần khai báo `public class`, dùng **instance `main`** và **module import**; phân tích file nhật ký UTF-8, thống kê và báo lỗi dữ liệu, tùy chọn đọc nội dung từ HTTPS; thực hành cách bật preview trong **JDK 24**, cách kiểm tra đầu ra và cách chuyển sang **JDK 25+** khi hai tính năng đã chuẩn hóa.

**Trạng thái kỹ thuật tính đến 29/11/2026:** Trên **JDK 24**, **JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)** và **JEP 494 — Module Import Declarations (Second Preview)** là **hai tính năng ngôn ngữ preview**, nên phải bật `--enable-preview` với đúng phiên bản 24. Từ **JDK 25**, cả hai đã trở thành **tính năng chuẩn**: **JEP 512 — Compact Source Files and Instance Main Methods** và **JEP 511 — Module Import Declarations**. Do đó, bài sử dụng **JDK 24 preview để hiểu lịch sử cú pháp**, nhưng viết chương trình theo cách **có thể biên dịch lại trên JDK 25/26/27 mà không cần preview**.

**Một thay đổi không được bỏ sót:** JDK 24 tự động static-import các phương thức của `java.io.IO` như `println(...)` trong simple source files; **JDK 25 chuyển `IO` sang `java.lang.IO` và không tự động static-import các phương thức đó nữa**. Vì vậy chương trình chính dùng `System.out.println` / `System.err.println` để giữ tính tương thích giữa các JDK. Nếu gặp mã mẫu JDK 24 dùng `println("Hi")`, hãy sửa thành `IO.println("Hi")` hoặc `System.out.println("Hi")` khi chuyển lên JDK 25+.

## 1. Đề bài thực tế: tiện ích `EventReport`

Một nhóm vận hành có các sự kiện từ nhiều service. Mỗi dòng trong một file văn bản có dạng:

`YYYY-MM-DD|LEVEL|SERVICE|MESSAGE`

Ví dụ:

~~~text
# events.txt — dấu # đầu dòng chỉ ghi chú
2026-11-29|INFO|billing|invoice created
2026-11-29|WARN|billing|retry queued
2026-11-29|ERROR|checkout|gateway timeout
2026-11-29|INFO|checkout|request recovered
~~~

Yêu cầu **phiên bản 1**:

1. Chạy bằng **một tệp `EventReport.java`**, **không có khai báo class bao ngoài** và **không cần Maven/Gradle**.
2. Có `void main(String[] args)` dưới dạng **instance main method**.
3. Dùng `import module java.net.http;` để sử dụng `HttpClient`, `HttpRequest` và `HttpResponse`, không viết các imports cụ thể cho từng lớp HTTP.
4. Đọc file từ `--file events.txt` theo UTF-8, hoặc đọc dữ liệu từ HTTPS với `--url https://...` khi người học có endpoint tin cậy.
5. Bỏ qua dòng trống và dòng bắt đầu bằng `#`; kiểm tra ngày ISO, level, service và message.
6. Thống kê **tổng dòng hợp lệ**, **tổng dòng không hợp lệ**, **số lượng theo level**, **số lượng theo service**. Thứ tự nhóm phải **ổn định** để dễ đối chiếu.
7. Báo lỗi với số dòng, không chấp nhận input sai một cách âm thầm. Nếu có dòng hỏng, vẫn in báo cáo nhưng **process trả exit code 3**.
8. Trả **exit code 2** khi sai tham số, thiếu file, HTTP lỗi hoặc bị gián đoạn.
9. Có `--help` và hướng dẫn chạy bằng JDK 24/JDK mới hơn.
10. Không cần third-party libraries, database, external build tool, Security Manager hay quyền native access.

**Ranh giới bài tập:** Đây là công cụ đọc **file dạng phân tách đơn giản**, không phải parser CSV chuẩn RFC 4180. Không hỗ trợ quoting/escaped delimiter ở ba cột đầu. Nội dung `MESSAGE` được phép chứa dấu `|` vì parser chỉ tách **tối đa bốn phần**. Tên service chỉ dùng `A–Z`, `a–z`, chữ số, `_`, `-`, độ dài 1–40 để test dễ dự đoán.

### 1.1. Ví dụ đầu ra mong đợi

Với bốn dòng dữ liệu hợp lệ ở trên:

~~~text
Valid events: 4
Invalid lines: 0
By level:
  ERROR: 1
  INFO: 2
  WARN: 1
By service:
  billing: 2
  checkout: 2
~~~

Bản báo cáo được sắp theo **thứ tự alphabet của key**, không phụ thuộc vào thứ tự lặp lại của `HashMap` hoặc việc JVM có thay đổi implementation.

## 2. Kiến thức cần biết trước khi viết

### 2.1. Simple source file trong JDK 24

Ví dụ tối thiểu:

~~~java
void main() {
    System.out.println("Xin chao Java 24");
}
~~~

Không cần:

~~~java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Xin chao Java 24");
    }
}
~~~

Với một **simple compilation unit**, trình biên dịch tự khai báo **implicitly declared class** bao các fields/methods trong tệp. Đây vẫn là **Java**, không phải DSL hay shell script riêng.

Những điểm cần nhớ:

- `void main()` và `void main(String[] args)` có thể là **instance methods**, không cần `static` và không cần `public`.
- Nếu có `main(String[] args)`, launcher ưu tiên chữ ký đó để truyền tham số.
- Các phương thức trợ giúp và nested types có thể đặt **ngay trong cùng tệp**, không cần khai báo class bao ngoài.
- Class được khai báo ngầm là một top-level class `final` ở unnamed package; **không thể tham chiếu trực tiếp tên nó trong Java source code**.
- Phù hợp tiện ích nhỏ, bài tập và prototype; không tự tạo module API công khai để phần mềm lớn dùng như một thư viện.
- Source-file mode của launcher đã có từ JDK 11; **điều mới ở JDK 24 là preview cú pháp simple source và instance main**, không phải lần đầu `java File.java` tồn tại.

### 2.2. Module import declaration trong JDK 24

Cú pháp:

~~~java
import module java.net.http;
~~~

Nó đưa các **public top-level types** từ những package được module `java.net.http` export vào **phạm vi import-on-demand**. Khi viết code, có thể dùng:

~~~java
HttpClient client = HttpClient.newHttpClient();
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.org/")).GET().build();
~~~

Không cần:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
~~~

**Không nhầm:** `import module java.net.http;` **không phải** `requires java.net.http;` trong `module-info.java`. Một câu lệnh import làm **tên các type dễ sử dụng trong source**; nó **không** tạo named module cho chương trình và **không** thay thế module dependencies/module resolution khi đóng runtime bằng `jlink`.

### 2.3. Vì sao ví dụ dùng `java.net.http` thay vì chỉ `java.base`?

JDK 24 **simple source files đã tự động import module `java.base`**. Vì vậy:

~~~java
// ĐẶT trong simple source file JDK 24:
// Đây là import thừa, chỉ dùng minh họa cú pháp.
import module java.base;

void main() {
    List<String> values = List.of("a", "b");
    System.out.println(values);
}
~~~

Không cần khai báo trên để dùng `List`, `Map`, `Path`, `Files`, `LocalDate` hoặc `Collectors` trong simple source file. Nếu bài tập chỉ dùng `java.base`, rất dễ tưởng đang thử module import nhưng thực tế **import đó hoàn toàn dư thừa**.

Vì thế project sẽ dùng `import module java.net.http;`, một module **ngoài `java.base`**, và **thực sự gọi `HttpClient`** ở chế độ `--url`. Đây là phần chứng minh rõ ràng ý nghĩa của JEP 494.

### 2.4. Phiên bản và cách chạy khác nhau

| Tính năng | JDK 24 | JDK 25+ |
| --- | --- | --- |
| Source không khai báo class ngoài | **JEP 495, fourth preview** | **JEP 512, standard; tên mới compact source files** |
| Instance main | Preview | Standard |
| `import module M;` | **JEP 494, second preview** | **JEP 511, standard** |
| Enable flag | `--enable-preview` | **Không cần** cho hai tính năng này |
| Console `println("...")` trong simple source | Có, tự import `java.io.IO.*` | **Không còn tự import static methods** |
| `IO.println("...")` | `java.io.IO` là preview API | `java.lang.IO`, cần gọi rõ class `IO` |
| `System.out.println("...")` | Dùng ổn định | Dùng ổn định |

Các chi tiết trên được ghi ở tài liệu Oracle JDK 24/25 và JEP 495/494/512/511. Đây là lý do **không nên phát triển code mới trên JDK 25+ bằng flags preview cũ chỉ để “bắt chước Java 24”**.

## 3. Tạo dữ liệu đầu vào

Tạo tệp `events.txt` nằm cùng thư mục với `EventReport.java`, encoding **UTF-8**, và chép nguyên nội dung:

~~~text
# Demo event log
2026-11-29|INFO|billing|invoice created
2026-11-29|WARN|billing|retry queued
2026-11-29|ERROR|checkout|gateway timeout
2026-11-29|INFO|checkout|request recovered
~~~

Định dạng chấp nhận:

| Field | Quy tắc | Ví dụ |
| --- | --- | --- |
| Ngày | `LocalDate.parse` với ISO-8601 yyyy-MM-dd, ngày phải hợp lệ | `2026-11-29` |
| Level | `INFO`, `WARN`, `ERROR`; không phân biệt hoa thường trong input | `WARN` |
| Service | Chỉ `[A-Za-z0-9_-]`, độ dài 1–40 | `checkout` |
| Message | Không được rỗng; có thể chứa dấu `|` | `retry|backoff` |

Dòng `# comment` hoặc dòng trống được **bỏ qua**, không tính là dòng lỗi. File **không tự mở rộng dấu `~`, không truyền path tới shell**; nó chỉ đọc bytes của tệp theo đường dẫn người dùng đã nhập.

**Ghi chú cho Windows:** lưu file bằng UTF-8 để tránh BOM bất ngờ ở đầu cột ngày. Ví dụ trong bài sử dụng các ký tự ASCII để đầu ra ổn định khi thử trên nhiều môi trường.

## 4. Lời giải hoàn chỉnh: một tệp `EventReport.java`

Chương trình dưới đây **nhắm JDK 24** khi chạy với preview. Nó không dùng `java.io.IO.println` để không phụ thuộc vào hành vi import bị đổi ở JDK 25. Java code dùng **`record`, `switch expression`, `Streams`, `java.time` và `HttpClient`** — đều là API/cú pháp được hỗ trợ ở JDK 24.

~~~java
import module java.net.http;

// Không có khai báo public class EventReport.
// Những method/record bên dưới thuộc implicitly declared class.

record Event(LocalDate date, String level,
             String service, String message) { }

record Report(List<Event> events, List<String> errors) { }

void main(String[] args) {
    if (args.length == 1 && args[0].equals("--help")) {
        usage();
        return;
    }

    try {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Expected --file PATH or --url HTTPS_URL");
        }

        String input = switch (args[0]) {
            case "--file" -> Files.readString(
                    Path.of(args[1]), StandardCharsets.UTF_8);
            case "--url" -> fetch(URI.create(args[1]));
            default -> throw new IllegalArgumentException(
                    "Unknown option: " + args[0]);
        };

        Report report = analyze(input);
        printReport(report);

        if (!report.errors().isEmpty()) {
            // Dữ liệu có lỗi: report vẫn được in để phục vụ điều tra.
            System.exit(3);
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        System.err.println("Interrupted while fetching input");
        System.exit(2);
    } catch (IOException | IllegalArgumentException ex) {
        System.err.println("Input error: " + ex.getMessage());
        usage();
        System.exit(2);
    }
}

void usage() {
    System.out.println("Usage:");
    System.out.println("  EventReport.java --file events.txt");
    System.out.println("  EventReport.java --url https://trusted.example/events.txt");
    System.out.println("  EventReport.java --help");
}

String fetch(URI uri) throws IOException, InterruptedException {
    // Chỉ dùng HTTPS với endpoint đã được chủ động tin cậy.
    if (!"https".equalsIgnoreCase(uri.getScheme())) {
        throw new IllegalArgumentException("Only HTTPS URLs are allowed");
    }

    HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

    HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

    if (response.statusCode() != 200) {
        throw new IOException("HTTP status: " + response.statusCode());
    }
    if (response.body().length() > 200_000) {
        throw new IOException("Response is too large for this demo");
    }
    return response.body();
}

Report analyze(String text) {
    List<Event> accepted = new ArrayList<>();
    List<String> rejected = new ArrayList<>();
    Set<String> levels = Set.of("INFO", "WARN", "ERROR");

    // -1 giữ lại phần cuối rỗng; dòng rỗng vẫn được bỏ qua.
    String[] lines = text.split("\\R", -1);

    for (int i = 0; i < lines.length; i++) {
        String line = lines[i].strip();
        if (line.isEmpty() || line.startsWith("#")) {
            continue;
        }

        // Tách tối đa 4 cột để MESSAGE có thể chứa dấu |.
        String[] columns = line.split("\\|", 4);
        if (columns.length != 4) {
            rejected.add("line " + (i + 1) + ": expected 4 columns");
            continue;
        }

        try {
            LocalDate date = LocalDate.parse(columns[0].strip());
            String level = columns[1].strip()
                    .toUpperCase(Locale.ROOT);
            String service = columns[2].strip();
            String message = columns[3].strip();

            if (!levels.contains(level)) {
                throw new IllegalArgumentException("unknown level");
            }
            if (!service.matches("[A-Za-z0-9_-]{1,40}")) {
                throw new IllegalArgumentException("invalid service");
            }
            if (message.isEmpty()) {
                throw new IllegalArgumentException("empty message");
            }

            accepted.add(new Event(date, level, service, message));
        } catch (DateTimeParseException | IllegalArgumentException ex) {
            rejected.add("line " + (i + 1) + ": " + ex.getMessage());
        }
    }

    return new Report(List.copyOf(accepted), List.copyOf(rejected));
}

void printReport(Report report) {
    Map<String, Long> byLevel = report.events().stream()
            .collect(Collectors.groupingBy(
                    Event::level, TreeMap::new, Collectors.counting()));
    Map<String, Long> byService = report.events().stream()
            .collect(Collectors.groupingBy(
                    Event::service, TreeMap::new, Collectors.counting()));

    System.out.println("Valid events: " + report.events().size());
    System.out.println("Invalid lines: " + report.errors().size());

    System.out.println("By level:");
    byLevel.forEach((key, count) ->
            System.out.println("  " + key + ": " + count));

    System.out.println("By service:");
    byService.forEach((key, count) ->
            System.out.println("  " + key + ": " + count));

    // Chi tiết lỗi đi vào stderr để công cụ CI dễ phân biệt.
    report.errors().forEach(error ->
            System.err.println("Rejected " + error));
}
~~~

**Giới hạn quan trọng của phần HTTPS:** `BodyHandlers.ofString` nhận toàn bộ body vào bộ nhớ **trước** khi code kiểm tra `200_000` ký tự. Vì vậy đây **không phải giải pháp chống tải lớn độc hại**. Nó chỉ hợp cho endpoint **được tin cậy trong bài tập**. Một công cụ production phải có **giới hạn bytes ngay trong lúc stream**, quy định redirects/content type, khả năng chống SSRF nếu chạy trong server và quản lý credentials mà không log thông tin mật.

## 5. Giải thích cơ chế Java phía sau lời giải

### 5.1. Tại sao không cần `import java.util.List;`?

Dù chỉ có dòng:

~~~java
import module java.net.http;
~~~

chương trình vẫn dùng được `List`, `ArrayList`, `Set`, `TreeMap`, `Collectors`, `LocalDate`, `Files`, `Path`, `Duration` và `StandardCharsets` vì **simple source files tự động import-on-demand toàn bộ public types trong các package export của `java.base`**. Không phải mọi Java source file thông thường đều có cùng cơ chế này.

Nếu chuyển code sang `public class EventReport` thông thường, bạn phải thêm imports phù hợp hoặc đặt `import module java.base;` khi dùng JDK 25+ nơi module imports đã chuẩn; trên JDK 24 module imports vẫn preview.

### 5.2. `void main(String[] args)` không cần `static`

Đây là **instance main**, launcher tự khởi tạo implicitly declared class rồi gọi `main`. Dấu ngoặc `String[] args` cho phép truyền `--file`/`--url`/`--help`. Nếu chỉ cần chào người dùng, `void main()` cũng được.

**Không hiểu nhầm:** `main` không còn yêu cầu `public static` trong những dạng entry point mà JEP 495/512 mô tả, nhưng class thuộc một API/library cần có các kiểu và access modifiers phù hợp. **Không bỏ `public class` khỏi mọi lớp trong ứng dụng lớn** chỉ vì cách viết console ngắn gọn này.

### 5.3. `record` là nested type bên trong class ngầm

~~~java
record Event(LocalDate date, String level,
             String service, String message) { }
~~~

Trong simple source file, `Event` là một member type của class ngầm. Nó cung cấp immutable data carrier và accessor methods như `level()` hoặc `service()`; không cần viết getter boilerplate. `record` là Java feature chuẩn từ JDK 16, **không thuộc preview của Java 24**.

### 5.4. Tại sao dùng `Locale.ROOT` khi viết hoa LEVEL?

~~~java
String level = input.toUpperCase(Locale.ROOT);
~~~

Các giá trị máy như `INFO`/`WARN`/`ERROR` phải được chuẩn hóa theo quy tắc độc lập locale. Nếu để default locale, quy tắc thay đổi chữ hoa/chữ thường có thể khác theo vùng. Với tên hiển thị cho người dùng, lại cần truyền locale thực tế của người dùng.

### 5.5. `TreeMap` để tạo báo cáo có thứ tự ổn định

`Collectors.groupingBy(Event::level)` không hứa thứ tự các key ở đầu ra. Dùng overload:

~~~java
Collectors.groupingBy(
        Event::level, TreeMap::new, Collectors.counting())
~~~

sẽ tạo kết quả với key sắp xếp theo natural order, giúp snapshot của CI dễ đọc và ít flakiness. Thứ tự nội dung input vẫn được ghi lại trong `List<Event>` nhưng phần summary không phụ thuộc vào đó.

### 5.6. Tại sao lỗi dữ liệu có exit code khác?

Công cụ console thường được gọi từ shell và CI; tách trạng thái:

| Exit code | Ý nghĩa trong bài | Ví dụ |
| --- | --- | --- |
| `0` | Đọc được dữ liệu và không có dòng hỏng; `--help` cũng hoàn tất | File hợp lệ |
| `2` | Sai tham số hoặc lỗi nguồn dữ liệu | File thiếu, HTTPS lỗi, URL không hợp lệ |
| `3` | Có một hay nhiều dòng hỏng; đã in thống kê một phần | Ngày sai, thiếu cột, level không hợp lệ |

Đây là **quy ước của tiện ích tự xây**, không phải quy tắc chung bắt buộc của Java. CI có thể kiểm tra exit code thay vì dò một chuỗi log dễ thay đổi.

## 6. Chạy trên JDK 24: bật preview đúng cách

### 6.1. Chạy trực tiếp tệp nguồn

Dùng **`java` của JDK 24**, đứng trong thư mục có `EventReport.java` và `events.txt`:

~~~bash
java --version
java --enable-preview --source 24 EventReport.java --file events.txt
~~~

`--source 24` chọn **source level 24**; `--enable-preview` cho phép hai cú pháp preview. Các đối số `--file events.txt` đặt **sau tên source file**, nên được chuyển vào `String[] args` của chương trình, **không** phải JVM options.

Trong source-file mode, launcher **biên dịch trong bộ nhớ và chạy**, không bắt bạn gọi `javac` riêng cho công cụ một tệp. Launcher Java đã hỗ trợ source-file mode từ JDK 11; bản JDK 24 mở rộng các dạng source/entry point được chấp nhận. Đừng ghi `java --release 24`: `--release` là option của **`javac`**, còn launcher dùng `--source`.

### 6.2. Biên dịch thành class trước rồi chạy

~~~bash
javac --enable-preview --release 24 EventReport.java
java --enable-preview EventReport --file events.txt
~~~

`javac` của JDK 24 có thể chọn `EventReport` làm tên class được tạo từ file name, nhưng tên lớp **được tạo ngầm là chi tiết triển khai**; code Java khác không được dựa vào khả năng import hoặc tham chiếu nó như một public API. Đối với bài thực hành, **source-file launch** ít làm người học nhầm về tên class nhất.

**Không** chạy Java 24 preview class files trên một JDK 25/26/27 chỉ bằng cách thêm `--enable-preview`. Preview class files bị ràng buộc với **đúng Java release** đã tạo ra chúng. Muốn dùng runtime mới, hãy **biên dịch lại từ source** với compiler phù hợp.

### 6.3. Không cần flag native, module exports hay JVM internals

Ứng dụng này chỉ dùng **public Java SE APIs**. Không cần:

- `--add-exports` hoặc `--add-opens`.
- `--enable-native-access`.
- `--enable-preview` cho các `record` hoặc `HttpClient` bản thân chúng (flag chỉ phục vụ hai **cú pháp preview của JDK 24**).
- `-Djava.security.manager=allow`; Security Manager bị vô hiệu từ JDK 24.
- Thư viện thêm ngoài JDK.

Nếu tool báo thiếu `java.net.http` do custom `jlink` image, phải đóng module vào runtime hoặc chạy full JDK, **không** dùng flags mở JDK internals để chữa.

## 7. Chạy trên JDK 25/26/27: không còn preview

Trên JDK 25 trở lên, **JEP 511 và JEP 512 đã chuẩn hóa** hai cú pháp tương ứng, nên có thể chạy:

~~~bash
java --version
java EventReport.java --file events.txt
~~~

Hoặc compile lại với compiler runtime đó:

~~~bash
javac EventReport.java
java EventReport --file events.txt
~~~

Chương trình chính dùng `System.out.println`, nên không chịu tác động từ việc JDK 25 bỏ **implicit static import `println`/`readln`**. Những đoạn demo ngắn dùng `java.io.IO` của JDK 24 cần được cập nhật thành `java.lang.IO` ở JDK 25+; không mang các import cũ sang build mới.

**Không dùng `javac --enable-preview --release 24` trên JDK 25+** để biên dịch preview **của một release cũ**. Trên JDK mới, biên dịch lại bằng cú pháp đã chuẩn mà không bật preview. Nếu mã của bạn đồng thời dùng **một tính năng preview khác** của JDK mới, đó là vấn đề riêng và cần xét đúng phiên bản preview ấy.

## 8. Thực hành kiểm thử theo từng bước

### Bước 1 — đầu vào hợp lệ

~~~bash
java --enable-preview --source 24 EventReport.java --file events.txt
~~~

Trên JDK 24, kết quả kỳ vọng như mục 1: `Valid events: 4`, `Invalid lines: 0`, `INFO: 2`, `WARN: 1`, `ERROR: 1`, `billing: 2`, `checkout: 2`.

### Bước 2 — đầu vào hỏng

Tạo `events-bad.txt` có nội dung:

~~~text
2026-11-29|INFO|billing|created
2026-02-30|INFO|billing|invalid date
2026-11-29|DEBUG|checkout|unknown level
bad-row
2026-11-29|ERROR|checkout|
~~~

Chạy:

~~~bash
java --enable-preview --source 24 EventReport.java --file events-bad.txt
~~~

Kỳ vọng:

- `Valid events: 1`.
- `Invalid lines: 4`.
- Có thông báo `Rejected line 2`, `line 3`, `line 4` và `line 5` trên **stderr**.
- Exit code của process là **3**.

**Linux/macOS (bash)**:

~~~bash
echo $?
~~~

**Windows PowerShell**:

~~~powershell
$LASTEXITCODE
~~~

Dòng `2026-02-30` là một ngày không tồn tại; `LocalDate.parse` phải từ chối. Không tự “chỉnh” ngày không hợp lệ thành ngày khác mà chưa có quy tắc nghiệp vụ.

### Bước 3 — sai tham số

~~~bash
java --enable-preview --source 24 EventReport.java --file missing.txt
java --enable-preview --source 24 EventReport.java --wrong anything
java --enable-preview --source 24 EventReport.java --help
~~~

Kỳ vọng:

| Lệnh | Kết quả |
| --- | --- |
| File không tồn tại | Thông báo lỗi đầu vào, exit `2` |
| Unknown option | Thông báo lỗi tham số, exit `2` |
| `--help` | Hướng dẫn sử dụng, exit `0` |

### Bước 4 — kiểm chứng module import qua chế độ HTTPS

Chỉ dùng **HTTPS endpoint của chính bạn hoặc nguồn thử nghiệm tin cậy**, trả `200 OK` và nội dung đúng định dạng log. Mẫu lệnh:

~~~bash
java --enable-preview --source 24 EventReport.java --url https://your-domain.example/events.txt
~~~

`your-domain.example` là **placeholder**, không phải endpoint có dữ liệu sẵn. Nếu chưa có server, bạn **vẫn hoàn thành toàn bộ bài cốt lõi** bằng `--file`; bước HTTPS là phần nâng cao chứng minh việc module import được sử dụng thật.

Đọc code:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

Lớp `HttpClient` đến từ `java.net.http` thông qua **`import module java.net.http;`**. Module import không tự thiết lập kết nối mạng; kết nối chỉ xảy ra khi người dùng chọn `--url` và chương trình gọi `client.send(...)`.

**Bảo mật:** không đưa `--url` từ đầu vào không tin cậy vào dịch vụ backend như một URL-fetching API mà không có SSRF/egress controls. Trong bài console chỉ dùng HTTPS endpoint đã tin cậy; nếu mở rộng thành công cụ production, giới hạn kích thước **trước/trong download**, chặn redirect không mong muốn, cài auth và cấu hình proxy/egress rõ ràng.

## 9. Ma trận kiểm thử có thể giao cho CI

| Case | Input/action | Kỳ vọng | Loại kiểm tra |
| --- | --- | --- | --- |
| T01 | `--file events.txt` | 4 hợp lệ, 0 lỗi; exit `0` | Happy path |
| T02 | File rỗng | 0 hợp lệ, 0 lỗi; exit `0` | Edge |
| T03 | Chỉ có comments/blank lines | 0 hợp lệ, 0 lỗi | Edge |
| T04 | Ngày `2026-02-30` | 1 invalid | Validation |
| T05 | Level `debug` | 1 invalid | Validation |
| T06 | Level `warn` | Được chuẩn hóa thành `WARN` | Normalization |
| T07 | Service rỗng, quá 40 ký tự, chứa `/` | Invalid | Validation |
| T08 | Message `foo|bar` | Vẫn nhận là 1 message | Delimiter limit |
| T09 | Dòng thiếu cột | Invalid | Validation |
| T10 | File không tồn tại | Exit `2` | Input error |
| T11 | `--help` | Exit `0` | CLI |
| T12 | `--url http://...` | Exit `2` do chỉ nhận HTTPS | Scheme restriction |
| T13 | HTTPS endpoint trả 404 | Exit `2` | Network error |
| T14 | Dữ liệu có 1 dòng sai và 3 dòng đúng | In summary partial, exit `3` | Exit semantics |
| T15 | JDK 24 không có `--enable-preview` | Compiler báo feature preview không bật | Compile negative |
| T16 | Chạy lại source với JDK 25+ không preview | Compile/run được trên JDK mới | Portability |
| T17 | Dùng explicit `java.io.IO` từ mã JDK24 trên JDK25 | Lỗi hoặc cần sửa code theo JEP512 | Migration awareness |
| T18 | Đổi thứ tự dòng cùng dữ liệu | Tổng nhóm và thứ tự keys ổn định | Determinism |

Các kỳ vọng áp dụng cho **mã bài tập này**, không phải quy tắc tổng quát của mọi CLI.

### 9.1. Vì sao không chỉ snapshot raw console output?

- `stdout` là dữ liệu báo cáo; `stderr` là lỗi. Thứ tự ghi giữa **hai streams** có thể khác khi công cụ bên ngoài gộp chúng.
- Dữ liệu file kiểm thử nên có encoding cố định UTF-8; không phụ thuộc vào locale/OS ngày hiện tại.
- Chương trình in số lượng với `String` concatenation, không dùng `NumberFormat` theo locale nên output dạng số không thay bởi CLDR.
- Nên kiểm tra **exit code** và những trường quan trọng của báo cáo, thay vì tìm một substring duy nhất và xem đó là tất cả.

### 9.2. Test thử xem preview có cần thiết không

Trên **JDK 24**, cố chạy không có preview:

~~~bash
java --source 24 EventReport.java --file events.txt
~~~

Vì source dùng **hai tính năng preview JDK 24**, compiler/launcher phải từ chối. Không suy từ việc `java.io.IO` bản thân được auto-import mà module import đã trở thành standard; **JDK 24** vẫn là phiên bản preview cho cả hai JEP.

## 10. Tại sao không nên dùng `java.io.IO` trực tiếp trong lời giải chính?

Một ví dụ rất ngắn trên **JDK 24**:

~~~java
void main() {
    println("Hello, Java 24!");
}
~~~

Ở JDK 24, chương trình hoạt động vì simple source file **ngầm import static methods của `java.io.IO`**. Tuy nhiên **JDK 25/JEP 512** đã:

1. Đổi thuật ngữ sang **compact source files**.
2. Đưa `IO` từ `java.io` sang **`java.lang.IO`**.
3. **Bỏ implicit static imports**. Phải gọi `IO.println("...")` hoặc tự `import static java.lang.IO.*;` nếu cố dùng dạng không tiền tố.

Vì vậy với một bài tập cần **mang được sang JDK hiện hành**, việc dùng:

~~~java
System.out.println("Hello");
~~~

là lựa chọn đơn giản và ổn định. Đây là ví dụ rõ cho yêu cầu module Java 24: **phân biệt cú pháp preview gắn với một release với API/cú pháp đã được chuẩn hóa và tiếp tục hỗ trợ sau này**.

## 11. Module imports không phải giải pháp cho mọi chương trình

Module import là import-on-demand; nếu nhập nhiều modules export các classes trùng simple names, có thể gặp ambiguity.

Ví dụ có xung đột trên JDK 24:

~~~java
import module java.base;
import module java.desktop;

void main() {
    // List có thể là java.util.List hoặc java.awt.List:
    // List<String> names = List.of("A", "B");
}
~~~

Để phân biệt, dùng **single-type import** hoặc fully-qualified name:

~~~java
import module java.desktop;
import java.util.List; // Ưu tiên tên cụ thể so với module import-on-demand.

void main() {
    List<String> names = List.of("A", "B");
    System.out.println(names);
}
~~~

Đây là ví dụ ngắn để **giải thích resolution**, không khuyến nghị đưa cả module `java.desktop` vào một CLI chỉ dùng collections. Oracle cũng nêu conflict giữa `java.lang.classfile.Label` và `java.awt.Label` khi nhập cả `java.base` và `java.desktop`.

**Quy tắc sử dụng:** module import lý tưởng khi cần nhiều public types từ cùng một module và ít xung đột tên. Khi API công khai cần ổn định hoặc team muốn biết chính xác dependencies, imports tường minh vẫn là lựa chọn tốt. Đừng dùng `import module java.se;` vô điều kiện chỉ để “có mọi class”: nó có thể tăng ambiguity và làm dependency khó đọc.

## 12. Mở rộng bài tập theo mức độ

### Mức A — Console cơ bản

- Thêm option `--count-only` chỉ in tổng số dòng hợp lệ.
- Thêm `--level ERROR` để lọc báo cáo theo severity.
- Thêm `--service billing` lọc theo service đã biết.
- Khi có option lặp hoặc thiếu giá trị, trả exit `2` với thông báo rõ.
- Tách `parseOptions` khỏi `main`; thêm record `Options` có các fields đã được kiểm tra.

**Tiêu chí hoàn thành:** chương trình vẫn một tệp, chạy được bằng source-file mode JDK 24 với preview và recompile trên JDK 25+.

### Mức B — I/O có thể dự đoán

- Đọc file kích thước lớn theo dòng với `Files.lines(path, UTF_8)` và `try-with-resources` thay vì giữ toàn bộ file trong RAM.
- Giới hạn độ dài từng dòng hoặc tổng số records trước khi cấp phát.
- Có `--output result.txt` để ghi vào path hợp lệ mà không ghi đè ngoài ý muốn.
- Cho phép đầu vào ở UTF-8 có BOM bằng quy tắc rõ ràng, nhưng **không tự bỏ mọi ký tự Unicode đầu dòng**.
- Viết tests cho CRLF/LF và dòng cuối không có newline.

### Mức C — Thống kê nâng cao bằng Streams

- Thống kê theo `LocalDate` và `service`.
- Tìm **top N services** với tie-breaker theo tên service.
- Tính tỷ lệ `ERROR` trên tổng số events; tránh chia cho 0.
- Thêm một summary dạng JSON **được escape đúng** bằng thư viện có chuẩn hoặc tự giới hạn dữ liệu output; không nối JSON từ untrusted message mà không escape.
- JDK 24 có **Stream Gatherers (JEP 485) đã chuẩn**, có thể thử `Gatherers.windowFixed(5)` để nhóm records thành batches; không cần preview cho Gatherers. Đây là **phần mở rộng tùy chọn**, không bắt buộc cho CLI chính.

### Mức D — HTTP và bảo mật

- Chuyển từ `BodyHandlers.ofString` sang xử lý body theo stream với **giới hạn bytes khi đọc**.
- Giới hạn host/port hoặc có allowlist endpoints nếu tiện ích được gọi từ một dịch vụ web.
- Bảo đảm redirects không vô tình cho phép truy cập localhost, cloud metadata hoặc mạng nội bộ.
- Bổ sung authentication thích hợp và tuyệt đối không log tokens/passwords.
- Cấu hình retry có backoff, không retry vô hạn và không nhân đôi kết quả.
- Ghi timestamps và response metadata không nhạy cảm, không dump nguyên dữ liệu production.

### Mức E — Chuyển thành ứng dụng bảo trì dài hạn

- Tách `Event`, `Report`, parser, CLI, HTTP reader thành classes/package riêng.
- Đưa logic thống kê thành **unit-testable pure functions**.
- Dùng `module-info.java` nếu thật sự cần đóng gói named module, khai báo `requires java.net.http;` theo chuẩn JPMS.
- Chọn JDK được duy trì, lock phiên bản Java toolchain trong CI.
- Build runtime image bằng `jlink` với những modules và locale data cần thiết.
- Dùng `jdeps --jdk-internals`, `jdeprscan` để kiểm tra dependencies trước migration; chạy integration tests trên target runtime.

## 13. Bài tập tự đánh giá và đáp án định hướng

**Câu 1.** Vì sao chương trình không cần `import java.util.List;` nhưng lại cần `import module java.net.http;`?

*Định hướng:* simple source file tự import module `java.base`; `HttpClient` nằm trong module `java.net.http`, ngoài `java.base`.

**Câu 2.** Vì sao `--enable-preview` cần trên JDK 24 nhưng không cần cho hai tính năng này từ JDK 25?

*Định hướng:* JEP 495/494 là preview trong JDK 24; JEP 512/511 chuẩn hóa ở JDK 25.

**Câu 3.** Khi gọi `java --enable-preview --source 24 EventReport.java --file events.txt`, phần nào là VM/launcher options và phần nào là chương trình nhận?

*Định hướng:* options trước `EventReport.java` do Java launcher xử lý; `--file events.txt` sau tên tệp đi vào `main(String[] args)`.

**Câu 4.** Tại sao `println("...")` theo kiểu JDK 24 không được khuyến nghị trong code dự định biên dịch lại JDK 25?

*Định hướng:* JDK 25 dời IO và bỏ auto-import static methods; dùng `System.out.println` hoặc `IO.println` phù hợp.

**Câu 5.** Khi có một dòng `2026-02-30|INFO|billing|test`, tại sao không nên tự sửa thành ngày cuối tháng?

*Định hướng:* `LocalDate.parse` phát hiện ngày không tồn tại; tự điều chỉnh mà không có business rule sẽ che dữ liệu sai.

**Câu 6.** Tại sao `TreeMap` tốt hơn `HashMap` khi cần output so sánh trong CI?

*Định hướng:* key order ổn định, giảm kết quả không xác định.

**Câu 7.** Tại sao `record Event(...)` trong tệp không phải thêm một class công khai?

*Định hướng:* đây là member record của implicitly declared class; một simple source file vẫn có một entry point.

**Câu 8.** Tại sao `--url` chỉ chấp nhận HTTPS và không theo redirects, nhưng vẫn chưa đủ an toàn để làm backend URL fetcher?

*Định hướng:* dữ liệu remote, SSRF, DNS rebinding, giới hạn memory trước/trong download và network permissions cần kiểm soát riêng.

**Câu 9.** Nếu `java EventReport.java ...` chạy được trên JDK 25 nhưng class file build preview trên JDK 24 không chạy, nguyên nhân có thể là gì?

*Định hướng:* preview class file và VM release compatibility; phải biên dịch lại nguồn trên JDK mới.

**Câu 10.** Khi chuyển thành ứng dụng module JPMS, vì sao `import module java.net.http;` và `requires java.net.http;` không phải một?

*Định hướng:* import giải quyết tên trong source; requires khai báo module dependencies/readability trong named module.

## 14. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `... is a preview feature and is disabled by default` | Chạy/buid JDK 24 thiếu `--enable-preview` | Dùng cả `--enable-preview` và source/release 24 |
| `invalid flag: --release` khi chạy `java` | Nhầm option compiler và launcher | `java --source 24`; `javac --release 24` |
| `release version 24 not supported` | Đang dùng JDK cũ | Kiểm tra `java --version` và `javac --version` |
| `cannot find symbol: HttpClient` | Bỏ `import module java.net.http;` hoặc thiếu module | Thêm module import, xác minh full JDK/custom image |
| `import module ... is a preview feature` | Chưa bật preview khi dùng JDK 24 | Bật đúng flags, không dùng `--add-opens` |
| `cannot find symbol: println` trên JDK 25 | Dựa vào implicit IO static imports cũ | `System.out.println` hoặc `IO.println` |
| `NoSuchFileException` | Đường dẫn tương đối sai | Kiểm tra current working directory/file |
| `Invalid value for ...`, exit 3 | Dữ liệu log sai | Sửa file, không bỏ qua lỗi |
| HTTP status khác 200 | Endpoint lỗi hoặc auth/redirect | Kiểm tra HTTP status; giữ HTTPS/trusted host |
| `OutOfMemoryError` khi đọc URL lớn | Toàn body được tải vào memory | Stream body có size cap thật |
| Output level thứ tự thay đổi | Dùng unordered map | Dùng `TreeMap` hoặc sort keys |
| Lỗi import `List`/`Label` ambiguous | Module imports trùng simple names | Explicit single-type import hoặc fully qualified |
| Dùng `--enable-preview` từ JDK 25 để chạy class build JDK 24 | Preview class file gắn Java major | Recompile bằng JDK mục tiêu |
| Chương trình không xuất màu console đúng | Charset/terminal không như dự kiến | Dùng UTF-8 rõ ràng, kiểm tra terminal/CI |
| Bật runtime JEP khác như Structured Concurrency | Các API đó còn preview tùy JDK | Không nhầm với JEP 511/512 đã chuẩn hóa |

## 15. Rubric đánh giá sản phẩm thực hành

| Hạng mục | Điểm | Tiêu chí |
| --- | ---: | --- |
| Cú pháp Java 24 | 20 | Một simple source file, `void main(String[] args)`, chạy được với preview flags |
| Module imports | 15 | `import module java.net.http;` và thực sự sử dụng `HttpClient` |
| I/O / validation | 20 | File UTF-8, kiểm tra ngày/level/service/message, báo số dòng sai |
| Thống kê đúng | 15 | Count totals + per-level/per-service đúng, output ổn định |
| CLI/exit status | 10 | `--help`, exit 0/2/3 theo đặc tả |
| An toàn và lỗi | 10 | HTTP chỉ HTTPS, no redirect; có timeout; giải thích giới hạn body size |
| Tương thích JDK mới | 10 | Recompile JDK 25+ không preview, không dựa vào `java.io.IO` cũ |
| **Tổng** | **100** | Mục tiêu chất lượng của bài tập |

Người học chưa có HTTPS endpoint riêng **không nên bị buộc phải gọi một website ngẫu nhiên** để hoàn thành. Có thể review nhánh `--url` về mặt cú pháp và chạy các bài test file/CLI; sau đó kiểm thử HTTPS ở một môi trường sandbox được tổ chức cung cấp.

## 16. Kết luận về cách dùng những tính năng này hiện nay

- **Simple source/compact source** rất thích hợp **script một tệp, bài giảng, công cụ nhỏ, thử nghiệm API và tác vụ ngắn**.
- **Module import** giúp giảm số imports khi một module export nhiều packages; **không có nghĩa là chương trình trở thành named module**.
- Trên **JDK 24**, hai tính năng vẫn là **preview**; muốn học đúng version phải bật `--enable-preview` trên cả compile và runtime.
- Trên **JDK 25/26/27**, cả hai đã **chuẩn hóa**, có thể dùng mà không cần preview chỉ vì các cú pháp này.
- Sự khác nhau về **`java.io.IO` của JDK 24** và **`java.lang.IO` của JDK 25+** là ví dụ quan trọng rằng mã preview cũ có thể cần sửa khi feature được hoàn thiện.
- Không cần làm mọi ứng dụng Java thành một-file CLI; khi quy mô tăng, tách classes, tests, dependencies và chọn build tool/JDK được bảo trì.
- Các thành phần khác trong module Java 24 (Stream Gatherers, Class-File API, virtual threads, AOT, ML-KEM) là các mảng độc lập; nên thêm khi giải quyết **nhu cầu thực tế**, không ghép vào một console tool chỉ để dùng nhiều JEP.

## 17. Nguồn chính thức để kiểm tra theo phiên bản

1. [OpenJDK JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): thay đổi ở JDK 24, implicit class, instance main và automatic imports.
2. [OpenJDK JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): cú pháp `import module M;` và semantics/import ambiguities.
3. [Oracle JDK 24 — Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): `void main`, implicit `java.base`, static methods của `java.io.IO`.
4. [Oracle JDK 24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html): cách dùng, class name conflicts và quan hệ với module exports.
5. [Oracle JDK 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): `javac --enable-preview --release 24` và `java --enable-preview`.
6. [Oracle JDK 24 — The java Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): source-file mode, thứ tự options và program arguments, `--source`.
7. [OpenJDK JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): final từ JDK 25.
8. [OpenJDK JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): final từ JDK 25, đổi vị trí và import semantics của `IO`.
9. [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): xác nhận standard JEP 511/512 và bỏ automatic static import IO.
10. [Oracle JDK 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): hướng dẫn chuẩn dành cho JDK 25+.
11. [Oracle JDK 24 — HttpClient API](https://docs.oracle.com/en/java/javase/24/docs/api/java.net.http/java/net/http/HttpClient.html): thời gian chờ, redirect policy và HTTP client.
12. [Oracle JDK 24 — Files API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/nio/file/Files.html) và [LocalDate API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/LocalDate.html): I/O UTF-8 và kiểm tra ngày.
13. [OpenJDK JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): API Stream Gatherers đã final trong JDK 24, dành cho bài nâng cao tùy chọn.

**Ghi nhớ:** bài này minh họa **hai cú pháp preview cụ thể của JDK 24**, nhưng cách lập trình **vẫn còn áp dụng hiện nay** vì chúng đã được chuẩn hóa ở JDK 25. `EventReport.java` vừa kiểm thử được implicit class/instance main và module import `java.net.http`, vừa có giá trị thực tế: đọc dữ liệu, validate, tổng hợp bằng streams, xử lý lỗi và xuất exit codes để dùng trong CI. Hãy dùng **JDK 24 + `--enable-preview`** khi học đúng release, và **biên dịch lại bằng JDK 25+ không preview** khi làm ứng dụng mới; đặc biệt không dựa vào automatic static `println` của `java.io.IO` đã thay đổi.
