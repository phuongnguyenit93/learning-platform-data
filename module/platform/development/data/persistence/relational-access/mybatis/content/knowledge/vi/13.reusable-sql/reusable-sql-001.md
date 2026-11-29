# Tách đoạn SQL dùng chung bằng sql

Khi nhiều câu truy vấn cùng đọc một tập cột hoặc áp dụng cùng điều kiện phạm vi, việc chép lại SQL dễ tạo ra những phiên bản không còn nhất quán. Một truy vấn được thêm điều kiện xóa mềm nhưng truy vấn khác bị bỏ sót; một tên cột được sửa ở nơi này nhưng chưa sửa ở nơi khác.

MyBatis cung cấp phần tử `<sql>` để đặt tên cho một đoạn SQL dùng chung. Các statement sử dụng đoạn đó thông qua `<include>`.

Trong chương **Tái sử dụng SQL** của module **MYBATIS**, mục tiêu là giảm những phần lặp có cùng ý nghĩa, đồng thời giữ câu SQL cuối cùng rõ ràng. Tái sử dụng không chỉ là gom văn bản: mỗi fragment cần có hợp đồng về alias, tham số, dấu phân cách và cách ánh xạ kết quả.

## 1. Khai báo một fragment bằng sql

Ví dụ hai truy vấn đều cần các cột của đơn hàng:

```xml
<sql id="orderSummaryColumns">
    o.id AS order_id,
    o.order_number AS order_number,
    o.customer_id AS customer_id,
    o.total AS total
</sql>
```

`id="orderSummaryColumns"` đặt tên cho đoạn SQL trong namespace của mapper.

Fragment này chưa phải một câu truy vấn:

- Không có `SELECT`.
- Không có `FROM`.
- Không được thực thi độc lập.
- Không tự ánh xạ kết quả thành đối tượng.
- Không yêu cầu một phương thức Java tương ứng trong interface Mapper.

Nó chỉ cung cấp một phần cấu trúc để statement khác sử dụng.

### Ghép fragment bằng include

```xml
<select id="findById"
        resultMap="orderSummaryResult">
    SELECT
        <include refid="orderSummaryColumns"/>
    FROM orders o
    WHERE o.id = #{id}
</select>
```

Về hình dạng SQL, statement sau khi được ghép tương đương:

```sql
SELECT
    o.id AS order_id,
    o.order_number AS order_number,
    o.customer_id AS customer_id,
    o.total AS total
FROM orders o
WHERE o.id = ?
```

`<include>` không tạo thêm một lần truy cập cơ sở dữ liệu. Nó đưa nội dung của fragment vào statement mà MyBatis đang xây dựng.

## 2. Ví dụ hoàn chỉnh: dùng chung cột và điều kiện phạm vi

Giả sử đơn hàng có tenant và cờ xóa mềm. Hai thao tác đọc đều phải:

- Chỉ đọc dữ liệu của tenant hiện tại.
- Bỏ các đơn hàng đã xóa mềm.
- Trả cùng cấu trúc thông tin tóm tắt.

### Đối tượng kết quả

```java
public class OrderSummary {
    private Long id;
    private String orderNumber;
    private Long customerId;
    private BigDecimal total;

    // Getter và setter thông thường.
}
```

### Interface Mapper

```java
public interface OrderMapper {
    OrderSummary findVisibleById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );

    List<OrderSummary> findVisibleByCustomer(
        @Param("tenantId") long tenantId,
        @Param("customerId") long customerId
    );

    long countVisibleByCustomer(
        @Param("tenantId") long tenantId,
        @Param("customerId") long customerId
    );
}
```

### Mapper XML

