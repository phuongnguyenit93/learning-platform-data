# Phân giải nhiều bean cùng kiểu, vòng phụ thuộc và lỗi cấu hình

Trong Spring, một thành phần thường khai báo nó cần một dependency theo kiểu dữ liệu hoặc theo vai trò. Spring container tìm bean phù hợp, tạo object, nối các dependency và quản lý lifecycle. Cách viết này mang tính khai báo: lớp ứng dụng mô tả nó cần gì, còn container giải quyết cách cung cấp dependency.

Khi ứng dụng chỉ có một bean cho mỗi kiểu, quá trình phân giải thường đơn giản. Khi có nhiều implementation cùng interface, cấu hình theo profile, module tự đăng ký bean hoặc các service tham chiếu lẫn nhau, container phải giải quyết nhiều lựa chọn và kiểm tra đồ thị dependency. Nếu hợp đồng cấu hình không rõ, ứng dụng có thể không khởi động hoặc chọn nhầm implementation.

Bài viết giải thích cách Spring tìm bean cho một injection point, cách dùng qualifier và primary để thể hiện ý định, cách xử lý dependency tùy chọn và collection, vì sao circular dependency xảy ra, và cách đọc các lỗi cấu hình khi ApplicationContext khởi động. Mục tiêu là thiết kế đồ thị dependency rõ ràng, xác định được bean nào được chọn và giữ lỗi ở đúng ranh giới.

## 1. Spring container như một bộ phân giải dependency

Một ứng dụng Spring có thể khai báo service:

~~~java
public interface PaymentGateway {
    Receipt charge(PaymentRequest request);
}

@Service
public class CardPaymentGateway implements PaymentGateway {
    public Receipt charge(PaymentRequest request) {
        // Gửi yêu cầu đến cổng thanh toán thẻ.
        return new Receipt("card");
    }
}

@Service
public class CheckoutService {
    private final PaymentGateway gateway;

    public CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }
}
~~~

CheckoutService khai báo cần một PaymentGateway. Nó không tự tạo CardPaymentGateway và không quản lý vòng đời của implementation. Spring container đọc metadata từ component scanning, configuration class và các bean definition; sau đó tạo bean và giải quyết tham số constructor.

### 1.1. Bean definition và bean instance

Hai khái niệm cần phân biệt:

- **Bean definition:** metadata mô tả cách tạo bean, kiểu, tên, scope, điều kiện và các thuộc tính liên quan.
- **Bean instance:** object thực tế được container tạo và quản lý.

Một bean definition có thể đến từ:

- Component scanning với @Component, @Service, @Repository hoặc @Controller.
- Method được đánh dấu @Bean trong @Configuration hoặc cấu hình Spring phù hợp.
- Đăng ký BeanDefinition bằng API.
- Auto-configuration hoặc thư viện tích hợp.

Khi container khởi tạo, nó sử dụng các định nghĩa này để xây dựng đồ thị dependency. Việc phân giải bean là một phần của quá trình tạo object, không phải phép tìm kiếm tùy ý mỗi lần gọi method.

### 1.2. Dependency graph

Nếu A cần B và B cần C, đồ thị có hướng:

~~~mermaid
flowchart LR
    A["CheckoutService"] --> B["PaymentGateway"]
    B --> C["HttpClient"]
~~~

Container phải tạo và cấu hình các dependency theo thứ tự phù hợp. Với singleton eager mặc định, nhiều bean được khởi tạo trong lúc refresh ApplicationContext; với lazy bean, việc tạo có thể bị trì hoãn đến lần truy cập đầu tiên.

### 1.3. Constructor injection thể hiện hợp đồng rõ ràng

Constructor injection cho thấy dependency bắt buộc ngay tại chữ ký constructor:

~~~java
@Service
public class CheckoutService {
    private final PaymentGateway gateway;
    private final OrderRepository orders;

    public CheckoutService(
            PaymentGateway gateway,
            OrderRepository orders) {
        this.gateway = gateway;
        this.orders = orders;
    }
}
~~~

Các trường final có thể được khởi tạo một lần. Một object không thể được tạo hợp lệ nếu thiếu dependency bắt buộc. Với một constructor duy nhất, Spring tự dùng constructor đó để autowire; thông thường không cần đặt @Autowired lên constructor.

## 2. Điều gì xảy ra khi có nhiều bean cùng kiểu?

Giả sử hệ thống có hai implementation:

~~~java
@Component
public class CardPaymentGateway implements PaymentGateway {
    // ...
}

@Component
public class BankTransferGateway implements PaymentGateway {
    // ...
}
~~~

Và một service yêu cầu một PaymentGateway:

~~~java
public CheckoutService(PaymentGateway gateway) {
    this.gateway = gateway;
}
~~~

