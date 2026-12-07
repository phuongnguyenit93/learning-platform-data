# Phân biệt trạng thái nhất quán với hiệu ứng bên ngoài đúng một lần

Trong **dataflow programming**, một event có thể đi qua nhiều operator, cập nhật state, phát output và kích hoạt hành động ở hệ thống khác. Khi process bị crash, mạng timeout hoặc message được giao lại, pipeline phải khôi phục mà không làm state sai lệch hay lặp những hành động nghiệp vụ ngoài ý muốn.

Một checkpoint nhất quán có thể giúp khôi phục state của operator cùng vị trí đã đọc từ nguồn. Nhưng điều đó **không tự bảo đảm một hiệu ứng bên ngoài chỉ xảy ra đúng một lần**. Ví dụ, pipeline có thể phục hồi state chính xác nhưng vẫn gửi hai email, tạo hai lệnh thanh toán hoặc gọi API hai lần nếu side effect đã thành công trước khi process crash mà kết quả chưa được ghi nhận.

Bài học phân biệt hai phạm vi bảo đảm:

- **Exactly-once state processing:** sau phục hồi, trạng thái được duy trì tương đương với việc mỗi input logic được áp dụng đúng một lần trong phạm vi checkpoint/transaction đã định nghĩa.
- **Exactly-once external effect:** hệ thống đích quan sát đúng một tác động nghiệp vụ cho một logical operation, kể cả khi request bị retry, response bị mất hoặc consumer được khởi động lại.

Để đạt hiệu ứng ngoài đúng một lần, cần một giao thức end-to-end như idempotency key, inbox/deduplication, transactional sink, two-phase commit hoặc cơ chế tương đương ở phía hệ thống đích. Cũng cần nói rõ phạm vi và giới hạn của từng cơ chế; một lời hứa exactly-once không có ý nghĩa nếu không xác định nó bao phủ state, output hay side effect nào.

## 1. Hai loại bảo đảm khác nhau

Giả sử một pipeline đọc event đơn hàng, cập nhật tổng doanh thu và gọi dịch vụ thanh toán:

```mermaid
flowchart LR
    S["Order event source"] --> P["Stream processor"]
    P --> ST["Operator state"]
    P --> O["Output / checkpoint"]
    P --> X["Payment API"]
    X --> E["External payment effect"]
```

Checkpoint có thể ghi lại:

- State hiện tại của operator.
- Offset hoặc vị trí đã tiêu thụ từ source.
- Metadata cần để khôi phục một execution snapshot nhất quán.

Nhưng một HTTP request đến Payment API là hành động ở một hệ thống khác. Nếu payment service đã ghi nhận giao dịch nhưng response chưa về, checkpoint của processor không thể tự biết chắc giao dịch đã xảy ra hay chưa.

| Phạm vi | Điều cần bảo đảm | Cơ chế thường dùng |
| --- | --- | --- |
| Operator state | State phục hồi nhất quán với input đã xử lý | Checkpoint, state snapshot, source offset |
| Stream output | Output không bị mất hoặc nhân đôi theo semantics đã chọn | Transactional sink, producer transaction, idempotent output |
| Database effect | Một thay đổi nghiệp vụ được ghi một lần theo logical operation | DB transaction, unique constraint, inbox |
| HTTP/API effect | Retry không tạo thêm tác động nghiệp vụ | Idempotency key và deduplication ở provider |
| Nhiều dịch vụ | Chuỗi bước nghiệp vụ đạt trạng thái cuối hoặc được bù trừ | Outbox/inbox, saga, idempotent commands |

**Exactly-once phải luôn gắn với một ranh giới cụ thể.** Exactly-once trong state backend không đồng nghĩa exactly-once ở database bên ngoài, broker khác, email provider hay cổng thanh toán.

## 2. At-most-once, at-least-once và exactly-once

Ba thuật ngữ mô tả số lần một logical operation có thể được thực hiện hoặc quan sát:

| Semantics | Hành vi | Đánh đổi |
| --- | --- | --- |
| At-most-once | Thực hiện tối đa một lần; có thể không thực hiện lần nào | Tránh lặp nhưng có thể mất tác động |
| At-least-once | Thử lại cho đến khi có xác nhận theo policy; có thể thực hiện nhiều lần | Giảm nguy cơ mất nhưng cần xử lý duplicate |
| Exactly-once effect | Hệ thống đích quan sát một tác động nghiệp vụ cho logical operation | Cần phối hợp identity, deduplication và commit |

### 2.1. At-most-once

Consumer có thể commit offset hoặc đánh dấu event đã xử lý trước khi gọi side effect:

```text
mark event consumed
call external API
```

Nếu process crash sau bước đầu nhưng trước API call, event sẽ không được xử lý lại và side effect bị mất. Cách này tránh retry nhưng không bảo đảm hoàn thành.

