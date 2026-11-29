# Tùy biến ngôn ngữ SQL bằng LanguageDriver

MyBatis cho phép ứng dụng Java chủ động viết SQL, rồi dùng Mapper, `SqlSession`, `resultMap` và `TypeHandler` để thống nhất cách truyền tham số và đọc kết quả. Phần SQL thường được viết trong XML hoặc annotation, nhưng MyBatis không buộc mọi dự án phải sử dụng đúng một cú pháp kịch bản.

`LanguageDriver` là điểm mở rộng để chuyển một dạng kịch bản SQL thành cách tạo câu lệnh mà MyBatis hiểu. Nó phù hợp khi dự án cần một ngôn ngữ template, một DSL có phạm vi rõ ràng hoặc một quy ước biểu diễn SQL dùng chung. Điểm mở rộng này nằm gần khâu xây dựng SQL, khác với interceptor can thiệp vào các bước thực thi đã diễn ra sau đó.

## 1. LanguageDriver thay đổi điều gì?

Giả sử SQL thông thường được viết như sau:

```xml
<select id="search" resultType="com.example.OrderSummary">
  SELECT id, total_amount
  FROM orders
  WHERE tenant_id = #{tenantId}
  <if test="status != null">
    AND status = #{status}
  </if>
</select>
```

Driver XML mặc định hiểu các thẻ `<if>`, `<foreach>`, `<where>`, `<set>`, `<choose>` và các quy tắc tham số liên quan. Một driver tùy biến có thể nhận một dạng khác, chẳng hạn:

```text
orders.search
```

rồi chuyển tên đó thành một template SQL đã được kiểm soát. Driver cũng có thể tích hợp một template engine, nhưng phải duy trì đúng hợp đồng của MyBatis về tham số và kết quả SQL.

`LanguageDriver` không tự thay ngôn ngữ mà cơ sở dữ liệu hỗ trợ. Nếu database không hiểu một cú pháp SQL, việc chọn driver mới không làm cú pháp đó trở nên hợp lệ. Driver chỉ có thể chuyển một đầu vào sang SQL đích thích hợp nếu chính nó có logic chuyển đổi đó.

## 2. Hai giai đoạn cần phân biệt

```mermaid
flowchart TD
    A[XML mapper hoặc annotation] --> B[LanguageDriver.createSqlSource]
    B --> C[SqlSource gắn với MappedStatement]
    C --> D[SqlSource.getBoundSql với tham số của mỗi lần gọi]
    D --> E[BoundSql: SQL, mapping, additional parameters]
    E --> F[Executor tạo khóa và xử lý cache]
    F --> G[Khi cần: ParameterHandler bind tham số]
    G --> H[JDBC thực thi và ResultSetHandler ánh xạ]
```

### Giai đoạn xây dựng statement

Khi MyBatis phân tích Mapper, driver được chọn để tạo `SqlSource`. Nếu ngôn ngữ tùy biến cần phân tích template, kiểm tra cú pháp hoặc xây cây biểu diễn, đây thường là nơi phù hợp để thực hiện phần công việc có thể tái sử dụng.

Một số lỗi cú pháp có thể xuất hiện ngay khi xây `SqlSessionFactory` hoặc khi mapper được phân tích, tùy cách ứng dụng khởi tạo mapper. Không nên khẳng định mọi lỗi đều chắc chắn được phát hiện lúc khởi động nếu cơ chế khởi tạo của ứng dụng còn trì hoãn một phần công việc.

### Giai đoạn xử lý mỗi lời gọi

`SqlSource.getBoundSql(parameterObject)` tạo `BoundSql` theo tham số của lần gọi. Với SQL động, hai lần gọi cùng Mapper có thể tạo SQL khác nhau hoặc số lượng tham số khác nhau.

Vì vậy, `createSqlSource(...)` không phải callback để lấy tenant, người dùng hiện tại hay giá trị tham số của mọi request. Những dữ liệu theo request phải được đưa vào đúng luồng tạo `BoundSql` hoặc binding, không được đóng băng nhầm vào một `SqlSource` dùng chung.

