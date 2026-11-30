# Thời hạn sống (TTL), thời điểm hết hạn và chính sách gia hạn

Một session đăng nhập được phép hoạt động trong 30 phút sau lần sử dụng cuối cùng. Một mã xác thực chỉ có hiệu lực 5 phút kể từ khi phát hành. Một bản ghi cache có thể được bỏ sau 10 phút, còn một tài liệu nghiệp vụ phải được giữ tối thiểu 90 ngày theo quy định. Cả bốn trường hợp đều liên quan đến **thời gian tồn tại của dữ liệu**, nhưng không thể giải quyết bằng một lệnh đặt TTL giống nhau.

Điểm khó nằm ở việc phân biệt: **khi nào dữ liệu hết hiệu lực theo nghiệp vụ**, **khi nào database ngừng trả dữ liệu**, **khi nào dữ liệu được dọn khỏi lưu trữ**, và **một lần truy cập có được gia hạn thời gian sống hay không**. Các mốc này có thể khác nhau, đặc biệt khi dùng Redis, MongoDB, Cassandra và Neo4j.

Bài thuộc chương **Độ bền và vòng đời** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Mục tiêu là thiết kế TTL và cơ chế gia hạn trong ứng dụng Java truy cập document, key-value, wide-column và graph, đồng thời xét đến chỉ mục, nhất quán, giao dịch, phân vùng, tải dọn dữ liệu và xử lý lỗi.

Sau bài học, bạn có thể:

- Phân biệt TTL tương đối, thời điểm hết hạn tuyệt đối, fixed expiration, sliding expiration và hard deadline.
- Hiểu sự khác nhau giữa **hết hiệu lực logic** và **xóa vật lý** trong bốn mô hình NoSQL.
- Cài đặt TTL, đọc thời gian còn lại hoặc gia hạn bằng Redis, MongoDB, Cassandra và Neo4j theo semantics thực tế.
- Tránh các lỗi gia hạn sai khi có cạnh tranh, clock skew, cache eviction hoặc request đến muộn.
- Thiết kế cơ chế kiểm thử, theo dõi và dọn dẹp phù hợp với session, cache, token và dữ liệu có chính sách lưu giữ.

## 1. Những thuật ngữ phải định nghĩa trước

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **TTL (time to live)** | Khoảng thời gian tương đối mà một giá trị được cho phép tồn tại hoặc còn hiệu lực, tùy engine | TTL 600 giây kể từ lúc ghi |
| **expiresAt** | Mốc thời gian tuyệt đối để xác định hết hiệu lực | 2026-11-29T10:30:00Z |
| **issuedAt/createdAt** | Mốc phát hành/tạo, thường dùng để tính thời gian sống tối đa | Token phát hành lúc 10:00 |
| **lastAccessAt** | Lần truy cập hợp lệ gần nhất, nếu chính sách cần thời gian nhàn rỗi | Session được dùng lúc 10:15 |
| **Idle timeout** | Khoảng thời gian tối đa không có hoạt động hợp lệ | Hết hạn sau 30 phút không hoạt động |
| **Absolute lifetime / hard expiry** | Thời điểm hết hạn tối đa không được gia hạn qua | Token không sống quá 12 giờ từ lúc phát hành |
| **Refresh/renewal/touch** | Cập nhật mốc hết hạn khi thỏa điều kiện | Đọc session hợp lệ và gia hạn TTL |
| **Eviction** | Database/cache loại bỏ dữ liệu vì sức ép tài nguyên hoặc chính sách thay thế | Redis có thể đuổi key trước TTL khi cấu hình maxmemory phù hợp |
| **Retention** | Quy định dữ liệu được giữ bao lâu cho nghiệp vụ/kiểm toán/pháp lý | Nhật ký phải được lưu theo chính sách |

TTL thường là một **khoảng thời gian**, còn expiresAt là **một thời điểm**. Nếu hiện tại là 10:00 và TTL là 30 phút thì expiresAt dự kiến là 10:30. Tuy nhiên việc quy đổi phụ thuộc mốc tính thời gian, độ chính xác, độ lệch đồng hồ và semantics của từng engine. Không tự suy rằng tất cả cơ sở dữ liệu sẽ xóa bản ghi chính xác lúc 10:30.

## 2. Hết hiệu lực logic khác với xóa vật lý

Ba sự kiện nên được xem là khác nhau:

1. **Logical expiry:** theo quy tắc nghiệp vụ, dữ liệu không còn được phép sử dụng.
2. **Read visibility:** engine hoặc tầng ứng dụng có còn trả lại dữ liệu cho query thông thường không.
3. **Physical reclamation:** dữ liệu và tài nguyên lưu trữ được xóa/thu hồi thực sự, bao gồm quá trình compaction và bản sao/backup khi áp dụng.

~~~mermaid
flowchart LR
    A["Tạo record lúc 10:00"] --> B["Hết hiệu lực logic lúc 10:30"]
    B --> C["Đường đọc không còn cho sử dụng"]
    C -.->|"Dọn bất đồng bộ / compaction"| D["Thu hồi dữ liệu vật lý"]
    D -.-> E["Backup / replica / archive có vòng đời riêng"]
~~~

**Không được dùng thời điểm xóa vật lý làm điều kiện duy nhất để quyết định session hoặc token còn hợp lệ.** Đường đọc phải thực thi thời điểm hết hiệu lực tại thời điểm sử dụng, kể cả khi một document đã quá hạn vẫn còn nằm trong collection hoặc node graph chưa được job dọn.

| Engine | Cách nhìn thời điểm hết hạn | Cách dọn dữ liệu |
| --- | --- | --- |
| **Redis** | Key có expire không còn được coi là key sống sau deadline theo cơ chế truy cập; có expiration lazy và active | Engine chủ động hoặc khi truy cập loại bỏ key đã hết hạn |
| **MongoDB** | TTL index làm tác vụ xóa document đã quá hạn; document có thể còn đọc được trước khi TTL monitor xóa | Xóa nền theo TTL monitor, không phải lịch xóa chính xác từng giây |
| **Cassandra** | Cell hết TTL không còn là giá trị sống theo semantics đọc; cơ chế tombstone liên quan đến xóa | Dữ liệu/tombstone được thu hồi trong quá trình compaction khi đủ điều kiện |
| **Neo4j** | Không có cơ chế TTL node/relationship tự động phổ quát trong lõi tương đương EXPIRE của Redis | Ứng dụng/job hoặc tiện ích tùy chọn phải dọn dữ liệu; query cần tự lọc expiresAt |

Khả năng khôi phục và giữ dữ liệu trong backup/replication không biến mất chỉ vì TTL đã hết. Với yêu cầu **xóa dữ liệu cá nhân**, **retention pháp lý** hoặc **chứng minh xóa**, cần chính sách riêng cho dữ liệu sống, bản sao, snapshot, backup và audit. TTL đơn thuần không phải bằng chứng xóa hoàn toàn.

## 3. Các chính sách gia hạn phổ biến

