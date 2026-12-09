# Rà soát trạng thái, tác dụng phụ và ranh giới giao dịch

## Mục tiêu

Một đặc tả khai báo có thể trông giống một biểu thức mô tả dữ liệu hoặc trạng thái mong muốn, nhưng khi engine đánh giá nó, hệ thống có thể đọc dữ liệu, khóa bản ghi, cập nhật trạng thái, phát sự kiện hoặc gọi dịch vụ bên ngoài. Vì vậy, review thiết kế phải làm rõ trạng thái nào được phép thay đổi, tác dụng phụ phát sinh ở đâu và những thay đổi nào phải thành công hoặc thất bại cùng nhau.

Sau bài học, bạn có thể:

- Mô hình hóa vòng đời nghiệp vụ bằng trạng thái, chuyển trạng thái và bất biến.
- Phân biệt đánh giá một đặc tả với việc thực thi tác dụng phụ.
- Xác định ranh giới giao dịch cho SQL, Java Stream, bộ luật/constraint, DSL và hệ thống desired state.
- Phát hiện lỗi khi retry, xử lý đồng thời, timeout hoặc một phần tác vụ thất bại.
- Đề xuất kiểm thử và câu hỏi review để chứng minh thiết kế giữ được tính nhất quán.

## 1. Bối cảnh: đặt chỗ tồn kho và xác nhận đơn hàng

Xét một cửa hàng nhận đơn hàng trực tuyến. Khi khách đặt mua sản phẩm, hệ thống phải kiểm tra điều kiện bán, giữ số lượng tồn kho, yêu cầu thanh toán và xác nhận đơn hàng. Các quyết định như “sản phẩm còn đủ hàng”, “khách được mua” hoặc “đơn hàng đủ điều kiện áp dụng ưu đãi” có thể được mô tả bằng đặc tả khai báo. Nhưng việc giữ hàng, ghi nhận thanh toán và gửi thông báo là các tác dụng phụ.

Một thiết kế dễ gặp lỗi là viết luồng xử lý như thể mọi bước đều nằm trong một phép tính duy nhất:

1. Đọc số lượng tồn kho.
2. Nếu đủ hàng thì trừ số lượng.
3. Ghi đơn hàng.
4. Gọi cổng thanh toán.
5. Đánh dấu đơn hàng đã xác nhận.
6. Gửi email.

Nếu hai yêu cầu cùng đọc một lượng tồn kho, cả hai có thể cùng cho rằng hàng còn đủ. Nếu dịch vụ thanh toán timeout sau khi đã nhận yêu cầu, hệ thống không biết giao dịch đã thành công hay chưa. Nếu email gửi được nhưng giao dịch cơ sở dữ liệu rollback, khách nhận thông báo cho một đơn hàng không tồn tại.

Design review cần đặt câu hỏi về ngữ nghĩa của toàn bộ quy trình: trạng thái nào là nguồn sự thật, thao tác nào phải nguyên tử, thao tác nào có thể retry, và hệ thống xử lý thế nào khi chỉ một phần công việc hoàn thành.

## 2. Mô hình trạng thái trước khi review cách triển khai

Trước khi đọc code hoặc DSL, hãy yêu cầu nhóm thiết kế mô tả vòng đời nghiệp vụ. Một mô hình đơn giản có thể dùng hai máy trạng thái riêng:

| Đối tượng | Trạng thái | Ý nghĩa |
|---|---|---|
| Đơn hàng | `DRAFT` | Đơn được tạo nhưng chưa giữ hàng |
| Đơn hàng | `AWAITING_PAYMENT` | Hàng đã được giữ, đang chờ kết quả thanh toán |
| Đơn hàng | `CONFIRMED` | Thanh toán được xác nhận và đơn có hiệu lực |
| Đơn hàng | `CANCELLED` | Đơn bị hủy; không còn giữ hàng |
| Reservation | `ACTIVE` | Số lượng hàng đang được giữ cho đơn |
| Reservation | `CONSUMED` | Hàng giữ đã được dùng cho đơn xác nhận |
| Reservation | `RELEASED` | Hàng giữ được trả lại kho |
| Reservation | `EXPIRED` | Hết hạn giữ hàng và đã trả số lượng về kho |

Các chuyển trạng thái hợp lệ cần được định nghĩa rõ:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> AWAITING_PAYMENT: giữ hàng thành công
    DRAFT --> CANCELLED: từ chối hoặc khách hủy
    AWAITING_PAYMENT --> CONFIRMED: thanh toán thành công
    AWAITING_PAYMENT --> CANCELLED: thanh toán thất bại / hết hạn
    CONFIRMED --> [*]
    CANCELLED --> [*]
