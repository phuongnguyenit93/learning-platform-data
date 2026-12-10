# Xác minh không mất dữ liệu hoặc tạo thao tác trùng khi gửi lại

*Chương: Mạng và kết nối*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, kiểm thử độ tin cậy cần xác minh hệ thống vẫn giữ đúng trạng thái nghiệp vụ khi dependency chậm, kết nối bị ngắt, response bị mất hoặc một thành phần phải failover. Một tình huống đặc biệt dễ gây lỗi là **client gửi request, không nhận được kết quả rồi gửi lại**. Request đầu có thể chưa tới server, đang xử lý, đã commit nhưng response bị mất, hoặc đã hoàn tất nhưng acknowledgement chưa tới nơi. Client chỉ nhìn thấy timeout nên không biết chắc điều gì đã xảy ra.

Nếu hệ thống xử lý lần gửi lại như một thao tác mới, nó có thể tạo hai đơn hàng, trừ tiền hai lần, ghi nhận tồn kho lặp hoặc phát cùng một tác dụng phụ nhiều lần. Nếu hệ thống bỏ request lặp một cách không đúng, nó có thể làm mất một thao tác hợp lệ. Vì vậy, kiểm thử phải chứng minh đồng thời hai thuộc tính:

- **Không mất tác dụng phụ đã được xác nhận:** thao tác hợp lệ đã commit không biến mất sau timeout, retry, process restart hoặc failover.
- **Không nhân đôi tác dụng phụ:** nhiều lần gửi cùng một ý định nghiệp vụ chỉ tạo ra một kết quả cuối cùng theo semantics đã thiết kế.

Cơ chế trung tâm thường là idempotency, kết hợp với transaction, unique constraint, inbox/outbox, trạng thái giao dịch có thể tra cứu và quy trình đối soát. Bài học này giải thích cách thiết kế và kiểm tra các cơ chế đó trong điều kiện mạng không ổn định.

## 1. Vì sao gửi lại request có thể gây mất hoặc trùng dữ liệu?

### 1.1. Timeout chỉ nói rằng client chưa nhận được kết quả

Timeout là giới hạn thời gian chờ ở phía client hoặc một lớp trung gian. Nó không chứng minh server chưa nhận request, chưa thực hiện thao tác hoặc chưa commit dữ liệu.

Một request có thể đi qua nhiều giai đoạn:

1. Client tạo request và gửi qua network.
2. Gateway nhận request và chuyển đến service.
3. Service xác thực, kiểm tra idempotency và bắt đầu xử lý.
4. Service gọi database hoặc dependency.
5. Thay đổi nghiệp vụ được commit bền vững.
6. Service tạo response.
7. Response đi ngược qua gateway và network.
8. Client nhận response và cập nhật trạng thái giao diện hoặc workflow.

Mất kết nối ở bất kỳ bước nào cũng có thể khiến client không nhận được kết quả. Đặc biệt, nếu lỗi xảy ra sau bước commit nhưng trước khi client nhận response, client ở trạng thái **không biết kết quả** (outcome unknown).

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    participant DB as Database
    C->>S: POST /orders (key K)
    S->>DB: Ghi đơn hàng
    DB-->>S: COMMIT thành công
    S--xC: Response bị mất trên mạng
    C->>C: Timeout, chưa biết kết quả
    C->>S: Gửi lại POST /orders (key K)
    S->>DB: Tra cứu idempotency key K
    DB-->>S: K đã hoàn tất, có kết quả cũ
    S-->>C: Trả lại kết quả đã lưu
~~~

Nếu service không nhận diện lần gửi lại, nó có thể tạo đơn hàng thứ hai. Nếu service có idempotency nhưng lưu key không bền vững hoặc lưu tách rời khỏi transaction nghiệp vụ, lỗi vẫn có thể xảy ra.

### 1.2. Các cửa sổ lỗi quan trọng

| Thời điểm lỗi | Trạng thái có thể xảy ra | Rủi ro khi retry |
|---|---|---|
| Trước khi request rời client | Server chưa nhận request | Retry thường cần thiết để thao tác được thực hiện |
| Request đang trên đường truyền | Không biết server đã nhận hay chưa | Có thể có một request hoặc không có request |
| Server nhận nhưng chưa commit | Tác vụ có thể đang chạy hoặc bị hủy | Retry đồng thời có thể tạo hai lần xử lý |
| Trong transaction trước commit | Transaction có thể rollback hoặc vẫn đang xử lý | Cần xác định transaction outcome |
| Sau commit, trước response | Dữ liệu đã thay đổi nhưng client không biết | Retry không có idempotency có thể tạo duplicate |
| Response đang trên đường về | Server có thể đã hoàn tất | Client có thể timeout và gửi lại |
| Client nhận response nhưng mất trước khi lưu trạng thái cục bộ | Server đã hoàn tất, client có thể khởi động lại | Workflow có thể gửi lại request |
| Message đã xử lý nhưng acknowledgement mất | Tác dụng phụ có thể đã commit | Broker giao lại message và consumer có thể chạy lặp |

Kiểm thử cần chủ động bao phủ những cửa sổ lỗi có rủi ro cao, nhất là khoảng giữa commit và acknowledgement. Chỉ mô phỏng server trả 500 trước khi ghi dữ liệu sẽ không kiểm tra được trường hợp response mất sau commit.

### 1.3. Phân biệt request, transaction và tác dụng phụ

Ba khái niệm không đồng nhất:

- **Request:** một lần truyền thông điệp từ client đến service.
- **Transaction:** một đơn vị thay đổi dữ liệu có ranh giới commit/rollback.
- **Business effect:** kết quả nghiệp vụ quan sát được, như tạo đơn, trừ tiền hoặc phát hành vé.

Một request có thể tạo nhiều transaction hoặc tác dụng phụ. Nhiều request có thể cùng đại diện cho một ý định nghiệp vụ. Kiểm thử cần định danh ý định nghiệp vụ bằng một khóa ổn định, không chỉ dựa vào connection ID hoặc request timestamp.

Ví dụ, một người dùng bấm “Thanh toán” hai lần do giao diện không phản hồi. Hai HTTP request khác nhau có thể cùng biểu diễn một lần thanh toán. Nếu mỗi request có request ID riêng nhưng không có idempotency key chung, backend không biết đó là cùng một ý định.

