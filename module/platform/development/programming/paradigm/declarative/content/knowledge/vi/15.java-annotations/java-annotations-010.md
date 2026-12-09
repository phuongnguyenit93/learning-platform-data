# Khi nào annotation giúp rõ ý định và khi nào làm khó truy tìm hành vi?

Annotation trong Java cho phép gắn metadata vào class, method, field, parameter, type use và nhiều vị trí khác. Nhờ metadata này, compiler, annotation processor hoặc framework có thể kiểm tra, sinh mã hay thay đổi cách một thành phần được xử lý. Một annotation như @Override làm rõ ý định ngay tại nơi khai báo; @Transactional có thể yêu cầu framework bao quanh lời gọi bằng một transaction.

Annotation phù hợp với lập trình khai báo vì nó mô tả một thuộc tính, hợp đồng hoặc yêu cầu xử lý ngay trên thành phần liên quan. Tuy nhiên, annotation tự nó không thực hiện hành vi. Một consumer phải đọc và diễn giải metadata đó. Khi consumer nằm sâu trong framework, qua proxy, interceptor, reflection hoặc code generation, hành vi thực tế có thể khó lần theo từ dòng mã có annotation.

Vì vậy, câu hỏi thiết kế không chỉ là “có thể dùng annotation không?”, mà là **annotation có làm ý định dễ hiểu hơn, và người đọc có thể tìm ra thành phần nào diễn giải nó hay không?**

## 1. Annotation là metadata, không phải câu lệnh thực thi

Một annotation là cách Java biểu diễn metadata có cấu trúc:

~~~java
@Deprecated
public void oldApi() {
    // ...
}
~~~

@Deprecated đánh dấu method đã lỗi thời hoặc không còn được khuyến nghị. Annotation này không tự xóa method, không chặn lời gọi và không tự chuyển người dùng sang API mới. Compiler và công cụ phát triển có thể đọc metadata đó để cảnh báo hoặc hiển thị thông tin.

Tương tự:

- @Override nói rằng method được kỳ vọng ghi đè một method kế thừa; compiler kiểm tra điều đó.
- @SuppressWarnings yêu cầu compiler bỏ qua một số loại cảnh báo trong phạm vi được đánh dấu.
- @Entity cung cấp metadata để ORM nhận diện class là entity.
- @Valid yêu cầu validation engine kiểm tra đối tượng theo các constraint đã khai báo.
- @Transactional có thể được framework diễn giải để áp dụng transaction quanh một lời gọi phù hợp.

Trong mọi trường hợp, cần phân biệt hai phần:

1. **Khai báo:** annotation mô tả ý định hoặc metadata.
2. **Consumer:** compiler, annotation processor, runtime hoặc framework đọc metadata và quyết định hành vi.

Nếu không có consumer nào xử lý một custom annotation, nó chỉ là metadata được lưu hoặc bỏ qua theo retention policy. Đặt tên annotation là @Retry không tự tạo cơ chế retry; phải có thư viện hoặc mã ứng dụng đọc annotation đó và thực hiện chính sách retry.

## 2. Khi annotation làm rõ ý định

Annotation có giá trị nhất khi nó diễn đạt một ý nghĩa ngắn, ổn định và gắn trực tiếp với nơi áp dụng.

### Làm rõ hợp đồng của mã

~~~java
@Override
public String toString() {
    return "Order";
}
~~~

Người đọc biết method này có ý định ghi đè method từ lớp cha hoặc interface. Nếu chữ ký không khớp, compiler báo lỗi. Annotation vừa làm rõ ý định, vừa biến ý định đó thành điều kiện có thể kiểm tra.

### Đánh dấu trạng thái API

~~~java
@Deprecated(since = "2.4", forRemoval = true)
public void legacyCheckout() {
    // ...
}
~~~

Metadata cho biết API đã bị thay thế và dự kiến bị loại bỏ. IDE, compiler và tài liệu sinh tự động có thể dùng thông tin đó để giúp người dùng chuyển đổi.

