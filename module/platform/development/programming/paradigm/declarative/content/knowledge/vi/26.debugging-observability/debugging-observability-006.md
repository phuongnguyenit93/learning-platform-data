# Xác định bean, proxy, bộ xử lý hoặc bộ giải đang thực thi thực tế

Trong một ứng dụng khai báo, cấu hình thường chỉ mô tả thành phần mà ta muốn dùng. Khi chương trình chạy, dependency injection container, proxy, decorator, factory, processor chain hoặc engine có thể quyết định object và đường thực thi cụ thể. Vì vậy, nhìn vào một annotation hay một dòng cấu hình chưa đủ để kết luận thành phần nào thực sự xử lý request.

Ví dụ, code inject một interface PricingService. Container có thể trả về bean tên discountPricingService, nhưng object đó lại là proxy giao dịch; proxy gọi một target được tạo bởi factory, rồi target ủy quyền một phần tính toán cho rule engine. Nếu chỉ xem tên class trong stack trace, ta có thể thấy proxy hoặc wrapper mà không biết logic nghiệp vụ nào đã chạy.

Muốn gỡ lỗi chính xác, cần lần theo ba lớp:

1. **Cấu hình và đăng ký:** những bean, provider, processor hoặc solver nào đủ điều kiện?
2. **Lựa chọn và bọc:** container/factory đã chọn thành phần nào, thêm proxy hoặc decorator nào?
3. **Thực thi thực tế:** object nào nhận lời gọi, interceptor nào chạy, engine/algorithm nào xử lý dữ liệu và tạo kết quả?

Mục tiêu là thu được bằng chứng runtime cho một lần thực thi cụ thể, gắn nó với request hoặc trace ID và giải thích được vì sao lựa chọn đó xảy ra.

## 1. Phân biệt definition, instance, proxy và target

Trong dependency injection, bốn khái niệm thường bị gọi chung là “bean”, nhưng chúng trả lời các câu hỏi khác nhau.

| Khái niệm | Ý nghĩa | Câu hỏi chẩn đoán |
|---|---|---|
| Bean definition | Metadata mô tả cách container tạo bean | Bean nào đã được đăng ký và từ cấu hình nào? |
| Bean instance | Object được container quản lý hoặc trả về | Instance nào đang được inject? |
| Proxy/decorator | Object trung gian bao quanh lời gọi | Có interceptor, transaction, cache hoặc retry nào đang bọc? |
| Target | Object thực hiện logic phía sau proxy | Class nào thực sự chạy phần nghiệp vụ? |

Một bean có thể không dùng proxy. Một proxy có thể bọc một target hoặc một chuỗi interceptor. Một factory có thể tạo instance theo scope hoặc theo request. Một service có thể tiếp tục gọi processor hoặc engine khác.

### Sơ đồ đường gọi

~~~text
Consumer
   |
   v
Injected reference
   |
   v
Proxy / Decorator
   |
   +--> Security interceptor
   |
   +--> Transaction interceptor
   |
   +--> Cache / Retry / Metrics interceptor
   |
   v
Target service
   |
   v
Processor router
   |
   +--> Processor A
   +--> Processor B
   +--> Processor C
   |
   v
DSL / Query / Constraint engine
   |
   v
Selected backend or solver
   |
   v
Result
~~~

Đây là sơ đồ khái niệm. Thứ tự interceptor và processor phụ thuộc cấu hình thật. Không nên suy ra thứ tự chạy chỉ từ hình minh họa.

## 2. Bắt đầu từ điểm gọi thực tế

Khi một kết quả sai hoặc một hành vi bất ngờ xuất hiện, trước tiên hãy xác định:

- Request, message, job hoặc test case nào tạo ra hành vi?
- Entry point nào nhận nó?
- Interface nào được gọi?
- Bean hoặc component nào được inject vào consumer?
- Lời gọi có đi qua proxy không?
- Có router, factory hoặc provider nào chọn implementation tiếp theo không?
- Kết quả được tạo ở engine/backend nào?

Một điểm bắt đầu tốt là tạo correlation ID hoặc trace ID cho lần thực thi. Mọi log và span liên quan nên mang cùng ID để tránh trộn log từ hai request đồng thời.

### Ghi lại context của một lần chạy

~~~text
traceId: 8f3a...
requestId: req-2041
consumer: CheckoutFacade
injectedBean: pricingService
proxyType: JDK dynamic proxy
targetType: DiscountPricingService
processor: SeasonalDiscountProcessor
engine: pricing-rule-engine
engineVersion: 3.4
planId: plan-91
~~~

Tên và ID trên chỉ là ví dụ. Trong ứng dụng thật, chỉ ghi những giá trị cần cho chẩn đoán; tránh ghi dữ liệu cá nhân, token, bí mật hoặc toàn bộ payload nghiệp vụ.

## 3. Xác định bean nào đã được đăng ký

