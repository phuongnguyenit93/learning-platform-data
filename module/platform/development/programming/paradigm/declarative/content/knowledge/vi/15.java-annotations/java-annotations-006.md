# Đọc metadata bằng reflection và chi phí xử lý khi chạy

## 1. Annotation là metadata gắn với chương trình

Trong Java, annotation cho phép gắn metadata vào class, method, field, parameter, package, module, type use và một số vị trí khác. Annotation mô tả thông tin có cấu trúc để compiler, công cụ build, framework hoặc ứng dụng đọc và sử dụng.

Ví dụ:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Feature {
    String name();
    boolean enabled() default true;
}
~~~

Có thể gắn annotation vào một class:

~~~java
@Feature(name = "checkout", enabled = true)
public class CheckoutService {
}
~~~

Annotation không tự thực hiện hành vi. Nó cung cấp metadata. Một framework có thể đọc metadata này bằng reflection rồi đăng ký service, tạo route, áp dụng policy hoặc cấu hình dependency injection.

Ví dụ, annotation mô tả một route:

~~~java
@HttpEndpoint(method = "GET", path = "/orders")
public List<Order> listOrders() {
    return orderService.findAll();
}
~~~

Framework cần tìm method có annotation, đọc method và path, sau đó tạo bảng định tuyến. Người viết khai báo ý định bằng annotation; framework quyết định cách ánh xạ request tới method.

Trong phạm vi lập trình khai báo, annotation là một dạng metadata có cấu trúc. Reflection là một trong những cơ chế để đọc metadata đó khi chương trình đang chạy.

## 2. Reflection là gì?

Reflection là khả năng một chương trình quan sát cấu trúc và tương tác với các thành phần của chính nó trong runtime. Java cung cấp các API trong package java.lang.reflect và các kiểu liên quan trong java.lang.

Thông qua reflection, chương trình có thể:

- Lấy đối tượng Class đại diện cho một kiểu.
- Đọc annotation trên class, method, field, constructor và parameter.
- Liệt kê method, field, constructor và kiểu cha.
- Đọc modifier, generic type và thông tin kiểu.
- Gọi method hoặc truy cập field theo metadata.
- Tạo object bằng constructor được tìm thấy lúc chạy.
- Kiểm tra thông tin về record component và annotated type.

Ví dụ đọc annotation trên class:

~~~java
Feature feature = CheckoutService.class.getAnnotation(Feature.class);

if (feature != null && feature.enabled()) {
    System.out.println("Register feature: " + feature.name());
}
~~~

Đối tượng Class là điểm bắt đầu phổ biến. Nó đại diện cho kiểu đã được class loader nạp, không phải một object instance cụ thể.

Reflection có thể hữu ích cho framework tổng quát, plugin, serializer, dependency injection, test runner và hệ thống cấu hình. Với logic nghiệp vụ thông thường, gọi trực tiếp method hoặc truy cập dữ liệu có kiểu thường dễ đọc và an toàn hơn.

## 3. Retention quyết định metadata còn ở đâu

Annotation có meta-annotation Retention để chỉ định vòng đời metadata:

~~~java
public enum RetentionPolicy {
    SOURCE,
    CLASS,
    RUNTIME
}
~~~

| Retention | Có trong source | Có trong class file | Đọc bằng core reflection lúc chạy |
| --- | --- | --- | --- |
| SOURCE | Có | Không | Không |
| CLASS | Có | Có | Không |
| RUNTIME | Có | Có | Có |

### SOURCE

Annotation chỉ tồn tại trong mã nguồn và bị loại bỏ khỏi class file sau biên dịch. Nó phù hợp với thông tin phục vụ compiler, lint hoặc annotation processor.

Ví dụ:

~~~java
@Retention(RetentionPolicy.SOURCE)
public @interface GeneratedFromSchema {
}
~~~

Một annotation processor có thể đọc annotation này trong quá trình compile và sinh mã. Ứng dụng chạy sau khi biên dịch không thể dùng Class.getAnnotation để đọc annotation SOURCE.

### CLASS

Metadata được ghi vào class file nhưng không được cung cấp qua reflection runtime thông thường. Đây là retention mặc định nếu annotation không khai báo @Retention.

CLASS hữu ích khi công cụ xử lý bytecode hoặc build cần metadata nhưng ứng dụng không cần đọc annotation lúc chạy.

### RUNTIME

Metadata được lưu trong class file và có thể đọc bằng reflection. Nếu framework cần tìm annotation trong runtime để cấu hình hành vi, annotation phải có retention RUNTIME.

Ví dụ:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface TransactionalAction {
}
~~~

Nếu quên RUNTIME, lời gọi getAnnotation có thể trả null dù source code có annotation. Đây là lỗi thiết kế thường gặp khi framework tự tạo annotation.

## 4. Target quy định vị trí có thể gắn annotation

Meta-annotation Target giới hạn những vị trí hợp lệ:

~~~java
@Target({
    ElementType.TYPE,
    ElementType.METHOD,
    ElementType.FIELD
})
public @interface Audited {
}
~~~

Một số ElementType phổ biến:

| ElementType | Vị trí |
| --- | --- |
| TYPE | Class, interface, enum, annotation interface |
| METHOD | Method |
| FIELD | Field |
| CONSTRUCTOR | Constructor |
| PARAMETER | Parameter |
| LOCAL_VARIABLE | Biến cục bộ |
| ANNOTATION_TYPE | Annotation interface |
| PACKAGE | Package |
| MODULE | Module |
| TYPE_USE | Vị trí sử dụng kiểu |
| TYPE_PARAMETER | Khai báo tham số kiểu |
| RECORD_COMPONENT | Thành phần record |

Target chỉ nói annotation được phép xuất hiện ở đâu. Nó không quyết định annotation có được giữ trong class file hay đọc được lúc chạy; việc đó thuộc Retention.

