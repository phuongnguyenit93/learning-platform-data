# Tùy biến `TypeHandler` cho từng trường kết quả

Một ứng dụng có thể dùng cùng một kiểu Java nhưng lưu dữ liệu bằng nhiều quy ước khác nhau. Chẳng hạn, một cột cũ lưu trạng thái bằng `A`, `S`, `C`, còn cột mới lưu `ACTIVE`, `SUSPENDED`, `CLOSED`. Nếu cả hai đều đi vào cùng một enum, đăng ký một cách chuyển đổi toàn cục có thể làm đúng cột này nhưng sai cột kia.

MyBatis cho phép khai báo `typeHandler` ngay trên từng phần tử ánh xạ trong `resultMap`. Nhờ đó, câu SQL vẫn do bạn chủ động viết, còn quy tắc chuyển đổi được gắn với đúng trường cần xử lý.

Bài này thuộc chương **resultMap** của module **MYBATIS**. Chúng ta sẽ xây một handler cho mã trạng thái cũ, áp dụng cục bộ cho một thuộc tính, xử lý `NULL`, phân biệt cấu hình đọc với cấu hình ghi và kiểm chứng bằng Mapper thật.

## 1. `resultMap` và `TypeHandler` chia việc như thế nào?

Một ánh xạ đơn giản:

```xml
<result column="legacy_state_code"
        property="legacyState"
        typeHandler="com.example.account.LegacyAccountStateTypeHandler"/>
```

có hai phần trách nhiệm:

- `column` và `property` xác định dữ liệu đi từ đâu đến đâu.
- `typeHandler` xác định cách đọc giá trị JDBC và chuyển thành giá trị Java.

Luồng xử lý khái niệm:

```text
Cột legacy_state_code của ResultSet
                    |
                    v
LegacyAccountStateTypeHandler
                    |
                    | "A" -> AccountState.ACTIVE
                    v
Thuộc tính legacyState của AccountSnapshot
```

Handler không thay thế việc tìm đúng cột. Nếu SQL không trả nhãn `legacy_state_code`, cấu hình handler đúng cũng không tự tạo ra giá trị bị thiếu.

Handler cũng không tự tạo quan hệ nhiều cột hoặc nhiều hàng. Nếu cần ghép một đối tượng từ các cột riêng hoặc nạp một quan hệ, hãy xem xét `association`, `collection`, constructor mapping hoặc một projection phù hợp.

## 2. Khi nào nên cấu hình cho từng trường?

Cấu hình cục bộ có ích khi quy tắc chuyển đổi chỉ đúng cho một cột hoặc một nhóm cột có ý nghĩa cụ thể.

| Tình huống | Lý do dùng handler cục bộ |
| --- | --- |
| Enum lưu mã cũ ở một cột, tên enum ở cột khác | Cùng kiểu Java nhưng khác định dạng lưu trữ |
| Boolean lưu `Y`/`N` ở một bảng | Không muốn thay mọi Boolean của ứng dụng |
| Một cột số có đơn vị riêng | Cần chuyển đơn vị đúng tại trường đó |
| Một cột chứa tài liệu JSON có cấu trúc xác định | Chuyển từ một giá trị JDBC sang một kiểu Java cụ thể |
| Một trường văn bản có quy tắc định dạng riêng | Không nên áp quy tắc cho toàn bộ String |

Nếu quy tắc là tiêu chuẩn thực sự của toàn module cho một kiểu Java, đăng ký toàn cục có thể phù hợp. Nhưng đừng dùng đăng ký toàn cục chỉ vì nó giúp tránh viết một thuộc tính `typeHandler` trong XML.

Câu hỏi cần trả lời là: **quy tắc này thuộc về kiểu Java ở mọi nơi, hay thuộc về cách lưu của một trường cụ thể?**

## 3. Ví dụ: hai cột trạng thái dùng cùng một enum

### 3.1. Enum miền

```java
package com.example.account;

public enum AccountState {
    ACTIVE,
    SUSPENDED,
    CLOSED
}
```

