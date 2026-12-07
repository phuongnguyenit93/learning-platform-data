# Tách lớp dịch vụ nhiều tác dụng phụ thành lõi tính toán và bộ phối hợp

Trong ứng dụng Java hướng đối tượng, một lớp `OrderService`, `CheckoutService` hoặc `RegistrationService` thường bắt đầu bằng vài dòng đơn giản. Theo thời gian, nó nhận thêm trách nhiệm đọc database, tra giá, kiểm tra điều kiện nghiệp vụ, gọi hệ thống thanh toán, ghi audit, gửi email, lấy thời gian hiện tại và xử lý retry. Một phương thức duy nhất vừa **quyết định điều gì đúng** vừa **thực hiện các hành động bên ngoài** trở nên khó kiểm thử, khó dự đoán và dễ thất bại một phần.

Lập trình hàm đề xuất một cách phân chia thực dụng: đưa logic quyết định có thể tính từ **dữ liệu đầu vào đã biết** vào một **lõi tính toán thuần** (*functional core*); để một **bộ phối hợp có tác dụng phụ** (*imperative shell/orchestrator*) lấy dữ liệu, gọi lõi, thực hiện ghi và quản lý kết quả. Đây **không phải** lời khuyên bỏ lập trình hướng đối tượng. Lớp, interface, dependency injection, repository và transaction vẫn rất hữu ích ở phần phối hợp; hàm thuần, giá trị bất biến và kiểu kết quả rõ ràng giúp phần quyết định nghiệp vụ dễ suy luận.

Bài thuộc chương **Tích hợp hướng đối tượng** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ thực hành một quy trình checkout bằng Java 17, tìm ranh giới giữa `read` và `decide`, biểu diễn quyết định bằng kiểu tổng, biến quyết định thành kế hoạch có thể kiểm tra, thiết kế cổng ghi nguyên tử và hiểu vì sao transaction, optimistic locking, outbox hoặc idempotency **không tự xuất hiện** chỉ nhờ viết hàm thuần.

**Mục tiêu:** Sau bài, bạn có thể nhận diện tác dụng phụ lẫn trong lớp dịch vụ; tách input snapshot khỏi phụ thuộc ẩn; viết hàm quyết định có tính xác định; dùng một lớp điều phối mỏng và các port hướng đối tượng; lập kế hoạch kiểm thử không cần database cho lõi; và xác định chính xác phần nào vẫn cần kiểm soát hiệu ứng ở runtime.

> **Nguyên tắc chủ đạo:** **Lõi thuần quyết định dựa trên dữ liệu; bộ phối hợp lấy dữ liệu và thực thi quyết định.** Tính thuần không thay thế transaction, quyền truy cập, retry, hủy tác vụ hay độ tin cậy của dịch vụ bên ngoài.

## 1. Dấu hiệu một lớp dịch vụ đang gánh quá nhiều trách nhiệm

Giả sử một phương thức checkout thực hiện tất cả các bước sau:

~~~text
CheckoutService.checkout(request)
    |
    +-- đọc đơn hàng và khách hàng từ database
    +-- lấy giờ hiện tại
    +-- đọc quy tắc giá từ cấu hình
    +-- kiểm tra khách hàng và số lượng
    +-- tính tiền
    +-- giảm tồn kho
    +-- ghi đơn hàng
    +-- gửi email
    +-- ghi audit
    '-- trả HTTP response
~~~

Trong sơ đồ, chỉ một số bước thực sự là **quyết định thuần**: kiểm tra một lượng hàng có phù hợp snapshot không, tính tiền từ đơn giá và số lượng, chọn mã từ chối khi không đủ hàng, tạo nội dung thông báo từ dữ liệu có sẵn.

Các bước còn lại có thể chứa **hiệu ứng**: đọc/ghi I/O, thay đổi trạng thái bền vững, đọc đồng hồ, gọi mạng hoặc cập nhật cache.

Một bản phác họa phản ví dụ:

~~~java
// Phác họa: các thành phần database, mailer, audit,
// priceConfig... chưa được khai báo; không phải ví dụ độc lập.
//
// class CheckoutService {
//     Receipt checkout(Request request) {
//         Customer customer = database.findCustomer(request.customerId());
//         Product product = database.findProduct(request.sku());
//         int fee = priceConfig.currentShippingFee();
//         long total = product.priceCents() * request.quantity() + fee;
//
//         if (!customer.active() || product.available() < request.quantity()) {
//             audit.write("REJECTED:" + request.requestId());
//             return Receipt.rejected();
//         }
//
//         database.decrementStock(request.sku(), request.quantity());
//         database.insertOrder(request, total);
//         mailer.send(customer.email(), "Đặt hàng thành công");
//         audit.write("PAID:" + request.requestId());
//         return Receipt.approved(total);
//     }
// }
~~~

Đoạn mã có nhiều rủi ro đồng thời:

- Giá tiền và điều kiện chấp nhận phụ thuộc vào dữ liệu được tải từ bên ngoài, khó thử bằng đầu vào đơn giản.
- Không kiểm tra số lượng âm, số tiền tràn hoặc tính nhất quán giữa sản phẩm và đơn hàng.
- Đọc tồn kho rồi cập nhật ở hai bước không đảm bảo nguyên tử nếu có yêu cầu đồng thời.
- Nếu giảm kho thành công nhưng ghi đơn hàng lỗi, trạng thái có thể lệch.
- Nếu gửi email thành công nhưng ghi audit lỗi, trả lỗi rồi retry có thể gửi email lần nữa.
- Phép nhân `long` có thể tràn mà không báo lỗi theo mặc định.
- Một unit test phải dựng nhiều mock dù chỉ muốn kiểm tra chính sách tính phí.

Đặt tất cả trong **một lớp** không tự động sai; vấn đề là **một đường đi thực thi trộn lẫn quyết định nghiệp vụ với quá nhiều hiệu ứng và chi tiết hạ tầng**.

## 2. Phân loại thao tác: quyết định thuần và hiệu ứng

Một kỹ thuật refactor hiệu quả là gắn nhãn từng dòng theo trách nhiệm:

| Thao tác | Có thể thuần khi nhận đủ đầu vào? | Lưu ý |
| --- | --- | --- |
| `quantity > 0` | Có | Kiểm tra giá trị |
| `unitPrice * quantity` | Có | Cần quy tắc miền số và tràn |
| `customer.active()` trên snapshot | Có | Không đồng nghĩa tài khoản vẫn active ở thời điểm ghi |
| `discount(rule, amount)` | Có | Quy tắc và số liệu phải là dữ liệu đầu vào |
| `repository.load(id)` | Không | Đọc trạng thái bên ngoài, có thể lỗi |
| `Instant.now()` | Không | Kết quả phụ thuộc đồng hồ |
| `UUID.randomUUID()` | Không theo nghĩa xác định | Kết quả dùng nguồn ngẫu nhiên |
| `repository.save(order)` | Không | Ghi trạng thái bền vững |
| `mailer.send(email)` | Không | I/O, có thể thất bại một phần |
| `logger.info(message)` | Không nếu quan sát được | Tạo tác dụng phụ |
| `new Plan(data)` với giá trị bất biến | Có | Chỉ tạo dữ liệu thuần từ đầu vào |

**Phân loại dựa trên hành vi, không dựa trên cú pháp.** Một method của object có thể hoàn toàn thuần; một static method hoặc lambda `Function<T,R>` vẫn có thể đọc database hay sửa biến toàn cục.

Đối với mã nghiệp vụ, câu hỏi hữu ích là: “Nếu truyền **cùng một bộ giá trị đầu vào** và không thay đổi thế giới bên ngoài, kết quả có giống nhau và không có hiệu ứng quan sát được không?” Nếu có, bước đó là ứng viên tốt để đưa vào lõi thuần.

