# Vai trò của JDK, phiên bản ngôn ngữ và tùy chọn trình biên dịch

## 1. Vì sao một bộ phân tích Java cần biết chương trình được biên dịch như thế nào?

Hãy tưởng tượng cùng một repository Java được mở trong IDE bằng JDK mới, biên dịch trên CI với một JDK khác và chạy trên máy chủ dùng JDK cũ hơn. Công cụ phân tích tĩnh có thể gặp tình huống: một lời gọi API "không tồn tại" ở môi trường này nhưng hợp lệ ở môi trường khác; một cú pháp mới không được parser nhận diện; hoặc một lời gọi bị bỏ sót vì classpath của analyzer khác classpath khi build.

Trong **phân tích tĩnh mã nguồn và bytecode Java**, các câu hỏi sau ảnh hưởng trực tiếp đến kết luận về luồng điều khiển (CFG), luồng dữ liệu (data flow), call graph, nullness, taint và cảnh báo bảo mật:

- **Trình biên dịch nào** và **JDK nào** được dùng để xây artifact?
- **Phiên bản ngôn ngữ Java (source level)** nào được phép dùng?
- **Phiên bản định dạng bytecode (classfile target)** nào được sinh?
- Chương trình được phép tham chiếu **những API nền tảng và thư viện nào**?
- **JDK chạy analyzer** có phải cùng JDK dùng để build hoặc triển khai không?
- Những tùy chọn như `--release`, `-source`, `-target`, `-classpath`, `--module-path`, `--enable-preview` và annotation processing làm thay đổi thông tin analyzer nhìn thấy như thế nào?

Bài **Vai trò của JDK, phiên bản ngôn ngữ và tùy chọn trình biên dịch** thuộc chương **Phạm vi phân tích**, trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Mục tiêu không chỉ là thuộc tên cờ `javac`, mà là hiểu chúng quyết định **phạm vi thế giới chương trình (analysis scope)** và chất lượng cảnh báo Java ở IDE, build, CI như thế nào.

**Kết quả học tập:** sau bài này, bạn có thể phân biệt bốn khái niệm thường bị nhập nhằng (JDK chạy công cụ, source level, bytecode target, API được phép dùng), chọn `--release` khi cần tương thích với JDK đích, nhận diện tác động của classpath/module path và annotation processor, giải thích false positive/false negative do môi trường phân tích sai, và xây bảng kiểm tái lập một lần quét.

> **Quy ước:** ví dụ CLI dùng `javac`, `java`, `javap` trong môi trường có JDK tương ứng. Các phiên bản như Java 8/11/17/21 là **ví dụ ổn định** về mức ngôn ngữ và định dạng classfile, không hàm ý hệ thống của bạn đang dùng đúng những phiên bản ấy. Tùy chọn được hỗ trợ cụ thể phải đối chiếu với `javac --help` và tài liệu **phiên bản JDK đang dùng**.

## 2. Bốn khái niệm độc lập cần phân biệt

| Khái niệm | Câu hỏi được trả lời | Ví dụ | Nếu cấu hình sai |
| --- | --- | --- | --- |
| **JDK biên dịch (compiler JDK)** | Phiên bản `javac` thực sự đang chạy là gì? | `javac` từ JDK 17 | Parser, bộ API và các tùy chọn hỗ trợ có thể khác dự kiến. |
| **Source level** | Mã nguồn được phép dùng cú pháp Java phiên bản nào? | `--release 11`, hoặc `-source 11` | Cú pháp mới có thể bị từ chối hoặc được chấp nhận sai phạm vi. |
| **Classfile target** | Bytecode đầu ra tương thích với classfile version nào? | `--release 11`, hoặc `-target 11` | JVM đích có thể từ chối nạp lớp do classfile quá mới. |
| **API nền tảng khả dụng** | Code được phép liên kết với phiên bản Java SE API nào? | `--release 11` giới hạn API nền tảng theo release 11 | Dùng nhầm API chỉ có trên JDK mới dẫn tới lỗi khi triển khai trên JDK cũ. |

Ngoài bốn khái niệm này còn một biến quan trọng: **JDK hoặc JVM dùng để chạy chính công cụ phân tích**. Một static analyzer có thể là chương trình Java cần JDK 21 để khởi động, trong khi nó được thiết kế để **phân tích dự án Java 8**. Yêu cầu khởi động công cụ **không đồng nghĩa** source level hoặc target của dự án phải là Java 21.

### 2.1. Ba nơi có thể mang ba JDK khác nhau

```mermaid
flowchart TD
    S["Source Java + dependencies"] --> B["Build: javac từ compiler JDK"]
    B --> C["Classfiles / JAR theo target + release"]
    S --> A["Static analyzer: JDK chạy tool + parser + models"]
    C --> A
    C --> R["Runtime: JVM/JDK triển khai"]
    A --> W["Diagnostics / proof / warnings"]
    R --> X["Hành vi chạy thật + API + class loader"]
```

Một quy trình có thể cố ý dùng **compiler JDK mới** để biên dịch mã cho **runtime JDK cũ hơn**, miễn là source/API/target được chọn chính xác và các dependency cũng tương thích. Analyzer phải biết **đích dự kiến** và **môi trường thực tế**, nếu không có thể dùng mô hình nhầm.

### 2.2. Ví dụ một mục tiêu triển khai được phát biểu rõ

```text
Compiler JDK:       JDK 17
Source release:     Java 11
Classfile release:  Java 11
Platform APIs:      Java 11 (dùng --release 11)
Runtime mục tiêu:   Java 11 tương thích
Analyzer runtime:   Có thể cần JDK khác theo yêu cầu của analyzer
Dependencies:       Phải tương thích riêng với runtime mục tiêu
```

Trong ví dụ trên, **công cụ chạy trên JDK mới** không cho phép mã ứng dụng tự ý dùng API mới hơn Java 11. Đồng thời `--release 11` **không tự kiểm tra** mọi dependency bên thứ ba hoặc đặc tính môi trường triển khai (module, native library, service provider).

## 3. Source level: phiên bản ngôn ngữ ảnh hưởng trực tiếp đến parser và AST

**Source level** xác định các cấu trúc cú pháp Java được phép xuất hiện. Nó quyết định **cách parser hiểu token**, sau đó ảnh hưởng đến **AST**, symbol resolution, loại lệnh CFG và các quy tắc mà analyzer có thể chạy.

### 3.1. Những tính năng ngôn ngữ cần biết phiên bản

| Tính năng | Phiên bản Java khi trở thành tính năng chuẩn | Tác động phân tích |
| --- | --- | --- |
| Lambda và method reference | Java 8 | Call graph cần mô hình callback, functional interface, bytecode liên kết lambda. |
| `var` cho biến local | Java 10 | Parser phải hiểu suy luận kiểu local; `var` không làm Java thành ngôn ngữ dynamic typing. |
| Switch expression (`switch` trả giá trị) | Java 14 | CFG cần thể hiện kết quả nhánh và `yield` thích hợp. |
| Text blocks (`"""..."""`) | Java 15 | Parser hiểu literal nhiều dòng; taint analysis vẫn cần xét nguồn gốc chuỗi khi dùng làm SQL/HTML. |
| Records (`record`) | Java 16 | Có constructor, accessor, các thành viên sinh theo quy tắc records; cần phân giải chúng. |
| Pattern matching cho `instanceof` | Java 16 | Pattern variable có phạm vi và thông tin kiểu phụ thuộc nhánh điều kiện. |
| Sealed classes/interfaces | Java 17 | Thông tin `permits` có thể giúp giới hạn các kiểu con trong điều kiện thích hợp. |

Các mốc trên nói về **bản Java khi tính năng thành chuẩn**, không mô tả mọi phiên bản preview trước đó. Một tính năng có thể được thử nghiệm trước khi được chuẩn hóa; điều đó không đồng nghĩa cú pháp ổn định hoặc tương thích mọi phiên bản compiler.

### 3.2. Mã hợp lệ trên release mới có thể bị từ chối trên release cũ

```java
public class SourceLevelDemo {
    static int countLetters(String input) {
        var cleaned = input.trim();
        return cleaned.length();
    }
}
```

`var` ở local variable là tính năng ngôn ngữ Java 10+. Nếu biên dịch mã trên với **source level Java 8**, parser/compiler cần từ chối cách dùng `var` này. Nếu analyzer cấu hình parser là Java 8 trong khi dự án dùng Java 17, nó cũng có thể báo *syntax not supported* hoặc bỏ phân tích một phần AST.

