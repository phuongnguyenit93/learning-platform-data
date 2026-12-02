# Chuẩn bị cơ sở dữ liệu và lược đồ cho ví dụ tối thiểu

## 1. Mục tiêu của bước thiết lập

Trước khi viết Mapper, ứng dụng phải có một cơ sở dữ liệu truy cập được, một lược đồ đúng và một tập dữ liệu đủ nhỏ để kiểm chứng bằng mắt. Nếu thiếu một trong các điều kiện này, lỗi kết nối, lỗi tên bảng và lỗi ánh xạ dễ bị nhầm lẫn với nhau.

Trong chương **Thiết lập** của module **MYBATIS**, bài học này chuẩn bị nền dữ liệu cho một ví dụ Java tối thiểu. MyBatis sẽ cho phép chủ động viết SQL rồi ánh xạ tham số và kết quả về đối tượng; còn việc tạo cơ sở dữ liệu, tạo bảng và nạp dữ liệu mẫu phải được thực hiện bằng quy trình khởi tạo rõ ràng.

Kết quả mong đợi:

- Có một JDBC URL thống nhất cho cả khởi tạo và truy vấn.
- Có bảng `app_user` cùng các ràng buộc cơ bản.
- Có ba dòng dữ liệu mẫu xác định trước.
- Có thể kiểm tra kết nối và dữ liệu bằng JDBC trước khi đưa Mapper vào.
- Có thể thực hiện một SELECT bằng MyBatis và nhận đúng hai người dùng đang hoạt động.

Bài sử dụng H2 chạy trong bộ nhớ để giảm số thành phần cần cài đặt. Các thư viện MyBatis và H2 cần được khai báo trong dự án với phiên bản tương thích do dự án quản lý. Những đoạn mã dưới đây không yêu cầu chạy một máy chủ cơ sở dữ liệu riêng.

## 2. Chọn môi trường cơ sở dữ liệu cho ví dụ

### 2.1. Vì sao dùng H2 trong bộ nhớ?

H2 hỗ trợ truy cập qua JDBC và có thể tạo cơ sở dữ liệu trong bộ nhớ của tiến trình Java. Điều này phù hợp khi cần quan sát luồng tối thiểu:

```text
Java -> JDBC DataSource -> H2
Java -> MyBatis Mapper -> JDBC DataSource -> H2
```

Bạn không cần chuẩn bị tài khoản quản trị, cổng mạng hoặc dịch vụ chạy nền để bắt đầu ví dụ.

Tuy nhiên, SQL, kiểu dữ liệu, cơ chế khóa và execution plan của H2 không đại diện đầy đủ cho PostgreSQL, MySQL hoặc các hệ quản trị khác. Khi dự án thực tế dùng hệ quản trị nào, các kiểm thử tích hợp quan trọng phải được thực hiện trên môi trường phù hợp với hệ đó.

### 2.2. Phân biệt database, schema và bảng

Trong ví dụ:

| Khái niệm | Giá trị hoặc vai trò |
| --- | --- |
| Database | Cơ sở dữ liệu H2 trong bộ nhớ có tên `mybatis_minimal` |
| Schema | Dùng schema mặc định `PUBLIC` của cấu hình H2 trong ví dụ |
| Bảng | `app_user` |
| DDL | SQL định nghĩa bảng và ràng buộc |
| DML | SQL thêm dữ liệu mẫu và các thao tác đọc/ghi sau đó |

Từ “lược đồ” trong bài chủ yếu chỉ cấu trúc bảng và các ràng buộc cần thiết. Không bắt buộc tạo thêm một schema có tên riêng chỉ để chạy ví dụ tối thiểu.

## 3. Hợp đồng kết nối phải thống nhất

Sử dụng các giá trị sau xuyên suốt ví dụ:

```properties
jdbc.driver=org.h2.Driver
jdbc.url=jdbc:h2:mem:mybatis_minimal;DB_CLOSE_DELAY=-1
jdbc.username=sa
jdbc.password=
```

Đây là cấu hình cho cơ sở dữ liệu nhúng trong bộ nhớ dùng để học cục bộ. Các giá trị trong khối trên mô tả hợp đồng kết nối; đoạn Java ở phần sau khai báo chúng trực tiếp và không tự đọc một file properties.

### 3.1. Ý nghĩa JDBC URL

Phân tách URL:

```text
jdbc:h2:                       -> JDBC driver H2
mem:                           -> Dữ liệu nằm trong bộ nhớ
mybatis_minimal                 -> Tên cơ sở dữ liệu trong bộ nhớ
DB_CLOSE_DELAY=-1               -> Giữ database sau khi kết nối cuối đóng,
                                  trong phạm vi vòng đời tiến trình phù hợp
```

Nếu không giữ database sống sau khi đóng kết nối khởi tạo, ứng dụng có thể tạo bảng xong, đóng kết nối, rồi mở một cơ sở dữ liệu rỗng ở lần truy cập sau. Tham số `DB_CLOSE_DELAY=-1` giúp tránh tình huống đó trong ví dụ.

Nó không biến dữ liệu thành dữ liệu bền vững. Khi tiến trình Java kết thúc, không nên kỳ vọng cơ sở dữ liệu trong bộ nhớ còn giữ dữ liệu cho lần chạy tiếp theo.

### 3.2. Cùng tên chưa đủ nếu khác tiến trình

Hai kết nối cùng dùng URL trên trong cùng môi trường JVM có thể làm việc với cùng cơ sở dữ liệu có tên đó. Một công cụ SQL chạy ở tiến trình khác và cũng mở URL `jdbc:h2:mem:mybatis_minimal` không mặc nhiên kết nối vào bộ nhớ của ứng dụng đang chạy.

Vì vậy, không nên thấy công cụ SQL bên ngoài báo “không có bảng” rồi kết luận ứng dụng chưa khởi tạo. Trước tiên phải xác nhận hai phía thực sự đang nhìn cùng một database.

### 3.3. Một DataSource cho toàn bộ đường đi

Trong ví dụ Java, cả bước chạy script và `SqlSessionFactory` đều nhận cùng một đối tượng `DataSource`. Cách này làm rõ rằng schema và truy vấn cùng hướng đến một đích.

Ở dự án lớn, có thể có nhiều DataSource. Khi đó, mỗi script khởi tạo và mỗi Mapper cần được liên kết với đúng nguồn dữ liệu; bảng tồn tại ở database A không giúp một Mapper đang truy vấn database B.

## 4. Thiết kế bảng tối thiểu

Bảng `app_user` có năm cột:

| Cột | Kiểu trong ví dụ | Ràng buộc | Mục đích |
| --- | --- | --- | --- |
| `id` | `BIGINT` | Khóa chính | Định danh do dữ liệu mẫu cung cấp |
| `display_name` | `VARCHAR(100)` | Không NULL | Hiển thị tên người dùng |
| `email` | `VARCHAR(254)` | Không NULL, duy nhất | Minh họa ràng buộc dữ liệu |
| `status` | `VARCHAR(16)` | Không NULL, tập giá trị giới hạn | Phân biệt người dùng hoạt động và bị khóa |
| `created_at` | `TIMESTAMP` | Không NULL | Thời điểm mẫu xác định trước |

Các quyết định có chủ đích:

- Dùng tên `app_user` để tránh một số tên ngắn dễ trùng từ khóa của hệ quản trị.
- Dùng khóa được cung cấp sẵn để chưa phải cấu hình sinh khóa tự động.
- Dùng chuỗi cho `status`, chưa cần enum hoặc TypeHandler tùy chỉnh.
- Chỉ có một bảng để chưa trộn bài toán khởi tạo với JOIN và quan hệ.
- Dùng tên không có dấu ngoặc kép và thống nhất cách viết trong toàn bộ SQL.

Cột `created_at` trong ví dụ biểu diễn thời gian không kèm múi giờ. Đây là lựa chọn minh họa, không phải quy ước mặc định cho mọi ứng dụng. Nếu dữ liệu thực tế đại diện cho một thời điểm toàn cầu, cần thiết kế lại hợp đồng thời gian, kiểu cột và ánh xạ Java cho phù hợp.

### 4.1. Script tạo bảng

Nội dung dự kiến của tài nguyên `db/schema.sql`:

```sql
CREATE TABLE app_user (
    id BIGINT NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    email VARCHAR(254) NOT NULL,
    status VARCHAR(16) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT pk_app_user PRIMARY KEY (id),
    CONSTRAINT uq_app_user_email UNIQUE (email),
    CONSTRAINT ck_app_user_status
        CHECK (status IN ('ACTIVE', 'LOCKED'))
);
```

