# Nguy cơ tính phí lặp và tác dụng phụ khi thực hiện lại tác vụ

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vì sao retry một lời gọi AI có thể tạo thêm chi phí dù ứng dụng không nhận được response.
- Phân biệt retry request đến model với retry toàn bộ workflow nghiệp vụ.
- Nhận diện những thao tác có side effect như thanh toán, tạo đơn, gửi email hoặc ghi dữ liệu.
- Thiết kế idempotency key ổn định cho một ý định nghiệp vụ.
- Lưu trạng thái từng bước, request ID và kết quả để tránh thực hiện lại ngoài ý muốn.
- Kết hợp transactional outbox, inbox/deduplication và atomic state transition.
- Xử lý timeout không rõ kết quả, retry có giới hạn và compensation.
- Kiểm thử các tình huống response bị mất, message trùng và worker chạy lại.

## Vì sao retry có thể gây tính phí lặp?

Một lời gọi model có thể được tính phí theo token đầu vào, token đầu ra, thời lượng audio, số ảnh hoặc đơn vị sử dụng khác của provider. Ứng dụng gửi request nhưng kết nối bị timeout trước khi nhận response. Điều đó không chứng minh provider chưa xử lý request.

Ví dụ:

1. Ứng dụng gửi prompt đến provider.
2. Provider nhận request, chạy model và tính usage.
3. Provider gửi response nhưng mạng bị ngắt hoặc ứng dụng hết timeout.
4. Ứng dụng chỉ thấy lỗi timeout.
5. Retry gửi lại prompt và provider thực hiện thêm một lần sinh.

Kết quả có thể là hai lần xử lý được tính phí trong khi ứng dụng chỉ sử dụng một câu trả lời. Với model có đầu ra không tất định, lần gọi thứ hai còn có thể trả nội dung khác lần đầu.

Đây là điểm quan trọng khi dùng Spring AI: `ChatClient` và `ChatModel` cung cấp API gọi model, nhưng ứng dụng phải tự xác định chính sách retry, idempotency và xử lý trạng thái nghiệp vụ. Không nên giả định một lần gọi `.call()` chỉ có thể bị tính phí một lần nếu ứng dụng hoặc tầng mạng thực hiện retry.

## Retry request khác retry workflow

Một workflow AI có thể gồm nhiều bước:

1. Gọi model phân loại yêu cầu.
2. Tìm dữ liệu hoặc gọi tool.
3. Gọi model tạo đề xuất.
4. Ghi kết quả vào database.
5. Gửi email hoặc gọi dịch vụ thanh toán.

Retry một request model chỉ lặp lại một bước sinh nội dung. Retry toàn bộ workflow có thể lặp tất cả các bước trước đó, bao gồm cả side effect đã thành công.

| Phạm vi retry | Ví dụ | Rủi ro |
|---|---|---|
| Một request đọc | Tải metadata hoặc đọc dữ liệu. | Có thể tăng tải nhưng thường không tạo side effect nghiệp vụ. |
| Một request model | Gửi lại cùng prompt sau timeout. | Có thể phát sinh thêm usage/chi phí và câu trả lời khác. |
| Một bước ghi | Tạo bản ghi hoặc cập nhật trạng thái. | Có thể tạo bản ghi trùng hoặc ghi đè dữ liệu. |
| Một side effect bên ngoài | Thanh toán, gửi email, tạo đơn. | Có thể thực hiện hành động hai lần. |
| Toàn workflow | Chạy lại từ bước đầu sau khi worker crash. | Có thể lặp cả chi phí model lẫn hành động nghiệp vụ đã hoàn tất. |

Trước khi thêm retry, hãy xác định ranh giới của thao tác được thực hiện lại. Một retry an toàn ở tầng HTTP không đồng nghĩa toàn bộ quy trình nghiệp vụ an toàn để chạy lại.

## Phân biệt lỗi chắc chắn thất bại và kết quả không xác định

Không phải lỗi nào cũng cho biết thao tác đã xảy ra hay chưa.

