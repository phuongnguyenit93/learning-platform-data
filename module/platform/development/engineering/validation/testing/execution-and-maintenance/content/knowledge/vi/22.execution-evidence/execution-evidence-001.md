# Xác định bằng chứng cần lưu cho từng loại test

Kết quả pass/fail cho biết test đã đạt hay không đạt điều kiện, nhưng thường chưa đủ để giải thích vì sao. Khi một test thất bại, nhóm cần biết phiên bản source nào đã chạy, dữ liệu và môi trường nào được sử dụng, thao tác nào đã xảy ra, kết quả thực tế là gì và bằng chứng nào hỗ trợ kết luận. Nếu lưu quá ít, defect khó tái hiện. Nếu lưu tất cả mọi thứ, chi phí lưu trữ tăng, report khó đọc và dữ liệu nhạy cảm có thể bị phát tán.

**Xác định bằng chứng cần lưu cho từng loại test** là lựa chọn tập hợp artifact tối thiểu nhưng đủ để chứng minh kết quả, phân tích sai lệch và tái lập lần chạy. Loại test quyết định loại bằng chứng ưu tiên: unit test cần assertion và stack trace; API test cần request/response đã làm sạch; UI test cần screenshot hoặc trace; async test cần correlation ID và message lifecycle; performance test cần workload, percentile và metric tài nguyên.

Bài học này hướng dẫn cách thiết kế evidence theo test type, xác định thời điểm capture, tổ chức manifest, thu thập trong CI/CD, bảo vệ dữ liệu và liên kết bằng chứng với defect. Mục tiêu là tạo ra bằng chứng có ngữ cảnh, có thể đọc, truy vết được và được giữ trong thời hạn phù hợp.

Sau bài học, người học có thể:

- Phân biệt kết quả test, log, artifact, metadata và bằng chứng xác minh.
- Chọn bằng chứng cần thiết cho unit, component, integration, API, UI, database, async, performance, security và manual test.
- Xác định mức evidence tối thiểu, evidence bổ sung và evidence chỉ cần khi failure.
- Gắn run ID, test ID, attempt, commit, environment và correlation ID.
- Thu thập evidence đúng thời điểm trong vòng đời test.
- Tạo manifest và cấu trúc thư mục nhất quán.
- Upload report/log/artifact trong CI kể cả khi test thất bại.
- Kiểm tra tính đầy đủ, toàn vẹn và khả năng đọc của artifact.
- Redact secret và dữ liệu cá nhân trước khi lưu hoặc chia sẻ.
- Liên kết evidence với defect để người khác có thể điều tra và tái lập.

## 1. Bằng chứng thực thi là gì?

Bằng chứng thực thi là dữ liệu được tạo ra hoặc ghi nhận trong quá trình chạy test để chứng minh điều gì đã được kiểm tra, điều gì đã xảy ra và kết quả có đáp ứng expected result hay không.

Một bộ evidence tốt giúp trả lời năm câu hỏi:

1. **What:** Test case, requirement hoặc behavior nào đã được kiểm tra?
2. **Which build:** Source, commit, package và cấu hình nào đã chạy?
3. **Where:** Môi trường, runner, browser, database hoặc service nào được sử dụng?
4. **How:** Test đã thực hiện những thao tác và điều kiện nào?
5. **Result:** Expected và actual khác nhau ở đâu, bằng chứng nào hỗ trợ kết luận?

### 1.1. Phân biệt result, log và artifact

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Test result | Kết luận của test | Passed, failed, skipped, duration |
| Assertion detail | Điều kiện đã so sánh | Expected 201, actual 500 |
| Execution log | Diễn tiến thực thi | Step, timestamp, exception |
| Artifact | File được tạo trong lần chạy | Screenshot, trace, XML report |
| Environment metadata | Ngữ cảnh chạy | Commit, OS, browser, runner |
| Diagnostic evidence | Dữ liệu phục vụ điều tra | Request/response, DB state, stack trace |
| Provenance | Nguồn gốc và tính toàn vẹn | Artifact digest, build ID, signer |

Một file log không tự động là bằng chứng đầy đủ. Nếu log không có test ID, timestamp hoặc phiên bản build, người điều tra có thể không xác định được nó thuộc lần chạy nào.

### 1.2. Bằng chứng cần gắn với một lần chạy cụ thể

Cùng một test có thể chạy nhiều lần trên các commit, browser, dữ liệu hoặc cấu hình khác nhau. Vì vậy, evidence phải liên kết với một execution cụ thể.

Một định danh thực thi nên bao gồm:

- Run ID: lần chạy CI hoặc local.
- Test ID: định danh ổn định của test case.
- Attempt: lần thử thứ nhất, retry hoặc rerun.
- Commit/build ID: phiên bản source hoặc artifact.
- Environment: môi trường và cấu hình.
- Timestamp: thời điểm bắt đầu/kết thúc có timezone.

Không dùng tên test đơn lẻ làm khóa duy nhất cho artifact.

### 1.3. Bằng chứng không đồng nghĩa với việc lưu toàn bộ dữ liệu

Mục tiêu là lưu đủ để chứng minh và điều tra. Ví dụ, API test thường cần status, header quan trọng, body đã redacted và correlation ID; không nhất thiết cần lưu toàn bộ cookie hoặc payload chứa dữ liệu cá nhân.

Chọn evidence theo câu hỏi điều tra và mức rủi ro của dữ liệu.

## 2. Nguyên tắc chọn bằng chứng

Có thể dùng sáu nguyên tắc để quyết định artifact nào cần lưu.

### 2.1. Đủ để chứng minh expected và actual

Evidence phải cho thấy điều kiện mong đợi và kết quả quan sát được. Chỉ ghi “assertion failed” mà không có expected/actual sẽ làm tăng thời gian điều tra.

Ví dụ:

- Expected: HTTP 201.
- Actual: HTTP 409.
- Context: POST /orders, test ID, request ID và thời điểm.
- Evidence: response status/body đã làm sạch và server log cùng correlation ID.