| Chính sách | Quy tắc | Ứng dụng điển hình | Rủi ro |
| --- | --- | --- | --- |
| **Fixed TTL** | Hết hạn sau thời lượng cố định tính từ khi tạo/ghi, truy cập không đổi deadline | Mã OTP, token dùng một lần | Gia hạn vô tình làm tăng thời gian có thể bị lợi dụng |
| **Absolute expiry** | Gán expiresAt cụ thể, không tự dời theo truy cập | Hợp đồng tạm, link mời, hạn pháp lý | Dùng đồng hồ/timezone sai |
| **Sliding TTL / idle timeout** | Một hoạt động đủ điều kiện dời deadline đến now + idleDuration | Session tương tác, cache cần làm mới | Hoạt động liên tục có thể giữ session mãi |
| **Sliding + hard maximum** | Deadline mới = min(now + idleDuration, issuedAt + maxLifetime) | Session với thời gian nhàn rỗi và tuổi thọ tối đa | Gia hạn sai có thể vượt hard deadline |
| **Explicit refresh** | Chỉ một lệnh hoặc hành động riêng được phép gia hạn | Refresh token, lease công việc | Cạnh tranh refresh/revoke |
| **No renewal** | Dữ liệu tự hết hiệu lực; chỉ cấp mới bằng ID mới | OTP, khóa chống replay có TTL | Retry không được hồi sinh mã đã dùng |

Ví dụ một session có **idleDuration = 30 phút** và **maxLifetime = 8 giờ**:

~~~text
issuedAt         = 09:00
hardExpiresAt    = 17:00
lastValidAccess  = 09:20
idleExpiresAt    = 09:50
effectiveExpiry  = min(09:50, 17:00) = 09:50

Nếu truy cập hợp lệ lúc 09:45:
  newIdleExpiry  = 10:15
  effectiveExpiry = min(10:15, 17:00) = 10:15

Nếu truy cập hợp lệ lúc 16:50:
  newIdleExpiry  = 17:20
  effectiveExpiry = 17:00, không được vượt hard limit
~~~

Một phiên không hợp lệ khi **now >= effectiveExpiry**. Điều kiện biên này cần thống nhất giữa API, database query và test; không nơi dùng dấu lớn hơn, nơi khác dùng lớn hơn hoặc bằng một cách tùy ý.

### Truy cập nào được tính là gia hạn?

Không phải mọi request HTTP đều là hoạt động có ý nghĩa. Tùy sản phẩm, việc tự động gọi endpoint health, preload ảnh, background polling hoặc retry lỗi có thể **không được** kéo dài session. Hãy ghi rõ:

- Chỉ request đã **xác thực thành công** mới được gia hạn hay cả request không đăng nhập?
- Một yêu cầu chỉ đọc có gia hạn không? Có cần hành động trực tiếp của người dùng?
- Có giới hạn tần suất cập nhật TTL để tránh ghi database trên mọi request không?
- Một phiên đã hết hạn có được gia hạn lại hay phải tạo phiên mới?
- Gia hạn có thể vượt hard expiry, bị rút ngắn bởi revoke hay bị ảnh hưởng bởi logout không?

Đối với session bảo mật, quy tắc thận trọng là **không hồi sinh một phiên đã hết hạn hoặc đã bị thu hồi**, trừ khi có một quy trình xác thực mới được thiết kế riêng.

## 4. Chuẩn hóa thời gian trong Java

Trong domain Java, ưu tiên các kiểu của **java.time**:

| Kiểu | Phù hợp cho | Lưu ý |
| --- | --- | --- |
| **Duration** | TTL/idle timeout tương đối | Không phải timestamp |
| **Instant** | issuedAt, expiresAt và so sánh deadline tuyệt đối | Biểu diễn một mốc thời gian trên timeline UTC |
| **Clock** | Nguồn thời gian của logic nghiệp vụ và test | Có thể dùng Clock.fixed(...) để kiểm thử biên |
| **ZonedDateTime** | Hiển thị lịch theo timezone của người dùng | Không nên dùng giờ địa phương thiếu offset làm key hết hạn |
| **System.nanoTime()** | Đo thời gian đã trôi qua trong cùng tiến trình | Không lưu làm expiresAt xuyên tiến trình/máy |

Mô hình tính hạn có thể là một record thuần Java:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public record SessionDeadline(
    Instant issuedAt,
    Instant expiresAt,
    Instant hardExpiresAt
) {
    public boolean expired(Clock clock) {
        Instant now = Instant.now(clock);
        return !now.isBefore(expiresAt)
            || !now.isBefore(hardExpiresAt);
    }

    public SessionDeadline renew(Clock clock, Duration idleTimeout) {
        Objects.requireNonNull(idleTimeout, "idleTimeout");
        if (idleTimeout.isZero() || idleTimeout.isNegative()) {
            throw new IllegalArgumentException("TTL phải dương");
        }
        Instant now = Instant.now(clock);
        if (!now.isBefore(expiresAt) || !now.isBefore(hardExpiresAt)) {
            throw new IllegalStateException("Session đã hết hạn");
        }
        Instant candidate = now.plus(idleTimeout);
        Instant next = candidate.isBefore(hardExpiresAt)
            ? candidate : hardExpiresAt;
        return new SessionDeadline(issuedAt, next, hardExpiresAt);
    }
}
~~~

Đây là **logic thời gian trong bộ nhớ**: nó không đủ để gia hạn an toàn khi nhiều instance cùng dùng một session. Trong thực tế, phải thực hiện **kiểm tra còn sống và cập nhật deadline dưới cơ chế đồng thời phù hợp ở datastore**, hoặc dùng thao tác nguyên tử/conditional update. Ngoài ra, code thực tế cần xác thực tính hợp lệ ban đầu: issuedAt không ở tương lai bất thường, expiresAt không vượt hardExpiresAt và TTL không gây tràn thời gian.

### Clock skew và độ chính xác

- Chốt **UTC Instant** cho deadline. Nếu API nhận timestamp ISO-8601, bắt buộc offset/time zone hoặc chuẩn hóa thành UTC.
- Đồng hồ của app và server DB có thể lệch; với session quan trọng, quyết định **nguồn thời gian tin cậy** và đo clock skew.
- Một số engine nhận TTL theo **giây nguyên**, một số nhận mốc thời gian theo millisecond. Phải quy định **làm tròn**; không vô tình biến TTL nhỏ hơn một giây thành 0 hoặc thành “không có TTL”.
- Giờ mùa hè và múi giờ hiển thị không được thay đổi một deadline được lưu bằng Instant.
- Đặt giới hạn lớn nhất cho TTL input; không cho người dùng truyền khoảng thời gian âm, quá lớn hoặc gây tràn số.

## 5. Redis: TTL gắn với key và cơ chế gia hạn nguyên tử

Redis hỗ trợ TTL ở mức **key**, có thể đặt thời lượng tương đối hoặc thời điểm tuyệt đối. Những lệnh thường gặp:

| Lệnh / API | Tác dụng | Lưu ý |
| --- | --- | --- |
| **EXPIRE key seconds** | Đặt TTL theo giây kể từ lúc gọi | Mặc định thay deadline hiện có |
| **PEXPIRE key milliseconds** | Đặt TTL theo mili-giây | Kiểm tra độ chính xác và giới hạn kiểu số |
| **EXPIREAT / PEXPIREAT** | Đặt deadline dạng Unix timestamp | Cần truyền đơn vị giây hoặc mili-giây đúng lệnh |
| **TTL / PTTL** | Đọc thời gian còn lại | Giá trị âm có nghĩa đặc biệt, không phải số giây còn lại |
| **PERSIST key** | Xóa thời gian hết hạn đã đặt, biến thành key không expire | Rủi ro với session đáng lẽ phải hết hạn |
| **SET ... EX/PX** | Ghi giá trị và đặt TTL trong một lệnh | Tránh khoảng hở giữa SET và EXPIRE |
| **SET ... KEEPTTL** | Thay giá trị nhưng giữ TTL cũ | Hữu ích khi không muốn ghi mới vô tình gia hạn |
| **GETEX key ...** | Đọc giá trị đồng thời cập nhật deadline nếu key tồn tại, theo lựa chọn lệnh | Thích hợp cho sliding expiration đơn giản |
| **EXPIRE ... NX/XX/GT/LT** | Có điều kiện khi đặt TTL, trên phiên bản Redis hỗ trợ | Điều kiện cần hiểu theo TTL hiện tại, không thay hard lifetime |

Ví dụ trong redis-cli:

~~~text
SET session:s42 "user-42" EX 1800
TTL session:s42
GETEX session:s42 EX 1800
TTL session:s42
~~~

Trong đó **GETEX** thực hiện đọc và đặt lại deadline trong **một lệnh**. Nếu dùng hai lệnh **GET** rồi **EXPIRE**, session có thể bị xóa/revoke giữa hai lần gọi và logic gia hạn có thể không đúng với cạnh tranh. Khi sử dụng cấu trúc dữ liệu phức tạp hoặc chính sách hard limit, cần logic nguyên tử nhiều bước phù hợp hơn.

### 5.1. Phân biệt -2 và -1 từ TTL

Redis trả giá trị TTL theo quy ước:

- **-2:** key không tồn tại tại thời điểm kiểm tra, bao gồm trường hợp đã hết hạn.
- **-1:** key có tồn tại nhưng **không có deadline hết hạn**.
- **Số không âm:** thời gian còn lại theo đơn vị của lệnh **TTL** hoặc **PTTL**.

Nếu hệ thống yêu cầu session luôn có hạn mà TTL trả **-1**, đây có thể là lỗi logic ghi key không gắn TTL, hoặc một thành phần nào đó đã gọi PERSIST. Không xem **-1** là “còn hạn vô hạn hợp lệ” nếu chính sách nghiệp vụ không cho phép.

**Lưu ý về SET:** ghi đè key bằng SET thông thường thường loại bỏ TTL hiện có nếu không truyền tùy chọn TTL/KEEPTTL theo semantics lệnh. Ví dụ một thao tác “sửa displayName” có thể vô tình biến session có hạn thành key sống mãi nếu thay toàn bộ value không kèm chính sách hết hạn.

### 5.2. Java Spring Data Redis: fixed TTL

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class OtpStore {
    private final StringRedisTemplate redis;

    public OtpStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void put(String otpId, String payload) {
        redis.opsForValue().set(
            "otp:" + otpId,
            payload,
            Duration.ofMinutes(5)
        );
    }
}
~~~

Mã minh họa quy tắc fixed TTL trên key, nhưng OTP thật còn cần xác thực, chống brute force, không lưu secret dạng dễ lộ, chỉ cho dùng một lần và xử lý cạnh tranh tiêu thụ. **TTL không tự làm OTP one-time**: hai request đồng thời đọc OTP có thể cùng cho là hợp lệ nếu không có thao tác consume nguyên tử thích hợp.

### 5.3. Java Spring Data Redis: sliding TTL

~~~java
import java.time.Duration;
import java.util.Optional;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisSessionStore {
    private final StringRedisTemplate redis;

    public RedisSessionStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public Optional<String> findAndTouch(String sessionId) {
        String key = "session:" + sessionId;
        String userId = redis.opsForValue().getAndExpire(
            key,
            Duration.ofMinutes(30)
        );
        return Optional.ofNullable(userId);
    }
}
~~~

Với phiên bản Spring Data Redis/driver có hỗ trợ lệnh thích hợp, **getAndExpire** tương ứng ý tưởng đọc và gia hạn atomically như GETEX. Trong một số môi trường, API và chế độ Redis cụ thể phải được kiểm tra trước khi triển khai. Đoạn mã là **sliding TTL thuần**: nếu còn request hợp lệ liên tục, key có thể được gia hạn mãi.

Muốn giới hạn session không quá **8 giờ** kể từ lúc phát hành, phải lưu và kiểm tra **hardExpiresAt** bên trong dữ liệu/session metadata. **GETEX với 30 phút đơn thuần là không đủ**. Có thể dùng một Lua script/Redis Function để đọc, kiểm tra hard deadline, xác minh trạng thái không revoke và cập nhật TTL trong một đơn vị nguyên tử; hoặc thiết kế token mới khi đạt hard expiry. Tránh đọc hard deadline ở Java rồi gọi EXPIRE độc lập nếu hai worker có thể cạnh tranh revoke/renew.

### 5.4. Hết hạn, eviction và persistence

- Redis có **lazy expiration** khi truy cập và **active expiration** nền. Key hết hạn có thể chưa được thu hồi vật lý ngay tức khắc nhưng đường truy cập thông thường xem key đã expire theo cơ chế engine.
- Khi cấu hình giới hạn bộ nhớ và chính sách eviction, key có thể bị loại **trước** TTL dù chưa hết hạn.
- TTL không khẳng định ghi đã bền vững trên đĩa/replica. RDB, AOF, replication, WAIT/WAITAOF và cấu hình failover trả lời những câu hỏi khác về mất dữ liệu.
- Expiration trên replica và cơ chế nhân bản có semantics riêng; kiểm tra hành vi failover theo version/cấu hình. Không suy từ một lần GET trên primary rằng mọi replica luôn cùng nhìn thấy giá trị ngay lập tức.
- Với Redis Cluster, hash slot ảnh hưởng thao tác nhiều key và Lua/transaction; đừng dựng script session nhiều key mà bỏ qua yêu cầu key cùng slot khi áp dụng.

## 6. MongoDB: TTL index xóa document bất đồng bộ

MongoDB cho phép tạo **TTL index** trên trường kiểu thời gian phù hợp. Một cách thiết kế linh hoạt là lưu **expiresAt** là một BSON Date và dùng chỉ mục TTL với **expireAfterSeconds = 0** để nói “xóa khi mốc expiresAt đã qua”.

Ví dụ document:

~~~json
{
  "_id": "session-42",
  "userId": "user-42",
  "expiresAt": {"$date": "2026-11-29T10:30:00Z"},
  "revoked": false
}
~~~

Đây là biểu diễn **Extended JSON** để minh họa BSON Date. Khi Java lưu, dùng **java.util.Date** (hoặc codec tương thích) thay vì chuỗi ISO thuần nếu muốn TTL index nhận diện mốc thời gian.

### 6.1. Tạo TTL index bằng MongoDB Java Driver

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import org.bson.Document;
import java.util.concurrent.TimeUnit;

// sessions thuộc MongoClient dùng chung theo vòng đời ứng dụng.
MongoCollection<Document> sessions = mongoClient
    .getDatabase("auth")
    .getCollection("sessions");

sessions.createIndex(
    Indexes.ascending("expiresAt"),
    new IndexOptions().expireAfter(0L, TimeUnit.SECONDS)
);
~~~

Trong bài học, **mongoClient** là dependency đã được bootstrap tạo; không tạo/đóng client riêng cho từng thao tác. Việc tạo index thuộc migration/triển khai schema, không nên chạy vô điều kiện cho mọi HTTP request.

