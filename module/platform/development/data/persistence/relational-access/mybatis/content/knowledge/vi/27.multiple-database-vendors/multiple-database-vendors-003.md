# Dùng _databaseId trong SQL động

`_databaseId` là một biến ngữ cảnh mà MyBatis cung cấp cho SQL động khi cấu hình đã xác định được database ID. Nó cho phép một mapped statement chọn các đoạn SQL khác nhau theo hệ quản trị, chẳng hạn `LIMIT` cho một dialect và `FETCH` cho dialect khác.

Biến này không tự phát hiện cơ sở dữ liệu ở mỗi lời gọi mapper. Giá trị thông thường được thiết lập cho `Configuration` của `SqlSessionFactory` khi factory được tạo, thông qua `DatabaseIdProvider`. Muốn dùng đúng, cần hiểu cả bước nhận diện hệ quản trị và bước đánh giá SQL động.

## 1. Nguồn giá trị của _databaseId

```mermaid
flowchart LR
    DS[DataSource] --> Meta[DatabaseMetaData]
    Meta --> P[DatabaseIdProvider]
    P --> ID[Configuration.databaseId]
    ID --> D[Ngữ cảnh SQL động: _databaseId]
    D --> C[if hoặc choose chọn nhánh SQL]
```

Một provider thông dụng là `VendorDatabaseIdProvider`. Nó dùng tên sản phẩm cơ sở dữ liệu từ JDBC metadata rồi có thể ánh xạ tên đó sang một ID ngắn do ứng dụng chọn.

Ví dụ:

```text
PostgreSQL            -> postgres
MySQL                 -> mysql
Oracle                -> oracle
Microsoft SQL Server  -> sqlserver
```

Các chuỗi bên phải là quy ước của ứng dụng, không phải bộ ID bắt buộc của MyBatis. Nếu provider trả `postgres`, điều kiện `_databaseId == 'postgresql'` sẽ không khớp chỉ vì người viết nghĩ đó là cùng một tên vendor.

## 2. Cấu hình DatabaseIdProvider trong Spring Boot

Với starter áp dụng provider bean vào factory tự cấu hình, có thể khai báo:

```java
@org.springframework.context.annotation.Configuration
public class DatabaseVendorConfig {

    @org.springframework.context.annotation.Bean
    public org.apache.ibatis.mapping.DatabaseIdProvider databaseIdProvider() {
        var provider = new org.apache.ibatis.mapping.VendorDatabaseIdProvider();
        var mappings = new java.util.Properties();
        mappings.setProperty("PostgreSQL", "postgres");
        mappings.setProperty("MySQL", "mysql");
        mappings.setProperty("Oracle", "oracle");
        mappings.setProperty("Microsoft SQL Server", "sqlserver");
        provider.setProperties(mappings);
        return provider;
    }
}
```

Tên vendor thực tế đến từ driver. Cần đối chiếu trên datasource mục tiêu, không chỉ nhìn tên driver hoặc URL JDBC.

Khi có bảng ánh xạ, vendor không khớp có thể dẫn đến ID null. Nếu không cung cấp bảng ánh xạ, provider có thể trả tên sản phẩm DB thay vì các ID ngắn ở ví dụ. Vì vậy, không dùng lẫn hai chế độ mà vẫn giữ nguyên điều kiện SQL.

Tránh các khóa mapping chồng nhau quá tổng quát. Một quy tắc kiểu tên vendor ngắn và một quy tắc cụ thể cùng khớp có thể làm cấu hình khó dự đoán theo cách provider duyệt properties.

Provider có thể cần mở connection để lấy metadata trong quá trình tạo factory. Nếu datasource chưa truy cập được, lỗi có thể xuất hiện ngay ở bước khởi tạo hạ tầng.

## 3. Cấu hình bằng MyBatis XML

Khi sử dụng MyBatis config XML phù hợp, có thể khai báo:

```xml
<databaseIdProvider type="DB_VENDOR">
    <property name="PostgreSQL" value="postgres"/>
    <property name="MySQL" value="mysql"/>
    <property name="Oracle" value="oracle"/>
    <property name="Microsoft SQL Server" value="sqlserver"/>
</databaseIdProvider>
```

