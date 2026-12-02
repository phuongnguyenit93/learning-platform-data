# Mở phiên với lựa chọn auto-commit và mức cô lập

`SqlSession` là điểm làm việc với mapper, câu lệnh SQL và giao dịch trong MyBatis. Khi mở session bằng `SqlSessionFactory`, hai lựa chọn quan trọng là auto-commit và mức cô lập giao dịch. Auto-commit quyết định cách kết thúc giao dịch sau các câu lệnh; mức cô lập quyết định những thay đổi đồng thời nào một giao dịch được quan sát theo khả năng của cơ sở dữ liệu.

Các ví dụ quản lý session thủ công trong bài giả định ứng dụng dùng MyBatis trực tiếp với `JdbcTransactionFactory`. Khi dùng MyBatis–Spring và transaction do Spring quản lý, cần đi theo ranh giới giao dịch của Spring thay vì tự điều khiển session như các ví dụ thủ công.

## 1. Session, kết nối và giao dịch không phải cùng một khái niệm

| Thành phần | Vai trò |
| --- | --- |
| `SqlSessionFactory` | Tạo các session theo cấu hình MyBatis |
| `SqlSession` | Cung cấp mapper, thực thi câu lệnh, giữ local cache và phối hợp giao dịch |
| JDBC `Connection` | Kết nối mà JDBC dùng để thực thi SQL |
| Giao dịch cơ sở dữ liệu | Đơn vị commit/rollback và môi trường nhất quán của các thao tác |

Một factory thường được tái sử dụng theo vòng đời ứng dụng. Một `SqlSession` thủ công thường có phạm vi một đơn vị công việc và được đóng sau khi hoàn tất. Không chia sẻ một raw `SqlSession` giữa các luồng.

Mở session không nhất thiết đồng nghĩa kết nối đã được lấy ngay. Với cơ chế JDBC thông thường, MyBatis có thể trì hoãn việc lấy kết nối và áp dụng một số thiết lập tới lúc thực sự cần kết nối. Vì vậy, một lỗi thiết lập isolation có thể xuất hiện khi dùng session lần đầu, không chỉ ngay tại dòng `openSession(...)`.

## 2. Các overload thường dùng

```java
factory.openSession();
factory.openSession(false);
factory.openSession(true);
factory.openSession(TransactionIsolationLevel.READ_COMMITTED);
```

| Lời gọi | Auto-commit | Isolation được yêu cầu |
| --- | --- | --- |
| `openSession()` | `false` | Không ghi đè mức mặc định qua tham số mở session |
| `openSession(false)` | `false` | Dùng mức hiện hành/mặc định của kết nối theo cấu hình |
| `openSession(true)` | `true` | Dùng mức hiện hành/mặc định của kết nối theo cấu hình |
| `openSession(level)` | `false` | Yêu cầu mức `level` |
| `openSession(executorType, level)` | `false` | Yêu cầu mức `level` và chọn executor |

`TransactionIsolationLevel` thuộc package:

```java
import org.apache.ibatis.session.TransactionIsolationLevel;
```

Một điểm dễ nhầm: `openSession(level)` không có nghĩa bật auto-commit; overload này dùng auto-commit false.

`SqlSessionFactory` không có overload thông thường dạng `openSession(boolean autoCommit, TransactionIsolationLevel level)`. Không viết một lời gọi ghép tham số theo suy đoán. Nếu có nhu cầu phối hợp khác với các overload có sẵn, cần cấu hình kết nối/giao dịch phù hợp hoặc dùng một `Connection` đã được chuẩn bị theo hợp đồng quản lý tài nguyên rõ ràng.

## 3. Auto-commit false: chủ động kết thúc đơn vị công việc

