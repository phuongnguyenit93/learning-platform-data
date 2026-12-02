# Mở phiên từ DataSource hoặc Connection được cung cấp

`SqlSession` là phạm vi làm việc của MyBatis: nó cung cấp mapper, thực thi statement, giữ local cache và phối hợp với transaction. Phiên phải được tạo từ một `SqlSessionFactory` đã có cấu hình phù hợp.

Có hai đường thường gặp trong MyBatis thuần: để phiên lấy connection từ `DataSource` trong `Environment`, hoặc truyền một JDBC `Connection` đã có vào `openSession`. Hai đường này khác nhau về nguồn connection và cách xác định trạng thái giao dịch, nhưng không được suy ra đơn giản rằng connection do caller truyền vào thì MyBatis sẽ không đóng.

Bài học tập trung vào việc mở phiên, phạm vi tài nguyên và quyền sở hữu giao dịch. Các ví dụ sử dụng `JdbcTransactionFactory` của MyBatis thuần; phần tích hợp Spring được phân biệt riêng.

## 1. DataSource được cấu hình ở factory, không truyền trực tiếp cho openSession

API thông thường không có một overload `openSession(DataSource)`. `DataSource` nằm trong `Environment` của `Configuration`, sau đó factory dùng cấu hình đó để tạo phiên.

```mermaid
flowchart LR
    A[DataSource] --> B[Environment]
    C[TransactionFactory] --> B
    B --> D[Configuration]
    D --> E[SqlSessionFactory]
    E --> F[SqlSession]
    F --> G[Connection khi cần thực thi]
```

Ví dụ tạo factory bằng Java:

```java
import javax.sql.DataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class MyBatisFactory {
    private MyBatisFactory() {
    }

    public static SqlSessionFactory create(DataSource dataSource) {
        Environment environment = new Environment(
                "application",
                new JdbcTransactionFactory(),
                dataSource);

        Configuration configuration = new Configuration(environment);
        configuration.addMapper(AccountMapper.class);
        return new SqlSessionFactoryBuilder().build(configuration);
    }
}
```

`DataSource` ở đây đã được ứng dụng cấu hình, có thể là pool hoặc một implementation không dùng pool. Factory thường được tạo một lần cho một cấu hình ứng dụng và được dùng lại để mở nhiều phiên ngắn hạn.

Không tạo một connection pool mới mỗi lần xử lý nghiệp vụ. Vòng đời pool thuộc ứng dụng hoặc framework quản lý nó; đóng một phiên không đồng nghĩa đóng cả pool.

## 2. TransactionFactory quyết định hành vi quan trọng

`Environment` không chỉ chứa nguồn connection mà còn chứa `TransactionFactory`. Chính thành phần này tạo transaction mà executor của phiên sẽ sử dụng.

| Cấu hình | Cách hiểu khái quát |
| --- | --- |
| `JdbcTransactionFactory` | MyBatis quản lý commit, rollback và đóng connection theo cơ chế JDBC |
| `ManagedTransactionFactory` | Commit và rollback được giao cho cơ chế bên ngoài; hành vi đóng connection có cấu hình riêng |
| Tích hợp MyBatis-Spring | Có transaction factory và session management phù hợp với Spring |

Các ví dụ dưới đây giả định `JdbcTransactionFactory`. Nếu thay transaction factory, phải đánh giá lại các kết luận về commit, rollback và close; không chỉ đổi một lớp để làm biến mất một triệu chứng tài nguyên.

Đặc biệt, `ManagedTransactionFactory` mặc định vẫn có chính sách đóng connection và có thuộc tính `closeConnection` để điều chỉnh. Dùng nó không tự có nghĩa mọi connection được giữ mở mãi. Nó cũng không thực hiện commit hoặc rollback JDBC thay coordinator bên ngoài.

## 3. Một Mapper nhỏ để quan sát đơn vị công việc

Giả sử có bảng `app_account(id, display_name)`:

```java
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface AccountMapper {
    @Update("""
        UPDATE app_account
        SET display_name = #{displayName}
        WHERE id = #{id}
        """)
    int rename(
            @Param("id") Long id,
            @Param("displayName") String displayName);

    @Select("SELECT COUNT(*) FROM app_account WHERE id = #{id}")
    int countById(@Param("id") Long id);
}
```

