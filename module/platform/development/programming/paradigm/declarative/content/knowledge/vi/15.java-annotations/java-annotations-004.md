# Khai báo annotation cùng hợp đồng ý nghĩa của từng thuộc tính

Java annotation là metadata được gắn vào declaration hoặc type use để mô tả thông tin mà compiler, annotation processor, thư viện hoặc framework có thể đọc và diễn giải. Annotation giúp thể hiện ý định theo cách khai báo: người viết nêu một phương thức cần được kiểm tra override, một trường cần được validate, một lớp được ánh xạ tới bảng, hoặc một thao tác có chính sách retry. Thành phần tiêu thụ annotation quyết định metadata đó có ý nghĩa gì và phải thực hiện hành vi nào.

Khai báo annotation vì vậy không chỉ là chọn tên và kiểu cho vài thuộc tính. Mỗi element cần có một hợp đồng rõ ràng: giá trị biểu thị điều gì, đơn vị nào được dùng, phạm vi nào được phép áp dụng, giá trị mặc định có ý nghĩa ra sao, ai đọc metadata và điều gì xảy ra khi cấu hình mâu thuẫn hoặc không hợp lệ.

## 1. Annotation là metadata khai báo

Annotation không tự thực hiện hành vi chỉ vì nó xuất hiện trên một lớp hoặc phương thức. Ví dụ:

~~~java
@Deprecated
public void oldApi() {
    // ...
}
~~~

@Deprecated mô tả rằng API đã lỗi thời hoặc không còn được khuyến nghị. Compiler và công cụ có thể cảnh báo khi mã khác sử dụng API đó. Annotation không tự xóa phương thức và cũng không ngăn lời gọi ở runtime.

Tương tự:

- @Override cho compiler biết phương thức được dự định ghi đè một phương thức kế thừa; compiler kiểm tra điều đó.
- @SuppressWarnings cung cấp chỉ dẫn cho compiler về nhóm cảnh báo cần bỏ qua.
- @Entity hoặc @Column của Jakarta Persistence cung cấp metadata cho persistence provider.
- @Test của JUnit đánh dấu phương thức để test engine nhận diện và chạy theo quy tắc của framework.

Ý nghĩa thực tế đến từ hợp đồng giữa annotation và consumer. Nếu không có compiler, processor hoặc framework nào đọc một annotation tùy chỉnh, annotation đó chỉ là metadata và không tự làm thay đổi chương trình.

## 2. Cú pháp khai báo bằng @interface

Annotation type được khai báo bằng từ khóa @interface:

~~~java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Audited {
    String action();
    String category() default "GENERAL";
}
~~~

Khai báo này tạo ra một annotation type tên Audited với hai element:

- action là bắt buộc vì không có default.
- category là tùy chọn vì có default GENERAL.

Cách sử dụng:

~~~java
@Audited(action = "CREATE_ORDER")
public void createOrder() {
    // ...
}
~~~

Người dùng annotation phải cung cấp action. Nếu bỏ category, giá trị mặc định GENERAL được dùng.

Các element trong annotation có hình thức gần giống phương thức nhưng không nhận tham số và không có thân phương thức. Chúng ngầm định là public và abstract. Không thể khai báo constructor, generic method hoặc element có throws clause trong annotation type.

Tên gọi thường dùng là annotation element hoặc annotation member. Đây là các phần tử metadata mà consumer có thể đọc bằng reflection hoặc annotation-processing API.

## 3. Kiểu dữ liệu hợp lệ của annotation element

Java giới hạn kiểu trả về của annotation element để giá trị metadata có thể được biểu diễn theo quy tắc của ngôn ngữ.

Kiểu được phép gồm:

- Một kiểu nguyên thủy: byte, short, int, long, float, double, char hoặc boolean.
- String.
- Class hoặc một kiểu Class có tham số wildcard phù hợp.
- Một kiểu enum.
- Một annotation type.
- Mảng một chiều của một trong các kiểu hợp lệ ở trên.

Ví dụ:

~~~java
public @interface Mapping {
    String path();
    int version() default 1;
    Class<?> handler();
    HttpMethod method() default HttpMethod.GET;
    String[] tags() default {};
}
~~~

~~~java
public enum HttpMethod {
    GET, POST, PUT, DELETE
}
~~~

Không thể dùng trực tiếp List<String>, Map, Optional, BigDecimal hoặc một class tùy ý làm kiểu element. Annotation cũng không hỗ trợ mảng nhiều chiều.

Không có giá trị null cho annotation element. Nếu một thông tin có thể vắng mặt, hãy chọn một trong các cách sau:

- Cung cấp default có ý nghĩa rõ ràng, chẳng hạn chuỗi rỗng hoặc mảng rỗng.
- Dùng một sentinel value được tài liệu hóa, nếu thực sự cần.
- Tách các trường hợp thành enum hoặc annotation riêng.
- Dùng một element Class với sentinel type có chủ đích, nếu hợp đồng cần biểu diễn trạng thái chưa cấu hình.

Không nên dùng một giá trị mặc định tùy tiện khiến consumer khó phân biệt giữa không cấu hình và cấu hình hợp lệ.

## 4. Giá trị của annotation phải là hằng số phù hợp

Giá trị gán cho element không phải là biểu thức Java tùy ý được chạy lúc ứng dụng khởi động. Giá trị phải thuộc các dạng mà ngôn ngữ cho phép trong annotation:

- Hằng số compile-time cho primitive và String.
- Hằng số enum.
- Class literal như String.class hoặc IOException.class.
- Một annotation lồng nhau.
- Mảng gồm các giá trị hợp lệ tương ứng.

Ví dụ:

~~~java
public @interface CachePolicy {
    int ttlSeconds() default 60;
    Class<?> keyType() default String.class;
    CacheMode mode() default CacheMode.LOCAL;
}
~~~

Không thể gọi một phương thức để tính giá trị annotation:

~~~java
// Không hợp lệ: giá trị annotation không gọi phương thức runtime
// int ttlSeconds() default loadTtlFromConfig();
~~~

Điều này có ý nghĩa thiết kế: annotation phù hợp với metadata tĩnh, có thể đọc và phân tích trước hoặc trong lúc chạy. Nếu giá trị phải phụ thuộc vào cấu hình runtime, database hoặc trạng thái người dùng, hãy dùng một đối tượng cấu hình, provider hoặc API thay vì cố nhét giá trị động vào annotation.

## 5. Element bắt buộc, default và cú pháp value

Element không có default là bắt buộc tại mỗi nơi sử dụng annotation. Element có default có thể được bỏ qua.

~~~java
public @interface Endpoint {
    String path();
    String method() default "GET";
    boolean authenticated() default true;
}
~~~

~~~java
@Endpoint(path = "/orders")
public void listOrders() {
}

@Endpoint(
    path = "/orders",
    method = "POST",
    authenticated = false
)
public void createOrder() {
}
~~~

Nếu annotation có element tên value và các element khác có default, có thể dùng cú pháp rút gọn khi chỉ cung cấp value:

~~~java
public @interface Permission {
    String value();
    String scope() default "RESOURCE";
}

@Permission("orders:read")
public void readOrders() {
}
~~~

Cú pháp đầy đủ tương đương là @Permission(value = "orders:read"). Quy ước dùng value thường phù hợp với annotation có một giá trị chính; nếu annotation có nhiều thuộc tính quan trọng, đặt tên tường minh giúp lời gọi dễ đọc hơn.

Mặc định là một phần của hợp đồng. Ví dụ, đổi default authenticated từ true sang false có thể thay đổi hành vi của mã cũ dù các chỗ sử dụng annotation không thay đổi. Vì vậy, không nên xem default là chi tiết nội bộ.

## 6. Hợp đồng ý nghĩa của từng element

Một element cần mô tả cả kiểu dữ liệu lẫn semantics. Tên delay không đủ rõ: đó là mili giây hay giây, thời gian chờ trước lần thử đầu hay giữa các lần thử, có bao gồm thời gian thực thi hay không?

