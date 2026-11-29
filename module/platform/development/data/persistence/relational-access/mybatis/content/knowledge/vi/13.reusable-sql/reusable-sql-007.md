# Tham chiếu đoạn SQL giữa các namespace

Một đoạn SQL dùng chung không nhất thiết chỉ được sử dụng trong mapper khai báo nó. MyBatis cho phép một statement include fragment thuộc namespace khác bằng tên đầy đủ của fragment.

Ví dụ:

```xml
<include refid="com.example.order.sql.OrderFragments.summaryColumns"/>
```

Cơ chế này hữu ích khi nhiều mapper cùng cần một projection hoặc nhóm predicate có chung ý nghĩa. Tuy nhiên, namespace chỉ định danh tài nguyên trong cấu hình MyBatis; nó không tự giải quyết sự khác nhau về alias bảng, tên tham số hoặc ánh xạ kết quả.

Trong chương **Tái sử dụng SQL** của module **MYBATIS**, mục tiêu là tổ chức phụ thuộc giữa các mapper một cách rõ ràng, để tái sử dụng SQL không làm mất quyền kiểm soát câu truy vấn cuối cùng.

## 1. Tên đầy đủ của một fragment

Một mapper khai báo:

```xml
<mapper namespace="com.example.order.sql.OrderFragments">

    <sql id="summaryColumns">
        o.id AS order_id,
        o.order_number AS order_number,
        o.total AS total
    </sql>

</mapper>
```

Tên đầy đủ của fragment là:

```text
com.example.order.sql.OrderFragments.summaryColumns
```

Nó được hình thành từ:

```text
namespace + "." + id của sql
```

Caller ở namespace khác dùng:

```xml
<include refid="com.example.order.sql.OrderFragments.summaryColumns"/>
```

`refid` không phải:

- Đường dẫn tới file XML.
- Tên bảng hoặc schema trong cơ sở dữ liệu.
- Một lời gọi phương thức Java.
- Một địa chỉ truy cập sang dịch vụ khác.

MyBatis tra cứu fragment đã được đăng ký trong cấu hình, rồi ghép nội dung fragment vào statement.

### Tên ngắn và tên đầy đủ

Trong một mapper đang xây dựng statement, tham chiếu ngắn như:

```xml
<include refid="summaryColumns"/>
```

được hiểu theo namespace hiện tại của mapper đó. Nó không có nghĩa “tìm một fragment cùng tên ở bất kỳ file XML nào”.

Khi đi qua namespace, hãy viết tên đầy đủ. Việc có một fragment duy nhất mang tên ngắn tại một thời điểm không phải một hợp đồng tốt để phụ thuộc.

## 2. Ví dụ: một nơi khai báo, hai mapper sử dụng

Giả sử có:

- `OrderFragments`: chứa projection và predicate dùng chung.
- `OrderReadMapper`: đọc thông tin một đơn hàng.
- `OrderReportMapper`: đếm đơn hàng của một khách hàng.

Quan hệ phụ thuộc:

```mermaid
flowchart LR
    R[OrderReadMapper] --> F[OrderFragments]
    P[OrderReportMapper] --> F
```

Mũi tên biểu diễn phụ thuộc cấu hình SQL, không phải một lần gọi truy vấn bổ sung.

### Mapper chứa fragment

Nội dung chính của XML dùng chung:

```xml
<mapper namespace="com.example.order.sql.OrderFragments">

    <sql id="summaryColumns">
        o.id AS order_id,
        o.order_number AS order_number,
        o.total AS total
    </sql>

    <sql id="tenantPredicate">
        o.tenant_id = #{tenantId}
    </sql>

    <sql id="visiblePredicates">
        <include refid="com.example.order.sql.OrderFragments.tenantPredicate"/>
        AND o.deleted = FALSE
    </sql>

</mapper>
```

Ví dụ sử dụng alias bảng cố định là `o` và cờ xóa mềm Boolean. Nếu cơ sở dữ liệu biểu diễn cờ bằng số hoặc ký tự, cần đổi literal SQL theo schema thực tế.

Fragment `visiblePredicates` include một fragment khác bằng tên đầy đủ. Đây là quy ước quan trọng với fragment được dùng chéo namespace.

### Mapper đọc đơn hàng

