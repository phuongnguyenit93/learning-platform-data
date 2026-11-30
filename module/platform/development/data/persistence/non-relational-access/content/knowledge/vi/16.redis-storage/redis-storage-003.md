# Thiết kế tên khóa, không gian tên và định danh theo tổ chức

Một service Java lưu trạng thái đơn hàng vào Redis bằng khóa **order:42**. Hệ thống sau đó phục vụ nhiều tổ chức: tổ chức A và B đều có đơn hàng số 42. Nếu service vẫn dùng **order:42**, dữ liệu của hai tổ chức có thể ghi đè nhau. Ngay cả khi bổ sung ID tổ chức, những lỗi khác vẫn xuất hiện: dùng tên tổ chức có thể đổi làm khóa, nối chuỗi thiếu quy tắc khiến hai bộ tham số tạo cùng khóa, xóa nhầm dữ liệu môi trường production, hoặc đặt Redis Cluster hash tag làm mọi dữ liệu của một tenant tập trung vào một shard.

**Tên khóa Redis là một phần của thiết kế dữ liệu và ranh giới truy cập, không chỉ là chuỗi để gọi GET/SET.** Một quy ước tốt phải giúp service xác định rõ dữ liệu thuộc môi trường, hệ thống, tổ chức, loại tài nguyên và phiên bản schema nào; đồng thời kiểm soát kiểu Redis, TTL, truy vấn, phân vùng và khả năng di chuyển dữ liệu.

Bài thuộc chương **Redis lưu trữ** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trong phạm vi học cách ứng dụng Java truy cập NoSQL dạng document, key-value, wide-column và graph với MongoDB, Redis, Cassandra, Neo4j, bài này tập trung vào mô hình key-value của Redis và cách chọn khóa phù hợp cho cache, session, trạng thái nghiệp vụ, chỉ mục ứng dụng và thao tác đọc/ghi an toàn.

Sau bài học, bạn có thể:

- Định nghĩa một **quy ước đặt tên key có version** và áp dụng thống nhất trong Java.
- Phân biệt **organization/tenant ID** với tên hiển thị, user ID và resource ID.
- Mã hóa từng thành phần khóa để ngăn va chạm, ký tự phân tách và pattern injection.
- Giải thích giới hạn của prefix đối với **tenant isolation** và cơ chế Redis ACL.
- Hiểu **hash tags, key slots và CROSSSLOT** trong Redis Cluster mà không tạo hot shard.
- Thiết kế TTL, secondary index, scan, migration, metrics và kiểm thử theo namespace.

## 1. Redis không tự hiểu ý nghĩa của dấu hai chấm trong tên khóa

Redis lưu key dưới dạng chuỗi byte và có nhiều kiểu value như String, Hash, List, Set, Sorted Set, Stream. Các tên như **customer:42** và **session:abc** chỉ là quy ước do ứng dụng đặt ra. Redis không tự suy rằng dấu **:** biểu diễn cây thư mục hoặc ngăn không cho một client đọc key của tenant khác.

Ví dụ:

~~~text
order:42
user:42
session:42
~~~

Ba khóa này khác nhau; nhưng **order:42** chưa nói đơn đó thuộc tổ chức nào, môi trường nào, schema nào. Khi ứng dụng tăng lên nhiều service, cùng một Redis deployment có thể có các consumer ghi trùng tên. Khi đó có thể xuất hiện:

| Lỗi | Kịch bản | Hậu quả |
| --- | --- | --- |
| **Va chạm tenant** | Tổ chức A và B đều ghi order:42 | Dữ liệu có thể bị ghi đè hoặc lộ giữa tenant |
| **Va chạm service** | Service payments và orders đều dùng status:42 | Hai hệ cùng sửa một key không thuộc quyền mình |
| **Va chạm môi trường** | dev và prod dùng chung Redis, key chỉ có order:42 | Test có thể làm thay đổi dữ liệu production |
| **Va chạm kiểu Redis** | Service A dùng SET, B dùng HSET vào cùng key | Lỗi WRONGTYPE hoặc phá cấu trúc dữ liệu |
| **Va chạm phiên bản** | Bản v1 lưu JSON, bản v2 kỳ vọng Hash | Deserialize sai hoặc code cũ ghi đè dữ liệu mới |
| **Nhầm đối tượng** | Dùng tên tổ chức để tạo prefix, tên được đổi | Dữ liệu cũ khó tìm; sinh thêm namespace mới |

**Dấu phân tách chỉ hỗ trợ con người đọc và công cụ scan theo prefix.** Nó không cấp quyền, không tạo collection thực và không tạo transaction.

## 2. Đề xuất cấu trúc khóa và ý nghĩa từng phần

Một mẫu khởi đầu cho hệ đa tổ chức:

~~~text
<application>:<environment>:<service>:<schema-version>:tenant:<tenant-id>:<resource-type>:<resource-id>[:<purpose>]
~~~

Các dấu **<** và **>** trong mẫu biểu diễn chỗ thay giá trị, không phải ký tự thật trong key. Trong bài này sử dụng ký hiệu **lp** cho learning platform; tên thực tế cần ngắn, cố định và được kiểm soát.

Ví dụ minh họa với các ID đã được xác thực là token an toàn:

~~~text
lp:prod:orders:v1:tenant:org-42:order:order-100
lp:prod:orders:v1:tenant:org-42:order:order-100:status
lp:prod:orders:v1:tenant:org-42:idempotency:op-999
lp:prod:identity:v1:tenant:org-42:session:sess-7
lp:staging:orders:v1:tenant:org-42:order:order-100
~~~

Trong code production, **ID động được mã hóa thành token an toàn** thay vì nối trực tiếp như ví dụ hiển thị. Phần tĩnh **lp/prod/orders/v1/tenant/order** không nên lấy tự do từ HTTP request.

| Thành phần | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| **application** | Không gian ứng dụng sở hữu key | Tên ngắn, có tính tổ chức; tránh nhầm với ứng dụng khác |
| **environment** | Môi trường triển khai | Giá trị cấu hình như dev, staging, prod; vẫn ưu tiên Redis deployment tách biệt cho prod |
| **service** | Phạm vi hoặc đội sở hữu dữ liệu | Tên cố định, không theo tên class Java dễ refactor |
| **schema-version** | Phiên bản cách biểu diễn key/value | v1, v2; tăng khi thay đổi không tương thích |
| **tenant-id** | Định danh tổ chức/khách thuê ổn định | Lấy từ ngữ cảnh đã xác thực và được ủy quyền |
| **resource-type** | Loại đối tượng hoặc mục đích lưu | order, cart, session, idempotency, quota, index |
| **resource-id** | Định danh bản ghi trong phạm vi định nghĩa | Canonical ID; không dùng tên hiển thị thay ID |
| **purpose** | Phần bổ sung khi cùng đối tượng có nhiều key | status, lock, metadata, attempts; chỉ thêm khi có nhu cầu |