## 3. Hợp đồng của giao diện LanguageDriver

Ba phương thức chính của MyBatis 3 là:

```java
public interface LanguageDriver {
    ParameterHandler createParameterHandler(
        MappedStatement mappedStatement,
        Object parameterObject,
        BoundSql boundSql
    );

    SqlSource createSqlSource(
        Configuration configuration,
        XNode script,
        Class<?> parameterType
    );

    SqlSource createSqlSource(
        Configuration configuration,
        String script,
        Class<?> parameterType
    );
}
```

| Phương thức | Vai trò |
|---|---|
| `createSqlSource(..., XNode, ...)` | Nhận kịch bản đến từ cấu trúc XML mapper |
| `createSqlSource(..., String, ...)` | Nhận kịch bản dạng chuỗi, thường gặp với annotation |
| `createParameterHandler(...)` | Tạo bộ bind tham số cho `BoundSql` của lần thực thi |

`parameterType` là thông tin kiểu mà quá trình xây statement cung cấp. Nó không phải đối tượng chứa giá trị tham số hiện tại và cũng không nên được xem là bằng chứng rằng mọi lời gọi sẽ chỉ nhận một POJO theo cùng cách đơn giản. `@Param`, nhiều tham số hoặc cấu hình mapper có thể khiến cấu trúc đầu vào là map.

### 3.1. SqlSource và BoundSql

`SqlSource` biểu diễn cách tạo truy vấn cho một mapped statement. `BoundSql` là sản phẩm cho một lần gọi cụ thể, gồm:

- SQL sau khi áp dụng logic động.
- Danh sách `ParameterMapping` theo thứ tự bind.
- Đối tượng tham số.
- Additional parameters phục vụ SQL động và những giá trị bổ sung cần thiết.

Nếu driver tự tạo `BoundSql`, nó phải giữ các thành phần này nhất quán. Tạo SQL có ba dấu `?` nhưng chỉ có hai mapping là lỗi của driver, dù câu SQL nhìn hợp lệ khi đọc bằng mắt.

### 3.2. ParameterHandler không nhất thiết phải tự viết lại

Một ngôn ngữ tùy biến vẫn có thể chuyển đầu vào thành cú pháp MyBatis chuẩn và dùng `DefaultParameterHandler` thông qua driver XML. Đây thường là cách giảm phạm vi mã phải tự duy trì.

Chỉ cần tùy biến bộ bind nếu ngôn ngữ có ngữ nghĩa tham số mà cơ chế chuẩn không đáp ứng. Nếu yêu cầu chỉ là chuyển đổi một kiểu dữ liệu Java sang JDBC, `TypeHandler` thường thích hợp hơn việc viết lại cả `ParameterHandler`.

## 4. Các driver có sẵn và cú pháp script

### XMLLanguageDriver

`XMLLanguageDriver` là driver quen thuộc khi dùng mapper XML và SQL động kiểu MyBatis. Khi dùng annotation, phần SQL động cần được biểu diễn thành script thích hợp:

```java
@Select({
    "<script>",
    "SELECT id, total_amount FROM orders",
    "WHERE tenant_id = #{tenantId}",
    "<if test='status != null'>",
    "  AND status = #{status}",
    "</if>",
    "ORDER BY id",
    "</script>"
})
List<OrderSummary> search(
    @Param("tenantId") long tenantId,
    @Param("status") String status
);
```

Các dấu so sánh và ký tự đặc biệt cần tuân theo quy tắc XML khi nằm trong script XML. Việc SQL nằm trong chuỗi Java không loại bỏ bước phân tích XML của nội dung `<script>`.

### RawLanguageDriver

`RawLanguageDriver` dành cho cách xử lý không chấp nhận SQL động theo cơ chế kịch bản của driver XML. SQL tĩnh vẫn có thể có `#{...}` để bind giá trị. “Raw” ở đây không có nghĩa nên tự nối mọi giá trị vào chuỗi SQL.

