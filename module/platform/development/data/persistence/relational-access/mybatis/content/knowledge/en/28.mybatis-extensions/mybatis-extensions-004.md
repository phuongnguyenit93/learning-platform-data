# Các điểm can thiệp Executor, StatementHandler, ParameterHandler và ResultSetHandler

MyBatis cho phép ứng dụng Java chủ động viết SQL và ánh xạ dữ liệu thông qua Mapper, `SqlSession`, `resultMap` và `TypeHandler`. Khi cần bổ sung hành vi dùng chung như đo thời gian, theo dõi truy vấn hoặc kiểm soát một bước xử lý JDBC, MyBatis cung cấp cơ chế plugin dựa trên `Interceptor`.

Một plugin không đứng ở mọi dòng trong quá trình thực thi. Nó bao quanh một số lời gọi phương thức trên bốn giao diện: `Executor`, `StatementHandler`, `ParameterHandler` và `ResultSetHandler`. Chọn đúng giao diện quyết định plugin quan sát được gì, chi phí mà nó tạo ra và những bảo đảm nào cần giữ nguyên.

Bài này tập trung vào bốn điểm can thiệp trong MyBatis 3, cách khai báo chữ ký phương thức, các giới hạn do proxy và cache, cùng cách chọn vị trí mở rộng phù hợp.

## 1. Nhìn một truy vấn theo các tầng

Xét lời gọi Mapper sau:

```java
List<OrderSummary> findByCustomerId(@Param("customerId") long customerId);
```

```xml
<select id="findByCustomerId" resultType="com.example.OrderSummary">
  SELECT id, total_amount, created_at
  FROM orders
  WHERE customer_id = #{customerId}
  ORDER BY created_at DESC, id DESC
</select>
```

Đối với một truy vấn cần truy cập cơ sở dữ liệu, luồng xử lý có thể hình dung như sau:

```mermaid
sequenceDiagram
    participant M as Mapper / SqlSession
    participant E as Executor
    participant S as StatementHandler
    participant P as ParameterHandler
    participant DB as JDBC / Database
    participant R as ResultSetHandler
    M->>E: query(mappedStatement, parameter, ...)
    E->>E: Xử lý cache và chọn chiến lược thực thi
    E->>S: prepare(connection, timeout) khi cần Statement mới
    S->>DB: Tạo Statement / PreparedStatement
    E->>S: parameterize(statement)
    S->>P: setParameters(preparedStatement)
    P->>DB: Bind giá trị vào các dấu ?
    E->>S: query(statement, resultHandler)
    S->>DB: Thực thi SQL
    S->>R: handleResultSets(statement)
    R->>DB: Đọc ResultSet
    R-->>S: Kết quả đã ánh xạ
    S-->>E: Kết quả truy vấn
    E-->>M: Kết quả
```

Đây là sơ đồ khái quát, không phải lời hứa rằng mỗi lời gọi Mapper đều chạy đủ các bước. Cache hit có thể kết thúc ở `Executor`; statement đã được tái sử dụng có thể không cần `prepare`; batch có thể mới xếp lệnh mà chưa thực thi tại cơ sở dữ liệu. Cursor cũng có cách đọc kết quả khác danh sách được nạp ngay.

| Điểm can thiệp | Câu hỏi chính mà nó trả lời | Dữ liệu có sẵn qua giao diện |
|---|---|---|
| `Executor` | MyBatis đang thực hiện tác vụ nào? | `MappedStatement`, đối tượng tham số, `RowBounds`, `ResultHandler`; một số overload có `CacheKey` và `BoundSql` |
| `StatementHandler` | JDBC statement sẽ được chuẩn bị và thực thi thế nào? | `BoundSql`, statement và các tham số của phương thức đang gọi |
| `ParameterHandler` | Giá trị Java được gắn vào JDBC như thế nào? | Đối tượng tham số và `PreparedStatement` khi gọi `setParameters` |
| `ResultSetHandler` | Kết quả JDBC được chuyển về Java như thế nào? | Statement hoặc CallableStatement tùy phương thức; kết quả trả về sau khi ánh xạ |

Các dữ liệu trong bảng không phải lúc nào cũng nằm trong `invocation.getArgs()`. Ví dụ `StatementHandler.getBoundSql()` là phương thức giao diện, còn `ParameterHandler.setParameters(...)` chỉ nhận `PreparedStatement`.

