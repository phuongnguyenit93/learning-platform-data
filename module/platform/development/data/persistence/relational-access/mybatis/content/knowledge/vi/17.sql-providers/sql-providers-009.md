# So sánh provider với XML SQL động và annotation trực tiếp

MyBatis cho phép mô tả SQL bằng XML, đặt SQL trực tiếp trong annotation hoặc dùng phương thức Provider để sinh SQL. Ba cách này chủ yếu khác nhau ở nơi đặt truy vấn và cách diễn đạt các nhánh tạo SQL. Chúng vẫn dựa trên các hợp đồng chung của MyBatis: tên tham số, binding, result mapping, statement, giao dịch và cách thực thi JDBC.

Không có lựa chọn tốt nhất cho mọi Mapper. Một truy vấn ngắn có thể dễ đọc nhất với `@Select`; một truy vấn báo cáo dài có thể phù hợp với XML; một nhóm truy vấn cần logic Java chung có thể phù hợp với Provider. Cần so sánh dựa trên truy vấn và quy trình bảo trì thực tế, không chỉ dựa trên việc muốn bỏ XML hay muốn viết mọi thứ bằng Java.

## 1. Ba cách đặt SQL khác nhau ở đâu?

| Cách khai báo | SQL nằm ở đâu? | Nhánh tạo SQL thường được biểu đạt bằng gì? |
|---|---|---|
| Annotation trực tiếp | Chuỗi của `@Select`, `@Insert`, `@Update`, `@Delete` | SQL cố định hoặc thẻ động trong `<script>` |
| XML SQL động | File mapper XML | `<if>`, `<choose>`, `<where>`, `<set>`, `<foreach>` và biểu thức OGNL |
| SQL Provider | Phương thức Java được `@SelectProvider`, `@InsertProvider`... tham chiếu | Điều kiện Java, helper, builder hoặc một cơ chế tạo SQL phù hợp |

Hai phân biệt cần giữ:

- **Annotation trực tiếp không chỉ dành cho SQL tĩnh.** Có thể dùng `<script>` để viết các thẻ SQL động trong annotation.
- **Provider không bắt buộc dùng SQL builder.** Một phương thức trả `String` đã có thể cung cấp SQL; builder chỉ là công cụ hỗ trợ tổ chức chuỗi.

