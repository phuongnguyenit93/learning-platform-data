# Xử lý tên kiểu trùng và ưu tiên single-type, on-demand, module import

## 1. Vì sao `import module` dễ gây trùng tên?

Trong Java 24, `import module M;` cho phép dùng **tên ngắn của các kiểu công khai** thuộc những package mà module `M` export và những module được đọc thông qua quan hệ `requires transitive` phù hợp. Ví dụ `import module java.base;` đưa vào tầm tra cứu các kiểu trong `java.util`, `java.util.stream`, `java.util.concurrent`, `java.lang.classfile` và nhiều package khác mà `java.base` export.

Phạm vi rộng ấy hữu ích khi khám phá API JDK mới, nhưng cũng khiến các kiểu **cùng tên đơn giản** xuất hiện đồng thời. Java không tự đoán kiểu nào “hợp lý hơn” theo ngữ cảnh của constructor, generic hay giá trị gán: nếu nhiều khai báo có cùng mức ưu tiên và không bị che khuất, cách dùng tên ngắn có thể **không biên dịch được**.

Ví dụ thực tế trong JDK 24:

| Tên ngắn | Kiểu thứ nhất | Kiểu thứ hai | Nguồn |
| --- | --- | --- | --- |
| `List` | `java.util.List` (interface cho collection) | `java.awt.List` (thành phần giao diện AWT) | `java.base` và `java.desktop` |
| `Label` | `java.lang.classfile.Label` (interface trong **Class-File API chuẩn** từ JDK 24) | `java.awt.Label` (thành phần giao diện AWT) | `java.base` và `java.desktop` |
| `Element` | `javax.swing.text.Element` | `javax.swing.text.html.parser.Element` | Hai package cùng được `java.desktop` export |

Ngay cả **một** `import module java.desktop;` cũng có thể gây xung đột ở `Element`: không cần import hai module mới gặp lỗi.

### Tính năng còn áp dụng đến hiện tại

Module import là **JEP 494 – Module Import Declarations (Second Preview)** trong **Java 24**, sau khi được thử nghiệm lần đầu ở Java 23 (JEP 476). Quy tắc **package on-demand che khuất module import** là thay đổi quan trọng được bổ sung trong Java 24. Từ **Java 25**, `import module` đã **trở thành tính năng chính thức (JEP 511)** mà không thay đổi đáng kể các quy tắc ưu tiên đang học.

Vì vậy, kiến thức về xử lý xung đột tên **vẫn có giá trị** với JDK 25 trở lên. Nếu **đúng dự án/đề bài biên dịch bằng JDK 24**, phải bật preview của Java 24; nếu phát triển mới trên JDK LTS hiện còn hỗ trợ như Java 25, dùng cú pháp chuẩn, không cần bật preview chỉ vì `import module`. Java 24 là bản non-LTS cũ, không nên mặc định dùng lâu dài cho hệ thống production.

## 2. Ba kiểu import và phạm vi ảnh hưởng

| Loại | Cú pháp | Tên kiểu được đưa vào phạm vi tìm kiếm | Minh họa |
| --- | --- | --- | --- |
| **Single-type import** | `import p.Type;` | Một kiểu cụ thể, có tên chuẩn đầy đủ | `import java.util.List;` |
| **Type-import-on-demand** | `import p.*;` | Các kiểu có thể truy cập trực tiếp trong **một package** hoặc kiểu được nêu | `import java.awt.*;` |
| **Single-module import** | `import module M;` | Các kiểu công khai trong những package được module export cho mã hiện tại và qua phụ thuộc bắc cầu thích hợp | `import module java.desktop;` |

Phân biệt một số khái niệm dễ nhầm:

- `import java.util.*;` **không** tự import package con `java.util.concurrent` hay `java.util.stream`. Trong khi đó `import module java.base;` bao phủ các package được `java.base` export, bao gồm chúng.
- `import module M;` là **khai báo import của tệp nguồn** để dùng tên kiểu ngắn, **không thay thế** `requires M;` trong `module-info.java`. Mã thuộc named module vẫn phải có khả năng *read* module `M`; package và kiểu còn phải đáp ứng quy tắc `exports`/khả năng truy cập.
- Cả ba cách import đều có phạm vi trong **compilation unit (tệp nguồn)** đang chứa chúng; import của một tệp không tự được kế thừa bởi tệp Java khác.
- `import module` không mang các phương thức/field static vào phạm vi như `import static ...`. Nếu muốn dùng `PI` thay cho `Math.PI`, vẫn cần import static phù hợp.
- Việc import nhiều kiểu có tên giống nhau bằng **on-demand/module import** chưa nhất thiết gây lỗi; lỗi xảy ra khi tên ngắn không thể được phân giải rõ ràng tại chỗ sử dụng.

