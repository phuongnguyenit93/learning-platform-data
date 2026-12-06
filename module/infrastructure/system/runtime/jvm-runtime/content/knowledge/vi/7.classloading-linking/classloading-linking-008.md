# Phân biệt `ClassNotFoundException` với `NoClassDefFoundError`

`ClassNotFoundException` và `NoClassDefFoundError` đều có thể xuất hiện khi JVM không tìm được lớp cần dùng, nhưng chúng xuất hiện trong những ngữ cảnh khác nhau. `ClassNotFoundException` là checked exception thường được ném khi chương trình yêu cầu nạp một lớp bằng API như `Class.forName()` hoặc `ClassLoader.loadClass()` mà loader không tìm thấy lớp. `NoClassDefFoundError` là một `LinkageError`: JVM cần một định nghĩa lớp để liên kết hoặc thực thi mã nhưng không thể cung cấp định nghĩa đó.

Một điểm dễ gây nhầm lẫn là class có thể tồn tại nhưng khởi tạo thất bại. Lần đầu một luồng chủ động sử dụng class, JVM có thể ném `ExceptionInInitializerError` (nếu initializer thất bại bằng một exception không phải `Error`). Những lần sử dụng tiếp theo có thể ném `NoClassDefFoundError` với thông báo dạng `Could not initialize class ...`. Vì vậy, không phải mọi `NoClassDefFoundError` đều có nghĩa file `.class` bị thiếu.

Bài học này thuộc chương **Nạp và liên kết lớp** của module RUNTIME_JVM_RUNTIME. Bạn sẽ phân biệt hai lỗi theo thời điểm, cơ chế và nguyên nhân, sau đó áp dụng quy trình kiểm tra class loader, classpath/module path, dependency và trạng thái khởi tạo lớp.

Sau bài học, bạn có thể:

- Giải thích khác biệt về hệ phân cấp lỗi và ngữ cảnh phát sinh của hai ngoại lệ.
- Phân biệt yêu cầu nạp lớp tường minh với việc JVM cần lớp để liên kết bytecode.
- Nhận diện trường hợp `NoClassDefFoundError` do class initialization thất bại.
- Tìm nguyên nhân từ classpath, module path, dependency bắc cầu, class loader và đóng gói artifact.
- Dùng `Class.forName`, `ClassLoader.loadClass`, `jar`, `jdeps` và class-loading log để chẩn đoán.
- Phân biệt hai lỗi này với `ClassFormatError`, `VerifyError`, `UnsupportedClassVersionError` và lỗi truy cập module.

## 1. So sánh nhanh

| Tiêu chí | `ClassNotFoundException` | `NoClassDefFoundError` |
|---|---|---|
| Hệ phân cấp | Checked exception; là lớp con của `ReflectiveOperationException`. | Error; là lớp con của `LinkageError`. |
| Ngữ cảnh thường gặp | Chương trình yêu cầu nạp class bằng API và class loader không tìm thấy định nghĩa theo yêu cầu. | JVM cần một class đã được tham chiếu để liên kết/thực thi nhưng không thể tìm hoặc định nghĩa class; hoặc class trước đó đã khởi tạo thất bại. |
| Nơi thường thấy | `Class.forName(name)`, `ClassLoader.loadClass(name)`. | Khi chạy bytecode có tham chiếu đến class thiếu; khi phân giải dependency; khi sử dụng lại class có initialization đã thất bại. |
| Cách xử lý | Bắt và xử lý như một tình huống nạp class có thể dự kiến, nếu nghiệp vụ cho phép. | Tìm nguyên nhân linkage/runtime; thường là lỗi cấu hình, đóng gói, tương thích hoặc khởi tạo. |
| Ý nghĩa vận hành | API nạp class không đáp ứng yêu cầu. | Ứng dụng đang cần class để chạy nhưng JVM không thể tiếp tục theo liên kết đó. |

Hãy nhớ hai câu hỏi khác nhau:

- **Ứng dụng chủ động hỏi loader “hãy nạp class này” và loader không tìm thấy?** Thường nhận `ClassNotFoundException`.
- **Bytecode đang chạy cần một class để tiếp tục nhưng JVM không thể định nghĩa/liên kết class đó?** Thường nhận `NoClassDefFoundError`.

Đây là quy tắc định hướng, không phải cách suy nguyên nhân chỉ từ tên lỗi. Với `NoClassDefFoundError`, cần đọc đầy đủ message và `Caused by`, kiểm tra class nào bị thiếu hoặc class nào đã khởi tạo thất bại.

