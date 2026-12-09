# Annotation lưu metadata và không tự thực thi hành vi

Trong Java, annotation là một cách gắn metadata vào những thành phần như class, method, field, parameter, package hoặc kiểu dữ liệu. Metadata này có thể mô tả ý định của người viết, cung cấp thông tin cho compiler, annotation processor, công cụ build, thư viện hoặc framework.

Ví dụ, @Override cho compiler biết method được dự định ghi đè một method kế thừa. @Deprecated đánh dấu API không còn được khuyến nghị. @Entity có thể cung cấp metadata để một JPA provider ánh xạ class thành entity. @Test giúp test engine nhận diện phương thức kiểm thử.

Bản thân annotation chỉ khai báo metadata. Nó không chứa một thân hàm để tự chạy khi chương trình gặp class hoặc method được gắn annotation. Hành vi chỉ xuất hiện khi một thành phần khác đọc metadata và diễn giải nó: compiler kiểm tra, annotation processor sinh mã, Reflection đọc annotation lúc chạy hoặc framework tạo proxy và gọi logic tương ứng.

Đây là một ví dụ của tư duy khai báo: người viết mô tả thuộc tính hoặc ý định; công cụ có trách nhiệm hiểu metadata và quyết định cách xử lý. Muốn hiểu đúng cơ chế, cần tách biệt annotation, annotation declaration, annotation processing, Reflection và hành vi do framework thực hiện.

## 1. Annotation là metadata gắn với phần tử Java

Annotation bắt đầu bằng ký tự @ và tên annotation. Có thể đặt nó trước một khai báo:

~~~java
@Override
public String toString() {
    return "Order";
}
~~~

Trong ví dụ, @Override gắn metadata vào method toString. Compiler kiểm tra method này có thực sự override hoặc implement một method tương ứng trong kiểu cha hay interface hay không. Nếu không, chương trình không biên dịch được.

Annotation không làm cho method tự chạy, cũng không thay đổi thân method. Nó cung cấp một thông tin để compiler áp dụng một quy tắc kiểm tra.

Một số annotation tiêu biểu:

| Annotation | Metadata hoặc mục đích | Thành phần diễn giải |
|---|---|---|
| @Override | Method dự định ghi đè method kế thừa | Java compiler |
| @Deprecated | API không còn được khuyến nghị | Compiler, IDE và công cụ phân tích |
| @SuppressWarnings | Loại cảnh báo được yêu cầu bỏ qua | Compiler |
| @FunctionalInterface | Interface được dự định có một abstract method phù hợp | Compiler |
| @Test | Method hoặc phần tử được đánh dấu là test | Test engine |
| @Entity | Class được đánh dấu là entity persistence | JPA provider |
| @Transactional | Khai báo ngữ nghĩa transaction theo framework | Framework transaction infrastructure |

Những annotation trong bảng không có cùng cách hoạt động. Một số được compiler xử lý trực tiếp; một số chỉ có tác dụng khi thư viện hoặc framework tương ứng được cài đặt và cấu hình.

### 1.1. Metadata khác với hành vi

Giả sử có:

~~~java
@Deprecated
public void oldApi() {
    // implementation
}
~~~

@Deprecated không ngăn method được gọi. Nó đánh dấu method là API không còn được khuyến nghị. Compiler hoặc IDE có thể hiển thị cảnh báo khi code khác sử dụng method đó.

Nếu không có công cụ nào kiểm tra metadata, việc gắn annotation này không tự tạo ra một cơ chế chặn lời gọi.

Tương tự:

~~~java
@Test
public void calculatesTotal() {
    // test body
}
~~~

@Test không tự gọi method test. Test engine quét hoặc nhận danh sách test, nhận diện method có annotation và quyết định lúc nào gọi nó, cách tạo fixture, cách thu thập kết quả và báo lỗi.

### 1.2. Annotation không phải comment

Comment chủ yếu dành cho người đọc hoặc công cụ tài liệu. Annotation là cấu trúc ngôn ngữ Java, được compiler kiểm tra cú pháp và có thể được lưu trong bytecode hoặc đọc bằng Reflection tùy retention policy.

Ví dụ:

~~~java
// Method này được dự định override.
public String name() {
    return "item";
}
~~~

Comment không khiến compiler xác minh việc override. Với annotation:

~~~java
@Override
public String name() {
    return "item";
}
~~~

compiler có thể phát hiện lỗi nếu method không ghi đè một method hợp lệ.

Annotation có cấu trúc và hợp đồng rõ hơn comment, nhưng vẫn không tự thực hiện hành vi ứng dụng.

## 2. Khai báo annotation bằng @interface

Java cho phép định nghĩa annotation riêng bằng cú pháp @interface.

~~~java
public @interface Audited {
}
~~~

Có thể sử dụng annotation đó trên một class hoặc method:

~~~java
@Audited
public class PaymentService {
    public void capture() {
        // capture payment
    }
}
~~~

Audited hiện chỉ là metadata không có phần tử. Để lưu thêm thông tin, annotation có thể khai báo các phần tử (annotation elements):

~~~java
public @interface Audited {
    String action();
    String category() default "GENERAL";
}
~~~

