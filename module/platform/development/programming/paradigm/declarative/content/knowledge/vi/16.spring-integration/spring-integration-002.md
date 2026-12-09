# Dependency injection: mô tả phụ thuộc và cách container dựng đồ thị đối tượng

Một ứng dụng Spring thường gồm nhiều đối tượng cộng tác với nhau: controller nhận request, service xử lý nghiệp vụ, repository truy cập dữ liệu và client gọi dịch vụ bên ngoài. Nếu mỗi lớp tự tạo các đối tượng mà nó cần bằng từ khóa new, mã nguồn phải biết cách khởi tạo, cấu hình và kết nối toàn bộ các thành phần. Khi cách tạo một dependency thay đổi, nhiều lớp có thể phải sửa theo.

Dependency Injection (DI) giải quyết vấn đề này bằng cách để một thành phần bên ngoài cung cấp các dependency cho đối tượng. Trong Spring, thành phần đó là **IoC container**, thường được truy cập qua ApplicationContext. Nhà phát triển khai báo những đối tượng nào được container quản lý và chúng cần những dependency nào; Spring đọc các bean definition, giải quyết phụ thuộc và tạo đồ thị đối tượng.

Đây là một ví dụ của lập trình khai báo: lớp mô tả những gì nó cần qua constructor hoặc cấu hình bean, còn container chịu trách nhiệm tìm và cung cấp đối tượng phù hợp. Lớp nghiệp vụ tập trung vào công việc của nó thay vì tự điều phối toàn bộ quá trình tạo đối tượng.

## 1. Từ tự tạo đối tượng đến dependency injection

Giả sử một dịch vụ đặt hàng cần repository để đọc đơn hàng và payment gateway để thanh toán.

Với cách tự tạo dependency:

~~~java
public class OrderService {
    private final OrderRepository repository;
    private final PaymentGateway paymentGateway;

    public OrderService() {
        this.repository = new JdbcOrderRepository();
        this.paymentGateway = new HttpPaymentGateway();
    }
}
~~~

Lớp OrderService quyết định implementation cụ thể. Điều đó tạo ra một số ràng buộc:

- Khó thay JdbcOrderRepository bằng implementation dùng bộ nhớ khi kiểm thử.
- Khó chọn payment gateway khác theo môi trường.
- Lớp nghiệp vụ phải biết cách tạo và cấu hình client HTTP.
- Việc quản lý tài nguyên, cấu hình và vòng đời bị phân tán.

Với DI qua constructor:

~~~java
public class OrderService {
    private final OrderRepository repository;
    private final PaymentGateway paymentGateway;

    public OrderService(
            OrderRepository repository,
            PaymentGateway paymentGateway) {
        this.repository = repository;
        this.paymentGateway = paymentGateway;
    }
}
~~~

OrderService chỉ khai báo hai dependency mà nó cần. Một thành phần khác tạo đối tượng phù hợp và truyền chúng vào constructor.

Trong ứng dụng Spring, container có thể thực hiện việc này tự động khi OrderService được đăng ký như một bean và các dependency cũng được đăng ký.

## 2. IoC và DI có quan hệ gì?

**Inversion of Control (IoC)** là nguyên tắc chuyển quyền điều khiển một phần vòng đời hoặc luồng tích hợp từ lớp ứng dụng sang một framework hoặc container.

**Dependency Injection** là một kỹ thuật triển khai IoC: đối tượng nhận dependency từ bên ngoài thay vì tự tìm hoặc tự tạo dependency đó.

Có thể phân biệt:

| Khái niệm | Trả lời câu hỏi |
|---|---|
| IoC | Ai kiểm soát việc tạo, kết nối hoặc gọi các thành phần? |
| DI | Dependency được cung cấp cho một đối tượng bằng cách nào? |
| IoC container | Thành phần nào quản lý bean definition, tạo bean và kết nối dependency? |
| Bean | Đối tượng được Spring container khởi tạo và quản lý theo cấu hình của ứng dụng |

DI không phải là một loại container riêng. Nó là cách container cung cấp các dependency cho bean.

Spring cũng áp dụng IoC ở những điểm khác, chẳng hạn framework gọi controller khi có HTTP request, gọi callback theo vòng đời hoặc điều phối transaction thông qua proxy. DI là một phần quan trọng của mô hình đó.

## 3. Bean và ApplicationContext

Trong Spring, **bean** là đối tượng được IoC container khởi tạo, cấu hình và quản lý. ApplicationContext là một loại IoC container cung cấp thêm các khả năng như quản lý tài nguyên, event và tích hợp quốc tế hóa.

