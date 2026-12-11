# Thu thập application log, container log và log công cụ kiểm thử

Một đợt kiểm thử có thể chạy hàng trăm test trên nhiều worker và nhiều dịch vụ. Khi một test thất bại, nhóm cần xác định lỗi bắt đầu ở ứng dụng, container, môi trường hay chính công cụ kiểm thử. Nếu chỉ giữ một file console tổng hợp, thông tin giữa các worker dễ bị trộn; nếu chỉ giữ log ứng dụng, nhóm có thể bỏ lỡ việc container đã restart; nếu chỉ giữ report JUnit, report cho biết test nào fail nhưng chưa giải thích vì sao.

Thu thập log nhất quán cần bao phủ ba lớp chính: application log ghi sự kiện bên trong ứng dụng; container log ghi stdout/stderr và vòng đời process chạy trong container; test-tool log ghi quá trình điều phối, discovery, thực thi, retry và kết quả của framework kiểm thử. Các lớp log phải liên kết được với cùng run, test, worker và attempt. Chúng cần được lấy trước khi container hoặc runner bị dừng, lưu riêng theo job, upload kể cả khi test fail và được lọc dữ liệu nhạy cảm.

Bài học này trình bày cách thiết kế, cấu hình, thu thập và vận hành ba nhóm log trên runner local và CI/CD. Ví dụ sử dụng Java, JUnit, Gradle, Maven, Docker và Kubernetes; nguyên tắc có thể áp dụng cho các framework và nền tảng khác.

## Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt application log, container log và log của công cụ kiểm thử.
- Thiết kế định danh run, suite, test, worker và attempt để liên kết log.
- Cấu hình structured logging, log level, timestamp và correlation ID.
- Thu stdout/stderr và log của container trước khi container bị xóa.
- Lấy log Kubernetes cho pod, container chính và sidecar.
- Thu log JUnit, Gradle, Maven, Surefire/Failsafe và công cụ UI test.
- Tách log theo worker/shard để tránh trộn hoặc ghi đè.
- Đảm bảo log được flush, rotate, upload và giữ theo chính sách.
- Redact secret và dữ liệu cá nhân trước khi lưu.
- Dùng log để phân biệt lỗi sản phẩm, lỗi môi trường và lỗi test harness.

## 1. Ba lớp log trong một đợt kiểm thử

Mỗi lớp log ghi nhận một phần khác nhau của quá trình thực thi. Cần thu đủ lớp liên quan để tránh kết luận dựa trên một góc nhìn đơn lẻ.

| Nhóm log | Nguồn phát | Thông tin thường có | Câu hỏi cần trả lời |
|---|---|---|---|
| Application log | Ứng dụng đang được kiểm thử | Business event, trạng thái, exception, request ID, thời gian xử lý | Ứng dụng đã xử lý yêu cầu thế nào? |
| Container log | Runtime container hoặc orchestrator | stdout/stderr, startup, shutdown, crash, restart, health check | Process trong container đã chạy và kết thúc ra sao? |
| Test-tool log | JUnit, Gradle, Maven, Playwright, Selenium harness hoặc runner | Discovery, command, test start/end, retry, timeout, assertion, exit code | Công cụ đã khởi chạy và đánh giá test thế nào? |

Một ví dụ: test gọi API tạo đơn hàng và nhận timeout. Test-tool log cho thấy request vượt quá deadline; application log cho thấy request đã vào service nhưng chờ database; container log cho thấy database container vừa restart. Nếu chỉ xem report test, nhóm có thể quy lỗi cho API trong khi nguyên nhân nằm ở môi trường phụ thuộc.

### 1.1. Application log

Application log được tạo bởi code ứng dụng hoặc framework runtime. Nó thường ghi:

- Request bắt đầu/kết thúc, route hoặc operation.
- Chuyển trạng thái nghiệp vụ.
- Validation, exception và lỗi phụ thuộc.
- Thời gian xử lý và kết quả gọi downstream.
- Correlation ID, trace ID hoặc business operation ID.

Application log nên phản ánh sự kiện có ý nghĩa, không chỉ ghi mọi biến nội bộ. Log cần đủ context để điều tra nhưng không nên chứa password, token hoặc payload nhạy cảm.

### 1.2. Container log

Container log thường là stdout và stderr của process chính trong container, được container runtime hoặc nền tảng điều phối thu lại. Nó có thể bao gồm application log nếu ứng dụng ghi ra console, nhưng cũng có thể chứa thông tin runtime, entrypoint hoặc wrapper process.