| Tình huống | Có thể kết luận gì? | Hành động phù hợp |
|---|---|---|
| Validation thất bại trước khi gửi request | Provider chưa nhận request nếu chắc chắn chưa có network call. | Sửa input; không retry nguyên trạng. |
| Kết nối thất bại trước khi gửi byte request | Có thể chưa được xử lý, tùy transport có xác nhận hay không. | Phân loại theo lỗi transport; retry có giới hạn nếu đủ căn cứ. |
| Timeout sau khi gửi request | Không biết provider đã xử lý hay chưa. | Đánh dấu kết quả chưa xác định; tra cứu theo request ID/idempotency nếu provider hỗ trợ. |
| Provider trả response lỗi rõ ràng | Biết provider đã phản hồi; ý nghĩa phụ thuộc mã lỗi. | Phân loại lỗi; không mặc định retry mọi lỗi. |
| Response thành công nhưng ứng dụng crash trước khi lưu | Provider có thể đã tính phí và tạo kết quả; ứng dụng chưa lưu kết quả. | Tìm cách khôi phục bằng request ID/log hoặc ghi nhận lần gọi mới có kiểm soát. |
| Database commit thành công nhưng worker không ack message | Side effect nội bộ có thể đã hoàn tất; message có thể được giao lại. | Worker cần deduplicate và kiểm tra trạng thái trước khi thực hiện lại. |

Timeout là trạng thái mơ hồ. Không được diễn giải “không nhận được response” thành “provider chưa xử lý request”. Nếu provider không cung cấp API tra cứu hoặc idempotency cho thao tác sinh, ứng dụng có thể không xác định được kết quả của lần gọi đã timeout.

## Model call cũng là một thao tác có chi phí

Trong nhiều hệ thống, model call không cập nhật database nghiệp vụ nhưng vẫn tạo ra tác động tài chính và tài nguyên. Do đó, cần ghi nhận mỗi lần thử như một operation riêng.

Thông tin nên lưu:

- ID nghiệp vụ của tác vụ hoặc job.
- ID duy nhất của từng lần gọi model.
- Provider và model đã chọn.
- Thời điểm bắt đầu, kết thúc và trạng thái kết quả.
- Request ID do provider trả về nếu có.
- Attempt number và nguyên nhân retry.
- Usage/token metadata và chi phí ước tính nếu provider cung cấp.
- Trạng thái: `STARTED`, `SUCCEEDED`, `FAILED`, `UNKNOWN` hoặc trạng thái tương đương.

Không nên chỉ lưu một bộ đếm retry trên job. Một bảng attempt riêng giúp phân biệt nhiều lần gọi, đối soát usage và biết response nào đã được sử dụng.

Ví dụ mô hình dữ liệu:

```java
public enum AiCallStatus {
    STARTED,
    SUCCEEDED,
    FAILED,
    UNKNOWN
}

public record AiCallAttempt(
    UUID callId,
    UUID jobId,
    int attemptNumber,
    String provider,
    String model,
    AiCallStatus status,
    String providerRequestId,
    Long inputTokens,
    Long outputTokens,
    Instant startedAt,
    Instant finishedAt,
    String failureCode
) {}
```

Đây là DTO minh họa. Ứng dụng có thể lưu thành entity hoặc bảng audit riêng. Không lưu API key, header xác thực hay toàn bộ prompt nhạy cảm vào bảng attempt mặc định.

## Idempotency là gì?

Một thao tác idempotent có thể được thực hiện nhiều lần với cùng định danh mà kết quả nghiệp vụ vẫn tương đương với một lần thực hiện. Ví dụ, yêu cầu “đặt trạng thái đơn hàng thành `CONFIRMED`” có thể idempotent nếu được triển khai bằng cập nhật trạng thái có điều kiện. Ngược lại, “tạo thêm một đơn hàng mới” không idempotent nếu mỗi lần gọi đều sinh ID mới.

Idempotency thường được thực hiện bằng một khóa ổn định cho một ý định nghiệp vụ. Backend lưu khóa cùng trạng thái và kết quả thao tác. Khi nhận lại cùng khóa, hệ thống trả kết quả đã ghi nhận hoặc trạng thái đang xử lý thay vì thực hiện side effect lần nữa.

