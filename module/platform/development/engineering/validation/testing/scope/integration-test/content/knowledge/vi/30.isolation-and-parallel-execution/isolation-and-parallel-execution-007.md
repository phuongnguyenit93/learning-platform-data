# Dọn tài nguyên chỉ thuộc lần chạy hiện tại

## 1. Bài toán: test kết thúc không có nghĩa mọi tài nguyên đã biến mất

Một integration test tạo Order trong PostgreSQL, ghi key vào Redis, publish event lên Kafka, tạo file đính kèm và khởi động một HTTP stub. Test chạy xong, JUnit báo PASS. Nhưng nếu phần teardown dùng `TRUNCATE orders`, `FLUSHDB`, xóa cả Kafka topic dùng chung hoặc xóa thư mục fixture gốc, nó có thể phá dữ liệu của một test khác đang chạy song song.

Một tình huống khác: test thất bại trước khi cleanup, hoặc CI runner bị kill. Các rows, queues, topics, files, containers và locks vẫn còn. Lần chạy sau có thể đọc nhầm dữ liệu cũ, tranh resource, hoặc tốn quota. Cleanup vì thế là một phần của thiết kế integration test, không phải vài lệnh xóa thêm ở cuối test.

Bài này thuộc chương **Cô lập và thực thi song song**, trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module học cách kiểm tra tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Sau bài học, bạn có thể:

- Xác định tài nguyên nào do một test run tạo và ai chịu trách nhiệm dọn nó.
- Gắn tài nguyên với run ID, test ID và owner token có tính duy nhất.
- Xây dựng resource registry để teardown theo đúng thứ tự và chỉ một lần.
- Dọn rows, Redis keys, Kafka topics/groups, queues, files, object storage, containers, processes và locks theo ownership.
- Xử lý nhiều test/worker chạy song song mà không xóa tài nguyên của nhau.
- Dừng producers/workers và chờ công việc đang chạy trước khi xóa dữ liệu.
- Thiết kế cleanup idempotent, có timeout, retry hữu hạn và báo lỗi rõ.
- Thu hồi tài nguyên còn sót sau process crash bằng manifest, lease và janitor an toàn.
- Viết integration tests chứng minh tài nguyên của run hiện tại đã được dọn và tài nguyên của run khác vẫn còn.

**Nguyên tắc xuyên suốt:** chỉ xóa một tài nguyên khi có bằng chứng rằng **lần chạy hiện tại sở hữu chính xác tài nguyên đó**. Tên gần giống, cùng tenant, cùng topic hoặc cùng thư mục không đủ để chứng minh ownership.

## 2. Ownership là điều kiện trước khi cleanup

Cleanup an toàn cần trả lời ba câu hỏi:

1. **Ai tạo tài nguyên?** Test run, test case, worker hay hệ thống dùng chung?
2. **Định danh chính xác là gì?** Resource ID, key, topic, path, container ID, lock token?
3. **Tại thời điểm xóa, ai còn sở hữu?** Resource có thể đã được release, chuyển giao hoặc tái sử dụng.

### 2.1. Phân biệt các cấp ownership

| Cấp | Định danh gợi ý | Ví dụ tài nguyên |
| --- | --- | --- |
| CI execution | pipeline/build execution ID | Docker network riêng của pipeline |
| Test run | UUID/run ID | PostgreSQL schema, Kafka topic namespace |
| Test class | class ID + run ID | HTTP stub dùng trong class |
| Test method | method ID + run ID | Order fixture, temp directory |
| Worker/shard | worker ID + shard ID | Test database/schema riêng |
| Resource | resource ID + owner token | Redis key, lock lease, object version |

Một run có thể chứa nhiều test methods. Một class có thể được chạy nhiều lần trên các shards khác nhau. Vì vậy tên class hoặc method đơn lẻ không đủ làm namespace nếu CI có parallelism/retry.

### 2.2. Tạo run ID không trùng

Có thể dùng UUID ngẫu nhiên hoặc ID được CI cấp, sau đó chuẩn hóa thành chuỗi an toàn cho resource names:

```java
String runId = UUID.randomUUID().toString();
String namespace = "it-" + runId;
String orderRef = namespace + "-order-001";
String redisPrefix = namespace + ":";
String kafkaTopic = namespace + ".events";
```

Đây là ví dụ minh họa. Một hệ thống cần trace nguồn chạy có thể ghép pipeline ID, shard và random suffix; không dùng timestamp đơn lẻ hoặc tên branch vì có thể trùng. Nếu resource name có giới hạn độ dài/ký tự, giữ một hash/suffix duy nhất sau khi sanitize.

### 2.3. Run ID không phải bí mật hay quyền truy cập

Prefix/tag giúp phân loại và cleanup, nhưng không thay authorization. Không để run ID chứa token, email, customer data hoặc secret. Không dựa vào việc “biết prefix” như một cơ chế bảo mật.

### 2.4. Resource owner khác resource user

Một test có thể sử dụng PostgreSQL Testcontainer dùng chung cho cả suite nhưng chỉ sở hữu rows/schema riêng. Test không sở hữu container chỉ vì nó dùng container. Tương tự, test có thể publish vào topic chung nhưng chỉ sở hữu event có correlation ID của nó. Phải xác định đúng **đơn vị cleanup nhỏ nhất** mà test thực sự tạo.

## 3. Quy tắc cleanup an toàn

Một cleanup operation cần tuân thủ các invariant:

- **Exact identity:** xóa theo resource ID hoặc namespace được tạo riêng, không dùng wildcard rộng.
- **Verified owner:** kiểm tra run ID/owner token/tag/manifest trước khi xóa.
- **Scoped authority:** credential chỉ có quyền trên test namespace nếu có thể cấu hình.
- **Quiescent:** dừng nguồn ghi và chờ in-flight work trước khi xóa dữ liệu.
- **Idempotent:** gọi cleanup hai lần không phá tài nguyên khác và có kết quả “đã được dọn”.
- **Bounded:** có deadline, retry hữu hạn và báo lỗi khi không thể cleanup.
- **Observable:** ghi resource type, ID đã rút gọn, owner, outcome và failure reason.
- **No broad destructive command:** không xóa toàn database, Redis DB, broker, filesystem root hoặc Docker host dùng chung.

### 3.1. Những lệnh nguy hiểm trong test dùng chung

| Lệnh/kiểu thao tác | Vì sao nguy hiểm | Cách thay thế |
| --- | --- | --- |
| `TRUNCATE orders CASCADE` | Xóa dữ liệu của tests khác và bảng liên quan | `DELETE WHERE test_run_id = ?` |
| `FLUSHDB`/`FLUSHALL` | Xóa keys ngoài namespace | Xóa keys có prefix/owner đã xác minh |
| Delete Kafka topic chung | Ảnh hưởng consumers/tests khác | Topic riêng cho run hoặc lọc event theo run ID |
| Purge queue chung | Mất messages của worker khác | Queue riêng hoặc chỉ ack/delete message thuộc run |
| Recursive delete thư mục cha | Có thể xóa fixtures của suite khác | Xóa đúng temp directory do test tạo |
| Docker system prune | Xóa containers/images/networks ngoài test | Testcontainers lifecycle hoặc container ID đã ghi |
| Kill process theo tên | Có thể kill ứng dụng developer/CI khác | Process handle/PID + owner token đã tạo |
| Delete lock theo key | Có thể xóa lock đã được worker khác claim | Compare owner token/fencing token |

### 3.2. Không suy ra ownership từ “trông giống dữ liệu test”

Một row có email `test@example.invalid`, object nằm trong bucket `test` hoặc key bắt đầu `it-` chưa đủ để xóa nếu không có bằng chứng run owner. Dữ liệu có thể thuộc một run khác hoặc fixture dùng chung có chủ ý.

## 4. Resource registry: ghi lại tài nguyên ngay lúc tạo

Nếu test tạo nhiều loại tài nguyên, đừng dựa vào trí nhớ hoặc viết một khối teardown xóa theo phỏng đoán. Hãy đăng ký mỗi tài nguyên với một scope sở hữu. Registry có thể giữ cleanup callback hoặc một handle có phương thức `close()`.

### 4.1. Vòng đời tài nguyên

