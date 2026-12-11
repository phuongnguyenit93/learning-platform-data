# Chờ điều kiện có giới hạn thay vì chèn sleep cố định

Nhiều API không hoàn tất công việc ngay trong request đầu tiên. Một request có thể tạo job, gửi message vào queue, kích hoạt worker hoặc chờ hệ thống khác xử lý. Dữ liệu cũng có thể cần thời gian để đồng bộ giữa các service hoặc xuất hiện trong read model. Trong những tình huống này, test cần chờ tới khi một điều kiện có thể quan sát được đạt yêu cầu.

Dùng `sleep` cố định như `Thread.sleep(5000)` thường làm test chậm khi hệ thống phản hồi nhanh và vẫn thất bại khi hệ thống cần lâu hơn dự kiến. Cách ổn định hơn là chờ theo điều kiện với deadline rõ ràng, khoảng kiểm tra hợp lý, chính sách xử lý lỗi tạm thời và bằng chứng khi hết thời gian. Kỹ thuật này giúp kiểm thử API và luồng bất đồng bộ có thể tái lập, chẩn đoán và vận hành trong CI/CD.

## 1. Vì sao sleep cố định gây ra flaky test?

Giả sử test gửi yêu cầu tạo đơn hàng, rồi chờ worker xử lý để trạng thái chuyển sang `READY`.

```java
submitOrder();
Thread.sleep(5000);
assertEquals("READY", getOrderStatus());
```

Đoạn test có hai giả định không được bảo đảm:

- Worker luôn hoàn thành trong đúng khoảng thời gian đã chọn.
- Sau khoảng chờ đó, dữ liệu đọc được đã phản ánh trạng thái mới.

Nếu worker hoàn thành sau 300 ms, test vẫn lãng phí gần 4,7 giây. Nếu worker mất 5,2 giây do tải CI, test thất bại dù hệ thống hoạt động đúng. Nếu read model cập nhật chậm hơn worker, test vẫn có thể đọc trạng thái cũ.

Sleep cố định còn làm tăng tổng thời gian suite. Khi có hàng trăm test, mỗi test chờ dư vài giây có thể kéo dài pipeline đáng kể. Tăng sleep để làm test “ổn định” thường chỉ che giấu độ trễ chưa được đo và làm lỗi xuất hiện muộn hơn.

Sleep vẫn có thể xuất hiện bên trong một polling loop như khoảng nghỉ giữa hai lần kiểm tra. Khác biệt quan trọng là test kết thúc ngay khi điều kiện đạt và dừng khi deadline hết; nó không mặc định rằng một khoảng ngủ đơn lẻ đồng nghĩa công việc đã hoàn thành.

## 2. Thành phần của một bounded condition wait

Một cơ chế chờ tốt cần xác định rõ các thành phần sau:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Điều kiện thành công | Trạng thái có thể quan sát chứng minh mục tiêu đã đạt. | Job có `status = SUCCEEDED` và kết quả đã được lưu. |
| Deadline tổng | Thời điểm cuối cùng test chấp nhận chờ. | Hoàn thành trong 15 giây kể từ lúc bắt đầu chờ. |
| Poll interval | Khoảng cách giữa các lần kiểm tra. | Kiểm tra lại sau 100–300 ms. |
| Timeout mỗi request | Giới hạn thời gian một lần gọi API hoặc đọc dữ liệu. | Một lần GET tối đa 2 giây hoặc phần thời gian còn lại. |
| Lỗi có thể thử lại | Lỗi tạm thời mà chính sách cho phép tiếp tục chờ. | `503`, `429` theo `Retry-After`, lỗi kết nối tạm thời. |
| Lỗi kết thúc | Tình huống không thể trở thành thành công nếu tiếp tục polling. | Job ở trạng thái `FAILED`, request sai `400`, quyền bị từ chối. |
| Bằng chứng cuối | Thông tin giúp giải thích vì sao hết thời gian. | Job ID, số lần poll, trạng thái cuối, response code và correlation ID. |

Deadline tổng phải bao trùm cả thời gian thực hiện các lần kiểm tra. Nếu mỗi lần GET có thể treo vô hạn, polling loop không thực sự có giới hạn dù có kiểm tra đồng hồ giữa hai lần gọi. Vì vậy, timeout của request phải nhỏ hơn hoặc bằng thời gian còn lại trong deadline.

### 2.1. Chờ một điều kiện quan sát được

Điều kiện nên gắn với kết quả nghiệp vụ cần xác minh, không chỉ với việc request đã được gửi hoặc worker đã bắt đầu.

Ví dụ:

- Tốt: “Đơn hàng có trạng thái `READY` và `readyAt` đã được ghi.”
- Chưa đủ: “HTTP request trả `202 Accepted`.”
- Tốt: “Read API trả về đúng phiên bản dữ liệu do command vừa tạo.”
- Chưa đủ: “Queue đã nhận message.”
- Tốt: “Consumer đã xử lý event và tạo bản ghi kết quả gắn với event ID.”
- Chưa đủ: “Consumer thread đang chạy.”

`202 Accepted` thường chỉ có nghĩa yêu cầu đã được chấp nhận để xử lý. Nó không khẳng định công việc đã hoàn thành.

### 2.2. Dùng đồng hồ monotonic cho deadline

Khi đo thời lượng chờ trong process, ưu tiên đồng hồ monotonic như `System.nanoTime()` trong Java hoặc `time.monotonic()` trong Python. Đồng hồ này đo thời gian trôi qua và không bị thay đổi khi đồng hồ hệ thống được đồng bộ hoặc chỉnh múi giờ.

Không tính deadline bằng cách so sánh timestamp lịch như `LocalDateTime.now()` hoặc `Date.now()` nếu mục tiêu chỉ là giới hạn thời gian chạy trong process. Timestamp lịch phù hợp để ghi log; monotonic clock phù hợp để tính thời lượng.

## 3. Mô hình trạng thái của API bất đồng bộ

Một API xử lý bất đồng bộ nên có cách để client theo dõi công việc. Mẫu phổ biến là trả `202 Accepted` cùng job ID hoặc URL trạng thái.

```text
Client                  API                    Worker / Queue
  |                       |                           |
  | POST /exports         |                           |
  |---------------------->|                           |
  |                       | Tạo job, enqueue message  |
  | 202 + jobId           |-------------------------->|
  |<----------------------|                           |
  |                                                   |
  | GET /jobs/{jobId}     |                           |
  |---------------------->|                           |
  | 200 PROCESSING        |                           |
  |<----------------------|                           |
  |                                                   | xử lý
  | GET /jobs/{jobId}     |                           |
  |---------------------->|                           |
  | 200 SUCCEEDED         |<--------------------------|
  |<----------------------|                           |
  |                                                   |
```

Trạng thái thực tế tùy hợp đồng API, nhưng thường có thể phân nhóm:

| Nhóm | Trạng thái ví dụ | Cách xử lý trong test |
|---|---|---|
| Chờ xử lý | `QUEUED`, `PENDING`, `ACCEPTED` | Tiếp tục chờ trong deadline. |
| Đang xử lý | `RUNNING`, `PROCESSING` | Tiếp tục chờ; có thể ghi nhận tiến độ. |
| Thành công | `SUCCEEDED`, `COMPLETED`, `READY` | Dừng chờ và xác minh kết quả cuối. |
| Thất bại | `FAILED`, `REJECTED`, `CANCELLED` | Dừng ngay và báo lỗi nghiệp vụ. |
| Không xác định | ID không tồn tại, trạng thái ngoài hợp đồng | Dừng hoặc phân loại theo contract; không chờ mù quáng. |

Không coi mọi trạng thái khác `SUCCEEDED` là trạng thái đang chờ. Nếu job đã `FAILED`, polling tiếp tới timeout chỉ làm mất thông tin nguyên nhân thật.

## 4. Thiết kế polling loop có deadline

Một polling loop cơ bản có các bước:

1. Tạo deadline từ thời điểm bắt đầu và timeout tổng.
2. Gọi endpoint hoặc đọc nguồn dữ liệu để lấy trạng thái mới nhất.
3. Nếu điều kiện thành công đạt, trả kết quả.
4. Nếu trạng thái là lỗi kết thúc, báo lỗi ngay.
5. Nếu lỗi có thể thử lại hoặc trạng thái vẫn đang xử lý, tính thời gian còn lại.
6. Chờ không lâu hơn poll interval và deadline còn lại.
7. Lặp lại cho tới khi đạt điều kiện hoặc hết thời gian.

Pseudo-code:

```text
deadline = monotonic_now() + timeout
last_observation = none
attempts = 0

while monotonic_now() < deadline:
    remaining = deadline - monotonic_now()
    attempts += 1

    observation = read_condition(timeout <= remaining)
    last_observation = observation

    if observation indicates success:
        return observation

    if observation indicates terminal failure:
        fail immediately with observation

    remaining = deadline - monotonic_now()
    if remaining <= 0:
        break

    wait(min(next_poll_interval, remaining))

fail with timeout, attempts and last_observation
```

