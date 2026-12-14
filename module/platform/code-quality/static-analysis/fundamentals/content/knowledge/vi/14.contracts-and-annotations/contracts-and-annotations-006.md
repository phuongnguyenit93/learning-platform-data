# Phân biệt annotation được công cụ hỗ trợ và annotation chỉ mang tính tài liệu

## Mục tiêu học tập

Trong mã nguồn Java, một annotation như `@Nullable`, `@NonNull`, `@NotNull`, `@Contract` hay `@Owning` trông giống một tuyên bố chính thức về hành vi chương trình. Nhưng **annotation xuất hiện trong file `.java` không đồng nghĩa hợp đồng đã được kiểm tra, thực thi hoặc chứng minh**. Có annotation được trình biên dịch hiểu trực tiếp, có annotation được một công cụ phân tích tĩnh cụ thể đọc, có annotation được framework xử lý khi chạy, và có annotation **chỉ là thông tin mô tả** nếu không có bộ xử lý phù hợp.

Bài học thuộc chương **Hợp đồng và annotation** trong học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, nhằm giúp người học hiểu các giới hạn của phân tích tĩnh mã nguồn và bytecode Java, đọc đúng cảnh báo, nhận diện false positive/false negative và cấu hình công cụ trong IDE, build, CI.

Sau bài này, bạn có thể:

- Phân biệt **annotation metadata**, **hợp đồng được tuyên bố**, **công cụ nhận diện** và **bảo đảm được thực thi/kiểm chứng**.
- Nhận biết các cơ chế xử lý khác nhau: `javac`, annotation processor, static analyzer, framework runtime, reflection và kiểm tra viết tay.
- Giải thích tác dụng của `@Target` và `@Retention(SOURCE/CLASS/RUNTIME)`, cùng những điều chúng **không bảo đảm**.
- Đánh giá ví dụ nullness, ownership, API contract, validation và suppression mà không mặc định mọi annotation đều được hỗ trợ.
- Kiểm tra một annotation có thực sự ảnh hưởng kết quả phân tích trong **đúng phiên bản, đúng cấu hình, đúng module và đúng giai đoạn build** hay không.
- Viết lại kết luận “đã có annotation nên code an toàn” thành một tuyên bố cụ thể, có phạm vi và bằng chứng.

## 1. Bốn câu hỏi phải tách rời khi đọc annotation

Xét mã:

```java
// Giả sử @NonNull là annotation được import từ một thư viện.
@NonNull
String displayName() {
    return null;
}
```

Chỉ nhìn đoạn mã này, ta **chưa thể kết luận** compiler sẽ báo lỗi, JVM sẽ ngăn `return null` hoặc static analyzer sẽ phát hiện sai hợp đồng. Cần trả lời bốn câu hỏi:

1. **Annotation nào?** `@NonNull` đến từ package và phiên bản thư viện nào? Nhiều hệ sinh thái có annotation cùng tên nhưng không hoàn toàn cùng semantics.
2. **Ai đọc nó?** `javac`, plugin IDE, Checker Framework, NullAway, một rule SonarJava, runtime framework hay mã dùng reflection?
3. **Cơ chế hoạt động?** Công cụ kiểm tra tĩnh khi biên dịch, chèn mã kiểm tra null, gọi validator ở runtime hay chỉ hiển thị thông tin?
4. **Kết quả có bảo đảm gì?** Cảnh báo tiềm năng, lỗi biên dịch, ngoại lệ runtime, hay chỉ là một tuyên bố chưa xác nhận?

**Một annotation được “hỗ trợ” không có nghĩa tất cả mục đích sử dụng của annotation đều được kiểm chứng**. Ví dụ, một bộ kiểm tra có thể dùng `@NonNull` để cảnh báo người gọi khi truyền giá trị có thể `null`, nhưng không phân tích đầy đủ phần thân của thư viện bên ngoài. Khi đó hợp đồng return non-null có thể chỉ được **tin như giả định**.

### 1.1. Từ dòng mã tới bảo đảm

```mermaid
flowchart TD
    A["Annotation trong source hoặc class file"] --> B{"Có thành phần xử lý phù hợp?"}
    B -->|"Không"| C["Chỉ còn metadata/tài liệu theo phạm vi lưu trữ"]
    B -->|"Có"| D{"Thành phần nào?"}
    D --> E["javac: quy tắc ngôn ngữ"]
    D --> F["Static analyzer: suy luận/cảnh báo"]
    D --> G["Annotation processor: tạo mã hoặc báo lỗi"]
    D --> H["Runtime framework/validation: xử lý khi được kích hoạt"]
    E --> I["Bảo đảm phụ thuộc quy tắc javac"]
    F --> J["Bảo đảm phụ thuộc rule, mô hình và cấu hình"]
    G --> K["Phụ thuộc processor và output"]
    H --> L["Phụ thuộc entrypoint, framework và đường runtime"]
```

Sơ đồ cho thấy vì sao phải kiểm tra cả **bộ xử lý** lẫn **ngữ nghĩa thực thi** trước khi gọi một annotation là “đã được enforce”.

## 2. Annotation là metadata, không phải phép kiểm tra tự động

Về mặt cú pháp, annotation Java là metadata gắn với phần tử chương trình hoặc kiểu sử dụng. Java cho phép định nghĩa annotation bằng từ khóa `@interface`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@interface NonNullDoc {
    String reason() default "Không chấp nhận null theo hợp đồng API";
}
```

Annotation vừa tạo **chỉ chứa thông tin**. Nó không tự chèn lệnh `Objects.requireNonNull`, không thêm kiểm tra runtime và không khiến `javac` tự hiểu ý nghĩa “không được null”.

Ta có thể viết:

```java
static int length(@NonNullDoc String text) {
    return text.length();
}

