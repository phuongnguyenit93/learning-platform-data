# Chờ điều kiện có giới hạn thay vì giả định thời gian sleep

Kiểm thử bất đồng bộ thường phải chờ một việc xảy ra sau khi test gửi yêu cầu: job được xử lý, message được tiêu thụ, dữ liệu xuất hiện trong database, giao diện cập nhật hoặc trạng thái chuyển sang hoàn tất. Một cách làm dễ viết nhưng thiếu tin cậy là sleep một khoảng thời gian cố định rồi kiểm tra. Nếu hệ thống chậm hơn khoảng sleep, test thất bại dù chức năng có thể hoàn tất đúng sau đó. Nếu hệ thống nhanh hơn, test vẫn lãng phí thời gian chờ.

Thay vì đoán hệ thống cần bao lâu, hãy **chờ một điều kiện có giới hạn thời gian**. Test liên tục hoặc theo tín hiệu đồng bộ hóa để quan sát điều kiện, dừng ngay khi điều kiện đúng và thất bại rõ ràng khi hết thời hạn. Cách làm này vừa tránh chờ lâu không cần thiết, vừa tạo một giới hạn để test không treo vô hạn.

Chờ có giới hạn không có nghĩa là lặp vô tận đến khi test xanh. Điều kiện phải được xác định trước, thời hạn phải hợp lý, việc kiểm tra phải có thể quan sát và kết quả timeout phải cung cấp đủ bằng chứng để điều tra. Bài học này trình bày cách thay sleep tùy tiện bằng polling có deadline, event hoặc synchronization primitive, cách kiểm soát đồng hồ và cancellation, và cách thiết kế test ổn định cho hệ thống cuối cùng nhất quán.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao sleep cố định thường tạo test chậm và flaky.
- Viết điều kiện chờ có deadline thay vì chờ một khoảng thời gian đoán trước.
- Phân biệt thời gian chờ của một lần thao tác với deadline của toàn bộ test.
- Dùng monotonic clock để đo thời lượng và tính thời gian còn lại.
- Chọn polling interval phù hợp và tránh busy-wait.
- Ưu tiên event, callback, future, latch hoặc condition khi có tín hiệu đáng tin cậy.
- Xử lý timeout, cancellation, retry và lỗi tạm thời theo hợp đồng.
- Thiết kế assertion cho trạng thái cuối cùng nhất quán và tác vụ nền.
- Ghi lại trạng thái cuối, số lần kiểm tra và nguyên nhân timeout.
- Tránh các lỗi race condition, kiểm tra điều kiện sai và timeout quá rộng.

## 1. Vì sao sleep cố định không đáng tin cậy?

Sleep làm luồng kiểm thử tạm dừng trong một khoảng thời gian. Nó không chứng minh điều kiện cần thiết đã xảy ra.

Ví dụ:

~~~javascript
await submitAssignment();
await sleep(2000);
expect(await getAssignmentStatus()).toBe("PROCESSED");
~~~

Test giả định rằng xử lý luôn hoàn tất trong hai giây. Giả định này có thể sai khi:

- CI đang tải cao hoặc máy chạy test chậm.
- Worker phải chờ message trong queue.
- Database cần thời gian đồng bộ hoặc tạo index.
- Dịch vụ bên ngoài phản hồi chậm.
- Một test khác đang dùng chung tài nguyên.
- Lần chạy đầu cần khởi tạo cache hoặc kết nối.

Nếu xử lý hoàn tất sau 2,1 giây, test thất bại. Nếu xử lý hoàn tất sau 100 mili giây, test vẫn chờ thêm 1,9 giây.

### 1.1. Sleep không đồng bộ hóa hai thành phần

Một khoảng sleep chỉ làm chậm test. Nó không tạo quan hệ happens-before giữa test và worker. Test không biết worker đã nhận yêu cầu, đã bắt đầu xử lý hay đang bị kẹt.

Thời gian trôi qua cũng không bảo đảm trạng thái đã thay đổi. Nếu message bị dead-letter hoặc worker dừng, sleep lâu hơn chỉ làm test chậm thêm.

### 1.2. Hai kiểu lỗi do sleep

| Cách đặt sleep | Hậu quả |
|---|---|
| Quá ngắn | Test thất bại ngẫu nhiên khi môi trường chậm |
| Quá dài | Test chậm, suite tốn thời gian và phản hồi lỗi muộn |
| Dùng nhiều sleep nối tiếp | Tổng thời gian lớn và khó biết bước nào bị chậm |
| Sleep rồi kiểm tra một lần | Bỏ lỡ điều kiện vừa xảy ra sau thời điểm kiểm tra hoặc trạng thái trung gian |
| Sleep cố định trong vòng lặp | Có thể chờ quá lâu hoặc tạo tải truy vấn không cần thiết |

Sleep vẫn có chỗ dùng khi chính thời gian là điều cần kiểm tra, ví dụ xác minh một giới hạn rate limit hoặc thời gian debounce. Nhưng ngay cả khi đó, nên điều khiển đồng hồ hoặc dùng cơ chế đồng bộ hóa phù hợp thay vì tùy tiện tạm dừng test.

## 2. Chờ một điều kiện có giới hạn

Một thao tác chờ điều kiện (condition wait) lặp việc quan sát một predicate cho đến khi:

1. Predicate trả về true: điều kiện đã đạt, test tiếp tục.
2. Deadline hết: test thất bại với timeout.
3. Predicate phát sinh lỗi không thể phục hồi: test thất bại ngay.
4. Test bị hủy: thao tác chờ dừng và giải phóng tài nguyên theo hợp đồng.

Mô hình khái quát:

~~~text
deadline = monotonicNow() + timeout

repeat:
    state = observe()
    if condition(state):
        return state

    remaining = deadline - monotonicNow()
    if remaining <= 0:
        fail with timeout and last observed state

    wait for min(pollInterval, remaining)
