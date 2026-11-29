# Phân biệt thay thế lúc nạp Mapper với ràng buộc lúc thực thi

Trong MyBatis, một mapper có thể chứa cả `${...}`, `#{...}`, property của `<include>` và biến do `<bind>` tạo ra. Các thành phần này có thể trông giống những cách “truyền tham số”, nhưng chúng hoạt động ở những thời điểm khác nhau và có trách nhiệm khác nhau.

Một property dùng để chọn alias trong fragment không phải tham số JDBC. Ngược lại, ID hoặc trạng thái của một request không nên được thay trực tiếp vào cấu trúc SQL chỉ vì chúng là chuỗi.

Trong chương **Tái sử dụng SQL** của module **MYBATIS**, phân biệt các giai đoạn này giúp thiết kế fragment đúng hợp đồng, truyền giá trị Java nhất quán và tránh nhầm lẫn giữa cấu hình SQL với dữ liệu của từng lần gọi Mapper.

## 1. Ba giai đoạn cần phân biệt

Có thể hình dung một statement đi qua ba giai đoạn:

```text
Mapper XML và properties cấu hình
                |
                v
Nạp, giải quyết include, xây dựng statement
                |
                v
Tham số của lời gọi Mapper hiện tại
                |
                v
Dựng SQL động nếu có if, choose, foreach, bind...
                |
                v
Chuẩn bị JDBC statement và bind giá trị
                |
                v
Thực thi tại cơ sở dữ liệu
```

| Giai đoạn | Thứ được xử lý | Ví dụ |
| --- | --- | --- |
| Nạp và xây dựng Mapper | Cấu hình, fragment, property của include | Alias cố định `o`, schema cấu hình, refid của fragment. |
| Dựng SQL cho lời gọi cụ thể | Tham số Java và biểu thức SQL động | Có thêm bộ lọc hay không, số phần tử trong IN, mẫu tìm kiếm. |
| Bind và thực thi JDBC | Giá trị ứng với từng placeholder | ID, tenant ID, trạng thái, ngày giờ. |

Các giai đoạn có liên hệ nhưng không thể thay thế nhau.

Đặc biệt, không nên đồng nhất “runtime” với “chỉ còn thay giá trị”. MyBatis vẫn có thể tạo cấu trúc SQL khác nhau theo từng lời gọi thông qua SQL động. Điều cần phân biệt là cấu trúc do mapper kiểm soát với giá trị được bind qua JDBC.

## 2. Thay thế lúc nạp Mapper: chọn cấu trúc tĩnh

Giả sử có fragment dùng một alias do caller của `<include>` cung cấp:

```xml
<sql id="orderColumns">
    ${tableAlias}.id AS order_id,
    ${tableAlias}.status AS order_status
</sql>
```

Statement sử dụng:

```xml
<select id="findByStatus"
        resultMap="orderRowResult">
    SELECT
        <include refid="orderColumns">
            <property name="tableAlias" value="o"/>
        </include>
    FROM orders o
    WHERE o.tenant_id = #{tenantId}
      AND o.status = #{status}
</select>
```

Trong quá trình giải quyết include, property `tableAlias=o` được dùng để thay `${tableAlias}` trong fragment.

Phần projection trở thành:

```sql
o.id AS order_id,
o.status AS order_status
```

Alias `o` xuất phát từ XML do ứng dụng kiểm soát. Nó không được lấy từ request, không tạo placeholder và không được bind bằng `PreparedStatement.setString()`.

Sau khi statement đã được xây dựng với alias đó, truyền thêm một giá trị `tableAlias` trong Map tham số runtime không làm nội dung đã thay thành `o` tự đổi sang alias khác.

### Không phải lời gọi Java cho fragment

Property trong `<include>` không giống tham số của một phương thức:

```java
orderColumns("o");
```

Đây chỉ là một cách hình dung dễ gây nhầm. `<include>` tham gia ghép cấu trúc mapper, không thực hiện một lần gọi hàm tại mỗi lần truy vấn.

Fragment cũng không trở thành một statement riêng để cơ sở dữ liệu thực thi.

## 3. Ràng buộc lúc thực thi: truyền giá trị dữ liệu

Interface tương ứng với statement trên:

```java
public interface OrderMapper {
    List<OrderRow> findByStatus(
        @Param("tenantId") long tenantId,
        @Param("status") String status
    );
}
```

Lời gọi:

```java
List<OrderRow> orders =
    mapper.findByStatus(7L, "DRAFT");
```

SQL có dạng:

```sql
SELECT
    o.id AS order_id,
    o.status AS order_status
FROM orders o
WHERE o.tenant_id = ?
  AND o.status = ?
```

Giá trị của hai placeholder lần lượt là `7L` và `"DRAFT"`.

MyBatis dùng ánh xạ tham số và TypeHandler phù hợp để gán giá trị qua JDBC. Về ý tưởng, nó thực hiện những thao tác tương ứng với:

```java
preparedStatement.setLong(1, 7L);
preparedStatement.setString(2, "DRAFT");
```

Đoạn Java này minh họa cơ chế, không phải lời gọi mà ứng dụng cần tự viết khi đã dùng Mapper.

Lần gọi tiếp theo:

```java
mapper.findByStatus(9L, "CONFIRMED");
```

vẫn dùng alias `o`, nhưng có giá trị tenant và trạng thái khác.

### Placeholder không phải phép nối chuỗi có escape

Không nên hình dung `#{status}` là thao tác tạo chuỗi:

```text
"... status = '" + escapedStatus + "'"
```

Placeholder cùng giá trị bind là hai phần tách biệt của cơ chế JDBC. Một chuỗi có dấu nháy hoặc những từ như `OR` vẫn được truyền như dữ liệu, thay vì trở thành một toán tử mới trong câu SQL.

Việc log có thể hiển thị SQL cùng giá trị không thay đổi cơ chế này. Chuỗi log đã định dạng không phải bằng chứng rằng driver đã ghép dữ liệu bằng phép nối văn bản.

## 4. Ví dụ đầy đủ có cả hai giai đoạn

```xml
<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderRowResult"
               type="com.example.order.OrderRow">
        <id property="id" column="order_id"/>
        <result property="status" column="order_status"/>
    </resultMap>

    <sql id="orderColumns">
        ${tableAlias}.id AS order_id,
        ${tableAlias}.status AS order_status
    </sql>

    <select id="findByStatus"
            resultMap="orderRowResult">
        SELECT
            <include refid="orderColumns">
                <property name="tableAlias" value="o"/>
            </include>
        FROM orders o
        WHERE o.tenant_id = #{tenantId}
          AND o.status = #{status}
        ORDER BY o.id
    </select>

</mapper>
```

`OrderRow` là JavaBean có thuộc tính `id` và `status`.

Phân loại các tên trong mapper:

| Tên hoặc cú pháp | Nguồn | Vai trò |
| --- | --- | --- |
| `orderColumns` | ID fragment trong mapper | Xác định đoạn SQL được ghép. |
| `tableAlias` | Property của include | Thay văn bản trong fragment khi xử lý include. |
| `o` | Giá trị XML cố định | Alias bảng trong cấu trúc SQL. |
| `tenantId` | Tham số có tên của Mapper | Giá trị runtime được bind bằng JDBC. |
| `status` | Tham số có tên của Mapper | Giá trị runtime được bind bằng JDBC. |
| `orderRowResult` | ResultMap trong cấu hình | Ánh xạ các cột kết quả thành thuộc tính Java. |

Đây là một statement có cấu trúc được chuẩn bị từ mapper và giá trị thay đổi theo từng lời gọi.

## 5. Không kết luận rằng mọi ${...} đều chạy lúc nạp

Cùng cú pháp `${...}` có thể xuất hiện trong các ngữ cảnh khác nhau.

### 5.1. Property cấu hình được giải quyết khi đọc mapper

Ví dụ cấu hình MyBatis có property:

```xml
<properties>
    <property name="appSchema" value="learning"/>
</properties>
```

Một mapper có thể dùng:

```xml
SELECT id, status
FROM ${appSchema}.orders
WHERE id = #{id}
```

Khi property cấu hình được áp dụng, tên schema trở thành một phần cấu trúc:

```sql
FROM learning.orders
```

Đây là cấu hình do ứng dụng kiểm soát. Tham số `id` vẫn là giá trị của từng lần thực thi.

### 5.2. Property cục bộ của include được dùng khi ghép fragment

Ví dụ `${tableAlias}` nhận giá trị `o` từ `<property>` trong include thuộc nhóm này.

### 5.3. Thay thế văn bản khi dựng SQL runtime

Nếu `${...}` còn lại trong nội dung SQL và được xử lý như thành phần SQL động, nó có thể lấy giá trị từ ngữ cảnh runtime rồi chèn trực tiếp thành văn bản.

Ví dụ:

```xml
<select id="findWithUnsafeSort"
        resultType="com.example.order.OrderRow">
    SELECT id, status
    FROM orders
    ORDER BY ${sortBy}
</select>
```

