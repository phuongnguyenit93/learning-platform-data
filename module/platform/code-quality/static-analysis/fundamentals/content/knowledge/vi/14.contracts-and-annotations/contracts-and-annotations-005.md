# Vai trò của annotation trong bổ sung ý định mà mã không thể hiện rõ

Một phương thức Java có thể nhận `String`, trả `String`, làm việc với tài nguyên hoặc cập nhật trạng thái đối tượng. Chỉ nhìn chữ ký, công cụ phân tích tĩnh thường chưa biết hết những quy tắc mà tác giả API muốn người gọi tuân theo: **tham số có được `null` không, kết quả có thể vắng mặt không, ai phải đóng tài nguyên, field nào cần khóa, giá trị nào cần kiểm tra trước khi dùng**?

**Annotation** là cơ chế gắn metadata vào các thành phần của chương trình Java. Khi được định nghĩa và sử dụng đúng, annotation có thể biểu diễn thêm **ý định và hợp đồng** (*intent and contracts*) mà cú pháp kiểu Java thông thường chưa thể hiện rõ. Một số annotation được trình biên dịch hiểu trực tiếp; số khác chỉ có tác dụng khi một annotation processor, framework hoặc công cụ phân tích tĩnh **nhận diện và diễn giải** chúng.

Bài học thuộc chương **Hợp đồng và annotation** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Trọng tâm là cách annotation hỗ trợ phân tích tĩnh mã nguồn và bytecode Java, đặc biệt qua CFG, luồng dữ liệu, phân tích liên phương thức, diễn giải trừu tượng và đánh giá **false positive**. Đồng thời, bài học chỉ ra sự khác nhau giữa “có annotation”, “công cụ tin annotation” và “chương trình thực sự bảo đảm điều annotation tuyên bố” khi làm việc trong IDE, build và CI.

## 1. Vì sao code không tự kể hết ý định của API?

Xét API sau:

~~~java
interface CustomerDirectory {
    String findDisplayName(String customerId);
}
~~~

Chữ ký cho biết tham số và kết quả đều mang kiểu `String`. Nhưng còn những câu hỏi quan trọng:

- `customerId` có được bằng `null` không?
- Nếu không tìm thấy khách hàng, phương thức trả `null`, chuỗi rỗng hay ném ngoại lệ?
- Nếu trả về chuỗi, chuỗi đó đã được chuẩn hóa chưa?
- Có giới hạn nào đối với tham số đầu vào mà Java type system thông thường chưa thể hiện?
- Một caller gọi `findDisplayName(id).trim()` có an toàn không?

Để trả lời, người đọc thường phải xem JavaDoc, thân hàm, kiểm thử hoặc convention của dự án. Đối với **công cụ phân tích tĩnh liên phương thức**, mọi cách đó đều có giới hạn: thân hàm có thể nằm trong thư viện không có mã nguồn, phân tích sâu có thể tốn kém, còn JavaDoc tự do khó máy đọc được đầy đủ.

Một annotation contract có thể thêm thông tin ở ngay chữ ký:

~~~java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
interface CustomerDirectory {
    @Nullable String findDisplayName(String customerId);
}
~~~

Theo quy ước của **JSpecify** trong phạm vi được `@NullMarked` đánh dấu:

- `customerId` là tham số **non-null** theo hợp đồng nullness, trừ khi được đánh dấu khác.
- `@Nullable String` nói kết quả **có thể bằng `null`**.
- Cú pháp Java thông thường vẫn cho phép gọi phương thức với `null` hoặc triển khai trả kết quả sai hợp đồng; annotation không tự phát sinh kiểm tra runtime. Một analyzer hỗ trợ đúng bộ annotation mới có thể phát hiện vi phạm.

**Lưu ý:** `org.jspecify.annotations.*` là dependency bên ngoài JDK; ví dụ yêu cầu dự án bổ sung thư viện annotation và cấu hình công cụ có hỗ trợ JSpecify. Không được mặc định mọi trình biên dịch hoặc analyzer đều tự kiểm tra các contract này.

## 2. Annotation là metadata, không phải phép màu

Java cho phép khai báo annotation bằng `@interface` và sử dụng trên các vị trí được phép:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.CLASS)
@Target({ElementType.METHOD, ElementType.PARAMETER})
@interface ReviewedContract {
    String reason();
}

final class Example {
    @ReviewedContract(reason = "Đầu vào đã được caller xác minh")
    static String handle(String input) {
        return input.trim();
    }
}
~~~

Đoạn mã định nghĩa một annotation tùy chỉnh, nhưng **không có nghĩa** javac sẽ tự chứng minh điều được ghi trong `reason`. Muốn có tác dụng kiểm tra, phải có một công cụ hoặc processor hiểu ngữ nghĩa của `@ReviewedContract` và gắn nó với luật cụ thể.

### Ba lớp ý nghĩa cần tách

| Lớp | Nó nói gì? | Ví dụ |
| --- | --- | --- |
| **Ngữ nghĩa Java** | JVM và compiler thật sự xử lý lời gọi, phép gán, ngoại lệ thế nào | `Objects.requireNonNull(x)` sẽ ném NPE nếu `x == null`. |
| **Hợp đồng được khai báo** | Tác giả API khẳng định hoặc yêu cầu điều gì | `@Nullable` trên kiểu kết quả cho phép `null`. |
| **Bộ kiểm tra/consumer** | Công cụ nào đọc hợp đồng, dùng luật gì và báo như thế nào | Analyzer nâng trạng thái `NON_NULL` theo `@NullMarked`. |