Điểm quan trọng là deadline không được khởi động lại sau mỗi lần poll. Nếu mỗi lần thử lại tạo timeout mới 10 giây, tổng thời gian có thể kéo dài không giới hạn.

### 4.1. Giới hạn thời gian của từng request

Giả sử còn 700 ms trong deadline nhưng HTTP client được cấu hình timeout 5 giây. Một lần poll có thể kéo dài quá giới hạn tổng. Trước khi gọi API, tính thời gian còn lại và đặt request timeout không vượt quá phần đó.

Nếu timeout của request xảy ra trước deadline, chỉ thử lại khi chính sách của test xác định lỗi đó là tạm thời. Nếu lỗi timeout là kết quả đang kiểm tra, ví dụ xác minh client xử lý provider không phản hồi, test phải kết thúc theo assertion đó thay vì tự retry.

### 4.2. Phân biệt lỗi tạm thời và lỗi kết thúc

Không bắt mọi exception rồi tiếp tục polling. Làm vậy có thể biến lỗi lập trình, lỗi xác thực hoặc sai endpoint thành timeout khó hiểu.

Một chính sách mẫu:

| Lỗi/response | Xử lý thường phù hợp |
|---|---|
| `200` với `QUEUED`/`PROCESSING` | Chờ tiếp. |
| `200` với `SUCCEEDED` | Thành công; kiểm tra kết quả cuối. |
| `200` với `FAILED` | Dừng ngay và báo lỗi job. |
| `404` cho job ID vừa tạo | Có thể là eventual consistency nếu contract cho phép; nếu không, dừng và báo lỗi. |
| `401`/`403` | Dừng ngay; cấu hình xác thực hoặc quyền sai. |
| `400`/`422` | Dừng ngay; request không hợp lệ hoặc bị từ chối. |
| `429` | Tôn trọng `Retry-After` nếu có và vẫn nằm trong deadline. |
| `502`/`503`/`504` | Chỉ thử lại nếu test policy coi đây là lỗi tạm thời. |
| Lỗi DNS/TCP | Phân loại theo mục tiêu; không mặc định bỏ qua mọi lỗi kết nối. |

Chính sách này phải dựa trên hợp đồng API và mục tiêu test. Ví dụ, test xác minh hệ thống xử lý `503` có thể muốn nhận lỗi ngay, trong khi test theo dõi một job có thể cho phép status endpoint tạm thời trả `503`.

## 5. Ví dụ Java với Awaitility

Awaitility là thư viện Java giúp diễn đạt việc chờ điều kiện bằng timeout và polling interval. Ví dụ sau chờ một đơn hàng chuyển sang `READY`:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;

import org.junit.jupiter.api.Test;

class OrderAsyncTest {
    @Test
    void waitsUntilOrderIsReady() {
        String orderId = submitOrder();

        await()
            .pollDelay(Duration.ZERO)
            .pollInterval(Duration.ofMillis(200))
            .atMost(Duration.ofSeconds(15))
            .untilAsserted(() -> {
                OrderStatus status = getOrderStatus(orderId);
                assertEquals("READY", status.value());
            });
    }
}
```

`untilAsserted` lặp lại assertion cho tới khi thành công hoặc hết timeout. Cách viết ngắn gọn này phù hợp khi mọi trạng thái chưa đạt assertion đều có thể tiếp tục chờ. Nếu trạng thái `FAILED` cần dừng ngay, nên đọc trạng thái rồi phân loại rõ ràng thay vì để assertion chờ tới timeout.

Ví dụ dùng điều kiện và dừng khi job thất bại:

```java
await()
    .pollDelay(Duration.ZERO)
    .pollInterval(Duration.ofMillis(200))
    .atMost(Duration.ofSeconds(15))
    .until(() -> {
        JobStatus status = getJobStatus(jobId);

        if (status.isFailed()) {
            throw new AssertionError(
                "Job failed: " + status.failureReason()
            );
        }

        return status.isSucceeded();
    });
