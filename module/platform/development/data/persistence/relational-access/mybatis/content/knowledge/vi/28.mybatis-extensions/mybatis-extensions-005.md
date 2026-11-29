# Kiểm soát phạm vi và thứ tự thực thi plugin

Plugin giúp đưa xử lý dùng chung vào đường thực thi MyBatis: đo thời gian, theo dõi truy vấn, kiểm tra chính sách hoặc biến đổi SQL. Nhưng một plugin đúng khi chạy riêng vẫn có thể gây lỗi khi áp dụng nhầm mapper, chạy hai lần hoặc đứng sai vị trí so với plugin khác.

Trong ứng dụng dùng MyBatis để chủ động viết SQL và ánh xạ dữ liệu về đối tượng Java, cần trả lời rõ ba câu hỏi trước khi thêm plugin:

1. Plugin được cài vào `SqlSessionFactory` nào và chặn phương thức nào?
2. Trong những lời gọi đó, statement nào thật sự thuộc phạm vi xử lý?
3. Khi nhiều plugin cùng hoạt động, plugin nào thấy dữ liệu trước, plugin nào thấy dữ liệu sau?

Bài này tập trung vào cách kiểm soát ba yếu tố đó, đồng thời nối chúng với cache, giao dịch, batch và tích hợp Spring Boot.

## 1. Phân biệt bốn lớp phạm vi

Không nên dùng một khái niệm “plugin áp dụng toàn cục” để mô tả mọi tình huống. Có ít nhất bốn lớp phạm vi khác nhau:

| Lớp phạm vi | Điều gì quyết định? | Ví dụ |
|---|---|---|
| Factory | Plugin có trong `Configuration` của factory nào | Chỉ factory của database nghiệp vụ có plugin kiểm tra tenant |
| Loại đối tượng và phương thức | `@Intercepts`, `@Signature` và cơ chế bọc proxy | Chặn `Executor.update`, không chặn HTTP request |
| Lời gọi nghiệp vụ | Điều kiện trong `intercept` | Chỉ áp dụng cho statement của `OrderMapper` |
| Thời gian và ngữ cảnh | Cấu hình khởi tạo, giao dịch và dữ liệu của invocation | Một lần xử lý SQL dùng tenant hiện tại, không dùng trạng thái của request trước |

Phạm vi cuối cùng là phần giao nhau của các lớp trên. Một điều kiện đúng theo statement ID không có tác dụng nếu plugin chưa được đăng ký ở factory đang phục vụ mapper. Ngược lại, đăng ký đúng factory không có nghĩa mọi statement đều nên bị thay đổi.

## 2. MyBatis chỉ cung cấp một số điểm chặn

Các hợp đồng chính hỗ trợ plugin gồm:

- `Executor`: điều phối query, update và các hoạt động thực thi liên quan.
- `StatementHandler`: chuẩn bị, bind và thực thi JDBC statement theo loại handler.
- `ParameterHandler`: đưa tham số vào JDBC statement.
- `ResultSetHandler`: đọc kết quả JDBC và ánh xạ về Java.