```

Reservation có vòng đời riêng: `ACTIVE` chuyển sang đúng một trong hai trạng thái kết thúc `CONSUMED` hoặc `RELEASED`/`EXPIRED`. Không được vừa tiêu thụ vừa giải phóng cùng một reservation.

### 2.1. Viết bất biến nghiệp vụ

Bất biến là điều kiện phải đúng trước và sau mọi giao dịch hợp lệ. Với ví dụ tồn kho, một số bất biến quan trọng là:

- `available >= 0` và `reserved >= 0`.
- Một reservation chỉ được chuyển khỏi `ACTIVE` một lần.
- Đơn hàng `CONFIRMED` phải có kết quả thanh toán đã được xác minh theo chính sách của hệ thống.
- Đơn `CANCELLED` không được tiếp tục giữ số lượng hàng.
- Một khóa idempotency chỉ đại diện cho một yêu cầu nghiệp vụ với cùng nội dung đầu vào.
- Số lượng hàng được giữ, bản ghi reservation và trạng thái đơn phải được cập nhật nhất quán trong cùng ranh giới giao dịch cục bộ.

Không phải bất biến nào cũng có thể kiểm tra bằng một `CHECK constraint` đơn giản. Ví dụ, tổng reservation đang hoạt động trên nhiều hàng có thể cần quy trình đối soát. Hãy phân biệt bất biến được cơ sở dữ liệu bảo vệ tức thời với điều kiện được giám sát hoặc đối soát định kỳ.

## 3. Review đặc tả khai báo và tác dụng phụ

Lập trình khai báo cho biết điều kiện hoặc trạng thái mong muốn. Engine quyết định cách đánh giá và thực thi. Khi review, cần xác định rõ phần nào chỉ tính toán kết quả, phần nào thay đổi trạng thái và phần nào giao tiếp với hệ thống khác.

| Mô hình | Phần có thể đánh giá theo cách thuần | Tác dụng phụ cần review |
|---|---|---|
| SQL | `SELECT` biểu diễn tập dữ liệu cần lấy; biểu thức `WHERE` mô tả điều kiện | `UPDATE`, `INSERT`, `DELETE`, trigger, function có side effect, sequence, khóa và transaction |
| Java Stream | `map`, `filter`, `reduce` với hàm không thay đổi trạng thái ngoài | Ghi log, sửa object dùng chung, gọi API, ghi repository trong lambda hoặc `peek` |
| Logic/rule/constraint | Đánh giá điều kiện, suy ra kết quả, tìm nghiệm | Action gắn với luật, ghi quyết định, gọi dịch vụ, tiêu thụ tài nguyên không giới hạn |
| DSL | Cú pháp mô tả điều kiện và kết quả theo grammar đã định nghĩa | Hàm mở rộng có quyền I/O, plugin, script hoặc lệnh được engine cho phép |
| Desired state | So sánh trạng thái thực tế với trạng thái mong muốn | Controller tạo/sửa/xóa tài nguyên, gọi cloud API, thay quyền hoặc restart dịch vụ |

Một đặc tả chỉ được xem là an toàn khi review hiểu được toàn bộ hành vi của engine và các extension mà nó gọi. Tên hàm như `evaluate`, `validate` hoặc `plan` không chứng minh hàm đó không có side effect. Hãy xem hợp đồng hàm, quyền được cấp, trigger, plugin và cấu hình runtime.

### 3.1. SQL: đọc dữ liệu có thể giữ khóa, ghi dữ liệu có thể kích hoạt trigger

`SELECT` thông thường không sửa hàng dữ liệu, nhưng vẫn có thể giữ khóa khi dùng `FOR UPDATE`, gọi function có tác dụng phụ hoặc tiêu thụ sequence tùy hệ quản trị. Một câu `UPDATE` có thể kích hoạt trigger ghi bảng audit, cập nhật bảng tổng hợp hoặc phát tín hiệu cho thành phần khác. Thay đổi dữ liệu do trigger thực hiện trong cùng database transaction thường rollback cùng transaction đó; nếu trigger gọi ra hệ thống bên ngoài thì không thể mặc nhiên giả định side effect ngoài cũng được rollback. Review cần đọc cả truy vấn, schema, trigger và function liên quan.

Không nên tách thao tác “đọc tồn kho” và “trừ tồn kho” thành hai câu lệnh độc lập mà không có khóa hoặc điều kiện nguyên tử. Mẫu cập nhật có điều kiện sau tránh việc hai request cùng trừ vượt quá lượng hàng:

```sql
UPDATE inventory
SET available = available - :quantity,
    reserved  = reserved + :quantity
