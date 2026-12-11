# Ngăn retry tạo dữ liệu trùng hoặc che khuất hồi quy

Retry giúp hệ thống phục hồi khi gặp lỗi tạm thời, nhưng mỗi lần thực hiện lại đều có thể tạo thêm side effect. Một request tạo đơn hàng có thể đã được server xử lý dù client bị timeout; một message có thể được consumer xử lý xong nhưng ACK bị mất; một test có thể ghi dữ liệu rồi fail ở assertion cuối. Nếu gửi lại thao tác mà không kiểm soát định danh và trạng thái, hệ thống có thể tạo đơn hàng, thanh toán, email hoặc bản ghi trùng.

Retry ở tầng test runner còn có rủi ro khác: lần chạy đầu phát hiện regression, lần chạy sau tình cờ pass vì trạng thái đã thay đổi. Nếu pipeline chỉ hiển thị kết quả cuối là pass, lỗi ban đầu có thể bị che khuất. Vì vậy, cần quản lý riêng **retry của ứng dụng**, **redelivery của message** và **rerun của công cụ kiểm thử**; mỗi tầng phải có giới hạn, định danh, bằng chứng và quy tắc kết luận rõ ràng.

## 1. Vì sao retry có thể tạo dữ liệu trùng?

Timeout chỉ cho biết caller không nhận được kết quả trong thời gian quy định. Nó không chứng minh server chưa nhận hoặc chưa xử lý request.

Một tình huống thường gặp:

1. Client gửi request tạo đơn hàng.
2. Server ghi đơn hàng và commit transaction.
3. Response bị mất trên mạng hoặc đến sau deadline.
4. Client nhận timeout và không biết thao tác đã thành công hay chưa.
5. Client gửi lại request.
6. Server tạo đơn hàng thứ hai vì xem đây là một yêu cầu mới.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order API
    participant DB as Database
    C->>S: POST /orders
    S->>DB: INSERT order
    DB-->>S: COMMIT
    S--xC: Response bị mất
    Note over C: Client timeout, kết quả chưa xác định
    C->>S: Retry POST /orders
    S->>DB: INSERT order lần nữa
    DB-->>S: COMMIT
    S-->>C: Trả về đơn hàng thứ hai
```

Lỗi không nằm ở việc client thử lại đơn thuần. Vấn đề là server không nhận diện được hai request thuộc cùng một ý định nghiệp vụ. Retry cần được thiết kế cùng cơ chế idempotency hoặc deduplication để một ý định chỉ tạo ra kết quả nghiệp vụ mong muốn một lần.

### 1.1. Các loại side effect dễ bị lặp

| Thao tác | Side effect có thể bị lặp |
|---|---|
| Tạo đơn hàng | Nhiều order cho cùng một lần checkout |
| Thanh toán | Thu tiền hoặc tạo payment intent nhiều lần |
| Chuyển khoản | Ghi nhiều giao dịch debit/credit |
| Đăng ký tài khoản | Tạo nhiều user hoặc gửi nhiều email xác minh |
| Gửi thông báo | Gửi email, SMS hoặc push notification trùng |
| Tạo export/job | Sinh nhiều job và nhiều file đầu ra |
| Cấp phát tài nguyên | Tạo nhiều subscription, reservation hoặc license |
| Xử lý message | Cộng tồn kho hoặc ghi nhận trạng thái nhiều lần |

Không phải mọi bản ghi trùng đều là lỗi. Một người dùng có thể chủ động tạo hai đơn hàng giống nhau. Hệ thống cần phân biệt **hai ý định nghiệp vụ riêng** với **nhiều lần truyền cùng một ý định do retry**.

## 2. Phân biệt timeout, retry, polling và rerun

Các khái niệm này thường xuất hiện cùng nhau nhưng có ý nghĩa khác nhau:

| Khái niệm | Hành vi | Ví dụ |
|---|---|---|
| Timeout | Dừng chờ sau một giới hạn thời gian; kết quả phía server có thể chưa rõ | Client chờ API 3 giây rồi timeout |
| Application retry | Ứng dụng gửi lại thao tác sau lỗi tạm thời | HTTP client gửi lại request |
| Polling | Hỏi trạng thái của cùng một công việc | GET /jobs/{jobId} mỗi 500 ms |
| Message redelivery | Broker giao lại message chưa được ACK hoặc cần xử lý lại | Consumer nhận lại message có cùng message ID |
| Test rerun | Runner thực thi lại test đã fail | CI chạy lại một test method |
| Job retry | CI khởi chạy lại toàn bộ job | Pipeline chạy lại stage integration test |

Với API bất đồng bộ, nếu `POST /exports` trả `202 Accepted` cùng `jobId`, client nên polling `GET /exports/{jobId}`. Polling dùng lại job ID đã nhận và không tạo job mới. Nếu response của lệnh tạo job bị timeout, client cần truy vấn bằng idempotency key hoặc operation ID trước khi gửi lại lệnh tạo.

## 3. Idempotency: một ý định, một kết quả nghiệp vụ

Một thao tác idempotent có thể được thực hiện nhiều lần mà trạng thái nghiệp vụ cuối cùng tương đương với thực hiện một lần. Ví dụ, đặt trạng thái đơn hàng thành `CANCELLED` có thể idempotent nếu các lần gọi lặp không tạo thêm side effect. Ngược lại, lệnh `create order` thường không idempotent nếu mỗi lần gọi đều tạo một ID mới.

Để bảo vệ thao tác có side effect, API có thể hỗ trợ **idempotency key**. Client tạo key cho một ý định nghiệp vụ và gửi cùng key trong mọi lần retry của ý định đó. Server lưu key cùng kết quả đã xử lý để request lặp nhận lại kết quả trước đó thay vì thực hiện side effect lần nữa.

Ví dụ:

```http
POST /orders
Idempotency-Key: checkout-7f2b9e
Content-Type: application/json

