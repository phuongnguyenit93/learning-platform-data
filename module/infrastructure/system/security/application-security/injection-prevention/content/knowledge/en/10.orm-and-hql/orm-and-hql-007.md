# Native query parameter: tham số hóa SQL gốc trong ORM và Hibernate

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt truy vấn theo ngôn ngữ ORM (**JPQL/HQL**) và truy vấn SQL gốc (**native query**), đồng thời giải thích vì sao cả hai đều có thể phát sinh injection nếu ghép chuỗi dữ liệu không tin cậy.
2. Sử dụng **bind parameters** khi gọi `EntityManager.createNativeQuery`, Hibernate `Session.createNativeQuery` và Spring Data JPA `@Query(nativeQuery = true)`.
3. Nhận biết khác biệt giữa **positional parameters** và **named parameters**, đặc biệt giới hạn tính di động của cú pháp đặt tên trong native SQL theo Jakarta Persistence.
4. Xây truy vấn có bộ lọc động, danh sách `IN`, tìm kiếm `LIKE`, phân trang và `ORDER BY` mà không để dữ liệu biến thành cấu trúc SQL.
5. Kiểm thử việc binding, kiểm soát quyền tenant, kiểu dữ liệu, kết quả truy vấn và nguy cơ **second-order SQL injection** trong các tác vụ đọc lại dữ liệu đã lưu.

Bài thuộc chương **ORM và HQL** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Đề tài trực tiếp ở đây là **Native query parameter**: truyền giá trị riêng khỏi cú pháp SQL ngay cả khi ứng dụng đang sử dụng ORM.

## 1. ORM không có nghĩa mọi câu SQL đều an toàn

ORM (*Object-Relational Mapping*) cho phép lập trình viên làm việc với entity và quan hệ thay vì phải tự viết mọi câu SQL. Trong hệ sinh thái Java, thường gặp:

- **JPQL**: Jakarta Persistence Query Language, truy vấn dựa trên entity và thuộc tính đã ánh xạ.
- **HQL**: Hibernate Query Language, ngôn ngữ truy vấn của Hibernate với các tính năng bổ sung so với JPQL tùy phiên bản.
- **Native SQL**: truy vấn viết theo cú pháp SQL thực tế của hệ quản trị (PostgreSQL, MySQL, Oracle, SQL Server...), sau đó được ORM/driver thực thi.

Ví dụ về cách diễn đạt:

~~~java
// JPQL: UserEntity là tên entity, username là thuộc tính Java.
String jpql = """
    SELECT u FROM UserEntity u
    WHERE u.tenantId = :tenantId AND u.username = :username
    """;

// Native SQL: app_users và tenant_id là bảng/cột trong database.
String sql = """
    SELECT u.* FROM app_users u
    WHERE u.tenant_id = ? AND u.username = ?
    """;
~~~

Truy vấn native hữu ích khi cần cú pháp database-specific, hàm SQL đặc biệt, CTE, window function, tối ưu hóa phức tạp hoặc report khó biểu diễn bằng JPQL/HQL. Nhưng chuyển từ JPQL sang native query **không làm mất ranh giới tin cậy**: phần dữ liệu từ request, file, queue hay database phải tiếp tục đi qua API binding.

### Ba lớp cần phân biệt

| Lớp | Câu hỏi bảo mật | Ví dụ |
|---|---|---|
| Input validation | Giá trị có đúng kiểu, định dạng và miền nghiệp vụ không? | `status` chỉ là `active` hoặc `disabled` |
| Parameter binding | Giá trị có bị SQL parser coi là cú pháp không? | `WHERE username = ?` và `setParameter(1, username)` |
| Authorization | Người gọi có quyền đối với bản ghi không? | Ràng buộc `tenant_id` từ phiên đã xác thực |

Một câu native query có bind parameter đúng vẫn có thể trả dữ liệu ngoài quyền nếu quên điều kiện tenant. Ngược lại, có điều kiện tenant nhưng nối tên người dùng vào SQL vẫn có nguy cơ injection.

## 2. Source, parser và sink trong native query

~~~mermaid
flowchart LR
    A["HTTP / form / JSON / đối tác"] --> B["Parser và schema validation"]
    B --> C["Service nghiệp vụ"]
    D[("Database / cache / queue")] --> C
    C --> E["SQL text cố định hoặc cấu trúc từ allowlist"]
    C --> F["Giá trị bind"]
    E --> G["ORM / native query API"]
    F --> G
    G --> H["Driver và SQL engine"]
    H --> I[("Bản ghi trong phạm vi quyền")]
~~~

Điều phải giữ nhất quán là:

1. **SQL text** chỉ được xây từ các phần cú pháp do ứng dụng kiểm soát.
2. **Giá trị** do client hoặc hệ thống bên ngoài cung cấp được truyền qua parameter-binding API, không nội suy vào text truy vấn.
3. **Cấu trúc động** như tên cột, bảng, chiều sort hoặc kiểu JOIN phải do allowlist hoặc query builder đáng tin cậy lựa chọn.
4. **Quyền truy cập** phải được kiểm tra riêng, kể cả khi ORM tạo ra SQL hợp lệ.

## 3. Lỗi nền tảng: ghép chuỗi rồi gọi createNativeQuery

Đoạn code sau là ví dụ không an toàn:

~~~java
// SAI: username do client kiểm soát được đưa vào cú pháp SQL.
String username = request.getUsername();

String sql = "SELECT * FROM app_users " +
    "WHERE tenant_id = " + authenticatedTenantId +
    " AND username = '" + username + "'";

List<?> rows = entityManager.createNativeQuery(sql).getResultList();
~~~

Một tên hợp lệ như `O'Neil` có thể làm hỏng cú pháp, và những chuỗi được tạo có chủ ý để giống biểu thức SQL có thể thay đổi logic truy vấn. Việc câu lệnh đi qua `createNativeQuery` không tự khiến nội dung SQL vừa được nối chuỗi trở nên an toàn.

Một biến thể vẫn sai dù có phần đã được bind:

~~~java
String sql = "SELECT * FROM app_users " +
    "WHERE tenant_id = ? AND username = '" + request.getUsername() + "'";

Query query = entityManager.createNativeQuery(sql);
query.setParameter(1, authenticatedTenantId);
~~~

Ở đây `tenant_id` được bind nhưng `username` vẫn đi vào cú pháp. Bảo vệ một placeholder không bao phủ những phần SQL khác bị nối từ đầu vào không tin cậy.

