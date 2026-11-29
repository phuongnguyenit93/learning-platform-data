# SqlSource, BoundSql và SQL sau khi xử lý động

## Mục tiêu bài học

Trong MyBatis, câu SQL được khai báo trong Mapper chưa nhất thiết là câu SQL sẽ được gửi xuống JDBC. Các nhánh `if`, `choose`, vòng lặp `foreach`, biểu thức và placeholder cần được xử lý để tạo ra một câu lệnh cụ thể cho bộ tham số của lần gọi hiện tại.

Bài thuộc chương **Kiến trúc** của module **MYBATIS**, tập trung vào hai thành phần nối SQL do lập trình viên chủ động viết với quá trình gắn tham số và thực thi: `SqlSource` và `BoundSql`. Hiểu chúng giúp bạn đọc SQL động, kiểm tra ánh xạ tham số, chẩn đoán lỗi Mapper và chuẩn bị cho các chủ đề `TypeHandler`, cache, batch, giao dịch và tối ưu truy vấn.

Sau bài học, bạn có thể:

- Phân biệt SQL khai báo, nguồn sinh SQL và SQL đã được xử lý cho một lần gọi.
- Giải thích quan hệ giữa `MappedStatement`, `SqlSource`, `BoundSql` và JDBC.
- Đọc đúng SQL có dấu `?` cùng danh sách `ParameterMapping`.
- Giải thích vì sao tham số trong `foreach` có thể nằm ở additional parameters.
- Dự đoán SQL đầu ra của các nhánh động, kể cả danh sách rỗng.
- Kiểm tra SQL qua `MappedStatement.getBoundSql(...)` mà không nhầm việc dựng SQL với thực thi SQL.

## 1. Ba hình thức SQL cần phân biệt

Xét một đoạn Mapper XML:

```xml
<select id="findByStatus" resultType="example.CustomerSummary">
    SELECT id, email, status
    FROM customers
    <where>
        <if test="status != null and status != ''">
            status = #{status}
        </if>
    </where>
</select>
```

Đoạn này có ba lớp ý nghĩa:

| Hình thức | Ví dụ | Dùng để làm gì? |
|---|---|---|
| SQL khai báo | XML có `where`, `if`, `#{status}` | Mô tả cách tạo truy vấn |
| SQL của một lần gọi | `SELECT ... FROM customers WHERE status = ?` | Văn bản câu lệnh sau khi xử lý động và placeholder |
| SQL cùng dữ liệu bind | SQL có `?`, ánh xạ `status`, giá trị `ACTIVE`, kiểu xử lý | Cung cấp đủ thông tin để chuẩn bị và gắn tham số JDBC |

Với `status = null`, nhánh `if` bị bỏ qua và `where` không sinh từ khóa `WHERE`. Với `status = "ACTIVE"`, nhánh được đưa vào SQL và MyBatis tạo một vị trí tham số JDBC.

Không nên gọi một chuỗi như sau là biểu diễn chính xác mà JDBC luôn gửi đi:

```sql
SELECT id, email, status FROM customers WHERE status = 'ACTIVE'
```

Đó có thể là cách công cụ log minh họa giá trị. Khi dùng `PreparedStatement`, SQL và giá trị bind là hai phần riêng ở API JDBC. Driver có thể triển khai giao tiếp với máy chủ theo cơ chế của mình; MyBatis không cần tạo một chuỗi SQL duy nhất bằng cách chèn tất cả giá trị vào dấu nháy.

## 2. Vị trí của SqlSource và BoundSql trong kiến trúc

### 2.1. MappedStatement mô tả một statement đã đăng ký

Một statement như `example.CustomerMapper.findByStatus` được MyBatis lưu dưới dạng `MappedStatement`. Đối tượng này giữ các cấu hình cần cho thao tác, chẳng hạn định danh statement, loại lệnh, cấu hình kết quả, cấu hình thực thi và `SqlSource`.

`MappedStatement` gắn với statement đã đăng ký, còn `BoundSql` thể hiện SQL và thông tin tham số của một lần dựng câu lệnh cụ thể.

```mermaid
flowchart TD
    A[Mapper XML hoặc annotation] --> B[LanguageDriver và quá trình cấu hình]
    B --> C[MappedStatement]
    C --> D[SqlSource]
    P[Đối tượng tham số của lần gọi] --> E[getBoundSql]
    D --> E
    E --> F[BoundSql]
    F --> G[StatementHandler và ParameterHandler]
    G --> H[JDBC statement và giá trị bind]
    H --> I[Hệ quản trị cơ sở dữ liệu]
```

