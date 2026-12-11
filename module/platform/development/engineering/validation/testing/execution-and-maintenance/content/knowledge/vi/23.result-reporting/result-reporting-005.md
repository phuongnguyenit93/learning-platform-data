# Hiển thị lỗi gốc, stacktrace và liên kết đến bằng chứng

Một báo cáo test thất bại chỉ ghi “expected true but was false” hoặc “request timed out” thường chưa đủ để nhóm phát triển điều tra. Người đọc cần biết test nào thất bại, chạy trên build và môi trường nào, lỗi xuất hiện ở bước nào, exception bắt đầu từ đâu, stack trace liên quan ra sao và bằng chứng nào có thể mở để xác minh. Nếu report chỉ chứa một thông báo ngắn hoặc một đường dẫn file trên máy runner đã bị xóa, người nhận phải chạy lại test và tự thu thập dữ liệu từ đầu.

**Hiển thị lỗi gốc, stacktrace và liên kết đến bằng chứng** là cách trình bày failure report sao cho phần tóm tắt dễ đọc, thông tin kỹ thuật đủ sâu và các artifact liên quan có thể truy cập được. Báo cáo cần giữ nguyên exception chain và dữ liệu gốc cần thiết, đồng thời cung cấp phần diễn giải đã chuẩn hóa, liên kết tới log/trace/screenshot/report và metadata để truy vết đúng lần chạy.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, report là điểm nối giữa thực thi test, phân tích thất bại, quản lý defect và bảo trì suite. Một report tốt giúp người nhận phân biệt lỗi sản phẩm, lỗi test, lỗi môi trường và kết quả chưa xác định; tái hiện failure trên đúng commit/configuration; đồng thời giữ bằng chứng kể cả khi test retry hoặc môi trường tạm đã được cleanup.

## 1. Vì sao thông báo lỗi ngắn chưa đủ?

Một assertion có thể cho biết expected và actual khác nhau, nhưng không nói đầy đủ nguyên nhân khiến actual sai. Một timeout có thể do ứng dụng không phản hồi, dependency chậm, request bị gửi sai, môi trường quá tải hoặc test chờ nhầm điều kiện. Một NullPointerException cho biết code đã dereference null, nhưng chưa chứng minh vì sao giá trị đó null.

Ví dụ report quá ngắn:

~~~text
FAILED: shouldCreateOrder
Expected: CONFIRMED
Actual: PENDING
~~~

Người điều tra vẫn chưa biết:

- Test chạy trên build/commit nào?
- Dữ liệu đơn hàng và account nào được dùng?
- Test thất bại ở bước submit, chờ message hay đọc trạng thái?
- Request có tới server không?
- Backend có commit record không?
- Consumer có nhận message không?
- Đây là lần chạy đầu hay lần retry?
- Có trace, server log, screenshot hoặc correlation ID nào không?

Report hữu ích hơn cần có ba lớp:

1. **Summary:** thông tin ngắn để hiểu ngay test và triệu chứng.
2. **Technical detail:** exception, stack trace, expected/actual, context và phân loại.
3. **Evidence:** liên kết tới artifact gốc, log, trace, screenshot và dữ liệu có thể tái hiện.

Người đọc nên có thể bắt đầu từ summary rồi đi sâu theo liên kết mà không phải tìm lại run hoặc đoán tên file.

## 2. Phân biệt symptom, exception và root cause

Ba khái niệm này có liên quan nhưng không đồng nghĩa:

- **Symptom (triệu chứng):** điều test quan sát được, ví dụ trang không chuyển sang trạng thái hoàn tất hoặc response vượt deadline.
- **Exception/error:** tín hiệu kỹ thuật được ném hoặc ghi nhận, ví dụ AssertionFailedError, TimeoutException, SQLException hoặc IOException.
- **Root cause (nguyên nhân gốc):** điều kiện hoặc lỗi nền tảng tạo ra symptom, được xác định dựa trên bằng chứng, ví dụ migration chưa chạy khiến query đọc bảng không tồn tại.

Ví dụ:

| Lớp | Nội dung |
|---|---|
| Symptom | Test không thấy đơn hàng chuyển sang CONFIRMED trong 10 giây |
| Exception | TimeoutException tại bước awaitConfirmation |
| Bằng chứng | API trả PENDING; message chưa được consumer xử lý; consumer log có lỗi deserialize |
| Root cause đã xác minh | Producer phát schema version 3 nhưng consumer đang dùng schema version 2 |

Không nên ghi TimeoutException là root cause nếu nó chỉ là nơi test hết thời gian chờ. Cũng không nên ghi “database chậm” khi chưa có query trace hoặc metrics chứng minh điều đó.

Nếu chưa đủ bằng chứng, report nên ghi **root cause: chưa xác định** và nêu giả thuyết cùng dữ liệu cần kiểm tra. Một giả thuyết có mức tin cậy rõ ràng tốt hơn một kết luận chắc chắn nhưng không có căn cứ.

## 3. Phân loại kết quả trước khi trình bày lỗi

Không phải mọi kết quả không pass đều là cùng một loại failure:

| Outcome | Ý nghĩa | Thông tin cần hiển thị |
|---|---|---|
| Assertion failure | Actual không khớp expected | Expected, actual, assertion location và input |
| Unhandled exception | Test hoặc ứng dụng ném exception không được xử lý | Exception class, message, cause chain và stack trace |
| Timeout | Hoạt động vượt deadline | Deadline, elapsed time, trạng thái cuối và wait condition |
| Setup failure | Fixture hoặc môi trường không sẵn sàng | Bước setup, resource ID, provisioning log |
| Teardown/cleanup failure | Tài nguyên không được giải phóng đúng | Primary failure, cleanup exception và resource state |
| Infrastructure failure | Runner, network, container hoặc provider gặp lỗi | Runner/job, resource, health/metrics và thời điểm |
| Skipped/blocked | Test không được thực thi hoặc bị chặn | Lý do, điều kiện và dependency |
| Flaky/unstable | Kết quả thay đổi giữa các attempt | Từng attempt, cấu hình và lịch sử retry |
| Inconclusive | Không đủ bằng chứng để kết luận | Dữ liệu thiếu, giới hạn và bước tiếp theo |

Giữ nguyên outcome của test và trạng thái cleanup riêng. Ví dụ test có thể timeout nhưng cleanup thành công; hoặc test assertion fail trong khi cleanup cũng fail. Không gộp hai sự kiện thành một message duy nhất.

## 4. Cấu trúc một failure report

Một failure report nên có những trường sau:

| Nhóm | Trường | Mục đích |
|---|---|---|
| Identity | Run ID, job ID, worker ID, test ID, attempt ID | Xác định đúng lần chạy |
| Source | Repository, branch/ref, commit SHA, build version | Biết code nào được kiểm tra |
| Environment | OS, runtime, browser, service, test environment | Tái hiện cấu hình |
| Test context | Suite/class, test name, fixture, dataset, role | Hiểu scenario |
| Outcome | Failed/error/timeout/skipped/inconclusive | Phân loại kết quả |
| Symptom | Expected, actual, bước thất bại | Nêu điều quan sát được |
| Exception | Type, message đã redact, cause chain | Thông tin lỗi kỹ thuật |
| Stack trace | Inline excerpt và artifact đầy đủ | Tìm vị trí phát sinh |
| Root cause | Đã xác minh/giả thuyết/chưa xác định | Hỗ trợ triage |
| Evidence | Screenshot, trace, log, HAR, report, manifest | Kiểm tra bằng chứng |
| Correlation | Trace ID, span ID, request/message/business ID | Nối test với hệ thống |
| Timing | Started, failed, duration, deadline, timezone | Đối chiếu log |
| Cleanup | Cleanup state và lỗi liên quan | Biết tài nguyên còn tồn tại không |

Không phải report nào cũng cần tất cả trường. Dùng trường bắt buộc cho mọi test và trường có điều kiện theo loại failure. Nếu không có giá trị, biểu diễn rõ là unknown, not_applicable hoặc omitted theo schema; đừng điền giá trị suy đoán.

## 5. Hiển thị summary trước, chi tiết sau

Trang kết quả nên cho người đọc thấy ngay:

- Test name và outcome.
- Failure message ngắn, đã làm sạch.
- Vị trí test hoặc source line nếu xác định được.
- Root cause status: confirmed, suspected hoặc unknown.
- Build, commit và environment.
- Attempt number và tổng số attempt.
- Link tới stack trace đầy đủ và evidence.

Sau summary, có thể hiển thị các vùng mở rộng:

1. Exception chain và stack trace.
2. Expected/actual hoặc response/request metadata.
3. Timeline của thao tác.
4. Evidence links.
5. Environment/configuration.
6. Retry history và cleanup result.

Không buộc người đọc cuộn qua hàng trăm dòng log trước khi biết test nào thất bại. Ngược lại, không chỉ hiển thị summary mà loại bỏ stack trace hoặc raw artifact; thông tin sâu vẫn cần có thể truy cập.

## 6. Ghi expected và actual một cách có ích

Với assertion failure, hiển thị expected và actual ở dạng dễ so sánh:

- Giá trị scalar: ghi expected, actual và kiểu dữ liệu nếu có thể gây nhầm.
- Collection: ghi phần tử thiếu, thừa, khác thứ tự hoặc khác field.
- Object: hiển thị diff theo field thay vì dump toàn bộ object nếu quá lớn.
- JSON/XML: lưu response gốc đã redact và hiển thị path khác biệt.
- UI: ghi expected state, observed state, URL và locator/action liên quan.
- API: ghi method, endpoint đã loại query nhạy cảm, status, duration và correlation ID.
- Database: ghi query identifier, table/record alias và trạng thái transaction; tránh đưa dữ liệu cá nhân vào report.

Ví dụ:

~~~text
Assertion: order.status
Expected: CONFIRMED
Actual: PENDING
Difference: status field
Order reference: test-order-run42-worker2
Observed after: 10.0 seconds
~~~

Không dump toàn bộ response body hoặc object nếu chỉ một field liên quan. Có thể lưu payload đầy đủ trong artifact được kiểm soát quyền truy cập, còn report chỉ hiển thị phần đã lọc.

## 7. Hiển thị exception type và message

Exception type giúp phân biệt lỗi ở lớp nào. Message cần giữ nội dung đủ nhận diện nhưng phải được redact:

~~~text
Exception: org.springframework.dao.DataAccessResourceFailureException
Message: Failed to acquire database connection within configured timeout
Location: OrderRepository.findByReference(OrderRepository.java:84)
Test: OrderFlowTest.shouldConfirmOrder
~~~

Một exception message có thể chứa SQL, URL, file path, username, host nội bộ, token hoặc dữ liệu đầu vào. Trước khi hiển thị:

- Loại bỏ credential, token, cookie và authorization header.
- Che email, số điện thoại, địa chỉ và dữ liệu cá nhân không cần thiết.
- Loại query string nhạy cảm khỏi URL.
- Giữ mã lỗi, operation, resource alias và correlation ID nếu an toàn.
- Giữ nguyên exception class và source location nếu có thể.

Không đổi message gốc trong artifact raw. Tạo bản hiển thị đã redact riêng và giữ quyền truy cập vào raw evidence theo policy. Nếu redaction làm mất thông tin cần điều tra, ghi rõ trường đã bị che và cung cấp cách truy cập an toàn cho người được phép.

## 8. Stack trace cho biết điều gì?

Stack trace là chuỗi frame mô tả call path tại thời điểm exception được tạo hoặc được ghi lại. Một frame thường cho biết class/module, method, file và line number nếu có symbol/source mapping.

Ví dụ:

~~~text
java.lang.AssertionError: Expected CONFIRMED but was PENDING
    at com.example.test.OrderFlowTest.shouldConfirmOrder(OrderFlowTest.java:142)
    at java.base/jdk.internal.reflect.DirectMethodHandleAccessor.invoke(...)
    at org.junit.platform.engine.support.hierarchical.NodeTestTask.execute(...)
Caused by: java.util.concurrent.TimeoutException: confirmation not observed
    at com.example.test.OrderAwaiter.await(OrderAwaiter.java:58)
    at com.example.service.OrderClient.waitForStatus(OrderClient.java:91)
~~~

Trong ví dụ, frame đầu tiên chỉ ra nơi assertion thất bại. Cause chain cho thấy một timeout ở bước chờ trạng thái. Tuy nhiên, stack trace chưa chứng minh vì sao trạng thái không chuyển; cần đối chiếu API response, server log, message trace và database state.

Stack trace hữu ích để:

- Tìm frame đầu tiên thuộc code của dự án.
- Xác định call path tới điểm lỗi.
- Nhận diện framework/runtime frame.
- Theo dõi exception được wrap qua nhiều lớp.
- Tìm lỗi phát sinh trong setup, test body hoặc teardown.
- Liên kết dòng code với commit/build cụ thể.