Enum biểu diễn trạng thái phía Java. Trong ví dụ này, nó không tự chứa quy ước mã `A`, `S`, `C`; quy ước lưu trữ cũ được đặt trong handler tương ứng.

### 3.2. Schema và dữ liệu

```sql
CREATE TABLE account_snapshot (
    id BIGINT PRIMARY KEY,
    legacy_state_code VARCHAR(1) NULL,
    current_state_name VARCHAR(20) NOT NULL
);

INSERT INTO account_snapshot (
    id, legacy_state_code, current_state_name
)
VALUES (101, 'A', 'ACTIVE');

INSERT INTO account_snapshot (
    id, legacy_state_code, current_state_name
)
VALUES (102, 'S', 'SUSPENDED');

INSERT INTO account_snapshot (
    id, legacy_state_code, current_state_name
)
VALUES (103, NULL, 'CLOSED');
```

Hai cột có hai hợp đồng khác nhau:

```text
legacy_state_code: A / S / C / NULL
current_state_name: ACTIVE / SUSPENDED / CLOSED
```

Không dùng một quy tắc đọc chuỗi duy nhất cho cả hai mà chưa phân biệt định dạng.

### 3.3. Đối tượng kết quả

```java
package com.example.account;

public class AccountSnapshot {
    private Long id;
    private AccountState legacyState;
    private AccountState currentState;

    public AccountSnapshot() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public AccountState getLegacyState() {
        return legacyState;
    }

    public void setLegacyState(AccountState legacyState) {
        this.legacyState = legacyState;
    }

    public AccountState getCurrentState() {
        return currentState;
    }

    public void setCurrentState(AccountState currentState) {
        this.currentState = currentState;
    }
}
```

Hai thuộc tính đều có kiểu `AccountState`. Sự khác biệt không nằm trong tên lớp Java mà nằm ở cách đọc từng cột.

## 4. Viết handler bằng `BaseTypeHandler`

Một handler thông thường cần định nghĩa cách bind giá trị không null và ba cách đọc giá trị nullable:

```java
package com.example.account;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public final class LegacyAccountStateTypeHandler
        extends BaseTypeHandler<AccountState> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            AccountState parameter,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, encode(parameter));
    }

    @Override
    public AccountState getNullableResult(
            ResultSet resultSet,
            String columnName) throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public AccountState getNullableResult(
            ResultSet resultSet,
            int columnIndex) throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public AccountState getNullableResult(
            CallableStatement statement,
            int columnIndex) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private static String encode(AccountState state) {
        return switch (state) {
            case ACTIVE -> "A";
            case SUSPENDED -> "S";
            case CLOSED -> "C";
        };
    }

    private static AccountState decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }

        return switch (code) {
            case "A" -> AccountState.ACTIVE;
            case "S" -> AccountState.SUSPENDED;
            case "C" -> AccountState.CLOSED;
            default -> throw new SQLException(
                "Mã trạng thái tài khoản không hợp lệ: " + code
            );
        };
    }
}
```

Ví dụ dùng switch expression của Java. Nếu phiên bản Java chưa hỗ trợ cú pháp này, có thể viết bằng switch statement hoặc các nhánh điều kiện tương đương.

### Vì sao cài đặt đủ ba phương thức đọc?

| Phương thức | Ngữ cảnh sử dụng |
| --- | --- |
| `getNullableResult(ResultSet, String)` | Đọc từ ResultSet theo tên/nhãn cột |
| `getNullableResult(ResultSet, int)` | Đọc từ ResultSet theo vị trí cột |
| `getNullableResult(CallableStatement, int)` | Đọc giá trị theo vị trí từ statement gọi thủ tục |

Không nên để một overload trả `null` tạm thời chỉ vì ví dụ hiện tại mới dùng đọc theo tên. Handler có thể được tái sử dụng trong một đường thực thi khác, và phần cài đặt thiếu sẽ trở thành lỗi dữ liệu khó thấy.

Handler nhận `columnName` hoặc `columnIndex` từ MyBatis. Nó không hard-code `legacy_state_code` bên trong phương thức đọc, nhờ vậy có thể dùng cho cột hoặc alias khác có cùng hợp đồng mã cũ.

