# Kiểm tra ma trận tương thích giữa phiên bản client, thư viện và máy chủ

## 1. Vì sao kiểm thử tương thích là một phần của kiểm thử NoSQL?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập NoSQL theo bốn mô hình chính: document với MongoDB, key-value với Redis, wide-column với Cassandra và graph với Neo4j. Một lời gọi truy vấn thường đi qua nhiều tầng: mã nghiệp vụ, framework, Java driver, thư viện phụ thuộc, giao thức mạng, cơ chế xác thực và server hoặc cluster. Mỗi tầng có vòng đời nâng cấp riêng.

Ứng dụng có thể biên dịch thành công nhưng vẫn lỗi trong các tình huống như:

- Driver mới không hỗ trợ phiên bản Java Runtime đang chạy, hoặc phát sinh lỗi **NoSuchMethodError** vì phiên bản thư viện phụ thuộc không đồng nhất.
- Client mở được TCP connection nhưng thất bại trong bước thương lượng giao thức, xác thực hoặc TLS.
- Các lệnh CRUD đơn giản chạy được, nhưng transaction, tính năng truy vấn hoặc tùy chọn read/write consistency đang dùng lại không khả dụng.
- Một node mới trong cluster hoạt động bình thường, còn một node cũ chưa nâng cấp làm lỗi xảy ra không thường xuyên khi routing.
- Thay đổi phiên bản không gây exception nhưng thay đổi cách serialize UUID, timestamp, decimal hoặc cách phân trang, dẫn tới sai dữ liệu.
- Khi failover, driver tự retry một thao tác không idempotent hoặc không xử lý đúng kết quả commit chưa rõ.

Chương **Kiểm thử** vì thế cần một **ma trận tương thích được xác định theo nhu cầu thực tế**, gắn từng tổ hợp phiên bản với các bài thử và bằng chứng, thay vì chỉ thử một lần trên môi trường phát triển.

Sau bài học, người học có thể:

1. Liệt kê các chiều phiên bản và điều kiện triển khai ảnh hưởng tới ứng dụng Java truy cập MongoDB, Redis, Cassandra hoặc Neo4j.
2. Phân biệt **hỗ trợ chính thức**, **đã kiểm chứng bằng test** và **chưa biết**, đồng thời không suy ra tương thích chỉ từ kết nối thành công.
3. Chọn các tổ hợp cần kiểm tra theo rủi ro, tạo bài thử tự động từ handshake đến tính đúng của dữ liệu và hành vi khi sự cố.
4. Tổ chức CI và quy trình nâng cấp từng bước, có bằng chứng chấp nhận và phương án rollback.

## 2. Ma trận tương thích gồm những chiều nào?

Một tổ hợp chạy thực tế thường có dạng:

~~~text
Application source + compiled bytecode
   |
   +-- JDK/JRE version, JVM flags, truststore
   +-- Framework / starter / dependency BOM
   +-- Java client or driver version
   +-- Transitive libraries (Netty, Reactor, logging, codecs...)
   |
   +-- Protocol (wire protocol / RESP / CQL native / Bolt)
   +-- TLS + authentication + connection/routing configuration
   |
   +-- Server version + edition + feature settings
   +-- Topology (standalone, replica set, cluster, multi-DC...)
   +-- Rolling-upgrade state and mixed-version nodes
~~~

Không thể đánh giá bằng một cặp số phiên bản client/server mà bỏ qua runtime, cấu hình và tính năng. Các chiều quan trọng:

| Chiều | Nội dung cần ghi | Loại lỗi có thể phát sinh |
| --- | --- | --- |
| Java runtime | JDK/JRE, bản phân phối, kiến trúc, TLS/security provider | Class file quá mới, TLS handshake lỗi, thread hoặc memory khác |
| Framework và thư viện | Spring Boot/starter, BOM, dependency versions, driver API | Lỗi liên kết nhị phân, phiên bản Netty/reactive stack chồng chéo |
| Client/driver | Tên, major/minor/patch, sync/async/reactive, codec | Thay API, default mới, serialization khác |
| Database server | Sản phẩm, phiên bản thực tế, edition, feature flags | Lệnh không tồn tại, thông số bị bỏ, yêu cầu quyền khác |
| Protocol | Giao thức và mức thương lượng thực tế | Handshake bị từ chối, một số feature bị chặn |
| Security | TLS version, CA/truststore, hostname verification, auth mechanism | Không kết nối hoặc xác thực thất bại dù ping TCP thành công |
| Topology | Single node, replica set, sharded cluster, multi-DC, read replicas | Routing sai, failover, tính nhất quán khác |
| Data model | Codec, schema, indexes/constraints, TTL, timezone, số học | Đọc/ghi không tương thích hoặc dữ liệu bị biến dạng |
| Environment | CPU/OS/container, DNS/SRV, proxy, NAT, timeout | Hoạt động ở local nhưng lỗi trên Kubernetes/CI |

**Phiên bản chính xác** cần được ghi đến mức patch khi có thể; nhưng điều kiện quan trọng hơn là **tổ hợp thực tế đã triển khai** và **tập tính năng ứng dụng sử dụng**. Số phiên bản trong ví dụ ở bài chỉ là nhãn minh họa; tương thích thật phải đối chiếu tài liệu chính thức và thử trên môi trường phù hợp.

### Ba câu hỏi khác nhau

- **Nhà cung cấp công bố hỗ trợ không?** Đọc compatibility matrix, release notes, yêu cầu Java tối thiểu, version policy, những tính năng giới hạn và thời hạn hỗ trợ.
- **Dự án đã thử thành công không?** Có CI run, môi trường, testcase, dữ liệu và kết quả tái hiện được.
- **Có được phê duyệt để chạy production không?** Cần cả chính sách bảo mật, chất lượng, hiệu năng, quy trình rollout/rollback và hỗ trợ vận hành.

Một tổ hợp có thể chạy qua smoke test nhưng **không nằm trong khoảng hỗ trợ của nhà cung cấp**. Ngược lại, tổ hợp được công bố hỗ trợ vẫn có thể gặp lỗi trong logic serialize hoặc cấu hình riêng của dự án.