## 2. Semantics xử lý lặp: at-most-once, at-least-once và exactly-once

### 2.1. At-most-once

At-most-once có nghĩa một thao tác được thực hiện tối đa một lần theo phạm vi semantics đã chọn. Hệ thống có thể bỏ qua request lặp, nhưng nếu lần đầu thất bại trước khi thực hiện và không có cơ chế retry phù hợp, thao tác có thể không xảy ra.

Ưu điểm là tránh duplicate effect trong phạm vi được bảo đảm. Rủi ro là mất thao tác nếu request hoặc acknowledgement bị mất và hệ thống không có cách xác nhận, gửi lại an toàn.

### 2.2. At-least-once

At-least-once cho phép gửi lại cho đến khi nhận được xác nhận hoặc đạt giới hạn retry. Cách này tăng khả năng thao tác được xử lý, nhưng cùng một message hoặc request có thể được giao nhiều lần.

Consumer và endpoint cần idempotent hoặc có cơ chế deduplication để nhiều lần giao không tạo nhiều tác dụng phụ.

### 2.3. Exactly-once cần giới hạn phạm vi

“Exactly-once” thường chỉ đúng trong một phạm vi được xác định, ví dụ một transaction trong một database, một cặp producer/consumer trong một broker hoặc một thao tác được bảo vệ bằng idempotency key. Nó không tự động có nghĩa một hành động xuyên nhiều dịch vụ và nhà cung cấp bên ngoài chỉ xảy ra đúng một lần trong mọi sự cố.

Khi một service ghi database rồi gọi payment provider, hai thao tác nằm ở hai hệ thống khác nhau. Nếu database commit thành công nhưng response từ provider bị mất, không có transaction cục bộ nào tự động rollback được khoản thanh toán bên ngoài. Cần idempotency ở provider, trạng thái có thể tra cứu, outbox/inbox hoặc quy trình saga/compensation phù hợp.

| Semantics | Điều được ưu tiên | Rủi ro cần xử lý |
|---|---|---|
| At-most-once | Không thực hiện lặp | Thao tác có thể không xảy ra nếu request/ack mất |
| At-least-once | Thao tác cuối cùng được giao/xử lý | Có thể nhận nhiều lần, cần dedup/idempotency |
| Exactly-once trong một transaction boundary | Một kết quả commit trong phạm vi được hỗ trợ | Không tự mở rộng sang hệ thống ngoài transaction |
| Effectively-once ở cấp nghiệp vụ | Retry có thể xảy ra nhưng kết quả cuối chỉ có một tác dụng phụ | Cần key ổn định, lưu trạng thái bền vững và đối soát |

Khi viết tiêu chí kiểm thử, hãy nêu rõ “một lần” có nghĩa là một lần nhận request, một lần commit, một lần publish, một lần consume hay một tác dụng phụ nghiệp vụ duy nhất.

## 3. Idempotency: cùng ý định, cùng kết quả

### 3.1. Định nghĩa

Một thao tác idempotent là thao tác mà thực hiện lại với cùng định danh và cùng ý định không làm thay đổi kết quả nghiệp vụ sau lần đầu. Với API tạo đơn hoặc thanh toán, client gửi một **idempotency key** để service nhận diện các request lặp thuộc cùng một ý định.

Ví dụ:

- Lần đầu với key order-submit-7f2 tạo đơn hàng và lưu kết quả.
- Client timeout rồi gửi lại cùng key.
- Service tìm thấy key đã hoàn tất và trả lại kết quả trước đó.
- Không tạo thêm đơn hoặc tác dụng phụ mới.

Idempotency không có nghĩa mọi request có payload giống nhau đều là một thao tác. Hai đơn hàng giống nhau về nội dung có thể là hai ý định mua hàng khác nhau. Key cần được tạo ở ranh giới ý định nghiệp vụ và được tái sử dụng cho các lần retry của đúng ý định đó.

### 3.2. Quy tắc tạo và phạm vi key

Một idempotency key tốt cần:

- Được tạo một lần cho mỗi ý định nghiệp vụ.
- Được giữ nguyên qua timeout, reconnect, process restart và retry.
- Có entropy đủ cao để tránh va chạm.
- Được giới hạn theo principal/tenant và operation nếu hệ thống dùng namespace key.
- Không chứa thông tin bí mật hoặc dữ liệu cá nhân không cần thiết.
- Được truyền xuyên các lớp cần xử lý cùng một ý định.
- Được lưu đủ lâu để bao phủ cửa sổ retry và giao lại dự kiến.

Không tạo key mới mỗi lần client timeout. Nếu mỗi lần gửi lại có key mới, server sẽ coi đó là thao tác mới và idempotency không còn tác dụng.

Key có thể là UUID hoặc định danh ngẫu nhiên tương đương. Nếu key do client tạo, server vẫn cần xác thực quyền sở hữu và phạm vi của key để một tenant không thể tra cứu kết quả của tenant khác.

### 3.3. Ràng buộc key với payload

Server nên lưu dấu vân tay của request hoặc các trường nghiệp vụ có ý nghĩa cùng với key. Khi nhận lại cùng key:

- Cùng payload/ý định: trả trạng thái hoặc kết quả đã lưu.
- Payload khác: từ chối với lỗi conflict rõ ràng.
- Key đang được xử lý: trả trạng thái in-progress hoặc hướng dẫn client tra cứu/retry theo chính sách.
- Key chưa tồn tại: bắt đầu xử lý một lần.

Nếu cùng key được sử dụng cho payload khác mà server trả kết quả cũ một cách âm thầm, client có thể tưởng thao tác mới đã được thực hiện. Vì vậy, cần kiểm tra hash hoặc canonical representation của payload.

Hash cần được tính trên các trường có ý nghĩa nghiệp vụ. Tránh đưa trường thay đổi vô nghĩa như request timestamp, trace ID hoặc thứ tự field JSON không ổn định vào phép so sánh nếu chúng không làm thay đổi ý định.

### 3.4. Bản ghi idempotency

Một bản ghi có thể gồm:

| Trường | Mục đích |
|---|---|
| Scope/tenant | Phân tách namespace và quyền sở hữu |
| Idempotency key | Nhận diện ý định nghiệp vụ |
| Operation | Loại thao tác hoặc endpoint |
| Payload hash | Phát hiện key bị dùng với payload khác |
| State | In-progress, succeeded, failed-final hoặc trạng thái cần tra cứu |
| Business reference | ID đơn hàng, payment hoặc giao dịch |
| Response/result reference | Kết quả có thể trả lại cho client |
| Created/updated time | Theo dõi vòng đời và điều tra |
| Expiry/retention | Quy định thời gian giữ deduplication record |
| Version/lease | Hỗ trợ kiểm soát concurrency nếu cần |

Không nhất thiết phải lưu toàn bộ response nếu có thể tái tạo từ trạng thái nghiệp vụ. Nhưng kết quả trả lại cần nhất quán với lần đầu và không làm lộ dữ liệu ngoài quyền truy cập.

## 4. Lưu idempotency một cách bền vững và nguyên tử

### 4.1. Vì sao chỉ lưu key trong bộ nhớ là không đủ?

Nếu key chỉ được giữ trong memory của process, process restart hoặc failover có thể làm mất dấu request đã xử lý. Request retry đến instance khác sẽ bị coi là mới và tạo duplicate.

Tương tự, nếu idempotency record được lưu trong cache có eviction hoặc TTL quá ngắn, key có thể biến mất trước khi client hoặc broker ngừng retry. Cơ chế cần có nơi lưu bền vững phù hợp với yêu cầu nghiệp vụ và failure model.

### 4.2. Gắn kết deduplication với business transaction

Nguyên tắc quan trọng là cập nhật idempotency record và thay đổi nghiệp vụ phải có ranh giới nguyên tử phù hợp. Nếu database hỗ trợ, lưu key, business row và kết quả trong cùng transaction.

Luồng khái niệm:

1. Nhận key và xác thực scope.
2. Tính payload fingerprint.
3. Bắt đầu transaction.
4. Tạo hoặc khóa bản ghi idempotency theo unique key.
5. Nếu key đã hoàn tất, đọc kết quả và kết thúc transaction.
6. Nếu key mới, ghi thay đổi nghiệp vụ.
7. Lưu business reference và trạng thái hoàn tất.
8. Commit transaction.
9. Trả response.

Nếu bước 6 commit nhưng bước 7 lưu key thất bại ở một transaction khác, retry có thể tạo thao tác thứ hai. Ngược lại, nếu đánh dấu key hoàn tất trước khi business write commit, retry có thể nhận kết quả thành công trong khi dữ liệu nghiệp vụ chưa tồn tại.

### 4.3. Unique constraint và race condition

Hai request cùng key có thể đến hai instance gần như đồng thời. Cả hai đều có thể đọc “key chưa tồn tại” rồi cùng bắt đầu tạo dữ liệu nếu không có ràng buộc đồng thời.

Cần dùng unique constraint hoặc primitive concurrency tương đương ở nơi lưu idempotency record. Không dựa vào kiểm tra SELECT trước rồi INSERT như một biện pháp duy nhất.

Ví dụ schema minh họa:

~~~sql
CREATE TABLE idempotency_records (
    tenant_id       VARCHAR(100) NOT NULL,
    operation       VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    payload_hash    VARCHAR(128) NOT NULL,
    state           VARCHAR(30) NOT NULL,
    business_id     VARCHAR(100),
    result_json     TEXT,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    expires_at      TIMESTAMP,
    PRIMARY KEY (tenant_id, operation, idempotency_key)
);
~~~

Cấu trúc thực tế cần điều chỉnh theo database, kiểu dữ liệu, chính sách lưu trữ và yêu cầu bảo mật. Primary key ở đây biểu diễn tính duy nhất theo tenant, operation và key.

### 4.4. Luồng xử lý minh họa

~~~text
handle(request):
    scope = authorize_and_resolve_scope(request)
    key = require_idempotency_key(request)
    fingerprint = canonical_payload_hash(request)

    begin transaction

    record = insert_idempotency_if_absent(
        scope, request.operation, key, fingerprint, "IN_PROGRESS"
    )

    if record was not inserted:
        existing = read_record_for_update(scope, operation, key)

        if existing.payload_hash != fingerprint:
            rollback
            return CONFLICT

        if existing.state == "SUCCEEDED":
            result = existing.saved_result
            commit
            return result

        if existing.state == "IN_PROGRESS":
            commit
            return IN_PROGRESS_OR_STATUS_URL

        if existing.state == "FAILED_FINAL":
            result = existing.saved_failure
            commit
            return result

    business_result = apply_business_change(request)

    save_business_reference_and_result(key, business_result)
    mark_idempotency_succeeded(key, business_result)

    commit
    return business_result
~~~

Đây là pseudocode mô tả nguyên tắc, không phải triển khai dùng trực tiếp. Việc xử lý xung đột unique key, khóa hàng, isolation level, retry transaction và trả trạng thái in-progress phải phù hợp với database cụ thể. Nếu transaction bị rollback, cần bảo đảm không còn bản ghi in-progress giả tạo mà không có quy trình phục hồi.

### 4.5. Trạng thái in-progress và lease

Với thao tác dài hoặc xử lý bất đồng bộ, không thể giữ một database transaction mở trong toàn bộ thời gian chờ dependency. Hệ thống có thể lưu trạng thái in-progress với lease hoặc worker ownership.

Cần định nghĩa:

- Ai sở hữu công việc hiện tại?
- Lease hết hạn khi nào?
- Worker khác có thể tiếp quản ra sao?
- Làm sao phân biệt worker cũ vẫn chạy với worker mới?
- Nếu worker cũ quay lại sau khi lease hết hạn, có thể ghi đè kết quả mới không?
- Tác dụng phụ được bảo vệ bằng key hoặc fencing token nào?

Một lease hết hạn không tự chứng minh worker cũ đã dừng. Cần fencing token, version hoặc điều kiện cập nhật nguyên tử để worker cũ không thể commit sau khi quyền sở hữu đã chuyển.

## 5. Idempotency cho message và consumer

### 5.1. Vì sao broker có thể giao message nhiều lần?

Broker thường hỗ trợ redelivery khi consumer không xác nhận, mất kết nối hoặc process chết. Có thể xảy ra tình huống:

1. Consumer nhận message.
2. Consumer ghi business data thành công.
3. Consumer chết trước khi ack hoặc commit offset.
4. Broker giao lại message.
5. Consumer mới xử lý message lần nữa.

