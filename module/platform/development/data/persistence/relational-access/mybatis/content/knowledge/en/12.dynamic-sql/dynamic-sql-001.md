# Vai trò của OGNL trong biểu thức điều kiện

Khi viết SQL động bằng MyBatis, ứng dụng thường cần thêm hoặc bỏ một điều kiện theo tham số đầu vào: chỉ lọc theo tên khi có từ khóa, chỉ lọc theo giá khi có giới hạn, hoặc chỉ tạo mệnh đề `IN` khi danh sách ID có phần tử.

OGNL (*Object-Graph Navigation Language*) là ngôn ngữ biểu thức được MyBatis sử dụng để đọc dữ liệu từ ngữ cảnh tham số và đánh giá những điều kiện đó. OGNL giúp MyBatis quyết định **mảnh SQL nào được đưa vào câu lệnh**, trước khi câu SQL được gửi tới cơ sở dữ liệu.

Trong chương **SQL động** của module **MYBATIS**, hiểu OGNL là bước nền để chủ động viết SQL có điều kiện và ánh xạ tham số Java nhất quán. Bài này tập trung vào các biểu thức trong mapper XML; những script XML được dùng qua `<script>` trong annotation cũng có cùng nhóm khái niệm này.

## 1. OGNL đứng ở đâu trong quá trình thực thi?

Xét mapper XML:

```xml
<select id="findProducts"
        resultType="com.example.product.Product">
    SELECT id, name, price
    FROM products
    <where>
        <if test="name != null and name != ''">
            AND name = #{name}
        </if>
    </where>
</select>
```

Giả sử tham số có thuộc tính `name`, MyBatis xử lý theo trình tự:

1. Tạo ngữ cảnh dựa trên tham số của lời gọi Mapper.
2. Dùng OGNL đánh giá biểu thức `name != null and name != ''`.
3. Nếu điều kiện đúng, giữ lại mảnh SQL trong `<if>`; nếu sai, bỏ mảnh đó.
4. `<where>` xử lý từ khóa `WHERE` và tiền tố `AND` hoặc `OR` phù hợp.
5. Tạo câu lệnh có dấu `?` và các ánh xạ tham số cho JDBC.
6. Gán giá trị tham số rồi thực thi truy vấn.

Với `name = "Keyboard"`, câu SQL có dạng:

```sql
SELECT id, name, price
FROM products
WHERE name = ?
```

Với `name = null`, điều kiện bị bỏ:

```sql
SELECT id, name, price
FROM products
```

OGNL được đánh giá ở phía Java. Cơ sở dữ liệu không nhận biểu thức `name != null and name != ''` trong thuộc tính `test`.

### Phân biệt điều kiện OGNL và điều kiện SQL

```xml
<if test="minPrice != null">
    AND price >= #{minPrice}
</if>
```

Ở đây có hai câu hỏi khác nhau:

| Thành phần | Nơi được đánh giá | Câu hỏi được trả lời |
| --- | --- | --- |
| `minPrice != null` | MyBatis, dựa trên tham số Java | Có thêm bộ lọc giá hay không? |
| `price >= ?` | Cơ sở dữ liệu, trên từng hàng | Hàng hiện tại có giá thỏa giới hạn hay không? |

Không thể dùng tên cột trong bảng như thể OGNL đang duyệt từng hàng của cơ sở dữ liệu. Tên trong `test` phải có ý nghĩa trong ngữ cảnh tham số của Mapper.

## 2. OGNL đọc dữ liệu từ đâu?

Đối tượng gốc phụ thuộc cách khai báo tham số của phương thức Mapper. Vì vậy, trước khi viết biểu thức, cần xác định tên nào có thể được truy cập.

### 2.1. Một JavaBean không có `@Param`

```java
public interface ProductMapper {
    List<Product> findProducts(ProductSearch query);
}
```

Giả sử `ProductSearch` có `getKeyword()` và `getMinPrice()`, mapper có thể truy cập trực tiếp các thuộc tính:

```xml
<if test="keyword != null and keyword.trim().length() > 0">
    AND name LIKE #{keyword}
</if>

<if test="minPrice != null">
    AND price >= #{minPrice}
</if>
```

