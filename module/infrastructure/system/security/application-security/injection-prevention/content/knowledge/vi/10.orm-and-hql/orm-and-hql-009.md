# Stored entity filter: lọc entity đã lưu an toàn trong ORM và HQL

> **Chương:** ORM và HQL  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề:** Stored entity filter – sử dụng điều kiện lọc entity đã lưu trong database, Hibernate `@Filter` và tham số HQL/JPQL, đồng thời phòng ngừa injection, vượt quyền giữa tenant và lỗi tin tưởng vào dữ liệu đã được lưu trước đó.

## Mục tiêu học tập

Sau khi học bài này, bạn có thể:

1. Giải thích **stored entity filtering** là gì: chọn tập entity đã được lưu theo trạng thái, tenant, chủ sở hữu, quyền và điều kiện nghiệp vụ.
2. Phân biệt **HQL/JPQL `WHERE`**, **Hibernate `@Filter`**, filter tĩnh, repository criteria và bộ lọc thực hiện sau khi tải dữ liệu.
3. Dùng **bind parameter** cho giá trị trong HQL, kể cả giá trị đi từ request hoặc từ một cấu hình tìm kiếm đã lưu.
4. Hiểu giới hạn của Hibernate session filter: trạng thái bật/tắt, phạm vi `Session`, cách load entity theo ID, association, native SQL, cache và lệnh cập nhật/xóa.
5. Thiết kế **tenant isolation** và **soft delete** theo hướng fail closed, kiểm tra quyền độc lập thay vì coi bộ lọc là bằng chứng authorization.
6. Nhận diện **second-order injection** khi chuỗi do người dùng từng lưu trong database sau đó bị nối thành HQL/SQL động.
7. Kiểm thử cả ngữ nghĩa tập kết quả, đường truy cập khác nhau và những tác động phụ ngoài ý muốn.

## 1. Stored entity filter là gì?

Trong ứng dụng ORM, **entity** là đối tượng được ánh xạ vào dữ liệu đã lưu, chẳng hạn `Invoice`, `Order`, `Document` hoặc `Customer`. Khi ứng dụng chỉ muốn đọc những entity thỏa điều kiện, nó cần **filter** ở tầng query hoặc trong cơ chế ORM.

Ví dụ bảng `invoices`:

| id | tenant_id | status | deleted_at | total_cents |
|---|---|---|---|---:|
| `inv-001` | `tenant-a` | `OPEN` | `NULL` | 100000 |
| `inv-002` | `tenant-a` | `PAID` | `NULL` | 250000 |
| `inv-003` | `tenant-b` | `OPEN` | `NULL` | 990000 |
| `inv-004` | `tenant-a` | `OPEN` | `2026-11-01` | 50000 |

Giả sử người dùng thuộc `tenant-a` chỉ được xem hóa đơn chưa xóa mềm và trạng thái `OPEN`. Bộ lọc hợp lệ cần áp dụng **đồng thời**:

```sql
WHERE tenant_id = :tenantId
  AND deleted_at IS NULL
  AND status = :status
```

Kết quả ví dụ chỉ nên có `inv-001`. Nếu thiếu điều kiện tenant, `inv-003` có thể bị lộ; nếu thiếu điều kiện soft delete, `inv-004` có thể xuất hiện. Nếu backend lấy `tenantId` trực tiếp từ body mà không xác minh quyền, query có đủ điều kiện vẫn chưa an toàn.

Trong ORM, điều kiện này có thể được viết ở HQL/JPQL, qua Criteria API hoặc một cơ chế filter được kích hoạt trên `Session`. **Không có cơ chế nào tự động làm mọi truy cập dữ liệu trở nên an toàn trong tất cả các code path.**

## 2. Vì sao chủ đề này liên quan đến injection?

HQL (Hibernate Query Language) và JPQL là **ngôn ngữ truy vấn**, có cú pháp riêng để chọn entity và thuộc tính. Dù ORM thay nhà phát triển thực hiện SQL mapping, một chuỗi HQL bị tạo bằng cách **nối dữ liệu không tin cậy** vẫn có rủi ro injection.

```java
// KHÔNG AN TOÀN: field từ request trở thành một phần HQL source.
String hql = "select i from Invoice i where i.reference = '"
           + requestReference + "'";
List<Invoice> invoices =
    session.createQuery(hql, Invoice.class).getResultList();
```

Nếu `requestReference` chứa ký tự có ý nghĩa đối với HQL, bộ parser có thể hiểu chuỗi kết quả khác với câu query mà người viết dự kiến. Việc dùng ORM không loại bỏ điểm nguy hiểm vì **HQL sẽ được dịch thành SQL để truy vấn database**.

Cách sửa:

```java
List<Invoice> invoices = session.createQuery(
        "select i from Invoice i " +
        "where i.reference = :reference and i.tenantId = :tenantId",
        Invoice.class
    )
    .setParameter("reference", requestReference)
    .setParameter("tenantId", verifiedTenantId)
    .getResultList();
```

Ở đây tên `reference` và `tenantId` sau dấu hai chấm là **tên bind parameter**. Giá trị tương ứng được chuyển qua API `setParameter` chứ không được ghép vào nguồn HQL.

**Bất biến bảo mật:** thay đổi nội dung giá trị của `requestReference` không được làm thay đổi cấu trúc truy vấn HQL mà server đã chọn.

Ngoài injection, entity filtering còn ảnh hưởng đến **authorization**. Một query đã parameterize nhưng không ràng buộc tenant hoặc chủ sở hữu vẫn có thể làm lộ dữ liệu của người khác. Đây là hai rủi ro độc lập phải cùng được giải quyết.

## 3. Phân biệt các cơ chế lọc entity

