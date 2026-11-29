# Kiểm tra cấu hình có hiệu lực thay vì chỉ đọc giá trị khai báo

## Mục tiêu bài học

Một giá trị xuất hiện trong XML hoặc file cấu hình chưa chứng minh MyBatis đang sử dụng giá trị đó. File có thể chưa được nạp, property có thể bị ghi đè, Mapper có thể thuộc một factory khác, hoặc một statement đã khai báo thiết lập riêng thay cho mặc định toàn cục.

Bài thuộc chương **Cấu hình** của module **MYBATIS**. Mục tiêu là xác minh cấu hình thực sự chi phối việc chủ động viết SQL, bind tham số và ánh xạ kết quả, đồng thời chuẩn bị cách chẩn đoán giao dịch, cache, batch, `TypeHandler`, kiểm thử và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Phân biệt giá trị khai báo, giá trị trong đối tượng runtime và hành vi thực thi.
- Kiểm tra đúng `SqlSessionFactory`, `Configuration`, `MappedStatement` và `BoundSql`.
- Xác minh nguồn dữ liệu và một số trạng thái trên connection thực tế.
- Giải thích vì sao cấu hình mặc định có thể khác thiết lập của một statement hoặc session.
- Thiết kế phép kiểm tra nhỏ có kết quả dự kiến rõ ràng để chứng minh hành vi.
- Ghi nhận cấu hình phục vụ chẩn đoán mà không đưa bí mật ra log.

## 1. Ba mức bằng chứng về cấu hình

Giả sử bạn thấy:

```xml
<setting name="mapUnderscoreToCamelCase" value="true"/>
```

Có ba câu hỏi riêng:

1. **Khai báo:** file nào chứa dòng này và file đó có thuộc artifact đang chạy không?
2. **Runtime:** `Configuration` của factory đang phục vụ Mapper có giá trị `true` không?
3. **Hành vi:** truy vấn cụ thể có tự ánh xạ cột `display_name` sang thuộc tính `displayName` như mong đợi không?

| Mức bằng chứng | Ví dụ | Điều chưa chứng minh được |
|---|---|---|
| Nội dung khai báo | Dòng XML có giá trị `true` | File đã được nạp và không bị ghi đè |
| Đối tượng runtime | Getter trong `Configuration` trả `true` | Truy vấn cụ thể đang dùng đúng đường ánh xạ và có dữ liệu phù hợp |
| Hành vi quan sát | Đối tượng nhận đúng `displayName` trong phép thử có kiểm soát | Mọi truy vấn khác đều đúng hoặc hiệu năng đã tốt |

Ba mức bổ sung cho nhau. Nếu chỉ nhìn log đầu ra mà không biết cấu hình và dữ liệu, cũng có thể kết luận sai. Ví dụ, alias SQL hoặc `resultMap` tường minh có thể làm ánh xạ đúng ngay cả khi không dựa vào quy tắc underscore-to-camel-case.

## 2. Truy vết từ nguồn khai báo đến lần thực thi

```mermaid
flowchart TD
    A[XML, properties, mã Java, cấu hình tích hợp] --> B[Quá trình hợp nhất và khởi tạo]
    B --> C[SqlSessionFactory đang được sử dụng]
    C --> D[Configuration runtime]
    D --> E[MappedStatement của phương thức]
    P[Tham số lần gọi] --> F[BoundSql]
    E --> F
    C --> S[Session và lựa chọn executor]
    S --> G[Statement JDBC và connection]
    F --> G
    G --> H[Hành vi tại hệ quản trị và kết quả Java]
```

Ở mỗi bước có thể có một lựa chọn làm thay đổi kết quả:

- Properties từ mã Java có thể ghi đè thuộc tính đọc từ file.
- Một customizer hoặc đoạn cấu hình Java có thể thay đổi setting trước khi factory được dùng.
- Mapper có thể được gắn với một factory khác trong ứng dụng nhiều nguồn dữ liệu.
- Statement có timeout hoặc fetch size riêng.
- SQL động tạo câu lệnh khác theo tham số.
- Một session có thể chọn executor khác mặc định.
- Driver hoặc hệ quản trị có quy tắc riêng đối với timeout, fetch size, khóa và kiểu dữ liệu.

