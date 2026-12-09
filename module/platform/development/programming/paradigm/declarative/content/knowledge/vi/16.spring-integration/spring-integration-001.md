# Khai báo thành phần và để container quản lý việc khởi tạo

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích Inversion of Control (IoC) và vai trò của Spring container.
- Phân biệt khai báo bean với việc tự tạo object bằng `new`.
- Hiểu BeanDefinition là metadata mô tả cách một bean được tạo và quản lý.
- Khai báo thành phần bằng stereotype annotation, component scanning, `@Configuration` và `@Bean`.
- Dùng dependency injection để mô tả quan hệ giữa các thành phần.
- Mô tả các giai đoạn chính trong vòng đời bean.
- Phân biệt singleton, prototype và các web scope.
- Hiểu điều kiện kích hoạt cấu hình theo profile và auto-configuration.
- Nhận biết xung đột bean, circular dependency, lazy initialization và các lỗi khởi tạo thường gặp.
- Kiểm thử ApplicationContext để xác minh container tạo đúng thành phần và wiring đúng dependency.

## 1. Từ tự khởi tạo object đến khai báo thành phần

Trong cách viết hướng thủ tục, một lớp thường tự quyết định cách tạo dependency:

~~~java
public class OrderService {
    private final OrderRepository repository;

    public OrderService() {
        this.repository = new JdbcOrderRepository();
    }
}
~~~

OrderService tự chọn implementation và tự tạo repository. Cách này dễ bắt đầu, nhưng lớp nghiệp vụ bị gắn chặt với cách khởi tạo cụ thể. Nếu muốn thay repository bằng bản giả trong test, đổi sang implementation khác hoặc thêm cấu hình theo môi trường, mã khởi tạo phải thay đổi.

Spring cho phép khai báo thành phần và để container quản lý việc tạo object cùng dependency:

~~~java
@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }
}
~~~

Một thành phần khác cung cấp implementation của OrderRepository. Spring tìm bean phù hợp, tạo object và truyền dependency vào constructor.

OrderService chỉ mô tả nó cần một OrderRepository. Nó không phải tự biết repository được tạo bằng JDBC, JPA, mock hay factory nào.

Đây là **Inversion of Control (IoC)**: quyền điều phối việc tạo và kết nối object được chuyển từ lớp ứng dụng sang container. **Dependency Injection (DI)** là một cách thực hiện IoC, trong đó dependency được cung cấp từ bên ngoài đối tượng.

### 1.1. Vì sao đây là cách khai báo?

Mã ứng dụng khai báo:

- Thành phần nào cần được quản lý.
- Thành phần cần những dependency nào.
- Cấu hình nào áp dụng trong môi trường cụ thể.
- Phạm vi và vòng đời mong muốn của bean.

Container đọc metadata, phân giải dependency và thực hiện khởi tạo theo quy tắc của Spring.

Lập trình viên vẫn viết constructor, method và logic nghiệp vụ. Tính khai báo nằm ở chỗ quan hệ thành phần và cách lắp ghép được mô tả để container thực thi.

### 1.2. Bean là gì?

Trong Spring, **bean** là object được Spring IoC container khởi tạo, cấu hình và quản lý vòng đời.

Không phải mọi object trong ứng dụng đều là bean. Một object được tạo bằng `new` bên trong method thông thường sẽ không tự động được container quản lý. Nó có thể sử dụng bean được inject, nhưng bản thân nó không nhận đầy đủ lifecycle callback, proxy hoặc scope của Spring trừ khi được đăng ký theo cơ chế phù hợp.

## 2. IoC container: BeanFactory và ApplicationContext

Spring IoC container chịu trách nhiệm đọc cấu hình, tạo bean, phân giải dependency và quản lý vòng đời.

Hai abstraction quan trọng:

- **BeanFactory**: nền tảng container cốt lõi cung cấp khả năng đăng ký, tra cứu và tạo bean.
- **ApplicationContext**: mở rộng các khả năng của BeanFactory, đồng thời tích hợp environment, resource loading, event publication, message source và nhiều dịch vụ ứng dụng khác.

Trong ứng dụng Spring hiện đại, ApplicationContext là giao diện container thường được sử dụng trực tiếp hoặc được framework khởi tạo thay cho lập trình viên.

Ví dụ khởi tạo context trong một ứng dụng Spring Framework:

~~~java
ApplicationContext context =
    new AnnotationConfigApplicationContext(AppConfig.class);

OrderService service = context.getBean(OrderService.class);
~~~

Trong Spring Boot, lời gọi `SpringApplication.run(...)` tạo và refresh ApplicationContext dựa trên application class, cấu hình và môi trường chạy.

### 2.1. Container quản lý những việc gì?

Container có thể:

1. Đọc cấu hình từ annotation, Java configuration, XML hoặc nguồn được import.
2. Tạo metadata mô tả bean.
3. Xác định bean nào cần được tạo.
4. Tìm dependency phù hợp cho từng injection point.
5. Tạo object và inject dependency.
6. Gọi callback trong vòng đời.
7. Áp dụng BeanPostProcessor, bao gồm các cơ chế tạo proxy.
8. Quản lý scope và hủy bean khi phù hợp.

Container cũng có thể báo lỗi khi thiếu bean, có nhiều bean không phân biệt được hoặc cấu hình không hợp lệ.

### 2.2. Container không phải một global service locator

