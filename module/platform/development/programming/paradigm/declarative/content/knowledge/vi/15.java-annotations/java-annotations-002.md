# Đối tượng đọc annotation ở lúc biên dịch, khởi động hoặc chạy

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích annotation là metadata khai báo gắn với chương trình Java.
- Phân biệt ba thời điểm một công cụ có thể đọc annotation: lúc biên dịch, lúc khởi động ứng dụng và trong khi chương trình chạy.
- Hiểu vai trò của compiler, annotation processor, bytecode tool, framework bootstrap và reflection.
- Chọn RetentionPolicy phù hợp với nơi tiêu thụ metadata.
- Dùng Target và các meta-annotation để quy định vị trí, cách kế thừa và khả năng lặp của annotation.
- Thiết kế annotation tự tạo với kiểu phần tử và giá trị mặc định hợp lệ.
- Hiểu cách annotation processor kiểm tra mã và sinh mã trong các vòng xử lý biên dịch.
- Nhận biết chi phí quét annotation lúc khởi động và lúc chạy.
- Kiểm thử để bảo đảm annotation được lưu, đọc và diễn giải đúng ở đúng giai đoạn.

## 1. Annotation là metadata khai báo

Annotation trong Java là metadata được gắn vào khai báo hoặc vị trí được ngôn ngữ cho phép. Nó có thể mô tả ý định, hợp đồng, quy tắc hoặc thông tin bổ sung về class, method, field, parameter, package, module hay vị trí sử dụng kiểu.

Ví dụ:

~~~java
@Override
public String toString() {
    return "Order";
}
~~~

Annotation Override nói với compiler rằng method này được dự định ghi đè một method từ lớp cha hoặc interface. Compiler có thể kiểm tra ý định đó và báo lỗi nếu method không thực sự override.

Một ví dụ khác:

~~~java
@Deprecated
public void oldCalculatePrice() {
    // API cũ
}
~~~

Deprecated đánh dấu API là đã lỗi thời hoặc không nên dùng cho mã mới. Công cụ biên dịch, IDE hoặc tài liệu có thể sử dụng metadata này để cảnh báo người gọi.

Annotation mô tả thông tin; một thành phần khác quyết định cách diễn giải thông tin đó. Annotation tự nó không chạy câu lệnh, không gọi API và không tự thay đổi hành vi của chương trình.

Đây là điểm liên hệ với lập trình khai báo: mã nguồn mô tả một thuộc tính hoặc ý định, còn compiler, processor, framework hay runtime là thành phần đọc metadata và thực hiện quy tắc tương ứng.

## 2. Ba thời điểm tiêu thụ annotation

Một annotation có thể được đọc ở những giai đoạn khác nhau trong vòng đời phần mềm. Cần phân biệt thời điểm annotation được khai báo với thời điểm một công cụ tiêu thụ nó.

~~~text
Java source
    |
    v
Compilation
    |
    +--> Compiler checks
    |
    +--> Annotation processors
    |       |
    |       +--> Diagnostics
    |       +--> Generated source / resources
    |
    v
Class files
    |
    +--> Bytecode / class-file tools
    |
    v
Application startup
    |
    +--> Framework scans metadata
    +--> Builds registries / dependency graph
    |
    v
Application runtime
    |
    +--> Reflection reads runtime annotations
    +--> Application invokes behavior
~~~

Ba mốc thường được nhắc đến:

1. **Lúc biên dịch**: compiler hoặc annotation processor đọc annotation trong quá trình tạo chương trình.
2. **Lúc khởi động**: framework hoặc container quét metadata để xây dựng registry, route, dependency graph hoặc cấu hình.
3. **Trong khi chạy**: code dùng reflection hoặc API tương đương để đọc annotation và quyết định hành vi tại thời điểm thực thi.

Không phải annotation nào cũng có mặt ở cả ba giai đoạn. Khả năng đọc phụ thuộc retention, cách công cụ hoạt động và việc công cụ đó có được cấu hình để xử lý annotation hay không.

## 3. Lúc biên dịch: compiler và annotation processor

### 3.1. Compiler đọc annotation để kiểm tra hợp đồng

Java có các annotation chuẩn hỗ trợ compiler và công cụ phát triển.

Ví dụ:

~~~java
@Override
public void execute() {
    // ...
}
~~~

Nếu lớp không có method phù hợp để override, compiler báo lỗi. Annotation giúp thể hiện ý định và cho phép phát hiện sai sót sớm.

~~~java
@FunctionalInterface
interface PriceRule {
    long calculate(long amount);
}
~~~

FunctionalInterface đánh dấu interface được dự định có một abstract method phù hợp với functional interface. Compiler kiểm tra hợp đồng này.

