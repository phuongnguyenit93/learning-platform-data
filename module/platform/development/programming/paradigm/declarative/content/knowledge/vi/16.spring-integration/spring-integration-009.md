# Proxy, lời gọi nội bộ và trường hợp hành vi khai báo không được áp dụng

## 1. Annotation không tự thực hiện hành vi

Trong Spring, nhiều tính năng được mô tả bằng annotation:

- @Transactional khai báo ranh giới giao dịch.
- @Async khai báo phương thức được thực thi bất đồng bộ.
- @Cacheable khai báo kết quả có thể được lưu trong cache.
- @Retryable của Spring Retry khai báo chính sách thử lại khi lời gọi thất bại.
- @PreAuthorize khai báo điều kiện phân quyền trước khi gọi method.

Annotation cung cấp metadata để Spring xây dựng hành vi. Trong mô hình proxy-based AOP, Spring tạo một proxy bao quanh bean. Proxy nhận lời gọi, chạy các interceptor phù hợp rồi mới chuyển tiếp tới object đích.

Vì vậy, việc một method có annotation chưa đủ để bảo đảm hành vi khai báo được áp dụng. Lời gọi phải đi qua đúng proxy, bean phải được Spring quản lý, advisor phải được cấu hình và method phải nằm trong phạm vi proxy có thể can thiệp.

Một lỗi thường gặp là gọi một method có @Transactional từ method khác trong cùng class rồi kỳ vọng có transaction mới. Lời gọi nội bộ thường đi thẳng tới this trên object đích, bỏ qua proxy. Annotation vẫn còn trong metadata, nhưng interceptor không được gọi.

## 2. Đường đi của một lời gọi qua proxy

Giả sử controller gọi một service đã được Spring quản lý:

~~~text
Controller
   |
   | gọi service.process()
   v
Spring proxy
   |
   +--> Transaction interceptor
   |
   +--> Security interceptor
   |
   +--> Cache / Retry / các advisor khác
   |
   v
Target object
   |
   v
Thực thi method thật
~~~

Proxy tạo một ranh giới có thể chèn hành vi trước và sau method:

1. Nhận lời gọi.
2. Tìm interceptor chain áp dụng cho method.
3. Chạy interceptor theo thứ tự được cấu hình.
4. Gọi method trên target.
5. Xử lý kết quả hoặc exception.
6. Trả kết quả cho caller.

Ví dụ transaction interceptor có thể mở transaction trước khi gọi target, commit khi method thành công hoặc rollback theo chính sách khi có exception.

Proxy không biến method thành một ngôn ngữ khai báo tự thực thi. Nó là cơ chế thực thi metadata bằng cách bao quanh lời gọi method.

Spring AOP proxy chủ yếu hỗ trợ join point kiểu method execution trên bean được quản lý. Nó không chặn việc đọc/ghi field, việc tạo object bằng constructor, lời gọi static hoặc mọi lời gọi method trong JVM. Muốn can thiệp các điểm rộng hơn, cần cơ chế khác như AspectJ weaving.

## 3. Self-invocation: gọi nội bộ bỏ qua proxy

Ví dụ:

~~~java
@Service
public class OrderService {

    public void createOrder() {
        saveOrder();
    }

    @Transactional
    public void saveOrder() {
        // Write order data.
    }
}
~~~

Nếu caller gọi createOrder qua Spring proxy, proxy chỉ thấy lời gọi createOrder. Khi target đang chạy createOrder, câu lệnh saveOrder() tương đương với this.saveOrder(). Đây là lời gọi trực tiếp trên target object.

Đường đi thực tế:

~~~text
Caller
  |
  v
Proxy.createOrder()
  |
  v
Target.createOrder()
  |
  | this.saveOrder()
  v
Target.saveOrder()

Không quay lại proxy
~~~

Do đó, transaction interceptor không được kích hoạt riêng cho saveOrder. Nếu createOrder không có transaction và không có transaction từ caller, saveOrder có thể chạy mà không có transaction được khai báo.

Nếu createOrder đã được đánh dấu @Transactional và lời gọi bên ngoài đi qua proxy, saveOrder vẫn chạy bên trong transaction hiện có. Nhưng điều đó không chứng minh annotation trên saveOrder đã được áp dụng; nó chỉ đang chạy trong context do lời gọi bên ngoài tạo ra.

Đây là khác biệt quan trọng khi kiểm thử propagation, isolation, timeout hoặc rollback rule.

## 4. Ví dụ với @Transactional và propagation

~~~java
@Service
public class PaymentService {

