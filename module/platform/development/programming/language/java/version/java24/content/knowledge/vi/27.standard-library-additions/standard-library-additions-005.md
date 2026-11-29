# Đối chiếu API bổ sung, API deprecated và API bị xóa bằng Javadoc 24

## 1. Vì sao phải kiểm tra ba trạng thái API riêng biệt?

Mỗi bản Java có thể **bổ sung API**, **đánh dấu API không còn nên dùng** (*deprecated*) và **loại bỏ API** (*removed*). Ba trạng thái này dẫn đến những hành động khác nhau: dùng API mới khi runtime đủ mới, lên kế hoạch chuyển khỏi API deprecated, hoặc sửa code ngay khi API bị xóa và không còn biên dịch/liên kết được.

Trong module `JAVA_VERSION_JAVA24`, người học cần đánh giá các khả năng có ích trên JDK mới (Stream Gatherers, Class-File API, virtual threads, AOT, mật mã hậu lượng tử), đồng thời phân biệt tính năng **chính thức, preview, incubator và phụ thuộc bản JDK**. Bài thuộc chương **Bổ sung thư viện chuẩn**, có đề bài trực tiếp: **“Đối chiếu API bổ sung, API deprecated và API bị xóa bằng Javadoc 24”**.

**Điểm quan trọng nhất:** **New API**, **Deprecated API** và **Removed API** không phải ba tab thay thế nhau của một bảng tổng quát. Chúng có ý nghĩa và phạm vi khác nhau:

- **New API**: một phần tử xuất hiện trong API specification từ một phiên bản nhất định, có thể **final hoặc preview**.
- **Deprecated API**: phần tử **vẫn có trong bản tài liệu đó** nhưng nhà phát triển được khuyến nghị tránh sử dụng; có thể `forRemoval=true`.
- **Removed API**: phần tử **không còn nằm trong API của phiên bản đang xét**. Vì vậy nó thường **không xuất hiện trong Javadoc hiện tại dưới dạng một mục để tra trực tiếp**; cần dùng *Migration Guide*, release notes và đối chiếu với tài liệu phiên bản cũ.

Cần kiểm tra thêm **“API còn tồn tại nhưng hành vi đã thay đổi”**, bởi đó là nhóm thứ tư đặc biệt dễ gây lỗi khi nâng cấp. Ví dụ Java 24 **vô hiệu hóa vĩnh viễn Security Manager (JEP 486)** nhưng các phương thức `System.setSecurityManager` và `getSecurityManager` vẫn được tài liệu hóa ở Java 24; chúng **không đồng nghĩa API đã bị xóa**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Điều hướng **Javadoc 24** để lọc các phần tử được thêm vào hoặc deprecate **đúng trong JDK 24**.
2. Tìm **preview API**, đọc `Since`, `@Deprecated(since, forRemoval)`, module/package và chữ ký phương thức.
3. Xác định **API thực sự bị xóa trong Java SE 24** bằng *Migration Guide Removed APIs*.
4. Phân biệt **Java SE API**, **JDK-specific API**, thay đổi provider/VM và **công cụ CLI**.
5. Biên dịch một ví dụ dùng các API final mới của Java 24; nhận ra lỗi khi ép xuống `--release 23`.
6. Dùng `jdeprscan`, `jdeps`, compiler và integration tests để kiểm tra ứng dụng/third-party dependencies.
7. Đọc lại **Javadoc 25–27** để biết cách ứng dụng kiến thức Java 24 mà không phụ thuộc preview hoặc cơ chế đã lỗi thời.

## 2. Bộ nguồn chuẩn và cách mở đúng trang

Javadoc 24 chính thức tại:

**https://docs.oracle.com/en/java/javase/24/docs/api/**

Đây là **Java SE 24 & JDK 24 API Specification**, gồm hai phạm vi: API nền tảng Java SE (chẳng hạn các module bắt đầu bằng `java.`) và API **riêng của JDK** (các module bắt đầu bằng `jdk.`). Không phải mọi API có thể tìm thấy trong cùng một bản JDK đều là một API thuộc chuẩn Java SE.