Trong Spring, bean có thể đến từ nhiều nguồn:

- Class có annotation như @Component, @Service hoặc @Repository.
- Method có annotation @Bean trong class @Configuration.
- Auto-configuration từ dependency.
- Conditional configuration theo property, classpath hoặc bean khác.
- Import configuration.
- FactoryBean hoặc custom BeanFactory.
- Registration động qua BeanDefinitionRegistry.

Tên class trong source code không cho biết toàn bộ bean definition cuối cùng. Một dependency mới có thể thêm auto-configuration; một profile hoặc property có thể làm bean được đăng ký hoặc bỏ qua.

### Kiểm tra BeanDefinition

Với Spring, có thể dùng ConfigurableListableBeanFactory để xem các tên bean phù hợp với một type và metadata của definition:

~~~java
ConfigurableListableBeanFactory factory =
    ((ConfigurableApplicationContext) context).getBeanFactory();

String[] names =
    factory.getBeanNamesForType(
        PricingService.class,
        true,
        false
    );

for (String name : names) {
    BeanDefinition definition =
        factory.getBeanDefinition(name);

    log.info(
        "beanName={}, beanClass={}, factoryBean={}, factoryMethod={}, scope={}, primary={}, resource={}",
        name,
        definition.getBeanClassName(),
        definition.getFactoryBeanName(),
        definition.getFactoryMethodName(),
        definition.getScope(),
        definition.isPrimary(),
        definition.getResourceDescription()
    );
}
~~~

Đây là ví dụ minh họa; cần kiểm tra loại ApplicationContext và FactoryBean trong ứng dụng cụ thể. Tham số allowEagerInit=false tránh khởi tạo sớm FactoryBean chỉ để dò kiểu, nhưng có thể bỏ sót sản phẩm nếu factory không khai báo object type trước khi khởi tạo. Nếu cần danh sách đầy đủ, hãy cân nhắc trade-off này trong môi trường kiểm soát.

### Phân biệt FactoryBean với sản phẩm của nó

Trong Spring, nếu bean được tạo bởi FactoryBean, tra cứu bằng tên bean thông thường thường trả về object sản phẩm mà factory tạo ra. Dùng tiền tố & trước bean name để yêu cầu chính FactoryBean. Khi điều tra, cần ghi rõ đang xem factory hay sản phẩm; hai object có thể có class, lifecycle và proxy khác nhau.

Ví dụ minh họa:

~~~java
Object product = context.getBean("pricingClient");
Object factory = context.getBean("&pricingClient");

log.info("productType={}", product.getClass().getName());
log.info("factoryType={}", factory.getClass().getName());
~~~

Không phải mọi bean đều là FactoryBean. Chỉ dùng quy ước này khi definition thực sự được tạo bởi một FactoryBean.

### Đọc metadata trước khi lấy instance

Để điều tra cấu hình, ưu tiên xem BeanDefinition trước. Gọi context.getBean(name) có thể khởi tạo lazy bean, chạy constructor, gọi factory method hoặc kích hoạt kết nối tới hệ thống ngoài. Việc “chỉ kiểm tra” có thể tạo side effect.

Nếu cần lấy instance, hãy làm trong môi trường test hoặc một diagnostic path được kiểm soát, và biết rõ bean có khởi tạo tài nguyên hay không.

### Những trường metadata cần xem

- Bean name và alias.
- Bean class hoặc predicted type.
- Factory bean và factory method.
- Resource/configuration source.
- Scope: singleton, prototype, request, session hoặc custom.
- Primary flag.
- Qualifier metadata.
- Lazy initialization.
- Depends-on và dependency chain nếu cần.

Không phải metadata nào cũng có sẵn dưới dạng một field đơn giản. Qualifier, condition và nguồn đăng ký có thể cần xem qua các API hoặc report tương ứng.

## 4. Hiểu cách Spring chọn bean khi inject

Giả sử có hai implementation:

~~~java
public interface PricingService {
    Price quote(Order order);
}

@Service
class StandardPricingService implements PricingService {
    // ...
}

@Service
@Primary
class DiscountPricingService implements PricingService {
    // ...
}
~~~

Nếu inject một PricingService đơn lẻ mà không có qualifier khác, @Primary thường khiến DiscountPricingService được ưu tiên trong nhóm candidate phù hợp.

### Qualifier giới hạn candidate

~~~java
@Service
class CheckoutFacade {
    private final PricingService pricingService;

    CheckoutFacade(
        @Qualifier("standardPricingService")
        PricingService pricingService
    ) {
        this.pricingService = pricingService;
    }
}
~~~

Qualifier giúp chọn bean theo metadata/qualifier tương ứng. Không nên nghĩ @Primary luôn thắng mọi qualifier; qualifier được dùng để thu hẹp candidate trước khi áp dụng quy tắc phân giải còn lại.

### @Primary không phải quy tắc sắp xếp mọi collection

