# Xử lý tiền tố WHERE và toán tử mở đầu bằng where

Khi một truy vấn có nhiều bộ lọc tùy chọn, vấn đề không chỉ là quyết định điều kiện nào xuất hiện. Mapper còn phải tạo được phần `WHERE` hợp lệ cho mọi tổ hợp: không có điều kiện, chỉ có một điều kiện ở giữa, hoặc có nhiều điều kiện cùng lúc.

Phần tử `<where>` của MyBatis giải quyết hai việc cấu trúc:

1. Chỉ thêm từ khóa `WHERE` khi phần nội dung thực sự được tạo ra không rỗng.
2. Loại bỏ một toán tử `AND` hoặc `OR` phù hợp nằm ở đầu phần nội dung đó.

Trong chương **SQL động** của module **MYBATIS**, đây là công cụ giúp người viết chủ động ghép SQL từ tham số Java mà không phải tự quản lý “điều kiện đầu tiên”. Tuy nhiên, `<where>` không kiểm tra tính đúng đắn của toàn bộ biểu thức SQL và không quyết định liệu việc bỏ hết bộ lọc có phù hợp nghiệp vụ hay không.

## 1. Vì sao chỉ dùng if dễ tạo SQL lỗi?

Giả sử phương thức Mapper nhận bộ lọc:

```java
public interface OrderMapper {
    List<OrderRow> find(@Param("query") OrderSearch query);
}
```

`OrderSearch` là JavaBean có các thuộc tính tùy chọn:

```java
public class OrderSearch {
    private String status;
    private Long customerId;
    private BigDecimal minTotal;

    // Getter và setter thông thường.
}
```

Một cách viết dễ sai là đặt `WHERE` cố định rồi thêm điều kiện:

```xml
SELECT id, status, customer_id, total
FROM orders
WHERE
<if test="query != null and query.status != null">
    status = #{query.status}
</if>
<if test="query != null and query.customerId != null">
    AND customer_id = #{query.customerId}
</if>
```

Đoạn này chỉ hợp lệ với một số tổ hợp.

| Bộ lọc đầu vào | SQL có thể được tạo | Vấn đề |
| --- | --- | --- |
| Có `status`, có `customerId` | `WHERE status = ? AND customer_id = ?` | Hợp lệ. |
| Có `status`, thiếu `customerId` | `WHERE status = ?` | Hợp lệ. |
| Thiếu `status`, có `customerId` | `WHERE AND customer_id = ?` | Thừa toán tử đầu. |
| Thiếu cả hai | `WHERE` | Thiếu biểu thức điều kiện. |

Nếu cố sửa bằng cách cho điều kiện thứ hai tự quyết định có cần `AND` hay không, mỗi điều kiện mới sẽ phải biết những điều kiện nào đã xuất hiện trước nó. Mapper nhanh chóng trở nên khó đọc.

`<where>` cho phép mỗi nhánh tự khai báo một điều kiện bắt đầu bằng `AND`, còn phần tử bao ngoài xử lý toán tử đầu tiên.

## 2. Cách viết thông thường với where

```xml
<select id="find" resultType="com.example.order.OrderRow">
    SELECT id,
           status,
           customer_id AS customerId,
           total
    FROM orders
    <where>
        <if test="query != null and query.status != null">
            AND status = #{query.status}
        </if>
        <if test="query != null and query.customerId != null">
            AND customer_id = #{query.customerId}
        </if>
        <if test="query != null and query.minTotal != null">
            AND total >= #{query.minTotal}
        </if>
    </where>
    ORDER BY id
</select>
```

Mỗi nhánh độc lập trả lời hai câu hỏi:

- Điều kiện có được thêm vào không?
- Nếu có, biểu thức SQL của điều kiện là gì?

Không nhánh nào cần biết mình là điều kiện đầu tiên hay thứ ba.

Ví dụ nếu chỉ có `customerId=42`, nội dung do các phần tử con tạo ra có dạng:

```sql
AND customer_id = ?
```

`<where>` bỏ `AND` đầu và thêm tiền tố:

```sql
WHERE customer_id = ?
```

Nếu cả ba bộ lọc được cung cấp:

```sql
WHERE status = ?
  AND customer_id = ?
  AND total >= ?
```

Nếu không có bộ lọc nào, `<where>` không tạo ra từ khóa `WHERE`:

```sql
SELECT id, status, customer_id AS customerId, total
FROM orders
ORDER BY id
```

Câu SQL cuối hợp lệ về cú pháp, nhưng có thể đọc toàn bộ dữ liệu. Điều đó cần được đánh giá riêng theo hợp đồng của phương thức tìm kiếm.

## 3. Cơ chế xử lý theo từng bước

Có thể hình dung `<where>` xử lý phần thân như sau:

```text
Các phần tử if, choose, foreach... tạo nội dung
                    |
                    v
       Ghép nội dung theo thứ tự khai báo
                    |
                    v
         Loại khoảng trắng ở hai đầu
                    |
                    v
       Nếu rỗng: không sinh phần WHERE
                    |
           Nếu không rỗng
                    v
  Bỏ một tiền tố AND/OR được nhận diện nếu có
                    |
                    v
              Thêm WHERE
```

Điểm quan trọng là `<where>` xử lý **nội dung cuối cùng đã được các phần tử con tạo ra**, không dựa vào việc XML có bao nhiêu phần tử `<if>`.

Vì thế, một `<if>` khai báo trong XML nhưng có điều kiện sai không làm `WHERE` xuất hiện.

### Nội dung tĩnh cũng được tính

```xml
<where>
    deleted = FALSE
    <if test="query != null and query.status != null">
        AND status = #{query.status}
    </if>
</where>
```

Điều kiện `deleted = FALSE` luôn tồn tại, nên `WHERE` luôn được tạo:

```sql
WHERE deleted = FALSE
```

Khi có trạng thái:

```sql
WHERE deleted = FALSE
  AND status = ?
```

Không bắt buộc điều kiện đầu tiên phải bắt đầu bằng `AND`. Tuy nhiên, viết các nhánh tùy chọn với `AND` ở đầu là một quy ước thuận tiện vì các nhánh có thể được thêm, bỏ hoặc sắp lại mà không phải sửa toán tử của nhánh khác.

## 4. where loại bỏ những gì và giữ lại những gì?

`<where>` là cơ chế xử lý tiền tố văn bản có quy tắc. Nó không phải bộ phân tích toàn bộ ngữ pháp SQL.

### 4.1. Bỏ toán tử mở đầu, không bỏ toán tử ở giữa

```xml
<where>
    AND status = #{status}
    AND total >= #{minTotal}
</where>
```

Tạo:

```sql
WHERE status = ?
  AND total >= ?
```

Chỉ `AND` mở đầu được xử lý. `AND` giữa hai điều kiện được giữ nguyên vì nó là phần cần thiết của biểu thức SQL.

### 4.2. OR mở đầu cũng được xử lý

```xml
<where>
    <if test="status != null">
        OR status = #{status}
    </if>
    <if test="customerId != null">
        OR customer_id = #{customerId}
    </if>
</where>
```

Ví dụ này giả định Mapper đặt tên các tham số là `status` và `customerId`. Nếu cả hai nhánh xuất hiện, kết quả là:

```sql
WHERE status = ?
   OR customer_id = ?
```

Dùng `OR` chỉ khi đó thực sự là quan hệ logic mong muốn. Việc `<where>` có thể loại `OR` ở đầu không có nghĩa rằng có thể thay `AND` bằng `OR` tùy ý.

### 4.3. Khoảng trắng sau toán tử có ý nghĩa

Cách viết dễ đọc và phù hợp là:

```xml
<where>
    <if test="status != null">
        AND status = #{status}
    </if>
</where>
```

`<where>` nhận diện những dạng tiền tố thông dụng như `AND `, `OR `, cùng các biến thể có xuống dòng hoặc tab sau toán tử. Việc so khớp từ khóa không phụ thuộc cách viết hoa hay viết thường.

Không nên viết toán tử dính vào phần tiếp theo:

```xml
<where>
    <if test="status != null">
        AND(status = #{status})
    </if>
</where>
```

