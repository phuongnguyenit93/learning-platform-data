# Phân biệt retry của ứng dụng với retry của công cụ kiểm thử

Một yêu cầu API có thể được gửi lại vì mạng tạm thời mất kết nối, dịch vụ trả về `503`, hoặc message consumer chưa xử lý được message. Một test cũng có thể được chạy lại vì test runner hoặc pipeline có chính sách retry khi thất bại. Hai cơ chế đều có hành vi lặp, nhưng mục đích, phạm vi, điều kiện kích hoạt và ý nghĩa kết quả hoàn toàn khác nhau.

**Retry của ứng dụng** là một phần của hành vi sản phẩm: ứng dụng hoặc thành phần runtime chủ động thử lại một thao tác để hoàn tất công việc trước lỗi tạm thời. **Retry của công cụ kiểm thử** là cơ chế điều phối thực thi: runner chạy lại test đã thất bại để xác định lỗi có tái hiện hay không, hoặc tạm thời giảm tác động của lỗi không ổn định. Nếu nhầm lẫn hai cơ chế, nhóm có thể che giấu defect, tạo side effect trùng lặp, làm tăng tải dịch vụ hoặc báo cáo sai chất lượng.

## 1. Hai loại retry giải quyết hai vấn đề khác nhau

| Tiêu chí | Retry của ứng dụng | Retry của công cụ kiểm thử |
|---|---|---|
| Chủ thể thực hiện | HTTP client, service, job worker, message consumer hoặc thư viện runtime của sản phẩm | JUnit integration, Maven/Gradle plugin, test runner hoặc CI orchestrator |
| Mục tiêu | Hoàn tất thao tác nghiệp vụ khi gặp lỗi tạm thời | Chạy lại một test execution đã thất bại để quan sát tính tái lập |
| Đối tượng được lặp | Request, transaction, job, message processing hoặc một thao tác có phạm vi rõ | Test method, parameterized invocation, test class, suite hoặc job theo cấu hình |
| Thời điểm | Trong lúc ứng dụng xử lý công việc | Sau khi test hoặc job được ghi nhận thất bại |
| Kết quả cần đánh giá | Thao tác nghiệp vụ cuối cùng có hoàn tất đúng và an toàn không? | Lần chạy đầu và các lần chạy lại có kết quả nhất quán không? |
| Rủi ro chính | Gửi trùng, xử lý trùng, khuếch đại tải, vượt deadline | Che flaky test, mất dấu lần fail đầu, lặp side effect của test |
| Bằng chứng | Request/attempt ID, idempotency key, retry count, response và trạng thái nghiệp vụ | Test Run ID, execution/attempt, trạng thái từng lần chạy, log và artifact |

Ví dụ: một API client gửi lệnh tạo đơn hàng. Server đã tạo đơn nhưng response bị mất trên mạng. Client không biết kết quả và gửi lại request. Đây là retry của ứng dụng. Nếu test kiểm tra API bị fail do timeout rồi CI chạy lại toàn bộ test method, đó là retry của công cụ kiểm thử. Cả hai có thể xảy ra trong cùng một test execution, vì vậy cần ghi nhận riêng từng lớp.

## 2. Phân biệt retry với timeout, polling và rerun

Các thuật ngữ thường xuất hiện cùng nhau nhưng không đồng nghĩa:

- **Retry:** thực hiện lại một thao tác sau khi lần trước thất bại hoặc kết quả chưa xác định.
- **Timeout:** giới hạn thời gian chờ một thao tác hoặc toàn bộ công việc. Timeout không tự động chứng minh server chưa thực hiện thao tác.
- **Polling:** hỏi lại trạng thái theo chu kỳ để chờ một điều kiện hoàn tất, ví dụ truy vấn trạng thái job bất đồng bộ. Polling không nhất thiết gửi lại thao tác tạo job.
- **Rerun:** chạy lại một test hoặc job ở cấp công cụ kiểm thử. Rerun có thể bao gồm toàn bộ setup và teardown.
- **Resume:** tiếp tục một công việc từ checkpoint đã lưu, không nhất thiết lặp lại từ đầu.
- **Redelivery:** message broker gửi lại message chưa được xác nhận hoặc cần xử lý lại. Đây là hành vi giao nhận ở tầng messaging; consumer vẫn phải bảo đảm xử lý an toàn.

Ví dụ với API bất đồng bộ: client gửi `POST /exports`, nhận `202 Accepted` cùng `jobId`, sau đó polling `GET /exports/{jobId}` cho đến khi job hoàn tất. Nếu client gửi lại `POST /exports` vì response đầu tiên bị timeout, nó có thể tạo hai job. Polling trạng thái bằng `jobId` không giống retry lệnh tạo job.