## 2. Class loading nằm ở đâu trong vòng đời lớp?

Để hiểu hai lỗi, cần đặt chúng vào quy trình nạp, liên kết và khởi tạo lớp của JVM.

```mermaid
flowchart TD
    A[Yêu cầu sử dụng hoặc nạp một class] --> B[Loading: tìm và tạo Class]
    B --> C[Linking]
    C --> D[Verification]
    D --> E[Preparation]
    E --> F[Resolution]
    F --> G[Initialization]
    G --> H[Thực thi mã]
    B -->|Không tìm thấy khi API yêu cầu| X[ClassNotFoundException]
    B -->|JVM không thể nạp class được tham chiếu| Y[NoClassDefFoundError]
    F -->|Liên kết symbolic reference thất bại| Y
    G -->|Lần đầu initializer thất bại| Z[ExceptionInInitializerError hoặc Error]
    Z -->|Dùng class ở lần sau| Y2[NoClassDefFoundError: Could not initialize class]
```

Các giai đoạn chính:

1. **Loading:** JVM tìm biểu diễn nhị phân của class và tạo đối tượng `Class` tương ứng trong runtime.
2. **Verification:** kiểm tra class file có cấu trúc và bytecode hợp lệ theo quy tắc JVM.
3. **Preparation:** tạo các field `static` và gán giá trị mặc định theo quy tắc; giá trị khởi tạo tĩnh từ mã nguồn thường được thực hiện ở initialization.
4. **Resolution:** chuyển các symbolic reference trong runtime constant pool thành tham chiếu có thể sử dụng, chẳng hạn tham chiếu đến class, field hoặc method. Thời điểm resolution có thể được thực hiện theo cách phù hợp với đặc tả, nên lỗi có thể xuất hiện khi tham chiếu được dùng chứ không nhất thiết ngay lúc khởi động.
5. **Initialization:** thực thi class initialization method (`<clinit>`) để chạy các phép gán `static` và static initializer theo thứ tự quy định.

`ClassNotFoundException` thường liên quan đến yêu cầu loading tường minh từ API. `NoClassDefFoundError` thường xuất hiện khi JVM cần class trong quá trình loading/resolution/linkage hoặc khi class đã ở trạng thái initialization thất bại.

## 3. `ClassNotFoundException`: yêu cầu nạp class không thành công

`ClassNotFoundException` là checked exception. Nó thường xuất hiện khi chương trình gọi một API nạp class theo tên, nhưng class loader được sử dụng không thể tìm thấy định nghĩa phù hợp.

### 3.1. `Class.forName()`

Ví dụ:

```java
try {
    Class<?> pluginClass = Class.forName("com.example.plugins.PdfExporter");
    System.out.println("Loaded: " + pluginClass.getName());
} catch (ClassNotFoundException ex) {
    System.err.println("Optional plugin is unavailable: " + ex.getMessage());
}
```

Nếu `com.example.plugins.PdfExporter` không nhìn thấy bởi loader mà `Class.forName(String)` sử dụng, API ném `ClassNotFoundException`. Vì đây là checked exception, compiler yêu cầu caller bắt hoặc khai báo `throws`.

Lưu ý: `Class.forName(String)` mặc định khởi tạo class sau khi nạp thành công. Nếu mục đích chỉ là kiểm tra hoặc lấy metadata mà chưa muốn chạy static initializer, dùng overload:

```java
Class<?> pluginClass = Class.forName(
    "com.example.plugins.PdfExporter",
    false,
    Thread.currentThread().getContextClassLoader()
);
```

Tham số `false` yêu cầu chưa khởi tạo class. Nếu class không tìm thấy, vẫn có thể nhận `ClassNotFoundException`; nếu class được tìm thấy nhưng initializer chưa chạy, lỗi trong static initializer chưa phát sinh ở bước này.

### 3.2. `ClassLoader.loadClass()`

Một class loader có thể được gọi trực tiếp:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();