{
  "cartId": "CART-1042",
  "customerId": "CUS-0081"
}
```

Nếu client timeout rồi gửi lại cùng request, nó phải giữ nguyên `Idempotency-Key`. Server có thể trả lại order ID đã tạo trong lần xử lý đầu. Nếu client tạo key mới cho mỗi retry, server sẽ xem mỗi request là một ý định khác và cơ chế idempotency không còn tác dụng.

### 3.1. Quy tắc tạo và sử dụng key

- Key được tạo một lần cho mỗi ý định nghiệp vụ, trước lần gửi đầu tiên.
- Mọi lần retry của cùng ý định sử dụng cùng key.
- Hai ý định độc lập phải có key khác nhau, kể cả payload giống nhau.
- Key cần được giới hạn phạm vi, thường theo tenant, tài khoản hoặc operation type.
- Key phải đủ duy nhất trong thời hạn lưu trữ và không chứa bí mật.
- Server cần xác định hành vi khi cùng key nhưng payload khác nhau.
- Thời gian lưu key phải dài hơn khoảng thời gian client hoặc broker có thể retry hợp lệ.

Không dùng hash payload làm key duy nhất một cách máy móc. Hai lần checkout hợp lệ có thể có payload giống nhau nhưng là hai ý định riêng. Ngược lại, cùng một operation có thể được serialize khác thứ tự field mà vẫn mang cùng ý nghĩa. Key nên định danh ý định; request fingerprint dùng để phát hiện việc tái sử dụng key với payload khác.

### 3.2. Cùng key, payload khác nhau

Nếu request đầu dùng key `checkout-7f2b9e` với giỏ hàng A, request sau dùng cùng key nhưng payload là giỏ hàng B, server không nên âm thầm trả kết quả của A như thể B đã được xử lý. Server cần so sánh request fingerprint và trả lỗi conflict rõ ràng theo hợp đồng API.

Điều này giúp phát hiện bug phía client như tái sử dụng key toàn cục hoặc gắn key với sai operation. Không nên ghi đè kết quả cũ bằng payload mới vì có thể làm sai lệch audit và tạo side effect ngoài dự kiến.

## 4. Triển khai idempotency ở phía server

Chỉ gửi header idempotency từ client là chưa đủ. Server cần lưu trạng thái key và kết quả xử lý theo cách chống race condition, kể cả khi hai request cùng key đến gần như đồng thời.

### 4.1. Lưu key với ràng buộc duy nhất

Ví dụ schema PostgreSQL tối giản:

```sql
CREATE TABLE idempotency_record (
    tenant_id UUID NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_hash CHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    resource_id UUID,
    response_code INTEGER,
    response_body JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, idempotency_key)
);
```

Khóa chính bảo đảm cùng tenant không thể tạo hai record cho cùng key. Trong thực tế, cần bổ sung trạng thái và quy tắc xử lý `IN_PROGRESS`, `COMPLETED`, lỗi có thể retry, thời hạn lưu và cleanup. Không để cleanup xóa key trong khi client vẫn có thể gửi lại request hợp lệ.

### 4.2. Gắn idempotency record với transaction nghiệp vụ

Với side effect nằm trong cùng database, việc claim key, tạo tài nguyên và lưu kết quả nên được bảo vệ bằng transaction. Mục tiêu là không xảy ra trạng thái key đã đánh dấu hoàn tất nhưng order chưa được tạo, hoặc order đã tạo nhưng không có record để nhận diện retry.

Luồng khái quát:

1. Nhận key và tính request fingerprint.
2. Thử tạo record cho key trong phạm vi tenant.
3. Nếu key đã tồn tại, đọc record hiện tại.
4. Nếu fingerprint khác, trả conflict.
5. Nếu đã hoàn tất, trả lại status/body/resource ID đã lưu.
6. Nếu request hiện tại claim key thành công, thực hiện thay đổi nghiệp vụ trong transaction.
7. Lưu kết quả và commit cùng thay đổi nghiệp vụ.

Với hai request đồng thời, unique constraint là hàng rào cuối cùng. Request thắng quyền claim xử lý; request còn lại đọc trạng thái đã được commit hoặc chờ theo chính sách. Cần xử lý unique violation và isolation level phù hợp với database engine.

### 4.3. Side effect nằm ngoài database

Không thể tạo một transaction ACID duy nhất bao trùm database và một dịch vụ thanh toán/email bên ngoài nếu hai hệ thống không hỗ trợ giao thức phối hợp tương ứng. Ghi idempotency record rồi gọi provider có thể gặp lỗi giữa hai bước.

Một cách phổ biến là dùng transactional outbox:

- Trong một transaction, ghi thay đổi nghiệp vụ và một outbox event.
- Worker đọc event và gửi đến provider bằng operation ID ổn định.
- Provider hoặc consumer hỗ trợ idempotency/deduplication theo ID đó.
- Worker đánh dấu event đã gửi sau khi xác nhận kết quả.
- Nếu worker crash và gửi lại, phía nhận nhận diện cùng operation để không thực hiện side effect lần nữa.

Outbox giúp tránh mất event giữa commit database và publish message. Nó không tự bảo đảm exactly-once ở mọi hệ thống; phía nhận vẫn cần xử lý duplicate an toàn.

## 5. Retry policy không làm khuếch đại side effect

Retry cần có giới hạn và chỉ áp dụng cho lỗi có khả năng tạm thời. Chính sách thường bao gồm:

- `maxAttempts`: tổng số lần gọi, bao gồm lần đầu.
- Retryable error: loại exception/status có thể thử lại.
- Backoff: khoảng chờ tăng dần.
- Jitter: độ ngẫu nhiên để tránh nhiều client retry cùng lúc.
- Deadline: giới hạn tổng thời gian của operation.
- Retry budget: giới hạn tổng lượng retry trong một khoảng thời gian hoặc theo request.

Ví dụ, với exponential backoff:

```text
d_n = min(d_max, d_0 * 2^(n-1))
```

Có thể thêm full jitter:

```text
d_n = U(0, min(d_max, d_0 * 2^(n-1)))
```

Không retry vô hạn. Nếu client, service mesh, SDK và message consumer đều có retry policy riêng, số lần gọi thực tế có thể nhân lên. Xác định tầng nào chịu trách nhiệm retry và đặt deadline/budget tổng để tránh retry storm.

### 5.1. Phân loại lỗi trước khi retry

| Lỗi | Hướng xử lý thường dùng |
|---|---|
| Connection reset hoặc lỗi mạng tạm thời | Có thể retry nếu operation an toàn hoặc có idempotency |
| HTTP 408 | Xác minh kết quả server; retry theo hợp đồng |
| HTTP 429 | Tôn trọng `Retry-After`, quota và deadline |
| HTTP 502/503/504 | Có thể retry nếu dependency có khả năng phục hồi |
| HTTP 400/401/403/422 | Thường không retry; sửa request, xác thực hoặc quyền |
| Unique constraint/business conflict | Điều tra dữ liệu hoặc quy tắc nghiệp vụ |
| Assertion sai trong test | Không tự động retry để biến kết quả thành pass |
| Database deadlock/serialization conflict | Có thể retry toàn transaction nếu thao tác được thiết kế để chạy lại |

Một timeout sau khi gửi request có kết quả không xác định. Nếu thao tác không idempotent, tra cứu operation status bằng key hoặc ID trước khi gửi lại. Không suy luận rằng timeout đồng nghĩa với rollback.

## 6. Thiết kế test chứng minh không có dữ liệu trùng

Test cần mô phỏng cả trường hợp request được xử lý thành công nhưng response bị mất. Nếu chỉ mô phỏng server trả `503` trước khi thực hiện side effect, test chưa chứng minh được tính an toàn sau timeout mơ hồ.

### 6.1. Kịch bản kiểm thử cốt lõi

1. Chuẩn bị database và fixture ở trạng thái sạch.
2. Tạo một operation ID và idempotency key ổn định.
3. Gửi request lần đầu.
4. Cho server commit side effect nhưng làm mất response hoặc khiến client timeout.
5. Gửi lại request với cùng key và payload.
6. Xác minh response lần hai tham chiếu cùng resource/kết quả.
7. Truy vấn database để xác nhận chỉ có một tài nguyên và một bộ side effect nghiệp vụ.
8. Kiểm tra audit/event log thể hiện các lần nhận request nhưng chỉ một lần thực hiện nghiệp vụ.

### 6.2. Assertion cần có

Không chỉ kiểm tra status code. Tùy nghiệp vụ, cần xác minh:

- Cùng một order/payment/job ID được trả về cho request lặp.
- Số lượng bản ghi chính bằng một.
- Không có ledger entry hoặc inventory decrement trùng.
- Chỉ có một outbox event cho operation, hoặc các bản phát lại mang cùng event ID.
- Request fingerprint không đổi.
- Cùng key với payload khác bị từ chối.
- Key khác tạo được operation mới khi đó là ý định độc lập.

Ví dụ truy vấn kiểm tra order:

```sql
SELECT COUNT(*) AS order_count
FROM orders
WHERE tenant_id = :tenant_id
  AND idempotency_key = :idempotency_key;