Một khai báo chặn truy vấn thường gặp:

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
    )
})
```

Chữ ký phải khớp phương thức thật, gồm cả số lượng và kiểu tham số. `Executor.query` có nhiều overload; chặn overload bốn tham số không tự động chặn mọi overload.

Một lời gọi nội bộ từ đối tượng đích tới phương thức khác trên chính nó cũng không nhất thiết đi lại qua proxy bên ngoài. Vì thế, thêm một signature không phải là bằng chứng rằng đường chạy mong muốn đã được bao phủ.

Mapper interface, service và phương thức private bất kỳ không trở thành điểm chặn chỉ vì được đặt tên trong annotation. Muốn chặn tầng service cần dùng cơ chế phù hợp ở tầng đó.

## 3. Chọn tầng chặn theo điều cần kiểm soát

| Nhu cầu | Điểm bắt đầu phù hợp | Điều cần kiểm chứng |
|---|---|---|
| Áp dụng theo mapper/statement ID | `Executor` với `MappedStatement` trong arguments | Những overload và đường gọi thực tế nào đi qua plugin? |
| Quan sát lời gọi query kể cả khi có cache | `Executor.query` | Số đo có bao gồm cache lookup, ánh xạ và plugin bên trong không? |
| Can thiệp lúc chuẩn bị JDBC statement | `StatementHandler.prepare` | Cache hit, statement reuse và batch có bỏ qua lần prepare mới không? |
| Quan sát bind tham số | `ParameterHandler.setParameters` | Giá trị có nhạy cảm không và bind có đồng nghĩa execute không? |
| Quan sát ánh xạ kết quả | `ResultSetHandler` | List, cursor và output của stored procedure có đường xử lý khác nhau không? |

Ví dụ, `StatementHandler.getBoundSql()` giúp truy cập SQL của handler, nhưng API công khai này không cung cấp trực tiếp mọi metadata của `MappedStatement`. Nếu chính sách chủ yếu dựa trên statement ID, chọn `Executor` thường rõ ràng hơn việc dùng reflection tìm các trường nội bộ ở tầng thấp.

Điểm chặn càng thấp chưa chắc càng đầy đủ. Một truy vấn lấy kết quả từ cache có thể không tạo JDBC statement. Một statement được tái sử dụng có thể thực thi nhiều lần sau một lần chuẩn bị.

## 4. Thu hẹp phạm vi bằng statement ID

`MappedStatement.getId()` thường có dạng:

```text
example.mapper.OrderMapper.findById
example.mapper.OrderMapper.insert
example.mapper.OrderAuditMapper.insert
```

Có ba cách lọc phổ biến:

| Cách lọc | Khi phù hợp | Rủi ro cần tránh |
|---|---|---|
| Danh sách ID chính xác | Chính sách chỉ dành cho vài statement | Quên cập nhật khi đổi tên statement |
| Namespace chính xác | Chính sách chung cho một mapper | Prefix quá rộng làm khớp mapper khác |
| Metadata rõ ràng do ứng dụng quản lý | Phạm vi lớn hoặc nhiều nhóm statement | Metadata không đồng bộ với mapper thật |

Nếu lọc namespace, cần bao gồm dấu chấm phân cách:

```java
String prefix = "example.mapper.OrderMapper.";
boolean included = mappedStatement.getId().startsWith(prefix);
```

Lọc bằng `startsWith("example.mapper.Order")` còn khớp `OrderAuditMapper` hoặc các namespace khác có tiền tố tương tự. Đó là lỗi phạm vi, dù plugin vẫn chạy và không ném ngoại lệ.

Có thể kết hợp điều kiện theo `SqlCommandType` để chỉ xử lý `SELECT`, `INSERT`, `UPDATE` hoặc `DELETE`. Không suy loại lệnh bằng cách tìm từ đầu tiên trong chuỗi SQL: comment, khoảng trắng và cú pháp như CTE có thể làm cách đó sai.

Khi không khớp phạm vi, plugin thường chuyển tiếp nguyên trạng:

```java
if (!included) {
    return invocation.proceed();
}
```

Bỏ qua xử lý của plugin không có nghĩa bỏ qua thực thi SQL.

## 5. Ví dụ: plugin đo thời gian chỉ cho một namespace

Plugin dưới đây chặn query bốn tham số và update ở tầng `Executor`. Nó chỉ ghi nhận các statement thuộc namespace được cấu hình, đồng thời giữ nguyên kết quả hoặc ngoại lệ từ chuỗi bên trong.

```java
package example.mybatis.plugin;

import java.util.Properties;
import java.util.concurrent.TimeUnit;

import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.logging.Log;
import org.apache.ibatis.logging.LogFactory;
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
public final class ScopedTimingPlugin implements Interceptor {
    private static final Log LOG =
        LogFactory.getLog(ScopedTimingPlugin.class);

    // Chỉ cấu hình trước khi factory bắt đầu phục vụ lời gọi.
    private String namespacePrefix = "example.mapper.OrderMapper.";
    private long thresholdNanos = TimeUnit.MILLISECONDS.toNanos(100L);

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        MappedStatement statement =
            (MappedStatement) invocation.getArgs()[0];