### 2.2. Chọn theo loại test

Unit test không cần HAR. Performance test không thể chỉ dựa vào screenshot. Async test cần event/job identity. Dùng một policy chung về metadata, nhưng chọn artifact chuyên biệt theo test type.

### 2.3. Capture gần thời điểm xảy ra sự kiện

Một số trạng thái chỉ tồn tại trong thời gian ngắn: modal tự đóng, queue message bị consume, transaction rollback, container dừng hoặc browser chuyển trang. Capture sau teardown có thể làm mất bằng chứng.

Xác định điểm capture trước khi viết test hook.

### 2.4. Ưu tiên evidence có thể tái lập

Lưu seed, fixture reference, config, browser version, workload và worker count khi chúng ảnh hưởng kết quả. Không cần sao chép toàn bộ dữ liệu nếu có thể lưu một reference ổn định tới fixture đã version hóa.

### 2.5. Có thể đọc và truy vết

Artifact cần có tên rõ, format phổ biến, metadata và liên kết trong test report/defect. File có thể mở được nhưng không biết thuộc attempt nào vẫn là evidence yếu.

### 2.6. Thu thập có kiểm soát

Không bật mọi recording ở mức tối đa cho tất cả test. Dùng các mức:

- **Always:** result, metadata cơ bản và report chính.
- **On failure:** screenshot, stack trace chi tiết, request lỗi, DB snapshot chọn lọc.
- **On retry hoặc điều tra:** trace, video, HAR, performance profile.
- **On demand:** dump lớn hoặc dữ liệu chuyên sâu có thời hạn ngắn và quyền truy cập hạn chế.

## 3. Quy trình chọn evidence cho một test

Trước khi quyết định lưu file nào, hãy xác định mục tiêu kiểm chứng và cách thất bại có thể xảy ra.

### 3.1. Bắt đầu từ assertion và side effect

Đọc test case và liệt kê:

- Input hoặc fixture.
- Action được thực hiện.
- Expected result.
- Side effect cần xác minh.
- Dependency ngoài.
- Failure mode có thể xảy ra.

Ví dụ test tạo đơn hàng:

- Input: sản phẩm, số lượng, customer fixture.
- Action: gọi API tạo đơn.
- Expected: HTTP 201, order ID hợp lệ.
- Side effect: một order được lưu và một event được publish.
- Failure mode: API trả 500, duplicate order, event bị thiếu hoặc event bị publish hai lần.

Từ đó chọn response evidence, database assertion, outbox/event evidence và correlation ID.

### 3.2. Phân biệt evidence bắt buộc và evidence chẩn đoán

Evidence bắt buộc chứng minh test đã chạy và kết quả của nó. Evidence chẩn đoán được thu thập để giải thích failure hoặc điều tra sâu hơn.

| Mức | Mục đích | Ví dụ |
|---|---|---|
| Required | Chứng minh execution và outcome | Test ID, status, duration, report |
| Diagnostic | Tìm nguyên nhân khi fail | Stack trace, screenshot, request lỗi |
| Deep diagnostic | Điều tra timing hoặc race khó tái hiện | Full trace, thread dump, HAR, performance profile |
| Audit/provenance | Xác định nguồn gốc artifact | Commit, image digest, checksum, signer |

### 3.3. Chọn evidence theo rủi ro

Một test kiểm tra format chuỗi có thể chỉ cần result và assertion detail. Test thanh toán, phân quyền hoặc migration cần evidence sâu hơn vì tác động của lỗi lớn.

Không dùng mức độ quan trọng của tên test làm lý do lưu dữ liệu nhạy cảm không cần thiết. Rủi ro cao cần bằng chứng có kiểm soát, không phải dump không giới hạn.

## 4. Ma trận evidence theo loại test

Bảng dưới đây là điểm bắt đầu. Mỗi dự án cần điều chỉnh theo framework, kiến trúc và chính sách dữ liệu.

| Loại test | Evidence bắt buộc | Evidence khi fail hoặc điều tra | Metadata quan trọng |
|---|---|---|---|
| Unit | Test result, assertion, stack trace | Input đã chuẩn hóa, seed, diff state | Test ID, commit, runtime |
| Component | Result, fixture/config, service log | Dependency stub, request log, container log | Component version, fixture |
| Integration | Result, service log, dependency health | DB state chọn lọc, trace, container logs | Service versions, topology |
| API | Method/path, status, headers quan trọng, body đã redacted | Request/response detail, network timing, server trace | Correlation ID, API version |
| UI/E2E | Result, browser/version, screenshot khi fail | Video, trace, console, network | Browser, viewport, test data ref |
| Database | Query/assertion result, SQLState | Transaction/lock evidence, row state, migration log | DB engine/version, isolation |
| Async/message | Job/event ID, state, result, correlation ID | Payload đã lọc, retry/DLQ, consumer log | Topic/queue, partition/offset |
| Performance/load | Workload, duration, percentiles, error rate | Raw samples, resource metrics, profiler | Runner size, target version |
| Security | Scanner/version, finding ID, severity, rule | Sanitized reproduction, affected component | Commit, ruleset, artifact digest |
| Manual/exploratory | Steps, expected/actual, environment | Screenshot/video, console/network | Tester, timestamp, build |
| Regression/visual | Baseline/actual/diff | Trace và viewport metadata | Baseline version, browser |
| CI orchestration | Stage result, exit code, dependency state | Job log, runner diagnostic, artifact upload result | Pipeline/run ID, attempt |

### 4.1. Ma trận theo điều kiện thu thập

