# Quyền quản lý commit, rollback và close trong môi trường Spring

Khi dùng MyBatis-Spring qua mapper bean hoặc `SqlSessionTemplate`, application code không tự gọi `commit()`, `rollback()` và `close()` trên session. Service xác định ranh giới công việc bằng cơ chế giao dịch Spring; transaction manager quyết định giao dịch của connection; MyBatis-Spring quản lý vòng đời session theo ranh giới đó.

Quy tắc này áp dụng cả khi phương thức hiện tại không có `@Transactional`: `SqlSessionTemplate` vẫn là đối tượng do cơ chế tích hợp quản lý, không trở thành session thủ công chỉ vì không có giao dịch bao ngoài.

Muốn kiểm soát giao dịch bằng mã trong Spring, hãy dùng API giao dịch Spring như `TransactionTemplate`, thay vì vượt xuống connection hoặc session để commit riêng.

## 1. Xác định ai sở hữu tài nguyên

| Thành phần | Trách nhiệm chính |
|---|---|
| Service/application use case | Xác định những thao tác phải thành công hoặc thất bại cùng nhau |
| Proxy `@Transactional` hoặc `TransactionTemplate` | Thiết lập, tham gia và hoàn tất ranh giới giao dịch theo chính sách |
| Transaction manager | Quản lý commit/rollback của tài nguyên giao dịch, ví dụ connection JDBC |
| MyBatis-Spring | Gắn session với giao dịch, đồng bộ executor và giải phóng session |
| `SqlSessionTemplate` | Điều phối lời gọi mapper và lấy session phù hợp |
| Mapper | Thực thi hợp đồng SQL, tham số và ánh xạ kết quả |
| Connection pool | Quản lý việc cấp và thu hồi connection vật lý theo cấu hình |

Một quy tắc dễ áp dụng là: **thành phần sở hữu vòng đời sẽ quyết định cách kết thúc tài nguyên**. Service dùng mapper bean không sở hữu session mà mapper đang dùng, nên không tự đóng hoặc commit session đó.

## 2. So sánh MyBatis thuần và MyBatis-Spring

Trong MyBatis thuần, code tự mở session có thể sở hữu việc hoàn tất nó:

```java
try (org.apache.ibatis.session.SqlSession session =
         factory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    mapper.insert(101L, "Keyboard");
    session.commit();
}
```

Trong cách dùng này, application code đã chủ động chọn mô hình quản lý session thủ công. Nó phải bảo đảm rollback, xử lý lỗi và giải phóng tài nguyên phù hợp.

Trong MyBatis-Spring, cách dùng điển hình là:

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

Không có lời gọi commit hay close trong service. Annotation và transaction manager quyết định việc hoàn tất; MyBatis-Spring quản lý session được mapper sử dụng.

Không trộn hai mô hình một cách ngẫu nhiên trong cùng ca sử dụng. Việc tự mở session từ một factory tích hợp Spring còn có thể lấy connection đang liên quan đến giao dịch tùy cấu hình, nhưng không đồng nghĩa application code đã có toàn bộ cơ chế quản lý session như mapper qua template. Đây là lý do cần thống nhất mô hình thay vì đoán session tự mở là hoàn toàn độc lập hoặc tự động tương đương session được template quản lý.

## 3. Các thao tác bị từ chối trên SqlSessionTemplate

Không viết:

```java
sqlSessionTemplate.commit();
sqlSessionTemplate.commit(true);

sqlSessionTemplate.rollback();
sqlSessionTemplate.rollback(true);

sqlSessionTemplate.close();
```

Các phương thức quản lý giao dịch và đóng session này của `SqlSessionTemplate` không dành cho application code. Template từ chối bằng `UnsupportedOperationException`.

Không dùng template trong `try-with-resources` để đóng sau mỗi request:

```java
// Không dùng mẫu này cho bean SqlSessionTemplate.
try (org.mybatis.spring.SqlSessionTemplate session = sqlSessionTemplate) {
    session.insert("someStatement", parameter);
}
```