Sau khi được suy ra, `cleaned` vẫn có kiểu tĩnh (`String` trong ví dụ). Phân tích nullness vẫn cần hiểu `input.trim()` có thể ném NPE khi `input == null`; **không phải vì dùng `var` nên kiểu trở thành `Object` hoặc `Unknown`**.

### 3.3. AST không hiểu tính năng mới có thể tạo sai lệch về cảnh báo

```java
static int lengthIfString(Object value) {
    if (value instanceof String s) {
        return s.length();
    }
    return 0;
}
```

Pattern variable `s` chỉ có trên nhánh điều kiện `instanceof String` thành công, và tại đó `s` tham chiếu một `String` khác `null` (vì `null instanceof String` là `false`). Analyzer hỗ trợ ngữ nghĩa tương ứng có thể tránh cảnh báo NPE giả ở `s.length()`. Analyzer cũ **không parse được pattern** không thể được xem là đã kiểm tra logic này đầy đủ.

**Nguyên tắc:** parser báo lỗi không phải bằng chứng code có lỗi bảo mật. Đó có thể là **mismatch source level** hoặc phiên bản analyzer; cần khắc phục cấu hình/phần mềm trước khi tin kết quả rule sâu hơn.

## 4. `javac --release`, `-source` và `-target`: ba cờ không tương đương

### 4.1. Mục đích của từng tùy chọn

| Tùy chọn | Chức năng chính | Nó **không tự bảo đảm** điều gì? |
| --- | --- | --- |
| `-source N` / `--source N` | Dùng quy tắc cú pháp/source level Java `N`. | Không tự giới hạn toàn bộ API nền tảng theo Java `N`. |
| `-target N` / `--target N` | Sinh classfile cho target phiên bản `N`. | Không tự bảo đảm code không tham chiếu API chỉ xuất hiện ở JDK biên dịch mới. |
| `--release N` | Chọn source level, target classfile **và API Java SE nền tảng được hỗ trợ** ở release `N`. | Không tự bảo đảm dependency ngoài JDK, native code hoặc runtime config đều tương thích. |

`--release` được đưa vào từ JDK 9 để hỗ trợ biên dịch hướng tới một phiên bản Java SE cụ thể một cách có kiểm soát. Phạm vi release `N` nào được hỗ trợ phụ thuộc **phiên bản `javac` đang chạy**; không thể giả định mọi JDK mới đều có khả năng nhắm tới mọi JDK cổ.

### 4.2. Ví dụ: `String.isBlank()` xuất hiện từ Java 11

```java
public class ReleaseApiDemo {
    static boolean isEmptyOrWhitespace(String input) {
        return input.isBlank();
    }
}
```

Nếu dùng một compiler JDK hỗ trợ biên dịch cho Java 8 và Java 11, hai lựa chọn có kết quả khác nhau:

```bash
# Hướng tới Java 11: API isBlank() có trong Java 11.
javac --release 11 ReleaseApiDemo.java

# Hướng tới Java 8: phải từ chối isBlank() vì API này chưa tồn tại trong Java 8.
javac --release 8 ReleaseApiDemo.java
```

Lệnh `--release 8` cần báo lỗi phân giải `String.isBlank()` theo API Java 8. Trong khi đó, dùng **chỉ** `-source 8 -target 8` với compiler JDK mới hơn có thể vẫn nhìn thấy API từ JDK đang chạy compiler, dẫn tới một classfile target cũ nhưng **tham chiếu API không có trên Java 8**. Đây chính là lý do nên ưu tiên `--release` khi hỗ trợ một runtime Java SE cũ.

### 4.3. Tại sao source + target chưa đủ để bảo đảm runtime compatibility?

```text
Compiler JDK mới
   ├─ -source 8  → không dùng cú pháp Java mới hơn 8
   ├─ -target 8  → tạo định dạng classfile Java 8
   └─ classpath/platform APIs có thể vẫn chứa API của JDK mới

Khi chạy trên Java 8:
   classfile có thể nạp được
   nhưng gọi API không tồn tại có thể gây lỗi liên kết ở runtime.
```

Một lỗi điển hình khi liên kết API thiếu có thể là `NoSuchMethodError` (hoặc lỗi liên kết khác tùy trường hợp), **không nhất thiết** là `UnsupportedClassVersionError`. Ngược lại, nếu **định dạng classfile** mới hơn khả năng JVM, lỗi thường là `UnsupportedClassVersionError` ngay khi JVM cần nạp lớp liên quan. Cần phân biệt **lỗi API** với **lỗi bytecode version**.

### 4.4. Không chọn đồng thời hai cách cấu hình một cách mâu thuẫn

Trong cấu hình build, hãy chọn một **chính sách phiên bản thống nhất**. Nếu mục tiêu là Java 11, cấu hình `--release 11` thường phù hợp hơn việc kết hợp nhiều cờ `source`/`target` và đường dẫn thư viện nền tảng thủ công. Trên `javac`, `--release` không phải lựa chọn để tùy tiện trộn với các cờ `-source`/`-target` độc lập; các tổ hợp không được hỗ trợ hoặc mâu thuẫn sẽ bị từ chối. Hãy đọc tài liệu của **compiler đang dùng** để biết các cờ phối hợp hợp lệ.

Lưu ý rằng `--release` chỉ kiểm soát **API Java SE nền tảng** được compiler xem là khả dụng. Nếu ứng dụng tham chiếu JAR bên thứ ba được biên dịch cho Java mới hơn, hoặc thư viện tự gọi API không tồn tại trên runtime đích, cần kiểm tra **dependency compatibility** riêng.

## 5. Classfile version: analyzer đọc bytecode có thể bị giới hạn độc lập với Java runtime

Khi `javac` biên dịch một lớp Java, nó sinh **classfile** có một **major version** cho biết phiên bản định dạng phù hợp. JVM và thư viện đọc bytecode cần hiểu định dạng đó. Những mốc thông dụng:

| Java SE release | Major version của classfile thông thường | Ví dụ tình huống |
| --- | ---: | --- |
| Java 8 | 52 | Ứng dụng Java 8 hoặc thư viện cũ. |
| Java 11 | 55 | Ứng dụng xây trên target Java 11. |
| Java 17 | 61 | Bytecode target Java 17. |
| Java 21 | 65 | Bytecode target Java 21. |

Đây là **mối liên hệ cho classfile thông thường của những phiên bản nêu trên**; preview features có thể gắn dấu hiệu/điều kiện xử lý riêng. Không thể chỉ đọc major version rồi kết luận tất cả API hoặc hành vi runtime của chương trình đã tương thích.

### 5.1. Compiler, JVM và bytecode parser có những giới hạn khác nhau

```text
Mã Java → javac --release 17 → classfile major 61
                                │
                                ├── JVM hiểu major 61 → có thể nạp lớp
                                ├── JVM quá cũ → UnsupportedClassVersionError
                                └── analyzer dùng bytecode library cũ
                                    → có thể không đọc được classfile
```

Một analyzer **chạy được trên JDK mới** chưa chắc đã hỗ trợ đọc mọi classfile mới nếu **thư viện parser bytecode bên trong** không được cập nhật. Ngược lại, một analyzer có parser hỗ trợ classfile mới có thể đọc bytecode **mà không cần chạy chương trình ứng dụng** trên một JVM cùng target. Hai khả năng này không đồng nhất.

### 5.2. Quan sát bytecode với `javap`

Sau khi biên dịch một lớp trong thư mục thí nghiệm, có thể xem metadata và lệnh:

```bash
javac --release 11 -g ReleaseApiDemo.java
javap -verbose ReleaseApiDemo
javap -c -p ReleaseApiDemo
```

Trong kết quả `javap -verbose`, trường `major version` thể hiện định dạng classfile. `javap -c` hiển thị các lệnh bytecode, ví dụ lời gọi API. **Đây là cách kiểm tra cục bộ để học**, không phải điều kiện bắt buộc khi soạn bài. Cần đảm bảo `javac` đang dùng hỗ trợ release 11 và lớp được biên dịch không lỗi.

### 5.3. Bytecode có thể khác dù source gần như giống nhau

Một số cấu trúc ngôn ngữ được compiler hạ xuống các dạng bytecode/JVM feature khác nhau:

