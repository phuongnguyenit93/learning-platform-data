# Xung đột tên kiểu và cách chọn import rõ ràng

## 1. Vấn đề: import ngắn hơn không có nghĩa tên kiểu luôn rõ ràng

Từ **JDK 25**, Java có cú pháp chính thức:

```java
import module java.base;
import module java.desktop;
```

Một câu lệnh `import module M;` đưa vào phạm vi của file nguồn những **public top-level types** được export bởi module `M` và các module có quan hệ đọc gián tiếp theo đặc tả. Nhờ vậy, ứng dụng có thể sử dụng các type như `List`, `Path`, `LocalDate` mà không phải nhập riêng từng package.

Đổi lại, một module thường export **nhiều package**, và nhiều module có thể export những type **trùng simple name**:

- `java.util.List` và `java.awt.List` đều có tên đơn giản **`List`**.
- `java.lang.classfile.Label` và `java.awt.Label` đều có tên đơn giản **`Label`**.
- **Chỉ một** `import module java.desktop;` đã có thể gây xung đột **`Element`**, vì `javax.swing.text.Element` và `javax.swing.text.html.parser.Element` cùng thuộc những package được module export.

Đây là **compile-time name ambiguity**, không phải lỗi class loading, dependency injection hay thay đổi type safety của JVM.

Bài thuộc chương **Import module** trong module `JAVA_VERSION_JAVA23` và đi sâu vào đề bài **“Xung đột tên kiểu và cách chọn import rõ ràng”**. Mục tiêu là **phát hiện xung đột, hiểu chính xác luật chọn tên và đưa ra cách sửa ít rủi ro**, không biến `import module` thành quy tắc phải dùng trong mọi Java file.

### Bối cảnh phiên bản cần phân biệt

- **Java 23 — JEP 476:** module imports được giới thiệu dưới dạng **first preview**.
- **Java 24 — JEP 494:** **second preview**, bổ sung quy tắc **type-import-on-demand được ưu tiên hơn module import** khi cùng đưa một simple name vào phạm vi.
- **Java 25 — JEP 511:** cú pháp và quy tắc trên được **chuẩn hóa (final)**.
- **Java 26–27:** cơ chế vẫn còn áp dụng dưới dạng cú pháp chuẩn, **không cần `--enable-preview`**.

Tại ngày đối chiếu **29/11/2026**, **Java 25 là bản LTS** và **Java 27 đã phát hành**. Bài dùng **ngữ nghĩa cuối cùng của JLS Java 25+**, chỉ nhắc Java 23/24 để giải thích nguồn gốc.

> **Quy tắc ưu tiên khi sửa lỗi:** nếu file có nhiều ứng viên cùng tên, cách rõ ràng nhất thường là **`import package.Type;`** cho kiểu bạn muốn, hoặc viết **`package.Type`** tại vị trí sử dụng. Không cố ép compiler tự suy ra dựa trên constructor, generic arguments hay biến được gán.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận ra lỗi **`reference to List/Label/Element is ambiguous`** và phân biệt với `cannot find symbol`/`module not found`.
2. Giải thích vì sao **module import nhập nhiều exported packages on demand**, làm tăng số ứng viên cùng simple name.
3. Phân biệt **single-type imports**, **type-import-on-demand**, **single-module-import** và **static imports**.
4. Áp dụng đúng các quy tắc **shadowing** trong JLS `6.4.1` và `7.5`.
5. Tự sửa xung đột `List`/`Label` bằng **import một kiểu**, **package wildcard** hoặc **fully qualified names**.
6. Hiểu một **module duy nhất** có thể xuất ra hai `Element` khác nhau.
7. Phát hiện trường hợp **hai single-type imports trùng tên** là lỗi ngay tại imports, không phải vấn đề giải quyết bằng cách đổi thứ tự dòng.
8. Biết sự khác biệt giữa **module readability/exports** với **name collision**.
9. Xây **positive/negative compilation tests** trên JDK 25+ và kiểm tra trong CI.
10. Chọn quy ước import phù hợp codebase lớn, thư viện đa JDK và source files cho người mới học.

## 2. Cơ sở: kiểu nào được `import module M;` đưa vào phạm vi?

