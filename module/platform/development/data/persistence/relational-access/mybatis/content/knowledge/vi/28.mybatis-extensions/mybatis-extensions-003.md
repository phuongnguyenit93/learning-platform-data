# Khai báo `@Intercepts` và `@Signature`

Khi viết plugin cho MyBatis, triển khai `Interceptor` mới chỉ cung cấp phần xử lý. MyBatis còn cần biết plugin muốn can thiệp vào **phương thức nào, thuộc interface nào và có danh sách tham số nào**. Hai annotation `@Intercepts` và `@Signature` mô tả chính xác điểm can thiệp đó.

Trong ứng dụng Java chủ động viết SQL bằng MyBatis, khai báo sai một kiểu tham số có thể khiến plugin không khởi tạo được; chọn đúng phương thức nhưng sai tầng có thể khiến dữ liệu đo không phản ánh điều cần quan sát. Vì vậy, học hai annotation này cần đi cùng cơ chế khớp phương thức, phạm vi của proxy và cách kiểm chứng một lời gọi thực tế.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Viết một hoặc nhiều `@Signature` trong một `@Intercepts`.
- Chọn interface và overload phù hợp với mục tiêu can thiệp.
- Phân biệt khai báo điểm can thiệp với đăng ký plugin vào MyBatis.
- Giải thích vì sao chữ ký hợp lệ vẫn có thể không được gọi trong một luồng cụ thể.
- Chẩn đoán lỗi sai tên phương thức, kiểu tham số, overload và lời gọi nội bộ.

Bài này tập trung vào hợp đồng khai báo điểm can thiệp. Ví dụ dùng đo thời gian để giữ rõ luồng thực thi; chúng không sửa SQL, thay đổi tham số hay thêm cơ chế bảo mật vào interceptor.

## 2. Một khai báo tối thiểu

Giả sử cần theo dõi các thao tác ghi mà `Executor` thực hiện:

```java
@Intercepts({
    @Signature(
        type = Executor.class,
        method = "update",
        args = {MappedStatement.class, Object.class}
    )
})
public class WriteTimingInterceptor implements Interceptor {
    // Phần triển khai sẽ được bổ sung bên dưới.
}
```

Đọc khai báo này như sau:

> Intercept lời gọi `Executor.update(MappedStatement, Object)` khi lời gọi đó đi qua proxy do plugin tạo ra.

Ở tầng `Executor`, tên `update` là điểm vào cho cả câu lệnh mapper `INSERT`, `UPDATE` và `DELETE`. Nó không chỉ có nghĩa là SQL bắt đầu bằng từ khóa `UPDATE`.

`@Intercepts` đặt trên **lớp triển khai `Interceptor`**. Bên trong nó là một mảng `@Signature`. Mỗi `@Signature` mô tả một chữ ký phương thức riêng.

```text
@Intercepts
    ├── @Signature: Executor.update(MappedStatement, Object)
    └── @Signature: Executor.query(MappedStatement, Object, RowBounds, ResultHandler)
```

Không đặt `@Intercepts` lên interface mapper hoặc lên từng phương thức mapper để mong plugin tự hoạt động. Mapper là nơi khai báo thao tác nghiệp vụ; các signature của plugin trong bài này nhắm vào những interface hạ tầng do MyBatis hỗ trợ.

## 3. Ý nghĩa của ba thuộc tính trong `@Signature`

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `type` | Interface chứa phương thức cần can thiệp | `Executor.class` |
| `method` | Tên Java của phương thức trên interface đó | `"query"` |
| `args` | Kiểu tham số khai báo, theo đúng thứ tự | `{MappedStatement.class, Object.class, RowBounds.class, ResultHandler.class}` |

Có thể hình dung MyBatis dùng thông tin này để tìm phương thức tương đương:

```java
Executor.class.getMethod(
    "query",
    MappedStatement.class,
    Object.class,
    RowBounds.class,
    ResultHandler.class
);
```

Đây là phép tra cứu theo **chữ ký đã khai báo**, không phải một bộ lọc suy đoán dựa trên đối tượng đang truyền vào.

### 3.1. `type` là interface hạ tầng

Ví dụ đúng cho plugin ở tầng executor:

```java
@Signature(
    type = Executor.class,
    method = "update",
    args = {MappedStatement.class, Object.class}
)
```