Nếu `sortBy` chưa được thay bởi cấu hình và được lấy từ tham số của lời gọi, nó là thay thế văn bản runtime, không phải bind giá trị.

Vì vậy, quy tắc “dấu đô la là lúc khởi động, dấu thăng là lúc chạy” không đúng trong mọi trường hợp. Phải xem:

1. Biểu thức nằm ở đâu?
2. Nguồn biến nào được cung cấp?
3. Nó đã được giải quyết ở giai đoạn trước chưa?
4. Nếu còn lại, nó sẽ được xử lý theo cơ chế nào?

Dữ liệu không tin cậy không nên được đưa vào cấu trúc SQL trực tiếp ở bất kỳ giai đoạn nào.

## 6. #{...} có thể được phân tích sớm, nhưng giá trị vẫn được bind sau

Với một statement tĩnh, MyBatis có thể chuẩn bị cấu trúc SQL và metadata tham số khi xây dựng statement. Với SQL động, phần xử lý đó còn phụ thuộc SQL được tạo cho lời gọi cụ thể.

Điểm bất biến cần nhớ là: **giá trị dữ liệu cụ thể của request không được chốt trong mapper chỉ vì placeholder đã được phân tích**.

```xml
WHERE id = #{id}
```

có thể dẫn tới SQL và metadata đã biết:

```text
SQL: WHERE id = ?
Tham số cần đọc: id
```

Giá trị `100L` hoặc `200L` được lấy theo lần thực thi tương ứng.

Do đó, cần phân biệt:

- Phân tích khai báo tham số.
- Xác định SQL và các ánh xạ tham số.
- Gán giá trị thực tế vào JDBC statement.

Gọi chung cả ba việc là “thay biến” sẽ làm mất ranh giới quan trọng giữa cấu trúc và dữ liệu.

## 7. Property của include không trở thành tham số runtime

Giả sử caller có:

```xml
<include refid="orderColumns">
    <property name="tableAlias" value="o"/>
</include>
```

Điều đó không đồng nghĩa ngữ cảnh runtime có một tham số Java tên `tableAlias` với giá trị `"o"`.

Nếu viết thêm:

```xml
WHERE some_value = #{tableAlias}
```

không nên kỳ vọng placeholder này nhận property của include. Nó yêu cầu một giá trị từ cơ chế tham số runtime hoặc ngữ cảnh runtime thích hợp.

Tương tự:

```xml
<property name="tenantId" value="7"/>
```

không phải cách khai báo giá trị `tenantId` cho `#{tenantId}`.

Property của include phục vụ thay thế property trong giai đoạn ghép. `#{...}` phục vụ ánh xạ dữ liệu khi thực thi.

Để tránh nhầm lẫn, có thể dùng tên cho hai nhóm theo ý nghĩa:

```text
Cấu trúc: tableAlias, columnPrefix, schemaName
Dữ liệu: tenantId, orderId, status, createdBefore
```

Tên không tự bảo đảm tính an toàn, nhưng giúp người đọc xác định hợp đồng của fragment.

## 8. Không truyền alias từ request bằng cách đổi sang #{...}

Placeholder JDBC không thay được vai trò của một định danh SQL:

```xml
SELECT #{columnName}
FROM orders
```

Đoạn trên không có nghĩa “đọc cột có tên bằng giá trị columnName”. Placeholder đại diện cho giá trị; tùy vị trí và cơ sở dữ liệu, nó có thể trở thành một hằng trong kết quả hoặc gây lỗi cú pháp.

Tương tự:

```xml
ORDER BY #{sortColumn}
```

không phải cách chọn cột sắp xếp động theo tên.

Nếu cấu trúc cần thay đổi theo lựa chọn runtime, hãy để mapper chọn giữa các mảnh SQL đã được kiểm soát:

```xml
ORDER BY
<choose>
    <when test='sortBy == "status"'>
        o.status, o.id
    </when>
    <when test='sortBy == "createdAt"'>
        o.created_at, o.id
    </when>
    <otherwise>
        o.id
    </otherwise>
</choose>
```

Ví dụ giả định Mapper cung cấp tham số `@Param("sortBy") String sortBy`.

Đây là thay đổi cấu trúc SQL runtime có chủ định. Dữ liệu lựa chọn chỉ quyết định nhánh; tên cột trong từng nhánh do ứng dụng kiểm soát.

Không cần chèn trực tiếp tên cột do client gửi bằng `${sortBy}`.

