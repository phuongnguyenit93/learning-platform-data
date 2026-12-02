# Phân biệt ràng buộc tham số với thay thế chuỗi ${...}

## 1. Hai cú pháp gần nhau nhưng hai cơ chế khác nhau

Trong module **MYBATIS**, lập trình viên chủ động viết SQL và dùng MyBatis để ánh xạ tham số cùng kết quả một cách nhất quán. Vì SQL vẫn do ứng dụng quyết định, việc chọn cách đưa đầu vào vào câu lệnh có ảnh hưởng trực tiếp đến tính đúng đắn và an toàn của truy vấn.

Bài học thuộc chương **Tham số**, tập trung vào hai cú pháp:

```text
#{value} → bind một giá trị qua cơ chế tham số JDBC
${value} → thay giá trị thành văn bản trong SQL
```

Với mapped statement dùng `PreparedStatement` theo cách thông thường, `#{...}` được chuyển thành vị trí tham số như `?`, sau đó giá trị Java được bind thông qua TypeHandler. `${...}` chèn văn bản vào SQL trước khi JDBC thực thi; nó không tự tạo một vị trí tham số.

Nguyên tắc khởi đầu là dùng `#{...}` cho dữ liệu. Khi cần thay đổi cấu trúc SQL, ưu tiên các nhánh SQL cố định hoặc một danh sách giá trị cấu trúc do ứng dụng kiểm soát chặt chẽ.

Sau bài học, bạn cần phân biệt được giá trị dữ liệu với thành phần cú pháp, giải thích SQL thực tế được tạo ra và thiết kế đầu vào cho tìm kiếm, sắp xếp cùng truy vấn động mà không dùng nối chuỗi tùy ý.

## 2. Nhìn từ SQL được gửi tới JDBC

### 2.1. Bind tham số bằng #{...}

Mapper XML:

```xml
<select id="findIdsByName" resultType="long">
    SELECT id
    FROM customers
    WHERE display_name = #{name}
</select>
```

Khi caller truyền `name = "O'Brien"`, SQL được chuẩn bị có dạng:

```sql
SELECT id
FROM customers
WHERE display_name = ?
```

Giá trị được bind riêng ở vị trí thứ nhất:

```text
vị trí 1 ← chuỗi O'Brien
```

Dấu nháy đơn bên trong tên là dữ liệu, không làm kết thúc một SQL string literal do ứng dụng tự nối.

### 2.2. Thay thế văn bản bằng ${...}

Ví dụ cần tránh cho dữ liệu người dùng:

```xml
<select id="findIdsByName" resultType="long">
    SELECT id
    FROM customers
    WHERE display_name = '${name}'
</select>
```

Với cùng đầu vào, văn bản SQL có thể thành:

```sql
SELECT id
FROM customers
WHERE display_name = 'O'Brien'
```

Câu SQL này không biểu diễn đúng tên theo ý định vì dấu nháy trong dữ liệu đã tham gia cú pháp. Với đầu vào được tạo có chủ đích, rủi ro không chỉ là lỗi cú pháp mà còn là thay đổi ý nghĩa điều kiện SQL.

### 2.3. Bảng đối chiếu

| Khía cạnh | `#{...}` | `${...}` trong SQL |
| --- | --- | --- |
| Kết quả tạo SQL thông thường | Placeholder `?` và parameter mapping | Văn bản đã được chèn vào SQL |
| Cách đưa giá trị xuống JDBC | Bind bằng TypeHandler phù hợp | Không tự bind giá trị đã chèn |
| Dấu nháy đơn trong giá trị | Được xử lý theo cơ chế tham số | Có thể trở thành cú pháp SQL |
| Số, chuỗi, thời gian, null | Có cơ chế chuyển kiểu JDBC | Văn bản phải tự hợp lệ trong vị trí SQL đó |
| Dữ liệu người dùng | Lựa chọn phù hợp cho vị trí giá trị | Không dùng trực tiếp |
| Tên bảng/cột, hướng sắp xếp | Không thay thế được định danh theo ý nghĩa mong muốn | Có thể tạo cú pháp nhưng cần nguồn tin cậy, giới hạn rõ |

## 3. Vì sao bind ngăn dữ liệu trở thành cú pháp?

Luồng truy vấn dùng tham số:

```mermaid
flowchart TD
    A[SQL do lập trình viên định nghĩa] --> B[SQL có placeholder]
    C[Giá trị Java] --> D[ParameterHandler và TypeHandler]
    B --> E[PreparedStatement]
    D --> E
    E --> F[Cơ sở dữ liệu thực thi cấu trúc SQL với các giá trị]
```

Caller cung cấp dữ liệu cho các vị trí mà SQL đã định nghĩa. Một chuỗi như:

```text
x' OR '1'='1
```

khi được bind vào phép so sánh tên vẫn là một giá trị chuỗi cần tìm. Nó không tự thêm một toán tử OR vào điều kiện SQL.

Nếu dùng `${...}` để ghép vào một SQL string literal, chuỗi đó có thể làm văn bản trở thành một điều kiện khác với ý định ban đầu. Đặt thêm dấu nháy quanh `${...}` không biến thay thế văn bản thành bind.

Không cần tự thay mọi dấu `'` thành `''` trước khi truyền một giá trị đã bind. Làm vậy có thể đổi dữ liệu cần tìm hoặc dữ liệu được lưu. Escape string literal cho SQL nối chuỗi và bind tham số là hai cơ chế khác nhau.

Giá trị được bind an toàn cho vị trí đó cũng không làm toàn bộ truy vấn tự an toàn nếu chỗ khác còn dùng `${...}` cho đầu vào tùy ý. Phải xem xét mọi phần cấu trúc SQL do dữ liệu bên ngoài tác động.

## 4. Giá trị và định danh SQL không thể hoán đổi

### 4.1. Các vị trí thường dùng bind

```xml
WHERE id = #{id}
AND status = #{status}
AND total_amount &gt;= #{minTotal}
LIMIT #{limit}
```

Ví dụ LIMIT cần phù hợp cú pháp và khả năng bind của hệ quản trị đang dùng; các ví dụ hoàn chỉnh phía sau dùng PostgreSQL.

### 4.2. Tên cột không phải một giá trị chuỗi

Mục tiêu sắp xếp theo cột giá:

```sql
ORDER BY price DESC
```

Nếu viết:

```xml
ORDER BY #{columnName}
```

thì placeholder đại diện một giá trị được bind. Nó không yêu cầu JDBC biến chuỗi `price` thành tên cột. Tùy cơ sở dữ liệu/vị trí, câu lệnh có thể bị từ chối hoặc mang ngữ nghĩa khác, chẳng hạn sắp xếp theo một biểu thức hằng.

Tương tự, các cú pháp sau không phải cách bind tên bảng hoặc hướng sắp xếp:

```xml
FROM #{tableName}
ORDER BY price #{direction}
```

### 4.3. Cách giải quyết phù hợp

Dùng các nhánh SQL cố định:

```xml
<choose>
    <when test="sortCode == 'PRICE_ASC'">
        ORDER BY price ASC, id ASC
    </when>
    <when test="sortCode == 'PRICE_DESC'">
        ORDER BY price DESC, id ASC
    </when>
    <otherwise>
        ORDER BY id ASC
    </otherwise>
</choose>
```

Caller chọn một mã nghiệp vụ trong tập được hỗ trợ. Chính ứng dụng định nghĩa các đoạn SQL được phép xuất hiện.

Không coi một biểu thức chính quy chỉ cho chữ và dấu gạch dưới là toàn bộ cơ chế kiểm soát: một tên bảng hợp lệ về cú pháp vẫn có thể là tài nguyên mà caller không được phép truy cập. Cần cả danh sách cho phép và quy tắc quyền truy cập phù hợp.

## 5. Bind tham số không thay thế validation

Một giá trị có thể được bind đúng kỹ thuật nhưng vẫn sai nghiệp vụ:

- `quantity = -10` không phải số lượng mua hợp lệ.
- `limit = 100000000` có thể gây tải rất lớn dù không có SQL injection.
- `tenantId` không thuộc quyền truy cập của caller vẫn là dữ liệu sai phạm vi.
- Trạng thái ngoài tập được hỗ trợ có thể làm chức năng trả kết quả không mong muốn.

Vì vậy, cần kết hợp:

```text
kiểm tra và chuẩn hóa đầu vào
    → chọn cấu trúc SQL được phép
        → bind các giá trị
            → kiểm chứng kết quả và phạm vi dữ liệu
```

MyBatis không suy luận các quy tắc đó từ tên tham số. Giao dịch, cache hoặc Spring Boot cũng không tự bổ sung validation bị thiếu.