## 3. Functional core, imperative shell không đối lập với OOP

Mô hình tổng quát:

~~~text
Request (HTTP / message / CLI)
                |
                v
    +-----------------------+
    | Bộ phối hợp / Service |
    | (imperative shell)    |
    +-----------------------+
       |                 |
       | đọc I/O         | ghi I/O
       v                 ^
    Snapshot         Commit / Outbox
       |                 ^
       v                 |
    +-----------------------+
    | Lõi tính toán thuần   |
    | (functional core)     |
    | decide(snapshot)      |
    | -> Decision / Plan    |
    +-----------------------+
~~~

Trình tự thường là:

1. Bộ phối hợp nhận lệnh hoặc yêu cầu.
2. Các adapter đọc dữ liệu cần thiết và biến chúng thành **snapshot có kiểu**.
3. Lõi thuần kiểm tra dữ liệu và tính **quyết định** hoặc **kế hoạch**.
4. Bộ phối hợp xem kết quả và gọi port ghi hoặc trả phản hồi thích hợp.
5. Adapter I/O thực hiện transaction, quản lý lỗi, khả năng retry và tài nguyên.

Về mặt kiến trúc, mô hình này kết hợp rất tự nhiên với **ports and adapters / hexagonal architecture** hoặc application service hướng đối tượng. Ta không cần thay mọi interface bằng một thư viện Monad hay đổi toàn bộ dự án sang phong cách hàm.

### Lõi thuần là mô hình phụ thuộc dữ liệu

Có thể mô tả bằng kiểu:

\[
\operatorname{decide} :
\operatorname{Facts}\rightarrow\operatorname{Decision}.
\]

Trong đó `Facts` là các giá trị đã được đọc và kiểm tra đủ để quyết định; `Decision` có thể chứa một `Plan` hoặc mã từ chối.

Đường đi hạ tầng có dạng:

~~~text
Request -> readFacts(Request) -> Facts
Facts   -> decide(Facts)     -> Decision
Decision -> commit(Plan)     -> CommitResult
~~~

`readFacts` và `commit` có hiệu ứng; `decide` không cần làm I/O.

## 4. Bắt đầu từ hợp đồng dữ liệu chứ không bắt đầu từ mock

Một cách refactor yếu là chỉ tách phương thức lớn thành nhiều phương thức nhỏ nhưng các phương thức mới vẫn đọc trạng thái toàn cục:

~~~java
// Có nhiều method hơn, nhưng phụ thuộc ẩn vẫn tồn tại:
//
// long calculateTotal(Request request) {
//     long price = remoteCatalog.currentPrice(request.sku());
//     return price * request.quantity();
// }
//
// boolean canReserve(Request request) {
//     return inventoryRepository.getAvailable(request.sku())
//             >= request.quantity();
// }
~~~

Những tên `calculateTotal`, `canReserve` nghe thuần, nhưng cả hai vẫn thực hiện I/O. Test chưa tách được khỏi hạ tầng; hai lời gọi có thể đọc **hai thời điểm khác nhau**.

Thay vì vậy, thiết kế **snapshot đầu vào** cho phép tính:

~~~java
record ProductSnapshot(
        String sku,
        long unitPriceCents,
        int available,
        long version
) {}

record CustomerSnapshot(
        String customerId,
        boolean active
) {}

record PricingSnapshot(long shippingFeeCents) {}
~~~

Lúc này logic quyết định nhận các giá trị đó trực tiếp, không tự gọi `repository` hay `priceConfig`:

~~~java
// Phác họa ý tưởng:
Decision decide(
        Request request,
        ProductSnapshot product,
        CustomerSnapshot customer,
        PricingSnapshot pricing
);
~~~

**Không nên nhầm snapshot với sự thật vĩnh viễn.** Product snapshot có thể đổi ngay sau khi đọc. Lõi thuần quyết định theo snapshot; bước ghi **phải kiểm tra lại điều kiện động** như phiên bản tồn kho, số lượng còn lại hoặc quyền truy cập tại thời điểm commit.

## 5. Ví dụ Java 17 hoàn chỉnh: lõi quyết định và bộ phối hợp

Dưới đây là một ví dụ tự chứa có thể lưu dưới tên `CheckoutRefactorDemo.java` và biên dịch với Java 17+. Bản này tập trung vào **quyết định nghiệp vụ và ranh giới adapter**, không tự kết nối database thật.

~~~java
import java.util.Objects;

public class CheckoutRefactorDemo {

    record Request(
            String requestId,
            String customerId,
            String sku,
            int quantity
    ) {
        Request {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(customerId, "customerId");
            Objects.requireNonNull(sku, "sku");
            if (requestId.isBlank()
                    || customerId.isBlank()
                    || sku.isBlank()) {
                throw new IllegalArgumentException("Thiếu mã định danh");
            }
        }
    }

    record ProductSnapshot(
            String sku,
            long unitPriceCents,
            int available,
            long version
    ) {
        ProductSnapshot {
            Objects.requireNonNull(sku, "sku");
            if (unitPriceCents < 0 || available < 0 || version < 0) {
                throw new IllegalArgumentException(
                        "Snapshot sản phẩm không hợp lệ");
            }
        }
    }

    record CustomerSnapshot(String customerId, boolean active) {
        CustomerSnapshot {
            Objects.requireNonNull(customerId, "customerId");
        }
    }

    record PricingSnapshot(long shippingFeeCents) {
        PricingSnapshot {
            if (shippingFeeCents < 0) {
                throw new IllegalArgumentException("Phí âm");
            }
        }
    }

    record Facts(
            Request request,
            ProductSnapshot product,
            CustomerSnapshot customer,
            PricingSnapshot pricing
    ) {
        Facts {
            Objects.requireNonNull(request);
            Objects.requireNonNull(product);
            Objects.requireNonNull(customer);
            Objects.requireNonNull(pricing);
        }
    }

    enum RejectReason {
        INVALID_QUANTITY,
        CONTEXT_MISMATCH,
        INACTIVE_CUSTOMER,
        OUT_OF_STOCK,
        AMOUNT_OVERFLOW
    }

    sealed interface Decision permits Approved, Rejected {}

    record Rejected(RejectReason reason) implements Decision {}

    record Approved(Plan plan) implements Decision {}

    record Plan(
            String requestId,
            String customerId,
            String sku,
            int quantity,
            long expectedStockVersion,
            long amountCents
    ) {}

    // LÕI THUẦN: không đọc thời gian, database hay network.
    static Decision decide(Facts facts) {
        Objects.requireNonNull(facts);
        Request request = facts.request();
        ProductSnapshot product = facts.product();
        CustomerSnapshot customer = facts.customer();

        if (request.quantity() <= 0) {
            return new Rejected(RejectReason.INVALID_QUANTITY);
        }

        if (!request.sku().equals(product.sku())
                || !request.customerId().equals(customer.customerId())) {
            return new Rejected(RejectReason.CONTEXT_MISMATCH);
        }

        if (!customer.active()) {
            return new Rejected(RejectReason.INACTIVE_CUSTOMER);
        }

        if (request.quantity() > product.available()) {
            return new Rejected(RejectReason.OUT_OF_STOCK);
        }

        final long amount;
        try {
            long subtotal = Math.multiplyExact(
                    product.unitPriceCents(),
                    (long) request.quantity()
            );
            amount = Math.addExact(
                    subtotal, facts.pricing().shippingFeeCents()
            );
        } catch (ArithmeticException ex) {
            return new Rejected(RejectReason.AMOUNT_OVERFLOW);
        }

        return new Approved(new Plan(
                request.requestId(),
                request.customerId(),
                request.sku(),
                request.quantity(),
                product.version(),
                amount
        ));
    }

    // PORT ĐỌC: implementation thực tế có thể dùng I/O.
    interface FactsReader {
        Facts load(Request request);
    }

