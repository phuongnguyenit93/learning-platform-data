# Phân biệt báo lỗi đúng với che giấu lỗi ngoài chủ đích

Khi một thao tác thất bại, hệ thống cần làm rõ điều gì đã xảy ra, phần công việc nào đã hoàn tất, phần nào chưa hoàn tất và ai chịu trách nhiệm xử lý tiếp. Một lỗi được báo đúng giúp caller quyết định sửa dữ liệu, thử lại, yêu cầu quyền hoặc chuyển sự cố cho người vận hành. Ngược lại, nếu code bắt exception rồi bỏ qua, trả về giá trị mặc định hoặc biến lỗi thành thành công giả, hệ thống có thể tiếp tục với trạng thái sai mà không ai nhận ra.

Không phải mọi exception đều phải truyền thẳng tới người dùng. Một tầng có thể xử lý lỗi nếu nó hiểu lỗi đó, có cách phục hồi hợp lệ và có thể chứng minh kết quả sau phục hồi. Ví dụ, repository có thể chuyển lỗi kết nối thành lỗi hạ tầng có ngữ cảnh; API boundary có thể ánh xạ lỗi validation thành response 400; worker có thể retry một lỗi tạm thời theo chính sách. Điểm quan trọng là lỗi phải được xử lý có chủ đích, giữ lại nguyên nhân cần thiết và vẫn có thể quan sát được.

Bài học này hướng dẫn phân biệt xử lý lỗi đúng với che giấu lỗi ngoài chủ đích. Trọng tâm là xác định loại lỗi, quyền sở hữu việc xử lý, ranh giới catch, cách giữ nguyên cause, fallback/retry, xử lý bất đồng bộ, cleanup, logging và cách thiết kế test chứng minh lỗi không bị nuốt mất.

Sau bài học, người học có thể:

- Phân biệt báo lỗi, xử lý lỗi, chuyển tiếp lỗi và che giấu lỗi.
- Phân loại lỗi theo khả năng phục hồi và trách nhiệm xử lý.
- Xác định tầng nào nên bắt exception và tầng nào nên để lỗi lan truyền.
- Nhận diện các mẫu nuốt lỗi như catch rỗng, trả về mặc định hoặc chỉ log rồi tiếp tục.
- Bọc exception mà vẫn bảo toàn nguyên nhân và ngữ cảnh.
- Thiết kế fallback, retry và cancellation mà không biến thất bại thành thành công giả.
- Kiểm tra lỗi đồng bộ, Promise/async, cleanup và lỗi phát sinh trong quá trình phục hồi.
- Thiết kế test xác minh error contract, side effect, log/trace và dữ liệu không bị sai lệch.

## 1. Phân biệt báo lỗi và xử lý lỗi

Các khái niệm sau thường bị dùng lẫn lộn:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Phát sinh lỗi (raise/throw) | Một thao tác không thể tiếp tục theo đường thành công và tạo tín hiệu lỗi | Hàm ném `PaymentDeclinedError` |
| Lan truyền lỗi (propagation) | Lỗi được chuyển lên caller để tầng có đủ ngữ cảnh quyết định | Repository không xử lý được DB error nên chuyển lên service |
| Xử lý lỗi (handling) | Tầng có trách nhiệm thực hiện hành động hợp lệ khi lỗi xảy ra | API chuyển `ValidationError` thành response 400 |
| Báo lỗi (reporting) | Truyền thông tin lỗi tới caller, log, metric, trace hoặc kênh vận hành phù hợp | Ghi error code và correlation ID |
| Phục hồi (recovery) | Thực hiện hành động để hệ thống tiếp tục ở trạng thái hợp lệ | Retry request idempotent hoặc rollback transaction |
| Che giấu lỗi (suppression) | Loại bỏ hoặc làm sai lệch tín hiệu lỗi khiến caller/hệ thống quan sát không đúng thất bại | Catch exception rồi trả `true` |

Một lỗi có thể được xử lý ở một tầng và được báo ở tầng khác. Ví dụ, service xử lý rollback nhưng vẫn ném lỗi nghiệp vụ lên API boundary; API boundary ánh xạ lỗi thành response có cấu trúc; telemetry ghi nhận lỗi với request ID. Đây là xử lý có chủ đích, không phải che giấu.

### 1.1. Xử lý đúng không có nghĩa là luôn rethrow

Nếu tầng hiện tại có đủ thông tin để khôi phục và xác minh kết quả, nó có thể xử lý lỗi thay vì truyền tiếp. Ví dụ:

- Cache không khả dụng, nhưng có thể đọc nguồn dữ liệu chính và trả kết quả đúng theo chính sách.
- Một lỗi kết nối tạm thời được retry trong giới hạn và lần retry thành công.
- Một trường tùy chọn không tồn tại được thay bằng default đã quy định.
- Một lỗi validation được chuyển thành danh sách lỗi đầu vào có cấu trúc.

Trong các trường hợp này, hành vi phục hồi phải nằm trong hợp đồng và không được làm mất lỗi quan trọng. Nếu fallback cũng thất bại, lỗi cần được báo rõ.

### 1.2. Khi nào việc bỏ qua lỗi là che giấu?

Việc bỏ qua exception là đáng ngờ khi:

- Caller nhận kết quả thành công dù thao tác chính chưa hoàn tất.
- Giá trị mặc định không được hợp đồng định nghĩa nhưng được trả như dữ liệu thật.
- Dữ liệu chỉ được ghi một phần nhưng response báo hoàn tất.
- Lỗi bị log ở mức thấp hoặc không có ngữ cảnh, khiến không thể phát hiện.
- Lỗi bị thay bằng một exception chung mà không giữ cause.
- Retry hoặc fallback thất bại nhưng code vẫn tiếp tục.
- Một lỗi lập trình nghiêm trọng bị coi như lỗi đầu vào thông thường.

