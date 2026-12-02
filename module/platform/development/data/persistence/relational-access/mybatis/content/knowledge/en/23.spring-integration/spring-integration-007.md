# Cấu hình transaction manager dùng cùng DataSource

Trong một ứng dụng MyBatis tích hợp Spring, `@Transactional` chỉ điều phối đúng các thao tác Mapper khi transaction manager và `SqlSessionFactory` cùng tham gia một tài nguyên `DataSource` phù hợp. Cùng địa chỉ cơ sở dữ liệu hoặc cùng tài khoản đăng nhập chưa đủ để bảo đảm điều đó.

Mục tiêu của cấu hình là để transaction manager mở giao dịch trên một kết nối, còn MyBatis lấy đúng kết nối đang gắn với giao dịch ấy. Khi cấu hình đúng, nhiều statement trong một đơn vị nghiệp vụ có thể commit hoặc rollback cùng nhau mà service không phải quản lý `SqlSession` thủ công.

## 1. Vì sao phải dùng cùng DataSource?

Với giao dịch JDBC cục bộ, Spring quản lý kết nối theo nguồn dữ liệu. Transaction manager lấy kết nối từ `DataSource`, thiết lập trạng thái giao dịch và gắn tài nguyên đó với ngữ cảnh thực thi hiện tại.

Khi MyBatis-Spring chạy Mapper, cơ chế transaction tích hợp tìm kết nối phù hợp thông qua Spring. Muốn gặp đúng tài nguyên đang được transaction manager quản lý, factory của MyBatis phải dùng nguồn dữ liệu được liên kết nhất quán với manager.

```text
                           DataSource chung
                           /              \
                          /                \
             transaction manager      SqlSessionFactory
                       |                     |
                       |               Mapper qua MyBatis-Spring
                       |                     |
                       +---- kết nối giao dịch được dùng chung ----+
```

Nếu transaction manager dùng pool A nhưng Mapper dùng pool B, một annotation ở service không tự hợp nhất hai kết nối thành một giao dịch JDBC duy nhất.

### 1.1. Cùng URL không đồng nghĩa cùng tài nguyên giao dịch

Hai bean sau có thể kết nối tới cùng cơ sở dữ liệu nhưng vẫn là hai pool độc lập:

```text
poolA --> jdbc:.../application_db
poolB --> jdbc:.../application_db
```

Nếu manager quản lý pool A và MyBatis lấy kết nối từ pool B, rollback trên kết nối của A không tự rollback lệnh ghi đã thực thi trên kết nối của B.

Với cấu hình thông thường, cách rõ ràng nhất là inject cùng một bean `DataSource` vào cả hai thành phần. Khi dùng proxy hoặc routing datasource, cần hiểu tài nguyên đích và quy tắc liên kết của Spring; không chỉ so sánh chuỗi URL.

## 2. Các thành phần phải liên kết đúng

| Thành phần | Vai trò | Cấu hình cần nhất quán |
|---|---|---|
| `DataSource` | Cung cấp kết nối | Là nguồn dữ liệu được chọn cho đơn vị công việc |
| `SqlSessionFactory` | Tạo phiên và thực thi Mapper | Dùng nguồn dữ liệu phù hợp và cơ chế transaction tích hợp Spring |
| `SqlSessionTemplate` hoặc Mapper proxy | Điểm gọi MyBatis trong ứng dụng Spring | Dùng đúng factory, không tự mở một đường phiên độc lập |
| Transaction manager | Bắt đầu, commit và rollback giao dịch | Quản lý nguồn dữ liệu tương ứng |
| `@Transactional` | Chọn ranh giới và chính sách giao dịch | Chọn đúng manager khi có nhiều manager |

Đây là một chuỗi liên kết. Chọn đúng manager nhưng Mapper bị scan vào factory khác vẫn có thể sai; chọn đúng factory nhưng service chọn manager khác cũng chưa đạt mục tiêu.

## 3. Cấu hình Java cho một nguồn dữ liệu

Ví dụ dưới đây giả định ứng dụng đã có bean `DataSource` tên `appDataSource`, được cấu hình kết nối theo môi trường. Các thư viện Spring JDBC, MyBatis và MyBatis-Spring phải tương thích với dự án.