Một khóa idempotency cần:

- Ổn định qua các lần retry của cùng một ý định.
- Khác nhau giữa hai ý định nghiệp vụ độc lập.
- Được tạo hoặc xác thực ở backend, gắn với tenant/owner và operation.
- Có unique constraint hoặc cơ chế atomic để chống race condition.
- Gắn với hash của payload để phát hiện dùng lại khóa cho nội dung khác.
- Có thời hạn lưu phù hợp với cửa sổ retry và đối soát.

Không tạo khóa mới mỗi lần retry. Nếu mỗi lần thử có một UUID mới, hệ thống nhận nó như một thao tác mới và không thể deduplicate.

## Idempotency cho thao tác nghiệp vụ

Ví dụ một workflow tạo hóa đơn từ kết quả AI. Sau khi model trích xuất dữ liệu, ứng dụng cần tạo một hóa đơn trong hệ thống kế toán.

Không an toàn nếu mỗi lần worker chạy lại đều gọi:

```java
invoiceService.createInvoice(extraction);
```

Nếu worker crash sau khi hóa đơn đã được tạo nhưng trước khi job được đánh dấu hoàn tất, lần chạy sau có thể tạo hóa đơn thứ hai.

Thay vào đó, xác định một operation key từ job và bước nghiệp vụ:

```java
String operationKey = jobId + ":create-invoice";
invoiceService.createInvoiceIfAbsent(operationKey, extraction);
```

`createInvoiceIfAbsent(...)` là API do ứng dụng định nghĩa. Nó cần lưu operation key trong cùng transaction với bản ghi hóa đơn hoặc dùng unique constraint để chỉ cho phép một kết quả tương ứng. Chỉ kiểm tra trước bằng `SELECT` rồi `INSERT` sau mà không có unique constraint vẫn có race condition khi hai worker chạy đồng thời.

Ví dụ bảng operation:

```sql
CREATE TABLE business_operation (
    operation_key VARCHAR(200) PRIMARY KEY,
    operation_type VARCHAR(80) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    status VARCHAR(30) NOT NULL,
    result_ref VARCHAR(300),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

Khi một request đến với khóa đã tồn tại:

- Payload hash giống và trạng thái hoàn tất: trả kết quả đã lưu.
- Payload hash giống và đang chạy: trả trạng thái đang xử lý hoặc chờ kết quả.
- Payload hash khác: trả conflict; không thực hiện thao tác với cùng key.
- Thao tác trước thất bại rõ ràng: chỉ cho phép thử lại theo quy tắc trạng thái đã định nghĩa.

## Idempotency với nhà cung cấp bên ngoài

Các dịch vụ thanh toán, gửi email, lưu trữ hoặc API nghiệp vụ có thể hỗ trợ idempotency key. Nếu có, hãy gửi cùng một key cho mọi lần retry của cùng thao tác.

Ví dụ minh họa:

```java
PaymentResult chargeInvoice(
    Invoice invoice,
    String operationKey
) {
    return paymentClient.charge(
        invoice.amount(),
        invoice.currency(),
        operationKey
    );
}
```

`paymentClient.charge(...)` ở đây đại diện cho client của hệ thống thanh toán; tên method và cách truyền key phụ thuộc SDK/provider. Cần đọc tài liệu của nhà cung cấp để xác định:

- Header hoặc trường nào mang idempotency key.
- Thời gian provider lưu key.
- Cùng key nhưng payload khác được xử lý ra sao.
- Request đang xử lý được trả về như thế nào.
- Có API tra cứu kết quả theo key hoặc transaction ID hay không.

Không phải mọi provider đều hỗ trợ idempotency. Không được tự thêm một header tùy ý rồi giả định phía nhận sẽ deduplicate. Nếu dịch vụ ngoài không hỗ trợ, ứng dụng cần một quy trình đối soát hoặc thiết kế giảm thiểu rủi ro riêng.

## Có thể deduplicate một model generation không?

Không nên mặc định rằng provider AI hỗ trợ idempotency cho endpoint sinh nội dung. Nhiều endpoint generation là request tạo mới; gửi lại cùng prompt có thể tạo một lần xử lý khác, tốn thêm chi phí và cho output khác.

Nếu provider có tài liệu chính thức về idempotency key hoặc request replay, hãy tuân thủ chính xác semantics, phạm vi và thời hạn của nó. Nếu không có, ứng dụng chỉ có thể quản lý attempt ở phía mình và hạn chế retry khi kết quả còn mơ hồ.

Một số chiến lược:

- Tránh retry tự động khi timeout xảy ra sau khi request có thể đã được gửi.
- Dùng request ID/provider operation ID để tra cứu nếu API hỗ trợ.
- Lưu response ngay khi nhận được trước khi chạy bước nghiệp vụ tiếp theo.
- Nếu phải gọi lại, ghi nhận đó là attempt mới và chấp nhận khả năng phát sinh chi phí mới.
- Cân nhắc cache kết quả theo business key chỉ khi input, model, options, prompt version và chính sách dữ liệu tương ứng; cache không thay thế idempotency của side effect.

Cache có thể giúp tái sử dụng một kết quả đã lưu, nhưng không bảo đảm request đầu tiên chỉ bị tính phí một lần khi response bị mất trước lúc cache ghi nhận.

## Tách model generation khỏi side effect

Một nguyên tắc quan trọng là model đề xuất nội dung hoặc tool call; ứng dụng mới quyết định thực thi side effect.

Ví dụ, model đề xuất hoàn tiền không có nghĩa tiền đã được hoàn. Backend phải:

1. Kiểm tra kết quả model và dữ liệu nguồn.
2. Xác minh người dùng có quyền.
3. Kiểm tra trạng thái giao dịch và điều kiện nghiệp vụ.
4. Tạo operation record với idempotency key.
5. Gọi dịch vụ thanh toán theo key nếu provider hỗ trợ.
6. Lưu kết quả và trạng thái cuối.

Không thực thi thanh toán chỉ vì assistant trả về JSON có `"action":"refund"`. Structured output hợp lệ về cú pháp không thay thế authorization, validation hoặc xác nhận của nghiệp vụ.

## Tool calling và nguy cơ lặp tác dụng phụ

Trong Spring AI, model có thể trả tool call thông qua `AssistantMessage`. Tool call là đề xuất/yêu cầu của assistant; ứng dụng thực thi tool. Nếu workflow retry sau khi tool đã chạy, side effect có thể bị lặp.

Ví dụ:

```text
Model yêu cầu: createOrder(customerId, items)
Ứng dụng gọi OrderService: tạo đơn hàng ORD-1001
Worker crash trước khi lưu kết quả tool vào job
Worker chạy lại và model tiếp tục yêu cầu createOrder(...)
Ứng dụng có thể tạo ORD-1002 nếu không deduplicate
```

Mỗi tool có side effect cần một operation key riêng, ví dụ `jobId:toolCallId` hoặc một business operation ID ổn định. Không chỉ dựa vào `toolCallId` do model tạo nếu tool call có thể được sinh lại ở lần generation khác. Backend cần ánh xạ lời gọi vào một operation nghiệp vụ ổn định.

Ví dụ:

```java
public OrderResult createOrderTool(CreateOrderCommand command) {
    String operationKey = command.jobId() + ":create-order";

    return orderService.createIfAbsent(
        operationKey,
        command.customerId(),
        command.items()
    );
}
```

`CreateOrderCommand` và `createIfAbsent(...)` là kiểu do ứng dụng định nghĩa. Phải kiểm tra quyền, tính hợp lệ của sản phẩm/số lượng và trạng thái đơn trước khi ghi. Không để model tự chọn operation key tùy ý hoặc tự cấp quyền cho tool.

## Lưu trạng thái từng bước của workflow

Một job dài nên lưu checkpoint sau mỗi bước có ý nghĩa. Ví dụ:

| Bước | Trạng thái lưu | Có thể chạy lại thế nào? |
|---|---|---|
| Phân loại bằng model | `classificationCallId`, output reference, status | Có thể cần gọi model mới nếu output không được lưu; lần gọi có thể phát sinh chi phí mới. |
| Retrieval | Query version, document IDs, context hash | Thường có thể chạy lại nếu dữ liệu còn nhất quán; kết quả có thể thay đổi theo index. |
| Generation | `generationCallId`, provider request ID, output reference | Không mặc định idempotent; kiểm tra attempt cũ trước khi gọi lại. |
| Validate | Validation result và rule version | Có thể chạy lại trên cùng output nếu validator không có side effect. |
| Tạo đơn/thanh toán | Operation key, transaction ID, status | Phải deduplicate hoặc tra cứu trạng thái trước khi thử lại. |
| Gửi thông báo | Notification key, provider message ID | Dùng idempotency hoặc deduplication ở tầng notification. |

Checkpoint nên lưu đủ để biết bước nào đã hoàn tất, bước nào chưa rõ kết quả và bước nào có thể chạy lại an toàn. Không dùng một trường `job.status` duy nhất để đại diện cho toàn bộ lịch sử các side effect.

## Transactional Outbox và Inbox/Deduplication

Khi ứng dụng cần ghi database rồi phát message, Transactional Outbox giúp lưu thay đổi nghiệp vụ và event trong cùng transaction database. Relay có thể phát event nhiều lần; consumer cần deduplicate.

Một mô hình consumer inbox:

```sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
```

Trong cùng transaction xử lý message:

1. Thử insert `(consumer_name, message_id)`.
2. Nếu unique conflict, message đã xử lý; không lặp side effect.
3. Nếu insert thành công, cập nhật nghiệp vụ và trạng thái job.
4. Commit transaction.
5. Chỉ ack message sau khi commit thành công.

Deduplication record và side effect nội bộ cần nằm trong cùng transaction để tránh trạng thái “đánh dấu đã xử lý” nhưng nghiệp vụ chưa được commit hoặc ngược lại. Với side effect bên ngoài transaction database, cần idempotency ở dịch vụ nhận hoặc một quy trình đối soát/compensation.

## Timeout và kết quả không xác định của thanh toán

Một ví dụ đặc biệt quan trọng là thanh toán:

1. Backend gửi yêu cầu charge đến cổng thanh toán.
2. Cổng thanh toán xử lý và trừ tiền.
3. Response bị mất trên mạng.
4. Backend nhận timeout.

Không được gửi một charge mới với key khác chỉ vì request đầu timeout. Trước tiên, tra cứu transaction theo idempotency key hoặc merchant reference nếu provider hỗ trợ. Nếu không có API tra cứu, chuyển trạng thái sang `UNKNOWN`/`RECONCILIATION_REQUIRED` và chờ đối soát hoặc xử lý thủ công theo quy trình.

Đối với các thao tác tài chính, trạng thái `UNKNOWN` có ý nghĩa khác `FAILED`. `FAILED` chỉ nên dùng khi hệ thống có bằng chứng thao tác không thành công. Timeout không đủ bằng chứng để khẳng định giao dịch thất bại.

Một state machine cho payment operation có thể gồm:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> SUCCEEDED
    PENDING --> FAILED
    PENDING --> UNKNOWN
    UNKNOWN --> SUCCEEDED: đối soát xác nhận đã charge
    UNKNOWN --> FAILED: đối soát xác nhận không charge
    UNKNOWN --> REFUND_PENDING: cần hoàn/đảo giao dịch
    REFUND_PENDING --> REFUNDED
```