## 2. Phân loại lỗi trước khi quyết định xử lý

Không nên dùng cùng một chiến lược cho mọi exception. Cần phân loại theo nguồn gốc, khả năng phục hồi, tác động và tầng sở hữu.

| Nhóm lỗi | Ví dụ | Xử lý thường phù hợp |
|---|---|---|
| Validation/input | Thiếu trường bắt buộc, sai định dạng, ngoài miền | Trả lỗi có cấu trúc; không retry tự động |
| Business/domain | Không đủ tồn kho, trạng thái không cho phép, thanh toán bị từ chối | Trả kết quả nghiệp vụ rõ; không xem là lỗi hạ tầng |
| Authentication/authorization | Token hết hạn, không có quyền | Từ chối theo security contract; không tiết lộ dữ liệu |
| Transient infrastructure | Timeout, kết nối tạm thời mất, rate limit có thể phục hồi | Retry có giới hạn nếu thao tác an toàn; nếu không thì báo lỗi |
| Permanent infrastructure/configuration | Sai credential, endpoint sai, schema không tương thích | Báo lỗi vận hành; không retry vô hạn |
| Data/integrity | Vi phạm unique key, foreign key, dữ liệu mâu thuẫn | Ánh xạ theo nguyên nhân; bảo vệ transaction và điều tra |
| Concurrency/conflict | Optimistic lock conflict, deadlock victim | Có thể retry toàn bộ thao tác nếu an toàn và có giới hạn |
| Programming/defect | Null dereference ngoài dự kiến, invariant bị phá | Không biến thành lỗi nghiệp vụ chung; báo đủ để sửa lỗi |
| Cancellation/deadline | Caller hủy, request hết hạn | Dừng công việc và cleanup; không tiếp tục tác động ngoài ý muốn |

### 2.1. Lỗi nghiệp vụ không nhất thiết là exception bất ngờ

Một số hệ thống biểu diễn lỗi nghiệp vụ bằng response hoặc kiểu kết quả thay vì exception. Ví dụ thanh toán bị từ chối là một kết quả nghiệp vụ có thể dự đoán. Dù dùng exception hay `Result`, test vẫn phải xác minh caller nhận được trạng thái rõ ràng và không bị hiểu nhầm là thanh toán thành công.

### 2.2. Lỗi tạm thời và lỗi lâu dài

Một lỗi chỉ nên được retry khi có cơ sở cho rằng lần thử sau có thể thành công và việc thử lại an toàn. Timeout mạng có thể tạm thời; credential sai thường không tự sửa được sau vài mili giây. Retry lỗi cấu hình vô hạn chỉ tạo tải và che giấu nguyên nhân.

### 2.3. Không phân loại chỉ theo tên exception

Một `DatabaseException` có thể đại diện cho timeout tạm thời, vi phạm constraint hoặc lỗi cấu hình. Cần đọc mã lỗi, cause, operation và ngữ cảnh. Không nên coi mọi exception từ một thư viện là cùng một loại.

## 3. Ai chịu trách nhiệm xử lý lỗi?

Một lỗi nên được xử lý ở tầng hiểu đủ ngữ cảnh để đưa ra quyết định có ý nghĩa. Tầng thấp thường nên cung cấp thông tin kỹ thuật và giữ nguyên cause; tầng cao hơn có thể hiểu tác động nghiệp vụ và quyết định response hoặc recovery.

### 3.1. Ví dụ phân chia trách nhiệm

```mermaid
flowchart TD
    A[Database driver] -->|DB exception + cause| B[Repository]
    B -->|DataAccessError + cause| C[Domain service]
    C -->|Domain result/error| D[API boundary]
    D -->|HTTP status + safe error body| E[Client]
    B --> F[Structured logs / traces]
    C --> F
    D --> F
```

Sơ đồ minh họa một cách phân lớp. Hệ thống thực tế có thể tổ chức khác, nhưng cần xác định rõ tầng nào:

- Có thể phục hồi lỗi.
- Có thể ánh xạ lỗi sang khái niệm nghiệp vụ.
- Có thể quyết định response cho client.
- Có trách nhiệm ghi log/metric/trace.
- Có trách nhiệm cleanup hoặc rollback.

### 3.2. Repository không nên giả vờ đọc thành công

Nếu truy vấn DB thất bại do timeout, repository không nên trả danh sách rỗng như thể không có bản ghi, trừ khi hợp đồng cố ý định nghĩa nguồn dữ liệu đó là tùy chọn và fallback được xác minh. `[]` và “không thể đọc dữ liệu” là hai trạng thái khác nhau.

### 3.3. Service không nên biến mọi lỗi thành lỗi nghiệp vụ chung

Nếu service bắt mọi exception rồi ném `OrderRejectedError`, caller không thể phân biệt đơn bị từ chối vì quy tắc nghiệp vụ với database không khả dụng. Cần giữ loại lỗi và cause hoặc ánh xạ có chủ đích sang mã lỗi đủ chi tiết.

### 3.4. API boundary không nên trả chi tiết nội bộ

API boundary có thể chuyển lỗi nội bộ thành response 500 an toàn, nhưng log nội bộ vẫn cần giữ stack trace/cause và correlation ID theo chính sách. Không đưa stack trace, SQL, token hoặc dữ liệu nhạy cảm vào response công khai.

