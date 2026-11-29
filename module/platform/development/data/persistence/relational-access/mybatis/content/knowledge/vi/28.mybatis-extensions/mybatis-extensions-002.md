# Viết plugin bằng Interceptor

MyBatis cho phép ứng dụng chủ động viết SQL và kiểm soát ánh xạ tham số, kết quả. Khi cần quan sát hoặc bổ sung một hành vi chung cho nhiều statement, việc lặp mã trong từng mapper sẽ khó bảo trì. Cơ chế plugin giải quyết nhu cầu đó bằng cách chặn một số lời gọi nội bộ của MyBatis thông qua `Interceptor`.

Trong chương **Mở rộng MyBatis** của **MYBATIS**, bài học này xây dựng một plugin đo thời gian lời gọi ở tầng `Executor`, đăng ký trong cấu hình XML hoặc Spring Boot, rồi phân tích giới hạn khi có cache, batch và nhiều plugin cùng hoạt động. Ví dụ giữ nguyên SQL, tham số và kết quả để tập trung vào cách viết một interceptor đúng hợp đồng.

## 1. Plugin đứng ở đâu trong quá trình thực thi?

Một lời gọi mapper thường đi qua các tầng sau:

```mermaid
flowchart LR
    A[Mapper hoặc SqlSession] --> B[Executor]
    B --> C[StatementHandler]
    C --> D[ParameterHandler]
    C --> E[JDBC và database]
    E --> F[ResultSetHandler]
    F --> B
```

Sơ đồ mô tả vai trò của các thành phần, không phải danh sách đầy đủ mọi nhánh thực thi. Chẳng hạn, khi có cache hit, `Executor` có thể trả kết quả mà không tạo và thực thi JDBC statement mới.

MyBatis cung cấp bốn nhóm điểm mở rộng chính cho plugin:

| Interface được chặn | Phạm vi hành vi | Ví dụ nhu cầu |
|---|---|---|
| `Executor` | Thực hiện truy vấn, cập nhật, điều phối cache và giao dịch | Đo thời gian lời gọi statement, thu thập chỉ số theo mapper |
| `StatementHandler` | Chuẩn bị và thực thi JDBC statement | Quan sát bước prepare, query hoặc update ở tầng statement |
| `ParameterHandler` | Gán tham số vào `PreparedStatement` | Theo dõi quá trình bind tham số trong một tích hợp đặc thù |
| `ResultSetHandler` | Xử lý JDBC result set và ánh xạ kết quả | Quan sát chi phí ánh xạ hoặc xử lý kết quả ở tầng thấp |

Plugin không phải một bộ chặn tùy ý cho mọi lớp Java. Nó không tự chặn controller, service hoặc mọi phương thức trên mapper interface. `@Signature` phải trỏ đến đúng phương thức của interface mà MyBatis thực sự đưa qua cơ chế plugin.

Một `TypeHandler` vẫn phù hợp hơn nếu nhu cầu chỉ là chuyển đổi một kiểu Java sang JDBC và ngược lại. Một `resultMap` vẫn phù hợp hơn nếu nhu cầu chỉ là mô tả ánh xạ kết quả. Chỉ dùng plugin khi hành vi thực sự cần tác động vào quá trình thực thi chung.

## 2. Ba thành phần của một Interceptor

Một plugin thông thường gồm:

1. `@Intercepts` và các `@Signature` mô tả phương thức được chặn.
2. `intercept(Invocation invocation)` thực hiện hành vi bổ sung.
3. Việc đăng ký instance interceptor vào `Configuration` mà `SqlSessionFactory` sử dụng.

Cấu trúc tối thiểu:

```java
@Intercepts({
    @Signature(
        type = Executor.class,
        method = "update",
        args = {MappedStatement.class, Object.class}
    )
})
public final class ExampleInterceptor implements Interceptor {

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        // Hành vi trước lời gọi gốc.
        Object result = invocation.proceed();
        // Hành vi sau khi lời gọi gốc thành công.
        return result;
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }
}
```