Vì vậy, “cấu hình có hiệu lực” cần được gắn với một câu hỏi cụ thể: hiệu lực ở factory nào, statement nào, session nào và lần gọi nào?

## 3. Bắt đầu bằng đúng factory

### 3.1. Cùng một dự án có thể có nhiều cấu hình

Ví dụ:

```text
customerFactory → customerDataSource → CustomerMapper
reportFactory   → reportDataSource   → ReportMapper
```

Sửa cấu hình của `customerFactory` không có nghĩa `ReportMapper` thay đổi. Trong ứng dụng Spring, việc inject được một `SqlSessionFactory` chưa chứng minh đó là factory mà Mapper đang dùng.

Thông tin nên xác định trước:

- Factory nào được tạo từ file hoặc đoạn Java nào.
- Mapper được đăng ký và gắn với factory nào.
- Factory sử dụng `Environment` và `DataSource` nào.
- Artifact và cấu hình triển khai nào đang chạy.

Trong MyBatis thuần, truyền factory vào thành phần sử dụng giúp quan hệ này rõ ràng. Trong MyBatis–Spring, kiểm tra cấu hình scanner, tham chiếu factory/template và cách phân giải bean khi có nhiều nguồn dữ liệu.

### 3.2. Không tạo factory mới chỉ để kiểm tra

Đọc lại XML rồi build một factory khác có thể cho biết file hợp lệ, nhưng không kiểm tra đối tượng đang phục vụ request hiện tại.

Cách nên làm là lấy chính factory của đường thực thi đang chẩn đoán:

```java
Configuration configuration = activeFactory.getConfiguration();
```

Trong ví dụ này, `activeFactory` phải là factory đã được ứng dụng chọn cho công việc đó. Tên biến không tự bảo đảm quan hệ; cần truy từ nơi mở session hoặc nơi tích hợp tạo Mapper.

## 4. Đọc snapshot của Configuration runtime

Ví dụ sau nhận một factory đã khởi tạo và chỉ in một tập thông tin có chọn lọc:

```java
import javax.sql.DataSource;

import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;

public class MyBatisConfigurationSnapshot {
    public static void print(SqlSessionFactory factory) {
        Configuration configuration = factory.getConfiguration();
        Environment environment = configuration.getEnvironment();

        System.out.println("mapUnderscoreToCamelCase="
            + configuration.isMapUnderscoreToCamelCase());
        System.out.println("autoMappingBehavior="
            + configuration.getAutoMappingBehavior());
        System.out.println("defaultExecutorType="
            + configuration.getDefaultExecutorType());
        System.out.println("defaultStatementTimeout="
            + configuration.getDefaultStatementTimeout());
        System.out.println("defaultFetchSize="
            + configuration.getDefaultFetchSize());
        System.out.println("localCacheScope="
            + configuration.getLocalCacheScope());
        System.out.println("cacheEnabled="
            + configuration.isCacheEnabled());
        System.out.println("lazyLoadingEnabled="
            + configuration.isLazyLoadingEnabled());
        System.out.println("databaseId=" + configuration.getDatabaseId());

        if (environment == null) {
            System.out.println("environment=<none>");
        } else {
            System.out.println("environmentId=" + environment.getId());
            System.out.println("transactionFactory="
                + environment.getTransactionFactory().getClass().getName());
            DataSource dataSource = environment.getDataSource();
            System.out.println("dataSourceType="
                + dataSource.getClass().getName());
        }
    }
}
```

Snapshot nên được lấy sau khi cấu hình đã hoàn tất và trước hoặc trong giai đoạn chẩn đoán cần thiết. Nó không phải đề xuất in cấu hình ở mọi request.

### Cách diễn giải một số giá trị

