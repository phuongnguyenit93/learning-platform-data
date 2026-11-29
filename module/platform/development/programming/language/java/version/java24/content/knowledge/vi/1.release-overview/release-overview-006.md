# Cách đọc đặc tả, Javadoc và release notes đúng phiên bản Java 24

## Mục tiêu và phạm vi

Khi tìm hiểu một API hoặc thay đổi hành vi của Java, câu hỏi đầu tiên không phải là “Java có hỗ trợ tính năng này không?” mà là **“Tính năng này được đặc tả, cung cấp và hỗ trợ như thế nào trên đúng phiên bản đang sử dụng?”**. Một đoạn mã được viết theo Javadoc của JDK mới hơn có thể không biên dịch trên JDK 24; ngược lại, một ví dụ *preview* của JDK 24 có thể đã đổi cú pháp hoặc API ở bản sau.

Bài học này hướng dẫn tra cứu **Java SE 24 / JDK 24**, phát hành ngày **18/03/2025**, để đánh giá các khả năng như Stream Gatherers, Class-File API, cải tiến virtual threads, AOT và mật mã hậu lượng tử. Java 24 là một mốc phát hành để đối chiếu kỹ thuật, **không phải bản Java LTS**. Khi chọn JDK cho hệ thống đang vận hành, cần kiểm tra riêng phiên bản hiện được nhà cung cấp hỗ trợ và chính sách cập nhật bảo mật; đừng coi tài liệu Java 24 là tình trạng mới nhất của mọi tính năng ở thời điểm đọc.

Sau bài học, bạn có thể:

1. Chọn đúng nguồn cho câu hỏi về **cú pháp**, **bytecode/JVM**, **hợp đồng API**, **thay đổi phát hành** hoặc **lỗi đã sửa**.
2. Phân biệt tính năng **final/standard**, **preview**, **incubator** và **experimental** của riêng JDK 24.
3. Đọc `@since`, mô tả phương thức, điều kiện ngoại lệ, trạng thái deprecated/preview và ghi chú tương thích trong tài liệu đúng phiên bản.
4. Chuyển kết quả tra cứu thành quyết định biên dịch, kiểm thử và nâng cấp có thể kiểm chứng.

## 1. Bản đồ nguồn tài liệu: mỗi nguồn trả lời một loại câu hỏi

| Nguồn | Dùng để kết luận điều gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| **Java Language Specification (JLS) 24** | Ngữ pháp, hệ kiểu, quy tắc biên dịch, biểu thức, câu lệnh, phạm vi biến và các đặc điểm ngôn ngữ Java 24 | Không phải danh mục phương thức thư viện hoặc danh sách lỗi đã sửa trong một bản cập nhật JDK |
| **Java Virtual Machine Specification (JVMS) 24** | Định dạng `.class`, bytecode, liên kết, nạp/khởi tạo lớp và các quy tắc của máy ảo | Không mô tả đầy đủ các lựa chọn tối ưu hóa của một bản HotSpot cụ thể |
| **Java SE 24 & JDK 24 API Specification (Javadoc)** | Module, package, class, method, chữ ký, tham số, ngoại lệ, hợp đồng API và mức độ sẵn có ở JDK 24 | API trong module `jdk.*` có thể phụ thuộc JDK; không phải mọi triển khai Java SE đều cung cấp chúng |
| **JDK 24 Tool Specifications** | Cách dùng `javac`, `java`, `javadoc`, `jdeps`, `jlink` và các tùy chọn tương ứng với JDK 24 | Tùy chọn của tool ở phiên bản mới hơn có thể khác; phải đối chiếu tool đang thực sự chạy |
| **JDK 24 Release Notes và Migration Guide** | Thay đổi thực tế của bản phát hành: tính năng thêm/xóa, deprecated, thay đổi hành vi, lỗi/giới hạn đã biết, lưu ý tương thích | Release notes của **24 GA** và **24.0.x** có phạm vi khác nhau; thông báo của một nhà cung cấp không mặc nhiên áp dụng cho mọi bản phân phối |
| **OpenJDK JEP** | Động cơ, mục tiêu, thiết kế và trạng thái của tính năng được đưa vào một đợt phát hành | JEP giúp giải thích thiết kế nhưng không thay thế văn bản đặc tả hoặc Javadoc cuối cùng của đúng phiên bản |