Một ứng dụng có thể khai báo bean bằng:

- Component scanning với các stereotype annotation.
- Các phương thức được đánh dấu @Bean trong lớp @Configuration.
- Cấu hình XML trong các ứng dụng hoặc module cũ.
- Cấu hình được import hoặc đăng ký bởi framework và thư viện.
- Auto-configuration trong Spring Boot.

Spring xây dựng bean từ các định nghĩa này. Một đối tượng được tạo bằng new trong mã ứng dụng không tự động trở thành bean; container không tự biết đến đối tượng đó trừ khi nó được đăng ký hoặc đưa vào quản lý bằng cơ chế phù hợp.

### 3.1. Component scanning

Các annotation thường dùng:

| Annotation | Vai trò thường gặp |
|---|---|
| @Component | Thành phần Spring tổng quát |
| @Service | Thành phần xử lý nghiệp vụ |
| @Repository | Thành phần truy cập dữ liệu |
| @Controller | Controller MVC |
| @RestController | Controller trả response theo kiểu REST |
| @Configuration | Lớp khai báo bean bằng các phương thức @Bean |

Ví dụ:

~~~java
import org.springframework.stereotype.Repository;
import org.springframework.stereotype.Service;

@Repository
class JdbcOrderRepository implements OrderRepository {
    // Cài đặt thao tác dữ liệu.
}

@Service
class OrderService {
    private final OrderRepository repository;
    private final PaymentGateway paymentGateway;

    OrderService(
            OrderRepository repository,
            PaymentGateway paymentGateway) {
        this.repository = repository;
        this.paymentGateway = paymentGateway;
    }
}
~~~

Khi component scan phát hiện các lớp phù hợp, Spring đăng ký bean definition cho chúng. Khi container tạo OrderService, nó tìm bean phù hợp với hai tham số constructor và truyền các đối tượng đó vào.

Spring Boot thường đặt lớp có @SpringBootApplication ở package gốc. Component scanning mặc định quét package đó và các package con. Nếu component nằm ngoài vùng quét, cần cấu hình scan hoặc đăng ký bean theo cách khác.

### 3.2. Stereotype giúp thể hiện vai trò

@Service và @Repository đều là stereotype dựa trên @Component. Chúng giúp người đọc nhận ra trách nhiệm của lớp và cho phép Spring áp dụng một số hành vi tích hợp phù hợp.

Ví dụ, @Repository còn có thể tham gia cơ chế chuyển đổi một số exception truy cập dữ liệu sang hệ exception nhất quán của Spring khi có persistence exception translation được cấu hình.

Không nên gắn annotation chỉ để làm cho lớp được quét. Hãy chọn stereotype phản ánh đúng trách nhiệm của thành phần.

## 4. Constructor injection

Constructor injection là cách truyền dependency qua tham số constructor:

~~~java
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    private final OrderRepository orderRepository;
    private final PaymentGateway paymentGateway;

    public CheckoutService(
            OrderRepository orderRepository,
            PaymentGateway paymentGateway) {
        this.orderRepository = orderRepository;
        this.paymentGateway = paymentGateway;
    }
}
~~~

Nếu bean chỉ có một constructor, Spring có thể sử dụng constructor đó mà không cần ghi @Autowired. Khi có nhiều constructor, cần xác định constructor mà container nên dùng theo quy tắc của Spring, thường bằng @Autowired hoặc một cấu hình factory phù hợp.

### 4.1. Vì sao constructor injection thường được ưu tiên?

- Dependency được thể hiện công khai trong API khởi tạo của lớp.
- Đối tượng không thể được tạo hợp lệ nếu thiếu dependency bắt buộc.
- Có thể khai báo field là final.
- Đối tượng dễ kiểm thử bằng cách truyền mock hoặc fake.
- Không cần reflection để gán field riêng sau khi khởi tạo.
- Hạn chế trạng thái nửa khởi tạo.

Ví dụ unit test không cần khởi động Spring:

~~~java
OrderRepository repository = new InMemoryOrderRepository();
PaymentGateway gateway = new FakePaymentGateway();

CheckoutService service = new CheckoutService(repository, gateway);
~~~

Lớp được kiểm thử như một đối tượng Java thông thường. Điều này giúp phân biệt kiểm thử logic nghiệp vụ với kiểm thử tích hợp container.

### 4.2. Setter injection

Setter injection truyền dependency qua setter:

~~~java
@Component
class ReportService {
    private ReportExporter exporter;