## 4. Catch hẹp và catch rộng

`catch` tạo ra một ranh giới nơi code có thể xử lý, chuyển đổi hoặc ghi nhận lỗi. Phạm vi catch càng rộng thì càng dễ vô tình bắt nhầm lỗi không thuộc trách nhiệm của tầng đó.

### 4.1. Ưu tiên bắt loại lỗi cụ thể

Ví dụ pseudocode:

```java
try {
    paymentGateway.charge(command);
} catch (PaymentDeclinedException ex) {
    return PaymentResult.declined(ex.reason());
} catch (TransientGatewayException ex) {
    throw new PaymentUnavailableException("Payment provider unavailable", ex);
}
```

Lỗi từ chối thanh toán được chuyển thành kết quả nghiệp vụ; lỗi hạ tầng tạm thời được giữ cause và báo lên tầng có chính sách retry hoặc response.

### 4.2. Rủi ro của catch rộng

```java
try {
    createOrder(command);
} catch (Exception ex) {
    return OrderResult.failed();
}
```

Đoạn code này có thể bắt cả lỗi validation, lỗi database, lỗi lập trình, lỗi serialization hoặc lỗi từ một thư viện không liên quan. Caller chỉ nhận một kết quả chung và có thể không biết thao tác thất bại vì lý do gì.

Catch rộng chỉ phù hợp ở ranh giới thật sự cần bảo vệ, ví dụ top-level worker loop hoặc API boundary. Ngay cả ở đó, cần:

- Ghi nhận lỗi với ngữ cảnh và mức độ phù hợp.
- Ánh xạ sang kết quả an toàn nhưng không tuyên bố thao tác thành công.
- Bảo đảm cleanup.
- Không bắt các tín hiệu điều khiển như cancellation rồi tiếp tục bình thường.
- Giữ cause và phân loại để vận hành có thể điều tra.

### 4.3. Catch rỗng

```javascript
try {
  await repository.save(order);
} catch (error) {
  // ignored
}
```

Catch rỗng thường là dấu hiệu mạnh của lỗi bị nuốt. Nếu thao tác save là bắt buộc, code sau đó có thể gửi email hoặc trả response thành công dù dữ liệu chưa được lưu.

Nếu thực sự có thể bỏ qua lỗi, cần thể hiện rõ lý do trong code, xác định loại lỗi được phép bỏ qua và có test cho thấy hành vi đó là hợp đồng. Không dùng comment chung chung như `ignore error` để thay cho quyết định thiết kế.

## 5. Những mẫu che giấu lỗi thường gặp

### 5.1. Catch rồi trả về giá trị mặc định

```python
def load_balance(account_id):
    try:
        return repository.read_balance(account_id)
    except Exception:
        return 0
```

Nếu số dư thật là 500.000 nhưng database timeout, caller nhận 0 và có thể đưa ra quyết định sai như từ chối thanh toán hoặc hiển thị tài khoản không có tiền. Giá trị mặc định chỉ hợp lệ khi hợp đồng nói rõ đó là fallback cho đúng loại lỗi.

### 5.2. Catch rồi trả thành công

```javascript
try {
  await sendConfirmation(order);
} catch (error) {
  return { success: true };
}
```

Nếu gửi xác nhận là điều kiện bắt buộc để operation hoàn tất, trả `success: true` là sai. Nếu email chỉ là tác động phụ có thể retry sau commit, kết quả nghiệp vụ có thể thành công nhưng hệ thống phải ghi nhận email đang chờ gửi, thay vì giả vờ đã gửi.

### 5.3. Chỉ log rồi tiếp tục

```javascript
try {
  await reserveInventory(order);
} catch (error) {
  logger.warn("reserve failed");
}

await markOrderConfirmed(order.id);
```

Nếu reservation là điều kiện bắt buộc, tiếp tục xác nhận đơn sẽ tạo trạng thái mâu thuẫn. Logging không thay thế việc xử lý lỗi. Sau khi log, code vẫn phải dừng, rollback, chuyển trạng thái lỗi hoặc thực hiện fallback được định nghĩa.

### 5.4. Chuyển lỗi thành `null`, `false` hoặc danh sách rỗng

Các giá trị này thường có nghĩa nghiệp vụ riêng:

- `null`: không có giá trị hoặc không tìm thấy.
- `false`: điều kiện không thỏa.
- `[]`: không có phần tử.

Nếu dùng chúng để biểu diễn “không đọc được do lỗi”, caller không thể phân biệt dữ liệu rỗng thật với thao tác thất bại. Dùng kiểu kết quả có phân biệt success/error hoặc ném lỗi phù hợp.

### 5.5. Bắt rồi không rethrow sau khi ghi log

```java
try {
    repository.save(entity);
} catch (DataAccessException ex) {
    logger.error("save failed", ex);
}
```

Log có stack trace nhưng caller vẫn có thể tiếp tục như thể save thành công. Nếu tầng hiện tại không xử lý được, hãy để lỗi lan truyền hoặc ném lỗi mới có cause. Tránh log rồi rethrow ở mọi tầng vì có thể tạo log trùng; chọn tầng sở hữu việc báo lỗi chính.

## 6. Bảo toàn nguyên nhân khi bọc exception

Đôi khi tầng thấp có loại lỗi kỹ thuật mà tầng cao không nên phụ thuộc trực tiếp. Có thể bọc lỗi bằng exception phù hợp với abstraction hiện tại, nhưng cần giữ cause.

### 6.1. Bọc lỗi có cause

