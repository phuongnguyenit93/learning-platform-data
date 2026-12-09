# Thời điểm đánh giá có thể thay đổi ý nghĩa của tác dụng phụ

Trong lập trình khai báo, ta thường mô tả một phép tính, truy vấn, luồng dữ liệu hoặc trạng thái mong muốn rồi để engine đánh giá mô tả đó. Nhưng một mô tả không phải lúc nào cũng được thực hiện ngay tại nơi nó được tạo. Nó có thể được đánh giá ngay lập tức, trì hoãn đến khi có yêu cầu, chạy nhiều lần, chạy song song hoặc chỉ được công bố sau khi một transaction commit.

Sự khác biệt về thời điểm có thể làm thay đổi kết quả và ý nghĩa của tác dụng phụ. Một biểu thức đọc số dư ngay lúc tạo có thể cho kết quả khác với biểu thức đọc số dư khi được thực thi sau đó. Một lambda ghi log có thể chưa chạy khi pipeline được dựng, nhưng lại chạy nhiều lần khi pipeline được tiêu thụ. Một email gửi trước khi database commit có thể thông báo một giao dịch cuối cùng bị rollback. Một thao tác thanh toán bị retry có thể tạo hai lần thu tiền nếu hệ thống ngoài không nhận diện yêu cầu trùng.

Vì vậy, khi đọc hoặc thiết kế một API khai báo, cần xác định rõ **mô tả được tạo lúc nào, được đánh giá lúc nào, có thể đánh giá bao nhiêu lần, side effect xảy ra ở đâu và transaction nào bảo vệ nó**. Đây là nền tảng để hiểu Java Stream, SQL, reactive pipeline, constraint solver và desired-state controller một cách an toàn.

## 1. Phân biệt tạo mô tả với thực hiện mô tả

Một chương trình có thể thực hiện nhiều việc ở các thời điểm khác nhau:

1. Tạo một đối tượng mô tả công việc, ví dụ query specification hoặc stream pipeline.
2. Đánh giá mô tả để lấy kết quả, ví dụ gọi `collect`, `execute` hoặc `solve`.
3. Thực hiện tác dụng phụ như ghi file, gửi HTTP request hoặc cập nhật database.
4. Commit kết quả trong transaction hoặc công bố kết quả cho hệ thống khác.

Các thời điểm này có thể trùng nhau, nhưng không nên mặc định chúng luôn trùng nhau.

```text
Tạo mô tả
   |
   v
Chờ được yêu cầu đánh giá
   |
   v
Đọc dữ liệu và tính kết quả
   |
   v
Thực hiện side effect
   |
   v
Commit / publish / quan sát được bên ngoài
```

Ví dụ, `query.where(status == PAID)` có thể chỉ tạo một query specification. Database chỉ được truy vấn khi ứng dụng gọi `execute` hoặc framework thực thi repository method. Tương tự, `orders.stream().filter(...)` tạo một pipeline; phép lọc chỉ chạy khi có terminal operation tiêu thụ stream.

Khi phân tích một đoạn code, hãy hỏi: dòng code đang tạo dữ liệu, tạo một kế hoạch, hay thực sự thực hiện I/O? Nếu không phân biệt các bước này, rất dễ đặt transaction sai chỗ hoặc giả định một side effect đã xảy ra trong khi nó chưa chạy.

## 2. Pure computation và side effect

Một phép tính thuần (pure computation) nhận đầu vào và trả kết quả mà không làm thay đổi trạng thái bên ngoài. Với cùng đầu vào, nó cho cùng kết quả và không tạo tác động quan sát được khác.

```java
static BigDecimal total(BigDecimal price, int quantity) {
    return price.multiply(BigDecimal.valueOf(quantity));
}
```

Hàm `total` không ghi database, không đọc đồng hồ và không sửa object được chia sẻ. Có thể gọi lại nhiều lần mà không làm hệ thống thay đổi.

Side effect là tác động có thể quan sát bên ngoài phép tính, ví dụ:

- Ghi hoặc xóa dữ liệu trong database.
- Ghi file, log hoặc cache dùng chung.
- Gửi email, tin nhắn, webhook hoặc HTTP request.
- Thay đổi trạng thái object được chia sẻ.
- Đọc đồng hồ hệ thống, số ngẫu nhiên hoặc trạng thái môi trường thay đổi.
- Cấp phát hoặc giải phóng tài nguyên có vòng đời bên ngoài như socket và transaction.

Không phải mọi thao tác đọc đều là side effect theo nghĩa thay đổi trạng thái, nhưng đọc dữ liệu mutable hoặc môi trường bên ngoài vẫn có thể làm kết quả phụ thuộc vào thời điểm. Việc đọc thời gian hiện tại không ghi dữ liệu, nhưng hai lần đánh giá có thể cho hai kết quả khác nhau.

## 3. Eager evaluation và lazy evaluation

