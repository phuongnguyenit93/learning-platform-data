# Ràng buộc triển khai tại chỗ, dịch vụ được quản lý và khả năng di chuyển

Việc chọn MongoDB, Redis, Cassandra hay Neo4j mới trả lời một phần câu hỏi “lưu dữ liệu như thế nào?”. Với ứng dụng Java trong môi trường thực tế, nhóm còn phải quyết định **cơ sở dữ liệu chạy ở đâu, ai chịu trách nhiệm vận hành, giới hạn dịch vụ là gì và liệu có thể di chuyển về sau**. Cùng một mô hình document hoặc graph có thể dẫn tới hai phương án triển khai rất khác nhau về mạng, bảo mật, độ sẵn sàng, chi phí và quyền kiểm soát.

Bài học này thuộc chủ đề **Lựa chọn kho dữ liệu** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Phạm vi tập trung vào các ứng dụng Java truy cập document, key-value, wide-column và graph thông qua MongoDB, Redis, Apache Cassandra và Neo4j; từ đó đưa ra quyết định triển khai có thể kiểm chứng, duy trì tính nhất quán và chuẩn bị đường di chuyển dữ liệu.

Sau bài học, bạn có thể:

- Phân biệt **tự vận hành tại chỗ**, **tự vận hành trên hạ tầng đám mây** và **dịch vụ cơ sở dữ liệu được quản lý**.
- Đánh giá các ràng buộc về vị trí dữ liệu, mạng, bảo mật, SLA/SLO, RPO/RTO, phiên bản, mở rộng và tổng chi phí sở hữu.
- Nhận diện các mức **khả năng di chuyển** của Java API, mô hình dữ liệu, câu truy vấn và quy trình vận hành.
- Lập kế hoạch di chuyển phù hợp cho MongoDB, Redis, Cassandra hoặc Neo4j mà không giả định tương thích giao thức là tương đương chức năng.
- Thiết kế ranh giới truy cập trong Java để giảm chi phí thay đổi hạ tầng, đồng thời hiểu những phần vẫn phải thiết kế lại khi đổi hệ quản trị.

## 1. Ba cách triển khai không đồng nghĩa với ba mô hình dữ liệu

| Phương án | Cơ sở dữ liệu chạy ở đâu? | Ai thường chịu trách nhiệm vận hành engine? | Ví dụ |
| --- | --- | --- | --- |
| **Tự vận hành tại chỗ (on-premises)** | Máy chủ/cluster tại trung tâm dữ liệu hoặc địa điểm do tổ chức kiểm soát | Nhóm nội bộ hoặc đơn vị được thuê vận hành | MongoDB replica set trên máy chủ nội bộ; cụm Cassandra trong trung tâm dữ liệu |
| **Tự vận hành trên cloud (self-managed cloud)** | Máy ảo, container hoặc Kubernetes trên hạ tầng cloud | Nhóm triển khai vẫn tự cấu hình, nâng cấp, sao lưu, phục hồi và giám sát engine | Redis chạy trên VM cloud; Neo4j trên cluster do nhóm quản lý |
| **Dịch vụ được quản lý (managed database/DBaaS)** | Hạ tầng của nhà cung cấp theo gói, vùng và mô hình dịch vụ cụ thể | Nhà cung cấp đảm nhiệm một phần đáng kể việc cấp phát, vận hành, thay thế node, vá lỗi hoặc sao lưu theo hợp đồng | MongoDB Atlas, Neo4j Aura; các dịch vụ Redis/Cassandra được quản lý có mức hỗ trợ khác nhau |

**On-premises nói về vị trí và quyền kiểm soát hạ tầng; managed nói về phân chia trách nhiệm.** Có thể thuê đơn vị vận hành hệ tại chỗ, và cũng có thể tự vận hành toàn bộ database trên cloud. Vì thế không nên dùng “on-prem” như từ đồng nghĩa của “self-managed”, hoặc xem cứ chạy trên cloud là đã có DBaaS.

Ví dụ một ứng dụng Spring Boot dùng MongoDB Java Driver hoặc Spring Data MongoDB có thể kết nối tới MongoDB tự vận hành và MongoDB Atlas mà vẫn dùng mô hình document. Tuy nhiên, chuyển địa chỉ kết nối chỉ là một bước: nhóm còn phải kiểm tra cơ chế xác thực, kết nối TLS, mạng riêng, phiên bản, chức năng sử dụng, cấu hình nhân bản, chỉ mục và dữ liệu tồn tại.

## 2. Phân chia trách nhiệm: không được “ủy thác” cả ứng dụng cho nhà cung cấp

Một dịch vụ managed thường giảm việc vận hành trực tiếp, nhưng trách nhiệm bảo vệ và sử dụng dữ liệu vẫn được chia sẻ.