Có thể gọi `context.getBean(...)`, nhưng nếu mọi lớp tự tra cứu dependency từ ApplicationContext thì ứng dụng đang dựa nhiều vào service locator.

Dependency injection qua constructor thường dễ đọc và kiểm thử hơn:

~~~java
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }
}
~~~

Constructor cho biết rõ lớp cần gì để hoạt động. Việc tra cứu bean nên tập trung ở composition root hoặc nơi thực sự cần tra cứu động, thay vì rải khắp logic nghiệp vụ.

## 3. BeanDefinition: công thức để tạo bean

Container không chỉ giữ một danh sách object. Trước khi tạo bean, Spring thường xây dựng metadata mô tả bean, gọi là **BeanDefinition**.

BeanDefinition có thể chứa thông tin như:

- Bean class hoặc factory method.
- Scope.
- Constructor arguments và property values.
- Dependency hoặc tên bean phụ thuộc.
- Lazy initialization.
- Init method và destroy method.
- Qualifier metadata và các thuộc tính cấu hình khác.

Có thể hình dung:

~~~text
Component annotation / @Bean / XML / Import
                    |
                    v
             BeanDefinition
                    |
                    v
          Dependency resolution
                    |
                    v
             Bean instance
                    |
                    v
        Post-processors and lifecycle
                    |
                    v
             Managed bean
~~~

BeanDefinition là mô tả cách tạo và cấu hình bean. Nó không phải chính object đã được tạo.

### 3.1. Nguồn tạo BeanDefinition

Spring có thể đăng ký bean definition từ nhiều nguồn:

- Component scanning tìm class có stereotype annotation.
- Java configuration với `@Configuration` và method `@Bean`.
- XML bean definition trong ứng dụng cũ.
- `@Import` hoặc ImportSelector.
- Auto-configuration của Spring Boot.
- BeanDefinitionRegistryPostProcessor hoặc cơ chế mở rộng của framework.

Các nguồn khác nhau có thể cùng đăng ký bean vào một ApplicationContext. Vì vậy, khi có bean trùng tên hoặc nhiều implementation cùng kiểu, cần hiểu quy tắc đăng ký và phân giải tương ứng.

## 4. Component scanning và stereotype annotation

Spring cung cấp các annotation để đánh dấu class là thành phần có thể được container phát hiện.

~~~java
@Component
public class CurrencyFormatter {
}
~~~

Các stereotype chuyên biệt thường gặp:

| Annotation | Vai trò thường dùng |
|---|---|
| `@Component` | Thành phần Spring tổng quát |
| `@Service` | Thành phần xử lý nghiệp vụ hoặc service |
| `@Repository` | Thành phần truy cập dữ liệu; có thể tham gia exception translation |
| `@Controller` | Thành phần MVC nhận xử lý web request |
| `@RestController` | Controller trả response body theo mặc định |

Các annotation chuyên biệt là stereotype dựa trên Component. Chúng giúp người đọc nhận ra vai trò của class và hỗ trợ các cơ chế tích hợp tương ứng.

Ví dụ:

~~~java
@Repository
public class JdbcOrderRepository implements OrderRepository {
    // Truy cập dữ liệu qua JDBC
}

@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }
}
~~~

### 4.1. Component scanning

Component scanning cho phép Spring tìm các class được đánh dấu stereotype trong phạm vi package được cấu hình.

~~~java
@Configuration
@ComponentScan(basePackages = "com.example.orders")
public class AppConfig {
}
~~~

Trong Spring Boot, `@SpringBootApplication` bao gồm `@ComponentScan`. Package của application class thường là gốc scan mặc định, nên đặt application class ở package gốc của ứng dụng giúp các package con được phát hiện thuận tiện.

### 4.2. Scan quá rộng hoặc quá hẹp

Nếu scan quá hẹp:

- Bean cần thiết có thể không được phát hiện.
- Constructor injection báo thiếu dependency.
- Một số controller, repository hoặc configuration không được đăng ký.

Nếu scan quá rộng:

- Bean không liên quan có thể được đăng ký.
- Có thể phát sinh xung đột bean name.
- Startup scanning tốn thời gian hơn.
- Thành phần nội bộ hoặc cấu hình của module khác có thể bị đưa vào ngoài ý muốn.

Nên đặt package theo ranh giới ứng dụng và khai báo phạm vi scan có chủ đích.

### 4.3. Bean name và xung đột

Nếu không chỉ định tên, Spring thường suy ra bean name từ tên class theo quy tắc đặt tên bean. Có thể chỉ định tên rõ ràng:

~~~java
@Component("isoCurrencyFormatter")
public class CurrencyFormatter {
}
~~~

Nếu hai class khác package cùng được đăng ký với cùng bean name, context có thể gặp xung đột. Không nên giải quyết bằng cách bật ghi đè bean tùy tiện; hãy xem lại phạm vi scan, tên bean và ý định cấu hình.

## 5. Java configuration với @Configuration và @Bean

Khi cần tự kiểm soát cách tạo object, có thể khai báo method `@Bean` trong class cấu hình:

~~~java
@Configuration
public class BillingConfiguration {

    @Bean
    public Clock billingClock() {
        return Clock.systemUTC();
    }

    @Bean
    public BillingService billingService(
            InvoiceRepository repository,
            Clock billingClock) {
        return new BillingService(repository, billingClock);
    }
}
~~~

Spring đăng ký hai bean:

- billingClock.
- billingService.

