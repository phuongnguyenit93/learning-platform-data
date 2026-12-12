# Chia shard theo tài nguyên và thời lượng thực tế

## 1. Vì sao tăng số shard chưa chắc làm CI nhanh hơn?

Một nền tảng học tập có bộ integration test chạy qua HTTP API, service, PostgreSQL, Redis, Kafka/RabbitMQ, WireMock và filesystem. Bộ test dùng JUnit, Spring TestContext, Testcontainers và fixture đã commit để kiểm tra những tương tác thật. Khi suite tăng lên vài trăm test classes, nhóm chia từ một CI job thành bốn jobs (shards), kỳ vọng thời gian chờ giảm còn một phần tư.

Nhưng kết quả thường không tuyến tính:

- Shard A chứa nhiều tests Kafka, chờ broker readiness, consumer rebalance và retry nên mất 18 phút; ba shards còn lại hoàn tất sau 5–8 phút. Pipeline vẫn phải đợi A.
- Mỗi shard khởi động lại Java, Spring application context và nhiều containers; tổng thời gian startup bị nhân lên.
- Bốn jobs cùng kết nối đến một PostgreSQL test server làm cạn connection pool và tăng lock waits.
- Broker Kafka nhỏ, Docker daemon, filesystem hoặc Redis bị tranh CPU, bộ nhớ, I/O; một test bình thường chạy 12 giây trở thành 90 giây.
- Nhiều tests cùng dùng schema, topic hoặc output path, khiến job này xóa fixture của job khác; lỗi bị gắn nhầm cho sản phẩm.
- Thời gian “dự đoán” lấy từ máy cá nhân không phản ánh runner thật, hoặc chỉ tính JUnit testcase mà bỏ qua migration/container bootstrap.

**Sharding** là phân chia tập test thành nhiều phần được thực thi đồng thời và tổng hợp kết quả. Đối với integration test, đơn vị chia cần được cân bằng theo **thời lượng thực tế**, đồng thời chịu **giới hạn tài nguyên và ranh giới cô lập**. Tách đều số lượng test class thường không đủ.

Bài thuộc chương **CI và báo cáo** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mục đích module là học thiết kế kiểm thử tích hợp để xác minh API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và isolation để tạo CI ổn định.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt sharding cấp CI với JUnit parallel execution, Gradle worker forks và requests đồng thời trong một test.
2. Thu thập actual durations từ JUnit XML và CI job timeline, không đếm hai lần startup.
3. Mô hình hóa nhu cầu CPU/RAM/DB connections, broker, cache, filesystem và Testcontainers theo từng test class/bundle.
4. Chọn LPT hoặc resource-aware planning để giảm shard chậm nhất mà không tăng flakiness.
5. Giữ các test dùng chung Spring context/container hợp lý, nhưng cô lập migration, fault injection và tài nguyên destructive.
6. Triển khai manifest và selection trong Gradle/CI matrix, chứng minh không thiếu và không trùng test.
7. Tổng hợp reporting với duration, critical path, retry rate, resource pressure và artifacts đủ để tái hiện.
8. Quyết định số shards dựa trên số liệu p50/p95, chi phí runner và mức độ ổn định.

## 2. Phân biệt bốn cấp song song

| Cấp | Ai lập lịch? | Đơn vị chạy | Điều có thể chia sẻ |
| --- | --- | --- | --- |
| Concurrent operations trong test | Executor, HTTP client, ứng dụng | Hai requests/events của **cùng test** | Business key để cố ý kiểm tra race |
| JUnit Jupiter parallelism | JUnit engine | Test methods/classes | JVM, static state, Spring context |
| Gradle parallel test forks | Gradle `Test` task | Nhiều test JVM processes | Runner host, Docker daemon, external DB/broker |
| CI shards | CI orchestrator | Jobs/agents hoặc processes | Có thể cùng runner/node/shared infrastructure |

Nếu có bốn CI shards, mỗi shard đặt `maxParallelForks=3` và JUnit methods chạy đồng thời, tải thật có thể lớn hơn nhiều so với “bốn”. Cần ghi rõ topology trước khi đánh giá tốc độ.

Hai HTTP requests cùng ghi danh một học viên vào cùng khóa học **trong một test** là cạnh tranh có chủ đích. Hai test methods ở hai shards vô tình dùng cùng `studentId=42` là fixture collision. Sharding không được phá invariant nghiệp vụ hoặc che race bằng việc di chuyển tests.

## 3. Đặt mục tiêu đo được cho stage

Nếu có `S` shards được chạy song song, stage thường kết thúc khi **shard chậm nhất** hoàn tất:

\[
T_{\text{stage}} \approx T_{\text{queue}} + \max_{s \in 1..S} T_s + T_{\text{aggregation}}
\]

Trong một shard có các tests tuần tự:

\[
T_s \approx T_{\text{bootstrap},s} + \sum_{i \in s} T_i + T_{\text{teardown},s}
\]

Đây là **mô hình gần đúng**. Khi JUnit methods chạy song song, resource bị contention hoặc startup xảy ra trong test đầu, ta không thể chỉ cộng durations đơn giản.

Nhóm nên xác định các mục tiêu đồng thời:

- **Độ trễ phản hồi:** giảm p50/p95 wall time của stage.
- **Chi phí:** không tăng quá mức tổng runner-minutes, CPU/RAM/container usage.
- **Tính ổn định:** không tăng flaky rate, timeout, auto-rerun, missing events.
- **Tính bao phủ:** không test nào bị bỏ sót do planner/filter.
- **Khả năng tái hiện:** biết chính xác test nào chạy ở shard nào tại commit nào.
- **Cô lập:** tests không xóa rows, queue, cache keys hoặc files của shards khác.

Một kế hoạch nhanh hơn 2 phút nhưng làm Kafka integration tests thất bại ngẫu nhiên không phải kế hoạch tốt.

## 4. Thời lượng test khác thời lượng job như thế nào?

Một CI job có nhiều giai đoạn:

```mermaid
flowchart LR
    Q["Runner queue"] --> B["Checkout / build"]
    B --> C["JVM + containers"]
    C --> S["Spring context / migrations"]
    S --> T["JUnit tests"]
    T --> R["Reports + teardown"]
```

JUnit XML thường ghi `time` của từng testcase/suite. CI timeline lại đo runner provisioning, download, checkout, Gradle, image pull, migration, container startup và report upload. Nếu planner chỉ biết thời gian testcase, nó bỏ qua các overhead có thể lặp mỗi shard.

| Chỉ số | Nguồn | Dùng để làm gì |
| --- | --- | --- |
| Testcase duration | JUnit XML | Ước lượng độ dài method/class |
| Test class/bundle duration | Tổng hợp XML hoặc test listener | Đơn vị phân phối theo class |
| Spring context startup | App/TestContext logs, metrics | Quyết định grouping/affinity |
| Container startup + readiness | Testcontainers logs | Tính setup cho DB, broker, Redis |
| Gradle test task elapsed | Gradle/CI task span | Nhận biết fork/compile overhead |
| Job elapsed wall time | CI platform | Critical path và SLA |
| Queue time | CI scheduler | Phân biệt thiếu runner với test chậm |
| Peak RSS/CPU/disk/DB connections | Runner và dependency metrics | Giới hạn số jobs chạy đồng thời |
| Retry/failure count | Test report/CI | Đo flakiness và chi phí chạy lại |

