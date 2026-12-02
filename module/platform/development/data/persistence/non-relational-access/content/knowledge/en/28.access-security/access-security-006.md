# Tham số hóa truy vấn và ngăn dữ liệu đầu vào trở thành toán tử ngoài dự kiến

## 1. Bối cảnh: injection trong NoSQL không chỉ là dấu nháy đơn của SQL

Trong chương **Bảo mật truy cập** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java sử dụng các kho lưu trữ document, key-value, wide-column và graph như MongoDB, Redis, Cassandra và Neo4j. Bên cạnh tính đúng của chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi, **ranh giới giữa dữ liệu do người dùng cung cấp và cấu trúc lệnh gửi đến datastore** là một bất biến an ninh không thể bỏ qua.

Ví dụ, một API tìm người dùng theo địa chỉ email có thể có ý định:

```text
GET /api/users?email=alice@example.org
    -> Search tenant t-7 for document whose email exactly equals value
    -> Return only authorized fields
```

Nhưng nếu Java nhận trực tiếp JSON của HTTP request rồi xem nó như một phần của MongoDB filter, đối tượng:

```json
{
  "email": { "$ne": null }
}
```

có thể bị diễn giải thành điều kiện **email khác null** thay vì chuỗi email cụ thể. Tương tự, dữ liệu đầu vào ghép vào Cypher có thể đổi mô hình `MATCH/WHERE`, còn ghép vào CQL có thể biến input thành cú pháp. Redis không có SQL query language tổng quát, nhưng ứng dụng vẫn có thể tạo lệnh khác mong đợi khi chọn command/key/script dựa trên input không tin cậy.

**Mục tiêu của tham số hóa** không phải “xóa các ký tự xấu”, mà là bảo đảm **input luôn được xử lý như một giá trị dữ liệu tại vị trí cho phép, không được quyền thay đổi toán tử, logic filter, tên bảng/collection, nhãn graph, câu lệnh, script hoặc phạm vi truy cập**.

### 1.1. Tình huống xuyên suốt

Hệ thống quản lý đơn hàng có:

- **MongoDB**: nguồn có thẩm quyền cho `Order` và `Customer`.
- **Redis**: cache/order receipt và rate-limit state.
- **Cassandra**: sự kiện/audit theo partition key.
- **Neo4j**: quan hệ giữa khách hàng, đơn hàng và sản phẩm.

Một request hợp lệ muốn đọc đơn hàng `o-42` thuộc tenant `t-7`. Java phải bảo đảm:

1. `tenantId` được lấy từ principal đã xác thực hoặc ràng buộc tin cậy.
2. `orderId` là **giá trị**, không được giải thích thành query operator.
3. Query thực thi vẫn giữ predicate tenant và authorization, kể cả khi người dùng truyền ký tự đặc biệt, object hoặc mảng.
4. Không cho caller lựa chọn collection/table, CQL statement, Cypher label, Redis command hay script tùy ý.
5. Result chỉ gồm fields caller được phép đọc; tham số hóa **không tự thực hiện phân quyền**.

### 1.2. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **NoSQL injection, operator injection, query-structure injection, command/script injection**, phân biệt với truy vấn hợp lệ chứa ký tự đặc biệt.
2. Tách **cấu trúc truy vấn tin cậy** khỏi **giá trị đầu vào được ràng buộc** trong các Java drivers.
3. Dùng **MongoDB typed BSON/Filters/Spring Data Query** đúng cách; không đưa untrusted JSON thành operator.
4. Dùng **Neo4j Cypher parameters** cho property values và cho biết vì sao nhãn, relationship types hoặc query fragment động cần allowlist/template khác.
5. Dùng **Cassandra PreparedStatement/BoundStatement** để truyền giá trị CQL và kiểm soát table/column/ordering bằng cấu trúc đã chọn trước.
6. Dùng **Redis typed commands**, key namespace, fixed Lua scripts với tách `KEYS/ARGV` và quyền truy cập giới hạn.
7. Phân biệt **validation, parameterization, authorization, least privilege, output minimization và resource budgets**; không coi bất kỳ lớp nào thay toàn bộ các lớp còn lại.
8. Kiểm thử input bất thường, mixed JSON types, tenant escape, RegEx/SpEL/JSONPath, dynamic sort/filter, lỗi và logging.

### 1.3. Phạm vi kỹ thuật

Các ví dụ dùng **Java 17+** và API phổ biến của MongoDB Java Sync Driver, Spring Data MongoDB, Cassandra Java Driver 4.x, Neo4j Java Driver và Lettuce/Spring Data Redis theo phiên bản tương thích. Mẫu code mang tính giáo dục; tên namespace/overload của library có thể thay đổi theo version. **Không có cú pháp binding phổ quát cho tất cả NoSQL engines**: MongoDB thường xây **BSON AST có kiểu**, Cypher/CQL có **tham số**, còn Redis dùng **command arguments và key/value**.

## 2. Mô hình tư duy: dữ liệu, cú pháp, quyền và tài nguyên

### 2.1. Tách bốn tầng trách nhiệm

```mermaid
flowchart TD
    A[HTTP/client input: untrusted] --> B[Parse strict DTO + validate value types]
    B --> C[Authorization: principal, tenant, resource policy]
    C --> D[Choose fixed query/command template]
    D --> E[Bind typed values into allowed positions]
    E --> F[Datastore with least-privilege credentials]
    F --> G[Limit result, redact output, audit decision]
```

| Lớp | Câu hỏi bảo vệ | Không thay thế được |
|---|---|---|
| **Parse/validation** | Field này đúng kiểu và giới hạn? | Không thể ngăn injection nếu sau đó ghép string tạo query |
| **Parameterized/typed query** | Input có thể đổi toán tử/cú pháp không? | Không xác định người dùng được phép đọc bản ghi nào |
| **Authorization** | Chủ thể có quyền với tenant/resource/action không? | Không tự làm script/statement chống injection |
| **Least privilege** | Nếu app bị khai thác, credential có quyền hạn tới đâu? | Không sửa được business logic và rò dữ liệu từ API |
| **Resource limits** | Query có thể dùng hết CPU/heap, trả toàn bộ collection không? | Không sửa lỗi phân quyền hoặc injection |
| **Output minimization** | Fields và số bản ghi có được kiểm soát không? | Không thay đổi tính an toàn của query builder |

**Không có danh sách “ký tự bị cấm” nào đủ chung**. Email có dấu cộng, tên người có dấu nháy, path có dấu chấm hay đoạn text chứa `$` đều có thể là dữ liệu hợp lệ. Nếu chúng đi vào **giá trị đã bind hoặc BSON typed value**, chúng không tự biến thành toán tử.

### 2.2. Source → Sink: luồng taint của input

```text
Source (untrusted):
  query params, JSON body, headers, uploaded CSV,
  decoded JWT claims chưa xác minh, message broker payload,
  cache/DB value do user điều khiển

Transform:
  parse, validate, canonicalize, domain authorization

Sensitive sinks:
  MongoDB query BSON/aggregation pipeline
  Neo4j Cypher query text
  Cassandra CQL statement text
  Redis command name/key/script
  Spring Data @Query, SpEL, dynamic sort/filter
```

Một giá trị lấy từ database **không tự trở thành trusted**. Nếu user từng lưu tên field `"$where"` vào hồ sơ, rồi admin job lấy dữ liệu đó ghép vào MongoDB query, dữ liệu vẫn có thể gây **second-order injection**.

### 2.3. Ranh giới “giá trị” và “toán tử”

MongoDB filter cần cấu trúc:

```json
{
  "tenantId": "t-7",
  "email": "alice@example.org"
}
```

Ở đây `email` là field name được code chọn, còn `"alice@example.org"` là value. Nếu API cho phép field `email` có value là **một object chứa key bắt đầu bằng dấu dollar**, query engine có thể hiểu:

```json
{
  "tenantId": "t-7",
  "email": {"$ne": null}
}
```

Lỗi xảy ra **khi application cho untrusted object giữ quyền định nghĩa cấu trúc filter**. Phương án tốt là parser chỉ nhận `String email` và code sử dụng `Filters.eq("email", email)`; JSON object khác kiểu phải bị từ chối ở API boundary, không được pass-through.

### 2.4. Structural injection không chỉ xuất hiện trong WHERE

Người dùng có thể được phép chọn **cách sắp xếp** hoặc **field lọc**. Tuy nhiên những vị trí sau thường là **cấu trúc**, không phải value:

- MongoDB field path, pipeline stage name, update operator.
- Cypher node label, relationship type, property key, clause name.
- CQL keyspace/table/column, clause syntax, type identifier.
- Redis command name, script source, key prefix/namespace.
- Aggregation expression, dynamic regular expression, JSONPath/SpEL expression.

Không có lời hứa rằng **bind parameter** có thể thay thế tất cả identifiers hoặc operators. Nếu nghiệp vụ cần chọn field/operation, dùng **enum/allowlist chuyển thành template tin cậy**, rồi vẫn bind value.

## 3. Threat model: ai điều khiển phần nào?

### 3.1. Entry points phổ biến trong hệ Java

| Entry point | Dữ liệu không tin cậy | Rủi ro khi nối thẳng |
|---|---|---|
| `GET /users?filter=...` | Free-form filter JSON/string | Operator/structural injection |
| `POST /search` | JSON object tự do | Thao túng `$or/$regex/$where` hoặc aggregation stage |
| Sort/filter query params | Field name, direction, nested path | Sort theo field nhạy cảm, regex scan hoặc bypass filter |
| `@Query` và SpEL | Expression/context dynamic | Chuyển input thành expression/cú pháp |
| CSV import/admin jobs | Dữ liệu từng do user tạo | Second-order injection |
| Saved dashboard query | Stored filter definition | Re-run với quyền admin cao hơn |
| Broker event | Field name, tenant ID, script selection | Cross-tenant update/projection poisoning |
| Graph traversal API | Labels, edge types, depth, variable length | Cypher structure/DoS nếu ghép chuỗi |
| Redis cache APIs | Key name, prefix, command options | Cross-tenant key overwrite, Redis Lua injection nếu script động |

### 3.2. Tài sản cần bảo vệ

- Confidentiality: danh sách user/đơn hàng khác tenant, secrets và metadata nhạy cảm.
- Integrity: giá, số dư, quyền, inventory, graph edge, cache và audit log.
- Availability: regex tốn tài nguyên, full collection scan, graph traversal không giới hạn, CQL fan-out, Redis KEYS trên production.
- Auditability: log source/operation/tenant và các cảnh báo về input không hợp lệ mà không lưu secret.

### 3.3. Ví dụ threat scenario hoàn chỉnh

```text
Caller được phép đọc Order trong tenant t-7.
Caller gửi filter dạng JSON thay vì orderId String.
Application dùng filter JSON làm query document rồi bổ sung tenant
nhưng thứ tự merge/override sai.
Đến MongoDB, filter thay đổi điều kiện hoặc loại bỏ tenant guard.
API dùng credential service account có quyền đọc tất cả tenant.
=> Cross-tenant data leak.
```

Ngay cả khi injection bị ngăn, lỗi authorization vẫn có thể làm lộ dữ liệu nếu query mặc định không có tenant predicate. **Defense-in-depth**: strict request DTO, fixed query template, tenant from authenticated principal, allowed projections, least-privilege database roles và tests cross-tenant.

### 3.4. Không nhầm “escape input” với “bind parameter”

Chuỗi:

```text
O'Reilly + Keyboard ($Special)
```

là tên sản phẩm hợp lệ. Một số người tìm cách bảo vệ bằng việc thay `'` thành `''`, xóa `$` hoặc escape mọi dấu ngoặc; cách làm đó có thể làm **hỏng dữ liệu hợp lệ** và vẫn bỏ sót các vector khác (đối tượng JSON, identifier, operator, script). Tách AST/typed value hoặc bind marker phù hợp engine là nguyên tắc đáng tin cậy hơn.

## 4. MongoDB: operator injection qua JSON không được kiểm soát

### 4.1. MongoDB query là cấu trúc BSON

MongoDB định nghĩa điều kiện bằng BSON document:

```json
{
  "tenantId": "t-7",
  "status": { "$in": ["PAID", "SHIPPED"] }
}
```

Trong đó:

- `tenantId` và `status` là field names được ứng dụng chọn.
- `$in` là **toán tử truy vấn**, được viết bởi code tin cậy.
- `["PAID","SHIPPED"]` là danh sách giá trị dựa trên policy/đầu vào đã validate.

Một request HTTP có thể chủ động gửi object `{"$ne":null}` thay cho String nếu API bind vào `Map<String,Object>` tùy ý. Khi object đó được đưa thẳng vào filter ở vị trí MongoDB hiểu toán tử, **ý nghĩa của truy vấn thay đổi**.

### 4.2. Phản mẫu: dùng request body làm BSON filter

```java
// PHẢN MẪU: không làm thế này.
@PostMapping("/unsafe-users/search")
public List<Document> unsafeSearch(
        @RequestBody Map<String, Object> rawFilter) {

    Document filter = new Document(rawFilter);
    return userCollection.find(filter).into(new ArrayList<>());
}
```

Hàm này trao cho caller quyền cung cấp key/operator bất kỳ mà MongoDB hiểu. Họ có thể gửi một filter object thay vì email String, thay đổi điều kiện, yêu cầu truy vấn rộng, thậm chí chọn những toán tử/biểu thức không phù hợp với use case.

**Vấn đề không nằm ở `Document` hay `Map` tự thân:** chúng hữu ích khi được code xây từ các giá trị đã tin cậy. Vấn đề là ***dùng toàn bộ cấu trúc dữ liệu không tin cậy làm cấu trúc câu truy vấn***.

### 4.3. Phản mẫu: ghép JSON string

```java
// PHẢN MẪU: userEmail là dữ liệu không tin cậy.
String queryJson = "{ \"email\": \"" + userEmail + "\" }";
Bson filter = Document.parse(queryJson);
```

Chỉ cần input có các dấu nháy, escape sequences hoặc JSON fragments là query string có thể không còn đại diện đúng cho một literal email. Nối chuỗi còn gây lỗi Unicode/escaping và khó kiểm toán. Không dùng `Document.parse` cho một template chứa user input; chỉ dùng JSON parser trên nguồn cấu hình/truy vấn **được kiểm soát và review**, không phải request tùy ý.

### 4.4. Hướng đúng: typed DTO và Filters builder

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import org.bson.Document;
import org.bson.conversions.Bson;
import java.util.ArrayList;
import java.util.List;

final class CustomerLookup {
    private final MongoCollection<Document> customers;

    CustomerLookup(MongoCollection<Document> customers) {
        this.customers = customers;
    }

    List<Document> findByEmail(String tenantId, String email) {
        if (tenantId == null || tenantId.isBlank()
                || email == null || email.isBlank()
                || email.length() > 254) {
            throw new IllegalArgumentException("Invalid lookup input");
        }
        Bson filter = Filters.and(
            Filters.eq("tenantId", tenantId),
            Filters.eq("emailNormalized", normalizeEmail(email)));

        return customers.find(filter)
            .projection(Projections.fields(
                Projections.include("customerId", "displayName"),
                Projections.excludeId()))
            .limit(1)
            .into(new ArrayList<>());
    }

