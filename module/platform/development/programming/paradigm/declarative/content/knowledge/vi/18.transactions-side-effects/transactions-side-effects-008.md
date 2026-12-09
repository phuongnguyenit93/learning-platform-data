# Thực thi nguyên tử, thành công một phần và hành động bù

Trong **Declarative Programming (lập trình khai báo)**, ta mô tả trạng thái mong muốn và các điều kiện phải được giữ, còn transaction manager, database hoặc workflow engine tổ chức việc thực thi. Khi một thao tác chỉ cập nhật một database, transaction có thể cung cấp tính nguyên tử: hoặc toàn bộ thay đổi được commit, hoặc toàn bộ thay đổi trong transaction bị rollback. Nhưng một nghiệp vụ thực tế thường đi qua nhiều hệ thống và tạo ra tác dụng phụ như gọi cổng thanh toán, gửi email, đặt vận chuyển hoặc phát sự kiện. Những tác dụng phụ đó thường không nằm trong cùng transaction của database.

Vì vậy cần phân biệt ba khái niệm:

- **Atomicity (tính nguyên tử):** các thay đổi thuộc một transaction được commit cùng nhau hoặc rollback cùng nhau.
- **Partial success (thành công một phần):** một số bước hoặc một số mục đã hoàn tất, trong khi phần còn lại thất bại hoặc đang chờ xử lý.
- **Compensating action (hành động bù):** một hành động nghiệp vụ mới nhằm giảm hoặc khắc phục tác động của bước đã hoàn tất, ví dụ hoàn tiền sau khi đã thu tiền.

Hành động bù không làm thời gian quay ngược và không phải rollback kỹ thuật của transaction trước. Nó tạo một chuyển đổi trạng thái mới để đưa toàn bộ quy trình về một trạng thái nghiệp vụ chấp nhận được.

## 1. Transaction bảo đảm điều gì?

Transaction là một đơn vị công việc mà hệ thống quản lý như một khối nhất quán. Với database quan hệ, transaction thường được mô tả qua bốn thuộc tính ACID:

| Thuộc tính | Ý nghĩa |
|---|---|
| Atomicity | Các thay đổi trong transaction cùng commit hoặc cùng rollback |
| Consistency | Transaction đưa dữ liệu từ một trạng thái hợp lệ sang trạng thái hợp lệ theo các invariant được bảo vệ |
| Isolation | Các transaction đồng thời được cô lập theo mức isolation đã chọn |
| Durability | Khi commit thành công, dữ liệu được lưu bền vững theo bảo đảm của database |

ACID không có nghĩa mọi thao tác của toàn bộ ứng dụng tự động trở thành một transaction. Phạm vi bảo đảm phụ thuộc tài nguyên được transaction manager quản lý và tham gia transaction đó.

Ví dụ, một giao dịch chuyển tiền giữa hai tài khoản trong cùng database cần trừ tiền tài khoản nguồn và cộng tiền tài khoản đích. Nếu chỉ một cập nhật được lưu, số dư toàn hệ thống sai. Hai cập nhật phải nằm trong cùng transaction.

~~~sql
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE account_id = 101
  AND balance >= 100;

-- Ứng dụng kiểm tra số hàng được cập nhật là đúng một.
-- Nếu không, hủy transaction vì tài khoản không tồn tại hoặc không đủ tiền.

UPDATE account
SET balance = balance + 100
WHERE account_id = 202;

-- Ứng dụng cũng kiểm tra tài khoản đích được cập nhật đúng một hàng.

COMMIT;
~~~

Nếu một điều kiện không thỏa, ứng dụng phát sinh lỗi và transaction được rollback. Cả hai số dư giữ nguyên như trước transaction. Ví dụ đã lược bỏ phần kiểm tra row count và xử lý lỗi để tập trung vào ranh giới nguyên tử; trong code thật, không được commit nếu một trong hai UPDATE không tác động đúng bản ghi mong đợi.

### Atomicity không tự bảo đảm mọi invariant

Một transaction có thể nguyên tử nhưng vẫn ghi dữ liệu sai nếu logic nghiệp vụ sai. Ví dụ, transaction chuyển 100 đơn vị nhưng cộng nhầm 1.000 đơn vị vẫn có thể commit nguyên tử. Tính nguyên tử bảo vệ tính toàn vẹn của nhóm thay đổi, còn invariant như số dư không âm, mã đơn hàng duy nhất hoặc trạng thái hợp lệ cần được thể hiện bằng:

- Điều kiện trong câu lệnh cập nhật.
- Constraint như `NOT NULL`, `CHECK`, `UNIQUE` và foreign key.
- Khóa hoặc cơ chế kiểm soát đồng thời khi cần.
- Validation nghiệp vụ trong application/domain layer.

Không nên chỉ đọc số dư, kiểm tra trong Java rồi cập nhật bằng một câu lệnh riêng nếu các request có thể chạy đồng thời. Điều kiện `balance >= 100` trong câu UPDATE hoặc một cơ chế khóa phù hợp giúp database kiểm tra tại thời điểm thay đổi.

## 2. Ranh giới transaction và tác dụng phụ bên ngoài

Một transaction database có thể bao gồm nhiều câu SQL, nhưng thường không bao gồm một request HTTP đến dịch vụ thanh toán, thao tác gửi email hay lời gọi đến message broker bên ngoài.

Xem quy trình đặt hàng:

1. Tạo đơn hàng trong database.
2. Giữ hàng trong hệ thống kho.
3. Yêu cầu cổng thanh toán xác thực hoặc thu tiền.
4. Tạo yêu cầu vận chuyển.
5. Gửi email xác nhận.

Nếu bước 4 thất bại, database của dịch vụ đơn hàng có thể rollback transaction cục bộ của nó. Nhưng việc giữ hàng ở dịch vụ kho hoặc việc cổng thanh toán đã thu tiền không tự động bị đảo ngược.

~~~mermaid
flowchart TD
    A[Đặt hàng] --> B[Transaction đơn hàng]
    B --> C[Commit đơn hàng]
    C --> D[Giữ hàng ở kho]
    D --> E[Thanh toán]
    E --> F[Vận chuyển]
    F --> G[Gửi xác nhận]
    F -->|Lỗi| H[Quy trình bù]
    H --> I[Hủy giữ hàng hoặc hoàn tiền]
~~~

### Vì sao không nên giữ transaction database trong lúc gọi mạng?

Một thiết kế có vẻ đơn giản là mở transaction, gọi dịch vụ thanh toán, gọi kho, gửi email rồi mới commit. Cách làm này có nhiều vấn đề:

- Kết nối và khóa database bị giữ trong suốt thời gian chờ mạng.
- Một dịch vụ chậm làm tăng thời gian transaction và giảm khả năng xử lý đồng thời.
- Timeout không cho biết chắc hệ thống bên kia đã thực hiện hành động hay chưa.
- Database rollback không thể xóa email đã gửi hoặc tự hoàn tiền ở cổng thanh toán.
- Một dịch vụ bên ngoài có thể thành công trong khi client nhận timeout.

Nên giữ transaction cục bộ ngắn, commit trạng thái cần thiết, rồi phối hợp tác dụng phụ bằng một workflow có thể phục hồi.

### Transaction phân tán có phải lời giải?

Một số hệ thống hỗ trợ distributed transaction, chẳng hạn XA/two-phase commit, trong đó nhiều resource manager cùng tham gia một giao dịch do coordinator điều phối. Cơ chế này có thể cung cấp atomic commit giữa các tài nguyên tương thích, nhưng đòi hỏi hỗ trợ từ các hệ thống, cấu hình phức tạp, coordinator và xử lý trạng thái in-doubt. HTTP API, email và nhiều dịch vụ SaaS không tham gia XA theo cách đó.

Với workflow dài qua nhiều dịch vụ độc lập, hệ thống thường dùng Saga, outbox và hành động bù để quản lý partial success. Các kỹ thuật này cung cấp tính nhất quán cuối cùng theo quy trình nghiệp vụ, không biến toàn bộ dịch vụ thành một transaction ACID duy nhất.

## 3. Khai báo transaction trong Spring

Spring cho phép mô tả ranh giới transaction bằng annotation `@Transactional`. Ứng dụng khai báo method nào cần chạy trong transaction; transaction manager thực hiện begin, commit hoặc rollback xung quanh lời gọi method.

~~~java
@Service
public class TransferService {

    private final AccountRepository accounts;

    public TransferService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        int debited = accounts.debitIfSufficient(fromId, amount);
        if (debited != 1) {
            throw new InsufficientFundsException();
        }

        int credited = accounts.credit(toId, amount);
        if (credited != 1) {
            throw new AccountNotFoundException(toId);
        }
    }
}
~~~

Đây là ví dụ minh họa. Hai repository method phải thực thi trong cùng transaction manager và cùng transaction context. Nếu cập nhật thứ hai thất bại và exception làm transaction rollback, thao tác trừ tiền đầu tiên cũng bị rollback.

### Spring thực thi @Transactional như thế nào?

Trong cấu hình proxy phổ biến:

1. Caller gọi method thông qua Spring proxy.
2. Transaction interceptor đọc metadata @Transactional.
3. Transaction manager bắt đầu hoặc tham gia transaction theo propagation.
4. Method nghiệp vụ được thực thi.
5. Nếu method kết thúc bình thường, transaction được commit.
6. Nếu exception thuộc chính sách rollback, transaction được rollback.

Annotation là cách khai báo chính sách. Nó không tự biến mọi lời gọi method thành transaction và không mở transaction cho các thao tác ngoài resource đã được enlist.

### Quy tắc rollback mặc định

Với cấu hình Spring transaction thông thường, RuntimeException và Error làm transaction rollback theo mặc định; checked exception không tự động rollback nếu không cấu hình thêm. Có thể chỉ định chính sách:

~~~java
@Transactional(rollbackFor = Exception.class)
public void processPayment(PaymentCommand command) throws Exception {
    // Các cập nhật database thuộc transaction này.
}
~~~

Có thể dùng noRollbackFor cho những exception được xác định là không yêu cầu rollback, nhưng cần cân nhắc cẩn thận vì database có thể commit dù caller nhận exception.

Nếu method bắt exception rồi nuốt lỗi và trả về bình thường, interceptor có thể commit transaction. Khi cần rollback, hãy để exception phù hợp đi ra ngoài, hoặc đánh dấu transaction rollback-only bằng API phù hợp. Đừng ghi log lỗi rồi tiếp tục như thể thao tác đã thành công.

### Proxy và self-invocation

Trong proxy mode, lời gọi từ bên ngoài đi qua proxy mới được interceptor áp dụng. Nếu một method trong cùng class gọi trực tiếp method khác bằng this.otherMethod(), lời gọi nội bộ thường bỏ qua proxy và annotation @Transactional trên method được gọi không được kích hoạt như mong đợi.

Ví dụ:

~~~java
@Service
public class ImportService {

    public void importAll() {
        importOne(); // Self-invocation: không đi qua proxy.
    }

    @Transactional
    public void importOne() {
        // Người đọc có thể tưởng method này luôn có transaction,
        // nhưng lời gọi nội bộ không kích hoạt proxy transaction.
    }
}
~~~

Có thể đặt transaction ở method ngoài được gọi qua proxy, tách thao tác có ranh giới riêng sang bean khác, hoặc chọn cơ chế weaving phù hợp. Thiết kế đơn giản thường là để application service public method đại diện cho use case và đặt @Transactional ở đó.

### Propagation thay đổi ranh giới công việc

Một số propagation mode thường gặp:

| Propagation | Hành vi khái quát | Hệ quả cần chú ý |
|---|---|---|
| REQUIRED | Tham gia transaction hiện có hoặc tạo transaction mới | Mặc định phổ biến; nhiều method chia sẻ một transaction |
| REQUIRES_NEW | Tạm treo transaction hiện tại và tạo transaction độc lập | Transaction bên trong có thể commit dù transaction ngoài rollback |
| NESTED | Dùng nested transaction/savepoint nếu transaction manager hỗ trợ | Rollback phần nested không nhất thiết rollback toàn bộ transaction ngoài |
| SUPPORTS | Tham gia transaction nếu có; nếu không thì chạy không transaction | Hành vi phụ thuộc caller |
| NOT_SUPPORTED | Tạm treo transaction hiện tại và chạy không transaction | Thao tác không nằm trong transaction ngoài |

REQUIRES_NEW thường hữu ích cho audit hoặc ghi nhận độc lập, nhưng có thể tạo partial success có chủ đích: bản ghi audit đã commit dù nghiệp vụ chính rollback. Cần hiểu rõ đó có phải yêu cầu hay không.

### Isolation và đồng thời

Isolation quyết định các transaction đồng thời có thể quan sát và ảnh hưởng lẫn nhau như thế nào. Các mức thường gặp gồm READ COMMITTED, REPEATABLE READ và SERIALIZABLE, nhưng hành vi cụ thể phụ thuộc database. Isolation cao hơn có thể giảm một số anomaly nhưng tăng lock, contention hoặc serialization failure.

