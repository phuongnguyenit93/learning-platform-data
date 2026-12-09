# Phụ thuộc ẩn khi hành vi thực tế do framework cung cấp

Trong Java, một annotation có thể làm cho một lớp được đăng ký thành bean, một phương thức chạy trong transaction, một lời gọi được thực thi bất đồng bộ hoặc một trường được ánh xạ thành cột cơ sở dữ liệu. Nhìn vào mã nguồn, ta chỉ thấy một dấu `@...`; hành vi thực tế còn phụ thuộc vào framework, cấu hình, classpath, vòng đời container và cách framework diễn giải metadata đó.

Đây là một dạng **phụ thuộc ẩn** (*hidden dependency*): mã nguồn không thể hiện đầy đủ mọi thành phần và điều kiện cần có để hành vi hoạt động. Ví dụ, phương thức có `@Transactional` chỉ có transaction khi được gọi qua cơ chế mà framework đã cấu hình; một trường `@Autowired` chỉ được gán khi đối tượng được tạo và quản lý bởi container tương ứng; `@Cacheable` chỉ có tác dụng khi cache infrastructure được bật và lời gọi đi qua interceptor phù hợp.

Annotation là metadata. Framework hoặc thư viện đọc metadata đó rồi cung cấp hành vi theo hợp đồng của mình. Vì vậy, hiểu annotation đòi hỏi hiểu cả phần khai báo lẫn cơ chế thực thi: ai đọc annotation, đọc ở thời điểm nào, tạo đối tượng gì, gọi qua proxy hay không, cấu hình nào cần có và điều kiện nào làm hành vi bị bỏ qua.

## 1. Từ annotation đến hành vi được framework cung cấp

Xét một service trong ứng dụng Spring:

```java
@Service
public class OrderService {
    @Transactional
    public void placeOrder(CreateOrderCommand command) {
        // kiểm tra đơn hàng và ghi dữ liệu
    }
}
```

Trong thân phương thức không có lệnh rõ ràng như `beginTransaction()`, `commit()` hoặc `rollback()`. Tuy nhiên, khi được gọi qua Spring proxy với transaction management đã cấu hình, framework có thể mở transaction trước khi gọi phương thức, commit nếu thành công và rollback theo quy tắc đã định nghĩa nếu có exception phù hợp.

Ta có thể mô hình hóa đường đi như sau:

```mermaid
flowchart TD
    A[Ứng dụng gọi OrderService] --> B[Spring proxy/interceptor]
    B --> C[Đọc metadata @Transactional]
    C --> D[Transaction manager bắt đầu transaction]
    D --> E[Chạy phương thức mục tiêu]
    E --> F{Kết quả}
    F -->|Thành công| G[Commit]
    F -->|Lỗi cần rollback| H[Rollback]
    G --> I[Trả kết quả cho caller]
    H --> I
```

Sơ đồ là mô hình khái quát của transaction management dựa trên proxy. Các chi tiết có thể khác nếu dùng AspectJ weaving, reactive transaction hoặc cơ chế khác.

Annotation không tự mở transaction. Nó mô tả metadata để framework xử lý. Nếu lớp không được container quản lý, proxy không được áp dụng, transaction infrastructure chưa bật hoặc lời gọi đi theo đường không được intercept, hành vi có thể khác điều người viết mong đợi.

## 2. Phụ thuộc tường minh và phụ thuộc ẩn

Một phụ thuộc tường minh xuất hiện trong chữ ký constructor hoặc tham số phương thức:

```java
public final class OrderService {
    private final OrderRepository repository;
    private final PaymentGateway paymentGateway;

    public OrderService(
            OrderRepository repository,
            PaymentGateway paymentGateway) {
        this.repository = repository;
        this.paymentGateway = paymentGateway;
    }
}
```

Người đọc thấy ngay `OrderService` cần repository và payment gateway. Dependency injection container có thể cung cấp hai đối tượng này, nhưng hợp đồng phụ thuộc vẫn được thể hiện ở constructor.