| Artifact | Luôn lưu? | Chỉ khi fail? | Khi điều tra sâu? |
|---|---|---|---|
| Test result và duration | Có | - | - |
| Commit/build/environment metadata | Có | - | - |
| Stack trace | Khi test fail | Có | Có |
| Screenshot | Với UI theo policy | Thường có | Có |
| Video | Không nhất thiết | Theo flaky/UI policy | Có |
| Browser trace/HAR | Không nhất thiết | Theo test suite | Có |
| API request/response đã lọc | Theo API policy | Có | Có |
| DB dump | Không | Không mặc định | Chỉ phần dữ liệu đã chọn |
| Thread dump/profiler | Không | Theo timeout policy | Có |
| Raw performance samples | Theo load test policy | - | Có |
| Security report | Có cho scan bắt buộc | - | Chi tiết hạn chế quyền |
| Cleanup result | Khi tạo resource | Khi cleanup fail | Có |

## 5. Evidence cho unit test

Unit test thường chạy nhanh và có phạm vi hẹp. Bằng chứng nên tập trung vào assertion, exception và input đủ để tái lập.

### 5.1. Tập evidence tối thiểu

- Test class và test method.
- Trạng thái pass/fail/skipped.
- Expected và actual khi assertion fail.
- Exception type, message và stack trace.
- Duration.
- Commit/build ID và runtime version.
- Parameter hoặc fixture reference đã được làm sạch.

### 5.2. Test report XML

JUnit XML là format phổ biến để CI tổng hợp test result. Với Maven Surefire, report thường nằm trong `target/surefire-reports/`; integration test chạy qua Failsafe thường có report trong `target/failsafe-reports/`. Với Gradle, XML test result thường nằm dưới `build/test-results/`.

Không giả định mọi framework tạo XML giống hệt nhau. Kiểm tra schema và cách CI parser diễn giải skipped, failure và error.

### 5.3. Assertion detail

Một assertion nên cung cấp expected và actual rõ ràng:

~~~java
assertEquals(
    "APPROVED",
    payment.status(),
    "Payment status should reflect the accepted authorization"
);
~~~

Nếu test dùng parameterized input, report cần nhận diện invocation hoặc argument set. Tránh ghi toàn bộ object có thể chứa token hoặc dữ liệu cá nhân; log các field liên quan tới assertion.

### 5.4. Randomized/property-based test

Nếu test sinh input ngẫu nhiên, lưu seed và thông tin generator:

- Seed.
- Số vòng lặp/property trials.
- Shrunk/minimized counterexample nếu framework hỗ trợ.
- Phiên bản generator/framework.
- Input đã làm sạch gây failure.

Không chỉ lưu seed nếu generator phụ thuộc version hoặc thứ tự thực thi. Lưu thêm version để có thể chạy lại cùng điều kiện.

### 5.5. Coverage là evidence bổ sung

Coverage cho biết code nào được thực thi, không chứng minh assertion đã kiểm tra đúng behavior. Lưu coverage report theo commit và test suite, nhưng không dùng tỷ lệ coverage thay thế test result hoặc chất lượng assertion.

## 6. Evidence cho component và integration test

Component/integration test kiểm tra nhiều thành phần phối hợp, do đó evidence cần cho thấy trạng thái của dependency và ranh giới giữa các service.

### 6.1. Tập evidence tối thiểu

- Test result và assertion detail.
- Phiên bản component/service.
- Dependency versions hoặc container image.
- Cấu hình test và fixture reference.
- Service log quanh thời điểm test.
- Health/readiness state của dependency.
- Correlation ID hoặc request ID.
- Kết quả cleanup resource.

### 6.2. Service log có ngữ cảnh

Log cần có timestamp, severity, service name, version và correlation ID. Nếu nhiều service tham gia, lưu log theo từng service hoặc liên kết tới log backend.

Không gom toàn bộ log của môi trường dùng chung mà không lọc theo time window hoặc request ID; điều đó làm report lớn và có thể đưa dữ liệu của người dùng khác vào artifact.

### 6.3. Container và dependency evidence

Khi dùng containerized test environment, có thể lưu:

- Image name và digest.
- Container start/health status.
- Startup log.
- Exit code và termination reason.
- Port mapping cần thiết.
- Service configuration đã loại bỏ secret.

Không cần lưu toàn bộ filesystem của container nếu log và image digest đủ để tái lập.

### 6.4. Integration contract

Khi test kiểm tra tương tác service-to-service, evidence nên cho thấy:

- Consumer gửi gì ở mức contract.
- Provider trả về gì.
- Schema/version nào được sử dụng.
- Status và timing.
- Correlation ID.
- Contract validation result.

Payload cần được redacted và giới hạn theo field liên quan.

## 7. Evidence cho API test

API test cần chứng minh request đúng contract và response/side effect đúng expected. Evidence phải đủ chi tiết để phân biệt lỗi client, gateway, service và dependency.

### 7.1. Tập evidence tối thiểu

- HTTP method và path đã loại bỏ secret/query nhạy cảm.
- API version hoặc content type.
- Status code.
- Header quan trọng như Location, ETag, Retry-After hoặc correlation ID.
- Response body đã redacted hoặc field assertion liên quan.
- Duration/timing.
- Request ID hoặc trace ID.
- Test ID và attempt.

### 7.2. Request/response có chọn lọc

Ví dụ manifest API:

~~~json
{
  "method": "POST",
  "path": "/api/v2/orders",
  "status": 201,
  "content_type": "application/json",
  "correlation_id": "corr-test-1842",
  "duration_ms": 146,
  "assertions": {
    "order_id_present": true,
    "status": "CREATED"
  },
  "body_capture": "redacted-summary"
}
~~~

Đây là ví dụ minh họa, không phải payload thực. Lưu field cần kiểm tra thay vì mặc định lưu mọi request/response body.

### 7.3. Header nhạy cảm

Không lưu nguyên vẹn:

- Authorization.
- Cookie/Set-Cookie.
- Access/refresh token.
- API key.
- Signed URL.
- Session identifier.

Có thể lưu tên header và trạng thái đã redacted để chứng minh header tồn tại mà không lộ giá trị.

### 7.4. HTTP error và network failure

