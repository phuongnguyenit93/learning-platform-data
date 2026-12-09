# Ranh giới giao dịch và kết quả khi một bước thất bại

Một thao tác nghiệp vụ thường gồm nhiều bước có liên quan: kiểm tra đơn hàng, giữ tồn kho, ghi thanh toán, cập nhật trạng thái và phát thông báo. Nếu bước giữa chừng thất bại, hệ thống phải xác định những thay đổi nào được giữ lại, những thay đổi nào phải hoàn tác và trạng thái nào cần được xử lý tiếp.

**Ranh giới giao dịch** (*transaction boundary*) xác định nhóm thao tác được xem là một đơn vị nhất quán. Trong một transaction cơ sở dữ liệu, các thay đổi thuộc transaction được commit cùng nhau hoặc rollback theo ngữ nghĩa của DBMS. Nhưng một nghiệp vụ có thể đi qua nhiều tài nguyên: database, message broker, dịch vụ thanh toán, email hoặc hệ thống kho. Các tài nguyên này thường không cùng nằm trong một transaction cục bộ.

Vì vậy, thiết kế giao dịch cần trả lời ba câu hỏi: đâu là ranh giới nguyên tử, điều gì xảy ra khi từng bước thất bại và cách hệ thống khôi phục trạng thái khi không thể rollback mọi tác động. Đây là phần quan trọng của lập trình khai báo: ta xác định trạng thái nào được phép quan sát sau thành công hoặc thất bại, rồi chọn transaction, compensation, retry và cơ chế phát sự kiện để giữ hợp đồng đó.

## 1. Transaction là một đơn vị công việc có kết quả nhất quán

Giả sử chuyển 100.000 đồng từ tài khoản A sang tài khoản B. Nghiệp vụ cần:

1. Trừ tiền tài khoản A.
2. Cộng tiền tài khoản B.
3. Ghi nhận giao dịch chuyển tiền.

Nếu bước 1 và 2 thành công nhưng bước 3 thất bại, hệ thống có thể đã thay đổi số dư nhưng thiếu lịch sử giao dịch. Nếu bước 1 thành công rồi bước 2 thất bại, tiền có thể biến mất khỏi tài khoản nguồn mà không đến tài khoản đích.

Một transaction gom các cập nhật liên quan thành một đơn vị:

```sql
BEGIN;

UPDATE account
SET balance = balance - :amount
WHERE account_id = :source_id
  AND balance >= :amount;

-- Ứng dụng kiểm tra đúng một hàng đã được cập nhật.

UPDATE account
SET balance = balance + :amount
WHERE account_id = :target_id;

-- Ứng dụng kiểm tra đúng một hàng đã được cập nhật.

INSERT INTO transfer(transfer_id, source_id, target_id, amount)
VALUES (:transfer_id, :source_id, :target_id, :amount);

COMMIT;
```

Nếu một bước không thỏa điều kiện, ứng dụng phải rollback thay vì commit một phần. Đây là phác thảo SQL; cú pháp placeholder phụ thuộc driver và DBMS. JDBC thường dùng `?`, PostgreSQL protocol dùng `$1`, `$2`; named parameter như `:amount` thường do framework hoặc query builder hỗ trợ.

Trước khi chạy, hợp đồng nghiệp vụ còn phải xác nhận `amount > 0`, hai tài khoản tồn tại, tài khoản nguồn khác tài khoản đích và hai tài khoản dùng cùng loại tiền hoặc có quy tắc quy đổi rõ ràng. Câu SQL minh họa chưa thay thế những kiểm tra đó.

Transaction không tự hiểu nghiệp vụ. Nó chỉ bảo vệ những thao tác thực sự tham gia cùng transaction. Ứng dụng vẫn phải kiểm tra số hàng bị ảnh hưởng, xác nhận tài khoản nguồn/đích hợp lệ và bảo đảm mọi câu lệnh cần thiết nằm trong đúng transaction.

## 2. ACID và điều mà transaction bảo đảm

Transaction cơ sở dữ liệu thường được mô tả bằng bốn thuộc tính ACID:

| Thuộc tính | Ý nghĩa | Câu hỏi thiết kế |
|---|---|---|
| Atomicity | Các thay đổi thuộc transaction được áp dụng như một đơn vị | Nếu bước thứ ba lỗi, hai bước trước có bị hoàn tác không? |
| Consistency | Transaction đưa dữ liệu từ một trạng thái hợp lệ sang trạng thái hợp lệ theo các constraint được bảo vệ | Bất biến nào phải đúng trước và sau commit? |
| Isolation | Các transaction đồng thời không được quan sát lẫn nhau theo cách vượt quá mức cô lập đã chọn | Hai request cùng giữ một ghế có thể cùng thành công không? |
| Durability | Sau khi commit được xác nhận, thay đổi được lưu bền theo bảo đảm của DBMS và cấu hình lưu trữ | Sau restart, kết quả đã commit có còn không? |

