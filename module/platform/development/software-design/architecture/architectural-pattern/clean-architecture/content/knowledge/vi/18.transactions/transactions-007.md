# Thiết kế rollback và tránh coi tác động lên dịch vụ ngoài là có thể rollback cục bộ

## 1. Rollback có giới hạn ở đâu?

Trong Clean Architecture, use case điều phối một mục tiêu nghiệp vụ; database adapter, payment gateway, email provider và các dịch vụ khác là những chi tiết ở vòng ngoài. Khi một bước thất bại, hệ thống cần xác định **thay đổi nào thực sự có thể rollback**, thay đổi nào đã được hệ thống khác chấp nhận, và hành động nghiệp vụ nào cần thực hiện để đưa quy trình về một trạng thái an toàn.

Một database transaction có thể rollback những thay đổi **chưa commit trong chính transaction đó**. Nó không thể tự thu hồi email đã gửi, hoàn tác một khoản tiền đã capture tại payment provider, xóa một reservation đã được service khác xác nhận hoặc làm một message đã được consumer xử lý biến mất.

Vì vậy, một quy trình nghiệp vụ đi qua nhiều hệ thống không thể được thiết kế với giả định rằng:

~~~text
BEGIN
  cập nhật database
  gọi payment API
  gửi email
  nếu có lỗi thì ROLLBACK tất cả
~~~

Lệnh `ROLLBACK` chỉ có ý nghĩa đối với transaction resource tham gia cùng transaction manager. Các tác động bên ngoài cần **retry, idempotency, compensation, reconciliation hoặc một workflow có trạng thái trung gian**. Compensation là hành động nghiệp vụ mới, không phải phép quay ngược thời gian của hệ thống bên ngoài.

Bài học thuộc chương **Giao dịch** của Clean Architecture, tập trung vào cách thiết kế rollback và phục hồi khi một mục tiêu nghiệp vụ trải qua database cùng các dịch vụ độc lập. Trọng tâm là giữ chính sách trong core, biểu diễn các bước bằng use case và port, còn adapter thực hiện giao tiếp ngoài theo hợp đồng có thể kiểm thử.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt rollback cục bộ, retry, compensation, cancellation và reconciliation.
2. Nhận diện tác động bên ngoài không thể rollback bằng transaction của ứng dụng gọi.
3. Thiết kế saga/state machine cho một quy trình nhiều service có các bước thành công/thất bại.
4. Dùng outbox/inbox và idempotency key để chịu được message trùng, timeout và crash.
5. Chọn forward recovery hay compensation theo loại lỗi và trạng thái thực tế.
6. Kiểm thử các failure window, bao gồm trường hợp dịch vụ ngoài đã thực hiện tác động nhưng caller chưa nhận được kết quả.

## 2. Phân biệt các cách phục hồi

Các từ “rollback”, “undo” và “retry” thường bị dùng lẫn nhau, nhưng chúng mang ý nghĩa khác nhau:

| Cơ chế | Nó làm gì? | Phạm vi và giới hạn |
| --- | --- | --- |
| **Rollback** | Hủy các thay đổi chưa commit trong transaction | Chỉ áp dụng cho tài nguyên tham gia transaction đó |
| **Retry** | Thực hiện lại một bước thất bại hoặc chưa rõ kết quả | An toàn khi bước đó idempotent hoặc có idempotency key; retry mù có thể tạo hiệu ứng trùng |
| **Forward recovery** | Tiếp tục hoàn tất mục tiêu bằng cách thử lại hoặc xử lý bước còn thiếu | Phù hợp khi mục tiêu vẫn hợp lệ và trạng thái có thể được xác minh |
| **Compensation** | Thực hiện một hành động nghiệp vụ để bù lại tác động đã commit | Không nhất thiết đảo ngược chính xác tác động trước; có thể tốn phí hoặc cần thao tác thủ công |
| **Cancellation** | Chuyển quy trình sang trạng thái hủy theo chính sách | Không đồng nghĩa các tác động đã xảy ra đều biến mất |
| **Reconciliation** | Đối chiếu trạng thái giữa các hệ thống khi kết quả chưa rõ hoặc lệch nhau | Cần nguồn sự thật, ID tương quan và quy trình xử lý chênh lệch |

Ví dụ:

- Một câu SQL cập nhật số chỗ và sau đó lỗi trước commit: **rollback** có thể đưa số chỗ về trạng thái cũ.
- Payment provider đã capture tiền nhưng HTTP response bị mất: không thể rollback capture bằng transaction database của Enrollment Service; phải truy vấn trạng thái theo ID hoặc gửi yêu cầu refund nếu nghiệp vụ yêu cầu.
- Email đã gửi: không thể thu hồi email khỏi hộp thư. Có thể gửi email đính chính hoặc thông báo hủy.
- Inventory Service đã reserve chỗ: Enrollment Service có thể yêu cầu **release reservation** như một compensation, nhưng release cũng là một thao tác mới có thể thất bại.

### 2.1. Compensation không phải inverse hoàn hảo

Một số tác động có thao tác đối ứng, nhưng ý nghĩa và hậu quả vẫn khác:

| Tác động đã thực hiện | Hành động bù có thể dùng | Vì sao không phải rollback thật? |
| --- | --- | --- |
| Giữ chỗ tại Inventory | Release reservation | Chỗ có thể đã hết hạn hoặc trạng thái khác đã phát sinh |
| Authorize khoản tiền | Void authorization | Ngân hàng/provider có thể mất thời gian giải phóng khoản giữ |
| Capture khoản tiền | Refund | Có thể có phí, thời gian xử lý và một giao dịch hoàn tiền riêng |
| Gửi email | Gửi thông báo đính chính | Email đầu tiên vẫn tồn tại và có thể đã được đọc |
| Phát message | Phát message bù hoặc event hủy | Consumer có thể đã tạo thêm tác động khác |

**Đừng mô hình hóa compensation như `undo(previousCommand)` một cách máy móc.** Hãy đặt tên theo hành động nghiệp vụ thực tế: `releaseReservation`, `voidAuthorization`, `refundCapturedPayment`, `cancelEnrollment`.

## 3. Tình huống xuyên suốt: ghi danh và thu học phí qua nhiều dịch vụ

Giả sử một nền tảng học tập cần xác nhận ghi danh có thu học phí. Các thành phần được triển khai độc lập:

- **Enrollment Service** sở hữu trạng thái ghi danh và điều phối workflow.
- **Seat/Inventory Service** sở hữu sức chứa và reservation của khóa học.
- **Payment Provider** xử lý authorize, capture, void và refund.
- **Notification Service** gửi email hoặc push notification.

Cam kết nghiệp vụ với người dùng:

> Chỉ hiển thị ghi danh ở trạng thái **đã xác nhận** khi hệ thống đã giữ được chỗ và thanh toán đã được xử lý theo chính sách.

Ta giả định quy trình gồm:

1. Tạo workflow ghi danh ở trạng thái đang xử lý.
2. Giữ chỗ tại Inventory.
3. Authorize khoản tiền.
4. Capture khoản tiền theo chính sách thanh toán.
5. Xác nhận ghi danh trong Enrollment Service.
6. Gửi thông báo sau khi xác nhận đã commit.

Đây là ví dụ có nhiều service, nên mỗi service chỉ có thể rollback **transaction cục bộ của chính nó**. Một bước đã commit tại Inventory hoặc Payment Provider không bị rollback khi Enrollment Service gọi `ROLLBACK`.

### 3.1. Xác định trạng thái mà người dùng có thể quan sát

Không nên chỉ có hai trạng thái `success/failed`. Khi kết quả bên ngoài chưa rõ, workflow phải có cách diễn đạt:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `pending_reservation` | Đang yêu cầu giữ chỗ |
| `pending_authorization` | Đã giữ chỗ, đang xác minh/authorize thanh toán |
| `pending_capture` | Authorization thành công, đang capture |
| `compensating` | Có bước đã thành công cần được bù |
| `needs_reconciliation` | Timeout hoặc sự kiện bất thường khiến chưa biết trạng thái thật |
| `confirmed` | Các điều kiện xác nhận nghiệp vụ đã hoàn tất |
| `cancelled` | Quy trình đã được hủy theo chính sách và các compensation cần thiết đã hoàn tất |

Nếu giao diện hiển thị “thành công” ngay khi request bắt đầu, người dùng có thể tưởng đã có chỗ và đã thanh toán trong khi hệ thống chỉ mới tạo workflow. Hãy dùng trạng thái **đang xử lý** cho đến khi có bằng chứng hoàn tất.

### 3.2. Các invariant của workflow

| Mã | Invariant | Phạm vi bảo vệ |
| --- | --- | --- |
| **W1** | Một operation ID chỉ đại diện cho một yêu cầu ghi danh nghiệp vụ | Enrollment Service và idempotency storage |
| **W2** | Một reservation chỉ được tạo/giải phóng theo đúng reservation ID | Inventory Service |
| **W3** | Một payment operation không capture nhiều lần do retry | Payment Provider/adapter và idempotency key |
| **W4** | Enrollment chỉ chuyển `confirmed` khi có bằng chứng reservation và payment đáp ứng chính sách | Enrollment Service |
| **W5** | Một sự kiện được phát từ service phải có dấu vết bền vững cùng thay đổi local tạo ra nó | Local transaction + outbox |
| **W6** | Event cũ, trùng hoặc đến sai thứ tự không được làm workflow lùi trạng thái tùy tiện | State machine, inbox và version |
| **W7** | Compensation chỉ tác động lên đúng operation/reservation/payment mà workflow sở hữu | ID tương quan, trạng thái và kiểm tra trước khi bù |

Những invariant thuộc từng service cần được bảo vệ bởi service sở hữu dữ liệu đó. Enrollment Service không thể tự sửa bảng Inventory để “khôi phục” sức chứa; nó phải yêu cầu Inventory thực hiện một thao tác hợp lệ.

## 4. Vì sao không thể rollback một dịch vụ ngoài?

Một local transaction có thể bảo vệ nhiều câu lệnh trên cùng transaction resource:

~~~sql
BEGIN;
UPDATE enrollments SET status = 'confirmed' WHERE id = :id;
INSERT INTO outbox(message_id, event_type, payload)
VALUES (:message_id, 'EnrollmentConfirmed', :payload);
COMMIT;
~~~

Nếu câu `INSERT` lỗi trước commit, database có thể rollback cả update và insert. Nhưng khi gọi:

~~~ts
await paymentProvider.capture(paymentId);
await emailProvider.send(receipt);
~~~

hai dịch vụ trên không tự tham gia transaction database của Enrollment Service. Việc caller ném exception sau khi provider đã xử lý không làm provider “quên” thao tác.

### 4.1. Failure window khi gọi dịch vụ ngoài

~~~mermaid
sequenceDiagram
    participant App as Enrollment Service
    participant DB as Enrollment DB
    participant Pay as Payment Provider
    App->>DB: BEGIN + cập nhật trạng thái
    DB-->>App: OK (chưa commit)
    App->>Pay: Capture payment
    Pay-->>App: Capture thành công
    App->>DB: UPDATE/INSERT tiếp theo
    DB--xApp: Lỗi ghi hoặc connection mất
    App->>DB: ROLLBACK
    Note over Pay,DB: Payment đã capture;<br/>DB rollback không hoàn tiền
~~~

Đây là trạng thái **không nhất quán giữa hai hệ thống** nếu không có bước phục hồi. Mở transaction lâu hơn không giải quyết được vấn đề; nó chỉ giữ connection/lock trong lúc chờ mạng và vẫn không tạo được rollback xuyên provider.

### 4.2. Timeout là kết quả chưa rõ, không mặc định là thất bại

Khi client gọi payment API và timeout, có ít nhất ba khả năng:

1. Request chưa đến provider.
2. Provider đã nhận nhưng chưa xử lý.
3. Provider đã capture thành công nhưng response bị mất.

Nếu coi timeout là “capture thất bại” rồi gửi lệnh capture mới bằng ID khác, có thể thu tiền hai lần. Nếu coi timeout là “thành công” rồi xác nhận ghi danh, có thể xác nhận mà chưa thu tiền.

**Kết quả không rõ cần được đối soát**, không được biến thành success/failure tùy ý. Dùng cùng idempotency key để retry khi provider hỗ trợ, hoặc truy vấn trạng thái theo payment operation ID.

## 5. Mô hình hóa workflow như một Saga

**Saga** là chuỗi các transaction cục bộ; mỗi bước commit tại service sở hữu dữ liệu, sau đó phát tín hiệu cho bước kế tiếp. Nếu quy trình không thể tiếp tục, saga có thể thực hiện **compensation** cho các bước đã hoàn thành.

