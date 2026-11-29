# Phân biệt upsert với insert hoặc update thuần túy

## 1. Ba thao tác có ba hợp đồng khác nhau

Trong module **MYBATIS**, ứng dụng Java chủ động viết SQL, còn MyBatis bind tham số và ánh xạ kết quả theo cấu hình. Vì vậy, việc chọn INSERT, UPDATE hay upsert là lựa chọn về hợp đồng dữ liệu và nghiệp vụ, không phải chỉ đổi tên một phương thức Mapper.

Bài học thuộc chương **Câu lệnh CRUD**, tập trung vào ba ý định:

- **INSERT:** tạo một bản ghi mới; xung đột khóa/ràng buộc được xử lý theo hợp đồng tạo mới.
- **UPDATE:** sửa các bản ghi đang tồn tại và khớp điều kiện WHERE; không tự tạo khi không tìm thấy.
- **Upsert:** cố gắng tạo mới, nhưng khi gặp loại xung đột đã định nghĩa thì xử lý theo nhánh cập nhật tương ứng.

Upsert thường được gọi là “insert hoặc update”, nhưng không đồng nghĩa mọi lỗi INSERT đều phải chuyển sang UPDATE. Cần xác định rõ **khóa nào làm bản ghi được xem là đã tồn tại** và **các cột nào được phép thay đổi khi xung đột**.

Sau bài học, bạn cần chọn thao tác theo yêu cầu nghiệp vụ, viết Mapper rõ nghĩa và kiểm thử cả nhánh tạo mới, cập nhật, xung đột cùng xử lý đồng thời.

## 2. Bảng so sánh hành vi

| Tình huống | INSERT thuần | UPDATE thuần | Upsert có nhánh cập nhật |
| --- | --- | --- | --- |
| Chưa có bản ghi theo khóa nghiệp vụ | Tạo bản ghi nếu dữ liệu hợp lệ | Không tác động dòng nào | Tạo bản ghi nếu dữ liệu hợp lệ |
| Đã có bản ghi khớp điều kiện/khóa | Có thể lỗi do ràng buộc duy nhất | Cập nhật theo WHERE | Xử lý nhánh cập nhật theo khóa xung đột |
| Vi phạm CHECK hoặc khóa ngoại | Có thể lỗi | Có thể lỗi | Vẫn có thể lỗi |
| Không muốn cho phép tạo mới | Thường không phù hợp | Phù hợp với hợp đồng chỉ sửa | Có thể trái hợp đồng vì nó có nhánh tạo |
| Muốn phát hiện tạo trùng | Giữ rõ ý định tạo mới | Không biểu diễn tạo mới | Có thể che mất tín hiệu trùng nếu dùng không đúng |
| Muốn đồng bộ một bản ghi theo khóa ổn định | Cần xử lý trường hợp tồn tại | Cần xử lý trường hợp chưa có | Có thể phù hợp nếu chính sách cập nhật rõ |

Bảng mô tả ý nghĩa, không giả định mọi hệ quản trị có cùng cú pháp hoặc cùng cách báo số dòng tác động.

## 3. MyBatis không tự biến một phương thức thành upsert

Đặt tên Mapper như sau chưa xác định được hành vi:

```java
int saveProduct(ProductWrite item);
```

SQL phía sau có thể là INSERT, UPDATE hoặc một câu upsert. MyBatis không tự kiểm tra tồn tại rồi chọn câu lệnh dựa trên tên `saveProduct` hay một field id có null hay không.

Với một upsert viết bằng cú pháp INSERT có xử lý xung đột, có thể dùng phần tử `<insert>` trong Mapper XML:

```xml
<insert id="upsertProduct">
    INSERT ... ON CONFLICT ... DO UPDATE ...
</insert>
```

Tên phần tử XML không làm SQL có tính di động giữa các cơ sở dữ liệu. MyBatis vẫn gửi cú pháp do ứng dụng viết xuống hệ quản trị tương ứng.

