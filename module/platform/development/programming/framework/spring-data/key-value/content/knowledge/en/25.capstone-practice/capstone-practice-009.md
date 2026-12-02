# Đánh giá giới hạn giải pháp và lập phương án chuyển sang kho bền vững

Spring Data KeyValue với Map adapter là cách tốt để học mô hình keyspace, entity, `KeyValueTemplate`, repository và query engine. Nhưng Map trong JVM chỉ giữ dữ liệu trong bộ nhớ của tiến trình. Khi tiến trình dừng hoặc khởi động lại, dữ liệu có thể mất; nhiều instance ứng dụng cũng không tự chia sẻ cùng một Map. Vì vậy, trước khi dùng giải pháp này cho dữ liệu cần tồn tại lâu dài, cần đánh giá yêu cầu nghiệp vụ và lập kế hoạch chuyển sang một kho lưu trữ bền vững.

Bài capstone này đặt bạn vào vai trò thiết kế một hệ thống quản lý session. Phiên bản hiện tại lưu `Session` bằng Spring Data KeyValue và Map adapter. Hệ thống sắp triển khai nhiều instance, cần khôi phục dữ liệu sau restart, kiểm soát thời hạn session và hỗ trợ vận hành. Nhiệm vụ là đánh giá giới hạn của thiết kế hiện tại, chọn backend đích theo yêu cầu, thiết kế đường chuyển đổi dữ liệu, rồi xác định cách kiểm thử và cutover có thể kiểm soát.

## 1. Bối cảnh capstone

Ứng dụng có entity session:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String customerId;
    private String state;
    private Instant createdAt;
    private Instant expiresAt;

    protected Session() {
    }

    public Session(
            String id,
            String customerId,
            String state,
            Instant createdAt,
            Instant expiresAt) {
        this.id = id;
        this.customerId = customerId;
        this.state = state;
        this.createdAt = createdAt;
        this.expiresAt = expiresAt;
    }

    public String getId() { return id; }
    public String getCustomerId() { return customerId; }
    public String getState() { return state; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getExpiresAt() { return expiresAt; }
}
```

Repository hiện tại:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface SessionRepository extends KeyValueRepository<Session, String> {
}
```

Giả định phiên bản đầu được chạy trên một JVM và dữ liệu được lưu trong Map adapter. Ứng dụng cần chuyển sang môi trường có các đặc điểm sau:

- Có ít nhất hai instance service chạy đồng thời.
- Session cần tồn tại qua lần restart hoặc deploy.
- Session hết hạn cần được xử lý theo chính sách rõ ràng.
- Các instance phải đọc và cập nhật cùng một trạng thái session.
- Có thể export/import dữ liệu trong một đợt migration có kiểm soát.
- Log và metric không được làm lộ session secret.

Đây là giả định của bài tập. Khi áp dụng vào hệ thống thật, hãy thay bằng số liệu và yêu cầu được chủ sản phẩm xác nhận.

## 2. Đánh giá giới hạn của Map adapter

Map adapter giải quyết tốt nhu cầu thực hành hoặc lưu dữ liệu tạm trong một tiến trình. Nó không mặc nhiên đáp ứng các yêu cầu của một kho lưu trữ dùng chung và bền vững.

| Khía cạnh | Map trong JVM | Hệ quả khi triển khai |
|---|---|---|
| Durability | Dữ liệu nằm trong heap của tiến trình | Restart/crash có thể làm mất toàn bộ dữ liệu |
| Chia sẻ nhiều instance | Mỗi JVM có Map riêng | Instance A không tự nhìn thấy thay đổi của B |
| Backup/restore | Không có snapshot bền vững mặc định | Phải export khi tiến trình còn sống hoặc tái tạo dữ liệu từ nguồn khác |
| Replication/failover | Không có replication giữa JVM theo mặc định | Không thể dựa vào Map để chuyển tải khi instance hỏng |
| Concurrency | Map concurrent có thể bảo vệ thao tác Map đơn lẻ | Chuỗi đọc–sửa–ghi entity vẫn có thể lost update |
| Transaction | Không mặc nhiên tham gia transaction manager | Không thể giả định rollback nhiều thao tác |
| TTL/expiry | Thường cần logic ứng dụng tự kiểm tra/xóa | Entry hết hạn có thể vẫn chiếm bộ nhớ nếu không dọn |
| Index/query | Query theo property có thể phải duyệt value | Chi phí tăng theo số lượng entry |
| Observability | Không có metric backend phong phú mặc định | Cần tự đo kích thước, tốc độ và lỗi trong tiến trình |