## 3. Retry của ứng dụng: khi nào nên thử lại?

Retry chỉ phù hợp khi lỗi có khả năng tạm thời và thao tác có thể được lặp an toàn. Không nên retry mọi exception hoặc mọi HTTP status. Một lỗi validation do payload sai sẽ không tự biến mất sau vài giây; gửi lại nhiều lần chỉ làm tăng tải và làm log khó đọc.

### 3.1. Phân loại lỗi

| Lỗi hoặc kết quả | Có thể retry? | Điều kiện và lưu ý |
|---|---|---|
| Connection reset trước khi nhận response | Có thể | Kết quả server có thể chưa xác định; cần idempotency hoặc xác minh trạng thái |
| DNS/network lỗi tạm thời | Có thể | Giới hạn attempt và deadline; kiểm tra lỗi cấu hình kéo dài |
| HTTP `408` | Có thể | Xác định request đã được server xử lý hay chưa |
| HTTP `429` | Có thể | Tôn trọng `Retry-After`, quota và retry budget |
| HTTP `500`, `502`, `503`, `504` | Có thể | Chỉ khi lỗi có khả năng tạm thời và thao tác lặp an toàn |
| HTTP `400`, `401`, `403`, `404`, `422` | Thường không | Sửa payload, xác thực, quyền hoặc tài nguyên; retry không giải quyết nguyên nhân |
| Unique constraint hoặc business rule violation | Thường không | Cần xử lý dữ liệu hoặc quy tắc nghiệp vụ |
| Database deadlock/serialization conflict | Có thể | Retry toàn transaction nếu transaction có thể chạy lại an toàn |
| Assertion nghiệp vụ trả kết quả sai | Không tự động | Đây thường là defect cần điều tra |

Bảng này là hướng dẫn phân loại, không phải quy tắc tuyệt đối cho mọi API. Hợp đồng của dịch vụ quyết định status/error nào có thể retry. Ví dụ, một endpoint có thể trả `409` cho conflict tạm thời hoặc `503` cho dependency quá tải; client cần hiểu ý nghĩa cụ thể của API.

### 3.2. Chỉ retry thao tác có thể lặp an toàn

Một thao tác có thể được lặp an toàn nếu việc thực hiện nhiều lần không tạo thêm side effect ngoài ý muốn. Đọc dữ liệu thường dễ retry hơn thao tác tạo thanh toán, gửi email hoặc cấp phát tài nguyên.

Các câu hỏi cần trả lời trước khi retry:

1. Lần trước có thể đã được server thực hiện dù client chưa nhận response không?
2. Request có idempotent theo hợp đồng API không?
3. Có idempotency key hoặc request ID ổn định để server nhận diện lần gửi lại không?
4. Có thể truy vấn trạng thái theo operation ID trước khi gửi lại không?
5. Retry có thể làm vượt quota, gửi thông báo trùng hoặc tính phí hai lần không?

HTTP method không phải bằng chứng duy nhất về tính idempotent. Một `PUT` được thiết kế tốt thường thay thế trạng thái tài nguyên theo giá trị đã chỉ định, trong khi một `POST` có thể tạo tài nguyên mới mỗi lần. Tuy vậy, server có thể định nghĩa hợp đồng riêng; cần đọc API contract thay vì suy luận chỉ từ tên method.

### 3.3. Idempotency key cho thao tác có side effect

Với thao tác tạo đơn, thanh toán hoặc gửi lệnh có thể được gửi lại, client có thể gửi một idempotency key duy nhất cho một ý định nghiệp vụ. Khi retry cùng ý định, client phải giữ nguyên key. Server lưu key cùng kết quả và bảo đảm các request trùng key không thực hiện side effect lần nữa.

Ví dụ request:

```http
POST /payments
Idempotency-Key: pay-order-ORD-1042
Content-Type: application/json

{
  "orderId": "ORD-1042",
  "amount": 250000,
  "currency": "VND"
}
```

Nếu client timeout rồi gửi lại đúng request với cùng key, server có thể trả lại kết quả đã lưu thay vì tạo payment mới. Cơ chế này cần được triển khai phía server bằng lưu trữ có ràng buộc duy nhất hoặc xử lý nguyên tử; chỉ thêm header ở client không tự bảo đảm idempotency.

Không tạo key mới cho mỗi lần retry của cùng một operation. Làm vậy khiến server xem mỗi lần gửi là một ý định mới và có thể thực hiện side effect lặp.

## 4. Chính sách retry: attempt, backoff, jitter và deadline