```mermaid
stateDiagram-v2
    [*] --> ALLOCATED: create resource
    ALLOCATED --> ACTIVE: register owner + expose
    ACTIVE --> QUIESCING: test finished / failed
    QUIESCING --> CLEANING: stop writers and wait
    CLEANING --> CLEANED: delete exact owned resources
    CLEANING --> CLEANUP_FAILED: bounded cleanup failed
    CLEANUP_FAILED --> CLEANING: retry/reconcile
    CLEANED --> [*]
```

Tài nguyên nên được đăng ký **ngay sau khi tạo thành công và trước khi trao handle cho code khác**. Nếu tạo xong rồi assertion/setup bước kế tiếp ném lỗi trước khi đăng ký, tài nguyên bị rò ngay cả khi `@AfterEach` chạy.

### 4.2. ResourceScope dùng try-with-resources

```java
final class ResourceScope implements AutoCloseable {
    private final Deque<AutoCloseable> resources =
        new ArrayDeque<>();
    private boolean closed;

    synchronized <T extends AutoCloseable> T own(T resource) {
        if (closed) {
            throw new IllegalStateException(
                "ResourceScope is already closed"
            );
        }
        resources.push(resource);
        return resource;
    }

    @Override
    public void close() throws Exception {
        List<AutoCloseable> toClose = new ArrayList<>();
        synchronized (this) {
            if (closed) return;
            closed = true;
            while (!resources.isEmpty()) {
                toClose.add(resources.pop());
            }
        }

        Exception aggregate = null;
        for (AutoCloseable resource : toClose) {
            try {
                resource.close();
            } catch (Exception failure) {
                if (aggregate == null) {
                    aggregate = new Exception(
                        "One or more owned resources failed to close"
                    );
                }
                aggregate.addSuppressed(failure);
            }
        }
        if (aggregate != null) throw aggregate;
    }
}
```

Đây là teaching implementation. Registry đóng theo thứ tự ngược lúc đăng ký (LIFO), phù hợp khi resource tạo sau phụ thuộc resource tạo trước. Cần cân nhắc lifecycle nếu có cleanup callback bất đồng bộ, close đồng thời hoặc resources cần một phase shutdown riêng. Với scope đơn giản, một test thread sở hữu registry; không chia sẻ một registry mutable cho nhiều test methods.

### 4.3. Đăng ký tài nguyên ngay tại điểm tạo

```java
try (ResourceScope scope = new ResourceScope()) {
    OwnedTempDirectory temp = scope.own(
        createOwnedTempDirectory(runId)
    );
    WireMockHandle stub = scope.own(startOwnedWireMock());
    OwnedOrder order = scope.own(createOrderForRun(runId));

    exerciseOrderFlow(order, stub.server(), temp.path());
}
```

Các factory và wrapper (`OwnedTempDirectory`, `WireMockHandle`, `OwnedOrder`) là helper của dự án, không phải API có sẵn; các wrapper triển khai `AutoCloseable`. `Path` và mọi object không implement `AutoCloseable` không thể đăng ký trực tiếp vào registry này. Mỗi handle phải biết **cách xác minh owner và cleanup chính xác**. `OwnedOrder.close()` không được chạy `DELETE FROM orders` không điều kiện.

### 4.4. Cleanup LIFO không thay thế dependency ordering

Nếu worker đang ghi vào Kafka và đọc PostgreSQL, cần dừng worker trước khi xóa topic/rows. Có thể đăng ký worker sau khi tạo data để LIFO dừng worker trước; nhưng resource dependencies phức tạp nên có explicit phases (quiesce → stop → delete → verify), không chỉ trông chờ thứ tự `close()`.

## 5. Tách resource scope theo run và theo test

Một integration suite thường có ba nhóm:

| Nhóm | Vòng đời | Ví dụ | Ai dọn |
| --- | --- | --- | --- |
| Shared infrastructure | Toàn suite/CI job | PostgreSQL Testcontainer, Kafka broker | Suite/container owner |
| Run-scoped | Một test execution/shard | Schema, topic namespace, Redis prefix | Run scope |
| Test-scoped | Một test method | Rows, temp dir, WireMock scenario | Test scope |

### 5.1. Chia sẻ hạ tầng, cô lập dữ liệu

Dùng chung một PostgreSQL Testcontainer giúp tiết kiệm thời gian startup; mỗi test có thể tạo rows với `test_run_id` duy nhất. Nếu DDL/schema isolation là requirement, tạo schema riêng cho run hoặc database riêng cho shard. Đừng stop shared container từ `@AfterEach`.

### 5.2. JUnit lifecycle

Một pattern đơn giản:

```java
class OrderIntegrationTest {
    private ResourceScope scope = new ResourceScope();
    private String runId;

    @BeforeEach
    void setUp() {
        scope = new ResourceScope();
        runId = "it-" + UUID.randomUUID();
    }

    @AfterEach
    void tearDown() throws Exception {
        scope.close();
    }

    @Test
    void createsOrder() {
        OwnedOrder order = scope.own(
            createOrderForRun(runId)
        );
        assertOrderCanBeRead(order.id());
    }
}
```

Đây là skeleton. Nếu `setUp()` thất bại trước khi scope được gán, `tearDown()` cần null-safe hoặc scope được khởi tạo tại field. Nếu test class chạy parallel, không chia sẻ field instance; cấu hình JUnit test instance lifecycle phù hợp và giữ scope per method.

### 5.3. Spring TestContext cache không phải resource owner

Spring có thể cache ApplicationContext giữa test classes. `@DirtiesContext` đóng/loại context khỏi cache theo semantics của Spring; nó không tự xóa rows, Redis keys, Kafka topics, object storage hay cloud resources mà test đã tạo. Tương tự, đóng context không nhất thiết dừng shared Testcontainers do lifecycle owner khác quản lý.

### 5.4. @Transactional không phải cleanup phổ quát

JUnit `@Transactional` thường rollback transaction gắn với test thread. Công việc chạy ở scheduler thread, executor, async listener hoặc process riêng có transaction khác và có thể commit thật. Với các side effects đó, cần resource ownership và cleanup tường minh. Test cần quan sát committed state từ connection độc lập khi kiểm tra tương tác giữa threads.

## 6. Database: xóa đúng rows của run hiện tại

### 6.1. Gắn owner ID vào dữ liệu test

Một schema có thể có cột:

```sql
CREATE TABLE integration_test_orders (
    id UUID PRIMARY KEY,
    test_run_id VARCHAR(80) NOT NULL,
    test_case_id VARCHAR(160) NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ix_it_orders_run
    ON integration_test_orders(test_run_id);
```

Schema này minh họa bảng riêng cho test. Với production table được test trực tiếp, chỉ thêm marker nếu domain/schema cho phép; không sửa production schema chỉ để tiện cleanup nếu đó không phải design được chấp thuận.

### 6.2. Xóa bằng predicate chính xác

```sql
DELETE FROM integration_test_orders
WHERE test_run_id = :currentRunId
  AND test_case_id = :currentTestCaseId;
```

Nếu resource thuộc cả run (không thuộc một method), chỉ lọc theo `test_run_id`. Nếu một run có nhiều tests song song, không xóa toàn run từ `@AfterEach`; run-level cleanup chỉ chạy khi **mọi test/worker trong run đã kết thúc**.

### 6.3. Foreign keys và thứ tự xóa

Nếu có `order_items`, `payments`, `outbox_events`, hãy xác định FK cascade có được thiết kế cho test namespace không. Có thể xóa parent row theo run ID và cascade đến children; hoặc xóa children trước theo relation. Không dùng `TRUNCATE ... CASCADE` để né thứ tự khi database dùng chung.

### 6.4. Transaction cleanup phải commit

Nếu cleanup chạy trong transaction test đã rollback hoặc transaction cleanup không commit, rows vẫn còn. Với JDBC/JPA, dùng một transaction cleanup riêng có commit rõ; query lại bằng connection mới để xác nhận không còn rows thuộc run.

### 6.5. Schema/database riêng

Nếu tạo schema riêng như `it_<run_suffix>`, chỉ drop schema đã được registry ghi nhận với owner token phù hợp. Validate schema name bằng allowlist pattern và quote identifier đúng cách; SQL parameters không bind được identifier như value. Không nối raw input từ test/user vào câu lệnh `DROP SCHEMA`.

