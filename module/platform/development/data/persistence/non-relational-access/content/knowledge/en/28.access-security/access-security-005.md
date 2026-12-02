# Phân lập dữ liệu theo tổ chức trong khóa, truy vấn và kết quả trả về

Một nền tảng học tập có nhiều tổ chức: **org-A** và **org-B** cùng lưu khóa học có mã **course-100**. Người dùng thuộc org-A gửi yêu cầu tìm khóa học; ứng dụng đọc MongoDB, lấy giá từ Redis, tra quan hệ ở Neo4j và tìm kiếm nội dung trong Elasticsearch/OpenSearch. Nếu bất kỳ bước nào chỉ dùng **courseId** mà bỏ qua **tenantId đã được cấp quyền**, kết quả có thể trả dữ liệu của org-B dù endpoint được bảo vệ bằng đăng nhập.

Đây là bài toán **phân lập dữ liệu theo tổ chức (tenant isolation)**, không phải chỉ là đặt một tiền tố vào khóa Redis. Một thiết kế an toàn phải bảo vệ xuyên ba ranh giới:

1. **Khóa và định danh (key/identity):** khóa lưu trữ, cache key, document ID, partition key và graph identity phải không va chạm giữa tổ chức; đồng thời không bị người dùng giả mạo phạm vi tenant.
2. **Truy vấn và thao tác (query/write boundary):** mọi lookup, search, count, aggregate, join, graph traversal, update, delete, batch, cursor và stream phải được giới hạn theo **tenant đã xác thực và được cấp quyền**, không chỉ lọc sau khi đọc.
3. **Kết quả trả về (response boundary):** không được gửi tài liệu thô chứa thông tin nội bộ; xác minh ownership/scope trước khi map thành DTO, tránh làm lộ tenant khác qua dữ liệu, số đếm, thông báo lỗi, bộ nhớ đệm hoặc các API phụ trợ.

Bài thuộc chương **Bảo mật truy cập** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát cách ứng dụng Java truy cập các mô hình NoSQL document, key-value, wide-column và graph thông qua MongoDB, Redis, Cassandra, Neo4j; đồng thời xem xét chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Bài này áp dụng cùng một mô hình phân lập tenant cho các cơ sở dữ liệu đó, đồng thời nhắc đến search projection và các luồng đồng bộ khi chúng ảnh hưởng tới quyền truy cập.

Sau bài này, bạn có thể:

- Phân biệt **authentication**, **tenant authorization**, **object-level authorization** và **data filtering**.
- Thiết kế **trusted tenant scope** từ principal đã xác thực, không lấy tenantId trong request làm bằng chứng cấp quyền.
- Chọn giữa mô hình **shared collection/table**, **schema/database per tenant** và **deployment per tenant** theo rủi ro, chi phí, vận hành.
- Thiết kế **MongoDB compound keys/indexes**, **Redis namespaced keys**, **Cassandra partition keys** và **Neo4j relationship/path constraints**.
- Bảo vệ cả **read/write/update/delete/upsert/bulk/aggregation/pagination**, không chỉ một phương thức findById.
- Bảo vệ search, cache, stream/CDC và response DTO khỏi việc rò dữ liệu xuyên tenant.
- Viết mẫu Java cho authorizer, repository và response mapper; kiểm thử IDOR/BOLA, tenant switching, stale cache và race conditions.

## 1. Tình huống xuyên tenant dù đã đăng nhập

Giả sử MongoDB có hai documents:

~~~json
[
  {
    "tenantId": "org-A",
    "courseId": "course-100",
    "title": "Java nền tảng",
    "status": "PUBLISHED"
  },
  {
    "tenantId": "org-B",
    "courseId": "course-100",
    "title": "Java nội bộ doanh nghiệp",
    "status": "PRIVATE"
  }
]
~~~

Một endpoint:

~~~text
GET /tenants/org-A/courses/course-100
Authorization: Bearer <access token>
~~~

Truy vấn sai:

~~~javascript
db.courses.findOne({ courseId: "course-100" })
~~~

Vì **courseId** chỉ duy nhất trong **một** tenant, truy vấn không có tenantId có thể trả document của org-B hoặc cho ra kết quả không dự đoán được. Kể cả courseId là UUID ngẫu nhiên, nếu API cho phép một người dùng truyền ID của object thuộc tổ chức khác, kiểm tra **quyền đối với object** vẫn bắt buộc; ID khó đoán không phải là cơ chế authorization.

Truy vấn về mặt tenant scope:

~~~javascript
db.courses.findOne({
  tenantId: "org-A",
  courseId: "course-100"
})
~~~

