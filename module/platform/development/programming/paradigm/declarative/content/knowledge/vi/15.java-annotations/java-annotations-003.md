# Target, retention và phạm vi annotation có thể được quan sát

Java annotation là metadata gắn với khai báo hoặc vị trí sử dụng kiểu. Một annotation có thể mô tả một class là REST controller, một method cần kiểm tra quyền, một field cần ánh xạ vào cột database, một tham số không được null hoặc một thành phần cấu hình cần được framework xử lý.

Annotation giúp diễn đạt ý định theo cách khai báo: người viết gắn metadata vào đúng vị trí, còn compiler, annotation processor, thư viện hoặc framework đọc metadata và quyết định cách xử lý. Tuy nhiên, không phải annotation nào cũng có thể đặt ở mọi vị trí, và không phải annotation nào cũng còn tồn tại để đọc lúc chạy.

Hai meta-annotation quyết định phần lớn hợp đồng này là:

- **@Target:** annotation được phép xuất hiện ở loại vị trí nào trong mã nguồn.
- **@Retention:** annotation được giữ lại đến giai đoạn nào và có thể được quan sát bằng công cụ nào.

Muốn dùng annotation đúng, cần phân biệt vị trí khai báo với vị trí sử dụng kiểu, thời điểm compiler loại bỏ hoặc ghi annotation vào class file, khả năng đọc bằng reflection và cơ chế riêng của annotation processor.

## 1. Annotation là metadata, không tự tạo hành vi

Khai báo annotation:

~~~java
public @interface Audited {
    String value();
}
~~~

Đoạn mã trên định nghĩa một annotation tên Audited có một phần tử tên value. Nó chưa tự ghi log, mở transaction hay kiểm tra quyền. Muốn annotation có tác dụng, một thành phần khác phải đọc và diễn giải metadata đó.

Ví dụ:

~~~java
@Audited("customer-update")
public void updateCustomer(Customer customer) {
    // Cập nhật khách hàng
}
~~~

Một framework có thể tìm các method mang Audited, tạo interceptor hoặc đăng ký chúng vào một hệ thống audit. Một annotation processor có thể đọc annotation trong lúc biên dịch và sinh mã. Nếu không có compiler rule, processor, thư viện hoặc framework nào quan sát annotation, nó chỉ là metadata.

Điều này liên hệ trực tiếp với lập trình khai báo: annotation mô tả thuộc tính hoặc ý định của chương trình, còn cơ chế tiêu thụ metadata quyết định hành vi cụ thể.

## 2. @Target giới hạn vị trí được phép gắn annotation

### Khai báo target

@Target nhận một hoặc nhiều giá trị ElementType:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Target({
    ElementType.TYPE,
    ElementType.METHOD,
    ElementType.FIELD,
    ElementType.PARAMETER
})
@Retention(RetentionPolicy.RUNTIME)
public @interface Audited {
    String value() default "";
}
~~~

Annotation Audited ở ví dụ trên có thể gắn vào khai báo kiểu, method, field và parameter. Nếu đặt nó vào một vị trí không thuộc danh sách target, compiler báo lỗi.

### Các giá trị ElementType

| ElementType | Vị trí áp dụng | Phạm vi điển hình |
|---|---|---|
| TYPE | Khai báo class, interface, enum hoặc record | Metadata mô tả một kiểu |
| FIELD | Khai báo field, gồm cả enum constant | Mapping hoặc validation cho một field |
| METHOD | Khai báo method | Override, transaction hoặc routing |
| PARAMETER | Khai báo tham số của method hoặc constructor | Validation hoặc binding tham số |
| CONSTRUCTOR | Khai báo constructor | Dependency injection hoặc factory metadata |
| LOCAL_VARIABLE | Khai báo biến cục bộ | SuppressWarnings cho một biến |
| ANNOTATION_TYPE | Khai báo annotation interface | Meta-annotation trên annotation khác |
| PACKAGE | Khai báo package, thường trong package-info.java | Metadata chung của package |
| TYPE_PARAMETER | Khai báo tham số kiểu generic | Metadata trên T trong Box<T> |
| TYPE_USE | Vị trí sử dụng một kiểu | Metadata trên String trong List<String> |
| MODULE | Khai báo module | Metadata trong module-info.java |
| RECORD_COMPONENT | Thành phần record | Metadata trên component name của record |