Các tham số của method `@Bean` được phân giải từ container. Đây là cách khai báo quan hệ dependency mà không cần tự gọi constructor của repository trong BillingService.

### 5.1. Khi nào dùng @Component và khi nào dùng @Bean?

Dùng stereotype như `@Component`, `@Service` khi class do ứng dụng sở hữu và có thể đánh dấu trực tiếp.

Dùng `@Bean` khi:

- Cần tạo instance của class bên thứ ba không thể sửa source.
- Cần gọi factory method hoặc constructor với tham số đặc biệt.
- Cần lựa chọn implementation dựa trên cấu hình.
- Muốn tập trung khai báo wiring trong configuration class.
- Cần định nghĩa bean có kiểu trả về hoặc lifecycle tùy chỉnh.

Hai cách đều đăng ký bean vào container. Không cần biến mọi class thành `@Component` hoặc gom tất cả thành `@Bean`; hãy chọn cách thể hiện ý định rõ nhất.

### 5.2. @Configuration và proxyBeanMethods

Theo mặc định, class `@Configuration` dùng chế độ full configuration với method proxy để các lời gọi giữa các method `@Bean` được điều phối qua container.

~~~java
@Configuration
public class FullConfiguration {

    @Bean
    public Clock clock() {
        return Clock.systemUTC();
    }

    @Bean
    public ReportService reportService() {
        return new ReportService(clock());
    }
}
~~~

Trong full configuration, lời gọi `clock()` từ method `@Bean` được proxy để trả về bean do container quản lý thay vì tạo một instance mới mỗi lần gọi.

Nếu dùng:

~~~java
@Configuration(proxyBeanMethods = false)
public class LiteConfiguration {
    // ...
}
~~~

thì method `@Bean` không được intercept theo cơ chế full configuration. Lời gọi Java trực tiếp giữa các method có thể tạo object mới như lời gọi method thông thường.

Với lite mode hoặc khi muốn tránh phụ thuộc vào proxy method, hãy inject dependency qua tham số method:

~~~java
@Configuration(proxyBeanMethods = false)
public class BillingConfiguration {

    @Bean
    public Clock billingClock() {
        return Clock.systemUTC();
    }

    @Bean
    public BillingService billingService(
            InvoiceRepository repository,
            Clock billingClock) {
        return new BillingService(repository, billingClock);
    }
}
~~~

Cách dùng tham số làm dependency rõ ràng và hoạt động tốt với cả full lẫn lite configuration.

## 6. Dependency Injection

Dependency Injection là cơ chế container cung cấp object cần thiết cho một bean. Spring hỗ trợ các kiểu injection chính:

- Constructor injection.
- Setter injection.
- Field injection.

### 6.1. Constructor injection

~~~java
@Service
public class InvoiceService {
    private final InvoiceRepository repository;
    private final Clock clock;

    public InvoiceService(
            InvoiceRepository repository,
            Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }
}
~~~

Ưu điểm:

- Dependency bắt buộc được thể hiện rõ.
- Có thể dùng field final.
- Object không được tạo ở trạng thái thiếu dependency bắt buộc.
- Unit test dễ tạo object bằng cách truyền fake hoặc mock.
- Tránh phụ thuộc vào reflection để ghi field private.

Nếu class chỉ có một constructor, Spring có thể sử dụng constructor đó mà không cần gắn `@Autowired` (từ Spring Framework 4.3 trở đi).

### 6.2. Setter injection

Setter injection phù hợp với dependency tùy chọn hoặc cần thay đổi sau khi tạo object theo một thiết kế cụ thể.

~~~java
@Component
public class NotificationService {
    private TemplateRenderer renderer;

    @Autowired
    public void setRenderer(TemplateRenderer renderer) {
        this.renderer = renderer;
    }
}
~~~

Không nên dùng setter cho mọi dependency bắt buộc vì object có thể tồn tại trong trạng thái chưa được cấu hình đầy đủ.

### 6.3. Field injection

~~~java
@Component
public class LegacyReportService {
    @Autowired
    private ReportRepository repository;
}
~~~

Field injection ngắn nhưng che giấu dependency trong phần khai báo nội bộ. Nó cũng làm unit test khó tạo object độc lập hơn và không thể dùng field final theo cách thông thường.

Với mã mới, constructor injection thường là lựa chọn mặc định tốt.

## 7. Phân giải dependency khi có nhiều bean cùng kiểu

Container cần chọn bean phù hợp với từng injection point. Nếu chỉ có một bean tương thích, việc phân giải thường đơn giản. Nếu có nhiều implementation cùng kiểu, cần thêm thông tin.

Ví dụ:

~~~java
public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

@Component
public class CardPaymentGateway implements PaymentGateway {
    // ...
}

@Component
public class BankTransferGateway implements PaymentGateway {
    // ...
}
~~~

Nếu constructor yêu cầu PaymentGateway, Spring có thể báo lỗi vì có nhiều ứng viên.

### 7.1. @Qualifier

~~~java
@Service
public class CheckoutService {
    private final PaymentGateway gateway;

    public CheckoutService(
            @Qualifier("cardPaymentGateway")
            PaymentGateway gateway) {
        this.gateway = gateway;
    }
}
~~~

Qualifier thu hẹp ứng viên theo qualifier metadata hoặc tên bean tương ứng.

### 7.2. @Primary

Có thể đánh dấu một bean là ứng viên ưu tiên:

~~~java
@Primary
@Component
public class CardPaymentGateway implements PaymentGateway {
    // ...
}
~~~

Khi có nhiều ứng viên cùng phù hợp, bean primary có thể được chọn làm mặc định. Qualifier tại injection point vẫn có thể chọn cụ thể bean khác.

### 7.3. Inject collection hoặc map

Nếu cần nhiều implementation cùng lúc:

~~~java
@Service
public class PaymentRouter {
    private final List<PaymentGateway> gateways;

    public PaymentRouter(List<PaymentGateway> gateways) {
        this.gateways = gateways;
    }
}
~~~

Spring có thể inject tất cả bean tương thích. Có thể dùng `@Order` hoặc `Ordered` để sắp xếp thứ tự trong các collection được Spring sắp xếp theo cơ chế hỗ trợ.

`@Order` không phải chỉ thị tổng quát để điều khiển thời điểm khởi tạo bean. Nó không thay thế dependency graph hoặc `@DependsOn`.

### 7.4. Dependency tùy chọn và tra cứu trễ

Với dependency tùy chọn hoặc cần lấy bean ở thời điểm sau, có thể dùng:

- `Optional<T>` trong các trường hợp phù hợp.
- `ObjectProvider<T>` để tra cứu theo yêu cầu.
- Provider abstraction tương ứng.
- `@Lazy` tại injection point hoặc bean definition.

Ví dụ:

~~~java
@Component
public class ExportCoordinator {
    private final ObjectProvider<ExportEngine> engineProvider;

    public ExportCoordinator(ObjectProvider<ExportEngine> engineProvider) {
        this.engineProvider = engineProvider;
    }

    public void export(ExportRequest request) {
        ExportEngine engine = engineProvider.getObject();
        engine.run(request);
    }
}
~~~

ObjectProvider hữu ích khi dependency có thể vắng mặt, có nhiều bean hoặc cần trì hoãn việc lấy instance. Không nên dùng tra cứu động để che giấu dependency bắt buộc của class.

## 8. Vòng đời bean

Một bean có vòng đời do container điều phối. Với singleton thông thường, quy trình khái quát là:

~~~text
Register BeanDefinition
        |
        v
Instantiate bean
        |
        v
Populate dependencies / properties
        |
        v
Aware callbacks
        |
        v
BeanPostProcessor before initialization
        |
        v
Initialization callbacks
        |
        v
BeanPostProcessor after initialization
        |
        v
Bean ready for use
        |
        v
Context shutdown
        |
        v
Destroy callbacks
~~~

Đây là mô hình tổng quát. Một số loại bean, scope, factory và cơ chế proxy có chi tiết khác nhau.

### 8.1. Instantiate

Container tạo instance bằng constructor hoặc factory method đã khai báo.

Nếu constructor cần dependency, Spring phải phân giải và tạo dependency phù hợp trước khi hoàn tất việc tạo bean phụ thuộc.

### 8.2. Populate dependencies

Spring gán các dependency qua constructor, setter hoặc field theo metadata đã đăng ký.

Với constructor injection, dependency đã có ngay lúc object được tạo. Với property injection, container hoàn thiện các thuộc tính sau khi constructor chạy.

### 8.3. Aware callbacks

Một bean có thể triển khai các interface như BeanNameAware hoặc BeanFactoryAware để nhận một số thông tin container.

Đây là cơ chế tích hợp mức thấp. Business service thường không cần phụ thuộc trực tiếp vào BeanFactory hoặc ApplicationContext nếu constructor injection đáp ứng được nhu cầu.

### 8.4. BeanPostProcessor

BeanPostProcessor cho phép framework hoặc ứng dụng can thiệp vào bean trước và sau initialization callback.

Các tính năng như proxy AOP, transaction advice hoặc một số cơ chế annotation được triển khai dựa trên post-processing.

Vì vậy, object cuối cùng mà thành phần khác nhận được có thể là proxy bao quanh target object, không nhất thiết là instance ban đầu.

### 8.5. Initialization callbacks

Spring hỗ trợ một số cách khai báo hành động sau khi dependency đã được inject:

- `@PostConstruct`.
- `InitializingBean.afterPropertiesSet()`.
- Custom init method trong `@Bean` hoặc cấu hình bean.

Ví dụ:

~~~java
@Component
public class CatalogCache {

    @PostConstruct
    public void initialize() {
        // Kiểm tra hoặc chuẩn bị dữ liệu nội bộ cần thiết
    }
}
~~~

Với Spring Framework 6, `@PostConstruct` và `@PreDestroy` thuộc package `jakarta.annotation`, vì hệ sinh thái Spring 6 chuyển sang Jakarta EE namespace.

Không nên đặt công việc khởi tạo nặng, gọi mạng không giới hạn hoặc thao tác có thể treo lâu trong callback nếu nó làm chậm startup và khó quản lý retry. Có thể dùng application runner, lifecycle component hoặc tác vụ khởi động riêng tùy yêu cầu.

### 8.6. Destroy callbacks

Khi container đóng, singleton bean có thể nhận callback hủy:

- `@PreDestroy`.
- `DisposableBean.destroy()`.
- Custom destroy method.

Ví dụ:

~~~java
@Component
public class MessageClient {

    @PreDestroy
    public void close() {
        // Giải phóng tài nguyên do bean sở hữu
    }
}
~~~

Chỉ giải phóng tài nguyên mà bean thực sự sở hữu. Không nên đóng một shared client do bean khác quản lý.