Khi inject List<PricingService> hoặc Map<String, PricingService>, container thường đưa các bean phù hợp vào collection. @Primary chủ yếu giúp phân giải một dependency đơn lẻ; thứ tự collection có thể phụ thuộc @Order, Ordered hoặc thứ tự đăng ký.

Đừng dùng @Primary để suy ra processor đầu tiên trong một chain.

### @Order và thứ tự

@Order/Ordered có thể ảnh hưởng đến thứ tự trong một số collection injection hoặc cơ chế sắp xếp của framework. Nó không phải cam kết chung rằng mọi bean được gọi theo thứ tự đó trong mọi API.

Hãy kiểm tra nơi collection được sử dụng và nơi chain được tạo. Router có thể sort lại, filter candidate hoặc chọn đúng một implementation dựa trên điều kiện.

### Profiles và conditions

@Profile, @ConditionalOnProperty, @ConditionalOnClass và các condition khác có thể quyết định bean có tồn tại trong context hay không.

Nếu implementation dự kiến không xuất hiện:

1. Xác nhận profile đang active.
2. Xem property thực tế sau khi áp dụng thứ tự nguồn cấu hình.
3. Kiểm tra dependency/classpath liên quan.
4. Xem condition evaluation report nếu dùng Spring Boot.
5. Kiểm tra bean có bị thay thế hoặc loại trừ bởi cấu hình khác không.

Đừng chỉ đọc file YAML mặc định. Giá trị thực tế có thể bị override bởi environment variable, command-line argument, config server, profile-specific file hoặc test property.

## 5. Dùng Spring Boot Actuator và condition report

Trong ứng dụng Spring Boot, một số endpoint Actuator (thường có đường dẫn dưới /actuator/) có thể giúp quan sát context:

- beans: danh sách bean và quan hệ phụ thuộc được container báo cáo.
- conditions: kết quả đánh giá auto-configuration conditions.
- mappings: các handler mapping của web application.
- configprops: các configuration properties đã bind.

Các endpoint phải được bật/expose phù hợp và bảo vệ bằng authentication/authorization. Không mở chúng công khai trong production nếu chưa đánh giá rủi ro lộ cấu hình, classpath hoặc cấu trúc nội bộ.

Condition report đặc biệt hữu ích khi một auto-configuration không tạo bean như mong đợi. Nó cho biết condition nào match hoặc không match, giúp tìm lý do thay vì đoán từ class annotation.

### Khi endpoint không được bật

Không nên bật toàn bộ endpoint chỉ để điều tra tạm thời trên production. Có thể:

- Dùng profile diagnostic trong môi trường staging.
- Bật có thời hạn và giới hạn network access.
- Dùng log startup có chọn lọc.
- Dùng test ApplicationContext để kiểm tra wiring.
- Tạo diagnostic command chỉ xuất metadata cần thiết.

Sau khi điều tra, thu hồi cấu hình tạm thời và xác nhận endpoint nhạy cảm không còn được expose.

## 6. Xác định object được inject có phải proxy không

Một bean được inject có thể là proxy. Class runtime của reference vì vậy không nhất thiết là class target.

Spring AOP thường dùng:

- JDK dynamic proxy khi proxy interface.
- CGLIB subclass proxy khi cần proxy class hoặc cấu hình yêu cầu.

Các cơ chế proxy khác cũng có thể đến từ framework, thư viện client hoặc code ứng dụng.

### Kiểm tra proxy bằng API Spring

~~~java
Object bean = context.getBean("pricingService");

Class<?> runtimeClass = bean.getClass();
Class<?> targetClass = AopUtils.getTargetClass(bean);

log.info("runtimeClass={}", runtimeClass.getName());
log.info("targetClass={}", targetClass.getName());
log.info("isAopProxy={}", AopUtils.isAopProxy(bean));
log.info("isJdkProxy={}", AopUtils.isJdkDynamicProxy(bean));
log.info("isCglibProxy={}", AopUtils.isCglibProxy(bean));
~~~

AopUtils.getTargetClass giúp xác định target class trong nhiều trường hợp Spring AOP. Với proxy tùy biến hoặc target source phức tạp, kết quả có thể cần được đối chiếu với cấu hình và runtime trace.

Không nên dùng bean.getClass() rồi kết luận ngay implementation nghiệp vụ là class đó.

### Xem advisor/interceptor trên proxy

Với Spring proxy triển khai Advised, có thể xem các advisor:

~~~java
if (bean instanceof Advised advised) {
    for (Advisor advisor : advised.getAdvisors()) {
        log.info(
            "advisor={}, advice={}",
            advisor.getClass().getName(),
            advisor.getAdvice().getClass().getName()
        );
    }
}
~~~

Advisor cho biết những advice nào được cấu hình trên proxy. Nó chưa chứng minh tất cả advice đã chạy cho một method cụ thể; pointcut có thể không match method đó.