```

Kỳ vọng `order_count = 1`. Nếu hệ thống lưu idempotency key trong bảng riêng, join theo `resource_id` hoặc truy vấn bảng record tương ứng. Không chỉ đếm theo payload vì hai đơn hàng hợp lệ có thể giống nhau.

### 6.3. Kiểm tra request đồng thời cùng key

Gửi hai hoặc nhiều request đồng thời với cùng key và cùng payload. Xác minh chỉ một request thực hiện nghiệp vụ; các request còn lại nhận cùng kết quả hoặc trạng thái đang xử lý theo hợp đồng API.

Dùng barrier/latch trong test để đồng bộ thời điểm gửi. Không dùng `Thread.sleep()` để hy vọng hai request đến cùng lúc. Sau khi tất cả request hoàn tất, kiểm tra unique constraint, số resource và số side effect.

Tiếp tục kiểm tra cùng key nhưng payload khác nhau. Một request phải bị từ chối rõ ràng; dữ liệu ban đầu không được ghi đè.

## 7. Retry trong hệ thống message bất đồng bộ

Message broker thường cung cấp at-least-once delivery. Consumer có thể nhận lại cùng message nếu xử lý xong nhưng ACK chưa được ghi nhận. Đây là tình huống bình thường của hệ thống phân tán; consumer phải thiết kế để xử lý lặp an toàn.

### 7.1. Deduplication ở consumer

Consumer có thể lưu message ID hoặc business operation ID trong bảng inbox/deduplication với unique constraint. Việc đánh dấu đã xử lý và cập nhật dữ liệu nghiệp vụ cần nằm trong cùng transaction khi chúng dùng chung database.

Luồng khái quát:

1. Consumer nhận message có `messageId` ổn định.
2. Trong transaction, thử insert `messageId` vào inbox table.
3. Nếu key đã tồn tại, message đã được xử lý; không lặp side effect.
4. Nếu insert thành công, thực hiện cập nhật nghiệp vụ.
5. Commit transaction rồi ACK message.

Nếu ACK bị mất sau commit, broker redelivery cùng message ID. Consumer nhận ra inbox record và ACK lại mà không thực hiện side effect lần nữa.

### 7.2. Retry queue và dead-letter queue

Lỗi tạm thời có thể được retry với delay và giới hạn số lần. Message lỗi không thể hồi phục nên được chuyển sang dead-letter queue (DLQ) để điều tra. Không để poison message redelivery vô hạn.

| Kết quả xử lý | Hành động |
|---|---|
| Thành công | Commit và ACK |
| Lỗi tạm thời, còn retry budget | Retry với backoff hoặc chuyển retry queue |
| Payload không hợp lệ | Reject/DLQ theo hợp đồng |
| Hết số lần thử | DLQ, cảnh báo và lưu nguyên nhân |
| Dependency quá tải | Giảm concurrency, backoff và bảo vệ retry budget |

Khi replay message từ DLQ, giữ message ID hoặc tạo replay ID liên kết với message gốc theo quy trình. Không xóa dấu vết gốc hoặc khiến cùng business operation được xử lý như một ý định mới.

## 8. Retry của test runner có thể che khuất regression như thế nào?

Test runner rerun test sau khi fail có thể hữu ích để phát hiện flaky test, nhưng nó cũng có thể che dấu một regression thật nếu kết quả cuối cùng được xem là pass mà không xem lần chạy đầu.

Ví dụ:

1. Test tạo bản ghi và gọi API cập nhật.
2. Regression làm API trả response sai ở lần đầu.
3. Test fail sau khi dữ liệu đã thay đổi.
4. Runner chạy lại cùng test method.
5. Fixture không được reset hoặc test dùng lại tài nguyên cũ.
6. Lần chạy thứ hai đi vào nhánh khác và pass.
7. Pipeline chỉ hiển thị trạng thái cuối là pass.

Kết quả pass sau retry không chứng minh regression đã biến mất. Nó cho thấy test không ổn định hoặc có trạng thái phụ thuộc giữa các attempt. Lần fail đầu vẫn là bằng chứng cần điều tra.

### 8.1. Phân biệt application retry với test rerun

| Tầng | Thứ được lặp | Mục tiêu | Bằng chứng cần lưu |
|---|---|---|---|
| Application retry | Request/transaction/job | Phục hồi lỗi tạm thời | Operation ID, idempotency key, retry count |
| Broker redelivery | Message | Bảo đảm giao lại khi ACK chưa chắc chắn | Message ID, delivery count, consumer log |
| Test-code polling/retry | Thao tác hoặc điều kiện trong test | Chờ trạng thái bất đồng bộ hoặc kiểm tra một luồng có giới hạn | Test execution, poll count, deadline |
| Test runner rerun | Test method/class/suite | Quan sát lại lỗi không ổn định | Attempt number, trạng thái từng lần, report |
| CI job retry | Toàn bộ job | Phục hồi lỗi runner/hạ tầng theo policy | Job attempt, artifact của mỗi job |

Không dùng một metric `retry_count` chung cho tất cả tầng. Khi test fail, phải biết đó là request được ứng dụng gửi lại hay test runner đã thực thi lại toàn bộ test.

### 8.2. Fail-then-pass phải được giữ lại

Một test fail ở attempt đầu rồi pass ở attempt sau thường được gọi là flaky hoặc pass-after-retry theo quy ước của đội. Cần lưu:

- Trạng thái và exception của attempt đầu.
- Kết quả tất cả attempt sau.
- Lý do runner quyết định rerun.
- Test Run ID, Execution ID và Attempt ID.
- Build, browser/runtime, worker, fixture revision và environment.
- Log, trace, screenshot và dữ liệu trước/sau từng attempt.

Không ghi đè report đầu bằng report cuối. Không xóa assertion fail khỏi artifact. Nếu công cụ có trạng thái `flaky`, `unstable` hoặc `passed after retry`, giữ nguyên trạng thái đó trong báo cáo tổng hợp.

### 8.3. Quy định quality gate

Với test thuộc release gate, nhóm cần quyết định trước cách xử lý fail-then-pass. Một số lựa chọn:

- Xem lần fail đầu là build failure cho đến khi có phân loại và phê duyệt.
- Đánh dấu flaky riêng, tạo defect/ticket có owner và không cho phép trạng thái bị hiểu thành pass sạch.
- Cho phép retry tạm thời với thời hạn, nhưng vẫn giữ chỉ số flaky và cảnh báo.
- Với test bảo vệ thanh toán, phân quyền, migration hoặc data integrity, giữ gate nghiêm ngặt vì lần fail có thể là regression thật.

Quy tắc phụ thuộc risk appetite và công cụ CI. Điều quan trọng là không để retry âm thầm thay đổi ý nghĩa của quality gate.

## 9. Dữ liệu và fixture an toàn qua nhiều test attempt

Runner có thể khởi chạy lại toàn bộ test method, bao gồm setup và teardown. Vì vậy, mỗi attempt cần có phạm vi tài nguyên và dữ liệu rõ ràng.

### 9.1. Phân biệt các định danh

| Định danh | Phạm vi | Khi rerun |
|---|---|---|
| Test Run ID | Một lần chạy suite/pipeline | Có thể giữ nếu rerun trong cùng run, hoặc tạo run mới theo CI |
| Test Execution ID | Một test case/invocation logic | Thường giữ để liên kết các attempt |
| Test Attempt ID | Một lần thực thi cụ thể | Tạo mới cho mỗi rerun |
| Operation ID | Một ý định nghiệp vụ | Giữ nếu đang kiểm tra retry của cùng operation |
| Idempotency key | Chống side effect trùng của operation | Giữ nguyên qua application retry |
| Fixture namespace | Tập dữ liệu/tài nguyên do test sở hữu | Tách theo attempt nếu rerun cần môi trường sạch |

Không dùng `Test Attempt ID` làm idempotency key nếu mục tiêu là xác minh application retry. Application retry phải giữ cùng key cho cùng operation. Ngược lại, nếu runner rerun test để kiểm tra độc lập từ đầu, attempt mới thường cần fixture namespace mới hoặc reset hoàn toàn.

### 9.2. Chọn chiến lược cho attempt mới

| Mục tiêu rerun | Dữ liệu/định danh nên dùng |
|---|---|
| Kiểm tra server xử lý lặp cùng một operation an toàn | Giữ nguyên Operation ID và idempotency key; gửi lại cùng payload |
| Chạy lại test độc lập từ trạng thái sạch | Tạo namespace/fixture mới hoặc restore snapshot |
| Điều tra lỗi phụ thuộc dữ liệu attempt trước | Giữ lại dữ liệu và log của attempt cũ; tạo bản sao để replay |
| Test chỉ đọc dữ liệu immutable | Có thể dùng lại fixture nếu xác minh không thay đổi |
| Cleanup chưa hoàn tất | Kiểm tra ownership và trạng thái trước khi xóa hoặc rerun |

Mỗi attempt cần biết tài nguyên nào do nó tạo. Có thể gắn `test_run_id`, `test_execution_id` và `attempt_id` vào metadata fixture. Cleanup chỉ xóa tài nguyên thuộc phạm vi được xác minh; tránh xóa theo prefix chung có thể chạm dữ liệu của worker khác.

## 10. Thiết kế test để phát hiện hồi quy thay vì che lỗi

Test cần assertion độc lập với side effect của attempt trước. Nếu test thay đổi trạng thái hệ thống rồi assertion fail, setup của lần chạy sau phải khôi phục hoặc tạo dữ liệu riêng.

Các thực hành quan trọng:

- Mỗi test bắt đầu từ trạng thái đã biết.
- Fixture được tạo bằng factory có định danh duy nhất theo run/execution/attempt.
- Cleanup chạy trong finally hoặc teardown và có thể được retry an toàn.
- Test không phụ thuộc thứ tự hoặc kết quả của test khác.
- Assertion kiểm tra trạng thái nghiệp vụ cuối, không chỉ HTTP status.
- Khi timeout, truy vấn operation status trước khi gửi lại lệnh tạo.
- Lưu dữ liệu và response của attempt đầu để phân tích.

### 10.1. Không retry assertion nghiệp vụ tùy tiện

Nếu test mong đợi tổng tiền là 100 nhưng nhận 120, lặp lại assertion ngay lập tức không giúp hệ thống trở nên đúng. Nếu dữ liệu được cập nhật bất đồng bộ, cần polling một trạng thái có hợp đồng eventual consistency rõ ràng, với deadline và điều kiện terminal.

Ví dụ polling hợp lệ: đợi job chuyển từ `RUNNING` sang `SUCCEEDED` hoặc `FAILED`. Khi nhận `FAILED`, test phải dừng và báo lỗi nghiệp vụ, không tiếp tục polling đến hết timeout để hy vọng kết quả đổi lại.

### 10.2. Không dùng test rerun để kiểm tra application retry

Muốn kiểm tra application retry, test nên gọi operation một lần ở cấp test và điều khiển dependency để trả lỗi tạm thời trước khi thành công. Sau đó xác minh số lần gọi, key giữ nguyên và chỉ một side effect được ghi.

Runner rerun là một lớp khác. Nếu test fail vì bug trong retry policy, rerun cả test có thể làm trạng thái mock, database hoặc provider sandbox khác đi và khiến lỗi biến mất. Giữ số lần runner retry bằng 0 cho test nhạy cảm khi cần phân tích chính xác; nếu bật rerun, lưu mọi attempt.

## 11. Ví dụ kiểm thử idempotency cho thao tác tạo đơn

Giả sử API tạo đơn hỗ trợ idempotency key. Test cần mô phỏng server commit đơn nhưng client không nhận được response đầu tiên.

### 11.1. Kịch bản

1. Sinh key `checkout-test-1042` và payload cố định.
2. Gửi request lần đầu đến test server.
3. Server tạo một order và lưu kết quả theo key.
4. Test proxy làm rơi response sau khi server commit.
5. Client nhận timeout.
6. Client gửi lại cùng request với cùng key.
7. Server trả kết quả đã lưu.
8. Test xác minh cùng order ID và chỉ một order record.

### 11.2. Các assertion minh họa

```java
@Test
void retryAfterLostResponseDoesNotCreateSecondOrder() {
    String key = "checkout-test-1042";
    CreateOrderRequest request = validOrderRequest();

    OrderResponse retryResponse = client.createOrderAfterSimulatedLostResponse(
        request, key
    );

    assertNotNull(retryResponse.orderId());
    assertEquals(1, repository.countByIdempotencyKey(key));
    assertEquals(1, ledger.countEntriesForOrder(retryResponse.orderId()));
}
```

`createOrderAfterSimulatedLostResponse` là helper test minh họa: server vẫn xử lý và commit, nhưng proxy không chuyển response đầu về client; helper sau đó retry cùng request và key. Repository và ledger được truy vấn trực tiếp trong môi trường test cô lập. Trong test thực tế, helper có thể bắt timeout từ lần đầu rồi gửi lại; test cần giữ lại operation ID/key để tra cứu trạng thái.

Test nên bổ sung:

- Gửi cùng key và payload khác, xác minh conflict.
- Gửi key khác cho một ý định mới, xác minh tạo order mới.
- Gửi hai request đồng thời cùng key, xác minh chỉ một order.
- Dừng server giữa claim key và commit để xác minh transaction/recovery.
- Kiểm tra idempotency record và cleanup sau thời hạn lưu.

## 12. Ví dụ kiểm tra consumer không xử lý message trùng

Một consumer nhận message `InventoryReserved` có thể cập nhật tồn kho hoặc trạng thái đơn. Test mô phỏng consumer commit nghiệp vụ nhưng ACK bị mất, sau đó broker giao lại cùng message.

Kịch bản cần xác minh:

1. Message có ID ổn định được gửi đến broker.
2. Consumer ghi inbox record và cập nhật nghiệp vụ trong transaction.
3. Test chặn ACK sau commit.
4. Broker redelivery cùng message ID.
5. Consumer nhận ra message đã xử lý và bỏ qua side effect.
6. Tồn kho hoặc ledger chỉ thay đổi một lần.

Nếu consumer tạo một inbox record rồi ACK trước khi commit nghiệp vụ, crash có thể làm mất xử lý. Nếu commit nghiệp vụ nhưng không ghi inbox trong cùng transaction, redelivery có thể lặp side effect. Thứ tự và ranh giới transaction cần được kiểm tra bằng failure injection.

## 13. Quản lý retry của Maven, Gradle và CI

Một số build tool/plugin có thể tự chạy lại test fail. Ví dụ Maven Surefire cung cấp `rerunFailingTestsCount` ở các phiên bản/provider hỗ trợ. Gradle thường cần plugin retry hoặc cơ chế của CI để thực hiện rerun. Semantics, report và trạng thái build phụ thuộc công cụ/version.

Ví dụ Maven:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>PINNED_SUREFIRE_VERSION</version>
    <configuration>
        <rerunFailingTestsCount>1</rerunFailingTestsCount>
    </configuration>
</plugin>
```