static void demo() {
    length(null); // Java vẫn cho phép gọi như vậy nếu không có checker khác.
}
```

Nếu gọi `demo()`, thao tác dereference `text.length()` sẽ ném `NullPointerException`. Chính `@NonNullDoc` **không ngăn được** lời gọi. Một analyzer được viết riêng để đọc `@NonNullDoc` có thể cảnh báo, nhưng **chúng ta chưa cấu hình analyzer đó**.

### 2.1. Annotation chỉ mang tính tài liệu trong phạm vi nào?

Cụm từ “chỉ mang tính tài liệu” ở đây nghĩa là **không có thành phần đang sử dụng được cấu hình để biến metadata đó thành kiểm tra, sinh mã hoặc hành vi runtime**. Nó không bắt buộc annotation phải có retention `SOURCE` hoặc có tên `Doc`.

Một annotation `RUNTIME` vẫn có thể chỉ mang tính tài liệu nếu không có đoạn mã nào dùng reflection để đọc và xử lý. Ngược lại, một annotation `SOURCE` có thể được một công cụ source analysis hoặc annotation processor xử lý rất nghiêm ngặt **trước khi biên dịch xong**.

### 2.2. Vì sao tên annotation chưa đủ?

`@NotNull` và `@NonNull` xuất hiện trong nhiều thư viện với mục tiêu khác nhau. Ví dụ các hệ sinh thái có thể gặp gồm:

- JSpecify: nullness/type-use annotations như `org.jspecify.annotations.Nullable`, `NonNull`, `NullMarked`.
- Checker Framework: type qualifiers và các checker theo hệ kiểu, chẳng hạn `org.checkerframework.checker.nullness.qual.Nullable` và `NonNull`.
- JetBrains annotations: thông tin cho phân tích trong IDE và công cụ tương thích, chẳng hạn `org.jetbrains.annotations.Nullable` và `NotNull`.
- Jakarta Bean Validation: `jakarta.validation.constraints.NotNull`, một **ràng buộc validation** được xử lý khi cơ chế validation chạy.
- Một số thư viện/processor khác: Lombok `lombok.NonNull`, hoặc các annotation tương thích với những công cụ riêng.

**Không đồng nhất semantics, thời điểm xử lý hoặc hiệu ứng sinh mã** chỉ vì tên chúng có vẻ tương đương. Khi viết tài liệu hoặc điều tra một cảnh báo, hãy ghi **tên đầy đủ có package** và xem phiên bản cũng như cơ chế hỗ trợ thực tế.

## 3. `@Target` và `@Retention` quyết định những gì?

Hai meta-annotation quan trọng:

- `@Target` giới hạn **vị trí cú pháp** có thể gắn annotation.
- `@Retention` quyết định **annotation được giữ tới giai đoạn nào**.

Cả hai **không tự định nghĩa quy tắc kiểm tra nghiệp vụ**.

### 3.1. Ba retention policy

| Retention | Tồn tại ở đâu theo ý nghĩa chính? | Ai có thể sử dụng? | Điều không nên suy ra |
| --- | --- | --- | --- |
| `SOURCE` | Trong nguồn; không được giữ trong file `.class` theo cơ chế chuẩn | Source analyzer, annotation processor trong quá trình biên dịch | “Không lưu vào bytecode” **không** nghĩa “không thể kiểm tra tĩnh” |
| `CLASS` | Lưu trong class file, không bắt buộc có sẵn qua core reflection ở runtime | Bytecode analyzer, công cụ đọc class file | Không phải vì được lưu mà JVM tự enforce |
| `RUNTIME` | Lưu trong class file và khả dụng với reflection phù hợp | Runtime framework, reflection, nhiều analyzer khác | Không đồng nghĩa annotation tự chạy khi phương thức được gọi |

`RUNTIME` mô tả **khả năng truy xuất metadata**, không phải yêu cầu JVM tự kiểm tra giá trị. Một framework chỉ thực thi ràng buộc khi đường xử lý của framework được kích hoạt.

### 3.2. Target quan trọng với mô hình type-use

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.CLASS)
@interface TypeHint {
}
```

Một `TYPE_USE` annotation có thể xuất hiện ở **vị trí sử dụng kiểu** như thành phần kiểu của generic hoặc phần tử mảng, ví dụ:

```java
List<@TypeHint String> names;
```

Điều này khác với annotation gắn trên **khai báo** phương thức, trường hoặc tham số. Khi phân tích nullness của `List`, sự khác biệt rất quan trọng:

- Danh sách itself có thể khác `null` nhưng **phần tử** vẫn có thể `null`.
- Có thể phân biệt “nullable container” và “container chứa nullable elements”.
- Nếu công cụ chỉ đọc annotation tại khai báo mà bỏ qua type-use annotation bên trong generic, kết luận có thể mất thông tin.

Ví dụ là cú pháp minh họa; cần import `List` và sử dụng annotation như định nghĩa ở trên trong cùng project để biên dịch.

### 3.3. Không nhầm annotation retention với JavaDoc

JavaDoc và comment có thể giải thích quy ước API nhưng không cung cấp một hợp đồng có cấu trúc mà mọi analyzer tự động hiểu. Một `@Nullable` annotation đúng package nhưng **không được tool hỗ trợ** cũng có thể đóng vai trò tương tự tài liệu đối với pipeline hiện tại.

Ngược lại, một JavaDoc được công cụ tùy biến phân tích có thể ảnh hưởng kiểm tra, nhưng đó là **khả năng của công cụ**, không phải quy tắc chung của Java.

## 4. Có ít nhất bốn cơ chế thực thi khác nhau

| Cơ chế | Ví dụ | Khi nào tác động? | Có thực thi kiểm tra null runtime mặc định? |
| --- | --- | --- | --- |
| **Quy tắc Java compiler** | `@Override`, `@FunctionalInterface` | Khi `javac` kiểm tra mã | Không |
| **Annotation processor/biến đổi mã** | Processor tự viết; một số annotation của Lombok | Khi xử lý mã/biên dịch, phụ thuộc build | Chỉ khi processor thực sự tạo/đổi mã có kiểm tra |
| **Static analyzer** | Checker Framework, NullAway hoặc rule nullness được cấu hình | Lúc phân tích source/bytecode trong IDE/build/CI | Thường không, vì kết quả là cảnh báo/lỗi phân tích |
| **Runtime framework / reflection** | Jakarta Bean Validation, framework xử lý metadata | Khi luồng runtime gọi cơ chế xử lý | Có thể, trong đúng đường được kích hoạt |

Hai lớp dễ bị nhầm nhất là **static analysis** và **runtime validation**:

- Static analyzer có thể cảnh báo trước khi chạy, giúp phát hiện đường nguy hiểm mà test chưa bao phủ.
- Runtime validator chỉ kiểm tra **những lời gọi/giá trị thực sự đi qua cơ chế validation**.
- Một ứng dụng có thể dùng **cả hai**; nhưng “validator tồn tại trên classpath” không chứng minh mọi entrypoint đều gọi nó.

## 5. Những annotation được ngôn ngữ Java hiểu trực tiếp

Một số annotation chuẩn có quy tắc cụ thể trong Java compiler.

### 5.1. `@Override` được `javac` kiểm tra

```java
class Parent {
    void process() {
    }
}

class Child extends Parent {
    @Override
    void process() {
        System.out.println("running");
    }
}
```

Nếu đổi tên phương thức ở `Child` thành `proccess` nhưng vẫn giữ `@Override`, `javac` sẽ báo lỗi vì phương thức không override/implement phương thức hợp lệ của supertype. Đây là **hỗ trợ thực tế từ ngôn ngữ/compiler**.

Tuy nhiên, `@Override` không chứng minh phương thức xử lý đúng logic. Nó chỉ liên quan tới quan hệ override được Java định nghĩa.

### 5.2. `@FunctionalInterface` kiểm tra hình dạng interface

```java
@FunctionalInterface
interface Formatter {
    String format(String value);
}
```

Compiler kiểm tra interface thỏa ràng buộc của functional interface. Nếu thêm một abstract method không phù hợp, compilation có thể thất bại. Annotation này **không** kiểm chứng logic `format`.

### 5.3. `@Deprecated` và `@SuppressWarnings` có phạm vi hạn chế

```java
class LegacyApi {
    @Deprecated
    static void oldMethod() {
    }
}
```

`@Deprecated` cho biết API không được khuyến khích sử dụng; compiler hoặc IDE có thể phát cảnh báo khi code khác gọi nó, tùy tình huống và thiết lập. **Nó không ngăn Java runtime gọi phương thức.**