    public void pay() {
        reserve();
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void reserve() {
        // Reserve funds.
    }
}
~~~

Người viết có thể kỳ vọng REQUIRES_NEW tạo một transaction độc lập. Nhưng nếu pay gọi reserve qua this, lời gọi không đi qua transaction proxy. REQUIRES_NEW không được áp dụng tại điểm đó.

Nếu pay đã chạy trong transaction bên ngoài, reserve tiếp tục dùng transaction hiện có vì không có interceptor để suspend transaction và tạo transaction mới. Nếu pay không có transaction, reserve cũng không tự mở transaction chỉ vì có annotation.

Propagation là chính sách của transaction interceptor khi interceptor nhận được lời gọi. Nó không phải một lệnh được JVM tự động thực thi khi method bắt đầu.

## 5. Cách sửa self-invocation: tách ranh giới bean

Một cách thiết kế dễ hiểu là chuyển method có ranh giới transaction sang một bean khác:

~~~java
@Service
public class ReservationWriter {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void reserve(Order order) {
        // Reserve funds in a new transaction.
    }
}

@Service
public class PaymentService {
    private final ReservationWriter reservationWriter;

    public PaymentService(ReservationWriter reservationWriter) {
        this.reservationWriter = reservationWriter;
    }

    public void pay(Order order) {
        reservationWriter.reserve(order);
    }
}
~~~

PaymentService gọi ReservationWriter thông qua reference do Spring inject. Reference này có thể là proxy. Lời gọi đi qua proxy của ReservationWriter nên transaction interceptor có cơ hội áp dụng REQUIRES_NEW.

Ưu điểm:

- Ranh giới giao dịch thể hiện rõ trong cấu trúc ứng dụng.
- Mỗi bean có một trách nhiệm dễ kiểm thử.
- Không cần lấy proxy của chính mình.
- Ít phụ thuộc vào chi tiết triển khai AOP.

Tách bean chỉ có ích nếu lời gọi thực sự đi qua bean được Spring quản lý. Tự tạo ReservationWriter bằng new vẫn bỏ qua proxy.

## 6. Cách sửa khác: đặt transaction ở method bên ngoài

Nếu toàn bộ thao tác phải nằm trong cùng một transaction, có thể đặt annotation ở entry point được gọi từ bean khác:

~~~java
@Service
public class OrderService {

    @Transactional
    public void createOrder() {
        validate();
        saveOrder();
        writeAuditRecord();
    }

    private void validate() {
        // Validate domain data.
    }

    private void saveOrder() {
        // Persist order.
    }

    private void writeAuditRecord() {
        // Persist audit record.
    }
}
~~~

Ở đây, proxy mở transaction trước khi gọi createOrder. Các lời gọi nội bộ chạy trong transaction đã được mở. Không cần mỗi helper method có một annotation riêng nếu chúng cùng thuộc một ranh giới giao dịch.

Cách này phù hợp khi các thao tác là một đơn vị nghiệp vụ nguyên tử. Nếu một bước cần transaction độc lập hoặc chính sách retry riêng, hãy tạo một ranh giới proxy riêng hoặc dùng cơ chế điều phối tường minh.

## 7. Self-injection và AopContext

Có thể inject chính bean proxy vào bean để gọi qua proxy:

~~~java
@Service
public class ReportService {
    private final ReportService self;

    public ReportService(@Lazy ReportService self) {
        this.self = self;
    }

    public void generate() {
        self.writeReport();
    }