### 2.2. At-least-once

Consumer gọi API trước, chỉ ACK/commit offset sau khi nhận được xác nhận:

```text
call external API
receive success
commit offset / ACK
```

Nếu API đã thực hiện side effect nhưng response bị mất hoặc process crash trước commit, event được giao lại và API có thể bị gọi lần nữa. At-least-once thường là lựa chọn an toàn khi không muốn âm thầm mất công việc, nhưng phải có idempotency hoặc deduplication để tránh tác động trùng.

### 2.3. Exactly-once effect

Exactly-once effect không có nghĩa request chỉ được gửi một lần. Request có thể được gửi nhiều lần; hệ thống đích phải nhận ra các lần gửi đó cùng đại diện cho một logical operation và chỉ áp dụng tác động một lần.

Ví dụ:

```text
Request 1: idempotencyKey = capture:order-42:v1
  -> provider commits payment
  -> response lost

Request 2: idempotencyKey = capture:order-42:v1
  -> provider returns original result
  -> no second charge
```

Điều được bảo đảm là **một lần tác động nghiệp vụ**, không phải một lần truyền request trên mạng.

## 3. Vì sao checkpoint không đủ để bảo đảm side effect?

Xét consumer đọc event E1, gọi API bên ngoài, sau đó checkpoint state và offset. Có hai thứ tự đơn giản nhưng đều có khoảng lỗi.

### 3.1. Side effect trước, checkpoint sau

```mermaid
sequenceDiagram
    participant C as Consumer
    participant X as External API
    participant K as Checkpoint store
    C->>X: Execute effect for E1
    X-->>C: Success
    Note over C: Process crashes here
    C->>K: Checkpoint E1 as processed
    Note over C,K: Step is never reached
    C->>C: Restore previous checkpoint
    C->>X: Execute effect for E1 again
```

API đã thực hiện tác động, nhưng checkpoint chưa ghi nhận E1. Khi phục hồi, consumer đọc lại E1 và có thể thực hiện tác động lần thứ hai.

### 3.2. Checkpoint trước, side effect sau

```mermaid
sequenceDiagram
    participant C as Consumer
    participant K as Checkpoint store
    participant X as External API
    C->>K: Commit E1 as processed
    Note over C: Process crashes here
    C->>X: Execute effect for E1
    Note over C,X: Step is never reached
    C->>C: Restore checkpoint after E1
    Note over C: E1 is not replayed
```

Checkpoint đã tiến qua E1 nhưng API chưa được gọi. Khi phục hồi, consumer không đọc lại E1 nên side effect bị mất.

### 3.3. Bản chất của khoảng lỗi

Nếu checkpoint store và external system không tham gia cùng một giao thức commit, không có thứ tự tuần tự đơn giản nào tự loại bỏ cả hai khoảng lỗi. Consumer không thể suy ra chắc chắn trạng thái bên ngoài chỉ từ việc process còn sống hay đã nhận response.

Đặc biệt, timeout là **unknown outcome**: request có thể chưa đến server, đang xử lý, đã commit nhưng response bị mất, hoặc đã bị từ chối. Retry bằng một operation identity mới có thể tạo tác động thứ hai.

## 4. Exactly-once state processing trong stream processor

Một stream processor có thể dùng checkpoint để lưu state và vị trí nguồn đã xử lý theo một snapshot nhất quán. Khi process crash, runtime phục hồi snapshot rồi replay phần input sau vị trí đó.

Một checkpoint nhất quán cần phối hợp:

- Source position/offset.
- State của các operator liên quan.
- Metadata của checkpoint và các channel cần thiết cho mô hình runtime.
- Output commit nếu sink tham gia giao thức exactly-once.

Ví dụ:

```text
Checkpoint 10:
  source offset = 500
  customer-A total = 1200
  customer-B total = 800

Process crashes while reading offset 501..520

Restore checkpoint 10:
  restore state at offset 500
  replay events 501..520
  continue from the recovered position
```

State sau replay có thể tương đương với việc các event từ 501 đến 520 được áp dụng một lần lên state checkpoint 10, miễn là operator logic deterministic hoặc các nguồn nondeterminism được kiểm soát theo semantics runtime.

### 4.1. Consistent cut và checkpoint barrier

Trong runtime hỗ trợ checkpoint barrier, barrier đi qua dataflow graph để xác định một ranh giới snapshot. Với operator có nhiều input, runtime cần bảo đảm state không trộn một phần dữ liệu trước barrier của input này với dữ liệu sau barrier của input khác theo cách phá vỡ nhất quán.

Checkpoint không đơn thuần là serialize vài biến. Nó là snapshot phối hợp giữa trạng thái operator và tiến độ của nguồn.

### 4.2. Điều checkpoint có thể và không thể chứng minh

