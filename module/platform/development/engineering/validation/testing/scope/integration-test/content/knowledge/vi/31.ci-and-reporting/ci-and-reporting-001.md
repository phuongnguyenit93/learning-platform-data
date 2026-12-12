# Chạy integration test theo thay đổi, nhánh, lịch hoặc yêu cầu

## 1. Vấn đề: integration test cần chạy đúng lúc, đủ sâu và có bằng chứng

Một dịch vụ Spring Boot có HTTP API, PostgreSQL, Redis và Kafka thường sở hữu nhiều lớp kiểm thử:

~~~text
Unit tests                 < 1 phút trong CI lý tưởng
Spring slice tests         vài phút
Integration tests nhanh    DB thật / web context / HTTP stub
Integration tests hạ tầng  Kafka + PostgreSQL + Redis Testcontainers
End-to-end hoặc resilience nhiều services, lỗi mạng, restart
~~~

Các số là ví dụ để hình dung cấp độ, không phải cam kết thời gian của mọi dự án. Chạy toàn bộ integration tests trên từng thay đổi nhỏ có thể tốn runner, kéo dài thời gian phản hồi Pull Request (PR). Ngược lại, chỉ chạy một vài unit tests cho mọi PR có thể để lọt lỗi migration, API-to-DB transaction, Kafka consumer, cache invalidation và authentication.

Giải pháp không đơn giản là “chạy ít test trên PR, chạy nhiều test ban đêm”. Cần thiết kế **chính sách kích hoạt và lựa chọn kiểm thử** theo bốn tín hiệu:

1. **Thay đổi**: file/module/contract nào bị sửa, rủi ro gì và test nào chịu tác động?
2. **Nhánh/sự kiện**: PR, push vào nhánh bảo vệ, release/hotfix hoặc tag có ý nghĩa gì?
3. **Lịch**: khi nào chạy full suite, kiểm thử tốn tài nguyên, compatibility và chống regression chậm?
4. **Theo yêu cầu**: ai có quyền chạy lại hoặc chọn scope khi cần điều tra, triển khai hoặc xác minh hotfix?

Bài này thuộc chương **CI và báo cáo** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, nhằm học thiết kế integration tests để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Các ví dụ xoay quanh JUnit, Spring TestContext, Testcontainers, fixture, transaction, isolation và kiểm soát pipeline ổn định trong CI.

**Kết quả mong đợi:** sau bài học, bạn có thể xây ma trận trigger → test scope, cấu hình pipeline mẫu, phân loại các test theo chi phí/rủi ro, nhận diện đường bỏ sót test do path filters/impact analysis, cấu hình JUnit XML và build gates, lưu bằng chứng khi fail, và xây phương án CI cho PR, main, nightly cùng manual rerun có truy vết.

## 2. Khái niệm: trigger, selection, execution và gate là bốn lớp khác nhau

Một thiết kế CI cần phân biệt:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Event/trigger** | Pipeline bắt đầu do sự kiện nào? | PR opened/synchronize, push main, cron, workflow_dispatch |
| **Selection** | Sau khi bắt đầu, test subset nào chạy? | unit + DB integration, hoặc full suite |
| **Execution** | Những tests được chạy bằng cách nào? | Maven Failsafe, Gradle Test, Docker/Testcontainers |
| **Gate/report** | Kết quả nào chặn merge/release và có evidence gì? | Required check, JUnit XML, container logs |

Phản mẫu thường gặp: dùng `paths:` của hệ thống CI để **không chạy workflow** khi chỉ đổi một số tệp, trong khi nhánh bảo vệ lại yêu cầu chính check đó. Một số hệ thống, bao gồm GitHub Actions, có thể để required check ở trạng thái pending nếu workflow bị skip bởi event/path filter. Cần thiết kế một **gate luôn có kết quả** hoặc chỉnh policy yêu cầu kiểm tra tương ứng, chứ không chỉ đổi câu lệnh Maven.

### 2.1. Ba mức khái niệm của “skip”

- **Không trigger:** workflow chưa chạy; có thể không có report/check kết thúc.
- **Trigger nhưng không chọn test:** pipeline có thể ra SUCCESS mặc dù chạy 0 integration tests; phải có selection evidence và policy cho phép bỏ qua.
- **Test được chọn nhưng bị JUnit disabled/skipped:** XML báo skipped; cần đánh giá tại sao và mức skip có vượt ngưỡng không.

Ba tình huống này ảnh hưởng gate khác nhau. Báo cáo “build xanh” không tự chứng minh đã chạy đúng integration tests.

### 2.2. Chọn “đúng” dựa trên rủi ro, không chỉ rẻ

Mục tiêu không phải giảm số tests xuống tối thiểu mà là **tối ưu tín hiệu regression/chi phí chờ**. Một thay đổi ở Kafka schema, Flyway migration hoặc Spring Security có thể nằm ở một file nhưng tác động nhiều luồng. Ngược lại, đổi README có thể không cần khởi động PostgreSQL Testcontainer, nếu chính sách đã cho phép skip và gate vẫn ghi rõ quyết định.

### 2.3. Bài test integration định nghĩa ở ranh giới thực

Ví dụ `OrderCreationIT` không nên được coi là unit test chỉ vì nó chạy nhanh. Nếu nó khởi động Spring context, gửi HTTP qua MockMvc/RANDOM_PORT và ghi PostgreSQL thật thì nó là integration test theo scope. Gắn tag, tên class và runner dựa trên **boundary được kiểm**, không dựa hoàn toàn vào thời lượng.

## 3. Bốn loại trigger và mục đích của chúng

| Trigger | Đối tượng | Scope mặc định gợi ý | Tiêu chí gate |
| --- | --- | --- | --- |
| PR/merge request | Thay đổi trước khi hợp nhất | Unit + kiểm thử tích hợp bị tác động; baseline smoke quan trọng | Required check trước merge |
| Push protected main | Code sau hợp nhất | Integration rộng hơn, migrations/contracts, cross-module | Alert/revert/release decision |
| Schedule nightly/weekly | Drift, lỗi chỉ xuất hiện khi chạy lâu/đủ matrix | Full integration, concurrency, recovery, platform matrix | Theo dõi đỏ/flaky và owner triage |
| Manual dispatch | Hotfix, điều tra lỗi, rehearsal, xác minh compatibility | Scope được chọn có kiểm soát; không làm yếu required gate | Lưu actor, ref, parameters và artifact |

Một bài test có thể xuất hiện trong nhiều lanes; ví dụ `OrderRepositoryIT` chạy trên PR khi thay persistence và chạy mỗi nightly kể cả không có commit mới. Không nên đặt mỗi test chỉ trong một lane rồi tạo vùng không được bảo vệ.

### 3.1. Trigger theo PR

PR cần phản hồi đủ nhanh để người viết code chỉnh sửa. Nó thường chạy:

- Unit tests mọi thay đổi code.
- Fast integration tests phục vụ contract cơ bản.
- Tests liên quan module/đường thay đổi, gồm transitive dependencies.
- Một baseline smoke suite kiểm Spring context, database migration và đường HTTP chính.
- Security/schema/broker tests khi paths hay dependency rules báo tác động.

Nếu impact detection không rõ hoặc rơi vào fail-open case, **chọn scope rộng hơn**, không tự động skip tất cả.

### 3.2. Push vào main sau merge

Push vào nhánh bảo vệ thường chạy bộ integration rộng hơn PR để phát hiện lỗi do kết hợp nhiều commits đã merge, cache version, migrations thực, config cùng dependency. Đây có thể là gate phát hành hoặc tín hiệu vận hành buộc triage; nếu tổ chức yêu cầu merge queue thì cần cân nhắc event tương ứng, không giả định PR tests đã kiểm chính merge commit.

### 3.3. Schedule

Scheduled run lấp khoảng trống do PR scope hạn chế: chạy toàn bộ tests, phiên bản cơ sở dữ liệu khác, test race/retry dài, compatibility hoặc hạ tầng. Cron có thể bị trễ so với giờ dự kiến vì hệ thống CI tải cao, nên pipeline phải xử lý overlapping runs, missed schedule và ownership của kết quả. Nightly fail không nên bị bỏ qua vì “PR vẫn xanh”.

### 3.4. Chạy theo yêu cầu

Manual run dùng khi cần xác minh hotfix trên một commit cụ thể hoặc tái hiện một lỗi. Input scope cần validate (ví dụ `affected`, `full`, `recovery`), permissions/branch/ref và nguy cơ chạy script trên code từ nguồn không tin cậy. Manual run phải ghi ref SHA, actor, scope và artifacts; không thay merge gate bắt buộc.

## 4. Thiết kế ma trận test lanes trước khi viết YAML CI

Giả sử một hệ thống có các test groups:

| Lane | Tag/loại gợi ý | Dependencies | Mục tiêu |
| --- | --- | --- | --- |
| `unit` | JUnit unit | Không Docker | Logic thuần, mapping, validation |
| `context-smoke` | Spring context/MockMvc cơ bản | DB test nếu cần | Startup, filter, route, wiring |
| `db-it` | Repository/JPA/transaction/Flyway | PostgreSQL Testcontainer | SQL, migration, locking |
| `http-it` | Full MVC/WebFlux + DB + HTTP stub | PostgreSQL + stub | Request-to-effect |
| `messaging-it` | Kafka/Rabbit listener/outbox | Broker + PostgreSQL | Event delivery + committed outcome |
| `cache-it` | Redis + PostgreSQL | Redis + DB | Invalidation/convergence |
| `security-it` | AuthN/AuthZ context | API + DB/IdP stub | No cross-tenant effect |
| `recovery-it` | Crash/retry/idempotency | Multi-container | Duplicates, failures, leases |
| `full-it` | Toàn bộ integration tests | Tất cả needed infra | Regression diện rộng |

Lanes là **cách tổ chức chạy**, không nhất thiết một tag một class. Một test có thể thuộc nhiều risk categories; cần bộ selector rõ thay vì tag set tự phát dẫn đến tests lọt khỏi mọi suite.

### 4.1. Định nghĩa baseline không thể bỏ qua

Một project nên có một tập integration smoke nhỏ nhưng thực sự xuyên ranh giới, ví dụ:

- Spring Boot application context khởi động cùng migrations và profiles test.
- HTTP API thành công → PostgreSQL row COMMIT.
- HTTP invalid request/authorization denied không sinh side effect.
- Một outbox record được broker/consumer xử lý và DB state đổi.
- Redis cache read hoặc invalidation nếu đó là khả năng cốt lõi.

Không cần mọi PR luôn chạy toàn Kafka+Redis nếu rất đắt, nhưng nếu broker là critical architecture và thay đổi có thể ảnh hưởng Kafka runtime, baseline/trigger rules phải cân đối.

### 4.2. Tên test và tag là hai trục khác nhau

Tên `*IT.java` có thể được Maven Failsafe discover; `@Tag("messaging")` giúp chọn. JUnit `@Tag` không tự làm Maven chạy nếu class không thuộc includes của plugin hoặc test engine không được cấu hình. Cần kiểm **test discovery** bằng build log và XML report, không giả định annotation là đủ.

