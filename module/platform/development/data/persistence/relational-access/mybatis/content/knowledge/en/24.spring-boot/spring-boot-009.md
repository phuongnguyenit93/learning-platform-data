# Đăng ký interceptor và thành phần tùy biến trong Spring

MyBatis Spring Boot starter có thể lấy các thành phần phù hợp từ Spring context và đưa chúng vào `SqlSessionFactory` được tự cấu hình. Nhờ đó, interceptor, TypeHandler và một số điểm tùy chỉnh có thể được khai báo bằng bean, có constructor injection và dùng chung cách quản lý cấu hình của ứng dụng.

Điều cần làm rõ là thành phần đó mở rộng MyBatis ở tầng nào, được đăng ký vào factory nào và có bị đăng ký lặp hay không. Một bean tồn tại trong Spring chưa đủ để kết luận mọi factory thủ công đều sử dụng nó.

## 1. Phân biệt các điểm mở rộng

| Thành phần | Vai trò |
|---|---|
| `org.apache.ibatis.plugin.Interceptor` | Chặn các phương thức hỗ trợ plugin của MyBatis |
| `TypeHandler<T>` | Chuyển đổi giữa giá trị Java và giá trị JDBC |
| `LanguageDriver` | Xử lý ngôn ngữ/script tạo SQL theo hợp đồng MyBatis |
| `DatabaseIdProvider` | Xác định database ID để lựa chọn statement theo hệ quản trị |
| `ConfigurationCustomizer` | Tùy chỉnh cấu hình lõi trong đường tạo cấu hình phù hợp của starter |
| `SqlSessionFactoryBeanCustomizer` | Tùy chỉnh factory bean trước khi xây sản phẩm |

Interceptor MyBatis khác với interceptor HTTP của Spring MVC hoặc một aspect AOP thông thường. Chúng hoạt động ở các điểm chặn khác nhau và có hợp đồng khác nhau.

```text
HTTP request
  -> Spring MVC interceptor, nếu có
  -> Service / giao dịch Spring
  -> Mapper proxy
  -> Các điểm plugin MyBatis
  -> JDBC
```

Một `HandlerInterceptor` của Spring MVC không thể được truyền trực tiếp vào `setPlugins` của MyBatis chỉ vì cùng mang tên “interceptor”.

## 2. Điều kiện áp dụng trong Spring Boot

Ví dụ giả định:

- Ứng dụng dùng MyBatis Spring Boot starter tương thích với bộ phiên bản của dự án.
- Starter đang tạo `SqlSessionFactory` và hạ tầng mapper tương ứng.
- Datasource, mapper scan và các tài nguyên SQL đã được cấu hình.
- Các lớp cấu hình chứa bean tùy biến được Spring nạp.

Trong đường tự cấu hình thông thường, starter nhận các bean MyBatis như interceptor và TypeHandler rồi đưa chúng vào factory. Nếu ứng dụng tự tạo một factory khác, việc áp dụng các bean đó phải được thực hiện trong code cấu hình factory đó.

Đặc biệt, nhiều factory không tự chia nhau các interceptor theo package của bean. Cần xác định rõ factory nào có thành phần nào.

## 3. Ví dụ interceptor đo thời gian lời gọi Executor

MyBatis chỉ cho phép plugin ở các hợp đồng hỗ trợ, gồm những nhóm như `Executor`, `StatementHandler`, `ParameterHandler` và `ResultSetHandler`. Chọn điểm chặn theo câu hỏi cần quan sát.

Ví dụ dưới đây đo thời gian đường gọi truy vấn và cập nhật ở `Executor`:

```java
package com.example.shop.persistence.plugin;

import java.util.Properties;
import java.util.concurrent.TimeUnit;

import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;
import org.apache.ibatis.session.ResultHandler;
import org.apache.ibatis.session.RowBounds;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Intercepts({
    @Signature(
            type = Executor.class,
            method = "query",
            args = {
                MappedStatement.class,
                Object.class,
                RowBounds.class,
                ResultHandler.class
            }),
    @Signature(
            type = Executor.class,
            method = "update",
            args = {MappedStatement.class, Object.class})
})
public class StatementTimingInterceptor implements Interceptor {
    private static final Logger LOGGER =
            LoggerFactory.getLogger(StatementTimingInterceptor.class);

    private final long slowCallNanos;

    public StatementTimingInterceptor(long slowCallMillis) {
        if (slowCallMillis < 0) {
            throw new IllegalArgumentException("Ngưỡng thời gian không được âm");
        }
        this.slowCallNanos = TimeUnit.MILLISECONDS.toNanos(slowCallMillis);
    }

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        MappedStatement statement = (MappedStatement) invocation.getArgs()[0];
        long startedAt = System.nanoTime();
        boolean completed = false;

        try {
            Object result = invocation.proceed();
            completed = true;
            return result;
        } finally {
            long elapsedNanos = System.nanoTime() - startedAt;
            if (elapsedNanos >= slowCallNanos) {
                LOGGER.warn(
                        "MyBatis call: statement={}, command={}, elapsedMs={}, completed={}",
                        statement.getId(),
                        statement.getSqlCommandType(),
                        TimeUnit.NANOSECONDS.toMillis(elapsedNanos),
                        completed);
            }
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        // Ví dụ dùng constructor injection từ Spring nên không đọc thuộc tính XML.
    }
}
```

### 3.1. Các chi tiết quan trọng

- `@Signature` phải khớp chính xác kiểu, tên và danh sách kiểu tham số của phương thức cần chặn.
- `invocation.proceed()` gọi phần xử lý tiếp theo; ví dụ gọi đúng một lần và trả nguyên kết quả.
- `finally` giúp đo cả đường thành công và đường ném lỗi.
- `System.nanoTime()` phù hợp để đo khoảng thời gian, không dùng làm thời điểm lịch.
- Ngưỡng thời gian được giữ trong trường `final`; mỗi lần gọi có biến thời gian riêng.

Không nuốt ngoại lệ SQL hoặc biến lỗi thành một giá trị “thành công” chỉ để interceptor không làm hỏng request. Làm vậy có thể thay đổi quy tắc rollback của giao dịch Spring.

### 3.2. Đây không phải số đo thuần thời gian cơ sở dữ liệu

`Executor.query` có thể trả kết quả từ cache và còn bao gồm công việc của MyBatis. Vì vậy, log trên là thời gian lời gọi ở tầng Executor, không phải thời gian server cơ sở dữ liệu thực thi riêng câu SQL.

Với `BATCH`, lời gọi `update` có thể chỉ thêm thao tác vào batch; SQL thực tế chạy ở bước flush hoặc commit. Muốn đo lượt JDBC thực sự, cần chọn điểm đo ở tầng statement/datasource phù hợp và hiểu cả `query`, `update`, batch cũng như quá trình xử lý kết quả.

Một chữ ký query trong ví dụ không có nghĩa bao phủ mọi dạng lời gọi hoặc mọi đường xử lý nội bộ. Hãy xác định phạm vi metric trước khi dùng nó làm chỉ số vận hành.

## 4. Đăng ký interceptor bằng bean

```java
package com.example.shop.config;

import com.example.shop.persistence.plugin.StatementTimingInterceptor;
import org.apache.ibatis.plugin.Interceptor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MyBatisExtensionConfig {

    @Bean
    public Interceptor statementTimingInterceptor(
            @Value("${app.mybatis.slow-call-ms:200}") long slowCallMillis) {
        return new StatementTimingInterceptor(slowCallMillis);
    }
}
```

`application.yml`:

```yaml
app:
  mybatis:
    slow-call-ms: 200

mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

Ngưỡng 200 ms là giá trị minh họa do ứng dụng lựa chọn, không phải mặc định của MyBatis. Tên thuộc tính nằm dưới `app` vì đây là cấu hình riêng cho interceptor của dự án.

Với factory do starter tự cấu hình, bean `Interceptor` được nhận vào danh sách plugin phù hợp. Không cần đồng thời thêm class này vào `<plugins>` chỉ để nó có hiệu lực lần nữa.

Có thể dùng `@Component` trực tiếp trên class interceptor thay cho phương thức `@Bean` nếu cách tiêm constructor và cấu hình phù hợp. Chọn một cách đăng ký để tránh tạo hai instance cùng mục đích.

## 5. Tránh đăng ký plugin lặp

Một interceptor có thể bị đưa vào cùng factory qua nhiều đường:

```text
Bean Spring ------------------+
                              |