    private String normalizeEmail(String email) {
        // Chính sách canonicalization do domain định nghĩa.
        return email.trim().toLowerCase(java.util.Locale.ROOT);
    }
}
```

`Filters.eq("emailNormalized", value)` tạo **equality condition** với value do ứng dụng cung cấp; dữ liệu chuỗi chứa `$`, dấu nháy hoặc JSON-looking content không trở thành toán tử `$ne` hoặc `$or`. `normalizeEmail` ở đây chỉ minh họa business canonicalization; trong ứng dụng thật phải thống nhất cách xác định địa chỉ email, Unicode và uniqueness tại lúc ghi, không áp phép đổi case bừa bãi cho mọi domain.

**Tách hai loại input:** `tenantId` lấy từ authentication/authorization, không từ một body field do caller tự đổi; `email` là dữ liệu tìm kiếm có kiểu String được validate.

### 4.5. Dùng Filters.in cho danh sách giá trị đã được giới hạn

```java
import com.mongodb.client.model.Filters;
import org.bson.conversions.Bson;
import java.util.List;
import java.util.Set;

Set<String> allowed = Set.of(
    "CREATED", "PAID", "SHIPPED", "CANCELLED");

List<String> requestedStatuses = request.statuses();
if (requestedStatuses == null
        || requestedStatuses.isEmpty()
        || requestedStatuses.size() > 10
        || requestedStatuses.stream().anyMatch(
            s -> s == null || !allowed.contains(s))) {
    throw new IllegalArgumentException("Invalid status set");
}

Bson filter = Filters.and(
    Filters.eq("tenantId", authenticatedTenantId),
    Filters.in("status", requestedStatuses));
```

Ở đây `$in` là operator **do code chủ động chọn**; caller chỉ chọn từ tập giá trị được phép. Validation số phần tử và empty set tránh truy vấn quá tốn tài nguyên hoặc behavior “không filter” do application tự suy ra sai.

### 4.6. Một BSON literal object khác một object diễn giải thành operator

Trong một số mô hình dữ liệu, field thật sự có kiểu BSON object, ví dụ:

```json
{"preferences": {"theme": "dark", "fontSize": 14}}
```

Không thể bảo “mọi object JSON đều là injection”. Một object có thể là **giá trị dữ liệu hợp lệ**, nếu code kiểm soát cấu trúc query, gọi API phù hợp và không chuyển object thành **query operator** hay fragment. Để tìm equality cho object literal, phải hiểu MongoDB semantics về exact document equality, key ordering và cách driver encode. Nếu object do user gửi cần lưu dưới dạng dữ liệu, bind bằng serializer/DTO phù hợp; **không nhét nó như filter document ở top level**.

### 4.7. Không nhận raw MongoDB operators từ public API

Thường nên **từ chối** request kiểu:

```json
{
  "collection": "orders",
  "filter": {
    "$or": [
      {"tenantId": "t-7"},
      {"status": {"$ne": "CANCELLED"}}
    ]
  }
}
```

thay vì “thêm một điều kiện tenant” sau khi parse một filter tùy ý. Một filter parser hỗ trợ `$or`, `$expr` hoặc nested fields là một **query-language implementation** và cần giới hạn grammar, tenant guard, limits, tài nguyên, authentication như một sản phẩm riêng. Với business API thông thường, thiết kế **fixed fields + fixed operators + typed values** đơn giản và kiểm chứng được hơn.

## 5. MongoDB với Spring Data: Criteria, Query và repository

### 5.1. Spring Data Query builder

```java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

final class OrderReadRepository {
    private final MongoTemplate mongoTemplate;

    OrderReadRepository(MongoTemplate mongoTemplate) {
        this.mongoTemplate = mongoTemplate;
    }

    OrderDoc findOne(String authenticatedTenant,
                     String orderId) {
        Query query = new Query(
            Criteria.where("tenantId").is(authenticatedTenant)
                .and("orderId").is(orderId));
        query.fields()
            .include("orderId")
            .include("status")
            .include("totalMinor");
        return mongoTemplate.findOne(query, OrderDoc.class);
    }
}
```

`OrderDoc` là domain class do ứng dụng định nghĩa. Hai field names `tenantId/orderId` được cố định trong code; `authenticatedTenant/orderId` được truyền như values. Cũng cần validate `orderId` về loại/độ dài/format và xác minh principal được đọc Order đó.

### 5.2. @Query với placeholder cho value

Một repository method có thể khai báo:

```java
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.data.mongodb.repository.Query;
import java.util.Optional;

interface OrderRepository
        extends MongoRepository<OrderDoc, String> {

    @Query(
      value = "{ 'tenantId': ?0, 'orderId': ?1 }",
      fields = "{ 'orderId': 1, 'status': 1, 'totalMinor': 1 }")
    Optional<OrderDoc> findAuthorized(
        String tenantId, String orderId);
}
```

Spring Data MongoDB parameter binding ở những APIs/versions tương ứng **mã hóa tham số như values** để một chuỗi không trở thành JSON operator. Đừng tự nối chuỗi từ user input rồi truyền cho `@Query` hoặc `BasicQuery`; hai trường hợp này **không tương đương** với binding.

### 5.3. SpEL trong @Query là ranh giới khác

Spring Data có thể hỗ trợ expression syntax và SpEL trong một số annotation/query contexts. Một expression có quyền đánh giá code/query fragment khác hẳn một placeholder giá trị đơn giản. Nếu user kiểm soát **expression source**, template hoặc raw query string, đó là một bề mặt injection, dù thư viện có hỗ trợ binding cho các tham số thường.

Quy tắc:

1. Ưu tiên `Criteria`/type-safe builders hoặc `?0`, `?1` trong query template cố định.
2. Không đưa input vào **SpEL expression string** rồi evaluate.
3. Không thiết kế public API nhận raw `@Query` annotation fragment, JSONPath hoặc Mongo aggregation expression.
4. Nếu expression là nhu cầu nội bộ, cho code tin cậy định nghĩa fixed expression, chỉ bind **values đã kiểm tra** theo hợp đồng.
5. Review Spring Data version/behavior khi thay framework; không suy rằng mọi expression được escape giống nhau.

### 5.4. Không dùng `BasicQuery(rawJson)` từ request body

```java
// PHẢN MẪU
BasicQuery query = new BasicQuery(request.getRawJsonFilter());
return mongoTemplate.find(query, OrderDoc.class);
```

Nếu UI cần bộ lọc nâng cao, hãy cung cấp một **schema của filter DSL riêng**, ví dụ:

```json
{
  "status": ["PAID", "SHIPPED"],
  "createdAfter": "2026-01-01T00:00:00Z",
  "sortBy": "CREATED_AT",
  "sortDirection": "DESC",
  "pageSize": 50
}
```

Trong Java, parse `sortBy` thành enum, check status list và instant, build `Criteria` từ allowlisted fields; **không chấp nhận** một field tên `"$expr"` hoặc pipeline stages tùy ý.

### 5.5. Projection là bảo vệ bổ sung, không phải thay authorization

Một truy vấn chỉ trả `orderId/status` giảm nguy cơ lộ `paymentToken` hoặc địa chỉ cá nhân khi code có lỗi hiển thị. Nhưng nếu tenant predicate bị bỏ hoặc principal không có quyền, việc chỉ include vài fields vẫn có thể lộ dữ liệu. Cần:

- Tenant filter gắn với identity server-side.
- Resource-level authorization nếu Order private, không chỉ tenant-based.
- Query projection exclude fields không được công bố.
- Response DTO không serialize nguyên entity có secrets.

### 5.6. Reactive MongoDB cũng cần cùng bảo đảm

`ReactiveMongoTemplate` và reactive repositories không tạo “injection immunity” chỉ vì non-blocking. Dù trả `Mono/Flux`, filter AST/Query binding vẫn phải an toàn và authorization phải nằm trong **pipeline thực thi**. Không gọi `subscribe()` thủ công để kiểm tra quyền ở một luồng riêng rồi thực hiện query ở luồng khác; kiểm tra quyền và truy vấn phải được compose đúng scope và business contract.

## 6. MongoDB: field path động, sort, projection và pagination

### 6.1. Field name không phải value

MongoDB Java Driver cho phép gọi:

```java
Filters.eq(fieldName, value)
```

Hàm này giúp encode **value**, nhưng `fieldName` vẫn là một phần **cấu trúc query**. Nếu người dùng được tự chọn `fieldName` thì họ có thể chọn field nhạy cảm, nested path hoặc field làm truy vấn không dùng index. Việc field name không phải là câu lệnh SQL không làm nó trở thành dữ liệu vô hại.

Phản mẫu:

```java
// PHẢN MẪU: caller chọn trực tiếp tên field tùy ý.
String field = request.getParameter("field");
Bson filter = Filters.eq(field, request.getParameter("value"));
```

Ngay cả khi value được bind đúng, API đang **ủy quyền quyền chọn field cho caller**. Nên map enum public sang field nội bộ được phép.

### 6.2. Allowlist với một filter DSL nhỏ

```java
import com.mongodb.client.model.Filters;
import org.bson.conversions.Bson;

enum CustomerSearchField {
    CUSTOMER_ID, EMAIL, STATUS
}

static Bson customerPredicate(
        CustomerSearchField field,
        String value) {
    if (value == null || value.isBlank() || value.length() > 256) {
        throw new IllegalArgumentException("Invalid filter value");
    }
    return switch (field) {
        case CUSTOMER_ID -> Filters.eq("customerId", value);
        case EMAIL -> Filters.eq("emailNormalized", value);
        case STATUS -> {
            if (!java.util.Set.of(
                "ACTIVE", "SUSPENDED").contains(value)) {
                throw new IllegalArgumentException("Invalid status");
            }
            yield Filters.eq("status", value);
        }
    };
}
```

Nếu caller gửi `"paymentToken"` hoặc `"$where"` cho field, parser enum phải từ chối chứ không chuyển qua raw field string. **Allowlist phải do domain owner xác định**, không sinh từ mọi field có trong Java entity hoặc MongoDB document.

### 6.3. Sort field và direction

```java
import com.mongodb.client.model.Sorts;
import org.bson.conversions.Bson;

enum SortKey { CREATED_AT, TOTAL_MINOR, ORDER_ID }
enum SortDir { ASC, DESC }

static Bson safeOrderSort(SortKey key, SortDir direction) {
    String field = switch (key) {
        case CREATED_AT -> "createdAt";
        case TOTAL_MINOR -> "totalMinor";
        case ORDER_ID -> "orderId";
    };
    return direction == SortDir.DESC
        ? Sorts.descending(field, "orderId")
        : Sorts.ascending(field, "orderId");
}
```

`orderId` là tie-breaker; cần bảo đảm kết quả sort có thứ tự ổn định phù hợp query/pagination. Nếu `key=ORDER_ID`, ví dụ này có thể lặp `orderId` hai lần trong sort definition; trong code production có thể xử lý riêng để tránh trùng, nhưng không được bỏ qua yếu tố **sort key uniqueness**.

**Không** nhận sort expression như `"$natural"` hoặc field path bất kỳ từ client, và không cho caller tự chọn nội dung `$project`/`$lookup` hoặc sort toàn collection với field không được index khi API có SLA chặt.

### 6.4. Limit, skip và memory budgets

```java
int limit = Math.min(Math.max(requestedLimit, 1), 100);
var cursor = collection.find(filter)
    .sort(safeOrderSort(key, direction))
    .limit(limit)
    .maxTime(2, java.util.concurrent.TimeUnit.SECONDS);
```

Đoạn code này minh họa **bảo vệ tài nguyên**: limit và server-side max time. Không gọi `skip(1_000_000_000)` tùy ý rồi hy vọng index tránh tốn chi phí; dùng keyset/cursor pagination khi thích hợp. Trong security-sensitive services nên **từ chối** limit không hợp lệ, thay vì âm thầm biến `-500` thành 1 hoặc `0` thành 1 khiến client hiểu sai contract; cách clamp ở trên chỉ minh họa hard cap.

Một query được tham số hóa an toàn vẫn có thể gây **Denial of Service** nếu cho phép wildcard, regex, high-cardinality sort hoặc full collection scan không hạn mức.

### 6.5. Projection cần cố định

Không truyền raw `fields` từ JSON request vào MongoDB `$project`. Những field như `passwordHash`, `ssn` hoặc `apiKey` phải được loại ở query/response layer. Nếu UI được chọn cột hiển thị, chỉ cho chọn từ enum `NAME/STATUS/CREATED_AT` và merge với baseline projection an toàn.

Đối với MongoDB, những nested field paths như `profile.address.city` có thể có ý nghĩa thật; không dùng một regex đơn giản để “chặn dấu chấm” rồi coi đã giải quyết hết. **Allowlist theo trường nghiệp vụ** phù hợp hơn vì dấu chấm vừa có thể là cú pháp path, vừa có thể là dữ liệu trong một field key tùy ngữ cảnh.

## 7. MongoDB: regex và biểu thức điều kiện có thể bị lạm dụng

### 7.1. Bind pattern vẫn cho caller quyền về regex semantics

```java
Filters.regex("displayName", userInput)
```

không phải phép so sánh literal substring. Nếu userInput chứa regex metacharacters, MongoDB sẽ diễn giải chúng theo regular-expression language. Dù Java builder đã tách field/value khỏi JSON structure, **user vẫn đang kiểm soát ngôn ngữ regex**. Nó có thể làm match nhiều hơn dự kiến hoặc gây query tốn tài nguyên.

Ví dụ phản mẫu về intent:

```text
Business requirement: tên chứa đúng chuỗi do user nhập.
Actual code: Filters.regex("displayName", userInput)
Result: pattern được diễn giải như một regex, không phải literal text.
```

### 7.2. Escape regex metacharacters khi tìm literal

```java
import com.mongodb.client.model.Filters;
import org.bson.conversions.Bson;
import java.util.regex.Pattern;

static Bson literalDisplayNamePrefix(String rawPrefix) {
    if (rawPrefix == null
            || rawPrefix.isBlank()
            || rawPrefix.codePointCount(0, rawPrefix.length()) > 64) {
        throw new IllegalArgumentException("Invalid prefix");
    }
    String literal = Pattern.quote(rawPrefix);
    return Filters.regex("displayName", "^" + literal);
}
```

`Pattern.quote` diễn đạt ý định **không xem input như regex** cho các cú pháp được hỗ trợ; phải kiểm thử pattern với regex engine/driver/server thực tế vì Java Pattern và regex engine ở datastore có thể có khác biệt. Với pattern quoted theo kiểu `\\Q...\\E`, cần xác minh MongoDB version/regex behavior. Không áp giả định mọi escape Java đều tương thích mọi engine. Nếu prefix matching là nhu cầu chính, cân nhắc thiết kế field đã chuẩn hóa/index hỗ trợ prefix hoặc search index chuyên dụng.

### 7.3. Bound input không làm regex miễn nhiễm với ReDoS

Ngay cả khi caller không thể thay cấu trúc BSON, một regex cố ý phức tạp vẫn có thể làm quá tải CPU. Để phòng:

- Không mở endpoint “nhận regex tùy ý” cho user thường.
- Giới hạn độ dài, độ sâu, số predicates và loại pattern.
- Ưu tiên literal equality, prefix search có index hoặc full-text search engine có quota.
- Đặt query timeout/maxTimeMS, page limits và rate limiting.
- Test với dữ liệu gần production, query plan/explain và hot-path latency.

**ReDoS và operator injection là hai vấn đề khác nhau**: bind một regex có thể chặn việc sửa query AST nhưng không chặn regex chạy chậm.

### 7.4. Không đưa input vào JavaScript/$where

MongoDB hỗ trợ một số expression/operator có semantics mạnh, và một số phiên bản/cấu hình có hoặc từng có server-side JavaScript mechanisms. Một phản mẫu nghiêm trọng là xây code từ user input:

```java
// PHẢN MẪU: userExpression được nối vào code/query executable.
String expression = "this.totalMinor > " + userExpression;
// Sau đó gửi vào cơ chế thực thi expression/script.
```

Không xây `$where`, server-side JS, aggregation `$function` hoặc script source từ input. Ngay cả khi server đã hạn chế/tắt JS ở version hiện tại, không để ứng dụng cố sử dụng những bề mặt này để đạt tính năng filter đơn giản.

### 7.5. Chuỗi giống toán tử vẫn có thể là dữ liệu hợp lệ

```text
User search: "$ne", "$or", ".*", "{ }", "O'Reilly"
```

Đó có thể là tên sản phẩm, câu hỏi hoặc text người dùng đang tìm. Nếu API nhận `String` và xây equality filter hoặc literal search đúng cách, không cần chặn các ký tự đó. Quy tắc **“xóa mọi dấu dollar”** thường là giải pháp kém, gây mất dữ liệu hợp lệ và không bảo vệ các vị trí structural khác.

## 8. MongoDB: update operators, aggregation và second-order injection

### 8.1. Update operator phải do code chọn

Phản mẫu:

```java
// PHẢN MẪU: application coi raw JSON của caller là update document.
Document update = Document.parse(request.rawMongoUpdateJson());
collection.updateOne(
    Filters.eq("orderId", orderId),
    update);