Nếu invariant là “không được bán vượt quá tồn kho”, có thể dùng UPDATE có điều kiện, optimistic locking với version, pessimistic lock hoặc constraint phù hợp. Không nên giả định @Transactional tự ngăn mọi race condition.

readOnly = true là metadata/hint cho transaction manager hoặc provider; nó không phải bảo đảm phổ quát rằng database không thể bị ghi. Hãy dùng cho transaction đọc khi phù hợp và vẫn giữ quyền/constraint ở nơi cần thiết.

## 4. Thành công một phần xuất hiện ở đâu?

Một transaction cục bộ được thiết kế đúng không nên để một nửa câu lệnh đã commit và nửa còn lại rollback. Partial success thường xuất hiện khi nghiệp vụ được chia thành nhiều transaction hoặc nhiều tài nguyên độc lập.

Ví dụ một lô import 100 hồ sơ:

- Nếu cả lô nằm trong một transaction, lỗi ở hồ sơ thứ 100 có thể khiến cả lô rollback.
- Nếu mỗi hồ sơ là một transaction riêng, 73 hồ sơ có thể commit và 27 hồ sơ thất bại.
- Nếu một phần dữ liệu đã commit rồi hệ thống chết trước khi trả response, client có thể không biết kết quả thực tế.

Đây là lựa chọn về semantics nghiệp vụ, không chỉ là chi tiết kỹ thuật. Cần xác định đơn vị thành công: toàn bộ lô, từng mục hay từng nhóm mục.

### Hai kiểu hợp đồng cho batch

| Chính sách | Kết quả | Phù hợp khi |
|---|---|---|
| All-or-nothing | Tất cả mục commit hoặc toàn bộ lô rollback | Các mục phụ thuộc chặt chẽ và không thể chấp nhận trạng thái lẫn lộn |
| Per-item | Mỗi mục có kết quả độc lập | Có thể chấp nhận một số mục thành công, số khác thất bại |

Ví dụ kết quả per-item:

~~~json
{
  "batchId": "batch-2026-04",
  "status": "PARTIALLY_COMPLETED",
  "items": [
    {"id": "A-101", "status": "SUCCEEDED"},
    {"id": "A-102", "status": "FAILED", "code": "INVALID_EMAIL"},
    {"id": "A-103", "status": "SUCCEEDED"}
  ]
}
~~~

Hợp đồng response cần cho client biết mục nào đã thành công, mục nào thất bại, có thể retry những mục nào và kết quả có đang chờ xử lý hay không. Không trả một thông báo chung “thất bại” nếu một số thay đổi đã commit và không thể tự rollback.

### Timeout tạo ra kết quả không chắc chắn

Giả sử server commit đơn hàng thành công nhưng kết nối bị ngắt trước khi response tới client. Client thấy timeout và không biết đơn đã được tạo hay chưa. Nếu gửi lại request mà không có cơ chế nhận diện trùng, hệ thống có thể tạo hai đơn.

Timeout vì vậy không đồng nghĩa thao tác thất bại. Kết quả có thể là:

- Chưa bắt đầu.
- Đang xử lý.
- Đã commit nhưng response bị mất.
- Dịch vụ ngoài đã thực hiện nhưng phản hồi bị mất.

Thiết kế API cần xử lý trạng thái không chắc chắn bằng idempotency key, truy vấn trạng thái theo operation ID hoặc cơ chế retry có kiểm soát.

### Phân biệt lỗi nghiệp vụ và lỗi hạ tầng

- **Lỗi nghiệp vụ:** thiếu tồn kho, tài khoản bị khóa, dữ liệu không hợp lệ. Có thể không nên retry tự động nếu đầu vào hoặc trạng thái không đổi.
- **Lỗi tạm thời:** timeout, kết nối bị reset, dịch vụ quá tải. Có thể retry với backoff và giới hạn số lần.
- **Kết quả không xác định:** request timeout sau khi bên kia có thể đã xử lý. Cần truy vấn trạng thái hoặc gửi lại với cùng idempotency key.

Chính sách retry phải dựa trên loại lỗi và khả năng idempotent của thao tác.

## 5. Saga: phối hợp nhiều transaction cục bộ

**Saga** là một workflow gồm nhiều bước, mỗi bước thường thực hiện trong transaction cục bộ của một dịch vụ. Khi một bước về sau thất bại, workflow chạy các hành động bù tương ứng cho những bước đã hoàn tất trước đó.

Ví dụ đặt hàng:

| Bước tiến | Transaction cục bộ | Hành động bù |
|---|---|---|
| 1. Tạo đơn | Lưu đơn ở trạng thái PENDING | Hủy đơn hoặc đánh dấu CANCELLED |
| 2. Giữ hàng | Tạo reservation trong kho | Giải phóng reservation |
| 3. Xác thực thanh toán | Tạo payment authorization | Void authorization |
| 4. Tạo vận chuyển | Tạo shipment | Hủy shipment nếu nhà vận chuyển còn cho phép |
| 5. Hoàn tất | Đánh dấu đơn CONFIRMED | Nếu đã thu tiền, thực hiện refund theo chính sách |

Payment authorization và capture là hai thao tác có thể khác nhau: authorization giữ hạn mức hoặc xác nhận khả năng thanh toán; capture mới ghi nhận khoản thu theo cơ chế của provider. Nếu nghiệp vụ cho phép, có thể authorize trước khi tạo shipment và chỉ capture ở mốc đã chọn. Khi hủy trước capture, compensation thường là void authorization; sau capture, compensation thường là refund. Tên gọi và quy tắc cụ thể phụ thuộc nhà cung cấp thanh toán.

Mỗi bước commit độc lập. Saga không giữ một database transaction mở trong suốt toàn bộ quy trình. Trạng thái workflow được lưu để hệ thống biết bước nào đã thành công, bước nào đang chạy và cần bù những gì khi có lỗi.

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant I as Inventory
    participant P as Payment
    participant S as Shipping
    O->>O: Tạo đơn PENDING (local transaction)
    O->>I: Reserve stock
    I-->>O: Reserved
    O->>P: Authorize payment
    P-->>O: Authorized
    O->>S: Create shipment
    S-->>O: Failure
    O->>P: Void authorization
    P-->>O: Voided
    O->>I: Release reservation
    I-->>O: Released
    O->>O: Mark order CANCELLED
~~~

### Orchestration và choreography

Có hai cách tổ chức Saga thường gặp:

| Cách tổ chức | Cách hoạt động | Điểm cần cân nhắc |
|---|---|---|
| Orchestration | Một orchestrator lưu trạng thái và ra lệnh cho từng bước | Dễ quan sát thứ tự, timeout và bù; orchestrator cần được thiết kế bền vững |
| Choreography | Các dịch vụ phát và nhận sự kiện, mỗi dịch vụ phản ứng theo sự kiện | Giảm điều phối tập trung nhưng luồng phụ thuộc sự kiện có thể khó theo dõi khi nhiều bước |

Với orchestration, workflow engine hoặc application service điều phối có thể lưu `sagaId`, trạng thái hiện tại, số lần thử và kết quả mỗi bước. Với choreography, các event như `OrderCreated`, `StockReserved` và `PaymentAuthorized` kích hoạt bước tiếp theo.

Không có một kiểu luôn tốt hơn. Luồng ngắn, ít nhánh có thể dùng orchestration đơn giản. Quy trình sự kiện độc lập giữa nhiều bounded context có thể hợp với choreography. Khi số nhánh và điều kiện bù tăng, cần một mô hình trạng thái có thể quan sát và khôi phục.

### Mẫu orchestrator ở mức khái niệm

~~~java
public void placeOrder(OrderId orderId) {
    workflow.markStarted(orderId);

    try {
        inventory.reserve(orderId);
        workflow.markInventoryReserved(orderId);

        payment.authorize(orderId);
        workflow.markPaymentAuthorized(orderId);

        shipping.createShipment(orderId);
        workflow.markCompleted(orderId);
    } catch (RuntimeException failure) {
        compensation.start(orderId, failure);
        throw failure;
    }
}
~~~

Đoạn code chỉ minh họa trình tự. Một triển khai production không nên giữ transaction database xuyên suốt các lời gọi dịch vụ trong ví dụ này. Mỗi lệnh gọi cần timeout, retry có giới hạn, idempotency key và trạng thái bền vững. Khi tiến trình chết giữa hai dòng lệnh, workflow phải có thể tiếp tục từ trạng thái đã commit.

## 6. Hành động bù khác rollback như thế nào?

Rollback transaction cục bộ hủy các thay đổi chưa commit trong phạm vi transaction. Hành động bù là một thao tác mới, thường được ghi nhận trong lịch sử nghiệp vụ, để xử lý tác động đã commit hoặc đã xảy ra bên ngoài.

| Rollback | Compensation |
|---|---|
| Hủy thay đổi chưa commit trong transaction | Tạo hành động nghiệp vụ mới sau khi bước trước đã hoàn tất |
| Được transaction manager/database thực hiện | Do workflow hoặc ứng dụng điều phối |
| Thường có tính nguyên tử trong phạm vi resource | Có thể thất bại, timeout hoặc cần retry |
| Không để lại thay đổi nghiệp vụ đã commit | Thường để lại dấu vết như REFUND hoặc RELEASED |
| Có thể khôi phục trạng thái dữ liệu trước transaction | Không nhất thiết khôi phục chính xác trạng thái lịch sử ban đầu |

### Compensation không nhất thiết là phép nghịch đảo

Ví dụ:

- Nếu kho đã giữ 3 sản phẩm, hành động bù có thể giải phóng reservation.
- Nếu cổng thanh toán mới authorize, có thể void authorization.
- Nếu tiền đã capture, thường phải tạo refund; không thể giả vờ giao dịch capture chưa từng tồn tại.
- Nếu email xác nhận đã gửi, không thể thu hồi email khỏi hộp thư người nhận; hệ thống có thể gửi thông báo đính chính.
- Nếu hàng đã được bàn giao cho đơn vị vận chuyển, hủy shipment có thể không còn khả thi; cần quy trình trả hàng hoặc xử lý ngoại lệ khác.

Vì vậy, compensation là chính sách nghiệp vụ. Cần xác định rõ điều kiện thực hiện, thời hạn, phí phát sinh, trạng thái cuối và trường hợp không thể bù tự động.

### Thực hiện bù theo thứ tự ngược

Nếu các bước thành công theo thứ tự A, B, C và C thất bại, hệ thống thường bù B rồi A. Đây là thứ tự ngược của các bước đã hoàn tất để giảm phụ thuộc:

~~~text
Forward:       A -> B -> C -> D(fail)
Compensation:  C? -> B_compensate -> A_compensate
~~~

Chỉ bù những bước đã thành công hoặc có kết quả cần xác minh. Nếu bước C trả timeout, không thể giả định C thất bại; phải truy vấn trạng thái hoặc gửi lệnh có idempotency key trước khi quyết định bù.

### Compensation cũng có thể thất bại

Hành động bù không có bảo đảm thành công tức thì. Ví dụ, payment provider tạm thời không phản hồi khi hệ thống muốn void authorization. Khi đó:

1. Ghi trạng thái `COMPENSATION_PENDING`.
2. Lưu bước bù, nguyên nhân và số lần thử.
3. Retry với backoff theo chính sách.
4. Đưa trường hợp vượt ngưỡng sang hàng đợi xử lý hoặc vận hành thủ công.
5. Chỉ đánh dấu `COMPENSATED` sau khi nhận xác nhận có thẩm quyền.

Không được đánh dấu đơn `CANCELLED` như thể mọi tác động đã được đảo ngược nếu payment vẫn đang chờ hoàn tiền. Có thể cần các trạng thái trung gian như `CANCELLATION_REQUESTED`, `REFUND_PENDING` hoặc `MANUAL_REVIEW`.

## 7. Mô hình trạng thái cho workflow dài

Workflow nhiều bước cần trạng thái tường minh. Ví dụ:

~~~text
PENDING
  -> INVENTORY_RESERVED
  -> PAYMENT_AUTHORIZED
  -> SHIPMENT_CREATED
  -> COMPLETED

Từ một bước đang thực hiện:
  -> RETRY_PENDING
  -> COMPENSATION_PENDING
  -> COMPENSATING
  -> COMPENSATED
  -> MANUAL_REVIEW
~~~

Mỗi chuyển trạng thái cần có điều kiện hợp lệ. Ví dụ, chỉ được chuyển sang `PAYMENT_AUTHORIZED` sau khi payment provider xác nhận authorization. Không nên suy ra trạng thái từ việc một hàm đã được gọi hoặc một message đã được gửi.

Một bản ghi workflow có thể chứa:

| Trường | Mục đích |
|---|---|
| `saga_id` | Định danh duy nhất của workflow |
| `business_id` | Đơn hàng hoặc nghiệp vụ liên quan |
| `current_state` | Trạng thái hiện tại |
| `step_name` | Bước đang thực hiện hoặc vừa hoàn tất |
| `attempt_count` | Số lần thử |
| `last_error_code` | Mã lỗi có thể phân loại |
| `next_retry_at` | Thời điểm được phép retry |
| `updated_at` | Thời điểm cập nhật |

Không lưu token bí mật, dữ liệu thẻ thanh toán hoặc thông tin nhạy cảm vào log trạng thái workflow. Chỉ lưu tham chiếu và metadata đủ để tiếp tục xử lý.

### Trạng thái cuối cần phản ánh sự thật nghiệp vụ

Các trạng thái như `COMPLETED`, `FAILED`, `CANCELLED`, `COMPENSATED` và `MANUAL_REVIEW` cần có định nghĩa chính xác:

- `FAILED` có thể nghĩa là không thể tiếp tục bước tiến; tác động trước đó có thể vẫn còn.
- `COMPENSATED` nghĩa là các hành động bù bắt buộc đã được xác nhận hoàn tất.
- `CANCELLED` là kết quả nghiệp vụ của đơn; nếu refund còn pending, nên biểu diễn trạng thái thanh toán riêng.
- `MANUAL_REVIEW` nghĩa là workflow cần con người quyết định hoặc xử lý bước không tự động được.

Có thể tách trạng thái đơn hàng và trạng thái thanh toán thành hai state machine để không ép một trạng thái đơn lẻ đại diện cho mọi hệ thống con.

### Saga có vấn đề cô lập riêng

Vì các bước Saga commit riêng lẻ, một dịch vụ khác có thể nhìn thấy trạng thái trung gian. Ví dụ, đơn hàng đã tạo nhưng kho chưa giữ hàng. Đây là eventual consistency và cần được chấp nhận trong thiết kế.

Nếu nghiệp vụ không cho phép hai workflow cùng giữ số lượng tồn kho cuối cùng, kho phải bảo vệ reservation bằng transaction cục bộ, constraint, version hoặc khóa. Saga không tự tạo isolation toàn cục như một transaction ACID dài.

Các kỹ thuật hữu ích gồm:

- Reservation có thời hạn và cơ chế tự hết hạn.
- Semantic lock, ví dụ trạng thái `PENDING` ngăn một thao tác khác xử lý đơn chưa hoàn tất.
- Optimistic locking hoặc version để phát hiện cập nhật cạnh tranh.
- Unique constraint để tránh tạo reservation trùng.
- Reconciliation job để tìm workflow mắc kẹt hoặc trạng thái giữa các hệ thống không khớp.

## 8. Transactional Outbox: ghi dữ liệu và ý định phát sự kiện cùng nhau

Một lỗi thường gặp là cập nhật database rồi phát message:

1. Lưu đơn hàng thành công.
2. Gửi sự kiện `OrderCreated` lên broker.

Nếu tiến trình chết sau bước 1 nhưng trước bước 2, đơn đã tồn tại nhưng dịch vụ kho không nhận được sự kiện. Nếu đổi thứ tự, message có thể được phát nhưng transaction lưu đơn lại rollback. Hai thao tác này không nguyên tử nếu database và broker không cùng tham gia một distributed transaction.

**Transactional Outbox** giải quyết khoảng trống đó bằng cách lưu bản ghi nghiệp vụ và một bản ghi outbox trong cùng transaction database:

~~~java
@Transactional
public OrderId createOrder(CreateOrder command) {
    Order order = orderRepository.save(Order.pending(command));

    outboxRepository.save(OutboxEvent.of(
        "OrderCreated",
        order.getId().toString(),
        serialize(OrderCreated.from(order))
    ));

    return order.getId();
}
~~~

Nếu transaction commit, cả đơn hàng và outbox event đều được lưu. Nếu rollback, cả hai đều không xuất hiện. Một publisher riêng đọc các bản ghi outbox chưa phát, gửi lên broker rồi đánh dấu đã phát.

~~~mermaid
flowchart TD
    A[Application service] --> B[Local database transaction]
    B --> C[Save business row]
    B --> D[Save outbox row]
    C --> E[Commit]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Message broker]
    G --> H[Consumer]
~~~

### Publisher có thể gửi trùng

Giả sử publisher gửi event thành công, nhưng tiến trình chết trước khi đánh dấu outbox row là PUBLISHED. Khi khởi động lại, publisher thấy row chưa được đánh dấu và gửi lại. Vì vậy outbox thường cung cấp delivery ít nhất một lần (at-least-once), không tự bảo đảm đúng một lần (exactly-once) ở mọi hệ thống.

Publisher nên:

- Dùng event ID ổn định và không tạo ID mới mỗi lần retry.
- Chỉ đánh dấu PUBLISHED sau khi broker xác nhận theo cơ chế acknowledgement phù hợp.
- Có retry, backoff và giới hạn xử lý lỗi.
- Dùng batch/claim hoặc cơ chế lease để nhiều publisher không xử lý cùng một row không kiểm soát.
- Theo dõi row tồn đọng và tuổi của event chưa phát.

Nếu broker đã nhận message nhưng publisher không nhận được acknowledgement do mạng đứt, gửi lại có thể tạo duplicate. Consumer phải sẵn sàng xử lý trùng.

### Consumer idempotent với Inbox

Một consumer có thể lưu event ID đã xử lý trong bảng inbox cùng transaction với thay đổi nghiệp vụ:

~~~java
@Transactional
public void handle(OrderCreated event) {
    if (inboxRepository.existsByEventId(event.eventId())) {
        return;
    }

    inventoryRepository.reserve(event.orderId(), event.lines());
    inboxRepository.save(InboxMessage.processed(event.eventId()));
}
~~~

Để tránh race condition khi hai bản sao event tới cùng lúc, bảng inbox nên có unique constraint trên event ID. Việc ghi inbox và cập nhật nghiệp vụ phải cùng transaction; nếu xử lý nghiệp vụ rollback, bản ghi inbox cũng rollback để message có thể được retry.

Nếu message broker hỗ trợ acknowledgement thủ công, chỉ acknowledge sau khi transaction consumer commit thành công. Chi tiết này phụ thuộc framework và cấu hình listener.

### Transactional event listener không tương đương Outbox

Listener chạy sau commit như `@TransactionalEventListener(phase = AFTER_COMMIT)` hữu ích để kích hoạt công việc sau khi database commit. Nhưng nếu process chết sau commit và trước khi listener thực thi, sự kiện trong bộ nhớ có thể bị mất. Listener sau commit không tự cung cấp tính bền vững như outbox row.