## 5. Áp dụng handler ở đúng một trường trong `resultMap`

Mapper:

```java
package com.example.account;

import org.apache.ibatis.annotations.Param;

public interface AccountSnapshotMapper {
    AccountSnapshot findById(@Param("id") Long id);
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.AccountSnapshotMapper">
    <resultMap id="accountSnapshotResult"
               type="com.example.account.AccountSnapshot"
               autoMapping="false">
        <id column="id" property="id"/>

        <result column="legacy_state_code"
                property="legacyState"
                javaType="com.example.account.AccountState"
                jdbcType="VARCHAR"
                typeHandler="com.example.account.LegacyAccountStateTypeHandler"/>

        <result column="current_state_name"
                property="currentState"
                javaType="com.example.account.AccountState"
                jdbcType="VARCHAR"
                typeHandler="org.apache.ibatis.type.EnumTypeHandler"/>
    </resultMap>

    <select id="findById"
            resultMap="accountSnapshotResult">
        SELECT id, legacy_state_code, current_state_name
        FROM account_snapshot
        WHERE id = #{id}
    </select>
</mapper>
```

Hai ánh xạ được cố ý khai báo khác nhau:

- `legacyState` dùng handler mã cũ, đọc `A` thành `ACTIVE`.
- `currentState` dùng `EnumTypeHandler`, đọc chuỗi tên enum như `ACTIVE`.

Ở ví dụ này, khai báo tường minh cả hai làm hợp đồng dễ thấy và không phụ thuộc vào việc người đọc suy ra handler mặc định. Trong một dự án dùng handler enum mặc định phù hợp, trường tên enum có thể không cần ghi lại đầy đủ thuộc tính `typeHandler`.

### Vai trò từng thuộc tính

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `column` | Nhãn cột cần đọc từ kết quả SQL |
| `property` | Thuộc tính Java cần nhận giá trị |
| `javaType` | Kiểu Java đích của ánh xạ |
| `jdbcType` | Kiểu JDBC gắn với ánh xạ khi cần xác định rõ |
| `typeHandler` | Lớp chuyển đổi được chọn cho chính ánh xạ này |

Khai báo `jdbcType="VARCHAR"` không tự tạo quy tắc `A -> ACTIVE`. Quy tắc ấy nằm trong handler.

Nếu kiểu thuộc tính đã suy ra rõ từ JavaBean, một số thuộc tính như `javaType` có thể không cần khai báo. Trong ví dụ có hai cách biểu diễn cùng một enum, việc ghi rõ giúp người đọc kiểm tra hợp đồng.

## 6. Dùng cục bộ không đòi hỏi đăng ký toàn cục

Với tên lớp đầy đủ trong `typeHandler`, MyBatis có thể tạo handler để dùng cho ánh xạ đó, miễn lớp nằm trên classpath và có cách khởi tạo phù hợp.

Handler ví dụ có constructor không tham số mặc định và không cần annotation `@MappedTypes` hoặc `@MappedJdbcTypes` để được tham chiếu trực tiếp như trên.

Không cần đồng thời đăng ký nó thành quy tắc toàn cục cho `AccountState` chỉ để XML nhận diện được tên lớp đầy đủ.

Đặc biệt, nếu dùng package scan cho các TypeHandler hoặc thêm đăng ký trong `<typeHandlers>`, bạn có thể đã mở rộng phạm vi ảnh hưởng. Một handler suy ra kiểu `AccountState` từ generic hoặc từ annotation có thể trở thành ứng viên mặc định ở những nơi khác.

So sánh phạm vi:

| Cách cấu hình | Phạm vi ý định |
| --- | --- |
| `typeHandler` trên một `<result>` | Chỉ định cho trường kết quả cụ thể |
| `typeHandler` trên một placeholder ghi | Chỉ định cho tham số ghi cụ thể |
| Đăng ký trong registry hoặc package scan | Có thể tham gia chọn handler ở nhiều statement |