### 6.6. Đừng xóa dữ liệu baseline

Một test có thể đọc catalog/reference data được seed trước. Chỉ xóa rows do test tạo; nếu fixture được chia sẻ và read-only, nó không thuộc test scope. Nếu test mutate shared baseline, dùng transaction/clone/schema snapshot hoặc restore procedure được kiểm soát.

## 7. Redis: namespace theo run, không FLUSHDB

### 7.1. Prefix duy nhất

```text
it:<run-id>:<test-id>:order:<order-id>
it:<run-id>:<test-id>:lock:<operation-id>
it:<run-id>:<test-id>:cache:<cache-key>
```

Mọi key do test tạo nên chứa run namespace. Đừng dùng prefix chung như `test:` nếu nhiều pipelines cùng dùng Redis.

### 7.2. Xóa keys đúng prefix

Với Redis standalone/cluster, dùng `SCAN` theo pattern namespace đã xác minh rồi xóa đúng key bằng `UNLINK`/appropriate command. `KEYS` có thể block server trên keyspace lớn; `FLUSHDB` và `FLUSHALL` không phù hợp với shared instance.

Trong Redis Cluster, scan keyspace trên từng primary node theo client/library semantics; một lệnh SCAN trên một node không mặc nhiên bao phủ toàn cluster. Nếu dùng `UNLINK` theo batch, chỉ gửi các keys đã match chính xác prefix đã xác minh.

### 7.3. SCAN có thể trả kết quả thay đổi

Keyspace có thể thay đổi trong lúc scan. Dừng producers trước, lặp cursor theo semantics, và verify sau cleanup. Nếu test parallel vẫn ghi cùng prefix trong teardown, cleanup có thể bỏ sót key được tạo sau lượt scan. Vì thế **quiesce trước, delete sau**.

### 7.4. Lock key cần compare-and-delete

Nếu lock value chứa owner token, cleanup chỉ release khi token hiện tại bằng token mà test đã claim. Không `DEL lock:key` mù: lease có thể hết hạn và một worker khác đã claim cùng key. Fencing token/version giúp chặn stale owner ghi dữ liệu sau khi mất lease.

## 8. Kafka: topic, consumer group và event thuộc run

### 8.1. Topic riêng khi test cần quyền sở hữu trọn topic

Ví dụ:

```text
it.<run-id>.orders
it.<run-id>.payments
it.<run-id>.dead-letter
```

Topic riêng phù hợp với test cần kiểm tra retention, partition/offset hoặc DLT. Tạo topic qua AdminClient, lưu topic ID/name vào registry, dừng consumers/producers rồi xóa đúng topic do run tạo.

### 8.2. Topic dùng chung cần event-level ownership

Nếu test publish vào topic shared của suite, không xóa topic và không reset toàn bộ offsets. Gắn `testRunId`, `testCaseId`, `eventId` vào headers/payload; consumer test chỉ assert events của mình. Cleanup có thể là retention tự nhiên hoặc test-specific downstream state, tùy mục tiêu.

### 8.3. Consumer group ID riêng

Dùng group ID riêng theo run/test để tránh commit offsets đè lên group của suite khác. Trước khi xóa topic/group state, stop consumer và chờ poll/processing kết thúc. Việc delete consumer group/topic có thể eventual; poll metadata với deadline có giới hạn.

### 8.4. Không purge shared topic để làm test sạch

Một topic chung có thể đang chứa events của tests khác. Tạo topic riêng hoặc lọc event bằng correlation IDs; không dùng reset offsets, delete/recreate topic chung hoặc thay retention config trong lúc suite khác đang chạy.

### 8.5. Event đã publish có thể tạo side effect downstream

Xóa topic không đảo ngược email đã gửi, Inventory đã release hay DB update ở consumer. Cleanup cần dừng/await consumers và xóa state ở đúng downstream resource nếu nó thuộc run. Nếu side effect không thể thu hồi, dùng test provider/tenant giả lập hoặc compensation operation có owner identity.

## 9. RabbitMQ: queue/exchange/binding phải có owner

Queue riêng theo run dễ dọn hơn:

```text
it.<run-id>.orders
it.<run-id>.retry
it.<run-id>.dead-letter
```

Registry lưu queue/exchange/binding đã tạo. Dừng consumers trước khi delete; chỉ xóa bindings/queues/exchanges do run tạo. Không `purge` queue dùng chung để xóa messages test. Nếu dùng shared exchange, message cần correlation ID; exchange thường là resource shared và không thuộc một test method.

### 9.1. Unacked deliveries

Consumer shutdown có thể requeue unacked messages. Chờ handler kết thúc hoặc kiểm soát redelivery trước khi xóa queue. Nếu cleanup xóa queue trong khi test vẫn có consumer channel, outcome phụ thuộc broker timing và có thể làm test flaky.

## 10. Filesystem: chỉ xóa đúng temp directory đã tạo

### 10.1. Tạo thư mục riêng

```java
Path tempRoot = Path.of(
    System.getProperty("java.io.tmpdir")
);
String safeRunSuffix = runId.replace("-", "");
Path runDir = Files.createTempDirectory(
    tempRoot,
    "it-" + safeRunSuffix + "-"
);
```

Lưu lại chính xác `runDir` do API trả về. Không dựng lại path bằng cách ghép tên sau test; nếu path thay đổi hoặc sanitize khác, có thể xóa nhầm.

### 10.2. Xóa theo path đã xác minh

```java
void deleteOwnedTree(Path ownedDir, Path allowedRoot)
        throws IOException {
    Path root = allowedRoot.toRealPath();
    Path target = ownedDir.toAbsolutePath().normalize();
    if (target.getParent() == null) {
        throw new SecurityException("Refusing to delete a filesystem root");
    }
    Path realParent = target.getParent().toRealPath();
    Path safeTarget = realParent.resolve(target.getFileName()).normalize();

    if (!safeTarget.startsWith(root) || safeTarget.equals(root)) {
        throw new SecurityException(
            "Refusing to delete path outside owned root"
        );
    }

    if (!Files.exists(safeTarget, LinkOption.NOFOLLOW_LINKS)) {
        return;
    }

    try (Stream<Path> paths = Files.walk(safeTarget)) {
        for (Path path : paths
                .sorted(Comparator.reverseOrder()).toList()) {
            Files.deleteIfExists(path);
        }
    }
}
```

Đây là skeleton; cần kiểm tra symlink policy và quyền filesystem của môi trường. `Files.walk` mặc định không follow symbolic links, nhưng path components có thể bị thay đổi giữa validate và delete (TOCTOU) nếu thư mục bị process khác điều khiển. Với test local, temp directory riêng và không chia sẻ writable parent giảm rủi ro; môi trường nhạy cảm cần secure directory handles/permissions phù hợp.

### 10.3. Không xóa root hoặc glob rộng

Không chạy `rm -rf target/*`, xóa `java.io.tmpdir` hoặc xóa thư mục cha của project để cleanup test. Xóa đúng directory được test tạo và đã đăng ký.

### 10.4. File handle phải đóng trước cleanup

Đóng streams, watchers, memory maps và child processes đang giữ file trước khi xóa. Windows có thể từ chối delete file đang mở; cleanup nên báo resource handle nào còn sống thay vì retry vô hạn.

## 11. Object storage: prefix và version đều cần ownership

Một test có thể upload object vào bucket dùng chung. Dùng prefix:

```text
integration-tests/<run-id>/<test-id>/<object-id>
```

Registry lưu bucket, object key, version ID (nếu versioning bật), upload ID (multipart) và owner metadata. Chỉ xóa object versions/delete markers thuộc prefix và owner đã xác minh. Nếu bucket bật versioning, delete marker không đồng nghĩa bytes cũ đã biến mất.

### 11.1. Multipart upload bị bỏ dở

Nếu test fail giữa upload, object có thể chưa tồn tại nhưng multipart parts vẫn chiếm storage. Cleanup cần abort multipart upload theo upload ID do test tạo, với bounded retries. Lifecycle rule của bucket có thể dọn orphan sau thời gian, nhưng không thay cleanup xác định cho test.

### 11.2. Prefix không phải security boundary

Credential nên giới hạn vào bucket/prefix test nếu provider hỗ trợ. Không dùng credential có quyền xóa toàn bucket chỉ vì code cleanup đang lọc prefix.

