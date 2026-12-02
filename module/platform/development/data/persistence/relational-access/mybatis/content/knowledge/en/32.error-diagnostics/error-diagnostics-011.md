# Thiếu commit hoặc cấu hình sai transaction manager

Một lệnh `INSERT` chạy không báo lỗi chưa đủ để kết luận dữ liệu đã được commit. Số dòng tác động chỉ cho biết kết quả của câu lệnh trong giao dịch hiện tại; việc lưu bền vững còn phụ thuộc ai sở hữu giao dịch, ranh giới commit và kết quả cuối cùng của toàn bộ giao dịch đó.

Trong MyBatis thuần, ứng dụng thường chủ động gọi `SqlSession.commit()` khi dùng session không tự động commit. Khi tích hợp MyBatis với Spring, transaction manager của Spring thường sở hữu commit và rollback; thêm lời gọi commit thủ công không phải cách sửa đúng. Nếu transaction manager quản lý sai datasource, phương thức trông như có giao dịch nhưng các thao tác Mapper cần bảo vệ lại không nằm trong giao dịch đó.

Bài này hướng dẫn phân biệt thiếu commit, rollback ngoài dự kiến và sai liên kết transaction manager trong ứng dụng Java sử dụng MyBatis.

## 1. Trước hết xác định ai sở hữu giao dịch

Có ba mô hình cần phân biệt:

| Mô hình | Thành phần sở hữu ranh giới giao dịch | Cách hoàn tất thông thường |
| --- | --- | --- |
| MyBatis thuần, session không auto-commit | Mã ứng dụng sử dụng `SqlSession` | `commit()` khi thành công, `rollback()` khi thất bại |
| MyBatis thuần, session auto-commit | JDBC connection theo chế độ auto-commit | Các statement được hoàn tất theo chế độ JDBC; không tạo một giao dịch nhiều bước như session thủ công |
| MyBatis Spring qua Mapper/`SqlSessionTemplate` | Giao dịch Spring khi có ranh giới giao dịch phù hợp | Transaction manager commit hoặc rollback khi kết thúc ranh giới |

Ngoài ra, môi trường container hoặc JTA có thể sở hữu giao dịch. Trong trường hợp đó, phải theo mô hình quản lý của môi trường; không suy ra mọi `SqlSession` đều tự quản lý commit theo cùng một cách.

Một quy tắc điều tra hữu ích là viết rõ:

```text
Lời gọi nghiệp vụ
    -> Mapper / SqlSession nào?
    -> SqlSessionFactory nào?
    -> DataSource nào?
    -> Transaction manager nào sở hữu connection đó?
    -> Commit hoặc rollback ở thời điểm nào?
```

Nếu chưa trả lời được chuỗi này, việc đổi `autoCommit`, thêm `@Transactional` hay gọi commit ở nhiều chỗ thường chỉ làm hành vi khó quan sát hơn.

## 2. Các biểu hiện dễ bị gom nhầm thành thiếu commit

| Biểu hiện | Hướng kiểm tra |
| --- | --- |
| MyBatis thuần báo cập nhật một dòng, mở session khác không thấy | Chưa commit, đã rollback khi đóng, hoặc đang đọc sai database/schema |
| Spring method trả về bình thường nhưng một bước trước vẫn bị rollback | Giao dịch bị đánh dấu rollback-only, exception đã bị bắt hoặc ranh giới ngoài rollback |
| Bước một vẫn lưu khi bước hai thất bại | Không có giao dịch chung, giao dịch tách biệt hoặc dùng sai transaction manager |
| Trong kiểm thử thấy dữ liệu, sau kiểm thử không thấy | Kiểm thử giao dịch có thể tự rollback theo cấu hình framework |
| Đọc ngay từ cùng session thấy dữ liệu nhưng client khác không thấy | Chưa commit hoặc client khác đang đọc snapshot/replica khác |
| Có `@Transactional` nhưng log cho thấy session không gắn giao dịch | Annotation chưa được áp dụng, sai proxy, thread khác hoặc sai tài nguyên quản lý |
| Dữ liệu không đổi nhưng không có exception | `UPDATE` có thể tác động `0` dòng; chưa chắc liên quan commit |
| Đã commit nhưng màn hình vẫn hiển thị bản cũ | Read replica, cache, transaction đọc cũ hoặc ứng dụng đang trỏ môi trường khác |