Dạng `AND(` không phải tiền tố `AND` có khoảng trắng theo quy tắc xử lý thông thường của `<where>`. Nó có thể bị giữ lại, tạo thành `WHERE AND(...)`.

Hãy viết:

```xml
<where>
    <if test="status != null">
        AND (status = #{status})
    </if>
</where>
```

Đồng thời đặt khoảng trắng rõ ràng giữa những mảnh SQL. `<where>` không sửa mọi trường hợp nối token sai ở bên trong phần thân.

### 4.4. Không xử lý toán tử treo ở cuối

Cách viết sau vẫn sai:

```xml
<where>
    <if test="status != null">
        status = #{status} AND
    </if>
</where>
```

Nếu nhánh xuất hiện, kết quả vẫn là:

```sql
WHERE status = ? AND
```

`<where>` không tự cắt `AND` cuối. Đây là lý do nên đặt toán tử ở đầu mỗi điều kiện tùy chọn:

```xml
<if test="status != null">
    AND status = #{status}
</if>
```

### 4.5. Không xóa nhiều toán tử viết sai liên tiếp

```xml
<where>
    AND OR status = #{status}
</where>
```

Không được kỳ vọng phần tử này sẽ “làm sạch” thành một biểu thức đúng. Việc loại một tiền tố đầu có thể vẫn để lại toán tử mở đầu khác.

Mỗi nhánh cần tạo ra một mảnh SQL hợp lệ theo quy ước đã chọn. `<where>` chỉ hỗ trợ ghép các mảnh đó.

### 4.6. Không bỏ từ khóa WHERE viết trong phần thân

```xml
<where>
    WHERE status = #{status}
</where>
```

Dạng này có thể tạo:

```sql
WHERE WHERE status = ?
```

Tương tự, không viết `WHERE` bên ngoài rồi thêm một `<where>` bên trong:

```xml
FROM orders
WHERE
<where>
    AND status = #{status}
</where>
```

Chỉ chọn một nơi chịu trách nhiệm tạo từ khóa `WHERE`.

## 5. Chú thích có thể làm thay đổi tiền tố được nhận diện

Xét SQL comment nằm ở đầu phần thân:

```xml
<where>
    /* optional filters */
    <if test="status != null">
        AND status = #{status}
    </if>
</where>
```

Văn bản đầu tiên là `/* optional filters */`, không phải `AND`. `<where>` không phân tích comment SQL để tìm toán tử nằm phía sau. Khi nhánh xuất hiện, kết quả có thể là:

```sql
WHERE /* optional filters */ AND status = ?
```

Câu này sai vì sau comment vẫn có `AND` mở đầu.

Nếu không có nhánh nào xuất hiện, comment SQL vẫn là văn bản không rỗng. `WHERE` có thể được thêm dù không có biểu thức điều kiện thực sự.

Khi chỉ muốn chú thích mapper mà không đưa comment vào SQL, dùng XML comment:

```xml
<where>
    <!-- Bộ lọc trạng thái tùy chọn -->
    <if test="status != null">
        AND status = #{status}
    </if>
</where>
```

XML comment không trở thành mảnh SQL như `/* ... */`. Nếu cần đưa comment hoặc hint vào SQL, hãy đặt nó ở vị trí phù hợp với cú pháp cơ sở dữ liệu và kiểm tra câu SQL cuối cùng, thay vì dựa vào `<where>` để bỏ qua nó.

## 6. where không sửa ưu tiên AND và OR

Một truy vấn có thể đúng cú pháp nhưng sai phạm vi dữ liệu:

```xml
<where>
    tenant_id = #{tenantId}
    <if test="query != null and query.keywordPattern != null">
        AND order_number LIKE #{query.keywordPattern}
        OR customer_note LIKE #{query.keywordPattern}
    </if>
</where>
```

Ví dụ này giả định bộ lọc có thêm thuộc tính `keywordPattern`, chứa mẫu tìm kiếm đã được chuẩn bị trước.

SQL tạo ra:

```sql
WHERE tenant_id = ?
  AND order_number LIKE ?
   OR customer_note LIKE ?
```

Do `AND` có độ ưu tiên cao hơn `OR`, ý nghĩa tương đương:

```sql
WHERE (tenant_id = ? AND order_number LIKE ?)
   OR customer_note LIKE ?
```

Nhánh `customer_note LIKE ?` có thể nhận cả hàng nằm ngoài tenant cần truy vấn.

Cần nhóm điều kiện tìm kiếm:

```xml
<where>
    tenant_id = #{tenantId}
    <if test="query != null and query.keywordPattern != null">
        AND (
            order_number LIKE #{query.keywordPattern}
            OR customer_note LIKE #{query.keywordPattern}
        )
    </if>
</where>
```

Kết quả có cấu trúc:

```sql
WHERE tenant_id = ?
  AND (
      order_number LIKE ?
      OR customer_note LIKE ?
  )
```

`<where>` chỉ giúp phần mở đầu hợp lệ. Dấu ngoặc và ý nghĩa của biểu thức vẫn do người viết SQL chịu trách nhiệm.

Không lồng một `<where>` khác để tạo nhóm điều kiện trong ngoặc. `<where>` tạo mệnh đề `WHERE`, trong khi nhóm bên trong cần một biểu thức Boolean, không cần một từ khóa `WHERE` nữa.

## 7. Giữ điều kiện bắt buộc ngoài các nhánh tùy chọn

Với hệ thống có nhiều tenant, một mapper có thể được khai báo:

```java
List<OrderRow> findForTenant(
    @Param("tenantId") long tenantId,
    @Param("query") OrderSearch query
);
```

Mapper:

```xml
<select id="findForTenant"
        resultType="com.example.order.OrderRow">
    SELECT id,
           status,
           customer_id AS customerId,
           total
    FROM orders
    <where>
        tenant_id = #{tenantId}

        <if test="query != null and query.status != null">
            AND status = #{query.status}
        </if>

        <if test="query != null and query.customerId != null">
            AND customer_id = #{query.customerId}
        </if>

        <if test="query != null and query.minTotal != null">
            AND total >= #{query.minTotal}
        </if>
    </where>
    ORDER BY id
</select>
```

Ngay cả khi `query` bằng `null`, phần `WHERE` vẫn còn điều kiện tenant:

```sql
WHERE tenant_id = ?
```

`tenantId` phải được xác định và xác thực theo ngữ cảnh truy cập của ứng dụng. Không nên coi một giá trị tenant tùy ý gửi từ request là bằng chứng đủ về quyền truy cập.

Ngược lại, cách viết sau có rủi ro mở rộng phạm vi khi thiếu tham số:

```xml
<where>
    <if test="tenantId != null">
        AND tenant_id = #{tenantId}
    </if>
</where>
```

Nếu hợp đồng yêu cầu tenant bắt buộc, hãy từ chối đầu vào thiếu tenant và giữ predicate tenant là phần bắt buộc của SQL. Không dùng sự vắng mặt của một bộ lọc bắt buộc để chuyển sang truy vấn rộng hơn.

## 8. Danh sách rỗng và ý nghĩa của việc bỏ điều kiện

Khi dùng `<foreach>`, điều kiện bao ngoài thường có dạng:

```xml
<where>
    tenant_id = #{tenantId}

    <if test="ids != null and !ids.isEmpty()">
        AND id IN
        <foreach collection="ids"
                 item="id"
                 open="("
                 separator=","
                 close=")">
            #{id}
        </foreach>
    </if>
</where>
```

Nếu `ids` rỗng, mệnh đề `IN` bị bỏ và truy vấn vẫn lọc theo tenant.

Điều này có thể đúng khi danh sách ID chỉ là một bộ lọc tùy chọn. Nhưng nếu `ids` là danh sách các đơn hàng được phép truy cập, danh sách rỗng phải có nghĩa là không được trả hàng nào. Bỏ điều kiện sẽ sai nghiệp vụ.

Một lựa chọn thể hiện rõ hợp đồng bắt buộc là:

```xml
<where>
    tenant_id = #{tenantId}

    <choose>
        <when test="ids != null and !ids.isEmpty()">
            AND id IN
            <foreach collection="ids"
                     item="id"
                     open="("
                     separator=","
                     close=")">
                #{id}
            </foreach>
        </when>
        <otherwise>
            AND 1 = 0
        </otherwise>
    </choose>
</where>
```