```java
public interface OrderReadMapper {
    OrderSummary findVisibleById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

`OrderSummary` là JavaBean có thuộc tính `id`, `orderNumber` và `total`.

```xml
<mapper namespace="com.example.order.OrderReadMapper">

    <resultMap id="summaryResult"
               type="com.example.order.OrderSummary">
        <id property="id" column="order_id"/>
        <result property="orderNumber" column="order_number"/>
        <result property="total" column="total"/>
    </resultMap>

    <select id="findVisibleById"
            resultMap="summaryResult">
        SELECT
            <include refid="com.example.order.sql.OrderFragments.summaryColumns"/>
        FROM orders o
        WHERE
            <include refid="com.example.order.sql.OrderFragments.visiblePredicates"/>
            AND o.id = #{id}
    </select>

</mapper>
```

### Mapper báo cáo

```java
public interface OrderReportMapper {
    long countVisibleByCustomer(
        @Param("tenantId") long tenantId,
        @Param("customerId") long customerId
    );
}
```

```xml
<mapper namespace="com.example.order.report.OrderReportMapper">

    <select id="countVisibleByCustomer"
            resultType="long">
        SELECT COUNT(*)
        FROM orders o
        WHERE
            <include refid="com.example.order.sql.OrderFragments.visiblePredicates"/>
            AND o.customer_id = #{customerId}
    </select>

</mapper>
```

Hai mapper tiêu thụ không cần gọi nhau. Chúng cùng sử dụng nội dung từ namespace chứa fragment.

## 3. SQL cuối cùng vẫn là statement của caller

Với `findVisibleById`, SQL sau khi ghép có dạng:

```sql
SELECT
    o.id AS order_id,
    o.order_number AS order_number,
    o.total AS total
FROM orders o
WHERE o.tenant_id = ?
  AND o.deleted = FALSE
  AND o.id = ?
```

Với `countVisibleByCustomer`:

```sql
SELECT COUNT(*)
FROM orders o
WHERE o.tenant_id = ?
  AND o.deleted = FALSE
  AND o.customer_id = ?
```

Fragment dùng chung không tạo một câu SELECT riêng. `tenantId` trong fragment được lấy từ tham số của **statement đang gọi**, không phải từ một đối tượng Mapper của namespace khai báo fragment.

Vì vậy:

- Số lần thực thi không tăng chỉ vì dùng include chéo namespace.
- Statement vẫn giữ ID và cấu hình thực thi của nó.
- ResultMap vẫn do statement chọn.
- Giao dịch vẫn là giao dịch của luồng gọi statement.
- Include không tự chia sẻ cache giữa hai namespace.

Nếu cần cấu hình cache tham chiếu hoặc tái sử dụng resultMap, đó là những cơ chế riêng, không phải hiệu ứng tự động của việc include SQL.

## 4. Các XML phải có mặt trong cùng Configuration

Tham chiếu đầy đủ chỉ thành công khi fragment được nạp vào cấu hình MyBatis mà statement sử dụng.

Với cấu hình MyBatis thuần, có thể đăng ký các tài nguyên:

```xml
<mappers>
    <mapper resource="mappers/sql/OrderFragments.xml"/>
    <mapper resource="mappers/OrderReadMapper.xml"/>
    <mapper resource="mappers/OrderReportMapper.xml"/>
