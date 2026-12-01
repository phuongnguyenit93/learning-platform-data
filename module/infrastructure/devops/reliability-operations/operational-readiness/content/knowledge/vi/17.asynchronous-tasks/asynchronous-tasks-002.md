# Xác định yêu cầu về thứ tự, thời hạn và khả năng xử lý lặp

Tác vụ bất đồng bộ giúp dịch vụ tách thời gian tiếp nhận yêu cầu khỏi thời gian hoàn thành công việc. API có thể xác nhận đã nhận một yêu cầu, sau đó worker xử lý message, cập nhật dữ liệu hoặc gọi hệ thống phụ thuộc. Cách tổ chức này tăng khả năng hấp thụ tải và cô lập lỗi, nhưng cũng tạo ra những câu hỏi vận hành quan trọng: các tác vụ có phải chạy theo thứ tự không, một tác vụ còn hữu ích trong bao lâu, điều gì xảy ra khi message đến trễ hoặc lặp lại, và làm sao bảo đảm xử lý lại không tạo ra side effect trùng?

Trong đánh giá Operational Readiness Review (ORR), đội ngũ cần xác định các yêu cầu đó theo nghiệp vụ và chứng minh chúng được thực thi trong hệ thống. Không phải mọi message đều cần thứ tự toàn cục; cũng không phải mọi tác vụ đều có cùng thời hạn. Một sự kiện cập nhật hồ sơ có thể cần giữ thứ tự theo từng khách hàng, trong khi email thông báo có thể xử lý độc lập. Một lệnh đặt chỗ có thể hết hiệu lực sau vài phút, còn yêu cầu đối soát tài chính có thể phải được giữ và xử lý dù đã trễ. Một worker có thể nhận cùng message nhiều lần, vì vậy tính lặp an toàn phải được thiết kế ngay từ đầu.

Với DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, mục tiêu là chứng minh luồng bất đồng bộ có hành vi xác định khi tải tăng, consumer restart, broker redeliver, dependency timeout và message đến ngoài thứ tự. Service owner, đội phát triển và vận hành cần thống nhất thứ tự cần bảo vệ, deadline/SLA, chính sách hết hạn, idempotency boundary, cách xử lý message lỗi và bằng chứng theo dõi. Những yêu cầu này phải được phản ánh trong contract, cấu hình broker, logic consumer, dashboard, alert và runbook.

## 1. Xác định ngữ nghĩa của một tác vụ bất đồng bộ

### 1.1. Message, command và event

Một message có thể đại diện cho command hoặc event:

- **Command** yêu cầu một hành động được thực hiện, ví dụ `ReserveInventory` hoặc `SendInvoice`.
- **Event** thông báo một điều đã xảy ra, ví dụ `OrderPlaced` hoặc `PaymentCaptured`.
- **Scheduled task** yêu cầu thực hiện công việc vào hoặc sau một thời điểm, ví dụ nhắc gia hạn hoặc đóng phiên hết hạn.
- **Work item** đại diện cho một đơn vị xử lý trong queue, ví dụ tạo thumbnail, import một file hoặc tính báo cáo.

Phân biệt loại message giúp xác định hành vi khi đến trễ, lặp hoặc không còn hợp lệ. Command có thể cần từ chối nếu trạng thái nghiệp vụ đã thay đổi; event thường cần được ghi nhận dù consumer nhận muộn; scheduled task có thể bị bỏ qua nếu deadline đã qua và hành động không còn ý nghĩa.

### 1.2. Xác định đơn vị nghiệp vụ và trạng thái

Trước khi chọn broker hoặc cấu hình retry, xác định tác vụ đại diện cho điều gì và trạng thái nghiệp vụ nào bị thay đổi. Ví dụ, `CapturePayment` tác động tới một payment attempt; `OrderShipped` cập nhật trạng thái giao hàng; `GenerateReport` tạo một artifact cho một kỳ báo cáo.

Mỗi tác vụ nên có định danh ổn định, loại tác vụ, aggregate/entity liên quan, thời điểm phát sinh, thời hạn nếu có, version schema và thông tin tương quan. Không dùng một message ID ngẫu nhiên mới mỗi lần producer retry nếu cần nhận diện cùng một ý định nghiệp vụ.

### 1.3. Tách thời điểm phát sinh và thời điểm xử lý

Hai timestamp thường cần phân biệt:

- **Event time:** thời điểm sự kiện hoặc ý định nghiệp vụ xảy ra.
- **Processing time:** thời điểm consumer thực sự bắt đầu hoặc hoàn tất xử lý.

Khoảng cách giữa hai thời điểm phản ánh queue delay và năng lực xử lý. Nếu chỉ ghi processing time, đội vận hành khó nhận ra message đã nằm trong queue quá lâu. Với sự kiện đến trễ hoặc replay, event time cũng giúp xác định thứ tự nghiệp vụ tốt hơn thời điểm consumer nhận message.

Nên lưu thêm `published_at`, `received_at` hoặc `processed_at` khi cần đo từng giai đoạn. Đồng hồ giữa các hệ thống có thể lệch; nếu yêu cầu thứ tự nghiêm ngặt, ưu tiên sequence/version được cấp từ nguồn có thẩm quyền thay vì chỉ so timestamp.

## 2. Xác định yêu cầu về thứ tự xử lý

### 2.1. Thứ tự toàn cục, theo khóa hay không cần thứ tự

Không có một mức ordering phù hợp cho mọi tác vụ. Có thể phân loại:

| Mức yêu cầu | Ý nghĩa | Ví dụ |
|---|---|---|
| Không yêu cầu thứ tự | Các message độc lập, xử lý song song được | Tạo thumbnail cho nhiều ảnh độc lập |
| Thứ tự theo entity/key | Các message của cùng một entity phải theo thứ tự; entity khác nhau chạy song song | Cập nhật trạng thái từng đơn hàng hoặc tài khoản |
| Thứ tự theo partition | Message trong cùng partition có thứ tự; partition khác độc lập | Event stream phân vùng theo customer ID |
| Thứ tự toàn cục | Tất cả message phải theo một chuỗi duy nhất | Một số quy trình ledger hoặc điều phối tuần tự đặc thù |