- Lambda/method reference thường dùng **`invokedynamic`** và bootstrap tương ứng.
- Phép nối chuỗi ở những compiler/target mới có thể dùng **`invokedynamic`**, thay vì một chuỗi lời gọi `StringBuilder` như trong một số bản biên dịch cũ. **Không nên khẳng định một opcode duy nhất cho mọi compiler và target**.
- Switch expression, pattern variables và những cấu trúc mới được hạ thành các lệnh kiểm tra/nhánh mà analyzer bytecode phải khôi phục thành CFG hợp lý.
- Một số thành viên có thể được compiler sinh thêm (ví dụ bridge methods cho trường hợp generic/covariant return), cần được phân biệt với phương thức nghiệp vụ trong call graph.

Vì vậy, **cùng ý tưởng nguồn** nhưng khác source/target/compiler có thể đưa tới **các mẫu bytecode khác nhau**. Một quy tắc dò lỗi dựa trên pattern opcode quá cứng có thể bỏ sót một bản biên dịch hợp lệ; analyzer dựa trên ngữ nghĩa data flow/call graph thường có cơ hội bao phủ rộng hơn.

## 6. Phiên bản thư viện Java SE và dependency bên thứ ba không phải một tập

### 6.1. `--release` kiểm soát API nền tảng nhưng không tự kiểm tra mọi JAR

```java
class ApiBoundary {
    static boolean hasText(String input) {
        return input != null && !input.isBlank();
    }
}
```

Với `--release 8`, API `String.isBlank()` không được phép tham chiếu, dù JDK dùng để chạy `javac` có API đó. Đây là một cơ chế để phòng **nhầm API Java SE**. Tuy nhiên, nếu ứng dụng còn phụ thuộc vào `external-library.jar` chỉ hỗ trợ Java 17, compiler có thể phát hiện một số trường hợp không đọc được classfile của thư viện, nhưng **không có cam kết** rằng chỉ `--release 8` sẽ kiểm chứng hết mọi đặc tính runtime và các dependency xuyên nhiều tầng.

### 6.2. Tương thích classfile khác với tương thích API và hành vi

Một thư viện có classfile major 52 (Java 8) **có thể** vẫn tham chiếu một native library, một service provider hoặc API tùy chọn không hiện diện khi chạy. Một thư viện khác có bytecode cùng major version nhưng dùng reflection để gọi API được thêm vào JDK mới; lỗi chỉ bộc lộ ở những đường runtime cụ thể.

Do đó, khi nói "dependency tương thích Java 8", cần cân nhắc **ít nhất** định dạng classfile, các API nền tảng và dependency ngoài, module/class loader, native code và điều kiện thực tế của môi trường chạy. Việc giải được symbol ở compile time là **cần**, nhưng không luôn **đủ** để chứng minh thành công ở runtime.

### 6.3. Lời gọi đa hình phụ thuộc tập lớp analyzer thấy

```java
interface Formatter {
    String format(String value);
}

class SafeFormatter implements Formatter {
    public String format(String value) {
        return value == null ? "" : value.trim();
    }
}

class NullableFormatter implements Formatter {
    public String format(String value) {
        return null;
    }
}

static int length(Formatter formatter, String value) {
    return formatter.format(value).length();
}
```

Nếu analyzer thấy **chỉ** `SafeFormatter` trong classpath và giả định một thế giới đóng, nó có thể không xét đường `NullableFormatter.format()` trả `null`. Nếu bản deploy có plugin dùng `NullableFormatter` thì **thiếu lớp ở phạm vi phân tích gây nguy cơ false negative**. Nếu môi trường triển khai bảo đảm không bao giờ tạo `NullableFormatter` nhưng analyzer giữ cả hai đích, có thể xuất hiện cảnh báo NPE mang tính bảo thủ — **false positive** đối với cấu hình deploy ấy.

Kết luận chính xác cần biết **tập lớp, entry point, cách tạo receiver, class loader và assumption của call graph**; chỉ biết phiên bản JDK không xác định hết không gian chương trình.

## 7. `-classpath` và `--module-path`: quyết định analyzer phân giải được những gì

Classpath và module path không phải chi tiết phụ trợ. Chúng quyết định những kiểu/phương thức nào được tìm thấy, overload nào phù hợp, implementation nào được coi là hiện diện và đôi khi annotation hay summary nào được áp dụng.

### 7.1. Classpath cho các thư viện truyền thống

```bash
# Cú pháp ví dụ trên môi trường dùng classpath separator ';' (như Windows).
javac --release 17 -cp "libs/app-api.jar;libs/util.jar" App.java
```

Trên những hệ điều hành khác, dấu phân tách classpath thường khác (ví dụ `:` trên nhiều môi trường Unix). Khi copy lệnh sang CI, cần dùng đúng cú pháp của shell và hệ điều hành, **không** copy dấu `;` của Windows nguyên xi mà không kiểm tra.

Analyzer thiếu `app-api.jar` có thể không biết `Processor.run` thực sự trả `@Nullable` hay `@NonNull`, hoặc không phân giải được đích gọi. Nó có thể chuyển sang `Unknown`, cảnh báo thừa hoặc **bỏ sót** nếu chính sách xử lý unresolved call không bảo thủ.

### 7.2. Module path và hệ module Java 9+

Từ Java 9, **Java Platform Module System (JPMS)** bổ sung `module-info.java`, yêu cầu đọc module và các quy tắc `exports`, `opens`, `requires`. Khi ứng dụng dùng module tường minh, `--module-path` mô tả vị trí module được compiler/tool xem xét.

Ví dụ một khai báo module mang tính minh họa:

```java
module com.example.app {
    requires java.sql;
    exports com.example.api;
}
```

`requires java.sql` thể hiện module cần đọc module `java.sql`; `exports com.example.api` cấp quyền truy cập thông thường tới public types của package đó cho các module đọc phù hợp. `opens` liên quan đến **deep reflection** theo điều kiện module. Nếu analyzer **bỏ qua module graph hoặc dùng module path không giống build**, nó có thể nhận diện sai khả năng truy cập hoặc thiếu code thật sự liên quan.

### 7.3. `--add-exports`, `--add-opens`, `--patch-module` có phạm vi khác nhau

| Tùy chọn/cấu hình | Ý tưởng chính | Lưu ý bảo đảm |
| --- | --- | --- |
| `--add-exports` | Cấp quyền truy cập thêm vào package của một module trong phạm vi áp dụng. | Không đồng nghĩa code tự nhiên không dùng reflection hay không có lỗi. |
| `--add-opens` | Mở package phục vụ **deep reflection** ở runtime theo phạm vi áp dụng. | Đây chủ yếu là tùy chọn runtime; không được gán là thay thế cho `--add-exports` khi compiler cần truy cập kiểu. |
| `--patch-module` | Bổ sung/thay đổi nội dung một module trong phạm vi build/chạy được cấu hình. | Có thể làm thay đổi **những class được coi là thuộc module**, cần ghi vào bằng chứng tái lập. |

Một số tùy chọn compiler/runtime không thể phối hợp tự do với `--release` hoặc bị giới hạn theo release. Chẳng hạn không thể chỉ thêm `--add-exports` một cách tùy ý để phá lớp giới hạn API nền tảng của `--release`; nếu gặp lỗi cờ không tương thích, phải xem tài liệu `javac` phiên bản hiện tại thay vì lờ đi lỗi và báo analysis complete.

### 7.4. Reflection và `opens` ảnh hưởng đến đường runtime

```java
Class<?> type = Class.forName(configuredClassName);
Object instance = type.getDeclaredConstructor().newInstance();
```

Điểm gọi trên không chỉ phụ thuộc `configuredClassName`. **Class loader, module accessibility, khả năng truy cập constructor và cách khởi tạo lớp** quyết định đường thực thi. Một analyzer không mô hình hóa điều kiện truy cập có thể coi một target không khả thi là khả thi (cảnh báo thừa) hoặc lỡ bỏ target khả thi (bỏ sót). Dữ liệu kiểu/module/JDK cần phù hợp với **runtime mục tiêu**, không chỉ compile classpath.

## 8. Multi-release JAR: cùng một JAR, code hiệu lực có thể khác giữa các JDK

Từ Java 9, một **multi-release JAR** có thể chứa những phiên bản class khác nhau trong các đường dẫn như `META-INF/versions/9/`, `META-INF/versions/11/`, với manifest đánh dấu `Multi-Release: true`. Runtime đủ khả năng sẽ chọn class version phù hợp theo quy tắc của cơ chế này.

```text
library.jar
├── META-INF/MANIFEST.MF          (Multi-Release: true)
├── com/example/Codec.class       (bản nền)
└── META-INF/versions/11/
    └── com/example/Codec.class   (bản dành cho Java 11+)
```

