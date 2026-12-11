# Đóng dependency và thu thập log khi lần chạy thất bại

Một test run thường phụ thuộc vào nhiều thành phần nằm ngoài tiến trình test: database, message broker, cache, mock server, container, dịch vụ API, browser driver hoặc tài nguyên cloud tạm thời. Những dependency này cần được khởi động đúng cách trước khi test chạy và được giải phóng sau khi test kết thúc. Khi test thất bại, nhóm còn phải giữ lại đủ log và trạng thái hệ thống để xác định nguyên nhân trước khi các dependency bị dừng hoặc xóa.

Nếu teardown chạy quá sớm, bằng chứng quan trọng có thể biến mất cùng container, volume hoặc tiến trình phụ. Nếu không cleanup, tài nguyên còn sót có thể chiếm cổng, giữ kết nối, tiêu tốn chi phí hoặc làm nhiễu lần chạy tiếp theo. Vì vậy, quy trình vận hành phải phối hợp ba việc: quản lý vòng đời dependency, thu thập bằng chứng khi có lỗi và bảo đảm cleanup không che mất lỗi gốc.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, đóng dependency và thu thập log là một phần của khả năng tái lập test run. Mỗi dependency cần có chủ sở hữu, định danh gắn với run, điều kiện sẵn sàng, cách thu thập chẩn đoán và phương án cleanup. Mỗi lần thất bại cần giữ liên kết giữa test, worker, thời điểm, dependency và artifact để người khác có thể tiếp tục điều tra.

## 1. Dependency bên ngoài trong một test run

Dependency bên ngoài là thành phần mà test cần gọi hoặc sử dụng nhưng không thuộc trực tiếp vòng đời của test method. Có thể phân loại theo cách quản lý:

| Loại dependency | Ví dụ | Tài nguyên cần quản lý |
|---|---|---|
| Database | PostgreSQL, MySQL, database test riêng | Container/service, schema, transaction, user |
| Message broker | Kafka, RabbitMQ | Broker, topic, queue, consumer group |
| Cache | Redis, Memcached | Instance, key namespace, database index |
| HTTP service | API sandbox, mock server, WireMock | Process/container, port, stub mapping |
| Browser infrastructure | Selenium Grid, browser container | Driver, browser session, video/log |
| Cloud resource | Bucket, queue, temporary database | Resource ID, quyền, TTL, chi phí |
| Local process | Fake SMTP, test server, sidecar | PID, port, stdout/stderr, working directory |
| File/resource | Temporary directory, mounted volume | Path, owner, dữ liệu cần giữ làm bằng chứng |

Một test run có thể sử dụng nhiều dependency cùng lúc. Ví dụ, test luồng đặt hàng có thể gọi API ứng dụng, đọc database, gửi message vào broker và kiểm tra cache. Khi test thất bại, chỉ có log của ứng dụng là chưa đủ; nhóm cần biết broker có nhận message không, database đã commit chưa và container có restart hay không.

Không coi mọi lỗi phát sinh khi gọi dependency là defect của sản phẩm. Dependency có thể chưa sẵn sàng, hết connection pool, bị giới hạn tài nguyên hoặc gặp lỗi mạng. Việc thu thập trạng thái và log từ các thành phần liên quan giúp phân biệt lỗi ứng dụng với lỗi môi trường hoặc hạ tầng.

## 2. Vòng đời dependency: tạo, xác minh, sử dụng, chẩn đoán và đóng

Một vòng đời vận hành an toàn gồm các bước:

1. **Khai báo:** xác định dependency, phiên bản, cấu hình, owner và phạm vi dùng.
2. **Cấp phát:** khởi động container/service hoặc tạo tài nguyên tạm.
3. **Đăng ký cleanup:** ngay sau khi cấp phát thành công, ghi nhận cách dừng và xóa tài nguyên.
4. **Readiness check:** chờ health check hoặc điều kiện sẵn sàng thực tế.
5. **Thực thi:** chạy test và gắn run ID, test ID, worker ID vào log.
6. **Chẩn đoán:** khi có lỗi, chụp log, trạng thái, sự kiện và metadata cần thiết.
7. **Teardown:** dừng dependency theo thứ tự ngược với quan hệ phụ thuộc.
8. **Xác minh và lưu:** xác nhận tài nguyên đã được giải phóng, publish artifact và ghi nhận cleanup failure nếu có.

~~~mermaid
flowchart TD
    A["Khai báo dependency"] --> B["Cấp phát tài nguyên"]
    B --> C["Đăng ký cleanup"]
    C --> D["Readiness / health check"]
    D --> E{"Sẵn sàng?"}
    E -- "Không" --> F["Thu thập startup diagnostics"]
    E -- "Có" --> G["Thực thi test"]
    G --> H{"Test thất bại?"}
    H -- "Có" --> I["Chụp log và trạng thái"]
    H -- "Không" --> J["Ghi kết quả"]
    I --> K["Teardown theo thứ tự ngược"]
    J --> K
    F --> K
    K --> L["Xác minh cleanup và lưu artifact"]
~~~