TYPE_PARAMETER và TYPE_USE không đồng nghĩa. Một cái đánh dấu khai báo tham số kiểu generic; cái còn lại đánh dấu một lần sử dụng kiểu. Phân biệt hai vị trí này đặc biệt quan trọng với annotation phục vụ nullness, taint analysis hoặc kiểm tra kiểu.

TYPE_PARAMETER và TYPE_USE có từ Java 8; MODULE có từ Java 9; RECORD_COMPONENT có từ Java 16. Khi thư viện hỗ trợ nhiều phiên bản Java, cần cân nhắc phiên bản source/target và runtime tối thiểu trước khi dùng các ElementType mới.

### Một annotation có thể có nhiều target

Nếu annotation được dùng hợp lệ ở nhiều vị trí, liệt kê tất cả:

~~~java
@Target({
    ElementType.TYPE,
    ElementType.METHOD,
    ElementType.FIELD
})
public @interface FeatureBoundary {
}
~~~

Danh sách target là hợp đồng của annotation. Không nên thêm mọi ElementType chỉ để tiện dùng; giới hạn target giúp compiler bắt lỗi đặt annotation nhầm vị trí và làm rõ ý nghĩa metadata.

### Không khai báo @Target có nghĩa gì?

Nếu annotation interface không có @Target, annotation có thể được dùng trong các declaration context theo quy tắc Java, nhưng không mặc nhiên trở thành annotation cho mọi type-use context. Ví dụ, không thể suy luận rằng một annotation không khai báo target sẽ tự động hợp lệ trên kiểu phần tử String bên trong List<String>.

Nếu muốn annotation chỉ dùng làm phần tử lồng bên trong giá trị của annotation khác, có thể khai báo @Target({}). Target rỗng ngăn việc gắn annotation đó trực tiếp lên declaration hoặc type-use trong mã nguồn.

Ví dụ annotation lồng:

~~~java
@Target({})
@Retention(RetentionPolicy.RUNTIME)
public @interface Range {
    int min();
    int max();
}

@Target(ElementType.FIELD)
@Retention(RetentionPolicy.RUNTIME)
public @interface ValidatedBy {
    Range range();
}

class Product {
    @ValidatedBy(range = @Range(min = 1, max = 100))
    int quantity;
}
~~~

Range được dùng như giá trị thành viên của ValidatedBy, không gắn độc lập lên field.

## 3. Declaration annotation và type-use annotation

### Annotation trên declaration

Declaration annotation mô tả chính khai báo như class, method, field, parameter hoặc constructor:

~~~java
@Entity
class Customer {
    @Column(name = "display_name")
    private String displayName;

    @Transactional
    public void rename(String newName) {
        this.displayName = newName;
    }
}
~~~

Ở đây Entity mô tả class, Column mô tả field và Transactional mô tả method. Framework ORM hoặc transaction manager có thể đọc metadata đó để cấu hình mapping hoặc hành vi gọi method.

### Type-use annotation

TYPE_USE cho phép gắn annotation vào vị trí một kiểu được sử dụng, kể cả trong generic argument, kiểu trả về, kiểu mảng hoặc kiểu cast:

~~~java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface NonNull {
}

class Directory {
    List<@NonNull String> names;

    @NonNull String findName() {
        return "Lan";
    }
}
~~~

Annotation NonNull gắn với kiểu String ở vị trí generic argument. Nó không tự làm JVM kiểm tra null. Công cụ phân tích tĩnh hoặc framework phải đọc và diễn giải annotation để đưa ra cảnh báo hay kiểm tra.

### Type parameter annotation

TYPE_PARAMETER đánh dấu khai báo tham số kiểu:

~~~java
@Target(ElementType.TYPE_PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@interface ImmutableTypeParameter {
}

class Box<@ImmutableTypeParameter T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }
}
~~~

Annotation ở đây gắn với khai báo T. Nếu muốn đánh dấu một lần sử dụng kiểu T trong một field hoặc method, đó là vị trí type-use và cần target tương ứng.

### Vì sao reflection cần API khác nhau?

Annotation trên field declaration được đọc qua Field:

~~~java
Field field = Customer.class.getDeclaredField("displayName");
Column column = field.getAnnotation(Column.class);
~~~

Annotation gắn vào kiểu generic bên trong field được đọc qua AnnotatedType:

~~~java
Field field = Directory.class.getDeclaredField("names");
AnnotatedParameterizedType parameterized =
    (AnnotatedParameterizedType) field.getAnnotatedType();

AnnotatedType elementType =
    parameterized.getAnnotatedActualTypeArguments()[0];

NonNull marker = elementType.getAnnotation(NonNull.class);
~~~

Gọi field.getAnnotation(NonNull.class) không phải cách đọc annotation đang nằm trên generic argument. Reflection phân biệt metadata của declaration với metadata gắn lên từng vị trí kiểu.

## 4. @Retention quyết định annotation được giữ đến đâu

### Ba chính sách retention

@Retention nhận một trong ba giá trị của RetentionPolicy:

| RetentionPolicy | Nguồn Java | Class file | Java reflection lúc chạy |
|---|---|---|---|
| SOURCE | Có | Không giữ lại annotation đó | Không |
| CLASS | Có | Có | Không qua reflection thông thường |
| RUNTIME | Có | Có | Có thể đọc bằng reflection |

### SOURCE

Annotation có retention SOURCE chỉ cần trong mã nguồn và bị loại khỏi class file sau khi biên dịch:

~~~java
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateTrace {
}
~~~

Nó phù hợp với metadata phục vụ compiler hoặc công cụ xử lý mã nguồn. Ví dụ Override có retention SOURCE: compiler kiểm tra method có thực sự override method của lớp cha/interface hay không; runtime không cần đọc annotation đó.

Annotation processor chạy trong quá trình biên dịch vẫn có thể quan sát annotation gắn trên source element. SOURCE có nghĩa metadata không được lưu vào class file cho các bước sau, không có nghĩa compiler hoặc processor không thể thấy nó khi đang biên dịch.

### CLASS

CLASS là retention mặc định nếu annotation interface không khai báo Retention:

~~~java
@Target(ElementType.TYPE)
public @interface InternalModel {
}
~~~

InternalModel được giữ trong class file nhưng không được Java reflection cung cấp như annotation runtime. Chính sách này hữu ích khi công cụ xử lý bytecode cần đọc metadata sau khi biên dịch nhưng ứng dụng không cần truy vấn bằng reflection.

Một bytecode scanner có thể đọc annotation CLASS bằng thư viện đọc class file như ASM. Trong class file, annotation runtime-visible và runtime-invisible được lưu ở các attribute khác nhau. Tên invisible nói về reflection runtime, không có nghĩa metadata biến mất khỏi bytecode.

### RUNTIME

RUNTIME giữ annotation trong class file và cho phép reflection đọc lúc chạy:

~~~java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface ApiResource {
    String path();
}
~~~

Sử dụng:

~~~java
@ApiResource(path = "/customers")
class CustomerController {
}
~~~

Đọc bằng reflection:

~~~java
ApiResource metadata =
    CustomerController.class.getAnnotation(ApiResource.class);

if (metadata != null) {
    System.out.println(metadata.path());
}
~~~

Framework có thể quét classpath hoặc module, tìm class mang ApiResource, rồi đăng ký endpoint. Nếu retention là SOURCE hoặc CLASS, lời gọi reflection trên không nhận được annotation runtime.

### Không khai báo @Retention có nghĩa gì?

Nếu không ghi Retention, chính sách mặc định là CLASS. Đây là điểm dễ bị bỏ sót: annotation được nhìn thấy trong source và có thể có trong class file, nhưng getAnnotation lúc runtime không đọc được nó.

Khi thiết kế annotation cho framework cần reflection, phải khai báo Retention(RetentionPolicy.RUNTIME) một cách tường minh.

## 5. Target và retention là hai trục độc lập

Target trả lời “được gắn ở đâu?”, còn Retention trả lời “được giữ đến khi nào?”. Hai chính sách không thay thế nhau.

