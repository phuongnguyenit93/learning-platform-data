# Quản lý batch executor khi tham gia giao dịch Spring

Batch executor của MyBatis giúp gom nhiều lần thực thi DML thành các lệnh JDBC batch. Khi ứng dụng dùng Spring để quản lý giao dịch, việc gom lệnh và việc kết thúc giao dịch thuộc hai tầng khác nhau: MyBatis quản lý hàng đợi batch, còn transaction manager của Spring quyết định commit hoặc rollback connection.

Hiểu rõ sự phân chia này giúp tránh ba lỗi thường gặp: tưởng rằng gọi mapper thành công nghĩa là dữ liệu đã được ghi; tưởng rằng `flushStatements()` đã commit; và dùng mapper BATCH lẫn mapper SIMPLE trong cùng giao dịch mà không kiểm soát cách chúng lấy `SqlSession`.

Bài học tập trung vào ứng dụng Java dùng MyBatis-Spring hoặc MyBatis Spring Boot Starter, một cơ sở dữ liệu hỗ trợ giao dịch và transaction manager JDBC của Spring.

## 1. Bốn thành phần phối hợp với nhau

| Thành phần | Trách nhiệm trong giao dịch |
|---|---|
| Mapper proxy | Chuyển lời gọi phương thức Java thành mapped statement và tham số SQL |
| `SqlSessionTemplate` | Cung cấp cách sử dụng `SqlSession` an toàn khi tích hợp Spring; lấy session phù hợp với giao dịch hiện tại |
| `ExecutorType.BATCH` | Giữ các thao tác update/insert/delete trong JDBC batch và thực thi chúng khi cần flush |
| Transaction manager của Spring | Quản lý connection được ràng buộc với giao dịch và quyết định commit/rollback vật lý |

`SqlSessionTemplate` có thể được chia sẻ giữa các luồng. Một `SqlSession` lấy trực tiếp từ `SqlSessionFactory.openSession()` không có cùng cam kết đó. Với tích hợp Spring, application code nên dùng mapper qua template thay vì tự mở, giữ và đóng session.

Trong một giao dịch Spring, MyBatis-Spring thường tái sử dụng một session được ràng buộc theo `SqlSessionFactory` và giao dịch hiện tại. Session này có loại executor cố định. Nó cũng dùng connection gắn với giao dịch Spring nếu cấu hình transaction factory và `DataSource` tương thích.

```mermaid
sequenceDiagram
    participant Caller as Bên gọi
    participant Proxy as Proxy giao dịch Spring
    participant Service as ImportService
    participant Session as Mapper / SqlSessionTemplate BATCH
    participant DB as Cơ sở dữ liệu
    Caller->>Proxy: importProducts(rows)
    Proxy->>Service: bắt đầu phương thức trong giao dịch
    loop Mỗi sản phẩm
        Service->>Session: insert(row)
        Note over Session: đưa tham số vào JDBC batch
    end
    Service->>Session: flushStatements()
    Session->>DB: executeBatch()
    Note over DB: DML đã thực thi nhưng giao dịch còn mở
    Service-->>Proxy: kết thúc bình thường
    Proxy->>Session: đồng bộ kết thúc SqlSession
    Note over Session: flush phần batch còn lại nếu có
    Proxy->>DB: commit connection
    Proxy-->>Caller: trả về thành công
```

Sơ đồ thể hiện luồng thành công thông thường; lỗi tại flush hoặc lúc hoàn tất giao dịch có thể khiến lời gọi cuối cùng ném exception thay vì trả về thành công.

## 2. Phân biệt đưa vào batch, flush và commit

Ba mốc dưới đây không thay thế được nhau.

| Mốc | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Mapper `insert()` đã trả về | MyBatis đã tiếp nhận thao tác vào batch hoặc hoàn thành phần chuẩn bị cần thiết | Chưa chắc SQL đã được gửi và cơ sở dữ liệu chấp nhận |
| `flushStatements()` thành công | Những batch đang chờ đã được yêu cầu thực thi; có thể nhận `BatchResult` | Chưa commit giao dịch Spring |
| Phương thức giao dịch được gọi qua proxy đã trả về thành công | Spring đã hoàn tất bước commit thông thường trước khi trả điều khiển cho bên gọi | Không bảo đảm dữ liệu sẽ tồn tại nếu sau đó có tác nhân khác thay đổi |