Thứ tự quan trọng là thu thập bằng chứng trước khi dừng hoặc xóa dependency. Nếu test runner bị kill đột ngột, các hook trong tiến trình có thể không chạy; khi đó cần cơ chế TTL hoặc job dọn dẹp độc lập.

## 3. Lập inventory và xác định quyền sở hữu

Trước khi chạy, lập danh sách dependency mà test suite cần. Với mỗi thành phần, ghi tối thiểu:

- Tên logic và loại dependency.
- Phiên bản image, binary hoặc service.
- Nguồn cấu hình và endpoint.
- Cách khởi động và điều kiện readiness.
- Resource ID, container ID, PID hoặc project namespace.
- Test run và worker được phép sử dụng.
- Cách lấy log, trạng thái và metrics.
- Cách dừng, xóa hoặc trả tài nguyên về pool.
- TTL hoặc owner chịu trách nhiệm dọn tài nguyên mồ côi.

Một inventory mẫu:

| Dependency | Owner | Phạm vi | Readiness | Diagnostics | Cleanup |
|---|---|---|---|---|---|
| Database container | Test fixture | Một test run | Health check và kết nối SQL | Container log, inspect, DB log | Stop/remove container và volume riêng |
| Redis | Worker fixture | Một worker | Ping thành công | Redis log, memory, key namespace | Xóa namespace hoặc dừng instance |
| Mock API | Test harness | Một test class | Health endpoint | Request journal, stdout/stderr | Dừng process và giải phóng port |
| Cloud bucket | Test run | Một run | API list/get hoạt động | Audit log, object metadata | Xóa object trong prefix của run |

Một tài nguyên dùng chung phải có owner ở cấp nền tảng hoặc nhóm vận hành. Test chỉ nên xóa tài nguyên mà nó sở hữu. Nếu nhiều run cùng sử dụng một service, teardown của một run không được dừng service hoặc xóa volume mà run khác đang dùng.

## 4. Đăng ký cleanup ngay sau khi cấp phát

Nếu setup tạo nhiều dependency rồi mới đăng ký teardown ở cuối, lỗi ở giữa có thể để lại tài nguyên mồ côi. Hãy ghi nhận cleanup ngay sau khi mỗi tài nguyên được tạo thành công.

Ví dụ, thứ tự cấp phát:

1. Khởi động database.
2. Đăng ký dừng database.
3. Khởi động broker.
4. Đăng ký dừng broker.
5. Khởi động service phụ thuộc database và broker.
6. Đăng ký dừng service.

Khi đóng, thứ tự nên đảo ngược: dừng service trước, sau đó broker và database. Điều này giữ các dependency nền hoạt động trong lúc thành phần phụ thuộc đang đóng kết nối.

Mẫu Java quản lý tài nguyên theo thứ tự LIFO:

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

final class ResourceScope implements AutoCloseable {
    private final Deque<AutoCloseable> resources = new ArrayDeque<>();

    <T extends AutoCloseable> T own(T resource) {
        resources.push(resource);
        return resource;
    }

    @Override
    public void close() throws Exception {
        Exception firstFailure = null;

        while (!resources.isEmpty()) {
            try {
                resources.pop().close();
            } catch (Exception cleanupFailure) {
                if (firstFailure == null) {
                    firstFailure = cleanupFailure;
                } else {
                    firstFailure.addSuppressed(cleanupFailure);
                }
            }
        }

        if (firstFailure != null) {
            throw firstFailure;
        }
    }
}
~~~

Cách sử dụng minh họa:

~~~java
try (ResourceScope scope = new ResourceScope()) {
    DatabaseHandle database = scope.own(startDatabase());
    BrokerHandle broker = scope.own(startBroker());
    ApplicationHandle app = scope.own(startApplication(database, broker));

    waitUntilReady(app);
    runIntegrationTests(app);
}
~~~

Các hàm start... và handle ở trên đại diện cho API của dự án. Điểm quan trọng là mỗi handle được đưa vào ResourceScope ngay khi khởi tạo thành công. Nếu khởi động application thất bại, broker và database đã đăng ký vẫn được đóng khi scope kết thúc.

Không đợi tới khi toàn bộ setup thành công mới đăng ký cleanup. Một dependency có thể khởi động được nhưng dependency kế tiếp thất bại vì port, quota hoặc readiness.

## 5. Teardown phải idempotent và có giới hạn thời gian

Cleanup idempotent nghĩa là có thể gọi lặp lại mà không gây hỏng trạng thái. Điều này hữu ích khi cleanup được thử lại sau timeout hoặc được gọi đồng thời bởi fixture và job phục hồi.

Ví dụ:

- Dừng container đã dừng được xem là hoàn tất.
- Xóa namespace đã không còn tồn tại không tạo lỗi nghiêm trọng.
- Thu hồi credential đã hết hạn được xử lý theo phản hồi xác định của provider.
- Đóng connection đã đóng không làm hỏng cleanup tiếp theo.

Mỗi thao tác cleanup cần timeout. Một service không phản hồi khi shutdown không nên giữ runner vô hạn. Sau timeout, ghi lại resource ID và trạng thái để janitor hoặc operator xử lý.