### Khai báo quy tắc validation gần dữ liệu

~~~java
public class Registration {
    @NotBlank
    private String displayName;

    @Email
    private String email;

    @NotNull
    @Valid
    private Address address;
}
~~~

Các annotation đặt gần field giúp người đọc thấy hợp đồng dữ liệu ngay trong model. Validation engine là consumer, chịu trách nhiệm diễn giải các constraint và tạo violation.

### Khai báo vai trò hoặc policy

~~~java
@Entity
public class Customer {
    @Id
    private Long id;
}
~~~

ORM có thể dùng metadata để ánh xạ class và field sang cấu trúc lưu trữ. Lập trình viên mô tả vai trò của class, còn framework quản lý nhiều chi tiết ánh xạ.

Những trường hợp này có điểm chung:

- Annotation có ý nghĩa được công nhận rộng rãi trong hệ sinh thái.
- Phạm vi áp dụng dễ nhận biết.
- Consumer và quy tắc diễn giải có tài liệu.
- Hành vi phát sinh có thể kiểm tra bằng compiler, test hoặc công cụ framework.

## 3. Ba thời điểm annotation có thể được diễn giải

Không phải annotation nào cũng được xử lý cùng lúc. Retention policy xác định metadata được giữ đến đâu; consumer quyết định lúc nào đọc và dùng nó.

### SOURCE: chỉ cần trong mã nguồn

~~~java
@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.METHOD)
public @interface ReviewedByTeam {
    String value();
}
~~~

Annotation có retention SOURCE có mặt trong source code nhưng không được ghi vào class file. Nó phù hợp với thông tin phục vụ kiểm tra hoặc công cụ ở thời điểm biên dịch, khi không cần tra cứu metadata từ bytecode hay runtime.

### CLASS: giữ trong class file

~~~java
@Retention(RetentionPolicy.CLASS)
@Target(ElementType.TYPE)
public @interface GeneratedModel {
}
~~~

CLASS là retention mặc định nếu không khai báo @Retention. Metadata được ghi vào class file nhưng không được bảo đảm có thể truy cập bằng reflection runtime thông thường. Công cụ bytecode hoặc một số bước xử lý có thể sử dụng nó.

### RUNTIME: có thể đọc bằng reflection

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface FeatureModule {
    String name();
}
~~~

Với RUNTIME, annotation được giữ để chương trình có thể truy vấn qua reflection:

~~~java
FeatureModule metadata =
    CustomerModule.class.getAnnotation(FeatureModule.class);

if (metadata != null) {
    System.out.println(metadata.name());
}
~~~

Framework thường dùng runtime annotation để tìm component, đọc cấu hình, tạo dependency graph, áp dụng validation hoặc thiết lập interceptor.

### Bảng chọn retention

| Retention | Lưu ở đâu? | Khi phù hợp |
|---|---|---|
| SOURCE | Chỉ trong source | Kiểm tra lúc biên dịch, hỗ trợ lint hoặc processor |
| CLASS | Source và class file | Metadata cho công cụ xử lý bytecode hoặc bước build |
| RUNTIME | Source, class file và runtime reflection | Framework cần đọc annotation khi ứng dụng chạy |

Chọn retention theo consumer thực tế. Không nên dùng RUNTIME chỉ vì tiện nếu metadata chỉ cần cho compiler; ngược lại, framework reflection không thể đọc annotation đã bị loại khỏi class file.

## 4. @Target giới hạn nơi annotation được dùng

@Target xác định những vị trí hợp lệ:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target({
    ElementType.TYPE,
    ElementType.METHOD,
    ElementType.FIELD,
    ElementType.PARAMETER
})
public @interface MarkerMetadata {
}
~~~

Ví dụ, annotation trên có thể đặt tại class, method, field hoặc parameter. Nếu đặt ở vị trí không nằm trong target, compiler báo lỗi.