Container log giúp phát hiện:

- Process không khởi động được.
- Container thoát với exit code khác 0.
- Out-of-memory kill hoặc restart.
- Health check thất bại.
- Lỗi cấu hình, permission hoặc mount.
- Service dependency chưa sẵn sàng.

Container log không nhất thiết chứa mọi file log bên trong filesystem của container. Nếu ứng dụng chỉ ghi vào file nội bộ, cần cấu hình appender/agent để đưa log ra stdout/stderr hoặc thu file theo cách có chủ đích.

### 1.3. Test-tool log

Test-tool log được tạo bởi framework kiểm thử và build tool. Nó cho biết:

- Test nào được discover, chọn, bỏ qua hoặc không được chạy.
- Lệnh và task nào đã được thực thi.
- Worker hoặc fork nào chạy test.
- Thời gian bắt đầu, kết thúc, duration và retry.
- Assertion, exception, stack trace và timeout.
- Exit code của tiến trình build/test.

Test-tool log khác với test report. Log thường ghi diễn biến trong lúc chạy; report là kết quả có cấu trúc để tổng hợp và tích hợp với CI.

## 2. Thiết kế định danh và correlation context

Khi nhiều test chạy song song, log phải có khóa chung để lọc đúng phần cần xem. Tối thiểu nên xác định:

- Run ID: một lần chạy pipeline hoặc test campaign.
- Suite ID: nhóm test hoặc test plan.
- Test ID: định danh ổn định của test case.
- Worker ID hoặc shard ID: phần việc được phân phối.
- Attempt ID: lần chạy cụ thể, thay đổi khi retry.
- Request ID hoặc correlation ID: liên kết request giữa client và service.
- Container/pod ID: định danh môi trường chạy log.

Run ID giữ nguyên trong toàn bộ pipeline. Test ID giữ ổn định giữa các lần chạy. Attempt ID thay đổi khi test được retry để không trộn log của lần fail đầu với lần chạy sau.

### 2.1. Ví dụ log có cấu trúc

Một application log có thể được ghi dưới dạng JSON:

~~~json
{
  "timestamp": "2026-12-11T06:10:15.382Z",
  "level": "ERROR",
  "service": "orders-api",
  "environment": "ci",
  "runId": "ci-1842",
  "suiteId": "api-regression",
  "testId": "OrderApiTest.createOrder",
  "workerId": "worker-03",
  "attemptId": "attempt-1",
  "correlationId": "req-91ac",
  "event": "database_write_failed",
  "message": "Could not persist order"
}
~~~

Tên field có thể khác theo logging platform. Điều quan trọng là quy ước được dùng thống nhất trong test harness, ứng dụng và công cụ thu log.

### 2.2. Truyền correlation ID

Test runner có thể tạo correlation ID cho mỗi request và gửi nó qua header được ứng dụng hỗ trợ. Ứng dụng ghi cùng ID vào log để có thể tìm từ test-tool log sang application log.

Ví dụ HTTP:

~~~http
POST /api/orders
X-Correlation-ID: req-91ac
Content-Type: application/json

{"customerId":"C-102","sku":"SKU-8"}
~~~

Không nên dùng Run ID làm correlation ID cho mọi request nếu một test tạo nhiều request. Mỗi request có thể cần một ID riêng, còn Run ID/Test ID/Attempt ID giúp nhóm chúng vào cùng lần thực thi.

### 2.3. Đưa context vào Java log bằng MDC

Với SLF4J MDC, test harness hoặc ứng dụng có thể thêm context vào log trong phạm vi xử lý:

~~~java
MDC.put("runId", runId);
MDC.put("testId", testId);
MDC.put("attemptId", attemptId);
try {
    logger.info("Starting operation");
    service.execute();
} finally {
    MDC.remove("runId");
    MDC.remove("testId");
    MDC.remove("attemptId");
}
~~~

Phải xóa context trong finally vì thread pool có thể tái sử dụng thread cho test khác. Nếu công việc chuyển sang executor hoặc reactive pipeline, cần truyền context theo cơ chế tương ứng; MDC không tự động đi theo mọi thread.

### 2.4. Timestamp và thứ tự sự kiện

Chuẩn hóa timestamp theo UTC, ví dụ ISO 8601/RFC 3339. Với duration trong một process, dùng monotonic clock thay vì lấy hiệu hai wall-clock timestamp có thể bị điều chỉnh.