Checkpoint có thể chứng minh state/offset trong phạm vi runtime đã được lưu theo giao thức. Nó không tự chứng minh:

- HTTP request đã được server thực hiện hay chưa.
- Email đã được gửi đến provider hay mailbox hay chưa.
- Thanh toán đã được capture hay chưa.
- Một file đã được ghi bền vững vào filesystem khác hay chưa.
- Một message đã được xử lý bởi consumer độc lập khác hay chưa.

Đối với các hệ thống ngoài, cần thêm transaction hoặc idempotency ở đúng ranh giới đó.

## 5. Exactly-once output trong broker không bao phủ mọi side effect

Một số stream platform hỗ trợ transaction để phối hợp đọc input, ghi output và commit offset. Trong phạm vi broker/platform đó, output có thể có exactly-once semantics khi dùng đúng producer transaction và consumer isolation.

Ví dụ một transaction có thể:

1. Đọc record từ input topic.
2. Cập nhật state nội bộ.
3. Ghi output record vào topic khác.
4. Commit output records và source offsets trong cùng transaction broker.

Nếu transaction abort, output không được xem là committed và input có thể được xử lý lại.

Tuy nhiên, nếu giữa các bước có gọi HTTP payment API, gửi email hoặc ghi vào một database không tham gia transaction đó, broker transaction không tự rollback side effect ấy. Phạm vi exactly-once chỉ mở rộng đến những resource thực sự tham gia giao thức.

Tương tự, một framework có checkpointing và exactly-once state backend vẫn cần sink connector hỗ trợ transactional commit hoặc idempotent writes để bảo đảm output bên ngoài.

## 6. Idempotency: nền tảng để retry an toàn

Một thao tác là **idempotent** nếu thực hiện nhiều lần với cùng logical input tạo ra cùng trạng thái cuối như thực hiện một lần:

\[
f(f(x))=f(x)
\]

Ví dụ:

- Đặt trạng thái đơn hàng thành PAID có thể idempotent nếu update theo version và không kích hoạt side effect khác mỗi lần.
- Tăng số dư thêm 100.000 đồng không idempotent nếu lặp lại.
- Tạo payment capture mới thường không idempotent nếu mỗi request tạo giao dịch riêng.
- Ghi đè một file bằng cùng nội dung có thể idempotent về nội dung, nhưng không nhất thiết về audit event hoặc timestamp.

### 6.1. Idempotency key

Một idempotency key định danh logical operation, ví dụ:

```text
capture:order-42:v1
send-invoice:invoice-900:v1
reserve-stock:order-42:sku-7:v1
```

Khi retry, mọi attempt của cùng operation phải dùng lại cùng key. Nếu tạo key mới cho mỗi lần retry, provider sẽ xem đó là các operation khác nhau.

Key nên:

- Ổn định qua process restart và retry.
- Được tạo từ business operation ID hoặc event identity có ý nghĩa.
- Bao gồm loại thao tác và version khi cùng entity có nhiều operation hợp lệ.
- Không chứa secret hoặc dữ liệu nhạy cảm.
- Có thời hạn lưu dedup record phù hợp với cửa sổ retry/replay.

Không nên chỉ dùng order ID nếu một đơn có thể capture nhiều lần hợp lệ. Cần định danh operation cụ thể như capture sequence hoặc payment attempt nghiệp vụ.

### 6.2. Cùng key nhưng payload khác

Provider nên phát hiện trường hợp cùng idempotency key nhưng payload khác. Nếu key capture:order-42:v1 ban đầu đại diện 100.000 đồng, request retry dùng cùng key nhưng 120.000 đồng không được âm thầm coi là cùng operation.

Một thiết kế thường lưu:

```text
idempotencyKey
requestHash
status
result/reference
createdAt
expiresAt
```

Nếu key đã tồn tại:

- Cùng request hash và đã hoàn tất: trả lại kết quả cũ.
- Cùng request hash và đang xử lý: trả trạng thái in-progress hoặc cho caller poll.
- Request hash khác: từ chối conflict.

## 7. Deduplication và inbox pattern

Nếu ứng dụng sở hữu database ghi side effect, có thể dùng inbox/deduplication table. Consumer xử lý message trong một database transaction:

1. Insert event ID vào inbox với unique constraint.
2. Nếu event ID đã tồn tại, nhận ra duplicate và không áp dụng lại.
3. Nếu insert mới thành công, cập nhật business state.
4. Commit cả inbox record và business update trong cùng transaction.

Pseudocode:

```text
BEGIN;

inserted = INSERT INTO processed_messages(event_id, processed_at)
           VALUES ('evt-1001', CURRENT_TIMESTAMP)
           ON CONFLICT (event_id) DO NOTHING;

IF inserted == 1:
    UPDATE account_balance
    SET balance = balance + 10000
    WHERE account_id = 'account-42';

COMMIT;
```