## 3. Cách biểu diễn kết quả ma trận

Nên tách trạng thái **hỗ trợ** và **kết quả kiểm thử** thay vì dùng một nhãn PASS chung.

| Trường | Ý nghĩa | Ví dụ giá trị |
| --- | --- | --- |
| Combo ID | Mã tổ hợp ổn định | MONGO-C02 |
| Client runtime | Phiên bản Java và framework | JDK-target, Spring-stack-candidate |
| Driver | Tên, phiên bản chính xác, tùy chọn | MongoDB sync driver target |
| Server | Phiên bản, edition, cấu hình | Server target, replica set |
| Protocol/security | Phương thức xác thực, TLS, routing | TLS enabled, auth required |
| Vendor support | Theo nguồn chính thức | SUPPORTED, UNSUPPORTED, UNKNOWN |
| Test status | Theo evidence của dự án | PASS, FAIL, BLOCKED, NOT_RUN |
| Required features | Các tính năng dự án phụ thuộc | CRUD, index, transaction, failover |
| Evidence | CI run, report, hash cấu hình | Run ID / artifact path |
| Decision | Quyết định sử dụng | APPROVED, CONDITIONAL, REJECTED |

Ví dụ ma trận kế hoạch có nhãn trừu tượng:

| Combo | Database | Java | Driver | Server | Topology | Mục tiêu |
| --- | --- | --- | --- | --- | --- | --- |
| M-BASE | MongoDB | JDK đang chạy | Driver đang chạy | Server đang chạy | Replica set | Baseline |
| M-UPG-D | MongoDB | JDK đang chạy | Driver đề xuất | Server đang chạy | Replica set | Nâng driver trước |
| M-UPG-S | MongoDB | JDK đang chạy | Driver đề xuất | Server đích | Replica set hỗn hợp trong rollout | Nâng server |
| R-BASE | Redis | JDK đang chạy | Lettuce/Jedis hiện tại | Server hiện tại | Sentinel/Cluster thực tế | Baseline |
| R-UPG | Redis | JDK đích | Driver đích | Server đích | Topology thực tế | Protocol, failover |
| C-UPG | Cassandra | JDK đích | CQL driver đích | Server đích | Multi-node/đúng DC | Protocol, LWT, paging |
| N-UPG | Neo4j | JDK đích | Neo4j Java Driver đích | Server đích | Cluster/routing | Bolt, Cypher, transactions |

Tên **hiện tại/đích** phải được thay bằng phiên bản thực tế trong báo cáo chạy test. Bảng trên **không tuyên bố mọi kết hợp đều tương thích**. Một tổ hợp chỉ được đánh dấu APPROVED sau khi có nguồn hỗ trợ, test và đánh giá thay đổi.

### Những trạng thái cần tránh nhầm lẫn

- **UNKNOWN**: chưa tìm thấy nguồn xác nhận, không tự suy ra là UNSUPPORTED.
- **NOT_RUN**: chưa chạy test; không tương đương PASS.
- **BLOCKED**: môi trường chưa sẵn sàng, ví dụ không có cluster TLS để test.
- **FAIL**: phải kèm test case, lỗi và bước tái hiện; không quy tất cả lỗi cho bất tương thích phiên bản.
- **PASS**: chỉ khẳng định **tập phép thử đã chạy** với đúng cấu hình đó.

## 4. Chọn tổ hợp theo rủi ro, tránh tích Descartes không cần thiết

Nếu có 3 phiên bản JDK, 4 driver, 5 server, 2 phương thức TLS và 3 topology, toàn bộ có **3 × 4 × 5 × 2 × 3 = 360** tổ hợp trước khi thêm chế độ sync/reactive hoặc authentication. Không nên chạy hàng trăm môi trường nặng trong mọi pull request.

Một cách chia độ sâu:

1. **Baseline:** tổ hợp production hiện tại. Chạy regression thường xuyên để biết thay đổi mới gây lỗi thật hay môi trường có vấn đề.
2. **Target:** tổ hợp dự định nâng cấp, gồm driver, JDK, server và cấu hình dự kiến.
3. **Giao thoa khi rolling upgrade:** driver cũ gặp server mới; driver mới gặp server cũ; cluster có node khác phiên bản khi nhà cung cấp cho phép.
4. **Biên hỗ trợ:** phiên bản thấp nhất/cao nhất được dự án tuyên bố hỗ trợ; các bản có thay đổi giao thức, mặc định TLS hoặc serialization.
5. **Tổ hợp rủi ro cao:** nhiều datacenter, replica/shard, thay đổi auth/TLS, transaction, TTL, failover, data format.

**Pairwise testing** có thể dùng cho một phần cấu hình độc lập để giảm số tổ hợp. Nhưng những phụ thuộc có tương tác rõ ràng như **driver × server × giao thức × tính năng giao dịch** cần test trực tiếp, không thể chỉ dựa vào pairwise. Mọi kết hợp khác được bỏ qua phải ghi là NOT_RUN/ngoài phạm vi, không âm thầm coi là tương thích.

## 5. Nguồn kiểm chứng và dependency inventory

Trước khi viết test, xác định nguồn sự thật cho thông số:

- Tài liệu **compatibility/support matrix**, requirements và release notes từ nhà cung cấp của đúng driver/server.
- Tài liệu mô tả tính năng cần dùng, thời điểm xuất hiện hoặc ngừng hỗ trợ và phạm vi cluster/edition.
- Dependency graph của ứng dụng Java: Maven dependency tree, Gradle dependencies, BOM và lockfile nếu dự án có dùng.
- Manifest container/server đang chạy, trạng thái từng node, các cờ tương thích, JDK thực tế.
- Cấu hình driver: URI, protocol, auth mechanism, TLS, read/write concern hoặc consistency, retry, timeouts và serialization.

Ví dụ dự án Maven có thể chụp danh sách phụ thuộc để phân tích:

~~~text
./mvnw dependency:tree
~~~

Với Gradle:

~~~text
./gradlew dependencies --configuration runtimeClasspath
~~~