Đây là phần nằm trong cấu trúc `<configuration>` theo thứ tự phần tử mà MyBatis config yêu cầu, không phải phần đặt bên trong `<mapper>`.

Ứng dụng Spring Boot dùng `config-location` và ứng dụng tự tạo factory cần có một nguồn cấu hình rõ ràng. Nếu tự tạo `SqlSessionFactoryBean`, phải áp dụng provider cho factory đó, chẳng hạn qua `setDatabaseIdProvider(...)`; không mặc định mọi bean factory tự viết đều nhận provider bean tự động.

Không đặt một biến `databaseId` tùy ý vào `configuration-properties` rồi kỳ vọng nó thay thế cơ chế này. Biến `_databaseId` của SQL động xuất phát từ database ID trong `Configuration`.

## 4. Dùng choose để chọn một nhánh dialect

Ví dụ một phương thức lấy sản phẩm mới nhất:

```java
public interface ProductMapper {
    List<ProductRow> findRecent(
        @org.apache.ibatis.annotations.Param("limit") int limit
    );
}
```

XML:

```xml
<mapper namespace="com.example.catalog.ProductMapper">
    <select id="findRecent"
            resultType="com.example.catalog.ProductRow">
        SELECT id, name, created_at
        FROM product
        ORDER BY created_at DESC, id DESC
        <choose>
            <when test="_databaseId == 'postgres' or _databaseId == 'mysql'">
                LIMIT #{limit}
            </when>
            <when test="_databaseId == 'oracle'">
                FETCH FIRST #{limit} ROWS ONLY
            </when>
            <when test="_databaseId == 'sqlserver'">
                OFFSET 0 ROWS FETCH NEXT #{limit} ROWS ONLY
            </when>
        </choose>
    </select>
</mapper>
```

Ví dụ giả định các phiên bản DB/driver được dự án hỗ trợ có cú pháp tương ứng và cho phép bind giới hạn như trên. Database ID xác định vendor, không xác nhận mọi tính năng của mọi phiên bản vendor đó.

`ProductRow` cần ánh xạ được các cột trả về; có thể dùng result map tường minh hoặc cấu hình auto-mapping đã kiểm chứng. Service vẫn phải kiểm tra `limit` dương và có mức tối đa hợp lý.

`<choose>` phù hợp hơn nhiều `<if>` độc lập khi chỉ được chọn đúng một phần kết thúc truy vấn.

## 5. Không để vendor chưa hỗ trợ làm mất giới hạn một cách im lặng

Ví dụ trên không có `<otherwise>`. Nếu `_databaseId` null hoặc một ID chưa được xử lý, phần phân trang có thể không xuất hiện, khiến SQL trả toàn bộ kết quả.

Vì vậy, với cách tổ chức này cần kiểm tra ID được hỗ trợ lúc khởi tạo, ví dụ cho ứng dụng chỉ có một factory:

```java
@org.springframework.stereotype.Component
public class SupportedDatabaseValidation {
    private static final java.util.Set<String> SUPPORTED = java.util.Set.of(
        "postgres", "mysql", "oracle", "sqlserver"
    );

    public SupportedDatabaseValidation(
            org.apache.ibatis.session.SqlSessionFactory factory) {
        String id = factory.getConfiguration().getDatabaseId();
        if (id == null || !SUPPORTED.contains(id)) {
            throw new IllegalStateException(
                "Database ID chưa được cấu hình hoặc chưa được hỗ trợ: " + id
            );
        }
    }
}
```

Nếu có nhiều factory, kiểm tra từng factory bằng bean reference/qualifier phù hợp. Danh sách hỗ trợ cũng phải phản ánh các nhánh và tính năng mà ứng dụng thực sự kiểm chứng.

Một `<otherwise>` chỉ nên là fallback có ngữ nghĩa đã được chấp nhận. Không mặc định một cú pháp “gần chuẩn” sẽ chạy trên mọi DB chưa biết. Đặc biệt, bỏ hẳn giới hạn hoặc điều kiện nghiệp vụ trong fallback có thể làm thay đổi hợp đồng truy vấn.