Khóa chính và các ràng buộc bảo vệ cấu trúc dữ liệu ngay tại cơ sở dữ liệu. Không nên chỉ dựa vào lớp Java để bảo đảm ID duy nhất hoặc trạng thái hợp lệ, vì dữ liệu có thể được ghi qua những đường khác.

Ví dụ chưa tạo thêm chỉ mục cho `status`. Với ba dòng dữ liệu, một chỉ mục như vậy chưa giúp đánh giá điều gì có ý nghĩa. Khi dữ liệu và truy vấn thực tế xuất hiện, việc chọn chỉ mục phải dựa trên điều kiện truy vấn, phân bố dữ liệu và execution plan.

### 4.2. Không dùng IF NOT EXISTS để che cấu trúc cũ

Script này dành cho một database rỗng ở lần khởi tạo. Chạy lại trong cùng database đã có bảng sẽ báo lỗi, giúp phát hiện việc khởi tạo sai vòng đời.

Thêm `IF NOT EXISTS` có thể tránh lỗi “bảng đã tồn tại”, nhưng không chứng minh bảng cũ có đúng các cột và ràng buộc mới. Vì vậy, tính lặp lại của khởi tạo phải được thiết kế rõ ràng, không chỉ được đo bằng việc script không báo lỗi.

## 5. Chuẩn bị dữ liệu mẫu xác định trước

Nội dung dự kiến của `db/data.sql`:

```sql
INSERT INTO app_user (id, display_name, email, status, created_at)
VALUES (1, 'An Nguyễn', 'an@example.com', 'ACTIVE',
        TIMESTAMP '2026-01-10 09:00:00');

INSERT INTO app_user (id, display_name, email, status, created_at)
VALUES (2, 'Bình Trần', 'binh@example.com', 'LOCKED',
        TIMESTAMP '2026-01-11 10:30:00');

INSERT INTO app_user (id, display_name, email, status, created_at)
VALUES (3, 'Chi Lê', 'chi@example.com', 'ACTIVE',
        TIMESTAMP '2026-01-12 14:15:00');
```

Tập dữ liệu có hai trạng thái để kiểm tra điều kiện lọc thực sự có tác dụng. Nếu cả ba dòng đều `ACTIVE`, một truy vấn quên WHERE vẫn có thể trả kết quả trông hợp lý.

ID, email và thời gian được cố định để kết quả có thể tái hiện. Các tài nguyên SQL cần được lưu và đọc dưới dạng UTF-8 nhằm giữ đúng tên tiếng Việt.

Không nên gọi thời gian hiện tại hoặc sinh ngẫu nhiên ID cho ví dụ này khi mục tiêu là đối chiếu kết quả đơn giản. Dữ liệu biến đổi theo từng lần chạy làm tăng công sức xác định lỗi không liên quan đến MyBatis.

### 5.1. Kết quả mong đợi

| Phép kiểm tra | Kết quả |
| --- | --- |
| Đếm tất cả dòng | 3 |
| Đếm dòng `ACTIVE` | 2 |
| Đếm dòng `LOCKED` | 1 |
| Tìm ID 1 | An Nguyễn |
| Tìm ID 99 | Không có dòng |
| Danh sách ACTIVE sắp theo ID | ID 1, rồi ID 3 |

SQL không có `ORDER BY` không bảo đảm thứ tự kết quả. Vì vậy, khi ví dụ kỳ vọng danh sách có thứ tự, câu lệnh kiểm tra cũng phải khai báo thứ tự.

## 6. Tổ chức tài nguyên và thứ tự khởi tạo

Cấu trúc minh họa trong một dự án Java thông thường:

```text
src/main/java/example/setup/MinimalDatabaseDemo.java
src/main/resources/db/schema.sql
src/main/resources/db/data.sql
```

Đây là các đường dẫn minh họa cho dự án áp dụng bài học. Hai script phải được đưa vào classpath khi ứng dụng chạy, không chỉ tồn tại trong cây nguồn của IDE.

Thứ tự cần giữ:

```text
1. JDBC driver có trên runtime classpath
2. Tạo DataSource đúng URL và thông tin truy cập
3. Mở kết nối tới database đích
4. Chạy schema.sql
5. Chạy data.sql
6. Kiểm tra dữ liệu bằng JDBC
7. Tạo SqlSessionFactory và gọi Mapper
```