Không dùng một retry vô hạn cho cleanup. Một chính sách thực tế có thể thử lại một số lần với backoff ngắn cho lỗi tạm thời, sau đó ghi cleanup failure và tiếp tục giải phóng các tài nguyên còn lại.

Nếu cleanup một dependency thất bại, vẫn cần cố gắng đóng các dependency khác. ResourceScope ở ví dụ trên tiếp tục duyệt stack và gắn các lỗi cleanup bổ sung vào exception đầu tiên.

## 6. Thu thập bằng chứng trước khi đóng dependency

Khi test thất bại, thứ tự thu thập và teardown ảnh hưởng trực tiếp tới khả năng điều tra. Nên thực hiện theo trình tự:

1. Ghi nhận test failure, exception và timestamp.
2. Chụp trạng thái dependency khi chúng vẫn còn hoạt động.
3. Thu thập log từ ứng dụng và các dependency liên quan.
4. Lấy metadata như container inspect, process status, health state, port mapping và version.
5. Ghi correlation ID, request ID, resource ID và worker ID.
6. Làm sạch dữ liệu nhạy cảm và xác minh artifact có thể đọc.
7. Dừng service, container và giải phóng tài nguyên.
8. Publish artifact và ghi kết quả cleanup.

Không nên dừng database hoặc broker ngay khi assertion thất bại nếu cần log để xác định dữ liệu đã được ghi hay message đã được xử lý chưa. Tuy nhiên, cũng không nên giữ dependency quá lâu làm tăng chi phí hoặc ảnh hưởng run khác. Đặt giới hạn thời gian cho bước chẩn đoán và thu thập các bằng chứng có giá trị cao trước.

Một số log vẫn có thể truy xuất sau khi container dừng, nhưng khi container bị xóa hoặc volume bị xóa thì dữ liệu có thể mất. Quy trình nên dựa trên hành vi được xác minh của nền tảng, không giả định log luôn còn sau teardown.

## 7. Những loại log và metadata cần thu thập

Một gói diagnostics hữu ích thường kết hợp nhiều nguồn:

| Nguồn | Dữ liệu cần lấy | Câu hỏi điều tra |
|---|---|---|
| Test runner | Stack trace, test ID, attempt, worker, duration | Test nào thất bại và tại bước nào? |
| Application | Application log, request log, exception | Ứng dụng nhận request và xử lý ra sao? |
| Database | Error log, connection count, transaction state, query metadata đã làm sạch | Kết nối hoặc transaction có lỗi không? |
| Message broker | Broker log, topic/queue, consumer lag, dead-letter count | Message đã được publish hoặc consume chưa? |
| Container runtime | Container state, exit code, restart count, health status | Container có restart hoặc bị kill không? |
| Network | DNS result, connection error, timeout, TLS detail | Request có tới được dependency không? |
| Host/runner | CPU, memory, disk, process list, disk pressure | Runner có bị thiếu tài nguyên không? |
| Cloud provider | Resource event, audit event, throttling response | Tài nguyên có bị thay đổi hoặc giới hạn không? |

Không phải test failure nào cũng cần dump toàn bộ dữ liệu. Hãy thu thập theo dependency liên quan và loại lỗi. Ví dụ, lỗi connection refused cần trạng thái process, port, health check và log startup; lỗi dữ liệu sai cần request ID, database transaction metadata và log ứng dụng.

## 8. Gắn correlation ID và timestamp

Log chỉ có ích khi có thể liên kết các sự kiện giữa nhiều tiến trình. Mỗi test run nên có run ID; mỗi test execution có test ID và attempt; mỗi worker có worker ID; mỗi request có correlation ID hoặc trace ID nếu hệ thống hỗ trợ.

Metadata nên được ghi thống nhất:

- run_id
- test_case_id và execution_id
- attempt
- worker_id
- dependency_name và dependency_version
- build_id hoặc commit
- environment
- timestamp UTC
- correlation_id hoặc request_id
- resource_id hoặc container_id

Dùng timestamp ISO 8601 với múi giờ rõ ràng, ưu tiên UTC khi lưu artifact. Đồng bộ thời gian của runner và service nếu có thể. Nếu log từ nhiều máy có clock skew, ghi nhận sai lệch để tránh sắp xếp sự kiện sai thứ tự.

Không đặt secret hoặc dữ liệu cá nhân vào correlation ID. ID nên ngẫu nhiên hoặc không mang ý nghĩa nhạy cảm; liên kết với dữ liệu test thông qua execution record có kiểm soát quyền truy cập.

## 9. Lưu log liên tục thay vì chỉ lấy cuối run

Nếu chỉ thu thập log sau khi test thất bại, tiến trình có thể đã crash hoặc runner bị dừng trước khi lấy được dữ liệu. Với dependency quan trọng, nên stream stdout/stderr và log ứng dụng vào artifact directory hoặc hệ thống log tập trung trong suốt test run.

Cách tiếp cận:

- Gắn prefix run ID và dependency name.
- Giữ timestamp của log gốc.
- Dùng rolling file hoặc giới hạn kích thước để tránh đầy disk.
- Lưu log cuối cùng trước teardown.
- Tách log tổng hợp theo dependency để dễ lọc.
- Có chính sách retention theo mức độ nhạy cảm và chi phí.