Trong code thật, cần kiểm tra số row được insert trước khi chạy UPDATE; pseudocode trên mô tả transaction boundary chứ không phải đoạn SQL dùng nguyên trạng cho mọi database.

Unique constraint phải được database thực thi, không chỉ kiểm tra bằng SELECT rồi INSERT ở application, vì hai consumer có thể cùng kiểm tra "chưa tồn tại" và cùng tiếp tục.

### 7.1. Inbox không tự bao phủ HTTP side effect

Nếu transaction ghi inbox rồi sau đó gọi HTTP API, vẫn có khoảng lỗi:

- Commit inbox trước, crash trước HTTP call: event bị đánh dấu đã xử lý nhưng side effect chưa xảy ra.
- Gọi HTTP trước, crash trước commit inbox: retry có thể gọi API lần nữa.

Inbox chỉ tạo exactly-once effect khi business update nằm trong cùng transaction với inbox, hoặc external provider có idempotency/dedup protocol riêng.

## 8. Transactional outbox: bảo đảm phát yêu cầu không bị mất

Outbox giải quyết một vấn đề khác: làm sao commit thay đổi database và ghi lại thông điệp cần phát trong cùng transaction.

Ví dụ khi đơn hàng được xác nhận, ứng dụng cần cập nhật order và yêu cầu gửi hóa đơn:

1. Mở database transaction.
2. Update order state.
3. Insert outbox event.
4. Commit cả hai.
5. Publisher đọc outbox và gửi message đến broker.
6. Publisher đánh dấu event đã gửi hoặc lưu checkpoint.

```mermaid
flowchart TD
    A["Application transaction"] --> O["Update order"]
    A --> B["Insert outbox row"]
    O --> C["Database commit"]
    B --> C
    C --> P["Outbox publisher"]
    P --> Q["Message broker"]
    Q --> W["Downstream consumer"]
    W --> I["Inbox / dedup"]
    I --> E["External provider"]
```

Nếu process crash sau database commit nhưng trước khi publish, outbox row vẫn còn và publisher có thể gửi lại sau khi restart.

### 8.1. Outbox thường phát at-least-once

Publisher có thể gửi message thành công nhưng crash trước khi đánh dấu outbox row đã gửi. Sau restart, nó gửi lại cùng event. Vì vậy consumer vẫn cần idempotency hoặc inbox.

Outbox bảo đảm business change và intent-to-publish được commit cùng nhau; nó không tự bảo đảm consumer chỉ nhận một lần hay external side effect chỉ xảy ra một lần.

### 8.2. Inbox + outbox kết hợp

Một consumer có thể:

- Dùng inbox để deduplicate message đầu vào trong transaction của database.
- Cập nhật local business state.
- Ghi outbox command cho external effect trong cùng transaction.

Relay gửi command at-least-once. Hệ thống đích cần idempotency key hoặc inbox riêng để chống tác động lặp. Đây là chuỗi giao thức end-to-end, mỗi ranh giới có identity và trạng thái riêng.

## 9. Transaction và two-phase commit

Nếu nhiều resource cùng hỗ trợ một distributed transaction protocol, coordinator có thể phối hợp commit:

### Phase 1: Prepare

- Coordinator yêu cầu các participant chuẩn bị commit.
- Mỗi participant ghi nhận trạng thái cần thiết và trả YES/NO.
- Participant đã prepare phải giữ khả năng hoàn tất quyết định theo giao thức.

### Phase 2: Commit hoặc abort

- Nếu tất cả participant trả YES, coordinator gửi COMMIT.
- Nếu có participant trả NO hoặc điều kiện thất bại, coordinator gửi ABORT.

2PC có thể phối hợp state/checkpoint và transactional sink khi tất cả participant hỗ trợ đúng giao thức. Nó không thể tự đưa một HTTP API tùy ý vào transaction nếu API không hỗ trợ prepare/commit hoặc một protocol tương đương.

Đánh đổi:

- Participant có thể giữ lock/resource trong lúc chờ quyết định.
- Coordinator hoặc mạng gặp sự cố có thể khiến transaction ở trạng thái in-doubt.
- Recovery cần log quyết định và protocol của participant.
- Latency và độ phức tạp cao hơn transaction một database.

Với nhiều dịch vụ độc lập, saga thường thực tế hơn 2PC, nhưng saga là chuỗi hành động và bù trừ, không phải một transaction ACID toàn cục.

## 10. Saga và compensation không phải exactly-once rollback

Một workflow đặt hàng có thể gồm:

1. Reserve inventory.
2. Capture payment.
3. Create shipment.
4. Mark order completed.

Nếu bước tạo shipment thất bại sau khi payment đã capture, saga có thể chạy compensation như refund payment và release inventory.

