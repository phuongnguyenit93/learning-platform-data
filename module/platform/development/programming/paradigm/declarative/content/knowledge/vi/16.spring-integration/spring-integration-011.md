# Đối chiếu metadata với hành vi chạy thay vì chỉ nhìn annotation

Trong Spring, annotation và cấu hình khai báo thường mô tả vai trò của class, bean, method hoặc chính sách mà ứng dụng muốn áp dụng. Nhưng annotation xuất hiện trên mã nguồn chưa chứng minh rằng hành vi tương ứng đang hoạt động. Spring phải phát hiện metadata, chuyển nó thành định nghĩa bean hoặc quy tắc xử lý, tạo đối tượng, áp dụng các post-processor và đôi khi bọc đối tượng bằng proxy. Chỉ khi lời gọi đi qua đúng cơ chế đó, hành vi như transaction, cache hay async mới được kích hoạt.

Vì vậy, khi điều tra một ứng dụng Spring, cần đối chiếu ít nhất ba lớp:

1. **Metadata khai báo:** annotation, thuộc tính, profile và cấu hình ngoài.
2. **Cấu trúc runtime:** bean definition, bean instance, dependency và proxy/advisor.
3. **Hành vi quan sát được:** lời gọi có đi qua interceptor không, transaction có mở không, cache có được dùng không và kết quả có đúng không.

Bài viết tập trung vào cách đi từ metadata đến hành vi thực tế, đồng thời chỉ ra những trường hợp annotation có mặt nhưng Spring không áp dụng tác dụng mà lập trình viên mong đợi.

## 1. Annotation chỉ có ý nghĩa khi Spring có consumer

Một annotation Java chỉ là metadata. Spring Framework hoặc Spring Boot phải có thành phần đọc metadata và chuyển nó thành hành vi.

Ví dụ:

~~~java
@Service
public class OrderService {
    public void placeOrder() {
        // xử lý nghiệp vụ
    }
}
~~~

@Service tự nó không tạo object. Component scanning tìm class mang stereotype annotation phù hợp rồi đăng ký bean definition vào ApplicationContext. Container sau đó tạo bean theo definition và quản lý dependency, scope cùng lifecycle.

Tương tự:

| Metadata | Consumer trong Spring | Hành vi có thể được tạo ra |
|---|---|---|
| @Component, @Service, @Repository | Component scanner và container | Đăng ký bean |
| @Configuration, @Bean | Configuration class parser | Đăng ký bean definition từ method |
| @Autowired | Dependency injection infrastructure | Giải quyết và gán dependency |
| @Transactional | Transaction infrastructure và AOP proxy | Bao quanh lời gọi bằng transaction |
| @Async | Async infrastructure và proxy | Chuyển lời gọi sang executor |
| @Cacheable | Cache interceptor và CacheManager | Đọc/ghi cache quanh lời gọi |
| @Profile, @Conditional | Environment và condition evaluation | Chọn cấu hình/bean được đăng ký |

Nếu package không được scan, condition không thỏa hoặc infrastructure chưa được bật, metadata có thể tồn tại trên class nhưng không tạo ra bean hay interceptor tương ứng.

## 2. Từ metadata đến ApplicationContext

ApplicationContext không chỉ đọc annotation rồi lập tức gọi method. Trong quá trình khởi động, Spring xây dựng một mô hình bean và chuẩn bị các cơ chế quản lý object.

Một luồng khái quát:

~~~text
Application starts
       |
       v
Load configuration sources
       |
       v
Parse @Configuration / @ComponentScan / @Import
       |
       v
Register BeanDefinitions
       |
       v
Evaluate profiles and conditions
       |
       v
Run BeanFactoryPostProcessors
       |
       v
Instantiate beans and inject dependencies
       |
       v
Run BeanPostProcessors
       |
       v
Wrap selected beans with proxies if needed
       |
       v
ApplicationContext ready
~~~

Thứ tự chi tiết có nhiều nhánh và khác nhau giữa các loại cấu hình. Sơ đồ nhằm chỉ ra rằng metadata phải đi qua các giai đoạn xử lý trước khi trở thành bean hoặc hành vi runtime.