~~~

Khác biệt quan trọng là deadline được tính một lần. Mỗi vòng lặp chỉ sử dụng thời gian còn lại. Nếu đặt lại timeout đầy đủ sau mỗi lần kiểm tra, tổng thời gian có thể vượt xa giới hạn dự kiến.

### 2.1. Predicate phải mô tả điều kiện cần

Predicate là biểu thức xác định khi nào test có thể tiếp tục. Nó cần:

- Kiểm tra đúng trạng thái thuộc yêu cầu.
- Trả về kết quả rõ ràng.
- Có thể quan sát an toàn nhiều lần.
- Không tạo tác dụng phụ ngoài chủ đích.
- Không phụ thuộc vào một giá trị tạm thời không ổn định.

Ví dụ, nếu mục tiêu là chờ xử lý bài nộp hoàn tất, predicate nên kiểm tra trạng thái nghiệp vụ đã là Processed và kết quả được lưu, không chỉ kiểm tra HTTP request đã trả về hoặc spinner đã biến mất.

### 2.2. Điều kiện thành công và điều kiện thất bại

Một số trạng thái là tạm thời, một số là terminal:

| Trạng thái quan sát | Cách xử lý thường gặp |
|---|---|
| QUEUED | Tiếp tục chờ |
| RUNNING | Tiếp tục chờ |
| PROCESSED | Thành công nếu dữ liệu kết quả đã sẵn sàng |
| FAILED | Thất bại ngay nếu hợp đồng xác định đây là trạng thái cuối |
| CANCELLED | Thất bại hoặc kết quả hủy theo mục tiêu test |
| Không tìm thấy | Có thể là tạm thời ngay sau khi tạo, hoặc lỗi terminal tùy hợp đồng |

Không nên chờ đến hết timeout khi hệ thống đã báo một trạng thái thất bại cuối cùng. Predicate hoặc vòng chờ cần phân biệt “chưa xong” với “không thể thành công”.

### 2.3. Chờ có giới hạn phải có kết quả xác định

Một helper chờ tốt trả về trạng thái đã đạt hoặc ném lỗi timeout có ngữ cảnh. Nó không được âm thầm trả null, mặc định thành công hoặc tiếp tục chạy sau deadline.

Khi timeout, thông báo nên cho biết:

- Điều kiện nào chưa đạt.
- Deadline hoặc timeout cấu hình.
- Giá trị quan sát cuối cùng.
- Số lần kiểm tra.
- ID tác vụ, request hoặc correlation ID.
- Lỗi quan sát gần nhất nếu có.

## 3. Deadline và monotonic clock

Đo thời lượng cần đồng hồ đơn điệu (monotonic clock). Đồng hồ này tiến về phía trước theo thời gian chạy và không bị điều chỉnh bởi đồng bộ giờ hệ thống hoặc thay đổi múi giờ.

Đồng hồ lịch (wall clock) có thể nhảy tiến hoặc lùi khi hệ điều hành đồng bộ thời gian, người quản trị thay đổi giờ hoặc cấu hình múi giờ thay đổi. Vì vậy, không nên tính timeout bằng cách trừ hai timestamp lịch nếu nền tảng cung cấp monotonic clock.

### 3.1. Tính deadline một lần

~~~javascript
const deadline = performance.now() + timeoutMs;

while (true) {
  const state = await observeState();
  if (isReady(state)) return state;

  const remaining = deadline - performance.now();
  if (remaining <= 0) {
    throw new Error("Timed out waiting for ready state");
  }

  await delay(Math.min(pollIntervalMs, remaining));
}
~~~

Trong ví dụ, performance.now() được dùng làm nguồn thời gian đơn điệu trong môi trường hỗ trợ. Không dùng Date.now() để đo thời lượng nếu đồng hồ hệ thống có thể bị điều chỉnh.

### 3.2. Timeout của một thao tác và deadline tổng

Một test có thể gồm nhiều bước bất đồng bộ. Nếu mỗi bước được cấp timeout riêng mà không có deadline tổng, thời gian toàn test có thể vượt xa dự kiến.

Ví dụ:

- Chờ job được nhận: tối đa 5 giây.
- Chờ job hoàn tất: tối đa 20 giây.
- Chờ dữ liệu đọc được: tối đa 5 giây.

Nếu mỗi bước bắt đầu lại timeout đầy đủ, tổng có thể lên đến 30 giây cộng overhead. Nếu test có deadline tổng 25 giây, mỗi bước cần nhận thời gian còn lại từ deadline chung.

### 3.3. Truyền deadline thay vì reset timeout

Khi một thao tác gọi nhiều helper, truyền deadline tuyệt đối hoặc remaining budget:

~~~text
testDeadline = monotonicNow() + 25 seconds

waitUntilAccepted(deadline = testDeadline)
waitUntilProcessed(deadline = testDeadline)
waitUntilReadable(deadline = testDeadline)
~~~

Mỗi helper tự tính thời gian còn lại. Cách này giúp toàn bộ quy trình tuân theo một giới hạn chung.

### 3.4. Timeout không phải thời gian thực chính xác

Một timeout 5 giây thường là giới hạn mục tiêu, không phải bảo đảm hàm sẽ kết thúc chính xác tại mili giây thứ 5000. Scheduler, GC, tải máy và thời gian thực thi callback có thể làm thao tác trả về muộn hơn một chút.

Test nên dùng ngưỡng đủ thực tế, đồng thời có timeout tổng của test runner để ngăn treo vô hạn. Đừng dùng timeout quá nhỏ khiến test nhạy với nhiễu môi trường; cũng đừng dùng timeout quá lớn để che giấu xử lý bị chậm.

## 4. Chọn polling interval