| Công việc | Tự vận hành | Dịch vụ managed: điều cần xác nhận |
| --- | --- | --- |
| Máy chủ, đĩa, hệ điều hành, thay node lỗi | Nhóm vận hành quản lý | Nhà cung cấp thường quản lý, nhưng phạm vi phụ thuộc gói và hợp đồng |
| Cài đặt, vá lỗi, nâng cấp phiên bản engine | Nhóm tự lập lịch, thử nghiệm và triển khai | Có thể tự động hoặc theo cửa sổ bảo trì; vẫn phải kiểm tra tương thích ứng dụng |
| Replication, failover, mở rộng node | Nhóm thiết kế và giám sát | Có thể được tự động hóa; cần biết giới hạn, vùng đặt bản sao, khả năng scale và tác động khi failover |
| Backup và phục hồi | Nhóm thiết kế lịch, retention và diễn tập restore | Dịch vụ có thể tạo backup; khách hàng vẫn phải chọn chính sách và **thử khôi phục** |
| Phân quyền người dùng cơ sở dữ liệu | Nhóm ứng dụng và vận hành | Khách hàng vẫn quản lý quyền truy cập, secret và phạm vi tài khoản |
| Mô hình dữ liệu, khóa, chỉ mục, truy vấn | Nhóm phát triển | Hầu như vẫn do nhóm phát triển chịu trách nhiệm |
| SLO của ứng dụng, timeout, retry và idempotency | Nhóm phát triển/vận hành | Vẫn do ứng dụng kiểm soát, kể cả khi có SLA của nhà cung cấp |
| Kiểm toán, lưu giữ/xóa dữ liệu, tuân thủ | Tổ chức sở hữu dữ liệu | Phải đối chiếu cơ chế hỗ trợ với nghĩa vụ của tổ chức và hợp đồng |

**SLA** là cam kết dịch vụ của nhà cung cấp theo điều khoản cụ thể; **SLO** là mục tiêu vận hành mà nhóm đặt cho hệ thống của mình. SLA cao không tự động làm API Java có cùng độ sẵn sàng: API còn phụ thuộc DNS, đường truyền, pool kết nối, ứng dụng, cách retry và những hệ thống khác.

~~~mermaid
flowchart TB
    A["Ứng dụng Java"] --> B["Driver / Spring Data"]
    B --> C["Mạng, DNS, TLS, xác thực"]
    C --> D["Cụm database"]
    D --> E["Dữ liệu, chỉ mục, bản sao, backup"]
    U["Nhóm phát triển và vận hành"] -.->|"thiết kế dữ liệu, mã, secret, SLO, kiểm thử"| A
    U -.->|"đánh giá kết nối và quyền"| C
    P["Nhà cung cấp managed (nếu có)"] -.->|"vận hành theo phạm vi dịch vụ"| D
    U -.->|"quyết định lưu giữ và xác nhận restore"| E
~~~

Ngay cả khi nhà cung cấp thay node bị lỗi, ứng dụng vẫn cần **timeout có giới hạn**, quản lý pool, xử lý exception, kiểm soát số lần retry và khả năng chịu failover. Với thao tác ghi, mất phản hồi không đồng nghĩa dữ liệu chưa được ghi; retry cần gắn với cơ chế idempotency thích hợp.

## 3. Những ràng buộc phải kiểm tra trước khi so sánh giá

### 3.1. Vị trí dữ liệu, pháp lý và quyền kiểm soát

Cần xác định dữ liệu gốc, bản sao, backup và log được lưu hoặc xử lý ở **vùng địa lý nào**; ai có quyền truy cập hỗ trợ kỹ thuật; khi chấm dứt hợp đồng có thể xuất và xóa dữ liệu như thế nào. Yêu cầu về cư trú dữ liệu hay ngành nghề có thể loại một phương án ngay từ đầu, dù chi phí và độ trễ của phương án đó hấp dẫn.

Ví dụ: nếu tổ chức yêu cầu toàn bộ dữ liệu nghiệp vụ và bản sao phục hồi ở một trung tâm dữ liệu đã phê duyệt, một DBaaS không có lựa chọn vùng tương ứng sẽ không đáp ứng yêu cầu. Không thể giải quyết ràng buộc này bằng cách đặt server Java ở đúng vùng nhưng để database hoặc backup ở vùng khác.

Đừng mặc định “managed” hoặc “on-prem” tự động tuân thủ một bộ quy định. Cần kiểm tra yêu cầu cụ thể, sơ đồ dòng dữ liệu, hợp đồng xử lý dữ liệu, khả năng kiểm toán và phương án hủy dữ liệu.

### 3.2. Kết nối mạng và độ trễ

- **On-prem:** xem xét mạng nội bộ, phân đoạn mạng, tường lửa, định tuyến, DNS và khả năng kết nối tới site dự phòng.
- **Managed:** kiểm tra vùng triển khai, kết nối riêng (nếu được hỗ trợ), allowlist, TLS, chứng chỉ, DNS và độ trễ qua mạng giữa ứng dụng và database.
- **Hybrid:** nếu ứng dụng tại chỗ gọi DBaaS từ xa, đường truyền chuyên dụng hoặc VPN có thể tăng độ ổn định nhưng không xóa được giới hạn vật lý của độ trễ và băng thông.