    enum CommitStatus {
        COMMITTED,
        ALREADY_COMMITTED,
        STOCK_CHANGED
    }

    record CommitResult(
            CommitStatus status,
            long persistedAmountCents
    ) {
        CommitResult {
            Objects.requireNonNull(status);
            if (persistedAmountCents < 0) {
                throw new IllegalArgumentException("Số tiền âm");
            }
        }
    }

    // PORT GHI: adapter thực tế PHẢI bảo đảm tính nguyên tử
    // của kiểm tra phiên bản, giảm kho, ghi đơn và outbox.
    interface TransactionPort {
        CommitResult commitAtomically(Plan plan);
    }

    record ServiceResult(
            String requestId,
            String status,
            long amountCents
    ) {}

    static final class CheckoutService {
        private final FactsReader reader;
        private final TransactionPort transaction;

        CheckoutService(
                FactsReader reader,
                TransactionPort transaction
        ) {
            this.reader = Objects.requireNonNull(reader);
            this.transaction = Objects.requireNonNull(transaction);
        }

        ServiceResult execute(Request request) {
            Facts facts = reader.load(request);
            Decision decision = decide(facts);

            if (decision instanceof Rejected rejected) {
                return new ServiceResult(
                        request.requestId(),
                        "REJECTED:" + rejected.reason(),
                        0L
                );
            }

            Plan plan = ((Approved) decision).plan();
            CommitResult persisted =
                    transaction.commitAtomically(plan);

            return switch (persisted.status()) {
                case COMMITTED -> new ServiceResult(
                        plan.requestId(),
                        "COMMITTED",
                        persisted.persistedAmountCents()
                );
                case ALREADY_COMMITTED -> new ServiceResult(
                        plan.requestId(),
                        "ALREADY_COMMITTED",
                        persisted.persistedAmountCents()
                );
                case STOCK_CHANGED -> new ServiceResult(
                        plan.requestId(),
                        "RETRYABLE_CONFLICT",
                        0L
                );
            };
        }
    }

    public static void main(String[] args) {
        FactsReader reader = request -> new Facts(
                request,
                new ProductSnapshot(request.sku(), 12_000L, 4, 7),
                new CustomerSnapshot(request.customerId(), true),
                new PricingSnapshot(3_000L)
        );

        // Fake minh họa: không ghi gì thật.
        // Adapter production phải triển khai hợp đồng transaction.
        TransactionPort fakeTransaction = plan ->
                new CommitResult(
                        CommitStatus.COMMITTED,
                        plan.amountCents()
                );

        CheckoutService service =
                new CheckoutService(reader, fakeTransaction);

        ServiceResult result = service.execute(
                new Request("req-101", "C-1", "SKU-1", 2)
        );
        System.out.println(result);
        // status=COMMITTED, amountCents=27000
    }
}
~~~

### Giải thích các vai trò trong ví dụ

| Thành phần | Trách nhiệm | Có hiệu ứng khi production? |
| --- | --- | --- |
| `Request`, `ProductSnapshot`, `Facts` | Chứa dữ liệu và một số bất biến | Không khi chỉ được tạo/đọc |
| `decide(Facts)` | Kiểm tra quy tắc và tính số tiền | Không |
| `Decision` = `Approved` hoặc `Rejected` | Biểu diễn lựa chọn nghiệp vụ | Không |
| `Plan` | Mang thông tin cần để thực thi quyết định | Không |
| `FactsReader` | Đọc dữ liệu để dựng snapshot | Có thể đọc I/O |
| `TransactionPort` | Commit ghi trạng thái và outbox | Có, cần tính nguyên tử |
| `CheckoutService` | Điều phối các bước | Có, thông qua ports |
| `fakeTransaction` | Thay adapter trong ví dụ | Không lưu trữ thực |

Hàm `decide` có thể kiểm thử bằng cách tự tạo `Facts`. Nó **không cần mock database hoặc email**. Nếu cùng một `Facts` hợp lệ được cung cấp, kết quả `Decision` là như nhau về nội dung và không làm thay đổi trạng thái bên ngoài.

### Một số giới hạn có chủ đích của ví dụ

- `Request` chỉ kiểm tra các định danh không rỗng, còn số lượng `<= 0` là lỗi nghiệp vụ được `decide` trả thành `Rejected`. Trong sản phẩm có thể xác thực số lượng ngay tại ranh giới nếu hợp đồng API phù hợp.
- `ProductSnapshot` và `PricingSnapshot` kiểm tra các giá trị không âm; số tiền được lưu bằng `long` theo đơn vị nhỏ nhất. `Math.multiplyExact` và `Math.addExact` phát hiện tràn số.
- `COMMITTED` trong `main` chỉ là kết quả từ **fake**; ví dụ **không chứng minh** adapter production đã thực hiện transaction đúng.
- Kết quả `ALREADY_COMMITTED` phải trả **số tiền đã lưu của yêu cầu gốc**, không tự dùng lại một số tiền tính từ snapshot mới. Vì vậy `CommitResult` mang `persistedAmountCents`.
- Lỗi database, timeout, hủy hoặc kết nối không được mô hình hóa trong `CommitStatus` đơn giản. Production phải có chiến lược xử lý lỗi I/O và trạng thái “không biết commit đã thành công hay chưa”.

## 6. Tại sao lõi nên trả Decision thay vì tự lưu dữ liệu?

Có thể mô tả hai thiết kế:

**Thiết kế trộn hiệu ứng:**

~~~java
// Phác họa:
// void checkout(Request r) {
//     if (inventory.hasEnough(r)) {
//         inventory.reserve(r);
//         orderRepository.save(r);
//     }
// }
~~~

**Thiết kế tách quyết định và thực thi:**

~~~text
decide(Facts)
    |
    +-- Rejected(reason)
    |
    '-- Approved(
          Plan(requestId, sku, qty, expectedVersion, amount)
        )
             |
             v
    transaction.commitAtomically(plan)
~~~

Kế hoạch là **dữ liệu bất biến**, có thể:

- Được kiểm tra bằng unit test trước khi gọi I/O.
- Được log hoặc đối chiếu dưới dạng dữ liệu sau khi đã loại thông tin nhạy cảm.
- Dùng làm đầu vào cho một adapter có hợp đồng cụ thể.
- Giúp thấy chính xác bước ghi cần gì: ID yêu cầu, SKU, số lượng, phiên bản kỳ vọng và số tiền.

Tuy nhiên, một `Plan` **không phải quyền được ghi vô điều kiện**. Trước khi commit, stock version có thể thay đổi, quyền truy cập có thể bị thu hồi hoặc hạn mức hiện tại đã khác. Adapter phải kiểm tra những điều kiện động mà dữ liệu snapshot chưa thể đảm bảo.

### “Command as data” không có nghĩa phải viết một engine tổng quát

Nếu một application service chỉ có hai hành động rõ, có thể dùng `Approved` chứa các trường cần thiết thay vì định nghĩa một hệ `Effect` trừu tượng. Việc tạo kiểu lệnh riêng giúp kiểm soát trách nhiệm, nhưng không nên biến mọi lệnh Java thành một interpreter phức tạp khi lợi ích chưa đủ lớn.

## 7. Bộ phối hợp nên mỏng, nhưng không nhất thiết chỉ một dòng

Một orchestrator tốt **vẫn có logic điều khiển luồng**:

~~~text
receive request
   |
load snapshots
   |
decide
   |
   +-- Rejected -> map to response
   |
   '-- Approved -> commit
                    |
                    +-- committed -> receipt
                    +-- duplicate -> persisted receipt
                    '-- conflict -> retry/reject theo policy
~~~

Điều nên hạn chế là **tính lại quy tắc nghiệp vụ bên trong lớp phối hợp**. Nếu `CheckoutService` và `decide` đều tự kiểm tra tồn kho bằng hai công thức hơi khác nhau, ta chưa thật sự tách trách nhiệm.