ACID áp dụng cho phạm vi transaction mà hệ quản trị quản lý. Nó không tự động bao gồm việc gửi email, gọi API thanh toán hoặc publish message tới broker khác. Muốn bảo đảm nhất quán giữa nhiều tài nguyên, cần một kiến trúc giao dịch phân tán hoặc một quy trình phối hợp như outbox/saga.

### 2.1. Consistency phụ thuộc vào bất biến được khai báo

DBMS có thể bảo vệ `NOT NULL`, `CHECK`, `UNIQUE`, foreign key và các constraint khác. Nhưng một transaction vẫn có thể commit trạng thái sai nghiệp vụ nếu các điều kiện quan trọng chưa được mô hình hóa hoặc kiểm tra.

Ví dụ, transaction trừ số dư có thể commit số âm nếu không có điều kiện `balance >= amount` và không có `CHECK (balance >= 0)`. Transaction là đơn vị thực thi; constraint và logic nghiệp vụ xác định trạng thái nào hợp lệ.

### 2.2. Isolation không đồng nghĩa mọi transaction chạy tuần tự

Các transaction có thể chạy đồng thời. Isolation level xác định các hiện tượng được phép quan sát. Với một số bất biến, cần unique constraint, khóa hàng, optimistic locking hoặc serializable transaction. Không nên giả định `BEGIN` đơn thuần ngăn race condition.

## 3. Ranh giới transaction nằm ở đâu?

Ranh giới transaction nên bao phủ đúng những thay đổi phải cùng thành công hoặc cùng thất bại. Nếu ranh giới quá hẹp, dữ liệu có thể bị commit một phần. Nếu quá rộng, transaction giữ khóa lâu, tăng tranh chấp và làm rollback nhiều công việc không cần thiết.

Ví dụ tạo đơn hàng có thể chia thành:

```text
Transaction A — ghi nhận đơn hàng:
  kiểm tra dữ liệu đã tải
  tạo order
  tạo order lines
  ghi outbox event
  commit

Sau commit:
  publisher gửi event
  consumer xử lý giữ hàng hoặc giao hàng
```

Nếu tạo đơn hàng và ghi outbox phải cùng tồn tại, chúng nên nằm trong cùng transaction database. Gửi message ra broker thường diễn ra sau commit vì broker không tự tham gia transaction cục bộ của database.

### 3.1. Transaction boundary không nhất thiết trùng với method boundary

Một method có thể gọi nhiều method khác và cùng tham gia một transaction. Ngược lại, một method có thể gọi một dịch vụ ngoài transaction hoặc mở một transaction riêng. Ranh giới thực tế do transaction manager, connection/session và propagation policy quyết định, không chỉ do dấu ngoặc của method.

Khi review, hãy vẽ đường đi từ entry point đến các thao tác lưu trữ và xác định transaction bắt đầu, commit hoặc rollback ở đâu. Kiểm tra cả lời gọi nội bộ, async và callback vì chúng có thể thay đổi ngữ cảnh thực thi.

### 3.2. Giữ transaction ngắn

Tránh thực hiện network call, chờ người dùng, xử lý file lớn hoặc sleep trong khi đang giữ transaction database nếu không cần thiết. Những thao tác này kéo dài thời gian giữ khóa, tăng khả năng timeout và làm giảm throughput.

Một cách thiết kế thường tốt là thực hiện tính toán không có tác dụng phụ trước transaction, mở transaction để đọc/ghi trạng thái cần nguyên tử, commit sớm, rồi thực hiện công việc ngoài database bằng cơ chế bền vững như outbox hoặc job queue.

## 4. Vòng đời: begin, commit và rollback

Một transaction cục bộ thường có các trạng thái khái quát:

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Committed: mọi bước hợp lệ và commit thành công
    Active --> RolledBack: lỗi hoặc rollback được yêu cầu
    Active --> Failed: connection/DBMS gặp lỗi
    Failed --> RolledBack: rollback/cleanup thành công
    Committed --> [*]
    RolledBack --> [*]