Các lệnh trên được chạy trong **dự án ứng dụng cần kiểm tra**, không phải trong bài học này. Khi lưu kết quả, không đưa username/password, URI chứa credential hoặc token cấu hình vào artifact CI. Kiểm tra cả dependency transitively kéo theo **Netty, Reactor, SLF4J, Jackson, codec hoặc native transport**; xung đột có thể chỉ xuất hiện lúc chạy, dù build đã qua.

Nếu framework tự quản lý version của driver qua BOM, nâng dependency riêng lẻ phải được đánh giá vì có thể phá dải phiên bản mà framework đã kiểm tra. Trước khi pin hoặc override, xác nhận chính sách version alignment và kiểm thử toàn bộ đường truy cập.

## 6. Các tầng kiểm thử cho từng tổ hợp

### Tầng 0 — Build và runtime linkage

Build trên phiên bản JDK đích, chạy test suite với runtime JDK thực, kiểm tra class loading và mã sử dụng các API cũ/mới. Bằng chứng cần có: version Java thật, dependency tree, compile và startup logs đã lọc dữ liệu nhạy cảm.

Các lỗi ví dụ:

- **UnsupportedClassVersionError**: bytecode hoặc thư viện yêu cầu JDK mới hơn runtime.
- **NoClassDefFoundError**, **ClassNotFoundException**: class thiếu hoặc dependency bị loại.
- **NoSuchMethodError**: các bản thư viện tại compile-time và runtime không đồng nhất.

Những lỗi này thường do môi trường/phụ thuộc, chưa chắc do server NoSQL.

### Tầng 1 — Kết nối, auth, TLS và protocol negotiation

Không dừng ở việc mở socket. Thử:

1. Tạo driver đúng URI, DNS/SRV, routing và TLS/truststore thực tế.
2. Xác thực bằng cơ chế thực tế và kiểm tra phân quyền của tài khoản ứng dụng.
3. Chạy một command nhỏ hợp lệ, xác nhận driver đã thương lượng giao thức.
4. Tái kết nối sau đóng kết nối và thử từ chối certificate sai/hostname không khớp.
5. Trên cluster, xác nhận client khám phá node, routing và thay đổi node đúng kỳ vọng.

Lưu ý **ping thành công chỉ chứng minh lát cắt rất hẹp**: có thể kết nối và thực thi một lệnh đơn giản. Ping không chứng minh hỗ trợ transaction, feature flags, durability hay failover.

### Tầng 2 — CRUD và tương thích dữ liệu

Kiểm tra tối thiểu: insert, read, update, delete, lọc/sắp xếp/phân trang, kiểu dữ liệu biên, serialization/deserialization qua driver và qua phiên bản dịch vụ có thể tồn tại song song khi rollout.

Các dữ liệu thử cần có **null/missing, Unicode, chuỗi dài, số nguyên lớn, số thập phân, ngày giờ và timezone, UUID, byte arrays, danh sách lồng nhau**, cùng dữ liệu cũ đã tồn tại trước nâng cấp. Với Redis, đặc biệt kiểm tra codec cho key/value nếu đang dùng Spring Data Redis, Jackson hoặc custom serializer. Với Cassandra, xét kiểu CQL, prepared/bound statements, paging và mapping; Neo4j cần kiểm tra Cypher value types và graph entities; MongoDB cần kiểm tra BSON codec và UUID representation phù hợp.

### Tầng 3 — Tính năng ứng dụng phụ thuộc

Chạy test cho **tính năng đang dùng thật**, chẳng hạn unique indexes, aggregation, JSON commands hoặc Lua, LWT, transaction, causal read, reactive stream, change stream, TTL, batch, CDC, bulk write. Nếu feature chỉ có ở một dải phiên bản hoặc topology, test phải **đánh dấu điều kiện tiên quyết rõ ràng**.

Không coi kết quả lỗi “feature unavailable” là PASS của cùng test. Nếu hệ thống chủ động fallback, kiểm thử fallback phải xác nhận giữ nguyên bất biến dữ liệu và hành vi API.

### Tầng 4 — Topology và phục hồi

Kiểm tra reconnect, node restart, failover, thay đổi leader/primary, DNS update, pool cleanup, retry/backoff, kết quả commit chưa rõ và khả năng đọc lại dữ liệu. Các bài thử này cần topology thật phù hợp: một container standalone không đủ chứng minh hành vi replica set hoặc multi-datacenter.

### Tầng 5 — Hiệu năng và vận hành

So sánh throughput, p50/p95/p99, timeout, số connection và in-flight, CPU/bộ nhớ, tốc độ GC, truy vấn chậm và replication lag. Cần baseline với cùng workload/dataset. CI chức năng trên máy dùng chung không phải môi trường đáng tin để đặt ngưỡng hiệu năng tuyệt đối cho mọi phiên bản.

| Tầng | Kết quả PASS tối thiểu | Nếu lỗi thì điều tra |
| --- | --- | --- |
| Build/runtime | Build và chạy test class thật | JDK, classpath, dependency BOM |
| Handshake | Kết nối TLS/auth và chạy command hợp lệ | Protocol, hostname, certificate, quyền |
| CRUD/data | Dữ liệu ghi rồi đọc lại giống kỳ vọng | Codec, kiểu dữ liệu, API default |
| Feature | Invariant nghiệp vụ vẫn đúng | Khả năng của server, feature config, topology |
| Fault | Retry/timeout/failover đúng hợp đồng | Pool, routing, idempotency, consistency |
| Performance | Không hồi quy vượt ngưỡng đã duyệt | Query plan, protocol, thread, server resources |

## 7. MongoDB: những điểm tương thích cần thử

Với MongoDB Java Driver, cần phân biệt các lựa chọn **synchronous, asynchronous hoặc reactive** đang dùng, phiên bản **BSON codec**, server version và topology standalone/replica set/sharded cluster.

Điểm kiểm thử ưu tiên:

| Nhóm | Test cụ thể | Vì sao |
| --- | --- | --- |
| Kết nối | URI, DNS SRV, TLS, auth, server discovery | Đổi driver có thể làm lộ vấn đề ở handshake hoặc config |
| BSON | UUID, Decimal128, Date, nested document, null/missing | Nguy cơ khác representation và mapping |
| Index | Tạo/tìm index; unique index; explain query shape | Query vẫn đúng và không mất bảo đảm uniqueness |
| Ghi | Write concern, retryable writes, duplicate key, timeout | Đúng kết quả và xử lý ghi chưa rõ |
| Transaction | Session, transaction trên replica set/sharded topology phù hợp | Ping standalone không kiểm chứng transaction |
| Read | Read preference, read concern, cursor, pagination | Có thể thay đổi mức dữ liệu được quan sát |
| Cluster | Primary step-down, pool reconnect, read routing | Kiểm tra toàn tuyến sau chuyển vai trò node |

Một số tính năng MongoDB phụ thuộc **phiên bản máy chủ, Feature Compatibility Version (FCV), cấu hình replication hoặc topology**, chứ không chỉ version driver. Khi nâng cấp server theo rolling upgrade, cần kiểm tra trạng thái FCV và hỗ trợ mixed-version cluster theo tài liệu của phiên bản mục tiêu. Không nâng FCV hay bật feature mới trước khi đánh giá tác động tới khả năng rollback.

### Mẫu test Java/JUnit với server thật

Ví dụ sau minh họa một **smoke test có thao tác đọc/ghi và ràng buộc unique**, dùng URI tới môi trường tích hợp do CI cung cấp. Mã giả định đã thêm MongoDB synchronous Java Driver và JUnit Jupiter tương ứng trong dependency của dự án.

~~~java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import java.util.Objects;
import java.util.UUID;
import org.bson.Document;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class MongoCompatibilityIT {
    @Test
    void pingCrudAndUniqueIndexWork() {
        String uri = Objects.requireNonNull(
            System.getenv("TEST_MONGO_URI"),
            "TEST_MONGO_URI must point to a test database"
        );
        try (MongoClient client = MongoClients.create(uri)) {
            String dbName = "compat_" +
                UUID.randomUUID().toString().replace("-", "");
            MongoDatabase db = client.getDatabase(dbName);
            try {
                Document pong = db.runCommand(new Document("ping", 1));
                assertEquals(1.0,
                    ((Number) pong.get("ok")).doubleValue());

                MongoCollection<Document> orders =
                    db.getCollection("orders");
                orders.createIndex(
                    Indexes.ascending("externalReference"),
                    new IndexOptions().unique(true)
                );

                orders.insertOne(new Document("_id", "o1")
                    .append("externalReference", "ref-1")
                    .append("status", "NEW"));

                Document loaded = orders.find(
                    new Document("_id", "o1")).first();
                assertNotNull(loaded);
                assertEquals("NEW", loaded.getString("status"));

                assertThrows(MongoWriteException.class,
                    () -> orders.insertOne(
                        new Document("_id", "o2")
                            .append("externalReference", "ref-1")
                    )
                );
                assertEquals(1, orders.countDocuments());
            } finally {
                db.drop(); // Chỉ chạy trên database test do ca thử tạo.
            }
        }
    }
}
~~~

Test này cho bằng chứng về **kết nối, BSON document, CRUD cơ bản và unique index**. Nó **không kiểm chứng** transaction, failover, read/write concern, tính năng sharding hoặc bảo mật TLS: cần test bổ sung. URI chỉ được lấy từ biến môi trường trong CI và không được in ra log; cần dùng credential/test cluster riêng với phạm vi quyền rõ ràng.

Nếu test unique thất bại, kiểm tra **loại và mã lỗi thật**, trạng thái index đã được tạo và dữ liệu cuối. Không đánh đồng timeout/lỗi mạng với duplicate-key enforcement.

## 8. Redis: thư viện client, RESP, cluster và serialization

Ở Java, Redis thường được truy cập qua **Lettuce**, **Jedis**, Spring Data Redis hoặc một thư viện bao ngoài khác. **Redis server version** là một phần của khả năng tương thích; ngoài ra cần kiểm tra chế độ standalone, Sentinel, Cluster, module/add-on và RESP version được thương lượng.

Những thay đổi dễ gây sự cố:

- Chuyển RESP2/RESP3 có thể làm thay đổi biểu diễn kiểu trả về ở client hoặc các command/module liên quan; cần thử cả codec và các trường hợp nil/array/map.
- Serialization do ứng dụng tự chọn (String, JSON, binary, Java serialization) có thể không tương thích giữa hai phiên bản service cùng đọc một key.
- Cluster yêu cầu key-slot routing, redirection và multi-key operation đúng phạm vi; test standalone không bao phủ tình huống này.
- Lua scripting, pipelining, transaction và blocking command có đặc điểm connection/lỗi riêng; tăng pool không giải quyết mọi vấn đề.
- Cache TTL, eviction và persistence ảnh hưởng đến việc đọc lại dữ liệu sau nâng cấp hoặc failover.

Một ma trận thử Redis có thể bao gồm:

| Test | Tình huống tối thiểu | Kỳ vọng |
| --- | --- | --- |
| String/byte codec | Ghi bằng phiên bản ứng dụng cũ, đọc bằng phiên bản mới và ngược lại | Giá trị giải mã đúng; nếu schema đổi phải có migration |
| Key expiry | SET với TTL, đọc trước/sau hết hạn | Hành vi TTL phù hợp policy |
| Conditional set | SET với NX, hai writer tranh chấp | Chỉ một writer tạo key khi nó chưa tồn tại |
| Pipelining | Gửi nhiều lệnh, xử lý thứ tự/kết quả | Không nhầm response hoặc tạo queue vô hạn |
| RESP | Thử protocol được client/server hỗ trợ | Kiểu kết quả phù hợp cách ứng dụng xử lý |
| Cluster/failover | Thay vai trò node, MOVED/ASK/routing | Client khôi phục và không làm lặp tác động |
| Lua/multi-key | Key cùng hash slot nếu yêu cầu | Script/transaction chạy đúng phạm vi |

