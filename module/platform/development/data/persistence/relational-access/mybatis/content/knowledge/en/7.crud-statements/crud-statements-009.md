# Chọn statementType PREPARED, STATEMENT hoặc CALLABLE

## 1. statementType chọn cách MyBatis giao tiếp với JDBC

Một câu SQL đúng vẫn cần được thực thi bằng API JDBC phù hợp. Truy vấn có giá trị đầu vào, câu SQL cố định và lời gọi stored procedure không nhất thiết dùng cùng loại statement.

Trong chương **Câu lệnh CRUD** của module **MYBATIS**, thuộc tính `statementType` cho biết MyBatis tạo loại đối tượng JDBC nào để thực hiện statement:

- `PREPARED` tương ứng với `PreparedStatement`.
- `STATEMENT` tương ứng với `Statement`.
- `CALLABLE` tương ứng với `CallableStatement`.

MyBatis cho phép ứng dụng Java chủ động viết SQL, đồng thời ánh xạ tham số và kết quả về đối tượng nhất quán. Chọn statementType đúng giúp giữ đường đi từ SQL, TypeHandler đến JDBC phù hợp với hợp đồng của câu lệnh.

Đây không phải lựa chọn giữa SELECT, INSERT, UPDATE và DELETE. Cùng một loại thao tác SQL có thể sử dụng một cơ chế statement khác nhau khi có lý do phù hợp.

## 2. Bảng lựa chọn nhanh

| statementType | API JDBC | Tình huống thường phù hợp | Điểm cần giữ rõ |
| --- | --- | --- | --- |
| `PREPARED` | `PreparedStatement` | CRUD có tham số giá trị | Dùng `#{...}` để gán giá trị; đây là mặc định thông thường |
| `STATEMENT` | `Statement` | SQL cố định không cần cơ chế bind tham số | Không tự gán giá trị vào các placeholder do `#{...}` tạo ra |
| `CALLABLE` | `CallableStatement` | Stored procedure/function theo API gọi của driver | Khai báo mode và kiểu cho tham số OUT/INOUT; kiểm tra hợp đồng routine |

Cú pháp trong XML:

```xml
<select id="findBalance" statementType="PREPARED" resultType="java.math.BigDecimal">
  SELECT balance FROM account WHERE id = #{id}
</select>
```

Khi không khai báo, statementType của statement MyBatis thông thường là PREPARED. Không cần lặp thuộc tính này ở mọi CRUD nếu dự án đã chấp nhận mặc định và không cần làm rõ riêng.

Các giá trị là tên của enum `org.apache.ibatis.mapping.StatementType`. Dùng đúng tên `PREPARED`, `STATEMENT`, `CALLABLE` trong cấu hình.

## 3. Bốn quyết định độc lập thường bị nhầm lẫn

| Quyết định | Ví dụ | Điều nó điều khiển |
| --- | --- | --- |
| Loại thao tác MyBatis | `<select>`, `<insert>`, `<update>`, `<delete>` | Đường xử lý truy vấn hoặc cập nhật, cùng các thuộc tính liên quan |
| Loại JDBC statement | `statementType="PREPARED"` | Đối tượng JDBC được tạo để thực thi |
| Loại executor | `SIMPLE`, `REUSE`, `BATCH` | Cách MyBatis điều phối/tái sử dụng/gom các thao tác |
| Cơ chế giao dịch | JDBC thuần hoặc tích hợp framework | Quyền sở hữu commit, rollback và kết nối |

Ví dụ, PREPARED không đồng nghĩa MyBatis chắc chắn giữ lại cùng một PreparedStatement cho mọi request. Việc tái sử dụng statement còn liên quan executor, vòng đời phiên, pool và JDBC driver.

CALLABLE cũng không tự tạo một giao dịch bao trùm nghiệp vụ. Stored procedure và caller vẫn phải có quy tắc quản lý giao dịch rõ ràng.