Giả sử một request Java thực hiện 25 lượt gọi database **tuần tự**, mỗi lượt mất thêm 8 ms do vị trí mạng. Chỉ phần chờ bổ sung đã khoảng **25 × 8 = 200 ms**, chưa tính thời gian thực thi truy vấn. Vì vậy cần đo số round-trip, gộp truy vấn hợp lý và đặt ứng dụng gần dữ liệu phù hợp với yêu cầu.

### 3.3. Bảo mật và nhận dạng

Kiểm tra cả xác thực ứng dụng với database lẫn kiểm soát ở tầng mạng:

- Hỗ trợ TLS, quản lý chứng chỉ và xoay vòng credential hoặc token.
- Cơ chế phân quyền cho người dùng/role/service account và khả năng tích hợp định danh của tổ chức.
- Mã hóa khi lưu trữ, quản lý khóa (bao gồm khả năng dùng khóa do khách hàng quản lý nếu cần).
- Tùy chọn private endpoint, network policy và audit log; giới hạn theo từng gói managed.
- Truy cập của nhân sự vận hành, quy trình hỗ trợ và khả năng thu hồi quyền.

Đừng đưa secret, URI chứa password hoặc khóa vào Git và log. Dùng secret manager hoặc cơ chế cung cấp bí mật được kiểm soát trong môi trường triển khai.

### 3.4. Độ sẵn sàng và phục hồi

Trước khi chọn kiến trúc, cần định nghĩa:

| Khái niệm | Câu hỏi cần trả lời |
| --- | --- |
| **RPO (Recovery Point Objective)** | Tối đa chấp nhận mất bao nhiêu dữ liệu khi có sự cố? |
| **RTO (Recovery Time Objective)** | Tối đa chấp nhận mất bao lâu để khôi phục dịch vụ? |
| **Availability SLO** | Tỷ lệ request phục vụ thành công theo khoảng thời gian nào? |
| **Durability** | Khi engine xác nhận ghi thành công, dữ liệu được bảo vệ đến mức nào trước mất node/site? |
| **Failover behavior** | Client cần xử lý gì khi primary/leader hoặc điểm định tuyến thay đổi? |

Ví dụ, yêu cầu **RPO ≤ 5 phút** và **RTO ≤ 30 phút** là mục tiêu giả định của một hệ thống, **không phải bảo đảm mặc định** của MongoDB, Redis, Cassandra, Neo4j hay một gói managed bất kỳ. Phải kiểm tra sơ đồ replication, cơ chế backup/PITR, thời gian khôi phục thực tế và thử nghiệm lỗi.

### 3.5. Giới hạn tính năng, quyền điều chỉnh và phiên bản

Một dịch vụ managed có thể giới hạn loại chỉ mục, extension/plugin, lệnh quản trị, truy vấn, chức năng transaction, backup, thời gian thực thi, số kết nối, khả năng tùy chỉnh engine hoặc phiên bản. Các giới hạn thay đổi theo nhà cung cấp, gói và thời điểm.

Đặc biệt, **cung cấp cùng API hay cùng giao thức chưa chứng minh tính tương đương chức năng**. Một dịch vụ được quảng bá “tương thích MongoDB”, “Redis-compatible” hoặc “CQL-compatible” cần được kiểm chứng trên tập lệnh, phiên bản, semantics và tải mà ứng dụng thực sự sử dụng.

## 4. Những điểm phải đối chiếu ở từng hệ NoSQL

| Engine/mô hình | Tự vận hành: công việc thường đáng chú ý | Khi dùng managed hoặc dịch vụ tương thích: câu hỏi quan trọng |
| --- | --- | --- |
| **MongoDB / document** | Chọn topology replica set/sharding, quản lý index, backup, nâng cấp, dung lượng và write/read concern | Có hỗ trợ đủ aggregation, index, transaction, change streams, read/write concern và phiên bản driver hiện tại không? Quy trình restore/cutover ra sao? |
| **Redis / key-value** | Chọn persistence RDB/AOF theo nhu cầu, replication/failover, TTL, bộ nhớ/eviction, cluster và bảo vệ key | Có hỗ trợ đúng lệnh, cấu trúc dữ liệu, scripting, pipelining, Pub/Sub, cluster mode, persistence và chính sách eviction đang dùng không? |
| **Cassandra / wide-column** | Thiết kế token/partition, replication giữa vùng, compaction/repair, capacity, backup, schema và mức consistency | Mức hỗ trợ CQL, consistency level, LWT, TTL, partition/batch, hạn chế DDL và khả năng quản lý hiệu năng khác tự vận hành thế nào? |
| **Neo4j / graph** | Quản trị database, index/constraint, dung lượng graph, backup, transaction, clustering theo edition | Hỗ trợ Bolt/Cypher, procedure/extension, index, transaction, database/role, backup/export và quy mô traversal theo gói nào? |