## 4. Giải pháp cơ bản: EntityManager với positional parameters

Đối với **native SQL** trong Jakarta Persistence, cách dùng **positional binding** là lựa chọn cần ưu tiên khi muốn tính di động giữa các provider. Ví dụ minh họa với một entity `UserEntity` đã được ánh xạ tới bảng `app_users`:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.Query;
import java.util.List;

public class UserSearchRepository {
    private final EntityManager em;

    public UserSearchRepository(EntityManager em) {
        this.em = em;
    }

    @SuppressWarnings("unchecked")
    public List<UserEntity> findByName(
            long authenticatedTenantId,
            String username) {

        String sql = """
            SELECT u.*
            FROM app_users u
            WHERE u.tenant_id = ? AND u.username = ?
            """;

        Query query = em.createNativeQuery(sql, UserEntity.class);
        query.setParameter(1, authenticatedTenantId);
        query.setParameter(2, username);

        return (List<UserEntity>) query.getResultList();
    }
}
~~~

Cơ chế cần chú ý:

- Dấu `?` là vị trí giá trị; `setParameter(1, ...)` và `setParameter(2, ...)` dùng **chỉ số tham số bắt đầu từ 1** trong API.
- `username` có thể chứa dấu nháy đơn và ký tự đặc biệt nhưng vẫn là giá trị so sánh.
- `authenticatedTenantId` cần đến từ ngữ cảnh xác thực ở backend, không lấy từ một trường `tenantId` ẩn hay JSON body.
- `UserEntity.class` yêu cầu entity mapping phù hợp với các cột được chọn, đặc biệt cột định danh và những trường cần thiết để ORM dựng entity.
- Đường code thực tế cần kiểm soát transaction, connection, exception và quyền dữ liệu theo kiến trúc dự án.

**Lưu ý tính di động:** cú pháp placeholder, quy tắc type mapping và các khả năng khác của native SQL có thể chịu ảnh hưởng của provider/dialect. Truy vấn trên dùng dấu `?` cho các vị trí giá trị và binding theo số thứ tự; đừng giả định mọi cú pháp placeholder của JPQL/HQL đều được tất cả native-query provider hiểu y hệt. Hãy kiểm tra thực tế với database và provider được triển khai.

### Vì sao không tự quote giá trị?

Không viết:

~~~java
// Sai: biến một giá trị thành đoạn SQL đã quote bằng tay.
String quoted = "'" + username.replace("'", "''") + "'";
String sql = "SELECT * FROM app_users WHERE username = " + quoted;
~~~

Phép escape tự viết rất dễ sai khi thay dialect, encoding, nhiều lớp parse hoặc các ngữ cảnh khác ngoài string literal. Quan trọng hơn, nó tạo thói quen biến dữ liệu thành text SQL. Dùng bind parameter để thư viện/driver chịu trách nhiệm biểu diễn giá trị đúng API.

## 5. Named parameters trong native query của Hibernate

Hibernate có API native query hỗ trợ **named parameters** như `:tenantId` và `:username`. Ví dụ với `Session`:

~~~java
import org.hibernate.Session;
import org.hibernate.query.NativeQuery;
import java.util.List;

public List<UserEntity> findByNameHibernate(
        Session session,
        long authenticatedTenantId,
        String username) {

    NativeQuery<UserEntity> query = session.createNativeQuery(
        """
        SELECT u.*
        FROM app_users u
        WHERE u.tenant_id = :tenantId
          AND u.username = :username
        """,
        UserEntity.class
    );

    query.setParameter("tenantId", authenticatedTenantId);
    query.setParameter("username", username);
    return query.getResultList();
}
~~~

Điểm quan trọng là phương thức `setParameter` **nhận giá trị riêng**, và Hibernate thay nhiệm vụ ánh xạ placeholder sang các tham số thực thi. Cú pháp named parameter trong native SQL ở đây dựa vào khả năng của **Hibernate**, không nên được coi là bảo đảm khả chuyển của chuẩn Jakarta Persistence trên mọi provider.

### Phân biệt ba khái niệm rất dễ nhầm

| Tên gọi | Ý nghĩa | Ví dụ |
|---|---|---|
| **Native query** | Một câu SQL gốc chạy qua ORM | `session.createNativeQuery(...)` |
| **Named parameter** | Placeholder mang tên cho **giá trị** | `:tenantId`, `:username` |
| **Named native query** | Một truy vấn SQL gốc được **đăng ký tên** để gọi lại | `@NamedNativeQuery(name = "...", query = "...")` |

Một *named native query* có thể dùng positional parameters; tên định danh của truy vấn và tên placeholder là hai vấn đề độc lập.

## 6. Spring Data JPA: @Query(nativeQuery = true)

Spring Data JPA cho phép khai báo native SQL trong repository. Ví dụ:

~~~java
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface UserRepository extends JpaRepository<UserEntity, Long> {

    @Query(
        value = """
            SELECT u.*
            FROM app_users u
            WHERE u.tenant_id = :tenantId
              AND u.username = :username
            """,
        nativeQuery = true
    )
    List<UserEntity> findByTenantAndUsername(
        @Param("tenantId") long tenantId,
        @Param("username") String username
    );
}
~~~

Trong trường hợp này, `@Param` nối tham số của phương thức repository với placeholder do stack Spring Data JPA/provider xử lý. Khi gọi phương thức, không cần tạo SQL bằng phép nối chuỗi.

Những điểm cần lưu ý:

1. `nativeQuery = true` yêu cầu các tên bảng/cột là **tên trong database**, không phải đường dẫn thuộc tính JPQL.
2. Tên `@Param` phải khớp placeholder; lỗi sai tên thường gây exception ở runtime.
3. Cơ chế hỗ trợ named placeholders và cách xử lý truy vấn native phụ thuộc tổ hợp **Spring Data JPA + provider + dialect**. Không lấy hành vi Spring làm bảo đảm cho một provider JPA khác.
4. Repository có thể hỗ trợ mapping entity hoặc projection theo API cụ thể; không mặc định mọi danh sách cột đều ánh xạ chính xác vào `UserEntity`.
5. Quy tắc tenant và quyền truy cập phải được áp dụng **ở lời gọi và trong truy vấn**. `@Query` không tự xác định người dùng được xem bản ghi nào.

### Có thể truyền sort do client trực tiếp vào native query không?