### Không tùy tiện lấy target object

Một số TargetSource tạo target theo request, thread hoặc lần gọi. Việc lấy target thủ công có thể làm thay đổi vòng đời, lấy nhầm instance hoặc cần release target đúng cách.

Để điều tra thông thường, hãy ưu tiên AopUtils, advisor metadata và trace của lời gọi. Chỉ truy cập target trực tiếp khi hiểu rõ TargetSource và đang ở môi trường kiểm soát.

## 7. Vì sao proxy có thể làm hành vi khác dự kiến?

Proxy thường thêm hành vi trước/sau lời gọi:

- Transaction boundary.
- Security check.
- Cache lookup.
- Retry.
- Metrics/tracing.
- Async dispatch.
- Lazy loading.
- Circuit breaker.

Một lời gọi có thể trả kết quả từ cache mà không chạy target. Một lời gọi khác có thể bị từ chối ở security interceptor. Một lời gọi async có thể được chuyển sang executor.

### Self-invocation có thể bỏ qua proxy

Với proxy-based AOP, khi một method trong target gọi trực tiếp method khác trên cùng this, lời gọi nội bộ thường không đi qua proxy. Vì vậy, annotation như @Transactional hoặc @Async trên method được gọi nội bộ có thể không được áp dụng như mong đợi.

~~~java
@Service
class OrderService {
    public void placeOrder() {
        this.persistOrder(); // lời gọi nội bộ, thường bỏ qua proxy
    }

    @Transactional
    public void persistOrder() {
        // ...
    }
}
~~~

Nếu transaction boundary phải có hiệu lực, có thể tách method sang bean khác, gọi qua proxy được inject hoặc dùng cơ chế phù hợp với kiến trúc. Không nên chỉ thêm annotation rồi giả định interception chắc chắn xảy ra.

### Kiểm tra method có được intercept không

- Xác nhận object được gọi là proxy.
- Xác nhận pointcut match method.
- Kiểm tra visibility và khả năng override của method.
- Kiểm tra thứ tự advisor.
- Kiểm tra self-invocation.
- Kiểm tra proxy type và giới hạn của JDK/CGLIB.
- Kiểm tra có nhiều proxy lồng nhau hay không.

Với CGLIB, class/method final và method không thể override có thể hạn chế khả năng proxy. Với JDK proxy, consumer thường gọi qua interface được proxy. Chi tiết phụ thuộc cấu hình Spring và loại proxy.

## 8. Truy vết decorator và wrapper ngoài Spring

Không phải mọi wrapper đều là Spring AOP proxy. Một service có thể được bọc bằng decorator thủ công:

~~~java
PricingService measured =
    new MetricsPricingService(
        new CachedPricingService(
            new DiscountPricingService()
        )
    );
~~~

Hoặc dùng:

- HTTP client wrapper.
- Retry decorator.
- Caching adapter.
- Lazy proxy.
- Transaction wrapper do thư viện tạo.
- Dynamic proxy qua java.lang.reflect.Proxy.
- Bytecode instrumentation agent.

### Cách nhận diện

1. Kiểm tra runtime class và interfaces.
2. Xem constructor/factory tạo object.
3. Tìm nơi wrap implementation bằng decorator.
4. Dùng debugger breakpoint tại entry point và target.
5. Ghi span/log khi wrapper chuyển tiếp lời gọi.
6. Xem stack trace đã rút gọn nhưng giữ nguyên causal chain khi cần.

Tên class có thể chứa Proxy, Enhancer, $$ hoặc Decorator, nhưng không nên dựa duy nhất vào quy ước đặt tên. Một số proxy được tạo bằng bytecode có tên khó đọc; một số decorator có tên hoàn toàn bình thường.

### Wrapper có thể không gọi target

Cache hit có thể trả kết quả ngay. Circuit breaker có thể từ chối lời gọi. Retry wrapper có thể gọi target nhiều lần. Fallback wrapper có thể gọi implementation dự phòng.

Do đó, câu hỏi “bean nào được inject?” khác với “target nào đã được gọi trong lần request này?”.

## 9. Xác định processor nào thực sự chạy

Một hệ thống khai báo thường có nhiều processor có cùng interface:

~~~java
interface RuleProcessor {
    boolean supports(Rule rule, Context context);
    Result process(Rule rule, Context context);
}
~~~

Container có thể inject tất cả processor vào một router. Router quyết định processor dựa trên loại rule, capability, priority, tenant hoặc dữ liệu đầu vào.

### Đăng ký processor không đồng nghĩa processor được chọn

Có thể có năm processor trong context nhưng chỉ một processor xử lý một rule cụ thể. Một processor có thể được đăng ký nhưng:

- supports() trả false.
- Bị loại bởi feature flag.
- Không phù hợp dialect/version.
- Có priority thấp hơn.
- Bị router chọn fallback khác.
- Chỉ được dùng cho một loại tenant hoặc workload.