Đừng dùng duy nhất một câu `SELECT` trên cùng connection làm bằng chứng commit. Một giao dịch thường nhìn thấy thay đổi do chính nó thực hiện trước khi commit.

## 3. MyBatis thuần: hoàn tất giao dịch đúng vòng đời session

### 3.1. `openSession()` không mặc định tự commit

Trong cách dùng thông thường với MyBatis tự quản lý giao dịch JDBC, `openSession()` tạo session không tự động commit. Một mẫu sử dụng rõ ràng:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    try {
        OrderMapper orders = session.getMapper(OrderMapper.class);
        OrderAuditMapper audit =
            session.getMapper(OrderAuditMapper.class);

        int affected = orders.insert(orderId, orderCode);
        if (affected != 1) {
            throw new IllegalStateException(
                "Expected one inserted order"
            );
        }

        audit.insertCreated(orderId);
        session.commit();
    } catch (RuntimeException | Error failure) {
        try {
            session.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

Ví dụ giả định hai Mapper và bảng tương ứng sử dụng cùng session và cùng database. Nếu ứng dụng có các checked exception trong khối nghiệp vụ, phải thiết kế đường rollback và khai báo ngoại lệ phù hợp cho chúng.

Các điểm cần giữ:

- Chỉ commit sau khi toàn bộ đơn vị công việc thành công.
- Khi một bước thất bại, rollback đơn vị công việc trước khi kết thúc.
- Đóng session để giải phóng tài nguyên dù thành công hay thất bại.
- Không chia sẻ một `SqlSession` thông thường cho nhiều thread.

Đóng session không thay cho commit. Với session có thay đổi chưa hoàn tất, vòng đời thông thường của MyBatis sẽ không coi việc đóng là một yêu cầu lưu thành công; thay đổi có thể bị rollback khi giải phóng session.

### 3.2. `openSession(true)` có hợp đồng khác

```java
try (SqlSession session = sqlSessionFactory.openSession(true)) {
    session.getMapper(OrderMapper.class)
        .insert(orderId, orderCode);
}
```

Chế độ này bật auto-commit cho session theo mô hình JDBC tương ứng. Nó có thể phù hợp với thao tác độc lập, nhưng không cung cấp tính nguyên tử cho hai statement nghiệp vụ liên tiếp như một giao dịch thủ công.

Nếu statement đầu đã được auto-commit rồi statement sau thất bại, gọi rollback sau đó không hoàn tác statement đầu như thể chúng cùng một giao dịch.

Không bật auto-commit như cách chữa chung cho hiện tượng dữ liệu không lưu. Trước tiên phải quyết định đơn vị công việc cần bao gồm những thao tác nào.

### 3.3. Kiểm tra loại transaction trong cấu hình MyBatis thuần

Ví dụ quản lý JDBC trực tiếp:

```xml
<environment id="local">
  <transactionManager type="JDBC"/>
  <dataSource type="POOLED">
    <!-- Các thuộc tính kết nối của môi trường. -->
  </dataSource>
</environment>
```

`JDBC` và `MANAGED` không có cùng trách nhiệm. `MANAGED` được dùng khi môi trường bên ngoài quản lý giao dịch; các lời gọi commit/rollback của MyBatis không đóng vai trò tự hoàn tất giao dịch như khi MyBatis quản lý JDBC trực tiếp.

Nếu ứng dụng Java độc lập không có thành phần bên ngoài hoàn tất giao dịch nhưng lại cấu hình theo mô hình managed, thêm `session.commit()` có thể không tạo tác dụng mong đợi. Cần sửa mô hình quản lý, không chỉ thêm lời gọi API.

Khi dùng connection được cấp từ bên ngoài, cũng phải xác định rõ bên nào sở hữu connection, auto-commit và vòng đời giao dịch. Tránh hai tầng cùng tự ý commit một connection.

## 4. MyBatis Spring: đặt giao dịch ở ranh giới nghiệp vụ

Với Mapper do MyBatis Spring quản lý, dùng giao dịch Spring cho một đơn vị công việc gồm nhiều thao tác:

```java
package com.example.order;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderMapper orderMapper;
    private final OrderAuditMapper auditMapper;

    public OrderService(
            OrderMapper orderMapper,
            OrderAuditMapper auditMapper) {
        this.orderMapper = orderMapper;
        this.auditMapper = auditMapper;
    }

    @Transactional(transactionManager = "ordersTransactionManager")
    public void create(long orderId, String orderCode) {
        int affected = orderMapper.insert(orderId, orderCode);
        if (affected != 1) {
            throw new IllegalStateException(
                "Expected one inserted order"
            );
        }
        auditMapper.insertCreated(orderId);
    }
}
```

Ở đây cả hai Mapper phải được liên kết với factory sử dụng datasource mà `ordersTransactionManager` quản lý. Lời gọi tới `create` đi qua bean Spring có cơ chế giao dịch được kích hoạt.

Nếu bước ghi audit ném lỗi làm giao dịch rollback, bản ghi order cũng phải rollback trong mô hình giao dịch chung này. Đó là điều cần kiểm thử, không chỉ việc hai lời gọi đều không báo lỗi trong trường hợp thuận lợi.

### Không commit thủ công qua `SqlSessionTemplate`

`SqlSessionTemplate` quản lý session theo ngữ cảnh Spring. Các thao tác commit, rollback và đóng session do người dùng tự gọi không phải giao thức sử dụng được hỗ trợ theo cách session thủ công; chúng có thể bị từ chối.

Không inject thêm raw `SqlSession` hoặc tự mở session khác chỉ để gọi commit sau khi Mapper Spring đã thực hiện thao tác. Việc đó có thể tạo ra một vòng đời session khác và không hoàn tất đúng đơn vị công việc đang điều tra.

### Gọi Mapper ngoài giao dịch Spring có nghĩa gì?

Trong tích hợp chuẩn qua `SqlSessionTemplate`, lời gọi Mapper ngoài một giao dịch Spring được quản lý bằng session cho lần gọi đó; thay đổi được commit khi lần gọi hoàn tất thành công. Vì vậy, thiếu `@Transactional` trong mô hình này thường thể hiện thành việc nhiều lần gọi không rollback cùng nhau, thay vì mọi câu ghi đều không được lưu.

Đây là điểm khác với việc mở `SqlSession` thủ công không auto-commit rồi quên gọi commit. Cần xác định đúng mô hình trước khi dùng kết luận từ mô hình còn lại.

## 5. Transaction manager và factory phải quản lý cùng tài nguyên

Với một database JDBC cục bộ, cấu hình thường dùng `DataSourceTransactionManager` hoặc `JdbcTransactionManager` phù hợp với phiên bản Spring của dự án.

Nguyên tắc quan trọng:

```text
OrderMapper
    -> ordersSqlSessionFactory
        -> ordersDataSource

ordersTransactionManager
    -> ordersDataSource
```

Nên sử dụng cùng bean datasource cho factory và transaction manager. Hai pool khác nhau cùng trỏ một URL database vẫn là hai nguồn connection khác nhau; việc chúng có cùng URL không làm các connection tự thuộc cùng một giao dịch cục bộ.

### Ví dụ cấu hình một nhóm Mapper

Ví dụ dưới đây giả định bean `ordersDataSource` đã được cấu hình và ứng dụng đã bật hạ tầng giao dịch Spring:

```java
package com.example.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@MapperScan(
    basePackages = "com.example.order",
    sqlSessionFactoryRef = "ordersSqlSessionFactory"
)
public class OrdersPersistenceConfig {
    @Bean("ordersSqlSessionFactory")
    public SqlSessionFactory ordersSqlSessionFactory(
            @Qualifier("ordersDataSource") DataSource dataSource)
            throws Exception {
        SqlSessionFactoryBean factory = new SqlSessionFactoryBean();
        factory.setDataSource(dataSource);
        factory.setMapperLocations(
            new PathMatchingResourcePatternResolver().getResources(
                "classpath*:/mappers/orders/**/*.xml"
            )
        );
        return factory.getObject();
    }

    @Bean("ordersTransactionManager")
    public PlatformTransactionManager ordersTransactionManager(
            @Qualifier("ordersDataSource") DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

`SqlSessionFactoryBean` trong tích hợp MyBatis Spring sử dụng cơ chế giao dịch phù hợp để làm việc với Spring theo cấu hình mặc định của thành phần này. Nếu dự án đã tùy chỉnh transaction factory, phải kiểm tra tùy chỉnh đó có còn tương thích với giao dịch Spring không.

Không sao chép nguyên cấu hình thủ công vào một ứng dụng đã được Starter cấu hình đúng chỉ để thử chữa lỗi. Trước tiên xem bean nào đang được dùng, rồi chỉnh đúng bean hoặc cấu hình hiện có.

### Nếu có JPA hoặc JTA trong cùng ứng dụng

Không kết luận một transaction manager sai chỉ vì tên lớp không phải `DataSourceTransactionManager`. Một số cấu hình JPA có thể phối hợp truy cập JDBC trên cùng datasource; JTA phục vụ một mô hình quản lý khác.

Điều cần chứng minh là transaction manager thực tế có quản lý đúng tài nguyên và connection mà MyBatis sử dụng hay không. Với MyBatis truy cập JDBC cục bộ, một cấu hình JDBC transaction manager rõ ràng thường giúp quan hệ này dễ kiểm tra hơn.

## 6. Vì sao `@Transactional` có mặt nhưng không tạo giao dịch mong đợi?

### 6.1. Đối tượng không do Spring quản lý

```java
OrderService service = new OrderService(orderMapper, auditMapper);
service.create(orderId, orderCode);
```

Tạo đối tượng bằng `new` như trên không tự đưa nó qua proxy giao dịch của Spring. Annotation là metadata cần hạ tầng đọc và áp dụng, không phải một lời gọi commit được chèn trực tiếp vào thân method.

Dùng bean do Spring quản lý qua cơ chế injection của ứng dụng.

### 6.2. Tự gọi method trong cùng đối tượng

Trong cơ chế giao dịch dựa trên proxy thông thường:

```java
public void importOne(long id, String code) {
    create(id, code);
}

@Transactional(transactionManager = "ordersTransactionManager")
public void create(long id, String code) {
    // Nhiều thao tác Mapper.
}
```

Nếu `importOne` không có giao dịch ngoài và được gọi qua bean, lời gọi nội bộ tới `create` không đi lại qua proxy. Annotation trên `create` vì thế không tự mở giao dịch như một lời gọi từ bean bên ngoài.

Nếu đã có giao dịch ở method ngoài, lời gọi nội bộ có thể vẫn chạy trong giao dịch ngoài đó; vấn đề là các thuộc tính riêng trên method bên trong không được áp dụng qua một lần chặn proxy mới.

Cách sửa thường là đặt ranh giới giao dịch ở method nghiệp vụ được gọi từ bên ngoài hoặc tách thao tác có ranh giới riêng thành một bean khác. Không cần tự thêm commit vào Mapper.

### 6.3. Method không được cơ chế proxy hiện tại chặn

Khả năng áp dụng annotation còn phụ thuộc loại proxy, visibility và cấu trúc lớp. Một lựa chọn dễ kiểm chứng là đặt `@Transactional` trên một public method của service và gọi qua bean từ thành phần khác.

Nếu dự án dùng AspectJ hoặc cơ chế khác, kiểm tra theo mô hình đó thay vì áp dụng nguyên kết luận về self-invocation của proxy thông thường.

### 6.4. Công việc chuyển sang thread khác

```java
@Transactional
public void createAsync() {
    executor.execute(() -> orderMapper.insert(orderId, orderCode));
}
```

Giao dịch gắn với thread gọi không tự đi theo công việc vừa được đưa vào một thread mới. Khi method ngoài kết thúc, công việc bên trong thậm chí có thể chưa chạy xong.

Thiết kế ranh giới giao dịch cho chính công việc chạy bất đồng bộ, qua thành phần được quản lý thích hợp, và xử lý kết quả/thất bại của nó. Không xem một annotation ở thread ban đầu là giao dịch chung cho cả hai thread.

### 6.5. Chọn nhầm transaction manager

Trong ứng dụng nhiều manager:

```java
@Transactional(transactionManager = "reportingTransactionManager")
public void createOrder() {
    orderMapper.insert(orderId, orderCode);
}
```

Nếu Mapper dùng `ordersDataSource` nhưng manager chỉ quản lý `reportingDataSource`, việc method có một giao dịch đang hoạt động chưa chứng minh câu ghi đơn hàng thuộc giao dịch đó.

Chỉ rõ manager phù hợp và kiểm tra lại đường Mapper → factory → datasource. Đừng chỉ thêm `@Primary` ngẫu nhiên để hết lỗi chọn bean mà chưa xác định tài nguyên nghiệp vụ.

## 7. Commit không xảy ra vì giao dịch đã rollback

### 7.1. Exception và quy tắc rollback

Với quy tắc mặc định thông thường của giao dịch khai báo Spring, `RuntimeException` và `Error` làm rollback, còn checked exception không tự động có cùng hành vi. Dự án có thể tùy chỉnh các quy tắc này.

Nếu checked exception biểu thị thất bại phải hoàn tác toàn bộ đơn vị công việc:

```java
@Transactional(
    transactionManager = "ordersTransactionManager",
    rollbackFor = OrderImportException.class
)
public void importOrder(OrderImportRequest request)
        throws OrderImportException {
    // ...
}
```

Chọn quy tắc theo hợp đồng nghiệp vụ; không thêm `rollbackFor` rộng chỉ để một kiểm thử hết lỗi mà chưa biết exception nào cần hoàn tác.

### 7.2. Bắt exception rồi trả về thành công

Nếu exception bị bắt hoàn toàn bên trong method giao dịch và không có thành phần nào đánh dấu rollback-only, interceptor bên ngoài có thể thấy method kết thúc bình thường và commit.

Ngược lại, nếu một lời gọi transactional bên trong đã đánh dấu giao dịch chung rollback-only, bắt exception ở bên ngoài không xóa dấu đó. Method ngoài có thể trả về như thành công nhưng lúc hoàn tất vẫn gặp rollback hoặc `UnexpectedRollbackException`.

Khi đó, điều tra exception đầu tiên và nơi đặt rollback-only. Không giải quyết bằng cách commit cưỡng bức một giao dịch đã được đánh dấu thất bại.

### 7.3. Giao dịch ngoài quyết định kết quả cuối cùng

Với propagation `REQUIRED`, method bên trong thường tham gia giao dịch đang có. Việc method bên trong kết thúc không đồng nghĩa đã commit vật lý xuống database; giao dịch ngoài còn có thể rollback sau đó.

Với `REQUIRES_NEW`, một giao dịch riêng được tạo theo khả năng của transaction manager. Giao dịch riêng có thể commit trước rồi giao dịch ngoài rollback, làm xuất hiện dữ liệu từng phần theo thiết kế propagation.

Đừng chuyển sang `REQUIRES_NEW` chỉ để dữ liệu “luôn được lưu”. Hành vi đó thay đổi tính nguyên tử của nghiệp vụ và nhu cầu sử dụng connection.

### 7.4. `readOnly` không phải một nút commit

`readOnly=true` là chỉ dẫn có tác động tùy transaction manager, driver và database. Nó không phải một quy tắc phổ quát rằng mọi câu ghi đều bị chặn, cũng không phải nguyên nhân mặc định cho mọi hiện tượng thiếu dữ liệu.

Đối chiếu cấu hình giao dịch thực tế và lỗi từ database. Nếu method thực hiện ghi, nên khai báo ranh giới phù hợp với mục đích đó thay vì dựa vào hành vi không nhất quán giữa môi trường.

## 8. Batch: flush khác commit

Với `ExecutorType.BATCH`, câu lệnh có thể được xếp lại để thực thi theo lô. Khi chẩn đoán, cần tách:

```text
Gọi Mapper
    -> gom thao tác batch
    -> flush gửi lệnh và nhận kết quả JDBC
    -> commit giao dịch
```

`flushStatements()` không đồng nghĩa commit. Sau khi flush thành công, giao dịch vẫn có thể rollback. Một lỗi constraint cũng có thể chỉ lộ ra ở thời điểm flush hoặc commit thay vì ngay tại lời gọi Mapper đầu tiên.

Trong MyBatis thuần, quản lý flush và commit theo session và đơn vị công việc đã thiết kế. Trong Spring, để transaction manager hoàn tất giao dịch; không tự thêm commit vào template để xử lý batch.

Khi đang điều tra số dòng tác động của batch, không diễn giải mọi giá trị trả về sớm từ Mapper như số dòng đã lưu bền vững. Kiểm tra kết quả batch và lỗi thực tế ở thời điểm thực thi.

## 9. Quan sát giao dịch mà không thay đổi nghiệp vụ

### 9.1. Bật log có mục tiêu trong môi trường chẩn đoán

Ví dụ Spring Boot:

```yaml
logging:
  level:
    org.springframework.transaction.interceptor: TRACE
    org.springframework.jdbc.datasource.DataSourceTransactionManager: DEBUG
    org.mybatis.spring.SqlSessionUtils: DEBUG
```

Chọn logger phù hợp nếu dùng transaction manager khác. Tên câu log cụ thể phụ thuộc phiên bản, nhưng cần quan sát các sự kiện:

- Method nào bắt đầu hoặc tham gia giao dịch.
- Session có đăng ký đồng bộ với giao dịch Spring không.
- Khi nào commit hoặc rollback được yêu cầu.
- Exception hoặc dấu rollback-only nào xuất hiện trước lúc hoàn tất.

Log transaction không cần kèm toàn bộ tham số SQL hoặc dữ liệu cá nhân. Giữ mức log chi tiết trong phạm vi chẩn đoán cần thiết.

### 9.2. Kiểm tra thread và tài nguyên đang liên kết

Trong một điểm kiểm tra tạm thời của service:

```java
boolean transactionActive =
    TransactionSynchronizationManager.isActualTransactionActive();

boolean synchronizationActive =
    TransactionSynchronizationManager.isSynchronizationActive();

boolean ordersResourceBound =
    TransactionSynchronizationManager.hasResource(ordersDataSource);
```

Kiểu trên thuộc `org.springframework.transaction.support`. `ordersDataSource` cần là bean/tài nguyên phù hợp với cấu hình đang kiểm tra.

Các cờ này giúp định hướng, nhưng `transactionActive=true` không chứng minh mọi datasource đều đã tham gia. Resource cũng có thể được gắn ở thời điểm khác nhau tùy cách lấy connection. Kết hợp chúng với log và sơ đồ bean, không coi một cờ đơn lẻ là kết luận cuối cùng.

### 9.3. Xác nhận đúng đích đọc và ghi

Đối chiếu datasource, database, schema và vai trò primary/replica ở hai phía quan sát. Tránh ghi mật khẩu hoặc URL chứa bí mật ra log.

Sau commit, một client đọc đang giữ snapshot cũ hoặc một read replica có độ trễ vẫn có thể chưa thấy thay đổi. Để kiểm chứng, mở một giao dịch đọc mới trên đúng primary sau khi giao dịch ghi đã hoàn tất.

Nếu cùng database đã xác nhận dữ liệu đúng nhưng ứng dụng vẫn hiển thị cũ, điều tra cache hoặc đường đọc tiếp theo. Không tiếp tục thêm commit vào một giao dịch đã được chứng minh hoàn tất.

## 10. Kiểm thử chứng minh giao dịch đúng

Một kiểm thử tốt cần có cả đường thành công và đường rollback có chủ đích.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Hai bước ghi thành công | Cả hai hiện diện sau khi giao dịch hoàn tất |
| Bước hai ném lỗi thuộc quy tắc rollback | Cả hai không hiện diện sau rollback |
| `UPDATE` tác động `0` dòng | Nghiệp vụ xử lý đúng điều kiện này, không gán nhầm cho commit |
| Checked exception cần rollback | Hành vi khớp `rollbackFor` hoặc quy tắc đã cấu hình |
| Nhiều datasource | Kiểm tra riêng tài nguyên mà từng manager bảo vệ |
| Batch lỗi khi flush | Không có phần dữ liệu được commit ngoài ý muốn trong cùng giao dịch |

Một kịch bản tối thiểu cho service tạo đơn hàng:

1. Chuẩn bị schema và dữ liệu trên database kiểm thử.
2. Gọi service qua bean Spring để ghi order và audit thành công.
3. Sau khi service trả về và giao dịch hoàn tất, dùng một giao dịch đọc mới để kiểm tra cả hai.
4. Tạo tình huống bước audit thất bại có kiểm soát.
5. Kiểm tra bằng giao dịch đọc mới rằng order cũng không được lưu.
6. Dọn dữ liệu kiểm thử theo cơ chế cô lập của bộ test.

Đừng chỉ kiểm tra rằng một exception đã được ném. Một cấu hình sai manager vẫn có thể ném exception ở bước hai nhưng đã commit bước một ngoài giao dịch mong đợi.

### Lưu ý kiểm thử có `@Transactional`

Nhiều kiểm thử tích hợp Spring có ranh giới giao dịch dành riêng cho test và mặc định rollback sau khi test hoàn tất. Việc thấy dữ liệu trong test rồi không thấy khi kiểm tra thủ công sau đó có thể là hành vi đúng.

Nếu cần kiểm chứng commit thực sự, thiết kế test với ranh giới hoàn tất rõ ràng và một lần đọc sau commit, trên database kiểm thử cô lập. Không thay đổi toàn bộ bộ test sang commit chỉ để quan sát dữ liệu; điều đó dễ tạo phụ thuộc dữ liệu giữa các test.

## 11. Nhiều datasource không tự có giao dịch nguyên tử chung

Hai datasource với hai local transaction manager không tự tạo thành một giao dịch phân tán. Một annotation chọn một manager không có nghĩa mọi thao tác tới các database còn lại đều được bảo vệ nguyên tử.

Nếu nghiệp vụ phải phối hợp nhiều tài nguyên, cần chọn thiết kế phù hợp: điều phối giao dịch như JTA/XA khi môi trường hỗ trợ, hoặc một cơ chế nhất quán sau có khả năng xử lý thất bại. Chẳng hạn, transactional outbox đặt dữ liệu nghiệp vụ và sự kiện chờ gửi trong cùng một database/giao dịch rồi xử lý việc gửi sau đó.

Đây là quyết định kiến trúc. Không nên chữa bằng cách gọi commit lần lượt trên hai session rồi giả định nếu bước sau thất bại thì có thể rollback cả bước trước đã commit.

## 12. Quy trình chẩn đoán theo thứ tự

```text
Dữ liệu không lưu hoặc lưu từng phần
                |
                v
Xác định mô hình quản lý giao dịch
       | MyBatis thuần        | MyBatis Spring
       v                      v
Session có auto-commit?   Method có đi qua ranh giới Spring?
Có commit/rollback rõ?    Đúng thread, proxy và manager?
       |                      |
       +-----------+----------+
                   v
Mapper -> factory -> datasource có đúng tài nguyên?
                   |
                   v
Có exception, rollback-only, propagation hoặc test rollback?
                   |
                   v
Batch đã flush? Câu lệnh thực sự tác động bao nhiêu dòng?
                   |
                   v
Quan sát sau hoàn tất bằng giao dịch đọc mới, đúng primary
```

Mỗi thay đổi phải có một bằng chứng đi kèm. Nếu sửa thiếu commit trong MyBatis thuần, kiểm tra dữ liệu qua session mới sau commit. Nếu sửa transaction manager, kiểm tra tình huống bước hai thất bại khiến bước một rollback. Nếu sửa đường đọc replica, chứng minh primary đã có dữ liệu trước khi thay đổi thêm tầng ghi.

Cấu hình được coi là đúng khi có một chủ thể sở hữu giao dịch rõ ràng, mọi thao tác cần nguyên tử dùng đúng tài nguyên của giao dịch đó, và cả commit lẫn rollback đều được kiểm chứng qua ranh giới quan sát độc lập.