Theo [JLS Java SE 25 `7.5.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5), câu lệnh:

```java
import module java.base;
```

nhập **on demand** các **public top-level classes/interfaces** thuộc những package mà module export tới module hiện tại, cộng phần export từ các module được đọc gián tiếp theo các quan hệ `requires transitive` phù hợp.

Ba điều kiện rất quan trọng:

| Điều kiện | Ví dụ | Hệ quả |
| --- | --- | --- |
| **Type là public top-level** | `java.util.List` là public top-level interface. | Có thể trở thành ứng viên cho simple name `List`. |
| **Package được export và truy cập được** | `java.base` export `java.util`. | Có thể dùng các public types trong `java.util` khi hợp lệ về module access. |
| **Module được đọc/resolve** | Named module cần khai báo `requires java.desktop;` nếu muốn đọc nó. | `import module` **không tự cấp thêm quyền** module readability. |

**Import không kéo thư viện về từ repository** và không thực thi code khi compiler nhìn thấy câu lệnh. Đây là cơ chế **compile-time name resolution**.

### 2.1. Phạm vi import thuộc một source file

JLS `7.5` nói rõ scope của import chỉ nằm trong **compilation unit** chứa dòng import. Ví dụ:

```text
src/
├── Employee.java       // import module java.base;
└── Payroll.java        // Không tự hưởng import của Employee.java
```

Nếu `Payroll.java` cần `List`, nó phải có import phù hợp (hoặc dùng fully qualified name), dù nằm cùng package với `Employee.java`.

**Không có import “toàn dự án” chỉ vì một file đã `import module`**. Mọi lệnh import tạo phạm vi cục bộ; chúng không thay đổi `module-info.java` hay các file khác.

### 2.2. Import nhiều type không đồng nghĩa chọn tất cả tại một chỗ

Khai báo:

```java
import module java.base;
import module java.desktop;
```

**không tự nó là lỗi**, mặc dù có nhiều cặp trùng tên. Lỗi xảy ra khi source **tham chiếu một simple name** mà luật giải quyết tên không chọn được duy nhất một type.

Ví dụ file chỉ in chữ cố định:

```java
import module java.base;
import module java.desktop;

public class BothImportsButNoConflict25 {
    public static void main(String[] args) {
        System.out.println("Imports alone are valid");
    }
}
```

Có nhiều candidate `List` nhưng code không dùng `List` theo simple name, nên không có ambiguity tại chỗ đó.

### 2.3. Mô hình giải quyết tên

```mermaid
flowchart TD
    A["Source dùng tên kiểu đơn giản T"] --> B["Tập type declarations đang visible"]
    B --> C{"T có declaration rõ ràng trong scope?"}
    C -->|"Có và hợp lệ"| D["Áp dụng shadowing / lookup rules"]
    C -->|"Không"| E["Xem các imports on demand"]
    E --> F{"Chỉ còn một ứng viên?"}
    F -->|"Có"| G["Resolve T"]
    F -->|"Nhiều"| H["Compile error: ambiguous"]
    F -->|"Không có"| I["Cannot find symbol / inaccessible"]
    D --> G
```

Sơ đồ là **mô hình khái niệm**, không thay thế tất cả quy tắc **shadowing, lexical scope, current package và Java Language Specification**. Cần dùng JLS khi gặp tình huống tên nested class, top-level declaration hoặc static imports đặc biệt.

## 3. Mở đầu bằng lỗi thực tế: `List` từ `java.base` và `java.desktop`

Trong Java hiện hành:

- `java.util.List` là **generic interface** chuyên chứa danh sách phần tử.
- `java.awt.List` là **AWT component class** phục vụ giao diện, không phải loại generic `List<E>` dùng cho collections.

Cả hai đều là **public top-level types** và có cùng simple name **`List`**.

### 3.1. Tệp cố ý sai `AmbiguousList25.java`

```java
import module java.base;
import module java.desktop;

public final class AmbiguousList25 {
    List<String> items = List.of("a", "b");
}
```

Trên JDK 25+:

```bash
javac --release 25 AmbiguousList25.java
```

**Kỳ vọng:** compiler trả **exit code khác 0** và báo tên `List` không rõ nghĩa; hai ứng viên đến từ `java.util` và `java.awt`.

**Đừng cố suy rằng `List<String>` chắc chắn là generic nên compiler sẽ chọn `java.util.List`.** Java giải quyết **tên type** trước khi dùng các thuộc tính type khác; ambiguity vẫn là lỗi.

### 3.2. Tại sao Java không đoán theo `List.of`?

Một số IDE có thể gợi ý sửa thành `java.util.List`, nhưng compiler **không dùng ý định của lập trình viên** như kiểu “`List.of` thuộc Collections nên chọn loại đó”. Luật tên đơn giản phải được xác định tường minh trong Java source.

Điều này bảo vệ **độ ổn định ngôn ngữ**: thêm một overload, method hoặc module mới không được làm compiler ngẫu nhiên chọn một type khác vì một chi tiết ở biểu thức sử dụng.

### 3.3. Cách sửa đơn giản nhất: import đúng một type

```java
import module java.base;
import module java.desktop;

import java.util.List;

public final class ClearList25 {
    public static void main(String[] args) {
        List<String> items = List.of("a", "b");
        System.out.println(items);
    }
}
```

Chạy:

```bash
javac --release 25 ClearList25.java
java ClearList25
```

Output:

```text
[a, b]
```

`import java.util.List;` là **single-type-import declaration**. Nó đưa một type **cụ thể** vào scope và **shadow** các candidates on-demand cùng simple name từ module imports.

**Đây là lựa chọn thường phù hợp nhất** khi class dùng `List` nhiều lần. Một dòng import riêng giúp code review biết chắc kiểu nào đang được nhắc đến.

## 4. Xung đột `Label`: class-file API và AWT cùng tồn tại

Một ví dụ khác dễ bất ngờ vì cả hai types đều có trong JDK:

| Simple name | Fully qualified type | Module | Vai trò |
| --- | --- | --- | --- |
| `Label` | `java.lang.classfile.Label` | `java.base` | Interface của **Class-File API** (final từ JDK 24). |
| `Label` | `java.awt.Label` | `java.desktop` | AWT GUI component. |

**Class-File API đã final từ JDK 24 theo JEP 484**, vì vậy đây là xung đột thật trong JDK 25–27, không phải ví dụ dựa vào preview cũ.

### 4.1. Ca âm `AmbiguousLabel25.java`

```java
import module java.base;
import module java.desktop;

public final class AmbiguousLabel25 {
    Label target;
}
```

```bash
javac --release 25 AmbiguousLabel25.java
```

**Kỳ vọng:** lỗi ambiguous `Label`. Không phải do module `java.base` không thể đọc `java.desktop`; cả hai đã được nhập và **cùng cung cấp một simple name**.

### 4.2. Cách sửa khi code thao tác AWT

```java
import module java.base;
import module java.desktop;

import java.awt.Label;

public final class AwtLabel25 {
    public static void main(String[] args) {
        System.out.println(Label.class.getName());
    }
}
```

Output:

```text
java.awt.Label
```

Ví dụ sử dụng **class literal**, không tạo AWT window/component. Vì vậy nó có thể được dùng trong phần lớn môi trường CI/headless mà không cần màn hình.

### 4.3. Cách sửa khi code thao tác Class-File API

```java
import module java.base;
import module java.desktop;

import java.lang.classfile.Label;

public final class ClassFileLabel25 {
    public static void main(String[] args) {
        System.out.println(Label.class.getName());
    }
}
```

Output:

```text
java.lang.classfile.Label
```

**Không suy rằng cách này biến `java.lang.classfile.Label` thành AWT GUI label**. Chúng là hai **types độc lập**, chỉ trùng simple name.

### 4.4. Không nên dùng một import duy nhất để che nhu cầu sử dụng cả hai

Nếu một file thực sự cần cả hai `Label`:

```java
import module java.base;
import module java.desktop;

import java.awt.Label;

public final class TwoLabels25 {
    Label uiLabel; // java.awt.Label

    java.lang.classfile.Label bytecodeLabel;
}
```

Đây là **cách chọn có chủ đích**: tên dùng thường xuyên được single-type-import, tên còn lại được ghi **fully qualified** tại điểm sử dụng. Nếu cả hai đều xuất hiện nhiều lần, cân nhắc **tách lớp theo nhiệm vụ** thay vì viết nhiều tên đầy đủ rải khắp source.

## 5. Một module thôi cũng xung đột: `Element` trong `java.desktop`

Một lỗi rất đáng chú ý của module imports: **không cần hai module imports** mới có collision.

`java.desktop` export nhiều packages, trong đó có:

- `javax.swing.text.Element` — một **public interface**.
- `javax.swing.text.html.parser.Element` — một **public class**.

Cả hai cùng có simple name **`Element`**.

### 5.1. Ca âm `AmbiguousElement25.java`

```java
import module java.desktop;

public final class AmbiguousElement25 {
    Element element;
}
```

```bash
javac --release 25 AmbiguousElement25.java
```

**Kỳ vọng:** compile error do `Element` không rõ nghĩa.

Đây là **ví dụ trực tiếp trong JLS `7.5.5**: một module import có thể bao phủ nhiều packages do cùng module export, nên **bản thân nó** cũng có thể đưa vào scope những type trùng tên.

### 5.2. Sửa bằng import rõ ràng

```java
import module java.desktop;

import javax.swing.text.Element;

public final class SwingElement25 {
    public static void main(String[] args) {
        System.out.println(Element.class.getName());
    }
}
```

Output:

```text
javax.swing.text.Element
```

Khi cần class thuộc parser, có thể chọn:

```java
import javax.swing.text.html.parser.Element;
```

Hoặc để cả hai dưới dạng fully qualified names:

```java
javax.swing.text.Element documentElement;
javax.swing.text.html.parser.Element parserElement;
```

**Bài học:** Không thể giải quyết xung đột chỉ bằng cách “giảm từ hai module imports xuống một” trong mọi trường hợp. Cần kiểm tra **các packages mà một module export**.

## 6. Các cách xử lý xung đột: ưu tiên từ rõ ràng đến tiện dụng

Đối với menuLevel2 của bài, đây là **bảng quyết định quan trọng nhất**.

| Cách làm | Ví dụ | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Single-type import** | `import java.util.List;` | Rõ nhất, dễ review, resolve ổn định. | Cần thêm một dòng cho mỗi type được chọn. |
| **Fully qualified type** | `java.util.List<String>` | Không cần import, giải thích chính xác tại vị trí sử dụng. | Dài nếu xuất hiện nhiều lần. |
| **Type-import-on-demand** | `import java.awt.*;` | Từ JDK24, có thể shadow module imports cho package đó. | Vẫn mang nhiều type cùng package; khó thấy quyết định type nếu code lớn. |
| **Giảm module imports** | Bỏ `import module java.desktop;` khi không cần. | Giảm tập candidates, giảm phụ thuộc trong source. | Một module đơn vẫn có thể có collision (`Element`). |
| **Tách classes/source files** | Lớp UI chỉ dùng AWT, lớp bytecode chỉ dùng Class-File API. | Tách trách nhiệm, giảm naming và dependency coupling. | Cần thiết kế lại nếu code đang ôm quá nhiều nhiệm vụ. |
| **Explicit imports hoàn toàn** | `import java.util.List;` + các types thực sự dùng. | Dễ chuẩn hóa style cho thư viện lớn. | Dài hơn một module import. |

### 6.1. Mẫu sửa theo mức độ xuất hiện

- Dùng `List` nhiều lần và cần `java.util.List`: **single-type import**.
- Cần cả `java.util.List` lẫn `java.awt.List` nhưng cái thứ hai chỉ xuất hiện một chỗ: import kiểu dùng thường xuyên, **ghi tên đầy đủ** cho kiểu còn lại.
- Dùng hàng chục AWT types và ít `java.base`: cân nhắc **`import java.awt.*;`** hoặc single-type imports theo style guide; không mặc định ưu tiên wildcard.
- Chỉ cần `java.sql`/`java.time` mà không dùng GUI: bỏ import `java.desktop` nếu không có lý do.
- Có hai hệ API khác nhiệm vụ trong cùng class: cân nhắc tách lớp thay vì “giải” collision bằng một danh sách alias tự tạo.

**Java không có cú pháp đổi tên import kiểu `import java.util.List as CollectionList`**. Nếu thật sự cần hai type cùng simple name, **tên đầy đủ** hoặc cấu trúc code là hướng chuẩn.

## 7. Luật ưu tiên: single-type import shadow module imports

### 7.1. Ví dụ

```java
import module java.base;
import module java.desktop;
import java.util.List;

public final class SingleTypeWins25 {
    private final List<String> values = List.of("x", "y");

    public int size() {
        return values.size();
    }
}
```

Câu lệnh `import java.util.List;` **chọn rõ đúng một type**. Các `List` được module imports đưa vào on demand bị shadow khi source dùng simple name `List`.

**Không phải lỗi** vì “import module và import class cùng tên” — chính đây là giải pháp được Oracle khuyến nghị.

### 7.2. Có thứ tự nào khi đặt dòng import không?

Đổi thành:

```java
import java.util.List;
import module java.desktop;
import module java.base;
```

**Không đổi kết quả**. Đây không phải cơ chế **“import sau cùng thắng”**. Java resolution dựa vào **loại declaration và scope/shadowing rules**, không phụ thuộc vị trí import trước/sau theo cách đó.

Giữ thứ tự import cố định trong style guide vẫn hữu ích để giảm diff, nhưng chỉ là **quy ước trình bày**.

### 7.3. Hai single-type imports trùng simple name là lỗi

Ví dụ **cố ý sai**:

```java
import java.util.List;
import java.awt.List;

public final class DuplicateSingleType25 {
    public static void main(String[] args) {
        System.out.println("Compiler rejects the import declarations");
    }
}
```

Theo **JLS `7.5.1**, nếu hai single-type imports đưa vào hai types **khác nhau nhưng cùng simple name**, đó là **compile-time error tại imports**, ngay cả khi body không tham chiếu `List`.

Khác với hai **module imports** đưa vào candidates **on demand**: khai báo module imports có thể cùng tồn tại, và ambiguity xuất hiện **khi dùng tên**.

### 7.4. Đừng tạo top-level class trùng single-type imported name

Trong một compilation unit:

```java
import java.util.List;

// Cố ý sai: top-level class cùng simple name List.
class List {
}
```

Tình huống này cũng **compile-time error**, vì tên lớp top-level trong cùng compilation unit xung đột với single-type-import theo `7.5.1`.

**Phân biệt:** shadowing từ một khai báo nested/local type có thể có quy tắc scope khác; đừng áp dụng bảng ưu tiên như một quy tắc chung tuyệt đối cho mọi cấp lexical scope.

## 8. Luật từ JDK 24: package wildcard có thể shadow module import

**JEP 494** (second preview ở Java 24) bổ sung quy tắc **type-import-on-demand declarations shadow module import declarations**. Quy tắc này vẫn tồn tại trong **JEP 511 final từ Java 25**.

### 8.1. Ví dụ `PackageImportWins25.java`

```java
import module java.base;
import module java.desktop;
import java.awt.*;

public final class PackageImportWins25 {
    public static void main(String[] args) {
        System.out.println(List.class.getName());
        System.out.println(Label.class.getName());
    }
}
```

Compile/chạy trên JDK 25+:

```bash
javac --release 25 PackageImportWins25.java
java PackageImportWins25
```

Output kỳ vọng:

```text
java.awt.List
java.awt.Label
```

`import java.awt.*;` là **type-import-on-demand** từ một package. Tên `List`/`Label` từ package này được ưu tiên hơn ứng viên **module-import-on-demand**.

### 8.2. Nhưng hai package wildcards vẫn có thể xung đột

Xét:

```java
import java.awt.*;
import java.util.*;

public final class TwoPackageWildcards25 {
    List items;
}
```

Đây là **ca âm**. `java.awt.List` và `java.util.List` đều đến từ **type-import-on-demand** nên không có một single-type import để giải quyết. Kết quả là ambiguous `List`.

**Không suy rằng wildcard import luôn thắng wildcard import khác do thứ tự.** Quy tắc shadow của **package wildcard so với module import** không đồng nghĩa package wildcard thắng một package wildcard khác.

### 8.3. Khi nào không nên chọn wildcard để sửa lỗi?

Trong codebase lớn, nếu chỉ cần giải quyết một `List`, viết:

```java
import java.util.List;
```

thường **an toàn và rõ hơn** viết:

```java
import java.util.*;
```

vì dòng wildcard có thể làm lộ thêm các simple names khác, gây xung đột mới khi dependencies/JDK mở rộng.

**Kết luận:** Package wildcard là **một cơ chế hợp lệ** để shadow module import từ JDK 24, nhưng **không phải khuyến nghị mặc định** khi chỉ có một vài type gây xung đột.

## 9. Fully qualified names: giải pháp không phụ thuộc import precedence

### 9.1. Dùng hai `List` trong một file

```java
import module java.base;
import module java.desktop;

public final class FullyQualified25 {
    public static void main(String[] args) {
        java.util.List<String> data =
                java.util.List.of("alpha", "beta");

        System.out.println(data);
        System.out.println(java.awt.List.class.getName());
    }
}
```

Output:

```text
[alpha, beta]
java.awt.List
```

Không có simple name `List` trong source body; mỗi type được viết với **đầy đủ package path**, nên compiler không cần chọn giữa hai ứng viên tên đơn.

### 9.2. Dùng FQN trong public API có nên không?

Java **bytecode signatures** luôn biểu diễn type identity đầy đủ; import chỉ làm source ngắn hơn. Việc dùng `java.util.List` trong public API source **không đổi binary contract**, nhưng có thể khiến source dài.

Nên dùng FQN ở những chỗ:

- Hai type khác nhau cùng tên **thực sự cùng xuất hiện**.
- Một method/public signature quan trọng cần biểu đạt ý nghĩa rõ.
- File ít dùng type đó và thêm một import dễ gây tranh cãi.
- Reviewer cần nhìn nhanh loại API đang được sử dụng.

Không nên biến mọi type thành FQN chỉ để “tránh import” vì sẽ làm giảm readability đáng kể.

### 9.3. Tách class là giải pháp kiến trúc khi cần

Nếu một class xử lý cả AWT và Class-File API, việc thường xuyên viết `java.awt.Label` và `java.lang.classfile.Label` có thể là dấu hiệu **trách nhiệm đang trộn**. Có thể tách:

- `UiLabelPresenter` dùng AWT.
- `BytecodeLabelInspector` dùng Class-File API.
- Lớp orchestration chỉ trao đổi một model trung gian rõ nghĩa.

Tách lớp là **quyết định thiết kế**, không phải quy tắc compiler bắt buộc. Chỉ làm khi phù hợp cohesion và chi phí bảo trì.

## 10. Scope, same-package types và tên kiểu tự khai báo

Xung đột không chỉ xuất hiện do import. Java có quy tắc riêng cho **type declarations cùng package**, **nested types**, **type parameters**, **local classes** và tên bị che.

### 10.1. Type trong cùng package

Giả sử package của ứng dụng có class `com.acme.model.List`. Source khác trong cùng package có:

```java
package com.acme.model;

import module java.base;

public final class Inventory {
    List customList; // com.acme.model.List nếu có type phù hợp.
}
```

Đây là **ví dụ phụ thuộc vào một class khác chưa được định nghĩa** (`com.acme.model.List`). Nó minh họa rằng một type **có tên trùng trong package hiện tại** có thể shadow type được module-imported-on-demand, vì lookup xét **scope của declarations**. Không kết luận `List` ở đây luôn là `java.util.List`.

Nếu thật sự muốn collection, viết rõ:

```java
java.util.List<String> items =
        java.util.List.of("A", "B");
```

### 10.2. Nested type và type parameter

Một class có nested type `Label`:

```java
import module java.base;
import module java.desktop;

public final class NestedWins25 {
    static final class Label {
        final String text;

        Label(String text) {
            this.text = text;
        }
    }

    public static void main(String[] args) {
        Label value = new Label("local");
        System.out.println(value.text);
    }
}
```

Ở đây `Label` trong class `NestedWins25` là **nested type declaration**, không phải một type được import từ AWT/Class-File API. Phạm vi lexical declaration có quy tắc shadowing riêng.

Một **type parameter** tên `T` cũng có thể che type cùng tên được import trong phần scope của nó. Trong code thật nên **đặt tên nested types và type parameters phù hợp ý nghĩa**, thay vì cố tình dùng tên gây nhầm.

### 10.3. Trường hợp cần cẩn trọng

- Hai **single-type imports khác type** cùng simple name có thể là compile error ngay tại import.
- Một **type cùng package** có thể shadow một type **on-demand import** nhưng quy tắc với single-type import khác biệt; đọc JLS khi có declaration trùng cụ thể.
- **Lexical shadowing** không phải thứ tự dòng imports.
- Một biến tên `List` có thể **obscure** tên type trong một số ngữ cảnh biểu thức; điều này khác với hai type trùng tên.

**Khuyến nghị:** Đừng đặt tên custom classes là `List`, `Map`, `Element`, `Label`, `Record` nếu không có yêu cầu rõ, bởi chúng phổ biến và dễ dẫn tới nhầm khi mở rộng source imports.

## 11. Static imports và module imports không giải cùng một bài toán

Câu lệnh:

```java
import module java.base;
```

giúp compiler nhận ra **type `Math`**, nhưng không tự đưa method `max` vào scope.

```java
import module java.base;

public final class StaticIsDifferent25 {
    public static void main(String[] args) {
        System.out.println(Math.max(4, 8));
        // max(4, 8); // Không hợp lệ chỉ với module import.
    }
}
```

Muốn gọi `max` bằng tên ngắn, cần:

```java
import static java.lang.Math.max;
```

Phân biệt:

| Loại import | Chọn gì? |
| --- | --- |
| `import module java.base;` | Public top-level types trong exported packages, on demand. |
| `import java.lang.Math;` | Một type `Math`. |
| `import static java.lang.Math.max;` | Static member `max`. |
| `import static java.lang.Math.*;` | Static members của class `Math`, on demand. |

**Không có `import static module java.base;`**. Nếu cùng lúc dùng static imports và type/module imports, hãy đánh giá collision theo **đúng loại tên và scope**; không dùng quy tắc “package wildcard thắng module import” cho mọi static member.

## 12. Lỗi tên kiểu hay lỗi JPMS? Phải tách trước khi sửa

Hai lỗi có thể cùng xuất hiện sau khi thêm `import module` nhưng **nguyên nhân khác hoàn toàn**.

### 12.1. Ambiguity: module đã accessible, tên không duy nhất

```java
import module java.base;
import module java.desktop;

class ImportCollision {
    List values;
}
```

**Nguyên nhân:** có ít nhất hai public type name `List` cùng mức nhập on-demand. Giải bằng **import cụ thể** hoặc **FQN**.

### 12.2. Không đọc module: thiếu `requires`

Giả sử một **named module** có descriptor:

```java
module com.example.report {
    // Cố tình thiếu requires java.desktop;
}
```

Và một Java source file trong module đó:

```java
package com.example.report;

import module java.desktop;

public final class UiMetadata {
    public static void main(String[] args) {
        System.out.println(java.awt.Label.class.getName());
    }
}
```

**Kỳ vọng:** compiler không thể import/read `java.desktop` khi named module `com.example.report` không đọc module đó. Theo **JLS `7.5.5**, **module import yêu cầu module đích được read bởi current module**.

Sửa descriptor:

```java
module com.example.report {
    requires java.desktop;
}
```

**Đừng cố sửa lỗi readability bằng `import java.awt.Label;`**: import kiểu đơn cũng không tự cấp quyền module access.

### 12.3. Package không export hoặc type không public

Một module có thể chứa `com.vendor.internal.Secret` nhưng không export `com.vendor.internal`. `import module com.vendor.lib;` **không làm type đó thành accessible**.

- `requires`: về **module readability**.
- `exports`: về **compile-time access tới public types trong package**.
- `opens`: về **deep reflection access**, không tự cho import type.
- `import module`: về **tên type trong file nguồn**.

**Không dùng `--add-exports`, `--add-opens` hoặc `--enable-preview` làm “fix chung”** cho ambiguity. Những flags đó xử lý các vấn đề khác và có thể che rủi ro với JDK internals.

### 12.4. Phân biệt nhanh

| Diagnostic (có thể khác wording giữa JDK) | Khả năng chính | Hành động đầu |
| --- | --- | --- |
| `reference to List is ambiguous` | Nhiều type candidates cùng tên. | Đặt `import java.util.List;` hoặc FQN. |
| `reference to Element is ambiguous` | Có nhiều exports trong cùng module. | Chọn `javax.swing.text.Element` hay parser `Element`. |
| `package ... is not visible` | Không export/read module hoặc lỗi access. | Kiểm tra module descriptor và module path. |
| `module not found` | Module không có trong image/path. | Kiểm tra `--module-path`/`java --list-modules`. |
| `cannot find symbol` | Chưa import type, tên sai, dependency thiếu. | Kiểm tra type/package/module, compile classpath. |
| `class file has wrong version` | Runtime/compiler JDK quá cũ. | Kiểm tra `java -version`, `javac -version`, `--release`. |
| `module imports are a preview feature` | Compiler đang dùng JDK23/24 hoặc source level cũ. | Chuyển code mới sang **JDK25+ final**, bỏ preview flags. |

## 13. Một bộ ví dụ đầy đủ dùng cho khóa học

Tệp **`ImportCollisionLab25.java`** dưới đây cho phép bạn trình bày **ba lựa chọn trong cùng một chương trình** mà không tạo UI thật và không yêu cầu thư viện ngoài JDK.

```java
import module java.base;
import module java.desktop;

// Chọn rõ kiểu collection và AWT label.
import java.util.List;
import java.awt.Label;

public final class ImportCollisionLab25 {
    private static List<String> names() {
        return List.of("Lan", "Minh", "An");
    }

    public static void main(String[] args) {
        List<String> data = names();

        // Cả hai Label có thể cùng được nhắc tới.
        Class<?> uiLabel = Label.class;
        Class<?> bytecodeLabel = java.lang.classfile.Label.class;

        // Dùng FQN cho AWT List khi chỉ cần nhắc một lần.
        Class<?> awtList = java.awt.List.class;

        System.out.println(data);
        System.out.println(uiLabel.getName());
        System.out.println(bytecodeLabel.getName());
        System.out.println(awtList.getName());
    }
}
```

Trên JDK 25+:

```bash
java --version
javac --version

javac --release 25 ImportCollisionLab25.java
java ImportCollisionLab25
```

Output:

```text
[Lan, Minh, An]
java.awt.Label
java.lang.classfile.Label
java.awt.List
```

### 13.1. Vì sao ví dụ tránh khởi tạo AWT?

Trong môi trường **headless CI**, tạo `new java.awt.Label()` hoặc `new java.awt.List()` có thể thất bại vì hệ thống không hỗ trợ đồ họa. Bài học của chúng ta là **type name resolution**, nên dùng **class literals** giúp quan sát đúng type mà không phụ thuộc desktop session.

### 13.2. Biên dịch thành công chưa có nghĩa source chạy JDK 21

`import module` là cú pháp **final từ Java 25**, vì vậy class này **không phù hợp** cho source baseline `--release 21`. Muốn thư viện chạy Java 21, giữ kiểu imports truyền thống và tránh APIs chỉ có từ Java 24+ như `java.lang.classfile` trong code yêu cầu chạy 21.

### 13.3. Runtime không chọn lại import

Khi compile đã resolve type, JVM dùng symbolic references tới **đúng fully qualified class/interface**. Đến runtime JVM **không chọn lại** `List` giữa `java.util` và `java.awt` theo thứ tự module imports. Xung đột tên kiểu là vấn đề **source compile-time**.

## 14. Kiểm tra có hệ thống: minimal reproduction và negative tests

### 14.1. Tạo ba mức test

| Mức | Tệp | Mong đợi |
| --- | --- | --- |
| **Positive** | `ClearList25.java`, `AwtLabel25.java`, `PackageImportWins25.java`, `ImportCollisionLab25.java` | Exit code `0`, type được chọn đúng. |
| **Negative** | `AmbiguousList25.java`, `AmbiguousLabel25.java`, `AmbiguousElement25.java` | `javac` exit code **khác 0** với lỗi name ambiguity. |
| **Negative at import** | `DuplicateSingleType25.java` | `javac` lỗi dù body không dùng `List`. |
| **Negative wildcard** | `TwoPackageWildcards25.java` | Hai package wildcard cùng cấp sinh xung đột. |
| **JPMS configuration** | `module-info.java` thiếu `requires java.desktop;` | Compile error về module readability, **khác ambiguity**. |

### 14.2. Cách chạy một negative test bằng shell

```bash
# Negative case: compiler PHẢI fail.
javac --release 25 AmbiguousList25.java
```

Trong CI, đánh giá **exit code** của command. **Exit code khác 0 là PASS cho negative test**, còn exit code `0` là FAIL vì source ambiguous lại được chấp nhận ngoài ý muốn.

Đừng assert chính xác từng byte diagnostics như `reference to List is ambiguous`: phrasing có thể thay đổi giữa compiler versions/vendors. Kỳ vọng về mặt ngữ nghĩa là **có ít nhất hai type candidates hợp lệ cùng simple name**.

### 14.3. Clean build, không để `.class` từ ví dụ cũ

Nếu mỗi ví dụ dùng một public class riêng, lưu chúng thành những file `.java` có tên chính xác. Khi chạy lại nhiều lần, đặt output directory riêng hoặc clean **chính thư mục output thử nghiệm** để không dùng class của lần biên dịch cũ.

Ví dụ:

```bash
javac --release 25 -d build/positive ClearList25.java
java -cp build/positive ClearList25
```

Đây là hướng dẫn cho một thư mục demo **do người học tạo**, không phải lệnh worker đã chạy trên repository. Trên Windows PowerShell, các lệnh Java một dòng vẫn tương tự.

### 14.4. Cách viết assertion thay vì nhìn output

Một integration smoke test có thể kiểm tra:

```java
if (!java.util.List.class.getName().equals("java.util.List")) {
    throw new AssertionError("Unexpected type");
}
```

Tuy nhiên, assertion trên chỉ kiểm tra type literal được ghi rõ. Với bài học, **negative compile test** là chứng cứ trực tiếp cho **ambiguity**, còn positive compile test sau khi thêm single-type import chứng minh compiler đã chọn được tên mong muốn.

## 15. Build tools và language level: Maven, Gradle, IDE

Module imports **không phải thư viện tải từ Maven Central**, mà là một **language feature final từ JDK 25**. Vì vậy source dùng `import module` cần **compiler và source level tương thích**.

### 15.1. Maven 3: đặt `release=25`

Ví dụ phần `pom.xml`:

```xml
<properties>
  <maven.compiler.release>25</maven.compiler.release>
  <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.16.0</version>
      <configuration>
        <release>25</release>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Đây là **đoạn POM minh họa**, cần parent/project setup hợp lệ. Sử dụng **Maven/plugin/JDK được tổ chức phê duyệt**, kiểm tra toolchain thật:

```bash
mvn -version
mvn clean verify
```

Nếu repository có Maven Wrapper, dùng `./mvnw`. Không tự giả định Maven đang chạy cùng JDK với terminal chỉ vì biến `JAVA_HOME` đã đổi.

### 15.2. Gradle Kotlin DSL: toolchain 25, release 25

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
}
```

Chạy:

```bash
./gradlew --version
./gradlew clean test
```

Gradle wrapper version cần **hỗ trợ JDK 25**. Compiler JDK 27 có thể compile source target 25 bằng `--release 25`, nhưng Gradle daemon/build plugins vẫn cần được kiểm tra compatibility riêng.

### 15.3. IDE settings và auto-import

IDE có thể:

- Tự thêm `import java.util.List;` khi thấy hai ứng viên.
- Tự thay wildcard imports bằng single-type imports khi code style yêu cầu.
- Đánh dấu tên type ambiguous bằng “red squiggle”.
- Dùng language server/JDK parser **cũ** khiến `import module` bị báo syntax error dù CI dùng JDK 25.

**Nguồn sự thật là compiler của clean CI build**. Hãy đảm bảo **IDE project language level = 25+**, JDK build thật là 25+, và imported Gradle/Maven model đúng.

### 15.4. Minimum supported runtime vẫn là hợp đồng riêng

Nếu public library phải hỗ trợ JDK 21, không thể đưa `import module` vào baseline `--release 21`. Có thể giữ:

```java
import java.util.List;
import java.nio.file.Path;
```

thay vì bắt toàn bộ clients nâng JDK chỉ để giảm import lines.

**Không dùng `--enable-preview --release 21` làm workaround**: feature Java 25 không phải preview trên Java 21.

## 16. Lựa chọn phong cách import trong codebase lớn

### 16.1. Decision matrix

| Bối cảnh | Lựa chọn thường tốt | Vì sao |
| --- | --- | --- |
| Demo Java 25 dùng 10 types từ `java.base` | `import module java.base;`, thêm single-type imports nếu đụng tên. | Giảm boilerplate, dễ dạy API. |
| Production Java 25 nhiều modules | Single-type imports hoặc module imports rất chọn lọc. | Tăng tính rõ ràng, giảm name collisions. |
| Cần hai loại `List` hoặc `Label` | Single-type cho loại phổ biến + FQN cho loại còn lại. | Không có alias imports trong Java. |
| Chỉ dùng một `List` | `import java.util.List;` | Một dòng rõ ràng hơn wildcard. |
| Nhiều AWT types và module imports | `import java.awt.*;` nếu style guide chấp nhận, hoặc explicit imports. | Package wildcard có shadowing; nhưng có thể tạo xung đột mới. |
| Chỉ `import module java.desktop;`, gặp `Element` | `import javax.swing.text.Element;` | Giải quyết collision nội bộ một module. |
| Library hỗ trợ JDK 17/21 | Traditional imports theo target JDK. | Module import grammar chưa có trong source level cũ. |
| Dependency/module graph phức tạp | Tăng explicitness trong imports và `module-info.java`. | Import không thay module readability hoặc export policies. |

### 16.2. Quy ước code review gợi ý

1. **Biểu đạt ý định:** reviewer cần thấy kiểu `List`/`Label` nào đang được dùng.
2. **Không thêm module import không cần thiết:** đặc biệt `java.desktop` vào code không dùng GUI.
3. **Chọn single-type import cho tên phổ biến:** `List`, `Element`, `Label`, `Date`.
4. **Kiểm tra tên mới sau nâng dependency/JDK:** public types được export thêm có thể tăng candidates.
5. **Không dựa thứ tự imports:** sorting là style, không phải semantics.
6. **Không giải name ambiguity bằng JPMS flags:** `--add-exports` không thay shadowing.
7. **Giữ FQN khi dùng hai type cùng tên trong một file** để tránh mơ hồ.
8. **Kiểm tra diagnostics của clean compiler**, không chỉ auto-fix của IDE.
9. **Không giả định module import tự rút ngắn static calls**: `Math.max` vẫn là method call có qualifier.
10. **Ưu tiên API còn áp dụng JDK25–27**, không thêm preview flags thời Java 23.

## 17. Troubleshooting: từ thông báo lỗi tới câu hỏi kiểm chứng

| Triệu chứng | Câu hỏi kiểm chứng | Giải pháp |
| --- | --- | --- |
| `reference to List is ambiguous` | Có `java.util.List` và `java.awt.List` trong on-demand imports? | Single-type `java.util.List` hoặc FQN. |
| `reference to Label is ambiguous` | Có `java.lang.classfile.Label` và `java.awt.Label`? | Chọn một type bằng import hoặc FQN. |
| `reference to Element is ambiguous` | Chỉ có `java.desktop` nhưng hai exported `Element`? | `import javax.swing.text.Element;` hoặc FQN. |
| Hai single-type imports `List` fail dù không sử dụng | Bạn đã import `java.util.List` và `java.awt.List` trực tiếp? | Bỏ một import, dùng FQN nơi cần. |
| `List` bất ngờ là AWT sau `import java.awt.*;` | Package on-demand shadow module import? | Dùng `import java.util.List;` để chọn đúng collection. |
| Xung đột sau nâng JDK | Có exported public type mới cùng simple name? | Diff imports/API, thêm explicit import và tests. |
| `cannot find symbol` | Có thiếu import, thiếu dependency hoặc type không accessible? | Kiểm tra package/module path và đúng tên. |
| `module not found` | Runtime image hoặc module path thiếu module? | Cung cấp module phù hợp, test `--module-path`. |
| `package ... not visible` | Named module chưa `requires` hoặc provider chưa `exports`? | Sửa descriptor/exports theo kiến trúc. |
| IDE đỏ nhưng `javac` vẫn pass | IDE grammar/language level đang cũ? | Chọn JDK/source level 25+ và reimport project. |
| `import module` cần preview theo IDE | Toolchain đang JDK 23/24? | Dùng JDK 25+ final, không dựa preview. |
| `--release 25` không tồn tại | Compiler quá cũ? | Kiểm tra `javac --version` và Maven/Gradle toolchain. |
| Thêm `--enable-preview` nhưng `List` vẫn ambiguous | Flag không ảnh hưởng import precedence. | Chọn type bằng explicit import/FQN. |
| Code GUI fail trên CI headless | Test đang tạo AWT component? | Đổi type-only tests sang `.class` hoặc cấu hình môi trường UI test chuyên dụng. |

**Một thông báo lỗi có thể khác chữ giữa vendors/patch levels.** Không viết tool tự động phụ thuộc đúng câu thông báo; xác minh **compiler exit code, source line và hai fully qualified candidates**.

## 18. Bài tập thực hành theo mức độ

1. Mở [JEP 476](https://openjdk.org/jeps/476), [JEP 494](https://openjdk.org/jeps/494), [JEP 511](https://openjdk.org/jeps/511), ghi rõ first preview/second preview/final.
2. Chạy `BothImportsButNoConflict25.java`; giải thích vì sao hai module imports cùng có type trùng tên nhưng không tự là lỗi.
3. Chạy `AmbiguousList25.java`; xác định hai candidates và tại sao generic type args không giúp compiler chọn.
4. Thêm `import java.util.List;` để tạo `ClearList25.java`; chứng minh compile pass.
5. Đổi thứ tự import lines; chứng minh kết quả không phụ thuộc “dòng sau thắng”.
6. Chạy `AmbiguousLabel25.java`; kiểm tra `java.lang.classfile.Label` là API final từ JDK24.
7. Chạy `AwtLabel25.java` và `ClassFileLabel25.java`; so output từ `Class.getName()`.
8. Sửa `TwoLabels25.java` để dùng FQN cho type ít xuất hiện hơn.
9. Chạy `AmbiguousElement25.java` chỉ với `java.desktop`; giải thích collision nội bộ module.
10. Chọn `javax.swing.text.Element` hoặc `javax.swing.text.html.parser.Element` bằng single-type import.
11. Biên dịch `DuplicateSingleType25.java`; tại sao lỗi xuất hiện ngay dù body không dùng `List`?
12. Biên dịch `PackageImportWins25.java` với `import java.awt.*;`; giải thích luật của JEP494.
13. Thêm `import java.util.*;` vào `PackageImportWins25.java`; điều gì xảy ra với `List`, vì sao?
14. Chạy `FullyQualified25.java`; chứng minh hai `List` có thể cùng được nhắc đến trong một file không cần alias.
15. Đặt tên một nested class là `Label`, phân biệt lexical shadowing với import-on-demand ambiguity.
16. Thử `StaticIsDifferent25.java`; vì sao `import module java.base;` không cho gọi `max(...)` không qualifier?
17. Tạo named module thiếu `requires java.desktop;`; phân biệt error readability với error ambiguous.
18. Dùng `javac --release 21` với source import module; giải thích yêu cầu minimum source level.
19. Xây Maven/Gradle CI có JDK25 toolchain; xác nhận artifact chạy trên JDK25/27.
20. Tạo positive/negative compilation tests và kiểm tra exit code thay vì exact error string.
21. Thiết kế code style chọn single-type import cho các tên `List`, `Label`, `Element`.
22. Đánh giá vì sao **thêm module import vào file** có thể tăng nguy cơ collision mà **không ảnh hưởng class loading**.
23. Trả lời: nếu `import java.util.List;` và `import java.awt.List;` cùng xuất hiện, tại sao không đổi thứ tự để sửa?
24. Tạo một PR giả lập thay `import module java.base;`/`java.desktop` bằng explicit imports; giải thích trade-off review/boilerplate.
25. Đọc [JLS `7.5.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5) và tìm ví dụ `Element`, so với kết quả biên dịch của bạn.

### Checklist trước khi đưa `import module` vào production

- [ ] Compiler JDK **25+**, target `--release 25` hoặc cao hơn, không bật preview chỉ vì module import.
- [ ] Kiểm tra mọi module imported có trong runtime image và **readable** từ named module.
- [ ] Phân biệt **ambiguous simple name** với **module not found / package not visible**.
- [ ] Đã kiểm tra `List`, `Label`, `Element` và các simple names phổ biến khác.
- [ ] Khi xung đột, ưu tiên **single-type import** rõ package đích.
- [ ] Nếu cần cả hai types trùng tên, dùng FQN cho ít nhất một type hoặc tách class.
- [ ] Không dựa vào **thứ tự dòng import** để giải quyết tên.
- [ ] Không có hai single-type imports khác type cùng simple name.
- [ ] Không tự cho rằng package wildcard sẽ luôn không gây xung đột.
- [ ] Biết quy tắc **type-import-on-demand shadows module imports** từ JDK 24, final JDK 25.
- [ ] Đã đánh giá sự khác nhau giữa **compile-time name resolution** và runtime module loading.
- [ ] Dùng `requires`/`exports` đúng trong JPMS, không lách bằng `--add-exports`.
- [ ] Không đưa Java25 syntax vào baseline source cần chạy JDK 17/21.
- [ ] IDE language level và Maven/Gradle wrapper tương thích JDK 25.
- [ ] Có positive/negative compile tests trong clean CI.
- [ ] Với headless CI, không khởi tạo UI chỉ để kiểm tra tên type.
- [ ] Code review xác nhận import style giúp người đọc hiểu type, không chỉ giảm số dòng.
- [ ] Kiểm tra JLS/Oracle guide phiên bản JDK đang dùng khi gặp collision mới.

## 19. Nguồn chính thức và ghi nhớ

### 19.1. Đặc tả và hướng dẫn ngôn ngữ

- [Java Language Specification Java SE 25 — `7.5 Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5): phân biệt single-type, type-on-demand, static và module imports.
- [JLS `7.5.1 — Single-Type-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.1): xung đột hai single-type imports và top-level declaration.
- [JLS `7.5.2 — Type-Import-on-Demand](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.2): `import package.*;` và phạm vi ứng viên.
- [JLS `7.5.5 — Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): module imports, readability, `Element` collision và cách sửa `List`.
- [JLS `6.4 — Shadowing and Obscuring](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.4): quy tắc các declaration cùng tên.
- [Oracle JDK 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): tình huống `List` và `Label`, single-type/package wildcard imports.
- [Oracle JDK 27 — Module Import Declarations](https://docs.oracle.com/en/java/javase/27/language/module-import-declarations.html): hướng dẫn trạng thái hiện hành.

### 19.2. JEP và công cụ hỗ trợ

- [JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476): JDK23 first preview.
- [JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): JDK24 và type-import-on-demand shadowing.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): final JDK25.
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484): `java.lang.classfile.Label` thuộc API final từ JDK24.
- [Oracle JDK 25 — `javac`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release` và compiler flags.
- [Oracle JDK 27 — `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): phiên bản hiện hành, không cần preview cho module imports.
- [Oracle Java SE 25 — `java.awt.List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/List.html), [`java.util.List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html), [`java.lang.classfile.Label`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/Label.html): hai cặp tên xung đột có thể xác minh bằng Javadoc.

### 19.3. Kết luận

**Ghi nhớ:** Từ **Java 25 (JEP 511 final)**, `import module M;` là cú pháp chính thức và được hỗ trợ trên **JDK 26/27**, nhưng việc nhập **nhiều public top-level types từ exported packages on demand** có thể gây **xung đột simple names**. Hai module `java.base` + `java.desktop` khiến `List`/`Label` ambiguous; **một** `java.desktop` cũng đủ gây ambiguous `Element`. Khi cần chọn kiểu rõ ràng, ưu tiên **`import java.util.List;`** hoặc **fully qualified type name**. Từ **JDK24/JEP494**, `import java.awt.*;` có thể shadow module imports, nhưng cách này vẫn dễ tạo collision nếu thêm nhiều package wildcards. **Hai single-type imports khác type cùng tên là compile-time error ngay tại imports**, và **thứ tự các dòng import không phải luật chọn type**. Đừng nhầm ambiguity với vấn đề `requires`/`exports` hoặc tìm cách sửa bằng preview flags; hãy kiểm tra đúng JLS, viết source rõ ràng và chạy positive/negative compilation tests trên **JDK 25+**.
