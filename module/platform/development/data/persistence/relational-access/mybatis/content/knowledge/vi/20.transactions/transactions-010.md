# Phân biệt quản lý JDBC, MANAGED và giao dịch Spring

MyBatis có thể thực thi cùng một câu UPDATE trong nhiều môi trường quản lý transaction khác nhau. Điều thay đổi không phải SQL, mà là ai sở hữu connection, ai quyết định commit hoặc rollback, và ai kết thúc phạm vi tài nguyên.

Ba tên dễ bị nhầm là `JdbcTransactionFactory`, `ManagedTransactionFactory` và `SpringManagedTransactionFactory`. Chúng không phải ba cách viết khác nhau của cùng một cơ chế. Đặc biệt, `MANAGED` trong cấu hình MyBatis không có nghĩa tự động tham gia transaction Spring.

Bài học tập trung vào quyền sở hữu và cách chọn cấu hình theo môi trường. Các ví dụ JDBC là MyBatis độc lập; các ví dụ Spring sử dụng MyBatis-Spring và một DataSource được quản lý phù hợp.

## 1. Bắt đầu từ ba câu hỏi về quyền sở hữu

Trước khi nhìn annotation hoặc XML, xác định:

1. Ai lấy và quản lý connection cho đơn vị công việc?
2. Ai có quyền hoàn thành transaction bằng commit hoặc rollback?
3. Ai đóng handle connection hoặc trả nó về pool?

Một thiết kế đúng phải trả lời nhất quán cả ba câu hỏi. Nếu MyBatis và một framework cùng tưởng mình là chủ sở hữu commit, giao dịch có thể bị hoàn thành quá sớm. Nếu cả hai cùng nghĩ bên còn lại sẽ commit, thay đổi có thể không được lưu.

```mermaid
flowchart TD
    A[Môi trường chạy] --> B{Ai điều phối transaction?}
    B -->|Ứng dụng MyBatis thuần| C[JDBC transaction]
    B -->|Container hoặc coordinator ngoài| D[MANAGED theo hợp đồng tích hợp]
    B -->|Spring| E[MyBatis-Spring và SpringManagedTransactionFactory]
    C --> F[Ứng dụng hoàn thành session transaction]
    D --> G[Coordinator ngoài hoàn thành transaction]
    E --> H[Spring transaction manager hoàn thành transaction]
```

## 2. Bảng so sánh tổng quan

| Khía cạnh | JDBC | MANAGED | Tích hợp Spring |
| --- | --- | --- | --- |
| TransactionFactory điển hình | `JdbcTransactionFactory` | `ManagedTransactionFactory` | `SpringManagedTransactionFactory` |
| Bên quyết định commit/rollback | Ứng dụng qua raw SqlSession trong cấu hình JDBC | Coordinator bên ngoài | Transaction manager của Spring |
| Hành vi commit/rollback của transaction MyBatis | Có thể gọi JDBC theo trạng thái cần thiết | Không tự commit hoặc rollback JDBC | Nhường quyền khi connection thuộc transaction Spring; xử lý theo cơ chế tích hợp |
| Cách dùng session thường gặp | Tự mở và đóng trong đơn vị công việc | Theo hợp đồng của môi trường managed | Mapper được quản lý hoặc SqlSessionTemplate |
| Đóng connection | Theo transaction JDBC và wrapper/pool | Có chính sách `closeConnection`, mặc định cần chú ý | Qua cơ chế tài nguyên Spring, không đóng sớm connection đang tham gia transaction |
| Có tự tạo coordinator ngoài không? | Không | Không | Cần transaction manager và cấu hình Spring phù hợp |

Bảng mô tả mô hình sử dụng, không nói rằng đổi tên transaction factory là đủ để chuyển kiến trúc. DataSource, session lifecycle và coordinator phải đi cùng một hợp đồng.

## 3. JDBC: MyBatis điều khiển local JDBC transaction

Lớp:

```java
org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory
```

Cấu hình XML bên trong environment:

```xml
<transactionManager type="JDBC"/>
```