```

Đoạn mã trên giả định `jobId` đã được tạo ở bước submit trước đó.

Trong dự án thực tế, cần xác nhận cách Awaitility xử lý exception trong điều kiện theo cấu hình sử dụng; không bật chế độ ignore exception rộng khiến lỗi terminal bị nuốt. Nếu cần phân loại exception có thể retry, cấu hình ignore đúng loại exception cụ thể.

Dependency test của Maven/Gradle cần dùng version Awaitility được dự án phê duyệt. Không để version động trong CI.

## 6. Ví dụ Java dùng monotonic deadline

Khi cần kiểm soát chính xác retry policy và diagnostics, có thể viết helper nhỏ. Ví dụ sau minh họa polling một status endpoint bằng Java HTTP Client:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

static HttpResponse<String> waitForCompleted(
        HttpClient client,
        URI statusUri,
        Duration totalTimeout) throws IOException, InterruptedException {

    long deadline = System.nanoTime() + totalTimeout.toNanos();
    long pollMillis = 200;
    String lastObservation = "no response";
    int attempts = 0;

    while (true) {
        long remainingNanos = deadline - System.nanoTime();
        if (remainingNanos <= 0) {
            throw new AssertionError(
                "Timed out waiting for job; attempts=" + attempts
                    + ", last=" + lastObservation
            );
        }

        long requestLimit = Duration.ofSeconds(2).toNanos();
        Duration requestTimeout = Duration.ofNanos(
            Math.min(remainingNanos, requestLimit)
        );

        HttpRequest request = HttpRequest.newBuilder(statusUri)
            .timeout(requestTimeout)
            .GET()
            .build();

        attempts++;
        HttpResponse<String> response;
        try {
            response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
            );
        } catch (HttpTimeoutException timeout) {
            lastObservation = "status request timed out";
            if (System.nanoTime() >= deadline) {
                throw new AssertionError(
                    "Deadline expired while reading job status", timeout
                );
            }
            continue; // Chỉ phù hợp nếu timeout đọc trạng thái được coi là transient.
        }

        lastObservation = "HTTP " + response.statusCode();

        if (response.statusCode() != 200) {
            throw new AssertionError(
                "Unexpected status response: " + lastObservation
            );
        }

        String state = parseJobState(response.body());
        lastObservation += ", state=" + state;
        if ("SUCCEEDED".equals(state)) {
            return response;
        }
        if ("FAILED".equals(state) || "CANCELLED".equals(state)) {
            throw new AssertionError(
                "Job reached terminal state " + state + ": " + lastObservation
            );
        }

        remainingNanos = deadline - System.nanoTime();
        if (remainingNanos <= 0) {
            break;
        }

        long sleepNanos = Math.min(
            TimeUnit.MILLISECONDS.toNanos(pollMillis),
            remainingNanos
        );
        TimeUnit.NANOSECONDS.sleep(sleepNanos);
    }

    throw new AssertionError(
        "Timed out waiting for job; attempts=" + attempts
            + ", last=" + lastObservation
    );
}
```

`parseJobState` đại diện cho parser JSON của dự án. Đoạn mã cố ý chỉ retry timeout khi đọc status endpoint; trong hệ thống thật, cần quyết định rõ có retry timeout đó hay xem là lỗi test. Nên redact body trước khi ghi vào thông báo nếu response có dữ liệu nhạy cảm. Ví dụ này minh họa cách giới hạn deadline; helper dùng chung cần thêm chính sách cho `429`, `5xx`, `Retry-After`, interruption và cancellation theo hợp đồng của dịch vụ.

Khi thread bị interrupt, không nên nuốt `InterruptedException`. Hãy để interrupt truyền ra hoặc khôi phục interrupt flag theo quy ước của framework để test runner có thể hủy công việc đúng cách.

## 7. Ví dụ JavaScript/TypeScript với Playwright

Playwright cung cấp `expect.poll` để chờ một biểu thức đạt giá trị mong đợi trong timeout. Ví dụ dùng `request` fixture kiểu `APIRequestContext`; `submitExport` là helper của dự án nhận context này và trả về job ID:

```typescript
import { test, expect } from '@playwright/test';

test('waits for an export job', async ({ request }) => {
  const jobId = await submitExport(request);

  await expect.poll(
    async () => {
      const response = await request.get(`/api/jobs/${jobId}`, {
        timeout: 1_000,
      });
      if (!response.ok()) {
        return `HTTP_${response.status()}`;
      }
      const body = await response.json();
      return body.status;
    },
    {
      message: `Job ${jobId} should complete`,
      timeout: 15_000,
      intervals: [100, 200, 500, 1_000],
    }
  ).toBe('SUCCEEDED');
});
```

Ví dụ này phù hợp khi các giá trị trả về chưa phải `SUCCEEDED` đều có thể tiếp tục poll. Nếu API có trạng thái terminal `FAILED` cần dừng ngay, dùng một wait helper tường minh có thể phân loại terminal state; không để assertion đợi hết timeout. `request.get` có timeout riêng để giới hạn một lần gọi. Với deadline nghiêm ngặt, helper cần tính thời gian còn lại trước mỗi request vì một poll cuối có thể bắt đầu khi thời gian tổng gần hết.

Không dùng một timeout lớn cho toàn bộ test mà không đặt timeout riêng cho API call. Nếu request đầu tiên treo lâu hơn thời gian chờ còn lại, test sẽ không thể kết thúc đúng deadline.

