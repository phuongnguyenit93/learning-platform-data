# Đặt comment trước annotation và khai báo

## 1. Mục tiêu và phạm vi

Bài học thuộc chương **Chất lượng tài liệu**, module `JAVA_VERSION_JAVA23`. Chủ đề trực tiếp là **đặt documentation comment vào đúng vị trí để Javadoc gắn nó với khai báo**: trước mọi Java annotation, modifier hoặc thành phần mở đầu declaration. Điều này quan trọng với code sử dụng `@Override`, `@Deprecated`, `@SuppressWarnings` và các annotations của framework: đặt comment sau annotation trông có vẻ gần tên method hơn nhưng **không được Javadoc xem là comment của declaration**.

Sau bài này, bạn có thể:

1. Nhận diện điểm bắt đầu của class, interface, method, constructor, field, enum constant, package và module declaration.
2. Đặt comment kiểu **Markdown `///`** hoặc kiểu **truyền thống `/** ... * /`** (bỏ khoảng trắng giữa sao và slash khi viết code) **trước annotation đầu tiên**.
3. Phân biệt Java annotation **ngoài** comment với Javadoc tags như `@param`, `@return`, `@throws` hay `@deprecated` **bên trong** comment.
4. Hiểu các trường hợp `javac` vẫn compile nhưng tài liệu bị bỏ qua vì comment **dangling**.
5. Dùng `-Xlint:dangling-doc-comments`, `-Xdoclint:all` và HTML output để kiểm tra thay vì chỉ xem mã nguồn.
6. Viết ví dụ Java 23+ đúng cho nhiều loại declaration và bảo vệ vị trí comment khi IDE formatter/code generator di chuyển annotations.
7. Xây checklist chất lượng tài liệu còn dùng được trên một JDK mới được vendor hỗ trợ.

> **Kiến thức vẫn còn hiệu lực đến 29/11/2026:** JEP 467 đưa **Markdown Documentation Comments** (`///`) vào **JDK 23** và tính năng vẫn được hỗ trợ trong JDK hiện đại, **không phải preview** và **không cần `--enable-preview`**. Quy tắc placement được nêu nhất quán ở Javadoc Specification **JDK 23** và **JDK 27**. JDK 23 là non-LTS đã qua chu kỳ cập nhật thông thường; production nên dùng JDK còn được vendor bảo trì. Bài tập có thể thực hiện với JDK 23 trong môi trường học tập hoặc trên JDK mới hơn.

**Đúng phạm vi:** đây là **documentation comments** được `javadoc` đọc. Các comment thường `//` hoặc `/* ... * /` không trở thành tài liệu API chỉ vì đứng gần declaration. Phần chú thích Markdown có thể chứa CommonMark, Javadoc tags và links; nhưng vị trí gắn nó với Java declaration tuân theo cùng quy tắc với Javadoc truyền thống.

## 2. Quy tắc cốt lõi: đứng trước *phần bắt đầu* của declaration

Một declaration trong Java có thể **bắt đầu bằng annotation**, **modifier** hoặc một từ khóa/identifier. Theo đặc tả, documentation comment phải ở **trước phần bắt đầu đó** — không phải chỉ ở ngay trên dòng chứa tên method.

```text
ĐÚNG:
    /// Mô tả phương thức.
    @Override
    public String toString() {
        return "ok";
    }
    ^ comment trước @Override: trước điểm bắt đầu declaration

SAI:
    @Override
    /// Comment đặt quá muộn.
    public String toString() {
        return "ok";
    }
    ^ declaration đã bắt đầu tại @Override
```

| Loại declaration | Comment đặt trước thành phần nào? | Không đặt ở đâu? |
|---|---|---|
| Class / interface / enum / record | Annotation đầu tiên, nếu có; nếu không, modifier/keyword | Sau `@Deprecated` trước `public class` |
| Method | `@Override`, `@Deprecated`, framework annotations, hoặc modifier đầu tiên | Giữa `@Override` và `public void m()` |
| Field/constant | Annotation đầu tiên hoặc `public`/`private`/type đầu tiên | Sau `private` trước type |
| Constructor | Annotation/modifier đầu tiên hoặc tên constructor | Sau `public` trước tên constructor |
| Annotation interface | `@Target`/`@Retention`, hoặc `public @interface` | Giữa meta-annotations và `@interface` |
| Enum constant | Annotation đầu tiên hoặc tên constant | Sau annotation của constant |
| Package | Trong `package-info.java`, trước package annotation hoặc `package` keyword | Giữa annotation và `package` |
| Module | Trong `module-info.java`, trước module annotation hoặc `module` keyword | Sau khi declaration đã bắt đầu |

### 2.1. Quy tắc áp dụng cho cả hai kiểu Javadoc

```java
/// Đây là Markdown documentation comment, hỗ trợ từ JDK 23.
@Deprecated(since = "23")
public class NewStyle {}

/**
 * Đây là documentation comment truyền thống.
 */
@Deprecated(since = "23")
class ClassicStyle {}
```

Cả `///` và `/** ... */` đều đặt **trước** annotation. Thay đổi style comment **không sửa** lỗi placement.

### 2.2. Annotation là một phần của declaration

```java
/// Đọc một giá trị để phục vụ tương thích.
@Deprecated(since = "23", forRemoval = false)
@SuppressWarnings("unused")
public int legacyValue() {
    return 1;
}
```

Hai annotations bên trên cùng một method declaration. Comment phải đặt trên **annotation đầu tiên**. Khi thêm một annotation khác vào sau comment, hãy giữ nó **dưới** Javadoc. Nếu formatter sắp xếp lại annotations, comment vẫn phải ở phía trên cả nhóm.

**Không nhầm giữa annotation và tag:**

- Java annotations như `@Override`, `@Deprecated`, `@Transactional` là metadata thuộc declaration, nằm **ngoài** doc comment.
- Javadoc tags như `@param`, `@return`, `@throws`, `@deprecated` nằm **trong** doc comment, mô tả contract của API.
- Các inline tags như `{@link #read()}` hay `{@code x}` cũng nằm **trong comment**.

Một dòng `/// @param value mô tả` không phải Java annotation. Một dòng Java `@Deprecated` cũng **không tự thay thế nội dung mô tả deprecation trong Javadoc**.

## 3. Ví dụ với method `@Override`

### 3.1. Đúng: comment nằm trên annotation

```java
public final class Job implements Runnable {
    /// Chạy một tác vụ ngắn rồi kết thúc.
    @Override
    public void run() {
        System.out.println("done");
    }
}
```

`javadoc` gắn comment với `run()` vì comment đứng trước điểm bắt đầu của declaration. Java compiler vẫn kiểm quy tắc `@Override` bình thường.

