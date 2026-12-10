# JUnit để mô tả giả thuyết và điều kiện đạt

Một bài kiểm thử độ tin cậy cần trả lời được hai câu hỏi: hệ thống được kỳ vọng phản ứng thế nào khi một điều kiện lỗi xảy ra, và bằng chứng nào đủ để kết luận hành vi đó đã đạt? JUnit giúp biến hai câu hỏi này thành một đặc tả thực thi được. Tên test, dữ liệu đầu vào, điều kiện fault, workload, quan sát và assertion phải diễn đạt cùng một giả thuyết; kết quả của test phải chỉ ra điều gì đã được xác minh, trong phạm vi nào và với giới hạn nào.

JUnit không tự tạo ra một thí nghiệm reliability hoàn chỉnh. Nó điều phối test, chuẩn bị fixture, gọi hệ thống, kiểm tra kết quả và báo cáo. Việc tạo tải, tiêm lỗi mạng, chuyển primary, thu metric hoặc đối soát dữ liệu thường cần harness và công cụ hạ tầng đi kèm. Vì vậy, một test JUnit đáng tin cậy phải xác nhận rằng fault thực sự được kích hoạt, workload thực sự đạt điều kiện yêu cầu, dữ liệu quan sát đủ và cleanup hoàn tất. Nếu thiếu một trong các điều kiện đó, test không nên tuyên bố hệ thống đã PASS.

Bài học này trình bày cách viết giả thuyết và tiêu chí đạt bằng JUnit 5 cho kiểm thử SLI/SLO, chạy dài hạn, lỗi dependency, quá tải, failover, tính nhất quán dữ liệu và phục hồi theo RTO/RPO. Trọng tâm là assertion đo được, ranh giới thời gian rõ, bằng chứng có thể truy vết và cách phân biệt FAIL với INCONCLUSIVE.

## 1. Vai trò của JUnit trong kiểm thử độ tin cậy

JUnit là framework kiểm thử cho Java. JUnit Jupiter cung cấp annotation, lifecycle, assertion, parameterized test, extension và cơ chế tổ chức suite. Những khả năng này giúp mô tả một reliability scenario thành các bước có thể lặp lại:

1. Chuẩn bị môi trường và dữ liệu.
2. Ghi baseline trước khi gây lỗi.
3. Kích hoạt điều kiện fault hoặc workload.
4. Quan sát hành vi của ứng dụng và dependency.
5. Kiểm tra SLI/SLO và bất biến nghiệp vụ.
6. Gỡ fault và xác minh recovery.
7. Lưu bằng chứng và giải phóng tài nguyên.

JUnit phù hợp để làm lớp điều phối và kiểm chứng. Một test có thể gọi API quản lý fault injector, khởi chạy load profile, đọc metrics từ collector, truy vấn database và kiểm tra business state. Những hệ thống đó phải có contract rõ ràng để test biết khi nào fault đã active, workload đã đạt, và trạng thái phục hồi đã ổn định.

Không nên coi test method chạy xong với exit code 0 là bằng chứng duy nhất. Test có thể đã gọi sai target, fault injector không tác động, load generator bị bão hòa hoặc telemetry bị mất. Các điều kiện đó cần được xác minh trước khi assertion về hành vi hệ thống có ý nghĩa.

## 2. Viết giả thuyết trước khi viết assertion

Một giả thuyết reliability nên nêu rõ điều kiện ban đầu, tác động thử, phản ứng mong đợi và phạm vi kết luận.

Mẫu diễn đạt:

**Khi** một dependency cụ thể gặp lỗi hoặc chậm trong một workload đã định nghĩa, **thì** hành trình nghiệp vụ phải phản ứng theo hợp đồng đã thiết kế, **trong giới hạn** latency, error rate và dữ liệu, **và sau khi** dependency phục hồi, hệ thống phải hội tụ về trạng thái ổn định trong thời hạn đã đặt.

Ví dụ:
- Khi Inventory API timeout, Order service phải từ chối hoặc chuyển sang degraded behavior theo contract, không giữ vô hạn request thread.
- Trong thời gian Payment provider lỗi, số retry tới provider không vượt retry budget và không tạo charge trùng.
- Khi database primary failover, hệ thống phải khôi phục khả năng ghi trong RTO đã định và không mất transaction đã xác nhận vượt RPO.
- Khi chạy workload dài hạn, heap after-GC, queue age và error rate không tăng theo xu hướng không kiểm soát.

Một giả thuyết tốt tránh các từ mơ hồ như “nhanh”, “ổn định” hoặc “không bị ảnh hưởng” nếu chưa gắn với cách đo. Thay bằng một điều kiện có thể kiểm tra: p99 nhỏ hơn ngưỡng, số duplicate bằng 0 trong tập giao dịch thử, replication watermark đạt, hoặc queue oldest age giảm về mức quy định.

## 3. Chuyển giả thuyết thành điều kiện đạt có thể đo

Điều kiện đạt cần xác định ít nhất sáu thành phần:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Target | Service, route, tenant, dependency hoặc miền dữ liệu nào đang được kiểm tra? |
| Initial state | Baseline, topology, version và dữ liệu ban đầu là gì? |
| Stimulus | Fault hoặc workload nào được kích hoạt, ở đâu và trong bao lâu? |
| Observation | Metric, log, trace, event hoặc truy vấn nào chứng minh hành vi? |
| Threshold | Ngưỡng, cửa sổ đo, mẫu số và thời hạn là gì? |
| Recovery | Điều kiện nào xác nhận hệ thống đã phục hồi và cleanup hoàn tất? |

