# Phân biệt JDBC batch với INSERT nhiều hàng

JDBC batch và `INSERT` nhiều hàng đều có thể giúp ghi nhiều bản ghi hiệu quả hơn, nhưng chúng tác động ở hai tầng khác nhau. JDBC batch gom các lần thực thi thông qua API JDBC; `INSERT` nhiều hàng biểu diễn nhiều bộ giá trị ngay trong **một câu SQL**.

Trong MyBatis, `ExecutorType.BATCH` là cách dùng cơ chế batch của JDBC. Một XML có `<foreach>` tạo `VALUES (...), (...)` lại là cách dựng một statement nhiều hàng và có thể chạy bằng executor `SIMPLE`. Chỉ nhìn thấy nhiều phần tử đầu vào chưa đủ để kết luận đang dùng loại nào.

## 1. Hai mô hình nền tảng

### JDBC batch

SQL chuẩn bị có một bộ placeholder:

```sql
INSERT INTO product_import (id, tenant_id, sku, display_name)
VALUES (?, ?, ?, ?)
```

Ứng dụng gán nhiều bộ tham số và đưa vào batch:

```text
Tham số hàng 1 -> addBatch
Tham số hàng 2 -> addBatch
Tham số hàng 3 -> addBatch
               -> executeBatch
```

### INSERT nhiều hàng

Ứng dụng tạo một statement có nhiều bộ placeholder:

```sql
INSERT INTO product_import (id, tenant_id, sku, display_name)
VALUES (?, ?, ?, ?),
       (?, ?, ?, ?),
       (?, ?, ?, ?)
```

Đây là một lần thực thi SQL chứa ba hàng. Không cần gọi `addBatch` chỉ vì câu lệnh có nhiều bộ VALUES.

| Khía cạnh | JDBC batch | INSERT nhiều hàng |
|---|---|---|
| Tầng biểu đạt chính | API JDBC và executor | Cú pháp SQL |
| SQL mẫu | Thường một hàng cho mỗi lần bind trong ví dụ phổ biến | Một statement chứa nhiều bộ VALUES |
| Gọi Mapper thường gặp | Gọi phương thức một hàng nhiều lần | Gọi phương thức nhận danh sách một lần |
| Executor MyBatis | `BATCH` khi muốn MyBatis gom lệnh | Có thể dùng `SIMPLE` |
| Placeholder trong mẫu N hàng, K cột | SQL mẫu K placeholder, N bộ tham số batch | Một statement khoảng N × K placeholder |
| Nhận kết quả | Kết quả batch sau flush/thực thi | Kết quả của một statement |

Bảng mô tả mô hình ở phía ứng dụng. Driver có thể tối ưu cách gửi xuống server, nên nó không phải lời khẳng định về số packet hoặc số lượt trao đổi mạng cuối cùng.

## 2. Driver có thể rewrite batch thành SQL nhiều hàng

Một JDBC driver có thể biến một batch các INSERT phù hợp thành dạng multi-values khi gửi tới database. Khi đó:

```text
API ứng dụng: JDBC batch
Cách driver gửi đi: có thể là INSERT nhiều hàng hoặc cách tối ưu khác
```

