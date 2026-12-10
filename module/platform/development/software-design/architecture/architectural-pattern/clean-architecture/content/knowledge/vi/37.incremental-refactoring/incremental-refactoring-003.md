# Chọn một use case đại diện và xác định phạm vi chuyển đổi nhỏ có thể hoàn tất

Tái cấu trúc một hệ thống hiện hữu theo Clean Architecture nên bắt đầu bằng một luồng nghiệp vụ cụ thể, có thể kiểm thử và triển khai độc lập. Một use case đại diện giúp nhóm kiểm chứng cách đặt boundary, port, adapter và composition root trên mã thật. Phạm vi đủ nhỏ để hoàn tất trong một vòng thay đổi, nhưng đủ thực tế để phát hiện vấn đề về dữ liệu, giao dịch, lỗi và tích hợp.

Mục tiêu của lần chuyển đổi đầu tiên là tạo được một lát cắt dọc (vertical slice): từ điểm nhận yêu cầu, qua use case và domain, đến adapter lưu trữ hoặc dịch vụ ngoài. Khi lát cắt này hoạt động, nhóm có mẫu triển khai có thể áp dụng cho use case tiếp theo.

## 1. Chọn use case có giá trị và rủi ro kiểm soát được

Không nhất thiết chọn chức năng lớn nhất hoặc dễ nhất. Hãy chọn một luồng có ý nghĩa với người dùng, được gọi đủ thường xuyên để kiểm chứng kiến trúc, nhưng có thể cô lập khỏi những phần chưa sẵn sàng chuyển đổi.

| Tiêu chí | Câu hỏi khi đánh giá |
| --- | --- |
| Giá trị nghiệp vụ | Luồng này có tác động rõ tới người dùng hoặc hoạt động kinh doanh không? |
| Mức độ đại diện | Nó có chứa một quy tắc nghiệp vụ, một truy vấn và một boundary hạ tầng điển hình không? |
| Phạm vi phụ thuộc | Có thể xác định các bảng, dịch vụ, message và caller liên quan không? |
| Khả năng kiểm thử | Có thể tái tạo đầu vào, kết quả và hiệu ứng phụ bằng test không? |
| Rủi ro vận hành | Có thể chuyển một caller hoặc một nhóm traffic mà không gây ghi dữ liệu hai lần không? |
| Khả năng hoàn tất | Nhóm có thể hoàn thành, quan sát và rollback trong một vòng phát hành không? |

Một use case phù hợp thường có một kết quả nghiệp vụ rõ, ít caller, một aggregate hoặc một nhóm dữ liệu nhỏ, và các hiệu ứng phụ đã biết. Tránh bắt đầu bằng luồng thanh toán nhiều bước, batch lớn hoặc quy trình liên quan nhiều bounded context nếu nhóm chưa có cách kiểm soát tính nhất quán và retry.

Ví dụ, trong hệ thống quản lý đơn hàng cũ, có thể chọn `ApproveOrder`: tải đơn, kiểm tra hạn mức tín dụng, chuyển trạng thái và lưu lại. Luồng này có quy tắc nghiệp vụ, một repository và một cổng kiểm tra tín dụng, nhưng không buộc phải di chuyển toàn bộ module đơn hàng.

## 2. Vẽ luồng hiện tại trước khi sửa mã

Theo dõi một yêu cầu thực tế từ đầu vào tới nơi dữ liệu được lưu. Ghi lại caller, nhánh điều kiện, truy vấn, transaction, event, log và lỗi có thể xảy ra. Không suy luận hành vi chỉ từ tên method; hãy đọc caller và kiểm tra đường chạy hiện tại.

```mermaid
flowchart LR
    A[Legacy HTTP Controller] --> B[Legacy OrderService]
    B --> C[OrderDao]
    B --> D[CreditClient]
    B --> E[Database update]
    B --> F[Audit log]
```

Lập danh sách các hợp đồng cần giữ nguyên trong lần chuyển đổi đầu:

- Đường dẫn, request/response và mã HTTP mà caller đang dùng.
- Quy tắc trạng thái, điều kiện từ chối và nội dung lỗi quan trọng.
- Bản ghi được đọc/ghi, transaction và ràng buộc database.
- Lời gọi dịch vụ ngoài, message hoặc sự kiện được phát ra.
- Quyền truy cập, log kiểm toán và các metric đang được vận hành theo dõi.

Danh sách này là đường cơ sở để viết characterization test. Nếu có hành vi cũ chưa rõ hoặc có vẻ sai, ghi nhận và quyết định riêng; đừng âm thầm thay đổi nghiệp vụ trong cùng một lần chuyển kiến trúc.

## 3. Khoanh phạm vi nhỏ và tiêu chí hoàn tất

Với `ApproveOrder`, một phạm vi có thể hoàn tất là:

**Bao gồm:**

- Một inbound operation `ApproveOrder` và một caller hiện có.
- Quy tắc kiểm tra trạng thái của đơn trong domain.
- Port `OrderRepository` và `CreditPolicyPort`.
- Adapter bọc DAO và client tín dụng hiện tại.
- Test cho kết quả thành công, từ chối và không tìm thấy đơn.