## 9. SQL động và bind vẫn hoạt động sau khi include được giải quyết

Một fragment có thể chứa:

```xml
<sql id="optionalStatusPredicate">
    <if test="status != null">
        AND o.status = #{status}
    </if>
</sql>
```

Caller:

```xml
SELECT o.id, o.status
FROM orders o
<where>
    o.tenant_id = #{tenantId}
    <include refid="optionalStatusPredicate"/>
</where>
```

Include đưa cấu trúc `<if>` vào statement. Nó không quyết định một lần tại lúc nạp rằng `status` có `null` hay không.

Mỗi khi SQL động được dựng với tham số cụ thể:

- Nếu có trạng thái, predicate được thêm.
- Nếu trạng thái vắng mặt, predicate bị bỏ.
- Điều kiện tenant vẫn còn.

Fragment cũng có thể chứa `<bind>`:

```xml
<bind name="statusPattern"
      value="status == null ? null : '%' + status + '%'"/>
```

Đây là một biến được tính trong ngữ cảnh SQL động runtime. Nó khác property của include:

| Cơ chế | Đọc dữ liệu từ đâu? | Dùng cho việc gì? |
| --- | --- | --- |
| Property cấu hình | Cấu hình ứng dụng | Thay các thành phần cấu hình của mapper. |
| Property trong include | Nội dung include và ngữ cảnh property tương ứng | Chuyên biệt hóa fragment khi ghép. |
| Tham số `@Param` | Lời gọi Java hiện tại | Cung cấp dữ liệu cho biểu thức và placeholder. |
| `<bind>` | Biểu thức OGNL trên ngữ cảnh runtime | Chuẩn bị giá trị dùng tiếp trong SQL động. |

Một giá trị tạo bằng `<bind>` vẫn nên được truyền qua `#{...}` khi nó đóng vai trò dữ liệu.

## 10. Ví dụ lỗi: tưởng property được lấy từ tham số Java

Giả sử có fragment:

```xml
<sql id="columns">
    ${alias}.id,
    ${alias}.status
</sql>
```

Caller cố làm:

```xml
<include refid="columns">
    <property name="alias" value="${requestedAlias}"/>
</include>
```

và mong `requestedAlias` được lấy từ tham số của lời gọi Mapper.

Đây không phải một hợp đồng truyền tham số runtime rõ ràng. Property đang được xử lý ở giai đoạn ghép mapper. Nếu biến không được cung cấp ở ngữ cảnh property thích hợp, không nên mặc định nó sẽ được báo lỗi ngay hoặc sẽ tự biến thành một tham số JDBC đúng kiểu.

Một placeholder chưa được giải quyết còn có thể tồn tại tới giai đoạn xử lý sau và dẫn tới thay thế văn bản ngoài dự kiến. Điều đó càng làm cấu hình khó đánh giá.

Cách sửa tùy theo ý định:

- Nếu alias là cấu trúc cố định, truyền giá trị XML cố định như `o`.
- Nếu cần vài biến thể SQL, định nghĩa các nhánh hoặc statement có cấu trúc rõ.
- Nếu đó là một giá trị dữ liệu, giữ cấu trúc cố định và truyền bằng `#{...}`.

Không dùng cùng một tên để vừa đại diện một property cấu trúc, vừa đại diện dữ liệu của request.

## 11. Thay đổi cấu hình không giống thay đổi tham số

Giả sử statement đã được xây dựng với:

```text
appSchema = learning
tableAlias = o
```

Sau đó, lời gọi Mapper có Map:

```java
Map<String, Object> parameters = new HashMap<>();
parameters.put("appSchema", "archive");
parameters.put("tableAlias", "x");
parameters.put("id", 100L);
```

Những tên trùng không tự sửa các phần văn bản đã được thay lúc nạp. Statement vẫn có thể tham chiếu `learning.orders` và alias `o`.

Muốn thay đổi cấu trúc cấu hình đã được áp dụng, cần sử dụng cơ chế nạp hoặc xây dựng lại cấu hình, statement phù hợp với vòng đời ứng dụng. Không nên chỉ thay Map tham số rồi kỳ vọng mapper tự được ghép lại.

Cũng không nên sửa trực tiếp một cấu hình đang dùng chung giữa nhiều request để chọn schema cho từng request. Một nhu cầu như multi-tenancy theo schema cần thiết kế quản lý kết nối hoặc định tuyến phù hợp, với phạm vi và nguồn dữ liệu được kiểm soát.