```

Trong thực tế, ứng dụng còn phải xử lý trường hợp không biết chắc commit đã thành công hay chưa, ví dụ kết nối bị mất ngay sau khi gửi lệnh commit. Đây là trạng thái mơ hồ đối với caller: transaction có thể đã commit ở database dù client không nhận được phản hồi.

### 4.1. Commit

Commit yêu cầu DBMS xác nhận các thay đổi thuộc transaction. Sau khi commit thành công, transaction kết thúc và các thay đổi trở thành trạng thái đã lưu theo bảo đảm durability của hệ thống.

Không nên trả thành công cho caller trước khi commit được xác nhận nếu hợp đồng API yêu cầu dữ liệu đã bền vững. Nếu trả sớm, caller có thể thấy thành công trong khi transaction sau đó thất bại.

### 4.2. Rollback

Rollback yêu cầu DBMS hủy các thay đổi chưa commit trong transaction. Rollback không hoàn tác những tác động đã xảy ra ngoài transaction, ví dụ email đã gửi, file đã ghi vào thư mục dùng chung hoặc API bên ngoài đã chấp nhận yêu cầu.

Một số thao tác DBMS có semantics riêng. Ví dụ sequence trong PostgreSQL không được hoàn tác theo rollback transaction; việc tiêu thụ một giá trị sequence có thể để lại khoảng trống. Vì vậy, không nên giả định rollback khôi phục mọi trạng thái phụ trợ của DBMS về chính xác như trước.

### 4.3. Rollback-only

Framework transaction có thể đánh dấu transaction hiện tại là rollback-only. Khi đó, dù code bên ngoài tiếp tục và không ném exception, transaction vẫn không được commit thành công. Điều này thường xuất hiện khi một transaction tham gia bị lỗi và đánh dấu rollback-only, hoặc khi code chủ động yêu cầu rollback.

Caller cần hiểu trạng thái này và không coi việc method trả về bình thường là bằng chứng chắc chắn transaction đã commit.

## 5. Điều gì xảy ra khi từng bước thất bại?

Hãy lập bảng kết quả theo điểm lỗi thay vì chỉ ghi “có rollback”.

| Điểm lỗi | Trạng thái database | Trạng thái bên ngoài | Hành động cần thiết |
|---|---|---|---|
| Validation trước transaction | Chưa thay đổi | Chưa thay đổi | Trả lỗi đầu vào |
| Sau khi ghi hàng đầu tiên nhưng trước commit | Chưa commit; rollback toàn transaction | Chưa thay đổi nếu chưa gọi ngoài | Rollback |
| Constraint thất bại ở câu lệnh giữa transaction | Transaction có thể bị đánh dấu lỗi tùy DBMS | Chưa thay đổi nếu chưa gọi ngoài | Rollback transaction và ánh xạ lỗi |
| Commit thành công, phản hồi bị mất | Đã commit | Chưa chắc đã chạy bước sau commit | Tra cứu bằng request/idempotency key |
| Gửi message sau commit thất bại | Database đã commit | Message chưa được gửi | Retry từ outbox hoặc trạng thái bền vững |
| Email gửi thành công nhưng bước sau lỗi | Database có thể rollback hoặc commit tùy thiết kế | Email đã được gửi | Không thể thu hồi email; cần quy trình bù hoặc chấp nhận |
| Consumer xử lý message rồi chết trước khi ack | Consumer có thể đã commit | Broker có thể gửi lại message | Consumer phải idempotent |

Ma trận này cho thấy “thất bại” có nhiều nghĩa. Một lỗi trước commit có thể rollback được; một lỗi sau commit không thể làm transaction cũ quay lại trạng thái chưa commit. Một tác động bên ngoài đã hoàn tất cũng không tự biến mất khi database rollback.

## 6. Exception và rollback trong Java/Spring

Trong Spring, `@Transactional` thường dùng proxy/interceptor để mở transaction trước khi gọi phương thức mục tiêu và commit hoặc rollback khi phương thức kết thúc.

```java
@Service
public class TransferService {
    private final AccountRepository accounts;
    private final TransferRepository transfers;

    public TransferService(
            AccountRepository accounts,
            TransferRepository transfers) {
        this.accounts = accounts;
        this.transfers = transfers;
    }