Một số hệ quản trị có cú pháp như `ON CONFLICT`, một số có `ON DUPLICATE KEY UPDATE`, và một số hỗ trợ các dạng `MERGE`. Không coi các tên gọi đó là hợp đồng tương đương hoàn toàn về khóa xung đột, đồng thời, số dòng tác động hoặc lấy khóa sinh.

Các ví dụ chạy được về cú pháp trong bài dùng **PostgreSQL**. Khi dùng hệ quản trị khác, cần thiết kế lại SQL theo khả năng và hợp đồng của môi trường đó.

## 4. Xác định đúng khóa nghiệp vụ trước khi viết SQL

Xét danh mục sản phẩm nhiều tenant:

```text
id        → khóa kỹ thuật của bản ghi
 tenantId → phạm vi tenant
 sku      → mã sản phẩm trong tenant
```

Hai bản ghi có cùng SKU nhưng khác tenant có thể là hai sản phẩm khác nhau. Do đó, khóa xác định một sản phẩm của ví dụ là `(tenant_id, sku)`, không phải riêng `sku`.

Lược đồ PostgreSQL cho cơ sở dữ liệu thử:

```sql
CREATE TABLE product_catalog (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, sku)
);
```

Script giả định bảng chưa tồn tại và chỉ dùng trong môi trường thử. Cơ chế xác thực tenant, chuẩn hóa SKU và hợp đồng thời gian cần được thiết kế trong ứng dụng thực tế.

Ràng buộc UNIQUE là cơ sở để cơ sở dữ liệu phát hiện xung đột khóa nghiệp vụ. Chỉ kiểm tra trùng ở Java không tạo ra mức bảo vệ tương đương khi nhiều yêu cầu chạy đồng thời.

Việc dùng `NOT NULL` cho các thành phần khóa giúp tránh hiểu mơ hồ về bản ghi “trùng khóa” khi có giá trị null. Các quy tắc so sánh chuỗi, hoa/thường và chuẩn hóa SKU cũng phải nhất quán với yêu cầu duy nhất của ứng dụng.

## 5. INSERT thuần: tạo mới và phát hiện trùng

```sql
INSERT INTO product_catalog (
    tenant_id, sku, display_name, unit_price
)
VALUES (?, ?, ?, ?);
```

Nếu `(tenant_id, sku)` chưa tồn tại, câu lệnh tạo mới. Nếu đã tồn tại và vi phạm UNIQUE, INSERT không tự đổi thành UPDATE.

INSERT thuần phù hợp khi:

- Tác vụ có ý định tạo một sản phẩm mới.
- Sản phẩm trùng là một lỗi cần báo cho caller.
- Không được phép âm thầm sửa sản phẩm đã có.

Ví dụ, màn hình “Tạo sản phẩm” gửi trùng SKU có thể cần thông báo xung đột. Nếu đổi thành upsert, người dùng có thể vô tình ghi đè tên và giá của sản phẩm đang tồn tại, làm thay đổi hợp đồng chức năng.

Đừng dùng upsert chỉ để làm biến mất mọi lỗi trùng. Trước hết xác định tạo trùng là tình huống bình thường của đồng bộ hay là lỗi nghiệp vụ cần giữ lại.

## 6. UPDATE thuần: sửa bản ghi đã có

```sql
UPDATE product_catalog
SET display_name = ?,
    unit_price = ?,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = ?
  AND sku = ?;
```

Nếu không có bản ghi khớp, UPDATE không tự tạo mới. Caller có thể xử lý trường hợp không tìm thấy theo hợp đồng, chẳng hạn báo lỗi hoặc kết thúc mà không thay đổi.

UPDATE thuần phù hợp khi:

- Chức năng chỉ được phép sửa một sản phẩm đang tồn tại.
- Không tồn tại là trạng thái cần phân biệt với tạo mới.
- Có điều kiện trạng thái hoặc phiên bản phải được giữ khi cập nhật.

Ví dụ một yêu cầu “sửa giá sản phẩm đã duyệt” không nên tạo một sản phẩm mới chỉ vì mã không còn tồn tại. Tạo mới có thể cần nhiều dữ liệu và bước kiểm duyệt khác mà yêu cầu sửa giá không có.