```java
@SuppressWarnings("unchecked")
static <T> T unsafeCast(Object value) {
    return (T) value;
}
```

`@SuppressWarnings` yêu cầu compiler **bỏ qua loại cảnh báo được nhận diện** trong phạm vi thích hợp. Nó không làm phép ép kiểu trở nên an toàn, không chặn `ClassCastException` và **không bảo đảm mọi analyzer bên thứ ba sẽ tôn trọng chuỗi cảnh báo đó**.

Một số công cụ có hệ suppression riêng. Muốn triage đúng phải kiểm tra rule ID và cơ chế suppress thực tế của công cụ.

### 5.4. Tên giống Java keyword không đồng nghĩa được ngôn ngữ bảo đảm

Không tồn tại một quy tắc phổ quát của `javac` nói rằng **mọi** annotation tên `@NonNull` đều làm phương thức không thể trả `null`. Nếu không có checker/processor thích hợp, Java cho phép logic trái hợp đồng vẫn biên dịch.

## 6. Nullness: ví dụ điển hình của “có annotation nhưng chưa được kiểm tra”

Xét đoạn mã theo phong cách JSpecify (cần thêm dependency chứa các annotation tương ứng):

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class GreetingService {

    String greet(@Nullable String name) {
        return "Xin chào " + name.trim();
    }
}
```

**Mục đích hợp đồng:** `@NullMarked` đặt phạm vi mặc định non-null cho các vị trí kiểu liên quan; `@Nullable` cho phép tham số `name` mang `null`. Vì vậy, thao tác `name.trim()` là đáng ngờ.

**Thực tế khi chỉ thêm thư viện annotation:** JSpecify cung cấp những annotation để diễn đạt ngữ nghĩa nullness, **không tự thay thế analyzer hoặc tự chèn kiểm tra runtime**. Nếu không chạy một tool hiểu annotation và không có guard, mã vẫn có thể biên dịch, rồi ném `NullPointerException` khi `greet(null)` được gọi.

### 6.1. Phiên bản sửa hợp đồng bằng code

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class GreetingService {

    String greet(@Nullable String name) {
        if (name == null) {
            return "Xin chào khách";
        }
        return "Xin chào " + name.trim();
    }
}
```

Guard Java tạo cơ sở rõ ràng để suy luận: trên nhánh sau kiểm tra, `name` khác `null` theo luồng bình thường. Khi analyzer có **flow-sensitive nullness**, nó có thể dùng bằng chứng này.

Điểm mạnh của việc sửa code là hành vi runtime cũng phù hợp với quyết định nghiệp vụ (chấp nhận `null` và dùng mặc định). Nếu hợp đồng không chấp nhận `null`, có thể chọn cách khác.

### 6.2. Cố định tiền điều kiện bằng kiểm tra runtime

```java
import java.util.Objects;

static String greet(String name) {
    Objects.requireNonNull(name, "name");
    return "Xin chào " + name.trim();
}
```

`Objects.requireNonNull` là **lệnh Java thực thi**: nếu `name == null`, nó ném `NullPointerException` ngay ở vị trí guard. Điều này khác với một annotation chỉ tuyên bố “name non-null”.

Hành vi mong muốn tùy API: có nơi trả lời mặc định, có nơi ném `IllegalArgumentException`, có nơi nhận `null` như giá trị hợp lệ. Không nên tự thay hợp đồng nghiệp vụ chỉ để xóa cảnh báo.

### 6.3. Annotation trên return cũng có thể chỉ là giả định

```java
// Pseudocode: @NonNull được lấy từ thư viện annotation phù hợp.
@NonNull
static String loadName() {
    return lookupNameFromDatabase(); // Có thể trả null?
}
```

Nếu tool **tin return annotation** nhưng không kiểm tra thân hoặc không mô hình hóa `lookupNameFromDatabase`, người gọi có thể được phân tích như thể kết quả chắc chắn non-null. Nếu hợp đồng thực tế sai, đây là một nguồn *false negative*.

Một báo cáo có trách nhiệm cần phân biệt:

- **Đã kiểm tra phần thân** và chứng minh return non-null trong phạm vi phân tích.
- **Tin annotation từ thư viện** như giả định.
- **Có guard runtime** nhưng chưa chứng minh nó bao phủ mọi đường.

## 7. So sánh các hệ annotation nullness trong thực tế

Bảng sau chỉ là **phân loại cơ chế**, không phải khẳng định tương thích của một phiên bản cụ thể.

| Hệ sinh thái | Ví dụ annotation | Ý nghĩa thường gặp | Cần kiểm tra điều gì? |
| --- | --- | --- | --- |
| **JSpecify** | `@NullMarked`, `@Nullable`, `@NonNull` | Đặc tả nullness ở vị trí sử dụng kiểu; quy tắc phạm vi có chú giải | Analyzer có hỗ trợ đúng phiên bản và ngữ nghĩa JSpecify không? |
| **Checker Framework** | `@NonNull`, `@Nullable` thuộc package checker | Hệ qualifier phục vụ type checking và dataflow | Nullness Checker có thực sự chạy khi build không? |
| **JetBrains annotations** | `@NotNull`, `@Nullable`, `@Contract` | Thông tin cho IntelliJ IDEA và tool hỗ trợ, gồm phân tích contract | IDE/analyzer có bật inspection và hiểu annotation không? |
| **NullAway** | Các nullness annotations được cấu hình/hỗ trợ | Checker nullness tích hợp vào quy trình Java compile | Packages được phân tích, quy tắc migration và cách cấu hình đã đúng chưa? |
| **Jakarta Validation** | `@NotNull`, `@Size` | Ràng buộc validation trên bean/property theo framework | Validator được gọi hoặc được framework kích hoạt tại ranh giới cần kiểm tra chưa? |
| **Lombok** | `@NonNull` của Lombok | Có thể sinh code kiểm tra null khi processor/biến đổi mã hoạt động | Code sau biến đổi có guard không, processor có chạy đúng không? |

**Không nên đổi import từ một package `@Nullable` sang package khác chỉ để làm IDE hết cảnh báo.** Việc thay đổi đó có thể làm mất semantics đang được consumer, compiler plugin hoặc thư viện khác sử dụng.

### 7.1. “Đã bật rule nullness” vẫn chưa đủ nếu thiếu phạm vi

Một tool có thể chỉ kiểm tra những package được chỉ định. Nếu module `billing` được kiểm tra nhưng module `legacy` không nằm trong cấu hình, kết quả “0 lỗi nullness” chỉ nói về các nguồn và phương thức trong phạm vi đã quét.

Cần xác định:

- Chính xác các source set/module được kiểm tra.
- Các dependency/JAR và bytecode của thư viện có annotation hay không.
- Annotation ở **tham số**, **kiểu trả về**, **generic element** hay **array element** có được hiểu không.
- Override, virtual dispatch, reflection và mã sinh được xử lý tới đâu.
- Tool dùng annotation làm **bằng chứng đã xác minh** hay **giả định được tin**.

### 7.2. Vấn đề nullness với generic