Tái sử dụng fragment giúp quản lý nguồn XML. Nó không biến mọi cấu trúc cấu hình thành tham số động.

## 12. Kiểm chứng từng giai đoạn

### Kiểm tra cấu hình và statement

Xác nhận:

- Mapper chứa fragment đã được nạp.
- Refid và namespace đúng.
- Những property cấu trúc bắt buộc có giá trị thích hợp.
- Alias và tên bảng sau khi ghép hợp lệ.
- Không còn placeholder cấu trúc chưa được giải quyết ngoài chủ định.

Lỗi tham chiếu có thể lộ ra trong quá trình nạp hoặc hoàn tất statement; không nên dùng việc ứng dụng vừa khởi động làm bằng chứng duy nhất rằng mọi statement đều đã được kiểm tra đầy đủ.

### Kiểm tra SQL theo hai bộ tham số

Có thể lấy `BoundSql` mà chưa thực thi JDBC:

```java
Configuration configuration =
    sqlSessionFactory.getConfiguration();

MappedStatement statement = configuration.getMappedStatement(
    "com.example.order.OrderMapper.findByStatus"
);

Map<String, Object> first = new HashMap<>();
first.put("tenantId", 7L);
first.put("status", "DRAFT");

Map<String, Object> second = new HashMap<>();
second.put("tenantId", 9L);
second.put("status", "CONFIRMED");

BoundSql firstSql = statement.getBoundSql(first);
BoundSql secondSql = statement.getBoundSql(second);
```

Với statement ở ví dụ đầy đủ, cấu trúc SQL của hai bộ tham số nên giống nhau: cùng alias `o`, cùng hai placeholder. Các tham số dữ liệu khác nhau.

Nếu statement có `<if>` hoặc `<foreach>`, hình dạng SQL có thể khác nhau theo đầu vào. Đó là hành vi SQL động, không phải dấu hiệu property cấu hình đã được bind lại.

`getBoundSql()` dựng hoặc cung cấp SQL cùng metadata tham số; nó chưa gọi `PreparedStatement.setXxx()` và chưa thực thi truy vấn. Muốn xác nhận kiểu bind và kết quả dữ liệu cần kiểm thử với JDBC và cơ sở dữ liệu thực tế.

### Kiểm tra dữ liệu có ký tự đặc biệt

Với một giá trị String chứa dấu nháy, SQL bind giá trị phải giữ nguyên cấu trúc statement. Giá trị không được làm xuất hiện một toán tử, comment hoặc mệnh đề mới trong SQL.

Đồng thời, cần kiểm tra ý nghĩa của dữ liệu đối với toán tử đang dùng. Chẳng hạn bind một mẫu `LIKE` không tự loại ý nghĩa wildcard `%` và `_`.

## 13. Chẩn đoán theo dấu hiệu

| Dấu hiệu | Giai đoạn cần xem trước |
| --- | --- |
| Không tìm được fragment | Nạp mapper, namespace và refid. |
| Alias vẫn là giá trị cũ dù đổi Map tham số | Property đã được thay khi xây dựng statement. |
| Placeholder cấu trúc chưa được thay | Nguồn property và nơi nó được áp dụng. |
| Không tìm thấy tham số cho `#{...}` | Tên `@Param`, JavaBean hoặc biến runtime trong ngữ cảnh. |
| SQL có trực tiếp nội dung từ request | Tìm thay thế văn bản runtime bằng `${...}`. |
| `ORDER BY #{column}` không sắp xếp theo cột mong muốn | Nhầm giá trị với định danh SQL. |
| Số placeholder thay đổi theo danh sách | Xem foreach và SQL động runtime. |
| Tên bind không nhận property của include | Nhầm hai ngữ cảnh có vòng đời khác nhau. |
| SQL đúng cấu trúc nhưng bind sai kiểu | Kiểm tra metadata tham số, JDBC type và TypeHandler. |

Cách đọc mapper hiệu quả là hỏi ba câu theo thứ tự: phần nào được quyết định từ cấu hình, phần nào được quyết định bởi SQL động của lời gọi hiện tại và giá trị nào được gửi qua JDBC.

Khi giữ các ranh giới đó rõ ràng, fragment có thể tái sử dụng cấu trúc SQL mà không làm mờ nguồn dữ liệu. Alias và schema được quản lý như cấu trúc có kiểm soát; ID, trạng thái và các giá trị nghiệp vụ được truyền như tham số dữ liệu; còn các lựa chọn SQL động được thể hiện trực tiếp bằng những nhánh mapper có thể quan sát và kiểm chứng.