Ví dụ điều kiện đạt:
- Fault injector xác nhận rule đã active trên đúng dependency.
- Load generator đạt ít nhất mức offered rate đã định trong cửa sổ đo.
- Success rate của hành trình không thấp hơn ngưỡng đã phê duyệt.
- p99 latency không vượt giới hạn trong cửa sổ fault, hoặc degraded response đúng hợp đồng.
- Retry attempts trên mỗi request không vượt giới hạn.
- Không có duplicate business transaction trong tập test.
- Sau khi gỡ fault, backlog trở về dưới ngưỡng trong recovery deadline.
- Mọi resource lease và fault rule được giải phóng.

Mỗi điều kiện phải có nguồn dữ liệu và đơn vị. Ví dụ “retry ít” không đủ; cần nói retry count trên mỗi request gốc, tỷ lệ retry trên tổng request hay tổng attempt ở một dependency.

## 4. Cấu trúc một JUnit reliability test

JUnit Jupiter dùng annotation để xác định test và lifecycle. Một test cơ bản có thể tổ chức theo Arrange, Act, Assert và Cleanup:

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DependencyReliabilityTest {

    private ReliabilityFixture fixture;

    @BeforeEach
    void setUp() {
        fixture = ReliabilityFixture.openIsolated();
    }

    @Test
    void dependencyTimeoutDoesNotBreakTheWholeService() {
        // Arrange: baseline and isolated test data
        fixture.captureBaseline();

        // Act: inject a bounded dependency timeout
        fixture.failDependency("inventory", 2_000);

        // Assert: verify the declared behavior
        assertTrue(fixture.orderEndpointRemainsResponsive());
        assertTrue(fixture.retryBudgetWasRespected());
        assertEquals(0, fixture.duplicateOrderCount());
    }

    @AfterEach
    void tearDown() {
        if (fixture != null) {
            fixture.removeFaultsAndClose();
        }
    }
}
~~~

ReliabilityFixture là abstraction minh họa cho harness của môi trường; nó không phải API có sẵn của JUnit. Trong dự án thực tế, fixture có thể bao gồm HTTP client, database access, fault injector client, metrics query và run metadata.

Một test cần bảo đảm cleanup ngay cả khi assertion thất bại. Với tài nguyên quan trọng, dùng try/finally và lease có TTL ở phía hệ thống điều phối để cleanup vẫn có thể xảy ra nếu JVM test runner bị kill. Chỉ dựa vào @AfterEach không đủ cho process crash hoặc runner mất kết nối.

## 5. Đặt tên test thể hiện giả thuyết

Tên test nên mô tả điều kiện và hành vi mong đợi. Tên như shouldWork hoặc testReliability không giúp người đọc hiểu điều gì được chứng minh.

Ví dụ:
- dependencyTimeoutDoesNotExhaustRequestWorkers
- retryAttemptsStayWithinTheConfiguredBudget
- failoverRestoresWritesWithinTheRecoveryObjective
- acknowledgedTransactionsSurvivePrimaryPromotion
- outboxEventsArePublishedAfterDatabaseCommit
- staleReplicaIsNotPromotedBeforeCatchUp
- soakRunDoesNotShowUnboundedHeapGrowth
- recoveredDependencyDrainsBacklogWithoutRetryStorm

Tên method không thay thế mô tả đầy đủ. Bổ sung display name hoặc nested class để thể hiện hành trình, fault và điều kiện môi trường.

~~~java
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

@DisplayName("Dependency failure reliability")
class DependencyFailureTests {

    @Nested
    @DisplayName("Inventory timeout")
    class InventoryTimeout {

        @Test
        @DisplayName("Request workers remain available while inventory is slow")
        void requestWorkersRemainAvailable() {
            // Scenario assertions
        }
    }
}
~~~

Display name nên nói rõ phạm vi test. Tránh đưa dữ liệu nhạy cảm, token hoặc định danh khách hàng vào tên test và báo cáo.

## 6. Phân biệt setup, fault, observation và recovery

Không gộp toàn bộ scenario vào một đoạn code dài khó đọc. Chia test thành các pha có trạng thái và bằng chứng:

- **Setup:** tạo run ID, dữ liệu, workload profile và resource lease.
- **Baseline:** đo trạng thái trước fault.
- **Arm fault:** gửi yêu cầu tiêm lỗi.
- **Confirm fault:** xác minh target thực sự chịu tác động.
- **Exercise:** chạy request hoặc workload.
- **Observe:** thu SLI, metrics, logs, traces và business state.
- **Remove fault:** gỡ rule và xác minh đã gỡ.
- **Recover:** chờ hệ thống hội tụ.
- **Reconcile:** đối soát dữ liệu và side effect.
- **Cleanup:** giải phóng lease, fixture và artifact tạm.

Mỗi pha nên có timeout riêng. Nếu fault không được xác nhận, test không thể kết luận hệ thống đã chịu fault và vượt qua nó. Nếu fault không gỡ được, không được giải phóng tài nguyên như thể môi trường sạch.

Có thể biểu diễn pha bằng enum trong harness:

~~~java
enum ScenarioPhase {
    SETUP,
    BASELINE,
    FAULT_ARMED,
    FAULT_CONFIRMED,
    EXERCISE,
    OBSERVE,
    FAULT_REMOVED,
    RECOVER,
    RECONCILE,
    CLEANUP
}
~~~

Ghi phase transition với run ID và timestamp giúp điều tra khi test bị timeout hoặc runner dừng giữa chừng.

## 7. Dùng JUnit assertion đúng mục đích

JUnit cung cấp các assertion phổ biến:
- assertTrue / assertFalse cho điều kiện boolean.
- assertEquals / assertNotEquals cho giá trị kỳ vọng.
- assertThrows cho exception.
- assertDoesNotThrow cho thao tác được kỳ vọng không ném lỗi.
- assertAll cho nhóm điều kiện độc lập.
- assertTimeout cho thời gian thực thi.
- assertTimeoutPreemptively cho timeout có cơ chế ngắt thread.