```xml
<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderSummaryResult"
               type="com.example.order.OrderSummary">
        <id property="id" column="order_id"/>
        <result property="orderNumber" column="order_number"/>
        <result property="customerId" column="customer_id"/>
        <result property="total" column="total"/>
    </resultMap>

    <sql id="orderSummaryColumns">
        o.id AS order_id,
        o.order_number AS order_number,
        o.customer_id AS customer_id,
        o.total AS total
    </sql>

    <sql id="visibleOrderPredicates">
        o.tenant_id = #{tenantId}
        AND o.deleted = FALSE
    </sql>

    <select id="findVisibleById"
            resultMap="orderSummaryResult">
        SELECT
            <include refid="orderSummaryColumns"/>
        FROM orders o
        WHERE
            <include refid="visibleOrderPredicates"/>
            AND o.id = #{id}
    </select>

    <select id="findVisibleByCustomer"
            resultMap="orderSummaryResult">
        SELECT
            <include refid="orderSummaryColumns"/>
        FROM orders o
        WHERE
            <include refid="visibleOrderPredicates"/>
            AND o.customer_id = #{customerId}
        ORDER BY o.id
    </select>

    <select id="countVisibleByCustomer"
            resultType="long">
        SELECT COUNT(*)
        FROM orders o
        WHERE
            <include refid="visibleOrderPredicates"/>
            AND o.customer_id = #{customerId}
    </select>

</mapper>
```

Ví dụ dùng literal Boolean `FALSE`. Nếu schema hoặc dialect biểu diễn cờ xóa mềm bằng giá trị khác, cần điều chỉnh SQL theo cơ sở dữ liệu thực tế.

Ở đây có hai loại tái sử dụng độc lập:

| Fragment | Các nơi sử dụng | Hợp đồng chính |
| --- | --- | --- |
| `orderSummaryColumns` | Hai truy vấn trả danh sách cột | Phải có alias bảng `o`; nhãn cột phù hợp resultMap. |
| `visibleOrderPredicates` | Cả truy vấn đọc và truy vấn đếm | Phải có alias `o` và tham số `tenantId`; không tự chứa từ khóa WHERE. |

Truy vấn đếm không cần tập cột tóm tắt, nhưng vẫn cần cùng điều kiện phạm vi.

## 3. Phân biệt fragment, statement và resultMap

Ba thành phần thường nằm gần nhau trong mapper nhưng giải quyết các việc khác nhau:

| Thành phần | Trách nhiệm |
| --- | --- |
| `<sql>` | Định nghĩa một đoạn SQL có thể được ghép lại. |
| `<select>`, `<insert>`, `<update>`, `<delete>` | Định nghĩa statement có thể được thực thi. |
| `<resultMap>` | Quy định ánh xạ các cột kết quả về thuộc tính đối tượng. |

Việc tái sử dụng tập cột không tự động tạo ra ánh xạ kết quả tương ứng. Statement vẫn cần chọn `resultMap` hoặc `resultType` phù hợp.

Ví dụ nếu sửa:

```sql
o.id AS order_id
```

thành:

```sql
o.id AS id
```

nhưng resultMap vẫn đọc `order_id`, câu SQL có thể chạy được mà kết quả ánh xạ không còn đúng như dự kiến.

Ngược lại, cùng một resultMap có thể được dùng bởi nhiều statement miễn là chúng trả các nhãn cột phù hợp. Nó không bắt buộc mọi statement đó dùng cùng một fragment.

Tách trách nhiệm như vậy giúp xác định nơi cần thay đổi khi schema, tập dữ liệu hoặc hình dạng đối tượng thay đổi.

## 4. Namespace và cách đặt tên fragment

Trong một mapper:

```xml
<mapper namespace="com.example.order.OrderMapper">
    <sql id="orderSummaryColumns">
        ...
    </sql>
</mapper>
```

tên đầy đủ của fragment gắn với namespace:

```text
com.example.order.OrderMapper.orderSummaryColumns
```

Trong cùng namespace, có thể dùng tên ngắn:

```xml
<include refid="orderSummaryColumns"/>
```

Khi tham chiếu sang namespace khác, dùng tên đầy đủ:

```xml
<include refid="com.example.persistence.OrderSql.orderSummaryColumns"/>
```

Mapper XML chứa fragment được tham chiếu phải được nạp vào cùng cấu hình MyBatis. Việc một file tồn tại trong repository không tự bảo đảm nó đã được ứng dụng quét hoặc đăng ký.