Trước khi chọn đăng ký rộng, hãy tìm những cột khác đang dùng cùng kiểu Java. Với ví dụ này, một quy tắc toàn cục chỉ hiểu `A`, `S`, `C` sẽ không đọc được cột tên enum bằng chính quy tắc đó.

## 7. Xử lý `NULL` và mã không hợp lệ

### 7.1. `NULL` cần có chính sách riêng

Handler ví dụ trả `null` nếu JDBC đọc được chuỗi `null`:

```java
if (code == null) {
    return null;
}
```

Nó không coi `NULL` là `ACTIVE` hoặc tự thay bằng trạng thái đầu tiên trong enum.

Với một JavaBean mới có `legacyState` mặc định `null`, dữ liệu nullable được giữ đúng ý nghĩa. Việc setter có được gọi với null hay không còn liên quan tới `callSettersOnNulls`; handler không thay thế setting gán giá trị của MyBatis.

Không nên khởi tạo sẵn `legacyState = ACTIVE` rồi mặc định cho rằng SQL `NULL` luôn xóa giá trị đó. Nếu null cần thay thế initializer, hãy xem cả cấu hình gán null và kiểm thử hành vi thực tế.

### 7.2. Handler tự nhận biết null theo cách đọc JDBC

Với `getString`, SQL `NULL` được biểu diễn bằng kết quả Java `null`, nên nhánh trên đủ cho cách đọc của ví dụ.

Nếu một handler khác dùng `getInt`, `getLong` hoặc `getBoolean`, cần kiểm tra `wasNull()` đúng lúc để phân biệt SQL `NULL` với `0` hoặc `false`.

Không dựa vào giả định rằng lớp `BaseTypeHandler` sẽ tự thực hiện đầy đủ chính sách `wasNull` thay cho mọi phương thức `getNullableResult` bạn viết. Logic đọc nullable là trách nhiệm phải được cài đặt đúng trong handler.

### 7.3. Mã lạ cần bị phát hiện hoặc được mô hình hóa rõ

Ví dụ ném `SQLException` cho mã `X`. Khi đi qua MyBatis hoặc lớp tích hợp, exception có thể được bọc theo cơ chế xử lý lỗi tương ứng.

Mục tiêu là làm lộ dữ liệu không theo hợp đồng thay vì âm thầm đổi nó thành một trạng thái hợp lệ.

Nếu nghiệp vụ muốn chấp nhận mã chưa biết, hãy mô hình hóa chính sách đó rõ ràng, chẳng hạn một giá trị `UNKNOWN` hoặc một kiểu giữ cả mã gốc. Không trả `null` cho mọi lỗi chuyển đổi rồi làm chúng giống dữ liệu thật sự không có giá trị.

### 7.4. Chuỗi rỗng, khoảng trắng và chữ thường

Handler ví dụ chỉ chấp nhận chính xác `A`, `S`, `C`. Chuỗi rỗng, `a` hoặc ` A ` đều không hợp lệ theo hợp đồng đó.

Nếu cơ sở dữ liệu cũ thật sự có quy tắc cho phép khoảng trắng hoặc không phân biệt chữ hoa/thường, có thể chuẩn hóa có chủ đích. Việc `trim` hoặc đổi chữ hoa không nên được thêm như một thói quen để che dữ liệu sai mà chưa xác định ý nghĩa.

## 8. Cấu hình đọc không tự cấu hình ghi

Thuộc tính `typeHandler` trên `<result>` áp dụng cho ánh xạ kết quả. Nó không tự gắn handler ấy vào mọi placeholder của câu `INSERT` hoặc `UPDATE`.

Nếu cần ghi ngược mã cũ, thêm một phương thức như:

```java
int insert(@Param("snapshot") AccountSnapshot snapshot);
```

và cấu hình tham số tương ứng:

```xml
<insert id="insert">
    INSERT INTO account_snapshot (
        id, legacy_state_code, current_state_name
    )
    VALUES (
        #{snapshot.id},
        #{snapshot.legacyState,javaType=com.example.account.AccountState,jdbcType=VARCHAR,typeHandler=com.example.account.LegacyAccountStateTypeHandler},
        #{snapshot.currentState,javaType=com.example.account.AccountState,jdbcType=VARCHAR,typeHandler=org.apache.ibatis.type.EnumTypeHandler}
    )
</insert>
```