### BeanDefinition khác bean instance

BeanDefinition là mô tả mà container dùng để tạo và quản lý bean. Nó có thể chứa:

- Bean class hoặc factory method.
- Scope như singleton, prototype hoặc scope tùy chỉnh.
- Lazy initialization.
- Constructor arguments và property values.
- Depends-on relationships.
- Init method và destroy method.
- Primary, qualifiers và các metadata liên quan.

Bean instance là object thực tế được tạo từ definition. Một bean definition có thể tồn tại nhưng object chưa được khởi tạo nếu lazy; việc khởi tạo cũng có thể thất bại vì thiếu dependency hoặc lỗi constructor.

Khi debug, cần phân biệt:

| Câu hỏi | Nơi cần kiểm tra |
|---|---|
| Spring có nhận class này không? | Component scan và BeanDefinition |
| Bean được tạo bằng cách nào? | BeanDefinition, factory method và constructor |
| Bean đã được khởi tạo chưa? | ApplicationContext và lifecycle |
| Bean có bị bọc proxy không? | Runtime bean instance |
| Method có được interceptor không? | Proxy, advisors và đường gọi thực tế |

Chỉ tìm annotation trên source code không trả lời được các câu hỏi này.

## 3. Component scanning và cấu hình Java

Spring thường đăng ký bean từ component scanning, @Bean methods hoặc cơ chế import.

### Component scanning

~~~java
@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

@SpringBootApplication là annotation tổng hợp, kết hợp vai trò cấu hình, auto-configuration và component scanning. Theo mặc định, component scan thường bắt đầu từ package chứa application class và đi xuống các package con.

Một class nằm ngoài vùng scan có thể mang @Service nhưng không được đăng ký. Có thể khai báo vùng scan rõ ràng:

~~~java
@SpringBootApplication(
    scanBasePackages = {
        "com.example.shop",
        "com.example.shared"
    }
)
public class ShopApplication {
}
~~~

Khi điều tra một bean bị thiếu, kiểm tra package của application class, scanBasePackages, include/exclude filters và cấu hình import trước khi kết luận annotation không hoạt động.

### Đăng ký bean bằng @Bean

~~~java
@Configuration
public class PaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway() {
        return new HttpPaymentGateway();
    }
}
~~~

Ở đây Spring đọc method metadata và đăng ký một bean definition có factory method paymentGateway. Bean được tạo khi container cần instance theo scope và lifecycle tương ứng.

Có thể inject dependency qua tham số method:

~~~java
@Bean
PaymentService paymentService(
        PaymentGateway gateway,
        AuditService auditService) {
    return new PaymentService(gateway, auditService);
}
~~~

Cách này thể hiện dependency ngay trong chữ ký factory method và giúp container giải quyết dependency theo bean graph.

### Full configuration và lite configuration

Với @Configuration mặc định, Spring có thể dùng CGLIB enhancement để xử lý lời gọi giữa các @Bean methods nhằm bảo đảm việc lấy bean thông qua container. Nhưng nếu cấu hình dùng:

~~~java
@Configuration(proxyBeanMethods = false)
public class LiteConfiguration {
    @Bean
    Engine engine() {
        return new Engine();
    }

    @Bean
    Vehicle vehicle() {
        return new Vehicle(engine());
    }
}
~~~

thì lời gọi trực tiếp engine() bên trong vehicle() là lời gọi Java thông thường. Nó có thể tạo một Engine mới thay vì lấy singleton bean từ container. Nên inject qua tham số:

~~~java
@Bean
Vehicle vehicle(Engine engine) {
    return new Vehicle(engine);
}
~~~

Đây là ví dụ rõ ràng về khác biệt giữa metadata khai báo và hành vi chạy: cùng có @Bean, nhưng chế độ proxyBeanMethods quyết định cách lời gọi giữa các factory method được xử lý.

## 4. BeanFactoryPostProcessor và BeanPostProcessor