## 6. Ví dụ đầy đủ: tìm sản phẩm và sắp xếp có kiểm soát

Ví dụ dùng PostgreSQL, trả về mã sản phẩm để tập trung vào tham số thay vì mô hình đối tượng phức tạp.

### 6.1. Lược đồ và dữ liệu thử

```sql
CREATE TABLE product_catalog (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0)
);

INSERT INTO product_catalog (id, tenant_id, product_name, price)
VALUES
    (101, 10, '50% off', 99000.00),
    (102, 10, 'O''Brien notebook', 120000.00),
    (201, 20, '50% off', 88000.00);
```

Dùng cơ sở dữ liệu thử riêng; script giả định bảng chưa tồn tại. Dấu nháy trong SQL literal `O''Brien` được viết theo cú pháp của script. Khi ứng dụng truyền chuỗi qua bind, caller dùng giá trị Java tự nhiên `O'Brien`, không tự thêm một dấu nháy nữa.

### 6.2. Mapper interface

```java
package example.mybatis;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductSearchMapper {
    List<Long> findIds(
            @Param("tenantId") long tenantId,
            @Param("namePattern") String namePattern,
            @Param("minPrice") BigDecimal minPrice,
            @Param("sortCode") String sortCode,
            @Param("limit") int limit);
}
```

### 6.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.ProductSearchMapper">
    <select id="findIds" resultType="long">
        SELECT id
        FROM product_catalog
        WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
        <if test="namePattern != null">
            AND product_name LIKE #{namePattern,jdbcType=VARCHAR} ESCAPE '!'
        </if>
        <if test="minPrice != null">
            AND price &gt;= #{minPrice,jdbcType=NUMERIC}
        </if>
        <choose>
            <when test="sortCode == 'PRICE_ASC'">
                ORDER BY price ASC, id ASC
            </when>
            <when test="sortCode == 'PRICE_DESC'">
                ORDER BY price DESC, id ASC
            </when>
            <otherwise>
                ORDER BY id ASC
            </otherwise>
        </choose>
        LIMIT #{limit,jdbcType=INTEGER}
    </select>
</mapper>
```

Các điều kiện nhận giá trị dùng bind. Nhánh sắp xếp chỉ chèn các từ khóa/cột đã có sẵn trong mã XML. Điều kiện tenant không bị đặt trong nhánh tùy chọn.

### 6.4. Lớp gọi kiểm tra và tạo mẫu LIKE

```java
package example.mybatis;

import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ProductSearchService {
    public enum SortOrder {
        ID_ASC, PRICE_ASC, PRICE_DESC
    }

    private final SqlSessionFactory factory;

    public ProductSearchService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    public List<Long> searchIds(
            long tenantId,
            String keyword,
            BigDecimal minPrice,
            SortOrder sortOrder,
            int limit) {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("tenantId phải dương");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit phải nằm trong 1..100");
        }
        if (minPrice != null && minPrice.signum() < 0) {
            throw new IllegalArgumentException("minPrice không được âm");
        }
        Objects.requireNonNull(sortOrder, "sortOrder");
        String pattern = literalContainsPattern(keyword);
        try (SqlSession session = factory.openSession()) {
            ProductSearchMapper mapper =
                    session.getMapper(ProductSearchMapper.class);
            return mapper.findIds(
                    tenantId, pattern, minPrice, sortOrder.name(), limit);
        }
    }

    private static String literalContainsPattern(String keyword) {
        if (keyword == null) {
            return null;
        }
        if (keyword.isEmpty()) {
            throw new IllegalArgumentException("Từ khóa không được rỗng");
        }
        String escaped = keyword
                .replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
        return "%" + escaped + "%";
    }
}
```

Factory phải được dựng với DataSource phù hợp và đăng ký Mapper XML trên classpath. Giới hạn 100 là hợp đồng ví dụ, không phải mặc định MyBatis.

Mã tenant cần lấy từ ngữ cảnh tin cậy của ứng dụng. Kiểm tra số dương không thay thế kiểm tra quyền truy cập tenant đó.

### 6.5. SQL và tham số của một lần tìm kiếm

Với tenant 10, keyword `50%`, không có giá tối thiểu, sắp xếp `ID_ASC`, giới hạn 20:

```sql
SELECT id
FROM product_catalog
WHERE tenant_id = ?
  AND product_name LIKE ? ESCAPE '!'