Cách dùng:

~~~java
@Audited(action = "CAPTURE", category = "PAYMENT")
public void capture() {
    // capture payment
}
~~~

Phần tử action là bắt buộc vì không có giá trị mặc định. category có default nên người dùng có thể bỏ qua:

~~~java
@Audited(action = "REFUND")
public void refund() {
    // refund payment
}
~~~

Các phần tử annotation có cú pháp giống method declaration nhưng không có tham số, không có thân hàm và không khai báo throws.

### 2.1. Kiểu dữ liệu được phép dùng trong annotation

Kiểu trả về của annotation element bị giới hạn. Có thể dùng:

- Kiểu nguyên thủy: byte, short, int, long, float, double, char, boolean.
- String.
- Class hoặc kiểu class literal.
- Enum.
- Một kiểu annotation khác.
- Mảng của những kiểu được phép ở trên.

Ví dụ:

~~~java
public @interface Endpoint {
    String path();
    HttpMethod method() default HttpMethod.GET;
    Class<?> handler();
    String[] roles() default {};
}

enum HttpMethod {
    GET, POST, PUT, DELETE
}
~~~

Không thể dùng tùy ý một object như List<String>, Map hoặc một class nghiệp vụ làm giá trị annotation element. Annotation được thiết kế để mang metadata có cấu trúc và có thể lưu trong class file.

### 2.2. Giá trị mặc định

Một annotation element có thể khai báo default:

~~~java
public @interface RetryPolicy {
    int attempts() default 3;
    long delayMillis() default 200;
}
~~~

Cách dùng:

~~~java
@RetryPolicy
public void synchronize() {
}
~~~

Các giá trị mặc định giúp annotation ngắn gọn. Tuy nhiên, default cũng là một phần hợp đồng API. Thay đổi default ở phiên bản thư viện mới có thể làm cùng một source code được diễn giải khác khi biên dịch hoặc chạy với phiên bản khác.

Cần thận trọng với annotation dùng trong hệ thống lâu dài: document ý nghĩa của default, đơn vị của số và cách framework áp dụng giá trị đó.

### 2.3. Một phần tử có tên value có cú pháp rút gọn

Nếu annotation có một element tên value và người dùng chỉ cung cấp element đó, Java cho phép viết rút gọn:

~~~java
public @interface Roles {
    String[] value();
}
~~~

Có thể sử dụng:

~~~java
@Roles({"ADMIN", "AUDITOR"})
public class ReportService {
}
~~~

Cách viết tường minh tương đương:

~~~java
@Roles(value = {"ADMIN", "AUDITOR"})
public class ReportService {
}
~~~

Quy tắc này chỉ là cú pháp ngôn ngữ. Nó không làm cho value trở thành một lệnh được thực thi.

## 3. Meta-annotations mô tả chính annotation

Java cung cấp các annotation có thể gắn lên một annotation declaration để mô tả nơi sử dụng, vòng đời lưu trữ và một số quy tắc của nó. Chúng được gọi là meta-annotations.

Những meta-annotations quan trọng gồm:

- @Retention.
- @Target.
- @Documented.
- @Inherited.
- @Repeatable.

Chúng quy định cách compiler và công cụ hiểu annotation declaration. Không phải tất cả đều có cùng tác động và không meta-annotation nào tự thực hiện logic nghiệp vụ.

## 4. Retention policy: annotation tồn tại đến khi nào?

@Retention xác định annotation được giữ ở mức nào trong vòng đời biên dịch và thực thi.

Java có ba chính sách:

| Policy | Ý nghĩa | Có thể đọc bằng Reflection lúc chạy? |
|---|---|---|
| SOURCE | Chỉ tồn tại trong source; bị loại khỏi class file | Không |
| CLASS | Được ghi vào class file; không cần có sẵn cho Reflection runtime | Không qua API Reflection thông thường |
| RUNTIME | Được ghi vào class file và có thể đọc bằng Reflection lúc chạy | Có |

Nếu không khai báo @Retention, chính sách mặc định là CLASS.

### 4.1. SOURCE

Ví dụ:

~~~java
@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.METHOD)
public @interface GenerateLog {
}
~~~

Annotation GenerateLog chỉ có trong source. Compiler hoặc annotation processor có thể đọc nó trong quá trình biên dịch. Sau đó, annotation không được lưu như runtime annotation trong class file.

Một công cụ sinh mã có thể dùng annotation SOURCE để tạo file hỗ trợ hoặc kiểm tra source. Nếu muốn framework đọc annotation sau khi ứng dụng đã chạy, SOURCE không phù hợp.

### 4.2. CLASS

~~~java
@Retention(RetentionPolicy.CLASS)
@Target(ElementType.TYPE)
public @interface InternalModel {
}
~~~

Annotation được ghi trong class file nhưng không được Reflection API thông thường cung cấp như runtime annotation.

Retention CLASS phù hợp khi metadata cần được giữ trong bytecode cho công cụ hoặc quá trình xử lý sau biên dịch, nhưng không cần truy vấn qua Reflection khi ứng dụng đang chạy.