### 3.2. Sai: comment chen vào giữa annotation và method

```java
public final class Job implements Runnable {
    @Override
    /// Mô tả này không gắn vào run() như mong đợi.
    public void run() {
        System.out.println("done");
    }
}
```

Tài liệu API có thể **không chứa mô tả đó**, dù Java source hợp lệ và compile được. Bật `javac -Xlint:dangling-doc-comments` để tìm cảnh báo loại này và kiểm HTML.

### 3.3. Sai: comment đứng sau modifier

```java
public final class Job implements Runnable {
    public
    /// Đã nằm sau modifier public.
    void run() {
        System.out.println("done");
    }
}
```

Lỗi placement vẫn có ngay cả khi không dùng annotation: declaration đã bắt đầu với `public`. Sửa bằng cách **chuyển comment lên trước toàn bộ modifier và annotation**, không phải chỉ đổi từ `///` sang `/** ... */`.

## 4. Nhiều annotations và conventions của framework

Một method có thể mang đồng thời annotations cho transaction, validation, tracing hay serialization. Chẳng hạn mẫu **minh họa vị trí** sau không phải Java source chạy độc lập nếu thiếu dependencies cho `@Transactional` và `@Timed`:

```java
/// Cập nhật dữ liệu trong một giao dịch.
///
/// @param accountId mã tài khoản
/// @param amount số lượng thay đổi
@Transactional
@Timed
public void updateBalance(long accountId, long amount) {
    // Implementation của hệ thống.
}
```

| Thứ tự trong source | Đánh giá |
|---|---|
| `/// mô tả` → `@A` → `@B` → `public void m()` | **Đúng** |
| `@A` → `/// mô tả` → `@B` → `public void m()` | **Sai**, declaration đã bắt đầu |
| `@A` → `@B` → `/// mô tả` → `public void m()` | **Sai**, dù comment gần tên method nhất |
| `/// mô tả` → `public void m()` (không annotation) | **Đúng** |

**Lưu ý về chất lượng:** đừng chỉ chép lại rằng method “có `@Transactional`”. Tài liệu tốt phải giải thích hành vi người dùng API quan tâm: input/output, side effects, điều kiện lỗi, yêu cầu transaction/authorization và thread-safety khi cần. Annotation là metadata cho compiler/framework, còn Javadoc là contract mà người đọc sẽ dùng.

Không giả định mọi custom annotation hợp lệ trên mọi declaration: Java có `@Target`; ví dụ `@Override` chỉ dành cho method, không thể đặt trên field hay class. Các ví dụ không có framework bên dưới sẽ dùng **chỉ annotations Java SE hợp lệ** để có thể tự kiểm chứng.

## 5. Hai kiểu comment và trường hợp nhiều comments cùng một declaration

**Chỉ một documentation comment được dùng cho mỗi khai báo**. Nếu có nhiều documentation comments cùng xuất hiện trước một declaration, Javadoc dùng **comment cuối cùng gần điểm bắt đầu declaration nhất**; phần trước có thể bị coi là dangling.

### 5.1. Không ghép hai documentation comments

```java
/// Đoạn giới thiệu A.

/** Đoạn giới thiệu B. */
public final class TwoDocs {}
```

Đừng trông chờ A và B được cộng thành hai paragraphs. **Nhóm B** gần declaration nhất có hiệu lực. Nếu muốn hai đoạn Markdown trong **một** comment:

```java
/// Đoạn giới thiệu A.
///
/// Đoạn giới thiệu B.
public final class OneDoc {}
```

Một dòng chỉ chứa `///` chính là **dòng rỗng thuộc Markdown documentation comment**. Một dòng source hoàn toàn trắng giữa hai nhóm `///` làm **tách** các nhóm; Javadoc không tự ghép lại.

### 5.2. Không dùng hai style để tạo một comment duy nhất

```java
/** Mô tả theo kiểu truyền thống. */
/// Mô tả Markdown tưởng như nối tiếp.
public final class MixedDocs {}
```

Đó vẫn là **hai documentation comments riêng**. Chọn **một** kiểu cho một declaration; tập hợp mô tả, links, `@param`, code examples và lưu ý tương thích trong cùng comment đó.

### 5.3. Comment thường có thể nằm cạnh Javadoc nhưng không thay thế nó

```java
// Ghi chú dành cho maintainer: không dùng public API này khi nội bộ lock.
/// Đây mới là mô tả public API.
public final class DocumentedApi {}
```

Điểm cần nhớ: trong Java, `///` là tiền tố Markdown Javadoc còn `//` chỉ là comment thường. Đừng dùng nhiều dấu slash để thay thế quy ước tài liệu chuẩn. Để hạn chế mơ hồ về việc đặt comment, nên giữ **nhóm documentation comment sát khai báo** và đưa ghi chú implementation vào vị trí khác.

**Tránh khẳng định mọi cách xen comment thường vào giữa declaration đều gây một lỗi compiler bắt buộc.** Đây chủ yếu là vấn đề Javadoc association; hãy để `-Xlint:dangling-doc-comments` và HTML output quyết định theo toolchain thực tế.

## 6. Các loại khai báo ngoài method

### 6.1. Class, enum, record và interface

```java
/// Mô tả contract cho một bản ghi bất biến.
///
/// @param id định danh
/// @param label nhãn hiển thị
@SuppressWarnings("unused")
public record Item23(long id, String label) {}
```

Trong mẫu trên, `@SuppressWarnings` là annotation Java SE hợp lệ trên type. Comment đặt **trước** nó, còn `@param` trong comment giải thích **record components** và được Javadoc dùng khi sinh tài liệu record. Mẫu dành cho **file `Item23.java` riêng**, không copy hai public types vào một source file.

Một annotation interface cũng tuân theo quy tắc này:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/// Đánh dấu một method cần được theo dõi.
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Audited23 {}
```

Mẫu này nằm trong file `Audited23.java`. `@Retention`, `@Target` đều là Java annotations thuộc declaration của annotation interface. Việc đặt Javadoc **giữa** `@Retention` và `@Target` không tạo tài liệu hợp lệ cho `Audited23`.

Ví dụ enum constants:

```java
/// Ba trạng thái công việc.
public enum Phase23 {
    /// Chưa bắt đầu.
    NEW,

    /// Đang thực thi.
    RUNNING,

    /// Đã xong.
    DONE
}
```

Mỗi enum constant là một đối tượng tài liệu riêng; comment đặt trước **tên constant**. Không viết một comment cuối danh sách enum rồi kỳ vọng nó mô tả tất cả constants.

### 6.2. Field và constructor

```java
/// Một immutable counter có giới hạn sử dụng.
public final class Counter23 {
    /// Số lượng tối đa chấp nhận.
    public static final int MAX = 100;

    private int count;