~~~mermaid
flowchart TD
    Start["Yêu cầu ghi danh"]
    Start --> Local["Enrollment local transaction<br/>tạo Pending + outbox ReserveSeat"]
    Local --> Seat{"Inventory reservation"}
    Seat -->|"Rejected"| CancelSeat["Ghi Cancelled"]
    Seat -->|"Reserved"| Auth["Authorize payment"]
    Auth --> AuthResult{"Kết quả rõ?"}
    AuthResult -->|"Declined"| Release["Compensation: Release seat"]
    AuthResult -->|"Unknown/timeout"| Reconcile["Needs reconciliation<br/>query/retry cùng key"]
    AuthResult -->|"Authorized"| Capture["Capture payment"]
    Capture --> CaptureResult{"Kết quả"}
    CaptureResult -->|"Captured"| Confirm["Local transaction:<br/>Confirmed + outbox notification"]
    CaptureResult -->|"Declined rõ ràng"| Void["Void authorization"]
    CaptureResult -->|"Unknown/timeout"| Reconcile
    Void --> Release
    Release --> Cancel["Cancelled khi đã release"]
    Confirm --> Notify["Notification worker gửi sau commit"]
~~~

Trong ví dụ này, Enrollment Service đóng vai trò **saga orchestrator**: nó lưu trạng thái workflow và phát command cho các service. Inventory và Payment vẫn tự quản lý transaction của chúng. Không có transaction database toàn cục bao trùm mọi bước.

### 5.1. Orchestration và choreography

| Cách phối hợp | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| **Orchestration** | Một workflow coordinator theo dõi trạng thái và quyết định bước tiếp theo | Nhiều bước, có timeout/compensation, cần truy vết rõ tiến trình |
| **Choreography** | Service phản ứng với event của nhau, không có coordinator trung tâm | Workflow đơn giản, ít bước và phụ thuộc tương đối lỏng |

Orchestration không có nghĩa coordinator sở hữu dữ liệu của tất cả service. Nó chỉ sở hữu **trạng thái điều phối** và quyết định chuyển bước. Choreography không tự loại bỏ sự phức tạp; khi có nhiều event và nhánh lỗi, luồng điều khiển có thể khó quan sát hơn.

### 5.2. State machine cần chặn event sai thứ tự

Ví dụ event `PaymentCaptured` đến sau `EnrollmentCancelled` có thể là dấu hiệu workflow bị race hoặc provider trả kết quả muộn. Không được đơn giản bỏ qua event vì status hiện tại không còn là `pending_capture`: tiền có thể đã bị capture và cần refund hoặc đối soát.

State machine cần phân biệt:

- Event trùng đã xử lý: không tạo tác động lần hai.
- Event cũ không còn hiệu lực: ghi nhận/đánh dấu stale theo hợp đồng.
- Event muộn mang tác động tài chính đã xảy ra: chuyển sang nhánh phục hồi phù hợp.
- Event không xác định operation hoặc version: quarantine/dead-letter và cảnh báo, không tự suy đoán.

## 6. Compensation theo thứ tự và theo ý nghĩa nghiệp vụ

Khi các bước trước đã commit, một lỗi về sau có thể yêu cầu bù lại. Ví dụ:

| Bước đã thành công | Nếu bước tiếp theo thất bại rõ ràng | Compensation có thể thực hiện |
| --- | --- | --- |
| Reserve seat | Payment authorization bị từ chối | Release seat |
| Authorize payment | Capture bị từ chối vĩnh viễn | Void authorization, sau đó release seat |
| Capture payment | Không thể hoàn tất ghi danh và chính sách yêu cầu hủy | Refund payment, release seat, ghi trạng thái hủy |
| Gửi email xác nhận | Sau đó phát hiện ghi danh phải hủy | Gửi thông báo đính chính/hủy; không thể thu hồi email cũ |

**Thứ tự compensation phụ thuộc vào các ràng buộc nghiệp vụ.** Trong ví dụ, void authorization trước khi release seat giúp tránh giải phóng chỗ trong khi vẫn còn một khoản giữ tiền chưa được xử lý. Nếu payment đã capture, refund có thể cần được xác nhận hoặc đưa vào trạng thái chờ trước khi kết thúc workflow.

Không phải mọi bước đều có compensation. Có những hành động chỉ có thể **ghi nhận và thông báo điều chỉnh**. Ví dụ email đã gửi không có lệnh `undoEmail`.

### 6.1. Compensation có thể thất bại

Nếu yêu cầu release seat timeout, workflow không nên đánh dấu `cancelled` như thể chỗ đã được giải phóng. Nó cần giữ trạng thái `compensating` hoặc `needs_reconciliation`, retry cùng reservation ID, truy vấn Inventory và cảnh báo nếu quá hạn.

Tương tự, refund có thể đang pending hoặc bị từ chối. “Đã gửi yêu cầu refund” khác với “refund đã hoàn tất”. Mỗi compensation nên có:

- ID hành động ổn định.
- Trạng thái yêu cầu và kết quả xác nhận.
- Retry có giới hạn, backoff và dead-letter/manual handling.
- Cách đối soát với nguồn có thẩm quyền.
- Audit trail cho thao tác tự động và thao tác thủ công.

### 6.2. Forward recovery hay compensation?

Không phải mọi lỗi đều cần hủy quy trình:

| Loại lỗi/tình trạng | Hướng xử lý thường phù hợp |
| --- | --- |
| Queue tạm thời không truy cập được | Retry/forward recovery |
| Payment provider timeout, chưa biết capture hay chưa | Reconciliation trước; chưa vội refund/void |
| Payment từ chối rõ ràng trước capture | Compensation release reservation |
| Notification provider tạm thời lỗi | Retry gửi thông báo; không hủy ghi danh đã xác nhận |
| Payment đã capture nhưng local event chưa được xử lý | Retry/reconcile để ghi nhận kết quả; chỉ refund nếu chính sách buộc hủy |
| Reservation hết hạn trước khi payment hoàn tất | Kiểm tra trạng thái thật, có thể void/refund và chuyển sang hủy |

**Forward recovery** giữ mục tiêu ban đầu và tiếp tục khi lỗi có thể khắc phục. **Compensation** thay đổi trạng thái nghiệp vụ theo một mục tiêu mới (hủy, giải phóng, hoàn tiền). Chọn dựa trên trạng thái đã xác minh và chính sách, không dựa trên việc một exception vừa xuất hiện.

## 7. Idempotency là điều kiện để retry an toàn