**Không cộng `testsuite.time` và `testcase.time` cùng lúc nếu chúng phản ánh cùng một giai đoạn.** Một testcase có thể bao gồm setup được khởi chạy lazy trong `@BeforeAll` hoặc Spring context; không tính thêm đúng phần setup đó lần nữa.

## 5. Thu thập actual durations từ JUnit XML

Một report XML điển hình:

```xml
<testsuite name="com.example.it.EnrollmentIT"
           tests="2" failures="0" skipped="0" time="15.700">
  <testcase classname="com.example.it.EnrollmentIT"
            name="enrollsLearner" time="9.400"/>
  <testcase classname="com.example.it.EnrollmentIT"
            name="rejectsClosedCourse" time="6.300"/>
</testsuite>
```

Để đưa vào planner, cần:

1. Gom **mọi** shard reports của đúng run; không bỏ reports từ job fail.
2. Gắn dữ liệu với `commit SHA`, runner profile, JDK/Gradle version, test class, shard và attempt.
3. Phân biệt passed, failed, skipped, aborted, retried, timeout, cancelled.
4. Dùng fully-qualified class ID làm bundle mặc định; parameterized/dynamic test invocations cần identity bền vững nếu chia sâu đến method.
5. Cẩn thận XML chỉ chứa testcase đã thực thi; nếu class không được discover, report không ghi lại việc bị bỏ sót.
6. Khi suite chạy JUnit concurrent tests, tổng durations testcase không phải wall time của task.
7. Loại khỏi thống kê clean-pass các lần test bị cắt vì runner kill/timeout, nhưng **giữ trong báo cáo lỗi**.
8. Không gán thời gian bằng 0 cho skipped/new test; cần một fallback dự đoán.
9. Giữ raw artifacts và quy tắc tổng hợp để audit khi có bất thường.

### Một bản ghi lịch sử hợp lý

```text
run_id=ci-298
commit=abcd1234
runner_profile=linux-4cpu-8gb
shard=2
test_class=com.example.it.EnrollmentIT
duration_seconds=92.4
status=PASSED
attempt=1
cold_start=true
resources=POSTGRES,KAFKA
```

Lưu ý thời gian “92.4” chỉ có nghĩa trong runner profile và phân loại cold/warm tương ứng; không mặc định đem so trực tiếp với dữ liệu của một máy có CPU/broker topology khác.

## 6. Tính dự đoán khi thời lượng biến thiên

Một test có thể chạy 20 giây ở trạng thái ổn định nhưng 80 giây khi Docker pull image, database migrate hoặc broker phải rebalance. Dùng một giá trị trung bình đơn giản dễ gây phân phối lệch.

Các giá trị hữu ích:

| Thống kê | Câu hỏi nó trả lời |
| --- | --- |
| Median/p50 | Thời lượng điển hình là bao nhiêu? |
| p90/p95 | Các lần chạy chậm có thể dài đến đâu? |
| IQR/variance | Test có thường dao động mạnh không? |
| EWMA | Những runs gần đây quan trọng hơn như thế nào? |
| Cold-start setup | Phần thời gian lặp khi mở shard mới? |
| Retry frequency | Test có làm tăng chi phí rerun không? |

Ví dụ dự đoán kiểu EWMA:

\[
d_{\text{new}} = \alpha d_{\text{latest}} + (1-\alpha)d_{\text{previous}}
\]

Chọn `0 < α <= 1`, phân nhóm theo runner profile. Nếu test mới không có lịch sử, dùng fallback theo resource category (DB/Kafka-heavy thường khác HTTP-only) và đánh dấu mức tin cậy thấp.

**Đừng coi p95 từ vài samples là một phân vị ổn định.** Cần đủ lịch sử hoặc kết hợp fallback. Không để một outlier do outage làm thay đổi toàn bộ lịch chia vĩnh viễn; giữ outlier để chẩn đoán và có cơ chế kiểm soát dữ liệu đầu vào.

### Tách cold startup khỏi test execution

Nếu JUnit report đã tính khởi động container ở testcase đầu, không được cộng startup lần nữa. Có hai mô hình nhất quán:

- Giữ nguyên duration đo có startup vào class/bundle, rồi không cộng thêm setup tương ứng.
- Đo startup riêng, trừ ra khỏi class execution, rồi cộng setup một lần cho mỗi shard/resource có dùng.

Cách thứ hai hữu ích khi gom nhiều classes dùng chung Spring context/container, nhưng đòi hỏi instrumentation tốt.

## 7. Resource signature của test là metadata quan trọng

Một resource-aware planner cần biết test **tiêu thụ gì** và **có phá gì không**:

```text
EnrollmentApiIT:
  p50: 45s
  p90: 66s
  resources: [POSTGRES, HTTP]
  isolation: tenant_and_operation_ids
  exclusive: false

KafkaConsumerIT:
  p50: 125s
  p90: 175s
  resources: [POSTGRES, KAFKA]
  isolation: dedicated_topic_and_group
  exclusive: false

MigrationCompatibilityIT:
  p50: 110s
  p90: 145s
  resources: [POSTGRES]
  mutation: schema_ddl
  isolation: own_schema_or_container
  exclusive_if_shared: true

BrokerRecoveryIT:
  p50: 150s
  p90: 225s
  resources: [KAFKA, NETWORK_PROXY]
  mutation: broker_availability
  isolation: dedicated_broker_container
```

Từ “cần PostgreSQL” không đủ để kết luận hai tests không được đồng thời. Hai tests CRUD với business IDs/schema riêng có thể chia cùng DB; một test `DROP SCHEMA` trên schema chung thì không.

### Danh mục resource

| Nhóm | Chi phí chính | Rủi ro nếu chạy song song |
| --- | --- | --- |
| HTTP-only | JVM/CPU, stub server | Global stub reset, port conflict |
| PostgreSQL CRUD | Connections, locks, I/O | Fixture collisions, pool saturation |
| Migration/DDL | Database locks, schema changes | Thay cấu trúc khi test khác query |
| Kafka/RabbitMQ | Broker CPU, partitions, connections | Topic/group/queue collision, lag |
| Redis/cache | Memory, TTL, requests | `FLUSHDB`, key collisions |
| File/object storage | Disk/network I/O | Path/prefix collision, cleanup chéo |
| Heavy end-to-end | Đồng thời nhiều resource | Saturation, async completion chậm |
| Network fault | Proxy/container lifetime | Toxic phá connection của test khác |

Cấp namespace riêng là cơ sở, nhưng vẫn phải giới hạn CPU, RAM, connections và throughput của những servers dùng chung.

## 8. Affinity: gom test nào với nhau để giảm startup?

**Resource affinity** nghĩa là ưu tiên đặt những classes có thể dùng chung setup trong một shard. Ví dụ:

- Nhiều classes dùng cùng `@SpringBootTest` context/profile và PostgreSQLContainer với lifetime thích hợp.
- Hai Kafka consumer tests cùng cluster/topic namespace của một class group, listener setup dùng chung.
- Các tests Redis cache có thể reuse container và Spring CacheManager nhưng vẫn tách key prefixes/fixture IDs.