Một annotation có thể là **tài liệu máy đọc được**, **đầu vào của checker**, **cấu hình framework**, hoặc được xử lý bởi compiler theo quy định Java. Không thể suy ngược rằng chỉ cần nhìn thấy ký hiệu `@...` là một bất biến đã được runtime cưỡng chế.

### Một vài annotation có sẵn trong JDK

| Annotation | Vai trò chính | Giới hạn |
| --- | --- | --- |
| `@Override` | Yêu cầu compiler kiểm tra khai báo có thực sự ghi đè/triển khai phương thức phù hợp | Không phát hiện NPE hoặc chứng minh hậu điều kiện. |
| `@Deprecated` | Đánh dấu API không khuyến khích sử dụng, có thể kèm `since` và `forRemoval` | Không ngăn thực thi API cũ. |
| `@FunctionalInterface` | Yêu cầu kiểu là functional interface hợp lệ | Không bảo đảm nội dung lambda an toàn. |
| `@SuppressWarnings` | Cho phép yêu cầu compiler/consumer bỏ qua nhóm warning được nhận diện | Không sửa lỗi; không phải mọi analyzer đều hiểu cùng mã cảnh báo. |
| `@Retention` và `@Target` | Mô tả annotation được giữ đến giai đoạn nào, áp dụng ở đâu | Không định nghĩa toàn bộ ý nghĩa phân tích của annotation đó. |

Với một `@Nullable` tự tạo không được công cụ nhận diện, việc thêm annotation có thể **không tạo thay đổi nào** trong chẩn đoán.

## 3. Annotation đến được công cụ phân tích ở giai đoạn nào?

Khi tự định nghĩa annotation, hai meta-annotation quan trọng là:

- `@Target`: giới hạn vị trí được áp dụng, như method, parameter, field hoặc `TYPE_USE`.
- `@Retention`: quyết định annotation có được giữ trong file class hay runtime reflection hay không.

| `RetentionPolicy` | Có trong source | Lưu trong `.class` | Có thể đọc qua reflection runtime theo cơ chế chuẩn |
| --- | --- | --- | --- |
| `SOURCE` | Có | Không | Không |
| `CLASS` | Có | Có | Không |
| `RUNTIME` | Có | Có | Có |

**Hệ quả với static analysis:**

1. Công cụ đọc **Java source/AST** có thể thấy annotation `SOURCE`.
2. Công cụ đọc **bytecode `.class`** có thể dùng annotation có retention `CLASS` hoặc `RUNTIME`, nếu parser hỗ trợ đúng attribute.
3. Framework dùng **reflection runtime** thường cần `RUNTIME` nếu muốn đọc annotation theo cơ chế reflection chuẩn.

Một bộ phân tích bytecode không thể dựa vào `@Nullable` với retention `SOURCE` nếu annotation đã biến mất sau biên dịch và không có metadata/hợp đồng bổ sung.

### Vị trí TYPE_USE và annotation trên khai báo

Annotation như nullness thường có ích khi gắn vào **việc sử dụng kiểu** (*type-use annotation*), không chỉ method hay field declaration.

~~~java
import java.util.List;
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class Directory {
    List<@Nullable String> nicknames;
    @Nullable List<String> optionalList;
}
~~~

Trong phạm vi `@NullMarked`:

- `List<@Nullable String>`: chính `List` theo hợp đồng là non-null, nhưng **phần tử có thể null**.
- `@Nullable List<String>`: **reference tới List có thể null**, còn phần tử `String` được xem là non-null theo mặc định được đánh dấu.
- Hai cách này mô tả **hai thuộc tính khác nhau**, ảnh hưởng tới nơi có thể dereference an toàn.

Ví dụ chỉ minh họa loại type-use, không thể hiện khởi tạo field. Trong một lớp thực tế, việc gán giá trị ban đầu và các quy tắc definite assignment/nullness vẫn cần được kiểm tra riêng.

## 4. Nullness: ví dụ end-to-end từ contract đến cảnh báo

Xét lớp dùng JSpecify:

~~~java
import java.util.Map;
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class UserDirectory {
    private final Map<String, String> names;

    UserDirectory(Map<String, String> names) {
        this.names = names;
    }

    @Nullable String lookup(String id) {
        return names.get(id);
    }

    String display(String id) {
        String found = lookup(id);
        return found == null ? "(anonymous)" : found.trim();
    }
}
~~~

Trong ví dụ:

- `@NullMarked` khai báo mặc định non-null theo hợp đồng cho các type-use nằm trong phạm vi được đánh dấu, trừ nơi được `@Nullable` điều chỉnh.
- `lookup` có thể trả `null` khi bản đồ không có key; kiểu kết quả đã thông báo khả năng ấy.
- `display` kiểm tra `found == null` rồi mới gọi `trim()`; với giả định không có thay đổi liên quan giữa kiểm tra và sử dụng, receiver ở nhánh `false` chắc chắn khác null.

### Analyzer suy luận thế nào?

~~~mermaid
flowchart TD
    A["Lời gọi lookup(id)"] --> B["Contract return: @Nullable String"]
    B --> C["found: MAYBE_NULL"]
    C --> D{"found == null?"}
    D -->|true| E["return (anonymous)"]
    D -->|false| F["found: NON_NULL"]
    F --> G["found.trim(): an toàn theo nullness"]