        if (!statement.getId().startsWith(namespacePrefix)) {
            return invocation.proceed();
        }

        long startedAt = System.nanoTime();
        boolean completed = false;
        try {
            Object result = invocation.proceed();
            completed = true;
            return result;
        } finally {
            long elapsed = System.nanoTime() - startedAt;
            if (elapsed >= thresholdNanos) {
                LOG.warn(
                    "statement=" + statement.getId()
                    + ", command=" + statement.getSqlCommandType()
                    + ", elapsedMs="
                    + TimeUnit.NANOSECONDS.toMillis(elapsed)
                    + ", completed=" + completed
                );
            }
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        String namespace = properties.getProperty(
            "namespace", "example.mapper.OrderMapper"
        ).trim();
        if (namespace.isEmpty()) {
            throw new IllegalArgumentException("namespace không được rỗng");
        }

        long thresholdMillis = Long.parseLong(
            properties.getProperty("thresholdMillis", "100")
        );
        if (thresholdMillis < 0) {
            throw new IllegalArgumentException(
                "thresholdMillis không được âm"
            );
        }

        namespacePrefix = namespace + ".";
        thresholdNanos = TimeUnit.MILLISECONDS.toNanos(thresholdMillis);
    }
}
```

Đăng ký bằng cấu hình MyBatis:

```xml
<plugins>
  <plugin interceptor="example.mybatis.plugin.ScopedTimingPlugin">
    <property name="namespace" value="example.mapper.OrderMapper"/>
    <property name="thresholdMillis" value="100"/>
  </plugin>
</plugins>
```

Các biến `statement`, `startedAt` và `completed` thuộc từng invocation. Không đưa chúng thành trường của plugin vì một instance plugin có thể được nhiều thread sử dụng.

`completed=true` chỉ có nghĩa lời gọi bên trong đã trả về bình thường. Nó không có nghĩa giao dịch đã commit. Một service vẫn có thể rollback sau khi mapper trả kết quả.

Tương tự, khoảng thời gian đo ở đây là thời gian lời gọi `Executor` đi qua chuỗi bên trong; không nên gắn nhãn nó là thời gian thực thi SQL thuần tại database.

## 6. Chuỗi plugin được bọc theo thứ tự đăng ký

Mô hình rút gọn của quá trình áp dụng chuỗi interceptor là:

```java
Object target = originalTarget;
for (Interceptor interceptor : registeredInterceptors) {
    target = interceptor.plugin(target);
}
return target;
```

Giả sử A, B và C đều dùng `Plugin.wrap`, đều phù hợp với cùng phương thức và được đăng ký theo thứ tự:

```text
A, B, C
```

Đối tượng cuối có hình dạng:

```text
C proxy
  └─ B proxy
       └─ A proxy
            └─ target gốc
```

Vì vậy, với mỗi plugin gọi `proceed()` đúng một lần:

```text
C: trước
B: trước
A: trước
target: thực thi
A: sau
B: sau
C: sau
```

**Plugin đăng ký sau cùng đứng ngoài cùng và chạy phần trước đầu tiên.** Khi kết quả đi ra, phần sau của plugin đăng ký trước chạy trước.

Đây là thứ tự bọc proxy, không phải một cơ chế ưu tiên dựa vào tên class. Nếu plugin tùy biến phương thức `plugin` để trả lớp bọc khác, hoặc không gọi `proceed`, cần phân tích thêm hợp đồng riêng của plugin đó.

## 7. Phân biệt phần trước, phần sau và đường ngoại lệ

Một interceptor có thể được nhìn như một lớp bao quanh lời gọi bên trong:

```java
before();
try {
    Object result = invocation.proceed();
    afterSuccess(result);
    return result;
} finally {
    afterCompletion();
}
```

Các vị trí có ý nghĩa khác nhau:

- `before` chạy trước chuỗi bên trong và có thể ngăn chuỗi đó chạy nếu ném lỗi.
- `afterSuccess` chỉ chạy khi lời gọi bên trong trả bình thường.
- `afterCompletion` trong `finally` chạy khi phần `try` kết thúc, kể cả khi có ngoại lệ.

Nếu `before` đứng trước khối `try` rồi tự ném lỗi, `finally` của chính khối `try` đó chưa được đi vào. Đừng giả định mọi hook dọn dẹp đều được chạy bất kể lỗi phát sinh ở đâu.

Nếu A ném ngoại lệ trước khi gọi `proceed`, target và những lớp nằm bên trong A không được gọi. Những lớp ngoài A đã đi vào khối `try` có thể vẫn chạy phần `finally` khi ngoại lệ đi ngược ra.

Logic logging hoặc dọn dẹp trong `finally` cũng có thể che ngoại lệ gốc nếu nó ném thêm ngoại lệ. Với plugin quan sát, thiết kế hook ghi nhận gọn và có hành vi lỗi được xác định rõ.

## 8. Đọc thứ tự bằng một ví dụ có hai plugin

Giả sử có hai plugin cùng chặn `Executor.update`:

- `PolicyPlugin`: kiểm tra statement có được phép chạy hay không.
- `TimingPlugin`: đo thời gian của chuỗi bên trong.

### 8.1. Đăng ký Policy trước, Timing sau

```text
Danh sách đăng ký: PolicyPlugin, TimingPlugin

