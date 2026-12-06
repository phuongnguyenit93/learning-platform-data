# Cơ chế proxy, lời gọi nội bộ và tình huống giao dịch không hoạt động

Một method có `@Transactional` vẫn có thể chạy mà không tạo giao dịch như dự định. Nguyên nhân thường không nằm ở database, mà ở đường gọi: đối tượng không do Spring quản lý, lời gọi không đi qua proxy hoặc method nằm ngoài khả năng interception của loại proxy đang dùng.

Trong Spring Data JPA, tình huống còn dễ gây nhầm vì repository có thể tự có transaction. Dữ liệu vẫn được lưu, khiến người viết mã tưởng service transaction đang hoạt động, nhưng nhiều bước trong use case không thật sự nằm trong cùng một ranh giới rollback.

Bài này lấy Spring Framework 6.2, Spring Data JPA 3.5 và transaction JPA dạng imperative làm mốc. Các ví dụ tập trung vào proxy mode thông thường, không mặc định sử dụng AspectJ weaving hoặc reactive transaction.

## 1. @Transactional là metadata cần hạ tầng xử lý

Annotation không tự sửa bytecode method để mở transaction trong mọi lời gọi Java. Trong proxy mode, Spring sử dụng hạ tầng AOP và transaction interceptor để áp dụng metadata ở những lời gọi được intercept.

Luồng tổng quát:

```text
Caller
   |
   v
Spring proxy của service
   |
   v
Transaction interceptor
   |
   +--> xác định transaction manager và thuộc tính
   +--> mở transaction hoặc tham gia scope hiện có
   |
   v
Method trên target object
   |
   v
Interceptor xử lý kết quả / exception
   |
   v
Commit hoặc rollback theo transaction và quy tắc áp dụng
```

Hạ tầng phải được kích hoạt, bean và transaction manager phải được cấu hình đúng, đồng thời lời gọi phải đi qua đường có advice. Spring Boot với starter và điều kiện phù hợp có thể tự cấu hình phần này; chỉ nhìn thấy dependency hoặc annotation chưa đủ để kết luận toàn bộ đường gọi đúng.

