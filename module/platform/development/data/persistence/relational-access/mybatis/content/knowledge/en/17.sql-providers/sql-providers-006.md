# Sử dụng ProviderContext để lấy ngữ cảnh Mapper

Một phương thức SQL Provider có thể được nhiều phương thức Mapper dùng chung. Khi cần biết Mapper nào đang sử dụng Provider, phương thức Mapper có metadata gì hoặc cấu hình đang dùng database ID nào, MyBatis cung cấp `ProviderContext`.

`ProviderContext` bổ sung ngữ cảnh khai báo cho logic sinh SQL. Nó không thay thế đối số nghiệp vụ như `tenantId`, không phải `SqlSession` và không chứa connection hay giao dịch để Provider tự thực thi truy vấn. Cách dùng hiệu quả là kết hợp metadata ổn định từ context với giá trị đầu vào được bind bằng `#{...}`.

## 1. Ba thông tin mà ProviderContext cung cấp

Import đúng lớp:

```java
import org.apache.ibatis.builder.annotation.ProviderContext;
```

API có ba phương thức chính:

| Phương thức | Giá trị nhận được | Công dụng |
|---|---|---|
| `getMapperType()` | `Class<?>` của Mapper interface | Đọc metadata cấp Mapper, tạo tên nguồn để chẩn đoán |
| `getMapperMethod()` | `java.lang.reflect.Method` của phương thức Mapper | Đọc tên, annotation, kiểu tham số hoặc kiểu trả về đã khai báo |
| `getDatabaseId()` | Database ID từ cấu hình MyBatis | Chọn biến thể SQL đã được thiết kế cho database đích |