Polling là việc kiểm tra predicate theo chu kỳ. Khoảng giữa hai lần kiểm tra gọi là polling interval.

### 4.1. Interval quá ngắn

- Tạo nhiều request đọc trạng thái.
- Tăng tải database, API hoặc service.
- Tốn CPU và có thể làm hệ thống chậm hơn.
- Tạo cạnh tranh với tác vụ đang được kiểm thử.

### 4.2. Interval quá dài

- Phát hiện điều kiện muộn.
- Test mất thêm thời gian dù trạng thái đã sẵn sàng.
- Có thể vượt deadline dù điều kiện vừa đạt trước đó.

### 4.3. Chọn interval theo chi phí quan sát

Nếu predicate đọc một biến trong bộ nhớ, có thể kiểm tra thường xuyên hơn. Nếu predicate gọi API hoặc truy vấn database, nên dùng khoảng cách lớn hơn để tránh tạo tải.

Không có một interval phù hợp cho mọi test. Hãy cân nhắc:

- Độ trễ bình thường của hệ thống.
- Chi phí của thao tác quan sát.
- Mức độ chính xác cần phát hiện.
- Tải CI và khả năng chạy song song.
- Thời hạn nghiệp vụ hoặc SLO.

### 4.4. Backoff khi cần

Với dependency bên ngoài hoặc API bị giới hạn tốc độ, có thể tăng dần khoảng cách polling:

~~~text
interval = initialInterval

while before deadline:
    observe condition
    if ready: return
    wait min(interval, remaining)
    interval = min(interval * multiplier, maxInterval)
~~~

Backoff giúp giảm tải khi chờ lâu. Trong test, cần giữ giới hạn tối đa và deadline rõ ràng. Jitter thường hữu ích khi nhiều client cùng polling để tránh đồng bộ tải; với test đơn lẻ và dữ liệu xác định, có thể không cần jitter vì nó làm thời gian khó tái lập hơn.

### 4.5. Polling phải có giới hạn số lần hoặc thời gian

Deadline là giới hạn chính. Có thể thêm maxAttempts để bảo vệ khi clock hoặc helper bị cấu hình sai. Nếu dùng cả hai, cần nói rõ điều kiện nào kết thúc trước.

Không dùng vòng lặp chờ vô hạn. Không dùng busy-wait liên tục không có yield hoặc sleep nhỏ, vì nó có thể chiếm CPU và ngăn chính tác vụ cần hoàn tất được chạy.

## 5. Ưu tiên tín hiệu đồng bộ hóa khi có thể

Polling là lựa chọn thực tế khi chỉ có thể quan sát trạng thái qua API hoặc database. Nếu thành phần cung cấp tín hiệu hoàn tất đáng tin cậy, nên dùng tín hiệu đó thay cho truy vấn lặp.

Các cơ chế thường gặp:

- Promise hoặc Future hoàn tất.
- Callback hoặc event.
- Latch, semaphore hoặc barrier.
- Condition variable.
- Message acknowledgement.
- WebSocket hoặc server-sent event.
- Hook kiểm thử được phát khi trạng thái thay đổi.

### 5.1. Await Future hoặc Promise

Nếu API trả Promise đại diện cho công việc hoàn tất, hãy await chính Promise đó với timeout. Không cần sleep rồi hỏi trạng thái nếu Promise là hợp đồng hoàn tất.

~~~javascript
const result = await withTimeout(
  processAssignment(input),
  10_000
);
expect(result.status).toBe("PROCESSED");
~~~

withTimeout trong ví dụ là helper giả định. Cần bảo đảm timeout không để lại tác vụ nền không được quản lý. Promise.race với một timer chỉ dừng việc chờ của caller; nó không tự hủy công việc gốc.

### 5.2. Latch hoặc barrier

Trong kiểm thử đa luồng, latch có thể báo rằng một hoặc nhiều tác vụ đã tới điểm cần đồng bộ. Barrier cho phép nhiều tác vụ chờ nhau trước khi tiếp tục.

Ví dụ:

1. Khởi chạy hai worker.
2. Mỗi worker báo đã sẵn sàng qua latch.
3. Test chờ latch với timeout.
4. Test giải phóng barrier để hai worker thực hiện đồng thời.
5. Test chờ hoàn tất và kiểm tra bất biến.

Không thay synchronization primitive bằng sleep để hy vọng hai thread đã tới cùng một điểm.

### 5.3. Condition variable

Condition variable cho phép một thread ngủ cho tới khi điều kiện được báo thay đổi. Luôn kiểm tra predicate trong vòng lặp vì wakeup có thể là spurious hoặc điều kiện đã thay đổi trước khi thread lấy được lock.

Mô hình:

~~~text
lock
while not predicate:
    wait(condition, deadline)
unlock
~~~

Condition variable cần đi cùng mutex hoặc cơ chế đồng bộ đúng của ngôn ngữ. Không gọi notify trước khi trạng thái được cập nhật theo quy tắc đồng bộ.

### 5.4. Tránh race giữa đăng ký listener và kiểm tra trạng thái

Một lỗi phổ biến:

1. Kiểm tra trạng thái chưa hoàn tất.
2. Tác vụ hoàn tất và phát event.
3. Test mới đăng ký listener.
4. Test chờ event mãi đến timeout.

Để tránh bỏ lỡ event, có thể:

- Đăng ký listener trước rồi kiểm tra lại trạng thái.
- Dùng API cung cấp wait-for-condition nguyên tử.
- Dùng sequence number hoặc cursor để nhận event từ vị trí đã biết.
- Dùng một nguồn trạng thái có thể đọc lại sau khi subscribe.

Luôn có timeout để xử lý trường hợp tín hiệu không đến.

## 6. Ví dụ helper waitUntil có deadline