**Eager evaluation** nghĩa là biểu thức được tính ngay khi câu lệnh tương ứng chạy. **Lazy evaluation** nghĩa là mô tả hoặc phép tính được giữ lại và chỉ được thực hiện khi có nhu cầu.

Ví dụ eager:

```java
Instant createdAt = Instant.now();
String greeting = "Xin chào, " + loadCustomerName();
```

`Instant.now()` và `loadCustomerName()` được gọi tại thời điểm đánh giá các biểu thức này.

Ví dụ deferred bằng `Supplier`:

```java
Supplier<Instant> clock = Instant::now;

// Chưa đọc đồng hồ ở dòng trên.
Instant first = clock.get();
Instant second = clock.get();
```

`Supplier` giữ một cách tạo giá trị. Mỗi lần gọi `get()` sẽ thực thi supplier; hai kết quả có thể khác nhau. Nếu muốn cố định thời điểm tạo, cần lưu `Instant` đã tính thay vì lưu supplier.

Lazy không có nghĩa là “tốt hơn” trong mọi trường hợp. Nó có thể tránh tính toán không cần thiết, hỗ trợ composition và cho phép engine tối ưu. Nhưng nó cũng làm thời điểm đọc dữ liệu, lỗi và side effect khó nhận ra hơn nếu API không thể hiện rõ.

## 4. Cùng một ý định, hai thời điểm đọc dữ liệu khác nhau

Giả sử số dư tài khoản là 1.000.000 đồng tại thời điểm T1 và 700.000 đồng tại T2.

```java
BigDecimal capturedBalance = account.getBalance();
Supplier<BigDecimal> currentBalance = account::getBalance;
```

`capturedBalance` lưu một giá trị tại T1. `currentBalance` giữ hành động đọc số dư; khi gọi `get()`, nó đọc trạng thái account tại thời điểm gọi.

```text
T1: account balance = 1.000.000
    capturedBalance = 1.000.000
    currentBalance  = hành động đọc sau

T2: account balance = 700.000
    capturedBalance vẫn là 1.000.000
    currentBalance.get() trả 700.000
```

Hai biến có kiểu và cách sử dụng khác nhau: một biến giữ snapshot giá trị; biến còn lại giữ computation được trì hoãn. Nếu API nhận `Supplier`, caller cần biết supplier được gọi lúc nào và bao nhiêu lần. Nếu supplier đọc dữ liệu mutable hoặc gọi dịch vụ bên ngoài, việc engine gọi lại có thể làm kết quả thay đổi.

Java lambda thường capture biến local theo quy tắc effectively final, nhưng nếu biến đó trỏ tới object mutable thì object vẫn có thể thay đổi. Capture một reference không đồng nghĩa capture một snapshot bất biến của toàn bộ object.

## 5. Java Stream: pipeline được dựng trước, terminal operation mới tiêu thụ

Các intermediate operation như `filter`, `map`, `sorted` và `distinct` thường trả về một stream mới mà chưa xử lý toàn bộ phần tử. Terminal operation như `collect`, `toList`, `count`, `reduce`, `forEach`, `findFirst` hoặc `anyMatch` mới kích hoạt việc tiêu thụ pipeline.

```java
List<String> audit = new ArrayList<>();

Stream<Order> pipeline = orders.stream()
    .filter(order -> {
        audit.add("checked:" + order.id());
        return order.total().signum() > 0;
    })
    .map(order -> order.id().toString());

// Pipeline được tạo, nhưng chưa có phần tử nào được xử lý.
System.out.println(audit.size()); // 0

List<String> ids = pipeline.collect(Collectors.toList());
// Từ đây các intermediate operation mới được đánh giá.
```

Điểm quan trọng là side effect nằm trong lambda `filter` chưa xảy ra khi pipeline được tạo. Nó xảy ra khi terminal operation tiêu thụ các phần tử.

Không nên dựa vào intermediate operation để thực hiện side effect nghiệp vụ. Nếu terminal operation thay đổi, pipeline có thể xử lý số phần tử khác, dừng sớm hoặc không chạy như mong đợi. Với mục tiêu ghi audit, gửi message hoặc cập nhật trạng thái, hãy dùng một bước xử lý tường minh ở nơi có lifecycle rõ ràng.

## 6. Short-circuit có thể khiến một phần pipeline không được đánh giá

Terminal operation dạng short-circuit có thể dừng khi đã có đủ kết quả:

```java
boolean hasOverdue = invoices.stream()
    .anyMatch(invoice -> invoice.dueDate().isBefore(today));
```

Khi tìm được hóa đơn quá hạn đầu tiên, `anyMatch` có thể dừng mà không kiểm tra phần tử còn lại. Tương tự, `findFirst`, `findAny` và `limit` có thể làm pipeline chỉ tiêu thụ một phần nguồn dữ liệu.