Không chọn assertion chỉ vì nó tiện. Ví dụ, assertTrue(response.isSuccessful()) không đủ nếu hợp đồng yêu cầu giao dịch đã commit. Cần kiểm tra trạng thái business record hoặc ledger sau request.

Ví dụ kiểm tra một tập postcondition độc lập:

~~~java
import static org.junit.jupiter.api.Assertions.*;

assertAll(
    "recovered order service",
    () -> assertTrue(observation.successRate() >= 0.995),
    () -> assertTrue(observation.p99Millis() <= 800),
    () -> assertEquals(0, observation.duplicateTransactions()),
    () -> assertEquals(0, observation.unresolvedTransactions())
);
~~~

Các ngưỡng trong ví dụ chỉ minh họa. Trong test thật, lấy threshold từ test specification đã được phê duyệt, không tự chọn số để làm test pass.

Dùng assertAll cho các điều kiện có thể đánh giá độc lập sau khi scenario hoàn tất. Không gom những bước phụ thuộc vào nhau vào assertAll nếu một bước thất bại khiến các bước sau không còn an toàn hoặc không có ý nghĩa.

## 8. Kiểm tra thời gian mà không tạo test flaky

JUnit có assertTimeout để xác minh một đoạn thực thi không vượt Duration. Assertion này chờ đoạn code kết thúc rồi mới báo nếu đã vượt thời gian; nó không tự dừng công việc khi hết hạn.

~~~java
import java.time.Duration;
import static org.junit.jupiter.api.Assertions.assertTimeout;

assertTimeout(Duration.ofSeconds(5), () -> {
    scenario.executeBoundedRequest();
});
~~~

assertTimeoutPreemptively có thể ngắt luồng thực thi khi vượt thời gian, nhưng thao tác được chạy trong thread khác. Interrupt không bảo đảm dừng được network call, native code hoặc công việc phía server; nó cũng có thể gây vấn đề với ThreadLocal hoặc transaction context. Không dùng nó như cơ chế duy nhất để bảo vệ hệ thống khỏi request bị treo.

Đối với reliability test:
- Cấu hình timeout tại HTTP client, database client và dependency call.
- Truyền deadline xuyên các hop nếu hệ thống hỗ trợ.
- Có timeout cho chính harness và fault injector.
- Dùng System.nanoTime() để đo elapsed time trong cùng process.
- Dùng timestamp UTC để liên kết sự kiện giữa các máy.
- Xác minh công việc phía server đã dừng hoặc hoàn tất sau client timeout.

Đừng dùng Thread.sleep() cố định để giả định hệ thống đã phục hồi. Hãy poll điều kiện quan sát được với deadline và khoảng poll hợp lý.

## 9. Chờ trạng thái hội tụ bằng điều kiện quan sát

Nhiều hành vi reliability là eventual: replication bắt kịp, circuit breaker đóng lại, queue drain hoặc service trở lại readiness. Một assertion tức thời có thể tạo false fail.

Có thể dùng thư viện polling như Awaitility trong integration test. Đây là thư viện bổ sung, không thuộc JUnit core:

~~~java
import static org.awaitility.Awaitility.await;
import java.time.Duration;

await()
    .atMost(Duration.ofSeconds(30))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() ->
        assertTrue(replica.appliedWatermark()
            .isAtLeast(requiredWatermark))
    );
~~~

Điều kiện cần phản ánh trạng thái thật. Không poll một health endpoint chung nếu mục tiêu là xác minh dữ liệu đã hội tụ. Với replication, kiểm tra watermark hoặc record version; với queue, kiểm tra oldest message age và số message pending; với recovery, kiểm tra synthetic transaction.

Khi hết deadline, báo cáo cần lưu giá trị quan sát cuối cùng, số lần poll và thời gian đã chờ. Điều này giúp phân biệt trạng thái chậm với trạng thái không bao giờ đạt.

## 10. Viết điều kiện đạt cho SLI/SLO

Một test SLI/SLO phải xác định:
- Hành trình nào được đo.
- Request nào nằm trong mẫu số.
- Lỗi nào được tính là failure.
- Cửa sổ đo và workload.
- Percentile hoặc tỷ lệ cần kiểm tra.
- Telemetry source và độ đầy đủ.
- Cách xử lý request chưa hoàn tất ở cuối cửa sổ.

Ví dụ giả thuyết: trong cửa sổ fault 10 phút, service duy trì success rate của hành trình đọc trên ngưỡng đã đặt và p99 không vượt latency objective. Điều kiện này chỉ có ý nghĩa nếu generator đạt offered load, request sample đủ lớn và metrics không bị mất.

Không tính p99 từ vài request rồi coi là đại diện. Số mẫu, histogram bucket và cách tính percentile cần phù hợp với ngưỡng. Nếu collector bị rớt mẫu hoặc generator không đạt rate, kết quả có thể INCONCLUSIVE.

Ví dụ JUnit với observation object:

~~~java
@Test
void readJourneyStaysWithinItsServiceObjective() {
    LoadRun load = loadHarness.start(readProfile);
    try {
        load.awaitTargetRate();

        Observation result = metrics.collectFor(Duration.ofMinutes(10));

        assertAll(
            () -> assertTrue(result.sampleCount() >= minimumSamples),
            () -> assertTrue(result.successRate() >= successThreshold),
            () -> assertTrue(result.p99Millis() <= p99Threshold),
            () -> assertTrue(result.telemetryComplete())
        );
    } finally {
        load.stopAndAwait();
    }
}
~~~

Các interface và threshold trong ví dụ đại diện cho harness riêng của dự án. Luôn xác minh stopAndAwait thực sự dừng generator và không để tải tiếp tục sau test.

## 11. Kiểm thử dependency failure

Một dependency failure scenario cần phân biệt lỗi mà caller nhìn thấy với fault đã được xác nhận ở callee. Ví dụ, test muốn kiểm tra timeout của Inventory nhưng chỉ thấy Order trả 503 thì chưa biết fault injector có tác động đúng Inventory hay không.