Tên trạng thái tùy nghiệp vụ, nhưng cần giữ được sự khác biệt giữa kết quả xác định và kết quả chưa rõ.

## Compensation khi không thể rollback

Trong workflow phân tán, một bước đã hoàn tất ở hệ thống bên ngoài thường không thể rollback bằng transaction database của ứng dụng. Thay vào đó, có thể cần một hành động bù (compensation).

Ví dụ:

- Đã tạo đơn nhưng bước xác nhận kho thất bại: hủy đơn hoặc đánh dấu cần xử lý.
- Đã đặt chỗ nhưng thanh toán thất bại: giải phóng chỗ theo chính sách.
- Đã gửi email không thể thu hồi: gửi thông báo đính chính nếu cần.
- Đã charge tiền nhưng workflow sau đó thất bại: tạo refund operation riêng theo quy trình được phê duyệt.

Compensation không phải xóa dấu vết thao tác ban đầu. Cần lưu cả operation gốc và operation bù, liên kết chúng bằng ID, trạng thái và lý do. Hành động bù cũng có thể thất bại hoặc bị timeout nên chính nó cần idempotency và đối soát.

## Chính sách retry có kiểm soát

Trước khi retry, trả lời các câu hỏi:

1. Request đã được gửi đến provider hoặc hệ thống đích chưa?
2. Nếu đã gửi, có request ID hoặc idempotency key để tra cứu không?
3. Thao tác có side effect hay chỉ đọc/tính toán?
4. Nếu chạy lại, có thể phát sinh thêm chi phí hoặc tạo dữ liệu trùng không?
5. Có thể kiểm tra trạng thái hiện tại trước khi thực hiện lại không?
6. Có đủ deadline và ngân sách để retry không?
7. Nếu kết quả vẫn chưa rõ, có thể chuyển sang trạng thái chờ đối soát không?