    /// Tạo counter với giá trị ban đầu.
    ///
    /// @param initial số lượng ban đầu
    public Counter23(int initial) {
        this.count = initial;
    }

    /// Trả về giá trị hiện tại.
    ///
    /// @return giá trị đã lưu
    public int get() {
        return count;
    }
}
```

Nếu field có một annotation, đưa phần mô tả **lên trước annotation**, chẳng hạn:

```java
/// Cấu hình cũ, chỉ giữ để tương thích.
///
/// @deprecated Dùng giá trị cấu hình mới.
@Deprecated(since = "23", forRemoval = false)
public static final String OLD_KEY = "old.key";
```

Đây là **mảnh code khai báo field trong một class**, không phải một file Java độc lập. Kết hợp Java annotation `@Deprecated` với Javadoc tag `@deprecated` để biểu đạt cả **metadata cho compiler** lẫn **hướng dẫn migration cho người đọc**. Không tạo API mới phụ thuộc các symbol legacy chỉ vì ví dụ này còn chạy được.

### 6.3. `package-info.java`

Để tạo tài liệu cho package, dùng file `package-info.java` trong đúng thư mục package:

```java
/// Các API ví dụ về tài liệu và thứ tự annotation.
///
/// Mỗi public declaration nên được mô tả rõ contract.
package example.docs;
```

Nếu dự án có **package annotations hợp lệ theo `@Target(ElementType.PACKAGE)`**, documentation comment của package phải ở **trước annotation đầu tiên**, rồi mới đến `package example.docs;`. Không đặt comment giữa package annotation và `package` keyword.

Không cần dùng cách legacy `package.html` cho dự án mới. File `package-info.java` có vai trò chuẩn, dễ đồng bộ với compiler/doclet và cho phép package annotations khi có.

### 6.4. `module-info.java`

Trong một **named module**:

```java
/// Module cung cấp API cho ví dụ tài liệu.
///
/// Tài liệu module được sinh cùng hệ thống JavaDoc.
module example.docs {
    exports example.docs;
}
```

Đây là **mẫu file `module-info.java`**, cần package `example.docs` tồn tại trong module khi biên dịch. Nếu có module annotations với `@Target(ElementType.MODULE)`, hãy đặt comment **trước tất cả annotations**.

**Phân biệt module và package:** hai files trên mang documentation của **hai declaration khác nhau**, dù cùng chuỗi tên ví dụ. Không lấy comment của `package-info.java` để thay thế module documentation và ngược lại.

## 7. Chương trình Java 23+ hoàn chỉnh để thực hành

Tạo một file có tên **`DocumentationPlacement23.java`** trong thư mục lab. Mẫu này chỉ dùng Java SE, không cần thư viện/framework và không sử dụng preview.

```java
/// Minh họa cách đặt Javadoc Markdown trước annotations.
///
/// Lớp có cả method được đánh dấu deprecated và một method override.
@SuppressWarnings("unused")
public final class DocumentationPlacement23 {

    /// Giá trị giới hạn mặc định.
    public static final int DEFAULT_LIMIT = 100;

    private DocumentationPlacement23() {
        // Utility class; constructor không thuộc public API.
    }

    /// Tính tổng hai số nguyên.
    ///
    /// @param left số hạng thứ nhất
    /// @param right số hạng thứ hai
    /// @return tổng của hai số
    public static int sum(int left, int right) {
        return left + right;
    }

    /// Tên phương thức cũ, chỉ giữ cho mã hiện có.
    ///
    /// @param left số hạng thứ nhất
    /// @param right số hạng thứ hai
    /// @return tổng của hai số
    /// @deprecated Dùng {@link #sum(int, int)}.
    @Deprecated(since = "23", forRemoval = false)
    public static int oldSum(int left, int right) {
        return sum(left, right);
    }

    /// Một công việc có thể chạy trên thread.
    public static final class Work implements Runnable {

        /// Khởi tạo công việc.
        public Work() {}

        /// Chạy một công việc ngắn và kết thúc.
        @Override
        public void run() {
            System.out.println("running");
        }
    }

    /// Khởi chạy ví dụ.
    ///
    /// @param args đối số dòng lệnh, không sử dụng trong ví dụ
    public static void main(String[] args) {
        System.out.println(sum(2, 3));
        new Work().run();
    }
}
```

**Điểm cần quan sát trong source:**

- Javadoc của class nằm **trước** `@SuppressWarnings`.
- Javadoc của `oldSum` nằm **trước** `@Deprecated`, đồng thời có `@deprecated` bên trong comment.
- Javadoc của `Work.run` nằm **trước** `@Override`.
- Field và method không annotations vẫn đặt comment **trước modifier**.
- Private constructor không nằm trong public API, nhưng có thể được document khi yêu cầu tài liệu nội bộ và `-private`.

### 7.1. Biên dịch, bật cảnh báo placement và sinh HTML

Trên Linux/macOS/POSIX shell:

```bash
java --version
javac --version
javadoc --version

javac --release 23 \
    -Xlint:dangling-doc-comments \
    -Werror \
    -d out \
    DocumentationPlacement23.java

javadoc -encoding UTF-8 -docencoding UTF-8 \
    -Xdoclint:all \
    -Werror \
    -d docs \
    DocumentationPlacement23.java

java -cp out DocumentationPlacement23
```

Trên Windows PowerShell, đặt options trên một dòng:

```powershell
javac --release 23 -Xlint:dangling-doc-comments -Werror -d out DocumentationPlacement23.java
javadoc -encoding UTF-8 -docencoding UTF-8 -Xdoclint:all -Werror -d docs DocumentationPlacement23.java
java -cp out DocumentationPlacement23
```

**Kỳ vọng của chương trình Java:**

```text
5
running
```

**Kỳ vọng về Javadoc:** file HTML của class xuất hiện dưới `docs/DocumentationPlacement23.html`, bao gồm mô tả type, field `DEFAULT_LIMIT`, methods `sum` và `oldSum`, nested type `Work`. Phần `oldSum` thể hiện deprecation, link tới `sum`; mô tả `run` gắn với method override.

**Vì sao dùng cả hai công cụ?** `javac -Xlint:dangling-doc-comments` kiểm **comment đặt thừa hoặc sai chỗ** gần declaration; `javadoc -Xdoclint:all` kiểm **nhóm lỗi của nội dung tài liệu**, chẳng hạn tham chiếu, tags và HTML. Hai nhóm kiểm tra bổ sung cho nhau, không thay thế nhau. Cờ `-Werror` biến warnings thành lỗi build: phù hợp một lab nghiêm ngặt nhưng project thật phải thiết kế chính sách cảnh báo trước khi bật rộng rãi.

Nếu dùng JDK mới hơn, `--release 23` vẫn có thể biên dịch **source dùng API Java 23 hoặc cũ hơn** nếu JDK đích hỗ trợ target. Class-file thông thường của Java 23 có major **67**. Nhưng compiler/runtime `javadoc` trong lệnh vẫn là **công cụ JDK đang cài**, không tự đổi thành binary JDK 23 chỉ vì `--release 23`.

### 7.2. Kiểm output HTML bằng câu hỏi cụ thể

Sau khi chạy, mở trang HTML và xác nhận:

1. Description của class không bị bỏ vì có `@SuppressWarnings`.
2. `oldSum` có mô tả, parameter docs, return docs và trạng thái deprecated.
3. `Work.run` có câu mô tả `Chạy một công việc ngắn...`.
4. Link từ `oldSum` đến `sum(int,int)` giải quyết được.
5. Những ví dụ đặt sai ở phần sau **không được đưa vào HTML như comment hợp lệ** chỉ vì Java compile thành công.

Không so HTML một cách tuyệt đối byte-for-byte khi nâng JDK: standard doclet có thể thay layout/CSS. Đo **ngữ nghĩa của tài liệu** và xem các cảnh báo `javadoc`.

## 8. Negative tests — lỗi vẫn có thể compile nhưng tài liệu thiếu

Tạo file **`BadPlacement23.java`** trong thư mục lab riêng:

```java
/// Lớp dùng để thử chẩn đoán comment đặt sai.
public final class BadPlacement23 implements Runnable {