Mẫu này là **một hợp đồng do team chọn**, không phải cú pháp Redis bắt buộc. Có thể thay thứ tự các thành phần, nhưng phải thống nhất và có kiểm thử. Nếu có yêu cầu scan tất cả dữ liệu của một tenant, đặt tenant-id ở vị trí cố định và chuẩn bị phương án liệt kê, thay vì ghép prefix tùy chỗ.

### Có phải lúc nào cũng cần đủ tám phần?

Không. Một hệ nhỏ dùng Redis chỉ làm cache có thể chọn **app:env:tenant:type:id**. Tuy nhiên nên giữ đủ thông tin cần để tránh đụng tên trong deployment thực. Một số key có phạm vi toàn hệ, ví dụ cấu hình feature flag dùng chung; chúng có thể thuộc namespace **global** riêng, không giả mạo tenantId như giá trị **all**.

**Nguyên tắc:** mỗi key phải có một **owner**, một loại dữ liệu, một chính sách TTL và một cách tạo/tìm/xóa có thể xác minh.

## 3. Định danh theo tổ chức: tenant ID không phải tên tổ chức

Trong hệ multi-tenant, ít nhất bốn loại ID có thể cùng xuất hiện:

| Loại | Ví dụ | Có nên làm namespace tenant? |
| --- | --- | --- |
| **Organization ID / tenant ID** | org-42, UUID đã cấp | Có, nếu bất biến và duy nhất theo hợp đồng |
| **Organization display name** | Công ty A, Company A | Không: có thể trùng, đổi tên, mang PII hoặc ký tự đặc biệt |
| **User ID** | user-900 | Chỉ là định danh user, **không** thay thế tenant ID |
| **Resource ID** | order-100 | Phải được đặt trong đúng phạm vi tenant, trừ khi thật sự duy nhất toàn cục |

Một user có thể thuộc nhiều tổ chức. Khi user chuyển workspace từ **org-A** sang **org-B**, service phải lấy **active tenant** từ ngữ cảnh đã được server xác thực/ủy quyền chứ không dùng tenantId lấy tùy ý từ query parameter.

~~~mermaid
flowchart TD
    U["HTTP request đã xác thực"] --> A["Kiểm tra membership và active organization"]
    A --> T["TenantContext: orgId đã được cho phép"]
    T --> K["RedisKeyFactory"]
    I["Resource ID từ nghiệp vụ"] --> K
    K --> R["Redis key có namespace tenant"]
    X["Tên tổ chức do client nhập"] -.->|"Không dùng làm tenant identity"| K
~~~

### Tại sao cần ID ổn định?

Nếu tên hiển thị đổi từ **Acme Ltd** thành **Acme Vietnam**, mọi key dựa trên tên mới sẽ khác key cũ. Hệ thống có thể đọc hụt cache, tạo state trùng hoặc để lại dữ liệu không thể tìm theo logic mới. Với tenantId bất biến, đổi tên công ty không làm đổi namespace.

Ngay cả khi resourceId là UUID, prefix tenant vẫn có giá trị về **quản trị, xóa dữ liệu theo tổ chức, quan sát và giới hạn quyền**. Một UUID duy nhất toàn cục không tự cung cấp mọi thuộc tính của multi-tenancy.

### Tenant ID phải có một nguồn sự thật

Đặt cùng một ID được cấp từ hệ quản lý tổ chức vào MongoDB, Redis, Cassandra hoặc Neo4j nếu các hệ cùng cần tham chiếu tenant; nhưng kiểm tra **mục đích và cách lưu** riêng từng engine. Không suy tenantId từ một đoạn text của displayName hoặc email domain, vì những giá trị này không phải khóa nghiệp vụ bền vững.

## 4. Mã hóa thành phần để ngăn key collision và pattern injection

Nối chuỗi trực tiếp có thể làm hai bộ tham số tạo cùng key:

~~~text
tenant = "a:b", orderId = "c"
tenant = "a",   orderId = "b:c"

Nếu key = "tenant:" + tenant + ":" + orderId
thì cả hai có thể thành "tenant:a:b:c".
~~~

Các ký tự **:**, **{**, **}**, **\***, **?**, khoảng trắng, Unicode và ký tự điều khiển còn tạo rủi ro khi dùng tên key trong Redis Cluster hash tags, SCAN MATCH hoặc log. Đừng cố sửa vấn đề chỉ bằng cách thay mọi dấu **:** thành dấu gạch dưới: phép thay thế đó cũng có thể tạo va chạm giữa dữ liệu gốc khác nhau.

Một cách đơn giản là **mã hóa mỗi thành phần động riêng lẻ bằng Base64 URL-safe không padding** trên byte UTF-8:

~~~text
Tenant ID --UTF-8--> bytes --Base64 URL-safe--> token tenant
Order ID  --UTF-8--> bytes --Base64 URL-safe--> token order

prefix tĩnh + token tenant + prefix loại + token order
~~~

Điều này giữ khả năng phân biệt byte của các ID, không còn dấu phân tách hoặc glob wildcard từ đầu vào. Nó **không phải mã hóa bảo mật**: Base64 có thể giải ngược và không che giấu PII.

### Chuẩn hóa đầu vào trước khi encode

Hãy chốt quy tắc cho mỗi loại ID:

- Tenant ID dùng UUID chuẩn hoặc một ID bất biến có cú pháp được kiểm soát.
- ID phân biệt chữ hoa/chữ thường hay không? **"Abc"** và **"abc"** có phải một đối tượng không?
- Có được loại bỏ khoảng trắng đầu/cuối, chuẩn hóa Unicode hoặc chuyển chữ thường không? Chỉ làm khi **domain contract** quy định; không tự đổi ID đã được cấp hợp lệ.
- Có giới hạn độ dài byte để tránh key quá dài hoặc lạm dụng bộ nhớ không?
- ID rỗng, null, có ký tự điều khiển hoặc sai định dạng phải được từ chối ngay ở boundary.

**Mã hóa khóa không tự chuẩn hóa danh tính.** Nếu một hệ dùng tenant ID chữ thường còn hệ khác lưu nguyên chuỗi chữ hoa, chúng vẫn có thể tạo hai namespace khác nhau dù cùng sử dụng Base64.

## 5. Java: xây dựng RedisKeyFactory tập trung