Sơ đồ thể hiện các quan hệ chính khi câu lệnh đi tới JDBC. Trong thực tế, executor và cache cũng tham gia; một truy vấn được phục vụ từ cache có thể không cần thực thi câu lệnh tại cơ sở dữ liệu.

### 2.2. SqlSource trả lời câu hỏi: với tham số này, cần SQL nào?

Giao diện cốt lõi của `SqlSource` rất nhỏ:

```java
public interface SqlSource {
    BoundSql getBoundSql(Object parameterObject);
}
```

`parameterObject` là dạng tham số MyBatis sử dụng bên trong. Nó có thể là JavaBean, đối tượng đơn, `Map` hoặc cấu trúc tham số do MyBatis tạo từ lời gọi Mapper.

Nếu Mapper có nhiều tham số được đặt tên bằng `@Param`, đối tượng nội bộ thường chứa các tên đó. Nó không nhất thiết chính là một trong những đối tượng mà người gọi truyền vào.

Một cách đọc thực dụng:

> `SqlSource` biết cách tạo SQL; `BoundSql` chứa SQL đã được tạo cùng thông tin cần thiết cho việc bind tham số.

`SqlSource` không thực thi truy vấn, không duyệt `ResultSet` và không quyết định commit. Những việc đó thuộc các giai đoạn khác.

## 3. Các dạng SqlSource thường gặp

Những tên lớp dưới đây giúp đọc kiến trúc MyBatis. Chúng là chi tiết triển khai cần hiểu theo vai trò; không nên viết mã nghiệp vụ phụ thuộc cứng vào tên lớp cụ thể.

| Thành phần | Vai trò điển hình |
|---|---|
| `RawSqlSource` | Chuẩn bị SQL và ánh xạ placeholder sớm cho script không có phần động cần đánh giá theo lần gọi |
| `DynamicSqlSource` | Xử lý cấu trúc SQL động dựa trên tham số của lần gọi để tạo `BoundSql` |
| `StaticSqlSource` | Giữ SQL đã xử lý cùng danh sách ánh xạ tham số, dùng để tạo `BoundSql` |
| `ProviderSqlSource` | Gọi cơ chế SQL provider để lấy nội dung SQL theo cấu hình provider |

### 3.1. Có `#{...}` không đồng nghĩa SQL là SQL động

```xml
<select id="findById" resultType="example.CustomerSummary">
    SELECT id, email, status
    FROM customers
    WHERE id = #{id}
</select>
```

Giá trị `id` thay đổi nhưng hình dạng câu SQL vẫn cố định:

```sql
SELECT id, email, status FROM customers WHERE id = ?
```

Với cơ chế XML scripting mặc định, script tĩnh như vậy có thể được xử lý bởi `RawSqlSource`, chuẩn bị việc thay `#{id}` bằng vị trí tham số và xây dựng ánh xạ ngay trong giai đoạn cấu hình. Khi chạy, giá trị của `id` vẫn được lấy từ tham số của lần gọi hiện tại.

Từ “tĩnh” mô tả cấu trúc SQL và khả năng xử lý trước; nó không có nghĩa dữ liệu bind bị cố định từ lúc khởi động.

### 3.2. SQL động thay đổi theo ngữ cảnh lần gọi

```xml
<select id="search" resultType="example.CustomerSummary">
    SELECT id, email, status
    FROM customers
    <where>
        <if test="status != null">
            status = #{status}
        </if>
    </where>
</select>
```

Trong script này, MyBatis phải xem giá trị `status` để quyết định có đưa điều kiện vào SQL hay không. `DynamicSqlSource` xử lý cây các nút SQL theo ngữ cảnh lần gọi, tạo SQL và thông tin tham số tương ứng.

Các thẻ như `if`, `choose`, `foreach`, `trim`, `where`, `set` hoặc việc thay văn bản bằng `${...}` có thể khiến script cần xử lý động. Riêng cách chọn `SqlSource` còn phụ thuộc language driver và cấu hình đang sử dụng.

### 3.3. `<sql>` và `<include>` không mặc nhiên là điều kiện động

Tách một đoạn SQL vào `<sql>` rồi dùng `<include>` chủ yếu giúp tái sử dụng nội dung Mapper. Việc đó tự nó không chứng minh SQL thay đổi theo tham số khi chạy. Cần xem nội dung sau khi xử lý khai báo có chứa logic động hay không.

Tương tự, khi SQL đến từ annotation, không nên kết luận rằng nó luôn là SQL tĩnh. Annotation có thể dùng script hoặc provider để sinh SQL.