Spring Framework mô tả annotation như metadata, với proxy mode chỉ xử lý những lời gọi đi vào qua proxy tương ứng. [Spring Framework 6.2: Using Transactional](https://docs.spring.io/spring/reference/6.2/data-access/transaction/declarative/annotations.html).

## 2. Đối tượng được inject và target object khác vai trò

Giả sử controller hoặc service khác nhận `OrderService` qua constructor injection:

```java
@Service
public class OrderService {

    @Transactional
    public void placeOrder() {
        // Thao tác JPA của use case.
    }
}
```

Reference được inject có thể là proxy quản lý transaction, không chỉ là instance `OrderService` thuần. Caller gọi `placeOrder()` qua reference đó, interceptor có cơ hội chạy.

Nhưng nếu mã tự tạo:

```java
OrderService service = new OrderService();
service.placeOrder();
```

thì object này không tự có transaction proxy do Spring tạo. Đoạn `new` chỉ minh họa sự khác nhau; trong service thật có dependency, constructor còn cần những đối số tương ứng.

Không giải quyết bằng cách thêm nhiều annotation lên một object vẫn được tạo ngoài container. Cần đưa đối tượng và đường gọi vào hạ tầng thích hợp hoặc dùng transaction lập trình có chủ đích.

Một method Java vẫn được thực thi bình thường khi không có advice. Vì vậy, chương trình có thể không báo lỗi ngay mà chỉ thể hiện sai ranh giới giao dịch khi xảy ra thất bại giữa chừng.

## 3. Self-invocation bỏ qua advice của method bên trong

Ví dụ:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderWorkflow {

    public void submit() {
        persistOrder();
    }

    @Transactional
    public void persistOrder() {
        // Các thao tác cần nằm trong transaction.
    }
}
```

Nếu caller không có transaction và gọi `submit()` trên proxy:

```text
Caller -> proxy.submit -> target.submit
                              |
                              v
                         target.persistOrder
                         lời gọi nội bộ qua this
```

Lời gọi `persistOrder()` bên trong target không quay lại proxy. Transaction advice gắn với method đó không có cơ hội tạo scope theo annotation.

Viết `this.persistOrder()` tường minh hay chỉ `persistOrder()` đều là lời gọi nội bộ theo cùng nguyên tắc. Đổi method sang public cũng không làm một lời gọi nội bộ tự đi qua proxy.

Spring AOP nêu rõ self-invocation qua reference `this`, dù tường minh hay ngầm định, bỏ qua advice. [Spring Framework: Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/6.2/core/aop/proxying.html).

## 4. Bỏ qua annotation không có nghĩa chắc chắn không có transaction

Xét trường hợp khác:

```java
@Transactional
public void submit() {
    persistOrder();
}

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void persistOrder() {
    // ...
}
```

Nếu `submit()` được gọi qua proxy, một transaction ngoài đã được tạo hoặc tham gia theo cấu hình. Lời gọi nội bộ vẫn thực thi trong call stack đó, nên phần việc bên trong có thể đang ở transaction ngoài.

Điều bị bỏ qua là **advice và thuộc tính của method nội bộ**, không phải một thao tác tự động tắt transaction đã có.

Trong ví dụ, không được mặc định có `REQUIRES_NEW` độc lập chỉ vì method bên trong có annotation đó. Nó có thể vẫn dùng transaction ngoài do không qua interceptor lần nữa.

| Cách gọi | Có scope ngoài? | Ý nghĩa cần hiểu |
|---|---|---|
| Caller -> proxy của method transactional | Tùy caller | Advice xử lý metadata của method được gọi. |
| Method không transactional -> method nội bộ có annotation | Không có scope khác | Annotation nội bộ không tự tạo transaction trong proxy mode. |
| Method transactional -> method nội bộ có annotation khác | Đã có transaction ngoài | Công việc có thể chạy trong transaction ngoài; thuộc tính nội bộ không tự được áp dụng. |
| Bean A -> proxy Bean B có method transactional | Tùy propagation | Có cơ hội áp dụng metadata của Bean B. |

Khi chẩn đoán, cần hỏi “thuộc tính transaction nào được áp dụng và ở ranh giới nào?”, thay vì chỉ tìm một boolean báo có transaction.

## 5. Repository tự có transaction có thể che lỗi service

Giả sử use case tạo đơn rồi thực hiện một bước có thể thất bại. Mã rút gọn:

```java
@Service
public class OrderWorkflow {

    private final PurchaseOrderRepository repository;

    public OrderWorkflow(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    public void submit(String number) {
        saveThenFail(number);
    }

    @Transactional
    public void saveThenFail(String number) {
        repository.save(new PurchaseOrder(number));
        throw new IllegalStateException("Later step failed");
    }
}
```

`PurchaseOrder` và repository là các kiểu nghiệp vụ của ứng dụng; ví dụ chỉ trình bày đường gọi. Giả định caller không có transaction ngoài và repository dùng cấu hình transaction mặc định thích hợp.

Luồng có thể là:

```text
submit không có service transaction
       |
       v
self-call saveThenFail: annotation bị bỏ qua
       |
       v
repository.save đi qua repository proxy
       |
       v
repository mở và hoàn tất transaction riêng
       |
       v
service ném exception sau khi repository đã trả về
```

Hàng đơn có thể đã được commit trước lỗi ở bước sau. Runtime exception lúc này không thể quay ngược thời gian để rollback một transaction đã hoàn tất.

Spring Data JPA cung cấp cấu hình transaction cho những method CRUD kế thừa từ implementation cơ sở; transaction ngoài của service, khi có và được tham gia đúng, mới gom các bước theo unit of work. [Spring Data JPA: Transactionality](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/transactions.html).

Đây là lý do “save chạy được” chưa chứng minh `@Transactional` ở service có hiệu lực. Phải kiểm tra một tình huống rollback hoặc tham gia transaction đúng phạm vi.

## 6. Cách sửa thường phù hợp nhất: đặt ranh giới ở entry point nghiệp vụ

Nếu toàn bộ submit phải nguyên tử trong cùng transaction, đặt annotation ở method public mà caller thực sự gọi qua proxy:

```java
@Service
public class OrderWorkflow {

    private final PurchaseOrderRepository repository;

    public OrderWorkflow(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void submit(String number) {
        persistOrder(number);
        performNextStep();
    }

    private void persistOrder(String number) {
        repository.save(new PurchaseOrder(number));
    }

    private void performNextStep() {
        // Công việc thuộc cùng ranh giới nghiệp vụ.
    }
}
```

Các helper private không cần annotation riêng nếu mục tiêu là thực hiện bên trong transaction ngoài đã được thiết lập. Chúng không bị “mất transaction” chỉ vì là private; chúng đang dùng call stack trong scope của entry point.

Phạm vi transaction vẫn cần hợp lý. Không kéo dài transaction database qua những lời gọi mạng chậm hoặc bước người dùng tương tác chỉ vì muốn đặt toàn bộ workflow vào một method. Với side effect ngoài database, transaction JPA không tự tạo rollback phân tán.

Nếu một thao tác thật sự cần ranh giới khác, dùng cách thể hiện ranh giới đó rõ ràng thay vì rải annotation lên mọi helper.

## 7. Tách sang bean khác khi cần advice riêng

Ví dụ một thành phần ghi độc lập được thiết kế có chủ đích:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IndependentRecordService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(String requestCode) {
        // Ghi bản ghi có vòng đời transaction độc lập theo yêu cầu nghiệp vụ.
    }
}
```

Caller inject bean này và gọi qua proxy của nó:

```java
@Service
public class RequestWorkflow {

    private final IndependentRecordService recordService;

    public RequestWorkflow(IndependentRecordService recordService) {
        this.recordService = recordService;
    }

    @Transactional
    public void execute(String requestCode) {
        recordService.recordAttempt(requestCode);
        // Các bước thuộc transaction ngoài.
    }
}
```

Đây không phải quy tắc mọi thao tác ghi log đều cần REQUIRES_NEW. Tách transaction làm những phần có thể commit/rollback độc lập; nó thay đổi tính nguyên tử của workflow và có thể cần thêm connection/tài nguyên.

Spring Framework phân biệt REQUIRED tham gia transaction hiện có với REQUIRES_NEW dùng transaction vật lý độc lập. Chỉ có thể dựa vào sự khác nhau đó khi lời gọi thật sự đi qua advice tương ứng. [Spring Framework: Transaction Propagation](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/declarative/tx-propagation.html).

Không dùng REQUIRES_NEW như cách vá mặc định cho mọi lỗi rollback. Trước hết xác định phần việc có cần độc lập theo nghiệp vụ không.

## 8. TransactionTemplate cho ranh giới lập trình rõ ràng

Khi cần biểu đạt một khối transaction trong mã, có thể dùng `TransactionTemplate` thay vì phụ thuộc self-invocation:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class ProgrammaticOrderService {

    private final TransactionTemplate transactions;
    private final PurchaseOrderRepository repository;

    public ProgrammaticOrderService(
            PlatformTransactionManager transactionManager,
            PurchaseOrderRepository repository) {
        this.transactions = new TransactionTemplate(transactionManager);
        this.repository = repository;
    }

    public void submit(String number) {
        transactions.executeWithoutResult(status -> {
            repository.save(new PurchaseOrder(number));
            // Những bước cần tham gia cùng scope này.
        });
    }
}
```

Template làm ranh giới transaction tường minh ở callback, không cần một lời gọi local phải đi ra rồi quay lại proxy để annotation helper có hiệu lực.

Template vẫn dùng propagation, rollback và transaction manager đã được cấu hình. Nó không mặc định tạo transaction độc lập nếu caller đang có một transaction mà propagation yêu cầu tham gia. Nếu có nhiều manager, phải chọn đúng tài nguyên theo kiến trúc ứng dụng.

Không trộn cả annotation lẫn template chỉ để “chắc chắn có transaction” mà không biết chúng tham gia hay tạo scope nào. Một ranh giới đơn giản, có chủ sở hữu rõ thường dễ kiểm tra hơn.

## 9. Visibility và final phụ thuộc loại proxy, phiên bản

Spring AOP có thể dùng proxy dựa trên interface hoặc proxy kế thừa lớp. Cấu hình ứng dụng và Spring Boot có thể ảnh hưởng lựa chọn; đừng suy loại proxy chỉ từ việc lớp có interface.

| Trường hợp | Điểm cần nhớ |
|---|---|
| Method public trên service bean | Lựa chọn rõ ràng, dễ dùng ở ranh giới nghiệp vụ. |
| Method của JDK interface proxy | Cần public và nằm trong interface được proxy. |
| Protected/package-visible với class proxy | Spring 6 hỗ trợ một số trường hợp mặc định; cần đúng visibility và cấu hình metadata. |
| Private method | Không được class proxy override để áp advice theo cách thông thường. |
| Final method với class proxy | Không thể override để intercept method đó. |
| Final class với class proxy | Không thể tạo subclass proxy theo cơ chế đó. |
| Final implementation qua interface proxy | Cần xét đường gọi interface; không áp máy móc hạn chế subclass cho mọi proxy. |

Spring Framework 6.2 mô tả hỗ trợ protected/package-visible từ Spring 6 đối với class-based proxy, trong khi interface proxy yêu cầu public method trên interface. [Spring Framework: Method Visibility](https://docs.spring.io/spring/reference/6.2/data-access/transaction/declarative/annotations.html).

Do đó, nhận định “@Transactional chỉ có hiệu lực với public ở mọi phiên bản và cấu hình” là quá rộng. Tuy vậy, thiết kế transaction ở public service boundary thường vẫn dễ hiểu và ổn định hơn dựa vào những khác biệt visibility.

Dù method được proxy hỗ trợ, lời gọi nội bộ vẫn là vấn đề riêng. Đổi visibility không tự sửa self-invocation.

## 10. Một số đường gọi khác làm giao dịch không như mong đợi

### Đối tượng không do Spring quản lý

Mã dùng `new`, một thư viện tự tạo object hoặc một callback giữ target không được proxy có thể bỏ qua hạ tầng. Xác nhận reference caller đang dùng, không chỉ annotation trên class.

### Giai đoạn khởi tạo bean

Không dựa vào transaction proxy của chính bean trong `@PostConstruct` hoặc một lời gọi local lúc đối tượng chưa được proxy đầy đủ. Khi cần công việc startup có transaction, dùng một thành phần lifecycle phù hợp gọi service transaction đã sẵn sàng qua dependency injection.

### Chuyển thread

Transaction JPA imperative thường gắn với thread/context thực thi hiện tại. Mở transaction ở thread cha không tự truyền cùng transaction vật lý sang một tác vụ executor hoặc callback ở thread khác.

Một method được gọi qua proxy trên worker có thể mở transaction riêng theo cấu hình, nhưng đó không tự là sự tiếp tục nguyên tử của transaction cha. Nếu dùng `@Async`, còn phải xét đường advice và self-invocation của chính cơ chế async.

### Sai transaction manager

Một proxy có thể báo transaction active nhưng dùng manager không quản lý EntityManager/DataSource mà thao tác JPA đang cần. Với nhiều persistence unit, kiểm tra qualifier, repository configuration và tài nguyên tham gia thật.

### Hạ tầng annotation chưa được bật hoặc bị thay đổi

Annotation được hỗ trợ nhưng cấu hình transaction management không được nạp, bean thuộc context khác hoặc một customization thay metadata/advice đều có thể làm hành vi khác dự kiến.

### Method hoặc interface annotation không đúng hợp đồng

Dùng annotation được infrastructure nhận biết với thuộc tính mong muốn. Không chỉ nhìn tên ngắn `Transactional`: các annotation từ các API khác nhau có phạm vi và attributes khác nhau. Cũng cần đối chiếu cách metadata interface được xử lý nếu đổi từ proxy mode sang weaving.

## 11. Những trường hợp giao dịch có chạy nhưng người dùng tưởng không chạy

Không phải mọi dữ liệu còn lại sau lỗi đều là lỗi proxy.

### Exception bị bắt và không đi qua ranh giới rollback như dự định

```java
@Transactional
public void execute() {
    try {
        doWork();
    } catch (SomeBusinessException ex) {
        // Ghi nhận và trả về bình thường.
    }
}
```

Nếu interceptor chỉ thấy method trả về bình thường và transaction chưa bị đánh dấu rollback-only theo cơ chế khác, không thể suy nó sẽ tự rollback vì có một exception đã bị bắt bên trong.

Ngược lại, nếu một scope tham gia hoặc provider đã đánh dấu rollback-only, bắt exception không làm transaction tự khỏe lại. Khi outer cố commit, có thể nhận `UnexpectedRollbackException` theo tình huống. [Spring Framework: REQUIRED and Rollback-only](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/declarative/tx-propagation.html).

### Quy tắc rollback không khớp loại lỗi

Theo cấu hình mặc định thông thường, runtime exception và Error dẫn tới rollback, còn checked exception không tự có cùng quy tắc. Dự án có thể cấu hình rollback rule hoặc chính sách mặc định khác, bao gồm những khả năng của Spring 6.2.

Vì vậy, trước khi kết luận annotation không hoạt động, xem exception thực đã thoát ra, rollbackFor/noRollbackFor và chính sách của ứng dụng. Không chỉ nhìn một message trong log.

### Side effect ngoài transaction database

HTTP đã gọi, email đã gửi hoặc một hệ thống khác đã nhận message không tự được hoàn tác bởi rollback JPA. Cần thiết kế tích hợp phù hợp như trạng thái công việc, outbox hoặc cơ chế điều phối theo yêu cầu; đó không phải khả năng tự có của annotation.

### Nhầm flush với commit

Thấy INSERT/UPDATE trong log chưa chứng minh đã commit. Không thấy SQL ngay sau setter cũng chưa chứng minh không có transaction. SQL và đồng bộ persistence context có thời điểm riêng.

## 12. Quan sát proxy và transaction tại đúng vị trí

Trong môi trường chẩn đoán có thể xem:

```java
AopUtils.isAopProxy(service);
AopUtils.isJdkDynamicProxy(service);
AopUtils.isCglibProxy(service);
```

Cần import `org.springframework.aop.support.AopUtils`. Các phép kiểm tra cho biết loại reference đang xem, không tự chứng minh mọi method có transaction advice đúng.

Trong một method đang điều tra ở mô hình imperative, có thể đọc:

```java
TransactionSynchronizationManager.isActualTransactionActive();
TransactionSynchronizationManager.isCurrentTransactionReadOnly();
TransactionSynchronizationManager.getCurrentTransactionName();
```

Cần import `org.springframework.transaction.support.TransactionSynchronizationManager`. Đây là dữ liệu chẩn đoán theo execution context hiện tại, không phải cơ chế nên rải khắp domain model để quyết định nghiệp vụ.

Đặt mốc quan sát ở các nơi có ý nghĩa:

```text
Caller trước khi gọi service
Service entry point
Method được gọi nội bộ hoặc bean được gọi tiếp
Trước/sau thao tác repository
Kết quả commit/rollback ở ranh giới ngoài
```

Một boolean active ở inner method chưa chứng minh nó có REQUIRES_NEW. Nó có thể chỉ nhìn thấy transaction ngoài. Muốn kiểm tra độc lập, cần quan sát thêm kết quả commit/rollback và tài nguyên/scope theo contract.

Không unwrap target rồi gọi nó trong lúc kiểm tra proxy behavior. Hành động đó thay đổi chính đường gọi cần chẩn đoán.

## 13. Ví dụ kiểm thử self-invocation bằng một probe đơn giản

Bean minh họa:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Service
public class TransactionProbeService {

    public boolean throughLocalCall() {
        return transactionalCheck();
    }

    @Transactional
    public boolean transactionalCheck() {
        return TransactionSynchronizationManager.isActualTransactionActive();
    }
}
```

Integration test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
class TransactionProxyTest {

    @Autowired
    TransactionProbeService service;

    @Test
    void distinguishesProxyCallFromLocalCall() {
        assertThat(TransactionSynchronizationManager.isActualTransactionActive())
                .isFalse();

        assertThat(service.throughLocalCall()).isFalse();
        assertThat(service.transactionalCheck()).isTrue();

        assertThat(TransactionSynchronizationManager.isActualTransactionActive())
                .isFalse();
    }
}
```

Test giả định ứng dụng đã cấu hình transaction manager phù hợp, bean probe được scan và không có test-managed transaction bao quanh method. Nếu thêm `@Transactional` lên test, lời gọi local cũng có thể thấy transaction từ test và làm kết quả không còn minh họa cùng điều kiện.

Probe chỉ kiểm tra interception và trạng thái active. Một bài kiểm tra nghiệp vụ còn cần gây lỗi sau thao tác ghi, rồi đọc database ở một scope kiểm tra thích hợp để xác nhận rollback thật.

## 14. Kiểm tra rollback mà không bị transaction test che lỗi

Các slice test như `@DataJpaTest` thường có transaction và rollback ở mức test. Điều đó hữu ích cho dữ liệu test, nhưng có thể che việc service không tự tạo ranh giới transaction.

Một quy trình kiểm tra service rollback nên xác định:

1. Test caller có transaction ngoài hay không theo đúng tình huống cần thử.
2. Service được inject và gọi qua proxy.
3. Fixture được chuẩn bị trong transaction riêng, có cleanup rõ nếu test không có rollback mặc định.
4. Thao tác đầu tiên ghi dữ liệu, thao tác sau ném loại exception theo rollback rule.
5. Exception đi qua ranh giới service như thiết kế.
6. Kết quả database được đọc từ context/transaction xác nhận riêng, tránh nhìn object managed cũ.

Nếu đang kiểm tra một REQUIRES_NEW đúng nghĩa, cần thêm bằng chứng rằng kết quả của inner và outer có thể commit/rollback độc lập theo hợp đồng. Chỉ đếm annotation hoặc assert active không đủ.

Không sử dụng một timeout preemptive đưa thao tác sang thread khác mà vẫn giả định nó nằm trong test transaction gắn với thread hiện tại. Ranh giới thread là một phần của điều kiện kiểm tra.

## 15. Những cách sửa dễ làm thiết kế khó hơn

### Annotate mọi method

Không sửa self-invocation vì đường gọi vẫn không qua proxy. Nó còn làm người đọc không biết đâu là unit of work thật.

### Ép mọi nơi dùng REQUIRES_NEW

Có thể chia một nghiệp vụ nguyên tử thành nhiều commit độc lập và tăng nhu cầu connection. Không dùng nó như thuốc chữa chung cho rollback.

### Tự inject chính mình hoặc gọi AopContext ở mọi helper

Có những cách gọi lại proxy qua self-reference hoặc `AopContext`, nhưng chúng tạo thêm phụ thuộc vào cách bean/proxy được cấu hình và có thể gặp vòng phụ thuộc. Refactor ranh giới hoặc dùng template thường thể hiện ý định rõ hơn.

Nếu kiến trúc thật sự chọn các kỹ thuật này, cần cấu hình, vòng đời và kiểm thử cụ thể; không đưa vào như một dòng vá không cần hiểu.

### Đổi sang AspectJ chỉ bằng một annotation

AspectJ weaving áp advice ở bytecode và không có cùng giới hạn self-invocation của proxy mode, nhưng cần hạ tầng compile-time/load-time weaving cùng cấu hình thích hợp. Nó không phải kết quả tự có khi chỉ viết lại `@Transactional`. [Spring Framework: Proxying versus Weaving](https://docs.spring.io/spring-framework/reference/6.2/core/aop/proxying.html).

### Thêm save/flush để thay transaction

Save hoặc flush không tự gom những bước trước/sau vào cùng transaction service. Nếu vấn đề là ranh giới và đường gọi, sửa tại ranh giới đó.

## 16. Checklist chẩn đoán theo bằng chứng

| Câu hỏi | Nếu chưa rõ, kiểm tra gì? |
|---|---|
| Đang dùng proxy mode hay weaving? | Cấu hình transaction management thực tế. |
| Bean có do Spring quản lý không? | Nơi tạo object, injection và context chứa nó. |
| Caller đang giữ proxy hay target? | Loại reference và đường gọi. |
| Method có được loại proxy hỗ trợ không? | Interface, visibility, final và phiên bản framework. |
| Có self-invocation không? | Call graph, explicit/implicit this. |
| Transaction ngoài đã tồn tại chưa? | Mốc caller và active state bên trong. |
| Manager có quản lý đúng tài nguyên không? | Qualifier, EntityManagerFactory và DataSource. |
| Có chuyển thread không? | Executor, async, callback và điểm bắt đầu scope. |
| Exception nào thực thoát khỏi ranh giới? | Catch/translate, checked/unchecked, rollback rules. |
| Có phần việc đã commit độc lập không? | Repository scope, REQUIRES_NEW hoặc side effect ngoài JPA. |
| Test có tự tạo transaction không? | Annotation test và lifecycle fixture. |

Không bắt đầu bằng việc đổi database isolation hoặc tăng timeout nếu chưa biết proxy có chạy không. Những thông số đó giải quyết bài toán khác và có thể làm chẩn đoán khó hơn.

## 17. Tự kiểm tra cách hiểu

**Gọi một method public có @Transactional bằng this có luôn tạo transaction không?**

Không trong proxy mode thông thường. Public visibility không làm self-invocation quay lại proxy.

**Self-invocation có nghĩa chắc chắn inner method không có transaction nào không?**

Không. Nó có thể đang chạy trong transaction ngoài; điều bị bỏ qua là advice và thuộc tính của method nội bộ.

**Vì sao save thành công chưa chứng minh service transaction có hiệu lực?**

Repository có thể tự mở và commit transaction cho method của nó. Các bước còn lại của service có thể không thuộc cùng scope rollback.

**Có thể đặt transaction ở entry point rồi dùng helper private không?**

Có. Helper vẫn thực thi trong scope ngoài đã được thiết lập; nó không cần advice riêng nếu không yêu cầu ranh giới khác.

**Chỉ assert transaction active có đủ chứng minh REQUIRES_NEW không?**

Không. Active có thể đến từ outer transaction. Cần kiểm tra tính độc lập theo kết quả và scope phù hợp.

**Một exception bị bắt có luôn làm transaction commit không?**

Không luôn. Nếu transaction đã rollback-only, bắt exception không xóa trạng thái đó. Phải xem nguồn lỗi và quy tắc transaction.

**Vì sao test có @Transactional có thể che lỗi proxy của service?**

Vì method đang thử có thể tham gia transaction test có sẵn dù annotation service chưa được áp dụng như production.

Cơ chế proxy chỉ đáng tin khi đường gọi và ranh giới transaction được mô tả rõ. Hãy xác định entry point, transaction đang có, manager quản lý tài nguyên và exception đi qua scope trước khi kết luận giao dịch không hoạt động. Khi những yếu tố này được kiểm tra bằng hành vi thực, annotation trở thành một hợp đồng có thể giải thích thay vì một dấu hiệu chỉ để nhìn trong source code.