### 4.3. RUNTIME

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface RequiresRole {
    String value();
}
~~~

Một framework hoặc ứng dụng có thể đọc annotation:

~~~java
Method method = ReportService.class
    .getMethod("export");

RequiresRole rule =
    method.getAnnotation(RequiresRole.class);

if (rule != null) {
    System.out.println(rule.value());
}
~~~

Ở đây, Reflection đọc metadata. Dòng code kiểm tra role hoặc chặn lời gọi cần được viết riêng bởi framework hoặc ứng dụng. Annotation chỉ cung cấp dữ liệu "role nào được yêu cầu".

### 4.4. Chọn retention theo nơi cần đọc metadata

Một cách chọn phổ biến:

- Chỉ cần compiler hoặc processor khi biên dịch: SOURCE.
- Cần giữ trong bytecode cho công cụ xử lý class nhưng không cần Reflection runtime: CLASS.
- Cần framework quét annotation lúc ứng dụng chạy: RUNTIME.

Không nên mặc định mọi annotation đều cần RUNTIME. Runtime retention có thể làm metadata tồn tại trong class file và được Reflection truy cập, nhưng cũng tạo phụ thuộc runtime vào class, classloader và thư viện chứa annotation.

## 5. Target: annotation được phép đặt ở đâu?

@Target giới hạn những vị trí Java cho phép dùng annotation.

Ví dụ:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target({
    ElementType.TYPE,
    ElementType.METHOD,
    ElementType.FIELD
})
public @interface Audited {
    String action();
}
~~~

Annotation Audited có thể gắn lên class, method và field. Nếu đặt lên parameter hoặc local variable, compiler sẽ báo lỗi vì các vị trí đó không nằm trong danh sách.

Một số ElementType:

| ElementType | Vị trí |
|---|---|
| TYPE | Class, interface, enum, annotation type |
| FIELD | Field, bao gồm enum constant |
| METHOD | Method |
| PARAMETER | Parameter của method hoặc constructor |
| CONSTRUCTOR | Constructor |
| LOCAL_VARIABLE | Biến cục bộ |
| ANNOTATION_TYPE | Một annotation declaration |
| PACKAGE | Package declaration |
| TYPE_PARAMETER | Khai báo type parameter |
| TYPE_USE | Vị trí sử dụng kiểu dữ liệu |
| MODULE | Module declaration |
| RECORD_COMPONENT | Record component trong Java hỗ trợ record |

Nếu bỏ @Target, annotation có thể được dùng ở các declaration context theo quy tắc của Java, nhưng không mặc nhiên có nghĩa mọi type-use context đều hợp lệ. Khi thiết kế annotation công khai, nên khai báo target rõ để tránh sử dụng sai ý nghĩa.

### 5.1. TYPE_USE và TYPE_PARAMETER khác nhau

Ví dụ:

~~~java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
public @interface NonNull {
}
~~~

Có thể gắn annotation vào vị trí sử dụng kiểu:

~~~java
List<@NonNull String> names;
~~~

TYPE_PARAMETER áp dụng vào khai báo tham số kiểu:

~~~java
@Target(ElementType.TYPE_PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
public @interface ImmutableType {
}

class Box<@ImmutableType T> {
}
~~~

Hai vị trí này khác nhau: một bên đánh dấu khai báo tham số kiểu, bên kia đánh dấu cách một kiểu được sử dụng. Các công cụ phân tích nullness, taint hoặc type checking có thể tận dụng metadata đó.

## 6. Các meta-annotation còn lại

### 6.1. @Documented

@Documented yêu cầu Javadoc đưa annotation vào tài liệu API được sinh ra trong những vị trí phù hợp.

~~~java
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface PublicApi {
}
~~~

Nó ảnh hưởng đến tài liệu được tạo, không làm thay đổi hành vi method.

### 6.2. @Inherited

@Inherited cho phép một annotation trên class được kế thừa khi truy vấn annotation trên subclass theo Reflection API tương ứng.

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface ManagedComponent {
}
~~~

Nếu class cha được gắn @ManagedComponent, subclass có thể nhận annotation này qua Class.getAnnotation.

Điều quan trọng:

- @Inherited chỉ áp dụng cho annotation trên class.
- Nó không làm annotation trên interface tự động được kế thừa như annotation class.
- Nó không áp dụng cho method hoặc field.
- Class.getDeclaredAnnotation chỉ tìm annotation khai báo trực tiếp trên class hiện tại.
- Class.getAnnotation có thể trả annotation kế thừa nếu annotation type được đánh dấu @Inherited.

Ví dụ:

~~~java
@ManagedComponent
class BaseService {
}

class BillingService extends BaseService {
}
~~~

~~~java
boolean inherited =
    BillingService.class
        .isAnnotationPresent(ManagedComponent.class);
~~~

Với annotation ManagedComponent ở trên, kết quả có thể là true do @Inherited. Nếu bỏ @Inherited, truy vấn trên subclass không tự lấy annotation từ superclass.

### 6.3. @Repeatable

@Repeatable cho phép một annotation xuất hiện nhiều lần trên cùng một phần tử.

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

Cách dùng:

~~~java
@Role("ADMIN")
@Role("AUDITOR")
class ReportService {
}
~~~

Compiler biểu diễn nhiều lần xuất hiện thông qua annotation container Roles theo quy tắc của Java. Khi đọc, nên dùng getAnnotationsByType để nhận các annotation lặp:

~~~java
Role[] roles =
    ReportService.class.getAnnotationsByType(Role.class);
~~~

getAnnotation và getDeclaredAnnotation có thể cho thấy annotation container tùy trường hợp; getAnnotationsByType được thiết kế để xử lý repeatable annotation một cách thuận tiện.

## 7. Compiler kiểm tra một số annotation trực tiếp

Một số annotation chuẩn của Java có ngữ nghĩa được compiler quy định. Không cần framework riêng để chúng có tác dụng kiểm tra hoặc phát cảnh báo.

### 7.1. @Override

~~~java
class BaseHandler {
    public void handle() {
    }
}

class JsonHandler extends BaseHandler {
    @Override
    public void handle() {
    }
}
~~~

Compiler xác minh method handle thực sự override method tương ứng. Nếu đổi tên method thành handles, annotation không còn hợp lệ và compilation thất bại.

@Overrride không thay đổi dispatch hoặc thân method; cơ chế override vốn có của Java mới quyết định method nào được gọi lúc runtime.

### 7.2. @Deprecated

~~~java
@Deprecated(since = "2.0", forRemoval = true)
public void oldExport() {
}
~~~

Annotation đánh dấu API đã deprecated và có thể được loại bỏ trong tương lai. Compiler và IDE có thể cảnh báo code gọi API này.

Nó không tự xóa method, không tự chặn lời gọi và không tự chuyển code sang API mới. Việc migration cần được thực hiện bởi lập trình viên hoặc công cụ riêng.

### 7.3. @SuppressWarnings

~~~java
@SuppressWarnings("unchecked")
List<String> names = (List<String>) rawValue;
~~~

Annotation yêu cầu compiler bỏ qua một loại cảnh báo trong phạm vi được phép. Nó không sửa nguyên nhân cảnh báo và cũng không làm phép ép kiểu trở nên an toàn.

Nên giới hạn phạm vi suppression ở phần code nhỏ nhất có thể và giải thích lý do khi cảnh báo không thể tránh.

### 7.4. @FunctionalInterface

~~~java
@FunctionalInterface
public interface Mapper<T, R> {
    R map(T input);
}
~~~

Compiler kiểm tra interface phù hợp với khái niệm functional interface. Interface có thể có default method hoặc static method mà vẫn có một abstract method phù hợp.

Annotation này là một kiểm tra hợp đồng ở thời điểm biên dịch; nó không tự tạo lambda hay gọi method.

## 8. Annotation processing ở thời điểm biên dịch

Java annotation processing cho phép công cụ chạy trong quá trình biên dịch để đọc annotation và tạo mã nguồn, tài nguyên hoặc báo lỗi.

Processor là một thành phần chương trình riêng. Annotation chỉ cung cấp metadata mà processor đọc. Hành vi sinh mã hoặc kiểm tra xảy ra do processor được compiler hoặc build tool kích hoạt.

### 8.1. Ví dụ annotation được processor đọc

Annotation:

~~~java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateBuilder {
}
~~~

Sử dụng:

~~~java
@GenerateBuilder
public class Customer {
    private String name;
    private int age;
}
~~~

Một annotation processor có thể phát hiện class Customer có @GenerateBuilder rồi sinh class CustomerBuilder. Source annotation không cần tồn tại trong bytecode runtime nếu công việc đã hoàn tất ở thời điểm biên dịch.

### 8.2. Processor là code chạy trong build

Một processor thường kế thừa AbstractProcessor:

~~~java
@SupportedAnnotationTypes("example.GenerateBuilder")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public class BuilderProcessor extends AbstractProcessor {

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        for (Element element :
                roundEnv.getElementsAnnotatedWith(
                    GenerateBuilder.class)) {
            // Inspect element and generate source.
        }

        return true;
    }
}
~~~

Ví dụ trên chỉ phác họa điểm vào chính. Processor thực tế cần xử lý nhiều vấn đề:

- Kiểm tra loại phần tử được annotation.
- Đọc annotation element và default.
- Xác thực cấu trúc class.
- Xử lý nhiều processing rounds.
- Sinh source bằng Filer.
- Báo lỗi và cảnh báo bằng Messager.
- Tránh sinh trùng file.
- Xử lý type, generic và nested class.
- Phối hợp với phiên bản Java và build tool.

Processor được thực thi trong quá trình build. Không phải annotation tự chạy đoạn code trên.

### 8.3. Processing rounds

Compiler có thể chạy annotation processing theo nhiều vòng. Processor sinh thêm source; source mới có thể chứa annotation và kích hoạt processor trong vòng tiếp theo.

Một processor cần xác định annotation nào đã xử lý và khi nào không còn source mới. Nó không nên giả định chỉ có một vòng.

Nếu processor sinh file trùng tên ở nhiều vòng, build có thể lỗi. Vì vậy, cần kiểm tra trạng thái xử lý và đặt tên output ổn định.