Không buffer toàn bộ log lớn trong bộ nhớ test process. Dùng file stream hoặc log collector bên ngoài. Nếu worker JVM bị crash, collector độc lập vẫn có cơ hội giữ lại dữ liệu đã nhận.

## 10. Phân biệt log, state snapshot và artifact

Ba loại bằng chứng này bổ sung cho nhau:

- **Log:** chuỗi sự kiện theo thời gian, thường có timestamp và mức độ.
- **State snapshot:** trạng thái tại một thời điểm, ví dụ container inspect, health status, process exit code hoặc số lượng message trong queue.
- **Artifact:** file hoặc dữ liệu được lưu để người khác kiểm tra, ví dụ screenshot, thread dump, heap summary, report, log bundle hoặc cấu hình đã làm sạch.

Một log có thể nói database connection timeout; state snapshot cho biết database container đang unhealthy; artifact có thể chứa test report và cấu hình endpoint. Kết hợp ba loại giúp tránh kết luận dựa trên một dòng log đơn lẻ.

Snapshot cần được tạo trước khi resource bị xóa. Với container, có thể lưu inspect output, image digest, port mapping, exit code và health status. Với cloud resource, lưu ID, trạng thái, region và event liên quan, nhưng không sao chép secret hoặc dữ liệu không được phép.

## 11. Ví dụ dùng Docker Compose với project riêng cho từng run

Docker Compose thường được dùng để khởi chạy nhiều dependency cho integration test. Mỗi test run nên dùng project name riêng để tránh trùng container, network và volume với run khác.

Ví dụ lệnh vận hành:

~~~bash
export COMPOSE_PROJECT_NAME="qa-$RUN_ID"
export ARTIFACT_DIR="artifacts/$RUN_ID"

mkdir -p "$ARTIFACT_DIR"

docker compose -p "$COMPOSE_PROJECT_NAME" -f compose.test.yml up -d --wait

# Chạy test sau khi dependency đã sẵn sàng.
./mvnw verify
~~~

Tùy phiên bản Docker Compose, tùy chọn wait có thể không có sẵn. Khi đó dùng health check trong Compose và một bước readiness probe có timeout.

Sau khi test hoàn tất hoặc thất bại, thu thập diagnostics trước khi dừng:

~~~bash
docker compose -p "$COMPOSE_PROJECT_NAME" -f compose.test.yml ps -a \
  > "$ARTIFACT_DIR/compose-ps.txt" 2>&1 || true

docker compose -p "$COMPOSE_PROJECT_NAME" -f compose.test.yml logs \
  --no-color --timestamps \
  > "$ARTIFACT_DIR/dependency-logs.txt" 2>&1 || true

docker compose -p "$COMPOSE_PROJECT_NAME" -f compose.test.yml down \
  --remove-orphans --volumes
~~~

Dùng project name riêng để giới hạn phạm vi tài nguyên. Tùy chọn volumes sẽ xóa volume thuộc project; chỉ dùng khi volume được tạo riêng cho test run và không chứa dữ liệu cần giữ. Với volume dùng chung hoặc cần điều tra lâu hơn, hãy sao lưu artifact cần thiết và dùng cleanup policy phù hợp trước khi xóa.

Không chạy lệnh teardown trên project name chung của nhiều nhóm. Điều đó có thể dừng service mà test run khác đang sử dụng.

## 12. Thu thập log khi test runner thất bại

CI pipeline nên có bước thu thập artifact chạy ngay cả khi bước test trả về exit code khác 0. Mẫu khái niệm:

~~~yaml
steps:
  - name: Start dependencies
    run: start-test-dependencies

  - name: Run tests
    run: ./mvnw verify

  - name: Collect diagnostics
    if: always()
    run: collect-test-diagnostics

  - name: Stop dependencies
    if: always()
    run: stop-test-dependencies

  - name: Publish artifacts
    if: always()
    run: publish-test-artifacts
~~~

Đây là cấu trúc minh họa, cú pháp điều kiện luôn chạy tùy nền tảng CI. Bước collect phải chạy trước stop để có thể lấy log và inspect state. Nếu nền tảng hỗ trợ artifact upload khi job thất bại, cấu hình upload theo điều kiện always hoặc tương đương.

Cần giữ exit code của test làm kết quả chính. Nếu bước collect hoặc cleanup cũng lỗi, ghi nhận chúng thành lỗi phụ hoặc trạng thái riêng. Không để một lệnh collect có exit code 0 ghi đè kết quả test thất bại; cũng không để cleanup failure làm mất test report.

## 13. Bảo toàn lỗi gốc khi diagnostics hoặc cleanup cũng thất bại

Một test có thể thất bại vì assertion, sau đó log collector không đọc được container và cleanup cũng timeout. Nếu exception cleanup ghi đè exception assertion, nhóm sẽ mất nguyên nhân đầu tiên.

Quy tắc xử lý:

- Giữ test failure làm primary failure.
- Gắn diagnostics failure và cleanup failure như suppressed/secondary error.
- Nếu test thành công nhưng cleanup thất bại, đánh dấu run có lỗi vận hành hoặc teardown failure.
- Nếu diagnostics thất bại, vẫn tiếp tục cleanup.
- Nếu một cleanup thất bại, tiếp tục đóng các dependency còn lại.
- Ghi rõ bước nào thất bại và resource nào còn tồn tại.

Ví dụ Java minh họa:

~~~java
Throwable primaryFailure = null;

try {
    runTestScenario();
} catch (Throwable testFailure) {
    primaryFailure = testFailure;

    try {
        collectDependencyDiagnostics();
    } catch (Exception diagnosticsFailure) {
        testFailure.addSuppressed(diagnosticsFailure);
    }

    throw testFailure;
} finally {
    try {
        closeAllDependencies();
    } catch (Exception cleanupFailure) {
        if (primaryFailure != null) {
            primaryFailure.addSuppressed(cleanupFailure);
        } else {
            throw cleanupFailure;
        }
    }
}
~~~

Đoạn code mô tả nguyên tắc điều phối. Trong framework thực tế, nên đặt logic này trong fixture, extension hoặc test-run listener dùng chung. Nếu test setup có thể thất bại trước khi test method bắt đầu, diagnostics và cleanup phải được gắn vào lifecycle setup/teardown của framework chứ không chỉ bao quanh phần thân test.

Không bắt mọi lỗi rồi bỏ qua. Gắn lỗi phụ vào primary failure hoặc ghi thành event riêng để báo cáo không che khuất sự cố.

## 14. Ví dụ JUnit 5 với container dependency

Với Testcontainers, có thể khởi động database hoặc broker cho integration test. Nếu test thất bại, lấy log và trạng thái container trước khi dừng hoặc để framework tự dừng container.

Ví dụ minh họa một resource có vòng đời tường minh:

~~~java
GenericContainer<?> redis =
    new GenericContainer<>("redis:7-alpine")
        .withExposedPorts(6379);

Throwable primaryFailure = null;

try {
    redis.start();
    waitForRedis(redis);

    runScenario(redis.getHost(), redis.getMappedPort(6379));
} catch (Throwable failure) {
    primaryFailure = failure;
    try {
        String logs = redis.getLogs();
        saveArtifact("redis-container.log", logs);
        saveArtifact("redis-container-state.txt", inspectContainer(redis));
    } catch (Exception diagnosticsFailure) {
        failure.addSuppressed(diagnosticsFailure);
    }

    throw failure;
} finally {
    try {
        if (redis.isRunning()) {
            redis.stop();
        }
    } catch (Exception cleanupFailure) {
        if (primaryFailure != null) {
            primaryFailure.addSuppressed(cleanupFailure);
        } else {
            throw cleanupFailure;
        }
    }
}
~~~

Đây là mẫu minh họa; API inspectContainer và saveArtifact là helper của dự án, và đoạn mã nằm trong method khai báo throws Throwable. Khi test thất bại, lỗi diagnostics và cleanup được gắn vào lỗi gốc. Khi test thành công nhưng cleanup thất bại, cleanup exception được ném ra để lần chạy không báo thành công giả.

Nếu container không khởi động được, log container có thể chưa có hoặc chưa đủ. Khi đó cần thu thập thêm Docker daemon event, image reference, exit code, inspect output và log của bước pull/start. Không chỉ gọi getLogs rồi kết luận dependency không có lỗi.

Nếu dùng annotation quản lý container tự động, hãy xác định callback nào chạy trước khi container bị dừng. Đặt việc thu thập diagnostics tại hook phù hợp hoặc dùng container lifecycle do fixture quản lý khi cần kiểm soát thứ tự chính xác.

## 15. Database teardown và giữ bằng chứng dữ liệu

Database có thể chứa bằng chứng quan trọng về transaction, schema, lock hoặc dữ liệu sau khi test thất bại. Cleanup cần phân biệt tài nguyên dùng chung với dữ liệu riêng của test.

Các cách cleanup thường gặp:

| Cách | Phạm vi | Khi phù hợp |
|---|---|---|
| Rollback transaction | Một transaction | Test có thể giữ mọi thao tác trong cùng transaction |
| Xóa bản ghi theo test namespace | Dữ liệu của một test/run | Test gọi qua nhiều transaction hoặc service |
| Drop schema riêng | Một schema do run tạo | Database dùng chung nhưng schema tách biệt |
| Hủy database container | Instance riêng của run | Database chỉ phục vụ một run |
| Giữ snapshot đã làm sạch | Bằng chứng có kiểm soát | Cần điều tra lỗi dữ liệu phức tạp |

Không rollback rồi mới thu thập bằng chứng nếu cần biết trạng thái commit thực tế. Có thể chụp record ID, transaction outcome và log liên quan trước khi rollback hoặc drop schema.

Không dump toàn bộ database khi test thất bại nếu không có nhu cầu và quyền phù hợp. Ưu tiên truy vấn có giới hạn theo resource ID hoặc namespace của test. Làm sạch dữ liệu cá nhân và secret trước khi lưu artifact.

## 16. Message broker, queue và cache

Message broker và cache thường tạo side effect bất đồng bộ. Test có thể kết thúc trước khi consumer xử lý xong message, khiến teardown xóa queue hoặc topic trước khi bằng chứng được thu thập.