ORDER BY id ASC
LIMIT ?
```

```text
tham số 1 = 10
tham số 2 = %50!%%
tham số 3 = 20
```

`!%` trong mẫu là dấu phần trăm literal vì SQL đã khai báo escape character `!`; hai dấu `%` bao ngoài cung cấp ngữ nghĩa chứa chuỗi. Với dữ liệu mẫu, kết quả thuộc tenant 10 là mã `101`, không gồm mã `201` của tenant 20.

## 7. LIKE: bind an toàn không có nghĩa wildcard bị vô hiệu hóa

Đây là hai vấn đề khác nhau:

1. **SQL injection:** dữ liệu có trở thành cấu trúc SQL không?
2. **Ngữ nghĩa mẫu LIKE:** `%` và `_` trong giá trị có được hiểu là wildcard không?

Nếu viết:

```xml
AND product_name LIKE #{pattern}
```

và bind `pattern = "%"`, truy vấn có thể khớp rất nhiều chuỗi. Nó vẫn có thể bind an toàn về SQL injection; kết quả rộng là do ngữ nghĩa LIKE.

### Tìm kiếm có wildcard do ứng dụng cho phép

Ứng dụng có thể chủ đích cho caller cung cấp một mẫu tìm kiếm. Khi đó cần công bố rõ hợp đồng và giới hạn chi phí phù hợp.

### Tìm kiếm chuỗi literal

Nếu người dùng nhập `%` và muốn tìm đúng ký tự phần trăm, cần escape wildcard theo cú pháp cơ sở dữ liệu. Ví dụ ở phần trước dùng ký tự escape `!` và thay thế theo thứ tự để không làm escape character mới bị xử lý sai.

Không sửa vấn đề wildcard bằng cách chuyển sang:

```xml
LIKE '%${keyword}%'
```

Cách đó quay lại thay thế văn bản SQL và có rủi ro injection.

### Không đặt placeholder bind trong SQL string literal

Cách sau không đúng cho mục tiêu ghép mẫu:

```xml
LIKE '%#{keyword}%'
```

Placeholder được MyBatis xử lý không nên bị bọc trong string literal để tạo mẫu theo cách này. Tạo đầy đủ giá trị pattern ở Java, bằng `<bind>` hoặc bằng biểu thức SQL phù hợp rồi bind dữ liệu đúng vị trí.

Một mẫu tìm kiếm bắt đầu bằng `%` có thể ảnh hưởng khả năng sử dụng chỉ mục thông thường. Bind đúng không tự bảo đảm truy vấn nhanh; vẫn cần đo trên dữ liệu đại diện và xem kế hoạch thực thi.

## 8. SQL động và bind là hai công việc liên tiếp

Ví dụ:

```xml
<if test="minPrice != null">
    AND price &gt;= #{minPrice}
</if>
```

`test` là biểu thức để quyết định có sinh đoạn SQL hay không. Nó không dùng cú pháp `#{...}` để thực hiện phép kiểm tra.

Sau khi nhánh được chọn, MyBatis có SQL cùng các parameter mapping tương ứng. ParameterHandler và TypeHandler xử lý bind giá trị cho các vị trí đó.

```text
Chọn nhánh SQL động
    → tạo SQL và danh sách tham số
        → bind giá trị
            → thực thi
```

Có thể tạo biến pattern bằng `<bind>` trong SQL động, ví dụ một chức năng chủ ý cho phép wildcard:

```xml
<bind name="pattern" value="'%' + keyword + '%'"/>
SELECT id
FROM product_catalog
WHERE product_name LIKE #{pattern}
```

Ví dụ này giả định keyword không null theo hợp đồng và vẫn giữ ngữ nghĩa wildcard có trong đầu vào. Nếu cần tìm literal, áp dụng quy tắc escape phù hợp như phần trước.

Tên biến pattern không làm `${pattern}` an toàn. Giá trị biến tạo ra vẫn cần được dùng theo cơ chế bind khi nó là dữ liệu.

## 9. Null, jdbcType và TypeHandler

### 9.1. Null cần đúng ngữ nghĩa SQL

```xml
WHERE category_code = #{categoryCode,jdbcType=VARCHAR}
```

Khai báo kiểu JDBC có thể giúp bind null theo yêu cầu driver, nhưng không biến điều kiện thành `category_code IS NULL`.