Ngược lại, field injection:

```java
@Service
public class OrderService {
    @Autowired
    private OrderRepository repository;
}
```

cho thấy annotation nhưng không thể hiện đầy đủ dependency trong chữ ký khởi tạo. Đối tượng có thể được tạo ra ở trạng thái chưa được inject; nếu được khởi tạo bằng `new OrderService()` bên ngoài container, trường có thể vẫn null.

Một số phụ thuộc ẩn khác không phải object reference:

- **Hạ tầng runtime:** transaction manager, cache provider, executor, message broker hoặc servlet container.
- **Quy trình khởi tạo:** component scanning, configuration class, auto-configuration và lifecycle callback.
- **Cơ chế gọi:** proxy, interceptor, aspect hoặc bytecode weaving.
- **Ngữ cảnh thực thi:** security context, request context, locale, tenant hoặc thread-local state.
- **Metadata và classpath:** annotation processor, reflection, module access và thư viện tương thích.
- **Cấu hình ngoài mã nguồn:** property, profile, environment variable hoặc bean condition.

Phụ thuộc ẩn không nhất thiết là thiết kế sai. Framework giúp giảm mã lặp và cho phép mô tả chính sách ở mức cao. Rủi ro xuất hiện khi các điều kiện thực thi không được hiểu, kiểm tra hoặc tài liệu hóa.

## 3. Container và vòng đời đối tượng

Trong framework có dependency injection, container thường chịu trách nhiệm tạo, cấu hình, kết nối và quản lý vòng đời các đối tượng được đăng ký. Trong Spring, những đối tượng đó thường được gọi là bean.

Một quy trình khái quát có thể gồm:

1. Phát hiện cấu hình và component được khai báo.
2. Đọc metadata annotation hoặc cấu hình Java/XML.
3. Tạo bean definition và xác định các dependency.
4. Khởi tạo instance.
5. Inject dependency và áp dụng các bước hậu xử lý.
6. Tạo proxy nếu cần cho AOP hoặc các tính năng cross-cutting.
7. Gọi lifecycle callback sau khi khởi tạo.
8. Quản lý bean trong thời gian ứng dụng chạy và gọi callback khi đóng context.

Đây là mô hình khái quát; thứ tự cụ thể và extension point phụ thuộc framework, phiên bản và loại bean.

### 3.1. Vì sao tự tạo đối tượng có thể bỏ qua framework?

```java
OrderService service = new OrderService(repository, paymentGateway);
service.placeOrder(command);
```

Nếu `OrderService` được tạo trực tiếp bằng `new`, nó không tự động trở thành bean của Spring. Các cơ chế dựa vào container như field injection, lifecycle callback, proxy transaction hoặc method validation có thể không được áp dụng.

Một đối tượng thuần Java vẫn có thể hoạt động bình thường nếu mọi dependency được truyền tường minh và không cần tính năng container. Nhưng nếu thiết kế kỳ vọng framework cung cấp hành vi, đối tượng phải đi qua đúng quy trình quản lý của framework.

### 3.2. Component scanning và điều kiện đăng ký

Các annotation như `@Component`, `@Service`, `@Repository` hoặc `@Controller` có thể đánh dấu lớp để component scanning phát hiện. Nhưng việc phát hiện còn phụ thuộc package được scan, filter, profile, condition và cấu hình ứng dụng.

Một lớp có `@Service` nằm ngoài phạm vi scan có thể không được đăng ký. Một bean có thể bị loại vì điều kiện cấu hình không thỏa. Vì vậy, không nên suy luận rằng “có annotation” đồng nghĩa “chắc chắn có bean trong context”.

## 4. Dependency injection: annotation không thay thế hợp đồng phụ thuộc

Dependency injection (DI) chuyển trách nhiệm tạo và cung cấp dependency từ lớp sử dụng sang một container hoặc composition root.

### 4.1. Constructor injection