| Giá trị | Có thể kết luận | Không nên kết luận ngay |
|---|---|---|
| `defaultStatementTimeout=10` | Cấu hình toàn cục có timeout mặc định 10 giây | Mọi thao tác sẽ kết thúc chính xác sau 10 giây |
| `defaultExecutorType=SIMPLE` | Factory có mặc định executor SIMPLE | Mọi session đều được mở với SIMPLE |
| `cacheEnabled=true` | Cấu hình cho phép cơ chế cache cấp hai theo cách MyBatis áp dụng | Mọi Mapper đều có cache cấp hai và mọi truy vấn đều cache hit |
| `localCacheScope=STATEMENT` | Phạm vi local cache được cấu hình ở mức statement | Không còn cache ở bất kỳ lớp nào |
| `lazyLoadingEnabled=true` | Có mặc định lazy loading toàn cục | Mọi thuộc tính của mọi đối tượng đều được tải lười |
| `dataSourceType` là một wrapper | Nguồn dữ liệu phía ngoài có kiểu đó | Đã biết chính xác pool hoặc endpoint phía trong |

Một wrapper có thể bọc pool hoặc nguồn định tuyến. Không ép kiểu hoặc unwrap tùy tiện chỉ dựa vào tên lớp; sử dụng API quản lý của nguồn dữ liệu và quyền sở hữu tài nguyên trong hệ thống.

## 5. Kiểm tra properties nhưng không nhầm chúng với trạng thái cuối cùng

Nếu cấu hình dùng properties:

```java
Properties variables = factory.getConfiguration().getVariables();
```

có thể kiểm tra những khóa cần thiết hoặc trạng thái đã cấp giá trị. Trong cơ chế MyBatis core, property con trong XML có ưu tiên thấp hơn file ngoài, và `Properties` truyền vào builder có ưu tiên cao hơn hai nguồn đó đối với khóa trùng nhau.

Tuy nhiên, `getVariables()` không phải một ảnh chụp hoàn chỉnh của mọi thiết lập runtime:

- Một setting có thể được đặt trực tiếp bằng mã Java, không qua property.
- `DataSource` có thể được tạo bên ngoài rồi gắn vào cấu hình.
- Tập variables không lưu đầy đủ lịch sử nguồn nào đã cung cấp từng khóa.
- Những placeholder đã được thay thế có thể đã trở thành giá trị trong các đối tượng khác.

Nếu cần biết nguồn gốc, ứng dụng nên ghi nhận nhãn nguồn tại bước hợp nhất, chẳng hạn “db.url đến từ cấu hình triển khai”, thay vì cố suy ngược từ chuỗi cuối cùng.

Không in nguyên `variables`, đối tượng cấu hình hoặc URL chưa che thông tin nhạy cảm. Tập này có thể chứa mật khẩu, token và các tham số kết nối riêng.

## 6. Kiểm tra Mapper và MappedStatement cụ thể

Một setting toàn cục chưa chắc là giá trị cuối cho statement. Hãy lấy statement theo định danh đầy đủ:

```java
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.session.Configuration;

Configuration configuration = factory.getConfiguration();
String statementId = "example.mapper.CustomerMapper.search";

if (!configuration.hasStatement(statementId)) {
    throw new IllegalStateException("Thiếu statement: " + statementId);
}

MappedStatement statement = configuration.getMappedStatement(statementId);

System.out.println("statementId=" + statement.getId());
System.out.println("resource=" + statement.getResource());
System.out.println("sqlCommandType=" + statement.getSqlCommandType());
System.out.println("statementType=" + statement.getStatementType());
System.out.println("timeoutMetadata=" + statement.getTimeout());
System.out.println("fetchSizeMetadata=" + statement.getFetchSize());
System.out.println("useCache=" + statement.isUseCache());
System.out.println("flushCacheRequired=" + statement.isFlushCacheRequired());
System.out.println("hasAssociatedCache=" + (statement.getCache() != null));
System.out.println("databaseId=" + statement.getDatabaseId());
```

Đoạn mã giả định `factory` là factory của đường thực thi đang kiểm tra và statement đã được khai báo. Định danh ngắn như `search` dễ mơ hồ khi nhiều namespace có cùng tên phương thức; ưu tiên định danh đầy đủ.

### 6.1. Timeout và fetch size riêng

Ví dụ:

```xml
<settings>
    <setting name="defaultStatementTimeout" value="10"/>
    <setting name="defaultFetchSize" value="100"/>
</settings>
```

Một statement có thể khai báo:

```xml
<select id="exportCustomers"
        resultType="example.CustomerRow"
        timeout="30"
        fetchSize="500">
    SELECT id, email
    FROM customers
    ORDER BY id
</select>
```