Số dòng UPDATE cần được diễn giải theo SQL, driver và hệ quản trị. Không áp dụng tùy tiện một quy tắc đếm dòng của môi trường khác, đặc biệt khi giá trị mới bằng giá trị cũ hoặc có trigger/cấu hình ảnh hưởng hành vi.

## 7. Upsert: xác định nhánh xử lý xung đột

Với PostgreSQL:

```sql
INSERT INTO product_catalog (
    tenant_id, sku, display_name, unit_price
)
VALUES (?, ?, ?, ?)
ON CONFLICT (tenant_id, sku)
DO UPDATE SET
    display_name = EXCLUDED.display_name,
    unit_price = EXCLUDED.unit_price,
    updated_at = CURRENT_TIMESTAMP;
```

Ý nghĩa:

1. Cố gắng tạo bản ghi với các giá trị mới.
2. Nếu có xung đột trên khóa `(tenant_id, sku)`, cập nhật bản ghi tương ứng.
3. Chỉ cập nhật các cột được liệt kê trong nhánh `DO UPDATE`.

`EXCLUDED` đại diện cho các giá trị của dòng đang được đề nghị chèn trong cơ chế ON CONFLICT của PostgreSQL. Nó không phải tên một bảng do ứng dụng cần tạo thêm.

Trong ví dụ:

- `id` kỹ thuật của bản ghi đã có được giữ lại.
- `created_at` của bản ghi đã có không bị ghi đè vì không nằm trong SET.
- `display_name`, `unit_price` được thay bằng giá trị đầu vào.
- `updated_at` được cập nhật theo biểu thức đã chọn.

Đây là chính sách **đầu vào mới được phép thay tên và giá theo khóa sản phẩm**. Nó chưa xác định đầu vào nào mới hơn về mặt nghiệp vụ và chưa chống một bản tin cũ đến muộn ghi đè dữ liệu mới.

### Upsert không phải bỏ qua mọi lỗi

Câu lệnh vẫn có thể lỗi vì dữ liệu không hợp lệ, vi phạm ràng buộc khác, thiếu quyền, lỗi kết nối, chờ khóa hoặc deadlock. Conflict target chỉ giải quyết loại xung đột đã được định nghĩa, không phải một khối catch cho toàn bộ lỗi cơ sở dữ liệu.

## 8. Ví dụ Mapper phân biệt rõ ba thao tác

### 8.1. Đối tượng ghi dữ liệu

```java
package example.mybatis;

import java.math.BigDecimal;

public final class ProductWrite {
    private final long tenantId;
    private final String sku;
    private final String displayName;
    private final BigDecimal unitPrice;

    public ProductWrite(long tenantId, String sku,
                        String displayName, BigDecimal unitPrice) {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("tenantId phải dương");
        }
        if (sku == null || sku.trim().isEmpty()) {
            throw new IllegalArgumentException("SKU không được rỗng");
        }
        if (displayName == null || displayName.trim().isEmpty()) {
            throw new IllegalArgumentException("Tên không được rỗng");
        }
        if (unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Giá phải không âm");
        }
        this.tenantId = tenantId;
        this.sku = sku.trim();
        this.displayName = displayName.trim();
        this.unitPrice = unitPrice;
    }

    public long getTenantId() { return tenantId; }
    public String getSku() { return sku; }
    public String getDisplayName() { return displayName; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
```

Mã tenant phải đến từ phạm vi truy cập tin cậy. Kiểm tra dương chưa thay thế phân quyền. Ứng dụng thực tế còn cần quy tắc độ dài, precision/scale, chuẩn hóa SKU và các ràng buộc riêng của chức năng.

### 8.2. Interface

```java
package example.mybatis;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface ProductWriteMapper {
    int insertProduct(@Param("item") ProductWrite item);
    int updateProductBySku(@Param("item") ProductWrite item);
    int upsertProductBySku(@Param("item") ProductWrite item);

    Long findIdBySku(@Param("tenantId") long tenantId,
                     @Param("sku") String sku);
    BigDecimal findPriceBySku(@Param("tenantId") long tenantId,
                              @Param("sku") String sku);
}
```