Tên biến Java `query` trong chữ ký phương thức không tự động trở thành tiền tố bắt buộc trong XML. Với một JavaBean làm tham số gốc, đường dẫn thông thường bắt đầu từ thuộc tính của JavaBean.

Ví dụ trên chỉ minh họa cách truy cập thuộc tính; `LIKE #{keyword}` không tự thêm ký tự đại diện `%`.

### 2.2. Đặt tên tham số bằng `@Param`

Để tên trong mapper rõ ràng, có thể khai báo:

```java
public interface ProductMapper {
    List<Product> findProducts(
        @Param("query") ProductSearch query
    );
}
```

Khi đó biểu thức dùng tiền tố `query`:

```xml
<if test="query != null and query.minPrice != null">
    AND price >= #{query.minPrice}
</if>
```

Nếu có nhiều tham số, đặt tên cho từng tham số:

```java
List<Product> findProducts(
    @Param("shopId") long shopId,
    @Param("query") ProductSearch query
);
```

```xml
SELECT id, name, price
FROM products
<where>
    shop_id = #{shopId}
    <if test="query != null and query.minPrice != null">
        AND price >= #{query.minPrice}
    </if>
</where>
```

`shopId` và `query` là các tên được đưa vào ngữ cảnh tham số. Không nên dựa vào việc tên biến trong source Java luôn sẵn có, vì hành vi đó còn phụ thuộc thông tin tham số khi biên dịch và cấu hình liên quan.

### 2.3. Thuộc tính lồng nhau

OGNL có thể đi qua đồ thị đối tượng:

```xml
<if test="query != null
          and query.supplier != null
          and query.supplier.countryCode != null">
    AND supplier_country = #{query.supplier.countryCode}
</if>
```

Các đoạn `query.supplier` và `query.supplier.countryCode` truy cập thuộc tính JavaBean, thường thông qua getter.

Đường dẫn càng sâu càng cần kiểm soát giá trị `null`. Với biểu thức dùng `and`, điều kiện phía sau chỉ cần được đánh giá khi điều kiện phía trước đúng. Vì vậy, thứ tự kiểm tra ở trên bảo vệ việc truy cập các đối tượng con.

Nếu `query` có thể là `null`, viết ngay `query.supplier.countryCode != null` có thể làm quá trình tạo SQL thất bại trước khi JDBC được gọi.

### 2.4. Map, danh sách và các biến ngữ cảnh

Với Map, có thể đọc theo khóa:

```xml
<if test="filters['status'] != null">
    AND status = #{filters.status}
</if>
```

Ví dụ này giả định Mapper có tham số `@Param("filters") Map<String, Object> filters` và Map không `null`. Cú pháp dấu ngoặc hữu ích khi muốn thể hiện rõ một giá trị theo khóa, đặc biệt khi khóa có thể gây nhầm với thuộc tính của đối tượng Map.

Với collection, những thao tác thường dùng là kiểm tra `null`, `isEmpty()` hoặc `size()`:

```xml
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
```

Ví dụ giả định tham số được đặt tên `@Param("ids")`. Trong vòng `foreach`, tên `id` được ràng buộc cho phần tử hiện tại.

MyBatis còn cung cấp những tên có ý nghĩa riêng:

| Tên | Vai trò |
| --- | --- |
| `_parameter` | Đối tượng tham số gốc mà ngữ cảnh MyBatis đang sử dụng. Với nhiều tham số hoặc tham số có tên, đó có thể là cấu trúc chứa các tham số được đặt tên. |
| `_databaseId` | Mã cơ sở dữ liệu khi cấu hình `databaseIdProvider` cung cấp giá trị này. |
| Tên từ `<bind>` | Giá trị bổ sung được tính và đặt vào ngữ cảnh SQL động. |
| `item`, `index` trong `<foreach>` | Biến đại diện cho phần tử và chỉ số hoặc khóa trong phạm vi vòng lặp tương ứng. |

Không cần dùng `_parameter` cho mọi biểu thức. Đường dẫn ngắn, rõ và thống nhất với `@Param` thường dễ đọc hơn.

## 3. Cú pháp thường dùng trong điều kiện

OGNL hỗ trợ nhiều biểu thức hơn nhu cầu của một mapper thông thường. Với SQL động, nên ưu tiên những biểu thức nhỏ và rõ nghĩa.