## 8. Eventual consistency và điều kiện đọc dữ liệu

Một command có thể ghi dữ liệu vào database chính, trong khi API đọc lấy dữ liệu từ replica, cache, search index hoặc read model cập nhật bất đồng bộ. Khi đó, command thành công không có nghĩa mọi read endpoint lập tức nhìn thấy thay đổi.

### 8.1. Xác định đúng nguồn quan sát

Trước khi viết wait condition, xác định nơi nào có thẩm quyền xác nhận trạng thái:

- Nếu test kiểm tra API command, xác minh response command và mã tài nguyên được trả về.
- Nếu test kiểm tra read model, poll đúng read endpoint mà người dùng sẽ truy cập.
- Nếu test kiểm tra event processing, xác minh kết quả do consumer tạo hoặc event acknowledgement.
- Nếu test kiểm tra database constraint, đọc từ database/schema được test sở hữu.

Không poll một cache không có cam kết freshness rồi kết luận hệ thống lỗi nếu cache chưa được invalidated theo hợp đồng. Cũng không truy vấn trực tiếp database để thay cho API nếu mục tiêu test là hành vi mà client nhìn thấy.

### 8.2. Correlation ID và version

Khi có thể, gắn request ID, job ID, event ID hoặc version vào điều kiện. Điều này giúp tránh đọc nhầm dữ liệu cũ hoặc kết quả của test run khác.

Ví dụ, thay vì chỉ chờ `status = READY`, có thể chờ đồng thời:

- `jobId` khớp job vừa tạo.
- `sourceRequestId` khớp request ID của test.
- `status = READY`.
- `resultVersion` lớn hơn hoặc bằng version của command.

Correlation ID cũng giúp nối log ở API gateway, worker, queue và database khi test hết thời gian.

### 8.3. Phân biệt eventual consistency với lỗi dữ liệu

Nếu trạng thái cũ còn xuất hiện trong một khoảng ngắn, điều đó có thể phù hợp với consistency model. Nhưng nếu dữ liệu sai, mất quan hệ hoặc chuyển sang terminal failure, polling không thể sửa lỗi đó.

Test cần xác định khoảng thời gian chấp nhận được dựa trên SLO hoặc hợp đồng hệ thống. Không chọn timeout tùy tiện chỉ để làm pipeline xanh. Khi timeout bị vượt thường xuyên, cần điều tra độ trễ và xem lại mục tiêu vận hành.

## 9. Chọn poll interval và backoff

Poll interval ảnh hưởng tới độ trễ phát hiện thành công và tải lên hệ thống.

- Interval quá ngắn làm tăng số request, log và tải database/API.
- Interval quá dài khiến test phản hồi chậm dù điều kiện đã đạt.
- Interval cố định dễ dự đoán và thường đủ cho job nội bộ nhanh.
- Exponential backoff giảm tải khi công việc kéo dài hoặc dịch vụ đang rate-limit.

Một lịch polling tăng dần có thể là 100 ms, 200 ms, 400 ms, 800 ms rồi giữ ở mức tối đa 1 giây. Cần cap interval và không vượt deadline tổng.

### 9.1. Exponential backoff

Công thức thường dùng:

\[
  delay_n = \min(base \times 2^n, maxDelay)
\]

Ví dụ `base = 100 ms`, `maxDelay = 1 s`. Mỗi lần chờ tăng dần nhưng không vượt mức tối đa.

Trong test, backoff không nhất thiết phải có jitter. Jitter hữu ích khi nhiều client thật cùng retry để tránh tạo đợt tải đồng bộ. Với test suite, dùng lịch cố định giúp tái lập dễ hơn; chỉ thêm jitter khi cần kiểm tra hành vi dưới concurrency và có cách ghi nhận lịch chờ.

### 9.2. Tôn trọng Retry-After

Nếu API trả `429 Too Many Requests` hoặc `503 Service Unavailable` cùng header `Retry-After`, client nên tuân thủ theo hợp đồng. Giá trị có thể biểu thị số giây hoặc HTTP date.

Nếu thời gian Retry-After vượt deadline còn lại, test nên dừng và báo timeout/blocked theo chính sách; không rút ngắn tùy tiện rồi tiếp tục gửi request trái với yêu cầu server.

### 9.3. Polling không phải retry command

Polling status endpoint là đọc trạng thái. Retry command tạo dữ liệu hoặc gây side effect là hành vi khác và có rủi ro cao hơn.