Nếu không khai báo Target, annotation có thể được dùng ở nhiều declaration context theo quy tắc của Java. Khi thiết kế annotation cho framework, nên giới hạn target để compiler phát hiện cách dùng sai sớm.

## 5. Đọc annotation trên Class

Class triển khai AnnotatedElement nên có các phương thức đọc annotation:

~~~java
Feature declared = CheckoutService.class.getDeclaredAnnotation(Feature.class);
Feature visible = CheckoutService.class.getAnnotation(Feature.class);
Annotation[] all = CheckoutService.class.getAnnotations();
Annotation[] declaredAll = CheckoutService.class.getDeclaredAnnotations();
~~~

Ý nghĩa:

- getAnnotation tìm annotation theo kiểu yêu cầu; với Class, nó có thể xét annotation kế thừa theo quy tắc @Inherited.
- getDeclaredAnnotation chỉ tìm annotation khai báo trực tiếp trên class.
- getAnnotations trả các annotation hiện diện trên element theo quy tắc API, gồm annotation kế thừa nếu áp dụng.
- getDeclaredAnnotations chỉ trả annotation khai báo trực tiếp.

Thứ tự các annotation trong mảng không nên được xem là thứ tự ưu tiên nghiệp vụ, trừ khi hợp đồng của framework tự định nghĩa quy tắc riêng.

Một ví dụ:

~~~java
for (Annotation annotation : CheckoutService.class.getDeclaredAnnotations()) {
    System.out.println(annotation.annotationType().getName());
}
~~~

Không nên quét mọi annotation rồi suy đoán hành vi theo tên đơn giản. Hãy so sánh đúng annotation type hoặc kiểm tra metadata theo hợp đồng đã định nghĩa.

## 6. Đọc annotation trên Field

Field reflection cho phép đọc annotation gắn trực tiếp với field:

~~~java
public class Customer {
    @NotBlank
    private String email;
}
~~~

Đọc metadata:

~~~java
Field email = Customer.class.getDeclaredField("email");
NotBlank rule = email.getDeclaredAnnotation(NotBlank.class);
~~~

getDeclaredFields trả về các field được khai báo trực tiếp trên class. getFields chỉ trả về field public có thể truy cập theo quy tắc kế thừa của Java. Không nên nhầm hai API này khi framework cần đọc cả field private.

Thứ tự field trả về không được bảo đảm theo thứ tự khai báo trong source. Nếu framework cần thứ tự xử lý ổn định, phải định nghĩa thứ tự riêng thay vì dựa vào mảng reflection.

## 7. Đọc annotation trên Method và Constructor

Method có thể chứa annotation mô tả route, transaction, authorization, mapping hoặc quy tắc thực thi:

~~~java
public class OrderController {
    @HttpEndpoint(method = "GET", path = "/orders")
    public List<Order> list() {
        return List.of();
    }
}
~~~

Đọc method:

~~~java
for (Method method : OrderController.class.getDeclaredMethods()) {
    HttpEndpoint endpoint = method.getDeclaredAnnotation(HttpEndpoint.class);
    if (endpoint != null) {
        System.out.println(endpoint.method() + " " + endpoint.path());
    }
}
~~~

getDeclaredMethods chỉ trả method được khai báo trực tiếp. getMethods trả method public có thể truy cập, bao gồm các method kế thừa. Cần chọn API theo đúng phạm vi framework muốn quét.

Constructor cũng là AnnotatedElement:

~~~java
Constructor<?> constructor =
    OrderService.class.getDeclaredConstructor(OrderRepository.class);

Inject inject = constructor.getDeclaredAnnotation(Inject.class);
~~~

Không nên giả định một class chỉ có một constructor. Framework cần quy định rõ cách chọn constructor, ví dụ constructor được đánh dấu, constructor duy nhất hoặc một quy tắc ưu tiên cụ thể.

## 8. Đọc annotation trên Parameter

Parameter có thể được đánh dấu để mô tả binding, validation hoặc injection:

~~~java
public void createOrder(
    @RequestBody CreateOrderRequest request,
    @CurrentUser User user
) {
}
~~~

Đọc annotation:

~~~java
Method method = OrderController.class.getDeclaredMethod(
    "createOrder",
    CreateOrderRequest.class,
    User.class
);

for (Parameter parameter : method.getParameters()) {
    for (Annotation annotation : parameter.getDeclaredAnnotations()) {
        System.out.println(annotation.annotationType().getSimpleName());
    }
}
~~~

Tên parameter không phải lúc nào cũng có trong class file. Để đọc tên nguồn bằng Parameter.getName, chương trình thường cần biên dịch với tùy chọn -parameters. Parameter.isNamePresent cho biết tên có được lưu hay không.

Framework không nên dựa vào tên parameter nếu build không bảo đảm metadata này. Annotation hoặc cấu hình tường minh thường là hợp đồng ổn định hơn.

## 9. Annotation trên type use khác annotation trên declaration

Java hỗ trợ TYPE_USE để gắn annotation vào vị trí sử dụng kiểu:

~~~java
List<@NonNull String> names;
~~~

Annotation này nằm trên kiểu phần tử String trong generic type, không đơn thuần là annotation trên field declaration. Vì vậy, gọi Field.getAnnotation(NonNull.class) không nhất thiết trả về annotation type-use đó.

Đọc annotated type:

~~~java
Field field = Example.class.getDeclaredField("names");
AnnotatedType annotatedType = field.getAnnotatedType();

if (annotatedType instanceof AnnotatedParameterizedType parameterized) {
    AnnotatedType[] arguments = parameterized.getAnnotatedActualTypeArguments();
    Annotation[] annotations = arguments[0].getAnnotations();
}
~~~

Java có các kiểu AnnotatedType chuyên biệt cho array, parameterized type, wildcard và type variable. Framework cần duyệt đúng cấu trúc nếu muốn đọc annotation ở sâu trong generic type.

