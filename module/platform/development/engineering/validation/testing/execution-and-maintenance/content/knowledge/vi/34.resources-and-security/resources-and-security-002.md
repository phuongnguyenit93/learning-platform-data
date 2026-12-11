# Dọn container, tiến trình, tài khoản và dữ liệu tạm sau test

Một test run có thể tạo ra nhiều tài nguyên ngoài chính test process: container database, browser, web server, tiến trình con, tài khoản thử nghiệm, session, queue, bucket, tệp tải xuống và bản ghi trong database. Nếu không thu hồi chúng đúng cách, môi trường kiểm thử sẽ tích tụ dữ liệu cũ, chiếm CPU/RAM/disk, làm các test sau phụ thuộc vào trạng thái trước đó hoặc để lộ thông tin nhạy cảm.

Dọn tài nguyên sau test là một phần của thiết kế test, không phải công việc phụ tùy chọn. Mỗi tài nguyên cần có chủ sở hữu, phạm vi sử dụng, thời điểm hết hạn và cách thu hồi an toàn. Cleanup phải chạy khi test pass, fail, timeout hoặc bị hủy; đồng thời phải có cơ chế dự phòng cho trường hợp tiến trình bị kill cứng hoặc runner mất kết nối.

## 1. Vì sao phải quản lý vòng đời tài nguyên?

Tài nguyên không được thu hồi có thể gây ra các vấn đề sau:

- Container hoặc process còn chạy làm cạn CPU, RAM, disk, port và connection pool.
- Browser session, tab hoặc driver còn tồn tại làm các test sau chậm hoặc dùng nhầm trạng thái đăng nhập.
- Tài khoản và dữ liệu cũ làm test phụ thuộc thứ tự, trùng email/username hoặc đọc nhầm bản ghi.
- Tệp tạm, download và log tích tụ làm đầy workspace hoặc ổ đĩa runner.
- Queue message, cache key và object storage còn sót khiến test tiếp theo nhận dữ liệu ngoài dự kiến.
- Token, cookie, file dump hoặc dữ liệu cá nhân tồn tại lâu hơn thời gian cần thiết.
- Cleanup quá rộng có thể xóa tài nguyên của một test hoặc job khác đang chạy song song.

Mục tiêu là trả môi trường về trạng thái sạch trong phạm vi test sở hữu, giữ lại bằng chứng cần thiết và không ảnh hưởng tài nguyên dùng chung của nhóm khác.

## 2. Nguyên tắc ownership và phạm vi tài nguyên

Trước khi tạo tài nguyên, xác định ai sở hữu nó. Ownership cần được biểu diễn bằng ID hoặc metadata có thể truy vấn, không chỉ dựa vào tên hiển thị.

| Phạm vi | Ví dụ | Vòng đời phù hợp |
|---|---|---|
| Per test | Browser context, tài khoản riêng, thư mục download, fixture record | Tạo trước test, thu hồi trong teardown |
| Per worker | Container service, schema database, cache namespace | Dùng cho các test trong worker, thu hồi khi worker kết thúc |
| Per run/job | Docker network, database container, queue namespace, temp root | Tạo đầu run, thu hồi khi job kết thúc |
| Shared environment | Staging, shared database, sandbox của nhà cung cấp | Không xóa toàn bộ; chỉ xóa tài nguyên có ownership rõ |
| Long-lived service | Test grid, artifact store, observability backend | Được quản lý bởi platform; test chỉ tạo và thu hồi tài nguyên con |

Một tài nguyên nên mang các thuộc tính như:

- `run_id`: định danh lần chạy CI hoặc test suite.
- `test_id` hoặc `test_execution_id`: định danh test tạo tài nguyên.
- `worker_id` hoặc `shard_id`: phân biệt tài nguyên của worker song song.
- `owner`: nhóm hoặc hệ thống chịu trách nhiệm.
- `created_at` và `expires_at`: thời điểm tạo và hạn sử dụng.
- `purpose`: mục đích kiểm thử và ticket/PR liên quan nếu cần.

Đặt tên và label theo cùng quy ước. Ví dụ `qa-run-4821-worker-2-db` dễ truy vết hơn một container tên `test-db`. Tuy nhiên, không đưa email cá nhân, token hoặc dữ liệu nhạy cảm vào tên resource.

