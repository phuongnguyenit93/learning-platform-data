# Khác biệt cú pháp phân trang, upsert và sinh khóa

Phân trang, upsert và lấy khóa được sinh ra là ba nhóm thao tác dễ bộc lộ khác biệt giữa các hệ quản trị. Trong MyBatis, lập trình viên cần viết đúng SQL của từng môi trường và giữ rõ hợp đồng Java ở phía Mapper.

`databaseIdProvider` có thể chọn biến thể statement phù hợp, nhưng không tự làm các cú pháp hoặc kết quả trở nên tương đương. Cần kiểm tra cả giá trị trả về, hành vi cạnh tranh, kiểu khóa và thời điểm dữ liệu được xác nhận bởi giao dịch.

## 1. Bắt đầu từ hợp đồng nghiệp vụ

Trước khi chọn cú pháp, xác định điều ứng dụng muốn:

| Thao tác | Câu hỏi cần trả lời |
|---|---|
| Phân trang | Trang theo đơn vị nào, thứ tự nào, offset hay cursor? |
| Upsert | Nếu đã có khóa thì cập nhật trường nào, bỏ qua hay báo xung đột? |
| Sinh khóa | Ai sinh ID, trả về bằng JDBC hay result set, kiểu Java nào chứa được? |

Ví dụ “lưu sản phẩm nếu chưa có” khác “luôn ghi đè tên sản phẩm khi trùng mã”. Hai thao tác này không nên được gộp thành cùng một method chỉ vì đều có thể viết bằng một dạng upsert.

Tương tự, “lấy tối đa 20 hàng” khác “trang thứ 3 có thứ tự ổn định”. Cú pháp ngắn không thay thế hợp đồng dữ liệu.

## 2. Phân trang theo LIMIT/OFFSET và OFFSET/FETCH

Giả sử cần 20 sản phẩm sau 40 hàng đầu theo ID:

```sql
-- PostgreSQL hoặc MySQL.
SELECT id, code, name
FROM product
ORDER BY id
LIMIT 20 OFFSET 40;
```

```sql
-- SQL Server hoặc Oracle ở phiên bản hỗ trợ cú pháp này.
SELECT id, code, name
FROM product
ORDER BY id
OFFSET 40 ROWS FETCH NEXT 20 ROWS ONLY;
```

| Nhóm | Điểm cần nhớ |
|---|---|
| `LIMIT count OFFSET offset` | Count đứng trước, offset đứng sau |
| MySQL `LIMIT offset, count` | Dạng hai đối số có thứ tự khác cách đọc ở trên |
| SQL Server `OFFSET/FETCH` | Cần `ORDER BY` trong cấu trúc phân trang này |
| Oracle hỗ trợ row limiting | Kiểm tra phiên bản; môi trường cũ có thể cần truy vấn lồng hoặc cách đánh số hàng |

PostgreSQL cũng có thể hỗ trợ cách viết theo cú pháp chuẩn tương ứng. Không cần ép mỗi vendor chỉ có đúng một cách viết; mục tiêu là chọn một biến thể được hỗ trợ và kiểm chứng trong phạm vi dự án.

### 2.1. Bind tham số trong MyBatis

```xml
<select id="findPage" databaseId="mysql"
        resultType="example.catalog.ProductRow">
    SELECT id, code, name
    FROM product
    ORDER BY id
    LIMIT #{limit} OFFSET #{offset}
</select>

<select id="findPage" databaseId="sqlserver"
        resultType="example.catalog.ProductRow">
    SELECT id, code, name
    FROM product
    ORDER BY id
    OFFSET #{offset} ROWS FETCH NEXT #{limit} ROWS ONLY
</select>
```

Các statement nằm trong cùng namespace phù hợp với Mapper. ID vendor là quy ước đã được ánh xạ bởi provider, không phải từ khóa tự động của MyBatis.