Hai loại post-processor có vai trò khác nhau và thường là nơi Spring infrastructure biến metadata thành hành vi.

### BeanFactoryPostProcessor

BeanFactoryPostProcessor làm việc với metadata bean trước khi các bean ứng dụng được khởi tạo hàng loạt. Nó có thể đọc hoặc thay đổi BeanDefinition.

BeanDefinitionRegistryPostProcessor là biến thể có thể đăng ký thêm BeanDefinition. Các cơ chế cấu hình annotation của Spring sử dụng giai đoạn này để phân tích cấu hình và đăng ký bean.

Ví dụ, ConfigurationClassPostProcessor xử lý cấu hình Java, @ComponentScan, @Import và @Bean methods để bổ sung định nghĩa bean.

### BeanPostProcessor

BeanPostProcessor làm việc với object trong quá trình tạo bean, trước và sau initialization callback. Nó có thể kiểm tra, bổ sung hoặc trả về object được bọc.

Các infrastructure component của Spring dùng cơ chế này để tạo proxy cho bean cần AOP, transaction, async hoặc các tính năng khác.

### Vì sao phân biệt hai loại?

| Thành phần | Đối tượng tác động chính | Thời điểm |
|---|---|---|
| BeanFactoryPostProcessor | BeanDefinition và BeanFactory metadata | Trước khi khởi tạo bean ứng dụng |
| BeanDefinitionRegistryPostProcessor | Registry các BeanDefinition | Giai đoạn đăng ký định nghĩa |
| BeanPostProcessor | Bean instance | Trong quá trình khởi tạo bean |

Nếu một bean definition có vẻ đúng nhưng instance cuối cùng có hành vi khác, cần xem các BeanPostProcessor và proxy creator đã tác động lên object như thế nào.

## 5. Điều kiện cấu hình: annotation có thể bị bỏ qua có chủ đích

Spring Boot auto-configuration dùng condition để chỉ đăng ký cấu hình khi môi trường phù hợp.

Ví dụ:

~~~java
@Configuration
@ConditionalOnProperty(
    prefix = "payment",
    name = "enabled",
    havingValue = "true"
)
public class PaymentAutoConfiguration {
    @Bean
    PaymentGateway paymentGateway() {
        return new HttpPaymentGateway();
    }
}
~~~

Nếu property payment.enabled không có giá trị true theo điều kiện đã khai báo, cấu hình không được áp dụng. Class và annotation vẫn có trong bytecode, nhưng bean có thể không xuất hiện trong context.

Một số condition thường gặp:

- @ConditionalOnClass: chỉ áp dụng khi class cần thiết có trên classpath.
- @ConditionalOnMissingBean: chỉ đăng ký cấu hình nếu chưa có bean phù hợp.
- @ConditionalOnBean: yêu cầu một bean khác đã được đăng ký.
- @ConditionalOnProperty: phụ thuộc property trong Environment.
- @Profile: chỉ áp dụng trong profile đang hoạt động.

### Auto-configuration có thể back off

Nhiều auto-configuration được thiết kế để lùi lại khi ứng dụng đã cung cấp bean tùy chỉnh. Ví dụ, @ConditionalOnMissingBean cho phép ứng dụng thay thế implementation mặc định.

Do đó, việc không thấy bean mặc định không nhất thiết là lỗi. Có thể một bean do ứng dụng đăng ký đã làm condition không còn thỏa.

### Thứ tự cấu hình có ý nghĩa

Một số condition phụ thuộc vào bean definitions đã được đăng ký ở thời điểm đánh giá. Auto-configuration có thể khai báo thứ tự trước/sau để kiểm soát quan hệ đó. Nếu custom configuration đăng ký bean muộn hoặc không đúng pha, kết quả condition có thể khác mong đợi.

Không nên dựa vào thứ tự file hoặc thứ tự annotation trong source. Hãy dùng các cơ chế ordering/import được Spring hỗ trợ và kiểm tra condition evaluation report.

## 6. @Transactional: metadata chỉ có tác dụng qua transaction infrastructure

