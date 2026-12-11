# Cô lập filesystem, port, database và tài khoản theo worker

Khi CI chạy nhiều test worker cùng lúc, mỗi worker có thể khởi động ứng dụng, tạo file, mở server, ghi database và đăng nhập vào hệ thống thử nghiệm. Nếu các worker dùng chung thư mục tạm, port cố định, database hoặc tài khoản có trạng thái thay đổi, chúng có thể ghi đè dữ liệu của nhau, chiếm tài nguyên của nhau hoặc làm test thất bại không ổn định. Một test pass khi chạy riêng nhưng fail khi chạy song song thường là dấu hiệu cần kiểm tra ownership và phạm vi tài nguyên.

**Cô lập tài nguyên theo worker** là việc cấp cho mỗi worker một namespace và tập tài nguyên có thể thay đổi riêng, sau đó thu hồi đúng những tài nguyên mà worker đó sở hữu. Phạm vi cần xét không chỉ là database: filesystem, network port, process, browser profile, tài khoản, session, queue, cache và dữ liệu test đều có thể gây xung đột.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, isolation phải được thiết kế như một phần của vòng đời test run: xác định run/worker/attempt, cấp tài nguyên, xác minh readiness, thực thi, thu bằng chứng và cleanup. Cách làm này giúp tăng concurrency mà vẫn giữ kết quả tái lập, có thể truy vết và an toàn khi một worker bị timeout hoặc bị hủy.

## 1. Vì sao tài nguyên dùng chung gây flaky test?

Giả sử một pipeline có bốn worker. Mỗi worker khởi động web application trên port `8080`, ghi file `report.json` trong cùng thư mục `build/test-output`, dùng database `test_db` và đăng nhập bằng tài khoản `qa-user`. Khi chạy đồng thời:

- Worker đầu tiên bind port `8080`; worker còn lại không thể khởi động hoặc vô tình gọi nhầm server của worker đầu.
- Hai worker ghi cùng `report.json`; nội dung bị ghi đè hoặc file ở trạng thái chưa hoàn chỉnh khi worker khác đọc.
- Worker A xóa dữ liệu database để cleanup trong lúc worker B đang xác minh.
- Worker A đăng xuất hoặc đổi mật khẩu tài khoản `qa-user` trong lúc worker B đang dùng session.
- Worker A dừng process theo PID được lưu trong file dùng chung và vô tình dừng process của worker B.
- Một test retry dùng lại thư mục, database hoặc tài khoản còn state của attempt trước.

Những lỗi này có thể xuất hiện dưới dạng `Address already in use`, file không tồn tại, JSON bị cắt, login thất bại, dữ liệu biến mất, assertion đọc nhầm kết quả hoặc timeout. Chúng thường phụ thuộc timing nên khó tái hiện bằng cách chạy tuần tự.

## 2. Xác định ownership trước khi cấp tài nguyên

Mỗi tài nguyên có thể thay đổi cần có owner rõ ràng. Một namespace thường được tạo từ các thành phần:

```text
<environment>-<run_id>-<job_id>-<worker_id>-<attempt_id>

Ví dụ:
ci-8421-job-3-worker-2-attempt-1
```

Ý nghĩa:

- `environment`: môi trường test, chẳng hạn CI hoặc integration.
- `run_id`: định danh pipeline/test run.
- `job_id`: job hoặc shard đang chạy.
- `worker_id`: worker sở hữu tài nguyên.
- `attempt_id`: lần chạy cụ thể, hữu ích khi framework retry test.

Không phải tài nguyên nào cũng cần toàn bộ thành phần. Một database có thể được cấp theo worker và dùng chung trong các test của worker đó; thư mục output có thể tách theo attempt; một test account có thể được lease trong suốt worker lifetime. Điều quan trọng là phạm vi lifetime phải phù hợp với phạm vi state được chia sẻ.

Tên namespace cần được chuẩn hóa theo giới hạn của filesystem, database engine và provider. Chỉ dùng ký tự an toàn, giới hạn độ dài và thêm hash nếu cần rút gọn mà vẫn tránh va chạm. Không đưa email, tên người dùng, token hoặc dữ liệu cá nhân vào tên tài nguyên.

## 3. Ma trận tài nguyên và chiến lược cô lập