try {
    Class<?> type = loader.loadClass("com.example.plugins.PdfExporter");
    System.out.println(type);
} catch (ClassNotFoundException ex) {
    // Loader không tìm được class theo tên được yêu cầu.
}
```

`ClassLoader.loadClass()` thông thường nạp class nhưng không khởi tạo class. Việc khởi tạo diễn ra sau đó khi có active use phù hợp, chẳng hạn tạo object hoặc gọi static method theo quy tắc của JVM.

`Class.forName(name, false, loader)` và `loader.loadClass(name)` đều cho phép chỉ định loader và tránh chủ động khởi tạo class ở bước nạp. Chúng không hoàn toàn giống nhau về đường gọi nội bộ, nhưng đều hữu ích khi cần tách việc tìm class khỏi việc chạy static initializer.

### 3.3. Class loader nào được dùng?

Một ứng dụng có thể có nhiều class loader. `Class.forName(String)` dùng loader gắn với class gọi API theo quy tắc của API; `Thread.currentThread().getContextClassLoader()` trả về context class loader của luồng hiện tại. Framework, application server, plugin system và thư viện service discovery thường dùng context class loader để tìm class hoặc resource do ứng dụng cung cấp.

Nếu class tồn tại trong một loader nhưng API đang sử dụng loader khác, `ClassNotFoundException` vẫn có thể xảy ra. Do đó, khi điều tra, cần ghi nhận:

- Tên nhị phân của class, ví dụ `com.example.plugins.PdfExporter`.
- Class loader được dùng để nạp class.
- Parent loader và quy tắc delegation của loader.
- Module hoặc layer chứa class nếu ứng dụng dùng Java Platform Module System.
- Class có thực sự nằm trong artifact/runtime image mà tiến trình đang chạy hay không.

## 4. `NoClassDefFoundError`: JVM cần class nhưng không thể liên kết

`NoClassDefFoundError` kế thừa `LinkageError`. Nó thường xảy ra khi bytecode đã được biên dịch với một class có sẵn, nhưng môi trường chạy không thể cung cấp định nghĩa cần thiết khi JVM cần đến class đó.

Ví dụ, ứng dụng được biên dịch với thư viện:

```java
package com.example;

public class ReportService {
    public void export() {
        PdfExporter exporter = new PdfExporter();
        exporter.write("report.pdf");
    }
}
```

Lúc compile, `PdfExporter` có trong dependency nên `javac` tạo được `ReportService.class`. Nhưng khi chạy, nếu JAR chứa `PdfExporter` bị thiếu khỏi classpath hoặc không nhìn thấy bởi loader phù hợp, JVM có thể ném `NoClassDefFoundError` khi đường thực thi cần class này.

### 4.1. Lỗi có thể xuất hiện muộn

JVM không nhất thiết nạp mọi class được tham chiếu ngay khi tiến trình khởi động. Một số class chỉ được nạp hoặc symbolic reference chỉ được resolve khi nhánh mã tương ứng chạy. Vì vậy:

- Ứng dụng có thể khởi động thành công.
- Các endpoint hoặc tác vụ không dùng class thiếu vẫn chạy bình thường.
- Lỗi chỉ xuất hiện khi người dùng gọi chức năng cần class đó.

Không nên kết luận “classpath đúng” chỉ vì tiến trình đã khởi động. Cần thực hiện smoke test cho các đường code dùng dependency tùy chọn hoặc ít được gọi.

### 4.2. Class phụ thuộc cũng có thể bị thiếu

Class chính có thể hiện diện nhưng một dependency mà nó cần lại không có. Ví dụ:

```text
Application
   └── ReportService
          └── PdfExporter
                 └── PdfFontRegistry
```

Nếu `PdfExporter.class` có trong JAR nhưng `PdfFontRegistry.class` bị thiếu, lỗi có thể nhắc đến `PdfFontRegistry` thay vì `PdfExporter`. Hãy kiểm tra class được nêu trong thông báo và các dòng `Caused by`; đừng chỉ kiểm tra class mà mã nguồn trực tiếp gọi.

Dependency bắc cầu có thể biến mất khi:

- Build tool loại dependency ở runtime scope hoặc đánh dấu optional.
- Fat JAR/shaded JAR không đóng gói một dependency cần thiết.
- Container image chỉ copy một phần thư viện.
- Script khởi chạy dùng classpath khác với classpath khi test.
- Hai phiên bản thư viện bị trộn hoặc thứ tự classpath khiến loader nhìn thấy artifact không tương thích.
- Một plugin hoặc module được triển khai ở một layer/loader khác với nơi đang cần class.

## 5. Trường hợp đặc biệt: class đã tìm thấy nhưng initialization thất bại

Đây là một nguyên nhân quan trọng khiến `NoClassDefFoundError` xuất hiện dù file class có tồn tại.

Ví dụ:

```java
public class Configuration {
    static final String ENDPOINT;