Ví dụ:

~~~java
@Service
public class OrderService {
    @Transactional
    public void placeOrder(Order order) {
        orderRepository.save(order);
        inventoryService.reserve(order);
    }
}
~~~

@Transactional mô tả transaction attribute. Spring transaction infrastructure đọc metadata và tạo advisor/interceptor để bao quanh lời gọi phù hợp. Interceptor phối hợp với PlatformTransactionManager hoặc ReactiveTransactionManager tương ứng.

Một lời gọi qua proxy có thể đi theo luồng:

~~~text
Caller
  |
  v
Spring AOP proxy
  |
  v
Transaction interceptor
  |
  +--> Begin/join transaction
  |
  v
OrderService method
  |
  v
Commit or rollback according to outcome
~~~

Method body không tự gọi begin/commit. Transaction interceptor xử lý phần đó dựa trên metadata và transaction manager.

### Những điều kiện cần kiểm tra

- Transaction management đã được bật hoặc auto-configured chưa?
- Có transaction manager phù hợp trong context không?
- Bean có được tạo và quản lý bởi Spring không?
- Lời gọi có đi qua proxy không?
- Method có nằm trong phạm vi proxy/advisor hỗ trợ không?
- Có exception nào bị bắt và nuốt trước khi interceptor quan sát được không?
- Rollback rule có phù hợp với loại exception không?

### Self-invocation

~~~java
public void processBatch() {
    saveOne(); // gọi trực tiếp trên this
}

@Transactional
public void saveOne() {
    // ghi dữ liệu
}
~~~

Trong proxy-based AOP, lời gọi saveOne() từ processBatch() đi trực tiếp trên object hiện tại, không đi qua proxy. Vì vậy, @Transactional trên saveOne() thường không được kích hoạt cho self-invocation.

Giải pháp thường dùng là đặt ranh giới transaction ở method được gọi qua bean proxy, tách method sang một bean khác hoặc dùng thiết kế transaction tường minh phù hợp. Không nên tự inject proxy của chính mình chỉ để che giấu một ranh giới nghiệp vụ chưa rõ.

### Rollback rule mặc định

Với khai báo transaction thông thường, Spring mặc định rollback cho unchecked exception (RuntimeException) và Error; checked exception không tự động kích hoạt rollback theo quy tắc mặc định. Có thể khai báo rõ:

~~~java
@Transactional(rollbackFor = IOException.class)
public void importOrders() throws IOException {
    // ...
}
~~~

Hãy kiểm thử cả trường hợp thành công, unchecked exception và checked exception. Đừng suy luận rằng mọi exception đều rollback chỉ vì method có @Transactional.

## 7. Proxy type và giới hạn lời gọi

Spring AOP thường dùng một trong hai kiểu proxy:

- JDK dynamic proxy triển khai các interface của target.
- Class-based proxy dùng subclassing, thường thông qua CGLIB.

Kiểu proxy ảnh hưởng cách method có thể được intercept:

| Trường hợp | Điều cần chú ý |
|---|---|
| JDK proxy | Caller thường tương tác qua interface được proxy triển khai |
| Class-based proxy | Không thể subclass final class; final method không thể override để intercept |
| Private method | Không phải điểm join point có thể được proxy subclass override |
| Self-invocation | Không đi qua proxy trong proxy mode thông thường |
| Object tự tạo bằng new | Không được container quản lý, không có Spring proxy |

Đừng chỉ nhìn annotation trên class target. Hãy kiểm tra object mà caller thực sự nhận được có phải proxy không và method có đi qua proxy đó không.

Có thể kiểm tra:

~~~java
Object bean = applicationContext.getBean("orderService");

System.out.println(AopUtils.isAopProxy(bean));
System.out.println(AopUtils.isJdkDynamicProxy(bean));
System.out.println(AopUtils.isCglibProxy(bean));
~~~

Nếu bean là Advised, có thể xem danh sách advisor được áp dụng:

~~~java
if (bean instanceof Advised advised) {
    for (Advisor advisor : advised.getAdvisors()) {
        System.out.println(advisor);
    }
}
~~~

