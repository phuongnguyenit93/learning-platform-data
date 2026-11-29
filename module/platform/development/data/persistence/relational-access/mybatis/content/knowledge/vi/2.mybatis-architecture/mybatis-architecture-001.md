# Vai trò của Configuration trong cấu hình lúc chạy

## 1. Configuration nằm ở đâu trong kiến trúc MyBatis?

Khi ứng dụng Java gọi một phương thức Mapper, MyBatis cần biết SQL tương ứng, cách chuyển tham số sang JDBC, cách dựng đối tượng từ `ResultSet`, cơ chế giao dịch và các quy tắc cache. Những thông tin này được tập hợp trong đối tượng `org.apache.ibatis.session.Configuration`.

Trong chương **Kiến trúc** của module **MYBATIS**, có thể hiểu `Configuration` là trung tâm lưu giữ cấu hình và siêu dữ liệu mà MyBatis dùng khi thực thi. Nó giúp ứng dụng chủ động viết SQL nhưng vẫn áp dụng nhất quán các quy tắc ánh xạ, xử lý kiểu và tạo thành phần thực thi.

`Configuration` không phải kết nối cơ sở dữ liệu, không phải một phiên giao dịch và cũng không phải nơi lưu tham số riêng của từng lời gọi. Một cấu hình thường được xây dựng lúc ứng dụng khởi động, sau đó được nhiều phiên sử dụng chung trong suốt vòng đời của `SqlSessionFactory`.

```mermaid
flowchart TD
    A[XML, Java và cấu hình tích hợp] --> B[Configuration]
    B --> C[SqlSessionFactory]
    C --> D[SqlSession cho một đơn vị công việc]
    D --> E[Mapper proxy]
    E --> F[Tra cứu MappedStatement]
    F --> G[Executor và các bộ xử lý JDBC]
    G --> H[Cơ sở dữ liệu]
    B -. cung cấp thiết lập và registry .-> F
    B -. tạo hoặc cấu hình thành phần .-> G
```

Sơ đồ thể hiện quan hệ sử dụng; không có nghĩa mỗi lần mở `SqlSession` sẽ sao chép toàn bộ `Configuration`. Trong cách dùng thông thường, các phiên từ cùng factory tham chiếu cùng cấu hình.

## 2. Phân biệt các đối tượng có tên gần nhau

| Thành phần | Trách nhiệm chính | Vòng đời thông thường |
| --- | --- | --- |
| File `mybatis-config.xml` | Một nguồn khai báo cấu hình | Được đọc khi dựng factory |
| `Configuration` | Giữ thiết lập, registry và siêu dữ liệu đã được nạp | Gắn với factory, thường tồn tại cùng ứng dụng |
| `SqlSessionFactoryBuilder` | Đọc đầu vào và xây dựng factory | Dùng trong giai đoạn khởi tạo |
| `SqlSessionFactory` | Mở phiên dựa trên cấu hình đã dựng | Dùng chung, thường có một instance cho mỗi cấu hình truy cập dữ liệu |
| `SqlSession` | Thực hiện thao tác dữ liệu trong một phiên | Ngắn hạn; không chia sẻ đồng thời giữa các luồng |
| `MappedStatement` | Mô tả một câu lệnh MyBatis đã đăng ký | Nằm trong cấu hình và được tái sử dụng |
| `BoundSql` | SQL và thông tin liên kết tham số cho một lần chuẩn bị thực thi | Gắn với ngữ cảnh thực thi cụ thể |

Điểm cần giữ rõ: `MappedStatement` mô tả câu lệnh, còn giá trị tham số và kết quả của một request không được ghi vào đó như trạng thái dùng chung. Với SQL động, `MappedStatement` có thể giữ một `SqlSource` để tạo `BoundSql` khác nhau theo tham số từng lần gọi.

## 3. Configuration chứa những gì?

### 3.1. Thiết lập điều khiển hành vi

Các thiết lập quyết định nhiều hành vi mặc định của MyBatis, chẳng hạn:

- `mapUnderscoreToCamelCase`: hỗ trợ ánh xạ tự động tên cột như `display_name` sang thuộc tính `displayName`.
- `defaultStatementTimeout`: đặt thời gian chờ mặc định cho JDBC statement, tính bằng giây.
- `defaultFetchSize`: cung cấp gợi ý fetch size cho driver.
- `defaultExecutorType`: chọn loại executor mặc định như `SIMPLE`, `REUSE` hoặc `BATCH`.
- `localCacheScope`: xác định phạm vi cache cục bộ của phiên, thường là `SESSION` hoặc `STATEMENT`.
- `cacheEnabled`: bật hoặc tắt việc sử dụng cơ chế cache cấp hai đã được cấu hình.

Các thiết lập này có phạm vi và điều kiện áp dụng riêng. Ví dụ, `cacheEnabled=true` không tự tạo cache cấp hai cho mọi Mapper; namespace vẫn cần khai báo cache hoặc tham chiếu cache phù hợp. `defaultFetchSize` là gợi ý dành cho driver, không phải cam kết mỗi lần chỉ có đúng từng đó hàng trong bộ nhớ.

Giá trị mặc định cũng không phải lúc nào thắng. Một khai báo cụ thể trên câu lệnh có thể thay giá trị mặc định cho câu lệnh đó; khi mở phiên, ứng dụng cũng có thể chỉ định loại executor thay cho `defaultExecutorType`.

### 3.2. Siêu dữ liệu về SQL và ánh xạ

`Configuration` quản lý các cấu trúc đã được đọc từ Mapper XML hoặc annotation:

| Dữ liệu | Ý nghĩa |
| --- | --- |
| `MappedStatement` | Câu lệnh được định danh, gồm loại lệnh, nguồn SQL, cấu hình tham số, kết quả và các thuộc tính thực thi |
| `ResultMap` | Quy tắc ánh xạ kết quả về đối tượng, bao gồm ánh xạ tường minh và cấu trúc kết quả phức tạp |
| SQL fragment | Các đoạn `<sql>` có thể dùng lại qua `<include>` khi xây dựng câu lệnh |
| Cache và tham chiếu cache | Thông tin cache dùng chung theo namespace khi được khai báo |

Các cấu trúc này giúp MyBatis không phải đọc lại file Mapper XML cho từng lời gọi. Tuy nhiên, “đã nạp Mapper” không đồng nghĩa mọi chuỗi SQL động đều được cố định từ lúc khởi động: các nhánh `<if>`, `<choose>` hay `<foreach>` vẫn có thể được xử lý theo đầu vào lúc chạy.

### 3.3. Các registry mở rộng

Một registry là nơi đăng ký và tra cứu thành phần theo kiểu hoặc định danh. Những registry quan trọng gồm:

- **MapperRegistry**: quản lý các interface Mapper đã đăng ký và hỗ trợ tạo proxy cho phiên hiện tại.
- **TypeAliasRegistry**: ánh xạ tên rút gọn trong khai báo sang lớp Java.
- **TypeHandlerRegistry**: chọn bộ xử lý chuyển đổi giữa kiểu Java và JDBC khi gán tham số hoặc đọc kết quả.

Ví dụ, khai báo alias `Account` giúp XML ngắn hơn. Alias không tự quyết định một hàng dữ liệu phải ánh xạ vào thuộc tính nào. Nhiệm vụ đó thuộc về `resultMap`, ánh xạ tự động và cơ chế xử lý kết quả.

Tương tự, đăng ký Mapper chỉ giải quyết phần nhận diện interface và tạo proxy. Phương thức Mapper vẫn cần có câu lệnh hợp lệ từ XML, annotation hoặc cơ chế cung cấp SQL tương ứng.

### 3.4. Environment và các thành phần hỗ trợ

Trong cách tích hợp MyBatis thuần, `Configuration` giữ `Environment` được chọn. `Environment` kết hợp một `DataSource` và một `TransactionFactory`, cùng định danh môi trường.

