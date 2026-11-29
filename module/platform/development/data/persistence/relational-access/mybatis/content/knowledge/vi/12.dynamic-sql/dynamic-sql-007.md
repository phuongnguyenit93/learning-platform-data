# Duyệt collection bằng foreach

Trong MyBatis, một tham số Mapper có thể chứa nhiều giá trị: danh sách ID cần tìm, tập trạng thái được phép lấy hoặc các hàng cần chèn. Phần tử `<foreach>` giúp tạo một mảnh SQL lặp lại từ những phần tử đó, đồng thời ánh xạ mỗi giá trị về tham số JDBC.

Ví dụ, một danh sách ba ID có thể tạo:

```sql
WHERE id IN (?, ?, ?)
```

`<foreach>` tạo cấu trúc câu SQL trong quá trình xử lý SQL động. Nó không tự gọi Mapper một lần cho từng phần tử và cũng không tự chuyển thao tác thành JDBC batch.

Trong chương **SQL động** của module **MYBATIS**, sử dụng `<foreach>` đúng cách giúp chủ động viết SQL cho dữ liệu theo tập, giữ việc bind tham số nhất quán và kiểm soát các trường hợp như collection rỗng, phần tử `null` hoặc danh sách quá lớn.

## 1. Ví dụ cơ bản: tìm theo danh sách ID

### Phương thức Mapper

```java
public interface ProductMapper {
    List<Product> findByIds(@Param("ids") List<Long> ids);
}
```

`@Param("ids")` cung cấp tên rõ ràng để XML tham chiếu. Ví dụ đầu tiên giả định danh sách đã được xác thực là không rỗng và không có phần tử `null`.

### Mapper XML

```xml
<select id="findByIds"
        resultType="com.example.product.Product">
    SELECT id, name, price
    FROM products
    WHERE id IN
    <foreach collection="ids"
             item="productId"
             open="("
             separator=","
             close=")">
        #{productId}
    </foreach>
    ORDER BY id
</select>
```

Với:

```java
List<Long> ids = List.of(12L, 25L, 40L);
List<Product> products = mapper.findByIds(ids);
```

SQL được tạo có dạng:

```sql
SELECT id, name, price
FROM products
WHERE id IN (?, ?, ?)
ORDER BY id
```

Các giá trị được bind theo thứ tự duyệt là `12`, `25`, `40`.

Việc dùng cùng tên `productId` trong phần thân không khiến ba placeholder đều nhận giá trị cuối. MyBatis duy trì ánh xạ cho từng lần lặp để bind đúng phần tử tương ứng.

Không cần tự ghép chuỗi `"12,25,40"` ở Java rồi chèn vào SQL.

## 2. Ý nghĩa các thuộc tính

| Thuộc tính | Vai trò |
| --- | --- |
| `collection` | Biểu thức xác định collection, mảng hoặc Map cần duyệt. |
| `item` | Tên biến đại diện cho phần tử hiện tại; với Map là giá trị của entry. |
| `index` | Tên biến đại diện cho chỉ số hoặc khóa; ý nghĩa phụ thuộc loại dữ liệu. |
| `open` | Văn bản đặt trước phần lặp khi vòng lặp được tạo. |
| `close` | Văn bản đặt sau phần lặp. |
| `separator` | Văn bản ngăn cách các phần thân được tạo. |
| `nullable` | Ở phiên bản hỗ trợ, cho phép quy định cách xử lý khi biểu thức collection cho kết quả `null`. |

Trong ví dụ `IN`:

```xml
open="("
separator=","
close=")"
```

tạo cấu trúc:

```text
( phần-tử-1 , phần-tử-2 , phần-tử-3 )
```

Dấu phẩy chỉ xuất hiện giữa các phần tử, không cần tự xử lý dấu phẩy cuối.

### Không viết dấu phân cách hai lần

Cách sau có thể tạo dấu phẩy thừa:

```xml
<foreach collection="ids" item="id" separator=",">
    #{id},
</foreach>
```

Dấu phẩy đã có trong phần thân lại được thêm bởi `separator`. Hãy để một nơi chịu trách nhiệm:

```xml
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

Với biểu thức Boolean, dấu phân cách cũng có thể là ` OR ` hoặc ` AND `. Khi đó, khoảng trắng giúp tách các token SQL rõ ràng.

## 3. collection tham chiếu tới tên nào?

Tên trong `collection` phải phù hợp với cách tham số được đưa vào ngữ cảnh MyBatis.

### 3.1. Một tham số được đặt tên

```java
List<Product> findByIds(@Param("ids") List<Long> ids);
```

```xml
<foreach collection="ids" item="id" ...>
    #{id}
</foreach>
```

Trong các đoạn rút gọn có `...`, cần thay bằng những thuộc tính và nội dung thực tế khi đưa vào mapper.

### 3.2. Nhiều tham số

```java
List<Product> findForShop(
    @Param("shopId") long shopId,
    @Param("ids") List<Long> ids
);
```

```xml
SELECT id, name, price
FROM products
WHERE shop_id = #{shopId}
  AND id IN
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

Tên `ids` là tên từ `@Param`, không phải tên bảng hay tên cột SQL.

### 3.3. Collection nằm trong đối tượng tìm kiếm

```java
List<Product> search(
    @Param("query") ProductSearch query
);
```

Nếu `ProductSearch` có thuộc tính `categoryIds`:

```xml
<foreach collection="query.categoryIds"
         item="categoryId"
         open="("
         separator=","
         close=")">
    #{categoryId}
</foreach>
```

Đường dẫn `query.categoryIds` được đánh giá trên đối tượng Java. Nếu `query` có thể `null`, cần bảo vệ trước khi truy cập thuộc tính con.

### 3.4. Tham số không có @Param

Với một số kiểu tham số đơn, MyBatis có những tên quy ước như `list`, `collection` hoặc `array`. Không nên suy luận rằng mọi collection đều có tên `list`, hoặc tên biến trong source Java luôn dùng được trong XML.

Dùng `@Param` cho collection giúp mapper ổn định và dễ đọc, nhất là khi sau này thêm một tham số khác vào phương thức.

Nếu gặp lỗi “không tìm thấy tham số”, hãy đối chiếu tên trong `collection` với cấu trúc tham số thực tế trước khi sửa câu SQL.

## 4. item và index theo từng loại dữ liệu

### List, Set, Iterable và mảng

Với kiểu lặp theo phần tử, `item` là phần tử hiện tại và `index` thường là chỉ số lần lặp bắt đầu từ 0.

```xml
<foreach collection="ids"
         item="id"
         index="position"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

`position` là chỉ số của phần tử trong quá trình duyệt. Nó không phải khóa chính trong cơ sở dữ liệu.

Nếu chỉ cần giá trị ID, không cần khai báo `index`.

MyBatis có thể duyệt những kiểu đầu vào như `Iterable`, Map và mảng. Thứ tự tạo placeholder phụ thuộc thứ tự duyệt của đối tượng:

- List giữ thứ tự phần tử của List.
- Mảng giữ thứ tự chỉ số.
- Set không có cùng một bảo đảm thứ tự cho mọi cách triển khai.
- Với Map, thứ tự phụ thuộc cách triển khai Map.

Đừng để ý nghĩa nghiệp vụ phụ thuộc thứ tự duyệt của một cấu trúc không cam kết thứ tự.

### Map: index là khóa, item là giá trị

Giả sử cần tìm tồn kho theo ngưỡng riêng cho từng sản phẩm:

```java
List<StockRow> findByMinimums(
    @Param("minimums") Map<Long, Integer> minimums
);
```

Trong đó:

```text
khóa 12 -> ngưỡng 5
khóa 25 -> ngưỡng 10
```

Với Map không rỗng:

```xml
<select id="findByMinimums"
        resultType="com.example.stock.StockRow">
    SELECT product_id AS productId, quantity
    FROM stock
    WHERE
    <foreach collection="minimums"
             index="productId"
             item="minimumQuantity"
             open="("
             separator=" OR "
             close=")">
        (
            product_id = #{productId}
            AND quantity >= #{minimumQuantity}
        )
    </foreach>
</select>
```

SQL có dạng:

```sql
WHERE (
    (product_id = ? AND quantity >= ?)
    OR
    (product_id = ? AND quantity >= ?)
)
```

Ở đây, khóa Map cũng được bind như một giá trị. Nó không được chuyển thành tên cột SQL.

Cần xử lý Map rỗng hoặc `null` theo hợp đồng trước khi chạy statement, tương tự List. Không vì Map có kiểu khóa `Long` mà giả định nó luôn có ít nhất một entry.

## 5. Duyệt danh sách đối tượng

Phần tử không nhất thiết là một giá trị đơn. Nó có thể là JavaBean chứa nhiều thuộc tính.

Giả sử mỗi khóa đơn hàng gồm mã cửa hàng và số đơn:

```java
public class OrderKey {
    private Long shopId;
    private String orderNumber;