Đây là hành vi at-least-once thường gặp. Consumer cần xử lý lặp an toàn, không giả định mỗi message chỉ được giao một lần.

### 5.2. Inbox/deduplication table

Một mô hình phổ biến là lưu message ID đã xử lý trong cùng transaction với business effect. Đây thường được gọi là inbox hoặc processed-message table.

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(120) NOT NULL,
    message_id    VARCHAR(200) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    business_ref  VARCHAR(120),
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Luồng khái niệm:

1. Consumer nhận message có message ID ổn định.
2. Bắt đầu transaction database.
3. Insert message ID vào processed_messages.
4. Nếu key đã tồn tại, bỏ qua business effect và kết thúc xử lý lặp.
5. Nếu key mới, áp dụng thay đổi nghiệp vụ.
6. Commit business change và processed-message record cùng transaction.
7. Ack message hoặc commit offset theo semantics của broker.

Nếu insert dedup record và business effect nằm trong cùng transaction, process crash trước commit sẽ rollback cả hai; broker có thể giao lại và consumer thử lại. Nếu commit thành công nhưng ack bị mất, lần giao lại sẽ thấy message ID đã tồn tại và không tạo effect lần hai.

### 5.3. Ranh giới transaction với broker

Database transaction và broker acknowledgement thường không nằm trong cùng một transaction phân tán. Vì vậy, thứ tự commit và ack rất quan trọng.

| Thứ tự | Sự cố | Kết quả cần xử lý |
|---|---|---|
| Ack trước, business commit sau | Consumer chết sau ack nhưng trước commit | Message có thể mất khỏi broker trong khi business effect chưa có |
| Business commit trước, ack sau | Consumer chết sau commit trước ack | Message được giao lại; inbox cần ngăn duplicate |
| Cả hai thành công | Bình thường | Effect tồn tại và message đã được xác nhận |
| Transaction rollback | Lỗi trước commit | Message cần được retry hoặc chuyển theo chính sách |
| Ack outcome không rõ | Kết nối mất trong lúc ack | Broker có thể giao lại; consumer phải idempotent |

Không có một thứ tự chung phù hợp cho mọi broker. Hãy dùng cơ chế transaction/offset được broker hỗ trợ nếu có và vẫn xác minh business effect ở database. Với nhiều hệ thống, inbox/outbox là cách làm rõ ranh giới và hỗ trợ phục hồi.

## 6. Transactional outbox cho sự kiện phát ra ngoài

### 6.1. Vấn đề dual write

Một service có thể cần vừa cập nhật database vừa publish message. Nếu hai thao tác không cùng transaction:

- Database commit thành công nhưng publish thất bại: dữ liệu đã đổi nhưng event không được phát.
- Publish thành công nhưng database rollback: consumer nhận event cho một thay đổi không tồn tại.
- Publish thành công nhưng acknowledgement bị mất: publisher retry và có thể phát duplicate.

Đây là bài toán dual write.

### 6.2. Outbox pattern

Outbox lưu event cần phát trong cùng transaction với thay đổi nghiệp vụ. Một publisher riêng đọc outbox và gửi event đến broker. Event có ID ổn định để consumer deduplicate.

Luồng:

~~~mermaid
flowchart TD
    A["Business request"] --> B["Database transaction"]
    B --> C["Business row"]
    B --> D["Outbox event"]
    C --> E["Commit nguyên tử"]
    D --> E
    E --> F["Outbox publisher"]
    F --> G["Message broker"]
    G --> H["Consumer inbox/dedup"]
    H --> I["Business effect"]
~~~

Publisher có thể gửi event nhiều lần nếu không biết broker đã nhận hay chưa. Vì vậy, outbox không tự bảo đảm publish đúng một lần. Nó bảo đảm thay đổi nghiệp vụ và ý định phát event được lưu cùng nhau; consumer cần idempotency để xử lý redelivery an toàn.

### 6.3. Trạng thái outbox và phục hồi

Lưu event ID, aggregate/business ID, sequence, payload reference, created time, published state hoặc checkpoint. Cần có quy trình:

- Retry event chưa publish.
- Nhận diện publisher crash sau khi broker đã nhận event.
- Tránh event cũ ghi đè trạng thái mới.
- Duy trì ordering khi nghiệp vụ yêu cầu.
- Theo dõi outbox backlog và tuổi event lâu nhất.
- Đối soát event đã publish với trạng thái consumer.

Nếu có thể, dùng broker transaction hoặc producer idempotence phù hợp, nhưng vẫn giữ consumer deduplication cho tác dụng phụ nghiệp vụ.

## 7. Retry an toàn qua mạng

### 7.1. Chỉ retry khi semantics cho phép

Không phải mọi lỗi đều có thể retry giống nhau. Phân loại lỗi:

- **Lỗi chắc chắn chưa thực hiện:** ví dụ request bị từ chối trước khi được xử lý theo hợp đồng. Có thể retry nếu điều kiện đầu vào đã sửa.
- **Lỗi tạm thời và không có tác dụng phụ:** có thể retry theo chính sách.
- **Kết quả không xác định:** timeout hoặc connection reset sau khi request có thể đã được xử lý. Cần idempotency hoặc truy vấn trạng thái.
- **Lỗi vĩnh viễn:** validation error hoặc quyền truy cập bị từ chối; retry nguyên trạng thường không giúp.
- **Conflict:** cùng key nhưng payload khác; cần báo lỗi và xử lý như xung đột nghiệp vụ, không retry mù quáng.

Một client tốt cần biết operation có idempotent không, lỗi nào retryable, deadline còn lại và key nào phải giữ nguyên.

### 7.2. Exponential backoff và jitter

Retry liên tục ngay lập tức có thể làm dependency đang suy giảm càng quá tải. Exponential backoff tăng dần khoảng chờ; jitter phân tán thời điểm retry giữa các client.

Ví dụ minh họa:

~~~text
base_delay = 200 ms
max_delay  = 5 s
attempt    = 1, 2, 3, ...

delay = min(max_delay, base_delay * 2^(attempt - 1))
wait  = random(0, delay)
~~~

Cần giới hạn số lần retry và tổng deadline. Công thức cụ thể có thể dùng full jitter, equal jitter hoặc chính sách theo nền tảng. Nếu dependency trả Retry-After, client nên tôn trọng giá trị đó trong giới hạn deadline và policy.