Nếu request `POST /orders` timeout ở phía client, không biết server đã tạo đơn hay chưa. Gửi lại POST có thể tạo đơn trùng. Chỉ retry command khi API hỗ trợ idempotency key hoặc cơ chế deduplication được xác nhận. Sau command, dùng ID trả về để poll trạng thái thay vì gửi lại command.

## 10. Timeout budget và phân tầng thời gian chờ

Một test có thể có nhiều deadline:

- Timeout kết nối HTTP.
- Timeout response cho từng request.
- Deadline chờ job hoàn tất.
- Timeout của test method.
- Timeout của test suite hoặc CI job.

Các giới hạn phải tương thích. Ví dụ, nếu test method timeout sau 20 giây, không nên đặt bounded wait 30 giây bên trong method. Nên chừa thời gian cho assertion cuối, lưu evidence và cleanup.

| Lớp | Ví dụ minh họa | Nguyên tắc |
|---|---:|---|
| Một HTTP request | 1–2 giây | Không để một poll chiếm hết deadline tổng. |
| Chờ job | 10–15 giây | Dựa vào đặc tính xử lý/SLO của job. |
| Test method | 20–25 giây | Lớn hơn bounded wait và có thời gian cleanup. |
| CI job | Vài phút hoặc theo pipeline | Bao phủ setup, toàn suite và thu thập report. |

Các con số chỉ là ví dụ, không phải mặc định cho mọi hệ thống. Timeout phải dựa trên thời gian xử lý bình thường, độ biến thiên trong môi trường CI và mục tiêu phát hiện lỗi.

## 11. Chờ event, message và webhook

Không phải mọi luồng bất đồng bộ đều có status endpoint. Một service có thể phát event vào broker, nhận webhook hoặc tạo message để consumer xử lý.

### 11.1. Chờ message theo correlation ID

Test có thể subscribe vào topic/queue kiểm thử, gửi command và chờ message có correlation ID tương ứng. Chỉ kết thúc khi nhận đúng message và xác minh payload/schema.

Không chờ “queue có ít nhất một message” nếu queue được chia sẻ; message đó có thể thuộc test khác. Dùng topic, consumer group, correlation ID hoặc routing key riêng cho test run.

### 11.2. Chờ webhook

Khi test provider gửi webhook tới ứng dụng, dựng endpoint receiver dành riêng cho test và dùng latch/queue để chờ callback trong deadline. Ghi nhận event ID, signature validation result và timestamp. Không dùng `sleep` trước khi kiểm tra inbox webhook.

Nếu webhook có thể gửi lặp, test cần xác minh idempotency: cùng event ID không tạo side effect trùng. Nếu callback đến trước khi test bắt đầu chờ, receiver phải lưu event để điều kiện có thể đọc được; không chỉ dùng tín hiệu chỉ nhận sau khi latch được tạo.

### 11.3. Chờ consumer xử lý

Nếu mục tiêu là kết quả cuối trong database, có thể poll một read API hoặc query được phép theo event ID. Nếu mục tiêu là consumer ack, dùng cơ chế quan sát ack/offset phù hợp. Không nhầm message đã được publish với message đã được xử lý.

### 11.4. Dùng event notification khi phù hợp

Event notification hoặc callback có thể giảm số lần poll và phát hiện nhanh hơn. Tuy nhiên, test vẫn cần deadline để tránh chờ vô hạn nếu event bị mất. Một mô hình tốt là nhận tín hiệu event rồi đọc lại trạng thái authoritative để xác nhận điều kiện, tránh coi tín hiệu đánh thức là bằng chứng cuối cùng.

## 12. Thiết kế wait helper dùng chung

Nếu nhiều test cần chờ cùng loại điều kiện, tạo helper có API rõ ràng thay vì sao chép vòng lặp và mỗi nơi xử lý timeout khác nhau.

Một helper nên nhận:

- Tên điều kiện hoặc mô tả tài nguyên đang chờ.
- Deadline/timeout tổng.
- Hàm đọc trạng thái.
- Predicate xác định thành công.
- Predicate hoặc exception xác định terminal failure.
- Chính sách retryable exception/status.
- Poll schedule hoặc interval.
- Callback thu thập diagnostics.

Helper nên trả lại observation cuối khi thành công. Khi timeout, exception cần bao gồm thời gian đã chờ, số lần poll và observation cuối. Không nên chỉ ném `Condition not met` mà không có ngữ cảnh.

### 12.1. Không che giấu assertion và lỗi lập trình

Nếu predicate ném `NullPointerException`, `ClassCastException` hoặc lỗi parse do code test, không nên mặc định coi đó là trạng thái chưa sẵn sàng và thử lại tới timeout. Chỉ retry những exception được định nghĩa rõ là tạm thời.