### Tên nên diễn đạt nội dung

Những tên như:

```text
orderSummaryColumns
visibleOrderPredicates
customerSearchPredicates
orderCustomerJoin
```

cho biết fragment cung cấp phần gì.

Tên `commonSql` hoặc `base` thường không đủ để người đọc dự đoán có `WHERE`, `JOIN`, `ORDER BY` hay chỉ danh sách cột bên trong.

Nếu một fragment chứa điều kiện tenant bắt buộc, tên và cách dùng cần giúp người đọc nhận ra điều đó. Không nên để một quy tắc phạm vi quan trọng bị ẩn trong một tên quá chung.

## 5. Hợp đồng của một fragment

Trước khi dùng chung, hãy trả lời các câu hỏi sau:

| Khía cạnh | Cần thống nhất |
| --- | --- |
| Vị trí ghép | Nằm sau SELECT, sau WHERE, trong ON hay ở vị trí khác? |
| Từ khóa | Fragment có chứa SELECT, WHERE, AND hoặc ORDER BY không? |
| Alias | Có yêu cầu alias bảng cố định không? |
| Tham số | Cần những tên tham số Java nào? |
| Dấu phân cách | Có dấu phẩy hoặc toán tử ở đầu, cuối không? |
| Kết quả | Những nhãn cột nào được tạo? |
| Phạm vi | Điều kiện nào là bắt buộc về tenant, xóa mềm hoặc nghiệp vụ? |
| Dialect | Có cú pháp hoặc hàm phụ thuộc cơ sở dữ liệu không? |

Không cần viết một tài liệu dài cho mọi fragment. Tên rõ, cấu trúc nhất quán và một chú thích ngắn ở chỗ có điều kiện đặc biệt thường đã đủ.

### Danh sách cột không nên có dấu phẩy cuối

```xml
<sql id="orderIdentityColumns">
    o.id AS order_id,
    o.order_number AS order_number
</sql>
```

Nếu caller cần thêm cột:

```xml
SELECT
    <include refid="orderIdentityColumns"/>,
    o.total AS total
FROM orders o
```

Caller sở hữu dấu phẩy nối giữa hai phần.

Nếu fragment tự có dấu phẩy cuối nhưng một caller dùng nó làm toàn bộ projection, SQL có thể thành:

```sql
SELECT o.id, o.order_number,
FROM orders o
```

Không nên làm một fragment chỉ hợp lệ nhờ caller phải biết sửa dấu câu còn thừa.

### Predicate cần quy ước về toán tử đầu

Fragment ở ví dụ chính bắt đầu trực tiếp bằng biểu thức:

```xml
<sql id="visibleOrderPredicates">
    o.tenant_id = #{tenantId}
    AND o.deleted = FALSE
</sql>
```

Caller dùng:

```xml
WHERE
    <include refid="visibleOrderPredicates"/>
    AND o.id = #{id}
```

Một quy ước khác là fragment chứa các predicate bắt đầu bằng `AND` rồi được ghép trong `<where>`. Cả hai có thể dùng được, nhưng không nên trộn chúng mà không xem SQL cuối.

`<include>` không tự thêm hoặc bỏ toán tử nối.

## 6. Alias bảng là một phần của hợp đồng

Fragment:

```xml
<sql id="orderSummaryColumns">
    o.id AS order_id,
    o.order_number AS order_number,
    o.total AS total
</sql>
```

yêu cầu caller có alias `o`:

```xml
FROM orders o
```

Nếu caller dùng:

```xml
FROM orders ord
```

mà vẫn include nguyên fragment, SQL có thể tham chiếu alias `o` không tồn tại.

Tách fragment không làm nó độc lập với ngữ cảnh bảng. Alias, JOIN và tên cột vẫn phải có ý nghĩa tại vị trí ghép.

### Có thể truyền cấu hình tĩnh khi include

Với một nhu cầu alias rõ ràng, có thể khai báo:

```xml
<sql id="qualifiedOrderIdentityColumns">
    ${tableAlias}.id AS order_id,
    ${tableAlias}.order_number AS order_number
</sql>
```