### 7.3. Retry budget và amplification

Một request nghiệp vụ có thể tạo nhiều lần gọi dependency. Theo dõi:

- Số request nghiệp vụ ban đầu.
- Số lần attempt.
- Tỷ lệ request có retry.
- Số attempt trung bình và p99.
- Tổng request phát sinh do retry.
- Tỷ lệ retry thành công.
- Thời gian hoàn tất cuối cùng.
- Số transaction hoặc tác dụng phụ duy nhất.

Retry budget giúp giới hạn phần tải phát sinh do retry trong một cửa sổ. Nếu mọi client cùng retry theo cùng nhịp, dependency có thể nhận một đợt traffic đồng bộ. Backoff, jitter, circuit breaker và admission control cần được kiểm tra cùng nhau.

### 7.4. Deadline tổng thể và cancellation

Mỗi attempt phải nằm trong deadline tổng của thao tác. Không để retry tạo ra thời gian chờ vượt quá cam kết với người dùng.

Khi client hủy request hoặc deadline hết hạn, cần xác định cancellation có thực sự dừng xử lý phía server không. Cancellation của HTTP client không tự rollback transaction đã commit. Nếu server đã nhận và tiếp tục xử lý, trạng thái vẫn có thể hoàn tất sau khi client ngừng chờ.

## 8. Các tình huống network cần kiểm thử

### 8.1. Request bị mất trước khi đến server

Client phát request nhưng network drop trước ingress. Server không có transaction. Khi retry với cùng key, thao tác được thực hiện lần đầu.

Bằng chứng:

- Client scheduled/sent request.
- Gateway không có request ID tương ứng.
- Lần retry được nhận.
- Một business record được tạo.
- Idempotency record có một kết quả cuối cùng.

### 8.2. Server commit nhưng response bị mất

Đây là cửa sổ rủi ro cao. Server đã commit, nhưng client timeout. Retry phải trả lại kết quả cũ hoặc trạng thái có thể tra cứu.

Bằng chứng:

- Transaction ID và commit position trước timeout.
- Response bị drop hoặc connection reset.
- Retry giữ nguyên idempotency key.
- Không có business record thứ hai.
- Response retry tham chiếu cùng business ID.

### 8.3. Response đến client nhưng client không lưu được kết quả

Client có thể nhận response rồi crash trước khi cập nhật local state. Khi khởi động lại, client gửi lại thao tác. Server phải nhận ra cùng key và trả kết quả cũ.

Kịch bản này thường bị bỏ qua nếu chỉ test network drop. Hãy kiểm tra cả client process restart hoặc mất local state trong môi trường thử.

### 8.4. Kết nối bị reset trong lúc commit

Kết nối có thể mất khi database hoặc service đang commit. Client không biết transaction thành công hay rollback. Hệ thống cần truy vấn transaction state hoặc gửi lại cùng key để server giải quyết an toàn.

Không phân loại tất cả connection reset thành “chưa commit”. Kết quả có thể là committed, rolled back hoặc unknown trong lúc transaction còn đang kết thúc.

### 8.5. Hai request cùng key đến đồng thời

Client hoặc gateway có thể gửi retry trước khi request đầu hoàn tất. Hai instance nhận cùng key cùng lúc.

Kiểm thử cần xác minh:

- Unique constraint hoặc atomic claim chỉ cho một worker tạo business effect.
- Request thứ hai chờ, nhận in-progress hoặc nhận kết quả đã hoàn tất.
- Payload khác với cùng key bị từ chối.
- Worker crash không để key kẹt vĩnh viễn.
- Lease/fencing không cho worker cũ ghi đè kết quả của worker mới.

### 8.6. Retry sau failover

Request đầu được xử lý ở primary cũ, sau đó hệ thống failover. Client retry vào primary mới. Idempotency record và business state phải cùng được bảo toàn theo yêu cầu RPO.

Nếu business row được replicate nhưng idempotency record chưa replicate, retry có thể tạo duplicate. Vì vậy, kiểm thử failover phải đối chiếu cả hai loại dữ liệu và xác định chúng có cùng durability boundary hay không.

## 9. Thời hạn lưu idempotency và xử lý key hết hạn

### 9.1. Chọn retention

Retention cần bao phủ:

- Thời gian client có thể retry.
- Thời gian gateway/proxy có thể gửi lại.
- Thời gian broker có thể redeliver.
- Thời gian workflow hoặc batch có thể chạy lại.
- Cửa sổ phục hồi sau sự cố.
- Độ trễ vận hành trước khi đối soát xong.

Nếu key hết hạn sau 10 phút nhưng broker có thể giao lại message sau 24 giờ, duplicate vẫn có thể xuất hiện khi redelivery muộn.

### 9.2. Key hết hạn và request đến muộn

Cần xác định hành vi khi cùng key đến sau retention:

- Key được coi là mới và thao tác có thể chạy lại?
- Key cũ được giữ tombstone để từ chối tái sử dụng?
- Client phải dùng business reference để tra cứu trước?
- Operation có thể được replay an toàn từ event log không?

Với thao tác có hậu quả tài chính hoặc không thể đảo ngược, tombstone hoặc unique business constraint có thể cần tồn tại lâu hơn response cache. Không xóa dấu vết chỉ vì response đã hết hạn.

### 9.3. Không tái sử dụng key

Client không nên dùng lại key cũ cho một ý định mới. Server nên phát hiện payload mismatch và trả conflict. Tài liệu API cần mô tả phạm vi key, thời hạn, kết quả khi gửi lại và cách xử lý key hết hạn.

## 10. Kiểm thử không mất dữ liệu và không tạo duplicate

### 10.1. Xác định invariant trước khi chạy

Một bài kiểm thử cần có điều kiện đúng/sai có thể kiểm tra. Ví dụ:

- Một idempotency key chỉ liên kết với một business ID cuối cùng.
- Một payment intent chỉ có một charge hợp lệ.
- Một order submission chỉ tạo một đơn hàng.
- Tổng số tiền ghi nhận bằng số tiền được xác nhận.
- Mỗi message ID tạo tối đa một business effect.
- Mọi acknowledged write trước sự cố còn tồn tại sau phục hồi.
- Một event sequence không bị bỏ qua khi consumer tiếp tục.
- Các bản ghi liên quan thỏa mãn foreign key hoặc invariant nghiệp vụ.