## 2. Plugin hoạt động qua proxy và chữ ký chính xác

Một interceptor triển khai giao diện sau:

```java
public interface Interceptor {
    Object intercept(Invocation invocation) throws Throwable;
    // MyBatis 3 có các phương thức hỗ trợ plugin và properties.
}
```

Thông tin chặn được khai báo bằng `@Intercepts` và các `@Signature`:

```java
@Intercepts({
    @Signature(
        type = ParameterHandler.class,
        method = "setParameters",
        args = {PreparedStatement.class}
    )
})
```

`type`, tên phương thức và danh sách kiểu tham số phải khớp chính xác phương thức trên giao diện MyBatis. `Integer.class` khác `int.class`; `PreparedStatement.class` khác `Statement.class`; overload bốn tham số khác overload sáu tham số.

MyBatis áp dụng chuỗi plugin khi tạo các đối tượng hỗ trợ thực thi. `Plugin.wrap(target, interceptor)` dùng proxy để chuyển các lời gọi phù hợp vào `intercept(...)`. Trong interceptor:

- `invocation.getTarget()` là đối tượng được proxy hiện tại bao quanh; đối tượng đó cũng có thể là một proxy khác.
- `invocation.getMethod()` mô tả phương thức đang được gọi.
- `invocation.getArgs()` chứa tham số của đúng phương thức đó; phương thức không có tham số có thể không có mảng đối số hữu ích.
- `invocation.proceed()` tiếp tục chuỗi gọi và trả lại kết quả của phương thức gốc.

Một interceptor quan sát thông thường gọi `proceed()` đúng một lần và trả nguyên kết quả. Gọi hai lần có thể thực thi lại câu lệnh ghi; bỏ qua lời gọi này có thể làm mất tác vụ. Chỉ chủ động thay thế kết quả hoặc chặn thực thi khi đó chính là hợp đồng đã được thiết kế cho plugin.

### Giới hạn quan trọng: chỉ lời gọi đi qua proxy mới bị chặn

Một đối tượng gọi trực tiếp phương thức khác trên chính nó không tự đi vòng qua proxy. Vì vậy, khai báo chặn một overload không có nghĩa plugin sẽ quan sát mọi lần overload đó chạy bên trong đối tượng.

Tương tự, việc `Executor` gọi một phương thức nội bộ hoặc một đối tượng JDBC không biến phương thức đó thành điểm mở rộng. `Connection`, `PreparedStatement` và `ResultSet` không tự trở thành mục tiêu của cơ chế plugin MyBatis chỉ vì chúng xuất hiện trong quá trình thực thi.

## 3. Executor: quan sát tác vụ và điều phối thực thi

`Executor` là điểm phù hợp khi cần gắn hành vi với một mapped statement, ví dụ `com.example.OrderMapper.findByCustomerId`.

Một số chữ ký thường gặp:

```java
int update(MappedStatement ms, Object parameter);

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

<E> Cursor<E> queryCursor(
    MappedStatement ms,
    Object parameter,
    RowBounds rowBounds
);

List<BatchResult> flushStatements();
```

Các chữ ký trong bài là những ví dụ trọng tâm, không phải danh sách đầy đủ mọi phương thức của từng giao diện. Khi triển khai cần đối chiếu giao diện trong đúng dependency MyBatis mà dự án đang dùng.

### 3.1. Tại sao tên update còn áp dụng cho INSERT và DELETE?

Ở tầng `Executor`, phương thức `update(...)` phục vụ các mapped statement ghi dữ liệu, gồm `INSERT`, `UPDATE` và `DELETE`. Nếu cần phân loại, dùng `MappedStatement.getSqlCommandType()`; không suy đoán từ tên phương thức Mapper hoặc từ tiền tố chuỗi SQL.

`MappedStatement.getId()` cung cấp định danh ổn định để ghi metric và log. Định danh này thường hữu ích hơn việc dùng nguyên văn SQL, vì SQL động có nhiều biến thể và có thể khiến số lượng nhãn metric tăng mạnh.

### 3.2. Hai overload query không thay thế cho nhau

Luồng gọi thông thường từ `SqlSession` sử dụng `query(...)` bốn tham số. Trong quá trình xử lý, executor có thể tạo `BoundSql`, tính `CacheKey` rồi gọi overload sáu tham số bằng lời gọi nội bộ.