```java
try {
    database.execute(query);
} catch (SQLException ex) {
    throw new OrderStoreUnavailableException(
        "Cannot persist order " + orderId,
        ex
    );
}
```

Exception mới cung cấp ngữ cảnh ở tầng order; cause vẫn giữ lỗi SQL gốc để chẩn đoán.

### 6.2. Bọc lỗi nhưng làm mất cause

```java
catch (SQLException ex) {
    throw new RuntimeException("Order save failed");
}
```

Đoạn code này làm mất nguyên nhân gốc. Log chỉ còn message chung, khó phân biệt timeout, constraint violation hoặc lỗi kết nối.

### 6.3. Giữ loại lỗi và ngữ cảnh

Khi chuyển đổi exception, nên bảo toàn:

- Cause/inner exception.
- Error code hoặc category có ý nghĩa.
- Operation đang thực hiện.
- Resource ID hoặc business key cần thiết, nếu không nhạy cảm.
- Retryability hoặc trạng thái tạm thời khi có thể xác định.
- Correlation/trace ID ở lớp quan sát.

Không nhét toàn bộ request body, token, password hoặc dữ liệu cá nhân vào exception message. Ngữ cảnh phải đủ điều tra nhưng không tạo rò rỉ dữ liệu.

### 6.4. Tránh chuyển đổi làm sai semantics

Không biến `PaymentDeclinedException` thành `PaymentUnavailableException`; lỗi nghiệp vụ và lỗi hạ tầng có hành vi retry khác nhau. Tương tự, không chuyển lỗi authorization thành lỗi “not found” nếu hợp đồng bảo mật không yêu cầu che giấu sự tồn tại tài nguyên.

## 7. Fallback có chủ đích

Fallback là phương án thay thế khi nguồn hoặc thao tác chính không khả dụng. Fallback chỉ đúng khi nó được quy định và không làm giảm tính đúng đắn vượt mức cho phép.

### 7.1. Ví dụ fallback hợp lệ

- Cache không khả dụng, đọc nguồn chính nếu nguồn chính hoạt động.
- Dịch vụ đề xuất không khả dụng, trả danh sách phổ biến đã được phê duyệt nếu sản phẩm cho phép.
- Dịch vụ avatar lỗi, hiển thị ảnh mặc định vì avatar là dữ liệu tùy chọn.
- Một feature phụ không khả dụng, tiếp tục luồng chính và ghi trạng thái feature phụ chưa hoàn tất.

### 7.2. Ví dụ fallback nguy hiểm

- Không đọc được số dư thì trả 0 và tiếp tục thanh toán.
- Không kiểm tra được quyền thì mặc định cho phép.
- Không lấy được giá thì dùng giá do client gửi.
- Không giữ được tồn kho thì vẫn xác nhận đơn.
- Không ghi audit thì bỏ qua trong khi audit là yêu cầu bắt buộc.

### 7.3. Mô tả fallback trong hợp đồng

Một fallback cần xác định:

1. Loại lỗi nào kích hoạt fallback.
2. Dữ liệu thay thế đến từ đâu.
3. Dữ liệu thay thế có thể cũ hoặc thiếu chính xác đến mức nào.
4. Caller có được thông báo về fallback không.
5. Có metric/log/trace để theo dõi không.
6. Fallback có giới hạn thời gian hoặc số lần không.
7. Khi fallback thất bại thì kết quả cuối là gì.

Nếu không xác định các điểm này, fallback dễ biến thành đường che giấu lỗi.

## 8. Retry và phân biệt lỗi có thể thử lại

Retry có thể phục hồi lỗi tạm thời, nhưng retry sai loại lỗi hoặc retry thao tác không idempotent có thể làm tình hình tệ hơn.

### 8.1. Điều kiện retry an toàn

- Lỗi được phân loại là tạm thời hoặc retryable.
- Operation có tính idempotent hoặc có idempotency key/khả năng deduplicate.
- Transaction lần trước đã rollback hoặc kết quả không rõ được giải quyết bằng tra cứu an toàn.
- Có giới hạn số lần và deadline tổng.
- Có backoff, có thể thêm jitter.
- Mọi lần thử đều có thể truy vết.

### 8.2. Không retry lỗi vĩnh viễn

Ví dụ thường không nên retry tự động:

- Request sai schema.
- Không có quyền.
- Thanh toán bị từ chối vì không đủ tiền.
- Credential sai hoặc hết hạn nếu không có cơ chế refresh.
- Vi phạm invariant do dữ liệu không hợp lệ.

Retry chỉ làm tăng tải hoặc lặp lại cùng thất bại.

### 8.3. Retry thất bại phải được báo rõ

Nếu retry hết giới hạn mà vẫn thất bại, caller phải nhận lỗi cuối cùng phù hợp. Không trả thành công giả hoặc dùng dữ liệu mặc định. Cần giữ thông tin số lần thử, lỗi cuối và cause quan trọng.

### 8.4. Không retry mù khi commit không rõ kết quả

Nếu request có thể đã commit nhưng response bị mất, retry một thao tác tạo payment có thể thu tiền hai lần. Cần idempotency key hoặc tra cứu trạng thái theo business key trước khi gửi lại.

## 9. Xử lý exception trong mã bất đồng bộ

Lỗi bất đồng bộ thường bị nuốt dễ hơn vì exception xảy ra sau khi hàm hiện tại đã trả về hoặc Promise/Future không được await.

### 9.1. Promise không được await hoặc return

```javascript
async function createOrder(command) {
  notifyWarehouse(command); // Promise bị bỏ quên
  return repository.save(command);
}
```