    @Transactional
    public void writeReport() {
        // Persist report.
    }
}
~~~

Một lựa chọn khác là lấy proxy hiện tại bằng AopContext.currentProxy() nếu proxy được cấu hình expose:

~~~java
((ReportService) AopContext.currentProxy()).writeReport();
~~~

Các cách này có thể giải quyết self-invocation trong một số trường hợp, nhưng làm code phụ thuộc trực tiếp vào proxy và cấu hình AOP. Self-injection có thể làm đồ thị dependency khó hiểu; AopContext.currentProxy() có thể ném exception nếu proxy không được expose hoặc lời gọi không chạy trong ngữ cảnh AOP phù hợp.

Ưu tiên tách collaborator hoặc đặt ranh giới transaction ở method public bên ngoài. Chỉ dùng self-proxy khi có lý do kiến trúc rõ và đã kiểm thử.

## 8. AspectJ weaving khác proxy-based AOP

Spring AOP proxy-based chặn lời gọi đi qua proxy. AspectJ weaving có thể dệt advice vào bytecode ở compile time hoặc load time, tùy cấu hình.

Với weaving, advice có thể áp dụng tại join point bên trong cùng object mà không cần caller đi qua Spring proxy. Vì vậy, self-invocation có thể được xử lý trong mô hình AspectJ nếu pointcut và weaving được cấu hình đúng.

| Đặc điểm | Spring AOP proxy | AspectJ weaving |
| --- | --- | --- |
| Cơ chế | Proxy bao quanh bean | Dệt advice vào bytecode |
| Self-invocation | Không được chặn trong proxy mode | Có thể được chặn nếu join point được weave |
| Phạm vi join point | Chủ yếu method execution trên Spring bean proxy | Rộng hơn, theo ngôn ngữ pointcut AspectJ |
| Cấu hình | Proxy creator và advisor | Compile-time hoặc load-time weaving |
| Độ phức tạp vận hành | Thường đơn giản hơn | Cần build agent/weaver và cấu hình class loading phù hợp |

Không nên bật weaving chỉ để che một ranh giới bean chưa rõ. Weaving hữu ích khi ứng dụng thực sự cần join point rộng hơn proxy, nhưng làm tăng độ phức tạp build, debug và vận hành.

## 9. JDK dynamic proxy và CGLIB proxy

Spring AOP có thể dùng hai họ proxy phổ biến:

**JDK dynamic proxy** tạo object triển khai các interface của target. Caller thường tương tác qua interface.

~~~java
public interface OrderOperations {
    void submit(Order order);
}

public class OrderService implements OrderOperations {
    @Override
    public void submit(Order order) {
    }
}
~~~

Proxy JDK có thể chặn lời gọi các method được công bố qua interface. Nó không phải subclass của OrderService. Nếu code yêu cầu inject trực tiếp kiểu OrderService trong khi bean đang được bọc bằng JDK proxy, phép gán kiểu có thể thất bại. Inject qua OrderOperations tránh phụ thuộc vào concrete class.

**CGLIB proxy** tạo subclass của target class và override các method có thể override để chặn lời gọi.

~~~text
OrderService
    ^
    |
GeneratedOrderServiceProxy
    |
    +--> interceptor chain
    |
    +--> target method
~~~

Lựa chọn proxy phụ thuộc cấu hình Spring, target class, interface và tùy chọn class-based proxy. Không nên dựa vào giả định rằng mọi ứng dụng luôn dùng cùng một loại proxy.

Với cấu hình AOP thuần, proxyTargetClass=false cho phép Spring dùng JDK proxy khi target có interface phù hợp; proxyTargetClass=true yêu cầu class-based proxy. Spring Boot có thể đặt mặc định khác với cấu hình Spring Framework thuần thông qua auto-configuration. Hãy kiểm tra cấu hình thực tế và kiểu bean được inject thay vì suy đoán từ tên class.

## 10. Giới hạn của class-based proxy

Vì CGLIB tạo subclass, nó cần khả năng override method:

- Class final không thể được subclass.
- Method final không thể được override để chèn interceptor.
- Method private không thể được override.
- Constructor và static method không phải các điểm method execution có thể chặn theo cách proxy thông thường.

Spring Framework hỗ trợ proxy class-based cho các method có visibility phù hợp; chi tiết với protected và package-visible phụ thuộc phiên bản và cấu hình. Public method là lựa chọn ít bất ngờ nhất cho các entry point khai báo.

Với JDK proxy, caller chỉ có thể gọi qua các interface method mà proxy triển khai. Một method chỉ có trên concrete class sẽ không trở thành method của JDK proxy.

Nếu một method final hoặc private có @Transactional, annotation có thể hiện diện trong reflection nhưng proxy không thể chặn lời gọi method đó theo cách mong muốn. Nên thiết kế entry point proxyable và kiểm tra cảnh báo lúc khởi động.

## 11. Đối tượng tự tạo bằng new không có Spring proxy

Ví dụ:

~~~java
OrderService service = new OrderService(repository);
service.submit(order);
~~~

Object này do code ứng dụng tự tạo, không đi qua container. Spring không tự động bọc object bằng transaction, cache, async hoặc security proxy.

Tương tự, một object được tạo bên trong method bằng new không tự nhận các post-processor và advisor của Spring:

~~~java
public void run() {
    ReportWorker worker = new ReportWorker();
    worker.generate();
}
~~~

Nếu ReportWorker cần dependency injection hoặc AOP, hãy để Spring quản lý nó và inject qua constructor. Không nên trông chờ annotation tự kích hoạt hành vi trên mọi object Java.

## 12. Constructor và @PostConstruct không phải entry point proxy thông thường

Trong quá trình tạo bean, target phải được khởi tạo trước khi proxy hoàn chỉnh được công bố cho các bean khác. Constructor chạy trên object target, không chạy qua proxy bên ngoài.

~~~java
@Component
public class StartupService {
    public StartupService() {
        initialize();
    }