    @Autowired
    public void setExporter(ReportExporter exporter) {
        this.exporter = exporter;
    }
}
~~~

Cách này có thể phù hợp với dependency tùy chọn hoặc có thể thay đổi sau khi tạo bean. Tuy nhiên, đối tượng có thể tồn tại trong trạng thái chưa được thiết lập đầy đủ nếu setter chưa được gọi hoặc có thể bị thay đổi ngoài ý muốn.

Với dependency bắt buộc, constructor injection thường thể hiện hợp đồng rõ hơn.

### 4.3. Field injection

Spring có thể inject trực tiếp vào field:

~~~java
@Component
class ReportService {
    @Autowired
    private ReportExporter exporter;
}
~~~

Field injection ngắn nhưng có một số hạn chế:

- Dependency bị ẩn khỏi constructor.
- Khó tạo đối tượng độc lập trong unit test.
- Không thể khai báo field dependency là final theo cách thông thường.
- Đối tượng chỉ sẵn sàng sau giai đoạn container inject field.

Vì vậy, constructor injection thường là lựa chọn mặc định cho dependency bắt buộc.

## 5. Spring giải quyết dependency theo kiểu như thế nào?

Khi cần inject một tham số, Spring tìm bean candidate tương thích với kiểu cần thiết. Ví dụ constructor nhận OrderRepository thì container tìm bean có thể gán cho OrderRepository.

Nếu chỉ có một bean phù hợp, việc chọn thường đơn giản. Nếu có nhiều bean cùng kiểu, Spring cần thêm thông tin để chọn.

### 5.1. Nhiều implementation cho cùng một interface

Giả sử có hai payment gateway:

~~~java
@Component
class CardPaymentGateway implements PaymentGateway {
    // Thanh toán qua thẻ.
}

@Component
class BankTransferGateway implements PaymentGateway {
    // Thanh toán chuyển khoản.
}
~~~

Nếu một constructor yêu cầu PaymentGateway, container có hai ứng viên. Spring có thể báo lỗi không xác định được bean duy nhất (NoUniqueBeanDefinitionException) nếu không có quy tắc lựa chọn.

### 5.2. Dùng @Qualifier

Có thể đánh dấu candidate bằng qualifier:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;

@Component
@Qualifier("card")
class CardPaymentGateway implements PaymentGateway {
    // ...
}

@Component
@Qualifier("bank-transfer")
class BankTransferGateway implements PaymentGateway {
    // ...
}
~~~

Khi inject:

~~~java
@Service
class CheckoutService {
    private final PaymentGateway paymentGateway;

    CheckoutService(
            @Qualifier("card") PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }
}
~~~

Qualifier giúp thu hẹp tập bean candidate theo một nhãn hoặc metadata phù hợp. Nó hữu ích khi cùng một interface có nhiều implementation và lớp sử dụng cần chọn rõ một loại.

### 5.3. Dùng @Primary

Nếu một implementation là lựa chọn mặc định, có thể đánh dấu:

~~~java
@Component
@Primary
class CardPaymentGateway implements PaymentGateway {
    // ...
}
~~~

Khi có nhiều candidate cùng kiểu, bean @Primary được ưu tiên trong trường hợp injection cần một bean đơn. Một @Qualifier cụ thể vẫn có thể chọn candidate theo qualifier.

Không nên dùng @Primary để che giấu một thiết kế có nhiều implementation nhưng chưa có quy tắc lựa chọn rõ ràng. Nếu mỗi use case cần một loại khác nhau, qualifier hoặc factory chuyên biệt thường dễ hiểu hơn.

Nếu lớp cần làm việc với tất cả implementation, có thể inject một collection:

~~~java
@Component
class PaymentRouter {
    private final List<PaymentGateway> gateways;

    PaymentRouter(List<PaymentGateway> gateways) {
        this.gateways = List.copyOf(gateways);
    }
}
~~~

Spring có thể cung cấp danh sách các bean tương thích với kiểu phần tử. Khi cần định danh từng implementation, có thể inject Map với tên bean làm khóa. Nếu thứ tự trong collection có ý nghĩa, hãy khai báo và kiểm thử thứ tự bằng cơ chế như @Order hoặc Ordered thay vì dựa vào thứ tự quét package.

## 6. Khai báo bean bằng @Configuration và @Bean

Component scanning phù hợp khi lớp có thể tự mang stereotype. Nhưng nhiều đối tượng không thuộc mã nguồn của ứng dụng, chẳng hạn HttpClient, DataSource hoặc thư viện bên thứ ba, không thể gắn @Component trực tiếp.