MyBatis không tự tạo bảng chỉ vì bạn khai báo một Mapper. Một tên tài nguyên như `schema.sql` cũng không khiến MyBatis thuần tự chạy script đó. Ví dụ dùng một bước khởi tạo tường minh.

Nếu ứng dụng dùng Spring Boot, framework có thể cung cấp cơ chế khởi tạo SQL theo cấu hình và điều kiện tương ứng. Không nên vừa để framework tự khởi tạo vừa tự chạy cùng script mà chưa thiết kế trách nhiệm rõ ràng.

## 7. Kiểm tra kết nối trước khi kiểm tra Mapper

Khi đã có DataSource, một phép kiểm tra JDBC có thể xác định riêng phần kết nối:

```java
try (Connection connection = dataSource.getConnection();
     Statement statement = connection.createStatement();
     ResultSet resultSet = statement.executeQuery("SELECT 1")) {
    if (!resultSet.next() || resultSet.getInt(1) != 1) {
        throw new IllegalStateException("Không xác nhận được kết nối");
    }
}
```

`SELECT 1` phù hợp với môi trường H2 của ví dụ. Nó xác nhận có thể thực thi một câu SQL đơn giản, nhưng chưa chứng minh bảng và dữ liệu mẫu đã tồn tại.

Sau khi chạy schema và dữ liệu mẫu, kiểm tra thêm:

```sql
SELECT COUNT(*) FROM app_user;

SELECT id, display_name, email, status
FROM app_user
ORDER BY id;

SELECT id, display_name
FROM app_user
WHERE status = 'ACTIVE'
ORDER BY id;
```

Nếu ba câu này chưa cho kết quả mong đợi, nên sửa khởi tạo hoặc kết nối trước khi điều tra Mapper, resultMap và TypeHandler.

## 8. Ví dụ Java nối toàn bộ quy trình

Ví dụ sau dùng `UnpooledDataSource` để giảm cấu hình và thể hiện rõ đường đi. Đây không phải hướng dẫn chọn pool kết nối cho môi trường vận hành.

Mapper dùng annotation nhằm giữ ví dụ tự chứa. SQL vẫn do lập trình viên viết; `@Results` ánh xạ tường minh cột `display_name` sang thuộc tính `displayName`.

```java
package example.setup;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;

import javax.sql.DataSource;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.datasource.unpooled.UnpooledDataSource;
import org.apache.ibatis.jdbc.ScriptRunner;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class MinimalDatabaseDemo {

    public static void main(String[] args) throws Exception {
        DataSource dataSource = new UnpooledDataSource(
            "org.h2.Driver",
            "jdbc:h2:mem:mybatis_minimal;DB_CLOSE_DELAY=-1",
            "sa",
            ""
        );

        try (Connection connection = dataSource.getConnection()) {
            runScript(connection, "/db/schema.sql");
            runScript(connection, "/db/data.sql");
            verifyRowCount(connection);
        }

        Environment environment = new Environment(
            "minimal",
            new JdbcTransactionFactory(),
            dataSource
        );

        Configuration configuration = new Configuration(environment);
        configuration.addMapper(UserMapper.class);

        SqlSessionFactory factory = new SqlSessionFactoryBuilder()
            .build(configuration);

        try (SqlSession session = factory.openSession()) {
            UserMapper mapper = session.getMapper(UserMapper.class);
            List<UserRow> activeUsers = mapper.findByStatus("ACTIVE");

            if (activeUsers.size() != 2
                    || !Long.valueOf(1L).equals(activeUsers.get(0).getId())
                    || !Long.valueOf(3L).equals(activeUsers.get(1).getId())) {
                throw new IllegalStateException("Kết quả Mapper không đúng");
            }

            for (UserRow user : activeUsers) {
                System.out.println(
                    user.getId() + " | " + user.getDisplayName()
                );
            }
        }
    }

    private static void runScript(
            Connection connection,
            String resource) throws Exception {
        InputStream input = Objects.requireNonNull(
            MinimalDatabaseDemo.class.getResourceAsStream(resource),
            "Không tìm thấy tài nguyên: " + resource
        );

        try (Reader reader = new InputStreamReader(
                input, StandardCharsets.UTF_8)) {
            ScriptRunner runner = new ScriptRunner(connection);
            runner.setStopOnError(true);
            runner.setAutoCommit(true);
            runner.setLogWriter(null);
            runner.runScript(reader);
        }
    }

    private static void verifyRowCount(
            Connection connection) throws Exception {
        try (Statement statement = connection.createStatement();
             ResultSet resultSet = statement.executeQuery(
                 "SELECT COUNT(*) FROM app_user")) {
            if (!resultSet.next() || resultSet.getLong(1) != 3L) {
                throw new IllegalStateException("Dữ liệu mẫu chưa đúng");
            }
        }
    }

    public interface UserMapper {
        @Select("SELECT id, display_name FROM app_user "
              + "WHERE status = #{status} ORDER BY id")
        @Results({
            @Result(column = "id", property = "id", id = true),
            @Result(column = "display_name", property = "displayName")
        })
        List<UserRow> findByStatus(@Param("status") String status);
    }

    public static class UserRow {
        private Long id;
        private String displayName;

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
}
```