## 6. Dùng if cho khác biệt nhỏ có thể kết hợp

Với một đoạn SQL thật sự có tính bổ sung độc lập, có thể dùng `<if>`:

```xml
<select id="findById" resultType="com.example.catalog.ProductRow">
    SELECT id, name
    FROM product
    WHERE id = #{id}
    <if test="_databaseId == 'postgres'">
        FOR UPDATE
    </if>
</select>
```

Đoạn trên chỉ minh họa cách đánh giá điều kiện, không phải một mapper khóa đa DB hoàn chỉnh. Nếu hợp đồng phương thức yêu cầu khóa trên mọi DB, việc chỉ thêm khóa cho PostgreSQL còn các DB khác đọc thường là sai thiết kế.

Với khác biệt ảnh hưởng tính đúng đắn, cần có nhánh tương đương cho mỗi DB hỗ trợ hoặc tách phương thức theo hợp đồng. Cú pháp SQL hợp lệ chưa đủ nếu các nhánh cung cấp semantics khác nhau.

Các locking read còn cần transaction còn sống và cấu hình cache phù hợp để SQL thực sự xuống DB. `_databaseId` không tự cung cấp những điều kiện đó.

## 7. Cú pháp điều kiện là OGNL, không phải Java trực tiếp

Trong XML động:

```xml
<when test="_databaseId == 'postgres'">
    ...
</when>
```

`test` là biểu thức do MyBatis xử lý theo cơ chế SQL động. Tên `_databaseId` được lấy từ ngữ cảnh đã cung cấp.

Một số nguyên tắc dễ đọc:

- Dùng các ID ngắn và nhất quán.
- Viết rõ điều kiện kết hợp, như `or` hoặc `and` khi cần.
- Xử lý null hoặc từ chối cấu hình chưa hỗ trợ trước khi dùng.
- Không dùng tên vendor có nhiều biến thể tùy ý trong từng mapper.

Đừng khai báo tham số mapper hoặc biến nghiệp vụ tên `_databaseId` để tự điều khiển nhánh theo request. Đây là tên ngữ cảnh dành cho cơ chế nhận diện DB; điều kiện nghiệp vụ nên dùng một tên khác và một hợp đồng riêng.

## 8. _databaseId khác thuộc tính databaseId trên statement

Hai cách sau phục vụ các mức tách SQL khác nhau.

Một statement chung có nhánh động:

```xml
<select id="findRecent" resultType="com.example.catalog.ProductRow">
    SELECT id, name FROM product
    ORDER BY id
    <choose>
        <when test="_databaseId == 'postgres'">LIMIT #{limit}</when>
        <when test="_databaseId == 'oracle'">
            FETCH FIRST #{limit} ROWS ONLY
        </when>
    </choose>
</select>
```

Hoặc hai định nghĩa theo vendor:

```xml
<select id="findRecent"
        databaseId="postgres"
        resultType="com.example.catalog.ProductRow">
    SELECT id, name FROM product ORDER BY id LIMIT #{limit}
</select>

<select id="findRecent"
        databaseId="oracle"
        resultType="com.example.catalog.ProductRow">
    SELECT id, name FROM product ORDER BY id
    FETCH FIRST #{limit} ROWS ONLY
</select>
```

| Cơ chế | Thời điểm/vai trò chính |
|---|---|
| `databaseId` trên mapped statement | Chọn định nghĩa phù hợp khi MyBatis nạp cấu hình |
| `_databaseId` trong SQL động | Chọn đoạn SQL khi tạo BoundSql cho statement đã nạp |

Dù SQL động được đánh giá theo từng lần gọi, giá trị database ID của factory thông thường vẫn cố định. Không hiểu bảng này thành MyBatis tự mở connection để nhận diện lại vendor ở mỗi request.

Nếu có cả statement chung và statement đặc thù cùng ID, quy tắc lựa chọn khi nạp có thể làm định nghĩa đặc thù được dùng thay cho bản chung. Nhánh `_databaseId` trong một bản chung không được chọn sẽ không có tác dụng ở factory đó.

## 9. Chọn mức tách SQL theo độ khác biệt