Retry policy cần giới hạn rõ số lần thử, khoảng chờ, loại lỗi và tổng thời gian. Một policy không có giới hạn có thể giữ thread vô thời hạn hoặc tạo tải tăng dần khi dịch vụ đang suy giảm.

### 4.1. Giới hạn số lần thử

Phân biệt `maxAttempts` với `maxRetries`:

- `maxAttempts` thường tính cả lần gọi đầu tiên.
- `maxRetries` thường chỉ tính số lần gọi bổ sung sau lần đầu.

Ví dụ, `maxAttempts = 3` tương đương một lần đầu và tối đa hai lần retry. Tài liệu, log và metric cần dùng cùng một quy ước để tránh đếm sai.

### 4.2. Exponential backoff

Thay vì gửi lại ngay lập tức, client tăng thời gian chờ giữa các lần thử. Một công thức minh họa:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

Trong đó:

- `d0` là khoảng chờ ban đầu.
- `n` là số thứ tự lần retry.
- `dmax` là giới hạn khoảng chờ.

Ví dụ `d0 = 200 ms`, `dmax = 2 s` cho các khoảng chờ cơ sở 200 ms, 400 ms, 800 ms rồi 1.600 ms. Đây là khoảng chờ trước từng retry, không phải thời gian xử lý request.

### 4.3. Jitter để tránh đồng loạt retry

Nếu nhiều client cùng gặp lỗi, exponential backoff không có jitter có thể khiến chúng retry cùng thời điểm. Jitter thêm độ ngẫu nhiên vào khoảng chờ để phân tán tải.

Một biến thể full jitter:

\[
d_n = U(0, \min(d_{max}, d_0 \times 2^{n-1}))
\]

`U(0, x)` là giá trị ngẫu nhiên trong khoảng từ 0 đến `x`. Chọn biến thể jitter theo thư viện hoặc chuẩn vận hành của hệ thống; cần ghi cấu hình để hành vi có thể tái lập khi điều tra.

### 4.4. Deadline và timeout tổng

Mỗi request có thể có connect timeout, response/read timeout và deadline tổng. Retry phải nằm trong deadline của thao tác nghiệp vụ. Nếu mỗi attempt được cấp timeout dài hơn deadline còn lại, client có thể tiếp tục xử lý sau khi caller đã bỏ cuộc.

Trước mỗi retry, tính thời gian còn lại và chỉ tiếp tục nếu đủ cho một attempt hợp lý. Khi hết deadline, trả lỗi có nguyên nhân rõ, ghi số lần đã thử và giữ operation ID để caller có thể truy vấn trạng thái.

### 4.5. Tôn trọng `Retry-After`

Khi server trả `429` hoặc `503` kèm `Retry-After`, client nên tuân theo hợp đồng và chính sách quota. Cần áp dụng giới hạn deadline tối đa và không retry sớm hơn chỉ vì backoff nội bộ ngắn hơn. Nếu giá trị yêu cầu chờ vượt deadline, trả kết quả phù hợp thay vì giữ request vô hạn.

## 5. Ví dụ retry ở tầng ứng dụng

Ví dụ Java dưới đây minh họa một client chỉ retry lỗi được phân loại là tạm thời, dùng cùng idempotency key cho các lần thử, có backoff và giới hạn attempt. Các interface `PaymentGateway` và `RetryableGatewayException` đại diện cho hợp đồng của dự án.

```java
import java.time.Duration;

public final class PaymentService {
    private final PaymentGateway gateway;

    public PaymentService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    public PaymentResult createPayment(PaymentCommand command) {
        String idempotencyKey = "payment-" + command.orderId();
        int maxAttempts = 3;
        Duration delay = Duration.ofMillis(200);

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return gateway.createPayment(command, idempotencyKey);
            } catch (RetryableGatewayException ex) {
                if (attempt == maxAttempts) {
                    throw ex;
                }

                sleep(delay);
                delay = delay.multipliedBy(2);
            }
        }

        throw new IllegalStateException("Unreachable retry state");
    }

    private static void sleep(Duration delay) {
        try {
            Thread.sleep(delay.toMillis());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Retry interrupted", ex);
        }
    }
}
```

Đây là ví dụ tối giản để minh họa luồng. Trong hệ thống thực tế, nên dùng thư viện retry hoặc scheduler phù hợp để hỗ trợ jitter, deadline, cancellation, metrics và phân loại exception. Không bắt `Exception` chung rồi retry tất cả. `PaymentGateway` phải bảo đảm idempotency key được xử lý ở server hoặc nhà cung cấp; nếu không, ví dụ chưa đủ an toàn cho payment thật.