Một điểm quan trọng: nếu tiến trình đã dừng và Map bị mất, không thể export lại dữ liệu từ Map cũ. Migration cần được thực hiện khi dữ liệu nguồn còn tồn tại, hoặc phải có một nguồn sự thật khác để tái tạo dữ liệu. Không được hứa rằng có thể khôi phục session đã mất chỉ bằng cách chuyển adapter.

## 3. Phân loại dữ liệu trước khi chuyển

Không phải mọi entry trong Map đều cần migration. Hãy phân loại dữ liệu theo vai trò nghiệp vụ:

| Nhóm dữ liệu | Câu hỏi | Hướng xử lý có thể phù hợp |
|---|---|---|
| Cache có thể tái tạo | Có thể tải lại từ database hoặc API nguồn không? | Không migrate; cache lại sau cutover |
| Session đang hoạt động | Mất session có ảnh hưởng trải nghiệm hoặc bảo mật không? | Migrate trong thời gian còn hiệu lực hoặc yêu cầu người dùng đăng nhập lại |
| Dữ liệu nghiệp vụ | Đây có phải nguồn sự thật không? | Chuyển sang kho bền vững có backup và chính sách phục hồi |
| Lock/counter tạm | Có thể tái tạo an toàn không? | Đánh giá riêng atomicity, expiry và semantics sau restart |
| Audit/event | Có yêu cầu lưu giữ và truy vết không? | Dùng kho log/event bền vững; không chỉ giữ trong Map |

Với session, cần quyết định rõ session nào phải giữ qua cutover. Session hết hạn, session đã revoke hoặc session không còn hợp lệ không nên được migrate chỉ vì nó đang tồn tại trong Map.

## 4. Xác định yêu cầu trước khi chọn backend

Chọn backend dựa trên access pattern và yêu cầu vận hành, không chỉ dựa trên việc backend đó cũng có API key-value.

Hãy trả lời các câu hỏi:

1. Dữ liệu có phải tồn tại sau restart/crash không?
2. Mức mất dữ liệu tối đa chấp nhận được là bao nhiêu (RPO)?
3. Thời gian khôi phục tối đa là bao nhiêu (RTO)?
4. Có bao nhiêu instance đọc/ghi cùng keyspace?
5. Có cần TTL/expiry tự động không?
6. Có cần cập nhật nguyên tử, optimistic locking hoặc transaction nhiều key không?
7. Truy vấn chủ yếu theo ID hay theo property/filter/sort?
8. Có cần quan hệ, join, báo cáo hoặc ràng buộc dữ liệu không?
9. Dữ liệu có nhạy cảm, cần mã hóa, phân quyền và audit không?
10. Quy mô entry, kích thước value và tốc độ request dự kiến là bao nhiêu?

Ví dụ yêu cầu cho capstone:

| Thuộc tính | Yêu cầu giả định |
|---|---|
| Số instance | 2–5 instance service |
| Dữ liệu | Session có thời hạn, đọc theo ID |
| Durability | Cần tồn tại qua restart theo cấu hình persistence của backend |
| Chia sẻ dữ liệu | Tất cả instance nhìn cùng một session store |
| Expiry | Session hết hạn không được xác thực; cần dọn dữ liệu theo chính sách |
| Concurrency | Cập nhật/revoke session phải có semantics rõ |
| Query | Chủ yếu theo ID; một số truy vấn theo customer/state để vận hành |
| Khôi phục | Có backup/restore và diễn tập phục hồi |