Không nên coi `Sort` hoặc một tên field đến từ request là mảnh SQL đã an toàn để nối vào native query. Mỗi API của Spring Data có quy định riêng về sắp xếp và phân trang native SQL; một số cấu trúc động có thể không được hỗ trợ tự động hoặc cần parser/query rewriting.

Khi cần `ORDER BY` động, dùng lựa chọn đã được **allowlist**, query builder chuyên dụng hoặc các phương thức repository có truy vấn cố định. Xác nhận SQL thực sự được tạo và kết quả sắp xếp trong kiểm thử tích hợp.

## 7. HQL/JPQL và native SQL: giống nhau ở ranh giới binding, khác nhau ở cấu trúc

HQL và JPQL làm việc trên entity model:

~~~java
import jakarta.persistence.TypedQuery;

TypedQuery<UserEntity> query = em.createQuery(
    """
    SELECT u FROM UserEntity u
    WHERE u.tenantId = :tenantId
      AND u.username = :username
    """,
    UserEntity.class
);

query.setParameter("tenantId", authenticatedTenantId);
query.setParameter("username", username);
List<UserEntity> results = query.getResultList();
~~~

Native SQL làm việc với schema thực:

~~~java
Query query = em.createNativeQuery(
    """
    SELECT u.*
    FROM app_users u
    WHERE u.tenant_id = ? AND u.username = ?
    """,
    UserEntity.class
);

query.setParameter(1, authenticatedTenantId);
query.setParameter(2, username);
List<?> results = query.getResultList();
~~~

**Điểm chung:** cả hai cần tách giá trị khỏi cú pháp. **Điểm khác:** native SQL phải quan tâm trực tiếp tới bảng, cột, SQL dialect, mapping kết quả và những cơ chế bảo vệ mà ORM có thể không áp dụng tự động cho truy vấn SQL gốc.

Ví dụ, một ứng dụng có quy tắc *soft delete* hoặc bộ lọc theo tenant ở lớp ORM. Không nên **mặc định** native SQL sẽ tự áp dụng mọi filter, quy tắc multi-tenancy hoặc chính sách truy vấn được ORM cấu hình cho HQL/JPQL. Hãy kiểm tra rõ hành vi provider và tự đưa điều kiện bắt buộc vào SQL khi cần.

## 8. Không bind được identifier, tên bảng hoặc ORDER BY như giá trị

Một native query thường thất bại về ngữ nghĩa nếu cố biến tên cột thành bind value:

~~~sql
-- Ý định sai: :sortColumn không tự trở thành định danh created_at.
SELECT id, username
FROM app_users
ORDER BY :sortColumn
~~~

Với một số dialect, biểu thức này có thể được xử lý như hằng số hoặc bị từ chối, thay vì sắp theo cột mong muốn. Dù có chạy được, không nên dùng kết quả đó để suy ra cơ chế bind có thể thay identifier.

Giải pháp: API nhận **sort key nghiệp vụ**, backend ánh xạ sang cột SQL cố định và chiều sắp xếp được phép.

~~~java
import java.util.Map;

private static final Map<String, String> SORT_COLUMNS = Map.of(
    "newest", "u.created_at",
    "name", "u.username",
    "status", "u.status"
);

private static final Map<String, String> SORT_DIRECTIONS = Map.of(
    "asc", "ASC",
    "desc", "DESC"
);

public List<?> findSorted(
        EntityManager em,
        long authenticatedTenantId,
        String sortKey,
        String direction) {

    String column = SORT_COLUMNS.get(sortKey);
    String order = SORT_DIRECTIONS.get(direction);
    if (column == null || order == null) {
        throw new IllegalArgumentException("Invalid sort option");
    }

    String sql = """
        SELECT u.id, u.username, u.status
        FROM app_users u
        WHERE u.tenant_id = ?
        ORDER BY
        """ + column + " " + order + ", u.id ASC";

    Query query = em.createNativeQuery(sql);
    query.setParameter(1, authenticatedTenantId);
    return query.getResultList();
}
~~~

Phép ghép `column` và `order` ở đây chỉ sử dụng **hằng số từ mapping trong mã nguồn**, không phải chuỗi do client tự định nghĩa. `u.id ASC` là khóa phụ cố định để thứ tự ổn định khi nhiều bản ghi cùng giá trị sắp xếp. Nếu `sortKey` có thể null, `Map.get(null)` của `Map.of` có thể gây `NullPointerException`; cần kiểm tra null/kiểu trước khi gọi hoặc để schema chặn sớm:

~~~java
if (sortKey == null || direction == null) {
    throw new IllegalArgumentException("Missing sort option");
}
~~~

Trong API công khai, nên dùng enum hoặc DTO đã validate thay vì truyền raw string. Khi có cột nhạy cảm, allowlist còn phải được **giới hạn theo quyền**; quoting một tên cột không chứng minh người dùng có quyền sắp theo cột đó.

## 9. Native query parameter cho LIKE và ký tự wildcard

Tìm kiếm có chứa chuỗi thường dùng `LIKE`. Có thể bind toàn bộ pattern:

~~~java
String keyword = request.getKeyword();
if (keyword == null || keyword.length() > 100) {
    throw new IllegalArgumentException("Invalid keyword");
}

Query query = em.createNativeQuery(
    """
    SELECT u.id, u.username
    FROM app_users u
    WHERE u.tenant_id = ?
      AND u.username LIKE ?
    """
);
query.setParameter(1, authenticatedTenantId);
query.setParameter(2, "%" + keyword + "%");
List<?> rows = query.getResultList();
~~~

Ở đây `keyword` được bind thành giá trị: dấu nháy đơn trong tên không làm kết thúc SQL literal. Tuy nhiên, `%` và `_` vẫn là ký tự wildcard trong pattern của toán tử `LIKE`. Parameterization **không tự biến wildcard thành ký tự thường**.

Nếu yêu cầu sản phẩm là tìm nguyên văn chuỗi con, cần escape wildcard theo **SQL dialect**, đồng thời tiếp tục bind pattern. Ví dụ với PostgreSQL, sử dụng `!` làm ký tự escape:

~~~java
public static String escapeLikeLiteral(String value) {
    return value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}

String pattern = "%" + escapeLikeLiteral(keyword) + "%";