    static {
        String value = System.getenv("SERVICE_ENDPOINT");
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("SERVICE_ENDPOINT is required");
        }
        ENDPOINT = value;
    }
}
```

Khi class `Configuration` được khởi tạo lần đầu mà biến môi trường không hợp lệ, static initializer kết thúc bất thường.

Theo quy tắc initialization:

1. JVM bắt đầu khởi tạo `Configuration` khi có active use đầu tiên.
2. `<clinit>` chạy và ném `IllegalStateException`.
3. Nếu lỗi ban đầu không phải `Error`, JVM thường bọc nó trong `ExceptionInInitializerError` cho lần khởi tạo đầu tiên.
4. JVM đánh dấu class initialization thất bại.
5. Những lần active use tiếp theo của class đó có thể ném `NoClassDefFoundError` với thông báo `Could not initialize class ...`.

Nếu initializer ném một đối tượng thuộc nhánh `Error`, quy tắc xử lý lần đầu khác với exception thông thường; không phải mọi lỗi initializer đều được bọc trong `ExceptionInInitializerError`. Điểm quan trọng là sau khi initialization thất bại, class không được khởi tạo lại như chưa có gì xảy ra trong cùng defining class loader.

### Phân biệt hai dạng message

| Message thường gặp | Hướng điều tra |
|---|---|
| `NoClassDefFoundError: com/example/PdfExporter` | Kiểm tra class file, JAR, classpath/module path, loader và dependency bắc cầu. |
| `NoClassDefFoundError: Could not initialize class com.example.Configuration` | Tìm lần sử dụng đầu tiên, `ExceptionInInitializerError` hoặc `Error` gốc và lỗi trong static initializer. |

Nếu chỉ xem stack trace của lần sử dụng thứ hai, bạn có thể thấy `NoClassDefFoundError` nhưng bỏ lỡ nguyên nhân gốc ở lần khởi tạo đầu tiên. Hãy tìm log sớm hơn trong cùng tiến trình.

## 6. Class identity và nhiều class loader

Trong JVM, danh tính một class không chỉ được xác định bằng tên nhị phân. Có thể hiểu nó bằng cặp:

\[
\text{Class identity} = (\text{binary name}, \text{defining class loader})
\]

Hai class cùng tên được định nghĩa bởi hai class loader khác nhau có thể là hai kiểu runtime khác nhau. Điều này phổ biến trong plugin system, application server, hot deployment và môi trường có nhiều phiên bản thư viện.

Ví dụ, hai loader cùng định nghĩa `com.example.api.Message`. Một object từ loader A không nhất thiết có thể cast sang `com.example.api.Message` do loader B định nghĩa. Hệ quả có thể là `ClassCastException` dù hai tên class hiển thị giống nhau.

### 6.1. Parent delegation và ngoại lệ

Nhiều class loader chuẩn dùng mô hình parent delegation: hỏi parent trước rồi mới tự tìm class nếu parent không tìm thấy. Đây là mô hình phổ biến, không phải quy tắc bắt buộc cho mọi custom class loader. Một số plugin loader hoặc application server có thể dùng child-first hoặc quy tắc riêng.

Vì vậy, class có trong một JAR không đồng nghĩa loader đang dùng sẽ chọn class đó. Một phiên bản khác ở parent loader có thể được chọn trước; hoặc loader hiện tại có thể không được phép nhìn thấy JAR đó.

### 6.2. Context class loader

Một số framework chạy mã thư viện trong class loader riêng nhưng cần tìm class do ứng dụng cung cấp. Chúng có thể dùng thread context class loader (TCCL). Nếu TCCL bị đặt sai, bị null trong một đường code không xử lý trường hợp đó, hoặc không trỏ đến loader chứa plugin, việc tìm class qua API có thể thất bại.

Khi chẩn đoán `ClassNotFoundException` trong framework, hãy kiểm tra cả loader của class gọi và TCCL của thread thực hiện yêu cầu. Hai loader có thể khác nhau.

## 7. Module path và khả năng truy cập

Từ Java 9, ứng dụng có thể chạy trên module path với Java Platform Module System (JPMS). Classpath và module path có quy tắc phân giải, readability và exports khác nhau.

Không phải mọi lỗi do module đều là `ClassNotFoundException` hoặc `NoClassDefFoundError`:

- Module không được tìm thấy khi phân giải module có thể làm launcher báo lỗi phân giải module trước khi ứng dụng chạy.
- Một class không được loader nhìn thấy có thể dẫn đến `ClassNotFoundException` trong API nạp class.
- Class đã được tìm thấy nhưng quyền truy cập giữa module không hợp lệ có thể dẫn đến `IllegalAccessError`, `IllegalAccessException` hoặc `InaccessibleObjectException`, tùy cơ chế truy cập.

Hãy phân biệt **không tìm thấy định nghĩa class** với **tìm thấy class nhưng không được phép truy cập thành viên hoặc package**. `--add-reads`, `--add-exports` và `--add-opens` giải quyết những tình huống module cụ thể; chúng không phải cách chung để sửa một JAR bị thiếu.

## 8. Phân biệt với các lỗi nạp và liên kết khác

Khi class loader tìm thấy byte nhưng class file không thể sử dụng, JVM có thể ném một lỗi khác. Đọc đúng loại lỗi sẽ rút ngắn quá trình điều tra.

| Lỗi | Ý nghĩa thường gặp | Hướng kiểm tra |
|---|---|---|
| `ClassNotFoundException` | API nạp class không tìm thấy định nghĩa theo tên và loader được yêu cầu. | Tên class, loader, classpath/module path và artifact. |
| `NoClassDefFoundError` | JVM cần class nhưng không thể định nghĩa/liên kết, hoặc class đã initialization thất bại. | Dependency thiếu, linkage, loader và log initialization trước đó. |
| `ClassFormatError` | Dữ liệu class file không đúng định dạng mà JVM chấp nhận. | JAR hỏng, bytecode generator, quá trình đóng gói hoặc file bị ghi đè. |
| `UnsupportedClassVersionError` | Class file được biên dịch với class-file version mới hơn runtime hỗ trợ. | Phiên bản JDK dùng để compile và runtime thực tế. |
| `VerifyError` | Bytecode không vượt qua verifier. | Compiler, bytecode enhancer/instrumentation, agent và tính hợp lệ của class file. |
| `IllegalAccessError` | Liên kết đến class/member tồn tại nhưng truy cập không hợp lệ ở runtime. | Modifier, thay đổi API, module readability/exports và class loader. |
| `IncompatibleClassChangeError` | Cấu trúc kiểu hoặc thành viên thay đổi không tương thích với class file đã biên dịch. | Phiên bản dependency, thay đổi class/interface hoặc static/instance. |
| `ExceptionInInitializerError` | Static initialization thất bại ở lần khởi tạo đầu tiên trong trường hợp exception được bọc. | Static initializer, cấu hình, biến môi trường và dependency được gọi từ initializer. |

Ví dụ: một JAR tồn tại nhưng được compile bằng JDK mới hơn thường dẫn đến `UnsupportedClassVersionError`, không nên xử lý như thiếu class. Một class có bytecode sai có thể dẫn đến `VerifyError`, không phải cứ class loader không nạp được là `ClassNotFoundException`.

## 9. Quy trình chẩn đoán `ClassNotFoundException`

Khi gặp `ClassNotFoundException`, hãy bắt đầu từ API và loader đã ném lỗi.

1. **Ghi lại tên class đầy đủ.** Phân biệt tên nhị phân như `com.example.Plugin` với tên file hoặc đường dẫn package. Với `Class.forName`, thông thường dùng dấu chấm trong tên nhị phân.
2. **Xác định API gọi nạp.** Là `Class.forName`, `ClassLoader.loadClass`, framework reflection, service discovery hay plugin registry?
3. **Xác định class loader.** Ghi class loader của caller, loader truyền vào API và TCCL nếu framework dùng TCCL.
4. **Kiểm tra artifact.** Tìm class trong JAR bằng `jar tf library.jar` hoặc công cụ tương đương.
5. **Kiểm tra runtime classpath/module path.** Đối chiếu lệnh chạy thực tế, manifest `Class-Path`, container image và module layer.
6. **Kiểm tra dependency bắc cầu.** Class được yêu cầu có thể phụ thuộc một class khác không nhìn thấy.
7. **Kiểm tra tên và loader delegation.** Xem custom loader có đổi tên, lọc package hoặc ưu tiên parent/child theo cách khác không.

Ví dụ kiểm tra JAR:

```bash
jar tf plugins.jar
```

Tìm entry tương ứng với `com.example.plugins.PdfExporter`:

```text
com/example/plugins/PdfExporter.class
```

Nếu entry có trong JAR, tiếp tục xác định JAR có thực sự nằm trong classpath/module layer của tiến trình và loader đang yêu cầu có quyền nhìn thấy nó hay không.

## 10. Quy trình chẩn đoán `NoClassDefFoundError`

`NoClassDefFoundError` cần được điều tra ở cả class được nhắc đến và lịch sử của class đó trong tiến trình.

1. **Đọc toàn bộ message và cause.** Phân biệt tên class bị thiếu với thông báo `Could not initialize class`.
2. **Tìm lần lỗi đầu tiên.** Nếu là initialization failure, tìm `ExceptionInInitializerError` hoặc lỗi `Error` gốc xuất hiện trước đó.
3. **Xác định bytecode đang cần class.** Đọc stack trace để biết phương thức nào sử dụng class; nếu cần, dùng `javap -c -v` trên class caller để tìm symbolic reference.
4. **Kiểm tra class và dependency bắc cầu.** Xác nhận class được nhắc đến cùng các class mà nó phụ thuộc đều có trong runtime artifact.
5. **Kiểm tra class loader và class identity.** Xác định defining loader của caller và loader đang tìm dependency; kiểm tra phiên bản class được nạp.
6. **Kiểm tra thay đổi giữa compile và runtime.** Đối chiếu JAR, phiên bản dependency, shading/relocation và classpath order.
7. **Tái hiện bằng đúng runtime.** Chạy với cùng JDK, cùng classpath/module path và cấu hình khởi chạy như môi trường lỗi.

Nếu message là `Could not initialize class`, việc thêm JAR hoặc sửa classpath có thể không giải quyết được vấn đề. Cần sửa nguyên nhân trong `<clinit>` rồi khởi động lại tiến trình để class được nạp và khởi tạo trong trạng thái sạch.

## 11. Công cụ hữu ích khi điều tra

### 11.1. Xác nhận runtime và command line

```bash
java -version
```

Với HotSpot, có thể truy vấn tiến trình đang chạy:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
```