Một helper tổng quát nên nhận predicate, timeout, polling interval và thông tin mô tả. Nó cần trả về giá trị đã thỏa điều kiện để tránh gọi lại quan sát sau khi chờ.

~~~typescript
type WaitOptions = {
  timeoutMs: number;
  intervalMs: number;
  description: string;
};

async function waitUntil<T>(
  observe: () => Promise<T>,
  predicate: (value: T) => boolean,
  options: WaitOptions
): Promise<T> {
  const deadline = performance.now() + options.timeoutMs;
  let attempts = 0;
  let lastValue: T | undefined;
  let lastError: unknown;

  while (true) {
    attempts += 1;

    try {
      lastValue = await observe();
      lastError = undefined;
      if (predicate(lastValue)) return lastValue;
    } catch (error) {
      lastError = error;
    }

    const remaining = deadline - performance.now();
    if (remaining <= 0) {
      throw new Error(
        "Timed out waiting for " + options.description +
        "; attempts=" + attempts +
        "; lastValue=" + JSON.stringify(lastValue) +
        "; lastError=" + String(lastError)
      );
    }

    await new Promise(resolve =>
      setTimeout(resolve, Math.min(options.intervalMs, remaining))
    );
  }
}
~~~

Đây là ví dụ minh họa, không phải helper dùng trực tiếp cho mọi môi trường. Cần điều chỉnh:

- Không nên nuốt mọi exception. Chỉ retry lỗi được xác định là tạm thời; lỗi xác thực, lỗi lập trình hoặc lỗi terminal phải fail ngay.
- Nếu observe có thể treo lâu hơn deadline, cần timeout riêng hoặc truyền AbortSignal để hủy thao tác quan sát.
- JSON.stringify có thể thất bại với circular object hoặc lộ dữ liệu nhạy cảm; thông báo timeout nên dùng formatter an toàn.
- Nếu predicate có thể ném lỗi, xác định lỗi đó là lỗi test cần fail ngay hay trạng thái tạm thời.
- Nếu timeout được truyền từ test runner, cần tránh tạo nhiều deadline cạnh tranh.

### 6.1. Phân loại lỗi quan sát

Ví dụ API đọc trạng thái có thể trả:

| Lỗi | Xử lý |
|---|---|
| 404 ngay sau khi tạo job | Có thể tạm thời nếu hệ thống có độ trễ xuất hiện |
| 401 hoặc 403 | Thường fail ngay vì cấu hình quyền sai |
| 429 | Có thể chờ theo Retry-After và deadline |
| 5xx tạm thời | Retry có giới hạn nếu hợp đồng cho phép |
| Schema response sai | Fail ngay; không che bằng polling |
| Network timeout | Có thể retry quan sát, nhưng phải ghi nhận và giới hạn |

Không biến mọi lỗi thành “chưa sẵn sàng”. Điều đó có thể khiến test che giấu defect cho tới khi timeout.

## 7. Ví dụ: chờ xử lý bài nộp bất đồng bộ

Giả sử API nộp bài trả về ngay một submission ID và trạng thái QUEUED. Worker nền xử lý tệp rồi cập nhật trạng thái thành PROCESSED hoặc FAILED.

### 7.1. Test không tốt

~~~javascript
const response = await submitFile(file);
await sleep(5000);
const submission = await getSubmission(response.id);
expect(submission.status).toBe("PROCESSED");
~~~

Test này giả định mọi tệp hoàn tất trong năm giây. Nó không phân biệt worker chưa chạy, đang xử lý, thất bại hoặc message bị mất.

### 7.2. Test chờ có giới hạn

~~~javascript
const response = await submitFile(file);

const submission = await waitUntil(
  () => getSubmission(response.id),
  value => value.status === "PROCESSED",
  {
    timeoutMs: 15_000,
    intervalMs: 250,
    description: "submission " + response.id + " to be processed"
  }
);

expect(submission.fileHash).toBe(expectedHash);
expect(submission.processedAt).toBeDefined();
~~~

Trong triển khai thực tế, nếu trạng thái chuyển thành FAILED thì helper nên kết thúc ngay với thông tin lỗi thay vì tiếp tục polling đến hết 15 giây.

### 7.3. Predicate có trạng thái terminal

~~~text
observe submission:
    if status == PROCESSED:
        return success(submission)
    if status == FAILED:
        fail immediately with failureCode and details
    if status in [QUEUED, RUNNING]:
        continue waiting
    otherwise:
        fail because state is unknown
~~~

Sau khi trạng thái PROCESSED xuất hiện, test cần kiểm tra dữ liệu đã lưu thực sự có thể đọc được nếu hợp đồng yêu cầu. Không chỉ dựa vào một cờ trạng thái nếu việc ghi dữ liệu và cập nhật trạng thái không nguyên tử.

## 8. Chờ điều kiện trên giao diện người dùng

UI thay đổi bất đồng bộ do request, render, animation hoặc cập nhật state. Sleep cố định thường khiến UI test flaky.

### 8.1. Chờ phần tử xuất hiện

Ưu tiên API của framework như waitFor, expect(locator).toBeVisible hoặc cơ chế tương đương:

~~~javascript
await page.getByRole("button", { name: "Nộp bài" }).click();
await expect(page.getByText("Đã nộp bài")).toBeVisible();
~~~

Assertion có cơ chế retry và timeout sẽ tiếp tục kiểm tra cho tới khi điều kiện đúng hoặc hết hạn.

### 8.2. Chờ phần tử biến mất

Nếu mục tiêu là spinner biến mất, cần hiểu điều đó có nghĩa gì. Spinner có thể biến mất khi request kết thúc nhưng dữ liệu chưa được lưu. Nếu yêu cầu là bài nộp đã xử lý, hãy chờ trạng thái nghiệp vụ hoặc nội dung kết quả.

### 8.3. Chờ request hoặc response