Template thường là bean dùng chung. Nó điều phối session bên dưới theo từng ngữ cảnh, chứ không phải một session request mà bên gọi cần đóng.

Đặc biệt, thêm `force=true` không tạo quyền commit hoặc rollback thủ công. Tham số đó không vượt qua quyền sở hữu giao dịch của Spring.

## 4. Framework vẫn cần đồng bộ SqlSession trước khi giao dịch kết thúc

Có thể quan sát log hoặc stack trace cho thấy MyBatis-Spring gọi thao tác hoàn tất trên `SqlSession` thực tế. Điều đó không mâu thuẫn với việc application code bị cấm gọi các API tương ứng trên template.

Cần phân biệt hai lớp:

1. **Hoàn tất công việc MyBatis:** flush batch nếu cần, xử lý trạng thái executor/cache và đồng bộ session.
2. **Hoàn tất giao dịch JDBC:** commit hoặc rollback connection do transaction manager quản lý.

Với cấu hình tích hợp thông thường, session dùng cơ chế `SpringManagedTransaction`. Khi connection đã thuộc giao dịch Spring, MyBatis không tự commit vật lý connection thay cho transaction manager.

```mermaid
sequenceDiagram
    participant Caller as Bên gọi
    participant Proxy as Proxy giao dịch
    participant Service as Service
    participant MyBatis as Mapper và session do Spring quản lý
    participant Manager as Transaction manager
    participant DB as Database
    Caller->>Proxy: gọi nghiệp vụ
    Proxy->>Manager: bắt đầu hoặc tham gia giao dịch
    Proxy->>Service: thực thi
    Service->>MyBatis: thao tác dữ liệu
    MyBatis->>DB: SQL hoặc batch chờ thực thi
    Service-->>Proxy: kết thúc bình thường
    Proxy->>MyBatis: đồng bộ session theo vòng đời giao dịch
    Note over MyBatis: có thể flush công việc còn chờ
    Proxy->>Manager: hoàn tất giao dịch nếu sở hữu ranh giới ngoài
    Manager->>DB: commit connection
    Proxy-->>Caller: trả kết quả
```

Nếu phương thức chỉ tham gia một giao dịch ngoài bằng `REQUIRED`, nó không tự commit vật lý ngay khi kết thúc. Bước commit thuộc về ranh giới ngoài cùng đang sở hữu giao dịch.

## 5. Một giao dịch nghiệp vụ không nên commit ở từng mapper

Ví dụ tạo sản phẩm và bản ghi audit cần nguyên tử:

```java
@org.springframework.stereotype.Service
public class ProductRegistrationService {
    private final ProductMapper products;
    private final ProductAuditMapper audits;

    public ProductRegistrationService(ProductMapper products,
                                      ProductAuditMapper audits) {
        this.products = products;
        this.audits = audits;
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "appTransactionManager"
    )
    public void register(long productId, String name) {
        products.insert(productId, name);
        audits.insert(productId, "CREATED");
    }
}
```

Giả định các mapper được scan qua template/factory dùng đúng datasource giao dịch và các bảng hỗ trợ giao dịch.

Nếu insert audit thất bại với exception runtime truyền ra ngoài, Spring rollback cả insert sản phẩm theo quy tắc mặc định. Nếu repository tự commit ngay sau insert sản phẩm, tính nguyên tử mong muốn đã bị phá vỡ.

Ranh giới đúng nằm ở service vì service biết hai thao tác thuộc cùng một đơn vị nghiệp vụ. Mapper không cần biết ai sẽ gọi tiếp nó và không nên tự chốt một phần công việc của bên gọi.

## 6. Điều kiện cấu hình để Spring thực sự quản lý được giao dịch

Các quan hệ phải nhất quán:

```text
Mapper -> SqlSessionTemplate -> SqlSessionFactory -> DataSource
@Transactional -> Transaction manager -> cùng tài nguyên DataSource
```

Một cấu hình Java rút gọn cho phần template/transaction manager:

```java
@org.springframework.context.annotation.Configuration
@org.springframework.transaction.annotation.EnableTransactionManagement
@org.mybatis.spring.annotation.MapperScan(
    basePackages = "com.example.persistence",
    sqlSessionTemplateRef = "appSqlSessionTemplate"
)
public class TransactionConfig {

    @org.springframework.context.annotation.Bean("appSqlSessionTemplate")
    public org.mybatis.spring.SqlSessionTemplate appSqlSessionTemplate(
            org.apache.ibatis.session.SqlSessionFactory factory) {
        return new org.mybatis.spring.SqlSessionTemplate(factory);
    }

    @org.springframework.context.annotation.Bean("appTransactionManager")
    public org.springframework.transaction.PlatformTransactionManager
            appTransactionManager(javax.sql.DataSource dataSource) {
        return new org.springframework.jdbc.datasource
            .DataSourceTransactionManager(dataSource);
    }
}
```

Ví dụ giả định `SqlSessionFactory` đã được tạo bằng cơ chế MyBatis-Spring thích hợp, dùng cùng `DataSource`, và mapper XML/annotation đã được nạp. Nếu ứng dụng có các bean tương ứng được tự động cấu hình đúng, hãy tái sử dụng thay vì đăng ký trùng.

Với nhiều datasource hoặc factory, thêm tên bean và qualifier rõ ràng. Hai pool có cùng URL JDBC không đủ chứng minh chúng cùng thuộc một giao dịch. Một transaction manager JDBC cục bộ cũng không tự tạo giao dịch nguyên tử bao trùm hai datasource độc lập.

## 7. Ngoài giao dịch Spring thì ai commit và close?

Xét phương thức không chạy trong transaction Spring:

```java
public void registerWithoutTransaction(long id, String name) {
    products.insert(id, name);
    audits.insert(id, "CREATED");
}
```

Mỗi lời gọi qua template thường sử dụng session ngắn riêng. Template thực hiện thao tác, hoàn tất session phù hợp rồi giải phóng nó. Khi connection có auto-commit hoặc không có giao dịch Spring, MyBatis-Spring xử lý việc hoàn tất thao tác theo chế độ của connection.

Ứng dụng không cần và cũng không được gọi `sqlSessionTemplate.commit()` sau đó. Nhưng hai thao tác không tự trở thành một đơn vị nguyên tử: insert sản phẩm có thể đã được lưu khi insert audit thất bại.

| Cách gọi | Quyền hoàn tất | Tính nguyên tử của nhiều mapper call |
|---|---|---|
| Mapper trong transaction Spring | Transaction manager và cơ chế đồng bộ MyBatis-Spring | Có theo ranh giới giao dịch đã cấu hình |
| Mapper ngoài transaction Spring | Template quản lý vòng đời từng thao tác | Không tự gộp nhiều lời gọi |
| Session thủ công ngoài mô hình template | Code sở hữu session phải quản lý đúng | Do cách quản lý thủ công quyết định |

Không dùng việc phương thức có hay không có annotation làm bằng chứng duy nhất. Nó có thể tham gia transaction của bên gọi, hoặc annotation có thể chưa có hiệu lực do lời gọi không đi qua proxy.

## 8. Rollback được yêu cầu bằng hợp đồng lỗi, không bằng session.rollback()

### 8.1. Truyền exception cần rollback ra ngoài

```java
@Transactional(transactionManager = "appTransactionManager")
public void register(long id, String name) {
    products.insert(id, name);
    audits.insert(id, "CREATED");
    // Exception runtime không bị nuốt sẽ được Spring xử lý theo mặc định.
}
```

Spring mặc định rollback với `RuntimeException` và `Error`. Các exception truy cập dữ liệu đã được MyBatis-Spring dịch sang hệ thống `DataAccessException` cũng thuộc nhóm runtime.

### 8.2. Checked exception cần quy tắc phù hợp