Đối với statement này, cần xem metadata timeout/fetch size riêng thay vì chỉ báo rằng ứng dụng “đang dùng timeout 10 và fetch size 100”.

Khi metadata riêng không cung cấp giá trị, luồng chuẩn bị statement có thể dùng giá trị mặc định từ `Configuration`. Timeout giao dịch, driver, khả năng hủy câu lệnh và giới hạn phía hệ quản trị cũng có thể ảnh hưởng hành vi quan sát.

Fetch size là chỉ dẫn cho quá trình lấy dữ liệu JDBC theo hỗ trợ của driver. Nó không phải số dòng tối đa của truy vấn và không tự tạo phân trang SQL.

### 6.2. Metadata nguồn giúp truy đúng nơi khai báo

`getResource()` có thể chỉ ra nguồn cấu hình của statement. Nó hữu ích khi nghi ngờ cùng namespace xuất hiện ở nhiều tài nguyên hoặc ứng dụng đang dùng một XML khác bản bạn vừa sửa.

Giá trị này không phải lúc nào cũng là đường dẫn file hệ thống có thể mở trực tiếp. Với annotation hoặc cơ chế tích hợp, nó có thể là thông tin mô tả nguồn. Hãy dùng nó làm manh mối, không coi đó là bằng chứng duy nhất về toàn bộ đường đóng gói.

### 6.3. ResultMap và TypeHandler cũng cần kiểm tra theo truy vấn

Nếu mục tiêu là ánh xạ kết quả, xem các result map của statement:

```java
statement.getResultMaps().forEach(resultMap -> {
    System.out.println("resultMapId=" + resultMap.getId());
    System.out.println("resultType=" + resultMap.getType().getName());
});
```

Một `resultMap` tường minh hoặc `TypeHandler` riêng có thể quyết định hành vi mà setting tự động toàn cục không thể giải thích đầy đủ. Sau bước metadata, vẫn cần kiểm tra giá trị Java thực tế được tạo ra.

## 7. Kiểm tra SQL sau khi xử lý động bằng BoundSql

XML khai báo:

```xml
<select id="search" resultType="example.CustomerRow">
    SELECT id, email
    FROM customers
    <where>
        tenant_id = #{tenantId}
        <if test="status != null and status != ''">
            AND status = #{status}
        </if>
    </where>
    ORDER BY id
</select>
```

Để biết lần gọi cụ thể tạo SQL nào:

```java
import java.util.HashMap;
import java.util.Map;

import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;

Map<String, Object> parameters = new HashMap<>();
parameters.put("tenantId", 7L);
parameters.put("status", "ACTIVE");

BoundSql boundSql = statement.getBoundSql(parameters);
System.out.println(boundSql.getSql());

int position = 1;
for (ParameterMapping mapping : boundSql.getParameterMappings()) {
    System.out.println(position++ + ": " + mapping.getProperty());
}
```

Với statement `search` ở trên, SQL về ý nghĩa là:

```sql
SELECT id, email
FROM customers
WHERE tenant_id = ? AND status = ?
ORDER BY id
```

Nếu `status = null`, điều kiện trạng thái và mapping tương ứng bị bỏ. Chỉ đọc XML chưa cho biết nhánh nào có mặt trong lời gọi đang chậm hoặc đang trả kết quả sai.

### Giới hạn của phép kiểm tra

- Gọi thẳng `getBoundSql` cần tự chuẩn bị đối tượng tham số có cấu trúc và tên đúng như statement mong đợi.
- Nó không tự thực hiện đầy đủ bước bọc tham số của Mapper proxy trong mọi tình huống.
- Giá trị từ `foreach` hoặc `bind` có thể được giữ trong additional parameters hay cơ chế binding liên quan; không chỉ đọc đối tượng gốc rồi kết luận tham số bị thiếu.
- SQL và mapping hợp lệ về mặt dựng câu lệnh chưa chứng minh hệ quản trị chấp nhận SQL.
- Nếu plugin sửa SQL trong đường thực thi, `BoundSql` tự dựng bên ngoài đường đó có thể chưa phản ánh thay đổi của plugin.