Các bước:
1. Ghi baseline latency, error rate và request rate của dependency.
2. Tạo fault có target cụ thể: endpoint, namespace, instance hoặc request class.
3. Xác nhận injector trả trạng thái active và dependency quan sát được thay đổi như dự kiến.
4. Gửi workload có run ID và correlation ID.
5. Kiểm tra timeout, retry, circuit breaker, fallback và business state.
6. Gỡ fault và xác minh dependency trở lại.
7. Kiểm tra caller phục hồi và không còn request mồ côi.

Một nhóm assertion có thể bao gồm:
- Fault target đúng.
- Fault duration nằm trong cửa sổ.
- Liveness của caller không restart vì dependency lỗi nếu policy không yêu cầu.
- Readiness/degraded behavior theo hợp đồng.
- Retry attempts nằm trong budget.
- Request deadline được tôn trọng.
- Không có duplicate side effect.
- Recovery đạt trong thời hạn.

Nếu injector không xác nhận được fault, test phải dừng và báo không thể kết luận. Không ghi PASS chỉ vì endpoint vẫn trả thành công khi dependency có thể chưa từng bị lỗi.

## 12. Kiểm thử retry và timeout amplification

Retry có thể nhân số lời gọi qua nhiều tầng. JUnit nên xác minh attempt count ở từng hop thay vì chỉ đếm request gốc.

Ví dụ:
- 1.000 request gốc tới Order.
- Mỗi request tạo tối đa 2 attempts tới Inventory.
- Tổng attempt tới Inventory không vượt giới hạn tương ứng với retry policy.
- Retry ratio không vượt retry budget.
- Request đã hết deadline không tiếp tục tạo attempt mới.
- Client timeout không tạo giao dịch trùng nếu server đã commit.

Cần có correlation giữa original request và attempt. Nếu chỉ có tổng request count ở gateway, không thể tính hệ số amplification tại dependency.

JUnit có thể kiểm tra observation:

~~~java
@Test
void retryAttemptsStayWithinTheBudget() {
    RetryObservation result = scenario.runWithInventoryTimeout();

    assertAll(
        () -> assertTrue(result.originalRequests() > 0),
        () -> assertTrue(result.attemptsPerOriginalRequest()
            <= configuredAttemptLimit),
        () -> assertTrue(result.retryRatio() <= retryBudgetRatio),
        () -> assertEquals(0, result.duplicateBusinessEffects())
    );
}
~~~

Không đặt retry count chỉ dựa vào giả định về thư viện. Xác minh maxAttempts có bao gồm lần gọi đầu hay chỉ số lần retry bổ sung. Kiểm tra cả retry tại client, gateway, service mesh và callee.

## 13. Kiểm thử overload và admission control

Quá tải cần được kiểm thử có kiểm soát. JUnit điều phối generator và assertion; load generator phải chứng minh đã tạo đủ tải.

Các yếu tố cần xác định:
- Target/offered RPS.
- Achieved/sent RPS.
- Concurrent in-flight requests.
- Ramp-up và steady-state window.
- Payload mix và hành trình nghiệp vụ.
- Generator CPU, memory, network và socket saturation.
- Dependency quota và capacity.
- Ngưỡng dừng an toàn.

Điều kiện đạt có thể là:
- Hệ thống từ chối sớm khi vượt capacity theo status/response contract.
- Queue không vượt giới hạn.
- Thread và connection pool không tăng vô hạn.
- Error rate và latency trong phần tải được chấp nhận vẫn đạt objective.
- Khi giảm tải, backlog drain và service phục hồi trong deadline.
- Các request bị từ chối không tạo side effect một phần ngoài contract.

Không gọi overload test là PASS nếu load generator bão hòa trước SUT. Trong trường hợp đó, hệ thống chưa chịu tải mục tiêu và kết quả phải INCONCLUSIVE.

## 14. Kiểm thử chạy dài hạn (soak test)

Soak test tìm các vấn đề tích lũy theo thời gian: memory retention, thread leak, connection leak, queue growth, log volume, cache growth, retry accumulation và degradation chậm.

JUnit có thể khởi tạo, giám sát và kết thúc một soak run; không nên nhồi một vòng lặp ngắn vào test rồi gọi đó là long-running test. Cần có workload profile kéo dài, telemetry liên tục và artifact theo thời gian.

Một giả thuyết có thể là: dưới workload ổn định trong thời gian xác định, heap used sau GC, số thread, connection pool pending và oldest queue age không có xu hướng tăng không kiểm soát; SLI vẫn trong objective.

Các tiêu chí:
- Workload achieved rate nằm trong biên.
- Sample và telemetry đầy đủ.
- Heap after-GC có xu hướng ổn định sau warm-up.
- RSS không tiến gần memory limit theo xu hướng không kiểm soát.
- Thread/connection count không tăng bất thường.
- Queue oldest age và depth không tăng liên tục.
- Error rate, retry ratio và p99 không drift vượt ngưỡng.
- Không có giao dịch bị mất hoặc duplicate.
- Sau khi dừng tải, hệ thống drain và phục hồi.

Tách warm-up window khỏi steady-state measurement. Không so sánh metric trước khi cache/JIT warm-up với steady-state nếu mục tiêu là xu hướng dài hạn. Ghi rõ cửa sổ và cách loại warm-up trong báo cáo.

## 15. Kiểm thử failover và RTO

Failover test cần xác định điểm bắt đầu và điểm kết thúc của RTO. Một định nghĩa thực dụng có thể đo từ thời điểm fault được xác nhận làm mất khả năng phục vụ đến thời điểm synthetic transaction đại diện thành công ổn định trên target mới.

Không dùng thời điểm lệnh failover được gửi làm mốc duy nhất nếu failover chưa thực sự xảy ra. Cũng không dùng thời điểm process mới khởi động làm kết thúc nếu người dùng vẫn chưa ghi/đọc được.

