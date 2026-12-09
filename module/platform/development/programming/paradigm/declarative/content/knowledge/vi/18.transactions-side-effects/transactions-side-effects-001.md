# Đặc tả đọc dữ liệu và đặc tả làm thay đổi thế giới bên ngoài

Một chương trình có thể cần trả lời câu hỏi về trạng thái hiện tại, hoặc yêu cầu thế giới bên ngoài thay đổi. Hai nhu cầu này trông gần nhau trong mã nguồn nhưng có hợp đồng rất khác nhau. Một thao tác đọc nên mô tả dữ liệu cần lấy và hạn chế thay đổi trạng thái quan sát được. Một thao tác ghi hoặc command có thể cập nhật cơ sở dữ liệu, gửi thông điệp, gọi dịch vụ thanh toán, gửi email hay tạo tài nguyên từ xa.

Trong lập trình khai báo, câu truy vấn thường mô tả **dữ liệu nào cần có**; command hoặc desired-state specification mô tả **điều gì cần được thực hiện hoặc trạng thái nào cần đạt**. Engine có thể chọn cách thực thi, tối ưu truy vấn hoặc điều phối controller, nhưng tác dụng phụ vẫn cần được quản lý rõ ràng.

Ranh giới này liên quan đến Command-Query Separation (CQS), CQRS, transaction, tính idempotent và xử lý lỗi phân tán. Hiểu các khái niệm đó giúp thiết kế API, SQL, Java Stream và controller có thể dự đoán, kiểm thử và phục hồi khi một bước thất bại.

## 1. Đọc dữ liệu và thay đổi trạng thái là hai hợp đồng khác nhau

Command-Query Separation đề xuất phân biệt hai loại thao tác:

- **Query:** trả về thông tin về trạng thái hiện tại và không làm thay đổi trạng thái quan sát được của hệ thống.
- **Command:** yêu cầu hệ thống thay đổi trạng thái; kết quả chính là việc thay đổi được chấp nhận hoặc hoàn tất.

Ví dụ trong hệ thống bán hàng:

| Nhu cầu | Loại thao tác | Ví dụ |
|---|---|---|
| Xem chi tiết đơn hàng | Query | Lấy đơn hàng theo ID |
| Tìm đơn hàng đang giao | Query | Lọc theo trạng thái và thời gian |
| Tạo đơn hàng | Command | Lưu đơn hàng mới |
| Hủy đơn hàng | Command | Chuyển trạng thái và giải phóng giữ chỗ |
| Gửi hóa đơn qua email | Command/side effect | Gửi yêu cầu tới dịch vụ email |
| Xem số dư ví | Query | Đọc số dư theo tài khoản |
| Chuyển tiền | Command | Ghi nợ và ghi có theo một quy trình giao dịch |

Một command vẫn có thể trả về dữ liệu như ID, trạng thái hoặc kết quả xử lý. Điểm phân biệt không phải là “query có return, command không return”; điểm phân biệt là mục đích và tác động lên trạng thái.

### Ví dụ tên hàm thể hiện hợp đồng

~~~java
OrderDetails getOrder(OrderId id);       // Query
OrderId createOrder(CreateOrder command); // Command
void cancelOrder(CancelOrder command);    // Command
~~~

Tên hàm giúp người gọi nhận ra liệu họ đang đọc hay yêu cầu một thay đổi. Một hàm tên getOrder mà âm thầm cập nhật trạng thái đã đọc, gửi email hoặc ghi audit bắt buộc sẽ phá vỡ kỳ vọng của caller.

## 2. Side effect là gì?

Side effect (tác dụng phụ) là thay đổi hoặc tương tác mà một phép tính tạo ra ngoài giá trị trả về của nó. Tác dụng phụ không nhất thiết là xấu; hệ thống cần side effect để lưu dữ liệu và tương tác với thế giới bên ngoài. Vấn đề là phải đặt chúng ở đúng ranh giới và làm rõ khi nào chúng xảy ra.

Các side effect thường gặp:

- Ghi hoặc xóa dữ liệu trong database.
- Gửi HTTP request hoặc gọi RPC.
- Publish message lên broker.
- Gửi email, SMS hoặc push notification.
- Ghi file, cập nhật object storage.
- Thay đổi cache dùng chung.
- Tạo/xóa cloud resource.
- Ghi audit log hoặc phát metric/event có ý nghĩa vận hành.
- Thay đổi trạng thái tiến trình, lock hoặc tài nguyên dùng chung.

Không phải mọi tương tác đều có cùng mức độ quan trọng. Ghi metric có thể chấp nhận mất một vài sự kiện; ghi nợ tài khoản thì cần bảo đảm mạnh hơn. Thiết kế phải xác định side effect nào là bắt buộc để hoàn thành use case và side effect nào chỉ hỗ trợ quan sát.

### Hàm thuần và hàm có side effect

Hàm thuần trả về cùng kết quả khi nhận cùng đầu vào và không thay đổi trạng thái bên ngoài:

~~~java
BigDecimal calculateTotal(List<LineItem> items) {
    return items.stream()
        .map(item -> item.price()
            .multiply(BigDecimal.valueOf(item.quantity())))
        .reduce(BigDecimal.ZERO, BigDecimal::add);
}
~~~