Không thay `Executor.class` bằng `UserMapper.class` chỉ vì SQL xuất phát từ `UserMapper`. Không chọn `SimpleExecutor.class` để diễn đạt rằng ứng dụng đang dùng executor kiểu SIMPLE. Cơ chế plugin chuẩn bọc các interface được hỗ trợ; chọn một lớp triển khai cụ thể không phải cách khai báo đúng điểm mở rộng này.

### 3.2. `method` là tên Java, phân biệt hoa thường

```java
method = "update" // Đúng tên Executor.update(...).
```

Các tên như `"UPDATE"`, `"insertUser"` hoặc `"selectById"` không biểu thị cùng phương thức đó. Muốn giới hạn theo một mapper statement, hãy intercept đúng phương thức hạ tầng rồi kiểm tra `MappedStatement.getId()` trong phần xử lý.

### 3.3. `args` phải khớp kiểu khai báo

Ở phương thức sau:

```java
int update(MappedStatement ms, Object parameter);
```

tham số thứ hai được khai báo là `Object`. Dù thực tế mapper đang truyền `User`, `Long`, `Map` hoặc `null`, signature vẫn là:

```java
args = {MappedStatement.class, Object.class}
```

Khai báo sau không có nghĩa là “chỉ intercept khi tham số là User”:

```java
args = {MappedStatement.class, User.class}
```

Nó yêu cầu tìm một phương thức `update(MappedStatement, User)`. Interface `Executor` không có overload đó nên khai báo không hợp lệ.

Thứ tự cũng phải đúng. `{Object.class, MappedStatement.class}` là một chữ ký khác hoàn toàn.

### 3.4. Không khai báo kiểu trả về

`@Signature` không có thuộc tính mô tả kiểu trả về. Thông tin dùng để chọn phương thức là interface, tên và danh sách kiểu tham số. Generic cũng không xuất hiện trong các class literal: dùng `ResultHandler.class`, không có cú pháp `ResultHandler<User>.class`.

Các exception mà phương thức khai báo có thể ném ra không nằm trong `args`.

## 4. Bốn interface thường dùng làm điểm can thiệp

Các plugin MyBatis chuẩn can thiệp vào bốn interface sau, tại những đối tượng được MyBatis đưa qua chuỗi plugin:

| Interface | Vai trò | Ví dụ phương thức |
|---|---|---|
| `Executor` | Điều phối thực thi mapped statement, cache, batch và vòng đời giao dịch ở tầng executor | `update`, `query`, `commit`, `flushStatements` |
| `StatementHandler` | Chuẩn bị và thực thi JDBC statement | `prepare`, `parameterize`, `query`, `update` |
| `ParameterHandler` | Gán tham số vào JDBC statement | `setParameters` |
| `ResultSetHandler` | Đọc kết quả JDBC và ánh xạ về đối tượng | `handleResultSets` |

Danh sách trong bảng là ví dụ, không phải toàn bộ phương thức của từng interface. Hãy đối chiếu chữ ký với API của phiên bản MyBatis mà dự án đang dùng trước khi thêm điểm can thiệp khác.

### Ví dụ: lúc chuẩn bị statement

```java
@Signature(
    type = StatementHandler.class,
    method = "prepare",
    args = {Connection.class, Integer.class}
)
```

Chữ ký này tương ứng với `prepare(Connection, Integer)`; tham số thứ hai là kiểu wrapper `Integer`, không phải `int`.

### Ví dụ: lúc gán tham số

```java
@Signature(
    type = ParameterHandler.class,
    method = "setParameters",
    args = {PreparedStatement.class}
)
```

### Ví dụ: lúc đọc các result set

```java
@Signature(
    type = ResultSetHandler.class,
    method = "handleResultSets",
    args = {Statement.class}
)
```

Dù đối tượng thực tế có thể là `PreparedStatement`, chữ ký trên dùng `Statement.class` vì đó là kiểu khai báo của phương thức này.

### Ví dụ: phân biệt primitive và wrapper

```java
@Signature(
    type = Executor.class,
    method = "commit",
    args = {boolean.class}
)
```

`boolean.class` và `Boolean.class` là hai đối tượng `Class` khác nhau. Tra cứu phương thức bằng reflection không áp dụng autoboxing để coi hai chữ ký này là một.

Các import liên quan trong những ví dụ trên gồm:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.Statement;