    @Override
    /// SAI: comment nằm sau annotation.
    public void run() {
        System.out.println("done");
    }

    @Deprecated(since = "23", forRemoval = false)
    /// SAI: comment đứng sau annotation.
    public static int oldValue() {
        return 1;
    }

    public
    /// SAI: comment nằm sau modifier.
    int currentValue() {
        return 2;
    }
}
```

**Mục đích của file này là cố tình tạo warning**, không phải mã để đưa vào production. Chạy:

```bash
javac --release 23 -Xlint:dangling-doc-comments BadPlacement23.java
```

Cùng class có thể vẫn sinh được `.class`, nhưng diagnostics sẽ cho biết vị trí documentation comment **không gắn vào declaration**. Bật kiểm tra nghiêm ngặt:

```bash
javac --release 23 -Xlint:dangling-doc-comments \
    -Werror BadPlacement23.java
```

Nếu có warnings loại này, `-Werror` khiến build fail. Điều này là **mong đợi đối với negative test**, không phải blocker của JDK 23. Sau đó sinh Javadoc (không cần cờ `-Werror` để quan sát):

```bash
javadoc -d bad-docs -Xdoclint:all BadPlacement23.java
```

Nếu documentation comments không được gắn, HTML có thể thiếu các mô tả method trong ví dụ; standard doclet có thể phát cảnh báo khác tùy policy/tùy chọn của phiên bản JDK. **Đừng cố so khớp nguyên văn một câu warning** giữa các vendor/update builds; tập trung vào loại warning và việc comment có xuất hiện ở đúng API hay không.

**Sửa đúng cả ba** bằng cách di chuyển documentation comment lên trước `@Override`, `@Deprecated` hoặc `public` tương ứng, rồi chạy lại cả `javac` và `javadoc`. Đừng xóa `-Xlint:dangling-doc-comments` hoặc dùng `@SuppressWarnings("dangling-doc-comments")` chỉ để che một sai sót placement có thể sửa được.

**Chú ý:** một số patterns tạo cảnh báo khác nhau giữa bản compiler, và `-Xlint` không chứng nhận **toàn bộ chất lượng tài liệu**. Vì thế bài cần thêm kiểm tra HTML thực tế.

## 9. Chẩn đoán: phân biệt kiểm tra vị trí với kiểm tra chất lượng nội dung

Hai cơ chế thường được dùng cùng nhau nhưng **không tương đương**:

| Công cụ | Cờ | Mục tiêu chính | Không khẳng định được |
|---|---|---|---|
| `javac` | `-Xlint:dangling-doc-comments` | Cảnh báo **documentation comments thừa/đặt sai** gần declaration | Không bảo đảm nội dung dễ hiểu, link đúng hay HTML đúng |
| `javac` | `-Xlint:all` | Bật nhiều warnings của compiler, bao gồm nhóm dangling | Nhiều warning không trực tiếp liên quan Javadoc |
| `javac` | `-Werror` | Biến warnings thành lỗi compile | Không tự tìm lỗi nếu không có lint/check phù hợp |
| `javadoc` | `-Xdoclint:all` | Kiểm syntax, missing docs, HTML, references, accessibility theo doclet | Không thay compiler lint chuyên biệt cho misplaced comments |
| `javadoc` | `-Werror` | Biến warnings của Javadoc thành lỗi | Không chứng minh mô tả về nghiệp vụ đã chính xác |
| HTML output | Mở trang/snapshot kiểm tra | Xác nhận comment **thật sự xuất hiện đúng declaration** | Không tự chứng minh API hành xử như được mô tả |

**Thứ tự kiểm:** compiler lint → doclet diagnostics → HTML output → review nội dung contract. Nếu chỉ chạy `javadoc` và xem exit code 0, một misplaced comment có thể **âm thầm biến mất**. Nếu chỉ chạy `javac`, nội dung `@param` hoặc Markdown link có thể còn lỗi.

### 9.1. Một số lỗi và dấu hiệu

| Hiện tượng | Nguyên nhân thường gặp | Xác minh/sửa |
|---|---|---|
| Source có `///` nhưng HTML thiếu mô tả của method | Comment nằm sau `@Override` hoặc `public` | Chuyển lên trước annotation/modifier đầu tiên, chạy lại lint và Javadoc |
| Javadoc chỉ hiện đoạn cuối cùng | Hai nhóm `///` bị tách bởi dòng source trắng hoặc hai doc comments liên tiếp | Gom vào một nhóm bằng dòng rỗng `///` |
| `-Xlint:dangling-doc-comments` phát warning | Comment không gắn vào declaration | Xem vị trí bắt đầu declaration, đừng suppress vô cớ |
| HTML vẫn có docs dù method không viết comment | Có thể là **inherited documentation** từ method được override | Đánh giá contract của overriding method; không nhầm inherited text với custom comment đang đặt sai |
| `@deprecated` xuất hiện nhưng API không mang metadata deprecated | Thiếu `@Deprecated` annotation | Thêm annotation đúng khi thực sự deprecate; đồng bộ hướng dẫn migration |
| Comment có `@param` mà method không có parameter tương ứng | Copy docs sai signature | Sửa names/description, bật doclint và tham chiếu đúng API |
| Comment ở trong method body không hiện | Javadoc tài liệu declaration, không mô tả local statement | Chuyển nội dung public API ra comment trước declaration; dùng `//` cho logic implementation |
| `/** ... */` thành `/* ... */` | Thiếu một dấu sao, đổi thành comment thường | Dùng đúng syntax hoặc `///` hợp lệ |
| Javadoc class chưa hiện trong HTML | Class không public/protected hoặc command/visibility filter không chọn | Kiểm access level và doclet options, không vội sửa comment |
| Markdown `///` không được nhận | `javadoc` từ JDK cũ hơn 23 hoặc cấu hình tắt line-doc-comments | Xác nhận `javadoc --version` và options, dùng runtime được hỗ trợ |
| Compiler báo duplicate/missing declarations | Ví dụ đã dán ở vị trí Java không hợp lệ | Kiểm cấu trúc source riêng, không cho rằng mọi lỗi là do Javadoc |
| Gradle/Maven compile PASS nhưng docs sai | Build chỉ compile, task Javadoc không được chạy | Chạy task docs với đúng JDK/doclint và kiểm HTML |