Khi thiết kế annotation, hãy xác định:

| Thành phần hợp đồng | Câu hỏi cần trả lời |
|---|---|
| Ý nghĩa | Element điều khiển hoặc mô tả điều gì? |
| Đơn vị | Millisecond, second, byte, phần trăm hay một đơn vị khác? |
| Miền hợp lệ | Giá trị tối thiểu/tối đa là gì? Có cho phép số âm hoặc 0 không? |
| Default | Khi bị bỏ qua thì hành vi cụ thể nào được áp dụng? |
| Phạm vi | Element áp dụng cho lớp, phương thức, trường hay type use? |
| Tương tác | Element này có điều kiện hoặc xung đột với element nào khác? |
| Consumer | Compiler, processor, framework hay thư viện nào diễn giải nó? |
| Thời điểm | Kiểm tra lúc compile, lúc khởi tạo hay khi gọi phương thức? |
| Lỗi | Cấu hình sai tạo compile error, startup error, warning hay runtime error? |

Một hợp đồng tốt tránh những từ mơ hồ như nhanh, lớn, mặc định hoặc tự động nếu không giải thích chính xác hành vi.

## 7. Ví dụ thiết kế annotation Retry

Giả sử ứng dụng cần đánh dấu một phương thức có thể được gọi lại khi gặp lỗi tạm thời. Annotation có thể khai báo:

~~~java
import java.io.IOException;
import java.lang.annotation.*;

public enum Backoff {
    FIXED,
    EXPONENTIAL
}
~~~

Trong mã thực tế, Backoff và Retry là hai kiểu public riêng, nên đặt chúng trong các file nguồn tương ứng hoặc điều chỉnh phạm vi truy cập nếu đặt chung một file.

~~~java
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.ANNOTATION_TYPE})
public @interface Retry {
    int maxAttempts() default 3;
    long initialDelayMillis() default 100;
    long maxDelayMillis() default 2000;
    Backoff backoff() default Backoff.FIXED;
    Class<? extends Exception>[] retryOn()
        default {IOException.class};
}
~~~

Sử dụng:

~~~java
import java.util.concurrent.TimeoutException;

@Retry(
    maxAttempts = 4,
    initialDelayMillis = 250,
    maxDelayMillis = 2000,
    backoff = Backoff.EXPONENTIAL,
    retryOn = {IOException.class, TimeoutException.class}
)
public Receipt sendPayment(Payment payment) {
    // ...
}
~~~

Chỉ nhìn kiểu và tên element vẫn chưa đủ để biết consumer phải thực hiện retry ra sao. Hợp đồng ngữ nghĩa cần định nghĩa:

- maxAttempts là tổng số lần gọi tối đa, bao gồm lần đầu; giá trị 4 có nghĩa tối đa ba lần retry.
- maxAttempts phải lớn hơn hoặc bằng 1.
- initialDelayMillis là thời gian chờ trước lần retry đầu tiên, tính bằng mili giây.
- maxDelayMillis là giới hạn trên của thời gian chờ giữa các lần retry và không được nhỏ hơn initialDelayMillis.
- FIXED dùng cùng một khoảng chờ cho mỗi lần retry.
- EXPONENTIAL tăng thời gian chờ theo cấp số nhân: nếu n bắt đầu từ 1 cho lần retry đầu tiên, thời gian chờ là initialDelayMillis nhân với 2 mũ (n - 1), nhưng không vượt maxDelayMillis.
- retryOn liệt kê các kiểu Exception được phép retry; một exception khớp khi nó là instance của một kiểu trong danh sách.
- InterruptedException, lỗi hủy tác vụ và Error không được retry theo chính sách mặc định của consumer.

Đây là ví dụ về một hợp đồng có thể kiểm tra được. Java compiler kiểm tra kiểu và cú pháp annotation, nhưng không tự đảm bảo maxAttempts >= 1 hoặc maxDelayMillis >= initialDelayMillis. Consumer hoặc annotation processor phải thực hiện các kiểm tra ngữ nghĩa đó.