Phương thức ghi trả số hàng tác động. Tầng gọi quyết định có chấp nhận kết quả đó và có commit đơn vị công việc hay không.

`AccountMapper` phải được đăng ký trong factory, như ví dụ cấu hình ở phần 1. Mapper lấy từ một phiên thuộc về phiên đó; nó không phải object tự quản lý connection độc lập.

## 4. Mở phiên để lấy connection từ DataSource

### 4.1. Tự điều khiển commit

```java
import org.apache.ibatis.session.SqlSession;

try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        AccountMapper mapper = session.getMapper(AccountMapper.class);
        int rows = mapper.rename(10L, "An Nguyễn");
        if (rows != 1) {
            throw new IllegalStateException("Expected one updated account");
        }
        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

Trong MyBatis thuần với `JdbcTransactionFactory`, `openSession(false)` yêu cầu không auto-commit. Các câu ghi được giữ trong giao dịch cho tới khi commit hoặc rollback.

`try-with-resources` bảo đảm đóng phiên. Nếu `DataSource` là pool, thao tác đóng connection handle thông thường trả tài nguyên về pool theo hợp đồng của pool, không nhất thiết đóng socket vật lý.

`openSession()` không tham số thường tạo phiên không auto-commit với executor mặc định. Ghi rõ `false` có thể giúp người đọc nhận ra ranh giới commit trong ví dụ.

### 4.2. Auto-commit

```java
try (SqlSession session = sqlSessionFactory.openSession(true)) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    mapper.rename(10L, "An Nguyễn");
}
```

Với auto-commit, statement JDBC được commit theo chế độ của connection. Không dùng cách này cho một nghiệp vụ gồm nhiều thao tác phải thành công hoặc thất bại cùng nhau.

Nếu thao tác thứ hai lỗi, `session.rollback()` không thể khôi phục một statement đã được auto-commit trước đó. Auto-commit là lựa chọn về ranh giới giao dịch, không phải chỉ là cách tránh viết một lời gọi `commit()`.

### 4.3. Mở phiên không nhất thiết đã mượn connection ngay

Ở đường lấy connection từ DataSource, MyBatis có thể trì hoãn việc lấy connection cho tới khi transaction hoặc statement cần nó. Vì vậy, số object `SqlSession` được tạo không nhất thiết bằng số lần pool đã cho mượn connection tại cùng thời điểm.

`session.getConnection()` là thao tác yêu cầu truy cập connection của phiên và có thể khiến connection được lấy sớm. Không gọi nó chỉ để kiểm tra trạng thái nếu không có nhu cầu thực tế.

## 5. Truyền một Connection có sẵn

Overload tương ứng:

```java
SqlSession session = sqlSessionFactory.openSession(connection);
```

Ở đường này, connection được cung cấp cho transaction của phiên. Với cấu hình JDBC thông thường, phiên dùng handle đó thay vì tự mượn một connection khác từ DataSource cho chính các statement của phiên.

Trạng thái auto-commit của phiên được xác định từ connection được truyền vào. Không có một overload thông thường `openSession(connection, false)` để ghi đè theo cách đó. Nếu caller được quyền cấu hình connection, cần thiết lập trạng thái phù hợp trước khi mở phiên.

Ví dụ MyBatis thuần:

```java
try (java.sql.Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (SqlSession session = sqlSessionFactory.openSession(connection)) {
        try {
            AccountMapper mapper = session.getMapper(AccountMapper.class);
            int rows = mapper.rename(10L, "An Nguyễn");
            if (rows != 1) {
                throw new IllegalStateException("Expected one updated account");
            }
            session.commit();
        } catch (RuntimeException failure) {
            session.rollback();
            throw failure;
        }
    }
}
```

Phương thức chứa ví dụ cần xử lý hoặc khai báo `SQLException` từ việc lấy và cấu hình connection. Các lỗi statement qua mapper thường được MyBatis bọc trong hệ thống exception tương ứng.

Khối resource ngoài bảo đảm connection được đóng ngay cả nếu cấu hình hoặc mở phiên thất bại. Trong đường JDBC thông thường, session ở khối trong đã có thể đóng handle đó trước; JDBC quy định đóng lại một connection đã đóng là thao tác không có hiệu lực thêm.

Ví dụ không trao quyền sử dụng connection sau khi session kết thúc. Nó coi phạm vi connection và phiên cùng kết thúc trong đơn vị công việc này.

## 6. Connection do caller cung cấp vẫn có thể bị session đóng

Đây là điểm cần nhớ nhất khi dùng `openSession(connection)`.

Với `JdbcTransactionFactory`, transaction sử dụng connection được cung cấp và có cơ chế đóng connection khi phiên đóng. Không có quy tắc chung rằng “MyBatis chỉ đóng connection mà nó tự lấy”.

```java
Connection connection = dataSource.getConnection();
SqlSession session = sqlSessionFactory.openSession(connection);
session.close();

