# Ánh xạ mô hình đọc bất biến và kiểm thử giá trị null

Mô hình đọc bất biến nhận đủ dữ liệu qua constructor và không cung cấp setter. MyBatis có thể ánh xạ kiểu này bằng constructor resultMap, nhưng cần phân biệt rõ cột nào cho phép null, kiểu Java nào nhận được null và khi nào một truy vấn không có hàng kết quả.

Bài thực hành dùng Java record, MyBatis thuần và H2 để kiểm tra ba tình huống thường bị gom nhầm: một hàng có vài cột null, một hàng mà toàn bộ cột được chọn đều null và một truy vấn không có hàng nào. Bạn cũng sẽ chứng minh vì sao `Integer` giữ được khác biệt giữa SQL NULL với số 0, còn method trả `int` không nhận được null.

## 1. Hợp đồng mô hình đọc

Mô hình cần ánh xạ:

```text
OrderReadModel
  id        : bắt buộc
  code      : bắt buộc, không rỗng
  total     : bắt buộc, không âm
  note      : cho phép null và chuỗi rỗng
  priority  : cho phép null; nếu có thì không âm
  paidAt    : cho phép null
```

Chúng ta giữ null khi nó mang nghĩa “chưa có thông tin”. Không tự đổi note thành chuỗi rỗng, priority thành 0 hoặc paidAt thành một thời điểm mặc định.

Ứng dụng còn có một projection chỉ gồm hai cột nullable:

```text
NullableFields(note, priority)
```

Projection này được dùng để quan sát hành vi khi một hàng có tất cả giá trị được ánh xạ là null.

Cấu trúc:

```text
mybatis-immutable-read/
├── pom.xml
└── src/main/
    ├── java/com/example/readmodel/
    │   ├── OrderReadModel.java
    │   ├── NullableFields.java
    │   ├── OrderMapper.java
    │   └── Main.java
    └── resources/
        ├── mybatis-config.xml
        ├── schema.sql
        └── mappers/OrderMapper.xml
```

## 2. Chuẩn bị Java và Maven

Dùng JDK 17 cho record và POM sau:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>mybatis-immutable-read</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.mybatis</groupId>
      <artifactId>mybatis</artifactId>
      <version>3.5.19</version>
    </dependency>
    <dependency>
      <groupId>com.h2database</groupId>
      <artifactId>h2</artifactId>
      <version>2.3.232</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Version cố định bộ ví dụ, không biểu thị lựa chọn mới nhất. Khi dùng phiên bản hoặc database khác, kiểm thử lại constructor mapping và các kiểu JDBC tương ứng.

## 3. Tạo schema và dữ liệu phân biệt null với giá trị cụ thể

Tạo `schema.sql`:

```sql
CREATE TABLE order_read_source (
    id BIGINT PRIMARY KEY,
    code VARCHAR(32) NOT NULL,
    total DECIMAL(12, 2) NOT NULL CHECK (total >= 0),
    note VARCHAR(200),
    priority INTEGER CHECK (priority >= 0),
    paid_at TIMESTAMP
);

INSERT INTO order_read_source
    (id, code, total, note, priority, paid_at)
VALUES
    (1, 'ORD-NULL', 0.00, NULL, NULL, NULL),
    (2, 'ORD-PAID', 125.50, 'Leave at door', 0,
        TIMESTAMP '2026-11-20 10:30:00'),
    (3, 'ORD-EMPTY', 10.00, '', 2, NULL);
```

Bộ dữ liệu có chủ đích:

| Id | Điều cần kiểm tra |
| --- | --- |
| 1 | Các trường tùy chọn là SQL NULL nhưng hàng có id rõ ràng |
| 2 | Priority bằng 0 phải được giữ là 0; thời gian được ánh xạ đúng |
| 3 | Note là chuỗi rỗng và khác null trong H2 của ví dụ |
| 99 | Không có hàng, khác hàng tồn tại nhưng có cột null |