</mappers>
```

Các đường dẫn trên là ví dụ về vị trí tài nguyên trong classpath. Phần khai báo XML và DTD của các file cần theo cấu trúc mapper và cấu hình MyBatis hợp lệ của dự án.

Khi tích hợp Spring hoặc Spring Boot, cần bảo đảm cấu hình tài nguyên mapper thực sự bao gồm XML dùng chung. Việc quét các interface Mapper không đồng nghĩa mọi XML hỗ trợ ở một thư mục tùy ý đều đã được nạp.

### XML chỉ chứa fragment có cần interface Java không?

Namespace là một định danh cấu hình. Một XML chỉ chứa `<sql>` không bắt buộc phải có interface Java rỗng để tạo ra những phương thức không được gọi.

Có thể dùng một namespace có ý nghĩa như:

```text
com.example.order.sql.OrderFragments
```

và đăng ký XML trực tiếp qua cơ chế nạp tài nguyên phù hợp.

Nếu namespace thuộc mapper có phương thức Java được gọi, cần giữ tên namespace và interface tương ứng theo cách tích hợp Mapper của dự án.

### Hai SqlSessionFactory không tự chia sẻ fragment

Nếu ứng dụng có hai `SqlSessionFactory` với hai `Configuration` khác nhau, fragment nạp ở cấu hình A không tự xuất hiện ở cấu hình B.

Cần đăng ký tài nguyên trong từng cấu hình cần dùng. Tên namespace giống nhau không tạo một kho fragment toàn cục cho toàn bộ tiến trình.

## 5. Thứ tự nạp và tham chiếu chưa giải quyết

Khi một statement được đọc trước fragment mà nó tham chiếu, MyBatis có cơ chế xử lý lại những thành phần chưa hoàn tất trong quá trình xây dựng cấu hình.

Điều đó không có nghĩa có thể bỏ qua việc nạp fragment đích. Tất cả phụ thuộc cần được cung cấp và giải quyết trước khi statement được coi là sử dụng được.

Một quy trình kiểm chứng tốt nên:

1. Nạp đầy đủ tập mapper dự kiến.
2. Yêu cầu cấu hình giải quyết các statement quan trọng.
3. Dựng SQL cho những đường đi cần dùng.
4. Phát hiện tham chiếu còn thiếu trước khi phục vụ request thực tế.

Không nên chỉ sắp file theo thứ tự chữ cái rồi coi vấn đề đã được giải quyết. Nếu đường dẫn quét không lấy được XML dùng chung, đổi thứ tự tên file không sửa được nguyên nhân.

Tương tự, một ứng dụng vừa khởi động chưa chắc đã chứng minh mọi statement chưa dùng tới đều được kiểm tra đầy đủ theo cách tích hợp hiện tại.

## 6. Include lồng: viết đầy đủ cho cả phụ thuộc bên trong

Đây là chỗ dễ nhầm khi chuyển fragment từ một mapper sang namespace dùng chung.

Giả sử trong fragment dùng chung có:

```xml
<sql id="visiblePredicates">
    <include refid="tenantPredicate"/>
    AND o.deleted = FALSE
</sql>
```

Khi fragment này được ghép vào statement ở namespace khác, không nên dựa vào giả định rằng mọi refid ngắn bên trong sẽ luôn tự quay về namespace của file khai báo fragment.

Cách rõ ràng và ổn định hơn:

```xml
<sql id="visiblePredicates">
    <include refid="com.example.order.sql.OrderFragments.tenantPredicate"/>
    AND o.deleted = FALSE
</sql>
```

Quy tắc thực hành:

- Include nội bộ trong một mapper đơn giản có thể dùng tên ngắn.
- Fragment được xuất ra để nhiều namespace dùng nên dùng tên đầy đủ cho các phụ thuộc lồng.
- Khi di chuyển fragment, rà soát cả include trực tiếp và include bên trong nó.
- Không tạo vòng tham chiếu giữa các fragment.

Một cấu trúc phụ thuộc một chiều thường dễ đọc hơn:

```text
Mapper nghiệp vụ
      |
      v
Fragment theo miền dữ liệu
      |
      v
Fragment nền nhỏ, nếu thật sự cần
```

Tránh việc mapper dùng chung lại phụ thuộc ngược vào mapper nghiệp vụ để lấy thêm một phần SQL. Quan hệ vòng làm việc nạp, sửa và đánh giá ảnh hưởng khó hơn.

## 7. Namespace không giải quyết hợp đồng alias

Fragment:

```xml
<sql id="summaryColumns">
    o.id AS order_id,
    o.order_number AS order_number
</sql>
```

yêu cầu caller có alias `o`.

Caller sau không phù hợp:

```xml
SELECT
    <include refid="com.example.order.sql.OrderFragments.summaryColumns"/>
FROM orders ord
```

Refid có thể hoàn toàn đúng, nhưng SQL cuối vẫn dùng `o.id` trong khi bảng được đặt alias `ord`.

Có hai lựa chọn phổ biến:

1. Thống nhất alias cho nhóm fragment và các caller.
2. Dùng property tĩnh của include khi thật sự cần cấu hình alias.

Ví dụ lựa chọn thứ hai:

```xml
<sql id="qualifiedIdentityColumns">
    ${tableAlias}.id AS order_id,
    ${tableAlias}.order_number AS order_number
</sql>
```

```xml
SELECT
    <include refid="com.example.order.sql.OrderFragments.qualifiedIdentityColumns">
        <property name="tableAlias" value="ord"/>
    </include>
FROM orders ord
```

Property `tableAlias` ở đây đến từ XML do ứng dụng kiểm soát khi giải quyết include. Nó không phải một tên bảng hoặc alias tùy ý lấy từ request.

Không nên dùng tham số hóa cấu trúc để cố biến một fragment có nhiều ngữ nghĩa khác nhau thành một đoạn SQL “dùng được ở mọi nơi”.

## 8. Tham số runtime vẫn là trách nhiệm của caller

Fragment có:

```xml
o.tenant_id = #{tenantId}
```

thì mọi statement sử dụng phải cung cấp tham số tên `tenantId`.

Nếu một mapper khai báo:

```java
OrderSummary findVisibleById(
    @Param("tenant") long tenantId,
    @Param("id") long id
);
```

nhưng fragment yêu cầu `#{tenantId}`, hợp đồng đã lệch. Tên biến Java `tenantId` không bù cho tên được đặt bằng `@Param("tenant")`.