```java
@Transactional(
    transactionManager = "appTransactionManager",
    rollbackFor = ImportRejectedException.class
)
public void importProducts() throws ImportRejectedException {
    products.insert(101L, "Keyboard");

    if (violatesImportPolicy()) {
        throw new ImportRejectedException("Dữ liệu không đáp ứng chính sách");
    }
}
```

Ví dụ giả định `ImportRejectedException` là checked exception và các thành phần minh họa đã được định nghĩa. `rollbackFor` biểu đạt rằng thất bại đó phải hủy thay đổi dữ liệu.

Không chuyển một lỗi runtime thành checked exception rồi quên điều chỉnh quy tắc rollback; điều đó có thể thay đổi kết quả commit theo chính sách giao dịch.

### 8.3. Nuốt exception không tương đương rollback thành công

```java
@Transactional(transactionManager = "appTransactionManager")
public void incorrectRegister(long id, String name) {
    products.insert(id, name);
    try {
        audits.insert(id, "CREATED");
    } catch (RuntimeException ex) {
        log.warn("Không ghi được audit", ex);
        // Phương thức vẫn trả về bình thường.
    }
}
```

Đoạn này không có một hợp đồng thất bại rõ ràng. Tùy nguồn lỗi và trạng thái transaction, nó có thể dẫn đến commit phần còn lại, lỗi lúc hoàn tất hoặc rollback-only đã được đặt từ một thành phần khác.

Nếu nghiệp vụ yêu cầu hủy toàn bộ, thông thường hãy ném lại exception hoặc một exception nghiệp vụ runtime có giữ nguyên nguyên nhân. Đừng giả định chỉ cần ghi log là Spring sẽ biết phải hủy giao dịch.

## 9. TransactionTemplate cho nhu cầu điều khiển bằng mã

Nếu cần ranh giới giao dịch tường minh, dùng API của Spring:

```java
@org.springframework.stereotype.Service
public class ProgrammaticRegistrationService {
    private final org.springframework.transaction.support.TransactionTemplate tx;
    private final ProductMapper products;
    private final ProductAuditMapper audits;

    public ProgrammaticRegistrationService(
            @org.springframework.beans.factory.annotation.Qualifier(
                "appTransactionManager"
            )
            org.springframework.transaction.PlatformTransactionManager manager,
            ProductMapper products,
            ProductAuditMapper audits) {
        this.tx = new org.springframework.transaction.support.TransactionTemplate(
            manager
        );
        this.products = products;
        this.audits = audits;
    }

    public void register(long id, String name) {
        tx.executeWithoutResult(status -> {
            products.insert(id, name);
            audits.insert(id, "CREATED");
        });
    }
}
```

Callback kết thúc thành công thì Spring hoàn tất theo chính sách; exception runtime truyền ra làm rollback theo cơ chế transaction template. Mapper vẫn dùng template/session do MyBatis-Spring quản lý.

`TransactionTemplate` mặc định có thể tham gia giao dịch đang tồn tại, nên không phải mọi callback đều tạo một commit vật lý mới. Nếu callback chỉ tham gia transaction ngoài, quyền quyết định cuối cùng vẫn thuộc ranh giới ngoài.

Khi thực sự muốn đánh dấu rollback mà không ném exception, có thể dùng `status.setRollbackOnly()` trong callback. Cần thiết kế kết quả trả về để bên gọi hiểu thao tác không được commit; một giá trị thành công thông thường sau rollback sẽ làm hợp đồng API khó hiểu.

Trong một transaction chung, rollback-only không có nghĩa “chỉ bỏ câu lệnh cuối”. Nó đánh dấu giao dịch liên quan không được commit theo chính sách đang dùng.

## 10. Không vượt xuống connection để commit hoặc close

Các cách sau có thể phá vỡ quyền sở hữu tài nguyên:

```java
// Không điều khiển thủ công connection thuộc giao dịch Spring.
sqlSessionTemplate.getConnection().commit();
sqlSessionTemplate.getConnection().rollback();
sqlSessionTemplate.getConnection().close();
```