Đây là công cụ chẩn đoán. Không nên viết logic nghiệp vụ phụ thuộc vào việc bean có phải proxy hay không.

## 8. @Async: method được đánh dấu chưa chắc chạy trên thread khác

Ví dụ:

~~~java
@Configuration
@EnableAsync
public class AsyncConfiguration {
}

@Service
public class NotificationService {
    @Async
    public CompletableFuture<Void> sendNotification(String recipient) {
        notificationClient.send(recipient);
        return CompletableFuture.completedFuture(null);
    }
}
~~~

@EnableAsync đăng ký infrastructure cần thiết để xử lý @Async. Khi lời gọi đi qua proxy, interceptor chuyển công việc sang TaskExecutor được cấu hình hoặc executor mặc định phù hợp.

### Các nguyên nhân khiến @Async không có tác dụng

- Chưa bật async processing.
- Bean không do Spring quản lý.
- Lời gọi là self-invocation.
- Method được gọi qua đường không đi qua proxy.
- Executor bị cấu hình sai hoặc từ chối task.
- Caller hiểu sai kiểu trả về và thời điểm hoàn tất.

Với method trả về void, exception phát sinh trong tác vụ không được truyền trực tiếp về caller như lời gọi đồng bộ; cần cấu hình xử lý exception cho async method. Với Future/CompletableFuture, caller có thể quan sát kết quả hoặc lỗi qua future.

Async không tự bảo đảm công việc được lưu bền vững. Nếu process dừng, task trong memory executor có thể mất. Công việc cần bảo đảm giao nhận nên dùng queue hoặc cơ chế job persistence phù hợp.

## 9. @Cacheable: phải kiểm tra cả proxy lẫn cache backend

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
}

@Service
public class CatalogService {
    @Cacheable(cacheNames = "products", key = "#p0")
    public Product findProduct(String productId) {
        return productRepository.findById(productId);
    }
}
~~~

Spring Cache abstraction đọc metadata @Cacheable và tạo interceptor quanh method. Interceptor dùng CacheManager để tìm cache, tạo key, đọc giá trị hoặc gọi method rồi lưu kết quả.

Ví dụ dùng #p0 để tham chiếu tham số đầu tiên mà không phụ thuộc việc tên tham số productId có được giữ trong bytecode hay không. Nếu dùng #productId, cần bảo đảm metadata tên tham số được compiler lưu hoặc Spring có thể khám phá tên đó.

Một annotation hiện diện nhưng cache không hoạt động có thể do:

- Chưa bật caching.
- Bean không được quản lý hoặc không qua proxy.
- CacheManager không có cache tương ứng hoặc cấu hình sai.
- Key expression không đúng với tham số.
- Cache bị vô hiệu hóa bởi condition/unless.
- Method được gọi nội bộ.
- Method có side effect nhưng bị cache như một phép đọc thuần.

Cache phù hợp với kết quả có thể tái sử dụng theo key và có chính sách invalidation rõ. Không nên cache method thay đổi trạng thái chỉ vì muốn tăng tốc.

## 10. Nhiều annotation trên cùng method: thứ tự advice là một phần hành vi

Một method có thể đồng thời mang @Transactional, @Async, @Cacheable hoặc annotation tùy chỉnh. Khi đó, không thể suy ra thứ tự xử lý bằng thứ tự các annotation được viết trong source.

Spring AOP xây dựng advisor/interceptor chain. Thứ tự phụ thuộc cấu hình order/Ordered, loại advisor và cơ chế framework sử dụng.

Ví dụ, kết hợp async và transaction có thể tạo khác biệt lớn:

- Nếu transaction bao quanh việc submit task, transaction có thể kết thúc trước khi công việc ở thread khác thực hiện.
- Nếu transaction được mở trong thread thực thi async, đó là transaction khác với transaction của caller.
- Thread-bound transaction không tự truyền sang thread mới.