WHERE sku = :sku
  AND :quantity > 0
  AND available >= :quantity;
```

Ứng dụng phải kiểm tra số hàng bị ảnh hưởng. Nếu bằng `1`, số lượng đã được giữ; nếu bằng `0`, SKU không tồn tại, số lượng không hợp lệ hoặc hàng không đủ. Trong thực tế, cần phân biệt các trường hợp này bằng truy vấn/kiểm tra phù hợp nếu API cần trả thông báo chính xác. Việc kiểm tra và cập nhật phải nằm trong một transaction cùng các bản ghi liên quan.

### 3.2. Java Stream: pipeline không phải nơi điều phối giao dịch

Stream có các thao tác trung gian được đánh giá lười. Việc tạo pipeline không có nghĩa các phần tử đã được xử lý. `peek` cũng không phải cơ chế đảm bảo audit hay phát sự kiện. Với `parallelStream`, thứ tự thực thi không được đảm bảo và trạng thái chia sẻ có thể gây race condition.

Ví dụ cần tránh:

```java
orders.stream()
    .filter(Order::isEligible)
    .peek(order -> inventoryService.reserve(order))
    .forEach(order -> paymentClient.charge(order));
```

Pipeline trên giấu các tác dụng phụ trong các lambda, không thể hiện ranh giới transaction và có thể thực thi lại hoặc chạy theo thứ tự khác khi thay đổi terminal operation. Nên dùng Stream để biến đổi dữ liệu thành kế hoạch hoặc kết quả thuần, sau đó chuyển sang một bước điều phối có hợp đồng giao dịch rõ ràng.

```java
List<ReservationCommand> commands = orders.stream()
    .filter(orderPolicy::isEligible)
    .map(order -> ReservationCommand.from(order, policySnapshot))
    .toList();

reservationCoordinator.reserveBatch(commands);
```

`reserveBatch` phải tự xác định tính nguyên tử của batch, xử lý lỗi từng phần và idempotency. Việc tách bước làm rõ nơi tác dụng phụ bắt đầu, nhưng tự nó không bảo đảm transaction.

### 3.3. Rule, constraint và DSL: kiểm tra action được phép

Một bộ luật có thể trả về `APPROVE`, `REJECT` hoặc danh sách action cần thực hiện. Review nên kiểm tra liệu engine có chạy action ngay khi luật khớp hay chỉ tạo decision object. Nếu luật có thể gọi HTTP, gửi email hoặc ghi dữ liệu trực tiếp, một lần đánh giá lại có thể lặp tác dụng phụ.

Thiết kế dễ kiểm soát hơn là tách hai pha:

1. **Evaluate:** nhận snapshot đầu vào và phiên bản rule, trả kết quả cùng reason code/action proposal; không ghi trạng thái nghiệp vụ.
2. **Apply:** kiểm tra quyền, trạng thái hiện tại, idempotency và ranh giới transaction trước khi áp dụng proposal.

Với constraint solver, review thêm giới hạn thời gian, bộ nhớ, số nghiệm và trạng thái kết thúc. `SAT`, `UNSAT`, `OPTIMAL` và `UNKNOWN/TIMEOUT` có ý nghĩa khác nhau; không biến timeout thành kết luận “không hợp lệ”.

Trong DSL, cần rà soát registry hàm và capability. Một DSL chỉ cho phép so sánh số và chuỗi có bề mặt tác dụng phụ nhỏ hơn DSL có thể gọi hàm tùy ý. Nếu có hàm `reserveStock()` hoặc `sendPayment()`, phải xác định ai cấp quyền, engine gọi bao nhiêu lần, retry thế nào và có cách kiểm soát giao dịch hay không.

### 3.4. Desired state: controller có thể reconcile nhiều lần

Controller thường chạy lặp: đọc desired state, đọc observed state, tính chênh lệch rồi áp dụng thao tác để hội tụ. Một reconcile có thể bị gọi lại do retry, restart, resync hoặc event trùng. Vì vậy, action cần idempotent hoặc có cơ chế nhận diện đã áp dụng.

Ví dụ, khai báo `replicas: 3` có nghĩa trạng thái mong muốn là ba bản sao. Controller phải kiểm tra số bản sao thực tế trước khi tạo thêm. Nếu mỗi lần reconcile đều tạo ba bản sao mới, đó là lỗi thiết kế. Review cũng phải xác định quyền sở hữu tài nguyên, cách xử lý drift do người vận hành sửa tay, thứ tự phụ thuộc và hành vi khi một phần tài nguyên cập nhật thất bại.

## 4. Chọn ranh giới giao dịch theo bất biến

Transaction là phạm vi các thay đổi dữ liệu phải cùng commit hoặc cùng rollback. Không nên đặt transaction theo ranh giới một hàm cho tiện; hãy đặt nó theo bất biến cần giữ.

Với thao tác giữ hàng, các thay đổi sau thường cần cùng transaction cơ sở dữ liệu:

- Giảm `inventory.available` và tăng `inventory.reserved`.
- Tạo reservation ở trạng thái `ACTIVE`.
- Chuyển đơn hàng sang `AWAITING_PAYMENT`.
- Ghi sự kiện yêu cầu thanh toán vào bảng outbox.

Nếu một thao tác thất bại, tất cả thay đổi cục bộ trên phải rollback. Khi commit thành công, một worker riêng đọc outbox và gửi yêu cầu đến cổng thanh toán.

```mermaid
flowchart TD
    A[Nhận ReserveOrder command] --> B[Kiểm tra dữ liệu và policy]
    B --> C[Transaction DB bắt đầu]
    C --> D[Nhận idempotency key]
    D --> E[Cập nhật tồn kho có điều kiện]
    E --> F[Tạo reservation và cập nhật order]
    F --> G[Ghi PaymentRequested vào outbox]
    G --> H[Commit transaction]
    H --> I[Outbox worker gửi yêu cầu thanh toán]
    I --> J[Nhận kết quả / webhook]
    J --> K[Transaction DB cập nhật payment, order, reservation]