    // Getter và setter.
}
```

Mapper:

```java
List<OrderRow> findByKeys(
    @Param("keys") List<OrderKey> keys
);
```

Với danh sách đã được xác thực:

```xml
<select id="findByKeys"
        resultType="com.example.order.OrderRow">
    SELECT id,
           shop_id AS shopId,
           order_number AS orderNumber
    FROM orders
    WHERE
    <foreach collection="keys"
             item="key"
             open="("
             separator=" OR "
             close=")">
        (
            shop_id = #{key.shopId}
            AND order_number = #{key.orderNumber}
        )
    </foreach>
</select>
```

Mỗi lần lặp tạo một cặp điều kiện có dấu ngoặc. Dấu ngoặc giữ đúng quan hệ giữa các phần tử, nhất là khi ghép thêm điều kiện bắt buộc bên ngoài.

Một số cơ sở dữ liệu hỗ trợ cú pháp tuple như `(shop_id, order_number) IN ((?, ?), (?, ?))`. Nếu dùng cú pháp đó, cần kiểm tra dialect và kế hoạch thực thi của cơ sở dữ liệu thực tế.

Không dùng tên `item` trùng với một tham số bên ngoài nếu điều đó khiến mapper khó phân biệt dữ liệu. Các tên như `key`, `row`, `categoryId` thường thể hiện ý nghĩa tốt hơn.

## 6. Collection rỗng là một quyết định nghiệp vụ

Đây là tình huống quan trọng nhất khi dùng `<foreach>`.

Với đoạn:

```xml
WHERE id IN
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

nếu collection không có phần tử, vòng lặp không tạo phần `open`, `close` và phần thân. Phần SQL viết bên ngoài vẫn còn:

```sql
WHERE id IN
```

Đây không phải câu SQL hợp lệ.

### 6.1. Danh sách là bộ lọc tùy chọn

Nếu quy ước `ids=null` hoặc rỗng nghĩa là không áp dụng bộ lọc ID:

```xml
<where>
    shop_id = #{shopId}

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

Khi danh sách rỗng, truy vấn vẫn lấy dữ liệu theo `shopId`.

Chỉ dùng cách này nếu truy vấn rộng hơn đúng với yêu cầu. Việc thêm một `<if>` để tránh lỗi cú pháp có thể vô tình làm thay đổi phạm vi dữ liệu.

### 6.2. Danh sách xác định chính xác tập cần lấy

Nếu `findByIds(emptyList)` phải trả danh sách rỗng, có thể không gọi Mapper:

```java
public List<Product> findProducts(List<Long> ids) {
    if (ids == null) {
        throw new IllegalArgumentException("ids must not be null");
    }

    if (ids.isEmpty()) {
        return List.of();
    }

    return productMapper.findByIds(ids);
}
```

Ví dụ tách rõ `null` là đầu vào không hợp lệ, còn danh sách rỗng là yêu cầu không có ID nào. Có thể chọn hợp đồng khác, nhưng cần nhất quán.

Nếu muốn statement tự biểu đạt kết quả rỗng:

```xml
<select id="findByIds"
        resultType="com.example.product.Product">
    SELECT id, name, price
    FROM products
    <where>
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
    ORDER BY id
</select>
```

Trong thiết kế này, `null` và rỗng đều cho kết quả không có hàng. Nếu hợp đồng coi `null` là lỗi, vẫn cần xác thực ở Java.

### 6.3. nullable không định nghĩa ý nghĩa của tập rỗng

Ở các phiên bản MyBatis có hỗ trợ, có thể gặp:

```xml
<foreach collection="ids"
         item="id"
         nullable="true"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

`nullable="true"` cho phép vòng lặp bỏ qua khi biểu thức collection cho kết quả `null`, thay vì báo lỗi cho trường hợp đó. Thiết lập chung `nullableOnForEach` cũng liên quan tới lựa chọn này khi được phiên bản đang dùng hỗ trợ.

Cấu hình đó không tự:

- Xóa phần `id IN` viết bên ngoài vòng lặp.
- Tạo điều kiện `1 = 0`.
- Quyết định bỏ bộ lọc hay trả kết quả rỗng.
- Loại các phần tử `null` bên trong collection.
- Bảo vệ truy vấn cập nhật hoặc xóa khỏi phạm vi quá rộng.

Cần kiểm tra khả năng hỗ trợ của phiên bản và giữ quy tắc nghiệp vụ rõ ràng bằng xác thực hoặc các nhánh SQL phù hợp.

## 7. Lọc phần tử bên trong foreach cần được cân nhắc

Có thể đặt `<if>` trong vòng lặp:

```xml
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    <if test="id != null">
        #{id}
    </if>
</foreach>
```

MyBatis quản lý dấu phân cách theo phần nội dung được tạo, nên không cần tự tính vị trí cuối để thêm dấu phẩy.

Tuy nhiên, danh sách có phần tử nhưng tất cả phần tử đều bị bỏ có thể vẫn để lại cặp ngoặc không có nội dung, chẳng hạn `()`. Vì vậy, việc kiểm tra collection không rỗng trước vòng lặp chưa đủ nếu phần thân lại loại bỏ mọi phần tử.

Thường nên chuẩn bị collection hợp lệ ở Java trước khi gọi Mapper:

1. Quy định có chấp nhận phần tử `null` hay không.
2. Nếu được phép loại bỏ, tạo danh sách đã được làm sạch.
3. Đánh giá lại trường hợp danh sách sau xử lý bị rỗng.
4. Gọi statement với một tập dữ liệu có hợp đồng rõ ràng.

Không nên âm thầm bỏ các hàng lỗi trong một thao tác nghiệp vụ cần xử lý đầy đủ toàn bộ đầu vào.

## 8. Chèn nhiều hàng bằng foreach

`<foreach>` còn có thể tạo các nhóm giá trị trong một câu `INSERT`.

Giả sử `NewProduct` có các thuộc tính `sku`, `name`, `price`:

```java
int insertMany(@Param("rows") List<NewProduct> rows);
```

```xml
<insert id="insertMany">
    INSERT INTO products (sku, name, price)
    VALUES
    <foreach collection="rows"
             item="row"
             separator=",">
        (
            #{row.sku},
            #{row.name},
            #{row.price}
        )
    </foreach>
</insert>
```

Với hai phần tử, SQL có dạng:

```sql
INSERT INTO products (sku, name, price)
VALUES (?, ?, ?),
       (?, ?, ?)
```

Đây là một câu lệnh SQL có nhiều hàng giá trị. Cú pháp, giới hạn kích thước và hành vi trả khóa sinh tự động cần được kiểm tra theo cơ sở dữ liệu, JDBC driver và cấu hình MyBatis đang dùng.

Phương thức không nên được gọi với `rows` rỗng vì phần `INSERT ... VALUES` nằm ngoài vòng lặp sẽ không có dữ liệu theo sau. Service có thể trả về 0 hoặc từ chối đầu vào, tùy hợp đồng.

### foreach không đồng nghĩa với ExecutorType.BATCH

| Cách làm | Đặc điểm |
| --- | --- |
| Một `INSERT ... VALUES` có `foreach` | Tạo một statement chứa nhiều nhóm giá trị. |
| Gọi nhiều statement với executor batch | Gom các thao tác JDBC theo cơ chế batch của executor và driver. |
| Lặp ở Java với executor thông thường | Có thể thực thi nhiều lần riêng biệt, tùy cấu hình và cách gọi. |

Không nên dùng:

```xml
<foreach collection="rows" item="row" separator=";">
    UPDATE products
    SET price = #{row.price}
    WHERE id = #{row.id}
</foreach>
```

rồi mặc định đó là batch. Nó đang tạo văn bản chứa nhiều statement ngăn bằng dấu chấm phẩy. Việc thực thi phụ thuộc driver và cấu hình hỗ trợ nhiều statement, không có cùng hợp đồng với JDBC batch.

Lựa chọn cách ghi nhiều hàng cần dựa trên số lượng dữ liệu, dialect, việc lấy khóa sinh, nhu cầu giao dịch và cách xử lý lỗi.

## 9. Bind giá trị bằng #{...}

Cách phù hợp:

```xml
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

Mỗi giá trị được bind qua JDBC.

Cách cần tránh với dữ liệu không tin cậy:

```xml
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    ${id}
</foreach>
```

`${id}` chèn trực tiếp văn bản vào SQL, làm mất cơ chế bind giá trị và có thể tạo SQL injection.

Tương tự, không nhận một chuỗi chứa sẵn danh sách từ request rồi dùng:

```xml
WHERE id IN (${rawIds})
```

Hãy chuyển đầu vào thành collection đúng kiểu, xác thực rồi dùng `foreach` với `#{...}`.

Tên cột, tên bảng và các từ khóa không được biến thành giá trị SQL chỉ bằng placeholder. Nếu cần lựa chọn định danh, hãy dùng các nhánh SQL cố định hoặc danh sách giá trị được phép do ứng dụng kiểm soát; không dùng collection tùy ý từ request làm danh sách cột.

## 10. Null, trùng lặp và thứ tự kết quả

### Phần tử null không có nghĩa là IS NULL

```sql
WHERE id IN (?, ?)
```

nếu một placeholder được bind bằng `NULL`, nó không tương đương với thêm `id IS NULL`. SQL có quy tắc logic ba giá trị khi so sánh với `NULL`.

Nếu nghiệp vụ cần cả các hàng có cột `NULL`, cần viết nhánh `IS NULL` một cách chủ định.

Với `NOT IN`, phần tử `NULL` đặc biệt dễ làm tập kết quả khác kỳ vọng vì phép so sánh có thể trở thành UNKNOWN. Nên xác thực hoặc chuẩn hóa tập đầu vào theo hợp đồng, thay vì để `NULL` lọt vào danh sách một cách vô ý.

### ID trùng không tạo thứ tự hay số lần trả về tương ứng

```text
ids = [25, 12, 25]
```

Một truy vấn `WHERE id IN (...)` không có nghĩa “trả hàng 25, rồi hàng 12, rồi lại hàng 25”. Nếu `id` là khóa duy nhất và truy vấn chỉ đọc bảng đó, mỗi hàng phù hợp vẫn xuất hiện một lần.

Có thể loại ID trùng trước khi tạo SQL nếu việc đó không thay đổi yêu cầu. Nó giảm số placeholder và độ dài câu lệnh.

### Thứ tự đầu vào không quyết định thứ tự đầu ra

Cơ sở dữ liệu không bảo đảm trả kết quả theo thứ tự các giá trị trong `IN`. Nếu cần thứ tự ổn định, hãy dùng `ORDER BY`.

Nếu phải giữ đúng thứ tự đầu vào, cần thiết kế riêng, chẳng hạn lấy dữ liệu thành Map rồi sắp xếp lại ở Java, đồng thời quy định cách xử lý ID không tồn tại và ID lặp. Không suy luận thứ tự chỉ từ cách MyBatis duyệt List.

## 11. Giới hạn số phần tử và kích thước SQL

Một collection càng lớn thì SQL được tạo càng dài và số tham số JDBC càng nhiều.

Nếu mỗi hàng insert có ba cột được bind, danh sách 1.000 hàng sẽ tạo khoảng 3.000 placeholder, chưa tính những tham số khác.

Giới hạn thực tế có thể đến từ:

- Số tham số tối đa của một statement.
- Số phần tử cho phép trong `IN`.
- Kích thước câu SQL hoặc gói tin.
- Chi phí phân tích và lập kế hoạch truy vấn.
- Bộ nhớ phía ứng dụng, driver và cơ sở dữ liệu.
- Thời gian giữ kết nối và giao dịch.

Không có một kích thước chunk phù hợp cho mọi hệ quản trị và mọi schema. Hãy đo trên hệ thống thực tế.

Với dữ liệu lớn, có thể cân nhắc:

- Chia đầu vào thành các đợt có giới hạn.
- Dùng JDBC batch cho dạng ghi dữ liệu phù hợp.
- Dùng bảng tạm hoặc cơ chế truyền tập dữ liệu mà cơ sở dữ liệu hỗ trợ.
- Đưa tập cần lọc vào một cấu trúc có thể JOIN, nếu hợp đồng và hạ tầng cho phép.

Khi chia truy vấn đọc thành nhiều đợt, cần xử lý việc gộp kết quả, trùng lặp, thứ tự và tính nhất quán. Không áp dụng phân trang độc lập cho từng chunk rồi mặc định kết quả ghép lại tương đương một truy vấn phân trang toàn cục.

Với ghi dữ liệu nhiều đợt, ranh giới giao dịch quyết định các đợt cùng commit hay có thể thành công một phần. `<foreach>` không tự định nghĩa ranh giới đó.