| Cơ chế | Khi nào hữu ích? | Hạn chế cần nhớ |
|---|---|---|
| HQL/JPQL có `WHERE` | Điều kiện rõ ràng cho một thao tác cụ thể | Developer phải đặt điều kiện đúng ở mỗi query nhạy cảm. |
| JPA Criteria API | Điều kiện được lắp ghép có kiểu, nhiều bộ lọc tùy chọn | Vẫn phải quản lý predicate và quyền; tên property/đường dẫn động phải có allowlist. |
| Hibernate `@Filter` | Điều kiện được định nghĩa trong mapping, bật và truyền tham số theo `Session` | Không mặc nhiên áp dụng cho mọi kiểu truy cập, session hoặc native query; cần test theo Hibernate version. |
| Bộ lọc tĩnh ở mapping | Quy tắc cố định như loại bản ghi đã xóa mềm | Không phù hợp với tenant khác nhau theo request nếu không hỗ trợ tham số. |
| Database Row-Level Security (RLS) | Lớp cô lập dữ liệu tại database khi được triển khai đúng | Cần cấu hình role, transaction context, connection pool và policy chính xác. |
| Lọc `List` bằng Java sau truy vấn | Hiển thị/tính toán trên một tập dữ liệu đã được quyền đọc | Không phải hàng rào an toàn nếu dữ liệu ngoài quyền đã được tải vào bộ nhớ/cache/log. |

Một nguyên tắc quan trọng là **lọc ở database càng sớm càng tốt** cho tập bản ghi lớn hoặc nhạy cảm, nhưng điều đó không thay kiểm soát quyền ở tầng ứng dụng.

### Luồng xử lý mong muốn

```mermaid
flowchart TD
    A["Request / saved search / job"] --> B["Parse, runtime validation"]
    B --> C["Xác thực, quyền user/tenant"]
    C --> D["Chọn predicate do code định nghĩa"]
    D --> E["Bind giá trị vào HQL/Criteria"]
    E --> F["Truy vấn DB đã giới hạn phạm vi"]
    F --> G["Kiểm tra quyền theo hành động nếu cần"]
    G --> H["Chỉ trả field/record được phép"]
```

Với Hibernate filter, có thêm bước **kích hoạt filter trên đúng `Session` trước truy vấn**. Nếu service mở session khác hoặc sử dụng native SQL, cần cơ chế ràng buộc lại ở đường đi tương ứng.

## 4. Cơ bản: HQL lọc entity đã lưu bằng parameter

Ví dụ entity `Invoice` có các thuộc tính Java `id`, `tenantId`, `status`, `deletedAt` và `reference`. HQL viết tên **entity và thuộc tính Java**, không nhất thiết giống tên bảng/cột SQL.

```java
String hql = """
    select i
    from Invoice i
    where i.tenantId = :tenantId
      and i.deletedAt is null
      and i.status = :status
    order by i.createdAt desc, i.id desc
    """;

List<Invoice> result = session.createQuery(hql, Invoice.class)
    .setParameter("tenantId", verifiedTenantId)
    .setParameter("status", InvoiceStatus.OPEN)
    .setMaxResults(50)
    .getResultList();
```

Những quyết định bảo mật:

- `verifiedTenantId` đến từ ngữ cảnh xác thực/ủy quyền của server, không lấy trực tiếp từ một field client tự khai.
- `status` là `enum` đã được chọn hoặc kiểm tra theo hợp đồng API.
- HQL source được viết sẵn và có placeholder; không có chuỗi đầu vào được nối vào câu lệnh.
- `deletedAt is null` loại bản ghi xóa mềm trong thao tác này.
- `setMaxResults(50)` kiểm soát số dòng ở API query. Để phân trang, cần thêm quy tắc giới hạn và thứ tự ổn định.
- Truy vấn vẫn cần kiểm tra quyền trên từng hóa đơn khi nghiệp vụ có role/trạng thái/quyền đặc biệt.

### Giá trị động khác identifier và cấu trúc truy vấn

Tham số như `:status` đại diện cho **giá trị**. Không thể tùy tiện thay tên entity hoặc property bằng bind parameter theo cùng cách.

```java
// KHÔNG nên cho client tự gửi HQL fragment để chọn cột sort.
String hql = "from Invoice i order by " + requestSort;
```

Nếu muốn client chọn sort, dùng enum ánh xạ sang **những mảnh HQL cố định do server định nghĩa**, hoặc dùng Criteria API với đường dẫn property được chọn từ allowlist.

```java
String orderBy = switch (sortMode) {
    case NEWEST -> "i.createdAt desc, i.id desc";
    case OLDEST -> "i.createdAt asc, i.id asc";
    case TOTAL  -> "i.totalCents asc, i.id asc";
};

String hql = "select i from Invoice i " +
    "where i.tenantId = :tenantId and i.deletedAt is null " +
    "order by " + orderBy;

List<Invoice> result = session.createQuery(hql, Invoice.class)
    .setParameter("tenantId", verifiedTenantId)
    .setMaxResults(50)
    .getResultList();
```

Ở ví dụ này, `sortMode` phải là enum đã parse hợp lệ; mọi giá trị của `orderBy` đều nằm trong source code. Không đưa `requestSort` thẳng vào HQL.

## 5. Hibernate `@Filter`: định nghĩa và kích hoạt điều kiện theo Session

**Hibernate filter** là tính năng cho phép định nghĩa điều kiện ở mapping entity/collection, rồi **bật filter và cấp tham số** trong một `Session`. Nó hữu ích khi nhiều truy vấn có chung điều kiện, chẳng hạn giới hạn tenant hoặc tập dữ liệu mà một request đang được phép xem.

> `@Filter` là tính năng riêng của Hibernate ORM, **không phải annotation tiêu chuẩn JPA**. API và chi tiết áp dụng có thể khác theo phiên bản/provider; cần xác nhận bằng test trên phiên bản thật.

### 5.1. Định nghĩa filter trên entity

Minh họa với Hibernate ORM phiên bản hỗ trợ `@FilterDef` và `@ParamDef`:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.Filter;
import org.hibernate.annotations.FilterDef;
import org.hibernate.annotations.ParamDef;
import java.util.UUID;