MongoDB có TTL monitor xử lý xóa nền. Tốc độ xóa phụ thuộc chu kỳ monitor, tải, phiên bản và lượng dữ liệu hết hạn. **Không dùng thời điểm TTL monitor chạy để quyết định đăng nhập còn hợp lệ hay không**: một document quá hạn có thể vẫn tồn tại cho tới khi được xóa. TTL index không phải một scheduler chính xác từng giây.

### 6.2. Viết document và kiểm tra expiresAt khi đọc

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Date;
import org.bson.Document;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gt;

Clock clock = Clock.systemUTC();
Instant now = Instant.now(clock);
Date deadline = Date.from(now.plus(Duration.ofMinutes(30)));

sessions.insertOne(
    new Document("_id", "session-42")
        .append("userId", "user-42")
        .append("expiresAt", deadline)
        .append("revoked", false)
);

// Lúc đọc cần lấy thời gian hiện tại mới, không dùng now cũ.
Date readNow = Date.from(Instant.now(clock));
Document active = sessions.find(
    and(
        eq("_id", "session-42"),
        eq("revoked", false),
        gt("expiresAt", readNow)
    )
).first();
~~~

Ngay cả khi MongoDB chưa xóa vật lý document, filter **expiresAt > now** đảm bảo đường đọc ví dụ không chấp nhận document đã quá hạn theo đồng hồ mà ứng dụng sử dụng. Với hệ nhiều instance, cần xác định sai lệch đồng hồ và yêu cầu nhất quán; nếu có tác vụ cấp quyền quan trọng dựa vào một session, đừng bỏ qua thời điểm hết hạn và trạng thái revoke chỉ vì tìm thấy document theo _id.

### 6.3. Gia hạn document: không để request muộn hồi sinh session

Một lỗi phổ biến:

~~~text
Request A đọc session còn hạn.
Request B revoke session.
Request A cập nhật expiresAt mà không kiểm tra revoked/expiresAt.
Session bị gia hạn dù đã bị thu hồi.
~~~

Giải pháp là đưa điều kiện vào **cùng phép update một document**:

~~~java
import com.mongodb.client.result.UpdateResult;
import static com.mongodb.client.model.Updates.max;

Date renewNow = Date.from(Instant.now(clock));
Date candidate = Date.from(
    Instant.now(clock).plus(Duration.ofMinutes(30))
);

UpdateResult renewed = sessions.updateOne(
    and(
        eq("_id", "session-42"),
        eq("revoked", false),
        gt("expiresAt", renewNow)
    ),
    max("expiresAt", candidate)
);

if (renewed.getMatchedCount() == 0) {
    // Không có session hợp lệ vào thời điểm update.
}
~~~

**$max** không cho một candidate nhỏ hơn rút ngắn deadline đã có, hữu ích khi hai request gia hạn cạnh tranh. Tuy nhiên, mã trên **chưa áp hard maximum**: một request hợp lệ có thể đẩy expiresAt qua giới hạn tuổi thọ tối đa nếu không tính thêm. Muốn bảo đảm chặt **min(now + idleTimeout, hardExpiresAt)** phải thiết kế giá trị hardExpiresAt bất biến và cách cập nhật nguyên tử phù hợp (ví dụ update pipeline/transaction theo trường lưu, phiên bản hoặc server-side logic), kèm kiểm thử concurrency.

### 6.4. Những giới hạn TTL index

- TTL index thông thường là chỉ mục trên **một field** thích hợp cho cơ chế TTL; không giả định mọi compound index đều hoạt động như TTL index.
- Trường thời gian thiếu, sai kiểu hoặc không được index hỗ trợ có thể khiến document không bị xóa như mong muốn. Cần kiểm tra thực tế với dữ liệu lỗi.
- Xóa do TTL vẫn gây tải ghi, replication và index maintenance; một số lượng lớn document hết hạn cùng lúc có thể tạo đột biến xóa.
- Không coi TTL index là bảo đảm dữ liệu đã biến mất khỏi snapshot, backup hay bản sao lưu trữ khác.
- Đừng dùng một collection TTL cho cả dữ liệu nghiệp vụ cần giữ lâu và cache cần xóa sớm khi quy tắc retention không tương thích.

## 7. Cassandra: TTL theo giá trị/cell và chi phí tombstone

Cassandra hỗ trợ TTL cho dữ liệu được ghi bằng CQL, ví dụ **INSERT ... USING TTL** hoặc **UPDATE ... USING TTL**. TTL thường được quản lý ở mức cell/giá trị được ghi (cùng semantics của row liveness), không giống Redis đặt thời hạn cho cả một key hay MongoDB TTL index xóa cả document.

Giả sử bảng:

~~~sql
CREATE TABLE session_by_id (
    session_id uuid PRIMARY KEY,
    user_id text,
    payload text
);
~~~

Một câu ghi với TTL 1.800 giây:

~~~sql
INSERT INTO session_by_id (session_id, user_id, payload)
VALUES (?, ?, ?)
USING TTL 1800;
~~~

TTL được tính theo thời điểm ghi, và các cột được ghi với TTL phù hợp sẽ hết hiệu lực theo cơ chế của Cassandra. Khi dữ liệu hết TTL, nó có thể sinh **tombstone**, được xét khi đọc và thu hồi trong quá trình compaction theo điều kiện; không có nghĩa byte dữ liệu biến mất vật lý đúng giây thứ 1.800.

### 7.1. Java Cassandra Driver: bind TTL có kiểm soát

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.UUID;

public final class CassandraSessionWriter {
    private final CqlSession session;
    private final PreparedStatement insert;

    public CassandraSessionWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
            "INSERT INTO session_by_id "
                + "(session_id, user_id, payload) "
                + "VALUES (?, ?, ?) USING TTL ?"
        );
    }

    public void create(UUID sessionId, String userId, String payload) {
        int ttlSeconds = 1800;
        session.execute(
            insert.bind(sessionId, userId, payload, ttlSeconds)
        );
    }
}
~~~

**CqlSession** là đối tượng được dùng chung trong ứng dụng; **PreparedStatement** được chuẩn bị và tái sử dụng. Với dữ liệu có TTL tùy người dùng, hãy kiểm soát giới hạn, loại bỏ TTL 0/âm nếu không thuộc chính sách cho phép, và kiểm tra khả năng biểu diễn TTL trong Cassandra/version được sử dụng.

### 7.2. Đọc thời gian còn lại và gia hạn

CQL có thể quan sát TTL còn lại của một cột:

~~~sql
SELECT TTL(payload) AS remaining_seconds
FROM session_by_id
WHERE session_id = ?;
~~~

Kết quả phản ánh TTL của **payload**, không tự nói tất cả cell khác có cùng thời hạn. Với cột không có TTL, kết quả có thể null; với dữ liệu đã hết hạn, row/giá trị có thể không còn được trả theo semantics đọc.

Gia hạn thường là **ghi lại dữ liệu/cell với TTL mới**:

~~~sql
UPDATE session_by_id USING TTL 1800
SET payload = ?
WHERE session_id = ?;
~~~