| Ví dụ | Target | Retention | Ý nghĩa |
|---|---|---|---|
| Override | METHOD | SOURCE | Compiler kiểm tra quan hệ override |
| Deprecated | Nhiều declaration/type-use context theo API | RUNTIME | Metadata có thể được đọc lúc chạy và bởi tool |
| Annotation cho bytecode analyzer | Ví dụ METHOD, TYPE_USE | CLASS | Giữ metadata trong class file cho công cụ |
| Annotation cho framework reflection | Ví dụ TYPE, METHOD | RUNTIME | Framework tìm và xử lý khi ứng dụng chạy |

Một annotation có thể có target đúng nhưng retention sai với consumer. Ví dụ framework cần quét method bằng reflection nhưng annotation lại dùng CLASS: mã biên dịch thành công, nhưng framework không tìm thấy metadata.

Ngược lại, annotation RUNTIME vẫn có thể không hợp lệ nếu gắn vào một vị trí không được target cho phép. Compiler kiểm tra target độc lập với retention.

## 6. Annotation processor quan sát metadata ở thời điểm biên dịch

Annotation processor là thành phần chạy trong Java compiler để đọc cấu trúc chương trình và có thể sinh thêm source hoặc resource. Processor thường dùng các API trong javax.annotation.processing và javax.lang.model.

### Processor nhận annotation như thế nào?

Một processor thường:

- Khai báo loại annotation nó hỗ trợ.
- Khai báo phiên bản source Java.
- Nhận tập Element có annotation trong mỗi processing round.
- Đọc AnnotationMirror và giá trị thành viên.
- Kiểm tra quy tắc, phát diagnostic hoặc sinh source/resource.

Ví dụ khung processor:

~~~java
@SupportedAnnotationTypes("com.example.ApiResource")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class ApiResourceProcessor extends AbstractProcessor {
    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        for (Element element :
                roundEnv.getElementsAnnotatedWith(ApiResource.class)) {
            processingEnv.getMessager().printMessage(
                Diagnostic.Kind.NOTE,
                "Found API resource: " + element,
                element
            );
        }
        return false;
    }
}
~~~

Đây là khung minh họa. Để processor thực sự chạy, cần đăng ký processor qua cơ chế discovery hoặc chỉ định cho compiler và đóng gói nó đúng cách.

### SOURCE vẫn hữu ích cho processor

Processor đang chạy trong quá trình compile có thể đọc annotation trên source element, kể cả annotation có retention SOURCE. Sau khi compile xong, metadata đó không còn trong class file.

Nếu processor cần phân tích một dependency đã biên dịch trên classpath, nó chỉ có thể đọc metadata còn được lưu trong class file; annotation SOURCE đã bị loại bỏ nên không còn để đọc từ dependency đó.

### Processor không giống reflection

| Đặc điểm | Annotation processor | Reflection |
|---|---|---|
| Thời điểm | Compile time | Runtime |
| Đầu vào | Source model và classpath model | Class/method/field đã nạp |
| API tiêu biểu | Element, TypeElement, AnnotationMirror | Class, Method, Field, AnnotatedType |
| Retention SOURCE | Có thể đọc từ source đang biên dịch | Không |
| Có thể sinh mã | Có | Không phải mục tiêu của reflection |
| Lỗi được phát hiện | Có thể fail build | Thường phát hiện khi chạy hoặc khi framework scan |

Chọn processor khi muốn kiểm tra hoặc sinh mã trong build. Chọn reflection khi framework cần đọc metadata từ class đã nạp lúc chạy.

## 7. Phạm vi quan sát bằng reflection

### Declaration API

Các API phổ biến:

~~~java
Class<?> type = CustomerController.class;

ApiResource direct = type.getDeclaredAnnotation(ApiResource.class);
ApiResource visible = type.getAnnotation(ApiResource.class);
Annotation[] directAnnotations = type.getDeclaredAnnotations();
Annotation[] annotations = type.getAnnotations();
~~~

- getDeclaredAnnotation chỉ tìm annotation gắn trực tiếp lên element.
- getAnnotation có thể xét quy tắc kế thừa đối với annotation type có Inherited trên class.
- getDeclaredAnnotations trả annotation khai báo trực tiếp.
- getAnnotations trả các annotation mà API xem là hiện diện, bao gồm annotation được kế thừa theo quy tắc Java.

Với method và field, reflection không áp dụng Inherited như cách class có thể kế thừa annotation từ superclass.

### Package annotation