Một application service có thể vẫn chịu trách nhiệm:

1. Xác thực quyền gọi ở ranh giới cần thiết.
2. Đọc các dữ liệu phụ thuộc hạ tầng.
3. Quyết định thứ tự I/O.
4. Chọn chính sách retry và timeout.
5. Phân biệt từ chối nghiệp vụ với lỗi hạ tầng.
6. Mở transaction hoặc gọi port thực hiện transaction.
7. Chuyển `Decision` và `CommitResult` thành response/API contract.
8. Ghi telemetry, bảo đảm không lộ dữ liệu nhạy cảm.

Những trách nhiệm ấy **không thuần**, nhưng vẫn cần được đặt tên và kiểm thử. “Vỏ mỏng” nghĩa là **không lẫn thuật toán quyết định cốt lõi với chi tiết thực thi hiệu ứng**, không phải xóa toàn bộ điều khiển luồng khỏi lớp.

## 8. Port hướng đối tượng và dependency injection

Java hướng đối tượng có thể giữ `interface` làm ranh giới phụ thuộc:

~~~java
interface CustomerReader {
    CustomerSnapshot findSnapshot(String customerId);
}

interface ProductReader {
    ProductSnapshot findSnapshot(String sku);
}

interface OrderCommitter {
    CommitResult commitAtomically(Plan plan);
}
~~~

Ứng dụng có thể inject implementation qua constructor:

~~~java
final class ApplicationService {
    private final CustomerReader customers;
    private final ProductReader products;
    private final OrderCommitter committer;

    ApplicationService(
            CustomerReader customers,
            ProductReader products,
            OrderCommitter committer
    ) {
        this.customers = Objects.requireNonNull(customers);
        this.products = Objects.requireNonNull(products);
        this.committer = Objects.requireNonNull(committer);
    }
}
~~~

Đây là **dependency inversion**: lớp nghiệp vụ điều phối phụ thuộc vào interface mô tả năng lực, không phụ thuộc trực tiếp vào JDBC, HTTP client hoặc framework gửi mail.

Nhưng **DI không đồng nghĩa với tính thuần**. Một hàm gọi `customerReader.findSnapshot()` vẫn là phép đọc hạ tầng dù reader đã được inject. DI giúp **kiểm thử, thay thế adapter và đặt ranh giới**, còn tính thuần của hàm `decide` đến từ việc nó không gọi bất kỳ port I/O nào.

### Khi nào dùng một port lớn, khi nào dùng nhiều port nhỏ?

- Một `FactsReader` có thể gom nhiều truy vấn thành snapshot nhất quán và tránh application service biết quá nhiều hạ tầng.
- Các port nhỏ như `CustomerReader`, `ProductReader` thuận tiện khi những nguồn dữ liệu có vòng đời và chủ sở hữu khác nhau.
- Không nên tạo hàng chục interface một phương thức chỉ để đạt một con số “độ thuần” cao. Chọn ranh giới theo **khả năng thay đổi, nhu cầu kiểm thử và nghĩa vụ transaction**.

## 9. Thời gian, ngẫu nhiên và cấu hình phải đi qua ranh giới

Nhiều phương thức nhìn có vẻ thuần nhưng đọc phụ thuộc ẩn:

~~~java
static boolean expired(java.time.Instant deadline) {
    return deadline.isBefore(java.time.Instant.now());
}
~~~

Cùng `deadline` nhưng kết quả thay đổi theo thời điểm gọi. Để biến điều kiện thành phép tính thuần, đưa thời gian vào tham số:

~~~java
import java.time.Instant;

static boolean expired(
        Instant deadline,
        Instant evaluatedAt
) {
    return deadline.isBefore(evaluatedAt);
}
~~~

Bộ phối hợp lấy thời gian:

~~~java
import java.time.Clock;

final class ExpiryCoordinator {
    private final Clock clock;

    ExpiryCoordinator(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant deadline) {
        Instant now = clock.instant();
        return expired(deadline, now);
    }
}
~~~

`expired(deadline, evaluatedAt)` là phép tính thuần; `clock.instant()` là phép lấy dữ liệu phụ thuộc môi trường ở ranh giới.

Áp dụng tương tự với:

- **Ngẫu nhiên:** sinh ID hoặc số ngẫu nhiên ở ranh giới; truyền kết quả vào lõi. Với khóa bảo mật cần nguồn ngẫu nhiên mật mã phù hợp.
- **Cấu hình giá:** đọc cấu hình hoặc policy version trước; đưa quy tắc làm dữ liệu.
- **Tỷ giá:** lấy tỷ giá và thời điểm hiệu lực; lõi tính toán theo snapshot.
- **Locale/time zone:** truyền rõ locale, zone hoặc quy tắc định dạng khi kết quả phụ thuộc chúng.

Lợi ích không phải giảm số dòng, mà là **biến những điều kiện ẩn thành đầu vào có thể kiểm soát khi test**.

## 10. Bất biến dữ liệu và giới hạn của Java record

Java `record` rất tiện để diễn đạt snapshot và kết quả:

~~~java
record Price(long amountCents, String currency) {
    Price {
        if (amountCents < 0) {
            throw new IllegalArgumentException("Giá âm");
        }
        Objects.requireNonNull(currency);
    }
}
~~~

Mỗi thành phần của record là một trường `final`, nhưng record **không bảo đảm bất biến sâu** nếu chứa danh sách hoặc đối tượng mutable.

~~~java
import java.util.List;

record CartSnapshot(List<String> skus) {
    CartSnapshot {
        skus = List.copyOf(skus);
    }
}
~~~

`List.copyOf` làm snapshot không giữ trực tiếp một danh sách mutable bên ngoài và không cho sửa danh sách trả về qua API. Tuy vậy, nếu phần tử là một object mutable, nó vẫn có thể bị sửa qua tham chiếu khác.

Với lõi thuần, **dữ liệu không bị sửa trong khi tính** là điều kiện quan trọng. Nếu callback hoặc adapter giữ tham chiếu tới một `List` đang được cập nhật, việc gọi `decide` hai lần có thể không còn có cùng ý nghĩa về đầu vào thực tế.

Không nên xem `record`, `final` hoặc `Collections.unmodifiableList` như một chứng minh tự động cho deep immutability.

## 11. Sự khác nhau giữa lỗi nhập liệu, từ chối nghiệp vụ và lỗi hạ tầng

Một thiết kế dễ gặp lỗi là dùng `null`, `false` hoặc một `Optional.empty()` cho tất cả thất bại.

Thực tế, ta thường có ba tầng:

| Loại kết quả | Ví dụ | Cách biểu diễn gợi ý |
| --- | --- | --- |
| Dữ liệu thô không hợp lệ | ID trống, số lượng không phải số | Validation error tại adapter đầu vào |
| Quyết định nghiệp vụ từ chối | Hết hàng, khách không active | `Rejected(Reason)` hoặc `Result<Plan, DomainError>` |
| I/O/commit thất bại | DB timeout, mất kết nối, quyền truy cập | Exception/hạ tầng Result theo contract |
| Trạng thái ghi xung đột | Stock version đã đổi | `STOCK_CHANGED` hoặc lỗi conflict |
| Yêu cầu trùng đã commit | Cùng idempotency key | Trả kết quả **đã lưu** nếu hợp đồng yêu cầu |

Trong ví dụ Java ở mục 5, `Rejected` là kết quả **hợp lệ của phép quyết định thuần**, không phải database exception. `STOCK_CHANGED` đến từ bước commit, vì chỉ đến thời điểm đó mới biết snapshot còn khớp hay không.

Việc gom mọi lỗi vào một `catch (Exception e) { return false; }` làm mất nguyên nhân, khó áp dụng retry và có thể báo sai “khách không hợp lệ” khi database đang hỏng.