Phân biệt response 4xx/5xx với lỗi không nhận được response. Request timeout, DNS failure, connection reset và HTTP 500 là các loại sự kiện khác nhau. Evidence nên ghi loại failure, timing và status nếu có.

### 7.5. API side effect

Với API tạo hoặc cập nhật dữ liệu, response thành công chưa chứng minh side effect đúng. Lưu assertion về resource được tạo, số lượng record liên quan hoặc event được phát ra. Chỉ lấy dữ liệu chọn lọc qua test API/repository, không dump toàn bảng.

## 8. Evidence cho UI và end-to-end test

UI test cần ghi lại trạng thái người dùng nhìn thấy và chuỗi tương tác dẫn tới kết quả.

### 8.1. Tập evidence tối thiểu

- Test ID, step/action thất bại.
- Browser name/version.
- OS, viewport, device scale factor.
- Screenshot tại điểm fail.
- Console/page error summary.
- Request/response lỗi có liên quan.
- Trace hoặc video theo policy.
- Test data reference và account alias đã làm sạch.

### 8.2. Screenshot

Screenshot phù hợp cho layout, nội dung, modal, toast, validation và trạng thái element. Ghi rõ screenshot là viewport, full-page hay element-level. Với visual regression, giữ baseline, actual và diff cùng metadata browser/viewport.

### 8.3. Video và trace

Video cho thấy trình tự thao tác; trace cho thấy action, timing, DOM snapshot và network event. Lưu chúng khi cần phân tích animation, race condition, locator timeout hoặc lỗi chỉ xuất hiện thoáng qua.

Đóng browser context đúng cách để recorder hoàn tất. Mỗi retry cần artifact path riêng.

### 8.4. Browser console và network

Thu thập JavaScript exception, console error, request failure và HTTP response lỗi. Không coi mọi console warning là defect; giữ severity và source URL để người điều tra phân loại.

### 8.5. Screenshot không thay thế state

Một screenshot chỉ cho biết giao diện tại một thời điểm. Nếu cần biết request nào gây trạng thái đó, phải liên kết screenshot với trace/network evidence bằng cùng test ID, timestamp và correlation ID.

## 9. Evidence cho asynchronous và message-driven test

Async test thường có khoảng thời gian giữa request khởi tạo và kết quả cuối. Chỉ lưu response ban đầu có thể không chứng minh job đã hoàn tất.

### 9.1. Tập evidence tối thiểu

- Operation/job ID.
- Correlation ID.
- Message ID hoặc event ID.
- Queue/topic/subscription.
- Trạng thái job theo timeline.
- Consumer result và retry count.
- Expected/actual event hoặc state.
- Thời gian enqueue, consume, complete.
- Kết quả cleanup hoặc message disposition.

### 9.2. Message lifecycle

Với message broker, evidence có thể gồm:

- Producer publish result.
- Topic/queue và routing key.
- Partition/offset nếu nền tảng cung cấp.
- Consumer group/subscription.
- Delivery attempt.
- Ack/nack hoặc disposition.
- Dead-letter routing nếu có.
- Consumer log liên kết bằng correlation ID.

Không lưu payload đầy đủ nếu chỉ cần message ID, schema version và một số field assertion. Redact dữ liệu cá nhân và secret.

### 9.3. Eventual consistency

Nếu test chờ trạng thái cuối, lưu:

- Trạng thái ban đầu.
- Các mốc polling hoặc event nhận được.
- Deadline/timeout.
- Trạng thái cuối.
- Tổng thời gian hoàn tất.
- Số lần retry hoặc redelivery.

Điều này giúp phân biệt job thật sự không hoàn tất với test timeout quá sớm.

### 9.4. Duplicate và idempotency

Khi kiểm tra duplicate event hoặc retry, lưu event ID, idempotency key đã được làm sạch, số lần delivery và số lần side effect được ghi nhận. Không lưu secret key hoặc token dùng để xác thực.

### 9.5. Dead-letter queue

Nếu message vào DLQ, lưu DLQ reference, reason, delivery count, consumer version và correlation ID. Payload cần được bảo vệ theo cùng chính sách dữ liệu của queue gốc.

## 10. Evidence cho database và transaction test

Database test cần chứng minh trạng thái dữ liệu trước/sau và kết quả transaction.

### 10.1. Tập evidence tối thiểu

- DB engine và version.
- Schema/migration version.
- Test ID và fixture reference.
- SQLState/error code khi lỗi.
- Isolation level.
- Transaction outcome: commit/rollback.
- Assertion về row count hoặc field liên quan.
- Lock/deadlock evidence nếu test concurrency.
- Cleanup result.

### 10.2. Chụp trạng thái có chọn lọc

Lưu khóa record, trạng thái cần assertion và timestamp. Tránh dump toàn bộ database. Với dữ liệu nhạy cảm, lưu hash hoặc reference nếu giá trị thật không cần để điều tra.

Ví dụ:

~~~json
{
  "entity": "orders",
  "test_reference": "order-test-1842",
  "before": {
    "matching_rows": 0
  },
  "after": {
    "matching_rows": 1,
    "status": "CREATED"
  },
  "transaction": "COMMITTED"
}
~~~

### 10.3. Transaction rollback

Nếu test xác minh rollback, evidence cần cho thấy:

- Transaction đã bắt đầu.
- Operation gây lỗi.
- SQLState hoặc exception.
- Transaction rollback.
- Record không tồn tại hoặc state không thay đổi sau rollback.

Chỉ ghi “rollback expected” mà không assertion trạng thái sau rollback là chưa đủ.

### 10.4. Concurrency và lock

Với test deadlock/locking, lưu:

- Transaction/test ID.
- Thứ tự operation.
- Isolation level.
- Lock wait duration.
- Deadlock victim hoặc SQLState.
- Database log/diagnostic reference.
- Worker count và thời điểm.

Không lưu snapshot lớn hoặc query chứa dữ liệu nhạy cảm nếu không cần.