Đối với MongoDB, **MongoDB Atlas** là một lựa chọn managed thuộc hệ sinh thái MongoDB; một dịch vụ khác chỉ triển khai “MongoDB-compatible API” cần đánh giá riêng. Với Redis, các dịch vụ được quản lý có thể khác nhau về tập lệnh và chế độ cluster. Cassandra tự vận hành và dịch vụ cung cấp CQL có thể cùng dùng một phần driver nhưng khác quyền vận hành và semantics. Neo4j tự vận hành và Neo4j Aura đều gắn với hệ Neo4j, nhưng quyền cài plugin, thao tác admin và tính năng theo gói phải kiểm tra trước; không thể coi mọi dịch vụ graph có Cypher là thay thế tương đương.

### Tính nhất quán và giao dịch cần kiểm tra như hợp đồng dữ liệu

Ví dụ, ứng dụng mong muốn sau khi ghi sẽ đọc lại được thông tin ngay. Yêu cầu đó phải được mô tả thành **hành vi nhất quán mong đợi**, sau đó kiểm tra read/write concern hoặc consistency level, đường đọc và đường ghi, vùng triển khai, cache và chính sách retry. Không nên tin rằng đổi endpoint sang managed là giữ nguyên hành vi quan sát được.

Cũng cần phân biệt transaction nhiều document của MongoDB, thao tác đơn lẻ/MULTI-EXEC trong Redis, khả năng ghi có điều kiện của Cassandra và transaction graph của Neo4j. Cùng từ “transaction” không có nghĩa là cùng mức atomicity, rollback hay phạm vi khi di chuyển qua các engine.

## 5. Khả năng di chuyển có nhiều cấp độ

“Có thể di chuyển” phải chỉ rõ **từ hệ nào, sang hệ nào và giữ được điều gì**. Đổi địa chỉ server, đổi nhà cung cấp dùng cùng engine và đổi sang mô hình dữ liệu khác là ba mức công việc khác nhau.

| Chiều khả năng di chuyển | Thế nào là đạt? | Vấn đề có thể bị bỏ sót |
| --- | --- | --- |
| **Kết nối/client** | Driver hiện tại kết nối và xác thực được ở đích | URI, DNS/SRV, TLS, truststore, token, pool, timeout, API/phiên bản server |
| **Câu truy vấn/lệnh** | Những lệnh thực tế chạy với kết quả tương đương | Index, giới hạn lệnh, loại dữ liệu, phiên bản Cypher/CQL, aggregation, cursor |
| **Ngữ nghĩa dữ liệu** | Kết quả đọc/ghi giữ các bảo đảm nghiệp vụ | TTL, thứ tự, atomicity, consistency, giá trị null, precision thời gian, uniqueness |
| **Schema/mô hình** | Dữ liệu được ánh xạ đủ và các access pattern vẫn hiệu quả | Partition key, relationship, document embedding, key design, hot key/partition |
| **Dữ liệu lịch sử** | Export/transfer/import có thể kiểm chứng và khôi phục | Dữ liệu nhiều TB, định dạng backup riêng, downtime, xóa và tái tạo chỉ mục |
| **Vận hành** | Giám sát, backup, IAM, DR và quy trình sự cố hoạt động | Metrics/alert khác nhau, quyền admin bị hạn chế, SLA, mức hỗ trợ |
| **Thương mại/hợp đồng** | Có quyền, thời gian và chi phí để rời nền tảng | Egress fee, retention, hợp đồng, công cụ xuất dữ liệu, lịch chấm dứt dịch vụ |

**Khả năng di chuyển ở mức driver không bảo đảm khả năng di chuyển ở mức dữ liệu hoặc nghiệp vụ.** Chẳng hạn, hai đích đều nhận một tập lệnh Redis cơ bản, nhưng nếu khác semantics của TTL, eviction hoặc multi-key operation thì session/cache vẫn có thể hoạt động khác.

### Ba kịch bản có độ khó khác nhau

1. **Giữ nguyên engine, chuyển vị trí:** MongoDB tự vận hành chuyển sang dịch vụ MongoDB được quản lý phù hợp phiên bản. Thường giữ được phần lớn mô hình document và API Java, nhưng vẫn cần chuyển dữ liệu, tạo index, cấu hình mạng/bảo mật và kiểm thử behavior.
2. **Giữ một phần giao thức, đổi triển khai:** Cassandra tự vận hành chuyển sang dịch vụ cung cấp CQL tương thích. Có thể tái sử dụng truy vấn và Java driver ở một phạm vi, nhưng phải kiểm tra DDL, consistency, LWT, throughput và thiết kế partition.
3. **Đổi engine hoặc mô hình:** Redis session store chuyển sang MongoDB, hoặc Neo4j graph chuyển sang document store. Phải thiết kế lại representation, truy vấn và semantics; thay dependency Java không đủ.