Các import tương ứng thuộc những package sau:

```java
import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;
```

Ở các phiên bản MyBatis có implementation mặc định cho `plugin`, có thể không cần viết lại phương thức này. Việc khai báo tường minh trong bài giúp nhìn rõ công việc bọc đối tượng bằng `Plugin.wrap`.

### @Signature cần đúng cả phương thức lẫn kiểu đối số

Tên phương thức chưa đủ để xác định một overload. Ví dụ `Executor.query` có overload nhận bốn đối số và overload nhận sáu đối số. Nếu muốn chặn lời gọi bốn đối số, chữ ký phải đúng:

```java
@Signature(
    type = Executor.class,
    method = "query",
    args = {
        MappedStatement.class,
        Object.class,
        RowBounds.class,
        ResultHandler.class
    }
)
```

`RowBounds` và `ResultHandler` ở đây thuộc `org.apache.ibatis.session`.

Dùng kiểu interface khai báo trong phương thức, không thay `Object.class` bằng lớp DTO cụ thể của ứng dụng. Chữ ký phản ánh phương thức nội bộ `Executor.query`, không phản ánh phương thức nghiệp vụ của mapper.

### Invocation chứa thông tin gì?

| Thành phần | Ý nghĩa |
|---|---|
| `invocation.getTarget()` | Đối tượng tiếp theo trong chuỗi được gọi |
| `invocation.getMethod()` | Phương thức đang bị chặn |
| `invocation.getArgs()` | Mảng đối số của lời gọi hiện tại |
| `invocation.proceed()` | Tiếp tục lời gọi xuống lớp bọc tiếp theo hoặc đối tượng đích |

`getTarget()` có thể là một proxy của plugin khác. Không ép kiểu nó thành một implementation cụ thể chỉ vì môi trường hiện tại đang dùng implementation đó.

## 3. Viết plugin đo thời gian lời gọi Executor

Ta muốn ghi nhận các lời gọi chậm theo ID statement, bao gồm truy vấn thông thường và các lệnh insert, update, delete đi qua `Executor.update`.

Plugin sau có các đặc điểm:

- Gọi tiếp đúng một lần bằng `invocation.proceed()`.
- Trả nguyên kết quả mà MyBatis cung cấp.
- Đo thời gian bằng `System.nanoTime()`.
- Ghi nhận cả lời gọi thành công và lời gọi phát sinh lỗi.
- Không ghi giá trị tham số hoặc dữ liệu trả về.

```java
package example.mybatis.plugin;

import java.util.Properties;
import java.util.concurrent.TimeUnit;
import java.util.logging.Level;
import java.util.logging.Logger;

import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;
import org.apache.ibatis.session.ResultHandler;
import org.apache.ibatis.session.RowBounds;

@Intercepts({
    @Signature(
        type = Executor.class,
        method = "query",
        args = {
            MappedStatement.class,
            Object.class,
            RowBounds.class,
            ResultHandler.class
        }
    ),
    @Signature(
        type = Executor.class,
        method = "update",
        args = {MappedStatement.class, Object.class}
    )
})
public final class SlowStatementInterceptor implements Interceptor {

    private static final Logger LOGGER =
            Logger.getLogger(SlowStatementInterceptor.class.getName());

    // Cấu hình một lần trước khi SqlSessionFactory phục vụ lời gọi.
    private long thresholdMs = 100L;

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        MappedStatement statement =
                (MappedStatement) invocation.getArgs()[0];

        long startedAt = System.nanoTime();
        boolean completed = false;

        try {
            Object result = invocation.proceed();
            completed = true;
            return result;
        } finally {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedAt);

            if (elapsedMs >= thresholdMs) {
                LOGGER.log(
                        Level.WARNING,
                        "MyBatis call: statement={0}, method={1}, "
                                + "durationMs={2}, completed={3}",
                        new Object[] {
                            statement.getId(),
                            invocation.getMethod().getName(),
                            elapsedMs,
                            completed
                        });
            }
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        String configured = properties.getProperty("thresholdMs", "100");
        long parsed;

        try {
            parsed = Long.parseLong(configured.trim());
        } catch (NumberFormatException exception) {
            throw new IllegalArgumentException(
                    "thresholdMs must be a non-negative integer", exception);
        }

        if (parsed < 0) {
            throw new IllegalArgumentException(
                    "thresholdMs must be non-negative");
        }

        this.thresholdMs = parsed;
    }
}
```