### 9.2. Vì sao nội dung override cần kiểm đặc biệt?

Javadoc có cơ chế **kế thừa tài liệu** cho overriding methods. Vì thế một `run()` thiếu comment có thể hiển thị text có sẵn từ interface hoặc superclass, khiến việc review bằng mắt thoáng qua tưởng method đã được document. Với một method thực sự thay đổi tiền điều kiện hay chính sách lỗi (nếu type contract cho phép), phải viết **contract ở đúng vị trí** và kiểm nội dung riêng.

Không nên tạo một bản sao y nguyên mô tả của superclass nếu thật sự không có gì khác. Khi cần, có thể dùng `{@inheritDoc}` hoặc cơ chế kế thừa được Javadoc hỗ trợ. Nhưng một comment `///` đặt **giữa `@Override` và `public`** không phải cách tạo bổ sung/inheritance hợp lệ.

### 9.3. `@SuppressWarnings("dangling-doc-comments")` chỉ là ngoại lệ có lý do

Oracle JDK cho phép `@SuppressWarnings("dangling-doc-comments")` trên một enclosing declaration phù hợp để giảm compiler warnings. **Không dùng nó làm giải pháp mặc định**: warning thường chỉ ra một documentation comment bị bỏ quên, gây giảm chất lượng API docs. Nếu một generator hoặc fixture cố ý dùng dangling comments để test, giới hạn suppression trong fixture, có giải thích và giữ lint cho code sản xuất.

## 10. Cách thay đổi annotation mà không làm mất Javadoc

### 10.1. Thêm annotation mới lên method đã có docs

Trước:

```java
/// Trả về tên hiển thị.
///
/// @return chuỗi tên
public String displayName() {
    return "demo";
}
```

**Đúng sau khi thêm annotation:**

```java
/// Trả về tên hiển thị.
///
/// @return chuỗi tên
@Override
public String displayName() {
    return "demo";
}
```

Mẫu có `@Override` này giả định method **thực sự override** một method ở supertype. Nếu không override, compiler sẽ báo lỗi độc lập với Javadoc. **Không** tự áp dụng annotation chỉ để giống ví dụ khi code không có quan hệ kế thừa phù hợp.

**Sai sau khi refactor:**

```java
@Override
/// Trả về tên hiển thị nhưng sẽ bị bỏ qua.
public String displayName() {
    return "demo";
}
```

Một IDE action “Add annotation” hoặc code generation tool phải giữ Javadoc nằm phía trên **toàn bộ declaration**. Trong code review, kiểm **diff có hiển thị vị trí comments**, không chỉ nhìn dòng annotation mới xuất hiện.

### 10.2. Reorder annotations

Trước:

```java
/// Mô tả contract.
@Deprecated
@SuppressWarnings("unused")
public void oldMethod() {}
```

Sau đổi thứ tự có chủ đích, comment vẫn cần ở trên:

```java
/// Mô tả contract.
@SuppressWarnings("unused")
@Deprecated
public void oldMethod() {}
```

Ví dụ chỉ minh họa **placement**. Khi đánh dấu API `@Deprecated` thật, nên có `@deprecated` trong Javadoc với hướng dẫn thay thế. Cần cân nhắc quy ước annotation order, nhưng **không dùng thứ tự annotations để giải thích việc Javadoc không nhận comment**: lỗi xảy ra khi comment lọt vào giữa các thành phần của declaration.

### 10.3. Thêm annotation trên field và constructor

Khi code generation thêm `@Inject` hoặc `@NotNull` vào constructor hoặc field, hãy giữ comment nguyên ở trên. Nếu annotation chỉ hợp lệ trên parameter (ví dụ một số validation constraints có `@Target(PARAMETER)`), nó **không phải annotation của declaration cấp method**, mà thuộc phần **parameter list**; không cần di chuyển Javadoc giữa các parameters.

Phân biệt:

```java
/// Cấp phát tài nguyên.
///
/// @param count số lượng tài nguyên
public Resource23(int count) {
    this.count = count;
}
```

Nếu code thực tế là `public Resource23(@Positive int count)`, annotation `@Positive` thuộc **parameter declaration**, không phải phần bắt đầu constructor. Documentation comment của constructor vẫn phải nằm **trước `public Resource23`**; `@param count` bên trong comment mô tả parameter.

Cả `Resource23` và `@Positive` chỉ là **ví dụ về cấu trúc**; class/resource và annotation validation phải được định nghĩa/nhập từ dependency tương ứng trước khi compile một chương trình thực.

## 11. Đánh giá package và module documentation

Ngoài class/method, một codebase hiện đại có thể dùng `package-info.java` và `module-info.java`. Những files này không phải nơi “chỉ viết comment”; chúng thực sự chứa **declaration** và có thể mang annotations.

| File | Document cái gì? | Đặt comment ở đâu? |
|---|---|---|
| `package-info.java` | Contract API ở cấp package, hướng dẫn chung và package annotations | Trước package annotations (nếu có), trước `package name;` |
| `module-info.java` | Contract module, exports/requires/provides/uses | Trước module annotations (nếu có), trước `module name { ... }` |
| `Class.java` | Contract type và các members | Trước mọi annotations/modifiers của từng declaration |

**Ví dụ package annotation dưới đây là sơ đồ vị trí** (không tự compile nếu chưa định nghĩa `@PackageMarker` với target PACKAGE):

```java
/// Package chứa các hợp đồng public.
@PackageMarker
package example.docs;
```

**Không làm thế này:**

```java
@PackageMarker
/// Đặt sau annotation của package là quá muộn.
package example.docs;
```

**Ví dụ module có annotation custom cũng tương tự**: document trước annotation, rồi đến `module ...`. Đừng dùng `@SuppressWarnings` trên module nếu annotation target của phiên bản Java không cho phép; kiểm `@Target` của annotation thay vì giả định.