import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.executor.parameter.ParameterHandler;
import org.apache.ibatis.executor.resultset.ResultSetHandler;
import org.apache.ibatis.executor.statement.StatementHandler;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Signature;
```

## 5. Một `@Intercepts` có thể chứa nhiều signature

Một lớp interceptor có thể quan sát nhiều phương thức:

```java
@Intercepts({
    @Signature(
        type = Executor.class,
        method = "update",
        args = {MappedStatement.class, Object.class}
    ),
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
})
public class StatementTimingInterceptor implements Interceptor {
    // Một phương thức intercept(...) xử lý cả hai signature.
}
```

Các phần tử trong mảng là những điểm can thiệp được chấp nhận. Chúng không mô tả một chuỗi bắt buộc phải đi qua từ `update` sang `query` và cũng không quy định thứ tự thực thi plugin.

Không lặp lại `@Intercepts` trên cùng một lớp. Gom các điểm can thiệp vào mảng của một annotation. Thứ tự plugin là vấn đề của chuỗi đăng ký interceptor, độc lập với thứ tự các `@Signature` bên trong một lớp.

## 6. Overload của `Executor.query` là hai chữ ký riêng

Một tình huống dễ gây nhầm lẫn là `Executor.query` có các overload sau:

```java
<E> List<E> query(
    MappedStatement ms,
    Object parameter,
    RowBounds rowBounds,
    ResultHandler resultHandler
);

<E> List<E> query(
    MappedStatement ms,
    Object parameter,
    RowBounds rowBounds,
    ResultHandler resultHandler,
    CacheKey cacheKey,
    BoundSql boundSql
);
```

Signature bốn tham số không tự khớp với signature sáu tham số. Nếu mục tiêu là chấp nhận cả hai khi chúng được gọi qua proxy, hãy khai báo riêng:

```java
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
})
```

Các kiểu bổ sung được import như sau:

```java
import org.apache.ibatis.cache.CacheKey;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.session.ResultHandler;
import org.apache.ibatis.session.RowBounds;
```

Tuy nhiên, **khai báo cả hai không bảo đảm mỗi lần đọc dữ liệu sẽ kích hoạt interceptor hai lần**. Một lời gọi nội bộ từ overload này sang overload khác có thể diễn ra trên chính đối tượng đích hoặc trên delegate bên trong, không đi qua proxy của plugin. Khi đó signature của lời gọi nội bộ không có cơ hội được kiểm tra ở proxy ấy.

Ngược lại, nếu một luồng thực tế đi qua nhiều điểm đã được bọc, việc đo ở nhiều điểm có thể tạo các khoảng thời gian lồng nhau. Vì vậy, số lần quan sát được phải được xác nhận bằng một luồng kiểm thử cụ thể; không suy ra số lần từ số annotation.

Truy vấn trả về cursor cũng có đường gọi riêng. Một signature nhắm vào phương thức tên `query` không tự bao phủ mọi phương thức khác có ý nghĩa truy vấn.

## 7. Từ annotation đến lời gọi `intercept`

Luồng khái quát của một plugin có thể hình dung như sau:

```text
MyBatis tạo đối tượng Executor/Handler
        |
        v
Áp dụng các interceptor đã đăng ký
        |
        v
interceptor.plugin(target)
        |
        v
Plugin.wrap(target, interceptor)
        |
        +-- Không có interface phù hợp --> Giữ nguyên target
        |
        +-- Có interface phù hợp ------> Tạo proxy
                                           |
                                           v
                                 Một phương thức được gọi
                                           |
                         +-----------------+-----------------+
                         |                                   |
                 Khớp @Signature                     Không khớp
                         |                                   |
                         v                                   v
                 intercept(invocation)               Gọi tiếp target
```

Trong cơ chế chuẩn, MyBatis đọc `@Intercepts`, tra cứu các phương thức trong `@Signature` và dùng tập phương thức đó để quyết định khi nào gọi interceptor.

Ba điều kiện phải cùng có:

1. Interceptor đã được đăng ký vào đúng `Configuration` hoặc `SqlSessionFactory` đang thực thi mapper.
2. Đối tượng đích được MyBatis đưa qua cơ chế plugin, và `plugin(target)` thực sự tạo wrapper thích hợp.
3. Phương thức được gọi qua proxy khớp một chữ ký đã khai báo.

Annotation không tự đăng ký bean, không quét mapper và không khiến mọi lời gọi Java trên toàn ứng dụng trở thành điểm can thiệp.

Nếu tự override `plugin` rồi trả lại `target` mà không bọc, ví dụ sau làm mất tác dụng can thiệp của lớp đó:

```java
@Override
public Object plugin(Object target) {
    return target;
}
```

Đối với cách triển khai tường minh trong bài, dùng:

```java
@Override
public Object plugin(Object target) {
    return Plugin.wrap(target, this);
}
```

Cũng không nên giả định một lớp con tự nhận metadata của lớp cha. `@Intercepts` không được đánh dấu `@Inherited`; nếu thiết kế kế thừa interceptor, lớp interceptor thực sự được khởi tạo cần có khai báo phù hợp với cách MyBatis đọc annotation.

## 8. Ví dụ đầy đủ: đo thời gian thao tác ghi và query thông thường

Ví dụ sau nhắm vào `Executor.update` và overload `query` bốn tham số. Đây là lựa chọn có chủ đích để quan sát một điểm vào phổ biến của mapper thông thường, không phải lời khẳng định rằng plugin bao phủ mọi kiểu truy vấn và mọi đường gọi nội bộ.

```java
package com.example.mybatis;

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
        method = "update",
        args = {MappedStatement.class, Object.class}
    ),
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
})
public final class StatementTimingInterceptor implements Interceptor {