Ngữ nghĩa chuỗi rỗng phụ thuộc hệ quản trị; không suy ra mọi database đều phân biệt nó với null theo cùng một cách như ví dụ H2.

## 4. Khai báo record và quy tắc dữ liệu

Tạo `OrderReadModel.java`:

```java
package com.example.readmodel;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record OrderReadModel(
    Long id,
    String code,
    BigDecimal total,
    String note,
    Integer priority,
    LocalDateTime paidAt
) {
    public OrderReadModel {
        if (id == null) {
            throw new IllegalArgumentException("id must not be null");
        }
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("code must not be blank");
        }
        if (total == null) {
            throw new IllegalArgumentException("total must not be null");
        }
        if (total.signum() < 0) {
            throw new IllegalArgumentException("total must not be negative");
        }
        if (priority != null && priority < 0) {
            throw new IllegalArgumentException("priority must not be negative");
        }
    }
}
```

Tạo `NullableFields.java`:

```java
package com.example.readmodel;

public record NullableFields(String note, Integer priority) {
}
```

Các component trong ví dụ đều là kiểu bất biến. Với record chứa collection hoặc object mutable, record chỉ giữ tham chiếu final; cần thiết kế sao chép/phòng vệ riêng nếu yêu cầu bất biến sâu.

Constructor của `OrderReadModel` là hàng rào kiểm tra hợp đồng kết quả. Nếu SQL vô tình trả null cho total, việc ánh xạ cần thất bại rõ ràng thay vì tạo một object sai trạng thái.

`priority` dùng `Integer` vì SQL NULL là giá trị hợp lệ của hợp đồng. Một `int` không có biểu diễn cho null; đổi sang primitive chỉ phù hợp khi nguồn dữ liệu và mapping bảo đảm không null hoặc có quy tắc chuyển đổi được yêu cầu rõ ràng.

## 5. Tạo Mapper cho các tình huống kiểm thử

Tạo `OrderMapper.java`:

```java
package com.example.readmodel;

import java.util.Optional;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderReadModel findById(@Param("id") long id);

    Optional<OrderReadModel> findOptionalById(@Param("id") long id);

    NullableFields findNullableFieldsById(@Param("id") long id);

    Integer findPriority(@Param("id") long id);

    int findPriorityAsPrimitive(@Param("id") long id);

    OrderReadModel findWithNullTotal(@Param("id") long id);
}
```

Một số method chỉ nhằm chứng minh hành vi:

- `findPriorityAsPrimitive` cố ý có hợp đồng không phù hợp với cột nullable.
- `findWithNullTotal` cố ý làm SQL trả null cho trường bắt buộc.
- `findNullableFieldsById` dùng để kiểm tra một hàng toàn null trong projection.

Không đưa các method thử lỗi này vào API nghiệp vụ thật mà không có mục đích tương ứng.

`Optional<OrderReadModel>` biểu diễn sự có/không của kết quả method Mapper. Nó không tự biến các component nullable bên trong record thành `Optional` và không giải quyết mọi trường hợp một hàng được ánh xạ thành null.

## 6. Constructor resultMap tường minh