Một bảng quyết định tham khảo:

| Loại thao tác | Retry tự động? | Điều kiện |
|---|---|---|
| Đọc dữ liệu nội bộ | Thường có thể | Timeout hữu hạn, dữ liệu và quyền còn hợp lệ. |
| Model generation | Có điều kiện | Phân loại lỗi, chấp nhận chi phí mới hoặc provider có idempotency/lookup phù hợp. |
| Ghi database nội bộ | Có điều kiện | Unique key, transaction và trạng thái idempotent. |
| Charge/refund | Chỉ khi có cơ chế an toàn | Cùng idempotency key hoặc đã xác minh trạng thái trước khi gửi lại. |
| Gửi email/SMS | Có điều kiện | Provider hỗ trợ dedupe hoặc hệ thống có notification operation record. |
| Tool call có side effect | Không retry mù | Kiểm tra operation key và trạng thái tool trước. |

Retry nên có số lần tối đa, exponential backoff, jitter, timeout và deadline tổng. Không dùng retry vô hạn để che một lỗi cấu hình hoặc lỗi nghiệp vụ.

## Ví dụ service điều phối có operation record

Ví dụ rút gọn cho một bước model generation:

```java
public AiResult generateOnce(UUID jobId, String prompt) {
    AiCallAttempt attempt = aiCallRepository.createStartedAttempt(
        jobId,
        "primary-provider",
        "configured-model"
    );

    try {
        ChatResponse response = chatClient.prompt()
            .user(prompt)
            .call()
            .chatResponse();

        String text = response.getResult().getOutput().getText();
        String resultRef = resultStore.save(jobId, attempt.callId(), text);

        aiCallRepository.markSucceeded(
            attempt.callId(),
            response.getMetadata().getId(),
            response.getMetadata().getUsage(),
            resultRef
        );

        return new AiResult(resultRef, text);
    } catch (RuntimeException ex) {
        if (isAmbiguousProviderOutcome(ex)) {
            aiCallRepository.markUnknown(attempt.callId(), classify(ex));
            throw new AiCallOutcomeUnknownException(attempt.callId(), ex);
        }
        aiCallRepository.markFailed(attempt.callId(), classify(ex));
        throw ex;
    }
}
```

Đây là skeleton minh họa. `createStartedAttempt`, `resultStore`, `markSucceeded`, `markUnknown`, `classify` và `isAmbiguousProviderOutcome` là abstraction của ứng dụng. Exception thực tế do Spring AI/provider ném ra có thể được bọc trong exception khác; cần phân loại theo exception chain của adapter. Nếu timeout xảy ra sau khi provider đã xử lý, trạng thái `UNKNOWN` phản ánh đúng sự không chắc chắn.

Đặc biệt, cần lưu response và metadata càng sớm càng tốt sau khi nhận được. Nếu database lưu kết quả thất bại sau khi provider trả thành công, hãy ghi nhận sự cố persistence và tránh tự động gọi model lần nữa mà chưa kiểm tra attempt trước.