Ví dụ trên in SQL có placeholder và chỉ dùng dữ liệu bind. Trong truy vấn có chèn văn bản `${...}`, SQL đầu ra vẫn có thể chứa dữ liệu nhạy cảm. Cần chọn lọc và che nội dung log theo câu lệnh thực tế.

## 8. Xác minh DataSource và connection thực tế

Một property URL không chứng minh chính connection của thao tác đang trỏ tới endpoint dự kiến. DataSource có thể là wrapper, nguồn định tuyến hoặc được cấp từ bên ngoài MyBatis.

Trong MyBatis thuần, có thể lấy connection từ session đang kiểm tra:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;

try (SqlSession session = factory.openSession(false)) {
    Connection connection = session.getConnection();
    DatabaseMetaData metadata = connection.getMetaData();

    System.out.println("databaseProduct="
        + metadata.getDatabaseProductName());
    System.out.println("databaseVersion="
        + metadata.getDatabaseProductVersion());
    System.out.println("driverName=" + metadata.getDriverName());
    System.out.println("driverVersion=" + metadata.getDriverVersion());
    System.out.println("autoCommit=" + connection.getAutoCommit());
    System.out.println("readOnly=" + connection.isReadOnly());
    System.out.println("isolation=" + connection.getTransactionIsolation());
}
```

Connection do session quản lý trong ví dụ không được đóng riêng bằng một khối `try` khác. Đóng session theo quyền sở hữu tài nguyên để tránh trả connection về pool khi session vẫn đang sử dụng nó.

### 8.1. Kiểm tra endpoint và schema cẩn thận

`DatabaseMetaData.getURL()`, catalog hoặc schema có thể hữu ích khi xác định đích kết nối, nhưng không nên in thẳng ra log chung. URL có thể chứa thông tin nhạy cảm và không phải driver nào cũng thể hiện mọi chi tiết theo cùng cách.

Có thể xây dựng phép kiểm tra chỉ trả nhãn database hoặc schema đã được cho phép ghi nhận. Nếu dùng truy vấn riêng để hỏi database/schema hiện tại, chọn cú pháp phù hợp hệ quản trị.

Một metadata về sản phẩm như PostgreSQL chưa đủ phân biệt hai database cùng sản phẩm. Cần bằng chứng gắn với đúng endpoint hoặc định danh môi trường mà tổ chức cho phép ghi nhận.

### 8.2. Đúng thời điểm mới có đúng trạng thái

Một connection mượn trực tiếp từ pool có thể có `autoCommit` khác trạng thái sau khi session hoặc transaction manager thiết lập giao dịch.

Nếu chẩn đoán giao dịch Spring, kiểm tra trong phạm vi thực thi giao dịch được quản lý và trên tài nguyên tham gia giao dịch đó. Không tự mở một session độc lập rồi dùng trạng thái của nó để kết luận về giao dịch Spring đang chạy ở nơi khác.

Tương tự, `readOnly=true` có thể là một chỉ dẫn với hành vi phụ thuộc cơ chế quản lý, driver và hệ quản trị. Không dùng riêng cờ này làm bằng chứng rằng mọi lệnh ghi chắc chắn bị ngăn chặn.

## 9. Mặc định executor khác với lựa chọn khi mở session

Giả sử:

```java
configuration.setDefaultExecutorType(ExecutorType.SIMPLE);
```

Ứng dụng vẫn có thể mở session:

```java
try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
    // Các thao tác ở đây dùng lựa chọn BATCH của session này.
}
```

Getter `getDefaultExecutorType()` vẫn mô tả giá trị mặc định trong `Configuration`; nó không tự biến thành một báo cáo executor của mọi session đã mở.

Vì vậy, muốn giải thích hành vi batch cần xác minh:

- Session/template được tạo bằng lựa chọn nào.
- Các thao tác có thực sự đi qua session đó không.
- Khi nào flush xảy ra và lỗi được quan sát ở giai đoạn nào.
- Driver và SQL có hỗ trợ cách thực hiện được mong đợi không.

Không dùng số dòng trả về ngay từ mỗi lời gọi batch theo cách diễn giải của cập nhật SIMPLE nếu chưa hiểu cơ chế batch. Cấu hình có hiệu lực phải đi cùng ngữ nghĩa API đang sử dụng.

Trong tích hợp Spring, lựa chọn executor của template và quan hệ với giao dịch cần được kiểm tra theo cấu hình tích hợp, thay vì suy từ một setting core duy nhất.

## 10. Chứng minh hành vi bằng phép thử có kiểm soát

### 10.1. Tự ánh xạ underscore-to-camel-case

Giả sử JavaBean có thuộc tính `displayName`, có getter/setter phù hợp và dữ liệu thử nghiệm có giá trị khác null:

```xml
<select id="findDisplayName" resultType="example.CustomerNameRow">
    SELECT display_name
    FROM customers
    WHERE id = #{id}