Nếu `Codec.decode` ở bản nền trả `null` với một đầu vào nhưng bản Java 11 sửa để luôn trả `NonNull` trên đường bình thường, kết luận nullness **có thể khác nhau** theo class mà runtime chọn. Một analyzer chỉ đọc **bản nền** có thể báo thừa trên Java 11; một analyzer chỉ đọc **bản Java 11** có thể bỏ sót lỗi khi triển khai trên Java 8.

Đó là ví dụ **giả định về hai implementation** để minh họa, không khẳng định API `Codec` thực tồn tại hay JAR nào đang có cách xử lý này. Khi phân tích multi-release JAR, cần xác minh công cụ có hiểu metadata và **runtime/JDK target** nào được dùng để chọn class có hiệu lực.

### 8.1. Một chữ ký giống nhau chưa chắc có cùng transfer function

Đối với một rule data flow, model của `Codec.decode(String)` có thể phải mô tả:

```text
JDK mục tiêu A: result có thể null
JDK mục tiêu B: result không null trên đường trả bình thường
```

Nếu một model áp dụng phiên bản B lên runtime A, analyzer có thể loại mất đường NPE thật. Nếu ngược lại, có thể tạo cảnh báo giả. Đây là lý do **versioning của library model** quan trọng không kém `javac --release` và classfile parser.

## 9. Annotation processing và code generation


Trong Java, **annotation processor** có thể chạy trong giai đoạn biên dịch, phát diagnostic hoặc sinh thêm **source, class và tài nguyên**. Bên cạnh đó, code generator, compiler plugin hoặc bytecode transformer có thể tạo/sửa code theo cơ chế riêng. Vì vậy, **source tree trước build chưa chắc chứa tất cả code thực sự nằm trong artifact** mà CI và production dùng.

### 9.1. Mã được sinh có thể nằm ngoài source tree

Giả sử một tool đọc schema và sinh DTO:

```text
src/main/java/OrderService.java      (source do người viết)
generated-sources/OrderDto.java      (source được tạo trong build)
build/classes/OrderService.class
build/classes/OrderDto.class
```

Một analyzer chỉ xem `src/main/java` có thể không thấy `OrderDto`, nên không phân giải được accessor, field hoặc annotation trên class ấy. Analyzer bytecode chạy **sau build** có thể thấy `OrderDto.class` nếu class được sinh và biên dịch thành công. Nhưng nếu code còn qua transformer/instrumentation, nội dung classfile và source mapping cũng có thể khác các file do người viết.

### 9.2. Tùy chọn annotation processing phải được hiểu theo phiên bản

| Tùy chọn `javac` | Vai trò | Điều ảnh hưởng đến analyzer |
| --- | --- | --- |
| `-processor` | Chỉ định processor được chọn. | Bộ diagnostic hoặc code sinh có thể thay đổi. |
| `-processorpath` / `--processor-path` | Đường dẫn tìm các processor. | Thiếu processor hoặc dependency có thể khiến build khác dự kiến. |
| `-proc:only` | Thực hiện xử lý annotation nhưng không hoàn tất biên dịch classfile như một lượt build bình thường. | Không được coi output đó là artifact đầy đủ. |
| `-proc:none` | Vô hiệu hóa annotation processing. | Không có code/diagnostic phụ thuộc processors của lượt build đó. |
| Processor configuration của build tool | Chỉ định processors và options một cách tường minh. | Quyết định mã thực sự được sinh ra và các rule được áp dụng. |

**Chú ý về JDK:** hành vi **tự phát hiện và tự chạy processor theo mặc định** đã thay đổi theo các đời JDK. Không nên suy luận rằng chỉ vì một processor nằm trên classpath thì nó **chắc chắn chạy**. Khi kết quả analysis phụ thuộc generated code, cần cấu hình và xác minh processor thực sự đã chạy trong pipeline mục tiêu.

### 9.3. Có annotation không đồng nghĩa có runtime guard

Ví dụ minh họa **ý định đặc tả**, không phải API có sẵn trong JDK:

```java
// Giả định dự án có annotation @NonNullHint.
@NonNullHint
String getName() {
    return name;
}
```

Nếu một checker nhận diện annotation, nó có thể dùng `NonNull` làm **giả định** hoặc **kiểm tra thân hàm**. Nếu một plugin/code generator tạo mã kiểm tra null, đó là **hiệu ứng của plugin** khi nó được bật. Nếu annotation chỉ là metadata, JVM không tự chèn guard. Analyzer cần phân biệt **lời hứa** với **code bảo vệ runtime thực sự tồn tại trong artifact**.

### 9.4. Đừng đánh đồng annotation processor và mọi công cụ sinh mã

Processor có thể chỉ phát lỗi ở build mà **không sinh class**. Một generator từ schema có thể chạy **trước javac** và không liên quan annotation processing. Một compiler plugin cũng có thể biến đổi AST hoặc classfile theo cách khác. Khi phân tích kết quả, nên ghi rõ **bước build nào sinh ra thứ gì**, thay vì phát biểu chung chung “annotation đã tạo code”.

## 10. Debug information, tên tham số và compiler warnings

Một số tùy chọn chủ yếu thay đổi **metadata của classfile**, không thay đổi thuộc tính bảo mật của thuật toán. Nhưng metadata có thể giúp analyzer bytecode ánh xạ cảnh báo về source và xây mô hình framework.

### 10.1. `-g` và `-g:none` ảnh hưởng đến báo cáo vị trí nguồn

`-g` yêu cầu sinh thông tin debug rộng hơn (ví dụ dòng nguồn và biến local), còn `-g:none` loại thông tin debug tương ứng. Có thể tự xem output trên một chương trình thử nghiệm:

```bash
javac --release 11 -g ReleaseApiDemo.java
javap -verbose ReleaseApiDemo

javac --release 11 -g:none ReleaseApiDemo.java
javap -verbose ReleaseApiDemo
```

Trong classfile, những thuộc tính như `LineNumberTable` và `LocalVariableTable` có thể giúp gắn cảnh báo vào **dòng/biến nguồn**. Thiếu chúng có thể khiến thông báo hiển thị vị trí kém hữu ích. Nhưng analyzer vẫn có thể phân tích **operand stack, local slots và CFG** để tìm nhiều kiểu lỗi; **thiếu tên biến local không làm mọi phân tích taint trở nên bất khả thi**.

### 10.2. `-parameters` và reflection trên tên tham số

```java
public class ParamDemo {
    public void search(String queryText, int limit) {}
}
```

Biên dịch với `-parameters` có thể lưu metadata tên tham số trong classfile để reflection (`java.lang.reflect.Parameter`) truy vấn được tên khai báo. Nếu không có metadata đó, reflection có thể chỉ hiển thị tên tổng hợp như `arg0`/`arg1`. **Method descriptor vẫn có kiểu và thứ tự tham số** dù không có tên nguồn.

Một model cho binding của framework có thể phụ thuộc tên tham số. Nhưng nhiều framework có cách truyền tên tường minh qua annotation hoặc metadata khác; do vậy **thiếu `-parameters` không đồng nghĩa tất cả lời gọi và mọi input binding đều sai**. Hãy xác minh framework/phiên bản đang dùng.

### 10.3. `-Xlint` và `-Werror` không thay cho SAST chuyên sâu

```bash
javac -Xlint:all Demo.java
javac -Xlint:all -Werror Demo.java
```

`-Xlint` bật các nhóm cảnh báo compiler phù hợp với phiên bản `javac`; `-Werror` chuyển cảnh báo compiler thành lý do fail build. Chúng hữu ích cho chất lượng code, **không đồng nghĩa đã chạy symbolic execution, taint analysis hoặc mọi rule nullness**.

```java
static int risky(String input) {
    return input.length();
}
```

Đoạn trên có thể ném NPE khi `input == null`, nhưng `javac` chuẩn **không buộc phải chứng minh nullness của mọi tham số**. Không có warning `javac` không chứng minh code an toàn; một bộ phân tích chuyên dụng có thể cần thêm entry point và contract để đánh giá.

## 11. Preview features phải đúng release và có hỗ trợ từ analyzer

Một số tính năng Java trải qua giai đoạn **preview** trước khi trở thành chuẩn. Việc dùng preview feature có thể đòi hỏi cờ tương ứng cả khi **biên dịch** và **thực thi**, đồng thời analyzer phải hiểu cú pháp, AST và những đặc điểm classfile được sinh.