## Lưu kết quả trước khi thực hiện side effect

Một workflow nên tách các giai đoạn:

```mermaid
flowchart TD
    A[Job nhận yêu cầu] --> B[Create model attempt]
    B --> C[Call ChatClient]
    C --> D{Có response?}
    D -- Timeout / không rõ --> E[Mark UNKNOWN và đối soát]
    D -- Có --> F[Lưu response và usage]
    F --> G[Validate output]
    G --> H{Hợp lệ và được phép?}
    H -- Không --> I[REVIEW / FAILED]
    H -- Có --> J[Create business operation key]
    J --> K[Thực hiện side effect idempotently]
    K --> L[Lưu operation result]
    L --> M[Hoàn tất job]
```

Không gọi tool hoặc side effect trước khi đã lưu đủ thông tin cần thiết để khôi phục. Nếu workflow cần gọi model nhiều lần, mỗi lần nên có attempt ID riêng và liên kết với job cùng bước xử lý.

## Đối soát và xử lý trạng thái UNKNOWN

Một trạng thái chưa xác định cần có quy trình giải quyết:

- Tra cứu provider bằng request ID, idempotency key hoặc merchant reference nếu có.
- So khớp operation với dữ liệu ledger hoặc hệ thống nguồn.
- Ghi lại kết quả đối soát và bằng chứng.
- Chuyển sang `SUCCEEDED`, `FAILED` hoặc trạng thái compensation phù hợp.
- Chỉ cho phép gửi lại thao tác khi đã xác minh lần trước chưa được thực hiện hoặc dùng cùng idempotency key theo semantics của provider.

Đối soát có thể chạy tự động theo lịch hoặc cần nhân viên kiểm tra. Không xóa attempt `UNKNOWN` để làm sạch trạng thái; đó là dữ liệu cần thiết để giải thích chi phí và side effect.

## Quan sát chi phí và side effect

Nên theo dõi riêng:

- Số lần gọi model trên mỗi job và mỗi bước.
- Số attempt timeout, lỗi rõ ràng và trạng thái unknown.
- Token input/output, thời lượng audio hoặc số ảnh nếu provider cung cấp.
- Chi phí ước tính trên từng provider/model.
- Tỷ lệ model call bị lặp do retry.
- Số business operation bị deduplicate.
- Số giao dịch ở trạng thái `UNKNOWN` và tuổi của chúng.
- Số lần compensation và tỷ lệ thành công.
- Số message trùng bị inbox loại bỏ.

Gắn `jobId`, `callId`, `operationKey`, provider request ID và trace ID để truy vết. Không log API key, dữ liệu thanh toán, prompt nhạy cảm hoặc toàn bộ payload mặc định.

Đặt cảnh báo khi:

- Số model call trên một job vượt ngưỡng dự kiến.
- Chi phí theo tenant tăng bất thường.
- Nhiều operation ở `UNKNOWN` kéo dài.
- Số side effect bị deduplicate tăng đột ngột.
- Retry rate hoặc provider timeout tăng.
- Compensation thất bại hoặc chưa được xử lý.

## Kiểm thử retry và idempotency

Unit test cần mô phỏng các trường hợp không chỉ có lỗi đơn giản:

1. Provider timeout trước khi request được gửi.
2. Provider xử lý xong nhưng response bị mất.
3. Provider trả lỗi rõ ràng và được phân loại là retryable.
4. Provider trả lỗi xác thực hoặc input sai và không retry.
5. Cùng model call attempt được xử lý lại do worker restart.
6. Cùng idempotency key và payload trả kết quả đã lưu.
7. Cùng idempotency key nhưng payload khác bị từ chối.
8. Hai worker đồng thời thực hiện cùng operation key; chỉ một side effect thành công.
9. Message broker giao lại message đã xử lý; inbox loại bỏ lần trùng.
10. Side effect thành công nhưng job chưa kịp cập nhật; lần chạy lại tra cứu kết quả cũ.
11. Timeout thanh toán tạo `UNKNOWN`, không tự charge bằng key mới.
12. Compensation được tạo và thực hiện idempotently.
13. Model trả tool call giống nhau qua hai lần generation; backend không tạo hai đơn.
14. Model call được retry có ghi nhận thêm attempt và usage/chi phí dự kiến.