~~~

Một analyzer có thể bắt đầu từ fact `MAYBE_NULL` của kết quả `lookup`, rồi dựa vào **CFG và phép tinh chỉnh trên cạnh điều kiện** để suy ra `NON_NULL` trước `trim()`. Đây là ví dụ về việc **annotation bổ sung điều kiện đầu vào cho phép phân tích**, còn **dòng lệnh `if` cung cấp bằng chứng về nhánh đang chạy**.

### Khi caller không kiểm tra kết quả

~~~java
String nickname = directory.lookup("unknown");
System.out.println(nickname.length());
~~~

Theo contract, `nickname` có thể `null`; lời gọi `nickname.length()` có nguy cơ NPE. Một nullness checker có hỗ trợ JSpecify có thể phát cảnh báo, dù thân của `lookup` không nằm trong file đang kiểm tra.

Nếu sửa `lookup` để luôn trả chuỗi khác null, có thể thay contract phù hợp. Nếu giữ `@Nullable`, caller nên xử lý kết quả vắng mặt bằng điều kiện, `Optional` theo thiết kế API hoặc cách khác phù hợp với nghiệp vụ.

## 5. Annotation không thay thế việc bảo đảm tại runtime

So sánh:

~~~java
import java.util.Objects;

static String requireValue(String value) {
    return Objects.requireNonNull(value, "value");
}
~~~

`Objects.requireNonNull` tạo **hành vi Java thực**: nếu `value == null`, nó ném `NullPointerException`; nếu trả về bình thường, giá trị trả về là non-null. Một analyzer có model hoặc có thể suy thân method sẽ tận dụng được hậu điều kiện này ngay cả khi không có annotation.

Trong khi đó:

~~~java
import org.jspecify.annotations.NullMarked;

@NullMarked
final class BrokenContract {
    static String requireValue(String value) {
        return null; // Vi phạm contract non-null của kết quả
    }
}
~~~

`@NullMarked` không tự đổi `null` thành chuỗi hợp lệ và không tự ngăn JVM trả `null`. Một checker tương thích phải coi đây là **vi phạm hợp đồng**; nếu công cụ chỉ **tin** annotation mà không kiểm tra implementation, nó có thể suy luận quá mạnh ở caller và **bỏ sót lỗi**.

### Bốn tình huống cần phân biệt

| Code và contract | Nếu công cụ xử lý đúng | Rủi ro |
| --- | --- | --- |
| Annotation khớp hành vi thực | Chẩn đoán tốt hơn với cùng chi phí phân tích | Ít rủi ro hơn từ model. |
| Annotation quá chặt so với implementation | Phải báo vi phạm tại implementation hoặc đường tương ứng | Caller có thể tin nhầm giá trị luôn non-null. |
| Annotation quá rộng so với implementation | Vẫn bảo thủ, có thể cảnh báo nhiều hơn cần thiết | False positive ở caller. |
| Annotation không được nhận diện | Có thể bỏ qua hoàn toàn metadata | Giảm độ chính xác hoặc thay đổi coverage. |

**Một contract không đúng là thông tin sai có sức lan truyền lớn**, vì nó có thể được nhiều caller và summary liên phương thức tái sử dụng.

## 6. Tiền điều kiện và hậu điều kiện của phương thức

Một hợp đồng không chỉ nói về `null`. Nó có thể thể hiện:

- **Precondition**: điều kiện caller phải thỏa trước khi gọi.
- **Postcondition**: điều chắc chắn đúng nếu callee **trả về bình thường**.
- **Exceptional behavior**: điều kiện gây ném ngoại lệ hoặc trạng thái sau khi ngoại lệ được bắt.
- **Side effects**: khả năng sửa field, đối tượng được truyền vào hay tài nguyên.
- **Ownership**: bên nào có trách nhiệm đóng, giải phóng hoặc quản lý tài nguyên.

Ví dụ:

~~~java
static int percent(int completed, int total) {
    if (total <= 0) {
        throw new IllegalArgumentException("total must be positive");
    }
    return completed * 100 / total;
}
~~~

Thân hàm mã hóa điều kiện runtime `total > 0` trên đường trả về bình thường. Nếu một framework contract hỗ trợ biểu đạt `total > 0`, ta có thể cung cấp điều kiện này cho checker, nhưng **tên annotation cụ thể, ngữ nghĩa và mức tin cậy phụ thuộc hệ sinh thái**.

Không nên tạo một `@Positive` tùy ý rồi khẳng định mọi static analyzer đều hiểu ràng buộc số học. Có những annotation thuộc **Bean Validation** và những annotation thuộc **static-analysis contract**, với cơ chế kích hoạt khác nhau.

### Ví dụ contract của công cụ cụ thể

Trong hệ sinh thái JetBrains có annotation `@Contract` với cú pháp mô tả những quan hệ đơn giản giữa tham số và kết quả. Ví dụ minh họa:

~~~java
import org.jetbrains.annotations.Contract;

final class Guards {
    @Contract("null -> fail")
    static String requireText(String value) {
        if (value == null) {
            throw new IllegalArgumentException("value is required");
        }
        return value;
    }
}
~~~

Nếu công cụ hỗ trợ DSL của JetBrains, `"null -> fail"` nói rằng với đầu vào `null`, phương thức không trả về bình thường. Đây là thông tin hữu ích cho suy luận sau lời gọi.