Khi điều tra:

- Ghi topic, queue, partition hoặc consumer group liên quan.
- Lưu message ID/correlation ID và timestamp.
- Ghi số lượng message pending, lag hoặc dead-letter.
- Thu thập log producer và consumer.
- Chụp trạng thái trước khi xóa topic hoặc namespace.
- Không lưu payload nhạy cảm nguyên bản nếu không được phép.

Với cache, dùng key prefix theo run/test để tránh xóa key của test khác. Teardown chỉ xóa prefix thuộc owner. Nếu cache instance riêng cho run, có thể dừng instance sau khi lưu log và metrics cần thiết.

Không xóa toàn bộ queue hoặc flush toàn bộ cache của một môi trường dùng chung chỉ để làm test sạch. Việc đó có thể phá hủy dữ liệu của nhóm khác và làm mất bằng chứng.

## 17. Local process và stdout/stderr

Dependency có thể là process được khởi chạy từ test harness, ví dụ mock server hoặc fake SMTP. Khi khởi động process, cần lưu PID, command đã làm sạch, working directory, port và đường dẫn log.

Không nên chỉ giữ stdout/stderr trong một buffer không giới hạn. Có thể redirect ra file hoặc stream qua logger có giới hạn kích thước. Khi process chết, lưu exit code và thời điểm kết thúc.

Một quy trình an toàn:

1. Tạo thư mục artifact riêng cho run.
2. Khởi động process với stdout/stderr được redirect.
3. Lưu PID và cấu hình không nhạy cảm.
4. Chờ readiness bằng probe có timeout.
5. Khi test thất bại, sao chép log và trạng thái process.
6. Gửi tín hiệu shutdown có timeout.
7. Nếu process không dừng, kết thúc theo chính sách và ghi nhận PID.
8. Xác minh port được giải phóng.

Trên runner dùng chung, không kill theo tên process chung như java hoặc node vì có thể dừng process của job khác. Dùng PID do chính fixture tạo và xác minh owner trước khi kết thúc.

## 18. Teardown khi runner bị dừng bất thường

Fixture, finally block hoặc CI post-step không thể chạy trong mọi tình huống. Máy runner có thể bị mất, tiến trình bị kill cưỡng bức hoặc job bị hủy. Với tài nguyên cloud/container tồn tại ngoài runner, cần cơ chế phục hồi độc lập:

- Gắn label theo run ID, worker ID và owner.
- Đặt TTL hoặc expiration time khi tạo tài nguyên.
- Dùng lease có thời hạn cho tài nguyên độc quyền.
- Ghi resource ID ngay sau khi tạo vào metadata của run.
- Có janitor tìm tài nguyên hết hạn hoặc không còn owner.
- Giới hạn quyền janitor chỉ xóa resource thuộc namespace được quản lý.
- Ghi audit event khi dọn tài nguyên mồ côi.
- Cảnh báo khi cleanup vượt thời gian hoặc quota.

Một job dọn dẹp định kỳ không nên xóa tài nguyên chỉ dựa vào tên có tiền tố giống test. Cần xác minh label, tuổi, trạng thái lease và chính sách owner. Nếu resource vẫn được run đang hoạt động sử dụng, janitor phải bỏ qua.

TTL là lớp bảo vệ khi cleanup trong tiến trình không chạy được; nó không thay thế việc thu thập diagnostics và teardown bình thường.

## 19. Quản lý artifact và bảo vệ dữ liệu

Log và snapshot có thể chứa access token, cookie, email, thông tin cá nhân, query có dữ liệu thật hoặc nội dung request/response nhạy cảm. Artifact cần được xử lý như dữ liệu có kiểm soát.

Nguyên tắc:

1. Chỉ thu thập nguồn dữ liệu cần thiết cho việc điều tra.
2. Redact secret, Authorization header, cookie và trường nhạy cảm trước khi publish.
3. Không dump environment variables hoặc system properties đầy đủ.
4. Phân quyền artifact theo nhóm cần điều tra.
5. Đặt retention phù hợp với mức độ nhạy cảm và chính sách tổ chức.
6. Dùng đường dẫn có run ID và execution ID, không nhúng thông tin cá nhân.
7. Ghi metadata để liên kết artifact với test và dependency.
8. Xóa artifact hết hạn theo chính sách và giữ audit trail cần thiết.

Nếu cần giữ raw log để điều tra sâu, lưu trong vùng hạn chế quyền truy cập và tạo bản đã làm sạch để chia sẻ rộng hơn. Không giả định masking ở CI có thể che mọi secret; thiết kế logging để tránh ghi secret ngay từ đầu.

## 20. Phân loại lỗi dựa trên bằng chứng dependency

Sau khi thu thập diagnostics, phân loại sự cố theo bằng chứng:

| Nhóm | Dấu hiệu có thể gặp | Hướng kiểm tra |
|---|---|---|
| Test/product failure | Dependency healthy, request đến service, actual khác expected | Kiểm tra application log, request/response, dữ liệu |
| Dependency startup failure | Health check không đạt, process exit sớm | Image/version, startup log, config, port, quota |
| Network/DNS/TLS | Connection refused, timeout, name resolution hoặc handshake lỗi | DNS, route, certificate, firewall, endpoint |
| Resource exhaustion | OOM, disk full, CPU throttling, connection pool cạn | Runner metrics, container stats, heap, disk |
| Data collision | Duplicate key, record bị thay đổi, namespace dùng chung | Run/worker ID, data ownership, cleanup cũ |
| Dependency regression | Cùng test và config nhưng version dependency thay đổi | Image digest, service version, release notes nội bộ |
| Teardown failure | Test đã hoàn tất nhưng stop/delete thất bại | Resource ID, quyền cleanup, timeout, provider status |

Không tự động retry mọi test thất bại. Retry có thể che giấu dependency không ổn định hoặc tạo side effect trùng. Trước khi retry, xác định thao tác có idempotent không, trạng thái dữ liệu hiện tại là gì và dependency đã trở lại healthy chưa.

## 21. Quy trình điều tra một lần chạy thất bại

Một quy trình điều tra có thể thực hiện theo thứ tự:

1. Mở test execution và xác định test case, attempt, run ID, build và worker.
2. Xác định bước đầu tiên thất bại và timestamp.
3. Kiểm tra readiness và health state của dependency tại thời điểm đó.
4. Tìm log theo correlation ID, request ID hoặc resource ID.
5. So sánh log ứng dụng với log dependency và trạng thái container/process.
6. Kiểm tra tài nguyên runner như memory, CPU, disk và network.
7. Đối chiếu phiên bản dependency, cấu hình, image digest và endpoint.
8. Xác định lỗi thuộc test, sản phẩm, dependency hay hạ tầng.
9. Ghi kết luận, bằng chứng và mức độ tin cậy; nêu phần chưa xác định.
10. Chỉ chạy lại sau khi đã kiểm tra side effect và điều kiện ban đầu.

Nếu log thiếu, ghi rõ nguồn nào không thu thập được, vì sao và ảnh hưởng tới kết luận. Không suy đoán root cause chỉ từ thông báo cuối cùng của test runner.

## 22. Ví dụ bố trí thư mục artifact

Một cấu trúc nhất quán giúp người khác tìm được bằng chứng:

~~~text
artifacts/
  RUN-2026-041/
    run-metadata.json
    test-report/
      junit.xml
      summary.html
    dependencies/
      postgres/
        logs.txt
        inspect.json
        health.txt
      redis/
        logs.txt
        inspect.json
      mock-api/
        stdout.log
        stderr.log
        process-state.txt
    tests/
      TC-ORDER-014/
        ATTEMPT-02/
          failure.txt
          screenshot.png
          request-redacted.json
          application.log
    cleanup/
      cleanup-summary.json
      remaining-resources.txt
~~~

run-metadata nên ghi build, commit, environment, config version, test suite revision, worker mapping và dependency versions. Không lưu secret trong metadata.

cleanup-summary ghi tài nguyên nào đã đóng, thời điểm, kết quả, lỗi và resource ID còn lại. Đây là bằng chứng quan trọng để biết run có để lại tài nguyên mồ côi hay không.

## 23. Theo dõi chất lượng teardown

Teardown không chỉ là bước kỹ thuật cuối cùng. Nhóm có thể theo dõi chất lượng cleanup qua các chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| Cleanup success rate | Tỷ lệ dependency được giải phóng thành công |
| Orphan resource count | Số tài nguyên hết hạn hoặc không còn owner |
| Cleanup duration | Thời gian từ lúc bắt đầu tới khi hoàn tất teardown |
| Diagnostics capture rate | Tỷ lệ lần thất bại có đủ artifact bắt buộc |
| Missing artifact rate | Tỷ lệ run thất bại nhưng thiếu một hoặc nhiều nguồn bằng chứng |
| Dependency startup failure rate | Tỷ lệ lần cấp phát/readiness thất bại |
| Resource cost per run | Chi phí tài nguyên tạm theo test run |

Cần định nghĩa mẫu số rõ ràng. Ví dụ, diagnostics capture rate chỉ tính các run có failure cần điều tra; một artifact không tồn tại do dependency chưa từng khởi động cần được phân loại khác với lỗi collector.

Theo dõi xu hướng giúp phát hiện fixture cleanup không ổn định, runner thường xuyên bị thiếu tài nguyên hoặc log collector bị lỗi sau một thay đổi pipeline.

## 24. Những sai lầm thường gặp

**Dừng dependency ngay khi test fail:** log và trạng thái bị mất trước khi thu thập. Chụp diagnostics trước teardown.

**Chỉ đăng ký cleanup sau khi setup hoàn tất:** lỗi giữa chừng để lại tài nguyên. Đăng ký cleanup ngay sau mỗi lần cấp phát.

**Cleanup theo thứ tự tạo:** service phụ thuộc bị dừng sau database hoặc broker. Đóng theo thứ tự ngược với dependency graph.

**Một cleanup failure làm dừng toàn bộ teardown:** các tài nguyên khác tiếp tục bị rò. Thu thập lỗi và vẫn cố gắng đóng phần còn lại.