Prototype bean là trường hợp đặc biệt: Spring tạo và cấu hình prototype nhưng thường không quản lý đầy đủ destroy callback sau khi đã giao object cho caller. Caller cần tự giải phóng tài nguyên của prototype nếu có.

## 9. Dependency graph và thứ tự khởi tạo

Khi bean A cần bean B qua constructor hoặc dependency bắt buộc, Spring phải tạo B trước khi hoàn tất A.

Có thể hình dung:

~~~text
DataSource
    |
    v
OrderRepository
    |
    v
OrderService
    |
    v
OrderController
~~~

Container dùng quan hệ dependency để xác định thứ tự tạo hợp lệ. Các bean độc lập có thể không cần một thứ tự cố định giữa chúng.

### 9.1. @DependsOn

Có lúc một bean cần đợi bean khác được khởi tạo vì một điều kiện hành vi, dù không inject bean đó trực tiếp.

~~~java
@Bean
public MetricsRegistry metricsRegistry() {
    return new MetricsRegistry();
}

@Bean
@DependsOn("metricsRegistry")
public MetricsExporter metricsExporter() {
    return new MetricsExporter();
}
~~~

`@DependsOn` khai báo quan hệ thứ tự khởi tạo. Nó phù hợp với dependency hành vi có lý do rõ ràng, không nên dùng thay cho dependency injection thông thường.

Khi các singleton được quản lý theo quan hệ DependsOn, thứ tự hủy sẽ được đảo ngược tương ứng để bean phụ thuộc được hủy trước bean mà nó cần.

### 9.2. @Order không điều khiển thứ tự khởi tạo

`@Order` thường ảnh hưởng thứ tự trong collection hoặc một số cơ chế sắp xếp thành phần có hỗ trợ. Nó không phải cơ chế chung để yêu cầu bean A khởi tạo trước bean B.

Nếu B cần A, hãy khai báo dependency thực sự. Nếu chỉ cần một thứ tự hành vi, cân nhắc `@DependsOn` hoặc lifecycle API phù hợp.

## 10. Scope: một bean tồn tại trong phạm vi nào?

Scope xác định container quản lý instance bean trong phạm vi nào.

### 10.1. Singleton

Singleton là scope mặc định của Spring.

~~~java
@Component
public class CurrencyCatalog {
}
~~~

Trong một ApplicationContext, một bean singleton thường có một instance được chia sẻ cho các injection point tương ứng.

Singleton của Spring không có nghĩa là chỉ có một instance trên toàn JVM. Hai ApplicationContext riêng có thể có hai instance của cùng bean definition.

Vì singleton được nhiều request hoặc thread sử dụng, bean thường nên stateless hoặc quản lý state mutable với đồng bộ phù hợp.

### 10.2. Prototype

~~~java
@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
public class CsvExportJob {
}
~~~

Prototype yêu cầu container tạo instance mới mỗi lần bean được yêu cầu từ container theo cơ chế tương ứng.

Nếu inject prototype trực tiếp vào singleton, dependency đó thường được phân giải một lần khi singleton được tạo. Nó không tự động tạo prototype mới mỗi lần method của singleton chạy.

Nếu cần instance mới theo từng lần gọi, dùng ObjectProvider, provider hoặc scoped proxy theo thiết kế.

### 10.3. Request và session scope

Trong ứng dụng web, Spring hỗ trợ các scope như:

- Request: một instance trong phạm vi HTTP request.
- Session: một instance trong phạm vi HTTP session.
- Application: phạm vi ServletContext.
- WebSocket: phạm vi WebSocket session trong cấu hình phù hợp.

Các web scope cần web-aware ApplicationContext và môi trường request tương ứng. Không nên inject trực tiếp request-scoped bean vào singleton mà không có cơ chế proxy/provider phù hợp.

### 10.4. Scoped proxy

Một singleton có thể cần sử dụng bean có scope ngắn hơn. Scoped proxy đóng vai trò trung gian và chuyển lời gọi tới instance đúng scope hiện tại.

Cần hiểu proxy là một lớp gián tiếp. Trong test không có request context, việc truy cập request-scoped bean có thể thất bại vì không có scope đang hoạt động.

## 11. Eager initialization và lazy initialization

Mặc định, singleton bean không lazy thường được tạo khi ApplicationContext refresh hoàn tất để phát hiện lỗi cấu hình sớm.

Có thể trì hoãn tạo bean:

~~~java
@Component
@Lazy
public class LargeReportEngine {
}
~~~

Hoặc tại injection point:

~~~java
@Service
public class ReportFacade {

    private final LargeReportEngine engine;

    public ReportFacade(@Lazy LargeReportEngine engine) {
        this.engine = engine;
    }
}
~~~

Lazy initialization có thể giảm thời gian startup nếu bean đắt đỏ và không phải lúc nào cũng cần. Nhưng nó cũng có thể đẩy lỗi thiếu dependency hoặc lỗi khởi tạo sang request đầu tiên sử dụng bean.

Trong Spring Boot, có thể bật lazy initialization ở mức ứng dụng qua cấu hình, nhưng điều đó thay đổi thời điểm nhiều lỗi được phát hiện. Cần cân nhắc giữa tốc độ startup và khả năng fail fast.

## 12. Cấu hình theo môi trường: Profile và điều kiện

Một ứng dụng có thể cần implementation khác nhau theo môi trường.

Ví dụ:

~~~java
@Configuration
@Profile("development")
public class DevelopmentPaymentConfiguration {

    @Bean
    public PaymentGateway paymentGateway() {
        return new FakePaymentGateway();
    }
}
~~~

~~~java
@Configuration
@Profile("production")
public class ProductionPaymentConfiguration {

    @Bean
    public PaymentGateway paymentGateway(
            PaymentClient client) {
        return new RemotePaymentGateway(client);
    }
}
~~~

Khi profile phù hợp được kích hoạt, cấu hình tương ứng được đưa vào context.

### 12.1. Kích hoạt profile

Có thể kích hoạt profile bằng cấu hình môi trường, biến môi trường hoặc tham số khởi chạy tùy nền tảng.

Ví dụ trong application configuration:

~~~yaml
spring:
  profiles:
    active: development
~~~

Trong production, profile thường được đặt bởi môi trường triển khai thay vì commit một giá trị active cứng vào cấu hình dùng chung.

### 12.2. Conditional configuration

Spring Boot cung cấp các điều kiện như `@ConditionalOnProperty`, `@ConditionalOnClass` và `@ConditionalOnMissingBean`.

Ví dụ:

~~~java
@Configuration
@ConditionalOnProperty(
    prefix = "feature.invoice-export",
    name = "enabled",
    havingValue = "true"
)
public class InvoiceExportConfiguration {

    @Bean
    public InvoiceExporter invoiceExporter() {
        return new InvoiceExporter();
    }
}
~~~

Bean definition chỉ được đăng ký khi điều kiện cấu hình phù hợp.

Điều kiện được đánh giá trong quá trình xử lý cấu hình, trước khi bean tương ứng được khởi tạo. Vì vậy, điều kiện cấu hình không phải là một if statement chạy lại ở mỗi lần gọi method.

### 12.3. Profile không thay thế cấu hình bí mật

Profile có thể chọn cấu hình cho development hoặc production, nhưng không nên nhúng password hay private key vào class hoặc file profile commit trong repository. Secret cần được lấy từ secret manager hoặc cơ chế bảo mật của môi trường.

## 13. Spring Boot auto-configuration

Spring Boot xây dựng trên Spring Framework và bổ sung cơ chế auto-configuration để tự động đăng ký nhiều bean dựa trên classpath, property và bean hiện có.

Ví dụ, khi dependency phù hợp có mặt và cấu hình cần thiết được khai báo, Boot có thể cấu hình DataSource hoặc MVC infrastructure mà không cần người dùng tự tạo mọi bean.

Auto-configuration thường dựa vào:

- Metadata import các lớp auto-configuration.
- Conditional annotation.
- Classpath detection.
- Environment properties.
- Bean definitions do ứng dụng đã đăng ký.

### 13.1. @SpringBootApplication

`@SpringBootApplication` là annotation tổng hợp, bao gồm các chức năng chính:

- `@SpringBootConfiguration`.
- `@EnableAutoConfiguration`.
- `@ComponentScan`.

Nó đánh dấu điểm khởi đầu cấu hình ứng dụng Boot, bật auto-configuration và component scan theo package mặc định.

~~~java
@SpringBootApplication
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

### 13.2. Auto-configuration có điều kiện

Một auto-configuration có thể chỉ áp dụng khi class cần thiết có trên classpath và ứng dụng chưa tự khai báo bean thay thế.

~~~java
@AutoConfiguration
@ConditionalOnClass(RemoteClient.class)
public class RemoteClientAutoConfiguration {

    @Bean
    @ConditionalOnMissingBean
    public RemoteClient remoteClient() {
        return new RemoteClient();
    }
}
~~~

Ví dụ minh họa này cho thấy auto-configuration có thể "back off" khi ứng dụng đã cung cấp bean tương ứng. Nhờ đó, Boot đưa ra mặc định tiện dụng nhưng vẫn cho phép ứng dụng tùy chỉnh.

Các annotation và cơ chế import cụ thể phụ thuộc phiên bản Spring Boot. Với Boot hiện đại, danh sách auto-configuration được đăng ký qua metadata imports tương ứng, không nên giả định chỉ dựa vào cách scan component thông thường.

### 13.3. Auto-configuration không có nghĩa container đoán mọi thứ

Boot chỉ tự cấu hình trong phạm vi điều kiện đã được viết. Nếu thiếu dependency, property hoặc điều kiện, auto-configuration có thể không kích hoạt.

Khi bean không xuất hiện, cần kiểm tra:

- Dependency có trên classpath không?
- Property có đúng tên và kiểu không?
- Conditional annotation có thỏa không?
- Bean do ứng dụng khai báo có làm auto-configuration back off không?
- Auto-configuration có bị exclude không?

Có thể bật debug condition evaluation report hoặc dùng Actuator conditions endpoint trong môi trường được bảo vệ để hiểu vì sao một cấu hình được áp dụng hay bị bỏ qua.

## 14. Circular dependency và cách thiết kế lại

Circular dependency xảy ra khi A cần B và B lại cần A.

~~~text
OrderService -> PricingService
      ^               |
      |               v
      +---------------+
~~~

Với constructor injection, Spring không thể tạo A nếu chưa có B và không thể tạo B nếu chưa có A. Context thường thất bại với lỗi circular reference.

