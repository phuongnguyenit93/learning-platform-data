# SqlSessionTemplate và vòng đời phiên theo giao dịch Spring

`SqlSessionTemplate` là cầu nối để sử dụng MyBatis theo cách quản lý tài nguyên và giao dịch của Spring. Thay vì application code tự mở `SqlSession`, tự commit và tự đóng, template lấy session phù hợp cho mỗi lời gọi, phối hợp với giao dịch hiện tại rồi giải phóng tài nguyên theo đúng vòng đời.

Một bean `SqlSessionTemplate` có thể được dùng chung giữa nhiều service và nhiều luồng. Điều đó không có nghĩa mọi lời gọi dùng chung một `SqlSession`. Template là đối tượng điều phối; session thực tế được chọn theo ngữ cảnh của lời gọi và giao dịch Spring.

Hiểu sự khác biệt này giúp đặt đúng ranh giới `@Transactional`, dự đoán cache của phiên, xử lý lỗi và tránh giữ connection ngoài ý muốn.

## 1. Vì sao không inject một SqlSession tự mở vào service?

Trong MyBatis thuần, ứng dụng có thể viết:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    mapper.insert(101L, "Keyboard");
    session.commit();
}
```

Đoạn này phù hợp khi chính application code sở hữu toàn bộ vòng đời session và giao dịch. Nhưng trong ứng dụng Spring, service thường cần nhiều thao tác MyBatis và có thể cả thao tác JDBC cùng tham gia một giao dịch do Spring quản lý.

Nếu tự mở session ở từng repository, giữ nó trong singleton hoặc tự commit ở giữa một service `@Transactional`, ứng dụng dễ tạo ranh giới tài nguyên không thống nhất. Một thao tác có thể hoàn tất độc lập trước khi Spring quyết định rollback nghiệp vụ.

`SqlSessionTemplate` cung cấp một đường sử dụng thống nhất: mapper gọi qua template; template phối hợp với MyBatis-Spring để lấy session; transaction manager quản lý giao dịch của connection.

## 2. Phân biệt các đối tượng trong hệ thống

| Đối tượng | Vòng đời thông thường | Vai trò |
|---|---|---|
| `DataSource` | Bean dùng chung | Cung cấp connection, thường qua connection pool |
| `SqlSessionFactory` | Bean dùng chung | Chứa cấu hình MyBatis và tạo session |
| `SqlSessionTemplate` | Bean dùng chung | Điều phối lời gọi MyBatis theo ngữ cảnh Spring |
| Mapper proxy do Spring quản lý | Bean dùng chung | Chuyển phương thức Java thành mapped statement qua template |
| `SqlSession` thực tế | Theo giao dịch hoặc theo lời gọi ngoài giao dịch | Chứa executor, local cache và trạng thái làm việc |
| Transaction manager | Bean dùng chung | Bắt đầu, commit, rollback và giải phóng tài nguyên giao dịch |

`SqlSessionTemplate` triển khai API `SqlSession`, nhưng không phải một session nghiệp vụ dài hạn mà application code nên tự đóng. Có thể chia sẻ template vì nó không dùng một local cache duy nhất cho tất cả request.

Ngược lại, một `DefaultSqlSession` mở thủ công không có cùng cam kết thread safety. Không giữ session đó trong field singleton hoặc dùng chung giữa các task chạy đồng thời.

## 3. Một cấu hình Java rõ ràng

Ví dụ cấu hình tích hợp trực tiếp với MyBatis-Spring; `DataSource` đã được ứng dụng cung cấp như một bean:

```java
package com.example.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@MapperScan(
    basePackages = "com.example.persistence",
    sqlSessionTemplateRef = "appSqlSessionTemplate"
)
public class MyBatisConfig {

    @Bean
    public SqlSessionFactory sqlSessionFactory(DataSource dataSource)
            throws Exception {
        SqlSessionFactoryBean bean = new SqlSessionFactoryBean();
        bean.setDataSource(dataSource);
        bean.setMapperLocations(
            new PathMatchingResourcePatternResolver().getResources(
                "classpath*:mybatis/mapper/**/*.xml"
            )
        );
        return bean.getObject();
    }