## 6. Retry trong xử lý bất đồng bộ và message broker

Với hệ thống bất đồng bộ, retry có thể xuất hiện ở nhiều tầng:

- Producer retry khi gửi message nhưng chưa nhận được xác nhận từ broker.
- Broker redelivery khi consumer không ACK hoặc mất kết nối trước khi ACK được ghi nhận.
- Consumer retry khi handler gặp lỗi tạm thời.
- Job scheduler retry một job thất bại.
- Test tool retry test case xác minh toàn bộ luồng.

Các tầng này có thể chồng lên nhau. Cần ghi rõ tầng nào chịu trách nhiệm retry và giới hạn tổng số lần xử lý để tránh một message được thử lại quá nhiều lần.

### 6.1. At-least-once và xử lý trùng

Trong mô hình at-least-once, message có thể được giao lại nếu broker không nhận được ACK. Điều đó có nghĩa consumer có thể xử lý cùng message nhiều lần. Consumer cần idempotent hoặc có cơ chế deduplicate theo message ID/business operation ID.

Ví dụ, consumer nhận `OrderPaid` và cập nhật trạng thái đơn hàng. Nếu xử lý thành công nhưng ACK bị mất, message có thể được giao lại. Handler cần kiểm tra operation đã được áp dụng chưa hoặc dùng transaction/unique constraint để bảo đảm lần xử lý sau không ghi nhận thanh toán lần hai.

### 6.2. Retry queue và dead-letter queue

Không phải lỗi nào cũng nên retry ngay trên cùng consumer. Một thiết kế có thể chuyển message lỗi tạm thời sang retry queue với delay, sau một số lần nhất định chuyển sang dead-letter queue (DLQ) để điều tra.

| Kết quả xử lý | Hành động thường dùng |
|---|---|
| Xử lý thành công | Commit/ACK message |
| Lỗi tạm thời, còn retry budget | NACK/requeue hoặc chuyển retry queue theo policy |
| Payload không hợp lệ hoặc lỗi nghiệp vụ không thể tự hồi phục | DLQ hoặc reject theo hợp đồng |
| Hết số lần thử | DLQ, cảnh báo và lưu nguyên nhân |
| Dependency quá tải | Backoff, giới hạn concurrency và tạm dừng nhận thêm nếu cần |

Không để message poison được redeliver liên tục không giới hạn. Ghi message ID, delivery count, exception category, thời điểm và correlation ID. DLQ cần có quy trình xem xét, sửa dữ liệu hoặc code, rồi replay có kiểm soát.

### 6.3. Phân biệt retry với polling trạng thái job

Với API trả `202 Accepted`, client thường polling trạng thái bằng job ID. Polling cần interval, deadline và điều kiện kết thúc như `SUCCEEDED`, `FAILED` hoặc `CANCELLED`. Nếu polling bị timeout, không tự động gửi lại lệnh tạo job; trước hết truy vấn trạng thái bằng ID đã nhận hoặc idempotency key.

## 7. Retry của công cụ kiểm thử: chạy lại điều gì?

Test runner có thể chạy lại một test method, một parameterized invocation, một test class hoặc cả job. Phạm vi phụ thuộc công cụ và cấu hình. Mỗi lần rerun có thể chạy lại setup, fixture, thao tác API, ghi database và cleanup.

Ví dụ một test gửi request tạo đơn hàng rồi kiểm tra response:

1. Attempt 1 tạo đơn hàng thành công ở server nhưng test bị timeout trước khi nhận response.
2. Test runner đánh dấu test fail.
3. CI rerun test method.
4. Attempt 2 gửi request tạo đơn hàng lần nữa.

Nếu test dùng ID hoặc dữ liệu mới, nó có thể tạo thêm đơn hàng. Nếu test dùng cùng dữ liệu mà endpoint không idempotent, nó có thể gặp duplicate hoặc side effect không mong muốn. Retry của công cụ kiểm thử không tự làm cho thao tác trong test an toàn.

### 7.1. Mục đích hợp lý của test retry

Test retry có thể hữu ích để:

- Thu thập thêm bằng chứng về lỗi có vẻ không ổn định.
- Phân biệt lỗi tái hiện ổn định với lỗi chỉ xuất hiện ở một attempt.
- Tạm thời giảm gián đoạn do lỗi hạ tầng đã được xác định trong khi nhóm đang khắc phục.
- Tạo dữ liệu về tần suất flaky để ưu tiên xử lý.

Test retry không chứng minh test đã ổn định. Một test fail ở attempt đầu và pass ở attempt sau vẫn có tín hiệu không ổn định cần được giữ lại trong báo cáo. Không chỉ công bố kết quả cuối cùng là pass.