Điều này giúp tránh kiểm tra classpath của JDK hoặc service khác với tiến trình gây lỗi.

### 11.2. Bật class-loading log

Trên HotSpot JDK 9 trở lên, unified logging có thể ghi sự kiện nạp class:

```bash
java -Xlog:class+load=info -jar service.jar
```

Trên các JDK cũ hơn, tùy chọn thường dùng là:

```bash
java -verbose:class -jar service.jar
```

Log giúp xem class nào được nạp và nguồn của nó theo cách runtime cung cấp. Cú pháp và mức chi tiết phụ thuộc phiên bản; log class loading có thể rất lớn nên hãy bật có mục đích.

### 11.3. Kiểm tra nội dung JAR và dependency

```bash
jar tf application.jar
jdeps --missing-deps --class-path "lib/*" application.jar
```

`jar tf` liệt kê entry trong JAR. `jdeps --missing-deps` giúp phát hiện một số dependency không được giải quyết khi phân tích artifact và classpath được cung cấp. Công cụ tĩnh không thay thế kiểm tra class loader runtime, reflection, service loading hoặc các dependency được nạp theo tên động.

### 11.4. Kiểm tra class file

```bash
javap -classpath "lib/*" -verbose com.example.ReportService
```

`javap` giúp kiểm tra constant pool, descriptor và symbolic references trong class file. Khi nghi ngờ runtime đang dùng artifact cũ, hãy chạy trên đúng JAR hoặc trích class từ artifact production để so sánh.