| Tình huống | Cách tổ chức cần xem xét |
|---|---|
| Một đoạn nhỏ như suffix phân trang | `_databaseId` trong `<choose>` có thể gọn |
| Cấu trúc truy vấn khác biệt lớn | Các statement có `databaseId` riêng thường dễ đọc hơn |
| Một tính năng chỉ có ở một vendor | Hợp đồng hỗ trợ rõ ràng, không giả vờ có fallback tương đương |
| Nhiều mapper lặp cùng đoạn dialect | Fragment SQL hoặc tổ chức chung có kiểm soát |
| Nhiều vendor cùng tồn tại trong một ứng dụng | Nhiều factory/wiring rõ ràng, không đổi ID của factory theo request |

Một mapped statement có quá nhiều nhánh vendor, phiên bản và nghiệp vụ sẽ khó kiểm chứng. Có thể tách SQL để mỗi bản có cấu trúc hoàn chỉnh và dễ xem kế hoạch.

Ngược lại, sao chép toàn bộ SQL chỉ vì khác một suffix cũng dễ làm các bộ lọc bị lệch. Chọn mức tách sao cho phần chung và phần khác đều nhìn rõ.

## 10. Fragment SQL có thể chứa nhánh động

Ví dụ một fragment suffix cho các DB đã được kiểm tra hỗ trợ:

```xml
<sql id="firstPageLimit">
    <choose>
        <when test="_databaseId == 'postgres' or _databaseId == 'mysql'">
            LIMIT #{limit}
        </when>
        <when test="_databaseId == 'oracle'">
            FETCH FIRST #{limit} ROWS ONLY
        </when>
        <when test="_databaseId == 'sqlserver'">
            OFFSET 0 ROWS FETCH NEXT #{limit} ROWS ONLY
        </when>
    </choose>
</sql>
```

Statement dùng:

```xml
<select id="findRecent" resultType="com.example.catalog.ProductRow">
    SELECT id, name, created_at
    FROM product
    ORDER BY created_at DESC, id DESC
    <include refid="firstPageLimit"/>
</select>
```

Đoạn động bên trong fragment được đưa vào statement và xử lý theo cơ chế SQL động. Tuy nhiên, không mặc định có thể dùng `${_databaseId}` trong thuộc tính `refid` để chọn fragment ở thời gian chạy: việc xử lý include và biến cấu hình ở các thuộc tính XML diễn ra ở giai đoạn khác với ngữ cảnh SQL động.

Nếu cần chọn fragment theo vendor, đặt `<choose>` ở nơi thích hợp hoặc tách định nghĩa rõ ràng. Không trộn cơ chế thay biến cấu hình với biến runtime chỉ vì cùng có ký hiệu `${...}` ở một số vị trí.

## 11. Không dùng nội suy chuỗi thay cho chọn nhánh

Không cần viết SQL kiểu:

```xml
${_databaseId}
```

rồi hy vọng chuỗi vendor tự tạo cú pháp phù hợp. `_databaseId` là thông tin để ra quyết định, không phải một đoạn SQL đã hợp lệ.

Tương tự, không nhận một “dialect” hoặc tên SQL tùy ý từ request để chèn vào câu lệnh. Chọn các nhánh SQL đã viết sẵn từ tập vendor hỗ trợ, còn dữ liệu nghiệp vụ như ID, tên tìm kiếm và giới hạn được bind bằng `#{...}` khi dialect cho phép.

Tên bảng/cột hoặc tên sequence nếu cần thay đổi theo vendor phải được kiểm soát như cấu trúc SQL, không coi chúng là tham số giá trị JDBC thông thường.

## 12. Database ID không phải phát hiện phiên bản/tính năng

Hai database cùng vendor có thể khác phiên bản hoặc cấu hình tính năng. `oracle` hay `postgres` không tự chứng minh một cú pháp cụ thể có sẵn ở mọi môi trường.

Ứng dụng cần định nghĩa một phạm vi phiên bản được hỗ trợ và kiểm thử theo phạm vi đó. Nếu khác biệt tính năng thực sự cần thêm thông tin, hãy thiết kế một cơ chế xác định capability có chủ đích hoặc tách cấu hình/factory phù hợp.