**Không nhầm với module source comment:**

```java
module example.docs {
    // Ghi chú triển khai cho maintainer.
    exports example.docs;
}
```

Dòng `//` trong thân module chỉ là comment thường cho nguồn, **không phải** description của module. Tài liệu module phải được đặt trước module declaration (hoặc trong các tài liệu bổ trợ được Javadoc hỗ trợ), không ở sau `module` keyword.

## 12. Kiểm soát trong IDE, build tools và CI

### 12.1. Những thao tác IDE dễ gây hồi quy

- **Generate/Override Methods:** IDE tạo method kèm `@Override`; khi bổ sung Javadoc, đặt comment trước `@Override` chứ không chỉ trước `public`.
- **Add/Remove Annotation:** refactor thêm `@Deprecated`/`@SuppressWarnings`/annotations framework, giữ comment phía trên annotation đầu tiên.
- **Convert comment style:** đổi `/** ... */` sang `///` không được cắt chuỗi hay di chuyển comment xuống bên dưới modifier.
- **Format/Rearrange Code:** các dòng `///` phải liên tục; formatter không được biến một comment thành hai nhóm bằng dòng source trống.
- **Copy/paste generated method:** tạo một documentation comment riêng cho mỗi declaration, không để nhiều comments đứng liên tiếp trước một method.
- **Move method giữa interfaces/classes:** nếu chuyển đổi visibility/override contract, cập nhật `@param`, `@return`, `@throws` và link trong Javadoc.

### 12.2. CI tối thiểu cho source sử dụng Java 23+ Markdown Javadoc

Ví dụ pipeline logic:

```text
Checkout commit, pin JDK vendor/build còn được hỗ trợ
                      |
                      v
Kiểm javac và javadoc thực (không chỉ JAVA_HOME)
                      |
                      v
Compile với -Xlint:dangling-doc-comments
                      |
                      v
Fail warnings theo policy (-Werror khi phù hợp)
                      |
                      v
Chạy Javadoc -Xdoclint:all
                      |
                      v
Kiểm HTML summary, members, links, annotations
                      |
                      v
So sánh mẫu API docs + chấp nhận review
```

Ví dụ POSIX shell với file Java ở mục 7:

```bash
javac --release 23 -Xlint:dangling-doc-comments \
      -Werror -d out DocumentationPlacement23.java

javadoc -encoding UTF-8 -docencoding UTF-8 \
        -Xdoclint:all -Werror \
        -d docs DocumentationPlacement23.java
```

Với Gradle/Maven, cần chạy **cả compilation** (với compiler lint) và **Javadoc task/plugin**; đừng xem `mvn compile` hoặc `gradle classes` là đủ bằng chứng rằng API docs được sinh đúng.

**JDK nào thực sự chạy công cụ?** `--release 23` chỉ chọn ngôn ngữ/API/class target của compiler, không bắt JVM chạy tool tự chuyển về 23. Trên JDK 25/27 được vendor hỗ trợ, Javadoc Markdown vẫn hoạt động; dùng toolchain/plugin hỗ trợ đúng JDK và ghi rõ `javac --version`/`javadoc --version`.

### 12.3. Scope và tiêu chí của doclint

`-Xdoclint:all` có thể báo các vấn đề như thiếu docs hoặc link invalid cho API được chọn, và `-Werror` biến warnings thành build failure. Với một dự án kế thừa nhiều API thiếu tài liệu, nên **thiết kế lộ trình cải thiện theo module** thay vì tắt hẳn kiểm tra.

Khi nâng JDK, output HTML của standard doclet có thể đổi layout. Để test ổn định, so **văn bản mô tả của member, liên kết, trạng thái deprecation, tên/mục @param** và những phần tử ngữ nghĩa, không so một HTML file byte-by-byte. Đặt tên output folder riêng cho mỗi CI run để tránh dùng nhầm HTML cũ.

### 12.4. Generated source và annotation processors

Từ JDK 23, `javac` thay đổi chính sách mặc định **không tự khám phá/chạy annotation processors trên classpath** khi không yêu cầu rõ. Với Lombok, MapStruct, Dagger hoặc processors tạo source/docs, cần cấu hình processor path/plugin phù hợp và chạy **clean build**.

Đây là vấn đề **khác với placement**. Một processor không chạy có thể làm thiếu declaration/generated API hoàn toàn; một Javadoc comment đặt sai có thể khiến declaration vẫn tồn tại nhưng **thiếu mô tả**. CI phải chẩn đoán hai lỗi bằng cách kiểm generated sources, compiler warnings và HTML docs, không gộp thành lỗi Javadoc Markdown.

## 13. Bài tập áp dụng và đáp án giải thích

Hãy làm độc lập trước khi xem đáp án. Với các câu hỏi về Java source, **không tự khẳng định đã chạy** nếu bạn chưa có JDK phù hợp. Trong môi trường lab, dùng một JDK 23 hoặc JDK mới hơn còn được hỗ trợ và ghi rõ phiên bản.

### Bài 1 — Chọn đúng vị trí với annotation đầu tiên

Cho:

```java
@Deprecated
/// Mô tả quá muộn?
public class Api23 {}
```

**Câu hỏi:** comment này có được Javadoc gắn với class không? Hãy sửa.

**Đáp án:** không theo quy tắc Javadoc, vì khai báo bắt đầu từ `@Deprecated`. Sửa:

```java
/// Mô tả API công khai.
@Deprecated(since = "23", forRemoval = false)
public class Api23 {}
```

Nếu đây là API deprecated thật, nên kèm lời giải thích thay thế bằng Javadoc tag `@deprecated` trong cùng comment, để người đọc biết đường migration.

### Bài 2 — Modifier nằm trước comment

```java
public final class Example23 {
    public static
    /// Tính tổng.
    int sum(int a, int b) {
        return a + b;
    }
}
```

**Đáp án:** comment nằm **sau các modifiers** `public static`, nên không ở vị trí documentation comment của method. Chuyển lên trên `public static` và thêm `@param a`, `@param b`, `@return` để hoàn chỉnh contract. Phép thử: chạy `javac -Xlint:dangling-doc-comments`, sau đó đọc Javadoc HTML.

### Bài 3 — Hai annotations

```java
@Deprecated
/// Comment đang nằm giữa hai annotations.
@SuppressWarnings("unused")
public void old() {}
```

**Đáp án:** đặt comment trước `@Deprecated`. Không cần đổi thứ tự annotations để sửa association. Ngoài ra, với `@Deprecated` nên bổ sung `@deprecated` Javadoc tag có đường thay thế khi phù hợp.