Nếu dự án chỉ cần SQL động tiêu chuẩn, hãy bắt đầu bằng `XMLLanguageDriver`. Một cú pháp mới chỉ có ích khi nó đem lại lợi ích cụ thể hơn chi phí học, kiểm thử và bảo trì.

## 5. Ví dụ: một DSL tên template có phạm vi cố định

Ví dụ này xây một driver cho ngôn ngữ rất nhỏ: nội dung của statement là tên template `orders.search`. Tên được ánh xạ sang SQL do lập trình viên kiểm soát, có tenant bắt buộc, trạng thái bắt buộc và mức tổng tiền tối thiểu tùy chọn.

Thiết kế này có một số giới hạn có chủ ý:

- Không nhận SQL tùy ý từ người dùng.
- Không phân tích mọi cú pháp SQL bằng phép thay chuỗi.
- Không hỗ trợ đặt các thẻ XML động trực tiếp bên trong phần nội dung DSL.
- Dùng lại driver XML cho SQL động và binding sau khi đã chọn template.

Việc giới hạn ngôn ngữ giúp ví dụ triển khai đầy đủ cả đường XML lẫn annotation mà không phải xây một bộ phân tích SQL tổng quát.

### 5.1. Driver Java

```java
package com.example.mybatis;

import org.apache.ibatis.builder.BuilderException;
import org.apache.ibatis.executor.parameter.ParameterHandler;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.SqlSource;
import org.apache.ibatis.parsing.XNode;
import org.apache.ibatis.scripting.LanguageDriver;
import org.apache.ibatis.scripting.xmltags.XMLLanguageDriver;
import org.apache.ibatis.session.Configuration;

public final class NamedOrderLanguageDriver implements LanguageDriver {
    private static final String ORDER_SEARCH_SCRIPT =
        "<script>"
            + "SELECT id, total_amount "
            + "FROM orders "
            + "WHERE tenant_id = #{tenantId, jdbcType=BIGINT} "
            + "AND status = #{status, jdbcType=VARCHAR} "
            + "<if test='minTotal != null'>"
            + "AND total_amount &gt;= #{minTotal, jdbcType=DECIMAL} "
            + "</if>"
            + "ORDER BY id"
            + "</script>";

    private final XMLLanguageDriver xml = new XMLLanguageDriver();

    @Override
    public SqlSource createSqlSource(
            Configuration configuration,
            String script,
            Class<?> parameterType) {

        String name = requireTemplateName(script);
        String expanded;

        switch (name) {
            case "orders.search":
                expanded = ORDER_SEARCH_SCRIPT;
                break;
            default:
                throw new BuilderException(
                    "Unknown named order template: " + name
                );
        }

        return xml.createSqlSource(
            configuration,
            expanded,
            parameterType
        );
    }

    @Override
    public SqlSource createSqlSource(
            Configuration configuration,
            XNode script,
            Class<?> parameterType) {

        if (!script.getChildren().isEmpty()) {
            throw new BuilderException(
                "Named order template must contain text only"
            );
        }

        return createSqlSource(
            configuration,
            script.getStringBody(),
            parameterType
        );
    }

    @Override
    public ParameterHandler createParameterHandler(
            MappedStatement mappedStatement,
            Object parameterObject,
            BoundSql boundSql) {

        return xml.createParameterHandler(
            mappedStatement,
            parameterObject,
            boundSql
        );
    }

    private static String requireTemplateName(String script) {
        if (script == null || script.trim().isEmpty()) {
            throw new BuilderException("Named order template is required");
        }
        return script.trim();
    }
}
```

Driver không lưu tenant hoặc tham số của lần gọi vào field. Template là hằng số và phần dựng SQL động được giao lại cho `XMLLanguageDriver`.