Kết quả kỳ vọng ở phần in ra:

```text
1 | An Nguyễn
3 | Chi Lê
```

Các phép kiểm tra trong mã có mục đích xác nhận dữ liệu mẫu và đường truy cập, không phải một bộ kiểm thử đầy đủ cho ứng dụng. Ví dụ cần được đặt trong dự án có các phụ thuộc và tài nguyên đã nêu trước khi thực thi.

### 8.1. Vì sao dùng ScriptRunner?

`ScriptRunner` là tiện ích của MyBatis có thể đọc một Reader chứa các câu lệnh SQL. Nhờ đó, việc khởi tạo không phải tự tách chuỗi bằng dấu chấm phẩy.

Tự viết `sql.split(";")` có thể sai khi dấu chấm phẩy nằm trong chuỗi, comment hoặc cú pháp phức tạp. Với các script và nhu cầu migration lớn hơn, nên dùng công cụ chuyên dụng thay vì mở rộng một bộ tách SQL thủ công.

Hai script trong bài chỉ chứa các câu lệnh đơn giản kết thúc bằng dấu chấm phẩy và không có thủ tục lưu trữ hay delimiter đặc biệt.

### 8.2. Ý nghĩa của auto-commit trong ví dụ

Bước khởi tạo đặt auto-commit để dễ quan sát hành vi từng câu lệnh. Không nên hiểu rằng toàn bộ tạo bảng và nạp dữ liệu là một giao dịch nguyên tử.

Nếu câu INSERT thứ ba thất bại, các câu trước đó có thể đã thành công. DDL cũng có quy tắc giao dịch phụ thuộc hệ quản trị. Đối với database học tập có thể tái tạo, cách xử lý đơn giản là xác định lỗi rồi chạy lại với một database mới rỗng.

Ở bước truy vấn, SqlSession chỉ thực hiện SELECT. Khi chuyển sang INSERT hoặc UPDATE bằng Mapper, cần thiết kế commit/rollback hoặc tích hợp giao dịch Spring; không sao chép giả định của bước khởi tạo sang toàn bộ nghiệp vụ.

### 8.3. Vì sao không SELECT tất cả các cột?

Mapper trong ví dụ chỉ cần ID và tên, nên câu SQL chỉ lấy hai cột đó. Một bảng có thể có nhiều cột hơn mô hình kết quả của một truy vấn.

Các phần ánh xạ thời gian và TypeHandler tùy chỉnh có thể được học sau mà không làm phức tạp phép xác nhận đầu tiên. Việc chọn rõ cột cũng giúp quan sát mối quan hệ giữa SELECT và đối tượng Java.

## 9. Vòng đời dữ liệu và khả năng chạy lại

### 9.1. Chạy trong tiến trình Java mới

Một lần chạy trong JVM mới bắt đầu với database trong bộ nhớ mới. Schema và dữ liệu mẫu được tạo lại theo đúng thứ tự.

Đây là cách tái hiện đơn giản của ví dụ. Nó không cần một script xóa bảng trong tài liệu nhập môn.

### 9.2. Chạy nhiều lần trong cùng JVM

Nếu môi trường giữ nguyên JVM và cùng tên database, `DB_CLOSE_DELAY=-1` có thể giữ schema cũ sau khi mọi kết nối đã đóng. Lần khởi tạo tiếp theo có thể báo bảng đã tồn tại hoặc trùng khóa.

Các phương án có chủ đích gồm:

- Tạo một tên database riêng cho từng lần kiểm thử và dùng URL đó xuyên suốt lần chạy.
- Quản lý database ở cấp bộ kiểm thử và chỉ khởi tạo một lần theo vòng đời đã chọn.
- Thiết kế cơ chế dọn và nạp lại dữ liệu trong một môi trường thử nghiệm riêng.

Nếu chọn tên riêng cho từng lần chạy, chỉ thay ở nguồn cấu hình chung. Không tạo ngẫu nhiên một URL khi nạp schema và một URL khác khi truy vấn, vì như vậy sẽ có hai database khác nhau.

### 9.3. Chuyển sang cơ sở dữ liệu lưu trên đĩa hoặc máy chủ

Dữ liệu bền vững tồn tại qua nhiều lần chạy, nên script tạo bảng đơn giản không thể được xem là cơ chế nâng cấp schema.

Khi cần lưu dữ liệu lâu dài, phải xác định:

- Ai tạo database và tài khoản truy cập.
- Schema được quản lý và nâng cấp theo phiên bản ra sao.
- Dữ liệu mẫu có được phép nạp ở môi trường đó không.
- Quyền khởi tạo DDL có tách khỏi quyền chạy ứng dụng không.

Công cụ migration như Flyway hoặc Liquibase có thể hỗ trợ quản lý thay đổi theo phiên bản. Chúng có vai trò khác với MyBatis: migration quản lý cấu trúc và lịch sử thay đổi; Mapper thực hiện các thao tác truy cập dữ liệu của ứng dụng.

## 10. Đưa vào Spring Boot mà không trùng trách nhiệm

Khi sử dụng Spring Boot, MyBatis vẫn cần một DataSource trỏ tới schema sẵn sàng. Cách tạo bean và khởi tạo dữ liệu có thể khác ví dụ Java thuần.

Nên xác định rõ một đường khởi tạo chính:

| Cách tổ chức | Ai chịu trách nhiệm tạo/nâng cấp schema? |
| --- | --- |
| Ví dụ Java thuần của bài | Mã khởi tạo gọi ScriptRunner |
| Cơ chế khởi tạo SQL của Spring Boot | Framework theo cấu hình ứng dụng |
| Migration theo phiên bản | Công cụ migration được cấu hình |
| Schema do bên vận hành cung cấp | Quy trình triển khai và quản trị database |

Không đưa nguyên bước chạy script vào mỗi lời gọi Mapper hoặc mỗi yêu cầu HTTP. Schema là điều kiện nền của truy cập dữ liệu, không phải công việc lặp lại của truy vấn nghiệp vụ.

Ngoài ra, không tự tạo một SqlSessionFactory Java thuần song song với cấu hình Spring Boot chỉ để sửa lỗi “không thấy bảng” mà chưa kiểm tra DataSource. Cách đó có thể làm ứng dụng tồn tại nhiều cấu hình truy cập dữ liệu và khiến lỗi khó theo dõi hơn.

## 11. Chẩn đoán theo lớp lỗi

| Biểu hiện | Khả năng cần kiểm tra | Hướng điều tra |
| --- | --- | --- |
| Không tìm thấy `org.h2.Driver` | Driver chưa có trên runtime classpath | Kiểm tra phụ thuộc và cách chạy ứng dụng |
| Không tạo được kết nối | URL hoặc thông tin truy cập sai | Kiểm tra hợp đồng JDBC trước Mapper |
| Không tìm thấy `db/schema.sql` | Tài nguyên chưa đóng gói hoặc sai đường dẫn | Kiểm tra classpath và cách đọc resource |
| Bảng không tồn tại | Script chưa chạy hoặc khác database/schema | Đối chiếu URL, tiến trình và thứ tự khởi tạo |
| Bảng đã tồn tại | Khởi tạo lặp trong database cũ | Xác định vòng đời database và chủ sở hữu bước khởi tạo |
| Trùng khóa chính hoặc email | Nạp lại dữ liệu mẫu vào bảng đã có dòng | Kiểm tra chiến lược chạy lại, không bỏ ràng buộc để tránh lỗi |
| Dữ liệu tiếng Việt sai | Mã hóa file hoặc môi trường hiển thị | Xác nhận UTF-8 khi lưu/đọc và phân biệt với lỗi hiển thị console |
| JDBC đúng nhưng Mapper sai | Lỗi đăng ký Mapper, statement hoặc mapping | Điều tra cấu hình MyBatis sau khi nền dữ liệu đã PASS |
| Kết quả trả đủ ba dòng thay vì hai | Điều kiện lọc không đúng | Kiểm tra SQL và tên tham số |
| Đúng hai dòng nhưng thứ tự không ổn định | Thiếu ORDER BY | Khai báo thứ tự trong SQL |