Ví dụ không dùng khóa sinh; ID được truyền vào để giữ trọng tâm ở cách chuyển trạng thái.

`setNonNullParameter` của handler chỉ xử lý giá trị không null. Khi tham số là null, cơ chế chung của `BaseTypeHandler` và thông tin JDBC tham số tham gia bind null. Việc khai báo `jdbcType=VARCHAR` tại placeholder giúp mô tả rõ kiểu khi cần ghi null.

Cần phân biệt hai phép kiểm chứng:

```text
Đọc: "A" từ cơ sở dữ liệu -> AccountState.ACTIVE
Ghi: AccountState.ACTIVE -> "A" trong cột cơ sở dữ liệu
```

Một kiểm thử chỉ ghi rồi đọc lại có thể bỏ sót một cặp encode/decode cùng sai theo một cách. Nên có dữ liệu chuẩn được tạo độc lập và kiểm tra cả giá trị lưu thực tế khi cần chứng minh định dạng.

## 9. Dùng annotation thay XML

Cấu hình cục bộ tương đương có thể đặt trong `@Results`:

```java
package com.example.account;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.type.EnumTypeHandler;
import org.apache.ibatis.type.JdbcType;

public interface AccountSnapshotMapper {
    @Select("""
        SELECT id, legacy_state_code, current_state_name
        FROM account_snapshot
        WHERE id = #{id}
        """)
    @Results(id = "accountSnapshotResult", value = {
        @Result(column = "id", property = "id", id = true),
        @Result(
            column = "legacy_state_code",
            property = "legacyState",
            javaType = AccountState.class,
            jdbcType = JdbcType.VARCHAR,
            typeHandler = LegacyAccountStateTypeHandler.class
        ),
        @Result(
            column = "current_state_name",
            property = "currentState",
            javaType = AccountState.class,
            jdbcType = JdbcType.VARCHAR,
            typeHandler = EnumTypeHandler.class
        )
    })
    AccountSnapshot findById(@Param("id") Long id);
}
```

Đây là cách khai báo thay thế, không phải phần cần đăng ký song song với XML có cùng statement. Text block yêu cầu Java hỗ trợ cú pháp tương ứng.

Với annotation hay XML, điểm quan trọng vẫn là handler được gắn vào trường cần chuyển đổi, không phải được ngầm chọn cho mọi trường cùng kiểu.

## 10. Tái sử dụng handler mà không mở rộng sai phạm vi

Handler có thể dùng lại ở các trường khác nếu cùng một hợp đồng lưu trữ:

```xml
<result column="previous_state_code"
        property="previousState"
        typeHandler="com.example.account.LegacyAccountStateTypeHandler"/>
```

Đoạn trên giả định cột và thuộc tính tồn tại, có cùng ý nghĩa mã `A`, `S`, `C`.

Không nên tái sử dụng chỉ vì hai cột cùng có kiểu `VARCHAR`. Một cột dùng `A` với nghĩa `APPROVED` không thể mặc định chia sẻ quy tắc `A -> ACTIVE`.

Tên handler nên phản ánh hợp đồng cần chuyển, tránh tên quá rộng như `StringHandler` cho một quy tắc chỉ đúng với mã trạng thái tài khoản cũ.

Handler cũng không nên giữ trạng thái riêng của một hàng trong các biến thành viên có thể thay đổi. Instance handler có thể được dùng lại trong nhiều lời gọi hoặc nhiều luồng. Cài đặt stateless như ví dụ dễ dùng an toàn hơn.

Không mặc định `@Autowired` sẽ hoạt động chỉ vì lớp handler nằm trong một dự án Spring Boot. Cách MyBatis tạo và đăng ký handler phải phù hợp với cơ chế tích hợp thực tế. Với chuyển đổi đơn giản, handler không phụ thuộc dịch vụ bên ngoài thường giúp cấu hình rõ ràng hơn.

## 11. Giới hạn trách nhiệm của TypeHandler