`ProviderContext` có từ MyBatis 3.4.5; `getDatabaseId()` có từ 3.5.1. Xem [API ProviderContext](https://mybatis.org/mybatis-3/apidocs/org/apache/ibatis/builder/annotation/ProviderContext.html).

Ví dụ Mapper:

```java
public interface UserCountMapper {
    @SelectProvider(type = UserCountSqlProvider.class, method = "countUsers")
    long countActive(@Param("tenantId") Long tenantId);
}
```

Ở Provider phục vụ phương thức đó:

```text
context.getMapperType()            -> UserCountMapper.class
context.getMapperMethod().getName() -> "countActive"
```

Tên `countUsers` trong annotation là tên phương thức **Provider**, không phải giá trị của `getMapperMethod().getName()`. Tương tự, `getMapperType()` không trả `UserCountSqlProvider.class`.

## 2. MyBatis truyền context vào Provider, không vào lời gọi Mapper

Một chữ ký Provider có thể nhận context như sau:

```java
public static String provideSql(ProviderContext context) {
    return "SELECT COUNT(*) FROM app_user";
}
```

Hoặc kết hợp giá trị nghiệp vụ với context:

```java
public static String provideSql(
        @Param("tenantId") Long tenantId,
        ProviderContext context) {
    // Kiểm tra tenantId và sử dụng metadata từ context.
    return "SELECT COUNT(*) FROM app_user WHERE tenant_id = #{tenantId}";
}
```

MyBatis nhận biết tham số kiểu `ProviderContext` và cấp giá trị cho nó. Người gọi chỉ truyền các đối số mà Mapper công bố:

```java
long count = userCountMapper.countActive(10L);
```

Không thêm `ProviderContext` vào phương thức Mapper để bắt service tự tạo và truyền nó. Đây là đối số đặc biệt của phương thức Provider. Thông thường mã ứng dụng cũng không trực tiếp khởi tạo context; constructor của lớp này không phải API public dành cho cách dùng đó.

Vị trí context trong danh sách tham số Provider không bắt buộc ở cuối, nhưng chỉ khai báo một `ProviderContext` trong một phương thức Provider. Đặt ở cuối là một quy ước dễ đọc, tách nó khỏi các đối số dữ liệu.

Không cần gắn `@Param` lên context. Các `@Param` cho dữ liệu phải khớp tên giữa Mapper và Provider khi dùng cơ chế chọn tham số theo tên. Quy tắc nhận context và lấy các đối số khác được thể hiện trong [ProviderSqlSource](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/builder/annotation/ProviderSqlSource.html).

## 3. Ví dụ: hai phương thức Mapper dùng chung một Provider

Giả sử bảng `app_user` có các cột:

```text
tenant_id  BIGINT
id         BIGINT
status     VARCHAR
```

Một tenant có thể đếm tất cả người dùng hoặc chỉ người dùng đang hoạt động. Hai phương thức dùng chung SQL Provider, nhưng chính sách lọc được khai báo bằng annotation trên phương thức Mapper.

### 3.1. Định nghĩa annotation metadata

```java
package com.example.users;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface UserCountPolicy {
    boolean activeOnly();
}
```

`RetentionPolicy.RUNTIME` là cần thiết vì Provider đọc annotation qua reflection khi chạy. Annotation chỉ có tác dụng vì Provider của ứng dụng chủ động xử lý nó; MyBatis không tự hiểu ý nghĩa nghiệp vụ của `UserCountPolicy`.

### 3.2. Khai báo Mapper

```java
package com.example.users;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface UserCountMapper {
    @UserCountPolicy(activeOnly = false)
    @SelectProvider(type = UserCountSqlProvider.class, method = "countUsers")
    long countAll(@Param("tenantId") Long tenantId);

    @UserCountPolicy(activeOnly = true)
    @SelectProvider(type = UserCountSqlProvider.class, method = "countUsers")
    long countActive(@Param("tenantId") Long tenantId);
}
```

Hai phương thức vẫn có hai mapped statement riêng, theo tên Mapper và tên phương thức. Việc dùng chung một phương thức Provider không làm chúng trở thành cùng một statement ID.

### 3.3. Đọc annotation qua ProviderContext

```java
package com.example.users;

import java.lang.reflect.Method;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.builder.annotation.ProviderContext;
import org.apache.ibatis.jdbc.SQL;

public final class UserCountSqlProvider {
    private UserCountSqlProvider() {}

    public static String countUsers(
            @Param("tenantId") Long tenantId,
            ProviderContext context) {
        Method mapperMethod = context.getMapperMethod();
        String origin = context.getMapperType().getName()
                + "." + mapperMethod.getName();

        UserCountPolicy policy = mapperMethod.getAnnotation(UserCountPolicy.class);
        if (policy == null) {
            throw new IllegalStateException("Thiếu UserCountPolicy tại " + origin);
        }
        if (tenantId == null || tenantId <= 0) {
            throw new IllegalArgumentException("Tenant không hợp lệ tại " + origin);
        }

        SQL sql = new SQL()
                .SELECT("COUNT(*)")
                .FROM("app_user")
                .WHERE("tenant_id = #{tenantId}");

        if (policy.activeOnly()) {
            sql.WHERE("status = 'ACTIVE'");
        }
        return sql.toString();
    }
}
```

Provider dùng context theo hai cách:

- `getMapperMethod()` tìm chính sách của phương thức đang sử dụng Provider.
- `getMapperType()` giúp chỉ ra vị trí khai báo khi cấu hình hoặc đầu vào không hợp lệ.

`ACTIVE` là một hằng nghiệp vụ được mã nguồn kiểm soát. Giá trị `tenantId` vẫn nằm trong placeholder, không được ghép trực tiếp vào chuỗi SQL.

Nếu thiếu annotation chính sách, Provider báo lỗi thay vì âm thầm chọn một truy vấn rộng hơn. Chính sách mặc định cũng có thể được thiết kế khác, nhưng cần được công bố và kiểm chứng rõ.

## 4. Quan sát kết quả sinh SQL

Khi gọi:

```java
long all = mapper.countAll(10L);
long active = mapper.countActive(10L);
```

SQL sau bind có dạng tương đương:

```sql
-- countAll
SELECT COUNT(*)
FROM app_user
WHERE tenant_id = ?;

-- countActive
SELECT COUNT(*)
FROM app_user
WHERE tenant_id = ?
  AND status = 'ACTIVE';
```

Điều kiện tenant luôn tồn tại. Context chỉ điều khiển nhánh chính sách đã được khai báo, không làm mất điều kiện phạm vi dữ liệu.

Nếu đổi tên `countActive` thành `countEnabledUsers` nhưng giữ annotation chính sách, logic lọc vẫn được thể hiện rõ. Đây là một lợi ích của metadata tường minh so với việc Provider suy đoán hành vi bằng những quy tắc chuỗi như “tên bắt đầu bằng `countActive` thì thêm điều kiện”.

Không nhất thiết phải tạo custom annotation cho mọi Provider. Nếu hai truy vấn khác nhau đáng kể, hai phương thức Provider có tên riêng có thể dễ đọc hơn. Context hữu ích khi có một phần logic chung thật sự và metadata giúp làm rõ phần khác biệt.

## 5. Đối số nghiệp vụ không nằm trong ProviderContext

`getMapperMethod()` trả đối tượng phản chiếu mô tả phương thức. Nó không trả các giá trị đối số của lần gọi hiện tại.

Ví dụ:

```java
context.getMapperMethod().getParameterTypes();
```

có thể cho biết phương thức khai báo tham số `Long`, nhưng không cho biết giá trị đang là `10L` hay `20L`. Muốn có giá trị đó, Provider nhận `tenantId` như trong ví dụ.

Tương tự, context không cung cấp:

- Đối tượng `SqlSession` hoặc JDBC `Connection` hiện tại.
- Trạng thái commit/rollback của giao dịch.
- Người dùng đang đăng nhập hoặc HTTP request.
- Danh sách mọi giá trị đầu vào đã chuẩn hóa.
- Tự động kiểm tra quyền truy cập tenant.

Provider nên tập trung vào tạo SQL. Service chịu trách nhiệm xác thực ngữ cảnh nghiệp vụ, kiểm tra quyền và điều phối giao dịch. Context là metadata của Mapper và cấu hình, không phải một kho chứa trạng thái request.

Một nhầm lẫn khác là viết `#{context.databaseId}` trong SQL sau khi nhận context ở Provider. Context không tự được thêm vào vùng tên tham số SQL của Mapper. Hãy dùng nó trong Java để chọn fragment; các placeholder chỉ truy cập dữ liệu mà cấu trúc tham số Mapper thực sự cung cấp.

## 6. Dùng getDatabaseId để chọn biến thể SQL

`getDatabaseId()` trả database ID đã được MyBatis cấu hình, không phải một hàm tự dò tên database cho từng lần gọi Provider.

Ví dụ cấu hình XML rút gọn bên trong `<configuration>`:

```xml
<databaseIdProvider type="DB_VENDOR">
    <property name="PostgreSQL" value="postgresql"/>
    <property name="MySQL" value="mysql"/>
    <property name="SQL Server" value="sqlserver"/>
</databaseIdProvider>
```

Các giá trị `postgresql`, `mysql`, `sqlserver` là hợp đồng do cấu hình chọn. Không mặc định database ID luôn viết thường hoặc luôn bằng tên sản phẩm JDBC. Khi không cấu hình hoặc không có giá trị phù hợp, context có thể trả `null`. Xem [tài liệu databaseIdProvider](https://mybatis.org/mybatis-3/configuration.html#databaseIdProvider).

Ví dụ mở rộng cần lấy một trang định danh người dùng. Thêm phương thức này vào một Mapper thích hợp, với các import `List`, `Param`, `SelectProvider`:

```java
@SelectProvider(type = UserPagingSqlProvider.class, method = "pageIds")
List<Long> pageIds(
        @Param("tenantId") Long tenantId,
        @Param("limit") Integer limit,
        @Param("offset") Long offset);
```

Provider:

```java
package com.example.users;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.builder.annotation.ProviderContext;

public final class UserPagingSqlProvider {
    private UserPagingSqlProvider() {}

    public static String pageIds(
            @Param("tenantId") Long tenantId,
            @Param("limit") Integer limit,
            @Param("offset") Long offset,
            ProviderContext context) {
        if (tenantId == null || tenantId <= 0
                || limit == null || limit <= 0 || limit > 200
                || offset == null || offset < 0) {
            throw new IllegalArgumentException("Tham số phân trang không hợp lệ");
        }

        String base = "SELECT id FROM app_user "
                + "WHERE tenant_id = #{tenantId} ORDER BY id";
        String databaseId = context.getDatabaseId();

        if ("postgresql".equals(databaseId) || "mysql".equals(databaseId)) {
            return base + " LIMIT #{limit} OFFSET #{offset}";
        }
        if ("sqlserver".equals(databaseId)) {
            return base + " OFFSET #{offset} ROWS FETCH NEXT #{limit} ROWS ONLY";
        }
        throw new IllegalStateException("Database ID chưa được hỗ trợ: " + databaseId);
    }
}
```

Ở đây database ID chọn giữa các fragment cố định. `limit` và `offset` vẫn được bind bằng placeholder; Provider không ghép chúng vào SQL.

Nhánh SQL Server dùng cú pháp `OFFSET ... FETCH` gắn với `ORDER BY`; xem [tài liệu ORDER BY của SQL Server](https://learn.microsoft.com/en-us/sql/t-sql/queries/select-order-by-clause-transact-sql). Ví dụ giả định `id` có thứ tự duy nhất trong một tenant. Phân trang nhiều lần trên dữ liệu đang thay đổi vẫn cần chính sách nhất quán phù hợp; context không tự giải quyết việc bản ghi xuất hiện hoặc biến mất giữa các trang.

Provider chủ động từ chối database ID chưa hỗ trợ, thay vì chọn một cú pháp mặc định có thể chạy sai trên môi trường khác. Với dự án chỉ có một database, có thể dùng SQL riêng đơn giản hơn và không cần nhánh này.

## 7. Phân biệt databaseId trong context với databaseId trên annotation

Hai cơ chế có liên quan nhưng diễn ra ở hai vai trò:

| Cơ chế | Mục đích |
|---|---|
| `databaseId` trên annotation/statement | Chọn định nghĩa statement phù hợp khi xây dựng cấu hình |
| `context.getDatabaseId()` trong Provider | Cho phương thức đã được chọn biết database ID của cấu hình để sinh SQL |

Không cần cấu hình cả hai cho mọi truy vấn. Có thể chọn một Provider chung rồi rẽ nhánh theo context như ví dụ phân trang; cũng có thể chọn các định nghĩa statement riêng cho từng database khi cách đó dễ duy trì hơn.

Không dùng database ID làm tenant ID hoặc môi trường nghiệp vụ. Nó không trả tên người dùng cơ sở dữ liệu, schema đang truy vấn hay nhãn request hiện tại.

Với nhiều datasource, context gắn với `Configuration` chứa mapped statement. Nếu một datasource định tuyến tới nhiều loại database khác nhau, không nên giả định database ID được cập nhật tự động theo mỗi request. Cần thiết kế factory/cấu hình và chiến lược định tuyến tương thích với dialect thực tế.

## 8. getMapperType và getMapperMethod trong hệ thống có kế thừa

Một Mapper có thể kế thừa phương thức từ interface khác. Khi đó:

```java
context.getMapperType()
context.getMapperMethod().getDeclaringClass()
```

không nhất thiết là cùng một `Class`.

`getMapperType()` mô tả interface Mapper gắn với Provider trong cấu hình; `getDeclaringClass()` mô tả nơi đối tượng `Method` được khai báo. Nếu đọc custom annotation cấp interface, hãy xác định rõ muốn đọc ở Mapper cụ thể hay ở interface khai báo phương thức.

Cũng không mặc định mọi annotation được tự động kế thừa qua mọi tầng interface hoặc phương thức override. Ví dụ `UserCountPolicy` đặt trên phương thức cần được tìm trên đúng `Method` mà context cung cấp. Nếu một interface con override phương thức và bỏ metadata cần thiết, Provider phải có chính sách rõ ràng: từ chối, đọc từ khai báo gốc qua logic tường minh hoặc yêu cầu khai báo lại.

Khi dùng reflection, có thể đọc annotation, kiểu trả về và kiểu tham số đã khai báo. Việc suy luận một hệ thống SQL tổng quát từ generic phức tạp hoặc nhiều lớp kế thừa cần kiểm chứng riêng; `Method` không tự giải quyết mọi trường hợp thay thế generic thành kiểu cụ thể.

## 9. Context không phải ProviderMethodResolver

`ProviderMethodResolver` là cơ chế giúp MyBatis chọn phương thức Provider khi không ghi tên `method` tường minh. `ProviderContext` là dữ liệu ngữ cảnh có thể được dùng trong quá trình phân giải đó hoặc được truyền vào phương thức Provider.

Trong ví dụ chính, phương thức đã được chỉ rõ:

```java
@SelectProvider(type = UserCountSqlProvider.class, method = "countUsers")
```

Không cần triển khai resolver chỉ để nhận context. Provider có thể nhận context trực tiếp trong chữ ký `countUsers`.

Hai thời điểm cũng cần được phân biệt: lựa chọn phương thức Provider thuộc quá trình xây dựng mapping, còn logic tạo SQL xử lý đối số của lời gọi Mapper ở bước lấy SQL để thực thi. Không đặt quy tắc phụ thuộc người dùng hoặc request vào cơ chế chọn phương thức lúc cấu hình.

Không overload cùng một tên phương thức Provider để kỳ vọng MyBatis chọn giống Java compiler tại lời gọi trực tiếp. Dùng tên tường minh hoặc resolver được thiết kế rõ giúp việc chọn phương thức dễ kiểm tra hơn.

## 10. Giữ logic theo context nhỏ và có thể dự đoán

Các cách dùng phù hợp:

- Đọc annotation chính sách đã được khai báo trong mã nguồn.
- Chọn fragment cho một tập database ID hữu hạn.
- Tạo thông tin nguồn như tên Mapper/phương thức khi báo lỗi cấu hình.
- Dùng metadata chung để giảm phần sinh SQL lặp lại giữa các Mapper có hợp đồng tương đồng.

Những điều cần tránh:

- Biến mọi tên phương thức thành một ngôn ngữ truy vấn tự suy đoán khó kiểm soát.
- Lấy tên bảng/cột tùy ý từ request rồi chèn trực tiếp vào SQL.
- Đưa connection, giao dịch hoặc truy vấn phụ vào Provider.
- Giữ context hoặc builder của lần gọi trước trong field dùng chung.
- Tự chuyển sang SQL có phạm vi rộng hơn khi thiếu annotation hoặc thiếu tham số bắt buộc.

Một `SQL` builder cục bộ cho mỗi lần gọi là cách đơn giản để tránh chia sẻ trạng thái có thể thay đổi. Nếu đo đạc cho thấy reflection cần cache metadata, key của cache phải bao gồm những yếu tố thực sự ảnh hưởng quyết định, như Mapper type, Method và database ID khi có liên quan. Không cache SQL có chứa giá trị request đã được nội suy.

Không cần tự cache sớm trong ví dụ nhỏ. Độ rõ của chính sách và hợp đồng bind thường quan trọng hơn việc loại bỏ một lời gọi reflection trước khi có bằng chứng về chi phí.

## 11. Kiểm chứng context thông qua mapping thật

Do context được MyBatis tạo và truyền vào, một cách kiểm chứng hữu ích là xây dựng `Configuration`, đăng ký Mapper rồi yêu cầu tạo `BoundSql`. Ví dụ JUnit 5 cho Mapper đếm ở trên:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Collections;
import java.util.Map;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.session.Configuration;
import org.junit.jupiter.api.Test;

class UserCountProviderTest {
    @Test
    void usesPolicyOfEachMapperMethod() {
        Configuration configuration = new Configuration();
        configuration.addMapper(UserCountMapper.class);
        Map<String, Object> params = Collections.singletonMap("tenantId", 10L);

        BoundSql allSql = configuration.getMappedStatement(
                "com.example.users.UserCountMapper.countAll")
                .getBoundSql(params);
        BoundSql activeSql = configuration.getMappedStatement(
                "com.example.users.UserCountMapper.countActive")
                .getBoundSql(params);

        assertFalse(allSql.getSql().contains("status = 'ACTIVE'"));
        assertTrue(activeSql.getSql().contains("status = 'ACTIVE'"));
        assertEquals("tenantId",
                activeSql.getParameterMappings().get(0).getProperty());
        assertEquals(1, activeSql.getParameterMappings().size());
    }
}
```

Cách kiểm chứng này để MyBatis tự xây context, chọn đúng phương thức Provider và phân tích placeholder. Nó không cần gọi một constructor không public của `ProviderContext` và không chỉ kiểm tra sự tồn tại của annotation.

Với logic dialect, có thể đặt `configuration.setDatabaseId("postgresql")` hoặc giá trị cần thử **trước khi đăng ký Mapper** để kiểm tra SQL sinh ra theo cấu hình đó. Đây là kiểm chứng logic mapping; nó không chứng minh cơ chế dò database ID từ datasource đã được cấu hình đúng.

Vẫn cần kiểm thử tích hợp với database đích cho cú pháp, giá trị trả về và cách bind của driver. Một `BoundSql` hợp lệ không bảo đảm database hỗ trợ statement được sinh ra.

Các tình huống nên kiểm chứng:

| Tình huống | Kết quả mong đợi |
|---|---|
| Hai Mapper method dùng chung Provider | Mỗi method áp dụng đúng metadata của nó |
| Thiếu annotation bắt buộc | Lỗi rõ ràng có nguồn Mapper/method |
| Tenant không hợp lệ | Không sinh truy vấn với phạm vi rộng hơn |
| Database ID được hỗ trợ | Chọn đúng fragment dialect |
| Database ID null hoặc chưa hỗ trợ | Xử lý theo chính sách đã công bố |
| Tham số Provider đổi tên | `@Param` vẫn khớp hoặc kiểm thử phát hiện lỗi |
| Mapper kế thừa hoặc override phương thức | Metadata được đọc theo quy tắc đã chọn |
| Nhiều lời gọi đồng thời | Không lẫn builder hoặc dữ liệu giữa các lần gọi |

`ProviderContext` hữu ích nhất khi Provider cần hiểu hợp đồng của Mapper đang sử dụng nó. Dùng context để đọc metadata và chọn cấu trúc SQL, dùng đối số Mapper để truyền dữ liệu, rồi để MyBatis thực hiện binding. Ranh giới đó giữ logic Provider rõ ràng và phù hợp với cách chủ động viết SQL trong ứng dụng Java.