Một số kiểu circular dependency qua setter/field trong singleton từng có thể được Spring xử lý trong một số tình huống thông qua cơ chế early reference, nhưng phụ thuộc này mong manh và có thể không hoạt động với mọi loại bean hoặc proxy. Spring Boot mặc định không cho phép circular references từ phiên bản 2.6 trở đi.

### 14.1. Cách phá vòng phụ thuộc

- Tách logic dùng chung sang một service thứ ba.
- Đảo chiều dependency bằng interface hoặc domain event.
- Đưa điều phối quy trình vào một application service.
- Dùng ObjectProvider hoặc lazy resolution nếu thực sự là dependency trễ hợp lý.
- Xác định lại ranh giới trách nhiệm của hai bean.

Không nên dùng `@Lazy` để che một thiết kế vòng phụ thuộc nếu hai thành phần thực sự cần gọi lẫn nhau liên tục. Hãy tìm quan hệ trách nhiệm đang bị trộn.

## 15. Khi nào nên dùng ApplicationContext trực tiếp?

Một số thành phần hạ tầng có thể cần truy cập ApplicationContext, chẳng hạn plugin registry hoặc công cụ cần tra cứu bean theo tên.

Tuy nhiên, business service thường nên nhận dependency qua constructor thay vì triển khai ApplicationContextAware hoặc gọi getBean ở nhiều nơi.

So sánh:

~~~java
@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }
}
~~~

và cách tra cứu:

~~~java
@Service
public class OrderService implements ApplicationContextAware {
    private ApplicationContext context;

    @Override
    public void setApplicationContext(ApplicationContext context) {
        this.context = context;
    }

    public void process() {
        OrderRepository repository =
            context.getBean(OrderRepository.class);
    }
}
~~~

Cách thứ hai khiến dependency khó nhận biết từ constructor, tăng coupling với Spring và làm unit test phức tạp hơn.

Dùng ApplicationContext trực tiếp khi cần một khả năng container thực sự, không phải như cách mặc định để lấy mọi dependency.

## 16. Kiểm thử cấu hình và bean container

Một ứng dụng có thể compile thành công nhưng ApplicationContext vẫn thất bại khi khởi tạo vì thiếu bean, xung đột ứng viên hoặc điều kiện cấu hình sai.

Vì vậy, cần kiểm thử context ở mức phù hợp.

### 16.1. Unit test không cần container

Với class dùng constructor injection, có thể test trực tiếp:

~~~java
@Test
void calculatesTotal() {
    OrderRepository repository = new InMemoryOrderRepository();
    Clock clock = Clock.systemUTC();

    OrderService service = new OrderService(repository, clock);

    // Assert kết quả nghiệp vụ
}
~~~

Unit test tập trung vào logic của class và không cần khởi động Spring.

### 16.2. Context test

Có thể dùng `@SpringBootTest` để khởi tạo toàn bộ application context:

~~~java
@SpringBootTest
class OrderContextTest {

    @Autowired
    ApplicationContext context;

    @Test
    void orderServiceIsRegistered() {
        assertThat(context.getBean(OrderService.class))
            .isNotNull();
    }
}
~~~

Context test giúp xác minh component scanning, configuration và dependency resolution.

Không nên dùng full context test cho mọi logic nhỏ vì startup tốn thời gian. Chọn slice test hoặc test cấu hình nhỏ khi có thể.

### 16.3. Test theo slice

Spring Boot cung cấp các test slice như:

- `@WebMvcTest`: tập trung vào MVC layer.
- `@DataJpaTest`: tập trung vào JPA/data layer.
- Các slice khác tùy module và phiên bản.

Slice chỉ nạp một phần cấu hình để test nhanh hơn. Nếu controller cần service, có thể cung cấp mock hoặc test bean phù hợp trong test context.

### 16.4. Kiểm thử auto-configuration

Với auto-configuration, `ApplicationContextRunner` giúp dựng context nhỏ và thay đổi classpath/property/bean đầu vào để kiểm tra điều kiện.

Nên kiểm tra:

- Property bật/tắt có đúng không?
- Thiếu class trên classpath thì cấu hình có được bỏ qua không?
- Bean do ứng dụng cung cấp có làm auto-configuration back off không?
- Bean mặc định có được tạo khi không có override không?
- Context có khởi động với cấu hình tối thiểu không?

### 16.5. Kiểm thử profile

Khởi tạo context với profile khác nhau và xác minh đúng implementation được đăng ký. Đồng thời xác nhận không có hai bean cùng vai trò gây ambiguity ngoài ý muốn.

## 17. Chẩn đoán lỗi khởi tạo

Một số lỗi phổ biến:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| NoSuchBeanDefinitionException | Bean không được đăng ký hoặc nằm ngoài phạm vi scan | Package scan, profile, condition, import |
| NoUniqueBeanDefinitionException | Nhiều bean cùng kiểu | Qualifier, Primary, bean name |
| BeanCurrentlyInCreationException | Circular dependency hoặc truy cập bean quá sớm | Constructor graph, lifecycle callback, proxy |
| UnsatisfiedDependencyException | Dependency thiếu hoặc lỗi khi tạo dependency | Root cause trong nested exception |
| BeanCreationException | Constructor, factory method hoặc init callback thất bại | Exception sâu nhất và bean definition |
| ClassNotFoundException / NoClassDefFoundError | Thiếu dependency hoặc sai classpath | Build dependency, runtime packaging |

Khi đọc stack trace, hãy tìm root cause sâu nhất thay vì chỉ nhìn exception bọc bên ngoài. Spring thường bọc lỗi gốc trong các exception về bean creation hoặc dependency injection.