```java
// Ví dụ khi dùng thư viện/type checker có hỗ trợ JSpecify:
import java.util.List;
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class Names {
    static int firstLength(List<@Nullable String> names) {
        return names.get(0).length();
    }
}
```

`List` ở đây theo mặc định của `@NullMarked` có thể là non-null, nhưng **phần tử** được đánh dấu `@Nullable`. Một checker hiểu type-use có thể báo dereference tiềm năng tại `names.get(0).length()`. Mã này còn có thể ném `IndexOutOfBoundsException` nếu danh sách rỗng — đây là **thuộc tính khác** mà nullness annotation không giải quyết.

Khi sửa, cần kiểm tra cả **điều kiện `!names.isEmpty()`** và **giá trị phần tử khác null** nếu hợp đồng muốn trả độ dài an toàn.

## 8. Jakarta Bean Validation: annotation có nghĩa nhưng không tự chạy ở mọi nơi

Ví dụ:

```java
import jakarta.validation.constraints.NotNull;

final class SignupRequest {

    @NotNull
    String email;

    SignupRequest(String email) {
        this.email = email;
    }
}
```

Đây là metadata ràng buộc bean. Nếu đối tượng được một **Jakarta Validation provider** kiểm tra qua `Validator` hoặc framework tích hợp validation đúng cách, giá trị `email == null` có thể tạo vi phạm.

Nhưng đoạn này vẫn là Java hợp lệ:

```java
SignupRequest request = new SignupRequest(null);
// Chỉ new đối tượng như thế này không tự động gọi Validator.
```

### 8.1. Ví dụ kích hoạt validation có chủ đích

```java
// Cần dependency Jakarta Validation API và một provider tương thích.
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import jakarta.validation.ConstraintViolation;

import java.util.Set;

try (ValidatorFactory factory = Validation.buildDefaultValidatorFactory()) {
    Validator validator = factory.getValidator();

    SignupRequest request = new SignupRequest(null);
    Set<ConstraintViolation<SignupRequest>> violations =
            validator.validate(request);

    System.out.println(violations.size()); // Kỳ vọng có lỗi @NotNull.
}
```

`ValidatorFactory` có phương thức `close()` để giải phóng tài nguyên; dùng `try-with-resources` ở đây minh họa quản lý vòng đời khi API provider phù hợp. Ví dụ cần dependencies Jakarta Validation và provider thật để chạy.

**Một annotation được framework hỗ trợ** không nhất thiết có hiệu lực trên mọi cách tạo object hoặc mọi đường gọi method. Nếu ứng dụng dùng controller validation qua interceptor/proxy, cần kiểm tra chính xác **entrypoint và cơ chế kích hoạt**.

### 8.2. Validation khác với chứng minh tĩnh

- Bean Validation thường phát hiện vi phạm trên **giá trị runtime đã được kiểm tra**.
- Static nullness checker có thể phân tích đường đi và báo các khả năng nguy hiểm **trước khi chạy**.
- Cả hai có thể tồn tại song song, nhưng không chứng minh các thuộc tính giống nhau.

Nếu `email` được validated ở HTTP controller nhưng một service khác tự khởi tạo `SignupRequest(null)` rồi bỏ qua validator, giả định “mọi `SignupRequest` đều hợp lệ” **không còn đúng**.

## 9. Annotation có thể kích hoạt sinh mã — nhưng chỉ khi processor hoạt động

Một số annotation dẫn đến **mã mới** hoặc **thay đổi mã được biên dịch** qua annotation processing hay cơ chế biến đổi của công cụ.

Ví dụ với Lombok (chỉ có ý nghĩa khi Lombok được cấu hình và hỗ trợ trong build):

```java
import lombok.NonNull;

final class InvoiceService {

    void submit(@NonNull String invoiceId) {
        System.out.println(invoiceId.length());
    }
}
```

Tùy phiên bản và cấu hình, Lombok có thể sinh kiểm tra `null` cho tham số. Điểm then chốt:

1. Phải biết annotation thuộc **package `lombok`**.
2. Phải có quá trình xử lý/biến đổi mã phù hợp.
3. Cần kiểm tra **source đã được compiler thực sự nhìn thấy** hoặc bytecode sinh ra.
4. Không tự suy diễn cùng hành vi cho `@NonNull` của JSpecify hoặc thư viện khác.

Nếu processor không chạy, không được tuyên bố mã chắc chắn có guard runtime chỉ dựa vào annotation nằm trong nguồn.

### 9.1. Processor không đồng nghĩa toàn bộ logic đã được kiểm tra

Processor có thể:

- Sinh mã hỗ trợ builder, getter, constructor.
- Kiểm tra metadata và báo lỗi compile.
- Tạo file source/resource phục vụ công cụ khác.
- Hoặc đơn giản thu thập thông tin.

Việc có processor chạy không mặc định bảo đảm các hợp đồng nullness, security hay ownership được xác minh. Cần xem **công cụ cụ thể đã sinh/kiểm tra gì**.

## 10. `@Contract` và những cam kết công cụ hiểu riêng

Một annotation mô tả quan hệ “nếu tham số null thì phương thức ném ngoại lệ” hoặc “nếu tham số đúng thì kết quả khác null” có thể giúp IDE suy luận **qua lời gọi**, thay vì chỉ trong nội bộ phương thức.

Ví dụ ý tưởng:

```java
static String requireText(String value) {
    if (value == null) {
        throw new IllegalArgumentException("missing value");
    }
    return value;
}
```

Một analyzer hiểu thân phương thức hoặc đọc hợp đồng tương đương có thể suy ra:

```text
Điều kiện: phương thức kết thúc bình thường
Kết luận: giá trị trả về khác null
```

Một số hệ annotation như JetBrains `@Contract` có cú pháp riêng để diễn đạt quan hệ đầu vào–kết quả và side effect. Tuy nhiên:

- Nó **không phải cú pháp hợp đồng chuẩn của `javac`**.
- Công cụ không hỗ trợ `@Contract` có thể bỏ qua metadata.
- Một hợp đồng viết sai có thể dẫn tới cảnh báo giả hoặc bỏ sót lỗi nếu analyzer tin nó.
- Kết luận còn phụ thuộc vào phân tích caller/callee, virtual dispatch và khả năng mô hình hóa các đường ném ngoại lệ.

**Không tự gán một chuỗi `@Contract` tùy ý** khi chưa tra đúng định dạng và tool version; hợp đồng sai có thể gây hại hơn việc không khai báo.

### 10.1. Hợp đồng phương thức và tính đúng runtime là hai lớp riêng

Ngay cả khi analyzer suy ra kết quả khác `null` trên đường trả về bình thường, điều đó không chứng minh:

- Hàm sẽ luôn kết thúc.
- Hàm không ném exception.
- Hàm không ghi log, mở file hoặc có side effect.
- Hàm đáp ứng yêu cầu nghiệp vụ.

Để phát biểu chính xác, phải nói **thuộc tính nào**, trong **điều kiện nào**, với **mô hình nào**.

## 11. Ownership và resource contract: không phải annotation nào cũng hiểu được `close()`

Quy tắc ownership dùng để biểu diễn ai chịu trách nhiệm đóng tài nguyên và khi nào phải đóng.