Thứ tự toàn cục thường giới hạn throughput và khả năng scale. Chỉ chọn khi quy tắc nghiệp vụ thực sự yêu cầu. Nhiều hệ thống chỉ cần bảo vệ thứ tự trong cùng aggregate hoặc business key.

### 2.2. Xác định khóa ordering

Ordering key cần đại diện cho phạm vi mà các thao tác có quan hệ phụ thuộc. Ví dụ:

- `order_id` cho vòng đời một đơn hàng.
- `account_id` cho các thay đổi số dư một tài khoản.
- `customer_id` cho cập nhật hồ sơ khách hàng.
- `shipment_id` cho các sự kiện vận chuyển cùng lô.

Khóa quá rộng làm giảm song song: dùng một `tenant_id` cho mọi công việc của tenant có thể khiến một tenant lớn trở thành điểm nghẽn. Khóa quá hẹp có thể cho phép hai thao tác xung đột chạy đồng thời. Chọn khóa dựa trên invariant nghiệp vụ, không chỉ dựa vào trường dễ lấy nhất.

### 2.3. Ordering trong queue và partition

Một số broker bảo đảm thứ tự trong một queue hoặc partition, nhưng thứ tự đó thường chỉ áp dụng trong phạm vi broker xác định và có điều kiện. Khi nhiều producer gửi song song, nhiều partition được xử lý đồng thời hoặc consumer chạy nhiều worker, thứ tự hoàn tất có thể khác thứ tự nhận.

Phải phân biệt:

- Thứ tự producer tạo message.
- Thứ tự broker chấp nhận và lưu message.
- Thứ tự consumer nhận message.
- Thứ tự consumer bắt đầu xử lý.
- Thứ tự side effect được commit.
- Thứ tự sự kiện được quan sát ở hệ thống downstream.

Broker có thể giữ thứ tự nhận nhưng ứng dụng vẫn hoàn tất message sau trước nếu xử lý song song. Nếu yêu cầu nghiệp vụ là commit theo thứ tự, cần serialize xử lý theo key hoặc dùng version/sequence để phát hiện và chặn cập nhật sai thứ tự.

### 2.4. Sequence number và version

Với một entity, producer có thể phát sequence tăng dần hoặc aggregate version. Consumer lưu version mới nhất đã áp dụng và chỉ chấp nhận sự kiện phù hợp.

Ví dụ:

```text
Order O-42
  version 7: OrderPlaced
  version 8: PaymentAuthorized
  version 9: OrderPacked
```

Nếu consumer nhận version 9 trước version 8, có thể giữ version 9 trong trạng thái chờ, truy xuất trạng thái mới nhất từ nguồn chuẩn hoặc áp dụng snapshot nếu contract cho phép. Không nên tự động áp dụng event đến muộn rồi ghi đè trạng thái mới hơn.

Sequence phải có phạm vi rõ: sequence theo aggregate, partition hay toàn hệ thống. Cần xử lý reset, migration, event bị mất và hai producer cùng cấp version. Với các hệ thống quan trọng, sequence/version nên được cấp bởi nguồn dữ liệu có thẩm quyền và cập nhật nguyên tử với thay đổi nghiệp vụ.

### 2.5. Xử lý out-of-order events

Khi event đến ngoài thứ tự, consumer cần một chính sách rõ:

- **Buffer and wait:** giữ event đến sớm cho tới khi nhận đủ sequence còn thiếu, với giới hạn thời gian và dung lượng.
- **Reject/defer:** từ chối tạm thời để broker retry sau, nếu broker và retry policy phù hợp.
- **Fetch current state:** đọc trạng thái mới nhất từ nguồn chuẩn rồi tính toán lại, nếu event chỉ là tín hiệu thay đổi.
- **Version guard:** bỏ qua event cũ hơn version đã áp dụng, nếu event có thể được thay thế bởi trạng thái mới hơn.
- **Compensate:** thực hiện hành động bù nếu event muộn đã gây side effect không thể đảo ngược.

Chính sách phải phù hợp với semantics. Không thể bỏ qua event cũ nếu nó đại diện cho một giao dịch tài chính độc lập cần ghi nhận. Ngược lại, một event cập nhật cache có thể bị bỏ qua nếu snapshot mới hơn đã được áp dụng.

### 2.6. Ordering và concurrency

Nếu cùng một key có thể được xử lý bởi nhiều worker, cần cơ chế bảo đảm chỉ một thao tác ghi có hiệu lực tại một thời điểm hoặc phát hiện xung đột. Có thể dùng partition affinity, per-key lock, optimistic version check hoặc state machine có compare-and-set.

Lock trong bộ nhớ của một process không đủ khi có nhiều instance. Distributed lock cần lease, timeout và fencing để worker cũ không tiếp tục ghi sau khi quyền xử lý đã chuyển sang worker khác. Với nhiều hệ thống, optimistic concurrency bằng version thường dễ kiểm chứng hơn lock dài hạn.

## 3. Xác định thời hạn và độ trễ chấp nhận được

### 3.1. Deadline, SLA và TTL là các khái niệm khác nhau

- **Deadline:** thời điểm muộn nhất mà một tác vụ cần hoàn tất để còn có giá trị nghiệp vụ.
- **SLA/SLO về xử lý:** mục tiêu đo lường tỷ lệ hoặc thời gian hoàn tất trong một khoảng thời gian.
- **TTL (time to live):** thời gian message hoặc dữ liệu được phép tồn tại trước khi hết hạn theo chính sách lưu trữ.
- **Retention:** thời gian broker hoặc hệ thống lưu giữ message, có thể khác với thời hạn nghiệp vụ.
- **Visibility/lease timeout:** khoảng thời gian một message đang được consumer giữ để xử lý trước khi có thể được giao lại.