### 8.4. Filer và Messager

Filer là API để processor tạo source file, class file hoặc resource trong môi trường annotation processing. Messager giúp gửi diagnostic như NOTE, WARNING hoặc ERROR.

Ví dụ khái niệm:

~~~java
processingEnv.getMessager().printMessage(
    Diagnostic.Kind.ERROR,
    "Class cần có constructor phù hợp",
    element
);
~~~

Processor có thể từ chối build nếu metadata không thỏa hợp đồng. Đây là một cách đưa quy tắc khai báo vào kiểm tra tĩnh trước khi chương trình chạy.

### 8.5. Processor không nên bị nhầm với runtime framework

Processor hoạt động trong quá trình compile. Framework runtime có thể đọc annotation đã lưu trong class file và tạo hành vi khi ứng dụng chạy.

Hai cơ chế khác nhau:

| Cơ chế | Thời điểm | Đầu vào | Kết quả thường gặp |
|---|---|---|---|
| Annotation processing | Build/compile | Source elements và annotations | Generated source/resource hoặc diagnostic |
| Reflection | Runtime | Class metadata | Đọc annotation, method, field |
| Framework scanning | Startup hoặc runtime | Classpath và metadata | Đăng ký bean, route, mapping |
| Proxy/AOP | Runtime | Metadata và cấu trúc bean | Intercept method invocation |
| Compiler built-in checks | Compile | Annotation chuẩn và source | Kiểm tra, warning hoặc error |

## 9. Reflection đọc annotation lúc runtime

Nếu annotation có retention RUNTIME, chương trình có thể đọc metadata bằng Reflection API.

Ví dụ:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface RequiresRole {
    String value();
}
~~~

Khai báo method:

~~~java
class ReportService {
    @RequiresRole("REPORT_ADMIN")
    public void export() {
    }
}
~~~

Đọc annotation:

~~~java
Method method =
    ReportService.class.getMethod("export");

RequiresRole annotation =
    method.getAnnotation(RequiresRole.class);

if (annotation != null) {
    String requiredRole = annotation.value();
    System.out.println(requiredRole);
}
~~~

Đoạn code chỉ đọc metadata và in giá trị. Muốn bảo vệ method, ứng dụng phải có một thành phần kiểm tra quyền trước khi gọi method hoặc một framework intercept lời gọi.

### 9.1. Các API Reflection thường dùng

| API | Mục đích |
|---|---|
| getAnnotation | Đọc annotation, có thể xét kế thừa theo quy tắc áp dụng |
| getDeclaredAnnotation | Chỉ đọc annotation khai báo trực tiếp trên phần tử |
| getAnnotations | Lấy annotation hiện diện theo quy tắc của API |
| getDeclaredAnnotations | Lấy annotation khai báo trực tiếp |
| getAnnotationsByType | Đọc annotation theo kiểu, hỗ trợ repeatable |
| isAnnotationPresent | Kiểm tra có annotation hay không |

Class, Method, Field, Constructor, Parameter và các phần tử phản chiếu khác có API phù hợp. Type-use annotation có thể cần AnnotatedType API thay vì chỉ đọc annotation từ Method hoặc Field.

### 9.2. Reflection không tự thi hành quy tắc

Ví dụ:

~~~java
if (method.isAnnotationPresent(RequiresRole.class)) {
    // The application still has to check the current user's role.
}
~~~

Việc phát hiện annotation không tự bảo đảm quyền truy cập. Code kiểm tra quyền cần biết người dùng hiện tại, vai trò, tài nguyên, chính sách và cách xử lý khi không đủ quyền.

Nếu chỉ đánh dấu @RequiresRole mà không có interceptor, filter hoặc code gọi đọc annotation, metadata có thể không tạo ra tác dụng gì.

### 9.3. Hiệu năng và khả năng quan sát

Reflection có chi phí và cần cân nhắc trong hệ thống quét nhiều class hoặc method. Framework thường quét một lần khi startup, xây metadata cache hoặc tạo registry để tránh lặp lại cùng công việc.

Cần đo hiệu năng thực tế. Không nên giả định mọi Reflection đều quá chậm hoặc mọi annotation scanning đều miễn phí.

## 10. Framework diễn giải annotation để tạo hành vi

Nhiều framework Java dùng annotation như một DSL nhỏ: người viết mô tả metadata trên class hoặc method, framework đọc metadata và thiết lập hành vi.

### 10.1. Spring-style dependency injection

~~~java
@Component
public class InvoiceService {
    private final InvoiceRepository repository;

    public InvoiceService(InvoiceRepository repository) {
        this.repository = repository;
    }
}
~~~

@Component đánh dấu class như một candidate để component scanning của Spring phát hiện và đăng ký bean, tùy cấu hình ứng dụng.

Annotation không tự khởi tạo object. ApplicationContext và bean factory thực hiện việc quét, tạo bean, giải quyết dependency và quản lý vòng đời.

### 10.2. Transaction annotation

~~~java
@Transactional
public void transfer(Account source, Account target, BigDecimal amount) {
    // update both accounts
}
~~~