```

Nếu application cho caller chọn `$set`, `$unset`, `$inc` hoặc replacement document tùy ý, caller có thể sửa fields ngoài hợp đồng (ví dụ `tenantId`, `priceMinor`, `role`) hoặc thực hiện update không idempotent. Cũng nguy hiểm nếu filter thiếu tenant guard.

Một API `PATCH /orders/{id}` nên nhận **đúng những fields user được phép sửa**, không nhận MongoDB operator document.

### 8.2. Typed update builder và version guard

```java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.conversions.Bson;

static UpdateResult renameOrder(
        MongoCollection<Document> orders,
        String tenantId,
        String orderId,
        long expectedRevision,
        String newReference) {
    if (expectedRevision < 0
            || newReference == null
            || newReference.isBlank()
            || newReference.length() > 100) {
        throw new IllegalArgumentException("Invalid update data");
    }

    Bson where = Filters.and(
        Filters.eq("tenantId", tenantId),
        Filters.eq("orderId", orderId),
        Filters.eq("revision", expectedRevision));

    Bson update = Updates.combine(
        Updates.set("reference", newReference),
        Updates.inc("revision", 1));

    return orders.updateOne(where, update);
}
```

`Updates.set` và `Updates.inc` là những **toán tử code tin cậy lựa chọn**. User chỉ cung cấp literal `newReference`, không cung cấp tên field hoặc operator. Điều kiện revision giúp phát hiện race/lost update; `UpdateResult.getMatchedCount()==0` cần được xử lý như not-found hoặc revision conflict theo domain. Không tự retry lệnh tăng version/price khi không biết outcome mà thiếu receipt/idempotency.

### 8.3. Dynamic update path cần allowlist

Phản mẫu:

```java
// PHẢN MẪU
Updates.set(request.getFieldName(), request.getValue())
```

Caller có thể chỉ định `isAdmin`, `status`, `tenantId` hoặc nested path ngoài dự kiến. Một enum `EditableField` map tới những đường dẫn được review; value types phải khác nhau theo field. Không chỉ lọc key có `$` hoặc dấu chấm, vì vẫn còn nhiều fields **hợp lệ về cú pháp nhưng sai về quyền**.

### 8.4. Aggregation pipeline là cấu trúc thực thi

MongoDB aggregation có stages như `$match`, `$project`, `$group`, `$sort`, `$lookup` và ở những phạm vi có quyền, cả những operations ghi như `$merge` hoặc `$out`. Nếu gửi raw pipeline do caller định nghĩa, họ có thể đổi phạm vi, truy cập collection khác, tăng tài nguyên hoặc sửa dữ liệu.

Thay vào đó:

```java
import com.mongodb.client.model.Aggregates;
import com.mongodb.client.model.Accumulators;
import com.mongodb.client.model.Filters;
import java.util.List;

var pipeline = List.of(
    Aggregates.match(Filters.and(
        Filters.eq("tenantId", authenticatedTenant),
        Filters.eq("status", "PAID"))),
    Aggregates.group("$currency",
        Accumulators.sum("totalMinor", "$totalMinor")));

var result = orders.aggregate(pipeline)
    .maxTime(2, java.util.concurrent.TimeUnit.SECONDS);
```

`"$currency"` và `"$totalMinor"` trong code là **field references do lập trình viên lựa chọn**, không lấy từ caller. Nếu cần thống kê theo field người dùng chọn, hãy map từ một enum hạn chế. Những pipeline kết hợp qua `$lookup` cần xét cả quyền truy cập vào collection đích, memory/CPU và output filtering.

### 8.5. Second-order injection từ saved filters

Một admin dashboard cho phép user lưu điều kiện tìm kiếm; ngày hôm sau hệ batch job chạy saved filters dưới tài khoản service có quyền cao. Dù request HTTP mới không chứa payload nguy hiểm, **stored filter vẫn là input không tin cậy**.

Hướng giải quyết:

1. Lưu filter **trong DTO DSL riêng** gồm values/enums, không raw MongoDB BSON operators.
2. Khi thực thi lại, parse/validate theo schema hiện hành và authorization tại thời điểm chạy.
3. Không cấp quyền hệ batch cao hơn mức cần thiết cho dữ liệu user đó.
4. Version saved-filter schema và migration.
5. Audit người tạo, người chạy và data scope mà không lưu full secret.

Đừng xem dữ liệu “đã nằm trong MongoDB của mình” là lý do để bỏ validation trước khi biến nó thành cấu trúc query.

## 9. Neo4j: Cypher injection và tham số cho property values

### 9.1. Cypher là ngôn ngữ truy vấn có cấu trúc

Cypher hỗ trợ `MATCH`, `WHERE`, `RETURN`, `CREATE`, `MERGE`, `SET`, `DELETE`, các patterns quan hệ và subqueries. Nếu Java tạo câu Cypher bằng cách nối trực tiếp một giá trị do caller gửi:

```java
// PHẢN MẪU
String cypher = "MATCH (u:User) WHERE u.email = '"
    + userEmail + "' RETURN u";
session.run(cypher);
```

thì `userEmail` không còn bị ràng buộc là literal string; có thể làm vỡ cú pháp và ảnh hưởng logic. Lỗi còn rõ hơn khi người dùng được cung cấp toàn bộ `WHERE` clause hoặc relationship pattern.

### 9.2. Neo4j Java Driver: bind bằng Parameters

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;
import java.util.List;

record OrderBrief(String id, String status) {}

final class GraphOrderLookup {
    private final Driver driver;

    GraphOrderLookup(Driver driver) {
        this.driver = driver;
    }

    List<OrderBrief> findAuthorized(
            String authenticatedTenant, String orderId) {
        if (orderId == null || orderId.isBlank()
                || orderId.length() > 100) {
            throw new IllegalArgumentException("Invalid order id");
        }
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx -> {
                Result result = tx.run("""
                    MATCH (o:Order)
                    WHERE o.tenantId = $tenantId
                      AND o.orderId = $orderId
                    RETURN o.orderId AS id, o.status AS status
                    LIMIT 1
                    """,
                    Values.parameters(
                        "tenantId", authenticatedTenant,
                        "orderId", orderId));
                return result.list(record ->
                    new OrderBrief(
                        record.get("id").asString(),
                        record.get("status").asString()));
            });
        }
    }
}
```

Trong ví dụ:

- **Toàn bộ câu Cypher là template tin cậy** do Java định nghĩa.
- `$tenantId` và `$orderId` là **parameter placeholders**.
- Driver truyền values riêng khỏi query text; dấu nháy hoặc chuỗi giống Cypher syntax không trở thành clause.
- `Driver` nên là application-level singleton; `Session` có vòng đời ngắn, được đóng sau khi consume result.

Tên database `neo4j` ở đây là ví dụ cấu hình, không lấy từ request. Với đa tenant, database/graph scope có thể khác theo kiến trúc, nhưng **không cho caller chọn arbitrary database**.

### 9.3. Cypher parameters cũng giúp query plan reuse

Tham số hóa không chỉ nhằm bảo mật. Khi query text cố định và chỉ values thay đổi, engine có thể tái sử dụng query plan tùy version/config; ghép mỗi email thành một câu Cypher khác có thể gây churn trong plan cache. Tuy vậy **plan cache hit không phải tiêu chí duy nhất**: index/constraints, cardinality, graph fan-out và query profile vẫn quyết định latency.

### 9.4. Neo4j MERGE với business identity

Một relationship writer an toàn:

```java
import org.neo4j.driver.Values;

session.executeWrite(tx -> {
    tx.run("""
        MATCH (u:User {tenantId: $tenantId, uid: $uid})
        MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
        MERGE (u)-[:PLACED]->(o)
        """, Values.parameters(
            "tenantId", authenticatedTenant,
            "uid", userId,
            "orderId", orderId)).consume();
    return null;
});
```

`:User`, `:Order` và `:PLACED` là **static labels/types**. Values được bind đúng; nhưng vẫn cần:

1. Xác minh principal có quyền tạo quan hệ này.
2. Có uniqueness constraints/indexes cho business IDs theo schema.
3. Không tin rằng `MERGE` ngăn mọi race/duplicate trong mọi topology nếu thiếu constraints.
4. Không để `session.executeWrite` callback chứa side effects ngoài Neo4j có thể bị chạy lại khi transaction được retry.

### 9.5. Parametrization không cứu một Cypher query có logic phân quyền sai

```cypher
MATCH (o:Order {orderId: $orderId})
RETURN o
```

là một truy vấn có tham số, nhưng **thiếu tenant predicate**. Nó vẫn có thể trả Order của tenant khác nếu key trùng hoặc caller có thể đoán orderId. Cần bảo vệ ở business authorization, query filter và role permission, không dùng việc bind làm lý do bỏ kiểm tra quyền.

## 10. Neo4j: labels, relationship types và query fragments động

### 10.1. Những vị trí không được xem là values

Input có thể chọn:

```text
nodeLabel = User | Product | Order
relationshipType = PLACED | BOUGHT | FOLLOWS
sortProperty = createdAt | totalMinor
traversalDepth = 1 | 2 | 3
```

Đây là các phần **cấu trúc hoặc điều khiển truy vấn**, không đơn giản là property values. Khả năng parameterize dynamic labels/types của Cypher phụ thuộc syntax/version được hỗ trợ; dù một phiên bản hỗ trợ dynamic tokens, application vẫn phải **authorize/allowlist** chúng. Không để UI gửi string tùy ý rồi ghép:

```java
// PHẢN MẪU
String cypher = "MATCH (n:" + userLabel + ") RETURN n";
```

### 10.2. Allowlist thành query template đã review

```java
enum GraphView { ORDERS, PRODUCTS }

static String queryFor(GraphView view) {
    return switch (view) {
        case ORDERS -> """
            MATCH (o:Order)
            WHERE o.tenantId = $tenantId
            RETURN o.orderId AS id
            ORDER BY o.createdAt DESC
            LIMIT $limit
            """;
        case PRODUCTS -> """
            MATCH (p:Product)
            WHERE p.tenantId = $tenantId
            RETURN p.productId AS id
            ORDER BY p.createdAt DESC
            LIMIT $limit
            """;
    };
}
```

`GraphView` được parse thành enum, caller không truyền Cypher text. Mỗi template có tenant predicate và limit. Code phải validate `limit` trong miền cho phép, bind bằng parameter như `Values.parameters("tenantId", tenant, "limit", limit)`, và chỉ công bố fields được phép.

### 10.3. Dynamic relationship traversal cần giới hạn

Một endpoint:

```text
GET /users/u-42/recommendations?depth=1000
```

có thể gây traversal rất rộng dù query được tham số hóa, đặc biệt trên graph có supernodes. Cần giới hạn:

- Relationship types được phép.
- Maximum hops/depth.
- Number of results and time budgets.
- Tenant/policy filter cả ở điểm đầu **và trong quá trình traversal** khi thích hợp.
- Chỉ mục cho các anchor nodes.
- Rate-limit, concurrency và cancellation.

Nếu version/syntax Cypher không parameterize hop bounds như giá trị thông thường, hãy **chọn một trong các static query templates đã review**, ví dụ depth 1, 2 hoặc 3; không làm `"...[*1.." + rawDepth + "]"` từ request.

### 10.4. Query text trong APOC/dynamic Cypher là bề mặt nhạy cảm

Những procedures/plugins có thể thực thi Cypher được truyền dưới dạng string, hoặc build query fragment động. Đừng trao user quyền tạo source text cho `apoc.cypher.run` hay cơ chế tương đương. Nếu ứng dụng thực sự cần dynamic Cypher:

1. Chỉ code tin cậy tạo template.
2. Cho phép một tập cố định các variants.
3. Bind các values bằng parameter map riêng.
4. Hạn chế DB permissions và procedures được phép gọi.
5. Test behavior trên đúng Neo4j/extension version.

Đừng coi việc “query nằm trong một string được truyền qua parameter tới procedure” là an toàn khi **procedure ấy sẽ diễn giải string đó thành mã thực thi**.

### 10.5. Cypher regex và full-text

`WHERE n.name =~ $pattern` bind pattern value để không thay Cypher text, nhưng **pattern vẫn có regex semantics**. Không cho public caller truyền arbitrary regex nếu yêu cầu chỉ là tìm tên gần đúng. Dùng property equality, indexed prefix/suffix strategy hoặc full-text index/query có limits; nếu cần literal regex, quote đúng engine và kiểm soát max length/cost.

### 10.6. Không dùng graph search để thay authorization

Một query `MATCH (u)-[:MEMBER_OF]->(team)` không tự chứng minh người gọi có quyền đọc tất cả nodes mà team liên kết nếu dữ liệu đang bị đồng bộ eventual. Authorization có thể cần đọc nguồn policy chính, không dựa đơn thuần vào graph projection có độ trễ.

## 11. Cassandra: tham số hóa CQL bằng PreparedStatement

### 11.1. Vì sao ghép CQL nguy hiểm?

Một phản mẫu:

```java
// PHẢN MẪU: requestOrderId được nối vào statement.
String cql = "SELECT * FROM orders_by_tenant "
    + "WHERE tenant_id = '" + tenantId + "'"
    + " AND order_id = '" + requestOrderId + "'";
session.execute(cql);
```

Người dùng có thể truyền dấu nháy hoặc chuỗi giống CQL syntax, làm lỗi parse hoặc tác động đến logic nếu application xây statement từ những fragments không tin cậy. CQL không giống SQL ở mọi toán tử/grammar, nhưng **nối chuỗi vẫn không phải cách bind giá trị đúng**.

### 11.2. PreparedStatement và BoundStatement

Ví dụ schema:

```cql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    order_id text,
    status text,
    total_minor bigint,
    revision bigint,
    PRIMARY KEY ((tenant_id), order_id)
);
```

Java với Cassandra Java Driver 4.x:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;

final class CassandraOrderReader {
    private final CqlSession session;
    private final PreparedStatement selectByKey;

    CassandraOrderReader(CqlSession session) {
        this.session = session;
        this.selectByKey = session.prepare("""
            SELECT order_id, status, total_minor
            FROM orders_by_tenant
            WHERE tenant_id = ? AND order_id = ?
            """);
    }