    @Transactional
    public void transfer(long sourceId, long targetId, BigDecimal amount) {
        Account source = accounts.findForUpdate(sourceId)
            .orElseThrow(() -> new AccountNotFoundException(sourceId));
        Account target = accounts.findForUpdate(targetId)
            .orElseThrow(() -> new AccountNotFoundException(targetId));

        source.debit(amount);
        target.credit(amount);
        transfers.save(Transfer.create(sourceId, targetId, amount));
    }
}
```

Ví dụ minh họa transaction boundary quanh một thao tác nghiệp vụ. Repository cần thực sự dùng cùng transaction manager/transactional resource; `findForUpdate` chỉ là tên minh họa, không phải API chuẩn của mọi repository. Logic domain vẫn phải kiểm tra amount, tiền tệ, quyền và bất biến.

### 6.1. RuntimeException và checked exception

Theo mặc định phổ biến của Spring declarative transaction, `RuntimeException` và `Error` làm transaction rollback; checked exception không tự động rollback trừ khi cấu hình rollback rule tương ứng. Có thể khai báo:

```java
@Transactional(rollbackFor = IOException.class)
public void importData(InputStream input) throws IOException {
    // đọc và ghi dữ liệu
}
```

Quy tắc rollback phụ thuộc framework và cấu hình. Hãy xác minh đúng phiên bản Spring đang dùng. Nếu bắt exception rồi không ném lại, interceptor có thể không biết thao tác cần rollback; khi đó cần quyết định rõ có tiếp tục, đánh dấu rollback-only hay chuyển lỗi thành kết quả nghiệp vụ.

### 6.2. Bắt exception không có nghĩa transaction đã rollback

```java
@Transactional
public void process() {
    try {
        repository.write();
        remoteCall();
    } catch (RemoteException ex) {
        log.warn("Remote step failed", ex);
        // Nếu không ném lại hoặc đánh dấu rollback-only,
        // transaction có thể tiếp tục commit.
    }
}
```

Đoạn code trên có thể commit phần ghi database dù remote call thất bại. Đó có thể là chủ ý nếu remote step là best-effort; nếu hợp đồng yêu cầu tất cả cùng thành công, cách xử lý này sai.

Hãy định nghĩa rõ lỗi nào làm rollback, lỗi nào được retry, lỗi nào được ghi trạng thái chờ xử lý và lỗi nào có thể bỏ qua.

### 6.3. Self-invocation và đường gọi qua proxy

Trong proxy-based Spring AOP, lời gọi một method `@Transactional` từ method khác trong cùng object thường không đi qua proxy. Vì vậy, annotation trên method được gọi nội bộ có thể không tạo transaction mới hoặc không áp dụng propagation như dự kiến.

Đặt transaction boundary ở public service method được gọi qua bean proxy hoặc tách thao tác thành bean riêng giúp ranh giới rõ hơn. AspectJ weaving và các cơ chế khác có semantics riêng.

## 7. Propagation: tham gia hay mở transaction mới?

Trong Spring, propagation mô tả cách một phương thức giao dịch tương tác với transaction hiện có. Các chế độ thường gặp:

| Propagation | Hành vi khái quát | Trường hợp cần cân nhắc |
|---|---|---|
| `REQUIRED` | Tham gia transaction hiện có; nếu chưa có thì tạo mới | Mặc định phổ biến cho một đơn vị nghiệp vụ |
| `REQUIRES_NEW` | Tạm dừng transaction hiện có và mở transaction độc lập | Ghi audit hoặc trạng thái cần commit riêng, nhưng phải hiểu hệ quả khi transaction ngoài rollback |
| `SUPPORTS` | Tham gia nếu có; nếu không thì chạy không transaction | Thao tác đọc có thể hoạt động ở cả hai ngữ cảnh |
| `MANDATORY` | Yêu cầu caller đã có transaction | Bảo vệ API nội bộ chỉ hợp lệ trong transaction |
| `NOT_SUPPORTED` | Tạm dừng transaction hiện có và chạy không transaction | Tác vụ không nên giữ transaction ngoài |
| `NEVER` | Từ chối nếu đang có transaction | Bảo đảm thao tác không chạy trong transaction |
| `NESTED` | Dùng nested transaction/savepoint nếu transaction manager hỗ trợ | Một phần công việc có thể rollback về savepoint |

Propagation không phải một cách tự động biến nhiều dịch vụ thành distributed transaction. `REQUIRES_NEW` thường vẫn dùng cùng transaction manager và tài nguyên cục bộ; nó chỉ tách phạm vi commit/rollback theo semantics của manager.

### 7.1. REQUIRES_NEW có thể giữ dữ liệu dù transaction ngoài rollback

Giả sử transaction ngoài tạo đơn hàng, sau đó gọi method ghi audit với `REQUIRES_NEW`. Audit commit độc lập. Nếu transaction ngoài sau đó rollback, audit vẫn tồn tại.

Điều này hữu ích nếu audit phải ghi nhận cả lần thử thất bại, nhưng có thể tạo bản ghi nói về một đơn hàng chưa từng được commit. Hợp đồng audit cần diễn đạt rằng bản ghi ghi nhận *attempt* hoặc *request*, không khẳng định đơn hàng đã tồn tại.

### 7.2. NESTED không giống REQUIRES_NEW

Nested transaction thường dùng savepoint trong transaction vật lý hiện tại nếu manager hỗ trợ. Rollback nested scope có thể quay về savepoint; commit nested scope không nhất thiết commit transaction ngoài. Nếu transaction ngoài rollback, các thay đổi nested đã được “commit” logic vẫn bị rollback cùng transaction vật lý.

## 8. Tác dụng phụ ngoài transaction database

Các hành động sau thường không tự động được rollback khi transaction database rollback:

- Gửi email hoặc SMS.
- Gọi API thanh toán.
- Publish message tới broker không tham gia transaction.
- Ghi file vào filesystem hoặc object storage.
- Gửi webhook.
- Cấp phát tài nguyên từ cloud API.
- Gọi một dịch vụ khác để thay đổi trạng thái.

Ví dụ nguy hiểm:

```java
@Transactional
public void placeOrder(CreateOrderCommand command) {
    Order order = orders.save(Order.create(command));
    paymentGateway.charge(order.total());
    inventory.reserve(order.lines());
}
```

Nếu thanh toán thành công nhưng reserve inventory thất bại, database transaction có thể rollback đơn hàng nhưng khoản tiền đã bị charge. Người dùng bị trừ tiền mà không có đơn hàng được lưu.

Đưa HTTP call vào giữa transaction còn kéo dài thời gian giữ connection và lock. Dù transaction manager có thể rollback database, nó không thể tự hủy yêu cầu đã được dịch vụ thanh toán chấp nhận.

## 9. Chọn cách xử lý side effect

Không có một chiến lược duy nhất phù hợp cho mọi tác động phụ. Hãy phân loại theo yêu cầu nghiệp vụ:

| Loại tác động | Chiến lược thường dùng | Giới hạn |
|---|---|---|
| Có thể trì hoãn đến sau commit | After-commit callback hoặc outbox | Callback trong bộ nhớ có thể mất nếu tiến trình chết |
| Cần phát sự kiện bền vững cùng dữ liệu | Transactional outbox | Publisher/consumer vẫn cần retry và deduplication |
| Có thể hoàn tác bằng hành động nghiệp vụ ngược | Saga compensation | Compensation không phải rollback nguyên tử và có thể thất bại |
| Có thể gửi lại an toàn | Retry với idempotency key | Phải bảo vệ duplicate ở cả producer/consumer hoặc dịch vụ đích |
| Không thể hoàn tác, chỉ có thể thông báo | Ghi trạng thái lỗi và quy trình hỗ trợ/đối soát | Cần thiết kế rõ trạng thái một phần |

Trước khi gọi một dịch vụ ngoài, hãy hỏi: nếu bước tiếp theo thất bại, có cách nào đảo ngược tác động này không? Nếu không, có thể trì hoãn nó đến sau commit hoặc ghi nhận một công việc bền vững để xử lý sau.

## 10. After-commit callback và giới hạn của nó

Một cách đơn giản là chỉ gọi side effect sau khi transaction commit thành công. Trong Spring có thể dùng transaction synchronization hoặc event listener với phase `AFTER_COMMIT`.

```java
@Component
public class OrderListener {
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderCreated(OrderCreated event) {
        notificationService.notifyCustomer(event.orderId());
    }
}
```

Listener chỉ được xử lý sau khi transaction đã commit theo cấu hình mặc định phù hợp. Nếu transaction rollback, event không được xử lý ở phase `AFTER_COMMIT`.

Event cần được publish trong một transaction đang hoạt động. Theo mặc định, nếu không có transaction thì listener transactional không được gọi; thuộc tính `fallbackExecution` có thể thay đổi hành vi này, nhưng chỉ nên bật khi việc xử lý ngoài transaction thật sự phù hợp với hợp đồng. Nếu listener cần ghi thêm dữ liệu sau commit, hãy mở transaction mới một cách tường minh khi cần; không giả định transaction vừa commit vẫn có thể nhận thêm thay đổi được commit.

Tuy nhiên, callback này không tự bảo đảm delivery bền vững. Nếu tiến trình chết sau commit nhưng trước khi callback chạy, hoặc callback lỗi mà không có cơ chế lưu retry, thông báo có thể bị mất. Với sự kiện quan trọng cần bảo đảm không mất sau commit, transactional outbox thường phù hợp hơn.

## 11. Transactional outbox: gắn sự kiện với commit

Outbox lưu sự kiện cần phát vào cùng database và cùng transaction với dữ liệu nghiệp vụ.

```sql
BEGIN;

