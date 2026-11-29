# Phần thực hành dùng cú pháp chính thức của Java 25 trở lên

> **Chương Import module · Java 23 — cập nhật 29/11/2026.** Cú pháp `import module M;` được giới thiệu dưới dạng **preview ở JDK 23 (JEP 476)**, tiếp tục preview ở **JDK 24 (JEP 494)** và trở thành **tính năng ngôn ngữ chính thức từ JDK 25 (JEP 511)**. Bài này **thực hành với JDK 25 LTS hoặc JDK 27**, không dùng những hướng dẫn preview cũ hoặc bật `--enable-preview` không cần thiết. Mục tiêu là dùng module imports đúng nơi, hiểu rõ ranh giới với Java Platform Module System (JPMS), và tránh lỗi trùng tên khi nhiều module cùng export kiểu có simple name giống nhau.

## 1. Mục tiêu và kết quả đầu ra

Sau bài, người học có thể:

1. Dùng đúng cú pháp **`import module java.base;`** trong source Java 25+ và hiểu vì sao một lệnh thay nhiều `import java.util.*`, `import java.util.function.*`, `import java.util.stream.*`.
2. Biên dịch và chạy ứng dụng Java **không có `module-info.java`** nhưng vẫn dùng module import.
3. Sử dụng **`import module java.sql;`**, biết public types từ những module phụ thuộc **`requires transitive`** cũng được đưa vào phạm vi on-demand.
4. Nhận diện **name ambiguity** như `java.util.List` so với `java.awt.List`, rồi sửa bằng single-type import hoặc fully qualified name.
5. Phân biệt **`import module M;`** và **`requires M;`**: import chỉ ảnh hưởng cách gọi tên trong compilation unit, còn requires khai báo dependency/readability trong module graph.
6. Dùng đúng **`import module java.se;`** với **`--add-modules java.se`** trong chương trình chạy ở unnamed module, không mặc định `java.se` là root đã resolved.
7. Biên dịch dự án **named module** có `module-info.java` với đúng module path và chạy bằng `java -m`.
8. Lập checklist CI, source compatibility, bảo trì imports và các negative tests; hiểu rằng **module import không mở quyền truy cập nội bộ**.

### Phạm vi và quy ước

Trong bài, các chương trình có tên `*.java` dùng **cú pháp final JDK 25+**, không đụng đến API preview khác. Lệnh trong phần thực hành là **hướng dẫn chạy trong workspace riêng của người học**, không phải yêu cầu sửa thêm file trong repository module học này. Những ví dụ được đánh dấu **“cố ý sai”** chỉ dùng để quan sát lỗi compiler; **không** được đưa vào build phát hành.

**Hệ điều hành:** lệnh `javac`/`java` một dòng hoạt động tương tự trên Bash và Windows PowerShell. Những lệnh xuống dòng dành riêng PowerShell/Bash sẽ được ghi rõ. Dùng JDK 25 làm baseline, nhưng xác minh bản JDK thực tế bằng `java -version`/`javac -version`; JDK 27 vẫn hỗ trợ cú pháp đã final.

## 2. Từ preview Java 23 đến ngôn ngữ chính thức Java 25

| Phiên bản | JEP | Trạng thái `import module` | Hướng dẫn hiện hành |
|---|---|---|---|
| **JDK 23** | **JEP 476** | Preview lần đầu. | Chỉ học bối cảnh lịch sử, không chọn syntax/flags preview 23 làm baseline dự án mới. |
| **JDK 24** | **JEP 494** | Second preview; điều chỉnh ưu tiên type-import-on-demand và `java.se`. | Hiểu tiến trình thiết kế, không cần chạy lại runtime đã qua chu kỳ. |
| **JDK 25 LTS** | **JEP 511** | **Final/permanent**. | Dùng `javac --release 25`, **không dùng `--enable-preview`**. |
| **JDK 26 / 27** | Kế thừa JEP 511 | **Vẫn chính thức**. | Kiểm thử theo JDK đang dùng; nếu cần binary target Java 25, chọn `--release 25`. |

**Tại sao bài Java 23 lại chạy trên JDK 25?** Java 23 là thời điểm ý tưởng xuất hiện; đến Java 25, API/ngôn ngữ đã đủ ổn định để giảng dạy như cách viết có thể đưa vào sản phẩm. Một class được biên dịch bằng `--release 25` cần runtime đủ tương thích với classfile Java 25; nó **không tự chạy trên Java 21/23** chỉ nhờ bạn thêm flag.

### Thiết lập

Trên một máy có **JDK 25 LTS** (không phải chỉ JRE):

```bash
java -version
javac -version
java --list-modules
```

Kiểm tra:

- `java` và `javac` đang dùng **cùng JDK/toolchain** mà project công bố, không vô tình lấy một bản từ PATH khác `JAVA_HOME`.
- Danh sách modules có **`java.base`, `java.sql` và `java.se`** trong image JDK đầy đủ. Runtime image tùy biến qua `jlink` có thể thiếu module; đó là vấn đề **runtime composition**, không phải cú pháp import.
- IDE/Maven/Gradle và annotation processors phải hỗ trợ **source/release 25**. Nếu IDE hiển thị syntax error với `import module` nhưng CLI JDK 25 compile thành công, kiểm tra **language level** và phiên bản plugin/compiler.

**Cú pháp chính thức duy nhất cần nhớ:**

```java
import module java.base;
```

Lệnh này **chỉ được viết trong phần imports của một Java compilation unit** (ở đầu file, sau `package` nếu có), không đặt giữa method hoặc trong `module-info.java` như một thay thế cho khai báo `requires`.

## 3. Cơ chế import module hoạt động thế nào?

Một Java module có thể **export nhiều package**. Một ordinary import như `import java.util.List;` nhập một type cụ thể; `import java.util.*;` đưa các **top-level types public có thể truy cập** từ **một package** vào cơ chế lookup theo nhu cầu. `import module M;` rộng hơn:

1. Đưa **public top-level classes và interfaces** của **mọi package được module `M` export tới module hiện tại** vào phạm vi **on-demand import**.
2. Đưa tương tự các types từ những module mà module hiện tại **đọc được do đọc `M` qua `requires transitive`**.
3. Không tự nhập **static methods/fields** của các class, không nhập các **non-exported packages**, và không biến types `private`/`package-private` thành public.
4. Không thay đổi **module dependencies và readability** của một **named module**: `requires` trong `module-info.java` vẫn là nguồn khai báo module graph.

Sơ đồ:

```text
Java source:  import module java.base;
                     |
                     v
      java.base exports nhiều packages
                     |
       +-------------+-------------+
       |             |             |
       v             v             v
    java.util   java.util.stream  java.util.function  ...
       |             |             |
       v             v             v
      List         Stream        Function
       \_____________|_____________/
                     |
             Dùng simple names
          trong cùng source file
```

### So sánh trực tiếp các kiểu import

| Cú pháp | Phạm vi type names | Có tự thêm dependency `requires`? | Ghi chú |
|---|---|---|---|
| `import java.util.List;` | Một type `List`. | **Không.** | Ưu tiên rõ nhất khi có trùng simple name. |
| `import java.util.*;` | Accessible types từ **package `java.util`**. | Không. | Không tự đưa `java.util.stream.Stream` vào scope. |
| `import static java.util.Map.entry;` | Static member `entry` của `Map`. | Không. | Module import **không** thay static import. |
| `import module java.base;` | Types public trong các packages do `java.base` export. | **Không.** | Rộng hơn package wildcard; on-demand. |
| `import module java.sql;` | Public types do `java.sql` export và từ các transitive readable modules liên quan. | Không. | Có thể xuất hiện tên trùng từ nhiều packages. |
| `requires java.sql;` trong `module-info.java` | Khai báo module `M` **đọc `java.sql`**. | **Có.** | Không tự đưa `Connection`/`Date` thành simple names trong source. |