    @Transactional
    public void initialize() {
        // This constructor call is not intercepted by the proxy.
    }
}
~~~

Lời gọi initialize từ constructor là self-invocation trên target. Transaction interceptor không được áp dụng.

@PostConstruct cũng là callback trong vòng đời khởi tạo bean. Không nên gọi method cần proxy advice từ callback này và giả định proxy đã bao quanh target. Thời điểm callback được gọi thuộc giai đoạn initialization trước khi bean cuối cùng được công bố qua proxy trong quy trình post-processing thông thường.

Nếu cần chạy tác vụ khởi động có transaction, hãy chuyển nó sang một bean khác và gọi sau khi context đã khởi tạo, chẳng hạn qua ApplicationRunner hoặc ApplicationReadyEvent trong ứng dụng Spring Boot. Cần tránh chạy công việc khởi tạo nhiều lần khi có nhiều instance hoặc khi ứng dụng restart.

## 13. @Transactional: những điều kiện để transaction hoạt động

Một lời gọi transactional thông thường cần các điều kiện:

1. Bean được Spring quản lý.
2. Transaction management được bật hoặc được cấu hình bởi nền tảng ứng dụng.
3. Có transaction manager phù hợp với resource.
4. Lời gọi đi qua proxy trong proxy mode.
5. Method nằm trong phạm vi proxy có thể chặn.
6. Metadata được tìm thấy và được diễn giải theo đúng quy tắc.

Ví dụ:

~~~java
@Service
public class InventoryService {

    @Transactional
    public void decrement(String sku, int quantity) {
        // Read and update inventory.
    }
}
~~~

Caller phải lấy InventoryService từ Spring container. Nếu gọi object do new tạo, hoặc gọi decrement từ method cùng target qua this, transaction advice có thể không chạy.

### Rollback mặc định

Theo mặc định thông thường của Spring transaction, RuntimeException và Error làm transaction rollback; checked exception không tự động rollback nếu không cấu hình rollbackFor phù hợp. Có thể chỉ định:

~~~java
@Transactional(rollbackFor = IOException.class)
public void importFile() throws IOException {
    // Persist imported data.
}
~~~

Do đó, thấy @Transactional được áp dụng chưa có nghĩa mọi exception đều rollback. Cần đọc rollback rule, propagation, isolation và transaction manager đang sử dụng.

## 14. Annotation trên interface và implementation

Java không kế thừa annotation từ interface sang class theo cơ chế @Inherited. @Inherited chỉ áp dụng cho annotation trên class và superclass.

Một số proxy hoặc metadata lookup có thể tìm annotation trên interface method, nhưng việc đặt annotation ở interface có thể tạo khác biệt khi đổi loại proxy hoặc chuyển sang weaving. Để hợp đồng rõ ràng, nên đặt annotation transaction và các metadata quan trọng trên concrete implementation method hoặc class mà Spring thực sự phân tích.

Ví dụ:

~~~java
public interface PaymentOperations {
    void capture(Payment payment);
}

@Service
public class PaymentService implements PaymentOperations {
    @Override
    @Transactional
    public void capture(Payment payment) {
        // Capture payment.
    }
}
~~~

Khi có annotation ở cả interface, superclass và implementation, hãy kiểm tra quy tắc merged annotation của phiên bản Spring đang dùng. Không nên tự giả định core reflection và Spring metadata lookup có cùng một quy tắc hợp nhất.

## 15. Spring có cơ chế đọc annotation phong phú hơn core reflection

Spring cung cấp các tiện ích như AnnotatedElementUtils và MergedAnnotations để tìm metadata, hỗ trợ meta-annotation, composed annotation, alias và một số quy tắc hợp nhất.

Ví dụ composed annotation:

~~~java
@Transactional(readOnly = true)
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
public @interface ReadOnlyService {
}
~~~

Framework có thể diễn giải ReadOnlyService như một cấu hình transaction được tổng hợp từ annotation gốc.

@AliasFor có thể ánh xạ thuộc tính của composed annotation tới thuộc tính của annotation meta. Khi dùng, cần khai báo alias đúng cặp và kiểm tra metadata bằng API của Spring thay vì chỉ gọi getDeclaredAnnotation trên class.

Điểm quan trọng: Spring phải chủ động diễn giải metadata và tạo advisor. Java reflection chỉ trả thông tin annotation; nó không tự biết ReadOnlyService có nghĩa là mở transaction read-only.

## 16. @Async cũng phụ thuộc proxy boundary

Ví dụ:

~~~java
@Service
public class EmailService {