// Không mặc định connection vẫn dùng được ở đây.
```

Hành vi chi tiết còn phụ thuộc transaction factory và wrapper connection. Một connection proxy có thể diễn giải `close()` theo cơ chế riêng, nhưng code không nên dựa vào việc nó tình cờ bỏ qua close.

Nếu một thành phần khác còn cần dùng cùng connection sau đó, phải thiết kế quyền sở hữu trước:

1. Ai mở hoặc lấy connection?
2. Ai quyết định commit và rollback?
3. Ai kết thúc phạm vi sử dụng?
4. Ai được phép thay auto-commit hoặc isolation?
5. Transaction factory và proxy nào thực thi các quyền đó?

Chỉ giải quyết câu hỏi “ai gọi close” là chưa đủ. Thay đổi cơ chế đóng mà để hai thành phần cùng commit vẫn có thể phá ranh giới giao dịch.

## 7. So sánh hai đường mở phiên

| Khía cạnh | Từ DataSource trong Environment | Từ Connection được truyền vào |
| --- | --- | --- |
| Nguồn handle | Transaction lấy từ DataSource khi cần | Caller đã có handle |
| Cấu hình nguồn | Nằm trong factory | Caller chọn connection, factory vẫn cung cấp mapper và transaction factory |
| Auto-commit | Chọn qua overload mở phiên ở đường JDBC thông thường | Theo trạng thái connection khi mở phiên |
| Isolation | Có overload mở phiên phù hợp | Cần quản lý theo hợp đồng của connection bên ngoài |
| Đóng connection | Theo transaction factory và DataSource/pool | Vẫn theo transaction factory và wrapper; không tự được miễn đóng |
| Trách nhiệm caller | Đóng phiên và hoàn thành giao dịch | Làm rõ cả quyền sở hữu connection lẫn quyền sở hữu phiên |

Với cả hai đường, không chia sẻ một `SqlSession` giữa nhiều luồng. Phiên chứa trạng thái giao dịch, local cache và executor của đơn vị công việc hiện tại.

Factory được dùng lại để tạo nhiều phiên; session nên có phạm vi ngắn phù hợp với công việc. Không lưu mapper lấy từ một session đã đóng để sử dụng ở request sau.

## 8. Isolation và executor cũng thuộc lựa chọn mở phiên

MyBatis có overload cho isolation, ví dụ:

```java
try (SqlSession session = sqlSessionFactory.openSession(
        TransactionIsolationLevel.READ_COMMITTED)) {
    // Thực hiện đơn vị công việc và hoàn thành giao dịch.
}
```

`TransactionIsolationLevel` thuộc `org.apache.ibatis.session`. Mức cô lập phải được cơ sở dữ liệu và driver hỗ trợ, đồng thời phù hợp yêu cầu nghiệp vụ.

Có thể chọn executor:

```java
try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.BATCH, false)) {
    // Gọi các statement ghi, flush/commit theo thiết kế batch.
}
```

Khi truyền connection có sẵn, có overload:

```java
SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.SIMPLE, connection);
```

Executor type không thay thế auto-commit, không tạo ownership mới cho connection và không tự quyết định transaction isolation.

Với batch, lời gọi mapper có thể chỉ đưa statement vào hàng chờ. Lỗi và update counts có thể xuất hiện khi flush hoặc commit, nên việc mở phiên phải đi cùng một hợp đồng xử lý batch rõ ràng.

## 9. Không để hai bên cùng điều khiển transaction

Một cách dùng dễ gây lỗi là vừa gọi `session.commit()`, vừa gọi `connection.commit()` ở một thành phần khác nhưng không có quy ước phối hợp.

Hậu quả có thể là:

- Một phần nghiệp vụ được commit trước khi phần còn lại hoàn tất.
- Connection bị đóng khi thành phần khác còn đang dùng.
- Trạng thái cache và executor không đi cùng các thao tác JDBC bên ngoài.
- Caller tưởng rollback còn có thể khôi phục phần đã commit.

Trong MyBatis thuần dùng JDBC transaction, để phiên điều phối commit và rollback cho các statement của nó là cách dễ theo dõi. Khi có coordinator bên ngoài, hãy dùng cơ chế tích hợp phù hợp thay vì chắp thêm lời gọi commit thủ công.

### Trộn raw JDBC cần hiểu trạng thái dirty

MyBatis theo dõi những thao tác của nó để quyết định một số hành vi commit hoặc rollback. Nếu code trực tiếp sửa dữ liệu bằng JDBC trên connection mà MyBatis không quan sát được, không nên mặc định `session.commit()` hoặc `session.rollback()` không tham số luôn nhận biết mọi thay đổi bên ngoài.

API có các biến thể `commit(true)` và `rollback(true)` để yêu cầu thực hiện theo cơ chế force của phiên khi phù hợp. Tuy nhiên, chúng không biến hai chủ sở hữu transaction thành một thiết kế đúng. Trước tiên cần có một nơi chịu trách nhiệm điều phối và kiểm thử các thay đổi raw JDBC cùng MyBatis trong cùng đơn vị công việc.

Nếu dùng cơ chế Spring quản lý, không gọi các phương thức commit thủ công này trên session do Spring quản lý.

## 10. Khi Connection thuộc một framework hoặc coordinator bên ngoài

Một connection được lấy từ ứng dụng không có nghĩa ứng dụng được quyền tùy ý thay đổi auto-commit, commit hoặc đóng nó. Ví dụ connection có thể gắn với transaction do container hoặc Spring quản lý.

Nếu dùng `ManagedTransactionFactory`, commit và rollback được để cho bên ngoài. Tùy cấu hình, transaction vẫn có thể đóng connection; `closeConnection=false` là một phần tùy chọn khi coordinator yêu cầu giữ quyền đó. Đây là một hợp đồng cần được thiết lập đầy đủ, không phải công thức thay thế chung cho `JdbcTransactionFactory`.

Thay transaction factory cũng ảnh hưởng cách flush và kết thúc đơn vị công việc. Không đánh dấu thử nghiệm thành công chỉ vì connection không bị đóng nữa; phải chứng minh commit, rollback, cache và lỗi đều đi cùng coordinator.

Khi framework đã có tích hợp MyBatis được hỗ trợ, nên dùng đường tích hợp đó để session và connection cùng tham gia đúng transaction.

## 11. Phân biệt với MyBatis-Spring và Spring Boot

Trong ứng dụng dùng MyBatis-Spring, mapper được inject hoặc `SqlSessionTemplate` phối hợp với session và giao dịch do Spring quản lý. Một service thường đặt ranh giới nghiệp vụ bằng `@Transactional` và gọi mapper bình thường.

```java
@Service
public class AccountService {
    private final AccountMapper accountMapper;