Trong BATCH executor, giá trị `int` trả về từ mapper update không phải số dòng bị ảnh hưởng cuối cùng. MyBatis có thể trả về một giá trị đánh dấu nội bộ vì JDBC chưa thực thi batch. Không cộng các giá trị này để báo số dòng nhập thành công.

`flushStatements()` làm giảm phần dữ liệu đang chờ ở phía executor/driver và tạo một điểm phát hiện lỗi. Nó không:

- Làm cho các dòng trước đó tồn tại độc lập với rollback của giao dịch hiện tại.
- Giải phóng mọi khóa hoặc tài nguyên gắn với giao dịch cơ sở dữ liệu.
- Chia một giao dịch lớn thành nhiều giao dịch nhỏ.

Ví dụ, flush sau mỗi 500 dòng trong một giao dịch 10.000 dòng vẫn cho một giao dịch 10.000 dòng. Nếu lỗi ở dòng 9.999 và toàn bộ giao dịch rollback, những DML đã thực thi ở các lần flush trước cũng bị rollback, với điều kiện bảng và các thao tác liên quan có tính giao dịch.

## 3. Cấu hình một đường truy cập BATCH rõ ràng

Ví dụ sau dành riêng package `com.example.importing.mapper` cho mapper chạy bằng BATCH. `SqlSessionFactory` được MyBatis Spring Boot Starter cấu hình từ cùng `DataSource` mà transaction manager sử dụng.

```java
package com.example.importing.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@MapperScan(
    basePackages = "com.example.importing.mapper",
    sqlSessionTemplateRef = "batchSqlSessionTemplate"
)
public class ImportPersistenceConfig {

    @Bean("batchSqlSessionTemplate")
    public SqlSessionTemplate batchSqlSessionTemplate(
            SqlSessionFactory sqlSessionFactory) {
        return new SqlSessionTemplate(sqlSessionFactory, ExecutorType.BATCH);
    }

    @Bean("importTransactionManager")
    public PlatformTransactionManager importTransactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Nếu ứng dụng đã có transaction manager thích hợp, hãy tái sử dụng nó và dùng đúng tên bean trong `@Transactional`; không cần tạo thêm manager chỉ vì sử dụng BATCH. Với nhiều `DataSource` hoặc nhiều factory, thêm `@Qualifier` để quan hệ giữa factory, template và transaction manager không phụ thuộc vào lựa chọn bean mặc định.

Những điều kiện cần kiểm tra:

1. `SqlSessionFactory` và transaction manager dùng đúng `DataSource` của cùng tài nguyên giao dịch. Hai pool cùng trỏ đến một URL cơ sở dữ liệu vẫn có thể cung cấp hai connection và hai giao dịch khác nhau.
2. Factory sử dụng tích hợp giao dịch của MyBatis-Spring, thông thường là `SpringManagedTransactionFactory`. Không thay bằng transaction factory tự quản lý JDBC trong cấu hình này.
3. Mapper import được scan qua `batchSqlSessionTemplate`. Chỉ inject template BATCH vào service không làm mapper đã gắn với template khác đổi executor.
4. Không scan cùng mapper package qua nhiều cấu hình khiến bean mapper bị đăng ký chồng hoặc gắn nhầm template.

Nếu ứng dụng có cả template SIMPLE và BATCH, hãy đặt tên rõ ràng, khai báo đường scan tương ứng và inject bằng qualifier. Trong Spring Boot, tự khai báo template có thể ảnh hưởng đến các bean được tự động cấu hình; cần kiểm tra wiring thực tế thay vì giả định luôn có thêm một template mặc định.

## 4. Một service import trong một giao dịch

Dữ liệu ví dụ có khóa `sku` do đầu vào cung cấp, nên không phụ thuộc vào việc lấy khóa tự sinh ngay sau mỗi insert.

```java
package com.example.importing.model;

import java.math.BigDecimal;

public record ImportProduct(String sku, String name, BigDecimal price) {
}
```

Mapper dùng cùng một hình dạng SQL cho mọi dòng:

```java
package com.example.importing.mapper;

import com.example.importing.model.ImportProduct;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;

public interface ProductImportMapper {

    @Insert("""
        INSERT INTO product (sku, display_name, price)
        VALUES (#{row.sku}, #{row.name}, #{row.price})
        """)
    void insert(@Param("row") ImportProduct row);
}
```

Service điều khiển thời điểm flush, còn Spring quản lý ranh giới giao dịch:

```java
package com.example.importing.service;