Nhưng còn một câu hỏi **đứng trước truy vấn**: người gọi có thực sự được xem dữ liệu của org-A không? Nếu app lấy tenantId trực tiếp từ URL rồi đưa vào query, kẻ tấn công có thể đổi đường dẫn thành **/tenants/org-B/**. Vì thế, chỉ thêm tenantId vào filter mà không kiểm tra quyền vẫn là lỗi.

### 1.1. Luồng bảo vệ đúng

~~~mermaid
flowchart TD
    A["HTTP request + access token"] --> B["Authentication: kiểm tra signature, issuer, audience, expiry"]
    B --> C["Authorization: user/service được phép ở tenant nào, quyền gì?"]
    C --> D["Trusted TenantScope"]
    D --> E["Tenant-scoped key / query / write"]
    E --> F["DB/cache/search results"]
    F --> G["Ownership + visibility check"]
    G --> H["Allowlisted response DTO"]
    H --> I["HTTP response"]
    C -- "Không có quyền" --> X["Fail closed: 403/404 theo policy"]
    G -- "Sai scope" --> Y["Không trả dữ liệu, cảnh báo sự cố"]
~~~

**Tenant isolation không phải một điều kiện WHERE đơn lẻ**, mà là **một invariant xuyên request → storage → response**.

### 1.2. Bốn loại định danh khác nhau

| Định danh | Ví dụ | Ai kiểm soát | Vai trò |
| --- | --- | --- | --- |
| **Principal/user ID** | user-7 | Hệ identity đã xác thực | Người đang gọi |
| **Tenant ID** | org-A | Hệ tổ chức/membership | Phạm vi dữ liệu |
| **Resource ID** | course-100 | Domain service | Object trong tenant |
| **Operation/trace ID** | req-901 | Gateway/service | Theo dõi yêu cầu, idempotency |

Không dùng **traceId** để xác định tenant; không dùng **tenantId của request** làm danh tính user; không cho **resourceId** quyết định quyền bằng cách chỉ kiểm tra UUID đúng format.

## 2. Ba lựa chọn kiến trúc phân lập tenant

| Mô hình | Ví dụ | Ưu điểm | Rủi ro/chi phí |
| --- | --- | --- | --- |
| **Shared collection/table/index** | Một MongoDB collection có tenantId; một Redis database chung | Vận hành và hạ tầng tiết kiệm, dễ mở rộng số lượng tenants | Lỗi thiếu filter/key scope có thể đọc chéo; noisy neighbor |
| **Database/schema/keyspace/index theo tenant** | Database riêng, keyspace riêng, index riêng | Ranh giới dữ liệu/quota/backup dễ riêng hóa hơn | Nhiều objects, migrations, connections, catalog quản lý phức tạp |
| **Cluster/deployment theo tenant** | MongoDB/Redis/Cassandra/Neo4j riêng mỗi tổ chức | Giới hạn blast radius, phù hợp yêu cầu cách ly nghiêm ngặt | Chi phí hạ tầng, provisioning, monitoring và vận hành cao |

**Không mô hình nào tự động thay thế authorization.** Khi ứng dụng chọn sai cluster/tenant database từ input không được kiểm tra, vẫn có thể truy cập nhầm. Shared storage cần bảo vệ bằng ứng dụng và các cơ chế database hỗ trợ; dedicated storage giảm phạm vi ảnh hưởng nhưng không bảo đảm toàn bộ đường truy cập đúng.

### 2.1. Chọn mô hình theo rủi ro

Hãy hỏi:

- Dữ liệu có PII, tài liệu bí mật, dữ liệu nhạy cảm hoặc yêu cầu pháp lý riêng không?
- Có bao nhiêu tenants và mỗi tenant có bao nhiêu records/traffic?
- Có cần backup/restore hoặc xóa toàn bộ dữ liệu theo từng tenant không?
- Có cần tenant-specific encryption keys, keys rotation hoặc residency?
- Có đủ khả năng vận hành database/keyspace/index riêng cho hàng nghìn tenants không?
- Có thể giới hạn **noisy neighbor** bằng quota và partitioning không?
- Có cần audit độc lập và tách quyền credential của các services không?

Với một nền tảng học tập có hàng nghìn tổ chức nhỏ, **shared tables có tenantId** có thể hợp lý, nhưng phải có kiểm thử và authorization xuyên toàn bộ API. Với một nhóm tổ chức có yêu cầu cách ly mạnh, **dedicated deployment** có thể phù hợp hơn. Đây là quyết định kiến trúc theo mức độ rủi ro, không phải dấu hiệu “NoSQL nào bảo mật hơn”.

### 2.2. Shared storage cần thống nhất business key

Một nguyên tắc thực dụng:

~~~text
Business identity của Course = (tenantId, courseId)

MongoDB document key: (tenantId, courseId) hoặc _id ổn định từ cặp key
Redis cache key:      app:env:service:v1:t:<tenant>:course:<course>
Cassandra primary key: partition chứa tenant và domain lookup key
Neo4j node ownership: Tenant -> OWNS -> Course
Search document ID:  key ổn định tenant+course
~~~

**Cặp business key không thay thế kiểm tra quyền.** Nó chống va chạm dữ liệu và làm query scope rõ ràng; ai được phép sử dụng cặp key vẫn do tầng authorization quyết định.

## 3. TenantScope phải được tạo từ nguồn đã tin cậy

### 3.1. Nơi tenantId không được tự tin

Các input sau **không tự chứng minh quyền truy cập**:

- **Path variable**: /tenants/org-B/courses.
- **Query parameter**: ?tenantId=org-B.
- **HTTP header**: X-Tenant-ID: org-B.
- **JSON body**: {"tenantId":"org-B"}.
- **JWT payload chỉ được decode**, chưa xác minh chữ ký/issuer/audience/expiration.
- **Redis cache value**, document lấy từ NoSQL hoặc event từ một nguồn không được xác thực.
- **ThreadLocal/Reactor Context** tự đặt từ request input không qua security checks.

Một JWT được xác minh hợp lệ có thể chứng minh identity/claims do issuer cấp, **nhưng authorization vẫn cần xét membership/role/entitlements và thời điểm hiện hành** theo policy hệ thống. Một người có quyền org-A không tự có quyền org-B.

### 3.2. Hợp đồng API: yêu cầu tenant có thể chọn, nhưng phải được phép

Một người dùng có thể thuộc nhiều tổ chức và chủ động chuyển sang org-B. Điều này hợp lệ nếu:

1. Token/session đã được xác thực từ provider tin cậy.
2. Hệ xác định danh sách tenants người dùng có quyền truy cập (hoặc kiểm tra trực tiếp với authorization service).
3. User chọn tenant qua path/header được **đối chiếu** với membership.
4. Vai trò và resource policy cho hành động được kiểm tra (read, edit, delete, export...).
5. Sau khi pass mới truyền một **trusted tenant scope** xuống storage adapter.

Không ngầm **fallback sang tenant mặc định** khi header thiếu hoặc membership lookup lỗi. Fail closed theo policy, đặc biệt với multi-tenant admin/export APIs.

### 3.3. Java: kiểm tra membership trước khi xây scope

~~~java
import java.util.Set;
import org.springframework.security.access.AccessDeniedException;

// Principal này chỉ được tạo từ security authentication infrastructure.
record TenantPrincipal(
    String userId,
    Set<String> readableTenantIds,
    Set<String> writableTenantIds
) {}

// Domain value. Việc tạo object không tự là authorization.
record TenantScope(String tenantId) {
    TenantScope {
        if (tenantId == null
                || !tenantId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid tenant ID");
        }
    }
}

final class TenantAccessGuard {
    TenantScope requireRead(
            TenantPrincipal principal, String requestedTenant) {
        if (principal == null
                || requestedTenant == null
                || requestedTenant.isBlank()
                || principal.readableTenantIds() == null
                || !principal.readableTenantIds()
                    .contains(requestedTenant)) {
            throw new AccessDeniedException("Tenant access denied");
        }
        return new TenantScope(requestedTenant);
    }

    TenantScope requireWrite(
            TenantPrincipal principal, String requestedTenant) {
        if (principal == null
                || requestedTenant == null
                || requestedTenant.isBlank()
                || principal.writableTenantIds() == null
                || !principal.writableTenantIds()
                    .contains(requestedTenant)) {
            throw new AccessDeniedException("Tenant write denied");
        }
        return new TenantScope(requestedTenant);
    }
}
~~~

**Đây là mã minh họa cho authorization boundary**: TenantPrincipal **phải đến từ Spring Security hoặc identity provider đã xác minh**, không được deserialize từ HTTP body. Những danh sách membership cần được lấy/kiểm tra với freshness phù hợp; nếu quyền có thể bị thu hồi ngay, chỉ dùng claims cache lâu có thể không đủ.

Trong production, nên giới hạn việc tạo **TenantScope** ở một module security được kiểm soát và dùng tên **AuthorizedTenantContext** để người đọc dễ nhận biết ý định. Việc ai đó có thể gọi constructor **new TenantScope("org-B")** cho thấy một value object **không đủ tạo cơ chế bảo mật**; mọi storage entrypoint vẫn phải chỉ nhận scope từ luồng đã authorize và kiểm thử invariant.

### 3.4. Phân quyền theo object riêng với quyền theo tenant

Quyền xem tenant không đồng nghĩa được xem **mọi** document trong tenant. Ví dụ:

~~~text
Tenant org-A
  course-100: PUBLIC với thành viên
  course-200: PRIVATE cho instructors
  course-300: DRAFT chỉ chủ sở hữu và reviewer
~~~

Một course query đúng tenant nhưng thiếu **visibility/role/owner predicate** vẫn có thể lộ course-200 cho người chỉ có quyền thành viên. Định nghĩa policy rõ và áp ở query khi có thể, rồi xác minh trước response. Với các hành động nhạy cảm, kiểm tra lại trạng thái/quyền hiện hành tại nguồn có thẩm quyền.

## 4. Ba vòng bảo vệ: trước query, trong query và sau query

| Vòng | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Authorization trước query** | Chặn người không có quyền chọn tenant/resource | TenantAccessGuard.requireRead |
| **Tenant-scoped query/key** | Không truy vấn nhầm dữ liệu khác tổ chức | Mongo filter tenantId, Redis namespace, Cassandra partition key |
| **Result validation + DTO** | Không trả dữ liệu ngoài scope hoặc field nhạy cảm | Kiểm tra tenantId, visibility, map allowlist |

**Không nên dùng hậu lọc ở vòng 3 thay cho vòng 2.** Nếu query đã đọc dữ liệu org-B rồi Java lọc đi, có thể đã:

- Đọc/giải mã dữ liệu nhạy cảm không được phép.
- Làm lộ thông tin qua **counts, aggregations, timing, cache, logs, metrics**.
- Tạo hot keys, scan lớn hoặc tiêu hao quota của tenant khác.
- Gửi data tới downstream service trước khi lọc.

Vòng 3 là **defense in depth** để phát hiện lỗi hoặc drift; vòng 1 và 2 vẫn bắt buộc.

## 5. MongoDB: tenant phải nằm trong filter, index và write

MongoDB lưu document linh hoạt, dễ dùng cho Course aggregate. Trong mô hình **shared collection**, trường **tenantId** là một phần của identity và mọi thao tác đọc/ghi phải có điều kiện tenant.

### 5.1. Tạo compound unique index

~~~javascript
db.courses.createIndex(
  { tenantId: 1, courseId: 1 },
  { unique: true, name: "uq_tenant_course" }
);

db.courses.createIndex(
  { tenantId: 1, status: 1, publishedAt: -1, courseId: 1 },
  { name: "ix_tenant_status_published" }
);
~~~

Index thứ nhất cho phép **org-A/course-100** và **org-B/course-100** cùng tồn tại nhưng chặn trùng courseId **trong một tenant**. Index thứ hai có thể phù hợp truy vấn danh sách đã công bố theo tenant và ngày. Chọn index cuối cùng phải dựa trên workload/query plan và môi trường sharding; quy tắc tạo **unique index trên sharded collection** phụ thuộc shard key và phiên bản MongoDB, không tự giả định mọi compound unique index đều hợp lệ.

**Không dùng index unique chỉ trên courseId** nếu courseId được định nghĩa unique theo tenant. Cũng không coi unique index là authorization: nó chỉ bảo vệ uniqueness.

### 5.2. Java synchronous repository: filter ở server trước khi trả kết quả

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.conversions.Bson;
import static com.mongodb.client.model.Filters.*;

final class MongoCourseReader {
    private final MongoCollection<Document> courses;

    MongoCourseReader(MongoCollection<Document> courses) {
        this.courses = courses;
    }

    Document findPublic(
            TenantScope scope, String courseId) {
        Bson query = and(
            eq("tenantId", scope.tenantId()),
            eq("courseId", courseId),
            eq("status", "PUBLISHED")
        );
        return courses.find(query).first();
    }
}
~~~

Đây là synchronous driver; khi chạy Spring WebFlux, không gọi trực tiếp trên Netty event loop. Dùng reactive MongoDB driver hoặc cô lập lời gọi blocking lên scheduler phù hợp. **Thread scheduling khác với quyền dữ liệu**: dù dùng reactive/async, các predicate tenant/status vẫn cần có.

**Một lỗi phổ biến:**

~~~java
// SAI: truy vấn đã đọc dữ liệu ngoài scope trước khi hậu lọc.
Document found = courses.find(
    eq("courseId", courseId)).first();
if (found != null
        && !scope.tenantId().equals(
            found.getString("tenantId"))) {
    return null;
}
~~~

Kết quả có thể trả nhầm hoặc che lỗi chỉ sau khi đã đọc; hiệu năng và side channels cũng khó kiểm soát. Query phải ràng tenant **ngay từ đầu**.

### 5.3. Query danh sách cũng phải có tenant

~~~javascript
db.courses.find(
  {
    tenantId: "org-A",
    status: "PUBLISHED",
    level: "INTERMEDIATE"
  },
  {
    _id: 0,
    tenantId: 1,
    courseId: 1,
    title: 1,
    publishedAt: 1
  }
).sort({ publishedAt: -1, courseId: 1 }).limit(20);
~~~

**Projection MongoDB** chỉ lấy những fields cần cho tầng ứng dụng (bao gồm tenantId để kiểm tra nội bộ). Việc MongoDB không trả một trường trong projection **không tự tạo chính sách quyền** đối với credential có quyền đọc collection; quyền thật vẫn phải được enforce ở security/database layers.

### 5.4. Update và delete phải scoped, không chỉ GET

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.client.result.DeleteResult;
import org.bson.Document;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

final class MongoCourseWriter {
    private final MongoCollection<Document> courses;

    MongoCourseWriter(MongoCollection<Document> courses) {
        this.courses = courses;
    }

    boolean rename(
            TenantScope scope,
            String courseId,
            long expectedRevision,
            String newTitle) {
        UpdateResult r = courses.updateOne(
            and(
                eq("tenantId", scope.tenantId()),
                eq("courseId", courseId),
                eq("revision", expectedRevision)),
            combine(
                set("title", newTitle),
                inc("revision", 1)));
        return r.getMatchedCount() == 1;
    }

    boolean deleteDraft(
            TenantScope scope, String courseId) {
        DeleteResult r = courses.deleteOne(
            and(
                eq("tenantId", scope.tenantId()),
                eq("courseId", courseId),
                eq("status", "DRAFT")));
        return r.getDeletedCount() == 1;
    }
}
~~~

Đây là minh họa **tenant-scoped mutation**; caller phải có quyền EDIT/DELETE tương ứng, và cách kiểm tra workflow state phải theo domain policy. **expectedRevision** hỗ trợ optimistic concurrency: một update theo revision cũ không ghi đè thay đổi mới. Không cho HTTP client điều khiển tên field để cập nhật **tenantId**, quyền owner hoặc visibility một cách tùy ý.

**Lỗi nghiêm trọng:**

~~~javascript
// SAI: xóa tất cả document cùng courseId ở mọi tenant.
db.courses.deleteMany({ courseId: "course-100" });

// SAI: updateMany không ràng tenant.
db.courses.updateMany(
  { status: "DRAFT" },
  { $set: { status: "ARCHIVED" } }
);
~~~

Thao tác **updateMany/deleteMany/bulkWrite** có blast radius rất lớn nếu thiếu tenant. Muốn chạy tác vụ admin xuyên nhiều tổ chức, cần **quyền riêng, phạm vi rõ, dry-run, số lượng dự kiến, audit và giới hạn batch**; không tái sử dụng endpoint user thường với một flag bypass.

### 5.5. Upsert dễ tạo object nhầm tenant

Với upsert, nếu ứng dụng lấy bộ filter từ request mà **không thêm tenantId**, có thể tạo một bản ghi không thuộc tenant nào hoặc gây trùng key. Nếu dùng upsert:

- Filter phải chứa tenantId đã được cấp quyền và identity đúng.
- Inserted document phải có tenantId **không thể được HTTP body ghi đè**.
- Với update operator, dùng allowlist fields, tránh set tenantId/owner bởi input.
- Có compound unique index bảo vệ race giữa hai upserts cùng key.
- Kiểm tra **matchedCount/upsertedId** và conflict semantics, tránh cho user tạo tài nguyên trong tenant không được phép.

~~~javascript
// Mô hình đúng về business key và insert-only tenant.
db.courses.updateOne(
  { tenantId: "org-A", courseId: "course-100" },
  {
    $set: { title: "Java cơ bản" },
    $setOnInsert: { status: "DRAFT" }
  },
  { upsert: true }
);
~~~

Ví dụ thể hiện ý định, **không cho phép client trực tiếp cung cấp JSON update/raw query**. Trong MongoDB modifier upsert, document được tạo từ những equality predicates của filter rồi áp các update operators theo semantics của engine; cần kiểm chứng đúng phiên bản driver/server và tránh những update operators sửa identity fields. Đối với tenant identity, mô hình insert/create riêng rồi update với filter chặt thường dễ review hơn một upsert tổng quát.

### 5.6. Dynamic filters không được ghi đè tenant predicate

Một anti-pattern nguy hiểm:

~~~java
// SAI: merged query map cuối cùng phụ thuộc key trùng nhau.
var query = new java.util.HashMap<String, Object>();
query.put("tenantId", scope.tenantId());
query.putAll(userSuppliedFilters);
~~~

Client có thể gửi **tenantId=org-B** để ghi đè entry. Với raw NoSQL query expression (chứa $or, $where, operator objects), tác động còn rộng hơn. Thay vào đó:

1. Parse request thành một **DTO với field đã duyệt** như level, status, priceRange.
2. Validate enum/range/cardinality.
3. Dùng **Filters.and(tenantPredicate, allowlistedPredicates...)** từ typed API, không merge raw documents.
4. Cấm request tự truyền **tenantId** như một filter chung nếu tenant đã ở path; path tenant được authorize trước.
5. Test các payload chứa key trùng, $or, nested query, BSON document giả.

### 5.7. Aggregation và $lookup cũng phải giữ tenant scope

Một MongoDB aggregation chỉ có **$match tenant ở pipeline chính** có thể vẫn đọc dữ liệu ở collection khác qua **$lookup** nếu pipeline lookup không kiểm tra tenant của join target. Ví dụ:

~~~javascript
db.courses.aggregate([
  {
    $match: {
      tenantId: "org-A",
      status: "PUBLISHED"
    }
  },
  {
    $lookup: {
      from: "courseReviews",
      let: {
        wantedTenant: "$tenantId",
        wantedCourse: "$courseId"
      },
      pipeline: [
        {
          $match: {
            $expr: {
              $and: [
                { $eq: ["$tenantId", "$$wantedTenant"] },
                { $eq: ["$courseId", "$$wantedCourse"] }
              ]
            }
          }
        }
      ],
      as: "reviews"
    }
  },
  {
    $project: {
      _id: 0,
      tenantId: 1,
      courseId: 1,
      title: 1,
      reviewCount: { $size: "$reviews" }
    }
  }
]);
~~~

**Hai phía join đều gắn tenant.** Nếu chỉ join bằng courseId, review của org-B/course-100 có thể bị trộn vào count org-A. Lưu ý rằng pipeline kiểu trên có thể tải mảng reviews lớn; để tối ưu production có thể dùng aggregate count trong lookup hoặc read model đã tính, nhưng vẫn giữ đúng tenant predicate và policy riêng đối với review visibility.

**Các thao tác khác cần review:** distinct, countDocuments, mapReduce/aggregation, facet, unionWith, $graphLookup, search index aggregation, full-text queries, export, background backfill. Bất kỳ đường dẫn đọc nào thiếu scope đều là ứng viên rò dữ liệu.

## 6. Redis: tên khóa theo tenant, nhưng prefix không phải phân quyền

Redis thường được dùng cho cache, session, rate limit, idempotency hoặc lock. Trong Redis key-value, khóa thường là nơi **toàn bộ scope** được biểu diễn: cùng courseId ở hai tổ chức phải được ánh xạ thành hai keys khác nhau.

### 6.1. Key naming convention

~~~text
lp:prod:courses:v2:t:<tenant-key>:course:<course-key>
  |   |      |    | |           |      |
  app env   owner  v tenant     type   resource

Ví dụ logic:
  org-A + course-100 -> ...:t:b3JnLUE:course:Y291cnNlLTEwMA
  org-B + course-100 -> ...:t:b3JnLUI:course:Y291cnNlLTEwMA
~~~

Trong ví dụ, các thành phần động được encode bằng **Base64 URL-safe không padding** để tránh ký tự phân cách, wildcard, dấu cách, các ký tự có thể làm sai pattern và nguy cơ xử lý chuỗi không nhất quán. Base64 **không phải mã hóa bí mật** và không bảo vệ tenant ID khỏi người nhìn log/keyspace; nếu key chứa danh tính nhạy cảm cần xem xét hashing/HMAC hoặc chính sách dữ liệu phù hợp.

Không dùng key:

~~~text
course:course-100
~~~

trong Redis cache dùng chung cho nhiều tenant. Người dùng thuộc org-A có thể cache course-100, rồi org-B lấy cùng key và nhận dữ liệu org-A. **Cache-key collision** có thể gây rò dữ liệu ngay cả khi MongoDB queries đã đúng.

### 6.2. Java: KeyFactory tập trung hóa

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

final class TenantRedisKeys {
    private static final String PREFIX = "lp:prod:courses:v2";

    private static String encode(String raw) {
        if (raw == null || raw.isBlank()
                || raw.length() > 128) {
            throw new IllegalArgumentException(
                "Invalid key component");
        }
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(
                raw.getBytes(StandardCharsets.UTF_8));
    }

    static String course(TenantScope scope, String courseId) {
        return PREFIX
            + ":t:" + encode(scope.tenantId())
            + ":course:" + encode(courseId);
    }

    static String idempotency(
            TenantScope scope, String operationId) {
        return PREFIX
            + ":t:" + encode(scope.tenantId())
            + ":idempotency:" + encode(operationId);
    }
}
~~~

**Một KeyFactory duy nhất** giúp giảm lỗi khi các services dùng Redis chung. Tên key có namespace theo app, môi trường, service, schema version, tenant, resource type và ID. Không cho HTTP client tự gửi Redis key raw; backend xây key sau khi đã authorize TenantScope.

**Lưu ý:** Base64 encoding phần động tránh những delimiter trong key convention, nhưng **không tự chống việc user truy cập tenant khác** nếu họ có thể chọn scope tùy ý. KeyFactory cũng cần quy tắc canonical IDs ở domain (Unicode normalization, case, stable ID) để tránh cùng logical object có nhiều keys khác nhau.

### 6.3. Cache value cũng phải có tenant identity

Một cache entry:

~~~json
{
  "tenantId": "org-A",
  "courseId": "course-100",
  "title": "Java nền tảng",
  "visibility": "PUBLIC",
  "revision": 14
}
~~~

Khi đọc Redis, adapter nên xác minh **value.tenantId** và **value.courseId** khớp scope/key yêu cầu; nếu không, báo lỗi contract hoặc quarantine cache entry. Đây là defense in depth để phát hiện key generation bug, deserialization lỗi hoặc dữ liệu cũ bị ghi nhầm.

**Không gửi toàn bộ cache value thẳng tới client** nếu có fields như internalNotes, ownerEmail, enrollmentSecrets; map sang DTO đã cho phép. Cached visibility có thể stale; endpoint trả nội dung nhạy cảm vẫn phải kiểm tra quyền hiện hành.

### 6.4. Spring Reactive Redis: bắt lỗi khi value sai tenant

~~~java
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import reactor.core.publisher.Mono;

record CachedCourse(
    String tenantId,
    String courseId,
    String title,
    long revision
) {}

interface CourseCacheDecoder {
    CachedCourse decode(String json);
}

final class TenantCourseCache {
    private final ReactiveStringRedisTemplate redis;
    private final CourseCacheDecoder decoder;

    TenantCourseCache(
            ReactiveStringRedisTemplate redis,
            CourseCacheDecoder decoder) {
        this.redis = redis;
        this.decoder = decoder;
    }

    Mono<CachedCourse> find(
            TenantScope scope, String courseId) {
        String key = TenantRedisKeys.course(scope, courseId);
        return redis.opsForValue().get(key)
            .map(decoder::decode)
            .flatMap(value -> {
                if (!scope.tenantId()
                        .equals(value.tenantId())
                    || !courseId.equals(value.courseId())) {
                    return Mono.error(
                        new IllegalStateException(
                            "Tenant cache scope mismatch"));
                }
                return Mono.just(value);
            });
    }
}
~~~

**Code là skeleton có thể tích hợp**, decoder implementation phải validate schema, kích thước payload và parse lỗi. Một cache miss trả **Mono.empty()** là kết quả hợp lệ; không dùng **onErrorResume(e -> Mono.empty())** cho mọi lỗi network, authentication, scope mismatch vì như vậy sẽ che sự cố. Cache phải có TTL/invalidation và chính sách về dữ liệu stale.

**Spring Reactive Redis** dùng trong WebFlux khác **StringRedisTemplate đồng bộ**; bọc một lệnh đồng bộ trong Mono.just vẫn chặn caller. Không để việc sửa lỗi tenant isolation tạo thêm lỗi chặn event loop.

### 6.5. Redis ACL, prefix và cluster

**Redis key prefix không phải security boundary.** Nếu một Redis credential được phép chạy GET cho mọi key, code lỗi vẫn có thể đọc khóa org-B dù đặt tên rất đẹp. Có thể dùng **Redis ACL key patterns** và tách credentials/namespaces để giảm blast radius trong những cấu hình phù hợp; nhưng một credential ứng dụng dùng chung cho mọi tenant không thể tự biết user HTTP nào đang thao tác để chặn sai tenant nếu app gửi nhầm key.

Với **Redis Cluster**, hash tags **{...}** ảnh hưởng slot placement. Đừng tự dùng toàn bộ tenant ID trong cùng một hash tag nếu tenant lớn: có thể dồn toàn bộ keys của tenant vào một hash slot, tạo hot slot. Khi cần Lua/multi-key commands trên cùng slot, thiết kế hash tag theo một aggregate nhỏ có giới hạn, không lấy raw user input không kiểm soát làm cấu trúc slot.

### 6.6. SCAN, xóa cache và TTL

Không dùng:

~~~text
FLUSHDB
KEYS *course*
DEL course:course-100
~~~

để “xóa cache cho một tenant” trong database Redis dùng chung. **FLUSHDB** ảnh hưởng toàn database; **KEYS** trên keyspace lớn có chi phí và không tạo cơ chế quyền; key không scoped có nguy cơ xóa entry khác tổ chức.

Các hướng tốt hơn:

- Xóa **đúng key tenant-scoped** khi biết courseId.
- Dùng **TTL** và cache version/namespace để giới hạn thời gian stale.
- Nếu cần xóa theo tenant, có **index keys theo tenant** được duy trì đúng, hoặc bounded SCAN theo prefix có đối soát; SCAN không phải snapshot nhất quán và trong cluster còn yêu cầu xét topology.
- Không dùng một cache eviction job được quyền “mọi key” như một đường bypass HTTP tenant authorization.
- Có metrics lỗi namespace, key collisions và cache value scope mismatch.

### 6.7. Idempotency/rate-limit/lock keys cũng cần tenant

Không chỉ cache course. Nếu cùng client-supplied operationId ở hai tổ chức dùng chung key:

~~~text
idempotency:purchase-100
~~~

org-B có thể nhận response cũ của org-A hoặc làm một request hợp lệ bị coi là duplicate. Dùng:

~~~text
...:t:<tenant>:idempotency:<operation>
...:t:<tenant>:rate-limit:<user>
...:t:<tenant>:lock:<aggregate>
~~~

Trên rate limit, có thể cần cả giới hạn **per user**, **per tenant** và **global**; đây là ba policy riêng chứ không phải một key là đủ. Đặt lock key đúng scope và TTL/ownership token; không vì key tenant-scoped mà khóa phân tán tự an toàn trước race/unlock nhầm.

## 7. Cassandra: tenant nằm trong partition key và đường query

Cassandra được thiết kế theo **access pattern**. Nếu ứng dụng định danh course bằng (tenantId, courseId), bảng tra cứu theo ID có thể đặt cả hai trong partition key:

~~~sql
CREATE TABLE courses_by_id (
    tenant_id text,
    course_id text,
    title text,
    status text,
    revision bigint,
    PRIMARY KEY ((tenant_id, course_id))
);
~~~

Lookup đúng:

~~~sql
SELECT tenant_id, course_id, title, status, revision
FROM courses_by_id
WHERE tenant_id = ? AND course_id = ?;
~~~

**Hai giá trị đều phải được bind sau authorization**. Với bảng dùng composite partition key, thiếu tenant_id thường không phải một query hợp lệ theo mô hình partition lookup; không giải quyết bằng **ALLOW FILTERING** hay scan toàn cluster để tìm courseId.

### 7.1. Java prepared statement cho lookup tenant-scoped

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import reactor.core.publisher.Mono;

final class CassandraCourseReader {
    private final CqlSession session;
    private final PreparedStatement findById;

    CassandraCourseReader(CqlSession session) {
        this.session = session;
        this.findById = session.prepare(
            "SELECT tenant_id, course_id, title, status " +
            "FROM courses_by_id " +
            "WHERE tenant_id = ? AND course_id = ?");
    }

    Mono<Row> find(
            TenantScope scope, String courseId) {
        var bound = findById.bind(
            scope.tenantId(), courseId);

        return Mono.defer(() ->
            Mono.fromCompletionStage(
                session.executeAsync(bound)))
            .flatMap(result ->
                Mono.justOrEmpty(result.one()))
            .doOnNext(row -> {
                if (!scope.tenantId()
                        .equals(row.getString("tenant_id"))) {
                    throw new IllegalStateException(
                        "Cassandra tenant mismatch");
                }
            });
    }
}
~~~

**CqlSession.prepare** ở constructor là bước initialization có thể làm I/O/chờ; không tạo reader/prepared statement cho mỗi request trên WebFlux event loop. Sau khi khởi tạo, **executeAsync** cung cấp CompletionStage theo driver API. Đây là mô hình đọc một row/partition; nếu cần nhiều pages, phải xử lý AsyncResultSet paging và resource budgets.

**Prepared statements** ngăn việc ghép CQL từ input như tenantId/courseId thành cú pháp truy vấn, nhưng **không thay kiểm tra quyền**. Nếu caller tạo TenantScope org-B không hợp lệ, CQL binding vẫn đọc org-B.

### 7.2. Bảng listing cần partition có giới hạn

Một tenant có hàng triệu khóa học; không nên mặc định dùng **PRIMARY KEY ((tenant_id), ...)** cho mọi item, vì một tenant lớn có thể tạo **partition quá rộng/hot**. Thiết kế danh sách theo bucket:

~~~sql
CREATE TABLE courses_by_tenant_month (
    tenant_id text,
    month_bucket text,
    published_at timestamp,
    course_id text,
    title text,
    PRIMARY KEY (
        (tenant_id, month_bucket),
        published_at,
        course_id
    )
) WITH CLUSTERING ORDER BY (
    published_at DESC,
    course_id ASC
);
~~~

Ví dụ query:

~~~sql
SELECT course_id, title, published_at
FROM courses_by_tenant_month
WHERE tenant_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

**month_bucket** là bucket đã kiểm soát (ví dụ “2026-11”), phải được tạo theo domain policy và giới hạn số bucket đọc. Một tenant có quá nhiều events/tháng có thể vẫn tạo partition nóng; có thể bổ sung shard/bucket khác phù hợp workload. Đọc danh sách nhiều tháng phải có thuật toán fan-out/cursor và giới hạn rõ, không giả rằng CQL sẽ JOIN/sort xuyên partitions hiệu quả như SQL quan hệ.

### 7.3. Cassandra write, batch và LWT cũng phải scoped

~~~sql
UPDATE courses_by_id
SET title = ?, revision = ?
WHERE tenant_id = ?
  AND course_id = ?
IF revision = ?;
~~~

Đây là **mẫu ý tưởng conditional update**, trước khi triển khai cần kiểm tra cấu trúc bảng, câu lệnh, tính năng và consistency semantics của đúng Cassandra version/driver. Application phải tính **nextRevision** theo một quy tắc tăng đơn điệu, bind cả giá trị revision mới và expected revision, xử lý compare-and-set/unknown outcome đúng; không chỉ đổi title mà quên tăng revision.

Các lưu ý:

- Batch theo tenant/partition và giới hạn kích thước; **logged batch không biến write nhiều partition thành một transaction ACID tổng quát**.
- CQL DELETE phải có đủ tenant+course identity; không query/delete bằng courseId độc lập nếu schema không hỗ trợ.
- Dữ liệu denormalized như **courses_by_id** và **courses_by_tenant_month** phải được đồng bộ/khắc phục lỗi đúng, tránh rò course đã chuyển PRIVATE.
- Cassandra authorization/RBAC thường ở mức keyspace/table/role, không mặc định có **row-level tenant policy** cho shared table. App phải enforce tenant isolation, cân nhắc keyspace riêng nếu yêu cầu bảo mật cao.
- Tenant ID nên dùng **stable internal identifier**, không lấy tên tổ chức hiển thị có thể đổi để làm partition key.

## 8. Neo4j: đường đi trong đồ thị phải giữ ranh giới tổ chức

Neo4j hỗ trợ dữ liệu dạng node/relationship. Một nguy cơ phổ biến là chỉ filter tenant ở **node bắt đầu**, sau đó traverse sang node của tổ chức khác qua một relationship dùng chung hoặc dữ liệu bị liên kết nhầm.

Giả sử mô hình:

~~~text
(:Tenant {tenantId:"org-A"})-[:OWNS]->(:Course {tenantId:"org-A"})
                                      |
                                      +--[:HAS_REVIEW]--> (:Review)

(:Tenant {tenantId:"org-B"})-[:OWNS]->(:Course {tenantId:"org-B"})
~~~

Nếu Course/Review có ID chỉ unique trong tenant, việc MATCH bằng courseId/reviewId **mà không kiểm tra tenant/ownership** có thể truy vấn sai node hoặc nối quan hệ xuyên tenant.

### 8.1. Query course qua ownership relationship

~~~cypher
MATCH (t:Tenant {tenantId: $tenantId})-[:OWNS]->
      (c:Course {courseId: $courseId})
WHERE c.tenantId = $tenantId
  AND c.status = "PUBLISHED"
RETURN c.courseId AS courseId,
       c.title AS title,
       c.tenantId AS tenantId
~~~

Hai điều kiện **Tenant-[:OWNS]->Course** và **c.tenantId** tạo một kiểm tra chéo hữu ích nếu data model lưu cả relationship lẫn property. Tuy nhiên, nếu dữ liệu graph chưa được đồng bộ hoặc quyền PUBLIC/PRIVATE có quy tắc theo role, chỉ query đó chưa đủ. Một tổ chức có thể sở hữu nhiều users/instructors với quyền khác nhau; phải kiểm tra role/relationship policy.

### 8.2. Query sai và cách khóa traversal

~~~cypher
// SAI: courseId có thể trùng giữa tenants.
MATCH (c:Course {courseId: $courseId})
RETURN c
~~~

~~~cypher
// NGUY HIỂM: bắt đầu đúng tenant, nhưng traversal
// không kiểm tra target Review thuộc tenant hay không.
MATCH (t:Tenant {tenantId: $tenantId})-[:OWNS]->
      (c:Course)-[:HAS_REVIEW]->(r:Review)
RETURN r
~~~

Một câu query giữ cùng tenant ở các đối tượng có ownership:

~~~cypher
MATCH (t:Tenant {tenantId: $tenantId})-[:OWNS]->
      (c:Course {courseId: $courseId})
MATCH (c)-[:HAS_REVIEW]->(r:Review)
WHERE c.tenantId = $tenantId
  AND r.tenantId = $tenantId
RETURN r.reviewId AS reviewId,
       r.rating AS rating
LIMIT 100
~~~

**Dữ liệu chung hợp lệ** như public taxonomy, topic hoặc shared skill node có thể không có tenantId. Khi đó không áp một cách mù quáng “mọi node phải có tenantId”; hãy định nghĩa **loại quan hệ và phạm vi được phép traverse**. Nếu graph có thể đi qua shared node rồi tới private Course của tenant khác, phải giới hạn target và mọi intermediate edge có khả năng rò dữ liệu.

### 8.3. Java Neo4j driver: tham số hóa và kiểm tra kết quả

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Values;
import java.util.Optional;

record GraphCourse(
    String tenantId,
    String courseId,
    String title
) {}

final class Neo4jCourseReader {
    private final Driver driver;

    Neo4jCourseReader(Driver driver) {
        this.driver = driver;
    }

    Optional<GraphCourse> findPublic(
            TenantScope scope, String courseId) {
        try (var session = driver.session()) {
            return session.executeRead(tx -> {
                var result = tx.run(
                    "MATCH (t:Tenant {tenantId: $tenantId})" +
                    "-[:OWNS]->(c:Course {courseId: $courseId}) " +
                    "WHERE c.tenantId = $tenantId " +
                    "AND c.status = 'PUBLISHED' " +
                    "RETURN c.tenantId AS tenantId, " +
                    "c.courseId AS courseId, c.title AS title",
                    Values.parameters(
                        "tenantId", scope.tenantId(),
                        "courseId", courseId));

                if (!result.hasNext()) {
                    return Optional.<GraphCourse>empty();
                }
                var row = result.next();
                String actualTenant =
                    row.get("tenantId").asString();
                if (!scope.tenantId().equals(actualTenant)) {
                    throw new SecurityException(
                        "Neo4j tenant mismatch");
                }
                return Optional.of(new GraphCourse(
                    actualTenant,
                    row.get("courseId").asString(),
                    row.get("title").asString()));
            });
        }
    }
}
~~~

Đây là synchronous Neo4j driver example; nếu ứng dụng WebFlux có yêu cầu non-blocking, sử dụng reactive/async driver API đúng phiên bản hoặc offload phù hợp. **Không nối tên label, relationship, property hoặc câu Cypher tùy ý từ HTTP user**. Dùng parameters cho giá trị; nếu thật sự phải chọn dynamic label/property, sử dụng allowlist/code-defined query templates.

### 8.4. Write/delete relationship cũng cần scope

Nếu có một endpoint “xóa review”, không chạy:

~~~cypher
// SAI: chỉ match review ID.
MATCH (r:Review {reviewId: $reviewId})
DETACH DELETE r
~~~

Thay bằng một path xác thực ownership:

~~~cypher
MATCH (t:Tenant {tenantId: $tenantId})-[:OWNS]->
      (c:Course {courseId: $courseId})
      -[:HAS_REVIEW]->(r:Review {reviewId: $reviewId})
WHERE c.tenantId = $tenantId
  AND r.tenantId = $tenantId
DETACH DELETE r
~~~

**DETACH DELETE** có thể loại bỏ mọi quan hệ của review; chỉ dùng nếu đó đúng là hành động domain và caller đã được cấp quyền. Với node/relationship có thể được chia sẻ, xóa nhầm cả node chung là một rủi ro khác. Thiết kế transaction, cardinality và quyền ở mỗi path trước khi thao tác.

### 8.5. Unique constraints và tenant-scoped graph IDs

Nên có uniqueness phù hợp trên **Tenant.tenantId** và identity của các resources theo model. Ví dụ Cypher:

~~~cypher
CREATE CONSTRAINT tenant_id_unique IF NOT EXISTS
FOR (t:Tenant)
REQUIRE t.tenantId IS UNIQUE;
~~~

Nếu Course identity unique theo (tenantId, courseId), cân nhắc **composite uniqueness constraint** theo khả năng phiên bản/edition Neo4j đang dùng hoặc một khóa composite chuẩn hóa ổn định. Không tự cho rằng constraints chặn truy cập chéo tenant; chúng chỉ ràng tính toàn vẹn của graph.

## 9. Search index: filter phải bảo vệ cả hits, counts và facets

Search projection có thể chứa khóa học từ nhiều tenant chung trong một Elasticsearch/OpenSearch index. Một search API không thể chỉ dựa vào matching text; phải ràng **tenantId, status/visibility và các chính sách khác** trước khi tính kết quả.

### 9.1. Mapping phục vụ exact tenant filter

~~~json
{
  "mappings": {
    "properties": {
      "tenantId": { "type": "keyword" },
      "courseId": { "type": "keyword" },
      "title": { "type": "text" },
      "status": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "publishedAt": { "type": "date" },
      "revision": { "type": "long" }
    }
  }
}
~~~

Đây là mapping fragment minh họa; query exact tenant nên dùng **term trên keyword**, không dùng full-text match trên text. Việc chọn tên fields/alias và analyzer phải theo contract của index đang triển khai.

### 9.2. Query phải có tenant trong bool.filter

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "java",
            "fields": ["title"]
          }
        }
      ],
      "filter": [
        { "term": { "tenantId": "org-A" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  },
  "_source": [
    "tenantId", "courseId", "title",
    "status", "publishedAt", "revision"
  ],
  "aggs": {
    "tags": {
      "terms": {
        "field": "tags",
        "size": 10
      }
    }
  },
  "sort": [
    { "_score": { "order": "desc" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

**tenantId trong query.filter** giúp giới hạn tập dữ liệu dùng cho **hits và aggregations**. Nếu chỉ thêm tenant vào **post_filter**, aggregation có thể vẫn tính số lượng tag/level từ các tenant khác, gây rò thông tin qua facets/counts dù danh sách hits đã lọc.

### 9.3. Filtered alias không thay authorization

Một alias theo tenant có filter định sẵn có thể là một hàng rào phụ trợ trong thiết kế index phù hợp, nhưng nếu credential ứng dụng vẫn có thể truy vấn index gốc hoặc alias của tenant khác, chỉ dựa vào alias không đủ. Backend phải:

- Authorize tenant trước khi chọn alias/index.
- Chỉ cho phép **index/alias từ cấu hình backend**, không lấy raw path từ HTTP.
- Áp và kiểm tra tenant predicate trong query hoặc bảo đảm ranh giới truy cập mạnh hơn được kiểm chứng.
- Có quyền credential/role phù hợp trên search cluster.
- Không trả raw search DSL hoặc raw _source chứa internal fields cho client.

### 9.4. Search index có thể stale so với nguồn

Khóa học org-A vừa chuyển PRIVATE nhưng outbox/CDC chưa cập nhật index. Query **status=PUBLISHED** vẫn có thể thấy document cũ. Đây là **rủi ro freshness và visibility**, không phải chỉ lỗi filter:

- Với trang public catalogue, quy định độ trễ tối đa chấp nhận được và cơ chế xóa/cập nhật nhanh.
- Với API tải video, thanh toán, truy cập tài liệu riêng, **xác nhận quyền và trạng thái hiện hành tại source-of-truth**.
- Dùng revision và tombstones/version-aware indexing để tránh event cũ hồi sinh document đã bị thu hồi.
- Theo dõi lag và đối soát index với nguồn; nếu cần, fail closed.

### 9.5. Pagination, sort và multi-search

**search_after**, PIT và continuation token phải gắn với tenant, permission scope, query, sort và pageSize đã được cấp quyền. Một token trang tiếp từ org-A không được tái sử dụng khi user chuyển sang org-B; cần reject hoặc yêu cầu bắt đầu pagination mới. Một multi-search chứa nhiều truy vấn cũng phải enforce tenant cho **từng query**, không chỉ HTTP request bao ngoài.

## 10. Document key, index key và dữ liệu đồng bộ phải giống nhau về tenant

Một projection/CDC consumer có thể nhận sự kiện:

~~~json
{
  "eventId": "evt-9001",
  "tenantId": "org-A",
  "courseId": "course-100",
  "revision": 18,
  "status": "PUBLISHED"
}
~~~

Nếu indexer xây Elasticsearch document ID chỉ bằng courseId, sự kiện từ org-B/course-100 có thể **ghi đè** document của org-A. Cần deterministic ID:

~~~text
documentKey = stableComposite(tenantId, courseId)

org-A/course-100 -> key A
org-B/course-100 -> key B
~~~

**stableComposite** phải encode hoặc length-prefix để tránh va chạm, không nối các raw IDs với dấu ":" nếu IDs có thể chứa delimiter. Một dấu gạch ở tenant/resource ID cũng có thể gây collisions khi ghép tùy ý. Không dùng hash không kiểm soát độ dài/va chạm để quyết định quyền.

Đối với consumers:

- Kiểm tra nguồn event có hợp lệ (broker credentials, topic rights, schema/provenance).
- Không chấp nhận tenantId của event như chứng cứ rằng producer được phép làm thay đổi tenant đó, nếu producer không được ủy quyền.
- Nếu hydrate lại source, query bằng **tenantId + resourceId**; không fetch resourceId đơn lẻ.
- Khi viết target projection, dùng **tenant-scoped key** và version-aware upsert/delete.
- Với sự kiện DELETE/PRIVATE, giữ cơ chế tombstone/watermark để event cũ không hồi sinh dữ liệu.
- CDC snapshots và backfill phải giới hạn tenant, kiểm tra revision, hỗ trợ xóa và không bỏ qua tenant ở join.
- Consumer group/DLQ/metrics không để lộ payload của tenant khác qua dashboard chung.

**Sự kiện đến qua một durable broker không tự làm nó có quyền.** Security kiểm tra được truyền qua cả source, transport, consumer và target.

## 11. Result boundary: xác minh ownership và map DTO theo allowlist

Một document được database trả về không đồng nghĩa toàn bộ field trong nó được phép hiển thị. Ví dụ:

~~~json
{
  "tenantId": "org-A",
  "courseId": "course-100",
  "title": "Java nền tảng",
  "status": "PUBLISHED",
  "ownerUserId": "user-12",
  "internalNotes": "Đang điều tra lỗi thanh toán",
  "reviewerEmails": ["reviewer@internal.example"],
  "pricingRules": {
    "partnerDiscount": 0.27
  },
  "revision": 18
}
~~~

Một response public không nên trả **ownerUserId, internalNotes, reviewerEmails, pricingRules** chỉ vì framework có thể serialize toàn bộ Document thành JSON. Cần **DTO output allowlist** rõ, khác với persistence model.

### 11.1. Java mapper xác minh scope trước khi tạo DTO

~~~java
import java.util.Objects;
import org.bson.Document;

record PublicCourseDto(String courseId, String title) {}

final class CourseResponseMapper {
    PublicCourseDto publicCourse(
            TenantScope scope, Document document) {
        if (document == null) {
            throw new IllegalArgumentException(
                "Document is required");
        }

        String actualTenant =
            document.getString("tenantId");
        if (!Objects.equals(
                scope.tenantId(), actualTenant)) {
            // Không log raw document: có thể chứa PII tenant khác.
            throw new IllegalStateException(
                "Tenant result scope mismatch");
        }

        if (!"PUBLISHED".equals(
                document.getString("status"))) {
            throw new IllegalStateException(
                "Unexpected document visibility");
        }

        return new PublicCourseDto(
            document.getString("courseId"),
            document.getString("title"));
    }
}
~~~

**Điều quan trọng:** mapper được gọi **sau khi** backend đã dùng tenant/status filter. Nó là **defense in depth** để phát hiện dữ liệu bất thường hoặc một query chưa scoped. Không cho client lựa chọn “fields=internalNotes,reviewerEmails” rồi tự động serialize raw Mongo Document.

Nếu có field không thể null hoặc bắt buộc đúng kiểu, cần thêm validation và mapping errors theo schema contract. Trong trường hợp lỗi scope mismatch, trả response an toàn và báo metric/alert; **không nuốt lỗi rồi trả document rỗng như thể đây là cache miss** vì sẽ che lỗi bảo mật.

### 11.2. Spring REST controller: authorization trước storage

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
final class CourseController {
    private final TenantAccessGuard tenantAccess;
    private final MongoCourseReader reader;
    private final CourseResponseMapper mapper;

    CourseController(
            TenantAccessGuard tenantAccess,
            MongoCourseReader reader,
            CourseResponseMapper mapper) {
        this.tenantAccess = tenantAccess;
        this.reader = reader;
        this.mapper = mapper;
    }

    @GetMapping("/tenants/{tenant}/courses/{id}")
    PublicCourseDto getCourse(
            Authentication authentication,
            @PathVariable String tenant,
            @PathVariable String id) {
        if (authentication == null
                || !(authentication.getPrincipal()
                    instanceof TenantPrincipal principal)) {
            throw new AccessDeniedException(
                "Authentication required");
        }

        TenantScope scope =
            tenantAccess.requireRead(principal, tenant);
        var result = reader.findPublic(scope, id);
        if (result == null) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND);
        }
        return mapper.publicCourse(scope, result);
    }
}
~~~

Đây là **Spring MVC/synchronous controller minh họa**, không phải WebFlux pipeline. **MongoCourseReader** dùng synchronous MongoDB driver. Nếu dự án dùng Spring WebFlux, chuyển sang reactive driver hoặc offload đúng cách; **security invariants không đổi**.

**TenantPrincipal** chỉ hợp lệ nếu Authentication do cấu hình Spring Security tạo sau khi xác minh identity và membership; không chấp nhận Principal do HTTP JSON tự gửi. Ở production, **có thể** cần membership lookup hiện hành khi quyền có thể bị thu hồi nhanh hoặc khi access token có thời hạn dài.

### 11.3. 403 hay 404 khi đối tượng ở tenant khác?

Có hai tình huống:

- User cố chọn org-B trong URL dù chỉ được org-A → **tenant authorization fail**. Có thể trả 403 (hoặc 404 theo policy không tiết lộ tenant existence).
- User được org-A, nhưng courseId thuộc org-B → query với tenant org-A trả **không tìm thấy**; trả 404 theo contract, không thử lookup toàn hệ rồi báo “course này thuộc org-B”.

**Không tiết lộ object tồn tại ở tenant khác** qua thông báo như “course-100 thuộc tổ chức Beta, yêu cầu chuyển tổ chức”. Với API nhạy cảm, thống nhất thông báo, status và chính sách timing/rate limit để giảm khả năng suy đoán object existence.

### 11.4. Bảo vệ nested fields và đối tượng liên quan

Một Course response có thể bao gồm lessons, instructors, reviews, enrollments hoặc tài liệu đính kèm. Mỗi đối tượng liên quan có thể có:

- **Tenant riêng** hoặc shared/public policy rõ.
- **Owner/role** riêng (giảng viên thấy bản nháp, học viên không).
- **Visibility/consent** riêng (đánh giá ẩn danh, file nội bộ).
- **Trạng thái xóa/thu hồi** riêng.

Không chỉ kiểm tra Course rồi trả toàn bộ nested documents. Khi hydrate relation, mọi truy vấn/join phải gắn tenant hoặc quy tắc shared-resource tường minh, và mỗi DTO nested chỉ có các field được phép.

## 12. Pagination, counts và aggregations cũng là dữ liệu có quyền

Một API có thể không trả danh sách course org-B nhưng vẫn tiết lộ **“org-B có 520 khóa học”**, tag bí mật hoặc thời gian xuất bản thông qua count/facets. Đây là một kiểu rò rỉ **thông tin tổng hợp/side-channel**.

### 12.1. Count phải tenant-scoped

~~~javascript
// SAI nếu trả cho một user thuộc org-A:
db.courses.countDocuments({ status: "PUBLISHED" });

// Đúng về tenant boundary:
db.courses.countDocuments({
  tenantId: "org-A",
  status: "PUBLISHED"
});
~~~

Phép count cũng có thể phải lọc **role, membership, document visibility, deletedAt**. Không cho client tự truyền một raw aggregation pipeline để thống kê các tenants khác.

### 12.2. Cursor và continuation token phải gắn scope

Giả sử UI lấy 20 Course của org-A, response có **nextCursor**. Sau đó user chuyển sang org-B và gửi cursor org-A kèm tenant org-B. Nếu backend chỉ tin cursor chứa document IDs rồi tiếp tục đọc, có thể:

- Trả document khác tenant.
- Tính sai trang và total.
- Cho người dùng dò key ordering của tenant cũ.
- Phá quota/rate limit hoặc gây query bất thường.

Continuation token nên chứa hoặc tham chiếu:

~~~json
{
  "version": 1,
  "tenantId": "org-A",
  "queryFingerprint": "hash-of-validated-filter-and-sort",
  "pageSize": 20,
  "lastKey": {
    "publishedAt": "2026-11-29T09:00:00Z",
    "courseId": "course-100"
  },
  "expiresAt": "2026-11-29T09:05:00Z"
}
~~~

Đây là **nội dung khái niệm**, không phải token được phép gửi thẳng không bảo vệ. Token thực tế cần **chữ ký/chống sửa hoặc state server-side**, giới hạn TTL, kích thước và ràng với **principal/tenant/role/query/sort** theo policy. Dùng Base64 không mã hóa hoặc bảo vệ chữ ký. Khi yêu cầu trang tiếp, **authorize lại tenant**, kiểm tra token và tiếp tục với tenant filter trong query. Không dùng thông tin scope từ token để bỏ qua quyền hiện hành.

### 12.3. Offset, sort và kết quả trùng

Ngay cả khi truy vấn có tenant, phân trang vẫn có thể sai nếu sort chỉ theo trường không duy nhất:

~~~text
sort: publishedAt DESC
tenant org-A:
  C1 và C2 có cùng publishedAt.
~~~

Thêm **courseId** như một tie-breaker trong phạm vi tenant (hoặc key global nếu query admin qua tenants), kiểm tra mapping/index, và dùng cursor/keyset hay search_after phù hợp. **Sort ổn định không tự làm snapshot bất biến** nếu dữ liệu thay đổi giữa các trang; với workload có yêu cầu consistency, dùng snapshot/PIT/transaction/cursor semantics tùy engine.

### 12.4. Export/report phải dùng cùng authorization

Một endpoint:

~~~text
GET /tenants/org-A/courses/export.csv
~~~

không được dùng query admin “all tenants” chỉ vì export chạy background. Export job cần lưu **principal/authorized tenant scope và policy version/expiry** theo thiết kế, kiểm tra quyền tại thời điểm chạy/đọc và không tạo file trong bucket public. Object storage key cũng cần tenant-scoped path, quyền bucket/prefix và signed URLs có thời hạn phù hợp. **File name chứa tenant không tự giới hạn quyền tải file**.

**Excel/CSV output** cần escape dữ liệu khi phù hợp để giảm CSV formula injection, ngoài việc phân lập tenant và field allowlist.

## 13. Không nên coi tenant filter là một phụ kiện tùy chọn

Nhiều lỗ hổng xuất phát từ API có tham số tenant **nullable**:

~~~java
// SAI: thiếu tenant biến thành truy vấn toàn bộ collection.
Document query = new Document();
if (tenantId != null) {
    query.append("tenantId", tenantId);
}
return collection.find(query);
~~~

Thay bằng **fail-closed**:

~~~java
if (scope == null
        || scope.tenantId() == null
        || scope.tenantId().isBlank()) {
    throw new SecurityException(
        "Authorized tenant required");
}
~~~

**Một request thiếu tenant không phải yêu cầu “tìm mọi tenants”**, trừ khi đó là một admin operation có authorization, API và audit độc lập.

### 13.1. Administrative cross-tenant access là một capability khác

Một support/admin cần xem dữ liệu nhiều tenant có thể có lý do chính đáng, nhưng nên có:

- Endpoint/service riêng, không dùng **skipTenantCheck=true** trong API thông thường.
- Role/capability rõ và phê duyệt theo policy, có thể break-glass theo thời hạn.
- Audit **ai, vì sao, tenant nào, thời điểm, hành động gì**.
- Chỉ quyền đọc khi đủ, tránh trả raw PII không cần thiết.
- Bounded query, rate limit, export size và sensitive-field masking.
- Giới hạn scope từng tenant hoặc tập tenants được phép thay vì “tất cả” khi không cần.

Đây là **tenant admin access**, không phải một “TenantScope=null” giả như dữ liệu vô chủ. Nếu code tái sử dụng một repository thông thường, hãy dùng một interface/authorization context riêng, có unit/integration tests kiểm tra không bypass được.

### 13.2. Không trộn tenant khi chạy batch job

Một worker nhận:

~~~json
{
  "tenantId": "org-B",
  "courseId": "course-100",
  "action": "REBUILD_INDEX"
}
~~~

Worker phải xác thực provenance của job producer, kiểm tra quyền/capability của service account với tenant, và xây **tenant-scoped query/write**. Khi xử lý jobs song song, không giữ biến tenant trong global mutable field hoặc ThreadLocal không được reset; điều này có thể làm job A dùng scope của job B.

Các hệ dùng **Reactor Context** hoặc executor/virtual threads cần truyền context đáng tin đúng lifecycle. Context chỉ là **phương tiện mang thông tin**, không phải bằng chứng quyền nếu được tạo từ raw message.

## 14. Race conditions và thay đổi quyền giữa hai thao tác

Một user có quyền org-A lúc T1, nhưng membership bị thu hồi lúc T2 trong khi một export lớn đang chạy. Có thể có nhiều quyết định:

- **Authorize tại bắt đầu** và dùng authorization snapshot trong suốt request, nếu business policy cho phép.
- **Re-authorize định kỳ/tại mỗi batch** cho công việc dài hoặc quyền nhạy cảm.
- **Cancel/expire job** sau thu hồi hoặc khi token không còn hợp lệ.
- **Giới hạn thời gian và dữ liệu** của access grants.

Không có một chính sách duy nhất hợp mọi hệ. Phải đặt yêu cầu cụ thể về revocation latency, dữ liệu đã phát ra và hành động có thể hủy. Một tài liệu đã tải xuống **không thể được “thu hồi” chỉ bằng xóa cache**; cần phân biệt quyền truy cập tương lai với bản sao đã phát hành.

### 14.1. Time-of-check-to-time-of-use (TOCTOU)

~~~text
T1: check user can edit course-100.
T2: role bị thu hồi.
T3: updateOne course-100.
~~~

Nếu yêu cầu không cho phép cửa sổ này, cần một giao thức authorization/transaction/version phù hợp thay vì tin vào kết quả check cũ. Với shared NoSQL storage, có thể thêm điều kiện **ownerId/roleVersion/visibilityVersion** vào mutation ở những domain có field phù hợp, hoặc kiểm tra quyền tại thời điểm commit qua policy engine/transaction nguồn. Không tuyên bố một auth check ngoài transaction tự là atomic với write.

### 14.2. Cache và read model là bản sao có thể stale

- Cache có thể chứa Course PUBLISHED sau khi nguồn đã PRIVATE.
- Elasticsearch/OpenSearch có refresh/CDC lag.
- Neo4j projection có thể còn relationship cũ.
- Redis invalidation notification có thể mất.

Vì vậy, với truy cập tài liệu mật, ghi danh/thanh toán hoặc tải file, endpoint phải xác minh **quyền/trạng thái hiện hành** ở hệ có thẩm quyền hoặc theo một cơ chế cấp quyền có bảo đảm tương ứng. Tenant prefix trong cache chỉ tách dữ liệu, **không giải quyết freshness**.

## 15. Defense in depth: credentials, network, encryption và quota

**Application-level tenant checks là bắt buộc trong shared datastore**, nhưng bảo mật không nên đặt hết vào một câu lệnh query. Sự cố code, misconfiguration hoặc credential bị lộ có thể vượt qua ranh giới ứng dụng.

### 15.1. Phân quyền service account tới đúng tài nguyên

| Thành phần | Ranh giới tối thiểu nên xem xét | Không mặc định được bảo đảm |
| --- | --- | --- |
| MongoDB | Role/privilege theo database/collection, operations | Row/document-level tenant isolation trong shared collection |
| Redis | ACL users, key patterns, command categories, TLS | ACL tự kiểm tra user HTTP thuộc tenant nào |
| Cassandra | Role/GRANT theo keyspace/table/operations | Row-level tenant policy của shared table |
| Neo4j | Role/database/graph privileges theo version/edition | Mỗi Cypher traversal tự giới hạn tenant |
| Elasticsearch/OpenSearch | Index/alias privileges, API credentials, network | App có thể truy vấn index gốc rồi vẫn được tự động lọc tenant |
| Messaging/CDC | Topic/stream/service permissions, producer/consumer identity | Mọi event chứa tenantId đều có provenance đáng tin |

Một service chỉ đọc catalogue không nên có quyền drop toàn database, flush Redis hoặc quản lý tất cả tenants' secrets. Với **dedicated database/index/cluster per tenant**, có thể dùng credentials/network controls riêng để giảm phạm vi ảnh hưởng. Khi shared collection/index, quyền DB thường dừng ở resource lớn hơn từng tenant; ứng dụng vẫn phải enforce per-tenant data access.

### 15.2. Tenant key và encryption key không giống nhau

**Redis key namespace** hoặc **MongoDB compound key** là cách định danh và truy cập, **không tự mã hóa dữ liệu**. Với dữ liệu nhạy cảm, xét:

- TLS cho kết nối app → Mongo/Redis/Cassandra/Neo4j/search/broker.
- Encryption at rest cho ổ lưu trữ/snapshot/backup.
- Secret management và rotation cho DB credentials/API keys.
- Khi yêu cầu cách ly mạnh, **envelope encryption/key management theo tenant** với KMS phù hợp; lưu key identifier/metadata và kiểm soát quyền decrypt.
- Key rotation, decommission tenant và quy trình không làm mất khả năng đọc dữ liệu hợp lệ.

Không gửi encryption key, access token, PII hoặc toàn bộ BSON document vào Redis key names, HTTP logs, traces hay message headers. Tên khóa và metadata có thể bị quan sát bởi người có quyền vận hành.

### 15.3. Giới hạn noisy neighbor

Một tenant tạo hàng triệu requests có thể làm cạn connection pool, CPU, hot partition hoặc Redis memory của các tenant khác. Dù không lộ dữ liệu, đây vẫn là vấn đề **availability isolation**. Cân nhắc:

- Per-tenant request rate/concurrency quotas.
- Giới hạn pageSize, batch size, query complexity, graph depth, scan phạm vi.
- Connection pool, circuit breaker và timeout hợp lý theo service.
- Sharding/bucketing cho tenant lớn, cân bằng partitions/hot slots.
- Per-tenant usage metrics có cardinality và quyền quan sát được kiểm soát.
- Graceful degradation khi cache/search không sẵn sàng mà không bỏ qua tenant auth.

**Quota là một lớp bảo vệ tài nguyên**, không thể thay thế scope filter. Một truy vấn nhanh nhưng đọc dữ liệu org-B vẫn là lỗi bảo mật.

## 16. Tenant context trong reactive, async và jobs

### 16.1. ThreadLocal không tự đi theo mọi thread

Một hệ thống Java imperative đôi khi lưu tenant hiện tại trong ThreadLocal. Khi chạy Reactor **subscribeOn/publishOn**, CompletionStage, callback từ driver, custom executor hoặc worker thread tái sử dụng, ThreadLocal có thể:

- Không tồn tại ở thread mới.
- Còn giá trị cũ nếu xử lý cleanup sai.
- Bị ghi đè bởi request khác trong một thiết kế không thread-safe.

**Không được fallback sang một tenant toàn cục hoặc "public" khi ThreadLocal rỗng**. Tốt nhất, truyền **TenantScope** như một tham số bắt buộc vào repository và KeyFactory. Trong reactive application có thể kết hợp Reactor Context cho metadata, nhưng authorization boundary vẫn phải được kiểm chứng ở đầu vào.

### 16.2. Reactor Context mang phạm vi, không tạo quyền

~~~java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> findTenant() {
    return Mono.deferContextual(ctx -> {
        TenantScope scope = ctx.get("authorizedTenant");
        return Mono.just(scope.tenantId());
    });
}

Mono<String> requestScoped(
        TenantScope authorizedScope) {
    return findTenant().contextWrite(
        Context.of("authorizedTenant", authorizedScope));
}
~~~

Đây là **mẫu truyền context**. **authorizedScope** phải được tạo sau authentication và authorization. Nếu một controller lấy raw tenantId từ HTTP body rồi trực tiếp đặt vào Reactor Context, người dùng vẫn có thể yêu cầu tenant khác. Tương tự, Context không tự giải quyết việc membership bị thu hồi trong lúc xử lý.

Với các operations chứa quyền quan trọng, **tham số typed TenantScope tại storage boundary dễ kiểm tra hơn một dependency ngầm vào Context/ThreadLocal**. Nếu dùng Context, định nghĩa policy fail-closed khi scope thiếu, type sai hoặc bị thay đổi.

### 16.3. Message consumer và scheduler

Worker Search có thể tiêu thụ sự kiện nhiều tenant song song:

~~~text
event A: org-A/course-100
event B: org-B/course-100
event C: org-A/course-101
~~~

Không đặt tenant vào một biến singleton như **currentTenant** rồi cho nhiều threads đọc/ghi. Mỗi message cần:

1. Kiểm tra nguồn message và quyền/capability của producer.
2. Validate tenantId, eventId, resourceId, schemaVersion.
3. Mang immutable tenant scope trong context **của message đó**.
4. Query source và update projection bằng cặp tenant+resource.
5. Chống event trùng/sai thứ tự bằng revision và idempotency.
6. Không ACK/checkpoint trước khi side effect phù hợp hoàn tất.

Nếu consumer nhận message hợp lệ nhưng được phép cập nhật **chỉ một tập tenants** theo service account, phải kiểm tra tenant nằm trong tập ấy. Tin toàn bộ tenantId trong event JSON chỉ vì message đến từ queue có thể khiến một producer bị chiếm quyền tác động tới các tổ chức khác.

## 17. Sao lưu, di chuyển tenant và xóa dữ liệu

Phân lập theo khóa/query cần tồn tại cả trong **backup/restore, data migration, GDPR/privacy deletion hoặc quy trình đóng tài khoản doanh nghiệp**. Một delete API thành công không chứng minh mọi bản sao đã biến mất.

### 17.1. Các bản sao cần kiểm kê

~~~text
MongoDB source            Course, reviews, attachments metadata
Cassandra read models     courses_by_id, courses_by_tenant_month
Redis                     cache, rate limit, session, idempotency
Neo4j                     Course nodes và relationships
Search index              Public/private document projection
Events/CDC/outbox         Change records, delete events, DLQ
Object storage            Exports, videos, backups, snapshots
Observability             Logs, traces, metrics
~~~

Mỗi loại có retention/replication/backup lifecycle riêng. Nếu tenant rời hệ thống:

- Xác định **source authority** và trạng thái deletion có idempotency/operation ID.
- Ngừng cấp quyền truy cập và/hoặc xóa dữ liệu theo policy.
- Xóa/ẩn nguồn và phát event **tenant-scoped** cho projections.
- Reconcile Cassandra/Redis/Neo4j/search bằng key và revision phù hợp.
- Quản lý xóa dữ liệu trong exports, snapshots, backups và logs theo quy định/retention.
- Bảo đảm không có event cũ/backfill hồi sinh bản ghi đã xóa.
- Xác nhận kết quả, lưu audit tối thiểu được phép.

### 17.2. Tenant migration có thể làm key/partition đổi

Khi chuyển org-A từ shared cluster sang dedicated cluster:

1. Xác định **stable tenant identity** bất biến giữa hai nơi.
2. Tạo schema/index/roles/credentials mới.
3. Snapshot/backfill với tenant filter tại nguồn.
4. Catch-up các mutations sau snapshot; dùng revision/checkpoint.
5. Reconcile document IDs, counts, nested relationships, cache, search, deletes.
6. Chuyển route/config chỉ cho org-A sau khi đủ dữ liệu.
7. Theo dõi dual reads/writes nếu có và rollback có kiểm soát.
8. Thu hồi credentials/routes cũ và xử lý bản sao theo retention.

Không lấy dữ liệu từ shared MongoDB bằng query **không tenant filter** rồi mới lọc ở destination. Việc copy toàn bộ source vào bộ nhớ, file tạm hoặc log trong migration đã là truy cập dữ liệu khác tenant không cần thiết.

### 17.3. Backup restore có thể tạo cross-tenant overwrite

Một restore theo tenant cần biết đúng **target tenant ID/cluster**, migration mapping và định danh resources. Nếu restore org-A vào database chung với org-B mà dùng upsert theo **courseId đơn lẻ**, có thể ghi đè dữ liệu org-B. Trước restore, dùng dry-run, unique key tenant-aware, số lượng mục dự kiến và validation sau restore.

## 18. Các lỗi bảo mật và failure modes thực tế

| Lỗi | Nguyên nhân | Biện pháp |
| --- | --- | --- |
| **BOLA/IDOR** | User org-A gọi /courses/{idB} rồi backend findById không tenant | Authorize tenant + object, query bằng cặp tenant+ID |
| **Mass assignment** | JSON body cho sửa tenantId/ownerId/status tùy ý | Input DTO allowlist, tenant immutable, role checks |
| **NoSQL query injection** | Merge raw filters, dùng dynamic operators/field names từ client | Typed query builder, allowlist, validation |
| **Cache-key collision** | Redis key chỉ có courseId | KeyFactory bắt buộc tenant+resource |
| **Cache value mismatch** | Key đúng nhưng value chứa document org-B | Kiểm tra tenant/ID trước DTO, alert/quarantine |
| **Overly broad update/delete** | updateMany/deleteMany không tenant | Scope predicate + authorization + count limit |
| **Aggregation leak** | Count/facet/$lookup không gắn tenant | Tenant scope trong pipeline và mọi join target |
| **Graph traversal leak** | Start node thuộc org-A nhưng target org-B | Path/edge/target tenant policy |
| **Cassandra hot tenant** | Partition chỉ tenantId, quá rộng | Bucket/shard theo access pattern, quota |
| **Search alias bypass** | App chấp nhận raw index name | Backend-controlled index, credentials và query.filter |
| **Cursor replay across tenant** | Token thiếu scope binding | Signed/stateful cursor gắn tenant/principal/query |
| **Stale visibility** | PRIVATE/delete event chưa tới cache/index | Source reauthorization, lag SLO, fail closed |
| **Tenant context contamination** | ThreadLocal/global variable reuse | Explicit immutable scope, Context propagation đúng |
| **Export/backup leak** | Job/bucket path không scoped | Job authorization và storage permissions |
| **Event payload forged** | Consumer tin tenantId trong raw message | Authenticated producer, ACL, schema/provenance |
| **Timing/existence side channel** | 403/404/count/error khác nhau tiết lộ object | Error policy nhất quán, hạn mức và kiểm thử |

### 18.1. Phân biệt BOLA/IDOR với injection

Nếu API dùng **findById(courseId)** và trả document của người khác, đó là lỗi **broken object-level authorization (BOLA)/insecure direct object reference (IDOR)** ngay cả khi không có ký tự đặc biệt hay injection payload nào.

Nếu API nhận raw query JSON và người dùng thêm **$or**, **$ne** hoặc đổi tenantId để bypass predicate, có thể xuất hiện **NoSQL query injection/filter manipulation**. Cả hai có thể cùng tồn tại nhưng cần biện pháp khác nhau: **authorization invariant** cho BOLA, **typed parameterization/allowlist** cho injection.

### 18.2. Sự cố cần fail closed

Các tình huống không nên tiếp tục truy vấn theo một tenant mặc định hoặc trả raw cached data:

- Không xác định được principal/tenant membership.
- Không đọc được authorization policy và policy yêu cầu kiểm tra hiện hành.
- TenantScope bị thiếu hoặc mismatch với document trả về.
- Cursor thuộc tenant khác, hết hạn hoặc chữ ký không hợp lệ.
- Event producer không được phép gửi thay đổi vào tenant.
- Database credential/ACL/tenant router bị cấu hình sai.

**Fail closed không có nghĩa trả 500 cho mọi lỗi.** Có thể chọn 401, 403, 404 hoặc 503 theo hợp đồng API và mức độ tiết lộ thông tin chấp nhận được, nhưng không lấy lỗi hạ tầng/security làm lý do bỏ qua giới hạn tenant.

## 19. Kiểm thử tenant isolation: ưu tiên test phủ định

Test chỉ có một tenant thường không phát hiện lỗi. Bộ dữ liệu kiểm thử cần **tối thiểu hai tenant có business IDs trùng**, thêm dữ liệu private/public và quan hệ liên tenant bị cấu hình sai để xác minh các hàng rào.

### 19.1. Dataset có chủ ý

| Key | Tenant | Course | Status | Title | Kỳ vọng |
| --- | --- | --- | --- | --- | --- |
| A1 | org-A | course-100 | PUBLISHED | Java nền tảng A | User org-A được đọc |
| B1 | org-B | course-100 | PUBLISHED | Java chuyên sâu B | User org-A không thấy |
| A2 | org-A | course-200 | PRIVATE | Java nội bộ A | Student thường không thấy |
| B2 | org-B | course-300 | DRAFT | An ninh B | Không hiển thị public |
| A3 | org-A | course-400 | PUBLISHED | Cấu trúc dữ liệu A | Hiển thị và count đúng |

Tạo thêm Redis cache entries của cả hai tenant có **cùng courseId**, các Neo4j relationships bị nối nhầm tenant, Cassandra partitions đồng tên courseId, và search documents có cùng logical ID nhưng source tenant khác. Test cũng nên có một event **PRIVATE/DELETE** và một cache/search projection stale.

### 19.2. Unit test authorization boundary

~~~java
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.security.access.AccessDeniedException;
import static org.junit.jupiter.api.Assertions.*;

class TenantAccessGuardTest {
    private final TenantAccessGuard guard =
        new TenantAccessGuard();

    @Test
    void allowsMembershipForRead() {
        var principal = new TenantPrincipal(
            "user-1", Set.of("org-A"), Set.of());
        TenantScope scope =
            guard.requireRead(principal, "org-A");
        assertEquals("org-A", scope.tenantId());
    }

    @Test
    void deniesAnotherTenantEvenWhenPathIsValid() {
        var principal = new TenantPrincipal(
            "user-1", Set.of("org-A"), Set.of());
        assertThrows(AccessDeniedException.class,
            () -> guard.requireRead(principal, "org-B"));
    }

    @Test
    void readMembershipDoesNotImplyWritePermission() {
        var principal = new TenantPrincipal(
            "user-1", Set.of("org-A"), Set.of());
        assertThrows(AccessDeniedException.class,
            () -> guard.requireWrite(principal, "org-A"));
    }

    @Test
    void missingPrincipalFailsClosed() {
        assertThrows(AccessDeniedException.class,
            () -> guard.requireRead(null, "org-A"));
    }
}
~~~

Các tests trên kiểm tra logic membership đơn giản; chúng **không chứng minh token đã được xác minh** hoặc membership luôn mới. Cần integration test Spring Security với token/session thật theo security configuration của ứng dụng và test thu hồi quyền.

### 19.3. Unit test Redis KeyFactory

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class TenantRedisKeysTest {
    @Test
    void sameCourseIdAcrossTenantsHasDifferentKeys() {
        String a = TenantRedisKeys.course(
            new TenantScope("org-A"), "course-100");
        String b = TenantRedisKeys.course(
            new TenantScope("org-B"), "course-100");

        assertNotEquals(a, b);
        assertTrue(a.contains(":t:"));
        assertTrue(a.contains(":course:"));
    }

    @Test
    void differentResourceTypesDoNotCollide() {
        var scope = new TenantScope("org-A");
        assertNotEquals(
            TenantRedisKeys.course(scope, "same-id"),
            TenantRedisKeys.idempotency(scope, "same-id"));
    }

    @Test
    void rejectsMissingDynamicId() {
        assertThrows(IllegalArgumentException.class,
            () -> TenantRedisKeys.course(
                new TenantScope("org-A"), ""));
    }
}
~~~

Một key-differentiation unit test **không chứng minh** cache không bao giờ bị rò: còn cần integration test cho value scope, Redis ACL, TTL, invalidation và trạng thái stale. Không log raw key nếu có thể chứa metadata cần bảo vệ.

### 19.4. Unit test result mapper không trả internal fields

~~~java
import org.bson.Document;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CourseResponseMapperTest {
    private final CourseResponseMapper mapper =
        new CourseResponseMapper();

    @Test
    void mapsOnlyPublicFields() {
        Document source = new Document()
            .append("tenantId", "org-A")
            .append("courseId", "course-100")
            .append("title", "Java nền tảng")
            .append("status", "PUBLISHED")
            .append("internalNotes", "private note")
            .append("reviewerEmails",
                java.util.List.of("private@example.invalid"));

        PublicCourseDto dto = mapper.publicCourse(
            new TenantScope("org-A"), source);

        assertEquals("course-100", dto.courseId());
        assertEquals("Java nền tảng", dto.title());
        assertEquals(2,
            PublicCourseDto.class
                .getRecordComponents().length);
    }

    @Test
    void rejectsResultWithDifferentTenant() {
        Document other = new Document()
            .append("tenantId", "org-B")
            .append("courseId", "course-100")
            .append("title", "Không được xem")
            .append("status", "PUBLISHED");

        assertThrows(IllegalStateException.class,
            () -> mapper.publicCourse(
                new TenantScope("org-A"), other));
    }

    @Test
    void rejectsPrivateCourseForPublicResponse() {
        Document privateCourse = new Document()
            .append("tenantId", "org-A")
            .append("courseId", "course-200")
            .append("title", "Nội bộ")
            .append("status", "PRIVATE");

        assertThrows(IllegalStateException.class,
            () -> mapper.publicCourse(
                new TenantScope("org-A"), privateCourse));
    }
}
~~~

**Đây là unit tests cho DTO allowlist và defense-in-depth guard**. Các test không chứng minh MongoDB query đã có tenant predicate; phải kiểm tra repository/driver bằng integration tests hoặc spy đúng contract. Khi serializing JSON, kiểm tra response thực để chắc không có field bất ngờ do framework configuration/custom serializer.

### 19.5. Integration test matrix

| Đường truy cập | Request giả lập | Điều phải xác nhận |
| --- | --- | --- |
| **HTTP path** | Token org-A, path org-B | Từ chối trước DB query |
| **Object lookup** | Token org-A, courseId tồn tại chỉ ở org-B | Trả 404 hoặc policy không tiết lộ existence |
| **Mongo list** | Tenant org-A + filter status | Không có document org-B |
| **Mongo update** | Token org-A, update course org-B | MatchedCount=0; org-B không thay đổi |
| **Mongo bulk** | Payload trộn IDs A/B | Reject hoặc chỉ xử lý A theo policy; không xóa B |
| **Mongo aggregation/$lookup** | Course/review cùng courseId khác tenant | Reviews/count không lẫn |
| **Redis cache** | Hai tenant cùng courseId | Keys khác nhau, value check đúng |
| **Redis cached payload** | Cố ghi org-B value dưới key org-A | Mismatch bị phát hiện, không trả DTO |
| **Cassandra lookup** | Tenant A + courseId của B | Không có row B |
| **Cassandra list** | Tenant A/bucket A, B có same ID | Không có records B |
| **Neo4j traversal** | Graph có edge nhầm đến node B | Query/path chặn và báo data-integrity issue |
| **Search hits** | Multi-tenant index, query Java | Chỉ hit org-A |
| **Search facets/counts** | Tag chỉ tồn tại trong org-B | Không đếm/tag lộ B |
| **Cursor** | Reuse cursor A với tenant B | Reject, không đọc tiếp |
| **Export** | Worker được yêu cầu export B từ user A | Deny và không tạo file chứa B |
| **Event/CDC** | Event ghi nhầm tenantId | Không update projection khác tenant |
| **PRIVATE/delete** | Source đổi PRIVATE, cache/index stale | Sensitive endpoint kiểm tra quyền hiện hành |
| **Missing scope** | TenantScope null hoặc auth lookup lỗi | Fail closed |
| **Admin** | User thường thử admin export/bypass flag | Deny, có audit phù hợp |

Với data source thật, cần kiểm tra cả **positive cases**: user org-B vẫn phải đọc được course của chính họ; điều kiện quá chặt khiến tất cả requests bị chặn cũng là lỗi chức năng, không phải thành công về mặt thiết kế.

### 19.6. Tình huống cạnh tranh và lỗi

Thử:

1. Hai tenants đồng thời ghi cùng courseId, kiểm tra unique constraint không va chạm.
2. Hai updates cùng revision trong một tenant, kiểm tra optimistic concurrency.
3. Một user đổi tenant liên tục qua nhiều requests/concurrent streams, kiểm tra scope không rò qua ThreadLocal hoặc shared state.
4. Redis cache trả entry stale sau khi source PRIVATE, kiểm tra sensitive content endpoint.
5. CDC backfill đọc v17 sau event v18, kiểm tra projection không bị ghi đè sai.
6. Broker consumer crash trước ACK, replay event phải idempotent và không ghi nhầm tenant.
7. User gửi raw JSON chứa **$or**, **$ne** hoặc tenantId trùng để bypass filter; DTO/query builder phải từ chối.
8. Cursor bị sửa, hết hạn hoặc chuyển giữa tenant/role; application phải reject.
9. Driver timeout/connection failure, ensure không fallback sang unrestricted find.
10. Export bị hủy giữa chừng, đảm bảo file tạm và logs không chứa dữ liệu ngoài tenant.

**Không chạy fault/injection tests trên production**, và không dùng dữ liệu khách hàng thật chưa được phê duyệt trong logs/test fixtures.

## 20. Quan sát và cảnh báo tenant isolation

Một tenant scope violation thường không xuất hiện như lỗi 500 rõ ràng; đôi khi nó trông như cache hit hoặc search response hợp lệ. Theo dõi các tín hiệu sau:

| Tín hiệu | Ý nghĩa |
| --- | --- |
| **Authorization deny count** | Có requests bị chặn hoặc client cấu hình sai |
| **Cross-tenant result mismatch** | Query/cache/index trả record ngoài scope — mức nghiêm trọng cao |
| **Missing TenantScope** | Có đường truy cập không qua security boundary |
| **Unscoped storage query detection** | Repository query không có tenant predicate |
| **Redis key/value scope mismatch** | Cache namespace bị trộn hoặc dữ liệu cũ sai |
| **Cursor tenant mismatch/replay** | Token bị chuyển scope hoặc bị thao túng |
| **Export cross-scope attempt** | Endpoint/jobs có nguy cơ trích dữ liệu ngoài quyền |
| **PRIVATE/delete propagation lag** | Search/cache có thể vẫn phơi bày metadata stale |
| **Tenant DB pool/latency quotas** | Noisy neighbor và capacity isolation |
| **Security audit events** | Ai truy cập, tenant nào, operation nào, quyết định nào |

**Cardinality và quyền quan sát:** đừng đưa raw tenantId/userId/email vào metric labels không kiểm soát, hoặc log payload có PII vào dashboard chung. Dùng trace ID, hashed IDs, event type, decision code, service/operation label với policy truy cập phù hợp. Audit đầy đủ có thể lưu ở kênh riêng được kiểm soát/retention đúng.

### 20.1. Phản ứng khi phát hiện mismatch

~~~text
1. Không trả document nghi vấn cho client.
2. Phát cảnh báo tenant-scope violation đã sanitize.
3. Ghi traceId, tenant đã authorize, backend/query shape.
4. Kiểm tra cache/key factory/query builder/indexer có lỗi.
5. Giới hạn endpoint/credential nếu có nguy cơ lộ dữ liệu đang tiếp diễn.
6. Đối soát data affected và đánh giá tác động theo incident policy.
7. Sửa logic, bổ sung regression test và kiểm tra các code paths tương tự.
~~~

Không để handler âm thầm nuốt mismatch rồi trả **Mono.empty()** trên mọi request; cách đó có thể che sự cố suốt nhiều tháng. Nếu cần fail-safe response cho người dùng, vẫn phải báo cáo/quan sát sự cố nội bộ.

## 21. Checklist triển khai cho mỗi endpoint NoSQL

- Đã định nghĩa tenant identity ổn định và mô hình storage isolation?
- User/service đã được **authentication** trước khi chọn tenant?
- Requested tenant có được **authorize** theo role/operation?
- Object-level visibility/owner policy có được kiểm tra?
- Không lấy raw path/header/body tenantId làm scope mà không xác minh?
- Repository/KeyFactory có **tham số TenantScope bắt buộc**, fail closed khi thiếu?
- MongoDB filter/read/write/delete/count/aggregate đều có tenantId?
- MongoDB compound indexes/unique keys đúng business identity?
- Cập nhật/upsert không cho client ghi đè tenantId, owner/role fields?
- Redis key có app/env/service/version/tenant/resource và encode ổn định?
- Cache value được xác minh tenant/resource; TTL/invalidation được quản lý?
- Redis ACL/command rights, credentials và keyspace được giới hạn khi khả thi?
- Cassandra partition key chứa tenant và access-pattern keys phù hợp?
- Cassandra queries không dùng unrestricted ALLOW FILTERING/scan vì thiếu tenant?
- Neo4j traversal kiểm tra tenant/ownership trên node và relationship liên quan?
- Search query tenant ở filter context; facets/counts/PIT/multi-search cũng scoped?
- CDC/outbox/consumer keys, event revision và deletes có tenant identity?
- Pagination token ràng tenant/principal/query/sort và có chống sửa?
- Output dùng allowlisted DTO, không serialize raw DB/Graph/Search document?
- Embedded relations, download URLs, exports cũng theo tenant/visibility policy?
- Không dùng error message khác biệt làm lộ object của tenant khác?
- Admin cross-tenant capability tách riêng và được audit?
- Background/reactive context không dùng global mutable tenant hoặc ThreadLocal không quản lý?
- Quyền/PRIVATE stale được xác minh ở source trước hành động nhạy cảm?
- Có per-tenant quotas, deadlines và bounded query/pagination?
- Có credentials/TLS/encryption/backup/retention phù hợp mức nhạy cảm?
- Có negative integration tests với **hai tenant cùng courseId** và cross-tenant relationships?
- Có alert/incident runbook khi phát hiện scope mismatch?

## 22. Những hiểu lầm phổ biến

**“Người dùng đã đăng nhập nên có quyền đọc mọi Course.”** Sai. Authentication chứng minh identity, không cấp mọi tenant/object permissions.

**“Có tenantId trong URL là đủ.”** Không. Giá trị URL do client chọn, phải kiểm tra membership và role.

**“JWT có tenantId là luôn đáng tin.”** Không nếu token chưa được xác minh; kể cả token hợp lệ, quyền có thể bị thu hồi hoặc thiếu entitlement cho hành động.

**“TenantScope object tự cấp quyền vì tên class là AuthorizedTenant.”** Không. Quyền đến từ security flow/authorizer, không từ constructor hay kiểu dữ liệu.

**“UUID ngẫu nhiên làm IDOR không thể xảy ra.”** Sai. ID khó đoán không thay object-level authorization.

**“Thêm tenantId vào mọi response là đã phân lập.”** Sai. Tenant phải được kiểm tra trước query và response; trả tenantId không ngăn rò dữ liệu.

**“Có tenant filter trong findById là đủ.”** Không. Còn list, count, update, delete, bulk, aggregation, export, search, cache và jobs.

**“Đọc toàn collection rồi filter bằng Java vẫn an toàn.”** Không. Đã truy cập dữ liệu ngoài scope, có thể rò qua logs/count/timing/cache và gây tải lớn.

**“unique(courseId) là tốt nhất cho mọi tenant.”** Không. Nếu courseId chỉ duy nhất trong tenant, cần compound identity và unique constraint tương ứng.

**“MongoDB index kiểm tra được quyền user.”** Không. Index giúp integrity/hiệu năng; authorization ở tầng security/DB privilege phù hợp.

**“Merge raw filters sau tenant predicate luôn giữ tenant.”** Sai. Các key trùng, operator và logic OR có thể thay/loãng predicate.

**“Sử dụng prepared statement đã đủ chống đọc chéo tenant.”** Không. Parameterization chống injection, nhưng tenant parameter vẫn phải được authorize.

**“Redis prefix tách quyền tenant hoàn toàn.”** Sai. Một credential có GET mọi keys có thể đọc chéo nếu app gửi key sai.

**“Base64 key ID là mã hóa tenantId.”** Sai. Base64 là encoding, có thể decode được.

**“Nếu Redis cache value sai tenant, cứ trả rỗng và bỏ qua.”** Không nên che lỗi contract/security; cần quarantine/alert và không trả dữ liệu.

**“Cassandra là NoSQL nên query không cần partition key.”** Sai. Thiết kế Cassandra phụ thuộc access path và khóa phân vùng; quét không được thay bằng authorization hậu lọc.

**“Partition key chỉ tenantId luôn tối ưu.”** Không. Tenant lớn có thể tạo hot/wide partition; cần bucket/shard phù hợp.

**“Neo4j query bắt đầu từ Tenant node thì mọi traversal sau đều thuộc tenant đó.”** Không. Edges/shared nodes có thể dẫn tới targets tenant khác; path policy phải rõ.

**“Search hits đã lọc tenant nên aggregations không thể lộ dữ liệu.”** Sai nếu tenant chỉ nằm trong post_filter hoặc các query phụ không scoped.

**“Filtered search alias tự thay authentication/authorization.”** Không. Query tới index gốc/alias khác hoặc credential quá rộng vẫn là nguy cơ.

**“Pagination cursor có ID là đủ, không cần tenant.”** Sai. Token phải gắn với tenant/principal/query và chống sửa, quyền được kiểm tra lại.

**“HTTP 404 và 403 lúc nào cũng nên tiết lộ nguyên nhân chi tiết.”** Không. Cần cân nhắc object existence leaks và policy nhất quán.

**“Mọi trường trong Document đều có thể serialize thành JSON.”** Sai. Phải map DTO allowlist và kiểm tra nested fields.

**“Course PUBLISHED trong search index chắc chắn vẫn PUBLIC ở source.”** Sai. Index/cache có thể trễ sự kiện PRIVATE/delete.

**“Event có tenantId thì consumer được phép cập nhật tenant đó.”** Sai. Phải kiểm tra provenance/producer rights và payload scope.

**“Reactor Context luôn theo ThreadLocal và chứng minh user thuộc tenant.”** Sai. Context propagation và authorization là hai vấn đề khác.

**“Admin có quyền tất cả nên dùng tenantId=null chung repository.”** Không nên. Cần capability/endpoint/audit riêng.

**“Đã xóa dữ liệu MongoDB thì Redis/search/backup cũng biến mất.”** Sai. Mỗi bản sao có retention/deletion/reconciliation riêng.

**“Quotas đủ mạnh thì không cần tenant filters.”** Sai. Quota giúp availability isolation, không ngăn data disclosure.

## 23. Bài tập tình huống

**Câu 1 — Authentication vs authorization.** Một API yêu cầu access token hợp lệ nhưng không kiểm tra tenant. User org-A gọi đường dẫn org-B. Điều gì thiếu?

**Câu 2 — HTTP input.** Service lấy X-Tenant-ID từ request rồi truyền thẳng vào MongoDB filter. Vì sao chưa đủ an toàn?

**Câu 3 — Multi-membership.** User có quyền xem org-A và org-B nhưng chỉ sửa được org-A. Hãy mô tả hai kiểm tra khác nhau cho GET và PATCH.

**Câu 4 — Object-level permission.** User có quyền org-A nhưng không phải giảng viên của course-200 DRAFT. Chỉ tenant filter có đủ không?

**Câu 5 — IDs trùng.** org-A/course-100 và org-B/course-100 cùng tồn tại. MongoDB tạo unique index chỉ trên courseId gây vấn đề gì?

**Câu 6 — MongoDB read.** findById(courseId) trả document org-B trước khi Java kiểm tra tenant. Vì sao nên sửa query thay vì chỉ giữ hậu lọc?

**Câu 7 — MongoDB mutation.** updateMany({status:"DRAFT"}, {$set:{status:"ARCHIVED"}}) chạy từ user org-A. Rủi ro gì?

**Câu 8 — Mass assignment.** Request PATCH cho phép payload có tenantId, ownerUserId, internalNotes. Thiết kế input DTO thế nào?

**Câu 9 — NoSQL injection.** Query builder tạo map tenant trước rồi putAll(userFilters). UserFilters chứa tenantId=org-B. Kết quả?

**Câu 10 — MongoDB $lookup.** Pipeline chính match tenantId nhưng lookup reviews chỉ bằng courseId. Có thể lộ gì?

**Câu 11 — Redis cache key.** Key là course:course-100. Vì sao kết quả có thể bị rò giữa org-A và org-B?

**Câu 12 — Redis namespace.** Key đã có Base64 tenant prefix. Có thể kết luận tenantId được mã hóa bí mật và ACL không cần nữa không?

**Câu 13 — Redis cache value.** Request org-A đọc key org-A nhưng payload có tenantId=org-B. Phải xử lý thế nào?

**Câu 14 — Idempotency key.** Hai tổ chức dùng operationId=purchase-7. Chỉ key idempotency:purchase-7 có thể gây lỗi gì?

**Câu 15 — Redis Cluster.** Toàn bộ khóa của tenant lớn dùng cùng hash tag {org-A}. Rủi ro hiệu năng nào?

**Câu 16 — Cassandra query.** Bảng courses_by_id có partition key (tenant_id, course_id). Service chỉ biết course_id và thử ALLOW FILTERING. Đâu là lỗi thiết kế?

**Câu 17 — Cassandra hot partition.** Bảng danh sách partition theo tenant_id duy nhất, org-A có 50 triệu rows. Hướng thiết kế?

**Câu 18 — Neo4j direct match.** MATCH (c:Course {courseId:$id}) RETURN c có an toàn khi ID chỉ unique trong tenant không?

**Câu 19 — Neo4j traversal.** MATCH từ Course org-A tới Review không có tenant filter trên Review. Graph bị nối sai một edge tới Review org-B. Điều gì xảy ra?

**Câu 20 — Search facets.** Backend dùng post_filter tenantId, còn aggregations theo tags chạy trên toàn index. Có thể rò dữ liệu gì?

**Câu 21 — Search alias.** User org-A được phép tự chọn raw index name/alias qua query param. Vì sao đây là nguy cơ?

**Câu 22 — Continuation token.** Token trang hai của org-A được gửi sau khi user chuyển org-B. Backend nên làm gì?

**Câu 23 — Result projection.** Mongo document có internalNotes, reviewerEmails và pricingRules. API public có nên trả raw Document không?

**Câu 24 — 404 vs 403.** CourseId chỉ tồn tại ở tenant khác. Có nên trả tên tenant thực cho caller để giúp debug không?

**Câu 25 — Export.** User org-A tạo export job, worker dùng quyền admin và query không tenant. Mối nguy?

**Câu 26 — Async ThreadLocal.** Hai requests tenant A/B chạy xen kẽ qua Reactor Scheduler. Nếu code lấy tenant từ global mutable variable, rủi ro?

**Câu 27 — Reactor Context.** Controller đặt tenantId raw từ JSON vào Reactor Context rồi storage đọc. Context đã chứng minh quyền chưa?

**Câu 28 — CDC event.** Indexer nhận sự kiện course-100 của org-B nhưng target ID chỉ là course-100. Điều gì có thể xảy ra?

**Câu 29 — Stale visibility.** Course PRIVATE ở MongoDB nhưng Search index còn PUBLISHED trong 5 giây. Endpoint tải video có thể dựa vào Search hit không?

**Câu 30 — Delete tenant.** MongoDB xóa mọi documents org-A, nhưng Redis/search/event log/exports vẫn chứa dữ liệu. Cần làm gì?

**Câu 31 — Cross-tenant support.** Support admin cần xem nhiều tenant để xử lý sự cố. Có nên dùng tenantId=null ở repository thông thường không?

**Câu 32 — Quotas.** org-A tạo nhiều truy vấn chậm khiến org-B tăng p99. Tenant filters vẫn đúng. Hệ thiếu lớp bảo vệ gì?

**Câu 33 — Response mismatch.** Backend trả document tenant khác do một cache bug. Mapper phát hiện mismatch. Nên log raw payload và trả thành công không?

**Câu 34 — Revocation.** User bị thu hồi quyền giữa lúc export lớn đang chạy. Thiết kế lựa chọn nào để giảm rủi ro?

**Câu 35 — Unique identifier.** Nếu courseId là UUID globally unique, có thể bỏ tenant filter vì khả năng collision cực thấp không?

**Câu 36 — Ownership graph.** Một taxonomy node được chia sẻ hợp lệ giữa nhiều tenants. Có nên bắt mọi node đều có tenantId không? Nếu không, bảo vệ traversal ra sao?

**Câu 37 — Aggregated count.** Dashboard chỉ trả tổng số course, không trả courseId. Có phải thông tin đó không nhạy cảm nên được tính toàn tenants?

**Câu 38 — Migration.** Di chuyển tenant org-A sang database riêng, job backfill dùng SELECT toàn bộ rồi lọc Java ở destination. Vấn đề gì?

**Câu 39 — Cache fallback.** MongoDB query thiếu tenant nhưng Redis key đã có tenant. Trường hợp cache miss có an toàn không?

**Câu 40 — Security test.** Vì sao một bộ tests chỉ có một tenant với IDs duy nhất toàn hệ có thể pass nhưng production vẫn rò dữ liệu?

### Gợi ý trả lời

1. Thiếu **tenant authorization** (membership và hành động), có nguy cơ BOLA/IDOR dù token hợp lệ.
2. X-Tenant-ID do client kiểm soát; phải xác thực principal, kiểm tra quyền vào tenant và tạo trusted scope trước query.
3. **GET** dùng membership/read entitlement, **PATCH** dùng write entitlement và quyền object/state hiện hành; read không suy ra write.
4. Không. Phải thêm **object-level visibility/owner/role policy**, query/filter hoặc kiểm tra quyền tương ứng trước response.
5. Unique chỉ courseId sẽ từ chối một document hợp lệ ở tenant thứ hai; identity cần **(tenantId, courseId)** với compound unique phù hợp.
6. Hậu lọc diễn ra sau khi đã truy cập dữ liệu ngoài quyền và có thể rò qua logs, count, cache, timing; query phải tenant-scoped trước khi I/O.
7. Có thể sửa bản nháp của **tất cả tenants**. Phải dùng tenant predicate, policy kiểm soát bulk, audit và giới hạn số affected rows.
8. Chỉ nhận fields được phép như title/description; tenantId/ownerId/visibility phải từ server/domain policy; validate role và revision.
9. UserFilters có thể ghi đè tenant predicate; dùng DTO allowlist và **Filters.and(trustedTenantFilter, ...)**.
10. Review org-B có cùng courseId có thể bị đếm hoặc trả cùng Course org-A; lookup cần ràng tenant ở join target.
11. Key collides giữa tenants; cache hit có thể trả dữ liệu người khác. Dùng namespace/KeyFactory tenant-scoped.
12. Không. Base64 là encoding có thể giải mã; prefix không phải authorization. Cần app checks, TLS và ACL/credentials phù hợp.
13. **Không trả** dữ liệu; báo scope mismatch, kiểm tra/quarantine entry và cảnh báo. Không che thành cache miss chung.
14. Request org-B có thể bị coi là duplicate của org-A hoặc nhận cached response của A; idempotency key phải có tenant và context phù hợp.
15. Dồn nhiều keys vào một Redis Cluster hash slot, gây hot slot và mất cân bằng; dùng tag theo aggregate/bucket khi multi-key operation cần.
16. Thiếu tenant scope và access-path key, query sai partition design. Cần authorize tenant và bind **đủ partition key**, không dùng ALLOW FILTERING.
17. Dùng **bucket/time/shard** theo access pattern, giới hạn fan-out và quota, kiểm tra sizing/hot partitions.
18. Không. Có thể trả nhiều Course hoặc Course khác tenant; match qua Tenant ownership và/hoặc tenantId cùng object policy.
19. Có thể trả Review org-B qua edge sai. Filter target tenant và xác minh relationship/visibility policy trên path.
20. Aggregations có thể tiết lộ tags/counts tenant khác. Đặt tenant predicate trong query scope của cả hits lẫn aggregations.
21. User có thể trỏ tới index gốc/tenant khác; tên index phải do backend chọn, kết hợp authz/credentials/filter đúng.
22. **Reject cursor không khớp scope** hoặc yêu cầu trang đầu mới, authorize tenant lại; token cần ký/chống sửa và ràng query.
23. Không. Trả **DTO allowlist** chứa đúng fields public và kiểm tra nested visibility; raw Document có thể lộ nội bộ/PII.
24. Không nên mặc định tiết lộ tenant/resource existence. Trả 404 hoặc lỗi theo chính sách thống nhất, giữ thông tin debug ở audit bảo vệ.
25. Job có quyền DB rộng, dễ xuất dữ liệu mọi tenants; phải lưu/kiểm tra authorization scope và query theo tenant trong worker.
26. Thread/request có thể dùng nhầm scope của nhau. Truyền immutable TenantScope theo lời gọi/context đúng, không global state.
27. Chưa. Context chỉ vận chuyển giá trị; tenant phải được authenticate/authorize trước.
28. Sự kiện B có thể ghi đè search document của A; dùng deterministic key chứa tenant+course và revision.
29. Không. Search là projection eventual; endpoint nhạy cảm phải kiểm tra nguồn có thẩm quyền/quyền hiện hành hoặc fail closed.
30. Kiểm kê và xử lý **mọi bản sao**, event/backup retention, tombstones, reconciliation, audit và chống replay hồi sinh.
31. Không. Thiết kế **admin capability/endpoint riêng**, scope rõ, least privilege, audit và break-glass theo policy.
32. Thiếu **availability isolation**, như per-tenant quota/concurrency, resource budget, partitioning và circuit breakers.
33. Không. Fail closed, không trả document, ghi alert/log đã sanitize và điều tra nguồn mismatch; không log PII raw.
34. Chọn revocation policy: reauthorize theo batch, TTL job grant, cancel/export link expiration, giới hạn output và source validation.
35. Không. Không thể dựa vào ID khó đoán để thay object-level authorization, nhất là IDs có thể lộ từ logs/links/events.
36. Không nhất thiết. Shared node phải có policy rõ; constrain đường đi và target resource thuộc tenant, không để traversal từ shared node tới private data tenant khác.
37. Không. Counts/facets cũng là thông tin có quyền, phải tính trên tenant/visibility scope đã được cấp.
38. Job đã đọc dữ liệu tenant khác vào bộ nhớ/IO ngoài phạm vi, gây rò và tải lớn; filter ở **source query**, chỉ copy org-A.
39. Không. Cache miss làm fallback MongoDB query không scoped và có thể trả Course tenant khác; cả hai nguồn phải giữ tenant boundary.
40. Không có collisions/negative examples nên các repository thiếu tenant predicate vẫn pass. Cần **hai tenant cùng resourceId**, roles khác nhau, cache/key/facet/graph và failed-authorize assertions.

## Ghi nhớ

**Phân lập dữ liệu theo tổ chức phải được đảm bảo từ khóa, qua truy vấn, tới kết quả trả về.** Trong Java, xác thực principal, kiểm tra membership và quyền hành động trước khi tạo **trusted TenantScope**. Với MongoDB, dùng **tenant-scoped filters và compound indexes** trên read/write/delete/aggregation; với Redis, dùng **key namespace theo tenant và kiểm tra cache value** nhưng không coi prefix là ACL; với Cassandra, đặt tenant vào **partition/access key** đúng thiết kế; với Neo4j, giới hạn **ownership paths và những node/relationship liên quan**; với search và CDC, dùng **tenant-aware document IDs, query filters, event keys và revision**. Trước HTTP response, xác minh scope/visibility và map sang **DTO allowlist**, bao gồm nested objects, counts, pagination, export và background jobs. Dữ liệu cache/index có thể stale, nên hành động nhạy cảm phải kiểm tra **quyền hiện hành tại nguồn có thẩm quyền**. Kiểm thử bằng ít nhất hai tenants **có cùng resource ID**, chú trọng các trường hợp truy cập sai phạm vi, và cảnh báo mọi tenant mismatch thay vì che lỗi.