**Để lại cho lần sau:**

- Các use case tạo, sửa, hủy và tìm kiếm đơn hàng.
- Thiết kế lại schema hoặc chuyển toàn bộ ORM.
- Thay API công khai hoặc đổi định dạng response.
- Di chuyển toàn bộ audit pipeline, message broker hoặc các module khác.

Viết tiêu chí hoàn tất trước khi bắt đầu. Ví dụ: caller cũ vẫn nhận cùng hợp đồng; use case chạy bằng unit test không cần framework; adapter đọc/ghi đúng database hiện tại; rule kiến trúc xác nhận domain/application không phụ thuộc hạ tầng; metric và log cho phép so sánh hành vi trước/sau; có cách chuyển caller về implementation cũ nếu phát hiện lỗi trước khi phát sinh hiệu ứng không thể đảo ngược.

Phạm vi nhỏ không có nghĩa bỏ qua giao dịch hoặc bảo mật. Nếu luồng có ghi nhiều nơi, phải xác định rõ transaction boundary và cách xử lý lỗi trước khi chuyển traffic.

## 4. Tạo use case và port trước, giữ adapter hiện tại

Không cần thay database hoặc HTTP client ngay. Hãy bọc chúng sau các port mà use case sở hữu. Ví dụ dưới đây mô tả phần lõi của `ApproveOrder`:

```java
import java.math.BigDecimal;
import java.util.Optional;

record OrderId(String value) {}
record CustomerId(String value) {}
record Money(BigDecimal amount) {}
record ApproveOrderCommand(OrderId orderId) {}
record ApprovalResult(OrderId orderId, String status) {}

enum OrderStatus { DRAFT, APPROVED }

final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final Money total;
    private OrderStatus status;

    Order(OrderId id, CustomerId customerId, Money total, OrderStatus status) {
        this.id = id;
        this.customerId = customerId;
        this.total = total;
        this.status = status;
    }

    void approve() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Chỉ đơn DRAFT mới được duyệt");
        }
        status = OrderStatus.APPROVED;
    }

    OrderId id() { return id; }
    CustomerId customerId() { return customerId; }
    Money total() { return total; }
    OrderStatus status() { return status; }
}

interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

interface CreditPolicyPort {
    boolean canApprove(CustomerId customerId, Money total);
}

interface ApproveOrderUseCase {
    ApprovalResult execute(ApproveOrderCommand command);
}

final class CreditLimitExceeded extends RuntimeException {}

final class ApproveOrderService implements ApproveOrderUseCase {
    private final OrderRepository orders;
    private final CreditPolicyPort creditPolicy;

    ApproveOrderService(OrderRepository orders, CreditPolicyPort creditPolicy) {
        this.orders = orders;
        this.creditPolicy = creditPolicy;
    }

    public ApprovalResult execute(ApproveOrderCommand command) {
        Order order = orders.findById(command.orderId()).orElseThrow();
        if (!creditPolicy.canApprove(order.customerId(), order.total())) {
            throw new CreditLimitExceeded();
        }
        order.approve();
        orders.save(order);
        return new ApprovalResult(order.id(), order.status().name());
    }
}
```

Domain `Order` bảo vệ quy tắc trạng thái; use case điều phối repository và chính sách tín dụng qua port. Mã lõi không cần biết DAO cũ, HTTP client, Spring hoặc tên bảng. Nếu kiểm tra tín dụng là quy tắc nội bộ thay vì dịch vụ ngoài, implementation của `CreditPolicyPort` có thể dùng domain service; vị trí port vẫn phản ánh nhu cầu của use case.

Adapter hiện tại có thể được bọc bằng lớp ánh xạ:

```java
final class LegacyOrderRepositoryAdapter implements OrderRepository {
    private final LegacyOrderDao dao;

    LegacyOrderRepositoryAdapter(LegacyOrderDao dao) { this.dao = dao; }

    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(dao.load(id.value()))
            .map(row -> new Order(
                new OrderId(row.id()),
                new CustomerId(row.customerId()),
                new Money(row.total()),
                OrderStatus.valueOf(row.status())
            ));
    }

    public void save(Order order) {
        dao.updateStatus(order.id().value(), order.status().name());
    }
}
```

Adapter giúp giữ nguyên cách truy cập dữ liệu cũ trong khi tạo boundary mới. Nếu DAO cũ đồng thời thực hiện audit hoặc transaction, cần tách rõ trách nhiệm hoặc giữ chúng trong adapter/decorator cho đến khi có test xác nhận hành vi tương đương.

## 5. Bảo vệ hành vi bằng các lớp kiểm thử

### Characterization test cho luồng cũ

Trước khi chuyển caller, ghi lại các trường hợp quan trọng qua API hoặc service hiện tại: đơn DRAFT đủ hạn mức được duyệt; đơn vượt hạn mức bị từ chối; đơn đã duyệt không được duyệt lần nữa; đơn không tồn tại trả lỗi theo hợp đồng. Những test này ghi nhận hành vi quan sát được, không khẳng định mọi hành vi cũ đều là thiết kế đúng.