Lấy connection từ template để giữ sử dụng sau lời gọi còn không phải cách thiết lập một vòng đời JDBC rõ ràng: session thực tế có thể được template giải phóng theo ngữ cảnh của lời gọi.

Không dùng `setAutoCommit(true)` để ép một phần công việc hoàn tất sớm. Nó có thể làm giao dịch của Spring không còn đúng với trạng thái connection mà framework kỳ vọng.

Nếu cần phối hợp MyBatis với JDBC, ưu tiên `JdbcTemplate` trên cùng datasource giao dịch. Khi cần API thấp hơn, phải dùng cơ chế quản lý tài nguyên Spring đúng hợp đồng, chẳng hạn `DataSourceUtils`, và không tự commit/rollback tài nguyên đang do Spring quản lý.

`Connection.close()` đối với pool thường là trả connection về pool chứ không nhất thiết đóng socket vật lý. Nhưng application code vẫn không có quyền trả sớm một connection mà transaction manager còn đang sử dụng.

## 11. Flush batch khác commit

Trong BATCH executor:

```java
batchSqlSessionTemplate.flushStatements();
```

làm các lệnh đang chờ được gửi thực thi. Nó tạo điểm phát hiện lỗi và giúp quản lý phần dữ liệu còn chờ phía executor/driver, nhưng không kết thúc transaction Spring.

Ví dụ:

```text
BEGIN
  Insert 500 dòng -> flush thành công
  Insert 500 dòng -> flush thành công
  Insert nhóm sau -> lỗi
ROLLBACK
```

Các DML có tính giao dịch của hai nhóm đã flush vẫn thuộc cùng rollback nếu chưa có commit riêng.

Nếu muốn giữ các nhóm đã hoàn tất khi nhóm sau thất bại, phải thiết kế mỗi nhóm là một transaction riêng. Không thể tạo hành vi đó chỉ bằng cách flush nhiều lần hoặc tự gọi commit trên template.

Lỗi cũng có thể xuất hiện khi proxy đang hoàn tất transaction sau khi thân service đã trả về. Bên gọi chỉ nên công bố thành công sau khi lời gọi giao dịch mà nó phụ thuộc đã hoàn tất.

## 12. Propagation quyết định ranh giới quyền sở hữu

| Propagation hoặc tình huống | Hệ quả với commit/rollback |
|---|---|
| `REQUIRED`, chưa có transaction | Tạo transaction mới theo manager được chọn |
| `REQUIRED`, đã có transaction phù hợp | Tham gia; phương thức trong không tự commit độc lập |
| `REQUIRES_NEW` | Transaction trong độc lập; commit của nó không bị hủy bởi rollback transaction ngoài |
| `NESTED` khi manager hỗ trợ | Thường dựa vào savepoint JDBC; không tương đương một session độc lập |
| Không có transaction đang hoạt động | Các thao tác template được hoàn tất theo vòng đời riêng |

Không dùng `REQUIRES_NEW` chỉ để “có chỗ gọi commit”. Đây là quyết định làm thay đổi tính nguyên tử, thời điểm dữ liệu trở nên bền vững và nhu cầu connection.

Với `NESTED`, rollback về savepoint không có nghĩa mọi trạng thái Java, local cache hoặc batch đang chờ cũng tự trở về đúng như một session riêng. Khi phối hợp MyBatis, cần kiểm chứng hành vi cụ thể và tránh giả định savepoint là cơ chế sao lưu toàn bộ session.

Một giao dịch JDBC thông thường gắn với luồng hiện tại. Đưa mapper call sang `@Async`, `CompletableFuture` hoặc một luồng khác không tự chuyển quyền quản lý transaction từ luồng gốc sang đó.

## 13. `readOnly=true` không phải chế độ chạy thử rồi rollback

```java
@Transactional(readOnly = true)
public void previewImport() {
    // Không dùng thuộc tính readOnly để thay cho chiến lược rollback.
}
```