Khi lời gọi nội bộ không đi qua proxy, plugin chỉ chặn overload sáu tham số có thể bỏ lỡ truy vấn xuất phát từ Mapper. Ngược lại, đăng ký cả hai overload không bảo đảm một sự kiện duy nhất cho mỗi truy vấn trong mọi cấu hình plugin. Một plugin khác có thể chủ động gọi tiếp một overload qua proxy.

Vì vậy:

1. Đăng ký chữ ký tương ứng với luồng vào cần theo dõi.
2. Kiểm thử đường gọi thực tế với phiên bản và các plugin đang cài.
3. Nếu cần tính một thao tác logic đúng một lần, xác định cơ chế tương quan hoặc độ sâu lời gọi; không mặc định số lần interceptor chạy luôn bằng số lần Mapper được gọi.

### 3.3. Ý nghĩa khi có cache

Plugin `Executor.query(...)` có thể quan sát truy vấn trả từ local cache hoặc second-level cache khi lời gọi đầu vào đi qua proxy. Tuy nhiên, `StatementHandler`, `ParameterHandler` và `ResultSetHandler` chỉ được tạo hoặc gọi khi luồng thực thi thực sự đi tới các bước tương ứng.

Do đó, một metric tại `Executor` thường đo thời gian phục vụ tác vụ ở tầng MyBatis, gồm xử lý cache, truy cập JDBC và ánh xạ kết quả khi có. Nó không tự chứng minh rằng SQL đã được gửi đến cơ sở dữ liệu.

### 3.4. Batch làm thay đổi cách hiểu kết quả

Với `ExecutorType.BATCH`, `update(...)` có thể chỉ thêm lệnh vào batch. Giá trị trả về ở bước này không nên được hiểu như số dòng đã cập nhật thực tế. Kết quả thực thi batch xuất hiện khi flush; lỗi JDBC cũng có thể chỉ phát sinh lúc flush hoặc commit.

Plugin muốn đo ghi dữ liệu theo batch cần phân biệt:

- Thời gian xếp lệnh.
- Thời gian flush.
- Kết quả `BatchResult` sau flush.
- Ranh giới commit hoặc rollback của giao dịch.

Chặn `update(...)` rồi ghi “đã lưu thành công N dòng” ngay lập tức có thể tạo báo cáo sai.

## 4. StatementHandler: làm việc với SQL và statement vật lý

`StatementHandler` tổ chức việc chuẩn bị statement, gắn tham số và thực thi qua JDBC. Những chữ ký tiêu biểu gồm:

```java
Statement prepare(Connection connection, Integer transactionTimeout);
void parameterize(Statement statement);
void batch(Statement statement);
int update(Statement statement);
<E> List<E> query(Statement statement, ResultHandler resultHandler);
<E> Cursor<E> queryCursor(Statement statement);
BoundSql getBoundSql();
```

### 4.1. prepare quan sát thời điểm tạo statement

`prepare(...)` chạy khi cần chuẩn bị statement mới. Nó phù hợp để theo dõi thời gian chuẩn bị hoặc kiểm tra một điều kiện liên quan đến statement. Nó không phải bộ đếm đáng tin cậy cho số lần thực thi SQL, vì executor có thể tái sử dụng statement.

Đối số thứ hai là `Integer` và biểu diễn timeout giao dịch truyền vào bước chuẩn bị. Nếu plugin điều chỉnh timeout trên JDBC statement, nó phải tôn trọng cấu hình statement và thời gian còn lại của giao dịch. Tăng timeout tùy ý có thể phá kỳ vọng của tầng quản lý giao dịch.

### 4.2. query và update bao quanh thực thi và xử lý kết quả

Chặn `StatementHandler.query(...)` thường gần hoạt động JDBC hơn chặn `Executor.query(...)`. Tuy nhiên, thời gian của nó thường bao gồm cả thực thi JDBC và đọc, ánh xạ kết quả trước khi trả về. Không nên đặt tên metric này là “thời gian database thuần túy”.

Nếu cần phân tách thời gian JDBC theo cách độc lập với MyBatis, cơ chế quan sát tại `DataSource` hoặc driver có thể phù hợp hơn. Ngay cả đo tại JDBC cũng cần diễn giải rõ thời gian chờ mạng và thời điểm driver thực sự đọc dữ liệu.

### 4.3. BoundSql là SQL sau khi dựng SQL động

Có thể lấy `BoundSql` qua giao diện:

```java
StatementHandler handler = (StatementHandler) invocation.getTarget();
BoundSql boundSql = handler.getBoundSql();
String sql = boundSql.getSql();
List<ParameterMapping> mappings = boundSql.getParameterMappings();
```

`BoundSql.getSql()` thường chứa các dấu `?` đối với tham số được bind. Nó không phải chuỗi SQL đã thay giá trị để chạy lại nguyên văn. Tham số từ `${...}` lại được chèn trực tiếp trong quá trình dựng SQL, nên ghi nguyên văn `BoundSql` vẫn có thể làm lộ dữ liệu hoặc thông tin nhạy cảm.

`ParameterMapping` mô tả thứ tự và cách bind các tham số. `BoundSql` còn có additional parameters, chẳng hạn biến do `<foreach>` hoặc `<bind>` tạo ra. Thao tác sao chép `BoundSql` mà bỏ quên phần này dễ làm truy vấn động thất bại.

### 4.4. Rủi ro khi sửa SQL quá muộn

Đến lúc `StatementHandler.prepare(...)` được gọi, executor có thể đã tính `CacheKey` từ SQL, tham số và các thành phần khác. Nếu plugin thay đổi SQL ở đây nhưng vẫn dùng khóa cache cũ, hai truy vấn khác nghĩa có thể bị xem là cùng một truy vấn.

Ví dụ, SQL được bổ sung điều kiện `tenant_id` ở bước chuẩn bị nhưng khóa cache không phân biệt tenant. Một kết quả đã cache có thể được dùng lại trước cả khi plugin chuẩn bị statement được chạy. Đây là lỗi nghiêm trọng nếu dữ liệu có phân vùng theo tenant hoặc quyền truy cập.

Nguyên tắc thiết kế là mọi dữ liệu làm thay đổi ý nghĩa truy vấn phải được phản ánh nhất quán trước hoặc trong bước xác định danh tính cache. Tắt second-level cache không tự giải quyết local cache. Với điều kiện nghiệp vụ rõ ràng, biểu diễn điều kiện trong Mapper SQL và tham số ngay từ đầu thường dễ kiểm chứng hơn.

Nếu buộc phải xây plugin biến đổi SQL, cần thiết kế đồng thời SQL, `ParameterMapping`, additional parameters, `CacheKey`, phân trang và mọi đường gọi có thể trả từ cache. Việc sửa được chuỗi SQL chưa đủ để kết luận plugin đúng.

## 5. ParameterHandler: ranh giới bind tham số JDBC

`ParameterHandler` có hai phương thức cơ bản:

```java
Object getParameterObject();
void setParameters(PreparedStatement preparedStatement);
```

Trong `DefaultParameterHandler`, việc bind tham số dựa trên `ParameterMapping`, đối tượng tham số, additional parameters và `TypeHandler` tương ứng. `CallableStatement` là một dạng `PreparedStatement`, nhưng OUT parameters có quy tắc xử lý riêng.

### 5.1. Phù hợp để quan sát một lượt bind

Chặn `setParameters(...)` giúp biết MyBatis đang gắn tham số cho statement nào về mặt thời điểm và có thể đo thời gian bind. Nó không tự cung cấp danh sách mọi giá trị đã được resolve chỉ qua đối số của phương thức, vì đối số đó là JDBC statement.

`getParameterObject()` cũng không luôn trả về một POJO nghiệp vụ. Nó có thể là:

- Một giá trị đơn như `Long`.
- Một DTO.
- Một map tham số do `@Param` tạo ra.
- Một cấu trúc chứa list, collection hoặc nhiều tham số.

Đọc tùy ý một thuộc tính như `parameterObject.customerId` trong plugin dùng chung sẽ thất bại với nhiều loại Mapper. Muốn quan sát giá trị cần có thiết kế resolve tham số đầy đủ và quy tắc che dữ liệu; không dùng phép nối chuỗi để tạo SQL đã thay giá trị giả định.

### 5.2. Khi nào dùng TypeHandler?

Nếu yêu cầu là chuyển đổi một loại giá trị giữa Java và JDBC, ví dụ enum nghiệp vụ, JSON hoặc kiểu định danh riêng, `TypeHandler` thường là điểm mở rộng trực tiếp hơn. `ParameterHandler` xử lý cả lượt bind của statement; `TypeHandler` xử lý quy ước đọc hoặc ghi của một giá trị.