Một thông điệp có thể được giao nhiều lần. Worker có thể crash sau khi provider đã xử lý nhưng trước khi ghi nhận kết quả. Vì vậy cần thiết kế **at-least-once delivery + idempotent handling**, thay vì giả định mỗi message chỉ đến đúng một lần.

### 7.1. Dùng key ổn định theo operation và step

Ví dụ key:

~~~text
reserve-seat:<operationId>
authorize-payment:<operationId>
capture-payment:<operationId>
void-authorization:<operationId>
refund-payment:<operationId>
release-seat:<operationId>
send-confirmation:<operationId>
~~~

Mỗi key đại diện cho **một ý định nghiệp vụ duy nhất**. Retry cùng bước phải dùng lại key; một lần refund mới hoặc một lần capture mới có ngữ nghĩa khác cần ID riêng theo policy. Không tạo UUID mới ở mỗi retry vì provider sẽ coi đó là lệnh mới.

### 7.2. Idempotency tại provider và tại consumer

Nếu provider hỗ trợ idempotency key, gửi key trong mọi lần retry của cùng operation. Nếu provider không hỗ trợ, adapter cần tìm API truy vấn/đối soát hoặc lưu một operation ID và xử lý kết quả không rõ bằng quy trình an toàn; **không thể tự đảm bảo exactly-once chỉ bằng một bảng local**.

Ở consumer, bảng inbox có thể có unique key `(consumer_name, message_id)`. Consumer kiểm tra và đánh dấu message trong **cùng transaction với thay đổi local**. Như vậy message trùng không tạo thay đổi local lần hai.

### 7.3. Pseudocode xử lý event idempotent

~~~ts
interface InboxTx {
  hasProcessed(messageId: string): Promise<boolean>;
  markProcessed(messageId: string): Promise<void>;
  getWorkflowForUpdate(operationId: string): Promise<Workflow | null>;
  saveWorkflow(workflow: Workflow): Promise<void>;
  appendOutbox(command: OutgoingCommand): Promise<void>;
}

interface InboxUnitOfWork {
  transaction<T>(work: (tx: InboxTx) => Promise<T>): Promise<T>;
}

async function recordSeatReserved(
  uow: InboxUnitOfWork,
  event: SeatReserved,
): Promise<void> {
  await uow.transaction(async tx => {
    if (await tx.hasProcessed(event.messageId)) return;

    const workflow = await tx.getWorkflowForUpdate(event.operationId);
    if (!workflow) {
      // Hệ thống thực tế có thể quarantine event mồ côi để đối soát.
      await tx.markProcessed(event.messageId);
      return;
    }

    if (workflow.status === "reserving_seat") {
      await tx.saveWorkflow({
        ...workflow,
        status: "authorizing_payment",
        reservationId: event.reservationId,
        version: workflow.version + 1,
      });
      await tx.appendOutbox({
        type: "AuthorizePayment",
        operationId: workflow.operationId,
        idempotencyKey: `authorize-payment:${workflow.operationId}`,
      });
    }

    // Inbox và state/outbox cùng commit.
    await tx.markProcessed(event.messageId);
  });
}
~~~

Đây là **pseudocode minh họa**, cần bổ sung nhánh event sai thứ tự, event mồ côi và event muộn theo state machine thực tế. Điểm cốt lõi: ghi trạng thái workflow, ghi command outbox và đánh dấu inbox phải cùng local transaction. Nếu commit thất bại, message có thể được xử lý lại.

## 8. Transactional outbox: lưu ý định trước, gửi sau

Outbox giải quyết failure window giữa **ghi dữ liệu local** và **gửi message**:

~~~text
Local transaction:
  UPDATE workflow SET status = 'pending_reservation'
  INSERT outbox(ReserveSeatRequested)
  COMMIT

Background relay:
  SELECT outbox chưa gửi
  publish ReserveSeatRequested
  đánh dấu đã publish
~~~

Nếu transaction rollback, không có workflow mới và command outbox cũng không tồn tại. Nếu commit thành công nhưng relay chết trước khi publish, outbox vẫn còn để thử lại. Nếu publish thành công nhưng relay chết trước khi đánh dấu, message có thể được publish lần nữa; consumer phải idempotent.

~~~mermaid
sequenceDiagram
    participant UC as Use case
    participant DB as Local DB + Outbox
    participant Relay as Outbox relay
    participant Bus as Message broker
    UC->>DB: BEGIN
    UC->>DB: UPDATE workflow
    UC->>DB: INSERT outbox command
    UC->>DB: COMMIT
    Relay->>DB: Đọc outbox pending
    Relay->>Bus: Publish message
    Bus-->>Relay: Ack
    Relay->>DB: Đánh dấu published
    Note over Relay,Bus: Crash sau publish trước khi mark<br/>có thể tạo message trùng
~~~

**Outbox không tạo exactly-once delivery.** Nó bảo đảm ý định gửi được ghi bền vững cùng thay đổi local. Hệ thống vẫn cần message ID ổn định, consumer inbox/dedup, retry và giám sát backlog.

### 8.1. Outbox không phải nơi thực thi compensation

Outbox chỉ lưu command/event cần gửi. Nó không tự quyết định khi nào phải refund, release seat hay cancel enrollment. **Workflow state machine** quyết định bước kế tiếp; outbox chuyển quyết định đó thành message bền vững để adapter/worker thực hiện.

## 9. Đưa workflow và port vào Clean Architecture

Một cấu trúc có thể dùng:

~~~text
src/
  enrollment/
    domain/
      enrollment-workflow.ts
      workflow-policy.ts
    application/
      start-enrollment.ts
      handle-seat-event.ts
      handle-payment-event.ts
      ports/
        workflow-unit-of-work.ts
        payment-commands.ts
        seat-commands.ts
  adapters/
    persistence/
      sql-workflow-unit-of-work.ts
      sql-outbox.ts
      sql-inbox.ts
    messaging/
      outbox-relay.ts
      seat-event-consumer.ts
      payment-event-consumer.ts
    external/
      payment-provider-adapter.ts
      seat-service-adapter.ts
  bootstrap/
    composition-root.ts
~~~

**Domain** mô tả trạng thái và chuyển trạng thái hợp lệ. **Application** điều phối use case và sở hữu port. **Persistence adapter** triển khai transaction cục bộ, outbox/inbox. **External adapter** chuyển hợp đồng nội bộ thành request của payment/seat provider. **Composition root** lắp tất cả implementation.

### 9.1. Không để domain biết HTTP hoặc SDK provider

Port có thể mô tả năng lực theo ngôn ngữ nghiệp vụ:

~~~ts
export interface PaymentOperations {
  authorize(input: {
    operationId: string;
    amountMinor: string;
    currency: string;
    idempotencyKey: string;
  }): Promise<"authorized" | "declined" | "unknown">;

  capture(input: {
    operationId: string;
    authorizationId: string;
    idempotencyKey: string;
  }): Promise<"captured" | "declined" | "unknown">;

  voidAuthorization(input: {
    authorizationId: string;
    idempotencyKey: string;
  }): Promise<"voided" | "already_voided" | "unknown">;
}

export interface SeatOperations {
  reserve(input: {
    operationId: string;
    courseId: string;
    learnerId: string;
    idempotencyKey: string;
  }): Promise<"reserved" | "unavailable" | "unknown">;

  release(input: {
    reservationId: string;
    idempotencyKey: string;
  }): Promise<"released" | "already_released" | "unknown">;
}
~~~

Đây là **application ports** cho worker/adapter, không nhất thiết phải được gọi trực tiếp từ domain entity. Giá trị `unknown` có chủ ý: timeout hoặc kết quả không thể xác định không được gộp vào `declined`. Adapter chịu trách nhiệm chuyển lỗi mạng, response và status provider sang hợp đồng này.

Nếu nghiệp vụ cần refund sau capture, hãy khai báo riêng `refundCapturedPayment` với amount, currency, capture ID và idempotency key; không đổi tên `voidAuthorization` thành “rollback payment”. Refund có vòng đời và kết quả riêng.

## 10. Worker gọi dịch vụ ngoài ở ngoài local transaction

Một worker đọc command từ outbox rồi gọi provider. Không giữ database transaction trong suốt thời gian chờ mạng:

~~~ts
interface PaymentProvider {
  capture(input: {
    paymentReference: string;
    idempotencyKey: string;
  }): Promise<
    | { kind: "captured"; captureId: string }
    | { kind: "declined"; reasonCode: string }
    | { kind: "unknown" }
  >;
}

interface PaymentResultRecorder {
  recordCaptureResult(input: {
    operationId: string;
    idempotencyKey: string;
    result:
      | { kind: "captured"; captureId: string }
      | { kind: "declined"; reasonCode: string }
      | { kind: "unknown" };
  }): Promise<void>;
}

async function handleCaptureCommand(
  command: {
    operationId: string;
    paymentReference: string;
    idempotencyKey: string;
  },
  provider: PaymentProvider,
  recorder: PaymentResultRecorder,
): Promise<void> {
  // Gọi remote API bên ngoài transaction DB của Enrollment Service.
  const result = await provider.capture({
    paymentReference: command.paymentReference,
    idempotencyKey: command.idempotencyKey,
  });

  // Ghi kết quả và event/command tiếp theo trong local transaction.
  await recorder.recordCaptureResult({
    operationId: command.operationId,
    idempotencyKey: command.idempotencyKey,
    result,
  });
}
~~~

Nếu provider capture thành công nhưng `recordCaptureResult` thất bại, command có thể được xử lý lại. **Cùng idempotency key** giúp provider trả lại kết quả của cùng operation hoặc ngăn capture lần hai nếu provider thực hiện đúng hợp đồng. Nếu provider không hỗ trợ, cần API truy vấn theo reference và quy trình reconciliation trước khi gửi một lệnh mới.

### 10.1. Phân loại kết quả remote

| Kết quả | Ý nghĩa | Phản ứng |
| --- | --- | --- |
| `captured` | Có bằng chứng capture thành công | Ghi kết quả, chuyển workflow theo state machine |
| `declined` | Provider xác nhận không thực hiện capture | Xử lý nhánh từ chối và compensation cần thiết |
| `unknown` | Timeout, response không rõ hoặc provider chưa xác định | Giữ trạng thái chờ, truy vấn/retry cùng key |

Đừng dùng một `catch { return "declined"; }` chung cho mọi exception. Lỗi DNS, timeout, 5xx và business decline có ý nghĩa khác nhau.

## 11. Payment: authorize, capture, void và refund không giống nhau

Thanh toán thường có nhiều bước:

- **Authorize:** provider xác minh và có thể giữ hạn mức/tiền, nhưng chưa nhất thiết chuyển tiền cuối cùng.
- **Capture:** yêu cầu thu khoản đã authorize; tùy phương thức thanh toán có thể là bước ghi nợ thực tế.
- **Void authorization:** hủy khoản authorize chưa capture hoặc hủy phần còn có thể void theo chính sách provider.
- **Refund:** yêu cầu hoàn tiền đã capture; có thể xử lý chậm, có phí và không xóa lịch sử capture.

~~~mermaid
stateDiagram-v2
  [*] --> NotStarted
  NotStarted --> Authorized: authorize thành công
  NotStarted --> Declined: authorize bị từ chối
  Authorized --> Captured: capture thành công
  Authorized --> Voided: void thành công
  Captured --> RefundPending: yêu cầu refund
  RefundPending --> Refunded: provider xác nhận
  RefundPending --> RefundNeedsReview: timeout/từ chối/chưa rõ
  Authorized --> AuthorizationUnknown: kết quả authorize chưa rõ
  Captured --> CaptureNeedsReconciliation: capture response chưa rõ
~~~

Nếu capture thành công nhưng ghi danh không thể hoàn tất theo chính sách, refund là **một giao dịch mới**. Người học có thể thấy khoản tiền đang chờ hoàn, không nên được thông báo rằng tiền đã quay lại tài khoản trước khi provider xác nhận.

### 11.1. Không bù một khoản thanh toán chưa rõ kết quả

Nếu capture timeout, không biết tiền đã được thu hay chưa. Gửi refund ngay có thể thất bại vì chưa có capture; gửi capture lại bằng key mới có thể thu hai lần. Quy trình đúng là:

1. Giữ workflow ở trạng thái `needs_reconciliation` hoặc trạng thái payment tương đương.
2. Truy vấn provider bằng payment/capture reference và idempotency key.
3. Nếu provider xác nhận captured, ghi nhận kết quả rồi tiếp tục hoặc refund theo chính sách.
4. Nếu provider xác nhận chưa capture/declined, thực hiện nhánh từ chối hoặc void authorization.
5. Nếu vẫn chưa xác định sau thời hạn, đưa vào hàng chờ xử lý thủ công/đối soát.

## 12. Email, notification và các tác động không thể thu hồi