Timing trước
  Policy kiểm tra
    Executor thực thi
  Policy trả về
Timing ghi thời gian
```

Timing bao cả thời gian kiểm tra Policy. Khi Policy từ chối lời gọi bằng ngoại lệ, Timing đã bắt đầu và có thể ghi nhận thời gian của lần bị từ chối.

### 8.2. Đăng ký Timing trước, Policy sau

```text
Danh sách đăng ký: TimingPlugin, PolicyPlugin

Policy kiểm tra
  Timing trước
    Executor thực thi
  Timing ghi thời gian
Policy trả về
```

Nếu Policy từ chối trước `proceed`, Timing không được gọi. Số đo chỉ phản ánh các lời gọi đã vượt qua Policy và không bao gồm phần kiểm tra trước đó.

Không có thứ tự đúng cho mọi ứng dụng. Cần chọn theo nghĩa mong muốn của metric và chính sách. Tên như `TotalTiming` hay `AllowedCallTiming` chỉ có ích nếu vị trí thực tế trong chuỗi đúng với tên đó.

## 9. Thứ tự chỉ có ý nghĩa với những điểm chặn thật sự giao nhau

Giả sử A chỉ chặn `Executor.query`, còn B chỉ chặn `StatementHandler.prepare`. Không thể áp dụng máy móc câu “B đăng ký sau nên luôn chạy trước A” cho toàn bộ luồng SQL.

Hai plugin được bọc vào hai loại đối tượng khác nhau. Luồng có thể là:

```text
A: trước Executor.query
  MyBatis quyết định cần thực thi JDBC
    B: trước StatementHandler.prepare
    JDBC prepare
    B: sau StatementHandler.prepare
  JDBC execute và ánh xạ kết quả