Một handler cho từng trường nên tập trung chuyển **một giá trị JDBC** sang **một giá trị Java** theo hợp đồng xác định.

Những việc nên để ở nơi phù hợp khác:

| Nhu cầu | Nơi thường phù hợp hơn |
| --- | --- |
| Lấy thêm dữ liệu từ bảng khác | SQL join, nested query hoặc lớp truy cập dữ liệu có chủ đích |
| Ghép nhiều cột thành cấu trúc quan hệ | `resultMap`, constructor, `association` hoặc projection |
| Kiểm tra quyền của người gọi | Tầng nghiệp vụ/bảo mật |
| Gửi thông báo hoặc ghi log nghiệp vụ cho từng hàng | Luồng nghiệp vụ được thiết kế rõ ràng |
| Quyết định giá trị mặc định theo người dùng hiện tại | Chính sách nghiệp vụ, không phụ thuộc ngầm trong handler dùng chung |

Không truy vấn thêm cơ sở dữ liệu bên trong một handler chỉ để giải nghĩa mỗi mã nếu điều đó làm phát sinh một truy vấn cho mỗi hàng. Nó có thể tạo vấn đề N+1 và làm việc đọc một cột phụ thuộc tài nguyên, giao dịch ngoài ý định.

Với JSON, hãy dùng bộ phân tích đúng định dạng và xác định kiểu đích rõ ràng thay vì tách chuỗi thủ công. Với số tiền hoặc đơn vị đo, quy tắc chuyển đơn vị và làm tròn phải được coi là hợp đồng dữ liệu, không chỉ là một phép ép kiểu.

## 12. Kiểm thử handler cùng Mapper thật

### 12.1. Ca đọc thành công và `NULL`

Với fixture nền, phần xác nhận JUnit có thể là:

```java
AccountSnapshot active = mapper.findById(101L);
assertNotNull(active);
assertEquals(AccountState.ACTIVE, active.getLegacyState());
assertEquals(AccountState.ACTIVE, active.getCurrentState());

AccountSnapshot suspended = mapper.findById(102L);
assertNotNull(suspended);
assertEquals(AccountState.SUSPENDED, suspended.getLegacyState());
assertEquals(AccountState.SUSPENDED, suspended.getCurrentState());

AccountSnapshot withoutLegacyState = mapper.findById(103L);
assertNotNull(withoutLegacyState);
assertNull(withoutLegacyState.getLegacyState());
assertEquals(AccountState.CLOSED, withoutLegacyState.getCurrentState());
```

Đoạn này cần Mapper, DataSource, fixture và vòng đời `SqlSession` hoặc ngữ cảnh Spring đã thiết lập.

Đặc biệt, hai cột cùng dùng `AccountState` nhưng khác định dạng là một ca quan trọng. Nó xác nhận handler mã cũ không vô tình áp sang cột lưu tên enum.

### 12.2. Ca mã không hợp lệ

Tạo riêng một bản ghi thử có:

```sql
legacy_state_code = 'X'
```

và xác nhận việc đọc thất bại theo hợp đồng. Khi xác nhận exception, xét cơ chế bọc lỗi của MyBatis thuần hoặc lớp tích hợp đang sử dụng; không chỉ đoán một lớp exception ở ngoài cùng.

Nên có ca chuỗi rỗng, chữ thường hoặc khoảng trắng nếu dữ liệu thực tế có khả năng chứa các dạng này và chính sách xử lý đã được xác định.

### 12.3. Ca ghi

Nếu ứng dụng có ghi qua handler, xác nhận:

- `ACTIVE` được lưu đúng thành `A` ở cột mã cũ.
- `CLOSED` được lưu đúng thành `C`.
- Null được bind đúng theo kiểu JDBC và schema cho phép.
- Cột tên enum vẫn lưu đúng `ACTIVE`, `SUSPENDED`, `CLOSED` theo hợp đồng của nó.

Cần kiểm tra giá trị ở cơ sở dữ liệu bằng cách đọc độc lập khi muốn chứng minh định dạng lưu, không chỉ đọc lại qua cùng handler.