<plugins> trong XML -----------+--> cùng danh sách plugin
                              |
factoryBean.setPlugins(...) --+
```

Nếu cùng chức năng bị đăng ký nhiều lần, một lời gọi có thể bị đo, sửa hoặc ghi log nhiều lần. Với plugin thay đổi SQL, hậu quả có thể là điều kiện hoặc phân trang được áp dụng chồng.

Đặc biệt, khai báo class trong XML có thể tạo một instance theo cơ chế của MyBatis, khác với bean đã được Spring tiêm phụ thuộc. Việc class có mặt trong Spring không tự làm mọi instance do XML tạo ra được quản lý giống bean đó.

Nên có một nơi sở hữu việc đăng ký mỗi plugin. Nếu chuyển từ XML sang bean, bỏ khai báo cũ và kiểm tra danh sách interceptor trên factory.

## 6. Thứ tự plugin là thứ tự bao quanh lời gọi

MyBatis xây chuỗi proxy theo danh sách plugin. Nếu danh sách đưa vào là `[A, B]`, B được bao ngoài A:

```text
Caller -> B.before -> A.before -> xử lý gốc
Caller <- B.after  <- A.after  <- kết quả
```

Do đó, thứ tự trong danh sách và thứ tự đoạn code “trước proceed” chạy không cùng chiều trực giác của một danh sách tuần tự đơn giản.

Cơ chế sắp xếp bean của Spring, chẳng hạn `@Order` trong các điểm thu thập có hỗ trợ thứ tự, có thể ảnh hưởng thứ tự cung cấp interceptor. Tuy nhiên, cần kiểm tra danh sách cuối cùng tại factory và chuỗi thực thi, không chỉ đọc số `@Order` rồi kết luận plugin nào chạy trước.

Thứ tự có ý nghĩa khi phối hợp:

- Plugin thêm điều kiện tenant và plugin thay đổi phân trang.
- Plugin tạo cache key hoặc thay đổi SQL/tham số.
- Plugin đo thời gian bao quanh plugin khác.
- Plugin kiểm tra hoặc ghi nhận thông tin statement.

Nếu correctness phụ thuộc thứ tự, hãy có kiểm thử hành vi với cả chuỗi. Tránh nhiều plugin cùng sửa một phần SQL mà không có hợp đồng phối hợp rõ ràng.

## 7. An toàn luồng và vòng phụ thuộc

Các interceptor bean thường được dùng lại cho nhiều lời gọi đồng thời. Không đặt các giá trị của một request trong trường mutable dùng chung:

```java
// Không phù hợp cho interceptor dùng chung nhiều luồng.
private long startedAt;
private Object currentParameter;
```

Dùng biến cục bộ cho trạng thái từng lần gọi. Nếu cần dữ liệu theo ngữ cảnh, phải hiểu vòng đời và cách dọn dẹp, đặc biệt khi dùng thread pool.

Cũng tránh vòng phụ thuộc:

```text
SqlSessionFactory cần danh sách interceptor
    -> interceptor cần một mapper
        -> mapper cần SqlSessionFactory
```

Một interceptor dùng mapper để tự ghi nhật ký còn có thể gọi lại chính đường SQL đang bị chặn, tạo đệ quy hoặc thay đổi giao dịch ngoài ý muốn.

Nên để interceptor phụ thuộc vào các thành phần độc lập như cấu hình bất biến hoặc bộ ghi metric phù hợp. Nếu cần lưu dữ liệu quan sát sang nơi khác, thiết kế đường ghi và xử lý lỗi riêng, không mặc định một lời gọi mapper lồng sẽ luôn an toàn.

## 8. Đăng ký TypeHandler như bean Spring

TypeHandler phù hợp khi cần ánh xạ nhất quán một kiểu Java sang giá trị JDBC. Ví dụ trạng thái nghiệp vụ lưu bằng mã chuỗi:

```java
package com.example.shop.domain;