Tạo `mappers/OrderMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.readmodel.OrderMapper">
  <resultMap id="orderReadMap"
             type="com.example.readmodel.OrderReadModel"
             autoMapping="false">
    <constructor>
      <idArg column="id" javaType="java.lang.Long"/>
      <arg column="code" javaType="java.lang.String"/>
      <arg column="total" javaType="java.math.BigDecimal"/>
      <arg column="note" javaType="java.lang.String"/>
      <arg column="priority" javaType="java.lang.Integer"/>
      <arg column="paid_at" javaType="java.time.LocalDateTime"/>
    </constructor>
  </resultMap>

  <resultMap id="nullableFieldsMap"
             type="com.example.readmodel.NullableFields"
             autoMapping="false">
    <constructor>
      <arg column="note" javaType="java.lang.String"/>
      <arg column="priority" javaType="java.lang.Integer"/>
    </constructor>
  </resultMap>

  <sql id="orderColumns">
    id, code, total, note, priority, paid_at
  </sql>

  <select id="findById" resultMap="orderReadMap">
    SELECT <include refid="orderColumns"/>
    FROM order_read_source
    WHERE id = #{id}
  </select>

  <select id="findOptionalById" resultMap="orderReadMap">
    SELECT <include refid="orderColumns"/>
    FROM order_read_source
    WHERE id = #{id}
  </select>

  <select id="findNullableFieldsById" resultMap="nullableFieldsMap">
    SELECT note, priority
    FROM order_read_source
    WHERE id = #{id}
  </select>

  <select id="findPriority" resultType="java.lang.Integer">
    SELECT priority
    FROM order_read_source
    WHERE id = #{id}
  </select>

  <select id="findPriorityAsPrimitive" resultType="java.lang.Integer">
    SELECT priority
    FROM order_read_source
    WHERE id = #{id}
  </select>

  <select id="findWithNullTotal" resultMap="orderReadMap">
    SELECT id,
           code,
           CAST(NULL AS DECIMAL(12, 2)) AS total,
           note,
           priority,
           paid_at
    FROM order_read_source
    WHERE id = #{id}
  </select>
</mapper>
```

### 6.1. Thứ tự và kiểu phải khớp constructor

Trong ví dụ, các argument theo đúng thứ tự canonical constructor của record:

```text
Long, String, BigDecimal, String, Integer, LocalDateTime
```

Mapping không dựa vào setter hoặc tự đoán constructor từ thứ tự cột. Các `column` chỉ rõ nhãn cột dùng cho từng argument, còn `javaType` chỉ rõ kiểu cần tạo.

Nếu đổi component hoặc constructor, cập nhật mapping tương ứng. `Long` và `long` là các kiểu khác nhau khi đối chiếu chữ ký constructor; không xem primitive và wrapper là có thể thay tùy ý trong cấu hình reflection.

### 6.2. Built-in TypeHandler xử lý kiểu chuẩn

MyBatis đã có các handler cho các kiểu chuẩn trong ví dụ. Handler đọc số nullable cần giữ khác biệt giữa SQL NULL và 0; với JDBC primitive getter, việc kiểm tra `wasNull()` là một phần quan trọng của phép đọc đó.

Không cần viết handler riêng chỉ để `Integer` nhận null. Với kiểu domain tùy chỉnh, cần thiết kế handler tương ứng và kiểm tra null theo hợp đồng của kiểu đó.

### 6.3. Constructor vẫn kiểm tra dữ liệu từ SQL

Ràng buộc `NOT NULL` ở bảng không bảo đảm mọi biểu thức SELECT đều không null. `CAST(NULL ...) AS total` là một ví dụ; `LEFT JOIN`, CASE hoặc phép tính cũng có thể tạo null.

Việc constructor từ chối null cho total là hành vi mong muốn. Lỗi được MyBatis bọc qua các tầng phản chiếu/query, nên khi chẩn đoán cần đọc nguyên nhân sâu nhất.

## 7. Cấu hình hai chế độ cho thí nghiệm hàng toàn null

Tạo `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <settings>
    <setting name="returnInstanceForEmptyRow" value="${returnEmpty}"/>
  </settings>

  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:immutable_read;DB_CLOSE_DELAY=-1"/>
        <property name="username" value="sa"/>
        <property name="password" value=""/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mappers/OrderMapper.xml"/>
  </mappers>
</configuration>
```

Chương trình sẽ tạo hai factory riêng, truyền `returnEmpty=false` và `true` khi build. Cả hai dùng cùng database H2 trong bộ nhớ để đối chiếu một bộ dữ liệu, nhưng không thay setting trên một factory đang phục vụ truy vấn.