| Yêu cầu | Điểm mở rộng thường phù hợp |
|---|---|
| Đo thời gian toàn bộ lượt bind | Plugin `ParameterHandler.setParameters` |
| Chuyển enum Java thành mã lưu trong cột | `TypeHandler` |
| Đọc JSON từ cột thành kiểu Java | `TypeHandler` cùng cấu hình ánh xạ |
| Thêm điều kiện lọc dữ liệu theo tenant | Thiết kế SQL và tham số; nếu dùng plugin cần xử lý thêm cache |
| Kiểm tra dữ liệu hợp lệ theo nghiệp vụ | Tầng nghiệp vụ hoặc validation trước Mapper |

Một plugin can thiệp tham số ở bước bind cũng có thể làm lệch danh tính cache nếu giá trị thực thi khác giá trị dùng để tính cache key. Chuyển đổi hoặc mã hóa dữ liệu không chỉ là gọi một setter JDBC khác; cần xác định rõ quy ước dữ liệu, khả năng truy vấn và cách cache nhìn thấy giá trị đó.

## 6. ResultSetHandler: từ JDBC về đối tượng Java

Các chữ ký trọng tâm:

```java
<E> List<E> handleResultSets(Statement statement);
<E> Cursor<E> handleCursorResultSets(Statement statement);
void handleOutputParameters(CallableStatement callableStatement);
```

`ResultSetHandler` xử lý việc đọc kết quả theo cấu hình như `resultMap`, ánh xạ tự động, constructor mapping, association, collection và các `TypeHandler` liên quan.

### 6.1. Can thiệp sau proceed với kết quả đã ánh xạ

Với truy vấn trả danh sách thông thường, interceptor có thể gọi `proceed()` rồi quan sát kết quả đã được ánh xạ. Việc đo thời gian ở `handleResultSets(...)` giúp tập trung vào giai đoạn đọc và ánh xạ hơn so với `Executor`, nhưng vẫn có thể gồm thời gian driver lấy thêm dữ liệu, nested query và xử lý khác phát sinh khi ánh xạ.

Không nên thay đổi đối tượng kết quả chỉ để phục vụ trình bày, chẳng hạn đổi số tiền thành chuỗi có ký hiệu tiền tệ. Việc này khiến kiểu trả về và hành vi cache khó dự đoán. Hãy giữ quy ước dữ liệu ở Mapper và chuyển sang DTO trình bày ở tầng thích hợp.

### 6.2. ResultHandler làm thay đổi cách thu thập kết quả

Nếu người gọi cung cấp `ResultHandler`, các đối tượng có thể được chuyển cho callback trong quá trình đọc. Kích thước danh sách mà `handleResultSets(...)` trả về không nhất thiết phản ánh số đối tượng đã xử lý qua callback.

Vì vậy, không được lấy `((List<?>) result).size()` làm bộ đếm duy nhất cho mọi loại truy vấn. Cần xác định chỉ số muốn đo là số hàng JDBC, số đối tượng cha sau ghép `resultMap`, số callback hay số phần tử trả về cho Mapper. Những con số này có thể khác nhau.

### 6.3. Cursor đọc dữ liệu muộn

`handleCursorResultSets(...)` trả về `Cursor`, còn việc đọc và ánh xạ có thể tiếp tục khi người gọi duyệt cursor. Thời gian tạo cursor không phải tổng thời gian tiêu thụ kết quả.

Plugin không được duyệt hết cursor chỉ để đếm hoặc ghi log, vì điều đó thay đổi hành vi streaming và có thể tiêu thụ dữ liệu trước người gọi. Nếu cần theo dõi toàn bộ vòng đời, phải thiết kế lớp bao cursor giữ đúng hợp đồng duyệt, đóng tài nguyên và xử lý lỗi.

### 6.4. Stored procedure và OUT parameters

`handleOutputParameters(CallableStatement)` xử lý tham số đầu ra của stored procedure theo cấu hình parameter mapping. Chặn riêng `handleResultSets(...)` sẽ không bao phủ đầy đủ các kết quả trả qua OUT parameters.

Khi thủ tục có cả result set và OUT parameters, hãy xác định rõ dữ liệu nào cần quan sát và tại thời điểm nào. Không suy luận rằng một lần gọi thủ tục chỉ tạo ra một danh sách kết quả.

## 7. Ví dụ plugin đo thời gian ở Executor