## 6. Thiết kế ứng dụng Java để dễ đổi môi trường

### 6.1. Tách cấu hình môi trường khỏi mã

Với MongoDB Java Driver, Java có thể dùng cùng cách khởi tạo client cho hai môi trường, miễn là đích hỗ trợ đúng driver và các tính năng đang dùng:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.bson.Document;

String uri = System.getenv("MONGODB_URI");
if (uri == null || uri.isBlank()) {
    throw new IllegalStateException("Thiếu cấu hình MONGODB_URI");
}

try (MongoClient client = MongoClients.create(uri)) {
    client.getDatabase("admin").runCommand(new Document("ping", 1));
    System.out.println("MongoDB sẵn sàng nhận kết nối");
}
~~~

Ở môi trường local, URI có thể trỏ tới server nội bộ; trong môi trường managed, URI do nhà cung cấp cấp có thể sử dụng cơ chế TLS/DNS hoặc thông tin xác thực khác. **Không hard-code URI thật có mật khẩu**, và không in connection string chứa secret ra log.

Đoạn mã kiểm tra khả năng kết nối và phản hồi lệnh **ping**, **chưa chứng minh** CRUD, index, transaction hoặc khả năng phục hồi hoạt động tương đương. Trong dịch vụ chạy lâu, thường tạo **một MongoClient dùng chung cho vòng đời ứng dụng**, đóng khi ứng dụng dừng; không mở/đóng client trên mọi HTTP request.

Tương tự, cấu hình endpoint và cơ chế xác thực của **Lettuce/Jedis**, **CqlSession** và **Neo4j Driver** cần đi qua cấu hình môi trường. Những thông số như local datacenter của Cassandra, cluster topology của Redis hoặc routing URI của Neo4j có thể yêu cầu thay cấu hình theo kiểu triển khai; không nên giả định mọi hệ chỉ cần thay host.

### 6.2. Đặt hợp đồng nghiệp vụ ở ranh giới truy cập

Ví dụ ứng dụng Java lưu session với thời gian sống bắt buộc. Interface nên mô tả nghiệp vụ trước, thay vì lộ lệnh GET/SET của Redis ra mọi service:

~~~java
import java.time.Duration;
import java.util.Optional;

public interface SessionStore {
    void save(String sessionId, String userId, Duration ttl);
    Optional<String> findUserId(String sessionId);
    void delete(String sessionId);
}
~~~

Một adapter đơn giản dùng Spring Data Redis:

~~~java
import java.time.Duration;
import java.util.Optional;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisSessionStore implements SessionStore {
    private final StringRedisTemplate redis;

    public RedisSessionStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public void save(String sessionId, String userId, Duration ttl) {
        if (ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("TTL phải dương");
        }
        redis.opsForValue().set("session:" + sessionId, userId, ttl);
    }

    @Override
    public Optional<String> findUserId(String sessionId) {
        return Optional.ofNullable(
            redis.opsForValue().get("session:" + sessionId)
        );
    }

    @Override
    public void delete(String sessionId) {
        redis.delete("session:" + sessionId);
    }
}
~~~

Lợi ích là service nghiệp vụ không phụ thuộc trực tiếp vào **RedisTemplate**; có thể thay adapter khi chuyển triển khai hoặc backend. Tuy nhiên **interface không tự tạo ra tính tương đương**. Nếu thay Redis bằng MongoDB, TTL index của MongoDB thường dọn document theo cơ chế nền, không bảo đảm xóa chính xác vào thời điểm hết hạn. Để giữ ngữ nghĩa “session đã hết hạn thì không được truy cập”, adapter mới phải **kiểm tra expiresAt khi đọc**, đồng thời thiết kế index và việc dọn dữ liệu phù hợp. Cũng cần giải quyết tính nguyên tử, race condition và tính duy nhất theo yêu cầu nghiệp vụ.

Đây là giới hạn quan trọng: interface giúp giới hạn phạm vi sửa mã Java, còn **ngữ nghĩa dữ liệu và kế hoạch chuyển dữ liệu vẫn là công việc riêng**.

### 6.3. Không hạ mọi khả năng xuống “mẫu số chung” một cách máy móc

Nếu bài toán cần traversal nhiều hop, có thể chọn Neo4j và dùng Cypher rõ ràng trong adapter; nếu cần đọc chuỗi sự kiện theo device/time, có thể chọn partition và clustering phù hợp trong Cassandra. Cố ép toàn bộ query thành API CRUD chung có thể làm mất lợi thế của engine.

Một cách thực tế là tách các hợp đồng nghiệp vụ ổn định như **SessionStore**, **CustomerProfileStore** hoặc **RelationshipQueryService**, cô lập truy vấn đặc thù trong adapter, đồng thời viết **integration test** cho behavior quan trọng thay vì chỉ kiểm tra tên hàm.

## 7. Đánh giá chi phí và năng lực vận hành

Giá hạ tầng là một phần của tổng chi phí sở hữu (**TCO**). Tính ít nhất các nhóm sau:

| Nhóm chi phí | Tự vận hành | Managed |
| --- | --- | --- |
| CPU, RAM, disk, IOPS, mạng | Máy chủ hoặc VM, disk, thiết bị mạng và dung lượng dự phòng | Đơn giá instance/tier, storage, throughput và kết nối theo gói |
| Nhân sự vận hành | Cài đặt, on-call, security patch, nâng cấp, sửa lỗi, capacity | Ít việc hệ thống hơn nhưng vẫn cần DBA/engine knowledge, quản lý cấu hình, truy vấn và sự cố |
| Backup và DR | Storage backup, truyền bản sao, công cụ và công diễn tập | Giá backup/retention/restore, cross-region nếu có; vẫn phải diễn tập |
| Độ sẵn sàng | Mua dung lượng dự phòng, nhiều node/site, hệ thống quan sát | Giá tier HA/replica/multi-region, giới hạn SLA và chi phí chuyển vùng |
| Di chuyển/rời dịch vụ | Công chuyển dữ liệu, đổi hệ thống, thử nghiệm | Có thêm khả năng phát sinh phí xuất dữ liệu/egress hoặc công cụ đặc thù |

Không nên so “một VM nhỏ” với “dịch vụ managed có ba bản sao và backup” rồi kết luận phương án đầu rẻ hơn. Hai phương án phải được đưa về **cùng tải, vùng dữ liệu, mục tiêu RPO/RTO, mức bảo mật và năng lực vận hành** trước khi tính chi phí.

Giá và hạn mức thay đổi theo nhà cung cấp và gói. Khi chọn dịch vụ thật, lập bảng chi phí theo workload đo được: peak connections, request/s, kích thước tài liệu/key/graph, mức tăng dữ liệu, IOPS, backup retention và traffic xuyên vùng.

## 8. Lộ trình di chuyển an toàn giữa môi trường

Di chuyển cần xem xét **ứng dụng Java + dữ liệu + hành vi nghiệp vụ + vận hành**. Một quy trình thực tế:

1. **Kiểm kê điểm phụ thuộc.** Ghi lại phiên bản engine/driver, command/Cypher/CQL đang dùng, index, constraint, trigger/procedure, TTL, transaction, consistency, tính năng cluster, giới hạn kết nối và các job định kỳ.
2. **Xác định bất biến nghiệp vụ.** Ví dụ id phải duy nhất, tiền tệ không bị làm tròn, session hết hạn không dùng lại được, không mất thứ tự sự kiện theo partition, không trả dữ liệu đã bị thu hồi.
3. **Kiểm tra đích trên workload thật.** Thử query và ghi ở môi trường kiểm thử, chạy integration test cho dữ liệu thường và dữ liệu biên, đo độ trễ p95/p99, throughput và tải lớn.
4. **Thiết kế chuyển dữ liệu ban đầu.** Chọn backup/restore, export/import, snapshot hoặc công cụ migration phù hợp; xác định cách chuyển schema, index, TTL và relationship.
5. **Bù thay đổi trong khi di chuyển.** Với hệ đang ghi liên tục, xác định một nguồn dữ liệu chuẩn; cân nhắc CDC hoặc cơ chế đồng bộ thay đổi mà engine hỗ trợ. Dual-write trực tiếp có thể bị ghi một bên thành công, một bên thất bại; cần quản lý idempotency, thứ tự và đối soát.
6. **Đối soát và diễn tập.** Kiểm đếm theo partition/collection, kiểm tra khóa và dữ liệu mẫu, so sánh kết quả truy vấn nghiệp vụ, transaction/TTL, quyền truy cập, restore và cả trường hợp mất mạng.
7. **Cutover có điểm quay lui.** Chọn cửa sổ hoặc cơ chế chuyển tuyến, hạn chế ghi khi cần, xác nhận độ trễ đồng bộ bằng 0 hoặc trong mức chấp nhận, đổi endpoint một cách kiểm soát và giám sát lỗi/độ trễ.
8. **Xác minh và kết thúc.** Theo dõi SLO sau chuyển đổi, bảo vệ đường rollback khi còn khả thi, xử lý backup cũ/secret cũ và hủy tài nguyên theo chính sách lưu giữ.

~~~mermaid
flowchart TD
    A["Kiểm kê phụ thuộc và yêu cầu"] --> B["Kiểm thử parity và tải trên đích"]
    B --> C["Snapshot / export dữ liệu"]
    C --> D["Bù thay đổi và đối soát"]
    D --> E{"Đủ dữ liệu, đúng semantics, đạt SLO?"}
    E -- "Chưa" --> B
    E -- "Đạt" --> F["Cutover và quan sát"]
    F --> G{"Sự cố trong thời hạn rollback?"}
    G -- "Có" --> H["Thực hiện kế hoạch rollback đã diễn tập"]
    G -- "Không" --> I["Xác minh hoàn tất, dọn tài nguyên"]
~~~