Đây là cấu hình minh họa. Trước khi bật trong pipeline, kiểm tra report XML/text của đúng Surefire provider để xác nhận lần fail đầu và lần rerun được thể hiện riêng. Không giả định một cấu hình retry có cùng hành vi trên mọi JUnit provider hoặc phiên bản.

Với Gradle, nếu dùng retry plugin, ghi rõ plugin ID/version, số lần thử, điều kiện retry và cách plugin tổng hợp kết quả. Không nhầm `maxRetries` với `maxAttempts`: một số công cụ tính số lần chạy bổ sung, số khác tính tổng số attempt.

### 13.1. Chính sách CI cho test flaky

- Giữ retry count bằng 0 cho nhóm test cần kết quả nghiêm ngặt hoặc đang điều tra regression.
- Nếu bật rerun tạm thời, hiển thị trạng thái flaky/pass-after-retry trong report.
- Tạo ticket có owner, nguyên nhân giả định, số lần fail và ngày xem xét.
- Theo dõi tỷ lệ fail-then-pass theo test và theo môi trường.
- Không xóa test khỏi release gate mà không có quyết định phạm vi và bằng chứng.
- Không cho phép một test flaky tồn tại vô thời hạn chỉ vì rerun làm pipeline xanh.

Quarantine có thể giúp suite chính tiếp tục cung cấp phản hồi trong lúc điều tra, nhưng test bị quarantine vẫn cần chạy ở pipeline hoặc lịch riêng và có deadline khắc phục.