Cách mở thường dùng cho một nghiệp vụ gồm nhiều thao tác ghi:

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession(false)) {
    try {
        ProductMapper mapper = session.getMapper(ProductMapper.class);
        mapper.updatePrice(42L, new java.math.BigDecimal("150000"));
        mapper.updateDisplayName(42L, "Bàn phím cơ");

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

Đây là hình dạng quản lý giao dịch; `ProductMapper` và các câu lệnh update tương ứng là phần ứng dụng cần định nghĩa.

Nếu cả hai thao tác thuộc cùng giao dịch trên cơ sở dữ liệu hỗ trợ giao dịch, commit xác nhận chúng cùng nhau. Khi thao tác thứ hai thất bại trước commit, rollback có thể hủy thao tác đầu chưa được commit.

Không coi việc thoát khỏi khối `try` hoặc gọi `close()` là một yêu cầu commit. Với session thủ công có ghi dữ liệu, cần kết thúc giao dịch rõ ràng. `try-with-resources` bảo đảm session được đóng, nhưng nó không thay quyết định nghiệp vụ về commit hay rollback.

MyBatis theo dõi trạng thái cần commit/rollback của các câu lệnh nó quản lý. Nếu chạy JDBC trực tiếp qua connection hoặc dùng những kiểu SQL có tác dụng phụ ngoài luồng thông thường, cần hiểu thêm các overload `commit(force)`/`rollback(force)` và cơ chế giao dịch; không giả định mọi thay đổi bên ngoài mapper đều được tự phát hiện.

## 4. Auto-commit true: mỗi statement có ranh giới riêng

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession(true)) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    mapper.debit(fromId, amount);
    mapper.credit(toId, amount);
}
```

Với auto-commit JDBC, mỗi statement được hoàn tất theo ranh giới tự động của kết nối. Nếu câu trừ tiền đã commit mà câu cộng tiền thất bại, gọi rollback sau đó không hoàn tác được câu trước đã commit.

Không dùng auto-commit true cho ví dụ chuyển tiền nếu yêu cầu là cả hai thay đổi cùng thành công hoặc cùng thất bại. Gọi `session.commit()` ở cuối cũng không ghép lại những statement đã được auto commit thành một giao dịch nguyên tử.

Một phương thức mapper không nhất thiết tương ứng đúng một statement JDBC trong mọi trường hợp, ví dụ có truy vấn lồng. Vì vậy, hiểu auto-commit theo hoạt động của kết nối và statement, không theo số method Java được gọi.

Auto-commit true không đồng nghĩa với chỉ đọc. Nó vẫn có thể thực thi các lệnh ghi mà quyền cơ sở dữ liệu và câu SQL cho phép. Ngược lại, auto-commit false cũng không có nghĩa một session luôn phải ghi dữ liệu.

## 5. Ví dụ hoàn chỉnh: chuyển số dư trong một giao dịch

Mapper dùng hai phép cập nhật nguyên tử:

```java
package example.persistence;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface AccountMapper {

    @Update("UPDATE account "
            + "SET balance = balance - #{amount} "
            + "WHERE id = #{id} AND balance >= #{amount}")
    int debit(@Param("id") long id, @Param("amount") BigDecimal amount);

    @Update("UPDATE account "
            + "SET balance = balance + #{amount} "
            + "WHERE id = #{id}")
    int credit(@Param("id") long id, @Param("amount") BigDecimal amount);
}
```

Dịch vụ dùng MyBatis trực tiếp:

```java
package example.service;

import example.persistence.AccountMapper;
import java.math.BigDecimal;
import java.util.Objects;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.TransactionIsolationLevel;

public final class TransferService {
    private final SqlSessionFactory factory;

    public TransferService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void transfer(long fromId, long toId, BigDecimal amount) {
        Objects.requireNonNull(amount, "amount is required");
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (fromId == toId) {
            throw new IllegalArgumentException("accounts must be different");
        }

        try (SqlSession session = factory.openSession(
                TransactionIsolationLevel.READ_COMMITTED)) {
            try {
                AccountMapper mapper = session.getMapper(AccountMapper.class);

                if (mapper.debit(fromId, amount) != 1) {
                    throw new IllegalStateException(
                            "Source account is missing or has insufficient funds");
                }
                if (mapper.credit(toId, amount) != 1) {
                    throw new IllegalStateException("Destination account is missing");
                }

                session.commit();
            } catch (RuntimeException exception) {
                session.rollback();
                throw exception;
            }
        }
    }
}
```

Ví dụ giả định mapper đã được đăng ký, bảng `account` hỗ trợ giao dịch, số dư và tham số có kiểu số phù hợp, và sử dụng executor thực thi thông thường. Overload nhận `READ_COMMITTED` mở session với auto-commit false.

Điều kiện `balance >= #{amount}` nằm trong chính lệnh trừ tiền. Nó tránh thiết kế đọc số dư ra Java rồi ghi lại một giá trị tuyệt đối mà không có cơ chế kiểm soát đồng thời tương ứng.

