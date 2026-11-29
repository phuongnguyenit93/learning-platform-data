# Đăng ký và lấy Mapper bằng SqlSession.getMapper

## 1. Từ interface Java đến một thao tác SQL

Trong module **MYBATIS**, ứng dụng Java chủ động viết SQL và dùng MyBatis để ánh xạ tham số, kết quả về đối tượng một cách nhất quán. Mapper interface là điểm gọi thuận tiện cho ứng dụng, nhưng một interface không tự có mã thực thi SQL. MyBatis cần biết interface đó, biết các statement tương ứng và biết phiên làm việc sẽ thực hiện lời gọi.

Bài học thuộc chương **Mapper**, tập trung vào hai bước:

1. **Đăng ký Mapper** trong Configuration dùng để dựng SqlSessionFactory.
2. **Lấy Mapper** từ một SqlSession bằng `getMapper(...)` và sử dụng trong phạm vi phiên đó.

Sau bài học, bạn cần phân biệt được ba trạng thái: interface có trên classpath, interface đã nằm trong Mapper registry và phương thức có statement SQL tương ứng. Đây là ba điều khác nhau, và thiếu điều nào cũng có thể làm chức năng không chạy.

Nền tảng này tiếp tục áp dụng khi Mapper sử dụng XML, SQL động, resultMap hoặc TypeHandler. Với giao dịch, cache, batch và tích hợp Spring Boot, cách quản lý phiên cần được xem xét thêm nhưng hợp đồng Mapper vẫn phải rõ ràng.

## 2. Đăng ký và lấy Mapper diễn ra ở hai thời điểm

```mermaid
flowchart TD
    A[Khởi tạo Configuration] --> B[Đăng ký interface và statement]
    B --> C[Dựng SqlSessionFactory]
    C --> D[Mở SqlSession cho công việc]
    D --> E[getMapper với Class của interface]
    E --> F[Proxy Mapper gắn với phiên]
    F --> G[Gọi phương thức]
    G --> H[Thực thi statement qua phiên]
```

Đăng ký thường diễn ra khi khởi động ứng dụng. Lấy và sử dụng Mapper trực tiếp diễn ra trong phạm vi đơn vị công việc.

```text
Configuration biết AccountMapper
    ≠
Một Mapper đang sử dụng được trong mọi phiên và mọi luồng
```

Registry cung cấp thông tin để tạo Mapper. Proxy lấy từ một phiên cụ thể dùng chính phiên đó để thực hiện các thao tác.

Không dựng lại factory hoặc thêm lại Mapper vào Configuration trước mỗi truy vấn. Sau khi factory được dùng chung, giữ cấu hình ổn định để tránh hành vi thay đổi giữa các luồng.

## 3. Ba điều kiện cần kiểm tra riêng

| Điều kiện | Câu hỏi | Ví dụ lỗi nếu thiếu |
| --- | --- | --- |
| Lớp/interface có trên classpath | JVM có nạp được `AccountMapper.class` không? | Lỗi nạp lớp hoặc sai module runtime |
| Mapper đã được đăng ký | Registry của đúng Configuration có biết interface này không? | Không lấy được Mapper qua `getMapper` |
| Có statement tương ứng | Phương thức cần gọi đã có SQL phù hợp chưa? | `Invalid bound statement` khi gọi phương thức |

Một interface rỗng hoặc một interface có phương thức chưa khai báo SQL vẫn có thể được đăng ký theo cơ chế core. Lấy được proxy không phải bằng chứng rằng tất cả phương thức của nó đều đã có SQL và thực thi thành công.

Ngược lại, MyBatis có API thực thi trực tiếp theo tên statement. Sự tồn tại của statement không tự chứng minh một Mapper interface tùy ý đã được đăng ký.

## 4. Mapper registry và getMapper

Trong Configuration, MyBatis quản lý tập Mapper đã đăng ký. Khi gọi:

```java
AccountMapper mapper = session.getMapper(AccountMapper.class);
```

về mặt ý nghĩa, MyBatis:

1. Tìm interface `AccountMapper` trong registry của Configuration mà phiên đang dùng.
2. Tạo proxy phù hợp cho interface đó.
3. Gắn cơ chế thực thi của proxy với SqlSession hiện tại.
4. Trả về đối tượng có kiểu Java là `AccountMapper` cho caller.

API có dạng generic:

```java
<T> T getMapper(Class<T> type);
```

Caller không cần ép kiểu từ `Object`, không viết `AccountMapperImpl` và không tự tạo proxy.

`getMapper(...)` không có nghĩa “đọc toàn bộ dữ liệu của bảng”. Nó lấy đối tượng đại diện cho API Mapper. SQL nghiệp vụ được thực hiện khi gọi phương thức tương ứng, trừ các khác biệt do cache hoặc loại thao tác.

Không dựa vào tên lớp proxy hoặc so sánh danh tính hai proxy để xác định Mapper đã đăng ký đúng. Điều cần kiểm tra là interface, Configuration, phiên và kết quả thực thi.

## 5. Ví dụ chính: đăng ký bằng Java và SQL annotation

Ví dụ dùng PostgreSQL và MyBatis core để tách rõ việc đăng ký khỏi cơ chế quét của Spring.

### 5.1. Chuẩn bị dữ liệu thử

Trong cơ sở dữ liệu thử riêng:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);

INSERT INTO accounts (id, display_name)
VALUES (1001, 'Nguyễn An');
```

Đây là script khởi tạo một bảng chưa tồn tại. Nếu môi trường đã có bảng, kiểm tra trạng thái trước khi thao tác. Dữ liệu mẫu phải được commit để kết nối ứng dụng có thể nhìn thấy theo cơ chế giao dịch đang dùng.

### 5.2. Khai báo Mapper

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface AccountMapper {
    @Select("SELECT display_name FROM accounts WHERE id = #{id}")
    String findDisplayName(@Param("id") long id);

    @Update("UPDATE accounts SET display_name = #{name} WHERE id = #{id}")
    int rename(@Param("id") long id, @Param("name") String name);
}
```

Trong ví dụ:

- Interface định nghĩa API mà caller sử dụng.
- Annotation định nghĩa SQL cho các statement.
- `@Param` tạo tên tham số tường minh để dùng trong `#{...}`.
- SQL dùng bind giá trị, không nối trực tiếp đầu vào thành cú pháp SQL.

Chưa có bước nào tự đăng ký interface chỉ vì file đã được biên dịch.

### 5.3. Chương trình khởi tạo và truy vấn

Dự án cần MyBatis core cùng JDBC driver PostgreSQL ở runtime phù hợp. Chương trình sau đọc cấu hình kết nối từ môi trường và đăng ký Mapper bằng Java:

```java
package example.mybatis;

import javax.sql.DataSource;
import org.apache.ibatis.datasource.unpooled.UnpooledDataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class MapperDemo {
    private MapperDemo() {
    }

    public static void main(String[] args) {
        long id = args.length == 0 ? 1001L : Long.parseLong(args[0]);
        if (id <= 0) {
            throw new IllegalArgumentException("Mã tài khoản phải dương");
        }

        DataSource dataSource = new UnpooledDataSource(
                "org.postgresql.Driver",
                requiredEnvironment("DB_URL"),
                requiredEnvironment("DB_USERNAME"),
                requiredEnvironment("DB_PASSWORD"));

        SqlSessionFactory factory = createFactory(dataSource);
        if (!factory.getConfiguration().hasMapper(AccountMapper.class)) {
            throw new IllegalStateException("AccountMapper chưa đăng ký");
        }
        if (!factory.getConfiguration().hasStatement(
                "example.mybatis.AccountMapper.findDisplayName")) {
            throw new IllegalStateException("Statement truy vấn chưa đăng ký");
        }

        try (SqlSession session = factory.openSession()) {
            AccountMapper mapper = session.getMapper(AccountMapper.class);
            String name = mapper.findDisplayName(id);
            if (name == null) {
                System.out.println("Không tìm thấy tài khoản: " + id);
            } else {
                System.out.println("Tên hiển thị: " + name);
            }
        }
    }

    private static SqlSessionFactory createFactory(DataSource dataSource) {
        Environment environment = new Environment(
                "learning", new JdbcTransactionFactory(), dataSource);
        Configuration configuration = new Configuration(environment);
        configuration.addMapper(AccountMapper.class);
        return new SqlSessionFactoryBuilder().build(configuration);
    }

    private static String requiredEnvironment(String name) {
        String value = System.getenv(name);
        if (value == null || value.isEmpty()) {
            throw new IllegalStateException("Thiếu biến môi trường: " + name);
        }
        return value;
    }
}
```