Nếu `notifyWarehouse` reject, caller có thể không quan sát được lỗi; tùy runtime, nó có thể trở thành unhandled rejection. Nếu notification là bắt buộc, cần await và xử lý theo hợp đồng. Nếu là tác động phụ sau commit, cần cơ chế bền vững như outbox hoặc worker.

### 9.2. Bắt lỗi trong async callback

```javascript
items.forEach(async item => {
  await processItem(item);
});
```

`forEach` không chờ các Promise hoàn tất. Exception trong callback không tự động được truyền về hàm chứa. Dùng `Promise.all`, vòng lặp `for...of` hoặc cơ chế điều phối phù hợp với semantics batch.

### 9.3. Promise chain bị nuốt lỗi

```javascript
return saveOrder(order)
  .catch(error => {
    logger.error(error);
  });
```

Handler `.catch()` trả về bình thường, nên Promise cuối có thể resolve thành công với `undefined`. Nếu không phục hồi, cần throw lại hoặc trả một kiểu kết quả lỗi rõ ràng.

### 9.4. Background worker

Worker cần có ranh giới xử lý từng message:

- Thành công: ack message sau khi xử lý bền vững.
- Lỗi retryable: không ack hoặc đưa vào retry theo cơ chế broker.
- Lỗi không retryable: chuyển dead-letter hoặc trạng thái lỗi có thể điều tra.
- Lỗi bất ngờ: log/trace, bảo đảm không ack nhầm và tránh crash loop không kiểm soát.

Không bắt mọi lỗi rồi ack message chỉ để worker không bị dừng; cách đó có thể làm mất công việc vĩnh viễn.

## 10. Cancellation và timeout không phải lỗi thông thường

Cancellation là tín hiệu yêu cầu dừng công việc. Timeout là việc vượt quá giới hạn thời gian. Một số runtime biểu diễn chúng bằng exception hoặc cancellation token.

### 10.1. Không nuốt cancellation

Nếu code bắt mọi exception rồi tiếp tục, nó có thể bỏ qua tín hiệu caller đã hủy request. Hệ thống tiếp tục gọi downstream hoặc ghi dữ liệu sau khi không còn ai chờ kết quả.

Khi nhận cancellation:

- Dừng công việc có thể dừng an toàn.
- Hủy hoặc truyền cancellation tới lời gọi con.
- Cleanup resource và transaction.
- Không bắt đầu tác động phụ mới không cần thiết.
- Giữ semantics cancellation của framework.

### 10.2. Timeout ở các tầng khác nhau

Client timeout, HTTP server timeout, query timeout, lock wait timeout và downstream timeout có thể có nguyên nhân và trạng thái khác nhau. Không ánh xạ tất cả thành một lỗi chung nếu caller cần quyết định retry khác nhau.

### 10.3. Test cancellation

- Hủy trước khi thao tác bắt đầu.
- Hủy khi đang chờ dependency.
- Hủy sau khi một phần công việc đã thực hiện.
- Xác minh cleanup và rollback theo transaction boundary.
- Xác minh không có tác động tiếp tục ngoài ý muốn.
- Xác minh caller nhận trạng thái cancellation hoặc timeout đúng hợp đồng.

## 11. Cleanup và lỗi phát sinh trong quá trình cleanup

`finally`, `defer`, `using`, context manager hoặc try-with-resources giúp giải phóng tài nguyên dù thao tác chính thành công hay thất bại. Tuy nhiên, cleanup cũng có thể phát sinh lỗi.

### 11.1. Cleanup không được che lỗi chính

Giả sử thao tác ghi dữ liệu phát sinh `SaveError`, sau đó đóng stream phát sinh `CloseError`. Nếu lỗi cleanup ghi đè lỗi chính, người điều tra có thể chỉ thấy `CloseError` và mất nguyên nhân thao tác ghi thất bại.

Một số ngôn ngữ/framework hỗ trợ suppressed exception để giữ lỗi phụ bên cạnh lỗi chính. Cần hiểu semantics cụ thể.

### 11.2. Thứ tự ưu tiên

- Nếu thao tác chính thất bại và cleanup cũng thất bại, giữ lỗi chính và đính kèm lỗi cleanup như suppressed/cause phụ khi có thể.
- Nếu thao tác chính thành công nhưng cleanup thất bại, quyết định xem cleanup là bắt buộc hay chỉ cảnh báo theo hợp đồng.
- Không bỏ qua lỗi cleanup của resource quan trọng như transaction/connection nếu điều đó có thể làm nhiễm pool hoặc để lại lock.