INSERT INTO orders(order_id, customer_id, status)
VALUES (:order_id, :customer_id, 'CREATED');

INSERT INTO outbox(event_id, aggregate_id, event_type, payload, created_at)
VALUES (:event_id, :order_id, 'OrderCreated', :payload, CURRENT_TIMESTAMP);

COMMIT;
```

Nếu transaction rollback, cả order và outbox event đều không tồn tại. Nếu commit thành công, event đã được lưu bền cùng dữ liệu nghiệp vụ. Một publisher nền đọc outbox và gửi message tới broker.

```mermaid
flowchart TD
    A[Request tạo đơn hàng] --> B[Database transaction]
    B --> C[Insert order]
    C --> D[Insert outbox event]
    D --> E{Commit?}
    E -->|Rollback| F[Không có order và event]
    E -->|Commit| G[Order và event đã lưu]
    G --> H[Outbox publisher]
    H --> I[Message broker]
    I --> J[Consumer idempotent]
```

### 11.1. Publisher có thể gửi trùng

Publisher có thể gửi message thành công rồi chết trước khi đánh dấu outbox row đã gửi. Khi khởi động lại, nó gửi lại cùng event. Đây là hành vi thường gặp trong mô hình *at-least-once delivery*.

Consumer cần lưu `event_id` đã xử lý hoặc dùng một khóa nghiệp vụ duy nhất để phát hiện duplicate. Việc đánh dấu event đã xử lý và cập nhật dữ liệu consumer nên nằm trong cùng transaction của consumer.

### 11.2. Outbox không tạo exactly-once end-to-end

Outbox gắn việc tạo event với commit database, nhưng việc truyền qua broker và xử lý ở consumer vẫn có thể lặp. Hệ thống thường đạt semantics ít nhất một lần cộng với xử lý idempotent, thay vì giả định message chỉ xuất hiện đúng một lần.

## 12. Saga và compensation

Khi một nghiệp vụ đi qua nhiều dịch vụ không chia sẻ transaction, có thể mô hình hóa thành saga: một chuỗi local transaction, mỗi bước có thể có hành động bù (*compensating action*) nếu bước sau thất bại.

Ví dụ đặt chuyến đi:

1. Giữ vé máy bay.
2. Đặt phòng khách sạn.
3. Thu tiền.
4. Xác nhận chuyến đi.

Nếu đặt phòng thất bại sau khi đã giữ vé, hệ thống có thể gọi hành động bù để hủy giữ vé. Nếu thu tiền thất bại sau khi đã giữ vé và phòng, hệ thống có thể hủy cả hai hoặc chuyển sang trạng thái cần xử lý thủ công.

```mermaid
flowchart TD
    A[Giữ vé] --> B[Đặt phòng]
    B --> C[Thu tiền]
    C --> D[Xác nhận]
    B -->|Thất bại| E[Hủy giữ vé]
    C -->|Thất bại| F[Hủy phòng]
    F --> G[Hủy giữ vé]
    E --> H[Hoàn tất compensation]
    G --> H