Nếu thao tác phải gửi một request cụ thể, đăng ký chờ response trước khi click để tránh race:

~~~javascript
const responsePromise = page.waitForResponse(
  response => response.url().includes("/submissions") &&
              response.request().method() === "POST"
);

await page.getByRole("button", { name: "Nộp bài" }).click();
const response = await responsePromise;
expect(response.status()).toBe(202);
~~~

Sau đó vẫn cần chờ xử lý nền nếu API trả 202 Accepted. Response 202 chỉ xác nhận đã nhận yêu cầu, không chứng minh tác vụ đã hoàn tất.

### 8.4. Tránh chờ selector quá rộng

Chờ một dòng chữ chung như “Success” có thể khớp với thông báo cũ hoặc thành phần khác. Hãy dùng locator gắn với đối tượng và trạng thái cần kiểm tra, ví dụ submission ID hoặc vùng chi tiết của bài nộp vừa tạo.

## 9. Chờ eventual consistency

Trong hệ thống phân tán, một thao tác ghi có thể hoàn tất ở một thành phần trước khi dữ liệu xuất hiện ở thành phần đọc. Đây là eventual consistency.

Ví dụ:

1. API ghi một bản ghi vào primary.
2. Read replica chưa nhận dữ liệu.
3. Search index chưa được cập nhật.
4. Consumer nhận event và cập nhật projection.

Test đọc ngay từ search API có thể thấy dữ liệu chưa xuất hiện dù thao tác ghi đã thành công.

### 9.1. Xác định trạng thái nào phải chờ

Phân biệt:

- Ghi đã commit.
- Event đã được publish.
- Event đã được consume.
- Projection đã được cập nhật.
- Search index đã phản ánh dữ liệu.
- UI đã tải và hiển thị dữ liệu.

Mỗi mốc có thể có hợp đồng thời gian khác nhau. Chờ “dữ liệu xuất hiện ở mọi nơi” có thể không cần thiết nếu test chỉ xác minh API ghi.

### 9.2. Chờ theo đúng nguồn dữ liệu

Nếu test xác minh job consumer cập nhật projection, hãy chờ projection cụ thể. Nếu test xác minh event được phát, hãy quan sát broker hoặc event sink. Không dùng một nguồn đọc không liên quan rồi suy luận toàn bộ quy trình đã hoàn tất.

### 9.3. Deadline theo kỳ vọng hệ thống

Chọn timeout dựa trên:

- Cam kết latency hoặc SLO.
- Thời gian xử lý thông thường.
- Độ trễ đồng bộ của môi trường test.
- Tải dự kiến và kích thước dữ liệu.
- Chi phí của test và tác động khi timeout.

Không tăng timeout tùy tiện mỗi khi test flaky. Trước tiên cần xác định nguyên nhân chậm và liệu nó có phản ánh regression hiệu năng.

## 10. Kiểm soát đồng hồ trong test

Một số test phụ thuộc thời gian như expiry, debounce, retry delay, scheduled job hoặc deadline. Dùng đồng hồ thật khiến test chậm và khó tái lập.

### 10.1. Inject Clock

Thay vì gọi trực tiếp thời gian hệ thống ở mọi nơi, có thể inject abstraction:

~~~typescript
interface Clock {
  now(): Date;
  monotonicNow(): number;
}
~~~

Trong production, implementation dùng clock của hệ thống. Trong test, fake clock cho phép tiến thời gian có chủ đích.

### 10.2. Wall clock và monotonic clock có mục đích khác nhau

- Wall clock dùng cho timestamp nghiệp vụ như createdAt, dueAt hoặc thời điểm hiển thị.
- Monotonic clock dùng để đo elapsed time, timeout và deadline.

Không dùng fake wall clock để kiểm tra elapsed timeout nếu code dùng monotonic clock khác. Test cần điều khiển đúng nguồn thời gian mà code thực sự sử dụng.

### 10.3. Fake timers

Fake timers cho phép tiến timer mà không phải chờ thời gian thực:

~~~javascript
vi.useFakeTimers();

const promise = scheduleReminder();
await vi.advanceTimersByTimeAsync(60_000);
await promise;

expect(sendReminder).toHaveBeenCalledTimes(1);
vi.useRealTimers();
~~~

Tên API tùy framework. Khi dùng fake timers:

- Dọn và khôi phục timer trong finally hoặc afterEach.
- Chú ý Promise microtask và timer macrotask có thể cần được flush riêng.
- Không giả định mọi thư viện hoặc I/O bên ngoài đều bị fake timer điều khiển.
- Nếu code dùng Date và performance, kiểm tra framework có fake cả hai nguồn hay không.
- Không để fake timer rò rỉ sang test kế tiếp.

### 10.4. Test expiry mà không sleep

Nếu session hết hạn sau 30 phút:

1. Tạo session tại thời điểm T.
2. Kiểm tra session còn hiệu lực trước deadline.
3. Tiến fake clock đến ngay trước deadline.
4. Xác minh session vẫn hợp lệ nếu hợp đồng dùng điều kiện đó.
5. Tiến đến đúng deadline.
6. Xác minh hành vi tại biên.
7. Tiến qua deadline và xác minh session bị từ chối.

Test này nhanh và tái lập hơn việc chờ 30 phút thật.

## 11. Timeout, retry và cancellation

Timeout giới hạn thời gian chờ. Retry quyết định có thử lại sau lỗi hay không. Cancellation cho phép caller yêu cầu dừng công việc. Ba khái niệm liên quan nhưng không thay thế nhau.

### 11.1. Timeout không tự hủy tác vụ

Nếu test dùng Promise.race giữa công việc và timer, Promise của công việc có thể vẫn tiếp tục sau khi timer thắng. Tác vụ nền có thể ghi dữ liệu hoặc phát event sau khi test đã kết thúc.