| Tài nguyên | Xung đột thường gặp | Cách cô lập theo worker | Bằng chứng cần lưu |
|---|---|---|---|
| Thư mục/file tạm | Ghi đè, đọc file chưa hoàn chỉnh, cleanup chéo | Thư mục gốc riêng, tên file có namespace, fixture temp directory | Đường dẫn workspace, file manifest, owner/run ID |
| Network port | Hai server bind cùng port, test gọi nhầm server | Bind port động, container port mapping, endpoint riêng | Host/port thực tế, process/container ID |
| Database/schema | Dữ liệu trùng, reset/migration chéo | Database/schema/tenant riêng theo worker | Database/schema ID, migration và seed version |
| Tài khoản | Đổi mật khẩu, logout, lock hoặc thay profile lẫn nhau | Account riêng hoặc lease độc quyền | Account alias, lease ID, trạng thái cấp phát |
| Browser/session | Cookie, local storage, profile và download dùng chung | Browser context/profile riêng theo worker | Browser version, context ID, artifact path |
| Queue/cache/object storage | Nhận nhầm message, key collision, xóa object chéo | Queue/group/key prefix/bucket namespace riêng | Resource name, correlation ID, cleanup status |
| Process/container | Dừng nhầm process, đụng tên container | Process group/container name riêng | PID/container ID và owner label |

Không phải tài nguyên nào cũng có thể nhân bản. Nếu provider chỉ cấp một account hoặc một endpoint dùng chung, cần lease/lock có timeout hoặc serialize nhóm test sử dụng tài nguyên đó. Không chia sẻ tài nguyên mutable chỉ vì việc cấp phát riêng khó thực hiện.

## 4. Cô lập filesystem bằng thư mục gốc riêng

Không để test song song ghi file vào một đường dẫn cố định như `test-output/result.json`. Hãy tạo thư mục riêng cho worker hoặc test attempt, rồi đặt mọi file tạm và output có thể thay đổi bên trong thư mục đó.

Ví dụ cấu trúc:

```text
test-artifacts/
  ci-8421/
    worker-1/
      attempt-1/
        downloads/
        screenshots/
        reports/
    worker-2/
      attempt-1/
        downloads/
        screenshots/
        reports/
```

Các nguyên tắc:

- Dùng thư mục tạm được tạo duy nhất bởi OS hoặc framework test.
- Tách `temp`, `downloads`, `screenshots`, `logs` và `reports` theo worker/attempt.
- Truyền workspace qua cấu hình fixture thay vì ghép đường dẫn toàn cục trong nhiều test.
- Không dùng tên file cố định nếu nhiều test có thể ghi đồng thời.
- Ghi file theo kiểu atomic khi cần reader không thấy nội dung một phần: ghi file tạm cùng filesystem rồi rename/replace theo semantics của nền tảng.
- Không dựa vào current working directory nếu runner có thể chạy nhiều project hoặc job trong cùng workspace.
- Cleanup chỉ thư mục do worker sở hữu sau khi đã thu artifact cần giữ.

## 5. Java: dùng `@TempDir` và `Files.createTempDirectory()`