Spring cho phép đăng ký chúng bằng phương thức @Bean:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class HttpClientConfiguration {
    @Bean
    HttpClient paymentHttpClient() {
        return HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
    }
}
~~~

Phương thức được đánh dấu @Bean trả về một đối tượng mà Spring sẽ đăng ký và quản lý theo bean definition tương ứng.
HttpClient thuộc JDK từ Java 11; nếu dùng Java cũ hơn, ứng dụng cần một HTTP client khác và cấu hình bean tương ứng.

Một phương thức @Bean có thể nhận dependency qua tham số:

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway(HttpClient paymentHttpClient) {
        return new HttpPaymentGateway(paymentHttpClient);
    }
}
~~~

Spring tìm bean HttpClient phù hợp, gọi factory method và đăng ký kết quả PaymentGateway. Quan hệ phụ thuộc được thể hiện trong chữ ký phương thức; người viết không cần tự tìm bean từ ApplicationContext.

### 6.1. Khi nào dùng @Component và khi nào dùng @Bean?

| Tình huống | Cách thường dùng |
|---|---|
| Lớp do ứng dụng sở hữu và có vai trò rõ | @Component, @Service, @Repository |
| Cần cấu hình cách tạo đối tượng bên thứ ba | @Configuration và @Bean |
| Cần tạo bean dựa trên tham số hoặc logic cấu hình | Factory method @Bean |
| Cần thay đổi bean theo profile | @Profile trên component hoặc bean definition |
| Cần tích hợp thư viện hoặc module cấu hình | @Import hoặc cơ chế auto-configuration phù hợp |

Không cần gắn @Component cho mọi lớp. Một đối tượng có thể được tạo bằng factory method và vẫn là bean do Spring quản lý.

### 6.2. Khai báo phụ thuộc qua tham số @Bean

Nên khai báo dependency của factory method trong danh sách tham số:

~~~java
@Bean
PaymentGateway paymentGateway(
        HttpClient paymentHttpClient,
        PaymentProperties properties) {
    return new HttpPaymentGateway(
        paymentHttpClient,
        properties.endpoint(),
        properties.timeout()
    );
}
~~~

Container giải quyết các tham số trước khi gọi phương thức. Cách này làm rõ dependency và giúp Spring xây dựng thứ tự khởi tạo phù hợp.

## 7. Cấu hình có kiểu với @ConfigurationProperties

Thông tin cấu hình cũng có thể được biểu diễn thành một bean có kiểu thay vì đọc từng biến môi trường rải rác trong lớp nghiệp vụ.

Ví dụ với Spring Boot và Java 17 trở lên:

~~~java
import java.net.URI;
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "payment")
public record PaymentProperties(
    URI endpoint,
    Duration timeout
) {}
~~~

File application.yaml:

~~~yaml
payment:
  endpoint: https://payments.example.test
  timeout: 3s
~~~

Có thể đăng ký configuration properties bằng @ConfigurationPropertiesScan ở lớp ứng dụng hoặc @EnableConfigurationProperties(PaymentProperties.class) trong lớp cấu hình.

Sau đó inject PaymentProperties vào service hoặc factory method:

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway(
            HttpClient paymentHttpClient,
            PaymentProperties properties) {
        return new HttpPaymentGateway(
            paymentHttpClient,
            properties.endpoint(),
            properties.timeout()
        );
    }
}
~~~

Bean properties gom các giá trị liên quan vào một kiểu rõ ràng. Có thể bổ sung validation cho cấu hình bằng Bean Validation nếu ứng dụng đã tích hợp các dependency tương ứng.

## 8. Container dựng đồ thị đối tượng

Một ứng dụng Spring không chỉ có một bean độc lập. Mỗi bean có thể phụ thuộc vào nhiều bean khác; các dependency đó lại có dependency riêng. Tập hợp quan hệ này tạo thành **object graph** (đồ thị đối tượng).

Ví dụ:

~~~text
ApplicationContext
       |
       +----------------------+
       |                      |
       v                      v
CheckoutController       PaymentConfiguration
       |                      |
       v                      v
CheckoutService          PaymentGateway
       |                      ^
       +----------+-----------+
                  |
                  v
             OrderRepository
~~~

Đây là sơ đồ khái niệm; đồ thị thật phụ thuộc bean definition và dependency của từng ứng dụng.

Một đồ thị thường được mô tả bằng các nút là bean và các cạnh là quan hệ phụ thuộc. Nếu A cần B, có cạnh A → B theo quy ước “A phụ thuộc vào B”.