### 11.3. External provider có eventual deletion

Một API DELETE có thể trả accepted nhưng object chưa biến mất ngay. Poll bằng exact object key/version với timeout, không sleep cố định. Nếu quá deadline, báo cleanup failure và lưu manifest để janitor reconcile; không xóa bucket lớn để làm test pass.

## 12. Testcontainers và Docker resources

### 12.1. Ai sở hữu container?

Nếu Testcontainers JUnit extension hoặc static container lifecycle tạo PostgreSQL cho suite, suite/container owner chịu trách nhiệm dừng container. Test method chỉ sở hữu rows/schema riêng. Không gọi `container.stop()` trong từng `@AfterEach` nếu container được chia sẻ.

### 12.2. Dùng lifecycle chính thức

Ví dụ:

```java
@Testcontainers
class OrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
```

Đây là skeleton; version image nên được pin theo dependency policy của dự án. JUnit/Testcontainers extension quản lý lifecycle container theo static/instance scope đã chọn. Nếu dùng reusable containers, phải hiểu chúng có thể tồn tại qua test runs; không coi reusable container là resource test method.

### 12.3. Không dùng Docker prune

`docker system prune`, `docker volume prune` hoặc xóa mọi network có thể tác động developer containers và jobs khác trên cùng Docker host. Dùng Testcontainers cleanup, container/network/volume IDs đã tạo hoặc labels owner-scoped được ghi trong registry.

### 12.4. Labels hỗ trợ janitor

Khi tự tạo Docker resource, gắn labels như:

```text
test.managed=true
test.run-id=<run-id>
test.worker-id=<worker-id>
test.created-at=<UTC timestamp>
```

Không chỉ dựa vào label để xóa: xác minh run lease hết hạn, resource ID đúng và label owner khớp. Không dùng label chung `test=true` làm điều kiện duy nhất trên Docker host shared.

## 13. Process, server và port do test khởi động

### 13.1. Giữ Process handle

Nếu test khởi động child process, lưu `Process`/process handle trả về từ chính lần start đó. Teardown gửi graceful destroy, chờ bounded timeout, rồi mới `destroyForcibly()` nếu process vẫn sống và ownership được xác minh.

### 13.2. Không kill theo tên executable

Lệnh kiểu `taskkill /IM java.exe /F` hoặc `pkill -f java` có thể dừng IDE, Gradle daemon hoặc service của tests khác. Không dùng port number hoặc process name đơn lẻ làm proof ownership. Nếu process được tạo bởi test harness, dùng PID + start identity/handle và run token; PID có thể được tái sử dụng sau khi process kết thúc.

### 13.3. Port allocation

Ưu tiên server bind port 0 rồi đọc port đã cấp. Pattern “mở ServerSocket để tìm port trống, đóng nó, sau đó app bind lại” có race vì process khác có thể chiếm port ở giữa. Test nên giữ server handle/port lifecycle; không kill process đang listen trên port chỉ vì port trùng.

### 13.4. Shutdown hook không phải cleanup chính

Shutdown hook có ích như lớp bảo vệ khi JVM shutdown bình thường, nhưng không đảm bảo chạy khi process bị kill -9, machine mất điện hoặc CI container bị terminate. Vẫn cần janitor cho stale resources.

## 14. Lock và lease: cleanup không được xóa lock của owner mới

Giả sử test A claim Redis lock `job:42` với token A. Lease hết hạn, test B claim cùng key với token B. Nếu teardown A chạy muộn và `DEL job:42`, nó đã xóa lock của B.

### 14.1. Compare-and-delete

Với Redis, cleanup chỉ delete khi value vẫn bằng token của owner:

```lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Đây là Lua pattern minh họa. Dùng token ngẫu nhiên đủ mạnh và thao tác atomic trên Redis; không tách GET rồi DEL thành hai commands vì race có thể xảy ra giữa chúng.

### 14.2. Fencing token

Với lease/lock có thể hết hạn khi worker cũ vẫn đang chạy, owner token giúp release đúng lock nhưng không luôn chặn stale worker ghi dữ liệu. Fencing token tăng đơn điệu; storage layer từ chối write có token thấp hơn token đã chấp nhận. Test cần mô phỏng A pause, B claim token mới, A resume và xác minh write cũ bị từ chối nếu design yêu cầu.

### 14.3. Database lock cleanup

Nếu lock là row có `owner_token`, chỉ update/release:

```sql
DELETE FROM test_locks
WHERE lock_key = :lockKey
  AND owner_token = :myOwnerToken;
```

Nếu row không còn hoặc token đã đổi, cleanup ghi `NOT_OWNER` và không xóa. Không xóa theo `lock_key` đơn thuần.

## 15. Background workers và scheduled tasks phải dừng trước khi xóa

Một test tạo message, khởi chạy consumer rồi bắt đầu teardown. Nếu xóa DB rows trước khi consumer dừng, consumer có thể ghi lại row hoặc gọi external provider trong lúc cleanup.

### 15.1. Thứ tự

```mermaid
flowchart TD
    A["Stop accepting new work"] --> B["Cancel test-owned triggers"]
    B --> C["Stop producers and consumers"]
    C --> D["Wait for in-flight handlers"]
    D --> E["Release test-owned locks/faults"]
    E --> F["Delete DB/Redis/broker/files/resources"]
    F --> G["Verify absence of owned resources"]
    G --> H["Write cleanup report"]