## 4. BoundSql chứa những gì?

Các phương thức quan trọng của `BoundSql` gồm:

```java
String getSql();
List<ParameterMapping> getParameterMappings();
Object getParameterObject();
boolean hasAdditionalParameter(String name);
Object getAdditionalParameter(String name);
```

### 4.1. SQL đã xử lý

`getSql()` trả về văn bản SQL sau khi xử lý cấu trúc động cho lần gọi, thường chứa dấu `?` ở vị trí các placeholder giá trị `#{...}` của `PreparedStatement`.

Ví dụ:

```sql
SELECT id, email, status
FROM customers
WHERE tenant_id = ? AND status = ?
ORDER BY id ASC
```

SQL này không còn thẻ `<if>` hoặc `<foreach>`, nhưng vẫn chưa chứa trực tiếp giá trị `tenant_id` và `status`.

### 4.2. Danh sách ParameterMapping

Mỗi `ParameterMapping` mô tả cách lấy và xử lý một tham số, ví dụ:

- Tên hoặc đường dẫn property.
- Kiểu Java và kiểu JDBC theo cấu hình hoặc kết quả suy luận.
- `TypeHandler` cần dùng.
- Chế độ tham số trong các trường hợp có tham số IN/OUT.

Với câu `SELECT` thông thường dùng toàn tham số IN, thứ tự phần tử trong danh sách tương ứng thứ tự các vị trí `?` do placeholder tạo ra.

| Vị trí JDBC | Property | Giá trị minh họa |
|---|---|---|
| 1 | `tenantId` | `7L` |
| 2 | `status` | `"ACTIVE"` |

Nếu một property xuất hiện hai lần trong SQL, thường có hai ánh xạ theo hai vị trí, dù cả hai đều lấy cùng một giá trị.

```sql
WHERE created_by = ? OR updated_by = ?
```

Hai vị trí này không tự rút gọn thành một lần bind chỉ vì cùng đọc `userId`.

### 4.3. Đối tượng tham số gốc

`getParameterObject()` cho phép truy cập đối tượng tham số mà `BoundSql` giữ cho lần dựng đó. Tuy nhiên, chỉ đọc đối tượng này chưa chắc đã tìm được mọi giá trị cần bind.

Các giá trị do quá trình xử lý SQL động tạo ra có thể được giữ trong additional parameters. Vì vậy, công cụ chẩn đoán chỉ dùng reflection trên đối tượng đầu vào có thể báo sai rằng một tham số không tồn tại.

### 4.4. Additional parameters

Additional parameters là các binding bổ sung trong ngữ cảnh SQL động. Chúng có thể xuất phát từ biến `bind`, phần tử của `foreach` và các giá trị ngữ cảnh khác.

Ví dụ:

```xml
<bind name="pattern" value="'%' + keyword + '%'"/>
SELECT id, email, status
FROM customers
WHERE email LIKE #{pattern}
```

`keyword` thuộc đầu vào, còn `pattern` được tạo khi xử lý script. Nếu `keyword = "demo"`, giá trị bind của `pattern` là `%demo%`.

`BoundSql` cần giữ thông tin bổ sung để bước bind JDBC tìm đúng giá trị. `pattern` không nhất thiết là thuộc tính của JavaBean đầu vào.

Ví dụ `LIKE` này chỉ minh họa binding: `%` và `_` trong dữ liệu tìm kiếm vẫn có ý nghĩa wildcard theo SQL. Nếu nghiệp vụ yêu cầu tìm chuỗi theo nghĩa đen, cần thiết kế cách escape phù hợp với hệ quản trị.

## 5. Từ SQL động đến SQL của một lần gọi

Về mặt khái niệm, quá trình gồm các việc:

1. Nhận đối tượng tham số mà MyBatis đã chuẩn bị cho Mapper.
2. Đánh giá biểu thức và nhánh điều kiện trong script.
3. Mở rộng vòng lặp, tạo các binding cần thiết.
4. Tạo văn bản SQL, loại bỏ hoặc thêm các tiền tố/hậu tố theo thẻ động.
5. Chuyển các placeholder `#{...}` thành vị trí JDBC và tạo ánh xạ tương ứng.
6. Trả `BoundSql` chứa SQL, ánh xạ, đối tượng tham số và binding bổ sung.

Đây là mô hình để hiểu đầu vào và đầu ra, không phải cam kết rằng mọi phiên bản MyBatis đều tổ chức các bước nội bộ thành đúng sáu lượt riêng. Việc tạo ánh xạ có thể được thực hiện trong quá trình xử lý các nút SQL.