## 10. Annotation trên Record Component

Từ Java 16, record component có thể được truy cập qua RecordComponent:

~~~java
public record UserRequest(
    @NotBlank String username,
    @Email String email
) {
}
~~~

Đọc metadata:

~~~java
for (RecordComponent component : UserRequest.class.getRecordComponents()) {
    System.out.println(component.getName());
    for (Annotation annotation : component.getDeclaredAnnotations()) {
        System.out.println(annotation.annotationType().getSimpleName());
    }
}
~~~

Record component có liên hệ với field, accessor và canonical constructor parameter. Annotation được propagate tới những vị trí đó theo target và quy tắc áp dụng của Java. Framework nên xác định nó đang đọc metadata ở abstraction nào để tránh xử lý lặp cùng một quy tắc.

## 11. @Inherited chỉ áp dụng cho annotation trên class

@Inherited cho phép annotation type được kế thừa khi đọc annotation trên class con nếu class con không khai báo annotation đó trực tiếp:

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Audited {
}
~~~

Ví dụ:

~~~java
@Audited
class BaseService {
}

class PaymentService extends BaseService {
}
~~~

PaymentService.class.getAnnotation(Audited.class) có thể tìm thấy annotation được kế thừa. Nhưng getDeclaredAnnotation trên PaymentService trả null vì class con không khai báo trực tiếp.

Các giới hạn quan trọng:

- @Inherited chỉ áp dụng cho annotation trên class.
- Annotation trên interface không được kế thừa theo cơ chế này.
- Annotation trên method, field và parameter không tự động kế thừa.
- Nếu class con khai báo annotation cùng loại, annotation trực tiếp được dùng thay cho annotation ở superclass theo quy tắc lookup.

Không nên giả định annotation metadata hoạt động giống cơ chế kế thừa method hoặc field của Java.

## 12. Repeatable annotation và container

Một annotation có thể được khai báo repeatable để xuất hiện nhiều lần trên cùng một element:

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
@Role("reader")
@Role("auditor")
class ReportService {
}
~~~

Để đọc tất cả annotation theo kiểu Role, dùng getAnnotationsByType hoặc getDeclaredAnnotationsByType:

~~~java
Role[] roles = ReportService.class.getDeclaredAnnotationsByType(Role.class);
~~~

Các API ByType xử lý container repeatable theo quy tắc của Java. Nếu dùng getDeclaredAnnotation(Role.class) hoặc chỉ duyệt mảng annotation thô, framework có thể không thấy từng Role như mong đợi vì class file có thể biểu diễn chúng thông qua container Roles.

## 13. Meta-annotation và cách framework tìm quy tắc

Annotation cũng có thể được gắn annotation khác. Ví dụ một annotation chuyên biệt được đánh dấu là transaction:

~~~java
@Transactional
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
public @interface ReadOnlyTransaction {
}
~~~

Một framework có thể đọc ReadOnlyTransaction rồi tìm metadata Transactional trên annotation type để biết quy tắc gốc.

Tuy nhiên, Java core reflection không tự động duyệt toàn bộ meta-annotation theo cách đệ quy để tạo một mô hình hợp nhất. Framework phải định nghĩa:

- Có tìm meta-annotation hay không.
- Tìm sâu bao nhiêu cấp.
- Cách xử lý vòng lặp giữa annotation type.
- Annotation trực tiếp có ưu tiên hơn annotation meta hay không.
- Cách hợp nhất thuộc tính và default value.
- Annotation kế thừa có tham gia vào quy tắc meta không.

Nếu có nhiều đường meta-annotation cùng đưa tới một cấu hình, cần quy tắc giải quyết xung đột. Không nên để kết quả phụ thuộc thứ tự reflection trả về.

## 14. Annotation instance là đối tượng metadata do runtime cung cấp

Khi gọi getAnnotation, chương trình nhận một object triển khai annotation interface. Runtime cung cấp hành vi đọc các phần tử annotation như name(), enabled() hoặc handler().

~~~java
Feature feature = CheckoutService.class.getAnnotation(Feature.class);

if (feature != null) {
    String name = feature.name();
    boolean enabled = feature.enabled();
}
~~~

Chương trình chỉ nên phụ thuộc vào annotation interface và các giá trị được đặc tả. Không ép kiểu annotation instance sang một class triển khai nội bộ hoặc giả định runtime phải dùng một kiểu proxy cụ thể.

Annotation interface có các phương thức thành phần không tham số. Giá trị trả về được giới hạn trong các kiểu được Java cho phép đối với annotation: primitive, String, Class, enum, annotation hoặc mảng một chiều của các kiểu hợp lệ đó.

Không thể khai báo annotation element trả về List, Map hoặc một object tùy ý. Nếu cần cấu trúc phức tạp, annotation có thể tham chiếu tới class xử lý hoặc dùng nhiều annotation kết hợp.

### Default value

Nếu annotation element có default value và người dùng không chỉ định, lời gọi accessor trả về giá trị mặc định:

~~~java
public @interface Feature {
    String name();
    boolean enabled() default true;
}
~~~

Với @Feature(name = "checkout"), feature.enabled() trả true. Default value được lấy từ định nghĩa annotation hiện tại. Thay đổi default trong một phiên bản thư viện có thể làm thay đổi hành vi của class đã biên dịch trước đó mà không cần biên dịch lại class sử dụng annotation. Vì vậy, default value là một phần của hợp đồng tương thích.

## 15. Những lỗi có thể phát sinh khi đọc annotation

Annotation metadata có thể tham chiếu tới kiểu hoặc enum không còn tồn tại trong runtime. Khi đọc hoặc truy cập giá trị, có thể gặp các lỗi như:

- TypeNotPresentException khi kiểu được tham chiếu không thể tìm thấy.
- EnumConstantNotPresentException khi enum constant không còn tồn tại.
- IncompleteAnnotationException khi thiếu phần tử bắt buộc trong metadata.
- AnnotationFormatError khi annotation trong class file không hợp lệ.
- LinkageError hoặc lỗi nạp lớp khác khi có vấn đề về class loader và dependency.

Không nên bắt mọi Throwable rồi âm thầm bỏ qua annotation. Điều đó có thể làm framework khởi động với cấu hình thiếu mà không ai biết.

Một chính sách phù hợp có thể là:

- Annotation bắt buộc để đăng ký route hoặc security policy: fail startup với thông báo rõ.
- Annotation tùy chọn của plugin: ghi lỗi có cấu trúc và bỏ plugin đó nếu hợp đồng cho phép.
- Annotation phục vụ gợi ý hoặc UI: có thể bỏ qua trong một số tình huống.

Chính sách cần được định nghĩa theo mức độ quan trọng của metadata.

## 16. Reflection không chỉ là đọc annotation

Framework thường đọc annotation rồi tiếp tục phân tích các thành phần liên quan:

~~~java
for (Method method : controllerType.getDeclaredMethods()) {
    HttpEndpoint endpoint = method.getDeclaredAnnotation(HttpEndpoint.class);
    if (endpoint == null) {
        continue;
    }

    Class<?>[] parameterTypes = method.getParameterTypes();
    Parameter[] parameters = method.getParameters();
    Type returnType = method.getGenericReturnType();

    // Build route metadata and invocation plan.
}
~~~

getDeclaredMethods có thể trả cả method do compiler sinh, chẳng hạn bridge method dùng để bảo toàn dispatch khi có generic type hoặc kiểu trả về hiệp biến. Framework đăng ký endpoint thường cần tránh xử lý cùng một method nghiệp vụ hai lần. Có thể kiểm tra isBridge() và isSynthetic(). Ví dụ registry bên dưới chọn chính sách đơn giản là chỉ đăng ký method khai báo trực tiếp không phải bridge/synthetic; framework cần lấy metadata từ interface hoặc superclass phải resolve method override và bridge trước khi loại bỏ. Không nên lọc máy móc nếu hợp đồng framework cần giữ metadata ở các tầng đó.

Một lần phân tích có thể gồm:

1. Tìm class cần quản lý.
2. Liệt kê method và field.
3. Đọc annotation.
4. Đọc kiểu tham số, kiểu trả về và generic type.
5. Kiểm tra modifier và visibility.
6. Xác định cách tạo instance.
7. Tạo kế hoạch gọi method.
8. Lưu metadata đã chuẩn hóa để sử dụng về sau.

Chi phí thường đến từ cả quá trình discovery, class loading, tạo metadata và invocation, không chỉ từ một lời gọi getAnnotation.

## 17. Classpath scanning có thể tốn kém

Một framework có thể cần tìm tất cả class mang annotation như @Component. Một cách đơn giản là duyệt mọi entry trong classpath, tìm file .class rồi thử nạp và kiểm tra annotation.

Cách quét toàn bộ classpath có thể tốn thời gian vì:

- Có nhiều JAR và thư mục class.
- Có nhiều class không liên quan.
- Đọc metadata từ archive và filesystem tạo I/O.
- Nạp class kéo theo việc phân giải kiểu phụ thuộc.
- Một số class không thể nạp nếu thiếu dependency hoặc môi trường đặc biệt.
- Quét lặp lại ở nhiều module làm công việc trùng nhau.

Không phải mọi class file đều cần được nạp để biết annotation. Một số framework dùng bytecode metadata reader hoặc index được tạo trong build để tránh nạp class hàng loạt.

### Giới hạn phạm vi quét

Thay vì quét mọi package, có thể:

- Yêu cầu package root rõ ràng.
- Chỉ quét module/plugin được khai báo.
- Dùng service provider hoặc registry tường minh.
- Tạo index ở build time.
- Chỉ phân tích class thuộc một tập artifact đã biết.

Phạm vi quét rõ ràng giúp thời gian khởi động dễ dự đoán và giảm việc vô tình phát hiện class không thuộc ứng dụng.

## 18. Class loading và initialization là hai việc khác nhau

Class.forName có overload cho phép kiểm soát initialization:

~~~java
Class<?> type = Class.forName(
    "com.example.CheckoutService",
    false,
    classLoader
);
~~~

Tham số false yêu cầu nạp class mà không khởi tạo class theo cách của Class.forName. Điều này tránh chạy static initializer chỉ để kiểm tra metadata.

Nếu dùng Class.forName(name) mặc định, class có thể được khởi tạo. Static initializer có thể thực hiện I/O, mở kết nối hoặc gây side effect; không nên kích hoạt nó chỉ để quét annotation.

Việc đọc annotation vẫn có thể khiến runtime cần nạp annotation type hoặc resolve các kiểu được tham chiếu khi truy cập giá trị. Vì vậy, không nên xem metadata scan là hoàn toàn không có tác động class loading.

## 19. Reflection invocation có chi phí nào?

Gọi method trực tiếp:

~~~java
service.process(order);
~~~

Gọi qua reflection:

~~~java
Method method = serviceType.getDeclaredMethod("process", Order.class);
Object result = method.invoke(service, order);
~~~

Method.invoke có thêm công việc:

- Kiểm tra quyền truy cập.
- Kiểm tra số lượng và kiểu tham số.
- Đóng gói tham số qua Object array/varargs.
- Boxing hoặc unboxing kiểu primitive khi cần.
- Trả kết quả dưới dạng Object.
- Bọc exception do method đích ném trong InvocationTargetException.

Những bước này có thể làm invocation reflection đắt hơn lời gọi trực tiếp trong một số tình huống. Nhưng mức chênh lệch phụ thuộc JDK, JIT, call site, kiểu method, cách dùng và workload.