@Entity
@Table(name = "invoices")
@FilterDef(
    name = "tenantScope",
    parameters = @ParamDef(name = "tenantId", type = String.class)
)
@Filter(
    name = "tenantScope",
    condition = "tenant_id = :tenantId"
)
public class Invoice {
    @Id
    private UUID id;

    @Column(name = "tenant_id", nullable = false, updatable = false)
    private String tenantId;

    @Enumerated(EnumType.STRING)
    private InvoiceStatus status;

    @Column(name = "deleted_at")
    private java.time.Instant deletedAt;

    // Các field khác, constructor và getter...
}
```

Ở đây:

- `tenantScope` là **tên filter cố định** do developer định nghĩa.
- `condition = "tenant_id = :tenantId"` là **đoạn SQL condition** theo mapping Hibernate filter, sử dụng tên cột SQL `tenant_id`; không phải một HQL query hoàn chỉnh.
- `:tenantId` là placeholder; giá trị tenant được truyền riêng qua API của filter.
- `@FilterDef` mô tả filter và parameter của nó, không có ý nghĩa là filter đã được bật trên mọi session.
- Filter đang chỉ mô tả **tenant scope**, chưa loại bản ghi soft-deleted. Nếu cần cả hai, hãy định nghĩa điều kiện và chính sách tương ứng hoặc luôn thêm điều kiện nghiệp vụ trong query.

**Không** tạo `condition` bằng string từ request hoặc bản ghi lưu trong database. Filter condition phải là cấu trúc được ứng dụng kiểm soát; chỉ các **tham số giá trị** được thay đổi.

### 5.2. Kích hoạt filter trên đúng Session

```java
import org.hibernate.Session;

public List<Invoice> listOpenInvoices(
    Session session,
    String verifiedTenantId
) {
    session.enableFilter("tenantScope")
           .setParameter("tenantId", verifiedTenantId);

    return session.createQuery(
            "select i from Invoice i " +
            "where i.status = :status and i.deletedAt is null " +
            "order by i.id",
            Invoice.class
        )
        .setParameter("status", InvoiceStatus.OPEN)
        .setMaxResults(50)
        .getResultList();
}
```

Bằng cách kích hoạt filter trước truy vấn, các entity query thuộc phạm vi mà Hibernate filter hỗ trợ sẽ được ràng buộc tenant theo cấu hình này.

**Nhưng không nên suy ra rằng filter đảm bảo mọi truy cập vào entity đã được bảo vệ.** Hành vi có thể phụ thuộc vào phiên bản Hibernate và đường truy cập: `find`/load-by-ID, proxy, association, collection, native SQL, lệnh bulk update/delete, dữ liệu đã được load trong persistence context và cache.

### 5.3. Session lifecycle: bật, tắt và tránh rò ngữ cảnh

Filter gắn với một **`Session` cụ thể**. Nếu request sau dùng session khác, filter không tự đi theo; nếu một tác vụ tái sử dụng session không đúng cách, trạng thái filter có thể tồn tại hoặc bị thay đổi ngoài dự kiến.

Trong kiến trúc request/transaction scoped:

1. Xác minh identity và xác định tenant mà người dùng có quyền.
2. Mở/nhận session thuộc phạm vi xử lý có chủ đích.
3. **Bật tenant filter và cấp parameter** trước các thao tác query liên quan.
4. Thực hiện các thao tác dữ liệu, phân quyền và transaction.
5. Kết thúc phạm vi session/transaction đúng cách.

Khi thực sự **tạm bật** filter trên một session dùng cho nhiều thao tác, cần bảo đảm trạng thái được phục hồi:

```java
session.enableFilter("tenantScope")
       .setParameter("tenantId", verifiedTenantId);

try {
    return session.createQuery(
            "from Invoice i where i.deletedAt is null",
            Invoice.class
        )
        .setMaxResults(50)
        .getResultList();
} finally {
    session.disableFilter("tenantScope");
}
```

Đây là minh họa phạm vi filter có kiểm soát, **không phải mẫu giải quyết mọi use case đa tenant**. Khi filter bắt buộc để bảo vệ dữ liệu, một session mà code bất kỳ có thể `disableFilter` là rủi ro kiến trúc. Thường nên đóng gói việc tạo session/query trong một lớp mà các repository không thể tùy ý tắt bảo vệ, và sử dụng DB RLS hoặc cơ chế multi-tenancy phù hợp khi cần cô lập mạnh hơn.

**Không sử dụng session riêng lẻ làm biến toàn cục giữa nhiều thread hoặc request.** `Session` gắn với unit of work và không có hợp đồng thread-safe để dùng chung tùy ý.

## 6. Điểm giới hạn: những truy cập có thể không đi qua filter

Một lỗi thiết kế nghiêm trọng là cho rằng `@Filter` là hàng rào authorization tuyệt đối cho mọi thao tác. Thực tế cần review từng đường truy cập.

| Đường đi | Rủi ro hoặc điều cần xác minh |
|---|---|
| HQL/JPQL query thông thường | Filter có được bật trên đúng session, tham số đúng tenant, điều kiện đúng mapping không? |
| `EntityManager.find` / `Session.get` / load-by-ID | Một số phiên bản/cấu hình có xử lý khác với truy vấn entity; **không mặc định coi filter được áp dụng**. |
| Lazy-loaded association/collection | Có thể có mapping/filter riêng; kiểm tra việc tải quan hệ và cách khởi tạo. |
| Entity đã nằm trong persistence context | Có thể được trả từ identity map mà không chạy lại SQL; đừng dựa vào filter bật muộn để thu hồi quyền. |
| Second-level cache hoặc query cache | Phải xem cache key/điều kiện filter và chính sách cache; không giả định mọi lần lấy object đều chạy qua WHERE. |
| Native SQL qua Hibernate/JDBC | Có thể không chịu ảnh hưởng của Hibernate entity filter; phải có predicate an toàn riêng. |
| Bulk `UPDATE` / `DELETE` bằng HQL hoặc native SQL | Không dựa vào filter mà không kiểm chứng; nên dùng điều kiện tenant/đối tượng tường minh. |
| Async job hoặc service mở session mới | Phải truyền ngữ cảnh tenant/authorization qua cơ chế đáng tin và bật lại kiểm soát đúng chỗ. |
| Export, count, aggregate, audit query | Dễ rò dữ liệu qua kết quả thống kê ngay cả khi list page có filter. |

**Điểm học cốt lõi:** Hibernate filter có thể giảm lặp lại điều kiện trong query, nhưng **không phải thay thế cho object-level authorization** hoặc cô lập dữ liệu ở database.

### 6.1. Tra cứu một entity theo ID: ưu tiên predicate tường minh

Với endpoint `GET /invoices/{id}`, cần kiểm tra tenant cùng ID:

```java
public Invoice loadInvoiceForTenant(
    Session session,
    UUID invoiceId,
    String verifiedTenantId
) {
    return session.createQuery(
            "select i from Invoice i " +
            "where i.id = :id " +
            "and i.tenantId = :tenantId " +
            "and i.deletedAt is null",
            Invoice.class
        )
        .setParameter("id", invoiceId)
        .setParameter("tenantId", verifiedTenantId)
        .getResultStream()
        .findFirst()
        .orElseThrow(() -> new EntityNotFoundException("Invoice not found"));
}
```

Điều này tạo một điều kiện phạm vi **hiển thị rõ trong query**, bất kể trạng thái filter. Tuy nhiên, nếu ứng dụng có quy tắc “chỉ người lập hóa đơn hoặc người có quyền tài chính mới xem được”, điều kiện tenant **chưa đủ**. Cần kiểm tra permission phù hợp theo resource.

Với một số hệ thống, phản hồi `404 Not Found` cho object ngoài phạm vi giúp tránh tiết lộ sự tồn tại; điều này vẫn phải theo chính sách API.

### 6.2. Bulk update/delete: đặt ranh giới ngay trong lệnh

```java
int affected = session.createMutationQuery(
        "update Invoice i " +
        "set i.status = :nextStatus " +
        "where i.id = :id " +
        "and i.tenantId = :tenantId " +
        "and i.deletedAt is null"
    )
    .setParameter("nextStatus", InvoiceStatus.PAID)
    .setParameter("id", invoiceId)
    .setParameter("tenantId", verifiedTenantId)
    .executeUpdate();