Vì vậy, nếu lambda trong `filter` hoặc `map` có side effect, số lần side effect xảy ra có thể phụ thuộc vào terminal operation và dữ liệu thực tế. Không được xem pipeline như một danh sách lệnh mà mỗi lambda chắc chắn chạy đúng một lần cho mỗi phần tử.

`count()` cũng không nên được dùng để “ép chạy” một phép biến đổi có side effect. Stream implementation có thể tối ưu pipeline trong những trường hợp xác định được kích thước mà không cần thực thi các intermediate operation không ảnh hưởng kết quả. Hãy để terminal operation phục vụ kết quả nghiệp vụ, không làm nhiệm vụ kích hoạt side effect ẩn.

## 7. Stream chỉ tiêu thụ một lần và có thể chạy song song

Stream là abstraction cho một lần tiêu thụ. Sau khi terminal operation đã chạy, không được tái sử dụng cùng stream như một collection:

```java
Stream<Order> stream = orders.stream();
List<Order> first = stream.toList();
List<Order> second = stream.toList(); // IllegalStateException
```

Nếu cần hai phép xử lý độc lập, tạo stream mới từ nguồn có thể tái duyệt, hoặc materialize kết quả thành collection rồi xử lý collection đó.

Parallel stream còn làm side effect khó dự đoán hơn:

```java
List<String> audit = new ArrayList<>();

orders.parallelStream().forEach(order ->
    audit.add(order.id().toString()));
```

`ArrayList` không an toàn cho nhiều luồng ghi đồng thời. Đoạn code có thể race, mất dữ liệu hoặc lỗi. Ngay cả khi thay bằng collection thread-safe, thứ tự ghi cũng không nhất thiết là thứ tự nguồn.

Nếu cần giữ encounter order, `forEachOrdered` có thể bảo toàn thứ tự quan sát của stream trong trường hợp phù hợp, nhưng vẫn không biến side effect thành transaction nguyên tử. Tốt hơn là dùng collector phù hợp để gom kết quả, sau đó thực hiện side effect ở một bước riêng có kiểm soát.

## 8. `peek` không phải hook nghiệp vụ

`peek` được thiết kế chủ yếu để quan sát phần tử trong pipeline, thường phục vụ debug:

```java
List<String> names = customers.stream()
    .peek(customer -> logger.debug("customer={}", customer.id()))
    .map(Customer::name)
    .toList();
```

Ngay cả với logging, cần hiểu rằng `peek` chỉ chạy khi pipeline được tiêu thụ và có thể không được gọi cho mọi phần tử nếu pipeline short-circuit hoặc được tối ưu. Không dùng `peek` để gửi email, cập nhật database hoặc phát event cần được bảo đảm.

Nếu side effect là một phần của use case, viết thành một bước tường minh:

```java
List<Receipt> receipts = orders.stream()
    .map(orderService::prepareReceipt)
    .toList();

receiptPublisher.publishAll(receipts);
```

Ví dụ này vẫn cần thiết kế publish phù hợp với transaction và khả năng retry. Nhưng ý định side effect được thể hiện rõ hơn và không phụ thuộc vào một intermediate operation có thể không được đánh giá.

## 9. SQL: tạo query specification khác với thực thi query

Một API truy vấn có thể xây dựng điều kiện trước, rồi mới gửi truy vấn tới database:

```java
CriteriaQuery<Order> query = criteriaBuilder.createQuery(Order.class);
Root<Order> root = query.from(Order.class);

query.select(root)
    .where(criteriaBuilder.equal(root.get("status"), OrderStatus.PAID));

// Tới đây query object đã được mô tả.
List<Order> result = entityManager.createQuery(query).getResultList();
```

Việc tạo `CriteriaQuery` không đồng nghĩa database đã đọc dữ liệu. `getResultList()` mới yêu cầu thực thi và materialize kết quả. Tương tự, nhiều ORM có query builder chỉ tạo expression tree; I/O xảy ra ở thời điểm gọi execute, fetch, terminal operator hoặc khi lazy relationship được truy cập.

Đây là điểm quan trọng khi đặt transaction. Nếu ứng dụng tạo query ở ngoài transaction nhưng thực thi bên trong, snapshot và quyền truy cập connection được xác định tại lúc thực thi. Nếu query thực thi trước transaction, nó không tự động trở thành một phần của transaction bắt đầu sau đó.

## 10. Lazy loading làm thời điểm đọc database khó thấy

ORM có thể trì hoãn việc tải quan hệ cho đến khi ứng dụng truy cập thuộc tính:

```java
Order order = orderRepository.findById(orderId).orElseThrow();

// Có thể chưa truy vấn order.lines nếu quan hệ là LAZY.
int lineCount = order.getLines().size();
```

Ở dòng truy cập `getLines()`, ORM có thể phát sinh query bổ sung nếu persistence context còn hoạt động và quan hệ chưa được tải. Do đó, một phép đọc tưởng như chỉ là truy cập object có thể tạo I/O tại thời điểm muộn hơn.

