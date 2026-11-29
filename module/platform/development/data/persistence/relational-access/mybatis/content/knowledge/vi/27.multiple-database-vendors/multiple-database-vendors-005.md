# Quy tắc trích dẫn tên bảng hoặc cột theo hệ quản trị

Tên bảng, cột, schema và alias là identifier của SQL. Khi tên trùng từ khóa, có ký tự đặc biệt hoặc được tạo với quy tắc hoa thường đặc biệt, SQL cần dùng dấu trích dẫn identifier đúng với hệ quản trị.

Trong MyBatis, điều này vẫn là trách nhiệm của SQL được khai báo trong mapper. `#{...}` bind giá trị dữ liệu, không thay thế tên bảng/cột. Một cách quote đúng cho PostgreSQL có thể mang ý nghĩa khác trong MySQL hoặc phụ thuộc thiết lập phiên làm việc ở SQL Server.

## 1. Identifier khác giá trị chuỗi

So sánh:

```sql
SELECT name
FROM product
WHERE status = 'PAID';
```

Ở đây:

- `name`, `product`, `status` là identifier.
- `'PAID'` là literal chuỗi.

Trong mapper, giá trị động nên được bind:

```sql
SELECT name
FROM product
WHERE status = #{status};
```

Dấu nháy đơn không phải cách quote tên cột thông thường:

```sql
SELECT 'name'
FROM product;
```

Truy vấn này trả một giá trị chuỗi `name` cho các hàng, không đọc cột `name`. Nó có thể chạy mà không báo lỗi, nên kiểm thử chỉ xác nhận SQL không lỗi sẽ bỏ sót vấn đề.

## 2. Bảng quy tắc thông dụng

| Hệ quản trị | Dấu quote identifier thường dùng | Điểm cần chú ý |
|---|---|---|
| PostgreSQL | Dấu nháy kép: `"name"` | Tên không quote được chuẩn hóa về chữ thường; tên quote giữ cách viết |
| MySQL | Backtick | Dấu nháy kép mang nghĩa identifier khi bật chế độ `ANSI_QUOTES`; không mặc định giống PostgreSQL |
| SQL Server | Ngoặc vuông hoặc nháy kép | Nháy kép phụ thuộc `QUOTED_IDENTIFIER`; tính phân biệt hoa thường còn liên quan collation |
| Oracle | Dấu nháy kép: `"name"` | Tên không quote được chuẩn hóa theo quy tắc chữ hoa; tên quote cần được tham chiếu đúng |

Các hệ quản trị còn có khác biệt theo cấu hình, phiên bản, loại đối tượng và driver. Quy tắc cần được xác minh theo môi trường mà ứng dụng hỗ trợ, đặc biệt khi dự án tạo schema ở một môi trường rồi triển khai sang môi trường khác.

## 3. PostgreSQL: tên không quote và tên quote có thể khác nhau

Ví dụ tạo bảng không quote:

```sql
CREATE TABLE Product (
    Id BIGINT PRIMARY KEY,
    DisplayName VARCHAR(120)
);
```

Trong PostgreSQL, các tên không quote được chuẩn hóa về chữ thường. Các tham chiếu không quote phù hợp vẫn tìm tới đối tượng theo quy tắc đó.

Nếu tạo bảng bằng quote:

```sql
CREATE TABLE "Product" (
    "Id" BIGINT PRIMARY KEY,
    "DisplayName" VARCHAR(120)
);
```

thì cách viết đã quote là một phần định danh. Truy vấn cần tương ứng:

```sql
SELECT "Id", "DisplayName"
FROM "Product";
```

`FROM product` và `FROM "Product"` không mặc định cùng trỏ tới một bảng. Thêm dấu quote vào SQL có thể đổi đối tượng được tham chiếu, không chỉ làm câu SQL “chặt chẽ hơn”.

Với dự án mới, một quy ước như `product`, `display_name` không quote thường dễ dùng hơn việc tạo tên pha hoa-thường phải quote ở mọi nơi.

## 4. MySQL: dùng backtick và kiểm tra SQL mode

Cú pháp thông dụng:

```sql
SELECT `Id`, `User`
FROM `Order`;
```

Backtick dùng cho identifier. Dấu nháy đơn vẫn dành cho literal giá trị.