### Result và Optional có vai trò khác nhau

Nếu một bước có thể trả “không có khách” mà không lỗi, `Optional<CustomerSnapshot>` có thể đủ. Nếu còn có thể không truy cập được kho dữ liệu, contract cần mô tả thêm lỗi như `Result<Optional<CustomerSnapshot>, StorageError>` hoặc dùng ngoại lệ hạ tầng được xử lý có chủ đích.

**Hàm thuần không bắt buộc phải trả `Result` ở mọi nơi**. Nếu đầu vào đã thỏa hợp đồng và phép tính toàn phần trên miền ấy, nó có thể trả trực tiếp `long`, `Price` hoặc `Plan`. Dùng kiểu tổng khi có các trường hợp nghiệp vụ cần phân biệt.

## 12. Transaction: “đọc rồi kiểm tra” chưa bảo vệ được dữ liệu động

Lõi quyết định dựa trên `ProductSnapshot(available=4, version=7)`. Nhưng ngay sau bước đọc, một giao dịch khác có thể mua mất hai đơn vị.

~~~text
T1 đọc stock = 4, version = 7
T2 đọc stock = 4, version = 7
T1 quyết định đặt 3 -> Approved
T2 quyết định đặt 3 -> Approved
T1 ghi thành công: stock = 1, version = 8
T2 phải bị chặn theo điều kiện phiên bản / tồn kho
~~~

Nếu T2 ghi `stock = 1` mà không kiểm tra phiên bản, hệ thống có thể chấp nhận **hai đơn với tổng 6 đơn vị** dù ban đầu chỉ có 4.

Một adapter `TransactionPort` đúng có thể dùng **optimistic concurrency control**:

~~~sql
-- SQL phác họa, phụ thuộc hệ quản trị CSDL và schema.
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND version = :expectedVersion
  AND available >= :quantity;
~~~

Nếu số dòng bị cập nhật bằng `0`, một điều kiện đã không còn đúng. Adapter trả `STOCK_CHANGED` hoặc lỗi phù hợp; application service **có thể tải snapshot mới và tính lại** nếu policy cho phép.

**Không phải chỉ kiểm tra version là đủ cho mọi nghiệp vụ:** quyền truy cập, trạng thái khách hàng, hạn mức hoặc tỷ giá có thể thay đổi; tùy yêu cầu, những điều kiện đó cũng phải được kiểm tra trong transaction hoặc được thiết kế để có một độ nhất quán xác định.

### Phạm vi transaction quan trọng hơn tên interface

Việc đặt tên phương thức `commitAtomically` **không tự làm nó nguyên tử**. Adapter phải thực sự triển khai một transaction chứa các thao tác cần cùng thành công hoặc cùng thất bại:

~~~text
BEGIN TRANSACTION
  kiểm tra idempotency key
  kiểm tra version / điều kiện tồn kho
  cập nhật tồn kho
  tạo đơn hàng và số tiền đã chốt
  ghi outbox event vào cùng database
COMMIT
~~~

Nếu các bước ở những hệ thống lưu trữ khác nhau, một transaction database đơn giản chưa đủ để làm tất cả nguyên tử. Khi đó cần thiết kế saga, outbox hoặc cơ chế nhất quán phù hợp.

## 13. Outbox và email: chuyển hiệu ứng bên ngoài ra khỏi transaction

Gửi email trực tiếp giữa các lệnh ghi database tạo các trạng thái thất bại một phần:

~~~text
BEGIN DB TRANSACTION
  giảm tồn kho
  lưu đơn hàng
  gửi email qua mạng  <-- tác dụng phụ ngoài DB
COMMIT
~~~

Nếu email đã gửi nhưng transaction rollback, người dùng nhận thông báo sai. Nếu transaction commit rồi email thất bại, đơn hàng tồn tại nhưng thông báo không được gửi.

**Transactional outbox** tách hiệu ứng:

~~~text
Giao dịch database:
  cập nhật tồn kho
  lưu đơn hàng
  ghi bản ghi outbox "OrderConfirmed"
  COMMIT
           |
           v
Dispatcher độc lập:
  đọc outbox chưa gửi
  gửi email / message
  ghi nhận tiến độ / retry
~~~

Trong mẫu này:

- Lõi thuần quyết định **nội dung sự kiện cần phát** dựa trên dữ liệu đã có.
- Adapter transaction lưu **event/outbox record** cùng với thay đổi trạng thái.
- Worker khác gửi thông báo sau khi transaction commit thành công.
- Việc gửi có thể được retry, nên consumer hoặc gateway cần **idempotency/deduplication** nếu nghiệp vụ yêu cầu chống thông báo trùng.

Outbox **không tự đảm bảo exactly-once delivery** ở mọi hạ tầng. Khi một worker đã gửi email nhưng chưa đánh dấu outbox xong, nó có thể gửi lại. Phải thiết kế theo thực tế *at least once* hoặc khả năng lặp thông điệp.

## 14. Idempotency: không quyết định dựa trên lần gọi hiện tại một cách mù quáng

Một request có `requestId` thường được dùng như **idempotency key**: nếu client gửi lại cùng yêu cầu do timeout, hệ thống cần nhận ra kết quả đã ghi.

~~~text
Client gửi req-101
   |
   v
Server commit đơn hàng
   |
   X  mất phản hồi mạng
   |
Client gửi lại req-101
   |
   v
Server không tạo đơn mới; trả receipt đã lưu
~~~

Đây là lý do `CommitResult` ở ví dụ Java có `ALREADY_COMMITTED` và **`persistedAmountCents`**. Nếu hai lần đọc sử dụng giá sản phẩm khác nhau, không được trả cho request cũ một số tiền vừa được tính lại.

Thông thường, adapter cần:

- Unique constraint theo idempotency key hoặc cơ chế tương đương.
- Kiểm tra key gắn với **cùng nội dung yêu cầu**; cùng key nhưng payload khác nên được báo conflict, không dùng kết quả cũ một cách mơ hồ.
- Lưu kết quả commit để trả lại khi retry.
- Chỉ đánh dấu thành công sau khi các thay đổi cần nguyên tử đã commit.

Một hàm thuần có thể tạo mã sự kiện ổn định từ `requestId`, nhưng chỉ **lưu trữ và giao thức ghi** mới bảo đảm điều kiện idempotency qua nhiều request, process và node.

## 15. Retry có thể cần tính lại quyết định, không chỉ gọi lại bước ghi

Khi adapter báo stock version đã thay đổi, bộ phối hợp có thể:

1. Trả conflict ngay và yêu cầu client thử lại.
2. Tải snapshot mới, chạy lại `decide`, rồi thử commit trong một số lần hữu hạn.
3. Chuyển sang xử lý bất đồng bộ hoặc hàng đợi nếu nghiệp vụ cho phép.

Một chiến lược retry an toàn cần có **giới hạn số lần**, deadline, backoff phù hợp, và hiểu rõ khi nào side effect đã xảy ra.

~~~java
// Pseudocode: policy retry, không phải phương thức hoàn chỉnh.
//
// for (int attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
//     Facts current = reader.load(request);
//     Decision decision = decide(current);
//     if (decision instanceof Rejected rejected) {
//         return mapRejection(rejected);
//     }
//     CommitResult outcome = tx.commitAtomically(
//         ((Approved) decision).plan()
//     );
//     if (outcome.status() != STOCK_CHANGED) {
//         return mapCommit(outcome);
//     }
// }
// return conflictResponse();
~~~

Với optimistic locking, **quyết định trên snapshot cũ không còn mặc nhiên hợp lệ** khi phiên bản thay đổi, nên cần đọc lại nếu muốn tiếp tục.