Nếu mỗi test class chạy 15 giây nhưng Spring context cần 40 giây để tạo, chạy tất cả lớp đó trên các shards khác nhau có thể nhân overhead đáng kể. Tuy nhiên, chỉ gom cùng shard **không bảo đảm** context/cache reuse: Spring context cache phụ thuộc configuration và lifecycle; Testcontainers container static-per-class có thể bị JUnit extension dừng sau mỗi class.

### Anti-affinity: những thứ phải tách

- Test restart DB/broker không được làm sập shared resource của tests khác.
- Test migration destructive phải có schema/container riêng hoặc serialization đúng phạm vi.
- Test reset WireMockServer dùng chung không được chạy đồng thời với test đang gọi stub.
- Test thay system timezone/global JVM properties có thể ảnh hưởng mọi class trong cùng JVM.
- Nhiều Kafka-heavy shards chạy cùng một broker nhỏ cần quota/concurrency cap.

**Shard riêng không đồng nghĩa resource riêng.** Nếu tất cả shards vẫn dùng chung một Kafka cluster, test stop broker có thể làm toàn pipeline thất bại.

## 9. LPT: cân tải bằng thời gian lớn trước

**Longest Processing Time first (LPT)** là heuristic đơn giản:

1. Sắp classes/bundles giảm dần theo predicted duration.
2. Lần lượt gán bundle tiếp theo vào shard đang có predicted load thấp nhất.
3. Sau đó đánh giá các resource constraints và setup overhead.

Ví dụ tám bundles:

| Bundle | Nội dung | Duration | Resource chính |
| --- | --- | ---: | --- |
| A | Enrollment DB | 120 s | PostgreSQL |
| B | Kafka consumer | 100 s | Kafka |
| C | Progress DB | 80 s | PostgreSQL |
| D | Cache projection | 65 s | Redis |
| E | HTTP gateway | 55 s | HTTP |
| F | Transaction rollback | 45 s | PostgreSQL |
| G | File export | 35 s | Filesystem |
| H | Validation | 25 s | HTTP |

Tổng 525 giây. Với ba shards, lý tưởng là `525 / 3 = 175` giây **test execution** mỗi shard.

LPT có thể tạo:

| Shard | Bundles | Test execution |
| --- | --- | ---: |
| 1 | A(120) + F(45) | **165 s** |
| 2 | B(100) + E(55) + H(25) | **180 s** |
| 3 | C(80) + D(65) + G(35) | **180 s** |

Nếu trước đó chia ngẫu nhiên thành `220/180/125`, critical shard giảm từ 220 xuống 180 giây (~18%) trên phần test-only. Nhưng đây **chưa** là CI wall-time vì có startup, Gradle, Docker và contention.

### Thêm setup cost

Giả sử setup chung mỗi shard là 15 giây; khởi động PostgreSQL thêm 45 giây, Kafka 60 giây, Redis 15 giây. Đây là số **minh họa**, không phải benchmark chuẩn.

| Shard | Tests | Setup chung | Setup dependency | Tổng xấp xỉ |
| --- | ---: | ---: | ---: | ---: |
| 1 (DB) | 165 | 15 | 45 | **225 s** |
| 2 (Kafka) | 180 | 15 | 60 | **255 s** |
| 3 (DB+Redis) | 180 | 15 | 45+15 | **255 s** |

LPT đã cân được execution nhưng stage vẫn do shards 2/3 quyết định. Nếu cùng một PostgreSQL instance chạy chung thay vì startup per shard, công thức đổi, và contention giữa shards có thể tăng. Cần đo topology thật.

## 10. So sánh thuật toán chia shard

| Cách chia | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Đều số class | Dễ triển khai | Classes có duration rất khác nhau |
| Hash class name modulo N | Ổn định với cùng N | Có thể lệch tải, đổi N làm nhiều class di chuyển |
| Round robin sau sắp thời lượng | Tốt hơn chia đều số class | Không luôn chọn shard nhẹ nhất |
| LPT greedy | Phân bố tải dự đoán thường tốt | Không xét setup/resources |
| Context/resource bundling | Giảm bootstrap/context churn | Một bundle có thể quá lớn |
| Resource-aware greedy | Duration + startup + quota | Cần metadata và validation |
| Constraint scheduler | Có capacity/exclusive/resource policies | Quản trị phức tạp hơn |

Chọn thuật toán theo độ phức tạp cần thiết, không tự xây scheduler phân tán chỉ để giải quyết một suite vài chục tests. Nhưng một heuristic đơn giản cũng phải có **coverage validation** và **fail closed** khi manifest không hợp lệ.

## 11. Ví dụ Java 17: planner greedy cộng chi phí setup

Code sau minh họa cách gom tests theo estimated duration và resource setup. Nó chỉ **lập plan**, không gọi JUnit hay khởi tạo container:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class ResourceShardPlanner {

    enum Resource { POSTGRES, KAFKA, REDIS, RABBIT, FILES }

    record Bundle(String testClass,
                  double seconds,
                  Set<Resource> resources) {}

    record Plan(List<List<Bundle>> shards,
                List<Double> predictedLoads) {}

    static Plan distribute(List<Bundle> tests,
                           int shardCount,
                           Map<Resource, Double> startupCost) {
        if (shardCount < 1) {
            throw new IllegalArgumentException("shardCount");
        }

        var shards = new ArrayList<List<Bundle>>();
        var used = new ArrayList<EnumSet<Resource>>();
        var loads = new double[shardCount];

        for (int i = 0; i < shardCount; i++) {
            shards.add(new ArrayList<>());
            used.add(EnumSet.noneOf(Resource.class));
        }

        var ordered = tests.stream()
            .sorted(Comparator.comparingDouble(
                Bundle::seconds).reversed())
            .toList();

        for (Bundle test : ordered) {
            if (!Double.isFinite(test.seconds())
                    || test.seconds() < 0) {
                throw new IllegalArgumentException("duration");
            }

            int chosen = -1;
            double chosenLoad = Double.POSITIVE_INFINITY;

            for (int s = 0; s < shardCount; s++) {
                double extra = 0.0;
                for (Resource r : test.resources()) {
                    if (!used.get(s).contains(r)) {
                        extra += startupCost.getOrDefault(r, 0.0);
                    }
                }

                double next = loads[s] + test.seconds() + extra;
                if (next < chosenLoad) {
                    chosen = s;
                    chosenLoad = next;
                }
            }

            shards.get(chosen).add(test);
            used.get(chosen).addAll(test.resources());
            loads[chosen] = chosenLoad;
        }

        var results = new ArrayList<Double>();
        for (double load : loads) results.add(load);
        return new Plan(shards, results);
    }
}
```

**Giới hạn của ví dụ:**

- Giả định trong một shard các tests dùng cùng resource có thể chia sẻ đúng setup cost một lần.
- Chưa kiểm tra exclusive tests, capacity DB/broker, Spring context cache keys, JUnit intra-shard concurrency hay ràng buộc phân tán giữa jobs.
- Chưa validate unique test IDs, nonnegative startup costs, input null và tình huống class mới không có duration.
- Chưa bảo đảm tối ưu toàn cục. Một planner thực tế phải kiểm tra constraints sau phân phối, có thể thử swaps hoặc grouping riêng.
- Không dùng thuật toán này để suy rằng những tests cùng dùng resource chắc chắn an toàn chạy đồng thời.

## 12. Capacity budget: không để nhiều shards tranh cùng nút nghẽn

Một mô hình sơ bộ về số shards tối đa đồng thời:

\[
S_{\max} \leq \min\left(
\left\lfloor \frac{CPU_{\mathrm{available}}}{CPU_{\mathrm{per\ shard}}}\right\rfloor,\;
\left\lfloor \frac{RAM_{\mathrm{available}}}{RAM_{\mathrm{per\ shard}}}\right\rfloor,\;
\left\lfloor \frac{DB_{\mathrm{connections}}}{DB_{\mathrm{connections\ per\ shard}}}\right\rfloor
\right)
\]

Đây chỉ là **ước lượng năng lực**, không phản ánh đầy đủ CPU burst, broker lag, disk I/O và các phase tải khác nhau.

Ví dụ hạ tầng kiểm thử (giả định):

```text
CI runner pool: 4 runners x 4 vCPU / 8 GiB
PostgreSQL shared:
  70 connections dành cho test
  DB-heavy shard dùng tối đa ~20
  -> không quá 3 DB-heavy shards cùng lúc
