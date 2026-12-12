# Đối chiếu test dự kiến với test được phát hiện và thực thi

## 1. Một pipeline xanh có thể chưa chạy đủ integration tests

Một nhóm phát triển Spring Boot dự kiến CI phải chạy 70 kịch bản integration test: 25 kịch bản REST API, 20 kịch bản PostgreSQL, 15 kịch bản Kafka và 10 kịch bản gọi HTTP service bên ngoài. Sau một thay đổi build script, pipeline vẫn xanh trong 2 phút, nhanh hơn hẳn tuần trước. Báo cáo JUnit XML chỉ ghi 43 test cases. Không có test nào thất bại. Liệu đó là cải thiện hiệu năng hay một nửa bộ kiểm thử không được chạy?

Một pipeline **pass không chứng minh tất cả test dự kiến đã được phát hiện hoặc thực thi**. Các kịch bản có thể vắng mặt vì sai source set, pattern chọn class, thiếu JUnit engine, sai Maven lifecycle, tag filter, `@Disabled`, dynamic tests chỉ được tạo lúc chạy, Gradle task `UP-TO-DATE`, CI shard thiếu hoặc report chưa được gom. Một số đã bắt đầu nhưng bị abort, timeout hoặc process crash trước khi ghi kết quả. Các vấn đề này thuộc **độ tin cậy của bằng chứng kiểm thử**, không chỉ kết quả pass/fail của mã nghiệp vụ.

Bài **“Đối chiếu test dự kiến với test được phát hiện và thực thi”** thuộc chương **CI và báo cáo**, nằm trong mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mô-đun hướng dẫn thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài, với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test ổn định trên CI.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt rõ **test dự kiến**, **test được discover**, **test được khởi chạy**, **test kết thúc**, và **test được ghi nhận trong report**.
2. Thiết kế inventory/manifest có kịch bản, owner, suite, boundary và tiêu chí tối thiểu.
3. Cấu hình JUnit Jupiter, Gradle và Maven để giảm nguy cơ test bị loại âm thầm.
4. Phát hiện tình huống “không tìm thấy test” mà pipeline vẫn xanh.
5. Phân loại pass, failure, skipped, aborted và tests không xuất hiện trong report.
6. Đối chiếu nhiều tasks, forks, modules và CI shards mà không đếm trùng.
7. Dùng JUnit Platform test plan/listener và JUnit XML đúng giới hạn của mỗi nguồn.
8. Đặt acceptance gate đủ mạnh cho integration test trên PostgreSQL, Kafka, API và HTTP boundaries.
9. Xây dựng quy trình triage khi số test thực thi lệch kế hoạch.

## 2. Năm tập hợp khác nhau trong vòng đời test

Một CI run có ít nhất năm tập hợp cần phân biệt:

- **E — Expected (dự kiến):** danh sách kịch bản/test mà nhóm đã cam kết phải kiểm tra trong pipeline và scope hiện tại. Nguồn thường là test inventory/manifest đã được review.
- **D — Discovered (được phát hiện):** các test descriptors mà JUnit Platform engine hoặc framework test tìm thấy theo classpath, selectors và filters được cấu hình.
- **S — Started (đã bắt đầu):** các test executions thật sự được runner khởi chạy.
- **F — Finished (đã có kết cục):** các test executions đã hoàn tất với trạng thái success, failure hoặc aborted; một test bị skipped thường không có execution start.
- **R — Reported (được báo cáo):** các kết quả được ghi nhận vào artifacts/reporting system và thực sự liên kết với đúng CI run.

~~~mermaid
flowchart LR
    E["Expected inventory E"] --> RECON["Reconciliation gate"]
    SRC["Test source + classpath"] --> DISC["JUnit Platform discovery D"]
    DISC --> FIL["Selection, filters, conditions"]
    FIL --> RUN["Started S"]
    RUN --> FIN["Finished F"]
    FIN --> XML["JUnit XML / execution events R"]
    XML --> RECON
    RECON --> DEC{"Complete and credible?"}
    DEC -->|"Yes"| GREEN["Accept CI evidence"]
    DEC -->|"No"| GAP["Fail or investigate gap"]
~~~

Không phải mọi kịch bản dự kiến tương ứng đúng một JUnit invocation:

- Một `@ParameterizedTest` có thể tạo nhiều executions từ một method.
- Một `@RepeatedTest` có thể tạo nhiều lần chạy.
- Một `@TestFactory` có thể đăng ký dynamic tests **trong lúc thực thi factory**, sau discovery ban đầu.
- `@Nested` và container descriptors có thể xuất hiện trong test plan nhưng không phải executable test cases.
- `@Disabled`/execution conditions có thể khiến test được biết đến nhưng không khởi chạy.
- Một test có thể được thực thi trong task khác với task định tính là integration suite.

Vì vậy, trước khi tính chênh lệch phải xác định **đơn vị đếm**: business scenario ID, JUnit test descriptor, method, invocation hay execution attempt.

## 3. Tại sao test dự kiến không bằng số method có `@Test`?

Giả sử yêu cầu nghiệp vụ “đặt đơn vượt hạn mức trả HTTP 422, không ghi DB và không phát Kafka event”. Nhóm viết một test:

~~~java
@Tag("integration")
@Test
@DisplayName("IT-ORDER-017: Over-limit request has no side effect")
void rejectsOverLimitWithoutPersistingOrPublishing() {
    // Gửi HTTP thật đến ứng dụng, kiểm tra DB/Kafka thật.
}
~~~

Đây là **một kịch bản theo inventory**, có thể gồm ba assertions/ba boundaries. Ngược lại một `@ParameterizedTest` cho 12 loại hạn mức có thể tạo 12 invocations, nhưng chỉ đại diện cho một requirement family hoặc 12 business cases tùy cách team định nghĩa.

### Đề xuất ba cấp định danh

| Cấp | Ví dụ | Dùng cho |
| --- | --- | --- |
| Requirement/scenario ID | `IT-ORDER-017` | Truy vết điều phải kiểm tra |
| Test implementation reference | `OrderLimitIT#rejectsOverLimitWithoutPersistingOrPublishing` | Định vị mã |
| Execution identity | Engine unique ID + invocation context + CI run/shard/attempt | Đối chiếu executions và duplicates |

Tên hiển thị giúp người đọc hiểu test, nhưng có thể đổi vì refactor hoặc parameter display names. JUnit Platform unique ID rất hữu ích để nhận diện descriptor **trong cùng một discovery/execution plan**, nhưng không nên tự mặc định là khóa bền giữa mọi lần đổi JUnit version, tham số hoặc cấu trúc class. Scenario ID trong inventory là định danh nghiệp vụ bền hơn nếu được quản lý rõ.

### Quy tắc đối soát

Một requirement có thể ánh xạ sang nhiều tests, và một test có thể kiểm chứng nhiều requirements. Đừng tạo phép bằng một-một tùy tiện. Hãy ghi quan hệ:

~~~text
Scenario IT-ORDER-017
  → primary implementation: OrderLimitIT#rejectsOverLimitWithoutPersistingOrPublishing
  → owning suite: integrationTest
  → boundaries: API, PostgreSQL, Kafka
  → required for PR: yes
  → minimum execution: at least one completed invocation
~~~

Nếu một test được phát hiện nhưng không có các assertions về DB/Kafka như cam kết, đối soát số lượng **không** tự xác nhận chất lượng scenario. Cần kết hợp review nội dung test và boundary coverage ở quy trình kiểm định chuyên môn.

## 4. Bảng phân loại lệch: expected, discovered, started, finished, reported

Giả sử chuẩn hóa được test identities vào cùng một không gian ánh xạ, các chênh lệch cơ bản:

| Chênh lệch | Ý nghĩa ban đầu | Hướng điều tra |
| --- | --- | --- |
| `E \ D` | Dự kiến nhưng không được discover | Source set, selectors, engines, naming, tag/filter |
| `D \ E` | Discover được nhưng không có trong inventory | Test mới chưa đăng ký, nhầm suite, stale manifest |
| `D \ S` | Có descriptor nhưng không khởi chạy | Disabled, conditions, filter lúc execution, parent skip |
| `S \ F` | Đã bắt đầu nhưng chưa có terminal outcome | Process crash, hard kill, lỗi reporter, incomplete run |
| `F \ R` | Runner kết thúc nhưng reporting thiếu | Artifact upload, report parsing, overwritten XML, shard missing |
| `R \ F` | Report ghi test không có execution của run này | Stale artifacts, merge nhầm run, caching, duplicate files |
| Duplicate in R | Cùng case xuất hiện nhiều lần không phân biệt attempt | Retries, shards trùng, report merge sai |

Các biểu thức trên là **mô hình logic**, không phải công thức áp thẳng cho raw JUnit XML. `D` chứa engine descriptors, `E` chứa scenario IDs; cần mapping trước. `S` và `F` có thể chứa nhiều execution attempts cho một scenario; phải chuẩn hóa unit và giữ attempt metadata.

### Một số đẳng thức không được suy đoán