```java
static InputStream open(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

Theo thiết kế API, `open` có thể **chuyển ownership** của stream sang caller. Một analyzer chỉ thấy resource được mở rồi trả về có thể nhầm đây là leak nếu không hiểu hợp đồng chuyển giao.

Có những hệ kiểm tra hoặc thư viện annotation riêng dùng các khái niệm như `@Owning`, `@MustCall`, `@MustBeClosed` hoặc nghĩa vụ đóng tài nguyên. **Không có một annotation ownership duy nhất thuộc Java SE được mọi static analyzer tự động hiểu**.

### 11.1. Ví dụ hợp đồng bằng lời và code

```java
/**
 * Mở stream mới.
 * Caller sở hữu stream được trả về và phải đóng sau khi dùng.
 */
static InputStream open(Path path) throws IOException {
    return Files.newInputStream(path);
}

static int firstByte(Path path) throws IOException {
    try (InputStream stream = open(path)) {
        return stream.read();
    }
}
```

Dù không có ownership annotation, code này có **hợp đồng API rõ ràng** và `try-with-resources` thực hiện cleanup ở caller.

Nếu áp dụng một annotation từ bộ kiểm tra tài nguyên, cần xác minh tool hiểu:

- Stream **được tạo mới hay mượn** từ caller?
- Trả về có nghĩa là **transfer ownership** không?
- Wrapper có đóng tài nguyên bên trong không?
- Khi có exception, nghĩa vụ cleanup được tính ra sao?
- Alias nào trỏ tới cùng một stream?

Không được suy rằng chỉ cần thêm `@Owning` thì mọi leak đều biến mất; tool có thể không chạy, không hỗ trợ annotation đó hoặc thiếu mô hình alias.

## 12. Taint và security annotation cũng cần source/sink semantics

Trong phân tích bảo mật, annotation có thể dùng để ghi:

- Đầu vào nào là **source** không tin cậy.
- API nào là **sink** nguy hiểm.
- Phép xử lý nào là **sanitizer** hay quy tắc loại bỏ taint.
- Điều kiện xác thực/ủy quyền nào được tin là đã xảy ra.

Ví dụ:

```java
static String normalize(String raw) {
    return raw == null ? "" : raw.trim();
}
```

Một annotation tùy biến đánh dấu `normalize` là “safe” **không làm phép `trim()` trở thành sanitizer SQL**. Nếu đưa kết quả vào truy vấn qua nối chuỗi:

```java
String input = request.getParameter("name");
String sql = "SELECT id FROM users WHERE name='" + normalize(input) + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);
```

thì vẫn có đường đưa dữ liệu chưa tin cậy vào cấu trúc SQL. Biện pháp thích hợp là dùng placeholder:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, normalize(input));

    try (ResultSet rows = ps.executeQuery()) {
        // Đọc kết quả.
    }
}
```

Một taint analyzer chỉ coi annotation là sanitizer khi **bản thân analyzer được cấu hình để hiểu semantics ấy**. Nếu khai báo nhầm sanitizer, ta có thể tạo **false negative nghiêm trọng**: công cụ tin dữ liệu sạch trong khi runtime vẫn không an toàn.

## 13. Annotation ở interface và override: hợp đồng qua dispatch

Một hợp đồng gắn trên method của interface có thể liên quan tới nhiều implementation:

```java
interface UserDirectory {
    String findDisplayName(String id);
}

final class DatabaseDirectory implements UserDirectory {
    @Override
    public String findDisplayName(String id) {
        return queryDatabase(id);
    }
}
```

Giả sử một hệ checker gắn hợp đồng non-null cho return của interface. Nếu `DatabaseDirectory.findDisplayName` đôi khi trả `null`, thì implementation có thể **vi phạm hợp đồng** dù Java compiler không biết annotation non-null.

### 13.1. Quy tắc tương thích theo tư duy hợp đồng

Một phương thức override thường không được **đòi tiền điều kiện mạnh hơn** hoặc **hứa hậu điều kiện yếu hơn** nếu muốn thay thế được phương thức gốc theo nguyên lý thế chỗ (*substitutability*).

Ví dụ tư duy nullness:

- Nếu interface **cho phép input null**, implementation không nên yêu cầu “input chắc chắn non-null” mà không xử lý null.
- Nếu interface hứa **return non-null**, implementation trả giá trị có thể null là vi phạm hợp đồng.
- Nếu interface yêu cầu input non-null, implementation có thể xử lý được cả null, nhưng không nên tự đổi kỳ vọng của mọi caller nếu không sửa hợp đồng.

Chi tiết variance và type qualifiers phụ thuộc hệ annotation/checker. **Không được khẳng định một annotation cụ thể enforce quy tắc override trừ khi đã xác nhận tool hỗ trợ nó**.

### 13.2. Annotation inheritance không tự động giống nhau

`@Inherited` trong Java liên quan tới cơ chế tìm annotation trên **class declaration** khi kế thừa lớp, theo các quy tắc cụ thể. Nó **không có nghĩa** mọi annotation trên phương thức, tham số, field hoặc generic type tự động được “kế thừa” cho compiler/checker theo cách ta mong muốn.

Cần phân biệt **metadata reflection inheritance** với **suy luận hợp đồng phương thức override** do công cụ phân tích tự triển khai.

## 14. Annotation suppression: rủi ro tạo khoảng trống kiểm tra

Một số người dùng annotation để loại cảnh báo:

```java
@SuppressWarnings("unchecked")
static <T> T cast(Object value) {
    return (T) value;
}
```

Có thể có lý do hợp lệ khi code buộc phải thực hiện cast mà compiler không thể chứng minh tại compile time. Nhưng suppression chỉ **ẩn loại cảnh báo tương ứng**, không làm cast an toàn.

Tương tự, các analyzer như SpotBugs có thể hỗ trợ annotation suppression riêng (ví dụ `@SuppressFBWarnings` khi thư viện và công cụ phù hợp có sẵn). Không suy luận rằng:

- `@SuppressWarnings("all")` sẽ được mọi static analyzer tôn trọng.
- Suppression trong IDE chắc chắn áp dụng ở CI.
- Suppression của rule A sẽ ngăn rule B.
- Việc thêm annotation suppress cũng sửa lỗi runtime.

### 14.1. Quy trình xử lý cảnh báo đúng

1. Đọc **rule ID, tài liệu, mức độ nghiêm trọng và phạm vi**.
2. Kiểm tra có lỗi thật hay không bằng CFG, luồng dữ liệu, call graph, điều kiện đầu vào.
3. Nếu lỗi thật, sửa logic/guard/ownership/SQL API và bổ sung test phù hợp.
4. Nếu false positive, viết **bằng chứng về đường không khả thi hoặc hợp đồng đủ mạnh**.
5. Nếu cần suppress, chọn phạm vi hẹp nhất, chỉ rõ rule chính xác và lý do.
6. Chạy lại IDE/build/CI để xác nhận suppression hoạt động đúng nơi cần, không che một nhóm lỗi rộng hơn dự kiến.

**Không dùng annotation suppression để biến cảnh báo chưa xác định thành tuyên bố an toàn.**