Khi không bật `ANSI_QUOTES`, dấu nháy kép có thể mang nghĩa chuỗi trong các vị trí cho phép chuỗi. Vì vậy, một biểu thức như:

```sql
SELECT "Id"
FROM `Order`;
```

có thể trả literal `Id`, thay vì đọc cột như người quen PostgreSQL kỳ vọng.

Nếu dự án bật `ANSI_QUOTES`, nháy kép được xử lý theo quy tắc identifier tương ứng. Không thay đổi SQL mode mà không xét những câu SQL khác đang dùng nháy kép để biểu đạt chuỗi. Bind giá trị bằng `#{...}` giúp tránh phụ thuộc không cần thiết vào cách viết literal.

Tính phân biệt hoa thường của tên bảng MySQL còn chịu ảnh hưởng môi trường và cấu hình như `lower_case_table_names`. Không lấy việc một tên khác hoa thường vẫn chạy trên máy phát triển làm bảo đảm nó sẽ chạy giống trên mọi máy chủ.

## 5. SQL Server: ngoặc vuông và QUOTED_IDENTIFIER

Dạng ngoặc vuông:

```sql
SELECT [Id], [User]
FROM [Order];
```

Dạng nháy kép có thể dùng khi thiết lập `QUOTED_IDENTIFIER` phù hợp:

```sql
SELECT "Id", "User"
FROM "Order";
```

Ngoặc vuông là lựa chọn phổ biến cho SQL Server và không phụ thuộc vào việc dùng nháy kép theo cùng cách đó.

Tuy nhiên, quote không tự làm mọi tên trở nên phân biệt hoa thường như mô hình của PostgreSQL. Collation và quy tắc của hệ quản trị vẫn ảnh hưởng việc so sánh identifier.

Không suy ra rằng `[Customer]` và `[customer]` luôn là hai bảng khác nhau chỉ vì dấu quote đã giữ cách viết trong văn bản SQL.

## 6. Oracle: tên không quote thường dùng quy tắc chữ hoa

Ví dụ tạo không quote:

```sql
CREATE TABLE product (
    id NUMBER PRIMARY KEY,
    display_name VARCHAR2(120)
);
```

Oracle áp dụng quy tắc chuẩn hóa tên không quote. Tham chiếu không quote tương ứng vẫn hoạt động theo quy tắc này.

Nếu cố ý tạo tên quote chữ thường hoặc pha hoa-thường:

```sql
CREATE TABLE "Product" (
    "Id" NUMBER PRIMARY KEY,
    "DisplayName" VARCHAR2(120)
);
```

thì truy vấn phải dùng tên quote đúng:

```sql
SELECT "Id", "DisplayName"
FROM "Product";
```

Một SQL quote tên chữ thường không tự tương đương với DDL không quote trước đó. Khi chuyển một schema sang Oracle, cần kiểm tra cách migration thực sự tạo đối tượng, không chỉ chuyển dấu quote trong mapper.

## 7. Quote từng thành phần của tên đầy đủ

Tên có schema gồm nhiều identifier:

```sql
-- PostgreSQL
SELECT o."Id"
FROM public."Order" o;
```

```sql
-- MySQL
SELECT o.`Id`
FROM app_data.`Order` o;
```

```sql
-- SQL Server
SELECT o.[Id]
FROM [sales].[Order] o;
```

`"public.Order"` là một identifier có dấu chấm bên trong, không mặc định là schema `public` cộng bảng `Order`. Tương tự, `[sales.Order]` khác với `[sales].[Order]`.

Nếu cần dựng tên đầy đủ từ cấu hình, hãy quản lý các thành phần schema/table riêng theo hợp đồng đã kiểm soát. Không parse một chuỗi SQL tùy ý chỉ bằng cách tách dấu chấm rồi cho rằng nó luôn là cấu trúc identifier đơn giản.

## 8. Ví dụ MyBatis cho schema cũ có tên cần quote

Giả sử ứng dụng phải truy cập bảng cũ có tên `Order`, với các cột `Id` và `User`. Schema đã được tạo tương ứng trên từng hệ quản trị; đây không phải khuyến nghị đặt tên mới như vậy.

Model:

```java
package example.legacy;

public class LegacyOrderRow {
    private long id;
    private String ownerName;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getOwnerName() {
        return ownerName;
    }

    public void setOwnerName(String ownerName) {
        this.ownerName = ownerName;
    }
}
```