## 14. Quan sát retry và phát hiện duplicate

Log và metric cần phân biệt số request, số application attempt và số test attempt.

Các trường nên có khi phù hợp:

- `test_run_id`, `test_execution_id`, `test_attempt_id`.
- `operation_id`, `idempotency_key` hoặc message ID.
- `application_attempt`, `delivery_count`, `runner_attempt`.
- `retry_reason`, `backoff_ms`, `deadline_remaining_ms`.
- `request_fingerprint`, resource ID và trạng thái operation.
- Browser/runtime/build/worker và fixture revision.

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| Application retry rate | Tỷ lệ operation phải retry ở tầng ứng dụng |
| Retry success rate | Tỷ lệ operation thành công sau retry |
| Duplicate suppression count | Số request/message lặp được nhận diện và không tạo side effect |
| Idempotency conflict count | Số lần cùng key nhưng payload khác |
| Duplicate resource count | Số tài nguyên trùng theo operation key |
| Message redelivery count | Số lần broker giao lại |
| Test rerun rate | Tỷ lệ test execution có runner rerun |
| Fail-then-pass rate | Tỷ lệ test fail lần đầu rồi pass sau retry |
| First-attempt failure rate | Tỷ lệ test fail ở attempt đầu |

Không ghi raw idempotency key hoặc payload nhạy cảm vào metric label vì cardinality cao và có thể lộ thông tin. Dùng ID đã làm sạch hoặc hash có chính sách phù hợp cho trace/log, và giữ dữ liệu chi tiết trong artifact có kiểm soát truy cập.