**Giới hạn:** `@Contract` không phải annotation mặc định của JDK, và không phải mọi công cụ đều hiểu cùng một tập mẫu contract. Tác dụng chính xác cần đối chiếu tài liệu của plugin/phiên bản được dùng. Thân hàm vẫn phải thực hiện điều đã khai báo.

## 7. Annotation giúp nối luồng dữ liệu qua ranh giới phương thức

Xét caller và callee:

~~~java
static void render(UserDirectory directory, String id) {
    String name = directory.lookup(id);
    System.out.println(name.trim());
}
~~~

Công cụ phân tích liên phương thức có hai lựa chọn:

1. Đi vào thân `lookup`, đọc cách nó tìm dữ liệu và tính mọi đường trả về.
2. Sử dụng **summary/contract** đã được chấp nhận của `lookup` để biết kết quả có thể `null`.

Annotation có thể làm **đầu vào cho summary**; summary sau đó được dùng ở nhiều call site mà không cần phân tích lại toàn bộ callee. Điều này quan trọng khi:

- Callee là phương thức thư viện không có source.
- Thư viện lớn, giới hạn thời gian trong IDE hoặc CI.
- Lời gọi qua interface có nhiều implementation.
- Dữ liệu qua callback hoặc helper nhưng checker cần biết một số thuộc tính chính.
- Các module biên dịch riêng và chỉ trao đổi API cùng metadata.

~~~mermaid
flowchart LR
    A["API khai báo + annotation"] --> B["Contract/summary được checker nhận diện"]
    C["CFG + facts của caller"] --> D["Call site"]
    B --> D
    D --> E["Facts sau lời gọi"]
    E --> F["Luật nullness, taint, resource..."]
    F --> G["Finding / không finding"]
~~~

Tuy nhiên, annotation không tạo ra **call graph chính xác** một cách tự động. Với lời gọi đa hình, checker vẫn phải xét những implementation có thể chạy và quan hệ override, đồng thời bảo đảm contract phù hợp với các implementation.

## 8. Hợp đồng trong interface và phương thức được ghi đè

Một interface mô tả những điều caller được phép dựa vào, nên các implementation phải **tôn trọng hợp đồng chung**.

~~~java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
interface Handler {
    void accept(@Nullable String message);
}

@NullMarked
final class GoodHandler implements Handler {
    @Override
    public void accept(@Nullable String message) {
        if (message != null) {
            System.out.println(message.trim());
        }
    }
}
~~~

`Handler.accept` chấp nhận `null` theo hợp đồng. `GoodHandler` xử lý cả `null` lẫn non-null.

Một implementation không an toàn:

~~~java
@NullMarked
final class UnsafeHandler implements Handler {
    @Override
    public void accept(String message) {
        System.out.println(message.trim());
    }
}
~~~

Trong phạm vi `@NullMarked`, tham số `message` ở implementation được hiểu là non-null. Như vậy implementation đã **đòi hỏi điều kiện đầu vào chặt hơn** so với interface, nơi caller được phép truyền `null`. Một checker hỗ trợ các quy tắc override của nullness cần phát hiện sự không tương thích này; Java compiler thông thường không tự thực thi luật nullness của JSpecify.

### Quy tắc hợp đồng theo hướng substitutability

- Implementation **không được tăng yêu cầu** đối với caller vượt quá interface/base contract, nếu không sẽ loại những lời gọi hợp lệ trước đó.
- Implementation **không được làm yếu bảo đảm đầu ra** mà caller dựa vào.
- Hành vi ném ngoại lệ và side effects cũng cần tuân theo các bảo đảm đã công bố, nếu framework contract theo dõi những thuộc tính đó.

Một lưu ý về `@Override`: annotation này giúp compiler kiểm tra quan hệ overriding về mặt ngôn ngữ Java. Nó **không** tự động kiểm tra tính phù hợp của `@Nullable`, `@MustBeClosed` hay các annotation thuộc hệ phân tích khác.

## 9. Annotation ở generic type-use cung cấp thông tin chi tiết

Với tập hợp, câu hỏi “có thể `null` không?” xuất hiện ở nhiều tầng:

~~~java
import java.util.List;
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class Response {
    List<@Nullable String> items;
    @Nullable List<String> optionalItems;
}
~~~

Nếu chỉ dùng nhãn `List<String>` ở Java không có nullness checker, runtime không tự cấm phần tử `null`; Java generic type argument không áp đặt quy tắc non-null.

Từ contract ở trên:

| Điểm sử dụng | Kết luận theo contract | Cần làm gì? |
| --- | --- | --- |
| `response.items.size()` | Reference `items` non-null theo contract được đánh dấu | Vẫn cần implementation khởi tạo đúng contract. |
| `response.items.get(0).trim()` | Phần tử có thể null | Cần kiểm tra phần tử hoặc contract bổ sung. |
| `response.optionalItems.size()` | Reference `optionalItems` có thể null | Kiểm tra list trước khi dereference. |
| `response.optionalItems.get(0).trim()` sau khi kiểm tra list | Phần tử non-null theo contract ở phạm vi được đánh dấu | Vẫn phụ thuộc implementation và dữ liệu có tuân contract không. |

Trên thực tế còn phải xét **chỉ số hợp lệ** khi gọi `get(0)`; chứng minh nullness **không** chứng minh list có phần tử. Một bài toán có thể yêu cầu kết hợp nullness, range analysis và dữ liệu liên phương thức.