Compensation là một hành động nghiệp vụ mới, không xóa lịch sử việc payment từng được capture. Nó có thể thất bại, cần retry và có thể không đảo ngược hoàn toàn tác động ban đầu.

| Cơ chế | Bảo đảm |
| --- | --- |
| Idempotency | Lặp cùng logical operation không tạo thêm tác động |
| Transaction | Các thay đổi trong phạm vi transaction commit/abort cùng nhau |
| Outbox/inbox | Không mất intent/event trong ranh giới database và hỗ trợ dedup |
| Saga compensation | Khôi phục trạng thái nghiệp vụ gần với mục tiêu khi workflow thất bại |
| Exactly-once external effect | Hệ thống đích quan sát một tác động cho operation identity |

Không nên gọi saga là exactly-once. Một saga có thể thực hiện nhiều bước, retry và compensation; điều cần bảo đảm là từng bước idempotent, có trạng thái theo dõi và có policy xử lý thất bại.

## 11. Timeout và unknown outcome

Timeout không chứng minh side effect thất bại. Ví dụ:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Payment provider
    C->>P: POST /capture (key K)
    P->>P: Commit capture
    Note over P: Response delayed/lost
    C--xP: Timeout
    Note over C: Outcome is unknown
    C->>P: Retry POST /capture (same key K)
    P-->>C: Return original capture result
```

Khi outcome chưa rõ:

1. Không tạo operation ID mới cho retry.
2. Retry cùng idempotency key nếu provider hỗ trợ.
3. Hoặc query operation status bằng key/reference.
4. Nếu provider không hỗ trợ idempotency/status lookup, cần quy trình reconciliation trước khi quyết định gửi lại.
5. Ghi nhận trạng thái UNKNOWN thay vì gán FAILED khi chưa có bằng chứng.

Nếu retry bằng key mới, hệ thống có thể tạo một payment capture thứ hai trong khi capture đầu đã thành công.

## 12. External provider không hỗ trợ idempotency

Không phải API nào cũng có idempotency key. Với provider không hỗ trợ, consumer không thể tự bảo đảm exactly-once effect chỉ bằng cách lưu event ID trong database của mình vì vẫn có khoảng lỗi giữa call và commit dedup record.

Các lựa chọn:

- Hỏi provider có hỗ trợ client reference, unique merchant reference hoặc status lookup không.
- Dùng business operation ID duy nhất mà provider bảo đảm không trùng.
- Gửi command qua một adapter/gateway do mình kiểm soát, adapter duy trì dedup và reconciliation.
- Chấp nhận at-most-once với nguy cơ mất tác động, hoặc at-least-once với nguy cơ duplicate, tùy nghiệp vụ.
- Dùng đối soát thủ công/tự động cho các outcome không xác định.

Không nên tuyên bố exactly-once nếu provider không có primitive idempotency, unique reference hoặc transaction protocol và hệ thống cũng không có cách xác minh kết quả.

## 13. Java example: retry cùng idempotency key

Ví dụ Java 17 dưới đây mô phỏng một payment provider có idempotency key. Provider lưu key và receipt trong cùng một thao tác synchronized; nếu nhận lại cùng key và cùng payload, nó trả receipt cũ mà không tạo charge mới. Nếu cùng key nhưng payload khác, nó từ chối.

Trong demo, lần gọi đầu đã tạo charge nhưng client giả lập bị mất response. Lần gọi lại dùng đúng key nên provider trả kết quả cũ và tổng số charge vẫn bằng một.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class IdempotentExternalEffectDemo {
    record PaymentCommand(
            String orderId,
            long amountCents,
            String currency
    ) {}

    record PaymentReceipt(
            String paymentId,
            String idempotencyKey,
            String orderId,
            long amountCents,
            String currency
    ) {}

    static final class ResponseLostException extends RuntimeException {
        ResponseLostException() {
            super("simulated response timeout");
        }
    }

    static final class IdempotentPaymentProvider {
        private final Map<String, PaymentReceipt> results =
                new HashMap<>();
        private long nextPaymentId = 1;

        synchronized PaymentReceipt capture(
                String idempotencyKey,
                PaymentCommand command) {
            Objects.requireNonNull(idempotencyKey);
            Objects.requireNonNull(command);

            PaymentReceipt previous = results.get(idempotencyKey);
            if (previous != null) {
                boolean sameRequest =
                        previous.orderId().equals(command.orderId())
                        && previous.amountCents() == command.amountCents()
                        && previous.currency().equals(command.currency());
                if (!sameRequest) {
                    throw new IllegalStateException(
                            "idempotency key reused with different payload");
                }
                return previous;
            }

            // Trong demo, lưu receipt và ghi nhận charge là một thao tác.
            PaymentReceipt receipt = new PaymentReceipt(
                    "pay-" + nextPaymentId++,
                    idempotencyKey,
                    command.orderId(),
                    command.amountCents(),
                    command.currency());
            results.put(idempotencyKey, receipt);
            return receipt;
        }

        synchronized int chargeCount() {
            return results.size();
        }
    }

    public static void main(String[] args) {
        IdempotentPaymentProvider provider =
                new IdempotentPaymentProvider();
        PaymentCommand command =
                new PaymentCommand("order-42", 12_500, "VND");

        // Key gắn với logical capture operation, không gắn với attempt.
        String key = "capture:order-42:v1";

        try {
            provider.capture(key, command);
            // Provider đã commit, nhưng response bị mất trước khi client
            // ghi nhận receipt hoặc checkpoint.
            throw new ResponseLostException();
        } catch (ResponseLostException timeout) {
            System.out.println("firstAttempt=UNKNOWN");
        }

        // Retry dùng cùng key và cùng payload.
        PaymentReceipt retryResult = provider.capture(key, command);
        System.out.println("retryPaymentId=" + retryResult.paymentId());
        System.out.println("chargeCount=" + provider.chargeCount());
    }
}
```