Cấp `DB_URL` là JDBC URL PostgreSQL của cơ sở dữ liệu thử, cùng tài khoản và mật khẩu qua môi trường chạy. Không đưa mật khẩu thật vào kho mã hoặc log. Hàm trong ví dụ yêu cầu giá trị không rỗng; nếu môi trường có cơ chế xác thực đặc biệt, điều chỉnh hợp đồng kết nối tương ứng.

`UnpooledDataSource` giúp chương trình nhỏ không cần thêm vòng đời pool. Lựa chọn DataSource của dịch vụ thực tế cần được cấu hình theo môi trường riêng.

### 5.4. Dòng đăng ký quan trọng nhất

```java
configuration.addMapper(AccountMapper.class);
```

Dòng này đưa Mapper interface vào cấu hình. Khi xử lý interface, MyBatis đọc SQL annotation tương ứng và xây dựng thông tin statement.

Nếu bỏ dòng này trong chương trình Java thuần, chỉ có interface và annotation trên classpath vẫn chưa đủ để `session.getMapper(AccountMapper.class)` hoạt động.

### 5.5. Đối chiếu kết quả

Với dữ liệu ban đầu và mã `1001`:

```text
Tên hiển thị: Nguyễn An
```

Với một mã chắc chắn chưa tồn tại, chẳng hạn `9999` trong bộ dữ liệu thử:

```text
Không tìm thấy tài khoản: 9999
```

Cột `display_name` được khai báo `NOT NULL`, nên trong ví dụ này kết quả tên bằng `null` biểu diễn không có dòng phù hợp. Nếu truy vấn một cột nullable, giá trị scalar `null` có thể không phân biệt được “không có dòng” với “có dòng nhưng cột là NULL”; khi cần phân biệt, thiết kế kiểu kết quả phù hợp.

## 6. Đăng ký theo XML: interface và statement phải khớp

Một phương án khác là chuyển SQL ra Mapper XML. Khi dùng phương án này cho cùng interface, bỏ các annotation SQL tương ứng để tránh định nghĩa trùng statement.

### 6.1. Interface dùng XML

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    String findDisplayName(@Param("id") long id);
    int rename(@Param("id") long id, @Param("name") String name);
}
```

### 6.2. Nội dung Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.AccountMapper">
    <select id="findDisplayName" resultType="string">
        SELECT display_name
        FROM accounts
        WHERE id = #{id}
    </select>

    <update id="rename">
        UPDATE accounts
        SET display_name = #{name}
        WHERE id = #{id}
    </update>
</mapper>
```

Namespace và statement id tạo thành tên đầy đủ:

```text
example.mybatis.AccountMapper.findDisplayName
example.mybatis.AccountMapper.rename
```

Với Mapper interface thông thường, namespace phải khớp tên đầy đủ của interface và id phải khớp tên phương thức. MyBatis không phân biệt các overload chỉ bằng kiểu tham số trong XML; nên dùng tên thao tác riêng khi ý nghĩa hoặc hợp đồng khác nhau.

### 6.3. Hai cách nạp XML cần phân biệt

| Cách đăng ký | Vị trí XML cần hiểu |
| --- | --- |
| Nạp resource tường minh | Dùng đường resource đã khai báo, ví dụ `mapper/AccountMapper.xml` |
| Đăng ký interface và dựa vào tự tìm XML | Dùng đường quy ước theo tên interface, ví dụ `example/mybatis/AccountMapper.xml` |

Đăng ký resource trong cấu hình XML:

```xml
<mappers>
    <mapper resource="mapper/AccountMapper.xml"/>
</mappers>
```

Đặt phần này trong cấu hình MyBatis đầy đủ có Environment phù hợp. Khi XML được nạp và namespace trỏ tới interface có trên classpath, cơ chế nạp Mapper XML liên kết interface tương ứng với registry khi cần.

Đăng ký theo class:

```xml
<mappers>
    <mapper class="example.mybatis.AccountMapper"/>
</mappers>
```

Hoặc giữ cách Java:

```java
configuration.addMapper(AccountMapper.class);
```

Nếu dựa vào tự tìm XML theo interface, resource cần nằm tại `example/mybatis/AccountMapper.xml` trên classpath. Trong cấu trúc nguồn thông thường:

```text
src/main/resources/example/mybatis/AccountMapper.xml
```