`limit` và `offset` là giá trị được bind bằng `#{...}`. Kiểm tra chúng ở tầng ứng dụng, giới hạn kích thước trang và dùng số đủ rộng khi tính offset.

### 2.2. Cú pháp khác nhưng các yêu cầu không đổi

Mọi biến thể cần cùng quy tắc thứ tự, chẳng hạn `created_at DESC, id DESC` khi thời gian có thể trùng. Dữ liệu thay đổi giữa các request vẫn có thể làm phân trang offset lặp hoặc thiếu hàng dù cú pháp đúng.

OFFSET sâu có thể tốn công duyệt hoặc loại bỏ nhiều hàng. Đổi từ `LIMIT` sang `FETCH NEXT` không tự loại bỏ chi phí đó; có thể cần index, truy vấn theo khóa hoặc một mô hình điều hướng khác.

Nếu truy vấn JOIN một-nhiều, giới hạn hàng SQL không tự tương đương giới hạn số entity gốc được MyBatis dựng ra. Hợp đồng phân trang phải được giữ giống nhau ở các vendor.

## 3. Upsert cần một khóa xung đột rõ ràng

Giả sử mỗi sản phẩm có `code` duy nhất và nghiệp vụ là: thêm sản phẩm mới; nếu code đã tồn tại thì đổi `name`.

Schema cần ràng buộc hoặc unique index phù hợp. Chỉ SELECT kiểm tra trước rồi INSERT không tự bảo vệ trước hai request cùng thấy chưa có.

```text
Không có code --> thêm hàng mới
Đã có code   --> cập nhật name theo chính sách
```

Nếu uniqueness nằm trong tenant, mọi biến thể phải dùng đúng phạm vi `(tenant_id, code)`. Không để một vendor xử lý theo code toàn hệ thống còn vendor khác theo tenant.

## 4. PostgreSQL: ON CONFLICT chỉ rõ đích xung đột

```xml
<insert id="upsertByCode" databaseId="postgres">
    INSERT INTO product (code, name)
    VALUES (#{code}, #{name})
    ON CONFLICT (code)
    DO UPDATE SET name = EXCLUDED.name
</insert>
```

`EXCLUDED` tham chiếu dữ liệu định insert trong cơ chế của PostgreSQL. Đích `(code)` cần phù hợp với ràng buộc/index duy nhất mà cơ sở dữ liệu có thể dùng cho thao tác này.

Nếu mục tiêu là không thay đổi hàng đang tồn tại, dùng chính sách khác:

```sql
ON CONFLICT (code) DO NOTHING
```

Hai biến thể có ý nghĩa khác nhau. `DO NOTHING` không khẳng định hàng cũ có cùng tên hoặc cùng nội dung với request mới.

Một xung đột trên constraint khác cũng không mặc nhiên được xử lý như xung đột đã chỉ định. Cần xác định rõ các khóa có thể bị vi phạm.

## 5. MySQL: ON DUPLICATE KEY UPDATE

Với một hàng đầu vào, có thể viết:

```xml
<insert id="upsertByCode" databaseId="mysql">
    INSERT INTO product (code, name)
    VALUES (#{code}, #{name})
    ON DUPLICATE KEY UPDATE name = #{name}
</insert>
```

Ví dụ bind lại cùng giá trị tên ở phần update, tránh phụ thuộc một cách tham chiếu giá trị mới chỉ có ở một nhóm phiên bản cụ thể.

Điểm cần chú ý là cơ chế MySQL phản ứng với xung đột khóa duy nhất liên quan theo quy tắc của nó, không viết một đích conflict giống PostgreSQL ở ví dụ trên. Khi bảng có nhiều unique key, cần kiểm tra trường hợp mỗi khóa trùng một hàng hoặc một ý nghĩa khác nhau.

Không mặc định mọi cú pháp hoặc thuộc tính của MySQL Connector/J áp dụng giống hệt cho MariaDB. Dù nhiều phần tương tự, đó vẫn là các tổ hợp máy chủ và driver cần kiểm chứng riêng.