Caller cung cấp property cố định:

```xml
SELECT
    <include refid="qualifiedOrderIdentityColumns">
        <property name="tableAlias" value="o"/>
    </include>
FROM orders o
```

Ở đây `tableAlias` được lấy từ nội dung cấu hình XML do ứng dụng kiểm soát khi xử lý include. Nó không phải giá trị lấy từ request để bind bằng JDBC.

Không mở rộng cách làm này thành việc cho client tùy ý gửi tên bảng, tên cột hoặc đoạn SQL. Nếu dùng property tĩnh, mỗi caller phải cung cấp đúng giá trị theo hợp đồng.

Với phần lớn fragment trong cùng mapper, một alias cố định đã đủ rõ. Chỉ thêm cấu hình alias khi việc đó thực sự giúp các truy vấn có nhu cầu khác nhau dùng chung cùng một nội dung.

## 7. Phân biệt các giai đoạn xử lý

Một fragment có thể chứa cả cấu hình tĩnh và tham số runtime, nhưng chúng không được xử lý cùng mục đích.

| Giai đoạn | Việc diễn ra |
| --- | --- |
| Xây dựng statement từ mapper XML | MyBatis giải quyết include và ghép nội dung fragment vào statement. |
| Dựng SQL động cho tham số cụ thể | Những phần tử như if, choose, foreach hoặc bind được đánh giá theo ngữ cảnh tham số. |
| Chuẩn bị và thực thi JDBC | Những giá trị tham chiếu bằng `#{...}` được bind vào placeholder. |

Vì vậy:

```xml
<sql id="tenantPredicate">
    o.tenant_id = #{tenantId}
</sql>
```

không “chụp” tenant của một request tại lúc ứng dụng khởi động. Nội dung predicate được ghép vào statement, còn giá trị `tenantId` được cung cấp cho từng lần thực thi.

Tương tự, `<include>` không phải một lời gọi hàm SQL tại runtime và không phải một truy vấn con được cơ sở dữ liệu thực thi độc lập.

Việc một statement có thể chờ giải quyết tham chiếu tới mapper khác trong quá trình nạp cấu hình không thay đổi mô hình này: cần kiểm tra rằng toàn bộ statement được xây dựng thành công trước khi coi cấu hình là hợp lệ.

## 8. Fragment có thể chứa SQL động

Một đoạn dùng chung không bắt buộc chỉ có văn bản tĩnh.

Giả sử các phương thức tìm kiếm đều dùng tham số `@Param("query") OrderSearch query`, với `status` và `minTotal` là thuộc tính tùy chọn:

```xml
<sql id="optionalOrderSearchPredicates">
    <if test="query != null and query.status != null">
        AND o.status = #{query.status}
    </if>

    <if test="query != null and query.minTotal != null">
        AND o.total >= #{query.minTotal}
    </if>
</sql>
```

Caller:

```xml
SELECT
    <include refid="orderSummaryColumns"/>
FROM orders o
<where>
    o.tenant_id = #{tenantId}
    AND o.deleted = FALSE

    <include refid="optionalOrderSearchPredicates"/>
</where>
ORDER BY o.id
```

Sau khi include được giải quyết, các phần tử `<if>` vẫn tham gia quá trình tạo SQL động theo tham số của lời gọi hiện tại.

Điều này cũng tạo một hợp đồng tham số:

- Caller phải cung cấp `tenantId`.
- Nếu fragment dùng tên `query`, caller không thể đổi tên thành `filter` trong chữ ký rồi giữ nguyên XML.
- Những thuộc tính `query.status`, `query.minTotal` phải phù hợp đối tượng thực tế.

Không nên include fragment của một mapper khác chỉ vì văn bản giống nhau nếu hai bên có mô hình tham số khác nhau.

### Giữ điều kiện bắt buộc rõ ràng

Trong ví dụ, điều kiện tenant không nằm trong một `<if>` có thể bị bỏ. Nếu mọi bộ lọc tùy chọn vắng mặt, phạm vi tenant vẫn còn.