Một cách phân chia hữu ích:

```text
Không kết nối được
    -> JDBC driver, URL, tài khoản

Kết nối được nhưng không thấy bảng
    -> Database, schema, vòng đời, khởi tạo

Thấy bảng nhưng dữ liệu sai
    -> Script dữ liệu mẫu, nạp lặp, giao dịch

JDBC trả đúng nhưng Java nhận sai
    -> Statement, tham số, ánh xạ kết quả, TypeHandler
```

Cách đi từ ngoài vào trong này giúp tránh chỉnh Mapper để xử lý một lỗi thực chất nằm ở database.

## 12. Những điều ví dụ tối thiểu chưa chứng minh

Chạy được ví dụ xác nhận một đường kết nối và ánh xạ cơ bản. Nó chưa chứng minh:

- Câu SQL tương thích với hệ quản trị triển khai thực tế.
- Truy vấn có hiệu năng tốt trên hàng triệu dòng.
- Giao dịch nhiều thao tác có rollback đúng.
- Cache có chính sách nhất quán phù hợp.
- Batch có kích thước lô và cách xử lý lỗi đúng.
- Các kiểu thời gian, enum hoặc dữ liệu đặc thù được chuyển đổi như nghiệp vụ yêu cầu.

Những nội dung đó cần được bổ sung bằng các bài học và kiểm thử phù hợp. Nền dữ liệu nhỏ, rõ ràng giúp việc bổ sung từng cơ chế dễ quan sát hơn vì bạn biết trạng thái ban đầu và kết quả mong đợi.

## 13. Bài tập tự kiểm tra

1. Vì sao dùng cùng URL H2 trong một công cụ SQL chạy riêng chưa bảo đảm nhìn thấy bảng của ứng dụng?
2. Nếu tạo bảng xong, đóng kết nối, rồi SELECT báo không thấy bảng, cần kiểm tra những gì trước?
3. Vì sao dữ liệu mẫu cần có cả `ACTIVE` và `LOCKED`?
4. Vì sao `CREATE TABLE IF NOT EXISTS` chưa đủ chứng minh schema hiện tại đúng?
5. Tại sao `@Results` ánh xạ `display_name` sang `displayName` giúp ví dụ dễ kiểm chứng?
6. Nếu chạy lại báo email trùng, có nên bỏ ràng buộc UNIQUE để ví dụ chạy qua không?
7. Khi chuyển từ H2 sang hệ quản trị triển khai, phần nào cần được kiểm chứng lại?

**Gợi ý trả lời:**

1. Cơ sở dữ liệu trong bộ nhớ gắn với môi trường tiến trình; URL cùng tên trong một JVM khác có thể tạo một database khác.
2. Kiểm tra URL có thống nhất không, vòng đời database sau khi đóng kết nối, schema đang dùng và script đã được chạy đúng đích chưa.
3. Để phát hiện câu SQL thiếu hoặc sai điều kiện lọc; kết quả kỳ vọng phải phân biệt được các trường hợp.
4. Nó có thể giữ nguyên bảng cũ thiếu cột hoặc ràng buộc mà không sửa cấu trúc.
5. Nó làm rõ cách chuyển tên cột thành tên thuộc tính, tránh phụ thuộc vào một tùy chọn ánh xạ tên ngầm chưa được giới thiệu.
6. Không. Cần sửa quy trình nạp lại hoặc vòng đời database; ràng buộc là một phần hợp đồng dữ liệu.
7. Kiểm chứng driver, URL, tài khoản, schema, cú pháp DDL/DML, kiểu dữ liệu, thời gian, ràng buộc và hành vi giao dịch trên hệ mục tiêu.

Hoàn thành bước thiết lập nghĩa là bạn có thể chỉ ra **dữ liệu nằm ở đâu, cấu trúc nào đang tồn tại, dữ liệu mẫu nào đã được nạp và câu SELECT nào xác nhận điều đó**. Từ nền tảng này, việc học Mapper, SqlSession, resultMap và các cơ chế truy cập dữ liệu nâng cao sẽ có một điểm xuất phát ổn định.