## 8. @Target xác định vị trí được phép sử dụng

@Target giới hạn annotation có thể xuất hiện ở đâu. Ví dụ:

~~~java
@Target(ElementType.METHOD)
public @interface ReadOnly {
}
~~~

Annotation ReadOnly chỉ được đặt trên method declaration. Đặt nó trên field hoặc parameter sẽ gây lỗi compile.

Các ElementType thường dùng:

| ElementType | Vị trí áp dụng |
|---|---|
| TYPE | Class, interface, enum, record hoặc annotation type declaration. |
| FIELD | Field declaration, bao gồm enum constant. |
| METHOD | Method declaration. |
| PARAMETER | Formal parameter declaration. |
| CONSTRUCTOR | Constructor declaration. |
| LOCAL_VARIABLE | Local variable declaration. |
| ANNOTATION_TYPE | Annotation type declaration. |
| PACKAGE | Package declaration. |
| TYPE_PARAMETER | Khai báo type parameter. |
| TYPE_USE | Vị trí sử dụng một kiểu dữ liệu. |
| MODULE | Module declaration. |
| RECORD_COMPONENT | Record component declaration. |

RECORD_COMPONENT có từ Java 16. MODULE có từ Java 9. TYPE_USE và TYPE_PARAMETER được bổ sung trong Java 8.

Nếu không khai báo @Target, annotation có thể được dùng ở các declaration context theo quy tắc mặc định của Java, nhưng không mặc nhiên áp dụng cho mọi type-use context. Khai báo @Target tường minh giúp giới hạn cách dùng và làm hợp đồng dễ hiểu hơn.

### TYPE và TYPE_USE không giống nhau

~~~java
@Target(ElementType.TYPE)
public @interface EntityModel {
}

@Target(ElementType.TYPE_USE)
public @interface NonNull {
}

@EntityModel
class Customer {
    private @NonNull String email;
}
~~~

EntityModel mô tả declaration của lớp. NonNull ở ví dụ này gắn với type use của String. Annotation TYPE_USE có thể xuất hiện trên kiểu trả về, kiểu generic, kiểu cast hoặc các vị trí sử dụng kiểu khác theo grammar Java.

Annotation TYPE_USE không tự tạo null check. Một static analyzer, compiler plugin hoặc framework cần đọc và áp dụng semantics của nó.

## 9. @Retention quyết định metadata tồn tại bao lâu

@Retention quy định annotation được giữ ở giai đoạn nào:

| RetentionPolicy | Ý nghĩa | Cách tiêu thụ thường gặp |
|---|---|---|
| SOURCE | Chỉ có trong source; bị loại khỏi class file sau compile. | Compiler và annotation processor. |
| CLASS | Được ghi trong class file nhưng không được giữ sẵn cho reflection runtime. | Bytecode tools, post-compile analyzer hoặc công cụ build. |
| RUNTIME | Được giữ trong class file và có thể đọc bằng reflection khi chạy. | Framework, dependency injection, ORM, test engine. |

Nếu không chỉ định @Retention, mặc định là CLASS. Hãy chọn mức lưu giữ theo consumer thực tế:

- Annotation chỉ dùng để kiểm tra lúc compile có thể chọn SOURCE.
- Công cụ phân tích bytecode có thể cần CLASS.
- Framework đọc annotation qua reflection cần RUNTIME.

RUNTIME không có nghĩa annotation tự chạy. Nó chỉ có nghĩa metadata còn sẵn để code runtime đọc được.

Ví dụ đọc annotation lúc runtime:

~~~java
Method method = PaymentService.class
    .getDeclaredMethod("sendPayment", Payment.class);

Retry retry = method.getAnnotation(Retry.class);
if (retry != null) {
    int attempts = retry.maxAttempts();
}
~~~

Nếu Retry chỉ có retention CLASS hoặc SOURCE, getAnnotation(Retry.class) không cung cấp metadata runtime như mong đợi. Chọn retention sai là lỗi hợp đồng giữa người khai báo và consumer.