A: sau Executor.query
```

Nếu cache trả kết quả ngay ở tầng Executor, B có thể không chạy. Nếu statement được tái sử dụng, một lần execute tiếp theo cũng có thể không tạo lần prepare mới tương ứng.

Do đó cần vẽ hai thứ riêng biệt:

1. Chuỗi bọc quanh từng loại đối tượng và từng phương thức.
2. Luồng tạo đối tượng, gọi phương thức và các nhánh cache/batch/reuse giữa các tầng.

Thứ tự đăng ký giải thích điều thứ nhất. Nó không thay thế việc hiểu điều thứ hai.

## 10. Chuyển một yêu cầu thứ tự thành ràng buộc đăng ký

Giả sử yêu cầu là:

```text
Trước khi JDBC được chuẩn bị:
1. Áp dụng phạm vi tenant.
2. Áp dụng phân trang.
3. Ghi nhận SQL cuối cùng.
```

Nếu ba plugin thật sự chặn cùng một phương thức và đều biến đổi/quan sát SQL **trước** `proceed`, đường vào cần là:

```text
Tenant -> Pagination -> FinalSqlLog -> target
```

Danh sách đăng ký tương ứng sẽ là:

```text
FinalSqlLog, Pagination, Tenant
```

Tuy nhiên, đây chỉ là kết quả từ mô hình proxy đã nêu. Cần đọc hợp đồng cụ thể của plugin đang dùng: một plugin có thể xử lý tại `Executor.query`, plugin khác tại `StatementHandler.prepare`; một plugin có thể tạo query đếm riêng hoặc thay SQL ở giai đoạn khác.

Không suy thứ tự đúng chỉ từ tên “tenant”, “pagination” hay “log”. Thứ tự hợp lệ phải dựa trên điểm chặn, giai đoạn biến đổi, dữ liệu mà plugin tiêu thụ và dữ liệu mà nó tạo ra.

Với chuỗi phức tạp, ghi yêu cầu dưới dạng quan hệ cụ thể:

| Ràng buộc | Lý do |
|---|---|
| SQL tenant phải có trước khi tạo khóa cache liên quan | Kết quả các tenant không được dùng chung sai khóa |
| Phân trang phải nhận SQL đã áp dụng chính sách dữ liệu | Cả dữ liệu và query đếm cần cùng phạm vi |
| Bộ ghi SQL cuối đọc sau các phép biến đổi cần quan sát | Nội dung log cần phản ánh đúng SQL mục tiêu |
| Bộ đo tổng thời gian bao ngoài các phần muốn tính | Metric phải có ý nghĩa ổn định |

Nếu các ràng buộc tạo thành vòng phụ thuộc, đổi thứ tự đăng ký không giải quyết được. Cần đổi thiết kế, điểm chặn hoặc hợp nhất phần xử lý có quan hệ chặt.

## 11. Đừng dùng thứ tự để che lỗi đồng bộ SQL và cache

Khi plugin thay SQL, dữ liệu liên quan không chỉ là chuỗi SQL:

- Giá trị tham số và thứ tự placeholder.
- `ParameterMapping` cùng TypeHandler/JDBC type phù hợp.
- Additional parameters của SQL động, chẳng hạn dữ liệu từ `<foreach>` hoặc `<bind>`.
- `RowBounds` và ý nghĩa phân trang.
- Khóa cache và những yếu tố phân biệt kết quả.
- Kết quả đếm nếu plugin tạo thêm truy vấn đếm.

Một plugin thêm điều kiện tenant sau khi khóa cache liên quan đã được xây dựng có thể tạo sự không nhất quán: SQL phân biệt tenant nhưng khóa cache lại không phân biệt đúng. Việc đặt nó trước plugin logging không sửa được lỗi này.

Tương tự, tạo `BoundSql` mới rồi quên additional parameters có thể làm truy vấn động lỗi bind dù SQL cuối trông hợp lệ.

Nguyên tắc là xác định thời điểm dữ liệu được tạo và tiêu thụ trước, sau đó mới chọn vị trí plugin. Kiểm thử phải chứng minh cả SQL, bind và kết quả cache cùng đúng; nhìn log SQL riêng lẻ chưa đủ.

Không biến đổi SQL bằng cách nối hoặc thay chuỗi tùy tiện khi cần hỗ trợ subquery, CTE, UNION, comment, literal và nhiều phương ngữ. Phạm vi hỗ trợ SQL phải được giới hạn và kiểm chứng rõ.

## 12. Quyền quyết định khi bỏ qua, từ chối hoặc thử lại

Ba hành vi sau có hậu quả khác nhau:

| Hành vi | Cách thực hiện thường gặp | Hệ quả |
|---|---|---|
| Không áp dụng logic plugin | Gọi và trả `invocation.proceed()` | Lời gọi vẫn đi qua phần chuỗi còn lại |
| Từ chối thực thi | Ném ngoại lệ trước `proceed` | Phần chuỗi bên trong không chạy |
| Trả kết quả thay thế | Không gọi `proceed`, trả kết quả phù hợp | Bỏ qua phần chuỗi bên trong và target |

Một plugin quan sát thường cần gọi `proceed()` đúng một lần. Quên gọi có thể làm SQL không thực thi; gọi hai lần có thể làm câu lệnh ghi chạy hai lần.

Không thêm retry bằng cách gọi lại `proceed` một cách chung chung. Với câu lệnh ghi, lần trước có thể đã đến database trước khi lỗi được quan sát. Retry còn liên quan đến tính lặp an toàn, trạng thái giao dịch và loại lỗi JDBC.

Kết quả thay thế phải tuân thủ contract của phương thức được chặn. `Executor.update` và `Executor.query` không có cùng kiểu kết quả; trả `null` để “bỏ qua” không phải một quy tắc an toàn dùng chung.

## 13. Quản lý đăng ký khi dùng Spring Boot

Trong ứng dụng tích hợp Spring Boot, plugin có thể đến từ bean, cấu hình XML, cấu hình factory thủ công hoặc thư viện mở rộng. Cần có một nơi quyết định danh sách và thứ tự cuối cùng.

Các nguyên tắc thực hành:

1. Xác định cơ chế nào thật sự thêm interceptor vào từng factory.
2. Tránh cùng một plugin bị thêm qua nhiều cơ chế ngoài chủ ý.
3. Khi thứ tự có ý nghĩa nghiệp vụ, kiểm tra danh sách interceptor sau khi factory khởi tạo.
4. Giữ đăng ký ổn định trước khi ứng dụng nhận request; không đổi chuỗi tùy hứng trong lúc đang xử lý.

Không mặc định `@Order` là quy tắc của MyBatis. MyBatis áp dụng theo danh sách interceptor mà nó nhận. Một integration có thể sắp xếp bean trước khi truyền danh sách đó; tác dụng của annotation phụ thuộc cách integration thu thập và đăng ký bean.

Có thể kiểm tra danh sách bằng API cấu hình:

```java
List<Interceptor> interceptors =
    sqlSessionFactory.getConfiguration().getInterceptors();