- `|E| = |D|` **không** chứng minh mọi expected scenario chạy đúng.
- `|D| = |R|` **không** chứng minh tất cả đã hoàn tất thành công.
- `R có 0 failures` **không** chứng minh `D` không rỗng.
- `R có 100 tests` **không** chứng minh đúng 100 scenarios, vì parameterized/repeated tests và retries.
- `test task SUCCESS` **không** chứng minh task đã thực thi code ở run này nếu outcome là up-to-date/cache hoặc task không có tests.

Điều cần thiết là **đủ test và đúng danh tính**, sau đó mới kiểm tra outcome.

## 5. Một test inventory làm nguồn chuẩn của E

Team nên duy trì danh sách kịch bản dự kiến **độc lập khỏi report của chính runner**. Nếu dùng số test lần chạy trước làm số dự kiến của lần sau, một lần discovery lỗi có thể làm chuẩn bị co lại mà không ai nhận ra.

Ví dụ manifest minh họa:

~~~yaml
version: 1
module: VALIDATION_TESTING_SCOPE_INTEGRATION_TEST
suite: integrationTest
scenarioUnits:
  - id: IT-ORDER-017
    owner: order-team
    requirement: reject-over-limit-without-side-effects
    implementation: com.acme.orders.OrderLimitIT#rejectsOverLimit
    boundaries: [http, postgres, kafka]
    requiredOn: [pull-request, main]
    minimumCompleted: 1
    allowSkipped: false

  - id: IT-PAYMENT-004
    owner: payment-team
    requirement: timeout-does-not-double-charge
    implementation: com.acme.payment.PaymentRetryIT#timeoutIsIdempotent
    boundaries: [http-stub, postgres]
    requiredOn: [main]
    minimumCompleted: 1
    allowSkipped: false
~~~

Đây là **schema do nhóm tự định nghĩa**, không phải file do JUnit tạo sẵn. Ứng dụng có thể dùng YAML/JSON/CSV/database để quản lý. Những trường quan trọng:

- **Scenario ID ổn định** và mô tả hợp đồng nghiệp vụ.
- **Owner** chịu trách nhiệm khi test không còn được phát hiện.
- **Expected suite/profile** (PR, main, nightly hoặc manual).
- **Implementation mapping** đến test class/method/invocation family.
- **Required boundary** để không nhầm một mocked unit test với integration test.
- **Minimum completion** và policy đối với skipped/aborted.
- **Lifecycle status** nếu scenario được retire/replace theo review.

Không tự thêm scenarios khi report xuất hiện class mới rồi lập tức coi chúng đã được review. Ngược lại, manifest lỗi thời cũng phải được sửa trong pull request có lý do, không giữ “golden count” bất biến.

## 6. Xác định phạm vi E theo pipeline thực tế

Một dự án có các suites khác nhau:

| Pipeline | Dự kiến chạy | Có thể không chạy |
| --- | --- | --- |
| Local fast feedback | Unit tests và selected integration | Các reliability tests nặng |
| Pull request | Unit + integration smoke + database/message contract | Long-running chaos/sandbox tests |
| Main branch | Full integration suite, migration tests | Một số external sandbox flows theo policy |
| Nightly | Retry/fault/rebalance/rebuild scenarios | Tests chỉ cho phép run thủ công |
| Release | Full risk-based verification + reports | Tests được quarantine có phê duyệt |

Nếu test `IT-PAYMENT-004` chỉ bắt buộc trên main nhưng đang chạy PR, nó không nên bị báo missing expected của PR. Đồng thời, đừng thay `E` sau khi nhìn vào test reports để làm pipeline xanh; scope dự kiến phải được xác lập từ workflow/branch policy **trước lúc execution**.

### Manifest theo environment

Một test phụ thuộc Docker có thể không chạy trên runner không hỗ trợ Testcontainers; nếu đó là một integration gate bắt buộc, pipeline phải báo thiếu capability hoặc fail/điều phối sang runner phù hợp, không âm thầm skip rồi ghi nhận gate pass. Environment-specific exclusions phải minh bạch và có owner.

## 7. Test discovery thực sự diễn ra như thế nào?

Với JUnit Platform, quá trình khái quát:

~~~mermaid
flowchart TD
    SRC["Source/test classes"] --> BUILD["Compile + test runtime classpath"]
    BUILD --> LAUNCHER["JUnit Platform Launcher"]
    LAUNCHER --> ENG["Test engines"]
    ENG --> SEL["Selectors + discovery filters"]
    SEL --> PLAN["Discovered TestPlan"]
    PLAN --> EXEC["Execution conditions + scheduling"]
    EXEC --> RES["Execution events/results"]
    RES --> REP["JUnit XML/HTML/CI reports"]
~~~

Các lý do test không xuất hiện:

1. File không được compile vào test source set.
2. Test class nằm ngoài task classpath.
3. Build tool filter loại class/method.
4. Không có JUnit Jupiter engine tương ứng.
5. Class/method không được engine xem là test; thiếu annotation, visibility/extension lỗi, cấu trúc nested sai.
6. Tag/exclude filter loại tests.
7. Một task khác mới là task dành cho integration tests nhưng CI không gọi nó.
8. Launcher/engine version không tương thích.
9. Module hoặc shard không được CI matrix chọn.
10. Discovery exception khiến plan không đầy đủ hoặc task thất bại trước reporting.

**Quan trọng:** JUnit Platform discovery không nhất thiết biết mọi invocation của dynamic tests, bởi chúng có thể được tạo khi `@TestFactory` chạy. Do đó “số tests trong initial TestPlan” khác “số runtime registrations/executions” ở những suites có dynamic tests.

## 8. JUnit Jupiter: các annotation ảnh hưởng số lượng và trạng thái

### 8.1. Test thường

~~~java
@Tag("integration")
class OrderRepositoryIT {

    @Test
    void persistsOrderIntoPostgres() {
        // Sử dụng PostgreSQL thật.
    }
}
~~~

Nếu test engine được load, task bao gồm class và filters khớp, method này thường xuất hiện như một test descriptor và sẽ được khởi chạy nếu không có điều kiện skip/disable.

### 8.2. Disabled không bằng absent

~~~java
@Disabled("Pending migration to new schema")
@Test
void readsLegacySchema() {
    // Không được chạy khi điều kiện disabled còn hiệu lực.
}
~~~

Test được biết đến nhưng bị skip là khác với test không discover được. Trong báo cáo, cần ghi **lý do** và policy:

- Nếu test bắt buộc phải chạy ở PR, `@Disabled` phải làm reconciliation gate fail (hoặc có waiver chính thức với thời hạn).
- Nếu test tạm quarantine, gắn owner, incident ID, expiry và luồng phục hồi.
- Một test disabled không được tính là "đã được kiểm thử thành công".

### 8.3. Assumption abort khác với assertion fail

~~~java
@Test
void requiresExternalFeatureFlag() {
    Assumptions.assumeTrue(featureAvailable());
    // Các assertions tiếp theo chỉ chạy nếu assumption đúng.
}
~~~

Assumption không đạt thường tạo trạng thái **aborted**, không phải failure của assertion và cũng không phải successful coverage. Với mandatory integration gate, aborted cần được báo cáo riêng và xem như chưa chứng minh behavior.

### 8.4. Parameterized, repeated và dynamic tests

~~~java
@ParameterizedTest(name = "amount={0}")
@ValueSource(ints = {0, 1, 100, 1000})
void validatesAmount(int amount) {
    // Một method nhưng nhiều invocations.
}
~~~

Một method có thể tạo bốn executions. `@RepeatedTest(20)` cũng có nhiều invocations. `@TestFactory` có thể đăng ký dynamic children khi chạy. Khi đối soát, dùng inventory mapping theo **scenario family** hoặc khai báo rõ expected invocations, thay vì so trực tiếp method count với JUnit XML testcase count.

### 8.5. Nested và container descriptors

`@Nested` tạo test containers theo cây; container nodes không phải test leaves. Nếu đếm mọi `TestIdentifier` của TestPlan, số lượng sẽ phình vì classes, nested containers và template nodes. Chỉ đếm `isTest()` khi muốn số test descriptors và theo dõi dynamic registrations riêng.
## 9. Gradle: bảo đảm task integrationTest tồn tại và thực sự được gọi

Một dự án Spring Boot dùng Gradle có thể có unit tests và integration tests nằm chung `src/test/java` nhưng tách theo quy ước class tên `*IT`. Ví dụ cấu hình Groovy DSL dưới đây minh họa cách tách hai test tasks **cùng một compiled test source set**:

~~~groovy
plugins {
    id 'java'
}

tasks.named('test', Test) {
    useJUnitPlatform()
    filter {
        excludeTestsMatching '*IT'
    }
    reports {
        junitXml.required = true
        html.required = true
    }
}

tasks.register('integrationTest', Test) {
    description = 'Run integration test classes with the IT suffix'
    group = 'verification'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform()

    filter {
        includeTestsMatching '*IT'
    }

    shouldRunAfter(tasks.named('test'))

    reports {
        junitXml.required = true
        html.required = true
    }
}
~~~

Nếu muốn `check` luôn yêu cầu integration tests, có thể liên kết:

~~~groovy
tasks.named('check') {
    dependsOn(tasks.named('integrationTest'))
}
~~~