Tên phương thức công khai chính sách tạo, sửa hoặc upsert. Không dùng cùng một tên overload để mong MyBatis tự chọn SQL theo kiểu đầu vào.

### 8.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.ProductWriteMapper">
    <insert id="insertProduct">
        INSERT INTO product_catalog (
            tenant_id, sku, display_name, unit_price
        )
        VALUES (
            #{item.tenantId}, #{item.sku},
            #{item.displayName}, #{item.unitPrice}
        )
    </insert>

    <update id="updateProductBySku">
        UPDATE product_catalog
        SET display_name = #{item.displayName},
            unit_price = #{item.unitPrice},
            updated_at = CURRENT_TIMESTAMP
        WHERE tenant_id = #{item.tenantId}
          AND sku = #{item.sku}
    </update>

    <insert id="upsertProductBySku">
        INSERT INTO product_catalog (
            tenant_id, sku, display_name, unit_price
        )
        VALUES (
            #{item.tenantId}, #{item.sku},
            #{item.displayName}, #{item.unitPrice}
        )
        ON CONFLICT (tenant_id, sku)
        DO UPDATE SET
            display_name = EXCLUDED.display_name,
            unit_price = EXCLUDED.unit_price,
            updated_at = CURRENT_TIMESTAMP
    </insert>

    <select id="findIdBySku" resultType="java.lang.Long">
        SELECT id
        FROM product_catalog
        WHERE tenant_id = #{tenantId}
          AND sku = #{sku}
    </select>

    <select id="findPriceBySku" resultType="java.math.BigDecimal">
        SELECT unit_price
        FROM product_catalog
        WHERE tenant_id = #{tenantId}
          AND sku = #{sku}
    </select>
</mapper>
```

Đăng ký XML trong cấu hình MyBatis với namespace khớp interface, DataSource PostgreSQL và driver thích hợp. Các giá trị đều dùng bind `#{...}`; không cần `${...}` để quyết định một bản ghi đã tồn tại.

Các select trả scalar để tập trung vào sự khác nhau giữa ba kiểu ghi. Nếu cần đọc nhiều cột thành DTO, chọn resultType hoặc resultMap theo hình dạng dữ liệu.

## 9. Thực hiện upsert trong giao dịch Java thuần

```java
public static void saveProduct(
        SqlSessionFactory factory, ProductWrite item) {
    if (item == null) {
        throw new IllegalArgumentException("item không được null");
    }
    try (SqlSession session =
             factory.openSession(ExecutorType.SIMPLE, false)) {
        try {
            ProductWriteMapper mapper =
                    session.getMapper(ProductWriteMapper.class);
            int affectedRows = mapper.upsertProductBySku(item);
            if (affectedRows != 1) {
                throw new IllegalStateException(
                        "Số dòng tác động ngoài hợp đồng: " + affectedRows);
            }
            session.commit();
        } catch (RuntimeException exception) {
            session.rollback();
            throw exception;
        }
    }
}
```

Các kiểu SqlSessionFactory, SqlSession và ExecutorType thuộc `org.apache.ibatis.session`. Ví dụ dùng SINGLE-row upsert PostgreSQL đã khai báo ở trên, không có điều kiện bỏ qua ở nhánh cập nhật và dùng executor SIMPLE để đọc kết quả trực tiếp.

Trong ngữ cảnh ví dụ đó, số dòng tác động thông thường là 1 cho cả nhánh chèn lẫn nhánh cập nhật. **Không dùng giá trị 1 để kết luận nhánh nào đã chạy.** Cách kiểm tra này cũng phải được điều chỉnh nếu bổ sung nhánh no-op, điều kiện WHERE hoặc môi trường có hành vi khác.