Mapper:

```java
package example.legacy;

import org.apache.ibatis.annotations.Param;

public interface LegacyOrderMapper {
    LegacyOrderRow findById(@Param("id") long id);
}
```

Mapper XML có các biến thể `databaseId`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.legacy.LegacyOrderMapper">
    <resultMap id="legacyOrderRow" type="example.legacy.LegacyOrderRow">
        <id property="id" column="order_id"/>
        <result property="ownerName" column="owner_name"/>
    </resultMap>

    <select id="findById"
            databaseId="postgresql"
            resultMap="legacyOrderRow">
        SELECT o."Id" AS order_id,
               o."User" AS owner_name
        FROM "Order" o
        WHERE o."Id" = #{id}
    </select>

    <select id="findById"
            databaseId="mysql"
            resultMap="legacyOrderRow">
        SELECT o.`Id` AS order_id,
               o.`User` AS owner_name
        FROM `Order` o
        WHERE o.`Id` = #{id}
    </select>

    <select id="findById"
            databaseId="sqlserver"
            resultMap="legacyOrderRow">
        SELECT o.[Id] AS order_id,
               o.[User] AS owner_name
        FROM [Order] o
        WHERE o.[Id] = #{id}
    </select>

    <select id="findById"
            databaseId="oracle"
            resultMap="legacyOrderRow">
        SELECT o."Id" AS "order_id",
               o."User" AS "owner_name"
        FROM "Order" o
        WHERE o."Id" = #{id}
    </select>
</mapper>
```

Ví dụ yêu cầu provider ánh xạ database ID thành đúng `postgresql`, `mysql`, `sqlserver`, `oracle`. Không có fallback chung vì cách tham chiếu identifier cũ ở đây được khai báo theo từng vendor.

Cùng một phương thức Java nhận ID và trả `LegacyOrderRow`; sự khác biệt dấu quote nằm ở SQL. Result map dùng các alias ổn định để không phụ thuộc trực tiếp vào tên cột cũ.

## 9. Alias cũng là identifier

Alias cột ảnh hưởng label mà JDBC trả về và label MyBatis sử dụng khi ánh xạ.

Ví dụ:

```sql
SELECT display_name AS owner_name
FROM customer;
```

Với result map:

```xml
<result property="ownerName" column="owner_name"/>
```

Quy ước alias đơn giản giúp mapping rõ ràng. Nếu cố ý dùng alias có quote và hoa-thường đặc biệt, cần kiểm tra label thực tế của driver.

MyBatis có những bước đối chiếu tên không phân biệt hoa thường trong ánh xạ bean thông thường, nên không nên kết luận mọi alias bị chuẩn hóa đều làm bean mapping lỗi. Nhưng với kết quả map, code tự đọc label hoặc xử lý phụ thuộc chính xác tên khóa, khác biệt label có thể thấy trực tiếp.

`mapUnderscoreToCamelCase` chỉ liên quan ánh xạ tên kết quả sang thuộc tính trong những trường hợp phù hợp. Nó không đổi tên bảng trong database, không sửa dấu quote và không làm một bảng `"Product"` trở thành `product`.

## 10. #{...} không dùng cho tên bảng/cột

Ví dụ không thể dùng như mong muốn:

```xml
<select id="findDynamic" resultType="map">
    SELECT #{columnName}
    FROM #{tableName}
</select>
```

Placeholder JDBC biểu đạt giá trị. Nó không trở thành một identifier được parser SQL chấp nhận như tên bảng hoặc tên cột động.

Đổi sang `${tableName}` chỉ thực hiện thay thế văn bản. Nếu lấy trực tiếp tên từ request, ứng dụng đã mở một đường ghép SQL ngoài ý muốn.

Nếu tên động thật sự cần thiết, nên ánh xạ một lựa chọn nghiệp vụ vào tập tên đã kiểm soát. Ví dụ khóa `daily` chọn đúng một bảng báo cáo cho phép, không nhận một chuỗi SQL tùy ý làm tên bảng.

Dấu quote không thay thế kiểm tra quyền truy cập hoặc danh sách cho phép. Một identifier được quote đúng cú pháp vẫn có thể là một bảng mà người gọi không được phép đọc.

## 11. Với sort động, ưu tiên nhánh SQL đã biết

Không đưa trực tiếp chuỗi sort của client vào:

```sql
ORDER BY ${sortExpression}
```

Có thể dùng lựa chọn có giới hạn:

```xml
ORDER BY
<choose>
    <when test="sortKey == 'ID'">
        id
    </when>
    <when test="sortKey == 'CREATED_AT'">
        created_at
    </when>
    <otherwise>
        id
    </otherwise>