Nhưng CQL UPDATE thường có **upsert semantics**. Nếu row đã hết hạn, lệnh ghi lại có thể tạo dữ liệu sống mới và vô tình **hồi sinh session**. Nếu nghiệp vụ yêu cầu chỉ gia hạn record còn sống, cần thiết kế ranh giới điều kiện phù hợp, có thể dùng **LWT/IF** trong phạm vi hỗ trợ hoặc mô hình session khác. LWT có chi phí và không thay thế kiểm tra hard expiry.

Ngoài ra, cập nhật chỉ **payload** với TTL mới không tự gia hạn **user_id** nếu cell đó vẫn có thời hạn cũ. Việc một hàng có những cell hết hạn khác nhau có thể gây trạng thái khó hiểu nếu ứng dụng coi toàn bộ hàng là một session nguyên khối. Nếu cần vòng đời thống nhất, hãy thiết kế rõ nhóm field được ghi/gia hạn cùng nhau.

### 7.3. Tombstone, compaction và partition

- TTL hết hạn góp phần tạo tombstone; nhiều bản ghi TTL ngắn có thể tạo áp lực đọc, compaction và dung lượng lưu trữ.
- **gc_grace_seconds**, lịch repair và chiến lược compaction có liên hệ đến quá trình dọn dữ liệu/tombstone; không rút ngắn tùy tiện chỉ để lấy lại dung lượng nhanh.
- Ghi TTL khác nhau trong cùng partition lớn có thể làm dữ liệu phân mảnh về thời điểm hết hạn. Cân nhắc bucketing, TTL đồng nhất cho loại dữ liệu và cách truy vấn phù hợp.
- **default_time_to_live** có thể được khai báo ở mức bảng trong các phiên bản Cassandra hỗ trợ; cần hiểu tương tác với TTL theo câu ghi và giới hạn engine.
- Không áp suy luận “UPDATE nghĩa là gia hạn TTL toàn hàng” khi chỉ một số cột được cập nhật.
- TTL không thay thế replication factor, consistency level, commit log, backup và yêu cầu khôi phục. Nó quyết định thời hạn sống của dữ liệu theo semantics engine.

## 8. Neo4j: biểu diễn expiresAt như thuộc tính và chủ động dọn node

Với graph database, lifecycle thường gắn với **node/relationship và ngữ nghĩa liên kết**. Neo4j không có một lệnh TTL node/relationship phổ quát ở lõi giống Redis EXPIRE. Một thiết kế thông dụng là lưu thuộc tính **expiresAt** và bắt buộc các đường đọc nghiệp vụ kiểm tra thời gian.

Ví dụ tạo session node với giá trị deadline kiểu Neo4j DateTime:

~~~cypher
MERGE (s:Session {id: $sessionId})
SET s.userId = $userId,
    s.expiresAt = datetime($expiresAtIso),
    s.revoked = false;
~~~

Trong đó **$expiresAtIso** là timestamp ISO-8601 có offset, được Java tạo từ **Instant** như **2026-11-29T10:30:00Z**. Để tìm session còn sống:

~~~cypher
MATCH (s:Session {id: $sessionId})
WHERE s.revoked = false
  AND s.expiresAt > datetime()
RETURN s.userId AS userId;
~~~

**datetime()** dựa vào thời gian do engine cung cấp theo semantics của Cypher; nếu toàn hệ thống cần một đồng hồ tin cậy hoặc cutoff chung giữa các database, phải định nghĩa và kiểm chứng nguồn thời gian. Cần index/constraint cho **Session.id** để tìm node theo ID, tránh phải duyệt graph lớn khi xác thực session.

### 8.1. Java Neo4j Driver: truy vấn có kiểm tra hạn

~~~java
import java.util.Optional;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

public final class Neo4jSessionReader {
    private final Driver driver;

    public Neo4jSessionReader(Driver driver) {
        this.driver = driver;
    }

    public Optional<String> findActiveUser(String sessionId) {
        try (Session session = driver.session()) {
            return session.executeRead(tx -> {
                var result = tx.run(
                    "MATCH (s:Session {id: $id}) "
                        + "WHERE s.revoked = false "
                        + "AND s.expiresAt > datetime() "
                        + "RETURN s.userId AS userId",
                    Values.parameters("id", sessionId)
                );
                if (!result.hasNext()) {
                    return Optional.empty();
                }
                return Optional.of(
                    result.single().get("userId").asString()
                );
            });
        }
    }
}
~~~

Đoạn mã chỉ **đọc và kiểm tra hiệu lực**; nó không gia hạn hoặc xóa node. **Driver** là tài nguyên dùng chung; **Session** ngắn hạn được đóng. Nếu muốn gia hạn bằng Cypher, hãy đưa điều kiện **chưa revoked, expiresAt > now** và lệnh cập nhật vào cùng transaction phù hợp. Cần thêm hard maximum nếu chính sách có tuổi thọ tối đa.

### 8.2. Dọn node hết hạn theo batch

Một worker định kỳ có thể thực thi:

~~~cypher
MATCH (s:Session)
WHERE s.expiresAt <= datetime()
WITH s LIMIT 100
DETACH DELETE s;
~~~

Chạy lại theo lịch và theo dõi số lượng cần dọn. **DETACH DELETE** sẽ xóa luôn các relationship nối với node; đây là quyết định có tác động đến graph, chỉ phù hợp với loại node session có quan hệ được phép xóa. Với các node nghiệp vụ như Account, Customer, Contract hoặc AuditEvent, không được áp một job DETACH DELETE tổng quát mà không phân tích referential semantics và retention.

Việc xóa nên được **giới hạn batch**, có chỉ mục thích hợp trên trường expiresAt nếu workload cần, có quan sát về độ trễ dọn và retry idempotent. Nếu dùng một tiện ích như APOC với tính năng TTL trong một triển khai cụ thể, vẫn cần kiểm tra tương thích, cách cài đặt, quyền hạn và behavior; không giả định đó là tính năng lõi luôn sẵn có.

## 9. So sánh nhanh TTL và renewal của bốn datastore

| Tiêu chí | Redis | MongoDB | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Đơn vị TTL điển hình | Key | Document được TTL index chọn theo trường Date | Cell/giá trị ghi theo TTL | Thuộc tính hạn + query/job tự quản |
| Đặt hạn | EXPIRE/PEXPIRE, SET EX/PX, EXPIREAT | Ghi expiresAt Date; TTL index expireAfterSeconds | INSERT/UPDATE USING TTL, table default TTL khi hỗ trợ | expiresAt dạng DateTime, logic ứng dụng |
| Gia hạn | EXPIRE/GETEX; thao tác có điều kiện/script khi phức tạp | Atomic conditional update/transaction theo document | Ghi lại cell cùng TTL mới; cần đề phòng upsert | Conditional Cypher update trong transaction |
| Đọc TTL còn lại | TTL/PTTL, mã -1/-2 | Tự tính từ expiresAt (nếu có) | TTL(column) theo giá trị | Tự tính từ expiresAt |
| Hết hạn logic | Redis tự áp expire cho key khi truy cập | Ứng dụng **phải lọc expiresAt** nếu cần hiệu lực đúng deadline | Cell hết TTL không còn sống theo cơ chế engine | Ứng dụng **phải lọc expiresAt** |
| Thu hồi vật lý | Lazy/active expiry; còn chịu eviction | TTL monitor xóa nền | Tombstone, compaction | Job/batch delete do ứng dụng hoặc tiện ích quản lý |
| Rủi ro đặc thù | SET mất TTL, key bị đuổi sớm, hard expiry bị gia hạn vượt | TTL index xóa trễ, field sai kiểu, cập nhật hồi sinh document | Tombstone/compaction, TTL theo cell, UPDATE upsert | Không dọn tự động, delete ảnh hưởng relationship |

