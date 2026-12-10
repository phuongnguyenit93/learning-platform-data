# Điều phối luồng dài bằng process manager hoặc saga khi có nhiều bước độc lập

Một đơn hàng có thể cần giữ tồn kho, xác nhận thanh toán, tạo vận đơn và gửi thông báo. Mỗi bước thường thuộc một dịch vụ hoặc một transaction riêng; không thể giữ một database transaction mở xuyên suốt nhiều hệ thống. Nếu bước giao vận thất bại sau khi đã giữ hàng và authorize thanh toán, hệ thống phải biết đang ở đâu, cần làm gì tiếp theo và cách xử lý phần đã hoàn tất.

**Saga** chia quy trình dài thành các local transaction. Mỗi bước commit độc lập và phát kết quả; nếu quy trình không thể tiếp tục, hệ thống chạy các hành động bù trừ phù hợp. **Process Manager** lưu trạng thái tiến trình và quyết định bước tiếp theo khi nhận command/event. Một Process Manager có thể điều phối một saga theo kiểu orchestration.

Trong Clean Architecture, Domain và Application định nghĩa chính sách, contract và quy tắc điều phối; adapter giao tiếp với message broker, database và dịch vụ ngoài. Bài thuộc chương **Sự kiện và luồng dài** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`, hướng tới tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule. Trọng tâm là **“Điều phối luồng dài bằng process manager hoặc saga khi có nhiều bước độc lập”**.

Ví dụ dùng quy trình Checkout gồm tồn kho, thanh toán và giao vận. Cùng nguyên tắc áp dụng cho onboarding, cấp khoản vay, xử lý hồ sơ hoặc provisioning tài nguyên.

## 1. Vì sao không dùng một transaction xuyên nhiều dịch vụ?

Giả sử Checkout gồm ba bước:

1. Giữ số lượng hàng trong kho.
2. Authorize khoản thanh toán.
3. Tạo yêu cầu giao hàng.

Nếu gọi ba hệ thống trong một transaction dài, connection và lock có thể bị giữ trong lúc chờ mạng; một dịch vụ không thể rollback transaction của dịch vụ khác; timeout khiến caller không biết bước bên kia đã commit hay chưa.

Saga dùng **nhiều transaction cục bộ**. Mỗi dịch vụ commit dữ liệu của mình rồi phát event hoặc trả kết quả. Tiến trình có trạng thái bền vững để có thể tiếp tục sau restart.

~~~mermaid
flowchart TD
    START["Order submitted"] --> RESERVE["Reserve inventory"]
    RESERVE -->|Reserved| PAY["Authorize payment"]
    RESERVE -->|Rejected| CANCEL["Reject order"]
    PAY -->|Authorized| SHIP["Create shipment"]
    PAY -->|Declined| RELEASE["Release inventory"]
    SHIP -->|Created| DONE["Order confirmed"]
    SHIP -->|Failed| VOID["Void payment authorization"]
    VOID --> RELEASE2["Release inventory"]
    RELEASE2 --> CANCELLED["Order cancelled"]
~~~

Đây là ví dụ orchestration: một Process Manager biết thứ tự các bước và phản ứng với kết quả. Các service vẫn sở hữu transaction và dữ liệu riêng của mình.

## 2. Phân biệt Saga, Process Manager và choreography

| Cách tiếp cận | Ai quyết định bước tiếp theo? | Phù hợp khi |
| --- | --- | --- |
| Saga orchestration | Process Manager/Orchestrator | Có thứ tự rõ, cần quan sát tiến trình và xử lý bù trừ tập trung |
| Saga choreography | Các service phản ứng với event của nhau | Luồng ngắn, ít nhánh và ít phụ thuộc thứ tự |
| Process Manager tổng quát | Một tiến trình lưu state và điều phối command/event | Quy trình sống lâu, timeout, chờ người dùng hoặc nhiều nhánh |

Process Manager là thành phần điều phối; Saga là cách tổ chức các bước local transaction và compensation. Có thể dùng Process Manager để thực thi Saga.

Trong choreography, Order Service phát `OrderPlaced`; Inventory nghe và phát `InventoryReserved`; Payment nghe và phát `PaymentAuthorized`; Shipping nghe và phát `ShipmentCreated`. Cách này giảm trung tâm điều phối nhưng khi có nhiều nhánh, retry và compensation, luồng nghiệp vụ khó quan sát hơn.

Không chọn choreography chỉ để tránh viết orchestrator. Khi cần biết “đơn hàng đang chờ bước nào, đã thử mấy lần, bù trừ nào còn pending”, một Process Manager thường làm trạng thái minh bạch hơn.

## 3. Định nghĩa state machine trước khi viết handler

Đừng điều phối bằng một chuỗi callback không có trạng thái bền vững. Hãy định nghĩa các trạng thái và sự kiện hợp lệ.

Ví dụ trạng thái:

- `PENDING`: đã nhận yêu cầu, chưa giữ hàng.
- `INVENTORY_RESERVED`: đã giữ hàng.
- `PAYMENT_AUTHORIZED`: đã authorize thanh toán.
- `SHIPMENT_CREATED`: đã tạo vận đơn.
- `COMPLETED`: tiến trình hoàn tất.
- `COMPENSATING`: đang thực hiện bù trừ.
- `CANCELLED`: đã hủy và bù trừ hoàn tất.
- `MANUAL_REVIEW`: không thể tự động khôi phục an toàn.

| Trạng thái hiện tại | Kết quả nhận được | Hành động tiếp theo | Trạng thái mới |
| --- | --- | --- | --- |
| PENDING | InventoryReserved | Authorize payment | INVENTORY_RESERVED |
| PENDING | InventoryRejected | Từ chối đơn | CANCELLED |
| INVENTORY_RESERVED | PaymentAuthorized | Create shipment | PAYMENT_AUTHORIZED |
| INVENTORY_RESERVED | PaymentDeclined | Release inventory | COMPENSATING |
| PAYMENT_AUTHORIZED | ShipmentCreated | Xác nhận đơn | COMPLETED |
| PAYMENT_AUTHORIZED | ShipmentFailed | Void authorization | COMPENSATING |
| COMPENSATING | CompensationSucceeded | Tiếp tục bước bù trừ còn lại | CANCELLED khi xong |
| COMPENSATING | CompensationFailed | Retry hoặc chuyển xử lý | MANUAL_REVIEW khi hết khả năng tự động |

Trạng thái tiến trình phải lưu được sau mỗi chuyển đổi quan trọng. Khi ứng dụng restart, handler đọc lại state và tiếp tục; không phụ thuộc vào biến trong bộ nhớ của process.

## 4. Compensation là hành động nghiệp vụ mới, không phải rollback

Rollback của database chỉ hoàn tác thay đổi trong cùng transaction. Compensation là một command mới để đưa hệ thống về trạng thái chấp nhận được sau khi các bước trước đã commit.

| Bước đã thành công | Compensation có thể có |
| --- | --- |
| Reserve inventory | Release reservation |
| Authorize payment | Void authorization |
| Capture payment | Refund payment, có thể bất đồng bộ |
| Create shipment | Cancel shipment nếu hãng vận chuyển cho phép |
| Send email | Không thể thu hồi email; có thể gửi thông báo đính chính |

Compensation không nhất thiết khôi phục trạng thái vật lý ban đầu. Refund có thể mất thời gian, có phí hoặc cần kiểm tra thủ công. Email đã gửi không thể rollback. Vì vậy, hãy mô hình hóa compensation như một phần của nghiệp vụ, có trạng thái và kết quả riêng.

Thường bù trừ theo thứ tự ngược với các bước đã hoàn tất: nếu shipment thất bại sau payment authorization và inventory reservation, void authorization trước rồi release inventory. Nếu void thất bại, không được đánh dấu đơn là đã hủy hoàn toàn.

## 5. Port và model phía trong

Application định nghĩa command cho Process Manager và các capability mà nó cần. Các type không mang broker topic, SDK hoặc HTTP request.

~~~java
// application/workflow/OrderWorkflowState.java
package com.acme.learning.application.workflow;

public enum OrderWorkflowState {
    PENDING,
    INVENTORY_RESERVED,
    PAYMENT_AUTHORIZED,
    SHIPMENT_CREATED,
    COMPENSATING,
    COMPLETED,
    CANCELLED,
    MANUAL_REVIEW
}
~~~

~~~java
// application/workflow/OrderProcess.java
package com.acme.learning.application.workflow;

public record OrderProcess(
        String processId,
        String orderId,
        OrderWorkflowState state,
        String reservationId,
        String authorizationId,
        String shipmentId,
        String failureCode,
        int version) {}
~~~

~~~java
// application/port/out/OrderProcessRepository.java
package com.acme.learning.application.port.out;

import com.acme.learning.application.workflow.OrderProcess;
import java.util.Optional;

public interface OrderProcessRepository {
    Optional<OrderProcess> findById(String processId);
    void save(OrderProcess process); // initialization/test support; transitions use the atomic port below
}
~~~

~~~java
// application/workflow/WorkflowCommand.java
package com.acme.learning.application.workflow;

public sealed interface WorkflowCommand
        permits WorkflowCommand.AuthorizePayment,
                WorkflowCommand.CreateShipment,
                WorkflowCommand.ReleaseInventory,
                WorkflowCommand.VoidAuthorization {
    record AuthorizePayment(String orderId, String processId)
            implements WorkflowCommand {}
    record CreateShipment(String orderId, String processId)
            implements WorkflowCommand {}
    record ReleaseInventory(String reservationId, String processId)
            implements WorkflowCommand {}
    record VoidAuthorization(String authorizationId, String processId)
            implements WorkflowCommand {}
}
~~~

~~~java
// application/port/out/OrderProcessTransitionPort.java
package com.acme.learning.application.port.out;

import com.acme.learning.application.workflow.OrderProcess;
import com.acme.learning.application.workflow.WorkflowCommand;

public interface OrderProcessTransitionPort {
    // Atomically compare the previous version, persist the new state,
    // and append its durable outbox command; conflict publishes nothing.
    void saveAndEnqueue(OrderProcess process, WorkflowCommand command);
}
~~~

WorkflowCommand mô tả ý định. Adapter ghi outbox rồi publisher gửi message, gọi HTTP hoặc gọi service nội bộ. Process Manager không biết broker cụ thể hoặc endpoint provider. Hợp đồng saveAndEnqueue yêu cầu dùng version trước đó (version mới trừ một) làm điều kiện compare-and-set; nếu conflict thì không ghi state mới và không append outbox. State và outbox record được commit trong cùng transaction cục bộ.

Trong hệ thống thực, mỗi command nên mang process ID, correlation ID, causation ID và idempotency key ổn định để theo dõi và chống xử lý trùng.

## 6. Process Manager điều phối theo event

Handler nhận event, tải tiến trình, kiểm tra trạng thái hiện tại, quyết định command tiếp theo và lưu trạng thái mới.

~~~java
// application/workflow/OrderProcessManager.java
package com.acme.learning.application.workflow;

import com.acme.learning.application.port.out.*;

public final class OrderProcessManager {
    private final OrderProcessRepository processes;
    private final OrderProcessTransitionPort transitions;

    public OrderProcessManager(
            OrderProcessRepository processes,
            OrderProcessTransitionPort transitions) {
        this.processes = processes;
        this.transitions = transitions;
    }

    public void onInventoryReserved(
            String processId, String reservationId) {
        OrderProcess current = processes.findById(processId)
                .orElseThrow();

        if (current.state() != OrderWorkflowState.PENDING) {
            return; // duplicate hoặc event không còn phù hợp
        }

        OrderProcess next = new OrderProcess(
                current.processId(), current.orderId(),
                OrderWorkflowState.INVENTORY_RESERVED,
                reservationId, null, null, null, current.version() + 1);

        transitions.saveAndEnqueue(next,
                new WorkflowCommand.AuthorizePayment(current.orderId(), processId));
    }

    public void onPaymentAuthorized(
            String processId, String authorizationId) {
        OrderProcess current = processes.findById(processId)
                .orElseThrow();

        if (current.state() != OrderWorkflowState.INVENTORY_RESERVED) {
            return;
        }

        OrderProcess next = new OrderProcess(
                current.processId(), current.orderId(),
                OrderWorkflowState.PAYMENT_AUTHORIZED,
                current.reservationId(), authorizationId,
                null, null, current.version() + 1);

        transitions.saveAndEnqueue(next,
                new WorkflowCommand.CreateShipment(current.orderId(), processId));
    }

    public void onPaymentDeclined(String processId, String reason) {
        OrderProcess current = processes.findById(processId).orElseThrow();
        if (current.state() != OrderWorkflowState.INVENTORY_RESERVED) return;

        OrderProcess next = new OrderProcess(
                current.processId(), current.orderId(),
                OrderWorkflowState.COMPENSATING, current.reservationId(),
                null, null, reason, current.version() + 1);
        transitions.saveAndEnqueue(next,
                new WorkflowCommand.ReleaseInventory(current.reservationId(), processId));
    }
}
~~~

Đoạn code minh họa chuyển đổi thành công và nhánh payment decline. Handler cho shipment failure sẽ enqueue lệnh void; sau khi void thành công, handler tiếp theo enqueue release inventory. Trong implementation thực, adapter của OrderProcessTransitionPort lưu state và outbox command trong **cùng transaction cục bộ**. Publisher có thể gửi lại message nếu crash; consumer cần dedupe.

Không nên lưu state rồi gọi broker trực tiếp bằng hai thao tác không liên kết.

## 7. Outbox, inbox và idempotency

Message broker thường giao message theo kiểu at-least-once: cùng một message có thể đến nhiều lần. Mạng có thể đứt sau khi consumer commit nhưng trước khi ACK. Vì vậy, handler phải chịu được duplicate.

**Outbox:** trong một transaction database, cập nhật state và ghi một bản ghi outbox. Publisher riêng đọc outbox và gửi message; sau khi gửi thành công, đánh dấu đã phát. Nếu publisher crash, message chưa phát vẫn còn để gửi lại.

**Inbox/deduplication:** consumer lưu message ID đã xử lý cùng với thay đổi nghiệp vụ trong một transaction. Nếu nhận lại ID đó, không chạy side effect lần nữa.

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(150) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Idempotency key cho command gửi tới dịch vụ ngoài cũng cần ổn định theo một bước của tiến trình, ví dụ process ID cộng với tên bước authorize-payment. Không tạo key mới mỗi lần retry; nếu không, một lần timeout có thể dẫn đến thanh toán trùng.

Outbox bảo đảm thay đổi database và ý định phát message được ghi cùng nhau. Nó không tự tạo exactly-once delivery; consumer vẫn cần idempotency.

## 8. Xử lý timeout, retry và kết quả chưa xác định

Không phải timeout nào cũng có nghĩa bước thất bại. Nếu Payment Provider nhận authorization nhưng response bị mất, Process Manager không thể biết thanh toán đã được authorize hay chưa.

| Tình huống | Cách xử lý |
| --- | --- |
| Lỗi chắc chắn trước khi gửi request | Retry có giới hạn theo backoff |
| Provider trả decline rõ ràng | Bắt đầu compensation theo policy |
| Timeout sau khi có thể đã gửi | Đánh dấu outcome unknown; query/reconcile bằng cùng idempotency key |
| Message bị giao lại | Inbox/deduplication; không chạy side effect lần nữa |
| Dependency rate-limited | Backoff có jitter, tôn trọng retry-after |
| Retry hết số lần | Dead-letter/manual review hoặc compensation theo trạng thái đã biết |

Mỗi bước có thể có deadline riêng và deadline toàn tiến trình. Khi hết hạn, Process Manager chuyển sang timeout state hoặc phát command kiểm tra trạng thái. Không retry vô hạn; retry vô hạn có thể khuếch đại outage và giữ reservation quá lâu.

Nếu kết quả bên ngoài chưa xác định, đừng bù trừ mù quáng. Trước tiên cần truy vấn trạng thái theo reference/idempotency key; nếu không thể xác minh, chuyển `MANUAL_REVIEW`.

## 9. Bảo đảm chuyển trạng thái khi có nhiều event đồng thời

Hai event có thể đến cùng lúc hoặc sai thứ tự. Nếu cả hai đọc cùng version rồi cùng ghi, một chuyển đổi có thể ghi đè chuyển đổi còn lại.

Dùng optimistic concurrency/version:

~~~sql
UPDATE order_processes
SET state = :new_state,
    version = version + 1
WHERE process_id = :process_id
  AND version = :expected_version;
~~~

Nếu số dòng cập nhật là 0, tiến trình đã thay đổi; tải lại state và quyết định xử lý event theo trạng thái mới. Có thể dùng row lock cho một process nếu mức tranh chấp cao, nhưng transaction phải ngắn.

Ngoài version, kiểm tra transition hợp lệ. Ví dụ `ShipmentCreated` không thể làm một tiến trình `CANCELLED` chuyển ngược thành `COMPLETED`. Event đến trễ phải được bỏ qua, lưu để audit hoặc đưa vào reconciliation tùy contract.

## 10. Test Process Manager bằng fake ports

Test Use Case/Process Manager không cần broker thật. Fake repository và command port giúp xác minh state transition, command phát ra và compensation.

~~~java
package com.acme.learning.application.workflow;

import com.acme.learning.application.port.out.OrderProcessRepository;
import com.acme.learning.application.port.out.OrderProcessTransitionPort;
import java.util.ArrayList;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderProcessManagerTest {
    static final class RecordingTransition
            implements OrderProcessTransitionPort {
        private final OrderProcessRepository repository;
        private final List<WorkflowCommand> commands = new ArrayList<>();

        RecordingTransition(OrderProcessRepository repository) {
            this.repository = repository;
        }

        @Override
        public void saveAndEnqueue(OrderProcess process, WorkflowCommand command) {
            repository.save(process); // test fake; production adapter uses one DB transaction
            commands.add(command);
        }
    }

    @Test
    void inventoryReservationTriggersPaymentAuthorization() {
        var repository = new InMemoryOrderProcessRepository();
        var transitions = new RecordingTransition(repository);

        repository.save(new OrderProcess(
                "proc-1", "order-1", OrderWorkflowState.PENDING,
                null, null, null, null, 0));

        var manager = new OrderProcessManager(repository, transitions);
        manager.onInventoryReserved("proc-1", "reservation-1");

        var saved = repository.findById("proc-1").orElseThrow();
        assertEquals(OrderWorkflowState.INVENTORY_RESERVED, saved.state());
        assertEquals("reservation-1", saved.reservationId());
        assertEquals(1, transitions.commands.size());
        assertInstanceOf(WorkflowCommand.AuthorizePayment.class,
                transitions.commands.get(0));
    }

    @Test
    void duplicateInventoryEventDoesNotAuthorizePaymentTwice() {
        var repository = new InMemoryOrderProcessRepository();
        var transitions = new RecordingTransition(repository);
        repository.save(new OrderProcess(
                "proc-1", "order-1", OrderWorkflowState.INVENTORY_RESERVED,
                "reservation-1", null, null, null, 1));

        var manager = new OrderProcessManager(repository, transitions);
        manager.onInventoryReserved("proc-1", "reservation-1");

        assertTrue(transitions.commands.isEmpty());
    }
}
~~~

Test bù trừ khi payment bị từ chối:

~~~java
package com.acme.learning.application.workflow;

import com.acme.learning.application.port.out.OrderProcessRepository;
import com.acme.learning.application.port.out.OrderProcessTransitionPort;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PaymentDeclineCompensationTest {
@Test
void paymentDeclineStartsInventoryCompensation() {
    var repository = new InMemoryOrderProcessRepository();
    repository.save(new OrderProcess(
            "proc-1", "order-1", OrderWorkflowState.INVENTORY_RESERVED,
            "reservation-1", null, null, null, 1));
    var transitions = new OrderProcessManagerTest.RecordingTransition(repository);

    var manager = new OrderProcessManager(repository, transitions);
    manager.onPaymentDeclined("proc-1", "INSUFFICIENT_FUNDS");

    var saved = repository.findById("proc-1").orElseThrow();
    assertEquals(OrderWorkflowState.COMPENSATING, saved.state());
    assertEquals(1, transitions.commands.size());
    assertInstanceOf(WorkflowCommand.ReleaseInventory.class,
            transitions.commands.get(0));
}
}
~~~

Test riêng khi compensation thất bại: tiến trình phải giữ trạng thái chưa hoàn tất hoặc chuyển manual review, không được đánh dấu `CANCELLED`. Fake transition chỉ kiểm tra quyết định điều phối; tính nguyên tử giữa state và outbox phải được kiểm tra bằng integration test.

## 11. Integration test cho outbox, inbox và phục hồi sau restart

Fake port chứng minh quyết định điều phối, nhưng không chứng minh transaction/outbox hoạt động đúng. Cần integration test với database và broker adapter phù hợp:

- Lưu state và outbox trong một transaction; nếu transaction rollback, không có outbox message.
- Commit xong nhưng publisher crash; message vẫn được phát ở lần chạy sau.
- Consumer xử lý message rồi crash trước ACK; message giao lại không tạo side effect lần hai.
- Restart ứng dụng khi process đang `PAYMENT_AUTHORIZED`; handler tiếp tục tạo shipment theo state đã lưu.
- Hai event cùng cập nhật một process; optimistic version ngăn ghi đè.
- Timeout payment không rõ kết quả; reconciliation dùng cùng idempotency key.
- Compensation retry nhiều lần; mỗi bước bù trừ không thực hiện lặp side effect.

Dùng test container hoặc môi trường integration tương đương production khi cần xác minh semantics của database/broker. Không suy ra tính bền vững từ một unit test in-memory.

## 12. Quan sát và vận hành luồng dài

Một tiến trình có thể tồn tại vài giây đến vài ngày. Cần quan sát được:

- process ID, order ID, correlation ID và bước hiện tại.
- Thời điểm bắt đầu, lần cập nhật gần nhất, deadline và số lần retry.
- Command/event gần nhất và message ID.
- Compensation đang chờ hay đã thất bại.
- Lý do chuyển MANUAL_REVIEW.
- Thời gian hoàn thành và tỷ lệ tiến trình bị kẹt.

Log theo từng event với correlation ID; không log token, payment credential hoặc dữ liệu nhạy cảm. Metric nên theo dõi số process ở từng state, tuổi của process lâu nhất, retry rate, compensation failure và dead-letter count.

Cần có job phát hiện tiến trình vượt deadline hoặc ở trạng thái trung gian quá lâu. Job đó không tự ý đánh dấu thành công; nó phát lệnh kiểm tra/reconcile hoặc chuyển manual review theo policy.

## 13. Khi nào dùng choreography, khi nào dùng Process Manager?

Chọn **choreography** khi mỗi service có thể phản ứng độc lập với event, số bước ít, ít nhánh lỗi và không cần một nơi giữ toàn bộ tiến trình.

Chọn **Process Manager/orchestrated Saga** khi:

- Nhiều bước có thứ tự hoặc điều kiện phụ thuộc nhau.
- Có compensation theo thứ tự ngược.
- Có timeout, retry, chờ người dùng hoặc nhiều kết quả chưa xác định.
- Cần theo dõi trạng thái và can thiệp vận hành.
- Cần thay đổi quy trình mà không rải logic điều phối qua nhiều consumer.

Tránh tạo một Process Manager khổng lồ sở hữu mọi policy của các bounded context. Mỗi service vẫn giữ Domain và dữ liệu của mình; orchestrator chỉ điều phối các capability công khai, không truy cập trực tiếp database nội bộ của service khác.

## 14. Anti-pattern cần tránh

| Anti-pattern | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Giữ DB transaction mở qua nhiều HTTP calls | Lock lâu, timeout, khó rollback | Local transaction theo từng bước |
| Xem compensation là rollback tự động | Không thể đảo ngược side effect | Mô hình hóa command bù trừ riêng |
| Chỉ giữ state trong memory | Restart làm mất tiến trình | Persist process state |
| Gửi message sau commit không có outbox | State đã đổi nhưng message mất | Transactional outbox |
| Consumer không dedupe | Duplicate event tạo side effect lặp | Inbox/idempotency |
| Retry timeout bằng key mới | Tạo giao dịch trùng | Stable idempotency key và reconcile |
| Event đến trễ làm state lùi | Quy trình hoàn tất sai | Version và transition guard |
| Đánh dấu CANCELLED khi compensation lỗi | Che dữ liệu chưa được khôi phục | COMPENSATING/MANUAL_REVIEW |
| Orchestrator đọc DB service khác | Vi phạm boundary | Gọi port/API/event công khai |
| Choreography quá nhiều nhánh | Khó hiểu luồng tổng thể | Process Manager có state machine |

## 15. Checklist review

- [ ] Mỗi bước là local transaction có ranh giới rõ.
- [ ] Process Manager lưu state bền vững và có version.
- [ ] Transition hợp lệ được định nghĩa trước; event sai thứ tự được xử lý rõ.
- [ ] Mỗi command có correlation, causation và idempotency identity phù hợp.
- [ ] Outbox ghi cùng transaction với process state.
- [ ] Consumer có inbox/deduplication.
- [ ] Compensation là hành động nghiệp vụ riêng, có retry và trạng thái.
- [ ] Timeout phân biệt lỗi trước gửi với outcome chưa xác định.
- [ ] Không retry lệnh ghi không an toàn hoặc dùng key mới.
- [ ] Compensation failure không bị đánh dấu thành công.
- [ ] Có unit tests cho success, rejection, duplicate, timeout và compensation.
- [ ] Có integration tests cho outbox/inbox, restart và concurrency.
- [ ] Có deadline, dead-letter/manual review và metric phát hiện process bị kẹt.
- [ ] Domain/Application không phụ thuộc broker, HTTP client hoặc framework cụ thể.

## 16. Tổng kết

Khi một Use Case trải qua nhiều transaction độc lập, **Saga chia quy trình thành các bước có thể phục hồi; Process Manager lưu state và điều phối bước kế tiếp**.

- Mỗi service commit dữ liệu của mình; không giữ transaction phân tán kéo dài.
- Compensation là hành động nghiệp vụ mới, không phải rollback kỳ diệu.
- Outbox/inbox và idempotency xử lý việc phát/giao message lặp hoặc bị gián đoạn.
- Timeout có thể để lại outcome chưa xác định; cần query/reconciliation trước khi bù trừ.
- Version và transition guard bảo vệ state khi event đến đồng thời hoặc sai thứ tự.
- Contract/unit tests kiểm tra quyết định điều phối; integration tests kiểm tra độ bền của database, broker và phục hồi sau restart.

Câu hỏi review cuối cùng: **“Nếu dịch vụ thanh toán timeout sau khi đã nhận lệnh, rồi ứng dụng restart và event giao lại hai lần, Process Manager có xác định được trạng thái, tránh authorize trùng và chỉ chạy compensation khi biết chắc cần chạy hay không?”** Thiết kế tốt phải trả lời được bằng state bền vững, idempotency, reconciliation và test có thể lặp lại.