    public void sendWelcomeEmail(User user) {
        sendAsync(user);
    }

    @Async
    public void sendAsync(User user) {
        // Send email in an executor thread.
    }
}
~~~

Nếu sendWelcomeEmail gọi sendAsync qua this, lời gọi không qua async proxy. Method có thể chạy đồng bộ trên thread hiện tại.

Tách bean:

~~~java
@Service
public class AsyncEmailSender {
    @Async
    public CompletableFuture<Void> send(User user) {
        // Send email.
        return CompletableFuture.completedFuture(null);
    }
}

@Service
public class EmailService {
    private final AsyncEmailSender sender;

    public EmailService(AsyncEmailSender sender) {
        this.sender = sender;
    }

    public void sendWelcomeEmail(User user) {
        sender.send(user);
    }
}
~~~

Lời gọi qua bean proxy cho phép async interceptor gửi công việc tới executor đã cấu hình.

### Thread boundary và transaction

Transaction thông thường của Spring được gắn với thread thực thi và resource context tương ứng. Khi @Async chuyển công việc sang thread khác, transaction của caller không tự động đi theo.

Nếu công việc async cần transaction, method chạy trên worker thread có thể mở transaction riêng khi chính lời gọi đó đi qua transaction interceptor. Không nên giả định transaction của caller bao bọc cả công việc bất đồng bộ.

Các context khác như SecurityContext, tracing hoặc MDC cũng cần chính sách truyền qua executor riêng. Cơ chế truyền context phải được cấu hình và kiểm tra, không được suy ra từ việc có @Async.

## 17. @Cacheable và self-invocation

~~~java
@Service
public class CatalogService {

    public Product loadForPage(String id) {
        return findProduct(id);
    }

    @Cacheable("products")
    public Product findProduct(String id) {
        return repository.findById(id).orElseThrow();
    }
}
~~~

Nếu loadForPage gọi findProduct nội bộ, cache interceptor không được gọi trong proxy mode. Repository có thể bị truy vấn ở mỗi lần gọi.

Tách bean:

~~~java
@Service
public class CachedProductReader {
    @Cacheable("products")
    public Product findProduct(String id) {
        return repository.findById(id).orElseThrow();
    }
}
~~~

Bean gọi CachedProductReader qua proxy sẽ đi qua cache advice. Cần kiểm tra key, cache manager, cache name, condition, unless và việc invalidation. Một lời gọi qua proxy vẫn có thể không dùng cache nếu điều kiện không thỏa hoặc cache được cấu hình sai.

## 18. @Retryable và transaction advisor order

Retry và transaction thường được kết hợp, nhưng thứ tự interceptor có thể làm thay đổi ngữ nghĩa:

- Retry ở ngoài transaction: mỗi lần thử có thể đi qua transaction interceptor và nhận transaction mới.
- Transaction ở ngoài retry: nhiều lần thử có thể chạy trong cùng một transaction; sau một lỗi, transaction có thể đã bị đánh dấu rollback-only và lần thử tiếp theo không còn ý nghĩa như dự kiến.

Đây là mô hình khái niệm; thứ tự thực tế phụ thuộc advisor order và cấu hình cụ thể.

@Retryable thuộc dự án Spring Retry, không phải annotation transaction/cache trong Spring Framework core. Ứng dụng cần dependency Spring Retry và bật cơ chế retry, thường qua @EnableRetry, trước khi mong đợi annotation tạo advisor.

Ví dụ:

~~~java
@Retryable(maxAttempts = 3)
@Transactional
public void charge() {
    // Call an external or database operation.
}
~~~

Không nên dựa vào thứ tự annotation trong source để suy ra thứ tự interceptor. Hãy kiểm tra order của advisor, chính sách retry và transaction manager. Với thao tác ghi, retry còn cần idempotency key hoặc cơ chế chống thực hiện lặp để tránh charge hai lần.

Self-invocation tới method @Retryable cũng bỏ qua retry advice trong proxy mode.

## 19. Method security như @PreAuthorize

Method security thường được triển khai bằng advisor/proxy:

~~~java
@Service
public class AdminService {