| Nhu cầu | Ví dụ OGNL |
| --- | --- |
| Kiểm tra có giá trị | `query.minPrice != null` |
| So sánh bằng | `query.status == "ACTIVE"` hoặc `query.status eq "ACTIVE"` |
| So sánh khác | `query.status != null` hoặc `query.status ne null` |
| Kết hợp điều kiện | `query != null and query.active != null` |
| Một trong hai điều kiện | `query.keyword != null or query.categoryId != null` |
| Phủ định | `!ids.isEmpty()` hoặc `not ids.isEmpty()` |
| So sánh số | `query.minPrice >= 0` hoặc `query.minPrice ge 0` |
| Gọi phương thức | `query.keyword.trim().length() > 0` |
| Đọc thuộc tính lồng nhau | `query.supplier.countryCode` |
| Lấy phần tử theo chỉ số | `ids[0]`, sau khi đã kiểm tra danh sách có phần tử |

Đây là cú pháp biểu thức OGNL, không phải toàn bộ cú pháp Java. Đặc biệt, OGNL có quy tắc chuyển đổi kiểu riêng; không nên suy luận mọi kết quả từ cách Java so sánh các kiểu dữ liệu.

### Viết toán tử trong XML

Một biểu thức đúng theo OGNL vẫn phải hợp lệ theo cú pháp XML. Ký tự `<` và `&` không thể được chèn tùy ý vào giá trị thuộc tính.

Hai cách viết thường dùng:

```xml
<if test="query != null and query.quantity &lt; 10">
    AND quantity &lt; 10
</if>
```

```xml
<if test="query != null and query.quantity lt 10">
    AND quantity &lt; 10
</if>
```

Trong `test`, `lt` là toán tử OGNL. Trong phần SQL, `&lt;` được trình phân tích XML chuyển thành ký tự `<` trước khi gửi SQL đi.

Dùng `and` thay cho `&&` thường giúp mapper dễ đọc hơn và tránh phải viết `&amp;&amp;`.

## 4. Giá trị điều kiện và các bẫy chuyển đổi kiểu

### 4.1. Viết rõ điều mình muốn kiểm tra

MyBatis chuyển kết quả đánh giá biểu thức thành quyết định đúng hoặc sai. Với kết quả Boolean, nó dùng giá trị Boolean; với kết quả Number, số 0 được xem là sai và số khác 0 là đúng; với các kết quả còn lại, việc khác `null` có ý nghĩa quyết định.

Vì vậy, cách viết sau dễ gây hiểu nhầm:

```xml
<if test="query.keyword">
    AND name = #{query.keyword}
</if>
```

Không nên dùng nó như cách diễn đạt “chuỗi có nội dung”. Một chuỗi rỗng vẫn là đối tượng khác `null`.

Hãy viết điều kiện theo nhu cầu:

```xml
<if test="query != null
          and query.keyword != null
          and query.keyword.trim().length() > 0">
    AND name = #{query.keyword}
</if>
```

Điều kiện trên kiểm tra chuỗi sau khi bỏ khoảng trắng hai đầu có độ dài dương. Nếu nghiệp vụ yêu cầu chuẩn hóa khoảng trắng trước khi dùng giá trị, hãy chuẩn hóa tham số hoặc tạo giá trị phù hợp bằng `<bind>`; kiểm tra bằng `trim()` không tự thay đổi nội dung được truyền trong `#{query.keyword}`.

### 4.2. Giá trị số 0 có thể là bộ lọc hợp lệ

```xml
<if test="query.minPrice">
    AND price >= #{query.minPrice}
</if>
```

Nếu giá tối thiểu bằng 0, điều kiện trên có thể bỏ mảnh SQL vì kết quả số 0 được xem là sai.

Cách diễn đạt đúng cho một bộ lọc tùy chọn là:

```xml
<if test="query != null and query.minPrice != null">
    AND price >= #{query.minPrice}
</if>
```

Việc chấp nhận giá âm hay không là quy tắc xác thực dữ liệu đầu vào. Đừng dùng việc điều kiện bị bỏ để âm thầm xử lý một giá trị đầu vào không hợp lệ.

### 4.3. Boolean `false` khác với không có bộ lọc

Giả sử `active` có kiểu `Boolean`:

| Giá trị | Ý nghĩa ví dụ |
| --- | --- |
| `null` | Không lọc theo trạng thái hoạt động. |
| `true` | Chỉ lấy sản phẩm đang hoạt động. |
| `false` | Chỉ lấy sản phẩm đã ngừng hoạt động. |

Nếu viết:

```xml
<if test="query.active">
    AND active = #{query.active}
</if>
```

Nhánh này không được thêm khi `active=false`, làm mất bộ lọc hợp lệ.

Cách viết phù hợp là:

```xml
<if test="query != null and query.active != null">
    AND active = #{query.active}
</if>
```

Kiểu wrapper `Boolean` thể hiện được ba trạng thái. Kiểu nguyên thủy `boolean` chỉ có `true` và `false`, nên không thể tự biểu diễn trạng thái “người dùng không gửi bộ lọc”.

### 4.4. Không so sánh số với chuỗi rỗng

Tránh biểu thức:

```xml
<if test="query.statusCode != null and query.statusCode != ''">
    AND status_code = #{query.statusCode}
</if>
```

Nếu `statusCode` là số, so sánh với chuỗi rỗng đưa biểu thức vào quy tắc ép kiểu của OGNL và có thể cho kết quả bất ngờ, đặc biệt với giá trị 0.

Với thuộc tính số, dùng kiểm tra số và `null`. Với thuộc tính chuỗi, dùng kiểm tra chuỗi. Giữ đúng kiểu dữ liệu giúp điều kiện rõ hơn và tránh phụ thuộc vào ép kiểu ngầm.

### 4.5. Chuỗi một ký tự cần được viết cẩn thận

Trong OGNL, một literal dùng dấu nháy đơn có đúng một ký tự có thể được hiểu là `Character`. Nếu thuộc tính Java là `String`, biểu thức sau không diễn đạt rõ một phép so sánh chuỗi:

```xml
<if test="query.status == 'A'">
    AND status = #{query.status}
</if>
```

Cách viết rõ kiểu chuỗi là dùng dấu nháy kép cho literal OGNL:

```xml
<if test='query != null and query.status == "A"'>
    AND status = #{query.status}
</if>
```

Hoặc giữ dấu nháy kép bao thuộc tính XML và escape literal bên trong:

```xml
<if test="query != null and query.status == &quot;A&quot;">
    AND status = #{query.status}
</if>
```

Cần phân biệt hai lớp cú pháp: dấu nháy của XML và dấu nháy của biểu thức OGNL.

## 5. OGNL phối hợp với các phần tử SQL động

### `<if>`: quyết định có đưa một mảnh SQL vào hay không

Mỗi `<if>` được đánh giá độc lập. Nhiều điều kiện đúng có thể tạo nhiều bộ lọc:

```xml
<where>
    <if test="query != null and query.minPrice != null">
        AND price >= #{query.minPrice}
    </if>
    <if test="query != null and query.maxPrice != null">
        AND price &lt;= #{query.maxPrice}
    </if>
</where>
```

OGNL quyết định nhánh nào được giữ. `<where>` đảm nhiệm cấu trúc phần `WHERE`, tránh câu SQL chỉ có `WHERE` hoặc mở đầu bằng `WHERE AND`.

### `<choose>`: chọn một nhánh theo thứ tự

```xml
<choose>
    <when test="query != null and query.id != null">
        AND id = #{query.id}
    </when>
    <when test="query != null and query.sku != null">
        AND sku = #{query.sku}
    </when>
    <otherwise>
        AND active = TRUE
    </otherwise>
</choose>
```

`<choose>` chọn nhánh `<when>` đúng đầu tiên; không ghép tất cả các nhánh đúng. Nếu không nhánh nào đúng, nó dùng `<otherwise>` khi có khai báo.

Ví dụ này chỉ phù hợp nếu nghiệp vụ thực sự quy định ưu tiên tìm theo ID trước SKU. Tránh dùng thứ tự nhánh để vô tình che đi tham số mâu thuẫn mà đáng ra cần bị từ chối ở tầng xác thực.

### `<bind>`: tạo giá trị dùng lại trong ngữ cảnh

```xml
<if test="query != null
          and query.keyword != null
          and query.keyword.trim().length() > 0">
    <bind name="namePattern"
          value="'%' + query.keyword.trim() + '%'"/>
    AND name LIKE #{namePattern}
</if>
```