Không nên dùng TTL làm deadline nghiệp vụ một cách máy móc. Message hết retention có thể bị xóa trước khi được xử lý; deadline qua có thể yêu cầu bỏ qua hành động; nhưng một số event vẫn cần lưu để audit hoặc đối soát dù không còn cần thực hiện tác vụ ban đầu.

### 3.2. Phân loại theo mức độ nhạy thời gian

| Loại tác vụ | Ví dụ | Yêu cầu thời gian |
|---|---|---|
| Real-time/near-real-time | Xác nhận thanh toán, cấp quyền sau đăng ký | Độ trễ thấp, cảnh báo nhanh khi queue lag tăng |
| Time-sensitive | Giữ chỗ, mã xác thực, nhắc xác nhận | Phải hoàn tất trước deadline hoặc hết hiệu lực |
| Bounded-latency | Gửi email, đồng bộ search index | Có cửa sổ hoàn tất được định nghĩa |
| Batch/windowed | Tổng hợp báo cáo, đối soát cuối ngày | Hoàn tất trước thời điểm chốt hoặc cửa sổ tiếp theo |
| Best-effort | Tạo thumbnail phụ, cập nhật thống kê không thiết yếu | Có thể trễ hoặc bỏ qua theo policy |
| Durable/audit-critical | Ghi nhận giao dịch hoặc sự kiện kiểm toán | Không được âm thầm bỏ; cần giữ và xử lý/đối soát dù trễ |

Phân loại giúp chọn queue, priority, retry, retention và alert phù hợp. Một queue chung cho mọi loại công việc có thể khiến tác vụ best-effort chiếm chỗ của tác vụ time-sensitive.

### 3.3. Tính deadline còn lại

Deadline nên được gắn với thời điểm tuyệt đối hoặc được tính từ thời điểm nghiệp vụ. Khi consumer nhận message, tính thời gian còn lại:

```text
remaining_time = deadline_at - current_time
```

Nếu `remaining_time` nhỏ hơn thời gian xử lý dự kiến hoặc đã âm, consumer cần áp dụng chính sách hết hạn. Không nên bắt đầu một thao tác tốn tài nguyên nếu chắc chắn không thể hoàn thành đúng hạn và kết quả không còn hữu ích.

Với tác vụ có nhiều bước, chia deadline thành ngân sách cho queue wait, xử lý, gọi dependency và retry. Đặt timeout từng bước sao cho tổng thời gian không vượt deadline nghiệp vụ.

### 3.4. Event time và late arrival

Message có thể đến trễ do producer retry, broker backlog, network partition hoặc replay. Consumer cần biết event time và deadline để phân biệt “đến trễ nhưng vẫn cần xử lý” với “đã hết giá trị”.

Ví dụ, một event `PaymentCaptured` đến muộn vẫn cần ghi nhận và đối soát, trong khi command `ReserveSeat` có thể không còn hợp lệ sau giờ bắt đầu sự kiện. Cùng một queue delay nhưng chính sách xử lý khác nhau theo loại message.

### 3.5. TTL, expiry và dead-letter

TTL có thể được cấu hình ở broker, queue, message hoặc tầng ứng dụng. Hành vi hết hạn tùy công nghệ: message có thể bị xóa, chuyển sang dead-letter queue hoặc chỉ được đánh dấu hết hạn khi consumer đọc. Cần xác minh chính xác semantics của nền tảng đang dùng.

Nếu message hết hạn bị xóa âm thầm, đội vận hành có thể không biết tác vụ bị bỏ. Với công việc quan trọng, nên có metric/alert cho expired message và quy trình xử lý ngoại lệ. Với event audit-critical, retention phải đủ dài và không phụ thuộc duy nhất vào TTL của queue xử lý.

## 4. Thiết kế idempotency cho khả năng xử lý lặp

### 4.1. Vì sao message có thể được giao nhiều lần?

Hệ thống queue thường ưu tiên khả năng giao lại khi không chắc consumer đã hoàn tất. Message có thể được giao lặp khi:

- Consumer xử lý xong nhưng crash trước khi ack.
- Ack gửi đi nhưng phản hồi bị mất.
- Visibility timeout hoặc lease hết hạn trong lúc xử lý.
- Consumer mất kết nối hoặc bị rebalance.
- Producer retry sau khi publish thành công nhưng không nhận được xác nhận.
- Operator replay message để khôi phục hoặc điều tra.
- Broker redelivery sau failover hoặc phục hồi node.

Vì vậy, nhiều hệ thống thực tế cung cấp semantics at-least-once. Consumer cần giả định cùng một ý định nghiệp vụ có thể xuất hiện nhiều lần và bảo vệ side effect.

### 4.2. Idempotency key

Idempotency key là định danh ổn định cho một thao tác nghiệp vụ. Nó cho phép consumer nhận ra một yêu cầu đã được xử lý hoặc đang được xử lý.

Ví dụ:

```text
idempotency_key = "capture-payment:payment-attempt-83421"
```

Không dùng message delivery attempt ID làm idempotency key nếu mỗi lần redelivery tạo attempt ID mới. Key nên được tạo từ business operation hoặc được producer lưu bền vững và tái sử dụng khi publish retry.

### 4.3. Lưu dấu xử lý nguyên tử

Một bảng inbox/processed-message có thể lưu message ID hoặc idempotency key cùng kết quả xử lý:

```sql
CREATE TABLE processed_message (
    consumer_name TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    result_reference TEXT,
    PRIMARY KEY (consumer_name, idempotency_key)
);
```

Nếu side effect và bản ghi processed nằm trong cùng database, có thể thực hiện trong một transaction:

```sql
BEGIN;

INSERT INTO processed_message (consumer_name, idempotency_key)
VALUES (:consumer_name, :idempotency_key)
ON CONFLICT DO NOTHING;

-- Chỉ tiếp tục business update nếu INSERT thực sự tạo bản ghi mới.
-- Cập nhật trạng thái nghiệp vụ trong cùng transaction.

COMMIT;
```