### Biểu thức động và tham số JDBC là hai việc khác nhau

```xml
<if test="status != null">
    AND status = #{status}
</if>
```

- `test` quyết định đoạn SQL có tồn tại hay không; biểu thức được đánh giá ở phía Java bởi cơ chế scripting.
- `#{status}` mô tả giá trị sẽ được gắn vào JDBC nếu đoạn SQL tồn tại.

Một giá trị không đạt điều kiện của `if` có thể khiến cả đoạn SQL và ánh xạ tương ứng biến mất khỏi `BoundSql`. Không có chuyện MyBatis luôn giữ sẵn một vị trí `?` cho mọi nhánh rồi bind `null` cho các nhánh bị bỏ.

## 6. Ví dụ đầy đủ: tìm khách hàng trong một tenant

### 6.1. Yêu cầu và hợp đồng đầu vào

Thiết kế truy vấn với các quy tắc:

- `tenantId` bắt buộc và đã được ứng dụng kiểm tra quyền truy cập.
- `status = null` hoặc chuỗi rỗng: không lọc theo trạng thái.
- `ids = null`: không áp dụng bộ lọc ID.
- `ids` rỗng: trả về không có kết quả.
- `ids` có phần tử: chỉ lấy các ID đó trong tenant hiện tại.
- `sort = "newest"`: sắp xếp theo thời điểm tạo giảm dần, thêm ID để phân định thứ tự.
- Các lựa chọn sort còn lại: sắp xếp theo ID tăng dần.

Quy tắc về `ids` phải được xác định trước khi viết XML. Với nhiều màn hình, danh sách rỗng có nghĩa “không chọn mục nào”, không phải “bỏ bộ lọc và lấy tất cả”.

### 6.2. Mapper interface

```java
package example;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    List<CustomerSummary> search(
        @Param("tenantId") Long tenantId,
        @Param("status") String status,
        @Param("ids") List<Long> ids,
        @Param("sort") String sort
    );
}
```

Giả sử `example.CustomerSummary` là JavaBean có các thuộc tính `id`, `email`, `status` với getter/setter phù hợp. Bảng `customers` còn có `tenant_id` và `created_at` dùng để lọc, sắp xếp.

### 6.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.CustomerMapper">
    <select id="search" resultType="example.CustomerSummary">
        SELECT id, email, status
        FROM customers
        <where>
            tenant_id = #{tenantId}
            <if test="status != null and status != ''">
                AND status = #{status}
            </if>
            <choose>
                <when test="ids != null and ids.size() > 0">
                    AND id IN
                    <foreach collection="ids" item="id"
                             open="(" separator="," close=")">
                        #{id}
                    </foreach>
                </when>
                <when test="ids != null">
                    AND 1 = 0
                </when>
            </choose>
        </where>
        <choose>
            <when test='sort == "newest"'>
                ORDER BY created_at DESC, id DESC
            </when>
            <otherwise>
                ORDER BY id ASC
            </otherwise>
        </choose>
    </select>
</mapper>
```

Tên cột sắp xếp được viết sẵn trong các nhánh cho phép. Không dùng `${sort}` để chèn trực tiếp chuỗi người dùng vào SQL.

### 6.4. Trường hợp có trạng thái và hai ID

Đầu vào:

```text
 tenantId = 7
 status   = ACTIVE
 ids      = [11, 19]
 sort     = newest
```

SQL dưới đây được trình bày lại khoảng trắng cho dễ đọc:

```sql
SELECT id, email, status
FROM customers
WHERE tenant_id = ?
  AND status = ?
  AND id IN (?, ?)
ORDER BY created_at DESC, id DESC
```

Thông tin bind về mặt ý nghĩa:

| Vị trí | Nguồn giá trị | Giá trị |
|---|---|---|
| 1 | `tenantId` | `7L` |
| 2 | `status` | `"ACTIVE"` |
| 3 | Phần tử thứ nhất của `ids` | `11L` |
| 4 | Phần tử thứ hai của `ids` | `19L` |

Tên property nội bộ của các phần tử `foreach` phụ thuộc cách triển khai MyBatis. Khi đọc `ParameterMapping`, không nên yêu cầu chúng luôn phải có dạng `ids[0]` và `ids[1]`, hoặc chỉ tìm một biến tên `id` trên đối tượng gốc. Hãy sử dụng thông tin mapping và additional parameters mà `BoundSql` cung cấp.

### 6.5. Trường hợp không có hai bộ lọc tùy chọn

```text
 tenantId = 7
 status   = null
 ids      = null
 sort     = id