### 11.3. Ví dụ Java try-with-resources

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        repository.save(connection, order);
        connection.commit();
    } catch (Exception primary) {
        try {
            connection.rollback();
        } catch (Exception rollbackError) {
            primary.addSuppressed(rollbackError);
        }
        throw primary;
    }
}
```

Ví dụ này minh họa việc giữ lỗi chính và ghi nhận lỗi rollback. Code production cần điều chỉnh loại exception, transaction framework và cách trả connection theo thư viện đang dùng.

## 12. Báo lỗi có cấu trúc và quan sát được

Một lỗi được báo đúng cần đủ thông tin để người nhận hiểu loại lỗi và quyết định hành động, nhưng không được lộ dữ liệu nhạy cảm.

### 12.1. Error response có cấu trúc

Ví dụ response lỗi validation:

```json
{
  "code": "ORDER_VALIDATION_FAILED",
  "message": "Order request is invalid",
  "details": [
    {
      "field": "items[0].quantity",
      "reason": "must be between 1 and 10"
    }
  ],
  "correlationId": "req-test-1001"
}
```

Response công khai chỉ chứa thông tin phù hợp với client. Không đưa stack trace, câu SQL, credential, token hoặc dữ liệu cá nhân không cần thiết.

### 12.2. Structured log

Log nội bộ có thể ghi:

- Error category/code.
- Operation và component.
- Resource ID hoặc business key đã được phép ghi.
- Request/correlation/trace ID.
- Retry attempt và retryability.
- Exception type, cause chain và stack trace theo chính sách.
- Transaction/workflow state nếu liên quan.

Không ghi bí mật, access token, password, payment credential hoặc toàn bộ payload nhạy cảm. Cần mask hoặc loại bỏ trường nhạy cảm.

### 12.3. Log một lần ở tầng sở hữu

Nếu mỗi tầng đều log cùng exception rồi rethrow, một lỗi có thể tạo nhiều bản log giống nhau. Điều này gây nhiễu và làm khó đếm incident. Nên quyết định:

- Tầng thấp thêm ngữ cảnh kỹ thuật và giữ cause.
- Tầng có thể phục hồi ghi nhận retry/fallback.
- Tầng cuối cùng xử lý hoặc kết thúc request ghi lỗi chính thức.

Có thể ghi log ở nhiều tầng nếu mỗi log bổ sung một sự kiện khác nhau, nhưng tránh lặp nguyên stack trace không có giá trị mới.

### 12.4. Metric và trace

Metric có thể theo dõi số lỗi theo category, tỷ lệ retry, fallback, dead-letter, timeout và recovery. Trace giúp nối request với downstream call và worker. Một lỗi chỉ có log message rời rạc mà không có correlation ID có thể rất khó truy vết trong hệ thống phân tán.

## 13. Error contract và ánh xạ lỗi

Error contract mô tả cách operation biểu diễn các loại thất bại. Nó giúp client phân biệt lỗi có thể sửa, lỗi có thể retry và lỗi cần hỗ trợ.

### 13.1. Thành phần của error contract

- Status hoặc result category.
- Error code ổn định.
- Message an toàn và có thể hiểu.
- Field-level details nếu phù hợp.
- Retryability hoặc hướng dẫn hành động khi có cam kết.
- Correlation/request ID.
- Quy tắc về side effect và trạng thái sau lỗi.

### 13.2. Không để một mã lỗi đại diện cho mọi nguyên nhân

Nếu `ORDER_FAILED` được dùng cho validation, authorization, database timeout và lỗi lập trình, client không thể hành động đúng. Nên có category hoặc code phân biệt đủ để caller chọn hành vi, nhưng không phơi bày chi tiết nội bộ.

### 13.3. Không để response lộ thông tin nội bộ

Ví dụ lỗi SQL không nên trả nguyên câu truy vấn hoặc tên host database. Có thể trả `SERVICE_UNAVAILABLE` cùng correlation ID, trong khi log nội bộ giữ cause và stack trace được kiểm soát.

## 14. Thiết kế test để phát hiện lỗi bị nuốt

Test cần tạo lỗi tại dependency hoặc bước cụ thể rồi xác minh lỗi được xử lý theo đúng hợp đồng. Không chỉ kiểm tra rằng code không crash.

### 14.1. Các câu hỏi cho từng test

- Lỗi nào được tạo ra?
- Tầng nào nhận lỗi đầu tiên?
- Tầng nào có trách nhiệm xử lý?
- Caller cuối cùng quan sát được điều gì?
- Có lỗi nào bị đổi thành success, null, false hoặc empty result không?
- Có side effect nào xảy ra sau khi lỗi bắt buộc phải dừng không?
- Cause, error code và correlation ID có được giữ không?
- Có retry/fallback không; giới hạn và kết quả cuối là gì?

### 14.2. Test catch rỗng hoặc catch rộng

Inject lỗi vào repository khi tạo đơn:

- Repository ném lỗi xác định.
- Service/API không được trả response tạo đơn thành công.
- Không có order hoặc order item dở dang.
- Error response có code phù hợp.
- Log/trace chứa request ID và category theo hợp đồng.
- Lỗi không bị biến thành danh sách rỗng hoặc tổng tiền bằng 0.

### 14.3. Test cause preservation

- Dependency ném lỗi gốc có mã hoặc message nhận diện được.
- Tầng adapter bọc lỗi bằng exception phù hợp.
- Test kiểm tra cause chain vẫn chứa lỗi gốc.
- Error category mới phản ánh đúng bản chất, không đổi lỗi nghiệp vụ thành lỗi hạ tầng hoặc ngược lại.

### 14.4. Test fallback

- Tiêm đúng loại lỗi được phép kích hoạt fallback.
- Xác minh fallback được gọi và kết quả đáp ứng hợp đồng.
- Tiêm lỗi không thuộc phạm vi fallback và xác minh nó không bị bỏ qua.
- Tiêm lỗi vào chính fallback và xác minh lỗi cuối được báo rõ.

### 14.5. Test retry

- Lần đầu lỗi tạm thời, lần sau thành công: xác minh số lần gọi và kết quả.
- Tất cả lần thử đều lỗi: xác minh caller nhận lỗi cuối.
- Lỗi permanent: xác minh không retry.
- Hết deadline: xác minh dừng và cleanup.
- Request không idempotent: xác minh không retry mù hoặc không tạo side effect trùng.

## 15. Bảng quyết định cho xử lý lỗi

Ví dụ thao tác gửi email sau khi đơn được commit:

| Điều kiện | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| Email là tác động bắt buộc để hoàn tất request? | Có | Không | Không | Không |
| Lỗi là transient? | Có | Có | Không | Có |
| Có outbox/retry bền vững? | Không | Có | Có | Không |
| Hành động | Báo thất bại theo contract; không giả thành công | Đánh dấu chờ gửi và retry nền | Đưa vào trạng thái lỗi/dead-letter hoặc vận hành xử lý | Báo lỗi rõ hoặc chuyển trạng thái chưa hoàn tất; không bỏ qua |

Bảng chỉ minh họa. Nếu email không phải điều kiện hoàn tất nghiệp vụ và outbox đã commit cùng đơn, API có thể trả thành công tạo đơn trong khi email ở trạng thái pending. Nhưng hệ thống phải lưu được trạng thái pending và có cơ chế gửi lại.

## 16. Kiểm tra không có side effect sau lỗi

Một lỗi bị nuốt thường thể hiện qua việc code tiếp tục thực hiện thao tác đáng lẽ phải dừng.

Ví dụ khi giữ tồn kho thất bại:

- Không được xác nhận đơn nếu reservation là điều kiện bắt buộc.
- Không được gửi yêu cầu thu tiền.
- Không được phát event `OrderConfirmed`.
- Transaction phải rollback nếu các ghi dữ liệu thuộc cùng transaction.
- Nếu có tác động đã commit trước đó, phải chuyển workflow sang trạng thái phục hồi được xác định.

Test nên kiểm tra cả “điều phải xảy ra” và “điều không được xảy ra”. Spy/mock có thể xác minh downstream không được gọi; database assertion xác minh không có dữ liệu dở dang.

## 17. Ví dụ tổng hợp: lỗi khi tạo đơn hàng

Giả sử quy trình:

1. Validate request.
2. Tạo order và order items trong transaction.
3. Giữ tồn kho.
4. Commit order và reservation.
5. Ghi outbox event trong cùng transaction.
6. Worker gửi email xác nhận sau commit.

### 17.1. Lỗi validation

Expected result:

- API trả lỗi validation có cấu trúc.
- Không mở transaction hoặc không có ghi dữ liệu.
- Không gọi inventory, payment hoặc email.
- Không retry.

### 17.2. Lỗi database trước commit

Expected result:

- Transaction rollback.
- Không có order, item, reservation hoặc outbox event dở dang trong transaction.
- API báo lỗi phù hợp, không trả thành công.
- Cause được giữ trong log/trace nội bộ.

### 17.3. Inventory unavailable nhưng retry được

Expected result phụ thuộc chính sách:

- Nếu operation đồng bộ và inventory là điều kiện bắt buộc, retry có giới hạn; nếu hết retry, báo lỗi và rollback phần chưa commit.
- Nếu workflow bất đồng bộ, có thể lưu trạng thái pending/reservation pending và tiếp tục qua worker, nhưng trạng thái phải được biểu diễn rõ.
- Không xác nhận đơn hoặc thu tiền nếu điều kiện bắt buộc chưa hoàn tất.

### 17.4. Email worker lỗi sau commit

Expected result:

- Order và outbox event vẫn tồn tại vì đã commit.
- Worker không ack nhầm message nếu gửi thất bại.
- Retry theo chính sách hoặc chuyển dead-letter sau giới hạn.
- API tạo đơn không được nói email đã gửi nếu chưa gửi.
- Trạng thái gửi email có thể quan sát và truy vết.

## 18. Mẫu test case kiểm tra báo lỗi và phục hồi

```markdown
## Test ID: ERR-ORDER-DB-01