Một câu upsert có cơ chế xử lý xung đột tại cơ sở dữ liệu không làm toàn bộ nghiệp vụ nhiều bước tự có giao dịch. Nếu còn ghi bảng liên quan, cần đặt các thao tác trong ranh giới commit/rollback phù hợp.

## 10. Vì sao SELECT rồi INSERT/UPDATE không tương đương một upsert?

Cách tách ở Java:

```text
SELECT theo tenant và SKU
  ├─ chưa có → INSERT
  └─ đã có  → UPDATE
```

Có thể gặp lịch thực thi:

| Thời điểm | Yêu cầu A | Yêu cầu B |
| --- | --- | --- |
| 1 | SELECT thấy chưa có | |
| 2 | | SELECT cũng thấy chưa có |
| 3 | INSERT thành công | |
| 4 | | INSERT gặp xung đột UNIQUE |

Một lần SELECT trước đó không đặt chỗ cho bản ghi tương lai theo mọi cơ chế isolation/khóa. Ràng buộc duy nhất vẫn cần tồn tại để bảo vệ dữ liệu.

Upsert dựa trên conflict target cho phép cơ sở dữ liệu giải quyết cạnh tranh chèn/cập nhật theo cơ chế của chính câu lệnh. Tuy nhiên, nó vẫn có thể phải chờ khóa và vẫn cần xử lý lỗi đồng thời theo hợp đồng hệ quản trị.

Không khẳng định mọi câu `MERGE` hoặc mọi cách “insert rồi catch lỗi” có cùng hành vi đồng thời với `ON CONFLICT` trong PostgreSQL.

### Không catch mọi lỗi INSERT rồi UPDATE

Ví dụ sai về tư duy:

```text
thử INSERT
catch mọi lỗi:
    chạy UPDATE
```

Lỗi có thể là mất kết nối, giá âm hoặc thiếu quyền, không phải bản ghi đã tồn tại. Ngoài ra, với PostgreSQL, một lỗi statement trong giao dịch thông thường có thể làm giao dịch rơi vào trạng thái lỗi; cần rollback hoặc cơ chế savepoint phù hợp trước khi tiếp tục, không mặc định có thể chạy UPDATE ngay trên cùng giao dịch.

Nếu chọn một chiến lược bắt lỗi có chủ đích, phải phân loại đúng lỗi và quản lý giao dịch rõ ràng. Không dùng cách đó như bản thay thế đơn giản cho upsert mà chưa kiểm chứng.

## 11. Số dòng tác động không phải khóa sinh hoặc kết quả nghiệp vụ

Ba loại kết quả cần tách biệt:

1. Số dòng tác động mà driver báo.
2. Khóa kỹ thuật của bản ghi.
3. Kết quả nghiệp vụ như “đã tạo”, “đã sửa”, “bỏ qua bản tin cũ”.

`int` trả từ phương thức Mapper ghi thông thường biểu diễn kết quả đếm theo đường JDBC/MyBatis tương ứng, không tự là id mới và không luôn phân biệt được nhánh insert/update.

Giữa các hệ quản trị hoặc cấu hình driver, cách báo số dòng của upsert có thể khác. Không sao chép một bảng diễn giải kết quả của một hệ quản trị sang hệ khác.

Nếu dùng generated keys, kiểm chứng cả nhánh chèn và nhánh cập nhật với đúng driver. Đối tượng đầu vào bất biến như ProductWrite trong ví dụ không được thiết kế để MyBatis gán ngược một field id.

Một số cơ sở dữ liệu hỗ trợ trả dữ liệu từ thao tác ghi qua cú pháp như RETURNING. Nếu chọn đường này, cần khai báo Mapper tương thích với tập kết quả trả về, đặc tính ghi dữ liệu và phiên bản MyBatis đang dùng. Không chỉ thêm resultType vào một `<insert>` rồi giả định int sẽ trở thành id.

Trong bài thực hành, có thể đọc lại id bằng khóa `(tenant_id, sku)` trong phạm vi giao dịch được thiết kế để đối chiếu. Cần nêu rõ phép đọc đó kiểm chứng điều gì; nó không tự cung cấp một nhãn “vừa insert” cho mọi trường hợp đồng thời.