### 8.1. Tạo bean theo dependency

Khi container cần tạo một bean, nó phải giải quyết các dependency trước hoặc trong quá trình khởi tạo bean đó. Với constructor injection, Spring cần có các đối tượng phù hợp để gọi constructor.

Ví dụ:

~~~text
CheckoutService cần:
  - OrderRepository
  - PaymentGateway

PaymentGateway cần:
  - HttpClient
  - PaymentProperties

Thứ tự phụ thuộc:
  HttpClient ------------------+
  PaymentProperties ----------+--> PaymentGateway
  OrderRepository ----------------> CheckoutService
  PaymentGateway ------------------> CheckoutService
~~~

Container quản lý việc tạo và kết nối theo các dependency đã khai báo. Các bean singleton không lazy thường được khởi tạo trong quá trình ApplicationContext được refresh; bean lazy có thể được tạo khi cần.

### 8.2. Đồ thị không nhất thiết chỉ là các lớp cụ thể

Dependency có thể khai báo theo interface. CheckoutService phụ thuộc PaymentGateway thay vì CardPaymentGateway. Nhờ vậy, implementation có thể được thay đổi qua cấu hình mà không phải sửa lớp nghiệp vụ.

Spring cũng có thể inject proxy thay cho đối tượng đích trực tiếp khi một tính năng như transaction hoặc AOP yêu cầu. Vì thế, đối tượng nhận được qua DI đôi khi là một wrapper thực hiện hành vi bổ sung trước hoặc sau khi gọi bean thật.

## 9. Vòng đời bean

Container không chỉ tạo đối tượng. Nó còn quản lý một số giai đoạn trong vòng đời bean:

1. Đọc và đăng ký bean definition.
2. Tạo instance khi cần.
3. Cung cấp dependency.
4. Thực hiện các bước xử lý trước khởi tạo của container.
5. Gọi callback khởi tạo phù hợp.
6. Bean sẵn sàng phục vụ.
7. Khi context đóng, gọi các callback hủy đối với những bean mà container quản lý vòng đời tương ứng.

Đây là mô hình khái quát. BeanPostProcessor, proxy, lazy initialization và scope có thể làm chi tiết thực tế phức tạp hơn.

### 9.1. Callback khởi tạo và hủy

Với Spring Framework hiện đại, có thể dùng các callback Jakarta:

~~~java
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;

import org.springframework.stereotype.Component;

@Component
class CacheWarmup {
    @PostConstruct
    void initialize() {
        // Chuẩn bị trạng thái cục bộ cần thiết.
    }

    @PreDestroy
    void shutdown() {
        // Giải phóng tài nguyên do bean sở hữu.
    }
}
~~~

Các annotation này thuộc Jakarta Annotations; dự án cần có API tương ứng trên classpath. Có thể dùng initMethod và destroyMethod trong @Bean thay thế tùy trường hợp.

Không nên đặt công việc khởi tạo quá nặng hoặc phụ thuộc mạng không ổn định vào callback nếu việc đó khiến toàn bộ ứng dụng không thể khởi động. Nếu cần chuẩn bị bất đồng bộ hoặc có retry, hãy thiết kế cơ chế vận hành riêng.

## 10. Bean scope

Scope xác định phạm vi và cách container tạo instance cho một bean.

| Scope | Ý nghĩa |
|---|---|
| singleton | Một instance cho mỗi bean definition trong một container |
| prototype | Container tạo instance mới mỗi khi bean được yêu cầu từ container |
| request | Một instance trong phạm vi một HTTP request |
| session | Một instance trong phạm vi một HTTP session |
| application | Một instance trong phạm vi ServletContext |
| websocket | Một instance trong phạm vi WebSocket session |

Singleton là scope mặc định. Nó không có nghĩa một instance duy nhất cho toàn bộ JVM; có thể có nhiều ApplicationContext, mỗi context quản lý instance riêng.
Các scope web như request, session, application và websocket cần môi trường web phù hợp. Chúng không sẵn có trong một ứng dụng Spring thuần không có web context.

### 10.1. Singleton và an toàn luồng

Một service singleton thường được nhiều request dùng chung. Vì vậy, không nên lưu dữ liệu riêng của từng request vào mutable field của singleton:

~~~java
@Service
class UnsafeReportService {
    private String currentUser;

    void generateFor(String user) {
        this.currentUser = user;
        // Request khác có thể ghi đè currentUser.
    }
}
~~~

