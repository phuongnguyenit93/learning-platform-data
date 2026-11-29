# Xử lý trường hợp nhiều DataSource cần cấu hình tường minh

Khi ứng dụng Spring Boot có nhiều nguồn dữ liệu, một bộ MyBatis mặc định không đủ để diễn tả mọi đường truy cập. Cần xác định rõ mỗi nhóm Mapper dùng `DataSource`, `SqlSessionFactory`, `SqlSessionTemplate` và transaction manager nào.

Mục tiêu là làm cho lựa chọn nguồn dữ liệu thể hiện ngay trong cấu hình, thay vì để tên bean hoặc một `@Primary` ngầm quyết định những truy vấn quan trọng. Việc liên kết đúng đặc biệt cần thiết khi nhiều statement phải cùng commit hoặc rollback trong một đơn vị nghiệp vụ.

## 1. Vì sao cấu hình một nguồn dữ liệu không còn đủ?

Trong trường hợp đơn giản, starter có thể xác định một `DataSource` phù hợp rồi tạo factory và template mặc định. Với hai nguồn không có ứng viên mặc định rõ ràng, cơ chế tự cấu hình không nên tự chọn ngẫu nhiên một nguồn.

Ngay cả khi đánh dấu một nguồn là `@Primary`, starter cũng không tự tạo đầy đủ một bộ MyBatis cho từng nguồn. Một bean factory do người dùng khai báo còn có thể khiến bước tạo factory mặc định rút lui theo điều kiện kiểu bean.

```text
Ứng dụng một nguồn
    DataSource --> factory --> template --> các Mapper

Ứng dụng hai nguồn
    salesDataSource  --> salesFactory  --> salesTemplate  --> Sales Mapper
    reportDataSource --> reportFactory --> reportTemplate --> Report Mapper
```

Không nên coi việc thêm một URL thứ hai vào YAML là đã tạo xong bộ nguồn dữ liệu thứ hai. Cần có các bean và liên kết sử dụng tương ứng.

## 2. Lập bản đồ tài nguyên trước khi viết cấu hình

Ví dụ ứng dụng có nguồn bán hàng và nguồn báo cáo:

| Thành phần | Bán hàng | Báo cáo |
|---|---|---|
| `DataSource` | `salesDataSource` | `reportDataSource` |
| `SqlSessionFactory` | `salesSqlSessionFactory` | `reportSqlSessionFactory` |
| `SqlSessionTemplate` | `salesSqlSessionTemplate` | `reportSqlSessionTemplate` |
| Transaction manager | `salesTransactionManager` | `reportTransactionManager` |
| Package Mapper | `example.sales.mapper` | `example.report.mapper` |
| Mapper XML | `mapper/sales/` | `mapper/report/` |

Tên rõ ràng giúp việc kiểm tra cấu hình trở thành đối chiếu một bảng quan hệ. Package Mapper và thư mục XML cũng nên phân biệt để tránh nạp nhầm statement hoặc quét chồng interface.

Hai nguồn có thể khác máy chủ, khác schema hoặc thậm chí cùng cơ sở dữ liệu nhưng dùng hai pool. Dù URL giống nhau, hai pool độc lập vẫn không tự trở thành một tài nguyên giao dịch JDBC duy nhất.

## 3. Khai báo hai pool kết nối

Ví dụ dùng HikariCP, đã có thư viện pool và JDBC driver PostgreSQL phù hợp trên classpath. Cấu hình được bind trực tiếp vào `HikariDataSource`, nên dùng thuộc tính `jdbc-url` của Hikari:

```yaml
app:
  datasource:
    sales:
      jdbc-url: jdbc:postgresql://localhost:5432/sales_db
      username: ${SALES_DB_USER}
      password: ${SALES_DB_PASSWORD}
      driver-class-name: org.postgresql.Driver
      maximum-pool-size: 10
    report:
      jdbc-url: jdbc:postgresql://localhost:5432/report_db
      username: ${REPORT_DB_USER}
      password: ${REPORT_DB_PASSWORD}
      driver-class-name: org.postgresql.Driver
      maximum-pool-size: 5
```