Ngược lại, nếu bước ghi có trạng thái **không chắc đã commit** vì mất kết nối sau khi gửi yêu cầu, retry mù có thể nhân đôi hiệu ứng. Trước hết cần dùng idempotency key hoặc tra cứu trạng thái đã ghi.

### Không retry từ chối nghiệp vụ một cách vô nghĩa

`Rejected(INVALID_QUANTITY)` có thể là lỗi cố định theo input; retry ngay cùng input không giúp gì. `Rejected(OUT_OF_STOCK)` là quyết định trên snapshot và có thể đổi khi tồn kho thay đổi, nhưng hệ thống vẫn cần **chính sách cụ thể** chứ không vòng lặp vô hạn chờ hàng.

## 16. Kiểm thử lõi thuần không cần mock framework

Hàm `decide(Facts)` chỉ nhận giá trị, nên test trực tiếp được:

~~~java
// Đặt trong cùng lớp CheckoutRefactorDemo,
// hoặc điều chỉnh quyền truy cập cho test.

Request request = new Request("req-1", "C-1", "SKU-1", 2);

Facts facts = new Facts(
        request,
        new ProductSnapshot("SKU-1", 10_000L, 5, 7),
        new CustomerSnapshot("C-1", true),
        new PricingSnapshot(2_000L)
);

Decision first = decide(facts);
Decision second = decide(facts);

assert first.equals(second);
assert first instanceof Approved;

Plan plan = ((Approved) first).plan();
assert plan.amountCents() == 22_000L;
assert plan.quantity() == 2;
assert plan.expectedStockVersion() == 7L;
~~~

Hai quyết định bằng nhau theo **nội dung record**. Sự bằng nhau không cần đúng cùng tham chiếu object.

Những kiểm thử quan trọng:

| Input snapshot | Decision mong đợi |
| --- | --- |
| Số lượng `2`, tồn `5`, giá `10000`, phí `2000` | `Approved`, tổng `22000` |
| Số lượng `0` hoặc âm | `Rejected(INVALID_QUANTITY)` |
| Mã SKU trong request khác snapshot | `Rejected(CONTEXT_MISMATCH)` |
| Khách không active | `Rejected(INACTIVE_CUSTOMER)` |
| Số lượng lớn hơn tồn kho | `Rejected(OUT_OF_STOCK)` |
| Phép nhân hoặc cộng vượt `long` | `Rejected(AMOUNT_OVERFLOW)` |

Với JUnit, có thể dùng các assertion tương ứng thay vì keyword `assert`, vì Java assertions cần được bật bằng cờ `-ea` khi chạy.

### Property-based testing

Các tính chất có thể kiểm tra trên nhiều đầu vào được sinh tự động:

- Nếu `Approved(plan)`, `plan.quantity > 0` và không vượt `available` của snapshot.
- Nếu `Approved`, tổng tiền không âm với snapshot giá/phí không âm và phép tính không tràn.
- Lõi không thay đổi input record hoặc các giá trị lồng bên trong.
- Hai lần gọi với cùng giá trị `Facts` cho kết quả tương đương.
- Một `requestId` khác không làm thay đổi **công thức tính tiền** nếu các tham số giá và số lượng giống nhau.

Lõi thuần giúp kiểm thử nhiều trường hợp mà không phải thiết lập database, SMTP hay network.

## 17. Kiểm thử orchestrator với fake ports

Khi kiểm thử lớp điều phối, câu hỏi không còn chỉ là công thức có đúng không, mà là **các port được gọi khi nào, với dữ liệu nào**.

Một fake có thể đếm số lần commit:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger commits = new AtomicInteger();

FactsReader reader = request -> new Facts(
        request,
        new ProductSnapshot(request.sku(), 100L, 0, 3),
        new CustomerSnapshot(request.customerId(), true),
        new PricingSnapshot(0L)
);

TransactionPort fake = plan -> {
    commits.incrementAndGet();
    return new CommitResult(
            CommitStatus.COMMITTED,
            plan.amountCents()
    );
};

CheckoutService service = new CheckoutService(reader, fake);

ServiceResult result = service.execute(
        new Request("req-2", "C-1", "SKU-1", 2)
);

assert result.status().startsWith("REJECTED:");
assert commits.get() == 0;
~~~

Đây là kiểm thử cho đường **từ chối không được gọi bước ghi**. Fake chỉ hoạt động trong bộ nhớ và không thay thế kiểm thử tích hợp của transaction thật.

Các tình huống nên bổ sung:

- Với `Approved`, gọi commit **một lần trong một lời gọi execute** (trừ khi policy retry có chủ đích).
- Truyền đúng `requestId`, `expectedStockVersion`, `quantity` và `amountCents` vào port.
- Với `STOCK_CHANGED`, trả conflict hoặc chạy retry theo policy.
- Với `ALREADY_COMMITTED`, trả **receipt đã lưu**, không lấy tiền từ `Plan` mới.
- Khi `FactsReader` thất bại, không được gọi transaction.
- Khi commit ném exception, response hoặc luồng lỗi phải phản ánh chính sách hạ tầng, không biến thành `Rejected(OUT_OF_STOCK)`.

**Mock/fake không chứng minh tính nguyên tử.** Cần test thật với database để xác minh unique key, rollback, optimistic version, trường hợp mất kết nối và outbox.

## 18. Test đồng thời và thất bại một phần

Những lỗi nguy hiểm thường chỉ xuất hiện khi nhiều yêu cầu cùng xử lý hoặc một bước I/O thất bại.

Các kịch bản tích hợp quan trọng:

~~~text
Kịch bản A: hai checkout cùng snapshot stock.version = 7
  -> chỉ những giao dịch phù hợp điều kiện ghi có thể commit
  -> không bao giờ có tồn kho âm do race

Kịch bản B: commit thành công nhưng HTTP response bị mất
  -> retry cùng requestId phải trả kết quả đã lưu
  -> không giảm kho lần thứ hai

Kịch bản C: ghi đơn hàng thành công nhưng ghi outbox lỗi
  -> nếu ở cùng transaction, cả hai thay đổi phải rollback

Kịch bản D: worker gửi email rồi crash trước khi đánh dấu outbox
  -> cơ chế idempotency/deduplication ngăn hoặc xử lý gửi lặp

Kịch bản E: callback báo lỗi hạ tầng
  -> không chuyển nhầm thành từ chối nghiệp vụ
~~~

Đừng chỉ dùng `Thread.sleep` để “tạo race” rồi kết luận hệ thống an toàn. Kiểm thử cạnh tranh cần điều phối điểm bắt đầu, barrier, tài nguyên test thực và xác minh trạng thái cuối.

Lõi thuần giảm đáng kể độ phức tạp của kiểm thử **quy tắc**; nhưng các test đồng thời và transaction là phần không thể lược bỏ nếu ứng dụng thật sự có thay đổi trạng thái.

## 19. Chuyển đổi từng bước từ một service cũ

Không cần refactor toàn bộ class trong một lần. Một quy trình an toàn hơn:

1. **Vẽ lại luồng hiện tại.** Ghi thứ tự đọc/ghi, các nguồn tác dụng phụ, ngoại lệ, retry và phụ thuộc trạng thái ẩn.
2. **Bổ sung characterization tests.** Ghi nhận hành vi quan trọng của code cũ, kể cả lỗi và các trường hợp biên trước khi di chuyển logic.
3. **Trích xuất những hàm thuần nhỏ nhất.** Bắt đầu với tính tiền, kiểm tra giới hạn, định dạng nội dung và chọn mã lý do.
4. **Tạo kiểu dữ liệu snapshot.** Đưa giá, quyền, thời gian, tồn kho và chính sách vào dữ liệu truyền tường minh.
5. **Gom quyết định vào một hàm/domain service.** Trả `Decision` thay vì tự ghi.
6. **Tạo các port hạ tầng cần thiết.** Đưa truy vấn và ghi vào adapter cụ thể, giữ constructor injection cho orchestrator.
7. **Xác định transaction boundary.** Đừng chuyển `save` và `reserve` sang hai port độc lập nếu nghiệp vụ yêu cầu chúng nguyên tử.
8. **Tách email/notification ra sau commit.** Nếu cần tin cậy, thêm outbox và idempotency.
9. **So sánh hành vi trước/sau.** Chạy test theo các tình huống có cùng input và kiểm tra khác biệt được chấp nhận.
10. **Theo dõi hiệu năng và lỗi.** Tách nhiều lượt đọc có thể tạo thêm latency; tối ưu snapshot reader hoặc transaction theo số liệu đo được.