`returnInstanceForEmptyRow` liên quan một hàng đã được đọc mà mọi giá trị ánh xạ đều null. Nó không tạo một hàng mới khi SQL không trả hàng nào và không tự thay null bằng giá trị mặc định.

Đây là setting phạm vi cấu hình, có thể ảnh hưởng các resultMap khác. Thí nghiệm giúp hiểu hành vi; không có nghĩa nên bật toàn cục để chữa mọi vấn đề null.

## 8. Chương trình kiểm tra

Tạo `Main.java`:

```java
package com.example.readmodel;

import java.io.Reader;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.time.LocalDateTime;
import java.util.Properties;

import javax.sql.DataSource;

import org.apache.ibatis.binding.BindingException;
import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.exceptions.PersistenceException;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.jdbc.ScriptRunner;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws Exception {
        Resources.setCharset(StandardCharsets.UTF_8);
        SqlSessionFactory defaultFactory = buildFactory(false);
        SqlSessionFactory returnEmptyFactory = buildFactory(true);
        try {
            initializeSchema(dataSource(defaultFactory));
            verifyModelContract(defaultFactory);
            verifyAllNullProjection(defaultFactory, returnEmptyFactory);
            System.out.println("Immutable/null mapping: OK");
        } finally {
            closePool(defaultFactory);
            closePool(returnEmptyFactory);
        }
    }

    private static SqlSessionFactory buildFactory(boolean returnEmpty)
            throws Exception {
        Properties properties = new Properties();
        properties.setProperty("returnEmpty", Boolean.toString(returnEmpty));
        try (Reader reader =
                Resources.getResourceAsReader("mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder().build(reader, properties);
        }
    }

    private static DataSource dataSource(SqlSessionFactory factory) {
        return factory.getConfiguration().getEnvironment().getDataSource();
    }

    private static void closePool(SqlSessionFactory factory) {
        DataSource source = dataSource(factory);
        if (source instanceof PooledDataSource pooled) {
            pooled.forceCloseAll();
        }
    }

    private static void initializeSchema(DataSource source) throws Exception {
        try (Connection connection = source.getConnection();
             Reader reader = Resources.getResourceAsReader("schema.sql")) {
            ScriptRunner runner = new ScriptRunner(connection);
            runner.setAutoCommit(true);
            runner.setStopOnError(true);
            runner.setLogWriter(null);
            runner.runScript(reader);
        }
    }

    private static void verifyModelContract(SqlSessionFactory factory) {
        try (SqlSession session = factory.openSession()) {
            OrderMapper mapper = session.getMapper(OrderMapper.class);

            OrderReadModel first = mapper.findById(1L);
            check(first != null, "Existing row must produce a model");
            check(first.id().equals(1L), "Wrong id");
            check(first.note() == null, "SQL NULL note was changed");
            check(first.priority() == null, "SQL NULL priority became zero");
            check(first.paidAt() == null, "SQL NULL time was changed");
            check(
                first.total().compareTo(new BigDecimal("0.00")) == 0,
                "Zero total must remain a value"
            );

            OrderReadModel paid = mapper.findById(2L);
            check(paid.priority().equals(0), "Priority zero became null");
            check("Leave at door".equals(paid.note()), "Wrong note");
            check(
                paid.paidAt().equals(LocalDateTime.of(2026, 11, 20, 10, 30)),
                "Wrong LocalDateTime mapping"
            );

            OrderReadModel emptyText = mapper.findById(3L);
            check(emptyText.note() != null, "Empty text became null");
            check(emptyText.note().isEmpty(), "Empty text was changed");

            check(mapper.findById(99L) == null, "Missing row must be null");
            check(mapper.findOptionalById(1L).isPresent(), "Optional lost row");
            check(mapper.findOptionalById(99L).isEmpty(), "Optional invented row");

            check(mapper.findPriority(1L) == null, "Nullable scalar changed");
            check(mapper.findPriority(2L).equals(0), "Scalar zero changed");
            verifyPrimitiveNullFailure(mapper);
            verifyRequiredValueFailure(mapper);
        }
    }

    private static void verifyPrimitiveNullFailure(OrderMapper mapper) {
        try {
            mapper.findPriorityAsPrimitive(1L);
            throw new IllegalStateException("Primitive return accepted SQL NULL");
        } catch (BindingException expected) {
            // Mapper method cannot return null as an int.
        }
    }

    private static void verifyRequiredValueFailure(OrderMapper mapper) {
        try {
            mapper.findWithNullTotal(2L);
            throw new IllegalStateException("Required total accepted SQL NULL");
        } catch (PersistenceException failure) {
            Throwable root = failure;
            while (root.getCause() != null) {
                root = root.getCause();
            }
            check(
                root instanceof IllegalArgumentException,
                "Expected the record constructor to reject the value"
            );
            check(
                "total must not be null".equals(root.getMessage()),
                "Unexpected constructor validation failure"
            );
        }
    }

    private static void verifyAllNullProjection(
            SqlSessionFactory defaultFactory,
            SqlSessionFactory returnEmptyFactory) {
        try (SqlSession session = defaultFactory.openSession()) {
            OrderMapper mapper = session.getMapper(OrderMapper.class);
            check(
                mapper.findNullableFieldsById(1L) == null,
                "Default all-null projection behavior changed"
            );
        }

        try (SqlSession session = returnEmptyFactory.openSession()) {
            OrderMapper mapper = session.getMapper(OrderMapper.class);
            NullableFields fields = mapper.findNullableFieldsById(1L);
            check(fields != null, "Expected an instance for an all-null row");
            check(fields.note() == null, "Note must stay null");
            check(fields.priority() == null, "Priority must stay null");
            check(
                mapper.findNullableFieldsById(99L) == null,
                "The setting must not invent a missing row"
            );
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }
}
```