Đoạn SQL là mẫu khái niệm; ứng dụng phải kiểm tra row count/returning result để biết message đã được xử lý trước đó hay chưa. Nếu ghi dấu processed và side effect không nằm trong cùng transaction, vẫn có cửa sổ lỗi khiến một bên thành công còn bên kia thất bại.

### 4.4. Idempotency không chỉ là bỏ qua duplicate

Nếu lần đầu xử lý thất bại giữa chừng, việc thấy idempotency key trong bảng không nhất thiết có nghĩa nghiệp vụ đã hoàn tất. Có thể cần trạng thái `STARTED`, `COMPLETED`, `FAILED_RETRYABLE` hoặc lease. Cần thiết kế state machine để phân biệt đã nhận, đang xử lý, đã commit và cần retry.

Nếu cùng key được gửi với payload khác, không được âm thầm coi là duplicate hợp lệ. So sánh payload hash hoặc business parameters và đưa conflict vào xử lý. Một idempotency key chỉ đại diện cho một ý định với nội dung nhất quán.

### 4.5. Side effect ngoài transaction

Gọi payment provider, gửi email, SMS hoặc API đối tác không thể được rollback bằng transaction database nội bộ. Dùng idempotency key mà nhà cung cấp hỗ trợ; lưu operation reference; tra cứu trạng thái sau timeout trước khi gửi lại.

Nếu nhà cung cấp không hỗ trợ idempotency, cần một quy trình đối soát và giới hạn retry. Không giả định timeout đồng nghĩa lời gọi chưa xảy ra. Có thể request đã được thực hiện nhưng response bị mất.

### 4.6. Retention của idempotency record

Idempotency record phải được giữ ít nhất trong khoảng thời gian message có thể redeliver, replay hoặc được gửi lại từ client. Nếu xóa record quá sớm, một message cũ có thể được xử lý như mới. Với giao dịch tài chính hoặc tác vụ audit-critical, thời hạn lưu có thể cần dài hơn nhiều so với retention của queue.

Định nghĩa retention theo nghiệp vụ, khả năng replay và yêu cầu kiểm toán. Có thể archive key/result reference sau khi hết cửa sổ xử lý nóng, nhưng phải giữ khả năng ngăn lặp trong toàn bộ thời hạn cần thiết.

## 5. Producer, publish retry và transactional outbox

### 5.1. Vấn đề dual write

Một producer có thể cập nhật database rồi publish message. Nếu database commit thành công nhưng publish thất bại, downstream không biết thay đổi đã xảy ra. Nếu publish thành công nhưng database rollback, consumer có thể nhận event không tương ứng với trạng thái nguồn.

Đây là dual-write problem. Retry publish đơn thuần không giải quyết mọi trường hợp vì producer có thể không biết lần publish trước đã được broker chấp nhận hay chưa.

### 5.2. Transactional outbox

Transactional outbox ghi thay đổi nghiệp vụ và một bản ghi outbox trong cùng transaction database. Một publisher riêng đọc outbox và gửi message tới broker. Khi publish thành công, outbox record được đánh dấu đã phát.

```text
BEGIN DATABASE TRANSACTION
  update order state
  insert outbox event with stable event_id
COMMIT

Outbox publisher:
  read pending outbox rows
  publish event_id + payload
  mark published after broker confirmation
```

Publisher có thể phát lặp nếu broker đã nhận message nhưng xác nhận bị mất. Vì vậy consumer vẫn cần idempotency. Outbox giúp bảo đảm ý định phát event được lưu cùng thay đổi nguồn, nhưng không tự tạo exactly-once end-to-end.

### 5.3. Producer retry và stable event identity

Nếu producer retry publish, giữ nguyên event ID và business operation ID. Không tạo event mới cho mỗi lần thử nếu đó là cùng một thay đổi. Ghi attempt count, lần publish gần nhất và trạng thái xác nhận.

Nếu producer tạo event từ batch, cần biết batch nào đã publish, event nào còn pending và cách resume. Dùng outbox hoặc manifest có checkpoint để không bỏ sót message khi process restart.

## 6. Retry, backoff và giới hạn xử lý

### 6.1. Phân loại lỗi

Không phải lỗi nào cũng nên retry:

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| Transient | Timeout, reset connection, service tạm unavailable | Retry có giới hạn với backoff và jitter |
| Throttling | HTTP 429, broker quota, rate limit | Tôn trọng retry-after, giảm tốc hoặc giãn tải |
| Dependency outage | Database hoặc API ngoài mất kết nối | Circuit breaker, pause hoặc retry theo policy |
| Validation/permanent | Payload thiếu trường, schema sai, trạng thái không hợp lệ | Không retry liên tục; quarantine hoặc dead-letter |
| Conflict/out-of-order | Version cũ, trạng thái đã tiến tới bước sau | Fetch current state, defer hoặc áp dụng conflict policy |
| Permission/configuration | Credential hết hạn, topic/role sai | Dừng và chuyển owner xử lý; không retry mù quáng |
| Unknown outcome | Timeout sau side effect có thể đã commit | Tra idempotency/operation status trước khi retry |

### 6.2. Exponential backoff và jitter

Retry ngay lập tức có thể khiến nhiều consumer cùng dồn tải vào dependency vừa phục hồi. Exponential backoff tăng khoảng chờ theo số lần thử; jitter thêm độ ngẫu nhiên để phân tán các lần retry.

Ví dụ công thức minh họa:

```text
delay = random(0, min(max_delay, base_delay * 2^attempt))
```

Đặt giới hạn `max_attempts`, `max_delay` và tổng thời gian retry. Với deadline, lần retry tiếp theo chỉ nên diễn ra nếu còn đủ thời gian và tác vụ vẫn có giá trị. Một số provider yêu cầu tôn trọng `Retry-After`; policy cần ưu tiên contract của dependency.

### 6.3. Retry budget và retry amplification