Tương tự, một fragment SQL động dùng:

```xml
<if test="query != null and query.status != null">
    AND o.status = #{query.status}
</if>
```

đòi hỏi caller có cấu trúc tham số chứa `query` và thuộc tính `status` phù hợp.

Nếu mapper khác dùng `@Param("filter")`, không thể include fragment rồi kỳ vọng MyBatis tự đổi `query` thành `filter`.

Đối với fragment dùng chung, nên thống nhất mô hình tham số nhỏ và rõ. Nếu hai caller có các đầu vào khác nhau về ý nghĩa, việc sao chép một predicate ngắn có thể hợp lý hơn tạo cơ chế chuyển tên quá phức tạp.

### Property của include không thay thế giá trị JDBC

Khai báo:

```xml
<property name="tenantId" value="7"/>
```

không phải cách cung cấp tham số runtime cho `#{tenantId}`. Property phục vụ thay thế cấu hình khi ghép fragment; dữ liệu truy vấn vẫn phải được truyền theo cơ chế tham số của statement.

Giá trị dữ liệu nên tiếp tục được bind bằng `#{...}`, không chèn trực tiếp bằng `${...}`.

## 9. ResultMap không được nhập theo fragment

Fragment cột có thể tạo các nhãn:

```text
order_id
order_number
total
```

Statement sử dụng cần resultMap phù hợp với những nhãn đó. Include không tự mang theo resultMap của namespace đích.

Có thể đặt resultMap ở nơi dùng hoặc tham chiếu resultMap dùng chung bằng cơ chế riêng. Dù chọn cách nào, cần giữ rõ rằng:

- Fragment quyết định phần SQL được ghép.
- Statement quyết định cấu hình truy vấn.
- ResultMap quyết định cách đọc cột kết quả vào đối tượng.

Đổi alias cột trong fragment có thể làm nhiều mapper ánh xạ sai dù tất cả refid vẫn giải quyết thành công.

Vì vậy, nhãn cột là một phần hợp đồng công khai của projection dùng chung, tương tự như tên thuộc tính trong một đối tượng đầu ra.

## 10. Chia sẻ theo ý nghĩa, không chỉ theo văn bản

Hai câu SQL có thể cùng chứa:

```sql
deleted = FALSE
```

nhưng dùng trong những chính sách khác nhau:

- Màn hình nghiệp vụ chỉ xem dữ liệu đang hiển thị.
- Báo cáo kiểm toán cần cả dữ liệu đã xóa mềm.
- Tác vụ quản trị cần phân loại theo trạng thái xóa.

Không nên buộc mọi caller dùng fragment `visiblePredicates` chỉ để tránh lặp một dòng. Fragment đó biểu diễn một chính sách cụ thể, không phải mọi cách truy vấn bảng.

Tương tự, một JOIN dùng trong danh sách và một JOIN dùng để đếm có thể tạo số hàng khác nhau khi quan hệ là một-nhiều. Dùng chung fragment không tự bảo đảm hai statement có cùng đơn vị dữ liệu.

Những phần thường phù hợp để dùng chéo namespace là:

- Projection ổn định cho cùng một dạng kết quả.
- Nhóm predicate có cùng chính sách và tên tham số.
- JOIN có cùng alias, cardinality và mục đích.
- Các thành phần nhỏ theo miền dữ liệu mà nhiều mapper thực sự phụ thuộc.

Tránh tạo một namespace `CommonSql` chứa mọi phần của mọi bảng nếu điều đó khiến các mapper không còn ranh giới sở hữu rõ ràng.

## 11. Quản lý ảnh hưởng khi sửa fragment dùng chung

Khi thêm một predicate vào `visiblePredicates`, mọi statement include nó đều thay đổi.

Trước khi sửa cần xác định:

1. Những caller trực tiếp nào dùng fragment?
2. Có fragment khác include nó rồi tiếp tục được dùng ở nơi khác không?
3. Caller có cung cấp tham số mới nếu fragment yêu cầu không?
4. Kết quả truy vấn, số lượng đếm hoặc ánh xạ có thay đổi không?
5. Thay đổi có đúng cho tất cả các hợp đồng đang dùng không?