Các biến môi trường phải được cung cấp khi chạy. Tên thuộc tính trong ví dụ phản ánh cách bind trực tiếp vào Hikari; nếu dùng `DataSourceProperties` hoặc một lớp cấu hình khác, cần tuân theo hợp đồng thuộc tính của cách đó.

```java
package example.config;

import com.zaxxer.hikari.HikariDataSource;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DataSourceConfig {

    @Bean("salesDataSource")
    @ConfigurationProperties(prefix = "app.datasource.sales")
    public HikariDataSource salesDataSource() {
        return new HikariDataSource();
    }

    @Bean("reportDataSource")
    @ConfigurationProperties(prefix = "app.datasource.report")
    public HikariDataSource reportDataSource() {
        return new HikariDataSource();
    }
}
```

Cấu hình này không chọn một nguồn là `@Primary`; các thành phần phía sau sẽ sử dụng qualifier tường minh. Nếu dự án có một nguồn mặc định thật sự, có thể đặt `@Primary` theo thiết kế nhưng vẫn nên liên kết từng nhóm MyBatis rõ ràng.

Không trộn thêm một `spring.datasource` không rõ vai trò chỉ để làm ứng dụng khởi động. Trước hết xác định mỗi nguồn được tạo bởi cấu hình nào và ai sử dụng nó.

## 4. Tạo factory, template và transaction manager cho từng nguồn

```java
package example.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.boot.autoconfigure.SpringBootVFS;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class MyBatisConfig {

    @Bean("salesSqlSessionFactory")
    public SqlSessionFactory salesSqlSessionFactory(
            @Qualifier("salesDataSource") DataSource dataSource)
            throws Exception {
        return buildFactory(dataSource, "classpath*:mapper/sales/**/*.xml");
    }

    @Bean("reportSqlSessionFactory")
    public SqlSessionFactory reportSqlSessionFactory(
            @Qualifier("reportDataSource") DataSource dataSource)
            throws Exception {
        return buildFactory(dataSource, "classpath*:mapper/report/**/*.xml");
    }

    @Bean("salesSqlSessionTemplate")
    public SqlSessionTemplate salesSqlSessionTemplate(
            @Qualifier("salesSqlSessionFactory") SqlSessionFactory factory) {
        return new SqlSessionTemplate(factory);
    }

    @Bean("reportSqlSessionTemplate")
    public SqlSessionTemplate reportSqlSessionTemplate(
            @Qualifier("reportSqlSessionFactory") SqlSessionFactory factory) {
        return new SqlSessionTemplate(factory);
    }

    @Bean("salesTransactionManager")
    public PlatformTransactionManager salesTransactionManager(
            @Qualifier("salesDataSource") DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }

    @Bean("reportTransactionManager")
    public PlatformTransactionManager reportTransactionManager(
            @Qualifier("reportDataSource") DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }

    private SqlSessionFactory buildFactory(DataSource dataSource,
                                            String mapperPattern)
            throws Exception {
        SqlSessionFactoryBean factory = new SqlSessionFactoryBean();
        factory.setDataSource(dataSource);
        factory.setVfs(SpringBootVFS.class);
        factory.setMapperLocations(
                new PathMatchingResourcePatternResolver()
                        .getResources(mapperPattern));

        org.apache.ibatis.session.Configuration configuration =
                new org.apache.ibatis.session.Configuration();
        configuration.setMapUnderscoreToCamelCase(true);
        factory.setConfiguration(configuration);

        return factory.getObject();
    }
}
```

Mỗi manager nhận đúng nguồn dữ liệu mà factory tương ứng sử dụng. `SqlSessionFactoryBean` dùng cơ chế transaction tích hợp Spring theo mặc định; không thay sang chiến lược tự quản lý JDBC nếu mục tiêu là giao dịch Spring.

`SpringBootVFS` hỗ trợ việc tìm lớp/tài nguyên trong môi trường đóng gói của Boot khi các tính năng cần VFS được sử dụng. Nó không thay thế đường dẫn Mapper XML hoặc cấu hình package.

Hàm dùng chung ở đây chỉ giảm lặp phần cấu hình giống nhau. Mỗi lần gọi vẫn tạo một đối tượng `Configuration` và factory riêng, không chia sẻ một đối tượng cấu hình mutable cho hai nguồn.