### 11.1. Sơ đồ lệnh theo nguyên tắc

```bash
# Với javac từ JDK N và tính năng preview của chính release N:
javac --enable-preview --release N PreviewDemo.java

# Chạy bằng runtime phù hợp với preview classfile đó:
java --enable-preview PreviewDemo
```

`N` là ký hiệu thay thế, **không phải một giá trị cờ thật**. Khi dùng, thay bằng release **mà javac hiện tại cho phép bật preview**. Không thể tự ý dùng một compiler rất mới rồi yêu cầu nó biên dịch preview syntax của release bất kỳ trong quá khứ.

### 11.2. Compiler hỗ trợ chưa có nghĩa analyzer hỗ trợ

Hai câu hỏi cần tách:

1. **Compiler có chấp nhận cú pháp source với các cờ release/preview được chọn không?**
2. **Analyzer có parse được cú pháp và bytecode có liên quan, đồng thời mô hình ngữ nghĩa đúng không?**

Nếu analyzer cũ bỏ qua class hoặc báo `unsupported syntax`, không nên coi kết quả các file còn lại là **phân tích toàn diện**. Cần ghi nhận phần chưa xét hoặc chọn phiên bản analyzer phù hợp.

### 11.3. Preview language không đồng nghĩa incubator API

Một số API/module Java ở trạng thái **incubator** có cơ chế cấu hình khác với tính năng cú pháp **preview**. Không nên áp dụng một cờ hay giả định duy nhất cho cả hai. Điểm chung đối với static analysis là **phải xác định đúng release, API surface và model thực sự được tool hỗ trợ**.

## 12. Bảng đối chiếu tùy chọn và tác động đến phạm vi phân tích

| Cấu hình | Thông tin được thay đổi | Nguy cơ khi analyzer dùng cấu hình khác |
| --- | --- | --- |
| `--release N` | Cú pháp, target classfile, API Java SE của release N. | Platform API model hoặc bản bytecode khác mục tiêu. |
| `-source N` | Source level/parser. | Không đọc được syntax mới; sai phạm vi biến pattern. |
| `-target N` | Classfile version. | Bộ đọc bytecode/JVM target không hỗ trợ. |
| `-cp` | Loại kiểu, overload, annotation, thư viện hiện diện. | Mất cạnh call graph hoặc sai summary nullness/taint. |
| `--module-path` | Module resolution/readability. | Nhầm phạm vi class, exports, reflection target. |
| `-processorpath` và processor config | Generated code và checker diagnostics. | Thiếu class được sinh hoặc bỏ qua kiểm tra annotation. |
| `-g`/`-g:none` | Debug/source mapping. | Không định vị được dòng/biến rõ ràng. |
| `-parameters` | Metadata tên tham số. | Framework model/binding thiếu tên cần suy luận. |
| `--enable-preview` | Cho phép preview feature theo release phù hợp. | Analyzer cũ không parse được hoặc không hiểu bytecode. |
| `-Xlint`, `-Werror` | Compiler warnings và chính sách fail build. | Nhầm “compiler passed” thành “SAST passed”. |

Khi debug sự khác nhau giữa IDE và CI, nên so sánh **invocation compiler và analyzer thật sự** thay vì chỉ nhìn mục “Language Level” trong giao diện IDE. Cấu hình hiển thị ở IDE không nhất thiết là cấu hình được dùng để tạo artifact trên CI.


## 13. Phạm vi phân tích source và bytecode không phải lúc nào cũng giống nhau

Một công cụ quét **source** thường bắt đầu bằng parse AST và phân giải symbol, còn một công cụ quét **bytecode** bắt đầu từ classfile và dựng CFG/data flow từ opcode. Cả hai vẫn cần mô hình JDK và dependency, nhưng những gì được xem là “chương trình đầu vào” có thể khác nhau.

| Khía cạnh | Analyzer source | Analyzer bytecode |
| --- | --- | --- |
| Ngôn ngữ được hỗ trợ | Cần parser tương thích source level. | Cần classfile parser hiểu major version và cấu trúc mới. |
| Code được sinh khi build | Có thể thiếu nếu chỉ quét source tree trước generation. | Có thể thấy class đã sinh sau build. |
| Generic/type syntax | Thường nhìn được khai báo và cấu trúc source rõ. | Nhiều kiểu generic được **erasure**; có thể dựa vào signature metadata còn lại. |
| Debug/source location | AST và dòng nguồn có sẵn nếu code được giao. | Cần metadata/nguồn khớp để báo vị trí chính xác. |
| JDK platform API | Phải có symbol/API đúng target. | Phải mô hình đúng những method được gọi và runtime/API target. |
| Runtime-only code | Không tự thấy class được nạp sau này. | Không tự thấy plugin/native nếu artifact không được cung cấp. |

### 13.1. Hai analyzer có thể khác nhau mà không ai “nói dối”

Ví dụ một analyzer source cảnh báo tại `OrderDto.getId()` vì chưa thấy source sinh ra từ processor. Analyzer bytecode chạy sau build có `OrderDto.class` và biết getter trả về primitive `long`, nên không báo tại vị trí đó.

Ngược lại, analyzer source được tích hợp vào compiler có thể hiểu annotation type-use và hợp đồng cụ thể, trong khi analyzer bytecode thiếu annotation metadata hoặc thiếu thư viện model nên không suy ra điều tương tự. Khi so sánh, cần hỏi **phạm vi đầu vào và loại bằng chứng** thay vì chỉ đếm tổng warning.

### 13.2. Không đồng nhất bytecode của compiler với code được JIT thực thi

`javac` sinh classfile; **JVM** có thể thực hiện JIT compilation và tối ưu ở runtime. Tùy chọn `-target` kiểm soát classfile version, **không** có nghĩa nó cố định mọi tối ưu hoặc đường máy sẽ chạy.

Static analysis thông thường suy luận trên **ngữ nghĩa Java/bytecode**, không cần phỏng đoán mọi lệnh máy mà JIT có thể sinh. Tuy nhiên, hành vi native, reflection, concurrency, I/O và các lớp được nạp động vẫn có thể ảnh hưởng độ đúng của mô hình.

## 14. Case study: cùng source, ba cấu hình và ba kiểu kết luận khác nhau

Xét ví dụ Java tối giản:

```java
public class VersionedSearch {
    static boolean hasText(String input) {
        return input != null && !input.isBlank();
    }
}
```

### 14.1. Ba bản cấu hình giả định

| Cấu hình | Kết quả kỳ vọng từ compiler | Ý nghĩa với phân tích |
| --- | --- | --- |
| **A:** `javac --release 8` | Không biên dịch vì `String.isBlank()` chưa có trong API Java 8. | Không tồn tại artifact Java 8 hợp lệ được tạo từ source nguyên trạng. |
| **B:** `javac --release 11` | Có thể biên dịch thành công với compiler hỗ trợ release 11. | Analyzer nên dùng semantics/API Java 11 và classfile tương ứng. |
| **C:** Compiler mới, chỉ `-source 8 -target 8` | Có thể cho phép tham chiếu API của JDK mới dù target classfile cũ. | Artifact có nguy cơ không chạy được trên Java 8 vì thiếu method. |

**Điểm phân tích:** B không chứng minh mọi input an toàn cho mọi thuộc tính. Nó chỉ nói source và API ở ví dụ tương thích với Java 11 về mặt compile. Analyzer nullness có thể suy ra nhờ short-circuit: tại `input.isBlank()`, điều kiện `input != null` đã đúng. Đó là kết luận **data flow** riêng, khác kết luận **version compatibility**.

### 14.2. Không được dùng một lỗi môi trường để che một lỗi chương trình

Giả sử CI dùng `--release 8` và build fail vì `isBlank()`, còn IDE đang bật JDK 17 nên không báo lỗi API. Giải pháp đúng là chọn phiên bản Java SE mục tiêu, cập nhật cấu hình **đồng nhất**, hoặc sửa source để dùng API phù hợp. Không nên vô hiệu hóa toàn bộ static analysis vì “IDE xanh” hoặc tự đổi target của CI mà không xét runtime production.

Nếu runtime thực là Java 8 và yêu cầu dự án phải tương thích Java 8, có thể viết mã không phụ thuộc API Java 11:

```java
public class VersionedSearch {
    static boolean hasText(String input) {
        return input != null && !input.trim().isEmpty();
    }
}
```