JUnit scenario cần:
1. Ghi baseline và transaction marker.
2. Kích hoạt fault trên primary trong phạm vi đã duyệt.
3. Xác minh primary mất khả năng phục vụ hoặc bị fence theo giả thuyết.
4. Quan sát failover và role transition.
5. Gửi synthetic read/write theo hợp đồng.
6. Ghi recovery time.
7. Đối soát dữ liệu và xác nhận chỉ có writer hợp lệ.
8. Xác minh SLI ổn định trong cửa sổ sau failover.

Một điều kiện đạt RTO có thể là recovery duration nhỏ hơn objective, nhưng cần thêm điều kiện dữ liệu và split-brain. Khôi phục nhanh mà ghi vào hai primary không phải failover thành công.

## 16. Kiểm thử RPO và tính nhất quán dữ liệu

RPO liên quan đến lượng dữ liệu có thể mất sau sự cố. Test cần phân biệt transaction đã được gửi, transaction đã được xác nhận commit và transaction chỉ mới có kết quả không rõ.

Tạo các transaction marker với ID tăng dần hoặc sequence có thể đối soát:
- Ghi command ID và thời điểm.
- Chờ xác nhận commit từ hệ thống.
- Ghi lại watermark cuối đã xác nhận.
- Kích hoạt failover.
- Truy vấn target mới.
- So sánh transaction đã xác nhận với dữ liệu phục hồi.
- Đo khoảng mất dữ liệu theo định nghĩa RPO.
- Kiểm tra uniqueness và business invariant.

Không kết luận zero RPO chỉ từ việc không thấy mất dữ liệu trong một lượt thử nhỏ. Cần ghi replication mode, durability semantics, workload, failover point và số lượng transaction. Với transaction timeout không rõ kết quả, cần tra cứu trạng thái hoặc reconciliation trước khi phân loại là mất.

Ví dụ assertion:
~~~java
assertAll(
    () -> assertTrue(recovery.rpoSeconds() <= rpoObjectiveSeconds),
    () -> assertEquals(0, recovery.missingAcknowledgedTransactions()),
    () -> assertEquals(0, recovery.duplicateTransactionIds()),
    () -> assertTrue(recovery.businessInvariantsHold())
);
~~~

Các field của recovery observation là ví dụ. Mỗi điều kiện cần được tính từ nguồn authoritative và có khả năng truy vết tới transaction marker.

## 17. Kiểm thử eventual consistency

Trong hệ thống phân tán, một write có thể được commit ở nguồn trước khi xuất hiện ở replica hoặc read model. Test cần định nghĩa consistency contract:
- Read-your-writes.
- Monotonic reads.
- Eventual consistency trong thời hạn.
- Causal ordering.
- Version/sequence monotonicity.
- Không áp dụng event cũ lên trạng thái mới hơn.

Một assertion đọc ngay sau write có thể thất bại hợp lệ nếu contract cho phép propagation delay. Ngược lại, chờ tùy ý cho tới khi dữ liệu xuất hiện có thể che giấu vi phạm SLO.

Cần poll tới một deadline cụ thể và ghi thời gian hội tụ. Kiểm tra version hoặc sequence thay vì chỉ kiểm tra row tồn tại. Với event-driven projection, xác minh event ID đã được xử lý và read model đã áp dụng đúng version.

Điều kiện đạt có thể là:
- Read model hội tụ tới version đã commit trong 5 giây.
- Version không giảm khi đọc lặp.
- Event duplicate không tạo side effect lặp.
- Event đến sai thứ tự không làm trạng thái cuối lùi về version cũ.
- Sau recovery, mọi projection cần thiết hội tụ trong deadline.

## 18. Dùng ParameterizedTest cho ma trận fault

JUnit 5 ParameterizedTest cho phép chạy cùng một giả thuyết với nhiều loại fault hoặc cấu hình. Cần đảm bảo mỗi invocation dùng fixture và dữ liệu độc lập.

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest
@ValueSource(strings = {
    "connection-reset",
    "slow-response",
    "http-503"
})
void dependencyFaultRespectsTheRequestContract(String faultType) {
    try (ReliabilityFixture fixture =
             ReliabilityFixture.openIsolated()) {
        ScenarioResult result = fixture.runDependencyFault(faultType);

        assertTrue(result.faultWasConfirmed(), faultType);
        assertTrue(result.requestContractWasRespected(), faultType);
        assertTrue(result.recoveredWithinObjective(), faultType);
    }
}
~~~

ParameterizedTest hữu ích để kiểm tra cùng một contract trên nhiều fault class, timeout hoặc retry setting. Không nên nhân ma trận quá lớn nếu mỗi invocation dùng cùng môi trường và tạo contention. Giới hạn song song, tài nguyên và thời gian chạy cần được tính trước.

Nếu một fault type không được môi trường hỗ trợ, ghi nhận là NOT RUN/INCONCLUSIVE theo chính sách. Không bỏ qua silently rồi báo cả ma trận PASS.

## 19. RepeatedTest và độ ổn định qua nhiều lần chạy

RepeatedTest có thể kiểm tra một scenario có tính lặp lại trong các điều kiện tương tự. Ví dụ, chạy nhiều lần việc chuyển circuit breaker từ CLOSED sang OPEN rồi phục hồi. Tuy nhiên, lặp lại một test không tự tạo ra soak test hoặc kiểm tra thống kê đầy đủ.

~~~java
import org.junit.jupiter.api.RepeatedTest;
import org.junit.jupiter.api.RepetitionInfo;

@RepeatedTest(5)
void recoveryScenarioIsRepeatable(RepetitionInfo repetition) {
    try (ReliabilityFixture fixture =
             ReliabilityFixture.openIsolated(
                 "repetition-" + repetition.getCurrentRepetition())) {
        RecoveryResult result = fixture.executeRecoveryScenario();

        assertTrue(result.recovered());
        assertTrue(result.dataIsConsistent());
    }
}
~~~