## 15. Kiểm tra annotation có thực sự được hỗ trợ: quy trình sáu bước

Giả sử nhóm muốn dùng `@Nullable` để bắt lỗi NPE trước khi merge. Một cách kiểm chứng thực tế:

### Bước 1 — Định danh chính xác annotation

Ghi **fully qualified name** và dependency:

```text
Ví dụ:
  org.jspecify.annotations.Nullable
Không chỉ ghi:
  @Nullable
```

Kèm theo phiên bản artifact hoặc dependency lock trong dự án. Hai annotation cùng tên nhưng khác package không nên được coi là hoán đổi mà không có bằng chứng.

### Bước 2 — Nêu công cụ tiêu thụ annotation

```text
Analyzer/checker:
  tên + phiên bản

Đường chạy:
  javac plugin / IDE inspection / Gradle task / Maven goal / runtime validator

Các module được quét:
  module A, module B, ...
```

Một JAR chứa annotation có mặt trong classpath mới là **điều kiện để code tham chiếu annotation**; nó chưa chứng minh checker đã chạy.

### Bước 3 — Kiểm tra cách tool đọc annotation

Hỏi tool có hiểu:

- Annotation trên declaration hay trên `TYPE_USE`?
- Cơ chế mặc định `@NullMarked` hoặc package-level default?
- Annotation trên library bytecode không có source?
- Nullable generic elements như `List<@Nullable String>`?
- Contract của overriding method?
- Các phiên bản annotation và tiêu chuẩn nullness đang dùng?

Nếu tool chỉ hỗ trợ một tập con, chỉ cam kết với tập đó.

### Bước 4 — Tạo một ca vi phạm chắc chắn

Thêm một phép kiểm tra nhỏ ở phạm vi test/fixture phù hợp (không để lỗi cố ý trong code production):

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class NullnessProbe {

    static int unsafe(@Nullable String value) {
        return value.length();
    }
}
```

**Kỳ vọng:** nếu checker được cấu hình để kiểm tra dereference đối tượng nullable, nó phải báo `value.length()` hoặc đưa ra chẩn đoán tương đương.

Nếu probe **không** tạo cảnh báo trong pipeline, có thể checker chưa bật, annotation không được hiểu, file bị exclude hoặc rule có giới hạn. Không nên tuyên bố nullness contract đã được enforce trước khi giải thích tình trạng này.

### Bước 5 — Kiểm tra một ca hợp lệ

```java
@NullMarked
final class NullnessProbeSafe {