Retry budget giới hạn phần tải phát sinh do retry. Nếu mỗi tầng trong chuỗi gọi đều retry nhiều lần, một request có thể tạo hàng chục hoặc hàng trăm lời gọi downstream. Chọn một tầng chịu trách nhiệm retry chính hoặc phối hợp budget giữa các tầng.

Theo dõi retry rate, attempts per message, age of oldest message và tỷ lệ thành công sau retry. Retry cao kéo dài thường là tín hiệu lỗi gốc chưa được xử lý, không phải trạng thái bình thường.

### 6.4. Visibility timeout và lease

Với queue có visibility timeout, message đang được consumer xử lý sẽ tạm ẩn khỏi consumer khác. Nếu thời gian xử lý vượt timeout, message có thể được giao lại trong khi worker đầu vẫn chạy. Điều này tạo concurrent duplicate.

Đặt timeout dựa trên phân phối thời gian xử lý và gia hạn lease khi cần. Gia hạn phải có giới hạn và không được dùng để giữ message vô hạn. Consumer vẫn cần idempotency vì worker có thể crash hoặc mất lease.

### 6.5. Retry có thể làm sai thứ tự

Nếu message A lỗi và được đưa sang retry queue, message B cùng key có thể được xử lý trước. Khi ordering là bắt buộc, phải giữ thứ tự bằng partition pause, per-key sequencing hoặc state/version guard. Không tách retry sang queue độc lập mà không xem xét tác động ordering.

## 7. Deadline, expiry và chính sách khi quá hạn

### 7.1. Xác định hành vi hết hạn theo loại tác vụ

Khi deadline đã qua, có thể:

- Bỏ qua command không còn hiệu lực và ghi nhận lý do hết hạn.
- Thực hiện tác vụ bù hoặc thông báo thất bại cho người yêu cầu.
- Xử lý muộn vì tính đầy đủ dữ liệu quan trọng hơn thời hạn.
- Đưa vào hàng đợi ưu tiên thấp để đối soát.
- Chuyển sang manual review nếu tác động nghiệp vụ cần quyết định.

Không xóa message quan trọng chỉ vì quá hạn. Có thể không còn cần thực hiện hành động ban đầu, nhưng vẫn cần lưu sự kiện để audit hoặc reconciliation.

### 7.2. Deadline propagation

Khi một tác vụ gọi nhiều dependency, truyền deadline hoặc remaining budget xuống các bước. Nếu còn 2 giây, không gọi một dependency có timeout 10 giây rồi tiếp tục retry. Mỗi bước phải kiểm tra ngân sách còn lại và kết thúc đúng policy.

Không truyền một deadline tuyệt đối dựa trên đồng hồ client không đáng tin cậy mà không kiểm tra. Có thể truyền thời điểm UTC do service có thẩm quyền tạo, kèm validation về phạm vi và clock skew.

### 7.3. Queue delay và oldest-message age

Queue depth cho biết số lượng message đang chờ nhưng không nói trực tiếp message cũ nhất đã chờ bao lâu. Queue có ít message nhưng một message quan trọng bị kẹt lâu vẫn có thể vi phạm deadline. Theo dõi age of oldest message, event-to-process latency và tỷ lệ hoàn tất trong deadline.

Với batch queue, age cần được tính theo timestamp đáng tin cậy và phân biệt message đang retry, delayed hoặc scheduled trong tương lai. Không coi message được lên lịch chưa tới hạn là backlog trễ.

## 8. Dead-letter queue và xử lý ngoại lệ

### 8.1. Khi nào đưa message vào DLQ?

Dead-letter queue (DLQ) lưu message không thể xử lý theo policy thông thường, ví dụ payload không hợp lệ, số lần retry vượt giới hạn hoặc lỗi nghiệp vụ cần con người quyết định. DLQ không phải nơi xóa bỏ trách nhiệm xử lý.

Mỗi message vào DLQ cần có reason code, error category, attempt count, first/last failure time, source queue, schema version và correlation ID. Bảo vệ payload theo phân loại dữ liệu; tránh lưu secret hoặc dữ liệu cá nhân không cần thiết.

### 8.2. Phân biệt retry queue và DLQ

Retry queue dùng cho lỗi có thể tạm thời và có kế hoạch thử lại. DLQ dành cho message đã hết retry hoặc cần điều tra. Nếu mọi lỗi đều đưa thẳng vào DLQ, hệ thống có thể tạo nhiều công việc thủ công không cần thiết. Nếu retry vô hạn, message lỗi có thể chiếm tài nguyên và gây vòng lặp.

### 8.3. Redrive có kiểm soát

Trước khi redrive message từ DLQ:

1. Xác định nguyên nhân lỗi đã được khắc phục.
2. Xác minh payload và schema còn hợp lệ.
3. Kiểm tra message đã có side effect một phần hay chưa.
4. Xác định idempotency key và ordering key.
5. Chọn phạm vi, tốc độ và cửa sổ redrive.
6. Theo dõi retry, queue age, downstream load và kết quả nghiệp vụ.
7. Đối soát sau redrive và lưu người phê duyệt.

Không redrive toàn bộ DLQ cùng lúc nếu có thể tạo tải đột biến hoặc đảo thứ tự. Có thể cần sửa payload, replay qua phiên bản consumer mới hoặc chuyển sang quy trình bù.

### 8.4. DLQ có owner và retention

Mỗi DLQ cần owner, alert, dashboard, retention, quy trình phân loại và thời hạn xử lý. Đặt cảnh báo theo số message mới, age oldest message và tốc độ tăng. DLQ không được trở thành kho lưu vô thời hạn không ai chịu trách nhiệm.

## 9. Kết hợp ordering, deadline và idempotency

Ba yêu cầu có thể xung đột. Ví dụ, message A cần xử lý trước B nhưng A bị lỗi tạm thời; nếu chờ A, B có thể trễ deadline. Nếu bỏ A để xử lý B, trạng thái entity có thể sai. Nếu retry A nhiều lần, duplicate side effect có thể xảy ra.

Thiết kế cần quy định ưu tiên:

| Tình huống | Quyết định cần có |
|---|---|
| Message cũ lỗi, message mới cùng key đang chờ | Giữ thứ tự, defer message mới hoặc cho phép skip theo state machine |
| Message đến sau deadline | Bỏ, xử lý muộn, compensation hay manual review |
| Duplicate tới trong lúc lần đầu đang xử lý | Dùng lease/lock/version và idempotency state để tránh chạy đồng thời |
| Event version thấp hơn trạng thái hiện tại | Bỏ qua, lưu audit hoặc yêu cầu reconciliation |
| Retry sắp vượt deadline | Dừng retry và chuyển policy hết hạn |
| Redrive DLQ có nhiều message cùng key | Replay theo sequence hoặc kiểm tra version trước khi áp dụng |

Không thể giải quyết mọi trường hợp chỉ bằng cấu hình broker. Consumer cần state machine và invariant nghiệp vụ để quyết định hành động hợp lệ.

## 10. Ví dụ: xử lý sự kiện đơn hàng và thanh toán

Giả sử Order service phát ba event cho một đơn hàng: `OrderPlaced` version 1, `PaymentAuthorized` version 2 và `OrderPacked` version 3. Các event được partition theo `order_id` để giữ thứ tự nhận trong cùng đơn. Consumer cập nhật trạng thái đơn và phát sự kiện sang kho vận.

**Yêu cầu ordering:** các event của cùng order phải áp dụng theo version tăng dần. Hai order khác nhau có thể xử lý song song. Consumer lưu `last_applied_version` cho từng order và không áp dụng version thấp hơn hoặc bỏ qua version bị thiếu mà chưa có policy.

**Yêu cầu deadline:** `OrderPlaced` cần được xử lý gần real-time để bắt đầu thanh toán; `PaymentAuthorized` cần cập nhật trước khi hết thời hạn giữ hàng; `OrderPacked` có thể xử lý trong cửa sổ vận hành kho. Deadline được lưu theo thời điểm nghiệp vụ, không suy ra chỉ từ lúc consumer nhận message.

**Yêu cầu idempotency:** mỗi event có `event_id` ổn định; thao tác thanh toán dùng `payment_attempt_id` làm idempotency key với provider. Consumer lưu inbox/processed state cùng cập nhật database trong transaction. Nếu provider timeout, consumer tra trạng thái payment attempt trước khi gửi lại.

**Tình huống out-of-order:** consumer nhận version 3 trước version 2 do retry queue. Nó không đánh dấu đơn đã packed nếu điều kiện payment chưa được xác nhận. Có thể defer version 3, truy xuất trạng thái chuẩn hoặc đưa vào conflict handling tùy contract. Khi version 2 đến, xử lý theo trình tự rồi tiếp tục version 3.

**Tình huống duplicate:** consumer commit database xong nhưng crash trước ack. Broker giao lại event version 2. Inbox key cho biết event đã commit; consumer xác nhận duplicate và ack mà không gọi provider lần nữa.

**Tình huống quá hạn:** command giữ hàng hết deadline có thể được đánh dấu expired và giải phóng reservation. Event xác nhận payment vẫn cần được lưu để đối soát và có thể cần compensation nếu tiền đã thu sau khi reservation hết hạn.

**Bằng chứng:** nhóm diễn tập duplicate delivery, version 3 đến trước version 2, provider timeout sau side effect, consumer restart và queue backlog. Đo event-to-process latency, oldest message age, retry count, duplicate suppression và số giao dịch cần reconciliation.

## 11. Quan sát và cảnh báo cho ordering, deadline và idempotency

### 11.1. Metrics về thứ tự

Theo dõi:

- Số event bị phát hiện out-of-order theo consumer và loại event.
- Version gap hoặc sequence gap theo partition/entity ở dạng tổng hợp.
- Số message đang chờ predecessor và tuổi của message chờ lâu nhất.
- Số conflict do version cũ hoặc trạng thái không hợp lệ.
- Thời gian xử lý theo key/partition và mức skew giữa các partition.

Không đưa từng entity ID vào metric label nếu cardinality không được kiểm soát. Dùng logs/traces có định danh đã bảo vệ để điều tra trường hợp cụ thể.

### 11.2. Metrics về deadline

Theo dõi event-to-process latency, tỷ lệ hoàn tất trong deadline, số message expired, deadline miss theo loại tác vụ và age of oldest eligible message. Phân biệt message chưa đến thời điểm chạy với message đã quá hạn.

Alert nên dựa trên tỷ lệ vi phạm và mức độ nghiệp vụ, không chỉ queue depth. Với tác vụ thanh toán hoặc reservation, một số lượng nhỏ deadline miss có thể nghiêm trọng hơn nhiều message best-effort chờ lâu.

### 11.3. Metrics về idempotency và retry

Theo dõi duplicate delivery, duplicate suppressed, idempotency conflict, retry attempts, retry exhaustion, unknown outcome, DLQ ingress và redrive success. Tỷ lệ duplicate tăng đột biến có thể chỉ ra ack timeout, worker xử lý quá lâu hoặc broker/network có vấn đề.

Không coi duplicate suppression cao là hoàn toàn tốt. Nó có thể che một producer đang publish lặp quá nhiều. Theo dõi cả nguồn phát và kết quả consumer.

### 11.4. Trace và correlation

Trace có thể nối producer publish, broker receive, consumer process và dependency call. Ghi message ID hoặc correlation ID trong trace/log theo policy, nhưng tránh đưa ID duy nhất vào metric label. Với message retry, có thể giữ trace link hoặc causal link để liên kết lần xử lý trước và sau.

### 11.5. Dashboard vận hành

Dashboard nên có queue depth, oldest eligible age, throughput, processing latency, deadline success rate, retry rate, DLQ, duplicate suppression, partition lag và dependency error. Tách theo service, queue, message type và priority với label set hữu hạn.

## 12. Kiểm thử yêu cầu trước production

### 12.1. Kiểm thử ordering