Thuộc tính `value` của `<bind>` cũng là biểu thức OGNL. Giá trị `namePattern` được tính phía Java rồi đưa vào ngữ cảnh. `#{namePattern}` tiếp tục được xử lý như tham số JDBC.

Các ký tự `%` và `_` trong từ khóa vẫn có ý nghĩa mẫu của `LIKE`. Nếu yêu cầu là tìm ký tự theo nghĩa đen, cần quy ước escape phù hợp với cơ sở dữ liệu; việc dùng tham số JDBC không tự loại bỏ ý nghĩa wildcard.

### `<foreach>`: chọn collection rồi lặp

```xml
<if test="query != null
          and query.categoryIds != null
          and !query.categoryIds.isEmpty()">
    AND category_id IN
    <foreach collection="query.categoryIds"
             item="categoryId"
             open="("
             separator=","
             close=")">
        #{categoryId}
    </foreach>
</if>
```

Biểu thức `collection` xác định collection cần lặp. Điều kiện bên ngoài xác định khi nào nên tạo toàn bộ mệnh đề `IN`.

Phải quy định ý nghĩa của danh sách rỗng. Nếu danh sách rỗng có nghĩa “không có sản phẩm nào được phép xem”, bỏ điều kiện `IN` sẽ làm truy vấn rộng hơn yêu cầu. Với quy tắc đó, có thể trả danh sách rỗng từ service hoặc tạo nhánh SQL luôn sai một cách chủ định.

## 6. Ví dụ hoàn chỉnh: bộ lọc tìm kiếm sản phẩm

### Tham số Java

Giả sử `ProductSearch` là JavaBean có getter và setter cho các trường sau:

```java
public class ProductSearch {
    private String keyword;
    private BigDecimal minPrice;
    private BigDecimal maxPrice;
    private Boolean active;
    private List<Long> categoryIds;

    // Getter và setter thông thường cho từng trường.
}
```

Mapper đặt tên tham số rõ ràng:

```java
public interface ProductMapper {
    List<Product> search(@Param("query") ProductSearch query);
}
```

Ví dụ dùng `BigDecimal` cho giá để phù hợp dữ liệu thập phân, `Boolean` để biểu diễn bộ lọc có thể vắng mặt và `List<Long>` cho tập danh mục.

### Mapper XML

```xml
<mapper namespace="com.example.product.ProductMapper">

    <select id="search"
            resultType="com.example.product.Product">
        SELECT id,
               name,
               price,
               active
        FROM products
        <where>
            <if test="query != null
                      and query.keyword != null
                      and query.keyword.trim().length() > 0">
                <bind name="namePattern"
                      value="'%' + query.keyword.trim() + '%'"/>
                AND name LIKE #{namePattern}
            </if>

            <if test="query != null and query.minPrice != null">
                AND price >= #{query.minPrice}
            </if>

            <if test="query != null and query.maxPrice != null">
                AND price &lt;= #{query.maxPrice}
            </if>

            <if test="query != null and query.active != null">
                AND active = #{query.active}
            </if>

            <if test="query != null
                      and query.categoryIds != null
                      and !query.categoryIds.isEmpty()">
                AND category_id IN
                <foreach collection="query.categoryIds"
                         item="categoryId"
                         open="("
                         separator=","
                         close=")">
                    #{categoryId}
                </foreach>
            </if>
        </where>
        ORDER BY id
    </select>

</mapper>
```

`Product` có các thuộc tính phù hợp với các cột được chọn. Với tham số:

```text
keyword = "  mouse  "
minPrice = 0
maxPrice = null
active = false
categoryIds = [10, 20]
```

Câu SQL có dạng:

```sql
SELECT id, name, price, active
FROM products
WHERE name LIKE ?
  AND price >= ?
  AND active = ?
  AND category_id IN (?, ?)
ORDER BY id
```

Giá trị tham số tương ứng là:

```text
["%mouse%", 0, false, 10, 20]
```

Ví dụ cho thấy ba điểm quan trọng:

- Giá 0 vẫn tạo điều kiện vì kiểm tra `null`, không kiểm tra số theo kiểu đúng/sai.
- `active=false` vẫn tạo điều kiện vì `false` là một bộ lọc có chủ định.
- Chuỗi tìm kiếm được chuẩn hóa khi tạo `namePattern`, không chỉ được kiểm tra bằng `trim()`.