    private static final Logger LOG =
        Logger.getLogger(StatementTimingInterceptor.class.getName());

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        MappedStatement ms =
            (MappedStatement) invocation.getArgs()[0];

        long startedAt = System.nanoTime();
        boolean success = false;

        try {
            Object result = invocation.proceed();
            success = true;
            return result;
        } finally {
            long elapsedMicros = TimeUnit.NANOSECONDS.toMicros(
                System.nanoTime() - startedAt
            );

            LOG.log(
                Level.FINE,
                "statement={0}, method={1}, elapsedMicros={2}, success={3}",
                new Object[] {
                    ms.getId(),
                    invocation.getMethod().getName(),
                    elapsedMicros,
                    success
                }
            );
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        // Ví dụ này không dùng thuộc tính cấu hình.
    }
}
```

Những điểm cần chú ý:

- Cả hai signature đều có `MappedStatement` ở vị trí đầu, nên phép ép kiểu `getArgs()[0]` phù hợp với tập signature hiện tại. Nếu sau này thêm `commit(boolean)`, phải phân nhánh trước khi ép kiểu.
- `invocation.proceed()` gọi tiếp chuỗi xử lý. Ví dụ gọi đúng một lần và trả lại kết quả của nó.
- Khối `finally` cho phép ghi nhận cả đường thành công và đường phát sinh exception. Ví dụ không chuyển exception thành một kết quả bình thường.
- `System.nanoTime()` dùng để tính khoảng thời gian, không phải thời điểm lịch.
- `Level.FINE` cần được bật trong cấu hình logging nếu muốn thấy bản ghi.
- Plugin chỉ lưu logger dùng chung; dữ liệu của từng lời gọi nằm trong biến cục bộ. Không lưu `MappedStatement`, tham số nghiệp vụ hoặc trạng thái thời gian của một lần gọi vào field dùng chung.

Bản ghi `elapsedMicros` ở tầng `Executor` là thời gian qua điểm vào đó. Nó có thể bao gồm xử lý cache và ánh xạ kết quả, hoặc rất ngắn khi dữ liệu được lấy từ cache. Với batch, thời gian của `update` cũng không đồng nghĩa thời gian JDBC hoàn tất toàn bộ batch. Không đặt tên chỉ số này là “thời gian chạy SQL trên database” nếu chưa đo đúng tầng và đúng giai đoạn.

## 9. Đăng ký plugin là một bước riêng

Trong cấu hình XML MyBatis, đăng ký bằng tên lớp đầy đủ:

```xml
<plugins>
    <plugin interceptor="com.example.mybatis.StatementTimingInterceptor"/>
</plugins>
```

Đặt phần tử này vào vị trí hợp lệ trong cấu trúc `mybatis-config.xml` của dự án. Chỉ có annotation trong mã nguồn mà thiếu đăng ký thì MyBatis không có interceptor để áp dụng.

Với cấu hình Java, có thể thêm interceptor trước khi tạo các session và đối tượng thực thi:

```java
Configuration configuration = new Configuration();
configuration.addInterceptor(new StatementTimingInterceptor());