## 10. @Documented, @Inherited và @Repeatable

### @Documented

@Documented yêu cầu công cụ Javadoc đưa annotation vào tài liệu API được sinh ra. Nó hữu ích khi annotation là một phần hợp đồng công khai mà người dùng thư viện cần nhìn thấy.

@Documented không thay đổi cách compiler kiểm tra, không kéo dài retention và không tự tạo hành vi runtime.

### @Inherited

@Inherited cho phép annotation trên class declaration được kế thừa khi truy vấn annotation của subclass nếu subclass không khai báo annotation đó trực tiếp.

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface AuditedType {
}

@AuditedType
class BaseService {
}

class OrderService extends BaseService {
}
~~~

Với reflection, OrderService.class.getAnnotation(AuditedType.class) có thể trả về annotation được kế thừa từ BaseService.

Phạm vi của @Inherited khá hẹp:

- Chỉ áp dụng cho annotation trên class declaration.
- Không áp dụng cho method, field, constructor hoặc parameter.
- Không kế thừa annotation từ interface mà class triển khai.
- Không có nghĩa mọi annotation trên superclass đều tự động được sao chép vào subclass.

Nếu cần quy tắc kế thừa method hoặc interface, framework phải tự định nghĩa cách duyệt hierarchy và xử lý override.

### @Repeatable

@Repeatable cho phép cùng một annotation type xuất hiện nhiều lần tại cùng vị trí:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Roles.class)
public @interface Role {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Roles {
    Role[] value();
}
~~~

~~~java
@Role("reader")
@Role("writer")
class ReportService {
}
~~~

Compiler biểu diễn các annotation lặp thông qua annotation container Roles. Khi đọc bằng reflection, nên dùng getAnnotationsByType(Role.class) để lấy các annotation lặp đã được mở rộng, kể cả khi chúng được lưu qua container.

Container phải có element value trả về mảng của annotation lặp. Retention và target của container phải tương thích với annotation được lặp; các quy tắc chi tiết được Java compiler kiểm tra.

## 11. Meta-annotation và annotation tổng hợp

Meta-annotation là annotation gắn lên một annotation type để mô tả cách annotation đó được sử dụng hoặc được xử lý. @Target, @Retention, @Documented, @Inherited và @Repeatable là các meta-annotation chuẩn của Java.

Framework có thể cho phép một annotation tùy chỉnh mang các annotation khác:

~~~java
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
public @interface AuditRead {
}
~~~

Một framework có thể định nghĩa AuditRead như annotation tổng hợp, rồi khi đọc method sẽ tìm metadata trên annotation type này. Tuy nhiên, Java core không tự quy định rằng một annotation tùy chỉnh phải kế thừa hoặc hợp nhất semantics của annotation meta bên trong nó. Consumer phải triển khai quy tắc tìm kiếm, thứ tự ưu tiên và xử lý xung đột.

Đây là điểm quan trọng khi thiết kế annotation cho framework: nếu hỗ trợ composed annotation, hãy tài liệu hóa liệu consumer có tìm meta-annotation đệ quy hay chỉ đọc annotation trực tiếp.

## 12. Annotation type không tự kiểm tra mọi điều kiện ngữ nghĩa

Compiler kiểm tra nhiều lỗi cấu trúc:

- Element có kiểu hợp lệ không?
- Annotation có được dùng tại vị trí mà @Target cho phép không?
- Các element bắt buộc đã được cung cấp chưa?
- Giá trị có đúng kiểu và đúng dạng hằng số không?
- Annotation repeatable có container hợp lệ không?

Nhưng compiler Java thông thường không biết quy tắc nghiệp vụ riêng như:

- maxAttempts phải lớn hơn 0.
- maxDelayMillis phải lớn hơn hoặc bằng initialDelayMillis.
- Nếu mode là REMOTE thì endpoint phải được cấu hình.
- Hai annotation không được xuất hiện đồng thời trên cùng một method.

Các điều kiện này cần được kiểm tra bởi annotation processor, framework bootstrap validator hoặc consumer runtime. Nên quyết định sớm thời điểm báo lỗi để cấu hình sai không âm thầm đi vào production.

## 13. Consumer đọc annotation và thực thi hợp đồng

Có ba nhóm consumer phổ biến:

| Consumer | Thời điểm | Vai trò |
|---|---|---|
| Compiler hoặc annotation processor | Trong quá trình compile. | Kiểm tra metadata, phát cảnh báo/lỗi, sinh mã hoặc tài nguyên. |
| Bytecode tool | Sau compile hoặc trong build pipeline. | Đọc metadata trong class file để phân tích hoặc biến đổi bytecode. |
| Framework/runtime reflection | Khi khởi động hoặc khi ứng dụng chạy. | Tạo dependency, validate object, ánh xạ persistence, chạy test hoặc áp dụng policy. |

Một consumer tốt cần:

1. Xác định chính xác annotation type cần đọc.
2. Xác định phạm vi tìm kiếm: declared element, superclass, interface hay meta-annotation.
3. Đọc default và giá trị được cung cấp theo đúng contract.
4. Kiểm tra các tổ hợp giá trị có hợp lệ không.
5. Xác định thứ tự ưu tiên khi nhiều annotation cùng ảnh hưởng một đối tượng.
6. Báo lỗi có vị trí và thông tin đủ để sửa.
7. Không thực hiện side effect trước khi xác minh metadata cần thiết.

Ví dụ, framework retry có thể đọc @Retry trên method khi xây proxy hoặc interceptor. Consumer cần biết maxAttempts là tổng số lần thực thi hay số lần retry sau lần đầu. Nếu hai framework hiểu khác nhau, cùng annotation sẽ tạo hành vi không tương thích.

## 14. Ví dụ validator đọc annotation tùy chỉnh

Giả sử cần một annotation Range cho field số:

~~~java
import java.lang.annotation.*;

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.FIELD)
public @interface Range {
    long min();
    long max();
}
~~~