```mermaid
flowchart TD
    A[MappedStatement] --> B[Loại thao tác và SQL]
    A --> C[statementType]
    C --> D{Chọn handler JDBC}
    D -->|PREPARED| E[PreparedStatement]
    D -->|STATEMENT| F[Statement]
    D -->|CALLABLE| G[CallableStatement]
    H[Executor của phiên] --> D
    I[Giao dịch và kết nối] --> E
    I --> F
    I --> G
```

## 4. PREPARED: lựa chọn thông thường cho CRUD có tham số

### 4.1. SQL và giá trị được truyền riêng

Mapper:

```java
BigDecimal findBalance(@Param("id") long id);
```

XML:

```xml
<select id="findBalance"
        statementType="PREPARED"
        resultType="java.math.BigDecimal">
  SELECT balance
  FROM account
  WHERE id = #{id, jdbcType=BIGINT}
</select>
```

Về mặt mô hình, MyBatis tạo SQL có placeholder:

```sql
SELECT balance FROM account WHERE id = ?
```

Sau đó TypeHandler gán giá trị ID vào vị trí tương ứng trên PreparedStatement. Giá trị `id` không được nối vào văn bản SQL như một đoạn cú pháp tùy ý.

Cách này xử lý giá trị đầu vào theo hợp đồng JDBC và phù hợp cho phần lớn thao tác CRUD.

### 4.2. Ví dụ cập nhật có điều kiện

```xml
<update id="addAmount" statementType="PREPARED">
  UPDATE account
  SET balance = balance + #{amount, jdbcType=DECIMAL}
  WHERE id = #{id, jdbcType=BIGINT}
</update>
```

Mapper có thể trả `int` để caller kiểm tra số dòng theo hợp đồng cập nhật trong chế độ thực thi thích hợp:

```java
int addAmount(
    @Param("id") long id,
    @Param("amount") BigDecimal amount
);
```

Phải kiểm tra đầu vào, phạm vi số và quy tắc nghiệp vụ. PREPARED giúp gán giá trị, không tự biết amount có được phép âm, vượt hạn mức hoặc làm số dư sai hay không.

### 4.3. Không đặt dấu nháy quanh placeholder

Viết:

```xml
WHERE email = #{email, jdbcType=VARCHAR}
```

Không viết placeholder bên trong cặp nháy SQL để cố biểu diễn chuỗi. Driver gán giá trị chuỗi theo API; MyBatis không cần ứng dụng tự chèn dấu nháy quanh giá trị đã bind.

### 4.4. PREPARED không bảo đảm mọi lợi ích ở tầng máy chủ

PreparedStatement là API JDBC. Driver và cơ sở dữ liệu quyết định cách chuẩn bị, cache kế hoạch và giao tiếp ở tầng máy chủ, bao gồm các chế độ hoặc ngưỡng riêng.

Không khẳng định chỉ cần PREPARED thì mọi câu lệnh được server chuẩn bị đúng một lần và dùng lại vĩnh viễn. Khi tối ưu, cần đo trên driver, pool, executor và truy vấn thực tế.

## 5. STATEMENT: SQL phải tự là câu lệnh có thể thực thi

### 5.1. Trường hợp SQL cố định

Ví dụ một truy vấn lấy thời điểm theo cơ sở dữ liệu:

```java
Timestamp currentDatabaseTime();
```

```xml
<select id="currentDatabaseTime"
        statementType="STATEMENT"
        resultType="java.sql.Timestamp"
        useCache="false"
        flushCache="true">
  SELECT CURRENT_TIMESTAMP
</select>
```

Cú pháp SELECT CURRENT_TIMESTAMP phù hợp với các hệ như H2 hoặc PostgreSQL trong ngữ cảnh minh họa. Với hệ quản trị khác, chọn câu SQL tương ứng.

Statement nhận SQL đã hoàn chỉnh, không có vị trí giá trị cần bind. PREPARED cũng có thể thực thi một truy vấn không tham số như vậy; dùng STATEMENT không phải yêu cầu bắt buộc chỉ vì SQL không có `#{...}`.