Stack trace không phải bản tường thuật đầy đủ của sự kiện. Nó có thể không chứa thread khác, request đã gửi, side effect bên ngoài hoặc trạng thái hệ thống tại thời điểm lỗi.

## 9. Không nhầm deepest cause với root cause nghiệp vụ

Trong Java, exception có thể bọc exception khác qua cause chain. Ví dụ một CompletionException có thể bọc IOException; một DataAccessException có thể bọc SQLException. Frame/cause sâu nhất thường giúp tìm lớp phát sinh lỗi thấp hơn, nhưng không nhất thiết là root cause của defect.

Ví dụ:

~~~text
CompletionException
  caused by: HttpTimeoutException
    caused by: SocketTimeoutException
~~~

Deepest cause là SocketTimeoutException. Nhưng nguyên nhân nghiệp vụ có thể là service upstream quá tải, DNS sai, connection pool cạn hoặc timeout cấu hình thấp hơn SLA. Cần phân biệt:

- **Innermost exception:** exception sâu nhất trong cause chain.
- **Origin frame:** vị trí code nơi exception được tạo hoặc ném.
- **Failure trigger:** thao tác làm lỗi xuất hiện.
- **Root cause:** điều kiện nền tảng đã được xác minh là tạo ra lỗi.

Report nên hiển thị exception chain và root cause status riêng. Không tự động đặt message của deepest cause vào trường root cause.

## 10. Giữ nguyên cause chain và suppressed exceptions

Khi một exception được wrap, exception gốc có thể nằm trong cause. Khi cleanup cũng lỗi, Java có thể gắn lỗi cleanup vào suppressed exceptions. Nếu report chỉ ghi exception ngoài cùng hoặc chỉ ghi deepest cause, một phần bằng chứng có thể bị mất.

Ví dụ:

~~~text
TestExecutionException: Test failed
  Caused by: AssertionFailedError: Expected 200 but was 503
  Suppressed: IOException: Could not close mock server
~~~

Ở đây, assertion failure là lỗi chính của test; IOException là cleanup failure bổ sung. Cần hiển thị cả hai để người điều tra biết môi trường test cũng có thể bị ảnh hưởng.

Nguyên tắc:

- Lưu throwable/exception ban đầu và stack trace đầy đủ.
- Giữ cause chain theo thứ tự.
- Giữ suppressed exceptions.
- Ghi rõ lỗi primary và secondary.
- Không chỉ lưu exception class/message rồi bỏ stack.
- Nếu framework đã chuyển exception thành report object, giữ liên kết về raw log/artifact.

Không thay exception gốc bằng một exception tự tạo chỉ để có message dễ đọc. Nếu cần diễn giải, thêm trường summary riêng.

## 11. Java: xuất stack trace đầy đủ

Trong Java, Throwable có thể ghi toàn bộ stack trace, bao gồm cause và suppressed exceptions, qua PrintWriter hoặc PrintStream. Ví dụ:

~~~java
static String renderStackTrace(Throwable failure) {
    StringWriter buffer = new StringWriter();
    try (PrintWriter writer = new PrintWriter(buffer)) {
        failure.printStackTrace(writer);
    }
    return buffer.toString();
}
~~~

Hàm trên giữ exception chain mà Throwable cung cấp. Trước khi đưa kết quả vào report, cần áp dụng redaction theo policy. Nếu cần giữ bản raw, lưu nó trong artifact hạn chế truy cập và tạo bản display đã làm sạch riêng.

Không chỉ lấy failure.getMessage() rồi bỏ phần stack. Message có thể không chứa class, frame, cause hoặc suppressed exception. Cũng không nên gọi printStackTrace() trực tiếp ra console trong pipeline nếu log có thể chứa secret hoặc dữ liệu cá nhân.

## 12. Java: phân tích wrapper exception nhưng vẫn giữ nguyên exception ban đầu

Một số API bất đồng bộ wrap lỗi trong CompletionException hoặc ExecutionException. Có thể unwrap wrapper để phân loại hoặc tạo summary, nhưng vẫn lưu throwable ban đầu làm bằng chứng.

