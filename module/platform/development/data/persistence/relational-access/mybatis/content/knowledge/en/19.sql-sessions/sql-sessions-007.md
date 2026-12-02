# Phân biệt DefaultSqlSession với SqlSessionTemplate

`DefaultSqlSession` là implementation thông thường của API `SqlSession` trong MyBatis core. Nó đại diện cho một phiên cụ thể với executor, local cache và transaction tương ứng. `SqlSessionTemplate` thuộc MyBatis-Spring, cũng cung cấp API `SqlSession` nhưng điều phối việc lấy và giải phóng phiên thật theo ngữ cảnh Spring.

Khác biệt quan trọng nằm ở quyền sở hữu vòng đời và giao dịch. Một raw session thường được ứng dụng mở, dùng trong một đơn vị công việc rồi đóng. Một template có thể là bean dùng chung; mỗi lời gọi được chuyển tới session thích hợp, thay vì tất cả request cùng dùng một raw session cố định.

## 1. Hai lớp ở hai tầng khác nhau

| Thành phần | Thư viện | Vai trò |
| --- | --- | --- |
| `SqlSession` | MyBatis core | Interface thao tác với statement, mapper, giao dịch và tài nguyên phiên |
| `DefaultSqlSession` | MyBatis core | Implementation giữ trạng thái của một phiên thực tế |
| `SqlSessionTemplate` | MyBatis-Spring | Implementation/delegator phối hợp phiên với Spring, an toàn để dùng chung giữa các luồng theo hợp đồng của nó |

Các package tương ứng:

```java
org.apache.ibatis.session.SqlSession
org.apache.ibatis.session.defaults.DefaultSqlSession
org.mybatis.spring.SqlSessionTemplate
```

Ứng dụng thường lập trình theo `SqlSession` hoặc Mapper interface, không cần tự gọi constructor của `DefaultSqlSession`. `SqlSessionFactory.openSession(...)` tạo raw session theo cấu hình.

Trong ứng dụng Spring, mapper được đăng ký bằng cơ chế MyBatis-Spring thường làm việc thông qua template. Bên gọi chỉ thấy một interface Java, nhưng phía sau có lớp điều phối session và giao dịch.

```mermaid
flowchart LR
    A[Ứng dụng MyBatis thuần] --> B[Factory mở raw session]
    B --> C[DefaultSqlSession cụ thể]
    D[Service Spring] --> E[Mapper hoặc SqlSessionTemplate]
    E --> F[Lấy session phù hợp ngữ cảnh]
    F --> G[Phiên thực tế và executor]
```

## 2. DefaultSqlSession giữ trạng thái của một đơn vị công việc

Một phiên thực tế có các trạng thái liên quan với nhau:

- Executor đang sử dụng, chẳng hạn SIMPLE hoặc BATCH.
- Transaction và connection được lấy theo cấu hình.
- Local cache của phiên.
- Statement batch hoặc tài nguyên đang chờ xử lý.
- Trạng thái đóng và các thông tin quản lý thực thi.

Vì vậy, `DefaultSqlSession` không phải object dùng chung cho mọi request. Hai luồng cùng dùng một phiên có thể tác động lẫn nhau về cache, transaction, batch hoặc thời điểm đóng connection.

Mẫu MyBatis thuần với `JdbcTransactionFactory`:

```java
try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        AccountMapper mapper = session.getMapper(AccountMapper.class);
        mapper.rename(10L, "An Nguyễn");
        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

Caller chịu trách nhiệm phạm vi phiên và hoàn thành giao dịch theo cấu hình đang dùng. Khi đóng phiên, transaction factory quyết định cách giải phóng connection; với pool thường là trả handle về pool.

Các kết luận về commit và rollback trong ví dụ dựa trên MyBatis thuần quản lý JDBC transaction. Nếu factory dùng một transaction factory giao cho coordinator bên ngoài, hành vi của raw session phải được hiểu theo cơ chế đó.

## 3. SqlSessionTemplate không phải một raw session sống mãi

Có thể tạo template từ một factory đã được cấu hình tích hợp Spring:

```java
SqlSessionTemplate template = new SqlSessionTemplate(sqlSessionFactory);
```

Template thường được quản lý như singleton bean. Việc dùng chung template không đồng nghĩa dùng chung một connection hoặc một local cache giữa tất cả request.

Về khái niệm, mỗi lời gọi diễn ra như sau:

1. Tìm session đã được gắn với transaction Spring hiện tại cho factory tương ứng.
2. Nếu chưa có session thích hợp, mở một phiên theo cấu hình.
3. Chuyển lời gọi sang phiên thật.
4. Phối hợp kết thúc lời gọi hoặc vòng đời transaction.
5. Giải phóng session khi không còn thuộc phạm vi cần giữ.

Cơ chế này được thực hiện qua hạ tầng MyBatis-Spring, không phải ứng dụng tự lưu `DefaultSqlSession` trong một biến static hoặc ThreadLocal riêng.

Trong Spring Boot, cấu hình tích hợp thường đã cung cấp factory, template và mapper proxy phù hợp. Không tạo thêm một template mỗi request hoặc khai báo bean trùng chỉ vì thấy ví dụ constructor.

## 4. Khi có transaction Spring và khi không có

### 4.1. Có transaction đang hoạt động

Với cấu hình tích hợp đúng, các lời gọi mapper hoặc template tham gia cùng transaction sử dụng session thích hợp được gắn với phạm vi giao dịch. Session được quản lý và giải phóng cùng chu kỳ đó.

Ví dụ hai lần ghi phải thành công cùng nhau:

```java
@Service
public class AccountService {
    private final AccountMapper accountMapper;

    public AccountService(AccountMapper accountMapper) {
        this.accountMapper = accountMapper;
    }

    @Transactional
    public void renameTwoAccounts(
            Long firstId, String firstName,
            Long secondId, String secondName) {
        if (accountMapper.rename(firstId, firstName) != 1) {
            throw new IllegalStateException("First account was not updated");
        }
        if (accountMapper.rename(secondId, secondName) != 1) {
            throw new IllegalStateException("Second account was not updated");
        }
    }
}
```

Giả sử chính sách rollback của giao dịch áp dụng cho exception được ném ra, lỗi ở lần ghi thứ hai khiến đơn vị công việc rollback thay vì giữ riêng thay đổi thứ nhất.

Service không gọi `commit()` hoặc `close()`. Transaction manager và hạ tầng MyBatis-Spring quản lý phần đó.

### 4.2. Không có transaction bao quanh

Nếu không có transaction Spring phù hợp, template quản lý session cho từng lời gọi. Trong cơ chế thông thường, lời gọi được hoàn tất và session được giải phóng sau thao tác đó.

Hai lệnh mapper liên tiếp trong cùng một phương thức Java không tự tạo thành một transaction chung:

```java
accountMapper.rename(10L, "An Nguyễn");
accountMapper.rename(20L, "Bình Trần");
```

Nếu không có transaction bao quanh, không được mặc định lỗi ở lệnh thứ hai sẽ rollback lệnh thứ nhất. Muốn một đơn vị công việc gồm nhiều statement, đặt ranh giới giao dịch ở service được gọi đúng qua cơ chế Spring.

Template an toàn để dùng chung giữa các luồng không có nghĩa nó tự suy ra ranh giới nghiệp vụ.

## 5. So sánh quyền sở hữu vòng đời

| Khía cạnh | Raw DefaultSqlSession | SqlSessionTemplate |
| --- | --- | --- |
| Phạm vi điển hình | Một đơn vị công việc ngắn | Bean dùng chung, điều phối các session ngắn hơn |
| Ai mở session thật? | Caller thông qua factory | Hạ tầng template khi cần |
| Ai đóng session? | Caller hoặc coordinator theo cấu hình raw session | MyBatis-Spring theo ngữ cảnh |
| Chia sẻ object giữa các luồng | Không chia sẻ raw session | Template được thiết kế để dùng chung |
| Commit và rollback | Caller điều phối trong MyBatis JDBC thuần | Transaction manager hoặc cơ chế template quản lý |
| Local cache | Thuộc chính session cụ thể | Thuộc session thật mà lời gọi đang sử dụng |
| Exception SQL | Theo hệ thống exception MyBatis | Thường được dịch sang hệ thống exception Spring phù hợp |

Đây là so sánh mô hình sử dụng thông thường. Raw session có thể dùng transaction factory do framework quản lý, nhưng việc tự mở nó không cung cấp tự động toàn bộ vòng đời mà template điều phối.

## 6. Không commit, rollback hoặc close template bằng tay

Các lời gọi quản lý thủ công như sau không thuộc hợp đồng sử dụng `SqlSessionTemplate`:

```java
template.commit();
template.rollback();
template.close();
```

Template không cho phép caller thực hiện các thao tác đó như trên một raw session; chúng có thể ném `UnsupportedOperationException` theo API của template.

Vì vậy, không bọc template trong `try-with-resources` chỉ vì nó triển khai interface `SqlSession`. Thao tác đóng của resource sẽ đi vào một phương thức mà caller không được dùng theo cách đó.

Ngược lại, một raw session do ứng dụng mở cần được đóng rõ ràng. Việc raw session và template cùng có kiểu interface `SqlSession` không làm quyền sở hữu tài nguyên trở nên giống nhau.

Nếu code muốn dùng cả hai mô hình, hãy thể hiện ranh giới ở cách khởi tạo và injection, không truyền tùy ý một `SqlSession` vào nơi luôn tự commit rồi hy vọng object thực tế có cùng hợp đồng quản lý.

## 7. Mapper lấy từ raw session khác mapper do Spring quản lý

### Mapper gắn với raw session

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    // Dùng mapper trong phạm vi session này.
}
```