## 3. Lập inventory trước khi chạy test

Test harness nên biết tài nguyên nào được tạo và ai sẽ thu hồi chúng. Một inventory đơn giản giúp teardown có thể thực hiện đúng thứ tự.

| Loại tài nguyên | Dấu hiệu nhận biết | Cách thu hồi thường dùng |
|---|---|---|
| Container | Container ID, label, image, network | Stop rồi remove container/network/volume thuộc run |
| Process | PID, process group, command, owner run | Gửi tín hiệu dừng, chờ, sau đó force-kill nếu cần |
| Browser | Driver/session ID, context/page ID | Đóng context/page và driver/session |
| Account | User ID, tenant ID, test namespace | Disable hoặc xóa account test thuộc run |
| Database data | Primary key, tenant/schema, run tag | Delete theo ID hoặc rollback transaction |
| File/directory | Đường dẫn dưới temp root riêng | Xóa thư mục gốc do run sở hữu |
| Queue/cache | Topic, message key, cache prefix | Purge namespace riêng hoặc xóa key theo run |
| Object storage | Bucket/prefix/object ID | Xóa object trong prefix riêng, sau khi giữ evidence cần thiết |
| Secret/token | Secret ID, lease, expiry | Revoke hoặc để lease hết hạn theo chính sách |

Inventory cần được cập nhật ngay sau khi tạo tài nguyên thành công. Nếu tạo resource xong mới ghi ownership và process chết ở giữa, janitor có thể không biết tài nguyên thuộc run nào.

## 4. Thiết kế cleanup idempotent và an toàn

Cleanup idempotent nghĩa là có thể gọi nhiều lần mà kết quả cuối vẫn là tài nguyên đã được thu hồi hoặc ở trạng thái an toàn. Điều này quan trọng vì teardown có thể được gọi bởi hook test, job cleanup và janitor cùng lúc.

Nguyên tắc:

1. Xác định đúng tài nguyên bằng ID hoặc ownership tag.
2. Kiểm tra tài nguyên còn tồn tại hay đã được thu hồi.
3. Thực hiện hành động thu hồi phù hợp.
4. Xác minh trạng thái cuối nếu API hỗ trợ.
5. Ghi kết quả cleanup và lỗi có thể điều tra.
6. Nếu tài nguyên đã mất, xem đó là hoàn tất thay vì tạo lỗi mới.

Ví dụ, xóa một tệp có thể coi `ENOENT` là trạng thái đã sạch; xóa account có thể coi HTTP 404 là đã không còn; dừng container đã stopped không cần làm job fail. Nhưng lỗi quyền truy cập, timeout hoặc resource ID không hợp lệ cần được ghi lại vì có thể khiến tài nguyên còn tồn tại.

Không dùng lệnh cleanup toàn cục như xóa tất cả container, tất cả volume hoặc toàn bộ dữ liệu trong staging. Chỉ thu hồi những tài nguyên mà run hiện tại sở hữu.

## 5. Vòng đời cleanup tổng quát

```mermaid
flowchart TD
    A[Khởi tạo run và resource registry] --> B[Tạo tài nguyên có ownership tag]
    B --> C[Chạy test và thu thập kết quả]
    C --> D[Lưu report và artifact cần giữ]
    D --> E[Cleanup theo dependency order]
    E --> F{Thu hồi đầy đủ?}
    F -->|Có| G[Ghi cleanup success]
    F -->|Không| H[Ghi cleanup failure và resource ID]
    H --> I[Retry có giới hạn hoặc chuyển janitor]
    I --> J[Kiểm tra resource còn tồn tại]
    J -->|Đã sạch| G
    J -->|Còn sót| K[Escalate theo ownership và TTL]
```

Thứ tự thu hồi thường ngược với thứ tự tạo. Ví dụ, dừng test worker trước, đóng browser và client, dừng service phụ thuộc, rồi mới xóa network/volume và dữ liệu nền. Không xóa database hoặc queue khi process test vẫn có thể ghi vào đó.

## 6. Cleanup trong test lifecycle