```java
@Service
public class InvoiceService {
    private final InvoiceRepository repository;
    private final TaxCalculator taxCalculator;

    public InvoiceService(
            InvoiceRepository repository,
            TaxCalculator taxCalculator) {
        this.repository = repository;
        this.taxCalculator = taxCalculator;
    }
}
```

Constructor injection làm dependency hiện rõ, cho phép dùng `final`, giúp đối tượng không tồn tại hợp lệ nếu thiếu dependency bắt buộc và dễ tạo trong unit test.

Trong Spring, nếu bean chỉ có một constructor, nhiều phiên bản hiện đại có thể dùng constructor đó mà không cần `@Autowired`; quy tắc chính xác nên đối chiếu phiên bản framework đang dùng.

### 4.2. Field injection

```java
@Autowired
private InvoiceRepository repository;
```

Field injection ngắn gọn nhưng làm dependency ẩn khỏi constructor, khó tạo đối tượng hoàn chỉnh trong unit test và cho phép instance tồn tại trước khi trường được inject. Nó cũng không thuận tiện cho đối tượng bất biến.

### 4.3. Setter injection

```java
@Autowired
public void setClock(Clock clock) {
    this.clock = clock;
}
```

Setter injection có thể phù hợp với dependency tùy chọn hoặc có thể thay đổi theo lifecycle, nhưng cần quy định trạng thái hợp lệ trước và sau khi setter được gọi. Với dependency bắt buộc, constructor thường thể hiện hợp đồng rõ hơn.

### 4.4. Optional dependency

Nếu một thành phần thực sự có thể hoạt động mà không cần một dependency, hãy mô hình hóa điều đó rõ ràng bằng `Optional<T>`, cấu hình có điều kiện hoặc một implementation mặc định. Đừng để trường bị null rồi để mọi phương thức tự đoán dependency có tồn tại hay không.

## 5. Proxy và interceptor: hành vi nằm trên đường gọi

Nhiều annotation framework được thực thi thông qua proxy hoặc interceptor. Proxy đứng giữa caller và đối tượng mục tiêu, quan sát lời gọi, áp dụng chính sách rồi chuyển tiếp.

Các hành vi có thể được áp dụng theo cách này:

- Transaction management.
- Method security.
- Caching.
- Async execution.
- Retry và circuit breaker.
- Method validation.
- Logging hoặc metrics theo phương thức.

Điều này tạo một điểm quan trọng: hành vi phụ thuộc **đường đi của lời gọi**, không chỉ phụ thuộc annotation trên phương thức.

### 5.1. Self-invocation có thể bỏ qua proxy

```java
@Service
public class ReportService {
    public void generateAll() {
        generateOne();
    }

    @Transactional
    public void generateOne() {
        // ghi dữ liệu báo cáo
    }
}
```

Trong mô hình proxy-based AOP mặc định của Spring, lời gọi `this.generateOne()` từ bên trong cùng đối tượng không đi qua proxy bên ngoài. Vì vậy, `@Transactional` trên `generateOne()` có thể không được áp dụng khi được gọi theo đường self-invocation này.

Một cách thiết kế thường rõ hơn là chuyển phần cần transaction sang một bean khác và gọi qua dependency:

```java
@Service
public class ReportWriter {
    @Transactional
    public void generateOne() {
        // ghi dữ liệu báo cáo
    }
}

@Service
public class ReportService {
    private final ReportWriter writer;

    public ReportService(ReportWriter writer) {
        this.writer = writer;
    }

    public void generateAll() {
        writer.generateOne();
    }
}
```

Lời gọi từ bean này sang bean khác có thể đi qua proxy do container cung cấp. Các giải pháp khác như AspectJ weaving có ngữ nghĩa áp dụng khác; không nên áp dụng quy tắc self-invocation của proxy cho mọi cơ chế AOP.

### 5.2. Phương thức final, private và giới hạn proxy

Khả năng intercept phụ thuộc loại proxy và cơ chế weaving. Proxy dựa trên interface, subclass proxy và AspectJ có giới hạn khác nhau. Ví dụ, subclass proxy không thể override phương thức `final`; một số cơ chế proxy không intercept được private method như kỳ vọng.