~~~java
@SuppressWarnings("unchecked")
List<String> names = (List<String>) rawValue;
~~~

SuppressWarnings yêu cầu compiler giảm hoặc bỏ một loại cảnh báo trong phạm vi được chỉ định. Đây không phải cách sửa nguyên nhân của cảnh báo; nó chỉ điều khiển việc báo cảnh báo.

Compiler có thể có quy tắc riêng cho annotation chuẩn. Việc một annotation tùy chỉnh có tên hoặc cấu trúc tương tự không tự làm compiler hiểu ý nghĩa đó.

### 3.2. Annotation processor làm gì?

Annotation processing là cơ chế cho phép công cụ chạy trong quá trình biên dịch để phân tích metadata và tạo thêm source file, class file hoặc resource.

Ví dụ, một processor có thể:

- Kiểm tra class có đủ annotation bắt buộc.
- Phát hiện hai route bị trùng.
- Kiểm tra kiểu dữ liệu có tương thích với annotation.
- Sinh adapter hoặc serializer.
- Sinh registry để framework không phải quét classpath lúc chạy.
- Tạo mã truy cập an toàn kiểu thay cho reflection.

Processor làm việc với mô hình chương trình qua các API trong package javax.annotation.processing và javax.lang.model.

Một processor thường nhận tập annotation type cần hỗ trợ, đọc các phần tử chương trình được đánh dấu, rồi phát diagnostic hoặc sinh file đầu ra.

### 3.3. Ví dụ annotation và processor

Khai báo một annotation:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateTableAdapter {
    String table();
}
~~~

Sử dụng annotation:

~~~java
@GenerateTableAdapter(table = "orders")
public class Order {
    private long id;
    private long total;
}
~~~

Một annotation processor có thể đọc table và thông tin class Order để sinh một adapter hoặc metadata registry.

Ở mức khái niệm, processor thực hiện:

~~~text
Find elements annotated with GenerateTableAdapter
             |
             v
Read annotation values and type information
             |
             v
Validate class structure
             |
        +----+----+
        |         |
        v         v
   Report error  Generate adapter source
                    |
                    v
               Compile generated source
~~~

Annotation có retention SOURCE phù hợp khi metadata chỉ cần trong quá trình biên dịch và không cần lưu vào class file để runtime đọc.

### 3.4. Processor không sửa trực tiếp source đã viết

Annotation processor thường tạo file mới thông qua Filer thay vì sửa trực tiếp source file đầu vào. Nó có thể sinh mã bổ sung để compiler tiếp tục biên dịch trong các vòng xử lý tiếp theo.

Điều này giúp quá trình build có thể theo dõi file được tạo và tránh việc processor âm thầm thay đổi mã nguồn của lập trình viên.

Processor nên tạo đầu ra xác định từ đầu vào đã cho. Nếu kết quả phụ thuộc thời gian hiện tại, mạng hoặc trạng thái máy cục bộ, build có thể khó tái lập.

### 3.5. Các vòng xử lý annotation

Một lần biên dịch có thể có nhiều processing round:

1. Compiler tìm các annotation cần xử lý.
2. Processor phân tích phần tử hiện có.
3. Processor sinh source hoặc resource.
4. Compiler nhận các file được sinh và tiếp tục vòng xử lý.
5. Các processor có thể xử lý annotation xuất hiện trong mã mới.
6. Khi không còn source mới cần xử lý, quá trình kết thúc.

Processor cần tránh sinh lại cùng một file ở nhiều vòng. Nếu hai processor cùng cố tạo một tên file, build có thể thất bại vì xung đột.

### 3.6. Cấu hình processor trong build

Annotation processor cần được cấu hình trong build tool hoặc compiler invocation. Không nên giả định mọi processor có mặt trên classpath đều tự động chạy trong mọi phiên bản JDK và mọi cấu hình.

Cần quản lý rõ:

- Processor dependency và phiên bản.
- Processor path hoặc module path.
- Annotation type mà processor hỗ trợ.
- Phiên bản Java source mà processor hiểu.
- File được sinh ra và thư mục output.
- Cách build incremental xử lý khi đầu vào thay đổi.

Với dự án có nhiều processor, nên khóa phiên bản và kiểm tra build sạch để tránh khác biệt giữa máy lập trình viên và CI.

## 4. RetentionPolicy quyết định metadata tồn tại đến đâu

Meta-annotation Retention quy định thời gian lưu annotation. Java có ba chính sách chính:

| RetentionPolicy | Sau biên dịch | Reflection runtime | Trường hợp thường dùng |
|---|---|---|---|
| SOURCE | Không được lưu trong class file | Không đọc được | Kiểm tra hoặc xử lý trong source compilation |
| CLASS | Được lưu trong class file | Không đọc được qua reflection runtime thông thường | Bytecode tool hoặc công cụ phân tích class file |
| RUNTIME | Được lưu trong class file | Đọc được qua reflection | Framework hoặc ứng dụng cần metadata lúc chạy |

### 4.1. SOURCE

~~~java
@Retention(RetentionPolicy.SOURCE)
public @interface InternalCheck {
}
~~~

Annotation chỉ cần tồn tại trong source compilation. Sau khi biên dịch, annotation không được lưu trong class file.

Compiler hoặc annotation processor có thể đọc annotation trong quá trình biên dịch. Một công cụ chỉ mở class file sau đó sẽ không tìm thấy annotation này.

Các annotation như Override và SuppressWarnings là ví dụ về annotation có ý nghĩa ở giai đoạn source/compiler.

### 4.2. CLASS

~~~java
@Retention(RetentionPolicy.CLASS)
public @interface BytecodeMarker {
}
~~~

CLASS là retention mặc định nếu annotation không khai báo Retention rõ ràng.

Annotation được ghi vào class file nhưng không được cung cấp qua reflection runtime thông thường. Công cụ đọc bytecode hoặc class-file metadata vẫn có thể phân tích nó.

Chính sách này hữu ích khi metadata cần tồn tại trong artifact để công cụ build hoặc bytecode transformer xử lý, nhưng không cần ứng dụng truy cập qua reflection.

### 4.3. RUNTIME

~~~java
@Retention(RetentionPolicy.RUNTIME)
public @interface AuditedOperation {
}
~~~

Annotation được lưu trong class file và có thể được đọc bằng reflection khi chương trình chạy.

Framework có thể quét class, method hoặc field để tìm annotation, rồi đăng ký handler hoặc áp dụng chính sách.

RUNTIME làm metadata có sẵn cho ứng dụng, nhưng không tự động có nghĩa framework sẽ quét nó. Phải có code hoặc thư viện tiêu thụ annotation.

### 4.4. Chọn retention theo consumer

Hãy bắt đầu từ câu hỏi: thành phần nào cần đọc metadata và ở giai đoạn nào?

- Chỉ compiler hoặc processor cần đọc: SOURCE thường phù hợp.
- Công cụ đọc class file sau compile cần metadata nhưng runtime reflection không cần: cân nhắc CLASS.
- Ứng dụng hoặc framework cần reflection lúc khởi động/chạy: dùng RUNTIME.

Không nên mặc định dùng RUNTIME cho mọi annotation. Metadata không cần thiết có thể làm tăng dữ liệu class file và tạo thêm phụ thuộc vào reflection.

Ngược lại, nếu framework cần reflection mà annotation chỉ có SOURCE hoặc CLASS, annotation sẽ không có sẵn qua API reflection và việc tìm kiếm sẽ thất bại.

## 5. Lúc khởi động: framework và container đọc metadata

Một framework có thể dùng annotation để xây dựng cấu trúc ứng dụng trước khi xử lý request hoặc công việc chính.

Ví dụ:

- Tìm controller và route.
- Tìm component cần được quản lý.
- Xác định dependency injection.
- Đăng ký serializer và validator.
- Tạo mapping giữa entity và bảng dữ liệu.
- Đăng ký listener hoặc scheduled task.
- Xây dựng proxy hoặc interceptor.

Một framework có thể đọc annotation bằng reflection, đọc class file bằng thư viện bytecode, hoặc sử dụng registry đã được sinh từ lúc biên dịch.

### 5.1. Ví dụ đăng ký route lúc khởi động

Giả sử có annotation:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface GetRoute {
    String path();
}
~~~

Một controller:

~~~java
public class OrderController {
    @GetRoute(path = "/orders")
    public List<Order> listOrders() {
        return service.findAll();
    }
}
~~~

Framework có thể quét các method, tìm GetRoute và xây dựng bảng định tuyến:

~~~text
Scan controller classes
        |
        v
Find methods with GetRoute
        |
        v
Read path = "/orders"
        |
        v
Validate duplicate routes
        |
        v
Build route registry
        |
        v
Start HTTP server
~~~

Khi request đến, server tra bảng route đã xây dựng. Framework không nhất thiết phải quét lại toàn bộ classpath cho mỗi request.

### 5.2. Startup scanning và runtime invocation là hai việc khác nhau

Có thể phân biệt:

- **Startup scanning**: đọc annotation, kiểm tra cấu trúc và xây dựng metadata registry.
- **Runtime invocation**: dùng registry đó để gọi method, tạo object hoặc áp dụng interceptor khi có request.