Nếu null có nghĩa “bỏ bộ lọc”, dùng SQL động để bỏ điều kiện. Nếu null có nghĩa “tìm các dòng có cột NULL”, viết nhánh `IS NULL` có chủ đích.

### 9.2. Không dùng ${...} để tránh lỗi kiểu

Nếu bind một giá trị gây lỗi kiểu, kiểm tra:

- Kiểu Java thật của tham số.
- Kiểu cột và khả năng chuyển đổi của driver.
- `jdbcType`, `javaType` và TypeHandler nếu đã cấu hình.
- Quy tắc parse/validation ở tầng đầu vào.

Đổi sang `${...}` có thể làm câu SQL tình cờ chạy vì giá trị đã trở thành literal/cú pháp khác, nhưng đồng thời thay đổi hợp đồng và tạo rủi ro. Đó không phải cách sửa nền tảng cho lỗi chuyển kiểu.

### 9.3. Dữ liệu không phải lúc nào cũng là String

Dùng `BigDecimal` cho giá trị tiền theo hợp đồng dữ liệu phù hợp, dùng kiểu thời gian có ý nghĩa rõ và thiết kế TypeHandler cho kiểu nghiệp vụ khi cần.

Bind không yêu cầu caller tự định dạng mọi giá trị thành chuỗi SQL. Việc ép mọi đầu vào sang String làm mất thông tin kiểu và đẩy nhiều việc suy luận sang driver/cơ sở dữ liệu.

## 10. Khi nào thay thế văn bản có thể được dùng có kiểm soát?

`${...}` có thể có vai trò khi cần đưa một thành phần cú pháp từ nguồn tin cậy vào SQL. Điều kiện quan trọng là nguồn giá trị bị giới hạn bởi ứng dụng, không phải văn bản SQL tùy ý do người dùng cung cấp.

Ví dụ enum nội bộ chỉ có các đoạn sắp xếp cố định:

```java
public enum TrustedSort {
    ID_ASC("id ASC"),
    NAME_ASC("product_name ASC, id ASC");

    private final String sql;

    TrustedSort(String sql) {
        this.sql = sql;
    }

    public String getSql() {
        return sql;
    }
}
```

Giả sử Mapper nhận `@Param("sort") TrustedSort sort`, kiểm tra sort không null và SQL có thể dùng:

```xml
ORDER BY ${sort.sql}
```

Giá trị được thay chỉ đến từ các hằng enum do mã ứng dụng định nghĩa. Nếu đầu vào HTTP là một mã như `NAME_ASC`, tầng đầu vào cần ánh xạ mã đó sang enum hoặc từ chối mã lạ; không tạo một DTO chứa trường `sql` rồi cho client tự điền.

Dù có thể làm như trên, với vài lựa chọn đơn giản, `<choose>` thường giúp tập SQL được phép xuất hiện trực tiếp trong Mapper và dễ rà soát hơn.

Với tên bảng hoặc schema động, cần kiểm soát cả tên hợp lệ và quyền dùng tài nguyên. Nếu các truy vấn thuộc những phạm vi nghiệp vụ khác nhau, các statement riêng có thể rõ ràng hơn một statement chấp nhận tên bảng từ bên ngoài.

## 11. ${...} trong cấu hình và trong SQL không có cùng ngữ cảnh

Trong cấu hình MyBatis có thể thấy:

```xml
<property name="url" value="${db.url}"/>
<property name="username" value="${db.username}"/>
```

Đây là thay placeholder cấu hình từ nguồn thuộc tính được cấp khi khởi tạo. Nó không phải bind một tham số truy vấn và cũng không tự là một lỗi SQL injection.

Trong SQL:

```xml
WHERE product_name = '${name}'
```

`${name}` tham gia tạo văn bản câu lệnh và cần được đánh giá theo nguồn dữ liệu cùng vị trí cú pháp đó.

Ngoài ra, một số SQL fragment tái sử dụng có thể dùng thuộc tính alias cố định khi include. Nếu alias do lập trình viên khai báo trong mẫu SQL, đó là một nguồn khác với đầu vào tự do từ request.

Khi rà soát `${...}`, cần hỏi:

1. Nó nằm ở cấu hình, SQL fragment hay SQL của lần gọi?
2. Giá trị đến từ đâu?
3. Ai có thể thay đổi giá trị đó?
4. Nếu nó trở thành cú pháp SQL, tập giá trị cho phép và phạm vi truy cập đã được giới hạn ra sao?