Các con số trong bảng là đầu vào ví dụ, không phải SLA mặc định của Spring Data KeyValue.

## 5. So sánh các lựa chọn kho bền vững

Một số lựa chọn thường gặp:

| Lựa chọn | Phù hợp khi | Điểm cần đánh giá |
|---|---|---|
| Spring Data Redis | Dữ liệu key-value, truy cập theo key, TTL và latency thấp | Persistence, replication, eviction, transaction semantics, backup và vận hành Redis phải được cấu hình |
| Relational database qua Spring Data JPA/JDBC | Cần transaction, ràng buộc, quan hệ và truy vấn báo cáo | Schema, index, connection pool, migration và chi phí query |
| Document database | Value có cấu trúc document và cần truy vấn theo field | Index, consistency, document size, transaction và schema evolution |
| Backend key-value khác | Cần throughput hoặc phân tán theo đặc tính riêng | Client/adapter, consistency, partitioning, backup và khả năng query |

Redis thường là lựa chọn tự nhiên cho session key-value có TTL, nhưng việc dùng Spring Data Redis không tự đảm bảo durability. Cần cấu hình persistence (ví dụ snapshot hoặc append-only log), replication, backup, eviction và giám sát theo mục tiêu RPO/RTO. Nếu dữ liệu session là nguồn sự thật quan trọng, hãy cân nhắc yêu cầu transaction và khả năng khôi phục trước khi chốt.

Nếu session chỉ là trạng thái tạm có thể tái tạo hoặc người dùng có thể đăng nhập lại, có thể chọn chiến lược khác: lưu token/session metadata tối thiểu trong store bền vững, còn dữ liệu cache có thể tái tạo thì không migrate. Quyết định cần dựa trên tác động nghiệp vụ khi mất session.

## 6. Decision matrix cho capstone

Chấm mỗi backend theo yêu cầu thực tế, chẳng hạn 1 (không phù hợp) đến 5 (phù hợp tốt). Không cộng điểm trước khi xác định tiêu chí bắt buộc; một backend không đáp ứng durability hoặc atomicity bắt buộc có thể bị loại dù điểm tổng cao.

| Tiêu chí | Trọng số ví dụ | Map | Redis được cấu hình persistence | Relational DB |
|---|---:|---:|---:|---:|
| Dữ liệu qua restart | Bắt buộc | 1 | 4 | 5 |
| Chia sẻ nhiều instance | Bắt buộc | 1 | 5 | 5 |
| TTL cho session | Cao | 2 | 5 | 2 |
| Transaction/ràng buộc | Theo use case | 1 | 2–3 | 5 |
| Truy vấn theo key | Cao | 4 | 5 | 4 |
| Truy vấn quan hệ/báo cáo | Thấp với session | 1 | 2 | 5 |
| Độ đơn giản vận hành hiện tại | Cao | 5 | 3 | 3 |

Điểm chỉ để minh họa cách thảo luận; cần thay bằng đánh giá của nhóm vận hành và backend thực tế. Trong capstone này, giả sử nhóm chọn Redis vì truy cập chủ yếu theo key, cần TTL và nhiều instance chia sẻ trạng thái. Quyết định này chỉ hợp lệ khi persistence, replication, backup, eviction policy và restore procedure được cấu hình, kiểm thử và giám sát.

Nếu session cần transaction nhiều bản ghi, báo cáo quan hệ hoặc ràng buộc mạnh, relational database có thể phù hợp hơn. Không có backend nào là lựa chọn tốt nhất cho mọi access pattern.

## 7. Kiến trúc đích và ranh giới abstraction

Service không nên phụ thuộc trực tiếp vào Map adapter hoặc Redis client. Tạo một port theo nghiệp vụ để có thể thay implementation mà không sửa use case:

```java
import java.time.Instant;
import java.util.Optional;

public interface SessionStore {

    void save(Session session);

    Optional<Session> findById(String sessionId);

    boolean revoke(String sessionId);

    void deleteExpired(Instant now);
}
```

Service phụ thuộc vào port:

```java
import java.time.Instant;
import java.util.Optional;

public class SessionService {

    private final SessionStore sessions;

    public SessionService(SessionStore sessions) {
        this.sessions = sessions;
    }

    public Optional<Session> getActiveSession(String id, Instant now) {
        return sessions.findById(id)
            .filter(session -> session.getExpiresAt().isAfter(now))
            .filter(session -> "ACTIVE".equals(session.getState()));
    }
}
```

Implementation hiện tại có thể là `MapSessionStore`; implementation đích có thể là `RedisSessionStore`. Cả hai cùng thực hiện `SessionStore`, nhưng không cần dùng chung entity persistence nếu metadata khác nhau. Ví dụ, Spring Data KeyValue dùng `@KeySpace`, trong khi Spring Data Redis thường dùng mapping Redis như `@RedisHash`. Có thể giữ domain model chung và tạo persistence model/converter riêng cho từng adapter.

```mermaid
flowchart LR
    A["SessionService"] --> P["SessionStore port"]
    P --> M["MapSessionStore"]
    P --> R["RedisSessionStore"]
    M --> K["Spring Data KeyValue / Map adapter"]
    R --> D["Spring Data Redis / Redis"]
    K --> V["Heap của JVM"]
    D --> S["Redis persistence và replication đã cấu hình"]
```

Ở thời điểm cutover, chỉ một implementation được chọn làm writer chính. Không để cả Map và Redis cùng nhận ghi ngoài kế hoạch migration.

## 8. Thiết kế model và semantics hết hạn

Trước migration, xác định cách biểu diễn thời hạn session:

- `createdAt`: thời điểm tạo session.
- `expiresAt`: thời điểm session hết hiệu lực.
- `state`: ACTIVE, REVOKED hoặc trạng thái nghiệp vụ đã định nghĩa.
- `id`: ID duy nhất của session.
- `customerId`: liên kết tới người dùng; không tự giả định đây là foreign key nếu store không có quan hệ.

Ứng dụng phải kiểm tra `expiresAt` khi xác thực session, ngay cả khi backend hỗ trợ TTL. TTL giúp dọn dữ liệu vật lý; nó không thay thế kiểm tra thời hạn nghiệp vụ. Nếu backend xóa key hơi trễ, session đã hết hạn vẫn phải bị từ chối.

Khi chuyển từ Map sang Redis, cần xác định TTL theo thời gian còn lại:

```text
remainingTtl = expiresAt - migrationTime

Nếu remainingTtl <= 0:
    không migrate session
Ngược lại:
    ghi session với TTL = remainingTtl
```

Không đặt lại TTL đầy đủ từ thời điểm migration nếu session đã tồn tại trước đó; làm vậy sẽ kéo dài thời hạn session ngoài ý muốn.

## 9. Chuẩn bị dữ liệu nguồn trước migration

Vì Map chỉ sống trong tiến trình, migration phải được chạy khi ứng dụng cũ còn hoạt động và dữ liệu nguồn chưa mất. Trước khi export:

1. Xác định instance nào đang giữ Map có dữ liệu cần chuyển.
2. Nếu có nhiều instance Map độc lập, thu thập dữ liệu từ tất cả instance và phát hiện ID trùng hoặc trạng thái xung đột.
3. Xác định thời điểm ngừng ghi hoặc cơ chế ghi nhận thay đổi trong lúc export.
4. Kiểm tra dung lượng heap và giới hạn thời gian export.
5. Xác định trường nào cần mask hoặc loại khỏi file trung gian.
6. Bảo vệ file export như dữ liệu production: mã hóa, phân quyền, thời hạn lưu và xóa an toàn sau migration.
7. Ghi lại số lượng entry theo keyspace và số session còn hiệu lực.

Nếu dữ liệu chỉ nằm trong một JVM, export có thể đọc từ adapter đang chạy. Nếu dữ liệu đã mất sau restart, phải dùng nguồn sự thật khác để tái tạo; không thể phục hồi từ Map trống.

## 10. Export dữ liệu theo lô