import java.util.List;

import com.example.importing.mapper.ProductImportMapper;
import com.example.importing.model.ImportProduct;
import org.mybatis.spring.SqlSessionTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductImportService {
    private static final int FLUSH_SIZE = 500;

    private final ProductImportMapper mapper;
    private final SqlSessionTemplate batchTemplate;

    public ProductImportService(
            ProductImportMapper mapper,
            @Qualifier("batchSqlSessionTemplate")
            SqlSessionTemplate batchTemplate) {
        this.mapper = mapper;
        this.batchTemplate = batchTemplate;
    }

    @Transactional(transactionManager = "importTransactionManager")
    public void importProducts(List<ImportProduct> rows) {
        int pending = 0;

        for (ImportProduct row : rows) {
            mapper.insert(row);
            pending++;

            if (pending == FLUSH_SIZE) {
                batchTemplate.flushStatements();
                pending = 0;
            }
        }

        if (pending > 0) {
            batchTemplate.flushStatements();
        }
    }
}
```

Các mã Java sử dụng text block và record nên giả định Java 17 trở lên. `FLUSH_SIZE = 500` chỉ là giá trị minh họa; lựa chọn thực tế phụ thuộc kích thước tham số, driver, giới hạn bộ nhớ và hành vi cơ sở dữ liệu.

Điểm quan trọng của ví dụ là mapper và lời gọi `flushStatements()` đi qua template có cùng factory và cùng executor BATCH. Nếu dùng nhầm template SIMPLE để flush, ứng dụng có thể gặp lỗi đổi executor trong giao dịch thay vì flush đúng session import.

Lần flush cuối không bắt buộc cho việc commit thông thường: MyBatis-Spring sẽ đồng bộ session và flush phần còn chờ khi giao dịch hoàn tất. Gọi tường minh giúp đặt phần lớn lỗi thực thi batch vào vị trí dễ quan sát trong service và lấy kết quả khi cần. Nó không bảo đảm mọi lỗi sẽ xuất hiện trước khi service kết thúc; lỗi commit hoặc constraint được kiểm tra muộn vẫn có thể xuất hiện lúc hoàn tất giao dịch.

Không gọi `commit()`, `rollback()` hay `close()` trên `SqlSessionTemplate`. Template không cho application code tự điều khiển các thao tác này. Spring và MyBatis-Spring sẽ quản lý chúng theo vòng đời giao dịch.

## 5. Đảm bảo giao dịch thực sự có hiệu lực

### 5.1. Gọi qua proxy Spring

Với cách dùng proxy thông thường của Spring, `@Transactional` chỉ có hiệu lực khi lời gọi đi qua proxy. Trường hợp sau không tạo ranh giới giao dịch như nhiều người kỳ vọng:

```java
@Service
public class IncorrectImportService {
    public void runImport(List<ImportProduct> rows) {
        this.writeRows(rows); // Self-invocation: không đi qua proxy.
    }