Không nên kết luận rằng reflection luôn chậm hàng trăm lần hoặc luôn là nút thắt. Nếu reflection chỉ chạy một lần lúc startup để xây route table, chi phí thường nhỏ so với lợi ích tổng thể. Nếu gọi reflection lặp lại hàng triệu lần trong vòng lặp nóng, cần đo và cân nhắc phương án khác.

## 20. Tách metadata discovery khỏi invocation

Một thiết kế thường hiệu quả là phân tích annotation một lần rồi tạo metadata đã chuẩn hóa:

~~~java
record RouteMetadata(
    String httpMethod,
    String path,
    Method method,
    Class<?>[] parameterTypes
) {
}
~~~

Giai đoạn discovery:

~~~java
RouteMetadata inspect(Method method) {
    HttpEndpoint endpoint = method.getDeclaredAnnotation(HttpEndpoint.class);
    if (endpoint == null) {
        return null;
    }

    return new RouteMetadata(
        endpoint.method(),
        endpoint.path(),
        method,
        method.getParameterTypes()
    );
}
~~~

Giai đoạn xử lý request dùng RouteMetadata đã có thay vì tìm lại annotation và quét method cho mỗi request.

~~~java
Object invoke(RouteMetadata route, Object controller, Object[] arguments)
        throws ReflectiveOperationException {
    return route.method().invoke(controller, arguments);
}
~~~

Ở đây invocation vẫn dùng reflection, nhưng discovery và metadata parsing không lặp lại. Có thể tối ưu invocation riêng nếu profiling chứng minh đó là điểm nóng.

## 21. Cache metadata theo Class

Metadata annotation thường không đổi trong vòng đời một Class đã nạp. Vì vậy, framework có thể cache kết quả phân tích theo Class:

~~~java
final class MetadataRegistry {
    private static final ClassValue<List<RouteMetadata>> ROUTES =
        new ClassValue<>() {
            @Override
            protected List<RouteMetadata> computeValue(Class<?> type) {
                List<RouteMetadata> result = new ArrayList<>();

                for (Method method : type.getDeclaredMethods()) {
                    RouteMetadata metadata = inspect(method);
                    if (metadata != null) {
                        result.add(metadata);
                    }
                }

                return List.copyOf(result);
            }
        };

    private static RouteMetadata inspect(Method method) {
        HttpEndpoint endpoint =
            method.getDeclaredAnnotation(HttpEndpoint.class);
        if (endpoint == null || method.isBridge() || method.isSynthetic()) {
            return null;
        }

        return new RouteMetadata(
            endpoint.method(),
            endpoint.path(),
            method,
            method.getParameterTypes()
        );
    }

    static List<RouteMetadata> routesFor(Class<?> type) {
        return ROUTES.get(type);
    }
}
~~~

ClassValue gắn giá trị cache với Class. Nó thường phù hợp cho metadata theo class trong ứng dụng có class loader riêng hoặc plugin có thể được nạp và gỡ.

Khóa cache nên là đối tượng Class, không chỉ là tên đầy đủ của class. Hai class có cùng tên nhị phân nhưng được nạp bởi hai class loader khác nhau là hai kiểu khác nhau trong JVM; annotation type cũng phải được nhận diện theo class identity. Cache theo tên chuỗi có thể trộn metadata của hai plugin hoặc hai phiên bản ứng dụng.

Hàm computeValue nên chỉ phân tích metadata và tạo kết quả, không đăng ký listener, mở kết nối hoặc thực hiện side effect. Trong môi trường có nhiều thread truy cập lần đầu, không nên dựa vào giả định rằng phép tính khởi tạo chỉ được yêu cầu đúng một lần; phần khởi tạo cần an toàn nếu có cạnh tranh.

### Vì sao không luôn dùng static Map<Class<?>, Metadata>?

Một static map giữ strong reference tới Class làm class loader có thể không được garbage collector thu hồi. Trong môi trường hot reload, application server hoặc plugin system, cache toàn cục có thể giữ lại cả class loader và toàn bộ class do nó nạp.

ClassValue được thiết kế cho giá trị gắn với class và thường tránh kiểu giữ class bằng một map toàn cục đơn giản. Tuy vậy, giá trị cache không nên tự đăng ký tham chiếu toàn cục ngược trở lại nếu muốn hỗ trợ unload.

Nếu dùng ConcurrentHashMap, cần có chiến lược vòng đời, xóa entry hoặc phân vùng theo class loader phù hợp. WeakHashMap cũng không tự giải quyết mọi vấn đề nếu value lại tham chiếu mạnh tới key.

## 22. Cache cái gì?

Có thể cache ở nhiều mức:

| Mức cache | Nội dung | Lợi ích |
| --- | --- | --- |
| Annotation lookup | Annotation instance hoặc kết quả có/không | Tránh lookup lặp |
| Reflection metadata | Method, Field, Constructor, Parameter | Tránh liệt kê và phân tích lại |
| Normalized metadata | Route, rule, mapping đã chuẩn hóa | Tránh diễn giải annotation lặp |
| Invocation plan | MethodHandle hoặc adapter gọi đã chuẩn bị | Giảm công việc mỗi lần gọi |
| Full registry | Bản đồ endpoint, component hoặc serializer | Tra cứu runtime nhanh |

Thông thường nên cache kết quả đã chuẩn hóa thay vì chỉ cache annotation thô. Ví dụ framework route cần method, path đã chuẩn hóa, kiểu tham số và chính sách binding; các thông tin đó có thể được tạo một lần.

Không cache quá nhiều dữ liệu nếu registry rất lớn hoặc plugin thường xuyên thay đổi. Cache cần có giới hạn và chính sách vòng đời.

## 23. Tính bất biến, thread safety và invalidation

Metadata đã phân tích nên được công bố dưới dạng bất biến nếu có thể:

- Dùng List.copyOf hoặc cấu trúc không sửa được.
- Không để lộ mảng mutable nội bộ.
- Khởi tạo đầy đủ trước khi chia sẻ cho nhiều thread.
- Dùng cơ chế cache thread-safe.
- Tránh lazy initialization không có đồng bộ.