## 3. Quy tắc ưu tiên khi tên kiểu trùng

Với các import thông thường thuộc phạm vi bài này, cách nhớ dễ nhất là:

```text
  single-type import:      import java.util.List;
             ↓ ưu tiên hơn
  type-import-on-demand:   import java.awt.*;
             ↓ ưu tiên hơn
  single-module import:    import module java.base;

  Nhiều ứng viên cùng mức, không có khai báo che khuất:
              → ambiguous name → compile-time error tại nơi sử dụng
```

Các quy tắc chính trong **JLS 24, `6.4.1 – Shadowing**:

1. **Single-type import che khuất type-on-demand và module import** cùng tên. Ví dụ `import java.util.List;` khiến `List` là `java.util.List` ngay cả khi có `import java.awt.*;` và `import module java.desktop;`.
2. **Type-import-on-demand che khuất module import** cùng tên. Ví dụ `import java.awt.*;` khiến `List` là `java.awt.List` khi xung đột với `java.util.List` được đưa vào qua `import module java.base;`.
3. **Hai type-import-on-demand khác package không tự che khuất nhau**: `import java.awt.*;` cộng `import java.util.*;` khiến `List` mơ hồ nếu không có lựa chọn mạnh hơn.
4. **Hai module import cũng không tự phân xử**: `import module java.base;` cộng `import module java.desktop;` khiến `List` có hai ứng viên. Thứ tự hai dòng import không quyết định kết quả.
5. **Kiểu nằm trong `java.lang` thường có ưu tiên hơn kiểu cùng tên chỉ được module import**: với ordinary compilation unit, ngôn ngữ luôn có `import java.lang.*;` ngầm, mà đây là một dạng type-import-on-demand.

Đây là **quy tắc shadowing của tên kiểu**. Không áp dụng bảng ba mức một cách máy móc cho những trường hợp có **kiểu tự khai báo, kiểu lồng, tham số kiểu, single-static import** hoặc tên trường/biến; các quy tắc phạm vi khác của Java vẫn có hiệu lực.

| Tình huống trong cùng tệp | Kết quả đối với `List` |
| --- | --- |
| Chỉ `import module java.base;` | `java.util.List` |
| `import module java.base;` và `import module java.desktop;` | Mơ hồ giữa `java.util.List` và `java.awt.List` khi dùng tên `List` |
| Hai module trên + `import java.util.List;` | `java.util.List`, do single-type import |
| Hai module trên + `import java.awt.*;` | `java.awt.List`, do package on-demand ưu tiên hơn module |
| Hai module trên + `import java.util.*;` | `java.util.List`, do package on-demand ưu tiên hơn module |
| Hai module trên + **cả** `import java.awt.*;` và `import java.util.*;` | Vẫn mơ hồ khi dùng `List`: hai package on-demand cùng mức |
| `import java.awt.*;` và `import java.util.List;` | `java.util.List`, do single-type ưu tiên hơn package on-demand |
| Hai `import java.awt.List;` và `import java.util.List;` | **Lỗi ngay tại khai báo import**, vì hai single-type import khác nhau có cùng tên ngắn |

**Không có ưu tiên dựa vào vị trí dòng import.** Đưa `import java.util.*;` lên trước `import java.awt.*;` hoặc ngược lại không làm mất xung đột.

## 4. Ví dụ 1 – Hai module dẫn đến lỗi trùng `List`

Tạo tệp **`ModuleConflict.java`**:

```java
import module java.base;
import module java.desktop;

public class ModuleConflict {
    public static void main(String[] args) {
        List names = null; // LỖI: List không rõ là loại nào
        System.out.println(names);
    }
}
```

Ở đây `java.base` export `java.util` và `java.desktop` export `java.awt`. Khi compiler gặp **`List`**, cả `java.util.List` lẫn `java.awt.List` đều phù hợp về *tên*.

Biên dịch bằng JDK 24:

```shell
javac --enable-preview --release 24 ModuleConflict.java
```

Chương trình **không biên dịch**; nội dung thông báo có thể khác tùy bản compiler, nhưng bản chất là *reference to List is ambiguous*. Đổi `List names = null` thành `List<String> names` **không phải** cách đáng tin để giải xung đột: Java không dùng dấu generic để tự chọn import.

Để sửa, chọn một trong ba cách có chủ đích:

1. **Single-type import** cho `List` sẽ dùng thường xuyên.
2. **Type-import-on-demand** cho package cần ưu tiên nếu có nhiều kiểu liên quan.
3. **Tên đầy đủ (fully qualified name)** đúng tại vị trí cần cả hai kiểu.

## 5. Ví dụ 2 – Single-type import thắng cả on-demand lẫn module import

Tệp **`SingleTypeWins.java`**:

```java
import module java.base;
import module java.desktop;
import java.awt.*;         // on-demand: có java.awt.List
import java.util.List;     // single-type: chọn rõ java.util.List