Method supports nên là phép kiểm tra thuần, xác định và không tạo side effect. Nếu nó gọi mạng, sửa state hoặc phụ thuộc vào clock không được cố định, kết quả selection có thể thay đổi giữa các lần kiểm tra và rất khó tái hiện.

### Log quyết định lựa chọn

Một router nên có thể giải thích:

~~~text
processor.selection
  traceId=8f3a...
  ruleType=shipping-policy
  candidates=StandardProcessor,RegionalProcessor,LegacyProcessor
  rejected.StandardProcessor=unsupported-region
  selected=RegionalProcessor
  selectionReason=region=VN and capability=regional
~~~

Đừng chỉ log selected=RegionalProcessor. Lý do loại candidate thường là phần quan trọng nhất khi kết quả bất ngờ.

### Ví dụ router có quyết định tường minh

~~~java
RuleProcessor selectProcessor(
    Rule rule,
    Context context,
    List<RuleProcessor> processors
) {
    List<RuleProcessor> supported = processors.stream()
        .filter(processor -> processor.supports(rule, context))
        .toList();

    return supported.stream()
        .max(Comparator.comparingInt(
            processor -> processor.priority(rule, context)))
        .orElseThrow(() ->
            new NoProcessorFoundException(rule.type()));
}
~~~

Trong code thật, cần quy định tie-breaker rõ ràng nếu nhiều processor có cùng priority. Nếu không, kết quả có thể phụ thuộc thứ tự collection hoặc registration.

### Kiểm tra wiring và selection bằng test

Với Spring, một test context có thể xác nhận bean mong đợi được inject và proxy vẫn được tạo:

~~~java
@SpringBootTest
class PricingWiringTest {
    @Autowired
    PricingService pricingService;

    @Test
    void selectsDiscountPricingService() {
        assertEquals(
            DiscountPricingService.class,
            AopUtils.getTargetClass(pricingService)
        );
    }
}
~~~

Nếu ứng dụng không dùng Spring Boot, có thể dùng test ApplicationContext phù hợp. Test này khóa lựa chọn bean; một test riêng cần gọi method qua proxy và xác nhận transaction/security/cache hoặc advice quan trọng thực sự có hiệu lực.

Với processor router, dùng fake processor có ID rõ ràng để kiểm tra candidate bị loại, processor được chọn và tie-breaker. Đừng chỉ assert kết quả cuối nếu nhiều đường thực thi có thể tình cờ cho cùng một kết quả.

### Quan sát cả processor chain

Nếu nhiều processor chạy nối tiếp, ghi:

- Processor ID/name và version.
- Thứ tự thực thi.
- Điều kiện supports.
- Input/output type hoặc schema version.
- Thời gian chạy.
- Kết quả continue/stop/skip.
- Lỗi và retry.
- Processor nào tạo ra kết quả cuối.

Không ghi toàn bộ payload nếu payload chứa thông tin nhạy cảm. Có thể dùng record ID, schema version, kích thước và fingerprint đã được kiểm soát.

## 10. Xác định DSL engine, query planner hoặc constraint solver

Trong hệ thống khai báo, cùng một đặc tả có thể được thực thi bởi nhiều backend:

- Interpreter trực tiếp trên AST.
- Compiler tạo bytecode hoặc Java.
- SQL generator và database.
- Rule engine.
- Query planner.
- Constraint solver.
- Remote execution service.

Việc có một engine trên classpath không chứng minh nó được chọn. Selection có thể dựa trên dialect, capability, kích thước input, cấu hình, feature flag hoặc fallback.

### Phân biệt engine được cấu hình và engine được dùng

| Mức | Ví dụ |
|---|---|
| Dependency có mặt | Có thư viện solver trong classpath |
| Provider đăng ký | Solver provider được ServiceLoader phát hiện |
| Provider đủ điều kiện | Provider hỗ trợ constraint type cần dùng |
| Provider được chọn | Factory chọn solver X cho request |
| Backend thực thi | Solver X dùng thuật toán hoặc native backend Y |
| Plan thực tế | Request chạy theo plan P với strategy Z |

Log chỉ ghi tên dependency hoặc bean không đủ để chứng minh backend thực thi cuối cùng.

### Ghi thông tin selection và execution

Một execution record hữu ích có thể gồm:

~~~text
specId: shipping-policy
specVersion: 12
engineProvider: sql-engine
engineVersion: 4.2
dialect: PostgreSQL
planner: cost-based
planId: plan-91
fallbackUsed: false
~~~

Với constraint solver, có thể ghi:

~~~text
solverProvider: constraint-solver-x
solverVersion: 2.8
backend: CP-SAT
modelId: model-17
searchStrategy: default
termination: OPTIMAL
~~~

Các trường phải lấy từ runtime thực tế. Không suy ra backend chỉ từ cấu hình nếu provider có thể tự chọn backend khác.