```java
package example.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.annotation.MapperScan;
import org.mybatis.spring.transaction.SpringManagedTransactionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@MapperScan(
        basePackages = "example.persistence.mapper",
        sqlSessionFactoryRef = "appSqlSessionFactory"
)
public class PersistenceConfig {

    @Bean("appSqlSessionFactory")
    public SqlSessionFactory appSqlSessionFactory(
            @Qualifier("appDataSource") DataSource dataSource)
            throws Exception {
        SqlSessionFactoryBean factory = new SqlSessionFactoryBean();
        factory.setDataSource(dataSource);
        factory.setTransactionFactory(new SpringManagedTransactionFactory());
        factory.setMapperLocations(
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mapper/**/*.xml")
        );
        return factory.getObject();
    }

    @Bean("appTransactionManager")
    public DataSourceTransactionManager appTransactionManager(
            @Qualifier("appDataSource") DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Cả hai phương thức bean đều nhận `@Qualifier("appDataSource")`. Đây là điểm cần nhìn rõ khi đọc cấu hình, thay vì suy luận từ tên biến `dataSource`.

`SqlSessionFactoryBean` dùng cơ chế transaction tích hợp Spring theo mặc định; ví dụ đặt `SpringManagedTransactionFactory` tường minh để thể hiện chủ đích. Không thay nó bằng chiến lược JDBC tự quản lý giao dịch rồi kỳ vọng phối hợp Spring giữ nguyên.

`@MapperScan` gắn các interface trong package với factory đã đặt tên. Mapper được inject sẽ đi qua cơ chế MyBatis-Spring; service không cần gọi `openSession()`.

Lớp cấu hình và các service cần được Spring nạp thực sự. Chỉ có annotation trong một lớp nằm ngoài context chưa tạo ra hạ tầng giao dịch hoạt động.

## 4. Chọn transaction manager ở service

Khi tên manager không phải quy ước mặc định hoặc khi ứng dụng có nhiều manager, chọn tường minh:

```java
@Transactional(transactionManager = "appTransactionManager")
public void placeOrder(long stockId, int quantity, String orderCode) {
    // Các thao tác Mapper trong đơn vị nghiệp vụ.
}
```

Tên trong annotation là tên bean Spring, không phải tên lớp transaction manager hay tên nguồn dữ liệu.

Giả sử lời gọi đến từ một bean khác thông qua proxy Spring, luồng thực thi mong muốn là:

```text
Proxy giao dịch chọn appTransactionManager
    |
    +-- manager lấy kết nối từ appDataSource và bắt đầu giao dịch
    |
    +-- service gọi Mapper của appSqlSessionFactory
    |
    +-- MyBatis-Spring dùng kết nối tham gia giao dịch đó
    |
    +-- kết thúc service --> commit hoặc rollback theo quy tắc
```

Không tự gọi `commit()`, `rollback()` hoặc `close()` trên phiên do hạ tầng MyBatis-Spring quản lý. Ranh giới hoàn tất ở đây thuộc transaction manager của Spring.

## 5. Ví dụ hai Mapper cần rollback cùng nhau

Giả sử khi đặt đơn hàng, ứng dụng phải giảm tồn kho và ghi đơn. Cả hai bảng nằm trong cùng nguồn dữ liệu và dùng transaction manager đã cấu hình.

### 5.1. Mapper tồn kho

```java
public interface StockMapper {
    int decrease(@Param("stockId") long stockId,
                 @Param("quantity") int quantity);
}
```

```xml
<mapper namespace="example.persistence.mapper.StockMapper">
    <update id="decrease">
        UPDATE stock
        SET available = available - #{quantity}
        WHERE id = #{stockId}
          AND available &gt;= #{quantity}
    </update>