Annotation instance có ngữ nghĩa metadata bất biến theo mô hình Java, nhưng object do framework tự tạo từ metadata vẫn cần được thiết kế thread-safe.

Khi class được nạp bình thường, annotation không thay đổi trong vòng đời class. Tuy nhiên, môi trường hỗ trợ hot reload, plugin refresh hoặc thay thế class loader có thể tạo class identity mới hoặc cần xây lại registry.

Cache nên được gắn với class loader hoặc application context phù hợp. Khi plugin dừng, phải giải phóng registry, listener, executor và tham chiếu giữ class loader nếu framework quản lý vòng đời plugin.

## 24. MethodHandle là một lựa chọn cho invocation đã chuẩn bị

MethodHandle cung cấp một cách gọi method hoặc thao tác khác với chữ ký kiểu được xác định. Có thể tạo handle từ Method:

~~~java
Method method = OrderService.class.getDeclaredMethod("process", Order.class);

MethodHandle handle = MethodHandles.lookup().unreflect(method);
~~~

Sau khi chuẩn bị handle, framework có thể lưu nó trong invocation metadata và gọi lại:

~~~java
Object result = handle.invoke(service, order);
~~~

Đây là ví dụ khái niệm; cách gọi thực tế cần khớp MethodType, access context và exception contract. invokeExact yêu cầu chữ ký kiểu khớp chính xác tại call site; invoke có thể thực hiện adaptation.

MethodHandle có thể phù hợp khi framework cần invocation linh hoạt nhưng muốn có call site được tối ưu tốt hơn hoặc muốn chuẩn bị quyền truy cập một lần. Nó không mặc định nhanh hơn reflection trong mọi workload.

### Lookup và quyền truy cập

MethodHandles.Lookup mang theo quyền truy cập theo ngữ cảnh. privateLookupIn có thể tạo lookup trong class khác nếu module và quyền truy cập cho phép. Không nên cố vượt ranh giới module một cách tùy tiện.

Chọn MethodHandle khi cần chữ ký kiểu rõ, invocation plan tái sử dụng hoặc tích hợp với API handle. Nếu chỉ gọi một method ít lần, Method.invoke có thể đơn giản và đủ tốt.

## 25. Java Module System và truy cập thành viên

Từ Java Platform Module System, quyền truy cập reflection chịu ảnh hưởng của module:

- public API được export có thể truy cập theo quy tắc thông thường.
- package không được export có thể không truy cập được từ module khác.
- deep reflection vào private member có thể cần package được open.
- trySetAccessible có thể trả false nếu không được phép.
- setAccessible(true) có thể ném InaccessibleObjectException trong trường hợp bị chặn.

Ví dụ:

~~~java
Field field = Customer.class.getDeclaredField("email");

if (!field.trySetAccessible()) {
    throw new IllegalStateException(
        "Cannot access Customer.email; check module openness"
    );
}
~~~

Framework nên ưu tiên public constructor, accessor hoặc API được mở rõ ràng. Đừng yêu cầu người dùng mở toàn bộ package bằng cờ JVM rộng nếu chỉ cần một số điểm truy cập cụ thể.

Khi triển khai framework trên Java modules, tài liệu cần nêu package nào phải export hoặc open và vì sao.

## 26. Reflection metadata và Annotation Processing

Không phải metadata nào cũng cần đọc lúc chạy. Java có annotation processing API trong javax.annotation.processing và mô hình ngôn ngữ trong javax.lang.model để xử lý annotation khi compile.

Annotation processor có thể:

- Kiểm tra cấu trúc và cách dùng annotation.
- Báo lỗi ngay khi biên dịch.
- Sinh mã nguồn hoặc resource.
- Tạo registry hoặc index để runtime đọc.
- Sinh adapter có kiểu thay cho reflection invocation.

Ví dụ:

~~~java
@SupportedAnnotationTypes("com.example.HttpEndpoint")
@SupportedSourceVersion(SourceVersion.RELEASE_21)
public class EndpointProcessor extends AbstractProcessor {
    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {
        // Inspect annotated elements and generate metadata.
        return false;
    }
}
~~~

Đây là khung processor minh họa; một processor thực tế cần xử lý TypeElement, ExecutableElement, Messager, Filer và nhiều vòng processing.

### So sánh compile-time và runtime

| Tiêu chí | Annotation processing | Reflection runtime |
| --- | --- | --- |
| Thời điểm | Khi biên dịch | Khi ứng dụng chạy |
| Đầu vào | Mô hình source và annotation processor API | Class đã nạp và reflection metadata |
| Lỗi cấu trúc | Có thể báo ngay khi compile | Thường phát hiện lúc startup hoặc lần dùng đầu |
| Sinh mã | Có | Có thể tạo proxy/adapter động, nhưng không tương đương compile-time generation |
| Runtime scanning | Có thể giảm bằng index/generated code | Có thể cần discovery và cache |
| Tính linh hoạt | Thường gắn với build artifact | Có thể khám phá plugin hoặc class mới theo runtime class loader |
| SOURCE retention | Processor có thể đọc | Reflection không đọc được |

Nếu tập class đã biết ở build time, annotation processing có thể sinh registry để tránh quét runtime. Nếu ứng dụng cần plugin do người dùng cài sau khi build, runtime discovery có thể vẫn cần thiết.

## 27. Classpath index và ServiceLoader

Một cách giảm chi phí scan là tạo index khi build. Ví dụ annotation processor ghi danh sách class có annotation vào resource:

~~~text
META-INF/example/components.idx
~~~

Runtime đọc index thay vì duyệt mọi class trong tất cả JAR. Index cần được tạo lại khi artifact thay đổi và cần xử lý trùng lặp giữa dependency.