Điều này có thể dẫn đến N+1 queries nếu lặp qua nhiều entity và truy cập quan hệ lazy từng phần tử. Nó cũng có thể gây `LazyInitializationException` khi truy cập sau khi persistence context đã đóng, tùy ORM và cấu hình.

Hãy thiết kế fetch plan rõ ràng bằng projection, fetch join, entity graph hoặc query riêng phù hợp. Đừng để thời điểm I/O phụ thuộc vào việc một view hoặc serializer vô tình gọi getter.

## 11. Thời điểm đọc ảnh hưởng đến snapshot của transaction

Transaction database xác định một phạm vi đọc/ghi và quy tắc nhất quán. Thời điểm statement được thực thi và isolation level ảnh hưởng dữ liệu mà query quan sát được. Với cơ sở dữ liệu dùng MVCC, một transaction hoặc statement có thể đọc snapshot theo quy tắc riêng của database và isolation level.

Ví dụ khái niệm:

```text
T1: Transaction A bắt đầu
T2: Transaction A đọc số dư = 1.000.000
T3: Transaction B cập nhật số dư = 700.000 và commit
T4: Transaction A đọc lại số dư
```

Giá trị ở T4 phụ thuộc isolation level và semantics của database. Trong một số cấu hình, A tiếp tục thấy snapshot cũ; trong cấu hình khác, statement mới có thể thấy dữ liệu đã commit mới hơn. Không nên suy luận chỉ từ việc Java object được tạo ở T1; phải hiểu thời điểm query thật sự chạy và quy tắc isolation của database đang dùng.

Các hàm thời gian trong SQL như `CURRENT_TIMESTAMP` cũng có semantics phụ thuộc hệ quản trị. Một số database cố định giá trị theo transaction, số khác theo statement hoặc theo thời điểm gọi hàm. Nếu tính đúng thời điểm có ý nghĩa nghiệp vụ, cần kiểm tra tài liệu database và cân nhắc truyền timestamp đã chốt từ ứng dụng.

## 12. `@Transactional` bao quanh lời gọi được intercept, không bao quanh annotation trên giấy

Trong Spring, `@Transactional` thường được áp dụng qua proxy hoặc cơ chế transaction interception. Khi method được gọi qua proxy, transaction interceptor mở hoặc tham gia transaction theo propagation, gọi method rồi commit hoặc rollback theo kết quả và quy tắc rollback.

```java
@Service
class OrderService {
    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.confirm();
        orders.save(order);
    }
}
```

Transaction bắt đầu khi lời gọi đi qua cơ chế interception phù hợp. Trong cấu hình proxy mặc định, self-invocation (một method trong cùng object gọi method khác có `@Transactional`) thường không đi qua proxy nên annotation ở method được gọi nội bộ có thể không tạo transaction mới như mong đợi.

Annotation không biến mọi code bên trong method thành một giao dịch toàn cục. Nó điều khiển transaction resource được tích hợp, thường là database transaction. HTTP call, email hoặc ghi file không tự động được rollback cùng database chỉ vì chúng xảy ra bên trong method có `@Transactional`.

Theo mặc định phổ biến của Spring, unchecked exception (`RuntimeException`) và `Error` làm transaction rollback; checked exception không tự động kích hoạt rollback trừ khi có cấu hình như `rollbackFor`. Cần khai báo chính sách rollback phù hợp với exception của use case, nếu không có thể xảy ra trường hợp method ném lỗi nhưng database transaction vẫn commit.

## 13. Side effect trước commit có thể tồn tại sau rollback

Xét một use case xác nhận đơn hàng:

```java
@Transactional
public void confirmOrder(UUID orderId) {
    Order order = orderRepository.findById(orderId).orElseThrow();
    order.confirm();
    orderRepository.save(order);

    emailClient.sendConfirmation(order.customerEmail());

    throw new IllegalStateException("Lỗi sau khi gửi email");
}
```

Database có thể rollback trạng thái đơn hàng, nhưng email đã gửi ra hệ thống bên ngoài không thể bị thu hồi bởi database rollback. Khách hàng nhận email xác nhận trong khi đơn hàng vẫn chưa được xác nhận.

Đây là ví dụ cho thấy thứ tự thực thi thay đổi ý nghĩa side effect. Việc gửi email nằm trong method transaction không làm email trở thành một phần nguyên tử của database transaction.

Ngược lại, nếu chỉ gửi email sau commit, ứng dụng có thể gặp một khoảng hở: database commit thành công, process crash trước khi email được gửi. Đơn hàng đã xác nhận nhưng khách hàng không nhận được thông báo.

## 14. Transactional outbox nối commit với việc phát event

Một giải pháp phổ biến là ghi dữ liệu nghiệp vụ và một bản ghi outbox trong cùng database transaction:

```java
@Transactional
public void confirmOrder(UUID orderId) {
    Order order = orderRepository.findById(orderId).orElseThrow();
    order.confirm();
    orderRepository.save(order);

    outboxRepository.save(new OutboxEvent(
        UUID.randomUUID(),
        "OrderConfirmed",
        order.id().toString(),
        serialize(order.confirmationData())
    ));
}
```

Sau khi transaction commit, một publisher riêng đọc các bản ghi outbox chưa gửi và phát event tới message broker hoặc dịch vụ ngoài. Nếu transaction rollback, cả cập nhật đơn hàng và bản ghi outbox đều rollback. Nếu process crash sau commit, bản ghi outbox vẫn còn để publisher gửi lại.

Mô hình:

```text
Application transaction
       |
       +---- update order
       |
       +---- insert outbox event
       |
       v
     COMMIT
       |
       v
Outbox publisher reads pending event
       |
       v
Publish to broker / external system
       |
       v
Mark event delivered (or record retry state)
```

Outbox thường tạo bảo đảm at-least-once, không tự bảo đảm exactly-once ở mọi hệ thống. Publisher có thể gửi thành công rồi crash trước khi đánh dấu delivered; lần sau event có thể được gửi lại. Consumer cần idempotency hoặc deduplication bằng event ID để xử lý lặp an toàn.

## 15. Retry làm side effect có thể xảy ra nhiều lần

Retry hữu ích khi lỗi tạm thời, nhưng nó thay đổi số lần thực thi. Nếu một operation có side effect và bị gọi lại, side effect có thể lặp.

```java
retryTemplate.execute(context -> {
    paymentGateway.charge(orderId, amount);
    return null;
});
```

Nếu gateway đã thu tiền nhưng response bị mất do timeout, client không biết request đầu đã thành công hay chưa. Retry có thể thu tiền lần thứ hai.

Không nên giả định exception đồng nghĩa side effect chưa xảy ra. Timeout, connection reset và process crash có thể xảy ra sau khi hệ thống đích đã xử lý yêu cầu nhưng trước khi caller nhận được kết quả.

### Idempotency key

Một cách xử lý là gửi idempotency key ổn định cho cùng một nghiệp vụ:

```java
paymentGateway.charge(
    orderId.toString(), // idempotency key
    amount
);
```

Gateway lưu kết quả theo key và không thực hiện charge mới khi nhận lại cùng key theo hợp đồng của nó. Key phải đại diện cho một operation logic, không tạo UUID mới cho mỗi lần retry. Cần hiểu thời hạn lưu key và semantics của gateway.

### Deduplication ở consumer

Với event, consumer có thể lưu event ID đã xử lý trong cùng transaction với thay đổi nghiệp vụ. Khi event được gửi lại, consumer nhận diện ID đã có và không áp dụng side effect lần thứ hai.

Idempotency không có nghĩa side effect không xảy ra; nó làm cho việc lặp cùng một yêu cầu có kết quả quan sát được tương đương với một lần thực hiện theo hợp đồng.

## 16. Không giữ transaction database mở trong lúc chờ hệ thống ngoài nếu không cần

Một method transaction có thể gọi HTTP service, chờ vài giây rồi mới commit. Trong khoảng chờ, connection và lock database có thể bị giữ lâu hơn cần thiết. Nếu dịch vụ ngoài timeout, transaction có thể rollback dù dịch vụ ngoài đã xử lý yêu cầu.

Thay vì gom mọi thứ vào một transaction dài, có thể chia use case thành các bước rõ ràng:

1. Kiểm tra và ghi trạng thái nội bộ ban đầu trong transaction ngắn.
2. Ghi command/outbox để yêu cầu công việc ngoài.
3. Worker xử lý call ngoài với timeout và retry có kiểm soát.
4. Ghi kết quả thành công/thất bại trong transaction khác.
5. Dùng state machine để biểu diễn trạng thái đang xử lý, thành công hoặc cần đối soát.

Với nghiệp vụ phân tán nhiều dịch vụ, saga có thể điều phối các transaction cục bộ và hành động bù (compensation). Compensation là một nghiệp vụ mới để khôi phục trạng thái logic; nó không phải rollback vật lý của side effect đã xảy ra.

## 17. Lambda và callback trì hoãn có thể giữ reference mutable

Một lambda có thể được tạo ở thời điểm này nhưng chạy ở thời điểm khác. Nếu nó capture object mutable, giá trị đọc được khi chạy phụ thuộc trạng thái object lúc đó.

```java
List<String> messages = new ArrayList<>();
Runnable deferred = () -> messages.add("processed");

messages.add("created");
deferred.run();
```

Lambda giữ reference tới `messages`, không tạo snapshot của list. Khi `run()` xảy ra, nó sửa list đang tồn tại.

Nếu callback được đăng ký với event loop hoặc executor, thời điểm chạy có thể muộn hơn nhiều. Thread khác cũng có thể thay đổi object trước khi callback chạy. Cần cân nhắc:

- Capture immutable value thay vì object mutable nếu cần snapshot.
- Truyền bản sao hoặc immutable DTO khi ranh giới thời gian rõ ràng.
- Đồng bộ hóa khi có chia sẻ mutable state giữa nhiều thread.
- Không giả định callback được gọi đúng một lần hoặc đúng thứ tự đăng ký nếu API không bảo đảm.
- Quản lý cancellation và lifecycle để callback không chạy sau khi resource đã đóng.

## 18. Reactive pipeline: assembly time và subscription time

Trong reactive programming, việc dựng publisher thường chưa thực thi công việc. Với Reactor, có thể phân biệt assembly time (tạo pipeline) và subscription time (có subscriber yêu cầu dữ liệu).

```java
Mono<Instant> captured = Mono.just(Instant.now());
Mono<Instant> evaluatedLater = Mono.defer(() -> Mono.just(Instant.now()));
```

`Mono.just(Instant.now())` gọi `Instant.now()` ngay khi biểu thức được dựng; publisher giữ giá trị đã tạo. `Mono.defer(...)` trì hoãn việc tạo publisher con đến mỗi lần subscribe, nên giá trị có thể được tính lại ở subscription time.

Tương tự, `Mono.just(callRemoteService())` gọi `callRemoteService()` ngay khi dựng pipeline, dù việc phát giá trị có thể diễn ra sau. Nếu muốn trì hoãn lời gọi, dùng `Mono.defer(() -> Mono.just(callRemoteService()))` cho API đồng bộ, hoặc `Mono.defer`/`fromCallable`/`fromFuture` phù hợp với loại nguồn.

Một publisher cold thường bắt đầu công việc riêng cho mỗi subscriber; publisher hot có thể phát dữ liệu độc lập với subscriber và nhiều subscriber có thể quan sát cùng một nguồn đang chạy. `cache()` hoặc chia sẻ subscription có thể làm thay đổi số lần nguồn được thực thi. Cần hiểu semantics của operator thay vì giả định mỗi lần gọi method đều tạo một lần side effect.

## 19. Subscription lặp và cancellation

Nếu cùng một cold publisher chứa HTTP call được subscribe hai lần, nguồn có thể được gọi hai lần:

```java
Mono<PaymentResult> payment = Mono.defer(() ->
    paymentClient.charge(command)
);

payment.subscribe();
payment.subscribe(); // Có thể gửi một request thứ hai.
```

Nếu operation không idempotent, hai subscription có thể tạo hai giao dịch. Cần xác định publisher được subscribe ở đâu, có thể subscribe lại hay không và ai sở hữu subscription.

Cancellation cũng ảnh hưởng side effect. Subscriber hủy subscription không bảo đảm hệ thống ngoài đã hủy được operation đang chạy. HTTP request có thể đã tới server; database command có thể đã commit. Cancellation chỉ có semantics trong phạm vi từng publisher, driver và hệ thống đích.

Không dùng `subscribe()` tùy tiện bên trong service chỉ để “chạy nền”. Điều đó có thể tách lỗi và lifecycle khỏi request, làm mất backpressure và khiến transaction context không còn hiệu lực. Trong Spring WebFlux, thường trả publisher cho framework quản lý thay vì tự subscribe.

## 20. Desired state và reconciliation có thể đánh giá lặp lại

Trong hệ thống desired-state, người vận hành mô tả trạng thái mong muốn, ví dụ ba replica của một service. Controller đọc desired state và observed state, rồi thực hiện thay đổi để đưa hệ thống gần trạng thái mong muốn.

```text
Desired state: replicas = 3
Observed state: replicas = 2
          |
          v
Reconcile: create one replica
          |
          v
Observed state: replicas = 3
          |
          v
Reconcile again: no change required
```

Reconciliation thường được gọi lặp lại theo event hoặc chu kỳ. Controller không nên hiểu mỗi lần chạy là một lệnh “tạo thêm một replica”. Nó phải so sánh desired với observed rồi xác định chênh lệch còn lại.

Một controller tốt có tính hội tụ và idempotent: nếu hệ thống đã ở trạng thái mong muốn, chạy reconcile thêm lần nữa không tạo thay đổi không cần thiết. Nếu lần trước đã tạo tài nguyên nhưng chưa kịp ghi nhận kết quả, lần tiếp theo phải quan sát trạng thái thực tế trước khi tạo tiếp.

Đây là ví dụ rõ ràng về thời điểm đánh giá lặp lại: cùng một specification được đánh giá nhiều lần trên observed state khác nhau. Side effect cần được thiết kế để hội tụ, không nhân bản ngoài ý muốn.

## 21. Constraint solver: xây mô hình khác với giải mô hình

Một constraint model có thể được tạo trước:

```java
// Ví dụ theo API của một constraint solver như Choco.
Model model = new Model();
IntVar x = model.intVar("x", 0, 10);
IntVar y = model.intVar("y", 0, 10);

model.arithm(x, "+", y, "=", 12).post();
model.arithm(x, ">", 2).post();

// Chưa có nghiệm nào được tìm cho đến khi solver được gọi.
boolean hasSolution = model.getSolver().solve();
```

`Model` và các constraint mô tả không gian nghiệm. Solver mới đánh giá mô hình khi `findSolution()` được gọi. Nếu model được thay đổi trước khi solve, tập nghiệm có thể khác. Nếu solver được gọi nhiều lần với strategy hoặc trạng thái solver khác nhau, kết quả cũng có thể khác.

Không nên đặt side effect như ghi database hoặc gửi thông báo bên trong constraint evaluator nếu solver có thể đánh giá một constraint nhiều lần trong quá trình tìm kiếm. Constraint nên mô tả điều kiện; sau khi có solution được chọn và xác minh, ứng dụng mới thực hiện bước lưu kết quả trong transaction thích hợp.

## 22. Tác dụng phụ bên trong callback có thể chạy nhiều lần

Nhiều API khai báo nhận callback để engine gọi khi cần. Callback có thể được gọi:

- Một lần cho mỗi phần tử, nhưng chỉ khi phần tử được tiêu thụ.
- Nhiều lần nếu computation được đánh giá lại.
- Không lần nào nếu nhánh không được dùng hoặc computation bị short-circuit.
- Trên thread khác nếu engine hỗ trợ parallel execution.
- Sau thời điểm object chứa callback được tạo.

Nếu callback chỉ tính giá trị thuần, những khác biệt này thường dễ quản lý. Nếu callback gửi email, ghi log audit, cập nhật database hoặc tăng counter dùng chung, số lần và thứ tự gọi trở thành một phần của semantics.

Khi API không cam kết số lần gọi, hãy coi callback có thể được gọi lại. Đừng đặt operation không idempotent trong callback trừ khi engine bảo đảm và hợp đồng ứng dụng cần điều đó.

## 23. Memoization và cache cũng thay đổi thời điểm đánh giá

Memoization lưu kết quả computation để tránh tính lại. Điều này hữu ích với phép tính thuần, nhưng có thể làm sai semantics nếu computation đọc thời gian, random hoặc trạng thái mutable.

```java
Supplier<Instant> now = memoize(Instant::now);
```

`memoize` ở đây là helper minh họa, không phải API chuẩn của JDK. Nếu helper chỉ gọi supplier lần đầu rồi giữ kết quả, các lần `get()` sau trả cùng một thời điểm. Điều đó khác với `Instant::now` trực tiếp, vốn đọc clock mỗi lần.

Cache cũng có vấn đề tương tự khi dữ liệu nguồn thay đổi. Một query hoặc policy được cache tại T1 có thể không phản ánh trạng thái T2. Cần xác định cache key, thời hạn, invalidation và consistency requirement. Không nên cache computation có side effect để “tránh chạy lại” nếu không có một hợp đồng rõ ràng về kết quả và tính lặp.

## 24. Side effect và thứ tự quan sát được

Hai phép tính độc lập có thể được sắp xếp hoặc chạy song song bởi engine. Nếu chúng thuần, thứ tự thường không ảnh hưởng kết quả. Nếu chúng cùng ghi vào một trạng thái ngoài hoặc có phụ thuộc thời gian, thứ tự có thể thay đổi kết quả.

Ví dụ:

```text
Task A: ghi trạng thái = STARTED
Task B: ghi trạng thái = COMPLETED
```

Nếu A và B chạy song song mà không có quan hệ ordering, trạng thái cuối có thể phụ thuộc task nào ghi sau. Nếu B thực sự cần A hoàn tất trước, phải khai báo dependency hoặc đồng bộ phù hợp. Nhưng nếu cả hai cập nhật cùng một row bằng transaction riêng, cần xem thêm isolation và concurrency control; chỉ sắp xếp task ở một process không bảo vệ các process khác.

Một cách thiết kế tốt là:

- Tách phép tính thuần khỏi bước ghi side effect.
- Xác định dữ liệu nào cần snapshot.
- Khai báo thứ tự hoặc transaction khi có quan hệ thật.
- Dùng idempotency/deduplication khi operation có thể lặp.
- Giữ các tác vụ độc lập thật sự độc lập để engine có thể tối ưu an toàn.

## 25. Ví dụ tổng hợp: xử lý đơn hàng có thể retry

Giả sử người dùng đặt hàng. Hệ thống cần trừ tồn kho, lưu đơn hàng và phát thông báo.

Một thiết kế dễ lỗi:

```java
@Transactional
public OrderResult placeOrder(PlaceOrderCommand command) {
    inventoryClient.reserve(command.items());
    Order order = orderRepository.save(Order.from(command));
    emailClient.sendOrderConfirmation(order);
    return OrderResult.from(order);
}
```