**Dễ nhầm:** mặc dù từ `module` xuất hiện trong cả hai câu, `import module` thuộc **Java language import declarations** còn `requires` thuộc **JPMS module declarations**. Một source file không có module descriptor vẫn dùng `import module java.base;` được. Ngược lại, trong dự án named module, viết `import module java.sql;` **không tự sửa** module descriptor để đọc `java.sql`.

## 4. Thực hành A — Từ nhiều import tường minh sang `import module java.base`

**Bài toán:** đếm số lần mỗi loại trái cây xuất hiện, giữ **thứ tự gặp lần đầu** để output có thể kiểm chứng. Chương trình chỉ dùng public APIs ổn định của `java.base`.

### 4.1. Phiên bản truyền thống: `FruitCountExplicit.java`

Tạo file trong một thư mục bài tập:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class FruitCountExplicit {
    public static void main(String[] args) {
        Map<String, Long> counts = Stream.of(
                        "apple", "pear", "apple", "melon", "pear")
                .collect(Collectors.groupingBy(
                        Function.identity(),
                        LinkedHashMap::new,
                        Collectors.counting()));

        System.out.println(counts);
        if (!counts.equals(Map.of(
                "apple", 2L, "pear", 2L, "melon", 1L))) {
            throw new AssertionError("Incorrect counts");
        }
    }
}
```

Biên dịch và chạy:

```bash
javac --release 25 FruitCountExplicit.java
java FruitCountExplicit
```

Đầu ra kỳ vọng:

```text
{apple=2, pear=2, melon=1}
```

**Vì sao có `LinkedHashMap`?** Collector `groupingBy` bình thường không hứa thứ tự lặp của `Map`. Ở đây dùng factory `LinkedHashMap::new` để giữ thứ tự nhóm được gặp trong **luồng tuần tự**; đây là một quyết định về **hợp đồng dữ liệu**, không liên quan cú pháp import. Nếu đổi thành `parallel()`, phải phân tích lại thứ tự/collector semantics thay vì đoán.

### 4.2. Phiên bản cú pháp chính thức Java 25: `FruitCountModule.java`

Giữ logic y hệt, **chỉ thay năm dòng import** bằng một module import:

```java
import module java.base;

public final class FruitCountModule {
    public static void main(String[] args) {
        Map<String, Long> counts = Stream.of(
                        "apple", "pear", "apple", "melon", "pear")
                .collect(Collectors.groupingBy(
                        Function.identity(),
                        LinkedHashMap::new,
                        Collectors.counting()));

        System.out.println(counts);
        if (!counts.equals(Map.of(
                "apple", 2L, "pear", 2L, "melon", 1L))) {
            throw new AssertionError("Incorrect counts");
        }
    }
}
```

Biên dịch, chạy trên **JDK 25+**:

```bash
javac --release 25 FruitCountModule.java
java FruitCountModule
```

Đầu ra **giống phiên bản ban đầu**:

```text
{apple=2, pear=2, melon=1}
```

**Điều thực sự thay đổi:** `Map`, `LinkedHashMap`, `Function`, `Collectors` và `Stream` giờ được **import on demand từ các exported packages của `java.base`**. Không thay algorithm, runtime data, method semantics hay GC. Module import là **source-level convenience**, không phải một “chế độ thực thi module” mới.

### 4.3. Checklist nghiệm thu bài A

- [ ] Lệnh `javac --release 25` thành công với **JDK 25 hoặc một JDK mới hơn có hỗ trợ release 25**.
- [ ] Không bật `--enable-preview` ở compile hoặc run.
- [ ] Output đúng `{apple=2, pear=2, melon=1}`, không chỉ có một `Map` với thứ tự bất kỳ.
- [ ] Hai chương trình dùng **cùng logic**; import chỉ ảnh hưởng lookup tên trong source.
- [ ] Giải thích được vì sao `java.base` gồm cả `java.util`, `java.util.function` và `java.util.stream`.
- [ ] Hiểu vì sao module import **không tự import static members** (`Map.of` vẫn phải gọi qua `Map` hoặc có `import static` riêng).

### 4.4. Một lần thử sai có chủ đích

Nếu thay:

```java
import module java.util;
```

compiler sẽ báo lỗi vì **`java.util` là tên package, không phải tên module**. Tương tự:

```java
import java.base.*;
```

**không tương đương** `import module java.base;`. `import package.*` chỉ áp dụng cho **một package/type** theo cú pháp wildcard truyền thống, trong khi `import module M;` gọi tên một **Java module**.

**Không dùng ``java.util` package names để suy đoán module name.** Dùng `java --describe-module java.base`/`java --list-modules` để xác minh module thực nếu không chắc.

## 5. Thực hành B — Khi nào module import là đủ, khi nào cần import khác?

Mục tiêu là hiểu **ranh giới của “public top-level types”**.

### 5.1. Module import không phải static import

Ví dụ:

```java
import module java.base;

public class StaticMembersDemo {
    public static void main(String[] args) {
        // Có Map và List, nhưng method entry() KHÔNG được nhập vào scope.
        Map.Entry<String, Integer> e = Map.entry("a", 1);
        System.out.println(List.of(e));
    }
}
```

Lệnh:

```bash
javac --release 25 StaticMembersDemo.java
java StaticMembersDemo
```

Output:

```text
[a=1]
```

Nếu muốn gọi `entry("a", 1)` không có `Map.`, phải thêm:

```java
import static java.util.Map.entry;
```

**Giải thích:** `import module java.base` đưa `Map` vào phạm vi type name. Nó **không đưa** static factory `Map.entry` hoặc mọi hằng như `Integer.MAX_VALUE` thành unqualified names. Module import không thay thế `import static`.

### 5.2. Nested types được dùng qua tên bao ngoài

```java
import module java.base;

public class NestedTypesDemo {
    public static void main(String[] args) {
        Map.Entry<String, Integer> pair = Map.entry("key", 9);
        System.out.println(pair.getKey() + "=" + pair.getValue());
    }
}
```

`Map.Entry` là nested interface được dùng **qua `Map`**. Không dựa vào `import module java.base;` để suy rằng simple name `Entry` phải được nhập riêng. Với nested type cần dùng nhiều lần, cân nhắc `import java.util.Map.Entry;` tường minh.

### 5.3. Module import không buộc ứng dụng trở thành named module

Hai ví dụ `FruitCountModule`/`NestedTypesDemo` **không có `module-info.java`**. Chúng nằm trong **unnamed module** nếu biên dịch/chạy qua classpath như bài tập. `import module java.base;` vẫn hợp lệ vì `java.base` luôn thuộc module graph/readability cơ bản.

**Không bắt đầu một project JPMS chỉ để dùng `import module`.** Nếu bạn chỉ muốn giảm số import trong một file Java thông thường, tính năng này đã đáp ứng. Chỉ thêm `module-info.java` khi dự án thực sự cần hợp đồng module rõ ràng (strong encapsulation, explicit dependencies, services, jlink, deployment).

### 5.4. Có nên thay mọi imports bằng `import module java.base`?

**Không bắt buộc.** Mỗi hình thức import có ưu/nhược:

| Cách viết | Ưu điểm | Hạn chế |
|---|---|---|
| `import java.util.List;` | Rõ type nào được sử dụng, giảm ambiguity, IDE/code review dễ theo dõi. | Nhiều dòng với file dùng nhiều packages. |
| `import java.util.*;` | Gọn cho một package. | Không bao gồm subpackages, có thể tăng ambiguity. |
| `import module java.base;` | Một dòng bao phủ nhiều exported packages, hữu ích cho ứng dụng/bài mẫu nhỏ. | Nhiều simple names cùng vào scope; đọc dependencies qua imports khó hơn. |
| Qualified name `java.util.List` ngay tại điểm dùng | Không dựa vào import và tự rõ tên class. | Dài trong các expression phức tạp. |

Nên để **codebase style guide** quyết định và không tự thay hàng nghìn dòng import chỉ để “hiện đại hóa”. Lợi ích chủ yếu là **readability/giảm boilerplate**, không phải tăng hiệu suất đáng kể ở runtime.

## 6. Thực hành C — `java.sql`, transitive dependencies và type `Date`

