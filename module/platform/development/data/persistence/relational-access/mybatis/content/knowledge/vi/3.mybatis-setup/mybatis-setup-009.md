# Mở và đóng phiên bằng try-with-resources

## 1. Mục tiêu của bài học

Trong chương **Thiết lập** của module **MYBATIS**, quản lý đúng vòng đời `SqlSession` là điều kiện nền để các câu SQL chạy ổn định. Một Mapper có SQL và ánh xạ đúng vẫn có thể gây lỗi nếu phiên bị dùng sau khi đóng, kết nối bị giữ quá lâu hoặc thay đổi chưa được commit.

MyBatis cho phép chủ động viết SQL và ánh xạ tham số, kết quả về đối tượng Java. `SqlSession` là ngữ cảnh thực hiện những thao tác đó; nó liên quan đến Executor, cache cục bộ và tài nguyên JDBC. Bài học này hướng dẫn mở phiên đúng phạm vi, đóng bằng try-with-resources và tách việc giải phóng tài nguyên khỏi quyết định giao dịch.

Sau bài học, bạn có thể:

- Phân biệt vòng đời của `SqlSessionFactory`, `SqlSession` và Mapper proxy.
- Viết một thao tác đọc và một thao tác ghi có quản lý tài nguyên rõ ràng.
- Giải thích khi nào cần commit, khi nào cần rollback.
- Dự đoán hành vi khi thân khối try hoặc `close()` phát sinh ngoại lệ.
- Tránh trả về tài nguyên đọc luồng hoặc Mapper gắn với một phiên đã đóng.
- Phân biệt MyBatis thuần với phiên do MyBatis-Spring quản lý.

## 2. Những đối tượng có vòng đời khác nhau

| Đối tượng | Vòng đời thường dùng trong MyBatis thuần | Trách nhiệm chính |
| --- | --- | --- |
| `SqlSessionFactoryBuilder` | Dùng trong bước xây dựng factory | Đọc cấu hình và tạo factory |
| `SqlSessionFactory` | Tái sử dụng trong ứng dụng | Tạo các SqlSession |
| `SqlSession` | Ngắn, theo một đơn vị công việc | Thực thi câu lệnh và phối hợp tài nguyên/giao dịch |
| Mapper proxy lấy từ session | Gắn với session đã tạo ra nó | Chuyển lời gọi interface sang statement |
| `Cursor` | Nằm trong thời gian session còn hoạt động | Đọc dần kết quả và quản lý tài nguyên đọc liên quan |

Một `SqlSessionFactory` có thể được chia sẻ để tạo phiên cho nhiều yêu cầu. `DefaultSqlSession` thông thường không được dùng như một đối tượng dùng chung giữa các luồng.

Bạn không nên tạo lại toàn bộ factory cho từng câu SELECT. Ngược lại, cũng không nên giữ một session thuần trong biến static để mọi yêu cầu cùng dùng.

Luồng phù hợp thường là:

```text
Khởi động ứng dụng
    -> Tạo SqlSessionFactory một lần

Mỗi đơn vị công việc
    -> Mở SqlSession
    -> Lấy Mapper và thực hiện thao tác
    -> Commit hoặc rollback nếu cần
    -> Đóng SqlSession
```

## 3. Vì sao dùng try-with-resources?

`SqlSession` triển khai hợp đồng có thể đóng tài nguyên và có thể dùng trong try-with-resources:

```java
try (SqlSession session = factory.openSession()) {
    // Sử dụng session trong phạm vi này.
}
```

Java sẽ gọi `close()` khi rời khối try, kể cả khi:

- Thân khối chạy đến cuối bình thường.
- Có câu lệnh `return`.
- Có ngoại lệ được ném ra.
- Có lệnh điều khiển luồng rời khỏi khối theo cách Java hỗ trợ.

Cơ chế này giúp việc đóng tài nguyên xuất hiện ngay tại nơi mở, thay vì phụ thuộc vào việc lập trình viên nhớ viết một nhánh `finally` cho mọi đường đi.