Trong Spring, @Transactional cung cấp metadata cho transaction infrastructure. Framework có thể tạo proxy hoặc dùng cơ chế weaving phù hợp để mở, commit hoặc rollback transaction quanh lời gọi method.

Điều này phụ thuộc cách cấu hình framework và cách method được gọi. Một số trường hợp như self-invocation có thể không đi qua proxy, nên annotation không tạo transaction như người viết mong đợi.

Cần hiểu ranh giới proxy, propagation, isolation, rollback rules và loại exception. Không thể kết luận chỉ cần thêm @Transactional là mọi thao tác bên trong luôn atomic trong mọi tình huống.

### 10.3. JPA entity mapping

~~~java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(name = "display_name")
    private String displayName;
}
~~~

@Entity, @Table, @Id và @Column mô tả mapping giữa class và bảng/cột. JPA provider đọc metadata để quản lý persistence context, tạo SQL và ánh xạ dữ liệu.

Annotation không tự kết nối database hay ghi dữ liệu. EntityManager, provider, transaction và datasource thực hiện công việc đó.

### 10.4. Test framework

~~~java
class PriceServiceTest {
    @Test
    void calculatesDiscount() {
        // assertions
    }
}
~~~

@Test là metadata để test engine phát hiện test method. Engine chịu trách nhiệm discovery, khởi tạo fixture, gọi method, thu thập exception và báo kết quả.

Không có test engine hoặc cấu hình phù hợp, annotation @Test không tự chạy test.

### 10.5. JAX-RS hoặc Spring MVC mapping

~~~java
@Path("/orders")
public class OrderResource {
    @GET
    @Path("/{id}")
    public Order getOrder(@PathParam("id") String id) {
        return service.find(id);
    }
}
~~~

Các annotation mô tả route, HTTP method và cách ánh xạ path parameter. Runtime framework đăng ký endpoint, nhận request, chuyển đổi tham số và gọi method.

Đường dẫn HTTP không được thực thi bởi annotation. Dispatcher hoặc runtime server đọc metadata và điều phối request.

## 11. Meta-annotations và composed annotations

Framework có thể cho phép tạo annotation kết hợp từ nhiều annotation khác. Ví dụ, một annotation tùy chỉnh có thể gắn các annotation chuẩn hoặc annotation framework để tái sử dụng cấu hình.

~~~java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Component
public @interface ApplicationService {
}
~~~

Trong framework có hỗ trợ meta-annotation scanning, @ApplicationService có thể được hiểu như một stereotype tương tự @Component.

Điều này giúp vocabulary của ứng dụng gần với miền nghiệp vụ hơn. Thay vì gắn nhiều annotation lặp lại ở mọi class, người viết có thể tạo một annotation có ý nghĩa cụ thể.

Tuy nhiên, cách framework tìm meta-annotations, xử lý alias và merge attribute phụ thuộc framework. Java language không tự quy định mọi annotation lồng nhau sẽ được hợp nhất theo cùng một cách.

### 11.1. Composed annotation không phải macro Java tổng quát

Một annotation kết hợp không tự thay thế source code hoặc chạy các lệnh tùy ý. Framework cần có logic đọc meta-annotation và diễn giải cấu hình.

Nếu framework không hỗ trợ meta-annotation, annotation tùy chỉnh có thể chỉ là metadata không được nhận diện.

### 11.2. Alias và attribute override

Một số framework cho phép annotation tùy chỉnh ánh xạ thuộc tính của nó sang thuộc tính annotation meta. Cơ chế alias này là tính năng của framework, không phải quy tắc chung của Java.

Khi dùng, cần đọc rõ quy tắc precedence, default và conflict. Nếu hai meta-annotation khai báo thuộc tính mâu thuẫn, framework có thể từ chối hoặc áp dụng một quy tắc cụ thể.

## 12. Annotation và mô hình lập trình khai báo

Annotation là metadata; nó có thể được dùng làm một phần của DSL khai báo khi một thành phần khác hiểu metadata đó.

Ví dụ:

~~~java
@Route(path = "/orders", method = HttpMethod.GET)
public Order getOrder() {
    return service.findCurrent();
}
~~~

Người viết khai báo route và HTTP method. Dispatcher diễn giải metadata để đăng ký endpoint.

Tuy nhiên, method body vẫn là code imperative hoặc functional tùy cách viết. Annotation không biến toàn bộ method thành khai báo.

Có thể phân biệt:

| Thành phần | Vai trò |
|---|---|
| Annotation declaration | Định nghĩa loại metadata và các element |
| Annotation usage | Gắn giá trị metadata vào class/method/field |
| Processor hoặc framework | Đọc và diễn giải metadata |
| Generated code/proxy/registry | Cơ chế có thể được tạo ra từ metadata |
| Method body | Logic thực tế chạy khi method được gọi |

Một ứng dụng có thể kết hợp declarative metadata và imperative implementation. Đây là cách phổ biến trong Java: annotation mô tả cấu hình hoặc ý định; framework đảm nhiệm boilerplate; code nghiệp vụ vẫn thực hiện xử lý cụ thể.

### 12.1. Annotation không thay thế schema hoặc type system