**Bài toán:** một ứng dụng xử lý ngày dưới dạng `java.sql.Date`, dùng `java.util.List` và tạo `java.util.logging.Logger`. Hãy quan sát phạm vi của **`import module java.sql;`** và giải quyết tình trạng **`Date` bị trùng tên**.

### 6.1. Tại sao `java.sql` là ví dụ đáng học?

Theo JLS và Oracle Java 25, `import module java.sql;` không chỉ đưa public types trong `java.sql` vào scope mà còn có thể bao gồm types ở các module **được đọc do `java.sql` `requires transitive`**, điển hình có `java.logging` và `java.xml`. Nhờ đó `Logger` có thể được dùng mà không cần một import package riêng, nếu module graph đã resolve đúng.

Tuy nhiên, cả `java.sql` lẫn `java.base` đều export các package chứa class **`Date`**:

- `java.sql.Date`: adapter biểu diễn ngày SQL, có `Date.valueOf(String)`.
- `java.util.Date`: class date/time cũ của Java; không nên chọn cho thiết kế ngày giờ hiện đại nếu `java.time` phù hợp hơn.

Đây là một ví dụ **name ambiguity mang tính giáo dục**; với code sản phẩm mới, chọn kiểu `java.time.LocalDate` và chỉ chuyển sang `java.sql.Date` khi API JDBC thực sự cần.

### 6.2. Mã hoàn chỉnh `SqlImportDemo.java`

```java
import module java.base;
import module java.sql;

// Single-type import chọn rõ java.sql.Date, thay vì java.util.Date.
import java.sql.Date;

public final class SqlImportDemo {
    public static void main(String[] args) {
        List<Date> dates = List.of(
                Date.valueOf("2025-09-16"),
                Date.valueOf("2026-11-29"));

        // Logger được export từ java.logging, được java.sql đọc
        // theo requires transitive.
        Logger logger = Logger.getLogger("practice.module.imports");

        System.out.println("Dates=" + dates);
        System.out.println("Logger=" + logger.getName());

        if (!dates.get(0).toLocalDate()
                .equals(LocalDate.of(2025, 9, 16))) {
            throw new AssertionError("Date conversion mismatch");
        }
    }
}
```

**Lưu ý:** Ví dụ dùng `LocalDate.of` nhưng `LocalDate` là type của `java.time` được export bởi `java.base`. `List` đến từ `java.util`, `Logger` đến từ module `java.logging`, và `Date` được single-type import chọn từ `java.sql`. Không cần mở một kết nối database thật, vì đây là bài học **import resolution** chứ không phải JDBC connection management.

Chạy:

```bash
javac --release 25 SqlImportDemo.java
java SqlImportDemo
```

Đầu ra kỳ vọng:

```text
Dates=[2025-09-16, 2026-11-29]
Logger=practice.module.imports
```

### 6.3. Nếu bỏ `import java.sql.Date;`?

Giả sử chương trình chỉ giữ hai module imports:

```java
import module java.base;
import module java.sql;

public class AmbiguousDate {
    // CỐ Ý SAI: Date có thể là java.util.Date hoặc java.sql.Date.
    Date date;
}
```

Compiler báo **ambiguous reference** vì simple name `Date` có nhiều type hợp lệ từ các packages được module imports đưa vào. Đây là **compile-time ambiguity**; không phải lỗi classpath runtime hay class loader.

**Ba cách giải quyết:**

1. **Single-type import:** thêm `import java.sql.Date;` như ví dụ chính.
2. **Fully qualified name:** khai báo `java.sql.Date value;`, không dùng simple `Date`.
3. **Thiết kế lại domain model:** dùng `java.time.LocalDate` trong business layer, chỉ convert sang `java.sql.Date` tại JDBC boundary nếu cần.

**Đừng giải quyết bằng `--add-opens` hoặc `--add-exports`**: đó là các cơ chế JPMS về reflective access/exports, không xóa type-name ambiguity.

### 6.4. Transitive imports không phải “import tất cả các module có liên quan”

Kết quả của `import module M;` phụ thuộc **exports của M**, các **`requires transitive`** và **readability thực tế**. Nó **không** tự đưa vào scope mọi type từ bất cứ module nào gián tiếp được dùng bên trong implementation của M.

Ví dụ khái niệm:

```java
module reports.api {
    requires transitive reports.model;
    requires reports.internal;
    exports reports.api;
}
```

Đây là **module descriptor minh họa**, các module `reports.model`/`reports.internal` cần tồn tại trong một dự án thực. Khi import module `reports.api` vào code có module graph hợp lệ, exported packages của `reports.model` có thể được đưa vào phạm vi nhờ **`requires transitive`**. **`requires reports.internal` thông thường không bảo đảm** public types của internal module được import theo quy tắc này. Và kể cả khi một module được đọc, packages **không export tới caller** vẫn không được mở ra.

## 7. Thực hành D — Trùng `List` với `java.desktop` và cách sửa

Đây là lỗi đại diện được chính Java Language Specification sử dụng: **`java.base` export `java.util.List`**, còn **`java.desktop` export `java.awt.List`**. Cả hai cùng có simple name `List`.

### 7.1. Cố tình tạo lỗi để thấy ambiguity

Tạo **`AmbiguousList.java`** trong thư mục thí nghiệm:

```java
import module java.base;
import module java.desktop;

public class AmbiguousList {
    // CỐ Ý SAI: List của java.util hoặc java.awt?
    List<String> values = List.of("a", "b");
}
```

Thử biên dịch:

```bash
javac --release 25 AmbiguousList.java
```

**Kỳ vọng:** compiler báo lỗi tương tự `reference to List is ambiguous` (nội dung, vị trí/format diagnostic cụ thể phụ thuộc JDK). Một type `java.awt.List` còn không phải generic type, nhưng compiler vẫn phải phân giải tên `List` trước; **sự trùng simple name** là vấn đề chính.

**Không đưa tệp cố ý sai vào cùng lệnh compile với các chương trình thành công**, vì một compile error có thể làm hỏng toàn bộ build job.

### 7.2. Sửa đúng bằng single-type import

Tạo **`ResolvedList.java`**:

```java
import module java.base;
import module java.desktop;

// Single-type import chọn java.util.List khi tên bị trùng.
import java.util.List;

public final class ResolvedList {
    public static void main(String[] args) {
        List<String> colors = List.of("red", "green", "blue");

        // java.awt.Color dùng được mà không cần import package riêng.
        Color primary = Color.BLUE;
        System.out.println(colors + " / blue=" + primary.getBlue());
    }
}
```

Biên dịch/chạy bằng JDK 25:

```bash
javac --release 25 ResolvedList.java
java ResolvedList
```

Output:

```text
[red, green, blue] / blue=255
```

**Vì sao chạy được trên môi trường headless?** Chương trình không mở cửa sổ AWT hoặc khởi tạo GUI toolkit, chỉ tham chiếu `java.awt.Color`. Dù vậy, đây là demo Java SE desktop classes để dạy import; không khuyến nghị thêm phụ thuộc `java.desktop` vào một microservice server chỉ để viết cho gọn.

### 7.3. Có thể dùng `import java.util.*;` để ưu tiên

Theo JLS Java 25, **type-import-on-demand declaration** như:

```java
import module java.base;
import module java.desktop;
import java.util.*;
```

có thể **shadow module imports** khi `java.util.List` cạnh tranh với `java.awt.List`. Đây là một quy tắc ưu tiên đã được tinh chỉnh trong giai đoạn preview JDK 24 và là một phần hợp đồng final Java 25.

**Tuy nhiên, single-type import `import java.util.List;` rõ ý nhất** nếu bạn chỉ cần phân giải một type. Đừng lạm dụng package wildcard để tránh một lỗi mà chính nó có thể làm import nhiều tên không cần thiết.

### 7.4. Còn một tên trùng: `Label`

Trong JDK mới, `java.base` export `java.lang.classfile.Label` (một interface dùng trong Class-File API final từ JDK 24), còn `java.desktop` export `java.awt.Label`. Vì vậy:

```java
import module java.base;
import module java.desktop;

// CỐ Ý SAI nếu không có single-type import tương ứng:
// Label label = new Label("demo");
```

Nên viết `import java.awt.Label;` hoặc `java.awt.Label` đầy đủ nếu thực sự dùng AWT, tương tự với `List`. Một lỗi import trong Java 25 có thể xuất hiện **khi các JDK modules cung cấp thêm API public mới**, dù mã Java của bạn không đổi — lý do nên có compilation tests sau khi nâng JDK.

### 7.5. Quy tắc xử lý nhanh

| Tình huống | Cách làm | Tránh |
|---|---|---|
| Hai module export cùng simple type name | Dùng `import a.b.Type;` hoặc `a.b.Type`. | Đoán compiler sẽ ưu tiên import xuất hiện trước. |
| Một type có tên trùng ở `java.lang` và một module import | Dùng import/qualified names có chủ đích theo quy tắc JLS. | Coi mọi tên ở `java.lang` luôn thắng module imports không điều kiện. |
| Code phụ thuộc AWT + `java.base` | Dùng explicit import cho `List`, `Label` khi cần. | Thêm mọi module mà không kiểm soát name collisions. |
| Một class ở package không export | Dùng public API thay thế hoặc sửa module contract nếu bạn sở hữu module. | Cố khai thác package private bằng module import. |

## 8. Thực hành E — `import module java.se;` không đồng nghĩa “mọi thứ tự chạy được”

### 8.1. `java.se` là module tổng hợp

`java.se` là **aggregator module** của Java SE: nó không cần tự export packages như `java.base` hoặc `java.sql`, mà **`requires transitive` các module Java SE**. Từ **JDK 24**, `java.se` cũng transitively requires `java.base`; vì thế **`import module java.se;`** có thể đưa public top-level types từ **toàn bộ Java SE API được export** vào phạm vi on-demand.

Sự tiện lợi này đi kèm **nhiều tên hơn có thể gây ambiguity**, ví dụ `java.util.List` và `java.awt.List`. Khi cần, hãy **bổ sung explicit single-type import**.

**Điểm đặc biệt:** Trong chương trình chạy ở **unnamed module**, `java.se` **không phải default root module**. Theo Oracle Java 25, khi dùng `import module java.se;` trong loại chương trình này, cần **`--add-modules java.se`** để bảo đảm module được resolved.

### 8.2. Mã hoàn chỉnh `SeImportsDemo.java`

```java
import module java.se;

// java.se nhập cả java.desktop và java.base, nên List có thể trùng.
import java.util.List;

public final class SeImportsDemo {
    public static void main(String[] args) {
        List<LocalDate> dates = List.of(
                LocalDate.of(2025, 9, 16),
                LocalDate.of(2026, 11, 29));

        // Color đến từ java.desktop, không tạo giao diện.
        Color primary = Color.BLUE;

        System.out.println("Dates=" + dates);
        System.out.println("Blue=" + primary.getBlue());
    }
}
```

**Build và chạy (JDK 25):**

```bash
javac --release 25 --add-modules java.se SeImportsDemo.java
java --add-modules java.se SeImportsDemo
```

Kỳ vọng:

```text
Dates=[2025-09-16, 2026-11-29]
Blue=255
```

**Ba điều để phân biệt:**

1. `--add-modules java.se` tham gia **module resolution** cho chương trình ở unnamed module; `import module java.se;` chỉ là **import declaration trong source**.
2. `java.se` đại diện **Java SE modules**, không đồng nghĩa **mọi module có trong JDK** như `jdk.incubator.vector` hay mọi thư viện bên thứ ba.
3. `java.se` tiện cho một số chương trình nhỏ, nhưng **quá rộng** cho codebase lớn: nếu chỉ cần `java.base` hoặc `java.sql`, nhập module cụ thể sẽ giảm nguy cơ tên trùng và làm intent rõ hơn.

### 8.3. Bài thử âm tính

Thử bỏ `--add-modules java.se` khỏi compile hoặc run trong môi trường unnamed module. Bạn có thể gặp **module visibility/resolution problem**, nhất là khi compiler/runtime chỉ resolve default root modules. **Không “sửa” bằng `--enable-preview`**: đây là vấn đề **module graph**, không phải JEP 511 đang preview.

**Lưu ý build tools:** Khi dùng Maven/Gradle hoặc JDK image tùy biến, cần cấu hình tương ứng **compiler args**, **runtime args** và **JDK modules được phân phối**. Một local test thành công trên JDK đầy đủ không chứng minh một `jlink` runtime bị tối giản vẫn có `java.se`/`java.desktop`.

## 9. Thực hành F — Một dự án JPMS thật với `module-info.java`

Chúng ta đã dùng `import module` trong các chương trình không có module descriptor. Bây giờ xây **named module** để chứng minh `import` và `requires` thực hiện **hai nhiệm vụ riêng**.

### 9.1. Cấu trúc dự án

```text
named-project/
  src/
    tutorial.report/
      module-info.java
      tutorial/
        report/
          ReportApp.java
  out/                         # javac sẽ tạo
```

Module `tutorial.report` cần public SQL API, nên descriptor phải khai báo **`requires java.sql;`**. Không cần ghi `requires java.base;` vì mọi named module đều đọc `java.base` theo cơ chế cơ bản của Java.

### 9.2. `src/tutorial.report/module-info.java`

```java
module tutorial.report {
    requires java.sql;
}
```

**Chú ý:** Không có `import module java.sql;` trong descriptor vì nhiệm vụ của descriptor là **khai báo dependencies**. Ngay cả khi đặt một import declaration trong modular compilation unit theo quy tắc JLS, điều đó **không thay thế** `requires java.sql;`.

### 9.3. `src/tutorial.report/tutorial/report/ReportApp.java`

```java
package tutorial.report;

import module java.base;
import module java.sql;
import java.sql.Date;

public final class ReportApp {
    public static void main(String[] args) {
        List<Date> dates = List.of(Date.valueOf("2025-09-16"));
        Logger logger = Logger.getLogger("tutorial.report");

        System.out.println("Report=" + dates.get(0));
        System.out.println("Logger=" + logger.getName());
    }
}
```

Phân tích:

- `List` từ exported package `java.util` của module `java.base`.
- `Date` được **chọn rõ** từ `java.sql` qua single-type import để không trùng `java.util.Date`.
- `Logger` từ module `java.logging` mà `java.sql` **requires transitive**, vì thế vẫn có thể lookup khi module graph hợp lệ.
- Không kết nối database thật hoặc truyền credentials; `Date.valueOf` chỉ kiểm chứng type visibility.

### 9.4. Biên dịch và chạy named module

Đứng ở thư mục **`named-project`**, dùng lệnh:

```bash
javac --release 25 --module-source-path src -d out -m tutorial.report
java --module-path out -m tutorial.report/tutorial.report.ReportApp
```

Kết quả:

```text
Report=2025-09-16
Logger=tutorial.report
```

Bạn có thể kiểm tra descriptor từ compiled module:

```bash
java --module-path out --describe-module tutorial.report
```

Từ output hãy xác nhận `tutorial.report` **requires `java.sql`** và module graph resolved như mong muốn. Một phần tên module `java.logging` có thể không xuất hiện dưới dạng direct requires của `tutorial.report`; đây là **điểm khác nhau giữa khai báo trực tiếp và readability theo `requires transitive`**.

### 9.5. Cố tình xóa `requires java.sql;`

Đổi descriptor thành:

```java
module tutorial.report {
}
```

Nhưng giữ nguyên `import module java.sql;` và các types SQL trong `ReportApp.java`. Khi biên dịch lại:

```bash
javac --release 25 --module-source-path src -d out -m tutorial.report
```

**Kỳ vọng:** compiler từ chối vì named module **không đọc `java.sql`**. `import module java.sql;` **không âm thầm thêm `requires java.sql`**. Đây là bài kiểm tra quan trọng nhất để phân biệt **source import** với **JPMS dependency declaration**.

Khôi phục `requires java.sql;` và biên dịch lại từ source hợp lệ trước khi tiếp tục.