## 10. Annotation cho quyền sở hữu và tài nguyên

Trong Java, các đối tượng như `InputStream`, `Reader` hoặc `Connection` thường cần được đóng. Nhưng nhìn chữ ký trả về `InputStream` chưa đủ để biết **caller hay callee** chịu trách nhiệm.

Ví dụ về annotation trong hệ công cụ Error Prone:

~~~java
import com.google.errorprone.annotations.MustBeClosed;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class Streams {
    @MustBeClosed
    static InputStream open(Path path) throws IOException {
        return Files.newInputStream(path);
    }
}
~~~

`@MustBeClosed` là annotation ngoài JDK, được một số phép kiểm tra của **Error Prone** sử dụng để diễn tả rằng giá trị tài nguyên trả về cần được đóng theo quy tắc mà checker áp dụng. Đây là **hợp đồng cho việc sử dụng API**, không có nghĩa JVM tự động gọi `close()` nếu caller bỏ quên.

Cách sử dụng phù hợp trong ngữ cảnh thông thường:

~~~java
try (InputStream in = Streams.open(path)) {
    // Sử dụng in
}
~~~

Cơ chế `try-with-resources` mới là **cấu trúc ngôn ngữ Java** giúp gọi `close` trên các đường rời khối được áp dụng theo ngữ nghĩa của nó. Checker kết hợp annotation với CFG, đường ngoại lệ và phân tích ownership để xác định nơi có nguy cơ rò rỉ.

**Không phải mọi phép `return stream` đều là lỗi leak ở callee.** Trả tài nguyên có thể chuyển trách nhiệm đóng cho caller. Contract ownership giúp tránh cảnh báo thừa và làm rõ điểm cần báo.

### Các trường hợp cần thận trọng

- Tài nguyên được gán vào field: ai là owner và khi nào đóng?
- Tài nguyên qua callback: callback giữ hay chỉ mượn tham chiếu?
- Một lời gọi ném ngoại lệ trước khi đóng: CFG có modeled exceptional edge không?
- Một phương thức trả wrapper chứa tài nguyên: ownership có được chuyển gián tiếp không?

Một annotation `@MustBeClosed` đơn lẻ không giải quyết mọi trường hợp alias, đa hình và lifecycle.

## 11. Annotation cho bảo mật: dữ liệu chưa tin cậy và sink

Một hệ phân tích taint theo dõi đường **source → propagation → sink**. Annotation hoặc contract có thể đóng vai trò:

- Đánh dấu kết quả của API là **nguồn dữ liệu chưa tin cậy**.
- Mô tả tham số hoặc giá trị trả về đã thỏa điều kiện an toàn cụ thể.
- Mô tả một hàm **sanitizer** hợp lệ cho ngữ cảnh sử dụng.
- Đánh dấu **sink** cần điều kiện đặc biệt trước khi gọi.

Ví dụ tư duy:

~~~java
String userInput = request.getParameter("name");
String sql = "SELECT * FROM users WHERE name = '" + userInput + "'";
statement.executeQuery(sql);
~~~

Nếu một checker biết `getParameter` là source và `executeQuery` là sink, nó có thể phát hiện đường dữ liệu chưa tin cậy vào cú pháp SQL.

**Không thể tùy ý thêm `@Safe` hoặc `@Sanitized` rồi coi dữ liệu đã an toàn.** Một hệ phân tích chỉ hiểu annotation đó khi có luật và ngữ nghĩa được định nghĩa rõ. Thậm chí `trim()`, `toLowerCase()` hoặc cắt bỏ một số ký tự **không tự bảo đảm** an toàn cho SQL.

Đối với JDBC, dùng truy vấn tham số hóa với `PreparedStatement` và các thao tác bind tham số phù hợp là cách giảm rủi ro ghép cú pháp SQL trực tiếp từ input. Đây là một **biện pháp trong code/runtime**, không thể thay thế bằng annotation khẳng định “đã an toàn”.

### Một contract bảo mật có thể sai theo ngữ cảnh

Một chuỗi được escape cho HTML không mặc nhiên an toàn khi dùng làm đường dẫn file hay đối số shell. Vì vậy annotation về taint/sanitization cần gắn với **loại sink và ngữ cảnh cụ thể**, không phải nhãn “sạch” mang ý nghĩa tuyệt đối.

## 12. Annotation về thread, lock và tính bất biến

Trong mã đa luồng, chỉ nhìn field thường không biết nó phải được bảo vệ bởi khóa nào:

~~~java
final class Counter {
    private final Object lock = new Object();
    private int count;

    int incrementAndGet() {
        synchronized (lock) {
            return ++count;
        }
    }
}
~~~

Một số hệ sinh thái có annotation dạng `@GuardedBy("lock")` để diễn đạt ý định: các truy cập tới field được đánh dấu cần được bảo vệ bởi khóa tương ứng.

Nhưng:

- `@GuardedBy` không phải một annotation built-in duy nhất có cùng semantics trên mọi thư viện Java.
- Annotation **không tự chèn `synchronized`** hay tạo quan hệ *happens-before*.
- Checker phải hiểu khóa biểu diễn bởi chuỗi và phân tích các đường đọc/ghi, alias và lời gọi liên quan.
- Với code đa luồng, kết luận còn phụ thuộc khả năng thread escape, publication và ngữ nghĩa Java Memory Model.