Khi `minTotal` bằng null, `SqlSource` được tạo từ template này sẽ sinh truy vấn không có điều kiện tổng tiền. Khi `minTotal` có giá trị, SQL có thêm điều kiện và mapping tương ứng. Không cần plugin sửa SQL sau khi khóa cache đã được tính.

### 5.2. Dùng với annotation và @Lang

```java
package com.example;

import java.math.BigDecimal;
import java.util.List;

import com.example.mybatis.NamedOrderLanguageDriver;
import org.apache.ibatis.annotations.Lang;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface OrderMapper {
    @Lang(NamedOrderLanguageDriver.class)
    @Select("orders.search")
    @Results({
        @Result(column = "id", property = "id", id = true),
        @Result(column = "total_amount", property = "totalAmount")
    })
    List<OrderSummary> search(
        @Param("tenantId") long tenantId,
        @Param("status") String status,
        @Param("minTotal") BigDecimal minTotal
    );
}
```

`OrderSummary` trong ví dụ là DTO có các thuộc tính `id` và `totalAmount` với cách truy cập tương thích MyBatis. `@Results` vẫn xử lý ánh xạ kết quả như bình thường; driver chỉ thay cách diễn giải phần kịch bản SQL và cách tạo bộ bind theo hợp đồng của nó.

`@Lang` được đặt trên phương thức mapper. Nó không phải cách khai báo toàn bộ SQL template thành một ngôn ngữ cho mọi mapper trong ứng dụng.

### 5.3. Dùng với XML mapper

Đây là một cách sử dụng khác, dành cho một interface riêng, ví dụ `com.example.OrderXmlMapper` có phương thức `search(...)` với ba `@Param` giống trên:

```xml
<mapper namespace="com.example.OrderXmlMapper">
  <resultMap id="orderSummary" type="com.example.OrderSummary">
    <id property="id" column="id"/>
    <result property="totalAmount" column="total_amount"/>
  </resultMap>

  <select id="search"
          lang="com.example.mybatis.NamedOrderLanguageDriver"
          resultMap="orderSummary">
    orders.search
  </select>
</mapper>
```

Không cần thêm `<script>` trong nội dung XML trên: driver tùy biến đang mong nhận tên template dạng text. Chính driver tạo script chuẩn để giao cho driver XML.

Không đồng thời khai báo hai statement trùng namespace và ID bằng cả XML lẫn annotation rồi kỳ vọng MyBatis tự chọn một bản. Trong ví dụ, hai mapper được đặt tên khác nhau để thể hiện hai lựa chọn độc lập.

## 6. Đăng ký và chọn phạm vi sử dụng

Có ba cách chọn phạm vi phổ biến.

### Chọn trên phương thức annotation

Dùng:

```java
@Lang(NamedOrderLanguageDriver.class)
```

Đây là cách rõ ràng khi chỉ một số statement dùng ngôn ngữ mới.

### Chọn trên statement XML

Dùng thuộc tính `lang` với tên lớp đầy đủ hoặc type alias đã đăng ký:

```xml
<typeAliases>
  <typeAlias alias="namedOrders"
             type="com.example.mybatis.NamedOrderLanguageDriver"/>
</typeAliases>
```

Sau đó statement có thể dùng:

```xml
<select id="search" lang="namedOrders" resultMap="orderSummary">
  orders.search
</select>
```

`typeAliases` nằm trong cấu hình MyBatis, không đặt tùy ý bên trong mapper XML. Alias phải tồn tại trước khi mapper tham chiếu được phân tích.

### Đặt driver mặc định trong Configuration

Cấu hình MyBatis hỗ trợ:

```xml
<settings>
  <setting name="defaultScriptingLanguage"
           value="com.example.mybatis.NamedOrderLanguageDriver"/>
</settings>
```

Hoặc có thể cấu hình bằng Java:

```java
configuration.setDefaultScriptingLanguage(
    NamedOrderLanguageDriver.class
);
```