Ví dụ tắt cache cấp hai và yêu cầu flush cache để việc quan sát không bị local cache trả lại một kết quả cũ. Dù SQL chạy lại, giá trị CURRENT_TIMESTAMP vẫn có thể ổn định trong một giao dịch theo quy tắc của hệ quản trị, nên không dùng việc hai timestamp bằng nhau làm bằng chứng chắc chắn rằng statement đã không chạy.

### 5.2. Vì sao không đổi sang STATEMENT rồi giữ nguyên #{id}?

Mẫu sau không có cơ chế gán giá trị phù hợp:

```xml
<!-- Mẫu sai cho mục tiêu bind ID. -->
<select id="findBalance" statementType="STATEMENT"
        resultType="java.math.BigDecimal">
  SELECT balance
  FROM account
  WHERE id = #{id}
</select>
```

MyBatis vẫn xử lý `#{id}` thành vị trí tham số trong BoundSql. Nhưng đường Statement không thực hiện thao tác gán giá trị như PreparedStatement. Nó không tự thay dấu hỏi bằng ID rồi gửi lại SQL hoàn chỉnh.

Kết quả có thể là lỗi cú pháp hoặc lỗi ở driver do SQL còn dấu hỏi ở nơi không được bind. Cách sửa thông thường là dùng PREPARED cho câu lệnh có tham số giá trị.

### 5.3. Không thay bằng chèn chuỗi để né lỗi

Đổi `#{id}` thành `${id}` sẽ đưa nội dung vào văn bản SQL. Đây là một thay đổi cơ chế xử lý đầu vào, không phải cách giữ nguyên tính chất parameter binding của PREPARED.

Không dùng STATEMENT kèm chèn chuỗi người dùng chỉ vì một ví dụ có vẻ chạy nhanh hoặc dễ ghép câu SQL hơn. Với giá trị thông thường, chọn PREPARED và bind tham số.

Nếu cần thay tên cột hoặc hướng sắp xếp, placeholder giá trị không thể thay một thành phần cú pháp SQL như định danh. Ứng dụng phải chọn từ các phương án được kiểm soát, chẳng hạn các nhánh SQL cố định đã cho phép, trong khi các giá trị lọc vẫn đi qua `#{...}`.

## 6. Ví dụ hai loại statement trong cùng Mapper

### 6.1. Schema minh họa

```sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(12, 2) NOT NULL
);

INSERT INTO account (id, balance) VALUES (1, 100.00);
```

### 6.2. Interface

```java
package com.example.persistence;

import java.math.BigDecimal;
import java.sql.Timestamp;
import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    BigDecimal findBalance(@Param("id") long id);

    int addAmount(
        @Param("id") long id,
        @Param("amount") BigDecimal amount
    );

    Timestamp currentDatabaseTime();
}
```

### 6.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.AccountMapper">
  <select id="findBalance" statementType="PREPARED"
          resultType="java.math.BigDecimal">
    SELECT balance
    FROM account
    WHERE id = #{id, jdbcType=BIGINT}
  </select>

  <update id="addAmount" statementType="PREPARED">
    UPDATE account
    SET balance = balance + #{amount, jdbcType=DECIMAL}
    WHERE id = #{id, jdbcType=BIGINT}
  </update>

  <select id="currentDatabaseTime" statementType="STATEMENT"
          resultType="java.sql.Timestamp"
          useCache="false" flushCache="true">
    SELECT CURRENT_TIMESTAMP
  </select>