Khi công cụ không nhận diện annotation về lock, nó có thể bỏ qua ý định đồng bộ và đưa cảnh báo thiếu hoặc thừa. Khi contract khai báo sai so với lock thực, việc tin annotation cũng nguy hiểm.

## 13. Bean Validation không đồng nhất với static nullness

Trong các ứng dụng Java dùng Jakarta Bean Validation, thường thấy:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

final class CreateUserRequest {
    @NotNull
    String id;

    @NotBlank
    String displayName;
}
~~~

Những annotation này mô tả **constraint cho validation framework**. Chúng phát huy tác dụng khi quy trình validation được kích hoạt (ví dụ qua validator hoặc framework tích hợp). Chỉ khai báo chúng **không làm JVM tự kiểm tra mọi phép gán field hoặc lời gọi**.

Cũng cần phân biệt ý nghĩa:

- `@NotNull` trong Bean Validation kiểm tra giá trị không null khi validation diễn ra.
- `@NotBlank` có ý nghĩa ràng buộc chuỗi không null và có ít nhất một ký tự không phải khoảng trắng theo quy định của constraint đó.
- `@Nullable` trong hệ nullness checker biểu thị khả năng null trong **phân tích kiểu và luồng dữ liệu**.
- `@NullMarked` định nghĩa mặc định nullness trong phạm vi JSpecify cho analyzer có hỗ trợ.

Một số công cụ có thể tích hợp hoặc diễn giải Bean Validation annotations cho static analysis, nhưng **không nên giả định sự tích hợp đó luôn tồn tại**. Ngay cả khi hợp đồng validation hợp lệ, cần biết **validation có được gọi trước khi sử dụng dữ liệu không**.

### Ví dụ validation bị bỏ qua

~~~java
CreateUserRequest request = new CreateUserRequest();
request.id = null;

System.out.println(request.id.length());
~~~

Nếu không có bước validation hay kiểm tra runtime, `@NotNull` trên field không ngăn dòng cuối ném NPE. Contract chỉ hữu ích nếu được **thực thi hoặc kiểm tra** tại đúng ranh giới.

## 14. Annotation và thông tin suy luận từ code nên phối hợp ra sao?

Có hai hướng nguồn thông tin:

1. **Phân tích code:** đi qua CFG, hàm truyền, điều kiện nhánh, points-to, lời gọi liên phương thức để suy ra facts.
2. **Đọc contract annotation:** dùng tiền điều kiện/hậu điều kiện hoặc model thư viện để thêm facts ở những nơi thân code không đủ hoặc chưa được phân tích.

Ví dụ:

~~~java
import java.util.Objects;

static String normalize(String input) {
    String nonNull = Objects.requireNonNull(input);
    return nonNull.trim();
}
~~~

Bằng chứng `nonNull` khác null sau lời gọi đến từ **hành vi được mã hóa trong code và/hoặc model thư viện của `requireNonNull`**. Nếu API còn đánh dấu nullness phù hợp, checker có thêm một nguồn metadata nhất quán.

Ngược lại, nếu annotation nói non-null nhưng code có đường trả `null`, checker chất lượng cần xem đó là **mâu thuẫn contract** và có cách phát hiện/cảnh báo ở implementation hoặc cách sử dụng tương ứng.

### Mức tin cậy đối với contract

| Nguồn contract | Điểm mạnh | Cần xác minh |
| --- | --- | --- |
| Annotation trên source đang phân tích | Dễ nhìn thấy và dùng tại API | Implementation có thỏa không? |
| Annotation trong dependency `.class` | Hữu ích cho bytecode/static analysis | Retention và parser có đọc được không? |
| External annotations / model file của analyzer | Bù thông tin cho thư viện không có annotation | Có đúng version, chữ ký và hành vi thư viện không? |
| Contract sinh từ phân tích thân phương thức | Gắn với đường đi thực tế hơn | Giới hạn context, path, alias, exception. |
| Documentation/Javadoc | Giúp người đọc hiểu ý định | Analyzer có chuyển thành contract máy đọc được không? |

Công cụ có thể kết hợp các nguồn, nhưng khi chúng mâu thuẫn cần một chính sách giải quyết rõ ràng. Không được tự khẳng định một annotation bất kỳ luôn được ưu tiên hơn dữ liệu code thực tế.

## 15. Annotation sai gây false positive và false negative thế nào?

### 15.1. False positive do contract quá rộng

Giả sử API thực tế luôn trả chuỗi khác null, nhưng được đánh dấu `@Nullable`:

~~~java
@Nullable
String getStatus() {
    return "READY";
}
~~~

Nếu checker không thấy thân hàm hoặc ưu tiên metadata này, nó có thể báo nguy cơ khi caller gọi `getStatus().length()`, dù trong bối cảnh implementation thực sự và không có thay đổi nào khác, kết quả luôn non-null.

Việc đánh dấu `@Nullable` ở đây không làm method sai theo hướng nguy hiểm, nhưng có thể **giảm độ chính xác** của suy luận và tạo cảnh báo thừa.

### 15.2. False negative do contract sai theo hướng nguy hiểm

~~~java
@NullMarked
final class BrokenApi {
    static String getStatus(boolean unavailable) {
        return unavailable ? null : "READY";
    }
}
~~~

Trong phạm vi `@NullMarked`, kết quả được công bố là non-null, nhưng nhánh `unavailable == true` trả `null`. Nếu checker chỉ tin hợp đồng mà bỏ qua đường này, caller có thể được đánh giá an toàn sai.