Không nên hiểu “tự động đóng” là bảo đảm tuyệt đối trước mọi tình huống dừng tiến trình. Nếu JVM bị kết thúc cưỡng bức hoặc tiến trình gặp sự cố nghiêm trọng, luồng Java có thể không còn cơ hội chạy phần đóng tài nguyên.

### 3.1. So với đóng thủ công

Cách dưới đây có thể bỏ qua `close()` nếu câu truy vấn ném ngoại lệ:

```java
SqlSession session = factory.openSession();
UserMapper mapper = session.getMapper(UserMapper.class);
String name = mapper.findNameById(1L);
session.close();
```

try-with-resources xử lý phần cấu trúc này rõ ràng hơn:

```java
try (SqlSession session = factory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    String name = mapper.findNameById(1L);
}
```

Lợi ích ở đây là quản lý tài nguyên. Quyết định commit hoặc rollback vẫn phải được thể hiện riêng theo yêu cầu thao tác.

## 4. Tạo factory và đóng tài nguyên cấu hình

Tài nguyên dùng để đọc cấu hình cũng cần được đóng, nhưng vòng đời của nó khác vòng đời factory:

```java
import java.io.IOException;
import java.io.Reader;

import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MyBatisBootstrap {
    private MyBatisBootstrap() {
    }

    public static SqlSessionFactory buildFactory() throws IOException {
        try (Reader reader = Resources.getResourceAsReader(
                "mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder().build(reader);
        }
    }
}
```

Ví dụ giả định `mybatis-config.xml` đã có trên classpath, chứa nguồn dữ liệu hợp lệ và đăng ký các Mapper cần dùng.

Khi phương thức trả về, Reader được đóng. Factory đã xây dựng tiếp tục được ứng dụng sử dụng; không cần giữ Reader mở chỉ để factory còn hoạt động.

`SqlSessionFactory` không phải đối tượng được đặt vào try-with-resources như SqlSession trong ví dụ này. Nếu ứng dụng sở hữu một connection pool, vòng đời của pool phải được quản lý theo API hoặc framework tạo ra pool đó.

## 5. Ví dụ đọc dữ liệu và trả về giá trị đã vật chất hóa

### 5.1. Mapper tối thiểu

Giả sử có bảng `app_user` gồm `id` là khóa chính và `display_name` là tên hiển thị:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface UserMapper {
    @Select("SELECT display_name FROM app_user WHERE id = #{id}")
    String findNameById(@Param("id") Long id);

    @Update("UPDATE app_user SET display_name = #{name} WHERE id = #{id}")
    int updateName(@Param("id") Long id, @Param("name") String name);
}
```

Mapper này phải được đăng ký trong factory. Annotation chỉ là cách giữ ví dụ ngắn; việc đóng session không thay đổi khi chuyển SQL sang XML, resultMap hoặc SQL động.

### 5.2. Đọc trong phạm vi phiên

```java
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import example.persistence.UserMapper;

public final class UserQueries {
    private final SqlSessionFactory factory;

    public UserQueries(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public String findName(Long id) {
        try (SqlSession session = factory.openSession()) {
            UserMapper mapper = session.getMapper(UserMapper.class);
            return mapper.findNameById(id);
        }
    }
}
```

Trình tự khi tìm thấy tên:

```text
Mở session
    -> Lấy Mapper
    -> SELECT và ánh xạ thành String
    -> Tính giá trị cần return
    -> Đóng session
    -> Trả String cho bên gọi nếu không có lỗi đóng
```

`String` là giá trị đã được đọc hoàn chỉnh. Nó không cần một ResultSet còn mở để có thể sử dụng sau khi session đóng.

Nếu không có dòng dữ liệu, phương thức SELECT một kết quả có thể trả `null`. Nếu muốn phân biệt trường hợp đó bằng một hợp đồng khác, hãy xử lý ở API của ứng dụng; không kéo dài session chỉ để kiểm tra một giá trị null.

### 5.3. Có cần commit cho SELECT không?

Đối với ví dụ SELECT đơn giản, không có thao tác ghi, không cần gọi commit chỉ để nhận được chuỗi kết quả. Tuy nhiên, một giao dịch đọc vẫn có thể liên quan đến snapshot, khóa hoặc tài nguyên tùy câu SQL và hệ quản trị.

Vì vậy, vẫn phải đóng session sớm. Không nên suy ra rằng “chỉ đọc” thì có thể giữ phiên và kết nối vô thời hạn.

## 6. Ghi dữ liệu: close không thay thế commit

`factory.openSession()` thông thường mở session với auto-commit bị tắt. Nếu muốn các thay đổi của một đơn vị công việc được lưu bền vững, cần gọi `commit()` khi toàn bộ công việc thành công.

Ví dụ đổi tên người dùng:

```java
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import example.persistence.UserMapper;

public final class UserCommands {
    private final SqlSessionFactory factory;