Các thành phần khác có thể được cấu hình gồm:

- `ObjectFactory` để tạo đối tượng kết quả.
- `ObjectWrapperFactory` và `ReflectorFactory` để hỗ trợ truy cập thuộc tính, phản chiếu.
- Chuỗi interceptor để bổ sung hành vi tại các điểm mở rộng được MyBatis hỗ trợ.
- `LanguageDriver` để xử lý cách biểu diễn và dựng SQL.
- `databaseId` để hỗ trợ chọn câu lệnh theo hệ quản trị cơ sở dữ liệu khi có cấu hình phù hợp.

`Configuration` tập hợp các thành phần này để pipeline thực thi sử dụng. Nó không thay thế trách nhiệm của pool kết nối, JDBC driver hoặc transaction manager bên ngoài.

## 4. Từ khai báo đến cấu hình có thể sử dụng

Một luồng khởi tạo thông thường với XML gồm các bước:

1. Ứng dụng đọc `mybatis-config.xml` và có thể truyền thêm `Properties`.
2. Bộ dựng cấu hình phân tích các thiết lập, môi trường, alias, TypeHandler, plugin và Mapper.
3. Các Mapper được nạp; câu lệnh và ánh xạ được đăng ký vào `Configuration`.
4. MyBatis xây dựng `SqlSessionFactory` từ cấu hình đó.
5. Ứng dụng dùng factory để mở các phiên khi có công việc truy cập dữ liệu.

Một số tham chiếu trong Mapper có thể cần được giải quyết sau khi các thành phần liên quan được nạp. Vì vậy, không nên coi riêng việc đọc xong một đoạn XML là bằng chứng rằng mọi phương thức Mapper đều đã sẵn sàng thực thi. Cũng không nên suy ra rằng factory dựng thành công nghĩa là SQL đã được chạy thử trên cơ sở dữ liệu: MyBatis không tự thực thi mọi câu lệnh nghiệp vụ ở bước khởi tạo.

### Ví dụ cấu hình XML

Ví dụ sau giả định các lớp `com.example.persistence.AccountMapper` và `com.example.domain.Account` đã tồn tại. Thông tin kết nối được truyền từ môi trường chạy, không ghi mật khẩu thật vào bài học.

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <properties>
    <property name="jdbc.driver" value="org.postgresql.Driver"/>
  </properties>

  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
    <setting name="defaultStatementTimeout" value="5"/>
    <setting name="localCacheScope" value="SESSION"/>
  </settings>

  <typeAliases>
    <typeAlias alias="Account" type="com.example.domain.Account"/>
  </typeAliases>

  <environments default="development">
    <environment id="development">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="${jdbc.driver}"/>
        <property name="url" value="${jdbc.url}"/>
        <property name="username" value="${jdbc.username}"/>
        <property name="password" value="${jdbc.password}"/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/AccountMapper.xml"/>
  </mappers>
</configuration>
```

Thứ tự các nhóm phần tử trong XML cấu hình có ý nghĩa; ví dụ đặt `settings` trước `typeAliases` và `mappers` sau `environments`. Không nên tùy ý đảo vị trí theo sở thích trình bày.

Mã khởi tạo dưới đây là phần thân phương thức Java; các biến môi trường cần được kiểm tra đầy đủ trong mã khởi động của ứng dụng:

```java
Properties variables = new Properties();
variables.setProperty("jdbc.url", System.getenv("APP_JDBC_URL"));
variables.setProperty("jdbc.username", System.getenv("APP_JDBC_USERNAME"));
variables.setProperty("jdbc.password", System.getenv("APP_JDBC_PASSWORD"));

SqlSessionFactory factory;
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    factory = new SqlSessionFactoryBuilder()
        .build(reader, "development", variables);
}