Vì vậy, cần quyết định transaction thuộc về thao tác submit hay phần công việc thực sự chạy nền. Có thể đặt một bean worker riêng với @Transactional để transaction được mở trong thread thực thi.

Với nhiều advisor, hãy:

1. Xác định các interceptor thực sự được đăng ký.
2. Xác định thứ tự chain từ runtime proxy.
3. Viết integration test kiểm tra transaction, thread và side effect.
4. Tránh kết hợp annotation nếu không thể giải thích rõ thứ tự và ranh giới lỗi.

## 11. Metadata của annotation tổng hợp và quy tắc tìm kiếm

Spring hỗ trợ meta-annotation và composed annotation. Ví dụ @RestController kết hợp vai trò controller với response body semantics; @SpringBootApplication kết hợp các annotation cấu hình quan trọng.

Có thể định nghĩa annotation riêng:

~~~java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Service
public @interface DomainService {
}
~~~

Một class mang @DomainService có thể được component scanner nhận diện như stereotype service nhờ meta-annotation.

Spring cũng có hệ thống merged annotation để xử lý meta-annotation, thuộc tính alias và các quy tắc tìm metadata trong hierarchy. Điều này mạnh hơn việc gọi trực tiếp getAnnotation trên một class rồi tự kết luận toàn bộ metadata.

Khi debug custom annotation, cần xác minh:

- Annotation có được đặt trên annotation type bằng đúng target không?
- Consumer của Spring có hỗ trợ meta-annotation ở vị trí đó không?
- Có thuộc tính @AliasFor cần ánh xạ không?
- Metadata trên class, superclass, interface hoặc method được ưu tiên ra sao?
- Có nhiều khai báo xung đột không?

Đừng mặc định mọi annotation đều được kế thừa giống @Inherited của Java. Quy tắc tìm metadata tổng hợp của Spring là một hợp đồng riêng của framework.

## 12. Cấu hình ngoài và annotation là hai nguồn metadata khác nhau

Annotation thường chứa metadata tĩnh gắn với code. Cấu hình ngoài cung cấp giá trị có thể thay đổi theo môi trường hoặc lúc triển khai.

Ví dụ:

~~~java
@ConfigurationProperties(prefix = "payment")
public class PaymentProperties {
    private boolean enabled;
    private Duration timeout = Duration.ofSeconds(3);

    // getters and setters
}
~~~

Để Spring Boot đăng ký class này, cần bật component scan cấu hình properties bằng @ConfigurationPropertiesScan hoặc đăng ký tường minh qua @EnableConfigurationProperties(PaymentProperties.class). Chỉ đặt @ConfigurationProperties trên class không đồng nghĩa mọi package đều được tự động quét.

~~~yaml
payment:
  enabled: true
  timeout: 2s
~~~

@ConfigurationProperties mô tả cách bind dữ liệu từ Environment vào object có kiểu. Giá trị enabled và timeout đến từ cấu hình bên ngoài, không được cố định bởi annotation.

@ConditionalOnProperty cũng dùng Environment để quyết định có đăng ký cấu hình hay không. Khi debug, cần xem:

- Property đến từ file, environment variable, command-line hay nguồn khác?
- Profile nào đang active?
- Có nguồn override giá trị không?
- Giá trị hiệu lực sau binding là gì?
- Condition đã đánh giá property theo quy tắc nào?

Không nên in toàn bộ Environment hoặc configuration properties vào log vì có thể chứa secret. Dùng endpoint/tool chẩn đoán đã được bảo vệ và chỉ hiển thị thông tin không nhạy cảm.

## 13. Cách kiểm tra ApplicationContext và BeanDefinition

Khi bean không xuất hiện như mong đợi, có thể kiểm tra context trong test hoặc diagnostic code:

~~~java
ConfigurableApplicationContext context =
    (ConfigurableApplicationContext) applicationContext;
ConfigurableListableBeanFactory beanFactory =
    context.getBeanFactory();

String[] names = beanFactory.getBeanDefinitionNames();

for (String name : names) {
    BeanDefinition definition =
        beanFactory.getBeanDefinition(name);

    System.out.println(
        name + " -> " + definition.getBeanClassName()
    );
}
~~~