JUnit Jupiter hỗ trợ `@TempDir` để cấp thư mục tạm cho test hoặc test class. Framework quản lý vòng đời thư mục theo scope tương ứng.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReportWriterTest {
    @Test
    void writesReportIntoIsolatedDirectory(@TempDir Path tempDir)
            throws Exception {
        Path report = tempDir.resolve("report.json");

        Files.writeString(report, "{\"status\":\"passed\"}");

        assertEquals("{\"status\":\"passed\"}",
            Files.readString(report));
    }
}
```

Mỗi test nhận thư mục tạm riêng theo lifecycle mà JUnit quản lý. Nếu nhiều test cần dùng chung một thư mục trong phạm vi class, có thể đặt `@TempDir` ở field hoặc parameter của lifecycle method theo quy tắc JUnit. Không giả định thư mục sẽ tồn tại sau khi test kết thúc; nếu artifact cần được giữ khi fail, hãy cấu hình copy vào thư mục report của run trước khi framework cleanup.

Khi cần tạo thư mục theo worker ngoài JUnit fixture:

```java
Path workerRoot = Files.createTempDirectory(
    "ci-8421-worker-2-"
);
Path downloads = Files.createDirectories(workerRoot.resolve("downloads"));
Path reports = Files.createDirectories(workerRoot.resolve("reports"));
```

`createTempDirectory` tạo tên duy nhất dưới thư mục temp mặc định. Nếu pipeline cần thư mục nằm trong workspace được lưu artifact, truyền parent directory đã được cấp cho run thay vì phụ thuộc temp mặc định của máy.

## 6. Tránh cleanup filesystem quá rộng

Cleanup là nơi dễ gây ảnh hưởng chéo nhất. Một worker không nên xóa `test-output`, `build`, hoặc thư mục tạm dùng chung nếu worker khác vẫn đang chạy.

Quy tắc an toàn:

1. Lưu chính xác đường dẫn root mà worker đã tạo khi setup.
2. Chuẩn hóa đường dẫn và xác minh nó nằm bên trong root được phép quản lý.
3. Xác minh owner/run ID trước khi xóa.
4. Không xóa đường dẫn rỗng, root workspace hoặc thư mục cha do cấu hình thiếu.
5. Xử lý symlink/reparse point cẩn thận; không đi theo liên kết ra ngoài namespace dự kiến.
6. Nếu cleanup thất bại, ghi resource path và lỗi để janitor xử lý sau; không chuyển sang xóa rộng hơn.

Nếu nhiều worker ghi vào cùng một artifact collection, mỗi worker nên xuất ra thư mục riêng. Một bước tổng hợp chạy sau khi các worker hoàn tất có thể đọc và hợp nhất report. Việc tổng hợp nên là bước riêng có dependency rõ, không để worker tự ghi cùng một file tổng hợp.

## 7. Cô lập port bằng cách bind động

Hard-code port như `8080` hoặc `5432` thường gây xung đột khi nhiều worker khởi chạy server hoặc dependency trên cùng host. Ưu tiên để OS cấp port trống bằng cách bind port `0`, hoặc để container runtime ánh xạ container port sang host port động.

Với Java `ServerSocket`, có thể yêu cầu OS chọn port:

```java
try (ServerSocket server = new ServerSocket(0)) {
    int assignedPort = server.getLocalPort();
    // Cấu hình client/test dùng assignedPort trong khi server còn bind.
}
```

Đoạn mã minh họa cơ chế bind port động. Trong test server thực tế, hãy cấu hình chính server/framework lắng nghe port `0`, sau đó đọc port được cấp từ server instance. Không mở `ServerSocket(0)`, đọc port, đóng socket rồi mới khởi động server khác trên port đó; giữa hai thao tác có thể có process khác chiếm port (port allocation race).

## 8. Tránh mẫu “tìm port trống rồi đóng”

Một anti-pattern phổ biến là:

1. Tìm một port chưa được dùng.
2. Đóng socket kiểm tra.
3. Khởi động ứng dụng trên port vừa tìm.

Khoảng thời gian giữa bước 2 và 3 tạo race condition. Một worker khác hoặc process khác có thể bind port đó trước. Test sau đó fail ngẫu nhiên với `Address already in use`.

Các lựa chọn tốt hơn:

- Cho web server bind trực tiếp port `0` và lấy port thật từ server sau khi start.
- Dùng container runtime publish port động, sau đó lấy mapped port từ container đang chạy.
- Dùng test framework có cơ chế cấp port và quản lý server lifecycle.
- Giữ socket đã bind và chuyển socket đó cho server nếu framework hỗ trợ socket activation/connector injection.

Không chia sẻ một port cố định giữa nhiều server chỉ vì các server phục vụ cùng một loại test. Nếu cần một reverse proxy dùng chung, proxy phải có routing namespace rõ và từng worker cần upstream riêng.

## 9. Testcontainers: lấy mapped port thay vì giả định host port

Khi dùng Testcontainers, container có thể expose cổng nội bộ và runtime ánh xạ sang một host port khả dụng. Test cần đọc mapped port sau khi container đã start.

```java
PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("postgres:16")
    .withDatabaseName("testdb")
    .withUsername("test")
    .withPassword("test");

postgres.start();