### Selection có thể xảy ra theo từng request

Một request nhỏ có thể dùng interpreter, request lớn dùng compiled plan. Một dialect PostgreSQL có thể dùng SQL backend, dialect khác dùng interpreter. Một constraint model có thể chuyển từ solver A sang solver B khi vượt capability.

Vì vậy, quan sát startup configuration chỉ trả lời “ứng dụng có thể dùng gì”. Cần ghi quyết định selection ở runtime cho từng execution hoặc nhóm execution.

## 11. Đọc Explain Plan và Actual Execution

Với SQL, query planner có thể biến câu truy vấn thành plan:

- Scan hoặc index scan.
- Join strategy.
- Filter và projection.
- Aggregate.
- Sort.
- Parallel operation.

Explain plan cho biết kế hoạch được chọn. Actual execution metrics cho biết điều gì đã xảy ra khi chạy, chẳng hạn số hàng thực tế, thời gian, buffer hoặc spill.

### Estimated plan khác actual plan

Optimizer có thể ước lượng cardinality và cost. Nếu ước lượng sai, plan có thể chọn join strategy kém. So sánh:

- Estimated rows với actual rows.
- Estimated cost với thời gian thực.
- Index dự kiến dùng với index thực tế.
- Filter selectivity.
- Sort/hash spill.
- Parallel workers thực tế.

Không phải mọi database đều cung cấp cùng định dạng hoặc cùng chi tiết. Một số lệnh explain có thể thực thi query; cần đọc tài liệu của database trước khi dùng trên production.

### Explain cho DSL/constraint

Một DSL engine có thể cung cấp:

- AST hoặc normalized AST.
- Typed expression.
- Lowered IR.
- Optimization decisions.
- Generated SQL/code.
- Chosen provider/backend.
- Execution statistics.

Với constraint solver, explain có thể cho biết số biến, miền giá trị, constraint count, presolve, search strategy, incumbent, bound và termination reason.

Một explain hữu ích cần trả lời không chỉ “engine nào” mà còn “vì sao engine chọn plan này và plan đã làm gì”.

## 12. Tạo execution trace xuyên qua các lớp

Log rời rạc khó nối khi request chạy đồng thời. Distributed tracing hoặc structured spans giúp gắn từng bước vào cùng trace.

Ví dụ cây span:

~~~text
checkout.request
  pricing.resolve-bean
  pricing.proxy.invoke
    security.check
    transaction.begin
    pricing.target.quote
      processor.select
      processor.regional.apply
      dsl.compile
      engine.select
      sql.execute
    transaction.commit
~~~

Tên span là ví dụ. Hệ thống thực tế nên dùng tên ổn định, ngắn và không chứa ID người dùng hoặc payload nhạy cảm.

### Thuộc tính span hữu ích

- Bean name hoặc component ID.
- Runtime class và target class đã rút gọn.
- Proxy type.
- Advisor/interceptor ID.
- Processor ID/version.
- Engine/provider/version.
- Plan ID hoặc model ID.
- Decision reason.
- Duration và outcome.
- Retry count/fallback flag.

Không đưa giá trị cardinality cao như raw order ID vào metric label. ID có thể phù hợp với trace/log có kiểm soát, nhưng metric label nên dùng dimension hữu hạn.

### Truy vết lỗi theo causal chain

Khi lỗi xảy ra, giữ:

- Exception type và error code.
- Component/span nơi lỗi phát sinh.
- Component gọi nó.
- Retry/fallback trước khi lỗi cuối cùng được trả.
- Root cause nếu có.
- Source location hoặc rule ID liên quan.

Đừng chỉ log exception ở mọi lớp. Ghi trùng lặp nhiều stack trace có thể làm khó tìm lỗi gốc và tăng chi phí log.

## 13. Dùng debugger để xác nhận đường thực thi

Khi trace chưa đủ, debugger giúp kiểm tra object và call stack trực tiếp.

Một quy trình:

1. Đặt breakpoint tại entry point.
2. Quan sát object reference được inject.
3. Kiểm tra runtime class và interfaces.
4. Bước qua proxy hoặc wrapper.
5. Xem advisor/interceptor nào thực sự chạy.
6. Đặt breakpoint tại target method.
7. Theo dõi processor selection và engine provider.
8. Kiểm tra plan/solver instance tại thời điểm execute.
9. Ghi lại điều kiện selection và kết quả.

### Conditional breakpoint

Nếu chỉ một request tái hiện lỗi, dùng condition dựa trên request ID hoặc input key đã được phép sử dụng trong môi trường debug. Tránh dừng mọi request trong production.

### Remote debugging

Remote debugger có thể dừng thread và làm thay đổi timing, timeout hoặc lock contention. Chỉ dùng khi môi trường và tác động đã được đánh giá. Với lỗi concurrency, tracing và event capture có thể ít xâm lấn hơn.