- Gửi nhiều message cùng key và xác minh thứ tự commit.
- Gửi message của nhiều key để xác minh song song không gây xung đột.
- Tạo delay/retry cho message trước và quan sát message sau.
- Gửi duplicate và out-of-order event có sequence gap.
- Restart consumer hoặc rebalance partition khi đang xử lý.
- Xác minh state/version guard và chính sách conflict.

### 12.2. Kiểm thử deadline và expiry

- Tạo message còn nhiều thời gian và xác minh hoàn tất bình thường.
- Tạo message gần deadline với dependency chậm.
- Tạo message đã quá hạn trước khi consumer nhận.
- Xác minh TTL/expiry thực tế của broker và hành vi DLQ.
- Kiểm tra retry dừng đúng lúc khi không còn deadline budget.
- Đo tỷ lệ hoàn tất đúng hạn dưới tải bình thường và tải đỉnh.

### 12.3. Kiểm thử idempotency

- Gửi cùng message nhiều lần liên tiếp.
- Crash consumer sau commit nhưng trước ack.
- Làm mất response sau khi dependency có thể đã thực hiện side effect.
- Gửi cùng idempotency key với payload khác để kiểm tra conflict.
- Replay message từ DLQ hoặc từ lịch sử broker.
- Xác minh record idempotency còn tồn tại trong suốt cửa sổ replay.

### 12.4. Kiểm thử tải và phục hồi

Tăng producer rate, giảm consumer capacity, làm dependency chậm và khôi phục dần. Kiểm tra backlog có drain được không, retry có tạo amplification không, deadline miss có tăng không và thứ tự theo key có được giữ. Đo capacity khi một worker hoặc node mất và xác minh partition không bị kẹt vĩnh viễn.

Mỗi thử nghiệm cần baseline, giả thuyết, tiêu chí đạt, điều kiện dừng và người giám sát. Không dùng message hoặc credential production thật để tạo lỗi thử nghiệm ngoài phạm vi đã phê duyệt.

## 13. Runbook khi queue hoặc consumer gặp sự cố

Runbook cần hướng dẫn người trực:

1. Xác định queue/topic, message type, partition và service owner bị ảnh hưởng.
2. Kiểm tra oldest message age, backlog, throughput, retry và dependency health.
3. Xác định message đang chậm do capacity, ordering key nóng, poison record hay dependency.
4. Quyết định tăng consumer, giảm producer, pause partition hoặc bật backpressure.
5. Kiểm tra deadline và chính sách expiry trước khi replay hoặc redrive.
6. Xác minh idempotency state trước khi retry các message có side effect.
7. Kiểm tra DLQ và phân loại lỗi; không redrive toàn bộ khi chưa đánh giá tải.
8. Đối soát trạng thái nghiệp vụ sau phục hồi.
9. Ghi timeline, quyết định, message count và owner cho ngoại lệ còn lại.

Nếu ordering theo key là bắt buộc, runbook phải nêu cách xử lý một key bị kẹt mà không làm dừng mọi key khác. Nếu deadline đã qua, người trực cần biết tác vụ nào có thể bỏ, tác vụ nào phải xử lý muộn và tác vụ nào cần nghiệp vụ phê duyệt compensation.

## 14. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần có | Cách xác minh |
|---|---|---|
| Message contract | Type, schema, event ID, key, timestamps, deadline và version | Review contract producer/consumer và compatibility |
| Ordering | Ordering scope, partition key, sequence/version và conflict policy | Thử message cùng key, khác key và out-of-order |
| Deadline | Deadline source, TTL, retention, timeout budget và expiry behavior | Thử message trễ, hết hạn và đo deadline success rate |
| Idempotency | Stable key, inbox/processed record, unique constraint và retention | Redeliver sau commit-before-ack và xác minh side effect một lần |
| Producer reliability | Outbox, publish retry, stable event ID và publish status | Mô phỏng database commit/publish failure |
| Consumer reliability | Ack timing, lease/visibility timeout, concurrency và state machine | Restart, timeout và concurrent duplicate test |
| Retry/DLQ | Error classification, backoff, retry budget, DLQ owner và redrive policy | Mô phỏng transient/permanent failure và replay có kiểm soát |
| Observability | Queue age, lag, retry, duplicate, expiry, DLQ và alert | Diễn tập queue backlog và xác minh cảnh báo tới on-call |
| Capacity | Throughput, partition distribution, worker capacity và recovery time | Load test, worker loss và backlog drain exercise |
| Business verification | State invariant, reconciliation và compensation path | Đối soát trạng thái nghiệp vụ sau duplicate/late event |

### 14.1. Tiêu chí sẵn sàng

Luồng bất đồng bộ có thể được xem là sẵn sàng khi:

- Mỗi loại message có ordering scope được xác định và có lý do nghiệp vụ.
- Partition/key strategy phù hợp với mức song song và không tạo hotspot không kiểm soát.
- Deadline, timeout, TTL, retention và expiry behavior được phân biệt rõ.
- Message hết hạn hoặc xử lý muộn có hành vi nghiệp vụ được định nghĩa.
- Producer retry giữ stable event identity; consumer có idempotency cho side effect.
- Ack, commit và checkpoint có thứ tự an toàn; unknown outcome được xử lý.
- Retry có phân loại lỗi, backoff, jitter, budget và giới hạn.
- DLQ có owner, alert, retention và quy trình redrive.
- Dashboard thể hiện queue age, deadline success, ordering conflict và duplicate.
- Các kịch bản duplicate, out-of-order, late delivery, timeout và restart đã được kiểm thử.
- Runbook và owner có thể xử lý backlog mà không phá vỡ invariant nghiệp vụ.

Nếu chưa xác định được một message có thể bị lặp hay hết hạn như thế nào, không thể đánh giá đầy đủ readiness của consumer đó.

## 15. Checklist thiết kế và vận hành

### Contract và ordering