Không rải thao tác nối key trong controller, service, repository và job. Hãy đưa quy tắc vào một thành phần được kiểm thử; code nghiệp vụ không nên tự viết **"tenant:" + tenantId** mỗi nơi một kiểu.

Ví dụ Java 17+:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Objects;

public final class RedisKeyFactory {
    private static final int MAX_DYNAMIC_BYTES = 128;
    private final String prefix;

    public RedisKeyFactory(
            String application,
            String environment,
            String service,
            int schemaVersion) {

        if (schemaVersion < 1 || schemaVersion > 99) {
            throw new IllegalArgumentException("schemaVersion không hợp lệ");
        }
        this.prefix = fixed(application)
            + ":" + fixed(environment)
            + ":" + fixed(service)
            + ":v" + schemaVersion;
    }

    public String order(String tenantId, String orderId) {
        return orderPrefix(tenantId) + segment(orderId);
    }

    public String orderPrefix(String tenantId) {
        return prefix + ":tenant:" + segment(tenantId) + ":order:";
    }

    public String idempotency(String tenantId, String operationId) {
        return prefix + ":tenant:" + segment(tenantId)
            + ":idempotency:" + segment(operationId);
    }

    public String session(String tenantId, String sessionId) {
        return prefix + ":tenant:" + segment(tenantId)
            + ":session:" + segment(sessionId);
    }

    private static String fixed(String value) {
        Objects.requireNonNull(value, "fixed segment");
        if (!value.matches("[a-z][a-z0-9-]{0,31}")) {
            throw new IllegalArgumentException(
                "Prefix tĩnh chỉ chứa chữ thường, số và dấu -");
        }
        return value;
    }

    private static String segment(String value) {
        Objects.requireNonNull(value, "dynamic segment");
        if (value.isBlank()) {
            throw new IllegalArgumentException("ID không được rỗng");
        }

        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        if (bytes.length > MAX_DYNAMIC_BYTES) {
            throw new IllegalArgumentException("ID quá dài");
        }
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(bytes);
    }
}
~~~

**Giải thích thiết kế:**

- Prefix tĩnh chỉ nhận cấu hình triển khai do hệ thống quản lý, không nhận giá trị tự do từ request.
- Mọi ID động được encode theo cùng một cách; ký tự **:**, **{**, **}**, **\*** từ dữ liệu người dùng không thể chen vào cấu trúc key.
- **orderPrefix(tenantId)** được tập trung để các tác vụ duyệt/chỉ mục dùng cùng quy ước.
- **MAX_DYNAMIC_BYTES** chặn key quá dài; đây là ví dụ cần điều chỉnh theo định dạng ID thật, không phải giới hạn Redis bắt buộc.
- Mã này coi ID đầu vào đã ở **dạng canonical**. Nếu domain có các biến thể định danh tương đương, validate/normalize ở boundary có hợp đồng rõ ràng trước khi gọi factory.
- Version là **phiên bản biểu diễn key/value**, không phải version binary của Redis server.

Ví dụ sử dụng:

~~~java
RedisKeyFactory keys =
    new RedisKeyFactory("lp", "prod", "orders", 1);

String orderKey = keys.order("org-42", "order-100");
String idemKey = keys.idempotency("org-42", "op-999");

System.out.println(orderKey);
System.out.println(idemKey);
// Token động là Base64 URL-safe, không chứa ':' do dữ liệu đưa vào.
~~~

Không nên giữ **orderKey** như một bí mật truy cập. Hình dạng key có thể quan sát được bởi vận hành hoặc client Redis có quyền. Bảo mật phải nằm ở authentication/authorization, network policy và cấu hình Redis, không phải ở việc “đoán tên key khó”.

## 6. Dùng StringRedisTemplate với khóa đã xây dựng

Giả sử service lưu trạng thái tạm trong Redis, còn MongoDB là nguồn dữ liệu chính cho order. Java service có thể sử dụng **StringRedisTemplate** được Spring quản lý:

~~~java
import java.time.Duration;
import java.util.Optional;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class OrderStatusCache {
    private final StringRedisTemplate redis;
    private final RedisKeyFactory keys;

    public OrderStatusCache(
            StringRedisTemplate redis, RedisKeyFactory keys) {
        this.redis = redis;
        this.keys = keys;
    }

    public void put(
            String tenantId, String orderId, String status) {
        redis.opsForValue().set(
            keys.order(tenantId, orderId),
            status,
            Duration.ofMinutes(15)
        );
    }

    public Optional<String> find(
            String tenantId, String orderId) {
        return Optional.ofNullable(
            redis.opsForValue().get(keys.order(tenantId, orderId))
        );
    }

    public boolean invalidate(
            String tenantId, String orderId) {
        return Boolean.TRUE.equals(
            redis.delete(keys.order(tenantId, orderId))
        );
    }
}
~~~

Đây là cache với TTL. **Không dùng Redis key có prefix tenant để thay thế bước kiểm tra quyền truy cập tổ chức**. Caller phải nhận tenantId từ ngữ cảnh đã được kiểm chứng, rồi adapter mới xây dựng key. Nếu application chấp nhận tenantId không được ủy quyền từ client, kẻ tấn công vẫn có thể đọc key của tenant khác thông qua service.

Ngoài ra, khi xóa cache trả **false**, điều đó có thể chỉ nghĩa là key không tồn tại. Không mặc định đây là lỗi nghiêm trọng của nghiệp vụ nếu cache miss là điều cho phép.

### 6.1. Create-if-absent cho khóa idempotency

Ví dụ dùng thao tác **SET NX có TTL** thông qua Spring Data Redis:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class IdempotencyMarker {
    private final StringRedisTemplate redis;
    private final RedisKeyFactory keys;

    public IdempotencyMarker(
            StringRedisTemplate redis, RedisKeyFactory keys) {
        this.redis = redis;
        this.keys = keys;
    }

    public boolean firstSeen(
            String tenantId, String operationId) {
        Boolean created = redis.opsForValue().setIfAbsent(
            keys.idempotency(tenantId, operationId),
            "IN_PROGRESS",
            Duration.ofMinutes(10)
        );
        return Boolean.TRUE.equals(created);
    }
}
~~~

**setIfAbsent(key, value, Duration)** giúp đặt marker và TTL dưới thao tác Redis phù hợp, tránh khoảng hở giữa **SETNX** và **EXPIRE**. Tuy nhiên marker này **chưa phải** cơ chế exactly-once hoàn chỉnh:

- Nếu xử lý nghiệp vụ chưa xong nhưng marker hết TTL, request trùng có thể được chạy lại.
- Nếu marker được ghi xong nhưng service crash trước khi ghi đơn hàng, client có thể bị chặn dù chưa có kết quả.
- Nếu Redis mất dữ liệu/eviction, marker không còn; dữ liệu nguồn chính vẫn phải có idempotency/uniqueness thích hợp.
- Cần lưu kết quả/operationId trong nguồn dữ liệu có transaction phù hợp nếu nghiệp vụ yêu cầu chống lặp chắc chắn.

Do đó đặt namespace chính xác chỉ là **điều kiện cần**. Mức bảo đảm còn phụ thuộc cách ghi giá trị, transaction, TTL và recovery.

## 7. Một key nên có một kiểu dữ liệu và một owner

Redis trả **WRONGTYPE** khi một lệnh không phù hợp với kiểu value đang lưu, ví dụ **HGETALL** trên String.

~~~text
lp:prod:orders:v1:tenant:<t>:order:<id>           -> String chứa trạng thái
lp:prod:orders:v1:tenant:<t>:order-hash:<id>      -> Hash chứa field
lp:prod:orders:v1:tenant:<t>:order-index         -> Sorted Set
~~~

**<t>** và **<id>** trong ví dụ là placeholder cho các token được encode. Phần loại resource như **order**, **order-hash**, **order-index** cần cố định. Không sử dụng cùng một key cho cả String và Hash chỉ vì hai phiên bản ứng dụng dùng serializer khác nhau.

| Loại dữ liệu | Redis command thường gặp | Tên resource nên phản ánh |
| --- | --- | --- |
| String | GET, SET, SET NX | status, token, cache-value |
| Hash | HGET, HSET, HGETALL | profile, metadata |
| Set | SADD, SMEMBERS, SSCAN | index-members, membership |
| Sorted Set | ZADD, ZRANGE, ZRANGEBYSCORE | timeline, leaderboard, index-time |
| List | LPUSH, LPOP, LRANGE | queue-like list khi phù hợp |
| Stream | XADD, XREADGROUP | event-stream, consumer-group scope |

**Tên kiểu Redis không đảm bảo serializer tương thích.** Nếu một service viết JSON còn một service khác đọc theo Jackson class khác, cả hai vẫn đang dùng String nhưng có thể deserialize lỗi. Version schema/value, owner và contract xử lý phải được xác định.

### Chọn một hay nhiều key cho một entity

Có thể lưu trạng thái/order metadata vào **một Hash** để các field có cùng vòng đời, hoặc chia thành các String key theo mục đích. Redis TTL áp cho **key**, không cho từng field Hash theo cách mặc định giống một hàng database. Nếu các field có TTL khác nhau, thiết kế nhiều key có thể phù hợp hơn; nhưng lại cần xem atomicity khi cập nhật nhiều key.

**Không tối ưu bằng cách chia nhỏ mọi field thành một key**: key name có overhead bộ nhớ và tăng số thao tác. Đo kích thước payload, số key, đường truy cập, TTL và chi phí cập nhật trên workload thật.

## 8. Redis Cluster: prefix không tự quyết định hash slot

Trong Redis Cluster, key được phân vào **hash slot** theo thuật toán CRC16 với tổng cộng **16.384 slot**. Prefix đẹp không có nghĩa các key cùng tenant sẽ nằm chung node. Redis hỗ trợ **hash tag**: khi tên key chứa cặp **{...}** hợp lệ, phần bên trong dấu ngoặc được dùng để tính slot theo quy tắc hash tag.

Ví dụ, hai key:

~~~text
lp:prod:orders:v1:{tenant:org42:order:100}:status
lp:prod:orders:v1:{tenant:org42:order:100}:metadata
~~~

có cùng nội dung hash tag nên được phân cùng slot. Điều này có ích khi muốn dùng một thao tác nhiều key có yêu cầu cùng slot (ví dụ transaction/script trong Redis Cluster).

Ngược lại:

~~~text
lp:prod:orders:v1:tenant:org42:order:100:status
lp:prod:orders:v1:tenant:org42:order:100:metadata
~~~

không có lý do đảm bảo cùng slot chỉ vì hai key có chung prefix; một script nhiều key hoặc lệnh nhiều key có thể gặp lỗi **CROSSSLOT**.

### 8.1. Chọn phạm vi hash tag đúng mức

| Hash tag | Tác dụng | Nhược điểm |
| --- | --- | --- |
| **{tenant:<t>}** | Mọi key của tenant được đẩy về một slot | Tenant lớn có thể tạo **hot slot/hot shard** và hạn chế mở rộng |
| **{tenant:<t>:order:<id>}** | Các key của cùng một order ở chung slot | Khó thao tác nguyên tử giữa các order khác nhau |
| **{session:<id>}** | Các key cùng session ở chung slot | Nếu ID không bao tenant, phải kiểm soát va chạm/tenant scope trong toàn tên và ý nghĩa tag |
| Không hash tag | Redis tự phân phối dựa trên toàn tên key | Không đảm bảo multi-key operation nằm cùng slot |

**Không mặc định chọn {tenantId} cho mọi key.** Với một tenant có hàng triệu order, việc dồn toàn bộ vào một slot có thể khiến một shard quá tải trong khi các shard khác nhàn rỗi. Hãy chọn độ hạt đủ nhỏ để phục vụ thao tác cần nguyên tử, ví dụ theo **aggregate/order**.

### 8.2. Java tạo hai key cùng slot theo aggregate

Có thể bổ sung một builder riêng cho nhóm key cần cùng slot:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class RedisOrderClusterKeys {
    private static String enc(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("ID rỗng");
        }
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }

    private static String base(String tenantId, String orderId) {
        String t = enc(tenantId);
        String o = enc(orderId);
        String tag = "{tenant:" + t + ":order:" + o + "}";
        return "lp:prod:orders:v2:tenant:" + t + ":" + tag;
    }

    public static String status(String tenantId, String orderId) {
        return base(tenantId, orderId) + ":status";
    }

    public static String metadata(String tenantId, String orderId) {
        return base(tenantId, orderId) + ":metadata";
    }
}
~~~

Đây là ví dụ về **co-location**; code ứng dụng nên lấy prefix tĩnh từ cấu hình/factory chung thay vì hard-code **prod**. Hai key cùng một order dùng cùng tag nên chung slot; còn mỗi order khác thường phân phối sang slot khác.

**Lưu ý:** nội dung hash tag trong Redis là phần được hash theo thuật toán cụ thể, không phải cơ chế phân quyền. Lệnh nhiều key vẫn cần kiểm tra dữ liệu và quyền. Các thao tác chéo slot có thể không thực hiện được trong một script/transaction Redis Cluster; khi nghiệp vụ đòi hỏi giao dịch giữa các order khác slot, hãy xem lại mô hình dữ liệu hoặc workflow.