    @PreAuthorize("hasRole('ADMIN')")
    public void deleteUser(String userId) {
        // Delete user.
    }
}
~~~

Lời gọi từ bean khác qua proxy có thể được kiểm tra trước khi target chạy. Nếu method nội bộ gọi deleteUser qua this, security advice có thể bị bỏ qua.

Trong cấu hình Spring Security hiện đại, cần bật method security, thường bằng @EnableMethodSecurity. Có annotation mà chưa bật method security thì không có advisor tương ứng để thực thi biểu thức.

Không nên đặt ranh giới bảo mật chỉ dựa vào việc mọi caller đều đi qua một proxy theo giả định. Thiết kế authorization cần bảo đảm các đường truy cập thực tế, kể cả message listener, scheduled job, controller, batch và internal service call.

Nếu một method chỉ được bảo vệ khi gọi qua proxy nhưng có thể bị gọi trực tiếp từ một đường khác, đó là lỗ hổng thiết kế. Hãy đặt kiểm tra quyền ở boundary đáng tin cậy hoặc gọi qua collaborator được bảo vệ.

## 20. Một bean có thể có nhiều advisor

Một method có thể đồng thời chịu transaction, security, retry, cache, metrics hoặc tracing advice. Spring xây interceptor chain và chạy theo thứ tự.

~~~text
Caller
  |
  v
Proxy
  |
  v
Security advice
  |
  v
Retry advice
  |
  v
Transaction advice
  |
  v
Target method
~~~

Đây chỉ là một thứ tự minh họa. Nếu đổi thứ tự, ý nghĩa có thể thay đổi:

- Security ngoài transaction có thể từ chối sớm mà không mở transaction.
- Retry ngoài transaction có thể tạo transaction mới cho từng lần thử.
- Cache ngoài transaction có thể trả cache hit mà không mở transaction.
- Metrics ngoài retry có thể đo toàn bộ chuỗi retry; metrics bên trong có thể đo từng lần gọi.

Khi nhiều annotation cùng tác động một method, cần kiểm tra thứ tự advisor thay vì chỉ đọc annotation riêng lẻ.

## 21. @Configuration và proxyBeanMethods

Spring có một cơ chế proxy riêng cho lớp @Configuration đầy đủ để bảo đảm các lời gọi giữa các method @Bean trả về cùng bean được quản lý khi cần.

Ví dụ:

~~~java
@Configuration
public class AppConfig {

    @Bean
    public Engine engine() {
        return new Engine();
    }

    @Bean
    public Car car() {
        return new Car(engine());
    }
}
~~~

Trong full configuration mode, Spring enhancement có thể chặn lời gọi engine() từ car() và trả bean singleton đã đăng ký thay vì tạo một Engine mới.

Nếu dùng:

~~~java
@Configuration(proxyBeanMethods = false)
public class AppConfig {
    // @Bean methods
}
~~~

Spring không dùng cơ chế intercept inter-bean method calls theo kiểu full configuration. Lời gọi engine() trong car() là lời gọi Java thông thường và có thể tạo instance mới.

Với lite configuration như @Component chứa @Bean method, không nên giả định có full configuration enhancement. Có thể tránh gọi chéo method bằng cách khai báo dependency qua tham số method:

~~~java
@Configuration(proxyBeanMethods = false)
public class AppConfig {

    @Bean
    public Engine engine() {
        return new Engine();
    }