Đồng hồ giữa runner và service có thể lệch. Khi điều tra sự kiện xuyên host, kết hợp timestamp với correlation ID, sequence number và quan hệ request/response. Không coi sort timestamp là bằng chứng duy nhất về thứ tự nhân quả.

## 3. Cấu hình application log

Application log cần được cấu hình theo môi trường và theo mục đích điều tra. Cùng một cấu hình log không nhất thiết phù hợp cho local development, CI và production.

### 3.1. Chọn log level

| Level | Dùng khi | Ví dụ |
|---|---|---|
| ERROR | Một thao tác không thể hoàn tất hoặc cần xử lý | Ghi dữ liệu thất bại |
| WARN | Có tình huống bất thường nhưng hệ thống vẫn tiếp tục | Retry downstream |
| INFO | Sự kiện vận hành quan trọng | Service started, request completed |
| DEBUG | Chi tiết hỗ trợ điều tra | Nhánh xử lý hoặc tham số đã lọc |
| TRACE | Dấu vết rất chi tiết, thường chỉ bật tạm thời | Chi tiết từng bước hoặc protocol |

Trong CI, INFO thường là mức cơ sở hợp lý. Có thể tăng DEBUG cho một package hoặc một job điều tra. Tránh bật TRACE toàn hệ thống trong mọi pipeline vì log có thể rất lớn và chứa dữ liệu nhạy cảm.

### 3.2. Structured logging thay cho message tự do

Log dạng key-value hoặc JSON cho phép tìm theo service, run ID, test ID, correlation ID và level. Ví dụ:

~~~json
{
  "timestamp": "2026-12-11T06:12:00.010Z",
  "level": "INFO",
  "service": "orders-api",
  "event": "request_completed",
  "method": "POST",
  "route": "/api/orders",
  "status": 201,
  "durationMs": 84,
  "correlationId": "req-91ac"
}
~~~

Tránh ghi nguyên URL có query parameter nhạy cảm hoặc toàn bộ request body. Route template thường hữu ích hơn URL đã chứa ID hoặc dữ liệu người dùng.

### 3.3. Ghi log ra stdout/stderr trong container

Với containerized application, cách triển khai phổ biến là ghi log ra stdout/stderr để runtime thu thập. Nếu ứng dụng chỉ ghi vào file, log có thể biến mất khi container bị xóa hoặc không xuất hiện trong hệ thống log tập trung.

Nếu cần ghi file vì yêu cầu cụ thể:

- Ghi vào volume có vòng đời rõ ràng.
- Có log rotation và giới hạn dung lượng.
- Có sidecar/agent hoặc bước copy log ra ngoài container.
- Thu log trước khi volume hoặc container bị xóa.

Không ghi đồng thời một lượng lớn vào console và file nếu không có lý do; điều đó có thể nhân đôi log và tăng chi phí.

### 3.4. Log exception đúng cách

Ghi exception cùng stack trace khi cần chẩn đoán, nhưng tránh log cùng một exception ở mọi tầng làm nhiễu. Chọn tầng chịu trách nhiệm ghi nhận lỗi cuối cùng và bổ sung context ở tầng gọi.

Không chỉ ghi exception message vì message có thể thiếu stack trace hoặc cause chain. Cũng không nên log toàn bộ object request/response một cách tự động.

### 3.5. Async logging và flush

Async appender cải thiện throughput nhưng log có thể còn trong buffer khi process bị kill. Cấu hình shutdown hook, flush và timeout phù hợp để giảm mất log. Với container bị SIGKILL hoặc runner bị thu hồi đột ngột, không có bảo đảm mọi buffer đều được flush; vì vậy cần giới hạn buffer và thu log liên tục qua agent/runtime nếu yêu cầu bằng chứng cao.

## 4. Thu container log bằng Docker

Docker thường thu stdout và stderr của container thông qua logging driver. Lệnh docker logs cho phép lấy nội dung này khi container còn tồn tại hoặc sau khi container đã dừng, miễn là metadata/log chưa bị xóa và logging driver hỗ trợ đọc theo cách đó.

### 4.1. Lấy log một container

~~~bash
docker logs orders-api
~~~

Thêm timestamp:

~~~bash
docker logs --timestamps orders-api
~~~

Chỉ lấy phần gần đây:

~~~bash
docker logs --since 15m --tail 500 orders-api
~~~