Compiler kiểm tra cú pháp và một số điều kiện của annotation. Nhưng annotation tùy chỉnh không tự thêm type checking cho mọi quy tắc nghiệp vụ.

Ví dụ @NonNull do dự án tự định nghĩa không tự ngăn null ở runtime. Cần static analyzer, annotation processor, compiler plugin hoặc framework có hỗ trợ để diễn giải nó.

Tương tự, @Range(min = 1, max = 10) không tự validate dữ liệu nếu không có Bean Validation provider hoặc code kiểm tra.

### 12.2. Metadata có thể khai báo chính sách nhưng phải có enforcement point

Một annotation như @RequiresRole chỉ có ý nghĩa bảo vệ khi lời gọi đi qua một enforcement point. Nếu method được gọi trực tiếp mà không qua interceptor, hoặc một code path bỏ qua framework, chính sách có thể không được thực thi.

Thiết kế bảo mật cần xác định nơi kiểm tra có thẩm quyền. Annotation giúp mô tả policy; interceptor hoặc service security layer mới áp dụng policy.

## 13. Những giới hạn và rủi ro khi dùng annotation

### 13.1. Annotation không phải nơi tốt cho cấu hình quá lớn

Annotation element có giới hạn kiểu dữ liệu và thường được ghi trong class metadata. Nếu cần cấu hình động, danh sách lớn, bí mật, truy vấn hoặc biểu thức phức tạp, file cấu hình hoặc registry riêng thường phù hợp hơn.

Ví dụ, danh sách hàng nghìn tenant hoặc policy thay đổi theo giờ không nên nhúng vào annotation declaration. Annotation phù hợp hơn với metadata tương đối ổn định gắn với source code.

### 13.2. Metadata có thể lệch với hành vi thực tế

Một method có thể được gắn @Transactional nhưng không đi qua proxy. Một endpoint có thể có @RequiresRole nhưng một đường gọi nội bộ bỏ qua interceptor. Một class có @Entity nhưng không được đăng ký với persistence unit.

Vì vậy, cần kiểm tra cả metadata lẫn wiring thực tế của framework.

### 13.3. Reflection phụ thuộc retention và classloader

Nếu annotation không có RUNTIME retention, Reflection thông thường không đọc được annotation đó khi ứng dụng chạy.

Trong môi trường nhiều classloader, plugin hoặc module, framework cần đảm bảo quét đúng classpath và dùng đúng class identity. Hai class có cùng tên nhưng được nạp bởi hai classloader khác nhau không nhất thiết là cùng một kiểu.

### 13.4. Thay đổi annotation API có thể ảnh hưởng tương thích

Annotation được dùng như một phần API công khai. Thay đổi tên element, kiểu, default, target hoặc retention có thể ảnh hưởng source compatibility, binary compatibility hoặc runtime behavior.

Ví dụ, thêm một element bắt buộc không có default có thể khiến source cũ không biên dịch. Thay retention từ RUNTIME sang CLASS có thể làm framework không còn đọc được metadata khi chạy.

Cần quản lý version và migration như với các API khác.

### 13.5. Quá nhiều annotation làm cấu hình khó hiểu

Nếu một class có nhiều annotation từ nhiều framework, thứ tự xử lý, meta-annotation, alias và precedence có thể khó theo dõi.

Nên dùng annotation có ý nghĩa miền, giữ cấu hình ở nơi phù hợp và tránh lặp lại các giá trị có thể được suy ra hoặc đặt ở cấp chung.

### 13.6. Annotation processing có thể ảnh hưởng build

Processor chạy code trong quá trình biên dịch và có thể đọc source metadata, tạo file hoặc báo lỗi. Processor lỗi, không tương thích với phiên bản compiler hoặc sinh mã không ổn định có thể làm build thất bại.

Cần pin phiên bản processor, kiểm tra generated source và giữ build có thể tái lập. Processor không nên dựa vào trạng thái ngoài không được kiểm soát nếu muốn build deterministic.

## 14. Kiểm thử annotation và thành phần diễn giải

Kiểm thử cần phân biệt metadata được khai báo đúng với hành vi do processor hoặc framework tạo ra.

### 14.1. Kiểm thử cấu trúc annotation

Có thể kiểm tra:

- Annotation có đúng @Retention không?
- @Target có giới hạn đúng vị trí không?
- Element bắt buộc và default có đúng không?
- Repeatable container có đúng không?
- @Inherited có thực sự cần không?
- Giá trị enum, class literal và array có được khai báo hợp lệ không?

Một số lỗi được compiler phát hiện, nhưng vẫn nên có test cho các hợp đồng metadata quan trọng.

### 14.2. Kiểm thử annotation processor

Processor nên được kiểm thử với source fixture:

- Source có annotation hợp lệ.
- Thiếu element bắt buộc.
- Gắn annotation sai target.
- Class có cấu trúc không được hỗ trợ.
- Nhiều processing rounds.
- Tên generated file bị trùng.
- Generated source biên dịch được.
- Diagnostic có vị trí và thông báo hữu ích.

Có thể dùng Java Compiler API hoặc test framework hỗ trợ annotation processor để biên dịch source mẫu và kiểm tra output.