Hoặc Java:

```java
Environment environment = new Environment(
        "standalone",
        new JdbcTransactionFactory(),
        dataSource);
```

Trong MyBatis độc lập, ứng dụng thường mở một session không auto-commit rồi tự hoàn thành đơn vị công việc:

```java
try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        AccountMapper mapper = session.getMapper(AccountMapper.class);
        mapper.rename(10L, "An Nguyễn");
        mapper.rename(20L, "Bình Trần");
        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

Các import cốt lõi thuộc `org.apache.ibatis.session`, `org.apache.ibatis.mapping` và `org.apache.ibatis.transaction.jdbc` theo lớp sử dụng.

Với cấu hình này, `session.commit()` và `session.rollback()` tham gia đường điều khiển JDBC transaction của MyBatis. Connection được lấy từ DataSource khi cần và được giải phóng theo cơ chế transaction cùng wrapper của DataSource.

Nếu DataSource là pool, đóng handle thường trả tài nguyên về pool thay vì đóng socket vật lý. Vòng đời pool vẫn thuộc ứng dụng hoặc hạ tầng quản lý nó.

### Auto-commit vẫn phải được chọn đúng

`openSession(true)` tạo cách thực thi mà các statement hoàn tất theo auto-commit của connection. Nếu hai câu ghi phải thành công cùng nhau, không thể dùng rollback ở cuối để hủy một statement đã auto-commit từ trước.

Trong JDBC thuần, `openSession(false)` thể hiện rõ yêu cầu gom các statement vào transaction được ứng dụng hoàn thành. Điều kiện thành công còn phải được kiểm tra; một UPDATE trả 0 hàng không tự trở thành exception nghiệp vụ.

## 4. MANAGED: MyBatis nhường commit và rollback cho bên ngoài

Lớp:

```java
org.apache.ibatis.transaction.managed.ManagedTransactionFactory
```

Cấu hình XML:

```xml
<transactionManager type="MANAGED"/>
```

Điểm cốt lõi: transaction MANAGED của MyBatis không tự commit hoặc rollback JDBC. Nó giả định có một cơ chế bên ngoài chịu trách nhiệm đó, chẳng hạn container hoặc coordinator đã được tích hợp phù hợp.

Vì vậy, đoạn sau không trở thành một transaction local đầy đủ chỉ nhờ tên MANAGED:

```java
SqlSession session = factoryUsingManaged.openSession(false);
// Gọi các statement.
session.commit();
```

Lời gọi commit trên session không buộc transaction MANAGED thực hiện JDBC commit thay coordinator. Đồng thời, không nên dùng `openSession(false)` để mặc định MyBatis sẽ áp đặt trạng thái auto-commit như ở JDBC transaction factory; ownership và trạng thái connection phải do môi trường managed thiết lập đúng.

### MANAGED không tạo ra JTA hoặc container transaction

Nó là cách MyBatis tham gia theo một hợp đồng quản lý bên ngoài, không phải chính coordinator. Nếu không có coordinator thật, có thể gặp các hành vi không mong muốn:

- Connection vẫn auto-commit, nên các statement được lưu riêng lẻ.
- Connection không auto-commit nhưng không có bên hoàn thành đúng transaction.
- Việc đóng tài nguyên kết thúc thay đổi khác với kỳ vọng của nghiệp vụ.

Phải kiểm chứng đường tích hợp thực tế, không chỉ việc XML parse thành công.

## 5. MANAGED vẫn cần cấu hình ownership khi đóng connection

Một hiểu nhầm phổ biến là “MANAGED không commit nên cũng không bao giờ đóng connection”. Thực tế có thuộc tính `closeConnection` điều khiển hành vi này, và mặc định cần được đánh giá theo hợp đồng của môi trường.

Nếu coordinator bên ngoài giữ quyền đóng connection, cấu hình có thể cần:

```xml
<transactionManager type="MANAGED">
    <property name="closeConnection" value="false"/>