Proxy `mapper` gắn với phiên được dùng để tạo nó. Không giữ nó vào singleton service rồi gọi sau khi session đã đóng, và không dùng nó đồng thời từ nhiều luồng như một cách chia sẻ session.

### Mapper được inject qua MyBatis-Spring

```java
public AccountService(AccountMapper accountMapper) {
    this.accountMapper = accountMapper;
}
```

Mapper proxy được Spring đăng ký thường làm việc qua template. Nó có thể được inject vào singleton service vì mỗi lời gọi được điều phối tới session phù hợp.

Độ an toàn này không làm các object tham số mutable trở nên an toàn khi bị nhiều luồng cùng sửa. Phạm vi session và dữ liệu do ứng dụng chia sẻ vẫn là hai vấn đề khác nhau.

## 8. Điều kiện để transaction Spring hoạt động đúng

Cần đồng bộ các thành phần:

- Mapper hoặc template dùng đúng `SqlSessionFactory`.
- Factory được cấu hình cho tích hợp Spring, thường qua `SqlSessionFactoryBean` và transaction factory phù hợp.
- Transaction manager quản lý đúng DataSource liên quan.
- Lời gọi `@Transactional` đi qua cơ chế áp dụng transaction của Spring.
- Chính sách rollback phù hợp loại exception mà nghiệp vụ ném ra.

Một phương thức có `@Transactional` nhưng được gọi nội bộ từ chính object đó có thể không đi qua transaction proxy trong chế độ proxy thông thường. Phương thức private hoặc cách tạo object ngoài Spring cũng có thể không tạo giao dịch như người viết dự tính.

Khi có nhiều DataSource hoặc transaction manager, chỉ có cùng tên bean trong suy nghĩ của caller là chưa đủ. Cấu hình thực tế phải chỉ đúng factory, datasource và transaction manager cho nghiệp vụ.

### Không dùng raw openSession như đường vòng tùy tiện

Tự gọi `sqlSessionFactory.openSession()` trong một service Spring bỏ qua cách template quản lý session. Tùy transaction factory, raw session vẫn có thể lấy connection liên quan đến Spring, nhưng điều đó không làm nó được đồng bộ đầy đủ về session lifecycle, cache và exception translation như đường template.

Nếu không có yêu cầu tích hợp đặc biệt đã được thiết kế, giữ một đường truy cập nhất quán qua mapper được quản lý hoặc template sẽ dễ kiểm thử hơn.

## 9. Khác biệt về xử lý exception

Trong MyBatis thuần, lỗi thường đi qua các exception của MyBatis, chẳng hạn `PersistenceException` bao bọc nguyên nhân bên dưới.