Ví dụ sau dành cho Java 17+, dùng `System.Logger` để không phụ thuộc thêm thư viện log. Nó theo dõi truy vấn thông thường và tác vụ ghi tại điểm vào `Executor`, không ghi nội dung SQL hay giá trị tham số.

```java
package com.example.mybatis;

import java.util.Properties;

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
public final class ExecutorTimingInterceptor implements Interceptor {
    private static final System.Logger LOGGER =
        System.getLogger(ExecutorTimingInterceptor.class.getName());

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        MappedStatement ms = (MappedStatement) invocation.getArgs()[0];
        String operation = invocation.getMethod().getName();
        long startedAt = System.nanoTime();
        boolean succeeded = false;

        try {
            Object result = invocation.proceed();
            succeeded = true;
            return result;
        } finally {
            double elapsedMs =
                (System.nanoTime() - startedAt) / 1_000_000.0;

            // Không để lỗi của cơ chế quan sát thay thế kết quả/lỗi SQL.
            try {
                LOGGER.log(
                    System.Logger.Level.DEBUG,
                    "mapper=" + ms.getId()
                        + ", operation=" + operation
                        + ", command=" + ms.getSqlCommandType()
                        + ", succeeded=" + succeeded
                        + ", elapsedMs=" + elapsedMs
                );
            } catch (RuntimeException loggingFailure) {
                // Ứng dụng thực tế cần chính sách giám sát lỗi log riêng.
            }
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        // Ví dụ này không dùng cấu hình bên ngoài.
    }
}
```

Đăng ký trong cấu hình MyBatis thuần:

```xml
<configuration>
  <plugins>
    <plugin interceptor="com.example.mybatis.ExecutorTimingInterceptor"/>
  </plugins>
</configuration>
```

Với tích hợp Spring Boot có hỗ trợ thu nhận `Interceptor` bean, có thể khai báo bean tương ứng trong cấu hình ứng dụng. Khi tự dựng nhiều `SqlSessionFactory`, cần kiểm tra interceptor đã được gắn vào đúng factory. Tránh đăng ký cùng một instance logic qua cả XML và cấu hình Java mà không chủ ý, vì có thể tạo ra hai lớp proxy và hai bản ghi cho một lời gọi.

Các giới hạn có chủ ý của ví dụ:

- Chỉ chặn overload `query` bốn tham số và `update`; không tuyên bố bao phủ cursor, flush, commit hoặc mọi overload.
- `succeeded=true` có nghĩa lời gọi được chặn đã trả bình thường. Nó không chứng minh giao dịch đã commit; với batch, SQL có thể chưa được thực thi ngay.
- Thời gian gồm công việc ở tầng MyBatis nằm trong lời gọi, có thể có cache hit, đọc và ánh xạ kết quả.
- Việc đo không làm thay đổi SQL, tham số, kiểu kết quả hoặc số lần gọi `proceed()`.

## 8. Thứ tự plugin và trạng thái dùng chung

Giả sử MyBatis áp dụng plugin A rồi plugin B lên cùng một target:

```text
B(A(target))
```

Khi lời gọi được cả hai plugin chặn, trình tự sẽ là:

```text
B trước → A trước → target → A sau → B sau
```

Plugin được áp dụng sau thường nằm ngoài plugin trước. Do đó, thời gian mà B đo có thể bao gồm công việc của A; dữ liệu mà B quan sát trước khi `proceed()` có thể khác dữ liệu mà A quan sát sau khi một plugin đã biến đổi tham số.

Khi dùng Spring Boot hoặc framework tích hợp, cần kiểm tra thứ tự thực tế mà các interceptor được đưa vào `Configuration`, không chỉ thứ tự các lớp trong mã nguồn.

Interceptor thường được dùng chung cho nhiều session và nhiều luồng. Không lưu `MappedStatement`, tham số của yêu cầu hiện tại, thời điểm bắt đầu hoặc tenant hiện tại vào field mutable của interceptor. Dùng biến local cho từng invocation; cấu hình dùng chung cần bất biến hoặc được đồng bộ phù hợp. Nếu có `ThreadLocal`, phải dọn trong `finally` và đánh giá rõ cách truyền ngữ cảnh qua luồng hoặc tác vụ bất đồng bộ.

## 9. Chọn điểm can thiệp theo yêu cầu