```

Trong ví dụ Hibernate hỗ trợ `createMutationQuery`, `affected` là số dòng được cập nhật. Trước khi cho phép chuyển sang `PAID`, code còn phải kiểm tra quyền, trạng thái hiện tại và tính hợp lệ nghiệp vụ; có thể đưa điều kiện trạng thái cũ vào chính lệnh update để tránh race condition.

Bulk mutation có thể bỏ qua một số cơ chế lifecycle callback/auditing của entity hoặc làm dữ liệu đã load trong persistence context trở nên cũ. Cần kiểm tra cơ chế đồng bộ cache và transaction theo ORM/version.

**Không nên** coi `session.enableFilter("tenantScope")` là lý do bỏ `tenantId` khỏi câu bulk update mà chưa có chứng cứ rõ ràng từ phiên bản và kiểm thử runtime.

## 7. Soft delete: một loại stored entity filter khác

**Soft delete** là đánh dấu bản ghi đã bị xóa về mặt nghiệp vụ thay vì xóa vật lý, ví dụ trường `deleted_at` hoặc boolean `deleted`.

```sql
SELECT id, status
FROM invoices
WHERE tenant_id = :tenantId
  AND deleted_at IS NULL;
```

Một phương án ở Hibernate là dùng điều kiện tĩnh ở mapping hoặc cơ chế soft-delete riêng của phiên bản ORM. Các tùy chọn như `@Where` ở một số bản cũ hoặc `@SQLRestriction` ở bản mới có thể hỗ trợ lọc tĩnh, nhưng **hành vi/cấu hình tùy phiên bản** và không nên tùy tiện trộn nhiều cơ chế mà thiếu test.

Khác biệt chính:

- `deleted_at IS NULL` thường là **quy tắc cố định** cho mọi người dùng trong luồng đọc thường.
- `tenant_id = :tenantId` là **quy tắc theo ngữ cảnh request** và thường cần parameter.
- Quản trị viên có thể cần xem bản ghi đã xóa, nhưng đó phải là **một API/permission khác** chứ không nên cho người dùng bất kỳ tắt soft-delete filter.

Nếu dùng `@Filter` để lọc soft delete, hãy xem xét tình huống filter chưa bật, bị tắt hoặc một query khác không áp dụng. Với yêu cầu bắt buộc “không bao giờ hiện dữ liệu xóa mềm trừ luồng quản trị”, nên có cơ chế kiểm soát ở tầng dữ liệu/đường truy cập và test riêng.

### Soft delete không phải quyền truy cập

Một hóa đơn có `deleted_at = NULL` vẫn có thể thuộc tenant khác. Ngược lại, một hóa đơn thuộc tenant đúng nhưng đã soft-delete có thể không được phép truy cập ở API đọc thông thường.

Vì vậy, hai điều kiện là hai **bất biến riêng**; không thay một điều kiện bằng điều kiện kia.

## 8. Stored filter configuration và second-order injection

Tên bài **Stored entity filter** còn liên hệ một mẫu nghiệp vụ phổ biến: **lưu cấu hình bộ lọc** hoặc “saved search” trong database để chạy lại sau.

Ví dụ một người dùng lưu:

```json
{
  "name": "Hóa đơn cần xử lý",
  "statuses": ["OPEN", "OVERDUE"],
  "minTotalCents": 100000,
  "sort": "newest"
}
```

Cấu hình này có thể được truy xuất trong một job hoặc lần đăng nhập sau. **Dữ liệu đã nằm trong database không tự trở thành dữ liệu đáng tin.** Nếu ứng dụng lấy một chuỗi `whereClause` từng do người dùng lưu rồi ghép thành HQL ở lần sử dụng sau, đó là nguy cơ **second-order injection**: đầu vào không đáng tin được lưu lại, sau đó mới đi tới query interpreter.

### Mẫu không an toàn

```java
// Dữ liệu từng lưu trong database, không có nghĩa là trusted code.
String storedWhere = savedSearch.getWhereExpression();