`MappedStatement.getId()` thường có dạng `example.persistence.UserMapper.findById`, đủ để liên hệ chỉ số với statement trong mapper. Việc chỉ ghi ID giúp tránh phải đưa toàn bộ SQL và tham số vào log của một plugin quan sát cơ bản.

`completed=true` có nghĩa là phương thức bị chặn đã trả về bình thường. Nó không có nghĩa transaction đã commit. Với một lệnh update, bước commit có thể diễn ra sau đó; transaction vẫn có thể bị rollback bởi logic khác.

### Vì sao đặt đo thời gian trong finally?

Nếu chỉ đo sau `proceed()`, một lời gọi thất bại sẽ bỏ qua đoạn ghi nhận. `finally` bảo đảm phép đo vẫn được thực hiện khi tầng dưới ném lỗi.

Plugin không chuyển lỗi thành một kết quả giả, không nuốt lỗi và không tự retry. Khi thêm cơ chế ghi log hoặc gửi metric có khả năng ném exception, cần bảo đảm lỗi của hệ thống quan sát không che mất nguyên nhân gốc. Không đặt I/O mạng đồng bộ vào mỗi lời gọi SQL chỉ để xuất một chỉ số thời gian.

### Vì sao nanoTime thay vì thời gian lịch?

Mục tiêu là đo một khoảng thời gian. `System.nanoTime()` phù hợp cho phép đo chênh lệch trong cùng JVM và không phụ thuộc việc đồng hồ hệ thống bị điều chỉnh. Giá trị tuyệt đối của `nanoTime()` không phải timestamp để lưu như ngày giờ.

## 4. Đăng ký plugin bằng cấu hình XML

Nếu ứng dụng dùng `mybatis-config.xml`, thêm plugin vào phần `<plugins>`:

```xml
<plugins>
    <plugin interceptor="example.mybatis.plugin.SlowStatementInterceptor">
        <property name="thresholdMs" value="200"/>
    </plugin>
</plugins>
```

Đây là một fragment bên trong `<configuration>`. Khi ghép vào file hoàn chỉnh, đặt `<plugins>` đúng thứ tự phần tử mà cấu hình MyBatis yêu cầu, trước `<environments>` và `<mappers>` nếu các phần đó có mặt.

Trong cách đăng ký này, MyBatis tạo instance interceptor và truyền các thuộc tính XML qua `setProperties`. Vì vậy, giá trị `200` sẽ trở thành ngưỡng 200 ms trước khi các lời gọi được xử lý.

Các điểm cần kiểm tra:

- Tên lớp interceptor có đúng và có trong classpath không?
- `SqlSessionFactory` đang đọc đúng file cấu hình này không?
- Có factory khác đang được sử dụng cho mapper cần quan sát không?
- Plugin đã vô tình được đăng ký thêm bằng một cơ chế khác chưa?

Một annotation `@Intercepts` tự nó không đăng ký plugin vào mọi `SqlSessionFactory`.

## 5. Đăng ký trong Spring Boot

Với MyBatis Spring Boot Starter sử dụng auto-configuration, có thể cung cấp một bean `Interceptor`:

```java
package example.config;

import java.util.Properties;

import example.mybatis.plugin.SlowStatementInterceptor;
import org.apache.ibatis.plugin.Interceptor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MyBatisPluginConfiguration {

    @Bean
    public Interceptor slowStatementInterceptor() {
        SlowStatementInterceptor interceptor =
                new SlowStatementInterceptor();

        Properties properties = new Properties();
        properties.setProperty("thresholdMs", "200");
        interceptor.setProperties(properties);

        return interceptor;
    }
}
```

Starter thu thập các bean interceptor để cấu hình factory do nó tự tạo. Trong ví dụ, `setProperties` được gọi tường minh: một bean Spring thông thường không tự nhận các `<property>` của plugin XML nếu ứng dụng không dùng cơ chế XML đó.

Nếu ứng dụng tự khai báo `SqlSessionFactoryBean`, cấu hình nhiều datasource hoặc thay thế quá trình auto-configuration, phải gắn plugin vào đúng factory. Với factory tự cấu hình, API thường dùng là:

```java
factoryBean.setPlugins(slowStatementInterceptor);
```

Không đăng ký cùng plugin vừa bằng XML, vừa bằng bean rồi lại gắn thủ công vào cùng factory. Khi một hành vi được áp dụng hai lần, log có thể lặp, phép đo bị lồng hoặc SQL bị biến đổi nhiều lần nếu plugin có sửa SQL.

Với nhiều datasource, xác định mapper đang gắn với `SqlSessionFactory` nào trước khi kết luận rằng interceptor không chạy.

## 6. Hiểu đúng điều đang được đo

Thời gian trong ví dụ là thời gian thực thi phương thức `Executor` bị chặn. Nó có thể bao gồm công việc ở nhiều tầng bên dưới và không đồng nghĩa với thời gian thuần túy database chạy SQL.

| Tình huống | Ý nghĩa phép đo |
|---|---|
| Truy vấn thực sự tới database | Có thể bao gồm chuẩn bị statement, bind, JDBC, đọc và ánh xạ kết quả |
| Cache hit ở tầng Executor | Có thể trả nhanh mà không tạo một JDBC statement mới |
| Một update thông thường | Đo lời gọi update; chưa khẳng định transaction đã commit |
| `ExecutorType.BATCH` | Lời gọi update có thể mới xếp lệnh vào batch; thực thi thật còn phụ thuộc flush |
| Truy vấn bằng cursor | Ví dụ chưa đăng ký `queryCursor`, nên không bao phủ đường gọi đó |

Với batch, không diễn giải kết quả của `Executor.update` như số dòng đã cập nhật ngay lập tức. Executor batch có thể trả giá trị đánh dấu nội bộ; kết quả cập nhật thực tế được thu thập khi batch được flush.

Nếu mục tiêu là đo chi phí flush batch, cần thiết kế thêm signature cho phương thức phù hợp và phân biệt rõ metric đó với metric update. Nếu mục tiêu là đo thời gian chuẩn bị JDBC statement, có thể chặn `StatementHandler.prepare(Connection, Integer)`, nhưng phép đo đó chỉ phản ánh bước prepare.

Nếu muốn đo cả quá trình người dùng tiêu thụ cursor, chỉ đo phương thức tạo cursor vẫn chưa đủ. Việc đọc các dòng có thể diễn ra sau khi phương thức đã trả về.

## 7. Overload và giới hạn của proxy

### 7.1 query bốn đối số và sáu đối số

Ví dụ đăng ký overload bốn đối số, phù hợp với một đường gọi truy vấn thông thường từ `SqlSession` xuống `Executor`. Một plugin khác hoặc một tích hợp riêng có thể gọi overload sáu đối số với `CacheKey` và `BoundSql` đã được chuẩn bị.

Chữ ký sáu đối số có dạng:

```java
@Signature(
    type = Executor.class,
    method = "query",
    args = {
        MappedStatement.class,
        Object.class,
        RowBounds.class,
        ResultHandler.class,
        CacheKey.class,
        BoundSql.class
    }
)
```