Không tự gán nhiều ý nghĩa không được kiểm chứng vào một ID như `vendor-fast-mode` chỉ để làm nhánh chạy được. ID và điều kiện cần có hợp đồng dễ giải thích cho người bảo trì.

## 13. Giới hạn với datasource routing

Một `SqlSessionFactory` dùng datasource routing có thể lấy các connection khác nhau theo ngữ cảnh request. Nhưng database ID thông thường được xác định khi factory khởi tạo, có thể dựa vào route mặc định lúc đó.

Nếu các route thuộc nhiều vendor, `_databaseId` không tự đổi theo connection được chọn sau này. Factory có thể tiếp tục tạo SQL cho vendor ban đầu dù request đang đi đến DB khác.

Không gọi `configuration.setDatabaseId(...)` theo từng request trên một factory dùng chung. Cấu hình được chia sẻ giữa các luồng, và các statement theo thuộc tính `databaseId` đã được chọn từ lúc nạp; đổi giá trị sau đó không tái xây dựng một cấu hình an toàn cho từng request.

Với các vendor khác nhau, thường cần factory/template và mapper wiring tách biệt theo thiết kế, rồi định tuyến nghiệp vụ đến đúng bộ hạ tầng. Cùng một vendor nhưng nhiều tenant/schema vẫn cần kiểm tra các khác biệt khác; `_databaseId` không giải quyết mọi dạng routing.

## 14. Kiểm thử các nhánh và provider riêng biệt

Có hai mức kiểm tra:

1. **Kiểm tra SQL động:** với từng database ID hỗ trợ trong cấu hình test độc lập, xác nhận SQL được tạo có đúng nhánh và tham số.
2. **Kiểm thử tích hợp vendor:** dùng datasource/driver thật của vendor mục tiêu để kiểm tra metadata mapping, cú pháp và kết quả.

Có thể quan sát ID thực tế:

```java
String actualId = sqlSessionFactory.getConfiguration().getDatabaseId();
```

Và BoundSql của một statement đã nạp:

```java
var statement = sqlSessionFactory.getConfiguration().getMappedStatement(
    "com.example.catalog.ProductMapper.findRecent"
);
var boundSql = statement.getBoundSql(java.util.Map.of("limit", 20));
String sql = boundSql.getSql();
```

Kiểm tra chuỗi SQL giúp phát hiện nhánh thiếu hoặc còn placeholder sai, nhưng không chứng minh DB sẽ chấp nhận SQL. Cần chạy truy vấn thật trên từng môi trường hỗ trợ.

Không thay database ID trên cùng singleton factory giữa các test chạy song song. Tạo cấu hình/factory test độc lập để tránh ảnh hưởng lẫn nhau.

## 15. Chẩn đoán lỗi theo nguồn

| Triệu chứng | Hướng kiểm tra |
|---|---|
| `_databaseId` null | Provider có được áp dụng, mapping có khớp product name không? |
| Nhánh mong muốn không chạy | ID thực tế khác chữ/giá trị điều kiện, hoặc statement khác đã được chọn khi nạp |
| SQL mất LIMIT | Không có nhánh khớp và không có kiểm tra vendor bắt buộc |
| Một vendor chạy được, vendor khác lỗi | Cú pháp, version hỗ trợ, quoting hoặc binding khác nhau |
| Bean provider có nhưng factory riêng không nhận | Code tạo factory chưa áp dụng provider |
| Routing sang DB khác nhưng SQL không đổi | ID gắn với factory, không tự nhận diện lại theo từng connection |
| Fragment động hoạt động khác mong muốn | Nhầm giai đoạn xử lý include/configuration properties với SQL động |

Dùng `_databaseId` hiệu quả là giữ khác biệt dialect ở những nhánh SQL rõ ràng, nhận diện vendor nhất quán và kiểm thử từng bộ DB/driver được hỗ trợ. Biến này giúp tổ chức SQL, nhưng không thay thế việc xác định semantics, phiên bản tính năng hoặc ranh giới factory của ứng dụng.