Annotation ở package thường được khai báo trong package-info.java:

~~~java
@PackageMarker
package com.example.customer;
~~~

Đọc:

~~~java
Package packageInfo = Customer.class.getPackage();
PackageMarker marker =
    packageInfo.getAnnotation(PackageMarker.class);
~~~

Annotation cần retention phù hợp nếu muốn đọc lúc chạy. Package annotation không tự động được gắn lên mọi class trong package.

### Module annotation

Module annotation được đặt trong module-info.java, với target MODULE. Khi cần đọc metadata của module đã được nạp, có thể dùng API Module:

~~~java
Module module = Customer.class.getModule();
ModuleMarker marker = module.getAnnotation(ModuleMarker.class);
~~~

Việc module có được nạp và nhìn thấy hay không còn phụ thuộc cấu hình module layer và class loader.

### Constructor và parameter

Annotation ở constructor, method parameter và field có các API reflection tương ứng:

~~~java
Constructor<?> constructor =
    CustomerService.class.getDeclaredConstructor(String.class);

Parameter parameter = constructor.getParameters()[0];
ParameterMarker marker =
    parameter.getAnnotation(ParameterMarker.class);
~~~

Nếu annotation gắn trên type của parameter, hãy đọc parameter.getAnnotatedType() thay vì chỉ đọc annotation declaration của parameter.

## 8. @Inherited chỉ áp dụng cho class annotation theo một quy tắc hẹp

Inherited là meta-annotation yêu cầu Java reflection xem annotation type đó như được kế thừa từ superclass khi truy vấn class. Nó không có nghĩa mọi class con tự động nhận mọi annotation của class cha.

Ví dụ:

~~~java
@Inherited
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@interface AuditableType {
}

@AuditableType
class BaseEntity {
}

class CustomerEntity extends BaseEntity {
}
~~~

Với CustomerEntity.class.getAnnotation(AuditableType.class), reflection có thể trả annotation được kế thừa từ BaseEntity.

### Những gì @Inherited không làm

- Không áp dụng cho annotation trên method, field, constructor hoặc parameter.
- Không kế thừa annotation từ interface mà class triển khai.
- Không sao chép annotation vào source code hoặc class file của class con.
- Không làm annotation SOURCE hoặc CLASS trở nên đọc được bằng reflection.

Nếu một class triển khai interface có annotation, Inherited không khiến annotation đó tự xuất hiện trên class. Framework cần tự duyệt interface hierarchy nếu đó là quy tắc mà framework muốn hỗ trợ.

### getAnnotation và getDeclaredAnnotation

Với ví dụ trên:

- CustomerEntity.class.getAnnotation(AuditableType.class) có thể trả annotation kế thừa.
- CustomerEntity.class.getDeclaredAnnotation(AuditableType.class) trả null vì class con không khai báo trực tiếp.

Sự khác biệt này quan trọng khi framework muốn phân biệt metadata khai báo tại class hiện tại với metadata có hiệu lực do kế thừa.

## 9. @Repeatable cho phép lặp annotation

Mặc định, một annotation type không thể được lặp nhiều lần trên cùng một declaration/type-use theo cách thông thường. Nếu muốn khai báo nhiều giá trị, dùng Repeatable và một container annotation.