### 10.5. Migration test

Evidence nên ghi schema version trước/sau, migration identifier, execution log, checksum và kết quả validation. Nếu migration fail, giữ log lỗi và trạng thái schema để biết rollback/repair có hoàn tất hay không.

## 11. Evidence cho performance và load test

Performance test cần bằng chứng định lượng và mô tả workload. Một con số average đơn lẻ không đủ để đánh giá.

### 11.1. Tập evidence tối thiểu

- Test plan/workload profile.
- Thời gian warm-up và measurement window.
- Số virtual users hoặc request rate.
- Ramp-up, duration và think time.
- Throughput.
- p50, p90, p95, p99 latency.
- Error rate và timeout count.
- CPU, memory, network và database metrics.
- Target system version/configuration.
- Runner size và load generator version.

### 11.2. Kết quả phải gắn với workload

Ví dụ, p95 latency 400 ms chỉ có ý nghĩa khi biết endpoint, concurrency, request mix, thời gian đo và môi trường. Hai lần chạy với workload khác nhau không thể so sánh trực tiếp.

### 11.3. Raw samples và summary

Lưu summary cho review nhanh và raw sample ở nơi có quyền truy cập phù hợp để phân tích sâu. Raw data có thể lớn; dùng retention riêng và lưu reference thay vì nhúng vào test report.

### 11.4. Resource metrics

Thu thập metric của cả client và server:

- CPU và memory của load generator.
- CPU, heap, GC và thread pool của service.
- Database connections, query latency và lock wait.
- Network throughput và packet/error metrics.
- Queue lag nếu workload có async processing.

Nếu load generator bão hòa, kết quả không phản ánh đúng capacity của target.

### 11.5. Baseline và regression

Lưu baseline version, commit, environment, workload và tool version. Khi so sánh, ghi delta tuyệt đối và phần trăm. Không chỉ đánh dấu fail dựa trên một percentile nếu sample size quá nhỏ hoặc môi trường có biến động lớn.

## 12. Evidence cho security và compliance test

Security evidence cần đủ để xác minh finding nhưng phải tránh làm lộ secret hoặc cung cấp dữ liệu khai thác không cần thiết.

### 12.1. Tập evidence tối thiểu

- Scanner/tool và version.
- Ruleset/signature database version.
- Commit hoặc artifact digest được scan.
- Finding ID, severity và confidence.
- Component/file/endpoint bị ảnh hưởng.
- Rule/CWE/CVE reference khi phù hợp.
- Timestamp và scan profile.
- Kết quả policy gate.

### 12.2. Finding có thể truy vết

Mỗi finding nên có định danh ổn định, trạng thái triage, owner và disposition. Nếu finding được miễn trừ, lưu lý do, người phê duyệt và thời hạn hết hiệu lực.

### 12.3. Sanitized reproduction

Lưu mô tả tái hiện ở mức an toàn, input đã làm sạch và bằng chứng cần thiết. Không lưu credential, private key, token hoặc dữ liệu thật trong report. Không đưa nội dung khai thác chi tiết vượt quá nhu cầu xác minh finding.

### 12.4. Scan không chạy khác với scan pass

Nếu scanner timeout, thiếu credential hoặc không tải được ruleset, trạng thái là scan incomplete/error. Không coi việc không có finding trong một lần scan không hoàn tất là pass.

### 12.5. Provenance

Với artifact cần kiểm soát nguồn gốc, lưu image/package digest, build ID, signature verification result và nguồn tạo artifact. Điều này giúp xác định đúng artifact đã được kiểm thử và scan.

## 13. Evidence cho manual và exploratory test

Manual test cần ghi rõ người thực hiện, môi trường và các bước để người khác có thể lặp lại.

### 13.1. Tập evidence tối thiểu

- Test case hoặc charter.
- Tester/owner hoặc alias.
- Build/version.
- Environment/browser/device.
- Preconditions và test data reference.
- Steps thực hiện.
- Expected và actual.
- Result và timestamp.
- Defect ID nếu fail.

### 13.2. Steps cần cụ thể

Mỗi bước nên mô tả hành động có thể lặp lại. Tránh ghi chung chung như “thực hiện checkout” nếu không có dữ liệu và điều kiện đầu vào.

### 13.3. Screenshot và video

Dùng screenshot để ghi trạng thái quan trọng, video khi chuỗi thao tác cần được quan sát. Gắn mỗi ảnh/video với step number hoặc timestamp để tránh người đọc phải đoán nó minh họa bước nào.

### 13.4. Exploratory charter

Với exploratory testing, lưu:

- Mục tiêu/charter.
- Phạm vi và giới hạn.
- Thời gian phiên test.
- Khu vực đã khám phá.
- Kịch bản hoặc heuristic sử dụng.
- Quan sát và câu hỏi còn mở.
- Defect và evidence liên quan.

Không ép exploratory test thành danh sách step cứng, nhưng vẫn cần ghi lại hành trình đủ để chia sẻ phát hiện.

## 14. Evidence cho regression và flaky test

Regression test cần chứng minh behavior trước đây vẫn đúng. Flaky test cần giữ được lịch sử attempt để phân biệt lỗi thật với sự không ổn định của test hoặc môi trường.

### 14.1. Regression evidence

- Test ID và requirement reference.
- Baseline/version được xác nhận.
- Current commit/build.
- Expected/actual.
- Test result và duration.
- Artifact diff nếu là visual regression.
- Dependency/config thay đổi có liên quan.

### 14.2. Flaky evidence theo attempt

Mỗi attempt cần có thư mục riêng và lưu:

- Attempt number.
- Start/end timestamp.
- Worker/shard.
- Random seed.
- Browser/runner metadata.
- Failure reason.
- Screenshot/trace/log.
- Retry decision và kết quả cuối.

Không ghi đè failure đầu tiên bằng artifact của retry pass.

### 14.3. Phân biệt flaky và recovered