Lưu thành IdempotentExternalEffectDemo.java, biên dịch và chạy trên JDK 17+:

```text
javac IdempotentExternalEffectDemo.java
java IdempotentExternalEffectDemo
```

Kết quả:

```text
firstAttempt=UNKNOWN
retryPaymentId=pay-1
chargeCount=1
```

### Phân tích ví dụ

- Idempotency key đại diện cho capture của order-42 version 1; retry không tạo key mới.
- Provider tra key trước khi tạo charge mới.
- Cùng key và payload trả lại receipt cũ.
- Cùng key nhưng amount/currency khác bị từ chối để tránh vô tình hợp nhất hai operation khác nhau.
- Response timeout không khiến client kết luận payment thất bại.

Đây là mô phỏng một provider có idempotency store nguyên tử trong cùng một JVM. Trong hệ thống thật, provider phải bảo đảm việc ghi idempotency record và thực hiện payment được phối hợp bền vững ở phía provider. Nếu provider chỉ lưu key sau khi gọi payment backend mà không có transaction/dedup protocol, chính provider vẫn có thể gặp khoảng lỗi tương tự.

## 14. Java example: inbox và business update trong cùng database transaction

Với side effect nằm trong cùng một database mà consumer đang cập nhật, có thể dùng unique inbox key và business update trong cùng transaction:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);

CREATE TABLE account_balance (
    account_id VARCHAR(100) PRIMARY KEY,
    balance_cents BIGINT NOT NULL
);
```

Pseudocode JDBC:

```java
connection.setAutoCommit(false);
try {
    int inserted = insertProcessedEventIfAbsent(
            connection, event.eventId());

    if (inserted == 1) {
        updateBalance(
                connection,
                event.accountId(),
                event.deltaCents());
    }

    connection.commit();
} catch (Exception error) {
    connection.rollback();
    throw error;
}
```

insertProcessedEventIfAbsent phải dựa vào primary key/unique constraint của database và trả về 1 chỉ khi insert mới thành công. Nếu event đã tồn tại, business update không chạy lần nữa.

Trong trường hợp này, dedup record và balance update nằm trong cùng transaction database, nên crash trước commit sẽ rollback cả hai; crash sau commit rồi nhận duplicate sẽ thấy event ID đã tồn tại. Đây là exactly-once effect trong phạm vi thay đổi database đó, theo transaction và uniqueness contract.

Nếu sau update balance còn cần gọi HTTP API, HTTP call nằm ngoài transaction và cần cơ chế idempotency/outbox riêng.

## 15. Chọn cơ chế theo loại side effect

| Side effect | Cơ chế ưu tiên | Điều cần xác minh |
| --- | --- | --- |
| Ghi row vào cùng database | Transaction + inbox unique key | Inbox và business write cùng transaction |
| Phát message sau DB update | Transactional outbox | Publisher at-least-once; consumer dedup |
| Ghi output vào broker hỗ trợ transaction | Broker transaction + source offset | Chỉ bao phủ resource trong transaction |
| Gọi payment API | Provider idempotency key + status lookup | Key retention, payload conflict, retry behavior |
| Gửi email | Provider idempotency/client reference hoặc notification service dedup | Provider có dedup trước khi gửi thật không |
| Ghi file | Deterministic object key + conditional write/version | Rename/replace và durability semantics |
| Gọi nhiều dịch vụ | Saga với idempotent steps và compensation | Compensation có thể thất bại; không phải rollback |
| Ghi vào hệ thống không hỗ trợ dedup | Reconciliation và business reference duy nhất nếu có | Không thể tự tuyên bố exactly-once |

## 16. Retention của deduplication record

Idempotency record chỉ có tác dụng khi nó còn tồn tại lúc retry xảy ra. Nếu provider giữ key 24 giờ nhưng consumer có thể replay event sau 7 ngày, replay có thể tạo side effect mới sau khi record hết hạn.

Retention cần xét:

- Thời gian retry tối đa của consumer.
- Thời gian message có thể nằm trong broker/DLQ.
- Thời gian replay/backfill có thể xảy ra.
- Thời gian đối soát nghiệp vụ.
- Yêu cầu pháp lý/audit của domain.

Nếu không thể giữ record vô hạn, có thể giữ tombstone/version hoặc business operation ledger lâu hơn payload chi tiết. Cần bảo đảm một operation ID cũ không trở thành "mới" chỉ vì dedup record đã bị dọn.

## 17. Ordering và concurrent duplicate

Idempotency key ngăn lặp cùng operation, nhưng không tự giải quyết thứ tự giữa các operation khác nhau.

Ví dụ:

```text
Account version 8: set status = ACTIVE
Account version 9: set status = SUSPENDED
```

Nếu version 9 đến trước version 8, consumer không được để event cũ ghi đè trạng thái mới. Cần sequence/version đơn điệu và conditional update:

```sql
UPDATE account
SET status = :new_status,
    version = :new_version