String jdbcUrl = postgres.getJdbcUrl();
String host = postgres.getHost();
Integer mappedPort = postgres.getMappedPort(5432);
```

Đây là ví dụ API Testcontainers Java; cần dependency và lifecycle phù hợp của dự án. Không giả định PostgreSQL luôn có thể truy cập ở `localhost:5432`. Container runtime có thể ánh xạ sang port khác hoặc host khác; dùng JDBC URL/host/port do container cung cấp. Trong suite song song, mỗi worker có thể dùng container riêng hoặc dùng một container được quản lý ở scope lớn hơn với database/schema riêng; lựa chọn phụ thuộc chi phí và mức isolation cần thiết.

## 10. Xác minh readiness sau khi cấp port

Một port đã bind chưa chắc ứng dụng đã sẵn sàng xử lý request. Sau khi start server/container, chờ readiness condition có ý nghĩa:

- Health endpoint trả trạng thái ready.
- Kết nối database thành công và migration đã hoàn tất.
- Consumer đã subscribe hoặc queue đã được khai báo.
- Ứng dụng hoàn tất startup và nạp cấu hình cần thiết.

Chờ bằng polling có timeout hữu hạn. Không dùng một `sleep` cố định làm bằng chứng server đã sẵn sàng. Nếu health endpoint trả `200` trước khi dependency khởi tạo xong, cần dùng readiness check đúng với yêu cầu test thay vì chỉ kiểm tra process còn sống.

Khi readiness timeout, lưu log startup, endpoint, host/port được cấp và trạng thái container/process. Không retry khởi động vô hạn vì có thể che lỗi cấu hình hoặc port conflict.

## 11. Cô lập database theo worker

Database có thể được cô lập bằng database riêng, schema riêng hoặc tenant riêng. Với bài toán worker, namespace thường gắn với run và worker:

```text
ci_8421_worker_1
ci_8421_worker_2
ci_8421_worker_3
```

Mỗi worker chỉ nhận connection profile thuộc namespace của nó. Trước khi test bắt đầu, provisioner tạo database/schema, chạy migration và seed dữ liệu cần thiết. Khi worker kết thúc, đóng connection pool, thu report và chỉ cleanup resource đã xác minh owner.

Chọn phạm vi dựa trên test goal:

- Database riêng khi cần migration độc lập, thay đổi database-level state hoặc isolation mạnh.
- Schema riêng khi muốn tách bảng và dữ liệu trong cùng database.
- Tenant riêng khi ứng dụng thực thi tenant filtering/authorization đầy đủ và test chỉ thay đổi dữ liệu nghiệp vụ theo tenant.
- Lock hoặc serialize khi tài nguyên global không thể phân vùng.

Không cho mọi worker cùng chạy migration/reset trên schema dùng chung. Với tenant riêng, mọi query, cache key và background job phải giữ đúng tenant context.

## 12. Cấp database và connection profile an toàn

Database name/schema nên được tạo từ namespace đã chuẩn hóa. Không nối trực tiếp chuỗi do người dùng hoặc test data cung cấp vào identifier SQL. Tên database/schema thường không thể bind như SQL value parameter; cần validate theo allowlist ký tự, giới hạn độ dài và dùng API/quoting phù hợp của database driver.

Các bước setup:

1. Tạo namespace duy nhất từ run/worker/attempt.
2. Provision database/schema bằng service account có quyền giới hạn.
3. Chạy migration và seed theo version đã biết.
4. Cấp connection string cho worker qua secret/config channel.
5. Xác minh connection trỏ đúng host, database và schema.
6. Giới hạn connection pool để tổng tải không vượt quota server.
7. Khi teardown, dừng background task, đóng pool rồi mới cleanup.

Không in password hoặc full connection string vào log. Có thể ghi host, database alias, schema, TLS mode và connection profile ID đã redact để hỗ trợ truy vết.

## 13. Cô lập tài khoản theo worker

Tài khoản thử nghiệm là tài nguyên có trạng thái: mật khẩu, session, MFA, role, lockout counter, profile, locale, giỏ hàng và preference có thể thay đổi trong quá trình test. Nếu nhiều worker dùng chung một account, hành động của worker này có thể làm worker khác mất session, đổi trạng thái hoặc vượt giới hạn đăng nhập.

Các chiến lược:

- **Account riêng theo worker:** phù hợp khi provider cho phép tạo nhiều user test và mỗi worker cần thay đổi profile/session.
- **Account lease độc quyền:** cấp một account từ pool cho đúng một worker trong thời hạn lease; worker phải trả lại sau cleanup.
- **Account chỉ đọc dùng chung:** chỉ phù hợp khi test không thay đổi profile/session, không có lockout side effect và provider cho phép concurrent session.
- **Tài khoản theo role/permission:** tạo account riêng cho từng role test để kiểm tra authorization mà không đổi role của account dùng chung.
- **Serialize nhóm test:** dùng khi provider chỉ có một account hoặc một account có trạng thái toàn cục không thể cô lập.

Không dùng một tài khoản admin chung cho toàn bộ suite nếu test cần xác minh quyền người dùng. Việc chia sẻ account có thể làm test pass sai vì account có quyền cao hơn role đang được kiểm tra.

## 14. Account pool và lease lifecycle

Nếu số lượng account có giới hạn, có thể quản lý một pool. Một lease cần ghi rõ owner, thời điểm cấp, TTL và cách trả lại.

```text
Account pool:
  qa-worker-01 -> leased to run 8421 / worker 1
  qa-worker-02 -> leased to run 8421 / worker 2
  qa-worker-03 -> available