    public AccountService(AccountMapper accountMapper) {
        this.accountMapper = accountMapper;
    }

    @Transactional
    public void rename(Long id, String displayName) {
        if (accountMapper.rename(id, displayName) != 1) {
            throw new IllegalStateException("Expected one updated account");
        }
    }
}
```

`@Service` và `@Transactional` ở đây thuộc Spring. Mapper, transaction manager và SqlSessionFactory phải được cấu hình với nguồn dữ liệu phù hợp.

Trong đường này:

- Không tự đóng mapper được inject.
- Không tự gọi `commit()` hoặc `rollback()` để thay Spring quyết định giao dịch.
- Không tự mở một raw `SqlSession` rồi mặc định nó tham gia transaction hiện tại chỉ vì dùng cùng factory hoặc cùng DataSource.
- Không chia sẻ session thủ công giữa các request để tiết kiệm connection.

Nếu có yêu cầu legacy phải truy cập connection do Spring quản lý, cần theo đúng API và hợp đồng tích hợp của Spring/MyBatis-Spring. Chỉ truyền một handle vào `openSession(connection)` không tự tạo ra đầy đủ semantics của session do Spring quản lý.

## 12. Lưu ý khi connection đến từ một cơ sở dữ liệu khác

Mapper, result map, SQL dialect và cache thuộc cấu hình factory. Truyền một connection khác không tự điều chỉnh chúng theo schema hoặc hệ quản trị của connection đó.

Cần xác nhận:

| Khía cạnh | Rủi ro khi thay connection tùy ý |
| --- | --- |
| Schema | Cùng tên bảng nhưng khác cột hoặc kiểu |
| Dialect | Statement được cấu hình cho hệ quản trị khác |
| TypeHandler | Chuyển đổi không phù hợp driver hoặc dữ liệu |
| Cache | Cấu hình cache không tự dùng định danh vật lý của connection làm mọi ranh giới cách ly dữ liệu |
| Giao dịch | Caller và session có thể không cùng hợp đồng quản lý |

Nếu phục vụ nhiều nguồn dữ liệu hoặc nhiều phạm vi dữ liệu, hãy thiết kế factory, routing và cache một cách chủ đích. Không dùng `openSession(connection)` như một cơ chế tự động chuyển toàn bộ metadata của ứng dụng sang nguồn dữ liệu mới.

## 13. Kiểm thử quyền sở hữu tài nguyên và giao dịch

Các ca kiểm thử có ý nghĩa gồm:

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Mở từ DataSource, ghi và commit | Kết nối khác thấy dữ liệu đã commit |
| Mở từ DataSource, ghi và rollback | Dữ liệu không được giữ lại |
| Lỗi trong đơn vị công việc | Phiên và handle được giải phóng, không lưu một phần ngoài hợp đồng |
| Mở từ Connection auto-commit false | Phiên sử dụng trạng thái giao dịch đúng thiết kế |
| Mở từ Connection auto-commit true | Không giả định rollback khôi phục statement đã commit |
| Đóng phiên JDBC với connection cung cấp | Hành vi close của handle đúng với transaction factory và proxy thực tế |
| Dùng pool | Số connection được mượn và trả cân bằng ở cả nhánh lỗi |
| Framework quản lý transaction | Mapper tham gia cùng transaction và rollback đúng khi nghiệp vụ thất bại |
| Batch | Lỗi tại flush/commit vẫn được xử lý và giải phóng tài nguyên |

Để kiểm tra commit hoặc rollback, cần quan sát từ kết nối hoặc giao dịch có phạm vi phù hợp. Đọc lại bằng chính session đang có thay đổi chưa commit chưa chứng minh dữ liệu đã được công bố cho một kết nối khác.

Với pool, phân biệt đóng handle logic và đóng connection vật lý. Một phép đo chỉ dựa vào số socket còn mở không đủ kết luận session bị rò rỉ; pool có thể chủ đích giữ kết nối vật lý để tái sử dụng.

## 14. Những điểm cần nhớ

DataSource thuộc `Environment` của factory; Connection có sẵn có thể được truyền trực tiếp khi mở phiên. Cả hai đường vẫn chịu hành vi của `TransactionFactory`.

Với `JdbcTransactionFactory`, session có thể commit, rollback và đóng cả connection do caller truyền vào. Hãy thiết kế rõ ai sở hữu tài nguyên và giao dịch, giữ session trong phạm vi đơn vị công việc, và dùng cơ chế MyBatis-Spring khi Spring là bên điều phối transaction. Những ranh giới đó quan trọng hơn bản thân việc chọn một overload của `openSession`.