Không phải BeanDefinition nào cũng có beanClassName trực tiếp; factory method hoặc supplier có thể được dùng. Khi cần, kiểm tra thêm:

- getFactoryBeanName()
- getFactoryMethodName()
- getScope()
- isLazyInit()
- getResourceDescription()
- getRole()

Để biết bean instance thực tế:

~~~java
Object bean = applicationContext.getBean("paymentGateway");
System.out.println(bean.getClass().getName());
~~~

Class của instance có thể là proxy class hoặc wrapper thay vì implementation class ban đầu. Đó là lý do phải kiểm tra cả definition và instance.

## 14. Công cụ quan sát Spring Boot khi chạy

Spring Boot cung cấp nhiều cách xem cấu hình và bean đã được đăng ký.

### Condition evaluation report

Khởi động ứng dụng với tùy chọn debug phù hợp có thể hiển thị báo cáo auto-configuration condition. Báo cáo cho biết cấu hình nào match, cấu hình nào không match và điều kiện nào khiến cấu hình bị bỏ qua.

Đây là điểm bắt đầu tốt khi bean từ auto-configuration không xuất hiện.

### Spring Boot Actuator

Nếu ứng dụng đã thêm Actuator, cấu hình expose và bảo vệ endpoint phù hợp, một số endpoint có thể hỗ trợ:

| Endpoint | Dữ liệu chẩn đoán |
|---|---|
| /actuator/beans | Bean được đăng ký trong context |
| /actuator/conditions | Kết quả condition evaluation |
| /actuator/mappings | Request mappings |
| /actuator/configprops | Configuration properties đã bind |
| /actuator/env | Environment properties và nguồn |

Các endpoint này có thể tiết lộ tên bean, cấu hình nội bộ hoặc dữ liệu nhạy cảm. Không mở công khai tùy tiện; chỉ expose cần thiết và áp dụng xác thực, phân quyền cùng masking phù hợp.

### Logging

Khi cần truy vết sâu hơn, có thể bật log có chọn lọc cho các package Spring liên quan:

- org.springframework.context.annotation
- org.springframework.beans.factory.support
- org.springframework.aop
- org.springframework.transaction
- org.springframework.cache
- org.springframework.scheduling

Không nên bật TRACE cho toàn bộ Spring trong production lâu dài. Log quá nhiều làm tăng chi phí và che khuất thông tin cần tìm.

## 15. Kiểm thử metadata và hành vi runtime

Một unit test chỉ khẳng định annotation tồn tại chưa đủ. Cần kiểm tra rằng ApplicationContext thực sự tạo đúng bean, proxy và hành vi.

### Context test

Với cấu hình auto-configuration, ApplicationContextRunner giúp kiểm tra context nhỏ, property và classpath condition mà không cần khởi động toàn bộ ứng dụng.

~~~java
new ApplicationContextRunner()
    .withUserConfiguration(PaymentAutoConfiguration.class)
    .withPropertyValues("payment.enabled=true")
    .run(context -> {
        assertThat(context)
            .hasSingleBean(PaymentGateway.class);
    });
~~~

Nên có trường hợp property tắt hoặc thiếu để xác nhận bean không được đăng ký.

### Proxy test

~~~java
@SpringBootTest
class OrderServiceIntegrationTest {
    @Autowired
    OrderService orderService;

    @Test
    void serviceIsManagedAndProxiedWhenRequired() {
        assertThat(AopUtils.isAopProxy(orderService)).isTrue();
    }
}
~~~

Test này chỉ phù hợp khi OrderService thực sự cần một advisor tạo proxy. Không nên khẳng định mọi service đều phải là proxy.

### Transaction behavior test

Có thể kiểm tra trạng thái transaction bên trong method:

~~~java
boolean transactionActive =
    TransactionSynchronizationManager
        .isActualTransactionActive();
~~~