### 14.3. Kiểm thử Reflection

Với annotation RUNTIME:

~~~java
@Test
void readsRoleMetadata() throws Exception {
    Method method =
        ReportService.class.getMethod("export");

    RequiresRole annotation =
        method.getAnnotation(RequiresRole.class);

    assertNotNull(annotation);
    assertEquals("REPORT_ADMIN", annotation.value());
}
~~~

Nên kiểm tra cả trường hợp annotation vắng mặt, kế thừa, repeatable và type-use nếu hệ thống sử dụng chúng.

### 14.4. Kiểm thử hành vi framework

Nếu annotation được dùng cho transaction, route, dependency injection hoặc security, cần integration test chứng minh framework thật sự áp dụng hành vi:

- Request đúng route gọi đúng handler.
- Transaction rollback khi có exception theo cấu hình.
- Bean được tạo và dependency được inject.
- Security interceptor từ chối người dùng không đủ quyền.
- Entity mapping đọc và ghi đúng dữ liệu.
- Test engine phát hiện test method.

Chỉ kiểm tra annotation hiện diện không chứng minh framework đã thực thi đúng hành vi.

### 14.5. Kiểm thử không phụ thuộc vào annotation khi có thể

Nếu một quy tắc nghiệp vụ quan trọng có thể được kiểm tra bằng service hoặc domain logic độc lập, nên có test cho logic đó ngoài integration test annotation. Điều này giúp tách lỗi trong quy tắc nghiệp vụ khỏi lỗi wiring của framework.

## 15. Ví dụ tổng hợp: khai báo policy và interceptor

Ta định nghĩa annotation:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface RequiresRole {
    String value();
}
~~~

Dùng trên service:

~~~java
public class ReportService {

    @RequiresRole("REPORT_ADMIN")
    public void export() {
        // Generate report
    }
}
~~~

Một interceptor có thể đọc metadata trước khi cho phép gọi:

~~~java
public Object invoke(
        Object target,
        Method method,
        Object[] args) throws Exception {

    RequiresRole rule =
        method.getAnnotation(RequiresRole.class);

    if (rule != null &&
            !currentUserHasRole(rule.value())) {
        throw new SecurityException("Access denied");
    }

    return method.invoke(target, args);
}
~~~

Đây là ví dụ giản lược. Hệ thống thật cần xử lý method kế thừa, interface, bridge method, proxy, exception wrapping, context người dùng và các đường gọi không đi qua interceptor.

Điểm cần nhớ:

1. @RequiresRole lưu metadata.
2. Reflection đọc metadata.
3. Interceptor diễn giải role cần có.
4. Security service xác định người dùng hiện tại có role hay không.
5. Interceptor quyết định cho phép hoặc từ chối lời gọi.

Nếu bỏ interceptor, annotation vẫn còn trên method nhưng không có enforcement nào xảy ra.

## 16. Quy trình thiết kế một annotation

1. **Xác định mục đích metadata.** Annotation mô tả điều gì và ai sẽ đọc nó?
2. **Chọn target.** Annotation được phép đặt lên class, method, field, parameter hay type-use?
3. **Chọn retention.** Metadata chỉ cần ở source, trong class file hay runtime?
4. **Thiết kế element tối thiểu.** Chỉ thêm những giá trị cần thiết; chọn kiểu hợp lệ và default có ý nghĩa.
5. **Xác định semantics.** Mỗi element có đơn vị, default, precedence và phạm vi áp dụng nào?
6. **Chọn cơ chế diễn giải.** Compiler, processor, Reflection hay framework sẽ đọc metadata?
7. **Xác định enforcement point.** Nếu metadata đại diện policy, thành phần nào bảo đảm policy được áp dụng trên mọi đường gọi?
8. **Quản lý version.** Thay đổi element, retention, target hoặc default cần chiến lược tương thích.
9. **Kiểm thử nhiều tầng.** Kiểm tra declaration, processor, Reflection và hành vi framework.
10. **Tài liệu hóa giới hạn.** Nêu rõ trường hợp annotation không có tác dụng nếu thiếu processor hoặc framework.

## 17. Nguyên tắc ghi nhớ

Annotation trong Java là metadata gắn với các phần tử chương trình. @interface định nghĩa loại metadata; @Retention quy định vòng đời; @Target quy định vị trí; các meta-annotation khác bổ sung quy tắc tài liệu, kế thừa hoặc lặp.

Compiler có thể kiểm tra annotation chuẩn; annotation processor có thể đọc source metadata và sinh mã khi build; Reflection có thể đọc annotation RUNTIME; framework có thể quét metadata để tạo bean, route, transaction, mapping hoặc security interception. Những hành vi đó đến từ thành phần diễn giải, không đến từ annotation tự thân.

**Annotation mô tả thông tin; compiler, processor hoặc framework mới quyết định xử lý thông tin đó như thế nào.** Khi thiết kế annotation, hãy xác định rõ ai đọc nó, đọc ở thời điểm nào, metadata tồn tại bao lâu và thành phần nào thực thi hoặc cưỡng chế quy tắc tương ứng.