public class SingleTypeWins {
    public static void main(String[] args) {
        List<String> fruits = List.of("apple", "banana");
        java.awt.List widget = null; // loại còn lại, ghi tên đầy đủ

        System.out.println(fruits);
        System.out.println("widget = " + widget);
    }
}
```

Chạy bằng JDK 24:

```shell
javac --enable-preview --release 24 SingleTypeWins.java
java --enable-preview SingleTypeWins
```

Đầu ra:

```text
[apple, banana]
widget = null
```

Giải thích: tuy `import java.awt.*;` cũng đưa tên `List` vào phạm vi tìm kiếm và các module import có thể cung cấp cả hai kiểu, **`import java.util.List;` che khuất các ứng viên khác**. Ở nơi cần kiểu AWT, `java.awt.List` vẫn có thể viết bằng tên đầy đủ nếu module/package cho phép truy cập.

## 6. Ví dụ 3 – Package on-demand thắng module import

Tệp **`PackageOnDemandWins.java`**:

```java
import module java.base;
import module java.desktop;
import java.awt.*;

public class PackageOnDemandWins {
    public static void main(String[] args) {
        List awtList = null;      // java.awt.List
        Label awtLabel = null;    // java.awt.Label

        java.util.List<String> values =
                java.util.List.of("one", "two");

        System.out.println(List.class.getName());
        System.out.println(Label.class.getName());
        System.out.println(values);
    }
}
```

```shell
javac --enable-preview --release 24 PackageOnDemandWins.java
java --enable-preview PackageOnDemandWins
```

Kết quả mong đợi:

```text
java.awt.List
java.awt.Label
[one, two]
```

**Vì sao đây là ví dụ đặc trưng của Java 24?**

- `java.awt.List` và `java.awt.Label` đến từ `import java.awt.*;`; cả hai che khuất `List` và `Label` vốn được module import cung cấp.
- `java.util.List` đến từ `java.base`; `java.lang.classfile.Label` cũng đến từ `java.base` và là một phần **Class-File API chính thức trong Java 24**. Hai loại `Label` có mục đích hoàn toàn khác nhau.
- Dòng `java.util.List.of(...)` dùng tên đầy đủ để chọn collection, trong khi `List.class` lúc này **là AWT List**.
- Ví dụ chỉ tham chiếu kiểu AWT qua biến null và `.class`, nên không cần tạo cửa sổ đồ họa; có thể dùng để học trên máy không có màn hình.

Hãy chú ý tình huống dễ mắc: nếu sau `import java.awt.*;` mà viết `List<String> values = ...`, compiler sẽ xử lý `List` như **`java.awt.List` không phải generic**, rồi báo lỗi kiểu. Cách sửa là dùng `java.util.List` hoặc thêm `import java.util.List;`.

### `java.lang` cũng được import theo cơ chế on-demand

Với source file thông thường, Java tự xem như đã có `import java.lang.*;`. Vì thế các tên trong `java.lang`, ví dụ `String` và `System`, vẫn hoạt động và có **mức che khuất tương ứng package on-demand** so với kiểu trùng tên chỉ từ module import. Không cần tự thêm `import java.lang.*;`.

## 7. Ví dụ 4 – Hai package on-demand vẫn mơ hồ

Tệp **`TwoPackagesConflict.java`**:

```java
import java.awt.*;
import java.util.*;

class TwoPackagesConflict {
    List items; // LỖI: java.awt.List hay java.util.List?
}
```

Ở trường hợp này, **không cần import module** vẫn gặp xung đột. Hai package on-demand có cùng ưu tiên đối với `List`. Thêm `import module java.base;` **không** giải quyết lỗi vì module import nằm ở mức thấp hơn.

Sửa tệp:

```java
import java.awt.*;
import java.util.*;
import java.util.List; // lựa chọn rõ ràng