## 12. No-op, DO NOTHING và cập nhật khi thật sự thay đổi

### 12.1. DO NOTHING không phải nhánh UPDATE

```sql
INSERT INTO product_catalog (
    tenant_id, sku, display_name, unit_price
)
VALUES (?, ?, ?, ?)
ON CONFLICT (tenant_id, sku) DO NOTHING;
```

Nếu xung đột khóa, dữ liệu hiện có được giữ nguyên. Đây là chính sách “tạo nếu chưa có, bỏ qua khi đã có”, khác với “đồng bộ tên và giá mới”.

Đừng đặt tên phương thức khiến caller nghĩ nó đã cập nhật dữ liệu nếu SQL thực tế dùng DO NOTHING.

### 12.2. Tránh update không cần thiết khi hợp đồng cho phép

Có thể thêm điều kiện cho nhánh cập nhật PostgreSQL:

```sql
ON CONFLICT (tenant_id, sku)
DO UPDATE SET
    display_name = EXCLUDED.display_name,
    unit_price = EXCLUDED.unit_price,
    updated_at = CURRENT_TIMESTAMP
WHERE product_catalog.display_name IS DISTINCT FROM EXCLUDED.display_name
   OR product_catalog.unit_price IS DISTINCT FROM EXCLUDED.unit_price;
```

Khi không có giá trị thay đổi theo điều kiện đó, nhánh cập nhật có thể không tác động dòng. Caller phải chấp nhận và diễn giải kết quả no-op đúng hợp đồng; không giữ kiểm tra `affectedRows != 1` của ví dụ trước mà không sửa.

Việc hạn chế cập nhật không cần thiết có thể giảm một số tác động phụ và công việc ghi, nhưng cần xem trigger, audit và yêu cầu cập nhật timestamp thực tế.

## 13. Idempotency: cùng khóa chưa đủ để kết luận xử lý lặp an toàn

Gửi lại cùng dữ liệu cho upsert có thể không tạo thêm bản ghi vì khóa nghiệp vụ đã được bảo vệ. Tuy nhiên:

- updated_at có thể thay đổi mỗi lần thực thi.
- Trigger hoặc audit có thể ghi thêm sự kiện.
- Nhánh cập nhật có thể tăng bộ đếm.
- Ứng dụng có thể phát thêm thông báo hoặc tác vụ bên ngoài.

Ví dụ cộng dồn tồn kho trong nhánh update không có cùng tính chất với thay một ảnh chụp tồn kho. Nếu cùng sự kiện “tăng thêm 5” được gửi hai lần, phép cộng có thể tăng thành 10 dù chỉ có một bản ghi theo khóa.

Nếu cần chống xử lý lặp, thiết kế khóa yêu cầu/sự kiện, bảng ghi nhận đã xử lý hoặc cơ chế tương đương trong ranh giới giao dịch phù hợp. Không coi unique key của sản phẩm là bằng chứng mọi tác động nghiệp vụ đã idempotent.

Cũng không dùng thao tác xóa rồi chèn lại như một upsert tương đương. Cách đó có thể đổi id, tác động khóa ngoại, trigger và lịch sử dữ liệu. Các cơ chế mang tên replace của từng hệ quản trị cần được đánh giá theo ngữ nghĩa riêng.

## 14. Bản tin đến sai thứ tự và version

Upsert ở phần đầu cho phép đầu vào đang được thực thi thay tên/giá. Nếu một bản tin cũ đến muộn, nó vẫn có thể ghi đè dữ liệu mới nếu không có quy tắc phiên bản.

Với một bảng snapshot được thiết kế riêng có khóa `(tenant_id, sku)` và cột `source_version`, một chính sách có thể là chỉ nhận phiên bản cao hơn:

```sql
INSERT INTO product_snapshots (
    tenant_id, sku, display_name, unit_price, source_version
)
VALUES (?, ?, ?, ?, ?)
ON CONFLICT (tenant_id, sku)
DO UPDATE SET
    display_name = EXCLUDED.display_name,
    unit_price = EXCLUDED.unit_price,
    source_version = EXCLUDED.source_version
WHERE EXCLUDED.source_version > product_snapshots.source_version;
```

Đây là ví dụ cho lược đồ có source_version tương ứng, không phải statement có thể chạy nguyên trên bảng product_catalog ban đầu. Cần thiết kế nguồn version, miền so sánh và quy tắc null rõ ràng.

Các tình huống cần quy định:

- Phiên bản cao hơn: chấp nhận cập nhật.
- Phiên bản thấp hơn: bỏ qua hoặc báo trạng thái theo hợp đồng.
- Cùng phiên bản, cùng nội dung: có thể là xử lý lặp.
- Cùng phiên bản, khác nội dung: có thể là lỗi nguồn dữ liệu cần phát hiện.

Điều kiện `>` không tự phát hiện xung đột nội dung ở cùng phiên bản. Nó cũng khác optimistic locking cho thao tác người dùng yêu cầu cập nhật đúng một expected version; hai hợp đồng cần được phân biệt.

## 15. Khi nào không nên thay INSERT/UPDATE bằng upsert?

| Yêu cầu | Lựa chọn cần cân nhắc |
| --- | --- |
| Tạo mới và báo trùng cho người dùng | INSERT thuần cùng xử lý xung đột nghiệp vụ |
| Sửa tài nguyên bắt buộc đã tồn tại | UPDATE có điều kiện phù hợp |
| Cập nhật đúng trạng thái hoặc expected version | UPDATE kiểm soát trạng thái/phiên bản |
| Đồng bộ dữ liệu theo khóa ổn định | Upsert cùng chính sách thứ tự, cột cập nhật rõ |
| Chỉ tạo nếu chưa có, giữ bản ghi hiện tại | Cơ chế bỏ qua xung đột có chủ đích |
| Xử lý sự kiện cộng dồn | Thiết kế chống xử lý lặp cùng cập nhật nguyên tử phù hợp |

Đặc biệt, một bản ghi đã xóa hoặc bị vô hiệu hóa không luôn được phép tạo lại chỉ vì có yêu cầu cũ đến muộn. Cần xét chính sách xóa mềm, trạng thái và nguồn cập nhật trước khi dùng upsert như một đường ghi chung.

Không để phương thức “sửa giá” vô tình có khả năng tạo một sản phẩm thiếu các thông tin bắt buộc khác của quy trình tạo mới.

## 16. Batch, cache và tích hợp Spring Boot

### Batch

Khi dùng executor BATCH, int trả ngay từ từng lần gọi Mapper không phải kết quả đếm cuối cùng như ví dụ SIMPLE. Lỗi có thể xuất hiện khi flush hoặc commit, và kết quả từng nhóm cần được kiểm tra theo BatchResult cùng driver.

Upsert nhiều dòng trong một SQL và nhiều lời gọi upsert qua JDBC batch là hai cách tổ chức khác nhau. Cả hai cần thử dữ liệu trùng khóa trong đầu vào và hành vi lỗi từng phần theo môi trường sử dụng.

Flush không đồng nghĩa commit. Commit từng lô làm các lô trước có thể được giữ lại khi lô sau lỗi; khi đó cần cơ chế chạy lại phù hợp.

### Cache

Upsert là thao tác ghi. Cấu hình mapped statement và cache phải phản ánh đặc tính đó. Không mặc định mọi cache ở namespace khác hoặc hệ thống khác đều biết dữ liệu đã thay đổi.

Khi kiểm thử đọc lại, dùng phiên mới hoặc kiểm soát cache rõ ràng để quan sát trạng thái sau giao dịch, không chỉ một đối tượng đã giữ trong phiên cũ.

### Spring Boot

Trong MyBatis-Spring, dùng Mapper được inject và ranh giới giao dịch Spring theo cấu hình dự án. Không tự commit/rollback phiên được quản lý như đoạn Java thuần.