Một annotation có thể được đọc một lần lúc khởi động nhưng ảnh hưởng tới rất nhiều lần xử lý sau đó.

Điều này giúp tránh nhầm lẫn giữa "annotation được đọc lúc startup" và "annotation chỉ có tác dụng lúc startup". Metadata được đọc một lần vẫn có thể định hình hành vi runtime.

### 5.3. Lỗi metadata nên được phát hiện sớm

Nếu hai method cùng đăng ký một route, framework nên báo lỗi khi khởi động thay vì đợi request đến mới phát hiện.

Các kiểm tra thường nên thực hiện khi xây dựng registry:

- Annotation có giá trị hợp lệ không?
- Có route trùng không?
- Method có chữ ký phù hợp không?
- Dependency cần thiết có tồn tại không?
- Có nhiều bean cùng thỏa một điều kiện không?
- Cấu hình annotation có mâu thuẫn không?

Fail fast giúp lỗi cấu trúc được phát hiện trước khi hệ thống nhận lưu lượng thật.

## 6. Trong lúc chạy: reflection đọc annotation

Reflection cho phép chương trình kiểm tra class, method, field, constructor và metadata tại runtime.

Ví dụ:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Feature {
    String value();
}
~~~

Gắn annotation:

~~~java
@Feature("order-export")
public class OrderExporter {
}
~~~

Đọc bằng reflection:

~~~java
Feature feature =
    OrderExporter.class.getAnnotation(Feature.class);

if (feature != null) {
    System.out.println(feature.value());
}
~~~

Nếu annotation không tồn tại hoặc không có retention RUNTIME, API reflection không trả về annotation như mong đợi.

### 6.1. Đọc annotation trên class

Một số API thường dùng:

~~~java
Class<?> type = OrderExporter.class;

Feature direct = type.getDeclaredAnnotation(Feature.class);
Feature visible = type.getAnnotation(Feature.class);
Feature[] all = type.getAnnotations();
~~~

Khác biệt đáng chú ý:

- getDeclaredAnnotation tìm annotation được khai báo trực tiếp trên phần tử.
- getAnnotation có thể xét annotation được kế thừa theo quy tắc @Inherited đối với class.
- getAnnotations trả về các annotation hiện diện theo quy tắc reflection của phần tử.

Cần chọn API theo ý nghĩa cần kiểm tra. Nếu muốn biết class hiện tại có trực tiếp khai báo annotation hay không, dùng API declared tương ứng.

### 6.2. Đọc annotation trên method

~~~java
Method method =
    OrderController.class.getDeclaredMethod("listOrders");

GetRoute route = method.getAnnotation(GetRoute.class);

if (route != null) {
    register(route.path(), method);
}
~~~

Việc đọc method annotation không giống đọc class annotation. Quy tắc @Inherited không làm annotation trên method tự động truyền từ method lớp cha sang method ghi đè.

Nếu framework cần tìm annotation trên method của lớp cha hoặc interface, nó phải tự định nghĩa quy tắc tìm kiếm và kiểm thử quy tắc đó.

### 6.3. Reflection có chi phí

Reflection có thể hữu ích nhưng không miễn phí:

- Quét classpath lớn làm tăng thời gian khởi động.
- Tạo metadata lặp lại có thể tốn CPU và bộ nhớ.
- Truy cập thành viên bị giới hạn có thể gặp vấn đề với module access.
- Reflection động làm phân tích tĩnh và tối ưu hóa khó hơn.
- Native image hoặc môi trường đóng gói ahead-of-time có thể cần cấu hình metadata reflection riêng.

Nếu metadata ít thay đổi, framework thường quét một lần rồi cache registry. Một số hệ thống dùng annotation processor để sinh registry lúc biên dịch, giảm công việc reflection lúc khởi động.

## 7. Target và các meta-annotation

Annotation có thể được mô tả bằng annotation khác. Những annotation dùng để mô tả annotation được gọi là meta-annotation.

### 7.1. Target giới hạn vị trí sử dụng

~~~java
@Target({
    ElementType.TYPE,
    ElementType.METHOD
})
public @interface Audited {
}
~~~

Target quy định annotation được phép gắn ở loại phần tử nào.

Một số ElementType phổ biến:

| ElementType | Vị trí |
|---|---|
| TYPE | Class, interface, enum, record, annotation interface |
| FIELD | Field, bao gồm enum constant |
| METHOD | Method |
| PARAMETER | Parameter của method hoặc constructor |
| CONSTRUCTOR | Constructor |
| LOCAL_VARIABLE | Biến cục bộ |
| ANNOTATION_TYPE | Khai báo annotation type |
| PACKAGE | Khai báo package |
| MODULE | Khai báo module |
| TYPE_USE | Vị trí sử dụng kiểu |
| TYPE_PARAMETER | Khai báo type parameter |
| RECORD_COMPONENT | Record component |