</mapper>
```

Giả định factory đã nạp Mapper, có data source/driver phù hợp và dữ liệu mẫu được tạo trong cơ sở dữ liệu kiểm tra. Một lời gọi đọc:

```java
try (SqlSession session = factory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    BigDecimal balance = mapper.findBalance(1L);
    if (balance == null || balance.compareTo(new BigDecimal("100.00")) != 0) {
        throw new IllegalStateException("Sai số dư của fixture");
    }
    System.out.println(mapper.currentDatabaseTime());
}
```

`SqlSession` thuộc `org.apache.ibatis.session`. Hai statement dùng cùng một phiên nhưng được thực thi qua API JDBC khác nhau theo cấu hình từng statement.

## 7. CALLABLE: giao tiếp với stored procedure hoặc function

CallableStatement hỗ trợ cách gọi routine qua JDBC, gồm các tham số đầu vào, đầu ra và vừa vào vừa ra.

| Mode | Vai trò | Việc MyBatis/JDBC cần làm |
| --- | --- | --- |
| `IN` | Giá trị truyền vào routine | Gán giá trị theo kiểu/handler phù hợp |
| `OUT` | Routine ghi kết quả ra vị trí tham số | Đăng ký loại đầu ra và đọc giá trị sau khi thực thi |
| `INOUT` | Giá trị đầu vào đồng thời là vị trí nhận đầu ra | Vừa gán đầu vào vừa đăng ký/đọc đầu ra |

Cú pháp gọi procedure thường được viết dưới dạng escape JDBC:

```text
{call procedure_name(?, ?, ?)}
```

Trong Mapper, các dấu hỏi thường được tạo từ `#{...}` có mode phù hợp, thay vì viết tay dấu hỏi mà không có parameter mapping.

Cú pháp routine, khả năng trả result set, kiểu OUT đặc biệt và cách driver xử lý escape khác nhau giữa các hệ quản trị. Một số driver còn có tùy chọn kết nối quyết định cách phân biệt lời gọi procedure và function. Cần kiểm tra hợp đồng trên hệ quản trị và driver mục tiêu.

Không chuyển một SELECT thông thường thành lời gọi thủ tục chỉ bằng cách đặt CALLABLE. SQL vẫn phải là một câu gọi hợp lệ cho API và routine đang dùng.

## 8. Ví dụ CALLABLE với tham số OUT

### 8.1. Hợp đồng routine giả định

Giả sử cơ sở dữ liệu mục tiêu đã có procedure `adjust_balance` với hợp đồng:

| Vị trí | Tên mô tả | Mode | Loại |
| --- | --- | --- | --- |
| 1 | account_id | IN | Số nguyên lớn |
| 2 | delta | IN | Số thập phân |
| 3 | new_balance | OUT | Số thập phân |

Routine cập nhật số dư và trả số dư mới qua tham số thứ ba. Nó không tự commit công việc của caller trong ví dụ này.

Đây là hợp đồng minh họa để tập trung vào Mapper. Cần tạo routine với cú pháp của hệ quản trị thực tế và xác nhận JDBC driver hỗ trợ lời gọi tương ứng; không coi ví dụ là một script procedure dùng nguyên trạng cho mọi database.

### 8.2. Đối tượng chứa cả đầu vào và đầu ra

```java
package com.example.command;

import java.math.BigDecimal;

public class BalanceCall {
    private Long accountId;
    private BigDecimal delta;
    private BigDecimal newBalance;

    public Long getAccountId() { return accountId; }
    public void setAccountId(Long accountId) { this.accountId = accountId; }
    public BigDecimal getDelta() { return delta; }
    public void setDelta(BigDecimal delta) { this.delta = delta; }
    public BigDecimal getNewBalance() { return newBalance; }
    public void setNewBalance(BigDecimal newBalance) {
        this.newBalance = newBalance;
    }
}
```

MyBatis cần gán được giá trị OUT vào đối tượng tham số. Vì vậy, property newBalance có setter và không được thiết kế như một trường bất biến không có đường gán phù hợp.

### 8.3. Mapper interface và XML

```java
package com.example.persistence;

import com.example.command.BalanceCall;

public interface BalanceProcedureMapper {
    void adjustBalance(BalanceCall call);
}
```

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.BalanceProcedureMapper">
  <update id="adjustBalance"
          statementType="CALLABLE"
          parameterType="com.example.command.BalanceCall">
    {call adjust_balance(
      #{accountId, mode=IN, jdbcType=BIGINT},
      #{delta, mode=IN, jdbcType=DECIMAL},
      #{newBalance, mode=OUT, jdbcType=DECIMAL,
        javaType=java.math.BigDecimal}
    )}
  </update>