Để tránh:

- Dùng AbortSignal, cancellation token hoặc API hủy của dependency nếu có.
- Chờ tác vụ kết thúc hoặc xác minh nó đã được hủy.
- Dọn tài nguyên và listener.
- Dùng test data riêng để tác vụ trễ không ảnh hưởng test khác.
- Ghi nhận công việc vẫn chạy sau timeout nếu hợp đồng không cho phép.

### 11.2. Retry chỉ cho lỗi có thể thử lại

Không retry mọi lỗi:

- Timeout hoặc lỗi mạng tạm thời có thể retry theo hợp đồng.
- 429 có thể cần tôn trọng Retry-After.
- 5xx có thể tạm thời nhưng phải xét semantics của thao tác.
- 400 do dữ liệu sai thường không retry.
- 401/403 thường cần sửa xác thực hoặc quyền.
- Schema không hợp lệ thường là lỗi cần fail ngay.

Nếu thao tác có tác dụng phụ, retry cần idempotency hoặc đối soát để tránh lặp giao dịch.

### 11.3. Deadline phải bao gồm cả retry

Không đặt timeout đầy đủ cho từng lần retry nếu có deadline tổng. Ví dụ:

~~~text
deadline = monotonicNow() + 8 seconds

while before deadline:
    remaining = deadline - monotonicNow()
    call dependency with timeout <= remaining
    if success: return
    if error is not retryable: fail
    wait min(backoff, remaining)

fail with timeout and retry history
~~~

### 11.4. Cancellation trong lúc chờ

Khi test bị hủy:

- Dừng polling.
- Hủy request quan sát đang chạy nếu hỗ trợ.
- Gỡ event listener.
- Giải phóng latch hoặc resource.
- Không chuyển cancellation thành timeout chung.
- Không để tác vụ nền tiếp tục sửa dữ liệu test sau khi teardown.

## 12. Kiểm tra điều kiện phủ định

Chờ một điều kiện xảy ra thường dễ hơn chứng minh một điều kiện không xảy ra. Ví dụ, xác minh không có event xác nhận khi thanh toán bị từ chối.

Một assertion tức thời “event chưa có” không chứng minh event sẽ không xuất hiện muộn hơn.

### 12.1. Xác định cửa sổ quan sát

Để kiểm tra không có sự kiện trong một khoảng thời gian:

- Xác định khoảng quan sát theo hợp đồng hoặc ranh giới xử lý.
- Bắt đầu quan sát trước khi kích hoạt hành động.
- Theo dõi event hoặc trạng thái trong toàn bộ cửa sổ.
- Kết thúc đúng deadline.
- Báo rõ không có event trong cửa sổ đã kiểm tra.

Không diễn giải “không thấy event trong 100 ms” thành “event không bao giờ xảy ra”.

### 12.2. Ưu tiên bằng chứng trạng thái

Nếu hợp đồng quy định thanh toán bị từ chối thì không tạo ghi danh, có thể kiểm tra trạng thái cuối của repository hoặc event log sau khi quy trình đã kết thúc. Đây thường là bằng chứng mạnh hơn việc chỉ chờ một khoảng ngắn và hy vọng event không xuất hiện.

### 12.3. Chặn tác dụng phụ tại nguồn

Nếu có thể kiểm tra rằng cổng thanh toán không được gọi khi khóa học đóng, một spy/mock tại ranh giới có thể xác minh điều kiện này ngay. Kết hợp với trạng thái cuối để tránh phụ thuộc duy nhất vào một assertion tương tác.

## 13. Chờ nhiều điều kiện

Một quy trình có thể chỉ được coi là hoàn tất khi nhiều điều kiện cùng đúng:

- Job ở trạng thái PROCESSED.
- Bản ghi kết quả đã được lưu.
- Event đã được phát.
- Projection đã cập nhật.

### 13.1. Chờ tất cả điều kiện

Predicate có thể kiểm tra một snapshot tổng hợp hoặc từng nguồn:

~~~text
ready =
    job.status == PROCESSED
    AND resultRecord.exists
    AND eventLog.contains(expectedEventId)
~~~

Nếu các nguồn cập nhật không nguyên tử, predicate cần chấp nhận trạng thái trung gian và kiểm tra từng phần một cách có deadline.

### 13.2. Chờ một trong nhiều điều kiện

Một thao tác có thể hoàn tất hoặc thất bại:

~~~text
while before deadline:
    state = observe()
    if state == PROCESSED: return success
    if state == FAILED: fail immediately
    otherwise continue waiting
~~~

Đừng chờ riêng trạng thái thành công nếu có trạng thái lỗi terminal; test sẽ trì hoãn báo lỗi cho tới khi timeout.

### 13.3. Snapshot nhất quán

Nếu đọc ba nguồn dữ liệu riêng biệt, chúng có thể phản ánh ba thời điểm khác nhau. Khi cần xác minh một trạng thái nhất quán, dùng API tổng hợp, transaction snapshot, version number hoặc correlation ID để bảo đảm các quan sát thuộc cùng một lần xử lý.

## 14. Chọn timeout hợp lý

Timeout quá ngắn tạo false failure; timeout quá dài che giấu lỗi và làm suite chậm. Cần chọn theo loại test và cam kết hệ thống.

| Loại test | Cơ sở chọn timeout |
|---|---|
| Unit test trong bộ nhớ | Ngắn; chủ yếu bảo vệ deadlock hoặc promise không hoàn tất |
| Component test | Độ trễ của thành phần và dependency giả lập |
| Integration test | Latency thực tế của database, broker hoặc service trong môi trường test |
| End-to-end test | SLO hoặc thời gian hoàn thành nghiệp vụ được chấp nhận |
| Job theo lịch | Chu kỳ chạy và độ trễ được cam kết |
| Eventual consistency | SLA đồng bộ và thời gian cập nhật projection |