    @Bean
    public Car car(Engine engine) {
        return new Car(engine);
    }
}
~~~

Container giải quyết tham số Engine từ bean registry. Cách này tường minh và hoạt động tốt cả khi proxyBeanMethods=false.

## 22. Những nguyên nhân khác khiến advice không chạy

Self-invocation không phải nguyên nhân duy nhất. Hãy kiểm tra:

- Bean có được tạo bởi Spring container không?
- Transaction/AOP/async/cache/method security đã được bật chưa?
- @EnableAsync, @EnableCaching, @EnableTransactionManagement hoặc @EnableMethodSecurity đã được khai báo ở cấu hình phù hợp chưa?
- Với @Retryable, dependency Spring Retry và @EnableRetry đã có chưa?
- Có advisor phù hợp với method và pointcut không?
- Method có bị gọi qua đúng proxy reference không?
- Proxy là JDK hay CGLIB?
- Method có nằm trên interface mà JDK proxy công bố không?
- Class hoặc method có final/private làm class-based proxy không override được không?
- Annotation có được đặt ở vị trí metadata lookup thực sự đọc không?
- Có nhiều cấu hình proxy hoặc advisor order gây xung đột không?
- Bean có được lấy từ ApplicationContext hay object được tạo bằng new?
- Lời gọi có xảy ra trong constructor hoặc initialization callback không?
- Có lỗi cấu hình transaction manager, executor hoặc cache manager không?

Nếu method chạy nhưng không có transaction, hãy kiểm tra transaction manager và resource được quản lý. Nếu @Async chạy đồng bộ, kiểm tra async enablement, proxy boundary và executor. Nếu cache không hit, kiểm tra cache key và condition.

## 23. Kiểm tra runtime có proxy hay không

Spring cung cấp một số tiện ích để quan sát proxy:

~~~java
Object bean = applicationContext.getBean(OrderOperations.class);

boolean proxy = AopUtils.isAopProxy(bean);
boolean jdkProxy = AopUtils.isJdkDynamicProxy(bean);
boolean cglibProxy = AopUtils.isCglibProxy(bean);
Class<?> targetClass = AopUtils.getTargetClass(bean);
~~~

Các API này hữu ích trong chẩn đoán và kiểm thử. Không nên dùng việc tên class proxy chứa chuỗi CGLIB hoặc jdk.proxy để làm logic nghiệp vụ.

Nếu cần kiểm tra advisor chain, có thể xem bean có phải Advised hay không và đọc advisors trong môi trường debug. Đây là công cụ chẩn đoán, không nên biến thành dependency của business code.

Không nên gỡ proxy để gọi target trong production nhằm né interceptor. Việc đó có thể vô hiệu hóa transaction, security hoặc cache.

## 24. Kiểm thử proxy behavior

Unit test tạo object trực tiếp:

~~~java
OrderService service = new OrderService(repository);
service.createOrder();
~~~

chỉ kiểm tra logic của object. Nó không kiểm tra Spring proxy, advisor, transaction manager hay async executor.

Để kiểm tra declarative behavior, dùng integration test khởi tạo Spring context và lấy bean từ container:

~~~java
@SpringJUnitConfig(TestConfiguration.class)
class OrderServiceIntegrationTest {

    @Autowired
    OrderOperations orderOperations;

    @Test
    void shouldUseTransactionalProxy() {
        orderOperations.submit(new Order());
        // Verify persisted state and transaction outcome.
    }
}
~~~

Kiểm thử nên xác minh hành vi quan sát được:

- Transaction commit hoặc rollback đúng rule.
- Self-invocation có hoặc không có advice theo thiết kế.
- Async task chạy trên executor thread dự kiến.
- Cache hit giảm lời gọi repository.
- Retry chạy đúng số lần và không lặp side effect ngoài ý muốn.
- Security từ chối caller không đủ quyền.

Không chỉ assert AopUtils.isAopProxy trả true. Có proxy chưa chứng minh advisor đúng đã được áp dụng.

## 25. Cẩn thận với transaction trong test

Một test được đánh dấu @Transactional có thể tự mở transaction bao quanh test method và rollback sau test. Điều này có thể làm kết quả quan sát khác với request production.

Ví dụ, test gọi service rồi đọc dữ liệu trong cùng transaction có thể thấy dữ liệu dù transaction service đáng lẽ chưa commit hoặc đã tham gia transaction ngoài. Để kiểm tra ranh giới commit thực tế, cần thiết kế test quan sát từ transaction khác hoặc dùng cơ chế test transaction rõ ràng.

Không nên thêm @Transactional vào mọi test chỉ để dọn dữ liệu nếu test đang xác minh commit, propagation hoặc transaction boundary.

## 26. Dùng TransactionTemplate khi cần ranh giới tường minh

Nếu việc tách bean không phù hợp hoặc cần transaction bao quanh một đoạn code có điều kiện, TransactionTemplate là lựa chọn lập trình rõ ràng:

~~~java
public class ImportService {
    private final TransactionTemplate transactionTemplate;

    public ImportService(TransactionTemplate transactionTemplate) {
        this.transactionTemplate = transactionTemplate;
    }