Query query = em.createNativeQuery(
    """
    SELECT u.id, u.username
    FROM app_users u
    WHERE u.tenant_id = ?
      AND u.username LIKE ? ESCAPE '!'
    """
);
query.setParameter(1, authenticatedTenantId);
query.setParameter(2, pattern);
~~~

Hai vấn đề cần tách:

- **SQL injection:** không cho giá trị thay đổi cấu trúc truy vấn, giải quyết bằng binding.
- **Pattern semantics:** xác định người dùng có được dùng wildcard hay không, giải quyết bằng chính sách và escaping trong pattern.

Khả năng phân biệt chữ hoa/thường, collation và cú pháp `ESCAPE` có thể khác giữa các database. Ví dụ trên minh họa PostgreSQL; cần xác nhận với hệ quản trị đang dùng.

## 10. Danh sách IN: không trộn collection vào một string SQL

Một yêu cầu lọc theo nhiều trạng thái có thể nhận:

~~~json
{
  "statuses": ["active", "disabled"]
}
~~~

Không làm:

~~~java
// SAI: ghép dữ liệu người dùng thành mảnh IN (...).
String values = String.join(",", request.getStatuses());
String sql = "SELECT * FROM app_users WHERE status IN (" + values + ")";
~~~

Ngoài việc thiếu quote, hướng này cho phép các phần tử thay đổi cú pháp SQL. Một cách tương thích với positional binding là tạo **số placeholder** từ độ dài collection đã được giới hạn và bind từng phần tử:

~~~java
import java.util.Collections;
import java.util.List;

public List<?> findByStatuses(
        EntityManager em,
        long authenticatedTenantId,
        List<String> statuses) {

    if (statuses == null || statuses.isEmpty() || statuses.size() > 20) {
        throw new IllegalArgumentException("Invalid statuses");
    }
    if (!statuses.stream().allMatch(
            s -> "active".equals(s) || "disabled".equals(s))) {
        throw new IllegalArgumentException("Unsupported status");
    }

    String placeholders = String.join(
        ", ", Collections.nCopies(statuses.size(), "?")
    );
    String sql =
        "SELECT id, username, status FROM app_users " +
        "WHERE tenant_id = ? AND status IN (" + placeholders + ")";

    Query query = em.createNativeQuery(sql);
    query.setParameter(1, authenticatedTenantId);
    for (int i = 0; i < statuses.size(); i++) {
        query.setParameter(i + 2, statuses.get(i));
    }
    return query.getResultList();
}
~~~

Ở đây:

1. **Số lượng placeholders** được code sinh ra từ độ dài danh sách đã được kiểm soát.
2. **Mọi giá trị** được bind riêng, không có phần tử nào được nối vào text SQL.
3. Danh sách rỗng được xử lý trước khi tạo SQL vì `IN ()` có thể không hợp lệ hoặc mang ngữ nghĩa không được sản phẩm định nghĩa.
4. Giới hạn số phần tử giảm chi phí xử lý và tránh chạm giới hạn số tham số của database/driver.

### Hibernate setParameterList

Hibernate có cơ chế riêng để bind collection và mở rộng danh sách tham số khi dùng `IN`:

~~~java
NativeQuery<?> query = session.createNativeQuery(
    """
    SELECT u.id, u.username
    FROM app_users u
    WHERE u.tenant_id = :tenantId
      AND u.status IN (:statuses)
    """
);

query.setParameter("tenantId", authenticatedTenantId);
query.setParameterList("statuses", validatedStatuses);
List<?> rows = query.getResultList();
~~~

Phương án này dựa trên **Hibernate NativeQuery**, không phải lời bảo đảm rằng mọi implementation của `jakarta.persistence.Query` sẽ tự mở rộng collection trong native SQL. Cần kiểm tra phiên bản Hibernate, SQL được tạo, ngữ nghĩa array rỗng và giới hạn tham số trên database đích.

## 11. Điều kiện WHERE tùy chọn: cú pháp thay đổi có kiểm soát

Ví dụ một API tìm người dùng với hai bộ lọc tùy chọn `username` và `status`. Không nên nhận trực tiếp một chuỗi `whereSql` từ client; thay vào đó, chỉ thêm **đoạn SQL do code định nghĩa**, còn giá trị đi vào binding.

~~~java
public List<?> searchUsers(
        EntityManager em,
        long authenticatedTenantId,
        String username,
        String status) {

    StringBuilder sql = new StringBuilder(
        "SELECT id, username, status FROM app_users WHERE tenant_id = ?"
    );

    if (username != null) {
        if (username.length() > 100) {
            throw new IllegalArgumentException("Invalid username");
        }
        sql.append(" AND username = ?");
    }

    if (status != null) {
        if (!"active".equals(status) && !"disabled".equals(status)) {
            throw new IllegalArgumentException("Invalid status");
        }
        sql.append(" AND status = ?");
    }

    sql.append(" ORDER BY id ASC");
    Query query = em.createNativeQuery(sql.toString());

    int index = 1;
    query.setParameter(index++, authenticatedTenantId);
    if (username != null) {
        query.setParameter(index++, username);
    }
    if (status != null) {
        query.setParameter(index++, status);
    }
    return query.getResultList();
}
~~~

Chú ý:

- Mỗi `append` thêm **literal SQL cố định**, không nối `username` hoặc `status` vào chuỗi.
- Số và thứ tự placeholder khớp với số và thứ tự lệnh `setParameter`.
- Trường tùy chọn `null` ở đây có nghĩa là **không áp dụng điều kiện**; không đồng nghĩa truy vấn `IS NULL`.
- Với nhiều filter phức tạp, query builder hoặc Criteria API có thể dễ bảo trì hơn; không bắt buộc mọi native query phải được ghép thủ công.

### Vì sao raw SQL từ object filter là nguy hiểm?

Một object như `{"field":"role","operator":"=","value":"admin"}` chưa an toàn chỉ vì có thể bind `value`. **Field** và **operator** vẫn là cú pháp. Nếu API cần một DSL bộ lọc, phải ánh xạ từng lựa chọn sang tập cột/toán tử được phép và kiểm tra quyền đối với trường đó.

## 12. NULL, kiểu tham số và chuyển đổi dữ liệu

Parameter binding giữ giá trị khỏi cú pháp SQL nhưng không tự xác minh kiểu và ý nghĩa nghiệp vụ.

### SQL NULL

Trong SQL, `column = NULL` không cho kết quả như so sánh bằng một giá trị bình thường. Với lọc bản ghi chưa có `deleted_at`, nên dùng cú pháp `IS NULL`:

~~~sql
SELECT id, username
FROM app_users
WHERE tenant_id = ?
  AND deleted_at IS NULL;
~~~

Nếu người dùng thực sự được chọn "chỉ bản ghi có giá trị NULL", nên chọn một nhánh SQL cố định:

~~~java
String sql = includeOnlyWithoutReview
    ? "SELECT id FROM app_users WHERE tenant_id = ? AND reviewed_at IS NULL"
    : "SELECT id FROM app_users WHERE tenant_id = ? AND reviewed_at IS NOT NULL";

Query query = em.createNativeQuery(sql);
query.setParameter(1, authenticatedTenantId);
~~~

Hai nhánh này là SQL tĩnh do code quyết định, không lấy đoạn `IS NULL` từ request. Một số hệ quản trị có toán tử so sánh null-safe hoặc cấu trúc `COALESCE` phù hợp; phải xác định ngữ nghĩa trước khi dùng.

### Binding kiểu dữ liệu

- **String:** xác thực độ dài, format và tính bắt buộc; không tự thêm nháy đơn.
- **ID:** chọn kiểu `Long`, UUID hoặc chuỗi có định dạng ràng buộc tùy schema; không dùng trực tiếp ID chưa kiểm quyền.
- **Ngày giờ:** parse và chuẩn hóa theo hợp đồng (timezone, precision), bind giá trị theo kiểu được provider/dialect hỗ trợ.
- **Enum:** xác thực tập giá trị; xác nhận kiểu dữ liệu lưu thực tế (text hoặc numeric code) trong native SQL.
- **Decimal:** với tiền, dùng kiểu chính xác như `BigDecimal` hoặc integer đơn vị nhỏ nhất khi nghiệp vụ yêu cầu; không ghép số vào SQL từ raw form.
- **Null typed parameters:** một số native SQL/driver cần thông tin kiểu rõ ràng để bind `null` đúng; dùng API cung cấp type khi cần, hoặc tạo nhánh điều kiện cố định như ví dụ trên.

Các chi tiết về `setParameter`, kiểu JDBC, `@Enumerated` hay type inference khác nhau giữa truy vấn entity và native SQL. Không giả định mọi chuyển đổi kiểu do ORM thực hiện trong JPQL sẽ được áp dụng y hệt cho native SQL.

## 13. Result mapping: truy vấn an toàn nhưng kết quả vẫn cần xử lý đúng

Nếu gọi:

~~~java
Query query = em.createNativeQuery(
    "SELECT id, username FROM app_users WHERE tenant_id = ?"
);
query.setParameter(1, authenticatedTenantId);
List<?> rows = query.getResultList();
~~~

Kết quả mặc định thường là những đối tượng scalar hoặc các hàng `Object[]`, tùy số cột và provider. Không nên ép kiểu trực tiếp thành `List<UserEntity>` nếu chưa cấu hình entity/result mapping.

Nếu muốn ORM dựng entity:

~~~java
Query query = em.createNativeQuery(
    "SELECT u.* FROM app_users u WHERE u.tenant_id = ?",
    UserEntity.class
);
query.setParameter(1, authenticatedTenantId);
List<?> users = query.getResultList();
~~~

Nếu projection phức tạp, có thể sử dụng `@SqlResultSetMapping`, DTO projection hoặc transformer/API tương ứng mà thư viện hỗ trợ. Cần xác định rõ:

1. Các cột truy vấn trả về và tên alias có khớp mapping không?
2. Khóa chính và các cột cần thiết để ánh xạ entity có được chọn đủ không?
3. Có nhận kiểu số/boolean/timestamp khác nhau giữa các dialect không?
4. Có vô tình trả thêm cột nhạy cảm qua `SELECT *` hoặc mapping không?
5. Đối tượng đã trả về có chịu cơ chế lazy-loading và kiểm soát serialize như mong đợi không?

**Binding bảo vệ cú pháp SQL, không kiểm soát dữ liệu nào được trả về hoặc cách response serialization làm lộ dữ liệu.**

## 14. @NamedNativeQuery khác named bind parameter

Một truy vấn SQL gốc có thể được khai báo trước bằng annotation hoặc metadata. Ví dụ minh họa:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.NamedNativeQuery;
import jakarta.persistence.Table;

@Entity
@Table(name = "app_users")
@NamedNativeQuery(
    name = "UserEntity.findByTenant",
    query = """
        SELECT u.*
        FROM app_users u
        WHERE u.tenant_id = ?
        """,
    resultClass = UserEntity.class
)
public class UserEntity {
    // Các trường @Id, @Column và accessor theo entity mapping.
}
~~~

Khi gọi:

~~~java
Query query = em.createNamedQuery("UserEntity.findByTenant");
query.setParameter(1, authenticatedTenantId);
List<?> users = query.getResultList();
~~~

Tên `UserEntity.findByTenant` dùng để **định danh câu truy vấn đã được khai báo**, không phải tham số giá trị. Trong chính câu SQL ví dụ, dấu `?` vẫn là positional placeholder. Nếu chuyển sang named placeholder trong Hibernate, cần tuân theo quy tắc của provider.

Lợi ích của named native query có thể là tập trung SQL để tái sử dụng, nhưng nó không tự bảo đảm truy vấn có đủ điều kiện phân quyền hoặc được parameterize đúng. Khi review, phải xem **nội dung SQL và cách bind**, không chỉ tên query.

## 15. Native SQL và các cơ chế tự động của ORM

Một số dự án cấu hình sẵn các hành vi ở entity layer: tenant filter, soft-delete restriction, audit, caching, validation hoặc quyền truy cập. Truy vấn native làm việc gần SQL gốc hơn, vì vậy không nên mặc định mọi quy tắc ấy sẽ tự có hiệu lực theo cách giống hệt JPQL/HQL.

Ví dụ:

~~~sql
-- Truy vấn cần thể hiện rõ phạm vi tenant và soft-delete theo hợp đồng.
SELECT u.id, u.username
FROM app_users u
WHERE u.tenant_id = ?
  AND u.deleted_at IS NULL;
~~~

Những yêu cầu cần xác nhận trong thiết kế và test:

- Tenant ID được lấy từ **server-side authentication context**, không phải request body.
- Các điều kiện về quyền, owner, trạng thái xóa mềm và hàng còn hiệu lực có nằm trong truy vấn/hệ thống quyền như dự kiến không?
- Nếu dùng database row-level security, chính sách và session/connection context có được thiết lập đúng không?
- Query native có bỏ qua một cơ chế entity-specific nào được framework tự áp dụng ở đường JPQL/HQL không?
- Nếu truy vấn UPDATE/DELETE, transaction, audit và persistence context có được xử lý đúng không?

Đối với truy vấn native ghi dữ liệu, việc database đã thay đổi không nhất thiết có nghĩa entity đang được quản lý trong persistence context đã được refresh. Có thể cần flush/clear/refresh tùy tình huống và provider. Đây là vấn đề nhất quán dữ liệu, tách biệt với injection.

## 16. INSERT, UPDATE, DELETE và stored procedure

Không chỉ câu `SELECT` mới cần bind parameters. Các câu lệnh native thay đổi dữ liệu cũng phải truyền giá trị riêng:

~~~java
Query query = em.createNativeQuery(
    """
    UPDATE app_users
    SET display_name = ?
    WHERE id = ? AND tenant_id = ?
    """
);
query.setParameter(1, validatedDisplayName);
query.setParameter(2, validatedUserId);
query.setParameter(3, authenticatedTenantId);

int updated = query.executeUpdate();
~~~

`executeUpdate()` thường được gọi trong transaction thích hợp; ý nghĩa số hàng thay đổi cần được kiểm tra theo nghiệp vụ. Truy vấn an toàn trước injection vẫn có thể ghi nhầm dữ liệu nếu thiếu `WHERE` hoặc thiếu kiểm soát quyền.

### Stored procedure: binding ở ngoài chưa đảm bảo SQL bên trong an toàn

Một native query có thể gọi stored procedure và truyền giá trị bằng parameter binding. Tuy nhiên, nếu stored procedure bên trong lại tạo **dynamic SQL bằng phép nối chuỗi không an toàn**, nguy cơ SQL injection vẫn tồn tại.

Vì vậy:

1. Dùng API gọi procedure hỗ trợ binding, kiểm tra kiểu và quyền thực thi.
2. Review code của procedure nếu nó tạo SQL động.
3. Trong procedure, ưu tiên cơ chế tham số hóa dynamic SQL mà dialect hỗ trợ; tên bảng/cột phải qua allowlist.
4. Không coi việc procedure nằm trong database là bằng chứng đầu vào đã đáng tin cậy.

## 17. Second-order SQL injection trong background job và cấu hình lưu trữ

Giả sử một API lưu tiêu đề báo cáo an toàn bằng native query:

~~~java
Query insert = em.createNativeQuery(
    """
    INSERT INTO saved_reports (tenant_id, title)
    VALUES (?, ?)
    """
);
insert.setParameter(1, authenticatedTenantId);
insert.setParameter(2, request.getTitle());
insert.executeUpdate();
~~~

Sau đó, job đọc `title` từ database và tìm báo cáo theo tiêu đề. Nếu job nối giá trị vào SQL, dữ liệu đã lưu có thể tạo **second-order injection**:

~~~java
// SAI: title có thể do người dùng nhập từ lần ghi trước.
String sql =
    "SELECT id FROM saved_reports WHERE title = '" + storedTitle + "'";
em.createNativeQuery(sql).getResultList();
~~~

Giải pháp tiếp tục dùng binding ở **lần tiêu thụ tiếp theo**:

~~~java
Query query = em.createNativeQuery(
    """
    SELECT id FROM saved_reports
    WHERE tenant_id = ? AND title = ?
    """
);
query.setParameter(1, authenticatedJobTenantId);
query.setParameter(2, storedTitle);
List<?> rows = query.getResultList();
~~~

Cùng nguyên tắc áp dụng cho cấu hình `sortBy` được lưu trong database: khi job đọc lại, nó vẫn phải qua **allowlist SQL identifier** chứ không được nối thẳng thành `ORDER BY`.

## 18. Canonicalization và alternate encoding không thay được binding

Một tên từ query URL như `O%27Neil` có thể được URL parser giải mã thành `O'Neil`. JSON body có thể chứa `"\u0027"` để biểu diễn cùng ký tự nháy đơn sau JSON parse. Nếu ứng dụng tự kiểm tra chuỗi raw, rồi decode thêm lần nữa và nối vào SQL, các tầng có thể hiểu dữ liệu khác nhau.

Luồng đúng:

1. Parse/giải mã theo **giao thức được công bố**, chỉ ở lớp chịu trách nhiệm.
2. Validate giá trị cuối sẽ dùng theo schema: kiểu, độ dài, enum, số phần tử, quan hệ nghiệp vụ.
3. Dựng SQL từ cấu trúc do ứng dụng quyết định, không tự thay dữ liệu vào cú pháp.
4. Bind giá trị bằng API của ORM/driver.
5. Kiểm tra tenant/quyền và giới hạn tài nguyên khi thực thi.

Không cần chặn một tên hợp lệ chỉ vì nó có nháy đơn nếu nó được bind đúng. Tương tự, lọc từ khóa như `SELECT`, `OR` hay `--` không phải lớp bảo vệ cốt lõi, vì nội dung người dùng có thể hợp lệ và có nhiều cách biểu diễn khác nhau.

## 19. Những sai lầm thường gặp với native query parameter

| Sai lầm | Tại sao sai | Cách xử lý |
|---|---|---|
| Ghép `request.getName()` vào SQL rồi gọi `createNativeQuery` | ORM nhận SQL đã bị dữ liệu chi phối cú pháp | Dùng placeholder và `setParameter` |
| Bind tenant nhưng nối các field khác | Chỉ một phần truy vấn được bảo vệ | Rà soát toàn bộ nơi tạo SQL text |
| Cho client quyết định `ORDER BY` trực tiếp | Identifier/keyword không phải bind value | Allowlist sort key, direction |
| Dùng `ORDER BY ?` với tên cột | Placeholder là giá trị, không phải identifier | Query builder hoặc hằng số SQL được chọn |
| Nối string làm danh sách `IN` | Giá trị bị chuyển thành cú pháp, khó quote đúng | Mở rộng placeholders rồi bind, hoặc API `setParameterList` |
| Giả định mọi JPA provider hỗ trợ `:name` trong native SQL | Named native binding phụ thuộc provider | Dùng positional binding cho tính di động |
| Bỏ qua kiểu `NULL` | So sánh SQL NULL khác giá trị thông thường | Dùng nhánh `IS NULL`/API null-safe phù hợp |
| Chọn `SELECT *` rồi trả nguyên entity | Có thể lộ cột hoặc mapping không đúng | Chọn trường/projection theo quyền và hợp đồng |
| Tin rằng native query luôn áp dụng filter của entity | Native SQL có thể bỏ qua quy tắc ORM-level | Kiểm tra SQL, tenant, soft delete và quyền |
| Log toàn bộ tham số bind | Lộ dữ liệu cá nhân hoặc bí mật | Structured logging giới hạn, redaction |
| Cho procedure tự ghép SQL động | Binding ở ngoài không sửa được cú pháp bên trong | Tham số hóa trong procedure |
| Tin dữ liệu đọc từ DB là an toàn để nối SQL | Có thể tạo second-order injection | Bind/allowlist ở mỗi lần sử dụng |