Nếu attempt đầu fail nhưng retry pass, trạng thái cuối có thể được policy xem là recovered. Tuy nhiên, test vẫn có dấu hiệu flaky. Lưu cả failure đầu, retry count và tỷ lệ lặp lại để theo dõi.

### 14.4. Test order và parallelism

Khi failure chỉ xảy ra trong suite song song, lưu worker count, shard ID, test order nếu có, namespace và resource contention. Các dữ liệu này giúp điều tra shared state và race condition.

## 15. Thời điểm capture evidence trong vòng đời test

Capture sai thời điểm có thể làm mất trạng thái quan trọng hoặc tạo artifact không đầy đủ.

### 15.1. Trước, trong và sau test

| Thời điểm | Evidence | Mục đích |
|---|---|---|
| Trước test | Build/environment/fixture reference | Biết điều kiện đầu vào |
| Khi bắt đầu | Test ID, attempt, timestamp | Định danh execution |
| Trong test | Action, request, event, metric | Ghi lại diễn tiến cần thiết |
| Khi assertion fail | Expected/actual, screenshot, stack trace | Giữ trạng thái lỗi |
| Trước teardown | DB state chọn lọc, console, trace | Thu evidence trước khi state biến mất |
| Sau teardown | Cleanup result, final status | Xác nhận thu hồi tài nguyên |
| Cuối job | Test report, manifest, artifact upload result | Tổng hợp và truy vết |

### 15.2. Giữ evidence trước khi cleanup

Nếu teardown xóa record, purge queue hoặc đóng browser, capture cần diễn ra trước hành động đó. Có thể lưu snapshot đã lọc rồi mới cleanup.

Không trì hoãn capture tới cuối suite nếu state có thể bị test khác thay đổi.

### 15.3. Không để capture error che test failure

Nếu screenshot hoặc log collection thất bại, giữ nguyên exception gốc và ghi capture error riêng. Report nên có hai trường:

- Test outcome.
- Evidence collection outcome.

Ví dụ test fail và screenshot capture fail vẫn phải được báo là test failure, kèm thông tin evidence incomplete.

### 15.4. Xác minh artifact đã flush

Một số artifact chỉ hoàn tất sau khi đóng context/process hoặc dừng recorder. Xác minh file tồn tại, kích thước hợp lý và có thể mở trước khi upload.

## 16. Manifest và cấu trúc lưu evidence

Manifest là bản kê artifact cho một lần chạy. Nó giúp CI, defect tracker và người điều tra tìm đúng bằng chứng.

### 16.1. Cấu trúc thư mục

Ví dụ:

~~~text
artifacts/
  run-CI-1842/
    api/
      orders.create/
        attempt-1/
          result.json
          request-summary.json
          response-summary.json
          service-log.txt
          manifest.json
    ui/
      checkout.submit/
        attempt-1/
          result.json
          screenshot-failure.png
          trace.zip
          browser-console.json
          manifest.json
    performance/
      checkout-load/
        attempt-1/
          summary.json
          raw-samples.csv
          resource-metrics.csv
          manifest.json
~~~

Cấu trúc trên là ví dụ. Tên thư mục cần được chuẩn hóa an toàn và không chứa email, token hoặc dữ liệu cá nhân.

### 16.2. Metadata chung

Mỗi manifest nên chứa:

| Trường | Mục đích |
|---|---|
| run_id | Lần chạy tổng thể |
| test_id | Test case ổn định |
| test_type | Unit/API/UI/async/performance... |
| attempt | Lần thử |
| commit/build_id | Source hoặc artifact version |
| environment | Môi trường |
| runner | OS, image, CPU/RAM |
| started_at/finished_at | Thời gian có timezone |
| result | Pass/fail/skipped/canceled |
| failure_category | Assertion, timeout, infrastructure... |
| data_reference | Fixture/namespace đã làm sạch |
| correlation_id | Liên kết service/event |
| artifacts | Danh sách file và loại evidence |

### 16.3. Manifest JSON mẫu

~~~json
{
  "run_id": "CI-1842",
  "test_id": "orders.create",
  "test_type": "api-integration",
  "attempt": 1,
  "commit": "7f3a2c1",
  "environment": "staging-test",
  "started_at": "2026-12-11T04:30:00Z",
  "finished_at": "2026-12-11T04:30:01Z",
  "result": "FAILED",
  "failure_category": "unexpected-http-status",
  "correlation_id": "corr-test-1842",
  "data_reference": "fixture-orders-v4",
  "artifacts": [
    {
      "type": "test-report",
      "path": "result.json"
    },
    {
      "type": "api-response-summary",
      "path": "response-summary.json"
    },
    {
      "type": "service-log",
      "path": "service-log.txt"
    }
  ]
}
~~~

Không đưa raw credential, cookie hoặc full production payload vào manifest. Giá trị timestamp, commit và artifact path phải lấy từ execution thật.

### 16.4. Checksum và tính toàn vẹn

Với artifact quan trọng hoặc lưu lâu dài, có thể tính checksum như SHA-256 và ghi vào manifest. Checksum giúp phát hiện file bị thay đổi hoặc hỏng trong quá trình truyền. Nó không chứng minh nội dung đúng; cần giữ nguồn tạo artifact và quyền truy cập.

### 16.5. Không nhúng artifact lớn vào report

Report nên chứa reference tới video, trace, HAR hoặc raw performance data. Tránh nhúng file lớn vào HTML/XML report khiến parser chậm hoặc report khó tải.

## 17. Thu thập evidence trong CI/CD

CI cần bảo đảm artifact được lưu ngay cả khi test command thất bại.

### 17.1. Tách test outcome khỏi upload outcome

Pipeline nên báo riêng:

- Test command result.
- Report generation result.
- Artifact validation result.
- Artifact upload result.
- Cleanup result.
- Pipeline gate result.

Upload thành công không làm test pass. Upload thất bại cũng không nên che mất test failure gốc.