// Tiếp tục cấu hình environment, mapper và tạo SqlSessionFactory.
```

Trong dự án Spring Boot dùng MyBatis starter và cơ chế tự cấu hình thích hợp, cách thường dùng là khai báo một bean `Interceptor` để starter gắn vào `SqlSessionFactory`. Nếu ứng dụng tự tạo factory hoặc có nhiều factory, cần kiểm tra interceptor có thực sự nằm trong cấu hình của factory phục vụ mapper đang kiểm thử hay không.

Chọn một đường đăng ký phù hợp cho cùng một plugin. Đăng ký lại qua cả XML lẫn cấu hình khác có thể khiến nhiều instance cùng xuất hiện trong chuỗi và làm số lần log tăng ngoài dự kiến.

## 10. Kiểm tra annotation bằng reflection

Có thể kiểm chứng nhanh chữ ký ngay trong một bài kiểm thử:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.lang.reflect.Method;

import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Signature;
import org.junit.jupiter.api.Test;

class InterceptorSignatureTest {

    @Test
    void allDeclaredMethodsMustExist() throws Exception {
        Intercepts intercepts = StatementTimingInterceptor.class
            .getAnnotation(Intercepts.class);

        assertNotNull(intercepts);
        assertEquals(2, intercepts.value().length);

        for (Signature signature : intercepts.value()) {
            Method method = signature.type().getMethod(
                signature.method(),
                signature.args()
            );
            assertNotNull(method);
        }
    }
}
```

Kiểm tra này phát hiện sai tên, sai kiểu hoặc sai số lượng tham số theo API đang có trên classpath. Nó **chưa chứng minh** plugin được đăng ký, có interface được bọc đúng hoặc có lời gọi thực sự đi qua proxy. Các điều đó cần kiểm thử luồng thực thi.

## 11. Kiểm chứng với một mapper đơn giản

Với một cơ sở dữ liệu kiểm thử, có thể dùng hai thao tác:

```java
public interface UserMapper {
    int updateDisplayName(
        @Param("id") long id,
        @Param("name") String name
    );

    User findById(@Param("id") long id);
}
```

Trong ví dụ này, giả sử `updateDisplayName` ánh xạ tới một câu SQL `UPDATE`, còn `findById` ánh xạ tới `SELECT` thông thường.

Các bước xác nhận:

1. Tạo `SqlSessionFactory` có đăng ký interceptor.
2. Mở session, thực thi một lần `updateDisplayName` và một lần `findById`.
3. Quan sát `MappedStatement.getId()`, tên phương thức và số lượng tham số khi đi qua interceptor.
4. Xác nhận mapper vẫn trả đúng kết quả và cơ chế commit hoặc rollback của bài kiểm thử vẫn hoạt động.
5. Nếu muốn kiểm tra đường truy cập JDBC thay vì cache, dùng session mới hoặc kiểm soát rõ trạng thái cache trong bài kiểm thử.

Với cấu hình đơn giản và mapper trên, kỳ vọng quan sát một lời gọi `update` và một lời gọi `query` bốn tham số. Đây là kỳ vọng của luồng đã chọn, không phải một quy tắc đếm áp dụng cho truy vấn lồng nhau, cursor hoặc plugin khác làm phát sinh thêm lời gọi.

Khi tự động hóa kiểm thử, nên dùng interceptor ghi nhận sự kiện vào một bộ thu riêng của bài kiểm thử, rồi assert các thuộc tính cần thiết. Tránh phụ thuộc vào định dạng log hoặc bộ đếm dùng chung giữa nhiều bài kiểm thử chạy song song.

Một ma trận kiểm tra hữu ích:

| Tình huống | Điều cần xác nhận |
|---|---|
| Ghi dữ liệu thành công | Có lời gọi `update`, kết quả không bị thay đổi |
| Đọc bằng mapper thông thường | Đúng overload `query` được quan sát |
| SQL gây lỗi | Lỗi vẫn đến bên gọi, khối đo vẫn kết thúc |
| Đọc lại khi cache có thể có dữ liệu | Không đồng nhất số lần intercept với số lần JDBC query |
| Không đăng ký plugin | Không có sự kiện từ interceptor |
| Sai `args` trong annotation | Lỗi tra cứu phương thức được phát hiện khi bọc target hoặc khởi tạo luồng liên quan |

## 12. Các lỗi khai báo thường gặp