Email xác nhận nên được tạo **sau khi trạng thái Enrollment confirmed đã commit**, thường bằng outbox event `EnrollmentConfirmed`. Notification worker có thể retry nếu provider tạm lỗi.

Tuy nhiên:

- Nếu email đã gửi nhưng worker crash trước khi đánh dấu message processed, email có thể được gửi lại.
- Nếu email gửi thành công rồi workflow sau đó phải hủy do một lỗi muộn, email cũ không thể bị thu hồi.
- Có thể gửi email đính chính/hủy và lưu lịch sử, nhưng đó là **thông báo mới**, không phải rollback email.
- Không nên gửi email “đã ghi danh thành công” khi trạng thái còn `pending_capture` hoặc `needs_reconciliation`.

Nếu notification provider hỗ trợ idempotency, dùng notification key ổn định. Nếu không, phải chấp nhận hoặc giảm rủi ro trùng theo thiết kế, chẳng hạn lưu delivery attempt, dùng template/message ID, kiểm tra trạng thái gửi và xây thông báo có thể chịu được gửi lặp.

## 13. Những failure window cần đưa vào thiết kế

| Failure window | Trạng thái có thể xảy ra | Phản ứng an toàn |
| --- | --- | --- |
| Local DB commit thất bại trước khi gửi command | Không có workflow/outbox đã commit | Retry tạo operation theo idempotency key |
| Outbox relay publish thành công rồi crash trước khi đánh dấu | Message có thể được giao lại | Consumer inbox/idempotent handler |
| Inventory reserve thành công nhưng response mất | Chỗ có thể đã giữ | Retry cùng reservation key hoặc query reservation |
| Payment authorize thành công nhưng event chưa được ghi | Authorization có thể tồn tại | Query/retry cùng payment operation ID |
| Payment capture thành công, local DB chưa ghi nhận | Tiền có thể đã capture, workflow còn pending | Reconcile theo provider reference; không capture bằng key mới |
| Compensation release seat timeout | Chưa biết chỗ đã giải phóng chưa | Giữ compensating, retry/query cùng reservation ID |
| Refund được yêu cầu nhưng chưa hoàn tất | Tiền có thể đang refund pending | Không đánh dấu refunded trước khi provider xác nhận |
| Email gửi thành công nhưng ack mất | Email có thể đã được gửi | Retry/dedup nếu hỗ trợ; chấp nhận thông báo đính chính khi cần |
| Event đến trễ sau khi workflow đã đổi trạng thái | Có thể là tác động ngoài đã thực hiện muộn | Kiểm tra operation/version; nhánh late-result và compensation |
| Worker bị dừng nhiều giờ | Outbox/backlog tăng | Alert, retry có giới hạn và quy trình vận hành |

### 13.1. Late success cần được xử lý rõ ràng

Một trường hợp nguy hiểm: Payment capture timeout nên workflow bắt đầu compensation, nhưng sau đó provider gửi `PaymentCaptured` thành công. Nếu handler bỏ qua vì workflow đang `cancelled`, hệ thống có thể giữ tiền mà không có ghi danh; nếu tự xác nhận ghi danh thì có thể dùng reservation đã hết hạn.

Hãy lưu **operation ID, step ID, provider reference và version/state transition**. Khi late success đến:

- Xác minh reservation còn hiệu lực và workflow có thể tiếp tục không.
- Nếu tiếp tục được, thực hiện forward recovery và ghi trạng thái rõ.
- Nếu không thể tiếp tục, tạo refund/compensation tương ứng.
- Nếu kết quả mâu thuẫn hoặc không thể xác minh, chuyển `needs_reconciliation` và phát cảnh báo.

Không để event muộn âm thầm thay đổi state machine.

## 14. Kiểm thử compensation và phục hồi

Unit test với fake có thể xác nhận state machine chọn đúng hành động; integration test cần xác nhận các adapter và dịch vụ thực hiện idempotency/transaction đúng. Không một fake đơn lẻ nào chứng minh provider bên ngoài có exactly-once.

### 14.1. Test chính sách chọn bước tiếp theo

Ví dụ TypeScript thuần:

~~~ts
type WorkflowStatus =
  | "reserving_seat"
  | "authorizing_payment"
  | "capturing_payment"
  | "voiding_authorization"
  | "releasing_seat"
  | "confirmed"
  | "cancelled"
  | "needs_reconciliation";

type WorkflowEvent =
  | { type: "SeatReserved"; reservationId: string }
  | { type: "SeatRejected" }
  | { type: "AuthorizationApproved"; authorizationId: string }
  | { type: "AuthorizationDeclined" }
  | { type: "CaptureSucceeded"; captureId: string }
  | { type: "CaptureDeclined" }
  | { type: "RemoteOutcomeUnknown" }
  | { type: "AuthorizationVoided" }
  | { type: "SeatReleased" };

type WorkflowAction =
  | { type: "AuthorizePayment" }
  | { type: "CapturePayment" }
  | { type: "VoidAuthorization" }
  | { type: "ReleaseSeat" }
  | { type: "PublishEnrollmentConfirmed" }
  | { type: "PublishEnrollmentCancelled" }
  | { type: "ReconcileRemoteOperation" };

type Transition = {
  status: WorkflowStatus;
  actions: readonly WorkflowAction[];
};

function transition(
  current: WorkflowStatus,
  event: WorkflowEvent,
): Transition {
  if (event.type === "RemoteOutcomeUnknown") {
    const remoteStepIsInFlight =
      current === "reserving_seat" ||
      current === "authorizing_payment" ||
      current === "capturing_payment" ||
      current === "voiding_authorization" ||
      current === "releasing_seat";
    if (!remoteStepIsInFlight) {
      throw new Error("UNEXPECTED_UNKNOWN_REMOTE_OUTCOME");
    }
    return {
      status: "needs_reconciliation",
      actions: [{ type: "ReconcileRemoteOperation" }],
    };
  }

  if (current === "reserving_seat" && event.type === "SeatReserved") {
    return {
      status: "authorizing_payment",
      actions: [{ type: "AuthorizePayment" }],
    };
  }
  if (current === "reserving_seat" && event.type === "SeatRejected") {
    return {
      status: "cancelled",
      actions: [{ type: "PublishEnrollmentCancelled" }],
    };
  }
  if (
    current === "authorizing_payment" &&
    event.type === "AuthorizationApproved"
  ) {
    return {
      status: "capturing_payment",
      actions: [{ type: "CapturePayment" }],
    };
  }
  if (
    current === "authorizing_payment" &&
    event.type === "AuthorizationDeclined"
  ) {
    return {
      status: "releasing_seat",
      actions: [{ type: "ReleaseSeat" }],
    };
  }
  if (
    current === "capturing_payment" &&
    event.type === "CaptureSucceeded"
  ) {
    return {
      status: "confirmed",
      actions: [{ type: "PublishEnrollmentConfirmed" }],
    };
  }
  if (
    current === "capturing_payment" &&
    event.type === "CaptureDeclined"
  ) {
    return {
      status: "voiding_authorization",
      actions: [{ type: "VoidAuthorization" }],
    };
  }
  if (
    current === "voiding_authorization" &&
    event.type === "AuthorizationVoided"
  ) {
    return {
      status: "releasing_seat",
      actions: [{ type: "ReleaseSeat" }],
    };
  }
  if (current === "releasing_seat" && event.type === "SeatReleased") {
    return {
      status: "cancelled",
      actions: [{ type: "PublishEnrollmentCancelled" }],
    };
  }

  // Event không hợp lệ với state hiện tại phải được xử lý riêng,
  // không âm thầm ép workflow sang một trạng thái khác.
  throw new Error("INVALID_WORKFLOW_TRANSITION");
}
~~~