public enum TaskStatus {
    PENDING("P"),
    DONE("D");

    private final String code;

    TaskStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }

    public static TaskStatus fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (TaskStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Mã trạng thái không hợp lệ: " + code);
    }
}
```

Handler:

```java
package com.example.shop.persistence.typehandler;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import com.example.shop.domain.TaskStatus;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(TaskStatus.class)
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
public class TaskStatusTypeHandler extends BaseTypeHandler<TaskStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement, int index,
            TaskStatus parameter, JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.getCode());
    }

    @Override
    public TaskStatus getNullableResult(ResultSet resultSet, String columnName)
            throws SQLException {
        return TaskStatus.fromCode(resultSet.getString(columnName));
    }

    @Override
    public TaskStatus getNullableResult(ResultSet resultSet, int columnIndex)
            throws SQLException {
        return TaskStatus.fromCode(resultSet.getString(columnIndex));
    }

    @Override
    public TaskStatus getNullableResult(
            CallableStatement statement, int columnIndex) throws SQLException {
        return TaskStatus.fromCode(statement.getString(columnIndex));
    }
}
```

Đăng ký bean trong một lớp cấu hình được Spring nạp:

```java
@Bean
public TaskStatusTypeHandler taskStatusTypeHandler() {
    return new TaskStatusTypeHandler();
}
```

Trong đường auto-configuration phù hợp của starter, bean TypeHandler được đưa vào registry của factory. Các annotation mapping thể hiện kiểu Java/JDBC mà handler phụ trách; đây là vấn đề khác với annotation `@Mapper` trên interface truy vấn.

`includeNullJdbcType=true` ở annotation đăng ký hỗ trợ lựa chọn handler trong trường hợp registry tra theo kiểu Java mà chưa có JDBC type cụ thể. Nó không có nghĩa mọi tham số Java `null` được xử lý như một giá trị enum bình thường; null binding vẫn theo cơ chế của MyBatis và JDBC.

Nên kiểm tra cả ghi mã `P`/`D`, đọc mã hợp lệ, SQL `NULL` và dữ liệu mã không được nhận diện. Đừng biến mã không hợp lệ thành `null` một cách im lặng nếu điều đó làm mất ý nghĩa dữ liệu.

## 9. Bean TypeHandler khác quét package TypeHandler

Một lựa chọn khác là:

```yaml
mybatis:
  type-handlers-package: com.example.shop.persistence.typehandler
```

Quét package phù hợp khi handler có thể được tạo và đăng ký theo cơ chế MyBatis mà không cần constructor injection đặc biệt từ Spring.

Nếu handler cần một phụ thuộc do Spring quản lý, tạo bean tường minh giúp mối liên hệ rõ hơn. Không mặc định mọi handler được tìm qua package đều nhận đầy đủ cơ chế tiêm phụ thuộc của một bean Spring thông thường.

Tránh đăng ký cùng một mapping qua nhiều nguồn mà không xác định instance nào sẽ được dùng. Với TypeHandler, đăng ký lặp có thể dẫn tới ghi đè lựa chọn trong registry; đó không hoàn toàn giống việc interceptor chạy hai lần.

## 10. ConfigurationCustomizer cho cấu hình lõi

Với cấu hình lõi được starter tạo theo nhánh phù hợp, có thể khai báo:

```java
package com.example.shop.config;

import org.mybatis.spring.boot.autoconfigure.ConfigurationCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MyBatisSettingsConfig {

    @Bean
    public ConfigurationCustomizer myBatisConfigurationCustomizer() {
        return configuration -> {
            configuration.setMapUnderscoreToCamelCase(true);
            configuration.setDefaultStatementTimeout(30);
        };
    }
}
```

Đối với các thiết lập đơn giản, YAML thường đã đủ:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 30
```

Hai đoạn này minh họa hai nơi có thể biểu đạt thiết lập. Không nên duy trì hai giá trị cạnh tranh ở YAML và code chỉ để dựa vào thứ tự ghi đè.

Nếu dùng `mybatis.config-location` để nạp XML, không mặc định `ConfigurationCustomizer` cho nhánh cấu hình Java sẽ luôn sửa XML theo cùng cách. Hãy xác định đường tạo cấu hình đang dùng và kiểm tra giá trị trên factory cuối cùng.