Có thể dùng listener để đánh thức publisher outbox hoặc thực hiện công việc không quan trọng, nhưng với sự kiện phải được phát bền vững, cần lưu ý định danh event trong transaction.

## 9. Idempotency: retry mà không nhân đôi tác động

Một thao tác là **idempotent** nếu thực hiện lặp lại cùng một yêu cầu không tạo thêm tác động nghiệp vụ sau lần đầu. Ví dụ, đặt trạng thái đơn thành CANCELLED có thể idempotent nếu lệnh lặp không tạo thêm refund; tạo một refund mới mỗi lần nhận request thì không idempotent.

Idempotency quan trọng vì:

- Client retry khi không nhận được response.
- Message broker có thể giao lại event.
- Publisher có thể phát trùng sau khi restart.
- Worker có thể chết sau khi side effect thành công nhưng trước khi lưu checkpoint.
- Compensation có thể được thử lại nhiều lần.

### Idempotency key cho API

Client gửi một key ổn định cho cùng một thao tác logic, ví dụ header `Idempotency-Key`. Server lưu key, fingerprint của request, trạng thái xử lý và kết quả:

| Trường | Mục đích |
|---|---|
| `idempotency_key` | Định danh yêu cầu duy nhất trong phạm vi đã chọn |
| `request_hash` | Phát hiện key bị tái sử dụng cho payload khác |
| `status` | PROCESSING, SUCCEEDED hoặc FAILED theo hợp đồng |
| `response_ref` | Tham chiếu kết quả đã lưu |
| `created_at` | Hỗ trợ giới hạn thời gian lưu key |

Quy tắc xử lý:

1. Tìm key trong phạm vi người dùng/tenant và endpoint đã xác định.
2. Nếu key chưa tồn tại, tạo bản ghi với unique constraint và bắt đầu xử lý.
3. Nếu key đã tồn tại với cùng request hash và đã hoàn tất, trả lại kết quả đã lưu.
4. Nếu key đã tồn tại nhưng payload khác, từ chối vì client tái sử dụng key sai cách.
5. Nếu key đang PROCESSING, trả trạng thái đang xử lý hoặc cho client truy vấn lại theo contract.

Việc ghi idempotency record và thay đổi database nghiệp vụ nên nằm trong cùng transaction khi cả hai thuộc một database. Với tác dụng phụ ngoài, vẫn cần truyền key đến provider hoặc dùng workflow/outbox để xử lý kết quả không chắc chắn.

### Idempotency key không phải request ID thông thường

Request ID thường nhận diện một lần gửi HTTP để log và tracing. Idempotency key nhận diện cùng một ý định nghiệp vụ qua nhiều lần gửi lại. Khi retry, request ID có thể thay đổi nhưng idempotency key cần giữ nguyên.

### Bù cũng cần idempotent

Ví dụ một Saga gửi lệnh refund nhưng bị timeout. Orchestrator không biết provider đã hoàn tiền hay chưa. Nếu gửi một lệnh refund mới với key khác, khách hàng có thể được hoàn tiền hai lần. Hãy dùng một compensation operation ID ổn định hoặc provider idempotency key; nếu kết quả chưa rõ, truy vấn trạng thái refund trước khi tạo thao tác mới.

## 10. Retry, timeout và phục hồi

Retry giúp xử lý lỗi tạm thời, nhưng retry không giới hạn có thể làm hệ thống quá tải hoặc lặp side effect.

Một chính sách retry nên xác định:

- **Retryable errors:** lỗi nào có thể thử lại, chẳng hạn timeout hoặc lỗi dịch vụ tạm thời.
- **Non-retryable errors:** lỗi nghiệp vụ hoặc dữ liệu không hợp lệ cần người dùng sửa.
- **Attempt limit:** số lần thử tối đa.
- **Backoff:** khoảng chờ tăng dần giữa các lần thử.
- **Jitter:** thêm độ lệch ngẫu nhiên để nhiều worker không retry cùng lúc.
- **Deadline:** thời điểm workflow không còn được phép thử lại tự động.
- **Escalation:** khi hết retry thì chuyển sang hàng đợi lỗi hoặc manual review.

Ví dụ một lịch retry khái niệm:

~~~text
Attempt 1: ngay lập tức
Attempt 2: sau 2 giây
Attempt 3: sau 5 giây
Attempt 4: sau 12 giây
Sau đó: chuyển MANUAL_REVIEW hoặc dead-letter workflow
~~~

Các khoảng thời gian chỉ là ví dụ, cần điều chỉnh theo SLA và giới hạn của dịch vụ ngoài. Không retry một thao tác không idempotent nếu không có cách xác định kết quả lần trước.

### Timeout không có nghĩa provider đã hủy thao tác

Khi client timeout, server/provider có thể vẫn đang xử lý. Hủy request ở phía client không nhất thiết hủy công việc ở phía server. Trước khi bù hoặc retry:

1. Tra cứu operation ID hoặc idempotency key.
2. Nếu provider báo đã thành công, cập nhật workflow như bước đã hoàn tất.
3. Nếu provider báo chưa xử lý, có thể retry theo chính sách.
4. Nếu trạng thái vẫn không xác định, tiếp tục polling hoặc chuyển xử lý thủ công.

### Circuit breaker và giới hạn tải

Nếu một dịch vụ liên tục lỗi, retry mọi request sẽ làm tăng tải và có thể kéo sập cả hai phía. Circuit breaker tạm ngừng gọi dịch vụ sau ngưỡng lỗi, cho phép hệ thống phục hồi rồi thử lại có kiểm soát. Kết hợp timeout, concurrency limit và backpressure để giữ số lượng công việc đang chờ trong giới hạn.

Circuit breaker không thay thế idempotency hay compensation. Nó chỉ kiểm soát việc gọi dịch vụ đang gặp vấn đề.

## 11. Tác vụ bất đồng bộ và ranh giới transaction

Với transaction imperative dùng JDBC/JPA, transaction context của Spring thường gắn với thread thực thi và resource được transaction manager quản lý. Khi một method gọi sang thread khác bằng executor, `@Async`, scheduler hoặc message listener, transaction hiện tại không tự động đi theo thread mới. Reactive transaction dùng Reactor Context để mang transaction context theo reactive pipeline, không dựa vào ThreadLocal theo cách imperative.

Ví dụ:

~~~java
@Transactional
public void createOrder(CreateOrder command) {
    orderRepository.save(Order.pending(command));
    notificationService.sendAsync(command.customerEmail());
}
~~~