| Nhu cầu | Trang phải mở | Cách sử dụng |
| --- | --- | --- |
| Xem API mới | [New API](https://docs.oracle.com/en/java/javase/24/docs/api/new-list.html) | Chọn/lọc **24** ở ô “Show API added in”; đọc cột **Added in**. |
| Xem API deprecated | [Deprecated API](https://docs.oracle.com/en/java/javase/24/docs/api/deprecated-list.html) | Chọn/lọc **24** ở “Show API deprecated in”; kiểm tra **forRemoval** trong chi tiết phần tử. |
| Xem API preview | [Preview API](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html) | Gắn preview với **JEP** tương ứng; không nhầm với final. |
| Hiểu cách Javadoc phân loại | [API Help](https://docs.oracle.com/en/java/javase/24/docs/api/help-doc.html) | Giải thích new/deprecated/preview/restricted và điều hướng. |
| Xem **API bị xóa** | [JDK 24 Migration Guide — Removed APIs](https://docs.oracle.com/en/java/javase/24/migrate/removed-apis.html) | Mục **“APIs Removed in Java SE 24”** liệt kê những thành phần không còn. |
| Xem công cụ, tùy chọn, tính năng bị bỏ | [Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-and-components.html) | Tách khỏi removed **Java SE API**. |
| Kiểm tra thay đổi lớn và bug fixes | [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) | Kết hợp với Javadoc, tránh suy từ JEP title. |

**Không có nghĩa cứ gõ một URL `removed-list.html` trong Javadoc 24 sẽ có một danh sách hoàn chỉnh.** Nguồn chắc chắn được Oracle cung cấp cho nhóm “removed” của Java SE 24 là **Migration Guide**. Trong Javadoc, một phần tử đã bị xóa không còn trang chi tiết như trước, nên **sự vắng mặt phải được xác minh bằng tài liệu phiên bản cũ/Guide**.

### 2.1. Trình tự rà soát một API

```mermaid
flowchart TD
    A["Tên API / phương thức / module"] --> B["Javadoc 24: tìm phần tử"]
    B --> C{"Có trong Javadoc 24?"}
    C -->|"Có"| D["Đọc Since, module, chữ ký"]
    D --> E{"Preview / Deprecated?"}
    E -->|"Preview"| F["Preview API + JEP + --enable-preview"]
    E -->|"Deprecated"| G["Deprecated list + forRemoval"]
    E -->|"Không"| H["Final/public API, kiểm tra phạm vi Java SE/JDK"]
    C -->|"Không"| I["So với Javadoc 23 + Removed APIs"]
    I --> J{"Có chứng cứ đã xóa?"}
    J -->|"Có"| K["Sửa code / thay API"]
    J -->|"Không"| L["Có thể sai tên/module, JDK-specific, vendor-only"]
    F --> M["Đối chiếu Javadoc 25–27"]
    G --> M
    H --> M
    K --> M
```

**Mẹo kiểm tra:** Đừng chỉ thấy một dòng `Since: 24` rồi tự động kết luận “API final”. **KDF** có `Since: 24` trong Javadoc 24 nhưng được đánh dấu **PREVIEW**; điều kiện biên dịch/chạy khác hẳn `Stream.gather` và `ClassFile` đã final.

## 3. Đọc đúng “New API” của Java 24

Trang [New API List](https://docs.oracle.com/en/java/javase/24/docs/api/new-list.html) mặc định có thể hiển thị **nhiều phiên bản từ JDK 11 đến 24**. Hãy lọc **Added in: 24** trước khi kết luận một API mới của **riêng Java 24**.

Bảng ví dụ quan trọng:

| API / nơi xuất hiện | Mốc JDK 24 | Vai trò | Đến JDK 27 |
| --- | --- | --- | --- |
| `java.lang.classfile` và các package `attribute`, `constantpool`, `instruction` | [JEP 484 — Class-File API](https://openjdk.org/jeps/484), **final** | Đọc, tạo, biến đổi `.class` qua API Java chuẩn. | Vẫn là API chuẩn; JDK mới có thể bổ sung phương thức riêng. |
| `java.lang.classfile.ClassFile`, `ClassModel` | **Since 24**, final | `ClassFile.of().parse(...)` và mô hình class file. | Dùng được nếu runtime Java 24+ có API này. |
| `java.util.stream.Gatherer`, `Gatherers` | [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485), **final** | Mở rộng intermediate operations của Stream, xử lý theo cửa sổ/scan/fold. | Vẫn chuẩn và hữu ích. |
| `Stream.gather(Gatherer)` | **Since 24**, final | Chèn một gatherer vào stream pipeline. | Không cần preview từ JDK 24 trở đi. |
| `javax.crypto.KDF`, `KDFParameters`, `KDFSpi`, `HKDFParameterSpec` | [JEP 478 — KDF API (Preview)](https://openjdk.org/jeps/478) | Dẫn xuất keying material, đặc biệt HKDF. | **Final từ JDK 25**, [JEP 510](https://openjdk.org/jeps/510). |
| `NamedParameterSpec.ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024` | [JEP 496](https://openjdk.org/jeps/496), final | Chọn tham số cho ML-KEM. | Vẫn hỗ trợ với provider phù hợp. |
| `jdk.management.VirtualThreadSchedulerMXBean` | API **riêng JDK**, Since 24 | Quan sát scheduler virtual threads qua management/JMX. | Dùng với JDK hỗ trợ, không phải API bắt buộc của mọi Java SE implementation. |

**Không nhầm “algorithm mới” với “class mới”.** JEP 496 bổ sung implementation **ML-KEM** qua JCA; `javax.crypto.KEM` **đã tồn tại từ JDK 21**, nên nếu tìm `KEM` trong New API list sẽ thấy mốc **21**, còn các tham số `ML_KEM_*` là **24**. Dòng lịch sử của **API engine** khác với dòng lịch sử **algorithm/provider implementation**.

### 3.1. So sánh Java SE và JDK-specific

- `java.util.stream.Gatherers` nằm trong `java.base`: **Java SE API**.
- `java.lang.classfile.ClassFile` nằm trong `java.base`: **Java SE API**.
- `javax.crypto.KDF` nằm trong `java.base`: Java SE API **preview trong 24, final từ 25**.
- `jdk.management.VirtualThreadSchedulerMXBean` nằm trong `jdk.management`: **JDK-specific API**, có thể không tồn tại trong mọi Java SE runtime tùy biến; ứng dụng phải kiểm tra module có trong runtime image.
- Các cờ `-XX:...` hoặc thuật toán của security provider **không tự trở thành Java SE API** chỉ vì có trong Oracle JDK.

**Kiểm tra module** tại đầu Javadoc chi tiết: module name, package, interface/class/method, `Since`, ghi chú `@Deprecated` và `Preview`. Khi dùng `jlink`, các module JDK-specific phải được đưa vào runtime image nếu cần.

## 4. Ví dụ API final được bổ sung ở JDK 24: Gatherers và Class-File API

Tạo file **`Javadoc24NewApiDemo.java`** trong thư mục thực hành (đây là ví dụ để người học tự chạy; worker không tạo thêm file Java ngoài Markdown/YAML được giao):

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public final class Javadoc24NewApiDemo {
    public static void main(String[] args) throws Exception {
        // Gatherers.windowFixed có từ JDK 24.
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowFixed(2))
                .toList();

        System.out.println("Windows: " + windows);

        // ClassFile.parse(Path) có từ JDK 24.
        Path self = Path.of("Javadoc24NewApiDemo.class");
        ClassModel model = ClassFile.of().parse(self);
        System.out.println("Class: "
                + model.thisClass().asInternalName());
    }
}
```

Biên dịch bằng **JDK 24 trở lên**:

```bash
java -version
javac -version
javac --release 24 Javadoc24NewApiDemo.java
java Javadoc24NewApiDemo
```

Nếu chạy trong cùng thư mục chứa file `.class` vừa tạo, output mong đợi:

```text
Windows: [[1, 2], [3, 4], [5]]
Class: Javadoc24NewApiDemo
```

Lý giải:

1. `Stream.gather` và `Gatherers.windowFixed` nằm trong **API final của JDK 24**, không cần `--enable-preview`.
2. `windowFixed(2)` tạo các nhóm theo thứ tự encounter; nhóm cuối **có thể ngắn hơn kích thước cửa sổ**.
3. `ClassFile.of().parse(Path)` đọc file class theo mô hình chuẩn, không dùng `sun.misc.Unsafe` hay thư viện đọc bytecode nội bộ.
4. `ClassModel.thisClass().asInternalName()` đọc tên class kiểu JVM (dùng dấu `/` giữa các package); ví dụ ở default package nên chỉ in tên class.
5. Nếu chạy từ working directory khác khiến không tìm thấy `Javadoc24NewApiDemo.class`, bạn sẽ gặp lỗi file; đây không phải lỗi Class-File API. Dùng đúng đường dẫn class file khi thực hành.

**Thử chứng minh mốc Since:**

```bash
# Chạy trên JDK 24+ nhưng target API của JDK 23.
javac --release 23 Javadoc24NewApiDemo.java
```

**Kỳ vọng biên dịch thất bại** vì `java.lang.classfile`, `Gatherers` và `Stream.gather` **chưa có trong Java 23 API**. `--release` kiểm soát **mức API/bytecode được phép sử dụng**, không phải chỉ thay số version ghi trong class file.

### 4.1. Không đồng nhất `--release 24` với tính năng preview

Trong ví dụ chỉ dùng các API final, `javac --release 24` là phù hợp. Nếu dùng **preview APIs** của JDK 24, cần **`--enable-preview --release 24` khi biên dịch** và `--enable-preview` khi chạy bằng đúng JDK 24. Một chương trình có preview class file từ JDK 24 không được giả định chạy nguyên vẹn trên JDK 25/27.

## 5. Preview API: vẫn xuất hiện trong “New API” nhưng chưa final

Bấm [Preview API List](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html) sẽ thấy các nhóm gắn với JEP:

- **JEP 478 — Key Derivation Function API (Preview)**: `javax.crypto.KDF`, `KDFParameters`, `KDFSpi`, `HKDFParameterSpec`.
- **JEP 487 — Scoped Values (Fourth Preview)**: `ScopedValue` và các phương thức tương ứng.
- **JEP 499 — Structured Concurrency (Fourth Preview)**: `StructuredTaskScope` và các loại liên quan.
- **JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)**: `java.io.IO` (preview, được dùng trong ngữ cảnh chương trình nguồn đơn giản).
- **JEP 494 — Module Import Declarations (Second Preview)**: chủ yếu là **cú pháp ngôn ngữ**; không suy ra mọi JEP preview đều thêm một class public mới.

**Tại thời điểm 29/11/2026:**

| API/chủ đề | Trong Java 24 | Trạng thái có giá trị trên JDK mới |
| --- | --- | --- |
| `javax.crypto.KDF` | **Preview (JEP 478)** | **Final ở JDK 25 (JEP 510)**, dùng API chuẩn trên JDK 25–27. |
| `ScopedValue` | **Fourth Preview (JEP 487)** | **Final từ JDK 25 (JEP 506)**. Kiểm tra kiểu/chữ ký hiện hành trước khi port code preview. |
| `StructuredTaskScope` | **Fourth Preview (JEP 499)** | Tiếp tục qua các preview và **API thay đổi giữa các JDK**; JDK 27 vẫn preview, cần tài liệu của chính bản đích. |
| `java.io.IO`/simple source files | Gắn với preview ở JDK 24 | Cơ chế simple source files được chuẩn hóa trong **JDK 25 (JEP 512)**; đối chiếu API và launcher hiện hành, không copy thẳng hướng dẫn preview JDK 24. |
| `java.lang.classfile`, `Gatherers` | **Final** | Vẫn final; không cần preview chỉ vì chúng có `Since 24`. |

Ví dụ cú pháp kiểm tra compile với **KDF preview trên JDK 24**:

```bash
# Chỉ dùng với JDK 24 khi source thực sự gọi preview API.
javac --enable-preview --release 24 HkdfPreviewDemo.java
java --enable-preview HkdfPreviewDemo
```

Trên **JDK 25–27**, sử dụng **KDF final**:

```bash
javac --release 25 HkdfPreviewDemo.java
java HkdfPreviewDemo
```

Tên file `HkdfPreviewDemo.java` ở đây chỉ là **ví dụ cho quy trình port**; bạn cần tự viết/điều chỉnh source theo JDK 25 final API. `--enable-preview` không phải tùy chọn “bật mọi API mới” và không cứu được chữ ký preview đã đổi trên bản JDK mới.

**Phân biệt thứ tự thông tin:** `Since: 24` trả lời **API bắt đầu xuất hiện khi nào**; dấu **PREVIEW** trả lời **độ ổn định trong chính JDK 24**; tài liệu JDK 27 trả lời **có nên dùng cách đó hiện nay hay không**.

## 6. Cách dùng Deprecated API List của Javadoc 24

Trang [Deprecated API List](https://docs.oracle.com/en/java/javase/24/docs/api/deprecated-list.html) liệt kê những API **vẫn có mặt nhưng không nên dùng**. Trang có các mục **Terminally Deprecated Elements**, modules, interfaces, classes, fields, methods và constructors.

Lọc `Deprecated in: 24` để xem những phần tử **bắt đầu bị đánh dấu trong Java 24**, thay vì trộn với các API đã deprecate từ JDK 9/17/23.

### 6.1. Ví dụ deprecated *mới trong 24*

| Phần tử được Javadoc 24 liệt kê | Tình trạng trong 24 | Hướng xử lý |
| --- | --- | --- |
| `java.awt.AWTPermission` | `@Deprecated(since="24", forRemoval=true)` | Chức năng cấp quyền kiểu Security Manager đã không còn được hỗ trợ; không tạo chính sách AWT dựa trên nó. |
| `java.util.zip.ZipError` | `@Deprecated(since="24", forRemoval=true)` | API đã obsolete; khi xử lý lỗi ZIP thích hợp dùng `java.util.zip.ZipException`. |
| `java.awt.Window.getWarningString()` | `Deprecated in 24`, terminally deprecated | Đã mất ý nghĩa Security Manager; không dựa vào warning text do Security Manager cung cấp. |
| Module `jdk.jsobject` | Deprecated for removal từ **24** | Thành phần JavaScript bridge chuyển theo hệ sinh thái JavaFX; kiểm tra phiên bản JavaFX/chính sách hỗ trợ cụ thể. |
| `netscape.javascript.JSObject` và `JSException` | Deprecated in 24 | Rà soát phụ thuộc vào `jdk.jsobject`, không coi module này còn là hướng phát triển lâu dài của JDK. |
| Module `jdk.jstatd` | Deprecated in 24 | Rà soát công cụ monitoring; ưu tiên phương án quan sát được hỗ trợ theo JDK/vendor hiện hành. |

**Không khẳng định các phần tử trên đã bị xóa trong Java 24**: nếu chúng có mặt trong **Deprecated API List** của Java 24, bản tài liệu đó vẫn mô tả chúng. Nhiều phần tử tiếp tục có trong Javadoc 27, nên `forRemoval=true` **không hứa một ngày bị xóa cụ thể**.

### 6.2. Ví dụ deprecated từ bản **cũ hơn** vẫn nằm trong Javadoc 24

| API | Deprecated since | Tình trạng cần nhớ |
| --- | --- | --- |
| `java.lang.SecurityManager` | **17**, for removal | **JEP 486 đã vô hiệu hóa vĩnh viễn trong JDK 24** nhưng type vẫn còn trong Javadoc 24. |
| `System.setSecurityManager(SecurityManager)` | **17**, for removal | Trong JDK 24, **luôn ném `UnsupportedOperationException`**. |
| `System.getSecurityManager()` | **17**, for removal | Trong JDK 24, **luôn trả `null`**. |
| `Thread.getId()` | **19** | Nên dùng `Thread.threadId()`; thay đổi này không phát sinh mới tại JDK 24. |
| `Object.finalize()` | **9**, for removal | Không dùng finalization cho quản lý tài nguyên; ưu tiên `AutoCloseable`/try-with-resources, `Cleaner` khi phù hợp. |

**Vì sao bảng này quan trọng?** Một trang `deprecated-list.html` của **JDK 24** **không có nghĩa mọi phần tử trong đó “mới deprecated ở 24”**. Phải đọc **cột Deprecated in** và chi tiết `@Deprecated(since, forRemoval)`.

### 6.3. Ý nghĩa `forRemoval`

| Trạng thái annotation | Ý nghĩa |
| --- | --- |
| `@Deprecated(since="24", forRemoval=false)` | API không còn khuyến nghị; chưa được đánh dấu chủ đích loại bỏ bởi annotation đó. |
| `@Deprecated(since="24", forRemoval=true)` | API **đang nằm trong kế hoạch có thể bị xóa** ở bản tương lai; cần ưu tiên di trú. |
| Không có `@Deprecated` | Không tự bảo đảm ổn định mãi hoặc bảo đảm runtime behavior không đổi. |
| API bị xóa | Không còn symbol để compiler/JVM sử dụng theo hợp đồng release; không còn annotation để tra bằng reflection ở runtime mới. |

**Không có công thức “forRemoval=true → chắc chắn bị xóa ở JDK tiếp theo”.** Muốn biết nó đã bị xóa hay chưa, phải kiểm tra **Javadoc/Migration Guide của bản đích**, không dựa riêng vào kế hoạch.

## 7. Ví dụ đọc annotation và compiler warning của API deprecated

Tạo **`Deprecated24Probe.java`** để xem trạng thái thực tế của một class:

```java
import java.util.zip.ZipError;

public final class Deprecated24Probe {
    public static void main(String[] args) {
        // Chỉ dùng để QUAN SÁT metadata; không thiết kế code mới
        // phụ thuộc ZipError và không tự throw loại Error obsolete này.
        Deprecated marker = ZipError.class.getAnnotation(Deprecated.class);

        System.out.println("Has Deprecated: " + (marker != null));
        if (marker != null) {
            System.out.println("Since: " + marker.since());
            System.out.println("For removal: " + marker.forRemoval());
        }
    }
}
```

Biên dịch trên JDK 24:

```bash
javac --release 24 -Xlint:deprecation -Xlint:removal Deprecated24Probe.java
java Deprecated24Probe
```

Kết quả nghiệp vụ kỳ vọng:

```text
Has Deprecated: true
Since: 24
For removal: true
```

Compiler có thể ghi thêm **warning** khi tham chiếu trực tiếp tới `ZipError` vì đây là một class deprecated for removal. Điều này **không có nghĩa file không biên dịch được** ở JDK 24.

**Không dùng `@SuppressWarnings("removal")` như bước sửa đầu tiên**: suppression chỉ che cảnh báo, còn rủi ro compatibility. Với code sản phẩm, nên loại bỏ chỗ phụ thuộc `ZipError` và dùng exception/API thích hợp (thường `ZipException` khi xử lý lỗi định dạng ZIP).

### 7.1. Reflection không thay được bảng lịch sử

`ZipError.class.getAnnotation(Deprecated.class)` chỉ hoạt động **nếu class vẫn tồn tại trong runtime**. Với API đã xóa, code sẽ không link/compile nên không có đường đơn giản gọi reflection trên một `Class` không còn. Dùng bảng lịch sử của JDK/guide thay vì bắt runtime mới phải tự liệt kê thứ đã không còn.

## 8. API thực sự **bị xóa** trong Java SE 24

Theo [Oracle JDK 24 Migration Guide — Removed APIs](https://docs.oracle.com/en/java/javase/24/migrate/removed-apis.html), phần **“APIs Removed in Java SE 24”** liệt kê **hai trường (fields)**:

| API đã bị xóa | Trước đây thuộc | Hệ quả trên JDK 24+ |
| --- | --- | --- |
| **`java.awt.Window.warningString`** | `java.desktop`, class `Window` | Source tham chiếu trực tiếp field không còn hợp lệ; binary cũ có thể gây lỗi linking khi truy cập. |
| **`javax.naming.Context.APPLET`** | `java.naming`, interface `Context` | Source gọi hằng `Context.APPLET` sẽ không biên dịch lại được trên Java 24. |

**Không suy rộng thành “toàn bộ AWT bị xóa” hay “JNDI bị xóa”.** Chỉ những **phần tử cụ thể** đã nêu bị loại bỏ ở Java SE 24. Các class `Window` và `Context` vẫn tồn tại và có các chức năng hữu ích khác. Đồng thời, một số **thành phần JDK/platform** khác đã bị loại bỏ trong JDK 24 nhưng **không thuộc danh sách removed Java SE API fields**.

### 8.1. Ví dụ cố ý thất bại khi compile

Tệp **`RemovedApi24Probe.java`** dưới đây là **test âm**, không phải chương trình có thể chạy trên JDK 24:

```java
import javax.naming.Context;

public final class RemovedApi24Probe {
    // Context.APPLET đã bị loại bỏ khỏi Java SE 24.
    static final String obsoleteKey = Context.APPLET;
}
```

Thử với JDK 24 trở lên:

```bash
javac --release 24 RemovedApi24Probe.java
```

**Kỳ vọng** compiler báo không tìm thấy symbol `APPLET` trong `Context` (cách diễn đạt lỗi cụ thể tùy JDK). Điều này là **bằng chứng trực tiếp cho source incompatibility** đối với field đã bị xóa.

**Không khuyến nghị** thay `Context.APPLET` bằng một chuỗi hardcode mang cùng nội dung để “cứu” API: hằng này thuộc cơ chế truyền Applet context cũ và đã không còn phù hợp. Hãy rà soát **toàn bộ code path** và loại bỏ phụ thuộc Applet/remote-loading cũ; nếu dự án cần JNDI, dùng các thuộc tính JNDI **còn được tài liệu hóa** cho use case hiện hành.

### 8.2. Thế nào là source và binary incompatibility?

- **Source compatibility:** biên dịch lại file nguồn với `javac --release 24` có thành công không? Nếu không còn symbol, compiler báo lỗi.
- **Binary compatibility:** một file `.class` **đã biên dịch trước đây** tham chiếu một field đã xóa có thể tải một số class bình thường, nhưng khi thực sự liên kết/truy cập symbol đã mất có thể gặp **`NoSuchFieldError`** hoặc lỗi linkage tương ứng.
- **Behavior compatibility:** dù symbol còn, hành vi có thể đã thay đổi. `System.setSecurityManager` là ví dụ mạnh: type/method còn được Javadoc 24 liệt kê nhưng **việc bật Security Manager bị vô hiệu hóa**.
- **Configuration/runtime compatibility:** những property, flag, GC mode, OS port bị xóa cũng làm deploy thất bại, dù **không phải removed Java SE API**.

Do đó **`jdeprscan` không đủ để phát hiện tất cả removed API**: công cụ chủ yếu tìm **deprecation trong các Java SE API sets**; một symbol đã bị loại bỏ cần **compile, linkage tests, release notes và kiểm tra dependency** để xác minh.

## 9. Đừng gộp “Removed API” với “Removed feature/tool/option”

JDK 24 có nhiều thay đổi **ngoài surface Java SE API**. Ví dụ:

| Loại thay đổi | Mốc JDK 24 | Vì sao không ghi vào danh sách hai removed fields? |
| --- | --- | --- |
| **JEP 486** — permanently disable Security Manager | JDK 24 | **Thay đổi hành vi nền tảng**, không có nghĩa `SecurityManager` và mọi method liên quan đã bị xóa khỏi Javadoc. |
| **JEP 490** — remove non-generational ZGC mode | JDK 24 | **Chế độ GC/VM runtime**, không phải public method Java SE. |
| **JEP 479** — remove Windows 32-bit x86 port | JDK 24 | **Port build/OS architecture**, không phải `java.base` API. |
| JNDI remote code downloading permanently disabled | JDK 24 | **Security behavior** và cấu hình runtime, không phải mọi JNDI API đều bị xóa. |
| Một số tùy chọn launcher cũ bị bỏ | JDK 24 | **Cú pháp dòng lệnh**, kiểm tra *Removed Tools and Components*, không nằm trong Deprecated API Javadoc. |
| `sun.misc.Unsafe` memory-access warnings (JEP 498) | JDK 24 | **Runtime warning** cho API nội bộ deprecated từ JDK 23, không phải toàn bộ `Unsafe` bị xóa trong 24. |
| Restricted JNI/native-access warnings (JEP 472) | JDK 24 | Chính sách **permission/cảnh báo**; `System.loadLibrary` vẫn tồn tại nhưng được đánh dấu **Restricted**. |

**Bài học rút ra:** “Removed trong release notes” có thể chỉ **API, module, CLI option, GC mode, platform port hoặc runtime feature**. Khi audit, bắt buộc ghi **loại đối tượng bị loại bỏ** trước khi đánh giá tác động tới code.

### 9.1. “Restricted” cũng không giống deprecated

Trang Javadoc 24 có mục **Restricted Methods**. Ví dụ `System.loadLibrary` vẫn là API được tài liệu hóa, nhưng kể từ JDK 24, việc sử dụng native access có thể phát cảnh báo nếu chưa được cấp quyền theo JEP 472. Đừng nhìn chữ **Restricted** rồi ghi “Removed API”.

Một API có thể tồn tại hợp lệ nhưng cần **launcher permission**, không giống API preview cần `--enable-preview`, và không giống API deprecated cần migration.

## 10. Công cụ `jdeprscan`: phát hiện API Java SE deprecated trong binary

**`jdeprscan`** là công cụ JDK để rà soát các class files/JAR **đã biên dịch** xem có dùng Java SE APIs deprecated hay không. Nó đặc biệt hữu ích khi ứng dụng dùng dependency JAR không biên dịch lại từ source ở mỗi release.

### 10.1. Liệt kê API deprecated theo bộ phiên bản

```bash
# Dùng JDK 24 để xem các API trong tập deprecated của Java SE 24.
jdeprscan --release 24 --list

# Chỉ xem những phần tử đánh dấu forRemoval=true.
jdeprscan --release 24 --for-removal --list
```

Dùng dạng ngắn `-l` thay cho `--list` cũng hợp lệ. **Với chế độ list, không truyền tên JAR**, vì công cụ chỉ in danh sách API đã đánh dấu, chưa quét project.

### 10.2. Quét JAR và dependency classpath

```bash
# Chỉ quét app.jar (đặt mọi dependencies cần giải quyết trên classpath).
jdeprscan --release 24 --class-path 'lib/*' app.jar

# Ưu tiên xử lý những API có nguy cơ removal.
jdeprscan --release 24 --for-removal \
           --class-path 'lib/*' \
           app.jar
```

Đây là ví dụ Linux/macOS shell; dấu nháy `'lib/*'` bảo toàn wildcard để công cụ xử lý classpath. Trên Windows PowerShell có thể dùng `"lib/*"`, và classpath separator cho nhiều path là `;` thay vì `:`.

**Kết quả phải được đọc cẩn thận:**

- Nếu công cụ báo sử dụng `ZipError`, đó là **API deprecated for removal trong Java 24**, không phải removed.
- Nếu gặp `error: cannot find class ...`, cần bổ sung missing dependencies vào classpath; **không coi scan đã đầy đủ**.
- Công cụ phân tích những gì nó có thể thấy trong **compiled bytecode**, có thể bỏ sót reflection, generated classes hoặc code path tạo lúc runtime.
- `jdeprscan` quan tâm **deprecated Java SE APIs**; không bao phủ toàn bộ JDK-specific internals, third-party deprecations hoặc VM flags.
- Khi quét JAR đã biên dịch từ trước, một API **đã bị xóa khỏi target JDK** không nhất thiết tạo cảnh báo deprecation rõ ràng; phải kết hợp compile/integration/runtime linkage tests.

Đọc [Oracle — Running jdeprscan](https://docs.oracle.com/en/java/javase/24/core/running-jdeprscan.html) và [jdeprscan Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html) để kiểm tra phiên bản tool/cú pháp.

## 11. `jdeps` và `javac`: kiểm tra hai loại rủi ro khác nhau

**`jdeps` không phải tên khác của `jdeprscan`**:

| Công cụ | Tìm gì? | Điểm hạn chế |
| --- | --- | --- |
| `javac --release 24` | Source dùng API trong tập Java 24 có compile được không, đồng thời sinh đúng class-file target. | Chỉ thấy source được biên dịch; không trực tiếp kiểm định JAR third-party chưa compile. |
| `javac -Xlint:deprecation -Xlint:removal` | Cảnh báo source sử dụng API đã deprecated/for-removal trong target. | Warnings có thể bị suppress; không thay thế integration tests. |
| **`jdeprscan`** | Tham chiếu tới **deprecated Java SE API** trong binary/JAR. | Không phải công cụ tìm mọi removed API hoặc JDK-internal usage. |
| **`jdeps --jdk-internals`** | Phụ thuộc vào **API nội bộ của JDK** như `sun.misc.Unsafe`. | Không phải toàn bộ APIs deprecated, không đảm bảo phát hiện reflection. |
| Javadoc 24 **New/Deprecated/Preview** | Độ ổn định, mốc Since, chữ ký và replacement. | Không tự phân tích application. |
| **Migration Guide/Release Notes** | Những API/feature/tool đã xóa hoặc đổi hành vi. | Cần gắn với test và source/dependency thực. |

Ví dụ:

```bash
# Tìm sử dụng JDK internals trong app.jar.
jdeps --jdk-internals --recursive app.jar

# Có thêm dependencies, cung cấp classpath tương ứng.
jdeps --jdk-internals --recursive \
      --class-path 'lib/*' app.jar

# Biên dịch source theo Java 24 final API.
javac --release 24 -Xlint:deprecation -Xlint:removal MyApp.java
```

**Không dùng `--enable-preview` cho toàn bộ dự án chỉ để làm biến mất compile error**. Nếu code phụ thuộc một preview API thật, hãy ghi rõ JEP/version; còn nếu code tham chiếu API **đã bị xóa**, `--enable-preview` không giúp phục hồi symbol đó.

### 11.1. Dùng `--release` để kiểm tra minimum supported JDK

Giả sử thư viện có mục tiêu **chạy trên JDK 21 LTS trở lên**, bạn **không thể** đưa `Stream.gather` và `ClassFile` trực tiếp vào code baseline rồi biên dịch với `--release 21`. Các API đó có `Since 24`. Lựa chọn là:

1. Tăng **minimum supported JDK** lên 24/25, được công bố và kiểm thử.
2. Viết một implementation thay thế dùng APIs có từ JDK 21 (khác về khả năng/chi phí).
3. Tách modules/artifacts theo target JDK hoặc áp dụng multi-release JAR nếu thật sự có nhu cầu và đủ khả năng bảo trì.

**Đừng gắn `-source 21 -target 21` rồi giả định Java APIs 24 bị chặn.** `--release 21` kiểm soát cả **mức API** chuẩn của release đích, là công cụ đúng cho bài toán binary/library compatibility.

## 12. Quy trình đối chiếu Javadoc 24 với Javadoc 25–27

**Javadoc 24 là snapshot tại một thời điểm**, không phải cẩm nang duy nhất để viết code mới trên JDK 27. Một API có thể:

- final từ 24 và vẫn tồn tại ở 27;
- preview ở 24 nhưng final từ 25;
- preview ở 24 và đổi API surface trong những bản tiếp theo;
- deprecated ở 24 và vẫn deprecated ở 27;
- bị xóa trong 24 nên không xuất hiện ở 25/27 nữa;
- tồn tại nhưng có khác biệt trong **hành vi runtime**.

### 12.1. Bảng theo dõi ví dụ

| Phần tử/chủ đề | Javadoc/JDK 24 | JDK 25–27 | Hành động hiện hành |
| --- | --- | --- | --- |
| `java.lang.classfile.ClassFile` | **Final, Since 24** | Final, vẫn hiện diện; API tiếp tục phát triển | Dùng trực tiếp nếu minimum JDK ≥24; kiểm tra chữ ký mới trước khi gọi. |
| `Stream.gather` / `Gatherers` | **Final, Since 24** | Final | Dùng ổn định với target JDK phù hợp, test semantics/performance. |
| `javax.crypto.KDF` | **Preview** ở 24 | **Final từ 25** | Với hệ thống mới, ưu tiên API final trên JDK 25+. |
| `ScopedValue` | **Preview** ở 24 | **Final từ 25** | Dùng API final, không copy nguyên ví dụ preview cũ. |
| `StructuredTaskScope` | **Preview** ở 24 | API preview tiếp tục thay đổi qua các bản JDK | Dùng tài liệu đúng JDK target, bật preview theo bản đó hoặc dùng phương án ổn định. |
| `ZipError` | **Deprecated for removal từ 24** | Vẫn nằm trong Javadoc 27 dưới trạng thái deprecated | Không dùng trong code mới; thay xử lý ZIP bằng `ZipException`/API hiện hành. |
| `AWTPermission` | **Deprecated for removal từ 24** | Vẫn deprecated trong Javadoc 27 | Bỏ mô hình security permission cũ, thay bằng kiểm soát quyền OS/app. |
| `Context.APPLET` | **Removed trong 24** | Không còn là Java SE API | Loại bỏ dependency, không hardcode constant cũ. |
| `System.setSecurityManager` | **Deprecated từ 17** và **không còn chức năng** trong 24 | Không phải phương án bảo vệ ứng dụng hiện hành | Không dựa vào Security Manager để sandbox. |

**Thực hành khuyến nghị:** Chọn **JDK 25 LTS** hoặc một JDK được hỗ trợ trong môi trường làm việc, sau đó mở **API docs của bản runtime thực tế**. Chỉ dùng Javadoc 24 để **hiểu lịch sử ra đời/thay đổi**; không chép hướng dẫn `--enable-preview` của 24 sang code hiện đại nếu tính năng đã final ở 25.

### 12.2. Đường dẫn so sánh cụ thể

- [Javadoc 24](https://docs.oracle.com/en/java/javase/24/docs/api/)
- [Javadoc 25](https://docs.oracle.com/en/java/javase/25/docs/api/)
- [Javadoc 26](https://docs.oracle.com/en/java/javase/26/docs/api/)
- [Javadoc 27](https://docs.oracle.com/en/java/javase/27/docs/api/)
- [Deprecated API 27](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html)
- [Migration Guide 27 — Removed APIs](https://docs.oracle.com/en/java/javase/27/migrate/removed-apis.html)

**Đọc release notes có ngày phát hành** và căn cứ vào bản JDK sẽ triển khai thực tế. Các loại API của Java 24 có thể tiếp tục phát triển, nhưng việc hướng dẫn một preview cũ cho JDK 27 có thể dẫn đến compile error hoặc sai assumption.

## 13. Tạo danh sách thay đổi có thể kiểm tra cho một dự án

Khi audit một dự án enterprise, đừng chỉ lưu một ảnh chụp trang Javadoc. Tạo một bảng bằng chứng:

| Trường kiểm kê | Ví dụ giá trị | Vì sao cần |
| --- | --- | --- |
| `symbol` | `java.util.zip.ZipError` | Tên đầy đủ để tìm trực tiếp trong code/binary. |
| `owner_module` | `java.base` | Xác định Java SE/JDK-specific/module path. |
| `added_since` | `1.6` | Tuổi thật của API, khác thời điểm deprecate. |
| `deprecated_since` | `24` | Phân biệt mới deprecate với cảnh báo đã có từ trước. |
| `for_removal` | `true` | Đặt mức ưu tiên di trú. |
| `removed_in` | Chưa bị xóa ở 27 | Không suy từ `forRemoval=true` ra số phiên bản. |
| `current_replacement` | `java.util.zip.ZipException` | Hướng chuyển có cơ sở từ Javadoc mới. |
| `used_by` | `app.jar / library X` | Xác định source/dependency owner. |
| `evidence` | Javadoc24, Javadoc27, scanner output, compile test | Có thể tái kiểm chứng. |
| `minimum_jdk` | `25` | Đảm bảo source/library API availability đúng. |
| `risk` | Compile warning hoặc linkage failure | Ưu tiên regression tests. |
| `status` | Planned / Migrated / Tested | Theo dõi tiến độ mà không đánh dấu sớm. |

Một quy trình có thể đi theo các bước:

1. **Khóa baseline**: ghi JDK vendor/build, `java -version`, minimum JDK, build tool và dependencies.
2. **Xác định API mới được sử dụng**: từ import/method call, tra **New API** và mốc `Since` để chắc target runtime hỗ trợ.
3. **Xác định preview**: tra `Preview API` + JEP + compiler flags, tránh ứng dụng sản phẩm vô tình dựa vào preview cũ.
4. **Quét deprecated**: dùng `javac -Xlint` và `jdeprscan`; đọc `Deprecated in`, `forRemoval` và replacement.
5. **Kiểm tra removed**: so [Migration Guide Removed APIs](https://docs.oracle.com/en/java/javase/24/migrate/removed-apis.html) với source/dependency và chạy clean build `--release 24`.
6. **Kiểm tra JDK internals**: `jdeps --jdk-internals`, xem API thay thế, không dùng `--add-exports` làm chiến lược lâu dài.
7. **Kiểm tra thay đổi hành vi**: release notes/JEP, Security Manager, native access, GC/VM flags, security providers.
8. **Đối chiếu JDK hiện hành**: dùng Javadoc 25–27 để cập nhật “preview → final” hoặc tình trạng removal mới.
9. **Sửa source/dependency**: nâng library, thay cách gọi, loại bỏ tính năng không còn ý nghĩa.
10. **Kiểm thử**: unit, integration, class-loading, compatibility, security, hiệu năng; không chỉ kiểm tra compiler exit code.
11. **Công bố kết quả**: bảng symbol, release, risk, migration owner, test evidence.
12. **Lặp lại mỗi lần nâng JDK**: deprecated list và replacement có thể thay đổi theo release.

### 13.1. Mức ưu tiên xử lý

| Mức | Điều kiện | Hành động |
| --- | --- | --- |
| **P0** | API **removed**, source/binary hiện dùng; production không chạy | Sửa ngay hoặc giữ runtime còn hỗ trợ trong kế hoạch rollback ngắn hạn có kiểm soát. |
| **P1** | API không hoạt động về semantics như Security Manager trên 24; có nguy cơ mất security control | Đánh giá kiến trúc/chính sách bảo mật và sửa trước rollout. |
| **P1** | API **deprecated for removal** được gọi trên hot path hoặc dependency quan trọng | Đặt owner/deadline migration và kiểm thử replacement. |
| **P2** | Preview API dùng khi chuyển sang JDK 25–27 | Port sang final/preview hiện hành, cập nhật flags, tests. |
| **P2** | JDK-specific API không có trong custom runtime image | Bổ sung module khi được hỗ trợ hoặc chọn Java SE fallback. |
| **P3** | API mới final, nhưng minimum target JDK thấp hơn `Since` | Không thêm vào code baseline; nâng minimum JDK hoặc viết alternative. |

## 14. Những sai lầm phổ biến khi đọc Javadoc 24

| Nhận định sai | Giải thích đúng |
| --- | --- |
| “Mọi thứ ở New API List đều mới trong JDK 24.” | Trang mặc định có nhiều release; lọc **Added in: 24**. |
| “`Since: 24` nghĩa là final.” | **Sai**. `KDF` ở JDK 24 có Since 24 **nhưng Preview**. |
| “Chỉ cần mở deprecated-list của 24 thì mọi thứ bắt đầu bị deprecated ở 24.” | **Sai**. Trang chứa API deprecated từ nhiều bản; đọc **Deprecated in**. |
| “`forRemoval=true` nghĩa là đã bị xóa.” | **Sai**. `ZipError` vẫn tồn tại trong Javadoc 27. |
| “Bị xóa thì vẫn có trang API chi tiết và chữ deprecated trong Javadoc 24.” | Thường không; dùng **Migration Guide — Removed APIs** và Javadoc release trước. |
| “JDK 24 đã xóa toàn bộ `java.naming` vì `Context.APPLET` bị xóa.” | Chỉ **field APPLET** bị xóa, không phải `Context` hay module JNDI. |
| “`Window.warningString` bị xóa nên AWT/Swing không còn.” | Chỉ field cụ thể bị xóa. |
| “Security Manager bị vô hiệu hóa nên class `SecurityManager` đã bị remove trong 24.” | Class vẫn còn trong Javadoc 24, nhưng chức năng bị vô hiệu hóa theo JEP 486. |
| “`jdeprscan --for-removal` liệt kê được mọi API đã removed.” | Nó tập trung vào API **deprecated for removal**; phải đối chiếu Migration Guide/build/test. |
| “`jdeps` và `jdeprscan` là cùng một công cụ.” | `jdeps` kiểm tra dependencies/JDK internals; `jdeprscan` tìm deprecated Java SE API uses. |
| “`--release 23` dùng được `Gatherers` nếu compiler đang ở JDK 24.” | Không; API chưa tồn tại trong target release 23. |
| “`--enable-preview` làm xuất hiện `Context.APPLET` đã xóa.” | Không. Preview không phục hồi removed symbols. |
| “JEP 496 tạo mới `javax.crypto.KEM` ở 24.” | `KEM` có từ JDK 21; ML-KEM implementation/`ML_KEM_*` có từ 24. |
| “`jdk.management` là API Java SE buộc mọi JVM có.” | `jdk.management` là **JDK-specific module**, cần kiểm tra runtime vendor/image. |
| “Thư viện compile thành công thì tất cả JAR dependency chạy chắc chắn.” | Binary có thể tham chiếu removed symbol, gọi reflection, phụ thuộc JNI/GC/OS; cần integration tests. |
| “Tài liệu 24 là hướng dẫn mới nhất cho JDK 27.” | Phải so với **Javadoc 27** và release notes; nhiều preview đã final hoặc thay chữ ký. |
| “Dùng `--add-opens` là giải pháp cho removed API.” | `--add-opens` chỉ thay JPMS reflection access; không phục hồi class/field/method đã xóa. |

## 15. Bài tập và ma trận xác minh

### 15.1. Bài tập thực hành

1. Mở Javadoc 24 **New API**, lọc **24**, xác nhận bốn package `java.lang.classfile*` và `Gatherer`/`Gatherers`.
2. Tìm `javax.crypto.KDF` trong Javadoc 24: ghi **Since** và dấu **PREVIEW**. Mở Javadoc 25 cùng class để giải thích vì sao không cần preview từ 25.
3. Tìm `Stream.gather` và `NamedParameterSpec.ML_KEM_768`: chúng cùng mới ở 24 nhưng giải quyết **hai vấn đề khác nhau** gì?
4. Tìm `jdk.management.VirtualThreadSchedulerMXBean`; nêu khác biệt giữa module `jdk.` và `java.`; giải thích rủi ro khi build runtime image chỉ chứa `java.base`.
5. Biên dịch/chạy `Javadoc24NewApiDemo` với `--release 24` rồi thử `--release 23`. Ghi lại những lỗi compile do API thiếu.
6. Vào **Deprecated API**, lọc `24`. Ghi ba ví dụ `AWTPermission`, `ZipError`, `Window.getWarningString()` và nhãn forRemoval tương ứng.
7. Chạy `Deprecated24Probe` và xác nhận `Since: 24`/`For removal: true`; giải thích vì sao class vẫn có trong JDK 27.
8. Tìm `System.setSecurityManager`: Deprecated in **17**, nhưng Java 24 hành vi gì? Vì sao không xếp nó vào hai field **removed in 24**?
9. Mở *Removed APIs* của JDK 24; liệt kê chính xác **hai fields**. Tại sao `Context` và `Window` vẫn nằm trong Javadoc?
10. Thử biên dịch `RemovedApi24Probe` với JDK 24+. Lỗi missing symbol khác gì compiler warning của `ZipError`?
11. Chạy `jdeprscan --release 24 --for-removal --list` và giải thích vì sao output **không chỉ** là API mới deprecate ở 24.
12. Dùng `jdeprscan` quét một JAR test có tham chiếu deprecated; đối chiếu với kết quả `javac -Xlint:removal` khi biên dịch lại source.
13. Dùng `jdeps --jdk-internals` trên một thư viện, phân biệt “JDK internal API” với “deprecated Java SE API”.
14. Lập một bảng so sánh **JDK 24, 25, 27** cho `KDF`, `ScopedValue` và `StructuredTaskScope`: final/preview ra sao? Có cần thay chữ ký hay flags không?
15. Lập danh sách 5 phần tử của một dự án: API symbol, `Since`, `Deprecated since`, `forRemoval`, removed version (nếu có), cách sửa và test đi kèm.

### 15.2. Checklist trước khi chuyển sản phẩm sang JDK mới

- [ ] Ghi nhận chính xác **JDK version và vendor** của compile/test/runtime.
- [ ] Phân biệt **Javadoc 24** với **Javadoc của runtime đích**.
- [ ] Dùng New API list đã lọc **Added in 24**, không dựa trang mặc định.
- [ ] Đọc dấu **PREVIEW**, xác định JEP và yêu cầu `--enable-preview` đúng phiên bản.
- [ ] Đọc **Deprecated in**, `@Deprecated(since, forRemoval)` và replacement.
- [ ] Lấy removed APIs từ **Migration Guide**, không lấy “bị xóa” từ một dòng warning.
- [ ] Phân biệt `Context.APPLET`/`Window.warningString` bị xóa với các class/module còn tồn tại.
- [ ] Rà soát thay đổi hành vi không xóa symbol, như **Security Manager trong JDK 24**.
- [ ] Chạy `javac --release <minimum>`, `-Xlint:deprecation`, `-Xlint:removal`.
- [ ] Chạy `jdeprscan` và `jdeps --jdk-internals` trên dependencies phù hợp.
- [ ] Test classloading/linkage/runtime, không chỉ compile của module chính.
- [ ] Không dùng `--add-opens`, `--enable-preview` để che lỗi API đã removed.
- [ ] Đưa migration owner/deadline vào kế hoạch với API forRemoval hoặc JDK-specific behavior.
- [ ] Đối chiếu tài liệu JDK 25–27 và cập nhật khi đổi bản release.

## 16. Nguồn tham khảo chính thức và kết luận

### 16.1. Tài liệu Java 24 để tái kiểm chứng

- [Oracle Javadoc 24 — API Overview](https://docs.oracle.com/en/java/javase/24/docs/api/): phân biệt **Java SE** và **JDK-specific** modules.
- [Oracle Javadoc 24 — New API List](https://docs.oracle.com/en/java/javase/24/docs/api/new-list.html): lọc **Added in 24**, xem package/class/method mới.
- [Oracle Javadoc 24 — Deprecated API List](https://docs.oracle.com/en/java/javase/24/docs/api/deprecated-list.html): lọc **Deprecated in 24**, xem terminal deprecation và replacement.
- [Oracle Javadoc 24 — Preview API List](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html): các API gắn với JEP 478/487/494/495/499.
- [Oracle Javadoc 24 — API Help](https://docs.oracle.com/en/java/javase/24/docs/api/help-doc.html): giải thích các trang Javadoc và restricted methods.
- [Oracle JDK 24 Migration Guide — Removed APIs](https://docs.oracle.com/en/java/javase/24/migrate/removed-apis.html): **`Window.warningString`** và **`Context.APPLET`**.
- [Oracle JDK 24 Migration Guide — Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-and-components.html): tính năng và CLI options không phải Java SE API fields.
- [Oracle JDK 24 — jdeprscan](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html), [Running jdeprscan](https://docs.oracle.com/en/java/javase/24/core/running-jdeprscan.html): kiểm tra deprecated uses trong bytecode/JAR.
- [Oracle JDK 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): API đọc/ghi/biến đổi class files.
- [Oracle JDK 24 — `Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html): `windowFixed`/`windowSliding`/`scan`/`fold`.
- [Oracle JDK 24 — `ZipError`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/zip/ZipError.html): `@Deprecated(since="24", forRemoval=true)`.
- [Oracle JDK 24 — `AWTPermission`](https://docs.oracle.com/en/java/javase/24/docs/api/java.desktop/java/awt/AWTPermission.html): deprecation do Security Manager không còn hỗ trợ.
- [Oracle JDK 24 — `System`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/System.html): `getSecurityManager` trả null, `setSecurityManager` ném `UnsupportedOperationException`.

### 16.2. JEP và tài liệu còn áp dụng sau Java 24

- [JEP 484 — Class-File API](https://openjdk.org/jeps/484), [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): final trong JDK 24.
- [JEP 478 — Key Derivation Function API (Preview)](https://openjdk.org/jeps/478), [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): preview 24, final 25.
- [JEP 487 — Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487), [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): final JDK 25.
- [JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): preview 24, tiếp tục kiểm tra preview signatures trên JDK đích.
- [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): hành vi Security Manager JDK 24.
- [JEP 496 — Quantum-Resistant ML-KEM](https://openjdk.org/jeps/496): tham số ML-KEM mới; `KEM` engine đã có trước.
- [JEP 277 — Enhanced Deprecation](https://openjdk.org/jeps/277): ý nghĩa `since` và `forRemoval`.
- [Oracle Javadoc 27 — Deprecated API](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html), [Oracle Javadoc 27 — ClassFile](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html): đối chiếu trạng thái mới, không coi Javadoc 24 là điểm kết thúc.

### 16.3. Tóm tắt quyết định

**Ghi nhớ:** Dùng **Javadoc 24/New API** để tìm phần tử **được thêm ở 24** (như `Gatherers` và `java.lang.classfile` **final**, hoặc `javax.crypto.KDF` **preview**); dùng **Deprecated API** để biết API **vẫn tồn tại nhưng nên thay** (ví dụ `ZipError`, `AWTPermission` bị đánh dấu `forRemoval=true` từ 24); dùng **Migration Guide Removed APIs** để xác định **đã bị xóa thật** (Java SE 24: `java.awt.Window.warningString` và `javax.naming.Context.APPLET`). **`forRemoval=true` không có nghĩa removed**, và **symbol còn tồn tại không bảo đảm hành vi vẫn hoạt động** (Security Manager bị vô hiệu hóa từ 24). Để nâng cấp hiện hành, kết hợp **`javac --release`, `jdeprscan`, `jdeps`, integration tests** và **Javadoc 25–27**. Ưu tiên API final đang được hỗ trợ, thay API deprecated đúng ngữ nghĩa, và không duy trì lối dùng preview/legacy không còn phù hợp.