```

Sơ đồ chỉ minh họa luồng đơn giản. Saga thực tế cần lưu trạng thái từng bước, retry, timeout, xử lý message trùng và các nhánh compensation thất bại.

### 12.1. Compensation không phải rollback

Rollback transaction database khôi phục trạng thái chưa commit trong một phạm vi nguyên tử. Compensation là một thao tác nghiệp vụ mới nhằm giảm hoặc đảo ngược tác động của bước trước.

Ví dụ hoàn tiền không xóa lịch sử charge; nó tạo một giao dịch refund mới. Hủy vé có thể phát sinh phí; xóa email đã gửi là không thể. Vì vậy, compensation không bảo đảm hệ thống trở lại chính xác trạng thái ban đầu.

### 12.2. Compensation cũng có thể thất bại

API hủy vé có thể timeout hoặc dịch vụ đối tác không khả dụng. Saga cần lưu trạng thái `COMPENSATION_PENDING`, retry có giới hạn, cảnh báo và quy trình can thiệp khi vượt ngưỡng. Không nên đánh dấu saga hoàn tất chỉ vì đã gửi yêu cầu bù.

## 13. Retry, idempotency và lỗi không rõ kết quả

Một request timeout không cho biết chắc thao tác bên ngoài đã thất bại. Server có thể đã xử lý và commit, nhưng response bị mất trên đường về. Nếu caller gửi lại một lệnh tạo thanh toán, hệ thống có thể tạo hai charge.

Một chiến lược thường dùng là idempotency key:

```text
POST /payments
Idempotency-Key: 7c6d...