Tái sử dụng predicate giúp tránh bỏ sót quy tắc, nhưng không tự bảo vệ nếu caller quên include hoặc dùng fragment ở vị trí sai. Kiểm thử các statement sử dụng vẫn cần thiết.

## 9. Dùng chung predicate giữa truy vấn dữ liệu và truy vấn đếm

Một màn hình phân trang thường có hai statement:

1. Truy vấn dữ liệu.
2. Truy vấn tổng số bản ghi.

Nếu hai statement sao chép các bộ lọc, chúng có thể lệch nhau sau một lần sửa. Fragment predicate giúp chia sẻ phần thực sự có cùng ý nghĩa.

Tuy nhiên, không nên chia sẻ cả `ORDER BY`, `LIMIT` hoặc `OFFSET` chỉ để làm hai truy vấn trông giống nhau. Truy vấn đếm thường không cần những phần đó.

Cũng cần thận trọng khi JOIN:

```sql
SELECT ...
FROM orders o
JOIN order_items i ON i.order_id = o.id
```

Một đơn hàng có nhiều dòng hàng sẽ tạo nhiều hàng JOIN. `COUNT(*)` không tự có nghĩa là số đơn hàng riêng biệt.

Dùng chung fragment WHERE không chứng minh truy vấn đếm và truy vấn dữ liệu có cùng đơn vị đếm. Phải xem cả JOIN, DISTINCT, GROUP BY và đối tượng mà ca sử dụng thực sự cần đếm.

Fragment nên chia sẻ một quy tắc đã có cùng ngữ nghĩa, không che giấu sự khác nhau giữa hai loại truy vấn.

## 10. Chọn kích thước fragment vừa đủ

### Những phần thường đáng tách

- Một projection có nhãn cột thống nhất cho cùng một dạng kết quả.
- Một nhóm predicate cùng chính sách phạm vi.
- Một JOIN được dùng nhiều nơi với cùng alias và cùng ý nghĩa.
- Một nhóm bộ lọc tìm kiếm có cùng mô hình tham số.

### Những dấu hiệu đang tách quá nhỏ

```xml
<sql id="selectKeyword">SELECT</sql>
<sql id="fromOrders">FROM orders o</sql>
```

Nếu phải mở nhiều fragment mới đọc được một câu SQL ngắn, mức tái sử dụng có thể đang làm giảm khả năng hiểu truy vấn.

Một fragment chỉ nên có một trách nhiệm đủ rõ. Không nên tạo `everythingForOrder` chứa projection, JOIN, WHERE và ORDER BY, rồi buộc mọi caller nhận toàn bộ cấu trúc đó.

### Tránh thiết kế quá nhiều lựa chọn

Một fragment có hàng loạt property để bật tắt cột, JOIN, trạng thái và sắp xếp có thể trở thành một ngôn ngữ truy vấn riêng khó theo dõi.

Khi các statement đã có mục tiêu khác nhau, viết hai câu SQL rõ ràng và chỉ chia sẻ phần nhỏ có cùng ý nghĩa thường dễ bảo trì hơn.

Có thể lồng include để ghép các fragment, nhưng nên giữ số tầng ít, tránh vòng tham chiếu và dùng tên đầy đủ khi đi qua namespace để mối phụ thuộc rõ ràng.

## 11. Thay đổi fragment ảnh hưởng tất cả nơi sử dụng

Giả sử thêm:

```sql
AND o.archived = FALSE
```

vào fragment `visibleOrderPredicates`.

Mọi statement include fragment đó đều có thêm điều kiện. Điều này hữu ích nếu đúng là một thay đổi chính sách chung. Nhưng nếu một truy vấn quản trị cần xem cả đơn lưu trữ, nó không còn phù hợp với fragment này.

Trước khi thay đổi, cần xác định:

- Những statement nào đang dùng fragment?
- Chúng có thực sự cùng hợp đồng mới không?
- Kết quả đếm, dữ liệu trả về và ánh xạ có bị ảnh hưởng không?
- Có truy vấn dùng fragment trong một ngữ cảnh JOIN khác không?
- Có thêm tham số bắt buộc mà caller chưa truyền không?