Sử dụng:

~~~java
class ProductRequest {
    @Range(min = 1, max = 100)
    int quantity;
}
~~~

Consumer reflection có thể đọc metadata:

~~~java
Field field = ProductRequest.class.getDeclaredField("quantity");
Range range = field.getAnnotation(Range.class);

if (range != null) {
    long min = range.min();
    long max = range.max();
    // Validator dùng min/max để kiểm tra giá trị thực tế.
}
~~~

Annotation chỉ cung cấp min và max. Nó không tự đọc giá trị field, không tự ép kiểu và không tự từ chối request. Validator cần định nghĩa cách hỗ trợ kiểu dữ liệu, cách xử lý null, field không truy cập được và cách trả lỗi.

Nếu annotation cho phép đặt trên nhiều kiểu field, consumer phải kiểm tra kiểu field có tương thích hay không. Ví dụ Range trên String hoặc BigDecimal cần một chính sách chuyển đổi rõ ràng; nếu không, nên giới hạn annotation chỉ cho kiểu số mà validator hỗ trợ.

## 15. Annotation processing ở thời điểm compile

Java annotation processing API cho phép processor đọc annotation trong quá trình biên dịch. Processor có thể:

- Kiểm tra quy tắc bổ sung mà compiler không biết.
- Phát diagnostic warning hoặc error gắn với element.
- Sinh source code, class hoặc resource.
- Tạo registry hoặc metadata để runtime không cần quét reflection toàn bộ classpath.

Processor thường làm việc qua các API trong javax.annotation.processing và javax.lang.model. Nó xử lý mô hình phần tử của chương trình thay vì phải tự parse source text bằng regex.

Ví dụ, processor cho @Retry có thể báo lỗi compile nếu maxAttempts nhỏ hơn 1 hoặc maxDelayMillis thấp hơn initialDelayMillis. Cách này giúp phát hiện cấu hình sai trước khi chạy ứng dụng.

Một processor nên:

- Chỉ xử lý annotation và element mà nó hỗ trợ.
- Báo lỗi rõ vị trí, element và điều kiện vi phạm.
- Không giả định mọi type đều có thể load bằng reflection trong lúc compile.
- Xử lý nhiều round khi processor sinh thêm source.
- Tránh phụ thuộc vào thứ tự xử lý không được bảo đảm.
- Có test compile riêng để xác minh diagnostic và generated output.

## 16. Reflection, hiệu năng và caching metadata

Nếu retention là RUNTIME, reflection có thể đọc annotation:

- getAnnotation lấy annotation theo quy tắc tìm kiếm của API, có thể xét kế thừa với class annotation được đánh dấu @Inherited.
- getDeclaredAnnotation chỉ lấy annotation khai báo trực tiếp trên element.
- getAnnotationsByType xử lý annotation lặp và container.
- getDeclaredAnnotationsByType chỉ xét annotation khai báo trực tiếp và mở rộng container tương ứng.

Framework cần chọn API đúng với semantics mong muốn. Dùng getAnnotation khi cần annotation kế thừa trên class; dùng getDeclaredAnnotation khi chỉ chấp nhận metadata được khai báo trực tiếp.

Reflection metadata thường không đổi trong suốt vòng đời một class đã load. Framework có thể quét và cache metadata khi khởi động thay vì lặp lại reflection cho mọi request. Cần quản lý cache phù hợp với class loader, hot reload hoặc plugin lifecycle để tránh giữ class loader cũ trong bộ nhớ.

Nếu annotation chỉ cần cho compile-time validation, chọn SOURCE hoặc processor có thể giảm nhu cầu giữ metadata runtime. Nếu runtime framework cần đọc, phải chọn RUNTIME.

## 17. Thiết kế annotation có khả năng phát triển

Annotation thường trở thành API công khai của thư viện hoặc framework. Thay đổi declaration có thể ảnh hưởng mã nguồn và binary đã biên dịch.

Một số nguyên tắc:

- Thêm element mới với default thường dễ tương thích hơn element bắt buộc mới.
- Đổi tên hoặc đổi kiểu element có thể làm mã sử dụng không biên dịch hoặc không tương thích.
- Đổi default có thể thay đổi hành vi của các annotation usage không ghi rõ element đó.
- Thu hẹp @Target có thể khiến mã hiện có không còn hợp lệ.
- Đổi retention có thể làm processor, bytecode tool hoặc runtime framework không còn nhìn thấy metadata như trước.
- Thay đổi semantics của element dù giữ nguyên kiểu vẫn có thể phá tương thích hành vi.
- Nếu annotation có repeatable container, thay đổi cấu trúc container cần được xem xét cùng annotation gốc.

Không nên thêm nhiều element chỉ vì có thể. Một annotation có quá nhiều cờ Boolean dễ tạo ra tổ hợp mâu thuẫn. Nếu cấu hình có nhiều nhánh và phụ thuộc phức tạp, một object configuration hoặc DSL có thể phù hợp hơn.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Element có tên mơ hồ như timeout | Người dùng không biết đơn vị hoặc thời điểm áp dụng. | Dùng timeoutMillis hoặc timeoutSeconds và mô tả semantics. |
| Default không được giải thích | Người dùng bỏ qua element nhưng không biết hành vi nhận được. | Ghi rõ giá trị và ý nghĩa default. |
| Không khai báo @Target | Annotation có thể xuất hiện ở nơi không có ý nghĩa. | Chỉ định target cụ thể. |
| Chọn SOURCE nhưng framework cần reflection | Runtime không đọc được annotation. | Dùng RUNTIME hoặc chuyển xử lý sang compile-time. |
| Nghĩ annotation tự tạo hành vi | Metadata tồn tại nhưng không có consumer. | Xây dựng và kiểm thử consumer. |
| Nhồi logic động vào annotation | Không thể biểu diễn giá trị phụ thuộc runtime bằng element value. | Dùng configuration object/provider. |
| Quá nhiều Boolean flag | Nhiều tổ hợp mâu thuẫn và khó kiểm tra. | Dùng enum, annotation lồng hoặc cấu trúc cấu hình khác. |
| Không xác định cách hợp nhất annotation | Framework xử lý nhiều annotation theo thứ tự không rõ. | Quy định precedence và conflict policy. |
| Dùng @Inherited cho method/interface | Kỳ vọng metadata được kế thừa sai. | Tự định nghĩa hierarchy lookup trong consumer. |
| Không kiểm tra giá trị liên quan | Annotation hợp lệ cú pháp nhưng sai nghiệp vụ. | Dùng processor hoặc startup validator. |