Khi annotation không có tác dụng, hãy kiểm tra loại proxy, visibility của phương thức, class final, cấu hình proxy và đường gọi thực tế thay vì chỉ nhìn vị trí annotation.

## 6. Transaction annotation: chính sách khai báo và các giới hạn

`@Transactional` mô tả thuộc tính transaction cho phương thức hoặc lớp theo quy tắc của framework.

```java
@Transactional(
    readOnly = true,
    timeout = 5,
    rollbackFor = IOException.class
)
public Invoice findInvoice(long id) throws IOException {
    return repository.findById(id).orElseThrow();
}
```

Các thuộc tính thường gặp có thể bao gồm propagation, isolation, timeout, read-only và rollback rules. Ý nghĩa cụ thể phụ thuộc transaction manager và framework.

### 6.1. Rollback rules

Trong Spring mặc định, transaction thường rollback với `RuntimeException` và `Error`, còn checked exception không tự động gây rollback trừ khi được cấu hình. Vì vậy, một phương thức khai báo `throws IOException` không đồng nghĩa transaction luôn rollback khi exception đó xảy ra.

Nếu nghiệp vụ yêu cầu rollback với checked exception, hãy khai báo rollback rule phù hợp và kiểm thử. Cũng cần hiểu exception bị bắt và không ném ra khỏi phương thức có thể khiến interceptor không nhận biết rằng thao tác cần rollback, trừ khi transaction được đánh dấu rollback-only bằng cơ chế phù hợp.

### 6.2. Propagation và transaction hiện có

Propagation như `REQUIRED`, `REQUIRES_NEW` hoặc `MANDATORY` quyết định phương thức tham gia transaction hiện có hay yêu cầu một transaction khác. Không nên chọn propagation theo thói quen; cần mô tả ranh giới nghiệp vụ, cách xử lý lỗi và tác dụng phụ khi transaction bên trong thất bại.

### 6.3. Read-only không nhất thiết là hàng rào chỉ đọc tuyệt đối

`readOnly = true` có thể là gợi ý cho transaction manager hoặc persistence provider để tối ưu. Không nên mặc định rằng nó luôn chặn mọi thao tác ghi ở cấp database. Nếu cần bảo vệ dữ liệu, dùng quyền database, transaction policy và constraint phù hợp.

## 7. Các annotation khác cũng có phụ thuộc hạ tầng

Annotation thường là bề mặt khai báo của một cơ chế lớn hơn. Một số ví dụ:

| Annotation/nhóm | Hành vi được mong đợi | Phụ thuộc cần kiểm tra |
|---|---|---|
| `@Cacheable` | Lấy hoặc lưu kết quả trong cache | Cache abstraction, cache manager, key strategy, cache provider |
| `@Async` | Chạy công việc trên executor khác | Async infrastructure, executor, proxy và kiểu trả về |
| `@Scheduled` | Chạy phương thức theo lịch | Scheduling infrastructure, scheduler, múi giờ và lifecycle |
| `@PreAuthorize` | Kiểm tra quyền trước khi gọi phương thức | Method security, authentication context, expression handler |
| `@Valid` | Kích hoạt validation object | Validation provider, cascade rules và điểm gọi validation |
| `@Entity` | Ánh xạ lớp thành entity ORM | Persistence unit, entity scanning, provider và schema mapping |
| `@PostConstruct` | Gọi callback sau khởi tạo | Container hỗ trợ lifecycle và thứ tự khởi tạo |

Không nên suy luận rằng các annotation này tự hoạt động chỉ vì import được lớp annotation. Hành vi còn cần module, starter, provider hoặc cấu hình tương ứng.

## 8. Async và Scheduled: ngữ cảnh thực thi thay đổi

`@Async` có thể làm phương thức được thực thi trên executor khác. Điều này thay đổi thread, thứ tự hoàn thành và cách truyền context.

```java
@Service
public class NotificationService {
    @Async
    public CompletableFuture<Void> sendAsync(Notification notification) {
        gateway.send(notification);
        return CompletableFuture.completedFuture(null);
    }
}
```