Với Spring Data KeyValue, có thể dùng repository/template để đọc entity hoặc dùng `KeyValueAdapter.entries(keyspace)` khi cần cả key và value. `CloseableIterator` phải được đóng sau khi dùng.

Ví dụ ý tưởng export theo iterator:

```java
import java.util.Map;

import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.util.CloseableIterator;

try (CloseableIterator<Map.Entry<Object, Object>> entries =
        adapter.entries("sessions")) {

    while (entries.hasNext()) {
        Map.Entry<Object, Object> entry = entries.next();
        Object key = entry.getKey();
        Object value = entry.getValue();

        // Validate, transform và ghi vào export sink theo lô.
        exportSink.write(key, value);
    }
}
```

Đây là pseudocode ở ranh giới export; `adapter` và `exportSink` được cung cấp bởi migration job. Không ghi raw session secret vào log. Nếu file export chứa session credential, phải bảo vệ file bằng cơ chế bảo mật tương đương hoặc cao hơn store nguồn.

Với tập dữ liệu lớn, không gom tất cả entry vào một `List` nếu có thể ghi theo batch. Lưu metadata của export như timestamp, keyspace, số record, schema version và checksum; không lưu secret trong manifest.

## 11. Transform và import idempotent

Migration nên có thể chạy lại an toàn trên cùng batch. Mỗi record cần được chuyển đổi theo quy tắc rõ ràng:

1. Kiểm tra ID không rỗng và định dạng hợp lệ.
2. Xác nhận `createdAt` và `expiresAt` có thể parse.
3. Bỏ qua hoặc đánh dấu session đã hết hạn.
4. Chuẩn hóa state theo schema đích.
5. Không kéo dài TTL.
6. Kiểm tra record trùng ID và xử lý theo quy tắc conflict đã định.
7. Ghi bằng upsert/conditional write phù hợp với backend đích.
8. Lưu kết quả batch để có thể retry mà không nhân đôi side effect.

Ví dụ quy tắc xử lý:

| Điều kiện | Hành động |
|---|---|
| ID hợp lệ, còn hạn, chưa có ở đích | Import |
| ID hợp lệ, đã hết hạn | Skip và đếm riêng |
| ID đã có ở đích, checksum giống | Đánh dấu đã import |
| ID đã có ở đích, value khác | Đưa vào conflict report, không ghi đè mù |
| Thiếu field bắt buộc | Quarantine record để điều tra |
| Backend đích lỗi tạm thời | Retry có giới hạn và backoff |

Không dùng `save` mù nếu semantics của adapter đích có thể ghi đè dữ liệu mới hơn. Migration job cần biết record nào là nguồn có thẩm quyền và version/timestamp nào được phép ghi.

## 12. Kiểm chứng dữ liệu sau import

Đừng chỉ so sánh tổng số record. Cần xác minh nhiều lớp:

- Tổng số record export, import, skip expired, quarantine và conflict.
- Số lượng theo keyspace/state hoặc nhóm nghiệp vụ.
- ID có mặt ở đích và không bị trùng.
- Checksum trên các field nghiệp vụ đã chuẩn hóa.
- `createdAt`, `expiresAt` và TTL còn lại.
- Đọc lại qua API/repository đích, không chỉ đọc raw backend.
- Kiểm tra revoke, expiry và cập nhật đồng thời trên store mới.

Một báo cáo đối soát có thể như sau:

| Chỉ số | Số lượng |
|---|---:|
| Exported | 12.500 |
| Imported | 12.120 |
| Skipped expired | 300 |
| Quarantined | 20 |
| Conflicts | 60 |
| Reconciled total | 12.500 |

Số liệu chỉ minh họa. Tổng nhóm phải đối soát được với tổng export; conflict/quarantine cần được giải quyết hoặc được chủ nghiệp vụ chấp nhận trước cutover.

## 13. Chọn chiến lược đồng bộ trong thời gian chuyển

Có ba chiến lược phổ biến:

| Chiến lược | Cách làm | Ưu điểm | Rủi ro |
|---|---|---|---|
| Stop-the-world | Ngừng ghi, export, import, verify rồi bật store mới | Dễ đối soát, tránh dual-write | Có downtime |
| Dual-write có kiểm soát | Ghi vào nguồn và đích trong giai đoạn chuyển | Có thể giảm downtime | Partial failure, thứ tự ghi, retry và divergence |
| Shadow read | Writer vẫn ở nguồn; đọc song song đích để so sánh | Kiểm tra đích trước cutover | Tăng tải, cần lọc log và không để shadow result tác động response |

Với Map trong một JVM và session store có thể chấp nhận một khoảng bảo trì ngắn, stop-the-world thường dễ kiểm soát nhất. Nếu yêu cầu downtime thấp, cần thiết kế change log hoặc dual-write có idempotency, version và reconciliation; không chỉ thêm một lệnh ghi thứ hai vào service rồi coi migration đã an toàn.

Map độc lập trên nhiều instance là một vấn đề đặc biệt: nếu mỗi instance có state riêng, cần thu thập và hợp nhất dữ liệu từ mọi instance trước khi tắt chúng. Nếu cùng một ID có state khác nhau, phải có quy tắc chọn phiên bản đúng hoặc yêu cầu người dùng tạo session mới.

## 14. Kế hoạch cutover

Một kế hoạch cutover có thể chia thành các bước:

1. **Freeze thay đổi:** khóa deploy và thông báo thời điểm maintenance.
2. **Quiesce writes:** ngừng tạo/cập nhật/revoke session mới ở nguồn hoặc chuyển request sang chế độ maintenance.
3. **Final export:** export phần dữ liệu cuối cùng từ tất cả Map instance có liên quan.
4. **Import:** transform và import theo batch vào backend đích.
5. **Reconcile:** so sánh counts, ID, checksum, state và TTL.
6. **Smoke test:** tạo, đọc, revoke, expiry và restart backend/service trong môi trường cutover.
7. **Switch writer/reader:** cấu hình service dùng implementation đích; tránh hai store cùng là nguồn sự thật.
8. **Observe:** theo dõi error rate, latency, connection, eviction, memory, persistence và số session không tìm thấy.
9. **Close migration:** lưu biên bản, metrics và kết quả đối soát; xóa file export theo retention policy.

```mermaid
flowchart TD
    A["Đánh giá yêu cầu và chọn backend"] --> B["Chuẩn bị adapter đích và contract tests"]
    B --> C["Freeze/Quiesce ghi ở Map"]
    C --> D["Export từ mọi nguồn Map còn sống"]
    D --> E["Transform và import idempotent"]
    E --> F["Đối soát count, ID, checksum, TTL"]
    F --> G{"Tất cả tiêu chí pass?"}
    G -- "Không" --> H["Quarantine / sửa dữ liệu / rollback"]
    H --> E
    G -- "Có" --> I["Switch traffic sang store mới"]
    I --> J["Theo dõi và xác nhận ổn định"]
```

Không switch traffic khi còn conflict chưa được phân loại hoặc khi backend đích chưa đáp ứng persistence/restore requirement đã thống nhất.

## 15. Kế hoạch rollback

Rollback phải được thiết kế trước cutover, không đợi sự cố mới quyết định:

- Giữ artifact và cấu hình phiên bản cũ.
- Giữ export snapshot an toàn trong thời gian rollback window.
- Xác định khi nào được phép quay lại Map; nếu store mới đã nhận write, dữ liệu mới cần được xử lý trước khi rollback.
- Nếu Map chỉ là ephemeral, rollback về Map có thể làm mất các thay đổi phát sinh sau cutover. Có thể cần export ngược hoặc buộc người dùng tạo session mới.
- Đặt ngưỡng rollback: lỗi đọc/ghi, latency, tỷ lệ session invalid, lỗi persistence hoặc restore.
- Diễn tập rollback trên môi trường staging với dữ liệu đại diện.

Không coi việc đổi config về Map là rollback đầy đủ nếu dữ liệu mới đã chỉ tồn tại trong backend đích. Rollback phải tính đến chiều dữ liệu và tính nhất quán, không chỉ chiều code.