Mỗi repetition phải có run ID, dữ liệu và resource scope riêng hoặc được reset hoàn toàn. Nếu state từ lần trước còn tồn tại, kết quả sau có thể phụ thuộc thứ tự. Ghi riêng kết quả từng repetition thay vì chỉ báo một kết quả tổng.

RepeatedTest không thay thế soak duration, workload profile hoặc confidence analysis. Nó chỉ giúp phát hiện tính không ổn định giữa các lượt độc lập.

## 20. Tổ chức suite bằng Nested và Tag

Có thể tổ chức suite theo hành trình hoặc loại fault:

~~~java
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Tag;

@Tag("reliability")
class OrderReliabilitySuite {

    @Nested
    class DependencyFailure {
        // Timeout, 5xx, connection reset
    }

    @Nested
    class Overload {
        // Admission, queue and recovery
    }

    @Nested
    class Failover {
        // Role change, RTO and RPO
    }

    @Nested
    class DataConsistency {
        // Replication, ordering and reconciliation
    }
}
~~~

Tag có thể phân biệt smoke, integration, reliability, destructive hoặc long-running. Pipeline CI có thể chạy smoke ở mỗi commit, còn failover hoặc soak test trong môi trường và cửa sổ phù hợp.

Không để tag che giấu test không chạy. Báo cáo pipeline cần cho biết test nào được chọn, test nào bị exclude và lý do. Một suite chỉ chạy unit tests không chứng minh reliability của hệ thống phân tán.

## 21. Quản lý tài nguyên dùng chung khi chạy song song

JUnit có @ResourceLock để điều phối xung đột giữa test trong cùng JUnit execution. Có thể dùng nó cho resource key mà test cùng process chia sẻ:

~~~java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
    value = "staging-primary-failover",
    mode = ResourceAccessMode.READ_WRITE
)
@Test
void primaryFailoverIsSafe() {
    // Exclusive scenario
}
~~~

ResourceLock không phải distributed lock. Nó không tự bảo vệ resource khi một pipeline khác hoặc runner khác chạy cùng lúc. Với môi trường dùng chung giữa nhiều process/CI job, cần semaphore hoặc lease ở hệ thống điều phối bên ngoài, kèm owner, expiry và fencing phù hợp.

Một bài failover hoặc restore có thể cần exclusive lease. Các bài read-only độc lập có thể dùng quota giới hạn. Mỗi test phải release lease sau cleanup; nếu runner bị kill, lease TTL và watchdog phải giữ môi trường an toàn.

Không chạy hai test cùng thay đổi primary, network policy hoặc dữ liệu authoritative trên một target nếu chưa có thiết kế phối hợp.

## 22. Extension để gắn metadata và lifecycle

JUnit Extension cho phép tái sử dụng logic setup, parameter injection và báo cáo. Có thể dùng extension để:
- Sinh run ID.
- Cấp resource lease.
- Ghi test metadata.
- Bắt đầu evidence collector.
- Thu kết quả khi test thành công hoặc thất bại.
- Thực hiện cleanup và xác minh resource đã được giải phóng.

Một extension cần có hợp đồng rõ và tránh nuốt exception cleanup. Nếu test fail và cleanup cũng fail, báo cáo phải giữ cả hai thông tin. Không che lỗi gốc bằng lỗi cleanup.

Một cách tiếp cận đơn giản là tạo fixture trong BeforeEach và đóng trong AfterEach. Extension hữu ích khi nhiều suite dùng cùng một quy trình và cần chuẩn hóa metadata. Không tạo framework tổng quát quá phức tạp cho một vài test đơn giản.

## 23. Assertion cho fault injection phải xác nhận fault thật

Test có thể gọi API fault injector nhưng request đó chỉ xác nhận yêu cầu đã được gửi. Cần một bước xác nhận trạng thái active:
- Injector trả resource ID và fault ID.
- Target selector khớp đúng service/instance.
- Metric hoặc probe ở target cho thấy fault đang tác động.
- Thời gian bắt đầu và kết thúc được ghi.
- Fault không vượt blast radius.
- Sau remove, trạng thái trở về bình thường.

Nếu test kiểm tra ứng dụng trong khi fault chưa active, kết quả không chứng minh giả thuyết. Nếu fault active ở sai target, kết quả cũng không hợp lệ.

Fault controller nên có TTL và kill switch. Test cần lưu fault ID để cleanup chính xác. Không dùng lệnh cleanup chung có thể gỡ fault của một test khác.

## 24. Assertion cho recovery và cleanup

Recovery không chỉ là endpoint trả 200 sau khi fault bị gỡ. Cần xác minh:
- Dependency thật sự phục hồi.
- Readiness và synthetic transaction đạt.
- Retry rate trở lại baseline hợp lý.
- Circuit breaker không flapping.
- Queue/backlog drain trong deadline.
- In-flight request và worker được giải phóng.
- Data consistency và business invariant được giữ.
- Không còn fault rule hoặc lease do test tạo.
- Tài nguyên có thể được cấp cho run tiếp theo.

Một test có thể PASS về hành vi SUT nhưng FAIL ở cleanup. Đây vẫn là lỗi vận hành của test và có thể làm hỏng test sau. Báo cáo nên tách scenario outcome và cleanup outcome.

Cleanup phải idempotent: gọi lại không tạo thêm tác động và không xóa resource thuộc run khác. Với dữ liệu, chỉ xóa fixture có ownership key của test.

## 25. Thu thập bằng chứng từ nhiều nguồn

JUnit assertion cần dựa trên observation có nguồn. Bộ evidence thường gồm:

| Nguồn | Dữ liệu |
|---|---|
| JUnit report | Test ID, start/end, assertion, exception và outcome |
| Run metadata | Run ID, scenario, environment, version và owner |
| Load generator | Offered/achieved rate, concurrency, errors và saturation |
| Metrics | SLI, latency histogram, CPU, memory, pool và queue |
| Logs | Fault event, application error, retry và recovery transition |
| Traces | Request path, hop latency, attempt và correlation |
| Database | Transaction marker, version, replication watermark và reconciliation |
| Broker | Publish acknowledgement, offset, consumer lag và redelivery |
| Fault controller | Fault requested, confirmed, removed và target |
| Orchestrator | Pod/instance role, readiness, restart và endpoint routing |

Mọi artifact cần liên kết bằng run ID và time window. Dùng trace ID cho request-level correlation; tránh dùng ID không giới hạn làm metric label. Đồng bộ timestamp giữa máy và ghi clock skew nếu có.

JUnit report nên chứa đường dẫn hoặc reference an toàn tới artifact, không nhúng secret hay heap dump lớn vào báo cáo chung.

## 26. Phân loại PASS, FAIL, INCONCLUSIVE và ABORTED

Không phải mọi test không xanh đều chứng minh SUT lỗi. Cần phân biệt kết quả:

- **PASS:** stimulus được xác nhận, workload đạt, observation đầy đủ và tất cả điều kiện đạt thỏa mãn.
- **FAIL:** điều kiện thử hợp lệ nhưng một hoặc nhiều tiêu chí hệ thống không đạt.
- **INCONCLUSIVE:** fault không được xác nhận, generator không đạt tải, telemetry thiếu hoặc target không đúng nên không thể kết luận.
- **ABORTED:** safety guard hoặc operator dừng test trước khi hoàn tất.
- **CLEANUP_FAILED:** scenario kết thúc nhưng tài nguyên/fault chưa được xác minh giải phóng.

JUnit có thể biểu diễn một số trường hợp bằng failed, aborted hoặc skipped, nhưng báo cáo reliability nên lưu classification riêng để không nhầm test không chạy với test đã PASS. Assumptions của JUnit có thể abort test khi prerequisite không có; chỉ dùng khi đó thực sự là điều kiện môi trường không thỏa và đã ghi lý do.

Không biến mọi lỗi setup thành skipped. Nếu cấu hình test sai hoặc fixture không thể khởi tạo vì regression của test harness, đó có thể là lỗi cần xử lý.

## 27. Tránh test flaky và kết luận sai

Một reliability test flaky thường có một trong các nguyên nhân:
- Không cô lập dữ liệu và resource.
- Dùng sleep cố định thay cho điều kiện hội tụ.
- Dựa vào clock không đồng bộ.
- Workload hoặc generator không ổn định.
- Assertion dựa trên sample quá nhỏ.
- Không tách warm-up khỏi measurement window.
- Fault không được xác nhận.
- Cleanup không hoàn tất trước test kế tiếp.
- Chạy song song gây contention ngoài budget.
- Dùng timeout preemptive nhưng công việc phía server vẫn tiếp tục.
- Chỉ kiểm tra health endpoint mà không kiểm tra business journey.

Cách giảm flaky:
1. Dùng fixture và run ID độc lập.
2. Đặt deadline cho từng pha.
3. Poll trạng thái quan sát được.
4. Đo elapsed time bằng monotonic clock.
5. Ghi baseline và load achieved.
6. Kiểm tra telemetry completeness.
7. Cô lập hoặc khóa tài nguyên xung đột.
8. Xác minh fault và cleanup.
9. Dùng ngưỡng có nguồn từ SLO hoặc test specification.
10. Giữ artifact của lần chạy thất bại để điều tra.

Không tăng timeout liên tục chỉ để test xanh. Nếu test thường xuyên cần thêm thời gian, cần điều tra workload, queue, resource contention hoặc điều kiện môi trường.

## 28. Ví dụ test hoàn chỉnh cho dependency recovery

Ví dụ sau minh họa cấu trúc; các interface harness phải được triển khai trong dự án:

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class InventoryRecoveryReliabilityTest {

    @Test
    void serviceRecoversAfterInventoryTimeoutIsRemoved() {
        try (ReliabilityFixture fixture =
                 ReliabilityFixture.openIsolated()) {

            Baseline baseline = fixture.captureBaseline();
            FaultHandle fault = fixture.injectTimeout(
                "inventory",
                Duration.ofSeconds(2)
            );

            try {
                assertTrue(fixture.faultIsConfirmed(fault));

                ScenarioObservation duringFault =
                    fixture.runOrderWorkload(Duration.ofMinutes(2));

                assertAll(
                    () -> assertTrue(duringFault.generatorReachedTarget()),
                    () -> assertTrue(duringFault.retryRatio()
                        <= fixture.retryBudget()),
                    () -> assertTrue(duringFault.orderContractRespected()),
                    () -> assertEquals(
                        0,
                        duringFault.duplicateBusinessEffects()
                    )
                );
            } finally {
                fixture.removeFault(fault);
            }

            RecoveryObservation recovery =
                fixture.awaitRecovery(Duration.ofSeconds(60));

            assertAll(
                () -> assertTrue(recovery.dependencyIsHealthy()),
                () -> assertTrue(recovery.syntheticOrderSucceeded()),
                () -> assertTrue(recovery.queueDrained()),
                () -> assertTrue(recovery.sliReturnedToObjective()),
                () -> assertTrue(recovery.noActiveFaults()),
                () -> assertTrue(recovery.noOutstandingLease())
            );
        }
    }
}
~~~

Ví dụ minh họa cách tách baseline, fault, workload, remove và recovery. Trong triển khai thực, cần lưu baseline vào báo cáo, dùng deadline và threshold đã phê duyệt, bảo đảm removeFault có xác nhận, và nếu cleanup trong finally thất bại thì không bỏ qua lỗi đó.

## 29. Ví dụ test cho failover và RTO/RPO