Để hành vi hoạt động, ứng dụng cần bật async processing và có executor phù hợp. Cần kiểm tra:

- Phương thức được gọi qua proxy hay self-invocation?
- Executor nào được sử dụng và giới hạn queue ra sao?
- Exception được chuyển đến caller hay handler nào?
- Security context, tracing context hoặc MDC có được truyền sang thread mới không?
- Transaction của thread gọi có được truyền sang thread async không? Thông thường không nên giả định điều đó.

`@Scheduled` cũng phụ thuộc scheduler và cấu hình thời gian. Cần xác định múi giờ, hành vi khi một lần chạy lâu hơn chu kỳ, xử lý lỗi và khả năng nhiều instance cùng chạy một lịch. Annotation lịch không tự tạo distributed lock giữa nhiều replica.

## 9. Validation và method security dựa trên annotation

Annotation validation có thể mô tả điều kiện trên trường hoặc tham số:

```java
public record CreateUserRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @NotNull
    @Email
    String email
) {}
```

Những annotation này là metadata cho Bean Validation provider. Chúng chỉ được kiểm tra khi có điểm gọi validator hoặc tích hợp framework kích hoạt validation, chẳng hạn `@Valid` ở ranh giới request hoặc method validation đã được bật.

Tương tự, annotation bảo mật phương thức:

```java
@PreAuthorize("hasAuthority('ORDER_WRITE')")
public void cancelOrder(long orderId) {
    // hủy đơn hàng
}
```

cần method security infrastructure và security context hợp lệ. Nếu gọi method theo đường không được intercept, hoặc thực thi trong ngữ cảnh không có authentication như dự kiến, kết quả có thể khác. Annotation cũng không thay thế việc kiểm tra quyền sở hữu tài nguyên hoặc tenant nếu biểu thức chưa mô tả các điều kiện đó.

## 10. ORM annotation và phụ thuộc vào persistence context

Các annotation như `@Entity`, `@Id`, `@Column`, `@OneToMany` mô tả cách ORM ánh xạ object sang dữ liệu quan hệ.

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(nullable = false)
    private String orderNumber;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
    private List<OrderLine> lines = new ArrayList<>();
}
```

Annotation chỉ có ý nghĩa trong persistence provider và persistence unit được cấu hình. Hành vi còn phụ thuộc fetch strategy, cascade, owning side, dirty checking, transaction boundary và trạng thái entity.

### 10.1. Lazy loading phụ thuộc persistence context

Một quan hệ `LAZY` có thể chỉ được tải khi truy cập. Nếu persistence context đã đóng trước lúc truy cập, ứng dụng có thể gặp lỗi lazy initialization. Vì vậy, một getter tưởng như chỉ đọc field có thể phát sinh truy vấn và phụ thuộc vào session/context đang mở.

### 10.2. Cascade là tác dụng phụ theo quan hệ

`CascadeType.REMOVE` hoặc `CascadeType.ALL` có thể khiến thao tác trên entity cha lan sang entity con. Nếu không hiểu mapping, một lệnh xóa có thể tác động đến nhiều bản ghi hơn dự kiến.

### 10.3. Annotation mapping không tự bảo đảm schema production

`@Column(nullable = false)` mô tả mapping và có thể tham gia sinh schema, nhưng không đảm bảo schema production đã có constraint tương ứng nếu ứng dụng không tự quản lý DDL. Cần quản lý schema bằng migration và kiểm tra constraint thực tế trong database.

## 11. Annotation processing: compile-time và runtime không giống nhau

Annotation có thể được xử lý ở nhiều giai đoạn:

- **Compile-time:** annotation processor đọc metadata trong quá trình biên dịch và tạo mã hoặc kiểm tra lỗi.
- **Build-time:** plugin hoặc compiler extension phân tích class và tạo artifact.
- **Runtime:** framework dùng reflection hoặc metadata đã được chuẩn bị để tạo bean, proxy, mapping hoặc callback.

Retention policy xác định annotation có còn hiện diện trong class file hoặc runtime hay không:

| Retention | Thời điểm tồn tại | Ví dụ mục đích |
|---|---|---|
| `SOURCE` | Chỉ trong mã nguồn, bị loại khi compile | Annotation phục vụ compile-time tooling |
| `CLASS` | Lưu trong class file, không bắt buộc runtime reflection truy cập được | Metadata cho công cụ bytecode/build |
| `RUNTIME` | Có thể đọc bằng reflection lúc chạy | Framework runtime cần inspect annotation |

Ví dụ annotation tự định nghĩa:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Audited {
    String action();
}
```