**Cần hiểu đúng:** `shouldRunAfter` chỉ là ưu tiên thứ tự khi cả hai tasks được đưa vào task graph; nó **không** làm task `integrationTest` tự chạy. `dependsOn` hoặc việc gọi task trong CI mới đưa task đó vào graph. Trong dự án thực, có thể dùng source set `src/integrationTest/java` hoặc JVM Test Suite plugin thay cho naming suffix; nguyên tắc đối soát vẫn là xác nhận task và runtime classpath đúng.

### 9.1. Không lẫn compile/discover và execute

Một class `OrderFlowIT` có thể compile thành công mà không được test task chọn. Ngược lại một class ở `src/integrationTest/java` sẽ không được `test` source set thông thường compile/run nếu không có cấu hình bổ sung. Test inventory cần ghi target task/source set để khi thiếu test biết phải kiểm tra ở đâu.

### 9.2. Chạy cả hai tasks, không dựa vào tên `build` hay `test` theo thói quen

Ví dụ một CI stage cần cả unit và integration suites:

~~~bash
./gradlew clean test integrationTest --continue
~~~

`--continue` yêu cầu Gradle tiếp tục chạy các tasks độc lập có thể chạy được sau một failure, giúp thu được thêm report. Nó **không** biến pipeline thành pass: nếu test tasks fail thì build vẫn phải báo lỗi cuối. Trong dự án khác, task `check` có thể đã bao gồm cả hai; phải xác nhận task graph thực tế thay vì giả định.

### 9.3. Không có tests đôi khi vẫn trả build success

Một test task bị loại toàn bộ candidates vì filters/compilation có thể kết thúc thành công hoặc chỉ báo “no tests” tùy Gradle version/configuration. Một số versions có cơ chế fail khi không discover được tests, nhưng không được coi đó là biện pháp duy nhất áp dụng cho mọi dự án. **Post-run reconciliation gate** nên fail nếu task integration bắt buộc có 0 tests executed hoặc các scenarios trong inventory không xuất hiện.

### 9.4. Exclusion được review, không nhân bản tùy tiện

Một class có thể bị loại bởi:

- `filter.includeTestsMatching` / `excludeTestsMatching`.
- Class-file includes/excludes của `Test` task.
- JUnit tag filters.
- `-D...` hoặc Gradle `--tests` chỉ chọn subset.
- Build profile/CI branch condition.
- Test engine/provider hoặc discovery error.

Danh sách filters cần được log/chụp vào CI metadata. Nếu một PR thêm `excludeTestsMatching('*KafkaIT')` để sửa pipeline đỏ, expected inventory cũng phải báo missing thay vì chấp nhận âm thầm.

## 10. Maven: Surefire và Failsafe là hai pha khác nhau

Trong dự án Maven Java/Spring, phổ biến:

- **Surefire** chạy unit test ở phase `test`.
- **Failsafe** chạy integration tests ở phase `integration-test` và xác nhận kết quả ở phase `verify`, khi plugin được cấu hình/bind phù hợp.