Đây là **một lát cắt state machine minh họa**, chưa bao phủ late success, refund sau capture, event trùng hoặc mọi compensation failure. Hệ thống thật cần định nghĩa đầy đủ các transition, version, timeout và nhánh reconciliation.

### 14.2. Unit test state machine

~~~ts
import { describe, expect, it } from "vitest";

describe("workflow compensation decisions", () => {
  it("release seat khi payment authorization bị từ chối", () => {
    expect(transition("authorizing_payment", {
      type: "AuthorizationDeclined",
    })).toEqual({
      status: "releasing_seat",
      actions: [{ type: "ReleaseSeat" }],
    });
  });

  it("void authorization trước khi release seat nếu capture bị từ chối", () => {
    expect(transition("capturing_payment", {
      type: "CaptureDeclined",
    })).toEqual({
      status: "voiding_authorization",
      actions: [{ type: "VoidAuthorization" }],
    });
  });

  it("không giả định timeout là decline", () => {
    expect(transition("capturing_payment", {
      type: "RemoteOutcomeUnknown",
    })).toEqual({
      status: "needs_reconciliation",
      actions: [{ type: "ReconcileRemoteOperation" }],
    });
  });

  it("từ chối event không đúng trạng thái", () => {
    expect(() => transition("confirmed", {
      type: "AuthorizationDeclined",
    })).toThrow("INVALID_WORKFLOW_TRANSITION");
  });
});
~~~

### 14.3. Integration test và failure injection

Với môi trường kiểm thử có database và service giả lập có thể điều khiển lỗi, kiểm tra:

1. DB commit workflow/outbox rồi relay crash trước publish; sau khi khởi động lại, command vẫn được gửi.
2. Inventory đã reserve nhưng response mất; retry cùng key trả cùng reservation, không trừ thêm chỗ.
3. Payment capture thành công nhưng Enrollment DB không ghi được; retry/reconcile không capture lần hai.
4. Payment decline rõ ràng; release seat được yêu cầu và workflow chỉ `cancelled` sau khi có xác nhận release.
5. Void authorization timeout; workflow giữ `compensating/needs_reconciliation`, không giả vờ đã void.
6. Consumer nhận cùng message hai lần; inbox/unique key ngăn xử lý local lặp.
7. PaymentCaptured đến muộn sau nhánh cancel; workflow chuyển vào nhánh refund/reconcile được định nghĩa.
8. Email đã gửi nhưng ack mất; retry không gây thông báo sai trạng thái, và hành vi trùng được quan sát/kiểm soát.

Test cần kiểm tra **trạng thái ở từng service owner**, không chỉ response của API điều phối. Một response 500 không cho biết payment đã capture hay reservation đã được giải phóng.

## 15. Quan sát và vận hành workflow

Một saga có thể tồn tại nhiều phút hoặc nhiều ngày, nên logging một dòng exception là không đủ. Cần lưu và quan sát:

- `operationId`/saga ID xuyên suốt các service.
- ID của reservation, authorization, capture, refund, message và idempotency key.
- State hiện tại, version, thời điểm chuyển trạng thái và service owner.
- Số lần retry, lần lỗi cuối, thời hạn workflow và thời điểm cần reconciliation.
- Outbox/inbox backlog, message dead-letter, compensation pending và refund pending.
- Các thao tác can thiệp thủ công, người thực hiện, lý do và kết quả.

Không ghi thông tin thẻ, secret, access token hoặc dữ liệu cá nhân nhạy cảm vào log. Dùng reference/token do provider cấp thay vì lưu thông tin thanh toán thô.

### 15.1. Khi nào cần can thiệp thủ công?

Đưa workflow vào hàng chờ xử lý khi:

- Provider không thể trả trạng thái cuối sau nhiều lần query.
- Compensation liên tục thất bại hoặc đã quá thời hạn SLA.
- Event mâu thuẫn về operation ID, amount, currency hoặc reservation.
- Refund bị provider từ chối và không có cách tự phục hồi.
- Có dấu hiệu trạng thái tài chính và trạng thái ghi danh không thể tự đối chiếu.

Trạng thái `needs_reconciliation` phải hiển thị được cho vận hành và có quy trình xử lý, không trở thành nơi “để đó” mà không có cảnh báo.

## 16. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách thiết kế tốt hơn |
| --- | --- | --- |
| Gọi payment/email trong DB transaction và nghĩ rollback thu hồi được | Tác động ngoài vẫn tồn tại; transaction giữ lock lâu | Commit local state/outbox, thực hiện remote step sau commit |
| Coi timeout là thất bại chắc chắn | Có thể capture/reserve trùng khi retry | Dùng idempotency key và reconciliation |
| Tạo key mới ở mỗi retry | Provider coi là operation mới | Key ổn định theo operation và step |
| Đánh dấu cancelled ngay khi gửi compensation | Compensation có thể chưa thành công | Chờ xác nhận hoặc để trạng thái compensating |
| Gọi refund để “undo” authorization chưa capture | Sai thao tác thanh toán | Dùng void authorization nếu provider/policy cho phép |
| Coi refund là rollback capture | Tiền có thể về chậm, có phí và trạng thái riêng | Theo dõi refund lifecycle độc lập |
| Bỏ qua event đến trễ | Tiền/reservation có thể đã thay đổi ở service ngoài | State machine xử lý late success và reconciliation |
| Cho worker retry mọi lỗi vô hạn | Tải hệ thống tăng, lặp lỗi vĩnh viễn | Phân loại transient/permanent/unknown, backoff và dead-letter |
| Không có outbox/inbox | DB commit nhưng message mất hoặc message trùng tạo tác động lặp | Transactional outbox, inbox dedup và idempotent handler |
| Cho rằng saga có atomic rollback toàn cục | Kỳ vọng sai với service độc lập | Mỗi bước local transaction; compensation là hành động nghiệp vụ |
| Gửi email trước khi workflow xác nhận | Người dùng nhận thông tin thành công sai | Phát notification sau trạng thái committed phù hợp |
| Không có audit/reconciliation | Khó giải thích chênh lệch tiền và reservation | Lưu operation/reference/version và theo dõi trạng thái |