{
  "orderId": "ORD-1042",
  "amount": 250000
}
```

Dịch vụ nhận key, gắn nó với request đã chuẩn hóa và lưu kết quả. Nếu nhận lại cùng key và cùng nội dung, dịch vụ trả lại kết quả đã ghi nhận thay vì thực hiện side effect lần nữa. Nếu key giống nhưng payload khác, dịch vụ từ chối xung đột.

### 13.1. Retry chỉ an toàn khi có điều kiện

Trước khi retry, xác định:

- Lỗi là tạm thời hay vĩnh viễn?
- Có biết chắc thao tác trước chưa được áp dụng không?
- API đích có hỗ trợ idempotency không?
- Retry có thể làm lặp side effect không?
- Có backoff và jitter để tránh tạo tải đồng loạt không?
- Có giới hạn số lần thử và dead-letter/escalation không?

Không retry mọi exception. Lỗi validation, quyền hoặc trạng thái nghiệp vụ thường không thể giải quyết bằng retry ngay lập tức. Retry transaction database sau serialization failure cũng phải chạy lại toàn bộ đơn vị logic dựa trên dữ liệu mới, không chỉ lặp câu lệnh cuối.

### 13.2. Idempotency ở consumer

Consumer có thể lưu bảng inbox/deduplication với khóa duy nhất `event_id`. Trong cùng transaction, consumer kiểm tra event đã xử lý chưa, áp dụng thay đổi và ghi nhận event. Nếu message được giao lại, unique constraint giúp tránh áp dụng cùng một event hai lần.

## 14. Transaction phân tán và hai pha commit

Một số hệ thống hỗ trợ distributed transaction thông qua coordinator và giao thức two-phase commit (2PC). Mô hình khái quát:

1. **Prepare:** coordinator yêu cầu các participant chuẩn bị commit và giữ trạng thái cần thiết.
2. **Commit/Abort:** khi tất cả participant báo sẵn sàng, coordinator yêu cầu commit; nếu có participant từ chối, coordinator yêu cầu abort.

2PC có thể cung cấp atomic commit cho các resource manager tham gia giao thức, nhưng tăng độ phức tạp, thời gian giữ tài nguyên và phụ thuộc vào coordinator/recovery log. Trong một số sự cố, participant có thể phải chờ quyết định cuối cùng.

Nếu coordinator gặp sự cố sau khi participant đã prepare nhưng trước khi nhận quyết định cuối, một số participant có thể giữ khóa và chờ recovery/decision log. Đây là một lý do 2PC có thể ảnh hưởng availability khi có lỗi coordinator hoặc mạng.

Không phải HTTP API, email provider hoặc mọi message broker đều tham gia XA/2PC. Đừng giả định một `@Transactional` bao trùm nhiều dịch vụ chỉ vì các lời gọi nằm trong cùng method.

Với kiến trúc microservices, saga và outbox thường được chọn vì các dịch vụ giữ transaction cục bộ và phối hợp bằng message. Lựa chọn phụ thuộc yêu cầu nhất quán, độ trễ, khả năng bù trừ và mức phức tạp vận hành chấp nhận được.

## 15. Isolation, lock và ranh giới nghiệp vụ

Transaction boundary xác định nhóm thay đổi; isolation và locking xác định cách các transaction cạnh tranh tương tác. Hai khía cạnh này cần được thiết kế cùng nhau.

Ví dụ hai request cùng giữ ghế:

```sql
UPDATE seat
SET status = 'HELD', held_by = :customer_id
WHERE seat_id = :seat_id
  AND status = 'AVAILABLE';