Container phải có phần tử value trả về mảng của annotation được lặp. Target của container phải tương thích với target của annotation thành phần, và retention của container không được ngắn hơn retention của annotation thành phần. Compiler kiểm tra các điều kiện cấu trúc này khi biên dịch.

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Roles.class)
@interface Role {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Roles {
    Role[] value();
}

@Role("reader")
@Role("editor")
class ReportService {
}
~~~

Đọc tất cả giá trị:

~~~java
Role[] roles = ReportService.class.getAnnotationsByType(Role.class);

for (Role role : roles) {
    System.out.println(role.value());
}
~~~

getAnnotationsByType có thể mở rộng container và trả các annotation lặp như một mảng. getAnnotation(Role.class) không phải API phù hợp để lấy toàn bộ tập giá trị lặp.

Khi dùng getDeclaredAnnotationsByType, chỉ lấy các annotation được khai báo trực tiếp trên element hiện tại, theo quy tắc của API.

## 10. Meta-annotation định nghĩa hợp đồng của annotation khác

Meta-annotation là annotation được gắn lên một annotation interface để mô tả cách annotation đó được sử dụng hoặc xử lý.

Các meta-annotation thường gặp:

| Meta-annotation | Vai trò |
|---|---|
| Target | Giới hạn vị trí annotation có thể được gắn |
| Retention | Chọn thời gian lưu giữ metadata |
| Documented | Yêu cầu Javadoc đưa annotation vào tài liệu API |
| Inherited | Cho phép reflection kế thừa class annotation từ superclass |
| Repeatable | Khai báo annotation container cho phép lặp |

Ví dụ:

~~~java
@Documented
@Inherited
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface DomainAggregate {
    String value();
}
~~~

Annotation DomainAggregate được công bố trong Javadoc, có thể được reflection kế thừa trên class hierarchy và có thể đọc lúc runtime. Những thuộc tính này độc lập: Documented không làm annotation được giữ ở runtime, và Inherited không mở rộng target.

## 11. Thành phần record và annotation propagation

Record component có target riêng là RECORD_COMPONENT:

~~~java
@Target(ElementType.RECORD_COMPONENT)
@Retention(RetentionPolicy.RUNTIME)
@interface CsvColumn {
    String value();
}

record CustomerRow(
    @CsvColumn("customer_name") String name,
    @CsvColumn("customer_age") int age
) {
}
~~~

Đọc annotation trực tiếp từ record component:

~~~java
RecordComponent component =
    CustomerRow.class.getRecordComponents()[0];

CsvColumn column = component.getAnnotation(CsvColumn.class);
~~~

Record còn sinh field, accessor và canonical constructor. Annotation trên component có thể được truyền tới các thành phần sinh tự động tương ứng khi target của annotation cho phép vị trí đó. Vì vậy, khi cần đọc metadata, hãy xác định consumer đang đọc record component, field, accessor hay parameter; đừng giả định mọi API trả cùng một kết quả.

Ví dụ nếu annotation được thiết kế để dùng trên record component và accessor, target cần liệt kê cả hai:

~~~java
@Target({
    ElementType.RECORD_COMPONENT,
    ElementType.METHOD
})
@Retention(RetentionPolicy.RUNTIME)
@interface ExposedName {
    String value();
}
~~~

Quy tắc propagation và các thành phần được sinh phụ thuộc vào loại target và khai báo record cụ thể. Test nên xác minh đúng vị trí mà framework dự định đọc.

## 12. Chọn target và retention theo consumer

Hãy bắt đầu từ câu hỏi: ai sẽ đọc annotation và ở giai đoạn nào?

| Consumer | Target cần cân nhắc | Retention thường phù hợp |
|---|---|---|
| Compiler kiểm tra quan hệ override | METHOD | SOURCE |
| Annotation processor đọc source và sinh code | Declaration/type-use phù hợp | SOURCE nếu chỉ cần source; CLASS nếu metadata cần còn trên dependency đã biên dịch |
| Bytecode analyzer | Target theo loại element cần phân tích | CLASS hoặc RUNTIME |
| Framework quét class bằng reflection | Thường TYPE, METHOD, FIELD, PARAMETER | RUNTIME |
| Framework đọc generic type-use bằng reflection | TYPE_USE | RUNTIME |
| Javadoc công bố metadata | Target phù hợp | Documented; retention chọn độc lập theo consumer khác |

Không nên chọn RUNTIME theo thói quen nếu annotation chỉ phục vụ compile-time. Giữ mọi metadata đến runtime có thể làm tăng thông tin trong class file và tạo thêm hợp đồng cần duy trì. Ngược lại, chọn SOURCE cho annotation mà framework cần reflection sẽ khiến framework không thể tìm thấy nó.

## 13. Những giới hạn cần nhớ khi thiết kế annotation

### Thành viên annotation có kiểu bị giới hạn

Kiểu trả về của phần tử annotation chỉ có thể là:

- Kiểu nguyên thủy.
- String.
- Class hoặc class literal.
- Enum.
- Một annotation type khác.
- Mảng của các kiểu hợp lệ nói trên.

Không thể khai báo phần tử annotation có kiểu tùy ý như List<String>, Map hoặc một object nghiệp vụ tùy chỉnh.

Ví dụ:

~~~java
@interface Endpoint {
    String path();
    HttpMethod method() default HttpMethod.GET;
    Class<?> handler();
    String[] tags() default {};
}
~~~

Giá trị annotation phải là giá trị hằng theo quy tắc Java, class literal, enum constant, annotation lồng hoặc mảng các giá trị hợp lệ. Không thể gọi một hàm runtime để tính giá trị annotation.

### Annotation không tự bảo đảm quy tắc nghiệp vụ

NonNull không tự ngăn null đi vào field. Role("admin") không tự kiểm tra người dùng có quyền admin. Transactional không tự mở transaction nếu không có framework hoặc interceptor hỗ trợ.

Annotation mô tả metadata; consumer phải định nghĩa cách kiểm tra và xử lý. Với quy tắc quan trọng, cần kiểm thử cả annotation lẫn thành phần thực thi.

### Retention không phải quyền truy cập

Annotation RUNTIME có thể đọc bằng reflection nếu class và module được nạp/nhìn thấy phù hợp. Điều đó không có nghĩa mọi class loader hoặc module đều có thể truy cập mọi class. Java module access, class loader isolation và framework scanning vẫn có thể giới hạn khả năng khám phá.

## 14. Kiểm thử annotation theo thời điểm quan sát

Một annotation nên có test cho từng hợp đồng quan trọng: vị trí được phép, thời gian lưu và cách consumer đọc.

### Kiểm tra target ở compile time

Tạo một đoạn mã hợp lệ và một đoạn mã không hợp lệ:

- Gắn annotation lên vị trí được liệt kê trong Target: phải compile thành công.
- Gắn annotation lên vị trí không được liệt kê: compiler phải báo lỗi.
- Với TYPE_USE, kiểm tra generic argument, return type hoặc kiểu mảng nếu đó là trường hợp cần hỗ trợ.
- Với TYPE_PARAMETER, kiểm tra khai báo tham số kiểu riêng biệt.

Đây là kiểm thử compiler contract. Một test runtime không thể thay thế vì mã sai target thường không biên dịch được.

### Kiểm tra retention bằng reflection

Tạo ba annotation thử nghiệm giống nhau về target nhưng khác retention:

~~~java
@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
@interface SourceTag {}

@Retention(RetentionPolicy.CLASS)
@Target(ElementType.TYPE)
@interface ClassTag {}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface RuntimeTag {}

@SourceTag
@ClassTag
@RuntimeTag
class TaggedType {}
~~~

Kết quả mong đợi:

- TaggedType.class.getAnnotation(SourceTag.class) trả null.
- TaggedType.class.getAnnotation(ClassTag.class) trả null.
- TaggedType.class.getAnnotation(RuntimeTag.class) trả annotation.

Để xác minh CLASS còn trong bytecode, dùng công cụ đọc class file hoặc bytecode library. Không dùng reflection để kết luận annotation CLASS đã bị xóa khỏi file.

### Kiểm tra annotation processor

Test compile một source fixture có annotation và xác nhận processor:

- Nhận đúng element.
- Đọc đúng giá trị annotation.
- Báo diagnostic đúng khi metadata không hợp lệ.
- Sinh file đúng tên/nội dung nếu processor có sinh mã.
- Không sinh trùng file qua nhiều processing round.

Nên có test riêng cho annotation trên source và annotation trong dependency đã biên dịch nếu processor hỗ trợ cả hai.

### Kiểm tra kế thừa và lặp

Với Inherited, test:

- Annotation có mặt trực tiếp trên superclass.
- Subclass không khai báo annotation.
- Interface có annotation nhưng class chỉ implement interface.
- So sánh getAnnotation và getDeclaredAnnotation.

Với Repeatable, test số lượng và thứ tự các giá trị qua getAnnotationsByType và getDeclaredAnnotationsByType.

### Kiểm tra type-use

Nếu framework đọc annotation trên generic argument, test phải dùng getAnnotatedType() và các subtype như AnnotatedParameterizedType, không chỉ getAnnotation() trên Field.

Với record, kiểm tra RecordComponent và các thành phần sinh tự động mà framework thực sự tiêu thụ.

## 15. Ví dụ tổng hợp: annotation cho cấu hình dịch vụ

Giả sử một framework nội bộ cần đánh dấu class chứa cấu hình dịch vụ:

~~~java
@Documented
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface ConfigSection {
    String prefix();
}

@ConfigSection(prefix = "payment")
public class PaymentConfig {
    private Duration timeout;
    private int maxAttempts;
}
~~~

Framework có thể scan classpath để tìm các class có ConfigSection, đọc prefix rồi ánh xạ các khóa cấu hình tương ứng. Vì consumer chạy lúc ứng dụng khởi động và dùng reflection, annotation cần RUNTIME.

Nếu chỉ muốn kiểm tra cấu trúc class lúc compile và sinh metadata vào source/resource, có thể thiết kế processor dùng annotation SOURCE. Nếu muốn một công cụ phân tích bytecode sau khi build, CLASS có thể đủ.

Hợp đồng target cũng cần cụ thể: ConfigSection chỉ có ý nghĩa trên class/type declaration. Nếu gắn nó lên method hoặc field, compiler sẽ báo lỗi thay vì để framework xử lý một vị trí không được định nghĩa.

## 16. Những hiểu lầm thường gặp

**“Không khai báo @Target thì annotation dùng được ở mọi nơi.”** Không đúng. Mặc định áp dụng cho declaration contexts theo quy tắc Java, không tự bao gồm mọi type-use context.

**“Không khai báo @Retention thì annotation có thể đọc bằng reflection.”** Không đúng. Retention mặc định là CLASS; reflection thông thường không đọc được annotation đó.

**“CLASS nghĩa là annotation bị compiler xóa hoàn toàn.”** Không đúng. CLASS được giữ trong class file nhưng không hiển thị qua Java reflection runtime.

**“SOURCE nghĩa là annotation processor không nhìn thấy.”** Không đúng. Processor có thể đọc annotation trên source element trong quá trình biên dịch; annotation chỉ không được giữ trong class file.

**“TYPE_PARAMETER và TYPE_USE là một.”** Không đúng. Một cái đánh dấu khai báo tham số generic, cái còn lại đánh dấu vị trí sử dụng kiểu.

**“@Inherited làm class kế thừa annotation từ interface.”** Không đúng. Nó chỉ ảnh hưởng cách reflection tìm class annotation từ superclass.

**“getAnnotation luôn trả mọi annotation lặp.”** Không đúng. Dùng getAnnotationsByType hoặc API declared tương ứng để đọc annotation repeatable.

**“Annotation tự thực thi hành vi.”** Không đúng. Compiler, processor, thư viện hoặc framework phải diễn giải metadata và cung cấp hành vi.

**“Annotation trên field và annotation trên kiểu của field được đọc giống nhau.”** Không đúng. Declaration annotation được đọc qua Field; type-use annotation được đọc qua AnnotatedType.

## 17. Tự kiểm tra mức độ hiểu

1. Target và Retention trả lời hai câu hỏi khác nhau nào?
2. Nếu một annotation không khai báo Retention, reflection có đọc được không? Vì sao?
3. Khi nào chọn SOURCE, CLASS hoặc RUNTIME?
4. Vì sao annotation processor có thể đọc SOURCE trong lúc biên dịch nhưng reflection không đọc được sau khi chạy?
5. Phân biệt TYPE_PARAMETER với TYPE_USE bằng một ví dụ generic.
6. Vì sao Field.getAnnotation() không đọc annotation gắn trên generic argument?
7. Inherited có tác dụng gì và không áp dụng cho trường hợp nào?
8. Khi nào cần Repeatable và API reflection nào đọc tất cả giá trị?
9. Làm thế nào kiểm tra một annotation CLASS vẫn còn trong class file?
10. Một framework cần scan annotation lúc runtime thì phải chọn retention và target ra sao?

Khi thiết kế annotation, hãy bắt đầu từ consumer và thời điểm consumer cần metadata. Chọn target hẹp theo vị trí có ý nghĩa, chọn retention theo compile time, bytecode tool hay runtime reflection, rồi kiểm tra đúng API quan sát. Cách làm này biến annotation thành một hợp đồng khai báo rõ ràng giữa mã nguồn và công cụ xử lý, thay vì một nhãn trang trí mà không ai biết có thể đọc ở đâu.