### 9.6. `requires transitive` dùng khi nào?

Nếu xây thư viện `tutorial.api` có một public method trả type từ module khác (ví dụ `java.sql.Connection`), việc khai báo `requires transitive java.sql;` có thể cần thiết để **module clients đọc được type trong public API**, tùy hợp đồng library. Nhưng **không bật `transitive` bừa bãi** chỉ vì cần import. Quyết định này thay đổi **readability contract của module**, không chỉ số dòng import trong source.

**Security note:** `requires` không vượt qua `exports`/`opens`. Nếu một package không được export tới caller, `import module` không trao quyền truy cập cho caller; `--add-exports`/`--add-opens` không phải cách sửa thông thường để “nhập cho gọn” một internal API.

## 10. Thực hành G — Compact source files ở JDK 25 đã tự import `java.base`

**Một đặc điểm của JDK 25 (JEP 512):** trong **compact source file với instance main method**, compiler tự coi source như đã có một **on-demand module import của `java.base`**. Vì vậy có thể dùng `List`, `Map`, `Stream` mà không khai báo `import module java.base;` tường minh.

### 10.1. Ví dụ `CompactModuleDemo.java`

```java
void main() {
    List<String> words = List.of("java", "module", "imports");
    Map<String, Integer> sizes = Map.of(
            "java", 4, "module", 6, "imports", 7);

    System.out.println(words);
    System.out.println(sizes.get("module"));
}
```

Đứng tại thư mục có file, chạy bằng **JDK 25+**:

```bash
java CompactModuleDemo.java
```

Output:

```text
[java, module, imports]
6
```

**Điều gì đang xảy ra?** `void main()` không nằm trong một `class` do người học đặt tên; đây là **compact source file** đã chính thức ở Java 25. Java compiler coi module import `java.base` là **implicit** trong compact compilation unit. Đây là hành vi của **mẫu source này**, không có nghĩa mọi ordinary Java class đều tự import toàn bộ `java.base`.

### 10.2. Đối chiếu với ordinary source

File **`OrdinaryClass.java`**:

```java
public class OrdinaryClass {
    public static void main(String[] args) {
        // CỐ Ý SAI nếu thiếu import: List không tự có simple name
        // List<String> names = List.of("a");
        System.out.println("Ordinary class");
    }
}
```

Để dùng `List` trong ordinary source, bạn phải thêm một trong các import:

```java
import java.util.List;
```

hoặc:

```java
import module java.base;
```

**Không nhầm “import module final” với “compact sources final”**: hai tính năng đều chính thức trong JDK 25 nhưng là hai JEP khác nhau. Khi học `import module`, dùng **ordinary class** như `FruitCountModule` để thấy rõ tác dụng cú pháp; còn compact source đã có import `java.base` ngầm nên không thể dùng nó để chứng minh import statement là cần thiết.

### 10.3. Khi nào dùng compact source?

Phù hợp để nhập môn, thử ý tưởng, ví dụ nhỏ trong tài liệu. Với hệ thống lớn có package APIs, tests, dependency injection, modular builds và deployment, ordinary classes hoặc named modules thường thể hiện architecture rõ ràng hơn. **Không coi compact source là “phiên bản thay thế” cho mọi Java application**, cũng không suy nó tự đọc mọi module ngoài `java.base`.

## 11. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
|---|---|---|
| `class, interface, enum, or record expected` gần `import module` | Đặt import giữa method/class hoặc sai vị trí source. | Đặt `import module M;` ở đầu compilation unit, sau `package`. |
| `not a statement`/lỗi syntax ở `import module` | Compiler/source level quá cũ (ví dụ JDK 21, hoặc `--release 21`). | Dùng JDK 25+ với `--release 25`; IDE language level đồng bộ. |
| `module not found` khi import `java.util` | `java.util` là **package**, không phải module. | Dùng `import java.util.*;` hoặc `import module java.base;`. |
| `module not found: java.se` hoặc module not resolved ở unnamed module | `java.se` không nằm trong default root module set. | Thêm `--add-modules java.se` cho compiler/launcher tương ứng. |
| `reference to List is ambiguous` | `java.util.List` và `java.awt.List` đều được import qua modules. | `import java.util.List;` hoặc viết `java.util.List` đầy đủ. |
| `reference to Date is ambiguous` | `java.sql.Date` và `java.util.Date`. | Explicit `import java.sql.Date;` hoặc dùng `java.time.LocalDate`. |
| `reference to Label is ambiguous` | `java.lang.classfile.Label` và `java.awt.Label`. | Chỉ rõ `java.awt.Label`/single-type import. |
| `package is not visible` / module không đọc package | `module-info.java` thiếu `requires` hoặc package không exported. | Sửa module graph/public API, không chỉ đổi import syntax. |
| `cannot find symbol: entry` | `import module java.base` không nhập `Map.entry` static method. | Viết `Map.entry(...)` hoặc thêm `import static java.util.Map.entry;`. |
| `cannot find symbol: Entry` | Nested interface không tự có simple name vì module import. | Viết `Map.Entry` hoặc import `java.util.Map.Entry`. |
| Chạy với JRE/image tối giản báo thiếu module/class | Runtime `jlink` không chứa module bạn dùng hoặc version không tương thích. | Kiểm tra `java --list-modules`, dependency graph, xây image đủ modules. |
| Build CI báo `invalid source release: 25` | `javac` quá cũ. | Kiểm tra `javac -version`, JDK toolchain và Maven/Gradle compiler plugin. |
| Local chạy nhưng server không chạy | Chạy bằng runtime cũ hơn target classfile hoặc khác module graph. | Pin Java runtime phù hợp, log versions/launcher args và integration tests. |
| `java --add-modules java.se` không hiệu quả | Compile chưa resolve `java.se` hoặc JDK image thiếu module. | Đồng bộ compile/run flags và kiểm tra module có trong image. |

### 11.1. Dùng `java --describe-module` để tự xác minh

```bash
java --list-modules
java --describe-module java.base
java --describe-module java.sql
java --describe-module java.se
```

Bạn có thể tìm:

- **`exports`**: những packages module public ra ngoài.
- **`requires transitive`**: nguồn gốc transitive readability/imports.
- **`uses`/`provides`**: service mechanisms, **không phải** danh sách types mà module import tự tạo static values.

**Không tự parse output như một contract machine-readable ổn định** nếu bạn đang viết build automation. Với quyết định kiến trúc, đọc module descriptors và Javadoc/JLS; với tự động hóa, dùng Java module APIs khi cần.

### 11.2. `import module` không đổi runtime behavior

Nếu hai source files chỉ khác imports và cùng API calls, thường kết quả/runtime behavior **không đổi**. Khi nâng JDK mà thấy hiệu năng hay memory khác đi, cần xem compiler/runtime/dependencies/GC/JIT/modules đã thay đổi gì, không quy mọi chênh lệch cho một từ khóa `import module`.

**Cách chẩn đoán:** tách **compiler error** về simple names/visibility khỏi **runtime error** về classfile, missing module, class loading và deployment.

### 11.3. Biên dịch preview của Java 23 không còn cần thiết

Các tutorial năm 2024 có thể hướng dẫn:

```text
# Historical context only — JDK 23 preview:
javac --enable-preview --release 23 Demo.java
java --enable-preview Demo
```

**Đừng áp dụng máy móc** cho JDK 25/27. `import module` đã final, nên lệnh cho source ổn định là:

```bash
javac --release 25 FruitCountModule.java
java FruitCountModule
```

Nếu project còn sử dụng **preview API khác**, hãy tách rõ lý do bật `--enable-preview` và biên dịch theo **preview của JDK hiện tại**; không phải do module imports.

### 11.4. Điều không nên làm để “sửa nhanh”