</transactionManager>
```

Đây là một phần của hợp đồng tích hợp, không phải cấu hình chung để áp dụng cho mọi ứng dụng. Nếu không bên nào giải phóng tài nguyên, việc tắt đóng có thể tạo rò rỉ.

Cần ghi rõ ai lấy handle, ai hoàn thành transaction và ai giải phóng nó. Chỉ sửa `closeConnection` để một lỗi tạm biến mất mà không xác định quyền commit vẫn để lại thiết kế không rõ ràng.

## 6. SpringManagedTransactionFactory là một lớp khác

Lớp:

```java
org.mybatis.spring.transaction.SpringManagedTransactionFactory
```

Nó thuộc MyBatis-Spring, khác với `ManagedTransactionFactory` trong MyBatis core.

Tích hợp Spring sử dụng cơ chế tài nguyên của Spring để lấy connection thích hợp. Khi connection đã thuộc transaction Spring, phần transaction của MyBatis không tự commit hoặc rollback JDBC thay transaction manager. Việc giải phóng cũng đi qua cơ chế biết connection đang được gắn với transaction hay không.

Vai trò này đi cùng:

- `SqlSessionFactoryBean` hoặc cấu hình tích hợp tương đương.
- `SqlSessionTemplate` và mapper proxy do MyBatis-Spring quản lý.
- Transaction manager của Spring.
- DataSource phù hợp cho các thành phần đó.

Không thay `SpringManagedTransactionFactory` bằng `ManagedTransactionFactory` chỉ vì cả hai cùng có từ Managed. Cơ chế đồng bộ với Spring không được suy ra từ tên gần giống nhau.

## 7. Ví dụ cấu hình Java cho Spring

Ví dụ sau dành cho cấu hình thủ công có một DataSource. Ứng dụng Spring Boot đã có auto-configuration phù hợp không cần khai báo trùng các bean này.

```java
@Configuration
@EnableTransactionManagement
@MapperScan("com.example.account")
public class PersistenceConfig {