Chạy từ thư mục POM, ví dụ PowerShell:

```powershell
mvn compile org.codehaus.mojo:exec-maven-plugin:3.3.0:java "-Dexec.mainClass=com.example.readmodel.Main"
```

Khi các kiểm tra đạt, chương trình in:

```text
Immutable/null mapping: OK
```

Bộ kiểm tra cố ý gọi hai tình huống lỗi rồi xác nhận loại lỗi/nguyên nhân mong đợi. Không nên bắt chung mọi exception và coi đó là kiểm thử thành công, vì thiếu tài nguyên hoặc sai SQL cũng có thể làm test ném lỗi.

## 9. Diễn giải kết quả null một cách chính xác

| Truy vấn/tình huống | Kết quả mong đợi |
| --- | --- |
| Full model của id 1 | Object có id và các component tùy chọn null |
| Full model của id 2 | Priority là 0, thời gian và note có giá trị |
| Full model của id 3 | Note là chuỗi rỗng theo H2 của ví dụ |
| Full model của id 99 | Không có hàng nên trả null hoặc Optional rỗng |
| Scalar priority của id 1 | `Integer` null |
| Scalar priority của id 2 | `Integer` bằng 0 |
| Scalar priority null nhưng method trả `int` | Lỗi binding, không tự đổi thành 0 |
| Projection note/priority đều null, setting false | Có thể được trả thành null theo đường mapping đã kiểm tra |
| Cùng projection, setting true | Tạo `NullableFields(null, null)` |
| Không có hàng, setting true | Vẫn không có object |
| Full model có total bị SQL biến thành null | Constructor từ chối dữ liệu |

### Giữ cột định danh khi cần phân biệt sự tồn tại

`OrderReadModel` có id không null nên một hàng tồn tại không bị nhầm chỉ vì các trường tùy chọn đều null.

Nếu projection chỉ chọn các cột nullable, kết quả null mặc định có thể không cho biết đó là không có hàng hay một hàng toàn null. Khi sự phân biệt này quan trọng, đưa một khóa/sentinel không null vào projection hoặc chọn một cấu trúc truy vấn và cấu hình có hợp đồng rõ ràng.