### 17.1. Quan sát bean và condition

Có thể dùng:

- Log startup của Spring.
- Debug condition evaluation report của Boot.
- Actuator beans hoặc conditions endpoint trong môi trường đã bảo vệ.
- ApplicationContext API trong test.
- Debugger đặt tại constructor, factory method hoặc BeanPostProcessor.
- Application startup metrics hoặc startup endpoint phù hợp phiên bản.

Các endpoint Actuator có thể tiết lộ tên bean, cấu hình và cấu trúc nội bộ. Chỉ bật và bảo vệ chúng theo chính sách vận hành.

## 18. Những hiểu lầm thường gặp

**"@Component làm object được tạo ngay khi class được load."** Không đúng. Annotation cung cấp metadata để component scanning đăng ký bean definition; thời điểm tạo phụ thuộc scope, lazy và quá trình refresh.

**"Mọi object trong ứng dụng đều là Spring bean."** Không đúng. Object tạo bằng new trong mã thông thường không tự động được container quản lý.

**"@Autowired là cách duy nhất để inject dependency."** Không đúng. Constructor injection có thể hoạt động mà không cần annotation khi class chỉ có một constructor.

**"Singleton nghĩa là một instance cho toàn JVM."** Không đúng. Singleton của Spring là một instance trong phạm vi bean definition của một container.

**"@Order điều khiển thứ tự khởi tạo bean."** Không đúng. Nó chủ yếu điều khiển thứ tự trong các cơ chế sắp xếp được hỗ trợ; dependency graph mới quyết định quan hệ prerequisite.

**"@DependsOn thay thế dependency injection."** Không đúng. Nó thể hiện thứ tự hành vi khi không có dependency trực tiếp, không cung cấp object cho bean.

**"@Lazy luôn làm startup nhanh mà không có tác dụng phụ."** Không đúng. Nó có thể chuyển lỗi khởi tạo sang thời điểm sử dụng đầu tiên.

**"Spring luôn tự giải quyết circular dependency."** Không đúng. Constructor cycle không thể giải quyết theo cách thông thường; hỗ trợ một số circular reference khác bị giới hạn và Spring Boot mặc định từ chối từ phiên bản 2.6.

**"@Configuration và @Component có cùng ngữ nghĩa method @Bean."** Không hoàn toàn. Full @Configuration mặc định proxy method; lite configuration không intercept lời gọi method theo cùng cách.

**"Spring Boot auto-configuration tạo mọi bean cần thiết."** Không đúng. Nó chỉ áp dụng khi các điều kiện được định nghĩa thỏa mãn.

**"Context test có thể thay thế mọi unit test."** Không đúng. Context test kiểm tra wiring và tích hợp; unit test vẫn phù hợp hơn cho logic thuần và chạy nhanh.

## 19. Quy trình thiết kế thành phần Spring

Khi thêm một thành phần vào ứng dụng, hãy đi theo các bước:

1. **Xác định trách nhiệm**: class làm công việc gì và thuộc module nào?
2. **Liệt kê dependency bắt buộc**: thể hiện chúng trong constructor.
3. **Chọn cách đăng ký**: stereotype nếu class do ứng dụng sở hữu; @Bean nếu cần factory hoặc cấu hình tạo riêng.
4. **Xác định package scan/import**: bảo đảm component được phát hiện trong đúng ApplicationContext.
5. **Phân giải implementation**: dùng Qualifier hoặc Primary nếu có nhiều ứng viên.
6. **Chọn scope**: singleton mặc định, prototype hoặc web scope theo vòng đời thực.
7. **Xác định lifecycle callback**: chỉ dùng init/destroy khi thực sự cần quản lý tài nguyên hoặc invariant khởi tạo.
8. **Định nghĩa điều kiện**: profile hoặc conditional bean cho khác biệt môi trường.
9. **Kiểm tra dependency graph**: loại bỏ circular dependency và không thêm thứ tự thừa.
10. **Kiểm thử logic và context**: unit test cho nghiệp vụ, context test cho wiring.
11. **Quan sát startup**: đọc condition report và root cause khi bean không được tạo.
12. **Tài liệu hóa hợp đồng**: nêu bean nào được cung cấp, điều kiện nào kích hoạt và scope nào được sử dụng.

## Kết luận

Spring biến việc khởi tạo và kết nối object thành một mô hình khai báo thông qua IoC container. Lập trình viên đăng ký bean bằng stereotype annotation, Java configuration hoặc nguồn cấu hình khác; container xây dựng BeanDefinition, phân giải dependency và quản lý vòng đời instance.

Constructor injection làm rõ quan hệ giữa các thành phần. Scope xác định phạm vi instance, lifecycle callback quản lý khởi tạo và giải phóng tài nguyên, còn profile và conditional configuration chọn bean theo môi trường. Spring Boot auto-configuration bổ sung các mặc định có điều kiện và cho phép ứng dụng ghi đè bằng bean riêng.

Để cấu hình dễ dự đoán, hãy xác định rõ nơi đăng ký bean, dependency bắt buộc, scope, điều kiện kích hoạt và consumer của metadata. Kiểm thử ApplicationContext cùng unit test sẽ giúp phát hiện lỗi wiring sớm, giữ ranh giới module rõ ràng và để container thực hiện đúng vai trò điều phối mà ứng dụng đã khai báo.