Nếu body response không parse được, đây có thể là defect của API hoặc test contract; chỉ retry khi response tạm thời chưa hoàn chỉnh được hợp đồng cho phép. Không bắt `Exception` chung rồi trả `false`.

### 12.2. Cancellation và interrupt

Khi test runner hủy test hoặc CI job bị dừng, wait helper phải dừng nhanh và giải phóng resource. Trong Java, giữ nguyên interrupt status hoặc truyền `InterruptedException` theo quy ước. Trong JavaScript, dùng `AbortSignal` nếu HTTP client hỗ trợ. Không tiếp tục polling sau khi test đã bị hủy.

### 12.3. Không chia sẻ state giữa các wait helper

Mỗi lần chờ nên có deadline, attempt counter và last observation riêng. Nếu dùng singleton helper có mutable fields chung, các test chạy song song có thể ghi đè trạng thái và báo sai kết quả.

## 13. Chẩn đoán khi hết thời gian chờ

Timeout là một kết quả có thông tin, không chỉ là “test chậm”. Khi hết deadline, thu thập đủ dữ liệu để xác định công việc chưa hoàn tất, endpoint không đọc được hay điều kiện được định nghĩa sai.

Thông tin hữu ích gồm:

- Test run ID, test case ID và worker ID.
- Job ID, request ID, event ID hoặc correlation ID.
- Thời điểm bắt đầu chờ và thời gian đã trôi qua.
- Số lần poll và lịch interval đã dùng.
- HTTP status, response body đã redact và latency từng request.
- Trạng thái cuối cùng quan sát được và timestamp của nó.
- Log API, worker, queue hoặc consumer liên quan.
- Retry-After, lỗi mạng và số lần gặp lỗi tạm thời.
- Cleanup đã chạy hay tài nguyên còn được giữ để điều tra.

Không ghi token, cookie, credential hoặc dữ liệu cá nhân không cần thiết. Nếu body có thông tin nhạy cảm, chỉ ghi field trạng thái, error code và ID cần thiết.

### 13.1. Phân loại timeout

| Quan sát cuối | Hướng điều tra |
|---|---|
| Job vẫn `QUEUED` | Worker chưa nhận, queue backlog hoặc routing sai. |
| Job vẫn `RUNNING` | Xử lý lâu, deadlock, phụ thuộc bên ngoài hoặc worker bị treo. |
| Job `SUCCEEDED` nhưng read API cũ | Eventual consistency, cache invalidation hoặc đọc sai replica. |
| Status API liên tục `503` | Service health, rate limit nội bộ hoặc dependency outage. |
| Không có job ID sau command | Command chưa được chấp nhận hoặc response bị mất; kiểm tra idempotency và request trace. |
| Event không đến nhưng job hoàn tất | Consumer/subscription sai hoặc test chờ sai loại event. |
| Điều kiện đạt sau deadline | Timeout budget thấp hoặc độ trễ hệ thống vượt SLO. |

### 13.2. Lưu observation cuối cùng

Đừng chỉ lưu response đầu tiên hoặc cuối cùng. Với lỗi khó tái hiện, có thể lưu một số observation có giới hạn: lần đầu, mỗi lần trạng thái thay đổi và lần cuối. Giới hạn kích thước log để tránh làm artifact CI quá lớn.

## 14. Những anti-pattern cần tránh

| Anti-pattern | Vì sao không ổn | Cách thay thế |
|---|---|---|
| `sleep(10s)` rồi assert | Lãng phí thời gian và vẫn có thể thiếu. | Poll condition với deadline. |
| Tăng sleep khi test fail | Che giấu nguyên nhân và làm suite chậm. | Thu thập latency, trạng thái và xác định điều kiện đúng. |
| Poll vô hạn | Có thể treo worker/CI. | Deadline tổng và timeout request. |
| Reset deadline mỗi lần retry | Tổng thời gian không còn giới hạn. | Một deadline monotonic cho toàn bộ vòng chờ. |
| Retry mọi exception | Nuốt lỗi lập trình, auth hoặc contract. | Allowlist lỗi transient. |
| Coi mọi trạng thái chưa thành công là pending | Bỏ qua terminal failure. | Phân loại state machine rõ ràng. |
| Gửi lại POST khi chưa biết kết quả | Có thể tạo dữ liệu trùng. | Idempotency key và poll theo resource ID. |
| Poll quá dày | Tạo tải phụ và rate limit. | Chọn interval/backoff phù hợp. |
| Chỉ chờ queue có message | Có thể nhận message của test khác. | Correlation ID hoặc queue riêng. |
| Timeout lớn hơn timeout test/CI | Runner kết thúc trước wait helper. | Phân tầng timeout và chừa thời gian cleanup. |
| Chỉ log “condition false” | Khó điều tra. | Ghi attempt, elapsed time, last state và correlation ID. |