```

SQL:

```sql
SELECT id, email, status
FROM customers
WHERE tenant_id = ?
ORDER BY id ASC
```

Chỉ còn một ánh xạ tham số. Tham số `sort` ảnh hưởng đến nhánh SQL nhưng không có vị trí `?`, vì giá trị của nó không xuất hiện dưới dạng `#{sort}`.

Đây là ví dụ rõ ràng rằng số thuộc tính đầu vào không bằng số tham số JDBC.

### 6.6. Trường hợp danh sách ID rỗng

```text
 tenantId = 7
 status   = null
 ids      = []
 sort     = id
```

SQL:

```sql
SELECT id, email, status
FROM customers
WHERE tenant_id = ?
  AND 1 = 0
ORDER BY id ASC
```

Truy vấn không sinh `IN ()` và không vô tình bỏ điều kiện ID để trả toàn bộ khách hàng trong tenant. `BoundSql` vẫn có thể được tạo hợp lệ, nhưng chính lựa chọn nhánh SQL mới thực hiện đúng hợp đồng nghiệp vụ.

## 7. Vì sao foreach cần binding riêng cho từng phần tử?

Trong XML, thân vòng lặp chỉ chứa một placeholder:

```xml
<foreach collection="ids" item="id" open="(" separator="," close=")">
    #{id}
</foreach>
```

Với ba phần tử, kết quả có ba vị trí:

```sql
(?, ?, ?)
```

MyBatis phải giữ được quan hệ:

```text
Vị trí 1 → phần tử thứ nhất
Vị trí 2 → phần tử thứ hai
Vị trí 3 → phần tử thứ ba
```

Nếu chỉ có một biến `id` bị ghi đè qua mỗi lần lặp, đến cuối quá trình mọi vị trí có thể bị hiểu thành giá trị cuối cùng. Cơ chế xử lý `foreach` phải bảo toàn từng giá trị hoặc binding tương ứng cho bước gắn tham số sau đó.

Vì vậy, một công cụ ghi log chỉ lấy `parameterObject.get("id")` cho mọi mapping sẽ không phản ánh đúng thực tế. Mã chẩn đoán cần tôn trọng cách MyBatis phân giải tham số, bao gồm additional parameters và `TypeHandler`.

Trong các vòng lặp lồng nhau hoặc phần tử là đối tượng có nhiều thuộc tính, đường dẫn tham số càng không nên được diễn giải bằng cách tách chuỗi tùy tiện.

## 8. Phân biệt #{...} và ${...} ở cấp BoundSql

### 8.1. Placeholder giá trị: #{...}

```xml
WHERE email = #{email}
```

Kết quả thường là:

```sql
WHERE email = ?
```

`BoundSql` có thêm một `ParameterMapping` cho `email`. Giá trị chuỗi được xử lý như dữ liệu bind, không được coi là một đoạn cú pháp SQL.

### 8.2. Chèn văn bản: ${...}

```xml
ORDER BY ${sortColumn}
```

Nếu `sortColumn = "created_at"`, SQL chứa trực tiếp:

```sql
ORDER BY created_at
```

Việc chèn `${sortColumn}` không tự tạo một ánh xạ JDBC cho giá trị đó. Dữ liệu đã trở thành một phần của cấu trúc SQL trước khi JDBC thực thi.

Nếu đầu vào là nội dung SQL nguy hiểm, MyBatis không tự chuyển nó thành giá trị an toàn. Với tên cột hoặc hướng sắp xếp, nên dùng các nhánh định sẵn như ví dụ trước hoặc một phép ánh xạ sang tập lựa chọn cho phép.

### 8.3. Không dùng `#{...}` để bind tên cột

```xml
ORDER BY #{sortColumn}
```

Câu này tạo vị trí tham số giá trị, không yêu cầu hệ quản trị diễn giải nội dung bind thành tên cột. Nó có thể bị từ chối hoặc có hành vi không đáp ứng ý định sắp xếp, tùy hệ quản trị.

Tương tự, không tự thêm dấu nháy quanh `#{email}`. Placeholder phải nằm đúng vị trí dành cho tham số; dấu nháy SQL xung quanh nó có thể biến dấu `?` thành ký tự trong chuỗi và làm sai tương quan tham số.

## 9. Quan sát BoundSql mà chưa thực thi truy vấn

Khi đã có một `SqlSessionFactory` được cấu hình đầy đủ và Mapper đã đăng ký, có thể dựng `BoundSql` trực tiếp từ `MappedStatement`.