Container tìm được hai ứng viên cùng thỏa kiểu. Nếu không có thông tin đủ để chọn một ứng viên duy nhất, việc tạo CheckoutService thất bại với lỗi thường thấy là NoUniqueBeanDefinitionException, được bao ngoài bởi UnsatisfiedDependencyException hoặc BeanCreationException tùy đường đi khởi tạo.

### 2.1. Phân giải bắt đầu từ kiểu

Spring trước hết tìm các bean candidate tương thích với kiểu dependency. Việc kiểm tra kiểu có thể sử dụng metadata generic, không chỉ tên class trực tiếp.

Ví dụ:

~~~java
public interface Store<T> {
    T load(String id);
}

@Component
public class CustomerStore implements Store<Customer> {
    public Customer load(String id) {
        return new Customer(id);
    }
}

@Component
public class InvoiceStore implements Store<Invoice> {
    public Invoice load(String id) {
        return new Invoice(id);
    }
}
~~~

Một injection point khai báo Store<Customer> có thể được Spring phân biệt với Store<Invoice> nhờ generic type information, miễn là kiểu generic còn được giữ trong metadata mà container có thể phân tích.

### 2.2. Kiểu trả về của @Bean cũng ảnh hưởng khả năng phân giải

Nên khai báo kiểu trả về cụ thể khi có thể:

~~~java
@Configuration
public class PaymentConfiguration {
    @Bean
    PaymentGateway cardGateway(CardClient client) {
        return new CardPaymentGateway(client);
    }
}
~~~

Nếu method chỉ khai báo trả về một kiểu quá tổng quát như Object, container có thể không suy ra được đầy đủ kiểu bean trước khi instance được tạo. Khai báo kiểu trả về phù hợp giúp type matching và điều kiện auto-configuration chính xác hơn.

## 3. Chọn bean bằng @Qualifier

@Qualifier thu hẹp tập candidate theo một nhãn hoặc metadata qualifier:

~~~java
@Component
@Qualifier("card")
public class CardPaymentGateway implements PaymentGateway {
    // ...
}

@Component
@Qualifier("bank")
public class BankTransferGateway implements PaymentGateway {
    // ...
}

@Service
public class CheckoutService {
    private final PaymentGateway gateway;

    public CheckoutService(@Qualifier("card") PaymentGateway gateway) {
        this.gateway = gateway;
    }
}
~~~

Ở injection point này, service yêu cầu một PaymentGateway mang qualifier card. Qualifier mô tả vai trò phù hợp với nơi sử dụng.

### 3.1. Qualifier không nhất thiết là tên bean

Giá trị chuỗi trong @Qualifier thường được dùng như qualifier value. Spring cũng có thể dùng tên bean làm fallback khi so khớp qualifier, nhưng thiết kế nên xem qualifier là nhãn ngữ nghĩa, không phụ thuộc vô tình vào tên class hoặc tên method.

Ví dụ có thể định nghĩa qualifier có kiểu:

~~~java
@Target({ElementType.FIELD, ElementType.PARAMETER, ElementType.TYPE, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
@Qualifier
public @interface CardChannel {
}
~~~

Rồi gắn vào bean:

~~~java
@Component
@CardChannel
public class CardPaymentGateway implements PaymentGateway {
    // ...
}
~~~

Injection point có thể dùng @CardChannel. Annotation riêng giúp giảm lỗi chính tả và làm ý nghĩa của lựa chọn rõ hơn khi hệ thống có nhiều adapter.

### 3.2. Một bean có thể mang nhiều qualifier

Qualifier có thể biểu đạt nhiều thuộc tính vai trò, ví dụ vùng triển khai, kênh thanh toán hoặc loại tenant. Spring xem các qualifier trên injection point như điều kiện để lọc candidate.

~~~java
@Target({ElementType.TYPE, ElementType.METHOD, ElementType.PARAMETER, ElementType.FIELD})
@Retention(RetentionPolicy.RUNTIME)
@Qualifier
public @interface Region {
    String value();
}
~~~

Bean có thể được đánh dấu @Region("apac"), còn injection point yêu cầu cùng qualifier. Với metadata nhiều chiều, annotation riêng có thể mang thuộc tính để hợp đồng dễ kiểm tra.

### 3.3. Qualifier nên biểu đạt vai trò của dependency

Tên như primaryGateway hoặc fastGateway có thể hữu ích nếu chúng là vai trò ổn định. Tránh qualifier gắn với chi tiết triển khai tạm thời, chẳng hạn tên class cụ thể, nếu consumer chỉ quan tâm khả năng hoặc policy.

## 4. Chọn ứng viên mặc định bằng @Primary

Nếu một implementation nên được ưu tiên cho injection point đơn trị, có thể đánh dấu @Primary:

~~~java
@Component
@Primary
public class CardPaymentGateway implements PaymentGateway {
    // ...
}

@Component
public class BankTransferGateway implements PaymentGateway {
    // ...
}
~~~

Khi một consumer yêu cầu PaymentGateway mà không có qualifier cụ thể, bean primary được ưu tiên trong tập candidate phù hợp.

### 4.1. @Primary và @Qualifier giải quyết hai nhu cầu khác nhau

- @Primary chọn ứng viên mặc định khi có nhiều candidate phù hợp.
- @Qualifier chọn theo vai trò cụ thể tại injection point.

Một injection point có qualifier có thể loại bỏ bean không phù hợp trước khi xét ưu tiên. Nếu có nhiều bean cùng mang qualifier và không có cách phân giải duy nhất, lỗi mơ hồ vẫn có thể xảy ra.

### 4.2. @Primary không xóa các bean còn lại

Bean không primary vẫn tồn tại trong ApplicationContext và vẫn có thể được yêu cầu qua qualifier, tên hoặc cơ chế tra cứu phù hợp. @Primary không phải cơ chế tắt implementation khác.

### 4.3. @Primary chủ yếu dành cho dependency đơn trị

Với dependency dạng một bean, @Primary giúp chọn ứng viên ưu tiên. Với collection như List<PaymentGateway>, Set<PaymentGateway> hoặc mảng PaymentGateway[], Spring đưa vào các candidate phù hợp; @Primary không làm collection chỉ còn một phần tử.

## 5. Bean name, tên tham số và thứ tự ưu tiên

Spring có thể sử dụng tên injection point làm một tín hiệu fallback khi có nhiều bean cùng kiểu. Ví dụ tham số constructor tên cardPaymentGateway có thể khớp bean cùng tên nếu không có chỉ dẫn mạnh hơn.

~~~java
public CheckoutService(PaymentGateway cardPaymentGateway) {
    this.gateway = cardPaymentGateway;
}
~~~

Không nên dựa vào tên tham số như cơ chế duy nhất cho một hợp đồng quan trọng. Việc khám phá tên tham số cần metadata biên dịch phù hợp, thường là cờ -parameters; tên có thể mất khi đổi tên biến hoặc thay đổi build.

### 5.1. @Order không chọn bean đơn trị

@Order hoặc Ordered thường kiểm soát thứ tự các bean trong collection hoặc khi một cơ chế Spring cụ thể cần sắp xếp nhiều thành phần. Nó không phải cách thay thế @Primary để chọn một bean cho dependency đơn trị.

~~~java
@Component
@Order(1)
public class CardPaymentGateway implements PaymentGateway {
    // ...
}

@Component
@Order(2)
public class BankTransferGateway implements PaymentGateway {
    // ...
}
~~~

Khi inject List<PaymentGateway>, thứ tự có thể được sắp theo order value; giá trị nhỏ hơn có độ ưu tiên sắp xếp cao hơn. Thứ tự này không nên bị nhầm với thứ tự khởi tạo singleton.

### 5.2. @Priority

Trong một số tình huống, Jakarta @Priority cũng tham gia lựa chọn hoặc sắp xếp candidate theo quy tắc của cơ chế Spring đang dùng. Cần kiểm tra API và phiên bản tích hợp cụ thể. Nếu mục tiêu là khai báo bean mặc định cho một dependency, @Primary thường dễ đọc hơn.

## 6. Khi consumer cần nhiều bean cùng kiểu

Không phải lúc nào consumer cũng cần đúng một implementation. Có trường hợp cần chạy qua mọi handler hoặc chọn runtime theo dữ liệu.

### 6.1. Inject List hoặc Set

~~~java
@Component
public class PaymentRouter {
    private final List<PaymentGateway> gateways;

    public PaymentRouter(List<PaymentGateway> gateways) {
        this.gateways = List.copyOf(gateways);
    }
}
~~~

Spring cung cấp tất cả candidate tương thích. Có thể sắp xếp chúng bằng @Order hoặc Ordered nếu thứ tự xử lý có ý nghĩa.

### 6.2. Inject Map theo tên bean

~~~java
@Component
public class PaymentRouter {
    private final Map<String, PaymentGateway> gateways;

    public PaymentRouter(Map<String, PaymentGateway> gateways) {
        this.gateways = Map.copyOf(gateways);
    }

    public PaymentGateway gatewayFor(String beanName) {
        return gateways.get(beanName);
    }
}
~~~

Với Map<String, T>, key là tên bean và value là bean instance. Cách này hữu ích cho registry nội bộ, nhưng nếu key được dùng như mã nghiệp vụ công khai thì nên định nghĩa một registry có khóa domain rõ ràng thay vì buộc domain phụ thuộc bean name.

### 6.3. Inject ObjectProvider

ObjectProvider cho phép trì hoãn phân giải và kiểm tra số lượng candidate:

~~~java
@Component
public class OptionalPaymentFeature {
    private final ObjectProvider<PaymentGateway> gateways;

    public OptionalPaymentFeature(ObjectProvider<PaymentGateway> gateways) {
        this.gateways = gateways;
    }

    public void process(PaymentRequest request) {
        PaymentGateway gateway = gateways.getIfUnique();
        if (gateway != null) {
            gateway.charge(request);
        }
    }
}
~~~

ObjectProvider có các thao tác như getObject, getIfAvailable, getIfUnique và stream. getIfAvailable trả về null nếu không có bean, nhưng vẫn báo lỗi nếu có nhiều candidate mà không phân giải được một bean duy nhất. getIfUnique trả về bean nếu có candidate duy nhất theo quy tắc phân giải; nếu không có hoặc không xác định được candidate duy nhất, kết quả là null. Dùng API này khi sự tùy chọn là một phần của hợp đồng, không chỉ để che lỗi cấu hình bắt buộc.

### 6.4. Optional, @Nullable và required=false

Với dependency có thể vắng mặt, có thể biểu đạt rõ bằng Optional<T>, @Nullable hoặc ObjectProvider<T>. @Autowired(required = false) cũng tồn tại cho field hoặc method injection, nhưng có thể khiến object được tạo với trạng thái thiếu dependency khó nhận biết.

Nếu dependency thực sự bắt buộc, hãy để startup fail sớm. Nếu tùy chọn, hãy mô hình hóa rõ trạng thái vắng mặt và định nghĩa hành vi khi không có bean.

## 7. @Bean method và dependency resolution

Tham số của method @Bean cũng được Spring autowire:

~~~java
@Configuration
public class CheckoutConfiguration {
    @Bean
    CheckoutService checkoutService(
            @Qualifier("card") PaymentGateway gateway,
            OrderRepository orders) {
        return new CheckoutService(gateway, orders);
    }
}
~~~

Container giải quyết các tham số trước khi gọi method tạo bean. Vì vậy, qualifier và quy tắc phân giải áp dụng tương tự constructor injection.

### 7.1. Tránh tự gọi method @Bean như factory thông thường

Trong @Configuration class ở chế độ full configuration, Spring có thể proxy method @Bean để bảo đảm lời gọi giữa các method @Bean trả về bean do container quản lý. Với cấu hình lite như @Component có method @Bean, lời gọi Java trực tiếp giữa các method có thể tạo object mới theo ngữ nghĩa gọi method thông thường.

Nếu một bean cần bean khác, khai báo dependency qua tham số method @Bean sẽ rõ ràng hơn:

~~~java
@Bean
PaymentRouter paymentRouter(List<PaymentGateway> gateways) {
    return new PaymentRouter(gateways);
}
~~~

Điều này giữ dependency trong metadata mà container có thể kiểm tra và giải quyết.

## 8. Profile và điều kiện đăng ký bean

Nhiều ứng dụng chỉ muốn một implementation hoạt động trong một môi trường:

~~~java
@Configuration
@Profile("production")
class ProductionPaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway() {
        return new CardPaymentGateway();
    }
}
~~~

Một cấu hình khác có thể cung cấp implementation giả lập cho development hoặc test. Profile quyết định bean definition nào được đăng ký trong context đang chạy.

### 8.1. Profile không tự giải quyết xung đột

Nếu hai profile cùng active và cả hai đều đăng ký PaymentGateway mà consumer yêu cầu một bean, context vẫn có thể mơ hồ. Cần bảo đảm các profile loại trừ nhau, dùng qualifier, hoặc định nghĩa một primary có chủ đích.

### 8.2. Conditional bean

Spring Boot auto-configuration thường dùng các điều kiện như @ConditionalOnClass, @ConditionalOnMissingBean, @ConditionalOnProperty hoặc @ConditionalOnBean để đăng ký bean khi môi trường đáp ứng điều kiện.

~~~java
@Configuration
class OptionalClientConfiguration {
    @Bean
    @ConditionalOnProperty(
            prefix = "payments",
            name = "enabled",
            havingValue = "true")
    PaymentClient paymentClient() {
        return new PaymentClient();
    }
}
~~~

Nếu điều kiện không khớp, bean definition có thể không được đăng ký. Một consumer bắt buộc bean đó sẽ làm context thất bại nếu không có fallback hoặc điều kiện tương ứng.

### 8.3. Điều kiện phải nhất quán với consumer

Nếu PaymentClient chỉ được tạo khi payments.enabled=true, consumer phụ thuộc vào nó cũng phải được điều kiện hóa phù hợp hoặc nhận dependency tùy chọn. Nếu chỉ bean provider có điều kiện mà consumer luôn được tạo, lỗi NoSuchBeanDefinitionException là kết quả hợp lý.

## 9. Circular dependency là gì?

Một dependency graph nên có thể được sắp thứ tự để tạo bean. Vòng phụ thuộc xuất hiện khi một bean cần bean khác mà bean đó lại cần bean đầu tiên.

~~~mermaid
flowchart LR
    A["OrderService"] --> B["PaymentService"]
    B --> C["InventoryService"]
    C --> A
~~~

Ví dụ constructor cycle:

~~~java
@Service
public class OrderService {
    public OrderService(PaymentService paymentService) {
    }
}

@Service
public class PaymentService {
    public PaymentService(OrderService orderService) {
    }
}
~~~

Để tạo OrderService, Spring cần PaymentService. Để tạo PaymentService, Spring lại cần OrderService. Không bean nào có thể hoàn thành constructor trước khi bean kia tồn tại.

### 9.1. Constructor cycle không thể giải bằng tạo object từng phần

Constructor injection yêu cầu dependency có sẵn trước khi constructor hoàn tất. Với vòng constructor thuần túy, container không thể tạo một instance hoàn chỉnh nào để cung cấp cho instance còn lại. Spring thường báo BeanCurrentlyInCreationException và context startup thất bại.

### 9.2. Setter hoặc field cycle có thể được xử lý trong một số trường hợp

Với singleton, Spring Framework có cơ chế early reference cho phép một số vòng phụ thuộc qua property/setter injection được giải quyết bằng cách expose tham chiếu sớm trước khi bean hoàn tất khởi tạo.

Tuy nhiên, khả năng này phụ thuộc scope, cách tạo bean, proxy và phiên bản/cấu hình. Nó không phải bảo đảm chung cho mọi cycle. Bean prototype hoặc vòng liên quan factory phức tạp thường không thể được xử lý theo cách tương tự.

### 9.3. Spring Boot hiện đại mặc định từ chối circular references

Spring Boot từ phiên bản 2.6 mặc định không cho phép circular references trong ApplicationContext. Một số cấu hình có thể bật lại qua thuộc tính spring.main.allow-circular-references, nhưng đó chỉ nên là biện pháp chuyển tiếp có chủ đích khi đang tháo gỡ hệ thống cũ. Thiết kế mới nên loại bỏ vòng phụ thuộc.

## 10. Cách loại bỏ vòng phụ thuộc

Vòng phụ thuộc thường cho thấy trách nhiệm giữa các thành phần chưa được tách đúng hoặc một chiều điều khiển đang bị đảo ngược.

### 10.1. Trích xuất service điều phối

Giả sử OrderService cần PaymentService, còn PaymentService cần gọi OrderService để cập nhật trạng thái. Có thể tạo một service điều phối:

~~~mermaid
flowchart TD
    A["CheckoutCoordinator"] --> B["OrderService"]
    A --> C["PaymentService"]
    B --> D["OrderRepository"]
    C --> E["PaymentGateway"]
~~~

CheckoutCoordinator điều khiển workflow. OrderService quản lý đơn hàng; PaymentService thực hiện thanh toán. Hai service không cần gọi ngược nhau.

### 10.2. Dùng event để đảo chiều phụ thuộc

Nếu một thành phần chỉ cần thông báo sự kiện, nó có thể phát event thay vì gọi trực tiếp service đang phụ thuộc ngược:

~~~java
public record PaymentCompleted(String orderId) {
}

@Service
public class PaymentService {
    private final ApplicationEventPublisher events;

    public PaymentService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void complete(String orderId) {
        // Hoàn tất thao tác thanh toán.
        events.publishEvent(new PaymentCompleted(orderId));
    }
}

@Component
public class OrderPaymentListener {
    public void onPaymentCompleted(PaymentCompleted event) {
        // Cập nhật trạng thái đơn hàng.
    }
}
~~~

Trong ứng dụng thực tế, listener cần được đăng ký bằng @EventListener hoặc cơ chế listener phù hợp. Event nội bộ Spring thường chạy đồng bộ theo mặc định; nếu cần xử lý bất đồng bộ hoặc bền vững, phải thiết kế executor, transaction và delivery semantics riêng.

### 10.3. Dùng interface hướng vào abstraction

Nếu module A cần gọi một khả năng do module B cung cấp, hãy để A phụ thuộc interface ổn định. Implementation có thể nằm ở module tích hợp. Cách này giúp giảm phụ thuộc vòng giữa các module và giữ ranh giới kiến trúc rõ ràng.

### 10.4. ObjectProvider hoặc @Lazy chỉ trì hoãn điểm phân giải

ObjectProvider và @Lazy có thể trì hoãn việc lấy dependency:

~~~java
@Service
public class PaymentService {
    private final ObjectProvider<OrderService> orders;

    public PaymentService(ObjectProvider<OrderService> orders) {
        this.orders = orders;
    }
}
~~~

Điều này đôi khi giúp phá vòng khởi tạo vì dependency chỉ được yêu cầu khi method chạy. Nhưng đồ thị logic vẫn có vòng. Nếu hai service gọi nhau qua lại, ứng dụng vẫn có thể có recursion, coupling hoặc lỗi runtime. Hãy dùng như một quyết định lifecycle rõ ràng, không dùng để che giấu thiết kế vòng.

## 11. @Lazy và lifecycle của bean

@Lazy có thể đặt trên bean definition để trì hoãn khởi tạo hoặc trên injection point để tạo proxy lazy cho dependency.

~~~java
@Service
public class ReportService {
    private final HeavyAnalyticsService analytics;

    public ReportService(@Lazy HeavyAnalyticsService analytics) {
        this.analytics = analytics;
    }
}
~~~

Proxy cho phép ReportService được tạo mà chưa cần tạo HeavyAnalyticsService ngay tại thời điểm constructor chạy. Khi proxy được sử dụng, target mới được phân giải.

### 11.1. Lazy không phải công cụ sửa mọi cycle

Nếu method của hai bean gọi qua lại, proxy chỉ trì hoãn thời điểm truy cập. Vòng gọi vẫn tồn tại. Ngoài ra, lỗi thiếu bean hoặc mơ hồ có thể xuất hiện muộn hơn, tại lần truy cập đầu tiên thay vì startup.

### 11.2. Lazy thay đổi thời điểm phát hiện lỗi

Eager initialization thường làm lỗi cấu hình xuất hiện sớm khi ApplicationContext refresh. Lazy initialization có thể trì hoãn lỗi đến request đầu tiên chạm bean. Điều này ảnh hưởng khả năng phát hiện lỗi trong deploy và health check.

Chỉ dùng lazy khi lợi ích khởi tạo có ý nghĩa và có test kích hoạt bean đó trước khi phát hành.

## 12. Scope và circular dependency

Spring hỗ trợ nhiều scope như singleton, prototype và các scope theo web request/session khi môi trường phù hợp.

### 12.1. Singleton

Singleton là một instance cho mỗi bean definition trong một container. Cơ chế early reference có thể hỗ trợ một số setter/field cycle giữa singleton, nhưng proxy và post-processor có thể làm quá trình phức tạp.

### 12.2. Prototype

Prototype tạo instance mới mỗi lần container được yêu cầu tạo bean. Container không quản lý đầy đủ lifecycle sau khi trao object cho caller. Vòng phụ thuộc prototype thường không thể giải quyết bằng early singleton reference và có thể dẫn đến BeanCurrentlyInCreationException.

### 12.3. Scoped proxy

Một singleton có thể tham chiếu bean request-scoped thông qua scoped proxy. Proxy đại diện cho target của scope hiện tại. Đây là cơ chế lifecycle, không phải qualifier hay cách phân giải nhiều bean cùng kiểu.

Không nên suy luận rằng mọi proxy đều giải quyết circular dependency. Proxy scope, proxy AOP và lazy proxy phục vụ những mục đích khác nhau.

## 13. Các lỗi cấu hình thường gặp

Spring có nhiều exception khác nhau để mô tả lỗi phân giải và tạo bean.

| Lỗi | Ý nghĩa thường gặp |
|---|---|
| NoSuchBeanDefinitionException | Không tìm thấy bean phù hợp cho kiểu/qualifier yêu cầu |
| NoUniqueBeanDefinitionException | Có nhiều candidate nhưng không chọn được một bean duy nhất |
| UnsatisfiedDependencyException | Dependency của bean không thể được cung cấp; thường bọc nguyên nhân sâu hơn |
| BeanCreationException | Quá trình tạo hoặc khởi tạo bean thất bại |
| BeanCurrentlyInCreationException | Bean đang được tạo lại bị yêu cầu theo cách tạo vòng không giải quyết được |
| BeanDefinitionOverrideException | Có bean definition trùng tên trong trường hợp override không được phép |

Tên exception là dấu hiệu để khoanh vùng, nhưng nguyên nhân thực tế thường nằm ở phần deepest cause hoặc thông tin injection point trong stack trace.

### 13.1. NoSuchBeanDefinitionException

Ví dụ:

~~~text
No qualifying bean of type 'PaymentGateway' available
~~~

Kiểm tra:

- Bean có được component scan không?
- Configuration class có được import không?
- Profile hiện tại có loại bean đó không?
- Conditional annotation có khớp không?
- Kiểu bean có tương thích với injection point không?
- Qualifier có lọc hết các candidate không?

### 13.2. NoUniqueBeanDefinitionException

Ví dụ:

~~~text
expected single matching bean but found 2: cardGateway,bankGateway
~~~

Kiểm tra:

- Consumer có thực sự cần một implementation duy nhất không?
- Nếu cần một bean, qualifier hoặc primary nào thể hiện ý định?
- Nếu cần tất cả, có nên inject List hoặc Map không?
- Hai configuration class có cùng đăng ký một abstraction không?
- Profile hoặc auto-configuration nào đang cùng active?

Không nên sửa bằng cách đổi tên bean ngẫu nhiên. Tên khác nhau không làm mất ambiguity khi cả hai cùng thỏa kiểu.

### 13.3. UnsatisfiedDependencyException

Đây thường là exception bao ngoài, chỉ ra bean nào không thể được tạo vì dependency nào thất bại. Hãy đọc chuỗi Caused by để tìm lỗi gốc như thiếu bean, nhiều candidate, lỗi constructor hoặc exception trong factory method.

### 13.4. BeanCurrentlyInCreationException

Lỗi này thường gợi ý circular dependency hoặc một bean bị yêu cầu trong lúc chính nó chưa hoàn tất tạo. Kiểm tra chuỗi dependency trong thông báo, constructor và các method gọi container trong giai đoạn khởi tạo.

## 14. Đọc báo cáo điều kiện của Spring Boot

Auto-configuration có thể tạo hoặc bỏ qua bean dựa trên classpath, property, bean khác và profile. Khi một bean không xuất hiện, cần biết điều kiện nào đã không khớp.

Chạy ứng dụng với debug condition evaluation:

~~~shell
java -jar app.jar --debug
~~~

Spring Boot có thể in Condition Evaluation Report, cho biết auto-configuration nào match hoặc không match và lý do.

Với ứng dụng có Actuator và cấu hình endpoint phù hợp, endpoint conditions có thể cung cấp thêm thông tin về điều kiện auto-configuration. Cần giới hạn quyền truy cập endpoint chẩn đoán trong môi trường thật.

### 14.1. Kiểm tra component scan

Mặc định, @SpringBootApplication thường kích hoạt component scanning từ package của application class và các package con. Nếu implementation nằm ngoài vùng scan, bean không được đăng ký dù annotation đúng.

Có thể dùng @Import hoặc cấu hình scan có chủ đích. Tránh mở rộng scan toàn bộ classpath nếu điều đó khiến module vô tình đăng ký bean không liên quan.

### 14.2. Kiểm tra profile và property

Ghi lại profile active, property nguồn và condition report khi điều tra lỗi. Một cấu hình local có thể chạy được trong khi production thất bại vì thiếu property hoặc profile khác.

## 15. Kiểm thử phân giải bean

Kiểm thử nên xác nhận cả context khởi động và implementation được inject thực sự.

### 15.1. Test qualifier

~~~java
@SpringBootTest
class CheckoutServiceTest {
    @Autowired
    CheckoutService checkoutService;

    @Test
    void usesConfiguredGateway() {
        assertThat(checkoutService.gatewayType()).isEqualTo("card");
    }
}
~~~

Đây là ví dụ khái niệm; service cần expose hành vi hoặc test qua kết quả nghiệp vụ. Không nên kiểm tra private field chỉ để biết bean nào được inject nếu có thể kiểm tra hành vi công khai.

### 15.2. Test primary và nhiều candidate

Tạo test configuration có hai bean cùng interface, đánh dấu một bean @Primary, rồi xác nhận consumer đơn trị nhận đúng implementation. Thêm test cho List để xác nhận cả hai vẫn xuất hiện.

### 15.3. Test profile và condition

Với Spring Boot, ApplicationContextRunner hữu ích khi kiểm thử auto-configuration và điều kiện. Có thể chạy context với property khác nhau rồi xác nhận bean có hoặc không được đăng ký.

~~~java
new ApplicationContextRunner()
    .withUserConfiguration(OptionalClientConfiguration.class)
    .withPropertyValues("payments.enabled=true")
    .run(context -> {
        assertThat(context).hasSingleBean(PaymentClient.class);
    });
~~~

Test riêng trường hợp payments.enabled=false để xác nhận bean vắng mặt. Nếu consumer phụ thuộc bắt buộc, kiểm tra context thất bại theo thiết kế hoặc consumer cũng được điều kiện hóa.

### 15.4. Test circular dependency

Một context test nhỏ có thể xác nhận đồ thị không tạo cycle. Khi cần kiểm tra lỗi khởi tạo, nên tạo context riêng với cấu hình tối thiểu và assert exception cụ thể hoặc root cause; tránh để cycle nằm trong toàn bộ test suite khiến thông báo khó đọc.

## 16. Quy trình điều tra lỗi startup

Khi Spring ApplicationContext không khởi động:

1. Xác định bean đầu tiên được báo không tạo được.
2. Đọc injection point và kiểu dependency đang yêu cầu.
3. Tìm danh sách candidate và qualifier tương ứng.
4. Kiểm tra primary, tên bean, generic type và thứ tự collection nếu liên quan.
5. Kiểm tra profile, component scan và conditional configuration.
6. Đọc deepest cause thay vì chỉ nhìn exception ngoài cùng.
7. Nếu là cycle, vẽ lại đồ thị dependency và tìm đường đi quay về bean ban đầu.
8. Sửa cấu trúc hoặc hợp đồng bean, rồi thêm context test để ngăn tái phát.

~~~mermaid
flowchart TD
    A["ApplicationContext startup failed"] --> B["Đọc root cause và injection point"]
    B --> C{"Không có candidate?"}
    C -->|Có| D["Kiểm tra scan, import, profile, conditions"]
    C -->|Không| E{"Nhiều candidate?"}
    E -->|Có| F["Qualifier / Primary / collection"]
    E -->|Không| G{"Circular dependency?"}
    G -->|Có| H["Vẽ dependency graph và tách trách nhiệm"]
    G -->|Không| I["Kiểm tra constructor, factory method, post-processor"]
    D --> J["Thêm context test"]
    F --> J
    H --> J
    I --> J
~~~

## 17. Những nguyên tắc thiết kế hữu ích

- Khai báo dependency bắt buộc qua constructor.
- Dùng interface ở ranh giới module và adapter.
- Dùng qualifier khi consumer có vai trò cụ thể.
- Dùng primary cho lựa chọn mặc định có chủ đích.
- Dùng collection khi cần tất cả implementation.
- Dùng ObjectProvider hoặc Optional khi dependency thực sự tùy chọn.
- Dùng profile và condition nhất quán ở cả provider lẫn consumer.
- Giữ dependency graph không có chu trình.
- Không dùng @Lazy hoặc setter injection để che một cycle chưa được hiểu.
- Kiểm thử ApplicationContext với các tổ hợp profile/property quan trọng.
- Ghi log và báo cáo điều kiện đủ để chẩn đoán nhưng không tiết lộ secret.

## 18. Bài tập tự kiểm tra

### Bài 1: Hai implementation

Một interface NotificationSender có EmailSender và SmsSender. Hãy thiết kế consumer cần SMS bằng qualifier và consumer mặc định dùng email bằng primary.

### Bài 2: Tên bean và qualifier

Giải thích vì sao đổi tên class hoặc method @Bean không phải cách bền vững để giải quyết ambiguity. Khi nào nên dùng custom qualifier?

### Bài 3: Một bean hay tất cả bean?

Một hệ thống có nhiều PriceRule cùng interface và cần áp dụng tất cả rule theo thứ tự. Hãy chọn kiểu injection và cách khai báo thứ tự.

### Bài 4: Dependency tùy chọn

Một module có thể tích hợp MetricsExporter nếu bean tồn tại. Hãy so sánh Optional, ObjectProvider và @Autowired(required=false), rồi chọn một cách.

### Bài 5: Vòng constructor

OrderService cần PaymentService và PaymentService cần OrderService. Hãy vẽ dependency graph và đề xuất cách tách trách nhiệm hoặc dùng event.

### Bài 6: Conditional bean

PaymentClient chỉ được tạo khi payments.enabled=true nhưng CheckoutService luôn yêu cầu PaymentClient. Giải thích lỗi khi property false và đề xuất hai cách sửa.

### Bài 7: Phân tích startup failure

Với lỗi expected single matching bean but found 2, hãy liệt kê thông tin cần kiểm tra trước khi thay đổi cấu hình.

## 19. Ghi nhớ

Spring container phân giải dependency từ bean definitions và injection points. Khi nhiều bean cùng kiểu, hãy làm rõ consumer cần một bean mặc định, một vai trò cụ thể hay toàn bộ tập implementation. @Primary và @Qualifier phục vụ lựa chọn đơn trị; collection và ObjectProvider phục vụ các nhu cầu nhiều bean hoặc trì hoãn có chủ đích.

Circular dependency phản ánh đồ thị phụ thuộc có chu trình. Constructor cycle không thể hoàn tất bằng cách tạo object từng phần; setter/field cycle chỉ được hỗ trợ trong một số trường hợp singleton và không nên là nền tảng kiến trúc. Khi startup thất bại, đọc root cause, injection point, profile và condition report để xác định vì sao candidate thiếu, mơ hồ hoặc không thể tạo. Giữ đồ thị dependency có hướng rõ ràng và kiểm thử ApplicationContext để phát hiện lỗi cấu hình sớm.