Hàm trên chỉ tính toán từ dữ liệu được truyền vào. Nó dễ kiểm thử vì không cần database, mạng hay clock bên ngoài.

Một hàm có side effect:

~~~java
void sendReceipt(Order order) {
    emailClient.send(
        order.customerEmail(),
        renderReceipt(order)
    );
}
~~~

Kết quả của hàm phụ thuộc vào hệ thống email và thao tác có thể đã xảy ra dù caller nhận timeout hoặc exception. Không thể chỉ nhìn giá trị trả về để biết chắc email đã được gửi hay chưa.

Một kiến trúc thường dùng là giữ phần tính toán nghiệp vụ thuần ở lõi và gom I/O vào rìa:

~~~text
Input
  |
  v
Pure decision / domain calculation
  |
  v
Command plan
  |
  v
I/O adapters and side effects
  |
  v
External systems
~~~

Đây thường được gọi là functional core, imperative shell. Phần thuần quyết định cần làm gì; lớp ngoài thực hiện thao tác và quản lý lỗi.

## 3. Đặc tả đọc dữ liệu theo kiểu khai báo

Một query khai báo mô tả tập kết quả cần lấy, không bắt buộc chỉ định từng bước đọc page, duyệt index hay kết hợp bảng theo thứ tự nào.

Ví dụ:

~~~sql
SELECT id, customer_id, total, created_at
FROM orders
WHERE status = 'PAID'
  AND created_at >= :from_time
ORDER BY created_at DESC;
~~~

Query mô tả:

- Chọn các cột cần trả về.
- Lọc đơn hàng đã thanh toán.
- Giới hạn theo thời điểm.
- Sắp xếp kết quả theo thời gian giảm dần.

Database optimizer có thể chọn index, join strategy, scan method và execution plan. Caller nêu kết quả cần có; engine quyết định cách lấy dữ liệu.

Một query như vậy thường được coi là thao tác đọc. Nhưng không nên suy ra rằng mọi câu lệnh bắt đầu bằng SELECT luôn hoàn toàn không có side effect. Một số database cho phép function có tác dụng phụ, sequence advancement, locking clause hoặc extension đặc biệt. Cần đánh giá ngữ nghĩa thực tế của câu lệnh và hàm được gọi.

### Query có thể có chi phí mà không thay đổi dữ liệu

Một query chỉ đọc vẫn có thể:

- Tiêu thụ CPU, memory, I/O và connection pool.
- Giữ snapshot hoặc lock tùy isolation và cú pháp.
- Gọi function tốn kém.
- Ghi query log hoặc audit ở tầng hạ tầng.
- Truy vấn dịch vụ khác thông qua foreign data wrapper hoặc extension.

Vì vậy, “read-only” nói về hợp đồng thay đổi dữ liệu nghiệp vụ, không có nghĩa thao tác không tiêu thụ tài nguyên hay không tạo bất kỳ dấu vết vận hành nào.

### Read-only transaction

Trong Spring, có thể đánh dấu một phương thức đọc:

~~~java
@Transactional(readOnly = true)
public OrderDetails getOrder(OrderId id) {
    return orderRepository.findDetails(id);
}
~~~

readOnly là một hint cho transaction infrastructure và persistence provider. Tùy transaction manager, driver và database, nó có thể giúp tối ưu hoặc đặt transaction ở chế độ chỉ đọc. Không nên xem annotation này như một bảo đảm phổ quát rằng mọi lệnh ghi đều bị chặn. Nếu cần cấm ghi, phải có cơ chế enforcement phù hợp ở database hoặc tầng truy cập dữ liệu.

## 4. Đặc tả làm thay đổi thế giới bên ngoài

Một command mô tả thay đổi được yêu cầu. Ví dụ:

~~~java
public record CreateOrder(
    CustomerId customerId,
    List<CreateOrderLine> lines,
    String idempotencyKey
) {}
~~~

Command nói hệ thống cần tạo một đơn hàng từ khách hàng và các dòng hàng. Handler quyết định các bước cần thiết:

1. Xác thực dữ liệu đầu vào.
2. Kiểm tra quy tắc nghiệp vụ.
3. Tính tổng tiền.
4. Tạo aggregate Order.
5. Lưu đơn hàng.
6. Ghi sự kiện cần publish.
7. Trả về ID và trạng thái chấp nhận.

~~~java
@Transactional
public OrderId handle(CreateOrder command) {
    Customer customer = customerRepository
        .getRequired(command.customerId());

    Order order = Order.create(customer, command.lines());
    orderRepository.save(order);
    outboxRepository.save(
        OutboxMessage.orderCreated(order)
    );

    return order.id();
}
~~~

Trong ví dụ, database transaction bảo đảm thay đổi của Order và bản ghi Outbox được commit hoặc rollback cùng nhau nếu chúng nằm trong cùng một transaction resource. Việc publish message thực tế sẽ do một thành phần khác thực hiện sau commit.

Command handler có thể dùng imperative code bên trong để thực hiện kế hoạch. Tính khai báo nằm ở hợp đồng đầu vào và quy tắc nghiệp vụ, không có nghĩa mọi bước I/O phải được viết thành một câu lệnh declarative duy nhất.

## 5. SQL query và SQL command

SQL có cả thao tác đọc lẫn thay đổi dữ liệu:

| Câu lệnh | Vai trò phổ biến | Tác động |
|---|---|---|
| SELECT | Query | Đọc tập kết quả |
| INSERT | Command | Thêm hàng |
| UPDATE | Command | Thay đổi hàng |
| DELETE | Command | Xóa hàng |
| MERGE | Command | Hợp nhất theo điều kiện |
| CREATE / ALTER / DROP | Command quản trị schema | Thay đổi cấu trúc database |

Ví dụ đọc:

~~~sql
SELECT balance
FROM accounts
WHERE account_id = :account_id;
~~~

Ví dụ thay đổi:

~~~sql
UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
~~~

Lệnh UPDATE có điều kiện kiểm tra số dư ngay trong database. Caller cần kiểm tra số hàng bị ảnh hưởng để biết việc ghi nợ có được chấp nhận hay không.

~~~java
int updated = jdbcTemplate.update(
    """
    UPDATE accounts
    SET balance = balance - ?
    WHERE account_id = ?
      AND balance >= ?
    """,
    amount,
    accountId,
    amount
);

if (updated != 1) {
    throw new InsufficientFundsException();
}
~~~

Điều kiện và phép cập nhật được thực hiện như một thao tác database, tránh mô hình đọc số dư trước rồi ghi một giá trị tính ở client mà không kiểm soát cạnh tranh.

### Query có khóa không giống query thuần không khóa

SELECT ... FOR UPDATE thường lấy row lock để phối hợp với transaction khác. Nó không cập nhật cột nghiệp vụ ngay lập tức, nhưng làm thay đổi trạng thái khóa và ảnh hưởng đến các giao dịch đồng thời. Đây là ví dụ cho thấy “đọc” ở mức dữ liệu có thể mang tác động concurrency.

Khi thiết kế query, cần phân biệt:

- Đọc thông thường.
- Đọc trong transaction với snapshot.
- Đọc kèm lock để chuẩn bị cập nhật.
- Đọc có gọi function hoặc extension có side effect.

## 6. Java Stream: biểu thức đọc và phép biến đổi nên hạn chế side effect

Java Stream cho phép mô tả pipeline xử lý tập dữ liệu:

~~~java
List<String> names = customers.stream()
    .filter(Customer::isActive)
    .map(Customer::displayName)
    .sorted()
    .toList();
~~~

Pipeline mô tả lọc, chiếu, sắp xếp và thu thập dữ liệu. Các thao tác trung gian như filter, map, sorted thường được thiết kế để tạo kết quả từ nguồn dữ liệu. Chúng nên là stateless và non-interfering: không làm thay đổi nguồn trong lúc pipeline đang xử lý và không phụ thuộc vào trạng thái mutable dùng chung.

Ví dụ nên tránh:

~~~java
List<String> result = new ArrayList<>();

customers.parallelStream()
    .filter(Customer::isActive)
    .forEach(customer -> result.add(customer.displayName()));
~~~

Nhiều worker có thể đồng thời sửa ArrayList không thread-safe. Thứ tự kết quả cũng không được bảo đảm theo thứ tự nguồn khi dùng forEach trên parallel stream.

Nên dùng collector:

~~~java
List<String> result = customers.parallelStream()
    .filter(Customer::isActive)
    .map(Customer::displayName)
    .toList();
~~~

Nếu cần side effect, hãy đặt ở ranh giới rõ ràng và chọn API phù hợp:

~~~java
List<Email> emails = customers.stream()
    .filter(Customer::isActive)
    .map(Customer::email)
    .toList();

emailGateway.sendBatch(emails);
~~~

Phần stream tạo dữ liệu cần gửi; gateway thực hiện side effect. Cách tách này giúp test phần lọc và mapping mà không phải gọi dịch vụ email.

### Lazy evaluation và tác dụng phụ trong pipeline

Stream trung gian thường lazy. Pipeline chỉ chạy khi có terminal operation. Do đó, đặt side effect trong map hoặc peek có thể khiến hành vi phụ thuộc vào terminal operation, short-circuit hoặc cách engine thực thi.

Ví dụ:

~~~java
long count = customers.stream()
    .peek(customer -> auditLog.record(customer.id()))
    .count();
~~~

Không nên dùng peek để bảo đảm audit cho từng phần tử. Một số implementation có thể tối ưu pipeline mà không cần duyệt từng phần tử khi kết quả đã suy ra được từ kích thước nguồn; các operation short-circuit cũng có thể dừng sớm. Side effect bắt buộc cần một vòng lặp hoặc command rõ ràng, có hợp đồng thực thi và xử lý lỗi.

### Parallel stream không phải cơ chế điều phối side effect

Parallel stream phù hợp với phép tính độc lập, có thể kết hợp kết quả và không phụ thuộc thứ tự. Nó không tự cung cấp:

- Transaction phân tán.
- Retry an toàn.
- Bảo đảm exactly-once.
- Giới hạn tốc độ gọi API.
- Thứ tự gửi thông điệp.
- Cơ chế rollback các side effect đã xảy ra.

Nếu pipeline gọi API cho từng phần tử, hãy dùng executor hoặc messaging workflow có giới hạn concurrency, timeout, retry và observability được thiết kế rõ.

## 7. Transaction bảo vệ một nhóm thay đổi như thế nào?