Ví dụ MySQL Connector/J có tùy chọn `rewriteBatchedStatements` liên quan việc rewrite các prepared INSERT/REPLACE khi thực hiện batch. Khả năng rewrite, generated keys và update counts có điều kiện cụ thể; xem [tài liệu Connector/J](https://dev.mysql.com/doc/connector-j/en/connector-j-connp-props-performance-extensions.html).

Vì vậy, không nên xem hai khái niệm là hai cơ chế mạng hoàn toàn tách biệt. Điều cần phân biệt trước là API nào đang dùng, hợp đồng kết quả ở đâu và ai quyết định hình dạng SQL.

Cũng không mặc định một lần flush luôn tương đương đúng một round trip. Driver, loại statement, kích thước dữ liệu, giới hạn giao thức và cấu hình đều có thể ảnh hưởng.

## 3. Một bộ Mapper dùng để so sánh

Giả sử bảng:

```sql
CREATE TABLE product_import (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(100) NOT NULL,
    display_name VARCHAR(200)
);
```

Ví dụ dùng id do ứng dụng cung cấp để chưa phải phụ thuộc cơ chế trả khóa sinh. Với Java 17:

```java
package com.example.imports;

public record ProductRow(Long id, Long tenantId, String sku, String displayName) {
}
```

Mapper:

```java
package com.example.imports;

import java.util.List;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    @Insert({
        "INSERT INTO product_import (id, tenant_id, sku, display_name)",
        "VALUES (#{row.id}, #{row.tenantId}, #{row.sku},",
        "        #{row.displayName,jdbcType=VARCHAR})"
    })
    int insertOne(@Param("row") ProductRow row);

    int insertMany(@Param("rows") List<ProductRow> rows);
}
```

`insertOne` có SQL trong annotation. `insertMany` được định nghĩa riêng trong XML cùng namespace, không khai báo trùng statement `insertOne`.

Đầu vào thực tế cần được kiểm tra id, tenant, SKU, kích thước chuỗi và quyền thao tác trước hoặc trong quy trình nghiệp vụ thích hợp. Các đoạn tiếp theo giả định dữ liệu hợp lệ và Mapper đã được đăng ký.

## 4. Cách thứ nhất: gọi insertOne qua ExecutorType.BATCH

```java
import java.util.List;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

public void insertUsingJdbcBatch(List<ProductRow> rows) {
    if (rows == null || rows.isEmpty()) {
        return;
    }

    try (SqlSession session = sqlSessionFactory.openSession(ExecutorType.BATCH, false)) {
        try {
            ProductMapper mapper = session.getMapper(ProductMapper.class);
            int pending = 0;

            for (ProductRow row : rows) {
                mapper.insertOne(row); // Không dùng số trả ngay làm update count thật.
                pending++;
                if (pending == 500) {
                    verifyPlainInsertBatch(session.flushStatements());
                    pending = 0;
                }
            }
            if (pending > 0) {
                verifyPlainInsertBatch(session.flushStatements());
            }
            session.commit();
        } catch (RuntimeException | Error failure) {
            try {
                session.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
```

Đoạn mã nằm trong thành phần có `sqlSessionFactory` được cung cấp. Số `500` chỉ là ví dụ để tạo các đợt flush, không phải giá trị tối ưu chung cho mọi hệ thống.

Ở executor BATCH, lời gọi ghi đưa công việc vào batch và trả một giá trị đánh dấu nội bộ thay vì số hàng đã được database xử lý. Vì thế, không viết:

```java
int rows = mapper.insertOne(row);
if (rows != 1) {
    // Kết luận thất bại ngay tại đây là sai với hợp đồng BATCH.
}
```

Phải lấy kết quả tại bước flush/thực thi thích hợp. Cách MyBatis nhóm và thực thi batch được thể hiện trong [BatchExecutor](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/BatchExecutor.html).

## 5. Đọc update counts của JDBC batch

Ví dụ kiểm tra tối giản cho batch gồm các plain INSERT một hàng:

```java
import java.sql.Statement;
import java.util.List;
import org.apache.ibatis.executor.BatchResult;

private static void verifyPlainInsertBatch(List<BatchResult> results) {
    for (BatchResult result : results) {
        for (int count : result.getUpdateCounts()) {
            if (count == Statement.EXECUTE_FAILED) {
                throw new IllegalStateException("Một lệnh batch được báo là thất bại");
            }
            if (count == Statement.SUCCESS_NO_INFO) {
                continue; // Thành công nhưng driver không cung cấp số dòng chính xác.
            }
            if (count != 1) {
                throw new IllegalStateException("Update count không phù hợp plain INSERT: " + count);
            }
        }
    }
}
```

`SUCCESS_NO_INFO` không được cộng như một số âm vào tổng bản ghi. Nó có nghĩa statement thực thi thành công nhưng không có số dòng chính xác. Nếu nghiệp vụ cần chứng minh cardinality từng thao tác, phải kiểm chứng khả năng driver hoặc dùng cách xác nhận kết quả phù hợp; helper này không biến “không biết count” thành bằng chứng “chính xác một dòng”.

Khi một lệnh batch lỗi, driver có thể dừng hoặc tiếp tục theo khả năng của nó; exception cùng mảng update counts không phải lúc nào cũng có cùng hình dạng. Các hằng và hợp đồng JDBC được mô tả trong [API Statement](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html).

Với upsert, IGNORE, trigger hoặc loại SQL khác, ý nghĩa số dòng còn có thể khác plain INSERT. Không dùng nguyên helper trên như một bộ kiểm tra chung cho mọi thao tác.

## 6. Cách thứ hai: tạo một INSERT nhiều hàng bằng foreach

XML cho `insertMany`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.imports.ProductMapper">
    <insert id="insertMany">
        INSERT INTO product_import (id, tenant_id, sku, display_name)
        VALUES
        <foreach collection="rows" item="row" separator=",">
            (#{row.id}, #{row.tenantId}, #{row.sku},
             #{row.displayName,jdbcType=VARCHAR})
        </foreach>
    </insert>
</mapper>
```

Lời gọi bằng executor thông thường:

```java
public void insertUsingMultiRowSql(List<ProductRow> rows) {
    if (rows == null || rows.isEmpty()) {
        return;
    }

    try (SqlSession session = sqlSessionFactory.openSession(ExecutorType.SIMPLE, false)) {
        try {
            ProductMapper mapper = session.getMapper(ProductMapper.class);
            int inserted = mapper.insertMany(rows);
            if (inserted != rows.size()) {
                throw new IllegalStateException("Số dòng chèn không phù hợp");
            }
            session.commit();
        } catch (RuntimeException | Error failure) {
            try {
                session.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
```

Kiểm tra số dòng này giả định database/driver và plain INSERT báo tổng dòng như hợp đồng đang dùng. Nó không áp nguyên cho mọi biến thể xung đột hoặc statement đặc thù.

Trong cách này, `<foreach>` tạo nhiều bộ VALUES trong một SQL. Nó không gọi `addBatch` cho mỗi phần tử. Mỗi `#{...}` vẫn là một giá trị bind, không nối dữ liệu thô vào chuỗi. Ví dụ multi-row INSERT cũng được mô tả trong [tài liệu Mapper XML](https://mybatis.org/mybatis-3/sqlmap-xml.html#insert-update-and-delete).

Tập rỗng cần được xử lý trước, vì nếu không có bộ VALUES thì statement không hợp lệ. Một `List` lớn cũng không nên được đưa vào một statement vô hạn chỉ vì Mapper nhận collection.

## 7. Kích thước SQL và số bind parameter tăng khác nhau

Giả sử mỗi hàng có bốn giá trị bind:

| Số hàng | Một INSERT nhiều hàng | JDBC batch với mẫu một hàng |
|---|---|---|
| 10 | Khoảng 40 placeholder trong statement | Mẫu 4 placeholder, 10 bộ tham số |
| 1.000 | Khoảng 4.000 placeholder | Mẫu 4 placeholder, 1.000 bộ tham số |
| 10.000 | Khoảng 40.000 placeholder | Mẫu 4 placeholder, 10.000 bộ tham số |

JDBC batch vẫn cần bộ nhớ để giữ dữ liệu tham số, trạng thái driver và các đối tượng liên quan. Nó không có chi phí bằng không chỉ vì SQL mẫu ngắn. Driver rewrite cũng có thể gom các bộ tham số thành những statement lớn hơn.

INSERT nhiều hàng dễ chạm giới hạn số tham số, kích thước statement, packet hoặc số hàng theo database. SQL cũng đổi hình dạng khi số hàng thay đổi, có thể ảnh hưởng tái sử dụng statement.

Hãy chọn kích thước theo độ rộng dữ liệu, giới hạn database/driver, độ trễ mạng và đo đạc. Thư viện MyBatis Dynamic SQL cũng phân biệt multi-row insert và batch insert, đồng thời nêu chi phí số lượng tham số trong [tài liệu INSERT](https://mybatis.org/mybatis-dynamic-sql/docs/insert.html).

## 8. Batch cần SQL và thứ tự gọi phù hợp để gom hiệu quả

MyBatis BATCH nhóm các lời gọi liên tiếp khi SQL cùng mapped statement phù hợp. Không nên giả định nó tự sắp xếp lại toàn bộ công việc theo SQL trên mọi vị trí trong danh sách.

```text
A, A, A -> Có thể tạo một nhóm batch phù hợp.
A, B, A -> Không mặc nhiên được gom thành một nhóm A duy nhất.
```

SQL động thay đổi tập cột cũng tạo các hình dạng khác nhau:

```sql
INSERT INTO product_import (id, sku) VALUES (?, ?)
```

```sql
INSERT INTO product_import (id, sku, display_name) VALUES (?, ?, ?)
```

Các hình dạng đó không phải cùng SQL mẫu dù đều là thao tác chèn sản phẩm. Có thể nhóm dữ liệu theo hình dạng khi nghiệp vụ cho phép, nhưng không được tự đổi thứ tự nếu nó ảnh hưởng constraint, khóa sinh hoặc logic phụ thuộc giữa các thao tác.

Chèn SELECT vào giữa các lời gọi BATCH có thể khiến batch được thực thi sớm khi cần truy vấn database. Không thiết kế lịch flush chỉ dựa trên số vòng lặp nếu trong vòng lặp còn có các truy vấn hoặc cơ chế khác ảnh hưởng thực thi.

## 9. Có thể kết hợp hai cách, nhưng cần hiểu cả hai kích thước

Có thể gọi nhiều statement `insertMany` qua `ExecutorType.BATCH`:

```text
Statement 1: INSERT có 100 hàng -> đưa vào batch.
Statement 2: INSERT có 100 hàng -> đưa vào batch.
Statement 3: INSERT có 20 hàng  -> hình dạng khác.
Flush các nhóm phù hợp.
```

Đây là batch của các statement nhiều hàng. Nó không biến tổng kích thước thành không giới hạn và vẫn cần kiểm chứng update counts, lỗi cùng generated keys.

Trong nhiều ca sử dụng, chọn một chiến lược đơn giản trước sẽ dễ đo và chẩn đoán hơn: batch các INSERT một hàng, hoặc multi-row SQL với chunk vừa phải. Chỉ kết hợp khi có lý do và bằng chứng hiệu năng rõ ràng.

## 10. Flush, statement thành công và commit là các mốc khác nhau

| Mốc | Ý nghĩa |
|---|---|
| Gọi Mapper ở BATCH | Có thể chỉ xếp công việc |
| Flush batch | Các lệnh được thực thi và trả kết quả phù hợp |
| `insertMany` với SIMPLE trả về | Statement đã thực thi theo hợp đồng thông thường |
| Commit transaction | Chấp nhận thay đổi của transaction |

Cả hai cách đều không tự quyết định toàn bộ dữ liệu bền vững chỉ vì một lời gọi Mapper hoặc một flush thành công.

Trong ví dụ BATCH, flush mỗi 500 hàng nhưng chỉ commit một lần ở cuối. Đây vẫn là một transaction bao toàn bộ tập đầu vào, có thể giữ khóa và tài nguyên lâu. Flush giúp giới hạn một phần trạng thái batch, không tự chia nhỏ giao dịch.

Nếu muốn commit từng chunk, phải công bố rằng job có thể hoàn tất một phần. Cần checkpoint, retry và chống xử lý lặp. Rollback chunk sau không hủy chunk trước đã commit.

## 11. Lỗi giữa tập dữ liệu có hợp đồng khác nhau

Với JDBC batch, một số lệnh có thể đã thực thi trước khi lệnh khác lỗi; driver và database quyết định cách báo phần đã thực hiện. Với multi-row SQL, nhiều hàng cùng thuộc một statement, nhưng các tùy chọn như conflict handling và khả năng transaction của database vẫn ảnh hưởng kết quả.

Không suy từ hình dạng API rằng mọi hàng đã tự được rollback. Nếu ứng dụng cần cả tập nguyên tử, phải dùng transaction phù hợp, không auto-commit và rollback tại chủ sở hữu khi có lỗi.

Một phép thử cần cố ý tạo bản ghi lỗi ở giữa tập, chẳng hạn trùng khóa, rồi kiểm tra dữ liệu bằng connection độc lập sau khi transaction kết thúc. Chỉ xem một mảng counts hoặc bắt exception không chứng minh không còn thay đổi đã commit.

Nếu retry sau lỗi, cần biết transaction trước đã bị hủy hay kết quả commit chưa rõ. Chèn lại toàn bộ tập có thể tạo trùng nếu phần trước đã commit theo chunk hoặc theo một cơ chế khác.

## 12. Khóa sinh cần được kiểm chứng riêng cho từng tổ hợp

Các ví dụ dùng id có sẵn để tránh trộn bài toán nhận khóa vào phép so sánh. Nếu database sinh id:

- BATCH có thể chỉ gán khóa sau khi thực thi/flush.
- Multi-row INSERT có thể trả nhiều khóa nhưng khả năng và thứ tự phụ thuộc driver/database.
- Đường dẫn `keyProperty` phải trỏ đúng đối tượng hoặc collection.
- Driver rewrite và các kiểu upsert có thể thay đổi cách nhận counts/keys.
- Một khóa đầu tiên không đủ để suy ra mọi khóa còn lại bằng cách cộng một.

Không mặc định `@SelectKey` đọc “identity gần nhất” có thể gán chính xác từng id cho một batch nhiều đối tượng. Cần chọn cơ chế phù hợp và kiểm chứng bằng dữ liệu cùng cấu hình thật.

Việc id đã được gán vào Java cũng không chứng minh transaction đã commit. Rollback database không tự đặt lại field trong bộ nhớ.

## 13. Tích hợp Spring và lựa chọn executor

Trong Spring Boot dùng MyBatis-Spring, executor BATCH thường cần template/cấu hình phù hợp và Mapper phải dùng đúng đường đó. Không tự mở raw session bên trong transaction Spring rồi cho rằng nó cùng commit với các Mapper đã inject.

Cũng không đổi executor tùy ý trong một transaction đã có session gắn với executor khác. Cần thiết kế phạm vi session/template cùng transaction manager nhất quán.

Một XML `insertMany` không đòi hỏi toàn bộ ứng dụng phải đặt `defaultExecutorType=BATCH`. Có thể giữ SIMPLE cho phần thông thường và chọn chiến lược ghi nhiều hàng ở đúng ca sử dụng, thay vì làm mọi update count trong ứng dụng đổi ý nghĩa.

## 14. Chọn và đo theo ca sử dụng

| Nhu cầu | Điểm cần cân nhắc |
|---|---|
| Một nhóm nhỏ/vừa nhiều hàng trong cùng statement | Multi-row SQL có thể trực tiếp và dễ gọi |
| Nhiều lần ghi có cùng SQL mẫu | JDBC batch là lựa chọn đáng đo |
| Nhiều UPDATE/DELETE tương tự | JDBC batch không chỉ giới hạn ở INSERT |
| Tập đầu vào rất lớn | Chọn chunk, ngân sách bộ nhớ và transaction rõ ràng |
| Cần biết chính xác kết quả từng lệnh | Kiểm chứng driver counts, SUCCESS_NO_INFO và cách báo lỗi |
| Cần id sinh cho từng đối tượng | Kiểm chứng key mapping của chính chiến lược đã chọn |

Một phép đo công bằng cần cùng dữ liệu, schema/index, ranh giới commit, driver và cấu hình rewrite. Nếu một cách commit mỗi hàng còn cách kia commit một lần, kết quả không chỉ phản ánh batch so với multi-row SQL.

Các ca kiểm chứng quan trọng gồm tập rỗng, chunk cuối nhỏ hơn kích thước chuẩn, dữ liệu null, bản ghi lỗi ở giữa, rollback, generated keys nếu có và dữ liệu có độ rộng thực tế. Theo dõi thời gian tổng, số lượt thực thi, bộ nhớ, thời gian giữ connection và khóa.

JDBC batch là cách gom thực thi ở tầng JDBC; INSERT nhiều hàng là một hình dạng SQL. Hiểu hai tầng này giúp lựa chọn executor, cách dựng Mapper, điểm nhận kết quả và ranh giới transaction rõ ràng, thay vì đánh đồng mọi thao tác nhận danh sách với một cơ chế batch duy nhất.