## 12. Ví dụ tái hiện hai lỗi

### 12.1. Tái hiện `ClassNotFoundException`

Giả sử ứng dụng tìm plugin theo tên:

```java
public class PluginLoaderDemo {
    public static void main(String[] args) {
        String name = "demo.plugins.PdfPlugin";

        try {
            Class<?> plugin = Class.forName(name, false,
                    Thread.currentThread().getContextClassLoader());
            System.out.println("Found: " + plugin.getName());
        } catch (ClassNotFoundException ex) {
            System.out.println("Plugin is not installed: " + name);
        }
    }
}
```

Biên dịch `PluginLoaderDemo` mà không cần có `PdfPlugin`, sau đó chạy trong môi trường không có plugin. Vì tên class chỉ được yêu cầu qua API, loader không tìm thấy class và `ClassNotFoundException` được ném để chương trình xử lý như plugin tùy chọn chưa cài.

Đây có thể là hành vi bình thường nếu plugin thực sự là tùy chọn. Nếu plugin là dependency bắt buộc, việc chỉ log rồi tiếp tục có thể che giấu lỗi triển khai; cần fail fast với thông báo cấu hình rõ ràng.

### 12.2. Tái hiện `NoClassDefFoundError`

Tạo hai class:

```java
package demo;

public class MissingService {
    public void run() {
        System.out.println("service is running");
    }
}
```