</select>
```

Phép kiểm tra nên:

1. Dùng factory cần xác minh.
2. Đọc `isMapUnderscoreToCamelCase()` và `getAutoMappingBehavior()`.
3. Xác nhận truy vấn không dùng alias `displayName` hoặc result map tường minh để thay thế cơ chế cần thử.
4. Gọi Mapper trên một bản ghi đã biết.
5. Kiểm tra `displayName` nhận đúng giá trị.

Nếu dùng `SELECT display_name AS displayName`, kết quả đúng chưa chứng minh setting underscore đang tạo ra khác biệt, vì SQL đã đổi tên cột để khớp thuộc tính.

### 10.2. Rollback một đơn vị công việc

Để chứng minh giao dịch:

```text
Chuẩn bị khóa dữ liệu thử nghiệm riêng
    → mở đơn vị công việc
    → ghi dữ liệu
    → gây lỗi có chủ đích trước commit
    → rollback và kết thúc session/giao dịch
    → dùng một phiên làm việc mới để đọc lại
    → kiểm tra dữ liệu không tồn tại ngoài dự kiến
```

Đọc thấy dữ liệu ngay trong session vừa ghi chưa chứng minh dữ liệu đã commit. Một giao dịch có thể đọc thấy thay đổi chưa commit của chính nó.

Trong Spring, lỗi phải thực sự đi qua cơ chế giao dịch và thuộc quy tắc rollback được cấu hình. Tự tạo một đoạn `try/catch` nuốt lỗi có thể khiến kết quả khác với giả định “cứ có exception là rollback”.

### 10.3. Local cache và cache cấp hai

Muốn biết một truy vấn có đi tới cơ sở dữ liệu không, cần quan sát số lần thực thi JDBC hoặc bằng chứng tương đương, cùng ngữ cảnh session/giao dịch.

| Câu hỏi | Dữ kiện cần thêm |
|---|---|
| Tại sao đọc hai lần chỉ thấy một SQL? | Có cùng session, cùng tham số và local cache không? |
| Vì sao `cacheEnabled=true` mà vẫn truy vấn? | Mapper có cache liên kết không, statement có dùng cache không, cache có bị xóa không? |
| Tại sao session mới vẫn thấy kết quả cũ? | Cache cấp hai, nguồn đọc, giao dịch đọc và các lớp cache khác có tham gia không? |

Chỉ nhìn `cacheEnabled` không phân biệt được local cache với cache cấp hai. Phép thử phải chỉ rõ đang kiểm tra lớp nào và có một sự kiện làm mới dữ liệu được kiểm soát.

### 10.4. Timeout và fetch size

Một phép thử timeout cần câu lệnh và điều kiện môi trường có kiểm soát, tránh giữ khóa hoặc tải nặng lên nguồn dữ liệu dùng chung. Kết quả phải được đọc cùng loại timeout: chờ pool, mạng, statement hay giao dịch.

Với fetch size, kiểm tra hành vi driver và cách ứng dụng tiêu thụ kết quả. Không dùng việc Java nhận một danh sách đầy đủ để suy rằng fetch size không có hiệu lực; ứng dụng vẫn có thể gom tất cả kết quả sau nhiều lần lấy dữ liệu.

## 11. Quan sát logging và plugin đúng phạm vi

Log SQL có thể cung cấp statement đang chạy, thời điểm, tham số và số dòng tùy logging implementation và mức log. Tuy nhiên:

- Không thấy SQL có thể do mức log, cache hoặc đường thực thi khác, chưa đủ kết luận câu lệnh không chạy.
- Thấy câu SQL chưa chứng minh commit đã thành công.
- Một tổng thời gian có thể bao gồm chờ connection, khóa, mạng và ánh xạ.
- Log tham số có thể chứa bí mật hoặc dữ liệu cá nhân.

Nếu có plugin can thiệp statement, phân trang, tenant hoặc timeout, cần quan sát ở điểm sau khi plugin đã áp dụng thay đổi cần kiểm tra. Snapshot của `Configuration` hay `BoundSql` tự dựng có thể chỉ mô tả phần trước can thiệp.

Không thêm một plugin sửa SQL chỉ để in cấu hình khi đã có API đọc metadata đủ dùng. Một công cụ chẩn đoán nên hạn chế thay đổi hành vi của hệ thống đang được kiểm tra.

## 12. Cách áp dụng trong Spring Boot

Trong Boot, cấu hình có thể đến từ nhiều nguồn rồi được tích hợp chuyển vào `SqlSessionFactoryBean`, `Configuration`, DataSource hoặc template. Cần kiểm tra đối tượng được tạo ra sau quá trình đó.

Một trình tự có ích:

1. Xác định Mapper bean đang dùng template/factory nào.
2. Lấy `Configuration` của đúng factory đó sau khởi tạo.
3. Kiểm tra statement của phương thức đang gặp vấn đề.
4. Xem DataSource thực sự được gắn với factory, bao gồm wrapper nếu có.
5. Kiểm tra trong đúng ngữ cảnh giao dịch hoặc định tuyến của request.
6. Đối chiếu với SQL và hành vi quan sát được.

Nếu dùng một file config MyBatis và đồng thời khai báo các property cấu hình khác trong tích hợp, cần xem cách phiên bản tích hợp xử lý tổ hợp đó. Không suy rằng tất cả nguồn đều được hợp nhất hoặc ưu tiên theo cùng quy tắc của `<properties>` trong MyBatis core.

Các customizer hoặc bean do ứng dụng tự định nghĩa cũng có thể làm auto-configuration thay đổi hoặc không áp dụng theo dự kiến. Giá trị trong file cấu hình chỉ là đầu vào; factory và DataSource sau khởi tạo mới là đối tượng cần xem xét.

Không tạo session độc lập để “kiểm tra Spring” rồi coi đó là bằng chứng cho template được Spring quản lý. Phép kiểm tra phải đi qua đường thực thi có liên quan.

## 13. Quy trình chẩn đoán một sự cố cụ thể

Giả sử báo cáo: “Đã bật mapUnderscoreToCamelCase nhưng trường displayName vẫn null”.

### Bước 1: xác định lời gọi

Ghi nhận method Mapper, định danh statement, factory và bộ dữ liệu thử nghiệm. Tránh bắt đầu từ việc tìm mọi file có chứa tên setting rồi sửa tất cả.

### Bước 2: đọc trạng thái runtime

Đọc getter setting trên factory đó. Nếu giá trị khác dự kiến, truy quá trình nạp file, hợp nhất và customizer.

Nếu getter đúng, không tiếp tục thay cùng setting ở nhiều nơi. Chuyển sang kiểm tra statement và ánh xạ cụ thể.

### Bước 3: kiểm tra SQL và kết quả nguồn

Xem `BoundSql` của tham số phù hợp, các cột thật trả về, tên cột/label và dữ liệu khác null. Kiểm tra truy vấn có trả dòng nào không.

### Bước 4: kiểm tra đối tượng đích

Xem `resultType`, `resultMap`, setter/constructor, kiểu thuộc tính và khả năng một cấu hình riêng đã tắt hoặc thay đổi tự ánh xạ.

### Bước 5: chạy một phép thử tối thiểu

Chọn bản ghi đã biết, chỉ lấy những cột liên quan, dùng đường thực thi như ứng dụng thật. Kiểm tra trực tiếp thuộc tính kết quả.

### Bước 6: ghi lại kết luận có bằng chứng

Ví dụ:

```text
Factory customerFactory có mapUnderscoreToCamelCase=true.
Statement findDisplayName đang dùng resultMap tường minh không ánh xạ
cột display_name vào thuộc tính displayName theo cách dự kiến.
Phép thử trên bản ghi đã chuẩn bị tái hiện lỗi.
```

Kết luận tốt chỉ ra nơi sai và điều kiện tái hiện. “MyBatis bỏ qua cấu hình” là mô tả quá rộng nếu chưa truy được các mức trên.

## 14. Bảng đối chiếu nhanh

| Điều muốn xác minh | Bằng chứng nên dùng |
|---|---|
| Setting toàn cục đã được nạp | Getter trên `Configuration` của đúng factory |
| Property nào thắng sau hợp nhất | Tập variables cùng nhãn nguồn đã ghi ở bước khởi tạo |
| Mapper interface đã đăng ký | `Configuration.hasMapper(...)` |
| Statement đã có và đến từ đâu | `hasStatement`, `getMappedStatement`, `getResource` |
| Timeout/fetch size của câu lệnh | Metadata statement, mặc định global và đường chuẩn bị JDBC |
| SQL động tạo ra câu nào | `BoundSql` với đúng tham số, xét thêm plugin nếu có |
| Kết nối tới đích nào | Metadata và truy vấn nhận diện được cho phép trên connection thực tế |
| Executor nào được chọn | Nơi mở session hoặc cấu hình template thực sự dùng |
| Mapping cho kết quả đúng | Phép thử dữ liệu có kiểm soát và kiểm tra đối tượng Java |
| Rollback đúng | Gây lỗi trong đúng giao dịch, kết thúc rồi đọc bằng phiên mới |
| Cache có tránh JDBC không | Quan sát thực thi trong ngữ cảnh session/cache được xác định |
| Thay đổi cấu hình đã áp dụng sau triển khai | Snapshot runtime mới cùng artifact và phép thử tương ứng |

Không sửa trực tiếp `Configuration` đang được nhiều luồng sử dụng chỉ để “xem thay đổi có tác dụng không”. Khi cần thay cấu hình, thực hiện qua quy trình khởi tạo hoặc cơ chế reload đã được thiết kế, với việc quản lý tài nguyên phù hợp.

## 15. Tự kiểm tra

1. Vì sao build một factory mới từ XML vừa sửa chưa chứng minh request hiện tại dùng cấu hình mới?
2. `getDefaultExecutorType()` trả SIMPLE nhưng một công việc chạy batch. Có nhất thiết là MyBatis sai không?
3. Vì sao `defaultStatementTimeout=10` không đủ để kết luận mọi SQL bị hủy sau đúng 10 giây?
4. Một resultMap tường minh ánh xạ đúng `display_name`. Kết quả này có chứng minh underscore-to-camel-case đang có hiệu lực không?
5. Khi `BoundSql` đúng nhưng SQL thực thi khác dự kiến, cần kiểm tra thêm lớp nào?
6. Vì sao đọc `autoCommit` từ một connection ngoài giao dịch chưa đủ để kết luận về giao dịch Spring?
7. `cacheEnabled=true` có chứng minh một Mapper cụ thể sử dụng cache cấp hai không?

### Gợi ý trả lời

1. Factory mới có thể không phải đối tượng đang phục vụ Mapper của request; cần kiểm tra đúng factory đang được dùng.
2. Không. Session hoặc template có thể chọn BATCH tường minh thay cho mặc định.
3. Statement có thiết lập riêng, timeout giao dịch và hành vi driver/hệ quản trị còn ảnh hưởng; các loại timeout cũng khác nhau.
4. Không. Result map tường minh đã cung cấp quy tắc ánh xạ nên chưa cô lập tác động của setting tự động.
5. Plugin/interceptor và điểm quan sát trong đường chuẩn bị, bind và thực thi JDBC.
6. Trạng thái connection phụ thuộc thời điểm, session và transaction manager; phải xem tài nguyên tham gia đúng giao dịch cần kiểm tra.
7. Không. Cần cache liên kết, thiết lập statement và bằng chứng hành vi phù hợp.

Cấu hình chỉ có ý nghĩa thực tế khi được truy đến đúng đối tượng và lời gọi đang chạy. Bắt đầu từ factory, kiểm tra metadata theo từng mức rồi dùng một phép thử rõ ràng sẽ giúp phân biệt lỗi nạp cấu hình, lỗi SQL, lỗi ánh xạ và khác biệt hành vi của driver hoặc hệ quản trị.