Nếu database rollback sau khi reserve inventory hoặc gửi email, hệ thống ngoài vẫn có thể đã thay đổi. Nếu method được retry, reservation hoặc email có thể lặp. `@Transactional` chỉ bảo vệ transaction resource đã được enlist, không tự tạo distributed transaction với HTTP client.

Một thiết kế có ranh giới rõ hơn:

1. Tạo order ở trạng thái `PENDING` và ghi outbox command trong cùng database transaction.
2. Commit transaction.
3. Worker đọc command, gọi inventory service với idempotency key ổn định.
4. Worker ghi kết quả reservation và trạng thái order trong transaction khác.
5. Khi order được xác nhận, ghi event `OrderConfirmed` vào outbox.
6. Publisher gửi event/email; consumer xử lý lặp an toàn bằng event ID hoặc idempotency key.
7. Nếu một bước thất bại, state machine ghi nhận `RETRYING`, `FAILED` hoặc cần compensation.

Quy trình này phức tạp hơn một method duy nhất, nhưng làm rõ các điểm commit, thời điểm thực hiện side effect và cách xử lý retry. Nếu nghiệp vụ yêu cầu reservation phải được giải phóng khi đơn hàng thất bại, cần một hành động compensation có idempotency riêng.

## 26. Cách kiểm thử thời điểm và số lần đánh giá

Kiểm thử side effect cần xác nhận không chỉ kết quả cuối mà cả thời điểm và số lần thực hiện.

| Tình huống | Điều cần kiểm tra |
|---|---|
| Lazy stream | Không có side effect trước terminal operation |
| Short-circuit | Chỉ những phần tử cần thiết được tiêu thụ; code không dựa vào side effect của phần còn lại |
| Reuse stream | Stream không bị tiêu thụ lại ngoài hợp đồng |
| Parallel stream | Không có race trên mutable state; thứ tự không bị giả định sai |
| Deferred lambda | Giá trị đọc là snapshot hay trạng thái tại lúc gọi được xác định rõ |
| Transaction rollback | Side effect ngoài database không bị hiểu nhầm là đã rollback |
| Retry | Cùng idempotency key không tạo operation nghiệp vụ trùng |
| Outbox publisher | Event có thể gửi lại; consumer deduplicate đúng |
| Reactive subscription | Biết publisher chạy khi assembly hay subscription và có bao nhiêu subscriber |
| Cancellation | Hủy subscription không bị hiểu nhầm là hủy chắc chắn side effect bên ngoài |
| Reconciliation | Chạy lặp khi đã đạt desired state không tạo thêm tài nguyên |
| Cache/memoization | Kết quả cũ không bị dùng khi yêu cầu cần dữ liệu mới |

Với test thời gian, có thể inject `Clock` thay vì gọi `Instant.now()` trực tiếp. Với retry, dùng fake gateway có thể mô phỏng tình huống server đã xử lý nhưng response bị timeout. Với outbox, test crash/retry ở ranh giới publish và đánh dấu delivered.

## 27. Câu hỏi để đọc một computation có thể trì hoãn

Khi xem một stream, query, lambda, publisher hoặc specification, hãy hỏi:

1. Dòng code đang tạo giá trị hay tạo một mô tả để thực hiện sau?
2. Đâu là điểm kích hoạt đánh giá: terminal operation, execute, solve, subscribe hay callback?
3. Dữ liệu được đọc lúc tạo mô tả hay lúc thực thi?
4. Computation có thể được đánh giá nhiều lần hoặc không lần nào không?
5. Có short-circuit, caching, memoization hoặc parallel execution không?
6. Lambda/callback capture snapshot hay reference mutable?
7. Side effect nào xảy ra và hệ thống có bảo đảm thứ tự không?
8. Transaction nào bảo vệ database change và thời điểm commit là khi nào?
9. Side effect ngoài database có thể xảy ra trước rollback hoặc bị lặp khi retry không?
10. Có idempotency key, deduplication, outbox hoặc compensation phù hợp không?
11. Nếu computation bị cancel hoặc process crash, tài nguyên và trạng thái được dọn thế nào?
12. Chạy lại cùng mô tả có hội tụ về cùng trạng thái hay tạo thêm side effect?

Thời điểm đánh giá là một phần của ý nghĩa chương trình. Một biểu thức eager đọc snapshot ngay lập tức; một computation lazy có thể đọc trạng thái mới hơn khi được tiêu thụ; một callback có thể chạy nhiều lần; một transaction chỉ bảo vệ các resource tham gia vào nó; một retry có thể lặp side effect; và một controller desired-state có thể reconcile cùng mô tả qua nhiều vòng. Khi làm rõ thời điểm tạo, thời điểm đánh giá, số lần gọi, ranh giới commit và tính idempotent, ta mới có thể dùng các mô hình khai báo mà không vô tình biến tối ưu hóa hoặc trì hoãn thực thi thành lỗi nhất quán dữ liệu.