String hql = "select i from Invoice i where " + storedWhere;
List<Invoice> result =
    session.createQuery(hql, Invoice.class).getResultList();
```

Nếu `storedWhere` đến từ người dùng/đối tác, ứng dụng đã cho dữ liệu quyết định **cú pháp HQL**. Việc validate ở thời điểm lưu hoặc mã hóa Base64 không bảo đảm rằng mọi cú pháp được chạy sau đó đều hợp lệ/được phép.

### Mẫu thiết kế an toàn hơn: lưu dữ liệu có schema

```java
// DTO ví dụ: dữ liệu không chứa cú pháp HQL.
record SavedInvoiceFilter(
    Set<InvoiceStatus> statuses,
    Long minTotalCents,
    SortMode sort
) {}
```

Khi thực thi:

1. Parse và validate lại saved configuration theo phiên bản schema hiện hành.
2. Xác minh quyền sở hữu saved search và quyền người dùng thực thi hiện tại.
3. Ánh xạ `sort` sang một tập cấu trúc truy vấn **cố định**.
4. Dùng parameter binding cho `statuses` và `minTotalCents`.
5. Luôn gắn điều kiện tenant/soft delete/object permission ở backend.

Không cho client gửi nguyên HQL/SQL text vào một field chỉ vì nó sẽ được lưu trong database trước khi chạy.

## 9. HQL cho saved filter: bind collection và lựa chọn sort cố định

Giả sử `statuses` chứa từ một đến ba enum đã được allowlist; `minTotalCents` là số không âm trong giới hạn; `sort` là `NEWEST` hoặc `TOTAL_ASC`.

```java
String orderBy = switch (filter.sort()) {
    case NEWEST -> "i.createdAt desc, i.id desc";
    case TOTAL_ASC -> "i.totalCents asc, i.id asc";
};

String hql = "select i from Invoice i " +
    "where i.tenantId = :tenantId " +
    "and i.deletedAt is null " +
    "and i.status in :statuses " +
    "and i.totalCents >= :minTotal " +
    "order by " + orderBy;

List<Invoice> result = session.createQuery(hql, Invoice.class)
    .setParameter("tenantId", verifiedTenantId)
    .setParameterList("statuses", filter.statuses())
    .setParameter("minTotal", filter.minTotalCents())
    .setMaxResults(50)
    .getResultList();
```

Ở đây, `filter` phải là một đối tượng đã validate, `filter.statuses()` không rỗng và chứa enum hợp lệ; `filter.minTotalCents()` có giá trị cụ thể. Ví dụ dùng API `setParameterList` của Hibernate; chi tiết API có thể khác nếu dùng JPA `TypedQuery` thuần.

Nếu filter cho phép **không gửi `minTotalCents`**, code cần xây dựng điều kiện tùy chọn từ **mảnh HQL cố định**, không bind `null` vào `>=` rồi kỳ vọng đúng nghiệp vụ. Nếu tập `statuses` rỗng, cần định nghĩa rõ “không có kết quả” hay “không lọc trạng thái”; không tạo biểu thức `IN ()` mơ hồ.

**Không dựa vào stored `sort` để cấp quyền chọn biểu thức tùy ý.** Một bản ghi saved search có thể được sửa qua API khác hoặc tồn tại từ phiên bản cũ; lựa chọn trong đó vẫn phải qua allowlist tại thời điểm chạy.

## 10. Criteria API: xây điều kiện động mà không ghép HQL từ input

Criteria API cho phép ứng dụng dựng các predicate bằng object thay vì tự ghép chuỗi HQL. Ví dụ minh họa dùng Jakarta Persistence:

```java
import jakarta.persistence.criteria.*;