    static int safe(@Nullable String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

**Kỳ vọng:** checker flow-sensitive hiểu guard không nên báo NPE tại `value.length()`. Cùng lúc, thử nghiệm này kiểm tra khả năng **giảm false positive** của checker.

Probe lỗi và probe an toàn là **bằng chứng cấu hình**; chúng không tự chứng minh toàn hệ thống không có NPE.

### Bước 6 — Xác minh cùng chính sách trong CI

Kiểm tra:

- Plugin/goal/task đã ràng buộc với pipeline thật.
- Các module và test sources được chọn đúng.
- Cảnh báo nghiêm trọng có làm build thất bại theo chính sách không.
- IDE và CI có dùng cùng annotation semantics không.
- Khi tool không chạy hoặc timeout, pipeline có báo trạng thái chưa hoàn tất hay không.
- Baseline/suppression có vô tình loại bỏ probe không.

Chỉ sau sáu bước mới có cơ sở nói: **“Annotation này được checker X hỗ trợ và đã hoạt động trong cấu hình Y, tại phạm vi Z.”**

## 16. IDE, build và CI: không nhầm có dependency với đã bật kiểm tra

### 16.1. IDE

IDE có thể hiểu một hệ annotation và phát cảnh báo ngay khi gõ. Tuy nhiên, kết quả phụ thuộc:

- IDE, phiên bản, inspection profile.
- Module classpath và ngôn ngữ Java được chọn.
- Tập annotation nullness đã cấu hình.
- Có hỗ trợ source/generic type-use, library models hay không.

Một project có IDE sạch cảnh báo nhưng CI không chạy checker **không có bảo đảm nullness tương đương**. Ngược lại, CI có thể bật checker nghiêm ngặt hơn inspection của IDE.

### 16.2. Maven

```bash
mvn -B clean verify
```

Lệnh này chỉ chạy các plugin/goal được gắn vào lifecycle cùng cấu hình tương ứng; nó **không tự bật Checker Framework, NullAway, PMD, SpotBugs hay mọi rule của SonarJava**.

Một dependency chứa annotation và một plugin thực thi checker là **hai thành phần khác nhau**. Thêm:

```text
dependency: thư viện chứa @Nullable/@NonNull
```

không đủ để bảo đảm:

```text
build chạy nullness analysis
bad probe gây fail build
annotation library được nhận diện
```

Với công cụ đọc bytecode, phải có class file được biên dịch, và annotation cần có retention/cách mã hóa phù hợp cho đường phân tích đó. Với processor hoặc javac plugin, phải đảm bảo cấu hình compile classpath/processor path và phiên bản JDK đúng.

### 16.3. Gradle và CI

Đối với Gradle, nguyên lý tương tự: plugin/task chỉ có tác dụng khi thực sự được cấu hình và chạy. Nếu pipeline chỉ chạy `test` mà không chạy task analyzer, không nên nói “toàn bộ kiểm tra static analysis đã hoàn thành”.

Khi so sánh local và CI, ghi lại:

| Thành phần | Câu hỏi để đối chiếu |
| --- | --- |
| JDK/compiler | Có cùng Java language level và compiler options không? |
| Analyzer | Có cùng tool, version, rule profile không? |
| Annotations | Có cùng package/version và cách diễn giải không? |
| Source scope | Có quét cả module, generated source và test sources cần xét không? |
| Build tasks | Analyzer có thật sự chạy trước khi báo PASS không? |
| Error policy | Cảnh báo có fail build, hay chỉ in log? |
| Suppression | Có baseline hoặc suppress rộng che probe không? |
| Runtime validation | Framework có gọi validator ở tất cả entrypoint cần bảo vệ không? |

## 17. Giới hạn khi annotation được hỗ trợ nhưng hợp đồng sai

Một checker mạnh cũng có thể **tin dữ liệu đầu vào sai**. Những trường hợp cần cảnh giác:

### 17.1. Annotation khai báo không đúng với implementation

```java
// Pseudocode: @NonNull là qualifier được analyzer tin.
@NonNull
String getToken() {
    return externalLibrary.readToken(); // Thư viện có thể trả null.
}
```

Nếu checker chỉ phân tích người gọi và **tin annotation**, nó có thể bỏ qua đường NPE. Phân biệt rõ **contract assumed** và **contract verified**.

### 17.2. Annotation trên interface khác với implementation

Hợp đồng non-null ở interface có thể được dùng để kiểm tra callee qua virtual dispatch. Nếu một implementation vi phạm nhưng không được phân tích, người gọi vẫn có thể có lỗi runtime.

### 17.3. Công cụ không hiểu callback, reflection hoặc dynamic loading

Dù annotation được đọc đúng, thiếu cạnh call graph vẫn có thể làm bỏ sót đường nguy hiểm. Annotation không tự bổ sung mọi lời gọi động.

### 17.4. Annotation sai vị trí

```java
// Hai ý tưởng khác nhau:
List<@Nullable String> elements; // List non-null có thể chứa null elements.
@Nullable List<String> list;     // Chính list có thể null.
```

Semantics cụ thể còn tùy default nullness và hệ annotation. Nếu viết nhầm vị trí, checker có thể kết luận đúng **theo annotation** nhưng không đúng ý định tác giả.

### 17.5. Runtime validator không được kích hoạt

Một object có `@NotNull` có thể vẫn được tạo bằng `new` với field null. Nếu không có đường gọi `Validator` hay interceptor thực thi validation, vi phạm không bị chặn. Đó là lỗi **tích hợp enforcement**, không phải bằng chứng annotation vô dụng nói chung.

## 18. Đọc cảnh báo và đánh giá false positive/false negative

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Có `@Nullable` nhưng dereference không bị báo | Checker chưa bật; package annotation không hỗ trợ; file exclude | Thêm probe vi phạm, xem log build |
| IDE báo nhưng CI không báo | Khác inspection/profile hoặc CI không chạy analyzer | So sánh tool, rule và module |
| CI báo NPE dù guard đã kiểm tra | Analyzer thiếu flow/path sensitivity hoặc không thấy guard | Vẽ CFG, chứng minh mọi đường tới use đã loại null |
| Caller được coi non-null nhưng runtime NPE | Callee vi phạm annotation được tool tin; thư viện thiếu model | Kiểm tra implementation và contract validation |
| Factory trả resource bị báo leak | Checker không hiểu ownership transfer | Xem caller, API docs và model `@Owning` |
| Dữ liệu tainted bị coi safe | Annotation sanitizer sai hoặc tool tin giả định | Kiểm tra source/sink, truy vấn tham số hóa và đường gọi |
| Suppression có hiệu lực ở IDE nhưng không ở CI | Khác cơ chế suppress hoặc rule ID | Kiểm tra syntax suppression của từng tool |
| Annotation `RUNTIME` nhưng không có validation | Chưa gọi runtime processor/validator | Theo dõi entrypoint và interceptor |
| Không có báo cáo do tool timeout | Phân tích incomplete nhưng bị coi như PASS | Báo UNKNOWN/inconclusive và xem exit code |

Khi thấy một annotation, đừng hỏi ngay “nó đúng hay sai”; hãy hỏi **“Hợp đồng của nó là gì, ai đang tin hợp đồng đó, ai kiểm tra nó, và khi nào?”**.

## 19. Ca thực hành tổng hợp: email nullable qua nhiều lớp

Một controller nhận dữ liệu đầu vào:

```java
// Mô phỏng nhận dữ liệu từ request.
static String receiveEmail(String email) {
    return UserService.normalizeEmail(email);
}

final class UserService {
    static String normalizeEmail(String email) {
        return email.trim().toLowerCase(java.util.Locale.ROOT);
    }
}
```

Người viết API muốn cho phép email `null` vì trường này không bắt buộc. Nếu chỉ gắn `@Nullable` cho tham số controller nhưng không truyền semantics qua method call, `normalizeEmail` vẫn có thể bị gọi với null.

### 19.1. Chỉ thêm annotation là chưa sửa hành vi

```java
// Giả sử @Nullable là annotation nullness được tool hỗ trợ.
static String receiveEmail(@Nullable String email) {
    return UserService.normalizeEmail(email);
}
```

Nếu analyzer không chạy, mã vẫn có nguy cơ NPE. Nếu analyzer chạy và hiểu nullness, nó có thể phát hiện truyền giá trị nullable vào tham số có yêu cầu non-null, nhưng **chưa tự quyết định nghiệp vụ nên làm gì**.

### 19.2. Chọn hợp đồng rõ ràng rồi sửa code

Trường email tùy chọn có thể được chuẩn hóa thành giá trị `null`:

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class UserService {

    static @Nullable String normalizeEmail(@Nullable String email) {
        if (email == null) {
            return null;
        }
        return email.trim().toLowerCase(java.util.Locale.ROOT);
    }
}

@NullMarked
final class RequestService {

    static @Nullable String receiveEmail(@Nullable String email) {
        return UserService.normalizeEmail(email);
    }
}
```

Bây giờ **hợp đồng và code phù hợp**: có thể nhận null và có thể trả null. Caller tiếp theo vẫn phải xử lý giá trị nullable. Checker nullness được bật có thể hỗ trợ kiểm tra điều đó.

Một thiết kế khác là từ chối null bằng `Objects.requireNonNull` và không đánh dấu `@Nullable`. Cả hai đều hợp lý nếu đúng yêu cầu, nhưng không nên trộn “cho phép null” với “luôn trả non-null” mà không giải thích chính sách.

### 19.3. Điều gì được bảo đảm sau khi sửa?

Có thể nói:

- Trên đường bình thường, nếu `email == null`, `normalizeEmail` trả `null` mà không dereference.
- Nếu `email != null`, code gọi `trim` và `toLowerCase` trên một chuỗi khác null.
- Hợp đồng return nullable được phản ánh trong type-use annotation.

**Không nên nói** rằng email đã hợp lệ về định dạng, đã được xác minh quyền sở hữu tài khoản, đã an toàn để ghép trực tiếp vào SQL, hoặc mọi caller đã xử lý null, chỉ từ kết quả trên.

## 20. Bài tập tự kiểm tra

### Bài tập 1 — RUNTIME có nghĩa được enforce?

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@interface RequiredDoc {}

static void send(@RequiredDoc String value) {
    System.out.println(value.length());
}
```

**Câu hỏi:** nếu gọi `send(null)` khi không có runtime validator hay static analyzer tương ứng, annotation có ngăn lỗi không?

**Đáp án:** không. `@RequiredDoc` chỉ là metadata; `RetentionPolicy.RUNTIME` giúp reflection đọc được nó, không tự kiểm tra tham số. `send(null)` có thể ném `NullPointerException` ở `value.length()`.

### Bài tập 2 — SOURCE không có nghĩa vô dụng

Một annotation `SOURCE` được annotation processor đọc và dùng để phát lỗi compile khi cấu hình sai.

**Câu hỏi:** nó có tác dụng thực tế không? Runtime reflection có đọc được annotation đó không?

**Đáp án:** có tác dụng tại thời gian xử lý source nếu processor chạy. Nhưng nó không được lưu tới runtime theo retention `SOURCE`, nên core reflection không thấy annotation ở runtime.

### Bài tập 3 — `@Override` chứng minh điều gì?

```java
class Parent {
    void execute() {}
}
class Child extends Parent {
    @Override
    void execute() {}
}
```

**Câu hỏi:** điều gì được compiler kiểm tra và điều gì chưa được chứng minh?

**Đáp án:** compiler kiểm tra quan hệ override hợp lệ. Nó không chứng minh `Child.execute` đáp ứng yêu cầu nghiệp vụ hay không có side effect.

### Bài tập 4 — Bean Validation không tự chạy

```java
final class Profile {
    @jakarta.validation.constraints.NotNull
    String username;

    Profile(String username) {
        this.username = username;
    }
}
Profile p = new Profile(null);
```

**Câu hỏi:** chỉ tạo `Profile` như trên có bắt buộc ném lỗi validation không?

**Đáp án:** không. Validation phải được kích hoạt bởi `Validator` hoặc cơ chế framework thích hợp. Nếu không, object vẫn có thể chứa null.

### Bài tập 5 — Nullness trên generic

```java
List<@Nullable String> values;
String first = values.get(0);
int size = first.length();
```

**Câu hỏi:** hai nguy cơ khác nhau là gì?

**Đáp án:** phần tử đầu có thể null, dẫn tới NPE khi `first.length()`; danh sách cũng có thể rỗng, gây `IndexOutOfBoundsException` khi `get(0)`. Cần biết default nullness của chính `values` và tool hiểu type-use; annotation phần tử không giải quyết kiểm tra biên.

### Bài tập 6 — Annotation được tool tin nhưng implementation sai

Một phương thức thư viện annotated return non-null nhưng đôi khi trả null. Analyzer dùng annotation đó để kết luận caller an toàn.

**Câu hỏi:** có thể xảy ra false negative không?

**Đáp án:** có. Nếu công cụ **tin** contract mà không kiểm tra body, vi phạm runtime có thể bị bỏ sót. Cần xác minh hợp đồng của thư viện, bổ sung test hoặc dùng checker có phạm vi phù hợp.

### Bài tập 7 — Suppress có thay đổi runtime?

```java
@SuppressWarnings("unchecked")
static <T> T cast(Object value) {
    return (T) value;
}
```

**Câu hỏi:** suppression có loại bỏ khả năng `ClassCastException` không?

**Đáp án:** không. Nó chỉ liên quan tới cảnh báo compiler được nhận diện. Phép cast vẫn có thể gây lỗi runtime tại điểm ép hoặc sử dụng giá trị, tùy dạng ép kiểu và type erasure.

### Bài tập 8 — Probe cấu hình

Nhóm thêm dependency JSpecify nhưng CI không báo khi dereference `@Nullable`.

**Câu hỏi:** trước khi nói checker không chính xác, nên kiểm tra gì?

**Đáp án:** tool nullness có thực sự chạy không, có hỗ trợ JSpecify đúng phiên bản không, file/module nằm trong phạm vi không, rule có bị suppress/baseline che không, build log có chứng minh task chạy không, và error policy có đẩy diagnostics thành build failure không.

### Bài tập 9 — Ownership annotation không phải phép màu

```java
static InputStream open(Path p) throws IOException {
    return Files.newInputStream(p);
}
```

Một người đề nghị thêm annotation `@Owning` bất kỳ rồi tuyên bố “không còn leak”.

**Câu hỏi:** kết luận này có hợp lệ không?

**Đáp án:** chưa. Cần xác nhận annotation đúng package và được analyzer đọc, nó diễn đạt transfer ownership hay nghĩa vụ đóng, và caller đã quản lý stream theo hợp đồng chưa. Nếu caller bỏ quên `close`, leak vẫn có thể xảy ra.

### Bài tập 10 — Đánh giá tuyên bố CI

Một báo cáo ghi: “Tất cả phương thức `@NonNull` an toàn vì `mvn verify` đã pass.”

**Câu hỏi:** hãy viết lại phát biểu chính xác hơn.

**Đáp án:** “Build Maven đã pass với các plugin và rule thực tế được cấu hình. Để kết luận về `@NonNull`, cần xác minh checker nullness hỗ trợ annotation package/version tương ứng, quét các module liên quan, đã chạy thành công và báo lỗi trên probe vi phạm; các kết luận chỉ có giá trị trong phạm vi và giả định được công bố.”

## 21. Checklist phân biệt annotation có hiệu lực với annotation mô tả

Trước khi chấp nhận một annotation là bằng chứng kiểm tra:

- [ ] Ghi **fully qualified name**, artifact và version của annotation.
- [ ] Hiểu **ngữ nghĩa được khai báo**: nullness, resource obligation, validator, override hay suppression.
- [ ] Phân biệt **declaration annotation** và **type-use annotation**; xác định target và retention phù hợp.
- [ ] Xác nhận **đơn vị xử lý**: `javac`, processor, static analyzer hay runtime framework.
- [ ] Xác nhận **đường xử lý đã chạy** trong IDE/build/CI hoặc entrypoint runtime.
- [ ] Biết công cụ **kiểm tra implementation** hay chỉ **tin contract** được ghi.
- [ ] Có ít nhất một **probe vi phạm** cho kết quả chẩn đoán mong đợi.
- [ ] Có ít nhất một **probe an toàn** cho thấy công cụ không báo quá rộng.
- [ ] Kiểm tra **call graph, override, thư viện, generic, alias và exceptional CFG** khi thuộc tính phụ thuộc chúng.
- [ ] Đọc báo cáo rõ **scope, assumptions, coverage, timeout, unsupported features**.
- [ ] Không dùng suppression rộng để che một lỗ hổng cấu hình.
- [ ] Chỉ đưa ra tuyên bố bảo đảm có **rule/tool/version/module và bằng chứng cụ thể**.

## 22. Tổng kết

- **Annotation là metadata có cấu trúc, không mặc nhiên là một phép kiểm tra hoặc hành vi runtime.**
- `@Target` nói annotation được đặt ở đâu; `@Retention` nói metadata được giữ tới giai đoạn nào. **Không cái nào tự enforce hợp đồng**.
- Một số annotation chuẩn như `@Override` và `@FunctionalInterface` có **quy tắc compiler**. Nhiều annotation nullness, ownership và security chỉ có tác dụng khi **công cụ phù hợp được cấu hình và thực thi**.
- `@NotNull` của Jakarta Validation có thể tạo **vi phạm runtime** khi validator được gọi; nó không chứng minh object tự hợp lệ trong mọi đường.
- Một annotation được công cụ hiểu có thể được dùng làm **giả định**, không nhất thiết là **hợp đồng đã được chứng minh từ implementation**. Hợp đồng sai có thể gây false negative; thiếu hỗ trợ có thể làm checker im lặng; xấp xỉ quá rộng có thể tạo false positive.
- **Thêm dependency annotation khác với bật analyzer.** Cần kiểm tra pipeline thực tế bằng probe lỗi, probe an toàn và cấu hình đầy đủ.
- Khi đọc kết quả, hãy hỏi: **annotation của package nào, tool nào xử lý nó, xử lý ở giai đoạn nào, kiểm tra thuộc tính nào và có bằng chứng nào cho phạm vi đó?**

Nguyên tắc sử dụng an toàn nhất là: **coi annotation như một tuyên bố hợp đồng; chỉ coi nó là bằng chứng được kiểm tra khi đã xác minh cơ chế, cấu hình, phạm vi và kết quả kiểm tra thực tế.** Nhờ vậy, annotation trở thành một phần đáng tin cậy của phân tích tĩnh Java thay vì tạo cảm giác an toàn giả khi đưa code vào IDE, build và CI.