Kafka shared:
  đo ổn định với 2 consumer-heavy shards
  -> không quá 2 Kafka-heavy shards cùng lúc
Migration test:
  dùng container riêng hoặc độc quyền ở cấp shared DB
```

Nếu các shards nằm trên runners riêng nhưng vẫn kết nối cùng PostgreSQL/Kafka server từ xa, bottleneck đó **vẫn là shared**. Thay đổi số shards phải đồng thời xem `maxParallelForks`, số JUnit concurrent methods, Hikari pool size và thread count của Kafka listener.

## 13. Test độc quyền: nhận diện trước khi chia

Một số bài cần chạy isolated:

- DDL/migration thay schema chung, reset sequence hoặc drop database.
- Tắt/restart PostgreSQL, Kafka, RabbitMQ hoặc container dùng chung.
- Network fault bằng proxy dùng chung, firewall/global route.
- Đổi JVM default timezone, global system properties hoặc singleton mutable state.
- Legacy tests có fixed fixture IDs, `deleteAll`/`FLUSHDB`/purge queue toàn server.
- End-to-end scenario gồm nhiều bước phụ thuộc chung state không thể tách tùy ý.

Giải pháp:

1. Tạo resource/container riêng theo test owner.
2. Nếu không thể tách, chạy serial với lock có phạm vi bao trùm mọi job có thể chạm resource.
3. Giữ các bước liên quan trong một test class/bundle.
4. Refactor fixture/namespace để giảm số tests cần exclusive.

`@ResourceLock` của JUnit chỉ điều phối trong phạm vi JUnit engine/launcher tương ứng; **không** phải khóa giữa hai Gradle JVM forks hoặc CI jobs. Một “exclusive shard” không đủ nếu nó vẫn restart shared broker mà shard khác đang dùng.

## 14. Spring TestContext ảnh hưởng chiến lược sharding

`@SpringBootTest` có thể tạo context mất nhiều thời gian, nhất là khi kích hoạt HTTP server, migrations, Kafka listener hoặc Redis CacheManager. Spring TestContext cache giúp các test classes có cấu hình tương thích tái sử dụng context trong một JVM.

Ảnh hưởng:

- Tách cùng một nhóm classes sang nhiều CI jobs làm mỗi job phải tạo context riêng.
- `@DirtiesContext` invalidate cache, tăng startup nếu dùng nhiều.
- `@DynamicPropertySource` thay endpoint/schema theo class có thể gây mismatch với context cache/lifecycle nếu không thiết kế rõ.
- Container per class bị extension stop nhưng context vẫn cached có thể để lại stale connection.
- Gộp classes có singleton mutable test fixture lại có thể gây interference.

Chiến lược phù hợp là **context cohorts**: nhóm classes có configuration/lifecycle tương thích, có khả năng reuse, nhưng fixture của mỗi test vẫn có business IDs hoặc namespace riêng.

Đo số Spring contexts thực sự được khởi tạo và cache-hit rate; đừng giả định cùng annotation `@SpringBootTest` là đủ để reuse.

## 15. Testcontainers: cold start, reuse và tác động lên shard

Một Testcontainers-dependent test có thể tốn thời gian ở:

```text
Docker image pull
  -> container creation/network
  -> health/readiness
  -> migrations/seed data
  -> Spring client connection/listeners
  -> test execution
  -> teardown
```

**Mỗi shard là một môi trường khởi động riêng nếu chạy ở jobs khác nhau.** Tăng số shards làm tăng số container startups; thêm shards có thể chậm hơn nếu Docker host bị saturate.

Các chiến lược:

- Per-shard container có namespace riêng và lifecycle ổn định: dễ cô lập, chi phí bootstrap lặp lại.
- Container-per-suite/context: reuse khi classes trong shard tương thích.
- Shared external test DB/broker: startup ít hơn nhưng cần isolation nghiêm ngặt và capacity limits.
- Container riêng cho destructive scenarios: tránh ảnh hưởng cả suite.
- Không mặc định bật container reuse giữa CI runs khi test giả định dữ liệu rỗng; stale rows/topics/keys có thể ảnh hưởng lần chạy mới.

### Vòng đời Spring/containers

Static `@Container` do JUnit extension quản lý thường có lifetime theo class. Nếu cached Spring context trỏ vào container đã stop, class sau có thể fail `Connection refused`. Đồng bộ context/container lifetime hoặc dùng `@DirtiesContext` thích hợp.

Khi job fail, nên thu container logs liên quan cùng run/shard ID. Logs có thể chứa credentials hoặc dữ liệu nhạy cảm; lọc trước khi lưu artifact.

## 16. Gradle forks, JUnit parallelism và class ownership

Ví dụ Kotlin DSL khi dự án **đã tạo** task `integrationTest`:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    useJUnitPlatform()

    // Mỗi CI shard một worker JVM để kiểm soát tải.
    // Điều này không tắt JUnit parallel execution trong JVM.
    maxParallelForks = 1

    // Không ép fork JVM mới sau mỗi N test classes.
    forkEvery = 0
}
```

Nên nhìn **tổng concurrency** là tích hợp nhiều cấp, không lấy riêng `maxParallelForks` để kết luận. Nếu bốn CI shards, mỗi shard một JVM nhưng JUnit cho phép class/method concurrency, broker vẫn có thể nhận nhiều requests cùng lúc.

`forkEvery=1` tăng isolation JVM theo class nhưng mất context cache và khởi động lại Testcontainers/clients có thể tốn thời gian. Chỉ sử dụng khi có lý do thực (global state, memory leak), ưu tiên sửa fixture shared nếu có thể.

## 17. Gradle class filtering theo manifest

Mỗi shard phải có một tập class selectors do planner xuất ra. Với Gradle Kotlin DSL, ví dụ cho task `integrationTest` đã tồn tại:

```kotlin
import org.gradle.api.GradleException
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    useJUnitPlatform()

    val raw = providers.gradleProperty("shardClasses").orNull
    val required = providers.gradleProperty("requireShardManifest")
        .orNull == "true"

    if (required && raw.isNullOrBlank()) {
        throw GradleException("CI shard manifest missing")
    }

    if (!raw.isNullOrBlank()) {
        val selectors = raw.split(",")
            .map { it.trim() }
            .filter { it.isNotBlank() }

        require(selectors.isNotEmpty()) {
            "No test classes in shard manifest"
        }

        filter {
            isFailOnNoMatchingTests = true
            selectors.forEach { includeTestsMatching(it) }
        }
    }
}
```

Chọn fully-qualified class selectors, chẳng hạn `com.example.it.EnrollmentIT`. Tùy tên class, nested test và dynamic tests, cần xác minh filtering thực tế. Đoạn này **không tự discover tất cả test classes** hoặc sinh manifest; pipeline cần chuẩn bị nó ở bước planner.

Một suite lớn có hàng trăm class selectors không nên nhét tất cả vào CLI command line nếu vượt giới hạn; có thể dùng Gradle plugin/task đọc manifest từ file hoặc giải pháp test distribution đã được đánh giá phù hợp.

**Fail closed:** nếu CI cần manifest nhưng không có, phải fail thay vì chạy toàn suite trong mọi shard hoặc chạy 0 test mà báo xanh.

## 18. CI matrix: mỗi job chạy đúng manifest của mình

Ví dụ GitHub Actions dưới đây minh họa cách truyền class selectors vào Gradle. Đây là **mẫu cấu trúc**, không phải workflow đã chạy; task `integrationTest`, class names, runner và việc cấp Docker cho Testcontainers cần được cấu hình phù hợp dự án.

```yaml
name: Integration tests

on:
  pull_request:

jobs:
  integration:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        include:
          - shard: 0
            classes: "com.example.it.EnrollmentIT,com.example.it.ProgressIT"
          - shard: 1
            classes: "com.example.it.KafkaConsumerIT,com.example.it.OutboxIT"
          - shard: 2
            classes: "com.example.it.CacheIT,com.example.it.HttpGatewayIT"

    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run selected tests
        env:
          SHARD_INDEX: ${{ matrix.shard }}
          SHARD_CLASSES: ${{ matrix.classes }}
        run: >
          ./gradlew integrationTest
          -PrequireShardManifest=true
          "-PshardClasses=$SHARD_CLASSES"
          --no-daemon

      - name: Collect JUnit XML
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-shard-${{ matrix.shard }}
          path: build/test-results/integrationTest/*.xml
```

Trong một pipeline thật, class lists nên được tạo bởi planner ở một job đầu và truyền **manifest bất biến** sang các jobs, thay vì hardcode trong YAML. Mỗi manifest cần gắn commit SHA và plan version; các shards phải dùng cùng một bản phân phối. Với multi-module Gradle project, đường dẫn report và task path cần tính đến tên module, ví dụ `:backend:integrationTest`.

`fail-fast: false` cho phép các shards còn lại tiếp tục chạy để thu đủ bằng chứng khi một shard fail; nó **không** biến failure thành thành công. Pipeline aggregator vẫn phải fail nếu bất kỳ shard bắt buộc nào bị failed, cancelled hoặc thiếu report.

### Rủi ro của static manifest

- Thêm test class mới nhưng không cập nhật danh sách: test bị bỏ sót.
- Đổi tên/move class: selector không match, shard chạy 0 tests.
- Hai jobs đọc manifest ở hai commits khác nhau: kết quả không nhất quán.
- Thử lại một shard bằng danh sách hiện tại sau khi planner đã thay đổi: không tái hiện đúng thất bại.

Giải pháp là discovery → planning → validation → execution → reporting theo một phiên bản plan cố định.

## 19. Kiểm chứng mọi test được chạy đúng một lần

Giả sử:

- `D` là tập classes/bundles mà test discovery tìm thấy tại commit.
- `A_s` là tập classes/bundles planner giao cho shard `s`.

Hai invariant bắt buộc khi không cố ý chạy trùng:

\[
\bigcup_{s=1}^{S} A_s = D
\]

\[
A_i \cap A_j = \varnothing,\quad i \ne j
\]

Nếu một smoke test được **cố ý** chạy trên nhiều môi trường, ghi rõ trường hợp ngoại lệ và báo cáo duplication; không để nó làm sai quy tắc mặc định.

```text
Discovered: EnrollmentIT, OutboxIT, CacheIT, ExportIT

Shard 0: EnrollmentIT, CacheIT
Shard 1: OutboxIT, ExportIT

PASS:
  discovered == union(shards)
  no test class occurs in multiple shards

FAIL example:
  Shard 0: EnrollmentIT, CacheIT
  Shard 1: OutboxIT, CacheIT
  missing: ExportIT
  duplicate: CacheIT
```

Validator nên fail **trước khi test chạy** nếu thiếu/trùng selectors. Sau khi chạy, còn phải kiểm tra sự chênh lệch giữa planned và executed tests: skipped/aborted, dynamic tests hoặc JUnit conditions có thể khiến một class được gán nhưng không chạy testcase nào.

### Các trường hợp phải fail closed

- Class mới chưa có duration và không được planner assign.
- Planner tạo shard rỗng ngoài ý muốn.
- Filter dùng pattern không tồn tại nhưng Gradle vẫn exit thành công.
- Shard crash trước khi upload XML.
- CI job bị cancel, aggregator chỉ thấy reports của jobs còn lại.
- Một test bị disabled/skipped trái chính sách nhưng tổng report chỉ kiểm tra failures.
- Planner chạy trên commit khác với commit thực thi.

**Kết quả CI pass không hợp lệ nếu bộ test bắt buộc chưa được chạy đầy đủ.** Đây là một assertion của pipeline, quan trọng không kém assertion trong code.

## 20. Lập lịch hai tầng: class-to-shard và shard-to-resource

Một planner chia test classes cân bằng chưa đủ nếu nhiều shards cùng tranh tài nguyên ngoài.

**Tầng 1 — phân phối công việc:** xếp bundles lên shards theo duration, setup affinity và exclusive groups.

**Tầng 2 — cấp tài nguyên thực thi:** giới hạn số shards hoặc classes dùng PostgreSQL/Kafka/Docker cùng thời điểm, hoặc cấp riêng container/cluster khi test có mutation lớn.

Ví dụ chính sách minh họa:

```text
Runner pool:
  4 runners (4 vCPU, 8 GiB mỗi runner)

Shared PostgreSQL:
  60 connections dành cho tests
  peak 20 connections / DB-heavy shard
  -> <= 3 DB-heavy shards cùng lúc

Shared Kafka broker:
  thực nghiệm ổn định ở tối đa 2 consumer-heavy shards
  -> <= 2 Kafka-heavy shards cùng lúc

BrokerRecoveryIT:
  restart Kafka
  -> dedicated KafkaContainer, không đụng shared broker

MigrationIT:
  destructive DDL
  -> dedicated schema/container, hoặc serial constraint toàn jobs
```

Các con số chỉ minh họa; cần đo metrics thật. Nếu mỗi shard chạy ở runner riêng nhưng kết nối cùng broker từ xa, **broker vẫn là shared bottleneck**. Nếu mỗi shard có broker container riêng trên cùng Docker host, chúng vẫn chia sẻ host CPU/RAM/disk.