`SqlSessionTemplate` sử dụng cơ chế dịch exception của MyBatis-Spring khi được cấu hình phù hợp. Một số lỗi truy cập dữ liệu được chuyển sang các loại `DataAccessException` của Spring, giúp ứng dụng xử lý thống nhất với những thành phần truy cập dữ liệu khác.

Không suy ra rằng mọi `RuntimeException` đều bị dịch thành một loại lỗi JDBC. Exception nghiệp vụ do code ứng dụng tạo vẫn có ý nghĩa riêng.

Khi viết service, xử lý theo hợp đồng của lớp truy cập dữ liệu đang sử dụng. Đừng phụ thuộc vào việc phải bóc một chuỗi cause cố định nếu cơ chế tích hợp có thể đã dịch exception tại ranh giới.

Việc catch rồi bỏ qua exception cũng có thể làm giao dịch không kết thúc theo kỳ vọng. Phải xem cả trạng thái rollback-only và quy tắc transaction, không chỉ sự có mặt của `@Transactional`.

## 10. Local cache, session scope và nhiều lời gọi

Local cache thuộc session thật. Với raw session, caller nhìn thấy phạm vi đó trực tiếp: các lần đọc trong cùng session có thể dùng local cache theo cấu hình.

Với template:

| Ngữ cảnh | Điều cần hình dung |
| --- | --- |
| Nhiều lời gọi trong cùng transaction phù hợp | Có thể dùng session gắn với transaction đó |
| Các lời gọi không có transaction chung | Thường là các phạm vi session riêng theo lời gọi |
| Hai request đồng thời | Không dùng chung một local cache chỉ vì cùng template bean |
| Nhiều factory | Session và cache local thuộc factory cùng phạm vi tương ứng |

Template không phải cache kết quả toàn cục. Second-level cache có cơ chế và cấu hình riêng; không được suy ra chỉ từ việc session là raw hay do template điều phối.

Nếu kết quả đọc có vẻ cũ, kiểm tra SQL thực sự được gửi, local cache, second-level cache và isolation của giao dịch. Không mặc định thay `DefaultSqlSession` bằng `SqlSessionTemplate` sẽ tự giải quyết mọi vấn đề nhất quán.

## 11. Cursor và lazy loading vẫn cần phạm vi tài nguyên

Một mapper trả `Cursor<T>` có thể chưa đọc hết kết quả khi phương thức Java trả về. Nếu session được giải phóng trước khi caller duyệt cursor, tài nguyên có thể đã đóng.

Trong ứng dụng Spring, cần tiêu thụ cursor khi phạm vi transaction và session phù hợp còn hoạt động. Chỉ gắn `@Transactional` lên một phương thức trả cursor rồi duyệt ở bên ngoài không đảm bảo đúng, vì transaction của phương thức có thể đã kết thúc khi caller bắt đầu duyệt.

Một mẫu ranh giới phù hợp là phương thức transaction tự duyệt và xử lý dữ liệu trước khi trả về. Với lazy loading, cũng cần hiểu dữ liệu con được tải vào thời điểm nào và liệu caller còn ở trong phạm vi cho phép hay không.

Template quản lý tài nguyên giúp ứng dụng ít phải đóng thủ công, nhưng không kéo dài tài nguyên vô hạn cho các object được trả ra ngoài.

## 12. ExecutorType và batch khi dùng template

Có thể tạo template với executor type cụ thể:

```java
SqlSessionTemplate batchTemplate = new SqlSessionTemplate(
        sqlSessionFactory, ExecutorType.BATCH);
```

Trong một transaction đã có session gắn với factory, không nên đổi executor type tùy tiện giữa các lời gọi. MyBatis-Spring kiểm soát tính nhất quán của session đã gắn và có thể từ chối việc đổi executor type giữa phạm vi đó.

Nếu nghiệp vụ cần batch, thiết kế một phạm vi sử dụng executor nhất quán. Khi cần tách đơn vị công việc, phải chọn ranh giới giao dịch có ý nghĩa, không chỉ tạo thêm một template bean để né lỗi.

Batch vẫn có các đặc điểm của MyBatis:

- Lời gọi ghi có thể chỉ xếp statement vào hàng chờ.
- Giá trị đếm ngay không phải kết quả thực thi cuối cùng.
- Lỗi có thể xuất hiện khi flush hoặc commit.
- `flushStatements()` không đồng nghĩa commit transaction.