Chỉ đặt XML ở `mapper/AccountMapper.xml` rồi gọi `addMapper(...)` không khiến MyBatis tự dò mọi thư mục. Đây là nguyên nhân phổ biến khiến registry có interface nhưng thiếu statement.

Không dùng đồng thời nhiều cách mà không biết tài nguyên nào đã được nạp. MyBatis có cơ chế theo dõi tài nguyên để tránh một số lần xử lý lặp, nhưng việc chủ động khai báo trùng SQL hoặc gọi đăng ký lại cùng interface vẫn có thể làm khởi tạo thất bại.

## 7. Quét package và giới hạn của annotation @Mapper

Có thể đăng ký nhóm Mapper trong Java:

```java
configuration.addMappers("example.mybatis.mapper");
```

Hoặc trong XML:

```xml
<mappers>
    <package name="example.mybatis.mapper"/>
</mappers>
```

Tổ chức một package riêng cho Mapper giúp phạm vi quét dễ kiểm soát. SQL vẫn phải đến từ annotation, XML theo cơ chế tìm phù hợp hoặc bước đăng ký statement tương ứng.

Quét package trong MyBatis core không có nghĩa mọi XML nằm ở một thư mục tùy ý đều tự được nạp. Cũng không nên giả định nó giống hoàn toàn bộ quét Mapper của Spring.

Đặt `@Mapper` trên interface trong một chương trình Java main không tự tạo ra cơ chế scanning. Với Java thuần, vẫn cần cấu hình đăng ký bằng API hoặc XML. Trong MyBatis-Spring/Spring Boot, annotation và `@MapperScan` có thể được cơ chế tích hợp sử dụng để tạo các thành phần Mapper có thể inject.

## 8. Phạm vi sống: Mapper trực tiếp gắn với SqlSession

### 8.1. Mẫu sử dụng phù hợp

```java
try (SqlSession session = factory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    String name = mapper.findDisplayName(1001L);
    // Dùng kết quả đã đọc trong phạm vi công việc.
}
```

Factory có thể được dùng lại theo vòng đời ứng dụng. Phiên thường sống trong phạm vi một đơn vị công việc, và Mapper lấy trực tiếp không nên sống lâu hơn phiên đó.

### 8.2. Mẫu vượt quá phạm vi

```java
public AccountMapper mapperForLater(SqlSessionFactory factory) {
    try (SqlSession session = factory.openSession()) {
        return session.getMapper(AccountMapper.class);
    }
}
```

Hàm trả proxy gắn với một phiên đã đóng. Caller nhận được một đối tượng Java nhưng không còn phạm vi phiên hợp lệ để thực thi SQL qua nó.

Cách sửa là thực hiện thao tác dữ liệu trong khối quản lý phiên và trả về kết quả, hoặc thiết kế một tầng quản lý phiên/giao dịch rõ ràng. Không giữ phiên mở vô thời hạn chỉ để proxy tiếp tục tồn tại.

### 8.3. Không chia sẻ Mapper trực tiếp giữa các luồng

SqlSession thông thường không được chia sẻ giữa nhiều luồng. Mapper lấy trực tiếp từ nó cũng dùng cùng phiên đó, nên không giải quyết vấn đề bằng cách chỉ chia sẻ proxy.

```text
Dùng chung factory
    → mỗi công việc mở phiên phù hợp
        → lấy Mapper trong phiên
            → thực hiện và kết thúc công việc
```

Không đưa Mapper trực tiếp vào tác vụ bất đồng bộ rồi đóng phiên ở luồng ban đầu. Tác vụ mới cần phạm vi phiên/giao dịch thích hợp của chính nó.

### 8.4. Khi kết quả còn cần tài nguyên

Một giá trị scalar đã đọc xong thường có thể dùng sau khi đóng phiên. Với Cursor hoặc các chiến lược tải trì hoãn, kết quả có thể còn phụ thuộc vào tài nguyên hoặc ngữ cảnh truy cập dữ liệu.

Không suy ra rằng trả về một đối tượng hoặc một Cursor luôn có nghĩa toàn bộ dữ liệu cần thiết đã được đọc hoàn chỉnh.

## 9. Giao dịch khi gọi Mapper ghi dữ liệu

Lấy Mapper không tự bắt đầu một ranh giới nghiệp vụ phù hợp. Trong Java thuần, cần xác định chế độ auto-commit và thực hiện commit/rollback.