    public UserCommands(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void renameUser(Long id, String newName) {
        if (id == null || newName == null || newName.trim().isEmpty()) {
            throw new IllegalArgumentException("Thiếu ID hoặc tên hợp lệ");
        }

        try (SqlSession session = factory.openSession()) {
            UserMapper mapper = session.getMapper(UserMapper.class);
            int affectedRows = mapper.updateName(id, newName);

            if (affectedRows != 1) {
                throw new IllegalStateException("Không cập nhật đúng một người dùng");
            }

            session.commit();
        }
    }
}
```

Thành công của `updateName` trước hết cho biết lệnh ghi đã được xử lý trong ngữ cảnh hiện tại. Nó chưa có nghĩa giao dịch đã commit.

Nếu phương thức chạy đến `commit()` thành công, thay đổi được xác nhận theo cơ chế giao dịch cấu hình. Sau đó, try-with-resources đóng session.

Nếu có ngoại lệ trước commit, khối try vẫn đóng session. Trong cách dùng MyBatis thuần với JDBC transaction và các thao tác ghi được MyBatis theo dõi, việc đóng một session còn thay đổi chưa commit sẽ đi qua cơ chế rollback phù hợp. Điều đó không biến `close()` thành một quyết định nghiệp vụ “thành công” hay “thất bại”; nó là lớp bảo vệ khi kết thúc tài nguyên.

Không mở rộng kết luận này cho một giao dịch do hệ thống khác quản lý, các lệnh JDBC trực tiếp ngoài theo dõi của session hoặc những thao tác mà cơ sở dữ liệu tự commit như một số DDL.

### 6.1. Mẫu sai dễ bỏ sót

```java
try (SqlSession session = factory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    mapper.updateName(1L, "Tên mới");
    // Thiếu commit.
}
```

Khối try đóng đúng tài nguyên nhưng thao tác ghi chưa được xác nhận theo mục đích ứng dụng. “Đã dùng try-with-resources” không đồng nghĩa với “đã lưu dữ liệu thành công”.

### 6.2. Auto-commit làm thay đổi ý nghĩa giao dịch

```java
try (SqlSession session = factory.openSession(true)) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    mapper.updateName(1L, "Tên mới");
}
```

Đối số `true` yêu cầu auto-commit. Trong chế độ JDBC tương ứng, các thao tác được commit tự động thay vì chờ một commit cuối đơn vị công việc.

Nếu cần hai câu UPDATE phải thành công hoặc thất bại cùng nhau, auto-commit thường không thể hiện đúng ranh giới đó. Một câu đã được commit không được hoàn tác chỉ vì câu tiếp theo ném ngoại lệ hoặc session sau đó bị đóng.

## 7. Rollback tường minh khi cần xử lý lỗi trong phiên

Nếu muốn ghi rõ ý định rollback, có thể đặt một khối try/catch bên trong phạm vi tài nguyên. Session vẫn phải còn mở khi gọi rollback.

```java
public void renameUserWithExplicitRollback(Long id, String newName) {
    try (SqlSession session = factory.openSession()) {
        try {
            UserMapper mapper = session.getMapper(UserMapper.class);
            int affectedRows = mapper.updateName(id, newName);

            if (affectedRows != 1) {
                throw new IllegalStateException("Số dòng cập nhật không đúng");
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
}
```

Phương thức minh họa này đặt trong một lớp đã có trường `factory` như ví dụ trước. Nó tập trung vào đường lỗi của các thao tác MyBatis thường ném ngoại lệ không kiểm tra; ứng dụng phải điều chỉnh hợp đồng ngoại lệ theo công việc thực tế.

Có ba điểm cần giữ:

1. Rollback xảy ra trước khi thoát phạm vi session.
2. Ngoại lệ ban đầu tiếp tục được ném ra để bên gọi biết công việc thất bại.
3. Nếu rollback cũng lỗi, lỗi đó được gắn vào ngoại lệ ban đầu thay vì làm mất nguyên nhân chính.

Không cần thêm catch chỉ để ghi log rồi bỏ qua lỗi. Nếu nuốt ngoại lệ, bên gọi có thể hiểu nhầm thao tác đã thành công.

### 7.1. Không rollback sau khi tài nguyên đã đóng

Cấu trúc không phù hợp:

```java
SqlSession session = factory.openSession();
try (SqlSession ignored = session) {
    // Thực hiện công việc.
} catch (RuntimeException failure) {
    session.rollback(); // Session đã đi qua bước close trước catch này.
    throw failure;
}
```

Khối catch bên ngoài tài nguyên chạy sau quá trình đóng. Nếu cần thao tác trên session trong nhánh lỗi, hãy đặt nhánh xử lý đó bên trong khối try-with-resources như mẫu trước.

### 7.2. Commit thất bại không luôn có nghĩa chưa có thay đổi

Nếu kết nối mất đúng thời điểm commit, ứng dụng có thể không xác định ngay cơ sở dữ liệu đã commit hay chưa. Gọi rollback trong nhánh catch cũng không tự giải quyết mọi trạng thái bất định đó.

Với nghiệp vụ cần thử lại, phải có thiết kế idempotent hoặc cách đối chiếu trạng thái. Không tự động chạy lại toàn bộ thao tác chỉ vì mọi lỗi đều đi ra từ cùng một khối try.

## 8. Ngoại lệ trong thân khối và ngoại lệ khi đóng

try-with-resources có quy tắc bảo toàn ngoại lệ quan trọng:

| Tình huống | Điều bên gọi quan sát |
| --- | --- |
| Thân khối thành công, close thành công | Kết thúc bình thường |
| Thân khối ném lỗi, close thành công | Lỗi từ thân khối |
| Thân khối thành công, close ném lỗi | Lỗi khi đóng |
| Thân khối ném lỗi và close cũng ném lỗi | Lỗi từ thân khối là chính; lỗi đóng được suppressed |

Có thể xem các lỗi suppressed từ ngoại lệ:

```java
for (Throwable suppressed : failure.getSuppressed()) {
    // Đưa vào cơ chế quan sát lỗi phù hợp của ứng dụng.
}
```

Không chỉ đọc một dòng thông báo đầu tiên nếu stack trace cho thấy có suppressed exception. Thông tin đóng hoặc rollback lỗi có thể giải thích vì sao tài nguyên không trở lại trạng thái mong muốn.

Một hệ quả khác: câu `return` trong khối try không bỏ qua `close()`. Nếu giá trị đã được tính nhưng `close()` thất bại, bên gọi có thể nhận ngoại lệ thay vì giá trị trả về.

Nếu commit đã thành công rồi close lỗi, không được suy ra rằng thay đổi đã rollback. Phải phân biệt trạng thái nghiệp vụ trong database với lỗi giải phóng tài nguyên phía ứng dụng.

## 9. Nhiều tài nguyên và thứ tự đóng

Các tài nguyên trong một try-with-resources được đóng theo thứ tự ngược với thứ tự khai báo. Điều này hữu ích khi tài nguyên sau phụ thuộc tài nguyên trước.

Ví dụ một Mapper đọc dần tên người dùng:

```java
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.cursor.Cursor;

public interface UserStreamMapper {
    @Select("SELECT display_name FROM app_user ORDER BY id")
    Cursor<String> scanNames();
}
```

Sau khi đăng ký Mapper này:

```java
try (SqlSession session = factory.openSession();
     Cursor<String> names = session.getMapper(UserStreamMapper.class)
                                   .scanNames()) {
    for (String name : names) {
        System.out.println(name);
    }
}
```

Ví dụ cần import `SqlSession` và có `factory` như các phần trước. Đường gọi `Cursor.close()` có thể yêu cầu bên gọi xử lý hoặc khai báo ngoại lệ kiểm tra theo hợp đồng Java của Cursor.

Thứ tự đóng là:

```text
1. Đóng Cursor
2. Đóng SqlSession
```

Nếu việc tạo Cursor thất bại sau khi session đã mở thành công, tài nguyên session đã khởi tạo vẫn được đóng.

Mẫu sai là trả Cursor ra ngoài trong khi đóng session ngay lập tức:

```java
public Cursor<String> brokenScan() {
    try (SqlSession session = factory.openSession()) {
        return session.getMapper(UserStreamMapper.class).scanNames();
    }
}
```

Bên gọi nhận một Cursor gắn với ngữ cảnh đọc đã bị đóng. Nếu muốn API đọc luồng, phải xác định rõ ai sở hữu và đóng cả ngữ cảnh đọc. Với ví dụ nhập môn, cách dễ kiểm soát là xử lý Cursor hoàn toàn bên trong phạm vi session.

Đối với `List` DTO đã được vật chất hóa, thường có thể dùng sau khi session đóng. Tuy nhiên, không nên mở rộng điều đó cho các thuộc tính lazy loading hoặc tài nguyên đọc trì hoãn mà chưa kiểm tra cấu hình và hành vi cụ thể.

## 10. Phạm vi session và đơn vị công việc

### 10.1. Một đơn vị công việc có thể có nhiều Mapper

Nếu hai thao tác phải thuộc cùng một giao dịch, chúng thường cần cùng ngữ cảnh session trong cách dùng MyBatis thuần:

```java
try (SqlSession session = factory.openSession()) {
    OrderMapper orders = session.getMapper(OrderMapper.class);
    InventoryMapper inventory = session.getMapper(InventoryMapper.class);

    // Thực hiện các thao tác liên quan qua hai Mapper.
    // Kiểm tra điều kiện nghiệp vụ và kết quả cập nhật.

    session.commit();
}
```

`OrderMapper` và `InventoryMapper` ở đây là các interface minh họa đã được cấu hình trong dự án. Đoạn mã nhấn mạnh phạm vi tài nguyên, không định nghĩa đầy đủ nghiệp vụ đặt hàng.

Nếu mỗi lời gọi tự mở một session riêng rồi tự commit, một khối try ở tầng ngoài không tự gộp chúng thành một giao dịch chung.

### 10.2. Giữ session quá lâu có chi phí

Không nên mở session rồi chờ người dùng nhập liệu, gọi API bên ngoài trong thời gian dài hoặc thực hiện một tác vụ không liên quan trước khi đóng.

Tùy đường thực thi, phiên có thể giữ kết nối, giao dịch, khóa, tài nguyên đọc và dữ liệu cache cục bộ. Phạm vi ngắn giúp giảm thời gian chiếm dụng tài nguyên và làm rõ trạng thái dữ liệu mà đơn vị công việc đang sử dụng.

### 10.3. Không chia sẻ session giữa các luồng

Ví dụ không phù hợp:

```java
// Không giữ một SqlSession thuần dùng chung như trạng thái static.
private static SqlSession sharedSession;
```

Với xử lý đồng thời, hãy chia sẻ factory và mở session theo công việc của từng luồng. Việc nhiều tác vụ có session riêng không đồng nghĩa chúng tự động tham gia cùng một giao dịch nguyên tử.

Không truyền Mapper gắn với session hiện tại sang một tác vụ bất đồng bộ rồi để phạm vi try kết thúc trước tác vụ. Lúc tác vụ dùng Mapper, session có thể đã đóng.

## 11. Những tài nguyên mà close tác động

Đóng SqlSession kết thúc ngữ cảnh thực thi của phiên, bao gồm việc phối hợp đóng Executor và tài nguyên giao dịch/kết nối mà cơ chế cấu hình quản lý.

Nếu DataSource dùng pool, thao tác đóng ở phía ứng dụng thường trả kết nối về pool theo hợp đồng của pool. Nó không nhất thiết đóng kết nối vật lý tới máy chủ ngay lúc đó.

Vì vậy:

- Vẫn phải đóng session dù có connection pool.
- Không cần giữ session mở để “tận dụng” một kết nối.
- Không đánh đồng đóng session với tắt toàn bộ DataSource.
- Không đánh đồng đóng phiên với xóa dữ liệu cache ở mọi cấp hoặc mọi ứng dụng.

Cache cục bộ có phạm vi gắn với session và cấu hình tương ứng. Cache cấp hai có vòng đời và chính sách khác. TypeHandler chuyển đổi tham số và kết quả; nó không thay bạn đóng session.

Trong chế độ batch, cũng cần phân biệt `flushStatements()` với commit. Flush đưa lô lệnh đến giai đoạn thực thi phù hợp, còn commit xác nhận giao dịch. Không nên dựa vào việc session sắp đóng để coi các lô ghi chưa được xác nhận là đã thành công.

## 12. Khi tích hợp Spring Boot và MyBatis-Spring

Các ví dụ `openSession()` và `commit()` trong bài dành cho việc ứng dụng trực tiếp quản lý MyBatis thuần.

Với tích hợp MyBatis-Spring, Mapper được inject thường làm việc qua `SqlSessionTemplate`. Thành phần này phối hợp session theo ngữ cảnh giao dịch của Spring. Lớp service thường thể hiện ranh giới giao dịch bằng cơ chế như `@Transactional` với transaction manager phù hợp.

Trong mô hình đó, không bọc một `SqlSessionTemplate` được inject vào try-with-resources rồi tự đóng, và không tự gọi commit/rollback theo mẫu session thuần. Các thao tác quản lý vòng đời thủ công này không thuộc hợp đồng sử dụng thông thường của template.

Cũng không tự mở một session riêng từ factory bên trong service rồi mặc định rằng session ấy tự tham gia đúng giao dịch Spring đang tồn tại. Phải dùng đúng cơ chế tích hợp và cùng các tài nguyên được cấu hình.

| Bối cảnh | Ai mở và đóng session? | Ai quyết định giao dịch? |
| --- | --- | --- |
| MyBatis thuần | Mã ứng dụng, thường bằng try-with-resources | Mã ứng dụng gọi commit/rollback theo cơ chế đã cấu hình |
| Mapper qua MyBatis-Spring | Thành phần tích hợp quản lý theo ngữ cảnh | Cơ chế giao dịch Spring được cấu hình |
| Một API nội bộ nhận session từ bên gọi | Bên sở hữu session theo hợp đồng API | Bên điều phối đơn vị công việc |

Nguyên tắc quan trọng là **bên tạo hoặc được giao quyền sở hữu tài nguyên phải biết rõ trách nhiệm đóng**. Một hàm nhận session để thực hiện một câu lệnh không nên tự đóng session của bên gọi nếu hợp đồng không giao trách nhiệm đó.

## 13. Chẩn đoán những lỗi thường gặp

| Biểu hiện | Khả năng cần xét | Điều cần kiểm tra |
| --- | --- | --- |
| Hết kết nối khi tải tăng | Session không đóng hoặc giữ quá lâu | Đường mở phiên, nhánh lỗi và thời gian giữ tài nguyên |
| UPDATE chạy nhưng dữ liệu không còn ở lần đọc sau | Thiếu commit hoặc rollback ngoài dự kiến | Auto-commit và vị trí commit |
| Một phần công việc vẫn được lưu sau lỗi | Đã dùng auto-commit hoặc nhiều giao dịch riêng | Ranh giới session/giao dịch của từng thao tác |
| Mapper lỗi sau khi phương thức khởi tạo kết thúc | Trả Mapper gắn với session đã đóng | Phạm vi sống của Mapper và session |
| Cursor không đọc tiếp được | Session hoặc Cursor đã đóng | Đọc trong phạm vi tài nguyên còn hoạt động |
| Cập nhật thành công nhưng phương thức vẫn ném lỗi | Lỗi sau commit, có thể từ close | Phân biệt thời điểm commit với bước giải phóng |
| Không thấy nguyên nhân ban đầu khi rollback lỗi | Ngoại lệ rollback đã ghi đè lỗi chính | Bảo toàn ngoại lệ và xem suppressed exceptions |
| Hành vi khó dự đoán khi chạy nhiều luồng | Chia sẻ session thuần | Chuyển sang mở phiên riêng theo đơn vị công việc |

Khi điều tra, nên ghi nhận ranh giới thao tác: session được mở ở đâu, commit đã được gọi chưa, ngoại lệ đầu tiên xuất hiện lúc nào và ai chịu trách nhiệm đóng. Không nên chỉ nhìn một câu SQL riêng lẻ.

## 14. Những tình huống nên kiểm chứng khi áp dụng

Để kiểm chứng quản lý phiên trong dự án thực tế, hãy chọn các hành vi quan trọng:

1. SELECT thành công và trả giá trị sau khi khối try kết thúc.
2. SELECT ném lỗi nhưng kết nối vẫn được giải phóng đúng vòng đời.
3. UPDATE và commit thành công, dữ liệu được quan sát bằng một session mới.
4. Có lỗi trước commit, thay đổi chưa xác nhận không còn trong lần đọc kiểm tra phù hợp.
5. Một đơn vị công việc có hai thao tác ghi, thao tác sau lỗi và toàn bộ yêu cầu nguyên tử được bảo toàn.
6. Cursor được dùng và đóng trước session.
7. Lỗi khi đóng không làm mất ngoại lệ chính của thân khối.

Đọc lại trong chính session đang ghi có thể thấy thay đổi chưa commit. Vì vậy, khi kiểm tra dữ liệu đã được xác nhận hay chưa, cần chọn ngữ cảnh đọc kiểm tra phù hợp với mức cô lập và tránh nhầm kết quả trong cùng giao dịch với dữ liệu đã được commit.

Các tình huống trên là hướng dẫn áp dụng, không phải xác nhận rằng các đoạn mã của bài đã được chạy trong môi trường hiện tại.

## 15. Tự kiểm tra

1. Vì sao nên tái sử dụng `SqlSessionFactory` nhưng mở `SqlSession` theo đơn vị công việc?
2. Câu `return` trong try-with-resources có bỏ qua `close()` không?
3. Vì sao đóng session không thay thế việc commit một thao tác ghi?
4. Nếu thân khối và `close()` cùng ném lỗi, lỗi nào là lỗi chính?
5. Vì sao không nên trả Mapper hoặc Cursor gắn với một session sắp đóng?
6. Một kết nối được trả về pool có phải đã bị đóng vật lý không?
7. Có nên áp dụng mẫu `openSession/commit/close` vào Mapper bean do MyBatis-Spring quản lý không?

**Gợi ý trả lời:**

1. Factory là thành phần tạo phiên có thể tái sử dụng; session mang ngữ cảnh tài nguyên và giao dịch cần phạm vi ngắn, không dùng chung tùy tiện giữa các luồng.
2. Không. Giá trị trả về được tính nhưng Java vẫn thực hiện bước đóng; nếu đóng lỗi, bên gọi có thể nhận ngoại lệ.
3. Commit xác nhận thay đổi theo giao dịch; close kết thúc tài nguyên và có thể dẫn đến rollback đối với phần ghi chưa xác nhận trong cách dùng thuần tương ứng.
4. Lỗi từ thân khối là chính; lỗi đóng được gắn dưới dạng suppressed.
5. Chúng còn phụ thuộc ngữ cảnh thực thi hoặc tài nguyên đọc của session đó.
6. Không nhất thiết; pool có thể giữ kết nối vật lý để tái sử dụng.
7. Không dùng mẫu quản lý thủ công đó thay cho cơ chế tích hợp Spring; cần để thành phần tích hợp và giao dịch đã cấu hình điều phối.

Một phạm vi phiên dễ hiểu có điểm mở, điểm kết thúc và quyết định giao dịch rõ ràng. try-with-resources bảo đảm cấu trúc đóng tài nguyên trong luồng thực thi Java bình thường; commit, rollback và phạm vi nghiệp vụ phải được thiết kế cùng với cấu trúc đó.