### Debugging không đồng nghĩa với bằng chứng có injection

Một số công cụ log hiển thị SQL đã có giá trị thay thế nhằm phục vụ chẩn đoán. Chuỗi log đó **không đủ để kết luận** ứng dụng đã nối SQL không an toàn hay driver đã bind đúng. Cần kiểm tra API được gọi, SQL template và tham số thực sự được gửi, kết hợp test trên database.

Khi điều tra lỗi native query, ưu tiên ghi nhận mẫu câu lệnh, số lượng/kiểu tham số, correlation ID và mã lỗi đã xử lý; không log raw token, mật khẩu hoặc dữ liệu nhạy cảm.

## 20. Thiết kế kiểm thử cho native query parameter

Các ca kiểm thử cần kiểm tra **cả dữ liệu bind, cấu trúc SQL, kết quả và quyền**:

| Ca kiểm thử | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Chuỗi có nháy đơn | Tên `O'Neil` | Truy vấn chạy và so khớp nguyên văn |
| Chuỗi giống cú pháp SQL | `x' OR '1'='1` làm giá trị tìm kiếm | Không thay đổi logic `WHERE`; chỉ tìm chính chuỗi đó |
| Sai tên/số tham số | Quên bind một placeholder | Provider/driver báo lỗi binding thay vì dùng input tùy ý |
| Lặp tham số | Cùng giá trị dùng ở hai vị trí | Kết quả đúng quy tắc provider; không tự nội suy |
| Tenant khác | Một ID hợp lệ thuộc tenant khác | Không trả về tài nguyên ngoài quyền |
| Kiểu sai | String thay cho số, object thay cho scalar | Bị validation từ chối trước truy vấn |
| Tên cột từ client | `sortBy` ngoài allowlist | Từ chối; không xuất hiện trong SQL text |
| Ký tự wildcard | `%`, `_` trong keyword | Kết quả theo chính sách literal hoặc pattern |
| Danh sách IN rỗng | `statuses=[]` | Xử lý theo hợp đồng, không tự tạo `IN ()` tùy tiện |
| Danh sách IN dài | 1.000 trạng thái | Bị giới hạn, không làm vượt hạn mức tham số |
| NULL | Filter `null` | Dùng ngữ nghĩa `IS NULL` hoặc bỏ filter có chủ đích |
| Native entity mapping | Query thiếu cột định danh | Có test xác nhận mapping bị từ chối/sửa SQL |
| Soft delete | Bản ghi `deleted_at` khác null | Không trả bản ghi đã xóa nếu policy yêu cầu |
| SQL dialect | Truy vấn dùng hàm/cú pháp riêng | Test với chính dialect dùng production |
| Dữ liệu được lưu lại | Job đọc `title` chứa ký tự đặc biệt | Job vẫn bind ở lần truy vấn mới |
| Stored procedure | Procedure nhận chuỗi | SQL động bên trong cũng giữ binding/allowlist |
| Quyền UPDATE | Cập nhật ID của người khác | Không thay đổi bản ghi ngoài phạm vi được phép |

### Ví dụ kiểm thử tích hợp bằng JUnit và EntityManager

Ví dụ minh họa cách xây test đối với cùng hàm repository. Mã giả định có một database thử nghiệm và dữ liệu fixture được chuẩn bị riêng; không chạy với database sản xuất.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;
import java.util.List;

class NativeUserQueryTest {
    private UserSearchRepository repository; // Được inject từ test setup.

    @Test
    void apostropheIsBoundAsData() {
        // Fixture: tenant 42 có user username = "O'Neil".
        List<UserEntity> users = repository.findByName(42L, "O'Neil");
        assertEquals(1, users.size());
        assertEquals("O'Neil", users.get(0).getUsername());
    }

    @Test
    void sqlLookingTextDoesNotExpandResults() {
        // Fixture không có username bằng nguyên chuỗi này.
        List<UserEntity> users =
            repository.findByName(42L, "x' OR '1'='1");
        assertTrue(users.isEmpty());
    }

    @Test
    void tenantBoundaryIsPreserved() {
        // Fixture: username "alice" chỉ tồn tại ở tenant 99.
        List<UserEntity> users = repository.findByName(42L, "alice");
        assertTrue(users.isEmpty());
    }
}
~~~

Đây là **mẫu test có giả định fixture**: muốn chạy được cần có cấu hình JUnit, provider, datasource, transaction và cách khởi tạo repository của dự án. Kiểm thử quyền toàn hệ thống còn phải xác nhận tenant ID không thể do caller tự chọn, mà lấy từ ngữ cảnh xác thực.

### Kiểm thử SQL text và bind values

Với query builder động, có thể kiểm tra các thuộc tính:

1. SQL template chứa các placeholder thay vì giá trị do client nhập.
2. Những fragment `WHERE`, `ORDER BY`, `JOIN` chỉ xuất phát từ các nhánh cố định hoặc allowlist.
3. Số placeholder khớp số tham số đã bind; thứ tự positional parameters nhất quán.
4. Query chạy được và cho kết quả đúng trên database thử nghiệm có cùng dialect hoặc gần với production nhất.
5. Kết quả chỉ chứa những bản ghi và cột mà người dùng được phép xem.

Hệ quản trị, driver và Hibernate có thể thay đổi cách sinh SQL hoặc tối ưu truy vấn. Đừng viết test phụ thuộc hoàn toàn vào string SQL nội bộ của provider nếu không cần; tập trung vào hợp đồng binding, kết quả và quyền, đồng thời có test cấu trúc cho những fragment do ứng dụng tự tạo.