Nếu mọi bộ lọc đều vắng mặt, ví dụ này tạo truy vấn không có `WHERE`. Chỉ dùng hành vi đó khi phù hợp nghiệp vụ. Với dữ liệu lớn, cần thêm chính sách phân trang và giới hạn truy vấn phù hợp, thay vì để mapper tìm kiếm mặc nhiên đọc toàn bảng.

## 7. Phân biệt `test`, `#{...}` và `${...}`

Ba cú pháp này xuất hiện gần nhau nhưng đảm nhiệm các việc khác nhau:

| Cú pháp | Vai trò | Ví dụ |
| --- | --- | --- |
| `test="..."` | Đánh giá biểu thức để chọn mảnh SQL | `test="query.active != null"` |
| `#{...}` | Khai báo tham số giá trị được gán qua JDBC | `active = #{query.active}` |
| `${...}` | Đánh giá và chèn kết quả dạng văn bản trực tiếp vào SQL | `ORDER BY ${columnName}` |

Không nên coi `#{...}` là vị trí viết tùy ý một biểu thức OGNL. Chẳng hạn, nếu cần biến đổi từ khóa, hãy tạo giá trị bằng Java hoặc `<bind>`, rồi tham chiếu giá trị đó trong `#{...}`.

### Tham số giá trị không thay cho tên cột

```xml
ORDER BY #{sortColumn}
```

Câu trên không phải cách chọn tên cột động. Placeholder JDBC biểu diễn một giá trị, không biến giá trị đó thành định danh SQL.

Cũng không nên chuyển thẳng sang:

```xml
ORDER BY ${sortColumn}
```

nếu `sortColumn` đến trực tiếp từ request. Chèn văn bản không được bảo vệ bằng cơ chế bind tham số và có thể tạo SQL injection.

Một cách kiểm soát tên cột là chọn giữa các mảnh SQL cố định:

```xml
ORDER BY
<choose>
    <when test='sortBy == "price"'>
        price
    </when>
    <when test='sortBy == "name"'>
        name
    </when>
    <otherwise>
        id
    </otherwise>
</choose>
```

Ví dụ giả định Mapper có tham số `@Param("sortBy") String sortBy`. OGNL chỉ chọn nhánh; tên cột trong mỗi nhánh do người viết mapper kiểm soát. Nếu cho phép chiều sắp xếp động, cũng cần lựa chọn `ASC` hoặc `DESC` từ các giá trị được chấp nhận.

### Biểu thức phải do ứng dụng kiểm soát

Giá trị request như `query.keyword` là dữ liệu được đưa vào một biểu thức đã viết sẵn. Không lấy một chuỗi do người dùng cung cấp rồi cho thực thi như biểu thức OGNL hoặc nội dung mapper.

Quy tắc này giữ ranh giới rõ ràng giữa code biểu thức, dữ liệu tham số và văn bản SQL.

## 8. Giữ biểu thức nhỏ và có thể dự đoán

OGNL cho phép gọi phương thức. Tuy nhiên, getter và phương thức được gọi trong mapper nên trả về dữ liệu đã có, với hành vi đơn giản và không tạo tác dụng phụ.

Tránh đưa những việc sau vào biểu thức:

- Gọi dịch vụ ngoài hoặc truy cập cơ sở dữ liệu.
- Thay đổi trạng thái của đối tượng tham số.
- Tính toán nghiệp vụ phức tạp.
- Kiểm tra quyền truy cập bằng chuỗi điều kiện dài khó quan sát.
- Phụ thuộc vào giá trị có thể thay đổi sau mỗi lần gọi getter.

Một biểu thức có thể được đánh giá ở nhiều vị trí trong script. Không nên coi số lần getter được gọi là một phần của hợp đồng nghiệp vụ.

Nếu điều kiện trở nên khó đọc:

```text
query != null
and query.customer != null
and query.customer.level != null
and query.customer.level.code ...
```

hãy cân nhắc chuẩn bị một tham số tìm kiếm đơn giản hơn ở Java, chẳng hạn `customerLevelCode`, hoặc tính trước một lựa chọn truy vấn đã được xác thực.