ServiceLoader là cơ chế Java chuẩn để khám phá implementation của một service thông qua cấu hình provider. Nó không thay thế mọi annotation scanning, nhưng phù hợp khi bài toán thực chất là tìm plugin triển khai một interface.

Nếu chỉ cần registry tường minh, ServiceLoader hoặc danh sách cấu hình có thể đơn giản hơn việc quét toàn classpath và suy ra component từ annotation.

## 28. Chi phí runtime nên được chia theo giai đoạn

Khi đánh giá performance, cần đo riêng:

1. **Discovery:** tìm class hoặc resource có liên quan.
2. **Class loading:** nạp và phân giải class.
3. **Metadata parsing:** đọc annotation, method, generic type và modifier.
4. **Normalization:** chuyển metadata thành cấu hình nội bộ.
5. **Cache population:** tạo registry và publication an toàn.
6. **Lookup:** tìm metadata cho một request hoặc object.
7. **Invocation:** gọi method hoặc constructor.
8. **Lifecycle:** giữ, refresh và giải phóng cache khi application/plugin dừng.

Nếu startup mất nhiều thời gian, tối ưu invocation mỗi request có thể không giúp đáng kể. Nếu mỗi request đều scan method, cache metadata có thể mang lại cải thiện lớn hơn việc đổi Method.invoke sang MethodHandle.

### Runtime retention có chi phí gì?

Annotation RUNTIME cần được giữ trong class file và metadata tương ứng có thể được truy cập khi runtime nạp class. Chi phí này thường không phải một khoản xử lý lặp trên mỗi request.

Chi phí lớn hơn thường đến từ cách framework sử dụng metadata: quét nhiều class, resolve type, tạo proxy, build registry hoặc lặp lại reflection. Không nên quy mọi chi phí startup cho riêng RetentionPolicy.RUNTIME.

## 29. Ước lượng và đo chi phí thay vì đoán

Một phép đo đơn giản bằng System.nanoTime có thể hữu ích để điều tra sơ bộ, nhưng không đủ làm benchmark vi mô đáng tin cậy:

~~~java
long start = System.nanoTime();

for (int i = 0; i < iterations; i++) {
    method.invoke(target, argument);
}

long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
~~~

Đoạn này dễ bị ảnh hưởng bởi JIT warmup, dead-code elimination, allocation, GC, tiered compilation, tần số CPU và cách tạo dữ liệu.

Với benchmark Java, nên dùng JMH:

- Có warmup để JIT tối ưu code trước khi đo.
- Có nhiều measurement iteration.
- Có fork để giảm ảnh hưởng trạng thái JVM giữa benchmark.
- Dùng Blackhole hoặc tiêu thụ kết quả để tránh dead-code elimination.
- Giữ input đại diện và tách setup khỏi vùng đo.
- Đo allocation nếu cần.
- Chạy trên JDK, CPU và cấu hình production tương tự.

### Những trường hợp nên so sánh

Một benchmark hữu ích có thể so sánh:

- Gọi trực tiếp method.
- Method.invoke đã tìm Method trước.
- Tìm Method và invoke ở mỗi lần gọi.
- MethodHandle đã chuẩn bị.
- Đọc annotation lặp lại.
- Đọc metadata đã cache.

Không gộp toàn bộ classpath scan vào benchmark invocation nếu muốn biết riêng chi phí gọi method. Cũng không đo riêng một thao tác rất nhỏ rồi suy ra hiệu năng toàn ứng dụng.

## 30. Tránh benchmark sai

Các lỗi phổ biến:

- Chỉ đo một lần khi JVM chưa warm up.
- Dùng vòng lặp quá ngắn và lấy một con số duy nhất.
- Tạo Method hoặc annotation metadata bên trong vùng đo nhưng gọi kết quả đó là invocation cost.
- Không dùng kết quả nên JIT loại bỏ phần công việc.
- So sánh hai cách với dữ liệu hoặc kiểu tham số khác nhau.
- Không tính chi phí boxing, array allocation và exception.
- Chạy benchmark đồng thời với tải nền lớn.
- Không ghi JDK version, JVM flags và phần cứng.

Kết quả benchmark cần kèm đơn vị, phân phối hoặc độ biến thiên, cấu hình và workload. Một số đo tốt trả lời câu hỏi cụ thể; nó không tạo ra một thứ hạng chung cho mọi ứng dụng.

## 31. Thiết kế registry annotation theo hướng startup-only

Một framework có thể xây registry khi khởi động:

~~~text
Startup
  |
  v
Discover candidate classes
  |
  v
Read runtime annotations
  |
  v
Validate combinations and access
  |
  v
Build immutable metadata
  |
  v
Publish registry
  |
  v
Request handling uses registry
~~~

Các kiểm tra nên thực hiện trước khi nhận request:

- Annotation có retention và target phù hợp không?
- Các thuộc tính bắt buộc có hợp lệ không?
- Hai route có xung đột method/path không?
- Method có visibility và chữ ký được hỗ trợ không?
- Constructor hoặc dependency có thể được tạo không?
- Module có cho phép truy cập cần thiết không?
- Có annotation lặp hoặc meta-annotation xung đột không?

Nếu cấu hình không hợp lệ, fail startup với thông báo rõ thường tốt hơn để request đầu tiên mới phát hiện lỗi.

## 32. Xử lý xung đột và thứ tự metadata

Reflection không đảm bảo thứ tự method, field hoặc annotation trong mọi API. Framework cần định nghĩa quy tắc riêng:

- Ưu tiên annotation method hay class?
- Annotation trực tiếp ghi đè meta-annotation hay hợp nhất?
- Nếu hai annotation cấu hình cùng một route, lỗi hay chọn một?
- Nếu nhiều interceptor có order, lấy order từ metadata nào?
- Nếu superclass và subclass cùng khai báo, quy tắc override ra sao?