Thay vào đó, dữ liệu theo request nên được truyền qua tham số hoặc lưu trong đối tượng có scope phù hợp. Singleton nên ưu tiên stateless hoặc chỉ giữ trạng thái dùng chung được đồng bộ và quản lý rõ.

### 10.2. Prototype được inject vào singleton

Nếu một bean prototype được inject trực tiếp vào singleton, việc inject thường xảy ra một lần khi singleton được tạo. Singleton giữ tham chiếu tới instance đó; nó không tự nhận một prototype mới ở mỗi lần gọi phương thức.

Nếu cần lấy instance mới theo yêu cầu, có thể dùng ObjectProvider:

~~~java
import org.springframework.beans.factory.ObjectProvider;

@Component
class JobRunner {
    private final ObjectProvider<JobContext> jobContextProvider;

    JobRunner(ObjectProvider<JobContext> jobContextProvider) {
        this.jobContextProvider = jobContextProvider;
    }

    void run() {
        JobContext context = jobContextProvider.getObject();
        // Dùng context cho lần chạy này.
    }
}
~~~

Container sẽ resolve JobContext khi getObject được gọi. ObjectProvider tuân theo scope của bean đích: nếu JobContext là singleton thì các lần gọi vẫn nhận cùng instance; muốn mỗi lần gọi tạo instance mới, JobContext phải được khai báo prototype. Cần nhớ rằng Spring không quản lý đầy đủ callback hủy của prototype bean sau khi đã trao instance cho client; client cần tự giải phóng tài nguyên nếu đối tượng yêu cầu.

## 11. Dependency tùy chọn và trì hoãn

Không phải mọi dependency đều bắt buộc có. Có thể biểu diễn sự tùy chọn bằng Optional hoặc @Nullable:

~~~java
import java.util.Optional;

@Component
class NotificationService {
    private final Optional<PushSender> pushSender;

    NotificationService(Optional<PushSender> pushSender) {
        this.pushSender = pushSender;
    }
}
~~~

Nếu PushSender không được đăng ký, Optional có thể rỗng. Lớp cần định nghĩa rõ hành vi khi dependency vắng mặt.

Với nhu cầu resolve theo thời điểm sử dụng hoặc lấy nhiều instance, ObjectProvider thường phù hợp hơn. @Lazy có thể trì hoãn khởi tạo một bean hoặc việc resolve dependency, nhưng không nên dùng chỉ để che giấu một đồ thị phụ thuộc thiết kế chưa tốt.

## 12. Circular dependency

Một đồ thị dependency tốt thường có thể được sắp xếp theo hướng không tạo chu trình. Ví dụ:

~~~text
OrderService --> PaymentService --> OrderService
~~~

OrderService cần PaymentService, đồng thời PaymentService lại cần OrderService. Đây là circular dependency.

Với constructor injection, Spring không thể tạo một trong hai đối tượng trước vì mỗi constructor cần đối tượng còn lại. Container thường báo lỗi bean hiện đang được tạo hoặc phụ thuộc vòng.

Setter hoặc field injection có thể cho phép container xử lý một số chu trình singleton trong một số cấu hình, nhưng không nên dựa vào điều đó như một giải pháp kiến trúc. Spring Boot mặc định không khuyến khích circular references và có thể từ chối chúng tùy cấu hình.

Cách xử lý thường tốt hơn:

- Tách phần trách nhiệm chung thành một service thứ ba.
- Đưa một chiều điều phối lên lớp application service.
- Dùng event để giảm phụ thuộc trực tiếp nếu tương tác phù hợp với mô hình bất đồng bộ.
- Xem lại ranh giới module và trách nhiệm của hai lớp.

Không nên thêm @Lazy hoặc setter injection chỉ để làm cho chu trình khởi động được. Trước hết cần xác định vì sao hai thành phần phải biết trực tiếp về nhau.

## 13. DI giúp kiểm thử như thế nào?

Khi dependency được khai báo qua interface và constructor, lớp nghiệp vụ có thể được kiểm thử độc lập:

~~~java
class FakePaymentGateway implements PaymentGateway {
    @Override
    public PaymentResult charge(Order order) {
        return PaymentResult.approved();
    }
}

OrderRepository repository = new InMemoryOrderRepository();
PaymentGateway gateway = new FakePaymentGateway();
CheckoutService service = new CheckoutService(repository, gateway);
~~~

Unit test không cần ApplicationContext, không cần component scan và không cần khởi tạo toàn bộ hệ thống.

### 13.1. Kiểm thử tích hợp container

Khi cần xác minh bean definition và wiring, có thể khởi động Spring context:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest
class CheckoutServiceIntegrationTest {
    @Autowired
    CheckoutService checkoutService;