```

### 4.1. Không giữ transaction cơ sở dữ liệu trong lúc gọi dịch vụ ngoài

Gọi cổng thanh toán, email, dịch vụ vận chuyển hoặc cloud API trong transaction DB thường kéo dài thời gian giữ khóa và tạo tình huống không thể rollback đồng bộ. Ví dụ, cổng thanh toán đã thu tiền nhưng database rollback vì mất kết nối. Database không thể tự hoàn tác khoản tiền đã thu.

Hãy commit thay đổi cục bộ và thông điệp outbox trong cùng transaction. Worker gửi thông điệp sau commit. Nếu gửi thất bại, worker retry. Nếu provider đã xử lý nhưng phản hồi bị mất, worker có thể gửi lại; provider hoặc lớp tích hợp cần idempotency key để tránh thu tiền hai lần.

Đây là mô hình eventual consistency. Người dùng có thể thấy đơn ở trạng thái `AWAITING_PAYMENT` trong lúc hệ thống chờ kết quả. Giao diện và API phải biểu diễn trạng thái trung gian này rõ ràng.

### 4.2. Ví dụ schema hỗ trợ idempotency và outbox

Ví dụ SQL dưới đây dùng kiểu dữ liệu phổ biến; cú pháp và kiểu ID có thể cần điều chỉnh theo hệ quản trị.

```sql
CREATE TABLE command_receipt (
    idempotency_key VARCHAR(120) PRIMARY KEY,
    request_hash    CHAR(64) NOT NULL,
    result_ref      VARCHAR(120),
    created_at      TIMESTAMP NOT NULL
);

CREATE TABLE outbox_event (
    event_id        VARCHAR(120) PRIMARY KEY,
    aggregate_id    VARCHAR(120) NOT NULL,
    event_type      VARCHAR(120) NOT NULL,
    payload         TEXT NOT NULL,
    created_at      TIMESTAMP NOT NULL,
    published_at    TIMESTAMP
);
```

`command_receipt` ngăn một lệnh nghiệp vụ được áp dụng hai lần khi client retry. `request_hash` giúp phát hiện trường hợp client tái sử dụng cùng key cho nội dung khác. `outbox_event` lưu sự kiện cần phát sau commit. Worker có thể đánh dấu đã gửi, nhưng cần thiết kế claim/lease và retry để nhiều worker không xử lý cùng một sự kiện đồng thời ngoài ý muốn. Outbox thường cung cấp giao nhận ít nhất một lần: nếu worker gửi thành công rồi crash trước khi đánh dấu `published_at`, sự kiện có thể được gửi lại. Vì vậy consumer vẫn phải deduplicate bằng `event_id` hoặc inbox record trong cùng transaction với cập nhật nghiệp vụ; không nên tuyên bố exactly-once chỉ vì có outbox.

Một luồng transaction minh họa theo kiểu giả mã SQL. Cú pháp `ON CONFLICT` trong ví dụ theo PostgreSQL; hệ quản trị khác cần dùng cơ chế upsert/insert-ignore tương đương và xác minh chính xác ngữ nghĩa khi có hai transaction cạnh tranh:

```sql
BEGIN;

-- Chỉ một transaction có thể nhận cùng idempotency key.
INSERT INTO command_receipt
    (idempotency_key, request_hash, created_at)