Ví dụ dùng phương thức `rename`:

```java
public static void renameAccount(
        SqlSessionFactory factory, long id, String name) {
    if (name == null || name.trim().isEmpty()) {
        throw new IllegalArgumentException("Tên hiển thị không được rỗng");
    }
    try (SqlSession session = factory.openSession(false)) {
        try {
            AccountMapper mapper = session.getMapper(AccountMapper.class);
            int affectedRows = mapper.rename(id, name);
            if (affectedRows == 0) {
                throw new IllegalStateException("Không có dòng được cập nhật");
            }
            session.commit();
        } catch (RuntimeException exception) {
            session.rollback();
            throw exception;
        }
    }
}
```

Ví dụ giả định đường cập nhật thông thường như SIMPLE, không phải BATCH. Số dòng tác động được JDBC báo còn có khác biệt theo cơ sở dữ liệu/driver, nhất là khi giá trị mới bằng giá trị cũ; cần đối chiếu hợp đồng của môi trường trước khi suy luận nghiệp vụ chi tiết.

`openSession(false)` yêu cầu phiên không auto-commit. Không giả định đóng phiên sẽ tự commit thay đổi.

### Nhiều Mapper trong cùng công việc

Có thể lấy nhiều Mapper đã đăng ký từ cùng phiên:

```text
Một SqlSession
    → AccountMapper thực hiện cập nhật
    → Mapper khác thực hiện thao tác liên quan
    → commit khi tất cả thành công
```

Cùng phiên giúp các thao tác đi qua ngữ cảnh thực thi/giao dịch đó theo cấu hình. Nếu mỗi hàm tự mở phiên khác nhau và tự commit, việc cùng dùng một factory không tự gộp chúng thành một giao dịch nguyên tử.

Với executor BATCH, thời điểm thực thi và giá trị trả ngay từ update khác đường thông thường. Đó là lý do cần giữ rõ loại phiên khi giải thích kết quả của lời gọi Mapper.

## 10. getMapper khác gì selectOne theo tên statement?

Hai cách có thể cùng thực hiện một truy vấn đã đăng ký:

```java
String name = session.getMapper(AccountMapper.class)
        .findDisplayName(1001L);
```

Với statement XML tương ứng, cách gọi theo tên có thể là:

```java
java.util.Map<String, Object> parameters =
        new java.util.HashMap<String, Object>();
parameters.put("id", 1001L);
String name = session.selectOne(
        "example.mybatis.AccountMapper.findDisplayName", parameters);
```

| Khía cạnh | Mapper interface | Gọi theo chuỗi statement id |
| --- | --- | --- |
| Điểm gọi Java | Phương thức có tên và kiểu | Chuỗi tên statement cùng parameter object |
| Kiểm tra ở thời điểm biên dịch | Hỗ trợ kiểm tra chữ ký phương thức | Không kiểm tra được lỗi chính tả trong chuỗi id |
| Cần interface đăng ký | Có | Không phải điều kiện bắt buộc của chính API gọi theo id |
| Cần statement hợp lệ | Có với phương thức SQL cần gọi | Có |
| Vòng đời tài nguyên | Theo SqlSession | Theo SqlSession |

Mapper giúp caller thể hiện hợp đồng truy cập dữ liệu bằng Java và hỗ trợ refactor tốt hơn ở điểm gọi. Tuy nhiên, biên dịch được interface vẫn chưa chứng minh namespace, statement id hoặc ánh xạ đã đúng; kiểm thử tích hợp vẫn cần thiết.

Không đổi sang gọi chuỗi chỉ để né lỗi đăng ký chưa hiểu nguyên nhân. Trước hết xác định registry và statement của factory đang dùng.

## 11. Kiểm tra registry đúng chỗ

Hai phép kiểm tra hữu ích:

```java
Configuration configuration = factory.getConfiguration();
boolean knownMapper = configuration.hasMapper(AccountMapper.class);
boolean knownStatement = configuration.hasStatement(
        "example.mybatis.AccountMapper.findDisplayName");
```

Diễn giải:

| Mapper | Statement | Điều cần nghĩ tới |
| --- | --- | --- |
| Không | Không | Chưa nạp đúng cấu hình hoặc chưa đăng ký tài nguyên |
| Có | Không | Interface được đăng ký nhưng SQL tương ứng thiếu hoặc chưa nạp |
| Có | Có | Đã có cấu trúc cần thiết; tiếp tục kiểm tra thực thi, tham số và dữ liệu |
| Không | Có | Có statement nhưng interface đang hỏi chưa thuộc registry tương ứng |

Cần kiểm tra đúng factory mà phiên thực sự sử dụng. Một ứng dụng có thể có nhiều factory cho nhiều nguồn dữ liệu; việc kiểm tra factory A không chứng minh factory B đã có Mapper.

Trong môi trường nhiều classloader, hai lớp có cùng tên hiển thị nhưng được nạp bởi classloader khác nhau có thể không phải cùng một kiểu Java. Khi nguồn lớp hoặc module có dấu hiệu bất thường, kiểm tra cả classloader và runtime classpath.

Không sửa registry động trong lúc request đang chạy chỉ để làm `hasMapper` chuyển sang `true`. Sửa quy trình bootstrap và khởi tạo lại theo vòng đời được quản lý.

## 12. Phân biệt với Mapper được Spring inject

Mapper lấy trực tiếp từ SqlSession trong bài này có vòng đời gắn với phiên. Mapper được MyBatis-Spring đăng ký để inject thường đi qua cơ chế như SqlSessionTemplate, phối hợp với phiên theo ngữ cảnh giao dịch.

```text
Java thuần:
    caller mở phiên → getMapper → gọi → kết thúc phiên

MyBatis-Spring:
    service gọi Mapper được inject
        → cơ chế tích hợp chọn/quản lý phiên phù hợp
```

Vì vậy, service dùng chung có thể giữ Mapper được inject đúng cách trong Spring mà không đồng nghĩa nó đang giữ một SqlSession trực tiếp dùng chung giữa các luồng.

Không tự tạo một proxy từ phiên đã mở thủ công rồi đưa nó vào Spring như một bean thay thế cho cơ chế tích hợp. Cũng không tự gọi commit/rollback hoặc đóng phiên do tích hợp quản lý theo mẫu Java thuần.

Khi có nhiều factory trong Spring, Mapper scanning phải liên kết đúng factory hoặc template. Transaction manager cũng phải tương ứng với nguồn dữ liệu nghiệp vụ.

## 13. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra |
| --- | --- |
| Mapper type chưa được biết đến | Thiếu đăng ký interface trong Configuration của phiên |
| `Invalid bound statement` | Thiếu SQL, sai namespace/id hoặc XML không được nạp |
| Lỗi đăng ký trùng Mapper | Cùng interface được thêm lặp không phù hợp trong bootstrap |
| Lỗi statement đã tồn tại | Có định nghĩa SQL trùng, chẳng hạn cùng phương thức ở annotation và XML |
| `Parameter not found` | Tên `@Param` không khớp biểu thức `#{...}` |
| Lấy được proxy nhưng truy vấn đầu tiên lỗi kết nối | Registry đúng chưa chứng minh driver, URL và cơ sở dữ liệu sẵn sàng |
| Dùng Mapper sau khi phiên đóng | Proxy trực tiếp vượt quá phạm vi SqlSession |
| Lỗi chỉ xuất hiện khi chạy nhiều luồng | Chia sẻ phiên/Mapper trực tiếp hoặc trạng thái dùng chung không phù hợp |
| Một nhóm Mapper chạy sai cơ sở dữ liệu | Đăng ký vào hoặc lấy từ factory không đúng |

### Trình tự điều tra gợi ý

1. Xác định phiên được mở từ factory nào.
2. Kiểm tra interface có trong registry đó không.
3. Kiểm tra tên đầy đủ của statement cần gọi.
4. Xác định nguồn SQL là annotation hay XML và tài nguyên đã nạp.
5. Đối chiếu tên tham số và kiểu kết quả.
6. Sau khi cấu hình hợp lệ, kiểm tra kết nối và dữ liệu thật.
7. Kiểm tra phạm vi sống của phiên và đường xử lý ngoại lệ.

Giữ nguyên chuỗi nguyên nhân gốc trong log khi chẩn đoán. Không thay đồng thời tên phương thức, namespace và cách đăng ký vì sẽ khó biết thay đổi nào đã giải quyết lỗi.

## 14. Kiểm thử có ý nghĩa