Ứng dụng cũng có thể trả danh sách rỗng từ service mà không gọi Mapper, nếu điều đó phù hợp với luồng xử lý.

`<where>` chỉ nhìn nội dung SQL mà các nhánh tạo ra. Nó không biết một danh sách rỗng nên có nghĩa là “không lọc” hay “không có kết quả”.

## 9. Thận trọng với UPDATE và DELETE động

`<where>` có thể xuất hiện trong câu lệnh cập nhật hoặc xóa, nhưng nó không đảm bảo các câu lệnh này luôn có điều kiện.

Ví dụ có vấn đề:

```xml
<delete id="deleteOrders">
    DELETE FROM orders
    <where>
        <if test="customerId != null">
            AND customer_id = #{customerId}
        </if>
    </where>
</delete>
```

Nếu `customerId` bằng `null`, SQL trở thành:

```sql
DELETE FROM orders
```

`<where>` đã làm đúng chức năng: không tạo mệnh đề rỗng. Nhưng phạm vi xóa đã mở rộng ra toàn bảng.

Với thao tác yêu cầu xác định một đơn hàng, hợp đồng nên yêu cầu ID và phạm vi tenant rõ ràng:

```java
int deleteById(
    @Param("tenantId") long tenantId,
    @Param("id") long id
);
```

```xml
<delete id="deleteById">
    DELETE FROM orders
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</delete>
```

Trong trường hợp mọi điều kiện đều bắt buộc, một `WHERE` tĩnh có thể rõ ràng hơn. Với `UPDATE`, việc dùng `<set>` để ghép các cột cũng không thay thế yêu cầu kiểm soát phần `WHERE`.

Số hàng bị tác động có thể được dùng để xác nhận kỳ vọng của thao tác nghiệp vụ, chẳng hạn một câu xóa theo ID dự kiến tác động tối đa một hàng.

## 10. So sánh với WHERE 1 = 1 và trim

### WHERE 1 = 1

Một lựa chọn khác là:

```xml
WHERE 1 = 1
<if test="status != null">
    AND status = #{status}
</if>
```

Cách này giữ phần `WHERE` luôn hợp lệ khi thêm các điều kiện bằng `AND`. Nó không sai chỉ vì có `1 = 1`, nhưng người viết phải chấp nhận một điều kiện nền không mang thông tin lọc.

`<where>` giúp diễn đạt trực tiếp rằng mệnh đề chỉ tồn tại khi có nội dung:

```xml
<where>
    <if test="status != null">
        AND status = #{status}
    </if>
</where>
```

Cả hai cách đều không tự ngăn truy vấn rộng khi thiếu bộ lọc. Hãy chọn một quy ước nhất quán; không ghép `WHERE 1 = 1` bên ngoài với một `<where>` tạo thêm `WHERE`.

### trim

`<where>` là một phần tử chuyên biệt trong nhóm xử lý tiền tố và hậu tố của MyBatis. Khi cần quy tắc khác, có thể dùng `<trim>`.

Ví dụ thường gặp để diễn đạt ý tưởng tương tự:

```xml
<trim prefix="WHERE" prefixOverrides="AND |OR ">
    <if test="status != null">
        AND status = #{status}
    </if>
</trim>
```

Trong `prefixOverrides`, dấu `|` phân cách các tiền tố và khoảng trắng là một phần quan trọng của quy tắc. Đoạn tùy chỉnh trên liệt kê các tiền tố có dấu cách; không nên mặc định nó có mọi biến thể khoảng trắng mà `<where>` đã chuẩn bị sẵn.

Với nhu cầu chuẩn là thêm `WHERE` và bỏ toán tử mở đầu, ưu tiên `<where>` giúp người đọc nhận ra ý định nhanh hơn. Dùng `<trim>` khi thực sự cần điều chỉnh hành vi.

## 11. Kiểm tra SQL tạo ra theo tổ hợp tham số

Không nên chỉ kiểm tra trường hợp có đủ tất cả bộ lọc. Những lỗi mở đầu thường xuất hiện khi điều kiện đầu tiên bị bỏ.