</mapper>
```

### 5.2. Mapper đơn hàng

```java
public interface OrderMapper {
    int insert(@Param("code") String code,
               @Param("stockId") long stockId,
               @Param("quantity") int quantity);
}
```

```xml
<mapper namespace="example.persistence.mapper.OrderMapper">
    <insert id="insert">
        INSERT INTO purchase_order (order_code, stock_id, quantity)
        VALUES (#{code}, #{stockId}, #{quantity})
    </insert>
</mapper>
```

Các interface trên nằm trong package đã quét; các XML nằm ở vị trí factory nạp và có namespace khớp tên đầy đủ. `@Param` thuộc `org.apache.ibatis.annotations.Param`.

### 5.3. Service điều phối

```java
@Service
public class OrderService {
    private final StockMapper stockMapper;
    private final OrderMapper orderMapper;

    public OrderService(StockMapper stockMapper, OrderMapper orderMapper) {
        this.stockMapper = stockMapper;
        this.orderMapper = orderMapper;
    }

    @Transactional(transactionManager = "appTransactionManager")
    public void placeOrder(long stockId, int quantity, String orderCode) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải lớn hơn 0");
        }

        if (stockMapper.decrease(stockId, quantity) != 1) {
            throw new IllegalStateException("Không đủ tồn kho");
        }

        if (orderMapper.insert(orderCode, stockId, quantity) != 1) {
            throw new IllegalStateException("Không tạo được đơn hàng");
        }
    }
}
```

Nếu bước ghi đơn gặp lỗi runtime và lỗi được truyền ra ngoài service, quy tắc rollback mặc định của Spring áp dụng. Khi hai Mapper thật sự dùng cùng tài nguyên giao dịch, phần giảm tồn kho chưa commit cũng được rollback.

Nếu manager dùng nguồn dữ liệu khác, annotation vẫn có thể tồn tại nhưng phần giảm tồn kho không được bảo đảm rollback theo giao dịch mà ta tưởng đang quản lý. Đó là lý do cần kiểm chứng bằng hành vi ghi thực tế.

## 6. DataSourceTransactionManager hay JdbcTransactionManager?

`DataSourceTransactionManager` là lựa chọn quen thuộc cho giao dịch JDBC cục bộ trên một nguồn dữ liệu. `JdbcTransactionManager` cũng thuộc hạ tầng Spring JDBC và bổ sung cách dịch exception ở các bước commit/rollback trong những phiên bản Spring hỗ trợ nó.

Lựa chọn lớp cụ thể phụ thuộc phiên bản Spring và quy ước của dự án. Nguyên tắc không đổi: manager được chọn phải quản lý nguồn dữ liệu mà MyBatis thực sự dùng trong đơn vị công việc đó.

Không chọn một transaction manager chỉ vì nó đã có sẵn trong context. Ví dụ một manager của hạ tầng khác hoặc một manager dùng nguồn dữ liệu khác cần được đánh giá theo tài nguyên mà nó thật sự quản lý.

Với môi trường JTA hoặc giao dịch phân tán, mô hình phối hợp tài nguyên có yêu cầu riêng. Cấu hình một manager JDBC cục bộ cho mỗi nguồn không tự tạo ra một giao dịch nguyên tử xuyên nhiều nguồn dữ liệu.

## 7. Spring Boot: xác định bean tự cấu hình trước khi ghi đè

Khi dùng MyBatis Spring Boot starter cùng hạ tầng JDBC của Boot, nhiều bean có thể được tạo tự động dựa trên các bean hiện diện và điều kiện tự cấu hình.

Trong trường hợp một nguồn dữ liệu đơn giản, có thể không cần sao chép toàn bộ cấu hình Java ở trên. Tuy nhiên, cần xác nhận factory và transaction manager thực tế được tạo từ nguồn dữ liệu nào.

Khi ứng dụng tự tạo factory, có nhiều `DataSource` hoặc có nhiều transaction manager, đừng suy luận rằng cấu hình mặc định vẫn tự chọn đúng mọi thứ. Dùng tên bean, qualifier và cấu hình scan để thể hiện liên kết rõ ràng.

`@Primary` có thể giúp chọn bean mặc định khi inject theo kiểu, nhưng không phải một cơ chế liên kết giao dịch. Nếu factory được cấu hình tường minh với nguồn A còn manager mặc định nhận nguồn B, có `@Primary` ở nơi khác không tự sửa mối liên kết sai đó.

## 8. Nhiều nguồn dữ liệu: lập bản đồ trước khi cấu hình

Một ứng dụng có thể tổ chức như sau:

| Nhóm | DataSource | SqlSessionFactory | Transaction manager |
|---|---|---|---|
| Bán hàng | `salesDataSource` | `salesSqlSessionFactory` | `salesTransactionManager` |
| Báo cáo | `reportDataSource` | `reportSqlSessionFactory` | `reportTransactionManager` |

Với từng nhóm, tạo factory và manager từ cùng nguồn dữ liệu tương ứng, rồi quét Mapper vào đúng factory:

```java
@MapperScan(
        basePackages = "example.sales.mapper",
        sqlSessionFactoryRef = "salesSqlSessionFactory"
)
```

```java
@MapperScan(
        basePackages = "example.report.mapper",
        sqlSessionFactoryRef = "reportSqlSessionFactory"
)
```

Service ghi bán hàng chọn:

```java
@Transactional(transactionManager = "salesTransactionManager")
```

Nếu service này đồng thời gọi Mapper báo cáo dùng nguồn dữ liệu khác, lời gọi đó không tự trở thành một phần nguyên tử của giao dịch bán hàng. Cần thiết kế cách phối hợp phù hợp với yêu cầu; không đặt thêm tên manager vào một chỗ rồi coi hai kết nối đã hợp nhất.

Cũng tránh phạm vi `@MapperScan` chồng lấn khiến cùng interface bị gắn nhầm factory. Khi nhìn vào một Mapper, nhóm phát triển nên xác định được nó đi đến nguồn dữ liệu và manager nào.

## 9. Proxy và routing DataSource

Trong cấu hình có `TransactionAwareDataSourceProxy`, `LazyConnectionDataSourceProxy` hoặc routing datasource, những bean nhìn thấy ở các tầng có thể là wrapper. Cần hiểu wrapper nào Spring tháo ra hoặc dùng làm tài nguyên liên kết.

Nguyên tắc thực hành là cấu hình theo đúng mô hình tích hợp của các proxy đang dùng, để MyBatis và transaction manager cùng gặp một tài nguyên giao dịch nhất quán. Một phép so sánh tham chiếu đơn giản chỉ là gợi ý chẩn đoán khi không có wrapper đặc biệt.

Với routing datasource, lựa chọn tuyến cần nhất quán trong suốt giao dịch. Đổi ngữ cảnh định tuyến giữa hai statement không có nghĩa kết nối đã được gắn với giao dịch sẽ tự chuyển sang cơ sở dữ liệu khác.

Đặc biệt, nếu manager lấy kết nối khi bắt đầu giao dịch thì thiết lập tuyến bên trong thân phương thức `@Transactional` có thể đã quá muộn. Cần xác định thời điểm chọn tuyến theo thiết kế proxy và cách lấy kết nối của ứng dụng.

## 10. Kết hợp MyBatis với JdbcTemplate

Một service có thể dùng cả MyBatis Mapper và `JdbcTemplate` trong cùng giao dịch JDBC cục bộ nếu cả hai được cấu hình với tài nguyên nguồn dữ liệu tương ứng và tham gia hạ tầng Spring đúng cách.

```text
Spring transaction trên appDataSource
    |
    +-- MyBatis Mapper --> kết nối giao dịch
    |
    +-- JdbcTemplate(appDataSource) --> cùng tài nguyên giao dịch