### Bài 4 — Phân biệt Javadoc tags với Java annotations

Trong mẫu:

```java
/// Xử lý một số nguyên.
///
/// @param value giá trị đầu vào
/// @return giá trị đã tăng
@Override
public int process(int value) {
    return value + 1;
}
```

Hãy phân loại `@param`, `@return` và `@Override`.

**Đáp án:** hai tag đầu là **Javadoc block tags nằm trong comment**; `@Override` là **Java annotation thuộc method declaration**. Comment đang đặt đúng **vị trí**; tuy nhiên method chỉ compile nếu thực sự override một method ở supertype. Việc gắn comment đúng không miễn kiểm tra tính hợp lệ của `@Override`.

### Bài 5 — Tài liệu class là A hay B?

```java
/// Giới thiệu A.

/// Giới thiệu B.
public class Description23 {}
```

**Đáp án:** hai nhóm `///` bị tách bởi một dòng source hoàn toàn rỗng. Theo quy tắc **một documentation comment mỗi declaration**, chỉ B gần khai báo hơn được dùng. Để giữ cả A và B, thay dòng trắng thành một dòng `///`.

### Bài 6 — Tạo record có metadata

Viết record `Order23(long id, String title)`, có annotation `@SuppressWarnings("unused")` ở type, với Javadoc Markdown mô tả hai components.

**Một lời giải:**

```java
/// Bản ghi mô tả một đơn hàng.
///
/// @param id định danh đơn hàng
/// @param title tên hiển thị
@SuppressWarnings("unused")
public record Order23(long id, String title) {}
```

Lời giải đặt Javadoc **trước annotation** và dùng `@param` để document components. Đặt file tên `Order23.java`; test bằng `javadoc -Xdoclint:all` trên target JDK.

### Bài 7 — Package annotation

Bạn có `@MyPackageMarker` do tổ chức định nghĩa với `@Target(ElementType.PACKAGE)`. Đâu là thứ tự hợp lệ trong `package-info.java`?

**Đáp án:**

```java
/// Hợp đồng API ở cấp package.
@MyPackageMarker
package org.example.docs;
```

**Không** đặt documentation comment giữa annotation và `package` keyword. Ví dụ này yêu cầu `@MyPackageMarker` được định nghĩa/nhập hợp lệ; mục đích là **placement**, không phải cung cấp sẵn framework.

### Bài 8 — Kiểm tài liệu inherited

Một method override có HTML documentation mặc dù source method không có comment hợp lệ.

**Đáp án:** có thể do Javadoc **kế thừa nội dung từ supertype**. Không được dựa vào việc thấy một paragraph nào đó để khẳng định comment đặt sau `@Override` đã được nhận. Hãy kiểm tài liệu và test description cụ thể của method, đồng thời chạy `-Xlint:dangling-doc-comments`.

### Bài 9 — Chọn hai công cụ kiểm tra

Một dự án dùng `javadoc -Xdoclint:all` nhưng code review phát hiện `///` nằm sau annotation. Nên thêm công cụ nào?

**Đáp án:** bật `javac -Xlint:dangling-doc-comments` trên compilation task; khi phù hợp dùng `-Werror` để fail PR có warnings. **Giữ** `-Xdoclint:all` vì nó giải quyết nhóm chất lượng nội dung khác, và vẫn cần kiểm output HTML.

### Bài 10 — Sửa code sau khi IDE thêm annotation

Ban đầu có:

```java
/// Đọc thông tin kết nối.
public String getConnectionInfo() {
    return "ok";
}
```

Một code action thêm `@Deprecated` thành:

```java
@Deprecated
/// Đọc thông tin kết nối.
public String getConnectionInfo() {
    return "ok";
}
```

**Đáp án:** di chuyển comment lên **trước `@Deprecated`**. Sau đó cân nhắc có cần thêm `@deprecated` và liên kết tới API thay thế, vì annotation đánh dấu deprecated nhưng bản mô tả chưa giúp người dùng chuyển đổi.

### Bài 11 — Giữ mọi mô tả trong cùng một comment

Chọn cách sửa khi người học thêm một `/** ... */` mới ở giữa `///` và class đã được document.

**Đáp án:** gom nội dung vào **một** comment (chọn Markdown hoặc traditional). Hai comments không được nối tự động; chỉ comment gần declaration nhất được Javadoc sử dụng.

### Bài 12 — Thực hành kiểm chứng end-to-end

Chạy trên mã `DocumentationPlacement23.java` và một bản cố ý sai `BadPlacement23.java`:

1. Ghi `javac --version`, `javadoc --version`.
2. Với file đúng, chạy `javac --release 23 -Xlint:dangling-doc-comments -Werror`.
3. Với file sai, chạy `javac --release 23 -Xlint:dangling-doc-comments`, ghi cảnh báo.
4. Sửa ba comments đặt sai, chạy lại compile.
5. Chạy `javadoc -Xdoclint:all -d docs`.
6. Mở HTML và kiểm `oldSum`, `sum`, `run` và mô tả class.
7. Tóm tắt **nguyên nhân** và **sửa chữa**; đừng chỉ chụp output “build success”.

**Đạt yêu cầu** khi chứng minh được comment đúng thực sự nằm trong tài liệu, comments sai bị cảnh báo/không hiển thị như mong đợi, và bạn giải thích được hai loại lint.

## 14. Ma trận đánh giá chất lượng tài liệu trong một dự án thật

Có thể dùng checklist nghiệm thu sau khi nâng compiler, framework hoặc chuyển từ Javadoc truyền thống sang Markdown `///`.

| Tiêu chí | Bằng chứng | Rủi ro nếu bỏ qua |
|---|---|---|
| JDK/doclet phù hợp | Full JDK vendor/build; `javac`/`javadoc --version` | `///` không được nhận nếu toolchain quá cũ |
| Vị trí comment | Không có dangling warnings; review source | Documentation bị bỏ qua |
| Tính liên tục | `///` các dòng liên tiếp, `///` rỗng khi cần | Tách nhóm, mất một phần mô tả |
| Một comment/declaration | Không có hai doc comments gần một declaration | Chỉ comment cuối được chọn |
| Annotation và modifiers | Documentation đứng trước annotation/modifier đầu tiên | Comment ở giữa declaration |
| Contract đầy đủ | `@param`, `@return`, `@throws` phù hợp signature | Người dùng hiểu sai API |
| Deprecation | `@Deprecated` và thông tin `@deprecated` đồng bộ | API cũ không có hướng migration |
| Override/inheritance | Mô tả method override đúng, không dựa nhầm inherited text | HTML có text nhưng không đúng hành vi mới |
| Package/module | `package-info.java`, `module-info.java` đúng vị trí | Mất API-level overview |
| Code samples | Javadoc Markdown/fences và HTML hiển thị đúng | Ví dụ sai hoặc không đọc được |
| Links | `{@link ...}`, references trong HTML resolve | Broken links |
| CI | Compilation lint + doclint + HTML semantic checks | PR pass compile nhưng docs bị thiếu |
| Tooling | Formatter/IDE code actions không chèn `///` giữa annotations | Hồi quy lặp lại |
| Bảo mật | Không đưa secrets vào public API comments | Rò thông tin qua trang docs công khai |