WHERE account_id = :id
  AND version < :new_version;
```

Hai consumer có thể cùng nhận duplicate event một lúc. Chỉ kiểm tra inbox bằng SELECT trước rồi mới INSERT là không đủ; unique constraint và transaction phải quyết định duy nhất một consumer được áp dụng business update.

Với external provider, idempotency key phải được xử lý atomic ở provider. Nếu hai request cùng key đến đồng thời, provider cần serialize hoặc dùng unique constraint để chỉ một request tạo side effect.

## 18. Exactly-once và nondeterministic operations

Ngay cả khi input chỉ được áp dụng một lần vào state, kết quả có thể khác giữa lần chạy nếu operator phụ thuộc vào:

- Thời gian hiện tại đọc trực tiếp từ system clock.
- Random number không được lưu hoặc seed theo event.
- External API có response thay đổi.
- Lookup dữ liệu mutable không được snapshot.
- Thứ tự xử lý song song không được định nghĩa.

Nếu kết quả cần tái lập, hãy ghi nhận giá trị nondeterministic vào event/state hoặc dùng version/snapshot có thể khôi phục. Checkpoint giúp phục hồi state; nó không tự làm các lời gọi external lookup trở nên deterministic.

## 19. Quan sát và đối soát exactly-once

Các metric nên theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| source_replay_total | Số event được replay sau recovery |
| duplicate_event_total | Số event bị deduplicate |
| idempotency_hit_total | Số request nhận lại kết quả cũ theo key |
| idempotency_conflict_total | Cùng key nhưng payload khác |
| external_effect_unknown_total | Số operation có outcome chưa xác định |
| external_effect_retry_total | Số lần retry external effect |
| outbox_backlog | Số command/event đang chờ publish |
| inbox_duplicate_total | Số message đã được xử lý trước đó |
| checkpoint_restore_total | Số lần restore checkpoint |
| reconciliation_mismatch_total | Số chênh lệch giữa local state và provider |

Đối soát có thể so sánh:

- Logical operation ID trong hệ thống nội bộ.
- Provider reference/payment ID.
- Amount, currency và trạng thái cuối.
- Event version và thời điểm commit.

Không log secret hoặc thông tin thanh toán nhạy cảm. Dùng correlation ID và operation ID đã được kiểm soát để truy vết.

## 20. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Cho rằng checkpoint bảo đảm HTTP effect exactly-once | External API có thể bị gọi lặp hoặc bị bỏ qua | Idempotency ở provider hoặc transaction chung |
| Commit offset trước side effect | Crash có thể làm mất side effect | At-least-once delivery kết hợp idempotency |
| Side effect trước commit rồi retry key mới | Tạo tác động nghiệp vụ trùng | Giữ operation key ổn định qua mọi retry |
| Chỉ lưu inbox rồi gọi API ngoài | Vẫn có khoảng lỗi giữa inbox commit và API call | Outbox + provider idempotency |
| Outbox nhưng consumer không dedup | Message relay lặp tạo side effect lặp | Inbox hoặc idempotency ở consumer/provider |
| Dedup bằng SELECT rồi INSERT | Hai consumer đồng thời cùng vượt qua check | Unique constraint và transaction |
| Cùng idempotency key cho payload khác | Có thể trả nhầm kết quả hoặc gộp sai operation | Lưu request hash và reject conflict |
| Dedup record hết hạn quá sớm | Replay cũ có thể tạo tác động mới | Retention theo retry/replay horizon |
| Coi saga compensation là rollback | Side effect ban đầu vẫn đã xảy ra | Theo dõi compensation như operation riêng |
| Tuyên bố exactly-once cho API không hỗ trợ dedup | Không có bằng chứng ngăn duplicate ở provider | Reconciliation hoặc nêu rõ semantics yếu hơn |

## 21. Bài tập áp dụng

### Bài 1 — Checkpoint và payment

Consumer gọi payment API thành công, sau đó process crash trước khi checkpoint offset. Khi restart, event được đọc lại. Điều gì có thể xảy ra?

**Gợi ý:** API có thể capture lần thứ hai nếu consumer retry bằng operation mới. Dùng cùng idempotency key để provider trả lại kết quả đã commit.

### Bài 2 — Checkpoint trước side effect

Consumer commit offset trước khi gửi email. Process crash ngay sau commit. Hệ quả?

**Gợi ý:** Event không được replay nhưng email chưa gửi; side effect bị mất. Cần outbox hoặc một protocol khác bảo đảm intent gửi được lưu bền.

### Bài 3 — Outbox

Publisher gửi message thành công nhưng crash trước khi đánh dấu outbox row đã gửi. Điều gì xảy ra khi restart?

**Gợi ý:** Message có thể được gửi lại. Consumer cần inbox/dedup hoặc provider idempotency.

### Bài 4 — Cùng key, payload khác

Request đầu dùng key capture:order-42:v1 với 100.000 đồng. Retry dùng cùng key nhưng 120.000 đồng. Provider nên làm gì?

**Gợi ý:** Reject conflict vì cùng key đang đại diện hai payload khác nhau; không tạo charge mới và không trả receipt cũ như thể request giống nhau.

### Bài 5 — Inbox trong cùng database

Consumer insert event ID vào inbox và cập nhật balance trong cùng transaction. Process crash trước commit. Khi event được giao lại, điều gì xảy ra?

**Gợi ý:** Cả inbox insert và balance update rollback; lần retry có thể thực hiện transaction mới. Nếu crash sau commit, duplicate bị unique constraint chặn.

### Bài 6 — Provider không hỗ trợ idempotency

Một API gửi email không có key, không có status lookup. Consumer timeout và không biết email đã được gửi chưa. Có thể bảo đảm exactly-once không?

**Gợi ý:** Không thể chứng minh chỉ từ phía consumer. Cần provider/gateway hỗ trợ dedup hoặc chấp nhận trade-off at-most/at-least-once cùng reconciliation.

## 22. Checklist thiết kế exactly-once effect

Trước khi tuyên bố một pipeline có exactly-once, hãy xác định:

1. Exactly-once áp dụng cho operator state, broker output, database hay external provider?
2. Source offset và operator state được checkpoint nhất quán thế nào?
3. Side effect nằm trong cùng transaction hay ngoài transaction?
4. Có khoảng lỗi nào giữa effect commit và checkpoint/ACK không?
5. Logical operation có ID ổn định qua retry/replay không?
6. Provider có idempotency key, unique reference hoặc status lookup không?
7. Cùng key nhưng payload khác được xử lý ra sao?
8. Dedup record được lưu bao lâu so với retry/replay horizon?
9. Inbox và business update có cùng database transaction không?
10. Outbox có được commit cùng business change không?
11. Consumer/provider có xử lý duplicate và out-of-order event không?
12. Timeout được ghi là UNKNOWN và reconciliation ra sao?
13. Side effect có thể bù trừ không; compensation có retry/idempotency riêng không?
14. Có test crash ở mọi khoảng giữa call, response, commit và ACK không?
15. Metric nào phát hiện duplicate, unknown outcome và reconciliation mismatch?

## 23. Tổng kết

**Trạng thái nhất quán** và **hiệu ứng bên ngoài đúng một lần** là hai phạm vi bảo đảm khác nhau. Checkpoint có thể khôi phục operator state cùng source position nhất quán; nó không tự phối hợp transaction với một HTTP API, payment provider, email service hoặc database độc lập.

At-least-once delivery thường là nền tảng thực tế để tránh mất công việc, nhưng có thể tạo duplicate. Để đạt exactly-once effect, mọi retry của cùng logical operation cần một identity ổn định và hệ thống đích phải deduplicate atomically, hoặc side effect phải tham gia transaction chung. Inbox/outbox giúp nối các ranh giới database và broker; 2PC chỉ áp dụng khi các participant hỗ trợ giao thức; saga dùng compensation chứ không rollback lịch sử side effect.

Hãy xác định rõ phạm vi exactly-once, mô hình hóa failure window, dùng idempotency key/inbox/outbox đúng ranh giới và đối soát các outcome không xác định. Khi đó pipeline có thể phục hồi state nhất quán mà không tạo thêm tác động nghiệp vụ ngoài ý muốn.