## 11. SqlSessionFactoryBeanCustomizer và DatabaseIdProvider

`SqlSessionFactoryBeanCustomizer` là điểm tùy chỉnh factory bean trước khi nó xây `SqlSessionFactory`. Nó phù hợp khi cần tác động ở mức thuộc tính của factory bean thay vì chỉ sửa một setting lõi.

Cần đọc rõ tác dụng của setter được gọi: một setter danh sách như `setPlugins` hoặc `setMapperLocations` có thể thay thế danh sách đã được chuẩn bị. Nếu customizer ghi đè các interceptor tự thu thập từ Spring, bean vẫn tồn tại nhưng không còn xuất hiện trong factory như dự kiến.

Một ví dụ thành phần khác được khai báo bằng bean là `DatabaseIdProvider`:

```java
@Bean
public DatabaseIdProvider databaseIdProvider() {
    VendorDatabaseIdProvider provider = new VendorDatabaseIdProvider();
    Properties names = new Properties();
    names.setProperty("PostgreSQL", "postgresql");
    names.setProperty("MySQL", "mysql");
    provider.setProperties(names);
    return provider;
}
```

Các kiểu provider thuộc `org.apache.ibatis.mapping`, còn `Properties` thuộc `java.util`. Provider dùng thông tin hệ quản trị để chọn database ID, phục vụ những mapped statement có `databaseId` tương ứng.

Đây không phải cơ chế tự định tuyến giữa nhiều datasource. Nó xác định biến thể statement cho cấu hình/factory đang được xây dựng.

Tương tự, một `LanguageDriver` tùy chỉnh có thể được đưa vào hạ tầng hỗ trợ tương ứng, nhưng không nên thêm driver mới nếu SQL XML hoặc annotation hiện tại đã đáp ứng yêu cầu. Mỗi điểm mở rộng đều cần một mục đích cụ thể và kiểm thử riêng.

## 12. Khi ứng dụng tự tạo SqlSessionFactory

Nếu tự khai báo factory, truyền các thành phần cần dùng vào chính factory đó:

```java
@Bean
public SqlSessionFactoryBean ordersSqlSessionFactory(
        @Qualifier("ordersDataSource") DataSource dataSource,
        @Qualifier("statementTimingInterceptor") Interceptor timingInterceptor,
        TaskStatusTypeHandler statusTypeHandler) {
    SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
    factoryBean.setDataSource(dataSource);
    factoryBean.setPlugins(timingInterceptor);
    factoryBean.setTypeHandlers(statusTypeHandler);
    return factoryBean;
}
```

Đoạn này tập trung vào việc truyền thành phần; cấu hình thực tế còn phải nạp mapper XML, settings và các thành phần khác của nhóm đơn hàng. Đây không phải một factory đầy đủ cho mọi ứng dụng chỉ với ba setter.

Nếu có nhiều interceptor, truyền danh sách đã được chọn và sắp xếp có chủ đích. Nếu có nhiều factory, có thể dùng chung plugin độc lập với nguồn dữ liệu, hoặc tách instance/configuration khi hành vi phải khác nhau.

Không tự động áp một plugin viết lại SQL theo một hệ quản trị lên mọi factory nếu chúng dùng các hệ quản trị khác nhau.

## 13. Kiểm chứng thành phần đã được áp dụng

Trước tiên, kiểm tra cấu hình cuối cùng:

```java
org.apache.ibatis.session.Configuration configuration =
        sqlSessionFactory.getConfiguration();

boolean hasTimingInterceptor = configuration.getInterceptors().stream()
        .anyMatch(interceptor ->
                interceptor instanceof StatementTimingInterceptor);

assertTrue(hasTimingInterceptor);
assertTrue(configuration.getTypeHandlerRegistry()
        .hasTypeHandler(TaskStatus.class));
```

Các assertion là của JUnit Jupiter. Nếu ứng dụng có nhiều factory, chọn đúng bean bằng qualifier.