- Không thêm `--add-exports java.base/jdk.internal...=ALL-UNNAMED` để tiếp cận internal APIs chỉ vì một module import báo lỗi.
- Không trộn compiled classes cho release Java 25 vào JDK 21 runtime và cố đổi `--source`/`--target` chỉ ở launcher.
- Không chuyển `requires transitive` để giải quyết tên `List` bị trùng — nó có thể làm **rộng dependency contract** mà vẫn không xử lý ambiguous imports.
- Không “import mọi module cho tiện” trong ứng dụng server: source sẽ khó đọc và module image có thể lớn hơn mức cần thiết.
- Không cho rằng `import module java.se` đồng nghĩa `open module` hoặc tự cấp quyền native/reflective access.

## 12. Quy trình build và CI cho dự án Java 25+

### 12.1. Kiểm tra toolchain trước khi chạy bài

Trước khi chạy các file `*.java` trong thư mục thực hành:

```bash
java -version
javac -version
java --list-modules
```

Với project thực, nên **pin JDK vendor/build và major version** trong toolchain cấu hình Maven/Gradle/CI agent, thay vì dựa ngẫu nhiên vào `java` trên PATH. Điều này giúp tránh tình huống máy developer compile được Java 25 còn build agent dùng JDK 21.

### 12.2. Quy trình compile tối thiểu cho từng bài

**Bài A/B — ordinary classpath programs:**

```bash
javac --release 25 FruitCountExplicit.java
javac --release 25 FruitCountModule.java
javac --release 25 StaticMembersDemo.java
javac --release 25 NestedTypesDemo.java

java FruitCountExplicit
java FruitCountModule
java StaticMembersDemo
java NestedTypesDemo
```

**Bài C/D — SQL và ambiguity đã sửa:**

```bash
javac --release 25 SqlImportDemo.java
javac --release 25 ResolvedList.java
java SqlImportDemo
java ResolvedList
```

**Bài E — `java.se` root resolution:**

```bash
javac --release 25 --add-modules java.se SeImportsDemo.java
java --add-modules java.se SeImportsDemo
```

**Bài F — named module:**

```bash
# Chạy bên trong thư mục named-project/.
javac --release 25 --module-source-path src -d out -m tutorial.report
java --module-path out -m tutorial.report/tutorial.report.ReportApp
```

**Bài G — compact source:**

```bash
java CompactModuleDemo.java
```

**Lưu ý:** Đây là các lệnh minh họa cho **từng nhóm file nguồn đã được người học tạo riêng**. Nếu chúng cùng nằm trong một thư mục, **không** chạy `javac *.java` vì các file `AmbiguousList.java`/`AmbiguousDate.java` cố ý sai sẽ khiến compilation bị lỗi. Dùng file cụ thể hoặc tách `positive-tests` và `negative-tests`.

### 12.3. Kiểm tra JDK 25 và JDK 27

Ma trận tối thiểu:

| Job | Compiler | Target | Runtime | Điều kiện |
|---|---|---|---|---|
| **Baseline LTS** | JDK 25 | `--release 25` | JDK 25 | Các bài A–G thành công, không preview. |
| **Backward-target trên JDK mới** | JDK 27 | `--release 25` | JDK 25 hoặc 27 theo môi trường test | Source chỉ dùng cú pháp/API Java 25 public, kiểm tra binary compatibility và behavior. |
| **Java 27 baseline** | JDK 27 | `--release 27` | JDK 27 | Cú pháp vẫn chính thức, kiểm tra lỗi trùng tên do các API mới. |
| **Negative tests** | JDK 25/27 | Đúng release | Không chạy | Compile các file intentionally broken **phải fail đúng loại lỗi**, không coi fail là regression bất ngờ. |
| **Module image tối giản** | JDK 25/27 | Project target | Bundled runtime riêng | Các module cần thiết thực sự có trong runtime image; compile-only pass chưa đủ. |

**Không sử dụng `--enable-preview` chỉ để hỗ trợ `import module`.** Nếu hệ thống bật preview vì một feature **khác** như Structured Concurrency đang preview trên JDK 27, ghi rõ feature đó trong build policy; không gán cờ preview cho JEP 511 đã final.

### 12.4. Maven/Gradle: chính sách hơn là một lệnh “thần kỳ”

Ở dự án Maven, thuộc tính:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
```

giúp xác định Java release target **nếu Maven Compiler Plugin và JDK toolchain tương thích**. Với Gradle, dùng **Java toolchain** chỉ định Java 25 cùng compiler options phù hợp. Khi build **named modules**, cần cấu hình module path/source set/output tương ứng, **không** cho rằng chỉ đổi một property là JPMS tự hoạt động.

**Đừng dùng `sourceCompatibility = 23` rồi yêu cầu `import module` được final**: syntax này ở 23 là preview, còn ở 25 là final. Chọn source/release và runtime đúng mức hỗ trợ mà sản phẩm cam kết.

### 12.5. Kiểm tra để phát hành an toàn

**CI nên kiểm tra:**

- [ ] `javac` dùng JDK 25 hoặc build phù hợp bản target; IDE/compiler plugin nhận syntax module import.
- [ ] Không có `--enable-preview` vô tình chỉ vì module imports.
- [ ] Toàn bộ source file uses `import module` đều được định nghĩa **minimum Java version 25** nếu cú pháp final là yêu cầu.
- [ ] Test các ca **ambiguous imports** và có explicit type imports nếu cần.
- [ ] Named modules khai báo `requires` theo đúng dependency graph; không chỉ dựa vào source imports.
- [ ] Module resolution flags (`--add-modules java.se` khi thực sự cần) đúng ở compiler và runtime.
- [ ] Runtime image/container có các modules cần cho app (ví dụ `java.sql`/`java.desktop`) và không giả định all JDK modules luôn có.
- [ ] Không thêm `--add-opens`/`--add-exports` hoặc `ALL-UNNAMED` một cách không kiểm soát để “sửa” cú pháp.
- [ ] Các module third-party được pin phiên bản; exports, service providers và automatic module names có regression tests.
- [ ] Có integration tests cho startup/module graph sau nâng JDK, không chỉ đơn vị `javac`.

## 13. Ma trận kiểm thử đúng/sai có chủ đích

Một **bài thực hành module import tốt** cần **hai nhóm test**:

1. **Positive tests:** chương trình compile và chạy với output xác định.
2. **Negative tests:** chương trình **cố tình có compile error** và người học giải thích **tại sao**.

| Test | File / hành động | Kết quả mong đợi | Điều học được |
|---|---|---|---|
| **P1** | `FruitCountExplicit` và `FruitCountModule` | Cùng `{apple=2, pear=2, melon=1}` | Một module import thay nhiều type imports, không đổi logic. |
| **P2** | `StaticMembersDemo` | `[a=1]` | `Map.entry` không được static-import tự động. |
| **P3** | `NestedTypesDemo` | `key=9` | Dùng `Map.Entry` cho nested type. |
| **P4** | `SqlImportDemo` | Hai dòng dates/logger đúng | Module `java.sql` và transitive readable exports. |
| **P5** | `ResolvedList` | List + `blue=255` | Explicit import giải quyết `java.awt.List` vs `java.util.List`. |
| **P6** | `SeImportsDemo` với flags | Dates + `Blue=255` | `java.se` và module resolution. |
| **P7** | `ReportApp` trong `tutorial.report` | Report/logger đúng | `requires` và `import module` khác nhau. |
| **P8** | `CompactModuleDemo` | `[java, module, imports]` rồi `6` | Compact source tự import `java.base`. |
| **N1** | `import module java.util;` | **Compile fail** | Package không phải module. |
| **N2** | `AmbiguousDate.java` | Compile fail vì simple `Date` trùng. | Explicit type import/qualified name. |
| **N3** | `AmbiguousList.java` | Compile fail vì simple `List` trùng. | Multi-module imports tăng ambiguity. |
| **N4** | Xóa `requires java.sql;` trong named module | Compile fail | Named module phải **đọc module**. |
| **N5** | Build syntax final với `--release 21` | Compile fail | Release target thấp hơn syntax final JDK 25. |
| **N6** | Không resolve `java.se` ở unnamed module | Có thể fail do module không thuộc default roots. | `--add-modules` và import là hai trách nhiệm. |

### Những tiêu chí vượt qua bài tập

Học viên **không chỉ làm program in đúng output**, mà phải:

- Mô tả được **type origin module/package** của `Map`, `Logger`, `Color`, `Date` và `LocalDate`.
- Chỉ ra **source-level import** không cấp thêm quyền truy cập internal packages.
- Chứng minh được **`requires java.sql` trong named module** là cần thiết bằng cách xóa/khôi phục descriptor.
- Giải thích khác nhau giữa **module import**, **package wildcard** và **static import**.
- Phân loại lỗi **name ambiguity**, **module readability**, **missing module image** và **Java source level**.
- Chọn import style theo codebase thay vì tuyên bố “module imports luôn tốt hơn explicit imports”.

### Kiểm tra thêm với hệ thống có nhiều JDK

Nếu một đội vẫn hỗ trợ **Java 21 runtime** đồng thời muốn dùng source Java 25, có ba lựa chọn thực tế:

1. Giữ source target `--release 21` và **không dùng `import module`** trong phần phải chạy Java 21.
2. Nâng minimum runtime của module/product lên **JDK 25**, cập nhật deployment docs và CI tests.
3. Tách source set/artifacts theo release nếu thực sự cần nhiều baseline, có tests **cho từng artifact**.

**Không** chỉ dùng bytecode rewriter để hạ classfile major version: syntax và API compatibility còn liên quan semantics và compiler. Hãy chọn release target đúng từ đầu.

## 14. Bài tập tự làm: từ cơ bản đến tình huống dự án thật

### Bài tập 1 — Rút gọn imports mà giữ behavior

Cho source:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class ExerciseOne {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>(
                List.of("An", "Binh", "Chi"));
        Map<Integer, List<String>> byLength = names.stream()
                .collect(Collectors.groupingBy(String::length));
        System.out.println(byLength.get(3).contains("Chi"));
    }
}
```