Thuộc tính read-only có thể là gợi ý hoặc được thực thi chặt hơn tùy manager, driver và cơ sở dữ liệu. Nó không mặc định yêu cầu rollback khi phương thức kết thúc.

Nếu muốn chạy một giao dịch rồi chủ động hủy theo hợp đồng thử nghiệm, hãy dùng cơ chế rollback rõ ràng hoặc thiết kế quy trình preview chỉ đọc. Không dựa vào tên “read-only” để bảo đảm dữ liệu ghi thử sẽ biến mất.

Tương tự, `readOnly` trên cấu hình cache MyBatis là khái niệm khác: nó liên quan đến chính sách chia sẻ/sao chép đối tượng cache, không sở hữu commit hay rollback của connection.

## 14. Kiểm thử đúng quyền quản lý

Một kiểm thử tích hợp có ý nghĩa nên kiểm tra:

1. Hai mapper ghi thành công trong một service và dữ liệu tồn tại sau khi lời gọi hoàn tất.
2. Mapper thứ hai thất bại, dữ liệu của mapper thứ nhất không còn sau rollback.
3. Checked exception được cấu hình rollback đúng theo hợp đồng.
4. Phương thức ngoài transaction không tự có tính nguyên tử cho nhiều mapper call.
5. Một service `REQUIRED` tham gia transaction ngoài không commit riêng khi kết thúc.
6. Nếu dùng `REQUIRES_NEW`, dữ liệu transaction trong tồn tại theo chính sách độc lập đã chọn.

Nên đọc lại dữ liệu từ một transaction/connection mới sau khi lời gọi cần kiểm tra đã hoàn tất. Nếu chính test có `@Transactional`, service có thể đang tham gia transaction test và chưa có commit thật. Hãy chủ động kiểm soát ranh giới đó thay vì để việc tự rollback của test che khuất hành vi service.

Mock mapper có thể kiểm tra trình tự hoặc quy tắc nghiệp vụ, nhưng không chứng minh transaction manager thực sự commit/rollback đúng connection.

## 15. Chẩn đoán theo triệu chứng

| Triệu chứng | Hướng kiểm tra |
|---|---|
| `UnsupportedOperationException` khi commit/close | Application code đang gọi API bị cấm trên `SqlSessionTemplate` |
| Có sản phẩm nhưng không có audit sau lỗi | Thiếu transaction thật, chọn sai manager hoặc đường gọi ngoài tài nguyên được quản lý |
| Không có rollback khi gọi phương thức nội bộ | Self-invocation không đi qua proxy trong mô hình Spring thông thường |
| Lỗi chỉ xuất hiện khi service đã chạy xong thân phương thức | Lỗi flush/commit trong bước hoàn tất transaction |
| Báo rollback-only hoặc lỗi hoàn tất dù đã bắt exception | Một phần giao dịch đã bị đánh dấu không được commit; bắt lỗi không xóa trạng thái đó |
| Connection bị đóng hoặc trở về pool quá sớm | Code tự close connection/session mà Spring còn sở hữu |
| Hết connection khi dùng transaction lồng độc lập | Transaction ngoài vẫn giữ connection trong lúc `REQUIRES_NEW` cần connection khác |
| Flush thành công nhưng dữ liệu biến mất sau lỗi | Flush chưa commit; rollback chung vẫn có hiệu lực |

Khi lỗi kết nối xảy ra quanh thời điểm commit, ứng dụng còn cần phân biệt “chắc chắn rollback” với “chưa xác định được kết quả commit”. Không phát lại mù một nghiệp vụ có thể đã được lưu; thiết kế chạy lại cần dựa trên khóa định danh, tính idempotent và đối chiếu trạng thái phù hợp.

Trong môi trường Spring, service sở hữu quyết định nghiệp vụ về ranh giới giao dịch, còn framework sở hữu thao tác hoàn tất tài nguyên. Giữ ranh giới này nhất quán giúp nhiều mapper phối hợp đúng, rollback có thể dự đoán và session được giải phóng theo đúng vòng đời.