</choose>
<choose>
    <when test="descending">
        DESC
    </when>
    <otherwise>
        ASC
    </otherwise>
</choose>
```

Đây là đoạn SQL động cho bảng có các cột thông thường tương ứng. Các tham số cần được mapper nhận đúng tên; tầng nhận request nên xử lý lựa chọn không hợp lệ theo hợp đồng API.

Nếu tên cột cần quote theo vendor, các nhánh phải dùng tên tĩnh đúng phương ngữ hoặc được tổ chức trong statement theo `databaseId`. Không dùng giá trị dữ liệu để thay cho keyword `ASC`/`DESC` bằng `#{...}`.

## 12. Escape ký tự kết thúc identifier

Một identifier có chứa chính ký tự quote cần được escape theo hệ quản trị. Ví dụ minh họa:

```sql
-- PostgreSQL/Oracle: tên cột có ký tự nháy kép a"b.
SELECT "a""b" FROM example_table;

-- MySQL: tên cột có ký tự backtick a`b.
SELECT `a``b` FROM example_table;

-- SQL Server: tên cột có ký tự đóng ngoặc vuông a]b.
SELECT [a]]b] FROM example_table;
```

Điều này giải thích vì sao một hàm chung kiểu “thêm dấu quote vào hai đầu chuỗi” chưa đủ để xử lý mọi identifier. Cũng không được dùng quy tắc escape literal chuỗi để thay thế quy tắc escape identifier.

Trong dự án mới, tránh tạo tên có ký tự như vậy nếu không có lý do đặc biệt. Với schema cũ bắt buộc hỗ trợ, hãy giữ tên ở cấu hình/metadata được kiểm soát và có kiểm thử riêng.

## 13. JDBC metadata hỗ trợ chẩn đoán

Có thể xem thông tin do driver cung cấp:

```java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData metadata = connection.getMetaData();

    String productName = metadata.getDatabaseProductName();
    String quoteString = metadata.getIdentifierQuoteString();

    boolean lowerCase = metadata.storesLowerCaseIdentifiers();
    boolean upperCase = metadata.storesUpperCaseIdentifiers();

    System.out.println(productName);
    System.out.println("Identifier quote: [" + quoteString + "]");
    System.out.println("Stores lower case: " + lowerCase);
    System.out.println("Stores upper case: " + upperCase);
}
```

Các kiểu JDBC thuộc `java.sql`; datasource cần được cấu hình trước. Theo hợp đồng JDBC, một quote string chỉ chứa khoảng trắng có thể biểu đạt không hỗ trợ quote identifier theo cách đó, nên không mặc định mọi chuỗi trả về đều là delimiter dùng được.

Metadata có ích nhưng không phải một bộ chuyển phương ngữ SQL hoàn chỉnh. Nó không tự kiểm tra whitelist, không tách tên schema/table cho ứng dụng và không làm mọi khác biệt về SQL mode/collation biến mất.

Nếu tự xây lớp dựng SQL theo metadata, cần xác định rõ những database, driver và kiểu identifier được hỗ trợ, cùng cách escape từng thành phần. Không biến một tiện ích quote nhỏ thành cơ chế nhận SQL tự do.

## 14. DDL và mapper phải cùng hợp đồng tên

Khi migration tạo một tên quote, mọi truy vấn liên quan phải biết chính xác tên đó. Khi đổi cách đặt tên, cần xem cả:

- Mapper XML và SQL trong annotation.
- Script migration và dữ liệu khởi tạo.
- SQL của tác vụ nền hoặc công cụ báo cáo.
- Trigger, view và stored procedure liên quan.
- Công cụ tạo schema hoặc sinh code.

Một lỗi phổ biến là migration tạo bảng không quote nhưng mapper quote lại tên pha hoa-thường. Một lỗi khác là migration trên máy phát triển dùng cấu hình MySQL khác máy triển khai, khiến khác biệt tên bảng chỉ lộ ra sau khi đóng gói.

Đổi tên hay đổi cách quote có thể là thay đổi schema thật. Không xem việc thêm/bỏ quote là refactor văn bản luôn giữ nguyên hành vi.

## 15. Quy ước tên giúp giảm khác biệt vendor

Với schema mới, có thể chọn một quy ước đơn giản:

- Tên chữ cái Latin thường và dấu gạch dưới.
- Không chứa khoảng trắng hoặc ký tự quote.
- Tránh những từ khóa dễ xung đột của các vendor được hỗ trợ.
- Độ dài tên nằm trong giới hạn của các phiên bản mục tiêu.
- Alias cột nhất quán với result mapping.

Dùng `order_header`, `owner_name`, `created_at` thường dễ phối hợp hơn những tên như `Order`, `User` hoặc tên có khoảng trắng. Tuy nhiên, không có quy ước hình thức nào tự chứng minh một từ không là keyword ở mọi phiên bản; việc bổ sung tên trong migration vẫn cần kiểm tra với phạm vi database dự án hỗ trợ.

Tên không quote có thể được lưu khác hoa-thường giữa PostgreSQL và Oracle, nhưng SQL không quote có thể vẫn tham chiếu đúng theo quy tắc của từng bên. Code introspection đọc raw metadata cần biết điều này, không so sánh chuỗi theo giả định một kiểu chữ duy nhất.

## 16. Kiểm thử trên các môi trường thực sự được hỗ trợ

Một ma trận nên bao gồm:

| Trường hợp | Điều cần xác minh |
|---|---|
| Tên không quote | DDL và DML tham chiếu nhất quán |
| Tên quote pha hoa-thường | Đúng bảng/cột được truy cập |
| Tên trùng keyword của vendor | Câu SQL quote đúng và trả dữ liệu thật |
| Alias | Result map và các khóa map nhận đúng label mong muốn |
| Schema/table đầy đủ | Quote riêng từng thành phần |
| MySQL SQL mode | Nháy kép/backtick có ý nghĩa đúng với cấu hình triển khai |
| SQL Server QUOTED_IDENTIFIER/collation | Không dựa nhầm vào quy tắc của hệ khác |
| Identifier động được cho phép | Chỉ chọn trong tập hợp hợp lệ và đúng quyền |
| Chuỗi đầu vào không hợp lệ | Không trở thành đoạn SQL tự do |

Hãy kiểm tra giá trị thật, không chỉ việc query chạy không lỗi. Ví dụ khi cần đọc ID 10, assertion phải nhận số 10, không phải literal `Id` do quote sai.

Một database in-memory ở chế độ tương thích không thay thế đầy đủ việc kiểm tra tên, SQL mode, collation và JDBC metadata của database mục tiêu. Các ca kiểm tra nhỏ với schema giống migration triển khai thường phát hiện được sai lệch này sớm.

## 17. Chẩn đoán lỗi tên bảng/cột

Khi gặp lỗi không tìm thấy đối tượng hoặc cột, kiểm tra theo thứ tự:

1. Datasource/database/schema đang truy cập có đúng không?
2. Migration đã tạo đối tượng chưa?
3. Tên thực tế trong metadata là gì, có được tạo bằng quote không?
4. SQL runtime dùng dấu quote và hoa-thường nào?
5. Có quote nhầm cả `schema.table` thành một identifier không?
6. Alias được JDBC trả về có đúng với mapping/code đọc kết quả không?
7. Database ID đã chọn đúng biến thể statement chưa?

Không chỉ thêm quote vào mọi tên khi chưa biết tên đối tượng thực tế. Việc đó có thể đổi một tham chiếu đúng theo quy tắc chuẩn hóa thành một tham chiếu tới tên khác không tồn tại.

## 18. Nguyên tắc áp dụng

Dùng dấu quote identifier đúng phương ngữ và phù hợp với cách schema đã được tạo. Giữ literal/giá trị ở cơ chế bind `#{...}`, còn tên bảng/cột động phải được chọn từ cấu trúc đã kiểm soát.

Trong MyBatis đa hệ quản trị, alias ổn định và statement theo `databaseId` giúp cô lập khác biệt cần thiết. Kết hợp quy ước đặt tên, migration nhất quán và kiểm thử dữ liệu thật sẽ giảm lỗi do quote hoặc hoa-thường mà không phải dựa vào suy đoán từ môi trường phát triển.