Một số ElementType thường gặp:

| ElementType | Vị trí |
|---|---|
| TYPE | Class, interface, enum, record và annotation type |
| METHOD | Method |
| FIELD | Field, gồm cả enum constant |
| PARAMETER | Tham số method hoặc constructor |
| CONSTRUCTOR | Constructor |
| ANNOTATION_TYPE | Khai báo annotation khác, dùng cho meta-annotation |
| TYPE_USE | Vị trí sử dụng kiểu dữ liệu |
| TYPE_PARAMETER | Khai báo tham số kiểu generic |
| RECORD_COMPONENT | Thành phần của record |

### TYPE_USE diễn đạt hợp đồng ở đúng vị trí kiểu

~~~java
List<@NotNull String> names;
Map<@NotBlank String, @Valid Address> addresses;
~~~

Annotation trên type use có thể diễn đạt điều kiện của kiểu ở một vị trí cụ thể, chẳng hạn phần tử của collection hoặc key/value của map. Nó hữu ích khi constraint thuộc về kiểu dữ liệu được dùng, thay vì chỉ thuộc về field chứa nó.

@Target không quyết định ai thực hiện annotation. Nó chỉ giới hạn nơi annotation có thể xuất hiện. Consumer vẫn phải có logic xử lý metadata.

## 5. Annotation có thể mang thuộc tính, nhưng không phải cấu hình tùy ý

Annotation type có thể khai báo các phần tử (annotation elements):

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface RetryPolicy {
    int maxAttempts() default 3;
    long delayMillis() default 200;
    Class<? extends Throwable>[] retryOn() default {};
}
~~~

Sử dụng:

~~~java
@RetryPolicy(
    maxAttempts = 5,
    delayMillis = 500,
    retryOn = {TimeoutException.class}
)
public void callRemoteService() {
    // ...
}
~~~

Các phần tử annotation chỉ hỗ trợ một tập kiểu giới hạn như primitive, String, Class, enum, annotation và mảng của các kiểu được phép. Annotation không phải nơi chứa object tùy ý, trạng thái thay đổi hoặc logic thực thi.

Consumer có thể đọc thuộc tính rồi áp dụng chính sách. Tuy nhiên, nếu annotation có quá nhiều thuộc tính, nhiều cờ kết hợp và nhiều ngoại lệ, ý nghĩa của nó sẽ khó hiểu:

~~~java
@RetryPolicy(
    maxAttempts = 5,
    delayMillis = 500,
    exponential = true,
    jitter = true,
    retryOn = {TimeoutException.class},
    ignoreOn = {AuthenticationException.class},
    recover = "fallbackMethod",
    transactionAware = true
)
~~~

Khai báo như vậy có thể báo hiệu rằng một annotation đang gánh quá nhiều cấu hình và ngữ nghĩa. Một object cấu hình có kiểu, file cấu hình hoặc API builder có thể phù hợp hơn nếu chính sách cần nhiều giá trị động, kế thừa, kiểm tra chéo hoặc thay đổi theo môi trường.

## 6. Custom annotation cần một consumer rõ ràng

Tạo annotation mới khá dễ. Điều khó là định nghĩa đầy đủ ai đọc nó, lúc nào đọc và hành vi nào được tạo ra.

Ví dụ annotation đánh dấu method cần audit:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target({
    ElementType.METHOD,
    ElementType.ANNOTATION_TYPE
})
public @interface Audited {
    String action();
}
~~~

Sử dụng:

~~~java
@Audited(action = "ORDER_APPROVED")
public void approveOrder(Long orderId) {
    // cập nhật trạng thái đơn hàng
}
~~~

Annotation trên chỉ lưu metadata. Để ghi audit log, hệ thống cần một consumer, chẳng hạn interceptor hoặc aspect:

~~~text
Method có @Audited
        |
        v
Framework tìm metadata
        |
        v
Interceptor bao quanh lời gọi
        |
        +----> Gọi method
        |
        v