Configuration configuration = factory.getConfiguration();
```

Các lớp MyBatis trong đoạn mã thuộc `org.apache.ibatis.io.Resources` và `org.apache.ibatis.session.*`; `Reader` thuộc `java.io`, `Properties` thuộc `java.util`.

Nếu một property trùng tên xuất hiện ở nhiều nguồn của cơ chế `<properties>`, giá trị khai báo trực tiếp trong `<properties>` được đọc trước, nguồn `resource` hoặc `url` được áp dụng tiếp, và `Properties` truyền vào builder được áp dụng sau cùng. Quy tắc này giải thích cách thay giá trị theo môi trường ở giai đoạn dựng cấu hình; nó không có nghĩa sửa một biến môi trường sau khởi động sẽ tự cập nhật factory đang chạy.

## 5. Configuration tham gia một lời gọi Mapper như thế nào?

Giả sử ứng dụng có bảng:

```sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);
```

Đối tượng Java dùng trong ví dụ là một JavaBean có constructor không tham số, getter và setter cho hai thuộc tính:

```java
package com.example.domain;

public class Account {
    private Long id;
    private String displayName;

    public Account() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

Interface Mapper:

```java
package com.example.persistence;

import com.example.domain.Account;
import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    Account findById(@Param("id") long id);
}
```

File `mapper/AccountMapper.xml` tương ứng:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.AccountMapper">
  <resultMap id="accountResult" type="Account">
    <id property="id" column="id"/>
    <result property="displayName" column="display_name"/>
  </resultMap>