### 7.2. JUnit không tự định nghĩa một chính sách retry chung cho mọi test

JUnit Jupiter cung cấp lifecycle, extension và cơ chế thực thi test; việc tự động rerun khi assertion fail thường do extension, build plugin hoặc CI orchestrator cung cấp. Cần biết công cụ nào thực hiện retry và phạm vi của nó.

Ví dụ, Maven Surefire có tham số `rerunFailingTestsCount` ở các phiên bản/provider hỗ trợ. Có thể cấu hình trong plugin:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>${maven-surefire-plugin.version}</version>
    <configuration>
        <rerunFailingTestsCount>1</rerunFailingTestsCount>
    </configuration>
</plugin>
```

Tham số này yêu cầu Surefire chạy lại test thất bại theo khả năng của provider/version đang dùng. Cần đọc report để xác định lần đầu fail và lần rerun có pass hay không. Không giả định mọi provider hoặc phiên bản Surefire xử lý parameterized/dynamic test giống nhau.

Với Gradle, retry thường được cấu hình qua plugin retry hoặc cơ chế CI, tùy build. Gradle `Test` task cơ bản không nên được giả định có cùng tham số và semantics với Surefire. Ghi rõ plugin, version, số lần thử và phạm vi rerun trong build configuration.

## 8. Không nhầm test retry với retry bên trong test

Một test có thể tự viết vòng lặp retry để chờ eventual consistency hoặc thử lại request. Đây là logic trong test code, không phải retry policy của ứng dụng và cũng không nhất thiết là retry của runner.

Ví dụ test polling trạng thái:

```java
@Test
void exportJobEventuallyCompletes() {
    String jobId = exportClient.startExport("dataset-qa-17");

    await()
        .atMost(Duration.ofSeconds(30))
        .pollInterval(Duration.ofMillis(250))
        .untilAsserted(() -> {
            ExportStatus status = exportClient.getStatus(jobId);
            assertEquals(ExportState.SUCCEEDED, status.state());
        });
}
```

Ví dụ dùng cú pháp kiểu Awaitility; cần khai báo thư viện tương ứng trong dự án. Vòng polling chỉ truy vấn trạng thái của cùng `jobId`; nó không gọi lại `startExport`. Nếu test gọi `startExport` bên trong điều kiện retry, mỗi lần poll có thể tạo job mới.

Đặt timeout hữu hạn và kiểm tra trạng thái terminal. Nếu job chuyển sang `FAILED`, test nên báo nguyên nhân đó thay vì polling đến hết timeout. Không dùng sleep cố định nếu có thể chờ điều kiện với polling có giới hạn.

## 9. Hiệu ứng khuếch đại khi retry nhiều tầng

Nếu ứng dụng retry request ba lần và test runner chạy lại test ba lần, một test có thể tạo tối đa chín lần gọi request trong trường hợp mỗi lần đều đi hết retry policy. Nếu message broker còn redelivery và consumer retry, số lần xử lý có thể tăng thêm.

Ví dụ minh họa:

```text
Test runner: tối đa 3 test attempts
  Mỗi test attempt:
    Application client: tối đa 3 request attempts
      Service/consumer: có thể nhận redelivery