## 19. Kiểm thử hợp đồng annotation

Kiểm thử cần bao phủ cả declaration lẫn consumer.

### Kiểm thử cấu trúc

- Annotation có đúng @Target không?
- Retention có phù hợp với consumer không?
- Element bắt buộc và default có đúng không?
- Các kiểu element có nằm trong tập kiểu Java cho phép không?
- Repeatable container có cấu trúc hợp lệ không?

### Kiểm thử ngữ nghĩa

- Default có tạo đúng hành vi không?
- Đơn vị và miền giá trị có được kiểm tra không?
- Các element có thể tạo tổ hợp mâu thuẫn không?
- Consumer có xử lý đúng khi annotation vắng mặt không?
- Consumer có phân biệt annotation trực tiếp, kế thừa và meta-annotation không?
- Nhiều annotation lặp có được đọc đúng thứ tự và đúng semantics không?

### Kiểm thử compile-time và runtime

- Viết compile test cho cách dùng hợp lệ và không hợp lệ.
- Kiểm tra annotation processor phát đúng diagnostic.
- Kiểm tra generated source/resource nếu có.
- Kiểm tra reflection với SOURCE, CLASS và RUNTIME bằng đúng công cụ tương ứng.
- Kiểm tra getDeclaredAnnotation và getAnnotation theo yêu cầu kế thừa.
- Kiểm tra getAnnotationsByType cho annotation lặp.
- Kiểm tra tương thích khi thêm element hoặc thay default.

Với annotation dùng cho framework, nên có test end-to-end chứng minh metadata thực sự được consumer diễn giải thành hành vi mong muốn. Chỉ kiểm tra rằng annotation có thể được compile là chưa đủ.

## 20. Quy trình thiết kế một annotation

1. Xác định ý định khai báo mà annotation cần biểu đạt.
2. Xác định consumer sẽ đọc metadata và ở thời điểm nào.
3. Chọn @Target theo đúng declaration hoặc type-use context.
4. Chọn @Retention theo nhu cầu compile-time, bytecode hoặc runtime.
5. Chọn kiểu element nằm trong giới hạn của Java.
6. Định nghĩa element bắt buộc, default, đơn vị, miền giá trị và semantics.
7. Xác định quan hệ giữa các element và quy tắc xử lý tổ hợp không hợp lệ.
8. Quy định @Inherited, @Repeatable hoặc meta-annotation nếu thật sự cần.
9. Xác định cách consumer tìm, hợp nhất, cache và báo lỗi metadata.
10. Kiểm thử compile-time, reflection, hành vi framework và tương thích API.

Một annotation tốt đủ nhỏ để người dùng hiểu ngay tại vị trí sử dụng, nhưng hợp đồng đủ rõ để mọi consumer xử lý nhất quán.

## Ghi nhớ

Annotation là metadata khai báo; @interface định nghĩa các element, còn compiler, annotation processor, bytecode tool hoặc framework quyết định cách diễn giải. Kiểu element bị giới hạn bởi Java và giá trị phải thuộc các dạng hợp lệ; default, @Target và @Retention là một phần của hợp đồng công khai. @Documented ảnh hưởng tài liệu, @Inherited chỉ áp dụng cho class annotation theo quy tắc hẹp, còn @Repeatable dùng container để biểu diễn nhiều lần xuất hiện. Khi thiết kế, hãy ghi rõ ý nghĩa, đơn vị, miền giá trị, thời điểm kiểm tra, consumer và cách báo lỗi; sau đó kiểm thử cả metadata lẫn hành vi được consumer tạo ra.