Đặt cleanup trong hook hoặc cấu trúc `try/finally` của framework để được gọi khi assertion thất bại. Tránh chỉ đặt cleanup ở cuối test sau các assertion, vì khi assertion ném exception thì các dòng phía sau không chạy.

### TypeScript/Node.js với `try/finally`

```ts
const account = await createTestAccount({ runId, testId });
let browser: Browser | undefined;

try {
  browser = await launchBrowser();
  await runScenario(browser, account);
} finally {
  await browser?.close().catch((error) => {
    logger.error({ error, runId, testId }, 'Browser cleanup failed');
  });

  await deleteTestAccount(account.id).catch((error) => {
    logger.error({ error, accountId: account.id, runId }, 'Account cleanup failed');
  });
}
```

Ví dụ minh họa cần điều chỉnh theo chính sách lỗi của dự án. Nếu cleanup thất bại, không nên âm thầm bỏ qua hoàn toàn: ghi log có ID, đánh dấu cleanup incomplete và chuyển tài nguyên còn sót cho janitor. Có thể giữ lỗi test gốc làm lỗi chính và gắn cleanup error như lỗi phụ để không che nguyên nhân thất bại ban đầu.

### JUnit 5 với `@AfterEach`

```java
class ProfileApiTest {
    private TestAccount account;

    @BeforeEach
    void setUp() {
        account = accountClient.createTemporaryAccount();
    }

    @AfterEach
    void tearDown() {
        if (account != null) {
            accountClient.deleteIfExists(account.id());
        }
    }
}
```

`deleteIfExists` là helper minh họa cần được triển khai với semantics idempotent. Với JUnit 5, `@AfterEach` chạy sau mỗi test lifecycle bình thường kể cả khi test thất bại bằng exception, nhưng không thể bảo đảm chạy khi JVM bị kill cứng, máy mất điện hoặc runner bị terminate cưỡng bức. Vì vậy vẫn cần cơ chế TTL và janitor.

## 7. Dọn container và network

Container thường được dùng để chạy database, message broker, mock server hoặc ứng dụng phụ thuộc. Nên để test framework hoặc container library quản lý vòng đời nếu có thể.

### Testcontainers

Với Testcontainers Java, dùng lifecycle annotation hoặc try-with-resources để container được dừng khi phạm vi test kết thúc:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class RepositoryIntegrationTest {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void storesAndReadsARecord() {
        // Kết nối tới container và thực hiện kiểm thử.
    }
}
```

Ví dụ dùng container tĩnh ở phạm vi class; nó được chia sẻ giữa các test trong class và có thể tiết kiệm startup time. Nếu test cần database sạch cho từng test, hãy rollback transaction, tạo schema riêng hoặc dùng container theo test tùy chi phí và yêu cầu isolation. Không chia sẻ một container đồng nghĩa với việc được phép chia sẻ dữ liệu thay đổi.

Với container tạo thủ công, giữ container handle/ID và gọi stop/close trong teardown. Gắn label `run_id`, `owner` và `expires_at` nếu môi trường cho phép. Thu hồi network và volume chỉ khi chắc chắn chúng thuộc run đó và không còn container nào dùng.

### Docker Compose

Nếu test dùng một Compose project riêng, đặt project name duy nhất theo run ID. Sau khi test hoàn tất, dùng đúng project name đó để dừng và xóa các service thuộc dự án test. Cẩn thận với tùy chọn xóa volume: chỉ dùng khi volume được tạo riêng cho run và không chứa dữ liệu cần giữ.

```bash
docker compose -p "qa-run-4821" down --remove-orphans
```

Lệnh ví dụ không xóa volume. Chỉ thêm `--volumes` khi đã xác minh volume là ephemeral và thuộc đúng project. Tránh `docker system prune`, `docker rm -f $(docker ps -aq)` hoặc xóa toàn bộ volume trên runner dùng chung vì có thể ảnh hưởng job khác.

### Kiểm tra container còn sót

Sau cleanup, truy vấn theo label hoặc project name để xác nhận không còn container thuộc run. Ghi ID container, trạng thái và lý do nếu vẫn còn. Nếu container không thể stop do daemon mất kết nối, ghi nhận để janitor kiểm tra sau; không giả định lệnh đã gửi đồng nghĩa tài nguyên đã bị xóa.

## 8. Dừng process và process tree

Test có thể khởi chạy web server, mock server, browser driver, compiler hoặc script phụ. Chỉ dừng process cha có thể để lại child process chạy nền.

Một chiến lược dừng an toàn:

1. Ghi PID, process group/job ID, command và run ownership ngay khi spawn.
2. Yêu cầu dừng graceful bằng signal hoặc API shutdown.
3. Chờ một khoảng timeout ngắn có giới hạn.
4. Nếu process còn sống, dừng cả process tree thuộc job đó.
5. Xác minh process đã kết thúc và port/tài nguyên đã được giải phóng.
6. Ghi lại PID và exit status để điều tra nếu cleanup thất bại.

Trên Unix, có thể khởi chạy process trong process group riêng rồi gửi SIGTERM cho group; nếu quá thời hạn mới gửi SIGKILL. Trên Windows, cần quản lý process tree/job object hoặc cơ chế tương đương của runner. Không chỉ lưu PID rồi kill muộn mà không xác minh identity, vì PID có thể được tái sử dụng cho process khác.

### Ví dụ Node.js quản lý child process

```ts
import { spawn } from 'node:child_process';