## 16. Kiểm thử trước và sau cutover

### Contract tests

- Insert, find, update, delete theo keyspace và ID.
- Duplicate ID theo semantics được chọn.
- Criteria query, count, exists, sort và range đang dùng.
- Mapping, converter, type metadata và entity kế thừa.
- Expiry và revoke session.
- CloseableIterator/Stream và resource lifecycle nếu adapter hỗ trợ scan.

### Integration và operational tests

- Nhiều instance cùng đọc và cập nhật một session.
- Restart service và backend, xác minh dữ liệu còn theo yêu cầu.
- Backup/restore rehearsal.
- Backend unavailable, timeout và retry.
- Connection pool exhaustion hoặc network interruption.
- TTL, eviction và memory pressure.
- Load test theo số session và throughput dự kiến.
- Kiểm tra log không chứa session secret.

### Migration tests

- Batch import chạy lại không nhân đôi hoặc ghi đè dữ liệu mới.
- Session hết hạn được skip đúng.
- Conflict và malformed record được quarantine.
- Checksum và record count đối soát được.
- Cutover và rollback được rehearsal.

## 17. Kế hoạch triển khai theo giai đoạn

| Giai đoạn | Công việc | Đầu ra |
|---|---|---|
| 1. Discovery | Đo keyspace, record count, access pattern, NFR và dữ liệu nhạy cảm | Baseline và requirement matrix |
| 2. Backend decision | So sánh Redis/JPA/document store theo tiêu chí bắt buộc | ADR có lý do chọn và trade-off |
| 3. Abstraction | Tách `SessionStore` port khỏi service | Service không phụ thuộc Map API |
| 4. Target adapter | Cài RedisSessionStore hoặc implementation đã chọn | Adapter đích và cấu hình vận hành |
| 5. Contract tests | Chạy cùng test trên adapter cũ/đích | Báo cáo tương thích |
| 6. Migration rehearsal | Export/import/verify trên bản sao dữ liệu | Kết quả đối soát và thời gian thực hiện |
| 7. Cutover | Freeze, final export, import và chuyển traffic | Store mới là nguồn ghi chính |
| 8. Stabilization | Theo dõi, backup, restore test và xử lý lỗi | Biên bản ổn định và đóng migration |

Mỗi giai đoạn cần owner, thời gian, điều kiện bắt đầu/kết thúc và cách rollback. Không gộp backend decision, code refactor và production cutover thành một thao tác không có điểm kiểm soát.

## 18. Tiêu chí nghiệm thu capstone

Capstone được xem là có phương án đủ rõ khi người review có thể trả lời “có” cho các câu hỏi sau:

- Đã phân loại dữ liệu cần migrate và dữ liệu có thể tái tạo.
- Đã nêu rõ giới hạn Map về restart, multi-instance, backup, transaction và concurrency.
- Đã có yêu cầu RPO/RTO và chính sách expiry cụ thể.
- Backend đích được chọn theo access pattern và tiêu chí bắt buộc.
- Persistence, replication, backup, eviction và restore của backend đích được cấu hình/kiểm thử phù hợp.
- Service phụ thuộc abstraction theo nghiệp vụ thay vì trực tiếp phụ thuộc adapter cũ.
- Có contract test dùng chung cho adapter cũ và adapter mới.
- Có export/import, idempotency, conflict handling và reconciliation.
- Có cutover plan và rollback plan tính cả chiều dữ liệu.
- Có migration rehearsal và operational monitoring.
- Log, export artifact và secret được bảo vệ.
- Không tuyên bố dữ liệu Map đã mất có thể khôi phục nếu không có nguồn sự thật khác.

## 19. Bài tập thực hành

Hãy hoàn thiện các đầu ra sau cho hệ thống session trong bối cảnh capstone:

1. Viết bảng yêu cầu chức năng và phi chức năng, trong đó có RPO, RTO, TTL, throughput và số instance.
2. Liệt kê ít nhất năm giới hạn của Map adapter ảnh hưởng trực tiếp tới yêu cầu.
3. So sánh tối thiểu hai backend bền vững và giải thích lựa chọn.
4. Vẽ kiến trúc hiện tại và kiến trúc đích, thể hiện repository/adapter/service boundary.
5. Định nghĩa format export, schema version và checksum; không đưa secret vào log/manifest.
6. Viết migration pseudocode có skip expired, idempotent import và quarantine conflict.
7. Viết contract tests cho CRUD, keyspace, mapping và query.
8. Viết integration test cho restart, nhiều instance và expiry.
9. Lập cutover checklist cùng ngưỡng rollback.
10. Viết ADR ghi rõ trade-off, giả định và rủi ro còn lại.

### Mẫu ADR rút gọn

```text
Decision: Chuyển Session store từ Map KeyValue sang <backend đích>

Context:
- Map chỉ tồn tại trong vòng đời JVM.
- Ứng dụng cần chia sẻ session giữa nhiều instance.
- Session cần chính sách expiry và backup/restore.

Decision drivers:
- Durability / RPO / RTO
- Read/write pattern và latency
- TTL và atomic update
- Backup, restore, replication và vận hành
- Chi phí và năng lực đội ngũ

Chosen option:
- <backend, adapter, persistence configuration>

Rejected options:
- <lựa chọn> — <lý do>

Migration:
- Freeze, export, transform, import, reconcile, cutover

Rollback:
- <điều kiện, hướng dữ liệu, ngưỡng kích hoạt>

Risks and follow-ups:
- <rủi ro còn lại và owner>
```

## 20. Những sai lầm cần tránh

**Chỉ đổi dependency và giữ nguyên giả định về Map.** Backend mới có semantics khác về query, serialization, concurrency và transaction.

**Cho rằng chọn Redis là tự có durability.** Persistence, replication, backup và restore phải được cấu hình, kiểm thử và giám sát.

**Migrate mọi entry mà không xét expiry.** Session hết hạn hoặc revoked không nên trở lại trạng thái hoạt động.

**Export sau khi Map đã mất.** Dữ liệu trong heap không thể phục hồi chỉ bằng migration job.

**Dual-write mà không xử lý partial failure.** Một store có thể ghi thành công trong khi store kia thất bại.

**Chỉ so sánh tổng số record.** Count bằng nhau không chứng minh ID, value, state và TTL đúng.

**Rollback chỉ bằng cách đổi cấu hình.** Dữ liệu mới có thể chỉ tồn tại ở backend đích.

**Dùng mock thay cho backend integration.** Mock không kiểm tra persistence, serialization, failover hoặc transaction thật.

## 21. Checklist cuối cùng

- [ ] Phạm vi và loại dữ liệu cần giữ đã được xác định.
- [ ] Giới hạn của Map adapter đã được ghi nhận.
- [ ] RPO/RTO và chính sách session expiry đã được thống nhất.
- [ ] Backend đích đã được chọn theo decision matrix và ADR.
- [ ] Persistence, backup, replication, eviction và restore đã được kiểm thử.
- [ ] Service đã phụ thuộc `SessionStore` abstraction.
- [ ] Adapter contract tests pass trên nguồn và đích.
- [ ] Export/import hỗ trợ batch, idempotency và conflict handling.
- [ ] Dữ liệu được đối soát theo count, ID, checksum, state và TTL.
- [ ] Cutover và rollback đã được rehearsal.
- [ ] Multi-instance, restart, concurrency và expiry đã được integration test.
- [ ] Monitoring, alerting và runbook đã sẵn sàng.
- [ ] Export file và log không làm lộ session secret.

Đánh giá giới hạn giải pháp và lập phương án chuyển sang kho bền vững là bài toán kiến trúc, dữ liệu và vận hành cùng lúc. Map adapter phù hợp để thực hành và lưu dữ liệu tạm trong một JVM; khi yêu cầu chuyển sang durability, nhiều instance và khôi phục sau sự cố, cần chọn backend theo yêu cầu đã xác nhận, giữ service độc lập với adapter, rồi migration bằng quy trình có đối soát, cutover và rollback rõ ràng.