Nếu hai nguồn cần alias, handler hoặc plugin khác nhau, mở rộng cấu hình từng factory theo nhu cầu. Không mặc định những bean mở rộng của starter sẽ tự được áp dụng vào các factory đã được tạo thủ công.

## 5. Quét Mapper vào đúng template

```java
package example.config;

import org.mybatis.spring.annotation.MapperScan;
import org.mybatis.spring.annotation.MapperScans;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScans({
        @MapperScan(
                basePackages = "example.sales.mapper",
                sqlSessionTemplateRef = "salesSqlSessionTemplate"
        ),
        @MapperScan(
                basePackages = "example.report.mapper",
                sqlSessionTemplateRef = "reportSqlSessionTemplate"
        )
})
public class MapperScanConfig {
}
```

Một interface ở `example.sales.mapper` được gắn với template bán hàng; interface báo cáo được gắn với template báo cáo. Những giá trị `...Ref` là tên bean Spring.

Không giữ thêm một `@MapperScan("example")` ở lớp khởi động nếu nó quét chồng toàn bộ hai nhóm theo một cấu hình khác. Một interface nên có nơi đăng ký rõ ràng để tránh bị gắn nhầm template hoặc bị bỏ qua vì đã được đăng ký trước đó.

Tên interface ở hai package cũng nên dễ phân biệt. Hai interface cùng tên đơn giản có thể tạo xung đột tên bean theo chiến lược đặt tên mặc định dù package khác nhau.

## 6. Mapper và XML của từng nguồn

Mapper bán hàng:

```java
package example.sales.mapper;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface SalesOrderMapper {
    int insert(@Param("code") String code,
               @Param("amount") BigDecimal amount);
}
```

XML dưới `mapper/sales/`:

```xml
<mapper namespace="example.sales.mapper.SalesOrderMapper">
    <insert id="insert">
        INSERT INTO sales_order (order_code, total_amount)
        VALUES (#{code}, #{amount})
    </insert>
</mapper>
```

Mapper báo cáo:

```java
package example.report.mapper;

import java.math.BigDecimal;
import java.time.LocalDate;
import org.apache.ibatis.annotations.Param;

public interface DailyReportMapper {
    BigDecimal findTotal(@Param("day") LocalDate day);
}
```

XML dưới `mapper/report/`:

```xml
<mapper namespace="example.report.mapper.DailyReportMapper">
    <select id="findTotal" resultType="java.math.BigDecimal">
        SELECT total_amount
        FROM daily_sales_summary
        WHERE summary_date = #{day}
    </select>
</mapper>
```

Các đoạn XML là phần nội dung Mapper minh họa; tài nguyên XML thực tế cần khai báo đầy đủ theo định dạng MyBatis mà dự án sử dụng. Schema của mỗi nguồn cũng phải được chuẩn bị tương ứng.

Không để factory bán hàng nạp cả thư mục báo cáo chỉ vì muốn mọi statement đều tồn tại. Statement có thể được nạp thành công nhưng khi thực thi lại đi đến cơ sở dữ liệu không có bảng mong muốn hoặc có bảng cùng tên với dữ liệu khác.

## 7. Chọn transaction manager ở service

Service ghi bán hàng:

```java
@Service
public class SalesOrderService {
    private final SalesOrderMapper salesOrderMapper;

    public SalesOrderService(SalesOrderMapper salesOrderMapper) {
        this.salesOrderMapper = salesOrderMapper;
    }

    @Transactional(transactionManager = "salesTransactionManager")
    public void create(String code, BigDecimal amount) {
        if (amount == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Tổng tiền không hợp lệ");
        }
        if (salesOrderMapper.insert(code, amount) != 1) {
            throw new IllegalStateException("Không tạo được đơn hàng");
        }
    }
}
```

Service báo cáo chọn manager của báo cáo nếu cần giao dịch đọc:

```java
@Transactional(
        transactionManager = "reportTransactionManager",
        readOnly = true
)
public BigDecimal findDailyTotal(LocalDate day) {
    return dailyReportMapper.findTotal(day);
}
```

Các phương thức cần được gọi qua cơ chế proxy giao dịch của Spring trong cấu hình thông thường. Annotation chọn manager không tự sửa được một Mapper đã được scan vào template khác.