`CacheKey` thuộc `org.apache.ibatis.cache`; `BoundSql` thuộc `org.apache.ibatis.mapping`.

Không suy luận rằng đăng ký cả hai overload chắc chắn sẽ ghi hai log cho mọi truy vấn. Điều đó phụ thuộc vào đường gọi có đi qua proxy hay không. Ngược lại, cũng không coi chữ ký bốn đối số là sự bao phủ tuyệt đối mọi tích hợp.

### 7.2 Lời gọi nội bộ không tự đi lại qua proxy

Cơ chế plugin sử dụng proxy ở biên đối tượng. Nếu một implementation gọi phương thức khác trên chính nó, lời gọi nội bộ đó không mặc nhiên đi qua proxy bên ngoài.

Ví dụ khái niệm:

```text
Bên ngoài -> proxy.query(4 đối số) -> target.query(4 đối số)
                                          |
                                          +-> this.query(6 đối số)
```

Nhánh `this.query(...)` không tự trở thành một lần gọi qua proxy. Hiểu giới hạn này giúp giải thích vì sao một signature hợp lệ vẫn không phát sinh log trong đường gọi đang quan sát.

Không gọi lại `Executor.query` qua một proxy không xác định chỉ để “bắt đủ” các overload. Việc đó có thể tạo đệ quy, đếm lặp hoặc thay đổi hành vi thực thi.

## 8. Nhiều plugin và thứ tự thực thi

Giả sử hai plugin A và B đều bọc cùng một target, và MyBatis đăng ký theo thứ tự A rồi B. Với cơ chế `Plugin.wrap` thông thường, B trở thành lớp bọc ngoài:

```text
Lúc gọi:   B trước -> A trước -> target
Lúc trả:   target -> A sau -> B sau
```

Vì vậy, thời gian do B đo có thể bao gồm chi phí của A. Nếu A biến đổi SQL, B có thể quan sát trạng thái khác tùy điểm nó đọc thông tin và thời điểm gọi `proceed()`.

Quy tắc này chỉ có ý nghĩa khi cả hai thực sự bọc cùng target và chặn phương thức liên quan. Hai plugin tác động ở hai interface khác nhau còn chịu ảnh hưởng của đường gọi nội bộ giữa các tầng.

Khi tích hợp plugin phân trang, plugin tenant, plugin quan sát hoặc plugin từ thư viện khác, cần xác định:

1. Chúng chặn interface và overload nào?
2. Chúng có thay SQL, tham số, cache key hoặc kết quả không?
3. Chúng gọi tiếp một lần, bỏ qua hay thực hiện thêm lời gọi?
4. Thứ tự thực tế trong `Configuration` là gì?

Trong Spring Boot, không dựa vào vị trí các phương thức `@Bean` trong file để suy ra thứ tự cuối cùng. Cần kiểm tra cơ chế sắp xếp bean và danh sách interceptor của factory thực tế mà ứng dụng tạo ra.

## 9. Trạng thái dùng chung và an toàn khi chạy đồng thời

Một instance interceptor trong `Configuration` có thể được nhiều session và nhiều luồng cùng sử dụng. Vì vậy, dữ liệu của một lời gọi phải đặt trong biến cục bộ.

Ví dụ sai:

```java
private long startedAt;
private Object currentParameter;

public Object intercept(Invocation invocation) throws Throwable {
    startedAt = System.nanoTime();
    currentParameter = invocation.getArgs()[1];
    return invocation.proceed();
}
```

Hai luồng có thể ghi đè thời điểm bắt đầu và tham số của nhau. Ngoài kết quả đo sai, giữ đối tượng tham số trong field còn có thể kéo dài vòng đời dữ liệu không cần thiết.