Integration test nên dùng provider giả hoặc HTTP stub để điều khiển chính xác thời điểm timeout, response bị mất và request được xử lý. Không nên phụ thuộc vào việc gây lỗi mạng ngẫu nhiên để kiểm tra idempotency.

Với provider thật, chạy test có giới hạn quota và dữ liệu không nhạy cảm. Xác minh semantics idempotency từ tài liệu provider; không suy ra chỉ vì request có cùng body.

## Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Hóa đơn hoặc đơn hàng bị tạo trùng | Worker chạy lại sau side effect nhưng không có operation key. | Dùng unique key và transaction idempotent. |
| Chi phí AI cao hơn số câu trả lời lưu | Retry sau timeout trong khi provider đã xử lý. | Ghi attempt, phân loại `UNKNOWN`, tra cứu nếu hỗ trợ và hạn chế retry mù. |
| Hai worker cùng thực hiện một thao tác | Claim/deduplication không atomic. | Unique constraint, conditional update hoặc inbox. |
| Thanh toán bị charge hai lần | Retry bằng key mới sau timeout. | Dùng cùng idempotency key và đối soát transaction. |
| Email gửi hai lần | Worker retry sau khi provider đã nhận email. | Dùng notification key hoặc kiểm tra message ID. |
| Retry toàn workflow làm lặp tool | Không lưu checkpoint và operation status. | Tách step, lưu kết quả và kiểm tra trạng thái tool. |
| Không biết request đã thành công hay chưa | Timeout bị gán thành `FAILED` ngay. | Dùng trạng thái `UNKNOWN` và quy trình reconciliation. |
| Compensation lặp hoặc thất bại | Compensation không có idempotency riêng. | Tạo operation key và audit cho hành động bù. |

## Checklist trước khi bật retry

- [ ] Xác định chính xác thao tác nào sẽ được thực hiện lại.
- [ ] Phân biệt lỗi chắc chắn thất bại với kết quả không xác định.
- [ ] Biết model/provider có hỗ trợ idempotency hoặc tra cứu request hay không.
- [ ] Ghi attempt ID, provider request ID, model và usage.
- [ ] Không tạo idempotency key mới cho cùng một ý định retry.
- [ ] Side effect có operation key và unique constraint/deduplication.
- [ ] Worker claim job atomic và chịu được message trùng.
- [ ] Lưu checkpoint và kết quả trước khi chuyển sang side effect tiếp theo.
- [ ] Có trạng thái `UNKNOWN` và quy trình đối soát.
- [ ] Retry có giới hạn, backoff, jitter, timeout và deadline tổng.
- [ ] Tool call không tự cấp quyền và không lặp side effect.
- [ ] Compensation có trạng thái, idempotency và audit riêng.
- [ ] Có test cho response bị mất, worker restart và hai worker chạy đồng thời.

## Ghi nhớ

- Retry model call có thể phát sinh thêm chi phí; timeout không chứng minh provider chưa xử lý request.
- Retry một request khác retry toàn workflow; retry workflow có thể lặp cả tool và side effect.
- `ChatClient`/`ChatModel` không tự bảo đảm idempotency end-to-end cho mọi provider.
- Dùng idempotency key ổn định cho một ý định nghiệp vụ, gắn với tenant, operation và payload hash.
- Dịch vụ nhận phải thực sự hỗ trợ idempotency; một header tự đặt không tạo ra bảo đảm nếu phía nhận bỏ qua nó.
- Lưu model call attempt, request ID, usage và trạng thái; dùng `UNKNOWN` khi kết quả không thể xác định.
- Tách model generation khỏi authorization và thực thi side effect; tool call chỉ là đề xuất của model.
- Dùng outbox/inbox, atomic claim, checkpoint và unique constraint để chịu được message trùng.
- Thanh toán và các side effect quan trọng cần tra cứu/đối soát trước khi gửi lại; compensation cũng phải idempotent.