Ví dụ bước nhỏ trước khi có cả mô hình:

~~~java
// Hàm thuần được trích xuất từ service cũ.
static long subtotalCents(long unitPriceCents, int quantity) {
    if (unitPriceCents < 0 || quantity <= 0) {
        throw new IllegalArgumentException("Đầu vào sai miền");
    }
    return Math.multiplyExact(unitPriceCents, (long) quantity);
}
~~~

Việc trích xuất nhỏ này đã giúp test công thức mà không cần database. Khi nghiệp vụ phức tạp hơn, mới đáng thêm `Facts`, `Decision` và một `Plan` tường minh.

## 20. Hạn chế trừu tượng hóa quá mức

Mô hình functional core / imperative shell thường có lợi, nhưng cũng có chi phí:

| Đánh đổi | Lợi ích | Nguy cơ nếu áp dụng máy móc |
| --- | --- | --- |
| Nhiều giá trị snapshot/record | Tách phụ thuộc ẩn, test dễ | Quá nhiều DTO chỉ để chuyển qua các lớp |
| Sealed `Decision` | Rõ các trường hợp từ chối | Phức tạp nếu chỉ có một kết quả rất đơn giản |
| Ports/interfaces | Giữ hạ tầng ngoài lõi | Nhiều interface vô ích, khó điều hướng |
| Plan trước khi commit | Dễ suy luận, audit, test | Plan bị stale nếu không kiểm tra lại khi ghi |
| Transaction/outbox | Giảm lỗi một phần và gửi sai | Thêm bảng, worker, retry, vận hành |
| Immutability | Giảm mutation và race trong lõi | Sao chép dữ liệu lớn không cần thiết có thể tốn tài nguyên |
| Không đọc I/O trong lõi | Logic có tính xác định | Orchestrator phải tổ chức các lượt đọc có thể nhiều |
| Chuyển lỗi thành dữ liệu | Hợp đồng rõ hơn | Trừu tượng `Result` quá tổng quát có thể khó đọc |

**Một phương thức thuần rất nhỏ** không cần bọc trong mười interface. Trái lại, một quy trình thanh toán có tiền thật cần **transaction, kiểm soát retry và dấu vết vận hành**, dù lớp vẫn ít dòng.

Chọn độ phức tạp theo rủi ro nghiệp vụ, khả năng thay đổi của quy tắc và độ khó khi kiểm thử.

## 21. Ranh giới quan sát và logging

Logging thường bị quên khi liệt kê tác dụng phụ:

~~~java
static Decision decide(Facts facts) {
    logger.info("Đang tính đơn hàng"); // Phụ thuộc I/O/quan sát.
    // ...
}
~~~

Nếu mục tiêu là lõi thuần, cách trên làm nó phụ thuộc vào logger. Có thể chọn:

- Bộ phối hợp log **khi nhận yêu cầu**, **khi có Decision**, **khi commit** và **khi nhận lỗi**.
- Lõi trả `Decision` có mã lý do, dữ liệu đánh giá cần thiết hoặc một danh sách sự kiện miền **như dữ liệu**, nếu đúng nhu cầu.
- Adapter quyết định format, nơi ghi log, correlation ID, sampling và lọc dữ liệu nhạy cảm.

**Không đưa mọi dữ liệu cá nhân vào Plan chỉ để tiện log**. Khi thiết kế sự kiện và audit, cần cân nhắc tối thiểu hóa dữ liệu và quy tắc quyền truy cập.

Sự khác biệt quan trọng:

~~~text
Pure domain event:
  OrderApproved(requestId, amount)   <-- dữ liệu

Effect:
  eventBus.publish(event)            <-- I/O

Functional core có thể quyết định sự kiện nào cần có;
imperative shell chịu trách nhiệm truyền/lưu/phát nó.
~~~

Một event được tạo ra từ dữ liệu không tự có nghĩa nó đã được gửi. Nếu thiết kế yêu cầu event chỉ được phát sau commit, hãy dùng một cơ chế lưu/dispatch đáp ứng đúng thứ tự.

## 22. Tác vụ bất đồng bộ và hủy

Khi service chuyển sang `CompletableFuture` hoặc reactive pipeline, cách chia vẫn giữ nguyên:

~~~text
Async I/O fetch snapshots
          |
          v
     Facts (values)
          |
          v
     decide(Facts)     <-- thuần
          |
          v
Async transactional commit / event dispatch
~~~

`CompletableFuture` có thể giúp phối hợp các nguồn đọc độc lập. Tuy vậy:

- Việc gọi `supplyAsync` hoặc một API I/O thường có thể khởi chạy công việc ngay, không phải mô tả lười.
- Nếu hai nguồn đọc phải nhất quán cùng transaction/snapshot, **không được tự ý song song hóa** rồi giả định chúng nhất quán.
- `thenApply` và `thenCompose` không tự biến callback có I/O thành thuần.
- Hủy future không đảm bảo mọi network request hoặc ghi database đã khởi chạy được hoàn nguyên.
- Khi commit có kết quả không chắc do timeout, cần truy vấn idempotency/durable state thay vì tự động thử lại không điều kiện.

Đừng để logic miền vừa gọi thread pool vừa kiểm tra điều kiện nghiệp vụ. Dùng hàm thuần để xử lý giá trị mà pipeline async đã cung cấp.

## 23. Dấu hiệu đã tách đúng ranh giới

Một kết quả refactor tốt thường có những đặc điểm:

- **Lõi tính toán không cần kết nối database, HTTP client hay đồng hồ thật** để chạy test.
- Những dữ liệu ảnh hưởng quyết định đều đi qua tham số hoặc một snapshot tường minh.
- `Decision` mô tả rõ thành công/từ chối, không giấu bằng `null` hoặc exception chung.
- Orchestrator xác định **khi nào đọc và khi nào ghi**, không chứa lại công thức nghiệp vụ.
- Phần ghi quan trọng có một **ranh giới transaction** được triển khai, không chỉ đặt tên.
- Lỗi nhập liệu, từ chối nghiệp vụ, conflict và lỗi hạ tầng được phân biệt.
- Với thao tác gửi thông báo, kế hoạch nhất quán/outbox và khả năng retry được tài liệu hóa.
- Test lõi đơn giản và nhanh; test hạ tầng tập trung vào concurrency, resource lifetime và lỗi một phần.
- Các object snapshot được bảo vệ khỏi mutation không mong muốn.
- Không có thêm abstraction nếu chỉ làm mã khó đọc hơn.