Template có thể cung cấp API flush để xử lý batch theo thiết kế; điều đó không trao quyền gọi `commit()` hoặc `rollback()` thủ công trên template.

## 13. Luồng bất đồng bộ không tự mang theo transaction

Với mô hình transaction imperative thông thường của Spring, ngữ cảnh transaction gắn với luồng thực thi. Dùng chung một `SqlSessionTemplate` trong một `CompletableFuture` hoặc một tác vụ khác không tự làm tác vụ đó tham gia transaction của luồng gọi.

Template vẫn có thể được gọi an toàn theo hợp đồng dùng chung của nó, nhưng sẽ lấy session theo ngữ cảnh của luồng đang chạy. Nếu công việc nền cần một transaction riêng, đặt ranh giới transaction phù hợp cho công việc đó.

Không truyền raw session hoặc mapper gắn với raw session sang luồng khác để cố giữ transaction. Đó là chia sẻ trạng thái phiên không an toàn, không phải một cơ chế truyền transaction.

## 14. Kiểm thử cần xác nhận hành vi, không chỉ kiểu lớp

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Raw session JDBC ghi rồi commit | Dữ liệu được công bố sau commit |
| Raw session JDBC gặp lỗi | Rollback và đóng tài nguyên đúng |
| Template trong `@Transactional` | Nhiều mapper call cùng thuộc đơn vị công việc mong đợi |
| Lần ghi thứ hai thất bại | Lần ghi thứ nhất không bị giữ lại ngoài hợp đồng |
| Template không có transaction bao quanh | Không mặc định hai lời gọi được rollback cùng nhau |
| Mapper inject vào singleton service | Không giữ một raw session cố định cho mọi request |
| Batch template | Executor nhất quán và lỗi được xử lý tại flush/commit |
| Cursor | Dữ liệu được tiêu thụ trước khi session cần thiết bị giải phóng |
| Công việc ở luồng khác | Có ranh giới giao dịch riêng hoặc thiết kế điều phối rõ |

Để kiểm thử commit hoặc rollback, quan sát dữ liệu từ một kết nối hay transaction có phạm vi phù hợp. Các bài test tự động được bao trong transaction của test framework có thể che việc service thực tế không tạo transaction như dự định; cần chọn cấu hình test phản ánh câu hỏi đang kiểm chứng.

Với pool, theo dõi handle được mượn và trả, không chỉ số connection vật lý còn mở. Một pool giữ connection vật lý sau khi session kết thúc là hành vi tái sử dụng bình thường.

## 15. Lựa chọn theo môi trường quản lý

| Môi trường | Cách sử dụng thường phù hợp |
| --- | --- |
| Chương trình MyBatis thuần hoặc công cụ dòng lệnh | Mở raw session trong phạm vi ngắn, tự hoàn thành transaction và đóng |
| Ứng dụng MyBatis-Spring | Mapper được quản lý hoặc SqlSessionTemplate |
| Service Spring gồm nhiều statement | Transaction ở tầng service, mapper tham gia qua tích hợp |
| Tác vụ batch | Chọn executor cùng transaction rõ ràng theo cơ chế đang dùng |
| Tích hợp đặc thù với coordinator bên ngoài | Thiết kế transaction factory và ownership trước, kiểm thử vòng đời đầy đủ |

Không cần thay mọi chỗ dùng API session bằng Mapper interface để có giao dịch Spring; template cũng hỗ trợ các thao tác statement trực tiếp. Điều cần nhất quán là bên sở hữu session và transaction.

## 16. Những điểm cần nhớ

`DefaultSqlSession` là một phiên thực tế có trạng thái và không dùng chung giữa nhiều luồng. `SqlSessionTemplate` là lớp điều phối của MyBatis-Spring, có thể dùng chung để lấy session phù hợp với ngữ cảnh.

Với raw session, caller quản lý phạm vi tài nguyên theo transaction factory đang dùng. Với template, để Spring và MyBatis-Spring quản lý commit, rollback và đóng phiên. Ranh giới `@Transactional`, cấu hình DataSource/factory và cách gọi qua proxy mới quyết định các statement có cùng một đơn vị công việc hay không.