    @Test
    void contextCreatesCheckoutService() {
        assertNotNull(checkoutService);
    }
}
~~~

Kiểm thử này xác minh Spring có thể tạo và inject bean trong bối cảnh ứng dụng. Nó không thay thế unit test cho logic nghiệp vụ.

### 13.2. Khi nào cần test riêng cấu hình?

Nên kiểm thử cấu hình khi:

- Có nhiều implementation cùng interface.
- Có @Qualifier hoặc @Primary.
- Bean phụ thuộc profile hoặc điều kiện môi trường.
- Factory method có logic chọn implementation.
- Có scope hoặc lifecycle đặc biệt.
- Có thư viện bên thứ ba cần được cấu hình bằng @Bean.

Một test tốt nên xác minh bean mong muốn được chọn và dependency thực sự được nối đúng.

## 14. Profile và điều kiện tạo bean

Ứng dụng có thể dùng implementation khác nhau theo môi trường:

~~~java
import org.springframework.context.annotation.Profile;

@Component
@Profile("development")
class FakePaymentGateway implements PaymentGateway {
    // Dùng cho môi trường phát triển.
}

@Component
@Profile("production")
class LivePaymentGateway implements PaymentGateway {
    // Kết nối cổng thanh toán thật.
}
~~~

Khi profile tương ứng được kích hoạt, Spring đăng ký bean phù hợp. Cần bảo đảm mỗi cấu hình môi trường cung cấp đầy đủ dependency mà các service yêu cầu.

Spring Boot còn có các điều kiện tạo bean trong auto-configuration, chẳng hạn chỉ đăng ký bean nếu class có mặt hoặc nếu ứng dụng chưa tự khai báo bean cùng loại. Điều này giúp thư viện tích hợp theo cách có thể tùy chỉnh.

Khi có nhiều cấu hình có điều kiện, cần kiểm thử các profile hoặc tổ hợp điều kiện quan trọng. Không nên giả định bean luôn tồn tại chỉ vì nó được khai báo trong một lớp.

## 15. DI không có nghĩa mọi đối tượng đều phải là bean

Container phù hợp với những thành phần có vòng đời, cấu hình hoặc quan hệ phụ thuộc cần quản lý chung:

- Service.
- Repository.
- Controller.
- Client kết nối dịch vụ.
- Component tích hợp.
- Factory hoặc adapter.

Các đối tượng giá trị nhỏ, chỉ sống trong phạm vi một phương thức hoặc được tạo từ dữ liệu cụ thể vẫn có thể dùng new:

~~~java
Money total = new Money(150_000);
OrderLine line = new OrderLine(productId, quantity, total);
~~~

Không cần đăng ký mọi DTO, value object hoặc biến tạm thành bean. Làm vậy có thể tạo một ApplicationContext phức tạp mà không mang lại lợi ích.

Một dấu hiệu tốt là bean đại diện cho một thành phần có trách nhiệm rõ hoặc cần được chia sẻ/quản lý vòng đời. Đối tượng dữ liệu thuần thường nên được tạo trực tiếp trong phạm vi sử dụng.

## 16. DI và Service Locator

DI cung cấp dependency qua constructor, setter hoặc cơ chế injection đã khai báo. Service Locator yêu cầu đối tượng tự hỏi một registry để lấy dependency khi cần.

Ví dụ Service Locator:

~~~java
class CheckoutService {
    void checkout() {
        PaymentGateway gateway =
            ApplicationContextHolder.getBean(PaymentGateway.class);
        // ...
    }
}
~~~

ApplicationContextHolder ở đây là tiện ích giả định do ứng dụng tự viết để minh họa; đây không phải API mặc định mà Spring khuyến nghị gọi từ lớp nghiệp vụ. Dependency bị ẩn bên trong phương thức. Người đọc phải biết tiện ích này mới hiểu lớp cần gì.

Với DI:

~~~java
class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }
}
~~~

Dependency được thể hiện trong constructor. Lớp không cần biết container hoặc registry.

Service Locator có thể hữu ích ở một số ranh giới tích hợp đặc biệt, nhưng nếu dùng rộng rãi sẽ làm mã nghiệp vụ phụ thuộc ngầm vào container và khó kiểm thử độc lập.

## 17. Những giới hạn và lưu ý khi dùng Spring DI

**Component scan không tìm thấy bean.** Kiểm tra package gốc, phạm vi scan, profile và annotation; hoặc đăng ký bean bằng @Bean.