Target giúp compiler kiểm tra annotation được đặt đúng vị trí. Nó không kiểm tra toàn bộ ý nghĩa nghiệp vụ của annotation.

### 7.2. Type-use annotation

Một annotation có thể gắn vào vị trí sử dụng kiểu:

~~~java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
public @interface NonNull {
}

List<@NonNull String> names;
~~~

Type-use annotation có thể mô tả thuộc tính của kiểu ở một vị trí cụ thể, ví dụ nullability hoặc thông tin phục vụ static analysis.

Java compiler không tự biến một annotation NonNull tùy chỉnh thành cơ chế kiểm tra null. Cần static analyzer, annotation processor, IDE hoặc runtime consumer hiểu annotation đó.

### 7.3. Documented

Documented yêu cầu annotation xuất hiện trong tài liệu được tạo bởi Javadoc khi áp dụng phù hợp.

~~~java
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface PublicApi {
}
~~~

Meta-annotation này ảnh hưởng cách tài liệu thể hiện annotation, không tự thay đổi logic runtime.

### 7.4. Inherited

Inherited cho phép annotation trên class được kế thừa khi truy vấn annotation ở lớp con theo API reflection phù hợp.

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface RequiresAudit {
}
~~~

Nếu lớp cha được đánh dấu RequiresAudit, lớp con có thể nhìn thấy annotation đó qua getAnnotation theo quy tắc kế thừa.

Giới hạn quan trọng:

- @Inherited chỉ áp dụng cho annotation trên class.
- Nó không làm annotation trên method, field hoặc interface tự động kế thừa.
- Nó không sao chép annotation vào source của lớp con.
- API getDeclaredAnnotation chỉ tìm annotation được khai báo trực tiếp.

Không nên dùng Inherited nếu framework cần quy tắc kế thừa phức tạp giữa interface, method override hoặc hierarchy nhiều tầng. Khi đó nên xây dựng quy tắc tìm kiếm riêng.

### 7.5. Repeatable

Repeatable cho phép cùng một annotation xuất hiện nhiều lần trên một phần tử.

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
@Role("exporter")
public class ReportService {
}
~~~

Khi đọc, có thể dùng getAnnotationsByType để nhận các annotation lặp theo cách thống nhất:

~~~java
Role[] roles = ReportService.class.getAnnotationsByType(Role.class);
~~~

Annotation container phải được khai báo phù hợp với annotation lặp và cùng phạm vi vị trí/retention theo yêu cầu của Java.

## 8. Tự thiết kế annotation

Annotation type được khai báo bằng từ khóa @interface.

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Retry {
    int attempts() default 3;
    long delayMillis() default 100;
}
~~~

Sử dụng:

~~~java
@Retry(attempts = 5, delayMillis = 250)
public void callRemoteService() {
    // ...
}
~~~

Các phần tử annotation giống method không tham số và có kiểu trả về được giới hạn.

Những kiểu hợp lệ thường gồm:

- Kiểu nguyên thủy như int, long, boolean.
- String.
- Class hoặc kiểu Class với tham số phù hợp.
- Enum.
- Annotation type.
- Mảng của các kiểu hợp lệ kể trên.

Không thể dùng tùy ý object như List, Map hoặc một instance nghiệp vụ làm giá trị annotation.

### 8.1. Giá trị mặc định

Một phần tử có thể có default:

~~~java
public @interface CachePolicy {
    int ttlSeconds() default 60;
}
~~~

Khi sử dụng, người viết có thể bỏ qua phần tử có default:

~~~java
@CachePolicy
public String loadCatalog() {
    return "...";
}
~~~

Default là một phần của hợp đồng annotation. Thay đổi default có thể làm thay đổi ý nghĩa của mã nguồn cũ khi được biên dịch lại.

### 8.2. Annotation values phải là biểu thức hằng phù hợp

Giá trị annotation không phải nơi để gọi hàm hoặc đọc cấu hình runtime:

~~~java
// Không hợp lệ: annotation value không gọi hàm runtime
// @Retry(attempts = calculateAttempts())
~~~

Nếu giá trị cần phụ thuộc môi trường hoặc thay đổi khi chạy, hãy dùng cấu hình hoặc cơ chế runtime phù hợp. Annotation thích hợp cho metadata ổn định gắn với khai báo chương trình.

### 8.3. Đặt tên và thiết kế API annotation

Annotation nên thể hiện một khái niệm rõ ràng. Phần tử nên có tên theo ý nghĩa, default hợp lý và kiểu dữ liệu giới hạn.