**Không nên tạo interface TTL chung chỉ có save(key, value, ttl) rồi giả định mọi backend thực thi như Redis.** Nếu muốn thay adapter, hợp đồng cần nói rõ dữ liệu bị xem là hết hạn ở thời điểm nào, có gia hạn không, có hard expiry không và đường đọc phải xử lý ra sao.

## 10. Cạnh tranh gia hạn, thu hồi và hết hạn

### 10.1. Race giữa renew và revoke

~~~mermaid
sequenceDiagram
    participant A as Request A (renew)
    participant B as Request B (logout)
    participant D as Database
    A->>D: Đọc session còn hạn
    D-->>A: active
    B->>D: Thu hồi session
    D-->>B: revoked
    A->>D: Ghi expiresAt mới không kiểm tra revoked
    Note over A,D: Có nguy cơ hồi sinh session nếu update sai điều kiện
~~~

Giải pháp:

- Ưu tiên **revoke là trạng thái không thể đảo ngược** trong vòng đời của cùng session ID.
- Đặt điều kiện hiệu lực và cập nhật TTL trong một thao tác atomic/transaction khi engine cho phép.
- Dùng **version/CAS** để tránh write stale hoặc giữ token phiên bản nếu cần.
- Nếu xóa key Redis là revoke, tránh flow **GET cũ → SET key mới** tạo lại cùng ID sau khi logout; dùng lệnh renew phù hợp chỉ tác động key còn tồn tại.
- Khi retry một request renew, không được tăng tuổi thọ vượt hard maximum.

### 10.2. Gia hạn không nên làm hạn ngắn lại

Giả sử request A đọc lúc 10:10 và muốn đặt hạn 10:40; request B đọc lúc 10:11 và đặt 10:41. Nếu B ghi trước, A ghi sau theo cách SET expiresAt thông thường, deadline bị rút ngắn từ 10:41 về 10:40. Có thể dùng phép **max** có điều kiện theo engine, nhưng vẫn phải **cap hard maximum** và không hồi sinh session bị revoke.

Với hệ phân tán, việc chọn đơn vị thời gian và nguồn đồng hồ ảnh hưởng thứ tự của candidate. Cần định nghĩa quy tắc hòa giải khi update đến trễ, đặc biệt nếu đọc từ replica có độ trễ.

### 10.3. Gia hạn trong thời gian grace

Một số sản phẩm chọn cho phép grace period để tránh mất phiên do độ trễ mạng. Đây là một **chính sách nghiệp vụ riêng**, không phải thuộc tính mặc định của TTL. Nếu cho phép gia hạn sau expiresAt:

- Ghi rõ có cần xác thực lại hoặc yêu cầu chứng cứ mới hay không.
- Không cho grace vượt hard expiry hoặc thời điểm revoke.
- Kiểm tra quyền, hoạt động bất thường và replay.
- Đảm bảo logic nhất quán giữa các instance và không dựa vào việc record chưa được dọn vật lý.

Với token dùng một lần hoặc OTP bảo mật, thông thường **không nên có grace bằng cách hồi sinh token cũ**; cần phát hành token mới có xác minh thích hợp.

## 11. TTL và độ bền vững: hai chiều độc lập

Tên chương **Độ bền và vòng đời** nhắc rằng “dữ liệu có TTL” và “dữ liệu bền vững” không đối nghịch nhau:

- Một key Redis đặt TTL 24 giờ có thể bị mất trước 24 giờ nếu cache eviction, server mất dữ liệu theo cấu hình persistence hoặc lỗi vận hành.
- Một document MongoDB hết hạn lúc 10:30 có thể vẫn nằm trên disk sau 10:30 vì TTL monitor chưa xóa; nó có thể tiếp tục xuất hiện trong backup cũ.
- Một giá trị Cassandra hết TTL có thể không còn visible như dữ liệu sống nhưng vẫn có footprint dưới dạng tombstone/compaction.
- Một node Neo4j có expiresAt trong quá khứ sẽ tồn tại cho tới khi quy trình dọn xóa, và các query không lọc thời gian vẫn có thể nhìn thấy nó.

Do đó, hãy định nghĩa tách biệt:

| Yêu cầu | Câu hỏi đánh giá |
| --- | --- |
| **Tính hợp lệ** | Có được sử dụng giá trị sau deadline không? |
| **Tính hiện diện** | Query còn trả giá trị hay không, kể cả khi chưa xóa vật lý? |
| **Mất dữ liệu sớm** | Trước TTL, engine có thể mất/evict dữ liệu ở tình huống nào? |
| **Khôi phục** | Backup/failover có thể mang lại dữ liệu đã hết hạn không? Đường đọc có kiểm tra lại? |
| **Xóa triệt để** | Dữ liệu có còn ở replica, snapshot, log hoặc backup và retention của chúng ra sao? |
| **Kiểm toán** | Có cần chứng minh token hết quyền, dữ liệu bị hủy hoặc record đã lưu đủ hạn theo luật? |

Đối với dữ liệu phải được lưu ít nhất N ngày, **TTL tự động xóa không phải cơ chế phù hợp nếu không được kiểm soát theo lịch retention, legal hold và backup**. Với cache được phép tái tạo, TTL ngắn và eviction có thể chấp nhận được. Với phiên đăng nhập, điều tối quan trọng là **không còn quyền dùng sau deadline/revoke**, không chỉ “đã xóa khỏi database”.

## 12. Tổ chức kiến trúc Java cho chính sách expiry

Một thiết kế đơn giản phân tách:

1. **Domain policy:** định nghĩa issuedAt, idle timeout, hard lifetime, hoạt động được tính là touch, điều kiện hết hiệu lực.
2. **Store adapter:** chuyển policy thành EXPIRE/GETEX, BSON Date + TTL index, CQL USING TTL hoặc Neo4j DateTime và query lọc.
3. **Application service:** xác thực quyền, quyết định tạo mới, gia hạn, thu hồi và xử lý kết quả khi store lỗi.
4. **Background cleanup:** nếu engine cần, thực thi việc xóa sau deadline bằng batch và theo dõi lag.
5. **Observability/operations:** đo lỗi TTL, dữ liệu quá hạn chưa dọn, số session đang sống, tombstone, eviction và độ trễ xử lý.

~~~mermaid
flowchart TB
    API["API / Consumer / Scheduled Job"] --> S["SessionService"]
    S --> P["ExpiryPolicy: idle + hard deadline + revoke"]
    S --> PORT["SessionStore (hợp đồng nghiệp vụ)"]
    PORT --> R["Redis adapter: GETEX / script"]
    PORT --> M["Mongo adapter: Date + TTL index + filter"]
    PORT --> C["Cassandra adapter: USING TTL + conditional write"]
    PORT --> N["Neo4j adapter: datetime() + cleanup"]
    CLEAN["Cleanup / reconcile worker"] -.-> PORT
    OBS["Metrics / tracing / audit"] -.-> S
    OBS -.-> CLEAN
~~~