**Cleanup exception che test failure:** báo cáo chỉ còn lỗi đóng container. Giữ lỗi test làm primary và gắn cleanup/diagnostics failure như lỗi phụ.

**Chỉ lấy log khi test kết thúc:** runner crash có thể làm mất log chưa flush. Stream log liên tục cho dependency quan trọng.

**Dùng chung Compose project name:** teardown một run có thể dừng container của run khác. Tạo project namespace riêng.

**Xóa volume dùng chung:** mất dữ liệu hoặc ảnh hưởng nhóm khác. Chỉ xóa volume thuộc run sở hữu và đã được xác định.

**Không đặt timeout:** shutdown hoặc log collector treo vô hạn. Đặt timeout và ghi lại resource chưa xử lý.

**Retry mà không kiểm tra trạng thái:** tạo giao dịch hoặc message trùng. Tra cứu side effect trước khi chạy lại.

**Thu thập log không lọc:** artifact làm lộ token hoặc dữ liệu cá nhân. Redact trước khi publish và giới hạn quyền truy cập.

**Không có janitor:** runner bị kill để lại tài nguyên cloud tồn tại lâu. Dùng TTL, lease và job dọn dẹp có kiểm soát.

## 25. Checklist đóng dependency và thu thập log

**Trước khi chạy**

- [ ] Liệt kê dependency và xác định owner của từng tài nguyên.
- [ ] Ghi phiên bản, endpoint, resource ID và run namespace.
- [ ] Đặt readiness check có timeout.
- [ ] Đăng ký cleanup ngay sau khi cấp phát.
- [ ] Xác định log, state snapshot và artifact cần giữ.
- [ ] Tạo artifact directory riêng cho run/worker.
- [ ] Xác định cách redact và quyền truy cập log.
- [ ] Đặt TTL hoặc phương án janitor cho tài nguyên bên ngoài runner.

**Khi test thất bại**

- [ ] Ghi test ID, attempt, worker ID, timestamp và exception gốc.
- [ ] Thu thập log dependency trước khi stop/remove.
- [ ] Chụp health state, exit code, inspect output và metrics cần thiết.
- [ ] Gắn correlation ID, request ID và resource ID.
- [ ] Thu thập log ứng dụng và test runner liên quan.
- [ ] Làm sạch dữ liệu nhạy cảm trước khi publish.
- [ ] Ghi rõ nguồn bằng chứng không lấy được và lý do.

**Khi teardown**

- [ ] Đóng theo thứ tự ngược với dependency graph.
- [ ] Dùng cleanup idempotent và timeout hữu hạn.
- [ ] Tiếp tục đóng tài nguyên khác khi một cleanup thất bại.
- [ ] Giữ nguyên lỗi gốc và gắn cleanup failure như lỗi phụ.
- [ ] Xác minh process, container, port, volume và cloud resource đã được xử lý.
- [ ] Ghi resource ID còn sót để phục hồi.

**Sau khi chạy**

- [ ] Publish report và artifact kể cả khi test thất bại.
- [ ] Lưu cleanup summary và remaining resource list.
- [ ] Kiểm tra log đã được redacted và phân quyền đúng.
- [ ] Đối chiếu test failure với dependency state và version.
- [ ] Chỉ retry khi đã đánh giá side effect và điều kiện đầu vào.
- [ ] Theo dõi orphan resource và cleanup trend.

## 26. Nguyên tắc vận hành

Đóng dependency và thu thập log khi lần chạy thất bại cần duy trì các nguyên tắc sau:

1. **Mỗi dependency có owner:** biết ai tạo, ai dùng và ai chịu trách nhiệm cleanup.
2. **Đăng ký cleanup sớm:** ghi nhận cách giải phóng ngay sau khi cấp phát thành công.
3. **Readiness trước test:** chỉ chạy khi dependency đáp ứng điều kiện sẵn sàng có kiểm tra.
4. **Diagnostics trước teardown:** lưu log và state snapshot trước khi dừng hoặc xóa tài nguyên.
5. **Đóng theo thứ tự ngược:** service phụ thuộc được dừng trước dependency nền.
6. **Cleanup idempotent và có timeout:** tránh rò tài nguyên và tránh treo pipeline.
7. **Bảo toàn lỗi gốc:** diagnostics hoặc cleanup failure không được che mất test failure ban đầu.
8. **Log có thể liên kết:** run ID, test ID, worker ID, timestamp và correlation ID giúp ghép sự kiện.
9. **Artifact an toàn:** redaction, quyền truy cập và retention tuân theo chính sách dữ liệu.
10. **Có phục hồi ngoài tiến trình:** TTL, lease và janitor xử lý tài nguyên khi runner dừng bất thường.

Khi dependency được quản lý theo vòng đời rõ ràng và log được thu thập đúng thời điểm, nhóm có thể phân biệt lỗi sản phẩm với lỗi môi trường, tái dựng trạng thái của lần chạy và tránh để tài nguyên tạm ảnh hưởng test tiếp theo. Đây là nền tảng để các lần kiểm thử tích hợp có thể tái lập, điều tra và truy vết bằng bằng chứng đáng tin cậy.