### 14.1. Vì sao code generator cũng cần quy tắc này?

Một số hệ thống sinh Java source rồi sinh tiếp API docs. Nếu generator đặt `///` **sau** generated annotations, source có thể vẫn compile, nhưng Javadoc của generated types/methods sẽ thiếu. Do đó:

- Generate **documentation comment trước toàn bộ annotations và modifiers**.
- Dùng snapshot/source tests cho generator để giữ đúng order.
- Trên output đã sinh, chạy `-Xlint:dangling-doc-comments` và `javadoc` như với code tự viết.
- Không dùng `@SuppressWarnings` để vô hiệu lint hàng loạt trên generated code khi có thể sửa generator.
- Khi annotation processor thay đổi version/JDK, chạy **clean build** để tránh stale generated source che lỗi placement.

### 14.2. Review template ngắn

```text
[ ] Documentation comment đứng trước annotation/modifier đầu tiên
[ ] Không có dangling comments / comment bị ngắt nhóm
[ ] Javadoc tags phù hợp Java signature
[ ] @Deprecated và @deprecated đồng bộ khi API deprecated
[ ] Javadoc compile/doclint pass trên JDK target
[ ] HTML của public API có mô tả đúng và link hợp lệ
[ ] IDE/code generator không di chuyển comments sau annotation
```

Reviewer có thể dùng mẫu này trong pull request. Một checklist chỉ có giá trị khi CI hoặc kiểm bằng mắt cung cấp **bằng chứng thực tế**; không tự đánh dấu đạt chỉ vì `javac` đã compile.

## 15. Checklist ghi nhớ

- [ ] Biết Javadoc Markdown `///` là tính năng **chuẩn từ Java 23** theo JEP 467, còn hiệu lực trên JDK mới.
- [ ] Biết comment hợp lệ phải **trước phần bắt đầu của declaration**, không chỉ trước tên method.
- [ ] Biết annotation đầu tiên, modifier đầu tiên hoặc từ khóa/type-name có thể là điểm bắt đầu declaration.
- [ ] Đặt `///`/`/** ... */` **trước** `@Override`, `@Deprecated`, `@SuppressWarnings`, framework annotations khi có.
- [ ] Không để comment nằm giữa hai annotations hoặc giữa modifier và type/name.
- [ ] Hiểu Java annotations khác với Javadoc `@param`, `@return`, `@throws`, `@deprecated`.
- [ ] Hiểu chỉ có **một documentation comment được dùng** cho mỗi declaration.
- [ ] Không mong hai Javadoc comments đứng gần nhau được tự động ghép; dòng `///` nối phần Markdown còn dòng source trống có thể tách nhóm.
- [ ] Biết comments trong method body không tạo mô tả API declaration.
- [ ] Biết `package-info.java` và `module-info.java` cũng cần comment trước annotations/declaration.
- [ ] Đặt `@Deprecated` và `@deprecated` có chủ đích, có hướng thay API cũ khi cần.
- [ ] Biết tài liệu override có thể được kế thừa; không nhầm inherited text với comment mới.
- [ ] Biết sử dụng `javac -Xlint:dangling-doc-comments` và `-Werror` khi policy yêu cầu.
- [ ] Biết `javadoc -Xdoclint:all` giải quyết nhóm lỗi khác compiler lint.
- [ ] Không tự tin chỉ với compiler success: đã mở HTML và kiểm descriptions/links.
- [ ] Có tests cho code generator và formatter khi chúng chèn/di chuyển annotations.
- [ ] Không dùng suppressions để giấu hàng loạt dangling comments.
- [ ] Ưu tiên JDK còn được vendor hỗ trợ trong production, kiểm compatibility khi nâng JDK.

## 16. Tài liệu chính thức và còn được áp dụng

1. [Oracle — JavaDoc Documentation Comment Specification (JDK 23)](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html) — **Documentation Comments**, vị trí comment trước annotation/modifier/keyword, nhiều comments chỉ lấy cái gần nhất, Markdown từ Java 23.
2. [Oracle — The `javadoc` Command (JDK 23)](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html) — quy tắc association và cách dùng `javac -Xlint:dangling-doc-comments`; `-Xdoclint:all`, `-Werror`.
3. [Oracle — The `javac` Command (JDK 23)](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `-Xlint:dangling-doc-comments`, `-Xlint:all` và `-Werror`.
4. [Oracle — JDK 27 Javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html) — xác nhận comment vẫn phải đứng trước phần bắt đầu declaration và lint tương ứng trên JDK hiện đại.
5. [Oracle — JDK 27 Doc Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html) — quy tắc hiện hành của standard doclet.
6. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — bổ sung cú pháp `///` vào JDK 23; không phải preview, không thay association rule.
7. [Oracle — Markdown in Documentation Comments (JDK 24)](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html) — hướng dẫn `///`, liên tục nhiều dòng, links, CommonMark và tags.
8. [Oracle — jdk.compiler module summary (JDK 23)](https://docs.oracle.com/en/java/javase/23/docs/api/jdk.compiler/module-summary.html) — nhóm warnings `dangling-doc-comments` và khả năng suppress khi thực sự cần.
9. [Java Language Specification — Annotations (JDK 23)](https://docs.oracle.com/javase/specs/jls/se23/html/jls-9.html) — annotation declaration, `@Target`, `@Deprecated` và `@Override` semantics.
10. [Oracle — `java.lang.Deprecated` API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/Deprecated.html) — metadata cho deprecated declaration, khác với Javadoc text mô tả.
11. [Oracle — JavaDoc Standard Doclet Guide (JDK 24)](https://docs.oracle.com/en/java/javase/24/javadoc/) — hướng dẫn sinh tài liệu và định dạng output.
12. [Oracle — Java 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — mốc phát hành Javadoc Markdown và các thay đổi có thể ảnh hưởng toolchain/annotation processing.

**Tóm tắt cách làm:** Đặt `///` **trước annotation đầu tiên hoặc modifier đầu tiên**, giữ một documentation comment cho mỗi declaration, bật `-Xlint:dangling-doc-comments` và `-Xdoclint:all`, rồi kiểm trang HTML do Javadoc tạo. Đó là cách bảo vệ chất lượng tài liệu khi nâng JDK và thay đổi framework/codegen.