Sơ đồ trình bày **các lựa chọn adapter**, không khuyên lưu session đồng thời trong bốn hệ. Một hệ thống bình thường nên chọn một nguồn dữ liệu phù hợp, chỉ bổ sung cache/projection khi có lý do. Nếu chuyển backend, cần bộ **contract test** chứng minh cùng một chính sách thời gian được bảo đảm; TTL native không tương đương hoàn toàn giữa các engine.

### Hợp đồng gợi ý

~~~java
import java.time.Instant;
import java.util.Optional;

public interface SessionStore {
    void create(String sessionId, String userId,
                Instant expiresAt, Instant hardExpiresAt);

    Optional<String> findActiveUser(String sessionId, Instant now);

    boolean renewIfActive(String sessionId,
                          Instant now, Instant requestedExpiry);

    void revoke(String sessionId);
}
~~~

Hợp đồng này chỉ là skeleton; **renewIfActive** phải được adapter hiện thực với một bảo đảm đồng thời rõ, giới hạn bởi hardExpiresAt, không thể gia hạn session đã hết hạn/revoke và có semantics phù hợp khi trả về false. Nếu lưu mỗi key Redis mà không giữ metadata hardExpiresAt, adapter không thể thực thi đầy đủ hợp đồng này chỉ bằng EXPIRE.

## 13. Quan sát TTL và lịch dọn dẹp trong production

Để biết chính sách đang hoạt động, theo dõi ít nhất:

| Metric / tín hiệu | Ý nghĩa |
| --- | --- |
| **Expired access rejected** | Số lần từ chối sử dụng session/token đã quá hạn |
| **Renew success / conflict / refused** | Gia hạn hợp lệ, bị cạnh tranh hoặc bị chặn vì hết hạn/revoke |
| **Expiry lag** | Chênh lệch từ expiresAt đến lúc bản ghi được dọn vật lý, nếu có thể đo |
| **Redis evicted keys / expired keys** | Phân biệt loại bỏ sớm vì bộ nhớ và hết TTL theo thời gian |
| **MongoDB TTL delete activity** | Khả năng TTL monitor xử lý backlog; tác động lên tải ghi |
| **Cassandra tombstone / compaction pressure** | Chi phí của dữ liệu hết TTL và cấu trúc partition |
| **Neo4j cleanup batch count / duration** | Khả năng job dọn theo kịp tốc độ tạo node và độ lớn graph |
| **Clock skew / invalid expiry values** | Sai deadline do đồng hồ lệch hoặc timestamp không hợp lệ |
| **Unexpected no-expiry records** | Dữ liệu đáng lẽ phải có TTL nhưng lại không expire |

Không log token bí mật, mã OTP hay payload nhạy cảm chỉ để debug TTL. Nên log **operationId/sessionId đã che hoặc băm**, loại thao tác, expiresAt, kết quả renew, lỗi thời gian và correlation id phù hợp chính sách bảo mật.

### Khối lượng lớn cùng hết hạn

Nếu một triệu record cùng expiresAt ở phút 00, cleanup có thể tạo write spike hoặc backlog. Giải pháp tùy engine:

- Redis: phân bố thời hạn cache bằng **jitter có giới hạn** khi dữ liệu cho phép, tránh stampede; không thêm jitter tùy ý vào deadline bảo mật.
- MongoDB: theo dõi TTL deletes/backlog, batch dữ liệu theo mô hình hợp lý và cân nhắc tách collection theo vòng đời.
- Cassandra: chọn TTL phù hợp, partition/bucket và compaction strategy, kiểm tra tombstone/read latency.
- Neo4j: xóa theo batch có giới hạn, chọn index hỗ trợ lọc expiresAt, tránh transaction xóa graph khổng lồ.

Nếu cache hết hạn đồng loạt và mọi request cùng gọi nguồn dữ liệu chính, cần thêm cơ chế chống stampede như giới hạn concurrency, single-flight hoặc stale-while-revalidate **chỉ với dữ liệu được phép phục vụ stale**. Không áp stale-while-revalidate cho quyết định quyền truy cập đã hết hạn.

## 14. Kế hoạch kiểm thử TTL, gia hạn và lỗi

| Ca kiểm thử | Kết quả cần xác minh |
| --- | --- |
| TTL dương hợp lệ | Dữ liệu còn sống trước deadline, không sử dụng được từ deadline |
| TTL 0, âm hoặc quá lớn | Bị từ chối hoặc xử lý theo hợp đồng rõ, không vô tình thành “không có TTL” |
| Kiểm tra mốc thời gian sát biên | now == expiresAt được coi là hết hạn; lệch mili-giây/giây không sai |
| Fixed TTL | Đọc nhiều lần không gia hạn |
| Sliding TTL | Hoạt động hợp lệ gia hạn nhưng không hồi sinh session đã expired |
| Sliding + hard expiry | Lần gia hạn muộn không vượt issuedAt + maxLifetime |
| Hai renew đồng thời | Deadline không bị rút ngắn ngoài chính sách |
| Renew và revoke cạnh tranh | Revoke không bị request cũ làm sống lại session |
| Redis SET ghi đè | TTL không bị mất ngoài ý muốn; key -1 được cảnh báo khi cần |
| Redis eviction | Cache miss và mất dữ liệu sớm được xử lý theo hợp đồng |
| MongoDB TTL monitor đến trễ | Query lọc expiresAt vẫn từ chối record quá hạn |
| MongoDB field sai kiểu | Record không được xóa như mong đợi được phát hiện và sửa |
| Cassandra update một số cột | TTL các cell còn lại không bị giả định gia hạn theo |
| Cassandra đọc/xóa dữ liệu TTL lớn | Tombstone và compaction không làm vượt SLO |
| Neo4j job cleanup bị tắt | Đường đọc vẫn loại record hết hạn; backlog được phát hiện |
| Failover/restore backup | Dữ liệu được khôi phục không tái cấp quyền cho session/token đã quá hạn |

### 14.1. Unit test không phụ thuộc thời gian thực

Dùng **Clock.fixed(...)** để kiểm tra biên mà không gọi Thread.sleep:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

Instant issued = Instant.parse("2026-11-29T09:00:00Z");
Instant hard = issued.plus(Duration.ofHours(8));
Instant expires = issued.plus(Duration.ofMinutes(30));

SessionDeadline deadline = new SessionDeadline(
    issued, expires, hard);

Clock before = Clock.fixed(
    Instant.parse("2026-11-29T09:29:59Z"), ZoneOffset.UTC);
Clock atExpiry = Clock.fixed(expires, ZoneOffset.UTC);

if (deadline.expired(before)) {
    throw new AssertionError("Chưa tới deadline");
}
if (!deadline.expired(atExpiry)) {
    throw new AssertionError("Đúng deadline phải hết hạn");
}

Clock renewalTime = Clock.fixed(
    Instant.parse("2026-11-29T09:20:00Z"), ZoneOffset.UTC);
SessionDeadline renewed = deadline.renew(
    renewalTime, Duration.ofMinutes(30));
if (!renewed.expiresAt().equals(
        Instant.parse("2026-11-29T09:50:00Z"))) {
    throw new AssertionError("Sliding expiry sai");
}
~~~