Transaction gom nhiều thao tác dữ liệu thành một đơn vị logic. Với database transaction, các thuộc tính ACID thường được dùng để mô tả:

- **Atomicity:** các thay đổi trong transaction được commit cùng nhau hoặc rollback theo cơ chế của transaction.
- **Consistency:** transaction phải bảo toàn các constraint/invariant được database và ứng dụng bảo đảm.
- **Isolation:** các transaction đồng thời quan sát và tác động lẫn nhau theo mức isolation được chọn.
- **Durability:** sau khi commit thành công, thay đổi được lưu bền vững theo bảo đảm của database.

Ví dụ chuyển tiền giữa hai tài khoản:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 'A'
  AND balance >= 100;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 'B';

COMMIT;
~~~

Đây chỉ là phác thảo. Ứng dụng phải kiểm tra số hàng bị cập nhật, xác nhận tài khoản đích tồn tại, xử lý lỗi và bảo đảm cả hai lệnh thuộc cùng transaction. Nếu bất kỳ bước bắt buộc nào thất bại, transaction phải rollback.

### Transaction boundary phải bao trùm invariant

Nếu trừ tiền và cộng tiền nằm trong hai transaction riêng, lỗi giữa hai bước có thể làm mất cân bằng. Nếu cả hai cập nhật nằm trong cùng một transaction database, database có thể rollback cả hai khi một bước thất bại.

Ranh giới transaction nên được chọn theo invariant cần bảo vệ, không chỉ theo số method hoặc số repository call.

### Isolation và cạnh tranh

Hai transaction đồng thời có thể đọc cùng một giá trị rồi cùng quyết định cập nhật. Tùy isolation level, database có thể cho phép, khóa hoặc phát hiện xung đột.

Một số anomaly:

- Dirty read: đọc dữ liệu chưa commit từ transaction khác.
- Non-repeatable read: cùng một hàng cho kết quả khác nhau trong một transaction.
- Phantom read: truy vấn cùng điều kiện thấy tập hàng thay đổi.
- Lost update: một cập nhật ghi đè cập nhật của transaction khác.

Có thể dùng optimistic locking với version column, pessimistic locking, atomic update hoặc isolation level cao hơn tùy invariant và tải. Chọn mức isolation mạnh nhất không phải lúc nào cũng tốt nhất; cần đánh giá contention, throughput và retry.

## 8. Transaction trong database không bao trùm HTTP, email hay message broker

Một lỗi thiết kế thường gặp là đặt nhiều side effect vào một method có @Transactional rồi kỳ vọng mọi thứ rollback cùng nhau:

~~~java
@Transactional
public void placeOrder(Order order) {
    orderRepository.save(order);
    paymentClient.charge(order);
    emailClient.sendConfirmation(order);
}
~~~

Nếu email gửi thành công nhưng commit database thất bại, email đã rời hệ thống. Database rollback không thể thu hồi email. Tương tự, nếu payment service đã charge tiền nhưng kết nối bị timeout trước khi caller nhận response, caller không biết chắc giao dịch thanh toán đã thành công hay chưa.

Transaction cục bộ thường chỉ bảo vệ resource tham gia transaction manager đó. Một HTTP call không tự động trở thành thành viên của transaction database.

### Rủi ro khi gọi mạng bên trong transaction

Gọi dịch vụ bên ngoài trong lúc giữ transaction có thể:

- Kéo dài thời gian giữ connection và lock.
- Làm tăng contention và timeout.
- Khiến database transaction phụ thuộc độ trễ của mạng.
- Gây retry không an toàn khi remote side effect đã thành công nhưng response bị mất.
- Tạo trạng thái không đồng bộ giữa database và dịch vụ ngoài.

Nếu cần điều phối nhiều hệ thống, hãy chọn mô hình nhất quán phù hợp thay vì giả định một @Transactional duy nhất bao trùm tất cả.

## 9. Dual-write problem và Transactional Outbox

Giả sử sau khi tạo đơn hàng, ứng dụng phải lưu Order vào database và publish OrderCreated lên message broker.

Một cách làm ngây thơ:

~~~java
@Transactional
public void createOrder(Order order) {
    orderRepository.save(order);
    messageBroker.publish(new OrderCreated(order.id()));
}
~~~

Có hai thứ tự lỗi:

- Publish trước, database rollback sau: consumer nhận event cho đơn hàng không tồn tại.
- Database commit trước, publish thất bại: đơn hàng tồn tại nhưng consumer không nhận được event.

Đây là dual-write problem: hai hệ thống độc lập cần thay đổi nhưng không có transaction nguyên tử chung.

### Outbox pattern

Transactional Outbox ghi dữ liệu nghiệp vụ và một bản ghi sự kiện vào cùng database transaction:

~~~java
@Transactional
public OrderId createOrder(CreateOrder command) {
    Order order = Order.create(command);
    orderRepository.save(order);

    outboxRepository.save(
        OutboxMessage.pending(
            "OrderCreated",
            order.id().toString(),
            serialize(new OrderCreated(order.id()))
        )
    );

    return order.id();
}
~~~

Nếu transaction commit, cả Order và outbox record cùng tồn tại. Nếu rollback, cả hai đều không tồn tại.

Một dispatcher độc lập đọc các outbox record chưa gửi và publish lên broker:

~~~text
Command handler
      |
      v
Database transaction
  |             |
  v             v
Order row    Outbox row
  |             |
  +---- COMMIT -+
                |
                v
          Outbox dispatcher
                |
                v
            Message broker
                |
                v
              Consumer
~~~

Outbox giải quyết tính nguyên tử giữa dữ liệu nghiệp vụ và ý định phát event trong cùng database. Nó không làm cho publish và đánh dấu đã gửi trở thành một transaction nguyên tử với broker.

### Vì sao consumer vẫn cần idempotency?

Dispatcher có thể publish thành công rồi crash trước khi đánh dấu outbox record đã gửi. Khi chạy lại, nó có thể publish message lần nữa. Đây là giao nhận ít nhất một lần (at-least-once) trong nhiều thiết kế phổ biến.

Consumer nên lưu event ID đã xử lý hoặc dùng một thao tác ghi có khóa duy nhất để cùng một event không áp dụng nghiệp vụ hai lần.

Outbox có thể được triển khai bằng polling hoặc change data capture. Cần xác định cách retry, thứ tự event, partition key, retention và dọn dẹp record đã xử lý.

## 10. Idempotency: lặp lại command mà không nhân đôi tác dụng phụ

Một thao tác idempotent có cùng hiệu ứng cuối khi được thực hiện một lần hoặc nhiều lần với cùng định danh/yêu cầu. Về mặt toán học, một phép biến đổi idempotent f thỏa f(f(x)) = f(x).

Ví dụ đặt trạng thái tài nguyên thành ACTIVE thường có thể idempotent:

~~~http
PUT /resources/123
Content-Type: application/json

{ "desiredStatus": "ACTIVE" }
~~~

Gửi lại cùng yêu cầu có thể tiếp tục đưa tài nguyên về ACTIVE mà không tạo thêm một tài nguyên mới.

Ngược lại, command “tăng số dư thêm 100” không idempotent nếu thực hiện hai lần sẽ tăng 200. Command “đặt số dư thành 500” có thể idempotent về giá trị cuối, nhưng vẫn cần xem xét audit, version và cạnh tranh.

### Idempotency key

Đối với thao tác tạo đơn hàng hoặc thanh toán, client có thể gửi một idempotency key:

~~~http
POST /payments
Idempotency-Key: checkout-7f83a
Content-Type: application/json

{
  "orderId": "order-104",
  "amount": 125000
}
~~~

Server lưu key cùng kết quả xử lý. Nếu cùng key được gửi lại, server trả lại kết quả đã lưu hoặc tiếp tục trạng thái xử lý hiện có thay vì tạo charge mới.

Một thiết kế idempotency cần quy định:

- Key có phạm vi theo tenant, người dùng hay endpoint?
- Key được giữ trong bao lâu?
- Cùng key nhưng payload khác nhau thì trả lỗi gì?
- Hai request cùng key đến đồng thời được serialize thế nào?
- Kết quả đang xử lý được biểu diễn ra sao?
- Khi downstream timeout, key có thể được dùng để tra cứu trạng thái không?

Không nên chỉ dùng cache trong memory cho idempotency nếu request có thể đi tới nhiều instance hoặc server restart. Thường cần một kho lưu trữ dùng chung với unique constraint hoặc cơ chế atomic claim.

## 11. Retry chỉ an toàn khi hiểu trạng thái sau lỗi

Timeout không chứng minh thao tác thất bại. Có thể server đã thực hiện side effect nhưng response bị mất trên đường về.

Ví dụ:

~~~text
Client sends charge request
          |
          v
Payment service charges card
          |
          v
Response is lost
          |
          v
Client sees timeout
~~~

Nếu client gửi lại một command không có idempotency key, khách hàng có thể bị charge hai lần.

### Phân loại lỗi

| Loại lỗi | Cách xử lý thường gặp |
|---|---|
| Validation error | Không retry; sửa dữ liệu |
| Authentication/authorization error | Không retry tự động nếu credential/quyền chưa đổi |
| Conflict/version mismatch | Đọc lại trạng thái, tính lại hoặc báo conflict |
| Rate limit | Retry theo hướng dẫn/backoff và giới hạn |
| Timeout với side effect không rõ kết quả | Tra cứu bằng idempotency key hoặc trạng thái nghiệp vụ |
| Lỗi tạm thời trước khi request được gửi | Có thể retry có giới hạn |
| Lỗi vĩnh viễn từ downstream | Dừng, báo lỗi và xử lý theo nghiệp vụ |

### Exponential backoff và jitter

Retry liên tục có thể làm dịch vụ đang lỗi càng quá tải. Exponential backoff tăng dần thời gian chờ; jitter thêm độ ngẫu nhiên để nhiều client không cùng retry đúng một thời điểm.

~~~text
delay = min(maxDelay, baseDelay * 2^attempt) + jitter
~~~

Cần giới hạn số lần thử và tổng thời gian. Retry policy nên đặt ở một tầng có đủ thông tin về idempotency và trạng thái nghiệp vụ, tránh retry lặp ở nhiều tầng khiến số request tăng theo cấp số nhân.

## 12. Saga khi một nghiệp vụ đi qua nhiều dịch vụ