Ví dụ thay thế sử dụng API có sẵn trong Java 8 nhưng có **ngữ nghĩa không hoàn toàn tương đương** với `isBlank()` trong mọi trường hợp Unicode: `trim()` và `isBlank()` không có cùng định nghĩa whitespace. Vì thế, đổi API để tương thích phiên bản **cũng phải kiểm tra yêu cầu nghiệp vụ và test hành vi**, không chỉ biên dịch thành công.

### 14.3. Khi static analyzer nói “unknown target”

Nếu analyzer dùng classpath khác CI, nó có thể không tìm được một overload, provider hoặc JDK API. Một số công cụ sẽ báo `UNKNOWN`, một số dùng xấp xỉ bảo thủ, một số bỏ qua lời gọi. Các kết quả ấy có **hệ quả khác nhau**:

- **Unknown được bảo thủ hóa:** có thể tăng false positive do giả định nhiều return/heap effects có thể xảy ra.
- **Unknown bị coi như lời gọi không có hiệu ứng:** có thể tạo false negative, ví dụ bỏ qua taint đi qua thư viện.
- **Unknown được báo là incomplete:** không thể biến kết quả còn thiếu thành chứng minh “không có lỗi”.

Không nên tự kết luận mọi warning khác nhau giữa IDE và CI là “tool bug” trước khi so sánh JDK, bytecode, API, dependency và processor configuration.

## 15. Cấu hình build và CI: toolchain khác với source/target

Hệ thống build thường có khái niệm **toolchain** để chỉ JDK được dùng chạy các công cụ như compiler. Toolchain không tự thay thế cho chính sách source/API/bytecode target.

### 15.1. Minh họa Maven Compiler Plugin

```xml
<!-- Mẫu khai báo thuộc tính trong pom.xml -->
<properties>
    <maven.compiler.release>11</maven.compiler.release>
</properties>
```

Khi dùng **phiên bản Maven Compiler Plugin phù hợp** và JDK compiler hỗ trợ `--release 11`, thuộc tính này là cách phổ biến để truyền mục tiêu release. Tuy nhiên, nó **không tự chọn JDK 11** làm compiler, không thiết lập JDK runtime production và không bảo đảm mọi plugin hoặc dependency khác tương thích. Nếu cần buộc JDK build cụ thể, phải dùng toolchain/configuration phù hợp và xác nhận phiên bản Maven/plugin thực.

### 15.2. Minh họa Gradle Java toolchain và release

```groovy
// Ví dụ Groovy DSL, phụ thuộc phiên bản Gradle/Java plugin phù hợp.
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 11
}
```

Ở mô hình này, **JDK 17** được chọn cho **Java compiler toolchain**, trong khi `options.release = 11` hướng source/API/classfile tới Java 11 theo khả năng hỗ trợ của compiler. Điều này **không tự xác định JVM chạy mọi Gradle task/plugin hoặc JVM chạy ứng dụng sản xuất**. Nếu CI chạy một bước analyzer bytecode khác, phải kiểm tra analyzer có đọc artifact đúng bước và classpath đúng hay không.

Các ví dụ build chỉ minh họa **ý nghĩa cấu hình**; không nên copy nguyên vào một hệ thống có phiên bản build tool khác mà không xác minh cú pháp và hỗ trợ của phiên bản đó.

### 15.3. Ba lệnh kiểm tra môi trường nhưng không được đồng nhất

```bash
java -version
javac -version
javac --help
```

- `java -version` cho biết runtime được gọi bằng lệnh `java` trên đường tìm kiếm hiện tại.
- `javac -version` cho biết compiler được gọi bằng lệnh `javac` trong môi trường đó.
- `javac --help` cho biết tùy chọn được compiler hiện tại công bố, gồm các release có thể được hỗ trợ.

Cả ba **không tự xác nhận** build tool đã dùng đúng những binary ấy, nếu toolchain hoặc environment override được cấu hình. Cần kiểm tra **actual build invocation** và artifact cuối cùng. Tương tự, một IDE có thể dùng JDK cho trình chỉnh sửa khác JDK mà build task thực sự dùng.

### 15.4. Một bảng cấu hình tái lập tối thiểu

```text
Project revision:       <commit / source snapshot>
Compiler JDK:          <version + vendor + invoked path>
Source / target:       <--release N hoặc cặp flags chính xác>
Runtime target:        <JDK/JRE, OS, architecture>
Classpath/module path: <resolved dependency versions>
Annotation processing: <processors, versions, options, generated output>
Build tool:            <name + version + toolchain config>
Analyzer:              <version, JDK chạy analyzer, parser/bytecode support>
Rules/models:          <rule set, nullness/taint models, suppressions>
Limits:                <time/depth/memory budget, incomplete policies>
```

Các trường này giúp so sánh hai lần quét. Nếu chỉ lưu số finding mà không lưu các điều kiện ấy, **chênh lệch do môi trường** có thể bị hiểu nhầm thành chênh lệch chất lượng mã.

## 16. Java security: phiên bản và phạm vi thư viện ảnh hưởng đến luồng taint

Xét đoạn code với JDBC:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;

class SearchService {
    static void unsafe(Statement statement, String userInput)
            throws SQLException {
        statement.executeQuery(
                "SELECT id FROM users WHERE name = '" + userInput + "'");
    }