VALUES
    (:key, :request_hash, CURRENT_TIMESTAMP)
ON CONFLICT (idempotency_key) DO NOTHING;

-- Nếu insert không tạo hàng mới, đọc receipt hiện có:
-- cùng request_hash thì trả lại kết quả cũ;
-- khác request_hash thì từ chối key bị dùng lại sai mục đích.

UPDATE inventory
SET available = available - :quantity,
    reserved = reserved + :quantity
WHERE sku = :sku
  AND :quantity > 0
  AND available >= :quantity;

-- Ứng dụng kiểm tra row count = 1; nếu không, ROLLBACK.

INSERT INTO reservation (...);
UPDATE orders
SET status = 'AWAITING_PAYMENT'
WHERE order_id = :order_id AND status = 'DRAFT';
-- Ứng dụng kiểm tra row count = 1 để ngăn chuyển trạng thái không hợp lệ.
INSERT INTO outbox_event (..., event_type, ...) VALUES (..., 'PaymentRequested', ...);
UPDATE command_receipt
SET result_ref = :reservation_id
WHERE idempotency_key = :key;

COMMIT;
```

Đây là phác thảo để review, không phải script có thể chạy nguyên trạng: phần điều khiển luồng phải kiểm tra kết quả `INSERT`, đọc receipt khi key đã tồn tại, kiểm tra số hàng của cả hai câu `UPDATE`, lưu `result_ref` và rollback khi bất kỳ bất biến nào không được thỏa mãn. Việc xử lý conflict cần nằm trong cùng thiết kế transaction, không dựa vào một lần kiểm tra trước transaction vì hai request có thể chạy đồng thời.

### 4.3. Transaction không thay thế idempotency

Transaction bảo vệ một lần thực thi cục bộ. Nó không ngăn client gửi cùng yêu cầu hai lần, worker phát lại sự kiện hay webhook đến lặp. Với mỗi command/event có thể retry, hãy xác định:

- Khóa idempotency có phạm vi duy nhất nào: theo người dùng, đơn hàng, loại lệnh hay toàn hệ thống?
- Cùng key nhưng payload khác có bị từ chối không?
- Kết quả cũ được lưu bao lâu để xử lý retry muộn?
- Consumer đánh dấu sự kiện đã xử lý ở cùng transaction với cập nhật nghiệp vụ chưa?
- Nếu tác dụng phụ ngoài đã xảy ra nhưng kết quả chưa được ghi nhận, hệ thống tra cứu hoặc đối soát thế nào?

Không dùng một biến boolean trong bộ nhớ tiến trình làm bằng chứng idempotency trong hệ thống nhiều instance hoặc có restart.

## 5. Nhất quán khi có cạnh tranh và lỗi giữa chừng

### 5.1. Race condition khi giữ hàng

Mẫu đọc rồi mới cập nhật có lỗi:

```text
Request A: SELECT available -> 1
Request B: SELECT available -> 1
Request A: quyết định đủ hàng
Request B: quyết định đủ hàng
Request A: UPDATE available = 0
Request B: UPDATE available = -1
```

Để ngăn tình huống này, dùng cập nhật có điều kiện như ví dụ SQL trước, optimistic locking với cột `@Version`, hoặc pessimistic row lock khi phù hợp. Dù chọn cách nào, review phải chỉ ra nơi kiểm tra điều kiện và nơi ghi thay đổi được bảo vệ bởi cùng cơ chế đồng thời.

Ví dụ entity có optimistic locking:

```java
@Entity
public class Inventory {
    @Id
    private String sku;

    private int available;
    private int reserved;