Nếu một quy trình cần cập nhật nhiều hệ thống độc lập, một database transaction đơn lẻ không thể rollback mọi hệ thống. Saga chia quy trình thành các bước cục bộ, mỗi bước commit trong hệ thống của nó. Khi bước sau thất bại, quy trình có thể chạy hành động bù (compensating action) cho các bước đã hoàn thành.

Ví dụ đặt hàng:

~~~text
Create order
    |
    v
Reserve inventory
    |
    v
Charge payment
    |
    v
Arrange shipment
    |
    v
Order completed
~~~

Nếu charge payment thất bại sau khi đã reserve inventory, saga có thể release inventory reservation. Nếu arrange shipment thất bại sau khi charge, nghiệp vụ có thể refund payment và release reservation.

Hành động bù không phải rollback thời gian. Một email đã gửi không thể “chưa từng được gửi”; một khoản hoàn tiền là giao dịch mới đối ứng với khoản charge. Compensation có thể thất bại và cũng cần retry, idempotency cùng giám sát.

### Orchestration và choreography

- **Orchestration:** một coordinator theo dõi trạng thái saga và quyết định bước tiếp theo.
- **Choreography:** các dịch vụ phản ứng với event của nhau mà không có coordinator trung tâm.

Orchestration thường dễ thấy toàn bộ luồng và trạng thái; choreography giảm phụ thuộc vào một bộ điều phối nhưng có thể làm luồng nghiệp vụ phân tán khó truy vết. Chọn theo số bước, yêu cầu quan sát, khả năng thay đổi và mức độ phối hợp.

### State machine của saga

Một saga nên có trạng thái rõ:

| Trạng thái | Ý nghĩa |
|---|---|
| STARTED | Quy trình được khởi tạo |
| INVENTORY_RESERVED | Hàng đã được giữ |
| PAYMENT_CHARGED | Thanh toán đã thành công |
| SHIPMENT_REQUESTED | Đã yêu cầu vận chuyển |
| COMPLETED | Quy trình hoàn tất |
| COMPENSATING | Đang thực hiện hành động bù |
| COMPENSATED | Đã bù các bước có thể bù |
| FAILED_MANUAL_REVIEW | Cần can thiệp vì không thể tự phục hồi |

Trạng thái bền vững giúp khôi phục quy trình sau restart và điều tra các bước đã xảy ra.

## 13. CQS và CQRS có liên quan nhưng không đồng nghĩa

Command-Query Separation là nguyên tắc thiết kế ở mức thao tác: query đọc, command thay đổi trạng thái.

CQRS (Command Query Responsibility Segregation) là một kiến trúc tách mô hình xử lý command và mô hình phục vụ query. Hai mô hình có thể dùng cùng database hoặc các store khác nhau; CQRS không bắt buộc event sourcing.

Ví dụ:

~~~text
                 Commands
                    |
                    v
              Command model
                    |
                    v
              Write database
                    |
                    v
                 Events
                    |
                    v
             Projection updater
                    |
                    v
               Read model
                    |
                    v
                  Queries
~~~

Command model tối ưu cho invariant và cập nhật nghiệp vụ. Read model tối ưu cho truy vấn, tìm kiếm hoặc hiển thị màn hình. Khi read model được cập nhật bất đồng bộ, có thể xuất hiện eventual consistency.

Không cần dùng CQRS cho mọi CRUD application. Nếu mô hình ghi và đọc đơn giản, cùng một database và model có thể dễ bảo trì hơn. CQRS hữu ích khi nhu cầu đọc/ghi khác biệt đáng kể, read model cần cấu trúc riêng hoặc quy trình cập nhật có nhiều event.

## 14. Eventual consistency và read-after-write

Khi command ghi vào write model rồi projection cập nhật read model bất đồng bộ, query ngay sau command có thể chưa thấy dữ liệu mới.

Ví dụ:

1. Client gửi command tạo Order.
2. Write database commit Order.
3. Event được publish.
4. Projection consumer cập nhật read database.
5. Client query danh sách Order trước khi bước 4 hoàn tất.

Kết quả query có thể chưa hiển thị Order vừa tạo.

API cần công bố ngữ nghĩa:

- Command response chỉ xác nhận đã chấp nhận hay đã commit?
- Query có đọc từ primary hay replica?
- Read model có độ trễ dự kiến nào?
- Client có thể chờ đến khi projection bắt kịp không?
- Có thể query trạng thái command bằng operation ID không?

### Các cách xử lý read-after-write

- Trả về dữ liệu vừa tạo trong command response để client không phải query ngay.
- Đọc từ write model/primary trong một khoảng thời gian nếu yêu cầu cần read-your-writes.
- Trả operation ID và cho client polling trạng thái.
- Dùng version/sequence để xác định read model đã xử lý tới event nào.
- Thiết kế UI thể hiện trạng thái đang đồng bộ.

Không nên hứa strong consistency nếu query thực tế đọc từ read replica hoặc projection cập nhật bất đồng bộ.

## 15. Desired state cũng có thể dẫn đến side effect

Trong hệ thống declarative configuration, người dùng có thể khai báo trạng thái mong muốn:

~~~yaml
deployment:
  name: order-api
  replicas: 4
  image: example/order-api:v3
~~~

Controller đọc desired state và actual state, sau đó tạo hoặc xóa pod, cập nhật workload hay gọi API hạ tầng để hội tụ.