Nếu nghiệp vụ cho phép nhiều tác dụng phụ có chủ đích, định nghĩa rõ uniqueness key ở cấp nào. Ví dụ một đơn hàng có nhiều dòng hàng; mục tiêu không phải chỉ có một row, mà là một order aggregate hợp lệ duy nhất cho một submission.

### 10.2. Chuẩn bị transaction inventory

Trước khi test, tạo danh sách thao tác với ID duy nhất:

| Trường | Ví dụ |
|---|---|
| Run ID | retry-run-2026-04 |
| Operation ID | submit-000184 |
| Idempotency key | idem-7b... |
| Payload hash | sha256:... |
| Expected business ID | order-... |
| Initial state | NOT_SUBMITTED |
| Acknowledged? | false |
| Expected effects | Một order, một outbox event |

Sau khi test, truy vấn theo key và đối chiếu:

- Số bản ghi business.
- Số idempotency record.
- Số event/outbox.
- Số message đã xử lý.
- Số tác dụng phụ ở hệ thống ngoài.
- Trạng thái cuối cùng và các reference liên quan.

Lưu số lượng là chưa đủ. Kiểm tra cả ID, trạng thái, giá trị và quan hệ giữa các bản ghi.

### 10.3. Ma trận fault injection

| ID | Điểm inject | Cửa sổ lỗi | Hành vi retry cần kiểm tra | Kết quả bắt buộc |
|---|---|---|---|---|
| RETRY-01 | Client/network | Request mất trước ingress | Gửi lại cùng key | Một business effect |
| RETRY-02 | Response path | Sau commit, trước client nhận | Retry cùng key | Trả kết quả cũ, không duplicate |
| RETRY-03 | Process | Service crash sau commit trước response | Client retry sau restart | Dữ liệu và key còn bền vững |
| RETRY-04 | Database | Transaction rollback trước commit | Retry theo policy | Chỉ một commit thành công |
| RETRY-05 | Concurrency | Hai request cùng key đồng thời | Cả hai đến nhiều instance | Một worker tạo effect |
| RETRY-06 | Payload | Cùng key nhưng payload khác | Gửi request xung đột | Conflict, không thay đổi effect |
| RETRY-07 | Broker | Consumer commit business rồi chết trước ack | Broker redeliver | Inbox ngăn duplicate |
| RETRY-08 | Publisher | Outbox publish thành công nhưng ack mất | Publisher gửi lại event | Consumer deduplicate |
| RETRY-09 | Failover | Primary đổi vai trò sau commit | Retry vào primary mới | Business row và key nhất quán |
| RETRY-10 | Retention | Retry sau gần hoặc sau expiry | Gửi lại key | Hành vi theo retention contract |

Mỗi kịch bản cần baseline, fault ID, thời gian inject, số lần retry, trạng thái trước/sau và phương pháp cleanup. Chạy từng fault riêng trước khi kết hợp nhiều fault.

### 10.4. Thực hiện kiểm thử theo bước

1. Tạo một ý định nghiệp vụ với idempotency key duy nhất.
2. Ghi payload hash, transaction inventory và trạng thái ban đầu.
3. Gửi request lần đầu và ghi nhận request/trace ID.
4. Inject fault tại cửa sổ đã chọn.
5. Ghi kết quả client thấy: success, timeout, reset hoặc unknown.
6. Gửi lại cùng ý định với cùng key theo retry policy.
7. Nếu cần, gửi đồng thời nhiều retry để kiểm tra race condition.
8. Truy vấn idempotency record và business data.
9. Đối chiếu outbox/inbox, message và tác dụng phụ bên ngoài.
10. Gỡ fault, xác minh backlog và trạng thái cuối.
11. Chạy đối soát toàn bộ transaction inventory.
12. Tính kết quả pass/fail/inconclusive theo invariant đã định trước.

## 11. Ví dụ: API tạo đơn hàng

Giả sử client tạo đơn hàng bằng endpoint POST /orders. Mỗi lần người dùng bấm xác nhận, client tạo một idempotency key và lưu key đó cùng trạng thái thao tác. Nếu request timeout, client gửi lại cùng key.

### 11.1. Hành vi mong đợi

- Request đầu tạo một order ID và lưu kết quả.
- Response bị mất sau commit.
- Client timeout và retry cùng key.
- Service trả lại cùng order ID.
- Số order trong database vẫn là một.
- Outbox chỉ có một event nghiệp vụ theo event ID.
- Consumer có thể nhận event nhiều lần nhưng chỉ tạo một downstream effect.

### 11.2. Bảng đối chiếu

| Lần gọi | Key | Kết quả client | Trạng thái server | Business effect |
|---|---|---|---|---|
| 1 | K-100 | Timeout | Đã commit order O-55 | Tạo O-55 |
| 2 | K-100 | Success | Trả kết quả đã lưu | Không tạo thêm |
| 3 | K-100 | Success | Trả cùng kết quả | Không tạo thêm |
| 4 | K-101 | Success | Xử lý ý định mới | Tạo order mới O-56 |
| 5 | K-100 với payload khác | Conflict | Key/payload mismatch | Không thay đổi dữ liệu |

Kết quả pass cần chứng minh request 1–3 chỉ tạo một order, request 4 tạo một ý định mới độc lập, và request 5 không thể chiếm dụng key cũ để thay đổi nội dung.

## 12. Ví dụ: xử lý thanh toán với nhà cung cấp bên ngoài

Thanh toán thường có rủi ro cao vì service nội bộ và payment provider không dùng chung database transaction.

### 12.1. Luồng an toàn

- Tạo payment intent nội bộ với ID ổn định.
- Gửi provider request kèm idempotency key theo contract của provider.
- Nếu timeout, không tạo payment intent mới.
- Tra cứu trạng thái provider theo reference hoặc gửi lại cùng key nếu contract cho phép.
- Lưu provider transaction ID và trạng thái cuối.
- Đối soát giao dịch provider với ledger nội bộ.