Các thẻ động và cách dùng `<script>` được mô tả trong [tài liệu Dynamic SQL của MyBatis](https://mybatis.org/mybatis-3/dynamic-sql.html). Cơ chế Provider được mô tả trong [tài liệu Java API](https://mybatis.org/mybatis-3/java-api.html#mapper-annotations).

## 2. Đặt cùng một bài toán để so sánh công bằng

Giả sử bảng `app_user` có `id`, `tenant_id`, `email`, `status`. Ca sử dụng tìm các định danh người dùng theo hợp đồng:

1. Luôn giới hạn trong một tenant.
2. Nếu `status` khác null, lọc chính xác theo trạng thái.
3. Nếu `email` khác null, lọc chính xác theo email.
4. Trả kết quả tăng dần theo `id`.

Đối tượng tham số dùng chung:

```java
package com.example.users;

public final class UserSearch {
    private final Long tenantId;
    private final String status;
    private final String email;

    public UserSearch(Long tenantId, String status, String email) {
        if (tenantId == null || tenantId <= 0) {
            throw new IllegalArgumentException("Tenant không hợp lệ");
        }
        this.tenantId = tenantId;
        this.status = status;
        this.email = email;
    }

    public Long getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public String getEmail() { return email; }
}
```

Tầng ứng dụng yêu cầu `query` khác null trước khi gọi Mapper. Trong ví dụ, chuỗi rỗng là một giá trị lọc, còn null là không yêu cầu lọc. Nếu sản phẩm muốn coi chuỗi rỗng như không lọc, hãy chuẩn hóa đầu vào theo một chính sách chung trước khi chọn cách khai báo SQL.

Dùng `List<Long>` để tập trung vào việc sinh SQL. Khi trả về DTO phức tạp, cần đánh giá thêm result mapping ở phần sau.

Ba cách triển khai tiếp theo là **các phương án thay thế** cho cùng phương thức `searchIds`, không phải ba định nghĩa cần đăng ký đồng thời cho một statement ID.

## 3. Annotation trực tiếp: ngắn khi SQL còn nhỏ

Với truy vấn cố định chỉ theo tenant, annotation rất gọn:

```java
@Select({
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{tenantId}",
    "ORDER BY id"
})
List<Long> findIdsByTenant(@Param("tenantId") Long tenantId);
```

SQL nằm ngay cạnh chữ ký Java. Người đọc nhìn thấy nhanh dữ liệu đầu vào, dữ liệu trả về và điều kiện truy vấn.

Để đáp ứng hai bộ lọc tùy chọn, có thể dùng `<script>` ngay trong `@Select`:

```java
package com.example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select({
        "<script>",
        "SELECT id FROM app_user",
        "<where>",
        "  tenant_id = #{query.tenantId}",
        "  <if test='query.status != null'>",
        "    AND status = #{query.status}",
        "  </if>",
        "  <if test='query.email != null'>",
        "    AND email = #{query.email}",
        "  </if>",
        "</where>",
        "ORDER BY id",
        "</script>"
    })
    List<Long> searchIds(@Param("query") UserSearch query);
}
```

Ưu điểm của phương án này là không cần một file SQL riêng cho truy vấn nhỏ. Nhưng khi thêm nhiều nhánh, chuỗi Java chứa thẻ XML, dấu nháy và các fragment SQL sẽ trở nên khó quét mắt. Với `<script>`, còn phải tuân thủ cách biểu diễn ký tự đặc biệt của XML trong phần nội dung tương ứng.

Java text block có thể giảm phần dấu nháy khi phiên bản Java của dự án hỗ trợ. Nó không làm mất nhu cầu kiểm tra biểu thức SQL động hoặc tên placeholder; chúng vẫn là nội dung cần được MyBatis phân tích khi chạy.

Annotation trực tiếp phù hợp khi việc đặt SQL cạnh phương thức thực sự giúp đọc hiểu. Không nên lấy việc “ít file” làm mục tiêu nếu một annotation đã dài đến mức che khuất hợp đồng Mapper.

## 4. XML SQL động: giữ truy vấn và nhánh điều kiện trong tài nguyên riêng

Mapper chỉ khai báo chữ ký và tên tham số:

```java
package com.example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    List<Long> searchIds(@Param("query") UserSearch query);
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.users.UserMapper">
    <select id="searchIds" resultType="java.lang.Long">
        SELECT id
        FROM app_user
        <where>
            tenant_id = #{query.tenantId}
            <if test="query.status != null">
                AND status = #{query.status}
            </if>
            <if test="query.email != null">
                AND email = #{query.email}
            </if>
        </where>
        ORDER BY id
    </select>
</mapper>
```

Điều kiện giống bản annotation, nhưng không nằm bên trong chuỗi Java. Với truy vấn dài, nhiều join, biểu thức tổng hợp hoặc nhiều nhánh `<choose>`, cấu trúc này thường giúp người kiểm tra SQL tập trung vào truy vấn hơn.

XML cũng có các công cụ tái sử dụng như `<sql>` và `<include>`, cùng hệ thống result map phù hợp cho cấu trúc kết quả nhiều tầng. Đổi lại, cần giữ namespace, statement ID, vị trí resource và cấu hình tải XML nhất quán với Mapper.

XML không tự kiểm tra mọi tên thuộc tính theo kiểu Java. Gõ sai `query.stauts` vẫn là lỗi cần được phát hiện qua công cụ hỗ trợ hoặc kiểm chứng mapping. Chỉ đổi định dạng từ chuỗi annotation sang file XML không loại bỏ bước kiểm thử.

## 5. Provider: diễn đạt quyết định tạo SQL bằng Java

Mapper:

```java
package com.example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface UserMapper {
    @SelectProvider(type = UserSqlProvider.class, method = "searchIds")
    List<Long> searchIds(@Param("query") UserSearch query);
}
```

Provider dùng `org.apache.ibatis.jdbc.SQL`:

```java
package com.example.users;

import java.util.Objects;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.jdbc.SQL;

public final class UserSqlProvider {
    private UserSqlProvider() {}

    public static String searchIds(@Param("query") UserSearch query) {
        Objects.requireNonNull(query, "Thiếu điều kiện tìm kiếm");

        SQL sql = new SQL()
                .SELECT("id")
                .FROM("app_user")
                .WHERE("tenant_id = #{query.tenantId}");

        if (query.getStatus() != null) {
            sql.WHERE("status = #{query.status}");
        }
        if (query.getEmail() != null) {
            sql.WHERE("email = #{query.email}");
        }
        sql.ORDER_BY("id");
        return sql.toString();
    }
}
```

Logic kiểm tra null dùng lời gọi getter Java thông thường. IDE và trình biên dịch có thể hỗ trợ khi đổi `getStatus()` thành một API khác. Phần SQL như tên cột `status` hoặc đường dẫn `#{query.status}` vẫn là chuỗi, không được Java compiler đối chiếu đầy đủ với schema và DTO.

Provider phù hợp khi việc tạo SQL cần helper Java, metadata có kiểm soát, `ProviderContext` hoặc sự tái sử dụng giữa một số truy vấn có hợp đồng tương đồng. Không nên biến Provider thành một lớp tự gọi database, commit giao dịch hoặc thực hiện thêm nhiều tác dụng phụ chỉ để quyết định chuỗi SQL.

Lớp `SQL` giúp ghép các phần truy vấn, không tự bind giá trị và không tự bảo đảm tính hợp lệ nghiệp vụ. Xem [tài liệu SQL Builder](https://mybatis.org/mybatis-3/statement-builders.html).

Mỗi lần gọi nên tạo builder cục bộ. Không dùng một builder mutable chung cho mọi lời gọi hoặc nhiều thread.

## 6. Kết quả SQL nên tương đương dù nguồn khai báo khác nhau

Với đầu vào:

```java
UserSearch query = new UserSearch(10L, "ACTIVE", "an@example.test");
```

Cả ba phương án phải tạo câu lệnh có ý nghĩa:

```sql
SELECT id
FROM app_user
WHERE tenant_id = ?
  AND status = ?
  AND email = ?
ORDER BY id;
```

Khoảng trắng, dấu ngoặc hoặc định dạng có thể khác. Điều cần so sánh là tập điều kiện, thứ tự/tên binding phù hợp và kết quả truy vấn, không chỉ việc hai chuỗi trùng từng ký tự.

Nếu `status` và `email` đều null, cả ba vẫn phải giữ:

```sql
WHERE tenant_id = ?
```

Không được vì một phương án thiếu trường mà truy vấn vô tình mở rộng sang tenant khác. Định dạng khai báo không thay thế hợp đồng phạm vi dữ liệu.

Cả ba cách đều nên dùng `#{...}` để bind giá trị. Provider nối chuỗi trực tiếp với email không trở nên đúng chỉ vì code nằm trong Java; XML hoặc annotation dùng `${...}` với dữ liệu không được kiểm soát cũng không tự an toàn.

## 7. Bảng đánh giá theo nhu cầu bảo trì

| Tiêu chí | Annotation trực tiếp | XML SQL động | Provider |
|---|---|---|---|
| Truy vấn tĩnh ngắn | Rất gọn, nằm cạnh phương thức | Có thêm tài nguyên riêng | Thêm một lớp có thể chưa cần thiết |
| Nhiều nhánh điều kiện | Làm được qua `<script>`, nhưng dễ dài | Cấu trúc thẻ dễ quan sát | Điều kiện Java, cần tổ chức helper rõ |
| SQL báo cáo dài | Chuỗi annotation dễ che chữ ký | Thường thuận tiện để đọc toàn truy vấn | Có thể bị chia nhỏ qua nhiều fragment |
| Logic tạo SQL dùng API Java | Chuỗi trực tiếp có giới hạn | Biểu thức động và fragment XML | Thuận lợi khi logic Java mang lại giá trị |
| Tái sử dụng fragment | Hạn chế ở cách tổ chức chuỗi/helper phù hợp | `<sql>` và `<include>` | Helper/method/builder Java |
| Mapping kết quả nhiều tầng | Có annotation hoặc tham chiếu result map | Cấu trúc result map rõ và nhiều khả năng biểu đạt | Không tự giải quyết mapping; dùng công cụ MyBatis tương ứng |
| Refactor getter trong nhánh | Biểu thức là chuỗi | Biểu thức là chuỗi | Lời gọi getter Java được compiler hỗ trợ |
| Refactor tên cột/placeholder | Vẫn cần kiểm chứng | Vẫn cần kiểm chứng | Vẫn cần kiểm chứng nếu viết SQL bằng chuỗi |
| Tài nguyên khi đóng gói | Class chứa annotation | Phải đóng gói/nạp XML đúng | Class chứa Mapper và Provider |
| Dễ review SQL độc lập | Tốt khi truy vấn ngắn | Tốt khi truy vấn dài, tập trung | Tùy mức phân tán logic sinh SQL |

Bảng này là tiêu chí lựa chọn, không phải bảng xếp hạng tuyệt đối. Một nhóm quen XML và một nhóm có nhiều helper Provider sẽ có chi phí bảo trì khác nhau cho cùng truy vấn.

## 8. Provider không đồng nghĩa với MyBatis Dynamic SQL

Có ba tên dễ bị gộp chung:

| Tên | Nội dung |
|---|---|
| SQL Provider của MyBatis | Cơ chế gọi phương thức để nhận SQL |
| `org.apache.ibatis.jdbc.SQL` | Builder chuỗi SQL trong MyBatis core |
| MyBatis Dynamic SQL | Thư viện riêng có DSL, mô hình bảng/cột và cơ chế tạo statement/tham số |

Provider trong bài dùng builder core và placeholder dạng chuỗi. Không nên gọi nó là một giải pháp kiểm tra kiểu hoàn chỉnh cho tên cột hoặc thuộc tính.

MyBatis Dynamic SQL là một thư viện riêng, có thể tích hợp với MyBatis và cung cấp cách mô hình hóa truy vấn khác. Nếu muốn dùng DSL cùng mô hình bảng/cột, cần đánh giá thư viện đó theo phạm vi riêng; không mặc định mọi dự án dùng `@SelectProvider` đã sử dụng nó. Xem [giới thiệu MyBatis Dynamic SQL](https://mybatis.org/mybatis-dynamic-sql/docs/introduction.html).

Phân biệt này giúp tránh chọn Provider chỉ vì kỳ vọng các lỗi SQL sẽ được Java compiler phát hiện hết.

## 9. Sinh SQL và ánh xạ kết quả là hai quyết định khác nhau

Một truy vấn dùng `@Select` hoặc `@SelectProvider` có thể tham chiếu result map XML bằng `@ResultMap`. Không bắt buộc phải mô tả toàn bộ đồ thị bằng annotation chỉ vì phần SQL được viết trong Java.

Ví dụ khái niệm:

```java
@SelectProvider(type = ReportSqlProvider.class, method = "report")
@ResultMap("com.example.reports.ReportMapper.reportRowMap")
List<ReportRow> report(@Param("filter") ReportFilter filter);
```

Điều kiện là result map đã được tải vào đúng `Configuration` và cột SQL trả về phù hợp với mapping. Tính năng tham chiếu này được mô tả trong [tài liệu @ResultMap](https://mybatis.org/mybatis-3/java-api.html#mapper-annotations).

Vì vậy, có thể chọn Provider để tổ chức logic tạo SQL và XML để mô tả cấu trúc kết quả phức tạp. Cũng có thể dùng annotation cho các truy vấn nhỏ và XML cho các phương thức khác trong cùng Mapper.

Ranh giới phải rõ: không đồng thời tạo SQL annotation/Provider và XML statement cho cùng một phương thức với cùng ID. Trộn các vai trò bổ sung hợp lệ khác với khai báo hai bản statement cạnh tranh.

## 10. Các quyết định nghiệp vụ không thay đổi theo định dạng

### Giá trị null và trường không được gửi

Ở ví dụ tìm kiếm, null nghĩa là không lọc. Với thao tác PATCH, null có thể nghĩa là xóa giá trị, còn trường vắng mặt nghĩa là không sửa. Cả XML, `<script>` trong annotation và Provider đều cần đầu vào phân biệt được các trạng thái ấy.

Chọn Provider không tự giải quyết một DTO đã làm mất thông tin trường có được gửi hay không. Ngược lại, XML không bắt buộc phải bỏ qua mọi cột có giá trị null; điều kiện có thể dựa trên cờ hiện diện hoặc một mô hình khác.

### Danh sách rỗng

XML và annotation script có thể dùng `<foreach>`; Provider có thể tạo các placeholder theo cấu trúc hoặc dùng công cụ thích hợp. Dù cách nào, vẫn phải quyết định danh sách rỗng là kết quả rỗng, lỗi đầu vào hay không áp dụng bộ lọc.

Không để một thao tác `DELETE WHERE id IN (...)` biến thành `DELETE` thiếu điều kiện vì danh sách không có phần tử.

### Phạm vi ghi và đồng thời

Cập nhật theo tenant, định danh và version cần các điều kiện đó trong SQL của mọi phương án. Tên trường `version` trong DTO không tự làm MyBatis thêm optimistic locking.

### Giao dịch, cache và batch

Ba cách khai báo đều sử dụng hạ tầng thực thi MyBatis. Provider không tự commit; XML không tự tạo một giao dịch riêng; annotation không tự làm thao tác nguyên tử hơn. Cần quản lý `SqlSession` hoặc transaction manager của Spring theo ca sử dụng.

SQL động tạo ra nhiều hình dạng statement có thể ảnh hưởng việc tái sử dụng statement hoặc gom batch. Điều này phụ thuộc SQL thực tế, không chỉ nhãn “Provider” hay “XML”.

## 11. So sánh hiệu năng bằng SQL và cấu hình thực tế

Không nên kết luận Provider nhanh hơn XML vì “Java đã biên dịch”, hoặc XML nhanh hơn Provider vì “không gọi thêm phương thức”. Có nhiều lớp chi phí:

```text
Tạo/đánh giá SQL động
    -> Tạo BoundSql và ánh xạ tham số
    -> Lấy connection / chuẩn bị statement
    -> Database thực thi
    -> Truyền dữ liệu và ánh xạ kết quả
```

Nếu SQL gửi tới database, tham số và môi trường tương đương, định dạng khai báo không phải một thông tin mà optimizer của database nhìn thấy để tự chọn execution plan khác. Tuy vậy, chi phí tạo SQL ở ứng dụng, cấu hình statement, cách dùng cache và SQL thực sự sinh ra có thể khác nhau.

Thứ tự đánh giá hữu ích:

1. Xem SQL cuối cùng và giá trị/kiểu binding đại diện.
2. Kiểm tra execution plan, index, số dòng đọc và dữ liệu trả về.
3. Đếm số truy vấn, đặc biệt khi có quan hệ và N+1.
4. Kiểm tra giao dịch, connection pool, timeout và fetch size.
5. Chỉ đo riêng phần sinh SQL khi có bằng chứng nó chiếm chi phí đáng kể.

Một truy vấn Provider tạo thêm join không cần thiết và một truy vấn XML thiếu index sẽ có vấn đề vì SQL, không phải vì nơi đặt SQL. Hãy đo trên cùng hợp đồng đầu vào và cùng tập dữ liệu để so sánh có ý nghĩa.

## 12. Kiểm chứng tương đương trước khi chuyển cách khai báo

Dữ liệu minh họa:

| id | tenant_id | status | email |
|---|---|---|---|
| 1 | 10 | ACTIVE | an@example.test |
| 2 | 10 | DISABLED | binh@example.test |
| 3 | 20 | ACTIVE | an@example.test |
| 4 | 10 | ACTIVE | tram@example.test |

Với tenant `10`, ba phương án phải giữ các kết quả:

| status | email | Các id mong đợi |
|---|---|---|
| null | null | `1, 2, 4` |
| ACTIVE | null | `1, 4` |
| null | an@example.test | `1` |
| ACTIVE | binh@example.test | Danh sách rỗng |

Bản ghi `3` giúp phát hiện truy vấn quên điều kiện tenant. Không chỉ dùng dữ liệu một tenant rồi kết luận các cách khai báo tương đương.

Có thể kiểm tra SQL sinh ra qua `MappedStatement.getBoundSql(...)`, nhưng cấu trúc tham số kiểm tra phải phù hợp tên `@Param`, ở đây là đối tượng nằm dưới key `query`. Một kiểm tra gọi trực tiếp phương thức Provider không phát hiện mọi lỗi bind giữa Mapper và SQL.

Kiểm thử tích hợp nên xác nhận dữ liệu trả về, thứ tự và các trường hợp null/rỗng. Với truy vấn ghi, cần kiểm tra thêm số dòng, khóa sinh và rollback. Mock Mapper không chạy XML, annotation SQL hoặc Provider nên không bảo vệ được các hợp đồng này.

Khi chuyển giữa các cách khai báo, cần chuyển đầy đủ:

- Tên tham số và tiền tố thuộc tính.
- Result map, alias cột và constructor mapping.
- `timeout`, `fetchSize`, `useCache`, `flushCache` hoặc các tùy chọn liên quan.
- Generated keys hoặc `selectKey` nếu có.
- SQL động, điều kiện bắt buộc và các biến thể database.

Bỏ nguồn statement cũ trong cùng thay đổi để tránh trùng ID. Không chỉ chuyển câu SQL nhìn thấy rồi để các tùy chọn thực thi ở phía cũ với kỳ vọng tự hợp nhất.

## 13. Chọn theo tình huống cụ thể

| Tình huống | Điểm khởi đầu hợp lý |
|---|---|
| Đọc một giá trị theo khóa, SQL vài dòng | Annotation trực tiếp |
| Một vài bộ lọc đơn giản, nhóm muốn đặt SQL cạnh Mapper | Annotation với `<script>` nếu vẫn dễ đọc |
| Báo cáo nhiều join, subquery và mapping sâu | XML, có thể tách fragment/result map rõ ràng |
| Một nhóm truy vấn cần helper Java để chọn cột hoặc điều kiện | Provider với đầu vào có kiểu và fragment được kiểm soát |
| Cần quyết định SQL theo metadata Mapper hoặc database ID | ProviderContext hoặc biến thể statement, tùy mức độ khác biệt |
| Cần DSL cùng mô hình bảng/cột để tổ chức truy vấn bằng API | Đánh giá riêng MyBatis Dynamic SQL |
| Dự án đã có quy ước nhất quán và truy vấn chưa gây khó bảo trì | Giữ quy ước hiện có nếu chưa có lợi ích rõ để đổi |

Không cần chuyển toàn bộ dự án sang một cách khai báo chỉ vì xuất hiện một truy vấn phù hợp với Provider. Một quy ước đơn giản như “truy vấn ngắn dùng annotation, báo cáo dùng XML, logic tạo SQL dùng lại mới đưa vào Provider” có thể hữu ích nếu nhóm áp dụng nhất quán và giải thích được các ngoại lệ.

Lựa chọn tốt là lựa chọn giúp người bảo trì nhìn rõ SQL, dữ liệu được bind và điều kiện tác động. Khi ba hợp đồng đó được giữ nguyên, Provider, XML SQL động và annotation trực tiếp có thể cùng phục vụ mục tiêu chủ động viết SQL và ánh xạ dữ liệu nhất quán trong MyBatis.