    @Bean("appSqlSessionTemplate")
    public SqlSessionTemplate appSqlSessionTemplate(
            SqlSessionFactory sqlSessionFactory) {
        return new SqlSessionTemplate(sqlSessionFactory);
    }

    @Bean("appTransactionManager")
    public PlatformTransactionManager appTransactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Các quan hệ quan trọng:

- Factory dùng đúng `DataSource` mà transaction manager quản lý.
- Mapper scan tham chiếu đúng template.
- Factory dùng cơ chế giao dịch tích hợp của MyBatis-Spring, thông thường là `SpringManagedTransactionFactory` do `SqlSessionFactoryBean` cấu hình mặc định.
- Khi có nhiều bean cùng loại, phải thêm qualifier và tên tham chiếu rõ ràng.

Hai connection pool có cùng JDBC URL không có nghĩa là một tài nguyên giao dịch duy nhất. Tính tham gia giao dịch phụ thuộc wiring thực tế với `DataSource`, không chỉ phụ thuộc địa chỉ cơ sở dữ liệu.

Nếu dùng Spring Boot Starter và các bean đã được tự động cấu hình đúng, không cần khai báo lại toàn bộ ví dụ. Mục tiêu là hiểu quan hệ giữa các bean và bổ sung cấu hình khi ứng dụng có nhiều datasource, template hoặc yêu cầu đặc biệt.

## 4. Mapper proxy gọi template như thế nào?

Mapper interface:

```java
package com.example.persistence;

public interface ProductMapper {
    int insert(@org.apache.ibatis.annotations.Param("id") long id,
               @org.apache.ibatis.annotations.Param("name") String name);
}
```

XML:

```xml
<mapper namespace="com.example.persistence.ProductMapper">
    <insert id="insert">
        INSERT INTO product (id, name)
        VALUES (#{id}, #{name})
    </insert>
</mapper>
```

Service inject mapper thay vì tự mở session:

```java
@org.springframework.stereotype.Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "appTransactionManager"
    )
    public void create(long id, String name) {
        productMapper.insert(id, name);
    }
}
```

Mapper được scan qua `appSqlSessionTemplate`, nên mỗi lần gọi `insert` đi qua cơ chế điều phối của template. Việc service không trực tiếp nhắc đến template không có nghĩa template không tham gia.

Đây là cách dùng phổ biến. Inject template trực tiếp vẫn hữu ích khi cần API như `clearCache()` hoặc `flushStatements()`, nhưng các thao tác đó cần trỏ đúng template đang quản lý mapper liên quan.

## 5. Vòng đời bên trong một giao dịch Spring

Giả sử lời gọi đến `ProductService.create(...)` đi qua proxy giao dịch Spring:

1. Proxy yêu cầu transaction manager bắt đầu hoặc tham gia giao dịch.
2. Khi mapper được gọi lần đầu, template tìm session đang gắn với factory trong ngữ cảnh giao dịch.
3. Nếu chưa có session phù hợp, MyBatis-Spring tạo session và đăng ký đồng bộ vòng đời với Spring.
4. Các lời gọi mapper tiếp theo cùng factory có thể tái sử dụng session này.
5. Khi mỗi lời gọi mapper kết thúc, template trả lại quyền sử dụng session cho cơ chế quản lý; session giao dịch không bị đóng ngay như session ngoài giao dịch.
6. Khi giao dịch hoàn tất, MyBatis-Spring đồng bộ session, xử lý các công việc còn chờ và giải phóng session; transaction manager chịu trách nhiệm commit hoặc rollback connection theo quy trình của Spring.

```mermaid
sequenceDiagram
    participant C as Bên gọi
    participant T as Proxy giao dịch Spring
    participant S as Service
    participant M as Mapper qua SqlSessionTemplate
    participant SS as SqlSession của giao dịch
    participant DB as Database
    C->>T: create(...)
    T->>S: chạy trong giao dịch
    S->>M: thao tác 1
    M->>SS: lấy hoặc tạo session gắn với factory
    SS->>DB: thực thi SQL
    M-->>S: kết quả
    S->>M: thao tác 2 cùng factory
    M->>SS: tái sử dụng session
    SS->>DB: thực thi SQL
    S-->>T: kết thúc bình thường
    T->>SS: đồng bộ vòng đời MyBatis
    T->>DB: commit giao dịch JDBC
    T-->>C: trả về sau khi hoàn tất
```

Sơ đồ là luồng thành công điển hình. Với BATCH executor, SQL ghi có thể được giữ chờ đến flush. Với lỗi hoặc rollback-only, bước hoàn tất có thể ném exception thay vì trả về thành công.

Nói “một session theo giao dịch” là mô hình thông thường khi cùng factory được sử dụng trong giao dịch Spring tương thích. Không nên suy rộng thành một session duy nhất cho mọi factory hoặc mọi luồng trong toàn ứng dụng.

## 6. Bên ngoài giao dịch: session thường chỉ sống theo từng lời gọi

Xét service không có ranh giới giao dịch đang hoạt động:

```java
public void createWithoutTransaction(long id, String name) {
    productMapper.insert(id, name);
    auditMapper.insert(id, "CREATED");
}
```

Hai mapper được gọi liên tiếp không tự biến thành một đơn vị nguyên tử.

Trong cách dùng thông thường ngoài giao dịch Spring, template lấy hoặc tạo session cho lời gọi, thực thi, yêu cầu hoàn tất session phù hợp và đóng sau lời gọi. MyBatis-Spring bảo đảm thao tác ngoài giao dịch được hoàn tất độc lập; tùy trạng thái connection, commit vật lý có thể do auto-commit hoặc đường commit thích hợp thực hiện.

Nếu insert sản phẩm thành công nhưng insert audit thất bại, sản phẩm trước đó có thể đã được lưu. Không có một giao dịch service bao ngoài để rollback cả hai thao tác.

| Đặc điểm | Trong giao dịch Spring | Ngoài giao dịch Spring thông thường |
|---|---|---|
| Nhiều lời gọi cùng factory | Có thể dùng cùng session của giao dịch | Thường dùng các session ngắn riêng |
| Ranh giới nguyên tử | Do transaction manager quyết định | Không tự gộp nhiều lời gọi mapper |
| Local cache qua nhiều lời gọi | Có thể được tái sử dụng trong session | Không mặc định được giữ qua các lời gọi độc lập |
| Thời điểm giải phóng session | Theo vòng đời giao dịch | Sau lời gọi |
| Khả năng gom batch qua nhiều mapper call | Có nếu executor và transaction phù hợp | Không nên giả định có một batch dài dùng chung |

Vì vậy, `SqlSessionTemplate` hỗ trợ an toàn vòng đời tài nguyên, nhưng không tự quyết định ranh giới nghiệp vụ nào cần một giao dịch chung. Đó vẫn là trách nhiệm của service và cấu hình transaction.

## 7. Hai mapper cùng tham gia một giao dịch

Mapper audit:

```java
public interface AuditMapper {
    int insert(@org.apache.ibatis.annotations.Param("productId") long productId,
               @org.apache.ibatis.annotations.Param("action") String action);
}
```

```xml
<mapper namespace="com.example.persistence.AuditMapper">
    <insert id="insert">
        INSERT INTO product_audit (product_id, action)
        VALUES (#{productId}, #{action})
    </insert>
</mapper>
```

Service:

```java
@org.springframework.stereotype.Service
public class ProductRegistrationService {
    private final ProductMapper productMapper;
    private final AuditMapper auditMapper;

    public ProductRegistrationService(ProductMapper productMapper,
                                      AuditMapper auditMapper) {
        this.productMapper = productMapper;
        this.auditMapper = auditMapper;
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "appTransactionManager"
    )
    public void register(long id, String name) {
        productMapper.insert(id, name);
        auditMapper.insert(id, "CREATED");
    }
}
```

Nếu hai mapper gắn với cùng factory/template tương thích và cùng datasource giao dịch, chúng tham gia cùng giao dịch. Một lỗi runtime không bị nuốt ở bước audit làm Spring rollback theo quy tắc mặc định, bao gồm cả insert sản phẩm trước đó.

Không cần gọi `commit()` sau từng mapper. Làm như vậy sẽ đi ngược việc service sở hữu một đơn vị công việc chung.

Một thao tác HTTP, ghi file hoặc gửi email trong service không tự tham gia giao dịch JDBC chỉ vì được gọi giữa hai mapper. Vòng đời session MyBatis không tạo rollback cho mọi tác dụng phụ của phương thức.

## 8. Những API không được tự điều khiển trên template

Không sử dụng `SqlSessionTemplate` như session tự mở:

```java
sqlSessionTemplate.commit();   // Không dùng.
sqlSessionTemplate.rollback(); // Không dùng.
sqlSessionTemplate.close();    // Không dùng.
```

Template không cho application code tự thực hiện các thao tác quản lý giao dịch/vòng đời này; các lời gọi tương ứng bị từ chối bằng exception.

Cũng không đặt template vào `try-with-resources` với mục đích đóng sau một request. Template là bean dùng chung, còn session bên dưới được quản lý tự động.

Những API sau có ý nghĩa khác và có thể dùng khi cần:

```java
sqlSessionTemplate.clearCache();
sqlSessionTemplate.flushStatements();
```

- `clearCache()` xóa local cache của session mà lời gọi đang sử dụng; không commit.
- `flushStatements()` thực thi batch đang chờ; không commit giao dịch Spring.

Trong giao dịch, chúng phải đi qua đúng factory và executor. Ngoài giao dịch, một lời gọi `clearCache()` độc lập có thể chỉ tác động đến session ngắn của chính lời gọi đó, không phải session của một mapper call đã kết thúc trước đó.

## 9. Commit và rollback được quan sát ở đâu?

Thân phương thức `@Transactional` chạy bên trong proxy. Commit thường diễn ra sau khi thân phương thức đã trả về cho proxy nhưng trước khi proxy trả về cho bên gọi.

```java
try {
    registrationService.register(id, name);
    // Chỉ chạy sau khi lời gọi giao dịch đã hoàn tất thành công.
} catch (RuntimeException ex) {
    // Có thể nhận lỗi SQL trong thân phương thức hoặc lỗi khi hoàn tất giao dịch.
}
```

Điều này quan trọng với batch hoặc constraint được kiểm tra muộn. Một thông báo thành công được phát ngay bên trong thân phương thức có thể xuất hiện trước khi commit thực sự thành công.

MyBatis-Spring phối hợp các callback đồng bộ session và transaction manager. Không nên coi việc đóng/mở cache, flush executor và commit connection là một thao tác duy nhất không thể phân tách, nhất là khi có cache cấp hai hoặc hệ thống bên ngoài.

Với lỗi:

- Exception runtime và `Error` mặc định làm Spring rollback.
- Checked exception cần quy tắc `rollbackFor` phù hợp nếu nghiệp vụ yêu cầu rollback.
- Nếu phương thức bắt lỗi rồi trả về bình thường, Spring không tự hiểu mọi thất bại nghiệp vụ cần rollback.
- Một thành phần đã đánh dấu rollback-only có thể khiến bước hoàn tất báo lỗi dù thân phương thức ngoài đã bắt một exception trước đó.

Không nuốt exception MyBatis chỉ để phương thức tiếp tục chạy. Nếu cần thêm ngữ cảnh, giữ nguyên nguyên nhân và truyền thất bại ra ngoài ranh giới giao dịch hoặc dùng cơ chế rollback có chủ đích.

## 10. Dịch exception sang hệ thống của Spring

`SqlSessionTemplate` có cơ chế dịch exception phù hợp với tích hợp Spring. Một lỗi persistence/JDBC thường được chuyển thành `DataAccessException` hoặc một subtype tương ứng khi có thể.

Lợi ích là tầng service có thể xử lý lỗi truy cập dữ liệu theo hệ thống exception thống nhất của Spring thay vì phải bắt mọi loại exception nội bộ MyBatis.

Tuy nhiên, loại exception ngoài cùng không chứa toàn bộ thông tin chẩn đoán. Khi có lỗi constraint, batch hoặc kết nối, nên kiểm tra chuỗi nguyên nhân cùng thông tin SQL phù hợp để biết vấn đề thực tế.

Không nên viết logic nghiệp vụ chỉ dựa vào chuỗi thông báo lỗi của một driver. Khi cần chuyển lỗi dữ liệu sang lỗi nghiệp vụ, hãy có quy tắc rõ ràng và giữ nguyên quy tắc rollback mong muốn.

## 11. Proxy, self-invocation và propagation

### 11.1. Gọi nội bộ không tự đi qua proxy giao dịch

```java
@org.springframework.stereotype.Service
public class ImportService {
    public void start() {
        this.write();
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "appTransactionManager"
    )
    public void write() {
        // Annotation không tự có hiệu lực qua this.write()
        // trong mô hình proxy Spring thông thường.
    }
}
```

Nếu không có giao dịch bên ngoài, lời gọi mapper trong `write()` có thể chạy theo vòng đời ngoài transaction. Template vẫn quản lý tài nguyên, nhưng không tạo đúng đơn vị giao dịch như người viết kỳ vọng.

Có thể chuyển phương thức giao dịch sang một bean khác được inject, hoặc dùng `TransactionTemplate` khi cần ranh giới tường minh bằng mã.

### 11.2. `REQUIRED` không tạo transaction mới sau mỗi phương thức

Khi nhiều service đều dùng `REQUIRED` và được gọi trong một giao dịch ngoài, chúng có thể cùng tham gia một giao dịch vật lý. Session cùng factory cũng được tái sử dụng theo ngữ cảnh đó.

Tên class khác nhau hoặc một chuỗi gọi repository dài không tự tạo nhiều session độc lập.

### 11.3. `REQUIRES_NEW` thay đổi đơn vị công việc

`REQUIRES_NEW` đình chỉ giao dịch ngoài và chạy giao dịch mới. MyBatis-Spring cũng quản lý các tài nguyên session phù hợp với ngữ cảnh bị đình chỉ và ngữ cảnh mới.

Điều này có thể cần thêm connection khi connection ngoài còn được giữ. Giao dịch trong đã commit cũng không bị rollback chỉ vì giao dịch ngoài thất bại sau đó.

Chọn propagation theo tính nguyên tử nghiệp vụ, không chỉ để né một lỗi session hoặc đổi executor.

## 12. ExecutorType thuộc cấu hình sử dụng session

Có thể tạo template BATCH:

```java
org.mybatis.spring.SqlSessionTemplate batchTemplate =
    new org.mybatis.spring.SqlSessionTemplate(
        sqlSessionFactory,
        org.apache.ibatis.session.ExecutorType.BATCH
    );
```

Nhưng một session đã gắn với giao dịch có loại executor cố định. Nếu cùng factory đã có session SIMPLE trong giao dịch, yêu cầu BATCH qua một template khác không thể thay loại executor của session đó.

MyBatis-Spring thường từ chối với thông báo có ý nghĩa như `Cannot change the ExecutorType when there is an existing transaction`.

Cách xử lý là thiết kế đường mapper nhất quán cho ca sử dụng, hoặc tạo ranh giới giao dịch riêng nếu nghiệp vụ cho phép. Không sửa `defaultExecutorType` toàn cục ở thời gian chạy để cố đổi session hiện hữu.

Ngoài giao dịch, mỗi mapper call thường có session ngắn nên một template BATCH không tự gom toàn bộ vòng lặp service thành một batch chung. Cần ranh giới giao dịch thích hợp để tận dụng việc tái sử dụng session và flush theo chunk.

## 13. Nhiều factory và nhiều datasource

Trong ngữ cảnh giao dịch, việc tra cứu session gắn với `SqlSessionFactory`. Vì vậy, hai factory có thể có hai session và local cache riêng.

Nếu hai factory được cấu hình đúng trên cùng datasource do Spring quản lý, chúng có thể tham gia cùng tài nguyên connection của giao dịch JDBC. Nhưng không nên suy luận điều đó chỉ từ tên bean hoặc URL; cần kiểm tra cấu hình thực tế.

Nếu chúng dùng hai datasource độc lập, một transaction manager JDBC cục bộ không tự tạo giao dịch nguyên tử bao trùm cả hai cơ sở dữ liệu. Chọn transaction manager sai có thể làm chỉ một phần công việc được quản lý theo dự kiến.

Với cấu hình nhiều tài nguyên, nên thể hiện rõ:

```text
mapper package -> SqlSessionTemplate -> SqlSessionFactory -> DataSource
@Transactional -> transaction manager -> DataSource được quản lý
```

Các mũi tên này phải khớp với ranh giới nghiệp vụ mong muốn. Việc service có annotation không tự sửa một sơ đồ wiring sai.

## 14. Luồng thực thi và local cache

Trong mô hình JDBC thông thường, tài nguyên giao dịch Spring gắn với luồng hiện tại. Template dùng chung không làm transaction tự truyền sang:

- `CompletableFuture`.
- `parallelStream()`.
- Luồng được tạo bằng `new Thread`.
- Phương thức chạy qua cơ chế `@Async`.

Một tác vụ ở luồng khác cần có ranh giới transaction riêng nếu muốn thao tác theo giao dịch. Không truyền session thực tế từ luồng gốc sang tác vụ đó.

Local cache cũng thuộc session, không thuộc bean template. Trong cùng transaction và cùng session, SELECT lặp có thể dùng cache local; DML, clear hoặc ranh giới hoàn tất có thể làm cache bị xóa. Ngoài transaction, hai lời gọi mapper độc lập không mặc nhiên chia sẻ kết quả local.

Đây là lý do một đoạn mã có thể cho số SQL khác nhau khi thêm hoặc bỏ `@Transactional`, dù câu lệnh mapper không đổi.

## 15. Kiểm thử vòng đời đúng cách

Một bộ kiểm thử tích hợp nên chứng minh được các hành vi chính:

| Kịch bản | Điều cần xác minh |
|---|---|
| Hai mapper trong một service giao dịch | Cùng tham gia đơn vị commit/rollback dự kiến |
| Lỗi ở mapper thứ hai | Thao tác đầu cũng bị rollback khi quy tắc yêu cầu |
| Cùng hai thao tác nhưng ngoài transaction | Không tự có tính nguyên tử chung |
| Gọi qua proxy so với self-invocation | Ranh giới giao dịch có đúng như thiết kế không? |
| Checked exception nghiệp vụ | `rollbackFor` có đáp ứng hợp đồng không? |
| SIMPLE và BATCH cùng factory | Không vô tình trộn executor trong một session giao dịch |
| Tác vụ bất đồng bộ | Có transaction/session riêng phù hợp |

Để kiểm tra rollback của service, hãy gọi service từ một đường test không có giao dịch bao ngoài hoặc chủ động kiểm soát giao dịch test. Một test `@Transactional` có thể làm service `REQUIRED` tham gia transaction test và tự rollback khi kết thúc, che khuất thời điểm commit thực tế của service.

Nên kiểm tra trạng thái dữ liệu từ một giao dịch/connection mới sau khi lời gọi service hoàn tất. Không chỉ xác nhận mapper đã được gọi trong mock test.

Có thể quan sát thêm log transaction và MyBatis-Spring để đối chiếu việc tạo session, đăng ký synchronization, tái sử dụng và giải phóng tài nguyên. Tránh dựa vào mã định danh đối tượng như một tiêu chí nghiệp vụ; điều quan trọng là ranh giới giao dịch và kết quả dữ liệu.

## 16. Mô hình sử dụng cần giữ nhất quán

Trong ứng dụng Spring, service xác định đơn vị công việc, transaction manager quyết định giao dịch, mapper thực thi SQL qua `SqlSessionTemplate`, còn MyBatis-Spring quản lý session theo ngữ cảnh đó.

Hãy tạo factory/template như bean dùng chung, inject mapper vào service và để framework hoàn tất session. Khi cần dự đoán một lời gọi, xác định nó đang ở trong transaction nào, đi qua factory nào và chạy trên luồng nào. Ba thông tin đó giải thích phần lớn hành vi về tái sử dụng session, local cache, batch và thời điểm commit/rollback.