Với mapper tìm kiếm đơn hàng, các trường hợp quan trọng là:

| Tham số | Điều cần xác nhận |
| --- | --- |
| Không có bộ lọc | Không có `WHERE` rỗng; hành vi truy vấn rộng phù hợp hợp đồng. |
| Chỉ có `status` | Không có `WHERE AND`. |
| Chỉ có `customerId` | Nhánh ở giữa vẫn trở thành điều kiện đầu hợp lệ. |
| Chỉ có `minTotal=0` | Điều kiện giá trị 0 vẫn được giữ khi đó là bộ lọc hợp lệ. |
| Có cả ba bộ lọc | Các điều kiện nối bằng `AND`, tham số đúng thứ tự. |
| Có tenant, không có bộ lọc tùy chọn | Điều kiện tenant vẫn còn. |
| Có nhóm dùng `OR` | Dấu ngoặc giữ đúng phạm vi với các điều kiện bắt buộc. |
| Danh sách ID rỗng | Kết quả theo đúng ý nghĩa đã quy định. |

Có thể quan sát SQL và tham số qua log MyBatis hoặc công cụ ghi nhận JDBC trong môi trường kiểm thử. Khi cần xem SQL động được tạo ra trước khi thực thi, có thể dùng `BoundSql`:

```java
Configuration configuration =
    sqlSessionFactory.getConfiguration();

MappedStatement statement = configuration.getMappedStatement(
    "com.example.order.OrderMapper.find"
);

Map<String, Object> parameters = new HashMap<>();
parameters.put("query", query);

BoundSql boundSql = statement.getBoundSql(parameters);

String sql = boundSql.getSql();
List<ParameterMapping> mappings =
    boundSql.getParameterMappings();
```

Map ở ví dụ phản ánh tên `query` mà XML đang tham chiếu. Nếu kiểm tra một mapper có nhiều tham số, cần cung cấp đầy đủ những tên mà statement sử dụng.

`BoundSql` giúp kiểm tra hình dạng SQL và ánh xạ placeholder; nó không chứng minh câu lệnh được cơ sở dữ liệu chấp nhận hoặc trả đúng dữ liệu. Các trường hợp quan trọng vẫn cần được xác nhận với cơ sở dữ liệu của ứng dụng.

Khi so sánh chuỗi SQL trong kiểm thử, có thể chuẩn hóa khoảng trắng không có ý nghĩa để tránh phụ thuộc việc xuống dòng. Không nên xóa hoặc sửa các token SQL đến mức làm che khuất một lỗi cấu trúc.

## 12. Các giới hạn cần nhớ khi đọc mapper

`<where>` không thực hiện những việc sau:

- Xác thực rằng biểu thức SQL trong từng nhánh là hợp lệ.
- Bổ sung dấu ngoặc cho nhóm `AND` và `OR`.
- Chuyển một điều kiện ở `WHERE` sang `JOIN ... ON` hoặc `HAVING`.
- Bảo vệ phạm vi dữ liệu khi các bộ lọc bắt buộc bị bỏ.
- Xử lý SQL injection nếu người viết chèn dữ liệu không tin cậy bằng `${...}`.
- Tự sửa tên thuộc tính sai hoặc biểu thức OGNL không hợp lệ.

Giá trị tìm kiếm vẫn nên được truyền qua `#{...}` để MyBatis ánh xạ và bind tham số JDBC. Cấu trúc bảng, cột và các mảnh SQL phải do mapper kiểm soát.

Khi một truy vấn sai, hãy phân biệt ba lớp trách nhiệm:

1. Biểu thức OGNL quyết định nhánh nào xuất hiện.
2. `<where>` xử lý mệnh đề mở đầu và một toán tử đầu phù hợp.
3. SQL cùng thiết kế nghiệp vụ quyết định tập dữ liệu và ý nghĩa cuối cùng.

Giữ ba lớp này rõ ràng giúp mapper ngắn hơn: mỗi nhánh tạo một predicate có chủ định, `<where>` quản lý phần mở đầu, còn service và điều kiện bắt buộc giữ đúng phạm vi của ca sử dụng.