### Không đánh giá hành vi chỉ từ một lần step-through

Debugger thay đổi timing và có thể che race condition. Sau khi tìm được nguyên nhân, hãy viết test tái hiện tự động và kiểm chứng lại khi không có debugger.

## 14. Phân biệt cấu hình mong muốn và cấu hình hiệu lực

Ứng dụng có thể có nhiều nguồn cấu hình:

- Default trong code.
- File cấu hình chung.
- File theo profile.
- Environment variable.
- Command-line argument.
- Config server hoặc secret/config store.
- Test override.
- Runtime refresh.

Giá trị trong một file không nhất thiết là giá trị hiệu lực.

### Chẩn đoán property thực tế

Với Spring Boot, có thể xem bound configuration properties hoặc property sources trong môi trường kiểm soát. Cần biết thứ tự ưu tiên property source của phiên bản và cách ứng dụng bind/refresh.

Khi một engine không được chọn:

1. Ghi giá trị hiệu lực của property liên quan.
2. Xác định property source đã cung cấp giá trị.
3. Xem profile active.
4. Kiểm tra condition report.
5. Xác nhận bean/provider đã được đăng ký.
6. Ghi quyết định selection của factory/router.

### Runtime refresh

Một số hệ thống có thể refresh cấu hình khi ứng dụng đang chạy. Khi đó, hai request liên tiếp có thể chọn engine khác nhau dù cùng chạy trên một instance.

Gắn configuration version hoặc snapshot ID vào execution record để biết request đã dùng cấu hình nào.

Không log secret hoặc toàn bộ configuration object. Chỉ xuất các property cần chẩn đoán sau khi loại bỏ giá trị nhạy cảm.

## 15. Phân biệt selection lỗi với execution lỗi

Một kết quả sai có thể xuất phát từ hai nhóm nguyên nhân:

**Selection lỗi:** chọn sai bean, processor, engine, dialect hoặc solver.

**Execution lỗi:** chọn đúng thành phần nhưng thành phần thực thi sai do bug, input, plan, state hoặc dependency.

Ví dụ:

| Triệu chứng | Hướng điều tra |
|---|---|
| Dùng pricing cũ thay vì pricing mới | Qualifier, Primary, profile, condition, bean override |
| Transaction không mở | Proxy, pointcut, self-invocation, advisor |
| Processor không chạy | Router predicate, priority, feature flag |
| SQL dialect sai | Engine provider selection, datasource metadata |
| Solver trả kết quả khác mong đợi | Model translation, solver backend, termination status |
| Fallback luôn được dùng | Capability check, provider error, fallback policy |
| Cache trả dữ liệu cũ | Cache key, TTL, invalidation, cache advisor |

Hãy ghi lại thành phần đã chọn trước khi kiểm tra logic nội bộ của nó. Nếu selection sai, sửa thuật toán của target có thể không giải quyết vấn đề.

## 16. Một quy trình chẩn đoán từ triệu chứng đến bằng chứng

### Bước 1: Tái hiện có kiểm soát

Ghi request ID, input snapshot, version policy, profile và property version. Dùng test/staging nếu có thể.

### Bước 2: Kiểm tra thành phần đã đăng ký

Xem bean definitions, provider registry, classpath và condition report. Phân biệt candidate với selected component.

### Bước 3: Kiểm tra object thực tế

Ghi bean name, runtime class, target class, scope và proxy type. Không gọi target thủ công nếu chưa hiểu TargetSource.

### Bước 4: Kiểm tra wrapper và interceptor

Xác nhận advisor, decorator, cache, retry, transaction, security và async dispatch có áp dụng cho method đó không.

### Bước 5: Kiểm tra routing

Ghi tất cả candidate, lý do reject, priority, tie-breaker và selected processor.

### Bước 6: Kiểm tra engine/backend

Ghi provider/version, dialect, plan/model ID, backend, fallback và termination reason.

### Bước 7: Kiểm tra kết quả thực thi

Đối chiếu input/output, explain plan, actual metrics, state và source/rule origin.

### Bước 8: Tạo regression test

Tạo test kiểm tra đúng bean/processor/backend và kết quả mong đợi. Nếu lỗi phụ thuộc cấu hình, test cả các profile/condition quan trọng.

## 17. Thiết kế diagnostic interface an toàn

Một hệ thống phức tạp có thể cung cấp diagnostic report cho mỗi execution:

~~~json
{
  "traceId": "8f3a...",
  "component": {
    "beanName": "pricingService",
    "targetClass": "DiscountPricingService",
    "proxyType": "JDK"
  },
  "routing": {
    "selectedProcessor": "RegionalDiscountProcessor",
    "reason": "region-capability-match"
  },
  "execution": {
    "engine": "sql-engine",
    "version": "4.2",
    "dialect": "PostgreSQL",
    "planId": "plan-91",
    "fallback": false
  },
  "outcome": "SUCCESS"
}
~~~