## 12. Thao tác cập nhật hoặc xóa theo tập ID

Một mapper xóa theo danh sách thường có cấu trúc:

```xml
<delete id="deleteByIds">
    DELETE FROM products
    WHERE shop_id = #{shopId}
      AND id IN
    <foreach collection="ids"
             item="id"
             open="("
             separator=","
             close=")">
        #{id}
    </foreach>
</delete>
```

Hợp đồng cần yêu cầu `ids` không rỗng và `shopId` hợp lệ trước khi gọi.

Không sửa lỗi tập rỗng bằng cách tùy tiện bỏ toàn bộ `AND id IN (...)` trong thao tác này. Khi đó, câu xóa có thể tác động mọi sản phẩm trong cửa hàng.

Nếu cần mapper tự bảo vệ trường hợp không có ID, có thể dùng `<choose>` với nhánh `AND 1 = 0`, hoặc trả về 0 tại service theo hợp đồng đã xác định.

Phạm vi cửa hàng, tenant hoặc quyền truy cập phải được giữ rõ ràng. Một danh sách ID do client gửi không tự chứng minh rằng người gọi được phép thao tác trên tất cả các hàng đó.

## 13. Kiểm chứng mapper dùng foreach

Các trường hợp nên bao phủ:

| Đầu vào | Điều cần xác nhận |
| --- | --- |
| Collection `null` | Bị từ chối, được bỏ qua hay cho kết quả rỗng đúng hợp đồng. |
| Collection rỗng | Không sinh `IN` thiếu nội dung hoặc thao tác rộng ngoài ý muốn. |
| Một phần tử | Một placeholder, không có dấu phẩy thừa. |
| Nhiều phần tử | Số placeholder và giá trị bind phù hợp. |
| Có phần tử `null` | Được xử lý đúng quy tắc đã chọn. |
| Có phần tử trùng | Kết quả và chi phí phù hợp kỳ vọng. |
| Danh sách đối tượng | Mỗi thuộc tính được bind từ đúng phần tử. |
| Map | `index` lấy khóa, `item` lấy giá trị. |
| Collection lớn | Không vượt giới hạn hệ thống; chiến lược chunk đúng. |
| Không tìm thấy một số ID | Cách biểu diễn kết quả thiếu được xác định. |

Khi quan sát SQL, hãy phân biệt:

1. Văn bản SQL sau khi `foreach` được mở rộng.
2. Số lượng placeholder.
3. Giá trị và kiểu của các tham số được bind.
4. Số lần statement thực sự được thực thi.
5. Kết quả hoặc số hàng bị tác động.

Ví dụ, ba phần tử trong `IN` thường tạo ba placeholder trong một statement, không phải ba câu SELECT. Ngược lại, một vòng lặp Java gọi Mapper ba lần vẫn có thể tạo ba lần thực thi dù mỗi statement chỉ có một placeholder.

Việc kiểm chứng hình dạng SQL giúp phát hiện lỗi cấu trúc. Kiểm thử với cơ sở dữ liệu thực tế còn cần để xác nhận dialect, cách bind, ngữ nghĩa `NULL`, giới hạn tham số và hành vi ghi dữ liệu.

## 14. Quy ước sử dụng nhất quán

Một mapper dùng `foreach` dễ đọc khi giữ được các quy ước sau:

- Đặt tên collection bằng `@Param` hoặc đường dẫn JavaBean rõ ràng.
- Đặt `item` theo ý nghĩa phần tử và chỉ dùng `index` khi cần.
- Để `separator` quản lý dấu phân cách.
- Bind dữ liệu bằng `#{...}`.
- Quy định `null`, rỗng và phần tử `null` trước khi viết SQL.
- Giữ các điều kiện phạm vi bắt buộc trong truy vấn.
- Giới hạn kích thước đầu vào và chọn cách xử lý theo tập phù hợp.
- Phân biệt tạo một SQL nhiều giá trị với thực thi JDBC batch.

`<foreach>` giúp chuyển cấu trúc collection Java thành cấu trúc SQL có tham số. Giá trị của nó nằm ở việc tạo câu lệnh rõ ràng và nhất quán; quyết định về tập rỗng, quyền truy cập, thứ tự kết quả và giao dịch vẫn cần được thiết kế theo từng ca sử dụng.