`readOnly=true` mô tả ý định và có thể được hạ tầng tận dụng; nó không tự định tuyến Mapper sang nguồn báo cáo. Nguồn được chọn qua template/factory mà Mapper đang dùng hoặc một cơ chế routing được thiết kế riêng.

## 8. Giới hạn giao dịch xuyên nguồn dữ liệu

Giả sử service có `@Transactional("salesTransactionManager")` nhưng gọi cả Mapper bán hàng và Mapper ghi báo cáo. Một transaction manager JDBC cục bộ của bán hàng không tự bảo đảm hai nguồn cùng commit hoặc cùng rollback.

```text
Giao dịch bán hàng
    +-- ghi salesDataSource --> thuộc tài nguyên manager bán hàng
    +-- ghi reportDataSource --> không tự trở thành cùng giao dịch JDBC đó
```

Đổi propagation hoặc thêm một manager thứ hai không tự biến hai kết nối thành một giao dịch phân tán nguyên tử.

Nếu báo cáo được cập nhật từ bán hàng, những lựa chọn kiến trúc cần dựa trên yêu cầu nhất quán. Ví dụ có thể ghi sự kiện/outbox cùng giao dịch bán hàng rồi cập nhật nguồn báo cáo bằng một tiến trình có cơ chế chạy lại. Nếu thật sự cần giao dịch phân tán, hạ tầng và tài nguyên phải hỗ trợ cơ chế phù hợp.

Điểm cần giữ rõ trong cấu hình MyBatis là phạm vi của từng giao dịch cục bộ. Đừng để một annotation ngắn che đi việc đơn vị nghiệp vụ đang tác động đến nhiều nguồn độc lập.

## 9. Vai trò và giới hạn của @Primary

`@Primary` giúp Spring chọn một bean ưu tiên khi có nhiều ứng viên cùng kiểu và lời inject không chỉ định rõ. Nó hữu ích khi dự án có một mặc định thật sự, nhưng không thay thế bảng liên kết tài nguyên.

Các điều `@Primary` không tự làm gồm:

- Tạo factory/template cho từng nguồn dữ liệu còn lại.
- Chuyển một Mapper sang nguồn dữ liệu khác theo tên phương thức.
- Làm manager của A quản lý được kết nối độc lập của B.
- Tự áp dụng mọi thuộc tính `mybatis.*` vào các factory thủ công.

Ngay cả khi chọn một nguồn mặc định, dùng qualifier ở các bean cấu hình nhiều nguồn giúp ý định vẫn rõ khi dự án thêm module hoặc thay đổi mặc định sau này.

## 10. Cấu hình thủ công nhận thêm trách nhiệm gì?

Khi starter không còn tạo factory, những tiện ích ở đường tạo factory tự động không mặc nhiên được lặp lại cho mọi factory người dùng cung cấp.

Cần xem xét theo từng nguồn:

| Nhóm cấu hình | Việc cần xác định |
|---|---|
| MyBatis settings | Tên cột, timeout, local cache scope và các giá trị mong muốn |
| Mapper XML | Mẫu đường dẫn đúng và không nạp nhầm nhóm |
| Alias/TypeHandler | Đăng ký vào registry của factory tương ứng |
| Plugin | Plugin nào áp dụng và có bị đăng ký trùng không |
| DatabaseIdProvider | Có cần chọn SQL theo hệ quản trị của nguồn đó không |
| Customizer của starter | Có được mã thủ công áp dụng theo chủ đích hay không |
| Migration/schema | Cơ sở dữ liệu nào được chuẩn bị bởi công cụ hoặc quy trình nào |

Với migration hoặc script khởi tạo schema, nhiều nguồn cũng cần liên kết rõ. Không suy luận một công cụ đang khởi tạo nguồn mặc định sẽ tự chuẩn bị tất cả nguồn còn lại.

## 11. Nguồn cố định và routing datasource là hai thiết kế khác nhau

Bài này dùng hai bộ MyBatis cố định, Mapper bán hàng luôn đi đến nguồn bán hàng và Mapper báo cáo luôn đi đến nguồn báo cáo.

Một routing datasource chọn nguồn phía sau tại runtime là thiết kế khác. Nó cần quản lý ngữ cảnh chọn tuyến và thời điểm kết nối được lấy. Trong một giao dịch, kết nối đã gắn với tài nguyên không tự chuyển nguồn chỉ vì ứng dụng đổi một biến ngữ cảnh.