Bọc kết quả trong `Optional` không tạo thêm thông tin đã mất: một giá trị result null vẫn trở thành Optional rỗng.

## 10. Những cách sửa dễ làm mất ý nghĩa dữ liệu

### 10.1. Dùng COALESCE cho mọi cột nullable

```sql
SELECT COALESCE(priority, 0) AS priority
FROM order_read_source
```

Câu này hợp lệ nếu nghiệp vụ định nghĩa chưa có priority tương đương priority 0. Trong bộ ví dụ, hai trạng thái đó khác nhau nên phép đổi làm mất thông tin.

Tương tự, đổi note null thành chuỗi rỗng hoặc paidAt null thành một ngày cố định cần có yêu cầu nghiệp vụ rõ ràng.

### 10.2. Bật setting toàn cục để chữa một DTO

`returnInstanceForEmptyRow` tác động đến cách xử lý hàng toàn null trong phạm vi cấu hình, có thể ảnh hưởng các mapping lồng khác. Nó không sửa constructor sai kiểu hoặc tự đáp ứng điều kiện non-null trong domain.

`callSettersOnNulls` thuộc cơ chế gán giá trị qua setter/map phù hợp; record không có setter. Thay setting này không phải cách sửa constructor mapping cho record.

### 10.3. Thêm constructor rỗng cho mô hình bất biến

Record có canonical constructor; mục tiêu là ánh xạ qua constructor đó. Chuyển sang đối tượng mutable chỉ để tránh lỗi có thể làm mất hàng rào kiểm tra trạng thái.

Trước tiên đối chiếu thứ tự, kiểu argument, nhãn cột và TypeHandler. Lỗi dữ liệu do constructor phát hiện cần được xử lý như lỗi hợp đồng dữ liệu, không phải một lý do bỏ validation.

### 10.4. Dùng Optional làm component mà không có mapping tương ứng

Việc MyBatis hỗ trợ method trả `Optional<OrderReadModel>` không có nghĩa một constructor argument `Optional<String>` sẽ tự được tạo từ cột VARCHAR.

Với read model của bài, component nullable dùng kiểu Java thông thường và hợp đồng null rõ ràng. Nếu chọn biểu diễn Optional bên trong model, cần một chiến lược chuyển đổi/ánh xạ được kiểm tra riêng.

## 11. Mở rộng bộ kiểm thử

Khi chuyển bài sang database thật hoặc thêm kiểu tùy chỉnh, kiểm tra thêm:

- SQL NULL ở mỗi component cho phép null.
- Giá trị 0, chuỗi rỗng và giá trị biên vẫn khác null nếu database/hợp đồng yêu cầu.
- Constructor từ chối các trường bắt buộc bị null do JOIN hoặc biểu thức SQL.
- `LEFT JOIN` không có đối tượng con được ánh xạ thành quan hệ vắng mặt đúng.
- TypeHandler tùy chỉnh kiểm tra `wasNull()` khi dùng JDBC getter nguyên thủy.
- Precision/scale của decimal và precision/timezone của dữ liệu thời gian.
- Sự khác biệt khi query không có hàng và khi có hàng nhưng projection toàn null.
- Hành vi cùng cấu hình, driver và artifact được triển khai.

Với mô hình có collection hoặc nested object, kiểm tra riêng việc object con vắng mặt và collection rỗng. Bật tạo instance cho hàng toàn null có thể làm hợp đồng lồng thay đổi, nên cần dữ liệu test đại diện cho các trường hợp đó.

Bài hoàn tất khi model bất biến được tạo qua đúng constructor, null giữ đúng ý nghĩa và kiểm thử phân biệt được giá trị cụ thể, giá trị vắng mặt và hàng không tồn tại. Những phân biệt này giúp tránh các lỗi đọc dữ liệu im lặng dù truy vấn không báo exception.