### 12.2. Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Created | Intent nội bộ đã tạo | Có thể bắt đầu gửi provider |
| Submitted | Request đã gửi | Chờ response hoặc tra cứu |
| Unknown | Timeout, không rõ provider đã xử lý chưa | Tra cứu theo key/reference |
| Authorized | Provider đã authorize | Không gửi authorize mới với key khác |
| Captured | Tiền đã capture | Ghi nhận một charge |
| Failed-final | Provider xác nhận thất bại cuối | Cho phép flow mới theo nghiệp vụ |
| Reversed/refunded | Có thao tác bù trừ | Gắn với giao dịch gốc và đối soát |

Không chuyển trạng thái Unknown thành Failed chỉ vì client timeout. Nếu gửi lại bằng key mới, provider có thể thực hiện charge thứ hai.

### 12.3. Nếu provider không hỗ trợ idempotency?

Khi provider không có idempotency key hoặc lookup đáng tin cậy, hệ thống cần thiết kế một quy trình xử lý unknown riêng:

- Dùng merchant reference duy nhất nếu provider hỗ trợ tìm kiếm.
- Không tự động gửi lại thao tác không an toàn khi kết quả chưa rõ.
- Chuyển giao dịch sang trạng thái cần đối soát.
- Đối chiếu settlement hoặc báo cáo provider.
- Chỉ cho phép thao tác tiếp theo sau khi xác định trạng thái giao dịch trước.
- Dùng compensation/refund nếu có charge trùng đã xác nhận.

Không thể đảm bảo không duplicate chỉ bằng cách retry ở client nếu hệ thống ngoài không cung cấp cách nhận diện hoặc tra cứu cùng một ý định.

## 13. Đo tính đúng đắn sau retry và failover

### 13.1. Các phép kiểm tra định lượng

Có thể tính:

- unique_business_effects: số tác dụng phụ nghiệp vụ duy nhất.
- duplicate_effects: số tác dụng phụ vượt quá số dự kiến.
- missing_acknowledged_effects: số thao tác đã xác nhận nhưng không tồn tại sau phục hồi.
- unknown_outcomes: số thao tác chưa xác định trạng thái cuối.
- duplicate_messages: số lần giao lại message.
- deduplicated_messages: số lần message lặp được nhận diện và bỏ qua an toàn.
- idempotency_conflicts: số request dùng cùng key với payload khác.
- retry_attempts: tổng số lần thử.
- recovery_duration: thời gian từ fault đến khi luồng nghiệp vụ đáp ứng tiêu chí.

Đối với mỗi operation ID, kỳ vọng có một business effect cuối cùng hoặc một trạng thái thất bại rõ ràng theo contract. Không để transaction unknown kéo dài vô hạn mà không có quy trình xử lý.

### 13.2. Kiểm tra bằng truy vấn và đối soát

Truy vấn theo idempotency key và business ID:

~~~sql
SELECT
    tenant_id,
    operation,
    idempotency_key,
    payload_hash,
    state,
    business_id,
    created_at,
    updated_at
FROM idempotency_records
WHERE tenant_id = :tenant
  AND operation = :operation
  AND idempotency_key = :key;
~~~

Kiểm tra business effect theo reference:

~~~sql
SELECT business_id, COUNT(*) AS effect_count
FROM business_operations
WHERE operation_reference = :reference
GROUP BY business_id;
~~~

Truy vấn cụ thể cần khớp schema và semantics của ứng dụng. Có thể cần group theo business key, payment intent, event ID hoặc aggregate ID. Một kết quả có COUNT(*) = 1 ở một bảng không chứng minh downstream side effect cũng chỉ xảy ra một lần.

### 13.3. Đối soát xuyên hệ thống

Nếu luồng đi qua nhiều thành phần, đối chiếu các reference:

- Client operation ID.
- API idempotency key.
- Database transaction/business ID.
- Outbox event ID.
- Broker message ID và offset.
- Consumer inbox key.
- Provider transaction ID.
- Ledger hoặc downstream business reference.

Một bảng correlation giúp phát hiện chỗ bị mất hoặc nhân đôi. Nếu một hệ thống không cung cấp ID liên kết, cần ghi rõ khoảng trống quan sát và bổ sung reference ở lần thiết kế tiếp theo.

## 14. Những sai lầm thường gặp

- **Tạo idempotency key mới cho mỗi retry:** server coi mỗi lần gửi là ý định mới. Giữ nguyên key cho cùng một ý định.
- **Coi timeout là thất bại:** server có thể đã commit. Xử lý trạng thái unknown và tra cứu theo reference.
- **Chỉ lưu key trong memory/cache dễ mất:** restart hoặc eviction làm mất dấu dedup. Lưu bền vững theo yêu cầu durability.
- **Lưu idempotency record sau business commit trong transaction riêng:** crash giữa hai bước tạo duplicate window. Gắn record và business effect trong cùng transaction khi có thể.
- **SELECT trước rồi INSERT mà không có unique constraint:** hai request đồng thời có thể cùng vượt qua kiểm tra. Dùng unique key hoặc atomic claim.
- **Cùng key nhưng payload khác vẫn trả kết quả cũ:** client có thể hiểu nhầm thao tác mới đã được thực hiện. Kiểm tra payload fingerprint và trả conflict.
- **Ack message trước khi business commit:** process crash có thể làm mất message mà không có effect. Xác định transaction boundary và thứ tự ack.
- **Commit business effect rồi bỏ qua dedup record:** redelivery tạo tác dụng phụ lần hai. Lưu inbox record cùng transaction.
- **Cho rằng outbox publish đúng một lần:** publisher có thể gửi lại sau khi mất acknowledgement. Consumer vẫn cần idempotency.
- **Xóa key quá sớm:** retry muộn hoặc redelivery sau failover có thể tạo duplicate. Retention phải bao phủ retry window.
- **Không kiểm tra worker cũ sau lease expiry:** worker cũ có thể commit sau khi worker mới tiếp quản. Dùng fencing/version hoặc conditional write.
- **Chỉ kiểm tra số row:** duplicate và missing có thể bù trừ về số lượng. Đối chiếu theo business ID và invariant.
- **Tự retry payment khi trạng thái unknown:** có thể charge hai lần. Tra cứu provider trước hoặc dùng idempotency key provider.
- **Chỉ test lỗi trước commit:** bỏ qua cửa sổ response/ack bị mất sau commit. Inject fault ở nhiều điểm của lifecycle.
- **Không đối soát sau failover:** idempotency record và business data có thể replicate khác nhau. Kiểm tra cả hai sau chuyển đổi.