## 24. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
| --- | --- |
| “Đưa code vào static method là đã thuần.” | Static method vẫn có thể đọc DB, đồng hồ hoặc sửa global state. |
| “Inject repository làm mọi method của service thuần.” | DI chỉ đổi cách nhận phụ thuộc; gọi repository vẫn có I/O. |
| “Lõi thuần có thể tự lấy giá mới nhất.” | Nếu tự đọc giá ngoài, nó không còn thuần; hãy truyền snapshot giá. |
| “Record tự bảo đảm bất biến sâu.” | Field record là final, phần tử mutable lồng bên trong vẫn có thể đổi. |
| “Approved nghĩa là chắc chắn đã giữ được hàng.” | Chỉ là quyết định trên snapshot; commit có thể gặp conflict. |
| “Đặt tên commitAtomically là có transaction.” | Adapter phải thực thi transaction thật. |
| “Plan là một lệnh được phép ghi vô điều kiện.” | Điều kiện động và quyền truy cập có thể đổi sau khi tính. |
| “Outbox bảo đảm email đúng một lần trong mọi trường hợp.” | Worker vẫn có thể gửi trùng; cần idempotency/deduplication. |
| “Retry luôn chỉ cần gọi lại bước ghi.” | Khi snapshot đổi phải tính lại; khi commit chưa rõ kết quả cần tra trạng thái theo key. |
| “Optional.empty bao quát mọi lỗi I/O.” | Vắng mặt không mang lý do thất bại. |
| “Lõi có Result là tự động không lỗi runtime.” | Các lỗi runtime, tài nguyên và ngoại lệ không mô hình hóa vẫn có thể xảy ra. |
| “Bộ phối hợp không được có một dòng if nào.” | Nó vẫn cần điều phối nhánh, retry, lỗi và transaction boundary. |
| “Chỉ cần unit test core là đủ cho hệ thống.” | Concurrency, rollback, outbox và I/O cần test tích hợp. |
| “Phân tách nhiều lớp luôn cải thiện thiết kế.” | Abstraction phải trả được chi phí qua khả năng hiểu, test và bảo trì. |

## 25. Bài tập vận dụng

**Bài 1 — phân loại hiệu ứng.** Cho một phương thức checkout vừa gọi `repository.load`, `Clock.instant`, tính `price * quantity`, ghi đơn và gửi email. Hãy phân loại các bước thuần/không thuần và chỉ ra nên đưa bước nào vào core.

**Bài 2 — trích xuất hàm thuần.** Viết `subtotalCents(long price, int quantity)` bảo đảm đầu vào hợp lệ và phát hiện tràn số. Kiểm thử với `price=10000`, `quantity=3`, `quantity=0` và một giá rất lớn.

**Bài 3 — snapshot.** Thiết kế `Facts` chứa số lượng, giá, tồn kho, trạng thái khách và thời điểm đánh giá. Vì sao truyền `Instant now` giúp phần kiểm tra quá hạn thuần hơn tự gọi `Instant.now()`?

**Bài 4 — decision.** Tạo một kiểu tổng `Decision = Approved(Plan) | Rejected(Reason)`. Liệt kê ít nhất bốn lý do từ chối khác nhau cần thể hiện ở miền checkout.

**Bài 5 — không sửa input.** Với hai input record cùng giá trị, hãy chứng minh `decide` trả hai Decision bằng nhau theo nội dung. Vì sao `==` không phải phép so sánh thích hợp giữa hai record được tạo khác lần?

**Bài 6 — thiết kế port.** Phân biệt `FactsReader` và `TransactionPort` trong ví dụ. Vì sao inject port không khiến `CheckoutService.execute` thuần?

**Bài 7 — optimistic locking.** Hai yêu cầu đều đọc `available=4, version=7` rồi muốn đặt `3` sản phẩm. Viết điều kiện `UPDATE` cần thiết để không chấp nhận cả hai đơn khi chỉ còn bốn sản phẩm.

**Bài 8 — lỗi một phần.** Một service giảm kho rồi gửi email và cuối cùng lưu đơn hàng. Nêu các trạng thái không nhất quán có thể xảy ra nếu từng bước thất bại. Hãy thiết kế lại với transaction và outbox.

**Bài 9 — idempotency.** Client gửi `requestId=req-101`, server đã commit nhưng phản hồi bị mất. Client retry. Tại sao phải trả receipt đã lưu thay vì tính lại tiền từ giá hiện tại?

**Bài 10 — conflict.** Khi adapter trả `STOCK_CHANGED`, nên thử lại trực tiếp Plan cũ hay tải snapshot và quyết định mới? Khi nào nên dừng retry?

**Bài 11 — kiểm thử.** Tạo fake `TransactionPort` tăng bộ đếm. Xác minh khi `decide` trả `Rejected`, số lần gọi commit bằng `0`. Vì sao test fake chưa chứng minh tính nguyên tử?

**Bài 12 — record và bất biến.** Một `record OrderSnapshot(List<Line> lines)` giữ nguyên tham chiếu List do người gọi đưa vào. Rủi ro gì xảy ra nếu người gọi sửa List sau khi snapshot được tạo? Đề xuất bản sao phòng vệ và giải thích giới hạn shallow copy.

**Bài 13 — thời gian và chính sách giá.** Phương thức tính giảm giá phụ thuộc múi giờ và thời gian hết hạn. Hãy thiết kế chữ ký nhận `Instant evaluatedAt` và `ZoneId` hoặc policy snapshot đủ rõ, thay vì đọc đồng hồ và cấu hình ẩn.

**Bài 14 — async.** Một workflow đọc tồn kho và tình trạng khách bằng hai tác vụ bất đồng bộ, rồi gọi `decide`. Khi nào có thể chạy song song hai phép đọc, và khi nào cần snapshot/transaction nhất quán?

**Bài 15 — không overengineer.** Một ứng dụng nhỏ chỉ có hàm `doublePrice(price)` không I/O và không nhiều quy tắc. Có cần interface `PricePolicyPort`, `DecisionInterpreter` và `EffectRunner` không? Nêu tiêu chí quyết định.

**Gợi ý đối chiếu:** Bài 1: đọc DB, đồng hồ, ghi và email là hiệu ứng; tính tiền và kiểm tra trên snapshot có thể thuần. Bài 2: `Math.multiplyExact` và guard hợp đồng miền. Bài 3: clock được lấy bên ngoài core, `decide` nhận giá trị. Bài 4: `INVALID_QUANTITY`, `INACTIVE_CUSTOMER`, `OUT_OF_STOCK`, `AMOUNT_OVERFLOW` hoặc `CONTEXT_MISMATCH`. Bài 5: record dùng `equals` theo nội dung field; `==` so tham chiếu. Bài 6: port được inject nhưng khi gọi I/O vẫn có hiệu ứng. Bài 7: `WHERE version=:expected AND available>=:quantity` trong transaction. Bài 8: cùng transaction lưu stock+order+outbox, worker gửi email sau commit. Bài 9: key là định danh kết quả ghi, không phải yêu cầu tính giá mới. Bài 10: tải lại và quyết định lại, giới hạn retry. Bài 11: fake kiểm tra luồng điều phối; DB transaction cần kiểm thử tích hợp. Bài 12: `List.copyOf` và bảo vệ phần tử mutable nếu cần. Bài 13: input policy/time/zone tường minh. Bài 14: song song nếu các nguồn độc lập và không yêu cầu một snapshot xuyên nguồn; nếu cần nhất quán phải có cơ chế đọc nhất quán. Bài 15: giữ phép tính thuần đơn giản; thêm abstraction khi thật sự có trách nhiệm hạ tầng/rủi ro thay đổi.

---

**Ghi nhớ:** Tách một lớp dịch vụ có nhiều tác dụng phụ không đơn thuần là chia phương thức lớn thành nhiều phương thức nhỏ. Cần **làm rõ dữ liệu đầu vào**, để **lõi tính toán thuần** trả một `Decision` hoặc `Plan` kiểm thử được, và để **bộ phối hợp hướng đối tượng** thực hiện đọc, ghi, retry và xử lý lỗi ở đúng ranh giới. Java `record`, `sealed interface`, port/interface, constructor injection và hàm thuần có thể kết hợp rất tốt. Nhưng **quyết định đúng trên snapshot chưa phải là ghi thành công**: transaction, optimistic locking, idempotency, outbox, tài nguyên và lỗi bất đồng bộ vẫn cần giải pháp hạ tầng có hợp đồng rõ ràng.