Rollback **không luôn là đổi ngược URI**. Nếu hệ mới đã nhận các thao tác ghi mà hệ cũ chưa có, quay về hệ cũ cần đồng bộ ngược hoặc chấp nhận mất dữ liệu theo RPO đã duyệt. Vì vậy phải xác định khả năng quay lui và thời điểm không thể rollback an toàn **trước** cutover.

### Ví dụ: di chuyển MongoDB tự vận hành sang MongoDB managed

Giả sử một ứng dụng Java Spring Boot hiện lưu **orders** trong MongoDB replica set tự vận hành và nhóm muốn chuyển sang dịch vụ MongoDB managed. Bảng kiểm cụ thể:

| Lĩnh vực | Điều kiện cần xác nhận |
| --- | --- |
| **Compatibility** | Phiên bản driver/engine, aggregation, index, transaction, change streams và read/write concern đang dùng hoạt động theo yêu cầu |
| **Data** | Toàn bộ collection, document, ObjectId, index, validation rule và metadata cần thiết được mang sang; dung lượng phù hợp tier |
| **Networking** | Ứng dụng truy cập được endpoint mới, DNS/TLS/auth đúng; không phát sinh độ trễ ngoài ngân sách |
| **Security** | Secret và role được cấp lại đúng quyền tối thiểu, đường truyền/mã hóa đạt yêu cầu |
| **Consistency** | Tập lệnh ghi/đọc quan trọng giữ ngữ nghĩa; thử failover, timeout, duplicate retry |
| **Recovery** | Backup, retention, restore và RPO/RTO thực tế được kiểm tra |
| **Cutover** | Có phương án chuyển nguồn ghi, đối soát trước/sau và kế hoạch rollback |

Nếu đích không phải MongoDB thực mà là dịch vụ chỉ cung cấp một phần giao thức MongoDB, danh sách compatibility cần được **kiểm thử sâu hơn**, đặc biệt các lệnh và tính năng nâng cao. Không coi một lần **ping** thành công là chứng cứ đủ.

## 9. Cách ra quyết định: ràng buộc cứng trước, tiêu chí mềm sau

**Ràng buộc cứng (hard constraints)** là điều kiện “không đáp ứng thì loại”, ví dụ:

- Dữ liệu và backup phải ở vùng đã được phê duyệt.
- Mạng production cấm truy cập database qua Internet công cộng.
- Yêu cầu một tính năng transaction/extension cụ thể mà gói managed không có.
- Bắt buộc có quy trình xuất dữ liệu và khôi phục độc lập trong thời gian đã xác định.

Chỉ những phương án **đã qua ràng buộc cứng** mới được chấm theo các tiêu chí mềm như tổng chi phí, mức nhẹ vận hành, thời gian triển khai, hiệu năng, tính linh hoạt và mức phụ thuộc nhà cung cấp.

| Tiêu chí cần chấm | Bằng chứng nên có | Ví dụ câu hỏi đánh giá |
| --- | --- | --- |
| Hiệu năng ứng dụng | Benchmark query Java theo dữ liệu đại diện, p95/p99, số round-trip | Ở tải cao điểm, độ trễ từ app tới DB có vượt ngân sách không? |
| Độ tin cậy | Kịch bản failover, restore, thử RPO/RTO, availability SLO | Mất một node hoặc cả một vùng thì ứng dụng đáp ứng thế nào? |
| Tính năng dữ liệu | Test compatibility, truy vấn, consistency, transaction, index | Dịch vụ đích có đúng bảo đảm mà logic nghiệp vụ đang dựa vào không? |
| Vận hành và bảo mật | Phân chia trách nhiệm, quyền admin, audit, patch, DR | Ai trực đêm, ai cấp quyền, ai khôi phục khi dữ liệu hỏng? |
| Chi phí và khả năng rời đi | TCO nhiều kỳ, phí sao lưu/network, phương án export | Tăng dữ liệu gấp 5 lần và chuyển nhà cung cấp cần bao nhiêu công? |

**Ví dụ đối chiếu:** một hệ thống Java chạy trong mạng nội bộ cơ sở sản xuất, có yêu cầu vận hành được khi kết nối Internet bị gián đoạn, cần đọc dữ liệu rất gần thiết bị. Một kho dữ liệu tại chỗ có thể là điều kiện bắt buộc. Ngược lại, dịch vụ thương mại có dữ liệu được phép lưu ở vùng cloud đáp ứng yêu cầu, tải tăng đột biến và nhóm nhỏ không đủ nhân sự trực cluster có thể được lợi từ dịch vụ managed. Đây là hai bối cảnh khác nhau; không có một lựa chọn áp dụng cho mọi hệ thống.

## 10. Các lỗi tư duy dễ dẫn tới quyết định sai

**“Chạy trên cloud nghĩa là không cần DBA.”** Sai. Managed giảm phần việc vận hành engine nhưng vẫn cần thiết kế schema/query/index, giám sát dung lượng, xác định consistency, bảo mật và quản lý phục hồi.