## 9. Namespace không phải tường bảo mật giữa các tổ chức

Một client Redis có quyền gọi GET với key của tenant B vẫn có thể đọc được key đó nếu policy Redis cho phép. Prefix **tenant:A** không tự khiến Redis kiểm tra “người dùng này thuộc A”.

Thiết kế nhiều lớp:

1. **Application authorization:** service xác thực người dùng và membership, chọn đúng tenantId tại server.
2. **Key factory:** bắt buộc có tenantId đã được xác minh, không nhận nguyên một key tùy ý từ HTTP.
3. **Redis access policy:** cấp credential/quyền tối thiểu cho service, hạn chế command và key pattern khi phù hợp.
4. **Network/deployment isolation:** môi trường hoặc tổ chức có yêu cầu cao có thể cần Redis instance/cluster riêng.
5. **Audit và observability:** phát hiện truy cập bất thường, lỗi tenant mismatch và xóa/scan trái phạm vi.

Redis ACL có khả năng giới hạn command và mẫu key theo credential trong các phiên bản hỗ trợ; ví dụ mô hình **key pattern** có thể dùng một prefix service cụ thể. Tuy nhiên Redis ACL **không tự ánh xạ access token của HTTP user tới tenantId**, trừ khi ứng dụng và kiến trúc credential thật sự thiết kế như vậy.

Nếu **một Redis credential dùng chung cho toàn service** và pattern cho phép mọi tenant, Redis không thể phân biệt request của tenant A hay B ở tầng Redis. Khi đó bảo vệ tenant chủ yếu nằm ở application boundary. Với dữ liệu nhạy cảm hoặc yêu cầu phân tách pháp lý, cần đánh giá triển khai tách biệt, mã hóa, quản lý khóa và kiểm toán thay vì dựa vào prefix.

### Đừng đặt bí mật/PII vào key

Redis key có thể xuất hiện trong log, công cụ quản trị, memory diagnostics, backup hoặc telemetry. Không dùng nguyên email, số điện thoại, access token, OTP hoặc mật khẩu làm một đoạn key. **Base64 không ẩn nội dung**.

Ưu tiên opaque ID được sinh ngẫu nhiên có ý nghĩa duy nhất. Nếu bắt buộc dẫn xuất từ thông tin nhạy cảm, cân nhắc **HMAC bằng khóa do hệ thống quản lý** thay cho hash đơn giản dễ dò; lưu ý cách xoay HMAC secret và migration key. Không xem việc băm tên key là thay thế cơ chế mã hóa/ủy quyền dữ liệu.

## 10. TTL và vòng đời gắn với từng namespace

Key naming phải đi kèm **chính sách hết hạn**, không để mặc định mọi key sống mãi:

| Nhóm key | Ví dụ | Chính sách tham khảo |
| --- | --- | --- |
| Cache trạng thái order | order:<id> | TTL hữu hạn, có invalidation khi source đổi |
| Session đăng nhập | session:<id> | Idle TTL + hard expiry/revoke theo chính sách bảo mật |
| Idempotency marker | idempotency:<op> | TTL có chủ đích; nguồn chính vẫn chống trùng |
| Distributed lock | lock:<id> | Lease/TTL, token chủ sở hữu và quy tắc release an toàn |
| Secondary index ứng dụng | order-index | Vòng đời phù hợp với dữ liệu thành viên, quy trình reconcile |
| Cấu hình hệ thống | config:<id> | Có thể không expire nếu đã xác định owner và cleanup |

Hai nguyên tắc:

- **SET** ghi đè giá trị Redis thường làm mất TTL hiện có nếu không dùng tùy chọn TTL hoặc **KEEPTTL** phù hợp. Một tác vụ sửa value có thể vô tình biến key tạm thành key không bao giờ hết hạn.
- **Eviction** do thiếu bộ nhớ có thể xóa cache trước thời hạn; TTL không phải cam kết dữ liệu sống đến deadline. Tính bền vững còn phụ thuộc AOF/RDB, replication và failover.

Với session/token, đường đọc cần kiểm tra deadline/revoke theo chính sách, không chỉ dựa vào tên key. Với cache, hãy chấp nhận cache miss và có cách tái tạo từ nguồn dữ liệu chính.

### Tách namespace trong migration và cleanup

**v1** và **v2** có thể cùng tồn tại trong một thời gian. Nếu TTL của key mới không phù hợp, old key có thể sống quá lâu. Một kế hoạch xóa namespace cũ cần ghi rõ khoảng giữ, điều kiện không còn reader/writer, khối lượng xóa và quan sát sau triển khai.

## 11. Liệt kê khóa: SCAN không phải truy vấn thứ cấp đầy đủ

Một quy ước đặt tên giúp tác vụ vận hành duyệt theo prefix:

~~~text
SCAN 0 MATCH lp:prod:orders:v1:tenant:<encoded-tenant>:order:* COUNT 100
~~~

Trong đó **<encoded-tenant>** là token Base64 URL-safe đã được tạo bằng cùng key factory, không phải dữ liệu client tự điền vào SCAN pattern.

Nhưng:

- **COUNT 100** chỉ là một gợi ý lượng công việc, không phải giới hạn đúng 100 key hoặc số key tối đa của mỗi lần trả.
- SCAN có thể trả batch rỗng với cursor **chưa kết thúc**; phải duyệt đến cursor hoàn tất hoặc dừng theo ngân sách ứng dụng.
- SCAN có thể trả phần tử trùng và không cung cấp snapshot cố định khi keyspace thay đổi.
- **MATCH** là glob pattern, không phải kiểm soát truy cập; một chuỗi tenant chưa encode có ký tự **\*** có thể mở rộng phạm vi quét.
- Với Redis Cluster, phạm vi scan qua các primary node phụ thuộc client/API; không mặc định scan một node đã duyệt tất cả key toàn cluster.
- **KEYS pattern** trên keyspace lớn có thể gây tải nghiêm trọng và không thích hợp cho luồng HTTP production.

### 11.1. Java Spring Data Redis: duyệt prefix với ngân sách xử lý

~~~java
import java.util.ArrayList;
import java.util.List;
import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisOrderKeyInspector {
    private final StringRedisTemplate redis;
    private final RedisKeyFactory keys;

    public RedisOrderKeyInspector(
            StringRedisTemplate redis, RedisKeyFactory keys) {
        this.redis = redis;
        this.keys = keys;
    }

    public List<String> sample(
            String tenantId, int maxKeys) {
        if (maxKeys < 1 || maxKeys > 500) {
            throw new IllegalArgumentException("maxKeys ngoài giới hạn");
        }

        ScanOptions options = ScanOptions.scanOptions()
            .match(keys.orderPrefix(tenantId) + "*")
            .count(100)
            .build();

        List<String> found = new ArrayList<>();
        try (Cursor<String> cursor = redis.scan(options)) {
            while (cursor.hasNext() && found.size() < maxKeys) {
                found.add(cursor.next());
            }
        }
        return found;
    }
}
~~~