    static void safer(Connection connection, String userInput)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement query = connection.prepareStatement(sql)) {
            query.setString(1, userInput);
            query.executeQuery();
        }
    }
}
```

Giả sử `userInput` có thể đến từ nguồn HTTP không đáng tin cậy. Một **taint analyzer** cần mô hình đúng `java.sql.Statement.executeQuery(String)` là sink tiêu thụ **SQL text**, và phân biệt với `PreparedStatement.setString(...)` để binding **giá trị**. Nếu tool không có model JDBC, không được tin rằng `0 SQL findings` chứng minh không có injection.

Cấu hình Java đúng release là cần thiết nhưng chưa đủ: ứng dụng có thể dùng **JDBC driver bên thứ ba**, những proxy/lớp generated code và framework data-binding. Chúng có thể ảnh hưởng đến source/propagator/sink path và sự chính xác của call graph.

### 16.1. Phiên bản ngôn ngữ không phải sanitizer

Dùng `--release 17` thay vì `--release 11` không làm lời nối chuỗi SQL trong `unsafe` trở thành an toàn. Tương tự, `-parameters` hoặc `-g` không xóa taint. **Version compatibility** và **security data flow** là hai thuộc tính độc lập cần kiểm tra bằng những rule và bằng chứng tương ứng.

### 16.2. Thay đổi JDK có thể làm thay đổi model API

Một version mới có thể thêm API, đổi implementation của thư viện chuẩn hoặc thay cách compiler hạ source thành bytecode. Analyzer cũ không nhận diện lời gọi mới, multi-release JAR hoặc generated code có thể **bỏ sót** luồng taint. Ngược lại, model bảo thủ quá rộng có thể tạo false positive khi API mới thực tế bảo vệ dữ liệu đúng cách.

Không nên khẳng định một cặp JDK/analyzer bất kỳ gặp vấn đề ấy nếu chưa xem **phiên bản và rule cụ thể**. Nguyên tắc là **mô hình phải tương thích với code thực sự được biên dịch và triển khai**.


## 17. Chẩn đoán sai lệch: đọc triệu chứng thay vì đoán nguyên nhân

Khi công cụ cảnh báo khác giữa máy phát triển và CI, **không nên vội gắn nhãn false positive**. Trước hết cần xác định chính xác bước nào đang không tương thích.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm chứng |
| --- | --- | --- |
| IDE nhận cú pháp nhưng CI báo lỗi parser | Source level, compiler JDK hoặc analyzer parser khác nhau. | Đối chiếu source release và phiên bản parser. |
| Biên dịch tạo classfile nhưng analyzer không đọc được | Bytecode reader không hỗ trợ classfile major version. | Xem `javap -verbose` và hỗ trợ version của analyzer. |
| Build thành công nhưng JVM cũ báo `UnsupportedClassVersionError` | Classfile được sinh cho Java mới hơn JVM đích. | Xem major version và phiên bản runtime thực tế. |
| Build trên JDK mới, chạy JDK cũ báo `NoSuchMethodError` | Có thể tham chiếu API không tồn tại ở runtime cũ hoặc dependency khác phiên bản. | So sánh `--release`/API compile và classpath runtime. |
| Rule NPE chỉ báo trên CI | CI có caller/dependency/annotation model khác IDE. | So sánh entry points, rule set, classpath và summaries. |
| Analyzer mất dấu SQL taint khi qua thư viện | Thiếu propagator hoặc thiếu JAR/bytecode liên quan. | Theo dõi data-flow trace qua receiver, return, field và calls. |
| Source analyzer nói “cannot resolve symbol” trên lớp được sinh | Chưa chạy processor/generator hoặc chưa nạp generated sources. | Kiểm tra thứ tự build và đường dẫn generated sources. |
| Báo cáo chỉ có tên `arg0` hoặc thiếu dòng nguồn | Metadata tên tham số/debug info không có hoặc bị biến đổi. | Kiểm tra `-parameters`, `-g` và source–class mapping. |
| Reflection tới plugin không được phân giải | Thiếu runtime artifact, module access hoặc model loader. | Xác định classpath/module path, class loader và plugin thực tế. |
| CI xanh nhưng không thấy rule bảo mật | Analyzer không chạy, rule disabled, timeout hoặc phân tích incomplete. | Kiểm tra invocation, exit status, báo cáo bao phủ và diagnostic. |
| Nhiều finding sau nâng cấp JDK | API/model/bytecode thay đổi hoặc độ chính xác parser khác. | So sánh từng rule và điều kiện quét, không chỉ tổng số finding. |

### 17.1. Hai kiểu sai lệch nghiêm trọng

**False positive vì phạm vi quá rộng hoặc model thiếu chính xác.** Ví dụ một analyzer giữ mọi implementation của interface trên classpath, dù bản deploy thực tế chỉ dùng implementation trả non-null. Nó có thể báo NPE trên một đường không có thật trong runtime đó.

**False negative vì phạm vi quá hẹp hoặc giả định sai.** Ví dụ analyzer không phân giải được class được nạp động, nên không thấy lời gọi đến phương thức xây SQL từ input không tin cậy. Việc không có cảnh báo có thể chỉ phản ánh **đường chưa được dựng**, không phải tính an toàn.

Cả hai trường hợp đều liên quan **phạm vi phân tích**, không chỉ chất lượng rule.

### 17.2. Những câu hỏi cần hỏi trước khi suppress

1. Cảnh báo thuộc **rule nào** và có giải thích source→sink/CFG/path condition không?
2. File source **đã thực sự được parse** chưa, hay bị bỏ qua do source level?
3. Classfile/thư viện **đã đọc được** chưa, hay bị từ chối vì major version?
4. Có **đúng Java SE API, overload, module và class loader** đang chạy không?
5. Generated code, annotation processor, framework entry points có được bao phủ không?
6. Lời gọi nào bị xem là `Unknown`, thiếu summary hoặc bị dừng vì resource limit?
7. Có witness thực thi được hoặc chứng minh đường `UNSAT` không?
8. Nếu báo “no findings”, công cụ có thực sự **hoàn tất** trong phạm vi mục tiêu không?

Một lời giải thích theo **cấu hình và bằng chứng** giúp triage đáng tin hơn câu “máy tôi không thấy lỗi”.

## 18. Thí nghiệm Java có thể tự chạy: kiểm tra source, API và classfile

Thí nghiệm dưới đây chỉ dùng **JDK** và một file nguồn; không cần thư viện bên thứ ba. Mục tiêu là quan sát ba thứ: **biên dịch có chấp nhận API không**, **major version classfile là gì** và **kết luận SAST cần thêm gì**.

### 18.1. Source thử nghiệm

Lưu thành `ReleaseApiDemo.java`:

```java
public class ReleaseApiDemo {
    static boolean hasVisibleText(String input) {
        return input != null && !input.isBlank();
    }

    public static void main(String[] args) {
        String input = args.length == 0 ? " example " : args[0];
        System.out.println(hasVisibleText(input));
    }
}
```

`String.isBlank()` có trong Java SE 11 nhưng không có ở Java SE 8. Biểu thức dùng toán tử `&&` có **short-circuit evaluation**, nên với `input == null`, vế phải không chạy. Đó là kết luận **luồng điều khiển và nullness** độc lập với câu hỏi về API compatibility.

### 18.2. Bước 1: chọn compiler và xem khả năng hỗ trợ

```bash
javac -version
javac --help
```

Một `javac` đủ mới và hỗ trợ release 8/11 có thể dùng cho hai phép thử tiếp theo. Nếu compiler không hỗ trợ release đích, phải dùng compiler phù hợp, **không** diễn giải lỗi “release không được hỗ trợ” thành lỗi của source Java.

### 18.3. Bước 2: ép vào API Java 8 và Java 11

```bash
# Dự kiến thất bại vì isBlank() chưa có trong API Java 8.
javac --release 8 ReleaseApiDemo.java

# Dự kiến thành công với compiler hỗ trợ Java 11.
javac --release 11 ReleaseApiDemo.java
```

Không cần chạy lệnh trên repository sản phẩm: đây là thí nghiệm trong thư mục riêng. Để tránh nhầm artifact cũ, chỉ xem classfile sau **lượt biên dịch thành công**, hoặc dùng thư mục output riêng cho mỗi lượt.

### 18.4. Bước 3: xem classfile và chạy trên runtime phù hợp

```bash
javap -verbose ReleaseApiDemo
java ReleaseApiDemo
```

Nếu bản cuối được biên dịch bằng `--release 11`, `major version` của classfile thông thường sẽ là **55**. Chạy bản ấy cần một runtime đủ khả năng hỗ trợ classfile Java 11 và những API được gọi. Với `main` dùng input mặc định, output dự kiến là:

```text
true
```

Nếu runtime cũ hơn đích, chương trình có thể bị từ chối do classfile/API không tương thích. Không nhất thiết phải chạy để suy ra **đường null-safe** của toán tử `&&`; đó là bài toán static analysis trên source, nhưng để khẳng định code chạy đúng trên máy chủ, vẫn cần kiểm tra target runtime và dependency.

### 18.5. Bước 4: phân biệt ba kiểu kết luận

| Kết luận | Bằng chứng | Không được suy ra |
| --- | --- | --- |
| `--release 11` biên dịch thành công | Source và API nền tảng hợp lệ đối với release được compiler hỗ trợ. | Toàn ứng dụng không có lỗi runtime hoặc bảo mật. |
| `javap` báo major 55 | Classfile được sinh ở mức Java 11. | Mọi thư viện bên thứ ba đều chạy được trên Java 11. |
| Phân tích `&&` loại đường NPE tại `isBlank()` | Vế phải chỉ được đánh giá khi `input != null`. | Mọi NPE khác trong hệ thống đều bị loại trừ. |
| Analyzer trả “incomplete” | Một phần mã, lời gọi hoặc đường chưa được phân tích. | Không thể coi `0 findings` là bằng chứng an toàn. |

## 19. Bài tập vận dụng

Hãy tự trả lời trước khi mở đáp án. Từng câu yêu cầu phân biệt **lỗi source, API, bytecode, môi trường phân tích hay lỗi thực trong chương trình**.

### Bài 1 — JDK của analyzer có phải JDK của ứng dụng?

Một analyzer chỉ khởi động được trên JDK 21, trong khi ứng dụng biên dịch với `--release 11` và chạy trên Java 11. Có mâu thuẫn bắt buộc không? Điều kiện nào cần được xác nhận?

### Bài 2 — `--release` khác `-target` như thế nào?

Một dự án muốn chạy trên Java 8, nhưng CI dùng compiler JDK 17. Vì sao `-source 8 -target 8` có thể chưa đủ, và `--release 8` giúp kiểm soát thêm thuộc tính nào?

### Bài 3 — API thiếu trên runtime cũ

```java
static boolean present(String value) {
    return value != null && !value.isBlank();
}
```

Nếu mục tiêu là Java 8, vấn đề chính nằm ở **cú pháp**, **API**, **classfile**, hay **nullness**? Nêu lý do.

### Bài 4 — Cú pháp của source release

```java
static int length(String text) {
    var local = text.trim();
    return local.length();
}
```

Đoạn này hợp lệ với Java 8 source level không? `var` có làm `local` thành kiểu động không? Đường nào vẫn có thể gây NPE?

### Bài 5 — Nhận diện classfile major version

Một lớp được biên dịch target Java 17 và có major version 61. Nếu runtime chỉ hiểu classfile Java 11, bạn dự đoán nhóm lỗi nào? Việc sửa `-g` có giải quyết không?

### Bài 6 — Thiếu classpath trong analyzer

```java
interface Engine { String result(); }