### 4.3. Không nhầm size test và risk

Một test DB nhỏ nhưng bảo vệ unique constraint chống double payment có giá trị cao. Một test Kafka 30 giây có thể kiểm behavior phụ ít rủi ro. Dùng cả mức độ quan trọng của invariant, rủi ro thay đổi và chi phí execution.

## 5. Change-based selection: đường file chỉ là tín hiệu ban đầu

Giả sử PR sửa:

~~~text
src/main/java/.../order/OrderService.java
src/main/java/.../payment/PaymentClient.java
src/main/resources/db/migration/V12__orders_unique_key.sql
src/test/java/.../OrderRepositoryIT.java
pom.xml
config/application-test.yml
~~~

Những files này có khả năng tác động đến các nhóm khác nhau:

| Loại thay đổi | Tests tối thiểu nên xem xét |
| --- | --- |
| Chỉ Markdown/docs | Unit/IT có thể skip theo policy; required gate vẫn báo decision |
| OrderService.java | Order HTTP + DB + messaging flows |
| PaymentClient.java | Payment HTTP stub + order retry/idempotency |
| Flyway/Liquibase migration | DB migration + repositories + impacted APIs |
| Kafka schema/serializer | Producer/consumer contract + messaging IT |
| Redis cache config | Cache IT + API read paths |
| Security config/filter | Security + protected API flows |
| `pom.xml`/`build.gradle`/wrapper | Scope rộng, dependency/build integrity |
| Shared `application.yml`/profile | Context startup + nhiều integration modules |
| CI workflow/scripts | Pipeline self-check, discovery, smoke gate |
| Docker/Testcontainers configuration | Container-based suites và readiness |

**Path → risk** có thể cấu hình, nhưng phải xem cả các phụ thuộc gián tiếp. Sửa `common-auth` tác động nhiều modules dù file không nằm dưới thư mục `order`.

### 5.1. Transitive dependency impact

~~~mermaid
flowchart TB
    A[common-security changed] --> B[order-api]
    A --> C[payment-api]
    A --> D[report-api]
    B --> E[OrderSecurityIT]
    C --> F[PaymentAuthIT]
    D --> G[ReportTenantIT]
~~~

Nếu change detector chỉ match `services/order/**` thì `common-security` đổi có thể skip mọi regression quan trọng. Xây dependency graph (Maven reactor/Gradle projects, source import mapping, service contract dependency) hoặc đưa shared code vào full/broad trigger rule.

### 5.2. Chú ý file bị rename, xóa và merge-base

Một change detector cần biết đúng phạm vi so sánh:

- PR base SHA và head SHA.
- Các paths **added, modified, deleted, renamed**.
- Merge base nếu dùng git diff để tránh missed changes từ target branch.
- Fallback khi checkout shallow không có base commit.
- Force push và thay đổi base branch.
- Generated code/schema từ một file spec (thay spec phải kéo tests consumer).
- Multiple modules trong một repository.

Không dùng riêng `git diff HEAD~1 HEAD` cho PR có nhiều commits: nó có thể bỏ sót changes ở commits trước. Nếu detection thất bại do missing history/API permission, chọn broad/default-safe scope và ghi lý do.

### 5.3. Unknown impact phải có quy tắc

Ví dụ rule:

~~~text
If changed paths unknown         -> FULL or BROAD
If shared config/build changes    -> BROAD
If migration/schema changes       -> DB + API + messaging related
If docs-only and policy allows    -> FAST / SKIP-IT with explicit gate
If tests-only changes             -> run corresponding test suite
Otherwise                         -> affected + baseline smoke
~~~

Đặt selector dạng versioned configuration/logic có test riêng, không để một regular expression chưa được test quyết định chất lượng hàng nghìn PR.

## 6. Risk-based selection không được làm mất test discovery

Một selector có thể trả:

~~~json
{
  "changedPaths": [
    "order/OrderService.java",
    "db/migration/V12__orders_unique_key.sql"
  ],
  "reasonCodes": [
    "ORDER_SERVICE",
    "DATABASE_MIGRATION"
  ],
  "lanes": [
    "unit",
    "context-smoke",
    "db-it",
    "http-it",
    "messaging-it"
  ],
  "fallbackUsed": false
}
~~~

Đây là **selection manifest**: bằng chứng test nào được chọn và vì sao. Nếu selector chọn `db-it` nhưng Maven Failsafe chạy 0 class vì sai include pattern, selection manifest vẫn chưa đủ — phải kiểm con số tests executed.

### 6.1. Quy tắc “fail closed” khi selection không tin cậy

Trong ngữ cảnh chất lượng, *fail closed* nghĩa là nếu không biết ảnh hưởng của change thì **không lặng lẽ skip tests**. Có hai lựa chọn có kiểm soát:

1. Chạy broad/full scope như fallback.
2. Fail selector job rõ ràng, buộc sửa cấu hình.

Không để selector exception bị catch rồi in `lanes=[]` và job success.

### 6.2. Bảo vệ against zero-tests green

Một test engine/build tool đôi khi có thể report SUCCESS khi không discover tests, tùy configuration. Trên lane mà kỳ vọng có integration tests, bắt buộc:

- Failsafe/JUnit XML có ít nhất một test case executed hoặc expected lower bound.
- Không phải mọi test đều disabled/skipped.
- Test artifacts không chỉ có empty XML.
- Đúng plugin/version được gọi, profile/container đã bật.
- Lane scope trong selection manifest khớp với test classes/tags thực.

Nếu một lane được phép không có test do docs-only, cần manifest `skipReason=DOCS_ONLY_APPROVED` và gate rõ ràng; không gọi đó là “0 tests pass”.

### 6.3. Một bài test có thể bị chọn trong nhiều lanes

Một context smoke test có thể chạy trong PR affected và full nightly; đây là chủ ý. Dùng unique report paths theo lane để tránh job này overwrite XML của job khác. Khi tổng hợp, có thể deduplicate test ID hoặc giữ theo run/lane để phân biệt flaky behavior.

## 7. Chạy theo nhánh: event khác ref, merge queue khác PR head

Một pipeline có thể chạy trên:

- `pull_request`: code từ PR head/merge ref trong môi trường CI.
- `push` nhánh `main`: commit được đẩy/merge vào nhánh bảo vệ.
- `merge_group` nếu có merge queue: candidate merge group khác PR head đơn lẻ.
- `push` tag/release: release build, cần verify artifacts và migrations.
- `workflow_dispatch`: manual, có thể chọn branch/tag/commit theo UI/API policy.
- `schedule`: cron thường chạy trên default branch của repository (theo GitHub Actions semantics); nếu cần test release branch định kỳ, cần thiết kế cụ thể.

### 7.1. PR head xanh chưa bảo đảm merge group xanh

Hai PR độc lập có thể cùng sửa config/version và pass riêng, nhưng kết hợp gây lỗi Flyway migration hoặc shared bean wiring. Merge queue chạy trên merge group ref là cách kiểm trạng thái gần merge hơn; nếu required checks trên merge queue, workflow phải subscribe đúng event và return checks cho event đó.

### 7.2. Nhánh main phải có owner xử lý failure

PR gate thường chặn merge; post-merge main run đã có code trên nhánh. Nếu main integration suite fail, cần alert/channel/owner, triage và rollback/revert/hold release policy. Chỉ lưu XML mà không ai xử lý có thể khiến main đỏ kéo dài.

### 7.3. Release/hotfix branch

Đối với branch hotfix, có thể chọn broad smoke + tests của thay đổi + migrations/contracts; full suite trước release theo policy. Không nên để manual parameter `skipAll=true` bypass merge/release protection mà không có authorization/audit.

## 8. Lịch chạy: nightly, weekly và cadence có mục đích

Scheduled suite đặc biệt hữu ích cho các trường hợp:

- Container startup/OS/JDK/DB version compatibility.
- Full integration trên repository lớn vượt PR budget.
- Long-running retry, idempotency và saga recovery scenarios.
- Concurrency races, lease expiration, graceful shutdown.
- Security scans và auth contract regressions.
- Migration từ schema cũ lên schema mới.
- Broker/Redis network failure injection.
- Randomized property tests có seed được lưu.

### 8.1. Không để nightly thay thế PR gate

Nếu payment unique constraint chỉ được kiểm nightly, một PR xóa constraint có thể merge và deploy nhiều giờ trước khi nightly báo lỗi. Đưa **critical invariants** vào PR smoke hoặc risk-triggered tests, còn nightly chịu breadth/depth.

### 8.2. Cron UTC và dự báo overlap

GitHub Actions cron sử dụng UTC, có thể bị delay trong thời điểm tải cao và chỉ chạy theo default branch. Đừng chọn cron local 00:00 mà không xét timezone/DST. Nếu nightly mất 4 giờ và lịch chạy 3 giờ một lần, các runs có thể overlap/compete containers; chọn `concurrency` và cancellation policy theo kiểu run. Không tự hủy một long-running nightly khi run tiếp theo cần evidence của bản trước.

### 8.3. Scheduled runs cũng phải report 0 tests

Nếu nightly `mvn verify` bị config sai nên Failsafe discover 0 integration tests, workflow không được báo “all green” như hoàn thành full sweep. Đếm JUnit XML, kiểm expected modules và track coverage/selection metrics. Cũng cần biết run có được schedule thực sự kích hoạt hay bị CI platform skip/delay.

## 9. Manual dispatch: có thể tái hiện, nhưng không tạo bypass

Một manual run hữu ích khi người phát triển muốn:

- Re-run đúng commit SHA và Testcontainers image versions từ lỗi CI.
- Chạy `full-it` trên release candidate.
- Chọn một lane chuyên sâu như `recovery-it`.
- Kiểm DB compatibility matrix khi nâng PostgreSQL.
- Chạy một scenario concurrency với seed nhất định.
- So sánh retry behavior trên một ref đã kiểm tra.

Nhưng manual trigger cần ghi:

~~~text
requestedBy
repository/ref/commitSHA
scope: affected/full/recovery
selection manifest/version
environment profile
image/dependency versions
random seed if applicable
workflow URL / runId
artifact retention/diagnostics
~~~

Input không được dùng trực tiếp để tạo shell command bằng string interpolation không escape; tránh truyền raw untrusted file path/tag/branch vào `eval` hoặc command line. Validate inputs bằng enum/regex và shell quoting; quan trọng hơn là **không cho một PR từ fork untrusted chạy với production secrets** qua manual workflow có quyền cao.

### 9.1. Quyền thực thi và environments

Manual run có thể gắn environment approval cho staging có credential; chạy test với least-privilege credentials, ephemeral infrastructure và test-owned data. Khi người dùng muốn chạy lại failure từ PR untrusted, ưu tiên runner cô lập và không đưa secrets cho code đó.

### 9.2. Manual rerun không phải dấu xóa flaky

Nếu rerun xanh, giữ first failure XML/logs và seed/commit; đánh dấu case là intermittent, điều tra Testcontainers readiness, race/fixture isolation hoặc resource contention. Không tự chuyển required gate của lần fail trước sang success bằng một run khác nếu policy không cho phép.