**“Hỗ trợ driver giống nhau nghĩa là chuyển đổi không có rủi ro.”** Sai. Driver chỉ nói về một phần hợp đồng kết nối; tính năng, query, transaction, backup và vận hành có thể khác.

**“Có backup tự động thì chắc chắn đạt RTO.”** Sai. RTO còn phụ thuộc thời gian restore, tải dữ liệu, kích hoạt endpoint mới, cập nhật client và kiểm tra ứng dụng. Backup chỉ có giá trị khi đã kiểm chứng restore.

**“Đặt database ở vùng gần nhất luôn tốt nhất.”** Chưa đủ. Cần xét vị trí dữ liệu, vùng cho phép, replication, HA, phụ thuộc dịch vụ khác và độ trễ end-to-end.

**“Có thể chuyển Redis sang MongoDB chỉ bằng cách thay repository.”** Sai. Dữ liệu từ key-value sang document, TTL, điều kiện cập nhật, thao tác nguyên tử và hành vi hết hạn có thể phải thiết kế lại.

**“Tự vận hành luôn rẻ hơn managed.”** Không thể kết luận khi chưa tính HA, backup, on-call, nâng cấp, an ninh, thời gian downtime và chi phí di chuyển.

## 11. Bài tập áp dụng

**Tình huống 1 — Chọn môi trường.** Một hệ thống Java phục vụ dữ liệu nhạy cảm tại nhà máy, yêu cầu hoạt động liên tục khi mất đường truyền ra ngoài, và chỉ cho phép dữ liệu nằm trong trung tâm dữ liệu tại chỗ. Có nên bắt đầu bằng một DBaaS ở vùng cloud xa không? Những điều kiện nào là ràng buộc cứng?

**Tình huống 2 — Tương thích.** Một service Spring Data MongoDB dùng aggregation và transaction nhiều document. Một nhà cung cấp quảng cáo “MongoDB API compatible”. Nhóm cần kiểm thử gì trước khi chuyển?

**Tình huống 3 — Cassandra.** Ứng dụng Java dùng CQL truy vấn theo partition key. Khi chuyển từ Cassandra tự vận hành sang dịch vụ CQL managed, phần nào có thể giữ và phần nào bắt buộc đánh giá lại?

**Tình huống 4 — Redis.** Ứng dụng lưu session với TTL chính xác về mặt quyền truy cập. Sau khi chuyển session sang MongoDB, dữ liệu hết hạn còn tồn tại trong collection vài phút. Đây có luôn là lỗi? Làm gì để giữ hành vi “session hết hạn không truy cập được”?

**Tình huống 5 — Rollback.** Trong quá trình chuyển Neo4j sang môi trường khác, đã có 10.000 relationship mới ghi ở đích. Nhóm định đổi URI về cụm cũ ngay khi đích gặp lỗi. Kế hoạch còn thiếu gì?

### Gợi ý trả lời

1. Phương án DBaaS xa không đáp ứng các điều kiện cứng nêu trong đề. Cần kho dữ liệu vận hành được tại chỗ hoặc kiến trúc có bảo đảm tương đương và được chấp thuận; xác minh backup, mạng, quyền truy cập và dự phòng nội bộ.
2. Kiểm thử aggregation cụ thể, transaction và độ bảo đảm ghi/đọc, chỉ mục, kiểu dữ liệu, các tùy chọn driver, giới hạn phiên bản, tải, khôi phục và đường cutover. Tên API tương tự chưa đủ.
3. Có thể giữ một phần CQL, driver và mô hình partition **nếu** đích hỗ trợ; cần kiểm tra LWT, consistency, DDL, hiệu năng phân vùng, backup/restore, IAM, topology, quota và hành vi khi failover.
4. TTL index của MongoDB không bảo đảm dọn dữ liệu đúng tức thời. Adapter cần kiểm tra thời điểm hết hạn trong mọi thao tác đọc/ủy quyền; quá trình xóa nền có thể diễn ra sau đó.
5. Cần xác định cách chuyển hoặc phát lại 10.000 relationship mới, thứ tự và idempotency, đối soát dữ liệu, RPO được chấp nhận và thời điểm không thể rollback trực tiếp.

## Kết luận thực hành

Một lựa chọn kho dữ liệu NoSQL tốt cần thỏa **bốn lớp quyết định liên tiếp**: mô hình dữ liệu và access pattern; engine cùng bảo đảm nhất quán/giao dịch; môi trường triển khai và phân chia trách nhiệm; chiến lược di chuyển có thể kiểm chứng. Với Java, hãy tách cấu hình kết nối, tập trung truy vấn đặc thù trong adapter, kiểm thử ngữ nghĩa nghiệp vụ và diễn tập recovery. Chỉ xem một phương án là “có thể di chuyển” khi đã chứng minh được **kết nối, dữ liệu, hành vi, vận hành và đường quay lui** trên chính workload cần phục vụ.