### 12.4. Mức kiểm thử phù hợp

Kiểm thử riêng logic chuyển mã có ích cho các trường hợp hợp lệ và không hợp lệ. Kiểm thử tích hợp Mapper mới chứng minh được tên cột, `resultMap`, handler thực sự được chọn và hành vi JDBC.

Mock Mapper chỉ cho bạn một đối tượng đã được tạo sẵn; nó không chứng minh `typeHandler` trong XML đã được khai báo đúng.

## 13. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra |
| --- | --- |
| Enum không đọc được mã `A` | Trường đang dùng handler tên enum hoặc handler cục bộ chưa được gắn |
| Cột lưu `ACTIVE` bỗng không đọc được sau khi thêm handler | Handler mã cũ đã bị đăng ký rộng hoặc áp nhầm trường |
| Trường vẫn `null` dù handler đúng | SQL thiếu cột, alias sai, `column` không khớp hoặc dữ liệu thật sự null |
| Một overload hoạt động, overload khác luôn null | Cài đặt thiếu một trong ba phương thức đọc |
| Mã lạ biến mất âm thầm | Handler đang nuốt lỗi hoặc trả null cho dữ liệu không hợp lệ |
| Đọc đúng nhưng ghi sai định dạng | Cấu hình kết quả không tự cấu hình placeholder ghi |
| Null số trở thành số không | Handler primitive JDBC chưa kiểm tra `wasNull()` đúng |
| Chỉ lỗi khi xử lý đồng thời | Handler giữ trạng thái mutable của các lần đọc |
| Spring không inject được phụ thuộc vào handler | Cơ chế tạo handler không dùng instance do Spring quản lý như đã giả định |

Khi chẩn đoán, hãy xác định statement và `resultMap` thực sự được sử dụng. Một lớp handler có mặt trên classpath không đồng nghĩa mọi trường cần nó đã được cấu hình đúng.

Cache không sửa một chuyển đổi sai. Nếu kết quả đã được ánh xạ sai rồi được giữ trong cache, việc sửa handler còn cần được triển khai và làm mới luồng đọc theo vòng đời cấu hình thực tế.

## 14. Bài thực hành

1. Tạo enum, POJO, schema và dữ liệu như ví dụ.
2. Viết `LegacyAccountStateTypeHandler` với đầy đủ ba phương thức đọc.
3. Gắn handler vào đúng `legacyState` trong `resultMap`, giữ cột tên enum dùng quy tắc riêng.
4. Đọc cả ba bản ghi, xác nhận mã cũ và tên enum đều trở thành đúng enum Java.
5. Thêm một ca mã `X`, quyết định và kiểm tra chính sách lỗi rõ ràng.
6. Nếu cần ghi dữ liệu, cấu hình handler tại placeholder rồi kiểm tra mã được lưu thật trong cột.
7. Kiểm tra cấu hình package scan hoặc registry để bảo đảm phạm vi áp dụng phù hợp với ý định.

Bạn hoàn thành bài khi giải thích được vì sao hai thuộc tính cùng kiểu Java có thể cần hai handler khác nhau, và vì sao một cấu hình đọc cục bộ không tự trở thành quy tắc ghi hoặc quy tắc toàn cục.

## 15. Các điểm cần ghi nhớ

- `typeHandler` trên một trường của `resultMap` cho phép chọn quy tắc chuyển đổi cục bộ.
- `column`/`property` xác định nguồn và đích; handler xác định cách chuyển giá trị.
- Cùng kiểu Java không có nghĩa mọi cột dùng cùng định dạng lưu trữ.
- Cần cài đặt đúng các phương thức đọc, bảo toàn `NULL` và xử lý dữ liệu không hợp lệ có chủ đích.
- Tham chiếu handler trực tiếp không đòi hỏi phải đăng ký nó thành mặc định toàn cục.
- Cấu hình đọc kết quả và cấu hình tham số ghi là hai nơi cần được xem riêng.
- Handler nên stateless, tập trung chuyển đổi dữ liệu và được kiểm chứng qua Mapper thật.