## 15. Phân loại lỗi và xử lý sau khi retry

| Kết quả | Diễn giải | Hành động |
|---|---|---|
| Request đầu timeout, retry trả cùng resource ID | Idempotency có thể hoạt động đúng | Kiểm tra số side effect và audit record |
| Retry tạo resource ID mới | Có nguy cơ duplicate | Kiểm tra key, server record và transaction |
| Cùng key nhưng payload khác vẫn được chấp nhận | Key reuse không an toàn | Kiểm tra request fingerprint và conflict policy |
| Hai request đồng thời tạo hai resource | Race condition ở server | Kiểm tra unique constraint và atomic claim |
| Consumer redelivery làm side effect hai lần | Deduplication chưa nguyên tử | Kiểm tra inbox và transaction boundary |
| Test fail rồi pass sau runner rerun | Flaky hoặc trạng thái test bị nhiễm | Giữ attempt đầu và phân tích fixture/timing |
| Test pass nhưng có dữ liệu trùng | Assertion chưa bao phủ side effect | Bổ sung kiểm tra database/ledger/event |
| CI job retry làm mất artifact attempt đầu | Bằng chứng không đầy đủ | Tách artifact theo job/test attempt |

## 16. Quy trình điều tra khi nghi có dữ liệu trùng hoặc regression bị che