    @Transactional(transactionManager = "importTransactionManager")
    public void writeRows(List<ImportProduct> rows) {
        // Gọi mapper BATCH ở đây không bảo đảm có giao dịch Spring.
    }
}
```

Đặt phương thức giao dịch ở một bean khác rồi gọi qua bean đó, hoặc dùng `TransactionTemplate` để thể hiện ranh giới giao dịch bằng mã. Đừng tự tạo service bằng `new` rồi kỳ vọng Spring áp dụng annotation.

### 5.2. Giao dịch không tự truyền sang luồng khác

Trong mô hình JDBC thông thường, trạng thái giao dịch Spring gắn với luồng hiện tại. `parallelStream()`, `CompletableFuture` hoặc tác vụ `@Async` không tự thừa hưởng connection và session của luồng gọi.

Nếu cần chạy nhiều chunk song song, mỗi tác vụ phải có giao dịch riêng được thiết lập qua cơ chế Spring phù hợp. Đồng thời cần giới hạn số tác vụ theo connection pool, tải ghi và khả năng khóa của cơ sở dữ liệu. Không truyền một `SqlSession` tự mở giữa các luồng.

### 5.3. Không chạy import dưới giao dịch chỉ đọc

Không dùng `@Transactional(readOnly = true)` cho phương thức ghi batch. Cách thực thi read-only tùy transaction manager, driver và cơ sở dữ liệu; nó có thể chỉ là gợi ý hoặc có thể ngăn ghi. Nó không phải cơ chế “chạy thử rồi tự rollback”.

Nếu phương thức BATCH tham gia giao dịch đã tồn tại với propagation mặc định `REQUIRED`, các thuộc tính của giao dịch vật lý bên ngoài vẫn chi phối. Annotation của phương thức bên trong không tự biến một giao dịch đang tồn tại thành giao dịch ghi độc lập.

### 5.4. Không có giao dịch thì batch khó có giá trị mong muốn

Khi dùng `SqlSessionTemplate` ngoài giao dịch Spring, mỗi thao tác được template hoàn tất và đóng session theo vòng đời riêng, kèm commit khi cần. Nhiều lần gọi mapper liên tiếp không mặc nhiên chia sẻ một hàng đợi batch dài.

Vì vậy, việc cấu hình `ExecutorType.BATCH` mà thiếu ranh giới giao dịch có thể khiến ứng dụng vẫn thực thi gần như từng lời gọi riêng lẻ. Đây còn là khác biệt về tính nguyên tử: một lỗi ở giữa không rollback được những thao tác đã hoàn tất trước đó.

## 6. Không đổi executor giữa một giao dịch đã gắn session

Giả sử hai template cùng dùng một `SqlSessionFactory`:

```java
SqlSessionTemplate simple =
    new SqlSessionTemplate(factory, ExecutorType.SIMPLE);

SqlSessionTemplate batch =
    new SqlSessionTemplate(factory, ExecutorType.BATCH);
```

Nếu trong cùng giao dịch Spring, một thao tác đã gắn session SIMPLE vào factory này, thao tác tiếp theo yêu cầu BATCH không thể thay executor của session đang có. MyBatis-Spring sẽ từ chối và thường báo lỗi có ý nghĩa: `Cannot change the ExecutorType when there is an existing transaction`.

Thứ tự ngược lại cũng gây vấn đề: bắt đầu bằng BATCH rồi gọi mapper gắn với SIMPLE trong cùng giao dịch. Việc cả hai mapper đều “chỉ dùng MyBatis” không làm hai executor tương thích.

Các cách thiết kế phù hợp:

- Cho toàn bộ mapper tham gia ca sử dụng này dùng BATCH, kể cả các truy vấn cần chạy trong chính giao dịch đó.
- Đặt import vào ranh giới giao dịch riêng nếu nghiệp vụ cho phép commit độc lập.
- Dùng các giao dịch tuần tự riêng biệt khi không cần một đơn vị nguyên tử chung.

Không đổi `defaultExecutorType` trong đối tượng cấu hình toàn cục ở thời gian chạy để chữa lỗi; cấu hình dùng chung và session đã tạo không phù hợp với cách chuyển đổi đó.

Một factory khác có thể tạo khóa quản lý session khác và tránh đúng lỗi đổi executor, nhưng tự tạo thêm factory không phải giải pháp kiến trúc mặc định. Nó làm phức tạp transaction, cache và wiring; cần thiết kế chủ động nếu thực sự phải sử dụng.

`REQUIRES_NEW` cũng không phải cách sửa tự động cho mọi lỗi executor. Nó tạo giao dịch vật lý mới, đình chỉ giao dịch ngoài và có thể cần thêm connection trong khi connection ngoài vẫn được giữ. Giao dịch trong đã commit sẽ không bị rollback theo giao dịch ngoài.

## 7. Truy vấn trong BATCH có thể gây flush sớm

BATCH executor vẫn hỗ trợ select. Khi truy vấn thực sự đi xuống executor để đọc từ cơ sở dữ liệu, nó flush các batch đang chờ trước khi thực thi truy vấn. Hệ quả là một truy vấn xen giữa vòng lặp có thể làm batch bị chia nhỏ hơn dự kiến.

```java
for (ImportProduct row : rows) {
    mapper.insert(row);
    // Nếu thực hiện một SELECT xuống DB ở đây,
    // các DML đang chờ có thể bị flush mỗi vòng.
}
```

Không dùng select như một cách biểu đạt ngầm cho “flush ngay”; cache và đường thực thi truy vấn khiến cách hiểu đó khó kiểm soát. Khi cần một mốc flush rõ ràng, hãy gọi `flushStatements()`.

Nếu nghiệp vụ cần kiểm tra trước khi ghi, cân nhắc tải tập khóa tham chiếu cần thiết trước vòng lặp hoặc truy vấn theo nhóm. Cần giữ constraint ở cơ sở dữ liệu để bảo vệ tính đúng đắn khi có thao tác cạnh tranh; kiểm tra trước trong Java không loại bỏ race condition.

Với khóa tự sinh, thời điểm gán khóa phụ thuộc chiến lược tạo khóa. Nếu dùng JDBC generated keys, không giả định khóa đã có sau từng lần gọi mapper BATCH; chúng thường chỉ được xử lý khi batch thực thi và còn phụ thuộc hỗ trợ của driver. Cơ chế như `selectKey` chạy trước insert có hành vi khác. Nếu phải dùng khóa cha để tạo bản ghi con, hãy thiết kế thứ tự và điểm flush phù hợp.

## 8. Flush nhiều lần vẫn là một đơn vị rollback

Trong ví dụ 1.200 dòng, giả sử flush mỗi 500 dòng:

```text
Bắt đầu giao dịch
  Dòng 1–500       -> flush A thành công
  Dòng 501–1.000   -> flush B thành công
  Dòng 1.001–1.200 -> flush C lỗi do trùng SKU