### 5.1. Update count không có cùng ý nghĩa trên mọi vendor

Số hàng tác động của upsert có thể khác giữa nhánh insert, nhánh update và nhánh không đổi giá trị. Một số tùy chọn driver còn ảnh hưởng cách báo số hàng khớp so với số hàng thực sự thay đổi.

Không dùng quy tắc chung `affected == 1` để khẳng định “đã tạo mới” trên mọi hệ quản trị. Nếu service cần phân biệt tạo mới/cập nhật/không đổi, hãy thiết kế một kết quả nghiệp vụ rõ ràng và triển khai nó theo khả năng của từng vendor.

Nếu không cần phân biệt nhánh, một Mapper trả void có thể thể hiện rằng mã gọi không dùng update count tức thời. Tuy vậy, lỗi và trạng thái giao dịch vẫn phải được xử lý.

## 6. Oracle MERGE và các mô hình ở SQL Server

Ví dụ Oracle:

```xml
<update id="upsertByCode" databaseId="oracle">
    MERGE INTO product target
    USING (
        SELECT #{code,jdbcType=VARCHAR} AS code,
               #{name,jdbcType=VARCHAR} AS name
        FROM dual
    ) source
    ON (target.code = source.code)
    WHEN MATCHED THEN
        UPDATE SET target.name = source.name
    WHEN NOT MATCHED THEN
        INSERT (code, name)
        VALUES (source.code, source.name)
</update>
```

Oracle `MERGE` diễn tả hai nhánh theo điều kiện match, nhưng không nên suy ra mọi cuộc đua insert đồng thời đều được chuyển thành update giống hệt `ON CONFLICT`. Unique constraint và chính sách xử lý lỗi cạnh tranh vẫn cần thiết.

SQL Server cũng có `MERGE` và có thể dùng các mô hình UPDATE/INSERT được thiết kế theo giao dịch, khóa và ràng buộc phù hợp. Lựa chọn cần xét hành vi cạnh tranh, trigger và đặc tính của phiên bản đang hỗ trợ.

Một mô hình hai câu lệnh không được bảo vệ vẫn có race:

```text
UPDATE chưa khớp hàng
    --> giao dịch khác INSERT cùng khóa
    --> INSERT của giao dịch hiện tại gặp xung đột
```

Không gọi một thao tác là “upsert” rồi coi tính nguyên tử và hành vi chờ/khóa đã tự giống nhau giữa các vendor. Hãy kiểm thử hai giao dịch cùng thao tác một khóa trên từng hệ mục tiêu.

## 7. Upsert không tự bảo vệ mọi lost update

Một upsert có thể xử lý việc hàng tồn tại hay chưa, nhưng nhánh update vẫn có thể ghi đè một giá trị mới hơn theo chính sách đã viết.

Nếu yêu cầu là “chỉ cập nhật khi version còn đúng”, cần đưa điều kiện phiên bản hoặc cơ chế cạnh tranh tương ứng vào thiết kế. Nếu yêu cầu là “chỉ thêm”, không chọn nhánh ghi đè để tiện xử lý trùng khóa.

Các quy tắc collation, null và chuẩn hóa code cũng ảnh hưởng việc phát hiện xung đột. Các biến thể SQL chỉ tương đương khi schema cùng thể hiện ý nghĩa duy nhất mà nghiệp vụ muốn.

## 8. Sinh khóa: schema và cách lấy khóa là hai quyết định

| Hệ quản trị | Cơ chế sinh khóa thường gặp | Cách nhận lại thường cần xem xét |
|---|---|---|
| PostgreSQL | Identity hoặc sequence | JDBC generated keys, `RETURNING` |
| MySQL | `AUTO_INCREMENT` | JDBC generated keys |
| SQL Server | `IDENTITY` hoặc sequence | JDBC generated keys, `OUTPUT` |
| Oracle | Identity ở phiên bản hỗ trợ hoặc sequence | JDBC generated keys theo driver, sequence/selectKey, cơ chế RETURNING phù hợp |