class TwoPackagesConflict {
    List<String> items = List.of("A", "B");
    java.awt.List uiList;
}
```

**Trường hợp khác cần phân biệt:** nếu khai báo cùng lúc hai single-type import khác nhau như:

```java
import java.util.List;
import java.awt.List; // LỖI ngay cả khi không sử dụng List
```

compiler báo lỗi trực tiếp ở phần import. Đó là khác biệt quan trọng so với **nhiều module import/on-demand**, vốn chỉ trở thành lỗi ở chỗ tham chiếu tên ngắn mơ hồ.

## 8. Trường hợp đặc biệt và giới hạn của quy tắc ưu tiên

### 8.1. Kiểu được khai báo ngay trong source file

Nếu tệp có **khai báo top-level** mang tên `List` và đồng thời `import java.util.List;`, đó là **xung đột tại thời điểm khai báo**, không được sửa bằng quy tắc “kiểu local thắng”:

```java
import java.util.List;

class List { } // LỖI: single-type import và top-level type cùng tên
```

Ngược lại, nếu chỉ có `import module java.base;` hoặc `import java.util.*;`, một kiểu `List` do chính package/source khai báo có thể che khuất kiểu đưa vào bằng import on-demand ở phạm vi tương ứng.

### 8.2. Kiểu lồng và import static

Kiểu thành viên/kiểu lồng được khai báo trong phạm vi gần hơn có thể che khuất tên kiểu import. `import static SomeType.NestedType;` có các quy tắc riêng về single-static import. Theo JLS 24, **`import static SomeType.*;` cũng có thể che khuất kiểu cùng tên đến từ module import**. Vì thế bảng ưu tiên ở mục 3 là bản tóm tắt **cho ba hình thức import chính** trong bài, không phải toàn bộ thuật toán phân giải tên của Java.

### 8.3. Một module tự có nhiều kiểu cùng tên

`import module java.desktop;` có thể đưa cả `javax.swing.text.Element` và `javax.swing.text.html.parser.Element` vào phạm vi tìm kiếm. Để chỉ định rõ, thêm:

```java
import module java.desktop;
import javax.swing.text.Element; // chọn interface cho văn bản Swing