```

Số lần thực tế phụ thuộc điểm lỗi và điều kiện dừng, nhưng các giới hạn độc lập có thể nhân lên. Vì vậy, cần:

- Đặt retry budget tổng theo operation hoặc deadline.
- Tránh cấu hình retry không giới hạn ở nhiều tầng.
- Dùng correlation ID và operation ID để nối các attempt.
- Giới hạn concurrency và backoff để không tạo retry storm.
- Đảm bảo test data và side effect có thể phân biệt theo test attempt.
- Theo dõi số request thực tế, không chỉ số lần test method được chạy.

## 10. Thiết kế test để retry an toàn

Test có retry cần chuẩn bị dữ liệu và cleanup sao cho mỗi attempt có thể được truy vết, đồng thời không làm sai kết quả attempt khác.

### 10.1. Gắn định danh theo run, execution và attempt

Mỗi lần chạy nên có:

- Test Run ID: định danh chiến dịch.
- Test Execution ID: định danh test case trong run.
- Test Attempt: số lần runner thực thi test.
- Operation ID: định danh thao tác nghiệp vụ được test tạo ra.
- Idempotency key: định danh ổn định cho cùng ý định nghiệp vụ khi application retry.
- Correlation/trace ID: nối log qua các service.

Không dùng cùng một ID cho mọi khái niệm. Test Attempt có thể thay đổi khi runner rerun; Idempotency key nên giữ nguyên nếu đó là cùng operation nghiệp vụ. Nếu attempt mới được thiết kế để tạo một operation mới, dùng Operation ID mới và ghi quan hệ với execution trước.

### 10.2. Quyết định giữ hay tạo mới dữ liệu

| Tình huống | Dữ liệu ở attempt mới |
|---|---|
| Test chỉ đọc dữ liệu immutable | Có thể dùng lại nếu xác minh dữ liệu chưa đổi |
| Test thay đổi trạng thái bản ghi | Tạo bản ghi mới hoặc reset có kiểm soát |
| Request có idempotency key và cần kiểm tra cùng operation | Giữ nguyên key và truy vấn kết quả operation trước khi gửi lại |
| Test cần xác minh một operation mới | Tạo operation ID/key mới, ghi rõ đây là attempt mới |
| Attempt trước timeout và trạng thái server chưa rõ | Tra cứu bằng operation ID/key trước khi tạo lại |
| Cleanup attempt trước chưa hoàn tất | Xác định owner và trạng thái tài nguyên trước khi cleanup/retry |

Cleanup phải chỉ xóa tài nguyên do attempt hoặc execution sở hữu. Không dùng lệnh xóa rộng theo prefix nếu nhiều worker hoặc run có thể dùng chung môi trường mà không xác minh ownership.

### 10.3. Giữ bằng chứng của từng attempt

Lưu kết quả attempt đầu và các attempt tiếp theo riêng biệt. Ít nhất cần ghi:

- Thời điểm bắt đầu/kết thúc và trạng thái mỗi attempt.
- Exception, assertion hoặc response gây fail.
- Build, environment, worker và test data revision.
- Số lần retry ở tầng ứng dụng trong attempt đó.
- Request/operation ID và correlation ID.
- Screenshot, log, trace hoặc artifact liên quan.
- Lý do runner quyết định rerun và kết quả tổng hợp cuối.

Nếu attempt đầu fail nhưng attempt sau pass, kết luận tổng hợp có thể là flaky hoặc pass-after-retry theo quy ước, nhưng phải giữ lại lần fail đầu. Không xóa log, đổi trạng thái cũ hoặc chỉ hiển thị lần cuối.

## 11. Phân loại kết quả sau retry

| Kết quả | Diễn giải | Hành động tiếp theo |
|---|---|---|
| Fail ở mọi attempt | Lỗi có thể tái hiện ổn định | Điều tra defect hoặc lỗi setup theo bằng chứng |
| Fail rồi pass | Kết quả không ổn định; có thể là flaky, race hoặc lỗi hạ tầng | Giữ attempt đầu, phân tích khác biệt và tạo công việc xử lý |
| Pass ở mọi attempt | Chưa quan sát thấy lỗi trong lần chạy | Không coi retry là bằng chứng cần thiết nếu test vốn ổn định |
| Blocked ở mọi attempt | Điều kiện môi trường/dữ liệu chưa sẵn sàng | Sửa blocker; retry không thay thế việc chuẩn bị điều kiện |
| Timeout nhưng operation hoàn tất ở server | Kết quả client không xác định hoặc quan sát bị trễ | Tra cứu operation ID và xác minh side effect |
| Ứng dụng retry thành công trong một test attempt | Application policy đã phục hồi từ lỗi tạm thời | Xác minh retry count, thời gian và kết quả nghiệp vụ |

Fail-then-pass không tự động có nghĩa là lỗi hạ tầng. Có thể đó là race condition trong ứng dụng, dữ liệu dùng chung, eventual consistency chưa được xử lý đúng hoặc test phụ thuộc thứ tự. Cần phân loại sau khi xem log và điều kiện thực thi.

## 12. Ví dụ: kiểm tra riêng application retry và test rerun

Giả sử một service gửi request đến payment provider. Test cần xác minh service giữ cùng idempotency key khi provider trả lỗi tạm thời lần đầu.

**Test application retry:** mock hoặc sandbox provider được cấu hình trả `503` ở lần đầu và kết quả thành công ở lần sau. Test gọi service một lần, sau đó xác minh service đã gọi provider lại với cùng idempotency key và chỉ có một payment nghiệp vụ.

```java
@Test
void retriesTemporaryProviderFailureWithSameKey() {
    when(provider.createPayment(any(), anyString()))
        .thenThrow(new RetryableGatewayException("temporary unavailable"))
        .thenReturn(new PaymentResult("PAY-9001", "SUCCEEDED"));

    PaymentResult result = service.createPayment(command);

    assertEquals("SUCCEEDED", result.status());
    verify(provider, times(2)).createPayment(
        eq(command),
        eq("payment-ORD-1042")
    );
}
```

Test này kiểm tra retry policy của ứng dụng trong một test execution. Không cần runner rerun test để xác minh số lần gọi provider.

**Test tool retry:** nếu test trên bị fail do race hoặc môi trường không ổn định, CI có thể rerun test method. Khi đó report phải có Attempt 1 và Attempt 2. Runner rerun không chứng minh application retry hoạt động đúng; đó là hai phép quan sát riêng.

Trong integration test với provider thật/sandbox, cần dùng dữ liệu và idempotency key riêng cho execution, đồng thời tra cứu trạng thái operation sau timeout trước khi tạo lại. Không để retry của runner vô tình tạo nhiều payment thật.

## 13. Quan sát và đo lường retry

Retry cần được quan sát như một tín hiệu vận hành. Nếu chỉ ghi log cuối cùng là “success”, nhóm sẽ không biết hệ thống thường xuyên phải retry mới thành công hay không.

Các metric hữu ích:

- Số request/operation có retry và tỷ lệ retry thành công.
- Số attempt trung bình, p95 và số operation hết retry budget.
- Phân bố lỗi theo status code, exception category và dependency.
- Thời gian chờ backoff và tổng latency sau retry.
- Số lần message redelivery, consumer retry và message vào DLQ.
- Số test execution có rerun, tỷ lệ fail-then-pass và flaky rate.
- Tỷ lệ test retry do lỗi môi trường so với assertion hoặc race condition.
- Số side effect trùng hoặc idempotency conflict.

Log nên có trường cấu trúc như `operation_id`, `attempt`, `max_attempts`, `retry_reason`, `backoff_ms`, `correlation_id`, `test_run_id` và `test_execution_id` khi phù hợp. Không ghi token, secret hoặc payload nhạy cảm.

Không gộp metric application retry và test tool retry thành một chỉ số duy nhất. Nếu gộp, nhóm sẽ không biết hệ thống sản phẩm đang phục hồi từ lỗi tạm thời hay test suite đang không ổn định.

## 14. Chính sách retry trong CI/CD

Một chính sách test retry nên được quản lý rõ ràng:

1. Chỉ áp dụng cho nhóm test đã có lý do cần điều tra hoặc tạm thời được xác định là flaky.
2. Giới hạn số lần rerun và thời gian tổng của job.
3. Giữ nguyên report và artifact của mọi attempt.
4. Không đổi một test fail thành pass sạch mà không lưu trạng thái fail ban đầu.
5. Theo dõi test có fail-then-pass và gắn owner để xử lý.
6. Đặt thời hạn xem xét lại hoặc loại bỏ retry workaround.
7. Không dùng retry để bỏ qua defect sản phẩm hoặc quality gate.

Với test quan trọng như migration, thanh toán, phân quyền hoặc data integrity, cần cân nhắc kỹ trước khi bật rerun tự động. Một lần fail có thể là tín hiệu bảo vệ release; retry pass không xóa được rủi ro mà lần đầu đã phát hiện.

### 14.1. Retry quarantine có kiểm soát

Nếu một test flaky gây nhiễu pipeline, có thể tạm đưa vào quarantine theo quy trình có owner, ticket, lý do, phạm vi ảnh hưởng và ngày xem xét. Quarantine không có nghĩa xóa test khỏi chất lượng sản phẩm; cần giữ một pipeline hoặc lịch chạy riêng để tiếp tục thu thập bằng chứng.

Không để quarantine tồn tại vô thời hạn. Theo dõi tuổi của test, số lần fail, nguyên nhân đã biết và kế hoạch khắc phục. Khi sửa xong, chạy lại nhiều lần và trong điều kiện song song phù hợp trước khi đưa về quality gate chính.

## 15. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Retry mọi exception | Lặp lỗi không thể tự hồi phục và tăng tải | Phân loại transient/permanent error |
| Retry POST tạo tài nguyên không có idempotency | Tạo đơn, payment hoặc job trùng | Dùng idempotency key và truy vấn trạng thái operation |
| Tạo key mới ở mỗi lần retry | Server xem mỗi lần gửi là operation mới | Giữ key ổn định cho cùng ý định nghiệp vụ |
| Không giới hạn số lần thử | Request kéo dài và retry storm | Max attempts, deadline, backoff và jitter |
| Retry ở nhiều tầng không có budget chung | Số lần gọi thực tế tăng theo cấp số nhân | Phân bổ retry ownership và giới hạn tổng |
| Polling bằng cách tạo lại job | Tạo nhiều job và side effect trùng | Poll trạng thái bằng job ID đã nhận |
| Consumer không idempotent | Message redelivery xử lý side effect nhiều lần | Deduplicate theo message/operation ID |
| Test runner rerun mà không reset dữ liệu | Attempt sau chịu ảnh hưởng attempt trước | Dữ liệu riêng hoặc reset có kiểm soát |
| Chỉ giữ kết quả attempt cuối | Che flaky test và mất dấu lỗi ban đầu | Lưu lịch sử mọi attempt |
| Test tự retry assertion sai | Làm chậm phát hiện defect | Chỉ polling điều kiện bất đồng bộ có deadline; không retry assertion nghiệp vụ tùy tiện |
| Dùng test retry để làm CI xanh | Chất lượng pipeline bị hiểu sai | Theo dõi fail-then-pass và xử lý nguyên nhân |

## 16. Quy trình điều tra một lỗi có retry

1. **Xác định tầng retry.** Request client, service, message broker, consumer, test code, build plugin hay CI orchestrator?
2. **Thu thập định danh.** Test Run ID, Execution ID, Attempt, Operation ID, message ID và correlation ID.
3. **Tái dựng timeline.** Thời điểm request, response, timeout, backoff, redelivery, ACK và rerun.
4. **Kiểm tra side effect.** Server đã tạo/cập nhật tài nguyên trước khi client timeout chưa? Có duplicate không?
5. **Đánh giá idempotency.** Các lần gửi lại có cùng key và được server xử lý nguyên tử không?
6. **Kiểm tra retry budget.** Có nhiều tầng retry chồng lấn hoặc vượt deadline không?
7. **So sánh attempt.** Build, environment, worker, data revision và trạng thái dependency có khác nhau không?
8. **Phân loại nguyên nhân.** Lỗi sản phẩm, lỗi môi trường, race condition, dữ liệu, test defect hay chính sách retry sai?
9. **Sửa và xác minh.** Chạy test mục tiêu, test song song, test failure/recovery và kiểm tra metric retry.

Không tăng số lần retry trước khi biết lỗi nằm ở đâu. Nếu nguyên nhân là payload sai hoặc assertion sai, retry nhiều hơn chỉ kéo dài thời gian phát hiện và tạo thêm log nhiễu.

## 17. Checklist phân biệt và quản lý hai loại retry

**Ở tầng ứng dụng**

- [ ] Đã xác định lỗi nào tạm thời và lỗi nào không thể retry.
- [ ] Thao tác có side effect có idempotency key hoặc cơ chế truy vấn trạng thái.
- [ ] Cùng operation giữ nguyên key qua các lần retry.
- [ ] Có max attempts, backoff, jitter và deadline tổng.
- [ ] Tôn trọng `Retry-After`, quota và retry budget.
- [ ] Message consumer có deduplication/idempotent handling và DLQ phù hợp.
- [ ] Polling trạng thái không vô tình gửi lại lệnh tạo job.
- [ ] Có metric/log riêng cho application retry.

**Ở tầng công cụ kiểm thử**

- [ ] Đã biết công cụ/plugin nào thực hiện rerun và phạm vi của nó.
- [ ] Đã giới hạn số lần rerun và thời gian job.
- [ ] Attempt đầu và mọi lần chạy lại được lưu riêng.
- [ ] Test data và side effect an toàn khi test được chạy lại.
- [ ] Fail-then-pass được phân loại và theo dõi như tín hiệu flaky.
- [ ] Không dùng rerun để thay thế xử lý defect hoặc blocker.
- [ ] CI report hiển thị số test rerun và kết quả từng attempt.
- [ ] Retry workaround có owner và thời hạn xem xét.

**Khi cả hai tầng cùng hoạt động**

- [ ] Log nối được Test Attempt với Operation ID và application retry attempt.
- [ ] Tổng số lần gọi được giới hạn để tránh khuếch đại tải.
- [ ] Timeout và deadline được phân bổ nhất quán.
- [ ] Không có side effect trùng sau timeout, redelivery hoặc rerun.
- [ ] Báo cáo tách riêng application recovery và test stability.

Retry của ứng dụng giúp sản phẩm phục hồi trước lỗi tạm thời trong lúc xử lý nghiệp vụ. Retry của công cụ kiểm thử giúp quan sát lại một lần thực thi và phát hiện tính không ổn định của test. Khi xác định đúng chủ thể, phạm vi, idempotency, retry budget và lịch sử từng attempt, nhóm có thể tận dụng retry mà không che giấu defect, tạo side effect trùng hoặc làm sai lệch kết quả kiểm thử trong CI/CD.
