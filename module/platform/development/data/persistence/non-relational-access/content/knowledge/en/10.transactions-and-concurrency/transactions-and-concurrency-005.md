# Ràng buộc duy nhất và thời điểm quyết định thắng khi có tranh chấp

## 1. Đặt vấn đề: hai yêu cầu cùng muốn chiếm một giá trị

Hãy xét dịch vụ Java cho phép tạo tài khoản với tên đăng nhập duy nhất trong mỗi tenant. Hai người cùng đăng ký `"minh"` gần như đồng thời:

~~~text
Request A: đăng ký username="minh", userId=U-101
Request B: đăng ký username="minh", userId=U-202

Cả hai cùng SELECT/FIND username="minh" -> chưa tồn tại.
Cả hai đều quyết định: "Tôi có thể đăng ký".
~~~

Nếu ứng dụng thực hiện **kiểm tra trước rồi ghi** bằng hai lời gọi độc lập, cả hai có thể cùng thành công. Đây là lỗi *time-of-check to time-of-use* (TOCTOU). Không thể khắc phục chắc chắn chỉ bằng việc tăng tốc truy vấn, thêm `synchronized` trong một instance Java hoặc retry tùy tiện.

Một mô hình đúng cần xác định hai điều:

1. **Bất biến duy nhất (uniqueness invariant):** trong phạm vi nào chỉ được có tối đa một chủ sở hữu? Ví dụ một `(tenantId, usernameCanonical)` chỉ thuộc một người dùng.
2. **Điểm phân xử (arbitration/linearization point):** thao tác nguyên tử hoặc giao thức đồng thuận nào khiến một yêu cầu được chọn là **thắng**, còn yêu cầu cạnh tranh **thua** hoặc phải đọc lại kết quả?

Trong chương **Giao dịch và đồng thời** thuộc module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ta thiết kế các thao tác Java qua document MongoDB, key-value Redis, wide-column Cassandra và graph Neo4j. Các hệ có khả năng khác nhau về chỉ mục, điều kiện ghi, giao dịch và replication; do đó cách tìm người thắng cần dựa trên bảo đảm **cụ thể của kho dữ liệu đang sở hữu ràng buộc**, không dựa vào giả định rằng mọi NoSQL xử lý cạnh tranh giống nhau.

Sau bài học, bạn cần có khả năng:

- Định nghĩa khóa duy nhất theo tenant, phiên bản schema, chuẩn hóa và vòng đời dữ liệu.
- Phân biệt kiểm tra sớm ở API với **ràng buộc được thực thi tại thời điểm ghi/commit**.
- Mô tả chính xác khi nào một yêu cầu được xem là thắng; không đồng nhất thời điểm đến, thứ tự thread và thời điểm nhận HTTP response.
- Dùng MongoDB unique index, Redis `SET NX` hoặc Lua, Cassandra LWT `IF NOT EXISTS` và Neo4j uniqueness constraint đúng phạm vi.
- Xử lý duplicate, idempotency, timeout không rõ kết quả, khóa hết hạn và tác dụng phụ xuyên database.
- Viết test cố ý tạo race, đo conflict và phân biệt lỗi nghiệp vụ với lỗi hạ tầng.

## 2. Trước tiên phải định nghĩa “duy nhất theo cái gì?”

Một hệ thống có thể có nhiều định nghĩa duy nhất:

| Bất biến | Khóa logic có thể dùng | Phạm vi | Bẫy thường gặp |
|---|---|---|---|
| Tên đăng nhập | `(tenantId, usernameCanonical)` | Trong một tenant | Không chuẩn hóa nhất quán; index chỉ theo `username` hoặc không theo tenant |
| Mã đơn hàng | `(tenantId, orderNumber)` | Trong tenant | Hai service cấp cùng số theo cách độc lập |
| Định danh request | `(tenantId, operation, requestId)` | Một ý định nghiệp vụ | Dùng lại key cho payload khác; TTL quá ngắn |
| Một người thích một bài một lần | `(postId, userId)` | Một cặp bài–người dùng | Hai request cùng kiểm tra “chưa thích” rồi cùng tăng `likeCount` |
| Một quan hệ thành viên | `(tenantId, groupId, memberId)` | Một cặp nhóm–thành viên | Tạo cạnh trùng rồi đếm thành viên hai lần |
| Một slot đặt chỗ | `(resourceId, startAt, endAt)` | Khoảng thời gian trên tài nguyên | Chỉ unique cặp start/end không ngăn **hai khoảng chồng nhau** |

**Lưu ý:** unique constraint trên một tập trường chỉ ngăn hai bản ghi có **cùng tập giá trị khóa**, không diễn đạt được mọi bất biến phức tạp. Ví dụ hai lịch hẹn `10:00–11:00` và `10:30–11:30` có khóa khác nhau nhưng chồng thời gian. Muốn cấm chồng khoảng cần mô hình ranh giới/slot hoặc cơ chế transaction/điều phối phù hợp, không đơn thuần là unique index.

### 2.1. Canonicalization phải xảy ra trước kiểm tra duy nhất

Giả sử hợp đồng tên đăng nhập không phân biệt hoa–thường:

~~~text
"Minh", "minh", "MINH" -> usernameCanonical = "minh"
~~~

Mọi đường ghi (HTTP, consumer, admin tool, migration) phải dùng **cùng chuẩn hóa**, hoặc database phải dùng so sánh/index phù hợp. Trước khi chuẩn hóa, cần chốt quy tắc Unicode, khoảng trắng, các ký tự được phép và độ dài. Không tự ý lowercase mật khẩu, token, chữ ký hoặc ID mà hợp đồng yêu cầu phân biệt chữ hoa.

Các giá trị `null`, chuỗi rỗng và trường bị thiếu cũng phải có quy tắc. Nếu username bắt buộc, kiểm tra ở API **và** ràng buộc schema phù hợp; không mong unique index tự biến field tùy chọn thành bắt buộc.

### 2.2. Xác định ai có thẩm quyền phân xử