## 21. Tính đến rủi ro độ biến thiên và contention

Hai shards đều có median test time 6 phút nhưng có thể rất khác:

- Shard A: nhiều HTTP-only tests ổn định, p90 khoảng 6,5 phút.
- Shard B: Kafka retries, broker rebalances, network latency; p90 có thể tới 11 phút.

Nếu chỉ cân median, B dễ trở thành shard chậm nhất. Một heuristic dự đoán có thể cộng biên:

\[
d_{\text{plan}} =
d_{\text{median}} + \lambda
(d_{\text{p90}} - d_{\text{median}})
\]

`λ` là hệ số được chọn từ dữ liệu nội bộ và mục tiêu SLA, không phải hằng số chung. Khi ít samples, dùng fallback theo resource category thay vì tin tưởng p90 vô điều kiện.

### Độ chậm không đồng nghĩa flaky

Một test chạy chậm nhưng pass ổn định khác với test thất bại ngẫu nhiên. Test flaky cần điều tra **nguyên nhân** (shared fixture, thiếu consumer readiness, pool cạn, race thật, broker lỗi), không chỉ chuyển test sang shard ít người để “làm xanh”.

Nếu nhóm dùng quarantine, phải có owner, hạn xử lý, báo cáo số test bị quarantine và chính sách không bỏ qua các kiểm tra tích hợp trọng yếu.

## 22. Quyết định số shards: nhiều hơn không luôn nhanh hơn

Giả sử tổng execution time là 900 giây và mỗi shard có 60 giây setup cố định, các tests đều có thể phân phối đều, chưa tính tranh tài nguyên:

| Shards | Test time lý tưởng mỗi shard | Setup mỗi shard | Ước lượng stage |
| ---: | ---: | ---: | ---: |
| 1 | 900 s | 60 s | 960 s |
| 2 | 450 s | 60 s | 510 s |
| 3 | 300 s | 60 s | 360 s |
| 4 | 225 s | 60 s | 285 s |
| 6 | 150 s | 60 s | 210 s |

Đây là **ước lượng lý tưởng**, không phải kết quả thực tế. Khi tăng shard count:

- Tổng runner-minutes và setup repetition tăng.
- Có thể thiếu đủ classes để chia đều.
- Một class dài không thể chia nhỏ sẽ trở thành lower bound.
- Broker/DB shared capacity bị saturate, khiến `T_i` tăng.
- Docker image pull và startup có thể chậm khi chạy nhiều jobs.
- CI platform có thể thiếu runners, jobs phải xếp hàng.
- Aggregation/reports và network artifact upload cũng có chi phí.

So sánh nhiều cấu hình shard count trên các runs tương đương, đo **stage p50/p95, total runner-minutes, retry rate và peak resource usage**. Quyết định dựa trên ngân sách và mục tiêu chất lượng, không tự chọn số lớn nhất.

## 23. Điều kiện so sánh thời lượng giữa các lần chạy

Độ dài JUnit test phụ thuộc môi trường:

- CPU architecture, cores, RAM và Docker storage/network.
- Image đã cache hay cold pull.
- Gradle build cache, JIT warmup và JVM/GC.
- PostgreSQL schema/data volume, migration status.
- Kafka/RabbitMQ readiness, partitions và broker placement.
- CI hosted/self-hosted runner, đồng thời các jobs khác.
- JUnit method parallelism và Gradle `maxParallelForks`.
- Network timeouts, retry count và backoff.

Vì vậy lịch sử nên gắn `runnerProfile`, `coldStart`, `springContextCacheHit` và topology resource. **Không trộn trực tiếp các số đo từ những môi trường hoàn toàn khác nhau** rồi suy ra một duration có thể áp dụng ở mọi nơi.

### Theo dõi sai số dự đoán

Mỗi shard cần báo cáo:

```text
run=ci-298
commit=abcd1234
shard=2
planVersion=planner-5
predictedExecutionSeconds=310
observedExecutionSeconds=340
predictedSetupSeconds=70
observedSetupSeconds=120
observedJobWallSeconds=505
runner=linux-4cpu-8gb
resourceProfile=POSTGRES+KAFKA
retries=1
```

Sự chênh lệch setup 50 giây có thể quan trọng hơn việc di chuyển một class 15 giây. Kế hoạch cải tiến nên giải quyết nguồn sai số lớn nhất.

## 24. Retry, rerun và timeout ảnh hưởng báo cáo thế nào?

Một test pass bình thường sau 20 giây nhưng fail sau timeout 90 giây, rồi pass ở retry sẽ có ít nhất ba số liệu:

- Clean-pass duration: 20 giây.
- Failure/timeout attempt: 90 giây.
- Retry attempt: 20 giây.

Nếu lấy trung bình 65 giây không phân biệt trạng thái, planner dễ đánh giá sai độ dài thông thường và bỏ qua **flakiness**.

Nên lưu:

| Thuộc tính | Mục đích |
| --- | --- |
| Status của mỗi attempt | Biết pass/fail/timeout/skipped |
| Clean-pass duration | Dự báo execution ổn định |
| Failed attempt duration | Phân tích upper-tail và timeout |
| Number of retries | Chi phí reliability |
| Failure category | App bug, fixture, infrastructure, resource contention |
| Final outcome | Phản ánh policy CI |
| Correlation ID / shard resource profile | Tái hiện lỗi |

Không coi “pass on rerun” giống hệt pass lần đầu. Rerun cả shard khiến nhiều tests khỏe phải chạy lại; khi có tool hỗ trợ, ưu tiên retry đúng failed tests/affected class và giữ nguyên trạng thái fixture theo contract.

## 25. Đo imbalance để biết cải tiến có hiệu quả không

Một chỉ số đơn giản:

\[
\mathrm{imbalanceRatio} =
\frac{\max_s T_s}{\operatorname{mean}_s T_s}
\]

Với ba shards có wall times 12, 7 và 6 phút:

- Mean = `(12 + 7 + 6) / 3 ≈ 8,33` phút.
- Max = 12 phút.
- Imbalance ratio ≈ 1,44.

Chênh lệch lớn có thể do class assignment, **hoặc** do setup/cold pull/runner queue. Trước khi chuyển test classes, phân rã shard chậm:

```text
Shard A = 12 phút
  Runner queue/checkout: 1 phút
  Gradle compile:         2 phút
  Container startup:      3 phút
  Test execution:         5 phút
  Report/teardown:        1 phút

Shard B = 7 phút
  ...
```

Nếu overhead startup là nguyên nhân chính, context/container affinity hoặc giảm số shards có thể tốt hơn cân bằng lại test-only time.

### Metrics nên đưa vào dashboard

- Stage wall-time p50/p95 theo branch/runner profile.
- Critical shard ID, predicted vs actual.
- Total runner-minutes và cost.
- Shard imbalance ratio qua nhiều runs.
- Container/Spring context startups.
- DB connection pool wait, Kafka lag, CPU/RAM/disk peak.
- Test failures, flaky retry rate, skipped/missing counts.
- Thời gian đến lỗi đầu tiên (time-to-first-failure).

## 26. Báo cáo và artifact phải tồn tại cả khi một shard lỗi

Một stage integration test có thể fail vì ứng dụng sai hoặc vì hạ tầng test, nên phải giữ đầy đủ bằng chứng:

- JUnit XML của mọi shard đã chạy.
- Manifest test-to-shard đúng commit và plan version.
- Gradle task log, Spring TestContext startup và Testcontainers lifecycle.
- Container logs của PostgreSQL/Kafka/Redis/RabbitMQ liên quan.
- Job phase timeline, runner CPU/RAM, DB connection pressure.
- Stack trace và thread dump khi timeout/deadlock nếu có.
- Test retry attempts, final status và skip reasons.
- Namespace ID, business operation ID, event ID, trace ID để nối bằng chứng.

**Không lưu** DB password, access tokens, JWT, signed storage URLs hoặc payload chứa thông tin học viên trong artifacts. Logs cần masking và quyền truy cập phù hợp.

### Aggregator nên kiểm tra

1. Tổng số shards được lên lịch, đã bắt đầu và hoàn thành.
2. Shard nào failed, cancelled, timed out hoặc không có report.
3. Union/disjointness giữa manifests so với discovered test inventory.
4. Executed, skipped, aborted, failed và retried tests.
5. Tổng duration và critical path, không cộng trùng `testsuite.time`/`testcase.time`.
6. Những lỗi khả nghi do infrastructure/resource contention.
7. CI stage exit status phản ánh **tất cả** shards bắt buộc.

Nếu một shard bị cancel trước report mà aggregator vẫn báo pass vì chỉ thấy XML của shards khác, đó là **lỗi bảo đảm chất lượng của pipeline**.

## 27. Triage khi shard chạy chậm hoặc fail ngẫu nhiên

| Triệu chứng | Giả thuyết thường gặp | Chứng cứ đầu tiên |
| --- | --- | --- |
| Kafka-heavy shard chậm | Broker readiness/rebalance, nhiều consumers | Kafka logs, lag, startup timeline |
| PostgreSQL connection timeout | Pool/DB `max_connections` bị quá tải | Hikari metrics, DB connections |
| Testcontainers startup fail | Docker memory/disk/CPU, image pull | Container logs, runner resource |
| Test pass riêng nhưng fail nhiều shards | Namespace/fixture collision | Tenant/schema/topic IDs, cleanup logs |
| Shard lệch tải lớn | Duration estimate hoặc setup khác | JUnit XML và CI phase timeline |
| Tăng số shards mà pipeline không nhanh | Runner queue/external bottleneck | Job queue, broker metrics |
| `@DirtiesContext` làm chậm | Context start lại nhiều lần | Context cache hit logs |
| HTTP test nhận WireMock 404 | Server shared bị reset, URL stale | Request journal, mappings |
| Kafka event không tới test consumer | Shared group, wrong offset, listener chưa ready | Assignment, group ID, partition |
| Schema migration phá test khác | DDL cùng DB/schema | SQL logs và resource ownership |
| File báo cáo bị ghi đè | Shared output path | Absolute path + run/shard |
| Gradle exit 0 nhưng không có XML | Shard filter không match hoặc skip | Manifest, discovered/executed count |

Quy trình:

1. Xác nhận shard, commit, manifest, runner type và timeline.
2. Chia tổng thời gian thành queue, build, startup, execution, teardown/report.
3. Kiểm tra capacity của shared dependencies khi jobs chồng thời điểm.
4. Đối chiếu test namespace, fixture owner và cleanup logs.
5. Tái chạy đúng manifest với resource setup tương đương.
6. Thử giảm concurrency **để chẩn đoán**, không coi đó là fix sản phẩm.
7. Với race thật, thêm test có business invariant/barrier thay vì chỉ chuyển class sang shard khác.
8. Sửa planner/resource limits hoặc fixture, rồi so sánh các runs tương đương.

## 28. Thử A/B một chiến lược sharding trước khi dùng rộng

Để biết planner mới thực sự tốt, so sánh trên cùng test inventory và điều kiện gần tương đương:

| Điều kiện | Baseline | Candidate |
| --- | --- | --- |
| Test inventory | Cùng commit | Cùng commit |
| CI runner profile | 4 vCPU / 8 GiB | 4 vCPU / 8 GiB |
| Số shards | 3 | 4 |
| Gradle forks/shard | 1 | 1 |
| JUnit parallel settings | Giữ nguyên | Giữ nguyên |
| Container topology | Giữ nguyên | Giữ nguyên |
| Cách chia | Hash theo class | LPT + resource-aware |
| Metrics | p50/p95 stage, cost, fail rate | Cùng metrics |

Không kết luận từ một lần candidate nhanh hơn vì có thể baseline cold cache, broker restart hoặc runner khác host. Lấy nhiều samples, so sánh median và tail, tổng runner-minutes và flakiness.

Ví dụ acceptance criteria **do nhóm tự đặt**:

- Không missing/duplicate test classes.
- p50 stage wall time giảm đủ đáng kể.
- p95 không tăng hoặc không vượt SLA.
- DB/broker không vượt capacity budget.
- Không tăng flaky/retry rate.
- Chi phí nằm trong ngân sách.
- Có khả năng rerun một shard với đúng manifest đã lưu.

## 29. Bài thực hành: chia 12 test bundles dựa trên thời gian và resource

### Dữ liệu

Giả sử dự án Spring Boot/JUnit/Testcontainers có 12 test bundles; thời lượng dưới đây là giả định từ một runner profile, **chưa tính bootstrap**:

| Bundle | p50 | p90 | Resource | Lưu ý |
| --- | ---: | ---: | --- | --- |
| EnrollmentApiIT | 140 s | 165 s | PostgreSQL, HTTP | Fixture IDs riêng |
| KafkaConsumerIT | 125 s | 180 s | Kafka, PostgreSQL | Topic/group riêng |
| MigrationIT | 115 s | 130 s | PostgreSQL/DDL | Container/schema riêng |
| OutboxIT | 100 s | 140 s | PostgreSQL, Kafka | Event ID riêng |
| CacheProjectionIT | 85 s | 100 s | Redis | Prefix riêng |
| CertificateExportIT | 75 s | 95 s | PostgreSQL, files | Root tạm riêng |
| BrokerRecoveryIT | 70 s | 130 s | Kafka, proxy | Broker riêng |
| TransactionIT | 65 s | 72 s | PostgreSQL | Row fixtures |
| HttpGatewayIT | 55 s | 70 s | WireMock | Server riêng |
| NotificationIT | 45 s | 75 s | RabbitMQ | Queue/binding riêng |
| ValidationIT | 35 s | 40 s | HTTP | Ít resource |
| AuthorizationIT | 30 s | 38 s | HTTP, PostgreSQL | Tenant fixture |

### Bài tập