Điểm quan trọng:

- Tài liệu desired state là mô tả mục tiêu, không phải lịch sử các bước đã chạy.
- Controller có thể reconcile nhiều lần.
- Side effect cần idempotent hoặc có cơ chế phát hiện trạng thái đã thực hiện.
- Một lần reconcile có thể dừng giữa chừng; lần sau phải tiếp tục an toàn.
- Nhiều controller cần ranh giới ownership rõ để không ghi đè nhau.

Ví dụ, yêu cầu “đảm bảo có bốn replica” có thể được xử lý bằng cách tạo thêm pod nếu chỉ có ba, hoặc xóa bớt nếu có năm. Controller không cần người dùng chỉ rõ “tạo pod thứ tư” hay “xóa pod thứ năm”.

### Đọc trạng thái và áp dụng thay đổi

Một vòng reconcile thường có:

~~~text
Read desired state
       |
       v
Read actual state
       |
       v
Compute difference
       |
       v
Plan allowed changes
       |
       v
Apply side effects
       |
       v
Observe actual state again
~~~

Việc đọc desired/actual state là query. Việc tạo tài nguyên hoặc thay đổi cấu hình là command/side effect. Tách hai phần giúp kiểm thử phép tính chênh lệch độc lập với adapter thực thi.

## 16. Thiết kế API tách query và command

Một API rõ ràng thường phân biệt endpoint đọc với endpoint yêu cầu thay đổi:

~~~http
GET /orders/104
~~~

Trả về representation của đơn hàng. Request GET không nên kích hoạt thay đổi nghiệp vụ như charge payment hay hủy reservation.

~~~http
POST /orders
Idempotency-Key: order-create-abc
Content-Type: application/json

{
  "customerId": "customer-7",
  "lines": [
    { "productId": "book-3", "quantity": 2 }
  ]
}
~~~

POST yêu cầu tạo đơn hàng và có thể tạo side effect. Server cần xác thực, kiểm tra quyền, áp dụng idempotency và trả kết quả phù hợp.

~~~http
GET /operations/order-create-abc
~~~

Endpoint này có thể cho biết command đã được tiếp nhận, đang xử lý, thành công hay thất bại nếu command chạy bất đồng bộ.

### HTTP method và hợp đồng side effect

HTTP định nghĩa GET là safe theo ngữ nghĩa: client không yêu cầu thay đổi trạng thái tài nguyên. GET vẫn có thể tạo log, metric hoặc cache bookkeeping ở hạ tầng; điều đó không làm nó trở thành command nghiệp vụ. Không nên dùng GET để thực hiện hành động như gửi email, tạo đơn hàng hoặc trừ tiền.

PUT thường được thiết kế idempotent đối với trạng thái tài nguyên đích; POST không mặc định idempotent. Nhưng hành vi cụ thể còn phụ thuộc API contract và implementation. Nếu client cần retry POST, hãy có idempotency key hoặc một cơ chế chống trùng tương đương.

## 17. Kiểm thử query và command theo cách khác nhau

Query và command cần chiến lược kiểm thử riêng vì hợp đồng của chúng khác nhau.

### Kiểm thử query

- Đúng tập dữ liệu và điều kiện lọc.
- Đúng projection, sort, pagination và null semantics.
- Không sửa dữ liệu nghiệp vụ.
- Xử lý quyền truy cập và tenant isolation.
- Kiểm tra execution plan/index cho query quan trọng.
- Kiểm tra snapshot/consistency nếu query nằm trong transaction.
- Kiểm tra dữ liệu nhạy cảm không bị trả dư.

### Kiểm thử command

- Điều kiện đầu vào và invariant được xác thực.
- Transaction commit hoặc rollback đúng.
- Không tạo side effect khi validation thất bại.
- Idempotency key ngăn thao tác trùng.
- Retry không nhân đôi side effect.
- Event/outbox được ghi cùng transaction nghiệp vụ.
- Lỗi downstream được biểu diễn và phục hồi theo policy.
- Compensation và saga state được cập nhật đúng.

### Kiểm thử phân biệt query và command

Một test hữu ích là chụp trạng thái nghiệp vụ trước và sau query:

1. Tạo fixture.
2. Gọi query.
3. Đọc lại dữ liệu từ nguồn độc lập.
4. Xác nhận không có thay đổi nghiệp vụ ngoài hợp đồng.

Với command:

1. Gửi command.
2. Xác nhận trạng thái sau khi commit.
3. Gửi lại cùng command/key.
4. Xác nhận không tạo thêm hiệu ứng ngoài mong đợi.
5. Mô phỏng timeout hoặc crash tại các điểm ranh giới.

Đừng chỉ mock mọi repository và HTTP client rồi khẳng định transaction đúng. Cần integration test với database hoặc transaction manager thực tế cho các invariant quan trọng.

## 18. Quan sát và vận hành side effect

Side effect cần được theo dõi để biết nó đã được yêu cầu, thực hiện, thất bại hay đang chờ retry.

Thông tin hữu ích:

- Command ID và idempotency key.
- Aggregate/resource ID.
- Correlation ID và causation ID.
- Tên side effect hoặc event.
- Trạng thái pending, in-progress, succeeded, failed hoặc compensating.
- Số lần retry và thời điểm retry tiếp theo.
- Downstream service và latency.
- Transaction outcome.
- Outbox lag và số record chưa publish.
- Saga age và trạng thái bước hiện tại.