Một cấu hình minh họa:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <configuration>
        <excludes>
          <exclude>**/*IT.java</exclude>
        </excludes>
      </configuration>
    </plugin>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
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
        </includes>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

Phiên bản plugin/engine dependencies cần được quản lý bằng project/pluginManagement để đảm bảo reproducibility. Các patterns ở đây chỉ minh họa quy ước `*IT`; hãy kiểm tra pattern include thực tế và cách Failsafe nhận test classes trong dự án.

### 10.1. Vì sao `mvn test` có thể không chạy integration tests?

Lệnh:

~~~bash
mvn -B test
~~~

dừng ở phase `test`, không chạy `integration-test`/`verify`. Nếu inventory bắt buộc Failsafe integration tests nhưng CI chỉ gọi lệnh này, pipeline có thể xanh dù không chạy một bài integration test nào. Lệnh phổ biến để chạy đến verify:

~~~bash
mvn -B verify
~~~

Với Maven multi-module, còn phải kiểm tra reactor/module selection: một module chứa integration tests có thể bị bỏ qua bởi `-pl`, profile không active hoặc condition của CI.

### 10.2. Không gộp báo cáo Surefire và Failsafe mà quên source

Theo cấu hình mặc định phổ biến, XML có thể nằm tại:

~~~text
target/surefire-reports/TEST-*.xml
target/failsafe-reports/TEST-*.xml
~~~

Nên ghi mỗi report thuộc module/task nào, không chỉ cộng tổng `tests`. Nếu Surefire và Failsafe cùng chạy một class vì includes/excludes sai, tổng testcases tăng nhưng không có nghĩa độ phủ kịch bản tăng.

### 10.3. Phát hiện empty suite là trách nhiệm riêng

Một Maven build pass ở `verify` chưa đủ nếu Failsafe không phát hiện các tests quan trọng. Tùy plugin version/configuration, có các option fail-if-no-tests hoặc các check tương ứng, nhưng vẫn cần assertion độc lập đối chiếu inventory vì “có chạy ít nhất một test” không chứng minh chạy **đủ test dự kiến**.

## 11. JUnit Platform TestPlan: đo discovery tại nguồn

JUnit Platform Launcher có thể tạo `TestPlan` trước khi thực thi. Điều này hữu ích để phát hiện “tests không xuất hiện trong test engine” trước khi nhìn report XML.

Ví dụ Java (JUnit Platform Launcher API, package/import phù hợp version đang dùng):

~~~java
import static org.junit.platform.engine.discovery.DiscoverySelectors
    .selectPackage;

import org.junit.platform.launcher.Launcher;
import org.junit.platform.launcher.LauncherDiscoveryRequest;
import org.junit.platform.launcher.TestIdentifier;
import org.junit.platform.launcher.TestPlan;
import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;
import org.junit.platform.launcher.core.LauncherFactory;

public final class JUnitDiscoveryAudit {

    public static void main(String[] args) {
        LauncherDiscoveryRequest request =
            LauncherDiscoveryRequestBuilder.request()
                .selectors(selectPackage("com.acme.integration"))
                .build();

        Launcher launcher = LauncherFactory.create();
        TestPlan plan = launcher.discover(request);

        long initialTests = plan.countTestIdentifiers(
            TestIdentifier::isTest
        );

        if (initialTests == 0) {
            throw new IllegalStateException(
                "No integration tests discovered"
            );
        }

        System.out.println(
            "initialDiscoveredTestDescriptors=" + initialTests
        );
    }
}
~~~

**Quan trọng:** mã trên chỉ hữu ích khi chạy với **đúng runtime classpath, engines, selectors và filters** như task integration thật. Chạy một launcher tự viết với selectors khác rồi so count với Gradle có thể tạo sai lệch giả. `TestPlan` ban đầu không luôn chứa các dynamic children mà `@TestFactory` tạo trong execution.

### 11.1. Không đếm containers như test cases

`TestPlan` có engine roots, classes, nested classes, template nodes và executable tests. `countTestIdentifiers(TestIdentifier::isTest)` giúp tránh đếm container descriptors nếu mục tiêu là test descriptors. Nhưng nếu cần business scenario coverage, vẫn cần mapping sang inventory; không có phép suy một-một mặc định.

### 11.2. Test classes không load cũng cần được phát hiện

Một launcher chỉ discover `com.acme.integration` không phát hiện class lạc sang package `com.acme.legacy.it`. Inventory sẽ phát hiện thiếu mapping đó nếu có reference rõ. Phần auditing tốt nhất chạy **trong chính build/test task hoặc cùng configuration** chứ không tạo một test topology song song khác.

## 12. Theo dõi discovery, start, finish và skip bằng TestExecutionListener

JUnit XML có thể báo testcases/outcomes, nhưng không luôn cho biết mọi descriptor **đã discover mà không được khởi chạy**. Để đối soát sâu, có thể gắn một JUnit Platform `TestExecutionListener` vào test launcher.

### 12.1. Listener thread-safe minh họa

~~~java
import java.util.Set;
import java.util.Map;
import java.util.HashSet;
import java.util.concurrent.ConcurrentHashMap;

import org.junit.platform.engine.TestExecutionResult;
import org.junit.platform.launcher.TestExecutionListener;
import org.junit.platform.launcher.TestIdentifier;
import org.junit.platform.launcher.TestPlan;

public final class IntegrationExecutionAuditListener
        implements TestExecutionListener {

    private final Set<String> discovered =
        ConcurrentHashMap.newKeySet();

    private final Set<String> dynamic =
        ConcurrentHashMap.newKeySet();

    private final Set<String> started =
        ConcurrentHashMap.newKeySet();

    private final Set<String> skipped =
        ConcurrentHashMap.newKeySet();

    private final Map<String, TestExecutionResult.Status> finished =
        new ConcurrentHashMap<>();

    @Override
    public void testPlanExecutionStarted(TestPlan plan) {
        for (TestIdentifier root : plan.getRoots()) {
            for (TestIdentifier id : plan.getDescendants(root)) {
                if (id.isTest()) {
                    discovered.add(id.getUniqueId());
                }
            }
        }
    }

    @Override
    public void dynamicTestRegistered(TestIdentifier id) {
        if (id.isTest()) {
            dynamic.add(id.getUniqueId());
        }
    }

    @Override
    public void executionStarted(TestIdentifier id) {
        if (id.isTest()) {
            started.add(id.getUniqueId());
        }
    }

    @Override
    public void executionSkipped(TestIdentifier id, String reason) {
        if (id.isTest()) {
            skipped.add(id.getUniqueId());
        }
    }

    @Override
    public void executionFinished(
            TestIdentifier id, TestExecutionResult result) {
        if (id.isTest()) {
            finished.put(id.getUniqueId(), result.getStatus());
        }
    }

    @Override
    public void testPlanExecutionFinished(TestPlan plan) {
        Set<String> known = new HashSet<>(discovered);
        known.addAll(dynamic);

        Set<String> notStarted = new HashSet<>(known);
        notStarted.removeAll(started);
        notStarted.removeAll(skipped);

        long successful = finished.values().stream()
            .filter(s -> s == TestExecutionResult.Status.SUCCESSFUL)
            .count();

        long failed = finished.values().stream()
            .filter(s -> s == TestExecutionResult.Status.FAILED)
            .count();

        long aborted = finished.values().stream()
            .filter(s -> s == TestExecutionResult.Status.ABORTED)
            .count();

        System.out.printf(
            "discoveredInitial=%d dynamic=%d started=%d " +
            "finished=%d successful=%d failed=%d aborted=%d " +
            "skipped=%d unexplainedNotStarted=%d%n",
            discovered.size(), dynamic.size(), started.size(),
            finished.size(), successful, failed, aborted,
            skipped.size(), notStarted.size()
        );
    }
}
~~~

### 12.2. Đăng ký listener với launcher của test runner

Có thể dùng ServiceLoader bằng file resources:

~~~text
src/test/resources/META-INF/services/org.junit.platform.launcher.TestExecutionListener
~~~

Nội dung file:

~~~text
com.acme.testing.IntegrationExecutionAuditListener
~~~

Nếu runner/build tool khởi tạo Launcher với auto-registration theo JUnit Platform version đang dùng, listener có thể nhận events. Cũng có thể đăng ký trực tiếp vào Launcher khi dùng custom runner. **Cần kiểm chứng listener thực sự được gọi**; chỉ để class trong test classpath không tự bảo đảm instrumentation hoạt động trong mọi môi trường.

### 12.3. Giới hạn listener mẫu

- Đây là probe **trong một Launcher execution/JVM**, chưa phải cơ chế lưu kết quả tổng hợp qua nhiều forks/shards.
- Nó chỉ in số lượng; cần ghi manifest JSON/JSONL có run ID, task, engine, unique ID, source, status và attempt để đối soát danh tính.
- Container bị skipped có thể kéo theo nhiều child tests không nhận callbacks giống một test trực tiếp; xử lý propagation theo semantics JUnit version đang dùng.
- Test dynamic có thể đăng ký lúc execution, không nên so `initialDiscovered` và total executions một-một.
- Một hard kill có thể khiến `testPlanExecutionFinished` không chạy; reconciliation phải kiểm tra dấu hiệu task/run completed riêng và missing reports.
- Nhiều test threads có thể phát events đồng thời; `ConcurrentHashMap` và concurrent sets tránh data races trong sample, nhưng ghi artifacts thật cần synchronization/atomic file creation.
- Không log full raw arguments nếu display names chứa PII, credentials hoặc payload nhạy cảm.

Một reporting pipeline production nên emit **per-test event records**, không chỉ summary count, để giải thích chính xác test nào mất.

## 13. JUnit XML báo được gì và không báo được gì?

JUnit XML là định dạng trao đổi phổ biến giữa Gradle/Maven và CI platforms. Ví dụ report đơn giản:

~~~xml
<testsuite name="OrderApiIT" tests="3" failures="1"
           errors="0" skipped="1" time="1.52">
  <testcase classname="com.acme.orders.OrderApiIT"
            name="createsOrder" time="0.30"/>
  <testcase classname="com.acme.orders.OrderApiIT"
            name="rejectsInvalidOrder" time="0.11">
    <failure message="Expected 422 but got 500"/>
  </testcase>
  <testcase classname="com.acme.orders.OrderApiIT"
            name="requiresUnavailableFeature" time="0.00">
    <skipped message="Feature disabled"/>
  </testcase>
</testsuite>
~~~

Có thể biết: report ghi ba testcase entries, một failure, một skipped; nhưng không thể kết luận:

- Có bao nhiêu test dự kiến ban đầu? XML không có inventory.
- Có test nào bị loại ngay tại discovery? Thường không.
- Test skipped là `@Disabled` hay aborted assumption? Cách mapping phụ thuộc reporter.
- Đã có event runtime dynamic được đăng ký nhưng process chết trước write report không?
- Report thuộc commit/run nào nếu không có metadata đi kèm?
- `tests=3` có phải ba business scenarios độc lập hay ba invocations của một parameterized method?

### 13.1. Đếm từ testcase entries thay vì tin tuyệt đối testsuite attributes

Các report producers có thể dùng XML schemas/fields khác nhau. `<testsuites>` có thể lồng `<testsuite>`, và totals ở root/child có thể chứa duplicate aggregates. Khi viết comparator, parse `<testcase>` entries theo report source, đừng cộng cả attributes parent và child rồi nhân đôi.

### 13.2. Aborted, skipped và failure cần mapping rõ

JUnit Platform distingue `SUCCESSFUL`, `FAILED` và `ABORTED` ở execution result; skipped được báo bằng event riêng. JUnit XML của một runner có thể chuyển aborted thành skipped hoặc một status khác; phải xác minh format của Gradle/Maven version thực dùng. Nếu một scenario bắt buộc, gate không được coi aborted/skipped là đã được chứng minh thành công.

### 13.3. Report XML không phải bằng chứng task đã chạy trong run hiện tại

Một thư mục `build/test-results` cũ còn tồn tại, hoặc Gradle task `UP-TO-DATE`/`FROM-CACHE` phục hồi reports, có thể làm XML xuất hiện mà test methods **không thực thi mới** trong CI run đó. Đôi khi reuse cached test results là lựa chọn kỹ thuật hợp lệ nếu policy cho phép, nhưng với integration gates cần xác minh dependencies thật và freshness, hãy phân biệt rõ `executed now`, `reused certified result` và `no evidence`.
## 14. Xây dựng comparator tối thiểu từ expected inventory và JUnit XML

Một bước đầu thực dụng là yêu cầu các integration test classes bắt buộc phải xuất hiện trong XML và không có kết quả fail/skip. Cách này **chỉ đối soát ở cấp class được reported**, không thay thế JUnit discovery listener hoặc scenario-level mapping.

### 14.1. Manifest kiểm tra ở cấp class

~~~json
{
  "suite": "integrationTest",
  "requiredClasses": [
    "com.acme.orders.OrderApiIT",
    "com.acme.orders.OrderRepositoryIT",
    "com.acme.messaging.OrderEventsIT",
    "com.acme.http.PaymentClientIT"
  ]
}
~~~

Manifest này là một projection đơn giản từ inventory đầy đủ (`E`). Nếu một class có bốn tests nhưng report chỉ ghi một test case, bước kiểm tra class-level sẽ không phát hiện ba methods còn thiếu. Hãy coi đây là **guard mức tối thiểu**; để bắt missing scenario phải dùng stable scenario IDs và execution audit.

### 14.2. Python comparator minh họa

~~~python
from collections import defaultdict
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

def read_reported_cases(report_root: Path):
    report_files = sorted(report_root.rglob("TEST-*.xml"))
    if not report_files:
        raise RuntimeError(
            "No JUnit XML report files: tests may not have run"
        )

    by_class = defaultdict(list)

    for file in report_files:
        root = ET.parse(file).getroot()
        for testcase in root.iter("testcase"):
            class_name = testcase.get("classname", "").strip()
            case_name = testcase.get("name", "").strip()

            if testcase.find("failure") is not None:
                status = "failed"
            elif testcase.find("error") is not None:
                status = "error"
            elif testcase.find("skipped") is not None:
                status = "skipped"
            else:
                status = "reported-success"

            if class_name:
                by_class[class_name].append({
                    "case": case_name,
                    "status": status,
                    "source": str(file)
                })

    return report_files, by_class

def main():
    if len(sys.argv) != 3:
        raise SystemExit(
            "Usage: check.py expected-classes.json REPORT_ROOT"
        )

    expected_data = json.loads(
        Path(sys.argv[1]).read_text(encoding="utf-8")
    )
    expected = set(expected_data["requiredClasses"])

    files, cases = read_reported_cases(Path(sys.argv[2]))
    found = set(cases)
    missing = sorted(expected - found)
    unexpected = sorted(found - expected)

    invalid = {
        class_name: [
            entry for entry in cases.get(class_name, [])
            if entry["status"] != "reported-success"
        ]
        for class_name in sorted(expected & found)
    }
    invalid = {
        name: entries for name, entries in invalid.items()
        if entries
    }

    print("reportFiles:", len(files))
    print("expectedClasses:", len(expected))
    print("reportedClasses:", len(found))
    print("missingClasses:", missing)
    print("unexpectedClasses:", unexpected)
    print("nonPassingExpectedCases:", invalid)

    if missing or invalid:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
~~~

Ví dụ chạy trong một workspace sau khi test task đã hoàn tất:

~~~bash
python check.py expected-classes.json build/test-results
~~~

Đây là **mẫu thuật toán để học**, không phải một script đã được tạo trong dự án. Với Maven, report root có thể là `target/surefire-reports` hoặc `target/failsafe-reports`; với nhiều modules/shards cần gom artifacts theo cấu trúc riêng.

### 14.3. Giới hạn quan trọng của comparator

- Nó chỉ chứng minh tên class có mặt trong JUnit XML, **không chứng minh tất cả expected methods/scenarios đã run**.
- `reported-success` nghĩa là không thấy child failure/error/skipped trong format parse, **không phải trạng thái verified runtime** nếu report có cấu trúc khác hoặc stale.
- Nó có thể phát hiện class có skipped cases, nhưng không phân biệt một skipped là optional hay mandatory.
- Nó chỉ báo unexpected classes, không tự fail; một policy chặt hơn có thể yêu cầu review mọi `D \ E`.
- Nếu report từ hai shards chứa cùng class, nó gộp kết quả; cần phát hiện duplicates/attempts trong bước aggregation khác.
- Một report producer dùng namespace XML đặc biệt hoặc thiếu `classname` cần adapter.
- XML có thể chứa malformed/truncated file sau process crash; parse error phải làm gate fail, không được bỏ qua.

**Muốn đối soát chính xác toàn bộ E/D/S/F/R, cần thêm per-test audit events với scenario ID, test identifier, run ID, task, shard, attempt và terminal status.**

## 15. Thiết kế bản ghi execution audit có thể hợp nhất qua CI

Một event record máy đọc được nên mang những thông tin tối thiểu:

~~~json
{
  "runId": "ci-4812",
  "commitSha": "abcd1234",
  "module": "orders-service",
  "task": "integrationTest",
  "shard": "2-of-4",
  "forkId": "jvm-1",
  "engine": "junit-jupiter",
  "scenarioIds": ["IT-ORDER-017"],
  "testUniqueId": "[engine:junit-jupiter]/[class:...]/[method:...]",
  "displayName": "IT-ORDER-017: Over-limit request",
  "event": "FINISHED",
  "status": "SUCCESSFUL",
  "attempt": 1,
  "durationMillis": 643
}
~~~

Những field này là **schema ví dụ do hệ thống audit tự xây dựng**. `testUniqueId` không nhất thiết bền qua refactor/JUnit versions; `scenarioIds` là mapping từ inventory/test metadata. `attempt` giúp phân biệt retry với một test bị giao trùng cho hai shards. `runId`/`commitSha` giúp chặn XML cũ.

### 15.1. Event types cần thu

| Event | Mục đích |
| --- | --- |
| DISCOVERED | Biết descriptor có trong plan tại thời điểm discovery |
| DYNAMIC_REGISTERED | Biết dynamic child xuất hiện trong lúc execution |
| STARTED | Xác định test thực sự bắt đầu |
| FINISHED_SUCCESSFUL | Kết thúc pass |
| FINISHED_FAILED | Kết thúc failure |
| FINISHED_ABORTED | Bị hủy do assumption/abort semantics |
| SKIPPED | Không bắt đầu do condition/disabled |
| TASK_STARTED | Biết test task thật sự khởi chạy |
| TASK_FINISHED | Biết task kết thúc và reporters có cơ hội flush |
| SHARD_COMPLETED | Biết toàn bộ artifact/report của shard đã được tải lên |

Không thể phát hiện `S \ F` nếu không có dấu hiệu run/task/process kết thúc bất thường. Một process bị kill có thể không flush các events buffered; cần stream append-only hoặc CI-side lifecycle record và nhận diện missing terminal marker.

### 15.2. Kết hợp events bằng khóa đủ mạnh

Một khóa execution có thể là:

~~~text
(runId, module, task, shard, forkId,
 testUniqueId, invocationOrAttemptId)
~~~

Không dùng duy nhất `displayName` vì hai parameterized invocations có thể trùng tên hoặc đổi cách hiển thị. Không dùng chỉ `testUniqueId` qua các CI runs vì không biểu thị lần chạy nào.

### 15.3. Không biến audit thành điểm nghẽn

Một integration suite chạy song song không nên để mọi test thread ghi một file JSON theo cách tranh lock nặng. Có thể dùng concurrent queue, event stream hoặc per-fork temporary files rồi merge sau task. Reporter phải flush đúng và emit completion marker; nếu crash thì reconciliation phải nhận thấy artifact bị thiếu chứ không giả định pass.

### 15.4. Dữ liệu trong tên test có thể nhạy cảm

Parameterized tests đôi khi nhét email, customer ID, token hoặc payload thật vào display name. Audit cần mask/sanitize; đừng đưa raw arguments vào cloud CI artifacts không có chính sách bảo vệ. Scenario ID và synthetic fixture ID thường là đủ để định danh.

## 16. Thu thập artifacts theo từng task, module và shard

Report aggregation sai có thể làm `R` sai dù `F` đúng. Ví dụ hai shards upload cùng tên `test-results` và artifact thứ hai ghi đè thứ nhất; dashboard chỉ thấy nửa tests nhưng build step xanh.

### 16.1. Thông tin tối thiểu đi cùng mỗi artifact

~~~yaml
runId: ci-4812
commitSha: abcd1234
module: orders-service
task: integrationTest
shardIndex: 2
shardCount: 4
testEngine: junit-jupiter
executionMode: executed-now
taskOutcome: SUCCESS
startedAt: "2026-12-12T10:00:00Z"
finishedAt: "2026-12-12T10:02:30Z"
reportFileCount: 14
~~~

Ví dụ metadata này phải được sinh từ CI runtime thật, không điền tay. `executionMode` nên phân biệt:

- `executed-now`: tests thật sự khởi chạy trong run.
- `reused-result`: test output lấy từ cache và có provenance hợp lệ theo policy.
- `skipped-task`: task không chạy do condition.
- `missing/unknown`: không có đủ bằng chứng.

### 16.2. Artifact naming

~~~text
ci-4812/
  orders-service/
    unitTest/
      shard-1-of-1/
        TEST-OrderServiceTest.xml
        execution-events.jsonl
        task-metadata.json
    integrationTest/
      shard-1-of-4/
        TEST-OrderApiIT.xml
        execution-events.jsonl
        task-metadata.json
      shard-2-of-4/
        TEST-OrderRepositoryIT.xml
        execution-events.jsonl
        task-metadata.json
      shard-3-of-4/
        TEST-OrderEventsIT.xml
        execution-events.jsonl
        task-metadata.json
      shard-4-of-4/
        TEST-PaymentClientIT.xml
        execution-events.jsonl
        task-metadata.json
~~~

Nên dùng định danh duy nhất theo run/module/task/shard để tránh overwrite. Nếu shards có số lượng linh hoạt, artifact metadata phải cho aggregator biết **đầy đủ shard count**; thiếu shard phải làm gate fail, không thể chỉ đọc các artifacts hiện có rồi kết luận pass.

### 16.3. Không gộp retries thành nhiều scenario

Nếu một test fail lần 1 và pass lần 2, có thể có hai execution attempts và hai report entries. Đếm như hai expected tests là sai. Giữ từng attempt cùng terminal status; business scenario có thể được xem “passed after retry” theo policy, nhưng **first-attempt failure** vẫn phải hiển thị và được theo dõi như flakiness.

## 17. Ví dụ workflow CI bảo toàn reports khi tests fail

Một workflow GitHub Actions minh họa (điều chỉnh action versions, security và artifacts naming theo tổ chức):

~~~yaml
name: integration-verification

on:
  pull_request:
  push:
    branches: [main]

jobs:
  verification:
    runs-on: ubuntu-latest
    timeout-minutes: 30

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: gradle

      - name: Run unit and integration tests
        run: ./gradlew clean test integrationTest --continue

      - name: Upload test XML even on failure
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            **/build/test-results/**/TEST-*.xml
            **/build/reports/tests/**
          if-no-files-found: error
~~~

Trong đoạn minh họa, `${{ ... }}` là expression của GitHub Actions, không phải biểu thức Shell. Cần đảm bảo workflow thực tế có task `integrationTest`, Docker/Testcontainers khả dụng, permission/artifact retention được cấu hình và **reconciliation gate** chạy sau khi reports được thu.

### 17.1. Upload luôn chạy, gate vẫn phải fail khi thiếu test

`if: always()` giữ lại báo cáo khi tests fail. Nó không có nghĩa bỏ qua lỗi test; test step đỏ phải làm job đỏ theo policy. Nếu thêm bước đối chiếu `E/D/S/F/R`, bước đó cũng cần chạy khi appropriate và kết quả mismatch phải làm workflow fail. Khi test task chưa chạy vì build/compile lỗi, reconcile phải ghi “không có execution evidence” chứ không coi đó là test pass.

### 17.2. Production workflow nên pin actions versions và kiểm soát quyền

Các version `@v4` trong ví dụ mang tính minh họa. Khi triển khai thật, cân nhắc pin full commit SHA, quản lý permissions và third-party action supply chain theo policy. CI artifact có thể chứa stack traces hoặc output nhạy cảm nên cần retention/access controls.

### 17.3. Không cache sai bằng chứng

Caching Gradle/Maven dependencies là việc khác với caching **test execution outcomes**. Nếu build tool phục hồi test outputs từ cache, hãy ghi mode này và quyết định policy:

- Với unit tests deterministic và cache key đầy đủ, tái sử dụng kết quả có thể được chấp nhận.
- Với integration tests dùng DB/Kafka/services ngoài, cache có thể không phản ánh environment hiện tại; nhiều tổ chức cần chạy thật trong gate.
- `--rerun-tasks` hoặc điều chỉnh task cache/up-to-date policy có thể được sử dụng khi cần, nhưng chi phí phải được đo và quản lý có chủ đích.
- Không dựa vào sự tồn tại của XML cũ sau `clean` bỏ qua hoặc build cache restore để tuyên bố tests đã execute trong run.

## 18. CI matrix/sharding: đối soát toàn bộ mảnh, không chỉ tổng số

Ví dụ có 100 expected scenarios được chia thành bốn shards, mỗi shard dự kiến 25 scenarios. Các tình huống:

| Shard A | Shard B | Shard C | Shard D | Diễn giải |
| ---: | ---: | ---: | ---: | --- |
| 25 | 25 | 25 | 25 | Số lượng phù hợp, vẫn cần so IDs |
| 30 | 20 | 25 | 25 | Tổng đúng, có thể phân phối lại hoặc lệch assignments |
| 25 | 25 | 25 | Không có artifact | Thiếu shard, gate fail |
| 25 | 25 | 25 | 25 nhưng trùng 5 IDs | Có thể thiếu 5 scenarios khác dù tổng = 100 |
| 25 | 25 | 25 skipped | 25 | D được biết nhưng không có execution thành công ở C |
| 25 | 25 | 25 cached | 25 | Tách reused-result khỏi executed-now theo policy |

### 18.1. Đối chiếu trên tập identity sau chuẩn hóa

Sau khi map executions sang scenario IDs, tính:

~~~text
E = expected scenario IDs for CI run
X = distinct scenario IDs with acceptable completed execution

missing = E - X
unexpected = X - E
duplicateAssignments = scenario IDs scheduled on >1 shard
~~~

Chú ý: nếu một scenario cần nhiều executions (parameterized dimensions, retries/failure cases), `X` phải dùng acceptance policy của scenario, không chỉ “tồn tại một successful testcase” để coi toàn bộ scenario xong.

### 18.2. Đừng suy rằng tổng số tests bằng phân phối đúng

Nếu shard A chạy 40 tests, shard B 60 tests, tổng 100 có thể vẫn đúng nếu assignments đã thay đổi có chủ đích và manifest được cập nhật. Ngược lại 25/25/25/25 có thể sai nếu 10 tests bị lặp và 10 tests khác không được giao. **Đối soát identity trước khi tính phần trăm coverage**.

### 18.3. Phát hiện partial artifact uploads

Aggregator cần chờ tất cả expected shard completion markers hoặc biết deadline và báo missing. Nếu một shard crash giữa write XML, parse error phải fail; không được nuốt exception rồi coi file chưa tồn tại là “0 failure”.

## 19. Selected tests, tag filters và lựa chọn theo branch

JUnit tags giúp chọn suite theo mục đích:

~~~java
@Tag("integration")
@Tag("messaging")
class OrderEventsIT {

    @Test
    void commitsProjectionAfterKafkaEvent() {
        // Kafka + PostgreSQL thật.
    }
}
~~~

Build tool có thể lọc:

~~~groovy
tasks.named('integrationTest', Test) {
    useJUnitPlatform {
        includeTags 'integration'
        excludeTags 'quarantined'
    }
}
~~~

Nếu dùng tag filter, manifest `E` phải tương ứng với tag selection của pipeline. Không đăng ký `IT-ORDER-017` là mandatory trên PR rồi mặc định exclude tag chứa nó mà không có waiver.

### 19.1. Test được chọn thủ công không đại diện full suite

Lệnh `./gradlew integrationTest --tests com.acme.orders.OrderApiIT` chạy một subset. Kết quả xanh hữu ích để debug, nhưng không đại diện full integration suite. Audit metadata nên ghi selectors và filter overrides. Nếu CI vô tình giữ option `--tests` từ một bước debug, expected inventory sẽ phát hiện thiếu.

### 19.2. Quarantine có thời hạn và trách nhiệm

Một test flaky có thể được quarantine để tránh làm tê liệt pipeline, nhưng cần ghi:

- Scenario ID và owner.
- Nguyên nhân/incident.
- Ngày bắt đầu và ngày hết hạn.
- Nơi test vẫn được chạy (ví dụ nightly).
- Risk accepted và replacement coverage nếu cần.
- Điều kiện trả lại mandatory gate.

Quarantine không nên đơn giản xóa entry khỏi E để dashboard xanh. Nên hiển thị `expected-but-waived` riêng với waiver metadata và kiểm tra expiry.
## 20. Gate CI cần kiểm tra completeness trước khi quyết định pass

Một gate đủ mạnh có hai tầng:

1. **Completeness:** mọi kịch bản bắt buộc đã được chọn, khởi chạy, hoàn tất và có evidence tương ứng.
2. **Outcome correctness:** những executions bắt buộc kết thúc thành công theo policy, không bị failure, aborted, skipped, timeout hoặc bị giả định là pass do cache/report cũ.

### 20.1. Policy gợi ý

| Tình trạng | Mandatory PR integration scenario | Optional/nightly scenario |
| --- | --- | --- |
| Không có trong inventory | Review test mới, cập nhật mapping trước khi tính coverage | Tương tự |
| Có trong inventory nhưng không discovered | Fail completeness gate | Report missing cho pipeline có yêu cầu chạy |
| Discovered nhưng skipped/disabled | Fail, trừ waiver có owner và expiry | Báo skipped; có thể chấp nhận theo scope |
| Started nhưng không finished | Fail, điều tra process/task crash | Fail nếu suite được yêu cầu chạy |
| Finished FAILED | Fail | Fail ở pipeline chứa scenario |
| Finished ABORTED | Fail nếu cần evidence | Theo policy, không tính pass |
| Finished SUCCESSFUL nhưng thiếu report | Fail evidence gate | Điều tra artifact/reporting |
| Report từ run khác | Không chấp nhận | Không chấp nhận |
| Successful reused result từ cache | Chỉ chấp nhận nếu policy cho phép và provenance được xác minh | Theo policy |
| Finished SUCCESSFUL và report đúng run | Chấp nhận nếu mapping/scenario coverage đủ | Chấp nhận |

Nếu không có định nghĩa rõ cho “bắt buộc”, test có thể bị loại khỏi một pipeline bằng cách đổi tag/filter mà không ai nhận ra. Một inventory tốt là **hợp đồng về bằng chứng phải có**, không chỉ danh sách file.

### 20.2. Tính tỷ lệ đúng đơn vị

Với tập expected mandatory scenarios \(E_m\), tập scenarios có **đủ executions đạt policy và bằng chứng hợp lệ** \(A\):

\[
\text{Mandatory Evidence Coverage}=\frac{|A \cap E_m|}{|E_m|}
\]

Với các test trường hợp đặc biệt yêu cầu nhiều parameter variants, `A` chỉ chứa scenario khi **đủ mọi biến thể bắt buộc**, không phải khi tồn tại một execution pass. Nếu `E_m` rỗng bất thường, gate cần chặn hoặc nêu “không áp dụng” theo contract chứ không tự coi tỷ lệ 100%.

Có thể báo song song:

- **Discovery completeness:** expected implementations discover được / expected implementations.
- **Execution completeness:** mandatory scenarios bắt đầu và có terminal event / expected mandatory scenarios.
- **Evidence completeness:** mandatory scenarios có report đúng run / expected mandatory scenarios.
- **Mandatory pass coverage:** mandatory scenarios đạt acceptance policy / expected mandatory scenarios.
- **Flake signal:** first-attempt failure rate và pass-after-retry.
- **Task freshness:** executed-now so với reused-result/skipped-task.

### 20.3. Dùng số đếm như tín hiệu, không thay identity matching

Một báo cáo “100 expected, 100 executed” có thể đang chạy 90 test đúng và 10 test bị lặp. Do đó counts được dùng để quan sát, còn **set reconciliation theo scenario ID** mới xác định thiếu/thừa. Mọi phép so đếm phải ghi scope (module, task, shard, branch, run ID).

## 21. Các lỗi đặc thù của integration tests có thể làm báo cáo sai

### 21.1. Test chỉ thực thi khi Docker khả dụng

Một test dùng Testcontainers có thể:

- Fail setup vì Docker daemon không sẵn sàng.
- Bị skipped vì logic môi trường hoặc condition.
- Không được discover vì test class nằm ngoài source set/task.
- Run và pass nhưng kết nối nhầm một service không phải container test dự kiến.

Nếu PostgreSQL/Kafka là boundary bắt buộc, gate phải xác minh dependency availability và execution evidence. **Bỏ qua test vì Docker unavailable không tương đương xác minh hành vi tích hợp thành công.**

### 21.2. Một `@SpringBootTest` chạy nhưng ranh giới mong muốn bị mock

Ví dụ một test có tên `OrderKafkaIT` nhưng Spring context dùng mock Kafka producer/consumer, hoặc `@MockBean`/test double thay đúng dependency mà requirement muốn dùng thật. Runner vẫn ghi SUCCESSFUL. Điều này là **lỗi độ sâu kiểm thử**, không phải lỗi discovery; inventory cần ghi boundary (Kafka real, DB real, HTTP stub real client), và review/test architecture phải đảm bảo assertions thực sự đi qua ranh giới.

Không thể lấy số `@SpringBootTest` hay số Testcontainers để suy ra boundary coverage nếu tests không xác minh đúng side effects.

### 21.3. Async test kết thúc trước business effect

~~~java
@Test
void sendsOrderEvent() throws Exception {
    kafkaTemplate.send("orders.events", orderId, payload)
        .get(10, TimeUnit.SECONDS);
    // Không assert listener đã commit projection.
}
~~~

Test có thể pass vì broker nhận record, nhưng consumer chưa xử lý. Với kịch bản integration đã cam kết API → Kafka → DB, cần chờ completion marker/version:

~~~java
await().atMost(Duration.ofSeconds(20))
    .untilAsserted(() ->
        assertThat(readProjection(orderId).version())
            .isEqualTo(expectedVersion)
    );
~~~

Đây là khung minh họa với `readProjection` là helper thuộc project. Cần assert state/side effects đúng, không chỉ version. Report “pass” vẫn không có nghĩa test đủ chất lượng nếu assert thiếu boundary.

### 21.4. Background threads gây flake hoặc chưa flush result

Test method có thể kết thúc success khi background job vẫn chạy. `@AfterEach` xóa fixture trước khi consumer xử lý xong, làm test khác fail ngẫu nhiên. CI report chỉ phản ánh assertion trong test thread, không chứng minh các side effects sau đó đều an toàn. Chờ đúng completion/quiescence và cleanup theo owner trước khi kết thúc test.

### 21.5. Test slices chạy trong task integration nhưng không là full integration

Một `@WebMvcTest` hoặc repository slice có thể xuất hiện trong `integrationTest` task. Điều này không sai nếu contract cần kiểm tra slice, nhưng không thể mặc định đếm nó là HTTP → service → PostgreSQL integration. Manifest nên nêu test scope theo boundaries thực, không theo task name.

## 22. Dashboard nên trình bày lệch theo ID, không chỉ một đèn xanh

Một summary có ích cho developer/reviewer:

| Thành phần | Planned | Discovered | Started | Finished | Reported | Accepted |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HTTP/API | 25 | 25 | 25 | 25 | 25 | 25 |
| PostgreSQL | 20 | 20 | 20 | 20 | 20 | 19 |
| Kafka/messaging | 15 | 12 | 11 | 11 | 10 | 9 |
| External HTTP | 10 | 10 | 8 | 8 | 8 | 8 |
| **Tổng (ví dụ)** | **70** | **67** | **64** | **64** | **63** | **61** |

Bảng giả định mỗi expected scenario ánh xạ đúng một test descriptor/execution và không có unexpected/dynamic invocation ngoài danh sách. Trong dự án thực, không nên cộng thẳng các tập với unit khác nhau; bảng dashboard phải chuẩn hóa identity và nêu policy. Các cột có thể được thay bằng scenario-family completeness khi có parameterized tests.

### 22.1. Danh sách thiếu là sản phẩm chính của reconciliation

~~~text
CI RUN ci-4812 / commit abcd1234

MISSING_DISCOVERY:
- IT-KAFKA-014  OrderEventsIT#publishesTransactionalOutbox
- IT-KAFKA-015  OrderEventsIT#retriesConsumerAfterRestart

DISCOVERED_BUT_NOT_STARTED:
- IT-HTTP-009   PaymentClientIT#usesIdempotencyKey

STARTED_WITHOUT_FINISH:
- IT-KAFKA-012  OrderProjectionIT#recoversFromRebalance

FINISHED_BUT_NOT_REPORTED:
- IT-DB-018     MigrationIT#keepsBackwardCompatibility

FAILED_OR_ABORTED:
- IT-DB-019     TransactionIT#rollsBackOnConflict FAILED

REPORT_AGGREGATION:
- Expected shard 3-of-4 artifact missing
~~~

Một câu “CI xanh nhưng chỉ chạy 63/70” không cho kỹ sư đủ manh mối. Đối soát cần có scenario ID, test mapping, task, shard và reason/code để biết phải sửa source set, filter, runtime hoặc artifact pipeline.

### 22.2. Không làm badge pass che missing evidence

Phân biệt dashboard statuses:

- **Verified:** tất cả mandatory scenarios được kiểm tra và báo cáo.
- **Failed test:** execution hoàn tất nhưng assertion/exception fail.
- **Incomplete:** thiếu discovery/execution/report hoặc run bị gián đoạn.
- **Waived/quarantined:** thiếu có chủ đích, được phê duyệt, có expiry.
- **Not applicable:** pipeline không yêu cầu scenario đó theo scope đã khai báo.

“Zero failures” chỉ là một thống kê; nó không đồng nghĩa **Verified** nếu completeness không đạt.

### 22.3. Trend metrics giúp phát hiện test suite bị co

Theo dõi theo commit:

- Expected scenario count và số lượng thêm/xóa có review.
- Discovered/started/finished/reported counts.
- Delta `E \ D` và `D \ E`.
- Skipped/aborted/fail counts theo suite.
- Artifact completeness theo shard.
- Test duration và startup duration.
- Runtime mode: executed-now/cached/skipped.
- First-attempt fail và pass-after-retry.

Nếu test count giảm đột ngột 30% nhưng pipeline nhanh hơn, đây là tín hiệu cần điều tra trước khi chúc mừng tối ưu CI.

## 23. Quy trình triage khi test dự kiến không được báo cáo

### Bước 1 — Xác minh expected scope

Đọc test inventory có version, branch policy và profile. Kiểm tra scenario có mandatory ở pipeline này không, có waiver chưa hết hạn không. Không dùng output của runner để tự sửa E.

### Bước 2 — Xác minh task và source set

Với Gradle:

- Có gọi `integrationTest` hoặc `check` thật không?
- Class có được compile vào source set của task không?
- `testClassesDirs` và `classpath` có đúng không?
- Có filter/tag/`--tests` hay exclude vô tình không?
- Task outcome là SUCCESS, SKIPPED, UP-TO-DATE hay FROM-CACHE?

Với Maven:

- CI gọi `verify` hay chỉ `test`?
- Failsafe goals đã bind đúng chưa?
- Module có bị loại bởi reactor/profile không?
- Include/exclude patterns có nhận `*IT` không?

### Bước 3 — Xác minh JUnit engine và discovery

- `junit-jupiter-engine` có ở test runtime classpath không?
- Có exception trong discovery không?
- Test class/method có annotation, cấu trúc nested, visibility và selector phù hợp không?
- `@TestFactory` có dynamic children được tạo đúng không?
- JUnit TestPlan có descriptor mong đợi không?
- Có task-specific tag filters hoặc execution conditions không?

### Bước 4 — Xác minh execution

Nếu D có test nhưng S không có: tìm disabled/conditional/parent skipped. Nếu S có nhưng F không: tìm OOM kill, process crash, timeout, CI cancellation, deadlock hoặc reporter event mất. Nếu F là aborted: tìm assumption, environment check hoặc interruption; không coi là pass.

### Bước 5 — Xác minh report aggregation

- XML có được tạo và parse hoàn chỉnh không?
- Report thuộc cùng run ID/commit không?
- Có shard/job/module bị thiếu artifact không?
- Có artifact name trùng hoặc bị overwrite không?
- Có retries làm kết quả bị đếm trùng không?
- CI collector có silently ignore malformed XML không?

### Bước 6 — Khôi phục bằng chứng và rerun có phạm vi

Sau khi sửa nguyên nhân, chạy lại đúng task và scope. Giữ record của lần fail/missing, không xóa history. Nếu test bị skip có chủ đích, tạo waiver đúng quy trình thay vì thay manifest để che chênh lệch.

## 24. Bài tập tính tay E/D/S/F/R

Giả sử một run có tám mandatory scenario IDs:

~~~text
E = {
  IT-API-01, IT-API-02,
  IT-DB-01, IT-DB-02,
  IT-KAFKA-01, IT-KAFKA-02,
  IT-HTTP-01, IT-HTTP-02
}
~~~

JUnit discovery audit ghi:

~~~text
D = {
  IT-API-01, IT-API-02,
  IT-DB-01, IT-DB-02,
  IT-KAFKA-01,
  IT-HTTP-01, IT-HTTP-02,
  IT-LEGACY-99
}

S = {
  IT-API-01, IT-API-02,
  IT-DB-01, IT-DB-02,
  IT-KAFKA-01,
  IT-HTTP-01
}

F:
  IT-API-01   SUCCESSFUL
  IT-DB-01    SUCCESSFUL
  IT-DB-02    FAILED
  IT-KAFKA-01 SUCCESSFUL
  IT-HTTP-01  ABORTED

R:
  IT-API-01   SUCCESSFUL
  IT-DB-01    SUCCESSFUL
  IT-DB-02    FAILED
  IT-HTTP-01  ABORTED
~~~

Giả định mỗi scenario có đúng một JUnit execution, `D`/`S`/`F`/`R` đã được map sang scenario IDs và không có retries.

### Câu hỏi

1. Những scenario nào thuộc `E \ D`?
2. Scenario nào thuộc `D \ E`?
3. Có bao nhiêu discovered tests không started? Là những IDs nào?
4. Test nào started nhưng không có terminal finish?
5. Test nào finished nhưng không được reported?
6. Có bao nhiêu mandatory scenarios có successful report evidence?
7. Pipeline có được xem là Verified không? Tại sao?
8. Nếu `IT-HTTP-02` bị `@Disabled` vì thiếu external provider, nên xử lý thế nào?
9. Nếu thêm một XML có `IT-KAFKA-01` SUCCESSFUL nhưng thuộc run trước, có giải quyết thiếu report không?
10. Nếu `IT-LEGACY-99` là test mới hợp lệ, phải làm gì với inventory?

### Lời giải định hướng

- `E \ D = {IT-KAFKA-02}`: một scenario bắt buộc không được phát hiện.
- `D \ E = {IT-LEGACY-99}`: một test discover được nhưng chưa trong inventory, cần review/mapping.
- `D \ S = {IT-HTTP-02, IT-LEGACY-99}`: hai descriptors không được bắt đầu; lý do cụ thể cần thu từ listener/conditions.
- `S \ F = {IT-API-02}`: một test đã bắt đầu nhưng không có terminal event, cần điều tra process/crash/reporting.
- `F \ R = {IT-KAFKA-01}`: execution kết thúc nhưng không xuất hiện trong artifact hiện có.
- Mandatory scenarios có **successful report evidence** chỉ là `IT-API-01` và `IT-DB-01` (2/8). `IT-KAFKA-01` thành công ở runner nhưng thiếu report, nên chưa đạt evidence completeness.
- Pipeline **không Verified** do thiếu discovery, skip/no-start, incomplete execution, failure, aborted và missing report.
- `@Disabled` mandatory cần waiver có owner/expiry hoặc xử lý environment; không tự coi pass.
- Report từ run cũ không hợp lệ; phải khôi phục/thu đúng artifact hoặc rerun có kiểm soát.
- Test mới hợp lệ cần thêm mapping/owner và điều chỉnh E ở một thay đổi được review.

### Bài tập triển khai

Tạo một `expected-classes.json` từ inventory của dự án (không suy từ report), gắn JUnit Platform audit listener cho `integrationTest`, xuất XML và audit events trong CI. Cố ý loại một class `*IT` bằng filter trong nhánh thực hành. Gate phải chỉ ra ID bị thiếu ngay cả khi các tests còn lại đều pass; sau khi bỏ filter, chạy lại và xác minh completeness phục hồi. Thử thêm case `@Disabled`, một Maven Failsafe module không chạy và một shard bị thiếu artifact để kiểm tra các nhánh báo lỗi khác nhau.
## 25. Checklist review: test dự kiến, được discover và thực thi có khớp không?

### Kế hoạch và inventory

- [ ] Có inventory/manifest được review và versioned, không được suy ra chỉ từ report lần trước.
- [ ] Mỗi mandatory scenario có ID ổn định, owner, business requirement và implementation mapping.
- [ ] Manifest nêu rõ scope PR/main/nightly/release và môi trường phải có.
- [ ] Test bị retire/move/rename được cập nhật trong inventory bằng thay đổi có review.
- [ ] Parameterized/repeated/dynamic tests có quy tắc đếm và acceptance cho từng scenario.
- [ ] Boundary coverage dự kiến phân biệt API, Spring service, PostgreSQL, Kafka, HTTP stub, external sandbox.
- [ ] Các waivers/quarantined tests có owner, lý do, hạn dùng và replacement coverage nếu cần.

### Discovery và task selection

- [ ] CI thực sự gọi task/suite `integrationTest` hoặc goal Failsafe tương ứng.
- [ ] Test source set và runtime classpath chứa class/method dự kiến.
- [ ] JUnit Platform Launcher và Jupiter engine tương thích và hiện diện.
- [ ] Gradle/Maven class patterns khớp naming convention thực tế.
- [ ] Filters/tags/`--tests`/CI branch conditions được ghi và đối chiếu với inventory.
- [ ] Không có mandatory class bị bỏ vì Docker/OS/feature condition mà gate vẫn xanh.
- [ ] Có fail/alert khi required suite discover zero tests.
- [ ] Discovery report phân biệt test descriptors và containers.
- [ ] Dynamic test registrations được ghi nhận riêng khi có `@TestFactory`.

### Execution và kết quả

- [ ] Mọi mandatory scenario có ít nhất số executions hoàn tất yêu cầu.
- [ ] Skipped/disabled/aborted không tự động được tính là pass.
- [ ] Listener có STARTED/FINISHED và ghi nhận missing terminal events sau crash.
- [ ] Execution attempts/retries được ghi để không nhân số scenarios.
- [ ] Test pass sau retry vẫn được báo first-attempt failure/flake.
- [ ] Async integration tests chờ đúng Kafka/DB/HTTP completion và assert business effects.
- [ ] Tests dùng đúng dependency thật trong boundary mà inventory cam kết.
- [ ] Context/cache/task execution mode không bị nhầm với tests executed-now.
- [ ] Test process bị kill/timeout/cancel không thể tạo “empty green” reporting.

### Report và aggregation

- [ ] JUnit XML được xuất riêng theo task/module/shard và không overwrite.
- [ ] Test report parser nhận đủ testcase entries và phân loại failure/error/skipped theo format thực tế.
- [ ] Tất cả expected shards có completion marker và artifacts.
- [ ] File malformed/truncated hoặc thiếu file gây failure, không bị bỏ qua âm thầm.
- [ ] Report có run ID/commit SHA hoặc manifest provenance không thể nhầm lẫn.
- [ ] Reports từ retry/cached task được đánh dấu đúng nguồn và attempt.
- [ ] Aggregator đối soát identity, không chỉ so `tests` tổng.
- [ ] Unexpected discovered tests được review, không tự nhập vào inventory.
- [ ] Missing `E \ D`, `D \ S`, `S \ F` và `F \ R` có phân loại rõ.
- [ ] Upload reports hoạt động cả khi tests fail; failure của test task vẫn được giữ nguyên.
- [ ] Test metadata/logs không lộ customer PII, tokens, secrets hoặc HTTP raw payload.

### CI vận hành và quyết định

- [ ] Gate yêu cầu cả **completeness** và **successful outcome**.
- [ ] Dashboard hiển thị planned/discovered/started/finished/reported/accepted theo scope.
- [ ] Trend theo commit giúp phát hiện suite thu nhỏ bất ngờ.
- [ ] Có cách chạy lại `integrationTest` đầy đủ và benchmark không phụ thuộc cache.
- [ ] Có procedure tìm missing tests trong Gradle/Maven/JUnit và CI artifacts.
- [ ] Thay đổi exclusions hoặc waivers phải có review/audit.
- [ ] Không dùng “0 failed” để suy kết luận “100% test đã chạy”.
- [ ] Tuyên bố CI xanh chỉ áp dụng cho những kịch bản đã có bằng chứng thực sự.

## 26. Tổng kết: CI phải chứng minh đã chạy **đúng test**, không chỉ rằng **những test đã chạy đều xanh**

Đối chiếu test là quá trình xác minh một lời hứa: **những kịch bản tích hợp mà đội ngũ cam kết kiểm tra đã được công cụ phát hiện, thực sự khởi chạy, kết thúc và ghi nhận kết quả đầy đủ trong đúng pipeline/run**.

Có thể nhớ qua năm câu hỏi:

1. **Expected:** Hôm nay pipeline này *phải kiểm tra* những scenario IDs nào?
2. **Discovered:** Engine có nhìn thấy đúng implementations của chúng không?
3. **Started:** Những tests đó thực sự đã chạy, hay bị filter/disabled/task skip?
4. **Finished:** Có terminal status xác thực hay process đã chết giữa chừng?
5. **Reported:** Evidence có đủ, đúng commit/task/shard và không bị cache/stale/overwrite không?

~~~mermaid
flowchart TD
    E["Inventory: expected scenario IDs"] --> MAP["Map to test implementation / suite"]
    MAP --> D["JUnit discovery audit"]
    D --> S["Execution lifecycle audit"]
    S --> R["JUnit XML + shard artifacts"]
    R --> G{"Completeness + outcome gate"}
    G -->|"Pass"| ACCEPT["Verified CI evidence"]
    G -->|"Mismatch"| FAIL["Fail with exact missing IDs + reason"]
    FAIL --> FIX["Repair classpath/filter/runner/report"]
    FIX --> D
~~~

Một báo cáo XML có 0 failures không phải là bằng chứng đầy đủ nếu 20 tests bị loại khỏi discovery, bốn tests disabled hoặc một shard không upload artifact. Ngược lại, một discrepancy rõ ràng giữa expected và discovered giúp phát hiện sai cấu hình trước khi một bug tích hợp thoát khỏi CI.

Với **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, những tests đi qua REST API, Spring service, PostgreSQL, Kafka, transaction, Testcontainers và HTTP dependencies càng cần bằng chứng mạnh: **đúng scenario, đúng integration boundary, đúng execution outcome và đúng report provenance**. Đó là nền tảng để kết luận bộ integration test đáng tin cậy và có thể vận hành bền vững trong CI.