### 14.1. Dựa trên phân phối thay vì một lần chạy

Quan sát thời gian hoàn thành qua nhiều lần chạy trong môi trường đại diện:

- Median cho thời gian thường gặp.
- Percentile cao như p95 hoặc p99 để hiểu đuôi phân phối.
- Tỷ lệ timeout và lỗi.
- Sự khác biệt giữa máy local và CI.

Timeout test cần đủ rộng để không fail vì nhiễu thông thường, nhưng vẫn đủ chặt để phát hiện regression. Không chọn timeout chỉ dựa vào một lần chạy nhanh nhất.

### 14.2. Phân biệt timeout chức năng và timeout hiệu năng

Một test chức năng có thể chỉ cần chứng minh job hoàn tất trong giới hạn hợp lý. Một performance test có thể cần đo latency chi tiết, phân phối và tải. Đừng biến timeout rộng của test chức năng thành tiêu chí hiệu năng, hoặc dùng timeout quá chặt của benchmark cho mọi test tích hợp.

### 14.3. Tránh timeout lồng nhau không nhất quán

Nếu test runner có timeout 10 giây nhưng helper wait có timeout 30 giây, test runner sẽ kết thúc trước và helper không kịp đưa thông báo hữu ích. Cấu hình nên có thứ tự rõ:

- Timeout thao tác nhỏ hơn deadline test.
- Deadline test nhỏ hơn timeout suite hoặc job CI.
- Teardown có đủ thời gian để hủy tác vụ và giải phóng tài nguyên.

## 15. Chẩn đoán timeout

Một timeout hữu ích phải cho biết điều kiện nào chưa đạt và hệ thống đã ở trạng thái nào.

Thông tin nên ghi:

- Tên điều kiện đang chờ.
- Thời điểm bắt đầu và deadline theo monotonic elapsed time.
- Thời gian đã trôi qua.
- Số lần polling.
- Giá trị quan sát cuối cùng.
- Trạng thái terminal hoặc lỗi gần nhất.
- Request ID, job ID, event ID hoặc correlation ID.
- Môi trường, phiên bản và cấu hình liên quan.

Ví dụ thông báo:

~~~text
Timed out waiting for submission to become PROCESSED.
submissionId=sub-204
elapsed=15000ms
attempts=31
lastStatus=RUNNING
lastWorkerHeartbeat=12s ago
correlationId=req-882
~~~

Thông báo này giúp phân biệt worker chưa nhận job, đang chạy lâu, heartbeat bị mất hoặc projection không cập nhật. Tránh log payload nhạy cảm hoặc token xác thực trong lỗi timeout.

### 15.1. Ghi lại lịch sử quan sát có giới hạn

Đôi khi giá trị cuối cùng chưa đủ. Có thể giữ một số quan sát gần nhất:

~~~text
[
  { elapsed: 0ms, status: QUEUED },
  { elapsed: 250ms, status: RUNNING },
  { elapsed: 500ms, status: RUNNING },
  { elapsed: 750ms, status: RUNNING }
]
~~~

Giới hạn số bản ghi để tránh tạo log quá lớn. Dữ liệu quan sát nên được làm sạch trước khi ghi.

## 16. Các nguyên nhân flaky dù đã dùng waitUntil

Chuyển từ sleep sang polling chưa tự động làm test ổn định. Predicate, nguồn dữ liệu và trạng thái vẫn có thể sai.

| Nguyên nhân | Dấu hiệu | Cách xử lý |
|---|---|---|
| Predicate kiểm tra sai trạng thái | Test PASS quá sớm | Kiểm tra điều kiện nghiệp vụ cuối cùng |
| Đọc từ replica chậm | Trạng thái cũ lặp lại | Xác định nguồn đọc và SLA nhất quán |
| Polling gây tải | Hệ thống chậm hơn khi test chạy | Tăng interval hoặc dùng event |
| Race khi subscribe | Bỏ lỡ event | Subscribe trước hoặc dùng API wait nguyên tử |
| Observe bị treo | Deadline không được kiểm tra kịp | Timeout thao tác observe và cancellation |
| Bắt mọi exception | Lỗi thật bị che đến hết timeout | Chỉ retry lỗi tạm thời |
| Timeout bị reset mỗi vòng | Test chạy lâu hơn dự kiến | Dùng deadline tuyệt đối |
| Tác vụ nền còn chạy sau timeout | Test sau bị ảnh hưởng | Hủy và chờ cleanup |
| Dữ liệu test dùng chung | Trạng thái bị test khác thay đổi | Dùng ID và namespace riêng |
| Điều kiện phủ định quá ngắn | Event đến muộn bị bỏ sót | Xác định cửa sổ quan sát hoặc kiểm tra trạng thái cuối |
| Timeout quá rộng | Regression bị phát hiện muộn | Chọn ngưỡng theo latency và mục tiêu test |

## 17. Ví dụ đồng bộ hai worker trong kiểm thử cạnh tranh

Giả sử hai người học cùng ghi danh vào khóa học chỉ còn một chỗ. Mục tiêu là kiểm tra không vượt sức chứa.

Sleep không bảo đảm hai request đến cùng lúc:

~~~text
start worker A
sleep 10ms
start worker B
~~~

Hai worker có thể chạy tuần tự tùy scheduler.

### 17.1. Dùng barrier

~~~text
barrier = Barrier(2)

worker A:
    wait(barrier, timeout=2s)
    enroll(learnerA)

worker B:
    wait(barrier, timeout=2s)
    enroll(learnerB)

start both workers
wait until both reached barrier with deadline
release barrier
wait for both results with deadline

assert exactly one enrollment is confirmed
assert activeEnrollments <= capacity
~~~