1. **Xác định loại retry.** Application, broker, test code, test runner hay CI job?
2. **Thu thập định danh.** Test Run ID, Test Execution ID, Attempt ID, Operation ID, idempotency key và message ID.
3. **Dựng timeline.** Ghi request, commit, timeout, retry, response, ACK và rerun.
4. **Kiểm tra trạng thái server.** Truy vấn resource, idempotency record, inbox/outbox và ledger.
5. **Đối chiếu payload.** Xác minh cùng key có cùng request fingerprint.
6. **Kiểm tra transaction.** Xác định key claim và side effect có commit nguyên tử không.
7. **So sánh từng test attempt.** Fixture, worker, dữ liệu, log và trạng thái trước/sau.
8. **Kiểm tra quality gate.** Xác định pipeline giữ fail đầu tiên hay chỉ hiển thị kết quả cuối.
9. **Phân loại nguyên nhân.** Duplicate do application, redelivery, test data leakage, flaky test hoặc CI retry.
10. **Sửa và xác minh.** Chạy failure injection, concurrent duplicate, replay test và regression suite.

Không xóa dữ liệu trùng trước khi lưu bằng chứng cần thiết. Trong môi trường test, lưu snapshot hoặc query result để phân tích. Trong môi trường thật, xử lý duplicate theo quy trình nghiệp vụ và audit, tránh tự động xóa một bản ghi có thể là giao dịch hợp lệ.