Ví dụ này chỉ phục vụ **kiểm tra theo một phạm vi triển khai mà redis.scan(...) thực sự hỗ trợ**. Nó không chứng minh đã liệt kê toàn bộ keys trong cluster; không chống trùng và không nên trả keys cho người dùng cuối. Nếu cần quét chính xác toàn cluster, hãy dùng API/connection phù hợp để duyệt các primary nodes hoặc một danh mục key do ứng dụng quản lý.

**Giới hạn maxKeys trong Java** không giới hạn toàn bộ chi phí lệnh SCAN hoặc thời gian chạy; ứng dụng còn cần deadline, giới hạn đồng thời và rate limiting. Với thao tác xóa hàng loạt, ưu tiên job nền có checkpoint, audit và xóa theo batch kiểm soát thay vì một HTTP request duyệt+xóa vô hạn.

## 12. Secondary index theo tổ chức: đặt tên đúng chưa đủ

Redis không tự tạo chỉ mục theo thuộc tính giống MongoDB. Nếu service cần “liệt kê mọi đơn của org-42 theo thời gian”, cách chọn tên key **tenant:org-42:order:<id>** chưa mang lại một truy vấn có thứ tự và hiệu quả.

Một thiết kế có thể duy trì một **Sorted Set**:

~~~text
Key order chính:
  lp:prod:orders:v1:tenant:<t>:order:<id>

Key chỉ mục:
  lp:prod:orders:v1:tenant:<t>:order-index-by-time

ZADD order-index-by-time <createdAtEpochMillis> <order-id>
ZRANGE order-index-by-time 0 49
~~~

Đặt index key trong cùng namespace tenant giúp tránh đọc nhầm tổ chức. Tuy nhiên **SET giá trị order** và **ZADD chỉ mục** là hai thao tác riêng; nếu server hoặc Java lỗi giữa chúng, index có thể thiếu/thừa thành viên.

Các cách xử lý:

- Nếu yêu cầu consistency thấp và chỉ mục có thể xây lại: chấp nhận eventual update, bổ sung reconcile job.
- Nếu cần thao tác nguyên tử nhiều key: dùng Lua/transaction trong đúng phạm vi Redis, và với Redis Cluster các key phải cùng hash slot.
- Nếu dùng namespace index chung theo tenant chứa rất nhiều order, cân nhắc **hot slot** và chi phí maintenance của ZSET lớn.
- Khi order hết TTL hoặc bị xóa, phải dọn member tương ứng; TTL của key order không tự xóa phần tử khỏi Sorted Set.
- Nếu dữ liệu nghiệp vụ quan trọng, cân nhắc để MongoDB/Cassandra/Neo4j làm nguồn truy vấn chính, Redis là cache/projection có thể phục hồi.

**Cảnh báo phân vùng:** không thể vừa yêu cầu một ZSET duy nhất chứa toàn bộ key/order của một tenant, vừa mặc định chia đều phép cập nhật ZSET đó trên nhiều shard. Một key Redis là một đối tượng nằm trên một slot. Muốn phân tán cần thay đổi mô hình index theo bucket hoặc phân đoạn và chấp nhận chi phí tổng hợp kết quả.

## 13. Đổi namespace và di chuyển schema mà không mất dữ liệu

Giả sử v1:

~~~text
lp:prod:orders:v1:tenant:<t>:order:<id> -> String "PAID"
~~~

v2 cần Hash:

~~~text
lp:prod:orders:v2:tenant:<t>:order:<id> -> Hash
  status = PAID
  updatedAt = 2026-11-29T10:00:00Z
~~~

**Không đổi cách deserialize tại cùng key mà bỏ qua dữ liệu cũ.** Một lộ trình migration có thể gồm:

1. **Định nghĩa v2 contract:** mẫu key, kiểu Redis, serializer, TTL, cách xác thực tenant và schema field.
2. **Tạo writer v2:** có metrics theo version và ID ổn định; quyết định cách xử lý writer cũ vẫn còn chạy.
3. **Đọc tương thích có giới hạn:** ưu tiên v2, fallback v1 khi có chủ đích, có kế hoạch ngừng fallback.
4. **Backfill theo tenant/batch:** chuyển key cũ sang key mới bằng thao tác phù hợp, có checkpoint, throttling và kiểm tra giá trị kiểu.
5. **Giữ semantics TTL:** không vô tình kéo dài session/OTP hoặc làm cache v2 bất tử. Phải đọc TTL còn lại và áp đúng policy; xử lý key đã hết hạn ngay khi chuyển.
6. **Quan sát tính đúng:** đo cache hit/miss, key count và size theo version, record lỗi, WRONGTYPE và tỷ lệ fallback.
7. **Dừng reader/writer v1:** chỉ khi đã xác nhận tất cả instance, job và client liên quan dùng v2.
8. **Dọn v1 có kiểm soát:** dùng scan/checkpoint/job nền, xét Redis Cluster, backup và audit.

Một số lệnh như **RENAME** không tự giải quyết thay đổi serializer/kiểu dữ liệu và có giới hạn khi các key ở khác hash slot trong Redis Cluster. **DUMP/RESTORE** cũng không tự tạo kế hoạch migration có tính nhất quán dưới ghi đồng thời; cần hiểu TTL và overwrite semantics.

Nếu Redis chỉ là cache, đôi khi an toàn và rẻ hơn là **đổi prefix rồi để v1 hết TTL tự nhiên**, thay vì backfill toàn bộ. Với dữ liệu không thể tái tạo, tuyệt đối không coi cache migration và durable data migration là một.

### Xóa dữ liệu một tenant

Khi một tổ chức bị đóng hoặc yêu cầu xóa dữ liệu, prefix tenant giúp tìm phạm vi thao tác, nhưng **không đủ để chứng minh đã xóa toàn bộ**:

- Có thể có key ở phiên bản v1, v2 hoặc prefix của service khác.
- SCAN dưới ghi đồng thời không phải ảnh chụp bất biến.
- Replica/backup và log có lịch giữ dữ liệu riêng.
- Secondary index có thể còn thành viên mồ côi.
- Tenant có thể đang phát sinh key mới nếu writer chưa bị chặn.

Cần cơ chế **disable/revoke tenant**, inventory keyspaces, xóa theo batch, đối soát và quy trình retention. Đừng cho một API công khai nhận pattern rồi chạy **DEL/UNLINK** hàng loạt mà không có kiểm tra quyền và giới hạn.