    Optional<Row> find(String tenantId, String orderId) {
        if (orderId == null || orderId.length() > 100
                || orderId.isBlank()) {
            throw new IllegalArgumentException("Invalid order id");
        }
        BoundStatement bound = selectByKey.bind(tenantId, orderId);
        ResultSet result = session.execute(bound);
        return Optional.ofNullable(result.one());
    }
}
```

CQL template được chuẩn bị trước, giá trị `tenantId` và `orderId` được bind vào đúng vị trí. Không nối raw input để tạo CQL string. `CqlSession` là driver session thường được dùng lâu dài/thread-safe, khác MongoDB ClientSession hay Neo4j Session transaction-scoped.

**Lưu ý:** Trả `Row` ra khỏi lớp persistence có thể mang dependency driver và dễ deserialize fields sai; API nên map sang DTO có allowlisted fields. Ví dụ dùng `Optional<Row>` để tập trung vào binding; production nên trả `OrderSummary`.

### 11.3. Named bind markers

Một số prepared statements sử dụng named markers theo CQL/driver support:

```cql
SELECT order_id, status FROM orders_by_tenant
WHERE tenant_id = :tenant_id AND order_id = :order_id;
```

Với binding theo tên, code cần dùng identifier/marker API tương ứng của DataStax driver version, không giả định mọi variable name và schema case đều ánh xạ tự động. **Mấu chốt vẫn là câu lệnh có cấu trúc cố định và giá trị được bind.**

### 11.4. Những gì PreparedStatement không parameterize được tùy ý

CQL bind markers chủ yếu đại diện cho **giá trị tại những vị trí CQL cho phép**, không phải tên table/column/keyspace, toàn bộ `WHERE` clause, `ORDER BY` syntax hay `ALLOW FILTERING` statement fragments.

Phản mẫu:

```java
// PHẢN MẪU: table do caller chọn.
String cql = "SELECT * FROM " + request.getTable()
    + " WHERE tenant_id = ?";
```

Ngay cả khi `tenant_id` được bind, lựa chọn table chưa được kiểm soát. Nên có các repositories/template được cấu hình cho tables cố định hoặc map enum vào **static CQL strings**.

### 11.5. Bảo vệ partition-key scope và data volume

Cassandra được tối ưu cho queries theo partition key/primary key đã thiết kế; `ALLOW FILTERING` hoặc fan-out không được coi là “search all tenants” hợp lệ chỉ vì có prepared statement. Cho người dùng chọn predicate/range rộng hoặc bỏ partition key có thể biến một API read thành scan rất tốn tài nguyên hoặc query không được phép.

Cần:

- Bắt buộc `tenant_id`/partition key từ principal.
- Hạn chế query patterns có trong data model.
- Giới hạn số kết quả, page size và query timeout.
- Không cho caller yêu cầu arbitrary CQL `SELECT *` hoặc CQL query text.
- Không sử dụng service credential có quyền quản trị keyspace cho read-only API.

### 11.6. UPDATE có điều kiện và idempotency

```cql
UPDATE orders_by_tenant
SET status = ?, revision = ?
WHERE tenant_id = ? AND order_id = ?
IF revision = ?;
```

Bind `newStatus`, `newRevision`, `tenantId`, `orderId`, `expectedRevision`. LWT conditional update có thể bảo vệ cạnh tranh trong phạm vi được Cassandra hỗ trợ, nhưng vẫn cần đọc **kết quả condition applied**, không coi một ACK mạng là mọi business preconditions đã đúng. Không cho caller truyền chuỗi tùy ý kiểu `"SET status='PAID' WHERE..."` hay gọi arbitrary CQL.

Nếu retry sau timeout có thể unknown outcome, lệnh tăng counter hoặc write thay đổi key/ID không được tự động replay khi thiếu receipt/conditional guard. **Parameterization xử lý cú pháp, không giải quyết exactly-once effect.**

### 11.7. Async Cassandra không thay bảo mật cú pháp

`CqlSession.executeAsync(boundStatement)` trả `CompletionStage`; có thể bọc trong `Mono.defer`. Nhưng việc non-blocking không tự bảo vệ injection. Cùng một prepared statement và authorization checks phải áp dụng dù Java dùng `execute` hay `executeAsync`.

## 12. Redis: không có SQL, nhưng vẫn có command/key/script injection và tenant escape

### 12.1. Phân biệt Redis command với phần giá trị

Redis sử dụng protocol và các **typed commands** như `GET`, `SET`, `HGET`, `HSET`, `INCR`, `EVAL`, `XADD`. Một lệnh được xây qua Java driver phù hợp:

```java
// Lettuce: redis là RedisCommands<String, String> của connection được quản lý.
String value = redis.get(key);
redis.set(key, valueToStore);
```

cho driver serialize command name và arguments theo protocol. Nếu `valueToStore` chứa ký tự xuống dòng, dấu nháy hoặc chuỗi giống Redis command, **nó vẫn chỉ là giá trị của lệnh SET**, không tự trở thành command mới.

**Điều cần tránh** là tự dựng protocol hoặc cho user tùy ý chọn command name, key namespace, script source hoặc số lượng keys:

```java
// PHẢN MẪU khái niệm: tự tạo command text từ request.
String rawCommand = request.getCommand() + " " + request.getKey();
// Gửi rawCommand tới một Redis shell/protocol layer.
```

Không sử dụng `redis-cli` hoặc shell command do user build để thay thế typed Redis client APIs trong service. Nếu yêu cầu truy vấn Redis là một admin console, đó là một sản phẩm có phân quyền/isolated environment và audit nghiêm ngặt, không phải general HTTP endpoint.

### 12.2. Key injection thường là lỗi namespace/ủy quyền, không phải parser

Giả sử:

```text
cache:order:t-7:o-42
cache:order:t-8:o-42
```

Một service cache sai:

```java
// PHẢN MẪU: caller được tự cung cấp entire Redis key.
String key = request.getParameter("key");
return redis.get(key);
```

Khi caller sửa `key` thành key của tenant khác, họ có thể đọc dữ liệu trái phép nếu app service credential có quyền đọc toàn bộ namespace. Redis không cần parse injection payload để lỗi xảy ra: **arbitrary key access đã là một authorization vulnerability**.

### 12.3. Dựng namespace từ business identity đã kiểm tra

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

final class RedisKeys {
    static String safeSegment(String value) {
        if (value == null || value.isBlank()
                || value.length() > 128) {
            throw new IllegalArgumentException("Invalid key segment");
        }
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }

    static String orderSummary(
            String authenticatedTenant, String orderId) {
        return "cache:order:t:" + safeSegment(authenticatedTenant)
            + ":id:" + safeSegment(orderId);
    }
}
```

Đây là một **canonical key format** minh họa nhằm tránh nhập nhằng giữa các segments nếu ID chứa dấu phân tách; không tự biến key thành “được phân quyền”. `authenticatedTenant` phải đến từ trusted principal, `orderId` phải được xác nhận caller sở hữu hoặc có quyền đọc. Kiểm tra key length/encoding và policy migration nếu trước đây đã dùng format khác.

**Redis Cluster:** Nếu ứng dụng dùng hash tags dạng `{...}` để cùng slot cho multi-key operations, cần kiểm soát cấu trúc hashtag do code tạo; không cho caller chèn các dấu ngoặc tùy ý làm thay đổi hash slot. Vấn đề ở đây là **routing và tenant isolation**, không nhất thiết là Redis protocol injection.

### 12.4. Spring Data Redis: typed operations

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

final class OrderCacheRepository {
    private final StringRedisTemplate redis;