## 15. Mẫu đặc tả kiểm thử retry/idempotency

Mẫu YAML giúp mô tả một kịch bản có thể tái lập. Thay placeholder bằng giá trị đã xác nhận; không mặc định kết quả là pass.

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  business_operation: "<operation-name>"
  environment: "<approved-test-environment>"
  build: "<commit-or-version>"

request:
  operation_id: "<stable-business-intent-id>"
  idempotency_key: "<same-key-for-all-retries>"
  tenant_or_scope: "<authorized-scope>"
  payload_hash: "<canonical-payload-hash>"
  expected_business_effects: 1
  retry_policy:
    max_attempts: "<limit>"
    backoff: "<policy>"
    total_deadline: "<duration>"

fault:
  injection_point: "<request-path-response-path-process-broker-or-network>"
  failure_window: "<before-receive-before-commit-after-commit-before-ack>"
  fault_type: "<drop-timeout-reset-crash-partition>"
  start_condition: "<deterministic-trigger>"
  duration: "<bounded-duration>"
  fault_id: "<unique-fault-id>"

idempotency:
  storage: "<durable-store>"
  unique_scope: "<tenant-operation-key>"
  payload_mismatch_behavior: "conflict"
  in_progress_behavior: "<wait-status-or-retry-after>"
  retention: "<duration>"
  transaction_boundary: "<business-write-and-dedup-atomicity>"

expected:
  same_key_same_payload: "same-final-result"
  same_key_different_payload: "conflict"
  concurrent_same_key: "one-business-effect"
  acknowledged_write_survives: true
  duplicate_business_effects: 0
  missing_acknowledged_effects: 0

evidence:
  request_ids: ["<request-id>"]
  transaction_ids: ["<transaction-id>"]
  business_ids: ["<business-id>"]
  outbox_event_ids: ["<event-id>"]
  message_ids_offsets: ["<message-id-or-offset>"]
  provider_references: ["<provider-reference>"]
  metrics: ["<metric-reference>"]
  logs_traces: ["<artifact-reference>"]

assessment:
  retries_sent: "<count>"
  unique_business_effects: "<count>"
  duplicate_effects: "<count>"
  missing_acknowledged_effects: "<count>"
  unknown_outcomes: "<count>"
  reconciliation: "pass | fail | inconclusive"
  limitations: ["<evidence-gap>"]
~~~

Nếu test không dùng message broker hoặc provider ngoài, để các trường đó là not_applicable. Nếu không thể xác minh một tác dụng phụ, đánh dấu inconclusive thay vì suy đoán từ HTTP response.

## 16. Checklist xác nhận không mất dữ liệu hoặc tạo thao tác trùng

- [ ] Mỗi ý định nghiệp vụ có operation ID và idempotency key ổn định.
- [ ] Mọi retry của cùng ý định giữ nguyên key và payload semantics.
- [ ] Server ràng buộc key theo scope/tenant và operation.
- [ ] Payload khác với cùng key bị phát hiện và trả conflict.
- [ ] Idempotency record được lưu bền vững và có unique constraint.
- [ ] Business write và dedup record có transaction boundary phù hợp.
- [ ] Request đồng thời cùng key chỉ tạo một business effect.
- [ ] Trạng thái in-progress, unknown và failed-final có semantics rõ.
- [ ] Retry có giới hạn, backoff, jitter, budget và deadline tổng.
- [ ] Timeout sau commit được kiểm thử.
- [ ] Process crash trước/sau commit và trước acknowledgement được kiểm thử.
- [ ] Message redelivery được bảo vệ bằng inbox/dedup.
- [ ] Outbox publisher và consumer có thể xử lý publish/delivery lặp.
- [ ] Retention bao phủ retry, redelivery và recovery window.
- [ ] Failover bảo toàn business state và idempotency state theo yêu cầu.
- [ ] Giao dịch đã xác nhận được đối chiếu sau phục hồi.
- [ ] Không có duplicate effect, missing effect hoặc unknown outcome chưa xử lý.
- [ ] Evidence liên kết request, transaction, event, message và provider reference.
- [ ] Kết quả được phân loại pass, fail hoặc inconclusive theo invariant.

## 17. Tiêu chí kết luận

Một bài kiểm thử đạt khi tất cả điều kiện đã định trước được chứng minh bằng dữ liệu:

1. Fault thực sự xảy ra tại cửa sổ đã chọn và có bằng chứng tại điểm inject.
2. Client hoặc broker thực hiện retry theo đúng policy.
3. Cùng một ý định được nhận diện bằng key ổn định.
4. Các request đồng thời hoặc redelivery không tạo business effect thứ hai.
5. Mọi thao tác đã được xác nhận vẫn tồn tại sau phục hồi.
6. Các thao tác có kết quả không xác định được tra cứu hoặc đối soát đến trạng thái cuối.
7. Dữ liệu liên quan giữa business table, outbox, inbox, broker và provider nhất quán theo contract.
8. SLI, RTO/RPO và backlog phục hồi đạt mục tiêu nếu thuộc phạm vi bài test.

Phân loại:

- **PASS:** mọi invariant trọng yếu được kiểm chứng; không có acknowledged effect bị mất hoặc duplicate effect; trạng thái pending đã được giải quyết.
- **FAIL:** có thao tác đã xác nhận bị mất, tác dụng phụ bị nhân đôi hoặc contract retry/idempotency bị vi phạm.
- **INCONCLUSIVE:** thiếu transaction inventory, provider reference, commit position hoặc telemetry để xác định trạng thái cuối.

Không kết luận PASS chỉ vì API trả HTTP 200 hoặc vì số bản ghi tổng không đổi. Cần chứng minh cùng một ý định chỉ tạo một kết quả nghiệp vụ và mọi thao tác đã xác nhận còn tồn tại sau khi fault được gỡ.

Gửi lại request là điều bình thường trong hệ thống phân tán; điều cần bảo đảm là việc gửi lại không làm thay đổi kết quả nghiệp vụ ngoài ý muốn. Khi idempotency key ổn định, deduplication được lưu bền vững và nguyên tử với business effect, retry có giới hạn, cùng đối soát xuyên hệ thống, nhóm có thể chứng minh hệ thống không mất dữ liệu và không tạo thao tác trùng khi mạng hoặc thành phần gặp sự cố.