**Yêu cầu:** thay import statements bằng **`import module java.base;`**, không sửa thân class. Dự đoán output, compile `--release 25` và giải thích vì sao vẫn dùng được `List`, `Map`, `ArrayList`, `Collectors`.

**Đáp án:** thay năm dòng import bằng:

```java
import module java.base;
```

Chương trình in `true` vì `"Chi"` có độ dài 3. `Stream` trong source được import nhưng không thực sự gọi theo simple type name trong method; **loại import không sử dụng** trong phiên bản trước cũng là một cải tiến readability riêng. Module import không làm chương trình chạy nhanh hơn chỉ vì giảm số dòng.

### Bài tập 2 — Thiết kế lại để tránh ambiguity

Một chương trình import:

```java
import module java.base;
import module java.desktop;
```

và cần cả hai kiểu `java.util.List` (collection) và `java.awt.List` (UI widget).

**Yêu cầu:** chọn cách viết source ít lỗi nhất, nhất là khi refactor.

**Đáp án khuyến nghị:** chọn một kiểu bằng single-type import `import java.util.List;`, còn kiểu AWT viết **`java.awt.List` đầy đủ** ở nơi cần. Hoặc dùng **fully qualified names cho cả hai** nếu file rất dễ nhầm. Đừng cố làm cả hai có cùng simple name `List` trong cùng scope — Java không có alias syntax `import x as y` như một số ngôn ngữ khác.

### Bài tập 3 — Xác định ý nghĩa transitive imports

Bạn có:

```java
import module java.sql;
```

**Hỏi:** vì sao có thể truy cập `Logger` mà không viết `import java.util.logging.Logger;`? Có đúng là mọi class trong module `java.logging` đều được nhập bất kể package visibility không?

**Đáp án:** `java.sql` phụ thuộc **`requires transitive java.logging`**; module import có thể đưa **public top-level types từ các exported packages** của module đọc được theo transitive relation vào lookup. **Không** phá `exports`, qualified exports hay visibility của Java.

### Bài tập 4 — Unnamed và named modules

Cho một file `Demo.java` trong classpath có `import module java.sql;`. Sau đó chuyển vào một **named module `demo.app`** với `module-info.java`.

**Yêu cầu:** thêm khai báo cần thiết để code tiếp tục dùng `java.sql.Connection`. Giải thích tại sao thiếu khai báo lại compile fail.

**Đáp án:**

```java
module demo.app {
    requires java.sql;
}
```

`import module java.sql;` ở source **không thay** `requires java.sql;`. Với classpath/unnamed module, nhiều JDK standard modules đã được resolved theo default roots; nhưng named module cần **explicit readable dependency** theo JPMS.

### Bài tập 5 — `java.se` có quá tiện?

Thử:

```java
import module java.se;
```

**Hỏi:** vì sao chương trình unnamed module cần `--add-modules java.se` khi compile/run theo hướng dẫn? Vì sao có thể làm xuất hiện ambiguity dù ban đầu code chỉ có `import module java.base;`?

**Đáp án:** `java.se` là **aggregator** không mặc định là root cho unnamed module; `--add-modules java.se` để resolve nó. `java.se` kéo nhiều exported packages từ các Java SE modules, bao gồm desktop/SQL, khiến simple types như `List`/`Date` có thể trùng. Nếu muốn import ít hơn và rõ phạm vi, dùng module nhỏ hơn.

### Bài tập 6 — Viết một negative test có ích

Trong thư mục riêng, tạo file:

```java
import module java.base;
import module java.desktop;

public class FailingImport {
    List<String> values;
}
```

**Yêu cầu:** xác nhận `javac --release 25 FailingImport.java` bị từ chối vì `List` ambiguous. Thêm `import java.util.List;`, biên dịch lại và xác nhận compile pass. Sau đó đổi member thành `java.awt.List values;` để xem **qualified type name** giải quyết vấn đề khác với import như thế nào.

**Không** giữ file cố ý lỗi trong main source set của dự án thực hoặc lẫn với bộ sản phẩm phát hành.

### Bài tập 7 — Gắn module import vào pipeline có version policy

Một doanh nghiệp có thư viện đang hỗ trợ **Java 21 LTS**, nhưng nhóm mới đề xuất `import module java.base;` để giảm 20 dòng imports trong một file.

**Quyết định đúng không phải tự động “đồng ý”.** Hãy lập phương án:

- Nếu phải giữ Java 21: tiếp tục explicit imports/`package.*` compatible, không dùng cú pháp final Java 25.
- Nếu nâng baseline Java 25: cập nhật minimum runtime, compiler toolchain, CI test matrix và document migration.
- Nếu muốn thử trước: tạo branch/sandbox dùng JDK 25, kiểm tra source và API compatibility, không ép toàn bộ sản phẩm dùng JDK mới chỉ vì style.

**Kết luận bài tập:** lợi ích cú pháp là một yếu tố, không thay thế yêu cầu compatibility/supported runtime.

## 15. Câu hỏi ôn tập và đáp án ngắn

### 15.1. Câu hỏi

1. `import module` lần đầu xuất hiện ở bản Java nào, và chính thức từ bản nào?
2. JDK 25 có cần `--enable-preview` cho `import module java.base;` không?
3. `import module java.base;` khác `import java.util.*;` ở phạm vi nào?
4. `import module java.sql;` có thể đưa type từ module `java.logging` vào scope vì sao?
5. `import module M;` có tự thêm `requires M;` vào `module-info.java` không?
6. Module import có nhập các `private` class hoặc non-exported packages không?
7. Module import có nhập static members để gọi trực tiếp `entry()` thay `Map.entry()` không?
8. Vì sao `Map.Entry` thường phải viết qua `Map.` dù đã có module import?
9. Tại sao `List` ambiguous khi cùng import `java.base` và `java.desktop`?
10. Một `import java.util.List;` có thể giải quyết ambiguity do module imports không?
11. `import java.util.*;` có thể shadow module import theo JLS Java 25 không?
12. `java.sql.Date` và `java.util.Date` có cùng simple name không? Dùng loại nào cho business domain ngày thuần?
13. `import module java.se;` có bao gồm các exported APIs của `java.base` không?
14. Vì sao unnamed module cần chú ý `--add-modules java.se`?
15. `java.se` có bảo đảm import được incubator `jdk.incubator.vector` không?
16. Compact source file với `void main()` ở JDK 25 có cần tự viết `import module java.base;` không?
17. Ordinary class có được implicit module import `java.base` giống compact file không?
18. Trong named module, muốn dùng `java.sql.Connection` cần khai báo gì trong descriptor?
19. Khi có syntax error ở `import module` trên JDK 25, những version settings nào cần kiểm tra?
20. Nếu project cần chạy Java 21, có thể chọn `--release 25` để có syntax final nhưng vẫn chạy 21 không?
21. `import module java.desktop;` có làm mọi chương trình Java tự có GUI không?
22. Tại sao không nên dùng `--add-exports` để sửa lỗi simple name `List` ambiguous?
23. Có nên thay mọi explicit imports bằng module imports trong thư viện public không?
24. Khi nâng từ JDK 25 lên JDK 27, tại sao vẫn cần compilation tests dù import syntax đã final?