Nếu một nhóm caller cần chính sách mới còn nhóm khác vẫn cần hành vi cũ, có thể tạo một fragment có tên và ý nghĩa riêng. Không nên âm thầm làm fragment chung nhận thêm nhiều cờ để tùy biến mọi khác biệt.

Refid đầy đủ cũng làm việc đổi namespace trở thành thay đổi có ảnh hưởng. Di chuyển file mà giữ nguyên namespace khác với đổi namespace: trường hợp sau yêu cầu cập nhật các tham chiếu tương ứng.

## 12. Kiểm chứng cấu hình và SQL cuối

Có thể kiểm tra sự tồn tại của fragment trong cấu hình:

```java
String fragmentId =
    "com.example.order.sql.OrderFragments.visiblePredicates";

boolean registered = configuration
    .getSqlFragments()
    .containsKey(fragmentId);
```

Việc có khóa fragment chưa chứng minh mọi include lồng và statement tiêu thụ đều hợp lệ. Cần tiếp tục yêu cầu statement và dựng SQL của nó:

```java
MappedStatement statement = configuration.getMappedStatement(
    "com.example.order.OrderReadMapper.findVisibleById"
);

Map<String, Object> parameters = new HashMap<>();
parameters.put("tenantId", 7L);
parameters.put("id", 100L);

BoundSql boundSql = statement.getBoundSql(parameters);

String sql = boundSql.getSql();
List<ParameterMapping> mappings =
    boundSql.getParameterMappings();
```

Nên kiểm tra cả mapper đọc và mapper báo cáo, vì một caller có thể dùng alias hoặc tham số khác dù cùng tham chiếu một fragment.

Các nhóm kiểm chứng quan trọng:

| Nhóm | Điều cần xác nhận |
| --- | --- |
| Đăng ký tài nguyên | XML dùng chung thuộc đúng Configuration. |
| Tham chiếu | Refid đầy đủ đúng và include lồng được giải quyết. |
| SQL | Alias, dấu phẩy, WHERE và toán tử nối hợp lệ. |
| Tham số | Tên và kiểu phù hợp mọi caller. |
| Kết quả | Nhãn cột phù hợp resultMap. |
| Phạm vi | Tenant và điều kiện xóa mềm xuất hiện đúng. |
| Thay đổi chung | Tất cả caller quan trọng vẫn đúng hợp đồng. |

`BoundSql` giúp quan sát câu SQL đã được dựng; kiểm thử tích hợp với cơ sở dữ liệu thực tế vẫn cần để xác nhận cú pháp, kiểu bind và dữ liệu trả về.

Với điều kiện phạm vi, hãy có dữ liệu ngoài tenant hoặc đã xóa mềm trong bộ dữ liệu kiểm thử. Chỉ tạo một hàng đúng phạm vi sẽ khó phát hiện predicate bị bỏ.

## 13. Chẩn đoán lỗi thường gặp

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| Không tìm thấy fragment có tên đầy đủ | Namespace, id, chữ hoa thường và XML đã được nạp hay chưa. |
| Refid dùng tên file nhưng không chạy | Refid phải là namespace cộng id, không phải đường dẫn tài nguyên. |
| Dùng trong mapper gốc được, dùng chéo namespace lỗi | Kiểm tra include lồng còn dùng tên ngắn. |
| Một SqlSessionFactory chạy được, factory khác lỗi | Tài nguyên có được đăng ký trong từng Configuration không. |
| Tìm được fragment nhưng SQL báo alias không tồn tại | Hợp đồng alias của fragment và caller không khớp. |
| Báo thiếu tham số | Tên @Param của caller khác tên fragment yêu cầu. |
| Kết quả ánh xạ thiếu thuộc tính | Nhãn cột thay đổi hoặc resultMap không phù hợp. |
| Xung đột định danh khi nạp | Có khai báo trùng namespace và id ngoài chủ định. |
| Sửa một fragment làm nhiều truy vấn đổi hành vi | Cần xem lại nhóm caller và hợp đồng thực sự được chia sẻ. |

Tham chiếu fragment giữa các namespace hiệu quả khi phụ thuộc được viết tường minh: tên đầy đủ để tìm đúng fragment, cùng Configuration để tài nguyên tồn tại và một hợp đồng nhỏ về alias, tham số, nhãn cột cùng ý nghĩa nghiệp vụ.

Khi các điều đó rõ ràng, MyBatis có thể ghép lại SQL dùng chung mà mỗi statement vẫn giữ được mục đích, cách ánh xạ và phạm vi truy vấn của riêng nó.