```java
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;

import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;

public class SqlInspector {
    public static void inspect(SqlSessionFactory factory) {
        Configuration configuration = factory.getConfiguration();
        MappedStatement statement = configuration.getMappedStatement(
            "example.CustomerMapper.search"
        );

        Map<String, Object> parameters = new HashMap<>();
        parameters.put("tenantId", 7L);
        parameters.put("status", "ACTIVE");
        parameters.put("ids", Arrays.asList(11L, 19L));
        parameters.put("sort", "newest");

        BoundSql boundSql = statement.getBoundSql(parameters);

        System.out.println(boundSql.getSql());
        int position = 1;
        for (ParameterMapping mapping : boundSql.getParameterMappings()) {
            System.out.printf(
                "%d: property=%s, jdbcType=%s, additional=%s%n",
                position++,
                mapping.getProperty(),
                mapping.getJdbcType(),
                boundSql.hasAdditionalParameter(mapping.getProperty())
            );
        }
    }
}
```

Ví dụ in SQL và metadata tham số, không in giá trị nhạy cảm. `jdbcType` trong metadata có thể là `null` nếu không khai báo tường minh; điều này không có nghĩa MyBatis không thể bind giá trị. Cách xử lý thực tế còn liên quan kiểu Java, giá trị và `TypeHandler`.

### 9.1. Vì sao Map trong ví dụ cần đúng tên @Param?

Khi đi qua Mapper proxy, MyBatis chuẩn bị đối tượng tham số trước khi gọi statement. Đoạn kiểm tra trên gọi thẳng `getBoundSql`, nên tự tạo một `Map` có những tên mà XML tham chiếu: `tenantId`, `status`, `ids`, `sort`.

Đưa một `List` thuần vào `getBoundSql` trong khi XML yêu cầu `ids` không tương đương với lời gọi Mapper có `@Param("ids")`. Các tên bọc tham số do proxy tạo ra không tự xuất hiện trong mọi lời gọi cấp thấp.

### 9.2. Đoạn kiểm tra chứng minh được điều gì?

Nó giúp quan sát:

- Statement có được đăng ký dưới định danh mong đợi không.
- Nhánh SQL nào được chọn với bộ tham số cụ thể.
- Số lượng và thứ tự ánh xạ tham số.
- Các binding bổ sung có xuất hiện ở các vị trí cần thiết không.

Nó chưa chứng minh:

- SQL hợp lệ với cú pháp và schema của hệ quản trị mục tiêu.
- Driver bind được mọi kiểu dữ liệu trong tình huống thực tế.
- `resultMap` hoặc `resultType` ánh xạ đúng dữ liệu trả về.
- Quyền truy cập, giao dịch, cache và hiệu năng đúng như yêu cầu.

Cấu hình khởi tạo hoặc provider tùy chỉnh có thể có hành vi riêng. Ý nghĩa của ví dụ là lời gọi `getBoundSql` đối với Mapper XML này dựng câu lệnh; bản thân nó không thực thi câu `SELECT` trên bảng `customers`.

## 10. Từ BoundSql đến PreparedStatement

Trong luồng thực thi thông thường dùng `PreparedStatement`, các thành phần sau phối hợp:

1. MyBatis có `BoundSql` cho statement và bộ tham số.
2. `StatementHandler` dùng SQL cùng cấu hình statement để chuẩn bị thao tác JDBC.
3. `ParameterHandler` phân giải giá trị tương ứng từng `ParameterMapping`.
4. `TypeHandler` thích hợp chuyển/gắn giá trị bằng API JDBC.
5. JDBC driver gửi thao tác tới hệ quản trị.
6. Kết quả được đưa vào quá trình xử lý kết quả của MyBatis.

Về ý nghĩa, khi phân giải một tham số IN, MyBatis cần xem các binding bổ sung, đối tượng tham số và thông tin kiểu phù hợp. Không nên viết một phiên bản rút gọn chỉ có `map.get(property)` rồi cho rằng nó mô phỏng đầy đủ `ParameterHandler`.

### Giá trị null cần quan tâm riêng

```xml
AND status = #{status, jdbcType=VARCHAR}
```

Khai báo `jdbcType` có thể giúp xác định cách bind khi giá trị là `null`, tùy yêu cầu driver và cấu hình. Nhưng nó không sửa ngữ nghĩa SQL:

```sql
status = NULL
```

không có nghĩa giống `status IS NULL`. Muốn tìm dòng có trạng thái null, phải tạo SQL có điều kiện `IS NULL` phù hợp; muốn bỏ bộ lọc khi đầu vào null, dùng nhánh động như ví dụ.