const child = spawn('npm', ['run', 'test-server'], {
  stdio: 'inherit',
  detached: process.platform !== 'win32',
});

async function stopChild(): Promise<void> {
  if (child.exitCode !== null || child.signalCode !== null) return;

  if (process.platform !== 'win32' && child.pid) {
    process.kill(-child.pid, 'SIGTERM');
  } else {
    child.kill('SIGTERM');
  }

  const exited = await new Promise<boolean>((resolve) => {
    const timer = setTimeout(() => resolve(false), 5000);
    child.once('exit', () => {
      clearTimeout(timer);
      resolve(true);
    });
  });

  if (!exited && child.exitCode === null && child.signalCode === null) {
    if (process.platform !== 'win32' && child.pid) {
      process.kill(-child.pid, 'SIGKILL');
    } else {
      child.kill('SIGKILL');
    }
  }
}
```

Đây là ví dụ minh họa cho process group trên Unix và process trực tiếp trên Windows; cách xử lý process tree trên Windows cần được bổ sung bằng Job Object hoặc công cụ quản lý process tree phù hợp. Trong code production, cần xử lý `ESRCH`, `EPERM`, event `error` và race giữa `exit` với signal. Thuộc tính `child.killed` chỉ cho biết Node đã gửi signal thành công, không chứng minh process đã thoát; vì vậy ví dụ chờ event `exit` và kiểm tra `exitCode`/`signalCode` trước khi kết luận.

## 9. Dọn browser, driver và session

Browser automation có thể để lại browser process, driver service, context, page, download hoặc profile directory. Dọn đúng thứ tự:

- Lưu trace, screenshot, video và report cần thiết trước khi đóng session.
- Đóng page hoặc browser context nếu API yêu cầu quản lý riêng.
- Gọi `quit()`/`close()` trên driver hoặc browser để kết thúc session.
- Dừng driver service hoặc remote session nếu runner tự quản lý.
- Xóa profile và download directory thuộc test sau khi artifact cần giữ đã được sao chép.
- Xác minh process/browser session không còn hoạt động.

Với Selenium, `driver.quit()` kết thúc session và đóng các cửa sổ liên quan; `driver.close()` chỉ đóng cửa sổ hiện tại. Nếu muốn giải phóng toàn bộ browser session, thường cần `quit()` trong `finally`. Với Playwright, đóng context và browser theo phạm vi tạo; không đóng browser dùng chung của worker từ teardown của một test khác.

Không chia sẻ cookie, local storage hoặc browser profile có thể thay đổi giữa các test song song. Nếu tái sử dụng browser process để tiết kiệm thời gian, mỗi test vẫn nên có context riêng khi yêu cầu isolation.

## 10. Dọn tài khoản và session thử nghiệm

Tài khoản test là dữ liệu có thể tồn tại ngoài vòng đời job. Mỗi test nên tạo account riêng hoặc dùng namespace riêng, thay vì dùng chung một tài khoản có thể bị test khác đổi mật khẩu, role, trạng thái hoặc session.

Khi tạo account:

- Dùng dữ liệu giả lập và email/domain dành riêng cho test.
- Lưu user ID, tenant ID, run ID và test execution ID.
- Gắn metadata hoặc tag nếu hệ thống hỗ trợ.
- Cấp quyền tối thiểu cần cho kịch bản.
- Đặt expiry hoặc TTL nếu tài khoản được tạo qua API hỗ trợ.
- Ghi nhận token/secret trong secret store của runner, không ghi vào log.

Khi cleanup:

1. Thu hồi token, API key hoặc session nếu có thể.
2. Disable account trước nếu cần bảo đảm không còn đăng nhập trong lúc xóa dữ liệu.
3. Xóa dữ liệu con hoặc quan hệ phụ thuộc theo thứ tự phù hợp.
4. Xóa account/tenant test bằng ID cụ thể.
5. Xác minh account không còn hoạt động hoặc đã bị xóa.
6. Ghi kết quả và chuyển resource còn sót cho janitor.

Không xóa tài khoản dùng chung của QA, staging admin hoặc tài khoản thuộc người thật. Nếu phải dùng một account cố định, coi đó là tài nguyên shared có owner riêng; reset trạng thái theo quy trình có kiểm soát và không để nhiều test cùng sửa đồng thời.

## 11. Dọn database và fixture data

Dữ liệu tạm có thể nằm trong nhiều bảng hoặc liên kết khóa ngoại. Xóa theo một câu lệnh rộng có thể xóa nhầm dữ liệu của test khác.

Các chiến lược thường dùng:

- **Transaction rollback:** phù hợp khi mọi thao tác nằm trong cùng transaction và không cần commit để thành phần khác quan sát.
- **Per-test schema/database:** cô lập mạnh, thuận tiện thu hồi cả namespace.
- **Per-run tenant hoặc prefix:** phù hợp khi nhiều job dùng chung database nhưng có ownership tag.
- **Delete theo primary key:** xóa đúng record do test tạo và các dữ liệu con đã biết.
- **Fixture snapshot/restore:** hữu ích cho bộ dữ liệu nền bất biến, nhưng cần bảo đảm không ghi đè thay đổi của job khác.

Ví dụ xóa theo run ID:

```sql
BEGIN;