Rollback giao dịch
```

Nếu exception được truyền ra và transaction manager rollback giao dịch, dữ liệu của A và B cũng bị rollback. Cơ sở dữ liệu có thể đã thực thi một phần C trước khi JDBC báo lỗi; các thay đổi có tính giao dịch trong C cũng thuộc cùng rollback.

Tính chất này không bao trùm tác dụng phụ ngoài giao dịch: gọi HTTP, gửi email, ghi file hoặc thao tác trên tài nguyên không tham gia giao dịch không được hoàn tác chỉ vì JDBC rollback. Với sự kiện cần phát sau commit, có thể dùng cơ chế sự kiện sau commit hoặc mẫu outbox có giao dịch theo yêu cầu của hệ thống.

### 8.1. Không nuốt lỗi batch

Đoạn mã sau tạo cảm giác service đã xử lý được lỗi, trong khi trạng thái giao dịch có thể không còn thích hợp để tiếp tục:

```java
try {
    batchTemplate.flushStatements();
} catch (RuntimeException ex) {
    log.warn("Batch bị lỗi", ex);
    // Tiếp tục và trả kết quả thành công là sai hợp đồng nghiệp vụ.
}
```

Tùy nguồn lỗi và cơ sở dữ liệu, giao dịch có thể đã bị đánh dấu rollback-only, đã mất khả năng tiếp tục, hoặc vẫn chứa một phần thao tác đã thực thi. Không dựa vào một hành vi duy nhất cho mọi driver.

Thông thường, hãy bổ sung ngữ cảnh rồi ném lại exception để Spring quyết định rollback:

```java
try {
    batchTemplate.flushStatements();
} catch (RuntimeException ex) {
    throw new IllegalStateException(
        "Không thể thực thi chunk import hiện tại", ex);
}
```

MyBatis-Spring có thể dịch exception từ tầng persistence/JDBC sang hệ thống `DataAccessException` của Spring. Khi chẩn đoán, cần xem nguyên nhân gốc thay vì chỉ tên exception ngoài cùng.

Theo quy tắc mặc định, Spring rollback với `RuntimeException` và `Error`. Nếu service dùng checked exception để biểu diễn thất bại cần rollback, hãy khai báo phù hợp, ví dụ `@Transactional(rollbackFor = ImportRejectedException.class)`. Không chuyển lỗi batch thành checked exception mà quên điều chỉnh quy tắc rollback.

### 8.2. Lỗi có thể nằm ở ranh giới commit

Đoạn `try/catch` bên trong thân phương thức không bao phủ toàn bộ commit do proxy thực hiện sau khi phương thức trả về. Một lỗi ở bước hoàn tất giao dịch có thể chỉ được bên gọi proxy quan sát.

Do đó, chỉ công bố tác vụ thành công sau khi lời gọi giao dịch hoàn tất. Khi retry, hãy retry cả đơn vị giao dịch phù hợp, có khóa định danh hoặc cơ chế chống ghi lặp. Không phát lại mù phần “có vẻ chưa chạy” dựa trên suy đoán từ một exception.

## 9. Khi nào cần giao dịch riêng cho từng chunk?

Nếu yêu cầu là “lỗi một dòng thì hủy toàn bộ file”, một giao dịch chung có ý nghĩa rõ ràng. Nếu yêu cầu là “giữ các chunk đã nhập, báo chunk lỗi để chạy lại”, hãy tạo giao dịch riêng cho từng chunk.

| Thiết kế | Tính nguyên tử | Đặc điểm cần chấp nhận |
|---|---|---|
| Một transaction, nhiều flush | Toàn bộ tác vụ | Giao dịch có thể dài, giữ khóa và tài nguyên lâu |
| Mỗi chunk một transaction | Mỗi chunk | Các chunk đã commit vẫn tồn tại nếu chunk sau lỗi |
| Mỗi dòng một transaction | Mỗi dòng | Chi phí giao dịch cao, ít cơ hội tận dụng batch qua nhiều dòng |

Một thiết kế dễ kiểm soát là coordinator không có giao dịch ngoài, gọi một bean writer có giao dịch cho mỗi chunk:

```java
@Service
public class ImportCoordinator {
    private final ProductImportService writer;