Nói cách khác, `BoundSql` có đủ thông tin bind không đồng nghĩa truy vấn đã thể hiện đúng yêu cầu nghiệp vụ.

## 11. Các lỗi dễ nhận diện qua SQL sau xử lý động

| Hiện tượng | Điều cần xem trong BoundSql hoặc đầu vào | Hướng sửa |
|---|---|---|
| Báo không tìm thấy tham số | Property trong mapping so với các tên `@Param` hoặc thuộc tính bean | Thống nhất hợp đồng tham số |
| SQL có `WHERE AND ...` | Nhánh SQL thực tế và cách ghép tiền tố | Dùng `where`/`trim` đúng vị trí |
| SQL có `IN ()` hoặc thiếu biểu thức sau `IN` | Cách xử lý collection null/rỗng | Thiết kế nhánh rõ cho danh sách rỗng |
| UPDATE có dấu phẩy ngay trước `WHERE` | SQL sau các nhánh cập nhật | Dùng `set` hoặc `trim`, kiểm soát trường hợp không có cột cập nhật |
| Thiếu điều kiện giới hạn tenant | SQL cuối cùng khi mọi nhánh tùy chọn bị bỏ | Đặt điều kiện bắt buộc ngoài nhánh tùy chọn |
| Số tham số JDBC không khớp | Placeholder có bị đặt trong chuỗi/comment hoặc bị sửa SQL không? | Viết lại vị trí placeholder và đồng bộ mapping |
| Chạy chậm khi danh sách ID rất dài | Số lượng vị trí bind và hình dạng SQL | Xem giới hạn driver/hệ quản trị và chiến lược truy vấn |
| Log không thấy giá trị từ vòng lặp | Additional parameters có bị bỏ qua không? | Dùng cơ chế phân giải tham số phù hợp |

Không đếm mọi ký tự `?` trong chuỗi để kết luận tuyệt đối về số tham số JDBC. Dấu `?` có thể xuất hiện trong literal, comment hoặc cú pháp riêng của hệ quản trị. Với truy vấn thông thường như ví dụ, cần đối chiếu các vị trí placeholder thực sự được tạo và danh sách mapping.

`where` xử lý việc thêm từ khóa và loại bỏ tiền tố `AND`/`OR` thích hợp; nó không bảo đảm truy vấn luôn có bộ lọc bắt buộc. `set` xử lý cấu trúc danh sách cập nhật; nó không tự tạo một cột cập nhật nếu mọi nhánh đều bị bỏ.

## 12. Hình dạng SQL liên quan gì đến hiệu năng, cache và batch?

### 12.1. Độ dài foreach làm thay đổi câu lệnh

```text
ids có 1 phần tử → IN (?)
ids có 3 phần tử → IN (?, ?, ?)
ids có 50 phần tử → 50 vị trí bind
```

Các câu lệnh này khác văn bản SQL. Khả năng tái sử dụng statement và kế hoạch truy vấn phụ thuộc thêm executor, driver và cơ chế của hệ quản trị. Không nên cho rằng cùng statement id thì mọi lần gọi đều có cùng hình dạng SQL.

Danh sách rất lớn còn có thể gặp giới hạn số tham số, giới hạn cú pháp hoặc chi phí lập kế hoạch. Việc chia nhỏ, dùng bảng tạm hoặc cơ chế truyền tập dữ liệu khác phải được chọn theo hệ quản trị và yêu cầu giao dịch.

### 12.2. Cache không chỉ nhìn statement id

Hai lần gọi cùng Mapper nhưng có trạng thái hoặc danh sách ID khác nhau cần được phân biệt khi xác định kết quả cache. Trong cơ chế cache của MyBatis, SQL và các giá trị tham số liên quan là những thành phần quan trọng khi xây dựng khóa cache, bên cạnh những thông tin khác của truy vấn và cấu hình.

Vì vậy, chỉ in `example.CustomerMapper.search` không đủ để giải thích một trường hợp cache hit hoặc miss. Cũng không nên sửa đối tượng tham số tùy tiện sau khi đã tạo `BoundSql` và kỳ vọng mọi cấu trúc dẫn xuất vẫn tự đồng bộ.

### 12.3. SQL động ảnh hưởng cách nhóm batch

Khi cập nhật theo batch, các đối tượng có thể chọn các nhánh SQL khác nhau. Ví dụ, một đối tượng chỉ cập nhật email còn đối tượng khác cập nhật email và trạng thái. Cùng method Mapper nhưng hình dạng SQL khác nhau có thể làm giảm khả năng gom chung các lệnh theo cách mong muốn.