| Yêu cầu | Điểm khởi đầu | Điều cần xác minh |
|---|---|---|
| Đo thời gian một tác vụ Mapper trả danh sách | `Executor.query` | Cache hit, nested query, overload, giao dịch |
| Theo dõi INSERT/UPDATE/DELETE | `Executor.update` | Loại lệnh và executor batch |
| Theo dõi chuẩn bị JDBC statement | `StatementHandler.prepare` | Statement được tái sử dụng có thể bỏ qua bước này |
| Quan sát SQL đã dựng từ XML động | `StatementHandler.getBoundSql` ở một hook phù hợp | Không coi SQL chứa `?` là SQL đã thay giá trị |
| Đo lượt bind tham số | `ParameterHandler.setParameters` | Tham số nhiều hình dạng và dữ liệu nhạy cảm |
| Theo dõi đọc và ánh xạ danh sách | `ResultSetHandler.handleResultSets` | ResultHandler, resultMap ghép nhiều hàng, nested query |
| Theo dõi truy vấn streaming | Các đường `queryCursor` và vòng đời cursor | Thời điểm tạo khác thời điểm tiêu thụ hết |
| Theo dõi OUT parameters | `ResultSetHandler.handleOutputParameters` | Cấu hình CallableStatement và parameter mapping |
| Chuyển đổi kiểu của một cột | `TypeHandler` | Quy ước cả chiều ghi và đọc |

Một hành vi có thể cần nhiều điểm can thiệp, nhưng không nên gom metric từ nhiều tầng rồi cộng chúng thành tổng thời gian. Các khoảng đo thường bao nhau; cộng trực tiếp sẽ đếm trùng.

## 10. Các tình huống cần kiểm chứng trước khi dùng plugin thật

Một plugin hoạt động với một câu SELECT đơn giản vẫn có thể sai ở những đường khác. Bộ kiểm chứng nên xuất phát từ hợp đồng của plugin:

1. **Cache:** chạy cùng truy vấn trong một session, chạy qua các session có second-level cache, rồi thay đổi dữ liệu hoặc ngữ cảnh làm thay đổi kết quả. Kiểm tra cả kết quả lẫn số lần hook được gọi.
2. **SQL động:** kiểm tra `<if>`, `<foreach>`, `<bind>`, collection rỗng và tham số null nếu plugin đụng tới SQL hoặc binding.
3. **Loại executor:** kiểm tra SIMPLE, REUSE hoặc BATCH đúng với cấu hình ứng dụng; phân biệt xếp batch với flush.
4. **Dạng kết quả:** kiểm tra list, DTO ghép từ nhiều hàng, `ResultHandler`, cursor và stored procedure nếu phạm vi plugin có bao phủ chúng.
5. **Lỗi và giao dịch:** kiểm tra lỗi JDBC, lỗi chuyển kiểu, rollback và trường hợp log thất bại. Plugin quan sát không được tự commit, tự rollback hoặc che lỗi gốc.
6. **Nhiều plugin:** kiểm tra số lần chạy và thứ tự khi kết hợp phân trang, tracing hoặc biến đổi SQL.
7. **Đồng thời:** xác minh các lời gọi từ nhiều luồng không lẫn tham số, tenant hay thời gian đo.

Nếu mục tiêu là quan sát, một tiêu chí thiết yếu là kết quả nghiệp vụ và hành vi giao dịch vẫn giữ đúng hợp đồng khi bật plugin. Nếu mục tiêu là biến đổi truy vấn, hợp đồng cần mô tả chính xác thay đổi và các đường cache, tham số, phân trang mà nó phải duy trì nhất quán.

## 11. Những nguyên tắc cần giữ

`Executor` nhìn thấy tác vụ ở tầng MyBatis; `StatementHandler` nhìn thấy việc chuẩn bị và thực thi JDBC; `ParameterHandler` xử lý lượt bind; `ResultSetHandler` xử lý kết quả và ánh xạ. Không có một điểm duy nhất mặc nhiên bao phủ cache, batch, cursor và mọi loại kết quả.

Chọn điểm can thiệp bằng dữ liệu và thời điểm thực sự cần, khai báo đúng chữ ký phương thức, giữ hợp đồng `proceed()` và kiểm chứng đường gọi qua proxy. Với thay đổi SQL hoặc tham số, luôn xem xét đồng thời danh tính cache và binding; với đo thời gian, đặt tên chỉ số theo đúng công việc nằm trong khoảng đo.