    public void importBatch(List<Row> rows) {
        transactionTemplate.executeWithoutResult(status -> {
            validate(rows);
            persist(rows);
        });
    }
}
~~~

TransactionTemplate gọi transaction manager trực tiếp và làm rõ phạm vi callback. Nó hữu ích khi ranh giới transaction phụ thuộc điều kiện hoặc cần xử lý nhiều đoạn transaction trong một workflow.

Programmatic transaction không thay thế hoàn toàn declarative transaction. Nó là lựa chọn khi ranh giới cần được biểu diễn trực tiếp trong control flow thay vì dựa vào proxy.

## 27. Chọn giữa proxy và weaving

Hãy chọn theo nhu cầu:

| Nhu cầu | Cách tiếp cận nên xem xét |
| --- | --- |
| Transaction cho entry point service | Proxy-based @Transactional |
| Cache hoặc async giữa các bean | Gọi qua Spring-managed collaborator |
| Tách transaction cho một bước nghiệp vụ | Tách bean hoặc TransactionTemplate |
| Advice cần áp dụng cả self-invocation | AspectJ weaving nếu thật sự cần |
| Metadata cố định cần kiểm tra sớm | Annotation processor hoặc startup validation |
| Logic chỉ thuộc một object và không cần interception | Gọi method trực tiếp, không cần AOP |

Proxy thường phù hợp cho ranh giới giữa các bean. Nếu method nội bộ cần transaction độc lập, điều đó thường là dấu hiệu ranh giới nghiệp vụ nên được tách rõ.

## 28. Checklist điều tra khi annotation không có tác dụng

Khi thấy @Transactional, @Async, @Cacheable, @Retryable hoặc @PreAuthorize không hoạt động như kỳ vọng, hãy đi theo thứ tự:

1. Xác định caller đang gọi reference nào: bean proxy hay target tự tạo?
2. Xác định lời gọi là external call hay this-call?
3. Kiểm tra bean có do Spring quản lý không.
4. Xác định loại proxy và interface mà proxy công bố.
5. Kiểm tra method có thể được proxy intercept không.
6. Kiểm tra annotation được đặt trên implementation hoặc vị trí Spring thực sự đọc.
7. Kiểm tra tính năng đã enable và dependency tương ứng đã có chưa.
8. Kiểm tra advisor/pointcut có match method không.
9. Kiểm tra order nếu có nhiều advice.
10. Kiểm tra transaction manager, executor, cache manager hoặc security context.
11. Kiểm tra constructor, @PostConstruct và lifecycle timing.
12. Viết integration test xác minh hiệu ứng thực tế.

## 29. Ví dụ tổng hợp: transaction và retry có ranh giới rõ

Giả sử mỗi lần thử phải có transaction riêng. Có thể đặt retry ở service điều phối và transaction ở bean thực hiện một lần thử:

~~~java
@Service
public class PaymentAttempt {

    @Transactional
    public void chargeOnce(Payment payment) {
        // One attempt with one transaction.
    }
}

@Service
public class PaymentCoordinator {
    private final PaymentAttempt attempt;

    public PaymentCoordinator(PaymentAttempt attempt) {
        this.attempt = attempt;
    }

    @Retryable(maxAttempts = 3)
    public void charge(Payment payment) {
        attempt.chargeOnce(payment);
    }
}
~~~

Mỗi lần retry gọi PaymentAttempt qua proxy, nên transaction advice có thể chạy cho từng lần thử. Cần xác minh thứ tự thực tế của retry advisor và transaction advisor theo cấu hình, đồng thời bảo đảm chargeOnce có idempotency hoặc khóa nghiệp vụ phù hợp nếu thao tác có thể lặp.

Nếu thay attempt.chargeOnce bằng this.chargeOnce trong cùng class, transaction advice trên chargeOnce không được kích hoạt qua proxy. Cấu trúc hai bean làm ranh giới dễ quan sát hơn.

## 30. Kết luận

Trong Spring proxy-based AOP, annotation là metadata để framework tạo interceptor chain. Hành vi khai báo chỉ được áp dụng khi lời gọi đi qua proxy phù hợp, bean do Spring quản lý và method nằm trong phạm vi có thể intercept.

Self-invocation, object được tạo bằng new, constructor, @PostConstruct, method private/final và khác biệt giữa JDK/CGLIB proxy đều có thể khiến advice không chạy như mong đợi. @Transactional, @Async, @Cacheable, @Retryable và method security cùng chịu ảnh hưởng của ranh giới lời gọi, dù mỗi tính năng còn có cấu hình và ngữ nghĩa riêng.

Thiết kế dễ bảo trì thường đặt ranh giới khai báo tại entry point giữa các bean, dùng collaborator cho transaction hoặc async độc lập, và kiểm thử bằng bean thật trong Spring context. Khi cần self-invocation join point hoặc phạm vi rộng hơn proxy, hãy cân nhắc AspectJ weaving hoặc API lập trình tường minh như TransactionTemplate. Đừng suy ra hành vi từ annotation đơn lẻ; hãy kiểm tra đường đi thực tế của lời gọi và hiệu ứng quan sát được.