Report là ví dụ minh họa. Nó nên được thiết kế có schema/version và chỉ chứa metadata cần thiết.

### Nguyên tắc bảo vệ

- Chỉ người có quyền vận hành hoặc debug mới xem được.
- Không xuất credential, token, secret hoặc raw connection string.
- Không đưa payload nhạy cảm vào log mặc định.
- Giới hạn thời gian lưu trace/debug data.
- Giới hạn cardinality và dung lượng.
- Có audit cho việc truy cập diagnostic endpoint.
- Không expose Actuator hoặc debug endpoint rộng rãi ra Internet.
- Tắt verbose tracing sau khi điều tra nếu nó không cần cho vận hành thường xuyên.

### Chọn mức chi tiết theo môi trường

| Môi trường | Mức quan sát phù hợp |
|---|---|
| Local development | Runtime class, proxy, stack trace, plan chi tiết |
| Test/CI | Component IDs, selection reason, assertions, deterministic trace |
| Staging | Structured logs, sampled traces, condition report |
| Production | Metrics, trace sampling, error summaries, diagnostics có kiểm soát |

Không cần ghi toàn bộ execution plan ở mọi request production nếu chi phí hoặc độ nhạy dữ liệu quá cao. Có thể bật chi tiết theo sampling hoặc cho một trace cụ thể.

## 18. Những sai lầm thường gặp

### Nhìn annotation rồi kết luận bean được dùng

Annotation chỉ là một phần đầu vào của container. Profile, condition, qualifier, auto-configuration và runtime registration cũng ảnh hưởng kết quả.

### Nhìn runtime class rồi kết luận target

Class hiển thị có thể là JDK proxy, CGLIB proxy hoặc decorator. Hãy xem target class và call path.

### Coi @Primary là thứ tự processor

Primary hỗ trợ chọn một dependency; collection injection và router có quy tắc riêng.

### Coi advisor tồn tại là advisor đã chạy

Pointcut có thể không match method. Cần xác nhận span, breakpoint hoặc instrumentation tại invocation.

### Quên self-invocation

Method gọi method khác trên cùng target có thể bỏ qua proxy-based advice. Kiểm tra call path thực tế.

### Chỉ log engine ở startup

Factory có thể chọn backend theo từng request. Ghi provider và plan tại execution boundary.

### Không ghi lý do reject candidate

Chỉ ghi processor được chọn khiến việc hiểu vì sao processor khác không chạy trở nên khó khăn.

### Dùng debug endpoint không kiểm soát

Bean/configuration report có thể tiết lộ thông tin nội bộ. Cần authentication, network restriction và thời hạn bật.

### Debug bằng cách thay đổi cấu hình ngay trên production

Thay đổi có thể tác động các request khác và làm mất khả năng tái hiện. Hãy ghi snapshot cấu hình trước, thử trong staging hoặc dùng feature flag có kiểm soát.

## 19. Checklist review

- Đã xác định request/trace ID tái hiện hành vi chưa?
- Bean definition đến từ configuration hoặc factory nào?
- Có bao nhiêu candidate cho dependency?
- Qualifier, Primary, profile và condition có giá trị hiệu lực nào?
- Bean instance được inject có phải proxy/decorator không?
- Target class thực tế là gì?
- Advisor/interceptor nào được cấu hình và cái nào thực sự chạy?
- Có self-invocation hoặc async dispatch không?
- Processor/router đã đánh giá những candidate nào?
- Vì sao từng candidate bị loại?
- Tie-breaker và priority có xác định không?
- Engine/provider/backend nào được chọn cho execution cụ thể?
- Có plan/model ID và version không?
- Có fallback hoặc retry không?
- Explain/actual execution có xác nhận đường chạy không?
- Log/trace có liên kết được toàn bộ call chain không?
- Diagnostic data có tránh lộ secret và payload nhạy cảm không?
- Có regression test khóa lại lựa chọn và hành vi mong đợi không?

## Kết luận

Để xác định bean, proxy, processor hoặc bộ giải đang thực thi thực tế, hãy lần từ bean definition qua instance được inject, proxy/decorator, target, router và engine/backend cuối cùng. Trong Spring, qualifier, @Primary, profile, condition và auto-configuration quyết định candidate; proxy và advisor có thể thay đổi đường gọi; processor router và engine factory có thể lựa chọn động theo từng request. Vì vậy, cần phân biệt thành phần được đăng ký, thành phần đủ điều kiện, thành phần được chọn và thành phần thực sự chạy. Gắn bean/target/proxy identity, selection reason, engine version, plan ID và outcome vào trace giúp biến suy đoán thành bằng chứng. Kết hợp metadata inspection, condition report, debugger, explain plan và regression test sẽ giúp tìm đúng lớp gây lỗi mà vẫn kiểm soát side effects và bảo vệ thông tin nội bộ.