Một statement upsert nguyên tử không thay thế `@Transactional` hoặc cơ chế tương ứng cho nghiệp vụ ghi nhiều bảng. Retry sau timeout/commit lỗi vẫn phải xét khả năng tác vụ đã được thực hiện và các tác động phụ của nó.

## 17. Ma trận kiểm thử bắt buộc theo hợp đồng đã chọn

| Tình huống | Điều cần xác nhận |
| --- | --- |
| INSERT khóa mới | Tạo đúng một bản ghi với giá trị đúng |
| INSERT khóa đã có | Báo trùng theo hợp đồng, không âm thầm sửa |
| UPDATE khóa không có | Không tự tạo bản ghi |
| Upsert khóa mới | Tạo dòng mới và các cột mặc định đúng |
| Upsert khóa đã có | Giữ id/created_at nếu chính sách yêu cầu, sửa đúng cột |
| Cùng SKU khác tenant | Hai phạm vi dữ liệu không bị gộp nhầm |
| Giá âm hoặc dữ liệu vi phạm ràng buộc | Báo lỗi, không chuyển mọi lỗi thành update |
| Hai yêu cầu đồng thời cùng khóa | Ràng buộc duy nhất giữ được tính đúng đắn; xử lý chờ/lỗi rõ |
| Lặp lại cùng input | Đúng chính sách timestamp, audit và tác động phụ |
| Bản tin cũ đến muộn | Đúng chính sách source version nếu có |
| Lỗi giữa nghiệp vụ nhiều bước | Dữ liệu rollback theo ranh giới đã thiết kế |
| Batch thất bại | Kết quả flush/commit và dữ liệu còn lại được giải thích được |

Không chỉ kiểm tra số dòng tác động. Đọc lại các cột quan trọng và khóa kỹ thuật bằng một phiên phù hợp sau khi giao dịch kết thúc.

Với kiểm thử đồng thời, kết quả cuối cùng phải được đối chiếu với chính sách nghiệp vụ. Nếu hai input có giá khác nhau mà không có source version hay ưu tiên, đừng mặc định luôn biết trước giá cuối cùng chỉ từ thứ tự gửi ở client.

## 18. Bài thực hành và câu hỏi tự kiểm tra

Trong cơ sở dữ liệu thử riêng:

1. Đăng ký Mapper của ví dụ và INSERT một SKU mới.
2. Thử INSERT lại cùng khóa, quan sát lỗi và kết thúc giao dịch lỗi đúng cách.
3. UPDATE một SKU không tồn tại, xác minh không có bản ghi mới.
4. Upsert hai lần cùng khóa với hai mức giá, kiểm tra id và created_at được giữ, giá đổi đúng.
5. Thử cùng SKU ở tenant khác.
6. Bổ sung nhánh no-op hoặc mô hình source version theo một hợp đồng rõ ràng.
7. Thử hai công việc đồng thời và một tình huống rollback nghiệp vụ nhiều bước.

Trước khi hoàn tất, trả lời được:

- Khóa kỹ thuật khác khóa xung đột nghiệp vụ thế nào?
- Vì sao SELECT rồi INSERT vẫn có thể gặp cạnh tranh?
- EXCLUDED trong PostgreSQL biểu diễn dữ liệu nào?
- Vì sao upsert không nên thay mọi thao tác tạo hoặc sửa?
- Số dòng tác động có cho biết chắc nhánh insert/update hay id mới không?
- DO NOTHING khác DO UPDATE như thế nào?
- Vì sao một bản ghi theo khóa duy nhất chưa bảo đảm xử lý sự kiện lặp là an toàn?
- Bản tin cũ đến muộn được ngăn ghi đè bằng hợp đồng nào?

Chọn INSERT để tạo, UPDATE để sửa hoặc upsert để xử lý xung đột theo chính sách rõ ràng. Khi khóa, cột cập nhật, ranh giới giao dịch và kết quả trả về được mô tả đúng, MyBatis có thể thực thi SQL nhất quán mà không che mất ý nghĩa nghiệp vụ của thao tác ghi.