Theo dõi log trực tiếp:

~~~bash
docker logs --follow --timestamps orders-api
~~~

Lệnh follow hữu ích khi quan sát startup hoặc một test đang chạy. Trong CI, thường nên ghi output vào file theo run/attempt thay vì chỉ để trong terminal session.

### 4.2. Docker Compose

Với nhiều service trong một compose project:

~~~bash
docker compose logs --timestamps
~~~

Chỉ lấy một service:

~~~bash
docker compose logs --timestamps --tail 500 api
~~~

Theo dõi nhiều service:

~~~bash
docker compose logs --follow --timestamps api database broker
~~~

Đặt project name hoặc namespace riêng cho mỗi CI run nếu nhiều job dùng chung Docker host. Nếu mọi job cùng dùng tên project mặc định, container và log có thể bị trộn hoặc cleanup nhầm.

### 4.3. Thu log trước cleanup

Một lỗi thường gặp là gọi docker compose down rồi mới cố lấy log. Container có thể đã bị xóa, làm mất khả năng truy xuất log qua container name.

Trình tự nên là:

1. Chạy test.
2. Lưu exit code và test report.
3. Thu docker compose logs vào thư mục evidence của run.
4. Kiểm tra file log đã được ghi.
5. Sau đó mới dừng và xóa container.

Nếu job bị hủy đột ngột, nên có bước cleanup/collection trong điều kiện always hoặc trap phù hợp với shell. Không dựa duy nhất vào một lệnh cleanup cuối cùng nếu runner có thể bị kill ngay lập tức.

### 4.4. Logging driver và giới hạn

Docker có nhiều logging driver. Khả năng truy xuất bằng docker logs phụ thuộc driver và cấu hình. Một số driver gửi log trực tiếp đến hệ thống ngoài; không nên giả định tất cả log đều được giữ cục bộ.

Kiểm tra:

- Logging driver của container.
- Giới hạn kích thước và rotation.
- Chính sách lưu log trên host.
- Khả năng đọc log sau khi container dừng.
- Cách agent/collector chuyển log đến nơi lưu trữ.

Đặt giới hạn log để một container lỗi vòng lặp không làm đầy disk runner.

## 5. Thu container log trên Kubernetes

Trong Kubernetes, log thường được đọc theo pod và container. Pod có thể có nhiều container chính/phụ; nếu chỉ lấy container mặc định, có thể bỏ lỡ log từ sidecar hoặc init container.

### 5.1. Lấy log một pod

~~~bash
kubectl logs pod/orders-api-7d8c9
~~~

Chỉ rõ container:

~~~bash
kubectl logs pod/orders-api-7d8c9 -c app
~~~

Lấy log của mọi container trong pod:

~~~bash
kubectl logs pod/orders-api-7d8c9 --all-containers=true
~~~

Lấy log gần đây và kèm timestamp:

~~~bash
kubectl logs pod/orders-api-7d8c9 -c app --since=15m --timestamps
~~~

### 5.2. Container đã restart

Nếu container restart, log của lần chạy trước có thể lấy bằng:

~~~bash
kubectl logs pod/orders-api-7d8c9 -c app --previous
~~~

Tùy số lần restart và chính sách node runtime, log cũ không được giữ vô hạn. Thu log ngay khi phát hiện restart hoặc crash; không đợi đến cuối pipeline nếu pod có thể bị thay thế.

### 5.3. Chọn pod bằng label

Nếu nhiều replica chạy cùng service, dùng label selector:

~~~bash
kubectl logs -l app=orders-api --all-containers=true --prefix --timestamps
~~~

Prefix giúp nhận diện pod/container khi nhiều nguồn được ghép vào một output. Với điều tra chi tiết, vẫn nên lưu riêng từng pod/container để tránh mất metadata.

### 5.4. Init container và sidecar

Init container có thể thất bại trước khi application container khởi động. Sidecar có thể chứa log collector, proxy hoặc service phụ trợ. Khi pod không Ready, hãy kiểm tra trạng thái và log của đúng container thay vì chỉ xem application container.

### 5.5. Pod bị xóa hoặc thay thế

Khi pod bị xóa, kubectl logs có thể không còn truy cập được log của pod đó. Với job kiểm thử quan trọng, nên dùng log aggregation/collector tập trung hoặc thu log ngay khi pod còn tồn tại. Lưu pod name, namespace, container name và image version vào metadata.