`sendAsync` có thể chạy sau khi method ngoài kết thúc hoặc đồng thời trên thread khác. Nó không nằm trong transaction database của `createOrder`; transaction rollback không thu hồi được email nếu email đã gửi.

Nếu công việc bất đồng bộ phải được thực hiện sau commit, có thể dùng `@TransactionalEventListener` để chỉ kích hoạt sau commit. Tuy nhiên, listener sau commit vẫn có cửa sổ mất việc nếu tiến trình chết trước khi listener chạy. Với công việc quan trọng, lưu outbox row trong transaction rồi để worker bền vững xử lý.

### Gọi method REQUIRES_NEW cũng có thể tạo partial success

Một method audit dùng `REQUIRES_NEW` có thể commit độc lập trong khi transaction nghiệp vụ bên ngoài rollback. Điều này hữu ích khi muốn giữ lại dấu vết thất bại, nhưng audit record phải thể hiện đúng rằng nghiệp vụ chính thất bại hoặc chưa hoàn tất. Không ghi “payment completed” trong transaction độc lập trước khi payment thực sự được xác nhận.

### Không dựa vào thứ tự callback trong bộ nhớ cho tính bền vững

Các callback, listener hoặc event nội bộ trong process có thể giúp kết nối các bước, nhưng chúng không tự tồn tại sau crash. Nếu việc thực hiện một bước là nghĩa vụ nghiệp vụ phải được tiếp tục sau restart, cần lưu ý định danh và trạng thái bước đó vào storage bền vững.

## 12. Kiểm thử atomicity, partial success và compensation

Kiểm thử transaction không chỉ xác nhận method trả về kết quả mong muốn. Cần kiểm tra trạng thái dữ liệu sau commit/rollback và hành vi khi một bước ở giữa workflow thất bại.

### Test transaction cục bộ

Với chuyển tiền:

- Khi debit và credit thành công, số dư hai tài khoản thay đổi đúng.
- Khi tài khoản nguồn không đủ tiền, không tài khoản nào thay đổi.
- Khi tài khoản đích không tồn tại, debit phải được rollback.
- Khi repository ném runtime exception giữa transaction, thay đổi trước đó không được commit.
- Khi checked exception xảy ra, xác nhận chính sách rollback đã cấu hình đúng.

Một số test framework tự mở transaction cho test và rollback khi kết thúc. Điều đó tiện cho test repository nhưng có thể che khuất ranh giới transaction thực của application service. Với kiểm thử integration, hãy xác định rõ test đang chạy trong transaction của framework hay transaction được tạo bởi service.

### Test Saga theo từng điểm lỗi

| Điểm lỗi | Điều cần xác nhận |
|---|---|
| Reserve stock thất bại | Payment chưa được gọi; đơn chuyển trạng thái lỗi phù hợp |
| Payment timeout | Truy vấn trạng thái hoặc retry với cùng key trước khi bù |
| Tạo shipment thất bại sau payment authorization | Void authorization và release reservation |
| Void payment timeout | Saga ở COMPENSATION_PENDING; retry không tạo thao tác trùng |
| Process chết sau khi provider thành công | Workflow phục hồi được từ trạng thái đã lưu |
| Event được giao hai lần | Consumer chỉ áp dụng tác động nghiệp vụ một lần |
| Compensation thất bại nhiều lần | Chuyển MANUAL_REVIEW và phát cảnh báo vận hành |

### Fault injection

Có thể chủ động làm dịch vụ giả lập trả timeout, lỗi 5xx, lỗi nghiệp vụ hoặc phản hồi trễ ở từng bước. Kiểm thử cần bao gồm cả tình huống “provider đã thực hiện nhưng phản hồi bị mất”, vì đây là trường hợp khó phân biệt nhất.

### Kiểm tra các invariant sau workflow

Sau khi workflow hoàn tất hoặc bù xong, xác nhận các điều kiện nghiệp vụ:

- Không có reservation còn hiệu lực cho đơn đã hủy, trừ khi có chính sách giữ hàng riêng.
- Không có hai khoản capture cho cùng một payment intent.
- Tổng refund không vượt quá số tiền đã capture.
- Một event ID không làm thay đổi tồn kho hai lần.
- Đơn chỉ ở trạng thái COMPLETED khi các bước bắt buộc đã được xác nhận.
- Workflow đang bù không bị hiển thị như đã bù xong.

## 13. Quan sát và vận hành workflow

Saga và outbox là các quy trình kéo dài, vì vậy cần quan sát theo business ID và saga ID xuyên suốt các dịch vụ.

Nên theo dõi:

- Số workflow đang ở từng trạng thái.
- Tuổi của workflow ở trạng thái PENDING hoặc COMPENSATION_PENDING.
- Số lần retry và tỷ lệ lỗi theo từng bước.
- Outbox row chưa phát lâu nhất.
- Inbox duplicate và lỗi xử lý event.
- Thời gian từ khi bắt đầu đến khi hoàn tất hoặc bù xong.
- Số trường hợp cần manual review.

Mỗi log nên có correlation ID, saga ID, event ID và step name khi phù hợp. Tránh ghi credential, token, dữ liệu thẻ hoặc payload chứa thông tin nhạy cảm.

### Reconciliation

Ngay cả khi có outbox và retry, trạng thái hệ thống có thể lệch vì lỗi vận hành, cấu hình hoặc sự cố ngoài dự kiến. Reconciliation job đối chiếu các bản ghi quan trọng giữa hệ thống nội bộ và provider:

- Đơn có payment authorization nhưng workflow không ghi nhận.
- Payment đã capture nhưng order vẫn PENDING.
- Reservation tồn tại quá hạn mà đơn không còn hiệu lực.
- Refund provider đã hoàn tất nhưng payment ledger chưa cập nhật.

Reconciliation không nên tự sửa mọi chênh lệch một cách mù quáng. Nó cần phân loại, ghi lại phát hiện và chỉ tự động thực hiện hành động đã được định nghĩa rõ; trường hợp mơ hồ chuyển người vận hành.

### Manual review là một trạng thái hợp lệ

Không phải mọi tác dụng phụ đều có API bù tự động. Một lô hàng đã rời kho, một giao dịch đang tranh chấp hoặc một khoản thanh toán có trạng thái không xác định có thể cần người vận hành xác minh. Ghi trạng thái `MANUAL_REVIEW`, nguyên nhân, bằng chứng và thao tác được phép tiếp theo giúp tránh retry vô hạn hoặc đánh dấu hoàn tất sai.