Chỉ chọn một cách cấu hình phù hợp với cách ứng dụng tạo `Configuration`. Với Spring Boot, cấu hình phải được đưa vào đúng `SqlSessionFactory`; việc tạo một đối tượng `Configuration` không được factory sử dụng sẽ không tác động đến mapper thật.

Driver ví dụ chỉ hiểu tên `orders.search`. Nếu đặt nó làm mặc định cho ứng dụng đang có các statement SQL thông thường, các statement đó sẽ bị từ chối. Đây là lý do nên bắt đầu bằng `@Lang` hoặc `lang` ở phạm vi nhỏ, rồi chỉ dùng mặc định khi ngôn ngữ mới thực sự là quy ước của toàn phạm vi cấu hình.

Một lớp driver cần được MyBatis khởi tạo theo cơ chế đăng ký đang dùng. Với cách khai báo tên lớp trực tiếp như ví dụ, lớp công khai và constructor không tham số công khai do Java cung cấp là lựa chọn phù hợp. Không giả định chỉ thêm một Spring bean bất kỳ sẽ làm mọi cấu hình MyBatis tự chọn driver đó.

## 7. Ngữ nghĩa binding phải được giữ nguyên

Một driver chuyển template sang cú pháp chuẩn nên phân biệt rõ:

```text
#{value} → tham số bind JDBC
${value} → thay nội dung trực tiếp vào SQL theo ngữ cảnh xử lý
```

### Giá trị dữ liệu dùng binding

Ví dụ:

```sql
WHERE status = #{status}
```

Driver XML sẽ tạo SQL chứa dấu `?` và `ParameterMapping` phù hợp. Giá trị không được ghép trực tiếp vào văn bản SQL.

### Tên bảng, tên cột và từ khóa không bind như dữ liệu

Không thể dùng dấu `?` thay cho một tên cột trong mọi vị trí rồi kỳ vọng database coi đó là identifier. Nếu DSL hỗ trợ lựa chọn trường sắp xếp, hãy ánh xạ lựa chọn nghiệp vụ sang một danh sách identifier được phép:

```text
CREATED_AT → created_at
TOTAL      → total_amount
```

Sau đó chỉ dùng các chuỗi SQL cố định do lập trình viên kiểm soát. Không để một template engine chèn nguyên văn tham số người dùng thành tên cột, biểu thức hoặc mệnh đề SQL.

### Không biến template engine thành bộ nối chuỗi giá trị

Một engine có thể hỗ trợ biểu thức nội suy rất linh hoạt. Nếu driver render mọi giá trị thành SQL text, dự án mất lợi ích của parameter binding và có thể gặp lỗi escaping, khác biệt định dạng số/ngày hoặc SQL injection.

Driver nên tạo cấu trúc SQL và metadata binding. Giá trị dữ liệu vẫn được chuyển qua cơ chế tham số phù hợp.

## 8. Quan hệ với cache và ngữ cảnh theo request

Một lợi ích của việc tạo `BoundSql` qua `SqlSource` là SQL cuối và mapping có thể xuất hiện trước lúc executor tạo khóa cache theo luồng chuẩn. Tuy nhiên, điều này không có nghĩa mọi driver tùy biến tự nhiên an toàn với cache.

Ví dụ sai:

```text
Driver lấy tenant hiện tại khi createSqlSource được gọi.
Driver nhúng tenant đó vào một SqlSource dùng chung.
Các request sau tái sử dụng SqlSource của tenant đầu tiên.
```

Một ví dụ sai khác là driver dùng trạng thái ngoài luồng để thay đổi giá trị JDBC ở bước binding, trong khi khóa cache đã được tạo từ giá trị đầu vào khác. SQL chạy khi cache miss có thể đúng, nhưng cache hit có thể trả kết quả không đúng ngữ cảnh.

Trong driver ví dụ:

- Tenant là tham số đầu vào tường minh.
- SQL template luôn có điều kiện tenant.
- Giá trị tenant tham gia binding và có thể được cơ chế tạo khóa chuẩn nhìn thấy theo mapping.
- Không lấy tenant từ một field mutable trong driver.