### 17.2. Upload khi job fail

Ví dụ GitHub Actions:

~~~yaml
- name: Run tests
  run: ./mvnw -B verify

- name: Upload test evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: test-evidence
    path: |
      target/surefire-reports/
      target/failsafe-reports/
      artifacts/
    if-no-files-found: ignore
    retention-days: 7
~~~

Đây là ví dụ minh họa. Đặt retention theo policy của tổ chức và giới hạn quyền truy cập với artifact chứa log hoặc payload.

### 17.3. Artifact path phải rõ

Mỗi job nên upload đúng thư mục output. Không dùng wildcard quá rộng có thể lấy nhầm file secret hoặc workspace cache.

Nếu một thư mục không tồn tại khi test fail sớm, ghi rõ artifact missing thay vì kết luận test không tạo lỗi.

### 17.4. Job tổng hợp

Một job tổng hợp có thể:

- Download report từ các shard.
- Kiểm tra manifest.
- Tạo summary.
- Xác định artifact thiếu.
- Liên kết run ID và defect.
- Tính completeness metric.

Job tổng hợp phải giữ trạng thái test/gate ban đầu. Không biến một run thất bại thành pass chỉ vì bước tổng hợp hoàn thành.

### 17.5. Retention theo loại evidence

Có thể giữ result metadata lâu hơn video/HAR. Raw performance sample, browser trace và network capture có thể có retention ngắn hơn do dung lượng hoặc dữ liệu nhạy cảm.

## 18. Đánh giá chất lượng evidence

Evidence không chỉ cần tồn tại. Nó cần đúng, đủ, đọc được và liên kết được với test.

### 18.1. Evidence completeness

Định nghĩa tập artifact bắt buộc theo test type. Ví dụ:

- Unit failure: result + stack trace + test ID.
- API failure: result + status + response summary + correlation ID.
- UI failure: result + screenshot + browser metadata.
- Async failure: result + job/event ID + timeline.
- Performance run: workload + percentile + error rate + resource metric.

Tính completeness theo policy thay vì đếm số file.

### 18.2. Evidence validity

Kiểm tra:

- File tồn tại và có kích thước hợp lý.
- Format mở được.
- Metadata không thiếu.
- Timestamp hợp lệ.
- Artifact đúng attempt.
- Nội dung không bị truncate.
- Correlation ID khớp giữa test và log.
- Checksum đúng nếu có.

### 18.3. Evidence relevance

Artifact phải hỗ trợ câu hỏi điều tra. Một log toàn hệ thống kéo dài nhiều giờ có thể chứa thông tin nhưng ít liên quan. Ưu tiên time window và identifier chính xác.

### 18.4. Evidence integrity

Giữ nguồn tạo, timestamp và checksum khi cần. Hạn chế chỉnh sửa artifact gốc; nếu cần redact, tạo bản sanitized riêng và ghi quan hệ với bản gốc theo policy.

### 18.5. Evidence collection failure

Ghi nhận capture failure như một trạng thái riêng. Ví dụ:

- Test failed, screenshot missing.
- Test passed, report upload failed.
- Test timed out, runner mất nên log incomplete.
- Security scan incomplete do ruleset download error.

Điều này giúp nhóm phân biệt test defect với evidence pipeline defect.

## 19. Bảo vệ dữ liệu và quản lý retention

Bằng chứng thực thi có thể chứa dữ liệu nhạy cảm hơn dự kiến. Cần áp dụng data minimization trước khi ghi, không chỉ sau khi upload.

### 19.1. Dữ liệu cần bảo vệ

- Password, token, API key, cookie và session.
- Email, số điện thoại, địa chỉ và định danh cá nhân.
- Payment data và dữ liệu khách hàng.
- Request/response body.
- Database row và query result.
- Screenshot/video của trang quản trị.
- URL query parameter chứa secret.
- Internal hostname, path hoặc source fragment.

### 19.2. Redaction

Có thể áp dụng:

- Thay giá trị bằng placeholder.
- Chỉ giữ field cần assertion.
- Mask vùng UI nhạy cảm.
- Loại bỏ Authorization/Cookie header.
- Không ghi request/response body nếu không cần.
- Hash identifier khi giá trị gốc không cần thiết.
- Dùng test data giả lập.

Redaction cần được kiểm tra bằng test hoặc review mẫu artifact. Một regex đơn giản có thể bỏ sót secret trong nested JSON, URL encoding hoặc log message.

### 19.3. Quyền truy cập

Phân quyền theo vai trò:

- Developer/tester: truy cập evidence của dự án.
- Security/compliance: truy cập evidence nhạy cảm theo nhiệm vụ.
- External contributor: chỉ nhận bản đã làm sạch.
- Public issue: không đính kèm log/trace có dữ liệu nội bộ.

Không dùng link artifact công khai cho convenience nếu nội dung chứa dữ liệu nội bộ.

### 19.4. Retention và xóa

Retention cần căn cứ vào:

- Thời gian xử lý defect.
- Audit/compliance requirement.
- Dung lượng.
- Mức nhạy cảm.
- Khả năng tái tạo evidence.
- Chính sách lưu trữ của tổ chức.

Khi hết hạn, xóa theo cơ chế quản lý artifact và backup tương ứng. Không giữ trace/HAR vô thời hạn nếu chứa session hoặc payload.

## 20. Liên kết evidence với defect và tái lập

Evidence có ích khi người nhận defect có thể tìm thấy và hiểu nó mà không cần hỏi lại người tạo.

### 20.1. Nội dung defect

Một defect report nên có:

- Summary ngắn.
- Build/commit và environment.
- Test ID, run ID và attempt.
- Preconditions và data reference.
- Steps hoặc action gây lỗi.
- Expected/actual.
- Failure category.
- Evidence links.
- Correlation ID/log reference.
- Tần suất và điều kiện tái hiện.

### 20.2. Bằng chứng theo từng loại defect