- [ ] Message phân biệt command, event, scheduled task và work item.
- [ ] Có event ID/operation ID ổn định và schema version.
- [ ] Event time và processing time được ghi riêng khi cần.
- [ ] Ordering scope được xác định: none, per-key, per-partition hoặc global.
- [ ] Partition key phản ánh invariant nghiệp vụ.
- [ ] Sequence/version và policy cho out-of-order event được định nghĩa.
- [ ] Concurrency không cho phép side effect xung đột cùng key.

### Deadline và expiry

- [ ] Có deadline nghiệp vụ hoặc SLA xử lý cho từng loại tác vụ quan trọng.
- [ ] Phân biệt deadline, TTL, retention và visibility/lease timeout.
- [ ] Timeout các bước nằm trong deadline budget.
- [ ] Message đến muộn hoặc hết hạn có hành vi rõ.
- [ ] Có metric oldest eligible age và tỷ lệ hoàn tất đúng hạn.

### Idempotency và retry

- [ ] Stable idempotency key đại diện cho cùng ý định nghiệp vụ.
- [ ] Processed/inbox state được commit nguyên tử với side effect nội bộ khi có thể.
- [ ] Side effect ngoài có idempotency hoặc quy trình tra cứu/đối soát.
- [ ] Retention idempotency record bao phủ cửa sổ replay.
- [ ] Retry phân loại lỗi, có backoff/jitter và giới hạn.
- [ ] Unknown outcome được tra cứu trước khi gửi lại.
- [ ] DLQ có owner, redrive policy và audit.

### Vận hành và kiểm chứng

- [ ] Có dashboard queue depth, age, lag, retry, expiry và DLQ.
- [ ] Có cảnh báo theo deadline và oldest message age.
- [ ] Đã kiểm thử duplicate, out-of-order, late event và worker restart.
- [ ] Đã thử tải đỉnh, dependency slowdown và backlog recovery.
- [ ] Có runbook pause/resume, replay, redrive và reconciliation.
- [ ] Có owner nghiệp vụ cho quyết định bỏ, xử lý muộn hoặc compensation.
- [ ] Bằng chứng ORR gắn với đúng message schema, cấu hình broker và consumer version.

## 16. Những sai lầm thường gặp

**Giả định queue luôn giữ thứ tự.** Thứ tự nhận không bảo đảm thứ tự commit khi consumer xử lý song song. Xác định ordering scope và serialize theo key hoặc version guard.

**Dùng một queue/partition cho mọi tác vụ.** Tác vụ chậm hoặc best-effort có thể chặn công việc quan trọng. Phân loại priority và isolation phù hợp.

**Dùng timestamp làm thứ tự duy nhất.** Clock skew và event đến trễ có thể làm timestamp không phản ánh thứ tự commit. Dùng sequence/version có thẩm quyền khi cần.

**Coi TTL là deadline nghiệp vụ.** Broker có thể xóa message nhưng nghiệp vụ vẫn cần audit hoặc đối soát. Định nghĩa expiry behavior ở application và retention riêng.

**Coi message ID là idempotency key.** Producer có thể tạo message mới cho cùng ý định. Dùng business operation ID ổn định và giữ qua publish retry.

**Ack trước khi commit side effect.** Consumer crash sau ack có thể làm mất tác vụ. Chỉ ack sau khi kết quả được commit theo semantics đã chọn.

**Đánh dấu processed trước khi side effect hoàn tất.** Lỗi giữa hai bước có thể khiến lần retry bị bỏ qua dù nghiệp vụ chưa xong. Dùng transaction hoặc state machine có trạng thái rõ.

**Retry vô hạn hoặc retry ngay.** Có thể tạo retry storm và khuếch đại lỗi. Phân loại lỗi, backoff, jitter, budget và DLQ.

**Không xử lý concurrent duplicate.** Visibility timeout có thể hết khi worker cũ vẫn chạy. Dùng lease, fencing, version guard và idempotency.

**Redrive DLQ toàn bộ cùng lúc.** Có thể tạo tải đột biến, duplicate hoặc sai thứ tự. Chọn phạm vi, tốc độ, key ordering và reconciliation.

**Chỉ theo dõi queue depth.** Message cũ có thể vi phạm deadline dù queue nhỏ. Theo dõi oldest eligible age và event-to-process latency.

## 17. Duy trì yêu cầu bất đồng bộ trong vòng đời dịch vụ

Ordering, deadline và idempotency có thể thay đổi khi thêm consumer, partition, loại message, dependency hoặc nghiệp vụ mới. Mỗi thay đổi contract cần được review về ordering key, version, deadline, expiry, side effect và khả năng replay. Thay đổi concurrency hoặc visibility timeout cũng có thể làm lộ race condition vốn ít xuất hiện ở tải thấp.

Định kỳ xem lại oldest message age, deadline success rate, duplicate suppression, retry exhaustion, DLQ age và partition skew. Sau sự cố, xác định message nào đến trễ, bị lặp, bị bỏ hoặc xử lý sai thứ tự; cập nhật policy và diễn tập lại. Không xóa DLQ hoặc processed record chỉ để giảm dung lượng khi chưa kiểm tra cửa sổ replay và yêu cầu audit.

Service owner chịu trách nhiệm về ý nghĩa nghiệp vụ, deadline và hành vi khi quá hạn; producer owner quản lý event identity, outbox và publish retry; consumer owner quản lý ordering, idempotency, ack và side effect; platform owner quản lý broker, partition, retention và quota; đội vận hành duy trì dashboard, alert và runbook. Những trách nhiệm này cần có đầu mối rõ trong hồ sơ bàn giao.

Một hệ thống bất đồng bộ sẵn sàng production phải trả lời được ba câu hỏi cho từng loại tác vụ: thứ tự nào cần bảo vệ, tác vụ còn giá trị đến thời điểm nào, và điều gì xảy ra nếu cùng một ý định được giao nhiều lần. Khi các yêu cầu được định nghĩa, kiểm thử và quan sát bằng bằng chứng, đội ngũ có thể phục hồi worker, xử lý backlog và replay message mà vẫn bảo vệ trạng thái nghiệp vụ và cam kết dịch vụ.