public List<Invoice> search(
    Session session,
    String verifiedTenantId,
    InvoiceStatus requestedStatus
) {
    CriteriaBuilder cb = session.getCriteriaBuilder();
    CriteriaQuery<Invoice> cq =
        cb.createQuery(Invoice.class);
    Root<Invoice> invoice = cq.from(Invoice.class);

    Predicate tenantScope =
        cb.equal(invoice.get("tenantId"), verifiedTenantId);
    Predicate notDeleted =
        cb.isNull(invoice.get("deletedAt"));
    Predicate status =
        cb.equal(invoice.get("status"), requestedStatus);

    cq.select(invoice)
      .where(cb.and(tenantScope, notDeleted, status))
      .orderBy(
          cb.desc(invoice.get("createdAt")),
          cb.desc(invoice.get("id"))
      );

    return session.createQuery(cq)
        .setMaxResults(50)
        .getResultList();
}
```

Ở đây, provider ORM có trách nhiệm chuyển giá trị trong predicate thành query phù hợp với database. Tuy nhiên, **Criteria API không tự bảo đảm authorization**; code vẫn phải quyết định tenant và status được phép.

Nếu ứng dụng cho client tự nhập tên property:

```java
// Không được dùng trực tiếp tên property do client tự khai
// mà không có allowlist và hợp đồng type/permission.
Path<?> path = invoice.get(requestedFieldName);
```

Dù không còn lỗi nối HQL cổ điển, việc cho client tự chọn mọi field có thể làm lộ dữ liệu, gây query tốn tài nguyên hoặc phá quy tắc nghiệp vụ. Nên ánh xạ enum từ request sang các `Path` cố định của entity và chỉ cho phép filter/sort có ý nghĩa rõ ràng.

## 11. Tenant isolation: lọc dữ liệu không đồng nghĩa phân quyền

Tenant filter chỉ nên là một lớp giảm nguy cơ quên điều kiện trong một số query. Cần thiết kế **tenant isolation** có căn cứ:

- Danh tính và tenant hiện hành đến từ session/token đã xác minh hoặc một bước chọn tenant có kiểm tra quyền thành viên.
- Quyền đối với **loại thao tác** như `invoice:read`, `invoice:approve` được kiểm tra độc lập với việc tài nguyên thuộc cùng tenant.
- Quyền đối với **từng object** có thể cần kiểm tra owner, phòng ban, trạng thái, vai trò hoặc cơ chế khác.
- Tác vụ nội bộ và batch job phải có **service identity** và scope riêng; không tự mặc định service có thể bỏ qua mọi filter.
- Native SQL, reporting/analytics, export, cache và background job phải nằm trong chính sách cô lập, không chỉ code repository mặc định.

### Defense in depth với Row-Level Security

Một số hệ thống sử dụng **Row-Level Security** ở PostgreSQL hoặc cơ chế cô lập bằng schema/database riêng theo tenant để tăng độ tin cậy. Nếu có RLS:

- Application role phải chịu các policy được định nghĩa; kiểm tra vai trò có quyền bypass RLS hay không.
- Tenant context phải được thiết lập đúng **trong phạm vi transaction/connection**, và không được rò sang request khác khi dùng connection pool.
- Các query/update vẫn cần bind parameter để tránh SQL injection.
- Phải test đường truy cập trực tiếp bằng SQL, không chỉ qua Hibernate filter.

RLS có thể bảo vệ khi một repository quên điều kiện tenant, nhưng cấu hình sai policy, role hoặc connection context cũng tạo lỗ hổng. **Không xem tên công nghệ là bằng chứng bảo mật**.

## 12. Hiệu năng và tính đúng đắn của filter

Một filter đúng về cú pháp có thể vẫn gây tác động xấu khi vận hành:

1. **N+1 queries:** truy vấn danh sách entity rồi load quan hệ từng bản ghi có thể phát sinh nhiều query. Nếu thêm filter trên association, cần kiểm tra SQL thực tế.
2. **Chỉ mục:** điều kiện tenant/status/deletedAt và thứ tự sort cần được đo trên dữ liệu đại diện; có thể cần index phù hợp.
3. **Phân trang:** `setMaxResults` không bảo đảm truy vấn nhẹ nếu join/aggregate/sort phức tạp. `ORDER BY` nên có tie-breaker để kết quả ổn định.
4. **Count query:** endpoint trả `totalCount` phải đếm cùng phạm vi tenant/soft-delete như danh sách; nếu không, có thể rò số liệu hoặc phân trang sai.
5. **Fetch join và phân trang:** một số pattern collection fetch join có thể làm ORM xử lý phân trang không như dự kiến; cần kiểm tra SQL thực tế và cảnh báo của framework.
6. **Cache:** nếu cache dùng chung giữa tenant hoặc không phân biệt scope, cần test để tránh lộ object/collection đã được load trong ngữ cảnh khác.
7. **Audit/logging:** ngay cả khi response được lọc, không được log hoặc phát sự kiện chứa entity ngoài phạm vi quyền.
8. **Query timeout/quota:** filter không thay giới hạn tài nguyên, đặc biệt với tìm kiếm fuzzy, export hoặc các tập dữ liệu lớn.

Nếu API cần trả `Page<Invoice>`, cả query lấy items lẫn query đếm tổng phải sử dụng **cùng điều kiện phạm vi**. Không chỉ lọc `items` sau khi lấy từ database rồi giữ nguyên `totalCount` của toàn hệ thống.

## 13. Một ví dụ endpoint đầy đủ về tư duy thiết kế

Giả sử API `GET /api/invoices?status=OPEN&sort=newest` cần danh sách hóa đơn của tenant hiện hành, không bao gồm bản ghi đã xóa mềm.

### Hợp đồng

| Giá trị | Nguồn | Kiểm soát |
|---|---|---|
| `tenantId` | Identity/context đã xác minh phía server | Kiểm tra quyền thành viên tenant và scope truy cập. |
| `status` | Query string client | Enum như `OPEN`, `PAID`, `OVERDUE`; xem role có được đọc trạng thái tương ứng không. |
| `sort` | Query string client | Chỉ `newest` hoặc `total_asc`, ánh xạ sang HQL cố định. |
| `limit` | Server hoặc số đã validate từ client | Số nguyên trong khoảng, ví dụ 1–50. |
| `deletedAt` | Cột trong entity | Điều kiện soft-delete do server quyết định. |

### Mã HQL minh họa

```java
public List<Invoice> listInvoices(
    Session session,
    String verifiedTenantId,
    InvoiceStatus status,
    SortMode sort,
    int limit
) {
    if (verifiedTenantId == null || verifiedTenantId.isBlank()) {
        throw new IllegalArgumentException("Missing verified tenant");
    }
    if (limit < 1 || limit > 50) {
        throw new IllegalArgumentException("Invalid limit");
    }

    String order = switch (sort) {
        case NEWEST -> "i.createdAt desc, i.id desc";
        case TOTAL_ASC -> "i.totalCents asc, i.id asc";
    };

    String hql = "select i from Invoice i " +
        "where i.tenantId = :tenantId " +
        "and i.deletedAt is null " +
        "and i.status = :status " +
        "order by " + order;

    return session.createQuery(hql, Invoice.class)
        .setParameter("tenantId", verifiedTenantId)
        .setParameter("status", status)
        .setMaxResults(limit)
        .getResultList();
}
```

Mã này chủ động đặt điều kiện tenant ngay trong HQL, nên không phụ thuộc vào việc `@Filter` đã được bật hay chưa. Nó cũng không tự thực hiện kiểm tra `invoice:read` hoặc quyền trên từng hóa đơn; middleware/service layer phải chịu trách nhiệm đó. Tham số `status` phải là enum đã validate trước khi gọi hàm.

**Vì sao vẫn nên biết `@Filter`?** Trong hệ thống có nhiều repository, một session filter có thể giảm lặp điều kiện và giảm sai sót. Nhưng query tường minh ở các API bảo mật cao, kết hợp chính sách dữ liệu và kiểm thử, có thể tạo ranh giới dễ đánh giá hơn. Lựa chọn phụ thuộc kiến trúc và đặc điểm Hibernate phiên bản triển khai.

## 14. Các lỗi thường gặp

### 14.1. Bật filter ở một session, query ở session khác

Một service bật `tenantScope` trên session A, nhưng repository mở session B. Query ở B không có cấu hình đã bật của A. Tránh tạo session ngầm không rõ lifecycle; xác nhận đúng session/transaction mà repository đang dùng.

### 14.2. Quên bật filter cho một endpoint

Nếu filter mặc định không bật, một code path gọi query trước khi enable có thể đọc rộng hơn dự kiến. Với giới hạn bảo mật bắt buộc, nên thiết kế **fail closed** khi thiếu tenant context và có các predicate/phòng vệ tường minh tại điểm truy cập.

### 14.3. Đọc entity theo ID rồi tin vào filter

Entity load-by-ID, cache và persistence context có ngữ nghĩa khác query thông thường ở những cấu hình/phiên bản. Không khẳng định “bật `@Filter` = mọi `find(id)` an toàn”. Hãy dùng điều kiện tenant/ownership rõ ràng hoặc một API có bảo đảm đã được kiểm chứng và test trên runtime thật.

### 14.4. Cho phép quản trị viên tắt mọi filter mà không kiểm soát

Một người có quyền quản trị danh mục chưa chắc được phép xem dữ liệu mọi tenant. Các thao tác vượt phạm vi phải có API, role, audit và cơ chế xác nhận riêng; tránh để bất kỳ đoạn code nào cũng có thể vô hiệu hóa lớp cô lập.

### 14.5. Dữ liệu đã lưu được nối thành HQL

`savedSearch.getWhereExpression()`, `entity.getSortColumn()` hoặc `storedRule.getQuery()` có thể xuất phát từ người dùng trước đây. Nếu được ghép trực tiếp vào HQL, đó là đường **second-order injection**. Lưu cấu hình có cấu trúc; dựng query bằng code và bind giá trị.

### 14.6. Lọc `List` sau khi tải tất cả entity

`findAll()` rồi `stream().filter(i -> sameTenant(i))` không phải tenant isolation. Dữ liệu ngoài quyền đã xuất hiện trong application memory, có thể được log, cached, counted hoặc dùng trong tác vụ khác. Hãy lọc ngay trong database/query và kiểm tra quyền.

### 14.7. Tin ORM tự khắc ngăn mọi SQL injection

Các API `createNativeQuery`, HQL text nối chuỗi, `raw` expression và stored procedure tạo SQL động vẫn có thể tiềm ẩn injection. Cần review **điểm giá trị đi vào cú pháp truy vấn** thay vì chỉ nhìn thấy chữ “ORM”.

### 14.8. Bỏ qua trạng thái soft delete hoặc quyền khi cập nhật

Danh sách hóa đơn có thể đã loại bản ghi xóa mềm, nhưng lệnh cập nhật theo ID không kiểm tra `deletedAt`, `tenantId` hoặc trạng thái hiện tại. Kết quả là API vẫn sửa được bản ghi lẽ ra không truy cập được. Đặt điều kiện đúng vào mutation và bảo vệ transaction.

## 15. Kiểm thử Stored entity filter

Kiểm thử phải bao phủ **cả dữ liệu đúng phạm vi, dữ liệu ngoài phạm vi và đường truy cập khác nhau**.

| Trường hợp | Thiết lập hoặc request | Kỳ vọng |
|---|---|---|
| Entity hợp lệ | Tenant A đọc invoice A chưa xóa | Có kết quả đúng trạng thái/quyền. |
| Cross-tenant | Tenant A biết invoice ID của tenant B | Không lấy được dữ liệu B. |
| Filter chưa bật | Repository dùng session chưa enable | Không được lộ dữ liệu nếu tenant scope là bắt buộc. |
| Filter sai parameter | `tenantId` không được set hoặc sai | Thất bại an toàn, không đọc tenant khác. |
| Load-by-ID | `find/get(id)` hoặc truy cập reference | Không lộ entity ngoài phạm vi; test đúng Hibernate version. |
| Lazy association | Load chi tiết hóa đơn và các dòng hóa đơn | Các quan hệ không lộ record ngoài quyền. |
| Persistence context | Entity đã load trước khi filter bật/đổi | Không được xem filter muộn là bằng chứng thu hồi quyền. |
| Second-level cache | Cùng ID/scope qua tenant hoặc session khác | Không lộ entity hoặc collection sai phạm vi. |
| Native SQL | Báo cáo gọi JDBC/Hibernate native query | Có điều kiện tenant/quyền riêng và bind parameter. |
| Bulk mutation | Update/delete invoice theo ID | Không cập nhật record tenant khác/đã xóa; kiểm tra affected rows. |
| Soft delete | Record có `deletedAt != null` | Không xuất hiện trong API đọc thường. |
| Saved search | Filter được lưu từ phiên bản cũ hoặc người dùng khác | Validate lại schema và quyền; không chạy raw HQL. |
| Chuỗi giống HQL | `reference` chứa dấu nháy/ký tự đặc biệt | Được bind như dữ liệu, không đổi cấu trúc query. |
| Sort ngoài allowlist | Client gửi tên property hoặc HQL fragment tùy ý | Bị từ chối, không được dùng làm `ORDER BY`. |
| Count/pagination | Danh sách có scope đúng nhưng tổng đếm rộng | Total count cũng theo đúng scope; không rò thống kê. |
| Async/background job | Worker mở session riêng | Tenant/service scope được xác minh và áp dụng. |
| Quyền theo hành động | Người được xem nhưng không được phê duyệt | Không update state dù đọc được entity. |

### Thiết kế integration test hai tenant

1. Tạo dữ liệu test của tenant A và B, mỗi bên có hóa đơn chưa xóa, đã xóa mềm và trạng thái khác nhau.
2. Gọi endpoint list với identity A, xác minh không có invoice B trong **items** hoặc **totalCount**.
3. Gọi API detail với ID của B và identity A, kiểm tra cả response lẫn log/event, không chỉ HTTP status.
4. Test trực tiếp `Session.find`, native query, query có association và bulk update nếu codebase có những đường đi đó.
5. Test reuse connection/session theo lifecycle ứng dụng, tránh rò filter hoặc tenant context giữa requests.
6. Lưu một saved filter có chuỗi đặc biệt, đọc lại và thực thi; xác nhận giá trị được bind, không trở thành cú pháp HQL.
7. Kiểm tra DB và side effects: mutation bị từ chối không làm thay đổi record trước khi trả lỗi.
8. Nếu dùng RLS, test quyền database của application role và hành vi khi tenant context không được thiết lập.

### Kiểm thử query/bind thực tế

Trong môi trường test, có thể thu thập **SQL text hoặc HQL source** và thông tin bind parameter (không log bí mật) để kiểm tra rằng:

- Các query đọc nhạy cảm đều có tenant/ownership predicate hoặc cơ chế RLS được chứng minh.
- Giá trị từ request và saved configuration nằm trong tham số, không xuất hiện trong cấu trúc câu query.
- Điều kiện filter có hiệu lực trong các phiên bản Hibernate và những API truy cập đang dùng.
- Không có mảnh `ORDER BY`, `WHERE` hoặc tên property do client điều khiển trực tiếp.

Unit test một phương thức repository là hữu ích, nhưng **integration test trên Hibernate và database thực** mới xác nhận hành vi của filter, join, cache và mutation.

## 16. Bài thực hành: trang quản lý hóa đơn đa tenant

Một ứng dụng dùng Hibernate có cấu hình:

```java
session.enableFilter("tenantScope")
       .setParameter("tenantId", currentTenantId);