**Các điểm vào chính thức, có gắn phiên bản:**

- [Trang tổng hợp tài liệu JDK 24](https://docs.oracle.com/en/java/javase/24/) và [chỉ mục Java SE/JDK 24 specifications](https://docs.oracle.com/en/java/javase/24/docs/specs/index.html).
- [JLS, Java SE 24 Edition](https://docs.oracle.com/javase/specs/jls/se24/html/index.html) và [JVMS, Java SE 24 Edition](https://docs.oracle.com/javase/specs/jvms/se24/html/index.html).
- [API Specification Java SE 24 & JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/index.html).
- [JDK 24 Release Notes (bản phát hành đầu)](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [danh sách ghi chú các bản cập nhật 24.0.x](https://www.oracle.com/java/technologies/javase/24u-relnotes.html) và [Migration Guide JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/index.html).
- [Danh sách tính năng OpenJDK 24](https://openjdk.org/projects/jdk/24/).

> **Quy tắc tra cứu:** Khi hỏi “Java 24 quy định thế nào?”, ưu tiên đường dẫn có `se24` hoặc `/java/javase/24/`. Đường dẫn `/java/javase/25/`, `/26/`, `/27/` hay `latest` hữu ích để **so sánh quá trình phát triển**, nhưng không là chứng cứ cho tính năng có mặt trong Java 24.

## 2. Khóa phiên bản trước khi đọc và thử mã

Ba khái niệm thường bị gộp làm một:

- **Java SE 24**: phiên bản của nền tảng và đặc tả chuẩn (JSR 399).
- **JDK 24**: bộ công cụ và triển khai cụ thể của Java SE 24, gồm trình biên dịch, runtime và các API đặc thù JDK.
- **Bản cập nhật JDK 24.0.x**: vẫn tuân theo Java SE 24 nhưng có thể mang sửa lỗi, cập nhật bảo mật, dữ liệu múi giờ và thay đổi triển khai. Ví dụ, Oracle JDK **24.0.2** được phát hành ngày **15/07/2025**; ghi chú của bản này không đồng nghĩa với toàn bộ thay đổi đã có từ 24 GA.

Kiểm tra công cụ trong terminal đang dùng:

```bash
java --version
javac --version
```

Đặc biệt trong máy có nhiều JDK, `java` và `javac` có thể trỏ đến hai bộ cài khác nhau. Cần kiểm tra cấu hình IDE, `JAVA_HOME`, đường dẫn executable và JDK của CI trước khi kết luận lỗi là do mã nguồn.

Đối với mã **không dùng preview**, khi biên dịch bằng JDK 24, có thể dùng:

```bash
javac --release 24 Example.java
```

`--release 24` yêu cầu trình biên dịch kiểm tra cú pháp, mục tiêu class file và các API được tài liệu hóa của Java 24. Nó khác việc chỉ đặt `--source 24`/`--target 24`: hai tùy chọn đó tự thân không đảm bảo mã chỉ tham chiếu các API có trong Java 24 nếu dùng một JDK mới hơn. Một `javac` mới hơn chỉ hỗ trợ các giá trị `--release` được liệt kê trong chính `javac --help`; tính năng *preview của bản cũ* không thể được giữ nguyên đơn giản bằng cách thêm `--release 24` trên JDK mới.

Đối với mã **dùng preview của Java 24**, phải dùng **JDK 24** và bật preview ở cả bước biên dịch lẫn chạy:

```bash
javac --enable-preview --release 24 Example.java
java --enable-preview Example
```

Tùy chọn này chỉ là cơ chế thử nghiệm dành cho đúng đợt phát hành, không biến preview thành API ổn định. [Tài liệu hướng dẫn Preview Features của JDK 24](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) nhấn mạnh mã preview của một bản phát hành có thể không biên dịch hoặc chạy nguyên vẹn ở bản khác.

## 3. Đọc JLS, JVMS và Javadoc theo thứ tự hợp lý

### 3.1. Khi câu hỏi liên quan tới ngôn ngữ: mở JLS 24

Ví dụ, muốn biết **khai báo `import module`** có hợp lệ trên Java 24 không, cần kiểm tra phần *Preview Features* và quy tắc khai báo `import` trong JLS 24. Nếu ví dụ trong bài viết về Java 25 chạy không cần cờ preview, điều đó **không chứng minh** Java 24 cũng vậy: `import module` còn là *second preview* ở Java 24 (JEP 494), sau đó mới thành tính năng vĩnh viễn ở Java 25 (JEP 511).

Tương tự, với `instanceof`/`switch` và kiểu nguyên thủy, phải xem đúng quy tắc JLS 24 cùng JEP 488 (*Second Preview*), không áp dụng nhầm quy tắc hoặc trạng thái của bản phát hành sau.

### 3.2. Khi câu hỏi liên quan tới class file và JVM: mở JVMS 24

Ví dụ, class file do `javac --release 24` tạo ra có **major version 68**. Đó là thông tin thuộc định dạng class file trong JVMS 24, không cần suy ra từ API `ClassFile`. Lệnh kiểm tra thực tế:

```bash
javap -verbose Example.class
```

Tìm dòng `major version: 68`. Nếu chạy class file đó trên JVM cũ hơn và gặp `UnsupportedClassVersionError`, hãy đối chiếu phiên bản class file với phiên bản JVM đích; việc sửa `JAVA_HOME` trong một shell không tự đổi runtime của server đang triển khai.

### 3.3. Khi câu hỏi liên quan tới hợp đồng thư viện: mở Javadoc 24

Lộ trình tra cứu trên [API Specification Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/index.html):

1. Tìm **module → package → class/interface → method**. Xác nhận tên đầy đủ để tránh nhầm type trùng tên hoặc module không có trong runtime mục tiêu.
2. Đọc **chữ ký**, type parameter, các điều kiện `Parameters`, `Returns` và đặc biệt `Throws`; chỉ xem tên phương thức không đủ để hiểu hợp đồng.
3. Đọc `Since`, `Deprecated`, `API Note`, `Implementation Requirements` hoặc `Implementation Note` nếu có. `Since: 24` nói rằng phần tử xuất hiện từ bản 24; **không** có nghĩa toàn bộ class chứa nó đều mới, cũng không tự khẳng định phần tử là preview.
4. Kiểm tra trạng thái trong các trang chỉ mục [New API](https://docs.oracle.com/en/java/javase/24/docs/api/new-list.html), [Preview API](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html), [Deprecated API](https://docs.oracle.com/en/java/javase/24/docs/api/deprecated-list.html) và [Restricted Methods](https://docs.oracle.com/en/java/javase/24/docs/api/restricted-list.html).
5. Nếu phần tử thuộc module `jdk.*`, xác nhận runtime đích có module đó; API của JDK không mặc nhiên là API chuẩn Java SE. Nếu thấy thông báo incubator/preview, ghi rõ giới hạn này trong quyết định kỹ thuật.

Đừng nhầm **hợp đồng API** với chi tiết cài đặt. `API Note` thường giải thích cách sử dụng; `Implementation Requirements` nêu yêu cầu đối với triển khai; `Implementation Note` thường giải thích cách triển khai cụ thể. Thông tin từ code hoặc một bản OpenJDK cụ thể không thay cho cam kết công khai trong Javadoc.

**Ví dụ xác thực API Java 24:**

- [`java.util.stream.Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) có `Since: 24`. `windowFixed(int)` nêu rõ cửa sổ cuối có thể ít phần tử hơn kích thước yêu cầu và `windowSize < 1` gây `IllegalArgumentException`.
- [`java.lang.classfile.ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) cũng có `Since: 24`, cung cấp cách phân tích, sinh và biến đổi class file. Đây là **Class-File API chuẩn hóa**, khác với chính **định dạng `.class`** được quy định trong JVMS.
- [`java.lang.ScopedValue`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html) hiện diện trong tài liệu Java 24 nhưng được đánh dấu **PREVIEW**. Có trong Javadoc không đồng nghĩa đã ổn định để dùng không điều kiện.

## 4. Phân loại tính năng của **đúng JDK 24**

| Khả năng | Trạng thái tại JDK 24 | Nguồn nên đọc trước | Hệ quả triển khai |
| --- | --- | --- | --- |
| **Stream Gatherers** (JEP 485) | **Final/standard** | `Stream.gather`, `Gatherer`, `Gatherers` trong Javadoc 24 | Dùng API chuẩn, không cần `--enable-preview`; kiểm tra logic stateful, thứ tự và tiêu thụ bộ nhớ |
| **Class-File API** (JEP 484) | **Final/standard** | `java.lang.classfile` Javadoc 24 | Có thể xử lý bytecode bằng API chính thức từ Java 24; vẫn cần kiểm tra phiên bản class file đầu vào/đầu ra |
| **Synchronize Virtual Threads without Pinning** (JEP 491) | **Thay đổi runtime chính thức** | JEP và release notes JDK 24 | Việc chờ khóa `synchronized` không còn ghim carrier thread như trước; vẫn cần đo tải và kiểm tra các nguyên nhân chặn/pinning khác |
| **AOT Class Loading & Linking** (JEP 483) | **Khả năng runtime chính thức** | JEP và tài liệu VM/JDK 24 | Xem điều kiện tạo/sử dụng cache AOT và đo tác động khởi động; không phải cú pháp Java mới |
| **ML-KEM / ML-DSA** (JEP 496/497) | **Các triển khai thuật toán mật mã được bổ sung chính thức** | Security Guide, Javadoc liên quan và release notes 24 | Có thêm nền tảng cho đóng gói khóa/chữ ký hậu lượng tử; vẫn phải đánh giá giao thức, tương thích hệ thống và nhà cung cấp |
| **KDF API** (JEP 478) | **Preview** | `javax.crypto.KDF` ở Preview API list | Không coi API Java 24 này là hợp đồng ổn định khi đóng gói sản phẩm |
| **Scoped Values** (JEP 487) | **Fourth Preview** | `ScopedValue`, Preview API list | Ví dụ của Java 24 có thể khác Java 25+, cần đọc lại đúng bản đích |
| **Structured Concurrency** (JEP 499) | **Fourth Preview** | `StructuredTaskScope`, Preview API list | API thử nghiệm có thể thay đổi chữ ký/hành vi giữa các lần preview |
| **Module Import Declarations** (JEP 494), **Flexible Constructor Bodies** (JEP 492), **Simple Source Files and Instance Main Methods** (JEP 495), **Primitive Types in Patterns / `instanceof` / `switch`** (JEP 488) | **Preview ngôn ngữ** | JLS 24 và các JEP tương ứng | Dùng `--enable-preview`; không sao chép nguyên cú pháp từ tài liệu của bản sau |
| **Vector API** (JEP 489) | **Ninth Incubator** | Module `jdk.incubator.vector` trong Javadoc 24 | Cần nạp module incubator và chấp nhận khả năng API bị thay đổi/loại bỏ trong tương lai |

**Đừng đồng nhất các nhãn:**

- **Final/standard**: phần tính năng/API đã hoàn tất quy trình chuẩn hóa cho phiên bản đó; vẫn phải đối chiếu phạm vi Java SE hay JDK.
- **Preview**: có để thử và lấy phản hồi, phải bật preview nếu sử dụng tính năng tương ứng; không có cam kết tương thích giữa các lần preview.
- **Incubator**: API/module đang được ươm tạo, chẳng hạn `jdk.incubator.vector`; không được hiểu là API Java SE chính thức.
- **Experimental**: cơ chế thử nghiệm của triển khai (ví dụ tùy chọn GC/runtime), có thể yêu cầu cờ VM riêng; không thể suy ra cách bật từ quy tắc preview của ngôn ngữ.

**Đối chiếu trạng thái với bản mới hơn:** Java 25 đã chuẩn hóa *Scoped Values* (JEP 506), *KDF API* (JEP 510), *Module Import Declarations* (JEP 511), *Compact Source Files and Instance Main Methods* (JEP 512) và *Flexible Constructor Bodies* (JEP 513). Đây là thay đổi **sau Java 24**; không dùng trạng thái final của Java 25 để mô tả lại Java 24. Khi lập kế hoạch lên bản mới hơn, mở tài liệu Javadoc/JLS và JEP của **bản đích** để kiểm tra lại chữ ký, cú pháp và giới hạn.

## 5. Đọc release notes như một tài liệu về tác động nâng cấp

Javadoc trả lời “phương thức này phải hoạt động ra sao?”. Release notes bổ sung “**điều gì thay đổi khi chạy JDK này?**”. Đặc biệt với JDK 24, hãy đọc lần lượt:

1. **JDK 24 GA Release Notes** để xác định các mục *Major New Functionality*, *New Features*, *Removed Features and Options*, *Deprecated Features and Options*, *Known Issues* và *Other Notes*.
2. **JDK 24 Migration Guide** khi chuyển từ bản trước: xem tác động đến môi trường chạy, thư viện phụ thuộc, toolchain, GC, JNI và cảnh báo về API nội bộ.
3. **Release notes của chính bản vá đang triển khai**, ví dụ `24.0.2` nếu runtime thật là `24.0.2`, để tìm thay đổi bảo mật, dữ liệu time zone và lỗi đã sửa; ghi thêm nhà cung cấp JDK/build.
4. **JEP gốc** nếu cần mục tiêu thiết kế hoặc ranh giới tính năng; kiểm chứng kết luận thực tế bằng API specification và release notes cuối cùng.

Đánh giá thay đổi theo ba hướng tương thích được dùng trong tài liệu di trú JDK:

| Dạng tương thích | Câu hỏi kiểm tra | Ví dụ cách xác minh |
| --- | --- | --- |
| **Source** | Mã cũ còn biên dịch được không? | Build trên JDK 24, xem lỗi cú pháp, API bị xóa hoặc cảnh báo deprecation/preview |
| **Binary** | `.class`/JAR đã biên dịch có liên kết được không? | Chạy kiểm thử trên runtime đích, xem `NoSuchMethodError`, `UnsupportedClassVersionError`, thay đổi module hoặc phụ thuộc |
| **Behavioral** | Mã vẫn chạy nhưng kết quả, hiệu năng, bảo mật hoặc tài nguyên có đổi không? | Regression/integration test, benchmark có điều kiện đo cố định, kiểm tra thời gian khởi động, đồng thời, GC, time zone, thuật toán bảo mật |

Một số ví dụ đọc đúng phạm vi:

- **JEP 491:** Release notes cho biết `synchronized` tương tác tốt hơn với virtual threads trên JDK 24. Đây là thay đổi hành vi runtime cần kiểm tra dưới tải; không có API mới nào bắt buộc người dùng phải import để hưởng lợi.
- **JEP 483:** AOT cần quy trình và cấu hình JVM phù hợp. Chỉ thấy “Ahead-of-Time” trong danh sách tính năng chưa đủ để kết luận ứng dụng đã bật AOT hoặc khởi động nhanh hơn.
- **JEP 496/497:** “Được bổ sung thuật toán hậu lượng tử” không có nghĩa ứng dụng TLS/PKI hoặc giao thức liên quan tự chuyển sang ML-KEM/ML-DSA. Cần xác minh nhà cung cấp, thuật toán được yêu cầu và khả năng tương tác hai đầu.
- **JEP 486:** Security Manager bị vô hiệu hóa vĩnh viễn ở JDK 24. Nếu hệ thống cũ còn dựa vào Security Manager, phải tìm hướng thay thế kiến trúc bảo mật, thay vì tiếp tục áp dụng hướng dẫn bật nó từ những JDK trước.

## 6. Hai ví dụ thao tác theo tài liệu Java 24

### Ví dụ A — Tìm API chuẩn và chạy Stream Gatherers

**Câu hỏi:** Có thể chia một stream thành nhóm 2 phần tử trên Java 24, không cần thư viện ngoài và không bật preview không?

**Cách kiểm chứng:** Mở Javadoc Java 24 của `Gatherers.windowFixed(int)`; xác nhận `Since: 24`, mô tả cửa sổ cuối và trạng thái không phải Preview API. Sau đó thử:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GathererDemo {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println(windows);
    }
}
```

Biên dịch/chạy bằng JDK 24:

```bash
javac --release 24 GathererDemo.java
java GathererDemo
```

Kết quả mong đợi:

```text
[[1, 2], [3, 4], [5]]
```

Nếu lỗi `cannot find symbol: Gatherers`, kiểm tra **JDK của trình biên dịch** và `--release` thực tế trước khi tìm cách thay API. `Gatherers` là API chuẩn **từ 24**, nên không có trên một biên dịch mục tiêu thấp hơn 24.

### Ví dụ B — Tính năng preview cần đúng phiên bản

**Câu hỏi:** Vì sao ví dụ `import module java.base` biên dịch ở môi trường Java 25 nhưng gặp lỗi ở project Java 24?

JEP 494 đưa khai báo import module vào **second preview** trong Java 24. Ví dụ này minh họa tính năng thử nghiệm của **Java 24**:

```java
import module java.base;

class ModuleImportDemo {
    public static void main(String[] args) {
        List<String> labels = List.of("Java", "24");
        System.out.println(labels);
    }
}
```

Biên dịch và chạy **trên JDK 24**:

```bash
javac --enable-preview --release 24 ModuleImportDemo.java
java --enable-preview ModuleImportDemo
```

Trên Java 25, tính năng này đã trở thành chính thức (JEP 511), nhưng điều đó không thay đổi điều kiện của JDK 24. Ngược lại, với các preview có API tiếp tục thay đổi qua nhiều phiên bản như Structured Concurrency, **không** tự giả định đoạn code của JDK 24 vẫn tương thích trên JDK mới.

## 7. Quy trình tra cứu và ghi lại bằng chứng cho một quyết định kỹ thuật

Giả sử nhóm cân nhắc dùng Class-File API trong công cụ phân tích `.class`. Có thể tạo một “phiếu quyết định” ngắn:

| Câu hỏi | Thông tin cần lưu |
| --- | --- |
| Chạy trên phiên bản nào? | Ví dụ: `javac 24`, runtime `24.0.2+...`, nhà cung cấp và HĐH thực tế |
| Tính năng được phát hành khi nào? | `ClassFile`: `Since: 24` trên Javadoc Java 24; tham chiếu JEP 484 |
| Ổn định ở đích này chưa? | Class-File API là API chính thức ở JDK 24; phân biệt với các API preview khác |
| Hợp đồng kỹ thuật cần tuân theo? | Link tới class/method cụ thể, ngoại lệ, input/output, giới hạn đọc/ghi bytecode |
| Rủi ro vận hành/nâng cấp? | Major version class file; class file từ JDK mới có thể có cấu trúc/phiên bản mà runtime cũ không hỗ trợ; kiểm thử trên dữ liệu thực |
| Bằng chứng kiểm thử? | Lệnh build, bộ test phân tích/biến đổi bytecode, các phiên bản JDK nguồn và đích, kết quả CI |

Checklist tái sử dụng:

- [ ] Xác minh `java --version`, `javac --version`, phiên bản JDK trong IDE/CI và **runtime triển khai**.
- [ ] Dùng URL tài liệu **`se24`/`/24/`** để xác nhận cú pháp, API và trạng thái tính năng ở Java 24.
- [ ] Phân biệt Java SE API, JDK-specific API, preview, incubator và experimental; kiểm tra module/tùy chọn cần thiết.
- [ ] Đọc đầy đủ `Since`, `Throws`, deprecation, Preview API và release notes của đúng bản vá JDK.
- [ ] Thực hiện kiểm thử source/binary/behavioral cho workload thực tế và thư viện phụ thuộc.
- [ ] Nếu chuyển lên JDK mới, mở **đặc tả và Javadoc bản đích** để đối chiếu trạng thái mới, thay vì giữ nguyên nhận định từ Java 24.

## Tài liệu tham khảo chính thức

1. [Java SE 24: JLS, JVMS và thông số JDK](https://docs.oracle.com/en/java/javase/24/docs/specs/index.html).
2. [Java SE 24 & JDK 24 API Specification](https://docs.oracle.com/en/java/javase/24/docs/api/index.html), cùng [Javadoc Help](https://docs.oracle.com/en/java/javase/24/docs/api/help-doc.html) và [New API List](https://docs.oracle.com/en/java/javase/24/docs/api/new-list.html).
3. [Java SE 24 Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) và [Preview API List](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html).
4. [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [JDK 24.0.x Release Notes](https://www.oracle.com/java/technologies/javase/24u-relnotes.html) và [JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/index.html).
5. [OpenJDK 24 Features](https://openjdk.org/projects/jdk/24/) và các JEP: [483 (AOT)](https://openjdk.org/jeps/483), [484 (Class-File API)](https://openjdk.org/jeps/484), [485 (Stream Gatherers)](https://openjdk.org/jeps/485), [491 (Virtual Threads)](https://openjdk.org/jeps/491), [496 (ML-KEM)](https://openjdk.org/jeps/496), [497 (ML-DSA)](https://openjdk.org/jeps/497).
6. [Java SE 25 Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) để **đối chiếu** các tính năng từng preview ở Java 24 đã trở thành chính thức về sau; không dùng để thay thế tài liệu Java 24.