Không ghi secret, token hoặc payload nhạy cảm vào log. Có thể ghi hash, ID tham chiếu và metadata tối thiểu để điều tra.

### Metric nên có

| Metric | Câu hỏi được trả lời |
|---|---|
| Query latency | Truy vấn mất bao lâu? |
| Command success/failure rate | Bao nhiêu command hoàn thành? |
| Transaction rollback rate | Bao nhiêu transaction bị rollback? |
| Retry count | Hệ thống phải thử lại bao nhiêu lần? |
| Duplicate command count | Có bao nhiêu request trùng được nhận diện? |
| Outbox pending age | Event chờ publish lâu nhất bao lâu? |
| Consumer lag | Read model hoặc consumer chậm bao nhiêu? |
| Saga stuck count | Có quy trình nào bị kẹt ở trạng thái trung gian? |

Metric giúp phát hiện vấn đề; tracing và log có correlation ID giúp lần theo một command qua nhiều dịch vụ.

## 19. Những lỗi thiết kế thường gặp

### Query có side effect nghiệp vụ ẩn

Ví dụ endpoint xem đơn hàng lại gửi email hoặc cập nhật trạng thái. Caller không thể retry hoặc cache query an toàn vì mỗi lần đọc có thể thay đổi thế giới.

### Coi transaction database là transaction toàn hệ thống

Rollback database không hoàn tác HTTP request, email hoặc message đã được gửi. Dùng outbox, saga hoặc cơ chế phối hợp phù hợp.

### Retry command không idempotent

Timeout có thể xảy ra sau khi side effect đã hoàn tất. Dùng idempotency key, deduplication hoặc trạng thái operation để tránh thực hiện lặp.

### Dùng side effect bên trong Java Stream pipeline

Lazy evaluation, short-circuit và parallel execution khiến số lần hoặc thứ tự side effect khó đoán. Tách transformation khỏi I/O.

### Giữ transaction mở trong lúc chờ mạng

Điều này làm tăng thời gian giữ lock và connection, đồng thời không tạo atomicity giữa database và dịch vụ ngoài.

### Dùng CQRS quá sớm

Tách write/read model làm tăng số thành phần, eventual consistency và chi phí vận hành. Chỉ áp dụng khi nhu cầu thực sự cần.

### Không công bố consistency của query

Client có thể query ngay sau command nhưng đọc từ replica chưa cập nhật. API cần nói rõ read-after-write và trạng thái xử lý.

### Không có trạng thái phục hồi

Một quy trình nhiều bước không lưu trạng thái trung gian sẽ khó tiếp tục sau crash và khó biết đã hoàn thành side effect nào.

## 20. Quy trình thiết kế một use case có cả đọc và ghi

Khi phân tích một nghiệp vụ, có thể đi theo trình tự:

1. Liệt kê câu hỏi cần trả lời và tách query khỏi command.
2. Xác định trạng thái nghiệp vụ mà command được phép thay đổi.
3. Viết invariant phải luôn đúng.
4. Xác định phần tính toán thuần có thể kiểm thử độc lập.
5. Chọn transaction boundary bao trùm invariant trong cùng resource.
6. Liệt kê side effect ngoài database và thời điểm chúng được phát ra.
7. Với dual-write, cân nhắc transactional outbox.
8. Với request có thể gửi lại, thiết kế idempotency key và deduplication.
9. Với nhiều dịch vụ, xác định saga/compensation và trạng thái phục hồi.
10. Công bố consistency của read model và cách client quan sát tiến độ.
11. Thiết kế test cho success, failure, timeout, retry và duplicate.
12. Thêm log, metric và tracing để theo dõi side effect.

Một sơ đồ quyết định:

~~~text
Use case
   |
   v
Chỉ cần đọc dữ liệu?
   | Yes
   v
Query contract, không đổi trạng thái nghiệp vụ

   No
   |
   v
Cần thay đổi trạng thái?
   |
   v
Command + validation + transaction boundary
   |
   v
Có side effect ở hệ thống khác?
   | No
   +----> Commit local transaction
   |
   Yes
   |
   v
Outbox / idempotency / saga / compensation
   |
   v
Observe and recover
~~~

## Kết luận

Query mô tả dữ liệu cần đọc và nên giữ hợp đồng không làm thay đổi trạng thái nghiệp vụ. Command mô tả một thay đổi được yêu cầu và cần xác định rõ invariant, transaction boundary cùng side effect. SQL optimizer có thể chọn cách thực thi query; Java Stream có thể mô tả phép biến đổi dữ liệu, nhưng side effect trong pipeline dễ bị ảnh hưởng bởi lazy và parallel execution. Database transaction chỉ bảo vệ các resource tham gia transaction đó, không tự rollback HTTP, email hay message broker. Outbox giúp ghi ý định phát event cùng transaction; idempotency làm retry an toàn hơn; saga điều phối các bước phân tán bằng hành động bù; CQRS tách mô hình đọc/ghi khi nhu cầu đủ lớn. Khi phân biệt rõ query, command và side effect, hệ thống dễ kiểm thử, quan sát và phục hồi hơn.