Tránh annotation có quá nhiều cờ Boolean không liên quan:

~~~java
@Operation(
    enabled = true,
    async = false,
    secure = true,
    cache = true,
    audit = true
)
~~~

Một annotation quá tổng quát có thể trộn nhiều chính sách và làm khó hiểu thành phần tiêu thụ. Có thể tách thành nhiều annotation hoặc dùng một cấu hình có schema nếu dữ liệu lớn và có cấu trúc phức tạp.

## 9. Annotation được đọc không đồng nghĩa annotation được thực thi

Giả sử một class có:

~~~java
@Retry(attempts = 5)
public void callRemoteService() {
    // gọi dịch vụ bên ngoài
}
~~~

Annotation Retry không tự lặp method năm lần. Phải có một consumer:

- Annotation processor sinh wrapper khi biên dịch.
- Framework startup scan method và tạo proxy.
- Runtime interceptor đọc annotation trước khi gọi method.
- Một thư viện test đọc annotation để quyết định cách chạy test.

Nếu không có consumer, annotation chỉ là metadata được gắn vào chương trình.

Đây là ranh giới quan trọng khi đọc code framework: muốn hiểu annotation có tác dụng gì, cần tìm thành phần đọc nó và quy tắc consumer áp dụng.

### 9.1. Proxy hoặc interceptor

Một framework có thể tạo proxy bao quanh method:

~~~text
Caller
  |
  v
Proxy / interceptor
  |
  +--> Read Retry metadata
  |
  v
Invoke target method
  |
  +--> Retry on eligible failure
  |
  v
Return result
~~~

Hành vi retry là do interceptor thực hiện. Annotation chỉ cung cấp tham số như số lần thử hoặc thời gian chờ.

Cũng cần hiểu giới hạn của cơ chế proxy: một số framework chỉ áp dụng interceptor khi lời gọi đi qua proxy. Gọi method nội bộ từ cùng object có thể không đi qua proxy và do đó không áp dụng annotation theo cách mong đợi. Quy tắc cụ thể phụ thuộc framework.

## 10. Chọn compile-time processing hay runtime reflection?

Hai cách tiếp cận có ưu và nhược điểm khác nhau.

| Tiêu chí | Annotation processor | Runtime reflection |
|---|---|---|
| Thời điểm | Build/compile | Startup hoặc runtime |
| Phát hiện lỗi | Có thể fail build sớm | Có thể fail lúc khởi động hoặc khi gọi |
| Sinh mã | Có | Không phải mục đích chính |
| Khả năng dùng dữ liệu runtime | Hạn chế | Có thể kết hợp với state runtime |
| Chi phí lúc chạy | Có thể giảm nhờ mã sinh sẵn | Có chi phí đọc/quét nếu không cache |
| Phù hợp | Kiểm tra cấu trúc, sinh adapter, registry | Framework linh hoạt, metadata cần đọc lúc chạy |

Không có lựa chọn đúng cho mọi hệ thống.

Compile-time processing phù hợp khi metadata ổn định, cấu trúc có thể kiểm tra trước và muốn lỗi xuất hiện trong build.

Runtime reflection phù hợp khi ứng dụng cần linh hoạt, plugin có thể được nạp lúc chạy hoặc quyết định phụ thuộc vào thành phần được triển khai.

Một framework cũng có thể kết hợp hai cách: processor sinh metadata index, startup đọc index rồi xây dựng registry.

## 11. Đối tượng đọc annotation và thời điểm đọc

Cùng một annotation có thể được tiêu thụ bởi nhiều công cụ, nhưng mỗi consumer cần retention và quy tắc riêng.

| Consumer | Thời điểm | Cách đọc phổ biến | Retention cần xem xét |
|---|---|---|---|
| Java compiler | Biên dịch | Quy tắc ngôn ngữ và compiler | Theo annotation chuẩn hoặc compiler |
| Annotation processor | Biên dịch | Processing API / language model | Thường đọc annotation từ source round |
| Bytecode analyzer | Sau biên dịch hoặc build | Class-file parser | CLASS hoặc RUNTIME |
| Framework bootstrap | Khởi động | Reflection hoặc class-file scanner | RUNTIME nếu dùng reflection; scanner có thể đọc class-file metadata |
| Application code | Runtime | Reflection | RUNTIME |
| Javadoc | Tạo tài liệu | Doclet và metadata | @Documented điều khiển việc đưa vào tài liệu |

Bảng này là khái quát. Công cụ cụ thể có thể có cơ chế riêng và không nhất thiết dùng cùng API.

### 11.1. Một annotation có thể có nhiều consumer

Ví dụ annotation Route có thể được:

- Processor kiểm tra path trùng khi build.
- Framework startup scan để tạo route registry.
- Công cụ tài liệu tạo danh sách API.

Nếu cả processor và framework đều cần đọc metadata, retention và cách đóng gói phải đáp ứng cả hai. Một giải pháp khác là processor sinh registry để startup không cần quét lại toàn bộ classpath.

### 11.2. Đừng nhầm retention với thời điểm thực thi

RUNTIME không có nghĩa annotation chỉ được đọc khi request đang chạy. Framework có thể đọc nó lúc startup.

CLASS không có nghĩa annotation được xử lý trong lúc chạy ứng dụng. Nó chỉ có nghĩa metadata được lưu trong class file; một công cụ đọc bytecode có thể phân tích nó trước khi ứng dụng khởi động.

SOURCE không có nghĩa compiler không thấy annotation. Ngược lại, compiler và processor có thể đọc nó trước khi metadata bị loại khỏi class file.

## 12. Hiệu năng, khả năng đóng gói và môi trường triển khai

### 12.1. Chi phí classpath scanning

Quét hàng nghìn class để tìm annotation có thể làm startup chậm, đặc biệt khi framework quét nhiều package hoặc nhiều dependency.

Một số cách giảm chi phí:

- Giới hạn package cần quét.
- Cache kết quả metadata.
- Sinh index lúc biên dịch.
- Dùng explicit registration khi tập thành phần nhỏ.
- Tránh quét lặp lại ở mỗi request.

### 12.2. Reflection trong môi trường đóng gói ahead-of-time

Một số môi trường biên dịch hoặc đóng gói ahead-of-time cần biết trước những class, constructor hoặc method nào sẽ được truy cập qua reflection.

Nếu ứng dụng dựa vào runtime scanning nhưng quá trình đóng gói không giữ metadata hoặc không biết thành viên nào cần reflection, chức năng có thể thất bại trong artifact cuối.

Khi dùng native image hoặc môi trường tương tự, cần:

- Khai báo metadata reflection theo yêu cầu nền tảng.
- Kiểm tra annotation còn được lưu trong artifact.
- Xác minh class và member được truy cập có trong image.
- Chạy integration test trên artifact đã đóng gói, không chỉ trên JVM phát triển.

### 12.3. Module boundary và quyền truy cập

Reflection không tự vượt qua mọi giới hạn truy cập của Java module system. Truy cập thành viên private hoặc package không được mở có thể bị hạn chế.

Framework cần dùng API phù hợp, cấu hình module access đúng hoặc thay đổi thiết kế để tránh phụ thuộc vào truy cập nội bộ không ổn định.

## 13. Kiểm thử annotation ở đúng giai đoạn

Kiểm thử cần bám theo consumer. Một unit test reflection không thể chứng minh annotation processor đã chạy trong build; ngược lại, processor test không chứng minh runtime scanner tìm đúng method.

### 13.1. Kiểm thử compile-time

Với annotation processor:

- Build một source hợp lệ và xác nhận file được sinh.
- Build source vi phạm quy tắc và xác nhận diagnostic rõ ràng.
- Kiểm tra processor không sinh trùng file qua nhiều round.
- Kiểm tra source version và processor path.
- Chạy clean build để không dựa vào file sinh từ lần build trước.

### 13.2. Kiểm thử retention

Có thể kiểm tra class file hoặc reflection để xác nhận retention đúng:

- SOURCE: không có metadata annotation trong class file.
- CLASS: metadata có trong class file nhưng không có qua reflection runtime thông thường.
- RUNTIME: metadata có thể đọc bằng reflection.

Đừng chỉ kiểm tra source có annotation mà kết luận consumer sẽ nhìn thấy nó.

### 13.3. Kiểm thử startup scanning

Khởi động framework trong môi trường kiểm thử và xác minh:

- Component hoặc route được đăng ký.
- Metadata sai gây lỗi startup phù hợp.
- Duplicate mapping được phát hiện.
- Class không nằm trong phạm vi scan không bị đăng ký ngoài ý muốn.
- Registry được xây dựng một lần hoặc cache theo thiết kế.

### 13.4. Kiểm thử runtime reflection

Kiểm tra:

- Annotation có mặt trên class, method hoặc field cần đọc.
- getDeclaredAnnotation và getAnnotation cho kết quả đúng theo ý nghĩa.
- Inherited chỉ áp dụng trong phạm vi mong muốn.
- Repeatable annotation được đọc đầy đủ bằng API phù hợp.
- Annotation thiếu hoặc sai giá trị được xử lý an toàn.

### 13.5. Kiểm thử artifact đã đóng gói