Việc này giúp giữ SQL, tham số và khóa nhất quán. Ứng dụng vẫn phải lấy tenant từ nguồn đã xác thực và áp dụng đúng chính sách quyền truy cập. LanguageDriver không thay thế tầng phân quyền.

Nếu tự tạo `SqlSource` động, cần bảo đảm mỗi lần gọi không làm thay đổi `BoundSql` hoặc danh sách mapping mà request khác đang dùng. Các đối tượng kết quả có trạng thái riêng cho mỗi lần thực thi; cấu trúc đã phân tích dùng chung cần bất biến hoặc được bảo vệ đúng cách.

## 9. Chọn LanguageDriver hay một điểm mở rộng khác?

| Nhu cầu | Điểm mở rộng thường phù hợp |
|---|---|
| Viết một cú pháp template khác để tạo SQL | `LanguageDriver` |
| Dùng SQL động chuẩn với if/foreach/where | `XMLLanguageDriver` sẵn có |
| Dựng SQL bằng phương thức Java | SQL provider hoặc API dựng SQL phù hợp |
| Chuyển enum, JSON hoặc kiểu định danh sang JDBC | `TypeHandler` |
| Đo thời gian một tác vụ Mapper | Interceptor ở `Executor` |
| Quan sát chuẩn bị hoặc thực thi JDBC statement | Interceptor ở `StatementHandler` |
| Thay quy tắc ánh xạ kết quả của một truy vấn | `resultMap` hoặc cấu hình ánh xạ thích hợp |
| Kiểm tra quyền nghiệp vụ | Tầng nghiệp vụ và chính sách truy cập dữ liệu |

Không phải cứ thấy nhiều SQL lặp lại là cần tạo một ngôn ngữ mới. `<sql>`/`<include>`, SQL provider hoặc thiết kế mapper rõ ràng có thể đã đủ. LanguageDriver hợp lý khi dự án muốn thay cách biểu diễn và phân tích kịch bản SQL trên một phạm vi đáng kể.

Nếu chỉ có một phép chuyển đổi rất nhỏ, việc tạo DSL riêng có thể làm người bảo trì khó tìm SQL thật. Cần cân nhắc khả năng đọc, tìm kiếm, review và hỗ trợ IDE bên cạnh số dòng mã giảm được.

## 10. Các lỗi thiết kế thường gặp

### Chỉ triển khai tốt một overload createSqlSource

Driver có thể chạy với `@Select` nhưng thất bại khi được chọn trong XML, hoặc ngược lại. Hai overload nhận hai dạng đầu vào khác nhau. Cần hỗ trợ cả hai theo hợp đồng đã công bố hoặc từ chối rõ ràng dạng không hỗ trợ.

Driver ví dụ đưa cả đường text XML và chuỗi annotation về một cách xử lý; XML có thẻ con bị từ chối để tránh hiểu lầm rằng mọi SQL động XML đều dùng được trong DSL này.

### Dùng template ngoài như một nguồn có thể sửa tùy ý

Nếu SQL template nằm ngoài mã nguồn, phải xác định lúc nào đọc template, phiên bản nào gắn với `SqlSource` và cách đồng bộ giữa các instance ứng dụng. Thay file trên đĩa không tự làm mọi `MappedStatement` đã xây dựng được biên dịch lại.

Hot reload template còn liên quan đến cache, khả năng tương thích tham số và cách hoàn tác khi template sai. Không bổ sung cơ chế nạp lại ngầm trong một driver dùng production mà không có hợp đồng vận hành.

### Lưu tham số hiện tại vào field

Driver thường được tái sử dụng qua nhiều statement hoặc lời gọi tùy cấu hình. Field như `currentTenant`, `currentParameters` hoặc bộ đệm chuỗi mutable dùng chung có thể gây lẫn dữ liệu giữa các luồng.

Giữ cấu hình bất biến và dùng dữ liệu riêng cho mỗi lần tạo `BoundSql` hoặc mỗi `ParameterHandler`.