Tính nguyên tử của hai cập nhật đến từ giao dịch; việc không trừ quá số dư đến từ cấu trúc lệnh cập nhật và điều kiện. Isolation là một phần của thiết kế đồng thời, không thay thế cả hai điều đó.

Trong tải đồng thời, vẫn có thể xảy ra deadlock hoặc lỗi buộc hủy giao dịch. Nếu nghiệp vụ cần retry, phải retry toàn bộ đơn vị công việc theo một chính sách phù hợp, không chỉ chạy lại câu thứ hai sau khi câu đầu đã thuộc một giao dịch lỗi.

## 6. Isolation điều khiển những gì có thể quan sát

Các hiện tượng thường dùng để giải thích isolation:

| Hiện tượng | Ví dụ |
| --- | --- |
| Dirty read | Đọc thay đổi của một giao dịch khác chưa commit |
| Non-repeatable read | Đọc lại cùng dòng và thấy giá trị đã được giao dịch khác commit thay đổi |
| Phantom read | Chạy lại cùng điều kiện tập hợp và thấy các dòng khớp thay đổi do giao dịch khác |

Các mức JDBC phổ biến:

| Mức | Cách hiểu theo mô hình tiêu chuẩn |
| --- | --- |
| `READ_UNCOMMITTED` | Có thể cho phép dirty read; hệ quản trị có thể cung cấp hành vi mạnh hơn |
| `READ_COMMITTED` | Không đọc dữ liệu chưa commit; các lần đọc có thể thấy những commit khác nhau |
| `REPEATABLE_READ` | Ngăn dirty read và non-repeatable read theo mức bảo đảm tiêu chuẩn; xử lý phantom phụ thuộc mô hình cụ thể |
| `SERIALIZABLE` | Yêu cầu kết quả tương đương một thứ tự thực thi tuần tự của các giao dịch thành công |

Bảng là mô hình giải thích, không phải mô tả chi tiết mọi hệ quản trị. Cơ sở dữ liệu dùng MVCC hoặc locking khác nhau, có thể cung cấp bảo đảm mạnh hơn mức tối thiểu và có những loại xung đột riêng.

MyBatis chuyển yêu cầu isolation xuống cơ chế giao dịch/JDBC phù hợp; nó không tự thực hiện một thuật toán isolation thay cho cơ sở dữ liệu.