### 15.2. Đáp án định hướng

| Nhóm | Trả lời |
|---|---|
| **1–3** | JDK 23 preview **JEP 476**, JDK 25 **final JEP 511**; không cần preview flag; `java.base` nhiều exported packages. |
| **4–6** | `requires transitive` tạo readability xuyên module, chỉ public types trong exported packages; `import` không thay `requires`. |
| **7–8** | Không tự import static members/nested simple types; viết `Map.entry`, `Map.Entry` hoặc import phù hợp. |
| **9–11** | `java.awt.List` vs `java.util.List`; single-type import ưu tiên rõ; package on-demand có shadowing theo JLS. |
| **12–15** | `Date` trùng, domain nên ưu tiên `java.time.LocalDate`; `java.se` aggregator cần root resolution trong unnamed module, không bao gồm mọi incubator/JDK modules. |
| **16–18** | Compact file đã implicit import `java.base`; ordinary class không; named module cần `requires java.sql;`. |
| **19–21** | Xem javac/JDK source level/release; classfile 25 không chạy trên Java 21; import không tự khởi tạo GUI. |
| **22–24** | Ambiguity là name lookup, không phải exports; cân nhắc style/minimum runtime; JDK mới có thể thêm tên public làm phát sinh ambiguity. |

### 15.3. Từ khóa nên ghi nhớ

| Từ khóa | Diễn giải ngắn |
|---|---|
| **Compilation unit** | Một đơn vị source Java có thể chứa package declaration, imports và declarations. |
| **Module** | Nhóm packages có descriptor/dependencies/exports, là đơn vị của JPMS. |
| **Exported package** | Package được module cho phép code bên ngoài truy cập theo chính sách exports. |
| **Single-module-import** | `import module M;` nhập public top-level types từ exported packages theo nhu cầu. |
| **On-demand import** | Chỉ đưa các type names vào cơ chế lookup khi được dùng; không nạp mọi class ngay khi khởi động. |
| **Readability** | Module `A` được phép đọc public APIs exported từ module `B` nếu graph quy định. |
| **`requires transitive`** | Public module dependency khiến modules đọc module hiện tại cũng đọc dependency transitively. |
| **Unnamed module** | Module ngầm của code chạy trên classpath khi không có named module descriptor. |
| **Named module** | Module có identity và descriptor `module-info.java`, chạy qua module path. |
| **Shadowing** | Import/declaration có ưu tiên che tên được nhập on-demand ở ngữ cảnh khác. |
| **Ambiguous reference** | Compiler không chọn được một type từ nhiều candidates cùng simple name. |
| **`--release`** | Chọn source language/API/classfile target tương ứng bản Java. |
| **`--add-modules`** | Điều chỉnh root modules để module resolution bổ sung modules cần thiết. |

## 16. Tài liệu chính thức và tổng kết

### 16.1. JEP và trạng thái phiên bản

- [OpenJDK — JEP 476: Module Import Declarations (Preview)](https://openjdk.org/jeps/476): **JDK 23**, giới thiệu cú pháp `import module M;` để giảm số imports khi dùng packages từ một module.
- [OpenJDK — JEP 494: Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): **JDK 24**, tinh chỉnh ưu tiên của type-import-on-demand so với module import và `java.se` transitive dependency trên `java.base`.
- [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511): **JDK 25**, chính thức hóa tính năng, không còn yêu cầu `--enable-preview`.
- [Oracle — Java Language Changes, JDK 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): bảng xác nhận module imports là **permanent** ở Java 25 sau hai vòng preview.
- [Oracle — Java Language Changes, JDK 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): trạng thái kế thừa của các language features trong Java mới.

### 16.2. Hướng dẫn import và Java Language Specification

- [Oracle — Module Import Declarations, JDK 25](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): nguồn thực hành quan trọng nhất; minh họa `java.base`, `java.sql`, ambiguity `List`/`Label`, shadowing, `java.se` và `--add-modules`.
- [Oracle — Module Import Declarations, JDK 26](https://docs.oracle.com/en/java/javase/26/language/module-import-declarations.html): đối chiếu cùng cách dùng trên release sau JDK 25.
- [JLS Java SE 25 — `7.5.5 Single-Module-Import Declarations`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): định nghĩa chuẩn về public top-level types, exports, readability, transitive requires, name collisions và examples.
- [JLS Java SE 25 — `7.7 Module Declarations`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): phân biệt `requires`, `requires transitive` và module exports.
- [Oracle — Compact Source Files and Instance Main Methods, JDK 25](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): compact source files implicit `import module java.base;` từ JDK 25 (JEP 512).
- [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): lý do implicit module import cho chương trình nhập môn.

### 16.3. Tooling và module graph

- [Oracle — `javac` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `--module-source-path`, `--add-modules`, cách compiler giới hạn API theo target.
- [Oracle — `java` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `--module-path`, `-m`, `--add-modules`, `--list-modules`, `--describe-module`.
- [Oracle — Module System, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html): các API runtime để đọc module descriptors và module resolution.
- [Oracle — `java.sql` Module, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/module-summary.html): exported SQL APIs và transitive requires tới các module liên quan.
- [Oracle — `java.se` Module, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.se/module-summary.html): module tổng hợp Java SE, transitive dependencies.
- [Oracle — `java.base` Module, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/module-summary.html): các packages `java.util`, `java.util.function`, `java.util.stream` và nhiều APIs cơ sở.
- [Oracle — `java.desktop` Module, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/module-summary.html): lý do các types `java.awt.List`/`Label` có thể cạnh tranh với names từ `java.base`.

### 16.4. Tổng kết bằng bốn nguyên tắc

**Một — Chọn đúng JDK:** bài học Java 23 giới thiệu một ý tưởng preview, nhưng **JDK 25 LTS/27 đã có `import module` chính thức**. Ví dụ hiện hành dùng `javac --release 25` và `java` phù hợp, **không cần preview flags**.

**Hai — Import không phải permission:** `import module M;` tạo cơ chế tìm **public top-level types từ exported packages**, không mở private APIs, không làm tăng reflective/native access, cũng không tự sinh `requires M;` trong JPMS descriptor.

**Ba — Phạm vi càng rộng càng cần kiểm soát tên:** `import module java.base;` có thể thay nhiều imports trong các bài nhỏ; `java.sql` kéo thêm exported transitive types; `java.se` còn rộng hơn và có thể phải `--add-modules java.se`. Khi `List`, `Date` hoặc `Label` trùng, dùng **single-type import hoặc qualified name** thay vì đổi bừa module graph.

**Bốn — Kiểm tra toàn bộ chuỗi build:** source syntax final không chứng minh runtime image đầy đủ, named module đọc được dependencies hay mọi loại import đều không ambiguous. Hãy có **positive/negative compiler tests, named-module integration test và minimum runtime policy** trước khi đưa thay đổi vào sản phẩm.

**Kết quả kỳ vọng sau bài:** người học có thể tự tay thay explicit imports bằng `import module java.base;` trong chương trình Java 25, phân tích lỗi trùng tên, dựng named module đúng `requires`, dùng `java.se` có kiểm soát và giải thích chính xác **cú pháp chính thức** khác **cơ chế module resolution** ở đâu.