```java
package demo;

public class DirectReferenceDemo {
    public static void main(String[] args) {
        new MissingService().run();
    }
}
```

Biên dịch cả hai class thành công. Khi tạo runtime classpath thử nghiệm, chỉ đưa `DirectReferenceDemo.class` vào đó và bỏ `MissingService.class`. Khi đường code thực thi cần `MissingService`, JVM không thể cung cấp class đã được tham chiếu trong bytecode và có thể ném `NoClassDefFoundError`.

Trong môi trường thật, tình huống tương đương có thể do JAR bị thiếu khỏi image, dependency scope sai hoặc class loader không nhìn thấy artifact. Không cần có lời gọi `Class.forName()` tường minh để gặp lỗi này.

### 12.3. Tái hiện lỗi initialization dẫn đến `NoClassDefFoundError`

```java
public class BrokenConfiguration {
    static {
        if (System.getProperty("app.mode") == null) {
            throw new IllegalStateException("app.mode is required");
        }
    }

    static void start() {
        System.out.println("started");
    }
}
```

Nếu chương trình chủ động dùng `BrokenConfiguration.start()` khi chưa đặt `-Dapp.mode`, lần khởi tạo đầu tiên thất bại. Lần đầu thường thấy `ExceptionInInitializerError` với nguyên nhân gốc là `IllegalStateException`. Nếu chương trình tiếp tục và thử dùng class đó lần nữa, JVM có thể ném `NoClassDefFoundError: Could not initialize class BrokenConfiguration`.

Để quan sát đúng chuỗi sự kiện, hãy ghi cả log lần sử dụng đầu tiên; chỉ xem lỗi lần thứ hai sẽ bỏ qua nguyên nhân gốc.

## 13. Cách phòng tránh trong build và triển khai

Nhiều lỗi class loading chỉ xuất hiện khi artifact được đóng gói hoặc triển khai. Hãy đưa kiểm tra dependency vào pipeline.

- Khai báo đúng scope của dependency cần lúc runtime; không để thư viện bắt buộc chỉ nằm trong compile/test scope.
- Kiểm tra nội dung JAR hoặc fat JAR sau khi build, đặc biệt với shading, relocation và resource/service descriptors.
- Dùng cùng chiến lược classpath/module path giữa test và production.
- Chạy smoke test cho các nhánh dùng plugin, reflection, JDBC driver, logging provider và thư viện được nạp theo tên.
- Ghi lại JDK vendor/version và artifact version trong log khởi động.
- Tránh static initializer thực hiện I/O hoặc phụ thuộc cấu hình môi trường phức tạp nếu có thể; dùng khởi tạo tường minh để lỗi có thể được báo và thử lại theo chính sách ứng dụng.
- Khi dùng custom class loader, xác định rõ parent delegation, child-first package nào và quyền sở hữu class loader.

Đối với plugin tùy chọn, bắt `ClassNotFoundException` tại ranh giới nạp plugin và đưa ra thông báo dễ hiểu. Đối với dependency bắt buộc, không nên nuốt lỗi rồi để ứng dụng tiếp tục ở trạng thái thiếu chức năng.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Hai lỗi chỉ khác tên, đều có nghĩa file class bị thiếu. | `ClassNotFoundException` thường đến từ API nạp class tường minh; `NoClassDefFoundError` là lỗi linkage khi JVM cần class. |
| `NoClassDefFoundError` luôn có nghĩa JAR không có class đó. | Nó cũng có thể báo class đã khởi tạo thất bại trước đó. |
| `Class.forName()` chỉ nạp class, không chạy static initializer. | `Class.forName(String)` mặc định khởi tạo class; overload có `initialize=false` mới tách việc nạp khỏi khởi tạo. |
| `ClassLoader.loadClass()` luôn khởi tạo class. | Thông thường nó nạp class mà không khởi tạo; initialization xảy ra khi có active use phù hợp. |
| Nếu ứng dụng khởi động được thì mọi dependency đều có mặt. | Class loading/resolution có thể diễn ra muộn khi một nhánh code được thực thi. |
| Class có trong một JAR thì mọi loader đều nhìn thấy. | Visibility phụ thuộc loader, delegation, classpath/module path và layer. |
| Hai class cùng tên luôn là cùng một kiểu runtime. | Class identity còn phụ thuộc defining class loader. |
| Lỗi module access luôn là `ClassNotFoundException`. | Có thể là lỗi phân giải module hoặc lỗi truy cập như `IllegalAccessError`/`InaccessibleObjectException`. |
| Chỉ cần bắt `NoClassDefFoundError` để ứng dụng tiếp tục. | Đây là `LinkageError`; cần tìm và sửa nguyên nhân runtime, không nên mặc định phục hồi bằng cách bắt lỗi. |