Không kết luận theo ký hiệu đơn lẻ mà bỏ qua ngữ cảnh. Tuy nhiên, `${...}` nhận trực tiếp dữ liệu người dùng trong SQL là dấu hiệu cần xử lý ngay trong thiết kế truy vấn.

## 12. PreparedStatement không bảo đảm mọi tối ưu tự xảy ra

Bind có thể giữ hình dạng SQL ổn định khi chỉ thay giá trị. Điều đó có thể thuận lợi cho cơ chế chuẩn bị và tái sử dụng ở các tầng, nhưng không nên suy ra:

- Mọi driver đều tạo server-side prepared statement ngay từ lần đầu.
- Mọi câu SQL cùng hình dạng đều được dùng một kế hoạch tối ưu duy nhất.
- SIMPLE, REUSE và BATCH có cùng vòng đời statement.
- Mọi truy vấn được bind đều nhanh.

Khả năng prepare, plan cache, batch và tối ưu phụ thuộc driver, cấu hình và cơ sở dữ liệu. Chọn bind trước hết để thể hiện đúng hợp đồng dữ liệu và tránh biến giá trị thành cú pháp.

SQL động vẫn có thể tạo nhiều hình dạng câu lệnh, chẳng hạn có hoặc không có bộ lọc. Dùng `#{...}` không làm mọi nhánh trở thành một chuỗi SQL giống nhau.

Cache kết quả của MyBatis cũng không chỉ dựa trên việc SQL có cùng placeholder. Giá trị tham số là một phần quan trọng của ngữ cảnh nhận diện truy vấn; không được giả định hai tenant có thể dùng chung kết quả chỉ vì mẫu SQL giống nhau.

## 13. Giới hạn bảo vệ và những lỗi nằm ngoài bind

Một truy vấn dùng bind vẫn có thể sai vì:

- Thiếu điều kiện tenant hoặc điều kiện phân quyền.
- WHERE quá rộng do nhánh SQL động bị bỏ.
- JOIN sai làm lặp hoặc mất dữ liệu.
- Cập nhật nhiều bước không có ranh giới giao dịch phù hợp.
- Cho phép một kích thước trang hoặc danh sách đầu vào quá lớn.
- Đưa dữ liệu đã lưu vào một câu SQL nối chuỗi ở một đường thực thi khác.

Đặc biệt, dữ liệu được lưu trước đó không tự trở thành nguồn đáng tin cậy để chèn bằng `${...}`. Nếu một chuỗi ban đầu đến từ người dùng, việc nó đã nằm trong cơ sở dữ liệu không thay đổi bản chất đó.

MyBatis cũng không làm `#{...}` hoạt động như bind cho mọi loại statement bất kể cấu hình. Các ví dụ trong bài dùng đường `PREPARED` thông thường. Không chuyển sang `statementType="STATEMENT"` rồi mong cơ chế tham số vị trí của PreparedStatement tiếp tục hoạt động nguyên vẹn.

## 14. Kiểm thử với dữ liệu khó và SQL thực tế

Ma trận thử cho ví dụ sản phẩm:

| Đầu vào | Điều cần kiểm chứng |
| --- | --- |
| Tên có dấu nháy như `O'Brien` | Bind đúng, không tự thêm dấu nháy vào giá trị Java |
| Chuỗi giống một phần cú pháp SQL | Được xử lý như dữ liệu, không mở rộng điều kiện |
| Keyword chứa `%`, `_`, `!` | Đúng ngữ nghĩa literal của helper và ESCAPE |
| Keyword null | Bỏ bộ lọc tên theo hợp đồng |
| Keyword rỗng | Bị từ chối theo quy tắc của ví dụ |
| Mã sort ngoài tập cho phép | Bị từ chối ở tầng chuyển đổi đầu vào |
| Tenant khác | Không đọc được dòng ngoài điều kiện tenant của truy vấn |
| Giá tối thiểu âm | Bị từ chối trước khi gọi Mapper |
| Không có dòng phù hợp | Trả danh sách rỗng theo hợp đồng truy vấn danh sách |

Có thể quan sát BoundSql hoặc log ở môi trường thử để đối chiếu:

```text
SQL có placeholder
    + tên/thứ tự parameter mapping
    + kiểu và giá trị thử đã được phép ghi nhận
```

Một dòng log trình bày SQL đã ghép giá trị chỉ là cách hiển thị. Nó không chứng minh driver thực thi bằng đúng chuỗi đã hiển thị. Muốn đánh giá bind, cần nhìn cả SQL và thông tin tham số.

Không ghi dữ liệu nhạy cảm chỉ để chứng minh prepared statement đang hoạt động. Dùng bộ dữ liệu thử đã biết và kiểm tra kết quả cụ thể.

Kiểm thử chỉ mock Mapper không kiểm tra được `${...}` trong XML hay cách bind thật. Cần kiểm thử tích hợp MyBatis với cơ sở dữ liệu phù hợp, đặc biệt với LIKE, ESCAPE và cú pháp phân trang.

## 15. Quy trình sửa một truy vấn đang dùng thay thế chuỗi

1. Xác định tất cả vị trí `${...}` và nguồn giá trị của từng vị trí.
2. Nếu vị trí là giá trị dữ liệu, đổi sang `#{...}` và bỏ cách bọc nháy/nối chuỗi cũ không phù hợp.
3. Khôi phục kiểu Java đúng, validation và TypeHandler cần thiết.
4. Nếu vị trí là tên cột, bảng hoặc hướng sắp xếp, chọn nhánh cố định hoặc ánh xạ qua danh sách cho phép.
5. Kiểm tra riêng ngữ nghĩa LIKE, IN, NULL và các phần SQL động liên quan.
6. Đối chiếu điều kiện phạm vi dữ liệu, không chỉ sự vắng mặt của lỗi cú pháp.
7. Thử dữ liệu có dấu nháy, wildcard và đầu vào không hợp lệ.
8. Kiểm tra kết quả và đo lại khi thay đổi ảnh hưởng hình dạng SQL hoặc kế hoạch thực thi.

Với `IN`, một giá trị chuỗi `"1,2,3"` được bind không tự trở thành ba phần tử. Dùng danh sách với `<foreach>` để tạo đúng số placeholder, đồng thời quy định rõ danh sách null hoặc rỗng.

Không dùng thay thế chuỗi làm cách tạm sửa lỗi tên tham số. Nếu SQL yêu cầu `#{filters.status}` nhưng caller chỉ có một cấu trúc khác, sửa hợp đồng tên và cấu trúc đầu vào.

## 16. Bài thực hành và câu hỏi tự kiểm tra

Trong dự án thử riêng:

1. Hoàn thành truy vấn tìm tên bằng bind và xác minh tên có dấu nháy.
2. Đối chiếu SQL có placeholder với ví dụ thay thế văn bản; không đưa truy vấn không an toàn vào môi trường thật.
3. Thêm sắp xếp theo các nhánh cố định và từ chối mã sort lạ.
4. Thử tìm literal `%`, `_`, `!` với PostgreSQL và helper pattern của ví dụ.
5. Kiểm tra tenant, null và giới hạn số dòng.
6. Nếu dùng enum thay thế văn bản cho cấu trúc, chứng minh giá trị SQL chỉ có thể đến từ tập hằng nội bộ.

Trả lời được các câu hỏi sau trước khi hoàn tất:

- `#{...}` tạo ra những thông tin nào ngoài chuỗi SQL có dấu hỏi?
- Vì sao đặt nháy quanh `${...}` không ngăn SQL injection?
- Vì sao `ORDER BY #{columnName}` không tương đương chọn một cột theo tên?
- Bind an toàn khác escape wildcard LIKE thế nào?
- `jdbcType` có thay đổi phép so sánh null thành IS NULL không?
- Khi nào một `${...}` cấu hình khác với `${...}` nhận dữ liệu request trong SQL?
- Vì sao prepared statement không thay thế validation hoặc điều kiện phân quyền?
- Kiểm thử nào chứng minh được dữ liệu vẫn là dữ liệu thay vì trở thành cấu trúc SQL?

Hợp đồng cần giữ là dùng bind cho giá trị và để ứng dụng kiểm soát cấu trúc SQL. Kết hợp nguyên tắc đó với kiểu Java rõ ràng, SQL động có chủ đích và kiểm thử dữ liệu giúp MyBatis ánh xạ tham số nhất quán khi mở rộng sang resultMap, TypeHandler, giao dịch, cache, batch và Spring Boot.