Lease metadata:
  account_alias
  run_id
  worker_id
  lease_id
  acquired_at
  expires_at
```

Quy trình:

1. Worker yêu cầu account có role và môi trường phù hợp.
2. Allocator khóa/lease một account chưa được sử dụng.
3. Worker nhận alias và secret qua kênh an toàn.
4. Worker xác minh login và quyền trước test.
5. Worker chạy test trong phạm vi lease.
6. Teardown đăng xuất, xóa session hoặc reset trạng thái theo policy.
7. Worker trả lease; allocator đánh dấu account available sau khi reset thành công.
8. Nếu worker bị kill, lease hết TTL và janitor kiểm tra trạng thái trước khi tái cấp.

Không tái cấp account chỉ vì TTL hết nếu phiên cũ vẫn còn active hoặc dữ liệu chưa được reset. Lease cần có fencing token/version hoặc cơ chế tương đương nếu hệ thống có thể giữ worker cũ sống sau khi lease bị thu hồi; nếu không, hai worker có thể cùng sử dụng một account sau khi lease hết hạn.

## 15. Session, MFA và giới hạn đăng nhập

Một account riêng vẫn có thể bị tranh chấp nếu cùng account mở nhiều browser session trong các test của một worker. Xác định rõ session scope:

- Một session cho mỗi test nếu cần isolation tối đa.
- Một session cho một nhóm test nếu state được reset giữa test.
- Một browser context riêng cho mỗi test hoặc worker theo mục tiêu.
- MFA seed hoặc test identity riêng nếu cần kiểm tra flow MFA.

Kiểm tra chính sách concurrent session, session invalidation, refresh token rotation, lockout và rate limit. Nếu đăng nhập nhiều lần làm session cũ bị thu hồi, test song song sẽ gây lỗi dù mỗi worker có browser profile riêng.

Không lưu password, MFA seed, refresh token hoặc cookie trong Markdown, fixture đã commit hay artifact không được bảo vệ. Cấp secret qua secret store của CI và chỉ log account alias/lease ID.

## 16. Cô lập browser profile và download directory

Browser automation cũng cần namespace riêng. Nếu hai worker dùng chung user data directory, cookie database, local storage hoặc download folder, chúng có thể ghi đè session và file.

Khuyến nghị:

- Tạo browser context/profile riêng theo worker hoặc test.
- Đặt download directory riêng cho từng test nếu nhiều download có thể cùng tên.
- Tách screenshot, trace, video và browser log theo run/worker/attempt.
- Không chia sẻ cookie/local storage state giữa test có trạng thái khác nhau.
- Nếu dùng authenticated storage state làm fixture, coi file đó là secret và cấp quyền đọc hạn chế.
- Đóng context/browser trước khi xóa profile hoặc download folder.

Với Playwright, browser context thường cung cấp session isolation nhẹ hơn việc tạo browser process riêng cho từng test. Với Selenium, có thể dùng profile/user-data-dir riêng hoặc WebDriver session riêng. Dù dùng công cụ nào, tránh hard-code cùng profile path cho nhiều worker.

## 17. Kết hợp resource namespace trong cấu hình worker

Một worker nên nhận resource context thống nhất khi khởi động:

```java
record WorkerResources(
    String runId,
    String workerId,
    String attemptId,
    Path workspace,
    URI applicationBaseUrl,
    String databaseName,
    String accountAlias
) {}
```

`WorkerResources` là ví dụ cấu trúc dữ liệu để truyền cấu hình, không phải chuẩn bắt buộc. Có thể bổ sung queue name, bucket prefix, browser profile hoặc lease ID. Không đặt secret trực tiếp trong record nếu record được log hoặc serialize; dùng secret reference/credential provider riêng.

Tạo context ở bước setup và truyền xuống fixture/page object/client. Tránh để từng test tự đoán worker ID hoặc tự tạo resource theo cách khác nhau. Một nguồn cấu hình nhất quán giúp report biết test đã dùng đúng workspace, endpoint, database và account nào.

## 18. Resource registry và ownership manifest

Với suite có nhiều loại tài nguyên, một manifest theo worker giúp cleanup và điều tra chính xác:

```yaml
run_id: ci-8421
worker_id: worker-2
attempt_id: attempt-1
resources:
  workspace: artifacts/ci-8421/worker-2/attempt-1
  application_endpoint: http://127.0.0.1:49172
  database_alias: ci_8421_worker_2
  account_alias: qa-worker-02
  lease_id: lease-9f31