```

Nếu chỉ một hàng được cập nhật, request đã giữ được ghế. Nếu số hàng cập nhật bằng 0, ghế không còn khả dụng hoặc không tồn tại. Câu lệnh có điều kiện và constraint phù hợp giúp quyết định tại thời điểm ghi thay vì chỉ dựa vào một lần đọc trước đó.

Với thao tác phức tạp hơn, có thể cần `SELECT ... FOR UPDATE`, optimistic version hoặc serializable transaction. Cần hiểu deadlock, lock timeout và retry policy. Không nên giữ transaction mở trong lúc chờ người dùng xác nhận hoặc chờ dịch vụ ngoài.

## 16. Trạng thái nghiệp vụ khi không thể hoàn tác

Một quy trình nhiều dịch vụ không phải lúc nào cũng có kết quả chỉ gồm `SUCCESS` hoặc `FAILED`. Có thể cần các trạng thái trung gian:

| Trạng thái | Ý nghĩa |
|---|---|
| `PENDING` | Đã nhận yêu cầu, chưa hoàn tất bước chính |
| `PROCESSING` | Một hoặc nhiều bước đang chạy |
| `SUCCEEDED` | Các bước bắt buộc đã hoàn tất |
| `FAILED` | Thất bại và không còn tự động retry |
| `COMPENSATING` | Đang chạy các hành động bù |
| `COMPENSATION_PENDING` | Cần retry hoặc can thiệp cho hành động bù |
| `PARTIALLY_COMPLETED` | Một số tác động đã xảy ra và không thể tự động đảo ngược hoàn toàn |
| `REQUIRES_RECONCILIATION` | Cần đối soát với hệ thống ngoài để xác định kết quả cuối |

Trạng thái cần được lưu bền vững nếu quy trình phải tiếp tục sau khi process restart. Một state machine rõ ràng ngăn hệ thống báo `FAILED` trong khi khoản tiền đã bị charge, hoặc báo `SUCCEEDED` khi message chưa được consumer xác nhận.

## 17. Quan sát và đối soát giao dịch

Với transaction cục bộ, log cần giúp biết transaction bắt đầu, commit, rollback hoặc thất bại vì constraint/timeout. Với saga/outbox, cần theo dõi từng bước và quan hệ giữa chúng.

Thông tin quan sát hữu ích:

- Correlation ID hoặc business operation ID.
- Transaction/saga ID và idempotency key (được che hoặc băm theo chính sách).
- Bước hiện tại và trạng thái trước/sau.
- Số lần retry, thời điểm retry tiếp theo và nguyên nhân.
- Outbox event ID, publish status và consumer acknowledgement.
- Compensation nào đã chạy, thành công hay còn pending.
- Thời gian chờ lock, deadlock, timeout và serialization retry.

Không log số thẻ, secret, token hoặc payload nhạy cảm. Metric nên phân biệt lỗi đầu vào, lỗi tạm thời, conflict, rollback, compensation pending và đối soát thất bại.

### 17.1. Reconciliation

Khi kết quả của dịch vụ ngoài không rõ, cần một quy trình đối soát bằng operation ID, idempotency key hoặc transaction reference. Ví dụ, sau timeout ở cổng thanh toán, truy vấn trạng thái charge bằng idempotency key trước khi gửi lệnh charge mới.

Đối soát không nên suy luận thành công/thất bại chỉ từ timeout. Nó phải truy vấn nguồn có thẩm quyền hoặc áp dụng quy tắc nghiệp vụ rõ ràng khi trạng thái vẫn không xác định.

## 18. Kiểm thử ranh giới và kết quả khi thất bại

Một test chỉ kiểm tra đường thành công không đủ cho quy trình nhiều bước. Cần mô phỏng lỗi ở từng điểm và xác minh trạng thái quan sát được.

| Kịch bản | Điều cần xác minh |
|---|---|
| Bước đầu tiên thất bại | Không có dữ liệu một phần ngoài hợp đồng |
| Bước thứ hai thất bại trước commit | Database rollback các thay đổi trong transaction |
| Constraint vi phạm | Không commit dữ liệu sai; lỗi được ánh xạ phù hợp |
| Commit thành công nhưng response mất | Retry không tạo giao dịch trùng |
| Publisher chết sau khi broker nhận message | Event có thể được gửi lại nhưng consumer không áp dụng trùng |
| Consumer chết trước commit | Message được retry và xử lý đúng |
| Consumer commit rồi chết trước ack | Message gửi lại không tạo side effect lặp |
| Compensation thất bại | Saga lưu trạng thái pending và có retry/escalation |
| Serialization failure | Toàn bộ transaction được retry theo chính sách |
| Hai request cạnh tranh | Bất biến vẫn đúng sau khi cả hai hoàn tất |

### 18.1. Fault injection

Có thể chủ động làm giả lập timeout, exception, mất kết nối, broker unavailable hoặc process restart tại các điểm cụ thể. Fault injection giúp kiểm tra các trạng thái ít xảy ra nhưng có hậu quả lớn.

Test nên dùng database/broker thật hoặc container tương thích cho các semantics quan trọng. Mock có ích cho logic điều phối, nhưng không chứng minh transaction, lock, isolation hoặc constraint của DBMS hoạt động như mong đợi.

### 18.2. Kiểm tra tính idempotent

Gửi cùng một command hoặc event nhiều lần và xác minh:

- Chỉ một kết quả nghiệp vụ được tạo.
- Kết quả trả về nhất quán giữa các lần thử.
- Không có side effect trùng.
- Payload khác nhưng dùng lại key bị từ chối.
- Retry sau restart vẫn nhận ra operation đã xử lý.

## 19. Checklist thiết kế transaction boundary và failure semantics

1. Đơn vị nghiệp vụ nào phải commit hoặc rollback cùng nhau?
2. Transaction bắt đầu và kết thúc ở method/service/repository nào?
3. Mọi thao tác database cần nguyên tử có dùng cùng transaction manager và resource không?
4. Mỗi bước có thể thất bại theo cách nào: validation, constraint, timeout, deadlock, mất kết nối hay lỗi dịch vụ ngoài?
5. Với từng điểm lỗi, trạng thái database và trạng thái bên ngoài là gì?
6. Exception nào làm rollback; exception nào được xử lý như kết quả nghiệp vụ?
7. Có checked exception hoặc exception bị bắt khiến transaction vẫn commit ngoài ý muốn không?
8. Propagation `REQUIRED`, `REQUIRES_NEW` hoặc `NESTED` có đúng với hợp đồng không?
9. Có side effect ngoài transaction; có thể trì hoãn sau commit hoặc ghi outbox không?
10. Nếu gọi ngoài thất bại sau khi database commit, quy trình retry/compensation là gì?
11. Có idempotency key cho command, publisher và consumer không?
12. Compensation có thể thất bại hoặc chỉ đảo ngược một phần không?
13. Có cần trạng thái trung gian và reconciliation bền vững không?
14. Isolation, lock và transaction duration có phù hợp với concurrency không?
15. Đã fault-inject lỗi ở từng bước và kiểm tra trạng thái sau restart chưa?

Ranh giới transaction xác định phần thay đổi nào được bảo vệ như một đơn vị; failure semantics xác định trạng thái nào được giữ, rollback hoặc bù khi một bước lỗi. Với các cập nhật trong cùng database, transaction và constraint bảo vệ tính nguyên tử cùng bất biến. Với side effect bên ngoài, cần outbox, idempotency, saga hoặc đối soát tùy khả năng hoàn tác. Khi các trạng thái thành công, thất bại và một phần được mô tả rõ, hệ thống có thể phục hồi có kiểm soát thay vì để lại kết quả mơ hồ sau lỗi.