Tuy nhiên, `hasTypeHandler(TaskStatus.class)` chỉ cho biết có handler phù hợp được nhận diện, không tự chứng minh mapping mã `P`/`D` đang dùng đúng instance tùy chỉnh. Một handler enum mặc định cũng có thể làm phép kiểm tra chung trả kết quả có vẻ hợp lệ. Cần kiểm thử dữ liệu thực tế.

### 13.1. Kiểm thử interceptor

Nên kiểm tra:

- Một truy vấn thông thường vẫn trả đúng kết quả.
- Ngoại lệ từ tầng dưới vẫn được truyền ra.
- Plugin được đăng ký đúng một lần theo thiết kế.
- Các lời gọi đồng thời không trộn trạng thái thời gian/tham số.
- Metric hoặc log có đúng phạm vi đo được công bố.
- Chuỗi nhiều plugin có thứ tự và kết quả đúng.

Để kiểm thử quan sát, có thể tiêm một thành phần ghi metric có thể kiểm soát thay vì viết assertion phụ thuộc nội dung log văn bản. Nếu cần bộ đếm trong kiểm thử đa luồng, dùng cấu trúc an toàn luồng.

### 13.2. Kiểm thử TypeHandler

Chuẩn bị cột `VARCHAR` và dữ liệu có mã `P`, `D`, `NULL`; ghi và đọc qua mapper để xác nhận chuyển đổi hai chiều. Có thêm trường hợp mã không hợp lệ để kiểm tra quy tắc lỗi.

Không chỉ gọi trực tiếp phương thức helper `fromCode` rồi kết luận registry MyBatis đã liên kết đúng handler với cột và tham số.

## 14. Những lỗi thường gặp

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Bean interceptor tồn tại nhưng không chạy | Factory thủ công chưa nhận plugin hoặc chữ ký `@Signature` không khớp |
| Log xuất hiện hai lần | Plugin có thể được đăng ký qua nhiều nguồn hoặc truy vấn thực sự chạy nhiều đường |
| Mapper lỗi sau khi thêm plugin | Kiểm tra kiểu tham số, kết quả trả và số lần gọi `proceed` |
| Mọi truy vấn có vẻ chậm sau plugin | Quan sát chi phí code plugin, ghi log và các tác vụ đồng bộ của chính nó |
| Giao dịch không rollback như trước | Interceptor có thể nuốt hoặc thay đổi ngoại lệ |
| Handler bean có nhưng dữ liệu vẫn lưu tên enum | Kiểm tra registry, mapping cụ thể và factory thực sự được mapper sử dụng |
| Vòng phụ thuộc khi khởi động | Plugin/handler đang phụ thuộc mapper hoặc service cần chính factory |
| Chỉ một nhóm mapper có plugin | Thành phần chưa được áp dụng cho factory còn lại |
| Thứ tự plugin không như mong đợi | Kiểm tra danh sách cuối cùng và chiều bao proxy |
| Cấu hình YAML mất hiệu lực | Bean tùy chỉnh có thể thay thế hoặc ghi đè thiết lập đã bind |

Khi lỗi xuất hiện ở lúc tạo `sqlSessionFactory`, đọc nguyên nhân sâu nhất. Một bean phụ thuộc vòng, một handler không khởi tạo được hoặc một signature không hợp lệ có thể được bọc dưới lỗi tạo bean ở ngoài.

## 15. Nguyên tắc áp dụng

Đăng ký thành phần tùy biến bằng Spring bean khi cần quản lý vòng đời và phụ thuộc rõ ràng, đồng thời xác nhận factory thực sự nhận chúng. Mỗi interceptor nên có phạm vi nhỏ, giữ nguyên kết quả/ngoại lệ khi nhiệm vụ chỉ là quan sát và không lưu trạng thái từng request trong trường dùng chung.

Giữ một nguồn đăng ký cho mỗi thành phần, kiểm soát thứ tự plugin và kiểm thử cả đường thành công lẫn lỗi. Khi cần sửa SQL hoặc ánh xạ kiểu dữ liệu, hãy chọn đúng điểm mở rộng và kiểm chứng bằng truy vấn thật để tránh một cấu hình khởi động được nhưng thay đổi hành vi dữ liệu ngoài ý muốn.