</mapper>
```

`jdbcType` của OUT cần được khai báo để JDBC đăng ký loại đầu ra. `javaType` làm rõ kiểu Java nhận kết quả; TypeHandler phù hợp hỗ trợ việc đọc giá trị về newBalance.

Mapper có một JavaBean không annotate nên XML truy cập trực tiếp accountId, delta, newBalance. Nếu dùng `@Param("call")`, phải đổi các đường dẫn sang `call.accountId`, `call.delta`, `call.newBalance` tương ứng.

Chọn kiểu trả về void để không làm người đọc nhầm rằng giá trị trả về Java là số dư mới. Số dư được lấy từ property OUT sau khi gọi thành công. Nếu phương thức dùng kiểu số cho đường update, giá trị đó liên quan update count của thực thi, không tự trở thành một tham số OUT nghiệp vụ.

### 8.4. Gọi trong giao dịch MyBatis thuần

```java
BalanceCall command = new BalanceCall();
command.setAccountId(1L);
command.setDelta(new BigDecimal("25.00"));

try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
    try {
        session.getMapper(BalanceProcedureMapper.class)
            .adjustBalance(command);

        if (command.getNewBalance() == null) {
            throw new IllegalStateException("Routine chưa trả số dư theo hợp đồng");
        }

        session.commit();
    } catch (RuntimeException failure) {
        try {
            session.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}

System.out.println(command.getNewBalance());
```

Đoạn trích giả định cấu hình dùng cơ chế JDBC thuần, routine tham gia giao dịch caller và không tự kết thúc giao dịch. Chọn SIMPLE giúp ví dụ không trộn thêm thời điểm thực thi batch vào hợp đồng OUT.

OUT đã có giá trị trong object không chứng minh giao dịch đã commit. Nếu một bước sau đó lỗi và giao dịch rollback, các property Java đã bị gán không tự quay về giá trị cũ. Không dùng lại chúng như bằng chứng dữ liệu cuối cùng trong cơ sở dữ liệu.

## 9. INOUT, function và result set là các hợp đồng khác nhau

### 9.1. INOUT

Một placeholder INOUT có thể có dạng:

```xml
#{balance, mode=INOUT, jdbcType=DECIMAL, javaType=java.math.BigDecimal}
```

Giá trị trước lời gọi là đầu vào; giá trị sau lời gọi là đầu ra. Đối tượng phải cung cấp khả năng đọc và ghi property tương ứng.

Cần xét cả trường hợp đầu vào null và kiểu JDBC dùng khi đăng ký/gán null. Không coi mode INOUT là cơ chế tự cộng dồn hay tự hợp nhất object của ứng dụng.

### 9.2. Function có vị trí trả về

Một hình dạng escape JDBC thường gặp cho function là:

```text
{? = call function_name(?)}
```

Vị trí đầu là giá trị trả về theo hợp đồng JDBC, cần được mô tả bằng parameter mapping phù hợp nếu sử dụng qua MyBatis. Một số function cũng có thể được gọi bằng SELECT thông thường trong hệ quản trị tương ứng; khi đó PREPARED có thể là lựa chọn đúng.

Phân biệt cách gọi ở tầng JDBC với khái niệm routine ở database. Không kết luận mọi function bắt buộc dùng CALLABLE trong mọi dialect.

### 9.3. Routine trả result set

Nếu routine trả các hàng dữ liệu, Mapper có thể cần đường select và resultMap để ánh xạ các hàng đó, ví dụ hình dạng:

```xml
<select id="findAccountsByRegion"
        statementType="CALLABLE"
        resultMap="accountResult">
  {call find_accounts_by_region(#{region, mode=IN, jdbcType=VARCHAR})}
</select>
```

Đây là đoạn trích cho một routine có hợp đồng trả result set trực tiếp và một resultMap accountResult đã định nghĩa. Nó không thay thế cấu hình riêng cho OUT cursor, nhiều result set hoặc kiểu do vendor cung cấp.

Một result set, một tham số OUT và update count là ba kênh kết quả khác nhau. Chọn chữ ký Mapper dựa trên kênh thực sự mà routine trả, không dựa vào việc tất cả đều là “kết quả sau khi gọi”.

## 10. Dùng annotation thay cho XML

Với Mapper annotation, `@Options` có thể chỉ định statementType:

```java
import java.math.BigDecimal;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.mapping.StatementType;

@Select("SELECT balance FROM account WHERE id = #{id}")
@Options(statementType = StatementType.PREPARED)
BigDecimal findBalance(@Param("id") long id);
```

Ví dụ này là phương án thay thế cho statement XML cùng mục đích. Không đăng ký trùng cùng statement ID bằng cả hai cách.

CALLABLE cũng có thể dùng annotation với câu gọi và parameter mapping phù hợp. Khi nhiều tham số INOUT/OUT hoặc nhiều kiểu kết quả làm annotation khó đọc, XML thường thuận tiện hơn để xem toàn bộ hợp đồng.

Cơ chế MyBatis và JDBC vẫn như nhau; chuyển từ XML sang annotation không làm một Statement thường tự có khả năng bind như PreparedStatement.

## 11. Cache và giao dịch vẫn phải được cấu hình đúng

### 11.1. CALLABLE không tự nói routine có ghi dữ liệu hay không

Một procedure có thể chỉ đọc hoặc có thể thay đổi nhiều bảng. statementType chỉ chọn CallableStatement, không mô tả đầy đủ tác dụng phụ đó.

Nếu ánh xạ một routine ghi dữ liệu như một truy vấn chỉ đọc rồi để cache hoạt động theo giả định không có thay đổi, ứng dụng có thể thấy dữ liệu cũ hoặc quản lý trạng thái phiên không đúng mục tiêu. Phải chọn khai báo statement và các thuộc tính liên quan phù hợp với hợp đồng routine, cùng hỗ trợ của phiên bản MyBatis đang dùng.

Đối với select có tham số OUT, không nên mong cơ chế cache thông thường thay thế việc thực thi routine và gán OUT. MyBatis có các giới hạn riêng cho việc cache các lời gọi callable có đầu ra; cần kiểm tra cơ chế được hỗ trợ thay vì tự bật useCache cho mọi trường hợp.

### 11.2. Routine và caller không nên tranh quyền commit

Ví dụ thủ tục và Java đều muốn sở hữu commit có thể khiến một bước đã được chấp nhận trước khi caller quyết định rollback.

Cần xác định rõ:

- Routine có tự commit, dùng giao dịch tự trị hoặc thao tác đặc biệt nào không.
- Caller dùng auto-commit hay giao dịch nhiều bước.
- Framework/container có quản lý giao dịch không.
- Những thay đổi nào phải cùng thành công hoặc cùng bị hủy.

Trong Spring Boot, sử dụng Mapper và ranh giới transaction do lớp tích hợp quản lý. Không sao chép commit/rollback thủ công của ví dụ MyBatis thuần lên `SqlSessionTemplate`.

### 11.3. Timeout không phải quyền quản lý giao dịch

`timeout` của statement liên quan thời gian chờ ở tầng JDBC theo hỗ trợ của driver. Nó không tự chọn commit/rollback khi một routine có nhiều tác dụng phụ và không biến CALLABLE thành một giao dịch riêng.

Lỗi kết nối tại thời điểm hoàn tất cũng có thể khiến caller chưa xác định được trạng thái cuối cùng. Nghiệp vụ có retry cần cơ chế nhận diện và xử lý lặp phù hợp, đặc biệt với routine có tác dụng ghi.

## 12. Chẩn đoán các lỗi thường gặp

| Biểu hiện | Khả năng cần kiểm tra | Hướng xác minh |
| --- | --- | --- |
| STATEMENT còn dấu hỏi và database báo lỗi | Dùng `#{...}` nhưng không có đường bind PreparedStatement | Chọn PREPARED cho tham số giá trị |
| CALLABLE báo routine không tồn tại | Sai tên, schema hoặc chữ ký/kiểu tham số | Đối chiếu routine thực tế và quyền gọi |
| Gọi procedure như function hoặc ngược lại | Escape syntax hoặc tùy chọn driver không khớp | Kiểm tra tài liệu/hợp đồng driver mục tiêu |
| OUT không được đọc hoặc báo lỗi đăng ký | Thiếu mode, jdbcType, property hoặc kiểu đầu ra | Xem parameter mapping theo đúng thứ tự |
| Java nhận một số nhưng không phải giá trị OUT | Nhầm update count với đầu ra nghiệp vụ | Đọc property OUT hoặc ánh xạ đúng kênh kết quả |
| Chạy được nhưng dữ liệu không thay đổi sau khi kết thúc | Thiếu commit hoặc giao dịch bị hủy | Kiểm tra chủ sở hữu giao dịch và dữ liệu từ phạm vi mới |
| Có OUT nhưng sau đó rollback | Object Java vẫn giữ giá trị đã được gán | Xác minh lại dữ liệu, không coi object là trạng thái đã commit |
| Đọc timestamp lặp lại thấy cùng giá trị | Cache hoặc quy tắc thời gian của database | Quan sát SQL thật và ngữ nghĩa thời gian trong giao dịch |
| Câu gọi có nhiều kết quả nhưng Mapper chỉ xử lý một kênh | Hợp đồng result set/update count/OUT chưa đầy đủ | Thiết kế lại ánh xạ theo kết quả thực tế |

Giữ chuỗi nguyên nhân ngoại lệ để phân biệt lỗi chọn JDBC API với lỗi SQL, quyền thực thi hoặc dữ liệu. Không chuyển sang STATEMENT chỉ để thử né một lỗi binding mà chưa hiểu nguyên nhân.

## 13. Cách kiểm chứng lựa chọn statementType

### PREPARED

- Dùng fixture có giá trị biết trước.
- Quan sát SQL có placeholder và tham số được gán theo thứ tự đúng.
- Kiểm tra kết quả Java hoặc số dòng cập nhật trong chế độ thực thi đã chọn.
- Thử giá trị null nếu hợp đồng cho phép, với jdbcType và schema phù hợp.

### STATEMENT

- Dùng SQL cố định hợp lệ cho hệ quản trị.
- Xác nhận không cần tham số giá trị chưa được bind.
- Kiểm tra ảnh hưởng cache khi mục tiêu là quan sát một lần thực thi mới.
- Không dựa vào một chuỗi SQL được nối từ đầu vào bên ngoài để kết luận lựa chọn này phù hợp.

### CALLABLE

- Kiểm tra đủ số lượng, thứ tự, mode và loại JDBC của tham số.
- Đối chiếu cả OUT lẫn dữ liệu thực nếu routine có ghi.
- Tạo một đường lỗi sau khi routine thay đổi dữ liệu để xác minh rollback theo hợp đồng giao dịch.
- Nếu có result set hoặc nhiều kênh đầu ra, kiểm tra từng kênh.
- Chạy trên hệ quản trị và driver mục tiêu; mock hoặc database khác có thể không tái hiện hợp đồng routine.

Các bước trên là nội dung kiểm thử tích hợp của ứng dụng. Việc XML được phân tích thành công chỉ xác nhận cấu hình đọc được, không chứng minh mọi routine tồn tại hoặc JDBC driver chấp nhận cách gọi.

## 14. Quy trình chọn cho một statement mới

1. **Xác định SQL có phải lời gọi routine không.** Nếu là truy vấn/cập nhật thông thường, bắt đầu từ PREPARED.
2. **Xác định có giá trị đầu vào cần bind không.** Có thì giữ cơ chế prepared binding, không đổi sang chèn chuỗi để phù hợp Statement.
3. **Nếu là routine, đọc hợp đồng JDBC thực tế.** Phân biệt procedure, function, OUT, INOUT, result set và update count.
4. **Chọn chữ ký Mapper theo kết quả.** Object/list cho dữ liệu hàng, property mutable cho OUT trong mô hình phù hợp, số dòng cho đường cập nhật khi có ý nghĩa.
5. **Xác định giao dịch và cache.** Chọn statementType xong vẫn phải biết ai commit và những dữ liệu nào cần vô hiệu hóa.
6. **Kiểm chứng bằng fixture.** Đối chiếu cả đường thành công và đường thất bại cần thiết.

STATEMENT là lựa chọn có chủ đích khi API Statement phù hợp, không phải một chế độ “thấp hơn nên nhanh hơn” cho toàn bộ ứng dụng. CALLABLE cũng là công cụ cho một hợp đồng routine cụ thể, không phải tên gọi khác của việc cập nhật nhiều hàng.

## 15. Bài tập củng cố

### Bài tập 1: Sửa statement không bind

Một select đặt STATEMENT nhưng dùng `WHERE id = #{id}`. Vì sao chuyển `#{id}` thành `${id}` không phải cách sửa giữ nguyên hợp đồng?

**Gợi ý:** chèn chuỗi thay đổi cơ chế xử lý đầu vào. Với giá trị ID, chọn PREPARED để gán tham số JDBC như dự kiến.

### Bài tập 2: Phân biệt executor

PREPARED có đồng nghĩa REUSE không? Nếu dùng executor SIMPLE, SQL có tham số còn dùng PreparedStatement được không?

**Gợi ý:** statementType và executor là hai lựa chọn khác nhau. SIMPLE vẫn có thể tạo PreparedStatement cho statement PREPARED.

### Bài tập 3: Đọc giá trị OUT

Procedure trả số dư qua tham số thứ ba, Mapper dùng đường update. Có thể mặc định lấy giá trị int trả về Java làm số dư không?

**Gợi ý:** không. Update count khác tham số OUT; đọc property được ánh xạ OUT hoặc thiết kế đúng kênh kết quả.

### Bài tập 4: Giao dịch sau CALLABLE

newBalance đã có giá trị, nhưng một bước sau lỗi và caller rollback. newBalance trong object có tự trở về null không?

**Gợi ý:** không. Trạng thái object Java không tự rollback theo dữ liệu cơ sở dữ liệu. Phải hiểu lại phạm vi sử dụng object và trạng thái cuối cùng.

### Bài tập 5: Function qua SELECT

Một function của database được gọi hợp lệ bằng SELECT và nhận giá trị đầu vào. Có bắt buộc dùng CALLABLE chỉ vì nó là function không?

**Gợi ý:** không. Chọn theo API/cú pháp được driver và database hỗ trợ; SELECT thông thường có thể dùng PREPARED.

### Bài tập 6: Timestamp không đổi

Hai lần chạy SELECT CURRENT_TIMESTAMP trả cùng giá trị. Điều đó có đủ chứng minh cache đã trả kết quả không?

**Gợi ý:** chưa. Một số database định nghĩa giá trị theo thời điểm của giao dịch. Quan sát cả SQL thực thi và quy tắc thời gian của hệ quản trị.

## 16. Các nguyên tắc cần giữ

PREPARED là lựa chọn thông thường cho CRUD có giá trị đầu vào; STATEMENT phù hợp khi SQL hoàn chỉnh không cần đường bind tham số; CALLABLE dùng cho hợp đồng gọi routine qua JDBC.

Chọn API JDBC riêng với loại thao tác, executor và giao dịch. Với CALLABLE, mô tả rõ từng tham số IN/OUT/INOUT và phân biệt tham số đầu ra, result set với update count. Sau cấu hình, xác minh trên driver và dữ liệu thật của môi trường kiểm tra để biết lựa chọn hoạt động đúng như hợp đồng.