Nếu MongoDB lưu tài khoản gốc, Redis làm cache, Cassandra giữ bảng tra cứu và Neo4j biểu diễn quan hệ, **MongoDB nên là nơi quyết định username đã được chiếm hay chưa** theo thiết kế ấy. Không cho bốn kho độc lập cùng cấp quyền sở hữu username rồi hy vọng chúng tự hội tụ thành một kết quả duy nhất.

Một quy tắc tốt:

> **Mỗi bất biến cần một nơi có thẩm quyền và một thao tác có thể phân xử cạnh tranh.** Các projection và cache có thể phản ánh kết quả sau, nhưng không được tự ý chọn chủ sở hữu khác.

Nếu business muốn nhiều vùng địa lý ghi độc lập khi mất kết nối, cần nêu rõ cơ chế hòa giải và yêu cầu nhất quán/khả dụng; không thể mặc định unique toàn cục tức thời khi hai vùng không thể liên lạc với nhau.

## 3. “Thời điểm quyết định thắng” không phải thời điểm kiểm tra

### 3.1. Timeline khi chỉ làm pre-check

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    A->>DB: FIND username="minh"
    B->>DB: FIND username="minh"
    DB-->>A: Không có
    DB-->>B: Không có
    A->>A: Kiểm tra hợp lệ
    B->>B: Kiểm tra hợp lệ
    A->>DB: INSERT U-101
    B->>DB: INSERT U-202
    Note over DB: Nếu không có ràng buộc nguyên tử:<br/>có thể tạo cả hai
~~~

Một ứng dụng có nhiều instance, thread hoặc consumer nên xem `FIND trước` chỉ như tối ưu UX. **Quyết định cuối phải nằm ở bước INSERT/conditional write/transaction commit có ràng buộc**.

### 3.2. Timeline khi database phân xử

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Kho có thẩm quyền
    A->>DB: INSERT unique key K, owner=U-101
    B->>DB: INSERT unique key K, owner=U-202
    Note over DB: Phân xử nguyên tử đối với K
    DB-->>B: Một yêu cầu không được áp dụng / conflict
    DB-->>A: Một yêu cầu được áp dụng và xác nhận
    Note over A,B: Kết quả ví dụ: A thắng;<br/>điều này không được suy ra từ thứ tự đến
~~~

**Điểm phân xử** là thời điểm hợp đồng lưu trữ có thể xem một yêu cầu chiếm khóa trước yêu cầu khác; **điểm bền vững/commit** là thời điểm kết quả được xác nhận theo mô hình ghi và replication tương ứng. Ở một số hệ chúng gắn chặt với nhau; ở hệ khác (ví dụ Redis primary bất đồng bộ) phản hồi `OK` chưa bảo đảm bản ghi chắc chắn sống sót qua mọi failover.

Không được kết luận “người gửi request trước sẽ thắng”. Thread scheduling, mạng, queue, lock, retry, leader election và replication có thể làm request đến sau được chấp nhận trước. **Winner là người được kho có thẩm quyền xác nhận theo giao thức, không phải người có timestamp client nhỏ nhất.**

### 3.3. Cần phân biệt bốn kết quả

| Kết quả | Ý nghĩa | Ứng dụng nên làm |
|---|---|---|
| **Applied / created** | Yêu cầu đã được áp dụng trong phạm vi bảo đảm được mô tả | Trả kết quả đã xác nhận; lưu bằng chứng/ID cho retry |
| **Conflict / not applied** | Khóa đã thuộc một bên khác hoặc điều kiện không còn đúng | Đọc/đối chiếu chủ sở hữu, phân loại duplicate hay tranh chấp thực |
| **Retryable concurrency error** | Giao dịch bị hủy/transient conflict; chưa có quyết định ứng dụng cuối | Retry có giới hạn, không tạo tác dụng phụ ngoài DB trong callback |
| **Unknown outcome / timeout** | Client chưa biết kết quả cuối đã commit hay chưa | Tra cứu bằng khóa ổn định/idempotency ID; không tự khẳng định thua hay thắng |

Với logic có ảnh hưởng tiền/tồn kho/quyền, coi `timeout = thua` hoặc `timeout = chưa ghi` là sai. Có thể server đã commit thành công nhưng phản hồi bị mất.

## 4. Chọn loại primitive phù hợp với ràng buộc

| Primitive | Giải quyết | Không tự giải quyết |
|---|---|---|
| Unique index/constraint | Ngăn hai bản ghi có cùng khóa logic được lưu trong phạm vi ràng buộc | Idempotency response, tác dụng phụ bên ngoài, uniqueness ở kho khác |
| Insert-if-absent / `SET NX` | Một thao tác giành quyền tạo key nếu chưa có | Lease bền vững qua failover; transaction với kho khác |
| Compare-and-set (CAS) | Chỉ cập nhật khi trạng thái/phiên bản còn đúng | Cùng request bị áp dụng hai lần nếu điều kiện khác vẫn còn đúng |
| Transaction | Gộp các thay đổi hỗ trợ vào một commit hoặc rollback | Giao dịch chung qua MongoDB, Redis, Cassandra và Neo4j |
| Distributed lock/lease | Hạn chế tác vụ chạy đồng thời khi lease còn hiệu lực | Bảo đảm bất biến khi lease hết hạn/worker bị treo; cần fencing hoặc CAS |
| Idempotency ledger | Nhận diện cùng ý định và trả kết quả đã xử lý | Không bảo đảm đúng nếu ledger/hiệu ứng ở hai nơi ghi không nguyên tử |

“Khóa duy nhất” là **bất biến dữ liệu**, còn “distributed lock” là **công cụ điều phối thực thi**. Có thể giải quyết uniqueness bằng một unique constraint mà không cần lock ngoài; ngược lại, lock ngoài một mình chưa đủ ngăn hai bản ghi trùng.

## 5. MongoDB: unique index quyết định tranh chấp khi ghi

### 5.1. Thiết kế schema và index theo business key

Với MongoDB collection `users`, lưu cả tên hiển thị và tên chuẩn:

~~~javascript
{
  _id: "U-101",
  tenantId: "TENANT-A",
  username: "Minh",
  usernameCanonical: "minh",
  requestId: "K-001",
  requestFingerprint: "sha256:...",
  createdAt: ISODate("2026-11-29T00:00:00Z")
}

db.users.createIndex(
  { tenantId: 1, usernameCanonical: 1 },
  { unique: true, name: "uniq_username_per_tenant" }
);

db.users.createIndex(
  { tenantId: 1, requestId: 1 },
  { unique: true, name: "uniq_registration_request" }
);
~~~

Hai index có mục đích khác nhau:

- `(tenantId, usernameCanonical)`: **chỉ một người** có thể sở hữu username ấy trong tenant.
- `(tenantId, requestId)`: một ý định đăng ký được nhận diện ổn định khi client retry; cùng request nhưng username khác phải bị đối chiếu fingerprint và trả xung đột.

Index được tạo **trước khi mở chức năng ghi**. Nếu có dữ liệu trùng từ trước, tạo unique index có thể thất bại; cần kiểm kê và xử lý dữ liệu cũ. Với MongoDB sharding, khả năng enforce unique index trên sharded collection có ràng buộc theo shard key/cấu hình và phiên bản; không giả định index unique tùy ý sẽ tự bảo đảm uniqueness toàn cluster. Thiết kế shard key và index phải được kiểm tra trước khi triển khai.

Nếu dùng so sánh không phân biệt hoa/thường ở database qua collation, query và unique index phải phù hợp với collation đó. Cách khác là lưu trường `usernameCanonical` được chuẩn hóa nhất quán, nhưng phải kiểm tra mọi writer. **Không đặt uniqueness chỉ ở validator của ứng dụng.**

### 5.2. Java: insert, bắt xung đột rồi đối chiếu

Ví dụ dùng MongoDB Java Sync Driver. `MongoClient` và `MongoCollection` dùng chung được; mỗi lần đăng ký tạo document riêng. `register` giả định input đã được xác thực, kiểm tra độ dài/định dạng và chuẩn hóa ở service.

~~~java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import java.util.Objects;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

public final class MongoUserRegistration {
    public enum Outcome { CREATED, REPLAY, USERNAME_TAKEN }

    private final MongoCollection<Document> users;

    public MongoUserRegistration(MongoCollection<Document> users) {
        this.users = users;
    }

    public Outcome register(
            String tenantId,
            String requestId,
            String fingerprint,
            String userId,
            String usernameCanonical
    ) {
        Document user = new Document("_id", userId)
                .append("tenantId", tenantId)
                .append("requestId", requestId)
                .append("requestFingerprint", fingerprint)
                .append("usernameCanonical", usernameCanonical);

        try {
            users.insertOne(user);
            return Outcome.CREATED;
        } catch (MongoWriteException ex) {
            // 11000 là duplicate key; lỗi khác phải giữ nguyên thông tin lỗi.
            if (ex.getError().getCode() != 11000) {
                throw ex;
            }

            Document byRequest = users.find(and(
                    eq("tenantId", tenantId),
                    eq("requestId", requestId))).first();
            if (byRequest != null) {
                if (Objects.equals(
                        byRequest.getString("requestFingerprint"),
                        fingerprint)) {
                    return Outcome.REPLAY; // Cùng ý định đã được ghi.
                }
                throw new IllegalStateException(
                        "Idempotency key reused with different payload");
            }

            Document byName = users.find(and(
                    eq("tenantId", tenantId),
                    eq("usernameCanonical", usernameCanonical))).first();
            if (byName != null) {
                return Outcome.USERNAME_TAKEN;
            }

            // Có thể xung đột theo index khác hoặc đọc chưa thấy ghi.
            // Để lớp trên phân loại/retry với deadline; không đoán kết quả.
            throw ex;
        }
    }
}
~~~

**Giới hạn của ví dụ:** để trả kết quả chi tiết khi `REPLAY`, cần trả chính `userId` và trạng thái đã lưu, thay vì chỉ enum. Với lỗi mạng/commit chưa rõ, service cũng phải tìm theo `(tenantId, requestId)` trước khi retry. Nên kiểm tra duplicate key theo index liên quan hoặc tra cứu có kiểm soát; một mã lỗi chung không nói chính xác index nào xung đột. Các ví dụ `find` giả định đọc nguồn có thẩm quyền và cấu hình read concern/read preference phù hợp.

Tại **một document insert**, unique index được MongoDB thực thi như hàng rào tranh chấp. Nhưng nếu cùng lúc phải chèn user **và** một bản ghi quota ở collection khác để giữ bất biến, cần cân nhắc **multi-document transaction** trên triển khai có hỗ trợ. Không được coi hai `insertOne` độc lập là một transaction.

### 5.3. Cập nhật có điều kiện cũng có “điểm thắng”

Với đơn hàng `PENDING`:

~~~javascript
db.orders.updateOne(
  { _id: "O-108", tenantId: "TENANT-A", status: "PENDING", version: 7 },
  { $set: { status: "PAID" }, $inc: { version: 1 } }
);
~~~

Hai yêu cầu cùng bắt đầu ở version 7: tối đa một yêu cầu cập nhật thành công theo bộ lọc trên một document. Yêu cầu còn lại thấy `modifiedCount = 0` hoặc gặp lỗi cạnh tranh theo ngữ cảnh; nó không được “ép” ghi lại bằng cách bỏ điều kiện version. Đối với ràng buộc `available >= quantity`, đặt `$gte` vào bộ lọc và `$inc` trong cùng `updateOne` để tránh TOCTOU.

**Không đồng nhất `modifiedCount = 0` với “request của tôi chắc chắn thua”.** Có thể vì không tồn tại document, trạng thái thay đổi, hoặc một lần ghi trước của **cùng request** đã thành công nhưng phản hồi bị mất. Dùng request ID/ledger nếu nghiệp vụ cần phân biệt.