Nếu framework dựa vào reflection hoặc classpath scanning, hãy chạy test trên JAR, container image hoặc native image cuối cùng. Một class có thể hoạt động trong IDE nhưng không được đóng gói hoặc metadata có thể bị loại ở bước tối ưu hóa.

## 14. Những hiểu lầm thường gặp

**“Annotation tự chạy logic.”** Không đúng. Annotation là metadata; compiler, processor, framework hoặc code runtime mới là consumer thực thi quy tắc.

**“Mọi annotation đều đọc được bằng reflection.”** Không đúng. Reflection runtime thông thường chỉ đọc annotation có retention RUNTIME.

**“CLASS nghĩa là compiler không thấy annotation.”** Không đúng. Compiler và processor có thể đọc annotation trong source; CLASS chỉ mô tả metadata được giữ trong class file.

**“RUNTIME nghĩa là framework phải đọc khi có request.”** Không đúng. Framework có thể scan một lần lúc startup rồi cache registry.

**“Không khai báo Retention thì mặc định là RUNTIME.”** Không đúng. Retention mặc định là CLASS.

**“@Inherited làm annotation trên method được kế thừa.”** Không đúng. Nó chỉ áp dụng cho annotation trên class theo quy tắc Java.

**“@Target kiểm tra logic annotation.”** Không đúng. Target giới hạn vị trí sử dụng; processor hoặc consumer mới kiểm tra ý nghĩa sâu hơn.

**“Có annotation processor trong dependency là nó chắc chắn chạy.”** Không đúng. Build phải cấu hình và kích hoạt processor phù hợp.

**“Annotation processor có thể sửa source file hiện tại.”** Không nên dựa vào điều đó. Processor thường sinh file mới và diagnostic thông qua API được cung cấp.

**“Quét annotation lúc startup không có chi phí.”** Không đúng. Quét classpath, tạo proxy và xây registry có thể ảnh hưởng thời gian khởi động và bộ nhớ.

**“Unit test reflection đủ chứng minh annotation hoạt động.”** Không đủ. Cần kiểm thử đúng consumer ở compile, startup hoặc runtime.

## 15. Quy trình thiết kế annotation và consumer

Khi tạo annotation mới, hãy làm theo trình tự:

1. **Xác định ý nghĩa metadata**: annotation mô tả ý định hoặc hợp đồng nào?
2. **Xác định consumer**: compiler, processor, bytecode tool, framework startup hay runtime code?
3. **Chọn retention**: SOURCE, CLASS hoặc RUNTIME theo thời điểm và cách đọc.
4. **Chọn target**: class, method, field, parameter, type-use hoặc vị trí phù hợp.
5. **Thiết kế phần tử**: kiểu dữ liệu hợp lệ, tên rõ và default có chủ đích.
6. **Xác định quy tắc hợp lệ**: giá trị nào bị cấm, annotation nào xung đột hoặc cần đi cùng nhau?
7. **Viết consumer**: processor, scanner hoặc reflection code chịu trách nhiệm diễn giải metadata.
8. **Xác định lỗi và diagnostic**: phát hiện sai ở build, startup hay runtime?
9. **Đánh giá hiệu năng**: scan một lần, cache hay sinh index?
10. **Kiểm thử đúng giai đoạn**: compile test, class-file test, startup test và runtime test theo consumer.
11. **Kiểm tra artifact triển khai**: bảo đảm metadata và class cần thiết còn tồn tại.
12. **Tài liệu hóa hợp đồng**: người dùng annotation cần biết phạm vi, retention và tác dụng thực tế.

## Kết luận

Annotation là metadata khai báo gắn với chương trình Java. Ý nghĩa của nó được quyết định bởi consumer: compiler có thể kiểm tra hợp đồng, annotation processor có thể phân tích và sinh mã lúc biên dịch, framework có thể quét metadata lúc khởi động, còn ứng dụng có thể đọc annotation bằng reflection khi chạy.

RetentionPolicy quyết định metadata tồn tại đến đâu: SOURCE cho xử lý source, CLASS giữ metadata trong class file nhưng không cung cấp qua reflection runtime thông thường, còn RUNTIME cho phép đọc bằng reflection. Target và các meta-annotation khác xác định vị trí, tài liệu hóa, kế thừa hoặc khả năng lặp.

Muốn annotation tạo ra hành vi có thể dự đoán, hãy xác định rõ ai đọc nó, đọc ở giai đoạn nào và áp dụng quy tắc gì. Kiểm thử đúng giai đoạn, quản lý processor và classpath, giới hạn chi phí scanning, đồng thời kiểm tra artifact cuối sẽ giúp metadata khai báo trở thành một phần đáng tin cậy của quá trình biên dịch và vận hành.