Không cấp quyền cluster-admin chỉ để thu log. Dùng service account với quyền đọc pod/log trong namespace test cần thiết.

## 6. Thu log của công cụ kiểm thử

Test-tool log giải thích hành vi của framework và build process. Nó cần được giữ song song với application/container log.

### 6.1. JUnit Platform

JUnit XML report ghi kết quả test theo cấu trúc máy đọc được. Nó thường chứa testcase, duration, failure/error và thông tin suite; nội dung cụ thể phụ thuộc engine và reporter.

JUnit Platform có thể xuất thông tin execution qua listener hoặc extension. Nếu cần log chi tiết theo test, ghi test unique ID, display name, start/end time, worker và attempt. Không chỉ dựa vào display name vì parameterized test có thể có nhiều invocation.

### 6.2. Gradle

Gradle Wrapper giúp cố định version build tool. Một số tùy chọn thường dùng để điều tra:

~~~bash
./gradlew test --stacktrace
~~~

Tăng mức log:

~~~bash
./gradlew test --info --stacktrace
~~~

Chế độ debug:

~~~bash
./gradlew test --debug
~~~

Debug có thể in nhiều thông tin nội bộ hoặc dữ liệu cấu hình hơn mong muốn. Chỉ bật khi cần, giới hạn quyền truy cập và kiểm tra redaction trước khi lưu log.

Để output CI dễ đọc hơn, có thể dùng console plain:

~~~bash
./gradlew test --console=plain
~~~

Giữ cả stdout/stderr của command và report test ở build/reports/tests hoặc build/test-results theo cấu hình dự án. Exit code của Gradle phải được lưu riêng; một file report không thay thế exit code của build.

### 6.3. Maven Surefire và Failsafe

Maven Wrapper giúp dùng đúng version Maven. Trong CI, batch mode giảm output tương tác:

~~~bash
./mvnw -B -e test
~~~

Stack trace chi tiết hơn:

~~~bash
./mvnw -B -e -DtrimStackTrace=false test
~~~

Surefire thường chạy unit test; Failsafe thường chạy integration test theo lifecycle verify. Report và dump file được tạo trong thư mục target tương ứng, tùy cấu hình plugin. Giữ log Maven console cùng XML report và các dump khi fork JVM gặp lỗi.

Không chỉ upload target/surefire-reports nếu dự án chạy integration test qua Failsafe; cần thu target/failsafe-reports và log liên quan.

### 6.4. Forked JVM

Gradle hoặc Maven có thể chạy test trong JVM fork. Khi fork process crash, log console của build tool có thể chỉ ghi nhận process kết thúc bất thường. Cần lưu:

- Exit code hoặc trạng thái fork.
- stdout/stderr nếu được redirect.
- JVM crash log như hs_err_pid nếu có.
- Heap dump nếu được cấu hình và cần thiết.
- Test report phần đã hoàn tất.
- JDK version, JVM options và worker/fork ID.

Đặt thư mục output theo worker/fork để nhiều process không ghi cùng file.

### 6.5. Công cụ UI và API test

Playwright, Selenium harness, Cypress hoặc REST test framework có thể ghi log riêng. Thu:

- Test runner output.
- Test report.
- Browser console error.
- Network failure summary.
- Retry/timeout information.
- Browser/driver version và cấu hình viewport.

Các dữ liệu browser trace, video và screenshot là bằng chứng bổ sung; bài này tập trung vào log. Nếu được lưu, chúng cũng cần gắn cùng test/attempt ID và tuân theo chính sách dữ liệu.

### 6.6. Testcontainers

Khi test tự khởi tạo database hoặc broker bằng Testcontainers, thu log container khi test fail trước khi container bị dừng/xóa. Gắn container ID, image name/version và test attempt vào log. Tránh bật log toàn bộ payload của service nếu có secret.

## 7. Thu stdout, stderr và exit code

Mỗi command trong pipeline cần có stdout, stderr và exit code được ghi nhận. Nếu chỉ lưu stdout, lỗi compiler, JVM hoặc shell có thể nằm trong stderr và bị bỏ sót.

### 7.1. Tách output theo bước

Không ghép mọi command vào một file duy nhất mà không có dấu mốc. Có thể tạo file riêng:

~~~text
logs/
  checkout.log
  setup-jdk.log
  dependency-resolution.log
  test-unit.log
  test-integration.log
  container-api.log
  container-database.log