## 21. Quy trình review một native query

1. **Xác định loại truy vấn:** JPQL/HQL, native SQL hay stored procedure? API thực thi là gì?
2. **Tìm source không tin cậy:** form, JSON, URL, file, queue, dữ liệu đọc từ database hoặc kết quả AI.
3. **Đánh dấu vị trí có thể là cú pháp:** tên bảng/cột, identifier, `WHERE` fragment, `ORDER BY`, tên hàm hoặc clause động.
4. **Kiểm tra giá trị được bind:** tìm `setParameter`, `@Param` hoặc API binding thật, không chỉ một chuỗi chứa placeholder.
5. **Kiểm tra provider/dialect:** named params trong native SQL có được hỗ trợ không; collection, null, UUID và pagination được xử lý ra sao?
6. **Xem schema và quyền:** kiểu, enum, giới hạn, tenant, soft delete, owner và các yêu cầu authorization có được thực thi không?
7. **Xem result mapping:** entity mapping, projection, cột nhạy cảm và dữ liệu serialize có phù hợp không?
8. **Kiểm tra luồng đọc lại:** config đã lưu, job định kỳ, procedure và các SQL được dựng từ dữ liệu database.
9. **Thử dữ liệu đại diện:** chuỗi có nháy đơn, wildcard, kiểu sai, filter rỗng, đầu vào encode và ID thuộc tenant khác.
10. **Giới hạn tác động:** timeout, số phần tử IN, pagination, quyền của tài khoản DB và thông tin được ghi log.

Những tiêu chí này có thể đưa vào code review checklist, static analysis và test suite của repository.

## 22. Bài tập tình huống: API tìm giao dịch nhiều tenant

Một dịch vụ đặt chỗ có bảng `reservations` với các cột `id`, `tenant_id`, `guest_name`, `status`, `created_at` và `internal_note`. API nhận:

~~~json
{
  "filter": {
    "guestName": "O'Neil",
    "statuses": ["confirmed", "cancelled"]
  },
  "sort": {
    "field": "newest",
    "direction": "desc"
  }
}
~~~

Yêu cầu: chỉ tìm đặt chỗ thuộc tenant hiện tại, không lộ `internal_note`, hỗ trợ sort theo `created_at` hoặc `guest_name`, và giới hạn tối đa 20 trạng thái trong yêu cầu.

Hãy thiết kế lời giải:

1. **Validation:** kiểm tra `filter` và `sort` là object, `guestName` là string có giới hạn, `statuses` là list enum hữu hạn; loại bỏ unknown fields ở mọi cấp.
2. **Query:** dùng native SQL có placeholder cho `tenant_id`, `guest_name` và từng status; hoặc dùng API Hibernate có `setParameterList` nếu stack hỗ trợ.
3. **ORDER BY:** mapping `newest → r.created_at`, `guest → r.guest_name`; `asc/desc` thành từ khóa cố định, thêm `r.id` làm tie-breaker.
4. **Projection:** chỉ chọn `id`, `guest_name`, `status`, `created_at`; không dùng `SELECT r.*` nếu API không cần `internal_note`.
5. **Authorization:** tenant ID lấy từ phiên đã xác thực. Một request có thêm `tenantId` không được tự mở rộng phạm vi.
6. **Kiểm thử:** tên có dấu nháy, danh sách trạng thái rỗng/quá dài, chiều sort không hợp lệ, tên cột nhạy cảm, tenant khác và job chạy lại bộ lọc đã lưu.

Hãy viết hai phiên bản truy vấn: một phiên bản **portable positional binding** qua `EntityManager` và một phiên bản **Hibernate native named binding**. Sau đó so sánh đường đi của giá trị và mức độ phụ thuộc provider, không chỉ so sánh độ ngắn của code.

## 23. Câu hỏi tự kiểm tra

1. Vì sao dùng ORM nhưng gọi `createNativeQuery` vẫn có thể gây SQL injection?
2. HQL/JPQL và native SQL khác nhau ra sao về tên entity/thuộc tính so với tên bảng/cột?
3. Trong `EntityManager.createNativeQuery`, làm sao bind hai giá trị ở hai dấu `?`?
4. Tại sao cú pháp `:name` trong Hibernate native SQL không được mặc định là portable cho mọi JPA provider?
5. `@NamedNativeQuery` có đồng nghĩa với truy vấn dùng named parameters không?
6. Tại sao có bind `tenant_id` nhưng nối `username` vào SQL vẫn nguy hiểm?
7. Vì sao `ORDER BY :column` không phải cách chọn tên cột?
8. Khi dùng `IN`, có thể đưa cả một chuỗi `"'active','disabled'"` vào một tham số để tự động thành danh sách không?
9. Khi một tham số là SQL NULL, vì sao `column = ?` có thể không cho kết quả mong muốn?
10. Tham số được bind có tự escape wildcard `LIKE` thành ký tự thường không?
11. Result mapping sai hoặc `SELECT *` có thể gây những rủi ro nào dù truy vấn đã parameterized?
12. Tại sao native SQL cần xác minh tenant filter, soft delete và row-level authorization riêng?
13. Binding tham số ở câu lệnh gọi stored procedure có bảo đảm dynamic SQL bên trong procedure an toàn không?
14. Tại sao dữ liệu lấy từ database vẫn phải được bind ở truy vấn native tiếp theo?
15. Những ca kiểm thử nào chứng minh một native query vừa tránh injection vừa trả đúng dữ liệu được cấp quyền?

## Kết luận

**Native query parameter** là cách giữ giá trị không tin cậy ở vai trò **dữ liệu** khi ứng dụng sử dụng SQL gốc thông qua ORM. Với Jakarta Persistence, positional binding là điểm xuất phát tốt cho tính di động; với Hibernate và Spring Data JPA, named binding có thể làm truy vấn dễ đọc hơn nhưng phải tuân theo API/provider cụ thể. Các phần **cấu trúc SQL** như tên cột, `ORDER BY`, `JOIN` và biểu thức động phải do mã nguồn đáng tin cậy chọn qua allowlist hoặc query builder. Sau binding, ứng dụng vẫn cần validation, authorization, result mapping, giới hạn tài nguyên và kiểm thử cả các đường lưu rồi dùng lại. Một truy vấn chỉ an toàn khi **mọi giá trị được bind đúng, mọi cấu trúc được kiểm soát và phạm vi dữ liệu được cấp quyền**.