### Tự tạo mapping nhưng bỏ additional parameters

Nếu driver tạo SQL động và sinh các giá trị tạm phục vụ vòng lặp hoặc biểu thức, các mapping phải resolve được chúng. Dùng lại driver XML khi có thể giúp tránh việc tái triển khai các quy tắc nội bộ này.

### Tùy biến ngôn ngữ nhưng âm thầm đổi kết quả

Driver không nên khiến người gọi phải đoán các cột hoặc DTO sẽ thay đổi theo một trạng thái ngoài luồng. Kịch bản cần có hợp đồng rõ ràng về cột được chọn và kiểu kết quả; `resultMap` hoặc annotation mapping phải phù hợp với SQL được sinh.

## 11. Kiểm chứng một LanguageDriver

Nên kiểm chứng ở ba tầng, với độ sâu phù hợp phạm vi ngôn ngữ.

### 11.1. Tầng phân tích kịch bản

- Tên template hợp lệ và không hợp lệ.
- Chuỗi rỗng, null và khoảng trắng.
- Đường vào chuỗi và đường vào `XNode`.
- Thẻ hoặc cấu trúc không hỗ trợ được từ chối đúng cách.
- Tham số kiểu được truyền tiếp đúng cho driver được ủy quyền.

Với driver ví dụ, `orders.search` phải được nhận, tên không có trong catalog phải bị từ chối, còn XML chứa `<if>` trực tiếp trong nội dung DSL phải bị từ chối.

### 11.2. Tầng BoundSql

Lấy `SqlSource` rồi gọi `getBoundSql(...)` với các bộ tham số khác nhau. Kiểm tra:

- `minTotal` null tạo SQL không có điều kiện tổng tiền.
- `minTotal` có giá trị tạo mapping cho điều kiện đó.
- Thứ tự mapping là tenant, status, rồi minTotal khi có.
- Không có giá trị dữ liệu người dùng bị nối nguyên văn vào SQL.
- Không có trạng thái của lần gọi trước làm thay đổi lần gọi sau.

Không cần so sánh mọi khoảng trắng nếu chúng không có ý nghĩa với hợp đồng. Tập trung vào cấu trúc SQL và mapping cần thiết.

### 11.3. Tầng tích hợp MyBatis và database

Kiểm tra mapper thật qua `SqlSession` hoặc tầng Spring tích hợp:

- Kết quả được ánh xạ đúng kiểu và đúng cột.
- Giá trị null cùng JDBC type được xử lý đúng.
- Các tham số có ký tự đặc biệt vẫn được bind đúng.
- Hai tenant hoặc hai bộ lọc không nhận nhầm dữ liệu khi cache hoạt động.
- Nhiều lời gọi đồng thời không dùng lẫn giá trị.
- Driver thực sự được chọn trong `SqlSessionFactory` mà ứng dụng sử dụng.

Kiểm chứng một ngôn ngữ không nên chỉ dừng ở việc chuỗi SQL cuối “trông đúng”. Binding, cache và ánh xạ kết quả đều là một phần của hành vi hoàn chỉnh.

## 12. Nguyên tắc áp dụng

`LanguageDriver` hữu ích khi cần thay cách mô tả hoặc biên dịch kịch bản SQL. Hợp đồng cốt lõi của nó là tạo `SqlSource` đúng và tạo bộ bind tham số phù hợp; SQL vẫn phải hợp lệ với database, còn `resultMap` và `TypeHandler` vẫn giữ vai trò riêng.

Bắt đầu từ một ngôn ngữ có phạm vi rõ ràng, ưu tiên dùng lại cơ chế SQL động và binding chuẩn khi có thể. Dữ liệu theo request cần đi qua tham số của lần gọi, còn cấu trúc dùng chung cần tránh trạng thái mutable. Một driver tốt làm cách tạo SQL dễ kiểm soát hơn và vẫn giữ được tính nhất quán giữa SQL, mapping, giá trị và cache.