- Requirement/Rule ID:
- API/operation:
- Component under test:
- Error category:
- Error owner/handling layer:

### Preconditions
- Dữ liệu ban đầu:
- Transaction boundary:
- Dependency và trạng thái:
- Request/correlation ID:

### Fault injection
- Điểm phát sinh lỗi:
- Loại exception/error code:
- Retryable hay permanent:
- Số lần thử tối đa:

### Expected result
- Caller/API quan sát:
- Error code/category:
- Cause được giữ:
- Fallback/retry/recovery:
- Trạng thái dữ liệu sau lỗi:
- Side effect được phép/không được phép:

### Observability
- Log/metric/trace mong đợi:
- Sensitive data phải được che:
- Correlation ID:

### Cleanup and evidence
- Transaction/resource đã được giải phóng:
- Snapshot trước/sau:
- Retry attempt và kết quả:
- Execution status:
```

## 19. Những sai lầm thường gặp

**Catch rồi trả giá trị mặc định.** Giá trị mặc định có thể bị hiểu là dữ liệu thật. Chỉ dùng nếu fallback được hợp đồng định nghĩa cho đúng loại lỗi.

**Catch rỗng hoặc chỉ ghi comment.** Caller không biết thao tác thất bại. Xử lý có chủ đích, rethrow hoặc trả kiểu kết quả lỗi rõ ràng.

**Log rồi tiếp tục thao tác phụ thuộc.** Log không làm thao tác thất bại trở thành thành công. Dừng, rollback hoặc chuyển trạng thái phục hồi phù hợp.

**Bắt mọi exception ở mọi tầng.** Điều này làm mất ownership và tạo log trùng. Bắt tại nơi có quyết định xử lý; giữ lỗi cho tầng phù hợp.

**Bọc exception nhưng bỏ cause.** Mất thông tin để chẩn đoán. Dùng constructor/field hỗ trợ inner cause.

**Đổi lỗi nghiệp vụ thành lỗi hạ tầng.** Caller có thể retry một thao tác vốn bị từ chối vĩnh viễn. Giữ category và semantics.

**Retry vô hạn hoặc retry lỗi permanent.** Tạo tải và che nguyên nhân. Giới hạn số lần, deadline và phân loại retryability.

**Nuốt Promise rejection hoặc không await tác vụ bắt buộc.** Hàm có thể báo thành công trước khi tác vụ thất bại. Điều phối Promise/Future đúng cách.

**Nuốt cancellation.** Công việc tiếp tục sau khi caller đã hủy. Truyền cancellation và cleanup.

**Để lỗi cleanup che lỗi chính.** Giữ primary exception và đính kèm lỗi cleanup theo cơ chế của ngôn ngữ.

**Trả lỗi nội bộ cho client.** Stack trace hoặc secret có thể bị lộ. Trả error contract an toàn và giữ chi tiết trong telemetry được kiểm soát.

**Chỉ test response, không test side effect.** API có thể trả lỗi nhưng dữ liệu vẫn bị ghi một phần. Đọc lại trạng thái và kiểm tra downstream calls.

## 20. Checklist review xử lý lỗi

- Loại lỗi và khả năng phục hồi đã được phân loại chưa?
- Tầng bắt lỗi có đủ ngữ cảnh và trách nhiệm để xử lý không?
- Catch có hẹp theo loại lỗi cần xử lý không?
- Có catch rỗng, chỉ log hoặc trả default làm mất tín hiệu lỗi không?
- Nếu bọc exception, cause và error category có được giữ không?
- Lỗi nghiệp vụ, lỗi xác thực, lỗi hạ tầng và lỗi lập trình có được phân biệt không?
- Fallback có được định nghĩa rõ điều kiện, dữ liệu thay thế và trạng thái không?
- Retry có giới hạn, deadline, backoff và idempotency phù hợp không?
- Promise/Future/async task có được await hoặc điều phối đúng không?
- Cancellation và timeout có được truyền và cleanup đúng không?
- Lỗi cleanup có che lỗi chính không?
- Caller nhận error contract rõ và không bị báo thành công giả không?
- Dữ liệu sau lỗi có thỏa invariant và transaction đã rollback/commit đúng không?
- Side effect không được phép có bị ngăn không?
- Log/metric/trace có đủ correlation và cause nhưng không lộ dữ liệu nhạy cảm không?
- Có test cho lỗi ở từng điểm quan trọng, fallback thất bại và retry hết giới hạn không?

## 21. Tự kiểm tra kiến thức

1. Vì sao bắt exception rồi trả `[]` có thể che giấu lỗi đọc database?
2. Khi nào một tầng nên xử lý lỗi thay vì rethrow?
3. Vì sao bọc exception cần giữ cause?
4. Nếu retry hết số lần mà vẫn thất bại, caller nên nhận điều gì?
5. Vì sao `forEach(async ...)` có thể làm lỗi trong callback không được truyền về hàm gọi?
6. Khi cleanup phát sinh lỗi trong khi thao tác chính đã thất bại, cần giữ thông tin nào?
7. Vì sao không nên retry mù khi client timeout sau khi payment có thể đã commit?
8. Test nào chứng minh lỗi giữ tồn kho không bị nuốt và không xác nhận đơn sai?

**Gợi ý trả lời:**

1. Vì `[]` thường có nghĩa không có bản ghi; caller không phân biệt được dữ liệu rỗng thật với truy vấn thất bại.
2. Khi tầng hiểu lỗi, có hành động phục hồi hợp lệ và xác minh được kết quả, ví dụ fallback cache sang nguồn chính hoặc ánh xạ validation error.
3. Cause giữ lỗi gốc, mã lỗi và stack trace để phân biệt nguyên nhân như timeout, constraint hoặc kết nối.
4. Một lỗi cuối rõ ràng với category/cause phù hợp; không trả thành công hoặc default giả.
5. `forEach` không chờ Promise callback; rejection không tự được await/propagate về hàm chứa.
6. Giữ lỗi chính và ghi nhận lỗi cleanup như suppressed/secondary error nếu runtime hỗ trợ.
7. Vì payment có thể đã được xử lý dù response mất; retry có thể thu tiền hoặc tạo giao dịch trùng nếu không idempotent.
8. Tiêm lỗi tại inventory; xác minh caller nhận lỗi/pending theo hợp đồng, order không được xác nhận, payment/email không được gọi và dữ liệu được rollback hoặc chuyển trạng thái phục hồi đúng.

## 22. Ghi nhớ khi phân biệt báo lỗi đúng với che giấu lỗi

- Chỉ bắt lỗi ở tầng có đủ ngữ cảnh và trách nhiệm để xử lý.
- Catch rỗng, chỉ log rồi tiếp tục hoặc trả default có thể biến thất bại thành thành công giả.
- Phân biệt lỗi validation, domain, authorization, transient, permanent, concurrency, programming và cancellation.
- Nếu lỗi không được xử lý tại chỗ, để nó lan truyền hoặc bọc lại nhưng giữ cause và semantics.
- Fallback và retry phải có điều kiện, giới hạn, deadline và trạng thái quan sát được.
- Không nuốt Promise rejection, Future failure hoặc cancellation.
- Cleanup phải chạy nhưng không được che lỗi chính; ghi nhận lỗi phụ.
- API response cần an toàn; log/trace nội bộ cần đủ cause và correlation nhưng không chứa secret.
- Test lỗi phải kiểm tra caller, dữ liệu sau lỗi, side effect, retry và khả năng truy vết.
- Một lỗi chỉ được xem là đã xử lý khi kết quả phục hồi đúng hợp đồng và không còn trạng thái sai bị che giấu.