Hãy gọi method qua bean được inject từ context và kiểm tra cả đường gọi thành công, exception và self-invocation nếu kiến trúc có trường hợp đó. Test không nên chỉ gọi new OrderService() vì object tự tạo không đi qua Spring proxy.

### Async và cache test

- Với @Async, xác nhận thread thực thi khác thread caller khi đó là yêu cầu; kiểm tra lỗi qua Future hoặc AsyncUncaughtExceptionHandler.
- Với @Cacheable, xác nhận lần gọi tiếp theo trả từ cache, key đúng và cache invalidation hoạt động.
- Với nhiều advisor, xác nhận thứ tự và transaction boundary qua kết quả có thể quan sát, không chỉ dựa vào class proxy.

## 16. Quy trình truy tìm từ annotation đến hành vi

Khi một annotation không tạo ra tác dụng như mong đợi, hãy đi theo thứ tự:

1. Xác định annotation thuộc Java, Spring Framework, Spring Boot hay thư viện khác.
2. Đọc định nghĩa, target, retention, thuộc tính và meta-annotation.
3. Tìm consumer: scanner, configuration parser, condition, post-processor, advisor hoặc interceptor.
4. Kiểm tra class có nằm trong component scan/import không.
5. Kiểm tra profile, property và condition evaluation.
6. Xác nhận BeanDefinition đã được đăng ký và xem nguồn/factory method.
7. Xác nhận bean instance đã được tạo và inject đúng dependency.
8. Kiểm tra bean có proxy không và advisor chain gồm những gì.
9. Xác nhận lời gọi thực tế có đi qua proxy hay bị self-invocation.
10. Kiểm tra executor, transaction manager, cache manager hoặc hạ tầng mà interceptor cần.
11. Quan sát side effect và kết quả cuối bằng integration test.
12. Ghi lại điều kiện kích hoạt và giới hạn của hành vi để người sau có thể tái hiện.

Quy trình này giúp tách bốn nhóm lỗi:

- Metadata không được phát hiện.
- Metadata được phát hiện nhưng condition không thỏa.
- Bean được tạo nhưng infrastructure/proxy không được áp dụng.
- Proxy tồn tại nhưng đường gọi hoặc runtime dependency không kích hoạt hành vi như mong muốn.

## 17. Nguyên tắc thiết kế để metadata không che khuất hành vi

- Dùng annotation cho ý định ngắn, ổn định và có consumer rõ ràng.
- Đặt cấu hình thay đổi theo môi trường trong configuration properties hoặc nguồn cấu hình phù hợp.
- Tránh tạo nhiều composed annotation lồng nhau nếu tên không thể hiện tác động.
- Công bố điều kiện đăng ký bean và điều kiện áp dụng interceptor.
- Thiết kế ranh giới bean để lời gọi cần AOP thực sự đi qua proxy.
- Không giả định thứ tự annotation là thứ tự advice.
- Đưa logic quan trọng về transaction, async và cache vào integration test.
- Cung cấp cách quan sát bean definition, proxy và condition report.
- Bảo vệ endpoint chẩn đoán và không log secret.
- Ghi rõ khác biệt giữa metadata được khai báo và hành vi đã xác minh trong runtime.

## Kết luận

Trong Spring, annotation chỉ mô tả metadata; container và infrastructure mới quyết định nó trở thành bean, proxy hay interceptor như thế nào. Cần theo dõi toàn bộ đường đi từ component scanning và configuration parsing, qua BeanDefinition, condition evaluation, post-processor, bean instance và proxy đến lời gọi thực tế. @Transactional, @Async và @Cacheable đều phụ thuộc vào hạ tầng và đường gọi phù hợp; self-invocation, bean tự tạo bằng new, condition không thỏa hoặc thiếu manager/executor có thể khiến annotation không tạo hành vi mong đợi. Hãy kiểm tra cả metadata lẫn runtime object, dùng condition report, Actuator, logging và integration test để xác nhận hành vi. Khi có thể truy từ khai báo đến consumer và kết quả quan sát được, Spring integration giữ được lợi ích khai báo mà không biến framework thành một hộp đen khó debug.