  <select id="findById"
          resultMap="accountResult"
          timeout="3">
    SELECT id, display_name
    FROM account
    WHERE id = #{id}
  </select>
</mapper>
```

Ở đây sử dụng `resultMap` tường minh để thấy rõ siêu dữ liệu ánh xạ. Quy tắc `display_name → displayName` trong ví dụ không phụ thuộc vào `mapUnderscoreToCamelCase`, vì đã có khai báo `<result>` cụ thể.

Khi mã ứng dụng gọi:

```java
try (SqlSession session = factory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    Account account = mapper.findById(42L);
    System.out.println(account == null ? "Không tìm thấy" : account.getDisplayName());
}
```

MyBatis xử lý theo những ý chính sau:

1. `SqlSession` dùng registry trong cấu hình để lấy Mapper proxy cho interface đã đăng ký.
2. Lời gọi `findById` được liên hệ với statement có định danh đầy đủ `com.example.persistence.AccountMapper.findById`.
3. Statement cung cấp nguồn SQL và `resultMap`; tham số của lời gọi được dùng để dựng `BoundSql` và thông tin liên kết tham số.
4. Executor và các handler phối hợp với JDBC để chuẩn bị, gán tham số, thực thi và đọc kết quả.
5. `TypeHandler` phù hợp hỗ trợ chuyển dữ liệu JDBC; `ResultMap` hướng dẫn đưa các giá trị vào `Account`.

Trong câu lệnh này, `timeout="3"` là cấu hình cụ thể của statement và thay cho mặc định `5` giây. Việc dừng truy vấn trên thực tế vẫn phụ thuộc khả năng của JDBC driver và hệ quản trị; statement timeout không tương đương thời hạn tuyệt đối cho toàn bộ HTTP request.

Cú pháp `#{id}` tạo vị trí liên kết tham số. Nó khác với `${...}` trong cấu hình XML ở phần trước: ở đó `${jdbc.url}` là biến dùng khi đọc cấu hình. Không dùng phép chèn chuỗi `${...}` trong SQL để thay giá trị đầu vào tùy ý của người dùng.

## 6. Configuration tạo và kết nối các thành phần thực thi

`Configuration` không chỉ là tập hợp các cặp khóa–giá trị. Nó còn cung cấp các phương thức tạo thành phần nội bộ dựa trên thiết lập đang giữ, chẳng hạn `newExecutor`, `newStatementHandler`, `newParameterHandler` và `newResultSetHandler`.

| Thành phần | Công việc tại thời điểm thực thi |
| --- | --- |
| `Executor` | Điều phối truy vấn, cập nhật và các công việc liên quan đến thực thi, cache, batch |
| `StatementHandler` | Chuẩn bị và vận hành JDBC statement |
| `ParameterHandler` | Gán giá trị tham số cho JDBC statement |
| `ResultSetHandler` | Đọc kết quả JDBC và tạo kết quả Java |

Trong luồng mặc định, cấu hình loại executor quyết định chọn `SIMPLE`, `REUSE` hoặc `BATCH`. Các lớp bổ sung như cơ chế cache và plugin có thể tham gia theo cấu hình. Các interceptor được áp dụng tại những điểm mở rộng MyBatis hỗ trợ, không phải tùy ý chặn mọi lời gọi Java trong ứng dụng.

Ví dụ, chọn executor `BATCH` thay đổi cách gom các thao tác cập nhật và thời điểm gửi chúng xuống JDBC. Nó không tự biến mọi truy vấn thành một câu SQL hàng loạt và cũng không tự xác lập ranh giới commit cho nghiệp vụ. Muốn dùng batch đúng vẫn phải hiểu vòng đời phiên, flush và giao dịch.

Không nên tự gọi các phương thức tạo handler nói trên trong mã nghiệp vụ thông thường. Biết chúng tồn tại giúp giải thích vì sao một thay đổi tại `Configuration`, chẳng hạn thêm plugin trước khi dựng factory, có thể ảnh hưởng các thành phần thực thi được tạo về sau.

## 7. Những trạng thái không thuộc Configuration

### 7.1. Kết nối và giao dịch của từng phiên

`Environment` cung cấp cách lấy kết nối và tạo đối tượng giao dịch, nhưng không có nghĩa mọi phiên dùng chung một kết nối hoặc một giao dịch đang mở.

Trong cách dùng MyBatis thuần:

```java
try (SqlSession session = factory.openSession(false)) {
    // Gọi các thao tác ghi thông qua Mapper của session này.
    // Nếu đơn vị công việc thành công:
    session.commit();
}
```

`false` thể hiện không bật auto-commit cho phiên mở theo cách này. Khi thực tế có thao tác ghi, ứng dụng phải kiểm soát commit/rollback theo đơn vị công việc. Một cờ trong `Configuration` không thể thay thế quyết định “những thao tác nào phải thành công cùng nhau”.

Khi tích hợp Spring, transaction manager và phạm vi `@Transactional` của Spring chi phối giao dịch theo cấu hình tích hợp. Không đưa cách tự mở phiên và tự commit của MyBatis thuần vào service Spring một cách máy móc.

### 7.2. Local cache và cache cấp hai

`localCacheScope` nằm trong `Configuration`, còn dữ liệu local cache thuộc executor của phiên. Vì vậy, hai `SqlSession` có thể chia sẻ cấu hình nhưng không chia sẻ local cache như cùng một phiên.

Cache cấp hai được cấu hình theo namespace có thể được nhiều phiên sử dụng theo cơ chế của MyBatis. Không nên diễn giải `cacheEnabled=true` thành “mọi kết quả luôn mới” hoặc “mọi truy vấn đều được cache”. Khả năng dùng cache còn phụ thuộc khai báo Mapper, thuộc tính statement, giao dịch và các điều kiện của cơ chế cache.

### 7.3. Tham số, SQL động và kết quả của request

Các giá trị như `id=42`, danh sách điều kiện tìm kiếm hay đối tượng `Account` trả về thuộc lời gọi cụ thể. Không lưu chúng vào interceptor dùng chung hoặc thành phần nằm trong cấu hình dưới dạng trường mutable không được bảo vệ.

Một plugin có thể được dùng bởi nhiều phiên. Nếu plugin lưu `currentUserId` vào biến instance để dùng cho một request, request khác có thể ghi đè giá trị đó. Thiết kế mở rộng phải tôn trọng phạm vi và tính đồng thời của đối tượng được dùng chung.

## 8. Khởi tạo bằng Java khi không dùng XML cấu hình

Có thể tạo `Configuration` bằng Java và đưa nó vào builder. Ví dụ dưới đây giả định `dataSource` đã được ứng dụng tạo và có vòng đời được quản lý:

```java
import javax.sql.DataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class MyBatisFactoryProvider {
    private MyBatisFactoryProvider() {
    }

    public static SqlSessionFactory create(DataSource dataSource) {
        Environment environment = new Environment(
            "application",
            new JdbcTransactionFactory(),
            dataSource
        );

        Configuration configuration = new Configuration(environment);
        configuration.setMapUnderscoreToCamelCase(true);
        configuration.setDefaultStatementTimeout(5);
        configuration.setDefaultExecutorType(ExecutorType.SIMPLE);
        configuration.addMapper(HealthMapper.class);

        return new SqlSessionFactoryBuilder().build(configuration);
    }
}
```

Để ví dụ tự rõ về nguồn SQL, `HealthMapper` dùng annotation và đặt trong cùng package với lớp trên:

```java
import org.apache.ibatis.annotations.Select;

public interface HealthMapper {
    @Select("SELECT 1")
    int ping();
}
```

`SELECT 1` phù hợp với PostgreSQL trong ngữ cảnh ví dụ; nếu dùng hệ quản trị khác, cần chọn SQL kiểm tra kết nối phù hợp.

Với Mapper dùng XML thay vì annotation, cần bảo đảm tài nguyên XML tương ứng được nạp theo cách đăng ký đã chọn. Không nên cho rằng mọi đường dẫn XML tùy ý trong classpath đều được tự tìm thấy chỉ vì có lời gọi `addMapper`.

Cách dựng bằng Java và cách dựng bằng XML cùng dẫn đến một mô hình cấu hình lúc chạy. Lựa chọn giữa chúng chủ yếu liên quan cách tổ chức và cung cấp khai báo, không tạo ra hai engine MyBatis khác nhau.

## 9. Dùng chung cấu hình nhưng tránh sửa tùy tiện lúc chạy

Các API setter và phương thức đăng ký khiến `Configuration` có thể thay đổi về mặt kỹ thuật. Tuy nhiên, thực hành thông thường là hoàn tất cấu hình trong giai đoạn bootstrap, rồi sử dụng ổn định khi phục vụ request.

Không có bảo đảm rằng thay một thiết lập trên đối tượng cấu hình đang được nhiều luồng dùng sẽ cập nhật đồng bộ mọi thành phần đã tạo. Ví dụ:

- Một executor đã được tạo không tự biến từ `SIMPLE` thành `BATCH` vì giá trị mặc định bị đổi.
- Statement, ánh xạ và tham chiếu cache đã nạp có quan hệ với nhau; thay một phần có thể để lại cấu trúc không nhất quán.
- Thêm hoặc sửa registry trong lúc các luồng khác đang tra cứu có thể gây rủi ro về vòng đời và tính đồng thời.
- Sửa file XML trên đĩa không mặc nhiên kích hoạt factory đọc lại tài nguyên.

`factory.getConfiguration()` trả về cấu hình mà factory đang sử dụng, không phải một bản sao độc lập để thử nghiệm các setter.

Nếu cần thay cấu hình ở mức lớn, cách dễ kiểm soát hơn thường là dựng một factory mới đã hoàn chỉnh, kiểm tra nó, rồi chuyển nơi sử dụng theo thiết kế vòng đời của ứng dụng. Khi thay cả `DataSource`, còn phải quản lý các phiên đang hoạt động và tài nguyên kết nối cũ. Đó là một quy trình vận hành riêng; `Configuration` không cung cấp sẵn cơ chế hot reload hoàn chỉnh.

Với nhiều cơ sở dữ liệu hoặc nhiều nhóm thiết lập độc lập, ứng dụng có thể có nhiều factory. Cần gắn đúng Mapper, data source và transaction manager cho từng nhóm để tránh chạy câu lệnh trên sai nơi.

## 10. Liên hệ với tích hợp Spring Boot

Trong ứng dụng Spring Boot dùng tích hợp MyBatis, framework thường tham gia dựng `SqlSessionFactory`, nạp Mapper và áp dụng các cấu hình của ứng dụng. Đối tượng MyBatis `Configuration` vẫn tồn tại bên dưới lớp tích hợp và vẫn đảm nhiệm vai trò đã mô tả.

Có thể hình dung các nguồn đầu vào gồm properties của ứng dụng, XML cấu hình nếu sử dụng, và mã tùy chỉnh cấu hình. Tên property, điểm mở rộng và thứ tự áp dụng cụ thể phụ thuộc phiên bản tích hợp đang dùng; không nên suy ra thứ tự ưu tiên từ quy tắc `<properties>` của MyBatis thuần.

Khi gặp một thuộc tính không có tác dụng, cần xác định:

1. Factory thực tế được Spring inject vào thành phần truy cập dữ liệu là factory nào.
2. Thiết lập cuối cùng đã có trong `Configuration` của factory đó hay chưa.
3. Statement có cấu hình cụ thể thay giá trị mặc định hay không.
4. Hành vi quan sát có phụ thuộc driver, transaction manager hoặc cache của phiên hay không.

Đọc đúng cấu hình đang dùng giúp tránh việc sửa một bean cấu hình trong khi Mapper lại thuộc một factory khác.

## 11. Quan sát và kiểm tra cấu hình đã dựng

Có thể kiểm tra một số điều kiện sau khi khởi tạo, trước khi nhận lưu lượng. Ví dụ dưới đây dùng cấu hình của factory XML có `AccountMapper` ở phần trước:

```java
Configuration configuration = factory.getConfiguration();
String statementId =
    "com.example.persistence.AccountMapper.findById";

if (!configuration.hasMapper(AccountMapper.class)) {
    throw new IllegalStateException("AccountMapper chưa được đăng ký");
}

if (!configuration.hasStatement(statementId)) {
    throw new IllegalStateException("Thiếu statement: " + statementId);
}

if (!configuration.isMapUnderscoreToCamelCase()) {
    throw new IllegalStateException("Thiếu thiết lập ánh xạ tên cột mong đợi");
}

Integer timeout = configuration
    .getMappedStatement(statementId)
    .getTimeout();

System.out.println("Statement timeout: " + timeout);
```

Với XML mẫu, timeout của statement là `3`. Việc kiểm tra này xác nhận siêu dữ liệu đăng ký và giá trị cấu hình, không chứng minh câu SQL chạy đúng trên schema thật. Một số thao tác tra cứu statement còn có thể kích hoạt việc hoàn tất các định nghĩa đang chờ giải quyết, nên lỗi nạp Mapper có thể xuất hiện tại thời điểm này.

Kiểm tra tích hợp cần bổ sung dữ liệu và truy vấn thật khi muốn chứng minh:

- Tên bảng, cột và cú pháp SQL tương thích cơ sở dữ liệu.
- Tham số được gán đúng và kết quả được ánh xạ đúng.
- TypeHandler tùy chỉnh xử lý được cả giá trị thông thường lẫn `NULL` theo yêu cầu.
- Commit, rollback, cache và batch có hành vi mong đợi trong vòng đời thực tế.

Khi ghi log chẩn đoán, chỉ xuất những giá trị cần thiết như tên statement, loại executor hoặc timeout. Không dump toàn bộ biến cấu hình nếu có thể chứa mật khẩu hay thông tin kết nối nhạy cảm.

## 12. Các nhầm lẫn thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Mỗi request phải tạo một Configuration.” | Thường dựng một cấu hình cho factory rồi tái sử dụng; mỗi đơn vị công việc dùng phiên thích hợp. |
| “Sửa XML là các request sau dùng ngay SQL mới.” | Factory đang chạy giữ cấu hình đã nạp; không có cơ chế đọc lại tự động trong mô hình thông thường. |
| “Bật camel case sẽ sửa được mọi lỗi ánh xạ.” | Thiết lập này hỗ trợ ánh xạ tự động; vẫn phải kiểm tra tên cột, kiểu Java, resultMap và cấu trúc kết quả. |
| “Đăng ký interface Mapper đồng nghĩa mọi phương thức có SQL.” | Mỗi phương thức cần câu lệnh tương ứng từ nguồn SQL hợp lệ. |
| “Configuration dùng chung nên SqlSession cũng dùng chung được.” | Phiên chứa trạng thái thực thi và không được chia sẻ đồng thời giữa các luồng. |
| “Bật cache là các truy vấn luôn dùng cache cấp hai.” | Cache cấp hai cần khai báo và còn phụ thuộc điều kiện thực thi của statement, phiên và giao dịch. |
| “Timeout mặc định bảo đảm request kết thúc trong đúng số giây đó.” | Đây là cấu hình statement ở tầng JDBC; thời gian toàn request còn có nhiều thành phần khác. |
| “Đổi defaultExecutorType sẽ đổi mọi phiên đang mở.” | Loại executor được chọn khi tạo thành phần thực thi; đối tượng đã tạo không tự đổi loại. |

## 13. Bài tập củng cố

### Bài tập 1: Phân loại phạm vi trạng thái

Xếp các mục sau vào nhóm cấu hình dùng chung hoặc trạng thái phiên/lời gọi: `ResultMap`, giá trị `id=42`, `TypeHandlerRegistry`, local cache, `Environment`, đối tượng `Account` vừa đọc.

**Gợi ý trả lời:** `ResultMap`, `TypeHandlerRegistry` và `Environment` thuộc cấu hình dùng chung. Giá trị `id`, local cache và kết quả `Account` thuộc lời gọi hoặc phiên tương ứng. Một TypeHandler tùy chỉnh cũng cần được thiết kế phù hợp với việc tái sử dụng, không giữ dữ liệu request trong biến instance.

### Bài tập 2: Giải thích timeout

Cấu hình toàn cục đặt `defaultStatementTimeout=5`, còn statement `findById` đặt `timeout=3`. Hãy giải thích giá trị nào được dùng và vì sao điều này không bảo đảm một request HTTP luôn kết thúc sau ba giây.

**Gợi ý trả lời:** statement có timeout riêng là ba giây. Request còn có thể mất thời gian chờ kết nối, xử lý trước/sau SQL hoặc gọi hệ thống khác; hiệu lực hủy truy vấn còn phụ thuộc tầng JDBC và cơ sở dữ liệu.

### Bài tập 3: Chẩn đoán Mapper bị thiếu

Factory đã dựng thành công nhưng gọi một phương thức Mapper báo không tìm thấy statement. Hãy kiểm tra theo thứ tự: factory đang dùng, interface có được đăng ký, XML có được nạp, namespace có khớp tên đầy đủ của interface, và `id` có khớp tên phương thức.

Mục tiêu là nối đúng lời gọi Java với siêu dữ liệu trong `Configuration`, thay vì thêm ngẫu nhiên các thiết lập không liên quan.

## 14. Các điểm cần ghi nhớ

`Configuration` là đầu mối cấu hình lúc chạy của MyBatis: nó giữ thiết lập, Mapper, statement, ánh xạ, registry và các thành phần mở rộng. `SqlSessionFactory` dùng cấu hình này để mở phiên; trong phiên, các thành phần thực thi tiếp tục dựa vào cấu hình để xử lý SQL và kết quả.

Một cấu hình ổn định giúp SQL do ứng dụng tự viết được thực thi với quy tắc ánh xạ và xử lý kiểu nhất quán. Cách sử dụng thông thường là cấu hình đầy đủ khi khởi động, dùng chung factory, quản lý phiên theo đơn vị công việc và kiểm tra riêng những hành vi cần cơ sở dữ liệu thật.