1. Đặt tên namespace/ownership cho mỗi bundle và nhận diện destructive tests.
2. Giả định setup cost PostgreSQL 45 s, Kafka 60 s, Redis 15 s, Rabbit 20 s; ghi rõ đó là số dùng cho bài tập.
3. Tính LPT với 3 shards dựa trên p50, kiểm tra tổng duration từng shard.
4. Gom theo Spring context/Testcontainers affinity, cộng setup cost một lần mỗi resource đúng lifetime.
5. Đảm bảo MigrationIT và BrokerRecoveryIT không can thiệp shared database/broker; cấp container riêng hoặc serialization đúng scope.
6. Đặt constraint không quá 2 Kafka-heavy shards cùng truy cập shared Kafka.
7. Xuất manifest cho ba shards; validate union/disjointness.
8. Thử bốn shards và so sánh predicted stage wall-time, container startups và runner-minutes.
9. Thiết lập Gradle filtering, JUnit parallel settings và CI matrix nhất quán.
10. Chạy trên runner thật, thu JUnit XML, startup logs và resource metrics.
11. Đối chiếu predicted/observed theo shard và test bundle; đánh dấu outliers.
12. Kiểm tra rằng một shard fail/cancelled vẫn được báo cáo đúng; không báo pass giả.
13. Lưu manifest/commit/run metadata để rerun shard thất bại.
14. Đề xuất số shards cuối cùng dựa trên p50/p95, chi phí và tỷ lệ flaky.

### Given–When–Then

| Given | When | Then |
| --- | --- | --- |
| Danh sách classes đầy đủ | Planner chia shards | Không class nào thiếu/trùng |
| Thời lượng lệch | Dùng LPT | Predicted critical path giảm so với chia đều class |
| Kafka startup đắt | Gom classes có setup tương thích | Đo reuse và startup thật |
| Shared Kafka chỉ chịu 2 jobs | CI scheduler xếp job | Không overload broker |
| Migration destructive | Chạy trong integration suite | Có DB/schema owner riêng |
| Kafka topic/group riêng | Hai shards phát message | Không nhận nhầm event |
| Một shard fail | CI thu artifacts | JUnit XML/log vẫn lưu |
| Một shard bị cancel | Aggregator | Pipeline fail hoặc báo incomplete |
| Class mới chưa có history | Planner | Fallback prediction và assignment rõ |
| CI tăng 3 lên 4 shards | Chạy A/B | Báo cáo wall-time **và** runner-minutes |
| Resource starvation | Giảm concurrency có kiểm soát | Thu evidence pool/CPU/broker |
| Cần rerun thất bại | Đọc manifest lưu | Chạy đúng test subset và profile |

### Câu hỏi tự đánh giá

1. Vì sao chia đều số class không đảm bảo chia đều thời lượng?
2. Shard nào quyết định stage wall-time khi các shards chạy đồng thời?
3. JUnit XML `testcase.time` không đo được những giai đoạn nào của CI job?
4. Vì sao p50 và p90 có thể dẫn tới cách xếp khác nhau?
5. Khi nào nên gom classes dùng cùng Spring context?
6. `@ResourceLock` có ngăn hai CI jobs restart shared broker không?
7. Vì sao shard riêng vẫn có thể ảnh hưởng shard khác nếu dùng DB chung?
8. Tại sao cần tính Testcontainers startup cost theo resource lifetime?
9. Tăng số shards làm tổng runner-minutes thay đổi thế nào?
10. Test class mới chưa từng chạy nên được dự đoán bằng cách nào?
11. Manifest validation cần kiểm tra hai invariant tập hợp nào?
12. Nếu Gradle chạy 0 tests và exit 0, pipeline có nên pass không?
13. Kafka consumer group riêng có đồng nghĩa topic dữ liệu riêng không?
14. Khi test retry, vì sao phải tách clean-pass và failed-attempt duration?
15. Có thể kết luận thuật toán tốt hơn từ một CI run nhanh hơn không?
16. Khi postgres pool bị cạn, nên chỉnh shard/fork limits hay tăng timeout vô hạn?
17. Vì sao CI matrix `fail-fast: false` hữu ích cho chẩn đoán nhưng vẫn phải fail stage khi một shard fail?
18. Một shard báo cáo wall-time gấp đôi predicted test time: kiểm tra phase nào đầu tiên?
19. Rủi ro gì nếu CI jobs lấy các manifest của hai commits khác nhau?
20. Làm sao tái hiện đúng một failure khi planner đã tự động rebalance ở run sau?

## 30. Checklist trước khi triển khai vào CI

- [ ] Test inventory lấy từ đúng commit và có ID ổn định.
- [ ] Mọi test class/bundle được gán đúng một shard, trừ duplication có chủ đích.
- [ ] Có lưu manifest class-to-shard và plan version cho mỗi CI run.
- [ ] No-tests/missing selectors/missing artifact không bị coi là pass.
- [ ] Duration history lấy từ JUnit XML, phân biệt p50/p90, runner profiles.
- [ ] Startup và execution không bị đếm hai lần.
- [ ] Test mới có fallback duration và cờ mức tin cậy.
- [ ] Retry/failure/skip được báo cáo riêng, không che flakiness.
- [ ] Resource signature gồm DB, Kafka/RabbitMQ, Redis, filesystem, HTTP, network.
- [ ] Destructive tests có resource riêng hoặc serialization đúng phạm vi.
- [ ] Đã xét Spring context affinity và Testcontainers lifetime.
- [ ] Đã xét anti-affinity cho tests tranh một shared broker/DB.
- [ ] Tính tổng concurrency của CI shards, Gradle forks và JUnit methods.
- [ ] DB connections, broker consumers, Docker CPU/RAM/disk trong budget.
- [ ] Fixtures có namespace riêng, cleanup không xóa resource của shards khác.
- [ ] Không dùng JUnit `@ResourceLock` như distributed lock giữa nhiều JVMs.
- [ ] Broker/listener readiness và async terminal conditions được chờ đúng.
- [ ] Task Gradle filters chạy đúng class selectors.
- [ ] JUnit XML/log/resource metrics được thu cả khi shard fail.
- [ ] Aggregator nhận diện missing/cancelled shards và fail đúng.
- [ ] Đo stage wall-time p50/p95, critical path, runner-minutes và flaky rate.
- [ ] Khi đổi planner/số shard, thực hiện A/B có điều kiện so sánh tương đương.
- [ ] Có thể rerun chính xác một shard bằng saved manifest/commit.
- [ ] Báo cáo không chứa DB passwords, tokens, JWT hoặc dữ liệu học viên.
- [ ] Các ví dụ về Gradle, JUnit, CI runner và Testcontainers đã được đối chiếu với phiên bản mà dự án thực sự sử dụng trước khi triển khai.

## 31. Tổng kết

**Chia shard theo thời lượng thực tế và tài nguyên là bài toán cân tải có ràng buộc, không phải phép chia đều số class.** JUnit XML và CI timeline cần được đọc cùng nhau để hiểu phần nào là test execution, phần nào là Spring context, Testcontainers, Gradle startup, runner queue và báo cáo. LPT giúp giảm lệch tải, nhưng resource-aware scheduling phải tính affinity, setup cost, exclusive tests, connection capacity và rủi ro contention.

Với integration test giữa API, service, PostgreSQL, Redis, messaging và dependency ngoài, một kế hoạch tốt cần fixture namespace riêng, lifetime container/context phù hợp, report đầy đủ và manifest bất biến có thể tái chạy. Đo stage p50/p95, tổng runner-minutes và flaky rate trước khi tăng shard count. Khi pipeline kiểm chứng không thiếu/trùng test và lưu artifacts cho mọi shard, nhóm có thể cải thiện tốc độ CI mà vẫn giữ được bằng chứng đáng tin về những lỗi tích hợp thực sự.