Ghi audit event theo action
~~~

Consumer cần quy định rõ:

- Annotation được tìm trên method khai báo hay method thực thi?
- Có hỗ trợ annotation trên interface không?
- Khi method bị override, metadata của method cha có được kế thừa không?
- Audit ghi trước hay sau khi method thành công?
- Nếu method ném exception thì ghi event nào?
- Nếu ghi audit thất bại, thao tác nghiệp vụ có rollback không?
- Annotation có hoạt động với method private, final hoặc self-invocation không?

Đây là các câu hỏi về ngữ nghĩa thực thi, không thể trả lời chỉ bằng tên annotation.

## 7. Annotation processor và runtime reflection là hai cơ chế khác nhau

Có hai cách phổ biến để consumer xử lý annotation.

### Annotation processing lúc biên dịch

Annotation processor chạy trong quá trình biên dịch và có thể:

- Kiểm tra cách annotation được sử dụng.
- Phát hiện tổ hợp metadata không hợp lệ.
- Sinh source code hoặc resource.
- Tạo registry hoặc metadata phục vụ runtime.
- Phát cảnh báo có ngữ cảnh về khai báo.

Ví dụ, một processor có thể kiểm tra mọi method mang @Command phải có một kiểu trả về được hỗ trợ. Lỗi được phát hiện lúc build thay vì chờ người dùng gọi method.

Một processor được đăng ký với compiler và làm việc qua các API như javax.annotation.processing và javax.lang.model. Nó không cần chờ ứng dụng khởi động để quét class bằng reflection.

### Runtime reflection

Framework có thể quét class và truy vấn annotation khi ứng dụng chạy:

~~~java
for (Method method : OrderService.class.getDeclaredMethods()) {
    Audited audited = method.getAnnotation(Audited.class);
    if (audited != null) {
        System.out.println(
            method.getName() + " -> " + audited.action()
        );
    }
}
~~~

Reflection linh hoạt vì framework có thể đọc metadata từ class được nạp. Nhưng việc quét có chi phí khởi tạo, cần xử lý classpath/module access và có thể khiến lỗi cấu hình chỉ xuất hiện khi ứng dụng khởi động hoặc khi một đường chạy được gọi.

### So sánh

| Khía cạnh | Annotation processor | Runtime reflection |
|---|---|---|
| Thời điểm | Build/compile time | Khi ứng dụng chạy |
| Đầu vào | Element và TypeMirror trong model biên dịch | Class, Method, Field và annotation đã nạp |
| Kết quả | Diagnostic, source/resource được sinh | Đăng ký component, cấu hình runtime, điều phối lời gọi |
| Lỗi thường phát hiện | Sai cách khai báo, thiếu metadata | Sai wiring, thiếu component, hành vi framework |
| Chi phí | Tăng thời gian build | Có thể tăng startup hoặc chi phí quét |
| Khả năng quan sát | Thường thấy trong log build và mã sinh | Cần trace framework, log hoặc debugger |

Một hệ thống có thể dùng cả hai: processor xác thực annotation và sinh registry; runtime nạp registry để tránh quét toàn bộ classpath.

## 8. Meta-annotation và annotation tổng hợp

Annotation có thể được đặt trên khai báo annotation khác. Đây là meta-annotation. Những meta-annotation chuẩn như @Retention, @Target và @Documented điều khiển cách annotation hoạt động.

Framework cũng có thể cho phép định nghĩa annotation tùy chỉnh mang metadata của annotation khác (meta-annotation), hoặc kết hợp nhiều metadata thành một hợp đồng:

~~~java
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@Audited(action = "PAYMENT")
public @interface AuditedPayment {
}
~~~

Khi framework hỗ trợ tìm metadata tổng hợp, một annotation @AuditedPayment có thể mang ý nghĩa audit của hành động thanh toán. Điều này giúp giảm lặp lại và đặt tên một hợp đồng có ý nghĩa nghiệp vụ. Nếu muốn ghép thêm transaction hoặc policy khác, annotation thành phần cũng phải cho phép dùng tại ANNOTATION_TYPE và consumer phải hỗ trợ đọc, hợp nhất metadata đó.