Một kiểm thử chỉ mock AccountMapper có thể kiểm tra logic service, nhưng không chứng minh Mapper registry, XML hay SQL đúng.

Các kiểm tra tích hợp cần có trong dự án thực hành:

| Tình huống | Kết quả cần xác nhận |
| --- | --- |
| Khởi tạo cấu hình | Có đúng Mapper và statement mong đợi |
| Tìm mã tồn tại | Đúng tên từ dữ liệu thử |
| Tìm mã không tồn tại | Caller xử lý kết quả không có theo hợp đồng |
| Ghi dữ liệu rồi commit | Phiên mới đọc được giá trị đã lưu |
| Ghi dữ liệu rồi rollback | Phiên mới thấy trạng thái trước thay đổi |
| Cấu hình XML theo class | Resource quy ước được tìm và statement có mặt |
| Chạy hai công việc độc lập | Không chia sẻ SqlSession trực tiếp giữa chúng |

Dùng dữ liệu thử độc lập và trạng thái đã biết. Nếu kiểm tra đọc lại sau commit/rollback, một phiên mới giúp tránh nhầm lẫn do trạng thái hoặc local cache của phiên cũ.

Lấy được proxy mà chưa gọi phương thức mới chỉ kiểm tra một phần đường chạy. Phải có ít nhất một truy vấn thật cùng đối chiếu giá trị cụ thể.

## 15. Bài thực hành

### Bài 1: tách ba điều kiện

Trong một dự án thử, giữ interface trên classpath nhưng bỏ đăng ký. Quan sát lỗi ở `getMapper`. Khôi phục đăng ký rồi thử một phương thức chưa có SQL để phân biệt lỗi registry với lỗi statement.

Thực hiện từng thay đổi riêng và khôi phục sau khi quan sát. Không làm thí nghiệm trên cấu hình đang phục vụ môi trường thật.

### Bài 2: chuyển annotation sang XML

Chuyển hai SQL của AccountMapper sang XML. Chọn nạp resource tường minh hoặc XML theo đường quy ước của interface. Kiểm tra registry, statement và dữ liệu trả về.

Không giữ lại annotation SQL cho cùng statement khi đã chuyển sang XML.

### Bài 3: kiểm tra phạm vi phiên

Viết một hàm mở phiên, lấy Mapper, gọi truy vấn và trả kết quả scalar. So sánh với hàm trả Mapper ra ngoài sau khi đóng phiên. Giải thích vì sao hai giá trị trả về có yêu cầu tài nguyên khác nhau.

### Bài 4: giao dịch qua Mapper

Đổi tên một tài khoản trong giao dịch thử, chủ động rollback và dùng phiên mới đọc lại. Sau đó thử commit trên dữ liệu thử và xác minh giá trị đã được lưu.

Mục tiêu là thấy `getMapper` cung cấp API thực thi, còn tính nhất quán của thay đổi phụ thuộc cách tổ chức phiên và giao dịch.

## 16. Câu hỏi tự kiểm tra

1. Vì sao có interface trên classpath chưa đủ để gọi `getMapper`?
2. Lấy được Mapper proxy có chứng minh mọi phương thức đều có SQL không?
3. Namespace và statement id liên kết với interface/phương thức như thế nào?
4. Khi đăng ký theo class, MyBatis tự tìm XML theo đường nào?
5. Vì sao không giữ Mapper lấy từ phiên trực tiếp sau khi phiên đóng?
6. Dùng chung factory khác gì dùng chung SqlSession?
7. Vì sao cùng factory chưa đủ để hai thao tác ở hai phiên khác nhau có cùng giao dịch?
8. Khi nào gọi `selectOne` theo chuỗi không cần Mapper interface trong registry?
9. Mapper được Spring inject khác Mapper trực tiếp của bài học ở cơ chế quản lý phiên nào?
10. Kiểm thử nào chứng minh được cả đăng ký và thực thi SQL thay vì chỉ tạo proxy?

Hợp đồng cần nhớ là: đăng ký interface và statement ở thời điểm khởi tạo, lấy Mapper từ đúng phiên, gọi phương thức trong phạm vi tài nguyên hợp lệ và kiểm chứng kết quả dữ liệu. Từ đó, Mapper có thể mở rộng sang ánh xạ đối tượng, SQL động, TypeHandler và các thao tác nhiều bước mà không mất dấu phiên hay giao dịch đang phục vụ lời gọi.