## 14. Chọn chiến lược theo loại nghiệp vụ

| Tình huống | Chiến lược phù hợp |
|---|---|
| Nhiều cập nhật trong một database | Một local transaction với constraint và isolation phù hợp |
| Batch mà mọi mục phụ thuộc nhau | All-or-nothing transaction nếu quy mô và thời gian cho phép |
| Batch có thể xử lý độc lập | Per-item transaction và báo cáo từng kết quả |
| Ghi database rồi phát event bắt buộc | Transactional Outbox |
| Consumer nhận message có thể trùng | Inbox/deduplication và xử lý idempotent |
| Workflow qua nhiều dịch vụ | Saga với trạng thái bền vững và compensation |
| Request có thể retry sau timeout | Idempotency key và truy vấn trạng thái |
| Tác dụng phụ không thể đảo ngược | Thiết kế trạng thái, thông báo đính chính hoặc xử lý thủ công |
| Provider thường xuyên lỗi | Timeout, backoff, circuit breaker và reconciliation |

Không cần dùng Saga cho mọi thao tác. Nếu toàn bộ dữ liệu thuộc một database, local transaction thường đơn giản và mạnh hơn. Saga phù hợp khi ranh giới dịch vụ hoặc thời gian xử lý khiến một transaction phân tán không thực tế.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ rollback database sẽ hoàn tác API thanh toán | Tiền vẫn có thể đã bị thu | Thiết kế void/refund như compensation |
| Gọi mạng trong transaction dài | Giữ connection/lock lâu, tăng contention | Transaction cục bộ ngắn, workflow bên ngoài |
| Bắt exception rồi trả success | Transaction có thể commit dữ liệu dở dang | Định nghĩa rollback policy và trạng thái lỗi |
| Dùng retry với key mới mỗi lần | Tạo đơn, payment hoặc refund trùng | Giữ idempotency key ổn định |
| Đánh dấu event đã xử lý trước khi commit dữ liệu | Event mất tác dụng khi transaction rollback | Lưu inbox và thay đổi nghiệp vụ cùng transaction |
| Phát message sau commit chỉ bằng callback trong bộ nhớ | Có thể mất message khi process crash | Transactional Outbox |
| Đánh dấu Saga hoàn tất ngay khi gửi lệnh bù | Tác động ngoài có thể chưa được đảo ngược | Chờ xác nhận và giữ trạng thái COMPENSATION_PENDING |
| Cho rằng compensation là rollback chính xác | Không xử lý được tác dụng phụ không thể thu hồi | Định nghĩa hành động bù theo nghiệp vụ |
| Mở transaction cho toàn bộ Saga | Khóa lâu và không bao phủ dịch vụ ngoài | Một transaction cho mỗi bước cục bộ |
| Chỉ test luồng thành công | Không phát hiện partial success hoặc retry trùng | Fault injection ở mọi ranh giới |
| Không có reconciliation | Workflow có thể mắc kẹt hoặc trạng thái hệ thống lệch lâu dài | Đối chiếu định kỳ và manual review |

## 16. Liên hệ với lập trình khai báo

`@Transactional` là một ví dụ về khai báo chính sách thực thi: code chỉ ra ranh giới method cần transaction, còn Spring transaction interceptor và transaction manager thực hiện begin/commit/rollback. Tương tự, Saga có thể được mô tả bằng state machine, các bước tiến và các hành động bù; workflow engine hoặc orchestrator thực thi các chuyển trạng thái.

| Cách mô tả | Điều được khai báo | Thành phần thực thi |
|---|---|---|
| SQL transaction | Nhóm câu lệnh phải commit/rollback cùng nhau | Database engine |
| Spring `@Transactional` | Ranh giới và thuộc tính transaction | Proxy/interceptor và transaction manager |
| Saga definition | Các bước, điều kiện chuyển trạng thái và compensation | Orchestrator/workflow engine |
| Outbox contract | Event phải được lưu cùng dữ liệu nghiệp vụ | Database và publisher |
| Idempotency policy | Một ý định nghiệp vụ chỉ tạo một tác động được chấp nhận | Storage, unique constraint và handler |

Khai báo không xóa bỏ các quyết định về thứ tự, timeout, retry và lỗi. Những quyết định này cần được mô tả rõ trong workflow để engine có thể thực thi và hệ thống có thể phục hồi sau khi một bước chỉ thành công một phần.

## 17. Câu hỏi tự kiểm tra

Một dịch vụ thương mại điện tử cần xử lý đơn hàng qua bốn hệ thống:

1. Order Service tạo đơn.
2. Inventory Service giữ hàng.
3. Payment Service thu tiền.
4. Shipping Service tạo vận đơn.

Nếu Shipping Service thất bại sau khi Payment Service đã thu tiền, hãy thiết kế:

- Ranh giới local transaction của từng dịch vụ.
- Trạng thái Saga và cách lưu checkpoint.
- Các compensation cần chạy và thứ tự thực hiện.
- Cách xử lý trường hợp payment trả timeout nhưng thực tế đã capture.
- Idempotency key cho request tạo đơn và refund.
- Outbox để phát event sau khi đơn được lưu.
- Inbox/deduplication ở consumer.
- Retry, backoff, circuit breaker và điều kiện chuyển manual review.
- Test cho process crash, duplicate event và compensation failure.

Sau đó giải thích:

- Vì sao rollback transaction của Order Service không thể tự hoàn tiền?
- Khi nào nên dùng một transaction ACID thay cho Saga?
- Vì sao outbox thường đi cùng consumer idempotent?
- Vì sao `@TransactionalEventListener(AFTER_COMMIT)` không thay thế outbox cho event bắt buộc?
- Vì sao compensation không nhất thiết khôi phục đúng trạng thái ban đầu?
- Nếu provider đã thực hiện thao tác nhưng response bị mất, cần làm gì trước khi retry hoặc bù?
- Làm thế nào để phân biệt FAILED, COMPENSATED và MANUAL_REVIEW?

Transaction nguyên tử bảo vệ nhóm thay đổi trong phạm vi resource được quản lý. Khi nghiệp vụ đi qua nhiều dịch vụ hoặc có tác dụng phụ không thể rollback, hệ thống cần biểu diễn partial success như một phần của hợp đồng, lưu trạng thái workflow bền vững, retry an toàn và thực hiện compensation có xác nhận. Đây là cách thiết kế việc thực thi khai báo sao cho kết quả vẫn có thể giải thích, kiểm thử và phục hồi khi lỗi xảy ra.