created_at: "2026-12-11T04:00:00Z"
ttl_minutes: 90
```

Đây là ví dụ manifest; không ghi connection password, access token hoặc secret. Resource registry có thể lưu metadata này ở file artifact hoặc service quản lý run. Mỗi resource cần có owner và trạng thái lifecycle như `ALLOCATED`, `READY`, `IN_USE`, `CLEANUP_PENDING`, `RELEASED`.

Manifest giúp janitor chỉ thu hồi resource đã xác minh owner. Nếu resource được tạo nhưng worker chết trước khi ghi manifest, provisioner nên dùng tag/label có run ID ngay tại thời điểm tạo và có cơ chế reconciliation để tìm resource mồ côi.

## 19. Cleanup khi test pass, fail hoặc bị hủy

Cleanup phải được thiết kế cho cả đường đi bình thường lẫn lỗi. Một test có thể fail assertion, process có thể bị kill hoặc CI job bị timeout; không thể chỉ dựa vào `@AfterEach` hoặc `finally` trong process nếu process không còn chạy.

**Trong worker teardown**

1. Ngừng nhận công việc mới.
2. Chờ hoặc dừng background task theo timeout.
3. Thu log, screenshot, trace, report và resource manifest.
4. Đóng browser, server, connection pool và client.
5. Xóa thư mục tạm thuộc worker nếu artifact đã được lưu.
6. Trả account lease sau khi reset session/profile.
7. Đánh dấu resource đã release.

**Ở cấp CI/provisioner**

- Tìm resource có run/worker tag đã hết TTL.
- Xác minh job tương ứng đã kết thúc.
- Kiểm tra không còn process/connection/lease đang hoạt động.
- Cleanup đúng resource ID, không dựa vào wildcard rộng.
- Ghi kết quả cleanup và lỗi còn tồn tại.

Nếu cleanup thất bại, đánh dấu `CLEANUP_PENDING` và chuyển cho janitor có quyền phù hợp. Không che cleanup failure nếu nó có thể ảnh hưởng run sau.

## 20. Giới hạn tài nguyên khi tăng số worker

Isolation tốt không đồng nghĩa có thể tăng worker vô hạn. Mỗi worker có thể tiêu thụ một server, database pool, browser, account, file handle và CPU.

Theo dõi:

| Chỉ số | Ý nghĩa | Dấu hiệu quá tải |
|---|---|---|
| Port allocation/startup failures | Xung đột hoặc giới hạn network resource | `Address already in use`, server không bind được |
| Active processes/containers | Số process và container đồng thời | Memory/CPU tăng, startup chậm |
| DB connections | Tổng kết nối từ mọi worker | Chạm `max_connections`, timeout lấy connection |
| Account pool utilization | Số account đang leased | Worker phải chờ lease hoặc lease bị trùng |
| Filesystem usage | Dung lượng temp và artifact | Disk full, cleanup chậm |
| Open file handles | File/socket đang mở | Lỗi mở file/socket hoặc teardown không hoàn tất |
| Resource provisioning time | Thời gian tạo tài nguyên | Setup trở thành bottleneck |
| Cleanup backlog | Resource chưa được thu hồi | Tài nguyên mồ côi tích lũy |
| Flaky/retry rate | Tỷ lệ test fail không ổn định | Contention hoặc state leakage tăng theo concurrency |

Tăng concurrency theo từng bước và đo throughput cùng failure rate. Nếu số worker tăng nhưng tổng thời gian không giảm, bottleneck có thể nằm ở database, account pool, disk I/O hoặc provider rate limit. Giới hạn worker theo capacity thực tế thay vì chỉ theo số CPU.

## 21. Khi nào phải serialize thay vì cô lập?

Một số tài nguyên không thể nhân bản dễ dàng: account duy nhất do provider cấp, thiết bị phần cứng, sandbox có quota rất thấp, global configuration hoặc một callback URL cố định. Trong trường hợp đó, dùng lock/lease hoặc nhóm test chạy tuần tự.

Quy tắc:

- Lock có owner, timeout và thời gian lease hữu hạn.
- Lock được giải phóng trong teardown và có cơ chế thu hồi khi worker chết.
- Không giữ lock trong lúc test thực hiện công việc không liên quan.
- Báo rõ test đang chờ tài nguyên độc quyền hay bị blocked.
- Không dùng một lock toàn cục cho toàn suite nếu chỉ một nhóm test cần tài nguyên đó.
- Nếu provider có quota, rate limit hoặc concurrent session limit, kiểm tra giới hạn trước khi cấp worker.

Serialize một nhóm test là lựa chọn hợp lệ khi ranh giới tài nguyên không thể chia nhỏ an toàn. Cần ghi nhận lý do và theo dõi thời gian chờ để cân nhắc mở rộng pool hoặc thay đổi test environment.

## 22. Ví dụ xuyên suốt: bốn worker chạy UI integration test

Giả sử một pipeline chạy bốn worker kiểm thử trang quản lý đơn hàng. Mỗi worker cần ứng dụng web, database, browser và tài khoản người dùng.

**Provisioning**

1. CI tạo `run_id` và bốn `worker_id`.
2. Mỗi worker nhận workspace riêng để chứa download, screenshot, trace và report.
3. Mỗi worker khởi động app/test server trên port động; endpoint thực tế được ghi vào resource context.
4. Mỗi worker nhận database/schema riêng và chạy migration/seed.
5. Account allocator cấp một account có role phù hợp bằng lease độc quyền.
6. Worker tạo browser context riêng và đăng nhập bằng account được cấp.

**Execution**

- Test tạo order có external reference gắn namespace worker.
- Download được lưu vào thư mục riêng.
- Browser context không chia sẻ cookie với worker khác.
- Test chờ readiness và trạng thái UI theo điều kiện quan sát được.
- Log/trace gắn `run_id`, `worker_id`, `test_id` và correlation ID.

**Teardown**

- Thu artifact trước cleanup.
- Đóng browser context và app server.
- Đóng database pool rồi cleanup database/schema của worker.
- Reset account/session và trả lease.
- Xóa temp directory hoặc đánh dấu giữ lại khi cần điều tra.
- CI janitor kiểm tra resource mồ côi sau khi run kết thúc.

Nếu provider chỉ có hai account test, allocator chỉ cấp tối đa hai lease đồng thời; hai worker còn lại chờ hoặc chạy nhóm test không cần account. Không dùng chung account giữa bốn worker chỉ để giữ concurrency bằng bốn.

## 23. Phân tích lỗi isolation theo triệu chứng

| Triệu chứng | Tài nguyên nghi ngờ | Kiểm tra đầu tiên |
|---|---|---|
| `Address already in use` | Port | Server có bind port cố định hoặc dùng mẫu find-free-then-close không? |
| Test gọi nhầm ứng dụng/worker | Port/endpoint | Base URL có lấy từ server instance của đúng worker không? |
| File output bị ghi đè | Filesystem | Workspace và tên file có namespace theo worker/attempt không? |
| File thiếu hoặc JSON lỗi | Filesystem/concurrent write | Writer đã hoàn tất/atomic publish trước khi reader mở chưa? |
| Database record biến mất | Database/cleanup | Worker nào sở hữu record và cleanup có xóa phạm vi rộng không? |
| Unique constraint violation | Database/test data | ID có được tạo duy nhất theo worker/test không? |
| Login/session bị thu hồi | Account/session | Có worker khác dùng chung account hoặc refresh token không? |
| Account bị khóa | Account pool | Có nhiều lần login hoặc retry dùng chung account không? |
| Browser thấy dữ liệu worker khác | Browser/storage | Context, cookie, local storage và backend tenant có được cô lập không? |
| Test fail sau khi retry | Attempt namespace | Attempt mới có dùng lại state chưa cleanup không? |
| Disk full hoặc process tồn đọng | Cleanup/resource quota | Có resource mồ côi hoặc artifact giữ quá lâu không? |

Khi điều tra, đối chiếu resource manifest của các worker trong cùng run. So sánh workspace, endpoint, database alias, account lease và attempt ID để tìm tài nguyên bị dùng chung ngoài dự kiến.

## 24. Những anti-pattern cần tránh

- **Dùng port cố định cho mọi worker:** tạo bind conflict hoặc gọi nhầm server.
- **Tìm port trống rồi đóng socket trước khi server bind:** mở ra race condition.
- **Ghi output vào một thư mục chung:** file có thể bị ghi đè hoặc cleanup chéo.
- **Dùng một database rồi truncate trước mỗi test:** worker khác có thể đang sử dụng dữ liệu.
- **Dùng một account mutable cho mọi browser:** session, role, lockout và profile xung đột.
- **Chia sẻ browser profile:** cookie/local storage và download có thể lẫn nhau.
- **Cleanup bằng wildcard hoặc đường dẫn cha:** có thể xóa resource của worker khác.
- **Không gắn owner/TTL cho resource:** worker bị kill để lại tài nguyên vô chủ.
- **Trả account lease trước khi reset session:** worker sau nhận account còn trạng thái cũ.
- **Tăng worker mà không đo capacity:** database, disk, account pool hoặc provider bị quá tải.
- **Retry bằng cùng namespace mà không reset:** attempt mới đọc state cũ.
- **Không lưu endpoint và resource ID thực tế:** khó biết test đã gọi đúng instance nào.

## 25. Checklist cô lập tài nguyên theo worker

**Namespace và ownership**

- [ ] Có `run_id`, `worker_id` và `attempt_id` duy nhất.
- [ ] Mỗi resource mutable có owner, trạng thái và TTL.
- [ ] Tên resource được chuẩn hóa theo giới hạn hệ thống và không chứa secret/PII.
- [ ] Manifest ghi resource ID/alias thực tế đã cấp.

**Filesystem và network**

- [ ] Workspace, temp, download, screenshot, trace và report tách theo worker.
- [ ] Cleanup chỉ xóa root do worker sở hữu sau khi xác minh path.
- [ ] Server bind port động hoặc container runtime cấp mapped port.
- [ ] Không dùng mẫu find-free-then-close.
- [ ] Endpoint được lấy từ server/container instance và readiness được xác minh.

**Database và account**

- [ ] Database/schema/tenant có namespace riêng hoặc nhóm test được serialize có chủ đích.
- [ ] Migration/seed hoàn tất trước khi worker chạy test.
- [ ] Connection pool và tổng connection phù hợp concurrency.
- [ ] Account riêng hoặc lease độc quyền theo role/môi trường.
- [ ] Session, MFA, lockout và rate limit được tính tới.
- [ ] Secret được cấp qua secret store và không xuất hiện trong log/artifact.

**Cleanup và quan sát**

- [ ] Browser, process, connection và background task được đóng đúng thứ tự.
- [ ] Artifact cần điều tra được lưu trước cleanup.
- [ ] Account lease được reset rồi mới trả về pool.
- [ ] Resource có TTL/janitor cho trường hợp worker bị kill.
- [ ] Có metrics provisioning, capacity, collision và cleanup backlog.
- [ ] Test isolation được chạy ở concurrency thực tế và có kiểm tra chéo worker.

Cô lập filesystem, port, database và tài khoản theo worker giúp mỗi test run có vùng tài nguyên riêng, tránh va chạm và hỗ trợ truy vết. Dùng thư mục tạm riêng, port do OS/container cấp, database namespace riêng và account lease độc quyền; gắn owner/TTL cho mọi resource và cleanup theo đúng phạm vi. Khi một tài nguyên không thể nhân bản an toàn, serialize đúng nhóm test sử dụng nó. Kết hợp manifest, readiness check và metrics giúp CI tăng concurrency mà vẫn giữ kết quả ổn định và có thể tái lập.