## 14. Hiệu năng và observability theo namespace

Key càng dài thì càng dùng nhiều byte cho tên và tăng chi phí lưu trữ/trao đổi. Tuy nhiên việc cắt ngắn quá mức làm tăng nguy cơ va chạm và giảm khả năng vận hành. Hãy đo số key, kích thước key/value, độ trễ và tải phân vùng để tìm điểm cân bằng.

| Metric/tín hiệu | Câu hỏi |
| --- | --- |
| **Key count theo service/version/tenant bucket** | Có namespace tăng bất thường hoặc không được dọn không? |
| **Memory usage theo key type/sample** | Có hàng triệu key quá nhỏ hoặc value lớn không? |
| **TTL distribution** | Có key đáng lẽ expire nhưng lại trả TTL = -1 không? |
| **Expired/evicted keys** | Dữ liệu hết hạn hay bị loại sớm do thiếu bộ nhớ? |
| **Cache hit/miss theo logical operation** | Đổi namespace có làm tăng miss hoặc chọc thẳng vào nguồn chính không? |
| **WRONGTYPE rate** | Hai writer có đang dùng chung key khác kiểu không? |
| **CROSSSLOT errors** | Hash tag/transaction nhiều key có sai thiết kế không? |
| **Hot keys/slot imbalance** | Tenant lớn có bị dồn về một slot/shard không? |
| **Scan duration / cursor progress** | Job duyệt key có ảnh hưởng workload chính không? |
| **Migration fallback and error counts** | Có thể dừng v1 hay chưa? |
| **Authorization mismatch** | Có request nào cố dùng tenant không được cấp quyền? |

Tránh gắn nguyên tenantId, orderId hoặc raw key vào **metric labels** có cardinality cao. Có thể phân loại theo service, environment, key type, version hoặc bucket kích thước; nếu cần chẩn đoán từng tenant thì dùng kênh log/audit được kiểm soát và che dữ liệu nhạy cảm.

### Một chính sách sở hữu key nên được viết thành tài liệu

| Thuộc tính | Ví dụ cho cache trạng thái order |
| --- | --- |
| Owner | Orders service |
| Pattern | lp:prod:orders:v1:tenant:<t>:order:<id> |
| Giá trị | String trạng thái với tập giá trị có kiểm soát |
| Serializer | UTF-8 String |
| TTL | 15 phút |
| Read | GET theo order ID và tenant đã xác thực |
| Write | SET có TTL sau khi nguồn chính commit |
| Invalidate | DEL theo đúng key hoặc event có operationId |
| Backup/restore | Cache có thể tái tạo, không là nguồn chính |
| Migration | Bump version và để v1 tự hết hạn hoặc có kế hoạch backfill |
| Security | Chỉ service đã được cấp quyền, không chứa PII trong key |

Hợp đồng này giúp người mới không tự phát minh một phiên bản key khác ở consumer thứ hai.

## 15. Kiểm thử key factory và quyền tenant

Kiểm thử không chỉ thấy **SET/GET** thành công. Cần chứng minh các bất biến của **chuỗi khóa**:

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Cùng tham số canonical, cùng version | Luôn tạo cùng key (deterministic) |
| Tenant A và tenant B có cùng order ID | Tạo key khác |
| Hai service khác nhau cùng dùng ID | Tạo key khác |
| prod và staging cùng tenant/order | Tạo key khác, dù production tốt nhất là deployment riêng |
| v1 và v2 cùng ID | Tạo key khác |
| ID chứa dấu :, *, {, } | Không làm thay đổi cấu trúc prefix/hash tag hoặc SCAN glob |
| Một ID có dấu phân tách và ID khác không có | Không tạo key trùng do cách nối chuỗi |
| ID null/rỗng hoặc quá dài | Bị từ chối |
| Thay đổi displayName của tenant | Key giữ nguyên nếu tenantId giữ nguyên |
| User của tenant A yêu cầu đọc tenant B | Bị từ chối ở authorization boundary trước Redis |
| Một key đang có kiểu String bị dùng HSET | Có xử lý WRONGTYPE và sửa schema, không retry vô hạn |
| Redis Cluster multi-key | Key cần thao tác cùng phải cùng slot; không tạo hot slot quá mức |
| SCAN theo prefix | Không lộ key tenant khác; không giả định COUNT là hard limit |
| Migration v1/v2 | Fallback đúng, TTL phù hợp, không làm sống lại session đã hết hạn |

### 15.1. Unit test thuần Java

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RedisKeyFactoryTest {
    private final RedisKeyFactory keys =
        new RedisKeyFactory("lp", "test", "orders", 1);

    @Test
    void keysAreStableAndTenantScoped() {
        String a = keys.order("org-A", "order-42");
        String again = keys.order("org-A", "order-42");
        String b = keys.order("org-B", "order-42");

        assertEquals(a, again);
        assertNotEquals(a, b);
        assertTrue(a.startsWith(keys.orderPrefix("org-A")));
    }

    @Test
    void hostileSeparatorCharactersStayWithinOneSegment() {
        String value = keys.order("org:*:{one}", "a:b:*{two}");
        String prefix = keys.orderPrefix("org:*:{one}");

        assertTrue(value.startsWith(prefix));
        assertEquals(prefix.length(),
            value.lastIndexOf(':') + 1);
        assertFalse(value.contains("{one}"));
        assertFalse(value.contains("{two}"));
        assertFalse(value.contains("*"));
    }

    @Test
    void versionsDoNotOverlap() {
        RedisKeyFactory v2 =
            new RedisKeyFactory("lp", "test", "orders", 2);
        assertNotEquals(
            keys.order("org-A", "order-42"),
            v2.order("org-A", "order-42"));
    }

    @Test
    void invalidIdsAreRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> keys.order(" ", "order-42"));
        assertThrows(
            NullPointerException.class,
            () -> keys.order(null, "order-42"));
    }
}
~~~

Các test trên kiểm tra **quy tắc tạo key**, không khẳng định quyền tenant hay Redis Cluster đã được cấu hình đúng. Cần thêm integration test dùng Redis thật/Testcontainers cho serializer, TTL, WRONGTYPE, SCAN, retry, concurrent update và (nếu dùng Cluster) hash slots/CROSSSLOT.

### 15.2. Integration test theo tenant

Một kịch bản:

1. Tạo hai tenant **org-A**, **org-B**, cùng orderId **order-42**, nhưng status khác nhau.
2. Ghi bằng **OrderStatusCache.put**, đọc lại với đúng tenant và xác nhận không đụng nhau.
3. Xóa key của tenant A; key tenant B phải còn.
4. Kiểm tra TTL của cả hai key không bị mất sau thao tác cập nhật.
5. Gọi API đã xác thực với user của org-A nhưng truyền org-B: phải bị chặn trước khi xây key.
6. Với Redis Cluster, kiểm tra hai key **status/metadata của cùng order** có cùng slot nếu thiết kế multi-key, và hai order khác được phân phối thích hợp.
7. Chạy load test với tenant nhiều dữ liệu, đo slot distribution, memory và p95/p99 latency.

Không dùng một **Redis instance production** để thực hiện test tạo/xóa key. Tách môi trường và giới hạn nguồn lực test.

## 16. Bài tập tình huống

**Câu 1 — Va chạm tenant.** Hai tổ chức đều có orderId **42**, service lưu **order:42**. Thiết kế lại tên key theo tổ chức và giải thích kiểm tra quyền vẫn cần ở đâu.

**Câu 2 — Đổi tên tổ chức.** Namespace đang dùng **tenant:Acme Ltd**; tổ chức đổi thành **Acme Vietnam**. Điều gì xảy ra khi đọc và cách tránh?

**Câu 3 — Ký tự phân tách.** Tenant ID có thể chứa **:** và resourceId cũng có **:**. Vì sao nối trực tiếp có nguy cơ va chạm? Đề xuất phép encode phù hợp.

**Câu 4 — Bảo mật.** Service dùng đúng prefix tenant nhưng nhận tenantId trực tiếp từ HTTP query mà không kiểm tra membership. Đã an toàn chưa?

**Câu 5 — Redis Cluster.** Team dùng **{tenantId}** trên mọi key của một khách hàng rất lớn. Dù data tách tenant, shard có thể gặp vấn đề gì?

**Câu 6 — CROSSSLOT.** Một Lua script muốn đọc hai key của cùng order nhưng khác slot trong Redis Cluster. Cần thay gì trong thiết kế key, và đánh đổi là gì?

**Câu 7 — Wrong type.** Version cũ dùng SET status, version mới dùng HSET cùng key không đổi version. Tình trạng nào có thể xuất hiện?

**Câu 8 — TTL.** Service SET lại key session mà không truyền TTL/KEEPTTL. TTL chuyển thành **-1**. Hậu quả và cách phòng tránh?

**Câu 9 — SCAN.** Một lần SCAN MATCH tenant-prefix:* COUNT 100 trả 0 key nhưng cursor chưa về 0. Có thể kết luận tenant không còn dữ liệu không?

**Câu 10 — Index.** Redis có key order với prefix tenant, nhưng UI cần lấy top 50 order mới nhất của tổ chức. Có thể lấy đúng thứ tự hiệu quả chỉ bằng SCAN prefix không?

**Câu 11 — Migration.** V1 lưu String với TTL 15 phút, v2 lưu Hash. Nhóm chỉ sửa reader v2 nhưng không đổi key và không backfill. Những lỗi nào có thể xảy ra?

**Câu 12 — Xóa dữ liệu.** Admin yêu cầu xóa toàn bộ dữ liệu tổ chức khi đóng hợp đồng. Chỉ SCAN và DEL theo prefix hiện tại đã đủ để xác nhận mọi bản sao đã bị xóa chưa?

### Gợi ý trả lời

1. Dùng namespace có **tenantId ổn định** và orderId được encode, ví dụ **app:env:service:v1:tenant:<t>:order:<id>**; kiểm tra user thuộc tenant và có quyền truy cập ở application trước Redis.
2. Đọc theo tên mới sẽ không tìm được key cũ, có thể tạo state song song và để lại key mồ côi. Dùng ID tổ chức bất biến, không dùng displayName.
3. Hai bộ input có thể được nối thành một key giống nhau. Encode **riêng từng thành phần**, ví dụ Base64 URL-safe của UTF-8, hoặc một cách mã hóa bất khả nhập nhằng khác.
4. Chưa. Prefix không cấp quyền. Phải xác thực active tenant/membership ở server và dùng credential/ACL/network controls thích hợp.
5. Mọi key cùng hash tag tenant có thể dồn vào một hash slot, làm một shard quá tải/hot spot. Cân nhắc hash tag theo aggregate hoặc không cố co-locate toàn tenant.
6. Các key cần cùng hash tag theo phạm vi order có tenantId, ví dụ **{tenant:<t>:order:<id>}**; đổi lại chỉ những key cùng aggregate mới chung slot, không giải quyết giao dịch cross-order.
7. Có thể gặp **WRONGTYPE**, dữ liệu cũ không thể deserialize bằng schema mới hoặc các writer mixed-version làm hỏng state. Cần version hóa namespace và migration.
8. SET có thể xóa TTL hiện tại, khiến session không hết hạn theo mong đợi. Dùng thao tác có TTL hoặc KEEPTTL phù hợp, giám sát TTL=-1 và có hard-expiry policy.
9. Không. SCAN có thể trả batch rỗng nhưng vẫn còn cursor; cần theo dõi trạng thái kết thúc và lưu ý cluster/đồng thời.
10. Không nên dựa vào SCAN để trả danh sách có thứ tự thường xuyên. Dùng Sorted Set/index ứng dụng có reconcile, hoặc truy vấn từ datastore chính phù hợp.
11. Reader có thể gặp WRONGTYPE hoặc mapping lỗi; dữ liệu cũ không tự chuyển. Cần version key, dual-read/backfill nếu cần, giữ TTL và chỉ dọn v1 sau khi an toàn.
12. Chưa. Phải xét writer còn hoạt động, namespace/version khác, index mồ côi, replica, log và backup cùng chính sách retention/đối soát.

## Ghi nhớ

**Một Redis key nên cho biết ai sở hữu, thuộc tổ chức nào, thuộc loại tài nguyên nào và tuân theo phiên bản dữ liệu nào.** Dùng tenantId bất biến, mã hóa từng ID động, tập trung quy tắc trong Java KeyFactory và đặt giới hạn cho độ dài key. Prefix giúp quản trị nhưng **không thay thế ủy quyền**; Redis Cluster hash tag quyết định co-location theo slot chứ không phải ranh giới bảo mật. Gắn namespace với kiểu Redis, TTL, chỉ mục, kế hoạch migration và quy trình xóa; dùng SCAN đúng semantics và tránh đẩy mọi key của tenant lớn vào một hot slot. Chỉ khi tên khóa, quyền truy cập và vòng đời dữ liệu cùng được thiết kế rõ, Redis mới có thể phục vụ hệ thống multi-tenant mà không gây va chạm, rò dữ liệu hay khó khăn khi mở rộng.