Thêm một cột vào projection chung cũng có thể tăng lượng dữ liệu đọc ở mọi nơi sử dụng. Không nên mặc định việc tái sử dụng luôn làm truy vấn nhanh hơn.

Fragment giúp quản lý mã SQL. Nó không tạo cache độc lập, không materialize dữ liệu và không tự làm cơ sở dữ liệu thực hiện ít công việc hơn. Hiệu năng vẫn phụ thuộc câu SQL cuối, index, kích thước dữ liệu và kế hoạch thực thi.

## 12. Kiểm chứng sau khi tách fragment

Một lần tách chỉ nhằm tổ chức lại mã thường cần giữ hành vi statement như trước:

1. Projection vẫn có đủ cột và nhãn cột.
2. Các điều kiện bắt buộc và tùy chọn vẫn xuất hiện đúng.
3. Giá trị bind và thứ tự placeholder đúng.
4. Kết quả ánh xạ không đổi.
5. SQL chạy được trên cơ sở dữ liệu đang dùng.

Có thể quan sát SQL cuối thông qua log hoặc `BoundSql`:

```java
Configuration configuration =
    sqlSessionFactory.getConfiguration();

MappedStatement statement = configuration.getMappedStatement(
    "com.example.order.OrderMapper.findVisibleById"
);

Map<String, Object> parameters = new HashMap<>();
parameters.put("tenantId", 7L);
parameters.put("id", 100L);

BoundSql boundSql = statement.getBoundSql(parameters);

String sql = boundSql.getSql();
List<ParameterMapping> mappings =
    boundSql.getParameterMappings();
```

SQL quan sát được không còn ranh giới `<include>`; nó là câu lệnh đã ghép để tiếp tục xử lý. Khi cần tìm lỗi, hãy đối chiếu từ statement sử dụng về fragment và các hợp đồng của nó.

`BoundSql` không chứng minh câu SQL được cơ sở dữ liệu chấp nhận hoặc resultMap đọc đúng nhãn cột. Kiểm thử tích hợp vẫn cần bao phủ những statement thực sự quan trọng.

Với fragment chứa SQL động, cần kiểm tra cả trường hợp không có bộ lọc, từng bộ lọc riêng và những tổ hợp có ý nghĩa. Với predicate tenant hoặc xóa mềm, nên có dữ liệu ngoài phạm vi để xác nhận chúng không bị trả về.

## 13. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra |
| --- | --- |
| Không tìm thấy fragment | Sai refid, sai namespace hoặc mapper chứa fragment chưa được nạp. |
| SQL tham chiếu alias không tồn tại | Caller dùng alias khác hợp đồng fragment. |
| SQL có dấu phẩy thừa | Fragment và caller cùng quản lý dấu phẩy nối. |
| SQL có WHERE WHERE hoặc WHERE AND | Không thống nhất fragment có từ khóa hoặc toán tử đầu hay không. |
| Không tìm thấy tham số | Caller dùng tên @Param khác với tên fragment yêu cầu. |
| SQL chạy nhưng thuộc tính kết quả sai | Nhãn cột đã đổi hoặc không phù hợp resultMap. |
| Truy vấn đếm lệch dữ liệu | Bộ lọc, JOIN hoặc đơn vị đếm không thật sự tương đương. |
| Một thay đổi làm nhiều endpoint đổi kết quả | Fragment được dùng ở nhiều hợp đồng không hoàn toàn giống nhau. |
| Khó hiểu câu SQL cuối | Fragment quá nhỏ, quá nhiều tầng hoặc quá nhiều cấu hình. |

`<sql>` phù hợp nhất khi một đoạn lặp có nội dung và ý nghĩa ổn định. Đặt tên rõ, giữ hợp đồng alias và tham số nhất quán, rồi kiểm tra câu SQL được ghép sẽ giúp tái sử dụng mà vẫn duy trì quyền chủ động viết SQL trong MyBatis.