Barrier tạo điểm bắt đầu đồng bộ có chủ đích. Sau đó cần chờ cả hai kết quả hoàn tất bằng deadline và kiểm tra trạng thái dữ liệu cuối.

### 17.2. Không giả định thứ tự thắng

Test không nên yêu cầu learner A luôn thắng nếu hợp đồng không quy định ưu tiên. Chỉ kiểm tra bất biến:

- Có đúng một ghi danh thành công.
- Ghi danh còn lại bị từ chối vì hết chỗ hoặc conflict theo hợp đồng.
- Sức chứa không bị vượt.
- Không có reservation bị rò rỉ.

Nếu hệ thống dùng lock hoặc transaction, integration test cần chạy với database thật để xác minh concurrency semantics.

## 18. Quy trình thay sleep bằng chờ điều kiện

Khi gặp một sleep trong test, thực hiện:

1. **Xác định mục tiêu chờ.** Viết trạng thái hoặc tín hiệu cụ thể mà test cần.
2. **Tìm nguồn quan sát.** API, database, event, UI locator, Future, latch hoặc callback.
3. **Phân loại trạng thái.** Tạm thời, thành công, lỗi terminal và không xác định.
4. **Chọn cơ chế.** Event/synchronization nếu có; polling nếu chỉ quan sát được trạng thái.
5. **Đặt deadline.** Dựa trên hợp đồng, latency và timeout tổng của test.
6. **Chọn interval.** Cân bằng độ trễ phát hiện và chi phí quan sát.
7. **Xử lý lỗi quan sát.** Retry lỗi tạm thời; fail ngay lỗi terminal.
8. **Thiết kế cancellation.** Dừng tác vụ, listener và polling khi timeout hoặc test bị hủy.
9. **Thêm chẩn đoán.** Ghi trạng thái cuối, attempts và correlation ID.
10. **Kiểm tra tính ổn định.** Chạy lặp trong CI, kiểm tra tải và shared state.
11. **Giữ timeout có ý nghĩa.** Không tăng timeout chỉ để che một defect.

## 19. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Sleep một khoảng cố định rồi kiểm tra | Flaky hoặc lãng phí thời gian | Chờ predicate có deadline |
| Polling không giới hạn | Test có thể treo vô hạn | Dùng deadline và timeout runner |
| Reset timeout mỗi vòng | Tổng thời gian không có giới hạn rõ | Tính deadline một lần |
| Polling quá dày | Tăng tải và làm chậm hệ thống | Chọn interval theo chi phí quan sát |
| Chờ trạng thái trung gian | Test PASS trước khi nghiệp vụ hoàn tất | Chờ trạng thái cuối và dữ liệu liên quan |
| Nuốt mọi lỗi khi polling | Che giấu defect thật | Phân loại lỗi retryable và terminal |
| Promise.race rồi bỏ tác vụ | Tác vụ tiếp tục chạy sau test | Hủy hoặc quản lý vòng đời tác vụ |
| Đăng ký listener sau khi kích hoạt | Bỏ lỡ event | Subscribe trước hoặc dùng cơ chế nguyên tử |
| Dùng wall clock để đo timeout | Đồng hồ đổi giờ làm sai thời lượng | Dùng monotonic clock |
| Timeout quá dài | Regression bị che và suite chậm | Chọn theo SLO và phân phối latency |
| Kiểm tra event không xuất hiện tức thời | Bỏ sót event đến muộn | Dùng cửa sổ quan sát hoặc trạng thái cuối |
| Không ghi trạng thái cuối | Khó điều tra timeout | Thêm diagnostics có cấu trúc |

## 20. Checklist chờ điều kiện có giới hạn

- [ ] Mục tiêu chờ là một predicate hoặc tín hiệu cụ thể.
- [ ] Predicate phản ánh trạng thái nghiệp vụ cần xác minh.
- [ ] Trạng thái thành công, tạm thời và terminal được phân biệt.
- [ ] Có deadline tuyệt đối và không reset ở mỗi lần polling.
- [ ] Thời lượng được đo bằng monotonic clock.
- [ ] Polling interval phù hợp với chi phí quan sát.
- [ ] Không có busy-wait hoặc vòng lặp vô hạn.
- [ ] Lỗi quan sát được phân loại theo khả năng retry.
- [ ] Tác vụ quan sát không thể treo vượt giới hạn mà không có kiểm soát.
- [ ] Event listener không có race khi đăng ký.
- [ ] Timeout và cancellation dừng polling và dọn tài nguyên.
- [ ] Tác vụ nền không tiếp tục gây tác dụng phụ ngoài chủ đích.
- [ ] Timeout phù hợp với SLO và timeout của test runner.
- [ ] Thông báo timeout chứa trạng thái cuối và correlation ID.
- [ ] Điều kiện phủ định có cửa sổ quan sát rõ.
- [ ] Dữ liệu và trạng thái được cô lập giữa các test.
- [ ] Fake clock và fake timer được khôi phục sau test.
- [ ] Test được chạy lặp trong môi trường đại diện để phát hiện flaky.

## Kết luận

Sleep cố định chỉ làm test tạm dừng và không chứng minh điều kiện đã xảy ra. Với thao tác bất đồng bộ, hãy xác định predicate, quan sát bằng polling có deadline hoặc dùng tín hiệu đồng bộ hóa đáng tin cậy. Tính deadline một lần bằng monotonic clock, chọn interval theo chi phí, phân biệt trạng thái tạm thời với lỗi terminal và dừng tác vụ đúng cách khi timeout hoặc cancellation. Timeout cần có chẩn đoán về trạng thái cuối, số lần kiểm tra và mã tương quan. Khi điều kiện chờ phản ánh đúng hợp đồng và có giới hạn rõ, test vừa phản hồi nhanh khi thành công vừa thất bại có thông tin khi hệ thống không hoàn tất.