Những cơ chế này không có cú pháp và hợp đồng driver hoàn toàn giống nhau. Cần chọn kiểu Java đủ chứa miền giá trị của cột; không mặc định mọi kiểu số ở database luôn vừa `Integer` hoặc `Long`.

Một câu Mapper trả `int` khi insert thường trả số hàng tác động, không phải ID vừa sinh. Muốn lấy ID, phải cấu hình đường trả khóa hoặc dùng statement trả dữ liệu rõ ràng.

## 9. JDBC generated keys với MyBatis

Giả sử model `ProductRow` có `Long id`, `String code`, `String name` và accessor phù hợp; phương thức Mapper nhận model trực tiếp:

```java
int insert(ProductRow product);
```

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO product (code, name)
    VALUES (#{code}, #{name})
</insert>
```

MyBatis yêu cầu JDBC trả khóa được sinh và gán vào `product.id` theo cấu hình, nếu driver/statement hỗ trợ đúng hợp đồng này.

```java
ProductRow product = new ProductRow();
product.setCode("P-100");
product.setName("Notebook");

int affected = mapper.insert(product);
Long generatedId = product.getId();
```

Nếu phương thức nhận model qua `@Param("product")`, đường dẫn thuộc tính có thể cần là `keyProperty="product.id"`, đồng thời tham số SQL cũng dùng cấu trúc phù hợp. Tên property là đường trong đối tượng Java, còn `keyColumn` là tên cột được driver trả về.

Không dùng `SELECT MAX(id)` để tìm hàng vừa tạo. Một giao dịch khác có thể đã sinh một khóa lớn hơn giữa các bước, khiến mã gọi nhận ID của hàng khác.

Với batch hoặc insert nhiều hàng, cần kiểm tra số khóa trả về và cách chúng được ghép với các đối tượng đầu vào. Đừng suy luận hành vi của insert một hàng tự mở rộng đúng cho mọi batch/driver.

## 10. PostgreSQL RETURNING: statement ghi trả result set

Một cách khác là trả trực tiếp dữ liệu từ lệnh ghi:

```xml
<select id="insertReturning"
        resultType="example.catalog.ProductRow"
        affectData="true"
        flushCache="true"
        useCache="false">
    INSERT INTO product (code, name)
    VALUES (#{code}, #{name})
    RETURNING id, code, name
</select>
```

Mapper:

```java
ProductRow insertReturning(ProductRow input);
```

Thẻ `<select>` ở đây phục vụ việc nhận result set; statement bên trong vẫn thay đổi dữ liệu. Thuộc tính `affectData` cần được hỗ trợ bởi phiên bản MyBatis đang dùng và được đặt đúng để mô tả tác động ghi cho cơ chế phiên/giao dịch.

`flushCache` và `useCache` được đặt tường minh vì không muốn một lệnh insert trả dữ liệu bị xem như truy vấn đọc có thể phục vụ từ cache.

SQL Server có `OUTPUT INSERTED...` cho những nhu cầu tương ứng, nhưng cú pháp, trigger và các giới hạn statement cần được kiểm tra riêng. Oracle `RETURNING ... INTO` có hợp đồng nhận giá trị khác, không sao chép nguyên cách viết `RETURNING` của PostgreSQL vào một `<select>` rồi kỳ vọng tương đương.

## 11. Oracle sequence và selectKey

Nếu ứng dụng dùng sequence để lấy ID trước khi insert:

```xml
<insert id="insertWithSequence" parameterType="example.catalog.ProductRow">
    <selectKey keyProperty="id" resultType="long" order="BEFORE">
        SELECT product_seq.NEXTVAL FROM dual
    </selectKey>

    INSERT INTO product (id, code, name)
    VALUES (#{id}, #{code}, #{name})
</insert>
```

Ví dụ giả định sequence đã tồn tại, model có property `id` và schema cho phép ứng dụng cung cấp ID theo cơ chế này. Nó là một phương án thiết kế khóa, không phải đoạn bổ sung bắt buộc cho một cột identity đã được cấu hình theo chính sách khác.

`selectKey` chạy trước để gán ID; insert dùng chính ID đó. Với các vendor khác, truy vấn sequence và cú pháp cần thay tương ứng.

Một ID đã được cấp không chứng minh insert đã thành công hoặc giao dịch đã commit. Rollback cũng không có nghĩa các giá trị sequence/identity sẽ được tái sử dụng liên tục, và MyBatis không tự xóa mọi ID đã gán trong đối tượng Java.

Không dùng tính liên tục của ID để đếm dữ liệu hoặc suy ra thứ tự commit của các giao dịch.

## 12. Giữ hợp đồng Mapper nhất quán giữa các biến thể

Khi một phương thức được hỗ trợ ở nhiều vendor, cần thống nhất:

- Các trường đầu vào bắt buộc và cách xử lý null.
- Thứ tự, giới hạn và hình dạng kết quả của phân trang.
- Upsert có quyền thay đổi hàng cũ hay chỉ bỏ qua xung đột.
- Service có cần biết nhánh insert/update không.
- ID được gán vào tham số hay trả trong một đối tượng kết quả.
- Loại lỗi và chính sách giao dịch khi cạnh tranh.

Nếu không thể giữ cùng hợp đồng bằng một mapped statement đơn giản, có thể tách lớp điều phối persistence phù hợp. Không ép mọi dialect vào một kiểu trả `int` rồi diễn giải số đó giống nhau dù driver báo theo các quy ước khác nhau.

Một biến thể không được hỗ trợ nên được phát hiện rõ. Fallback SQL chỉ nên tồn tại khi nó thực sự đúng với những môi trường mà fallback có thể được chọn.

## 13. Ma trận kiểm thử cần bao phủ hành vi

| Nhóm | Trường hợp quan trọng |
|---|---|
| Phân trang | Trang đầu/cuối, giá trị sắp xếp trùng, offset sâu, tham số không hợp lệ |
| Upsert | Chưa có hàng, đã có hàng, dữ liệu không đổi, nhiều unique key, hai giao dịch cùng khóa |
| Sinh khóa | Một hàng, nhiều hàng/batch, kiểu khóa, keyProperty có wrapper tham số |
| Giao dịch | Lỗi trước commit, rollback sau khi ID đã được gán, lỗi ở lúc flush/commit |
| Mapping | Cùng trường kết quả và cùng ý nghĩa số liệu/thời gian giữa các vendor |
| Cấu hình | Database ID đúng, statement riêng được chọn, fallback đúng hoặc báo không hỗ trợ |

Kiểm thử cần dùng phiên bản máy chủ và JDBC driver đại diện cho các môi trường được hỗ trợ. Chế độ tương thích của một cơ sở dữ liệu thử không chứng minh mọi cú pháp, generated keys hoặc hành vi khóa của hệ quản trị đích.

Với upsert cạnh tranh, xem trạng thái cuối và hợp đồng kết quả sau khi các giao dịch đã hoàn tất, không chỉ kiểm tra câu SQL không báo lỗi trong một lần chạy đơn luồng.

## 14. Nguyên tắc triển khai

Tách rõ hợp đồng nghiệp vụ với cú pháp vendor, viết các biến thể cần thiết và chọn chúng bằng cấu hình MyBatis có chủ đích. Phân trang cần cùng thứ tự, upsert cần cùng chính sách xung đột và sinh khóa cần một đường nhận ID được driver hỗ trợ.

Kiểm chứng từng biến thể bằng truy vấn cùng giao dịch thật. Khi những khác biệt này được thể hiện rõ, ứng dụng có thể giữ API Java nhất quán mà vẫn chủ động kiểm soát chính xác SQL trên mỗi hệ quản trị.