~~~

Mỗi file nên có metadata hoặc tên gắn run/job/worker. Nếu dùng một file tổng hợp, thêm header chứa command, thời gian bắt đầu/kết thúc và exit code.

### 7.2. Không làm mất exit code khi redirect

Khi redirect hoặc pipe output qua tee, shell có thể trả exit code của lệnh cuối cùng trong pipeline thay vì command test. Dùng cơ chế pipefail phù hợp shell hoặc lưu exit code ngay sau command. Trên PowerShell, kiểm tra $LASTEXITCODE sau native command; $? có semantics khác.

### 7.3. Command timeout và process con

Nếu CI timeout command, process con có thể bị kill trước khi flush log. Lưu log liên tục ra file hoặc collector thay vì chỉ đợi output cuối. Ghi rõ timeout do CI, timeout của test framework hay timeout của một request.

## 8. Thu log theo worker và tránh trộn dữ liệu

Khi chạy song song, mỗi worker cần output path riêng. Dùng chung app.log hoặc test.log có thể làm log xen kẽ, khó xác định dòng nào thuộc attempt nào.

### 8.1. Quy ước thư mục

Ví dụ:

~~~text
evidence/
  <run-id>/
    <job-id>/
      <shard-id>/
        <worker-id>/
          <attempt-id>/
            test-tool.log
            application.log
            container-api.log
            container-database.log
            test-results.xml
            metadata.json
~~~

Nếu ứng dụng ghi log vào một stream chung, dùng structured fields để lọc theo correlation ID. Nếu có thể, tách file theo process/container để giữ nguồn gốc rõ ràng.

### 8.2. Không dùng timestamp làm tên duy nhất

Nhiều worker có thể ghi log cùng thời điểm và đồng hồ có thể lệch. Dùng run/job/worker/attempt ID làm định danh; timestamp là metadata bổ sung.

### 8.3. Coordinator tổng hợp

Coordinator nên:

- Thu log của từng worker và service.
- Giữ tên file gốc và metadata nguồn.
- Ghi nhận worker hoặc container không trả log.
- Không nối file bằng cách bỏ header/metadata.
- Tạo summary riêng cho toàn run.
- Giữ log của attempt fail trước khi retry theo retention.

Nếu cần ghép log nhiều nguồn theo thời gian, giữ nguyên file gốc và tạo một bản tổng hợp có nguồn, timestamp và correlation ID. Không thay thế nguồn gốc bằng bản đã sort.

## 9. Log rotation, buffer và giới hạn dung lượng

Log có thể tăng nhanh trong test loop hoặc khi bật DEBUG. Không giới hạn dung lượng có thể làm đầy disk runner, khiến service fail hoặc upload artifact thất bại.

### 9.1. Rotation

Chọn một hoặc kết hợp các giới hạn:

- Kích thước tối đa mỗi file.
- Số file rotation được giữ.
- Thời gian lưu.
- Tổng dung lượng mỗi run.
- Mức log theo môi trường.

Đảm bảo file rotation vẫn được collector hoặc upload step thu thập. Nếu chỉ upload application.log mà log đã chuyển sang application.log.1, phần quan trọng có thể bị bỏ sót.

### 9.2. Buffer và flush

Ứng dụng có thể buffer log để tăng hiệu năng. Khi process bị kill, phần cuối có thể mất. Dùng shutdown hook và flush khi có thể; với container, xử lý SIGTERM và grace period để process có cơ hội kết thúc sạch.

Không giả định SIGKILL hoặc runner bị thu hồi sẽ chạy cleanup hook. Log quan trọng cần được chuyển ra collector liên tục hoặc ghi vào storage bền vững.

### 9.3. Giới hạn log chi tiết

Chỉ bật DEBUG/TRACE cho package, service hoặc khoảng thời gian cần điều tra. Tránh ghi mỗi lần polling hoặc mỗi payload lớn nếu không cần. Ghi log theo sự kiện và kết quả thay vì log lặp vô hạn trong vòng lặp.

## 10. Redaction và bảo vệ dữ liệu trong log

Log có thể chứa thông tin xác thực hoặc dữ liệu cá nhân. Việc thu thập nhiều log hơn không đồng nghĩa bằng chứng tốt hơn nếu làm tăng rủi ro lộ dữ liệu.

Không ghi:

- Password, API key, private key và bearer token.
- Cookie, session ID và authorization header.
- Query parameter chứa thông tin nhạy cảm.
- Toàn bộ request/response body nếu không cần.
- Dữ liệu cá nhân hoặc dữ liệu production không được phép.
- Secret trong exception message hoặc command line.

Ưu tiên allowlist field và redaction tại nguồn. Redaction ở bước upload có thể bỏ sót log đã được gửi đến hệ thống tập trung trước đó.

### 10.1. Kiểm thử redaction

Tạo test với các mẫu secret giả để xác minh:

- Header xác thực bị loại bỏ.
- Nested JSON được xử lý.
- URL query parameter được che.
- Stack trace không in config nhạy cảm.
- Log của container và test tool không làm lộ environment.

Regex đơn giản có thể bỏ sót token được encode hoặc field mới. Dùng thư viện/chính sách logging phù hợp và kiểm tra lại khi schema thay đổi.

### 10.2. Quyền truy cập và retention

Giới hạn quyền đọc log theo project, pipeline hoặc vai trò điều tra. Thiết lập retention riêng cho log thành công và log lỗi nếu cần. Xóa log hết hạn theo chính sách và không dùng artifact CI làm kho lưu trữ vô thời hạn.

## 11. Thu log trong CI/CD

CI cần giữ log dù bước test thất bại. Nếu upload chỉ chạy sau khi test pass, nhóm sẽ mất bằng chứng của những lần chạy cần điều tra nhất.

### 11.1. Upload khi job kết thúc

Ví dụ GitHub Actions:

~~~yaml
- name: Upload test logs
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: test-logs-run-job
    path: |
      **/build/test-results/**
      **/build/reports/tests/**
      **/build/logs/**
      evidence/logs/**
    if-no-files-found: warn
    retention-days: 14
~~~

Tên artifact trong ví dụ là placeholder; thay bằng tên có run ID, job ID và worker/shard nếu cần. Nếu nhiều job upload cùng một lượt chạy, mỗi job nên dùng tên riêng rồi có bước tổng hợp.

### 11.2. Thu container log trong cleanup step

Đặt bước lấy log trước bước xóa container. Trong workflow, dùng điều kiện always hoặc cơ chế finally tương ứng để vẫn thu log khi test command fail. Nếu job bị kill cứng, bước cleanup có thể không chạy; với self-hosted runner, cần collector hoặc quy trình thu orphan log ngoài process job.

### 11.3. Giữ report và raw log

Upload cả:

- Raw application/container/test-tool log.
- JUnit XML hoặc report framework.
- Exit code và summary.
- Metadata môi trường.

Report giúp tổng hợp nhanh; raw log giữ chi tiết để điều tra. Không chỉ giữ report HTML vì có thể thiếu thông tin startup, container restart hoặc dependency resolution.

### 11.4. Không upload toàn bộ workspace

Chỉ upload thư mục log/report đã kiểm soát. Workspace có thể chứa secret file, cache, credential helper, database dump hoặc dữ liệu tạm không nên chia sẻ.

## 12. Điều tra lỗi bằng ba lớp log

Khi test fail, dùng định danh chung để đi từ test-tool log sang container log và application log.

Quy trình tham khảo:

1. Đọc test report để xác định test, attempt, duration và exception.
2. Tìm test-tool log theo test ID và worker ID.
3. Xác định request/correlation ID nếu test đã gọi ứng dụng.
4. Tìm application log theo correlation ID và khoảng thời gian.
5. Kiểm tra container log của ứng dụng và dependency quanh thời điểm đó.
6. Xem startup, health check, restart count và exit code của container.
7. Đối chiếu runner log, JDK, build tool và command exit code.
8. Phân loại lỗi là assertion, ứng dụng, dependency, container, runner hay test harness.
9. Ghi kết luận cùng đường dẫn log và metadata để người khác xác minh.

### 12.1. Ví dụ: test timeout vì database container restart

Test-tool log:

~~~text
Test: OrderApiTest.createOrder
Attempt: attempt-1
Failure: JDBC connection timeout after 5000 ms
~~~

Application log:

~~~text
event=database_connection_failed
correlationId=req-91ac
exception=Connection refused
~~~

Container log:

~~~text
database process received termination signal
database process restarting
~~~

Ba lớp log cùng chỉ ra database container bị restart trong lúc request chạy. Đây là bằng chứng để điều tra môi trường hoặc lifecycle service, thay vì vội sửa assertion của test.

### 12.2. Phân biệt log thiếu với sự kiện không xảy ra

Không tìm thấy application log không chứng minh request chưa đến ứng dụng. Có thể log chưa flush, collector mất dữ liệu, sampling/filter loại bỏ sự kiện hoặc ứng dụng ghi ra file không được thu. Hãy kiểm tra pipeline thu log và trạng thái collector trước khi kết luận.

## 13. Những sai lầm thường gặp

- **Chỉ thu test-tool log:** thiếu thông tin ứng dụng và dependency.
- **Chỉ thu application log:** không biết framework đã discover, retry hoặc timeout test ra sao.
- **Chỉ lấy container log sau khi xóa container:** log có thể đã mất.
- **Ứng dụng chỉ ghi vào file trong container:** runtime không thu được stdout/stderr.
- **Không có correlation ID:** khó nối test request với application log.
- **Mọi worker ghi cùng một file:** log xen kẽ hoặc ghi đè.
- **Chỉ giữ timestamp:** không đủ phân biệt run và attempt.
- **Bật DEBUG/TRACE toàn bộ:** log quá lớn và có thể lộ dữ liệu.
- **Không lưu stderr:** bỏ lỡ lỗi compiler, JVM hoặc shell.
- **Pipe output làm mất exit code:** pipeline có thể báo pass dù test command fail.
- **Không lấy log container trước cleanup:** mất bằng chứng startup/crash.
- **Bỏ qua container restart và previous logs:** không thấy lỗi của lần chạy trước.
- **Không thu sidecar/init container:** bỏ lỡ lỗi ở thành phần phụ trợ.
- **Upload artifact chỉ khi pass:** mất log của lần fail.
- **Upload toàn bộ workspace:** có thể lộ secret và dữ liệu không liên quan.
- **Không rotate log:** runner hết dung lượng.
- **Không flush log khi shutdown:** mất những dòng cuối.
- **Coi không có log là không có sự kiện:** collector hoặc pipeline có thể đã làm rơi log.
- **Không redaction:** log trở thành nơi lưu secret ngoài kiểm soát.

## Checklist thu thập application, container và test-tool log

- [ ] Mỗi run, suite, test, worker và attempt có định danh rõ.
- [ ] Application log có timestamp UTC, level, service và correlation ID.
- [ ] Log có cấu trúc để lọc theo run/test/request.
- [ ] Thread context như MDC được xóa sau khi test hoàn tất.
- [ ] Application container ghi log ra stdout/stderr hoặc có collector cho file log.
- [ ] Container image, container ID, pod và namespace được ghi nhận.
- [ ] Docker/Compose log được thu trước khi container bị xóa.
- [ ] Kubernetes log bao gồm container chính, sidecar và init container khi cần.
- [ ] Log của container restart được lấy bằng cơ chế phù hợp.
- [ ] JUnit report và test-tool console log được lưu.
- [ ] Gradle/Maven command, version, exit code và stack trace được ghi nhận.
- [ ] stdout và stderr không bị trộn mất nguồn.
- [ ] Fork/worker có output directory riêng.
- [ ] Log rotation, buffer và flush được cấu hình.
- [ ] CI upload log kể cả khi test fail hoặc job bị hủy nếu còn khả năng.
- [ ] Artifact name và path phân biệt run/job/worker.
- [ ] Secret, token, cookie và dữ liệu cá nhân được redact.
- [ ] Quyền truy cập và retention phù hợp.
- [ ] Quy trình điều tra có thể đi từ test-tool log đến container và application log.
- [ ] Log thiếu hoặc collector lỗi được ghi nhận, không suy diễn rằng sự kiện không xảy ra.

## Kết luận

Application log, container log và test-tool log trả lời ba câu hỏi khác nhau: ứng dụng đã xử lý gì, process trong container đã chạy ra sao và framework kiểm thử đã điều phối test thế nào. Muốn điều tra đáng tin cậy, cần gắn run/test/worker/attempt identity và correlation ID, chuẩn hóa timestamp, thu log container trước cleanup, lưu stdout/stderr cùng report, và tách output của từng worker. CI phải upload log kể cả khi test fail, đồng thời redaction, quyền truy cập, rotation và retention phải được thiết kế ngay từ đầu. Khi ba lớp log được liên kết và kiểm tra đầy đủ, nhóm có thể xác định nguyên nhân lỗi nhanh hơn và giữ bằng chứng có thể truy vết qua các lần chạy.