Không dùng thứ tự mảng getDeclaredMethods hoặc getDeclaredAnnotations như một cơ chế ưu tiên ngầm. Nếu thứ tự có ý nghĩa, thêm thuộc tính order rõ ràng hoặc định nghĩa một quy tắc sắp xếp ổn định.

## 33. Annotation không thay thế type system hoặc domain model

Annotation có thể mô tả metadata, nhưng không nên biến mọi quy tắc nghiệp vụ thành annotation. Ví dụ:

~~~java
@MaxAmount(1000000)
public void transfer(Money amount) {
}
~~~

Annotation này có thể hữu ích cho policy tĩnh. Nhưng nếu hạn mức phụ thuộc tài khoản, loại tiền, trạng thái khách hàng hoặc dữ liệu runtime, annotation đơn giản không đủ để biểu diễn toàn bộ quy tắc.

Nên phân biệt:

- Metadata tĩnh về class hoặc method.
- Validation cấu trúc của request.
- Invariant của domain object.
- Policy phụ thuộc ngữ cảnh.
- Authorization theo chủ thể và tài nguyên.
- Hành vi runtime và tác dụng phụ.

Annotation có thể là đầu vào cho engine kiểm tra, nhưng không nên thay thế model có kiểu hoặc service chứa logic nghiệp vụ cần dữ liệu động.

## 34. Bảo mật và độ tin cậy khi dùng reflection

Reflection mở ra khả năng truy cập động nên cần giới hạn:

- Chỉ scan package hoặc module được phép.
- Không tự động nạp mọi class không tin cậy.
- Không gọi method tùy ý chỉ vì thấy annotation.
- Xác minh class triển khai interface hoặc kiểu mong đợi.
- Giới hạn package access và module openness.
- Không dùng annotation từ plugin để cấp quyền vượt security policy.
- Kiểm tra constructor và method signature trước khi phục vụ request.
- Không để lỗi metadata làm lộ stack trace hoặc dữ liệu nhạy cảm.

Annotation không phải ranh giới bảo mật. Việc một method có @AdminOnly không tự ngăn gọi method trực tiếp. Framework phải thực thi authorization tại điểm vào được bảo vệ và không dựa vào metadata như cơ chế bảo vệ duy nhất.

## 35. Checklist thiết kế annotation runtime

Trước khi phát hành annotation cho framework, hãy trả lời:

1. Annotation có cần đọc lúc runtime không?
2. Retention nên là SOURCE, CLASS hay RUNTIME?
3. Target nào thực sự cần thiết?
4. Có cần @Inherited hoặc @Repeatable không?
5. Default value có ổn định qua version không?
6. Framework đọc annotation trên declaration hay type use?
7. Có meta-annotation và quy tắc ưu tiên rõ không?
8. Discovery chạy một lần lúc startup hay lặp lại?
9. Có cache metadata theo Class hoặc class loader không?
10. Cache có giữ class loader ngoài vòng đời không?
11. Module cần export/open package nào?
12. Có thể dùng annotation processor hoặc index build-time không?
13. Reflection invocation có nằm trên hot path không?
14. Đã đo bằng JMH trên workload đại diện chưa?
15. Lỗi metadata được báo sớm và có cấu trúc chưa?

## 36. Ví dụ tổng hợp: đăng ký endpoint từ annotation

Khai báo annotation:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface HttpEndpoint {
    String method();
    String path();
}
~~~

Controller:

~~~java
public class OrderController {
    @HttpEndpoint(method = "GET", path = "/orders")
    public List<Order> list() {
        return List.of();
    }
}
~~~

Discovery và kiểm tra:

~~~java
List<RouteMetadata> routes = new ArrayList<>();

for (Method method : OrderController.class.getDeclaredMethods()) {
    HttpEndpoint endpoint =
        method.getDeclaredAnnotation(HttpEndpoint.class);

    if (endpoint == null) {
        continue;
    }

    if (!Modifier.isPublic(method.getModifiers())) {
        throw new IllegalStateException(
            "Endpoint method must be public: " + method.getName()
        );
    }

    if (endpoint.path().isBlank()) {
        throw new IllegalStateException(
            "Endpoint path must not be blank: " + method.getName()
        );
    }

    routes.add(new RouteMetadata(
        endpoint.method(),
        endpoint.path(),
        method,
        method.getParameterTypes()
    ));
}
~~~

Sau discovery, kiểm tra trùng route và tạo registry bất biến. Request handler tra registry theo HTTP method và path, bind parameter rồi gọi method. Việc quét class và đọc annotation không cần lặp lại ở mỗi request.

Trong ứng dụng thực tế, cần bổ sung xử lý inherited method, generic return type, parameter binding, exception mapping, authorization, async return type và module access. Ví dụ trên chỉ minh họa ranh giới giữa metadata declaration và runtime engine.

## Kết luận

Annotation cung cấp metadata có cấu trúc; Retention quyết định metadata có còn ở runtime; Target giới hạn vị trí sử dụng; các meta-annotation như Inherited và Repeatable thay đổi cách framework diễn giải metadata. Reflection cho phép đọc annotation trên class, field, method, constructor, parameter, record component và type use.

Chi phí runtime không chỉ nằm ở getAnnotation hoặc Method.invoke. Classpath scanning, class loading, metadata normalization, tạo registry và invocation đều có thể đóng góp. Một thiết kế tốt giới hạn discovery, kiểm tra cấu hình sớm, chuẩn hóa metadata một lần, cache theo vòng đời Class và chỉ tối ưu invocation khi profiling chứng minh cần thiết.

Nếu metadata đã biết ở build time, annotation processing hoặc index sinh sẵn có thể giảm công việc runtime. Nếu cần plugin động, reflection vẫn hữu ích. Hãy đo bằng benchmark phù hợp như JMH, giữ ranh giới module và bảo mật rõ ràng, rồi chọn chiến lược theo vòng đời thực tế của ứng dụng.