for (int index = 0; index < interceptors.size(); index++) {
    Interceptor interceptor = interceptors.get(index);
    System.out.println(
        "registration[" + index + "]="
        + interceptor.getClass().getName()
    );
}
```

Đoạn này cho biết thứ tự đăng ký. Khi cùng chặn một phương thức theo cơ chế bọc chuẩn, đọc từ cuối danh sách để biết thứ tự phần trước của interceptor.

Nếu dùng một instance `Interceptor` được Spring tạo, các field cấu hình cần được thiết lập bằng cơ chế khởi tạo tương ứng. Không giả định mọi property trong XML hoặc cấu hình tự đặt đều tự động được gọi vào `setProperties` cho một bean đã tạo ở nơi khác.

`System.out` ở ví dụ chỉ nhằm quan sát lúc phát triển. Trong ứng dụng thật, dùng cơ chế log khởi động phù hợp và tránh đưa thông tin kết nối nhạy cảm vào log.

## 14. Nhiều SqlSessionFactory: phạm vi tách theo cấu hình

Một ứng dụng có thể có:

```text
OrderMapper -> orderSqlSessionFactory -> database nghiệp vụ
AuditMapper -> auditSqlSessionFactory -> database audit
```

Plugin trong `Configuration` của factory thứ nhất không tự xuất hiện trong factory thứ hai. Cần kiểm tra việc gắn mapper, session template và transaction manager với đúng nguồn dữ liệu.

Cũng cần lưu ý hướng ngược lại: cấu hình tự động hoặc một đoạn đăng ký dùng chung có thể thêm cùng plugin vào cả hai factory dù chỉ một bên cần nó.

Nếu một bean interceptor được chia sẻ giữa nhiều factory, các field của nó cũng được chia sẻ. Không lưu `currentFactory`, `currentTenant`, `currentConnection` hoặc statement hiện tại vào trường mutable rồi thay đổi theo request.

Khi hai factory cần cấu hình plugin khác nhau, tạo instance có cấu hình riêng hoặc thiết kế cấu hình bất biến phù hợp. Việc tách factory làm rõ phạm vi, nhưng không tự giải quyết trạng thái dùng chung trong chính plugin.

## 15. Ngữ cảnh request và giao dịch phải được giữ đúng vòng đời

Nếu plugin cần ngữ cảnh tenant hoặc trace, nguồn ngữ cảnh phải có vòng đời được xác định rõ. Biến cục bộ là lựa chọn phù hợp cho dữ liệu chỉ dùng trong một invocation.

`ThreadLocal` không làm ngữ cảnh tự đúng. Thread có thể được tái sử dụng; lời gọi mapper có thể lồng nhau; công việc bất đồng bộ có thể chuyển thread. Khi dùng nó, ứng dụng phải thiết kế cơ chế thiết lập, phục hồi hoặc xóa ngữ cảnh trong `finally`, đồng thời xác định cách truyền ngữ cảnh qua ranh giới bất đồng bộ.

Một plugin chặn `Executor.query` cũng không mặc nhiên bao trọn vòng đời của cursor. Phương thức trả cursor có thể kết thúc trước khi ứng dụng đọc hết dữ liệu. Không xóa một tài nguyên cần cho lúc duyệt cursor chỉ dựa trên thời điểm phương thức tạo cursor trả về.

Tương tự, interceptor thấy `Connection` trong arguments không có quyền tự ý commit, rollback hoặc đóng connection. Quyền quản lý tài nguyên và giao dịch vẫn thuộc cơ chế session/transaction đang được dùng, đặc biệt khi Spring quản lý giao dịch.

## 16. Batch và cache làm số lần chạy plugin khác trực giác

### 16.1. Cache hit

Một interceptor ngoài `Executor.query` có thể chạy dù database không nhận SQL mới. Đây là hành vi hợp lý khi metric cần đếm lời gọi MyBatis.

Plugin ở `StatementHandler.prepare` có thể không chạy trong cùng tình huống. Do đó, số lần gọi hai plugin không bắt buộc bằng nhau.

### 16.2. Batch

Với executor batch, một lần update có thể đưa thao tác vào batch đang chờ. Thời gian của lần gọi đó không đồng nghĩa thời gian database thực thi toàn bộ batch.

Việc flush có thể diễn ra ở các điểm khác của vòng đời session/giao dịch. Nếu quan sát phương thức flush công khai bằng plugin, vẫn cần kiểm tra các đường flush nội bộ thực tế có đi qua proxy đó hay không.

Đừng suy “update trả bình thường” thành “ghi đã hoàn tất và commit”. Khi lỗi chỉ xuất hiện lúc flush hoặc commit, metric và cách xử lý ngoại lệ phải phản ánh đúng giai đoạn.

### 16.3. Statement reuse

Một statement có thể được chuẩn bị rồi dùng lại. Plugin prepare đo việc chuẩn bị, plugin bind đo bind và plugin execute đo phương thức mà nó thật sự chặn. Gắn cùng nhãn “SQL execution count” cho cả ba sẽ làm số liệu khó giải thích.

## 17. Kiểm chứng thứ tự bằng sự kiện có chủ đích

Không chỉ nhìn thứ tự bean hoặc XML. Hãy quan sát đường chạy thực tế của một statement đã biết bằng các sự kiện:

```text
Timing.before: example.mapper.OrderMapper.insert
Policy.before: example.mapper.OrderMapper.insert
Policy.after:  example.mapper.OrderMapper.insert
Timing.after:  example.mapper.OrderMapper.insert
```

Để kiểm chứng cơ chế bọc, có thể dùng hai interceptor nhỏ cùng chặn `Executor.update`, mỗi interceptor ghi nhãn trước `proceed` và trong `finally`. Dùng nhãn cấu hình khác nhau để phân biệt instance nếu cần.

Trong kiểm thử đồng thời, sự kiện từ nhiều request có thể xen kẽ. Gắn correlation ID và statement ID; không khẳng định thứ tự toàn cục chỉ từ vị trí các dòng log của nhiều thread.

Các tình huống cần kiểm chứng gồm:

| Tình huống | Bằng chứng cần có |
|---|---|
| Statement thuộc phạm vi | Logic plugin chạy đúng một lần ở đường đã thiết kế |
| Statement ngoài phạm vi | SQL vẫn chạy, logic riêng của plugin được bỏ qua |
| Hai namespace có tiền tố giống nhau | Bộ lọc không mở rộng sang mapper ngoài ý định |
| Nhiều plugin cùng signature | Thứ tự trước/sau đúng với mô hình đã chọn |
| Plugin ngoài từ chối lời gọi | Các plugin bên trong và target không chạy |
| SQL ném ngoại lệ | Ngoại lệ được truyền ra, cleanup phù hợp vẫn chạy |
| Query có cache hit | Số đo được giải thích đúng dù không có JDBC |
| SQL động với foreach/bind | Tham số và additional parameters còn nguyên nghĩa |
| Batch hoặc statement reuse | Không đánh đồng số lần prepare/update với số lần thực thi DB |
| Nhiều factory | Mapper chỉ chịu những plugin của đúng factory |
| Nhiều thread hoặc gọi lồng | Ngữ cảnh không bị trộn hoặc rò sang lời gọi sau |

Với plugin thay SQL, cần đối chiếu dữ liệu trả về và tác động ghi trong database, không chỉ kiểm tra chuỗi sự kiện hoặc SQL được log. Với tenant và phân trang, kiểm tra ít nhất hai tenant, nhiều trang và các lần truy vấn có khả năng tái sử dụng cache.

## 18. Chẩn đoán một số lỗi thường gặp

| Triệu chứng | Hướng kiểm tra |
|---|---|
| Plugin không chạy | Factory có plugin chưa, signature đúng chưa, `plugin` có tạo wrapper không? |
| Chỉ một số query được quan sát | Khác overload, cache/reuse hoặc đường gọi nội bộ có bỏ qua proxy không? |
| Plugin chạy hai lần | Có đăng ký qua nhiều cơ chế hoặc gọi `proceed` lặp không? |
| Metric không tính thời gian policy | Timing có đứng bên trong Policy không? |
| Bỏ qua plugin mà SQL cũng không chạy | Nhánh loại trừ có quên gọi và trả `proceed` không? |
| Chỉ lỗi khi bật nhiều plugin | Một plugin có thay dữ liệu mà plugin khác giả định còn nguyên không? |
| Kết quả lẫn tenant hoặc sai trang | SQL, tham số và khóa cache có còn nhất quán sau biến đổi không? |
| Lỗi ngẫu nhiên dưới tải | Plugin có giữ trạng thái từng invocation trong field dùng chung không? |
| Audit gọi lặp vô hạn | Plugin có gọi mapper lại qua chính chuỗi interceptor không? |
| Thứ tự khác giữa môi trường | Danh sách đăng ký thực tế có khác do cấu hình hoặc integration không? |

Một cách điều tra hiệu quả là chọn một statement, xác nhận factory, in danh sách đăng ký một lần lúc khởi tạo, rồi theo dõi sự kiện tại đúng các chữ ký liên quan. Khi đã hiểu đường chạy đó, mới mở rộng sang cache, batch và những mapper khác.

## 19. Nguyên tắc thiết kế để chuỗi plugin dễ kiểm soát

Mỗi plugin nên có một trách nhiệm rõ, phạm vi statement giải thích được và contract chuyển tiếp ổn định. Hạn chế phụ thuộc ngầm như “plugin này chỉ đúng khi plugin kia đã sửa một trường nội bộ trước đó”.

Ghi lại thứ tự cần thiết bằng hành vi cụ thể: dữ liệu nào phải được tạo trước, plugin nào phải đọc dữ liệu cuối, metric cần bao phần nào và nhánh từ chối được quan sát ở đâu. Từ đó suy ra chuỗi bọc và cơ chế đăng ký phù hợp.

Khi yêu cầu chỉ thuộc vài câu SQL, giải pháp trực tiếp trong mapper hoặc service có thể dễ kiểm chứng hơn một plugin toàn cục. Khi plugin thật sự cần thiết, giữ phạm vi hẹp, cấu hình trước khi phục vụ request và kiểm tra kết quả trên những đường thực thi ứng dụng đang dùng.