Nếu framework cần đọc `@Audited` bằng reflection, `RUNTIME` là retention phù hợp. Nếu annotation chỉ phục vụ processor tạo mã lúc compile, `SOURCE` có thể đủ.

### 11.1. Annotation processor không đồng nghĩa runtime framework

Một annotation processor có thể tạo implementation hoặc kiểm tra kiểu trong quá trình biên dịch. Khi chương trình chạy, hành vi có thể đến từ mã đã sinh chứ không phải reflection đọc annotation. Ngược lại, annotation runtime có thể không tạo ra bất kỳ mã nào khi compile mà chỉ được framework đọc lúc khởi động.

Khi debug, cần xác định annotation thuộc cơ chế compile-time hay runtime trước khi tìm lỗi ở container hoặc classpath.

## 12. Auto-configuration và điều kiện theo môi trường

Trong các framework như Spring Boot, auto-configuration có thể đăng ký bean dựa trên classpath, property, bean đã tồn tại hoặc điều kiện môi trường.

Ví dụ khái quát:

```java
@Configuration
@ConditionalOnClass(DataSource.class)
@ConditionalOnProperty(
    name = "app.reporting.enabled",
    havingValue = "true"
)
class ReportingConfiguration {
    @Bean
    ReportService reportService(DataSource dataSource) {
        return new ReportService(dataSource);
    }
}
```

Bean chỉ được đăng ký nếu các điều kiện tương ứng thỏa. Do đó, sự hiện diện của một lớp hoặc annotation trong source không đủ để khẳng định bean tồn tại ở runtime.

Khi ứng dụng chạy khác giữa local, test và production, cần kiểm tra profile, property, dependency version, classpath và condition evaluation. Công cụ báo cáo auto-configuration hoặc danh sách bean trong context có thể giúp xác định lý do bean được tạo hoặc bị loại.

## 13. Cấu hình và thứ tự ưu tiên ảnh hưởng hành vi annotation

Một annotation có thể cung cấp mặc định nhưng framework còn đọc cấu hình bên ngoài. Ví dụ `@Scheduled` có thể dùng cron expression lấy từ property; `@Cacheable` có thể dùng cache name và key strategy được cấu hình; `@Transactional` phụ thuộc transaction manager được chọn.

Các câu hỏi cần trả lời:

- Có nhiều bean cùng implement một interface thì bean nào được inject?
- Có nhiều transaction manager thì annotation chọn manager nào?
- Profile nào đang hoạt động?
- Property nào ghi đè giá trị mặc định?
- Có nhiều advisor/interceptor cùng áp dụng thì thứ tự chạy ra sao?
- Một bean có bị condition loại khỏi context không?

Các annotation như `@Primary`, `@Qualifier`, `@Order` hoặc cấu hình bean có thể giải quyết một phần lựa chọn, nhưng semantics cụ thể phụ thuộc framework và loại extension point. Không nên dựa vào thứ tự scan classpath hoặc tên bean ngầm nếu hệ thống cần hành vi ổn định.

## 14. Cách làm phụ thuộc ẩn trở nên dễ thấy

Không cần loại bỏ annotation để làm hệ thống dễ hiểu. Có thể làm rõ phụ thuộc bằng một số thực hành:

### 14.1. Giữ dependency nghiệp vụ trong constructor