## 10. GitHub Actions: workflow kích hoạt theo bốn tín hiệu

Ví dụ dưới đây trình bày **ý tưởng cấu trúc**, không phải workflow copy-paste chạy được ngay trên mọi repository. Những script như `ci/select-integration-scope.sh`, Maven profiles và tags là thành phần dự án phải tự hiện thực/kiểm thử.

~~~yaml
name: integration-validation

on:
  pull_request:
    branches: [main]
  merge_group:
    types: [checks_requested]
  push:
    branches: [main, release/**]
  schedule:
    - cron: "27 2 * * *"
  workflow_dispatch:
    inputs:
      scope:
        description: Integration test scope
        type: choice
        required: true
        default: full
        options: [affected, full, recovery]

permissions:
  contents: read

concurrency:
  group: integration-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  choose-scope:
    runs-on: ubuntu-latest
    outputs:
      scope: ${{ steps.route.outputs.scope }}
      reason: ${{ steps.route.outputs.reason }}
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Route event and select test scope
        id: route
        shell: bash
        env:
          EVENT_NAME: ${{ github.event_name }}
          MANUAL_SCOPE: ${{ inputs.scope }}
        run: |
          set -euo pipefail
          if [[ "$EVENT_NAME" == "schedule" ||
                "$EVENT_NAME" == "merge_group" ]]; then
            echo "scope=full" >> "$GITHUB_OUTPUT"
            echo "reason=scheduled-or-merge-group" >> "$GITHUB_OUTPUT"
          elif [[ "$EVENT_NAME" == "workflow_dispatch" ]]; then
            case "$MANUAL_SCOPE" in
              affected|full|recovery) ;;
              *) echo "invalid manual scope"; exit 2 ;;
            esac
            echo "scope=$MANUAL_SCOPE" >> "$GITHUB_OUTPUT"
            echo "reason=manual" >> "$GITHUB_OUTPUT"
          elif [[ "$EVENT_NAME" == "push" ]]; then
            echo "scope=full" >> "$GITHUB_OUTPUT"
            echo "reason=protected-branch-push" >> "$GITHUB_OUTPUT"
          else
            echo "scope=affected" >> "$GITHUB_OUTPUT"
            echo "reason=pull-request" >> "$GITHUB_OUTPUT"
          fi

  integration:
    needs: choose-scope
    runs-on: ubuntu-latest
    timeout-minutes: 35
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Run selected integration scope
        env:
          SCOPE: ${{ needs.choose-scope.outputs.scope }}
        shell: bash
        run: |
          set -euo pipefail
          case "$SCOPE" in
            affected) ./mvnw -B -ntp verify -Pci-affected ;;
            full)     ./mvnw -B -ntp verify -Pci-full ;;
            recovery) ./mvnw -B -ntp verify -Pci-recovery ;;
            *) exit 2 ;;
          esac

      - name: Preserve test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-reports-${{ github.run_id }}
          path: |
            **/target/failsafe-reports/**
            **/target/surefire-reports/**
          if-no-files-found: warn
          retention-days: 7
~~~

Trong workflow này, `$GITHUB_OUTPUT` là tệp đặc biệt được GitHub Actions cung cấp để truyền output của bước `route` cho jobs tiếp theo; `$SCOPE` và `$MANUAL_SCOPE` là các biến môi trường được shell đọc. Truyền manual input qua `env` thay vì nhét trực tiếp giá trị vào shell script giúp giảm rủi ro shell injection; vẫn phải validate enum. Workflow không tự làm impact analysis: profile `ci-affected` cần hiện thực selection theo changed paths và lưu manifest chọn tests.

### 10.1. Lưu ý bảo mật từ pull request

Workflow chạy code từ PR có thể chứa thay đổi độc hại trong build script hoặc test; không cung cấp production secrets cho PR không tin cậy. Dùng `permissions: contents: read`, ephemeral test credentials, test-owned containers. Đặc biệt cẩn trọng với `pull_request_target`: nó chạy trong ngữ cảnh base repository có quyền cao; **không** checkout và execute code PR untrusted trong job có secrets/quyền ghi nếu không có sandbox/risk mitigation nghiêm ngặt.

### 10.2. Checkout depth và impact analysis

`fetch-depth: 0` thường đơn giản hóa merge-base diff nhưng tốn network. Nếu tối ưu shallow checkout, phải fetch đúng base/head SHAs được cung cấp và có fallback khi diff thiếu lịch sử; không cho missing base → no files changed → skip tests.

### 10.3. Giao diện manual run phải chọn scope hữu hạn

Input `type: choice` giúp người dùng chọn lane hợp lệ nhưng shell vẫn phải kiểm giá trị. Không cho nhập raw Maven command hoặc Docker image tùy ý rồi gọi `eval`. Đối với workflow dùng credential nhạy cảm/staging environment, thêm approvals/least privilege và ghi người yêu cầu.

### 10.4. File YAML là cơ chế trigger; Maven profile quyết định test thực

Workflow gọi `-Pci-affected`, `-Pci-full` và `-Pci-recovery`, nhưng các profiles phải được cấu hình trong build. Đừng kết luận pipeline đúng chỉ vì event mapping đúng. Thiết kế cần kiểm workflow → profile → plugin → JUnit Platform → tests executed → XML.

### 10.5. Báo cáo luôn upload khi test fail

`if: always()` cho phép upload report step dù bước test trước fail (trong phạm vi job tiếp tục được chạy), nhưng không bảo đảm artifact tồn tại nếu runner mất, workflow bị hủy trước đó, hoặc job không start. Policy xử lý thiếu artifact phải rõ: ví dụ **FAIL REPORTING** đối với full-it nếu XML không xuất hiện, thay vì chỉ `if-no-files-found: warn` rồi gọi kết quả pass.

## 11. Always-on required gate: tránh đường skip để lại pending

Một số repository dùng branch protection yêu cầu check cụ thể, ví dụ `integration-gate`. Nếu workflow chỉ trigger khi path thuộc `src/**`, một docs-only PR có thể làm required check không có kết quả. Thiết kế an toàn hơn là workflow trigger trên mọi PR, rồi router chọn chạy hoặc skip bên trong.

~~~mermaid
flowchart TD
    A[PR event] --> B[Always-on selector job]
    B --> C{Impact classification}
    C -->|Critical/unknown| D[Broad integration suite]
    C -->|Known affected| E[Affected + baseline]
    C -->|Docs-only approved| F[Explicit no-IT decision]
    D --> G[Report + discovery check]
    E --> G
    F --> G
    G --> H[Required integration gate]
~~~

Gate cần thỏa:

- Nếu selected tests thất bại → FAIL.
- Nếu selected lane báo 0 tests trái expectation → FAIL.
- Nếu selector lỗi/không xác định → chạy broad hoặc FAIL.
- Nếu docs-only skip được policy cho phép → SUCCESS cùng `skipReason`.
- Nếu job bị canceled hoặc timed out → không report giả SUCCESS.
- Nếu manual/full run thiếu artifact quan trọng → xử lý theo reporting contract.

### 11.1. Phải cẩn trọng với skipped job semantics

Trong GitHub Actions, một job bị `if: false` có thể được báo skipped với diễn giải success ở một số ngữ cảnh; downstream job dùng `needs` mặc định có thể cũng skip. Để tạo gate đáng tin:

- Cho selector **luôn chạy và xuất outcome**.
- Cho gate được cấu hình rõ để chạy cả khi upstream job skipped/failure/cancelled phù hợp với event; dùng `always()` và kiểm `needs.<job>.result` theo semantics chính xác của phiên bản CI.
- Không coi `skipped` mặc nhiên là “test pass”; phải có `reason=DOCS_ONLY_APPROVED` hoặc policy cụ thể.
- Không cố biến canceled run thành green.
- Trước khi đặt required gate, thử trên PR docs-only, unknown path, test fail, missing tests và cancel.

Một pattern gate luôn chạy có thể là logic report:

~~~text
If selector failed       → FAIL
If selected test failed  → FAIL
If selected test missing → FAIL
If approved skip         → PASS_WITH_SKIP_REASON
If selected test passed  → PASS
Else                     → FAIL
~~~

### 11.2. Nếu dùng workflow reusable

Các jobs trong reusable workflow có thể xuất status theo cách khác với caller, nhất là khi conditional workflow/job. Định danh exact required check/job name phải ổn định; thay tên check có thể khiến branch protection yêu cầu check cũ không bao giờ xuất hiện. Việc đổi workflow cần kèm review branch protection/rulesets.

### 11.3. Merge queue cần event tương ứng

Nếu repository bật merge queue, check required phải được phát cho merge group ref. Chỉ subscribe `pull_request` có thể làm queue không nhận kết quả, dù PR checks xanh. Cấu hình `merge_group` và chính sách scope phù hợp; với merge group thường chạy broad/full để bảo vệ interaction giữa PRs.

## 12. Maven Surefire/Failsafe: không để integration tests chạy nhầm lane

Một cách tổ chức thường gặp:

- Unit tests: `*Test.java`, chạy bằng Maven Surefire ở phase `test`.
- Integration tests: `*IT.java`/`IT*.java`, chạy bằng Maven Failsafe ở phases `integration-test` và `verify`.

Mẫu cấu hình (chọn plugin versions từ dependency management đã pin/được review trong project):

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>${failsafe.plugin.version}</version>
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
      <configuration>
        <includes>
          <include>**/*IT.java</include>
          <include>**/IT*.java</include>
        </includes>
        <failIfNoTests>true</failIfNoTests>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

Thuộc tính `${failsafe.plugin.version}` cần được định nghĩa bằng phiên bản plugin đã pin trong `pom.xml` hoặc parent/plugin management của dự án. Cấu hình này chủ yếu để giải thích lifecycle; project có thể bổ sung `*ITCase.java`, JUnit tags, test parallel settings, report directory và profiles.

### 12.1. Vì sao dùng mvn verify thay cho chỉ integration-test?

~~~text
mvn test
  -> Surefire unit tests, không mặc định chạy Failsafe ITs

mvn integration-test
  -> Có thể chạy integration tests nhưng chưa luôn chạy
     Failsafe verify goal tổng hợp/fail build đúng cách

mvn verify
  -> Chạy lifecycle gồm integration-test và verify,
     đúng orchestration Failsafe nếu configured
~~~

Không chạy mỗi `mvn integration-test` rồi bỏ qua `verify` khi dùng Failsafe, vì goal `verify` chịu trách nhiệm xử lý kết quả test để fail build theo lifecycle đúng. Lựa chọn Maven plugin khác có thể có semantics khác; cần đọc cấu hình dự án.

### 12.2. Test discovery và profile filters

Nếu profile `ci-affected` chỉ chọn `@Tag("db-it")` nhưng tất cả test classes đã đổi tag, Maven có thể chạy 0 tests. Kết hợp `failIfNoTests`, kiểm XML tests count, và selection manifest để ngăn pipeline xanh giả. Không dùng `-DskipITs` trên gate mà tưởng suite vẫn chạy; nó chỉ skip integration tests theo Failsafe. Tránh dùng `-Dmaven.test.skip=true` vô tình bỏ qua cả compile tests.

### 12.3. JUnit Platform tags không thay test names

~~~java
@Tag("db-it")
class OrderPersistenceIT {

    @Test
    void committedOrderIsVisibleFromAnotherTransaction() {
        // Real PostgreSQL Testcontainer and Spring context.
    }
}
~~~

`@Tag` là metadata để filter; runner/plugin phải biết cách đọc. Không viết class `OrderPersistenceIT` mà quên cấu hình Failsafe includes; cũng không để Surefire và Failsafe cùng chạy một tập classes vô ý làm CI dài và lặp effects.

### 12.4. Multi-module Maven

Một reactor build có modules API, persistence, messaging, common. Nếu chạy `mvn -pl :order-service -am verify`, `-am` build các dependencies cần thiết nhưng **không bảo đảm chạy IT của mọi downstream module bị ảnh hưởng**. Impact selector cần chọn **dependents** khi đổi shared library, không chỉ dependencies của selected module.

## 13. Gradle: tách task integrationTest và kiểm số tests thực

Với Gradle, một project có thể có source set `integrationTest` và task `Test` riêng:

~~~kotlin
val integrationTest by sourceSets.creating {
    java.srcDir("src/integrationTest/java")
    resources.srcDir("src/integrationTest/resources")
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

configurations[integrationTest.implementationConfigurationName]
    .extendsFrom(configurations.testImplementation.get())

tasks.register<Test>("integrationTest") {
    description = "Run integration tests with real dependencies"
    group = LifecycleBasePlugin.VERIFICATION_GROUP
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath
    useJUnitPlatform()
    shouldRunAfter(tasks.test)
}
~~~

Đây là **ví dụ DSL rút gọn**: cần cấu hình Gradle Java plugin, source-set dependencies/runtimeOnly inheritance, imports phù hợp version, Testcontainers engine support và cách tham chiếu `LifecycleBasePlugin`. Không coi fragment là build script hoàn chỉnh. Gradle project khác có thể dùng JVM Test Suites plugin thay vì source set thủ công.

### 13.1. Gắn check, nhưng giữ lane có thể chạy riêng

~~~kotlin
tasks.named("check") {
    dependsOn("integrationTest")
}
~~~

Khi gắn vào `check`, mọi `./gradlew check` sẽ chạy integration tests; nếu muốn PR lightweight phải thiết kế task `integrationTestFast`/filter khác hoặc không gắn global, rồi quy định CI gọi task explicit. Hãy chọn theo policy, tránh vừa cấu hình `check` run full IT vừa mong docs-only không mất thời gian.

### 13.2. No-tests green trên Gradle

Gradle behavior khi không tìm thấy tests phụ thuộc task/test filtering/version. Khi lane yêu cầu test, kiểm result XML/counters và cấu hình failure cho no matching tests phù hợp version. Đừng chỉ dựa vào exit code 0 của một `Test` task bị `UP-TO-DATE`/`NO-SOURCE` để tuyên bố đã thực thi regression.

### 13.3. Caching, incremental build và integration side effects

Gradle build cache và up-to-date checks có thể bỏ execution khi inputs/outputs coi như không đổi; nhưng integration test phụ thuộc container, DB state, broker versions và external dynamics không phải lúc nào được mô hình hóa đầy đủ. Đối với full validation/release, xác định khi nào bắt buộc re-run; nếu dùng caching, báo `reused result` khác `executed tests`. Không bỏ qua integration lane do cache artifact cũ mà thiếu provenance/input hash.

## 14. Testcontainers trên CI: Docker, readiness và isolation

Maven/Gradle chọn đúng IT nhưng CI runner không có Docker daemon hoặc không được phép khởi động containers thì tests vẫn fail. Cần xem integration infrastructure là phần của contract:

~~~text
CI runner
  ├─ Java runtime (JDK/version pinned)
  ├─ Maven/Gradle + dependency cache
  ├─ Docker-compatible runtime
  ├─ PostgreSQL Testcontainer
  ├─ Kafka/Redis Testcontainers
  ├─ WireMock/MockWebServer local stub
  ├─ schema migrations and fixtures
  └─ JUnit XML + bounded diagnostic artifacts
~~~

### 14.1. Readiness khác container started

`container.isRunning()` hoặc port open không chứng minh Flyway migration hoàn tất, Kafka listener đã assigned hoặc Redis script đã load. Startup lane nên kiểm readiness phù hợp; một test đợi 15s cho order CONFIRMED không thể sửa một Kafka event đã bị miss do consumer chưa assigned và `auto.offset.reset=latest`.

### 14.2. Container reuse trên CI

Testcontainers reuse có thể giúp dev local nhưng trong CI cô lập, việc reuse containers giữa unrelated jobs/runs có nguy cơ giữ dữ liệu rác hoặc không đảm bảo reproducibility. Không bật reuse tùy tiện trong shared runner; ưu tiên per-run ephemeral resources, schema/topic/namespace có scope và cleanup. Với per-class containers, vòng đời Testcontainers phải khớp Spring TestContext cache để datasource không trỏ port đã stop.

### 14.3. Cache cái gì và không cache cái gì?

Thường cache Maven/Gradle downloaded dependencies và Docker layers (nếu runner hỗ trợ), nhưng không cache mutable PostgreSQL data directory/Redis dump của integration test và gọi đó là test isolation. Nếu cần snapshot DB để seed, phải version/sanitize, tái lập từ migration và reset đúng. Database fixture cần được thiết kế deterministic, không phụ thuộc state từ run trước.

### 14.4. CI parallelism là tài nguyên hữu hạn

Chạy 10 matrix jobs, mỗi job tạo 3 containers, có thể làm host memory/disk/CPU quá tải, tests fail timeout dù logic đúng. Dùng parallelism cap theo Docker resources, phân nhóm heavy tests và theo dõi startup time, CPU, memory, pool saturation. Tối ưu test scope, shared immutable image layers, container startup và fixture isolation, không chỉ tăng `await().atMost(120s)`.

## 15. JUnit XML và báo cáo: gate phải nhìn thấy test thực sự chạy

Một pipeline thành công nên có thông tin:

~~~text
trigger=PR
ref=refs/pull/123/merge
commitSHA=abc123...
selection=affected + baseline
selectionReasons=[ORDER_SERVICE,SCHEMA_MIGRATION]
testsDiscovered=142
testsExecuted=141
testsFailed=0
testsErrored=0
testsSkipped=1
testDuration=3m42s
testReportFiles=7
buildExitCode=0
containerStartup=39s
reportArtifact=integration-it-...
~~~

Nếu `testsDiscovered=0` mà báo PASS, đó là chất lượng báo cáo lỗi. Nếu `testsSkipped=141` do `@Disabled`, cũng không nên tuyên bố full suite đạt.

### 15.1. Mỗi lane cần report riêng

Để phân tích và chạy song song, XML output nên có namespace hoặc artifact name gồm:

~~~text
runId / module / lane / test-class / test-case
~~~

Tránh hai matrix jobs upload trùng một artifact path/name khiến kết quả mất. Aggregator cần biết files từ jobs nào có mặt, jobs nào fail trước khi sinh XML, và đã có đủ expected modules hay chưa.

### 15.2. JUnit XML không đủ cho hạ tầng

Khi Testcontainers không start do Docker unavailable, có thể không có JUnit test case result; cần đính build stdout/stderr đã sanitized, container startup diagnostics và job status. Không vì thiếu XML mà gán testsPassed=0/testsFailed=0 rồi gọi success.

### 15.3. Mapping status có nghĩa

- **PASS:** selected tests run và policy satisfied.
- **FAIL:** assertion/exception/test count mismatch.
- **INFRA_FAILURE:** container/Docker/dependency unreadiness.
- **SELECTOR_FAILURE:** không xác định selection/scope.
- **CANCELLED:** bị hủy; không tính pass.
- **SKIPPED_APPROVED:** có reason, policy cho phép, check vẫn xuất kết quả.
- **FLAKY/RERUN_PASS:** first attempt fail, later pass; triage riêng.

Đây là taxonomy nội bộ để báo cáo; hệ thống CI có thể chỉ expose success/failure/cancelled/skipped, nên cần map chính xác không tự sáng chế status native.

## 16. Matrix jobs và sharding: chạy rộng nhưng không bỏ test

Khi integration suite tăng từ vài phút lên hàng chục phút, có thể phân chia:

~~~text
CI integration suite
  shard-0: DB/JPA/schema IT
  shard-1: HTTP/security IT
  shard-2: messaging/outbox IT
  shard-3: cache/recovery IT
~~~

Đây không phải điều kiện trigger mới; đó là cách **thực thi các tests đã chọn**. Sharding sai có thể bỏ sót classes hoặc chạy trùng test cùng shared Kafka topic/DB schema gây nhiễu.

### 16.1. Dùng manifest trước khi chia shard

Một selector nên tạo danh sách test IDs (hoặc test classes) sẽ chạy, sau đó partition theo lịch sử duration/cost hoặc deterministic hash:

~~~text
selectedClasses = unique(discover(affected + baseline))
assert selectedClasses not empty unless explicit approved skip

for each selectedClass:
    shard = stable_hash(selectedClass) mod shardCount
    assign selectedClass to shard

assert union(shardClasses) == selectedClasses
assert pairwiseIntersections(shardClasses) == empty
~~~

Nếu dùng JUnit dynamic tests/test templates, unit of partition có thể khác class. Cần xác định granularity và kiểm báo cáo cuối khớp manifest, không chỉ dựa vào hash.

### 16.2. Matrix không đồng nghĩa isolate resource

Bốn jobs có thể dùng bốn Docker hosts, nhưng self-hosted runner hoặc shared remote Kafka/PostgreSQL vẫn có tài nguyên chung. Đặt `testRunId`/topic/consumerGroup/tenant/schema/key riêng, hoặc phân nhóm tests không chạy song song. Mỗi job phải cleanup/await background workers trước khi release resources.

### 16.3. Khi một shard mất report

Nếu shard-2 bị Docker OOM trước khi JUnit chạy, aggregator không được gộp ba reports còn lại rồi tuyên bố full suite pass. Kiểm expected shard count, job results và expected class/test discovery counts. `0 tests` hoặc “missing report” là infra/selection failure.

### 16.4. Testcontainers resource budgeting

Ví dụ 8 shards × (PostgreSQL + Kafka + Redis) = 24 containers và nhiều JVMs. Nếu runner chỉ có 8 GB RAM, tốc độ có thể giảm mạnh. Đo p95/p99 startup, DB connections, Kafka bootstrap, disk utilization; tìm điểm parallelism tối ưu thay vì tăng shards vô hạn.

## 17. Lịch CI thực tế: nightly và weekly có mục đích

| Thời điểm | Kiểm thử ưu tiên | Vì sao |
| --- | --- | --- |
| Mọi PR | Affected + baseline smoke | Phản hồi nhanh, chặn regression |
| Merge queue | Broad integration trên merge candidate | Bảo vệ interaction giữa changes |
| Push main | Full hoặc broad IT | Phát hiện lỗi sau hợp nhất |
| Nightly UTC | Full IT + retry/idempotency | Drift và phần không chạy trên PR |
| Weekly | Multi-JDK/DB/broker versions, failover | Matrix nặng |
| Trước release | Full + migration + release artifact smoke | Quyết định phát hành |
| Manual | Affected/full/recovery tại ref cụ thể | Hotfix/điều tra |

Đây là **mẫu**, không phải lịch bắt buộc. Tổ chức deploy liên tục có thể cần critical flows trên từng deploy; hệ thống ít thay đổi có thể ưu tiên nightly.

### 17.1. Scheduled tests cần owner và cảnh báo

Nếu nightly hỏng nhưng không ai nhận alert, giá trị hạn chế. Report:

~~~text
lane=nightly-full-it
ref=main
commitSHA=abc123
startedAt=UTC timestamp
result=FAILED
firstFailedTest=PaymentIdempotencyIT
owner=Payments
evidenceArtifact=...
comparison=passed on previous night
~~~

Nhóm lỗi theo owner/risk; không spam 200 alerts nếu cùng Kafka startup failure gây 200 tests đỏ. Phân biệt infrastructure outage và regression trước khi quyết định remediation.

### 17.2. Không bỏ qua một ngày chạy bị thiếu

Cron không bảo đảm kích hoạt đúng giờ tuyệt đối: platform tải cao, repo bị disable, config sai. Theo dõi “đã có completed nightly for main SHA/day?” và cảnh báo **missed run**. Không có alert đỏ không đồng nghĩa full suite đã pass.

### 17.3. Cảnh báo đỏ kéo dài cần chính sách

Nếu full suite fail nhiều đêm, cần owner/ticket, remediation deadline và quarantine có kiểm soát nếu thật sự flaky. Nightly bảo vệ critical invariant không nên bị phớt lờ trong quyết định release.

### 17.4. Theo dõi duration regression

Giữ trend: setup time, count tests, p50/p95 job duration, container startup, cache hit, retry rate. Nếu full IT tăng 10 → 35 phút vì mỗi class khởi động Kafka mới, tìm bottleneck trước khi giảm coverage.

## 18. Flaky tests: bằng chứng và quarantine có ngày hết hạn

Integration tests dễ flaky vì:

- Kafka consumer chưa assigned trước khi producer gửi.
- Worker ghi sau `@AfterEach` cleanup.
- Shared topic/Redis key/tenant giữa parallel tests.
- `Thread.sleep` thay bounded polling.
- Container lifecycle không khớp Spring TestContext cache.
- Fixture chưa commit hoặc JPA persistence context stale.
- Timezone/DST và clock scheduling không deterministic.
- Runner Docker CPU/IO quá tải.
- Stateful HTTP stub không reset đúng.

Chúng có thể là lỗi thiết kế test/environment hoặc bug race thật trong production. Không gắn nhãn flaky để bỏ qua mọi failures.

### 18.1. Re-run có mục đích

~~~text
First run FAIL:
  preserve first failure XML/logs/seed/container versions
  re-run failed test once on same SHA with isolated resources
  if rerun PASS:
    mark INTERMITTENT and retain first evidence
    open or update owner triage
  if rerun FAIL:
    repeated failure, required gate remains FAIL
~~~

Một số tổ chức cho gate xanh sau rerun có điều kiện với flaky known, nhưng phải là policy có audit và expiry. Không chạy unlimited retries để “CI green at any cost”.

### 18.2. Quarantine chỉ là ngoại lệ có chủ

Nếu flaky test chặn mọi PR, có thể tạm chuyển nó khỏi PR gate sang nightly quarantine lane với:

- Issue/owner và nguyên nhân điều tra.
- Ngày hết hạn/xem xét lại.
- Mức rủi ro nghiệp vụ test bảo vệ.
- Replacement coverage nếu test critical.
- Selection manifest ghi `quarantined=...`.
- Metrics số quarantined tests và tuổi backlog.

Không quarantine test chống double-charge mà chưa có coverage thay thế chỉ để tăng throughput.

### 18.3. Không chữa flakiness bằng deadline dài

Nếu Kafka event bị miss vì consumer `latest` chưa assigned, tăng Awaitility 10 → 60 giây không giúp. Nếu test transaction chưa commit thì worker không thấy fixture. Sửa causal readiness/transaction trước khi tăng timeout.

## 19. Tách failure hạ tầng, test logic và assertion

| Failure class | Ví dụ | Hành động |
| --- | --- | --- |
| Selection failure | Unknown paths/script parser failed | Fallback broad hoặc fail selector |
| Discovery failure | Failsafe 0 tests/profile sai | Fail gate và sửa build |
| Infrastructure startup | Docker unavailable/PostgreSQL not ready | Runner/container diagnosis |
| Environment config | Wrong secret alias/missing profile | Sửa config |
| Test setup | Listener chưa assigned/fixture chưa commit | Sửa synchronization |
| Functional assertion | HTTP response hoặc DB invariant sai | Sửa code/transaction |
| Liveness timeout | Job không tới terminal | Worker state/retry |
| Security regression | 403 sai/cross-tenant effect | Fail fast và triage |
| Isolation/cleanup | Residual rows/late writes | Resource lifecycle |
| Reporting failure | XML/diagnostics thiếu | Giữ failure, alert |
| CI canceled | Cancel/overlap policy | Không tính pass |

### 19.1. Giữ evidence theo ID

~~~text
OrderConfirmationIT
testRunId=it-X9 tenantId=T orderId=O eventId=E
expected=CONFIRMED lastObserved=RESERVED v2
outbox=DISPATCHED consumerAttempt=2 lastError=PAYMENT_TIMEOUT
providerSuccessfulCharges=0
CI selection=messaging-it reason=ORDER_SERVICE
ref=PR merge SHA abc123
~~~

Không dump raw JWT, database password, full Kafka payload, access token hoặc PII. Evidence collector phải read-only/bounded và chụp trước cleanup; nếu source unavailable ghi `UNAVAILABLE`.

### 19.2. Lỗi báo cáo không che assertion failure

Nếu test fail nhưng upload artifact cũng fail, gate vẫn FAIL. Nếu test pass nhưng thiếu XML trong full lane có report requirement, reporting failure cũng có thể khiến gate FAIL. Không biến thiếu XML thành “no test failures”.

### 19.3. Status taxonomy phục vụ thống kê

Phân biệt `FAIL_ASSERTION`, `FAIL_INFRA`, `FAIL_DISCOVERY`, `CANCELED`, `FLAKY_RERUN_PASS` và `SKIP_APPROVED` trong summary/ticketing; không giả chúng là native statuses nếu CI chỉ hỗ trợ success/failure/skipped/cancelled.

## 20. Đo coverage theo ranh giới, không chỉ code coverage %

Một integration path:

~~~text
HTTP POST → Spring Security → Service → JDBC/ORM → DB COMMIT
  → Outbox → Kafka → Consumer → Payment HTTP stub
  → Redis projection → HTTP GET
~~~

Code coverage 90% `OrderService` không chứng minh outbox/Kafka/transaction propagation đúng. Một integration coverage map:

| Boundary | Test(s) | PR trigger | Full trigger |
| --- | --- | --- | --- |
| HTTP auth + tenant | `OrderSecurityIT` | Security/order change | Main/nightly |
| API → DB COMMIT | `OrderCreationIT` | Order/shared DB | Main/nightly |
| Flyway migration | `FlywayMigrationIT` | Migration/config | Main/nightly |
| Outbox → Kafka → consumer | `OrderEventIT` | Messaging/order schema | Main/nightly |
| Payment idempotency | `PaymentRetryIT` | Payment client | Main/nightly |
| Redis version/invalidation | `OrderCacheIT` | Cache/read path | Main/nightly |
| Retry/crash recovery | `OutboxRestartIT` | Outbox/retry change | Nightly/weekly |
| Double-charge negative | `PaymentSafetyIT` | Payment/security changes | Main/nightly |

### 20.1. Số lượng tests không thay critical invariants

Một nghìn trivial tests không thay một test chống double-payment. Quality gate phải dựa trên critical invariants covered, test discovery và outcomes. Số tests giúp phát hiện mất coverage do filters, không phải mục tiêu đơn lẻ.

### 20.2. Khi có API/consumer mới

Feature review hỏi: “Thay file nào sẽ kích integration test này?” Code mới nếu chỉ được bảo vệ trong nightly có thể tồn tại khoảng rủi ro trước merge/release. Update risk map và selectors khi API/event/schema mới xuất hiện.

### 20.3. Selection map cũng cần test

Viết tests cho path-map với rename, deleted migration, shared auth library, unknown path, docs-only. Không để YAML/regex chưa kiểm thử quyết định có bỏ qua các regression quan trọng hay không.

## 21. Test selector như một thành phần phần mềm riêng

Một impact selector có thể coi là pure function:

~~~text
select(changedPaths, eventType, branch, riskMap)
    -> SelectionManifest {
         lanes,
         reasonCodes,
         fallback,
         commitSha,
         skipDecision
       }
~~~

Một bộ test selector tối thiểu:

| Changed paths/sự kiện | Expected outcome |
| --- | --- |
| `README.md` trong PR | Approved skip hoặc baseline theo policy |
| `order/OrderService.java` | Order HTTP/DB + baseline |
| `db/migration/V12.sql` | DB migration + impacted flows |
| `schemas/order-event.avsc` | Messaging producer/consumer |
| `security/AuthFilter.java` | Security + impacted API |
| `pom.xml` | Broad/full build/dependency |
| `ci/workflows/integration.yml` | Workflow self-test + smoke |
| `common/ClockProvider.java` | Dependents + time-sensitive IT |
| Rename old path → new path | Rules của cả old/new path |
| Delete shared config | Broad/full |
| No base SHA / diff error | Broad/full hoặc selector failure |
| PR chứa nhiều commits | Diff base/head, không HEAD~1 |
| Main push | Full/broad theo policy |
| Merge group | Broad/full trên merge candidate |
| Scheduled run | Full, không phụ thuộc changed paths |
| Manual scope=recovery | Recovery lane, actor/ref recorded |
| Unknown manual input | Fail validation, không eval |

### 21.1. Verify manifest và XML đều đúng

Unit test selector chứng minh mapping, còn CI end-to-end phải chứng minh Maven/Gradle đã thực thi đúng classes. Ví dụ rehearsal PR chỉ đổi migration:

~~~text
selector output: lanes=[db-it,http-it]
JUnit reports: classes include FlywayMigrationIT, OrderRepositoryIT
actual testsExecuted > 0
noUnexpectedSkippedCriticalTests=true
gate=PASS only if all checks meet policy
~~~

Nếu selector in “db-it selected” nhưng plugin không discover `*IT.java`, gate vẫn FAIL. Đây là lý do cần **hai lớp verification** thay vì chỉ đọc output selector.

### 21.2. Generated files và API contracts

Thay OpenAPI/Avro/Protobuf/JSON Schema có thể tái tạo code ở `generated/**` bị gitignore. Selector dựa vào generated directory sẽ bỏ sót. Rule phải nhận ra **source contract** và downstream consumers; schema compatibility là rủi ro xuyên nhiều modules.

### 21.3. Bảo vệ khỏi shell command injection

Tên files có spaces/newline và special shell chars. Không parse `git diff --name-only` bằng `for file in $(...)` rồi nối raw paths vào shell. Dùng null-delimited output hoặc SCM API; validate input/risk map, không `eval` và không interpolating manual scope vào command string. Trong GitHub Actions snippet, manual scope truyền qua env var và kiểm enum trước khi dùng.

### 21.4. Một selector chỉ được fail-open nếu đó là quyết định có chủ đích

Trong hệ thống chất lượng, selector lỗi mà vẫn pass với `lanes=[]` là nguy hiểm. Có thể thiết kế fallback broad/full vì không chắc diff, hoặc báo selector FAIL và yêu cầu sửa. Nếu policy docs-only skip, đó là decision được phép riêng, không phải “không tìm thấy test”.

## 22. Git diff: tính phạm vi thay đổi đúng trên PR

Trên một checkout có đủ lịch sử, phần lõi có thể là:

~~~bash
set -euo pipefail

# BASE_REF points at the fetched, verified PR target branch.
base_sha="$(git merge-base "$BASE_REF" HEAD)"

# NUL-delimited status/path records, handles unusual filenames.
git diff --name-status -z "$base_sha" HEAD \
  > changed-paths.nul
~~~

Đây là fragment minh họa trong **CI pipeline**, không phải lệnh cần thực thi ở bài viết này. Parser cần hiểu `--name-status -z` (rename/copy có cả old/new path) và kiểm lỗi git. Một PR nhiều commits phải so base/head hoặc PR merge base đúng policy, **không** chỉ `HEAD~1`.

### 22.1. Event payload cung cấp base/head riêng

CI platform có thể cung cấp PR base/head SHAs hoặc merge ref. Dùng đúng mốc phù hợp câu hỏi: “Các files thay đổi so với base”, “merge candidate test có kết quả gì” hay “main push có commit nào”. Không tùy tiện trộn PR head SHA với merge-group SHA.

### 22.2. Monorepo cần reverse dependency graph

`mvn -pl :order-service -am verify` build những modules upstream cần thiết, nhưng không mặc định chạy integration tests của **downstream** modules sử dụng shared library vừa đổi. Với thay đổi `common-security`, cần tìm reverse dependents để chọn `order-api`, `payment-api`, `report-api` tests.

### 22.3. Missing diff không thể coi là docs-only

Shallow checkout, force push, API rate limit hoặc thiếu permission làm không lấy được files. Policy nên là `DIFF_UNAVAILABLE → BROAD` hoặc selector failure. Không catch exception và trả [] rồi skip.

### 22.4. Path filters của workflow khác selector nội bộ

Workflow path filters phù hợp với một non-required workflow phụ có scope rõ, nhưng đối với **required gate**, chỉ dùng path filter nếu đã xử lý check pending/skipped semantics. Một always-on selector + internal selection manifest thường dễ audit hơn.

## 23. GitLab CI và Jenkins: policy giống nhau, cú pháp khác

Các trigger theo PR/branch/schedule/manual cũng có trong GitLab/Jenkins, nhưng cú pháp, permission và skip semantics thay đổi. Không copy nguyên workflow GitHub Actions sang GitLab `rules` hoặc Jenkins `when`.

### 23.1. GitLab CI: rules và JUnit reports

Fragment minh họa:

~~~yaml
integration-tests:
  image: eclipse-temurin:21
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "web"'
  script:
    - ./mvnw -B -ntp verify -Pci-full
  artifacts:
    when: always
    reports:
      junit:
        - "**/target/failsafe-reports/TEST-*.xml"
    paths:
      - "**/target/failsafe-reports/"
    expire_in: 7 days
~~~

Đây là ví dụ `rules` + `artifacts:reports:junit`, không phải selector affected; nó chạy full trên mọi matched event. `image: eclipse-temurin:21` chưa cung cấp Docker daemon cho Testcontainers: GitLab runner cần socket/VM/Docker-in-Docker có cấu hình bảo mật phù hợp. Nếu dùng `rules:changes:compare_to`, phải kiểm tình huống MR, branch và pipeline schedule, cũng như required statuses.

### 23.2. GitLab manual/source semantics

Pipeline Schedule có `CI_PIPELINE_SOURCE=schedule`; pipeline chạy từ web UI có source `web`; API triggers có thể dùng source khác. Đừng đưa staging/prod secrets cho code MR không tin cậy qua protected variables/environments. Selector phải ghi project/ref/SHA và scope.

### 23.3. Jenkins multibranch và cron

Một declarative pipeline minh họa:

~~~groovy
pipeline {
  agent { label 'docker-java' }
  triggers { cron('H 2 * * *') }
  parameters {
    choice(name: 'SCOPE',
           choices: ['affected', 'full', 'recovery'])
  }
  stages {
    stage('Integration') {
      steps {
        sh './mvnw -B -ntp verify -Pci-full'
      }
      post {
        always {
          junit allowEmptyResults: false,
                testResults: '**/target/failsafe-reports/TEST-*.xml'
        }
      }
    }
  }
}
~~~

Script cố ý dùng full profile; khi cần event-based selection phải thêm multibranch SCM hooks, `when { changeRequest() }`/`branch 'main'`, parameters và trusted script routing. `H` trong Jenkins cron phân tán lịch theo hash job, không phải offset timezone cố định. Agent phải có Java, Docker runtime, resources/cleanup.

### 23.4. Platform-agnostic policy là nguồn chân lý

Giữ policy dạng bảng:

~~~text
PR + order changed        → baseline + order-it
PR + unknown impact       → broad
Protected main push       → full-it
Schedule nightly          → full-it + recovery-it
Manual scope=recovery     → recovery-it
Docs-only approved        → explicit skip report
~~~

Sau đó map bằng GitHub `on`/jobs, GitLab `rules` hoặc Jenkins `when/triggers`. Khi chuyển platform, thay đổi syntax **không được vô tình thay semantics bảo vệ regression**.

## 24. Kiểm readiness/lifecycle để CI runs có thể lặp lại

Điều kiện bắt đầu integration test không chỉ là runner đã mở Java:

~~~mermaid
sequenceDiagram
    participant CI as CI job
    participant TC as Testcontainers
    participant DB as PostgreSQL
    participant BR as Kafka
    participant APP as Spring context
    CI->>TC: Start dependencies
    TC->>DB: Wait for JDBC readiness
    TC->>BR: Wait broker ready
    CI->>APP: Start app and migrations
    APP->>DB: Flyway validate/migrate
    APP->>BR: Listener subscribe/assignment
    CI->>APP: Execute test command
    APP->>DB: Commit business record
    CI->>DB: Await committed outcome
    CI->>CI: Publish reports and diagnostics
~~~

### 24.1. Không cho Kafka listener nhận event quá muộn

Một case flaky: producer send record E, broker ACK, nhưng consumer group chưa xác lập partition position. Nếu consumer dùng `auto.offset.reset=latest`, record E có thể không được xử lý. CI runner tải cao làm race dễ xuất hiện. Test phải chờ listener assignment/position barrier hoặc chọn test-owned topic + earliest semantics phù hợp, không tăng business await vô hạn.

### 24.2. Đừng bọc async fixtures trong uncommitted transaction

Nếu JUnit method `@Transactional` seed order rồi publish Kafka record, consumer ở transaction khác không thấy row cho đến khi test commit. Mặc định test-managed transaction thường rollback cuối test, nên worker không bao giờ thấy committed fixture. Dùng `TransactionTemplate` commit seed trước produce hoặc dùng API thật. Cleanup theo test IDs, không tin rollback xóa side effects bên ngoài DB.

### 24.3. Clock và timezone trên runner

Chạy scheduler/TTL tests trên runner UTC/local khác nhau có thể làm cron behavior khác. Business time nên dùng injected `Clock` và explicit `ZoneId`, còn Awaitility deadline đo elapsed monotonic. Nightly cron CI cũng cần timezone/UTC config rõ; không dùng sleep đợi DST transition.

### 24.4. Chạy song song và cleanup

Các jobs/tests tạo riêng `tenantId`, `topic`, `groupId`, `Redis key` và `jobId`. Khi test fail, stop/await owned listeners/workers trước khi xóa fixtures; nếu không, late DB writes làm suite sau không ổn định. Đảm bảo Spring TestContext cache và Testcontainers lifecycle tương thích.

## 25. Bảo vệ dữ liệu và quyền trong pipeline CI

Các pipeline có thể chạy code đến từ contributor/fork. Đây là rủi ro khi code test/build có thể thực thi tùy ý trên runner, đọc environment variables hoặc network.

### 25.1. Tách PR untrusted khỏi environments có secrets

- PR checks dùng test-only credentials, database/container disposable.
- Không mount production keystore, token, cloud credentials vào jobs từ PR.
- Tránh `pull_request_target` với checkout/execute code PR nếu có elevated token.
- Manual runs với staging resources cần approval và branch/ref validation.
- CI token có least-privilege permissions.
- Artifact/log output phải redact PII, JWT, DB passwords và signed URLs.
- Self-hosted runner cần isolation/cleanup vì code untrusted có thể để lại state.

### 25.2. Không dùng production datasource cho Testcontainers tests

Các test nên nhận datasource URL/username/password được cung cấp bởi container/stub test. `@DynamicPropertySource` hoặc `@ServiceConnection` có thể cấu hình phù hợp Spring Boot/Testcontainers version. Nếu environment variables chứa production DB URL và vô tình override test profile, tests có thể mutate data ngoài scope. Thêm fail-fast guard cho hostname/profile/database ownership trong CI test configuration, không chỉ tin biến `SPRING_PROFILES_ACTIVE=test`.

### 25.3. Supply-chain và version drift

Pin Maven/Gradle plugins và Testcontainers dependency versions, review container image tags/digests theo policy, sử dụng dependency cache với provenance và hạn chế untrusted caches. Nightly version matrix có thể chủ động update images để phát hiện compatibility, nhưng không để một PR dùng image mutable bất ngờ rồi kết luận regression không liên quan code.

### 25.4. Docker daemon là tài nguyên đặc quyền

Kết nối Docker socket thường trao quyền mạnh trên host. Shared CI runner phải có isolation/threat model phù hợp; không chạy PR không tin cậy với privileged Docker-in-Docker/sock mà không được đánh giá. Testcontainers tiện lợi không tự giải quyết boundary an toàn của runner.

## 26. Theo dõi chi phí CI và tối ưu mà không mất coverage

Các chỉ số nên theo dõi:

| Metric | Đo lường | Rủi ro nếu tối ưu sai |
| --- | --- | --- |
| PR time-to-feedback | Từ push đến gate final | Chạy ít tests quá mức |
| Integration test duration p50/p95 | Theo module/lane | Chỉ nhìn mean bỏ outliers |
| Testcontainers startup | DB/Kafka/Redis ready | Giảm wait bằng fixed sleep |
| Flaky rate | First fail then rerun pass | Quarantine vô hạn |
| Failure classification | Infra/functional/discovery | Rerun mọi failure |
| Tests discovered/executed | Đếm thực từ XML/runner | 0-tests green |
| Affected selection breadth | Tests chosen/changed modules | Chọn scope quá hẹp |
| Runner CPU/RAM/disk | Per shard | Overparallelization |
| Missed scheduled runs | Nightly chưa completed | Tưởng không đỏ = đã pass |
| Critical invariant coverage | Boundary-to-test map | Chỉ chăm code coverage % |
| Artifact size/retention | Storage/PII risk | Dump logs quá mức |

### 26.1. Tối ưu có thứ tự

1. Loại `Thread.sleep` và polling không có deadline.
2. Tái sử dụng Spring context hợp lý, tránh `@DirtiesContext` vô tội vạ.
3. Reuse immutable container/image layers trong phạm vi an toàn; không reuse mutable fixture DB bừa bãi.
4. Tách fast smoke và heavy recovery tests theo risk.
5. Dùng module/impact selection có verified fallback.
6. Shard theo measured runtime và tài nguyên runner.
7. Giảm flaky do readiness/transaction/isolation.
8. Chỉ cuối cùng tăng runner size/cost khi số liệu chứng minh cần.

### 26.2. Không cắt critical safety tests vì chậm

Một test payment idempotency 20 giây có thể quan trọng hơn 100 unit tests 0.01 giây. Nếu test đó chậm, tối ưu fixture/Testcontainers/recovery injection hoặc thiết kế smoke safety variant, không chuyển nó hoàn toàn sang weekly mà không có protection thay thế.

### 26.3. Reporting là phần của optimization

Nếu rerun flaky 10 lần làm tốn runner, giữ first-failure evidence giúp sửa lỗi gốc nhanh hơn. Nếu một suite có 20 tests fail cùng PostgreSQL startup issue, phân loại INFRA_FAILURE giúp tránh điều tra 20 assertions độc lập.

## 27. Triển khai chính sách theo giai đoạn, không bật path skip ngày đầu

Một team đang chạy mọi integration tests trên mọi PR có thể chuyển sang selective CI theo các bước:

### Giai đoạn A — Hiểu hệ thống hiện tại

- Inventory tests theo module, source sets, tags, Failsafe/Gradle discovery.
- Gắn critical business invariants và dependencies.
- Đo durations, flaky rate, Docker startup, resource usage.
- Kiểm JUnit XML và missing report policy.

### Giai đoạn B — Shadow selector

Chạy selector trên PR, ghi manifest affected lanes, **nhưng vẫn thực thi full suite**. So sánh predicted scope với những tests thực sự fail và các thay đổi code. Dùng shadow period để phát hiện false negatives trước khi cắt scope.

### Giai đoạn C — Affected + baseline với safe fallback

Bật affected scope trên PR khi classifier đủ tin cậy. Giữ always-on required gate; unknown/shared/build/schema changes chọn broad. Main/nightly vẫn full để có đối chứng.

### Giai đoạn D — Tinh chỉnh metrics và mở rộng

Theo dõi cases mà PR lane pass nhưng full main/nightly fail. Nếu mismatch vì thiếu affected mapping, cập nhật policy/tests; không ghi đó đơn thuần là “nightly flaky” khi có regression thực. Kiểm scheduled alert ownership, manual workflow permissions, release gate.

### 27.1. Chứng minh selector an toàn bằng dữ liệu

Có thể tính `selection_miss_rate` = số regression có thể phát hiện trong full suite nhưng đã bị PR selector bỏ qua / tổng regression được phát hiện, với lưu ý số liệu cần các runs cùng commit/setup phù hợp để tránh nhiễu. Mọi miss ở critical boundary cần triage và rule update, không coi nó là price acceptable mặc định.

### 27.2. Rollback policy cần đơn giản

Nếu selector mới gây skip nhầm, có feature flag để tạm quay về broad/full PR tests; không phải sửa nhiều YAML scattered across services. Lưu version policy/manifest cùng commit để biết một failure trước đây dùng selector rules nào.

## 28. Case study: PR đổi Flyway migration và Kafka event contract

Một PR có các files:

~~~text
src/main/resources/db/migration/V38__order_idempotency.sql
src/main/java/.../OrderOutboxPublisher.java
src/main/resources/schema/order-created.avsc
pom.xml
docs/order-architecture.md
~~~

Product requirement: “Lệnh tạo order với cùng idempotency key chỉ tạo một order; Kafka consumer đọc event mới tương thích schema cũ; API trả đúng order ID.”

### 28.1. Chọn theo thay đổi

| File | Rule | Lane |
| --- | --- | --- |
| Flyway migration | `DATABASE_MIGRATION` | DB + HTTP integration |
| Outbox publisher | `OUTBOX_WRITER` | Messaging/outbox |
| Avro schema | `EVENT_CONTRACT` | Producer/consumer compatibility |
| pom.xml | `BUILD_DEPENDENCY_CHANGE` | Broad/full fallback |
| docs | `DOCS` | Không làm hẹp scope đã chọn |

Nếu policy coi `pom.xml` là broad trigger, selection cuối không chỉ union vài tests mà là **broad/full**. Đừng để docs file biến cả PR thành docs-only bởi logic “bất kỳ docs changed → skip”.

Manifest:

~~~json
{
  "event": "pull_request",
  "refType": "merge_candidate",
  "changedPaths": 5,
  "reasonCodes": [
    "DATABASE_MIGRATION",
    "OUTBOX_WRITER",
    "EVENT_CONTRACT",
    "BUILD_DEPENDENCY_CHANGE"
  ],
  "scope": "broad",
  "fallback": false,
  "skip": false
}
~~~

### 28.2. Chạy tests theo causal order

1. Build compile/unit, verify XML/discovery.
2. Testcontainers PostgreSQL readiness và Flyway migrations thật.
3. Test tạo order với same idempotency key từ hai concurrent requests, assert một committed row/outbox intent.
4. Test publish/consume Kafka event với schema compatibility.
5. Test consumer idempotency/redelivery: một business effect dù attempts có thể hơn một.
6. Test HTTP GET/read projection tới expected version nếu thuộc contract.
7. Stop owned listeners/tasks, cleanup fixtures và upload reports.

Không nhất thiết toàn bộ chạy tuần tự; các tests độc lập có thể shard, nhưng shared topics/DB schema phải isolate.

### 28.3. Nếu một test fail

~~~text
OrderIdempotencyIT
expected one order for (tenant=T,key=K)
actual committed rows=2
outbox events=2
testRunId=X9
lanes=[db-it,http-it,messaging-it]
failureType=ASSERTION
report=target/failsafe-reports/...
~~~

Gate FAIL và retention giữ first-failure snapshot/trace. Không retry command vô ý làm count tăng và evidence khó hiểu. Nếu lỗi do Docker unavailable, báo INFRA_FAILURE riêng.

### 28.4. Nếu PR xanh nhưng nightly đỏ

So sánh cùng commit SHA và dependency versions. Nếu nightly phát hiện `OrderConsumerCompatibilityIT` mà PR selector đã skip, đó có thể là selection miss. Cập nhật impact rule và đưa test vào PR scope. Nếu nightly chạy broker version khác, có thể là compatibility regression cần matrix/release policy; không mặc định cả hai đều flaky.

## 29. Kiểm thử chính workflow CI bằng những tình huống lỗi

Một workflow CI là code có thể sai. Trước khi áp dụng branch protection/rulesets, rehearsal trong branch/repository thử hoặc pipeline simulator an toàn:

| Tình huống giả lập | Expected quality gate |
| --- | --- |
| Docs-only PR được policy cho skip | Gate SUCCESS + SKIPPED_APPROVED reason |
| Java source PR chọn affected tests | Tests chạy thật, XML không trống |
| Shared security library change | Broad/dependent security IT |
| Unknown changed path | Broad fallback hoặc selector FAIL |
| Missing base SHA | Selector không trả empty skip |
| Migration change | Flyway/DB IT chạy |
| Intentional failing JUnit test | Gate FAIL + report upload |
| Exception trong selector | Gate FAIL hoặc broad, không silent pass |
| Failsafe selected 0 tests | Gate FAIL (discovery) |
| Selected ITs đều @Disabled | Gate theo skip policy, không full PASS |
| Docker unavailable | INFRA_FAILURE, không PASS |
| JUnit XML missing | REPORTING_FAILURE theo policy |
| One matrix shard missing | Aggregate gate FAIL |
| Manual invalid scope | Validation FAIL trước shell |
| PR untrusted từ fork | Không cấp prod secrets |
| Merge group trigger | Required check xuất trên merge group ref |
| Scheduled nightly | Full scope độc lập changed paths |
| Scheduled run skipped/missed | Monitor/alert, không coi pass |
| CI cancel mid-test | Not pass, cleanup best-effort |
| Flaky first fail then rerun pass | Giữ first failure evidence |
| Artifact upload failed after test failure | Primary failure preserved |

### 29.1. Kiểm tên required check trong branch protection

Một ref có thể yêu cầu `integration-gate`. Sau khi đổi job name hoặc reusable workflow, branch protection vẫn có thể trỏ tên cũ. Test trên PR docs-only/affected/failed/merge-group để chắc required check có đúng tên và result. Không chỉ nhìn workflow UI “đã trigger”.

### 29.2. Intentional failure không được thành PASS

Thử trên rehearsal branch, không merge intentional failure vào main:

~~~text
Selected lane → failing assertion → runner nonzero
    → JUnit XML present
    → upload artifact always()
    → aggregate gate FAIL
    → branch protection blocks merge
~~~

Nếu XML xuất nhưng aggregate gate vẫn PASS, policy đã thiếu kết nối tới test outcome. Nếu runner crash trước report, aggregate gate cũng phải FAIL do missing result.

### 29.3. Test no-tests discovery

Trong sandbox, đổi profile/tag để Failsafe discover 0 classes; expected gate FAIL. Nếu workflow báo “BUILD SUCCESS” không có XML, selector/runner chưa đủ kiểm. Sửa `failIfNoTests`/Gradle fail-on-no-match và count/manifest validation.

## 30. Bài tập thực hành

### Bài 1 — PR chỉ sửa README

Repository yêu cầu check `integration-gate`. Workflow cấu hình `on.pull_request.paths=['src/**']`; PR docs-only làm check pending.

**Yêu cầu:** thiết kế always-on gate và skip reason.  
**Gợi ý:** trigger mọi PR; selector nhận DOCS_ONLY_APPROVED; gate xuất kết quả có lý do.

### Bài 2 — Thay common security library

Một PR sửa `common/security/AuthFilter.java`. Selector chỉ match `services/order/**`, nên không chạy order/payment/report security tests.

**Yêu cầu:** sửa impact map.  
**Gợi ý:** reverse dependency graph, shared config → broad/dependents; regression test selector.

### Bài 3 — PR nhiều commits

`git diff HEAD~1 HEAD` chỉ thấy README trong commit cuối, bỏ qua migration ở commit đầu.

**Yêu cầu:** chọn diff range và fallback.  
**Gợi ý:** merge-base/base-head SHA; fetch history; unknown → broad/fail.

### Bài 4 — Failsafe chạy 0 tests

Profile `ci-affected` chọn tag `db-it` nhưng tất cả tests đổi tên tag.

**Yêu cầu:** fail gate trước merge.  
**Gợi ý:** failIfNoTests, JUnit XML executed counts, selection manifest.

### Bài 5 — Pipeline Maven chạy phase thiếu

Team chạy `mvn integration-test`, Failsafe tests fail nhưng build chưa chạy goal `verify`.

**Yêu cầu:** giải thích lifecycle và sửa command.  
**Gợi ý:** `mvn verify` với Failsafe `integration-test` và `verify` goals.

### Bài 6 — Docker unavailable trên runner

Unit tests pass, Testcontainers fail startup.

**Yêu cầu:** phân loại và chọn evidence.  
**Gợi ý:** INFRA_FAILURE, Docker runtime/readiness, Testcontainers logs, no pass.

### Bài 7 — Nightly bị bỏ quên

Không có nightly run ba ngày nhưng không có email đỏ, team cho rằng full regression pass.

**Yêu cầu:** thiết kế missed-run monitor.  
**Gợi ý:** last completed timestamp/main SHA, schedule owner, alert.

### Bài 8 — Consumer chưa assigned trước send

Messaging IT flaky chỉ trên CI tải cao.

**Yêu cầu:** sửa readiness và lựa chọn lane.  
**Gợi ý:** listener assignment barrier, per-test topic/offset policy, messaging IT trên PR khi schema đổi và nightly full.

### Bài 9 — Tag recovery bị bỏ sót

Một class recovery có `@Tag("recovery-it")` nhưng tên không khớp Failsafe includes.

**Yêu cầu:** sửa build/selector.  
**Gợi ý:** includes/source set, assert actual executed count, profile convention.

### Bài 10 — Matrix thiếu một shard

Four-shard suite, shard-3 OOM trước khi tạo XML; aggregator chỉ tổng hợp ba shards.

**Yêu cầu:** thiết kế aggregate gate.  
**Gợi ý:** expected shards/jobs/manifest, missing report = failure.

### Bài 11 — Manual scope injection

Manual workflow cho người dùng nhập `SCOPE` và nhúng thẳng vào shell command.

**Yêu cầu:** giảm nguy cơ injection.  
**Gợi ý:** choice enum, env vars, quoting, case validation, no eval, least privilege.

### Bài 12 — PR untrusted cần Testcontainers

Contributor từ fork sửa `pom.xml`; CI muốn chạy Docker-in-Docker với AWS credentials staging.

**Yêu cầu:** thiết kế security boundary.  
**Gợi ý:** isolated runner, no staging secrets, minimal token, approved environment riêng.

### Bài 13 — Main đỏ sau merge

Các PR gates pass riêng, push main full IT fail vì hai merges xung đột Spring configuration.

**Yêu cầu:** thêm protection cho merge candidate.  
**Gợi ý:** merge queue/merge_group check, broad main verification, owner triage.

### Bài 14 — Quarantine payment critical test

`PaymentSafetyIT` flaky 1/20; team muốn bỏ khỏi mọi PR.

**Yêu cầu:** policy xử lý không mất safety coverage.  
**Gợi ý:** deterministic barrier, root cause, replacement coverage, quarantine owner/expiry.

### Bài 15 — Maven reactor downstream

`common-event-model` thay đổi. Pipeline chỉ chạy `mvn -pl :common-event-model -am verify`.

**Yêu cầu:** giải thích dependency direction.  
**Gợi ý:** reverse dependents, impacted consumer contract IT.

### Bài 16 — GitLab schedule khác MR

`rules:changes` chỉ kích trên MR; scheduled pipeline không có base diff như PR.

**Yêu cầu:** xây event matrix.  
**Gợi ý:** CI_PIPELINE_SOURCE schedule → full; MR → affected; web → validated scope.

### Bài 17 — Parallel Testcontainers overload

Tăng matrix 3 → 12 shards làm runtime tăng, Kafka startup timeout.

**Yêu cầu:** phân tích metrics và xử lý.  
**Gợi ý:** CPU/RAM/disk, bounded parallelism, context reuse an toàn và shard balance.

### Bài 18 — JUnit XML mất trên failure

Workflow upload report chỉ chạy khi bước test trước pass.

**Yêu cầu:** sửa reporting và missing report policy.  
**Gợi ý:** `if: always()`/`artifacts:when:always`, expected reports; lỗi upload không che failure.

### Bài 19 — Nightly phát hiện selection miss

Nightly cùng SHA tìm integration regression không chạy trên PR.

**Yêu cầu:** cập nhật risk map và telemetry.  
**Gợi ý:** selector shadow comparison, full vs affected, rule version và owner.

### Bài 20 — Release candidate gate

Một release gồm schema migration, Kafka serializer và Redis cache logic.

**Yêu cầu:** chọn full verification scope trước deploy.  
**Gợi ý:** full IT, migration compatibility, consumer contract, cache convergence, no-tests guard, XML/artifacts, approvals.

### Bài 21 — Branch protection check đổi tên

Team rename `integration-gate` thành `integration-validation`; branch protection vẫn đòi check cũ.

**Yêu cầu:** thiết kế migration procedure.  
**Gợi ý:** rehearsal check on PR/merge_group, update ruleset và never leave pending required check.

### Bài 22 — Không có nightly không có nghĩa success

Schedule bị tắt do repository inactive, pipeline dashboard xanh vì chỉ hiện last successful run của tuần trước.

**Yêu cầu:** báo cáo freshness.  
**Gợi ý:** last run scheduledAt/finishedAt/SHA, missed run indicator, owner alerts.

## 31. Checklist review cho CI integration test theo sự kiện

- [ ] Phân biệt event trigger, selection, execution và required gate.
- [ ] PR checks xuất kết quả cho mọi PR cần gate, kể cả docs-only.
- [ ] Docs-only skip có lý do được approve, không phải selector lỗi.
- [ ] Unknown changed paths/diff error không được silent skip.
- [ ] PR changed files tính đúng base/head/merge-base, không chỉ HEAD~1.
- [ ] Rename, deletion, generated schema/contract changes được phân loại.
- [ ] Shared libraries và reverse dependents được đưa vào impact map.
- [ ] Critical invariants có PR protection hoặc compensating policy rõ.
- [ ] Baseline smoke suite chạy khi phù hợp, không chỉ unit tests.
- [ ] Main push có integration scope rộng/đủ bảo vệ.
- [ ] Merge queue/merge_group events có required check đúng ref.
- [ ] Schedule cron UTC/timezone/cadence và owner rõ.
- [ ] Nightly/full có monitor cả failure và missed run.
- [ ] Weekly compatibility/recovery tests có risk cụ thể.
- [ ] Manual inputs validate enum, actor/ref/SHA được ghi.
- [ ] Manual workflows không bypass required gate ngoài policy.
- [ ] PR từ fork không lấy production/staging credentials.
- [ ] CI tokens/runner Docker permissions least privilege.
- [ ] Maven Surefire/Failsafe scopes không chồng hoặc bỏ lọt classes.
- [ ] Failsafe `verify` goal được chạy trên integration lane.
- [ ] Gradle Test task/source sets rõ; cache không che actual execution.
- [ ] JUnit tags, class naming và plugin includes khớp nhau.
- [ ] Đếm tests discovered/executed/skipped, phát hiện 0-tests green.
- [ ] Selector có unit tests và selection manifest/version.
- [ ] Sharding union selected classes đầy đủ, không mất shard.
- [ ] JUnit XML/artifact paths riêng module/lane/shard/run.
- [ ] Missing report/shard được phân loại, không tự gọi PASS.
- [ ] Testcontainers Docker runtime và dependency readiness được kiểm.
- [ ] PostgreSQL migrations/transactions/fixtures commit đúng.
- [ ] Kafka listener assignment/offset đồng bộ trước send khi cần.
- [ ] Redis/broker topic/tenant IDs riêng cho parallel tests.
- [ ] Spring TestContext cache và container lifecycle tương thích.
- [ ] Async workers dừng/settle trước cleanup, không late writes.
- [ ] Test failures giữ logs/snapshot có giới hạn và correlation ID.
- [ ] Diagnostics được redact và có retention/permissions.
- [ ] Infra/assertion/selector failures được phân biệt.
- [ ] Rerun giữ first failure evidence; quarantine có owner/expiry.
- [ ] Scheduled run không bị bỏ qua khi không có alert đỏ.
- [ ] Duration/resource metrics được đo trước tăng parallelism.
- [ ] New API/consumer/schema phải cập nhật impact map/coverage.
- [ ] Workflow rehearsal docs-only, unknown, fail, 0 tests, cancel.
- [ ] Required check name ổn định qua đổi workflow/reusable jobs.
- [ ] Tổng scope khớp với commit/risk đang bảo vệ.
- [ ] Gate không chuyển canceled/failed/skipped thành green giả.
- [ ] Release gate xem đủ broad/full reports và critical-invariant outcomes.
- [ ] Selector được bật ở shadow mode/tracked misses trước khi giảm coverage.
- [ ] Có fallback nhanh để quay về broad/full nếu selector skip nhầm.

## 32. Tổng kết

**Chạy integration test đúng lúc là một bài toán thiết kế quality gate, không đơn thuần là thêm bốn trigger vào YAML.** Thay đổi cần dẫn tới đúng tests theo module và dependency; nhánh PR/merge group/main có mục đích khác nhau; nightly/weekly lấp khoảng trống của selection có chủ đích; manual dispatch giúp điều tra nhưng không được trở thành bypass.

Một quy trình tin cậy gồm: **event → xác định ref/base/head → phân loại impact/risk → chọn baseline + affected/full suite → thực thi JUnit/Spring TestContext/Testcontainers → xác minh actual test discovery/execution → tổng hợp JUnit XML + evidence → đưa ra required gate có lý do → cleanup và monitoring**. Mỗi mốc phải có outcome rõ. Không biết thay đổi gì thì không skip; chọn test nhưng chạy 0 tests thì không pass; reporter thiếu hoặc container không ready không có nghĩa business correctness; full suite không chạy theo lịch thì sự im lặng không phải màu xanh.

Bắt đầu bằng ma trận PR/main/lịch/manual cùng critical-invariant map; đưa selector vào shadow mode trước tối ưu; bảo vệ least-privilege runner và test-owned dữ liệu; đo flakiness, startup, resource cost và selection misses. JUnit XML, CI status và bounded diagnostics phải giúp đội ngũ biết **test nào thực sự chạy, vì sao được chọn, assertion nào được bảo vệ và kết quả có đáng tin không**.

Mục tiêu cuối cùng không phải pipeline ngắn nhất hay nhiều biểu tượng xanh nhất, mà là **phản hồi đủ nhanh để phát triển và đủ đáng tin để ngăn regression tại các ranh giới API, database, messaging, cache và phụ thuộc bên ngoài**.