**Có nhiều bean cùng kiểu.** Dùng qualifier hoặc primary với quy tắc lựa chọn rõ.

**Bean được tạo bằng new nhưng mong Spring inject.** Đối tượng đó không do container quản lý; hãy để Spring tạo hoặc chủ động truyền dependency.

**Constructor quá nhiều tham số.** Có thể lớp đang gánh nhiều trách nhiệm. Không nên tạo một object chứa hàng chục dependency chỉ để làm constructor ngắn đi mà không cải thiện thiết kế.

**Circular dependency.** Xem lại hướng phụ thuộc và ranh giới trách nhiệm trước khi dùng lazy hoặc setter.

**Singleton chứa state theo request.** Nhiều luồng có thể dùng chung instance; truyền dữ liệu qua tham số hoặc chọn scope phù hợp.

**Prototype được kỳ vọng tự hủy.** Client nhận prototype cần chịu trách nhiệm giải phóng tài nguyên nếu có.

**Dùng ApplicationContext để lấy bean ở khắp nơi.** Điều này biến DI thành Service Locator và che giấu dependency.

**Khởi tạo bean tạo tác dụng phụ lớn.** Việc mở kết nối, gọi API hoặc nạp dữ liệu nặng trong callback có thể làm context khởi động thất bại hoặc chậm.

**Nhầm DI với quản lý transaction.** DI cung cấp đối tượng; transaction là hành vi tích hợp khác của Spring, thường được áp dụng qua proxy hoặc cơ chế quản lý tương ứng.

## 18. Quy trình thiết kế đồ thị dependency

Có thể thiết kế theo các bước:

1. Xác định trách nhiệm và ranh giới của từng thành phần.
2. Định nghĩa interface cho dependency cần thay implementation hoặc cần mock.
3. Khai báo dependency bắt buộc qua constructor.
4. Đăng ký component do ứng dụng sở hữu bằng stereotype phù hợp.
5. Đăng ký đối tượng thư viện hoặc cấu hình tùy chỉnh bằng @Bean.
6. Dùng qualifier hoặc primary khi có nhiều bean cùng kiểu.
7. Chọn scope theo vòng đời và cách chia sẻ trạng thái.
8. Tránh chu trình và giữ đồ thị dependency có hướng rõ ràng.
9. Tách khởi tạo bean khỏi tác vụ nghiệp vụ có tác dụng phụ.
10. Kiểm thử unit độc lập và kiểm thử wiring trong Spring context.

## 19. DI thể hiện tư duy khai báo như thế nào?

Khi viết:

~~~java
@Service
class InvoiceService {
    private final InvoiceRepository repository;
    private final TaxCalculator taxCalculator;

    InvoiceService(
            InvoiceRepository repository,
            TaxCalculator taxCalculator) {
        this.repository = repository;
        this.taxCalculator = taxCalculator;
    }
}
~~~

Lớp chỉ mô tả hai dependency cần có. Nó không chỉ định phải tạo repository bằng JDBC hay JPA, không tự tạo TaxCalculator và không quyết định thứ tự khởi tạo toàn bộ ứng dụng.

Spring đọc bean definition, tìm implementation phù hợp, giải quyết dependency và quản lý vòng đời. Các annotation và chữ ký constructor là mô tả để container diễn giải.

Điều này không làm toàn bộ chương trình trở thành khai báo. Phương thức tính thuế, lưu hóa đơn và xử lý lỗi vẫn có thể là mã mệnh lệnh. DI chỉ khai báo cách các thành phần được kết nối; nó không thay thế logic nghiệp vụ.

## 20. Kết luận

Dependency Injection là kỹ thuật IoC trong đó đối tượng nhận dependency từ bên ngoài. Spring cung cấp IoC container để quản lý bean definition, tạo instance, giải quyết dependency và điều khiển vòng đời. Component scanning và @Bean là hai cách phổ biến để khai báo bean; constructor injection giúp thể hiện dependency bắt buộc rõ ràng và hỗ trợ kiểm thử độc lập.

Khi có nhiều implementation, cần quy định cách chọn bean bằng qualifier hoặc primary. Scope quyết định phạm vi instance; lifecycle quyết định cách khởi tạo và hủy; circular dependency thường là dấu hiệu cần xem lại hướng phụ thuộc. Nhìn theo lập trình khai báo, lớp mô tả nó cần gì, còn Spring dựng đồ thị đối tượng tương ứng. Mô hình này giảm sự kết dính với cách tạo implementation và giúp cấu trúc ứng dụng dễ thay thế, kiểm thử và bảo trì hơn.