~~~java
static Throwable unwrapAsyncWrapper(Throwable failure) {
    Throwable current = failure;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
~~~

Sử dụng:

~~~java
Throwable originalFailure = caught;
Throwable classifiedFailure = unwrapAsyncWrapper(originalFailure);

String fullTrace = renderStackTrace(originalFailure);
String errorType = classifiedFailure.getClass().getName();
String errorMessage = classifiedFailure.getMessage();
~~~

Đây chỉ là ví dụ cho hai wrapper thường gặp. Không nên unwrap mọi loại exception một cách mù quáng; một wrapper có thể mang ngữ nghĩa quan trọng như retry exhausted, transaction rollback hoặc remote invocation. Hãy giữ original exception, lưu wrapper chain và chỉ dùng loại đã unwrap cho classification khi quy tắc của dự án cho phép.

## 13. Stack trace của assertion failure

Assertion failure thường cần expected/actual và vị trí assertion. Với collection hoặc object lớn, framework có thể cung cấp diff tốt hơn một stack trace đơn thuần.

Một report assertion nên có:

- Tên assertion hoặc field đang kiểm tra.
- Expected và actual đã chuẩn hóa.
- Test source file và line number.
- Input/fixture ID.
- State hoặc response ngay trước assertion.
- Link tới payload/diff đầy đủ nếu lớn.

Ví dụ:

~~~text
Test: CustomerSearchTest.filtersByStatus
Assertion: result.items[0].status
Expected: ACTIVE
Actual: PENDING
Source: CustomerSearchTest.java:118
Fixture: customer-search-dataset-v7
Evidence: result-diff.json
~~~

Không coi assertion line là root cause mặc định. Assertion chỉ là nơi test phát hiện kết quả sai; lỗi có thể nằm trong service, dữ liệu, cache hoặc setup.

## 14. Stack trace của timeout

Timeout report cần cho biết code đang chờ điều gì và deadline nào đã bị vượt:

- Operation/wait condition.
- Configured timeout và elapsed duration.
- Thời điểm bắt đầu, deadline và thời điểm timeout.
- Last observed state.
- Poll count/interval nếu dùng polling.
- Request/trace ID liên quan.
- Thread dump hoặc task state nếu hữu ích.
- Cancellation/cleanup result.

Ví dụ:

~~~text
Timeout: waiting for order status CONFIRMED
Configured deadline: 10 seconds
Elapsed: 10.02 seconds
Last observed status: PENDING
Poll attempts: 21
Order reference: test-order-run42-worker2
Trace: trace-order-8841
~~~

Không chỉ hiển thị “Timeout after 10s”. Giá trị cuối cùng quan sát được giúp xác định hệ thống đứng yên, tiến chậm hay trả một trạng thái khác. Với timeout bất đồng bộ, cần lưu cả test thread và task/consumer liên quan nếu có thể.

## 15. Stack trace trong test bất đồng bộ và nhiều thread

Với CompletableFuture, executor, reactive pipeline hoặc message consumer, lỗi có thể phát sinh trên thread khác với thread đang chạy test. Stack trace tại assertion có thể chỉ cho biết test chờ quá lâu.

Để tăng khả năng truy vết:

- Gắn test ID, attempt ID và correlation ID vào task/request/message.
- Ghi tên thread, executor/task ID và thời điểm.
- Lưu exception ở callback hoặc worker khi lỗi thực sự phát sinh.
- Nối trace/span giữa producer, broker, consumer và downstream service.
- Ghi message ID, partition/offset hoặc delivery tag nếu phù hợp.
- Lưu trạng thái future/subscription/consumer khi test kết thúc.
- Không giả định stack trace của test thread chứa stack trace của thread xử lý nền.

Nếu dùng distributed tracing, report nên liên kết trace ID và span ID. Trace cho thấy các service đã xử lý request ra sao; stack trace cho thấy vị trí exception trong một process. Hai nguồn bổ sung cho nhau.

## 16. Stack trace của JavaScript, Python và công cụ khác

Không phải mọi test suite đều dùng Java. Cần giữ thông tin lỗi tương đương theo runtime:

| Runtime/tool | Dữ liệu lỗi quan trọng |
|---|---|
| Java/JUnit | Exception class, cause/suppressed chain, stack frames, test source |
| JavaScript/Node | Error name/message, stack, cause nếu có, async context và unhandled rejection |
| Python/pytest | Exception type/message, traceback, chained exception và captured output |
| Playwright | Test title, project/browser, error location, call log, trace và screenshot |
| Selenium | WebDriver exception, command/session context, browser/driver logs, screenshot |
| Cypress | Assertion/error stack, command log, screenshot/video và browser console |
| API test | Request/response metadata đã redact, status, duration, correlation ID |

Giữ nguyên output gốc của framework trong artifact. Report tổng hợp có thể chuẩn hóa trường chung, nhưng không nên làm mất thông tin đặc thù của công cụ.

## 17. Chọn stack frames cần hiển thị

Một stack trace có thể rất dài do framework, reflection, proxy, generated code hoặc retry wrapper. Summary có thể hiển thị:

1. Exception đầu tiên và message.
2. Frame đầu tiên thuộc code của dự án.
3. Một số frame gọi liên quan.
4. Cause chain và suppressed summary.
5. Link mở stack trace đầy đủ.

Đừng xóa các frame ứng dụng hoặc cause chỉ vì stack trace dài. Đừng chỉ hiển thị frame đầu tiên nếu nó là framework dispatcher. Nếu có lọc framework noise, giữ bản đầy đủ nguyên gốc và ghi quy tắc lọc để người điều tra biết đây là excerpt.

Với native crash, browser crash hoặc process kill, có thể không có stack trace Java/application. Report nên ghi rõ không có stack trace và liên kết tới crash dump, process log hoặc runner diagnostic nếu được thu thập.

## 18. Liên kết tới bằng chứng cần đáp ứng điều gì?

Một evidence link hữu ích phải:

- Trỏ tới artifact đúng test/run/attempt.
- Có quyền truy cập phù hợp với người nhận.
- Còn hiệu lực trong thời hạn điều tra.
- Có tên và loại file dễ hiểu.
- Mở đúng artifact hoặc trang chứa artifact.
- Không để lộ secret hoặc dữ liệu cá nhân qua URL.
- Có thể truy vết về nguồn tạo và thời điểm.

Không chỉ ghi đường dẫn cục bộ như C:\agent\_work\1\s\artifacts\trace.zip; thư mục đó thường biến mất khi runner kết thúc. Hãy upload artifact lên nơi lưu trữ được quản lý và đưa vào report URL hoặc artifact reference mà người có quyền có thể mở.

Nếu nền tảng CI có trang run/job/test riêng, liên kết trực tiếp tới đúng job hoặc test attempt thay vì chỉ liên kết trang chủ pipeline. Nếu artifact nằm ở object storage, dùng link có kiểm soát truy cập và TTL phù hợp.

## 19. Các loại evidence thường liên kết

| Artifact | Khi hữu ích | Nội dung nên có |
|---|---|---|
| Full stack trace | Exception hoặc assertion failure | Cause chain, suppressed exception, frames |
| Screenshot | UI layout, focus, error state | Timestamp, test ID, viewport |
| Video | Lỗi phụ thuộc thao tác/thời điểm | Segment trước, trong và sau failure |
| Browser trace | UI automation/network/timing | Action, DOM snapshot, request, console |
| DOM/accessibility snapshot | Semantics, role/name/state | Snapshot tại thời điểm failure |
| HAR/network log | API chậm, response sai, request fail | Request/response metadata đã redact |
| Application log | Backend exception hoặc state transition | Timestamp, service, correlation ID |
| Database diagnostic | Transaction/query/lock issue | Query ID, duration, sanitized plan/status |
| Message trace | Async processing | Message ID, topic, offset, delivery/ack |
| Thread/process dump | Deadlock, hang, timeout | Thread name, stack, process ID |
| Environment manifest | Khác biệt cấu hình | OS/runtime/build/resource IDs |
| Test data manifest | Dữ liệu không đúng trạng thái | Fixture version, seed ID, record alias |

Chỉ thu artifact liên quan tới failure. Ví dụ một assertion JSON không nhất thiết cần video; một lỗi focus cần screenshot và accessibility snapshot; một timeout message consumer cần message trace và consumer log.

## 20. Ghi link evidence theo dạng dễ đọc

Trong report, dùng nhãn có ý nghĩa:

~~~text
Evidence
- Full stack trace: [artifact: stacktrace.txt]
- Browser trace: [artifact: playwright-trace.zip]
- Screenshot at failure: [artifact: failure.png]
- Network log: [artifact: network-redacted.har]
- Application logs: [job: api-service / time window]
- Environment manifest: [artifact: environment.yml]
~~~

Nhãn cần nói rõ loại bằng chứng và thời điểm. Tránh các link chung chung như “click here”, “file 1” hoặc “log”. Nếu có nhiều screenshot, thêm timestamp hoặc trạng thái UI để người đọc chọn đúng.

Trong hệ thống report có hỗ trợ attachment, dùng attachment API hoặc metadata chính thức của framework. Nếu định dạng report không có chuẩn link artifact chung, tạo một evidence manifest riêng và gắn manifest ID vào report.

## 21. Liên kết artifact ổn định qua CI run

Một link artifact có thể mất hiệu lực do retention, job cleanup, đổi tên workflow hoặc thay đổi storage provider. Để giảm rủi ro:

- Gắn artifact với run ID, job ID, test ID và attempt ID.
- Dùng artifact name duy nhất trong phạm vi run.
- Ghi immutable artifact ID hoặc object key nếu nền tảng hỗ trợ.
- Ghi digest/hash để xác minh nội dung.
- Đặt retention theo loại dữ liệu và thời gian triage cần thiết.
- Kiểm tra upload thành công trước khi publish report.
- Kiểm tra link có thể mở bằng identity của người nhận.
- Nếu artifact hết hạn, report cần thể hiện rõ thay vì để link hỏng không giải thích.

Không tạo link bằng cách ghép thủ công URL không được nền tảng hỗ trợ. Dùng URL do CI provider hoặc artifact store trả về. Link có thể cần đăng nhập; không chuyển artifact nhạy cảm sang public URL chỉ để thuận tiện.

## 22. Artifact manifest

Một manifest giúp report liên kết nhiều loại bằng chứng mà không nhồi mọi URL vào một trường:

~~~yaml
run_id: ci-8421
job_id: integration-linux
test_id: OrderFlowTest.shouldConfirmOrder
attempt_id: 2
failure_id: FAIL-8841
created_at: "2026-12-11T04:15:22Z"
artifacts:
  - id: art-stack-01
    kind: stacktrace
    name: stacktrace-redacted.txt
    uri: https://ci.example.invalid/runs/8421/artifacts/stacktrace
    sha256: "example-digest"
    classification: internal
  - id: art-trace-02
    kind: browser_trace
    name: browser-trace.zip
    uri: https://ci.example.invalid/runs/8421/artifacts/browser-trace
    sha256: "example-digest"
    classification: restricted
  - id: art-shot-03
    kind: screenshot
    name: failure-state.png
    uri: https://ci.example.invalid/runs/8421/artifacts/failure-state
    sha256: "example-digest"
    classification: internal
~~~

Đây là schema minh họa. Dùng URI thực do nền tảng cấp; domain .invalid trong ví dụ không phải endpoint có thể truy cập. Không ghi credential trong URI hoặc manifest. Nếu artifact có dữ liệu người tham gia hoặc thông tin nhạy cảm, đặt classification và access policy phù hợp.

## 23. Tích hợp với JUnit XML và HTML report

JUnit XML là định dạng trao đổi phổ biến để báo test case, thời gian và failure/error. Có thể dùng failure message/type và nội dung failure để lưu thông tin lỗi; một số report viewer còn hỗ trợ attachment hoặc properties riêng. Tuy nhiên, không có một quy ước link artifact duy nhất được mọi JUnit XML consumer hỗ trợ.

Ví dụ cấu trúc rút gọn:

~~~xml
<testcase classname="com.example.OrderFlowTest"
          name="shouldConfirmOrder"
          time="10.02">
  <failure type="java.util.concurrent.TimeoutException"
           message="Order did not reach CONFIRMED before deadline">
    Timeout while awaiting confirmation.
    Last observed status: PENDING.
    See evidence manifest: evidence/FAIL-8841.yml
  </failure>
</testcase>
~~~

Nếu CI/reporting tool có cơ chế attachment, hãy dùng đúng extension hoặc API của công cụ. Nếu không, upload manifest và artifact riêng, rồi thêm link vào summary/HTML report hoặc job summary. Không nhét binary data vào XML và không giả định mọi viewer tự biến một chuỗi URI trong failure text thành link có thể bấm.

HTML report nên giữ summary gọn, có link tới artifact đầy đủ và hiển thị rõ khi artifact hết hạn hoặc người đọc không có quyền.

## 24. Gắn evidence với Playwright

Với Playwright, trace viewer có thể cung cấp timeline thao tác, snapshot DOM, request và console theo cấu hình trace. Screenshot/video có thể bổ sung bằng chứng trực quan. Hãy cấu hình thu trace phù hợp với policy, thường giữ trace cho failure hoặc retry để tránh artifact quá lớn.

Report nên liên kết:

- Test title, project/browser và retry index.
- Error location và call log.
- Trace archive của đúng attempt.
- Screenshot ở trạng thái failure.
- Video nếu test có hành vi theo thời gian.
- Console/network evidence nếu liên quan.

Không chỉ liên kết trace của lần retry cuối. Nếu attempt đầu fail nhưng attempt sau pass, giữ artifact của attempt đầu để điều tra flaky behavior. Đặt tên artifact theo test/attempt và tránh upload chồng file cùng tên.

## 25. Gắn evidence với Selenium

Với Selenium WebDriver, screenshot thường là bằng chứng trực quan cơ bản. Có thể bổ sung browser console log, driver/service log, page URL, capabilities, browser version và OS/runner metadata.

Khi lỗi:

- Lưu screenshot trước khi đóng driver.
- Ghi current URL và window/frame context.
- Ghi locator/action cuối cùng nếu framework có command log.
- Thu browser/driver log phù hợp.
- Ghi session ID và capabilities đã redact.
- Đóng driver trong teardown và giữ cleanup failure riêng.

Screenshot không cho biết vì sao click không thành công. Cần thêm locator, DOM state, overlay, console/network và thời điểm để điều tra.

## 26. Gắn evidence với API và integration test

Với API test, report nên liên kết request/response metadata đã redact:

- HTTP method và endpoint đã bỏ thông tin nhạy cảm.
- Status code, duration và retry count.
- Correlation/request ID.
- Header an toàn cần cho điều tra.
- Response body đã lọc hoặc diff.
- Trace ID/span ID.
- Server log trong cùng time window.

Không lưu authorization header, cookie, API key hoặc body chứa dữ liệu cá nhân vào artifact chung. Nếu cần payload gốc, lưu ở nơi hạn chế quyền truy cập và ghi rõ classification.

Với integration test, liên kết log của service phụ thuộc bằng correlation ID hoặc trace ID. Chỉ link toàn bộ log stream mà không chỉ rõ time window/correlation ID khiến người nhận phải tìm kiếm thủ công.

## 27. Liên kết screenshot, video và trace theo đúng thời điểm

Một test có thể tạo nhiều artifact trước và sau failure. Report cần xác định artifact nào thể hiện trạng thái tại thời điểm lỗi:

- Screenshot ngay sau assertion hoặc timeout.
- Trace chứa thao tác dẫn đến failure.
- Video bao gồm vài giây trước và sau thao tác quan trọng.
- Network log cùng request ID.
- Server log cùng correlation ID và time window.
- DOM/accessibility snapshot tại đúng trạng thái quan sát.

Ghi timestamp theo UTC hoặc timestamp có offset, thống nhất giữa runner và service. Nếu hệ thống log dùng timezone khác, ghi rõ offset và không so sánh chuỗi thời gian local như thể cùng timezone.

Với video dài, thêm time offset hoặc marker để người đọc mở đúng đoạn. Với trace lớn, ghi action/test step liên quan.

## 28. Root cause status và mức độ tin cậy

Không nên buộc mọi failure phải có root cause ngay khi pipeline kết thúc. Có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa | Cách trình bày |
|---|---|---|
| Confirmed | Có bằng chứng đủ để xác nhận nguyên nhân | Nêu nguyên nhân và link bằng chứng |
| Suspected | Có giả thuyết hợp lý nhưng chưa xác minh | Nêu giả thuyết, confidence và dữ liệu còn thiếu |
| Unknown | Chưa đủ dữ liệu hoặc nhiều nguyên nhân có thể | Ghi rõ điều chưa biết và bước điều tra |
| Not applicable | Ví dụ test bị skip trước khi chạy | Nêu lý do không có root cause |

Ví dụ:

~~~text
Root cause status: SUSPECTED
Hypothesis: consumer schema mismatch
Confidence: medium
Evidence:
  - consumer log reports unsupported event version
  - producer trace shows event schema v3
Still needed:
  - verify deployed consumer build and schema registry version
~~~

Không dùng confidence như con số tùy tiện. Nếu dự án dùng thang high/medium/low, định nghĩa ý nghĩa và tiêu chí bằng chứng cho từng mức.

## 29. Phân loại nguyên nhân theo nhóm

Phân loại giúp nhóm tổng hợp và định tuyến failure:

- **Product defect:** lỗi trong code hoặc cấu hình sản phẩm.
- **Test defect:** assertion, locator, fixture hoặc test setup sai.
- **Environment/infrastructure:** runner, network, database, container hoặc provider.
- **Test data:** dữ liệu thiếu, trùng, hết hạn hoặc sai trạng thái.
- **External dependency:** API, queue, identity provider hoặc service ngoài.
- **Timing/concurrency:** race condition, eventual consistency, timeout hoặc resource contention.
- **Configuration/version:** sai build, feature flag, browser/runtime hoặc dependency version.
- **Unknown:** chưa đủ bằng chứng để phân loại.

Root cause category là phân loại, không phải mô tả nguyên nhân. Ví dụ category External dependency cần thêm service nào, request nào, error code nào và evidence nào.

## 30. Failure report cho retry và flaky test

Khi test retry, report phải giữ từng attempt:

| Attempt | Kết quả | Evidence |
|---|---|---|
| 1 | Timeout | Stack trace, trace, screenshot, request ID |
| 2 | Passed | Execution log và duration |
| Final | Flaky/unstable theo policy | Link tới cả hai attempt |

Không thay artifact của attempt đầu bằng artifact của lần pass. Không chỉ ghi “passed after retry” mà không giữ failure ban đầu.

Mỗi attempt cần ID, start/end time, worker, environment và resource namespace riêng nếu có. Nếu retry dùng cùng test data hoặc account, ghi cách reset và xác minh state. Khi attempt trước chưa cleanup xong, report phải cho biết retry đã bị chặn, chạy trên namespace khác hay tiếp tục dùng tài nguyên nào.

Kết quả cuối của test run có thể được tổng hợp theo policy, nhưng lịch sử từng attempt phải còn truy cập được để điều tra flaky behavior.

## 31. Gắn report với defect tracker

Khi tạo defect từ failure report, cung cấp đủ thông tin để người nhận không phải tái thu thập:

- Tiêu đề mô tả symptom cụ thể.
- Test name, run ID, attempt ID và build/commit.
- Expected/actual hoặc exception.
- Root cause status và category.
- Bước tái hiện.
- Environment/configuration.
- Link stack trace và evidence.
- Frequency/retry history nếu có.
- Phạm vi ảnh hưởng đã biết và điều chưa xác định.

Tránh tạo một defect mới cho mọi lần chạy cùng một lỗi nếu đã có issue tương ứng. Có thể liên kết nhiều failure report vào cùng defect bằng fingerprint hoặc signature đã chuẩn hóa, nhưng vẫn giữ run/attempt riêng.

Không tự động gộp hai lỗi chỉ vì cùng exception class. Cần xét test, source frame, message pattern, service, correlation và evidence.

## 32. Fingerprint để nhóm failure

Fingerprint có thể giúp gom các failure có khả năng cùng nguyên nhân. Một fingerprint có thể kết hợp:

- Test ID hoặc normalized test name.
- Exception class.
- Một số frame đầu tiên thuộc application code.
- Error code hoặc normalized message.
- Service/component.
- Failure category.

Không đưa timestamp, run ID hoặc dữ liệu ngẫu nhiên vào fingerprint nếu muốn nhóm cùng một lỗi qua nhiều lần chạy. Ngược lại, không bỏ hết context tới mức hai lỗi khác nhau bị gộp.

Fingerprint chỉ là tín hiệu hỗ trợ triage, không phải bằng chứng chắc chắn hai failure có cùng root cause. Khi stack trace thay đổi do build hoặc refactor, có thể cần cập nhật fingerprint rule.

## 33. Định dạng mẫu cho failure report

Ví dụ một report có cấu trúc:

~~~yaml
failure:
  id: FAIL-8841
  outcome: TIMED_OUT
  test_id: OrderFlowTest.shouldConfirmOrder
  run_id: ci-8421
  job_id: integration-linux
  worker_id: worker-2
  attempt_id: 1
  source:
    commit: a1b2c3d4
    build: 4.8.2-test.17
    ref: refs/heads/main
  symptom:
    operation: await order status
    expected: CONFIRMED
    actual: PENDING
    timeout_seconds: 10
  exception:
    type: java.util.concurrent.TimeoutException
    message_redacted: confirmation not observed before deadline
    stacktrace_artifact: art-stack-01
  root_cause:
    status: SUSPECTED
    category: EXTERNAL_DEPENDENCY
    summary: consumer did not process the event before deadline
  correlation:
    trace_id: trace-order-8841
    request_id: req-1203
    message_id: msg-901
  evidence_manifest: evidence/FAIL-8841.yml
  cleanup:
    state: RELEASED
~~~

Đây là ví dụ schema minh họa. Tên field và enum cần thống nhất trong hệ thống report. Không ghi secret, raw payload nhạy cảm hoặc thông tin định danh cá nhân vào YAML được chia sẻ rộng.

## 34. Ví dụ report Markdown có thể gửi cho người điều tra

~~~markdown
### FAILED — OrderFlowTest.shouldConfirmOrder

**Symptom:** Order remained PENDING after the 10-second confirmation deadline.

**Execution:** run ci-8421 · worker-2 · attempt-1 · commit a1b2c3d4

**Expected / actual:** CONFIRMED / PENDING

**Exception:** java.util.concurrent.TimeoutException

**Failure location:** OrderAwaiter.await (OrderAwaiter.java:58)

**Root cause:** SUSPECTED — consumer did not process the event before the deadline.

**Evidence**
- Full stack trace: stacktrace-redacted.txt
- Distributed trace: trace-order-8841
- Consumer log: consumer-window-04.log
- API response: order-status-redacted.json
- Environment manifest: environment.yml

**Cleanup:** RELEASED

**Next investigation:** verify consumer build and event schema version for message msg-901.
~~~

Report này nêu rõ symptom, exception, vị trí lỗi, giả thuyết và bước điều tra tiếp theo. Các tên artifact cần được thay bằng link/reference thật do hệ thống lưu trữ cấp; không tạo link giả hoặc dùng đường dẫn local đã hết vòng đời.

## 35. Kiểm tra link và artifact trước khi publish report

Trước khi report được đánh dấu hoàn tất:

1. Xác minh artifact đã upload thành công.
2. Kiểm tra file không rỗng và đúng loại.
3. Kiểm tra manifest trỏ tới artifact ID/URI hợp lệ.
4. Kiểm tra link được gắn đúng run/test/attempt.
5. Xác minh người nhận dự kiến có quyền mở.
6. Kiểm tra retention/expiry.
7. Kiểm tra redaction trên nội dung hiển thị và artifact được chia sẻ.
8. Ghi rõ artifact nào không thu thập được và lý do.

Nếu upload thất bại, report không nên tạo link tới file không tồn tại. Ghi trạng thái NOT_CAPTURED, UPLOAD_FAILED hoặc trạng thái tương ứng và giữ log của bước upload để điều tra.

Không để bước publish report thất bại làm mất kết quả test gốc. Có thể lưu report cục bộ trong job và retry upload trong ngân sách cleanup, nhưng cần có giới hạn và trạng thái cuối rõ ràng.

## 36. Bảo vệ dữ liệu trong stack trace và evidence

Stack trace và artifact có thể chứa nhiều dữ liệu hơn dự kiến:

- Absolute path có username hoặc tên workspace.
- URL nội bộ, query string hoặc host.
- SQL statement và dữ liệu record.
- Authorization header, cookie hoặc token.
- Request/response body chứa thông tin cá nhân.
- Screenshot có tên, email, địa chỉ hoặc dữ liệu tài khoản.
- Thread dump chứa biến hoặc chuỗi nhạy cảm.

Áp dụng:

- Redaction theo loại dữ liệu và nguồn log.
- Tách raw artifact hạn chế truy cập khỏi display excerpt.
- Không ghi credential vào exception message.
- Dùng test data giả hoặc đã được làm sạch.
- Giới hạn quyền tải artifact.
- Thiết lập retention và xóa theo policy.
- Kiểm tra nội dung trước khi đính kèm vào defect công khai.

Không redaction đến mức làm mất thông tin kỹ thuật cần thiết. Có thể giữ host alias, account alias, error code, record ID giả và correlation ID để truy vết mà không lộ dữ liệu thật.

## 37. Đồng bộ timestamp và correlation ID

Khi ghép test report với log nhiều service, timestamp và correlation ID rất quan trọng:

- Dùng timestamp ISO-8601 có timezone, ưu tiên UTC trong log tập trung.
- Ghi thời điểm test bắt đầu, thao tác, failure và cleanup.
- Gắn run ID, test ID, attempt ID và worker ID vào log.
- Truyền correlation ID qua HTTP header/message metadata theo contract.
- Lưu trace ID/span ID khi có distributed tracing.
- Ghi message ID, request ID hoặc business reference để đối chiếu.
- Ghi clock source hoặc sai lệch thời gian nếu môi trường có vấn đề đồng bộ.

Đừng dựa vào thứ tự dòng log giữa các máy để suy luận thứ tự sự kiện nếu timestamp không đồng bộ. Với hệ thống phân tán, trace/span và sequence/offset có thể cung cấp quan hệ nhân quả tốt hơn timestamp đơn thuần.

## 38. Báo cáo lỗi khi không có stack trace

Một số failure không tạo stack trace:

- Process bị kill hoặc runner mất kết nối.
- Browser crash trước khi framework thu được exception.
- Assertion do hệ thống bên ngoài ghi nhận.
- Health check thất bại trước khi test process khởi động.
- Network partition làm mất phản hồi.
- Test bị hủy bởi CI hoặc người vận hành.

Trong trường hợp này, không tạo stack trace giả. Report nên ghi:

- Failure source và event dẫn đến kết thúc.
- Exit code hoặc signal nếu có.
- Last known state và timestamp.
- CI run/job link và runner identity.
- Process/container/browser logs còn lại.
- Resource manifest và cleanup state.
- Lý do không có stack trace.

Một report ghi rõ “stack trace không được tạo do runner bị terminate” hữu ích hơn một trường trống không giải thích.

## 39. Xử lý stack trace quá dài hoặc lặp

Một số lỗi có stack trace rất dài do recursion, retry wrapper, generated code hoặc framework. Cách xử lý:

- Giữ raw stack trace nguyên vẹn trong artifact.
- Tạo excerpt có giới hạn cho summary.
- Giữ exception class, message, cause và suppressed summary.
- Giữ các frame đầu tiên thuộc code ứng dụng.
- Nêu rõ excerpt đã bị rút gọn.
- Cung cấp link tới full trace.
- Không xóa frame chỉ vì nó không thuộc package ứng dụng nếu frame đó cần để hiểu call path.

Với stack trace lặp, có thể phát hiện pattern và ghi số frame đã rút gọn trong display. Không sửa raw artifact. Với lỗi recursion hoặc stack overflow, lưu cả log trước crash và crash dump nếu có.

## 40. Quy trình tạo failure report

Một pipeline có thể thực hiện các bước sau:

1. **Capture:** nhận test outcome, exception, assertion details và test context.
2. **Preserve:** lưu original exception, cause chain, suppressed exceptions và raw framework output.
3. **Enrich:** thêm run/test/attempt/build/environment/correlation metadata.
4. **Collect:** thu screenshot, trace, log, network, DB/message và resource manifest phù hợp.
5. **Redact:** tạo display-safe summary và artifact theo classification.
6. **Upload:** lưu artifact vào storage có retention/access policy.
7. **Link:** tạo manifest/reference và liên kết tới đúng run/job/attempt.
8. **Classify:** ghi outcome, category và root cause status; giữ unknown nếu chưa đủ bằng chứng.
9. **Validate:** kiểm tra link, quyền truy cập, file và redaction.
10. **Publish:** hiển thị summary, stack trace excerpt, evidence links và cleanup state.

Nếu một bước không thành công, ghi failure của chính bước report/collection. Ví dụ test đã fail nhưng screenshot upload thất bại; report vẫn cần giữ test failure và ghi artifact status là upload failed.

## 41. Troubleshooting report thiếu thông tin

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và xử lý |
|---|---|---|
| Chỉ có error message, không có stack | Reporter chỉ lưu message | Lưu throwable gốc và gọi formatter của framework |
| Không có cause chain | Exception bị wrap hoặc serializer bỏ cause | Giữ original throwable và serialize chain/suppressed |
| Stack trace chỉ có framework frames | Source mapping thiếu hoặc excerpt lọc sai | Giữ full trace, kiểm tra build symbols và frame filter |
| Không biết lỗi ở attempt nào | Retry ghi đè report | Gắn attempt ID và giữ artifact riêng từng lần |
| Link evidence bị 404 | Artifact hết hạn hoặc upload thất bại | Kiểm tra artifact ID, retention và upload result |
| Người nhận không mở được link | ACL hoặc identity khác | Kiểm tra quyền, không public hóa artifact nhạy cảm |
| Link mở nhầm test/run | Tên artifact không duy nhất | Dùng run/test/attempt ID và immutable artifact ID |
| Không nối được backend log | Thiếu correlation ID | Truyền request/message ID xuyên hệ thống |
| Report lộ secret | Redaction thiếu hoặc log dump | Revoke/rotate secret, giới hạn artifact và sửa capture |
| Root cause kết luận sai | Nhầm symptom/deepest cause với nguyên nhân | Hạ về suspected/unknown và thu bằng chứng bổ sung |
| Report quá dài | Nhúng toàn bộ log vào summary | Giữ summary ngắn, full log thành artifact |
| Screenshot không giải thích lỗi | Thiếu trace/network/DOM | Thu thêm artifact theo loại failure |

## 42. Những anti-pattern cần tránh

- **Chỉ hiển thị một dòng assertion:** không đủ context để tái hiện.
- **Ghi timeout là root cause:** timeout thường chỉ là symptom.
- **Chỉ lưu deepest cause:** có thể làm mất wrapper và ngữ nghĩa của exception ngoài.
- **Bỏ suppressed exception:** mất thông tin cleanup hoặc lỗi thứ cấp.
- **Chỉ lưu message, không lưu stack trace:** khó tìm source location.
- **Cắt stack trace mà không giữ bản đầy đủ:** mất bằng chứng cần cho điều tra sâu.
- **Chỉ link tới trang pipeline chung:** người đọc phải tìm run/job/test thủ công.
- **Dùng đường dẫn local của runner:** file có thể biến mất sau job.
- **Gộp artifact của nhiều attempt:** không biết bằng chứng thuộc lần chạy nào.
- **Tạo link giả hoặc ghép URL thủ công:** report trỏ tới tài nguyên sai.
- **Để artifact public để dễ chia sẻ:** có thể làm lộ dữ liệu hoặc credential.
- **Nhúng raw request/response vào report:** có thể lộ token hoặc dữ liệu cá nhân.
- **Không ghi correlation ID:** khó nối test với log/service khác.
- **Tự động gán root cause theo exception class:** phân loại không thay thế phân tích.
- **Để retry pass xóa dấu vết lần fail:** mất dữ liệu về flaky test.
- **Không ghi trạng thái thu thập artifact:** người đọc không biết link thiếu do đâu.

## 43. Checklist failure report

**Identity và context**

- [ ] Có run ID, job ID, worker ID, test ID và attempt ID.
- [ ] Có commit/build, ref và environment.
- [ ] Có test name, fixture/data ID và cấu hình runtime liên quan.
- [ ] Có timestamp, duration và deadline nếu là timeout.

**Lỗi và stack trace**

- [ ] Outcome và symptom được ghi rõ.
- [ ] Expected/actual hoặc request/response summary được cung cấp khi phù hợp.
- [ ] Exception type và message đã redact được hiển thị.
- [ ] Original stack trace, cause chain và suppressed exceptions được giữ.
- [ ] Excerpt nêu vị trí application code và link tới full trace.
- [ ] Root cause được đánh dấu confirmed, suspected, unknown hoặc not applicable.

**Evidence và truy vết**

- [ ] Có link tới artifact phù hợp với loại failure.
- [ ] Artifact gắn đúng run/test/attempt và có tên dễ hiểu.
- [ ] Link đã upload, kiểm tra quyền và retention.
- [ ] Có correlation/request/message/trace ID khi cần.
- [ ] Timestamp và timezone có thể đối chiếu với log.
- [ ] Retry history được giữ riêng cho từng attempt.

**Bảo mật và vận hành**

- [ ] Secret, token, cookie và dữ liệu cá nhân được redact.
- [ ] Raw evidence và display-safe report có quyền truy cập phù hợp.
- [ ] Cleanup state được báo riêng với test outcome.
- [ ] Artifact upload failure được ghi rõ, không tạo link giả.
- [ ] Report có bước điều tra tiếp theo nếu root cause chưa xác định.

Hiển thị lỗi gốc, stack trace và liên kết bằng chứng giúp failure report trở thành điểm bắt đầu điều tra thay vì chỉ là thông báo test đỏ. Hãy trình bày symptom và expected/actual rõ ràng, giữ nguyên exception chain cùng suppressed errors, phân biệt root cause đã xác minh với giả thuyết, và nối artifact bằng run/test/attempt/correlation ID. Khi link được upload, kiểm tra quyền, retention và redaction trước khi publish, nhóm có thể tái hiện lỗi nhanh hơn mà vẫn bảo vệ dữ liệu và giữ được lịch sử từng lần chạy.