Đây là lý do phải **kiểm tra tính nhất quán của annotation ở implementation** khi có thể, đặc biệt tại các API công khai được gọi từ nhiều module.

### 15.3. Thiếu annotation không đồng nghĩa thiếu an toàn

Một phương thức không có `@NonNull` vẫn có thể an toàn nhờ code luôn trả giá trị khác null. Một checker có thể suy ra thuộc tính đó từ thân hàm. Ngược lại, thêm nhiều annotation mà không có checker hỗ trợ không bảo đảm phát hiện lỗi mới.

**Nguyên tắc:** annotation là **một nguồn bằng chứng hoặc giả định**, không phải thay thế cho suy luận về hành vi.

## 16. Suppression: đừng biến metadata thành cách che lỗi

Khi công cụ báo warning, một số hệ sinh thái cho phép suppression:

~~~java
@SuppressWarnings("unchecked")
void useRawType() {
    // Ví dụ về việc yêu cầu compiler bỏ qua một nhóm cảnh báo
}
~~~

`@SuppressWarnings` là annotation chuẩn Java, nhưng **tên warning được nhận diện phụ thuộc compiler và công cụ**. Ví dụ `"unchecked"` thuộc nhóm javac hỗ trợ; các analyzer khác có thể dùng cơ chế hoặc annotation riêng.

Một số công cụ như SpotBugs có annotation suppression riêng trong thư viện của chúng. Không thể mặc định mã quy tắc của công cụ A được hiểu bởi công cụ B.

Quy trình tốt:

1. Xác định **đường dữ liệu và vị trí** thực sự gây warning.
2. Xem contract/annotation nào đang được checker dùng.
3. Sửa code hoặc contract nếu đang sai.
4. Nếu thật sự là false positive, ghi **lý do kỹ thuật cụ thể**.
5. Suppress trong phạm vi nhỏ nhất hợp lý; tránh tắt toàn bộ luật khi không cần.
6. Theo dõi suppression khi refactor hoặc nâng version công cụ.

Một suppression chỉ thay đổi **kết quả báo cáo của tool**, không sửa dữ liệu đầu vào hay biến một đường lỗi thành đường an toàn.

## 17. Tích hợp annotation vào IDE, build và CI

Muốn annotation đóng góp có ích, các môi trường cần thống nhất **bộ annotation, cách diễn giải và phiên bản**.

### Trong IDE

- Bật bộ kiểm tra hỗ trợ annotation được chọn, nếu IDE/plugin có khả năng đó.
- Quan sát warning tại **caller** lẫn **implementation**: một method được đánh dấu non-null nhưng trả `null` cần được phát hiện ở phía viết API.
- Ưu tiên sửa contract không nhất quán, vì nó có thể ảnh hưởng nhiều call site.
- Đối chiếu type-use annotation và default scope khi refactor generic hoặc package.

### Trong build

- Khai báo dependency annotation cần thiết cho compiler và analyzer.
- Cấu hình checker/processor cụ thể để contract được đọc và kiểm tra.
- Bảo đảm generated code, bytecode và các module phụ thuộc có metadata tương thích.
- Xác nhận những rule thực sự bật; không suy từ việc build thành công rằng checker nullness/taint đã chạy.

### Trong CI

- Dùng phiên bản JDK, dependency, checker và cấu hình nhất quán với baseline.
- Xem khác biệt finding sau khi thay `@Nullable`, `@NullMarked` hoặc annotation ownership.
- Theo dõi cả **vi phạm mới tại implementation** lẫn **cảnh báo mới tại caller**.
- Tách lỗi code thật khỏi thay đổi do contract mới được analyzer nhận diện.
- Ghi lại các giới hạn: callback/reflective call chưa có model, external annotation thiếu hoặc bytecode không còn metadata cần thiết.

### Checklist trước khi tin một annotation

| Câu hỏi | Vì sao cần hỏi? |
| --- | --- |
| Annotation thuộc thư viện/chuẩn nào? | Tên giống nhau không đảm bảo cùng semantics. |
| Có retention/target nào? | Có thể mất trước khi bytecode checker đọc. |
| Analyzer đang dùng có hỗ trợ nó không? | Không hỗ trợ thì chỉ còn là metadata. |
| Rule/checker nào biến annotation thành chẩn đoán? | Dependency được import chưa đủ để kiểm tra. |
| Contract áp dụng ở scope nào? | `@NullMarked` và type-use có quy tắc phạm vi. |
| Có kiểm tra implementation không? | Tránh tin hợp đồng sai. |
| Có version/model thư viện phù hợp không? | Thay đổi API có thể khiến external contract cũ sai. |
| Có đường ngoại lệ, alias hoặc callback chưa xét? | Contract đơn lẻ có thể chưa đủ chứng minh an toàn. |

## 18. Bài tập thực hành kèm đáp án

### Bài 1. Kiểu Java chưa đủ nói gì?

~~~java
interface Inventory {
    String findLabel(String code);
}
~~~

**Hỏi:** Chỉ từ chữ ký, có thể kết luận `findLabel` không trả `null` không?

**Đáp án:** Không. `String` trong Java thông thường không tự bảo đảm non-null. Cần contract rõ ràng hoặc phân tích implementation theo những giả định phù hợp.

### Bài 2. Trả kết quả nullable

~~~java
@Nullable String lookup(String key) {
    return values.get(key);
}