static int calculate(Engine engine) {
    return engine.result().length();
}
```

Analyzer thiếu JAR chứa các implementation của `Engine`. Nó có thể chắc chắn `result()` luôn khác `null` không? Vì sao cảnh báo hoặc không cảnh báo đều cần đọc kèm giả định?

### Bài 7 — Mô hình module và reflection

Ứng dụng chạy thành công khi có cấu hình module mở package cho deep reflection. Analyzer dùng module graph không có cấu hình ấy. Có thể phát sinh chênh lệch gì? Vì sao `--add-opens` không đồng nghĩa `--add-exports` ở mọi ngữ cảnh?

### Bài 8 — Annotation processing bị tắt

Build bình thường sinh `GeneratedMapper.class` từ processor, nhưng job SAST riêng vô tình dùng `-proc:none`, chưa nạp generated sources và quét source trước build. Điều gì có thể sai trong call graph hoặc symbol resolution? Nên sửa quy trình ra sao?

### Bài 9 — `-parameters` và `-g:none`

Một báo cáo bytecode có tên `arg0` và không gắn được lỗi vào dòng nguồn. Hai tùy chọn compiler nào có thể liên quan? Chúng có làm một lỗi SQL injection biến mất ở runtime không?

### Bài 10 — Preview và khả năng parser

`javac` biên dịch được code preview với cờ thích hợp, nhưng analyzer thông báo “unsupported syntax” và bỏ qua một package. Có nên diễn giải “không có warning tại package đó” thành an toàn không?

### Bài 11 — Multi-release JAR

Cùng một JAR có class nền và class ở `META-INF/versions/11`. Analyzer chỉ đọc class nền, runtime deploy là Java 11. Phân tích có thể lệch về hành vi ra sao? Cần cung cấp thông tin nào cho analyzer?

### Bài 12 — Compiler warning khác SAST finding

CI chạy `javac -Xlint:all -Werror` thành công nhưng không có bước taint analysis. Có thể kết luận chương trình đã được kiểm tra SQL injection đầy đủ không? Vì sao?

### Bài 13 — So sánh hai cấu hình build tool

Toolchain build dùng JDK 17, target release 11; production chạy Java 11. IDE dùng JDK 21 để index source. Hãy xác định ít nhất **ba giá trị cấu hình** cần khớp/được ghi lại khi so sánh cảnh báo IDE và CI.

### Bài 14 — Thử nghiệm `String.isBlank()`

Trên compiler hỗ trợ, `javac --release 8 ReleaseApiDemo.java` không thành công nhưng `javac --release 11 ...` thành công. Điều đó chứng minh gì? Nó **không** chứng minh những gì về runtime hoặc các dependencies?

### Bài 15 — Bản thân thay đổi JDK có vá SQL injection không?

```java
statement.executeQuery(
    "SELECT id FROM users WHERE name = '" + userInput + "'");
```

Nếu nâng source/target từ Java 11 lên Java 17, đoạn code có được bảo vệ khỏi SQL injection không? Kỹ thuật nào phù hợp hơn cho giá trị truy vấn?

<details>
<summary>Đáp án và giải thích</summary>

1. **Không có mâu thuẫn bắt buộc.** JDK chạy analyzer là yêu cầu của công cụ; ứng dụng vẫn có thể đặt source/API/classfile target Java 11. Cần xác nhận analyzer **hỗ trợ phân tích** source/bytecode Java 11 và dùng đúng model/classpath.

2. `-source 8` giới hạn cú pháp, `-target 8` sinh classfile Java 8, nhưng chưa chắc giới hạn API nền tảng theo Java 8 khi compiler mới hơn. `--release 8` bổ sung giới hạn bộ API Java SE tương ứng, bên cạnh source và classfile target.

3. Trọng tâm là **API**: `String.isBlank()` chỉ có từ Java 11. Toán tử `&&` bảo vệ dereference khi `value == null`; cú pháp method call tự nó không phải vấn đề mới. `--release 8` phải loại lời gọi API ấy.

4. `var` cho biến local chỉ có từ Java 10, không hợp lệ với source Java 8. `local` vẫn có **kiểu tĩnh suy ra** là `String`. Nếu `text == null`, `text.trim()` có thể ném NPE trước khi gán `local`.

5. Runtime cũ có thể ném `UnsupportedClassVersionError` khi nạp classfile mới. `-g` chỉ ảnh hưởng metadata debug, không chuyển major version thành bản tương thích.

6. **Không.** Các implementation có thể trả `null`. Thiếu JAR làm target set không đầy đủ, nên một kết luận an toàn có thể dựa trên giả định quá hẹp; cảnh báo bảo thủ cũng cần kiểm tra tính khả thi theo runtime.

7. Reflection có thể thành công ở runtime nhưng bị analyzer coi là không hợp lệ/không phân giải do thiếu `opens`. `--add-opens` hỗ trợ deep reflection theo phạm vi, còn `--add-exports` cấp khả năng truy cập package theo module rules khác; không nên gán hai cờ tương đương.

8. Analyzer có thể thiếu symbol, thiếu class/method được sinh hoặc dựng call graph chưa đủ. Cần chạy đúng bước generation/processing, phân tích source sinh phù hợp hoặc quét artifact sau build, đồng thời nạp classpath đúng.

9. `-parameters` liên quan metadata tên tham số phản chiếu; `-g` và `-g:none` liên quan debug/source mapping. Cả hai không tự sửa lỗ hổng SQL injection; chúng thay đổi thông tin phân tích và chất lượng báo cáo.

10. **Không.** Package đã bị bỏ khỏi phạm vi quét. Cần nâng analyzer/parser tương thích với preview release hoặc ghi nhận `INCOMPLETE`; không có warning không phải chứng minh an toàn.

11. Runtime Java 11 có thể chọn class versioned, trong khi analyzer đọc class nền với hành vi/summary khác. Cần cho analyzer biết **runtime target, multi-release metadata và artifact thực**, xác minh phiên bản class hiệu lực.

12. **Không.** `-Xlint` và `-Werror` xử lý compiler warnings, không chứng minh một bước source–sink taint analysis đã chạy. Cần xác minh analyzer và các rule SQL injection được kích hoạt.

13. Ít nhất: **compiler JDK 17**, **release target 11**, **runtime target 11**. Nên ghi thêm JDK/parser của IDE/analyzer, classpath/module path, processors, rules/models và tool version. IDE dùng JDK 21 không tự đổi release target sản phẩm.

14. Nó chứng minh `isBlank()` không thuộc API Java SE 8 nhưng có ở Java SE 11 trong phạm vi compiler hỗ trợ; source với lời gọi ấy phù hợp hơn với release 11. **Không** chứng minh mọi JAR bên thứ ba chạy trên Java 11 hoặc ứng dụng không có lỗi runtime/bảo mật.

15. **Không.** Nâng JDK/source target không tách dữ liệu khỏi cấu trúc SQL. Với giá trị người dùng, dùng `PreparedStatement` với SQL template có placeholder và setter phù hợp; vẫn phải xét các thành phần SQL động như tên cột theo allowlist.

</details>

## 20. Tổng kết: môi trường phân tích là một phần của bằng chứng

**JDK dùng để biên dịch, JDK chạy analyzer, source level, classfile target, bộ API Java SE được phép dùng và runtime production là những yếu tố có liên hệ nhưng không đồng nhất.** `--release` là công cụ quan trọng khi muốn biên dịch cho Java SE đích; `-source` và `-target` riêng lẻ không thay thế đầy đủ nhiệm vụ giới hạn API nền tảng. Classfile major version giúp phát hiện mismatch của bytecode, nhưng không tự bảo đảm mọi dependency hay hành vi runtime tương thích.

**Classpath/module path, generated code, annotation processors, debug metadata, preview features và multi-release JAR** có thể làm thay đổi tập code và ngữ nghĩa mà analyzer nhìn thấy. Nếu analyzer thiếu artifact, hỗ trợ cú pháp hoặc model thư viện, cảnh báo có thể bị sai lệch; nguy hiểm nhất là coi **đường chưa phân tích** như **đường đã chứng minh an toàn**.

Khi đọc kết quả trong **IDE, build và CI**, hãy ghi rõ **đúng phiên bản, tùy chọn compiler, dependency, entry point, rule set và phạm vi chưa kiểm tra**. Sau đó mới đánh giá một finding là lỗi thật, false positive hay giới hạn phân tích. Một kết quả đáng tin không chỉ cần thuật toán tốt mà còn cần **mô hình đúng chính chương trình Java sẽ được triển khai**.