Nhưng annotation tổng hợp cũng có thể che khuất hành vi. Người đọc thấy @AuditedPayment nhưng không biết nó bao gồm những metadata nào nếu không đi đến định nghĩa. Khi nhiều lớp annotation lồng nhau, việc truy tìm policy thực tế trở nên khó hơn.

Nên dùng annotation tổng hợp khi:

- Tổ hợp có ý nghĩa nghiệp vụ ổn định.
- Các thành phần thường được dùng cùng nhau.
- Tên annotation diễn đạt đúng hợp đồng.
- Framework có quy tắc meta-annotation được tài liệu hóa.
- IDE hoặc công cụ nội bộ giúp truy tìm định nghĩa.

Không nên tạo annotation tổng hợp chỉ để rút ngắn vài dòng nếu nó che giấu các hành vi khác nhau hoặc làm khó cấu hình từng phần.

## 9. @Inherited không có nghĩa mọi annotation đều được kế thừa

Một hiểu lầm thường gặp là annotation trên class cha tự động xuất hiện trên class con. Điều đó không đúng với mọi annotation.

@Inherited chỉ áp dụng cho annotation có target TYPE và chỉ ảnh hưởng đến việc truy vấn annotation trên class khi class con kế thừa class cha. Nó không làm annotation được kế thừa qua interface, method, field hoặc parameter.

Ví dụ:

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface InternalComponent {
}

@InternalComponent
public class BaseHandler {
}

public class OrderHandler extends BaseHandler {
}
~~~

Khi truy vấn annotation trên OrderHandler theo API reflection phù hợp, metadata @InternalComponent có thể được nhìn thấy từ BaseHandler do @Inherited.

Nếu annotation không có @Inherited, truy vấn annotation trực tiếp trên subclass không tự động tìm metadata ở superclass. Với method override hoặc interface method, framework có thể định nghĩa quy tắc tìm kiếm riêng; không nên suy ra hành vi chỉ từ @Inherited.

Khi viết framework hoặc custom scanner, cần quyết định rõ:

- Chỉ đọc annotation khai báo trực tiếp?
- Tìm trên superclass?
- Tìm trên interface?
- Nếu nhiều nơi cùng khai báo thì ưu tiên nơi nào?
- Có hợp nhất thuộc tính hay chọn một khai báo?

Đây là hợp đồng của consumer, không phải hành vi kế thừa chung của mọi annotation.

## 10. Repeatable annotation: nhiều khai báo trên cùng một phần tử

@Repeatable cho phép gắn nhiều annotation cùng loại lên một phần tử:

~~~java
@Repeatable(Roles.class)
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Role {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Roles {
    Role[] value();
}
~~~

Sử dụng:

~~~java
@Role("READER")
@Role("AUDITOR")
public class ReportService {
}
~~~

Khi đọc bằng reflection, nên dùng API hỗ trợ repeatable annotation như getAnnotationsByType để nhận các annotation lặp, thay vì giả định chỉ có một annotation trực tiếp. Container Roles là một phần của cơ chế biểu diễn.

Repeatable hữu ích khi nhiều giá trị cùng loại có ý nghĩa độc lập. Nếu các khai báo phụ thuộc lẫn nhau hoặc có quy tắc ưu tiên phức tạp, một cấu hình có cấu trúc có thể rõ ràng hơn.

## 11. Khi annotation làm hành vi khó truy tìm

Annotation trở nên khó hiểu khi metadata tạo ra hành vi không nhìn thấy trong luồng gọi thông thường.

### Hành vi được kích hoạt ở nơi khác

~~~java
@Transactional
public void placeOrder() {
    // mã nghiệp vụ
}
~~~

Method không thể hiện trực tiếp lệnh bắt đầu transaction, commit hay rollback. Framework có thể dùng proxy/interceptor để bao quanh lời gọi. Khi debug, người đọc phải tìm cấu hình transaction, cách proxy được tạo và điều kiện method được intercept.

Với Spring proxy-based transaction management, lời gọi đi qua proxy mới được áp dụng advice tương ứng. Một lời gọi nội bộ từ method này sang method khác trên cùng object (self-invocation) thường không đi qua proxy, nên annotation trên method được gọi nội bộ có thể không tạo transaction mới như người viết mong đợi. Đây là ví dụ cho thấy ngữ nghĩa phụ thuộc cơ chế của framework.

### Hành vi bị phân tán qua nhiều annotation

Một method có thể mang @Transactional, @Async, @Cacheable và custom annotation. Mỗi annotation có thể được một interceptor khác nhau xử lý. Thứ tự thực thi giữa chúng có thể ảnh hưởng transaction boundary, thread, cache key và lỗi.

Nếu framework cho phép cấu hình order, cần ghi rõ và kiểm thử thứ tự đó. Không nên giả định thứ tự annotation trên source code là thứ tự interceptor chạy.

### Hành vi nằm trong meta-annotation

Một annotation tổng hợp có thể ẩn nhiều policy. Nếu tên không mô tả đúng tác động, người đọc khó nhận ra rằng một method đang mở transaction, ghi audit, cache hoặc yêu cầu quyền.

### Annotation trên interface hoặc superclass

Scanner của framework có thể tìm annotation theo quy tắc khác reflection trực tiếp. Một annotation đặt trên interface có thể được framework nhận diện, nhưng API reflection gọi trên implementation method không nhất thiết trả về annotation đó.

### Annotation chỉ được kiểm tra ở một đường chạy

Một custom annotation có thể được framework đọc lười khi method được gọi lần đầu. Lỗi thiếu cấu hình có thể không xuất hiện lúc startup mà chỉ xuất hiện ở production khi một đường chạy hiếm được kích hoạt.

## 12. Dấu hiệu annotation đang bị lạm dụng

Hãy xem xét lại thiết kế nếu gặp các dấu hiệu sau:

- Tên annotation chung chung như @Process, @Handle hoặc @Magic.
- Một annotation có nhiều thuộc tính boolean tạo ra nhiều chế độ khó nhớ.
- Ý nghĩa thay đổi theo package, profile hoặc thứ tự khai báo.
- Người đọc phải tìm nhiều interceptor mới biết hành vi thực tế.
- Không rõ annotation được đọc lúc compile, startup hay mỗi lần gọi.
- Không có cách kiểm tra metadata hoặc xem cấu hình hiệu lực.
- Annotation được dùng để thay thế một object cấu hình cần dữ liệu động.
- Một custom annotation chỉ được một đoạn code đọc nhưng không có test chứng minh consumer hoạt động.
- Annotation đặt ở superclass/interface nhưng quy tắc kế thừa không được ghi rõ.
- Hai annotation cùng tác động một method nhưng không có quy tắc phối hợp.

Annotation không tự động làm code declarative theo nghĩa dễ hiểu. Nếu metadata phân tán, ngữ nghĩa ẩn và consumer khó tìm, nó có thể tạo ra một hệ thống khó đọc hơn mã imperative tường minh.

## 13. Khi nào nên chọn annotation, cấu hình hoặc API tường minh?

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Đánh dấu hợp đồng tĩnh gắn với khai báo | Annotation | Ý định nằm cạnh class/method/field |
| Compiler cần kiểm tra cách dùng | Annotation + processor/compiler | Có thể phát hiện lỗi sớm |
| Framework cần đọc metadata lúc startup | Runtime annotation | Hỗ trợ discovery và wiring |
| Giá trị thay đổi theo môi trường | Config file hoặc config object | Có thể nạp và override theo profile |
| Chính sách có nhiều tham số động | Config object hoặc builder | Có kiểu, validation và composition rõ |
| Luồng xử lý cần nhìn thấy từng bước | API hoặc code imperative | Dễ đọc trình tự và xử lý lỗi |
| Quy tắc nghiệp vụ có thể kiểm tra độc lập | Policy/constraint model | Có thể validate và test mà không phụ thuộc framework |

Một nguyên tắc thực tế: dùng annotation cho metadata tĩnh, ngắn, gắn với khai báo và có consumer rõ ràng. Dùng cấu hình hoặc API tường minh khi dữ liệu cần thay đổi theo môi trường, có nhiều tham số, cần merge hoặc cần được quản lý độc lập với mã nguồn.

## 14. Thiết kế custom annotation dễ hiểu và dễ kiểm tra

Khi thật sự cần annotation riêng, nên xác định hợp đồng trước khi viết:

1. Annotation biểu đạt một ý nghĩa duy nhất nào?
2. Nó hợp lệ ở vị trí nào? Khai báo @Target đủ hẹp chưa?
3. Consumer cần đọc lúc compile, build hay runtime?
4. Retention policy có khớp thời điểm đọc không?
5. Những thuộc tính nào là bắt buộc, mặc định và có miền giá trị nào?
6. Annotation có thể lặp lại không?
7. Có cần meta-annotation hoặc composition không?
8. Quy tắc tìm kiếm trên superclass/interface/override là gì?
9. Khi nhiều annotation xung đột, ai thắng hoặc hệ thống báo lỗi?
10. Người vận hành có thể quan sát metadata hiệu lực ở đâu?

### Ví dụ một annotation có hợp đồng nhỏ

~~~java
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface RequiresPermission {
    String value();
}
~~~

Consumer cần định nghĩa cách kiểm tra quyền. Một test nên xác nhận:

- Method có annotation bị từ chối khi principal thiếu quyền.
- Method được gọi khi principal có quyền.
- Metadata được tìm thấy theo quy tắc inheritance đã chọn.
- Method không có annotation được xử lý theo policy mặc định.
- Lỗi từ permission service được xử lý rõ ràng.

Nếu không có test consumer, annotation mới chỉ là hình thức khai báo chưa chứng minh được tác dụng.

## 15. Quy trình truy tìm hành vi do annotation kích hoạt

Khi thấy một class hoặc method có annotation nhưng hành vi không rõ, có thể lần theo theo thứ tự:

1. Mở định nghĩa annotation và đọc JavaDoc, @Target, @Retention cùng các thuộc tính.
2. Tìm consumer bằng cách tìm tên annotation trong codebase, gồm processor, scanner, interceptor, aspect và registry.
3. Xác định thời điểm đọc: compile time, startup hay runtime.
4. Kiểm tra metadata có được kế thừa hoặc hợp nhất từ superclass/interface/meta-annotation không.
5. Xem framework tạo proxy, wrapper hoặc mã sinh nào quanh thành phần đó.
6. Kiểm tra điều kiện kích hoạt: lời gọi phải đi qua proxy, component có được scan, profile có bật không.
7. Xem thứ tự interceptor/advice và cách xử lý exception.
8. Đặt breakpoint tại consumer hoặc interceptor, không chỉ tại method nghiệp vụ.
9. Kiểm tra log startup, generated source, bytecode hoặc metadata registry nếu phù hợp.
10. Viết integration test tái hiện đường gọi thật, gồm trường hợp method được gọi nội bộ hoặc qua interface nếu có.

Đối với framework phổ biến, tài liệu framework thường mô tả rõ giới hạn proxy, annotation inheritance và thứ tự advice. Không nên suy đoán hành vi chỉ từ tên annotation hoặc vị trí nó xuất hiện.

## 16. So sánh cùng một ý định bằng annotation và code tường minh

Giả sử cần ghi audit khi duyệt đơn hàng.

### Cách tường minh

~~~java
public void approveOrder(Long orderId) {
    orderRepository.markApproved(orderId);
    auditService.record("ORDER_APPROVED", orderId);
}
~~~

Ưu điểm là luồng gọi và thứ tự dễ nhìn thấy. Người đọc thấy ngay audit được ghi sau thao tác cập nhật. Nhược điểm là logic audit có thể bị lặp ở nhiều method và khó bảo đảm mọi đường gọi đều thực hiện.

### Cách khai báo bằng annotation

~~~java
@Audited(action = "ORDER_APPROVED")
public void approveOrder(Long orderId) {
    orderRepository.markApproved(orderId);
}
~~~

Ưu điểm là ý định audit nằm cạnh method và có thể áp dụng thống nhất qua interceptor. Nhược điểm là thứ tự, xử lý lỗi, điều kiện proxy và transaction boundary nằm trong consumer.

Không có cách nào luôn tốt hơn. Nếu audit là phần bắt buộc của use case và thứ tự ảnh hưởng tính đúng đắn, code tường minh hoặc domain event có thể dễ hiểu hơn. Nếu audit là cross-cutting concern có policy thống nhất và framework được kiểm soát tốt, annotation có thể giảm lặp mà vẫn rõ ràng.

Một thiết kế tốt phải cho phép người đọc trả lời: audit xảy ra trước hay sau commit? Nếu transaction rollback thì audit event có được giữ không? Nếu ghi audit thất bại thì nghiệp vụ có thất bại không? Các câu hỏi này cần được trả lời trong consumer contract và test.

## 17. Kiểm thử và quan sát hành vi annotation

Kiểm thử annotation cần nhiều hơn việc xác nhận annotation tồn tại trên reflection.

### Các lớp kiểm thử

| Loại kiểm thử | Điều cần xác nhận |
|---|---|
| Compile-time test | Compiler/processor chấp nhận khai báo hợp lệ và từ chối khai báo sai |
| Metadata test | Target, retention, attributes và repeatable behavior đúng |
| Consumer unit test | Processor/interceptor diễn giải metadata đúng |
| Integration test | Framework scan, proxy, transaction hoặc validation hoạt động trên đường gọi thật |
| Negative test | Annotation thiếu, xung đột hoặc đặt sai vị trí tạo lỗi rõ ràng |
| Compatibility test | Nâng phiên bản framework/provider không làm đổi ngữ nghĩa ngoài dự kiến |

### Quan sát trong môi trường chạy

Với annotation tạo hành vi gián tiếp, nên có cách xem:

- Annotation/metadata nào được phát hiện?
- Component hoặc method nào được đăng ký?
- Interceptor nào đang áp dụng?
- Cấu hình hiệu lực và thứ tự advice là gì?
- Một lời gọi có đi qua proxy không?
- Vì sao một annotation bị bỏ qua?

Log không nên chỉ ghi “annotation found”. Cần ghi thông tin hữu ích về quyết định của consumer mà không làm lộ dữ liệu nhạy cảm.

## Kết luận

Annotation làm rõ ý định khi nó biểu đạt một metadata ngắn, ổn định, gắn đúng vị trí và được compiler hoặc framework diễn giải theo hợp đồng có tài liệu. @Override, @Deprecated, @Valid và các annotation vai trò của framework là những ví dụ quen thuộc. Annotation trở nên khó truy tìm khi consumer ẩn trong reflection, proxy, interceptor hoặc meta-annotation; khi quy tắc kế thừa, thứ tự và điều kiện kích hoạt không rõ; hoặc khi một annotation gánh quá nhiều cấu hình. Hãy xác định retention, target, consumer và thời điểm xử lý; kiểm thử hành vi trên đường gọi thật; dùng cấu hình hoặc code tường minh khi chính sách quá động hay phức tạp. Khi người đọc có thể đi từ annotation đến consumer và quan sát được tác động của nó, metadata khai báo sẽ tăng tính rõ ràng thay vì tạo thêm “phép thuật” khó debug.