DELETE FROM test_order_items
WHERE order_id IN (
  SELECT id FROM test_orders WHERE test_run_id = :run_id
);

DELETE FROM test_orders
WHERE test_run_id = :run_id;

DELETE FROM test_accounts
WHERE test_run_id = :run_id;

COMMIT;
```

Tên bảng và quan hệ chỉ minh họa. Cần xóa theo thứ tự khóa ngoại, dùng transaction nếu database hỗ trợ và xác minh `test_run_id` không thể trỏ vào dữ liệu ngoài test. Với dữ liệu shared, không xóa theo email prefix hoặc tên gần đúng nếu có thể dùng primary key và ownership tag.

`TRUNCATE` toàn bảng hoặc reset database chỉ phù hợp trong database/schema riêng được cấp cho run hiện tại. Trên shared staging, hành động đó có thể phá hủy dữ liệu của người khác.

## 12. Dọn file, thư mục và artifact tạm

Tạo một thư mục gốc riêng cho mỗi run hoặc test execution, ví dụ:

```text
artifacts/
  run-4821/
    worker-0/
      downloads/
      browser-profile/
      temp/
    worker-1/
      downloads/
      temp/
```

Mỗi worker chỉ xóa thư mục của mình. Trước khi xóa, chuẩn hóa đường dẫn và xác minh nó nằm dưới temp root đã được cấp cho run. Không ghép đường dẫn từ dữ liệu người dùng hoặc test input rồi xóa mà không kiểm tra traversal (`..`) và symlink.

Phân biệt file tạm với artifact cần giữ:

- Tệp tải xuống phục vụ assertion có thể xóa sau khi kiểm tra.
- Screenshot, trace, video và log của failure cần được upload trước cleanup.
- Profile browser chứa cookie/token cần xóa an toàn sau khi session kết thúc.
- File database dump có thể chứa dữ liệu nhạy cảm; không giữ lâu hơn chính sách.
- Report tổng hợp và metadata run nên được lưu ở artifact store có retention rõ.

Không xóa toàn bộ thư mục workspace nếu runner hoặc job khác dùng chung. Xóa đúng temp root có ownership của run hiện tại.

## 13. Dọn queue, cache và object storage

Tài nguyên ngoài database cũng cần ownership:

- Tạo queue/topic hoặc routing key có prefix run ID khi hệ thống hỗ trợ.
- Gắn correlation ID hoặc test execution ID vào message để truy vết.
- Chỉ purge queue riêng của test; không purge queue shared đang chứa message của hệ thống khác.
- Đặt TTL cho cache key tạm và dùng prefix theo run/test.
- Xóa object trong bucket prefix riêng, không xóa bucket dùng chung.
- Thu hồi signed URL hoặc credential nếu có API hỗ trợ; nếu không, để expiry ngắn theo chính sách.

Với message đã được consumer nhận nhưng xử lý bất đồng bộ, cleanup cần chờ trạng thái hoàn tất hoặc hủy tác vụ theo hợp đồng. Xóa queue quá sớm có thể làm test pass giả vì message chưa được xử lý; xóa cache trước khi assertion hoàn tất có thể làm thay đổi hành vi đang kiểm tra.

## 14. Xử lý cleanup khi test fail, timeout hoặc bị hủy

Test có thể kết thúc theo nhiều cách:

| Tình huống | Hành động cần làm |
|---|---|
| Test pass | Thu hồi tài nguyên, giữ report cần thiết |
| Assertion fail | Lưu evidence trước, sau đó cleanup trong finally/teardown |
| Setup fail giữa chừng | Thu hồi các tài nguyên đã tạo một phần |
| Timeout test | Hủy tác vụ nền, dừng process và cleanup theo timeout riêng |
| Người dùng hủy job | Nhận tín hiệu cancel, dừng child process và chạy job-level cleanup nếu còn thời gian |
| Runner mất kết nối hoặc bị kill cứng | Dựa vào TTL, label và janitor để thu hồi sau |
| Cleanup lỗi | Ghi resource ID, error, owner và retry có giới hạn |

Cleanup có ngân sách thời gian riêng. Nếu teardown treo vô hạn, job có thể giữ runner mãi. Đặt timeout cho từng nhóm cleanup và giới hạn retry; sau đó ghi trạng thái incomplete để janitor xử lý. Không để cleanup vô hạn che khuất kết quả test gốc.

Với CI, dùng bước luôn chạy dù test step fail, ví dụ `if: always()` trong GitHub Actions hoặc `post`/`always` phù hợp trong nền tảng khác. Tuy nhiên, `always()` không bảo đảm chạy sau khi runner bị mất hoặc job bị terminate ở cấp hạ tầng; TTL janitor vẫn cần thiết.

## 15. Ví dụ cleanup trong GitHub Actions

```yaml
jobs:
  integration:
    runs-on: ubuntu-latest
    env:
      TEST_RUN_ID: ${{ github.run_id }}-${{ github.run_attempt }}

    steps:
      - uses: actions/checkout@v4
      - name: Start test services
        run: docker compose -p "qa-${TEST_RUN_ID}" up -d
      - name: Run tests
        run: npm test
      - name: Upload failure evidence
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: test-evidence-${{ env.TEST_RUN_ID }}
          path: artifacts/
          if-no-files-found: warn
      - name: Stop owned services
        if: ${{ always() }}
        run: docker compose -p "qa-${TEST_RUN_ID}" down --remove-orphans