## 17. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Coi timeout là server chưa xử lý | Gửi lại và tạo side effect trùng | Tra cứu operation hoặc dùng idempotency key |
| Tạo key mới cho mỗi application retry | Server xem mỗi lần gửi là ý định mới | Giữ key ổn định cho cùng operation |
| Chỉ lưu key ở client | Server vẫn thực hiện side effect lặp | Lưu key/kết quả phía server với unique constraint |
| Không kiểm tra payload khi key đã tồn tại | Cùng key bị dùng cho request khác | Lưu request fingerprint và trả conflict |
| Claim key và side effect không nguyên tử | Record và tài nguyên lệch trạng thái | Transaction hoặc state machine/recovery rõ |
| Dựa vào idempotency header để bảo đảm exactly-once | Bỏ sót duplicate ở broker/provider | Thiết kế deduplication ở từng ranh giới |
| Consumer ACK trước khi commit | Mất message khi crash | Commit nghiệp vụ/inbox trước ACK |
| Retry nhiều tầng không giới hạn | Tải tăng và side effect khó kiểm soát | Retry budget, deadline và backoff |
| Test runner rerun nhưng dùng lại fixture cũ | Attempt sau pass nhờ trạng thái attempt trước | Namespace riêng hoặc reset fixture |
| Chỉ hiển thị kết quả attempt cuối | Che regression và flaky test | Lưu lịch sử mọi attempt |
| Retry assertion sai | Làm chậm phát hiện defect | Chỉ poll trạng thái eventual có deadline |
| Cleanup theo prefix chung | Xóa dữ liệu của worker/run khác | Ownership và namespace rõ ràng |

## 18. Quy trình triển khai an toàn

1. **Định nghĩa ý định nghiệp vụ.** Xác định thao tác nào là một operation và khi nào hai request được coi là cùng operation.
2. **Chọn định danh ổn định.** Tạo operation ID/idempotency key trước lần gửi đầu.
3. **Thiết kế server deduplication.** Lưu key, request fingerprint, trạng thái và kết quả với unique constraint.
4. **Bảo vệ side effect.** Dùng transaction, outbox/inbox hoặc provider idempotency phù hợp.
5. **Đặt retry policy.** Chỉ retry lỗi tạm thời; giới hạn attempt, deadline, backoff, jitter và retry budget.
6. **Kiểm thử timeout mơ hồ.** Làm mất response sau commit rồi gửi lại cùng key.
7. **Kiểm thử concurrency/redelivery.** Gửi request đồng thời hoặc giao lại cùng message ID.
8. **Cô lập test attempt.** Tách fixture namespace, lưu attempt ID và cleanup theo ownership.
9. **Giữ bằng chứng.** Lưu report, request/operation ID, dữ liệu và trạng thái từng attempt.
10. **Đặt quality gate.** Quy định rõ fail-then-pass, quarantine, owner và thời hạn xử lý.

## 19. Checklist ngăn duplicate và regression bị che khuất

**Application retry và idempotency**

- [ ] Đã xác định thao tác có side effect và rủi ro khi request bị gửi lại.
- [ ] Timeout được xem là kết quả chưa xác định cho đến khi tra cứu operation.
- [ ] Idempotency key được tạo một lần cho mỗi ý định và giữ nguyên qua retry.
- [ ] Key được lưu phía server với phạm vi và unique constraint phù hợp.
- [ ] Server so sánh request fingerprint khi key được dùng lại.
- [ ] Claim key và side effect có transaction/recovery rõ ràng.
- [ ] Side effect ngoài database có outbox/inbox hoặc idempotency ở provider.
- [ ] Retry policy có max attempts, deadline, backoff, jitter và retry budget.

**Message và xử lý bất đồng bộ**

- [ ] Consumer deduplicate theo message/operation ID.
- [ ] Inbox record và cập nhật nghiệp vụ được commit nguyên tử khi có thể.
- [ ] ACK chỉ được gửi sau khi trạng thái xử lý đã commit.
- [ ] Retry queue và DLQ có giới hạn, owner và quy trình replay.
- [ ] Polling dùng lại job ID, không gửi lại lệnh tạo job.

**Test runner và hồi quy**

- [ ] Application retry được kiểm tra độc lập với runner rerun.
- [ ] Test mô phỏng response mất sau khi server commit.
- [ ] Có assertion về resource count, ledger/event và side effect.
- [ ] Có test cùng key khác payload và request đồng thời cùng key.
- [ ] Mỗi test attempt có ID và fixture namespace rõ ràng.
- [ ] Attempt đầu và mọi lần rerun đều được lưu.
- [ ] Fail-then-pass được phân loại, theo dõi và không bị báo thành pass sạch.
- [ ] Test nhạy cảm có quality gate phù hợp; retry workaround có owner và thời hạn.

**Bằng chứng và vận hành**

- [ ] Log nối được Test Run, Execution, Attempt và Operation.
- [ ] Metric tách application retry, redelivery và test rerun.
- [ ] Artifact giữ response, trace, database state và report cần thiết.
- [ ] Cleanup chỉ xóa tài nguyên thuộc attempt sở hữu.
- [ ] Có quy trình điều tra và xử lý duplicate trước khi xóa dữ liệu.

Retry chỉ an toàn khi hệ thống biết thao tác nào đang được lặp và có cách nhận diện kết quả đã được thực hiện. Idempotency bảo vệ side effect ở tầng ứng dụng; deduplication bảo vệ consumer trước redelivery; test attempt isolation và báo cáo đầy đủ bảo vệ chất lượng kiểm thử. Khi giữ lại lần fail đầu, xác minh dữ liệu cuối và tách rõ các tầng retry, nhóm có thể phục hồi lỗi tạm thời mà không tạo dữ liệu trùng hoặc che khuất hồi quy.