## 15. Ví dụ thiết kế test cho export bất đồng bộ

Giả sử API tạo file export trả về `202 Accepted` và `jobId`. Test cần xác minh file được tạo, metadata hoàn tất và file có thể tải xuống.

**Bước 1: Gửi command một lần**

```http
POST /v1/exports
Idempotency-Key: run-1842-export-01
Content-Type: application/json

{"format":"CSV","filter":{"status":"PAID"}}
```

Xác minh response `202`, lưu `jobId` và request ID. Không gửi lại POST chỉ vì job chưa hoàn thành.

**Bước 2: Chờ trạng thái terminal trong deadline**

Poll `GET /v1/exports/{jobId}` với timeout tổng 30 giây và request timeout 2 giây. Các trạng thái `QUEUED`/`RUNNING` tiếp tục chờ; `FAILED` dừng ngay; `SUCCEEDED` chuyển sang bước xác minh.

**Bước 3: Xác minh kết quả cuối**

- `jobId` khớp command ban đầu.
- `status = SUCCEEDED`.
- `fileId` không rỗng.
- `completedAt` có giá trị.
- Metadata phản ánh filter và định dạng đã yêu cầu.
- Download endpoint trả file đúng content type và nội dung có thể đọc.

**Bước 4: Khi timeout**

Lưu job ID, trạng thái cuối, số lần poll, request latency, correlation ID và log worker. Nếu job còn chạy, giữ file tạm hoặc job record theo retention phục vụ điều tra rồi cleanup sau thời gian được quy định.

**Bước 5: Cleanup**

Xóa export file và job thuộc run sau khi evidence cần thiết đã được lưu. Cleanup theo `jobId`/run ID; không xóa export của test khác.

## 16. Checklist review bounded wait

### Điều kiện và deadline

- [ ] Điều kiện thành công có thể quan sát và gắn với tài nguyên của test.
- [ ] State machine phân biệt pending, success và terminal failure.
- [ ] Deadline tổng được tính bằng monotonic clock.
- [ ] Deadline không bị reset sau mỗi lần poll.
- [ ] Timeout của mỗi request không vượt thời gian còn lại.
- [ ] Timeout của wait nhỏ hơn timeout test method và CI job.

### Polling và retry

- [ ] Poll interval phù hợp với latency và tải của service.
- [ ] Có cap/backoff nếu công việc kéo dài hoặc bị rate-limit.
- [ ] Chỉ retry lỗi được xác định là transient.
- [ ] Tôn trọng `Retry-After` khi hợp đồng yêu cầu.
- [ ] Không retry command gây side effect nếu thiếu idempotency.
- [ ] Không nuốt interrupt/cancellation.

### Bằng chứng và cô lập

- [ ] Có job/request/event/correlation ID.
- [ ] Timeout report ghi elapsed time, attempts và last observation.
- [ ] Log/response được redact dữ liệu nhạy cảm.
- [ ] Queue/event được lọc theo correlation ID hoặc namespace riêng.
- [ ] Cleanup giới hạn theo run và giữ evidence cần thiết.
- [ ] Có kiểm thử cho terminal failure, timeout và trạng thái thành công.

## 17. Duy trì bounded wait trong CI/CD

Đặt timeout và polling policy ở helper dùng chung hoặc test configuration có version, thay vì để mỗi test tự chọn một khoảng sleep. Theo dõi phân bố thời gian hoàn tất của job, số lần poll, số timeout và số lần gặp lỗi tạm thời. Những số liệu này giúp phân biệt test có timeout quá ngắn với service đang suy giảm.

Khi thay đổi worker, queue, retry policy hoặc read model, rà soát lại điều kiện quan sát và timeout budget. Nếu thời gian hoàn tất tăng liên tục, xử lý như tín hiệu vận hành cần điều tra thay vì tăng timeout vô hạn. Nếu test timeout nhưng job vẫn hoàn tất sau đó, lưu job ID và trace để xác định bottleneck.

Chờ theo điều kiện có giới hạn giúp test dừng ngay khi hệ thống đạt trạng thái mong đợi, đồng thời bảo đảm không chờ vô hạn. Khi deadline, retry policy, terminal state và diagnostics được định nghĩa rõ, kiểm thử API và bất đồng bộ sẽ nhanh hơn, ít flaky hơn và cung cấp bằng chứng đủ để truy vết trong CI/CD.