class ElementExample {
    Element element; // javax.swing.text.Element
    javax.swing.text.html.parser.Element htmlParserElement;
}
```

Không nên coi `import module` là cách bảo đảm “mỗi tên chỉ có một kiểu”.

### 8.4. Quyền đọc module và các package được export

`import module M;` **không** vượt qua các giới hạn đóng gói của Java Platform Module System:

- Chỉ kiểu `public` có thể truy cập trong package được export phù hợp mới được import bằng tên ngắn.
- Nếu mã thuộc **named module**, module được import phải nằm trong tập module mà module hiện tại **đọc được**; vẫn quản lý `requires` trong `module-info.java` theo thiết kế phụ thuộc.
- Với mã thuộc **unnamed module** (không có `module-info.java`), JDK chuẩn thường có sẵn các module Java SE cần cho ví dụ; một số module tổng hợp như `java.se` cần đưa vào tập module được resolve một cách tường minh.
- Import module **không thêm package trên classpath/module-path**, không thêm dependency build và không tự mở quyền truy cập vào package nội bộ.

Ví dụ `import module java.se;` giúp tham chiếu API Java SE từ các module phụ thuộc bắc cầu, nhưng khi dùng trong **unnamed module**, thường cần `--add-modules java.se` vì `java.se` không thuộc tập root module mặc định:

```shell
javac --enable-preview --release 24 --add-modules java.se App.java
java --enable-preview --add-modules java.se App
```

Mẫu trên áp dụng cho **JDK 24 và khi mã thực sự chứa `import module java.se;`**, với `App.java` là tên tệp/chương trình tương ứng. Trong dự án thực tế, ưu tiên khai báo phụ thuộc module tối thiểu và import cụ thể ở nơi dễ va chạm tên.

## 9. Quy trình sửa lỗi `reference to X is ambiguous`

Khi compiler báo tên kiểu mơ hồ:

1. **Đọc hai (hoặc nhiều) tên đầy đủ** trong thông báo lỗi. Ví dụ `java.awt.List` và `java.util.List`.
2. **Xác định nguồn import** của từng ứng viên: single-type, `package.*`, `module`, `java.lang` mặc định, hoặc khai báo trong code của mình.
3. **Áp dụng đúng quy tắc che khuất**: single-type ưu tiên hơn type-on-demand, type-on-demand ưu tiên hơn module; kiểm tra có nhiều ứng viên ngang mức không.
4. **Chọn ý định nghiệp vụ**: với collection chọn `java.util.List`; với AWT widget chọn `java.awt.List`. Không chọn chỉ theo thứ tự import.
5. **Sửa bằng import cụ thể hoặc tên đầy đủ** nếu cần hai kiểu cùng tồn tại trong một tệp. Sau đó biên dịch lại.
6. **Giữ rõ phiên bản compiler**: nếu chạy trên Java 24 phải bật preview đúng phiên bản; nếu đã nâng lên Java 25+ hãy dùng tính năng chuẩn và kiểm thử lại mã.

### Bảng xử lý nhanh

| Lỗi hoặc hiện tượng | Nguyên nhân thường gặp | Cách giải quyết |
| --- | --- | --- |
| `reference to List is ambiguous` | `java.util.List` và `java.awt.List` xuất hiện từ hai module hoặc hai package on-demand | `import java.util.List;` hoặc `java.awt.List`/`java.util.List` dạng đầy đủ |
| `reference to Label is ambiguous` | `java.awt.Label` và `java.lang.classfile.Label` trong hai module | Single-type import kiểu được chọn, hoặc ghi tên đầy đủ |
| `type List does not take parameters` | `List` đang phân giải thành `java.awt.List` thay vì `java.util.List` | Chọn `java.util.List` bằng single-type import hoặc tên đầy đủ |
| Lỗi duplicate/simple name conflict ngay tại `import` | Hai single-type import khác kiểu nhưng cùng tên ngắn | Xóa một import; sử dụng fully qualified name cho kiểu còn lại |
| `module M is not read by the current module` | Module import không có quyền đọc module mục tiêu | Khai báo `requires M;` nếu là named module; kiểm tra module graph và cấu hình build |
| `import module` bị báo preview disabled trên JDK 24 | Java 24 yêu cầu preview flag | `javac --enable-preview --release 24 ...`; kiểm tra cấu hình IDE |
| IDE nhận `import module` nhưng Gradle/Maven báo lỗi | JDK/toolchain, language level hoặc compiler flags khác nhau | Đồng bộ compiler, release, preview, và runtime giữa IDE với build/CI |

## 10. Kiểm thử và nâng cấp đúng phiên bản

Chạy `SingleTypeWins.java` hoặc `PackageOnDemandWins.java` trong **JDK 24**:

```shell
javac --enable-preview --release 24 SingleTypeWins.java
java --enable-preview SingleTypeWins
```

Từ **JDK 25 trở lên**, `import module` đã là cú pháp Java chuẩn; đối với ví dụ không dùng các tính năng preview khác:

```shell
javac SingleTypeWins.java
java SingleTypeWins
```

Trên cả hai phiên bản, **các quy tắc shadowing ở Java 24 được giữ lại**. Không cố dùng compiler JDK 25 với `--enable-preview --release 24` để “kích hoạt lại” preview của JDK 24: Java chỉ hỗ trợ bật preview của phiên bản compiler hiện hành. Để kiểm tra Java 24 một cách tái lập, sử dụng chính JDK 24 hoặc môi trường build được cố định đúng phiên bản.

Các câu tự đánh giá:

1. Khi có `import module java.base; import module java.desktop;`, `List` được chọn từ đâu? **Không xác định** cho đến khi thêm khai báo phân giải hoặc viết tên đầy đủ.
2. Thêm `import java.awt.*;` vào hai module trên, `List` là kiểu gì? **`java.awt.List`**.
3. Thêm tiếp `import java.util.List;`, `List` đổi thành kiểu gì? **`java.util.List`**, do single-type import.
4. Dùng `import java.util.*; import java.awt.*;`, compiler tự ưu tiên dòng trước hay sau? **Không**; `List` vẫn mơ hồ khi dùng tên ngắn.
5. Có thể dùng cả hai `List` trong một class không? **Có**, khi dùng single-type import cho một kiểu và tên đầy đủ cho kiểu còn lại, hoặc ghi đầy đủ cho cả hai.

## Tài liệu đối chiếu chính thức

- [JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): trạng thái preview và thay đổi trong JDK 24.
- [Oracle JDK 24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html): ví dụ thực tế `List`, `Label`, import ưu tiên và cách xử lý.
- [Java 24 JLS preview — Module Import Declarations, mục 6.4.1 và 7.5.5](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html): cơ sở quy tắc shadowing và phạm vi module import.
- [Java 24 JLS — mục 7.5.1 và 7.5.2](https://docs.oracle.com/javase/specs/jls/se24/html/jls-7.html#jls-7.5): luật single-type, type-on-demand và lỗi trùng khai báo.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511) và [Oracle Java 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): tính năng chính thức từ Java 25, không thay đổi đáng kể các quy tắc nêu trên.
- [Oracle JDK 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): bật preview khi biên dịch và chạy đúng JDK.