```

### 15.2. Hủy Future không đồng nghĩa task đã dừng

`Future.cancel(true)` chỉ yêu cầu cancellation/interruption theo executor semantics. Nếu task bỏ qua interrupt hoặc đang ở blocking network call, nó có thể tiếp tục. Await termination với deadline; nếu task không dừng, báo cleanup failure và giữ tài nguyên cần thiết để tránh xóa trong lúc writer còn chạy.

### 15.3. Scheduler và async listeners

Disable scheduled jobs không thuộc test scope, cancel trigger/future do test tạo, dừng listener container và đợi in-flight records hoàn tất. Với Spring TestContext, đừng assume context close ngay sau method; cache có thể giữ context lâu hơn. Test phải quản lý worker riêng theo run/test scope.

### 15.4. Test quiescence

Một barrier/latch hoặc durable in-flight counter có thể xác nhận không còn handlers thuộc run. Không dựa vào “đợi 500 ms chắc đã xong”. Nếu có queue, cần quan sát trạng thái consumer, active task và message ownership; queue length bằng 0 một mình chưa chắc không có message đang in-flight.

## 16. HTTP stubs, mock servers và fault proxies

WireMock, MockWebServer và Toxiproxy cũng là tài nguyên cần cleanup:

- Server instance được tạo cho một test: stop đúng instance trong teardown.
- Shared server cho class: chỉ reset mappings/requests thuộc test nếu framework hỗ trợ namespace; không `resetAll()` trong lúc test khác đang dùng.
- Proxy/toxic do test tạo: ghi proxy/toxic ID và reset đúng ID.
- Client connection pool: đóng client nếu test sở hữu; không đóng shared application client.
- Dynamic port: giải phóng server socket sau khi mọi request kết thúc.

Nếu test dùng một WireMock server shared và hai tests chạy parallel, `resetAll()` có thể xóa stub/record của test còn lại. Tạo server per test hoặc cấu hình mapping/URL riêng theo namespace.

## 17. Resource manifest: lưu ownership để cleanup sau crash

In-memory `ResourceScope` xử lý tốt khi JUnit teardown chạy. Nó không đủ khi JVM bị kill giữa chừng. Với resource tốn tiền hoặc nằm ngoài process (cloud, object storage, broker, DB schema), có thể lưu manifest:

```text
run_id          = 8b2d...
test_id         = OrderFlowIT.createsOrder
resource_type   = OBJECT_STORAGE_PREFIX
resource_id     = integration-tests/8b2d/OrderFlowIT/
owner_token     = 0d4f...
created_at      = 2026-12-12T10:00:00Z
lease_expires   = 2026-12-12T10:30:00Z
cleanup_status  = ACTIVE
last_error      = null
```

Đây là record minh họa, không phải schema bắt buộc. Registry có thể là DB table, CI artifact hoặc metadata tags tùy resource và threat model.

### 17.1. Manifest phải được ghi ngay khi provision

Tạo resource xong, ghi resource ID/owner vào manifest trước khi bắt đầu business work. Nếu ghi manifest thất bại, phải cleanup resource vừa tạo ngay trong cùng setup path; nếu không thể cleanup, ghi failure ở nơi quan sát được và trả setup failure.

### 17.2. Cleanup status

Một state model gợi ý:

| Status | Ý nghĩa |
| --- | --- |
| `ALLOCATING` | Đang provision resource |
| `ACTIVE` | Resource đã tạo và được run sở hữu |
| `QUIESCING` | Dừng writers/workers |
| `CLEANING` | Đang xóa |
| `CLEANED` | Đã xác minh resource không còn |
| `CLEANUP_FAILED` | Cleanup thất bại, cần retry/reconcile |
| `ORPHAN_CANDIDATE` | Có thể stale nhưng chưa đủ bằng chứng xóa |

Chỉ chuyển `CLEANED` sau khi verify; một HTTP DELETE trả 202 hoặc request đã enqueue không đủ bằng chứng resource biến mất.

### 17.3. Owner token chống cleanup race

Khi claim cleanup, dùng compare-and-set từ `ACTIVE` sang `QUIESCING/CLEANING` với owner token. Nếu một run đang heartbeat hoặc lease được gia hạn, janitor không được claim. Khi resource được tái sử dụng hoặc ownership đổi, manifest mới phải có token mới.

## 18. Janitor: dọn orphan sau khi process bị kill

Janitor là worker riêng rà soát tài nguyên test còn tồn tại sau thời gian grace. Nó cần **bằng chứng stale và ownership**, không chỉ thấy tên bắt đầu bằng `it-`.

### 18.1. Điều kiện được cleanup

Một resource chỉ là candidate nếu:

1. Có manifest/tag do test harness đáng tin cậy tạo.
2. Run ID và resource ID khớp chính xác.
3. Lease đã hết hạn và quá grace period.
4. Run không còn active heartbeat/CI owner.
5. Janitor claim cleanup bằng atomic state transition/owner token.
6. Resource vẫn thuộc test owner; không bị chuyển giao/tái sử dụng.

Nếu không xác minh được, để `ORPHAN_CANDIDATE` và yêu cầu review/retention policy thay vì xóa mù.

### 18.2. Lease và heartbeat

Run dài có thể heartbeat định kỳ để gia hạn lease. TTL phải lớn hơn khoảng gián đoạn heartbeat bình thường, có grace cho CI pause/restart. Lease quá ngắn có thể khiến janitor xóa resource của test vẫn chạy. Lease quá dài làm orphan tồn tại lâu hơn. Chọn từ pipeline duration và recovery SLA, không đặt tùy tiện.

### 18.3. Janitor chạy theo batch nhỏ

Giới hạn số resources mỗi lượt, concurrency, deletion rate và total cleanup budget. Có dry-run mode liệt kê resource IDs/owners/outcomes; log audit. Một lỗi xóa không nên khiến janitor xóa rộng hơn hoặc bỏ qua owner checks.

### 18.4. Không dùng mtime đơn lẻ làm bằng chứng stale

Một file/object/topic cũ có thể vẫn được test đang chạy dùng. Cần manifest/lease/active run registry. Timestamp chỉ là tín hiệu để chọn candidate, không phải authorization để delete.

## 19. Cleanup phải idempotent và có deadline riêng

Teardown có thể chạy lại sau crash/retry. Thiết kế:

- Resource đã không tồn tại: outcome `ALREADY_ABSENT`, có thể coi cleanup thành công.
- Delete thành công và verify absent: `CLEANED`.
- Timeout/network transient: retry hữu hạn trong cleanup budget.
- Permission denied/owner mismatch: không retry mù; báo lỗi.
- Eventual consistency: poll exact resource với bounded timeout.
- Partial cleanup: giữ manifest phần còn lại, không đánh dấu cả run CLEANED.

### 19.1. Cleanup retry không dùng business retry policy

Cleanup có mục tiêu và deadline riêng. Không retry vô hạn delete cloud object hoặc topic khi provider từ chối. Một cleanup policy có thể retry 429/5xx/network transient vài lần, tôn trọng Retry-After và tổng cleanup deadline. Owner mismatch/403 phải dừng ngay.

### 19.2. Delete API trả accepted

Nếu API trả 202, chờ exact resource ID đạt trạng thái absent/deleted. Không poll toàn bucket/account. Polling có deadline và bounded backoff; nếu chưa xong, lưu `CLEANUP_FAILED` để janitor tiếp tục.

### 19.3. Cleanup failure không được che test failure

Nếu test assertion đã fail và cleanup cũng fail, giữ assertion failure làm lỗi chính và gắn cleanup errors làm suppressed/secondary diagnostics. Nếu test PASS nhưng cleanup fail, test run phải báo **cleanup failure**; không âm thầm báo xanh rồi để orphan. Có thể dùng JUnit extension/report hook để attach cleanup report.

## 20. Teardown order: dừng writers trước, xóa state sau

Một teardown thực tế có thể chia phase:

| Phase | Công việc | Bằng chứng hoàn tất |
| --- | --- | --- |
| 1. Freeze | Không nhận thêm triggers/requests thuộc run | Admission/trigger disabled |
| 2. Quiesce | Cancel scheduler, stop producers/listeners | No new work dispatched |
| 3. Drain | Đợi in-flight handlers/requests | Active count = 0 hoặc terminal checkpoint |
| 4. Release | Release owned locks, proxies, temp servers | Owner token matched; resources stopped |
| 5. Delete | Xóa DB rows, keys, topics, files, objects | Exact delete calls completed |
| 6. Verify | Query/list exact namespace | No owned resources remain |
| 7. Report | Mark manifest CLEANED, retain audit | All outcomes recorded |

Không xóa database rows trước khi consumers dừng nếu consumer có thể ghi lại chúng. Không xóa topic trước khi producer còn hoạt động. Không xóa temp folder trước khi process đóng file handles.

## 21. Parallel execution: một test không dọn tài nguyên của test khác

### 21.1. Ví dụ hai runs dùng chung hạ tầng

```mermaid
flowchart TD
    DB[("Shared PostgreSQL container")]
    K[("Shared Kafka broker")]
    R[("Shared Redis")]
    A["Run A: namespace A"] --> DB
    B["Run B: namespace B"] --> DB
    A --> K
    B --> K
    A --> R
    B --> R
    A --> CA["Cleanup owner A only"]
    B --> CB["Cleanup owner B only"]
