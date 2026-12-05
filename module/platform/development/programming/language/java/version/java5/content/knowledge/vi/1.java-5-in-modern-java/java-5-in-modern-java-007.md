# Tra cứu đặc tả ngôn ngữ và trạng thái API trên JDK đang sử dụng

## Mục tiêu học tập

Khi gặp một tính năng từng xuất hiện từ Java 5 như **generics, enum, annotation, enhanced for, autoboxing/unboxing, varargs**, hoặc một API như `EnumSet`, `ExecutorService`, `Future`, `ReentrantLock`, `AtomicInteger`, người lập trình cần trả lời được ba câu hỏi khác nhau:

1. **Ngôn ngữ quy định điều gì?** Cú pháp hợp lệ, quy tắc kiểu, chuyển đổi và đồng bộ bộ nhớ được định nghĩa ở đâu?
2. **Thư viện chuẩn của phiên bản đích cung cấp gì?** Lớp hoặc phương thức đó có tồn tại, có bị đánh dấu deprecated, dự kiến bị xóa hay không?
3. **Ứng dụng có thực sự tương thích với JDK/JRE sẽ chạy không?** Trình biên dịch đang sử dụng có kiểm tra đúng phiên bản Java cần hỗ trợ không?

Bài này là **phương pháp tự tra cứu và kiểm chứng bằng nguồn chính thức**. Các kỹ thuật Java 5 vẫn hữu ích trong Java hiện đại; trạng thái của **từng API và từng phương thức** phải được kiểm tra theo phiên bản JDK cụ thể. Không lấy phiên bản mới nhất của tài liệu để mặc nhiên kết luận ứng dụng đang chạy trên phiên bản đó.

## 1. Phân biệt nơi cần tìm câu trả lời

| Câu hỏi | Nguồn chính thức nên đọc | Cách kiểm chứng tiếp theo |
| --- | --- | --- |
| `List<String>` có ý nghĩa gì; vì sao generic bị type erasure? | **Java Language Specification (JLS)**, đặc biệt §4 và §5 | Biên dịch ví dụ, xem cảnh báo `unchecked`/`rawtypes` |
| `enum`, `@interface`, vòng lặp `for (T x : ...)`, `int...` hoạt động ra sao? | **JLS**: quy tắc ngôn ngữ và kiểm tra kiểu | `javac --release <N>` |
| Quan hệ `happens-before` của `volatile`, `synchronized` là gì? | **JLS §17** (Java Memory Model) | Đọc thêm hợp đồng bộ nhớ trong Javadoc của API đồng thời |
| `EnumSet`, `Future.get()`, `AtomicInteger.getAndIncrement()` có sẵn trên Java đích không? | **Java SE API Documentation (Javadoc)** đúng phiên bản | `javac --release <N>` và chạy thử trên JDK đích |
| API đã deprecated hoặc dự kiến bị loại bỏ chưa? | Javadoc từng phần tử, trang **Deprecated List**, tài liệu migration | `-Xlint:deprecation,removal`, `jdeprscan` |
| Mã đã biên dịch dùng API nội bộ của JDK không? | Tài liệu `jdeps` và API được xuất công khai | `jdeps --jdk-internals` |
| Hành vi bytecode/JVM có được bảo đảm không? | **Java Virtual Machine Specification (JVMS)** cùng phiên bản | `javap` và kiểm thử trên runtime đích |

**JLS** nói về quy tắc *ngôn ngữ Java*; **JVMS** nói về định dạng class file và hành vi máy ảo; **Javadoc** định nghĩa *hợp đồng API* của thư viện. Một đoạn mã có cú pháp hợp lệ theo JLS vẫn có thể lỗi khi gọi một phương thức chưa được bổ sung vào phiên bản Java mà sản phẩm hỗ trợ.

Các cổng tra cứu chính thức:

- [Danh mục Java SE Language/Virtual Machine Specifications](https://docs.oracle.com/javase/specs/) — chọn đúng bản Java SE.
- [Tài liệu Java SE theo phiên bản](https://docs.oracle.com/en/java/javase/) — API Documentation, công cụ JDK, migration guide và release notes.
- [OpenJDK JEP Index](https://openjdk.org/jeps/0) — theo dõi đề xuất, mốc phát hành và trạng thái preview/incubator; **không** dùng JEP thay cho đặc tả và Javadoc đã phát hành.

Tại thời điểm biên soạn (tháng 12/2026), cổng đặc tả đã có **Java SE 27**. Ví dụ liên kết trong bài trỏ đến bản 27 để minh họa cách đọc; khi làm dự án phải chọn đúng bản 17, 21, 25, 27… theo hệ thống thật. Không suy đoán phiên bản từ tên dự án.

## 2. Xác định JDK thực tế trước khi tra cứu

Chạy trong **chính terminal hoặc môi trường build** đang dùng cho dự án:

```sh
java --version
javac --version
```

Nếu nghi ngờ có nhiều JDK trong máy, kiểm tra đường dẫn chương trình. Trên Windows:

```powershell
where.exe java
where.exe javac
$env:JAVA_HOME
```

Trên Linux/macOS:

```sh
command -v java
command -v javac
echo "$JAVA_HOME"
```

Phân biệt ba giá trị quan trọng:

- **JDK biên dịch:** `javac` thực tế chạy từ thư mục nào?
- **JDK chạy:** tiến trình tại máy chủ, container hoặc CI/CD thực sự dùng Java phiên bản nào?
- **Phiên bản tối thiểu cần hỗ trợ:** ví dụ dự án build trên JDK 27 nhưng sản phẩm vẫn phải chạy được trên Java 17.

Ghi lại ba giá trị này trước khi kết luận tương thích. Nếu khác nhau, dùng **phiên bản tối thiểu cần hỗ trợ** làm mốc tra API và biên dịch tương thích, sau đó kiểm thử trên runtime mục tiêu.

Lưu ý: `java --version` là cú pháp của Java 9 trở lên; `java -version` cũng dùng được rộng rãi. Lệnh `javac --help` cho biết các phiên bản `--release` **thực sự được trình biên dịch hiện tại hỗ trợ**. Đừng mặc định một JDK hiện đại còn nhận `--release 5`.

## 3. Tìm quy định ngôn ngữ trong JLS

Mở [JLS Java SE 27](https://docs.oracle.com/javase/specs/jls/se27/html/index.html) hoặc chọn bản khác từ trang mục lục đặc tả. Dùng mục lục của chương, số mục (§) và liên kết “See Java Language Specification” trong Javadoc để đi tới đúng quy tắc.

| Chủ đề vẫn dùng trong Java hiện đại | Vị trí JLS tham khảo | Điều cần tìm |
| --- | --- | --- |
| **Generics, bounded type parameters, wildcard** | [§4.4–4.8](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html#jls-4.4), [§8.1.2](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.1.2) | Ràng buộc kiểu, parameterized types, **type erasure**, raw types |
| **Enum** | [§8.9](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.9) | Enum constant, constructor, kế thừa và giới hạn của enum |
| **Annotation** | [§9.6](https://docs.oracle.com/javase/specs/jls/se27/html/jls-9.html#jls-9.6) | Khai báo annotation; `@Target`, `@Retention`, `@Deprecated` |
| **Enhanced for** (for-each) | [§14.14.2](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.14.2) | Mở rộng vòng lặp trên mảng hoặc `Iterable` |
| **Autoboxing / unboxing** | [§5.1.7–5.1.8](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html#jls-5.1.7) | Chuyển đổi giữa primitive và wrapper; lỗi khi unbox `null` |
| **Varargs** | [§8.4.1](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.4.1), [§15.12.2.4](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.12.2.4) | Tham số độ dài biến đổi; chọn phương thức overload |
| **Java Memory Model** | [§17.4–17.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.4) | `happens-before`, nhìn thấy thay đổi giữa thread, ngữ nghĩa `final` |

Ví dụ về cách đọc *quy tắc* thay vì học theo kinh nghiệm:

```java
import java.util.ArrayList;
import java.util.List;

class GenericsCheck {
    static int total(List<Integer> numbers) {
        int sum = 0;
        for (int number : numbers) { // unboxing Integer -> int
            sum += number;
        }
        return sum;
    }

    public static void main(String[] args) {
        List<Integer> values = new ArrayList<>();
        values.add(1);  // boxing int -> Integer
        values.add(2);
        System.out.println(total(values)); // 3
    }
}
```

- Tra [JLS §4.6](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html#jls-4.6) để biết **type erasure** là gì; `List<Integer>` không đồng nghĩa với một kiểu runtime riêng chứa `Integer` trong mọi vị trí.
- Tra [JLS §14.14.2](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.14.2) để hiểu enhanced for xử lý `Iterable` ra sao.
- Tra [JLS §5.1.8](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html#jls-5.1.8) nếu thắc mắc vì sao một phần tử `null` có thể gây `NullPointerException` khi được unbox thành `int`.

**Quy tắc thực hành:** khi tranh luận “Java có cho phép thao tác này không?”, trích đúng **phiên bản JLS + số mục + đoạn quy tắc**, rồi kiểm chứng bằng ví dụ tối thiểu. Đừng dựa riêng vào một bài đăng hoặc câu trả lời được viết cho JDK khác.

## 4. Tra trạng thái API trong Javadoc của đúng JDK

Lấy một tình huống thường gặp: muốn dùng `EnumSet` để lưu các trạng thái dưới dạng enum và `AtomicInteger` để đếm an toàn giữa nhiều luồng.

1. Mở [Javadoc Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/index.html) hoặc Javadoc phiên bản đích.
2. Tìm đúng **tên đầy đủ**: `java.util.EnumSet` và `java.util.concurrent.atomic.AtomicInteger`.
3. Đọc **mô tả lớp**, điều kiện sử dụng, mục **Since**, thông tin deprecated nếu có và liên kết đến quy định JLS.
4. Kéo xuống **chính phương thức hoặc constructor cần dùng**: đọc parameter, return, throws, *Since*, *Deprecated*, “API Note”, “Implementation Requirements”, “Memory effects”/“Memory consistency effects”.
5. Nếu API đang deprecated hoặc mới xuất hiện, kiểm tra **Deprecated List** và ghi rõ hành vi thay thế ở phiên bản đích.

Ví dụ nguồn chính thức:

- [`EnumSet` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/EnumSet.html): *Since: 1.5*, tập hợp chuyên dụng cho một kiểu enum; có lưu ý riêng về đồng bộ khi nhiều thread cùng sửa.
- [`AtomicInteger` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): *Since: 1.5*, thao tác trên giá trị `int` theo ngữ nghĩa atomic; đọc hợp đồng **memory effects** của từng phương thức.
- [`ExecutorService` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): interface có từ **1.5** nhưng các thành viên bổ sung về sau có *Since* riêng.
- [`Future` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html): interface có từ Java 5; một số phương thức mặc định như `state()` chỉ có **Since: 19**.

Điểm dễ nhầm: **`Since: 1.5` ở mức lớp không có nghĩa mọi phương thức của lớp tồn tại từ Java 5**. Ví dụ `ExecutorService.close()` ghi *Since: 19* dù `ExecutorService` có từ 1.5. Nếu sản phẩm phải chạy Java 17, sử dụng `close()` chỉ vì thấy `ExecutorService` “Since: 1.5” là sai. Kiểm tra **thành viên cụ thể** và đối chiếu phiên bản tối thiểu.

Ngoài trạng thái API, phải đọc cả **hợp đồng hành vi**. Chẳng hạn Javadoc `ExecutorService` mô tả quan hệ *happens-before* giữa hành động trước khi submit task, hành động trong task và thời điểm nhận kết quả từ `Future.get()`. Đây là cơ sở để lập luận an toàn luồng, cùng với [JLS §17.4.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.4.5); không suy ra an toàn thread chỉ từ tên “concurrent”.

### Đọc đúng “Since”, “Deprecated” và “for removal”

| Dấu hiệu | Ý nghĩa chính xác | Hành động |
| --- | --- | --- |
| Có tên trong Javadoc bản đích, không có cảnh báo deprecated | API hiện được cung cấp và **không bị đánh dấu deprecated ở trang đang đọc** | Kiểm tra hợp đồng, thành viên và biên dịch với `--release` |
| `Since: 1.5` (hoặc phiên bản khác) | Phần tử được giới thiệu từ bản đó; **không** nói rằng nó vĩnh viễn tồn tại hoặc không thay đổi | So sánh với mức Java tối thiểu của dự án |
| `@Deprecated` / nhãn “Deprecated” | Không khuyến khích tiếp tục dùng; có thể vẫn biên dịch/chạy tại bản đang xem | Đọc lý do và API thay thế; lên kế hoạch chuyển đổi |
| `@Deprecated(forRemoval = true)` / “Deprecated, for removal” | Có ý định loại bỏ trong bản tương lai; **không** phải ngày xóa được bảo đảm | Ưu tiên thay thế và theo dõi release/migration notes |
| Không còn tên trong API docs của bản đích, hoặc release notes xác nhận đã xóa | Có thể không còn API trên bản đó | Kiểm tra tên/module, xác nhận bằng `--release` và migration guide |
| Preview hoặc incubating | API/tính năng chưa có cùng cam kết ổn định như phần đã chính thức | Xem hướng dẫn riêng, điều kiện bật và trạng thái theo đúng release |
| Tên trong namespace nội bộ của JDK, không thuộc API công khai được hỗ trợ | Không nên coi đó là hợp đồng tương thích giữa các release | Dùng `jdeps --jdk-internals` để phát hiện phụ thuộc |

**Hai chữ “since” không đồng nghĩa:**

- **`@since` trong Javadoc** → thời điểm một API được **giới thiệu**; trang hiện dưới nhãn **Since**.
- **`@Deprecated(since = "N")`** → thời điểm phần tử **bắt đầu bị deprecated**; thuộc tính `since` và `forRemoval` của annotation `@Deprecated` được thêm từ **Java 9**, dù chính annotation `@Deprecated` đã tồn tại từ Java 5.

Không suy ra API sắp bị xóa chỉ từ nhãn `Deprecated`; cũng không coi `forRemoval = false` là cam kết giữ API mãi mãi. Nguồn kiểm chứng là [Javadoc `@Deprecated`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Deprecated.html), [Deprecated List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html) và tài liệu migration của phiên bản liên quan.

## 5. Dùng công cụ JDK để xác minh

Tài liệu giúp hiểu **hợp đồng**, còn việc biên dịch và phân tích mã xác minh **dự án thật đang phụ thuộc vào gì**. Các lệnh dưới đây chạy với JDK đã xác định ở mục 2.

### 5.1. `javac --release`: kiểm tra ngôn ngữ, bytecode và API của phiên bản đích

Với một file `GenericsCheck.java` như ở mục 3, muốn ứng dụng hỗ trợ Java 17:

```sh
javac --release 17 -Xlint:unchecked,rawtypes,deprecation,removal,varargs -d out GenericsCheck.java
java -cp out GenericsCheck
```

Giải thích:

- `--release 17` buộc trình biên dịch áp dụng quy tắc ngôn ngữ, tạo class file và kiểm tra **API nền tảng** tương ứng Java 17. Đây là công cụ hữu ích khi build bằng JDK mới hơn bản Java cần triển khai.
- `-Xlint:unchecked,rawtypes` nhắc các chỗ generic dùng chưa an toàn; `-Xlint:varargs` giúp thấy cảnh báo liên quan khai báo varargs không an toàn khi phù hợp.
- `-Xlint:deprecation,removal` hiển thị việc gọi API bị deprecated hoặc deprecated for removal.
- `-d out` đặt các class file được biên dịch vào thư mục đầu ra; `java -cp out ...` chỉ là lần chạy kiểm tra trên **Java hiện đang được chọn**.

**Không** nhầm `-source` và `-target` riêng lẻ với `--release`: chỉ chọn cú pháp/class file **không đủ** bảo đảm API dùng thuộc phiên bản Java đích. Đồng thời, `--release` **không bảo đảm** thư viện bên thứ ba tương thích, cấu hình runtime đúng, hay ứng dụng chạy qua hết kiểm thử. Nếu `javac` báo phiên bản đích không được hỗ trợ, xem `javac --help` và chọn toolchain phù hợp; không tùy ý bỏ ràng buộc.

Nguồn: [Hướng dẫn `javac` Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html).

### 5.2. `jdeprscan`: quét mã đã biên dịch dùng API JDK bị deprecated

Khi đã có JAR hoặc thư mục chứa file `.class`:

```sh
jdeprscan application.jar
jdeprscan --for-removal application.jar
jdeprscan --list --for-removal
```

- Lệnh đầu tìm các tham chiếu tới API **Java SE** bị deprecated mà trình `jdeprscan` hiện tại nhận biết.
- `--for-removal` chỉ lọc các API được gắn cờ dự kiến loại bỏ; `--list` liệt kê API thuộc phạm vi quét, **không** quét file ứng dụng.
- Có thể dùng `--class-path` nếu JAR cần phụ thuộc ngoài; đường dẫn phân tách bằng `;` trên Windows và `:` trên Linux/macOS.
- Công cụ **không** báo API deprecated do thư viện bên thứ ba tự định nghĩa; nó cũng không thay thế phân tích source, kiểm thử runtime hay kiểm tra phần gọi bằng reflection.

Nguồn: [Hướng dẫn `jdeprscan` Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html).

### 5.3. `jdeps` và `javap`: xem phụ thuộc và chữ ký đã biên dịch

```sh
jdeps --jdk-internals application.jar
javap -public java.util.concurrent.atomic.AtomicInteger
```

- `jdeps --jdk-internals` tìm phụ thuộc bytecode vào **JDK internal APIs**, vốn không phải hợp đồng sử dụng public chuẩn; thêm classpath/module-path khi ứng dụng yêu cầu.
- `javap -public` liệt kê chữ ký thành viên công khai nhìn từ JDK hiện tại; có thể dùng `javap -v` khi cần khảo sát metadata class file sâu hơn.
- Hai công cụ **không** thay thế Javadoc: chữ ký không cho biết đầy đủ nghĩa của phương thức, tác động bộ nhớ hoặc lời khuyên thay thế.

Nguồn: [Hướng dẫn `jdeps` Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html).

## 6. Thực hành: quyết định một API Java 5 có dùng được trên Java 17 không

**Tình huống:** đội phát triển dùng JDK mới để biên dịch nhưng sản phẩm yêu cầu Java 17. Cần một tập hợp enum, một bộ đếm atomic, và một tác vụ trả kết quả bằng `Future`.

### Bước 1 — Tách rõ tính năng ngôn ngữ và API

- `enum`, generic `Set<Priority>`, enhanced for và autoboxing: quy tắc **JLS**.
- `EnumSet.of(...)`, `AtomicInteger.incrementAndGet()`, `ExecutorService.submit(...)`, `Future.get()`: hợp đồng **Javadoc của từng thành viên**.
- Thời điểm cập nhật biến dùng chung hoặc đọc kết quả task: đọc Javadoc bộ thư viện concurrent và **JLS §17.4**.

### Bước 2 — Đọc Javadoc đúng phiên bản đích

Tìm các phần tử trong **[Java SE 17 API Documentation](https://docs.oracle.com/en/java/javase/17/docs/api/index.html)**, kiểm tra lớp, phương thức, *Since* và trạng thái deprecated. Với các phương thức có mặt trong API Java 17, có thể viết:

```java
import java.util.EnumSet;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class Java5ApiCheck {
    enum Priority { LOW, HIGH }

    public static void main(String[] args) throws Exception {
        Set<Priority> allowed = EnumSet.of(Priority.HIGH);
        AtomicInteger counter = new AtomicInteger();

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<Integer> result = pool.submit(() -> {
                counter.incrementAndGet();
                return allowed.size();
            });
            System.out.println("Allowed = " + result.get());
            System.out.println("Completed = " + counter.get());
        } finally {
            pool.shutdown();
        }
    }
}
```

**Giải thích phạm vi:** `enum`, `EnumSet`, `AtomicInteger`, `ExecutorService` và `Future` có nguồn gốc từ Java 5; biểu thức lambda `() -> ...` trong ví dụ được đưa vào từ **Java 8**, hợp lệ vì **mục tiêu chạy là Java 17**. Nếu chỉ muốn minh họa cú pháp Java 5, thay lambda bằng `new java.util.concurrent.Callable<Integer>() { public Integer call() { ... } }`. Lưu ý ví dụ dùng `shutdown()`; `ExecutorService.close()` có *Since: 19*, nên không được dùng khi biên dịch nhằm hỗ trợ Java 17.

### Bước 3 — Biên dịch theo phiên bản mục tiêu

```sh
javac --release 17 -Xlint:all -d out Java5ApiCheck.java
java -cp out Java5ApiCheck
```

Kết quả dự kiến của ví dụ:

```text
Allowed = 1
Completed = 1
```

Điểm quyết định là **build với `--release 17` thành công**, sau đó ứng dụng phải được **chạy/kiểm thử trên Java 17 thực tế**. Việc chạy lệnh `java` của JDK mới hơn chỉ chứng minh hành vi trên JDK mới hơn.

### Bước 4 — Kiểm tra thay đổi khi nâng JDK

Khi chuyển mục tiêu từ 17 sang phiên bản mới hơn:

1. Mở Javadoc và trang Deprecated List **của bản mới**.
2. Xem release notes/migration guide cho các API đổi trạng thái hoặc bị xóa.
3. Biên dịch lại với `--release` của bản mục tiêu, bật các `-Xlint` cần thiết.
4. Quét `jdeprscan` và `jdeps --jdk-internals` trên artifact đã build.
5. Chạy kiểm thử trên runtime định triển khai; đối chiếu các thay đổi về hành vi, module và dependency.

Quy trình này cho phép xác nhận theo **phiên bản và bằng chứng**, tránh gắn nhãn vội vàng “Java 5 = cũ, không nên dùng” cho những cơ chế vẫn là nền tảng của Java hiện đại.

## 7. Những sai lầm phổ biến và cách xử lý

| Nhận định sai | Cách kiểm tra đúng |
| --- | --- |
| “Generics có từ Java 5, vậy phần này đã lỗi thời.” | Xem JLS bản đích: generics/type erasure vẫn là quy tắc cốt lõi; tránh raw type trong mã mới, bật cảnh báo `unchecked`. |
| “Lớp đã có từ 1.5 thì mọi method đều chạy trên Java 8/17.” | Đọc **Since của chính method**; ví dụ `ExecutorService.close()` chỉ có từ 19. |
| “Máy dùng JDK 27 nên mã sẽ chạy trên Java 17.” | Biên dịch với `--release 17`, kiểm tra dependency, chạy trên Java 17 thật. |
| “`@Deprecated` có nghĩa là API đã bị xóa.” | Kiểm tra `forRemoval`, bản JDK, Deprecated List và release notes; deprecation ≠ removal. |
| “Không có warning nên API chắc chắn an toàn lâu dài.” | Kiểm tra bản Javadoc tương ứng, bật lint, quét binary, đọc hợp đồng API; không phải mọi rủi ro đều được compiler phát hiện. |
| “`AtomicInteger` có nghĩa mọi thao tác quanh nó đều thread-safe.” | Chỉ các thao tác và hiệu ứng bộ nhớ được API bảo đảm mới có cơ sở; chuỗi nhiều thao tác riêng rẽ không tự động thành một giao dịch atomic. |
| “Trang Javadoc hoặc JEP mới nhất là đặc tả cho phiên bản sản phẩm.” | Chọn đúng bản JLS/Javadoc đã phát hành của **runtime mục tiêu**; JEP cung cấp bối cảnh và tiến trình tính năng. |
| “`jdeprscan` kiểm tra toàn bộ thư viện.” | Nó tập trung vào deprecated **Java SE APIs**; kiểm tra dependency ngoài bằng tài liệu và công cụ thích hợp riêng. |

## 8. Bài tập tự kiểm tra

**Bài tập A — Một quy tắc ngôn ngữ:** trong JLS phiên bản đang dùng, tìm định nghĩa `type erasure` (§4.6) và `unboxing conversion` (§5.1.8). Giải thích vì sao `List<Integer>` mang kiểm tra kiểu lúc biên dịch, và vì sao `Integer n = null; int x = n;` có thể ném `NullPointerException`.

**Bài tập B — Một phương thức cụ thể:** so sánh Javadoc `ExecutorService` của Java 17 và Java 27. Ghi *Since* của interface và `close()`; giải thích vì sao `try (ExecutorService pool = ...)` không phải lựa chọn tương thích để biên dịch với `--release 17`.

**Bài tập C — Một lần nâng cấp:** chọn một JAR của dự án, xác định JDK chạy, dùng `jdeprscan --for-removal` và `jdeps --jdk-internals`, sau đó đối chiếu từng kết quả với Javadoc/release notes. Nếu công cụ báo thiếu dependency, bổ sung classpath trước khi kết luận “không có vấn đề”.

**Tiêu chí hoàn thành:** với một tính năng hoặc API bất kỳ, có thể ghi ngắn gọn **(1) phiên bản JDK mục tiêu, (2) đường dẫn nguồn chính thức và số mục hoặc chữ ký, (3) trạng thái và Since của thành viên, (4) kết quả biên dịch/quét/kiểm thử**, cùng giới hạn của phép kiểm tra.

## Nguồn tham khảo chính thức

1. [Java SE Specifications — chọn bản JLS/JVMS phù hợp](https://docs.oracle.com/javase/specs/).
2. [JLS Java SE 27, chương 4: Types, Values, and Variables](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html); [chương 5: Conversions](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html); [chương 17: Threads and Locks](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html).
3. [Java SE 27 API Documentation](https://docs.oracle.com/en/java/javase/27/docs/api/index.html) và [Deprecated List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html).
4. [Java SE 27: `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html), [`jdeprscan`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html), [`jdeps`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html).
5. [How to Deprecate APIs — Java SE 26](https://docs.oracle.com/en/java/javase/26/core/how-deprecate-apis.html), giải thích `@Deprecated`, `@deprecated` và `forRemoval`.
6. [Java SE 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html) — đối chiếu thay đổi khi cập nhật môi trường.