    @Version
    private long version;
}
```

Nếu hai transaction cùng đọc một version và cùng cập nhật, chỉ một transaction có thể commit; transaction còn lại nhận optimistic locking failure. Ứng dụng phải retry toàn bộ thao tác nghiệp vụ trong transaction mới, với giới hạn số lần và kiểm tra idempotency. Không retry riêng câu lệnh cuối trên một persistence context đã lỗi.

### 5.2. Isolation level và khóa

Isolation level ảnh hưởng khả năng đọc dữ liệu chưa commit, đọc lặp và phantom. Chọn isolation dựa trên bất biến và truy vấn thực tế. `SERIALIZABLE` có thể giúp bảo vệ các điều kiện phức tạp nhưng có thể tăng conflict và yêu cầu retry transaction. Pessimistic lock giúp tuần tự hóa cập nhật một hàng nhưng có thể gây chờ khóa hoặc deadlock.

Review cần yêu cầu bằng chứng từ database mục tiêu: truy vấn có index phù hợp không, thứ tự lấy nhiều khóa có nhất quán không, timeout được cấu hình ra sao, deadlock được ghi nhận và retry thế nào. Không suy ra hành vi concurrency chỉ từ unit test chạy tuần tự.

### 5.3. Timeout không đồng nghĩa thất bại

Nếu client timeout khi gọi dịch vụ thanh toán, kết quả có thể là:

- Provider chưa nhận yêu cầu.
- Provider đã nhận nhưng chưa xử lý xong.
- Provider đã xử lý thành công nhưng phản hồi bị mất.
- Provider từ chối nhưng client không nhận được phản hồi.

Vì vậy, trạng thái nên thể hiện `UNKNOWN` hoặc `PENDING_CONFIRMATION` khi chưa thể kết luận. Tra cứu theo idempotency key hoặc provider transaction ID trước khi gửi lại thao tác có thể tạo phí. Chỉ chuyển đơn sang `CONFIRMED` khi có bằng chứng kết quả thanh toán phù hợp.

### 5.4. Retry, bù trừ và saga

Khi một quy trình đi qua nhiều dịch vụ, không có một transaction ACID bao trùm tất cả. Hãy xác định các bước cục bộ và hành động bù. Ví dụ, nếu thanh toán bị từ chối, hệ thống có thể giải phóng reservation và chuyển đơn sang `CANCELLED`. Hành động bù là một giao dịch nghiệp vụ mới, không phải rollback lịch sử đã commit.

Hành động bù cũng phải idempotent. Chỉ reservation `ACTIVE` mới được giải phóng; nếu đã `CONSUMED` hoặc `RELEASED`, xử lý lặp phải trả kết quả phù hợp mà không cộng tồn kho lần nữa. Với kết quả thanh toán không rõ ràng, không giải phóng hàng ngay khi chưa xác minh khoản tiền có bị thu hay không; nếu đã thu tiền, cần quy trình hoàn tiền hoặc xử lý đơn theo chính sách.

## 6. Review vòng đời desired state

Với hệ thống điều khiển trạng thái, ranh giới transaction thường nằm ở từng lần ghi tài nguyên hoặc từng API của control plane, còn quy trình hội tụ kéo dài qua nhiều lần reconcile. Không thể giả định toàn bộ thay đổi tài nguyên là nguyên tử.

Khi review một controller, hãy hỏi:

1. Ai là chủ sở hữu của từng tài nguyên và trường cấu hình? Có hai controller cùng sửa một trường không?
2. Hành động tạo/cập nhật/xóa có idempotent khi reconcile lặp không?
3. Nếu tài nguyên A cập nhật thành công nhưng B thất bại, controller ghi nhận tiến độ và tiếp tục từ đâu?
4. Có cơ chế finalizer/cleanup để giải phóng tài nguyên phụ thuộc khi xóa không?
5. Drift do người vận hành sửa tay được phát hiện và xử lý thế nào?
6. Thay đổi có thể gây restart, mất kết nối, mất dữ liệu hoặc mở rộng quyền không?
7. Có health gate, timeout, retry backoff và giới hạn tốc độ để tránh vòng lặp lỗi không?

Một manifest được API server chấp nhận chỉ chứng minh yêu cầu cấu hình hợp lệ ở bước đó. Cần quan sát trạng thái `Ready`, generation đã reconcile và kết quả của từng controller trước khi tuyên bố dịch vụ đã đạt trạng thái mong muốn.

## 7. Checklist review theo từng lớp

| Lớp review | Câu hỏi phải trả lời | Bằng chứng nên có |
|---|---|---|
| State model | Trạng thái và chuyển trạng thái hợp lệ là gì? | State diagram, transition table, bất biến |
| Specification | Điều kiện, mặc định, thứ tự và phiên bản nào ảnh hưởng kết quả? | Spec diff, schema, rule priority, engine version |
| Side effects | Hàm, trigger, plugin hoặc controller nào ghi dữ liệu/gọi dịch vụ? | Danh sách capability, call graph, event/action proposal |
| Transaction | Những thay đổi nào phải commit/rollback cùng nhau? | Transaction boundary, SQL, isolation/locking strategy |
| Concurrency | Hai request đồng thời có thể phá bất biến nào? | Unique constraint, conditional update, lock/version và concurrency test |
| Retry | Điều gì xảy ra khi command/event được gửi lại? | Idempotency key, deduplication record, retry policy |
| External systems | Xử lý timeout, kết quả không rõ và tác dụng phụ đã hoàn thành thế nào? | Outbox/inbox, provider key, reconciliation và compensation |
| Observability | Có thể biết trạng thái đang ở bước nào và vì sao thất bại không? | Correlation ID, transition log, metrics, alert và trace |
| Recovery | Có thể tiếp tục, bù trừ hoặc khôi phục an toàn không? | Runbook, replay procedure, compensation plan, recovery test |

### 7.1. Phân loại phát hiện review

- **Blocker:** Có thể phá bất biến dữ liệu, gây ghi nhận sai thanh toán, cấp quyền sai hoặc tạo tác dụng phụ không thể kiểm soát. Không phát hành cho đến khi có thiết kế khắc phục.
- **High:** Retry hoặc concurrency có thể gây cập nhật trùng, mất sự kiện, tồn kho âm hay trạng thái nghiệp vụ mâu thuẫn. Cần giải quyết trước khi bật tải thực.
- **Medium:** Thiếu quan sát, xử lý timeout, giới hạn retry hoặc runbook làm sự cố khó phát hiện và phục hồi.
- **Low:** Tên trạng thái, tài liệu hoặc thông điệp lỗi chưa rõ nhưng chưa làm thay đổi tính đúng đắn của luồng.

Mỗi finding nên mô tả điều kiện kích hoạt, tác động, bằng chứng trong thiết kế, mức độ, người chịu trách nhiệm và tiêu chí đóng. Tránh ghi nhận xét chung như “cần cải thiện transaction”; hãy chỉ rõ hai thao tác nào phải nằm cùng transaction và bất biến nào đang bị đe dọa.

## 8. Bộ kiểm thử chứng minh thiết kế

Một design review tốt cần đề xuất kiểm thử có khả năng làm lộ lỗi, không chỉ kiểm tra luồng thành công.

| Loại kiểm thử | Kịch bản | Kết quả cần xác minh |
|---|---|---|
| State transition | Xác nhận đơn đã `CANCELLED` | Không thể chuyển lại `CONFIRMED` bằng một event cũ |
| Invariant | Giữ nhiều đơn cùng lúc với tồn kho thấp | `available` không âm; chỉ số reservation nhất quán |
| Concurrency | Hai request giữ đơn vị hàng cuối cùng | Tối đa một request thành công |
| Idempotency | Gửi cùng command key nhiều lần | Chỉ tạo một reservation và một yêu cầu thanh toán logic |
| Key misuse | Dùng lại key với payload khác | Request bị từ chối, không trả nhầm kết quả cũ |
| Partial failure | Ghi reservation thành công nhưng tạo outbox lỗi | Transaction rollback cả hai thay đổi |
| Delivery retry | Worker gửi event, provider xử lý nhưng phản hồi bị mất | Retry không tạo khoản thu thứ hai |
| Duplicate event | Consumer nhận cùng `PaymentSucceeded` hai lần | Đơn và reservation chỉ chuyển trạng thái một lần |
| Compensation | Thanh toán bị từ chối sau khi giữ hàng | Reservation được giải phóng đúng một lần |
| Reconcile | Controller restart giữa lúc cập nhật nhiều tài nguyên | Lần reconcile tiếp theo tiếp tục hội tụ mà không tạo tài nguyên trùng |

Kiểm thử concurrency nên chạy trên database có hành vi khóa gần với môi trường mục tiêu. H2 có ích cho kiểm thử repository, nhưng không thay thế kiểm thử cạnh tranh trên PostgreSQL, MySQL hoặc hệ quản trị production thực tế.

### 8.1. Kiểm tra tính nguyên tử bằng fault injection

Hãy chủ động làm cho từng bước thất bại: sau khi cập nhật tồn kho, trước khi insert reservation; sau khi ghi outbox, trước commit; sau khi provider xử lý, trước khi worker đánh dấu đã gửi; sau khi cập nhật order, trước khi consumer ghi receipt. Với mỗi điểm lỗi, xác định dữ liệu nào đã commit, dữ liệu nào rollback, thao tác nào được retry và thao tác nào cần bù.

Nếu không thể mô phỏng một lỗi bằng unit test, có thể dùng integration test với transaction, test double cho provider, hoặc môi trường staging có fault injection. Ghi lại trạng thái cuối cùng và các event đã phát để chứng minh hệ thống hội tụ về một kết quả hợp lệ.

## 9. Ví dụ một review finding

Giả sử pull request có đoạn xử lý:

```java
@Transactional
public void placeOrder(Order order) {
    inventoryRepository.decrease(order.getSku(), order.getQuantity());
    orderRepository.save(order);
    paymentClient.charge(order.getPaymentDetails());
    order.confirm();
    emailClient.sendConfirmation(order.getCustomerEmail());
}
```

Một review finding cụ thể có thể viết như sau:

> **Mức độ: Blocker — Gọi hệ thống thanh toán và email bên trong transaction DB.**
>
> Nếu provider đã thu tiền nhưng request timeout hoặc transaction DB rollback, trạng thái đơn và kết quả thanh toán có thể lệch nhau. Nếu email gửi thành công rồi commit thất bại, khách nhận xác nhận cho đơn chưa được lưu. Ngoài ra, transaction giữ kết nối và khóa trong suốt thời gian chờ mạng.
>
> **Yêu cầu khắc phục:** Trong transaction cục bộ, kiểm tra và giữ hàng bằng cập nhật có điều kiện, tạo order/reservation, ghi idempotency receipt và outbox event. Sau commit, worker xử lý thanh toán bằng provider idempotency key. Chỉ xác nhận đơn sau khi nhận và xác minh kết quả; phát email từ event sau khi trạng thái đã commit. Bổ sung kiểm thử provider timeout, delivery retry và duplicate webhook.

Finding này nêu rõ lỗi, điều kiện gây lỗi, tác động và thay đổi thiết kế cần có. Nó cũng giúp nhóm phát triển biết tiêu chí review đã được đáp ứng khi gửi lại pull request.

## 10. Mẫu câu hỏi dùng trong buổi design review

Trước khi phê duyệt thiết kế, yêu cầu người trình bày trả lời bằng sơ đồ hoặc ví dụ cụ thể:

1. Nguồn sự thật cho trạng thái này là database, event log hay hệ thống bên ngoài?
2. Có những trạng thái nào? Chuyển trạng thái nào bị cấm? Ai được quyền chuyển?
3. Bất biến nào phải luôn đúng? Cơ chế nào bảo vệ từng bất biến?
4. Phần nào của đặc tả chỉ đánh giá dữ liệu? Phần nào có thể ghi hoặc gọi hệ thống khác?
5. Trigger, function, plugin, lambda hoặc controller nào tạo side effect gián tiếp?
6. Các cập nhật dữ liệu nào phải commit cùng nhau? Transaction bắt đầu và kết thúc ở đâu?
7. Hai request đồng thời có thể đọc cùng một trạng thái cũ không? Cơ chế khóa hoặc version xử lý thế nào?
8. Nếu client retry, worker restart hoặc event đến lặp, điều gì ngăn tác dụng phụ xảy ra hai lần?
9. Timeout của dịch vụ ngoài được biểu diễn thành trạng thái gì? Khi nào được phép retry, tra cứu hoặc bù trừ?
10. Làm thế nào phát hiện trạng thái trung gian bị treo và khôi phục mà không làm hỏng dữ liệu?
11. Có thể replay hoặc reconcile mà không gửi lại email, thu tiền hay tạo tài nguyên trùng không?
12. Những test nào chứng minh bất biến, atomicity, idempotency và khả năng phục hồi?

Nếu câu trả lời chỉ là “framework tự xử lý”, hãy yêu cầu chỉ ra hành vi cụ thể của framework, database hoặc provider và cách kiểm chứng nó trong phiên bản đang dùng.

## 11. Tiêu chí chấp thuận thiết kế

- [ ] Có state diagram hoặc transition table cho các đối tượng chịu ảnh hưởng.
- [ ] Bất biến nghiệp vụ được viết rõ và gắn với cơ chế bảo vệ.
- [ ] Đặc tả khai báo tách biệt với các tác dụng phụ không cần thiết.
- [ ] Trigger, plugin, lambda, function và controller có side effect đã được nhận diện.
- [ ] Transaction boundary bao trùm các cập nhật cần nguyên tử.
- [ ] Có cơ chế chống race condition và bảo vệ dữ liệu khi cập nhật đồng thời.
- [ ] Command và event có thể retry được bảo vệ bằng idempotency/deduplication.
- [ ] Tác dụng phụ bên ngoài được xử lý sau commit hoặc qua quy trình điều phối phù hợp.
- [ ] Timeout, event trùng, lỗi một phần và hành động bù đã được mô tả.
- [ ] Có kiểm thử state transition, concurrency, fault injection và recovery.
- [ ] Có log, metric, trace và runbook để xác định trạng thái cũng như phục hồi.

## Kết luận

Rà soát thiết kế cho hệ thống khai báo phải đi từ trạng thái và bất biến đến hành vi thực tế của engine. Hãy xác định nơi đánh giá kết thúc, nơi tác dụng phụ bắt đầu, dữ liệu nào cần commit cùng nhau và cách hệ thống xử lý retry, cạnh tranh, timeout cùng lỗi một phần. Khi các ranh giới này được thể hiện rõ trong thiết kế và được kiểm thử, hệ thống có thể giữ trạng thái nhất quán ngay cả khi quy trình trải qua nhiều thành phần và nhiều lần thực thi.