## 6. Redis: `SET NX` chọn một người thắng trên primary, nhưng lease không phải unique constraint bền vững

### 6.1. Thời điểm thắng của một khóa Redis

Trong một Redis primary khỏe mạnh, command `SET key value NX` là thao tác nguyên tử: nếu key chưa tồn tại, một lệnh đặt thành công; lệnh cạnh tranh cùng key thấy đã tồn tại. Với Redis Cluster, **mỗi key thuộc một hash slot**, nên thao tác một key vẫn có một điểm thực thi trên shard sở hữu slot đó.

~~~text
SET username:TENANT-A:minh U-101 NX -> OK   (thắng tại Redis primary)
SET username:TENANT-A:minh U-202 NX -> nil  (không được áp dụng)
~~~

Không nên thêm `EX 30` cho **quyền sở hữu username vĩnh viễn**: hết 30 giây, một người khác có thể chiếm lại dù tài khoản cũ còn tồn tại. Redis phù hợp cho cache/claim tạm hoặc nghiệp vụ đã chấp nhận mô hình durability tương ứng; với ràng buộc tài khoản quan trọng, thường nên có unique constraint ở **nguồn có thẩm quyền bền vững**.

### 6.2. Java dùng Jedis

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.params.SetParams;

public final class RedisNameClaim {
    private final JedisPool pool;

    public RedisNameClaim(JedisPool pool) {
        this.pool = pool;
    }

    public String claim(String tenantId, String canonicalName, String ownerId) {
        // Input được validate/escape theo quy tắc key namespace của hệ thống.
        String key = "name:" + tenantId + ":" + canonicalName;
        try (Jedis jedis = pool.getResource()) {
            String result = jedis.set(
                    key, ownerId, SetParams.setParams().nx());
            if ("OK".equals(result)) {
                return "CREATED";
            }
            String currentOwner = jedis.get(key);
            if (ownerId.equals(currentOwner)) {
                return "SAME_OWNER";
            }
            return "TAKEN";
        }
    }
}
~~~

**Lưu ý:** `get` sau `SET NX` là **lệnh thứ hai**. Nếu owner có thể đổi do xóa/expire/failover giữa hai lệnh, kết quả quan sát có thể thay đổi; ví dụ giả định khóa quyền sở hữu không hết hạn và không bị cập nhật tùy tiện. `SAME_OWNER` chỉ nói cùng chủ sở hữu, **không chứng minh đây là cùng request**: muốn replay đúng kết quả phải đối chiếu thêm request ID và fingerprint trong ledger phù hợp. Cần cơ chế riêng cho thay đổi username và giải phóng ownership. `JedisPool` dùng chung; resource `Jedis` phải được trả lại pool.

### 6.3. Lua giúp phân xử và trả kết quả trong cùng một bước

Nếu cần một quyết định `CREATED / REPLAY / TAKEN` nguyên tử trên **một key Redis**, dùng Lua script:

~~~lua
-- KEYS[1]: key đã validate, ARGV[1]: ownerId đã xác thực.
local current = redis.call("GET", KEYS[1])
if current then
    if current == ARGV[1] then
        return 2  -- cùng owner; chưa xác minh request ID/payload
    end
    return 0      -- đã có owner khác
end
redis.call("SET", KEYS[1], ARGV[1])
return 1          -- owner mới được ghi
~~~

Script chạy tuần tự với lệnh khác trên Redis server đang sở hữu key. Trên Redis Cluster, nếu script truy cập **nhiều key**, chúng phải được định tuyến cùng hash slot theo quy tắc Cluster. Script không tự cung cấp transaction giữa Redis và MongoDB/Neo4j.

**Độ bền và failover:** Redis có thể replicate bất đồng bộ; một `OK` từ primary không tự là bằng chứng uniqueness được bảo toàn qua mọi failover hoặc sự cố mất dữ liệu. `WAIT` có thể tăng mức chờ replica nhận ghi, nhưng không biến Redis thành một giao thức commit đồng thuận bảo đảm bất biến toàn cục trong mọi trường hợp. Không dùng claim Redis không bền vững làm trọng tài duy nhất cho tiền, tồn kho hoặc định danh quan trọng khi nghiệp vụ không chấp nhận mất quyết định.

### 6.4. Distributed lock và vấn đề chủ khóa cũ quay lại

Giả sử ứng dụng dùng `SET lock:resource token NX PX 30000` để chỉ một worker xử lý tài nguyên:

~~~text
t0: Worker A lấy lease 30 giây, bắt đầu tác vụ.
t1: A bị pause do GC hoặc network; lease hết hạn.
t2: Worker B lấy lease mới và ghi dữ liệu.
t3: A tiếp tục chạy, vẫn tưởng mình đang giữ lock, và ghi dữ liệu cũ.
~~~

Đây là lý do **lock lease không phải điều kiện đủ cho tính đúng đắn của dữ liệu**. Xóa lock cũng cần kiểm tra token của chính người giữ, không gọi `DEL` mù quáng. Với dữ liệu quan trọng, dùng **fencing token tăng đơn điệu được nơi ghi kiểm tra**, hoặc cập nhật điều kiện/CAS tại database có thẩm quyền, để worker A mang token cũ không thể ghi sau B. Token tăng đơn điệu phải đến từ cơ chế có bảo đảm nhất quán/độ bền phù hợp; `INCR` ở một Redis failover có mất ghi không tự là bảo đảm tuyệt đối.

## 7. Cassandra: LWT `IF NOT EXISTS` phân xử trên primary key

### 7.1. Primary key cần đại diện cho khóa duy nhất

Cassandra có thể dùng **lightweight transaction (LWT)** cho conditional writes. Với username chỉ duy nhất **theo tenant**, thiết kế một bảng claim theo đúng khóa logic:

~~~sql
CREATE TABLE username_claims (
    tenant_id uuid,
    username_canonical text,
    user_id uuid,
    request_id uuid,
    fingerprint text,
    PRIMARY KEY ((tenant_id, username_canonical))
);
~~~