Khai báo repository, gateway, clock, executor hoặc policy cần thiết trong constructor. Điều này cho biết component cần gì để hoạt động, ngay cả khi framework cung cấp instance.

### 14.2. Tách cấu hình framework khỏi logic nghiệp vụ

Đặt `@Configuration`, bean factory và wiring ở composition layer. Lớp nghiệp vụ có thể là Java object thuần, nhận dependency qua constructor và không cần biết cách container tạo chúng.

### 14.3. Đặt ranh giới rõ cho cross-cutting behavior

Nếu transaction, retry, cache hoặc security là yêu cầu quan trọng, hãy ghi rõ ở API/service boundary và kiểm thử đường gọi thực tế. Tránh đặt nhiều annotation có tác động chồng lấn trên một phương thức mà không có tài liệu về thứ tự và semantics.

### 14.4. Tạo cấu hình tường minh cho hành vi quan trọng

Với executor, cache manager, transaction manager hoặc scheduler, cân nhắc khai báo bean có tên và cấu hình rõ thay vì phụ thuộc hoàn toàn vào auto-configuration nếu ứng dụng có yêu cầu đặc thù.

### 14.5. Ghi nhận nguồn gốc hành vi

Tài liệu vận hành nên chỉ ra annotation nào kích hoạt hành vi, module nào cung cấp infrastructure, điều kiện cấu hình nào bật nó và cách quan sát khi nó không hoạt động.

## 15. Kiểm thử annotation-driven behavior

Một unit test gọi trực tiếp phương thức không nhất thiết kiểm tra được proxy, transaction hoặc lifecycle. Cần chọn loại test phù hợp với cơ chế cần xác minh.

| Loại kiểm thử | Phù hợp để kiểm tra | Ví dụ |
|---|---|---|
| Unit test thuần | Logic nghiệp vụ và constructor dependencies | Tạo service bằng `new` với fake repository |
| Container test | Bean discovery, injection, qualifier và condition | Khởi động application context nhỏ |
| Proxy integration test | Transaction, cache, async, security interceptor | Gọi bean lấy từ context, không tự tạo instance |
| Database integration test | Mapping, lazy loading, constraint và transaction thật | Dùng DB tương thích môi trường triển khai |
| Lifecycle test | Init/destroy callback và resource cleanup | Khởi động rồi đóng context |
| Build-time test | Annotation processor và mã sinh | Compile fixture và kiểm tra generated source |

### 15.1. Kiểm thử transaction thực sự

Để xác minh `@Transactional`, không chỉ kiểm tra annotation tồn tại. Có thể:

1. Lấy bean từ application context.
2. Gọi phương thức qua bean/proxy.
3. Gây ra exception theo trường hợp cần rollback.
4. Đọc lại dữ liệu từ transaction hoặc connection độc lập.
5. Xác minh commit/rollback theo hợp đồng.

Test cũng nên bao gồm self-invocation, propagation và checked exception nếu chúng ảnh hưởng nghiệp vụ.

### 15.2. Kiểm thử annotation bị bỏ qua

Các tình huống nên thử:

- Tạo đối tượng trực tiếp bằng `new` thay vì container.
- Gọi phương thức từ bên trong cùng bean.
- Tắt feature property hoặc đổi profile.
- Thiếu provider hoặc starter cần thiết.
- Dùng phương thức `final` hoặc visibility không phù hợp với proxy strategy.
- Chạy async và kiểm tra exception/context propagation.
- Đóng persistence context rồi truy cập quan hệ lazy.

Những test này giúp phát hiện sự phụ thuộc vào đường gọi và môi trường, thay vì chỉ chứng minh trường hợp thuận lợi.

## 16. Chẩn đoán khi annotation không tạo ra hành vi mong đợi

Khi một annotation dường như bị bỏ qua, kiểm tra theo thứ tự:

1. Annotation thuộc đúng thư viện và phiên bản không?
2. Module hoặc starter cung cấp tính năng đã có trong runtime classpath chưa?
3. Annotation có retention phù hợp với cơ chế đọc không?
4. Class có được component scan hoặc đăng ký trong context không?
5. Bean có thực sự được tạo bởi container không?
6. Infrastructure tương ứng đã bật chưa, ví dụ transaction, cache, async hoặc method security?
7. Property, profile và condition có cho phép bean/tính năng hoạt động không?
8. Lời gọi có đi qua proxy/interceptor không?
9. Method/class có visibility hoặc modifier tương thích proxy strategy không?
10. Có self-invocation hoặc gọi trực tiếp bằng `new` không?
11. Có nhiều bean hoặc advisor khiến framework chọn thành phần khác không?
12. Test có đang xác minh hành vi thực tế hay chỉ kiểm tra annotation bằng reflection?

Trong Spring, có thể dùng context diagnostics, condition evaluation report, bean listing, transaction logs hoặc proxy inspection để tìm nguyên nhân. Tránh bật log chứa dữ liệu nhạy cảm ở production chỉ để chẩn đoán.

## 17. Khi nào annotation làm thiết kế khó hiểu?

Annotation có thể giảm boilerplate, nhưng lạm dụng có thể làm hành vi phân tán và khó truy vết:

- Một phương thức có nhiều annotation cùng tạo transaction, retry, cache và async nhưng không có tài liệu về thứ tự interceptor.
- Lớp nghiệp vụ phụ thuộc vào request context hoặc static holder mà không thể hiện trong constructor.
- Component scanning quá rộng khiến bean được đăng ký ngoài ý muốn.
- Auto-configuration thay đổi hành vi theo classpath mà không có test cho từng profile.
- Annotation tùy biến có meta-annotation lồng sâu, khiến người đọc không nhận ra hành vi được kích hoạt.
- ORM mapping chứa cascade/fetch behavior có tác động lớn nhưng chỉ được phát hiện khi truy vấn hoặc xóa dữ liệu.

Khi đó, nên cân nhắc tách lớp cấu hình, dùng adapter hoặc service tường minh, giảm số cross-cutting concern trên một method và ghi rõ điều kiện kích hoạt. Mục tiêu là giữ lợi ích khai báo mà không che khuất hợp đồng runtime.

## 18. Checklist review phụ thuộc ẩn do framework cung cấp

1. Annotation này chỉ là metadata hay có code sinh/processor liên quan?
2. Thành phần nào đọc annotation và đọc ở compile-time, startup hay runtime?
3. Annotation có retention và target phù hợp không?
4. Class/bean có được framework phát hiện và quản lý không?
5. Dependency nghiệp vụ có thể nhìn thấy qua constructor không?
6. Hành vi được áp dụng bằng proxy, interceptor, weaving hay callback nào?
7. Lời gọi thực tế có đi qua cơ chế đó không?
8. Có self-invocation, `new`, private/final method hoặc class modifier làm bỏ qua proxy không?
9. Infrastructure, provider, classpath và cấu hình nào bắt buộc phải có?
10. Hành vi thay đổi thế nào theo profile, tenant, thread hoặc request context?
11. Có side effect, transaction boundary hoặc resource lifecycle nào cần nêu rõ không?
12. Test có kiểm tra hành vi qua container/proxy thật và các trường hợp bị bỏ qua không?
13. Khi annotation không hoạt động, có đủ log và diagnostic để tìm nguyên nhân không?
14. Có thể làm phụ thuộc tường minh hơn bằng constructor, configuration class hoặc adapter không?

Annotation giúp mô tả chính sách và hành vi ở mức cao, nhưng hành vi thực tế do framework cung cấp luôn có điều kiện: container phải nhận diện đối tượng, infrastructure phải được cấu hình, metadata phải được đọc đúng thời điểm và lời gọi phải đi qua cơ chế thực thi tương ứng. Khi làm rõ các điều kiện này, giữ dependency nghiệp vụ tường minh và kiểm thử qua đúng runtime path, ta có thể tận dụng tính khai báo của Java framework mà vẫn giữ hệ thống dễ hiểu, dự đoán và bảo trì.