    OrderCacheRepository(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void put(String authenticatedTenant, String orderId,
             String serializedSummary) {
        String key = RedisKeys.orderSummary(
            authenticatedTenant, orderId);
        redis.opsForValue().set(
            key, serializedSummary, Duration.ofMinutes(5));
    }

    String get(String authenticatedTenant, String orderId) {
        return redis.opsForValue().get(
            RedisKeys.orderSummary(authenticatedTenant, orderId));
    }
}
```

Typed Redis operations giữ vai trò command/arguments rõ, nhưng caller vẫn có thể gửi `serializedSummary` không hợp lệ hoặc payload chứa PII nếu API không validate. Đặt data schema, size limits, TTL, encryption khi cần và không cho caller tự quyết định TTL rất lớn/negative làm phá chính sách.

### 12.5. Không cho phép arbitrary Redis command

API dạng:

```text
POST /api/redis/execute
{"command":"...", "args":[...]}
```

không phù hợp cho user thông thường. Nó có thể cho phép quét keys, đổi cấu hình, xóa dữ liệu hoặc chạy script tùy theo Redis ACL. Kể cả chỉ cho phép một tập “read commands”, những thao tác như `KEYS` có thể tốn tài nguyên; nên thiết kế **business endpoints** thay vì generic datastore proxy.

Redis ACL có thể giới hạn commands/key patterns, nhưng service credentials thường dùng chung trong nhiều instances; **authorization tại application vẫn bắt buộc**. Không cung cấp quyền admin/CONFIG/FLUSH/DEBUG/EVAL nếu nghiệp vụ không cần.

### 12.6. Redis Scan/Keys cũng có giới hạn

Không cung cấp endpoint:

```java
redis.keys(userPattern);
```

cho public users. `KEYS` có thể gây ảnh hưởng latency khi keyspace lớn; pattern tùy ý còn tiết lộ tên keys khác tenant. Nếu cần duyệt keys, cân nhắc `SCAN` có bounded iteration và **prefix do server sinh**, hoặc tốt hơn duy trì một index/collection riêng cho business lookup. `SCAN` cũng không tự bảo đảm snapshot nhất quán và không thay authorization.

## 13. Redis Lua/Functions: script source phải là mã tin cậy

### 13.1. EVAL cho phép thực thi Lua ở server

Redis có Lua scripting và/hoặc server-side functions ở các phiên bản tương ứng. Nếu Java lấy user input ghép trực tiếp thành script:

```java
// PHẢN MẪU: untrusted expression được chèn vào Lua source.
String lua = "return redis.call('GET', '" + rawKey + "')";
redis.eval(lua, ScriptOutputType.VALUE, new String[] {});
```

thì user không còn chỉ điều khiển key value: input có thể ảnh hưởng script syntax, và mã phía server có quyền theo ACL của connection. Không đưa mã Lua, function name hay command name tùy ý từ request vào script engine.

### 13.2. Script cố định, KEYS và ARGV là giá trị

Một ví dụ giải phóng lease **chỉ khi token còn khớp**, tránh xóa lease của worker mới:

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

final class LeaseRelease {
    private static final String RELEASE_SCRIPT = """
        if redis.call('GET', KEYS[1]) == ARGV[1] then
          return redis.call('DEL', KEYS[1])
        end
        return 0
        """;

    private final RedisCommands<String, String> redis;

    LeaseRelease(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    boolean release(String leaseKey, String ownerToken) {
        Long deleted = redis.eval(
            RELEASE_SCRIPT, ScriptOutputType.INTEGER,
            new String[] { leaseKey }, ownerToken);
        return deleted != null && deleted == 1L;
    }
}
```

Ở đây **Lua source là constant**, còn `leaseKey` và `ownerToken` được truyền qua KEYS/ARGV. Cần gọi với leaseKey do server tạo/authorize, token có đủ entropy và không log secret. Với Redis Cluster, script keys phải tuân thủ **same-slot rule** khi có nhiều keys; ACL/permissions phải cho phép những commands mà script cần.

**Giới hạn quan trọng:** Script atomic theo phạm vi Redis server/command execution thích hợp, nhưng không tạo distributed transaction với MongoDB/Cassandra/Neo4j. Lease có thể hết hạn; nếu bảo vệ một nguồn dữ liệu bền vững, cần fencing/version guards, không chỉ release-if-owner.

### 13.3. EVALSHA/script cache không giải quyết injection

Lưu script trong cache hoặc gọi `EVALSHA` có thể giảm overhead truyền source, nhưng nếu script đã được tạo từ input không tin cậy, rủi ro vẫn tồn tại. Điều bảo vệ là **source đã được review và bất biến**, tham số tách biệt, Redis ACL phù hợp và business authorization.

### 13.4. Redis JSON/path và module-specific syntax

Redis Stack/modules có thể nhận JSONPath, query text hoặc vector search DSL tùy dịch vụ. Những chuỗi này có thể là **ngôn ngữ cấu trúc**, không phải literal value đơn giản. Không giả định mọi API Redis/module đều an toàn chỉ vì core Redis commands là typed. Với search/filter APIs, dùng query parser/bind/escaping đúng module/version hoặc fixed templates + allowlist.

## 14. So sánh ranh giới tham số hóa của bốn kho

| Kho | Cách giữ input thành value | Phần cấu trúc cần kiểm soát | Bẫy phổ biến |
|---|---|---|---|
| **MongoDB** | BSON typed values, `Filters.eq/in`, Spring Data Criteria/binding | Field paths, `$operators`, aggregation stages, update operators, regex semantics | Raw JSON object được hiểu là operator |
| **Neo4j** | Cypher `$parameters` qua Java Driver/Spring Data Neo4j | Labels, relationship types, clauses, traversal depth, dynamic query text, regex | Nối string tạo MATCH/WHERE |
| **Cassandra** | CQL `PreparedStatement` và `BoundStatement` | Keyspace/table/column identifiers, query clauses, partition access patterns | Ghép CQL và chọn table từ request |
| **Redis** | Typed command arguments, `KEYS/ARGV` cho script cố định | Command name, key namespace, script source, module query DSL, ACL | Caller chọn arbitrary key/command/script |

### 14.1. Một API không nên truyền “query string” qua mọi lớp

Phản mẫu kiến trúc:

```text
HTTP JSON {"query":"..."}
   -> Controller.queryString
   -> Service.queryString
   -> Repository.executeRaw(queryString)
   -> MongoDB/Neo4j/Cassandra/Redis
```

Thiết kế tốt hơn:

```text
HTTP typed SearchRequest
   -> Controller schema validation
   -> Domain SearchSpecification with allowed options
   -> Authorization attaches tenant/resource policy
   -> Store-specific query builder / prepared template
   -> Typed DB values and bounded results
```

Nếu cần query builder dùng chung, hãy thiết kế **AST/DSL hạn chế** chỉ có operators được business cho phép, thay vì lấy ngôn ngữ có quyền mạnh nhất của mọi datastore làm public API.

### 14.2. Tại sao parameterization không đồng nghĩa query được ủy quyền?

Một câu:

```cypher
MATCH (u:User) WHERE u.uid = $uid RETURN u
```

đã parameterized, nhưng nếu mọi user được bind một uid tùy ý mà không kiểm tra quyền, vẫn xảy ra **insecure direct object reference (IDOR)**. Tương tự:

```cql
SELECT * FROM orders_by_tenant WHERE tenant_id = ?;
```

nếu `tenant_id` bind từ HTTP header tự khai mà không xác thực. Cần bảo đảm principal, tenant, object ownership, field-level access và read-model freshness theo business policy.

### 14.3. Không nhập nhằng giữa validation và canonicalization

Validation trả lời “input có đúng loại/miền hợp lệ không?”. Canonicalization biến những biểu diễn tương đương thành một dạng chuẩn. Ví dụ email/Unicode/phone IDs có chính sách normalization khác nhau; không tự lower-case toàn bộ giá trị string nếu source dùng case-sensitive IDs hoặc chữ ký dữ liệu dựa trên bytes.

Nếu canonicalize trước khi kiểm tra ownership/uniqueness mà không thống nhất với dữ liệu nguồn, có thể vô tình đọc/sửa nhầm bản ghi khác. **Định nghĩa canonical form cho từng business key rồi áp dụng nhất quán tại write và read paths.**

## 15. Thiết kế API request schema: từ raw JSON sang DTO hạn chế

### 15.1. Không để HTTP quyết định hình dạng query

Phản mẫu:

```java
// PHẢN MẪU: không rõ contract và không giới hạn query AST.
public List<Order> search(@RequestBody Map<String, Object> body) {
    return repository.findByRawFilter(body);
}
```

Thay bằng một request schema độc lập với MongoDB/Cypher/CQL:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.time.Instant;
import java.util.List;

enum OrderStatus { CREATED, PAID, SHIPPED, CANCELLED }
enum OrderSort { CREATED_AT, TOTAL_MINOR }
enum Direction { ASC, DESC }

record SearchOrdersRequest(
    @Size(max = 4) List<OrderStatus> statuses,
    Instant createdAfter,
    @NotNull OrderSort sortBy,
    @NotNull Direction direction,
    @Min(1) @Max(100) int limit
) {}
```

Trên Spring MVC/WebFlux, sử dụng validation với `@Valid`/controller binding phù hợp; cấu hình JSON parser **không chấp nhận những coercions ngoài contract**. Ví dụ caller gửi:

```json
{
  "statuses": {
    "$ne": []
  },
  "limit": "unbounded",
  "sortBy": "PASSWORD_HASH",
  "direction": "DESC"
}
```

phải bị từ chối với lỗi validation/binding thích hợp (không tự chuyển object thành list hoặc String rồi đưa vào query builder). Cần kiểm tra behavior thực tế của Jackson/Spring version, vì mặc định một số frameworks có thể tự coercion số/chuỗi theo cấu hình.

### 15.2. Reject unknown fields và cấu trúc quá sâu

Một public endpoint chỉ có `statuses,createdAfter,sortBy,direction,limit` thì field như `rawQuery` hoặc `$or` phải bị reject, không silently ignore để user tưởng filter đã được áp dụng.

Các biện pháp:

- Configure JSON deserialization để từ chối unknown properties tại endpoint cần strict contract.
- Không bật default polymorphic typing cho arbitrary input, không deserialize tới class tùy ý.
- Giới hạn payload bytes, nested depth, số items trong list/map.
- Chỉ cho enum values được phép; không biến unknown enum thành default rộng nhất.
- Kiểm tra null vs absent: không coi `null` là “bỏ tenant filter”.
- Làm việc với schemaVersion cho event input đã được xác thực từ broker.

**Không được dựa vào validation annotation duy nhất** để bảo vệ query. Sau khi parse, business service vẫn phải quyết định query template và authorization.

### 15.3. Allowlist cần phân biệt quyền và kiểu giá trị

Một filter DSL có thể khai báo:

```json
{
  "filters": [
    {"field": "STATUS", "operator": "IN", "values": ["PAID"]},
    {"field": "TOTAL_MINOR", "operator": "GTE", "value": 100000}
  ]
}
```

Nếu một API thực sự cần DSL này, parser nên định nghĩa **ngữ pháp nhỏ**:

| Field | Operators hợp lệ | Type của value | Điều kiện bổ sung |
|---|---|---|---|
| `STATUS` | `EQ`, `IN` | Enum | IN tối đa 5 giá trị |
| `TOTAL_MINOR` | `GTE`, `LTE` | 64-bit integer | Không âm, không vượt business limit |
| `CREATED_AT` | `GTE`, `LTE` | Instant | Range tối đa theo policy |
| `ORDER_ID` | `EQ` | Validated String | Exact match, tenant-scoped |
| `CUSTOMER_ID` | `EQ` nếu caller được phép | Validated String | Customer authorization bắt buộc |

Không để caller chọn operator `OR ANYTHING`, raw regex, function, table hoặc collection name. Mỗi trường có **type-check riêng**, không biến mọi giá trị thành String rồi ghép query.

### 15.4. Không xây query bằng một Map trộn input và security predicates

Phản mẫu:

```java
Map<String, Object> filter = new HashMap<>();
filter.put("tenantId", trustedTenant);
filter.putAll(userSuppliedMap); // Caller có thể ghi đè tenantId.
```

Vấn đề có thể là **mass assignment/overposting** chứ không chỉ injection. Không cho user cung cấp `tenantId` trong DTO nếu tenant đã được xác thực, hoặc nếu nó là một lựa chọn hợp lệ cho admin, phải authorize rõ từng scope.

Một hướng đúng:

```java
Bson filter = Filters.and(
    Filters.eq("tenantId", authenticatedTenant),
    buildAllowedBusinessCriteria(parsedRequest));
```

`buildAllowedBusinessCriteria` phải trả **BSON AST từ enum/type-safe parameters**, không trả raw JSON do client định nghĩa. Không thêm một raw `$or` có thể phủ định/đi vòng qua điều kiện tenant mà không kiểm soát logic.

### 15.5. Mở rộng DSL nên có resource budget

Nếu cho 50 nested OR groups và mỗi group có 200 values, query dù được build đúng cú pháp vẫn có thể tốn CPU/heap hoặc đánh trúng planner edge cases. Đặt hard caps:

- Số predicates và độ sâu Boolean expression.
- Tổng số list elements và độ dài values.
- Danh sách fields/operators được index hỗ trợ.
- Sort keys, page size, max results và runtime timeout.
- Tần suất query theo user/tenant/API key.

Lưu các quyết định này **ở backend**; UI disable một điều khiển không phải security control.

## 16. Authorization và tenant isolation: tham số hóa là cần nhưng chưa đủ

### 16.1. Tenant từ security principal, không từ raw request

Một endpoint:

```text
GET /api/orders/o-42
Authorization: Bearer <signed-token>
X-Tenant-Id: t-8
```

không nên dùng `X-Tenant-Id` tùy ý làm tenant effective nếu user chỉ được quyền tenant `t-7`. Tenant context cần được suy ra từ principal đã **xác thực chữ ký/expiry/audience/issuer** hoặc được chọn từ tập memberships đã được authorized.

Ví dụ interface domain:

```java
record AuthenticatedCaller(
    String userId,
    String selectedTenantId,
    java.util.Set<String> roles
) {}

record OrderAccessKey(String tenantId, String orderId) {}

OrderAccessKey authorizeRead(
        AuthenticatedCaller caller, String orderId) {
    requireRoleOrPermission(caller, "ORDER_READ");
    validateOrderId(orderId);
    return new OrderAccessKey(caller.selectedTenantId(), orderId);
}
```

`requireRoleOrPermission` và `validateOrderId` là domain functions do ứng dụng triển khai; không phải thư viện mặc định. Nếu selectedTenantId chưa được kiểm tra membership ở auth layer, service phải kiểm tra thêm trước khi tạo access key.

### 16.2. Tenant-scoped query không tự là object-level authorization

Query:

```java
Filters.and(
    Filters.eq("tenantId", tenantId),
    Filters.eq("orderId", orderId))
```

có thể đúng cho mô hình mọi nhân viên tenant đều đọc được Order. Nhưng nếu mỗi Order chỉ cho owner hoặc một nhóm roles đọc, vẫn cần predicate/decision bổ sung như `customerId in allowedCustomerIds`, relationship authorization hoặc policy engine. Đừng nhận một `customerId` do caller gửi là chứng minh ownership.

### 16.3. Least-privilege DB accounts

| Thành phần | Quyền nên có | Quyền cần tránh nếu không cần |
|---|---|---|
| MongoDB Order reader | Read đúng DB/collection | Drop collection, admin, write lên user roles |
| MongoDB Order writer | Read/write collection cần thiết, transaction nếu dùng | Cấu hình server, arbitrary DB |
| Cassandra order query service | SELECT tables cần thiết | CREATE/DROP KEYSPACE, sửa permissions |
| Neo4j graph read service | MATCH/READ phù hợp graph/database | Gọi tùy ý procedures quản trị, WRITE |
| Redis cache service | GET/SET/DEL trong namespace phù hợp | FLUSHALL, CONFIG, admin commands |
| CDC consumer | Read watch/change stream cần thiết | Không cần mở mọi source private collection |

Chi tiết RBAC/ACL khác theo server version/topology, không suy rằng mọi trường hợp **per-tenant** đều có thể thực thi ở DB roles. Nếu nhiều tenants cùng collection/keyspace, ứng dụng vẫn phải bảo vệ predicate/key scope. **Credential không nên là admin** chỉ để xử lý dễ mọi API.

### 16.4. Query result có thể chứa field không được phép

Một Query an toàn về injection nhưng trả:

```json
{
  "orderId": "o-42",
  "status": "PAID",
  "paymentToken": "secret",
  "customerAddress": "..."
}
```

vẫn là data exposure nếu API không được phép tiết lộ fields đó. Dùng projection/DTO whitelist theo role và hạn chế log/trace. Với thông tin giá/payment, đọc từ authoritative source phù hợp và dùng policy/serialization chính xác thay vì trả toàn bộ source document.

### 16.5. NoSQL projections có thể bị trễ

MongoDB Order authoritative có thể rev22 `PRIVATE`, trong khi Redis/search/Neo4j projection còn rev21 `PUBLIC`. Kể cả query được parameterized an toàn, authorization dựa trên projection stale có thể cho đọc dữ liệu sai quyền. Với dữ liệu nhạy cảm, cần **revalidate authorization tại nguồn**, hoặc cơ chế revocation/consistency có SLA đủ mạnh và chứng minh được.

### 16.6. Không lưu tenant-specific session trong static field

Spring singleton bean, MongoClient, CqlSession hoặc Neo4j Driver có thể được dùng chung theo contract. Nhưng `currentTenant`, request authorization, MongoDB ClientSession hay Neo4j transaction không được đưa vào biến static mutable và dùng cho nhiều requests. Trong ứng dụng reactive, `ThreadLocal` tùy ý còn có thể bị mất/trộn state khi đổi scheduler. Truyền principal/tenant bằng tham số tường minh hoặc framework security context phù hợp.

## 17. Bảo vệ ở tầng application và infrastructure

### 17.1. Một yêu cầu truy vấn đi qua nhiều lớp

```mermaid
flowchart TD
    A[Client request] --> B[HTTP auth + rate limit]
    B --> C[Strict deserialization + schema validation]
    C --> D[Domain authorization + tenant]
    D --> E[Trusted query templates + typed values]
    E --> F[DB driver with TLS and least privilege]
    F --> G[Bounded query and output projection]
    G --> H[Redacted audit/metrics]
```

Nếu lớp nào có lỗi, các lớp sau vẫn giảm blast radius. Ví dụ user vượt qua validation vì một field bị coercion, nhưng query builder chỉ có enum allowlist và DB account chỉ đọc collections xác định, impact có thể nhỏ hơn việc cả backend sử dụng administrator credentials và raw query execution.

### 17.2. TLS, authentication và secret handling

Tham số hóa **không bảo vệ network transport**. Kết nối MongoDB, Redis, Cassandra, Neo4j cần:

- TLS khi yêu cầu, xác minh CA/hostname (không tắt verification để chạy nhanh).
- Driver authentication/authorization theo product.
- Secret manager/vault/identity integration, rotation và không hardcode secrets.
- Không log connection URI chứa user/password/API key.
- Timeout/connection pooling, circuit breaker và failure budget.

Không copy production credentials vào ví dụ unit test; dùng test instance hoặc secret injection từ môi trường an toàn. Không commit full connection strings có password vào repository.

### 17.3. Audit security decisions, không log raw payload

Ví dụ log cấu trúc:

```text
event=QUERY_DENIED
service=orders-api
datastore=mongodb
queryTemplate=FIND_ORDER_BY_ID_V2
tenantHash=...
principalRole=ORDER_READER
reason=INVALID_FILTER_TYPE
traceId=...
```

Đừng log nguyên body:

```java
log.warn("Bad query: {}", requestBody);
```

nếu body có secrets/PII. Những payload giống injection vẫn có thể chứa dữ liệu cá nhân; dùng error code và redaction. Tránh đưa `userId`/`orderId`/raw query string thành metric labels có cardinality cao.

### 17.4. Error handling không được rò nội dung nhạy cảm

Khi database trả lỗi parse/permission, response HTTP không nên chứa full MongoDB query, CQL statement with bound sensitive params, Cypher context, stack trace hoặc secrets. Có thể trả:

```json
{
  "code": "INVALID_FILTER",
  "message": "Bộ lọc không hợp lệ",
  "requestId": "req-42"
}
```

Ở logs nội bộ, lưu error class/template ID có redaction. Nếu user cố chọn field không được phép, trả 400/403 theo API contract; không âm thầm bỏ field đó rồi chạy query rộng hơn.

### 17.5. Không để debugging/admin endpoints dùng chung production access

Những endpoint “execute Mongo filter”, “run Cypher”, “execute CQL”, “Redis console” có thể hữu ích cho vận hành, nhưng **phải tách hoàn toàn khỏi public application API**. Nếu thực sự cần:

1. Admin authentication/MFA và approvals.
2. Read-only/least privilege, giới hạn namespace.
3. Audit, TTL session, quota, timeout.
4. Cấu hình riêng, không dùng service account có quyền cao không giới hạn.
5. Hạn chế hoặc disable raw script/DDL/destructive commands.

Một public endpoint raw query với vai trò “chỉ dùng nội bộ” nhưng mở qua reverse proxy vẫn là security risk nghiêm trọng.

## 18. Resource exhaustion: injection không phải rủi ro duy nhất của query động

### 18.1. Query có bind đúng vẫn có thể gây quá tải

Ví dụ:

```text
MongoDB:        regex rộng trên field không index, hoặc skip cực lớn.
Neo4j:          Variable-length traversal qua supernode.
Cassandra:      Query ngoài partition key/khối dữ liệu rất lớn.
Redis:          KEYS trên keyspace lớn, SCAN không giới hạn iterations.
Search store:   Wildcard, aggregation, deep paging hoặc script scoring tốn CPU.
```

Tất cả có thể xuất phát từ truy vấn có value binding đúng. **Tham số hóa chống việc input sửa cú pháp/AST**, còn query budgets chống lạm dụng một truy vấn **hợp lệ về cú pháp nhưng không thể chấp nhận về chi phí**.

### 18.2. Bảng ngân sách truy vấn

| Yếu tố | Chính sách ví dụ | Cách kiểm tra |
|---|---|---|
| Page size | 1–100 items tùy endpoint | Validate DTO, enforce server-side limit |
| Number of predicates | Tối đa 10 điều kiện | Reject input DSL quá phức tạp |
| IN-list length | Tối đa 20 IDs | Validate trước khi build query |
| Regex | Chỉ literal prefix, tối đa 64 code points | Quote/canonicalize, query plan |
| Graph traversal | Tối đa 2–3 hops cho endpoint tương tác | Static Cypher templates |
| Query time | Có timeout/deadline phù hợp SLA | Driver/server timeout, test under load |
| Result bytes | Giới hạn fields/số records | Projection/DTO, backpressure |
| Concurrent requests | Giới hạn theo user/tenant/service | Rate limiter/bulkhead |
| Redis scan | Bounded count và iteration budget | Không cung cấp arbitrary key pattern |

Các con số chỉ minh họa. Cần benchmark trên dữ liệu có phân bố và skew gần thực tế; một tenant nhiều nodes/đơn hàng có thể gây hot path dù query chỉ trả 10 items.

### 18.3. MongoDB index hỗ trợ query được phép

Nếu API yêu cầu:

```text
tenantId = t-7
status IN (PAID, SHIPPED)
sort createdAt descending
```

cần đánh giá compound index theo access patterns, ví dụ `(tenantId, status, createdAt)`, cùng selectivity và cách MongoDB xử lý các operator/sort thực tế. Không tạo một index cho mọi tùy chọn filter mới mà không đo chi phí ghi, memory và query plan.

**Security invariant:** Không cho caller bỏ tenant predicate để “query nhanh hơn” hoặc chọn một field không index rồi scan toàn collection. Việc index tốt hỗ trợ availability, nhưng permission checks vẫn cần.

### 18.4. Cassandra partition-local design

Một bảng `orders_by_tenant` chỉ partition theo tenant có thể tạo **hot partition lớn** nếu tenant có hàng triệu orders. Query có partition key đúng vẫn không tự là low-cost, và một tenant lớn có thể ảnh hưởng neighbors. Có thể cần partition theo `(tenantId, bucket)` hoặc `(tenantId, customerId)` tùy truy vấn và bất biến nghiệp vụ.

Không vì performance mà chuyển sang `SELECT * FROM orders ALLOW FILTERING` lấy raw tenant ID từ client. Thay đổi data model/index/access pattern phải được đánh giá cùng authorization và consistency.

### 18.5. Neo4j high-degree/supernode

`MATCH (u:User)-[:FOLLOWS*1..10]->(v) RETURN v` có thể gây combinatorial fan-out, dù `u.uid` được parameterized. API nên:

- Anchor bằng indexed unique business key và tenant.
- Giới hạn relationship types, hops, result count và time.
- Có query profile trên graph representative.
- Giới hạn đồng thời và nêu rõ kết quả có thể là eventual projection.
- Không cho user chọn arbitrary relationship patterns.

### 18.6. Cache key cardinality và memory DoS

Nếu cache key được tạo từ một query string tùy ý rất dài mà không chuẩn hóa/giới hạn, user có thể tạo **hàng triệu unique keys** và tăng memory Redis. Key namespace typed không giải quyết toàn bộ vấn đề này. Dùng TTL, size limits, rate limits, caching policy theo business intent và tránh cache mọi invalid/raw filter combination.

## 19. Kiến trúc service không để raw query xuyên tầng

### 19.1. Sơ đồ ranh giới rõ ràng

```mermaid
flowchart LR
    A[HTTP typed request] --> B[Request validation]
    B --> C[Principal and tenant authorization]
    C --> D[Domain SearchSpecification]
    D --> E{Store adapter}
    E --> F[Mongo BSON builder]
    E --> G[Neo4j fixed Cypher + params]
    E --> H[Cassandra prepared CQL + bind]
    E --> I[Redis typed commands/key policy]
    F --> J[Bounded result DTO]
    G --> J
    H --> J
    I --> J
```

Tầng domain **không cần biết** cú pháp `$in` hoặc `MATCH`. Nó định nghĩa ý định:

```java
record FindOrdersSpec(
    String tenantId,
    java.util.Set<OrderStatus> statuses,
    java.time.Instant createdAfter,
    OrderSort sortBy,
    Direction direction,
    int limit
) {}
```

Adapter MongoDB ánh xạ `FindOrdersSpec` thành `Filters.and`, adapter Neo4j thành Cypher template với `$parameters`; nếu một adapter không hỗ trợ sort/filter mong muốn, nó phải **từ chối hoặc công khai giới hạn**, không cố “chuyển” raw filter text sang syntax khác để đủ feature.

### 19.2. Build spec từ principal và DTO

```java
FindOrdersSpec toSpec(
        AuthenticatedCaller caller,
        SearchOrdersRequest req) {
    requireRoleOrPermission(caller, "ORDER_READ");
    if (req.limit() < 1 || req.limit() > 100) {
        throw new IllegalArgumentException("Invalid page size");
    }
    java.util.Set<OrderStatus> statuses =
        req.statuses() == null
            ? java.util.Set.of()
            : java.util.Set.copyOf(req.statuses());
    if (statuses.size() > 4) {
        throw new IllegalArgumentException("Too many statuses");
    }
    return new FindOrdersSpec(
        caller.selectedTenantId(),
        statuses,
        req.createdAfter(),
        req.sortBy(),
        req.direction(),
        req.limit());
}
```

Ở đây `selectedTenantId` đã được authorization layer xác minh. Đối với `statuses=empty`, phải định nghĩa rõ là “không lọc status” hay “không có kết quả”, tránh code ở adapter tự hiểu khác nhau. Nếu `req.statuses()` chứa null, `Set.copyOf` có thể ném exception; API layer nên trả lỗi validation rõ, không biến thành 500 không cần thiết. `req.sortBy()/direction` được yêu cầu non-null trong DTO.

### 19.3. Một source truy vấn có thể xuất hiện trong nhiều consumer

Ví dụ Order status nằm ở MongoDB, graph Neo4j chỉ là read projection, Redis cache có TTL, Cassandra audit append-only. Một API kiểm tra quyền truy cập Order cần chọn **nguồn có thẩm quyền về authorization**, không lấy một stale Redis/Neo4j snapshot làm quyết định cuối nếu chính sách yêu cầu revocation tức thời.

**Một mẫu logic authorization phải được tái sử dụng khi code chuyển từ blocking sang reactive**; `Mono.defer`/`Flux.flatMap` không thay thế security constraints.

### 19.4. Tách execution identity khỏi end-user identity

Database connection thường dùng **service identity**, còn request có **end-user principal**. Nếu service identity có quyền đọc toàn bộ tenants, tenant predicate/app authorization đặc biệt quan trọng. Khi có khả năng dùng per-tenant DB users/roles, vẫn cần quản lý pool/cardinality và rotating credentials.

Không cho user tự truyền connection URL, database name, tenant credential hoặc role trong cùng request query; dynamic connection endpoints mở thêm SSRF, data exfiltration và secret handling risks ngoài NoSQL injection.

### 19.5. Bản ghi audit của truy vấn

Nên audit:

```text
queryTemplateId=ORDER_SEARCH_V3
datastore=mongodb
tenantScopeHash=...
principalRole=ORDER_VIEWER
filterKinds=STATUS,CREATED_AT
sortKind=CREATED_AT_DESC
limit=50
decision=ALLOWED
durationMs=18
rowsReturned=17
```

Không log nguyên `filter value` nếu chứa email, order metadata hoặc secret. Query-template ID và filter kinds đủ để thống kê attack patterns mà không phải lưu raw JSON injection payload vào production logs.

## 20. Kiểm thử chống injection bằng unit và integration tests

### 20.1. Vì sao unit test tự mock repository là chưa đủ?

Một unit test có thể chứng minh controller reject field ngoài allowlist. Nhưng nó không chứng minh:

- BSON được serialize như literal value hay operator.
- Cypher driver truyền parameter map đúng.
- CQL prepared statement bind đúng positional markers.
- Redis key namespace không trùng giữa tenants.
- MongoDB aggregation không quét collection khác.
- Query trong database dùng index/timeout như hợp đồng.

Cần **unit tests + integration tests** chạy trên đúng server/driver versions và dữ liệu đại diện. Mock chỉ kiểm chứng những assumptions do chính test author đặt ra.

### 20.2. Test matrix đầu vào hợp lệ và không hợp lệ

| Test | Input | Điều phải xác minh |
|---|---|---|
| Literal punctuation | `O'Reilly`, dấu nháy kép, backslash | Bind/encode đúng, không đổi query |
| Literal dollar text | `$ne`, `$or` như chuỗi tìm kiếm | Vẫn là literal value |
| JSON object thay String | `{"$ne":null}` ở field email | HTTP 400/validation error, không chạy raw filter |
| Array thay String | `["a","b"]` ở orderId | Reject wrong type |
| Unknown property | `"rawQuery":{...}` | Reject, không silently ignore |
| Excessive length | ID/email cực dài | Reject trước khi gửi DB |
| Null/absent | `tenantId=null`, thiếu sort | Không bỏ tenant guard/default rộng |
| Field outside allowlist | `passwordHash`, `secret` | Reject filter/sort/projection |
| Dynamic operator | `$where`, arbitrary `$expr` | Reject raw query DSL |
| Regex metacharacters | Pattern-looking displayName | Literal match hoặc reject arbitrary regex |
| Page limit extreme | `limit=10000000` | Bound/reject, không quét vô hạn |
| Graph depth extreme | `depth=9999` | Reject hoặc fixed-depth template |
| Tenant spoof | Valid orderId, tenant khác qua header | 403/404 policy, không trả dữ liệu |
| Second-order input | Saved filter chứa raw operator key | Revalidate từ storage khi chạy |
| Prepared CQL | Order ID chứa CQL punctuation | Chỉ bind value, không đổi CQL text |
| Redis key namespace | Hai tenants cùng orderId | Keys khác nhau, không đọc cross tenant |
| Redis Lua | Owner token chứa punctuation | So sánh token như ARGV, không đổi script |
| Permission failure | Service read-only gọi write operation | Denied by DB ACL/RBAC |
| Query budget | Legitimate but broad filters | Timeout/limit/rate-limit và monitoring |

### 20.3. MongoDB integration test cho literal value

Giả sử fixture cung cấp `MongoCollection<Document> collection` trỏ tới test database cô lập:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.ArrayList;

class MongoLiteralFilterTest {
    private MongoCollection<Document> collection; // Inject từ test fixture.