Cần xem SQL thực tế của từng nhóm dữ liệu, thay vì chỉ nhìn số lần gọi Mapper. Chi tiết batch được kiểm tra ở bài chuyên sâu, sau khi đã nắm chắc `BoundSql`.

## 13. Lưu ý khi viết plugin can thiệp SQL

`BoundSql` hữu ích cho việc quan sát SQL, nhưng tự sửa văn bản SQL trong plugin đòi hỏi hiểu toàn bộ thông tin đi kèm.

Giả sử plugin thêm điều kiện:

```sql
AND tenant_id = ?
```

Chỉ nối thêm chuỗi không đủ. Plugin còn phải cung cấp ánh xạ, giá trị và thứ tự bind tương ứng; đồng thời bảo đảm điều kiện được thêm đúng cấu trúc câu lệnh. Việc chèn sau `ORDER BY` hoặc vào sai cấp của subquery có thể làm hỏng SQL.

Những vấn đề khác cần được thiết kế gồm:

- Thời điểm can thiệp so với việc tạo cache key.
- Bảo toàn additional parameters của SQL động.
- Phân biệt truy vấn chính, subquery và các loại statement.
- Khác biệt cú pháp giữa các hệ quản trị.
- Không chia sẻ hoặc giữ lại trạng thái của một lần gọi cho các luồng khác.

Đối với logic truy vấn của một Mapper cụ thể, ưu tiên biểu đạt rõ trong XML, annotation hoặc provider trước khi chọn một plugin sửa SQL toàn cục. Một plugin không đồng bộ SQL, mapping và cache có thể tạo lỗi khó phát hiện hơn lỗi cú pháp.

## 14. Bài tập tự kiểm tra

### Bài tập 1: dự đoán SQL

Với Mapper ở mục 6, hãy xác định SQL và các giá trị theo thứ tự bind khi:

```text
 tenantId = 9
 status   = INACTIVE
 ids      = []
 sort     = newest
```

**Gợi ý đáp án:** SQL có `tenant_id = ?`, `status = ?`, `AND 1 = 0`, sắp xếp theo `created_at DESC, id DESC`. Có hai giá trị bind là `9L` và `"INACTIVE"`; danh sách rỗng không tạo placeholder nào.

### Bài tập 2: phân biệt tham số điều khiển và tham số JDBC

Vì sao `sort` xuất hiện trong đầu vào nhưng không xuất hiện trong danh sách giá trị bind?

**Gợi ý đáp án:** `sort` được dùng trong biểu thức chọn nhánh. Các nhánh chứa tên cột và hướng sắp xếp viết sẵn, không có `#{sort}`.

### Bài tập 3: đọc lỗi từ công cụ log tự viết

Công cụ log tìm mọi giá trị bằng cách đọc property từ JavaBean đầu vào. Sau khi dùng `bind` hoặc `foreach`, một số giá trị bị ghi là `null`. Có thể kết luận MyBatis bind null không?

**Gợi ý đáp án:** Chưa thể. Công cụ có thể bỏ qua additional parameters hoặc xử lý sai đường dẫn mapping. Cần đối chiếu với cơ chế phân giải tham số thực tế.

### Bài tập 4: SQL tĩnh và giá trị thay đổi

Câu `WHERE id = #{id}` không có thẻ động. Vì sao cùng một cấu trúc SQL vẫn truy vấn được các ID khác nhau?

**Gợi ý đáp án:** Cấu trúc SQL và mapping có thể chuẩn bị trước, nhưng giá trị được lấy theo từng lần gọi và gắn vào JDBC sau đó.

### Bài tập 5: giới hạn của getBoundSql

Bạn gọi `getBoundSql` thành công, thấy SQL và mapping đúng. Điều này đã chứng minh truy vấn chạy được trên cơ sở dữ liệu mục tiêu chưa?

**Gợi ý đáp án:** Chưa. Cần kiểm thử tích hợp với schema, driver, kiểu dữ liệu và hệ quản trị mục tiêu; đồng thời kiểm tra kết quả và giao dịch khi có liên quan.

Khi đọc một truy vấn MyBatis, hãy lần lượt xác định nguồn sinh SQL, tham số đầu vào, SQL sau nhánh động, danh sách ánh xạ và nguồn của từng giá trị bind. `SqlSource` giải thích cách câu lệnh được tạo; `BoundSql` cho phép quan sát sản phẩm của lần tạo đó trước khi các thành phần thực thi làm việc với JDBC.