```

Không tự gọi `DriverManager.getConnection(...)` chỉ vì URL giống nguồn dữ liệu đang dùng. Kết nối lấy trực tiếp theo đường độc lập không tự được gắn vào giao dịch Spring hiện tại.

Tương tự, một `SqlSessionFactory` khác được tạo riêng trong service không tự tham gia đúng cấu hình chỉ vì nó đọc cùng thông tin kết nối. Hãy sử dụng hạ tầng đã được container liên kết.

## 11. Kiểm tra cấu hình và kiểm chứng rollback

### 11.1. Đối chiếu tài nguyên ở cấu hình đơn giản

Trong cấu hình không dùng wrapper đặc biệt, có thể kiểm tra nguồn dữ liệu mà factory và manager đang giữ:

```java
DataSource mapperSource = appSqlSessionFactory
        .getConfiguration()
        .getEnvironment()
        .getDataSource();

DataSource transactionSource = appTransactionManager.getDataSource();

System.out.println(mapperSource == transactionSource);
```

Kết quả `true` là một xác nhận hữu ích cho cấu hình cùng instance trong trường hợp đơn giản. Nó không thay thế kiểm thử giao dịch và không phải quy tắc tổng quát để kết luận mọi cấu hình proxy đều đúng hoặc sai.

### 11.2. Kiểm chứng bằng lỗi sau lần ghi đầu

Với ví dụ tồn kho và đơn hàng, có thể dùng một ràng buộc `UNIQUE` trên `purchase_order.order_code` để tạo lỗi có kiểm soát:

1. Chuẩn bị sản phẩm có tồn kho xác định và một đơn đã có mã `ORDER-EXISTS`.
2. Gọi service qua bean Spring để đặt thêm đơn với cùng mã đó.
3. Bước giảm tồn kho chạy trước; bước insert đơn vi phạm ràng buộc và phát sinh lỗi.
4. Để lỗi truyền ra ngoài ranh giới service, khiến giao dịch rollback theo quy tắc phù hợp.
5. Sau khi giao dịch kết thúc, đọc lại bằng một giao dịch/kết nối độc lập và xác nhận tồn kho không bị giảm.

Kiểm thử này xác nhận hành vi nguyên tử của đơn vị công việc, thay vì chỉ xác nhận annotation tồn tại. Nếu test method tự bao toàn bộ kịch bản trong một giao dịch lớn, cần kiểm soát ranh giới đó để không che khuất hành vi service khi chạy thật.

Kiểm tra thêm đường thành công: mã đơn mới được insert và tồn kho giảm đúng lượng. Nếu chỉ thử rollback mà không thử commit, có thể bỏ sót cấu hình khiến dữ liệu không bao giờ được hoàn tất như dự kiến.

## 12. Khi rollback không như mong đợi

| Điểm cần kiểm tra | Vì sao liên quan |
|---|---|
| Factory và manager dùng nguồn dữ liệu nào | Sai tài nguyên khiến rollback không điều khiển các statement mong muốn |
| Mapper được scan vào factory nào | Scan nhầm có thể đưa truy vấn sang pool hoặc cơ sở dữ liệu khác |
| `@Transactional` chọn manager nào | Nhiều manager làm lựa chọn mặc định dễ bị hiểu sai |
| Service có được gọi qua proxy không | Self-invocation hoặc đối tượng tạo bằng `new` có thể không mở giao dịch như dự kiến |
| Exception có bị bắt và nuốt không | Proxy giao dịch có thể không nhận được tín hiệu thất bại |
| Exception là checked hay runtime | Quy tắc rollback mặc định có khác biệt; có thể cần cấu hình cụ thể |
| Có lệnh mở kết nối hoặc phiên thủ công không | Đường tài nguyên độc lập có thể nằm ngoài giao dịch mong muốn |
| Có chuyển sang luồng khác không | Ngữ cảnh giao dịch không tự truyền sang mọi tác vụ bất đồng bộ |

Đừng sửa bằng cách thêm `rollbackFor=Exception.class` ngay lập tức nếu nguyên nhân là sai nguồn dữ liệu. Quy tắc rollback chỉ quyết định khi nào manager rollback; nó không khiến manager điều khiển được một kết nối ngoài phạm vi của mình.

## 13. Nguyên tắc cấu hình dễ kiểm tra

Với một nguồn dữ liệu, inject cùng bean vào factory và transaction manager, để Mapper đi qua MyBatis-Spring và đặt giao dịch ở service. Với nhiều nguồn, đặt tên rõ ràng cho từng bộ `DataSource`–factory–manager rồi liên kết bằng qualifier và tham chiếu bean tường minh.

Sau cấu hình, kiểm chứng bằng một luồng có ít nhất hai thao tác ghi và một lỗi phát sinh sau thao tác đầu. Cấu hình đúng cần thể hiện ở dữ liệu cuối cùng: toàn bộ đơn vị nghiệp vụ được commit hoặc các thay đổi thuộc giao dịch được rollback theo chính sách đã chọn.