Không trộn hai mô hình mà chưa xác định rõ đơn vị giao dịch. Nếu đã chọn hai bộ cố định, bảng liên kết bean nên thể hiện được mọi Mapper đi đâu. Nếu chọn routing, cần kiểm chứng cả việc chọn tuyến trước khi giao dịch lấy kết nối.

## 12. Kiểm chứng không chỉ bằng việc ứng dụng khởi động

Chuẩn bị dữ liệu phân biệt rõ ở hai nguồn, chẳng hạn một bản ghi chỉ tồn tại trong bán hàng và một tổng báo cáo chỉ tồn tại trong nguồn báo cáo. Sau đó kiểm tra qua Mapper thật.

| Phép thử | Mục đích |
|---|---|
| Gọi một Mapper bán hàng và một Mapper báo cáo | Xác nhận hai đường đi đến đúng nguồn |
| Tạo dữ liệu bán hàng thành công | Xác nhận đường commit của manager bán hàng |
| Thực hiện hai thao tác bán hàng rồi tạo lỗi ở bước sau | Xác nhận rollback trong cùng nguồn bán hàng |
| Kiểm tra tương tự cho nguồn có thao tác ghi khác | Xác nhận manager tương ứng quản lý đúng tài nguyên |
| Đổi tên một template/factory trong cấu hình thử | Phát hiện các tham chiếu phụ thuộc tên bean cần cập nhật |
| Chạy bản đóng gói thực tế | Xác nhận Mapper XML và các package được tìm thấy trên classpath triển khai |

Khi kiểm tra rollback, đọc lại sau khi giao dịch đã kết thúc bằng một giao dịch hoặc kết nối độc lập phù hợp. Test method tự bao mọi thứ trong một giao dịch lớn có thể che khuất lựa chọn manager của service.

Không chỉ đếm bean `DataSource`. Hai bean tồn tại chưa chứng minh Mapper dùng đúng nguồn hoặc rollback điều khiển đúng kết nối.

## 13. Các lỗi thường gặp và cách truy vết

| Hiện tượng | Điểm cần kiểm tra |
|---|---|
| Spring không biết chọn DataSource/factory/template nào | Qualifier và các tham chiếu bean chưa rõ ràng |
| Mapper truy vấn nhầm cơ sở dữ liệu | `@MapperScan`, template, factory và DataSource phía sau |
| Không tìm thấy statement | Factory nạp sai thư mục XML, namespace hoặc statement ID không khớp |
| Bảng không tồn tại dù đã có migration | Migration chạy ở nguồn khác hoặc Mapper đi nhầm nguồn |
| Ghi rồi rollback nhưng dữ liệu vẫn còn | Manager không quản lý cùng tài nguyên, lời gọi không qua proxy hoặc lỗi bị nuốt |
| Chỉ một factory nhận setting/handler | Cấu hình thủ công chưa áp dụng tùy biến cho factory còn lại |
| Xung đột bean Mapper | Package scan chồng lấn hoặc tên interface trùng |
| Cấu hình URL không được bind vào pool | Dùng sai hợp đồng thuộc tính của lớp DataSource được tạo |

Truy vết từ Mapper đi ngược lên: Mapper thuộc scan nào, scan dùng template nào, template dùng factory nào, factory dùng nguồn nào. Sau đó đối chiếu manager của service với nguồn vừa tìm được.

## 14. Nguyên tắc cấu hình dễ duy trì

Mỗi nhóm nguồn dữ liệu nên có tên bean, package Mapper, vị trí XML và manager nhất quán. Dùng tham chiếu tường minh tại các điểm lựa chọn, giữ cấu hình registry riêng cho từng factory và kiểm chứng cả commit lẫn rollback bằng dữ liệu thật.

Khi mối liên kết được thể hiện rõ, MyBatis tiếp tục cung cấp khả năng chủ động viết SQL và ánh xạ đối tượng, còn Spring quản lý phiên cùng giao dịch cho đúng nguồn. Phần còn lại của thiết kế là quyết định các nguồn độc lập phối hợp với nhau theo yêu cầu nghiệp vụ nào.