Mỗi cặp `(tenant_id, username_canonical)` là một partition/key claim. Cần bảo đảm tất cả contender muốn chiếm **cùng giá trị** đi vào **cùng khóa đã chuẩn hóa**. Nếu một writer dùng `"Minh"` còn writer khác dùng `"minh"`, chúng nằm ở hai khóa Cassandra khác nhau dù nghiệp vụ muốn coi là một.

~~~sql
INSERT INTO username_claims (
    tenant_id, username_canonical, user_id, request_id, fingerprint
) VALUES (?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

LWT sử dụng quy trình đồng thuận cho conditional update trên phạm vi dữ liệu hỗ trợ; một contender nhận `[applied] = true`, contender khác nhận `false` hoặc lỗi cạnh tranh/timeout cần xử lý. **Thời điểm được chọn thắng thuộc kết quả conditional write đã được xác nhận**, không phải kết quả `SELECT` kiểm tra trước.

### 7.2. Java Driver 4.x: kiểm tra `wasApplied()`

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

import java.util.UUID;

public final class CassandraNameClaim {
    private final CqlSession session;
    private final PreparedStatement insertIfAbsent;

    public CassandraNameClaim(CqlSession session) {
        this.session = session;
        this.insertIfAbsent = session.prepare(
                "INSERT INTO username_claims " +
                "(tenant_id, username_canonical, user_id, request_id, fingerprint) " +
                "VALUES (?, ?, ?, ?, ?) IF NOT EXISTS");
    }

    public boolean attempt(
            UUID tenantId,
            String canonicalName,
            UUID userId,
            UUID requestId,
            String fingerprint
    ) {
        var statement = insertIfAbsent.bind(
                tenantId, canonicalName, userId, requestId, fingerprint)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

        ResultSet result = session.execute(statement);
        return result.wasApplied();
    }
}
~~~

Ví dụ sử dụng `LOCAL_QUORUM` và `LOCAL_SERIAL` với giả định cluster, datacenter và replication được cấu hình phù hợp; việc chọn mức consistency phải được kiểm chứng theo phạm vi yêu cầu, đặc biệt khi có client ở nhiều datacenter. `false` có nghĩa claim không được áp dụng, **không nói** nó thuộc đúng request cũ hay owner khác. Service nên truy vấn lại hàng hiện có, đối chiếu `requestId` và fingerprint để phân loại `REPLAY`/`TAKEN`. Nếu lệnh timeout, không được suy ra `wasApplied=false`: kết quả commit vẫn có thể chưa rõ.

### 7.3. Giới hạn phạm vi của LWT

LWT trên bảng `username_claims` không tự tạo transaction nhiều partition giữa claim và bảng `users_by_id`. Nếu claim thành công rồi ghi hồ sơ ở bảng khác thất bại, claim có thể bị “mồ côi”. Cần quy trình có trạng thái (claim `PENDING/ACTIVE` theo mô hình được bảo vệ), retry idempotent, xác nhận hoàn tất và đối soát/giải phóng có điều kiện.

**Không tùy tiện xóa claim khi timeout:** một worker khác có thể đã hoàn tất dùng claim đó. Nếu phải giải phóng, dùng điều kiện owner/version tương ứng thay vì `DELETE` vô điều kiện.

Trong Cassandra, `IF NOT EXISTS` cũng không tự tạo uniqueness cho một `username` nếu primary key của bảng còn có thành phần `day` hoặc `event_time` thay đổi. Để có global unique theo tenant, tất cả write claim phải đi qua cùng khóa logic; các projection theo thời gian không được dùng làm nơi phân xử danh tính.

## 8. Neo4j: uniqueness constraint mới là hàng rào, `MERGE` không phải lời hứa đầy đủ

### 8.1. Constraint cho node có business key

Trong Neo4j 5, khai báo composite uniqueness:

~~~cypher
CREATE CONSTRAINT user_name_unique IF NOT EXISTS
FOR (u:User)
REQUIRE (u.tenantId, u.usernameCanonical) IS UNIQUE;
~~~

Constraint bảo vệ hai node `:User` không có cùng cặp giá trị **khi các property được xác định**. Nếu nghiệp vụ yêu cầu cả `tenantId` và `usernameCanonical` luôn tồn tại, cần thêm validation và ràng buộc existence phù hợp edition/phiên bản; uniqueness constraint trên property không thay thế kiểm tra bắt buộc.

Tạo user với tham số:

~~~cypher
CREATE (u:User {
  tenantId: $tenantId,
  usernameCanonical: $usernameCanonical,
  userId: $userId,
  requestId: $requestId
})
RETURN u.userId AS userId;
~~~

Hai transaction cùng tạo cặp `(tenantId, usernameCanonical)`: constraint ngăn cả hai cùng **commit thành công** dưới cùng khóa. Người thua nhận lỗi constraint/transaction conflict phù hợp; service phải đọc lại owner và quyết định trả `REPLAY` hay `USERNAME_TAKEN`. Không suy ra thứ tự thắng từ lúc query được gửi.

### 8.2. `MERGE` và tranh chấp

~~~cypher
MERGE (u:User {
  tenantId: $tenantId,
  usernameCanonical: $usernameCanonical
})
ON CREATE SET u.userId = $userId
RETURN u.userId AS userId;
~~~

`MERGE` diễn tả “tìm hoặc tạo mẫu”; với concurrency, tính duy nhất cần **constraint/index phù hợp**, xử lý lỗi và transaction đúng phạm vi. Không mặc định `MERGE` tự ngăn mọi node/relationship trùng trong graph khi thiếu constraint hoặc khi mẫu match phức tạp.

Nếu yêu cầu A sở hữu tên đã có, `MERGE` có thể trả `userId` của A cho B. **Không được coi như B đăng ký thành công.** Phải đối chiếu chủ sở hữu, ngữ cảnh tenant và request ID. Nếu dùng `ON MATCH SET attempts = attempts + 1`, việc retry vẫn làm thay đổi dữ liệu; muốn idempotency cần thêm hợp đồng riêng.

### 8.3. Transaction callback có thể được thực thi lại

Trong Neo4j Java Driver, callback `session.executeWrite(tx -> ...)` được driver retry với một số lỗi transient. Do đó:

~~~java
// Mã minh họa phạm vi; createUserTx phải do ứng dụng triển khai.
try (var session = driver.session()) {
    String userId = session.executeWrite(tx -> {
        // Chỉ thao tác Neo4j, cùng request ID và tham số ổn định.
        return createUserTx(tx, tenantId, canonicalName, requestId);
    });
    // Phát notification bằng outbox/worker có idempotency riêng.
    return userId;
}
~~~

Không tạo email, thanh toán hay lời gọi HTTP bên ngoài **bên trong** callback nếu không có cơ chế idempotency độc lập. Lỗi uniqueness mang nghĩa business conflict không nhất thiết là transient để driver tự retry; code cần phân biệt chúng thay vì nuốt hết exception rồi thử vô hạn.

Nếu yêu cầu uniqueness của **relationship** (ví dụ một thành viên chỉ có một cạnh tham gia nhóm), thiết kế quan hệ hoặc thực thể claim với khóa xác định và constraint phù hợp; đừng giả định unique property của node tự ngăn mọi cạnh trùng.

## 9. So sánh trực tiếp: ai là trọng tài và khi nào có thể nói “thắng”?

| Hệ | Phân xử ở đâu? | Dấu hiệu thành công | Giới hạn/đánh đổi |
|---|---|---|---|
| **MongoDB** | Unique index, cập nhật có điều kiện hoặc transaction commit ở phạm vi hỗ trợ | Insert/transaction được xác nhận hoặc `modifiedCount=1` cho bộ lọc điều kiện phù hợp | Sharding yêu cầu thiết kế unique index phù hợp; timeout/unknown commit, retry, xung đột transaction |
| **Redis** | Lệnh nguyên tử `SET NX` / Lua trên primary giữ key | `OK` / script trả tạo mới tại primary | Failover và persistence có thể ảnh hưởng độ bền; TTL/lease hết hạn; không commit chung DB khác |
| **Cassandra** | LWT conditional write trên primary key/phạm vi hỗ trợ | `[applied]=true` được xác nhận | Latency LWT, phạm vi key/partition, multi-DC/consistency; không transaction nhiều projection |
| **Neo4j** | Uniqueness constraint và transaction commit | Transaction tạo thực thể hợp lệ được commit | `MERGE` không thay constraint; callback retry; quan hệ và constraint phải được mô hình hóa |

**Điểm chung:** hai contender phải tranh chấp **cùng một khóa do nơi có thẩm quyền nhận diện**. Nếu các contender ghi vào hai partition, hai cluster độc lập, hai Redis primary tách rời hoặc hai giá trị canonical khác nhau, chúng không có một điểm phân xử chung. Khi ấy cần thiết kế lại ownership, không chỉ tăng số retry.

## 10. Giao dịch, idempotency và request lặp lại

### 10.1. Một người thắng, nhưng HTTP response có thể bị mất

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Java API
    participant DB as Kho dữ liệu gốc
    C->>S: POST /users, requestId=K1
    S->>DB: INSERT unique(username), requestId=K1
    DB->>DB: COMMIT thành công
    DB--xS: Phản hồi bị mất
    S--xC: HTTP timeout
    C->>S: Retry cùng K1
    S->>DB: Tra theo K1, kiểm tra fingerprint
    DB-->>S: Owner đã tồn tại, cùng request
    S-->>C: Trả kết quả tạo user ban đầu
~~~

Nếu server sau timeout tạo UUID `requestId` mới, lần retry có thể bị báo “tên đã bị chiếm” dù người dùng chính là người vừa đăng ký thành công. Nếu code chỉ dựa vào username, có thể nhầm một request **khác** thành retry cùng ý định. Phải giữ key ổn định và so payload/fingerprint:

~~~text
K1 + (tenant=T1, username=minh, email=a@example.com) -> CREATED U-101
K1 + cùng payload đã chuẩn hóa                  -> REPLAY U-101
K1 + (tenant=T1, username=minh, email=b@...)   -> CONFLICT: reused key
K2 + (tenant=T1, username=minh, email=b@...)   -> TAKEN: owner khác
~~~

Lưu `requestId`/fingerprint và kết quả có thẩm quyền **cùng đơn vị nguyên tử với việc chiếm khóa** nếu nghiệp vụ yêu cầu chính xác. Một key Redis tạm thời độc lập với MongoDB transaction không thay thế được điều này.

### 10.2. Transaction không bao trùm bốn database

Giả sử ứng dụng:

1. Chiếm username trong MongoDB.
2. Ghi cache Redis.
3. Thêm bảng tra cứu Cassandra.
4. Tạo node Neo4j.

Không có một transaction của riêng MongoDB tự rollback ba thao tác còn lại. Thiết kế phù hợp thường là **commit quyền sở hữu tại kho gốc**, phát sự kiện bằng outbox/CDC và cập nhật các projection bằng consumer idempotent. Khi các projection chưa bắt kịp, đọc thông tin quyết định uniqueness từ nguồn có thẩm quyền hoặc đường đọc có read barrier; không để cache/projection cũ cho phép claim trùng.

Nếu dữ liệu ở hai kho cùng muốn được xem là nguồn gốc, cần giao thức điều phối/compensation và hợp đồng về kết quả trong tình huống một phần thất bại. Không nên viết “atomic” khi thực tế chỉ là “hai lệnh được gọi liên tiếp”.

## 11. Chi phí cạnh tranh, lựa chọn khóa và hiệu năng

Một khóa duy nhất có **độ tranh chấp cao** không có nghĩa nên bỏ unique constraint. Cần xem bài toán thuộc nhóm nào:

| Tình huống | Cách xử lý có thể cân nhắc | Đánh đổi |
|---|---|---|
| Nhiều người cùng đăng ký tên `minh` | Giữ unique constraint trên key đúng, fail nhanh cho người thua | Đây là tranh chấp thật; không có cách tạo hai owner hợp lệ cùng lúc |
| Mọi lượt thích cùng ghi một counter | Sharded counters/batch nếu tổng có thể trễ; idempotency cho từng lượt thích | Đọc phải merge; số đếm có thể trễ, không dùng cho invariant chính xác nếu thiếu thiết kế |
| Nhiều worker cập nhật cùng version | CAS/optimistic concurrency + backoff có giới hạn | Conflict/retry cao nếu workload cực nóng |
| Khóa lease bị giữ lâu | Giảm thời gian critical section, fencing token và deadline | Thêm trạng thái/điều phối, vẫn phải xét failover |
| Unique index gặp nhiều key khác nhau | Phân bố khóa/shard key thích hợp, kiểm tra khả năng enforce unique | Thay đổi định tuyến, query và overhead index |
| LWT Cassandra trên một key nóng | Giảm số contender, thiết kế request batching/ownership | LWT có chi phí; không nên tách một invariant cần duy nhất thành các khóa độc lập |

**Không tạo 16 bản sao của một username claim để “giảm nóng”**: việc phân tán cùng khóa logic ra 16 partition độc lập khiến 16 người có thể cùng thắng. Với uniqueness, một điểm phân xử nhất quán là **tính năng cần giữ**, còn hiệu năng nên tối ưu ở lượng contender, index, timeout và cách xử lý người thua.

### 11.1. Đo đúng chỉ số

- Số request cùng claim một key, tỉ lệ duplicate/tranh chấp, số request bị từ chối vì uniqueness.
- Thời gian từ bắt đầu claim đến được commit/được trả kết quả; p50/p95/p99, không chỉ trung bình.
- Số transaction conflict, deadlock/lock wait (nếu hệ có), Mongo duplicate key, Cassandra LWT contention và Neo4j constraint violation.
- Redis latency/blocked clients, độ trễ replication, lease hết hạn và số lần owner cũ bị fencing.
- Timeout/unknown outcome, số lần reconcile theo request ID và thời gian trả kết quả đã commit.
- Tỉ lệ claim mồ côi khi phải cập nhật nhiều bảng/kho, độ trễ outbox/projection và số lần bù.

Không đưa canonical username, token hoặc ID nhạy cảm nguyên văn vào metric tag có cardinality cao. Dùng trace/correlation ID và dữ liệu đã giới hạn/ẩn danh theo chính sách.

## 12. Kiểm thử: cố tình tạo cuộc đua thật

### 12.1. Ma trận tối thiểu

| Test | Cách tạo cạnh tranh | Kết quả bắt buộc |
|---|---|---|
| Hai đăng ký cùng tên | Hai HTTP request khác `requestId`, cùng `(tenantId, usernameCanonical)` chạy đồng thời | Đúng **một owner** tại kho có thẩm quyền |
| Tranh chấp khác cách viết | `Minh` và `minh` trong hệ không phân biệt hoa/thường | Cùng canonical key, không tạo hai owner |
| Cùng request được gửi lại | Hai request cùng key/payload | Một hiệu ứng, kết quả replay thích hợp |
| Cùng request key nhưng payload đổi | Một key, hai fingerprint | Không tạo hai hiệu ứng; trả conflict rõ ràng |
| Hai tenant cùng username | Khác `tenantId` | Được phép cùng tên nếu hợp đồng quy định duy nhất theo tenant |
| Mất response sau commit | Chặn phản hồi sau khi database commit | Retry tra lại owner, không kết luận request thất bại |
| MongoDB update version | Hai lệnh với cùng `version=7` | Tối đa một lệnh đổi đúng version, không lost update |
| Redis lock hết hạn | A bị pause quá TTL, B giữ lock mới | A không được ghi đè B khi nguồn kiểm tra fencing/CAS |
| Cassandra LWT | Hai contender `IF NOT EXISTS` cùng primary key | Một applied, bên còn lại not applied/reconcile theo trạng thái thực |
| Neo4j uniqueness | Hai transaction tạo cùng `User(tenant, name)` | Không commit hai node cùng key |
| Multi-store projection lag | MongoDB đã chọn owner, cache/graph chưa đồng bộ | API claim mới không chọn owner khác từ projection cũ |
| Crash giữa claim và profile | Cassandra claim xong nhưng profile chưa tạo | Có luồng phục hồi hoặc bù được kiểm chứng, không tự ý chuyển owner |

### 12.2. Pseudocode kiểm thử đồng thời

~~~java
// Ý tưởng integration test: chạy 2 request trong cùng khoảng thời gian.
var gate = new java.util.concurrent.CountDownLatch(1);
var pool = java.util.concurrent.Executors.newFixedThreadPool(2);
try {
    var a = pool.submit(() -> {
        gate.await();
        return register("TENANT-A", "minh", "K-A");
    });
    var b = pool.submit(() -> {
        gate.await();
        return register("TENANT-A", "minh", "K-B");
    });
    gate.countDown();

    var resultA = a.get();
    var resultB = b.get();

    // Chỉ một request có thể được CREATE.
    // DÙNG DATABASE để xác minh số owner thật, không chỉ status HTTP.
    assertExactlyOneCreated(resultA, resultB);
    assertSingleOwnerAtAuthoritativeStore("TENANT-A", "minh");
} finally {
    pool.shutdownNow();
}
~~~

Đây là mã **minh họa harness**, các hàm `register` và `assert...` cần được triển khai trong integration test. Latch khởi động gần đồng thời chứ không bảo đảm các lệnh đến database cùng một nanosecond; nên chạy nhiều vòng và dùng fault injection. Mock repository đơn luồng không chứng minh được database thật phân xử cạnh tranh đúng.

### 12.3. Bài test phải kiểm tra hậu quả phụ

Ngoài số user hoặc record cuối cùng, hãy kiểm tra **email chào mừng, sự kiện outbox, số đếm tài khoản, quyền cấp phát, dữ liệu graph và cache**. Một trường hợp “unique index vẫn chỉ có một user” chưa chắc đúng nếu cả A và B đều gửi email, trừ quota hoặc cấp token ngoài transaction trước khi biết ai thắng.

## 13. Bài tập với đáp án định hướng

### Bài tập 1 — Pre-check sai ở đâu?

Service làm `findByUsername("minh")`; nếu rỗng thì `insert(user)`. Hai request chạy trên hai instance Java. Vì sao `synchronized` trong service không giải quyết tận gốc?

**Gợi ý:** Lock Java chỉ bảo vệ một instance; hai instance vẫn độc lập. Ngay cả một instance, dữ liệu còn có thể được ghi từ consumer/admin service. Cần unique constraint hoặc conditional write tại nguồn có thẩm quyền, trong đó winner được phân xử nguyên tử.

### Bài tập 2 — Ai thắng trước?

A gửi request lúc `10:00:00.000`; B gửi lúc `10:00:00.003`. B được database xác nhận claim trước; A nhận conflict. Có lỗi không?

**Gợi ý:** Chưa chắc. Không có hợp đồng “client gửi trước sẽ thắng” thì thời điểm client gửi không quyết định winner; mạng, scheduler và commit order mới quyết định phân xử. Nếu nghiệp vụ thật sự yêu cầu thứ tự ưu tiên theo thời gian, phải có cơ chế sequencer/priority có thẩm quyền và chính sách tranh chấp riêng.

### Bài tập 3 — MongoDB index thiếu tenant

Ứng dụng cho phép `"minh"` xuất hiện ở hai tenant khác nhau, nhưng unique index chỉ là `{ usernameCanonical: 1 }`. Chuyện gì xảy ra?

**Gợi ý:** Index sẽ từ chối đăng ký ở tenant thứ hai dù nghiệp vụ cho phép. Sửa thành composite unique key `(tenantId, usernameCanonical)` sau khi kiểm tra dữ liệu và mô hình sharding; mọi đường query/ghi phải dùng tenant scope.

### Bài tập 4 — Redis lock hết hạn

Worker A lấy lock 5 giây, bị dừng 8 giây. Worker B lấy lock mới, ghi version 12. A tiếp tục ghi version 11. Vì sao khóa Redis không đủ và cần gì?

**Gợi ý:** Lease đã hết hạn, A là holder cũ. Nơi ghi cần từ chối phiên bản hoặc fencing token cũ, hoặc sử dụng CAS/version ở nguồn có thẩm quyền. Lock chỉ hạn chế số người đang chạy theo lease, không bảo đảm an toàn cho worker đã bị pause.

### Bài tập 5 — Cassandra primary key sai phạm vi

Claim username được ghi vào bảng `claims_by_day` có khóa `((tenantId, day), usernameCanonical)`. Hôm nay claim `"minh"` đã có; ngày mai người khác claim tên đó. `IF NOT EXISTS` có giữ uniqueness lâu dài không?

**Gợi ý:** Không. Ngày khác là partition/primary key khác nên cả hai có thể áp dụng. Dùng bảng claim có khóa ổn định theo `(tenantId, usernameCanonical)`, giữ vòng đời rõ ràng; bảng theo ngày chỉ là projection nếu cần.

### Bài tập 6 — Neo4j `MERGE` có đủ không?

Code `MERGE (u:User {usernameCanonical:$name})` không có unique constraint, hai transaction cùng chạy và mỗi transaction tăng `registeredCount`. Có bảo đảm chỉ có một người dùng và một lượt tăng?

**Gợi ý:** Không. Tạo ràng buộc danh tính node phù hợp; phân loại constraint conflict, trả owner cũ khi replay và thực hiện bộ đếm/outbox theo một commit có bảo vệ hoặc projection idempotent. `MERGE` không tự biến toàn bộ side effects thành idempotent.

## 14. Checklist áp dụng vào ứng dụng Java

Trước khi khẳng định thiết kế “chỉ một yêu cầu thắng khi tranh chấp”, hãy xác nhận:

1. **Khóa logic đã rõ chưa?** Có tenant, tên chuẩn, operation, request ID và phạm vi vòng đời đúng không?
2. **Ai là nguồn có thẩm quyền?** Cả hai contender có thực sự truy cập cùng cơ chế phân xử không?
3. **Điểm quyết định thắng là gì?** Unique constraint, CAS, `SET NX`, LWT hay transaction commit? Nó bảo đảm điều gì sau failover?
4. **Người thua nhận loại lỗi nào?** Có phân biệt duplicate của chính request và contender khác không?
5. **Timeout sau commit xử lý ra sao?** Có ledger để tra cứu lại và không tạo tác dụng phụ lần hai không?
6. **Những thay đổi phụ có nguyên tử không?** Reservation, quota, counter, outbox, email hay projection có bị cập nhật sai khi chỉ một bên thắng?
7. **Lock/lease có thể hết hạn không?** Worker cũ có bị ngăn bằng fencing/CAS tại nơi ghi không?
8. **Phân vùng và replication có bảo vệ uniqueness như mong muốn không?** Đặc biệt với MongoDB sharding, Redis failover và Cassandra multi-DC.
9. **Đã thử concurrency thực chưa?** Có test hai instance, race, retry, duplicate, failover và dữ liệu cuối ở nguồn không?

**Kết luận:** Duy nhất không phải là kết quả của “kiểm tra xem đã tồn tại chưa” mà là **bất biến được kho có thẩm quyền áp dụng tại điểm phân xử được bảo vệ**. MongoDB sử dụng unique index/cập nhật điều kiện, Redis cung cấp thao tác một key nguyên tử nhưng phải đánh giá độ bền và lease, Cassandra dùng LWT trên khóa phù hợp, còn Neo4j dựa vào constraint và transaction. Cùng với đó, ứng dụng Java phải quản lý idempotency, retry, commit chưa rõ và side effect để người thắng thật sự là người duy nhất được hưởng hiệu ứng nghiệp vụ hợp lệ.