## 7. Mở session với mức cô lập cụ thể

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession(
        org.apache.ibatis.session.TransactionIsolationLevel.REPEATABLE_READ)) {
    ReportMapper mapper = session.getMapper(ReportMapper.class);
    // Thực hiện các truy vấn thuộc cùng đơn vị công việc.
}
```

Lựa chọn này yêu cầu mức isolation cho kết nối của session và dùng auto-commit false. Cơ sở dữ liệu/driver phải hỗ trợ hoặc xử lý yêu cầu theo cách được tài liệu của hệ thống xác định.

Không phải mọi mức đều được mọi hệ quản trị thực thi giống nhau. Một mức có thể không được hỗ trợ, được ánh xạ thành một mức khác hoặc có những giới hạn đặc thù. Nếu isolation là điều kiện đúng đắn của nghiệp vụ, hãy xác minh trên đúng hệ quản trị triển khai và kiểm thử đồng thời thực tế.

Mức cao hơn không chỉ là một lựa chọn “an toàn hơn” không có chi phí. Nó có thể làm tăng chờ khóa, xung đột hoặc yêu cầu retry. Chọn theo hiện tượng cần tránh và khả năng chấp nhận đồng thời của nghiệp vụ.

## 8. Mức mặc định đến từ đâu?

Khi dùng `openSession()` hoặc `openSession(false)`, không có tham số isolation mới được yêu cầu qua overload này. Hành vi thực tế phụ thuộc vào kết nối từ `DataSource`, cấu hình pool và mặc định của cơ sở dữ liệu.

Không nên suy luận rằng mọi ứng dụng MyBatis mặc định đều dùng `READ_COMMITTED`. MyBatis không thay thế các thiết lập của pool và cơ sở dữ liệu bằng một giá trị thống nhất cho mọi môi trường.

Khi cần chẩn đoán kết nối thật, có thể đọc:

```java
java.sql.Connection connection = session.getConnection();
boolean autoCommit = connection.getAutoCommit();
int jdbcIsolation = connection.getTransactionIsolation();
```

Đây là việc lấy thông tin từ kết nối; `getConnection()` cũng có thể làm MyBatis thực sự lấy kết nối nếu trước đó chưa có. Không tự gọi `connection.close()` giữa lúc session còn sở hữu công việc, và không thay đổi thiết lập giao dịch giữa chừng mà không có một thiết kế quản lý rõ ràng.

Thiết lập isolation nên được chọn trước khi bắt đầu các thao tác của đơn vị công việc. Thay đổi sau khi giao dịch đã hoạt động có thể bị từ chối hoặc gây hành vi phụ thuộc driver/cơ sở dữ liệu.

## 9. Khi truyền một Connection có sẵn

`SqlSessionFactory` có overload:

```java
SqlSession session = factory.openSession(connection);
```

Cách này khác việc yêu cầu factory lấy một kết nối mới từ `DataSource`. Trạng thái auto-commit và isolation của kết nối đầu vào cần được chuẩn bị, kiểm tra và phối hợp với `TransactionFactory` đang dùng.

Không giả định MyBatis sẽ tự chuyển mọi connection truyền vào thành auto-commit false hoặc đặt lại isolation theo ý định chưa khai báo. Đồng thời, phải xác định ai đóng hoặc trả kết nối về pool. Với cơ chế giao dịch JDBC thông thường, việc đóng session có thể đóng kết nối được giao cho nó; với giao dịch quản lý bên ngoài, hợp đồng có thể khác.

Chỉ dùng overload này khi có lý do cụ thể và hiểu rõ quyền sở hữu tài nguyên. Với phần lớn luồng MyBatis trực tiếp, chọn overload từ factory cùng cấu hình `DataSource` thống nhất sẽ dễ quản lý hơn.

## 10. Local cache có thể che hành vi isolation khi thử nghiệm

Một session có local cache. Nếu chạy lại cùng một truy vấn với cùng tham số, MyBatis có thể trả kết quả đã lưu thay vì gửi một statement mới tới cơ sở dữ liệu.

Vì vậy, một thử nghiệm như:

```text
T1 đọc số dư
T2 cập nhật và commit
T1 đọc lại cùng câu truy vấn
```

chưa đủ để kết luận isolation đang giữ nguyên giá trị. T1 có thể chỉ đọc lại local cache.

Khi kiểm thử isolation, cần bảo đảm lần đọc thực sự tới cơ sở dữ liệu, chẳng hạn quản lý local cache bằng `clearCache()` hoặc cấu hình phạm vi phù hợp cho bài test, đồng thời không để cache cấp hai đáp ứng truy vấn ngoài dự kiến.

```java
session.clearCache();
```

Lệnh này xóa local cache MyBatis; nó không đổi isolation và không làm mới snapshot mà cơ sở dữ liệu đã xác lập cho giao dịch. Hai lớp cơ chế cần được quan sát riêng.

Mỗi giao dịch thử nghiệm nên dùng session và kết nối riêng, với các điểm đồng bộ rõ giữa các thao tác. Không dùng chung một session ở hai luồng để mô phỏng hai giao dịch.

## 11. Khi Spring quản lý giao dịch

Trong ứng dụng MyBatis–Spring, thường inject mapper và xác lập giao dịch tại service:

```java
@org.springframework.transaction.annotation.Transactional(
    isolation = org.springframework.transaction.annotation.Isolation.READ_COMMITTED
)
public void transfer(long fromId, long toId, java.math.BigDecimal amount) {
    // Kiểm tra đầu vào và gọi mapper đã inject.
}
```

Trong luồng này, transaction manager cùng thành phần tích hợp quản lý connection và ranh giới commit/rollback. Không tự `openSession(true)` bên trong service để thay đổi auto-commit, và không tự gọi `commit()` trên session do Spring quản lý.

`SqlSessionTemplate` là thành phần tích hợp có hợp đồng dùng khác với raw `SqlSession` thủ công; không lấy quy tắc chia sẻ raw session để suy ra cách quản lý bean mapper trong Spring.

Nếu phương thức tham gia một giao dịch đã có, isolation hiệu lực còn phụ thuộc giao dịch bên ngoài và propagation. Đặt một annotation bên trong không mặc nhiên thay isolation của một giao dịch đang hoạt động.

`readOnly` cũng là một lựa chọn khác với auto-commit và isolation. Không dùng ba khái niệm này thay thế nhau khi cấu hình giao dịch.

## 12. Những lỗi thường gặp

| Tình huống | Nguyên nhân cần kiểm tra |
| --- | --- |
| Ghi dữ liệu xong nhưng không thấy sau khi đóng session | Session không auto commit và chưa commit |
| Nghiệp vụ thất bại nhưng một phần dữ liệu đã lưu | Auto-commit true hoặc các thao tác nằm trên các giao dịch khác nhau |
| `openSession(level)` bị hiểu là auto commit | Overload này thực tế dùng auto-commit false |
| Dùng một overload boolean + isolation không tồn tại | Ghép chữ ký API theo suy đoán |
| Thử isolation nhưng luôn thấy cùng đối tượng | Local cache hoặc cache cấp hai có thể đang đáp ứng truy vấn |
| Đổi isolation không có hiệu lực mong đợi | Driver/hệ quản trị, thời điểm thay đổi hoặc giao dịch bên ngoài |
| Chia sẻ session gây hành vi khó đoán | Raw `SqlSession` không dành cho nhiều luồng dùng chung |
| Spring service mở thêm session thủ công | Có thể tách câu lệnh khỏi giao dịch đang được Spring quản lý |

Không chữa một vấn đề giao dịch bằng cách bật auto-commit để “thấy dữ liệu ngay”. Nếu nhiều thao tác cần tính nguyên tử, cách sửa phải giữ được ranh giới commit/rollback đó.

## 13. Kiểm thử lựa chọn session

Một bộ kiểm thử phù hợp nên có:

1. Session auto-commit false: ghi rồi rollback, xác nhận dữ liệu không được lưu.
2. Session auto-commit false: ghi rồi commit, đọc bằng session khác để xác nhận.
3. Nghiệp vụ nhiều thao tác: gây lỗi sau thao tác đầu, xác nhận toàn bộ phần chưa commit được rollback.
4. Auto-commit true trong một tình huống minh họa: xác nhận rollback sau đó không hủy statement đã commit.
5. Isolation: dùng hai session riêng, thứ tự chạy có đồng bộ, và bảo đảm các lần đọc không chỉ dùng cache MyBatis.
6. Spring integration nếu có: kiểm tra mapper thực sự tham gia transaction của service.

Kiểm tra trạng thái giao dịch bằng dữ liệu quan sát từ một kết nối khác khi phù hợp, không chỉ bằng đối tượng còn trong local cache của session đã ghi.

## 14. Chọn session theo đơn vị công việc

Với một nghiệp vụ gồm nhiều câu lệnh cần cùng thành công, mở session không auto commit, dùng isolation đã được xác định cho nghiệp vụ, rồi commit hoặc rollback tại một ranh giới rõ. Với môi trường Spring, đặt ranh giới đó ở cơ chế transaction mà ứng dụng đã sử dụng.

Giữ riêng ba câu hỏi: session sống bao lâu, khi nào giao dịch kết thúc và giao dịch được phép quan sát những thay đổi đồng thời nào. Khi trả lời rõ cả ba, lựa chọn `openSession(...)` trở thành một phần có thể kiểm chứng của thiết kế dữ liệu thay vì một tùy chọn được đặt theo thói quen.