Chú ý: **SET NX thành công không tương đương một uniqueness constraint bền vững xuyên mọi failover**. Nếu dùng Redis cho idempotency, thử cả TTL, persistence, restart và trạng thái duplicate khi client timeout sau khi server đã ghi.

Khi tích hợp Spring Data Redis, cần kiểm tra phiên bản framework và Redis client được framework hỗ trợ, cách cấu hình connection factory cùng serializers. Việc chỉ kiểm thử command trực tiếp qua Lettuce chưa chứng minh mapping của Spring Data Redis hoạt động đúng.

## 9. Cassandra: native protocol, driver và schema compatibility

Với Cassandra Java Driver, các yếu tố quan trọng gồm phiên bản server, **native protocol/CQL**, phiên bản Java driver, datacenter, contact points, chính sách load balancing và replication.

Nên thử:

1. **Khởi tạo CqlSession**: khám phá node, local datacenter chính xác, auth/TLS và khả năng kết nối toàn cụm.
2. **Prepared statements**: prepare/bind/execute, invalidation hoặc reprepare sau thay đổi schema hay node restart.
3. **Kiểu dữ liệu CQL**: timestamp, date, timeuuid/uuid, decimal, collections, UDT, null/unset; đặc biệt khi chuyển đổi dữ liệu cũ.
4. **Paging và truy vấn theo partition**: paging state, thứ tự clustering, TTL/tombstone, consistency level.
5. **Conditional write/LWT**: INSERT IF NOT EXISTS, UPDATE IF với serial consistency phù hợp.
6. **Fault handling**: một replica bị chậm, node mất kết nối, timeout, retry/speculative execution và kết quả ghi có thể chưa rõ.

Không giả định vì hai phiên bản có cùng tên **CQL** nên tất cả command, protocol options, index hoặc tính năng mới đều hỗ trợ giống nhau. Một số tính năng còn phụ thuộc vào cấu hình cluster và distribution triển khai.

Đặc biệt, ma trận nâng cấp **server ở các node của cùng cluster** phải dựa trên quy trình rolling upgrade mà nhà cung cấp hỗ trợ; thử nghiệm kết nối trên cụm mixed-version hợp lệ, tiếp tục đọc/ghi dữ liệu cũ và đánh giá khả năng rollback theo giai đoạn. Test Cassandra cần có **đúng datacenter/replication/consistency settings**, không chỉ một node container.

Ví dụ bảng case:

| Case | Kết quả cần xác minh |
| --- | --- |
| CQL prepare ở node A, thực thi ở node B | Câu lệnh/codec vẫn hợp lệ |
| Thay schema khi client đang chạy | Driver xử lý metadata/reprepare theo kỳ vọng |
| Hai client INSERT IF NOT EXISTS cùng key | Chỉ một LWT applied, không tạo trùng |
| Paging kết quả có thứ tự ổn định | Không bỏ/mất bản ghi do logic client |
| Replica timeout với consistency đã chọn | Client trả kết quả/exception đúng hợp đồng |
| Cluster đang nâng từng node | Các thao tác được phép vẫn chạy đúng |

## 10. Neo4j: Bolt, Cypher, driver API và cluster routing

Neo4j Java Driver giao tiếp qua **Bolt**; cần kiểm tra khả năng thương lượng giao thức giữa **driver version** và **server version**, cũng như các thay đổi của Cypher và transaction APIs. Ứng dụng dùng **Driver** dài hạn nhưng tạo **Session/transaction** theo đơn vị công việc; cần thử cả đường dẫn dùng URI trực tiếp và routing URI nếu production có cluster.

Các nội dung ưu tiên:

- **verifyConnectivity** và thực thi một Cypher đơn giản bằng cùng auth/TLS với production.
- **Parameterized query** và mapping kiểu dữ liệu Cypher/Neo4j value qua Java.
- **Session/transaction lifecycle**: mở/đóng đúng và retry callback của managed transaction không tạo tác động ngoài không idempotent.
- **Indexes/constraints**: tạo, dùng và kiểm thử unique constraint; hành vi của câu Cypher hiện có sau nâng server.
- **Bookmarks/causal consistency**: đường đọc sau ghi trong cluster thấy trạng thái được cam kết theo hợp đồng.
- **Routing và failover**: node writer thay đổi, đọc từ reader, pool nhận kết nối mới và không phá dữ liệu.

Ví dụ smoke test Java, giả định môi trường CI cung cấp URI cùng credential của **database test**:

~~~java
import org.junit.jupiter.api.Test;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

import java.util.Objects;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class Neo4jCompatibilityIT {
    @Test
    void connectivityAndParameterizedCypherWork() {
        String uri = Objects.requireNonNull(
            System.getenv("TEST_NEO4J_URI"));
        String user = Objects.requireNonNull(
            System.getenv("TEST_NEO4J_USER"));
        String password = Objects.requireNonNull(
            System.getenv("TEST_NEO4J_PASSWORD"));

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(user, password))) {
            driver.verifyConnectivity();

            String probeId = "compat-" + UUID.randomUUID();
            try (Session session = driver.session()) {
                session.executeWrite(tx -> {
                    tx.run(
                        "CREATE (n:CompatProbe {id: $id})",
                        Values.parameters("id", probeId)
                    ).consume();
                    return null;
                });
                String loaded = session.executeRead(tx ->
                    tx.run(
                        "MATCH (n:CompatProbe {id: $id}) " +
                        "RETURN n.id AS id",
                        Values.parameters("id", probeId)
                    ).single().get("id").asString()
                );
                assertEquals(probeId, loaded);
                session.executeWrite(tx -> {
                    tx.run(
                        "MATCH (n:CompatProbe {id: $id}) DELETE n",
                        Values.parameters("id", probeId)
                    ).consume();
                    return null;
                });
            }
        }
    }
}
~~~