    public ImportCoordinator(ProductImportService writer) {
        this.writer = writer;
    }

    // Phải được gọi từ đường xử lý không có transaction bao ngoài
    // nếu muốn mỗi lần writer được gọi là một transaction riêng.
    public void importChunks(List<List<ImportProduct>> chunks) {
        for (List<ImportProduct> chunk : chunks) {
            writer.importProducts(chunk);
        }
    }
}
```

`ProductImportService` ở ví dụ trước dùng `REQUIRED`, nên nếu coordinator thực tế bị gọi trong một giao dịch ngoài, các chunk sẽ cùng tham gia giao dịch đó. Hãy kiểm soát hợp đồng này ở đường gọi; nếu nghiệp vụ yêu cầu chunk luôn độc lập kể cả khi có giao dịch ngoài, khai báo `REQUIRES_NEW` trên writer và đánh giá nhu cầu connection, khóa cùng hậu quả commit độc lập.

Ranh giới chunk nên gắn với trạng thái tiến độ và khả năng chạy lại. Chẳng hạn, mã import cộng số thứ tự dòng có thể tạo khóa duy nhất giúp retry không chèn trùng. Việc ghi tiến độ của chunk nên thống nhất với commit dữ liệu của chính chunk đó.

## 10. Đọc kết quả batch đúng cách

`flushStatements()` trả về `List<BatchResult>`. Một phần tử thường đại diện cho một nhóm statement mà MyBatis đã gom; nó không tương ứng cố định với một chunk nghiệp vụ.

MyBatis gom theo mapped statement và SQL thực tế liên tiếp. Nếu SQL động làm hình dạng SQL thay đổi, hoặc các loại statement được gọi xen kẽ, một lần flush có thể tạo nhiều nhóm batch.

```java
List<org.apache.ibatis.executor.BatchResult> results =
    batchTemplate.flushStatements();