Test này xác minh **logic domain**, không chứng minh dữ liệu đã expire đúng trong engine. Cần integration test thực tế với Redis, MongoDB, Cassandra hoặc Neo4j cho behavior đọc, ghi, gia hạn, race và cleanup. Khi test độ trễ dọn vật lý, đặt khoảng chờ/tolerance phù hợp với thiết kế bất đồng bộ; không yêu cầu MongoDB TTL monitor xóa ngay đúng mili-giây deadline.

### 14.2. Những lỗi không nên che bằng sleep

Viết test “sleep 30 giây rồi GET thấy null” chỉ kiểm tra một đường chạy đơn giản. Nó không bắt được:

- Gia hạn lúc session đã bị revoke.
- Đổi String/BSON Date gây TTL index không hoạt động.
- Một câu UPDATE Cassandra gia hạn mỗi payload mà bỏ quên các cell khác.
- Node Neo4j quá hạn vẫn được query không lọc trả lại.
- Clock skew giữa hai service khiến session hết hạn sớm hoặc muộn.
- Restore backup chứa dữ liệu đã quá deadline nhưng adapter quên kiểm tra thời gian.

Hãy chủ động tiêm lỗi, cố định đồng hồ trong unit test, chạy concurrent requests, khôi phục snapshot và đo việc dọn dữ liệu theo workload.

## 15. Bài tập tình huống

**Tình huống 1 — Redis.** Lệnh **SET session:42 user-42 EX 1800** tạo key có hạn. Một service khác gọi **SET session:42 user-42** để sửa giá trị. TTL trả **-1**. Điều gì đã xảy ra và cách sửa?

**Tình huống 2 — Sliding TTL.** Session có idle timeout 30 phút và hard lifetime 8 giờ. Sau 7 giờ 50 phút, request mới gọi GETEX EX 1800. Chính sách nào đã bị vi phạm?

**Tình huống 3 — MongoDB.** Document **expiresAt = 10:00** vẫn còn được tìm thấy lúc 10:00:20. Có thể kết luận TTL index bị hỏng không? API xác thực cần làm gì?

**Tình huống 4 — MongoDB.** Adapter lưu **expiresAt** thành chuỗi ISO thay vì BSON Date. TTL index được tạo trên field đó. Rủi ro là gì?

**Tình huống 5 — Cassandra.** Một row có **user_id** và **payload**, cả hai được ghi với TTL 30 phút. Lúc còn 5 phút, Java chỉ UPDATE payload USING TTL 1800. Sau 10 phút, chuyện gì có thể xảy ra?

**Tình huống 6 — Cassandra.** Ứng dụng tạo hàng triệu event với TTL rất ngắn. CPU đọc và thời gian compaction tăng. Có thể liên quan đến cơ chế nào?

**Tình huống 7 — Neo4j.** Session node có expiresAt trong quá khứ, nhưng query **MATCH (s:Session {id:$id}) RETURN s.userId** vẫn trả user. Lỗi nằm ở đâu?

**Tình huống 8 — Neo4j.** Job dọn session sử dụng **DETACH DELETE** trên node Customer vì Customer có field expiresAt cũ. Rủi ro gì xảy ra đối với graph?

**Tình huống 9 — Concurrency.** Request A đọc session còn hạn, request B logout, request A cập nhật expiresAt. Cần làm gì để không hồi sinh session?

**Tình huống 10 — Thời gian.** Một service dùng LocalDateTime theo giờ địa phương để tạo deadline, service khác dùng Instant UTC. Hậu quả và nguyên tắc sửa là gì?

**Tình huống 11 — Durability.** Redis key có TTL 24 giờ nhưng bị eviction sau 2 giờ. TTL đã “sai” hay ứng dụng đang giả định nhầm một bảo đảm khác?

**Tình huống 12 — Retention.** Đơn vị yêu cầu dữ liệu kiểm toán phải được giữ ít nhất 90 ngày và xóa khỏi mọi bản sao theo chính sách sau thời hạn. Chỉ đặt TTL 90 ngày trong database đã đủ chưa?

### Gợi ý trả lời

1. SET không kèm TTL/KEEPTTL đã xóa deadline hiện có theo semantics Redis. Dùng SET với TTL phù hợp hoặc KEEPTTL khi thực sự muốn giữ hạn cũ; giám sát key thiếu expire.
2. GETEX gia hạn thêm 30 phút sẽ vượt hard deadline 8 giờ. Phải tính **min(now + idleTimeout, hardExpiresAt)** và áp atomically, hoặc yêu cầu xác thực mới khi tới hard expiry.
3. Không nhất thiết. MongoDB TTL monitor dọn nền, không đúng mốc từng giây. API phải lọc **expiresAt > now** và kiểm tra revoke khi đọc.
4. TTL index cần field thời gian có kiểu BSON phù hợp; chuỗi có thể không được cơ chế TTL xử lý và record tồn quá hạn. Cần lưu Date/codec đúng kiểu, migration và test.
5. Payload có thể còn sống theo TTL mới trong khi user_id hết hạn, tạo một hàng có các cell sống/hết hạn không đồng nhất. Cần chính sách gia hạn toàn bộ trường liên quan hoặc mô hình lại dữ liệu.
6. TTL tạo dữ liệu hết hạn/tombstone, làm tăng chi phí đọc và compaction; xem partition, chiến lược compaction, repair và TTL trước khi chỉnh gc_grace tùy tiện.
7. Query bỏ qua logic expiresAt; nếu job chưa xóa vật lý, node vẫn hiện diện. Thêm điều kiện **expiresAt > datetime()** và revoked phù hợp trong đường đọc.
8. DETACH DELETE xóa node cùng toàn bộ relationship nối với nó. Không dùng job session để xóa node nghiệp vụ quan trọng mà chưa đánh giá phụ thuộc/retention.
9. Đưa kiểm tra expiresAt/revoked và phép gia hạn vào cùng conditional update/transaction; dùng version/CAS nếu cần, không tạo lại session ID cũ khi đã revoke.
10. Có thể tính sai mốc do timezone/DST. Quy định lưu **Instant/UTC**, chuẩn ISO-8601 có offset, xác minh clock skew và dùng Clock trong test.
11. TTL chỉ là thời gian hết hạn dự kiến, không bảo đảm key luôn tồn tại đến deadline; eviction và persistence là các cơ chế khác. Ứng dụng phải chịu được cache miss.
12. Chưa đủ. Cần tính retention pháp lý, legal hold, backup/snapshot/replica, xác minh quá trình xóa và audit; TTL không chứng minh đã xóa hết mọi bản sao hoặc đã giữ đủ thời gian.

## Ghi nhớ

**TTL là chính sách thời gian sống; expiresAt là deadline; gia hạn là một thay đổi nghiệp vụ có điều kiện.** Redis quản lý hạn ở mức key và hỗ trợ EXPIRE/GETEX; MongoDB TTL index xóa document bất đồng bộ nên đường đọc phải lọc expiresAt; Cassandra TTL theo dữ liệu ghi/cell và có chi phí tombstone; Neo4j thường cần thuộc tính expiresAt cùng job dọn. Fixed, sliding và hard expiration phải được định nghĩa riêng, kiểm tra cạnh tranh với revoke và dùng nguồn thời gian nhất quán. TTL cũng không thay thế durability, backup, retention hay chứng minh xóa triệt để. Một ứng dụng Java đúng cần vừa từ chối dữ liệu quá hạn theo nghiệp vụ, vừa quản lý việc dọn vật lý và khôi phục theo giới hạn thực tế của từng engine.