Đây là minh họa API cho một nhánh Neo4j Java Driver có **executeRead/executeWrite**. Trước khi sao chép vào project, phải xác nhận API và JDK tương thích với đúng phiên bản driver đang chọn. Test chạy trên database test riêng; nếu ứng dụng có quyền theo database, chỉ dùng tên database đã được cấp phát cho test. Đoạn này kiểm tra được connectivity, parameter binding, transaction và read/write cơ bản, **chưa đủ** để kết luận hỗ trợ cluster routing, unique constraint hoặc causal consistency.

## 11. Quy trình triển khai ma trận trong CI

### 11.1. Tách ba lịch kiểm thử

| Lịch | Khi nào | Phạm vi |
| --- | --- | --- |
| **PR / commit** | Mỗi thay đổi liên quan Java/data access | Build, dependency checks, 1 baseline + 1 candidate chủ đạo, CRUD/feature tests |
| **Nightly / định kỳ** | Sau giờ phát triển hoặc theo lịch | Nhiều tổ hợp version, codec, auth/TLS, topology, concurrency |
| **Release gate** | Trước nâng production | Full targeted matrix, mixed-version rolling upgrade, failover, performance regression, rollback rehearsal |

Không cần mọi PR đều tạo cluster nhiều node cho cả bốn datastore, nhưng **mọi tổ hợp nằm trong phạm vi cam kết của release phải có evidence tương ứng**.

### 11.2. Cấu hình thực nghiệm do CI truyền

Ví dụ một tập đầu vào cho test runner (pseudocode):

~~~yaml
combos:
  - id: M-BASE
    datastore: mongodb
    java: current
    driver: current
    server: current
    topology: replica-set
    test_groups: [connectivity, crud, index, transaction]

  - id: M-UPGRADE
    datastore: mongodb
    java: target
    driver: candidate
    server: target
    topology: replica-set
    test_groups: [connectivity, crud, index, transaction, failover]

  - id: R-UPGRADE
    datastore: redis
    java: target
    driver: candidate
    server: target
    topology: cluster
    test_groups: [connectivity, codec, ttl, nx, routing]

  - id: C-UPGRADE
    datastore: cassandra
    java: target
    driver: candidate
    server: target
    topology: multi-node
    test_groups: [connectivity, cql, paging, lwt, failover]

  - id: N-UPGRADE
    datastore: neo4j
    java: target
    driver: candidate
    server: target
    topology: cluster
    test_groups: [connectivity, cypher, constraint, bookmark, routing]
~~~

**current/target/candidate chỉ là placeholder**, cần thay bằng version và image digest cụ thể trong pipeline thực. CI phải từ chối chạy nếu bộ thông số bắt buộc bị thiếu; test không được âm thầm dùng localhost hoặc một server mặc định không được ghi nhận.

### 11.3. Testcontainers và giới hạn của môi trường container

Với Java, **Testcontainers** phù hợp để tạo MongoDB, Redis, Cassandra hoặc Neo4j ở phiên bản container được chọn cho phần lớn integration tests. Ví dụ nguyên tắc dùng Testcontainers:

~~~java
// Pseudocode: mỗi test target dựng container image đúng version.
String image = System.getenv("COMPAT_SERVER_IMAGE");
assert image != null && !image.isBlank();

// MongoDBContainer mongo = new MongoDBContainer(
//     DockerImageName.parse(image));
// mongo.start();
// String testUri = mongo.getReplicaSetUrl();
// runMongoFeatureTests(testUri);
// mongo.stop();
~~~

Đoạn trên mô tả **quy trình**, chưa phải class test hoàn chỉnh. Container khởi động được không chứng minh tính năng cần hỗ trợ; test phải thực thi operation. Khi cần kiểm thử TLS với CA thực tế, Redis Sentinel/Cluster, Cassandra nhiều DC hay Neo4j multi-node failover, cần môi trường phù hợp với topology thật. Không đánh dấu kiểm thử cluster là PASS chỉ vì test một container độc lập thành công.

Nên có **test groups** theo feature và datastore; mỗi tổ hợp ghi lại những nhóm nào đã chạy và test nào bị skip. Những feature phụ thuộc edition, topology hoặc phiên bản phải có lý do bỏ qua rõ ràng; skip không được tính vào tỷ lệ PASS như một test đã hoàn tất.

### 11.4. Báo cáo evidence đủ để tái hiện

Mỗi lần chạy nên lưu:

~~~text
combo_id: M-UPGRADE
time_utc: <thoi-diem-test>
git_commit: <commit-id>
java_runtime: <java-version-thuc-te>
driver_version: <version-thuc-te>
framework_version: <version-thuc-te>
server_version: <version-tu-server>
container_digest_or_build: <digest-neu-co>
topology: <replica-set-hoac-cluster>
tls_auth_mode: <loai-cau-hinh-khong-co-bi-mat>
test_groups: <danh-sach>
pass: <so-luong>
fail: <so-luong>
skipped: <so-luong>
vendor_support: <SUPPORTED-UNSUPPORTED-UNKNOWN>
decision: <APPROVED-CONDITIONAL-REJECTED>
~~~

Không lưu credential, connection string chứa mật khẩu, token hoặc nội dung dữ liệu nhạy cảm vào report. Với lỗi compatibility, đính kèm exception type, mã lỗi, stack trace đã kiểm tra, node/driver version và bước tái hiện. Lưu lại phiên bản runtime thực vì dependency manager có thể resolve phiên bản khác với ý định ban đầu.

## 12. Kiểm thử rolling upgrade và đường đi nâng cấp

Khi nâng cả driver lẫn server, thứ tự thay đổi rất quan trọng. Giả sử:

~~~text
Trạng thái A: Driver cũ  -> Server cũ (đang chạy)
Trạng thái B: Driver mới -> Server cũ (nếu được hỗ trợ)
Trạng thái C: Driver mới -> Server mới (đích)
~~~

Nếu quy trình thực tế nâng server trước, cần thử đường **Driver cũ -> Server mới** và giai đoạn **các node server khác phiên bản** khi được hỗ trợ. Không tự giả định B hoặc đường server-first hợp lệ; hãy kiểm tra tài liệu nhà cung cấp và giới hạn rollback.

Quy trình an toàn:

1. **Chốt bản hiện tại:** ghi đúng Java, driver, server, feature flags, các cấu hình ảnh hưởng consistency/serialization và metrics baseline.
2. **Tìm dải hỗ trợ chồng lấp:** chọn thứ tự nâng sao cho mọi trạng thái trung gian nằm trong dải tương thích đã kiểm tra.
3. **Kiểm tra dữ liệu qua phiên bản:** ghi bằng client cũ, đọc bằng client mới và ngược lại trong phạm vi rollout hỗn hợp; kiểm tra codec, index và format.
4. **Thử cluster hỗn hợp:** nơi nhà cung cấp cho phép, thay từng node, thử đọc/ghi/truy vấn quan trọng và failover. Quan sát driver reconnect, routing và latency.
5. **Bật tính năng mới theo giai đoạn:** chỉ sau khi tất cả thành phần đã ở phiên bản tương thích và kế hoạch rollback được xác nhận.
6. **Giám sát sau triển khai:** error rate, p95/p99, timeout, slow queries, server logs, replication lag, connection pool và tính đúng của dữ liệu.

**Rollback ứng dụng không đồng nghĩa rollback dữ liệu.** Nếu đã đổi schema, tạo dữ liệu theo format mới hoặc nâng một feature-compatibility setting không thể hạ ngay, driver cũ có thể không đọc được dữ liệu mới dù phiên bản được cài lại. Ma trận cần bao gồm **khả năng đọc dữ liệu cả hai chiều và giới hạn của rollback**.

## 13. Khi test lỗi: phân loại trước khi xử lý

| Triệu chứng | Có thể do | Bằng chứng tiếp theo |
| --- | --- | --- |
| Build qua nhưng runtime NoSuchMethodError | Dependency hoặc BOM lệch | Dependency tree, bytecode/linkage, runtime classpath |
| TCP mở nhưng handshake thất bại | Protocol/TLS/auth không phù hợp | Driver/server logs đã làm sạch, negotiated protocol |
| CRUD chạy, transaction thất bại | Feature chưa hỗ trợ hoặc topology không đúng | Server capability, replica set/cluster, error code |
| Chỉ node mới bị lỗi | Mixed-version routing hoặc feature settings | Node-by-node versions, routing table, request trace |
| Đọc dữ liệu sai dù không exception | Codec/serializer/schema thay đổi | Golden fixtures, cross-version round trip |
| LWT/conditional write hoạt động khác kỳ vọng | Mức consistency/transaction hoặc test logic | Kết quả applied, trạng thái cuối, conflict test |
| p99 tăng sau nâng driver | Pool defaults, retry, network, codec, server plan | Metrics từng tầng, workload so sánh |
| Lỗi chỉ khi failover | Driver discovery, retry/idempotency, topology | Fault timeline, transaction outcomes, replay |

Không tự động đánh dấu **UNSUPPORTED** chỉ vì một bài test bị lỗi do CI hết RAM hoặc không tải được container. Đồng thời không đổi test để bỏ qua lỗi nghiệp vụ khi driver mới trả exception khác; cần chuẩn hóa cách xử lý lỗi và xác minh bất biến thực tế.

### Đặt câu hỏi đúng khi driver mới hành xử khác

Khi gặp khác biệt, cần tìm hiểu:

- Đó là thay đổi **API compile-time**, **runtime/ABI**, **protocol**, **default configuration**, hay **semantics của dữ liệu**?
- Cấu hình cũ có đang dựa vào một tính năng đã deprecated hoặc hành vi không được bảo đảm?
- Có thể áp dụng một compatibility setting được nhà cung cấp hỗ trợ, hay phải đổi logic ứng dụng?
- Tác động chỉ trên một thao tác phụ hay trên invariant quan trọng như uniqueness, durability, thứ tự sự kiện, read-after-write?
- Liệu có thể rollback mà vẫn đọc được dữ liệu đã ghi trong phiên bản mới?

## 14. Bài thực hành: lập ma trận trước khi nâng cấp ứng dụng NoSQL

Giả sử ứng dụng Java đang dùng MongoDB cho đơn hàng, Redis cho cache sản phẩm, Cassandra cho lịch sử hoạt động và Neo4j cho quan hệ gợi ý. Nhóm muốn nâng **JDK**, cập nhật các **Java drivers** và nâng **database servers** trong hai đợt triển khai.

### Nhiệm vụ 1 — Ghi inventory chính xác

Lập bảng cho từng datastore: JDK hiện tại, framework/BOM, driver+patch, dependency transitives quan trọng, server+patch, protocol, TLS/auth, topology và nhóm tính năng đang dùng. Đối chiếu dải hỗ trợ chính thức. Không được điền SUPPORTED bằng suy đoán từ số phiên bản.

### Nhiệm vụ 2 — Lập ma trận rủi ro

Tối thiểu chọn các tổ hợp **baseline**, **driver mới + server cũ**, **driver mới + server đích**, và **driver cũ + server mới** nếu trình tự rollout dự kiến có trạng thái đó. Với MongoDB thêm trường hợp replica set đang nâng từng node; với Redis cluster thêm routing và key-slot; Cassandra thêm LWT trong cụm nhiều node; Neo4j thêm bookmark và read/write routing.

### Nhiệm vụ 3 — Thiết kế phép thử theo feature

Cho MongoDB: CRUD, unique index, conditional update, transaction trong topology phù hợp, BSON round trip. Cho Redis: string/binary codec, TTL, SET NX, pipeline, failover. Cho Cassandra: prepared statement, paging, CQL types, LWT, read/write consistency. Cho Neo4j: Cypher parameter, uniqueness constraint, transaction, traversal và causal read nếu dùng.

### Nhiệm vụ 4 — Gây lỗi có kiểm soát

Thử từ chối TLS certificate không hợp lệ, user thiếu quyền, server node restart, timeout, mất phản hồi sau commit và failover. Mỗi test phải kiểm tra loại lỗi, thời gian phục hồi, trạng thái dữ liệu cuối và tính idempotency, không chỉ quan sát ứng dụng không crash.

### Nhiệm vụ 5 — Đọc dữ liệu qua phiên bản