for (org.apache.ibatis.executor.BatchResult result : results) {
    int[] counts = result.getUpdateCounts();
    for (int count : counts) {
        if (count == java.sql.Statement.SUCCESS_NO_INFO) {
            // JDBC xác nhận thành công nhưng không cho số dòng chính xác.
        } else if (count == java.sql.Statement.EXECUTE_FAILED) {
            // Một phần tử được đánh dấu thất bại nếu driver trả thông tin này.
        } else if (count >= 0) {
            // Số dòng ảnh hưởng do driver cung cấp.
        }
    }
}
```

Khi driver ném `BatchUpdateException`, lời gọi flush có thể ném exception trước khi trả danh sách kết quả bình thường. Thông tin update counts một phần cần được đọc từ chuỗi nguyên nhân JDBC khi chẩn đoán, và cách driver dừng hay tiếp tục batch sau lỗi có thể khác nhau.

Không đồng nhất “số phần tử đã được JDBC xử lý” với “số bản ghi đã commit”. Nếu giao dịch sau đó rollback, các kết quả thực thi trước đó không đại diện cho dữ liệu đã lưu bền vững.

## 11. Kiểm thử đúng ranh giới giao dịch

Một kiểm thử tích hợp hữu ích cần cơ sở dữ liệu có hành vi tương thích môi trường triển khai. Cơ sở dữ liệu nhúng có thể không tái hiện đúng hỗ trợ batch, generated keys, constraint hoặc giới hạn của driver sản xuất.

Các kịch bản quan trọng:

1. **Thành công qua nhiều lần flush:** gọi service qua bean Spring, nhập nhiều hơn `FLUSH_SIZE`, đợi lời gọi hoàn tất rồi truy vấn kiểm tra dữ liệu từ một giao dịch mới.
2. **Lỗi sau một lần flush thành công:** tạo lỗi constraint ở nhóm sau, xác nhận toàn bộ giao dịch chung không để lại dữ liệu của nhóm trước.
3. **Trộn executor:** tái hiện SIMPLE rồi BATCH trên cùng factory trong một giao dịch, xác nhận cấu hình hoặc thiết kế hiện tại không vô tình rơi vào trường hợp này.
4. **Checked exception nghiệp vụ:** phát sinh lỗi theo đúng hợp đồng và kiểm tra quy tắc rollback đã khai báo.
5. **Giao dịch từng chunk:** làm chunk thứ hai thất bại, kiểm tra chunk đầu tồn tại nếu đó là chính sách commit đã chọn.

Nếu bản thân phương thức test được đánh dấu `@Transactional`, lời gọi service với `REQUIRED` có thể tham gia giao dịch test thay vì tạo một lần commit thật. Test cũng có thể tự rollback khi kết thúc. Vì vậy, để kiểm tra commit hoặc rollback của chính service, hãy gọi từ test không có giao dịch bao ngoài, hoặc chủ động kết thúc giao dịch test trước khi xác minh bằng giao dịch mới.

Đừng chỉ đếm số lần mapper được gọi trong mock test để kết luận batch hoạt động. Cần quan sát được việc gửi batch, trạng thái dữ liệu và ranh giới commit/rollback trong kiểm thử tích hợp.

## 12. Chẩn đoán các triệu chứng thường gặp

| Triệu chứng | Hướng kiểm tra |
|---|---|
| BATCH nhưng vẫn giống ghi từng dòng | Giao dịch có thật sự có hiệu lực, có self-invocation hoặc select xen giữa không? |
| Báo không đổi được `ExecutorType` | Mapper nào đã mở session trước, template nào gắn với từng mapper, có cùng factory không? |
| Lỗi xuất hiện sau vòng lặp | Batch chỉ thực thi khi flush hoặc khi transaction hoàn tất |
| Flush thành công nhưng không thấy dữ liệu ở connection khác | Giao dịch chưa commit; khả năng quan sát còn phụ thuộc isolation của cơ sở dữ liệu |
| Có dữ liệu còn lại sau lỗi import | Có giao dịch từng chunk, lời gọi ngoài transaction, nuốt lỗi hoặc tài nguyên không có tính giao dịch không? |
| Hết connection khi thêm `REQUIRES_NEW` | Giao dịch ngoài giữ connection trong khi giao dịch trong cần thêm connection |
| Bộ nhớ giảm sau flush nhưng khóa vẫn giữ lâu | Flush không kết thúc transaction; cần đánh giá ranh giới commit |
| ID chưa được gán ngay sau insert | Kiểm tra chiến lược generated keys, điểm flush và hỗ trợ của driver |

Nhật ký hữu ích nên ghi mã tác vụ import, số thứ tự chunk, phạm vi dòng đầu vào và thời điểm flush. Có thể ghi số nhóm `BatchResult` và kết quả JDBC nếu phù hợp, đồng thời tránh log nguyên dữ liệu nhạy cảm. Tách thời gian chuẩn bị dữ liệu, thời gian flush và thời gian hoàn tất giao dịch giúp xác định đúng phần chậm.

## 13. Nguyên tắc áp dụng

Để quản lý batch executor trong giao dịch Spring, hãy xác định đơn vị cần nguyên tử trước, gắn mapper với một template BATCH rõ ràng và để transaction manager quản lý connection. Dùng flush để điều khiển kích thước phần công việc đang chờ và điểm phát hiện lỗi; dùng ranh giới giao dịch để quyết định phần dữ liệu nào được commit cùng nhau.

Một thiết kế nhất quán cần trả lời được bốn điều: mapper đang dùng executor nào, session đang thuộc giao dịch nào, lần flush gần nhất đã thực thi phần nào và lỗi tiếp theo sẽ rollback đến đâu.