```

Project name duy nhất giúp Compose giới hạn phạm vi resource. Bước upload artifact chạy trước cleanup để giữ bằng chứng. Nếu service ghi artifact trực tiếp ra nơi khác, điều chỉnh đường dẫn và retention theo dự án. Không thêm `--volumes` nếu chưa xác nhận volume chỉ chứa dữ liệu ephemeral của job.

## 16. TTL và janitor cho tài nguyên mồ côi

Không có hook nào bảo đảm chạy trong mọi tình huống. Một janitor định kỳ là lớp bảo vệ thứ hai để tìm và thu hồi tài nguyên đã hết hạn.

Janitor nên:

1. Tìm resource có `owner`, `run_id` và `expires_at`.
2. Bỏ qua resource còn lease hợp lệ hoặc thuộc run đang hoạt động.
3. Xác minh owner/namespace trước khi thu hồi.
4. Thu hồi theo loại resource và dependency order.
5. Ghi audit record trước/sau, kết quả và lý do.
6. Retry lỗi tạm thời với giới hạn và backoff.
7. Đưa resource không thể xác minh ownership vào hàng chờ review, không tự xóa.

TTL phải dài hơn thời gian test tối đa và thời gian điều tra cần thiết, nhưng đủ ngắn để tài nguyên mồ côi không tồn tại vô hạn. Với account hoặc object chứa dữ liệu nhạy cảm, TTL và retention cần theo chính sách bảo mật.

Không xóa chỉ dựa trên tuổi resource. Một job chạy dài có thể vượt TTL dự kiến; dùng lease/heartbeat hoặc trạng thái run để xác định còn hoạt động. Nếu không có heartbeat, TTL nên có khoảng an toàn và janitor cần kiểm tra trạng thái pipeline trước khi xóa.

## 17. Bảo mật trong cleanup và dữ liệu test

Cleanup liên quan trực tiếp đến bảo vệ dữ liệu:

- Dùng tài khoản và dữ liệu giả lập; tránh sao chép dữ liệu production vào test nếu không có kiểm soát.
- Lưu secret trong secret manager hoặc CI secret store; không ghi vào log, tên container hoặc command line nếu có thể bị lộ.
- Thu hồi token/session khi test kết thúc hoặc khi account bị disable.
- Giới hạn quyền của account test theo nguyên tắc least privilege.
- Làm sạch screenshot, HAR, trace và database dump trước khi upload.
- Đặt retention cho artifact và xóa dữ liệu khi hết mục đích sử dụng.
- Mã hóa nơi lưu trữ và giới hạn quyền truy cập artifact.
- Ghi audit cho thao tác xóa hoặc revoke trên shared environment.

Không dùng cleanup để xóa dấu vết cần thiết cho điều tra. Giữ report và evidence đã được làm sạch theo retention; xóa credential, session và dữ liệu tạm theo thời hạn. Nếu cần giữ bản sao dữ liệu để phân tích, dùng dữ liệu đã giả danh hoặc loại bỏ trường nhạy cảm.

## 18. Xử lý lỗi cleanup và không che lỗi gốc

Một test có thể fail do assertion, rồi cleanup cũng fail do API xóa account timeout. Nếu hệ thống chỉ ghi lỗi cleanup, nguyên nhân test ban đầu sẽ mất; nếu bỏ qua cleanup error, tài nguyên mồ côi sẽ không được phát hiện.

Nên ghi riêng:

- `test_status` và lỗi gốc.
- `cleanup_status`: success, partial hoặc failed.
- Danh sách resource ID chưa thu hồi.
- Error type/message và thời điểm cleanup.
- Retry count và kết quả retry.
- Owner hoặc janitor queue nhận xử lý tiếp.

Ví dụ record:

```json
{
  "run_id": "ci-4821",
  "test_id": "profile.create",
  "test_status": "fail",
  "cleanup_status": "partial",
  "orphaned_resources": [
    {"type": "account", "id": "test-user-91"},
    {"type": "container", "id": "container-id-abc"}
  ],
  "cleanup_error": "Account deletion timed out",
  "janitor_action_required": true
}
```

Ví dụ này minh họa cấu trúc metadata, không phải dữ liệu thật. Báo cáo test vẫn giữ failure gốc; cleanup incomplete được hiển thị như vấn đề vận hành riêng để có thể xử lý tiếp.

## 19. Tránh race giữa cleanup và test song song

Cleanup có thể làm test khác thất bại nếu tài nguyên bị chia sẻ. Một worker xóa account, database schema hoặc queue trong khi worker khác vẫn đang dùng. Vì vậy:

- Không dùng chung account có thể thay đổi giữa test chạy song song.
- Namespace dữ liệu theo run/worker/test.
- Chỉ cleanup sau khi mọi consumer thuộc resource đã dừng.
- Dùng lease/reference count nếu nhiều test thật sự chia sẻ tài nguyên.
- Không để janitor xóa resource có heartbeat hoặc lease còn hiệu lực.
- Khi dùng shared container, chỉ xóa data namespace của test; không stop container từ teardown per-test.
- Đặt resource ownership và dependency graph rõ ràng.

Nếu cần resource dùng chung per-worker, worker sở hữu việc tạo và thu hồi. Test con chỉ tạo/xóa dữ liệu của mình. Nếu cần resource per-run, job sở hữu lifecycle và chỉ cleanup sau khi tất cả worker đã kết thúc.

## 20. Thứ tự cleanup theo dependency

Thứ tự cần dựa trên quan hệ phụ thuộc. Ví dụ một browser test gọi API trên app server, app server ghi database và gửi message tới queue:

1. Dừng test và chờ request/tác vụ đang chạy kết thúc hoặc được hủy.
2. Lưu trace, screenshot, report và log cần thiết.
3. Đóng browser context/page và browser session.
4. Dừng process app server hoặc mock server do run sở hữu.
5. Chờ consumer/worker kết thúc và xử lý message theo chính sách.
6. Thu hồi account, session và fixture data.
7. Dừng container database/queue thuộc run.
8. Xóa network, volume và thư mục tạm thuộc run.
9. Revoke secret/token còn hiệu lực và ghi trạng thái cuối.

Thứ tự thực tế có thể khác. Ví dụ, account cần tồn tại để kiểm tra audit record sau khi browser đóng; khi đó xóa account sau bước xác minh audit. Viết dependency graph theo test scenario thay vì sao chép một thứ tự chung không phù hợp.

## 21. Checklist review cleanup code

- [ ] Mỗi tài nguyên có owner và resource ID ổn định.
- [ ] Phạm vi per-test/per-worker/per-run/shared được xác định.
- [ ] Tài nguyên được đăng ký ngay sau khi tạo thành công.
- [ ] Cleanup nằm trong `finally`, teardown hoặc job-level always step.
- [ ] Cleanup idempotent và xử lý resource đã biến mất.
- [ ] Không dùng lệnh xóa toàn cục trên runner hoặc staging dùng chung.
- [ ] Process tree, browser session và container được dừng đúng phạm vi.
- [ ] Account, token, session và dữ liệu con được thu hồi theo ownership.
- [ ] File tạm được giới hạn trong temp root riêng; artifact cần giữ đã upload trước.
- [ ] Cleanup có timeout và retry giới hạn.
- [ ] Cleanup error không che lỗi test gốc và resource còn sót được ghi lại.
- [ ] Có TTL/lease và janitor cho trường hợp hook không chạy.
- [ ] Janitor kiểm tra ownership và run activity trước khi xóa.
- [ ] Cleanup không race với worker hoặc test khác.
- [ ] Log/audit không chứa secret hoặc dữ liệu nhạy cảm ngoài mục đích.

## 22. Ví dụ checklist vận hành sau một test run

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Browser/driver | Không còn session hoặc process thuộc run |
| Child process | Process group/job kết thúc, port được giải phóng |
| Container/network | Không còn resource mang label/project của run |
| Account/session | Account tạm bị xóa/disable, token được revoke hoặc hết hạn |
| Database | Không còn fixture record thuộc run ngoài dữ liệu cần giữ |
| Queue/cache | Namespace riêng được purge hoặc hết TTL |
| File tạm | Temp root được xóa; report/evidence cần giữ đã upload |
| Object storage | Prefix test được thu hồi theo retention |
| Cleanup report | Từng resource có trạng thái success/failed và ID |
| Janitor | Resource mồ côi được phát hiện và xử lý theo ownership |

Không phải mọi run đều tạo tất cả loại resource. Checklist chỉ áp dụng cho tài nguyên thực tế được khai báo trong inventory.

Dọn container, tiến trình, tài khoản và dữ liệu tạm sau test giúp giữ môi trường sạch, giảm flaky test và tránh tích tụ tài nguyên hoặc dữ liệu nhạy cảm. Khi ownership được gắn từ lúc tạo, cleanup chạy an toàn và idempotent, artifact được lưu trước khi xóa, còn TTL janitor xử lý trường hợp bất thường, test suite có thể chạy lặp lại và song song mà không để lại trạng thái ngoài dự kiến.