Tạo golden fixtures đại diện: document BSON với UUID/decimal/date, JSON/binary Redis value, CQL UDT/collections và Neo4j properties. Ghi bằng phiên bản cũ và đọc bằng phiên bản mới, sau đó thử chiều ngược lại trong các trạng thái rollout cần hỗ trợ. Nếu định dạng thay đổi, lập kế hoạch migration và rollback có thể kiểm chứng.

### Nhiệm vụ 6 — Chốt quyết định phát hành

Đưa cho mỗi combo một trạng thái **vendor support**, **test result**, **release decision** và link bằng chứng. Không phê duyệt release nếu invariant nghiệp vụ sai, tổ hợp trung gian bắt buộc chưa được hỗ trợ/kiểm chứng, hoặc đường rollback chưa giải quyết được tình trạng dữ liệu mới.

### Tiêu chí chấp nhận

| Nhóm | Điều kiện đạt |
| --- | --- |
| Inventory | Version, dependency tree, topology và config quan trọng được ghi đủ |
| Support | Nguồn chính thức được đối chiếu cho mọi combo trong phạm vi cam kết |
| Test | Từng combo có bằng chứng kết nối, CRUD và các feature ứng dụng cần dùng |
| Security | Auth/TLS thành công, certificate sai và quyền không đủ bị từ chối đúng |
| Data | Cross-version serialization đúng hoặc có migration được thử |
| Recovery | Retry/failover không làm mất hoặc nhân đôi hiệu ứng ngoài hợp đồng |
| Rollout | Các trạng thái trung gian có trong ma trận, rollback được đánh giá |
| Report | PASS/FAIL/BLOCKED/NOT_RUN phân biệt rõ và có bằng chứng truy vết |

## 15. Sai lầm thường gặp

**Chỉ dùng ping để xác nhận tương thích:** ping không bao phủ transaction, CQL paging, Redis RESP3, Neo4j routing hoặc serialization của ứng dụng.

**Chỉ nhìn số major version:** có thể bỏ qua các ràng buộc JDK, transitive dependencies, TLS, auth mechanism, feature flags, server edition và patch-specific behavior.

**Coi test pass là hỗ trợ chính thức:** test chỉ chứng minh phạm vi đã chạy. Cần giữ hai trường riêng cho tuyên bố hỗ trợ và kết quả thực nghiệm.

**Chỉ thử trạng thái cuối:** rolling upgrade còn có driver cũ/server mới, driver mới/server cũ, cluster hỗn hợp và dữ liệu được ghi trong thời gian chuyển tiếp.

**Đưa mọi tổ hợp vào mỗi PR:** chạy quá nhiều test nặng làm thời gian phản hồi dài và flaky. Chọn phân tầng CI theo rủi ro nhưng ghi rõ những gì chưa chạy.

**Dùng mock thay server thật:** mock không mô phỏng chính xác handshake, protocol negotiation, query planner, replication, transaction hay failover.

**Thử container một node rồi công bố đã thử HA:** yêu cầu phục hồi chỉ có ý nghĩa khi môi trường có topology và fault model tương ứng.

**Bỏ qua thay đổi serialization:** cùng mã API Java có thể đọc sai dữ liệu cũ khi đổi serializer, BSON codec, kiểu CQL hoặc mapping Cypher.

**Đánh dấu skip là pass:** một feature không có trên server hoặc một test bị BLOCKED phải được thể hiện đúng trạng thái.

**Không kiểm tra điều kiện rollback:** phiên bản ứng dụng cũ có thể không hiểu dữ liệu hoặc feature mới dù có thể cài lại binary cũ.

## 16. Câu hỏi tự kiểm tra

1. Vì sao cần ghi đồng thời **Java runtime, framework/BOM, driver và server version** thay vì chỉ một cặp client/server?
2. Một tổ hợp **ping thành công nhưng INSERT transaction thất bại** có được đánh dấu tương thích hoàn toàn không? Cần kiểm chứng gì?
3. Sự khác nhau giữa **SUPPORTED**, **PASS**, **APPROVED** và **NOT_RUN** trong bảng ma trận là gì?
4. Trong lúc nâng server theo rolling upgrade, những trạng thái trung gian nào có thể xuất hiện và vì sao phải test?
5. Vì sao thay thư viện Redis serializer có thể làm hỏng dữ liệu cache dù Redis server không thay đổi?
6. Trường hợp Cassandra Java Driver chạy được query SELECT nhưng lỗi khi dùng LWT có thể liên quan đến những yếu tố nào?
7. Test Neo4j **verifyConnectivity()** có chứng minh được bookmark/causal read và routing sau failover không?
8. Khi MongoDB transaction hoạt động trên replica set nhưng không hoạt động trên một server standalone trong test, phải xem xét điều kiện môi trường nào?
9. Làm thế nào phân biệt **NoSuchMethodError** do dependency mismatch với lỗi protocol negotiation ở server?
10. Nếu combo đích đã PASS nhưng dữ liệu ghi bằng phiên bản mới không thể đọc bởi binary cũ, rủi ro vận hành nào còn tồn tại?

## 17. Kết luận áp dụng

Ma trận tương thích hữu ích khi mỗi tổ hợp mô tả rõ **JDK, framework, thư viện phụ thuộc, driver, protocol, server, topology, tính năng và bằng chứng kiểm thử**. Kiểm thử cần đi từ khả năng kết nối đến kết quả nghiệp vụ và khả năng phục hồi, trong khi thông tin hỗ trợ chính thức và quyết định phát hành được giữ độc lập với kết quả chạy test.

Đối với ứng dụng Java sử dụng MongoDB, Redis, Cassandra và Neo4j, hãy bắt đầu từ cấu hình đang chạy, kiểm tra tổ hợp mục tiêu và mọi trạng thái trung gian của quá trình nâng cấp, rồi thử bằng dữ liệu và workload đại diện. Một bản nâng cấp chỉ thực sự có thể tin cậy khi **không làm sai dữ liệu, vẫn hoạt động trong topology thực tế và có đường phục hồi/rollback đã được kiểm chứng**.