Những quy tắc như `minPrice <= maxPrice`, giới hạn số ID và quyền sử dụng một chế độ tìm kiếm thường dễ xử lý ở service hoặc tầng xác thực đầu vào hơn. Mapper nhận dữ liệu đã hợp lệ rồi quyết định cách ghép SQL.

Điều kiện bắt buộc về phạm vi dữ liệu, chẳng hạn `tenant_id` hoặc `shop_id`, không nên bị đặt trong một `<if>` khiến nó biến mất khi tham số thiếu. Hãy xác thực tham số bắt buộc và giữ điều kiện phạm vi bắt buộc trong câu SQL.

## 9. Chẩn đoán lỗi theo từng lớp

Một câu SQL động đi qua nhiều lớp, nên cần xác định lỗi xảy ra ở đâu:

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| Mapper XML không được nạp | Kiểm tra XML hợp lệ, dấu nháy và escape ký tự đặc biệt. |
| Báo lỗi đánh giá biểu thức | Kiểm tra cú pháp OGNL, tên tham số và đường dẫn thuộc tính. |
| Báo không tìm thấy tham số | Đối chiếu `@Param` với tên đang dùng trong XML. |
| Truy cập thuộc tính trên đối tượng `null` | Bổ sung kiểm tra cha trước con theo thứ tự ngắn mạch. |
| Bộ lọc biến mất với 0 hoặc `false` | Đổi điều kiện đúng/sai ngầm thành kiểm tra `!= null` đúng kiểu. |
| So sánh trạng thái một ký tự có hành vi lạ | Kiểm tra `Character` và `String`, cách dùng dấu nháy literal. |
| SQL có `WHERE AND`, dấu phẩy thừa hoặc `IN ()` | Kiểm tra cấu trúc `where`, `trim`, `set`, `foreach` và nhánh rỗng. |
| SQL hợp lệ nhưng trả sai dữ liệu | Kiểm tra ý nghĩa điều kiện SQL, giá trị được bind và quy tắc nghiệp vụ. |

Khi quan sát, hãy xem đồng thời:

1. Tham số Java thực tế và kiểu của từng giá trị.
2. Các nhánh OGNL được kỳ vọng là đúng hoặc sai.
3. SQL được tạo ra.
4. Danh sách tham số JDBC được bind.

Nếu SQL chưa được tạo do OGNL lỗi, sửa câu truy vấn trong công cụ cơ sở dữ liệu không giải quyết được nguyên nhân. Ngược lại, một biểu thức OGNL hợp lệ không đảm bảo SQL tạo ra đúng cú pháp hoặc đúng nghiệp vụ.

## 10. Các tình huống cần kiểm chứng

Một mapper có bộ lọc tùy chọn nên được kiểm chứng theo những trạng thái có ý nghĩa, thay vì chỉ một trường hợp “có đủ dữ liệu”:

| Nhóm tham số | Trạng thái nên bao phủ |
| --- | --- |
| Đối tượng tìm kiếm | Có giá trị, `null` nếu hợp đồng cho phép. |
| Chuỗi | `null`, rỗng, chỉ có khoảng trắng, có nội dung. |
| Số | `null`, 0, số dương, giá trị bị cấm theo nghiệp vụ. |
| Boolean | `null`, `false`, `true`. |
| Danh sách | `null`, rỗng, một phần tử, nhiều phần tử. |
| Thuộc tính lồng nhau | Cha vắng mặt, con vắng mặt, đủ dữ liệu. |
| Nhiều bộ lọc | Từng bộ lọc riêng và các tổ hợp thực sự có ý nghĩa. |

Việc kiểm chứng cần xác nhận cả SQL được tạo, tham số bind và kết quả dữ liệu. Với một bộ lọc `active=false`, chẳng hạn, chỉ kiểm tra “không có exception” sẽ không phát hiện việc điều kiện đã bị bỏ.

OGNL là cầu nối giữa hình dạng tham số Java và cấu trúc SQL động. Khi tên tham số rõ ràng, biểu thức đúng kiểu, điều kiện ngắn và giá trị được bind bằng `#{...}`, người đọc mapper có thể dự đoán chính xác vì sao một mảnh SQL xuất hiện và dữ liệu nào được gửi đến cơ sở dữ liệu.