## 15. Quy trình quyết định nhanh

Khi thấy lỗi liên quan đến class, hãy dùng trình tự sau:

1. **Nếu là `ClassNotFoundException`:** tìm API nạp class và loader đã được truyền; kiểm tra binary name, TCCL, classpath/module path và JAR chứa class.
2. **Nếu là `NoClassDefFoundError` có tên class:** xác định class nào JVM không thể định nghĩa, kiểm tra dependency bắc cầu và class loader của caller.
3. **Nếu là `NoClassDefFoundError: Could not initialize class`:** tìm lần initialization đầu tiên, đọc `ExceptionInInitializerError` hoặc `Error` gốc và sửa static initializer/configuration.
4. **Nếu là `ClassFormatError`, `VerifyError` hoặc `UnsupportedClassVersionError`:** kiểm tra class file, bytecode instrumentation và phiên bản compiler/runtime thay vì chỉ sửa classpath.
5. **Nếu là lỗi access/module:** kiểm tra module readability, exports/opens và quyền truy cập của thành viên.
6. **Tái hiện bằng đúng runtime artifact:** dùng cùng JDK, classpath/module path, class loader và cấu hình triển khai.

## 16. Tự kiểm tra

**Tình huống 1:** Một plugin tùy chọn được nạp bằng `Class.forName("plugins.PdfPlugin")`, nhưng JAR plugin chưa được cài. Lỗi nào thường được nhận?

**Gợi ý:** `ClassNotFoundException`, vì chương trình yêu cầu loader nạp class theo tên và có thể xử lý đây là plugin không có mặt.

**Tình huống 2:** Ứng dụng được compile với `PaymentClient`, nhưng JAR chứa class này không có trong runtime image. Khi đường code tạo `PaymentClient` chạy, lỗi nào thường gặp?

**Gợi ý:** `NoClassDefFoundError`, vì bytecode đang cần một class nhưng JVM không thể cung cấp định nghĩa.

**Tình huống 3:** `Configuration` có static initializer ném `IllegalStateException`. Lần dùng đầu và lần dùng sau có thể xuất hiện lỗi gì?

**Gợi ý:** Lần đầu thường là `ExceptionInInitializerError` (nếu nguyên nhân là exception không phải Error); lần dùng sau có thể là `NoClassDefFoundError: Could not initialize class ...`.

**Tình huống 4:** `Class.forName(name, false, loader)` thành công. Có thể kết luận static initializer đã chạy không?

**Gợi ý:** Không. Tham số `false` yêu cầu không khởi tạo class ở bước này.

**Tình huống 5:** Một JAR chứa class nhưng `ClassLoader.loadClass()` vẫn ném `ClassNotFoundException`. Cần kiểm tra gì?

**Gợi ý:** Loader thực tế, parent delegation/custom policy, classpath/module layer và binary name; sự hiện diện trong một JAR chưa chứng minh loader đang dùng nhìn thấy JAR đó.

**Tình huống 6:** JVM báo `NoClassDefFoundError: Could not initialize class`. Có nên chỉ thêm JAR vào classpath?

**Gợi ý:** Không nên kết luận thiếu JAR. Hãy tìm lần khởi tạo đầu tiên và nguyên nhân trong static initializer.

## Kết luận

`ClassNotFoundException` thường biểu thị một yêu cầu nạp class tường minh không thành công qua API/class loader. `NoClassDefFoundError` biểu thị JVM cần class để liên kết hoặc thực thi nhưng không thể cung cấp định nghĩa, hoặc class đã rơi vào trạng thái initialization thất bại. Muốn chẩn đoán đúng, hãy xác định API và loader, kiểm tra artifact cùng dependency bắc cầu, phân biệt loading với initialization, và đọc cả lỗi xuất hiện trước đó. Cách tiếp cận này giúp phân biệt lỗi plugin tùy chọn với lỗi triển khai bắt buộc, đồng thời tránh sửa classpath khi nguyên nhân thật nằm trong static initializer hoặc module access.