    @Bean
    public SqlSessionFactory sqlSessionFactory(DataSource dataSource)
            throws Exception {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);
        factoryBean.setTransactionFactory(new SpringManagedTransactionFactory());
        return factoryBean.getObject();
    }

    @Bean
    public PlatformTransactionManager transactionManager(DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Các import:

```java
import javax.sql.DataSource;
import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.annotation.MapperScan;
import org.mybatis.spring.transaction.SpringManagedTransactionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;
```

`SqlSessionFactoryBean` có cơ chế mặc định phù hợp với Spring; đoạn code đặt transaction factory tường minh để thể hiện vai trò của nó trong bài học.

Ví dụ giả định mapper dùng annotation hoặc đã được tải qua các tài nguyên phù hợp. Nếu dùng XML ở vị trí riêng, cần cấu hình mapper resources tương ứng.

Transaction manager và factory phải gắn với nguồn dữ liệu phù hợp. Khi có nhiều DataSource, dùng cấu hình và qualifier rõ ràng; không dựa vào một giả định rằng mọi bean tự chọn đúng nguồn.

## 8. Service Spring không gọi commit hoặc close template

Mapper ví dụ:

```java
public interface AccountMapper {
    @Update("""
        UPDATE app_account
        SET display_name = #{name}
        WHERE id = #{id}
        """)
    int rename(@Param("id") Long id, @Param("name") String name);
}
```

Service:

```java
@Service
public class AccountService {
    private final AccountMapper accountMapper;

    public AccountService(AccountMapper accountMapper) {
        this.accountMapper = accountMapper;
    }

    @Transactional
    public void renameTwo(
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

Mapper dùng annotation MyBatis; `@Service` và `@Transactional` thuộc Spring. Ví dụ giả định hợp đồng số hàng tác động của UPDATE đã phù hợp với driver và dữ liệu thử nghiệm.

Caller không gọi `commit`, `rollback` hoặc `close` trên `SqlSessionTemplate`. Các thao tác đó không phải quyền quản lý thủ công được template cho phép như raw session; chúng có thể ném `UnsupportedOperationException`.

Một lời gọi service tham gia transaction hiện có có thể chưa là ranh giới commit ngoài cùng. Quyết định commit xảy ra tại điểm hoàn thành transaction tương ứng của Spring, không nhất thiết ngay khi một method bên trong vừa chạy xong.

## 9. Có template chưa có nghĩa có một transaction nghiệp vụ chung

Nếu không có transaction Spring phù hợp bao quanh, template vẫn quản lý tài nguyên cho từng lời gọi. Hai mapper call liên tiếp không tự trở thành một đơn vị atomic chỉ vì chúng nằm trong cùng một service class.

Cần xác nhận:

- Lời gọi `@Transactional` đi qua cơ chế proxy hoặc cơ chế transaction đã cấu hình.
- Không bị self-invocation bỏ qua transaction trong chế độ proxy thông thường.
- Transaction manager được chọn đúng khi có nhiều manager.
- Exception thất bại phù hợp chính sách rollback.

Mặc định thông thường của Spring rollback với `RuntimeException` và `Error`. Checked exception có thể cần quy tắc `rollbackFor` phù hợp. Bắt exception rồi tiếp tục không tự làm một transaction đã rollback-only trở lại trạng thái hợp lệ.

Với transaction imperative, ngữ cảnh còn thường gắn với luồng. Gửi công việc sang một luồng khác không tự truyền transaction chỉ vì cùng dùng mapper bean hoặc template.

## 10. Không phối hợp hai chủ sở hữu transaction tùy tiện

Các kiểu phối hợp có vấn đề:

| Cách làm | Vấn đề |
| --- | --- |
| Spring đang quản lý nhưng code tự `connection.commit()` | Có thể hoàn thành DB transaction trước ranh giới Spring mong muốn |
| Dùng MANAGED trong chương trình độc lập mà không có coordinator | Không có hợp đồng hoàn thành transaction đúng |
| Tự mở raw session trong service rồi mặc định nó được template quản lý | Bỏ qua vòng đời session và cơ chế đồng bộ tương ứng |
| Repository con tự mở session và commit | Bước sau của service không rollback được phần đã commit |
| Hai local transaction manager cho hai DB nhưng coi là một transaction | Không có atomicity phân tán chỉ từ việc gọi cùng service |

Một raw session dùng transaction factory của Spring có thể lấy connection đang gắn với Spring tùy cấu hình, nhưng điều đó không biến raw session thành session được template đồng bộ đầy đủ. Không chọn đường vòng đó nếu không có yêu cầu tích hợp cụ thể và kiểm thử ownership rõ ràng.

## 11. Isolation, timeout và read-only thuộc bên điều phối phù hợp

Trong JDBC thuần, ứng dụng có thể chọn overload mở session theo isolation, đồng thời cấu hình các thuộc tính statement cần thiết.

Trong Spring, các thuộc tính transaction thường được khai báo tại ranh giới Spring phù hợp. Nếu tham gia một transaction đã tồn tại, không nên mặc định một lựa chọn ở lời gọi bên trong tự thay đổi isolation của toàn bộ giao dịch đó.

`readOnly` cũng không phải một phép thay đổi câu SQL thành bất biến hoặc một cơ chế thay thế quyền ghi của DB. Hành vi cụ thể phụ thuộc transaction manager, driver và cơ sở dữ liệu.

Statement timeout khác timeout giao dịch và khác thời gian chờ lấy connection. Chọn đúng tầng thay vì thêm một cấu hình rồi cho rằng mọi giai đoạn của request đều chịu cùng giới hạn.

## 12. Connection được cung cấp không tự quyết định ownership

API:

```java
sqlSessionFactory.openSession(connection);
```

chỉ nói caller cung cấp connection. Transaction factory trong cấu hình vẫn quyết định những phần quan trọng của commit, rollback và close.

| Factory | Điều cần nhớ với connection cung cấp |
| --- | --- |
| JDBC | Session có thể commit, rollback và đóng cả handle do caller truyền vào |
| MANAGED | Commit/rollback nhường bên ngoài, close chịu chính sách tương ứng |
| Spring managed | Phải theo hợp đồng tài nguyên và transaction Spring, không tự suy ra từ việc có handle |

Nếu connection còn được một thành phần khác sử dụng, phải làm rõ vòng đời trước khi truyền nó. Không áp dụng quy tắc đơn giản rằng MyBatis chỉ đóng connection tự lấy từ DataSource.

Nếu raw JDBC thực hiện thay đổi ngoài các statement mà MyBatis quan sát, còn phải đánh giá dirty tracking và cách hoàn thành transaction. Không dùng các biến thể force commit để vá một thiết kế có hai bên cùng làm chủ.

## 13. Kiểm thử cùng một nghiệp vụ dưới đúng cơ chế quản lý

Một thử nghiệm dễ quan sát là hai lần cập nhật: lần đầu thành công, lần sau được làm thất bại có chủ đích.

| Môi trường | Điều phải thể hiện trong kiểm thử |
| --- | --- |
| JDBC độc lập | Cùng session, không auto-commit, rollback rõ trên thất bại |
| MANAGED | Coordinator thật mở/kết thúc transaction; MyBatis không bị coi là bên commit |
| Spring | Service đi qua proxy, mapper tham gia đúng datasource và transaction manager |

Sau thất bại, đọc từ một connection hoặc transaction quan sát phù hợp để xác nhận thay đổi đầu không được giữ lại.

Các kiểm tra bổ sung:

- Handle connection được giải phóng đúng ở cả đường thành công và đường lỗi.
- Với pool, phân biệt trả handle logic với đóng connection vật lý.
- Session không bị dùng lại qua nhiều luồng hoặc sau khi kết thúc.
- Lỗi checked và unchecked đi theo chính sách rollback đã chọn.
- Một mapper call không có transaction bao quanh không bị hiểu nhầm là atomic cùng các call khác.
- Batch đã flush nhưng chưa commit vẫn được điều phối đúng khi bước sau lỗi.
- Cache và object Java sau rollback không bị hiểu nhầm là dữ liệu đã commit.

Chỉ kiểm tra tên class transaction factory hoặc sự tồn tại của `@Transactional` là chưa đủ. Kết quả dữ liệu, vòng đời connection và đường gọi thực tế mới chứng minh cơ chế đang làm việc như dự tính.

## 14. Chọn cơ chế theo môi trường

| Tình huống | Hướng cấu hình cần cân nhắc |
| --- | --- |
| Chương trình MyBatis thuần, một DB local transaction | JDBC, ứng dụng điều phối session và transaction |
| Container/coordinator ngoài đã có hợp đồng transaction rõ | MANAGED nếu đó là cơ chế tích hợp phù hợp của môi trường |
| Ứng dụng Spring hoặc Spring Boot dùng MyBatis-Spring | Factory/template/transaction manager tích hợp Spring |
| Nhiều nguồn dữ liệu cần atomicity chung | Đánh giá cơ chế điều phối thích hợp, không suy ra từ một local factory |
| Code legacy cấp sẵn connection | Xác định ownership và coordinator trước khi chọn factory |

Không chọn MANAGED chỉ để tránh viết commit, và không chọn JDBC trong một môi trường framework đang nắm quyền commit nếu chưa đánh giá việc tích hợp. Tên cấu hình phải phản ánh bên quản lý thật sự.

## 15. Những điểm cần nhớ

JDBC giao cho ứng dụng MyBatis thuần điều phối local transaction qua session. MANAGED nhường commit và rollback cho coordinator bên ngoài nhưng vẫn có chính sách đóng connection cần cấu hình đúng. Tích hợp Spring dùng `SpringManagedTransactionFactory` cùng hạ tầng session và transaction của MyBatis-Spring.

Hãy chọn một bên sở hữu ranh giới transaction, để DataSource, factory, session lifecycle và cách gọi cùng theo hợp đồng đó. Kiểm thử thất bại ở giữa nhiều statement sẽ cho biết ownership có đúng hay không rõ hơn việc chỉ nhìn tên XML hoặc annotation.