    @Test
    void operatorLookingEmailRemainsLiteral() {
        collection.insertOne(new Document("tenantId", "t-7")
            .append("emailNormalized", "real@example.org"));
        String untrustedText = "{\"$ne\": null}";

        var matches = collection.find(Filters.and(
            Filters.eq("tenantId", "t-7"),
            Filters.eq("emailNormalized", untrustedText)))
            .into(new ArrayList<>());

        assertEquals(0, matches.size());
    }
}
```

Test này cho thấy **một chuỗi trông giống JSON operator** không biến thành điều kiện khác khi được truyền như `String` qua `Filters.eq`. Nếu parser của HTTP cho phép object thật ở field email, cần thêm HTTP test reject object trước khi vào repository. `collection` là test fixture minh họa; để test chạy thực sự, phải cấu hình kết nối, test data isolation và cleanup.

### 20.4. Test hiệu quả của tenant filter

Tạo hai documents cùng `orderId=o-42` nhưng khác tenants:

```json
[
  {"tenantId":"t-7","orderId":"o-42","status":"PAID"},
  {"tenantId":"t-8","orderId":"o-42","status":"CANCELLED"}
]
```

Test request authenticated as t-7:

1. Mong nhận đúng một document thuộc t-7.
2. Thử body/header giả t-8, backend vẫn dùng tenant từ principal.
3. Thử `orderId` chứa các chuỗi giống JSON/Cypher/CQL syntax, không thay query.
4. Verify server chỉ trả allowlisted fields, không lộ secret metadata.
5. Với Order private, kiểm tra role/ownership ngoài tenant predicate.

### 20.5. Neo4j integration test

Trong graph test, tạo:

```cypher
CREATE (:User {tenantId:'t-7', uid:'u-1', email:"O'Reilly@example.org"})
CREATE (:User {tenantId:'t-8', uid:'u-1', email:'other@example.org'})
```

Sau đó query bằng Cypher `$tenantId`, `$uid` hoặc `$email` với parameter map. Assertions:

- Dấu nháy trong email không làm hỏng query text.
- Không query ra node tenant t-8.
- Caller không thể chọn `:Admin` label bằng raw input.
- Depth vượt giới hạn bị reject.
- Query timeout/bounded results vẫn hoạt động.

Nếu cần test label variants, chỉ chọn static templates qua enum; không thực thi một raw string `MATCH (n:<input>)` trong test production-like data.

### 20.6. Cassandra test prepared binding

1. Tạo keyspace/table test cô lập, schema đã xác định.
2. Prepare CQL theo đúng order/tenant key, bind String chứa punctuation.
3. Đảm bảo giá trị không được đánh giá thành CQL clause.
4. Test tenant ID t-7 không trả rows t-8.
5. Test wrong marker count/type phát lỗi ở Java/driver, không tự fallback nối chuỗi.
6. Test conditional update LWT khi `expectedRevision` sai.
7. Test request chọn arbitrary table bị reject **trước** driver call.

### 20.7. Redis key/command/script test

1. Với cùng orderId, tính keys của t-7 và t-8; chúng phải khác.
2. Caller không được truyền trực tiếp raw key để GET/DEL.
3. Input có dấu colon, braces, Unicode được canonicalize nhất quán.
4. Script source là static constant dù ownerToken có punctuation.
5. Release lease với wrong token không xóa key.
6. Redis ACL role ứng dụng không được chạy `FLUSHALL`/admin commands không cần.
7. `SCAN`/pagination và cache size/rate limits tránh tạo memory/CPU overload.

### 20.8. Property-based/fuzz testing theo semantics

Thay vì chỉ thử một payload dạng `{"$ne":null}`, sinh:

- Chuỗi Unicode, dấu nháy, backslash, whitespace, newline.
- Dấu dollar, dấu chấm, JSON-looking/regex-looking text.
- Wrong JSON type: object, array, number, boolean, null.
- Nested objects quá sâu, lists quá dài, fields unknown.
- Duplicate JSON keys (behavior parser cần được kiểm tra).
- Các giá trị gây overflow, type coercion, size limit errors.

**Invariant test:** Sau parse và query build, mọi yêu cầu đều giữ `tenantId = authenticatedTenant`, chỉ dùng allowed fields/operators, có resource budget và không gửi raw script/query input. Không chỉ assert “không ném exception”; phải kiểm tra **đúng tập kết quả** và không có side effect ngoài scope.

### 20.9. Kiểm thử lỗi auth và overprivileged service account

Trong staging/test:

- Dùng DB read-only role thật để verify write/destructive commands bị từ chối.
- Gọi endpoint không có principal, principal sai tenant, principal thiếu role.
- Verify không lộ database stack trace/query values trong HTTP error.
- Verify security audit không chứa PII/secrets.
- Thử failover/timeout không khiến code fallback sang một query rộng hơn (ví dụ bỏ tenant filter nếu security service lỗi).

**Fail closed**: Khi không thể xác minh quyền hoặc mapping policy, từ chối hoặc trì hoãn request; không thực hiện truy vấn không ràng buộc để “tránh lỗi dịch vụ”.

## 21. Quan sát, phát hiện và ứng phó khi nghi injection

### 21.1. Dấu hiệu trên API và datastore

| Nhóm | Dấu hiệu | Diễn giải thận trọng |
|---|---|---|
| Validation | Tăng HTTP 400 với wrong type/unknown fields | Có thể do client bug hoặc thăm dò API |
| Authorization | Tăng 403 hoặc cross-tenant denied events | Cần phân biệt user chọn sai tenant và hành vi lạm dụng |
| MongoDB | Parsing errors, unexpected broad scans/slow query | Có thể raw filter hoặc thiếu index |
| Neo4j | Query plan churn, unexpected labels/procedures, timeouts | Kiểm tra dynamic Cypher source/query templates |
| Cassandra | Invalid CQL/unprepared statements, coordinator overload | Có thể string concatenation hoặc access-pattern sai |
| Redis | Denied ACL commands, KEYS/SCAN bất thường, keyspace surge | Có thể generic proxy hoặc cache key cardinality attack |
| Application | Raw query endpoint được gọi thường xuyên | Kiểm tra exposure/role/allowlist |
| Result volume | Số records tăng đột biến trên endpoint cụ thể | Có thể tenant filter/limit bị bỏ |

Không kết luận input chứa ký tự `$` hoặc dấu nháy luôn là tấn công. Cần xem **query template, caller authorization, type validation, behavior thực tế và logs được redaction**. Mục tiêu vừa chặn lạm dụng vừa tránh gây false positives với dữ liệu hợp lệ.

### 21.2. Metrics nên đo

```text
api_validation_reject_total{reason="WRONG_TYPE",endpoint="order-search"}
api_authz_denied_total{reason="CROSS_TENANT"}
db_query_duration_seconds{store="mongodb",template="ORDER_BY_ID"}
db_query_timeout_total{store="neo4j",template="USER_RECOMMENDATIONS"}
db_query_result_count{template="ORDER_SEARCH"}
redis_acl_denied_total{command_group="admin"}
db_slow_query_total{store="cassandra",template="ORDER_BY_TENANT"}
```

Đây là **tên metrics minh họa**, không phải metrics tự có trong mọi driver. Đừng gắn raw request values, user IDs, query strings hoặc secret vào labels; cardinality và privacy risk đều tăng.

### 21.3. Runbook khi nghi MongoDB operator injection

1. Xác định endpoint, request schema và datastore query builder.
2. Kiểm tra controller có bind `Map<String,Object>`/`JsonNode` tùy ý không.
3. Xem code có `Document.parse(userText)`, `new BasicQuery(rawJson)` hoặc merge user fields với security predicates không.
4. So sánh output fields/result counts và effective tenant scopes; xác định có rò dữ liệu không.
5. Chặn/gỡ endpoint raw query hoặc thêm strict DTO/allowlist; không chỉ thay thế một ký tự input.
6. Thu hẹp DB privileges tạm thời nếu phát hiện tài khoản overprivileged.
7. Thêm regression tests: wrong JSON types, nested operators, cross-tenant.
8. Nếu có dữ liệu đã bị đọc/sửa trái phép, xử lý incident theo chính sách bảo mật, audit và phục hồi dữ liệu.

**Không làm điều tra bằng cách thử payload tùy ý lên production có dữ liệu nhạy cảm.** Dùng staging/test hoặc quy trình được chủ hệ thống cho phép.

### 21.4. Runbook khi nghi Cypher/CQL structural injection

1. Tìm query text được tạo bằng `String.format`, concatenation, interpolated template từ request.
2. Phân biệt đoạn đó là **value** hay identifier/label/relationship/table/column/clause.
3. Thay values bằng `$parameters` của Neo4j hoặc `PreparedStatement` CQL.
4. Với structural choice hợp lệ, map từ enum vào **fixed templates**.
5. Test query vẫn có tenant/authorization scope.
6. Xem permissions/procedures/DDL của database credential.
7. Benchmark plan/timeout, vì structural input cũng có thể tạo resource exhaustion.
8. Ghi lại query-template ID trong audit, không lưu raw sensitive binds.

### 21.5. Runbook khi nghi Redis arbitrary key/command access

1. Xác minh API có nhận full Redis key hoặc command name không.
2. Tìm caller scope và Redis ACL pattern bị áp quá rộng.
3. Xem key names có namespace/tenant encoding nhất quán.
4. Kiểm tra có lệnh `KEYS`, `EVAL` hoặc dynamic script source được gọi từ public API không.
5. Thu hẹp command/key permissions; loại generic proxy endpoint.
6. Nếu có ghi cache sai tenant, invalidate có kiểm soát và đối chiếu authoritative source.
7. Cập nhật tests cho same orderId across tenants, Unicode/key delimiter và wrong ownership.
8. Đo command rate, memory/key cardinality và downtime effects.

### 21.6. Response khi validation/config service không sẵn sàng

Nếu component xác định quyền/tenant bị unavailable, **không fallback**:

```java
// PHẢN MẪU:
String tenantId = authService.resolveTenant()
    .orElse("ALL_TENANTS");
```

để query chạy “không giới hạn” trong sự cố. Fail closed hoặc degrade read-only theo policy có kiểm chứng. Authorization failure không nên chuyển thành tenant wildcard hoặc query bỏ `WHERE` để giữ SLA.

### 21.7. Kiểm tra code review bằng tìm kiếm có mục tiêu

Người review có thể tìm các pattern:

```text
MongoDB:
    Document.parse( + user input
    BasicQuery(request...)
    raw $where / $function source from user
    Updates.set(request.getField(), ...)

Neo4j:
    "MATCH ... " + user...
    "WHERE ..." + rawFilter
    apoc.cypher.run + dynamic untrusted query

Cassandra:
    "SELECT ... " + request.getTable()
    "WHERE ..." + rawValue

Redis:
    request.getKey() used as full key
    request.getCommand()
    dynamic EVAL script source
    KEYS(userPattern)
```

Đây là **dấu hiệu để review**, không phải bằng chứng tự động mọi dòng có nối chuỗi đều vulnerable. Nối một **constant/enum allowlisted fragment** có thể an toàn, còn gọi một query builder an toàn với **untrusted field path** vẫn cần sửa.

## 22. Các giả định sai thường gặp

| Giả định sai | Vì sao sai | Cách làm đúng |
|---|---|---|
| “Không dùng SQL thì không thể injection” | MongoDB BSON operators, Cypher/CQL syntax, Redis scripts/key scope vẫn bị lạm dụng | Tách cấu trúc lệnh và values ở từng kho |
| “Cứ dùng JSON là dữ liệu, không phải lệnh” | Object có `$operator` được hiểu như query AST | Strict DTO, typed BSON builders |
| “Chặn dấu nháy và dấu dollar là đủ” | Bỏ sót cấu trúc JSON, field names, script, unauthorized scope | Bind values + allowlist/query templates |
| “Mọi object JSON đều nguy hiểm” | Object có thể là literal BSON value hợp lệ | Phân biệt typed data và query document |
| “String value trông như `$ne` luôn là operator injection” | Nếu được bind literal đúng, nó chỉ là String | Test serialized semantics |
| “Filters.eq(field,value) bảo vệ cả field” | Value được encode, field là cấu trúc do caller có thể điều khiển | Allowlist field mapping |
| “Spring Data @Query tự an toàn với mọi SpEL source” | User-controlled expression text là bề mặt thực thi riêng | Fixed template + placeholder values |
| “BasicQuery(rawJson) tương đương Criteria” | Raw JSON có thể chứa operators do caller chọn | Criteria builders từ validated DTO |
| “Regex parameter đã bind là không gây rủi ro” | Regex vẫn có pattern semantics và performance risk | Literal escape + budgets |
| “Bật regex cho mọi người dùng thì không ảnh hưởng DB” | Broad patterns/scan có thể rất tốn | Full-text/index/trusted prefix |
| “Chỉ kiểm tra tenantId trong request body là đủ” | Caller có thể sửa tenant | Lấy từ authenticated principal/membership |
| “Parameter hóa là đã có authorization” | Query có thể đọc ID khác dù value được bind | Resource ownership/permission checks |
| “Thêm tenant vào Map rồi putAll user filter là an toàn” | Caller ghi đè security predicate | Build AST tách các nguồn, không merge raw objects |
| “Dynamic label Cypher bind như String ở mọi version” | Identifier syntax/version khác | Static query templates/enum |
| “Chỉ cần MERGE thì graph không có duplicate” | Concurrent writes/constraints cần xét | Uniqueness constraints và idempotency |
| “PreparedStatement có thể bind cả table name” | Bind marker không đại diện arbitrary CQL syntax | Fixed CQL templates |
| “CQL query dùng key hợp lệ thì luôn nhẹ” | Partition hot/big, scan/ALLOW FILTERING | Model theo access patterns + limits |
| “Redis không SQL injection nên key do caller chọn không sao” | Cross-tenant key access vẫn lộ dữ liệu | Server-side namespace và ownership |
| “Redis EVALSHA an toàn dù script source động” | Cache script không đổi nguồn rủi ro | Fixed script, KEYS/ARGV, ACL |
| “Redis typed commands cho phép public execute mọi command” | ACL/authorization/resource impact khác | Domain-specific endpoints |
| “Việc dùng reactive driver tự chặn injection” | Async chỉ đổi I/O model | Same typed builders/parameter binding |
| “Chỉ giữ vài fields trong projection là đủ” | Tenant/role có thể sai dù ít fields | Authorization + output minimization |
| “Data nằm trong DB đã trusted” | Stored user input có thể thành second-order injection | Revalidate khi dùng thành query structure |
| “Đã dùng TLS thì không cần parameterization” | TLS bảo vệ đường truyền, không bảo vệ query logic | Defense-in-depth |
| “User chọn query timeout tùy ý là tốt” | Có thể tắt/đặt budget quá cao | Server-configured caps |
| “Mock repository chứng minh chống injection” | Mock không kiểm tra actual query semantics | Integration tests đúng versions |
| “Fail mở quyền khi auth service lỗi giữ availability” | Có thể lộ dữ liệu hàng loạt | Fail closed/degrade theo approved policy |
| “Log raw payload giúp bắt tấn công tốt hơn” | Có thể rò PII/secret và tăng log volume | Structured redacted security events |

## 23. Bài tập thực hành

### Bài tập 1 — Phân tích một API MongoDB dễ bị operator injection

Code ban đầu:

```java
@PostMapping("/customers/search")
public List<Document> search(
        @RequestBody Map<String, Object> filter) {
    return customers.find(new Document(filter))
        .into(new ArrayList<>());
}
```

Yêu cầu:

1. Chỉ ra **source không tin cậy** và **sensitive sink**.
2. Phân tích khác biệt giữa email String và object chứa key MongoDB operator.
3. Thiết kế `CustomerLookupRequest` có fields `email/status/limit` và validation.
4. Dùng `Filters.eq/Filters.in`, tenant từ principal, limit/projection server-side.
5. Reject unknown JSON fields, object thay String, input quá dài.
6. Viết integration test chứng minh chuỗi giống `"$ne"` không thay logic filter.
7. Test cùng customerId ở hai tenants, không trả data của tenant khác.
8. Giải thích vì sao chặn một dấu nháy không giải quyết đủ vấn đề.

**Đầu ra:** method Java an toàn, request DTO, mô hình quyền, ít nhất sáu tests.

### Bài tập 2 — Không chuyển raw query fragments giữa các tầng

Một service có API:

```json
{
  "query": "{\"status\":{\"$ne\":\"CANCELLED\"}}",
  "sort": "{\"createdAt\":-1}",
  "project": "{\"paymentToken\":1}"
}
```

1. Chỉ ra những phần input đang là **cấu trúc MongoDB**, không còn là dữ liệu.
2. Đề xuất public filter DSL có enum fields/operators và typed values.
3. Dùng Criteria/Query Builder với chính sách tenant cố định.
4. Cấm projection chứa `paymentToken`.
5. Giới hạn page size, filter count và sort keys.
6. Định nghĩa response DTO và error code khi field không hợp lệ.
7. Giải thích vì sao để UI ẩn nút “paymentToken” không đủ nếu backend vẫn chấp nhận raw field.

### Bài tập 3 — Spring Data MongoDB và SpEL

1. Viết repository method dùng `@Query("{ 'tenantId': ?0, 'orderId': ?1 }")`.
2. Viết cùng logic bằng `Criteria.where().is().and().is()`.
3. So sánh với `new BasicQuery(request.getRawFilter())`.
4. Nếu một developer tạo SpEL expression source bằng concatenation với input, nêu rủi ro.
5. Test values có JSON-looking text, dấu nháy và Unicode.
6. Kiểm tra query vẫn có tenant predicate sau khi thêm filter/sort động.
7. Giải thích sự khác biệt giữa bind literal value và cho caller chọn field/path.

### Bài tập 4 — Update MongoDB an toàn và optimistic concurrency

Một Order có:

```json
{
  "tenantId": "t-7",
  "orderId": "o-42",
  "status": "CREATED",
  "reference": "A-001",
  "revision": 10,
  "totalMinor": 1199000
}
```

Yêu cầu:

1. Cho phép caller đổi **reference** nhưng không đổi `tenantId/status/totalMinor`.
2. Viết DTO chỉ gồm `newReference` và `expectedRevision`.
3. Dùng `Filters.and` cho tenant/orderId/revision.
4. Dùng `Updates.set("reference", ...)` và `Updates.inc("revision",1)`.
5. Reject `fieldName` tùy ý và raw update operator document.
6. Nếu update result matched=0, phân biệt not-found/revision conflict.
7. Test hai writers cùng revision; một writer không được silently overwrite.
8. Giải thích vì sao tham số hóa alone không làm retry non-idempotent an toàn.

### Bài tập 5 — Regex search literal và hạn chế DoS

1. Nhận query tìm tên sản phẩm có dấu nháy, dấu dollar, dấu ngoặc hoặc `.*` như literal text.
2. So sánh `Filters.regex("title", userPattern)` với literal prefix search.
3. Dùng escaping/quoting phù hợp server regex engine, kiểm thử actual behavior.
4. Đặt max length, query timeout, page limit và rate limit.
5. Kiểm tra index/query plan cho prefix use case.
6. Nếu yêu cầu tìm toàn văn bản tiếng Việt, đề xuất search index/analyzer thay vì mở regex tùy ý.
7. Đánh giá threat model của ReDoS khác operator injection thế nào.

### Bài tập 6 — Neo4j Cypher parameters

Ban đầu:

```java
String cypher = "MATCH (o:Order) WHERE o.orderId = '"
    + orderId + "' RETURN o";
```

1. Viết lại bằng `$tenantId/$orderId` và `Values.parameters`.
2. Đóng Session đúng lifecycle; giữ Driver singleton.
3. Bảo đảm chỉ trả fields được công bố và kết quả có limit.
4. Test orderId có dấu nháy và Cypher-looking text.
5. Test tenant khác không đọc được Order.
6. Thêm ownership/role policy với Order private.
7. Giải thích vì sao property values là bindable nhưng một dynamic `MATCH` clause không được nhận từ caller.

### Bài tập 7 — Dynamic labels/relationships trong Neo4j

Một endpoint cho user chọn graph view:

```text
view=ORDERS | PRODUCTS
depth=1 | 2 | 3
```

1. Parse view/depth thành enum/int bounded.
2. Viết các **static Cypher templates** được review cho từng view/depth.
3. Dùng parameters cho values, không ghép raw label từ request.
4. Đặt tenant filter và anchor node có index.
5. Test `view=ADMIN_USERS` bị reject.
6. Test depth quá lớn và graph supernode.
7. Nêu chính sách nếu hệ phiên bản mới hỗ trợ dynamic labels: authorization/allowlist còn cần không?

### Bài tập 8 — Cassandra prepared CQL

Cho bảng:

```cql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    order_id text,
    status text,
    total_minor bigint,
    PRIMARY KEY ((tenant_id), order_id)
);
```

1. Prepare câu SELECT theo tenant_id và order_id.
2. Bind hai String arguments đúng thứ tự bằng `BoundStatement`.
3. Test orderId chứa CQL punctuation không làm thay query.
4. Không cho caller chọn arbitrary table/keyspace.
5. Đề xuất enum query templates khi muốn đọc `orders_by_tenant` hoặc `orders_by_customer`.
6. Giải thích vì sao query bỏ partition key có thể sai access pattern hoặc rất tốn tài nguyên.
7. Thử LWT conditional update theo revision và giải thích `[applied]` result.

### Bài tập 9 — Redis multi-tenant cache key

API ban đầu:

```java
String key = request.getParameter("key");
return redis.opsForValue().get(key);
```

1. Chỉ ra đây có thể là **authorization/key namespace vulnerability**, không cần SQL injection.
2. Tạo key factory từ authenticatedTenant + validated orderId.
3. Dùng Base64 URL-safe cho segments và kiểm soát max length.
4. Test same orderId ở hai tenants tạo keys khác nhau.
5. Test raw `key` request bị từ chối.
6. Hạn chế Redis ACL command/key patterns.
7. Không cung cấp `KEYS(userPattern)` ra public API; xây lookup business phù hợp.
8. Thiết kế TTL, cache invalidation, size/rate limits.

### Bài tập 10 — Redis Lua với KEYS/ARGV

Một worker sử dụng Redis lease để chạy batch job:

1. Viết Lua source **constant** để chỉ xóa key khi ownerToken khớp.
2. Truyền leaseKey qua `KEYS[1]` và token qua `ARGV[1]`.
3. Test ownerToken chứa dấu nháy, dấu xuống dòng và Unicode.
4. Test wrong token không xóa lease của worker khác.
5. Test lease đã hết hạn, worker cũ cố release; không làm mất lease mới.
6. Với Redis Cluster, giải thích same-slot constraint cho multi-key script.
7. Giải thích vì sao script atomic trong Redis không thay fencing ở MongoDB/Cassandra.
8. Nêu ACL cần/không cần khi service chỉ đọc cache.

### Bài tập 11 — Saved filter và second-order injection

Một người dùng lưu filter vào MongoDB; đêm sau admin scheduler đọc và chạy:

```text
SavedFilter.rawQueryJson -> BasicQuery -> AdminMongoTemplate
```

1. Phân tích source không tin cậy vẫn tồn tại dù đi qua database trước đó.
2. Thay raw filter bằng versioned domain DSL.
3. Migrate saved records từ schema v1 sang v2 hoặc reject cần sửa.
4. Validate theo **quyền hiện tại của chủ sở hữu** khi job chạy.
5. Không dùng admin Mongo credentials để thực hiện query đọc business không cần quyền quản trị.
6. Test filter chứa field không còn được phép sau policy change.
7. Audit query template/version mà không log payload nhạy cảm.

### Bài tập 12 — Security regression suite đa kho

Thiết kế ma trận tests có các cột **Source, Sink, Validation, Authorization, Bound Value, Expected Result, Resource Budget**. Ít nhất 12 cases:

1. MongoDB email String giống operator.
2. MongoDB email object chứa operator.
3. MongoDB dynamic field ngoài allowlist.
4. MongoDB update field `tenantId` bị từ chối.
5. MongoDB literal regex input và timeout.
6. Neo4j Cypher value có dấu nháy.
7. Neo4j dynamic label không hợp lệ.
8. Neo4j traversal depth quá lớn.
9. Cassandra bind ID có punctuation.
10. Cassandra table name do caller chọn.
11. Redis arbitrary key cross-tenant.
12. Redis Lua ownerToken không được coi là script.
13. Auth service unavailable: fail closed.
14. DB service account deny destructive commands.

Chạy integration tests trên server/driver versions thực tế của dự án. Không tuyên bố đã chống injection chỉ vì tất cả mocks đều trả `Mono.just(...)` hoặc `Optional.empty()`.

### Bài tập 13 — Phân tích kiến trúc và quyền truy cập

Một hệ có:

```text
MongoDB   : Order/Customer authoritative
Redis     : cache và rate-limit
Cassandra : audit timeline
Neo4j     : User-Order-Product graph
Search    : text index và facets
```

1. Chọn nguồn có thẩm quyền cho Price, Status, Tenant, Visibility.
2. Mô tả query builders cho từng kho, chỗ nào dùng values và chỗ nào cần structural allowlist.
3. Nếu Elasticsearch/Neo4j projection lag, authorization nhạy cảm đọc ở đâu?
4. Thiết kế least-privilege credentials cho read/write/CDC services.
5. Tách public business endpoints khỏi admin query tooling.
6. Đặt logging/metrics không chứa PII nhưng đủ điều tra.
7. Mô phỏng auth outage và database timeout; không bỏ tenant filter hoặc retry thành query rộng.
8. Tạo checklist review khi thêm một field filter/sort mới cho frontend.

### Bài tập 14 — Query budget và benchmark an ninh

Với workload 500 requests/s và một số tenants lớn:

1. Chọn page size, filter count, timeout và concurrency budgets.
2. Benchmark MongoDB indexed equality vs broad regex.
3. Benchmark Neo4j 1-hop vs 3-hop trên supernode.
4. Đánh giá Cassandra partition nóng khi query theo tenant.
5. Đo Redis keyspace cardinality/cache growth khi query inputs đa dạng.
6. Xác định query plan/response p95/p99 và reject rate.
7. Kiểm tra resource limits **không làm mất security predicate** khi tối ưu.
8. Viết runbook xử lý tăng đột biến query timeout và input validation errors.

### Bài tập 15 — Đánh giá một pull request

Một PR thêm bộ lọc động:

```java
String field = request.getParameter("field");
String value = request.getParameter("value");
var mongoFilter = Filters.eq(field, value);
String cypher = "MATCH (n:" + field + ") WHERE n.name = $name RETURN n";
String cql = "SELECT * FROM " + field + " WHERE name = ?";
String redisKey = request.getParameter("key");
```

1. Chỉ rõ vị trí nào value được bind nhưng structure vẫn chưa an toàn.
2. Viết lại theo enum field và query templates riêng cho mỗi datastore.
3. Yêu cầu principal/tenant policy ở tất cả read paths.
4. Thêm giới hạn và output projection.
5. Đề xuất tests cho structural choices và cross-tenant.
6. Giải thích vì sao “lập trình viên đã dùng `Filters.eq`” không đủ để approve PR.
7. Viết nhận xét code review ngắn, có hành động cụ thể và không chỉ nói “sanitize input”.

## 24. Câu hỏi tự kiểm tra

1. NoSQL injection khác SQL injection ở cú pháp, nhưng giống nhau ở nguyên lý nào?
2. Dữ liệu đầu vào “trở thành toán tử” nghĩa là gì trong MongoDB?
3. Vì sao một email String chứa ký tự `$ne` **không tự là injection** nếu được truyền đúng dạng literal?
4. Điều gì nguy hiểm khi API nhận `Map<String,Object>` rồi dùng trực tiếp làm MongoDB filter?
5. Tại sao `Document.parse(requestRawJson)` và `Filters.eq("email", emailString)` có ranh giới an ninh khác nhau?
6. MongoDB có bind markers giống CQL không, hay chủ yếu dùng typed BSON query builders?
7. Vì sao `Filters.eq(fieldName, value)` không tự bảo vệ `fieldName` do caller chọn?
8. Một trường hợp user cần gửi JSON object **như dữ liệu** có tồn tại không? Cần bảo vệ điều gì?
9. Tại sao `Spring Data @Query` bind parameter khác với `BasicQuery(rawUserJson)`?
10. SpEL source do user kiểm soát khác value placeholder ở điểm nào?
11. Vì sao không nên chấp nhận raw `$or/$expr/$where` từ public API?
12. Có nên cấm tất cả dấu dollar và dấu nháy trong product title không? Vì sao?
13. Trường hợp regex parameter đã bind nhưng vẫn sai nghiệp vụ xảy ra như thế nào?
14. Tại sao regex phức tạp có thể gây resource exhaustion dù không phá query syntax?
15. Khi nào dùng literal prefix search và khi nào nên dùng full-text search engine?
16. Tại sao user không nên được chỉ định raw `$set/$inc/$unset` update document?
17. Optimistic concurrency với `revision` bảo vệ điều gì khác với parameterization?
18. Aggregation pipeline do caller chọn có rủi ro nào ngoài việc lộ dữ liệu?
19. Một filter lưu trong database có còn là input không tin cậy khi được chạy lại bởi scheduler không?
20. Cypher `$parameter` được bind qua Neo4j Java Driver khác nối chuỗi Cypher ở điểm nào?
21. Vì sao một query parameterized vẫn có thể bị IDOR/cross-tenant access?
22. Node labels/relationship types có luôn được thay bằng value placeholders ở mọi Neo4j version không?
23. Khi caller chọn graph depth, kiểm soát nào cần có ngoài query parameterization?
24. Vì sao `MERGE` không tự bảo đảm uniqueness của business entity nếu thiếu constraints?
25. Một plugin procedure nhận dynamic query string có thể làm thay đổi threat model ra sao?
26. `PreparedStatement` và `BoundStatement` của Cassandra tách structure và values thế nào?
27. Tại sao một CQL bind marker không đại diện được cho arbitrary table name?
28. Vì sao CQL query thiếu partition key hoặc `ALLOW FILTERING` có thể là availability problem?
29. Khi CQL LWT trả network success, có luôn nghĩa điều kiện `IF` được áp dụng không?
30. `CqlSession.executeAsync` có thay đổi khả năng chống injection so với execute đồng bộ không?
31. Redis typed commands xử lý dữ liệu string khác tự ghép raw Redis protocol thế nào?
32. Vì sao nhận full Redis key từ HTTP caller có thể lộ tenant khác dù không có parser injection?
33. Key namespace của Redis nên được xây từ những thành phần nào?
34. Redis Cluster hash tags có thể làm thay đổi những ràng buộc routing nào?
35. Lệnh `KEYS` từ public endpoint nguy hiểm về resource và data exposure ra sao?
36. Vì sao một Redis Lua script được giữ cố định an toàn hơn source được nối từ input?
37. KEYS/ARGV giải quyết vấn đề gì và không giải quyết vấn đề gì?
38. EVALSHA có tự bảo vệ một script source vốn đã không an toàn không?
39. Các query syntax của Redis modules/Search/JSONPath có cần review riêng không?
40. Validation, parameterization, authorization và least privilege khác nhau thế nào?
41. TenantId nên đến từ principal được xác thực hay body do client gửi?
42. Khi auth service lỗi, query nên fail closed hay bỏ tenant filter?
43. Tại sao không thể dùng UI-hidden button thay thế backend authorization?
44. Khi DTO có enum sort field, backend vẫn cần limit/timeout hay không?
45. Nếu query chỉ trả ba fields, điều đó có chứng minh user có quyền đọc record không?
46. Có thể authorization bằng Redis/search/Neo4j projection stale dẫn đến rò dữ liệu thế nào?
47. Tại sao kiểm thử chỉ bằng mocks không chứng minh BSON/Cypher/CQL thực tế được bind đúng?
48. Một integration test cần chứng minh điều gì đối với input chứa dấu nháy và JSON-looking text?
49. Tại sao nên giữ query-template ID thay cho raw sensitive input trong logs?
50. Khi review PR có dynamic filters, cần kiểm tra **field/operator allowlist** ở đâu?

## 25. Checklist triển khai và kết luận

### 25.1. Quy trình xây một truy vấn an toàn

```mermaid
flowchart TD
    A[Untrusted input enters Java API] --> B[Strict DTO parsing and type checking]
    B --> C[Validate length, range, enum, list size]
    C --> D[Resolve authenticated principal/tenant]
    D --> E[Authorize action, object, fields]
    E --> F[Choose reviewed query template/allowed AST]
    F --> G[Bind typed values]
    G --> H[Enforce query budget + DB privileges]
    H --> I[Execute on intended datastore]
    I --> J[Project allowed output + audit]
```

Mọi nhánh lỗi validation/authorization/query timeout phải có behavior được định nghĩa: **reject hoặc fail closed**, không tự động bỏ predicates để khiến query “chạy được”.

### 25.2. Checklist chung cho API Java

| Câu hỏi | Bằng chứng kỹ thuật |
|---|---|
| Request có DTO typed, thay vì raw query body? | Controller/request schema |
| Wrong JSON types/unknown fields bị từ chối? | Integration tests, deserializer config |
| Values có limits/domain validation? | Bean Validation + business checks |
| Security principal và tenant lấy từ đâu? | Auth layer, membership/resource checks |
| Caller có chọn raw collection/table/keyspace/label/script không? | Không; enum/template allowlist |
| Có strings được nối vào query/command source không? | Static analysis + code review |
| Query values có được bind/encode đúng engine? | Real driver integration tests |
| Field/operator/sort/label choice được allowlist? | DSL/enum mapping và regression tests |
| Có giới hạn kết quả và tài nguyên không? | Limit, timeout, rate-limit, explain/benchmark |
| Output có giảm về fields được phép không? | Projection/DTO tests |
| Credentials có least privilege không? | DB role/ACL test |
| Network có xác thực và TLS phù hợp? | Connection config/secret rotation |
| Errors/logs không lộ query/value/secret? | Redaction tests/security audit |
| Khi auth/policy service lỗi có fail closed? | Fault injection |
| Stored/scheduled filters có được revalidate? | Second-order injection tests |

### 25.3. Checklist riêng từng datastore

| Store | Yêu cầu bắt buộc xem lại |
|---|---|
| **MongoDB** | Không raw JSON filter/update từ user; Filters/Criteria typed; field paths và operators cố định/allowlist; regex literal/cost; aggregation stages; tenant predicate |
| **Spring Data MongoDB** | @Query parameter binding đúng; không user-defined SpEL/query source; không BasicQuery(raw JSON); projection và authorization |
| **Neo4j** | Cypher `$parameters` cho values; static templates/allowlisted dynamic labels/types; bounds cho traversal; uniqueness/tenant checks; procedure permissions |
| **Cassandra** | PreparedStatement/BoundStatement; static keyspace/table/column choices; đúng partition key; LWT result; rate/timeout budgets |
| **Redis** | Typed commands; namespace từ trusted tenant; key segment encoding; không arbitrary command/key/script; KEYS/ARGV với static Lua; ACL/TTL/size limits |
| **Cross-store** | Không lấy stale projection làm nguồn authorization nghiêm ngặt; source identity và business invariants rõ; không biến stored event thành query fragment |

### 25.4. Những nguyên tắc cần ghi nhớ

1. **Cấu trúc truy vấn do code tin cậy quyết định; input chỉ là value ở những vị trí cho phép.** Trong MongoDB đó thường là typed BSON AST, trong Neo4j là Cypher parameters, trong Cassandra là prepared CQL binding, trong Redis là typed commands và KEYS/ARGV của script cố định.
2. **Không nhầm value với identifier/operator.** Parameterization không tự bảo vệ field names, labels, table names, command names hoặc query fragment do user chọn.
3. **Validation có mục tiêu, không lọc ký tự tùy tiện.** Một chuỗi chứa dấu nháy, `$ne` hoặc ký tự Unicode có thể hoàn toàn hợp lệ; điều quan trọng là đúng kiểu, miền giá trị và vị trí bind.
4. **Authorization tách khỏi injection prevention.** Một truy vấn đã bind đúng nhưng thiếu tenant/ownership guard vẫn có thể làm lộ dữ liệu.
5. **Scripts/regex/aggregation/graph traversal là ngôn ngữ hoặc operation mạnh.** Không mở raw syntax cho public API, cần allowlist và performance limits.
6. **Không tin nguồn dữ liệu chỉ vì nó nằm trong database.** Saved filters, event payload và cache values phải được revalidate trước khi biến thành query structure.
7. **Least privilege và giới hạn tài nguyên giảm hậu quả lỗi.** Nếu credential có quyền admin và API không có quota, một lỗi nhỏ có thể thành incident lớn.
8. **Kiểm thử semantics thực tế.** Đảm bảo dữ liệu trông giống operator vẫn là literal value, wrong type bị reject, tenant khác không truy cập được, query budget được áp dụng và logs không chứa secrets.

**Kết luận:** Trong ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j, chống NoSQL injection không thể rút gọn thành escape chuỗi hoặc chặn vài ký tự đặc biệt. Thiết kế đúng phải **tách dữ liệu và câu lệnh từ đầu**, chuyển HTTP input thành DTO có kiểu, chọn **query/command template đã kiểm soát**, bind giá trị bằng API chính thức, giới hạn mọi phần cấu trúc động bằng allowlist và bảo vệ authorization theo tenant/resource. Khi kết hợp **least privilege, query budgets, output minimization, audit có redaction và integration tests** trên đúng datastore, ứng dụng vừa cho phép dữ liệu hợp lệ đi qua nguyên vẹn, vừa ngăn đầu vào thay đổi toán tử, quyền truy cập hoặc tác dụng của lệnh ngoài dự kiến.