| Biểu hiện | Nguyên nhân có thể có | Cách xử lý |
|---|---|---|
| Không tìm được phương thức trong interface | Sai tên, số lượng hoặc kiểu trong `args` | Đối chiếu đúng khai báo phương thức của API trên classpath |
| Có annotation nhưng không có log | Plugin chưa đăng ký, sai factory hoặc mức log chưa bật | Kiểm tra configuration thực tế và cấu hình logging |
| `query` bốn tham số hoạt động, sáu tham số không được ghi nhận | Chỉ một overload đi qua proxy trong luồng đó | Theo dõi đường gọi thực tế; không giả định lời gọi nội bộ đi qua wrapper |
| Plugin không bao phủ cursor | Chỉ khai báo phương thức `query` | Chọn thêm đúng phương thức và chữ ký dành cho cursor nếu đó là mục tiêu |
| Không có tác dụng sau khi override `plugin` | Trả lại `target` thay vì tạo wrapper | Dùng `Plugin.wrap(target, this)` cho cơ chế chuẩn |
| Số lần đo tăng bất thường | Đăng ký trùng hoặc quan sát nhiều điểm trong cùng luồng | Kiểm tra chuỗi interceptor và quan hệ giữa các điểm đo |
| Ép kiểu tham số bị lỗi | Nhiều signature có bố cục `args` khác nhau | Phân nhánh theo phương thức và chữ ký trước khi đọc đối số |
| Khai báo trên lớp cha nhưng lớp con bị báo thiếu annotation | `@Intercepts` không được kế thừa tự động | Khai báo trên lớp interceptor thực sự được tạo |

Lỗi signature không hợp lệ thường được phát hiện khi MyBatis xây dựng wrapper cho một đối tượng đích; tùy thời điểm ứng dụng tạo executor hoặc handler, nó có thể xuất hiện lúc khởi động hoặc khi thực thi thao tác đầu tiên liên quan. Không dùng tiêu chí “ứng dụng đã khởi động” để kết luận mọi signature đều hợp lệ.

## 13. Chọn điểm can thiệp theo điều cần biết

Trước khi viết annotation, diễn đạt mục tiêu bằng một câu cụ thể:

- “Tôi muốn biết mapper statement nào được gọi và thời gian qua tầng executor”: bắt đầu từ `Executor`.
- “Tôi muốn quan sát lúc JDBC statement được chuẩn bị”: xem `StatementHandler.prepare`.
- “Tôi muốn quan sát bước gán tham số”: xem `ParameterHandler.setParameters`.
- “Tôi muốn quan sát giai đoạn ánh xạ result set”: xem `ResultSetHandler.handleResultSets`.

Sau đó ghi ra chữ ký đầy đủ, kiểm tra đúng API và xác nhận đường gọi bằng một tình huống nhỏ. Chọn được phương thức tồn tại mới giải quyết phần cú pháp; chọn được tầng có ý nghĩa với mục tiêu mới giải quyết phần thiết kế.

Không nên thêm tất cả signature chỉ để “chắc chắn bắt được”. Mỗi điểm can thiệp làm tăng phạm vi xử lý, số dạng đối số và nguy cơ đo lặp. Một plugin dễ hiểu có tập signature nhỏ, mục tiêu rõ và bằng chứng kiểm thử phù hợp.

## 14. Tự kiểm tra kiến thức

**Vì sao `User.class` không thay được `Object.class` trong signature của `Executor.update`?**

Vì annotation mô tả kiểu tham số khai báo của phương thức, còn `User` chỉ có thể là kiểu thực tế của giá trị được truyền vào. Plugin không dùng kiểu runtime của tham số nghiệp vụ để chọn overload.

**Khai báo hai overload `query` có bắt buộc tạo hai sự kiện cho mỗi lệnh SELECT không?**

Không. Chỉ lời gọi đi qua proxy và khớp chữ ký mới bị intercept. Lời gọi nội bộ hoặc lời gọi trên delegate có thể không đi qua proxy đó.

**Vì sao plugin có `@Intercepts` đúng vẫn không chạy?**

Có thể chưa đăng ký vào đúng factory, `plugin` không tạo wrapper, luồng đang gọi phương thức khác hoặc lời gọi không qua proxy. Nếu kiểm tra bằng log, còn phải xác nhận mức log đang bật.

**`@Signature(type = StatementHandler.class, method = "prepare", args = {Connection.class, int.class})` có tương đương bản dùng `Integer.class` không?**

Không. Reflection phân biệt kiểu primitive và wrapper; cần dùng đúng kiểu của phương thức trong phiên bản API đang sử dụng.

**Muốn chỉ theo dõi `UserMapper.findById` thì điền tên đó vào `method` được không?**

Không. Vẫn chọn phương thức hạ tầng như `Executor.query`, rồi dùng `MappedStatement.getId()` để lọc statement cần quan sát.

Cách đọc vững chắc một khai báo là: `@Intercepts` tập hợp các điểm được chọn, mỗi `@Signature` xác định chính xác một phương thức, còn proxy và đường đăng ký quyết định lời gọi thực tế có đi qua điểm đó hay không.