## 17. Quy trình thiết kế rollback và compensation

Khi một use case gọi nhiều dịch vụ, hãy thực hiện lần lượt:

1. **Viết mục tiêu và trạng thái thành công** mà người dùng được phép quan sát.
2. **Liệt kê từng tác động** và service sở hữu dữ liệu/tài nguyên đó.
3. **Đánh dấu tác động có thể rollback cục bộ, có thể compensation hay không thể thu hồi.**
4. **Xác định failure window** giữa request, provider thực thi, response, local commit và message delivery.
5. **Thiết kế state machine** có trạng thái pending, compensating và needs_reconciliation khi cần.
6. **Định nghĩa idempotency key** ổn định cho mỗi step; consumer cần dedup message.
7. **Dùng outbox/inbox** để không mất ý định gửi và không xử lý local message lặp.
8. **Chọn forward recovery hay compensation** theo kết quả đã xác minh và chính sách nghiệp vụ.
9. **Giữ transaction cục bộ ngắn**, không chờ HTTP/SMTP/payment provider bên trong transaction.
10. **Viết failure-injection và integration tests** cho crash, timeout, duplicate, out-of-order event, compensation failure và late success.
11. **Thiết kế giám sát và thao tác thủ công** cho những trường hợp không thể tự phục hồi.

### Checklist review

- Rollback chỉ được kỳ vọng cho tài nguyên thật sự nằm trong transaction nào?
- Tác động ngoài nào đã có thể commit khi caller nhận timeout?
- Mỗi remote step có operation ID và idempotency key ổn định không?
- Compensation có tên và ý nghĩa nghiệp vụ riêng không?
- Compensation failure/timeout có trạng thái chờ và cách đối soát không?
- Có phân biệt decline rõ ràng với unknown outcome không?
- Outbox được ghi cùng local state và consumer có inbox/idempotency không?
- Event trùng, đến muộn và sai thứ tự được xử lý ra sao?
- Có tránh I/O ngoài trong transaction có khóa không?
- Người dùng chỉ thấy confirmed sau khi các điều kiện cam kết thực sự hoàn tất?
- Có integration test với từng service owner hoặc provider sandbox cho failure window quan trọng?

## 18. Bài tập vận dụng

### Tình huống A — Capture thành công, ghi database thất bại

Payment provider trả capture thành công nhưng Enrollment Service mất kết nối DB trước khi ghi kết quả. Bạn sẽ retry bước nào, dùng key nào và khi nào cần reconciliation?

**Gợi ý:** giữ cùng capture idempotency key; truy vấn provider theo operation/reference; không tạo capture mới bằng key mới; chỉ ghi nhận/tiếp tục sau khi biết kết quả.

### Tình huống B — Payment authorization thành công, capture bị từ chối

Reservation đã được giữ, authorization thành công nhưng capture bị từ chối rõ ràng. Hãy xác định thứ tự compensation và trạng thái workflow trước/sau từng xác nhận.

**Gợi ý:** void authorization, chờ xác nhận, release reservation, chờ xác nhận release rồi mới kết thúc cancelled. Nếu một bước unknown, chuyển reconciliation.

### Tình huống C — Email đã gửi nhưng ghi danh phải hủy

Một email xác nhận đã gửi trước khi phát hiện reservation không còn hiệu lực. Có thể rollback email không? Người dùng cần nhận thông tin gì và hệ thống lưu dấu vết ra sao?

**Gợi ý:** không thể thu hồi; gửi thông báo đính chính/hủy, ghi audit trail và cập nhật trạng thái đúng.

### Tình huống D — Consumer nhận message hai lần

Outbox relay publish thành công nhưng crash trước khi đánh dấu. Broker giao lại message. Những cơ chế nào ngăn giữ chỗ hoặc capture lặp?

**Gợi ý:** message ID, inbox unique constraint, idempotent consumer và provider key ổn định theo operation/step.

### Tình huống E — Hai service có database riêng

Inventory đã reserve, Enrollment DB commit lỗi. Vì sao không thể gọi rollback local để trả chỗ? Thiết kế trạng thái và compensation nào phù hợp?

**Gợi ý:** Inventory sở hữu reservation; gửi release command idempotent, theo dõi trạng thái compensating cho tới khi xác nhận hoặc reconciliation.

## 19. Kết luận

**Rollback chỉ hủy các thay đổi chưa commit trong transaction resource mà nó kiểm soát.** Khi một mục tiêu nghiệp vụ đi qua payment provider, Inventory, message broker hoặc email service, các tác động đã được service ngoài chấp nhận không thể bị `ROLLBACK` cục bộ thu hồi. Hệ thống cần phân biệt retry, forward recovery, compensation, cancellation và reconciliation.

Clean Architecture cho phép mô hình hóa quy trình đó bằng **state machine/domain policy**, **application workflow/saga**, các port theo ngôn ngữ nghiệp vụ và adapter ở vòng ngoài. Transactional outbox/inbox giúp lưu ý định gửi và chống xử lý trùng ở local boundary; idempotency key giúp retry cùng một remote operation; compensation tạo hành động nghiệp vụ bù khi cần. Những cơ chế này không tạo exactly-once hoặc rollback phân tán tự động, nên phải đi kèm theo dõi, xử lý late event và kiểm thử failure window thực tế.

Một thiết kế phục hồi tốt không hứa rằng mọi tác động đều biến mất khi có lỗi. Nó bảo đảm rằng **trạng thái thật được nhận diện, bước tiếp theo có thể lặp an toàn, compensation có thể theo dõi, và người dùng không được thông báo thành công trước khi cam kết nghiệp vụ hoàn tất**.