```

Nhóm phát triển cho rằng từ nay mọi entity đều an toàn. Tuy nhiên:

- Endpoint danh sách dùng HQL và trả hóa đơn đúng tenant.
- Endpoint chi tiết dùng `session.find(Invoice.class, id)`.
- Một báo cáo dùng `createNativeQuery` rồi tự ghép điều kiện từ saved filter.
- Một job đồng bộ gọi bulk update theo ID, không có điều kiện tenant.
- Trang admin hiển thị số lượng hóa đơn của toàn hệ thống cho user tenant.

**Câu hỏi:**

1. Những đường đi nào có thể bỏ qua cơ chế filter đã bật? Vì sao?
2. Saved filter gây nguy cơ injection ở bước nào?
3. Cách kiểm tra tenant khi load-by-ID và bulk update nên được thiết kế ra sao?
4. Có thể lấy tổng số hóa đơn toàn hệ thống làm total count cho trang tenant không?
5. Nếu bật filter đúng nhưng người dùng có cùng tenant không đủ quyền phê duyệt, endpoint approve cần kiểm tra gì?
6. Nên bổ sung kiểm thử nào trước khi kết luận tenant isolation được bảo đảm?

**Gợi ý giải:** không giả định filter bao phủ `find`/cache, native SQL, bulk mutation hoặc các session khác; dùng predicate tenant/authorization tường minh và kiểm tra runtime. Saved filter phải lưu dữ liệu có schema rồi bind tham số, không chạy raw expression từ database. Total count cũng giới hạn tenant và điều kiện soft delete. Quyền approve phải kiểm tra riêng; kiểm thử nhiều tenant, soft delete, association, cache, bulk, async, count và quyền theo hành động.

## 17. Checklist code review

- [ ] Entity filtering có hợp đồng rõ: tenant, owner, status, soft delete và quyền nghiệp vụ.
- [ ] Dữ liệu đầu vào, kể cả saved search đã lưu, được parse/validate theo schema hiện hành.
- [ ] HQL/JPQL dùng named bind parameters; không nối raw giá trị thành HQL source.
- [ ] Tên entity, property, toán tử, sort chỉ được chọn từ allowlist/ánh xạ cố định.
- [ ] Nếu dùng Hibernate `@Filter`, đã xác minh cấu hình `@FilterDef`, điều kiện, parameter và lifecycle `Session`.
- [ ] Filter bắt buộc được bật trên đúng session trước khi truy vấn; thiếu identity/tenant thì thất bại an toàn.
- [ ] Đã kiểm tra `find/get` theo ID, lazy association/collection, persistence context, second-level cache và query cache.
- [ ] Native SQL, bulk update/delete, reporting, export và job có chính sách tenant/quyền riêng.
- [ ] Soft delete không bị bỏ quên ở detail, update, count hoặc association.
- [ ] Authentication/authorization theo từng hành động/tài nguyên không bị thay bằng filter.
- [ ] Hệ thống không tải toàn bộ dữ liệu ngoài quyền rồi mới lọc bằng Java.
- [ ] Saved filter chỉ lưu lựa chọn có cấu trúc, không lưu HQL/SQL tùy ý để thực thi.
- [ ] Query có giới hạn kích thước, thứ tự ổn định, count cùng scope, timeout và index phù hợp.
- [ ] Đã test dữ liệu của ít nhất hai tenant, quyền khác nhau, cache, session mới, job và mutation.
- [ ] Nếu có RLS, đã kiểm tra application role, context transaction và connection pool để tránh bypass hoặc rò tenant.

## Ghi nhớ

**Stored entity filter giúp ứng dụng chỉ truy vấn tập entity đã lưu phù hợp với ngữ cảnh và nghiệp vụ.** Trong Hibernate/HQL, việc lọc có thể được thực hiện bằng query tường minh, Criteria API hoặc `@Filter` theo `Session`. Nhưng **lọc entity không tự đồng nghĩa phân quyền**; `@Filter` không được giả định bao phủ mọi kiểu load/query/mutation, và dữ liệu từng lưu trong database vẫn có thể là đầu vào **second-order injection**. Hãy giữ cú pháp HQL do server quản lý, bind giá trị, xác minh tenant/owner/quyền, xử lý soft delete nhất quán và kiểm thử trên Hibernate/database thực.