```

Hai runs có thể dùng chung infrastructure nhưng phải tách dữ liệu và resource identities. Cleanup A chỉ xóa namespace A; cleanup B không bị ảnh hưởng.

### 21.2. Run scope và test scope khác nhau

Một run gồm nhiều test methods chạy parallel. Nếu test method A kết thúc sớm, nó chỉ dọn tài nguyên method A. Nó không được xóa topic/schema/shared fixture của toàn run khi test method B vẫn đang chạy. Run-level cleanup phải đợi completion barrier của tất cả children.

### 21.3. Parallel tests không chia sẻ mutable cleanup registry

Không dùng static `List<Resource>` toàn JVM rồi mỗi test xóa list khi kết thúc. Test A có thể pop/close resource test B vừa đăng ký. Registry phải per test/run với ownership rõ, hoặc concurrent registry có partition key và lifecycle coordinator.

### 21.4. Retry test execution là run mới hay attempt mới?

CI có thể rerun một failed test. Quyết định liệu retry execution dùng namespace mới hay reuse cùng logical run phải rõ:

- Namespace mới tránh đụng orphan cũ; janitor dọn run cũ.
- Reuse namespace chỉ an toàn nếu ownership/lease và previous cleanup state được xác minh.
- Không reuse run ID chỉ vì test method name giống nhau.

### 21.5. Shards/workers

Gắn worker/shard ID vào namespace để debug và tránh collisions. Worker không được cleanup resource run-level khi worker khác cùng run còn hoạt động. Có thể có coordinator tổng hợp worker completion rồi mới run-level teardown.

## 22. Cleanup cho các hệ thống có state dùng chung

Không phải resource nào cũng có thể tạo riêng cho mỗi test. Khi dùng shared system, giảm phạm vi cleanup xuống đúng logical record:

| Hệ thống | Tạo riêng nếu có thể | Nếu bắt buộc shared |
| --- | --- | --- |
| PostgreSQL | Database/schema per run | `test_run_id`/primary IDs, scoped DELETE |
| Redis | Instance/database namespace | Unique key prefix + owner token |
| Kafka | Topic per run | Event correlation ID, unique group |
| RabbitMQ | Queue per run | Message ID/correlation, không purge shared queue |
| Object storage | Bucket/prefix per run | Exact key + version/upload ID |
| Filesystem | Temp root per run | Exact child path đã tạo |
| Docker | Network/container per run | IDs/labels + owner manifest |
| HTTP stub | Server per test | Mapping/request namespace, không reset shared state |
| External API | Sandbox tenant per run | Operation IDs, provider ledger/compensation |

### 22.1. Shared fixture read-only

Một số data reference (currency, country, product catalog baseline) có thể dùng chung. Nếu test chỉ đọc, không cần xóa. Nếu test phải sửa, tạo copy/tenant/schema riêng; đừng restore baseline toàn cục trong khi tests khác đang đọc.

### 22.2. External side effects không thể xóa

Email gửi thật, webhook ra bên ngoài, payment charge thật hoặc SMS đã gửi có thể không thể rollback. Integration tests nên dùng sandbox provider, fake recipient/tenant hoặc test adapter có state. Nếu test buộc phải tạo external effect, dùng explicit compensation/reversal API theo owner operation ID và audit rõ; đừng tuyên bố DELETE local record đã đảo ngược side effect.

## 23. Cleanup report: bằng chứng cho từng resource

Một report có thể ghi:

```text
runId             = it-8b2d...
testId            = OrderFlowIT.createsOrder
resourceType      = POSTGRES_ROWS
resourceId        = orders where test_run_id = it-8b2d...
ownerToken        = 0d4f...
cleanupStartedAt  = 2026-12-12T10:15:00Z
cleanupFinishedAt = 2026-12-12T10:15:00Z
outcome           = CLEANED
deletedCount      = 1
verifiedAbsent    = true
attempts          = 1
failureCode       = null
```

Đây là dữ liệu minh họa. Không log raw credentials, access tokens, personal data hoặc secret owner tokens. Resource ID có thể được rút gọn/hash trong logs nhưng manifest cần đủ định danh để cleanup chính xác.

### 23.1. Phân biệt deleted count và verified absent

`DELETE` trả affected rows = 0 có thể nghĩa resource đã absent, predicate không match hoặc owner sai. Cần phân biệt:

- Resource absent trước cleanup.
- Resource xóa thành công.
- Owner mismatch nên không xóa.
- Resource không tìm thấy do stale index/eventual consistency.
- Query verify lỗi.

Không ghi `CLEANED` nếu chỉ biết lệnh delete không ném exception.

### 23.2. Audit trail

Giữ report trong CI artifact/manifest theo retention hợp lý. Nó giúp tìm orphan, biết resource nào bị permission denied và xác định cleanup regression. Không cần log toàn bộ data payload.

## 24. Kiểm thử chính cleanup mechanism

Cleanup code cũng cần tests. Tạo fake resource store có nhiều owners A/B và xác minh:

1. Cleanup A xóa đúng resources A.
2. Resources B vẫn tồn tại.
3. Gọi cleanup A lần hai là idempotent.
4. Owner token mismatch không xóa lock/resource.
5. Failure một resource không ngăn cleanup các resources độc lập khác, nhưng report vẫn FAILED.
6. Worker đang active không bị janitor xóa.
7. Resource đã absent được ghi ALREADY_ABSENT/CLEANED theo contract.
8. Cleanup deadline hết thì resource còn lại được lưu manifest để retry sau.

### 24.1. Test negative ownership quan trọng hơn chỉ test delete thành công

Một test chỉ assert “resource A đã mất” chưa chứng minh cleanup an toàn. Cần assert “resource B vẫn còn”, đặc biệt khi cùng database, bucket, Redis hoặc broker.

### 24.2. Dùng disposable namespace để test destructive path

Cleanup implementation có thể được kiểm thử trên container/schema/prefix riêng do test harness tạo. Không chạy destructive cleanup test trên shared developer DB hoặc broker thật. Test fixture cần chứa resource có owner A, owner B và shared baseline để chứng minh predicate.

## 25. Chẩn đoán khi cleanup gây lỗi hoặc rò tài nguyên

### A. Test sau thất bại vì duplicate key từ run trước

Cleanup trước có thể không chạy do process crash; hoặc chỉ xóa rows nhưng không xóa outbox/inbox/unique key. Tìm run ID cũ, kiểm tra manifest và resource registry; cleanup đúng owner sau khi xác minh stale. Không xóa toàn bảng để làm test chạy lại.

### B. Test parallel mất rows của nhau

Predicate cleanup thiếu run ID, run ID được tái sử dụng, hoặc teardown dùng `TRUNCATE`. Gắn unique namespace và assert sibling data còn sau cleanup.

### C. Redis key còn sau teardown

Producer vẫn ghi sau scan, key không có prefix, cluster scan chưa hoàn tất hoặc cleanup chỉ gọi một page. Dừng writers, scan đầy đủ theo cursor, xóa exact keys và verify lại.

### D. Kafka consumer đọc event sau khi test đã xóa fixture

Listener vẫn in-flight hoặc retry topic/DLT còn message. Stop listener/producer, drain in-flight work, rồi dọn state. Không coi topic deletion là compensation cho downstream effect.

### E. Windows không xóa được temp directory

Một stream, watcher, process hoặc file mapping còn mở. Đóng owner handle trước, kiểm tra child process đã kết thúc; retry có giới hạn và báo path/owner cụ thể.

### F. Janitor xóa tài nguyên của run đang chạy

Lease/heartbeat quá ngắn, stale detection chỉ dựa timestamp, hoặc owner state không atomic. Tăng grace hợp lý, dùng active run registry và compare-and-set khi claim cleanup; test race giữa heartbeat và janitor.

### G. Lock của worker B bị xóa bởi cleanup worker A

Cleanup release lock theo key mà không so owner token. Dùng atomic compare-and-delete và fencing token; thêm test A stale/B current.

### H. Test PASS nhưng cleanup fail

Teardown exception bị swallow hoặc chỉ log warning. Gắn cleanup failure vào JUnit result/CI status và manifest; không báo suite xanh nếu resource cleanup bắt buộc chưa được xác minh.

### I. Cleanup cloud resource timeout

Delete API có thể eventual hoặc throttled. Retry hữu hạn theo Retry-After, poll exact resource ID và giữ manifest CLEANUP_FAILED nếu hết deadline. Không chạy lệnh xóa cả account/project.

### J. Docker host đầy orphan containers

Test process bị kill trước Testcontainers cleanup hoặc reusable container bị hiểu nhầm là orphan. Xác minh label + run lease + container ID, rồi janitor chỉ xóa đúng resources do harness tạo. Không dùng Docker prune trên host shared.

### K. Cleanup race với retry execution

CI rerun cùng test khi attempt trước vẫn active hoặc chưa hết lease. Dùng run ID mới, kiểm tra owner manifest và tránh reuse namespace cho tới khi old run terminal/cleaned.

### L. Cleanup report nói deleted nhưng resource vẫn còn

API trả 202, query kiểm tra sai namespace/region/version, hoặc delete marker che object version cũ. Verify exact identity và semantics của provider; phân biệt request accepted với physical/logical absence.

## 26. Ma trận tình huống kiểm thử ownership và teardown

| Mã | Given | When | Then / bằng chứng |
| --- | --- | --- | --- |
| `OWN01` | Hai run A/B có rows riêng | Cleanup A | Rows B còn nguyên |
| `OWN02` | Hai test methods trong cùng run | Cleanup method A | Resources method B còn |
| `OWN03` | Shared baseline + test rows | Cleanup run | Baseline còn, test rows mất |
| `OWN04` | Resource không có manifest owner | Cleanup request | Refuse delete |
| `OWN05` | Owner token đã đổi | Old owner cleanup | Không xóa resource mới |
| `OWN06` | Duplicate run ID attempt | Provision resource | Detect collision/fail safely |
| `OWN07` | Test setup fail sau create | Teardown | Resource đã đăng ký vẫn được cleanup |
| `OWN08` | Manifest write fail sau create | Setup | Rollback exact resource hoặc report orphan |
| `REG01` | Nhiều resources registered | Scope close | Close theo reverse order |
| `REG02` | Một close ném exception | Scope close | Các resource còn lại vẫn được close |
| `REG03` | Scope close hai lần | Second close | Idempotent |
| `REG04` | Register sau scope close | own() | Reject |
| `REG05` | Assertion fail và cleanup fail | JUnit teardown | Primary failure preserved, cleanup attached |
| `DB01` | Rows A/B cùng table | Cleanup run A | Scoped DELETE chỉ xóa A |
| `DB02` | FK parent/child | Cleanup owner | FK order/cascade chỉ trong scope |
| `DB03` | Test transaction chưa commit | Async worker reads | Visibility được xử lý rõ |
| `DB04` | Cleanup transaction chạy | Verify từ connection mới | Rows A absent |
| `DB05` | Schema name từ run ID | Drop schema | Validate identifier/owner trước |
| `REDIS01` | Prefix A/B | Cleanup A | Key B còn |
| `REDIS02` | Redis writer active | Cleanup | Quiesce trước scan/delete |
| `REDIS03` | Lock token A, hiện tại B | Cleanup A | Không DEL lock B |
| `KAFKA01` | Topic riêng A/B | Delete topic A | Topic B còn |
| `KAFKA02` | Shared topic events A/B | Cleanup A | Không xóa topic/records B |
| `KAFKA03` | Consumer in-flight | Teardown | Drain/stop trước delete |
| `KAFKA04` | Retry/DLT records | Cleanup | Owned events/state được xử lý |
| `AMQP01` | Queue A/B | Cleanup A | Queue B không purge |
| `AMQP02` | Unacked message | Stop consumer | Redelivery/terminal state rõ |
| `FILE01` | Temp dirs A/B | Delete A | B còn |
| `FILE02` | Path outside allowed root | Cleanup | Reject traversal |
| `FILE03` | Symlink in owned tree | Cleanup | Không follow link ra ngoài |
| `FILE04` | Open file handle | Delete tree | Close handle trước, bounded failure |
| `OBJ01` | Prefix A/B | Cleanup A | Objects B còn |
| `OBJ02` | Bucket versioning enabled | Delete object | Owned versions được xử lý |
| `OBJ03` | Multipart upload interrupted | Cleanup | Abort đúng upload ID |
| `OBJ04` | Delete returns 202 | Verify | Poll exact object đến terminal |
| `DOCKER01` | Container labels A/B | Cleanup A | Container B còn |
| `DOCKER02` | Shared Testcontainer | Test method teardown | Container không bị stop |
| `DOCKER03` | Reusable container | Run ends | Không xóa shared reusable resource |
| `PROC01` | Child process A/B | Stop A | Process B còn |
| `PROC02` | Port 0 server | Teardown | Server handle closed, no process kill by port |
| `LOCK01` | Lease A expires, B claims | Cleanup A | Lock B survives |
| `LOCK02` | Stale worker A resumes | Fencing check | Old token write rejected |
| `ASYNC01` | Worker has in-flight task | Teardown | Stop/drain before data delete |
| `ASYNC02` | Future ignores interrupt | Cancel | Bounded await, report not quiescent |
| `PAR01` | Two runs on shared infra | Cleanup A/B concurrently | Namespaces isolated |
| `PAR02` | Multiple methods in run | One method finishes | No run-level cleanup early |
| `PAR03` | Parallel tests | Shared mutable registry | No cross-close |
| `PAR04` | CI rerun | Old run still active | New namespace; janitor protects old |
| `JAN01` | Active heartbeat | Janitor scan | Do not delete |
| `JAN02` | Expired lease + grace + manifest | Janitor claim | Exact owned resources cleaned |
| `JAN03` | Lease refresh races janitor | Concurrent CAS | Only one owner transition wins |
| `JAN04` | No manifest | Janitor scan | Orphan candidate, no blind delete |
| `JAN05` | Partial cleanup | Janitor retry | Remaining resources cleaned, status reconciled |
| `CLEAN01` | Resource already absent | Cleanup twice | Idempotent ALREADY_ABSENT/CLEANED |
| `CLEAN02` | Delete transient 503 | Cleanup | Bounded retry, then verify |
| `CLEAN03` | Delete 403/owner mismatch | Cleanup | Fail fast, no broad retry |
| `CLEAN04` | Cleanup deadline exhausted | Cleanup | Manifest remains CLEANUP_FAILED |
| `CLEAN05` | One resource fails | Scope close | Other independent resources still attempted |
| `CLEAN06` | Delete accepted but not complete | Verify | Not marked CLEANED prematurely |

### 26.1. Phân tầng suite

- **Unit tests:** ResourceScope LIFO/idempotency, owner checks, path validation, manifest state machine.
- **JUnit integration:** per-method teardown, cleanup exception reporting, parallel scope isolation.
- **PostgreSQL Testcontainers:** scoped DELETE, schema ownership, transaction commit/rollback, lock token.
- **Redis/Kafka/RabbitMQ Testcontainers:** exact key/topic/queue cleanup, in-flight consumer behavior.
- **Filesystem/object storage tests:** path containment, versions, multipart abort, eventual delete.
- **Docker/worker tests:** container/process ownership, lease/janitor race, crash recovery.
- **CI smoke:** two runs parallel trên shared infrastructure, cleanup A không ảnh hưởng B.

## 27. Bài thực hành

### Bài A — ResourceScope đóng theo LIFO

**Mục tiêu:** đảm bảo tài nguyên được đăng ký và đóng đúng thứ tự.

1. Viết `ResourceScope` nhận các `AutoCloseable`.
2. Đăng ký A rồi B rồi C.
3. Close scope và assert thứ tự C, B, A.
4. Làm B close ném exception; xác minh A vẫn được close và lỗi được giữ lại.
5. Gọi close lần hai, assert không close lại.
6. Thử own resource sau close, assert reject.

**Nghiệm thu:** không leak resource khi một cleanup callback fail.

### Bài B — PostgreSQL cleanup chỉ xóa rows của run

**Mục tiêu:** chứng minh cleanup scoped.

- Dùng PostgreSQL Testcontainer.
- Seed rows thuộc run A, run B và shared baseline.
- Cleanup A bằng `test_run_id`.
- Query từ connection mới: A absent, B và baseline còn.
- Chạy cleanup A lần nữa và assert idempotent.
- Thử manifest owner mismatch và assert không xóa.

**Nghiệm thu:** negative ownership assertion là bắt buộc.

### Bài C — Redis key prefix và lock token

**Mục tiêu:** cleanup keyspace mà không xóa lock của owner khác.

1. Seed keys prefix A/B trong Redis Testcontainer.
2. Claim lock bằng token A.
3. Cho lease A hết hạn, worker B claim token B.
4. Chạy cleanup A.
5. Assert keys A được xóa, keys B và lock token B còn.
6. Verify scan xử lý đầy đủ nhiều cursor pages.

**Nghiệm thu:** không dùng `FLUSHDB`, compare-and-delete atomic.

### Bài D — Kafka topic và consumer teardown

**Mục tiêu:** dừng workers trước khi xóa topic.

- Tạo topic A/B và consumer group riêng.
- Gửi events cho cả hai runs.
- Cho consumer A xử lý một event chậm/in-flight.
- Trigger teardown A: stop producer/listener, wait handler completion.
- Delete topic/group A, verify topic B và event B còn.
- Chạy thêm test shared topic: chỉ lọc event A theo correlation ID.

**Nghiệm thu:** không purge topic shared.

### Bài E — Temp directory và path safety

**Mục tiêu:** xóa đúng thư mục test tạo.

1. Tạo temp directories A/B dưới allowed root.
2. Ghi files/subdirectories vào cả hai.
3. Cleanup A bằng exact path đã đăng ký.
4. Assert B còn nguyên.
5. Truyền path trỏ ra ngoài root và path bằng root, assert reject.
6. Thêm symlink case và xác minh không follow ra ngoài.
7. Mở file handle rồi test cleanup behavior trên Windows/CI.

**Nghiệm thu:** không glob/xóa thư mục cha.

### Bài F — Janitor và crash recovery

**Mục tiêu:** dọn orphan nhưng bảo vệ active runs.

- Tạo manifests A active heartbeat, B expired lease, C không có manifest.
- Janitor scan với grace period.
- A phải được giữ; B được claim cleanup và dọn đúng resources; C chỉ thành ORPHAN_CANDIDATE.
- Tạo race heartbeat B với janitor claim, assert compare-and-set chỉ cho một phía thắng.
- Giả lập cleanup B fail một resource; manifest giữ CLEANUP_FAILED và lần janitor sau chỉ dọn phần còn lại.

**Nghiệm thu:** janitor không xóa dựa trên prefix/mtime đơn lẻ.

### Bài G — Hai test runs chạy song song trên hạ tầng chung

**Mục tiêu:** xác minh cleanup không phá tests khác.

1. Dựng một PostgreSQL/Redis/Kafka stack dùng chung.
2. Khởi động run A và B với namespace riêng.
3. Cả hai tạo rows, keys và events cùng lúc.
4. Kết thúc A trước, chạy cleanup A.
5. Trong khi B vẫn đang đọc/ghi, assert B không lỗi và resources B còn.
6. Kết thúc B và cleanup B.
7. Kiểm tra manifest cả hai CLEANED và shared infrastructure vẫn hoạt động.

**Nghiệm thu:** test này nên chạy với parallel execution thật, không chỉ sequential calls trong một thread.

### Câu hỏi tự kiểm tra

1. Vì sao test sử dụng một container không có nghĩa nó sở hữu container?
2. Run ID khác test method ID ở phạm vi nào?
3. Khi nào run-level cleanup được phép chạy?
4. Vì sao `TRUNCATE CASCADE` không an toàn với database dùng chung?
5. `@Transactional` của JUnit có rollback được transaction của async listener không?
6. Tại sao phải đăng ký resource ngay sau khi tạo?
7. Vì sao registry thường đóng theo LIFO?
8. Nếu một resource close ném exception, các resources còn lại cần được xử lý ra sao?
9. Vì sao `FLUSHDB` không phải cleanup strategy cho Redis shared?
10. Kafka topic riêng khác shared topic có correlation ID ở điểm nào?
11. Vì sao xóa topic không đảo ngược side effect ở consumer?
12. Vì sao cleanup lock phải so owner token?
13. Fencing token giải quyết vấn đề stale worker nào?
14. `Future.cancel(true)` có bảo đảm task đã dừng không?
15. Tại sao cần quiesce workers trước khi xóa rows?
16. Prefix object storage có phải security boundary không?
17. Versioned bucket cần cleanup những gì ngoài delete marker?
18. Tại sao `docker system prune` nguy hiểm trên shared host?
19. Janitor cần bằng chứng gì trước khi xóa resource?
20. Vì sao mtime cũ không đủ để kết luận resource orphan?
21. Cleanup trả HTTP 202 có thể được đánh dấu CLEANED ngay không?
22. Cleanup failure nên ảnh hưởng test result thế nào?
23. Khi nào một test run có thể dùng shared fixture read-only?
24. Làm sao chứng minh cleanup A không làm mất resources B?

## 28. Checklist trước khi merge teardown logic

### 28.1. Ownership và định danh

- [ ] Mọi tài nguyên do test tạo đều có run ID/test ID/resource ID.
- [ ] Resource registry/manifest ghi ownership ngay sau provision.
- [ ] Run ID duy nhất qua CI retries, shards và parallel workers.
- [ ] Resource được dùng chung được phân biệt với resource test sở hữu.
- [ ] Owner token/fencing được kiểm tra cho locks/leases có thể chuyển owner.
- [ ] Không suy ownership chỉ từ tên/prefix/timestamp.

### 28.2. Phạm vi xóa

- [ ] Database cleanup lọc đúng run/test IDs; không TRUNCATE shared tables.
- [ ] Redis cleanup chỉ xóa exact prefix/keys; không FLUSHDB/FLUSHALL.
- [ ] Kafka/RabbitMQ cleanup chỉ xóa topics/queues/groups do run tạo.
- [ ] Shared topics/queues không bị purge/reset vì một test method.
- [ ] Filesystem cleanup chỉ xóa exact temp path dưới allowed root.
- [ ] Object storage cleanup xử lý đúng keys/versions/multipart upload IDs.
- [ ] Docker cleanup chỉ stop/remove container/network/volume IDs đã đăng ký.
- [ ] Process cleanup dùng process handle/owner identity, không kill theo tên/port.
- [ ] Lock release compare owner token, không DEL key mù.

### 28.3. Teardown ordering và concurrency

- [ ] Stop accepting new work trước cleanup.
- [ ] Cancel triggers/producers/listeners thuộc run.
- [ ] Wait in-flight handlers và file/network handles.
- [ ] Release locks/fault proxies đúng owner.
- [ ] Chỉ sau quiescence mới delete durable data.
- [ ] Run-level cleanup đợi mọi test methods/workers hoàn tất.
- [ ] Resource registry không static/shared mutable giữa parallel tests.
- [ ] Cleanup A có negative assertion chứng minh resources B còn.

### 28.4. Failure recovery và observability

- [ ] Cleanup idempotent khi gọi lặp.
- [ ] Cleanup retries có classification, cap, deadline và không retry owner mismatch.
- [ ] Delete API eventual được poll exact resource đến terminal.
- [ ] Cleanup errors được attach vào test result, không bị swallow.
- [ ] Manifest giữ partial failures để janitor reconcile.
- [ ] Janitor yêu cầu manifest/tag, expired lease, grace và atomic owner claim.
- [ ] Active heartbeat bảo vệ run đang chạy.
- [ ] Dry-run/audit và batch limits có cho janitor.
- [ ] Report phân biệt CLEANED, ALREADY_ABSENT, NOT_OWNER và CLEANUP_FAILED.
- [ ] Logs không chứa secrets/PII.

### 28.5. Kiểm thử thực tế

- [ ] Có unit tests cho registry LIFO/idempotency/error aggregation.
- [ ] Có integration tests với hai run A/B trên shared infrastructure.
- [ ] Có test setup failure sau resource creation.
- [ ] Có test process crash/orphan cleanup nếu resource external cần janitor.
- [ ] Có test lease/janitor race và stale owner.
- [ ] Có test worker in-flight khi teardown.
- [ ] Có test exact verification sau delete.
- [ ] Không dùng sleep dài hoặc cleanup global để làm CI xanh.

## 29. Tổng kết

**Dọn tài nguyên chỉ thuộc lần chạy hiện tại** bắt đầu bằng việc xác định ownership trước khi tạo tài nguyên. Mỗi run/test cần namespace duy nhất; mỗi resource cần exact ID và owner token/manifest. Resource registry giúp ghi lại tài nguyên ngay lúc provision, đóng theo lifecycle có kiểm soát và không bỏ sót khi setup/test thất bại.

Khi teardown, hãy **dừng producers/workers, chờ in-flight work, release locks/faults, xóa đúng resources và verify absence**. PostgreSQL dùng scoped rows/schema, Redis dùng prefix và compare-and-delete, Kafka/RabbitMQ dùng topic/queue/group riêng hoặc event-level correlation, filesystem dùng exact temp path, object storage dùng key/version/upload ID, Docker dùng Testcontainers/owned IDs và process cleanup dùng handle của child process. Không dùng lệnh toàn cục trên hạ tầng shared.

Với process crash, in-memory cleanup không đủ. Manifest, lease/heartbeat, grace period và janitor có atomic ownership checks cho phép thu hồi orphan mà vẫn bảo vệ runs đang hoạt động. Cleanup phải idempotent, bounded, có report; nếu cleanup bắt buộc thất bại, CI cần thể hiện failure thay vì âm thầm bỏ qua.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, phối hợp **JUnit 5, Spring TestContext, Testcontainers, PostgreSQL, Redis, Kafka/RabbitMQ, filesystem và external test providers** để kiểm tra cleanup đúng boundary. Một teardown đạt yêu cầu phải trả lời được: **ai tạo resource, ID chính xác là gì, ai còn dùng nó, writer đã dừng chưa, cleanup chỉ xóa tài nguyên của run hiện tại chưa, resource của run khác còn nguyên không, và nếu process chết thì janitor sẽ thu hồi thế nào?**