~~~java
@Test
void failoverRestoresServiceWithinObjectives() {
    try (FailoverFixture fixture = FailoverFixture.openIsolated()) {
        TransactionWatermark acknowledged =
            fixture.writeAcknowledgedMarkers();

        long startNanos = System.nanoTime();
        fixture.triggerPrimaryFailure();

        fixture.awaitNewPrimaryAndSyntheticWrite(
            Duration.ofSeconds(90)
        );

        long recoveryNanos = System.nanoTime() - startNanos;
        double recoverySeconds = recoveryNanos / 1_000_000_000.0;

        RecoveryEvidence evidence =
            fixture.reconcileAgainst(acknowledged);

        assertAll(
            () -> assertTrue(recoverySeconds
                <= fixture.rtoObjectiveSeconds()),
            () -> assertTrue(evidence.rpoSeconds()
                <= fixture.rpoObjectiveSeconds()),
            () -> assertEquals(0, evidence.missingAcknowledgedWrites()),
            () -> assertEquals(0, evidence.duplicateWrites()),
            () -> assertTrue(evidence.singleWriterInvariantHolds()),
            () -> assertTrue(evidence.syntheticJourneySucceeded())
        );
    }
}
~~~

Điểm bắt đầu của RTO trong ví dụ cần được thay bằng timestamp fault được xác nhận, không chỉ thời điểm gọi trigger nếu injector có độ trễ. Điểm kết thúc là synthetic write thành công và trạng thái được xác minh, không chỉ là primary mới báo healthy.

RPO cần được tính từ transaction đã xác nhận commit và dữ liệu phục hồi. Với hệ thống có transaction unknown, reconciliation phải xác định kết quả trước khi phân loại mất dữ liệu.

## 30. CI, môi trường và phân tầng thời gian chạy

Không phải mọi reliability test nên chạy ở mọi pull request. Có thể chia suite:
- **Fast contract/smoke:** kiểm tra cấu hình, API contract và test logic không phá hủy.
- **Integration:** xác minh transaction, dependency và dữ liệu trong môi trường cô lập.
- **Reliability fault tests:** tiêm lỗi có kiểm soát, có lease và safety guard.
- **Long-running soak:** chạy theo lịch hoặc trong môi trường chuyên dụng.
- **Failover/restore:** chạy theo cửa sổ kiểm thử có chuẩn bị và quyền điều phối phù hợp.

CI cần báo rõ suite nào đã chạy. Không gộp kết quả smoke xanh thành tuyên bố toàn bộ reliability suite đạt. Test destructive phải có environment guard, target allowlist, resource lease và timeout tổng.

Một pipeline có thể dùng JUnit tags để chọn nhóm test, nhưng scheduler bên ngoài vẫn cần giới hạn concurrency theo cluster, database và fault domain. @ResourceLock chỉ bảo vệ các test trong cùng execution; nó không thay thế distributed lease giữa runner.

## 31. Những assertion không đủ để chứng minh reliability

Một số kiểm tra trông hợp lý nhưng không đủ:
- Health endpoint trả 200: không chứng minh business journey thành công.
- Process vẫn chạy: không chứng minh request thread còn capacity.
- Primary mới được promote: không chứng minh writer cũ đã bị fence.
- Broker nhận event: không chứng minh consumer đã commit tác động.
- Queue depth giảm: không chứng minh dữ liệu không bị mất hoặc trùng.
- API trả 202: không chứng minh công việc bất đồng bộ đã hoàn tất.
- Test không ném exception: không chứng minh fault đã active.
- Test chạy dưới timeout: không chứng minh request phía server đã dừng.
- Replication lag gần 0: không chứng minh transaction đã xác nhận đều có ở replica.
- Một lượt test thành công: không chứng minh hành vi dài hạn hoặc xác suất hiếm.

Hãy nối assertion với invariant nghiệp vụ và bằng chứng ở nguồn authoritative. Mỗi kết luận cần nêu phạm vi, cửa sổ, workload và giới hạn đo.

## 32. Checklist trước khi merge một JUnit reliability test

- [ ] Tên test thể hiện giả thuyết và hành vi mong đợi.
- [ ] Target, initial state, stimulus, observation, threshold và recovery được mô tả.
- [ ] Service/module context và SLI/SLO liên quan được xác định.
- [ ] Fixture dùng dữ liệu và run ID riêng.
- [ ] Fault injector xác nhận đúng target và thời gian active.
- [ ] Load generator chứng minh achieved rate và không bão hòa.
- [ ] Timeout và deadline được đặt ở đúng hop.
- [ ] Retry, idempotency và side effect được kiểm tra.
- [ ] Assertion dùng ngưỡng đo được và nguồn dữ liệu rõ.
- [ ] Eventual consistency được poll theo deadline, không sleep tùy tiện.
- [ ] RTO/RPO có start/end marker và transaction evidence.
- [ ] Cleanup chạy khi test fail và có watchdog/TTL cho runner crash.
- [ ] Resource lock phù hợp; tài nguyên dùng chung giữa CI runner có distributed coordination.
- [ ] Telemetry completeness và artifact reference được kiểm tra.
- [ ] Kết quả phân biệt PASS, FAIL, INCONCLUSIVE, ABORTED và CLEANUP_FAILED.
- [ ] Test không tuyên bố rộng hơn phạm vi thực sự đã đo.

JUnit giúp diễn đạt reliability hypothesis thành các điều kiện có thể thực thi và xem lại. Giá trị của test đến từ sự nhất quán giữa giả thuyết, stimulus, workload, observation và assertion. Khi fault được xác nhận, tải đạt điều kiện, SLI/SLO và bất biến dữ liệu được đo từ nguồn đáng tin, recovery được kiểm chứng và cleanup hoàn tất, kết quả JUnit mới trở thành bằng chứng hữu ích cho độ tin cậy của hệ thống.