### Unit test cho use case mới

Dùng fake port để kiểm tra chính sách và hiệu ứng phụ mà không cần database hoặc framework:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class ApproveOrderServiceTest {
    static class FakeOrders implements OrderRepository {
        Order order;
        int saves;

        public Optional<Order> findById(OrderId id) { return Optional.ofNullable(order); }
        public void save(Order order) { this.order = order; saves++; }
    }

    static class FakeCreditPolicy implements CreditPolicyPort {
        boolean allowed;
        int calls;

        public boolean canApprove(CustomerId customerId, Money total) {
            calls++;
            return allowed;
        }
    }

    @Test
    void approves_draft_order_when_credit_policy_allows() {
        var orders = new FakeOrders();
        orders.order = new Order(
            new OrderId("order-1"), new CustomerId("customer-1"),
            new Money(new BigDecimal("100.00")), OrderStatus.DRAFT
        );
        var credit = new FakeCreditPolicy();
        credit.allowed = true;
        var useCase = new ApproveOrderService(orders, credit);

        var result = useCase.execute(new ApproveOrderCommand(orders.order.id()));

        assertEquals("APPROVED", result.status());
        assertEquals(OrderStatus.APPROVED, orders.order.status());
        assertEquals(1, orders.saves);
        assertEquals(1, credit.calls);
    }

    @Test
    void rejected_credit_does_not_save_order() {
        var orders = new FakeOrders();
        orders.order = new Order(
            new OrderId("order-2"), new CustomerId("customer-2"),
            new Money(new BigDecimal("900.00")), OrderStatus.DRAFT
        );
        var credit = new FakeCreditPolicy();
        credit.allowed = false;
        var useCase = new ApproveOrderService(orders, credit);

        assertThrows(CreditLimitExceeded.class,
            () -> useCase.execute(new ApproveOrderCommand(orders.order.id())));

        assertEquals(OrderStatus.DRAFT, orders.order.status());
        assertEquals(0, orders.saves);
    }
}
```

### Integration test cho adapter

Kiểm tra `LegacyOrderRepositoryAdapter` với database kiểm thử cùng hệ quản trị hoặc cấu hình tương thích production. Xác nhận mapping trạng thái, số tiền, customer ID, update status và transaction. Nếu adapter gọi dịch vụ tín dụng thật hoặc sandbox, kiểm thử contract/adapter riêng để xác nhận timeout, mã lỗi và chuyển đổi response.

### Architecture test

Dùng ArchUnit để bảo đảm domain/application không phụ thuộc package legacy hoặc framework. Chạy rule trên toàn bộ bytecode thuộc phạm vi, tránh chỉ quét một module nhỏ khiến dependency ngược không được phát hiện.

## 6. Chuyển một caller và quan sát kết quả

Sau khi test mới và adapter test đạt, chuyển đúng một entry point sang use case mới. Composition root tạo `ApproveOrderService`, `LegacyOrderRepositoryAdapter` và `CreditPolicyAdapter`; controller chỉ ánh xạ request sang command và output sang response.

Nếu cần triển khai theo giai đoạn, dùng cấu hình hoặc feature flag ở inbound adapter để chọn một implementation cho mỗi request. Không gọi cả luồng cũ và mới song song nếu cả hai có thể ghi trạng thái, gửi event hoặc gọi dịch vụ ngoài. Với thao tác không thể lặp an toàn, không tự động fallback sang luồng cũ sau khi luồng mới đã tạo side effect; hãy dùng idempotency key hoặc cơ chế đối soát rõ ràng.

Theo dõi tỷ lệ thành công, lỗi nghiệp vụ, lỗi hạ tầng, latency, số lần gọi adapter và kết quả đối chiếu dữ liệu. So sánh với baseline trước chuyển đổi. Nếu có sai khác, dừng mở rộng traffic và xử lý nguyên nhân trước khi chuyển use case tiếp theo.

## 7. Tiêu chí hoàn tất một lát cắt

- Một use case và một caller đã chuyển sang luồng mới.
- Hợp đồng bên ngoài và các quy tắc nghiệp vụ đã thống nhất với characterization tests.
- Domain/use case chạy độc lập bằng unit test và fake port.
- Adapter được kiểm thử với dữ liệu và công nghệ phù hợp môi trường thực tế.
- Dependency Rule được kiểm tra tự động.
- Transaction, side effect, retry và idempotency đã được xác định.
- Có metric/log để quan sát và phương án dừng hoặc rollback an toàn.
- Mã cũ không còn được caller chuyển đổi sử dụng; có thể xóa sau khi xác nhận không còn consumer khác.

Sau khi hoàn tất, ghi lại điều đã học: boundary nào ổn định, adapter nào còn gắn với legacy, test nào thiếu và bước tiếp theo có thể tái sử dụng. Lặp lại theo từng use case giúp chuyển đổi kiến trúc có kiểm soát, giữ hệ thống hoạt động trong suốt quá trình thay đổi và tránh biến một lần tái cấu trúc thành dự án thay mới toàn bộ.