Ví dụ trong bài chỉ giữ cấu hình `thresholdMs` trong field và cấu hình trước khi phục vụ truy vấn. Nếu cần đổi cấu hình khi đang chạy, phải thiết kế cơ chế công bố thay đổi an toàn giữa các luồng thay vì gọi setter tùy ý.

Nếu sử dụng `ThreadLocal` cho ngữ cảnh truy vấn, phải dọn trong `finally`. Đối với plugin đo thời gian đơn giản, biến cục bộ đã đủ và không cần `ThreadLocal`.

## 10. Kiểm thử plugin qua proxy

Kiểm thử trực tiếp `intercept(...)` có thể kiểm tra một phần logic, nhưng chưa chứng minh `@Signature` và `Plugin.wrap` phối hợp đúng. Một kiểm thử nhỏ nên tạo proxy thật cho target giả lập, gọi đúng phương thức bị chặn và kiểm tra kết quả hoặc exception được giữ nguyên.

Ví dụ JUnit 5 và Mockito:

```java
package example.mybatis.plugin;

import java.sql.SQLException;

import org.apache.ibatis.builder.StaticSqlSource;
import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.SqlCommandType;
import org.apache.ibatis.session.Configuration;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class SlowStatementInterceptorTest {

    @Test
    void preservesResultAndCallsTargetOnce() throws SQLException {
        Executor target = mock(Executor.class);
        MappedStatement statement = updateStatement();
        when(target.update(statement, null)).thenReturn(3);

        SlowStatementInterceptor interceptor =
                new SlowStatementInterceptor();
        Executor proxy = (Executor) interceptor.plugin(target);

        assertEquals(3, proxy.update(statement, null));
        verify(target, times(1)).update(statement, null);
    }

    @Test
    void preservesOriginalFailure() throws SQLException {
        Executor target = mock(Executor.class);
        MappedStatement statement = updateStatement();
        SQLException original = new SQLException("database unavailable");
        when(target.update(statement, null)).thenThrow(original);

        SlowStatementInterceptor interceptor =
                new SlowStatementInterceptor();
        Executor proxy = (Executor) interceptor.plugin(target);

        SQLException actual = assertThrows(
                SQLException.class,
                () -> proxy.update(statement, null));

        assertSame(original, actual);
        verify(target, times(1)).update(statement, null);
    }

    private static MappedStatement updateStatement() {
        Configuration configuration = new Configuration();
        StaticSqlSource sqlSource = new StaticSqlSource(
                configuration,
                "UPDATE app_user SET status = 'ACTIVE' WHERE id = 1");

        return new MappedStatement.Builder(
                configuration,
                "example.persistence.UserMapper.activate",
                sqlSource,
                SqlCommandType.UPDATE)
                .build();
    }
}
```

Các kiểm thử này không kết nối database. Chúng kiểm tra hành vi của lớp proxy đối với một phương thức `Executor.update`: gọi tiếp đúng một lần, trả đúng kết quả và không thay exception gốc.

Cần bổ sung kiểm thử tích hợp trong ứng dụng để xác nhận các điều mà target giả lập không chứng minh được:

- Plugin có nằm trong đúng `SqlSessionFactory` không?
- Truy vấn thật có đi qua signature được đăng ký không?
- Cache hit hoặc batch có được diễn giải đúng trong chỉ số không?
- Các plugin khác có làm thay đổi thứ tự hoặc đường gọi không?

Với phép đo hiệu năng, tránh kiểm thử bằng cách yêu cầu một câu SQL phải chậm hơn một số mili giây rất nhỏ. Kết quả như vậy dễ phụ thuộc tải máy và không kiểm tra trực tiếp hợp đồng của interceptor.

## 11. Khi plugin có ý định sửa SQL

Đo thời gian chỉ đọc metadata. Sửa SQL là một bước phức tạp hơn vì SQL cuối cùng phải nhất quán với thông tin bind tham số, cache và cơ chế thực thi.

Các thành phần liên quan gồm:

- Chuỗi SQL thực tế trong `BoundSql`.
- Danh sách `ParameterMapping` và thứ tự placeholder.
- Đối tượng tham số và additional parameters, chẳng hạn các biến do `foreach` tạo ra.
- `MappedStatement` và thông tin kết quả hoặc loại lệnh khi chúng bị thay thế.
- Cache key nếu thay đổi làm thay đổi tập dữ liệu truy vấn.

Chỉ nối thêm `AND tenant_id = ?` vào SQL mà không bổ sung cơ chế bind tương ứng có thể gây sai số lượng tham số. Thay SQL nhưng giữ cache key không phản ánh điều kiện mới có thể làm cache trả dữ liệu không phù hợp với truy vấn đã biến đổi.

Không coi `MappedStatement` và cấu hình dùng chung như nơi lưu SQL tạm thời cho từng request. Các đối tượng này có thể được dùng đồng thời bởi nhiều luồng. Nếu một bài toán cần thay thế metadata, phải thiết kế đối tượng thay thế cho đúng phạm vi và bảo toàn những thuộc tính cần thiết.

Ngoài ra, `BoundSql` không cung cấp một setter SQL công khai để coi việc sửa chuỗi là một thao tác mặc định đơn giản. Những kỹ thuật dựa vào reflection hoặc cấu trúc nội bộ cần được đánh giá cùng phiên bản MyBatis và các plugin khác.

Với nhu cầu SQL động thông thường, ưu tiên khả năng sẵn có của XML, annotation provider hoặc một cơ chế sinh SQL phù hợp. Plugin chỉ nên đảm nhiệm biến đổi chung khi đã xác định được vị trí chặn và các bất biến phải bảo toàn.

## 12. Chẩn đoán khi plugin không chạy hoặc chạy sai

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xác minh |
|---|---|---|
| Không có log | Chưa đăng ký, sai factory hoặc chưa đạt ngưỡng | Kiểm tra interceptor của factory, tạm đặt ngưỡng 0 trong môi trường kiểm thử |
| Có query nhưng không có log như dự kiến | Sai overload hoặc đường gọi khác như cursor | Đối chiếu chữ ký và đường gọi thực tế |
| Log bị lặp | Đăng ký hai lần hoặc có nhiều lớp chặn cùng lời gọi | Kiểm tra XML, bean và cấu hình factory thủ công |
| Chỉ số không khớp thời gian database | Đang đo Executor, có cache hoặc có chi phí ánh xạ | Ghi rõ phạm vi metric, đối chiếu điểm đo JDBC khi cần |
| Batch update rất nhanh nhưng flush chậm | Đang đo bước xếp lệnh vào batch | Quan sát thêm bước flush và kết quả batch |
| Lỗi sau khi thêm plugin | Chữ ký không hợp lệ, ép kiểu target hoặc thay kết quả sai | Thu nhỏ plugin về dạng gọi tiếp và trả nguyên kết quả |
| Dữ liệu giữa các request ảnh hưởng nhau | Lưu trạng thái lời gọi vào field hoặc không dọn ThreadLocal | Dùng biến cục bộ, kiểm tra vòng đời trạng thái |

Không dùng việc bắt mọi exception rồi trả `null` để làm plugin “ổn định”. Mapper có thể yêu cầu một danh sách, một số nguyên hoặc một đối tượng cụ thể; trả sai kiểu hoặc sai giá trị chỉ chuyển lỗi sang vị trí khó chẩn đoán hơn.

Khi thiết kế một interceptor, hãy xác định trước **phương thức nào được chặn, lời gọi nào thực sự đi qua proxy và hành vi nào phải được giữ nguyên**. Với plugin quan sát trong bài, hợp đồng quan trọng nhất là gọi tiếp đúng một lần, bảo toàn kết quả và exception, đồng thời diễn giải số đo đúng với tầng đang quan sát.