String text = lookup("missing");
System.out.println(text.trim());
~~~

**Hỏi:** Cảnh báo nào có căn cứ?

**Đáp án:** `lookup` có thể trả `null` nên `text.trim()` có nguy cơ NPE. Cần kiểm tra `text` hoặc thay thiết kế API nếu muốn caller nhận kết quả non-null.

### Bài 3. Phân biệt list nullable và phần tử nullable

~~~java
@NullMarked
final class Example {
    List<@Nullable String> a;
    @Nullable List<String> b;
}
~~~

**Hỏi:** Tính chất nullable được gắn cho đối tượng nào?

**Đáp án:** Với `a`, phần tử `String` có thể null; với `b`, reference tới `List` có thể null. Mặc định ở `@NullMarked` có vai trò đối với những vị trí còn lại.

### Bài 4. Annotation có bảo đảm runtime?

~~~java
@NotNull
String name;
~~~

**Hỏi:** Nếu đây là `jakarta.validation.constraints.NotNull`, phép gán `name = null` có tự động bị JVM chặn không?

**Đáp án:** Không. Constraint được kiểm tra khi quy trình Bean Validation phù hợp được thực thi. Chỉ thêm annotation không tự sửa tất cả đường gán hoặc dereference.

### Bài 5. Vi phạm hợp đồng ở implementation

~~~java
@NullMarked
final class Service {
    String status(boolean missing) {
        return missing ? null : "OK";
    }
}
~~~

**Hỏi:** Vì sao nguy hiểm nếu analyzer chỉ tin annotation?

**Đáp án:** Contract thông báo kết quả non-null, nhưng nhánh `missing == true` trả `null`. Nếu chỉ tin summary, checker có thể bỏ sót NPE tại caller. Cần báo vi phạm ở implementation.

### Bài 6. Annotation giữ đến bước nào?

**Hỏi:** Một annotation có retention `SOURCE` có tự xuất hiện trong `.class` để một checker chỉ đọc bytecode phân tích không?

**Đáp án:** Không. Retention `SOURCE` không được lưu vào class file. Cần retention phù hợp, external metadata hoặc cơ chế khác để bytecode checker có thông tin tương ứng.

### Bài 7. Ownership

~~~java
@MustBeClosed
static InputStream open(Path path) throws IOException {
    return Files.newInputStream(path);
}
~~~

**Hỏi:** Đã khai báo `@MustBeClosed` thì JVM có tự đóng stream khi caller không gọi `close` không?

**Đáp án:** Không. Annotation giúp checker hỗ trợ nó đưa ra chẩn đoán về ownership. Runtime cleanup phải do code/hợp đồng sử dụng tài nguyên bảo đảm, ví dụ `try-with-resources`.

### Bài 8. Ghi đè hợp đồng

**Hỏi:** Interface cho phép `@Nullable String` là tham số, implementation lại giả định tham số luôn non-null và gọi `trim()` không kiểm tra. Có phù hợp nguyên tắc substitutability không?

**Đáp án:** Không. Caller được phép truyền `null` theo interface; implementation không được làm chặt hơn tiền điều kiện mà không phá hợp đồng. Nullness checker hỗ trợ override cần có khả năng chẩn đoán.

### Bài 9. Annotation tùy chỉnh

**Hỏi:** Nhóm phát triển định nghĩa `@SafeInput` nhưng không cấu hình bất cứ analyzer/processor nào đọc annotation này. Có thể coi nó đã chặn SQL injection không?

**Đáp án:** Không. Annotation chưa có consumer và cũng không thay đổi runtime. Cần thiết kế luật/model phù hợp, theo dõi source → sink và áp dụng phòng vệ thực, ví dụ tham số hóa SQL.

### Bài 10. Cảnh báo không còn sau suppression

**Hỏi:** Sau khi thêm `@SuppressWarnings`, IDE không hiển thị warning ở một dòng dereference. Điều đó chứng minh không còn NPE không?

**Đáp án:** Không. Suppression thay đổi việc báo cáo, không thay đổi chương trình. Phải kiểm tra đường dẫn tới dereference và tính khả thi của `receiver == null`.

## 19. Ghi nhớ

**Annotation bổ sung một lớp ý định có cấu trúc** lên trên code và chữ ký Java: tham số nào có thể `null`, giá trị nào cần được xử lý đặc biệt, tài nguyên nào cần đóng, hoặc ràng buộc nào tồn tại ở ranh giới API. Điều đó giúp analyzer xây **contract/summary liên phương thức** và suy luận chính xác hơn mà không phải luôn phân tích sâu mọi thư viện.

Nhưng annotation chỉ có ý nghĩa với công cụ **thực sự nhận diện và diễn giải nó**, còn tính đúng đắn của contract vẫn phải được kiểm tra với implementation và ngữ nghĩa runtime. **Annotation không tự ngăn lỗi, Bean Validation không tự chạy, suppression không sửa bug, và metadata sai có thể gây cả false positive lẫn false negative.**

Khi gặp cảnh báo trong IDE, build hoặc CI, hãy kiểm tra **annotation của ai, áp dụng ở vị trí nào, được công cụ nào hiểu, và có bằng chứng nào cho thấy implementation thực sự tuân hợp đồng**. Đó là cách dùng annotation như một nguồn thông tin đáng tin cậy để phân tích tĩnh Java, chứ không phải nhãn bảo đảm an toàn tuyệt đối.