| Defect | Evidence ưu tiên |
|---|---|
| Assertion/unit logic | Stack trace, input, expected/actual |
| API contract | Request/response summary, schema, correlation ID |
| UI visual | Baseline, actual, diff, viewport |
| UI interaction | Screenshot, video, trace, console |
| Database consistency | Row state, transaction outcome, SQLState |
| Async processing | Event ID, queue timeline, consumer log |
| Performance regression | Workload, percentiles, resource metrics |
| Security finding | Finding ID, rule, affected artifact digest |

### 20.3. Tái lập không chỉ là chạy lại test

Để tái lập, cần giữ:

- Commit/artifact identity.
- Test data fixture version.
- Environment config.
- Tool/runtime/browser version.
- Random seed.
- Worker count/concurrency.
- External dependency mode.
- Feature flags.
- Timezone/locale nếu liên quan.

Nếu không thể tái tạo môi trường gốc, ghi rõ khác biệt và mức độ ảnh hưởng.

### 20.4. Artifact gốc và bản chia sẻ

Có thể giữ artifact gốc trong vùng truy cập hạn chế và tạo bản sanitized cho defect tracker. Ghi reference giữa hai bản, checksum và lý do redact theo policy.

Không sửa trực tiếp artifact gốc rồi làm mất khả năng xác minh nguồn.

## 21. Checklist chọn và lưu evidence

### Chọn theo loại test

- [ ] Test type đã được xác định.
- [ ] Expected/actual và assertion detail được lưu.
- [ ] Unit test có stack trace và input/seed cần thiết.
- [ ] Integration test có service/dependency version và log.
- [ ] API test có status/header/body summary đã redacted.
- [ ] UI test có browser metadata và screenshot khi cần.
- [ ] Async test có job/event ID, correlation và timeline.
- [ ] DB test có transaction outcome và state assertion.
- [ ] Performance test có workload, percentile và resource metrics.
- [ ] Security test có scanner/ruleset/finding identity.
- [ ] Manual test có steps, environment và expected/actual.

### Traceability và chất lượng

- [ ] Run ID, test ID, attempt và commit được lưu.
- [ ] Timestamp có timezone.
- [ ] Artifact path tách theo test và attempt.
- [ ] Manifest liệt kê loại và đường dẫn artifact.
- [ ] File tồn tại, mở được và đúng attempt.
- [ ] Correlation ID nối được log giữa các thành phần.
- [ ] Checksum được lưu nếu yêu cầu integrity.
- [ ] Missing evidence được ghi nhận rõ.

### An toàn và vòng đời

- [ ] Secret và dữ liệu cá nhân đã được redacted.
- [ ] Test data giả lập được ưu tiên.
- [ ] Quyền truy cập theo vai trò.
- [ ] Retention phù hợp với loại evidence.
- [ ] Upload chạy cả khi test fail.
- [ ] Cleanup không xóa evidence trước khi upload.
- [ ] Capture failure không che test failure.
- [ ] Artifact hết hạn được xóa theo policy.

## 22. Chỉ số vận hành chất lượng evidence

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Evidence completeness | Tỷ lệ execution có đủ artifact theo policy | Phát hiện thiếu report hoặc capture hook |
| Artifact validity rate | Tỷ lệ file mở được và đúng format | Kiểm tra flush, upload và corruption |
| Traceability coverage | Tỷ lệ artifact có run/test/attempt ID | Đánh giá khả năng truy vết |
| Correlation coverage | Tỷ lệ test tích hợp có correlation ID | Liên kết log giữa service |
| Capture failure rate | Tỷ lệ lần thu thập evidence bị lỗi | Cải thiện lifecycle và recorder |
| Time to evidence | Thời gian từ test failure tới artifact sẵn sàng | Đánh giá pipeline hậu kiểm |
| Time to reproduce | Thời gian từ defect tới tái hiện thành công | Đánh giá chất lượng metadata |
| Artifact storage per run | Dung lượng evidence trung bình | Điều chỉnh capture và retention |
| Sensitive data finding | Số artifact chứa dữ liệu ngoài policy | Cải thiện redaction |
| Artifact expiry before triage | Tỷ lệ evidence hết hạn trước khi defect được xử lý | Điều chỉnh retention |
| Evidence reuse rate | Tỷ lệ defect được xử lý bằng evidence đã lưu | Đo mức hữu ích thực tế |

Không tối ưu completeness bằng cách lưu mọi thứ. Một bộ evidence nhỏ, đúng loại và có ngữ cảnh thường hữu ích hơn một kho file lớn không có cấu trúc.

## 23. Nguyên tắc vận hành cần ghi nhớ

- Bắt đầu từ assertion, side effect và failure mode để chọn evidence.
- Mỗi test type cần một tập artifact ưu tiên riêng.
- Luôn lưu result, test ID, attempt, commit và environment metadata.
- Capture trạng thái trước khi teardown hoặc cleanup làm mất nó.
- API, UI, async, database và performance test cần evidence chuyên biệt.
- Giữ nguyên failure gốc nếu capture hoặc upload gặp lỗi.
- Dùng manifest để liên kết artifact với một execution cụ thể.
- Kiểm tra artifact tồn tại, mở được và đúng attempt.
- Redact secret và dữ liệu cá nhân trước khi chia sẻ.
- Đặt quyền truy cập và retention theo độ nhạy cảm/dung lượng.
- Liên kết evidence với defect và giữ đủ thông tin để tái lập.
- Theo dõi completeness, validity, traceability và thời gian có evidence.

Evidence tốt cho phép một người khác hiểu test đã chạy trong điều kiện nào, quan sát được điều gì và vì sao kết quả được kết luận là pass hoặc fail. Khi nhóm chọn artifact theo test type, gắn metadata nhất quán và quản lý vòng đời có kiểm soát, bằng chứng trở thành một phần đáng tin cậy của quy trình thực thi và bảo trì test suite.
